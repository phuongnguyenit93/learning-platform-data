# Đối chiếu kết quả và đo hiệu năng trước khi giữ một tối ưu vòng lặp

> **Chương:** Vòng lặp và SIMD  
> **Module:** DATA_ORIENTED_PROGRAMMING — khám phá tư duy lập trình lấy dữ liệu làm trung tâm: biểu diễn rõ hợp đồng, giảm trạng thái biến đổi và tách xử lý khỏi mô hình dữ liệu. Bài học sử dụng phép đo và đối chiếu kết quả để đánh giá vòng lặp, bố trí dữ liệu và SIMD theo workload thực tế.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích vì sao một vòng lặp ngắn hơn hoặc dùng ít phép toán hơn chưa chắc chạy nhanh hơn.
2. Xác định hợp đồng đầu vào, đầu ra, sai số cho phép và trường hợp biên trước khi tối ưu.
3. Dùng một triển khai tham chiếu (*reference implementation*) làm chuẩn để đối chiếu biến thể đã tối ưu.
4. Phân biệt tương đương chính xác với tương đương số học có sai số; nhận diện ảnh hưởng của thứ tự phép cộng, kiểu số và SIMD.
5. Chọn workload đại diện, đo baseline và profiling để xác định đúng đoạn mã đang tốn thời gian.
6. Thiết kế benchmark có warm-up, nhiều lần đo, checksum, thống kê phân vị và kiểm soát nhiễu.
7. So sánh các biến đổi vòng lặp như fusion, fission, unrolling, đổi thứ tự truy cập và xử lý theo lô.
8. Đánh giá typed arrays và SIMD mà không suy đoán hiệu năng từ cú pháp hoặc số phép toán.
9. Phát hiện benchmark sai do dữ liệu quá nhỏ, kết quả không được quan sát, JIT, GC, cache hoặc phép đo không cùng ngữ nghĩa.
10. Đưa ra quyết định giữ, sửa hoặc bỏ tối ưu dựa trên tính đúng đắn, lợi ích đầu cuối, độ ổn định và chi phí bảo trì.

## 2. Tối ưu vòng lặp bắt đầu từ một câu hỏi đo được

Giả sử một mô phỏng có một triệu phần tử và mỗi frame cần cập nhật vị trí từ vận tốc:

\[
x_i' = x_i + v_{x,i}\Delta t
\]

\[
y_i' = y_i + v_{y,i}\Delta t
\]

Một phiên bản đơn giản:

```ts
type Particle = {
  x: number;
  y: number;
  vx: number;
  vy: number;
};

function integrateAoS(
  particles: Particle[],
  dt: number
): void {
  for (let i = 0; i < particles.length; i++) {
    const p = particles[i];
    p.x += p.vx * dt;
    p.y += p.vy * dt;
  }
}
```

Một phiên bản SoA dùng các cột số:

```ts
type ParticleColumns = {
  x: Float32Array;
  y: Float32Array;
  vx: Float32Array;
  vy: Float32Array;
};

function integrateSoA(
  data: ParticleColumns,
  count: number,
  dt: number
): void {
  for (let i = 0; i < count; i++) {
    data.x[i] += data.vx[i] * dt;
    data.y[i] += data.vy[i] * dt;
  }
}
```

Phiên bản thứ hai có vẻ thuận lợi cho truy cập theo cột, nhưng chưa thể kết luận nó nhanh hơn. Hai phiên bản còn có thể khác về độ chính xác vì object giữ JavaScript `number` (binary64), còn cột `Float32Array` làm tròn sau mỗi lần ghi.

Muốn trả lời câu hỏi “có nhanh hơn không?”, phải xác định:

- Hai phiên bản có thực hiện cùng phép tính và cùng semantics không?
- Có cùng dữ liệu đầu vào và cùng số phần tử không?
- Kết quả có được kiểm tra và quan sát không?
- Đã đo riêng chi phí chuyển đổi dữ liệu chưa?
- Runtime, CPU, kích thước dữ liệu và trạng thái warm-up có giống nhau không?
- Lợi ích có ổn định qua nhiều lần chạy và có đủ lớn để bù chi phí phức tạp không?

**Một tối ưu chỉ có giá trị khi vừa giữ đúng hợp đồng vừa cải thiện workload cần tối ưu.**

## 3. Viết hợp đồng trước khi viết benchmark

Trước khi thay đổi vòng lặp, mô tả rõ phép tính và điều kiện hợp lệ. Đây là cơ sở để phân biệt tối ưu hợp lệ với một chương trình đơn giản chỉ vì đã âm thầm bỏ qua trường hợp khó.

### 3.1. Hợp đồng đầu vào và đầu ra

Ví dụ hàm tính tổng bình phương:

\[
S = \sum_{i=0}^{N-1} x_i^2
\]

Một hợp đồng có thể quy định:

| Thuộc tính | Quy tắc |
| --- | --- |
| Đầu vào | Mảng số hữu hạn |
| Số phần tử | `N` có thể bằng 0 |
| Kết quả | Tổng bình phương |
| Kiểu số | JavaScript `number` |
| Giá trị âm | Hợp lệ vì bình phương không âm |
| NaN / Infinity | Từ chối trước khi tính, hoặc quy định rõ propagation |
| Sai số | So sánh theo absolute và relative tolerance nếu thay đổi thứ tự cộng |
| Tính bất biến | Hàm không sửa mảng đầu vào |

Nếu một biến thể chỉ tính trên `N - 1` phần tử, bỏ qua `NaN` hoặc bỏ qua phần tử cuối để dễ chia lane SIMD, nó không còn cùng hợp đồng.

### 3.2. Hợp đồng cho vòng lặp trên typed arrays

Với SoA, cần nói rõ:

- Các cột có cùng số phần tử hoạt động.
- `count` là số phần tử cần xử lý, không nhất thiết bằng capacity.
- `count` là số nguyên an toàn và nằm trong giới hạn mọi cột.
- Có cho phép hai cột dùng chung `ArrayBuffer` hoặc chồng vùng nhớ hay không.
- Hàm có sửa dữ liệu tại chỗ hay trả buffer mới.
- Có chấp nhận `NaN`, vô cực và overflow không.
- Nếu một phần tử lỗi, toàn batch có phải giữ nguyên hay cho phép cập nhật một phần.

Ví dụ kiểm tra phạm vi:

```ts
function validateColumns(
  data: ParticleColumns,
  count: number
): void {
  if (
    !Number.isSafeInteger(count) ||
    count < 0 ||
    count > data.x.length ||
    count > data.y.length ||
    count > data.vx.length ||
    count > data.vy.length
  ) {
    throw new RangeError("Số phần tử hoặc capacity không hợp lệ");
  }

  if (
    data.x.length !== data.y.length ||
    data.x.length !== data.vx.length ||
    data.x.length !== data.vy.length
  ) {
    throw new Error("Các cột phải có cùng capacity");
  }
}
```

Kiểm tra này chỉ xác minh hình dạng và phạm vi. Nếu dữ liệu đến từ file hoặc network, decoder vẫn phải kiểm tra nội dung và các bất biến khác.

### 3.3. Phân biệt precondition với công việc được đo

Validation là một phần của đường chạy thực tế nếu mỗi request đều phải xác thực. Nhưng khi benchmark riêng vòng lặp tính toán, có thể chuẩn bị dữ liệu hợp lệ trước để không trộn chi phí validation vào phép đo.

Nên báo cáo riêng:

1. Thời gian parse và validate.
2. Thời gian pack hoặc chuyển đổi layout.
3. Thời gian vòng lặp.
4. Thời gian kiểm tra kết quả.
5. Thời gian serialize hoặc commit kết quả.
6. Tổng thời gian đầu cuối.

Không được bỏ validation khỏi production chỉ để benchmark đẹp hơn. Benchmark tách lớp nhằm hiểu chi phí; benchmark end-to-end mới cho biết người dùng thực sự nhận được gì.

## 4. Reference implementation: chuẩn đối chiếu

Một triển khai tham chiếu thường ưu tiên rõ ràng, dễ đọc và bám sát định nghĩa. Nó không cần là phiên bản nhanh nhất.

Ví dụ:

```ts
function sumSquaresReference(
  values: readonly number[]
): number {
  let sum = 0;

  for (let i = 0; i < values.length; i++) {
    const value = values[i];

    if (!Number.isFinite(value)) {
      throw new RangeError("Đầu vào phải hữu hạn");
    }

    sum += value * value;
  }

  return sum;
}
```

Reference implementation là **oracle** cho các biến thể, nhưng bản thân nó cũng cần được kiểm tra bằng ví dụ độc lập hoặc tính chất toán học. Nếu cả reference và optimized cùng có một lỗi hiểu sai hợp đồng, đối chiếu hai hàm vẫn không phát hiện lỗi đó.

### 4.1. Ví dụ kiểm tra độc lập

Với đầu vào `[3, 4]`, tổng bình phương phải là:

\[
3^2 + 4^2 = 25
\]

Với mảng rỗng, tổng theo định nghĩa là 0. Với một phần tử `-2`, kết quả là 4. Những ví dụ nhỏ này giúp xác nhận ý nghĩa trước khi chạy dữ liệu lớn.

### 4.2. Reference không nhất thiết là “đúng tuyệt đối” với số thực

Số thực nhị phân có sai số biểu diễn. Một reference dùng thứ tự cộng tuần tự cũng có thể cho kết quả hơi khác một thuật toán cộng theo cây hoặc vector lane.

Vì vậy, hợp đồng phải nói rõ:

- Có yêu cầu bit-for-bit giống nhau không?
- Hay chỉ cần nằm trong sai số tuyệt đối/tương đối?
- Có yêu cầu kết quả ổn định giữa các lần chạy, CPU hoặc runtime không?
- Có yêu cầu tái lập deterministic cho replay, lockstep hoặc đồng bộ mạng không?

Nếu hệ thống cần deterministic tuyệt đối, phép biến đổi thứ tự cộng có thể không được phép dù sai số nhỏ.

## 5. Đối chiếu kết quả trước khi đo tốc độ

Không nên chỉ chạy benchmark và tin vào thời gian. Mỗi biến thể phải vượt qua kiểm tra đúng đắn trước.

### 5.1. So sánh số nguyên hoặc kết quả chính xác

Nếu hợp đồng dùng phép toán số nguyên trong miền không tràn, có thể so sánh chính xác:

```ts
function assertEqualNumber(
  expected: number,
  actual: number
): void {
  if (!Object.is(expected, actual)) {
    throw new Error(
      "Kết quả khác nhau: expected=" + expected +
      ", actual=" + actual
    );
  }
}
```

`Object.is` phân biệt một số trường hợp mà `===` không phân biệt giống nhau, ví dụ `NaN` và dấu của zero. Chọn phép so sánh phù hợp hợp đồng; không dùng `Object.is` như quy tắc phổ quát cho mọi phép tính.

### 5.2. Absolute tolerance và relative tolerance

Với số thực, có thể dùng:

\[
|a-b| \le \varepsilon_{\mathrm{abs}}
+ \varepsilon_{\mathrm{rel}}\max(|a|, |b|)
\]

- `ε_abs` hữu ích khi kết quả gần 0.
- `ε_rel` hữu ích khi độ lớn kết quả thay đổi nhiều bậc.
- Hai ngưỡng phải dựa trên miền dữ liệu và yêu cầu nghiệp vụ, không chọn tùy tiện để test luôn pass.

```ts
function assertClose(
  expected: number,
  actual: number,
  absoluteTolerance: number,
  relativeTolerance: number
): void {
  if (
    !Number.isFinite(expected) ||
    !Number.isFinite(actual)
  ) {
    if (Object.is(expected, actual)) return;
    throw new Error("Kết quả không hữu hạn hoặc không tương đương");
  }

  const difference = Math.abs(expected - actual);
  const limit =
    absoluteTolerance +
    relativeTolerance *
      Math.max(Math.abs(expected), Math.abs(actual));

  if (difference > limit) {
    throw new Error(
      "Sai số " + difference + " vượt ngưỡng " + limit
    );
  }
}
```

Không dùng tolerance để che lỗi logic. Nếu sai lệch lớn hơn dự đoán hoặc tăng theo kích thước dữ liệu, hãy tìm nguyên nhân như bỏ sót phần tử, tràn kiểu, sai đơn vị hoặc thứ tự cập nhật.

### 5.3. Đối chiếu toàn bộ đầu ra

Với hàm cập nhật mảng, kiểm tra từng phần tử và cả trạng thái không được phép thay đổi:

```ts
function assertArraysClose(
  expected: Float32Array,
  actual: Float32Array,
  tolerance: number
): void {
  if (expected.length !== actual.length) {
    throw new Error("Độ dài kết quả khác nhau");
  }

  for (let i = 0; i < expected.length; i++) {
    const a = expected[i];
    const b = actual[i];

    if (
      a === undefined ||
      b === undefined ||
      !Number.isFinite(a) ||
      !Number.isFinite(b) ||
      Math.abs(a - b) > tolerance
    ) {
      throw new Error("Kết quả sai tại index " + i);
    }
  }
}
```

Nếu hợp đồng cho phép `NaN` hoặc vô cực, hàm kiểm tra cần xử lý riêng các giá trị đó. Ví dụ trên cố ý yêu cầu kết quả hữu hạn.

### 5.4. Kiểm tra input không bị sửa

Nếu hàm được quảng cáo là pure hoặc chỉ đọc đầu vào, tạo bản copy trước khi gọi:

```ts
const before = values.slice();

const result = optimizedFunction(values);

if (!values.every((value, index) => value === before[index])) {
  throw new Error("Hàm đã sửa đầu vào ngoài hợp đồng");
}
```

Với typed arrays, `slice()` tạo bản sao. `subarray()` chỉ tạo view lên cùng vùng nhớ, không dùng làm snapshot để kiểm tra mutation.

## 6. Trường hợp biên phải kiểm tra

Một vòng lặp tối ưu có thể hoạt động với dữ liệu lớn thông thường nhưng sai ở đầu hoặc cuối vùng nhớ.

| Trường hợp | Điều cần xác minh |
| --- | --- |
| `N = 0` | Không đọc index 0, trả đúng giá trị đơn vị |
| `N = 1` | Xử lý một phần tử |
| `N` nhỏ hơn số lane SIMD | Không đọc ngoài miền |
| `N` chia hết số lane | Vòng chính xử lý đủ, không lặp thừa |
| `N` không chia hết số lane | Tail loop xử lý phần còn lại |
| `N` đúng capacity | Không vượt vùng nhớ |
| `count < capacity` | Không sửa vùng đệm chưa hoạt động |
| Giá trị âm | Theo đúng hợp đồng |
| `NaN` / Infinity | Từ chối hoặc propagation đúng quy tắc |
| Số rất lớn/nhỏ | Không overflow/underflow ngoài chính sách |
| Buffer rỗng hoặc khác độ dài | Validation từ chối |
| Hai view chồng lấn | Có quy tắc aliasing rõ |
| Input lặp hoặc dữ liệu lệch | Kết quả không phụ thuộc thứ tự ngoài hợp đồng |
| Dữ liệu thay đổi giữa benchmark | Mỗi biến thể nhận cùng snapshot |

### 6.1. Tail loop trong xử lý theo lane

Nếu một SIMD operation xử lý 4 phần tử mỗi lượt và có 10 phần tử, vòng chính xử lý 8 phần tử, còn 2 phần tử cuối phải được xử lý riêng hoặc bằng mask hợp lệ.

```text
N = 10, vector width = 4

Vòng SIMD:
  [0 1 2 3]
  [4 5 6 7]

Tail:
  [8 9]
```

Không được đọc thêm hai phần tử giả ở cuối nếu buffer không có padding hợp lệ. Nếu dùng padding, phải xác định giá trị đệm và bảo đảm nó không ảnh hưởng kết quả.

## 7. Thứ tự phép toán số thực có thể làm đổi kết quả

Số thực dấu phẩy động không tuân theo mọi tính chất đại số như số thực toán học.

Ví dụ, do làm tròn:

\[
(a+b)+c \ne a+(b+c)
\]

```ts
const a = 1e16;
const b = -1e16;
const c = 1;

console.log((a + b) + c); // 1
console.log(a + (b + c)); // 0 trong binary64
```

Vì vậy, các biến đổi như unrolling, reduction theo nhiều accumulator hoặc SIMD có thể đổi thứ tự cộng.

### 7.1. Nhiều accumulator

Vòng lặp tuần tự:

```ts
function sumSequential(values: Float64Array): number {
  let sum = 0;
  for (let i = 0; i < values.length; i++) {
    sum += values[i];
  }
  return sum;
}
```

Biến thể dùng bốn accumulator:

```ts
function sumFourAccumulators(values: Float64Array): number {
  let s0 = 0;
  let s1 = 0;
  let s2 = 0;
  let s3 = 0;

  let i = 0;
  const limit = values.length - (values.length % 4);

  for (; i < limit; i += 4) {
    s0 += values[i];
    s1 += values[i + 1];
    s2 += values[i + 2];
    s3 += values[i + 3];
  }

  let sum = (s0 + s1) + (s2 + s3);

  for (; i < values.length; i++) {
    sum += values[i];
  }

  return sum;
}
```

Vòng lặp trên có thể giảm phụ thuộc chuỗi cộng tuần tự và tạo cơ hội cho compiler tối ưu. Nhưng kết quả có thể khác `sumSequential` do nhóm phép cộng thay đổi. Phải đối chiếu với tolerance đã được quy định và đo trên runtime thực.

### 7.2. Khi không được phép thay đổi thứ tự

Một số workload yêu cầu deterministic:

- Replay mô phỏng hoặc lockstep multiplayer.
- Tính toán tài chính cần quy tắc làm tròn cụ thể.
- Hash hoặc checksum phụ thuộc bit pattern.
- Kết quả được so sánh chính xác giữa máy khách và máy chủ.
- Thuật toán có phép cộng/trừ bù sai số với thứ tự xác định.

Khi đó, chọn thuật toán và tối ưu giữ đúng thứ tự theo hợp đồng. Không đổi thứ tự phép toán chỉ vì benchmark nhanh hơn.

### 7.3. Kahan summation không thay thế mọi hợp đồng

Kahan summation có thể giảm một số sai số cộng dồn:

```ts
function sumKahan(values: readonly number[]): number {
  let sum = 0;
  let compensation = 0;

  for (const value of values) {
    const adjusted = value - compensation;
    const next = sum + adjusted;
    compensation = (next - sum) - adjusted;
    sum = next;
  }

  return sum;
}
```

Đây là một thuật toán khác về kết quả và chi phí. Nếu đổi từ tổng tuần tự sang Kahan, cần xác định mục tiêu là độ chính xác, tốc độ hay khả năng tái lập. Đo nó như một biến thể riêng, không gọi đó là phép tối ưu tương đương tuyệt đối.

## 8. Profiling trước khi sửa vòng lặp

Benchmark vi mô trả lời một câu hỏi hẹp. Profiling giúp xác định phần nào của ứng dụng thực sự tốn thời gian.

### 8.1. CPU profile

CPU profiler có thể cho biết:

- Hàm nào chiếm nhiều CPU time.
- Call path nào gọi hàm nóng.
- Vòng lặp nào thực sự được chạy nhiều.
- Có thời gian dành cho parse, encode, decode, allocation hoặc garbage collection không.
- Hot path thay đổi sau warm-up hay không.

Self time là thời gian trong chính hàm; total/inclusive time gồm cả các hàm được gọi bên dưới. Một hàm nhỏ có thể có total time lớn vì được gọi rất nhiều.

### 8.2. Memory profile

Một vòng lặp có thể nhanh ở lần chạy đầu nhưng gây nhiều allocation, làm GC xuất hiện sau đó. Cần quan sát:

- Số object/buffer được tạo mỗi lượt.
- Peak memory.
- Tần suất và thời gian GC.
- Buffer tạm có bị giữ lại lâu không.
- Snapshot hoặc clone có chiếm phần lớn thời gian không.

### 8.3. Không tối ưu dựa trên cảm giác

Các nhận định như “for luôn nhanh hơn map”, “while nhanh hơn for”, “unroll luôn nhanh hơn” không phải quy tắc phổ quát. Engine có thể tối ưu các dạng vòng lặp khác nhau; với một workload khác, kết quả có thể đảo chiều.

Hãy lấy profile trước, xác định hotspot, rồi tạo một giả thuyết cụ thể có thể đo.

## 9. Thiết kế benchmark có ý nghĩa

Một benchmark hữu ích cần trả lời một câu hỏi cụ thể, chẳng hạn:

> Với 1 triệu phần tử Float32, trên Node.js phiên bản đang triển khai, phép cập nhật X/Y bằng SoA có giảm p50 và p95 compute time so với baseline hay không, khi kết quả nằm trong tolerance đã công bố?

Câu hỏi càng rõ, benchmark càng ít có nguy cơ so sánh những thứ khác nhau.

### 9.1. Chuẩn bị dữ liệu ngoài vùng đo

Nếu muốn đo vòng lặp tính toán, tạo input trước:

```ts
function createInput(count: number): Float64Array {
  const values = new Float64Array(count);

  for (let i = 0; i < count; i++) {
    values[i] = (i % 1000) * 0.25 - 80;
  }

  return values;
}
```

Không tạo một triệu object trong mỗi lần chạy nếu mục tiêu là đo phép cộng. Ngược lại, nếu production luôn phải parse JSON và tạo object, hãy có benchmark end-to-end riêng bao gồm các bước đó.

### 9.2. Warm-up

JavaScript engine có thể biên dịch và tối ưu code sau khi một hàm được gọi nhiều lần. Một lần chạy đầu tiên không đại diện trạng thái steady-state.

Warm-up cần:

- Chạy cùng hàm với dữ liệu và kiểu tương tự workload thật.
- Đủ lượt để thời gian ổn định tương đối.
- Không dùng một input khác kiểu khiến JIT có đường chạy khác.
- Không tính thời gian warm-up vào số đo steady-state.
- Ghi nhận nếu ứng dụng thực tế chỉ gọi hàm một vài lần; khi đó cold-start cũng là một phần quan trọng.

Không có một số vòng warm-up cố định phù hợp mọi engine.

### 9.3. Đo nhiều lần

Một mẫu đo đơn giản dùng `performance.now()`:

```ts
type Sample = {
  elapsedMs: number;
  checksum: number;
};

function measureOnce(
  run: () => number,
  rounds: number
): Sample {
  let checksum = 0;
  const start = performance.now();

  for (let i = 0; i < rounds; i++) {
    checksum += run();
  }

  return {
    elapsedMs: performance.now() - start,
    checksum
  };
}
```

`checksum` khiến kết quả có thể được quan sát trong chương trình. Nó không phải biện pháp chống mọi dạng tối ưu hóa của mọi engine, nhưng giúp tránh viết benchmark mà kết quả hoàn toàn bị bỏ đi.

Nên chạy nhiều sample độc lập, không chỉ tăng `rounds` đến khi có một con số đẹp.

### 9.4. Median và percentile

Thời gian đo có thể bị nhiễu do scheduler, GC, hệ điều hành hoặc hoạt động nền. Median ít bị ảnh hưởng bởi một sample cực lớn hơn mean. p95 cho biết phần đuôi chậm hơn của các lần đo.

```ts
function percentile(
  sorted: readonly number[],
  p: number
): number {
  if (
    sorted.length === 0 ||
    !Number.isFinite(p) ||
    p < 0 ||
    p > 1
  ) {
    throw new RangeError("Dữ liệu hoặc percentile không hợp lệ");
  }

  const index = Math.ceil(p * sorted.length) - 1;
  return sorted[Math.max(0, index)];
}

function summarize(samples: readonly number[]) {
  if (samples.length === 0) {
    throw new RangeError("Không có sample");
  }

  const sorted = [...samples].sort((a, b) => a - b);
  const middle = Math.floor(sorted.length / 2);
  const median = sorted.length % 2 === 0
    ? (sorted[middle - 1] + sorted[middle]) / 2
    : sorted[middle];

  return {
    min: sorted[0],
    median,
    p95: percentile(sorted, 0.95),
    max: sorted[sorted.length - 1]
  };
}
```

Với sample count nhỏ, p95 có độ phân giải hạn chế. Cần ghi số sample và không diễn giải một phân vị như bảo đảm latency production.

### 9.5. Harness benchmark đầy đủ hơn

```ts
type BenchmarkCase = {
  name: string;
  run: () => number;
};

function benchmark(
  testCase: BenchmarkCase,
  warmupRounds = 20,
  sampleCount = 30,
  roundsPerSample = 5
) {
  if (
    !Number.isSafeInteger(warmupRounds) ||
    warmupRounds < 0 ||
    !Number.isSafeInteger(sampleCount) ||
    sampleCount < 1 ||
    !Number.isSafeInteger(roundsPerSample) ||
    roundsPerSample < 1
  ) {
    throw new RangeError("Cấu hình benchmark không hợp lệ");
  }

  let checksum = 0;

  for (let i = 0; i < warmupRounds; i++) {
    checksum += testCase.run();
  }

  const samples: number[] = [];

  for (let sample = 0; sample < sampleCount; sample++) {
    const start = performance.now();

    for (let round = 0; round < roundsPerSample; round++) {
      checksum += testCase.run();
    }

    samples.push(
      (performance.now() - start) / roundsPerSample
    );
  }

  return {
    name: testCase.name,
    ...summarize(samples),
    samples: samples.length,
    checksum
  };
}
```

Harness này là khung học tập. Với benchmark production, còn cần lưu runtime version, thiết bị, kích thước input, trạng thái dữ liệu, cách warm-up, thứ tự thử nghiệm và mã nguồn commit. Cần xác minh checksum/kết quả đúng trước khi tin vào timing.

Hàm `run` nên thực hiện cùng một workload có thể lặp lại. Nếu nó sửa input, mỗi lượt sẽ nhận trạng thái khác nhau; khi đó cần chuẩn bị/reset dữ liệu theo một giao thức rõ và quyết định reset có nằm trong vùng đo hay không. Với Node.js cũ không cung cấp `performance` toàn cục, có thể lấy đồng hồ từ module `node:perf_hooks`; trên browser, `performance.now()` là API đo thời gian đơn điệu phù hợp cho benchmark.

### 9.6. Tránh benchmark tự đánh lừa

Không nên:

- Đo một lần rồi kết luận.
- So sánh hai phiên bản trên hai input khác nhau.
- Tạo dữ liệu ở một phiên bản nhưng không tính chi phí tương ứng ở phiên bản kia.
- Chạy đồng thời nhiều benchmark gây tranh chấp CPU.
- Log trong vòng lặp đang đo.
- Thay đổi kích thước dữ liệu giữa các sample mà không ghi nhận.
- Chỉ đo trường hợp cache nóng nếu production thường truy cập dữ liệu lạnh.
- Bỏ qua GC hoặc cấp phát tạm.
- Chọn riêng một kết quả thuận lợi rồi bỏ các sample còn lại.

## 10. Các loại workload và kích thước dữ liệu

Một biến thể có thể thắng ở 1.000 phần tử nhưng thua ở 10 triệu phần tử. Hãy đo theo nhiều quy mô.

| Kích thước | Mục tiêu |
| --- | --- |
| Rất nhỏ | Chi phí gọi hàm, branch, setup |
| Nhỏ/vừa | Dữ liệu có thể vừa cache |
| Lớn | Memory bandwidth và cache miss |
| Rất lớn/chunked | Peak memory, throughput và điều phối |
| Dữ liệu lệch | Branch prediction và phân bố giá trị |
| Dữ liệu thực | Hành vi production gần nhất |

### 10.1. Dữ liệu tổng hợp và dữ liệu thật

Dữ liệu tổng hợp giúp tái lập và tạo các trường hợp biên. Dữ liệu thật phản ánh phân bố, tỷ lệ null, độ dài chuỗi, cardinality và mức độ locality.

Nên dùng cả hai:

- Synthetic fixture cố định để test và so sánh.
- Snapshot đã ẩn danh hoặc dữ liệu đại diện được phép dùng để benchmark.
- Không đưa dữ liệu nhạy cảm vào log chỉ để tái hiện hiệu năng.

### 10.2. Cache nóng và cache lạnh

Lặp lại cùng một mảng nhỏ nhiều lần có thể giữ dữ liệu trong cache. Đây là workload hợp lệ nếu production thực sự tái sử dụng cùng working set.

Nếu production quét tập dữ liệu lớn hoặc truy cập ngẫu nhiên, benchmark chỉ dùng mảng nhỏ cache-hot sẽ phóng đại lợi ích. Cần mô phỏng đúng cách truy cập.

## 11. Loop fusion: gộp các vòng lặp

Hai vòng lặp độc lập:

```ts
function transformSeparate(
  input: Float64Array,
  output: Float64Array
): void {
  for (let i = 0; i < input.length; i++) {
    output[i] = input[i] * 2;
  }

  for (let i = 0; i < output.length; i++) {
    output[i] = output[i] + 1;
  }
}
```

Có thể gộp:

```ts
function transformFused(
  input: Float64Array,
  output: Float64Array
): void {
  for (let i = 0; i < input.length; i++) {
    output[i] = input[i] * 2 + 1;
  }
}
```

### 11.1. Lợi ích có thể có

- Giảm một lượt duyệt mảng.
- Giảm số lần đọc/ghi trung gian.
- Giảm bộ nhớ tạm.
- Tăng khả năng giữ dữ liệu trong cache.

### 11.2. Điều kiện đúng

Hai vòng lặp ban đầu phải có thứ tự và phụ thuộc dữ liệu tương thích. Nếu vòng thứ hai đọc toàn bộ kết quả của vòng một, fusion theo từng index vẫn đúng khi mỗi phần tử độc lập. Nếu vòng một cập nhật một vùng mà vòng hai đọc phần tử lân cận, hoặc có side effect quan sát thứ tự, fusion có thể đổi semantics.

Cần xem xét aliasing: `input` và `output` có thể là cùng buffer hoặc view chồng lấn. Một biến thể ghi sớm có thể làm thay đổi giá trị mà vòng lặp khác chưa đọc.

### 11.3. Fusion không phải lúc nào cũng tốt

Gộp nhiều phép tính vào một vòng có thể tăng số biến sống, áp lực register, nhánh và độ phức tạp của mỗi iteration. Nếu các phép tính có working set khác nhau hoặc không phải lúc nào cũng cần chạy cùng nhau, fission có thể có lợi hơn.

## 12. Loop fission: tách một vòng lặp

Một vòng lặp làm hai việc:

```ts
for (let i = 0; i < count; i++) {
  positions[i] += velocities[i] * dt;
  totals[i] += weights[i] * factors[i];
}
```

Có thể tách thành hai lượt:

```ts
for (let i = 0; i < count; i++) {
  positions[i] += velocities[i] * dt;
}

for (let i = 0; i < count; i++) {
  totals[i] += weights[i] * factors[i];
}
```

Fission có thể giảm số cột cùng hoạt động trong một loop, tạo cơ hội chạy từng system trên worker hoặc chunk riêng, cho phép bỏ qua một lượt nếu kết quả không cần, hoặc giảm register pressure trong một số compiler.

Nhưng nó cũng tăng số lượt duyệt và có thể đọc/ghi dữ liệu nhiều lần hơn. Chỉ giữ khi workload và benchmark cho thấy lợi ích.

## 13. Loop unrolling: mở rộng nhiều iteration

Vòng lặp thường:

```ts
function addScalar(
  input: Float64Array,
  output: Float64Array,
  scalar: number
): void {
  for (let i = 0; i < input.length; i++) {
    output[i] = input[i] + scalar;
  }
}
```

Unroll theo 4:

```ts
function addScalarUnrolled(
  input: Float64Array,
  output: Float64Array,
  scalar: number
): void {
  const length = input.length;
  let i = 0;
  const limit = length - (length % 4);

  for (; i < limit; i += 4) {
    output[i] = input[i] + scalar;
    output[i + 1] = input[i + 1] + scalar;
    output[i + 2] = input[i + 2] + scalar;
    output[i + 3] = input[i + 3] + scalar;
  }

  for (; i < length; i++) {
    output[i] = input[i] + scalar;
  }
}
```

### 13.1. Vì sao có thể nhanh hơn?

Unrolling có thể giảm số lần kiểm tra điều kiện và tăng cơ hội thực hiện nhiều phép tính độc lập. Nó cũng có thể giúp compiler nhận diện vectorization trong một số ngôn ngữ/runtime.

### 13.2. Vì sao có thể chậm hơn?

- Code lớn hơn, tăng instruction cache pressure.
- JIT có thể đã tự unroll hoặc vectorize.
- Nhiều phép tính hơn mỗi iteration có thể tăng register pressure.
- Tail handling phức tạp hơn.
- Kích thước unroll không khớp workload hoặc kiến trúc.

Không mặc định unroll theo 4, 8 hay 16 là tối ưu. Hãy benchmark nhiều biến thể và kiểm tra tail với mọi `N % factor`.

## 14. Loop invariant code motion và tính trước giá trị

Một biểu thức không đổi trong vòng lặp có thể được tính trước:

```ts
function scalePrepared(
  values: Float64Array,
  degrees: number
): void {
  const factor = Math.PI / 180 * degrees;

  for (let i = 0; i < values.length; i++) {
    values[i] *= factor;
  }
}
```

Compiler/JIT có thể đã tự thực hiện một số biến đổi này. Viết tường minh có thể cải thiện tính rõ ràng, nhưng không nên giả định nó luôn tạo khác biệt tốc độ.

Cần chắc chắn biểu thức thực sự bất biến. Nếu nó đọc property getter, biến toàn cục có thể đổi, hoặc hàm có side effect, đưa ra ngoài vòng lặp có thể đổi hành vi.

## 15. Đổi thứ tự truy cập và bố trí dữ liệu

Khi dữ liệu nhiều chiều hoặc ma trận, thứ tự vòng lặp có thể ảnh hưởng locality.

Ví dụ ma trận lưu theo hàng (*row-major*):

```ts
function sumRowMajor(
  matrix: Float64Array,
  rows: number,
  cols: number
): number {
  let sum = 0;

  for (let row = 0; row < rows; row++) {
    const base = row * cols;

    for (let col = 0; col < cols; col++) {
      sum += matrix[base + col];
    }
  }

  return sum;
}
```

Duyệt theo cột:

```ts
function sumColumnMajorOrder(
  matrix: Float64Array,
  rows: number,
  cols: number
): number {
  let sum = 0;

  for (let col = 0; col < cols; col++) {
    for (let row = 0; row < rows; row++) {
      sum += matrix[row * cols + col];
    }
  }

  return sum;
}
```

Cả hai trả cùng tổng về mặt toán học, nhưng thứ tự cộng khác nên có thể khác chút về floating point. Với mảng tuyến tính theo hàng, vòng lặp hàng ngoài/cột trong truy cập phần tử liên tiếp; vòng cột ngoài thường nhảy một khoảng `cols` giữa hai lần đọc.

Không được đổi thứ tự nếu thuật toán có phụ thuộc dữ liệu hoặc side effect theo thứ tự. Khi dùng số thực, kiểm tra sai số sau khi thay đổi thứ tự.

## 16. Branching, early exit và mask

Một vòng lặp có điều kiện:

```ts
function sumPositive(values: Float64Array): number {
  let sum = 0;

  for (let i = 0; i < values.length; i++) {
    if (values[i] > 0) {
      sum += values[i];
    }
  }

  return sum;
}
```

Có thể viết dạng mask số học:

```ts
function sumPositiveMask(values: Float64Array): number {
  let sum = 0;

  for (let i = 0; i < values.length; i++) {
    const value = values[i];
    const mask = Number(value > 0);
    sum += value * mask;
  }

  return sum;
}
```

Hai hàm có thể khác nhau với `NaN`, signed zero, giá trị không hữu hạn hoặc semantics propagation. Với `NaN`, điều kiện `value > 0` là false nên bản đầu bỏ qua; bản mask tính `NaN * 0`, vẫn là `NaN`. Vì vậy hai hàm **không tương đương** trên mọi đầu vào `Float64Array`.

Đây là ví dụ vì sao không thể thay branch bằng mask chỉ vì nó có vẻ “branchless”. Nếu hợp đồng bảo đảm mọi giá trị hữu hạn, hai hàm có thể cho cùng kết quả số học trong miền đó, nhưng vẫn cần benchmark.

### 16.1. Early exit

Nếu chỉ cần tìm phần tử đầu tiên thỏa điều kiện, dừng sớm có thể tiết kiệm nhiều công việc:

```ts
function findFirstNegative(values: Float64Array): number {
  for (let i = 0; i < values.length; i++) {
    if (values[i] < 0) return i;
  }

  return -1;
}
```

Một phiên bản luôn quét hết mảng có thể dễ vectorize hơn nhưng làm nhiều công việc hơn khi phần tử phù hợp thường xuất hiện sớm. Workload cần đo phải phản ánh vị trí phân bố kết quả.

## 17. Typed arrays và chi phí chuyển đổi

Typed arrays cung cấp phần tử có độ rộng cố định và backing buffer liên tục. Chúng hữu ích cho SoA và một số workload số, nhưng không tự đảm bảo loop nhanh hơn mảng thường.

Cần phân biệt:

- **Compute-only benchmark:** input đã ở đúng layout.
- **Pack + compute:** bao gồm chuyển đổi từ DTO/object.
- **End-to-end:** parse, validate, pack, compute, decode/serialize và commit.

Nếu production nhận JSON rồi chạy một phép tính duy nhất, chi phí chuyển sang SoA có thể lớn hơn phần vòng lặp tiết kiệm được. Nếu một snapshot được tái sử dụng qua hàng trăm system, chi phí pack có thể được phân bổ qua nhiều lượt.

### 17.1. Kiểu số ảnh hưởng kết quả

`Float32Array` làm tròn mỗi lần ghi về binary32. `Float64Array` lưu binary64. Nếu baseline object dùng JavaScript `number`, so sánh với Float32 cần tolerance và hợp đồng sai số rõ.

Với số nguyên, `Uint8Array`/`Uint16Array` có miền hữu hạn. Ghi ngoài miền có thể chuyển đổi thay vì báo lỗi. Cần validate trước khi ghi nếu overflow không được phép.

### 17.2. Buffer aliasing

Hai typed-array views có thể cùng dùng một `ArrayBuffer`. Nếu vùng dữ liệu chồng lấn, phép ghi trong loop có thể thay đổi phần tử mà một biến thể khác chưa đọc.

Trước khi áp dụng in-place transform, quy định:

- Input và output có được phép là cùng view không?
- Có được phép chồng lấn một phần không?
- Nếu có, thuật toán xử lý theo hướng nào?
- Có cần buffer tạm để giữ semantics không?

Không giả định hai tham số typed array luôn là hai vùng nhớ độc lập.

## 18. SIMD: đo cả vector kernel và chi phí tích hợp

SIMD (*Single Instruction, Multiple Data*) xử lý nhiều lane cùng kiểu trong một thao tác. Nó có thể phù hợp với phép tính số độc lập như cộng, nhân, min/max hoặc transform trên mảng liên tục.

Trong JavaScript, typed arrays không tự bảo đảm SIMD. Một số engine có thể vectorize một số loop; nếu muốn dùng SIMD rõ ràng, thường cần một đường triển khai như WebAssembly SIMD hoặc một thư viện/runtime có hỗ trợ.

### 18.1. Mô hình lane

```text
Scalar:
  out[0] = a[0] + b[0]
  out[1] = a[1] + b[1]
  out[2] = a[2] + b[2]
  out[3] = a[3] + b[3]

SIMD width 4:
  out[0..3] = a[0..3] + b[0..3]
```

Đây là mô hình khái niệm; instruction thực tế, lane width và kiểu vector phụ thuộc nền tảng.

### 18.2. Tail handling

Nếu vector width là 4 và `N=10`, xử lý 8 phần tử bằng hai lượt vector, sau đó xử lý 2 phần tử còn lại. Có thể dùng scalar tail hoặc mask nếu API SIMD hỗ trợ mask.

Không đọc vượt buffer chỉ vì lane cuối chưa đủ phần tử.

### 18.3. Numerical semantics

SIMD reduction có thể cộng theo nhóm lane khác với vòng tuần tự. Nếu cần bitwise deterministic, hãy xác định cách reduction và compiler flags/runtime. Không chỉ kiểm tra một input ngẫu nhiên; dùng dữ liệu có độ lớn chênh lệch, giá trị âm, zero, subnormal, NaN và vô cực theo hợp đồng.

### 18.4. Chi phí tích hợp

Benchmark SIMD phải tính cả:

- Chuyển dữ liệu vào vùng nhớ/module nếu cần.
- Khởi tạo hoặc gọi WebAssembly module.
- Chi phí boundary giữa JavaScript và WebAssembly.
- Số lần gọi kernel.
- Tail handling.
- Copy kết quả về JS nếu cần.
- Thời gian compile/instantiate khi cold-start nếu ứng dụng phải chịu chi phí đó.

Nếu kernel chạy trên hàng triệu phần tử nhiều lần, chi phí setup có thể được phân bổ. Nếu chỉ xử lý 20 phần tử mỗi request, boundary overhead có thể lớn hơn lợi ích.

## 19. Một benchmark AoS/SoA có đối chiếu kết quả

Ta có thể tạo một fixture deterministic, clone dữ liệu cho mỗi biến thể, chạy cùng phép tính và so kết quả trước khi đo.

### 19.1. Tạo fixture

```ts
type Particle = {
  x: number;
  y: number;
  vx: number;
  vy: number;
};

type ParticleSoA = {
  x: Float32Array;
  y: Float32Array;
  vx: Float32Array;
  vy: Float32Array;
};

function makeParticles(count: number): Particle[] {
  return Array.from({ length: count }, (_, i) => ({
    x: (i % 997) * 0.1,
    y: (i % 991) * 0.2,
    vx: ((i % 17) - 8) * 0.01,
    vy: ((i % 13) - 6) * 0.02
  }));
}

function toSoA(rows: readonly Particle[]): ParticleSoA {
  const n = rows.length;
  const result: ParticleSoA = {
    x: new Float32Array(n),
    y: new Float32Array(n),
    vx: new Float32Array(n),
    vy: new Float32Array(n)
  };

  for (let i = 0; i < n; i++) {
    const row = rows[i];
    result.x[i] = row.x;
    result.y[i] = row.y;
    result.vx[i] = row.vx;
    result.vy[i] = row.vy;
  }

  return result;
}
```

Dữ liệu này có tính lặp và được tạo từ seed/index xác định để dễ tái lập. Đây chỉ là một fixture; cần thêm dữ liệu đại diện production và trường hợp biên.

### 19.2. Clone trước mỗi lượt

```ts
function cloneAoS(rows: readonly Particle[]): Particle[] {
  return rows.map((row) => ({ ...row }));
}

function cloneSoA(data: ParticleSoA): ParticleSoA {
  return {
    x: data.x.slice(),
    y: data.y.slice(),
    vx: data.vx.slice(),
    vy: data.vy.slice()
  };
}
```

Nếu mục tiêu là đo compute-only, clone ngoài vùng đo. Nếu production luôn phải clone/copy, tạo benchmark end-to-end khác bao gồm thao tác đó.

### 19.3. Cùng một phép cập nhật

```ts
function stepAoS(rows: Particle[], dt: number): void {
  for (let i = 0; i < rows.length; i++) {
    const p = rows[i];
    p.x += p.vx * dt;
    p.y += p.vy * dt;
  }
}

function stepSoA(
  data: ParticleSoA,
  dt: number
): void {
  // Giả định các cột đã được validate và có cùng độ dài.
  for (let i = 0; i < data.x.length; i++) {
    data.x[i] += data.vx[i] * dt;
    data.y[i] += data.vy[i] * dt;
  }
}
```

Hai phiên bản có thể khác do SoA dùng Float32 và AoS dùng number. Nếu muốn đối chiếu chính xác semantics Float32, baseline cũng phải làm tròn về Float32 ở cùng điểm ghi; nếu muốn đánh giá sai số so với binary64, dùng tolerance đã chọn.

### 19.4. Đối chiếu trạng thái

```ts
function compareAoSToSoA(
  rows: readonly Particle[],
  data: ParticleSoA,
  tolerance: number
): void {
  if (
    rows.length !== data.x.length ||
    rows.length !== data.y.length ||
    rows.length !== data.vx.length ||
    rows.length !== data.vy.length
  ) {
    throw new Error("Kích thước layout không khớp");
  }

  for (let i = 0; i < rows.length; i++) {
    const row = rows[i];

    if (
      Math.abs(row.x - data.x[i]) > tolerance ||
      Math.abs(row.y - data.y[i]) > tolerance ||
      Math.abs(row.vx - data.vx[i]) > tolerance ||
      Math.abs(row.vy - data.vy[i]) > tolerance
    ) {
      throw new Error("Sai khác tại particle " + i);
    }
  }
}
```

Ví dụ kiểm tra này giả định các giá trị hữu hạn. Nếu input có NaN/infinity, cần định nghĩa semantics so sánh riêng. Với nhiều bước mô phỏng, sai số có thể tích lũy; test phải chạy cùng số bước như workload thật.

## 20. Cách đọc kết quả benchmark

Giả sử benchmark có kết quả minh họa:

| Biến thể | p50 mỗi lượt (ms) | p95 (ms) | Kết quả |
| --- | ---: | ---: | --- |
| Baseline AoS | 4,8 | 5,6 | Đạt |
| SoA compute-only | 3,5 | 4,1 | Đạt trong tolerance |
| SoA gồm pack/unpack | 5,2 | 6,4 | Đạt trong tolerance |
| SIMD kernel-only | 2,4 | 3,0 | Đạt trong tolerance |
| SIMD end-to-end | 4,9 | 6,1 | Đạt trong tolerance |

Các số trên **chỉ là ví dụ giả định**, không phải kết quả đo thực tế hoặc dự báo cho runtime cụ thể.

Cách diễn giải:

- SoA có thể giảm thời gian vòng lặp nhưng không có lợi nếu phải pack/unpack cho mỗi lần gọi.
- SIMD kernel có thể rất nhanh nhưng boundary và copy khiến lợi ích đầu cuối nhỏ.
- p95 có thể xấu hơn dù p50 tốt hơn; cần xem mục tiêu latency.
- Nếu sai số vượt hợp đồng, biến thể bị loại dù nhanh.
- Nếu lợi ích nhỏ hơn độ nhiễu giữa các lần đo, chưa đủ chứng cứ để giữ.

### 20.1. Tính speedup và mức cải thiện

Với thời gian baseline `T_base` và biến thể `T_new`:

\[
\text{speedup} = \frac{T_{\mathrm{base}}}{T_{\mathrm{new}}}
\]

\[
\text{improvement} =
\frac{T_{\mathrm{base}} - T_{\mathrm{new}}}
{T_{\mathrm{base}}} \times 100\%
\]

Ví dụ baseline 5 ms, biến thể 4 ms:

- Speedup = 1,25×.
- Thời gian giảm 20%.

Không nói “nhanh hơn 25%” khi đang mô tả speedup 1,25×; hai đại lượng có mẫu số khác nhau.

### 20.2. Cải thiện tương đối không nói hết trải nghiệm

Giảm 1 ms có thể quan trọng trong một frame budget chặt, nhưng không đáng kể trong một job chạy mỗi đêm. Cần liên hệ với ngân sách latency, thông lượng, năng lượng, chi phí cloud hoặc mức sử dụng CPU thực tế.

## 21. Nhiễu, thứ tự thử nghiệm và tái lập

Benchmark bị ảnh hưởng bởi nhiều yếu tố:

- CPU frequency scaling và thermal throttling.
- Tiến trình nền và scheduler.
- GC hoặc allocation bất ngờ.
- JIT compilation/deoptimization.
- Cache state.
- Bộ nhớ và paging.
- Runtime/OS/browser version.
- Thứ tự chạy các biến thể.

### 21.1. Luân phiên thứ tự

Nếu luôn chạy A trước rồi B, B có thể hưởng trạng thái cache/JIT khác. Có thể đảo thứ tự theo từng batch hoặc chạy xen kẽ A/B, nhưng vẫn tránh chạy song song gây tranh chấp.

### 21.2. Lưu metadata

Một benchmark report nên ghi:

```json
{
  "runtime": "Node.js version thực tế",
  "platform": "OS/architecture thực tế",
  "commit": "revision đang đo",
  "inputCount": 1000000,
  "warmupRounds": 20,
  "sampleCount": 30,
  "roundsPerSample": 5,
  "correctness": "PASS",
  "metric": "median and p95"
}
```

Đây là schema minh họa. Trong report thực tế, thay các giá trị ví dụ bằng thông tin đo được; không để placeholder gây hiểu nhầm là kết quả đã xác minh.

### 21.3. Tránh so sánh khác môi trường

Không so benchmark của một máy laptop đang chạy pin với một máy desktop, hoặc Node.js version khác nhau, rồi kết luận khác biệt chỉ do thuật toán. Nếu không thể cố định môi trường, ghi rõ giới hạn và lặp lại trên môi trường production-like.

## 22. Tiêu chí giữ, sửa hoặc bỏ một tối ưu

Một biến thể chỉ nên được giữ khi đáp ứng tất cả điều kiện cần thiết:

| Tiêu chí | Giữ tối ưu khi... | Không giữ khi... |
| --- | --- | --- |
| Tính đúng đắn | Qua test và đối chiếu mọi trường hợp hợp đồng | Có sai lệch hoặc thiếu trường hợp biên |
| Sai số | Nằm trong tolerance đã được nghiệp vụ chấp thuận | Tolerance bị nới chỉ để làm test pass |
| Hiệu năng | Cải thiện lặp lại, đủ lớn trên workload mục tiêu | Chênh lệch nằm trong nhiễu hoặc chỉ thắng microbenchmark |
| End-to-end | Lợi ích còn sau pack/unpack và integration | Chi phí phụ trợ xóa hết lợi ích |
| Bộ nhớ | Không tạo peak/retention vượt ngân sách | Tăng allocation/GC hoặc peak memory quá mức |
| Độ phức tạp | Có thể giải thích, kiểm thử và bảo trì | Tăng rủi ro, khó debug mà lợi ích nhỏ |
| Tương thích | Runtime/platform đích hỗ trợ ổn định | Chỉ hoạt động trên một cấu hình không được bảo đảm |
| Quan sát | Có benchmark và regression guard tái lập | Không có bằng chứng sau thay đổi |

### 22.1. Định nghĩa ngưỡng trước

Trước benchmark, đặt mục tiêu cụ thể, ví dụ:

- Giảm ít nhất 10% median compute time trên workload 1 triệu phần tử.
- p95 không xấu hơn quá 5%.
- Kết quả nằm trong absolute tolerance 1e-5 và relative tolerance 1e-6.
- Peak memory không tăng quá ngân sách đã định.
- Thời gian end-to-end phải cải thiện, không chỉ kernel.

Các con số phải do yêu cầu ứng dụng quyết định. Không dùng ví dụ này như tiêu chuẩn mặc định.

### 22.2. Có thể giữ tối ưu sau một điều kiện rõ

Một số tối ưu có lợi cho khả năng đọc hoặc giảm allocation dù thời gian không đổi. Có thể giữ vì lý do đó, nhưng hãy ghi đúng mục tiêu: đơn giản hóa, giảm bộ nhớ hoặc giảm GC; không tuyên bố tăng tốc nếu không đo được.

### 22.3. Xóa biến thể thử nghiệm khi không còn giá trị

Nếu một tối ưu không đạt hợp đồng, không cải thiện workload hoặc tạo chi phí bảo trì không đáng, nên bỏ code thử nghiệm và giữ baseline dễ hiểu. Tránh để nhiều nhánh implementation không còn được kiểm thử.

## 23. Regression benchmark trong CI

Benchmark CI có thể phát hiện hồi quy, nhưng kết quả trên máy dùng chung có nhiễu. Cần phân biệt:

- **Correctness test:** chạy thường xuyên, phải ổn định.
- **Performance smoke test:** ngưỡng rộng để phát hiện suy giảm lớn.
- **Dedicated benchmark:** máy/môi trường kiểm soát, thu thập phân vị và lịch sử.
- **Production telemetry:** xác minh lợi ích trên traffic thực.

### 23.1. Không làm correctness test phụ thuộc tốc độ tuyệt đối

Không viết test kiểu “hàm phải chạy dưới 1 ms” trên CI dùng chung. CPU, load và virtualization làm thời gian thay đổi. Test đúng đắn nên kiểm tra kết quả và invariant.

### 23.2. Ngưỡng hồi quy theo baseline

Có thể cảnh báo nếu median hoặc p95 thay đổi vượt một tỷ lệ trong nhiều lần đo. Nên lưu lịch sử theo cùng hardware/runtime và dùng nhiều sample để tránh báo động giả.

### 23.3. Đo sau khi tích hợp

Một microbenchmark có thể cho thấy loop mới nhanh hơn, nhưng toàn ứng dụng vẫn chậm do serialization, copy buffer, GC, cache miss ở consumer kế tiếp, contention hoặc thời gian compile/initialization.

Performance regression guard nên bao gồm những đường chạy quan trọng ở cấp module hoặc ứng dụng.

## 24. Lỗi thường gặp khi benchmark và tối ưu

| Sai lầm | Hậu quả | Cách tránh |
| --- | --- | --- |
| Chỉ so thời gian, không so kết quả | Tối ưu có thể bỏ dữ liệu hoặc đổi semantics | Correctness gate trước benchmark |
| Dùng một sample | Nhiễu tạo kết luận sai | Warm-up và nhiều sample |
| Không quan sát kết quả | Benchmark có thể không đại diện công việc thật | Checksum/consume output và xác minh |
| Input quá nhỏ | Chỉ đo overhead, không đại diện production | Nhiều kích thước dữ liệu |
| Input luôn cache-hot | Phóng đại locality | Thêm workload working set lớn |
| So AoS với SoA khác độ chính xác | Kết quả không cùng semantics | Chuẩn hóa kiểu hoặc tolerance |
| Bỏ pack/unpack | Che chi phí chuyển đổi | Đo compute-only và end-to-end |
| Unroll không có tail | Bỏ phần tử cuối hoặc đọc ngoài miền | Test mọi phần dư theo unroll factor |
| SIMD không xử lý tail | Sai dữ liệu hoặc out-of-bounds | Scalar tail hoặc mask hợp lệ |
| Branchless mask với NaN | Thay đổi propagation | Kiểm tra miền đầu vào |
| Đổi thứ tự cộng | Sai số hoặc mất deterministic | Hợp đồng số học rõ ràng |
| Chọn p50 duy nhất | Bỏ qua latency đuôi | Xem p95/p99 theo mục tiêu |
| Chạy A trước B mọi lần | Thứ tự/JIT/cache gây bias | Luân phiên thứ tự và lặp độc lập |
| Log trong loop | Đo I/O thay vì tính toán | Loại log khỏi vùng đo |
| Tối ưu dựa trên tên cú pháp | Giả định engine không có chứng cứ | Profile và đo runtime đích |
| Giữ nhiều nhánh tối ưu cũ | Tăng chi phí bảo trì | Xóa biến thể không còn lợi ích |

## 25. Bài tập thực hành

### Bài 1 — Hợp đồng trước benchmark

Một hàm tính trung bình của `Float32Array`. Hãy mô tả kết quả khi mảng rỗng, có NaN, có Infinity và khi tổng trung gian overflow. Chọn chính sách và viết test tương ứng.

### Bài 2 — Reference và optimized

Viết hai hàm tính tổng bình phương: một vòng tuần tự và một vòng unroll theo 4 accumulator. Đối chiếu trên các mảng có độ dài từ 0 đến 17. Giải thích vì sao phải kiểm tra mọi phần dư modulo 4.

### Bài 3 — Sai số thứ tự cộng

Với `a=1e16`, `b=-1e16`, `c=1`, so sánh `(a+b)+c` với `a+(b+c)`. Giải thích vì sao phép biến đổi reduction có thể thay kết quả.

### Bài 4 — Branch và mask

So sánh hàm cộng số dương bằng `if` với hàm nhân mask 0/1. Tạo input có NaN và giải thích vì sao hai phiên bản khác nhau. Nêu hợp đồng nào khiến phép thay thế có thể hợp lệ.

### Bài 5 — Loop fusion

Có hai lượt: chuẩn hóa giá trị rồi áp dụng hệ số. Hãy viết phiên bản fusion. Xác định điều kiện về aliasing và side effect để hai phiên bản tương đương.

### Bài 6 — Benchmark harness

Viết harness có warm-up, 20 sample, mỗi sample chạy 5 lượt và trả median/p95. Thêm checksum và giải thích vì sao cần tiêu thụ kết quả.

### Bài 7 — Cache và kích thước dữ liệu

Thiết kế benchmark với 1 nghìn, 100 nghìn và 10 triệu phần tử. Mỗi kích thước giúp trả lời câu hỏi nào? Vì sao một benchmark mảng nhỏ lặp lại có thể không đại diện workload lớn?

### Bài 8 — SIMD tail

Một kernel xử lý 8 lane và input có 1.003 phần tử. Có bao nhiêu phần tử được xử lý ở vòng vector đầy đủ và còn lại bao nhiêu phần tử tail? Đề xuất cách xử lý tail an toàn.

### Bài 9 — Đo end-to-end

Một pipeline nhận JSON, parse, pack SoA, chạy kernel SIMD rồi serialize kết quả. Hãy chia các mốc đo và giải thích tại sao chỉ đo kernel không đủ để quyết định.

### Bài 10 — Quyết định giữ tối ưu

Một biến thể nhanh hơn 18% ở microbenchmark nhưng end-to-end chỉ nhanh hơn 1%, p95 xấu hơn 7% và code phức tạp hơn. Bạn sẽ giữ, sửa hay bỏ? Hãy nêu điều kiện sản phẩm có thể làm thay đổi quyết định.

### Bài 11 — Regression benchmark

Thiết kế cách lưu metadata benchmark và cảnh báo hồi quy trong CI. Phân biệt correctness gate, performance smoke test và benchmark trên máy kiểm soát.

<details>
<summary>Gợi ý đáp án</summary>

**Bài 1.** Phải quyết định mảng rỗng trả 0 hay lỗi; NaN/Infinity bị từ chối hay lan truyền; tổng trung gian có thể overflow dù từng phần tử hữu hạn. Với hợp đồng strict, validate phần tử và kiểm tra kết quả hữu hạn. Test từng trường hợp riêng.

**Bài 2.** Vòng chính xử lý `floor(N/4)*4` phần tử, tail xử lý phần còn lại. Test N=0..17 bao phủ mọi residue 0,1,2,3 và nhiều lần qua vòng chính. So kết quả theo tolerance nếu thứ tự cộng đổi.

**Bài 3.** Binary64 làm tròn trung gian; `(a+b)+c` cho 1, còn `a+(b+c)` cho 0 với ví dụ này. Reduction theo nhóm có thể đổi thứ tự và kết quả.

**Bài 4.** Với NaN, `NaN > 0` là false nên nhánh không cộng; nhưng `NaN * 0` vẫn là NaN. Chỉ có thể cân nhắc mask nếu hợp đồng loại NaN và các giá trị khác đều thuộc miền đã kiểm tra.

**Bài 5.** Fusion tính kết quả từng phần tử trong một lượt. Cần đảm bảo không có consumer quan sát mảng trung gian, không có side effect phụ thuộc thứ tự giữa hai lượt và không có aliasing khiến ghi sớm thay đổi input chưa đọc.

**Bài 6.** Warm-up chạy trước, mỗi sample đo nhiều lượt bằng `performance.now()`, lưu thời gian mỗi lượt, sort sample để lấy median/p95 và cộng kết quả vào checksum. Checksum giúp kết quả không bị bỏ qua trong benchmark.

**Bài 7.** 1 nghìn phản ánh overhead nhỏ; 100 nghìn thể hiện workload vừa; 10 triệu giúp quan sát memory bandwidth/working set lớn. Mảng nhỏ có thể nằm cache qua mọi lượt, không đại diện truy cập tập dữ liệu lớn.

**Bài 8.** 1.003 = 125 × 8 + 3. Xử lý 1.000 phần tử bằng vector, còn 3 bằng scalar tail hoặc mask với vùng hợp lệ; không đọc vượt buffer.

**Bài 9.** Đo parse, validate, pack, khởi tạo/call kernel, compute, copy/decode, serialize và tổng end-to-end. Boundary/copy có thể xóa lợi ích kernel.

**Bài 10.** Nếu mục tiêu là latency end-to-end, p95 xấu hơn và lợi ích median chỉ 1% thì thường nên sửa hoặc bỏ; cần xem ngân sách sản phẩm, độ ổn định và workload có thực sự bị giới hạn bởi microbenchmark đó không. Không giữ chỉ vì con số 18%.

**Bài 11.** Lưu commit, runtime, OS/CPU, input size/distribution, warm-up, sample count, checksum và correctness. CI correctness luôn chạy; smoke test dùng ngưỡng rộng; benchmark chính xác chạy trên máy kiểm soát và so với baseline cùng môi trường.

</details>

## 26. Bảng kiểm trước khi giữ một tối ưu vòng lặp

### Hợp đồng và tính đúng đắn

- [ ] Đã mô tả đầu vào, đầu ra, mutation, miền số và các trường hợp biên.
- [ ] Có reference implementation dễ đọc.
- [ ] Có oracle hoặc ví dụ độc lập để kiểm tra reference.
- [ ] Đã so sánh toàn bộ kết quả, không chỉ một checksum.
- [ ] Sai số absolute/relative được chọn theo yêu cầu nghiệp vụ.
- [ ] NaN, Infinity, signed zero, overflow và underflow có chính sách rõ.
- [ ] Tail, độ dài 0/1 và phần dư theo vector/unroll factor được kiểm thử.
- [ ] Aliasing và vùng nhớ chồng lấn có hợp đồng.

### Benchmark và profiling

- [ ] Đã xác định hotspot bằng profile hoặc telemetry.
- [ ] Dữ liệu và môi trường benchmark đại diện workload.
- [ ] Warm-up được tách khỏi sample đo steady-state.
- [ ] Có nhiều sample và thống kê median/p95 phù hợp.
- [ ] Kết quả được tiêu thụ và correctness được xác minh.
- [ ] Log, parse hoặc allocation không mong muốn không làm nhiễu vùng đo.
- [ ] Đã đo nhiều kích thước và phân bố dữ liệu.
- [ ] Đã đo pack/unpack và end-to-end.
- [ ] Metadata runtime, thiết bị, commit và input được lưu.

### Quyết định kỹ thuật

- [ ] Lợi ích lớn hơn độ nhiễu và đủ ý nghĩa với ngân sách sản phẩm.
- [ ] p95/p99 và peak memory không vi phạm mục tiêu.
- [ ] SIMD có xử lý tail và giữ đúng semantics.
- [ ] Tăng độ phức tạp có lý do rõ ràng.
- [ ] Có regression test/benchmark để bảo vệ lợi ích.
- [ ] Biến thể thử nghiệm không có giá trị đã được loại bỏ.

## 27. Thuật ngữ và kết luận

- **Reference implementation:** phiên bản rõ ràng, dùng làm chuẩn đối chiếu hành vi.
- **Oracle:** nguồn độc lập để xác nhận kết quả mong đợi.
- **Correctness gate:** bước xác minh tính đúng trước khi so sánh tốc độ.
- **Absolute tolerance:** ngưỡng sai số tuyệt đối.
- **Relative tolerance:** ngưỡng sai số tương đối theo độ lớn kết quả.
- **Warm-up:** lượt chạy chuẩn bị để runtime/JIT đạt trạng thái ổn định hơn.
- **Microbenchmark:** phép đo một đoạn nhỏ, tách khỏi phần lớn pipeline.
- **End-to-end benchmark:** phép đo toàn đường đi mà ứng dụng thực hiện.
- **CPU profiling:** phân tích thời gian CPU theo hàm/call path.
- **Loop fusion:** gộp nhiều vòng lặp thành một vòng.
- **Loop fission:** tách một vòng thành nhiều vòng riêng.
- **Loop unrolling:** xử lý nhiều iteration trong một lượt thân vòng lặp.
- **Loop invariant code motion:** đưa phép tính không đổi ra ngoài vòng lặp.
- **Branchless code:** biểu diễn phép chọn/điều kiện mà không dùng nhánh tường minh; không mặc định nhanh hoặc tương đương.
- **Tail loop:** phần tử còn lại không đủ một nhóm vector/unroll đầy đủ.
- **SIMD:** một chỉ thị xử lý nhiều lane dữ liệu cùng kiểu.
- **JIT:** biên dịch động khi chương trình chạy.
- **GC:** garbage collection, thu hồi vùng nhớ không còn được tham chiếu.
- **Cache locality:** mức dữ liệu được truy cập gần nhau về không gian hoặc thời gian.
- **Aliasing:** nhiều tham chiếu/view cùng trỏ tới một vùng nhớ.
- **Determinism:** tính tái lập kết quả theo cùng đầu vào và hợp đồng.

**Kết luận:** Tối ưu vòng lặp là một giả thuyết cần được kiểm chứng. Trước tiên hãy xác định hợp đồng, tạo reference implementation và đối chiếu mọi kết quả, kể cả sai số số thực, trường hợp biên và tail của SIMD. Sau đó dùng profiling để tìm hotspot, benchmark có warm-up và nhiều sample, đo cả kernel lẫn pipeline đầu cuối. Chỉ giữ fusion, unrolling, SoA hoặc SIMD khi lợi ích ổn định, có ý nghĩa với workload, không phá tính đúng đắn và đủ lớn để bù chi phí bảo trì. Khi phép đo không chứng minh được lợi ích, phiên bản đơn giản và dễ kiểm tra thường là lựa chọn tốt hơn.
