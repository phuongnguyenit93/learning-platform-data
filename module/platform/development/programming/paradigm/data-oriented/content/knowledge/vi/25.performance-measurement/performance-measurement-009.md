# Phân biệt kết quả đo vi mô với hiệu năng ứng dụng thực

Một phép tính trên mảng số có thể chạy nhanh hơn **ba lần** sau khi chuyển từ danh sách đối tượng sang **Structure of Arrays (SoA)**. Tuy nhiên, sau khi triển khai, API vẫn trả kết quả gần như cùng tốc độ, thậm chí chậm hơn. Điều này không nhất thiết có nghĩa benchmark sai: phép đo ban đầu có thể chỉ đo **kernel tính toán**, còn ứng dụng thực phải đọc dữ liệu, giải mã, chuyển bố trí bộ nhớ, kiểm tra quyền, xử lý truy vấn, tuần tự hóa, chờ hàng đợi và gửi kết quả qua mạng.

**Microbenchmark** (đo vi mô) và **hiệu năng ứng dụng đầu cuối** trả lời những câu hỏi khác nhau. Microbenchmark hữu ích khi cần hiểu chi phí của một phép toán nhỏ trong điều kiện được kiểm soát. Đo đầu cuối cho biết **người dùng hoặc tác vụ vận hành thực sự nhận được gì** khi nhiều thành phần cùng làm việc. Nếu đồng nhất hai loại kết quả, ta dễ tối ưu đúng một vòng lặp nhưng sai điểm nghẽn của sản phẩm.

Trong lộ trình **Data Oriented Programming (DOP)**, việc tách dữ liệu khỏi xử lý, biểu diễn hợp đồng rõ ràng và giảm trạng thái biến đổi giúp viết những kernel có đầu vào/đầu ra ổn định. Đồng thời, lựa chọn bố trí AoS, SoA, AoSoA, ECS, kích thước batch, tính cục bộ bộ nhớ và SIMD đều tạo ra chi phí **ngoài kernel** cần được tính. Bài thuộc chương **Đo hiệu năng** này trình bày cách liên hệ hai tầng phép đo để ra quyết định tối ưu có cơ sở, không suy diễn trực tiếp từ một con số nanosecond đẹp.

> **Thông điệp chính:** Microbenchmark có thể chỉ ra một cơ chế kỹ thuật đáng quan tâm; nó **không tự chứng minh** tốc độ, độ trễ đuôi, thông lượng hay chi phí vận hành của cả ứng dụng sẽ cải thiện tương ứng. Hãy giữ đúng hợp đồng kết quả, xác định ranh giới phép đo và kiểm tra mức đóng góp của phần được tối ưu trong pipeline thật.

## 1. Microbenchmark đo gì, và không đo gì?

Một microbenchmark thường cố **cô lập một hàm hoặc một kernel** để so cách triển khai dưới cùng dữ liệu và điều kiện. Ví dụ: tính tổng một triệu số nguyên trong `Int32Array`, tìm một khóa trong `Map`, chuyển đổi một block dữ liệu từ AoS sang SoA, hoặc chạy bước cập nhật vị trí của ECS.

```text
Microbenchmark:

    Input đã có sẵn trong bộ nhớ
                  |
                  v
            [Kernel A/B]   <-- vùng được đo
                  |
                  v
             Kết quả số

Ứng dụng thật:

  Request -> Auth -> Database/Cache -> Decode/Validate
          -> Convert layout -> Kernel -> Encode -> Network
          -> Client render

  Ngoài ra: queue wait, GC, contention, retry, logging...
```

**Ranh giới thời gian** quyết định ý nghĩa của kết quả. Nếu đồng hồ chỉ bắt đầu sau khi đã xây `Float32Array` và dừng trước khi gửi dữ liệu ra ngoài, nó không đo chi phí tạo cột, phân bổ bộ nhớ, truy vấn cơ sở dữ liệu hoặc thời gian chờ của request.

| Cấp đo | Câu hỏi trả lời | Ví dụ đơn vị | Không được suy ra trực tiếp |
|---|---|---|---|
| **Microbenchmark** | Một phép xử lý nhỏ nhanh đến đâu trong điều kiện đã cho? | ns/element, µs/call, operation/s | p95 của API, tốc độ tổng hệ thống. |
| **Component benchmark** | Một khối hoàn chỉnh nhanh đến đâu, gồm các bước liên quan? | ms/batch, MiB/s, allocation/batch | Mức trễ mạng, DB hay hành vi client. |
| **End-to-end benchmark** | Một nghiệp vụ từ lúc bắt đầu đến lúc hoàn thành tốn bao nhiêu? | ms/request, job/min, record/s | Trải nghiệm người dùng nếu chưa đo giao diện và mạng thực. |
| **Load/soak test** | Hệ thống hoạt động thế nào dưới tải đồng thời và theo thời gian? | p95/p99, throughput, error rate, RSS | Hiệu năng từng phép toán máy nếu không profile. |
| **Real-user monitoring (RUM)** | Người dùng thực tế quan sát thời gian nào? | Web vitals, thời gian thao tác, latency client | Nguyên nhân riêng của một kernel trên máy chủ. |

Các cấp đo **bổ sung cho nhau**, không thay thế nhau. Một microbenchmark có thể xác định *vì sao* một phép quét dữ liệu chậm; phép đo đầu cuối xác nhận *tăng tốc ấy có ích ở nơi cần cải thiện hay không*.

## 2. Bắt đầu bằng mục tiêu nghiệp vụ và hợp đồng công việc

Giả sử dashboard tiến độ học tập yêu cầu: khi chọn một khóa học, hệ thống trả về số bản ghi của khóa học đó, số bản ghi hoàn thành và tổng giây học. Đầu vào logic là tập bản ghi tiến độ; đầu ra logic là:

```ts
type Summary = Readonly<{
  matched: number;
  completed: number;
  totalSeconds: number;
}>;
```

**Một operation nghiệp vụ** phải bao gồm cùng điều kiện lọc và cùng số lượng bản ghi đầu vào. Nếu phiên bản tối ưu tự bỏ qua bản ghi lỗi, đổi quy tắc đếm, dùng số thực thay số nguyên làm mất chính xác hoặc trả kết quả thiếu trường, thì không được lấy tốc độ nhanh hơn làm bằng chứng tối ưu thành công.

Mục tiêu hiệu năng nên gắn với một yêu cầu cụ thể, chẳng hạn: “Độ trễ p95 của API tổng hợp trong giờ cao điểm phải đáp ứng ngân sách do nhóm đặt, với tỷ lệ lỗi dưới ngưỡng cho phép”. Một mục tiêu về **thông lượng job ban đêm** lại có thể ưu tiên số bản ghi xử lý/giây hơn độ trễ của từng bản ghi.

Hai câu hỏi cần giữ riêng:

1. **Tính đúng:** hai cách triển khai có trả cùng kết quả và giữ nguyên quyền truy cập, nhất quán phiên bản, quy tắc số học không?
2. **Hiệu năng:** nếu cùng đúng, cách nào đáp ứng tốt hơn latency, throughput, bộ nhớ, CPU, chi phí vận hành và khả năng mở rộng thực tế?

Một microbenchmark không có **oracle kiểm tra kết quả** có thể khen thưởng một implementation không làm hết công việc. Vì vậy, khi tối ưu vòng lặp, SoA hoặc SIMD, hãy kiểm thử tính đúng trên nhiều tập dữ liệu trước khi chạy đo tốc độ.

## 3. Những chi phí nằm ngoài vùng microbenchmark

Hãy phân rã một request theo các pha điển hình:

| Pha | Công việc | Vì sao kernel nhanh hơn có thể không giúp |
|---|---|---|
| **Chờ hàng đợi** | Request chờ worker/connection khả dụng | Kernel chỉ được gọi sau khi chờ; tải cao có thể quyết định latency. |
| **Xác thực và phân quyền** | Kiểm tra token, tenant, quyền đọc dữ liệu | Không liên quan tới tốc độ cộng mảng. |
| **Đọc dữ liệu** | SQL, cache, mạng nội bộ, đĩa | Có thể chiếm phần lớn thời gian request. |
| **Giải mã và xác thực** | JSON/binary decode, schema validation | Nhiều object, parse và kiểm tra tạo overhead riêng. |
| **Chuyển layout** | AoS → SoA, tạo chunk ECS hoặc phân vùng batch | Có thể phải quét và cấp phát thêm toàn bộ dữ liệu. |
| **Kernel** | Lọc, biến đổi, tổng hợp hoặc cập nhật component | Đây thường là phạm vi microbenchmark. |
| **Ghi/công bố** | Transaction, index maintenance, event publication | Có thể tạo lock, I/O, retry và độ trễ đồng bộ. |
| **Encode và gửi** | Serialize JSON/binary, nén, mạng | Tốc độ kernel không làm byte tự truyền nhanh hơn. |
| **Client** | Tải, parse, dựng UI, bố trí và vẽ | Người dùng vẫn chờ dù server trả về nhanh. |

Trong một phép đo **server end-to-end**, phạm vi có thể kết thúc khi byte phản hồi được ghi ra socket. Trong **real-user measurement**, phạm vi có thể kéo dài tới lúc người dùng thực sự thấy báo cáo. Cần đặt điểm bắt đầu/kết thúc bằng một định nghĩa cụ thể: cả hai đều có thể gọi là “end-to-end” nhưng **không phải cùng một thước đo**.

Sơ đồ ranh giới đo:

```mermaid
flowchart LR
    A[Request đến] --> B[Queue/Auth]
    B --> C[Fetch/Decode]
    C --> D[Chuyển layout]
    D --> E[Kernel xử lý]
    E --> F[Encode/Commit]
    F --> G[Response/client]
    E -. Microbenchmark .-> E
```

Không nên lấy **tổng các p95 của từng pha** làm p95 của toàn request. Phân vị không cộng tuyến tính như các giá trị thời gian của **một request cụ thể**; mỗi pha có thể đạt p95 ở những request khác nhau.

## 4. Một tình huống DOP: kernel SoA nhanh nhưng API chưa chắc nhanh

Giả sử đầu vào thực của API là `ProgressRow[]`, mỗi bản ghi gồm `courseCode`, `completed` và `secondsSpent`. Đội phát triển muốn chuyển sang SoA để quét ba cột nguyên thủy liên tục.

Hai cách triển khai:

```text
Phương án A: dữ liệu từ API đang ở dạng AoS

  ProgressRow[] -> summarizeAoS(rows) -> JSON response

Phương án B: dữ liệu từ API đang ở dạng AoS

  ProgressRow[] -> toColumns(rows) -> summarizeSoA(cols) -> JSON response
                   ^                  ^
                   |                  |
             chi phí chuyển đổi    kernel SoA

Microbenchmark chỉ đo summarizeAoS và summarizeSoA,
với hai biểu diễn đã tạo sẵn trước khi bắt đầu bấm giờ.
```

Nếu `summarizeSoA` nhanh hơn khi **cột đã tồn tại**, điều đó không đủ để kết luận **mỗi request nên chuyển AoS sang SoA rồi mới tính**. Chuyển đổi có thể tốn CPU và cấp phát; nếu mỗi request chỉ tính một phép tổng hợp, ta có thể không thu hồi được chi phí chuyển đổi. Nhưng nếu cùng cột được dùng cho **hàng chục kernel trên cùng batch** hoặc dữ liệu vốn đã nằm trong SoA, kết luận có thể đảo ngược.

Đây là lý do cần phân biệt câu hỏi: “Kernel nào nhanh hơn?” và “Pipeline nào đạt mục tiêu hơn trong **kiến trúc dữ liệu thực tế**?”

## 5. Ví dụ Node.js: đo cả kernel lẫn pipeline có chuyển đổi

Đoạn mã sau chạy bằng **Node.js 20+**, chỉ dùng thư viện chuẩn. Nó tạo dữ liệu đầu vào ổn định, triển khai phép tổng hợp AoS/SoA, so output bằng `assert` và đo bốn trường hợp:

- Kernel AoS trên `rows` đã có sẵn.
- Kernel SoA trên `columns` đã tạo sẵn.
- Pipeline AoS: tổng hợp trực tiếp rồi tuần tự hóa JSON.
- Pipeline SoA: **chuyển AoS → SoA trong mỗi lượt**, tổng hợp rồi tuần tự hóa JSON.

Đây là **mô hình pipeline hoàn toàn trong bộ nhớ**, **không phải phép đo API thực hoặc database**. Nó cô lập được khác biệt giữa tốc độ kernel và chi phí chuyển layout; các bước mạng, truy vấn, xác thực và concurrency sẽ được bàn tiếp ở phần sau.

```js
// compare.mjs — Node.js 20+, không cần npm install.
import assert from "node:assert/strict";
import { performance } from "node:perf_hooks";

const n = Number(process.argv[2] ?? 150_000);
if (!Number.isSafeInteger(n) || n < 1_000 || n > 2_000_000) {
  throw new Error("Cách dùng: node compare.mjs <count 1000..2000000>");
}

function makeRows(count) {
  const result = new Array(count);
  for (let i = 0; i < count; i++) {
    result[i] = {
      courseCode: (i * 17) % 11,
      completed: i % 4 === 0,
      secondsSpent: (i * 13) % 600
    };
  }
  return result;
}

function toColumns(rows) {
  const courseCode = new Uint16Array(rows.length);
  const completed = new Uint8Array(rows.length);
  const secondsSpent = new Uint32Array(rows.length);

  for (let i = 0; i < rows.length; i++) {
    const row = rows[i];
    courseCode[i] = row.courseCode;
    completed[i] = row.completed ? 1 : 0;
    secondsSpent[i] = row.secondsSpent;
  }
  return { courseCode, completed, secondsSpent };
}

function summarizeAoS(rows) {
  let matched = 0;
  let completed = 0;
  let totalSeconds = 0;

  for (let i = 0; i < rows.length; i++) {
    const row = rows[i];
    if (row.courseCode !== 3) continue;
    matched++;
    if (row.completed) completed++;
    totalSeconds += row.secondsSpent;
  }
  return { matched, completed, totalSeconds };
}

function summarizeSoA(cols) {
  let matched = 0;
  let completed = 0;
  let totalSeconds = 0;

  for (let i = 0; i < cols.courseCode.length; i++) {
    if (cols.courseCode[i] !== 3) continue;
    matched++;
    if (cols.completed[i] !== 0) completed++;
    totalSeconds += cols.secondsSpent[i];
  }
  return { matched, completed, totalSeconds };
}

function endpointAoS(rows) {
  return JSON.stringify({ schemaVersion: 1, summary: summarizeAoS(rows) });
}

function endpointSoA(rows) {
  const cols = toColumns(rows); // Cố ý tính trong vùng đo pipeline.
  return JSON.stringify({ schemaVersion: 1, summary: summarizeSoA(cols) });
}

function nearestRank(sorted, fraction) {
  return sorted[Math.max(0, Math.ceil(fraction * sorted.length) - 1)];
}

function report(values) {
  const s = [...values].sort((a, b) => a - b);
  return {
    samples: s.length,
    medianMs: Number(nearestRank(s, 0.5).toFixed(3)),
    p95Ms: Number(nearestRank(s, 0.95).toFixed(3)),
    minMs: Number(s[0].toFixed(3)),
    maxMs: Number(s[s.length - 1].toFixed(3))
  };
}

const rows = makeRows(n);
const columns = toColumns(rows); // Chuẩn bị ngoài vùng đo micro.

const expected = summarizeAoS(rows);
assert.deepStrictEqual(summarizeSoA(columns), expected);
assert.strictEqual(endpointSoA(rows), endpointAoS(rows));

const cases = [
  { name: "micro_AoS", run: () => summarizeAoS(rows) },
  { name: "micro_SoA", run: () => summarizeSoA(columns) },
  { name: "pipeline_AoS", run: () => endpointAoS(rows) },
  { name: "pipeline_SoA_with_conversion", run: () => endpointSoA(rows) }
];

// Warm-up đối xứng; chưa tính vào kết quả chính.
for (let i = 0; i < 12; i++) {
  for (const c of cases) c.run();
}

const samples = Object.fromEntries(cases.map(c => [c.name, []]));
let sink = 0;

for (let round = 0; round < 30; round++) {
  // Luân phiên thứ tự để hạn chế một phần tác động chạy trước/sau.
  const ordered = round % 2 === 0 ? cases : [...cases].reverse();
  for (const c of ordered) {
    const start = performance.now();
    const value = c.run();
    const elapsed = performance.now() - start;
    samples[c.name].push(elapsed);

    // Tiêu thụ kết quả để tránh benchmark rỗng; ngoài đoạn đo.
    sink += typeof value === "string"
      ? value.length : value.totalSeconds + value.completed;
  }
}

const result = Object.fromEntries(
  cases.map(c => [c.name, report(samples[c.name])])
);
console.log(JSON.stringify({ n, expected, result, sink }, null, 2));
```

Chạy với nhiều kích thước và nhiều process độc lập, lưu cả môi trường:

```text
node --version
node compare.mjs 1000
node compare.mjs 150000
node compare.mjs 1000000
```

Không gắn sẵn các số mili giây hoặc tuyên bố phiên bản SoA chắc chắn thắng. **Chỉ phép chạy thực** trên phần cứng, runtime và dữ liệu xác định mới cung cấp số liệu. Các lần chạy lặp trong **cùng một process** có tính phụ thuộc; để đánh giá nghiêm túc hơn cần nhiều process/fork, thêm số mẫu, xem profile, allocation/GC và khoảng biến thiên. Với kernel rất ngắn, overhead của timer cũng đáng kể; có thể đo nhiều iteration mỗi mẫu hoặc dùng harness chuyên dụng.

### Kiểm tra công bằng trong ví dụ

Hai kernel đều lọc `courseCode === 3`, đếm `completed` và cộng `secondsSpent`. Dữ liệu được tạo một lần, với giá trị nguyên đủ nhỏ để tổng không vượt miền số nguyên chính xác của JavaScript trong giới hạn n nêu trên. Pipeline AoS và pipeline SoA đều xuất **cùng một chuỗi JSON** theo cùng schema. Dữ liệu được coi là bất biến trong thời gian đo.

`toColumns()` chuyển dữ liệu mới ở **mỗi lượt pipeline SoA**; đó là chi phí thật của lựa chọn “chuyển đổi theo request” đang được thử. Trong microbenchmark SoA, cột đã được tạo ngoài vùng đo; đó là một câu hỏi hợp lệ khác: **đọc dữ liệu đã ở SoA nhanh thế nào?** Hai nhóm không được tráo tên hoặc so lẫn để kết luận về ứng dụng thật.

## 6. Đọc kết quả ở hai tầng mà không đánh tráo kết luận

Hãy điền số đo thực tế vào một bảng có **ranh giới công việc** rõ ràng:

| Phép đo | Vùng được tính thời gian | Kết quả cần ghi | Ý nghĩa nếu cải thiện |
|---|---|---|---|
| `micro_AoS` | Chỉ `summarizeAoS(rows)` | Trung vị, phân bố, ms/op | Chi phí kernel trên object AoS. |
| `micro_SoA` | Chỉ `summarizeSoA(columns)` | Trung vị, phân bố, ms/op | Chi phí kernel khi dữ liệu đã thành cột. |
| `pipeline_AoS` | Tổng hợp AoS + tạo JSON | ms/op | Thời gian pipeline nội bộ AoS mô phỏng. |
| `pipeline_SoA_with_conversion` | Copy/chuyển cột + tổng hợp + tạo JSON | ms/op, cấp phát | Thời gian pipeline nội bộ SoA có chi phí chuẩn bị. |
| **API thật** | Auth, fetch, decode, xử lý, encode và gửi | p50/p95/p99, throughput, lỗi | Trải nghiệm máy chủ theo mục tiêu. |

Một số kịch bản có thể xảy ra:

- **SoA kernel nhanh, pipeline SoA chậm:** chi phí chuyển đổi/cấp phát vượt mức tiết kiệm của kernel. Có thể giữ AoS, duy trì cột sẵn từ trước hoặc tăng lượng tính toán trên mỗi lần chuyển đổi.
- **SoA kernel nhanh, pipeline SoA cũng nhanh:** tối ưu có lợi trong pipeline mô phỏng; bước tiếp theo là kiểm tra toàn API, bộ nhớ đỉnh và độ ổn định dưới tải.
- **Chênh lệch kernel nhỏ:** có thể không đáng thêm lớp chuyển layout và quản lý hai biểu diễn.
- **Kernel nhanh nhưng toàn API không cải thiện:** phần xử lý có thể chiếm ít tổng thời gian, hoặc lợi ích bị I/O, hàng đợi, GC/serialization làm lu mờ.
- **Thời gian trung vị tốt nhưng p99 xấu:** cần kiểm tra GC, cấp phát, lock hoặc đợt quá tải; không nên chỉ công bố con số trung vị đẹp.

Microbenchmark không “sai” khi thấy SoA nhanh hơn trong điều kiện đã chuẩn bị sẵn; **sai lầm là suy rộng vượt phạm vi phép đo**.

## 7. Định luật Amdahl: tại sao nhanh hơn 4× ở kernel không phải 4× ở ứng dụng

Giả sử một kernel chiếm tỷ lệ `f` trong tổng thời gian ứng dụng, và tối ưu làm kernel nhanh hơn `s` lần, còn các phần khác không đổi. Mô hình **Amdahl** cho tốc độ tăng toàn bộ:

\[
S_{\text{total}} = \frac{1}{(1-f)+f/s}.
\]

Ví dụ **giả định để tính toán**, không phải kết quả benchmark: nếu kernel chỉ chiếm **5%** thời gian request và chạy nhanh hơn **4 lần**:

\[
S_{\text{total}} = \frac{1}{0{,}95 + 0{,}05/4}
= \frac{1}{0{,}9625} \approx 1{,}039.
\]

Tức ứng dụng lý tưởng chỉ tăng tốc khoảng **1,039×**, tương đương thời gian request giảm khoảng **3,75%**. Nếu kernel chiếm **50%** thời gian, mức cải thiện có thể lớn hơn nhiều: `1 / (0,5 + 0,5/4) = 1,6×`. Do đó **tỷ lệ thời gian của phần được tối ưu là thông tin thiết yếu trước khi đặt kỳ vọng**.

Mô hình Amdahl giả định phần còn lại không đổi, không có thêm overhead và tỷ lệ f được đo đúng. Trong thực tế, chuyển AoS→SoA có thể **tạo thêm chi phí chuyển đổi**, làm thay đổi GC, cache hoặc số worker, nên tốc độ thực có thể khác. Amdahl là công cụ **kiểm tra kỳ vọng**, không thay thế phép đo.

## 8. Khi nào chi phí chuẩn bị dữ liệu được khấu hao?

Giả sử phải chuyển một tập AoS thành SoA, tốn `C_convert`; sau đó mỗi lượt chạy kernel AoS tốn `T_A` còn kernel SoA tốn `T_S`. Nếu cùng cột có thể tái sử dụng cho **m phép xử lý** với tính đúng và vòng đời phù hợp:

```text
Chi phí dùng AoS:                m × T_A
Chi phí dùng SoA có chuyển đổi:  C_convert + m × T_S

SoA có lợi nếu:
    C_convert + m × T_S < m × T_A

Khi T_A > T_S:
    m > C_convert / (T_A - T_S)
```

Đây là mô hình giản lược, chưa tính chuyển kết quả ngược, bộ nhớ đỉnh, GC và thay đổi dữ liệu giữa các lượt. Nó cho thấy **cùng một kernel** có thể đáng dùng cho hệ thống phân tích quét nhiều lần trên một snapshot, nhưng không đáng dùng cho API chỉ xử lý một phép trên dữ liệu AoS mới nhận.

Nếu dữ liệu **vốn đã nằm trong SoA** (chẳng hạn các cột được lưu lâu dài trong hệ thống phân tích), `C_convert` ở đường request có thể gần như bằng 0. Nếu dữ liệu thay đổi liên tục, việc duy trì bản sao SoA có thể khiến mỗi `UPDATE` phải đồng bộ thêm nhiều cột hoặc index. Bài toán trở thành cân bằng **chi phí đọc, ghi, bộ nhớ và độ mới**, không chỉ phép chia thời gian kernel.

### Batch và ECS cũng có chi phí khấu hao

Trong ECS, việc nhóm entity theo archetype hoặc chunk có thể tốn công khi entity thêm/bớt component. Movement System sau đó quét `Position` và `Velocity` nhanh hơn nhờ locality; nhưng nếu entity liên tục chuyển archetype, chi phí structural changes có thể lớn. Tương tự, batch lớn khấu hao số lần gọi hàm hoặc I/O nhưng tăng **thời gian chờ gom batch** và **bộ nhớ đang đệm**. Phép đo phải bao phủ đầy đủ vòng đời đó khi câu hỏi đặt ra là hiệu năng ứng dụng thực.

## 9. Phân rã latency đầu cuối: tổng theo request, không cộng percentile

Với một request cụ thể, có thể viết gần đúng:

\[
T_{\text{response}} = T_{\text{queue}} + T_{\text{auth}}
+ T_{\text{fetch}} + T_{\text{decode}} + T_{\text{convert}}
+ T_{\text{kernel}} + T_{\text{encode}} + T_{\text{send}}.
\]

Một số pha có thể chồng lấp khi pipeline streaming, parallel hoặc async; công thức cộng chỉ đúng khi **các pha tách tuần tự và không đếm trùng**. Trong thực tế nên dùng **tracing theo request**, xem các span có quan hệ cha/con và thời gian chờ, thay vì cộng số tổng của những pha thực thi song song.

Ví dụ một request mất 200 ms, kernel 6 ms. Ngay cả khi thay kernel bằng phép tính tức thời, giới hạn lý tưởng của cùng request vẫn còn 194 ms nếu mọi thứ khác giữ nguyên. Nếu cần giảm p95 từ 200 xuống 120 ms, tối ưu 6 ms kernel không thể tự giải quyết yêu cầu.

**Không cộng p95 của các span** rồi tuyên bố đó là p95 của request: phân vị của tổng không bằng tổng phân vị. Có thể một request chậm ở truy vấn DB, request khác chậm ở GC. Muốn biết p95 end-to-end, phải đo **thời gian toàn request** qua đủ số mẫu ở cùng điều kiện tải.

## 10. Độ trễ trung bình, p95/p99 và tail latency

Hai thuật toán có cùng trung vị vẫn có thể khác xa về **độ trễ đuôi**. Trong một dịch vụ có GC, nhiều luồng, khóa và I/O, một tỷ lệ nhỏ request có thể chậm hơn đáng kể.

| Chỉ số | Hữu ích để hiểu | Hạn chế |
|---|---|---|
| **Mean** | Tổng thời gian chia số request; hữu ích cho một số mô hình tài nguyên | Bị kéo bởi các giá trị rất lớn và có thể che hình dạng phân bố. |
| **Median/p50** | Request điển hình ở vị trí giữa phân bố | Không thấy trải nghiệm nhóm request chậm. |
| **p95** | Mốc mà xấp xỉ 95% mẫu không vượt, theo quy ước thống kê dùng | Cần đủ mẫu và đúng mô hình tạo tải. |
| **p99** | Nhìn vào phần đuôi chậm hơn | Rất nhạy với cỡ mẫu nhỏ, ngoại lệ và cách thu thập. |
| **Max** | Mẫu tệ nhất quan sát được | Một giá trị có thể do nhiễu, không đại diện phân bố thường xuyên. |

Nếu một benchmark chỉ chạy vài chục lần, **p99 không có nhiều ý nghĩa**. Nếu ứng dụng yêu cầu SLO p99, hãy đo trên đủ request trong các khoảng tải có ý nghĩa và ghi lại tỷ lệ lỗi/timeout. Request timeout hoặc bị loại khỏi hệ thống mà **không đưa vào thống kê** có thể tạo kết quả latency đẹp giả tạo.

**p99 của kernel và p99 của API là hai số khác nhau.** Kernel chạy trong một process đơn với dữ liệu nóng thường không trải qua queue wait, network timeout, contention giữa nhiều tenant hay cơ chế retry như ứng dụng thật.

## 11. Thông lượng, concurrency và điểm bão hòa

Thông lượng (*throughput*) có thể được đo bằng request/s, batch/s, record/s hoặc byte/s. Khi so sánh các phương án, phải giữ **đơn vị công việc tương đương**. Tăng batch size từ 100 lên 10.000 có thể giảm batch/s nhưng tăng record/s; nếu chỉ nhìn một loại đơn vị, dễ kết luận ngược.

Một microbenchmark đơn luồng cho biết số operation/giây của một kernel trong điều kiện khá cô lập. Thông lượng của ứng dụng đa người dùng phụ thuộc cả **số worker, contention, pool kết nối, băng thông DB/mạng, queue và GC**.

Trong một hệ thống ổn định, **định luật Little** đưa ra quan hệ:

\[
L = \lambda W,
\]

với `L` là số công việc trung bình đang ở trong hệ thống, `λ` là thông lượng hoàn tất trung bình và `W` là thời gian trung bình một công việc ở trong hệ thống. Ví dụ **minh họa**, nếu phục vụ ổn định `500 request/s` và mỗi request ở trong hệ thống trung bình `0,1 s`, thì trung bình khoảng `50` request đang ở trong hệ thống. Đây không phải công thức để suy ra p99 hoặc để bỏ qua timeout, backpressure và quá tải; các điều kiện ổn định/phạm vi tính phải được đáp ứng.

Khi tải đến vượt khả năng phục vụ, hàng đợi có thể dài dần và latency tăng mạnh, dù thời gian tính kernel vẫn rất nhỏ. Đo hiệu năng ứng dụng cần **quét theo nhiều mức tải** để xác định vùng vận hành ổn định, điểm bão hòa và hành vi khi quá tải.

## 12. Open-loop, closed-loop và coordinated omission

Một benchmark load cần mô tả cách phát request:

- **Closed-loop:** một client gửi request tiếp theo sau khi request hiện tại hoàn thành. Khi server chậm, client tự giảm tốc độ gửi; kết quả không phản ánh nhu cầu đến theo lịch cố định.
- **Open-loop:** request được phát theo một lịch/tốc độ đến định trước, tương đối độc lập với lúc request trước kết thúc. Nó giúp kiểm tra queueing ở mức tải dự kiến, nhưng yêu cầu bộ phát tải đủ mạnh và đo cả request lỗi, bị bỏ, timeout.

Hiện tượng **coordinated omission** xuất hiện khi bộ phát/đo ngừng ghi nhận những yêu cầu lẽ ra đến trong thời gian hệ thống bị chậm, khiến phân bố latency có thể **đẹp hơn trải nghiệm thật**. Ví dụ, một client đồng bộ đợi request 1 mất 2 giây rồi mới gửi request 2: nó không có mẫu cho các request đáng lẽ đến trong 2 giây chờ đó ở hệ thống có lưu lượng độc lập.

Không phải cứ dùng open-loop là tất cả vấn đề biến mất. Cần ghi **thời điểm dự kiến, thời điểm thực phát, thời điểm vào server và thời điểm hoàn thành** theo phạm vi cần nghiên cứu; giữ riêng server processing time, queue wait và end-to-end so với lịch arrival. Cũng phải đo số request từ chối và hiệu năng của chính load generator.

## 13. JIT, warm-up và tối ưu hóa phép đo

Trên **JVM** hoặc **JavaScript/V8**, cùng một hàm có thể được thông dịch, biên dịch ở nhiều mức tối ưu và **deoptimize** khi giả định về dạng dữ liệu thay đổi. Vì vậy, phép đo ngay lần gọi đầu không nhất thiết đại diện **steady-state** sau khi ứng dụng chạy lâu.

Các rủi ro của microbenchmark:

1. **Khởi động lạnh và warm-up bị trộn:** phiên bản chạy sau có thể đã được JIT tối ưu, phiên bản đầu chưa.
2. **Kết quả không được tiêu thụ:** compiler/JIT có thể loại bỏ một số tính toán không quan sát được.
3. **Constant folding hoặc specialization:** dữ liệu lặp quá đơn giản làm phép tính khác workload thực tế.
4. **Timer overhead:** khi mỗi phép tính chỉ tốn vài nanosecond, overhead gọi đồng hồ có thể chiếm phần đáng kể.
5. **Garbage collection:** một bản cấp phát nhiều có thể kích hoạt GC ở thời điểm khác với bản ít cấp phát.
6. **CPU thermal/power:** turbo, thay đổi tần số và tải nền làm tốc độ thay đổi theo thời gian.
7. **Cache nóng không thực tế:** lặp mãi trên một bộ dữ liệu nhỏ có thể không đại diện hệ thống xử lý luồng dữ liệu mới liên tục.

Với Java, **JMH** là công cụ phổ biến để chuẩn hóa microbenchmark, warm-up, measurement, fork và tiêu thụ kết quả. Với Node.js, có thể dùng harness chuyên dụng và profiler. **Dù dùng công cụ nào, phải kiểm soát dữ liệu và ranh giới phép đo**; tên framework không tự bảo đảm benchmark có ý nghĩa ứng dụng.

### Cold start cũng có thể là chỉ số thật

Nếu một hàm chạy trong job ngắn rồi tiến trình kết thúc, thời gian startup và warm-up là một phần chi phí sản phẩm. Đừng xóa cold-start khỏi kết quả chỉ vì microbenchmark muốn ổn định. Nên báo cáo **hai câu hỏi khác nhau**: steady-state kernel và thời gian của job/ứng dụng tính cả khởi động, nếu cả hai đều có giá trị.

## 14. GC, allocation và bộ nhớ đỉnh có thể đảo ngược kết luận

Chuyển sang SoA hoặc dùng immutable snapshots có thể cải thiện locality, nhưng cũng có thể tạo các **bản sao tạm** lớn. Một kernel chỉ đo vòng lặp bên trong có thể không thấy chi phí này nếu buffer đã được phân bổ trước phép đo.

Phân biệt:

| Chỉ số bộ nhớ | Ý nghĩa | Cần chú ý |
|---|---|---|
| **Allocation/operation** | Byte mới tạo cho mỗi nghiệp vụ | Không đồng nghĩa bộ nhớ còn sống sau khi hoàn thành. |
| **Allocation rate** | Byte cấp phát/giây | Có thể tăng khi thông lượng tăng, ngay cả khi byte/operation giảm. |
| **Live set** | Dữ liệu vẫn còn được tham chiếu | Reader giữ snapshot lâu có thể làm live set lớn. |
| **Peak heap/RSS** | Bộ nhớ đỉnh trong phạm vi đo | RSS có thể gồm nhiều vùng ngoài heap; không bằng heap used. |
| **GC CPU/pause** | Chi phí và độ trễ do thu gom | Có thể tác động tail latency nhưng cần profile xác nhận. |

Một phiên bản tạo ít object hơn nhưng dùng nhiều cấu trúc linked node có thể chậm vì **truy cập bộ nhớ phân tán**. Một phiên bản tạo mảng liên tục mới mỗi request có thể nhanh ở median nhưng làm **p99 xấu đi do cấp phát/GC**. Thử nghiệm phải đo cả thời gian và chi phí tài nguyên phù hợp, không dùng allocation rate như thước đo duy nhất của hiệu năng.

Nếu dùng buffer pool để giảm cấp phát, phải quản lý **quyền sở hữu và vòng đời**: không tái sử dụng buffer còn được reader hoặc hệ thống async giữ. Tốc độ tốt hơn từ buffer pool không được đánh đổi bằng data race, stale data hoặc lỗi ghi đè.

## 15. Locality, SIMD và giới hạn băng thông bộ nhớ

SoA và AoSoA có thể mang lại dữ liệu số nằm gần nhau, làm giảm các lần truy cập trường không cần thiết và tạo điều kiện cho **SIMD**. Nhưng SIMD tăng khả năng thực hiện nhiều phép toán mỗi lệnh không tự tăng tương ứng **băng thông DRAM**. Nếu kernel bị giới hạn bởi việc tải dữ liệu, một vòng vectorized vẫn có thể chỉ nhanh hơn ít.

Một cách suy luận sơ bộ là **arithmetic intensity**: số phép toán hữu ích trên mỗi byte được đọc/ghi. Kernel có ít phép tính nhưng phải đi qua lượng dữ liệu lớn thường có đặc điểm khác kernel tính toán nặng trên dữ liệu nhỏ ở cache.

Ví dụ, đọc một mảng `float32` và ghi một mảng `float32` có **payload tối thiểu** 4 byte đọc + 4 byte ghi mỗi phần tử, chưa kể write-allocate, dữ liệu phụ trợ và cache. Với 10 triệu phần tử, payload logic tương ứng là 80 triệu byte. Đây không phải ước lượng chính xác lưu lượng DRAM; cache và kiến trúc máy thay đổi số byte thực sự di chuyển.

Nếu phép đo micro thực hiện lặp lại trên dữ liệu vừa trong L2/L3 cache, nhưng hệ thống thật quét các snapshot lớn hơn bộ nhớ đệm, tốc độ đo có thể khác đáng kể. Muốn suy luận về hiệu năng thật, cần thử **kích thước vượt các mức cache**, luồng truy cập thực tế, tỷ lệ đọc/ghi và số thread tranh cùng băng thông.

## 16. ECS, xử lý theo lô và ranh giới nhất quán

Với **Entity Component System (ECS)**, một Movement System có thể quét `Position`/`Velocity` hiệu quả trong một archetype chunk. Đo kernel này riêng có giá trị để so cách duyệt dữ liệu, nhưng ứng dụng còn cần:

- Tạo, xóa và di chuyển entity giữa archetype khi tập component thay đổi.
- Cập nhật bảng ánh xạ entity ID ↔ slot/chunk, xử lý swap-and-pop và generation.
- Đồng bộ các system đọc/ghi, bảo đảm snapshot nhất quán giữa tick.
- Quản lý bộ đệm/render snapshot, vòng đời dữ liệu và kết quả công bố.
- Thu thập sự kiện, serialization và I/O nếu mô phỏng chạy cùng dịch vụ khác.

Một benchmark chỉ cập nhật mảng vị trí tĩnh có thể cho throughput rất cao, nhưng **world simulation time mỗi tick** có thể chịu overhead khác. Vì vậy, cần ít nhất hai phép đo: **kernel time theo số entity** và **thời gian cả tick** (gồm query, scheduling, structural changes và sync). Với engine hiển thị, còn cần đo latency frame và tỷ lệ frame vượt ngân sách, thay vì chỉ CPU-ms của một system.

Trong xử lý batch, phép tổng hợp có thể nhanh hơn khi batch lớn vì giảm overhead; nhưng dữ liệu phải chờ tích lũy lâu hơn. **Latency từ lúc record đến tới lúc kết quả được công bố** mới phản ánh một số yêu cầu nghiệp vụ. Bảng điều khiển cập nhật theo thời gian gần thực có thể ưu tiên batch nhỏ dù record/s thấp hơn.

**Bất biến và tính đúng vẫn là guardrail:** nếu một tối ưu batch/SIMD bỏ sót tail lane, gán sai entity sau di chuyển hoặc đọc dữ liệu khác phiên bản, kết quả benchmark nhanh hơn không được coi là thành công.

## 17. Profiling và tracing kết nối microbenchmark với ứng dụng

Để hiểu một kernel nhanh hơn có tạo giá trị thật không, hãy **đo tỷ trọng chi phí của kernel trong ứng dụng** bằng dữ liệu quan sát:

1. Dùng **tracing** để thấy thời gian request ở auth, DB, queue, decode, transform, encode và network.
2. Dùng **CPU profiler** để xác định những hàm tiêu thụ CPU, tỷ trọng theo workload và dấu hiệu contention.
3. Dùng **allocation/GC profiler** để kiểm tra vùng cấp phát mới, pause và live set.
4. Dùng **database query plan và metrics** khi truy vấn hoặc index là phần lớn chi phí.
5. Dùng **hardware counters** (nếu có) để nghiên cứu cache miss, branch miss, băng thông hay vectorization, có đối chiếu số phép xử lý.

Không nên suy ra một nguyên nhân chỉ từ một con số. CPU utilization thấp có thể là vì chờ I/O, không phải code “đã nhanh”. Cache miss cao có thể do truy cập ngẫu nhiên qua index, không nhất thiết do AoS. GC pause tăng có thể do snapshot còn sống lâu, không chỉ do số lần gọi `new`.

Một chu trình tốt là **profile ứng dụng → xác định phần đáng tối ưu → microbenchmark để so cơ chế → benchmark component → load/end-to-end → quyết định**. Nếu phần được tối ưu chỉ chiếm 1–2% thời gian request, hãy cân nhắc hướng xử lý điểm nghẽn lớn hơn trước khi đầu tư một thiết kế phức tạp.

## 18. Thiết kế thí nghiệm có thể tái lập và ra quyết định

Trước khi chạy, hãy ghi **giả thuyết có thể bác bỏ** và tiêu chí chấp nhận. Ví dụ: “Đối với workload quét lại cùng snapshot ít nhất 20 lần, duy trì SoA sẽ cải thiện tổng thời gian batch tối thiểu X% mà không tăng bộ nhớ đỉnh quá Y% và vẫn trả kết quả giống implementation tham chiếu”. X và Y phải được chọn theo mục tiêu thực, **không điền tùy ý sau khi đã xem số**.

Một hồ sơ phép đo nên có:

| Nhóm thông tin | Cần ghi |
|---|---|
| **Phiên bản** | Commit, build, runtime Node/JDK/compiler, cờ JIT/GC, tối ưu hóa. |
| **Phần cứng** | CPU, số lõi, RAM, OS, container limit, tần số/nguồn nếu ảnh hưởng. |
| **Input** | N, schema, phân bố, tỷ lệ chọn, batch size, seed/generator và dữ liệu chuẩn hóa. |
| **Ranh giới đo** | Kernel, conversion, serialization, I/O, queuing, client render — có/không gồm những gì. |
| **Độ đúng** | Expected output, sai số được phép, dữ liệu thiếu, ID và version nhất quán. |
| **Cách chạy** | Warm-up, số mẫu, nhiều process/fork, thứ tự A/B, mức đồng thời, tải nền. |
| **Metrics** | Trung vị, p95/p99 khi đủ mẫu, throughput, lỗi, CPU, GC, allocation, peak memory. |
| **Kết luận** | So với baseline, mức biến thiên, cơ chế đã được xác minh, giới hạn suy luận. |

Nên thay đổi **một yếu tố chính mỗi thí nghiệm**. Nếu đồng thời đổi kiểu số từ `float64` sang `float32`, đổi AoS sang SoA, bật SIMD và tăng batch size, kết quả cuối tốt hơn chưa cho biết yếu tố nào tạo lợi ích hoặc sai khác số học nào mới xuất hiện. Có thể thử toàn pipeline sau đó, nhưng các thử nghiệm thành phần giúp hiểu cơ chế và rủi ro.

### A/B, ABBA và biến thiên giữa lần chạy

Luân phiên A/B hoặc ABBA giúp hạn chế một phần ảnh hưởng của thứ tự chạy và cache; nhiều process độc lập giúp quan sát khác biệt giữa các lần warm-up, GC hay trạng thái runtime. Tuy nhiên, dữ liệu đo theo thời gian có thể **không độc lập**; không nên xem hàng nghìn iteration trong cùng process là hàng nghìn mẫu độc lập để khẳng định độ tin cậy thống kê cao. Nếu chênh lệch nằm trong vùng nhiễu, cần thêm bằng chứng, không tự tuyên bố thắng.

## 19. Những sai lầm phổ biến khi diễn giải benchmark

| Kết luận hấp tấp | Vấn đề | Diễn giải và hành động đúng hơn |
|---|---|---|
| “SoA kernel nhanh 3×, API sẽ nhanh 3×.” | Bỏ chi phí chuyển layout, I/O, GC và tỷ trọng kernel. | Đo phần kernel trong API và tốc độ toàn pipeline. |
| “Ít lệnh máy hơn luôn nhanh hơn.” | Cache, branch, bandwidth và CPU scheduling cũng quyết định. | Profile và benchmark nhiều kích thước/tải. |
| “Thời gian trung bình tốt nên trải nghiệm tốt.” | p95/p99, timeout và lỗi có thể xấu. | Đo latency phân vị và tỷ lệ lỗi dưới mức tải thực. |
| “Không còn GC trong microbench tức là không còn GC ở app.” | Phép đo có thể loại trừ cấp phát/chuyển đổi. | Đo allocation, live set và GC end-to-end. |
| “Benchmark một thread chứng minh scale trên 32 thread.” | Có contention, bão hòa memory/DB, queue. | Load test theo nhiều mức concurrency. |
| “Chạy sau nhanh hơn do code tốt hơn.” | JIT/cache/CPU warm-up hoặc thứ tự chạy. | Warm-up đối xứng, đổi thứ tự, nhiều process. |
| “p95 của DB + p95 của code = p95 API.” | Percentile không cộng tuyến tính. | Đo trực tiếp thời gian request với tracing. |
| “Giảm ns/element là đủ.” | Người dùng quan tâm request/job, không chỉ kernel. | Liên hệ với mục tiêu sản phẩm và SLO. |
| “Batch 10.000 nhanh hơn batch 100 vì record/s lớn hơn.” | Có thể tăng thời gian chờ và bộ nhớ đỉnh. | Đo queue wait, time-to-publish và error rate. |
| “Kiểm thử kết quả có thể bỏ qua khi benchmark.” | Code nhanh có thể bỏ phần tử hoặc đọc sai entity. | So với oracle/golden fixtures, rồi mới đo. |
| “Đã đo một lần trên dữ liệu tổng hợp là xong.” | Workload thật có phân bố, cache và contention khác. | Kiểm tra nhiều phân bố và môi trường đại diện. |

## 20. Checklist nối kết quả vi mô với hiệu năng thật

1. **Mục tiêu đã rõ chưa?** Người dùng cần p95 thấp hơn, job hoàn tất sớm hơn hay giảm chi phí máy chủ?
2. **Đo micro trong phạm vi nào?** Dữ liệu đã có sẵn không, có tính conversion/GC/cấp phát/validation không?
3. **Hai phiên bản có làm cùng việc không?** Cùng input, kết quả, precision, quyền truy cập và semantics?
4. **Phần được tối ưu chiếm bao nhiêu tổng thời gian?** Có profile/tracing hoặc ước lượng đủ tin cậy?
5. **Overhead bổ sung là gì?** Chuyển layout, copy, index, serialization, synchronization, batch wait?
6. **Workload đại diện không?** Số bản ghi, phân bố, cold/warm cache, tỷ lệ đọc/ghi, concurrency?
7. **Đã kiểm soát runtime chưa?** Warm-up, JIT, GC, CPU, timer, kết quả được tiêu thụ và thứ tự chạy?
8. **Có đo peak memory và allocation không?** Snapshot cũ/đệm SoA có bị giữ lâu ngoài dự kiến không?
9. **Có đo tail latency và lỗi không?** p95/p99, timeout, rejected requests và coordinated omission?
10. **Có đo đúng ranh giới end-to-end không?** Server request, toàn job hay thời gian thực người dùng nhìn thấy?
11. **Có kiểm tra nhiều mức tải không?** Ứng dụng bão hòa ở mức nào, queue/backpressure xử lý ra sao?
12. **Kết quả có thể tái lập không?** Commit, môi trường, seed, số lần đo và dữ liệu thô có được lưu?
13. **Lợi ích có đủ so với chi phí bảo trì không?** Có cần giữ hai layout, thêm đồng bộ, nhiều code và test không?

## 21. Bài tập vận dụng

Một nhóm xây dashboard tiến độ với dữ liệu lưu trong cơ sở dữ liệu dưới dạng bản ghi AoS. Kỹ sư thử quét `Float32Array` theo SoA và thấy một microbenchmark **giả định** nhanh hơn 4× so với quét object, nhưng API hiện có p95 là 250 ms và phần tổng hợp chỉ chiếm khoảng 5% độ trễ theo tracing.

1. **Phân biệt hai câu hỏi:** microbenchmark đã đo điều gì và câu hỏi về p95 API chưa được giải đáp là gì? Cần thêm phạm vi đo nào?
2. **Áp dụng Amdahl:** nếu phần tổng hợp chiếm 5% và nhanh 4× mà phần khác không đổi, speedup tối đa theo mô hình là bao nhiêu? Mức giảm thời gian API xấp xỉ bao nhiêu phần trăm?
3. **Xây phép thử công bằng:** dùng `compare.mjs` đo cả micro kernel và pipeline tạo cột. Vì sao không được so `micro_SoA` với `pipeline_AoS` rồi kết luận SoA tốt hơn toàn ứng dụng?
4. **Chi phí khấu hao:** nếu chuyển đổi tốn 20 ms, kernel AoS tốn 8 ms, kernel SoA tốn 2 ms cho mỗi lượt (đều là **số giả định**), cần chạy lại trên cùng cột bao nhiêu lượt để chi phí SoA thấp hơn?
5. **Chọn chỉ số:** API cần p95 dưới một ngưỡng cụ thể; hãy đề xuất metric chính, guardrails về p99/timeout/bộ nhớ và một bộ chỉ số micro dùng giải thích cơ chế.
6. **Thiết kế workload:** hãy thử 1.000, 100.000 và 1.000.000 dòng; giải thích vì sao dữ liệu cache nóng, phân bố khóa và tỷ lệ phần tử khớp có thể thay đổi kết quả.
7. **Khả năng mở rộng:** benchmark một worker cho kết quả tốt, nhưng load test 32 client làm p99 tăng mạnh. Hãy đề xuất cách đo queue wait, CPU, GC, DB pool, băng thông và số request bị bỏ.
8. **ECS/SoA:** nếu một ECS đo rất nhanh vòng cập nhật `Position`, những chi phí nào trong cả tick (query, scheduling, structural changes, snapshot/render) vẫn phải được tính?
9. **Tính đúng số học:** giải thích vì sao AoS dùng JavaScript `number` và SoA dùng `Float32Array` có thể cho kết quả không giống từng bit; test bằng nhau tuyệt đối có thích hợp với mọi hợp đồng không?
10. **Ra quyết định:** dựa trên giả thuyết, profile và hai tầng benchmark, nêu khi nào nên giữ AoS, khi nào nên duy trì SoA lâu dài, và khi nào nên ưu tiên tối ưu DB hoặc giảm queue trước.

**Ghi nhớ:** **Microbenchmark đo một cơ chế trong phạm vi hẹp; hiệu năng ứng dụng thực phản ánh toàn bộ đường dữ liệu, mức tải và trải nghiệm đầu ra.** Trong DOP, việc xử lý trên SoA, AoSoA, ECS, batch hay SIMD có thể giúp kernel nhanh, nhưng phải trả hoặc khấu hao chi phí chuyển bố trí, cấp phát, đồng bộ và I/O. Hãy giữ hợp đồng đúng, ghi rõ ranh giới đo, dùng profiling và Amdahl để hiểu tỷ trọng điểm nghẽn, kiểm tra p95/p99 và thông lượng dưới tải thực rồi mới quyết định một tối ưu có đáng đưa vào hệ thống hay không.
