# Chia tập dữ liệu thành các phần có quyền sở hữu độc lập

Trong chương **Xử lý đồng thời** của **Data-Oriented Programming (DOP)**, một cách giảm rủi ro tranh chấp dữ liệu là **chia dữ liệu thành những phần mà mỗi worker có quyền sửa riêng**. Thay vì cho nhiều luồng cùng đọc và ghi một mảng trạng thái toàn cục rồi bảo vệ mọi thao tác bằng khóa, ta xác định trước **ai được ghi vùng nào, dữ liệu nào chỉ được đọc và khi nào kết quả được kết hợp**.

Ví dụ một hệ thống mô phỏng cần cập nhật vị trí của 1.000.000 thực thể. Nếu bước tính của mỗi thực thể độc lập, có thể chia thành các đoạn chỉ số `[0, 250000)`, `[250000, 500000)`, `[500000, 750000)` và `[750000, 1000000)`. Mỗi worker đọc tọa độ và vận tốc từ một snapshot chung, sau đó **chỉ ghi tọa độ mới của đoạn mình sở hữu**. Khi tất cả hoàn thành, hệ thống mới công bố trạng thái của tick tiếp theo.

Đây là một ví dụ của **phân vùng dữ liệu theo quyền sở hữu** (*partitioned ownership*). Nó phù hợp với mục tiêu của DOP: hợp đồng đầu vào/đầu ra tường minh, giảm trạng thái biến đổi chia sẻ và tách thuật toán xử lý khỏi biểu diễn dữ liệu. Nó cũng hỗ trợ **Data-Oriented Design (DOD)** thông qua bố trí bộ nhớ liên tục, ECS, xử lý theo lô và các kernel có thể tận dụng SIMD. Tuy nhiên, chia mảng thành nhiều đoạn **không tự tạo ra an toàn đồng thời**; phạm vi ghi, các tham chiếu tới cùng bộ nhớ, phụ thuộc giữa phần tử, cơ chế đồng bộ và vòng đời dữ liệu vẫn phải được kiểm soát.

**Sau bài học**, người đọc có thể: xác định read/write sets; tạo partition không trùng nhau; dùng một chủ sở hữu ghi cho mỗi phần; hiểu sự khác biệt giữa copy, chuyển quyền sở hữu buffer và chia sẻ `SharedArrayBuffer`; áp dụng snapshot/double buffer, reduction và hàng đợi message; kiểm thử không bỏ sót hoặc xử lý trùng phần tử; đánh giá load balancing, false sharing, overhead và lợi ích hiệu năng thực tế.

## 1. Quyền sở hữu là quy tắc truy cập, không chỉ là vị trí dữ liệu

**Quyền sở hữu độc lập** nghĩa là ở một thời điểm được quy định, mỗi vùng trạng thái biến đổi có **một chủ thể chịu trách nhiệm ghi**. Một số worker khác có thể đọc trạng thái bất biến hoặc snapshot đã công bố, nhưng không được tự ý sửa phần không thuộc về mình.

Giả sử dữ liệu có bốn partition:

```text
Tập dữ liệu gồm 16 phần tử:
index:     00 01 02 03 | 04 05 06 07 | 08 09 10 11 | 12 13 14 15
partition:       P0   |       P1    |       P2    |       P3
owner:        Worker 0 |    Worker 1 |    Worker 2 |    Worker 3

Quyền trong pha tính:
  Worker 0: ghi output[0..4)
  Worker 1: ghi output[4..8)
  Worker 2: ghi output[8..12)
  Worker 3: ghi output[12..16)

Đọc input: được phép nếu input là snapshot ổn định.
Đọc output hoàn chỉnh: chỉ sau khi tất cả worker đã hoàn thành.
```

**Không chia sẻ quyền ghi** quan trọng hơn việc dùng bao nhiêu thread. Chia dữ liệu thành các đoạn liên tiếp giúp locality, nhưng chỉ hiệu quả khi worker **thực sự chỉ ghi đoạn của mình** và không có đường truy cập phụ nào sửa vùng của worker khác.

| Thành phần | Có thể dùng chung? | Điều kiện |
|---|---|---|
| Snapshot đầu vào bất biến | Có, nhiều worker đọc | Không bị sửa trong suốt pha; công bố snapshot an toàn |
| Buffer đầu ra theo partition | Có thể cùng backing store | Các đoạn ghi không chồng lấn; chỉ đọc sau barrier |
| Counter tổng toàn cục mutable | Không được ghi tùy tiện | Dùng reduction, lock hoặc atomic đúng thiết kế |
| Cache/Map dùng chung có mutation | Có rủi ro | Phải quy định owner, cơ chế đồng bộ hoặc sharding |
| Entity ID và mapping tới component | Có thể đọc snapshot | Structural changes phải được kiểm soát |
| Log, DB transaction, file chung | Là tài nguyên bên ngoài | Cần hợp đồng giao dịch, idempotency và thứ tự |

**Định nghĩa quan trọng:** phân vùng *logic* không đồng nghĩa các worker đã có vùng nhớ riêng. Hai `TypedArray.subarray` có thể cùng backing buffer; hai object khác nhau có thể chứa tham chiếu tới cùng một object con; hai tiến trình có thể cùng tác động tới một bản ghi database. Ownership phải xét **tất cả đường ghi**, không chỉ tên biến.

## 2. Ba chiến lược chia tập dữ liệu phổ biến

### 2.1. Theo khoảng chỉ số liên tiếp

Nếu input là một mảng/typed array và mỗi phần tử có chi phí xử lý gần tương đương, chia theo khoảng nửa mở `[start, end)` là lựa chọn dễ hiểu:

```text
N = 10, số worker mong muốn = 3

P0: [0, 4)  → chỉ số 0,1,2,3
P1: [4, 8)  → chỉ số 4,5,6,7
P2: [8,10)  → chỉ số 8,9
```

Các đoạn liên tiếp giảm overhead mô tả task, thuận lợi cho cache/prefetch và dễ ghép kết quả vào đúng vị trí. Với mảng SoA, các cột cùng sử dụng **một khoảng chỉ số** để giữ quan hệ giữa những trường của cùng bản ghi.

### 2.2. Theo khóa hoặc đối tượng

Nếu hệ thống liên tục nhận lệnh theo `accountId`, `customerId` hoặc `entityId`, có thể dùng một hàm phân vùng theo khóa:

```text
owner(key) = hash(key) modulo partitionCount

account-17 → P2
account-18 → P0
account-19 → P2
```

Nhờ đó, **mọi lệnh cập nhật cùng một khóa** được đưa tới cùng owner. Đây là cách hữu ích trong actor model hoặc sharded state. Tuy nhiên:

- `hash(key) % P` có thể phân bố không đều với hot keys;
- thay số partition có thể đổi owner của nhiều khóa;
- các phép cập nhật liên quan nhiều khóa khác owner cần giao thức riêng;
- việc chọn hash phải ổn định trong phạm vi cần thiết; không nên dựa vào một hash ngẫu nhiên thay đổi qua mỗi lần chạy nếu phải tái tạo routing.

### 2.3. Theo chunk/component trong ECS

Một ECS theo archetype có thể lưu `Position`, `Velocity` thành các chunk dày đặc. Một system có thể được giao quyền ghi những chunk không trùng nhau, chỉ đọc các component mà nó khai báo:

```text
MovementSystem
  READ:  Position, Velocity
  WRITE: NextPosition

Worker A: chunk 0..3
Worker B: chunk 4..7
Worker C: chunk 8..11
```

Cần tránh structural changes trong lúc các worker đang dùng offset: thêm/xóa component có thể làm entity di chuyển sang archetype khác hoặc vị trí dense array thay đổi. Việc chia chunk chỉ an toàn nếu **mapping/lifetime được giữ ổn định trong pha**, hoặc các thay đổi được đưa vào hàng đợi để xử lý tại điểm đồng bộ.

## 3. Từ read/write sets đến chứng minh không có ghi chồng lấn

Để quyết định hai tác vụ có thể chạy đồng thời, hãy viết **tập đọc** `R` và **tập ghi** `W` của từng tác vụ.

Hai tác vụ `A` và `B` không có xung đột truy cập dữ liệu biến đổi nếu:

\[
W_A\cap W_B=\varnothing,\qquad
W_A\cap R_B=\varnothing,\qquad
W_B\cap R_A=\varnothing
\]

Đây là điều kiện đủ đơn giản cho việc thực thi đồng thời mà không cần phối hợp các phép đọc/ghi thuộc các tập ấy, **với điều kiện đã tính đầy đủ mọi vùng nhớ và side effect có thể alias**. Nếu cả hai cùng đọc một snapshot bất biến, giao của `R_A` và `R_B` có thể khác rỗng mà không gây vấn đề.

| System | Đọc | Ghi | Có thể song song với |
|---|---|---|---|
| Movement P0 | Input Position/Velocity | NextPosition của P0 | Movement P1 ghi P1 |
| Movement P1 | Input Position/Velocity | NextPosition của P1 | Movement P0 ghi P0 |
| Damage P0 | Health snapshot | NextHealth của P0 | Damage P1 ghi P1 |
| Render | Position hiện tại | RenderCommands riêng | Movement ghi NextPosition, nếu đọc snapshot cũ |
| Inventory | Inventory | Inventory hiện tại | Không mặc nhiên song song với tác vụ khác cùng ghi Inventory |

Đừng chỉ viết “mỗi worker xử lý `i` khác nhau” rồi coi đã xong. Ví dụ một kernel tính `next[i]` nhưng đồng thời tăng `totalProcessed` toàn cục, ghi log vào một buffer chung hoặc cập nhật `Map` index ở nơi khác: **những side effect đó cũng thuộc write set**.

### Tác vụ cùng đọc input và cùng ghi output: điều kiện nào?

Trong ví dụ chuyển động, mọi worker có thể đọc input Position/Velocity bất biến; mỗi worker ghi phần output của mình. Tính độc lập đến từ **tập ghi không chồng lấn**, chứ không phải mọi worker đều bị cấm đọc dữ liệu của phần khác.

Nếu công việc của phần tử `i` cần đọc phần tử `i-1`, partition vẫn có thể được thiết kế an toàn bằng **snapshot đầu vào và vùng halo đọc chung**; phần 10 sẽ trình bày chi tiết.

## 4. Tạo partition không trùng và bao phủ đủ dữ liệu

Một hàm chia khoảng nên xử lý rõ các trường hợp `n=0`, số worker lớn hơn số phần tử và số worker không hợp lệ.

```ts
type Partition = Readonly<{
  id: number;
  start: number; // Inclusive.
  end: number;   // Exclusive.
}>;

function makePartitions(
  total: number,
  maxWorkers: number
): Partition[] {
  if (!Number.isSafeInteger(total) || total < 0 ||
      !Number.isSafeInteger(maxWorkers) || maxWorkers <= 0) {
    throw new Error("total >= 0 và maxWorkers > 0");
  }
  if (total === 0) return [];

  // Không tạo task rỗng khi có nhiều worker hơn phần tử.
  const workerCount = Math.min(total, maxWorkers);
  const base = Math.floor(total / workerCount);
  const remainder = total % workerCount;
  const parts: Partition[] = [];
  let start = 0;

  for (let id = 0; id < workerCount; id++) {
    const size = base + (id < remainder ? 1 : 0);
    const end = start + size;
    parts.push({ id, start, end });
    start = end;
  }
  if (start !== total) {
    throw new Error("Không bao phủ hết dữ liệu");
  }
  return parts;
}

console.log(makePartitions(10, 3));
// [0,4), [4,7), [7,10) với kích thước 4,3,3.
console.log(makePartitions(0, 4)); // []
console.log(makePartitions(2, 8)); // Hai partition, mỗi phần một item.
```

Khi phân chia 10 phần tử cho ba worker, có nhiều cách hợp lệ. Đoạn mã trên **phân bổ phần dư cho các worker đầu** (`4,3,3`), khác cách dùng cùng kích thước chunk tối đa (`4,4,2`). Cả hai đều bao phủ đủ, không trùng nhau.

### Bất biến của partition

Với kết quả `P_0, P_1, ..., P_{m-1}`:

1. `P_0.start = 0` khi `total > 0`.
2. `P_j.end = P_{j+1}.start` cho mọi cặp kề nhau.
3. `0 <= P_j.start < P_j.end <= total`.
4. Tổng kích thước của các partition bằng `total`.
5. Mỗi chỉ số `i` thuộc **đúng một** partition.

Chọn **khoảng nửa mở** giảm lỗi lệch một đơn vị: số phần tử của partition luôn bằng `end - start`. Đây là một hợp đồng dữ liệu nhỏ nhưng có giá trị lớn khi giao công việc cho nhiều worker.

## 5. Ví dụ kernel: đọc snapshot, ghi đúng phần sở hữu

Ta mô phỏng một bước cập nhật vị trí theo công thức:

\[
\text{nextX}[i]=x[i]+v_x[i]\cdot dt,\qquad
\text{nextY}[i]=y[i]+v_y[i]\cdot dt
\]

Mọi phép tính ở phần tử `i` chỉ phụ thuộc dữ liệu **của chính phần tử đó ở snapshot hiện tại**, nên dễ phân vùng.

```ts
type MotionInput = Readonly<{
  x: Float64Array;
  y: Float64Array;
  vx: Float64Array;
  vy: Float64Array;
}>;

type MotionOutput = Readonly<{
  nextX: Float64Array;
  nextY: Float64Array;
}>;

function validateMotion(
  data: MotionInput,
  dt: number
): void {
  const n = data.x.length;
  if (data.y.length !== n ||
      data.vx.length !== n ||
      data.vy.length !== n) {
    throw new Error("Các cột không cùng độ dài");
  }
  if (!Number.isFinite(dt) || dt < 0 || dt > 1) {
    throw new Error("dt phải hữu hạn trong [0,1]");
  }
}

// Chỉ được gọi khi caller đã xác thực dữ liệu và quyền ghi.
function advanceOwnedRange(
  input: MotionInput,
  output: MotionOutput,
  part: Partition,
  dt: number
): void {
  for (let i = part.start; i < part.end; i++) {
    const nextX = input.x[i] + input.vx[i] * dt;
    const nextY = input.y[i] + input.vy[i] * dt;
    if (!Number.isFinite(nextX) || !Number.isFinite(nextY)) {
      throw new Error("Kết quả chuyển động không hữu hạn");
    }
    output.nextX[i] = nextX;
    output.nextY[i] = nextY;
  }
}

function advancePartitioned(
  input: MotionInput,
  dt: number,
  workers: number
): MotionOutput {
  validateMotion(input, dt);
  const output: MotionOutput = {
    nextX: new Float64Array(input.x.length),
    nextY: new Float64Array(input.x.length),
  };
  const parts = makePartitions(input.x.length, workers);
  for (const part of parts) {
    advanceOwnedRange(input, output, part, dt);
  }
  return output;
}
```

**Lưu ý quan trọng:** vòng `for (const part of parts)` ở đây thực thi **tuần tự**. Nó minh họa cách xác lập quyền ghi và kiểm thử thuật toán trước khi đưa sang nhiều worker. **Chia partition không đồng nghĩa CPU đã xử lý song song.** Khi thay cơ chế chạy bằng worker thật, hợp đồng input/output và partition vẫn có thể giữ nguyên.

### Kiểm thử với một snapshot

```ts
const motion: MotionInput = {
  x: Float64Array.from([0, 10, 20, 30, 40]),
  y: Float64Array.from([5, 6, 7, 8, 9]),
  vx: Float64Array.from([2, 2, -2, 0, 4]),
  vy: Float64Array.from([0, -2, 2, 4, 0]),
};

const result = advancePartitioned(motion, 0.5, 3);
console.log(Array.from(result.nextX)); // [1,11,19,30,42]
console.log(Array.from(result.nextY)); // [5,5,8,10,9]
```

Vì mỗi phần tử được xử lý độc lập, việc đổi cách chia partition không thay đổi thứ tự phép toán bên trong từng phần tử. Với kiểu `Float64Array` và đầu vào ví dụ nhỏ, kết quả có thể so sánh chính xác. Các kernel reduction khác có thể thay thứ tự cộng số thực; phần 11 sẽ phân biệt rõ.

**Giới hạn của ví dụ:** kiểu TypeScript `Readonly` trên property không ngăn sửa các phần tử typed array ở runtime. Caller phải thực thi quy tắc ownership; với nhiều worker thật cần buffer tách rời hoặc cơ chế chia sẻ bộ nhớ/synchronization được thiết kế tường minh.

## 6. Bất biến ownership phải sống cùng dữ liệu

Một thiết kế partition an toàn cần trả lời ít nhất sáu câu hỏi:

1. **Ai tạo vùng dữ liệu?** Caller, worker hay một pool quản lý buffer?
2. **Ai được đọc?** Mọi worker, chỉ worker sở hữu hay consumer sau khi hoàn thành?
3. **Ai được ghi?** Một worker duy nhất trong pha xử lý, hoặc giao thức lock/atomic cụ thể?
4. **Khi nào quyền ghi được chuyển?** Khi gửi task, khi worker ACK, hay sau khi commit kết quả?
5. **Khi nào có thể đọc kết quả?** Sau `Promise.all`, barrier hoặc thông điệp hoàn thành có bảo đảm?
6. **Khi worker lỗi hoặc bị hủy thì sao?** Có snapshot để retry, rollback hoặc xác minh không bị ghi nửa chừng?

Đặc biệt, **chỉ số partition không phải cơ chế sandbox**. Một worker nhận `Float64Array` view tới `[start,end)` nhưng vẫn giữ tham chiếu tới backing buffer hoặc mảng gốc có thể cố ý hay vô tình ghi ngoài đoạn đó. Quy tắc truy cập do kiến trúc và khả năng kiểm soát đối tượng quyết định.

### Quyền sở hữu tại các pha

```mermaid
flowchart TD
    A["Chuẩn bị input snapshot"] --> B["Phân hoạch dữ liệu"]
    B --> C["Giao mỗi partition cho một owner"]
    C --> D["Worker chỉ ghi vùng được giao"]
    D --> E["Barrier: đợi tất cả hoàn thành"]
    E --> F["Kiểm tra, kết hợp và công bố output"]
    F --> G["Bắt đầu pha/tick tiếp theo"]
```

Khi dùng `SharedArrayBuffer`, **công bố** phải có đồng bộ thực sự và thiết kế chống data race; không chỉ là lời hứa bằng comment. Khi dùng chuyển quyền sở hữu `ArrayBuffer`, sender bị detach khỏi buffer đã chuyển, giúp tránh một kiểu ghi đồng thời, nhưng hệ thống vẫn phải quản lý dữ liệu còn ở những object khác hoặc bên ngoài worker.

## 7. Khác biệt giữa copy, transfer và shared memory

Trong JavaScript/Node.js có ba kiểu chuyển dữ liệu giữa worker thường cần phân biệt:

| Cơ chế | Điều gì xảy ra? | Quyền ghi và lifetime |
|---|---|---|
| **Structured clone** của dữ liệu thông thường | Tạo bản sao phù hợp với các kiểu được hỗ trợ | Mỗi phía có bản sao riêng; chi phí clone phụ thuộc dữ liệu |
| **Transfer `ArrayBuffer`** | Chuyển quyền sở hữu backing buffer sang receiver, sender bị detach | Đường truy cập từ sender tới buffer cũ không còn hợp lệ cho nội dung đã chuyển |
| **Chia sẻ `SharedArrayBuffer`** | Các worker có thể có view vào cùng bộ nhớ chia sẻ | Không detach; phải kiểm soát write sets và đồng bộ khi cần |

Ví dụ về view:

```ts
const original = Float64Array.from([10, 20, 30, 40]);
const left = original.subarray(0, 2);
const right = original.subarray(2, 4);

left[0] = 99;
console.log(original[0]); // 99: subarray không copy.

const independent = original.slice(0, 2);
independent[0] = 123;
console.log(original[0]); // Vẫn 99: slice đã copy.
```

`left` và `right` trong ví dụ có **vùng phần tử không chồng lấn**, nhưng cả hai cùng giữ **underlying ArrayBuffer**. Không nên truyền `left.buffer` với transfer list rồi tưởng chỉ chuyển hai phần tử đầu: `left.buffer` là buffer chung của **toàn bộ original**, và việc chuyển nó có thể detach cả original/right ở sender. Khi cần chuyển một partition độc lập, hãy **copy đúng đoạn trước**, rồi transfer buffer riêng.

`SharedArrayBuffer` cũng có các yêu cầu hỗ trợ và bảo mật môi trường (đặc biệt trong trình duyệt); không giả định API này luôn dùng được ở mọi runtime. Nó **không nằm trong transfer list** như `ArrayBuffer` thông thường; nó được chia sẻ.

## 8. Ví dụ thực thi song song bằng Node.js Worker Threads

Đoạn mã sau là một ví dụ **JavaScript ESM có thể chạy trên Node.js**, để làm rõ transfer ownership. Có thể lưu nó thành `partition-workers.mjs` rồi chạy `node partition-workers.mjs` trong môi trường Node hỗ trợ `worker_threads`. Đây là **mã minh họa**, không phải yêu cầu tạo file trong bài học này.

Mỗi worker nhận **một bản sao độc lập của chunk** qua transfer, nhân đôi các giá trị rồi chuyển buffer kết quả về main thread. Main thread chỉ ghép kết quả theo `start` sau khi tất cả worker xong.

```js
import {
  Worker,
  isMainThread,
  parentPort,
  workerData,
} from "node:worker_threads";

if (!isMainThread) {
  const { start, buffer } = workerData;
  const numbers = new Float64Array(buffer);

  // Worker sở hữu buffer đã được transfer.
  for (let i = 0; i < numbers.length; i++) {
    numbers[i] *= 2;
  }

  // Chuyển buffer về main; worker không dùng nó nữa.
  parentPort.postMessage(
    { start, buffer },
    [buffer]
  );
} else {
  function runChunk(source, start, end) {
    // slice tạo buffer riêng. Không transfer source.buffer!
    const ownedChunk = source.slice(start, end);
    const ownedBuffer = ownedChunk.buffer;

    return new Promise((resolve, reject) => {
      const worker = new Worker(new URL(import.meta.url), {
        workerData: { start, buffer: ownedBuffer },
        transferList: [ownedBuffer],
      });

      let received = false;
      worker.once("message", (message) => {
        received = true;
        resolve({
          start: message.start,
          values: new Float64Array(message.buffer),
        });
      });
      worker.once("error", reject);
      worker.once("exit", (code) => {
        if (!received) {
          reject(new Error("Worker kết thúc trước kết quả: " + code));
        }
      });
    });
  }

  const source = Float64Array.from([1,2,3,4,5,6,7,8]);
  const chunkSize = Math.ceil(source.length / 3);
  const tasks = [];

  for (let start = 0; start < source.length; start += chunkSize) {
    const end = Math.min(start + chunkSize, source.length);
    tasks.push(runChunk(source, start, end));
  }

  const completed = await Promise.all(tasks);
  const output = new Float64Array(source.length);
  for (const part of completed) {
    output.set(part.values, part.start);
  }

  console.log(Array.from(output));
  // [2, 4, 6, 8, 10, 12, 14, 16]
  console.log(Array.from(source));
  // Nguồn vẫn [1,2,3,4,5,6,7,8]
}
```

### Vì sao mã trên hạn chế tranh chấp?

- `source` ở main không bị transfer, nên dữ liệu gốc vẫn còn nguyên.
- `slice(start,end)` tạo một vùng backing buffer **riêng cho mỗi task**.
- `transferList` chuyển buffer đó sang worker và làm sender mất quyền truy cập hợp lệ tới nội dung cũ.
- Worker xử lý tại chỗ trên **buffer mình sở hữu**, không chạm buffer của worker khác.
- Kết quả trở lại main kèm `start` để ghép đúng vị trí, không phụ thuộc thứ tự worker hoàn thành.
- Main chỉ công bố `output` sau `Promise.all`.

**Đánh đổi:** tạo bản sao theo chunk, khởi tạo worker, truyền thông điệp và chuyển buffer có chi phí. Với tám số trong ví dụ, chạy song song hầu như chắc chắn không đáng so với vòng lặp tuần tự; mục đích là minh họa an toàn ownership. Trong ứng dụng thực, nên cân nhắc **worker pool** và dữ liệu đủ lớn để khấu hao chi phí. Việc truyền buffer hỗ trợ giảm copy ở **giai đoạn chuyển giao**, nhưng ví dụ **vẫn copy nguồn một lần bằng `slice`**.

**Giới hạn xử lý lỗi:** ví dụ từ chối Promise khi worker lỗi hoặc exit trước kết quả, nhưng chưa có timeout, cancellation, cơ chế retry và giải phóng đầy đủ tài nguyên khi một worker lỗi trong một nhóm. Chúng cần được thiết kế khi triển khai production.

## 9. SharedArrayBuffer: độc lập về vùng ghi, không phải độc lập vật lý

Khi các worker cùng dùng một `SharedArrayBuffer`, mỗi worker có thể có một view tới cùng vùng nhớ. Có thể phân các **đoạn output không trùng** cho từng worker, nhưng **không có cơ chế tự động chặn** việc ghi ngoài phạm vi đã giao nếu worker giữ quyền truy cập tới toàn buffer.

```js
// Minh họa trên môi trường hỗ trợ SharedArrayBuffer.
const n = 1000;
const shared = new SharedArrayBuffer(
  Float64Array.BYTES_PER_ELEMENT * n
);
const output = new Float64Array(shared);

// Mô tả hai vùng ghi logic:
// Worker A chỉ ghi output[0..500)
// Worker B chỉ ghi output[500..1000)
// Main không đọc output cho đến barrier hoàn thành.
```

Phân vùng output không trùng giúp không có hai worker cùng ghi **một phần tử** trong pha này. Nhưng vẫn phải xét:

1. **Nguồn input có bị sửa khi worker đang đọc không?** Nếu có, output có thể trộn dữ liệu nhiều thời điểm.
2. **Một worker có giữ view dài hơn pha không?** Nó có thể ghi sau khi main đã công bố hoặc tái sử dụng buffer.
3. **Có biến toàn cục chung nào khác đang bị sửa không?** Counter, index, queue hoặc trạng thái lỗi có thể tạo race.
4. **Barrier có thật sự báo hoàn thành mọi worker không?** Không được đọc kết quả nửa chừng như thể hoàn chỉnh.
5. **Các giá trị nào cần thao tác atomic?** Nếu nhiều worker cùng sửa một biến, disjoint partition không còn đủ.

### Shared counter và Atomics

Một phép tăng `counter++` trên vùng chia sẻ không tự trở thành phép tăng nguyên tử. Nếu nhiều worker cùng cộng vào **một `Int32Array` dựa trên `SharedArrayBuffer`**, dùng `Atomics.add` cho đúng loại counter:

```js
const counterBuffer = new SharedArrayBuffer(
  Int32Array.BYTES_PER_ELEMENT
);
const counters = new Int32Array(counterBuffer);

// Có thể được gọi từ nhiều worker trên cùng shared buffer:
Atomics.add(counters, 0, 1);

// Đọc một giá trị counter bằng thao tác atomic:
const seen = Atomics.load(counters, 0);
```

`Atomics.add` đảm bảo bản thân phép cộng atomic trên phần tử được hỗ trợ. Nó **không** làm mọi thao tác khác trong một transaction trở nên nguyên tử, không ngăn tràn kiểu `Int32` và không thay thế quy tắc ownership của các buffer dữ liệu. Các hàm `Atomics` không dùng cho `Float64Array` như một bộ thao tác số thực tổng quát.

Nếu chỉ cần đếm số phần tử mỗi worker xử lý, một cách thường đơn giản hơn là cho mỗi worker tính **localCount**, sau đó main cộng các count một lần tại điểm kết hợp. Cách này tránh contention lên một counter chung.

## 10. Phụ thuộc giữa các phần: halo và snapshot đọc chung

Không phải thuật toán nào cũng chỉ cần dữ liệu của chính phần tử `i`. Một phép lọc 1D chẳng hạn có thể cần:

\[
\text{next}[i] =
\frac{\text{current}[i-1]+\text{current}[i]+\text{current}[i+1]}{3}
\]

Với phần tử ở **biên partition**, worker phải đọc một hoặc hai phần tử thuộc partition lân cận. Cách thường dùng là **halo/ghost region**: worker được đọc thêm vùng lân cận từ snapshot nguồn nhưng **vẫn chỉ ghi vùng lõi mà mình sở hữu**.

```text
Snapshot input:
index:     0 1 2 3 | 4 5 6 7 | 8 9 10 11
core P0:  [0..4)
core P1:           [4..8)
core P2:                     [8..12)

Worker P1:
  WRITE next[4..8)
  READ current[3..9)  (bao gồm halo 3 và 8)
```

Nếu worker ghi trực tiếp `current` trong lúc worker khác vẫn dùng nó làm input, kết quả sẽ phụ thuộc thứ tự lịch chạy. Vì thế **double buffering** rất hữu ích:

```text
Tick t:
  current = snapshot không thay đổi
  next    = buffer output phân vùng

Worker 0..P:
  READ current (bao gồm halo khi cần)
  WRITE next (chỉ vùng lõi)

Barrier: tất cả worker hoàn tất
  current ↔ next
Tick t+1 bắt đầu
```

### TypeScript minh họa phép cập nhật theo hàng xóm

```ts
function averageNeighborsOwned(
  current: Float64Array,
  next: Float64Array,
  part: Partition
): void {
  const n = current.length;
  if (next.length !== n) {
    throw new Error("Hai buffer phải cùng độ dài");
  }
  if (part.start < 0 || part.end > n ||
      part.start > part.end) {
    throw new Error("Partition không hợp lệ");
  }

  for (let i = part.start; i < part.end; i++) {
    // Hợp đồng biên: dùng chính phần tử biên khi
    // không có láng giềng ở ngoài mảng.
    const left = current[i === 0 ? 0 : i - 1];
    const center = current[i];
    const right = current[i === n - 1 ? n - 1 : i + 1];
    next[i] = (left + center + right) / 3;
  }
}

function stepStencil(
  current: Float64Array,
  workers: number
): Float64Array {
  const next = new Float64Array(current.length);
  for (const part of makePartitions(current.length, workers)) {
    averageNeighborsOwned(current, next, part);
  }
  return next;
}

console.log(Array.from(stepStencil(
  Float64Array.from([3, 6, 9, 12]), 2
)));
// [4, 6, 9, 11]
```

Với `current = [3,6,9,12]`, quy tắc biên dùng `[3,3,6]` cho phần tử đầu và `[9,12,12]` cho phần tử cuối. Kernel có thể đọc input bên ngoài core, nhưng quyền ghi vẫn được giới hạn vào `next[part.start..part.end)`.

**Điều kiện quan trọng:** muốn kết quả tương đương giữa một worker và nhiều worker, mọi worker phải tính trên **cùng snapshot đầu vào**. Đây là ví dụ rõ ràng cho việc **phân tách quyền đọc và quyền ghi**: quyền đọc có thể rộng, nhưng quyền ghi phải có owner rõ.

## 11. Kết hợp kết quả: reduction và thứ tự số học

Với nhiều worker tính subtotal từ các partition, có thể dùng **reduction**:

```ts
function sumPart(
  values: Float64Array,
  part: Partition
): number {
  let sum = 0;
  for (let i = part.start; i < part.end; i++) {
    sum += values[i];
  }
  return sum;
}

function sumPartitioned(
  values: Float64Array,
  workers: number
): number {
  const partials = makePartitions(values.length, workers)
    .map((part) => ({
      id: part.id,
      value: sumPart(values, part),
    }));

  // Ghép theo id để kết quả không phụ thuộc thứ tự
  // worker hoàn thành trong triển khai song song.
  partials.sort((a, b) => a.id - b.id);
  let result = 0;
  for (const item of partials) result += item.value;
  return result;
}
```

Mỗi worker chỉ ghi **một subtotal riêng**. Main kết hợp các kết quả sau khi tất cả đã hoàn thành, không cần nhiều worker cùng tăng `globalSum`.

### Cẩn thận với tính kết hợp của phép toán

Với số nguyên nhỏ và không tràn, cộng các subtotal thường đơn giản. Với **floating point**, phép cộng không có tính kết hợp tuyệt đối:

\[
(a+b)+c\ \ne\ a+(b+c)
\]

Ví dụ số rất lớn và rất nhỏ có thể bị làm tròn khác nhau khi thay thứ tự cộng. Vì vậy:

- Nếu yêu cầu **bit-for-bit reproducibility**, phải cố định cách chia partition và thứ tự reduction hoặc dùng thuật toán số học có quy tắc cụ thể.
- Nếu cho phép sai số, ghi rõ dung sai và kiểm thử trên phân bố dữ liệu thực.
- Không coi khác biệt nhỏ do thứ tự tính là lỗi không đáng quan tâm nếu đó là dữ liệu tiền tệ hoặc khoa học cần tính chính xác nghiêm ngặt.
- `BigInt` hỗ trợ số nguyên lớn nhưng không được trộn trực tiếp với `number`; serialization cũng cần quy tắc riêng.

Một reduction kết hợp phức tạp hơn như histogram, top-K hoặc merge trạng thái còn cần quyết định **giá trị trung lập**, cách gộp và điều kiện idempotency khi retry.

## 12. Sharding theo khóa: dữ liệu liên quan phải đến đúng owner

Chia theo chỉ số phù hợp cho các mảng tính toán. Nhưng ứng dụng có thể có cập nhật theo danh tính:

```text
Command:
  Debit(account-A, 100)
  Credit(account-B, 100)

Owner(account-A) = Worker 1
Owner(account-B) = Worker 3
```

Nếu mỗi worker sở hữu trạng thái của một nhóm tài khoản, hai thay đổi trên **hai owner khác nhau** không tự trở thành một giao dịch nguyên tử. Một thao tác liên quan nhiều partition cần một hợp đồng rõ: phối hợp giao dịch, trạng thái trung gian/compensation, hoặc thiết kế lại ranh giới sao cho những đối tượng phải cập nhật nguyên tử thuộc cùng owner khi khả thi.

### Lợi ích của phân vùng theo khóa

- Mọi command cho một khóa được xử lý tuần tự bởi một owner.
- Tập dữ liệu có thể nằm gần kernel liên quan, hạn chế tranh chấp.
- Có thể scale bằng cách thêm worker nếu phân bố khóa thuận lợi.
- Dễ quy định **chủ thể quyết định phiên bản** của một bản ghi.

### Chi phí và rủi ro

- **Hot key:** một tài khoản hoặc entity nhận quá nhiều cập nhật khiến owner trở thành điểm nghẽn.
- **Cross-partition operation:** cần giao thức phối hợp, không thể chỉ gọi hai hàm độc lập rồi giả định nhất quán.
- **Rebalancing:** chuyển một khóa từ owner cũ sang owner mới cần điểm chuyển giao, phiên bản và xử lý thông điệp đến muộn.
- **Idempotency:** retry hoặc message bị gửi lại không được tạo tác động lặp ngoài ý muốn.
- **Ordering:** hàng đợi bảo đảm thứ tự cho một khóa hay chỉ cho toàn partition? Cần xác định cụ thể.

Phân vùng theo khóa là **cách giảm chia sẻ mutable state**, không xóa bỏ yêu cầu transaction hoặc nhất quán nghiệp vụ.

## 13. Rebalance và chuyển quyền sở hữu

Khi hệ thống tăng/giảm số worker hoặc một partition quá tải, có thể cần **chuyển owner**. Quy trình này phức tạp hơn việc đổi hàm hash:

```mermaid
flowchart TD
    A["Owner cũ đang xử lý partition"] --> B["Tạm dừng nhận ghi mới hoặc đánh dấu epoch"]
    B --> C["Chốt các lệnh trước điểm chuyển"]
    C --> D["Chuyển snapshot + phiên bản + trạng thái cần thiết"]
    D --> E["Owner mới xác nhận sẵn sàng"]
    E --> F["Đổi routing cho command mới"]
    F --> G["Xử lý command đến muộn theo epoch/version"]
```

Một triển khai có thể dùng log/stream để bắt kịp các thay đổi xảy ra trong lúc chuyển. Dù chọn quy trình nào, cần đảm bảo:

1. **Không có hai owner cùng chấp nhận ghi** vào cùng trạng thái tại một thời điểm logic.
2. Không bỏ mất các command đã nhận nhưng chưa xử lý.
3. Message cũ mang epoch/version không được áp dụng sai vào owner mới.
4. Nếu chuyển thất bại, có cách xác định owner hợp lệ và phục hồi.

Một kỹ thuật là gắn **partition epoch** hoặc lease vào quyền sở hữu. Khi epoch thay đổi, lệnh từ owner cũ phải bị chặn theo quy tắc. **Đây chỉ là khung thiết kế**; các hệ phân tán thực tế cần giao thức phù hợp với yêu cầu nhất quán và khả năng thất bại.

## 14. Load balancing: chia đều số phần tử chưa chắc chia đều công việc

Nếu mỗi phần tử cần gần cùng số phép toán, chia các đoạn liên tiếp đều nhau là hợp lý. Nhưng workload có thể có chi phí thay đổi:

| Phân bố công việc | Vấn đề | Cách cân nhắc |
|---|---|---|
| Mọi phần tử có chi phí gần bằng nhau | Ít mất cân bằng | Static equal partitions |
| Một số phần tử xử lý nặng hơn | Worker nhận phần nặng hoàn thành muộn | Chia nhiều chunk nhỏ hơn số worker |
| Có vài hot keys | Owner của hot key thành bottleneck | Tối ưu hot-key path; thay chiến lược partition nếu nghiệp vụ cho phép |
| Công việc có độ dài không dự đoán được | Khó cân bằng bằng phân đoạn cố định | Task queue / work stealing với ownership rõ |
| Kernel cần halo lớn | Tăng đọc lặp/trao đổi dữ liệu | Chọn chunk đủ lớn để giảm halo overhead |
| Cập nhật liên tục thay đổi topology | Cần xây lại partition nhiều lần | Dùng scheduling theo epoch/tick |

### Work stealing không phải cho hai worker cùng ghi một vùng

**Work stealing** thường có nghĩa worker rảnh lấy một **task chưa được nhận** từ queue của worker khác. Khi task được lấy, **quyền ghi vùng gắn với task phải chuyển độc quyền**. Không được hiểu là worker thứ hai có thể bắt đầu xử lý một chunk mà worker thứ nhất đang ghi dở.

Đối với bài toán độc lập theo phần tử, có thể chia 1.000.000 phần tử thành 1.000 chunk và để 8 worker nhận các chunk từ một queue. Mỗi chunk chỉ được giao cho một worker tại một thời điểm; kết quả gắn với `chunkId`/`start` để ghép sau. Điều này có thể cân bằng tải tốt hơn 8 chunk cố định, nhưng tăng overhead điều phối.

Khi task bị timeout hoặc worker chết, phải biết nó **đã commit** hay chưa. Nếu không, phát lại task có thể ghi đè output hoặc tạo side effect hai lần. Trong các kernel ghi vào vùng kết quả chưa công bố, có thể dễ retry hơn vì kết quả cũ chưa được commit; với giao dịch bên ngoài, cần idempotency/transaction.

## 15. False sharing: vùng ghi logic khác nhau vẫn có thể cạnh tranh cache line

Hai worker có thể ghi hai **phần tử khác nhau** nhưng các phần tử nằm trên **cùng cache line**. Cơ chế nhất quán cache có thể khiến dòng dữ liệu di chuyển qua lại giữa các core; đây là **false sharing**.

```text
Cache line minh họa:
+----------------+----------------+
| counter worker A | counter worker B |
+----------------+----------------+

A và B ghi hai biến logic khác nhau,
nhưng cùng nằm trong một cache line.
```

Phân vùng theo đoạn chỉ số liên tiếp thường hạn chế tình huống này **ở phần lớn các phần tử bên trong từng vùng**, nhưng **ranh giới partition** vẫn có thể cắt ngang cache line. Nếu nhiều worker liên tục cập nhật các counter liền nhau, false sharing có thể đáng kể hơn so với một kernel chỉ ghi mỗi phần tử một lần.

Các lựa chọn cần đo:

- Đặt counter theo worker trên các dòng cache khác nhau nếu thực sự đo thấy tranh chấp.
- Mỗi worker giữ subtotal trong thanh ghi hoặc vùng riêng, giảm số lần ghi shared memory.
- Chọn ranh giới chunk phù hợp alignment khi layout và phần cứng cho phép.
- Dùng reduction sau khi hoàn thành thay cho cập nhật một counter toàn cục.

**Cảnh báo:** padding mọi vùng dữ liệu có thể làm tăng memory footprint, giảm spatial locality và băng thông hiệu dụng. Không nên tự khẳng định false sharing là nguyên nhân chỉ từ việc có nhiều thread. Dùng profiler/counters và benchmark trên máy mục tiêu khi cần xác minh.

## 16. Đồng bộ theo pha và double buffering

Đối với các system độc lập, quy tắc **barrier** giúp tránh việc consumer đọc output khi mới xử lý xong một số partition:

```text
Pha 1: Nhận snapshot đầu vào version = t
  Worker 0 xử lý P0
  Worker 1 xử lý P1
  Worker 2 xử lý P2

Barrier: mọi worker hoàn thành và báo trạng thái

Pha 2: Kiểm tra kết quả → công bố version = t+1

Pha 3: Các system đọc version mới
```

Nếu worker thất bại giữa pha 1, hệ thống phải chọn chính sách:

- **Fail whole batch:** không công bố output; làm lại từ snapshot ổn định.
- **Retry một partition:** chỉ khi task idempotent và output của partition được ghi đè an toàn trước commit.
- **Trả kết quả từng phần:** chỉ nếu hợp đồng nghiệp vụ cho phép partial results và consumer biết phần nào chưa xong.

### Double buffering

Với mô phỏng, sử dụng hai buffer `current` và `next` có thể làm hợp đồng rất rõ:

1. Mọi worker đọc `current` của tick t.
2. Worker `i` ghi đúng phần `next` mà nó sở hữu.
3. Barrier và validate kết quả.
4. Swap tên `current` và `next`; không copy nếu ownership cho phép.
5. Tick t+1 chỉ bắt đầu khi snapshot mới đã được công bố.

Một buffer sau khi swap thành `next` sẽ được **ghi đè lại ở tick sau**; không được giữ view cũ bên ngoài nếu ứng dụng hứa dữ liệu đó bất biến. Nếu cần snapshot lịch sử, phải copy, reference-count, copy-on-write hoặc có giao thức lifetime riêng.

**Nguyên tắc:** atomicity của việc công bố kết quả là vấn đề riêng với việc từng worker ghi an toàn một vùng. Không nên công bố “toàn bộ tick đã xong” nếu chỉ một số partition hoàn thành.

## 17. Hàng đợi, backpressure và hạn chế tài nguyên

Ngay cả khi dữ liệu được chia đúng, hệ thống có thể quá tải nếu producer gửi task nhanh hơn worker xử lý:

```text
Producer → queue → Worker pool → result queue → Consumer
             ^                          |
             |-------- backpressure ----|
```

Một hàng đợi **không giới hạn** có thể khiến RAM tăng, giữ hàng nghìn snapshot cũ hoặc tăng latency chờ. Vì vậy cần xác định:

- **Số task tối đa** đang chờ và đang chạy.
- **Dung lượng batch/chunk** và kích thước bộ đệm có thể giữ đồng thời.
- **Quy tắc khi queue đầy:** chờ, giảm tốc producer, từ chối, gộp hoặc bỏ theo chính sách nghiệp vụ.
- **Cancellation:** yêu cầu đã hủy có làm worker dừng không, và khi nào có thể thu hồi buffer?
- **Deadline:** kết quả của snapshot quá cũ có còn ý nghĩa không?
- **Thứ tự:** có phải giữ thứ tự toàn bộ, theo partition hay theo khóa?
- **Retry:** task phải có ID và quy tắc idempotency/commit.

Đối với data pipeline và ECS, xử lý theo lô thường giúp giảm overhead điều phối và tận dụng locality. Nhưng batch quá lớn có thể tăng thời gian một task chiếm worker, làm giảm tính công bằng, tăng độ trễ đuôi và khiến việc hủy khó khăn hơn. Batch size và queue depth cần được đo theo workload thực.

## 18. Mô hình hiệu năng: song song không đồng nghĩa nhanh gấp số worker

Một mô hình định hướng cho tổng thời gian:

\[
T_P \approx T_{\mathrm{prepare}}
 + T_{\mathrm{partition}}
 + \max_j T_{\mathrm{work},j}
 + T_{\mathrm{sync}}
 + T_{\mathrm{combine}}
\]

Trong đó `T_work,j` là thời gian hoàn thành của worker `j`. Mô hình nhấn mạnh **worker chậm nhất quyết định thời gian pha xử lý**, và chi phí chuẩn bị/phân phối/kết hợp có thể rất đáng kể.

Với phần tuần tự chiếm tỷ lệ `s`, theo Amdahl, giới hạn tăng tốc lý tưởng với `P` worker là:

\[
S(P) \le \frac{1}{s + (1-s)/P}
\]

Ví dụ nếu `s = 0.2` và `P = 4`:

\[
S(4) \le \frac{1}{0.2 + 0.8/4} = 2.5
\]

Đây là mô hình đơn giản, **chưa tính** overhead, contention, memory bandwidth hay chênh lệch tải. Kết quả thực có thể thấp hơn, thậm chí **chậm hơn một luồng**.

### Băng thông bộ nhớ là tài nguyên chia sẻ

Giả sử quét một triệu số `Float64Array`, phần dữ liệu thô cần đọc là khoảng **8.000.000 byte (~7,63 MiB)**. Chia cho bốn worker **không làm biến mất tổng byte cần đọc**. Nếu mỗi worker nhận một phần tư, mỗi phần có khoảng 2.000.000 byte, nhưng các worker vẫn chia sẻ băng thông RAM/cache và bộ điều khiển bộ nhớ.

Nếu còn copy buffer trước khi gửi worker hoặc ghi lại toàn bộ output, lượng byte truyền thực tế tăng. Với workload bị giới hạn bởi băng thông, thêm core sau một ngưỡng có thể không tăng throughput.

### NUMA và đặt dữ liệu

Trên máy nhiều NUMA node, một worker truy cập vùng nhớ được cấp ở node xa có thể gặp độ trễ/băng thông khác với truy cập local. Cố định thread và đặt dữ liệu có thể có lợi ở một số workload, nhưng cũng tăng độ phức tạp. **Không suy ra phải dùng NUMA-aware partition từ lý thuyết** nếu chưa thấy đây là nút thắt trên môi trường mục tiêu.

## 19. Benchmark đúng để so sánh các chiến lược ownership

Muốn biết chia dữ liệu có cải thiện hiệu năng không, hãy so sánh **cùng một nhiệm vụ**, với cùng dữ liệu, cùng đầu ra và cùng giới hạn bộ nhớ.

| Phép đo | Điều cần quan sát |
|---|---|
| **Sequential baseline** | Thời gian một worker xử lý toàn bộ dữ liệu |
| **Partitioned sequential** | Overhead chia chunk/ghép output khi chưa song song |
| **Parallel actual** | Startup, queue, transfer/clone/shared memory, worker work, barrier |
| **Batch size** | Các chunk 1K, 10K, 100K hay theo workload |
| **Worker count** | 1, 2, 4, 8... theo số core và giới hạn bộ nhớ |
| **Mật độ/tính bất đều** | Phần tử đồng nhất, hot keys, các chunk tốn thời gian khác nhau |
| **Tail latency** | p50/p95/p99, độ trễ chờ queue và lỗi worker |
| **Bộ nhớ và GC** | Peak RAM, số copy, allocation, retained buffers |
| **Correctness** | Kết quả tương đương với baseline ở nhiều partition |
| **Concurrency** | Race, double write, stale snapshot, false sharing, idempotency |

Một phép thử worker có thể có **kernel nhanh** nhưng tổng thời gian chậm vì khởi tạo thread và copy chunk. Cần ghi rõ đang đo **kernel-only** hay **end-to-end**, và nếu đo end-to-end phải tính đủ chuẩn bị → giao task → xử lý → ghép → công bố.

### Nên đo nhiều kích thước

```text
N:             100      10.000     1.000.000     10.000.000
1 worker:      đo         đo           đo              đo
2 workers:     đo         đo           đo              đo
4 workers:     đo         đo           đo              đo
8 workers:     đo         đo           đo              đo
Peak memory:   đo         đo           đo              đo
Correctness:   PASS/FAIL cho mọi cấu hình
```

Không điền số dự đoán thay cho kết quả. Tốc độ có thể đổi theo kích thước, phân bố dữ liệu, runtime/JIT, GC, scheduler, turbo/throttling và phần cứng. Benchmark phải được lặp lại; không khẳng định “4 worker nhanh hơn 4 lần” khi chưa có số đo tương ứng.

## 20. Kiểm thử bất biến và xử lý lỗi đồng thời

Những lỗi truy cập sai partition thường khó tái tạo vì phụ thuộc lịch chạy. Do đó, **thiết kế bất biến test được** ngay cả khi chạy tuần tự:

### Kiểm tra bao phủ và không xử lý trùng

```ts
function assertPartitionCoverage(
  total: number,
  parts: ReadonlyArray<Partition>
): void {
  const visits = new Uint8Array(total);

  for (const part of parts) {
    if (part.start < 0 ||
        part.end > total ||
        part.start >= part.end) {
      throw new Error("Phạm vi partition không hợp lệ");
    }
    for (let i = part.start; i < part.end; i++) {
      if (visits[i] !== 0) {
        throw new Error("Phần tử bị giao hai lần");
      }
      visits[i] = 1;
    }
  }

  for (let i = 0; i < total; i++) {
    if (visits[i] !== 1) {
      throw new Error("Thiếu phần tử được xử lý");
    }
  }
}

for (let n = 0; n <= 100; n++) {
  for (let p = 1; p <= 12; p++) {
    assertPartitionCoverage(n, makePartitions(n, p));
  }
}
```

Test này chứng minh cấu trúc partition không bỏ sót hoặc giao trùng với những kích thước đã thử. Nó **không chứng minh worker thật tuân thủ quyền ghi**: cần thêm kiểm tra theo integration, stress và concurrency.

### Những ca kiểm tra khác

| Ca test | Điều cần xác minh |
|---|---|
| `n=0`, `n < workers` | Không tạo task sai, không chia cho 0 |
| N không chia hết P | Phần dư được giao đúng một lần |
| Worker kết thúc lệch thứ tự | Kết quả ghép bằng partition ID/range, không bằng thời điểm hoàn tất |
| Worker lỗi giữa chừng | Không công bố output không đầy đủ |
| Retry một partition | Không nhân đôi side effect và không ghi ra snapshot cũ |
| Halo tại biên chunk | Kết quả giống một worker trên cùng snapshot |
| In-place versus double buffer | Phát hiện khác biệt do phụ thuộc giữa phần tử |
| `subarray` và transfer | Không chuyển/detach nhầm toàn bộ backing buffer |
| Shared counter | Dùng atomic hoặc reduction; không mất lượt tăng |
| Structural change ECS | Entity/offset không bị đọc nhầm sau compact/move |
| Rebalance theo khóa | Không hai owner cùng commit và không mất command |
| Cancellation | Bộ đệm chỉ được tái sử dụng khi worker đã thực sự dừng |

**Stress test không thay thế thiết kế đúng.** Một data race có thể không lộ trong hàng triệu lượt chạy trên một máy nhưng xảy ra ở máy khác. Cần thiết kế quyền sở hữu, synchronization và memory ordering trước, rồi dùng test để kiểm chứng các bất biến đó.

## 21. Các sai lầm thường gặp

**“Chia mảng thành bốn đoạn là đã song song.”** Không. Phải có worker/luồng thực sự chạy đồng thời và môi trường cho phép; code xử lý lần lượt các partition vẫn là tuần tự.

**“Hai `subarray` không chồng lấn nghĩa là hai buffer độc lập.”** Không. Chúng có thể dùng chung backing `ArrayBuffer`; ownership là hợp đồng truy cập, không phải bản sao vật lý.

**“Chuyển `view.buffer` chỉ chuyển phần tử trong view.”** Không. `view.buffer` có thể là buffer toàn mảng; transfer làm sender mất quyền truy cập vào backing store đó.

**“Các worker ghi index khác nhau thì chắc chắn không có race.”** Chưa đủ. Có thể có shared counters, map, side effect hoặc nguồn đang bị sửa; phải kiểm tra toàn bộ read/write sets.

**“Mọi dữ liệu có liên quan chỉ được đọc bởi một worker.”** Không. Dữ liệu **bất biến** có thể được chia sẻ để đọc; nhiều worker chỉ cần độc lập ở quyền ghi.

**“Snapshot bất biến là cùng một mảng mutable nhưng ai cũng hứa không sửa.”** Lời hứa phải được thực thi qua quyền sở hữu, API, chuyển buffer hoặc đồng bộ; `Readonly` của TypeScript không tự đóng băng typed array ở runtime.

**“Atomic counter giải quyết toàn bộ race.”** Không. Atomics áp dụng cho những thao tác và loại dữ liệu được hỗ trợ; transaction gồm nhiều trường vẫn cần thiết kế riêng.

**“Work stealing cho phép lấy phần đang được worker khác xử lý.”** Không. Nó chỉ an toàn khi task chưa được owner khác xử lý hoặc quyền đã được chuyển giao có kiểm soát.

**“Tăng số worker làm throughput tăng tuyến tính.”** Không. Chi phí phối hợp, lệch tải, băng thông, NUMA và phần tuần tự giới hạn speedup.

**“Phân chia theo entity ID đồng nghĩa mọi lệnh liên quan nhiều ID đã nhất quán.”** Không. Cross-partition transaction phải được xử lý riêng.

**“Kernel đã ghi xong một nửa thì consumer có thể dùng như kết quả toàn batch.”** Chỉ khi hợp đồng hỗ trợ kết quả từng phần và đánh dấu phần nào đã hoàn thành; không được công bố nhầm snapshot chưa đồng bộ.

**“Hai phép reduction song song luôn cho kết quả số thực đúng y hệt bản tuần tự.”** Không. Thứ tự cộng khác nhau có thể thay đổi làm tròn; cần xác định hợp đồng về độ chính xác và tính tái lập.

## 22. Bài tập và tình huống áp dụng

### Tình huống A — Cập nhật vị trí một triệu entity

Một game có 1.000.000 entity, mỗi entity cập nhật `x/y` chỉ từ `x/y/vx/vy` của chính nó. Bạn sẽ phân quyền dữ liệu thế nào cho bốn worker?

> **Gợi ý:** Chia các khoảng nửa mở không trùng, mỗi worker đọc snapshot và chỉ ghi `nextX/nextY` của khoảng đó. Barrier trước khi swap buffer. Test cả N không chia hết P và trường hợp worker lỗi.

### Tình huống B — Lọc bằng stencil có hàng xóm

Một phép làm mượt đọc `current[i-1]` và `current[i+1]`. Worker đang xử lý `[100,200)` cần đọc `current[99]` và `current[200]`. Điều này có vi phạm ownership?

> **Gợi ý:** Không, nếu `current` là snapshot bất biến và worker chỉ **ghi** `next[100..200)`. Đó là halo read. Vi phạm xuất hiện nếu worker sửa input mà hàng xóm cũng đang dùng hoặc ghi ra ngoài core.

### Tình huống C — Hai tài khoản thuộc hai shard

Ứng dụng chuyển tiền từ tài khoản A ở shard 1 sang B ở shard 3. Nhóm muốn chạy debit và credit cùng lúc vì mỗi shard có owner riêng. Đã đủ an toàn chưa?

> **Gợi ý:** Chưa. Hai owner riêng ngăn ghi đè trên từng tài khoản nhưng không làm chuyển khoản trở thành giao dịch nguyên tử. Cần transaction/coordinator hoặc hợp đồng nghiệp vụ phân tán phù hợp, cùng idempotency và phục hồi lỗi.

### Tình huống D — Shared counter bị mất cập nhật

Tám worker xử lý tám đoạn khác nhau rồi đồng thời gọi `counter[0]++` trên một shared buffer. Giá trị cuối nhỏ hơn tổng số phần tử. Cách giải quyết?

> **Gợi ý:** Không dùng phép tăng thường trên trạng thái chia sẻ. Tính localCount rồi reduce ở main, hoặc dùng `Atomics.add` trên loại integer typed array được hỗ trợ khi thực sự cần shared counter. Đo contention.

### Tình huống E — Worker chậm do dữ liệu lệch

Trong tám partition cùng số entity, một partition chứa nhiều entity AI phức tạp khiến các worker còn lại phải chờ barrier. Có thể làm gì?

> **Gợi ý:** Chia thành nhiều chunk nhỏ hơn số worker, task queue/work stealing với quyền ghi độc quyền, hoặc đặt trọng số theo chi phí. Không tự giao cùng chunk cho hai worker đang xử lý.

### Tình huống F — Chuyển `subarray.buffer` qua Worker

Main có `Float64Array` 1.000.000 phần tử, tạo `subarray(0, 1000)` rồi transfer `subarray.buffer`. Sau đó main truy cập source và gặp buffer bị detach. Vì sao?

> **Gợi ý:** `subarray` là view dùng chung backing store; `.buffer` là toàn bộ buffer. Copy đúng chunk bằng `slice` trước khi transfer, hoặc đổi thiết kế ownership/shared memory có kiểm soát.

### Tình huống G — Cancellation giữa lúc ghi output

Worker đang ghi `next` của partition P2 thì request bị hủy. Main muốn tái sử dụng buffer cho request mới ngay. Có an toàn không?

> **Gợi ý:** Không, nếu worker có thể còn ghi. Cần hủy/đợi worker xác nhận dừng hoặc dùng buffer generation mới; chỉ thu hồi vùng nhớ sau khi ownership thật sự được chuyển về.

### Tình huống H — Tăng số worker nhưng chậm hơn

Một vòng lặp quét typed array chạy nhanh trên một worker; tám worker chậm hơn, dù CPU nhiều core. Nguyên nhân có thể là gì?

> **Gợi ý:** Dữ liệu quá nhỏ, khởi tạo worker/clone/transfer đắt, memory bandwidth đã bão hòa, false sharing, chunk quá nhỏ hoặc scheduler overhead. Đo worker startup, kernel-only và end-to-end theo kích thước.

## 23. Checklist triển khai phân vùng có quyền sở hữu độc lập

1. **Xác định dữ liệu nào phải biến đổi:** read/write sets của mỗi system, bao gồm mọi side effect.
2. **Chọn trục chia phù hợp:** khoảng chỉ số, khóa nghiệp vụ, ECS chunk hoặc task độc lập.
3. **Định nghĩa owner:** ai được ghi mỗi vùng, trong pha nào, khi nào chuyển giao?
4. **Tính toàn vẹn partition:** không giao trùng, không bỏ sót, các khoảng nửa mở hợp lệ.
5. **Công bố snapshot đọc:** input không bị sửa trong khi worker dùng; với halo phải dùng cùng phiên bản.
6. **Chọn cơ chế bộ nhớ:** copy, transfer hay shared; hiểu chính xác lifetime của buffer/view.
7. **Định nghĩa kết quả:** output của mỗi worker ở đâu, cách ghép và phiên bản của nó.
8. **Thiết lập barrier:** không đọc hoặc swap output trước khi mọi worker cần thiết hoàn thành.
9. **Xử lý dữ liệu liên partition:** halo read, cross-key transaction, reduction và ordering.
10. **Kiểm soát structural changes:** ECS component/offset và index không thay đổi giữa pha nếu không được phép.
11. **Thiết kế lỗi và cancellation:** partial output, retry, idempotency, timeout, thu hồi buffer.
12. **Giới hạn queue và batch:** backpressure, memory budget và độ trễ giữa các task.
13. **Kiểm tra false sharing và cân bằng tải:** chỉ tối ưu khi profile cho thấy là nút thắt.
14. **Benchmark có baseline:** tính cả partition, transfer/copy, execution, sync và combine.
15. **Giữ API tường minh:** các chi tiết offset, thread và storage không rò vào lớp nghiệp vụ nếu không cần.

## Kết luận

**Chia tập dữ liệu thành các phần có quyền sở hữu độc lập** giúp biến một bài toán đồng thời khó kiểm soát thành những phép xử lý với **phạm vi đọc/ghi rõ ràng**. Mỗi partition có thể được xử lý như một nhiệm vụ nhận snapshot, chỉ ghi vùng kết quả được giao và công bố sau điểm đồng bộ. Với dữ liệu liên tục và các kernel độc lập, cách làm này phù hợp với SoA, ECS, batching và có thể tận dụng nhiều core khi workload đủ lớn.

Tuy vậy, **ownership là hợp đồng cần được thực thi**, không phải đặc tính tự động của một mảng đã cắt. `subarray` có thể cùng backing buffer; shared counter vẫn có race; halo cần snapshot; worker lỗi cần rollback/retry; các thao tác liên quan nhiều partition cần đồng bộ hoặc giao thức riêng. Phải đo chi phí giao task, copy/transfer, load balancing, băng thông và phần việc tuần tự thay vì giả định càng nhiều worker càng nhanh. Trong DOP, việc biểu diễn rõ dữ liệu và quyền sở hữu làm trạng thái biến đổi dễ lý giải; trong DOD, bố trí và lập lịch theo mẫu truy cập giúp tối ưu nơi thật sự cần. **Kết quả tốt là hệ thống vừa đúng và dễ bảo trì, vừa có hiệu năng đã được kiểm chứng trên workload thực tế.**
