# Xử lý dữ liệu lớn theo khối và tổng hợp kết quả song song

Một triệu bản ghi tiến độ học tập không nhất thiết khó xử lý nếu chỉ cần cộng một cột số. Nhưng khi quy mô tăng lên hàng chục triệu bản ghi, một lượt tổng hợp có thể chiếm đáng kể thời gian CPU, băng thông bộ nhớ hoặc làm chậm những yêu cầu khác. Việc “bật nhiều luồng” cũng không tự tạo tốc độ cao: nếu mọi worker cùng ghi vào một biến tổng, khóa và tranh chấp có thể triệt tiêu lợi ích; nếu chia khối sai, bản ghi có thể bị **bỏ sót hoặc tính hai lần**.

Bài thực hành **“Xử lý dữ liệu lớn theo khối và tổng hợp kết quả song song”** hướng dẫn xây một pipeline theo tư duy **Data Oriented Programming (DOP)**: mô tả đầu vào bằng các cột dữ liệu có hợp đồng rõ, tách **xử lý một khoảng bản ghi** khỏi cách lưu trữ, chia việc theo khối (*chunk*), tính **partial aggregate** độc lập, rồi gộp kết quả theo quy tắc xác định. Phần thực hành chính dùng **Node.js 20+** và `worker_threads`, không cần cài thư viện ngoài.

Chúng ta cũng sẽ phân tích **batch size**, quyền sở hữu bộ nhớ, tính cục bộ, trao đổi giữa luồng, thứ tự cộng số thực, quá tải CPU, phép đo công bằng và cách mở rộng sang **AoS, SoA, AoSoA, ECS, SIMD**. Mục tiêu là tự xây một chương trình chạy được, hiểu **vì sao nó đúng**, đo được **khi nào song song có lợi**, và biết những giới hạn cần xử lý trước khi triển khai trong dịch vụ thực.

> **Kết quả mong đợi:** Sau khi làm bài, người học có thể chia đúng miền `[0,n)` thành các khối không trùng, tính tổng hợp cục bộ trên từng khối, chứng minh phép gộp đúng, so kết quả song song với oracle tuần tự và giải thích vì sao nhiều worker không phải lúc nào cũng nhanh hơn.

## 1. Bài toán thực hành và tiêu chí hoàn thành

Giả sử hệ thống lưu một tập bản ghi tiến độ, mỗi bản ghi có:

- `courseCode`: mã khóa học kiểu số nguyên nhỏ.
- `secondsSpent`: số giây học, số nguyên không âm.
- `completed`: cờ 0 hoặc 1 cho trạng thái hoàn thành.

Với một `targetCourse`, cần tính bốn thống kê:

| Tên | Ý nghĩa | Giá trị khi không có bản ghi khớp |
|---|---|---:|
| `matched` | Số bản ghi thuộc khóa học mục tiêu. | 0 |
| `completedCount` | Số bản ghi thuộc khóa học và có cờ hoàn thành. | 0 |
| `totalSeconds` | Tổng số giây học của bản ghi khớp. | 0 |
| `maxSeconds` | Số giây lớn nhất của bản ghi khớp. | 0 theo **hợp đồng bài lab** |

Quy ước `maxSeconds=0` ở tập rỗng **chỉ phù hợp** vì mọi `secondsSpent` đều không âm. Với dữ liệu âm hoặc nghiệp vụ cần phân biệt “không có giá trị”, hãy dùng `null` hoặc một kiểu kết quả khác, thay vì tùy tiện xem 0 là cực đại.

**Tiêu chí đạt lab**:

1. Cùng input cho kết quả tuần tự và song song **bằng nhau tuyệt đối** trong miền số đã công bố.
2. Mỗi chỉ số `i` thuộc `[0,n)` được **xét đúng một lần**, kể cả khi `n` không chia hết `chunkSize`.
3. Các worker **không ghi vào dữ liệu nguồn** và không tranh nhau cập nhật một biến tổng dùng chung.
4. Chạy được với `n=0`, một bản ghi, một khối, nhiều khối và nhiều worker.
5. Chỉ số thời gian được báo cáo cùng **phạm vi đo**; không suy diễn speedup từ một lượt chạy duy nhất.
6. Người học giải thích được đánh đổi giữa chia khối quá nhỏ, quá lớn và số worker vượt khả năng CPU.

## 2. Môi trường, cấu trúc file và lệnh chạy

Cần **Node.js 20+** và một máy cho phép tạo `Worker` trong `node:worker_threads`. Bài dùng hai tệp mà người học tự tạo trong một thư mục riêng:

```text
parallel-aggregation-lab/
  aggregate.mjs         # Tạo dữ liệu, tính tuần tự, tạo worker, kiểm chứng
  aggregate-worker.mjs  # Nhận phân công khối và tính partial aggregate
```

Sau khi chép hai đoạn chương trình ở mục 9–10, chạy:

```text
node --version
node aggregate.mjs
node aggregate.mjs 32 6 2
node aggregate.mjs 1000000 65536 4
node aggregate.mjs 3000000 131072 4
```

Tham số CLI theo thứ tự: `n` = số bản ghi, `chunkSize` = số bản ghi tối đa trong một khối, `requestedWorkers` = số worker muốn sử dụng. Ví dụ mặc định là **3.000.000 bản ghi**, khối **65.536 bản ghi**, tối đa **4 worker** nếu máy có đủ khả năng song song; chương trình sẽ giảm số worker thực tế khi có ít khối.

**Không bắt buộc phải có máy nhiều lõi để thử tính đúng.** Trên máy ít CPU, phần song song có thể chậm hơn; đó là quan sát hợp lệ. Để kết luận về hiệu năng, cần môi trường kiểm soát và nhiều phép đo độc lập.

## 3. Từ bản ghi AoS sang các cột cho bài toán quét

Một biểu diễn logic dễ hiểu:

```ts
type ProgressRow = Readonly<{
  courseCode: number;
  secondsSpent: number;
  completed: boolean;
}>;

type Aggregate = Readonly<{
  matched: number;
  completedCount: number;
  totalSeconds: number;
  maxSeconds: number;
}>;
```

Nếu lưu kiểu **AoS** với hàng triệu object, mỗi lượt quét có thể phải đọc object và field tương ứng. Trong bài này, chúng ta chọn **SoA**:

```text
slot i:       0    1    2    3    4    ...    n-1
courseCode:   0    1    2    3    4    ...    ...
secondsSpent: 0   13   26   39   52    ...    ...
completed:    1    0    0    0    0    ...    ...

Ba cột có cùng độ dài n.
courseCode[i], secondsSpent[i], completed[i] phải thuộc cùng một row logic.
```

Các cột dùng:

| Cột | Kiểu | Byte/phần tử | Miền hợp đồng trong bài |
|---|---|---:|---|
| `courseCode` | `Uint8Array` | 1 | 0–15, với `i % 16` |
| `secondsSpent` | `Uint32Array` | 4 | 0–899, với `(i*13) % 900` |
| `completed` | `Uint8Array` | 1 | 0 hoặc 1, với `i % 7 === 0` |
| **Tổng payload** | | **6 byte/row** | Chưa tính wrapper/buffer metadata và runtime |

Với `n=3.000.000`, payload logic của ba cột là **18.000.000 byte**, xấp xỉ **17,17 MiB**. Đó không phải số bộ nhớ tiến trình `RSS` hay toàn heap: còn runtime, worker stack, metadata và các cấu trúc phụ.

**Lưu ý:** SoA được chọn để thực hành truy cập cột và tránh truyền từng object tới worker. Nó **không tự chứng minh nhanh hơn AoS** trên mọi workload. Nếu nghiệp vụ cần tất cả trường của từng bản ghi và trả lại toàn bộ object, AoS hoặc AoSoA có thể phù hợp hơn.

## 4. Hai bước cốt lõi: map từng khối và reduce các kết quả

Ta phân một tập bản ghi thành nhiều khối không giao nhau. Mỗi khối tạo một thống kê cục bộ:

```text
Input cột dài n
       |
       v
 +-----------+-----------+-----------+-------+
 | Chunk 0   | Chunk 1   | Chunk 2   | ...   |
 +-----------+-----------+-----------+-------+
       |           |           |
       v           v           v
   partial 0   partial 1   partial 2
       \           |           /
        \          |          /
         +---------+---------+
                   |
                   v
            merge partials
                   |
                   v
       Aggregate cuối cùng
```

Đây là dạng **map/reduce theo khối**:

- **Map:** đọc một khoảng chỉ số và trả `{matched, completedCount, totalSeconds, maxSeconds}`.
- **Reduce:** gộp các kết quả cục bộ bằng phép cộng ba bộ đếm/tổng và phép `max`.

Không cần gửi từng bản ghi đã lọc về main thread. Mỗi worker có thể đọc hàng trăm nghìn phần tử, rồi gửi lại **một object thống kê nhỏ**. Điều này giảm overhead giao tiếp và giúp kernel độc lập với bước tổng hợp cuối.

## 5. Chứng minh chia khối không trùng và không sót

Đánh số hàng từ `0` tới `n-1`. Mỗi khối có kích thước tối đa `C = chunkSize > 0`. Khối `j` có khoảng **nửa kín**:

```text
start(j) = j × C
end(j)   = min(n, (j+1) × C)

Chunk j xử lý tất cả i thỏa:
    start(j) <= i < end(j)

Tổng số chunk:
    ceil(n / C) khi n > 0
    0 khi n = 0
```

Ví dụ `n=17`, `C=6`:

| Chunk | Bắt đầu, có tính | Kết thúc, không tính | Số hàng |
|---:|---:|---:|---:|
| 0 | 0 | 6 | 6 |
| 1 | 6 | 12 | 6 |
| 2 | 12 | 17 | 5 |
| **Tổng** | | | **17** |

**Vì sao dùng `i < end` chứ không dùng `i <= end`?** Hai khối kề nhau có chung **mốc biên** nhưng không chung phần tử: khối trước kết thúc trước `end`, khối sau bắt đầu tại chính `end`. Dùng `<=` sẽ xử lý trùng phần tử biên; quên khối cuối sẽ làm thiếu 5 bản ghi trong ví dụ.

Với `W` worker, ta chia **các chunk** theo phép chia dư:

```text
worker 0 nhận chunk: 0, W, 2W, ...
worker 1 nhận chunk: 1, W+1, 2W+1, ...
...
worker r nhận chunk: r, r+W, r+2W, ...
```

Mỗi chỉ số chunk không âm `j` có duy nhất một `r = j mod W`, do đó thuộc đúng một worker. Cách phân công này giúp cân bằng **số chunk** khi mỗi hàng có chi phí tương đối đồng đều; nếu chi phí từng chunk lệch nhiều, một **work queue động** có thể cân bằng tốt hơn.

## 6. Vì sao tổng hợp cục bộ có thể gộp được?

Một partial aggregate có dạng:

```ts
type Partial = Readonly<{
  matched: number;
  completedCount: number;
  totalSeconds: number;
  maxSeconds: number;
}>;
```

Cho hai kết quả `A` và `B`, định nghĩa:

```text
merge(A, B) = {
  matched:        A.matched + B.matched,
  completedCount: A.completedCount + B.completedCount,
  totalSeconds:   A.totalSeconds + B.totalSeconds,
  maxSeconds:     max(A.maxSeconds, B.maxSeconds)
}

identity = {
  matched: 0, completedCount: 0,
  totalSeconds: 0, maxSeconds: 0
}
```

Với **dữ liệu đầu vào không âm** và tổng nằm trong miền số nguyên chính xác, `merge` có:

- **Phần tử đơn vị**: gộp `identity` không đổi kết quả.
- **Tính kết hợp**: `merge(merge(A,B),C)` cho cùng giá trị như `merge(A,merge(B,C))`.
- **Tính giao hoán** trong hợp đồng số nguyên này: thứ tự gộp các partial không ảnh hưởng giá trị.

Nhờ đó worker có thể chạy độc lập, và main có thể gộp theo thứ tự kết quả tùy ý. **Không phải phép tổng hợp nào cũng có các tính chất này**:

| Phép tính | Có thể gộp partial không? | Cách đúng |
|---|---|---|
| `COUNT` | Có | Cộng các count. |
| `SUM` số nguyên không tràn | Có | Cộng các tổng. |
| `MAX` dữ liệu không âm | Có | Lấy max với đơn vị 0. |
| `AVG` | Có qua trạng thái trung gian | Giữ **sum và count**, chia một lần sau merge. |
| `COUNT DISTINCT` | **Không** bằng cách cộng distinct từng chunk | Gộp tập ID hoặc dùng cấu trúc distinct phù hợp. |
| Median chính xác | Không chỉ từ median cục bộ | Cần giữ dữ liệu/thuật toán quantile phù hợp. |
| Cộng `float` theo nhiều thứ tự | Có thể khác bit | Chọn chính sách số học, thứ tự merge/tolerance rõ. |

Phép `AVG` không nên tính trung bình của các trung bình theo chunk nếu kích thước chunk khác nhau. Chunk cuối có thể nhỏ hơn rất nhiều; trung bình không trọng số của các giá trị trung bình cục bộ sẽ **sai**.

## 7. SharedArrayBuffer: chia sẻ payload nhưng không chia sẻ biến tổng

Trong Node.js, `worker_threads` cho phép tạo nhiều worker chạy JavaScript trên các luồng riêng. Nếu gửi một `Array` object lớn trong thông điệp, cơ chế structured clone có thể tạo chi phí sao chép dữ liệu không nhỏ. Với các cột số, `SharedArrayBuffer` cho phép main và worker cùng tạo view lên **một vùng byte dùng chung**.

```mermaid
flowchart TD
    A[Main: tạo ba SharedArrayBuffer] --> B[Điền cột, dữ liệu bất biến khi xử lý]
    B --> C[Khởi tạo W workers]
    C --> D[Worker 0: các chunk 0 W 2W]
    C --> E[Worker 1: các chunk 1 W+1]
    C --> F[Worker W-1: các chunk tương ứng]
    D --> G[Partial aggregate 0]
    E --> H[Partial aggregate 1]
    F --> I[Partial aggregate W-1]
    G --> J[Main: merge]
    H --> J
    I --> J
    J --> K[So với oracle tuần tự]
```

**Hợp đồng an toàn của lab**:

1. Main **điền hết cột** trước khi khởi tạo worker.
2. Trong thời gian các worker đọc, **không ai sửa** ba buffer nguồn.
3. Mỗi worker chỉ ghi vào **biến cục bộ** của mình.
4. Partial được gửi về main qua `postMessage`; main gộp **sau khi** worker đã tính xong.

Vì không có shared mutation trong giai đoạn tính, bài lab **không cần `Atomics.add` cho biến tổng**. Nếu dữ liệu nguồn bị cập nhật đồng thời, cần giao thức snapshot/double buffer/version hoặc synchronization đúng nghĩa; `SharedArrayBuffer` tự nó **không bảo đảm** reader thấy một snapshot nhất quán của nhiều cột.

## 8. Thiết kế generator xác định và oracle tuần tự

Để dễ tái hiện, ta chọn dữ liệu tổng hợp theo công thức, không dùng `Math.random()`:

```text
Với mỗi i trong [0, n):
  courseCode[i]  = i % 16
  secondsSpent[i] = (i * 13) % 900
  completed[i]   = (i % 7 === 0) ? 1 : 0

targetCourse = 3
```

Các giá trị đủ nhỏ để không xảy ra tràn số trong giới hạn **n ≤ 8.000.000** của bài. Tổng giây tối đa thấp hơn `8.000.000 × 899 = 7.192.000.000`, cách xa `Number.MAX_SAFE_INTEGER`. Vì vậy, phép cộng số nguyên JavaScript cho kết quả chính xác và có thể dùng `assert.deepStrictEqual`.

Với `n=32`, hàng khớp `courseCode === 3` chỉ có **i=3** và **i=19**:

```text
i=3:   secondsSpent = 39,  completed = 0
i=19:  secondsSpent = 247, completed = 0

Kết quả mong đợi:
  matched        = 2
  completedCount = 0
  totalSeconds   = 286
  maxSeconds     = 247
```

Đây là một **golden fixture nhỏ** độc lập với code để phát hiện lỗi logic cơ bản. Với dữ liệu lớn hơn, một vòng lặp tuần tự dễ đọc sẽ đóng vai trò **oracle tham chiếu**. Hai cách kiểm tra bổ sung cho nhau: nếu cả tuần tự và song song cùng có một lỗi, fixture độc lập vẫn có thể phát hiện.

## 9. Mã chính: `aggregate.mjs`

Chép **toàn bộ** mã sau vào `aggregate.mjs`. Chương trình tạo dữ liệu SoA bằng ba `SharedArrayBuffer`, tính oracle tuần tự, khởi tạo worker theo số chunk, gộp partial và đối chiếu kết quả.

```js
// aggregate.mjs — Node.js 20+, chỉ dùng thư viện chuẩn.
import assert from "node:assert/strict";
import { availableParallelism } from "node:os";
import { performance } from "node:perf_hooks";
import { Worker } from "node:worker_threads";

const MAX_ROWS = 8_000_000;
const COURSE_COUNT = 16;
const TARGET = 3;

const n = Number(process.argv[2] ?? 3_000_000);
const chunkSize = Number(process.argv[3] ?? 65_536);
const requestedWorkers = Number(
  process.argv[4] ?? Math.min(4, availableParallelism())
);

function checkNonnegativeInteger(value, label, max) {
  if (!Number.isSafeInteger(value) || value < 0 || value > max) {
    throw new Error(label + " phải là số nguyên trong [0, " + max + "]");
  }
}

checkNonnegativeInteger(n, "n", MAX_ROWS);
checkNonnegativeInteger(chunkSize, "chunkSize", MAX_ROWS);
checkNonnegativeInteger(requestedWorkers, "requestedWorkers", 32);
if (chunkSize === 0 || requestedWorkers === 0) {
  throw new Error("chunkSize và requestedWorkers phải > 0");
}

function makeColumns(rowCount) {
  // SharedArrayBuffer là payload dùng chung, không chuyển copy qua message.
  const courseBuffer = new SharedArrayBuffer(
    rowCount * Uint8Array.BYTES_PER_ELEMENT
  );
  const secondsBuffer = new SharedArrayBuffer(
    rowCount * Uint32Array.BYTES_PER_ELEMENT
  );
  const completedBuffer = new SharedArrayBuffer(
    rowCount * Uint8Array.BYTES_PER_ELEMENT
  );

  const course = new Uint8Array(courseBuffer);
  const seconds = new Uint32Array(secondsBuffer);
  const completed = new Uint8Array(completedBuffer);

  for (let i = 0; i < rowCount; i++) {
    course[i] = i % COURSE_COUNT;
    seconds[i] = (i * 13) % 900;
    completed[i] = i % 7 === 0 ? 1 : 0;
  }
  return {
    course, seconds, completed,
    courseBuffer, secondsBuffer, completedBuffer
  };
}

function serialReference(data, target) {
  let matched = 0;
  let completedCount = 0;
  let totalSeconds = 0;
  let maxSeconds = 0;

  for (let i = 0; i < data.course.length; i++) {
    if (data.course[i] !== target) continue;
    matched++;
    if (data.completed[i] === 1) completedCount++;
    const value = data.seconds[i];
    totalSeconds += value;
    if (value > maxSeconds) maxSeconds = value;
  }
  return { matched, completedCount, totalSeconds, maxSeconds };
}

function identity() {
  return {
    matched: 0, completedCount: 0, totalSeconds: 0,
    maxSeconds: 0, visitedRows: 0, chunks: 0
  };
}

function merge(a, b) {
  return {
    matched: a.matched + b.matched,
    completedCount: a.completedCount + b.completedCount,
    totalSeconds: a.totalSeconds + b.totalSeconds,
    maxSeconds: Math.max(a.maxSeconds, b.maxSeconds),
    visitedRows: a.visitedRows + b.visitedRows,
    chunks: a.chunks + b.chunks
  };
}

function launchWorker(data, workerIndex, workerCount, totalRows, size) {
  return new Promise((resolve, reject) => {
    const worker = new Worker(
      new URL("./aggregate-worker.mjs", import.meta.url),
      {
        workerData: {
          courseBuffer: data.courseBuffer,
          secondsBuffer: data.secondsBuffer,
          completedBuffer: data.completedBuffer,
          n: totalRows,
          chunkSize: size,
          targetCourse: TARGET,
          workerIndex,
          workerCount
        }
      }
    );

    let received = false;
    let partial;
    let settled = false;

    worker.once("message", message => {
      partial = message;
      received = true;
    });
    worker.once("error", error => {
      if (settled) return;
      settled = true;
      reject(error);
    });
    worker.once("exit", code => {
      if (settled) return;
      settled = true;
      if (code !== 0 || !received) {
        reject(new Error(
          "Worker " + workerIndex + " thoát: code=" + code +
          ", received=" + received
        ));
      } else {
        resolve(partial);
      }
    });
  });
}

async function parallelAggregate(data, totalRows, size, count) {
  if (count === 0) return identity(); // n=0: không tạo worker.
  const jobs = Array.from(
    { length: count },
    (_, workerIndex) =>
      launchWorker(data, workerIndex, count, totalRows, size)
  );
  const partials = await Promise.all(jobs);
  return partials.reduce(merge, identity());
}

const totalChunks = Math.ceil(n / chunkSize);
const workerCount = Math.min(requestedWorkers, totalChunks);

const buildStarted = performance.now();
const data = makeColumns(n);
const buildMs = performance.now() - buildStarted;

const serialStarted = performance.now();
const expected = serialReference(data, TARGET);
const serialMs = performance.now() - serialStarted;

// Golden fixture độc lập với oracle cho dữ liệu rất nhỏ.
if (n === 32) {
  assert.deepStrictEqual(expected, {
    matched: 2, completedCount: 0,
    totalSeconds: 286, maxSeconds: 247
  });
}
// Kiểm tra số row khớp bằng một công thức độc lập.
const expectedMatched = n <= TARGET
  ? 0 : Math.floor((n - 1 - TARGET) / COURSE_COUNT) + 1;
assert.equal(expected.matched, expectedMatched);

const parallelStarted = performance.now();
const partial = await parallelAggregate(data, n, chunkSize, workerCount);
const parallelMs = performance.now() - parallelStarted;

// Không được bỏ sót hoặc quét trùng chỉ số.
assert.equal(partial.visitedRows, n);
assert.equal(partial.chunks, totalChunks);
const actual = {
  matched: partial.matched,
  completedCount: partial.completedCount,
  totalSeconds: partial.totalSeconds,
  maxSeconds: partial.maxSeconds
};
assert.deepStrictEqual(actual, expected);
assert.ok(Number.isSafeInteger(actual.totalSeconds));

console.log(JSON.stringify({
  input: { n, targetCourse: TARGET, chunkSize,
           totalChunks, workerCount },
  aggregate: actual,
  verification: "PASS",
  payloadBytes: n * 6,
  timingsMs: {
    build: Number(buildMs.toFixed(3)),
    serialKernel: Number(serialMs.toFixed(3)),
    parallelWithWorkerStartup: Number(parallelMs.toFixed(3))
  },
  observedSpeedup: parallelMs > 0
    ? Number((serialMs / parallelMs).toFixed(3))
    : null
}, null, 2));
```

**Giải thích quan trọng:** `parallelWithWorkerStartup` đo **cả việc tạo worker, khởi động module, chạy và nhận kết quả**. `serialKernel` chỉ đo vòng lặp tuần tự khi dữ liệu đã chuẩn bị. Vì vậy, tỷ lệ `observedSpeedup` trong chương trình là **quan sát một lần chạy**, **không phải** một benchmark chuẩn so sánh kernel thuần trong các điều kiện tương đương. Ta vẫn in nó để thảo luận overhead của bài toán chạy một lần, không dùng làm lời khẳng định “song song nhanh X lần”.

Trong một dịch vụ chạy liên tục, có thể tạo **pool worker cố định và warm-up**; khi đó cần benchmark throughput qua nhiều job, không tạo worker mới cho mỗi lần gọi. Ngược lại, nếu nhu cầu là một CLI chạy đúng một lần rồi thoát, chi phí khởi động worker **là chi phí thực** cần tính.

## 10. Mã worker: `aggregate-worker.mjs`

Chép **toàn bộ** đoạn sau vào tệp thứ hai, cùng thư mục với `aggregate.mjs`. Worker chỉ nhận metadata phân công, **không nhận bản sao từng row**. Ba `SharedArrayBuffer` truyền qua `workerData` tham chiếu tới payload dùng chung.

```js
// aggregate-worker.mjs — Node.js 20+
import { parentPort, workerData } from "node:worker_threads";

if (parentPort === null) {
  throw new Error("Tệp này phải chạy trong worker_threads");
}

const {
  courseBuffer, secondsBuffer, completedBuffer,
  n, chunkSize, targetCourse, workerIndex, workerCount
} = workerData;

const course = new Uint8Array(courseBuffer);
const seconds = new Uint32Array(secondsBuffer);
const completed = new Uint8Array(completedBuffer);

if (course.length !== n || seconds.length !== n ||
    completed.length !== n ||
    !Number.isSafeInteger(chunkSize) || chunkSize <= 0 ||
    !Number.isSafeInteger(workerCount) || workerCount <= 0 ||
    workerIndex < 0 || workerIndex >= workerCount) {
  throw new Error("Thông số worker hoặc chiều dài cột không hợp lệ");
}

const partial = {
  matched: 0,
  completedCount: 0,
  totalSeconds: 0,
  maxSeconds: 0,
  visitedRows: 0, // Dùng để kiểm tra phân hoạch.
  chunks: 0
};

const totalChunks = Math.ceil(n / chunkSize);

// Mỗi worker nhận chunk r, r+W, r+2W, ...
for (let chunkId = workerIndex;
     chunkId < totalChunks;
     chunkId += workerCount) {

  const start = chunkId * chunkSize;
  const end = Math.min(n, start + chunkSize);
  partial.chunks++;
  partial.visitedRows += end - start;

  for (let i = start; i < end; i++) {
    if (course[i] !== targetCourse) continue;
    partial.matched++;
    if (completed[i] === 1) partial.completedCount++;

    const value = seconds[i];
    partial.totalSeconds += value;
    if (value > partial.maxSeconds) partial.maxSeconds = value;
  }
}

// Chỉ chuyển một kết quả nhỏ. Không gửi toàn bộ mảng về main.
parentPort.postMessage(partial);
```

**Không worker nào ghi vào buffer dùng chung**; `partial` là object cục bộ do mỗi luồng sở hữu. Vì thế các phép cộng cục bộ không tạo race. `worker_threads` chỉ phù hợp khi CPU có thể chạy nhiều luồng hoặc giúp giảm tải công việc tính toán cho main event loop; nó không biến mọi tác vụ I/O bất đồng bộ thành nhanh hơn.

Nếu worker bị lỗi hoặc thoát không có kết quả, main sẽ báo lỗi thay vì dùng **partial thiếu** để trả kết quả sai. Trong hệ thống thật có hàng nghìn job, cần thêm timeout, retry có idempotency, kiểm soát queue, giới hạn số worker và chiến lược shutdown/cleanup.

## 11. Thực hiện lab theo từng mốc

Sau khi tạo hai file, thực hiện lần lượt:

### Mốc A — Bảo đảm logic đúng trên dữ liệu nhỏ

```text
node aggregate.mjs 0 6 2
node aggregate.mjs 1 6 2
node aggregate.mjs 17 6 3
node aggregate.mjs 32 6 2
```

Các kỳ vọng:

- `n=0`: không có worker, mọi chỉ số bằng 0, `visitedRows=0`, `chunks=0`.
- `n=1`: chỉ một chunk và một worker; vì `course[0]=0`, khóa học 3 chưa có bản ghi.
- `n=17`, `chunkSize=6`: có **3 chunk**, phần cuối gồm 5 hàng; số hàng đã duyệt phải là 17.
- `n=32`: khớp đúng fixture `{matched:2, completedCount:0, totalSeconds:286, maxSeconds:247}`.

Nếu các assert đạt, chương trình in `verification: "PASS"`. Nếu một assert lỗi, **không coi kết quả đo là hợp lệ**; phải sửa lỗi chia khối, kiểu dữ liệu hoặc phép gộp trước khi bàn tới tốc độ.

### Mốc B — Thay kích thước khối và số worker

```text
node aggregate.mjs 100003 1 1
node aggregate.mjs 100003 1024 2
node aggregate.mjs 100003 8192 4
node aggregate.mjs 100003 65536 8
node aggregate.mjs 100003 200000 8
```

Các lần chạy phải trả **cùng giá trị aggregate** dù `totalChunks` và `workerCount` khác nhau. Khi `chunkSize > n`, chương trình chỉ tạo **1 chunk và 1 worker**, tránh tạo nhiều luồng không có việc.

Trường hợp `chunkSize=1` có 100.003 chunk nhưng mỗi worker chạy nhiều vòng lặp rất ngắn; trong implementation này không gửi một message cho từng chunk, nên overhead **không giống** hệ thống queue một task/message mỗi chunk. Dù vậy, số vòng điều khiển chunk tăng và giảm locality, tạo điểm so sánh hợp lý.

### Mốc C — Nhiều dữ liệu hơn

```text
node aggregate.mjs 1000000 16384 2
node aggregate.mjs 3000000 65536 4
node aggregate.mjs 8000000 131072 4
```

Lưu lại `buildMs`, `serialKernel` và `parallelWithWorkerStartup`. **Đừng so trực tiếp một con số trên máy A với máy B**: CPU, số lõi, RAM, JIT, hệ điều hành, GC và tải nền có thể thay đổi nhiều. Hãy kiểm tra lại **kết quả đúng** ở mọi cấu hình trước.

## 12. Một bảng kiểm tra cần điền sau khi chạy

| `n` | `chunkSize` | `workerCount` thực | `totalChunks` | `visitedRows` | So với tuần tự | Thời gian tuần tự | Thời gian song song |
|---:|---:|---:|---:|---:|---|---|---|
| 0 | 6 | 0 | 0 | 0 | PASS mong đợi | Điền sau khi chạy | Điền sau khi chạy |
| 17 | 6 | 3 | 3 | 17 | PASS mong đợi | Điền sau khi chạy | Điền sau khi chạy |
| 32 | 6 | 2 | 6 | 32 | PASS mong đợi | Điền sau khi chạy | Điền sau khi chạy |
| 1.000.000 | 65.536 | Tùy worker yêu cầu | 16 | 1.000.000 | Kiểm tra khi chạy | Điền sau khi chạy | Điền sau khi chạy |
| 3.000.000 | 65.536 | Tùy worker yêu cầu | 46 | 3.000.000 | Kiểm tra khi chạy | Điền sau khi chạy | Điền sau khi chạy |

**Các giá trị thời gian không được điền sẵn**: chúng là kết quả phải quan sát trên máy thực tế. Bảng cố ý phân biệt **giá trị cấu hình suy ra bằng toán** với **số đo thực nghiệm**.

Nếu hai cấu hình cùng n cho kết quả khác nhau, hãy kiểm tra thứ tự:

1. `totalChunks = Math.ceil(n/chunkSize)` có đúng không?
2. Mỗi chunk dùng `start <= i < end` và `end = min(n,start+C)` chưa?
3. Worker có quét chunk theo `workerIndex + k*workerCount` không?
4. Có worker nào trả lỗi hoặc không gửi partial không?
5. Hàm merge có quên `maxSeconds` hay `completedCount` không?
6. Có dữ liệu nào bị main hoặc worker khác sửa trong lúc tổng hợp không?

## 13. Tại sao không cho mọi worker cùng cập nhật một biến tổng?

Một cách viết dễ mắc lỗi:

```js
// CHỈ LÀ MÃ MINH HỌA LỖI — không dùng cho chương trình chính.
// shared[0] nằm trong SharedArrayBuffer:
const oldValue = shared[0];
shared[0] = oldValue + localSum;
```

Hai worker có thể cùng đọc `oldValue` rồi ghi hai kết quả khác nhau, làm mất một lần cộng (*lost update*). Dùng `Atomics.add` cho một số kiểu mảng nguyên thủy có thể tránh race của phép cộng, nhưng **không giải quyết toàn bộ bài toán thiết kế**:

- Tất cả worker tranh **một vị trí bộ nhớ**, có thể tạo contention và cache-line bouncing.
- Một phép tổng hợp gồm nhiều field cần công bố **cùng một phiên bản**, không thể coi bốn phép `Atomics.add` tách rời là một transaction.
- Các phép tính như `max` hoặc cấu trúc phức tạp có quy tắc atomic riêng; không phải chỉ đổi toán tử cộng.
- Tràn số hoặc miền `BigInt` phải được quản lý đúng.

Trong bài lab, mỗi worker giữ partial trong vùng cục bộ rồi gửi một lần về main. Cách này thường **dễ chứng minh tính đúng** và giảm số lần đồng bộ trong vòng lặp nóng. Nếu muốn giữ partial trong shared memory, có thể cấp **một vùng riêng mỗi worker** và sử dụng cơ chế báo hiệu hoàn thành; vẫn phải đảm bảo memory ordering/lifetime và hạn chế **false sharing** giữa các cache line.

## 14. Khi nào round-robin chunk chưa cân bằng?

Bài lab phân công chunk `j` cho worker `j mod W`. Điều đó hợp lý khi **chi phí xử lý mỗi hàng xấp xỉ bằng nhau**. Nhưng với một pipeline thực:

- Một số chunk chỉ có 1% bản ghi cần tính, chunk khác có 99%.
- Bản ghi có payload JSON hoặc chuỗi dài ngắn khác nhau.
- Một số phép chuyển đổi phải tra index/lookup I/O.
- Một worker gặp GC, hệ điều hành preempt hoặc tranh tài nguyên khác.

Khi ấy, **cùng số chunk chưa chắc cùng thời gian**. Có thể dùng một **task queue**:

```text
Main:
  pendingChunks = [chunk0, chunk1, chunk2, ...]
  Khi worker rảnh: giao chunk tiếp theo
  Nhận partial -> merge hoặc lưu partial theo chunkId

Worker:
  nhận [start,end) -> tính partial -> trả partial + chunkId
  sau đó nhận chunk kế tiếp
```

Ưu điểm là cân bằng tải linh hoạt; chi phí là **message scheduling, queue contention và số task**. Với chunk rất nhỏ, overhead lập lịch có thể vượt thời gian xử lý dữ liệu. Với chunk rất lớn, một worker giữ chunk nặng sẽ thành điểm cuối (*straggler*) làm cả job chờ.

Trong thực tế có thể thử **static partition**, **round-robin**, **work stealing** hoặc **dynamic queue**, nhưng đều cần đo trên phân bố dữ liệu thật và giữ đúng tính chất “mỗi chunk được commit kết quả một lần”.

## 15. Chọn chunk size theo overhead và tính cục bộ

`chunkSize` không có một giá trị tối ưu chung:

| Chunk | Lợi ích có thể có | Rủi ro |
|---|---|---|
| Rất nhỏ | Cân bằng việc lệch tốt, điểm hủy/tiến độ mịn | Nhiều task/message hoặc overhead vòng điều khiển. |
| Vừa | Khấu hao overhead, tận dụng quét liên tục và cache | Vẫn cần thử theo phần cứng/data layout. |
| Rất lớn | Ít scheduling overhead, đọc tuần tự dài | Ít chunk hơn worker, straggler, bộ nhớ/latency đuôi. |
| Bằng toàn bộ n | Chỉ có một chunk | Không có song song hóa thực chất. |

Trong ví dụ, payload ba cột là **6 byte/row**. Một chunk 65.536 row tương ứng **393.216 byte payload logic** được quét, chưa tính alignment/caches/runtime. Điều này **không có nghĩa** chunk “vừa cache L2” hay chắc chắn nhanh: bộ nhớ được giữ trong ba vùng riêng, các mức cache phụ thuộc máy, và nhiều worker còn tranh băng thông.

Khi làm benchmark, thử các giá trị như `4.096`, `16.384`, `65.536` và `262.144`, đồng thời ghi số worker, số chunk và thời gian. Chọn theo **metric toàn job** và tính đúng, không chỉ vì một kích thước là lũy thừa của hai.

## 16. Tốc độ song song: định luật Amdahl và giới hạn tài nguyên

Nếu phần có thể chạy song song chiếm tỷ lệ `p` của thời gian tuần tự và có `W` worker lý tưởng, giới hạn speedup theo **Amdahl**:

\[
S(W) = \frac{1}{(1-p)+p/W}.
\]

Ví dụ **giả định minh họa**, với `p=0,9` và `W=4`:

\[
S(4)=\frac{1}{0{,}1+0{,}9/4}
    =\frac{1}{0{,}325}\approx 3{,}08.
\]

Đó là giới hạn theo mô hình lý tưởng, **chưa tính** worker startup, scheduling, serialization, contention, GC và memory bandwidth. Nếu thực tế phần xử lý chỉ chiếm 20% thời gian request vì phần còn lại chờ database, tăng tốc phần xử lý tới 4 lần cũng không biến API thành 4 lần nhanh hơn.

**Một giới hạn khác là băng thông bộ nhớ.** Khi nhiều worker cùng quét các cột lớn, CPU có thể không còn bị giới hạn bởi số phép cộng mà bởi tốc độ chuyển byte qua cache/DRAM. Thêm worker sau điểm bão hòa có thể làm throughput đứng yên hoặc xấu đi do tranh băng thông.

Nên phân biệt:

- **Speedup** = thời gian thuật toán tuần tự / thời gian thuật toán song song **cho cùng công việc và phạm vi đo**.
- **Efficiency** = speedup / số worker, khi dùng một mô hình đo hợp lệ.
- **Throughput** = công việc hoàn thành/giây, phù hợp khi chạy nhiều job.
- **Latency** = thời gian một job hoặc request hoàn thành, bao gồm queue nếu yêu cầu sản phẩm.

Không suy ra bốn đại lượng đó từ một dòng log `workerCount=4`.

## 17. Kiểm tra thời gian: chưa đủ chỉ chạy một lượt

Code chính in `serialKernel` và `parallelWithWorkerStartup`. Để có kết luận về hiệu năng, một quy trình chặt chẽ hơn cần:

1. **Đo nhiều process độc lập**, không chỉ nhiều iteration trong một process.
2. **Warm-up tương ứng** cho kernel ở main và worker, vì V8 JIT có nhiều giai đoạn tối ưu.
3. **Giữ worker pool sống** nếu workload thật là nhiều job; đo riêng startup và steady-state.
4. **Đổi thứ tự thử nghiệm** để giảm sai lệch do cache, CPU thermal và tải nền.
5. **Tiêu thụ và kiểm tra output** để không đo một phép tính vô nghĩa.
6. **Đo cả cấp phát, GC, RSS, CPU utilization và memory bandwidth** khi cần tìm nguyên nhân.
7. **Thử nhiều n, chunkSize, workerCount** với dữ liệu và phân bố cố định.
8. **Đo end-to-end** từ decode/validation tới serialization hoặc commit nếu đó là đường nghiệp vụ cần cải thiện.

| Metric | Câu hỏi trả lời | Điều không thể tự suy ra |
|---|---|---|
| `ms/job` | Một lượt tổng hợp hoàn thành nhanh đến đâu? | Latency API nếu DB/network không nằm trong phép đo. |
| `record/s` | Bao nhiêu bản ghi được quét mỗi giây? | Tính đúng khi có skip/duplicate; phải kiểm tra riêng. |
| `allocated bytes/job` | Tạo bao nhiêu bộ nhớ tạm? | Bộ nhớ còn sống hoặc RSS, nếu thiếu dữ liệu khác. |
| `p95/p99` | Phân bố đuôi của nhiều job/request | Kết luận vững từ vài chục mẫu. |
| `GC pause` | Độ trễ do thu gom rác | Toàn bộ nguyên nhân chậm nếu còn I/O và contention. |
| `worker CPU` | Các worker có thực sự dùng CPU? | Kernel được vector hóa hoặc tận dụng cache tốt. |

**Không cộng các p95 của từng bước rồi gọi đó là p95 của toàn job.** Với các bước có thể chồng lấp (streaming, pipeline async), phải đo trực tiếp đường end-to-end hoặc dùng tracing với mốc thời gian nhất quán.

## 18. Số nguyên, số thực và khả năng tái hiện kết quả

Bài chính dùng số nguyên không âm trong miền an toàn, vì vậy tổng `totalSeconds` **không phụ thuộc thứ tự gộp**. Với số thực, điều này có thể không còn đúng ở mức bit:

```js
const a = 1e16;
const b = -1e16;
const c = 1;

console.log((a + b) + c); // 1
console.log(a + (b + c)); // 0, do làm tròn IEEE 754
```

Khi chia thành chunk, phép cộng thực hiện theo nhóm khác nhau, nên partial sum và kết quả cuối có thể lệch vài bit so với một vòng quét tuần tự. Điều này không nhất thiết là lỗi, nhưng phải được **quy định trong hợp đồng**:

- Nếu dữ liệu là **tiền hoặc bộ đếm chính xác**, cân nhắc số nguyên theo đơn vị nhỏ nhất hoặc decimal với giới hạn rõ.
- Nếu dữ liệu là tọa độ hoặc thống kê float, dùng **sai số tuyệt đối/tương đối** phù hợp miền giá trị.
- Nếu cần **bitwise reproducibility**, cố định thứ tự reduction, dùng thuật toán/kiểu số phù hợp và kiểm soát compiler/FMA nếu cần.
- Nếu tổng `number` có thể vượt `Number.MAX_SAFE_INTEGER`, không âm thầm tiếp tục cộng: dùng `BigInt` hoặc chiến lược xử lý chia phần/bù tràn có quy tắc.

**Không phải mọi phép reduction đều kết hợp**: phép trừ, chia hoặc phép cập nhật có side effect phụ thuộc thứ tự không thể chia/gộp tùy ý. Cần nhận diện **toán tử kết hợp và phần tử đơn vị** trước khi song song hóa.

## 19. Xử lý dữ liệu quá lớn để nằm hết trong RAM

`SharedArrayBuffer` trong bài phù hợp khi toàn bộ dataset **đã có trong RAM**. Với dữ liệu lớn hơn khả năng bộ nhớ, cần thiết kế **streaming theo lô**:

```text
Đọc từ file / object storage / DB cursor
                 |
                 v
       Decode & Validate theo batch
                 |
                 v
         Bounded work queue
          /      |      \
         v       v       v
       Worker  Worker  Worker
          \      |      /
           v     v     v
       Partial aggregates
                 |
                 v
           Final merge
```

Những yêu cầu bổ sung:

1. **Backpressure:** khi worker xử lý chậm, nguồn đọc phải giảm tốc hoặc dừng nạp thay vì tích lũy vô hạn batch trong RAM.
2. **Ranh giới bản ghi:** đọc một chunk byte từ file JSON/CSV không có nghĩa chunk đó kết thúc ở biên record; parser phải xử lý dữ liệu bị chia qua nhiều lần đọc.
3. **Validation/Schema:** không gửi dữ liệu chưa được chuẩn hóa sang kernel số học nếu điều đó làm thay đổi hợp đồng.
4. **Ownership:** nếu chuyển `ArrayBuffer` bằng *transfer list*, sender không được tiếp tục sử dụng buffer đã chuyển quyền; nếu dùng `SharedArrayBuffer`, phải có quy tắc lifetime/đồng bộ.
5. **Checkpoint và retry:** chunk lỗi được xử lý lại thế nào, có thể bị gộp kết quả hai lần không?
6. **Chính sách lỗi:** một record sai làm dừng cả job, bỏ qua có ghi nhận, hay đi vào dead-letter queue?
7. **Tính nhất quán:** khi nguồn thay đổi trong lúc đọc, toàn job đang xử lý snapshot nào?

Nếu cơ sở dữ liệu hỗ trợ truy vấn tổng hợp, đôi khi **đẩy `GROUP BY`/`SUM` xuống DB** hiệu quả hơn chuyển hàng triệu bản ghi qua mạng rồi xử lý trong Node. Chọn kiến trúc theo nơi đặt dữ liệu và chi phí thực, không áp dụng worker threads như mặc định.

## 20. Lập kế hoạch batch và tránh xử lý trùng khi retry

Trong chương trình trong RAM, mỗi worker xử lý chunk một lần và main nhận một partial. Với hệ phân tán hoặc streaming, một chunk có thể được **gửi lại** do timeout:

```text
chunk 7 -> worker A tính xong -> gửi kết quả
                          \
                           ACK bị mất

Scheduler timeout -> gửi lại chunk 7 cho worker B

Nếu main gộp cả hai kết quả:
  Tổng bị đếm trùng chunk 7.
```

Một cách xử lý là gắn **`jobId + chunkId + inputVersion`** cho từng kết quả và dùng cơ chế commit **idempotent**:

- Chỉ chấp nhận **một kết quả đã commit** cho mỗi cặp `(jobId, chunkId)` trong cùng phiên bản input.
- Nếu retry trả cùng chunk và version, nhận biết bản sao thay vì cộng thêm.
- Nếu inputVersion thay đổi, không được gộp partial của hai snapshot như cùng một phép tính.
- Nếu cần checkpoint, lưu trạng thái tổng hợp hoặc bộ partial đã commit với atomicity phù hợp.

Đây là vấn đề **exactly-once effect**, không chỉ “mỗi worker xử lý một lần”. Trong một hệ có giao tiếp lỗi, quá trình tính có thể chạy nhiều lần nhưng **tác dụng gộp phải được kiểm soát**. Không nên chỉ dựa vào số message đã nhận hoặc timestamp để suy ra tính duy nhất.

## 21. Liên hệ ECS, AoSoA và SIMD

Lý thuyết chia khối được dùng nhiều trong **Entity Component System (ECS)**. Một system có thể quét các chunk chứa `Position`, `Velocity` và `Mass`, với mỗi chunk tạo một partial, chẳng hạn năng lượng tổng hoặc số entity đang hoạt động.

| Bố trí / kỹ thuật | Đơn vị chia việc | Rủi ro cần chú ý |
|---|---|---|
| **AoS** | Khoảng row liên tiếp | Object/struct có thể lớn; các field lạnh có thể bị tải. |
| **SoA** | Khoảng chỉ số chung trên các cột | Tất cả cột phải **căn theo cùng entity/ID**. |
| **AoSoA** | Chunk có kích thước cố định B | Lane cuối không đầy, chunk capacity và padding. |
| **ECS archetype** | Chunk chứa entity cùng tập component | Entity có thể đổi chunk sau structural change; snapshot/query consistency. |
| **SIMD kernel** | Vector lane trong một chunk | Phụ thuộc iteration, mask/tail, aliasing và độ chính xác số thực. |

Trong bài, `course[i]`, `seconds[i]` và `completed[i]` phải cùng thuộc **một row logic**. Nếu một worker nhận cột `course` từ snapshot S1 và cột `seconds` từ S0, phép tính có thể đúng về cú pháp nhưng **sai về dữ liệu**. Tương tự, trong ECS, xóa bằng swap-and-pop phải cập nhật mapping ID→slot và không được song song hóa việc di chuyển entity với system đọc khi chưa có synchronization.

**SIMD và đa luồng là hai trục khác nhau**: SIMD xử lý nhiều phần tử bằng một nhóm lệnh trên **một lõi**, còn đa luồng chia công việc qua **nhiều luồng/lõi**. Có thể kết hợp chúng nếu kernel độc lập và layout phù hợp, nhưng cả hai đều có thể chạm giới hạn băng thông bộ nhớ. Không suy speedup bằng phép nhân “số core × số lane”.

## 22. Những lỗi thường gặp trong bài thực hành

| Lỗi | Triệu chứng | Cách sửa |
|---|---|---|
| Dùng `i <= end` | Đếm trùng phần tử ở biên chunk. | Dùng khoảng `[start,end)`. |
| Quên `Math.min(n, start+C)` | Truy cập ngoài miền ở chunk cuối. | Chặn `end` tại n. |
| Chia số chunk bằng `Math.floor(n/C)` | Bỏ sót chunk cuối không đầy. | Dùng `Math.ceil(n/C)`. |
| Tạo nhiều worker hơn chunk | Worker không có việc, tốn startup. | Giới hạn `W <= totalChunks`. |
| Worker cùng ghi biến tổng shared | Race hoặc contention. | Dùng partial cục bộ rồi merge. |
| Chỉ cộng average từng chunk | Trung bình cuối sai nếu chunk khác kích thước. | Gộp `sum` và `count`, chia một lần. |
| Gộp distinct count từng chunk | ID ở nhiều chunk bị đếm trùng. | Gộp set/thuật toán distinct thích hợp. |
| Worker đọc buffer khi main đang cập nhật | Kết quả lai giữa các phiên bản. | Snapshot, ownership, version/lock phù hợp. |
| Dùng `Float32Array` cho ID/bộ đếm lớn | Làm tròn hoặc mất chính xác. | Chọn kiểu số theo hợp đồng; validate trước khi ghi. |
| Đo một lần rồi tuyên bố speedup | JIT, startup, GC và CPU scheduling làm nhiễu. | Warm-up, nhiều process, cùng ranh giới đo. |
| Chunk rất nhỏ, mỗi chunk một message | Message overhead vượt thời gian tính. | Tăng chunk hoặc phân nhiều chunk cho một worker. |
| Chunk rất lớn so với số worker | Không tận dụng hết CPU hoặc straggler. | Tăng số chunk và đo cân bằng. |
| Không gắn chunkId khi có retry | Gộp partial lặp, tổng sai. | Idempotent commit theo job/chunk/version. |
| Dữ liệu sai bị bỏ qua im lặng | Tổng hợp nhanh nhưng không đúng nghiệp vụ. | Validation và chính sách lỗi tường minh. |

## 23. Bài tập mở rộng để người học tự làm

### Bài A — Đổi phép tổng hợp thành trung bình đúng

Thêm `averageSeconds` vào đầu ra nhưng **không gửi trung bình cục bộ** từ worker. Hãy giữ `sum` và `count`, sau merge mới tính:

```text
averageSeconds =
  matched === 0 ? null : totalSeconds / matched
```

Giải thích vì sao với chunk có 100 bản ghi khớp và chunk có 1 bản ghi khớp, lấy trung bình không trọng số của hai average cục bộ sẽ không đúng.

### Bài B — Tổng hợp theo nhiều khóa học

Thay `targetCourse=3` bằng tổng hợp cho **16 mã khóa học**. Mỗi worker có thể dùng `Uint32Array` đếm số bản ghi và `Float64Array` cho tổng giây, với điều kiện không tràn miền chính xác. Worker gửi các **partial arrays nhỏ** hoặc object thống kê, main gộp **theo cùng mã khóa học**.

Hãy kiểm tra:

- Tổng `matched` của 16 khóa học bằng n.
- Mỗi hàng chỉ thuộc đúng một mã `courseCode`.
- Mã không tồn tại có kết quả 0.
- Cột `completed` vẫn được căn đúng slot.

Nếu muốn giữ kết quả độc lập thứ tự, đừng để mã khóa học phụ thuộc vào thứ tự xuất hiện ở từng worker; dùng một danh mục/mapping công khai.

### Bài C — Thay static chunk bằng task queue

Thiết kế worker pool nhận `{chunkId,start,end}` qua message. Main phát việc mới khi worker rảnh. Ghi thời gian theo chunk để xem độ lệch tải; giả lập chunk nặng bằng một phép xử lý **hợp lệ** nhiều bước trên một số nhóm bản ghi.

Để gộp đúng dưới lỗi/retry, lưu `partialByChunkId` và chỉ nhận một partial cho mỗi chunk của một job. Hãy mô tả khi nào có thể retry an toàn và khi nào cần checkpoint.

### Bài D — Giới hạn RAM và streaming

Chuyển generator sang đọc file NDJSON hoặc một nguồn dữ liệu streaming. Dùng **bounded queue** và không giữ tất cả row cùng lúc; xử lý các batch rồi gộp partial. Một dòng JSON có thể bị chia giữa hai chunk byte của stream, nên phải dùng parser có khả năng **ghép lại record**, không dùng một `read()` tương ứng một row.

Hãy ghi peak memory, throughput và hành vi khi worker xử lý chậm. Yêu cầu đạt: bộ nhớ tăng theo **kích thước queue/batch**, không tăng không giới hạn theo toàn bộ file.

### Bài E — Kết quả số thực và độ lặp lại

Đổi `secondsSpent` thành giá trị đo thực `Float64Array` và thử các giá trị rất lớn, rất nhỏ, trái dấu. So kết quả reduction theo nhiều chunk size. Thiết kế quy tắc sai số và so với một reference implementation có phép cộng ổn định hơn (chẳng hạn Kahan hoặc pairwise summation).

Hãy viết rõ **mức sai số chấp nhận** và tại sao thứ tự gộp khác có thể đổi vài bit của `double`.

### Bài F — Đo worker pool lâu dài

Giữ các worker sống trong một pool, gửi **100 job** liên tiếp với cùng kích thước dữ liệu, thực hiện warm-up rồi ghi trung vị/p95 latency, throughput và allocation. So với 100 job tuần tự có **cùng đầu vào và cùng mức tải**. Phân biệt thời gian tạo pool với thời gian phục vụ sau khi pool đã khởi động.

Nếu các job cùng đọc một vùng nhớ chung, cần xác định **snapshot immutable** trong suốt vòng đời của mọi job để tránh số đo nhanh nhưng kết quả không nhất quán.

## 24. Câu hỏi tự kiểm tra và đáp án định hướng

1. **Tại sao dùng `end` không bao gồm?** — Để ghép các khoảng liền kề mà không có hàng bị đếm hai lần.
2. **Với n=17 và C=6 có mấy chunk?** — 3 chunk, dài lần lượt 6, 6 và 5.
3. **Vì sao worker không gửi từng row về main?** — Làm vậy tăng message/serialization và đánh mất lợi ích tổng hợp cục bộ.
4. **Phép `AVG` gộp theo chunk thế nào?** — Gộp tổng và số phần tử; chia sau khi gộp tất cả partial.
5. **Tại sao không cần `Atomics.add` trong chương trình?** — Các worker chỉ đọc shared buffers và cộng vào biến cục bộ.
6. **Khi nào `SharedArrayBuffer` không an toàn theo hợp đồng?** — Khi writer sửa nguồn mà reader không có snapshot/synchronization phù hợp.
7. **Vì sao W=8 có thể chậm hơn W=4?** — Startup, oversubscription, băng thông RAM, scheduling và GC có thể giới hạn.
8. **Bằng chứng gì cho thấy số hàng không bị bỏ sót?** — Chứng minh phân hoạch chunk và xác minh `visitedRows=n`, `chunks=ceil(n/C)`; tổng visitedRows **một mình** chưa chứng minh không trùng.
9. **Tại sao tổng số thực theo khối có thể khác tuần tự?** — Phép cộng IEEE 754 không kết hợp tuyệt đối do làm tròn.
10. **Khi streaming có retry, làm sao tránh cộng trùng?** — Commit idempotent partial theo `jobId,chunkId,inputVersion`.
11. **Worker có làm DB nhanh hơn không?** — Không tự động; DB có thể là bottleneck, cần truy vấn/tổng hợp ở nơi phù hợp.
12. **Vì sao benchmark một worker thread mới mỗi lần có thể không phản ánh dịch vụ thật?** — Worker pool lâu dài khấu hao startup và có trạng thái JIT/GC khác.

## 25. Checklist nghiệm thu bài thực hành

1. **Hợp đồng input/output:** ba cột cùng chiều dài, cùng hàng logic, kiểu số và ý nghĩa cờ rõ ràng.
2. **Giới hạn số:** `n`, `chunkSize`, `workerCount` hợp lệ; tổng `number` không mất chính xác.
3. **Phân hoạch:** mỗi chunk thuộc đúng một worker, khoảng nửa kín, xử lý đủ chunk cuối.
4. **Partial:** mỗi worker chỉ sửa accumulator cục bộ, không ghi buffer nguồn.
5. **Merge:** có identity, toán tử kết hợp đúng với loại thống kê.
6. **Trường hợp rỗng:** `n=0` và không có bản ghi khớp đều trả giá trị đã công bố.
7. **Golden fixture:** `n=32` cho `matched=2`, `completedCount=0`, `totalSeconds=286`, `maxSeconds=247`.
8. **Oracle:** kết quả song song bằng tuần tự và số khớp được kiểm tra độc lập.
9. **Khối cuối:** `n` không chia hết `C` vẫn `visitedRows=n` và không truy cập ngoài miền.
10. **Giới hạn luồng:** không tạo worker thừa khi `totalChunks < requestedWorkers`.
11. **Memory ownership:** main hoàn tất dữ liệu trước khi worker đọc; không update nguồn trong khi xử lý.
12. **Quản lý lỗi:** worker lỗi/thoát sớm không bị coi là partial hợp lệ.
13. **Đo hiệu năng:** ghi rõ thời gian sinh dữ liệu, chạy tuần tự và song song có startup.
14. **Tải đại diện:** thử nhiều `n`, chunk size, worker count và phân bố nếu mở rộng.
15. **An toàn mở rộng:** nếu dùng queue/retry, mỗi chunk được gộp một lần theo phiên bản input.

## 26. Tổng kết và hướng áp dụng

Bài lab xây một quy trình song song có cấu trúc dễ kiểm tra: **dữ liệu đầu vào rõ hợp đồng → chia thành các khối không chồng lấp → tính partial độc lập → gộp bằng toán tử kết hợp → xác minh với oracle tuần tự**. Đây là nền tảng của nhiều công việc thực tế như tổng hợp log, báo cáo giao dịch, thống kê tiến độ học tập, xử lý ảnh theo ô, phân tích sự kiện và các system tính toán trên ECS.

Không có một kích thước chunk hay số worker tối ưu cho mọi máy. Với workload nhỏ, xử lý tuần tự có thể nhanh hơn nhờ tránh startup và message overhead. Với workload lớn, parallel aggregation có thể giúp tận dụng nhiều lõi, nhưng rồi gặp giới hạn băng thông, GC và contention. Khi dữ liệu không vừa RAM, cần chuyển sang **streaming có backpressure**; khi dữ liệu được ghi đồng thời, cần snapshot; khi có retry, cần idempotent merge.

**Ghi nhớ:** **Xử lý dữ liệu lớn theo khối và tổng hợp kết quả song song không bắt đầu từ việc tạo nhiều luồng, mà từ việc chứng minh dữ liệu được phân hoạch đúng và phép gộp bảo toàn ý nghĩa.** Theo DOP, hãy giữ đầu vào, hợp đồng kiểu số và đầu ra tường minh; dùng SoA/AoSoA/ECS/SIMD khi phù hợp cách truy cập; cô lập trạng thái của worker; đo cả overhead truyền thông và hệ thống; và chỉ coi tối ưu thành công khi kết quả đúng trên mọi khối, có khả năng tái hiện và thực sự cải thiện workload cần phục vụ.
