# Giới hạn của suy luận phần cứng khi chưa có số đo thực tế

Trong chương **Mô hình phần cứng** của **Data-Oriented Programming (DOP)**, chúng ta tìm hiểu CPU, cache, RAM, tính cục bộ dữ liệu, xử lý theo lô và khả năng vector hóa để đưa ra lựa chọn thiết kế. Tuy nhiên, **hiểu một đặc tính phần cứng chưa đủ để kết luận một đoạn chương trình sẽ nhanh hơn**. Một lập luận như “mảng liên tục sẽ tận dụng cache nên chắc chắn nhanh hơn object” mới là **giả thuyết hiệu năng**, không phải kết quả đo.

Phần cứng thực thi chương trình trong một môi trường phức tạp: trình biên dịch hoặc JIT có thể thay đổi mã máy, CPU dự đoán nhánh và nạp trước dữ liệu, cache được chia sẻ với tác vụ khác, hệ điều hành lập lịch, bộ gom rác chạy không đều, dữ liệu có thể nằm ở RAM hoặc cache, và ứng dụng có thể chờ database hoặc mạng nhiều hơn chờ CPU. Vì vậy, lựa chọn kiến trúc cần dựa trên **mô hình giúp đặt giả thuyết đúng** kết hợp với **phép đo đại diện cho bài toán thật**.

**Mục tiêu học tập:** biết mô hình phần cứng có thể gợi ý điều gì và không thể chứng minh điều gì; nhận diện các yếu tố làm sai lệch dự đoán; thiết kế benchmark kiểm tra giả thuyết; đọc kết quả mà không nhầm tương quan với nguyên nhân; và ra quyết định thay đổi layout, batching, ECS hoặc SIMD có căn cứ.

## 1. Phân biệt hiểu biết, giả thuyết và bằng chứng

Hãy xem ba loại phát biểu:

1. **Kiến thức nền:** Khi duyệt dữ liệu liên tục, bộ nạp trước (*hardware prefetcher*) thường có cơ hội hoạt động tốt hơn so với truy cập không dự đoán được. Đây là lý do cần xem xét locality.
2. **Giả thuyết có điều kiện:** Với workload quét một trường số của rất nhiều bản ghi, chuyển từ mảng object sang một typed array có thể giảm lượng dữ liệu không cần đọc và cải thiện tốc độ.
3. **Kết luận có đo đạc:** Trên tập dữ liệu, runtime, phần cứng, cách biên dịch và điều kiện thử cụ thể, phiên bản B có độ trễ trung vị thấp hơn phiên bản A một mức đã được đo, đồng thời đáp ứng các điều kiện đúng đắn. Đây mới là kết luận cho **phạm vi được thử**.

Không thể suy trực tiếp từ (1) sang (3). Ví dụ, nếu dữ liệu nhỏ nằm trọn trong cache, hoặc vòng lặp mất phần lớn thời gian gọi hàm/kiểm tra điều kiện, đổi layout có thể không mang lại lợi ích đáng kể. Có trường hợp trình biên dịch đã tối ưu biểu diễn cũ, khiến hai phiên bản có hiệu năng tương đương.

| Phát biểu thường gặp | Điều có thể đúng | Điều chưa được chứng minh |
|---|---|---|
| “AoS có nhiều object nên chậm” | Có thể tăng truy cập gián tiếp và metadata | Object thực tế nằm ở đâu, JIT tối ưu thế nào, workload dùng bao nhiêu trường |
| “SoA liên tục nên nhanh” | Có thể giảm byte đọc khi chỉ cần ít cột | Chi phí chuyển đổi, tra ID, cập nhật nhiều cột và đồng bộ |
| “Ít cấp phát sẽ nhanh hơn” | Có thể giảm áp lực GC | GC có thật đang chi phối độ trễ không |
| “Ít nhánh sẽ nhanh hơn” | Có thể giảm nhánh khó dự đoán | Nhánh hiện tại có bị dự đoán sai nhiều không, phép thay thế có đắt hơn không |
| “SIMD xử lý nhiều phần tử một lần” | Đúng về nguyên lý vector hóa | Compiler/runtime có sinh SIMD, dữ liệu có phù hợp, overhead có được bù không |
| “Cache miss rất đắt” | Đúng là có thể tăng độ trễ | Bao nhiêu lần miss, có overlap nhờ out-of-order execution không, chương trình có đang chờ RAM không |

Thói quen quan trọng của người thiết kế theo dữ liệu là **gắn mỗi lựa chọn tối ưu với một cơ chế và một phép đo có thể bác bỏ giả thuyết**.

## 2. Mô hình phân cấp bộ nhớ: hữu ích nhưng không phải bản đồ chính xác của thời gian chạy

Một máy tính hiện đại thường có register, các mức cache, RAM và tầng lưu trữ bền vững. Truy cập ở tầng gần bộ xử lý thường có độ trễ thấp hơn so với truy cập xa hơn, nhưng đó chỉ là **mô hình định tính**:

```mermaid
flowchart TD
    CPU["Nhân CPU: registers, pipeline"] --> L1["Cache L1"]
    L1 --> L2["Cache L2"]
    L2 --> L3["Cache L3 / last-level cache"]
    L3 --> RAM["RAM"]
    RAM --> IO["Storage / network / database"]
```

Sơ đồ là cách hình dung đơn giản, **không khẳng định** mọi CPU có đúng ba mức cache, cùng cách chia sẻ cache, hoặc mọi lần truy cập đều đi lần lượt qua từng tầng. Trên thực tế còn có cache instruction/data tách biệt, bộ nhớ ảo, TLB, các cơ chế ghi, prefetch, bộ đệm, giao thức nhất quán cache và khác biệt giữa kiến trúc.

### Vì sao biết kích thước cache vẫn chưa đủ?

- **Working set khác tổng kích thước dữ liệu.** Một tập dữ liệu 1 GiB không có nghĩa mỗi vòng lặp phải chạm đủ 1 GiB; đôi khi chỉ vài kilobyte được đọc lặp.
- **Cache line không đồng nghĩa “một object”.** Dữ liệu được chuyển theo đơn vị nhất định; object có thể chứa metadata và tham chiếu, còn layout thực phụ thuộc runtime.
- **Cache là tài nguyên được chia sẻ và thay thế.** Một tác vụ khác, hệ điều hành hoặc luồng đồng thời có thể ảnh hưởng tỷ lệ hit.
- **Prefetch thay đổi kết quả.** Truy cập tuần tự thuận lợi hơn cho nhiều bộ prefetch, nhưng mức độ hiệu quả khác nhau theo CPU và mẫu truy cập.
- **Nhiều yêu cầu bộ nhớ có thể chồng lấp.** CPU không nhất thiết dừng toàn bộ pipeline sau từng cache miss; mức song song bộ nhớ và phụ thuộc dữ liệu ảnh hưởng tổng thời gian.
- **Bộ nhớ ảo/TLB cũng quan trọng.** Truy cập các trang phân tán có thể tăng lỗi dịch địa chỉ ngay cả khi lượng byte đọc không thay đổi nhiều.

Do đó, câu “mảng A nằm trong L2 nên nhanh hơn B” chỉ là giả thuyết nếu chưa biết **kích thước thực tế, cách cấp phát, working set, tỷ lệ hit và mã được thực thi**.

## 3. Độ trễ và thông lượng là hai đại lượng khác nhau

Một phép đọc có **độ trễ** (*latency*) là thời gian từ lúc yêu cầu đến khi kết quả sẵn sàng. **Thông lượng** (*throughput*) là lượng công việc hoặc dữ liệu hoàn thành trong một khoảng thời gian. Hai đại lượng liên quan nhưng không thể thay thế nhau.

Ví dụ:

- Duyệt liên tiếp một dãy số có thể tận dụng băng thông bộ nhớ tốt dù tổng dữ liệu lớn hơn cache.
- Theo con trỏ từ node này đến node khác có thể tạo **chuỗi phụ thuộc**: phải lấy được địa chỉ tiếp theo trước khi tiếp tục, nên khó che giấu độ trễ.
- Nhiều yêu cầu độc lập có thể giúp CPU duy trì một số truy cập bộ nhớ đồng thời; “một cache miss tốn nhiều chu kỳ” không tự suy ra tổng chi phí bằng số miss nhân với độ trễ đơn lẻ.
- Một hệ thống đạt thông lượng cao khi chạy nhiều request đồng thời vẫn có thể có **p99 latency** kém vì hàng đợi, khóa hoặc tranh chấp tài nguyên.

Khi mô tả mục tiêu, hãy nêu rõ: **thời gian phản hồi của một yêu cầu**, **số phần tử/giây**, **byte/giây**, **CPU sử dụng**, **bộ nhớ đỉnh**, hay **latency p95/p99**. Nếu chỉ nói “nhanh hơn”, ta chưa biết cần đo gì.

## 4. Mô hình giới hạn: dùng để kiểm tra tính hợp lý, không để dự đoán chắc chắn

Hai mô hình kinh điển hữu ích là **Amdahl's law** và **Roofline**.

### 4.1. Amdahl: tăng tốc một phần không làm toàn hệ thống tăng tương ứng

Giả sử phần xử lý cần tối ưu chiếm tỷ lệ `p` của tổng thời gian, và có thể làm nó nhanh lên `s` lần. Trong mô hình đơn giản, hệ số tăng tốc tổng là:

\[
S_{\mathrm{total}} = \frac{1}{(1-p)+\frac{p}{s}}
\]

Ví dụ nếu một vòng lặp chiếm **20%** thời gian request và ta tối ưu vòng lặp đó nhanh lên **4 lần**, thì:

\[
S_{\mathrm{total}} = \frac{1}{0.8+0.2/4} \approx 1.176
\]

Tức tổng request chỉ nhanh hơn khoảng **17,6%** theo mô hình, không phải 4 lần. Nếu tổng thời gian chủ yếu chờ mạng hoặc database, tối ưu layout bộ nhớ của vòng lặp nhỏ sẽ có giới hạn lợi ích.

**Giới hạn mô hình:** `p` phải được đo trên workload thực. Sau khi tối ưu, phân bố chi phí có thể đổi; thêm xử lý song song, contention hoặc thay đổi I/O cũng làm kết quả khác công thức đơn giản.

### 4.2. Roofline: ràng buộc bởi tính toán hoặc băng thông

Đối với một kernel số, **arithmetic intensity** được định nghĩa gần đúng là số phép toán hữu ích trên mỗi byte dữ liệu di chuyển qua một ranh giới bộ nhớ được chọn:

\[
I = \frac{\text{Phép toán hữu ích}}{\text{Byte dữ liệu truyền}}
\]

Mô hình Roofline lý tưởng mô tả giới hạn hiệu năng:

\[
P \le \min(P_{\mathrm{peak}},\; B_{\mathrm{sustained}}\cdot I)
\]

Trong đó `P_peak` là khả năng tính toán đỉnh trong điều kiện được định nghĩa và `B_sustained` là băng thông bền vững tại mức bộ nhớ đang xét.

Ví dụ minh họa: đọc **hai cột Float64**, mỗi cột **1.000.000 phần tử**. Riêng hai cột chiếm khoảng **16 MB (decimal)** dữ liệu số thô. Nếu **giả định** băng thông hữu hiệu 40 GB/s và kernel bắt buộc đọc đủ 16 MB từ tầng bộ nhớ đó, thời gian chỉ riêng việc truyền dữ liệu có cận thấp lý tưởng khoảng:

\[
\frac{16\,000\,000\ \text{byte}}{40\,000\,000\,000\ \text{byte/s}}
= 0.0004\ \text{s} = 0.4\ \text{ms}
\]

**0,4 ms không phải dự báo thời gian chạy.** Giả thiết băng thông 40 GB/s chưa được đo, dữ liệu có thể đang ở cache hoặc phát sinh nhiều byte hơn, còn vòng lặp phải thực hiện lệnh, kiểm tra và điều khiển. Nếu compiler loại bỏ vòng lặp vì đầu ra không được sử dụng, thời gian “đo” cũng vô nghĩa.

Roofline hữu ích để hỏi “có vẻ đang bị giới hạn bởi băng thông hay phép toán?”, nhưng không thay thế profile thực tế, đặc biệt với truy cập ngẫu nhiên, branch, đồng bộ hoặc workload chứa I/O.

## 5. Những biến số phần cứng thường làm sai dự đoán

| Yếu tố | Có thể ảnh hưởng ra sao | Điều nên kiểm chứng |
|---|---|---|
| **Cache hierarchy và locality** | Đọc một trường trong object lớn có thể tải thêm byte không dùng | Working set, cache misses, tốc độ scan |
| **TLB và paging** | Truy cập nhiều trang rải rác làm tốn dịch địa chỉ; thiếu RAM có thể dẫn đến paging | Page faults, TLB misses (nếu công cụ hỗ trợ), RAM thực |
| **Branch prediction** | Nhánh khó dự đoán có thể làm pipeline bị flush | Branch misses, dữ liệu đầu vào có phân bố nào |
| **Out-of-order execution** | Chồng lấp các lệnh và memory requests độc lập | Phụ thuộc dữ liệu, mức ILP/MLP được tận dụng |
| **SIMD/vectorization** | Một lệnh xử lý nhiều lane với dữ liệu và phép toán thích hợp | Mã máy thực tế, throughput, chi phí gather/shuffle |
| **Cache coherence** | Nhiều luồng ghi cùng vùng hoặc cùng cache line có thể gây tranh chấp | Contention, false sharing, số thread |
| **NUMA** | Truy cập bộ nhớ gắn với node xa có thể khác node gần | Vị trí thread/bộ nhớ và chính sách pinning |
| **Thermal/power management** | Xung nhịp và mức tiêu thụ thay đổi theo thời gian tải | Nhiệt độ, throttling, DVFS/turbo, độ ổn định kết quả |
| **I/O và hàng đợi** | Thời gian mạng, filesystem, database có thể áp đảo CPU | Trace end-to-end, thời gian chờ/queue |

Không phải mọi yếu tố đều hiện diện trên mọi máy hoặc có thể quan sát bằng cùng một công cụ. Mục đích của bảng là **nhận diện biến nhiễu và xây giả thuyết có thể kiểm tra**, không phải để liệt kê thật nhiều thuật ngữ rồi tự coi đó là chứng cứ.

## 6. Ví dụ AoS và SoA: hai bố trí, một phép tính

Giả sử một hệ mô phỏng lưu vị trí và vận tốc của nhiều thực thể. Một phép phân tích chỉ cần **tọa độ X**; ta muốn so sánh hai cách biểu diễn:

- **AoS (Array of Structures):** mỗi phần tử là một object chứa `x`, `y`, `vx`, `vy`.
- **SoA (Structure of Arrays):** mỗi trường có một buffer riêng, ví dụ `Float64Array` cho `x`.

### 6.1. Hợp đồng và dữ liệu thử có cùng ý nghĩa

```ts
type Particle = Readonly<{
  x: number;
  y: number;
  vx: number;
  vy: number;
}>;

type ParticleColumns = Readonly<{
  x: Float64Array;
  y: Float64Array;
  vx: Float64Array;
  vy: Float64Array;
}>;

function createParticleData(n: number): Readonly<{
  aos: ReadonlyArray<Particle>;
  soa: ParticleColumns;
}> {
  if (!Number.isSafeInteger(n) || n < 0) {
    throw new Error("n phải là số nguyên không âm");
  }

  const aos: Particle[] = [];
  const soa: ParticleColumns = {
    x: new Float64Array(n),
    y: new Float64Array(n),
    vx: new Float64Array(n),
    vy: new Float64Array(n),
  };

  for (let i = 0; i < n; i++) {
    const x = (i % 1000) * 0.25;
    const y = (i % 500) * 0.5;
    const vx = (i % 11) * 0.125;
    const vy = (i % 7) * -0.125;
    aos.push({ x, y, vx, vy });
    soa.x[i] = x;
    soa.y[i] = y;
    soa.vx[i] = vx;
    soa.vy[i] = vy;
  }
  return { aos, soa };
}

function sumXAoS(items: ReadonlyArray<Particle>): number {
  let sum = 0;
  for (let i = 0; i < items.length; i++) sum += items[i].x;
  return sum;
}

function sumXSoA(columns: ParticleColumns): number {
  let sum = 0;
  for (let i = 0; i < columns.x.length; i++) sum += columns.x[i];
  return sum;
}
```

Từ góc nhìn cơ chế, SoA `x` liên tục nên **có thể** đọc ít dữ liệu ngoài mục tiêu hơn so với duyệt các object chứa thêm `y`, `vx` và `vy`. Nhưng để kết luận SoA tốt hơn, cần biết độ trễ thật trên những kích thước dữ liệu và runtime được chọn.

Ngay cả khi `sumXSoA` nhanh hơn, điều đó **không chứng minh** SoA luôn tốt hơn: phép cập nhật toàn bộ bốn trường có thể có đặc tính khác; AoS thuận tiện cho xử lý từng thực thể; thêm/xóa thực thể hoặc ánh xạ ID → vị trí sẽ tạo chi phí riêng cho SoA.

### 6.2. Kiểm tra tính đúng trước hiệu năng

```ts
const tiny = createParticleData(10);
const left = sumXAoS(tiny.aos);
const right = sumXSoA(tiny.soa);
if (!Number.isFinite(left) || !Number.isFinite(right) ||
    Math.abs(left - right) > 1e-9) {
  throw new Error("Hai phiên bản tính kết quả khác nhau");
}
```

Ví dụ dùng `Float64Array` để giữ cùng kiểu số IEEE 754 double với các thuộc tính `number` của JavaScript. Nếu chuyển sang `Float32Array`, kết quả có thể khác do làm tròn. Khi so sánh kết quả dấu phẩy động, cần một **dung sai theo ngữ cảnh** hoặc hợp đồng số học phù hợp, không luôn đòi so sánh bằng tuyệt đối.

## 7. Benchmark nhỏ trong Node.js: một phép thử, không phải chứng minh phổ quát

Đoạn TypeScript dưới đây có thể được đặt cùng phần mã mục 6 trong một chương trình Node.js đã cấu hình TypeScript. Nó cho thấy cách chuẩn bị dữ liệu ngoài phần đo, làm nóng hai hàm, sử dụng đầu ra để tránh phép thử vô nghĩa, đo lặp và thay đổi thứ tự chạy.

```ts
import { performance } from "node:perf_hooks";

const SAMPLE_COUNT = 300_000;
const ITERATIONS_PER_SAMPLE = 20;
const PAIRS = 20;
const dataset = createParticleData(SAMPLE_COUNT);

const calculateA = () => sumXAoS(dataset.aos);
const calculateB = () => sumXSoA(dataset.soa);

if (Math.abs(calculateA() - calculateB()) > 1e-6) {
  throw new Error("Không được benchmark kết quả khác nhau");
}

// Warm-up ngoài phần đo. Mức warm-up cần điều chỉnh theo runtime.
let checksum = 0;
for (let i = 0; i < 10; i++) {
  checksum += calculateA() + calculateB();
}

function measureAverageMs(operation: () => number): number {
  const start = performance.now();
  for (let i = 0; i < ITERATIONS_PER_SAMPLE; i++) {
    checksum += operation();
  }
  return (performance.now() - start) / ITERATIONS_PER_SAMPLE;
}

const timesA: number[] = [];
const timesB: number[] = [];
for (let pair = 0; pair < PAIRS; pair++) {
  // Tránh luôn cho một phiên bản hưởng lợi từ thứ tự cố định.
  if (pair % 2 === 0) {
    timesA.push(measureAverageMs(calculateA));
    timesB.push(measureAverageMs(calculateB));
  } else {
    timesB.push(measureAverageMs(calculateB));
    timesA.push(measureAverageMs(calculateA));
  }
}

function median(values: ReadonlyArray<number>): number {
  if (values.length === 0) throw new Error("Thiếu số đo");
  const sorted = [...values].sort((a, b) => a - b);
  const mid = Math.floor(sorted.length / 2);
  return sorted.length % 2 === 1
    ? sorted[mid]
    : (sorted[mid - 1] + sorted[mid]) / 2;
}

console.log({
  medianAoSMs: median(timesA),
  medianSoAMs: median(timesB),
  checksum,
});
```

**Không có số đo được khẳng định ở đây.** Bạn phải chạy phép thử trên môi trường mục tiêu, với nhiều lần thực thi độc lập, rồi mới đưa ra kết luận. Đây chỉ là bộ khung minh họa, chưa phải benchmark framework hoàn chỉnh.

Những điểm cần lưu ý:

1. **Giữ đối tượng được đo tương đương.** Cả hai hàm cùng tính tổng X của cùng dữ liệu và cùng thứ tự; không đo lẫn thời gian tạo AoS/SoA khi đang muốn đo tốc độ scan.
2. **Đo riêng chi phí tạo/chuyển đổi.** Nếu dữ liệu ban đầu là AoS mà chỉ xử lý một lần, chi phí đổi sang SoA có thể lớn hơn phần được tiết kiệm khi quét.
3. **Giảm nhiễu đồng hồ.** Nếu một lượt rất ngắn, lặp công việc nhiều lần để mỗi lần đo đủ dài; tốc độ CPU, GC và OS vẫn có thể gây dao động.
4. **Làm nóng nhưng không giả định JIT đã ổn định.** Phân phối kích thước, shape object và kiểu giá trị có thể khiến JIT deopt sau khi warm-up.
5. **Dùng đầu ra của phép tính.** `checksum` hạn chế việc benchmark đo mã không được sử dụng, nhưng không thay việc kiểm tra mã sinh ra/optimizer khi cần kết luận chặt chẽ.
6. **Không lấy một kết quả làm chân lý.** Mỗi đợt chạy có thể chịu ảnh hưởng của GC, scheduling, nhiệt độ và các tiến trình khác.
7. **Ghi cùng đơn vị.** Ví dụ trả miligiây trên một lần quét theo trung bình của các lượt lặp; đừng so sánh nó với số đo nanogiây của một thao tác khác.

Đối với Java, C/C++, Rust hoặc môi trường khác, dùng công cụ benchmark và profiler phù hợp với runtime ấy; không suy trực tiếp kết quả từ Node.js sang JVM hay native.

## 8. Benchmark dễ đo nhầm điều gì?

| Sai lệch | Biểu hiện | Cách giảm rủi ro |
|---|---|---|
| **Cold vs warm cache** | Phiên bản chạy sau nhanh vì dữ liệu còn trong cache | Thay thứ tự, đo cả cold/warm phù hợp sản phẩm |
| **Warm-up/JIT** | Lượt đầu chậm, sau ổn định; có thể deopt | Warm-up, xem phân bố kết quả, dùng profiler/JIT diagnostics khi cần |
| **Dead-code elimination** | Tính toán bị loại vì kết quả không dùng | Kiểm tra checksum/side effect kiểm soát, xem mã máy nếu quan trọng |
| **Constant folding** | Benchmark đo giá trị đã tính trước | Dùng dữ liệu đầu vào động nhưng kiểm soát được |
| **GC và allocation** | Một số lượt chậm đột ngột | Đo cấp phát và GC; không tùy tiện bỏ mọi outlier |
| **Order effect** | A luôn nhanh vì chạy trước hoặc B luôn hưởng cache nóng | Interleave/đảo thứ tự, nhiều run độc lập |
| **Input không đại diện** | Tập nhỏ, đồng nhất, toàn giá trị 0 | Dùng kích thước, phân bố và trường hợp biên của workload thật |
| **Contention** | Nhiều thread, dịch vụ hoặc VM dùng chung máy | Ghi tải nền, cân nhắc môi trường ổn định và production-like |
| **Debug vs release** | Chạy bản chưa tối ưu hoặc với instrumentation nặng | Đo cấu hình tương ứng sản phẩm |
| **Sai đại lượng** | Đo throughput nhưng sản phẩm cần p99 | Xác định SLO và đo đúng độ trễ/throughput |

**Không nên tự xóa “outlier” chỉ vì nó làm kết quả xấu.** Với yêu cầu latency p99, chính các lượt chậm có thể quan trọng nhất. Nếu cần loại điểm đo hỏng do một nguyên nhân đã biết, hãy ghi rõ quy tắc và lý do thay vì chọn kết quả có lợi cho một phương án.

### Dữ liệu đo phải có phân bố, không chỉ một số trung bình

Một bảng minh họa **chỉ để thực hành diễn giải, không phải kết quả benchmark thực tế**:

| Phiên bản | Median giả định | p95 giả định | Bộ nhớ thêm giả định |
|---|---:|---:|---:|
| AoS | 4,8 ms | 6,1 ms | Thấp nếu dữ liệu đã có ở dạng AoS |
| SoA | 3,9 ms | 7,4 ms | Cần thêm vùng cột nếu chuyển đổi |

Nếu yêu cầu ưu tiên median thì SoA có thể đáng xem xét; nếu ưu tiên p95, kết quả giả định lại cảnh báo về tail latency. **Không đủ căn cứ** kết luận chỉ từ bảng này: cần nhiều run, đo GC, thời gian chuyển đổi, khoảng dao động và workload thực. Đừng coi chênh lệch nhỏ trong một lần chạy là bằng chứng vững chắc.

## 9. Vùng dữ liệu và layout thay đổi theo kích thước bài toán

Một benchmark có thể cho kết quả khác khi thay `N`:

- **N rất nhỏ:** chi phí vòng lặp, gọi hàm, kiểm tra và JIT có thể đáng kể hơn việc đọc RAM; hai layout đều có thể nằm trong cache.
- **N trung bình:** dữ liệu có thể vượt một mức cache, sự khác nhau trong locality và prefetch trở nên dễ thấy hơn.
- **N rất lớn:** giới hạn băng thông, paging, GC, chia sẻ cache, NUMA hoặc khả năng song song có thể chi phối.

Vì vậy hãy đo **đường cong hiệu năng theo kích thước**, thay vì chỉ một N:

```text
N:          100     10.000     1.000.000     10.000.000
AoS time:   đo       đo          đo             đo
SoA time:   đo       đo          đo             đo
Memory:     đo       đo          đo             đo
GC:         đo       đo          đo             đo
```

Không điền số dự đoán thay cho kết quả đo. Một điểm giao giữa hai đường cong thường cho thấy quyết định cần dựa vào **kích thước thực tế của dữ liệu sản phẩm**.

## 10. Nhánh, SIMD và thuật toán: tối ưu cơ chế nào?

### 10.1. Nhánh không phải lúc nào cũng “xấu”

Xét lọc số:

```ts
function sumPositive(values: Float64Array): number {
  let sum = 0;
  for (let i = 0; i < values.length; i++) {
    if (values[i] > 0) sum += values[i];
  }
  return sum;
}
```

Nếu phần lớn phần tử luôn dương, nhánh có thể dễ dự đoán. Nếu dấu dương/âm biến động không có quy luật, nhánh có thể khó đoán hơn. Thay `if` bằng công thức hoặc bit trick chưa chắc nhanh hơn vì có thể thêm phép toán, tạo phụ thuộc hoặc làm thay đổi ngữ nghĩa `NaN`, `-0` và overflow. Hãy đo với **phân bố đầu vào đại diện**.

### 10.2. SIMD là một khả năng, không phải thuộc tính tự động của typed array

Vector hóa có thể tăng thông lượng cho phép toán đồng nhất trên dãy dữ liệu, nhưng phụ thuộc vào trình biên dịch/JIT, kiến trúc lệnh, alignment, phụ thuộc giữa các lượt lặp và dữ liệu. Một số phép reduction dấu phẩy động bị hạn chế thay đổi thứ tự cộng nếu cần tái lập bit-for-bit.

Nếu một phiên bản dùng `Float32Array` nhanh hơn `Float64Array`, phải kiểm tra **độ chính xác của kết quả** và **chi phí chuyển kiểu**. Không được tuyên bố tương đương khi hợp đồng tính toán không cho phép sai số.

### 10.3. Thuật toán thường quan trọng hơn lựa chọn layout

Một truy vấn trên một triệu phần tử có thể được giảm từ quét `O(n)` xuống tra bằng chỉ mục theo ID kỳ vọng gần `O(1)` hoặc tìm có thứ tự `O(log n)`. Nếu workload là point lookup, thay AoS bằng SoA mà vẫn quét toàn bộ tập dữ liệu có thể kém hiệu quả hơn việc chọn **thuật toán/chỉ mục phù hợp**.

Ngược lại, nếu workload là quét tất cả phần tử, thêm index có thể tăng chi phí ghi mà không giúp vòng lặp tổng hợp. Phải phân biệt **cải thiện độ phức tạp thuật toán** với **cải thiện hằng số do phần cứng**.

## 11. Đồng thời và false sharing: thêm luồng không đồng nghĩa tuyến tính

Khi nhiều worker/core cập nhật dữ liệu, hiệu năng còn chịu ảnh hưởng của:

- **Lock contention:** nhiều luồng chờ cùng khóa hoặc tài nguyên.
- **Cache coherence:** các core phải duy trì nhất quán khi ghi vùng dữ liệu chia sẻ.
- **False sharing:** hai luồng ghi những biến **khác nhau** nhưng nằm trên cùng cache line, khiến dòng cache phải chuyển quyền sở hữu qua lại.
- **Load imbalance:** một worker nhận phần dữ liệu nặng hơn các worker khác.
- **NUMA:** worker đọc/ghi bộ nhớ ở node xa, đặc biệt trên server nhiều socket.
- **Chi phí lập lịch và phối hợp:** chia tác vụ quá nhỏ có thể tốn hơn phần công việc hữu ích.

Ví dụ, chia mảng thành nhiều đoạn theo chỉ số có thể hợp lý cho việc quét **chỉ đọc**. Nhưng nếu mỗi thread đều cộng vào một **global counter**, contention có thể làm mất lợi ích. Một chiến lược khác là mỗi worker tính subtotal riêng, rồi kết hợp kết quả ở cuối.

Đây cũng là sự liên hệ giữa **DOP** và hiệu năng: hàm xử lý nhận dữ liệu/tập chỉ số tường minh, tạo kết quả riêng, giảm chia sẻ mutable state sẽ dễ lập lịch và kiểm thử hơn. Tuy nhiên, tối ưu song song vẫn phải đo **speedup, scalability, tổng byte bộ nhớ và overhead điều phối**, không suy từ số core.

## 12. Java/JVM, JavaScript/Node.js và native không có cùng chi phí

Khái niệm “object”, “array” hoặc “struct” không có một cách biểu diễn bộ nhớ duy nhất trên mọi môi trường:

| Môi trường | Những yếu tố cần xét | Điều không nên mặc định |
|---|---|---|
| **Java/JVM** | Heap, GC, JIT, escape analysis, vectorization, biểu diễn object và array | Mọi object đều phải cấp phát tồn tại đến GC; mọi loop số đã SIMD |
| **JavaScript/V8/Node.js** | JIT optimization/deoptimization, object shapes, GC, typed arrays, event loop | `number[]` luôn giống `Float64Array`; mọi object có kích thước cố định |
| **C/C++/Rust/native** | Compiler optimization, ABI, alignment, aliasing, padding, target architecture | Struct có mọi trường nằm sát nhau theo kích thước đúng bằng tổng field; trình biên dịch luôn vector hóa |
| **Database/analytics engine** | Truy vấn, index, vectorized execution, page cache, I/O, network | Đổi layout của object ở application sẽ luôn cải thiện toàn hệ thống |

Ví dụ Java có thể tối ưu một số cấp phát thông qua escape analysis trong điều kiện phù hợp, còn JavaScript engine có thể tối ưu trường hợp object shape ổn định; nếu đầu vào đổi hình dạng liên tục, đường thực thi lại khác. Native code có thể có padding, alignment hoặc giới hạn aliasing mà bài phân tích trên giấy không xét đủ.

**Không dùng con số benchmark từ ngôn ngữ khác làm kết luận cho sản phẩm của mình**. Có thể dùng nó để hình thành giả thuyết và chọn phương án cần thử; bằng chứng cuối cùng phải đến từ runtime, phiên bản, tùy chọn tối ưu và workload thực tế.

## 13. Truy tìm nút thắt trước khi đổi layout

Một quy trình chẩn đoán hiệu năng đi từ ngoài vào trong:

```mermaid
flowchart TD
    A["Xác định SLO và workload"] --> B["Đo end-to-end / trace"]
    B --> C{"Thời gian chủ yếu ở đâu?"}
    C -->|"Network / DB / I/O"| D["Đo truy vấn, hàng đợi, I/O"]
    C -->|"CPU / memory"| E["Profile hotspot, allocation, GC"]
    D --> F["Đề xuất thay đổi đúng nút thắt"]
    E --> G["Đặt giả thuyết cache / branch / layout / SIMD"]
    G --> H["Microbenchmark + benchmark tích hợp"]
    F --> I["So sánh trước/sau, xác minh đúng"]
    H --> I
    I --> J{"Đáp ứng SLO và trade-off?"}
    J -->|"Có"| K["Áp dụng, theo dõi"]
    J -->|"Không"| L["Giữ baseline, điều tra tiếp"]
```

Các lớp đo:

1. **End-to-end:** thời gian request hoặc batch hoàn chỉnh, thông lượng, p95/p99, CPU và bộ nhớ.
2. **Trace/telemetry:** phân rã thời gian chờ database, mạng, hàng đợi, lock và từng bước xử lý.
3. **Profiler:** xác định hàm tốn CPU, allocation, GC, contention; một số công cụ cung cấp hardware counters.
4. **Microbenchmark:** cô lập một thao tác để thử một giả thuyết cụ thể về layout/branch/SIMD.
5. **Benchmark tích hợp hoặc canary:** xác nhận lợi ích còn tồn tại khi có request đồng thời, I/O, dữ liệu thật và cập nhật liên tục.

**Microbenchmark không thay thế benchmark tích hợp.** Một vòng lặp nhanh hơn 40% nhưng chỉ chiếm 5% thời gian request sẽ không làm tổng request nhanh hơn 40%; hơn nữa, chi phí chuyển dữ liệu hoặc bộ nhớ tăng có thể làm hiệu năng thực tế giảm.

## 14. Cách ghi chép kết quả để người khác có thể lặp lại

Mỗi báo cáo benchmark nên nêu:

| Nhóm thông tin | Cần ghi |
|---|---|
| **Mục tiêu** | Giảm latency p95, tăng throughput hay giảm bộ nhớ? |
| **Workload** | Kích thước, phân bố, số lần quét, tỷ lệ đọc/ghi, số consumer |
| **Baseline và biến thể** | Chính xác điều gì thay đổi: AoS → SoA, dùng index, batch size... |
| **Môi trường** | Loại CPU, số core, RAM, OS, runtime/compiler và phiên bản, cấu hình |
| **Cách đo** | Warm-up, số run, thứ tự A/B, độ dài lượt đo, cách đo bộ nhớ/GC |
| **Kết quả** | Đơn vị, median, p95/p99 khi có ý nghĩa, throughput, biến thiên |
| **Đúng đắn** | Kết quả đầu ra tương đương; invariant và các trường hợp biên |
| **Giới hạn** | Tập dữ liệu có đại diện không, môi trường có ổn định không |
| **Đánh đổi** | Chi phí chuyển layout, cấp phát, độ phức tạp mã, quyền sở hữu dữ liệu |
| **Quyết định** | Triển khai, thử thêm hoặc giữ nguyên; điều kiện để xem xét lại |

Ví dụ một kết luận **có phạm vi**:

> Trên bản thử đã ghi cấu hình và dữ liệu, với thao tác quét một cột và kích thước N xác định, layout SoA có median thấp hơn AoS. Kết quả chưa chứng minh lợi ích với cập nhật nhiều trường, tập dữ liệu nhỏ, máy khác hoặc thời gian request end-to-end; cần đo thêm chi phí chuyển đổi và bộ nhớ trước khi đổi kiến trúc.

Không nên viết “SoA nhanh hơn AoS trong mọi trường hợp” chỉ dựa trên một microbenchmark.

## 15. Checklist quyết định thay đổi thiết kế

Trước khi thay một cấu trúc dữ liệu hoặc tối ưu theo phần cứng, hãy trả lời:

1. **Nút thắt nào đã được đo?** CPU, RAM, GC, I/O, khóa hay hàng đợi?
2. **Workload nào gặp vấn đề?** Một hàm, một endpoint, một batch, một kích thước dữ liệu hay tất cả?
3. **Cơ chế dự đoán lợi ích là gì?** Ít byte đọc, ít lookup, ít branch mispredict, dễ SIMD hoặc giảm cấp phát?
4. **Có giả thuyết có thể kiểm sai không?** Nếu thay AoS → SoA, chỉ số nào phải thay đổi và kết quả nào sẽ bác bỏ giả thuyết?
5. **Có baseline đúng đắn không?** Kết quả phải tương đương theo hợp đồng số học và nghiệp vụ.
6. **Chi phí chuyển đổi là bao nhiêu?** Tạo buffer, duy trì index, thêm/xóa và cập nhật, serialization/DTO.
7. **Đã đo nhiều kích thước và phân bố chưa?** Hot/cold, đọc/ghi, các trường hợp biên.
8. **Có ảnh hưởng đến tính đồng thời không?** Ownership, aliasing, false sharing, snapshot và lock.
9. **Có ảnh hưởng đến bộ nhớ và độ trễ đuôi không?** p95/p99, GC, compaction hoặc rehash.
10. **Có đo tích hợp không?** Lợi ích của kernel phải còn ý nghĩa với toàn hệ thống.
11. **Có giữ được khả năng đọc và bảo trì mã không?** Tối ưu nhỏ nhưng làm tăng độ phức tạp lớn có thể không đáng.
12. **Có kế hoạch theo dõi và rollback không?** Bằng chứng trong thử nghiệm có thể không giữ nguyên sau khi dữ liệu tăng.

## 16. Bài tập tự kiểm tra

### Tình huống A — “Object chắc chắn chậm”

Một thành viên đề xuất đổi toàn bộ object của ứng dụng sang `Float32Array` vì “cache line nhỏ và SIMD nhanh hơn”. Dữ liệu có 500 phần tử, mỗi lượt thao tác một object theo ID, và phần lớn thời gian request chờ database. Bạn sẽ phản hồi thế nào?

> **Gợi ý:** Xác định thời gian CPU thực chiếm bao nhiêu, tác vụ có quét đủ 500 phần tử không, độ chính xác Float32 có chấp nhận được không, và chi phí chuyển đổi/tra ID. Dùng trace end-to-end; nếu kernel không phải hotspot, đổi layout có thể không mang lại lợi ích đáng kể.

### Tình huống B — Kết quả benchmark đổi theo N

Ở `N = 100`, AoS có vẻ nhanh hơn; ở `N = 1.000.000`, SoA có vẻ nhanh hơn. Đây có phải bằng chứng phép đo sai không?

> **Gợi ý:** Không nhất thiết. Overhead, working set/cache, JIT và băng thông có thể thay đổi theo kích thước. Đo nhiều điểm, lặp độc lập, kiểm tra correctness, phân bố dữ liệu và kích thước phổ biến trong sản phẩm.

### Tình huống C — Tối ưu vòng lặp 5 lần nhưng request gần như không nhanh hơn

Một hàm xử lý số được tối ưu nhanh hơn 5 lần trong microbenchmark, nhưng latency request chỉ giảm 2%. Tại sao?

> **Gợi ý:** Dùng Amdahl: hàm có thể chiếm tỷ lệ rất nhỏ trong end-to-end; request còn chờ DB/network, serialization, queue hoặc GC. Cũng có thể benchmark không đại diện hoặc phát sinh chi phí chuyển layout mới. Cần đo lại phân rã thời gian.

### Tình huống D — Hai luồng xử lý hai cột khác nhau

Hai worker ghi hai bộ đếm khác nhau nhưng throughput giảm khi chạy song song. Có thể liên quan đến yếu tố phần cứng nào?

> **Gợi ý:** Xem khả năng false sharing nếu hai bộ đếm nằm trong cùng cache line, contention, memory bandwidth, scheduling và NUMA. Đừng kết luận false sharing nếu chưa có dữ liệu; thử layout có padding/alignment phù hợp và đo lại.

### Tình huống E — Median tốt nhưng p99 xấu

Phiên bản B có median thấp hơn A nhưng thường xuất hiện một số lượt rất chậm. Sản phẩm yêu cầu p99 dưới ngưỡng nghiêm ngặt. Nên chọn B?

> **Gợi ý:** Chưa đủ. Thu thập phân bố nhiều run, xem GC, rehash, compaction, contention và workload. Chọn theo SLO thực tế, không chỉ median. Nếu có thể, sửa nguyên nhân tail latency rồi đo lại.

## Kết luận

**Giới hạn của suy luận phần cứng khi chưa có số đo thực tế** nằm ở khoảng cách giữa một mô hình đúng về nguyên lý và một chương trình đang chạy dưới nhiều yếu tố tương tác. Cache, locality, TLB, branch prediction, SIMD, đồng thời và băng thông là **cơ chế giúp hình thành giả thuyết**, không phải giấy bảo đảm tăng tốc. DOP giúp tổ chức dữ liệu và xử lý thành các hợp đồng rõ ràng, giảm mutation không kiểm soát; DOD giúp cân nhắc AoS, SoA, ECS, batching và bố trí bộ nhớ. Nhưng quyết định chỉ nên được chốt khi có **workload đại diện, baseline đúng đắn, phép đo có thể tái lập và đánh giá chi phí toàn hệ thống**. Hãy dùng mô hình để biết **cần đo điều gì**, rồi để kết quả đo quyết định **có nên tối ưu theo hướng đó hay không**.
