# Rào đồng bộ và thứ tự giữa các giai đoạn xử lý

Trong chương **Xử lý đồng thời** của **Data-Oriented Programming (DOP)**, nhiều worker có thể xử lý các phần dữ liệu khác nhau cùng lúc. Nhưng có một câu hỏi còn quan trọng hơn việc chia bao nhiêu worker: **khi nào kết quả của giai đoạn trước thực sự sẵn sàng để giai đoạn sau đọc?**

Ví dụ một mô phỏng chạy theo tick:

1. Nhận lệnh điều khiển và đóng băng dữ liệu đầu vào.
2. Cập nhật vị trí của các thực thể theo từng đoạn.
3. Phát hiện va chạm dựa trên **vị trí mới**.
4. Tổng hợp kết quả, cập nhật trạng thái và phát dữ liệu cho renderer.

Nếu giai đoạn phát hiện va chạm bắt đầu khi một nửa worker chuyển động chưa xong, nó có thể đọc **nửa dữ liệu cũ, nửa dữ liệu mới**. Dù mỗi worker chỉ ghi vùng của mình và không có hai worker ghi cùng một phần tử, kết quả toàn hệ thống vẫn sai do **thứ tự xử lý**.

**Rào đồng bộ** (*barrier*) là một điểm phối hợp: các tác vụ thuộc cùng một giai đoạn phải đạt điều kiện hoàn tất trước khi những tác vụ phụ thuộc được phép bước sang giai đoạn kế tiếp. Khi dùng đúng, barrier kết hợp với **quyền sở hữu dữ liệu**, **snapshot/double buffering** và **hợp đồng đọc/ghi** để bảo đảm không có system nào đọc một phiên bản chưa hoàn chỉnh.

Bài học kết nối DOP — biểu diễn rõ hợp đồng, hạn chế trạng thái biến đổi chia sẻ, tách xử lý khỏi mô hình dữ liệu — với Data-Oriented Design (DOD): bố trí dữ liệu liên tục, tính cục bộ, ECS, batch và SIMD. Mục tiêu không phải đặt thật nhiều barrier, mà là **đặt đúng điểm đồng bộ tối thiểu để giữ kết quả đúng và vẫn tận dụng được xử lý song song**.

**Sau bài học, bạn có thể:** phân biệt barrier với mutex, latch và hàng đợi; dựng đồ thị phụ thuộc giữa các pha; nhận diện RAW/WAR/WAW; dùng snapshot và double buffer; viết ví dụ TypeScript/Node.js có rào thực sự; hiểu quy tắc công bố dữ liệu với `SharedArrayBuffer`/`Atomics`; xử lý lỗi, hủy, worker chậm và kiểm thử kết quả.

## 1. Barrier giải quyết vấn đề gì?

Giả sử `Position` của tám entity được cập nhật theo hai partition:

```text
Giai đoạn MOVE (tick t):

Worker A ghi nextPosition[0..4)
Worker B ghi nextPosition[4..8)

Thời điểm:
  A: [0,1,2,3] đã xong
  B: [4,5] đã xong; [6,7] chưa tính

Nếu COLLISION đọc nextPosition[0..8) ngay lúc này:
  [0,1,2,3,4,5] đã mới
  [6,7] vẫn là giá trị cũ hoặc chưa được khởi tạo
  → Kết quả không đại diện cho một tick nhất quán.
```

Barrier đưa ra quy tắc:

> Chỉ cho phép pha `COLLISION` đọc `nextPosition` sau khi **mọi** tác vụ `MOVE` cần thiết đã hoàn thành thành công, và kết quả đã được công bố theo cơ chế đồng bộ của môi trường.

```mermaid
flowchart TD
    S["Snapshot tick t"] --> A["Move partition A"]
    S --> B["Move partition B"]
    S --> C["Move partition C"]
    A --> X["Barrier: tất cả Move xong"]
    B --> X
    C --> X
    X --> V["Kiểm tra và công bố nextPosition"]
    V --> D["Collision đọc vị trí mới"]
    D --> E["Render / event / tick t+1"]
```

Lưu ý sự khác biệt giữa **worker báo xong** và **công bố kết quả hợp lệ**. Một worker có thể ghi được 90% rồi lỗi; một Promise có thể bị reject trong khi các worker khác vẫn đang chạy. Cần đặt hợp đồng: rào chỉ được vượt khi tất cả tác vụ cần thiết **thành công**, hoặc hệ thống đã xử lý lỗi theo chính sách rõ.

## 2. Phân biệt barrier, mutex, semaphore, latch và message

Các công cụ đồng bộ phục vụ mục đích khác nhau:

| Cơ chế | Trả lời câu hỏi | Dùng khi |
|---|---|---|
| **Barrier** | “Tất cả tác vụ của pha này đã tới điểm đồng bộ chưa?” | Pha B phụ thuộc toàn bộ kết quả pha A |
| **Mutex/lock** | “Ai được truy cập vùng trạng thái cần loại trừ ngay bây giờ?” | Nhiều luồng có thể sửa cùng tài nguyên |
| **Semaphore** | “Đang có bao nhiêu quyền sử dụng tài nguyên?” | Giới hạn kết nối, số job đồng thời |
| **Countdown latch** | “N tác vụ đã báo hoàn thành chưa?” | Đợi một đợt công việc, thường dùng một lần |
| **Future/Promise** | “Tác vụ bất đồng bộ này đã hoàn thành hay thất bại?” | Kết hợp kết quả các lời gọi hoặc worker |
| **Message/queue** | “Dữ liệu hoặc lệnh đã được gửi/nhận?” | Trao đổi qua ranh giới owner |
| **Atomic operation** | “Thao tác trên một ô chia sẻ có tính nguyên tử/ordering gì?” | Flag, counter, state machine đồng bộ |

Một barrier có thể được xây từ latch, Promise, message hoặc atomic primitives; tên gọi không nhất thiết tương ứng một API duy nhất. **Barrier không phải khóa**: sau barrier, nhiều tác vụ vẫn có thể chạy song song nếu tập ghi của chúng không xung đột. Ngược lại, chỉ có mutex bảo vệ một phép ghi **không bảo đảm** tất cả tác vụ giai đoạn trước đã hoàn tất.

**Phân biệt barrier với fence phần cứng:** “memory fence”/hàng rào thứ tự bộ nhớ là primitive về thứ tự quan sát các phép đọc/ghi, khác với việc **đợi mọi worker**. Trong một shared-memory runtime, barrier đúng thường cần **cả điều kiện hoàn thành lẫn cơ chế công bố/nhìn thấy bộ nhớ**. Không được dùng tên “barrier” để bỏ qua chi tiết memory ordering.

## 3. Phụ thuộc RAW, WAR, WAW quyết định thứ tự pha

Để chọn pha nào có thể chạy đồng thời, lập bảng **tập đọc (R)** và **tập ghi (W)**. Ba dạng phụ thuộc cơ bản:

- **RAW — Read After Write:** B đọc dữ liệu được A ghi. Nếu B cần **giá trị mới**, A phải hoàn thành/công bố trước B.
- **WAR — Write After Read:** B sẽ ghi một vùng mà A còn cần đọc **phiên bản cũ**. B phải chờ A xong, hoặc A phải đọc một snapshot khác.
- **WAW — Write After Write:** A và B cùng ghi một vùng. Cần quyết định thứ tự/owner, tránh kết quả phụ thuộc lịch chạy.

| Ví dụ | Phụ thuộc | Nguy cơ nếu chạy sai |
|---|---|---|
| Move ghi `nextPosition`, Collision đọc `nextPosition` | RAW | Collision đọc vị trí chưa hoàn tất |
| Render đang đọc `currentPosition`, tick mới ghi đè `currentPosition` | WAR | Renderer thấy ảnh nửa cũ nửa mới |
| Hai system cùng ghi `Health` | WAW | Lost update hoặc kết quả không xác định |
| Hai worker đọc `currentPosition`, ghi các phần `nextPosition` không chồng lấn | Không có xung đột trên các vùng đã nêu | Có thể chạy song song với snapshot bất biến |
| Damage đọc `HealthSnapshot`, Movement chỉ ghi `NextPosition` | Không xung đột trên hai output | Có thể chạy song song nếu không có side effect khác |

Điều kiện đơn giản để hai task A và B không xung đột truy cập cùng trạng thái mutable là:

\[
W_A\cap W_B=\varnothing,\quad
W_A\cap R_B=\varnothing,\quad
W_B\cap R_A=\varnothing.
\]

Trong thực tế, cần tính cả **aliasing** và side effect: hai biến có thể cùng trỏ vào một buffer, một system còn ghi logger/index/queue, hoặc hai entity tham chiếu cùng một đối tượng con. Điều kiện trên chỉ giúp nếu **R/W được khai báo đầy đủ** và snapshot đã được công bố đúng.

## 4. Xây DAG thay vì tạo barrier sau mọi hàm

Không phải giai đoạn nào cũng cần chờ toàn bộ hệ thống. Có thể xây **đồ thị có hướng không chu trình** (*DAG*) của các tác vụ; cạnh `A → B` nghĩa B chỉ được bắt đầu sau khi A hoàn thành theo hợp đồng.

Ví dụ:

```mermaid
flowchart TD
    I["Input snapshot"] --> M["Movement"]
    I --> H["Damage"]
    I --> U["UI metadata lookup"]
    M --> X["Collision"]
    X --> P["Commit simulation snapshot"]
    H --> P
    P --> R["Render"]
    U --> R
```

Ở đây `Movement` và `Damage` có thể chạy đồng thời nếu tập ghi độc lập. `Collision` phụ thuộc `Movement`, nhưng **không cần chờ `UI metadata lookup`**. `Render` chờ kết quả cần thiết từ `Commit` và metadata.

### Quy tắc dựng đồ thị

1. Liệt kê **output có ý nghĩa** của từng tác vụ, không chỉ tên hàm.
2. Liệt kê R/W sets, phiên bản đầu vào và side effect.
3. Thêm cạnh khi tác vụ sau cần dữ liệu mới hoặc sự bảo đảm thứ tự từ tác vụ trước.
4. Cho phép các node không có phụ thuộc chung chạy đồng thời, có giới hạn tài nguyên.
5. Phát hiện chu trình: nếu A phải chờ B và B phải chờ A, cần đổi cách chia hoặc hợp đồng pha.
6. Quy định **điểm commit** của snapshot chung; không để consumer vô tình đọc trạng thái đang xây.

Một barrier toàn cục sau mỗi bước dễ giải thích nhưng có thể khiến các system độc lập đợi nhau vô ích. Một scheduler theo DAG cho phép **đồng bộ tại các điểm phụ thuộc thực sự**, dù chi phí điều phối của nó cũng cần đo.

## 5. Hợp đồng cho một giai đoạn xử lý

Để một pha có thể chạy đồng thời một cách dự đoán được, hãy mô tả:

| Thuộc tính | Ví dụ giai đoạn Move |
|---|---|
| **Phase ID** | `MOVE` |
| **Tick/epoch** | `t = 104` |
| **Input version** | `Position@104`, `Velocity@104` |
| **Read set** | `current.x/y/vx/vy` |
| **Write set** | `next.x/y` ở partition được giao |
| **Ownership** | Mỗi khoảng output chỉ có một writer |
| **Precondition** | Cột cùng độ dài, `dt` hợp lệ, không đổi topology giữa pha |
| **Completion** | Mọi partition báo thành công, output đủ phần tử |
| **Publish** | Sau barrier, công bố `Position@105` |
| **Failure policy** | Không công bố tick mới nếu bất kỳ partition bắt buộc nào lỗi |

**Version/epoch** giúp tránh dùng nhầm kết quả đến trễ của tick trước. Một thông điệp `done(partition=2)` chưa đủ nếu scheduler đã chuyển sang tick khác; nên nhận dạng cả `phaseId`, `tick` và `partitionId` trong môi trường có hàng đợi, retry hoặc nhiều yêu cầu cùng tồn tại.

Đây là ứng dụng của DOP: dữ liệu, quyền sở hữu và kết quả trở thành **hợp đồng tường minh**, không phụ thuộc vào việc người viết code “nhớ” rằng một bước phải chạy sau bước khác.

## 6. Phản ví dụ: cập nhật tại chỗ làm phụ thuộc lịch chạy

Giả sử ta muốn làm mượt một dãy một chiều:

\[
\operatorname{next}[i]=
\frac{\operatorname{current}[i-1]+\operatorname{current}[i]+\operatorname{current}[i+1]}{3}.
\]

Tại hai biên, lấy chính phần tử biên khi không có láng giềng. **Mọi phần tử của `next` phải được tính từ cùng một snapshot `current`**.

### 6.1. Sai khi ghi ngay vào chính mảng đang đọc

```ts
function smoothInPlaceIncorrectly(values: Float64Array): void {
  const n = values.length;
  for (let i = 0; i < n; i++) {
    const left = values[i === 0 ? 0 : i - 1];
    const center = values[i];
    const right = values[i === n - 1 ? n - 1 : i + 1];
    values[i] = (left + center + right) / 3;
  }
}

const wrong = Float64Array.from([3, 6, 9, 12]);
smoothInPlaceIncorrectly(wrong);
console.log(Array.from(wrong));
// Không phải [4,6,9,11]: phần tử sau đã đọc giá trị bị cập nhật.
```

Khi tính vị trí `i = 1`, `values[0]` đã đổi thành 4, không còn là 3 của snapshot cũ. Với nhiều worker, việc đọc/ghi đan xen làm kết quả còn khó dự đoán hơn. **Mutex từng phần tử không tự sửa được sai lầm ngữ nghĩa này**: thuật toán cần đọc đồng nhất một phiên bản dữ liệu.

### 6.2. Đúng hơn: snapshot đầu vào và buffer đầu ra riêng

```ts
function smoothOwnedRange(
  current: Float64Array,
  next: Float64Array,
  start: number,
  end: number
): void {
  const n = current.length;
  if (next.length !== n ||
      !Number.isSafeInteger(start) ||
      !Number.isSafeInteger(end) ||
      start < 0 || start > end || end > n) {
    throw new Error("Range hoặc buffer không hợp lệ");
  }
  if (current.buffer === next.buffer) {
    throw new Error("Input và output phải có backing buffer riêng");
  }
  for (let i = start; i < end; i++) {
    const left = current[i === 0 ? 0 : i - 1];
    const center = current[i];
    const right = current[i === n - 1 ? n - 1 : i + 1];
    next[i] = (left + center + right) / 3;
  }
}

function smoothSnapshot(current: Float64Array): Float64Array {
  const next = new Float64Array(current.length);
  smoothOwnedRange(current, next, 0, current.length);
  return next;
}

console.log(Array.from(
  smoothSnapshot(Float64Array.from([3, 6, 9, 12]))
));
// [4,6,9,11]
```

Với `current` không thay đổi và output riêng, mọi phần tử mới dùng giá trị cũ theo đúng yêu cầu. Worker có thể đọc **láng giềng thuộc partition khác (halo)**, miễn chúng cũng thuộc snapshot cũ. Quyền ghi `next` vẫn chỉ dành cho owner của mỗi phần.

**Cảnh báo:** `Readonly` của TypeScript không đóng băng nội dung `Float64Array` ở runtime. Mô hình snapshot chỉ đúng khi ownership/scheduler thật sự ngăn writer khác sửa `current` trong pha đọc.

## 7. Phân vùng theo khoảng và rào ở cuối pha

Một kernel dễ kiểm chứng là bước xử lý từng partition theo khoảng nửa mở `[start, end)`. Các khoảng không chồng lấn; tổng độ dài bằng số phần tử.

```ts
type Range = Readonly<{ start: number; end: number }>;

function splitRanges(n: number, requestedWorkers: number): Range[] {
  if (!Number.isSafeInteger(n) || n < 0 ||
      !Number.isSafeInteger(requestedWorkers) ||
      requestedWorkers <= 0) {
    throw new Error("Kích thước hoặc số worker không hợp lệ");
  }
  if (n === 0) return [];

  const count = Math.min(n, requestedWorkers);
  const base = Math.floor(n / count);
  const remainder = n % count;
  const ranges: Range[] = [];
  let start = 0;
  for (let i = 0; i < count; i++) {
    const length = base + (i < remainder ? 1 : 0);
    const end = start + length;
    ranges.push({ start, end });
    start = end;
  }
  return ranges;
}

function smoothPartitionedSequential(
  current: Float64Array,
  workerCount: number
): Float64Array {
  const next = new Float64Array(current.length);
  for (const range of splitRanges(current.length, workerCount)) {
    smoothOwnedRange(current, next, range.start, range.end);
  }
  // Tất cả range đã hoàn thành trong code tuần tự:
  // có thể công bố next ở đây.
  return next;
}

const source = Float64Array.from([3, 6, 9, 12, 15]);
console.log(Array.from(smoothPartitionedSequential(source, 3)));
// [4,6,9,12,14]
```

Ví dụ thực thi **tuần tự** để kiểm chứng việc chia vùng và tính đúng. Nó không tự sử dụng nhiều core. Khi thay vòng lặp ngoài bằng worker thực, **điểm sau khi mọi worker hoàn thành** mới là barrier.

### Bất biến cần giữ

- Mọi index output nằm trong **đúng một** range.
- Mọi worker đọc **cùng snapshot `current`**, kể cả halo.
- Mỗi worker chỉ ghi `next[start..end)` của mình.
- Không có system nào dùng `next` như một snapshot hoàn chỉnh trước barrier.
- Nếu một worker báo lỗi, cả tick không được âm thầm công bố một phần dữ liệu.

## 8. Double buffering: tách phiên bản đọc và phiên bản ghi

Một thiết kế thường gặp trong mô phỏng, ECS và xử lý theo lô:

```text
Tick t:
  current  ── READ ONLY ──► Worker A, B, C
  next     ◄── WRITE ───── vùng A, B, C không trùng

  BARRIER: tất cả worker hoàn tất thành công
  VALIDATE: kết quả đủ và hợp lệ
  COMMIT: current ↔ next

Tick t+1:
  current là phiên bản mới, next là buffer có thể ghi lại
```

**Swap buffer** có thể tránh copy toàn bộ dữ liệu sau mỗi tick. Nhưng phải có hợp đồng lifetime:

1. Không worker nào còn đọc **phiên bản cũ** vào lúc buffer cũ được tái sử dụng để ghi.
2. Renderer hoặc consumer cần snapshot lịch sử phải giữ bản sao hoặc quyền sở hữu hợp lệ, không giữ view tới buffer sắp bị ghi lại.
3. Tất cả output cần thiết đã được tạo và kiểm tra trước khi commit.
4. Các thay đổi cấu trúc ECS (thêm/xóa component, di chuyển entity) phải phù hợp với thời điểm các worker dùng index.

### Ví dụ điều phối hai tick tuần tự

```ts
function simulateTicks(
  initial: Float64Array,
  ticks: number,
  workers: number
): Float64Array {
  if (!Number.isSafeInteger(ticks) || ticks < 0) {
    throw new Error("ticks phải là số nguyên không âm");
  }
  let current = initial.slice(); // Caller vẫn giữ snapshot ban đầu.
  let next = new Float64Array(current.length);
  const ranges = splitRanges(current.length, workers);

  for (let tick = 0; tick < ticks; tick++) {
    for (const part of ranges) {
      smoothOwnedRange(current, next, part.start, part.end);
    }
    // Trong bản tuần tự, tất cả phần đã xong tại đây.
    [current, next] = [next, current];
  }
  return current;
}

const initial = Float64Array.from([3, 6, 9, 12]);
const afterTwo = simulateTicks(initial, 2, 2);
console.log(Array.from(initial)); // [3,6,9,12], không bị sửa.
console.log(Array.from(afterTwo));
// Các giá trị sau 2 lần làm mượt trên snapshot liên tiếp.
```

Đây là **mẫu dữ liệu và thứ tự** để thay bộ scheduler tuần tự bằng một scheduler song song. Các helper được viết sao cho phần xử lý nhận dữ liệu/đoạn rõ ràng. Khi dùng `SharedArrayBuffer`, phải có rào đồng bộ và memory ordering đúng, không chỉ đổi `for` thành những Promise không đại diện cho công việc đã hoàn tất.

## 9. `Promise.all` là điểm chờ tác vụ, không tự biến mã thành song song CPU

Trong JavaScript, `Promise.all` trả về Promise hoàn thành khi **mọi Promise đầu vào fulfilled**; nếu một Promise rejected, Promise tổng bị rejected. Nó hữu ích làm barrier ở mức **điều phối công việc bất đồng bộ** nếu từng Promise thực sự đại diện cho công việc của một worker.

```ts
type ResultChunk = Readonly<{
  start: number;
  values: Float64Array;
}>;

async function runPhase(
  jobs: ReadonlyArray<() => Promise<ResultChunk>>,
  total: number
): Promise<Float64Array> {
  // Từng job phải tự bảo đảm không công bố kết quả sớm.
  const chunks = await Promise.all(jobs.map((job) => job()));

  const result = new Float64Array(total);
  const touched = new Uint8Array(total);
  for (const chunk of chunks) {
    const end = chunk.start + chunk.values.length;
    if (!Number.isSafeInteger(chunk.start) ||
        chunk.start < 0 || end > total) {
      throw new Error("Chunk vượt phạm vi");
    }
    for (let i = chunk.start; i < end; i++) {
      if (touched[i] !== 0) {
        throw new Error("Hai chunk chồng lấn");
      }
      touched[i] = 1;
    }
    result.set(chunk.values, chunk.start);
  }
  if (touched.some((flag) => flag !== 1)) {
    throw new Error("Một số vị trí chưa có kết quả");
  }
  return result;
}
```

**Quan trọng:** đoạn mã này chỉ là một **bộ ghép kết quả sau pha**. Nó chưa tạo Worker Threads; nếu job chạy toàn bộ tính toán đồng bộ trên cùng JavaScript thread, `Promise.all` không khiến CPU tự chia việc sang nhiều core.

### Khi có lỗi

`Promise.all` **reject ngay khi nhận lỗi đầu tiên**; điều đó **không hủy các job còn đang chạy**. Nếu một job khác vẫn đang ghi vào shared buffer, không được coi việc bắt lỗi từ `Promise.all` là tín hiệu an toàn để tái sử dụng vùng nhớ.

Một chính sách đơn giản khi chưa có cơ chế hủy là **đợi mọi job settled** rồi mới quyết định công bố:

```ts
async function waitForCompletePhase(
  tasks: ReadonlyArray<Promise<unknown>>
): Promise<void> {
  const outcomes = await Promise.allSettled(tasks);
  const failures = outcomes.filter(
    (outcome) => outcome.status === "rejected"
  );
  if (failures.length > 0) {
    throw new Error(
      "Pha thất bại ở " + failures.length + " task"
    );
  }
}
```

Ngay cả `allSettled` cũng chỉ phản ánh các Promise **mà ta thực sự theo dõi**. Nếu một Promise resolve trước khi worker ghi xong, hoặc task thất bại mà vẫn còn luồng chạy ngầm, hàng rào này là giả. **Giao thức báo hoàn thành phải gắn với thời điểm công việc đã ngừng truy cập những buffer liên quan**.

## 10. Ví dụ Node.js Worker Threads với hai rào giai đoạn thật

Giả sử cần tính một phép biến đổi có **phụ thuộc toàn cục**:

1. **Pha A:** nhân đôi mọi giá trị trong các chunk và tính tổng từng chunk.
2. **Barrier A:** chờ mọi chunk hoàn thành; tính trung bình toàn cục.
3. **Pha B:** lấy từng giá trị đã nhân đôi, trừ đi trung bình toàn cục.
4. **Barrier B:** chờ mọi chunk hoàn thành rồi ghép output và công bố.

Pha B **không thể tính đúng** nếu chỉ biết tổng của một vài chunk. Đây là tình huống một barrier thực sự cần thiết vì có **RAW dependency qua kết quả reduction toàn cục**.

Ví dụ sau là một chương trình **JavaScript ESM độc lập** cho Node.js có `worker_threads`. Có thể lưu riêng mã dưới tên `two-phases.mjs` và chạy `node two-phases.mjs` trong môi trường thích hợp. Đây là ví dụ học thuật; nhiệm vụ hiện tại chỉ ghi bài Markdown này, không tạo file chạy bổ sung.

```js
import {
  Worker,
  isMainThread,
  parentPort,
  workerData,
} from "node:worker_threads";

if (!isMainThread) {
  const { phase, start, buffer, globalMean } = workerData;
  const values = new Float64Array(buffer);
  let localSum = 0;

  if (phase === "SCALE_AND_SUM") {
    for (let i = 0; i < values.length; i++) {
      values[i] *= 2;
      localSum += values[i];
    }
  } else if (phase === "CENTER") {
    for (let i = 0; i < values.length; i++) {
      values[i] -= globalMean;
    }
  } else {
    throw new Error("Unknown phase");
  }

  // Chỉ báo completed sau khi mọi giá trị đã được ghi.
  parentPort.postMessage(
    { phase, start, buffer, localSum },
    [buffer]
  );
} else {
  function runWorker({ start, values }, phase, globalMean = 0) {
    // Mỗi values là một typed array có backing buffer riêng.
    // Transfer làm sender không còn sở hữu buffer đó.
    const buffer = values.buffer;

    return new Promise((resolve, reject) => {
      const worker = new Worker(new URL(import.meta.url), {
        workerData: { phase, start, buffer, globalMean },
        transferList: [buffer],
      });
      let gotMessage = false;
      worker.once("message", (message) => {
        gotMessage = true;
        resolve({
          start: message.start,
          values: new Float64Array(message.buffer),
          localSum: message.localSum,
        });
      });
      worker.once("error", reject);
      worker.once("exit", (code) => {
        if (!gotMessage) {
          reject(new Error("Worker exit before result: " + code));
        }
      });
    });
  }

  async function runCompleteStage(tasks, phase, globalMean = 0) {
    // Đợi mọi task settled, kể cả khi một task lỗi.
    const outcomes = await Promise.allSettled(
      tasks.map((task) => runWorker(task, phase, globalMean))
    );
    const failure = outcomes.find((item) => item.status === "rejected");
    if (failure) throw failure.reason;
    return outcomes.map((item) => item.value);
  }

  const source = Float64Array.from([1, 2, 3, 4, 5, 6, 7, 8]);
  const initialTasks = [];
  for (let start = 0; start < source.length; start += 3) {
    const end = Math.min(start + 3, source.length);
    // Slice làm chunk độc lập. Không transfer source.buffer.
    initialTasks.push({ start, values: source.slice(start, end) });
  }

  // PHA A: các worker hoạt động đồng thời.
  const scaled = await runCompleteStage(
    initialTasks, "SCALE_AND_SUM"
  );
  // BARRIER A đã vượt: mọi localSum và chunk kết quả sẵn sàng.
  const total = scaled.reduce((s, item) => s + item.localSum, 0);
  const globalMean = total / source.length; // 9 trong ví dụ.

  // PHA B chỉ bắt đầu sau Barrier A.
  const centered = await runCompleteStage(
    scaled.map(({ start, values }) => ({ start, values })),
    "CENTER",
    globalMean
  );
  // BARRIER B đã vượt.
  const output = new Float64Array(source.length);
  for (const part of centered) {
    output.set(part.values, part.start);
  }

  console.log(Array.from(output));
  // [-7,-5,-3,-1,1,3,5,7]
  console.log(Array.from(source));
  // [1,2,3,4,5,6,7,8]: nguồn không đổi.
}
```

### Phân tích rào trong ví dụ

- **Trước Pha A:** main tạo từng chunk riêng bằng `slice` và chuyển ownership qua `transferList`.
- **Trong Pha A:** mỗi worker sửa buffer **chỉ mình nó sở hữu** và tính subtotal.
- **Barrier A:** `runCompleteStage` đợi mọi Promise settled; nếu có lỗi thì không chạy Pha B. Nếu thành công, tổng toàn cục dùng tất cả subtotal.
- **Trong Pha B:** mỗi worker nhận một chunk đã biến đổi và `globalMean` đã được tính xong.
- **Barrier B:** main chỉ ghép/công bố output khi mọi chunk đã trả kết quả.
- **Thứ tự completion:** worker hoàn thành thứ tự nào cũng được; `start` bảo đảm output ghép đúng chỉ số nguồn.

Lựa chọn **transfer buffer riêng** tránh shared-memory data race giữa worker. Đổi lại, ví dụ tạo worker mới ở từng pha và copy input thành chunk trước khi chuyển, nên overhead lớn; với mảng tám phần tử, cách này không đáng dùng để tăng tốc. Hệ thống thật thường dùng **worker pool**, batch đủ lớn và cơ chế timeout/cancellation.

**Giới hạn lỗi:** ví dụ minh họa đường thành công và đợi các kết quả đã có Promise, chưa xử lý đầy đủ worker treo vô hạn, deadline, cancellation hoặc memory budget. Với worker pool tồn tại lâu, cần correlation ID cho `phase/tick/partition` và không để phản hồi cũ của một task hoàn thành nhầm task mới.

## 11. Memory ordering: nhận kết quả đúng thời điểm trên bộ nhớ chia sẻ

Với các worker có buffer riêng và message/transfer, ta có thể thiết kế lifecycle dựa trên giao thức message. Nhưng khi hai worker cùng truy cập `SharedArrayBuffer`, có **hai câu hỏi** cần tách:

1. **Tác vụ đã xong chưa?** Điều kiện hoàn thành của pha.
2. **Các phép ghi dữ liệu trước khi báo xong đã được công bố để bên đọc thấy đúng thứ tự chưa?** Điều kiện đồng bộ bộ nhớ.

Không nên dùng một biến boolean bình thường trong shared memory rồi cho worker khác quay vòng đọc nó mà không có giao thức atomic. Các kiểu truy cập bộ nhớ chia sẻ không đồng bộ có thể tạo data race; đọc `Float64Array` trong lúc writer sửa cùng phần tử còn có thể thấy trạng thái không phù hợp hợp đồng.

Trong JavaScript với bộ nhớ chia sẻ, `Atomics.store`, `Atomics.load` và các thao tác `Atomics` trên typed array nguyên được hỗ trợ cung cấp cơ chế đồng bộ và thứ tự quan sát được định nghĩa. **Dữ liệu payload vẫn có thể là `Float64Array`**, nhưng chỉ an toàn khi writer hoàn tất ghi trước khi công bố và không sửa tiếp trong lúc consumer đọc.

### 11.1. Mô hình producer–consumer một lần

Đoạn sau là **khung minh họa** cho hai worker đã nhận cùng hai backing `SharedArrayBuffer`. Nó không phải ví dụ chạy cả `producer` và `consumer` nối tiếp trên một thread, vì `Atomics.wait` có thể block.

```ts
// Tạo ở nơi điều phối, rồi đưa hai SharedArrayBuffer
// tới producer và consumer theo cơ chế runtime tương ứng.
const payloadBuffer = new SharedArrayBuffer(
  Float64Array.BYTES_PER_ELEMENT
);
const stateBuffer = new SharedArrayBuffer(
  Int32Array.BYTES_PER_ELEMENT
);

const payload = new Float64Array(payloadBuffer);
const state = new Int32Array(stateBuffer);
// state[0]: 0=empty, 1=ready, 2=consumed.

function producer(): void {
  // Chỉ producer ghi payload khi state vẫn là empty.
  payload[0] = 42;
  Atomics.store(state, 0, 1); // Công bố ready.
  Atomics.notify(state, 0);

  // Producer không tái sử dụng payload cho tới khi có ACK.
  while (Atomics.load(state, 0) !== 2) {
    Atomics.wait(state, 0, 1);
  }
}

function consumer(): number {
  while (Atomics.load(state, 0) !== 1) {
    Atomics.wait(state, 0, 0);
  }
  const value = payload[0]; // Chỉ đọc sau khi ready.
  Atomics.store(state, 0, 2); // ACK: đã dùng xong.
  Atomics.notify(state, 0);
  return value;
}
```

**Vì sao có ACK?** Nếu producer ghi tiếp `payload[0]` cho đợt sau ngay sau khi báo ready, consumer có thể đọc cùng lúc dữ liệu đang bị thay đổi. Trạng thái `2` đánh dấu consumer đã xong; đây là **chuyển quyền sử dụng vùng nhớ**, không chỉ thông báo một chiều.

**Cảnh báo quan trọng:**

- `Atomics.wait` là thao tác **chặn luồng**; dùng trên Node Worker Threads hoặc môi trường được phép, không gọi bừa trên UI/main thread. Một số môi trường không cho gọi hoặc có API bất đồng bộ phù hợp hơn.
- Mẫu chỉ dành cho **một vòng trao đổi**; cần thêm thế hệ/epoch và quy tắc reset mới có thể tái sử dụng.
- Nếu một bên chết hoặc không gửi ACK, bên còn lại có thể chờ mãi. Mẫu sản xuất cần timeout, hủy hoặc quản lý vòng đời.
- Atomic flag không tự biến mọi cấu trúc dữ liệu khác thành thread-safe. **Không có worker nào được sửa payload trong khi consumer đang đọc**, trừ khi dùng một thuật toán đồng bộ khác được chứng minh đúng.

## 12. Barrier tái sử dụng: tại sao cần generation/epoch?

Một barrier có thể dùng **một lần** hoặc **lặp lại sau mỗi tick**. Với barrier dùng lại, chỉ đếm “đã có P worker đến” là chưa đủ: một worker chạy rất nhanh có thể tiến sang tick kế tiếp trong khi worker chậm vẫn đang rời barrier của tick cũ.

Do đó, dùng thêm **generation (thế hệ của barrier)**:

```text
Barrier generation = 7
  Worker A đến → arrivals = 1
  Worker B đến → arrivals = 2
  Worker C đến → arrivals = 3 = P
  → reset arrivals và tăng generation lên 8
  → mọi worker chờ generation 7 có thể tiếp tục

Barrier generation = 8
  Những arrivals mới thuộc tick tiếp theo, không
  được tính nhầm vào generation 7.
```

Đây là cơ chế phổ biến trong *cyclic barrier* hoặc *sense-reversing barrier*. **Generation của barrier** phân biệt lượt đồng bộ, khác với generation của entity handle trong ECS.

### 12.1. Mã phác thảo dùng Atomics

Đây là ví dụ khái niệm cho **P worker cố định, không lỗi, không bị hủy và chạy trong môi trường cho phép `Atomics.wait`**. Trạng thái gồm `arrivals` và `epoch`, cả hai được đặt trong `Int32Array` dựa trên `SharedArrayBuffer`:

```ts
// Tạo một lần ở coordinator, chuyển shared buffer cho workers.
const barrierCells = new Int32Array(
  new SharedArrayBuffer(2 * Int32Array.BYTES_PER_ELEMENT)
);
// barrierCells[0] = arrivals; barrierCells[1] = epoch.

function awaitCyclicBarrier(
  state: Int32Array,
  participants: number
): void {
  if (!Number.isSafeInteger(participants) || participants <= 0) {
    throw new Error("participants phải dương");
  }
  const epoch = Atomics.load(state, 1);
  const before = Atomics.add(state, 0, 1);

  if (before === participants - 1) {
    // Người đến cuối mở barrier cho lượt này.
    Atomics.store(state, 0, 0);
    Atomics.add(state, 1, 1);
    Atomics.notify(state, 1);
  } else {
    // Chờ tới khi epoch thay đổi; luôn kiểm tra lại.
    while (Atomics.load(state, 1) === epoch) {
      Atomics.wait(state, 1, epoch);
    }
  }
}
```

Những điều **mã này chưa giải quyết**:

- Nếu một worker không bao giờ tới barrier, các worker khác có thể **deadlock/chờ vô hạn**.
- Nếu số participant thay đổi giữa pha, bộ đếm sẽ không còn hợp lệ.
- `Int32` epoch hữu hạn có thể quay vòng sau rất nhiều lượt; cần chính sách nếu yêu cầu uptime và định danh lượt cực dài.
- Hủy, timeout, worker bị treo, memory reclamation, reuse và recovery chưa được thiết kế.
- Một worker gọi cùng barrier hai lần trong khi các worker khác chưa hoàn thành lượt đầu là lỗi giao thức cần được ngăn bởi cấu trúc xử lý.

Đây là **minh họa kỹ thuật**, không phải primitive đồng bộ hoàn chỉnh dùng ngay cho môi trường có lỗi. Trong sản phẩm, ưu tiên primitive có semantics, cancellation và kiểm thử rõ ràng từ runtime/thư viện phù hợp.

## 13. Barrier theo DAG và ECS scheduler

ECS thường có nhiều **system** có read/write sets khác nhau. Một scheduler có thể dùng các tập này để xác định khi nào system được chạy:

```text
InputCommands
    |
    v
Movement (READ Position, Velocity; WRITE NextPosition)
    |
    +---- Barrier Move / publish NextPosition
    |
    v
Collision (READ NextPosition; WRITE CollisionEvents)
    |
    +---- Barrier Collision
    |
    v
Damage (READ Health, CollisionEvents; WRITE NextHealth)
    |
    +---- Commit Health + Position
    |
    v
Render (READ committed Position, Health, Appearance)
```

Không nhất thiết tất cả system đều đứng trong một chuỗi như trên. Ví dụ `Animation` chỉ đọc metadata bất biến và ghi một vùng kết quả khác có thể chạy song song với `Movement`. Scheduler nên **đợi đúng dependency** thay vì chặn toàn bộ hệ thống bằng barrier không cần thiết.

### Structural changes và epoch

Trong ECS theo archetype/chunk, **thêm/xóa component hoặc entity** có thể thay đổi vị trí trong các mảng dày đặc. Nếu worker đang duyệt chunk mà một system khác xóa entity bằng swap-and-remove, offset cũ có thể tham chiếu nhầm đối tượng.

Một chiến lược phổ biến:

1. Ở đầu tick, đóng băng cấu trúc/query view của các chunk cần xử lý.
2. Các system xử lý theo quyền đọc/ghi đã công bố, không tự ý sửa topology trong pha.
3. Lệnh structural change được **ghi vào command buffer riêng**.
4. Barrier bảo đảm không worker nào còn dùng query view/offset thuộc phiên bản cũ.
5. Áp dụng command buffer có thứ tự được xác định; cập nhật entity ID → offset.
6. Tăng epoch/query version; tạo view mới cho pha hoặc tick sau.

**Entity generation** có thể giữ nguyên khi một entity còn sống nhưng component bị di chuyển; đó là lý do **định danh logic** không thay thế **phiên bản storage/query view**. Rào đồng bộ giúp xác định khi nào có thể chuyển từ một bố trí bộ nhớ sang bố trí mới mà không còn reader dùng offset cũ.

## 14. Reduction toàn cục, prefix sum và compaction nhiều giai đoạn

Một barrier không chỉ cần thiết giữa “physics” và “render”. Một số thuật toán số/data pipeline **bắt buộc nhiều giai đoạn**:

### 14.1. Reduction

```text
Phase A: mỗi partition tính subtotal
Barrier A: mọi subtotal sẵn sàng
Phase B: tính globalTotal hoặc globalMean
Barrier B (nếu cần): công bố giá trị chung
Phase C: mọi partition dùng globalMean
```

Nếu một worker bắt đầu trừ trung bình trước khi các subtotal khác có mặt, kết quả phụ thuộc thứ tự hoàn thành. Ví dụ Node ở mục 10 đã biểu diễn chính xác phụ thuộc này.

### 14.2. Stream compaction theo chunk

```text
Phase 1: count phần tử hợp lệ của mỗi chunk
Barrier 1: có mọi chunkCount
Phase 2: exclusive prefix sum của chunkCount
Barrier 2: có offset đích không chồng lấn
Phase 3: mỗi worker scatter phần tử của chunk vào output
Barrier 3: công bố output có đúng k phần tử
```

**Vì sao phải chờ prefix?** Worker không thể ghi đúng vị trí cuối nếu chưa biết có bao nhiêu phần tử được giữ ở các chunk đứng trước. Khi chia output thành các vùng không chồng lấn từ prefix, worker được phép ghi song song mà không cần shared atomic counter cho từng phần tử.

### 14.3. Batch và SIMD

Bên trong mỗi pha, kernel có thể quét cột liên tục, giảm nhánh và tạo cơ hội vector hóa/SIMD. Nhưng các barrier ở giữa có thể phát sinh overhead và làm mất một phần lợi ích cache của vòng lặp. Typed array **không tự động bảo đảm SIMD**; việc compiler/runtime có sinh vector instruction hay không phải được xác minh trên môi trường thực tế.

Nếu hai phép xử lý luôn dùng chung cùng dữ liệu và không có phụ thuộc cần rào, **loop fusion** có thể giảm lượt đọc. Ngược lại, nếu một bước cần kết quả tổng hợp của toàn batch, việc giữ các pha tách biệt với barrier là điều kiện đúng đắn, không phải sự lựa chọn tùy tiện để tối ưu cache.

## 15. Lỗi, hủy và timeout: rào có thể không bao giờ mở

Một barrier tốt cần có chính sách cho **đường thất bại**, không chỉ đường thành công.

| Tình huống | Rủi ro | Hướng xử lý |
|---|---|---|
| Một worker ném lỗi trước khi gửi done | Các worker khác chờ mãi | Abort/cancellation hoặc barrier có failure state |
| Worker gửi done quá sớm | Consumer đọc buffer chưa hoàn tất | Done chỉ sau khi kết thúc mọi ghi/transfer liên quan |
| Một Promise reject trong `Promise.all` | Các job khác vẫn đang chạy | Đợi/thu hồi worker đúng cách trước khi tái sử dụng buffer |
| Worker rất chậm | P99/tail latency bị kéo dài | Deadline, instrumentation, partition lại hoặc giảm skew |
| Request bị hủy giữa pha | Ghi tiếp vào buffer được tái sử dụng | Chuyển trạng thái cancellation và đợi ACK dừng |
| Kết quả của tick cũ đến muộn | Có thể commit nhầm epoch | Correlation ID, epoch/version và chặn stale result |
| Barrier đếm sai số participant | Deadlock hoặc mở quá sớm | Count từ danh sách task đã giao, tính lại khi thay topology |
| Retry task đã ghi một phần | Có thể ghi đè hoặc lặp side effect | Idempotency, output chưa công bố và commit rõ |

### Nguyên tắc commit nguyên batch

Một chính sách đơn giản khi sản phẩm yêu cầu snapshot toàn vẹn:

```text
Prepare output riêng
    ↓
Dispatch các partition
    ↓
Đợi mọi kết quả / lỗi
    ├── Có lỗi → không công bố; hủy/thu hồi an toàn
    └── Thành công → validate → commit version mới
```

Nếu sản phẩm cho phép **kết quả từng phần**, có thể công bố theo chunk kèm `phase/tick/chunkId` và trạng thái hoàn thành. Nhưng contract downstream lúc ấy phải nói rõ một phần chưa đến không được coi là bằng 0 hoặc coi như “đã xử lý xong”.

## 16. Deadlock, starvation và worker chạy quá chậm

**Deadlock** xảy ra khi một tập tác vụ chờ nhau và không có tác vụ nào có thể tiến tiếp. Ví dụ:

```text
Worker A giữ khóa X, chờ Barrier 1.
Worker B cần khóa X mới làm xong việc để tới Barrier 1.

→ A không nhả khóa vì còn chờ barrier.
→ B không tới được barrier vì chờ khóa X.
```

Ngay cả không có lock, barrier có số participant không khớp hoặc worker bị lỗi cũng có thể khiến những worker còn lại chờ vô hạn.

**Starvation** khác deadlock: một task có thể liên tục không nhận được tài nguyên để hoàn thành trong khi task khác vẫn tiến. **Straggler** là worker hoàn thành chậm hơn phần còn lại, kéo dài thời gian mở barrier.

Các quy tắc thiết kế:

1. Không giữ khóa dài qua barrier khi worker khác cần chính khóa đó để tới rào.
2. Phải biết chính xác ai là participant của **mỗi lượt barrier**.
3. Không tự ý tăng/giảm participant khi một lượt đang chạy.
4. Đặt timeout/deadline và chính sách thất bại có thể thoát, thay vì chờ vô hạn.
5. Ghi thời gian chờ và tên partition đang chậm; chỉ tối ưu load balance khi đã đo.
6. Chia task có chi phí không đều thành nhiều chunk khi phù hợp, nhưng quyền ghi vẫn phải độc lập.

Nếu task có I/O hoặc gọi service bên ngoài, barrier có thể bị chậm bởi độ trễ mạng. Đôi khi nên thay **global barrier** bằng mô hình event/message theo dependency để những công việc độc lập không bị buộc chờ kết quả xa xôi.

## 17. Tính xác định và thứ tự kết hợp kết quả

Barrier bảo đảm một **thứ tự nhân quả giữa các pha**, nhưng không nhất thiết bảo đảm **mọi phép toán bên trong một pha có cùng thứ tự**. Các worker vẫn có thể hoàn thành theo thứ tự khác nhau.

Với kết quả theo chunk, hãy ghép bằng `chunkId` hoặc `start`, không ghép bằng thứ tự message đến.

```ts
type Chunk = Readonly<{
  start: number;
  values: Float64Array;
}>;

function mergeChunks(
  total: number,
  completed: ReadonlyArray<Chunk>
): Float64Array {
  const output = new Float64Array(total);
  const written = new Uint8Array(total);
  for (const chunk of completed) {
    const end = chunk.start + chunk.values.length;
    if (!Number.isSafeInteger(chunk.start) ||
        chunk.start < 0 || end > total) {
      throw new Error("Chunk vượt giới hạn");
    }
    for (let i = chunk.start; i < end; i++) {
      if (written[i]) throw new Error("Ghi chồng lấn");
      written[i] = 1;
    }
    output.set(chunk.values, chunk.start);
  }
  if (written.some((value) => value !== 1)) {
    throw new Error("Thiếu một phần kết quả");
  }
  return output;
}
```

### Số thực không có tính kết hợp tuyệt đối

Một phép reduction song song có thể cộng subtotal theo một thứ tự khác:

\[
(a+b)+c \neq a+(b+c)
\]

với số dấu phẩy động do quy tắc làm tròn. Vì vậy:

- Nếu cần kết quả **bit-for-bit**, phải cố định partition và thứ tự ghép, hoặc chọn thuật toán số học có tính tái lập được quy định.
- Nếu cho phép sai số, cần **dung sai và giới hạn nghiệp vụ** hợp lý; không lấy sai số quá rộng để che lỗi thuật toán.
- Khi thứ tự sự kiện có ý nghĩa (giao dịch, combat event, log), cần định nghĩa ordering rõ — ví dụ theo sequence number — chứ không dùng thứ tự worker hoàn thành.
- Barrier không tự bảo đảm exactly-once của event; retry, idempotency và commit là vấn đề riêng.

## 18. Hiệu năng của barrier: lợi ích song song và chi phí chờ

Một mô hình định hướng cho một pha có P worker:

\[
T_{\mathrm{phase}} \approx
T_{\mathrm{dispatch}}
+\max_{1\le j\le P} T_{\mathrm{worker},j}
+T_{\mathrm{barrier}}
+T_{\mathrm{commit}}.
\]

Thành phần `max` nhắc rằng **worker chậm nhất** quyết định thời gian hoàn thành pha. `T_barrier` còn gồm chi phí coordination và chờ; khi tăng P, overhead có thể lớn hơn lợi ích chia công việc.

### Amdahl và tỉ lệ tuần tự

Nếu tỷ lệ tuần tự là `s` và phần còn lại song song lý tưởng trên `P` worker:

\[
S(P)\le\frac{1}{s+(1-s)/P}.
\]

Ví dụ `s = 0.25`, `P = 4` thì:

\[
S(4)\le\frac{1}{0.25+0.75/4}\approx 2.286.
\]

Đây là **giới hạn mô hình** khi chưa tính copy, worker startup, memory bandwidth, contention, barrier hay load imbalance. Thực tế có thể thấp hơn và đôi khi thêm worker làm chương trình chậm hơn.

### Lợi ích và chi phí khi đặt barrier

| Điều chỉnh | Lợi ích có thể có | Chi phí/rủi ro |
|---|---|---|
| Barrier toàn cục sau mỗi bước | Dễ diễn giải thứ tự và version | Buộc các task độc lập chờ nhau |
| DAG dependency chính xác | Giữ nhiều task độc lập chạy đồng thời | Scheduler và debug phức tạp hơn |
| Batch/chunk lớn | Ít task, ít lần dispatch/barrier | Lệch tải, p99 và cancellation khó |
| Batch/chunk nhỏ | Cân bằng tải tốt | Nhiều task, queue/coordination overhead |
| Double buffering | Snapshot đúng, commit/rollback rõ | Tốn bộ nhớ hai phiên bản |
| Chuyển ownership buffer | Tránh shared-memory race | Copy/transfer và quản lý lifetime |
| Shared memory + atomics | Giảm copy một số workload | Đồng bộ, race, false sharing và memory ordering |

Barrier đúng cũng có thể tạo **cơ hội tối ưu**: bên trong một pha không có structural change, các kernel ECS có thể duyệt SoA/chunk liên tục mà không phải tra/khóa từng entity. Nhưng không thể khẳng định cách này nhanh hơn khi chưa benchmark trên workload đại diện.

## 19. Những yếu tố đo được và benchmark cần thiết

Để đánh giá scheduler, hãy đo **end-to-end của cả chuỗi pha**, không chỉ một kernel đang chạy song song.

| Chỉ số | Lý do cần |
|---|---|
| **Thời gian xử lý mỗi partition** | Phát hiện skew/straggler |
| **Thời gian chờ barrier** | Xem chi phí phối hợp |
| **Thời gian dispatch và queue** | Overhead khi nhiều chunk nhỏ |
| **Thời gian transfer/copy** | Worker Threads không được giả định zero-copy end-to-end |
| **Thời gian commit/validate** | Bước công bố snapshot có thể là nút thắt |
| **p50/p95/p99** | Tail latency bị ảnh hưởng bởi worker chậm |
| **Throughput toàn pipeline** | Phân biệt latency mỗi tick với số tick/giây |
| **Allocation, GC, memory peak** | Double buffer, clone và task queue tốn bộ nhớ |
| **CPU/băng thông/NUMA** | Thêm core không làm giảm lượng byte đọc/ghi bắt buộc |
| **Số lỗi, retry, cancellation** | Hiệu năng không có ý nghĩa nếu mất dữ liệu |

### Những cấu hình nên thử

```text
N phần tử:      1K       100K       1M        10M
Worker:         1          2        4           8
Chunk:        nhỏ        vừa       lớn       hỗn hợp
Scheduler:    global barrier / DAG
Memory:       transfer / shared + ownership
Failure:      không lỗi / chậm / lỗi / hủy

Đo: CPU, thời gian pha, thời gian chờ, p95/p99, RAM,
    tính đúng và phiên bản snapshot đã commit.
```

Không điền con số giả định làm kết quả benchmark. Nếu muốn kết luận “đổi barrier toàn cục sang DAG tăng throughput”, phải nêu **phiên bản runtime, phần cứng, kích thước và phân bố workload, số run và cách đo**. Không coi số worker được cấu hình là số core thực sự đang có hoặc đang chạy 100% công suất.

## 20. Kiểm thử thứ tự pha, không chỉ kiểm thử giá trị cuối

Một lỗi thứ tự có thể hiếm xuất hiện nếu worker A thường nhanh hơn worker B trên máy phát triển. Do đó cần kiểm tra **trình tự và invariant**.

### 20.1. Unit test cho cách chia partition và thuật toán

```ts
function assertSameNumbers(
  left: ArrayLike<number>,
  right: ArrayLike<number>,
  epsilon = 1e-12
): void {
  if (left.length !== right.length) {
    throw new Error("Độ dài khác nhau");
  }
  for (let i = 0; i < left.length; i++) {
    if (!Number.isFinite(left[i]) ||
        !Number.isFinite(right[i]) ||
        Math.abs(left[i] - right[i]) > epsilon) {
      throw new Error("Kết quả không tương đương tại " + i);
    }
  }
}

for (let n = 0; n <= 100; n++) {
  const input = new Float64Array(n);
  for (let i = 0; i < n; i++) input[i] = (i % 17) - 8;

  const reference = smoothSnapshot(input);
  for (let workers = 1; workers <= 10; workers++) {
    const candidate = smoothPartitionedSequential(input, workers);
    assertSameNumbers(reference, candidate);
  }
}

const snapshot = Float64Array.from([3, 6, 9, 12]);
const a = simulateTicks(snapshot, 3, 1);
const b = simulateTicks(snapshot, 3, 4);
assertSameNumbers(a, b);
```

Code trên kiểm tra rằng **chia dữ liệu thành partition không làm thay đổi kết quả** đối với một họ input. Nó chưa thực thi nhiều luồng thực, nên không phát hiện race từ `SharedArrayBuffer`. Đây là phép kiểm đầu tiên, không phải kiểm thử đồng thời cuối cùng.

### 20.2. Test scheduler với worker hoàn thành lệch thứ tự

Giả lập hoặc inject độ trễ:

```text
Pha A, tick 7:
  Partition 0 hoàn thành sau partition 2.
  Partition 1 hoàn thành sau partition 0.

Invariant:
  Pha B của tick 7 KHÔNG được bắt đầu
  trước khi 0,1,2 đều hoàn thành thành công.

  Tất cả kết quả Pha B phải có inputVersion = 7.
  Commit version = 8 chỉ xảy ra sau Barrier B.
```

Thêm test một partition thất bại, một partition bị hủy và một phản hồi đến từ tick 6 sau khi tick 7 đã bắt đầu. Kết quả cũ phải **không được tính vào** barrier của tick mới.

### 20.3. Danh sách ca kiểm thử quan trọng

| Ca | Invariant cần chứng minh |
|---|---|
| Không có phần tử | Barrier mở đúng theo tập task rỗng hoặc quy tắc đặc biệt |
| N không chia hết P | Tất cả phần tử được xử lý đúng một lần |
| Worker lệch tốc độ | Pha sau chờ đúng dependency |
| Worker trả lỗi | Không commit snapshot không đầy đủ |
| Worker chết khi đang ghi | Không tái sử dụng buffer trước khi an toàn |
| Kết quả tick cũ đến muộn | Không làm hoàn tất nhầm tick hiện tại |
| Mất hoặc nhân đôi done message | Không đếm nhầm một task nhiều lần |
| Structural change ECS | Không giữ offset đã bị dời qua barrier |
| Halo ở ranh partition | Cùng kết quả với bản tuần tự trên snapshot |
| Shared flag | Reader không đọc trước publish, writer không reuse trước ACK |
| Reusable barrier | Epoch lượt cũ không mở nhầm lượt mới |
| Nhiều lần retry | Side effect không lặp trái contract |

**Stress test cần thiết nhưng không đủ:** một data race có thể không xuất hiện sau hàng triệu lần chạy trên một môi trường. Phải thiết kế quyền ghi, thứ tự công bố và memory ordering trước, sau đó dùng test, profiler và công cụ kiểm tra concurrency phù hợp để hỗ trợ.

## 21. Những ngộ nhận phổ biến

**“Mỗi worker ghi index khác nhau thì không cần barrier.”** Sai nếu pha sau cần đọc **toàn bộ kết quả mới**; không ghi chồng lấn giải quyết một loại race, còn thứ tự pha là vấn đề khác.

**“`Promise.all` tự làm code CPU chạy song song.”** Không. Nó chờ những Promise đã được tạo; phải có worker/thread/process hoặc tác vụ bất đồng bộ thật sự nếu muốn xử lý CPU đồng thời.

**“`Promise.all` reject nghĩa là mọi worker đã dừng.”** Không. Job còn lại thường tiếp tục; cần hủy/đợi an toàn trước khi thu hồi dữ liệu.

**“Mutex có thể thay thế barrier.”** Không. Mutex bảo vệ tài nguyên khi truy cập; nó không bảo đảm mọi partition đã hoàn thành một giai đoạn.

**“Chỉ cần một biến `done = true` trong shared buffer.”** Không. Dùng shared memory cần cơ chế công bố và quan sát được định nghĩa, thường qua `Atomics` hoặc primitive đồng bộ tương ứng.

**“Dùng `Atomics` cho flag là mọi dữ liệu trong ứng dụng đã thread-safe.”** Không. Payload, lifetime và các đường ghi khác vẫn phải được kiểm soát.

**“Một barrier có thể tái sử dụng mãi chỉ bằng đếm đủ P.”** Không an toàn nếu không phân biệt các lượt và xử lý worker thất bại; cyclic barrier cần epoch/generation hoặc cơ chế tương đương.

**“Sau barrier có thể giữ index component từ tick trước.”** Không mặc định. ECS có thể compact/chuyển archetype; offset phải được xác thực theo storage/query version.

**“Barrier càng nhiều thì chương trình càng an toàn.”** Barrier không thay được xác thực, ownership và kiểm tra bất biến; thêm barrier thừa còn làm giảm concurrency và tăng latency.

**“Nhiều worker luôn nhanh hơn.”** Không. Worker startup, băng thông bộ nhớ, load imbalance, synchronization và phần tuần tự giới hạn hiệu năng.

**“Worker hoàn thành trước thì kết quả phải đứng trước.”** Không. Thứ tự completion là vấn đề lịch chạy; thứ tự nghiệp vụ phải dùng ID, start offset hoặc sequence đã định.

**“Barrier đảm bảo kết quả số thực bit-for-bit.”** Không. Thứ tự reduction bên trong các pha vẫn có thể khác; cần hợp đồng về thứ tự cộng và sai số.

## 22. Bài tập và tình huống áp dụng

### Tình huống A — Physics xong một nửa, Collision đã đọc

Hệ thống có bốn worker cập nhật `nextPosition` theo partition. `CollisionSystem` bắt đầu sau khi worker đầu tiên báo xong và đôi khi phát hiện va chạm sai. Hãy sửa thứ tự.

> **Gợi ý:** Rào phải chờ **tất cả partition bắt buộc** thành công; sau đó validate và công bố snapshot mới. Collision đọc phiên bản đã commit, không đọc output nửa chừng.

### Tình huống B — Hai system không phụ thuộc

`Movement` xử lý Position/Velocity, `AudioMetadata` chỉ đọc metadata và tạo danh sách âm thanh riêng. Scheduler đặt một barrier toàn cục giữa hai system dù chúng không chia sẻ mutable state. Có tối ưu được không?

> **Gợi ý:** Xây DAG theo read/write sets. Hai system có thể chạy đồng thời, chỉ đợi chúng tại bước consumer thật sự cần cả hai đầu ra. Vẫn phải tính những side effect ẩn, ví dụ logger hoặc queue dùng chung.

### Tình huống C — `Promise.all` lỗi rồi buffer bị dùng lại

Một Promise trong `Promise.all` reject, scheduler ngay lập tức đưa buffer output vào pool. Worker khác vẫn đang ghi vào buffer ấy. Lỗi gì có thể xảy ra?

> **Gợi ý:** Promise reject không dừng các công việc còn lại. Buffer có thể bị hai request dùng đồng thời. Phải hủy và xác nhận dừng, hoặc đợi hoàn tất trước khi reclaim; chỉ commit sau toàn bộ pha thành công.

### Tình huống D — Stencil và halo

Worker xử lý `[100,200)` cần đọc `current[99]` và `current[200]`. Có phải mở rộng quyền ghi của worker để tránh lỗi?

> **Gợi ý:** Không. Quyền **đọc** có thể bao gồm halo trên snapshot bất biến; quyền **ghi** vẫn giới hạn ở `next[100..200)`. Dùng double buffer và barrier trước khi swap.

### Tình huống E — Shared memory và cờ ready

Producer ghi các số `Float64` rồi đặt `flag = 1` bằng phép ghi bình thường trên vùng chia sẻ. Consumer liên tục kiểm tra flag, đôi khi đọc dữ liệu chưa thống nhất. Cần thiết kế lại thế nào?

> **Gợi ý:** Dùng atomic state và giao thức publish/consume/ACK có memory ordering phù hợp. Không cho producer ghi payload trong lúc consumer đang đọc. Xem việc dùng message/transfer nếu không cần shared memory.

### Tình huống F — Cyclic barrier không phân biệt tick

Ba worker dùng chung counter arrivals, reset về 0 sau khi đủ 3. Một worker nhanh bắt đầu tick kế tiếp khi hai worker chậm còn đang rời barrier cũ. Vì sao nên có epoch?

> **Gợi ý:** Epoch cho phép biết mỗi lượt barrier thuộc generation nào, tránh nhầm tín hiệu giữa các tick. Cũng cần xử lý worker bỏ cuộc/timeout để không chờ vô hạn.

### Tình huống G — Compaction song song

Mỗi chunk đếm số phần tử hợp lệ; sau đó các worker muốn ghi kết quả vào output liên tục. Có thể bắt đầu scatter trước khi có đủ `chunkCount` của tất cả chunk không?

> **Gợi ý:** Không nếu chưa xác định offset đích an toàn. Cần barrier sau count, tính prefix sum, rồi scatter vào vùng không chồng lấn. Chỉ công bố output sau barrier scatter.

### Tình huống H — ECS structural change trong pha

Một system đang duyệt chunk Position thì system khác xóa entity bằng swap-and-remove, làm offset biến đổi. Tại sao chỉ dùng generational entity ID chưa đủ?

> **Gợi ý:** Entity ID phân biệt vòng đời logic, nhưng offset component có thể đổi khi entity còn sống. Defer structural changes tới barrier, giữ query view/epoch ổn định rồi xây lại mapping.

### Tình huống I — Giảm barrier nhưng sai thứ tự sự kiện

Nhóm phát triển xóa một barrier để tăng throughput. Các event combat bắt đầu xuất hiện sai thứ tự hoặc dùng máu trước khi áp dụng damage. Nên đánh giá thay đổi như thế nào?

> **Gợi ý:** Xác định quan hệ RAW/WAR/WAW và thứ tự nghiệp vụ. Nếu có phụ thuộc, phải giữ barrier hoặc thay bằng một cơ chế dependency chính xác tương đương. Không hy sinh đúng đắn để đổi lấy số đo nhanh hơn.

## 23. Checklist thiết kế rào đồng bộ theo dữ liệu

1. **Định nghĩa snapshot/tick:** dữ liệu đầu vào thuộc phiên bản nào, kết quả mới được đặt tên gì?
2. **Liệt kê task và read/write sets:** bao gồm side effect, aliasing, index và queues.
3. **Vẽ đồ thị phụ thuộc:** xác định những cạnh RAW/WAR/WAW thực sự cần thứ tự.
4. **Tách quyền đọc và ghi:** nhiều worker đọc snapshot được, nhưng các vùng ghi cần owner rõ.
5. **Xác định barrier participant:** không nhầm số worker với số task/chunk được giao.
6. **Giữ buffer đầu vào ổn định:** dùng double buffering, copy/transfer hoặc hợp đồng đồng bộ khác.
7. **Thiết kế signal hoàn thành:** chỉ báo xong sau khi các phép ghi và transfer liên quan hoàn tất.
8. **Chọn primitive phù hợp:** Promise/message, latch, cyclic barrier hoặc Atomics theo runtime.
9. **Không nhầm task completion với memory publication:** shared memory cần ordering đúng.
10. **Định nghĩa epoch/correlation ID:** ngăn kết quả đến muộn của tick cũ mở nhầm rào.
11. **Quy định commit/rollback:** khi một partition lỗi, snapshot mới có được công bố không?
12. **Có timeout, hủy và cleanup:** không tái sử dụng buffer nếu worker còn có thể ghi.
13. **Chặn structural changes trái pha:** ECS offset và query view phải có lifetime rõ.
14. **Bảo toàn thứ tự nghiệp vụ:** ghép output theo ID/index/sequence, không theo thứ tự hoàn thành.
15. **Kiểm thử bao phủ:** mỗi phần tử ghi đúng một lần, không mất hoặc chồng lấn partition.
16. **Kiểm thử dưới lịch chạy khác nhau:** inject delay, failure, stale replies và cancellation.
17. **Đo chi phí barrier và tail latency:** worker startup, wait, copy, load skew, RAM và GC.
18. **Giữ scheduler đơn giản nhất có thể:** barrier toàn cục nếu workload nhỏ và dễ hiểu; DAG khi lợi ích đo được đáng với độ phức tạp.

## Kết luận

**Rào đồng bộ và thứ tự giữa các giai đoạn xử lý** là nền tảng để biến những phép tính song song thành **một kết quả có ý nghĩa và nhất quán**. Chia dữ liệu thành partition không chồng lấn bảo vệ quyền ghi; barrier bảo vệ **thứ tự phụ thuộc**; snapshot và double buffering giữ dữ liệu đầu vào ổn định; còn epoch/version cùng cơ chế công bố phù hợp ngăn dữ liệu cũ hoặc chưa hoàn chỉnh bị sử dụng.

Trong DOP, hãy biểu diễn mỗi pha bằng **read/write sets, input version, output và điều kiện hoàn thành tường minh**. Trong DOD, có thể tổ chức các kernel trên SoA/ECS chunk, batch và SIMD để khai thác locality mà không để thay đổi cấu trúc hoặc shared state làm rối thứ tự xử lý. **Một barrier đúng không chỉ là đợi đủ worker; nó là cam kết rằng mọi dữ liệu cần thiết đã hoàn tất, được công bố an toàn và đúng phiên bản trước khi bước tiếp theo bắt đầu.** Đặt barrier theo **phụ thuộc thật**, thiết kế cả đường thất bại và dùng số đo để cân bằng tính đúng đắn với chi phí đồng bộ.
