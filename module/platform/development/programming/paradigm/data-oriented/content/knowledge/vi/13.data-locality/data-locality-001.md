# Tính cục bộ theo không gian và theo thời gian

Trong chương **Tính cục bộ** của **Data-Oriented Programming (DOP)**, câu hỏi không chỉ là dữ liệu được biểu diễn bằng kiểu nào, mà còn là **chương trình chạm vào những vị trí dữ liệu nào, theo thứ tự nào và lặp lại sau bao lâu**. Hai vòng lặp thực hiện cùng một phép tính có thể có đặc tính truy cập bộ nhớ rất khác nhau. Một vòng lặp quét các phần tử liên tiếp; vòng còn lại nhảy qua những vùng xa nhau. Một bước xử lý đọc cùng dữ liệu nhiều lần ngay sau nhau; bước khác để dữ liệu đó bị thay thế khỏi cache rồi mới đọc lại.

Hai khái niệm nền tảng giúp phân tích là:

- **Tính cục bộ theo không gian (*spatial locality*):** truy cập một địa chỉ có xu hướng được tiếp nối bởi truy cập đến **các địa chỉ gần nó**.
- **Tính cục bộ theo thời gian (*temporal locality*):** dữ liệu hoặc lệnh vừa được truy cập có khả năng **được dùng lại trong tương lai gần**.

Đây là những **đặc tính của mẫu truy cập**, không phải nhãn cố định gắn với một cấu trúc. Mảng liên tục tạo điều kiện cho spatial locality nếu thực sự được quét tuần tự. Một `Map` vẫn có temporal locality khi truy cập lặp đi lặp lại vài khóa nóng. Dữ liệu được bố trí tốt nhưng thuật toán truy cập sai cách vẫn có thể làm phí bộ nhớ đệm.

Tư duy DOP đặt dữ liệu và phép xử lý vào những hợp đồng tường minh, giảm trạng thái biến đổi ẩn. Data-Oriented Design (DOD) tận dụng thông tin về **mẫu đọc/ghi** để chọn bố trí bộ nhớ, tổ chức batch, ECS hoặc các vòng lặp có khả năng vector hóa. **Mục đích của bài học** là nhận diện spatial và temporal locality, biết cách cải thiện chúng mà vẫn giữ tính đúng đắn, và biết giới hạn của những dự đoán hiệu năng khi chưa đo thực tế.

## 1. Hiểu locality qua một chuỗi truy cập

Giả sử có dãy số `A` với phần tử ở chỉ số từ 0 đến 999. Xét ba chuỗi đọc:

```text
Mẫu A: A[0] → A[1] → A[2] → A[3] → A[4]
Mẫu B: A[0] → A[256] → A[512] → A[768]
Mẫu C: A[17] → A[17] → A[17] → A[17]
```

- **Mẫu A** có tính cục bộ theo không gian rõ: các phần tử kề nhau được sử dụng liên tiếp.
- **Mẫu B** có khoảng cách truy cập lớn: các lần đọc có thể chạm những cache line khác nhau, tùy layout và kích thước phần tử.
- **Mẫu C** thể hiện tính cục bộ theo thời gian: cùng địa chỉ liên tục được tái sử dụng.

Nhưng không phải mọi chương trình chỉ có một loại. Ví dụ:

```text
Đọc A[0..31] → dùng lại A[0..31] → chuyển sang A[32..63]
```

Mẫu này có thể tận dụng **cả hai loại**: đọc liên tiếp trong từng khối (*spatial*), rồi dùng lại khối ấy khi nó còn nóng trong cache (*temporal*).

| Thuộc tính | Spatial locality | Temporal locality |
|---|---|---|
| Câu hỏi chính | Dữ liệu được dùng tiếp có gần địa chỉ vừa dùng không? | Dữ liệu vừa dùng có sớm được dùng lại không? |
| Mẫu thường gặp | Quét mảng, duyệt cột liên tục, đọc các bản ghi liền nhau | Đọc khóa nóng, dùng nhiều lần một bảng tra, lặp phép toán trên cùng block |
| Cách có thể cải thiện | Bố trí liên tục, thay thứ tự duyệt, nhóm các trường thường dùng | Tái sử dụng khi còn nóng, blocking/tiling, tránh đẩy working set ra quá sớm |
| Yếu tố gây giảm locality | Pointer chasing, stride lớn, layout phân tán | Working set quá lớn, xen nhiều dữ liệu không liên quan, cache eviction |
| Ngộ nhận thường thấy | “Đã dùng array là chắc chắn tốt” | “Cache ở ứng dụng đồng nghĩa dữ liệu còn trong CPU cache” |

**Quan trọng:** locality không có nghĩa một thao tác luôn nhanh. Các nhánh điều kiện, chi phí cấp phát, kiểm tra bounds, độ phức tạp thuật toán, GC, JIT và I/O có thể chi phối thời gian thực thi.

## 2. Tại sao CPU cache liên quan đến locality?

CPU thường nhanh hơn nhiều so với việc phải chờ dữ liệu từ các tầng bộ nhớ xa hơn. Các mức cache giữ một tập con dữ liệu được truy cập gần đây nhằm giảm độ trễ trung bình. Khi chương trình đọc một địa chỉ, phần cứng có thể đưa vào cache **một đơn vị chứa các byte lân cận**, thường được gọi là **cache line**.

```mermaid
flowchart TD
    P["Lệnh CPU yêu cầu một địa chỉ"] --> L1{"Dữ liệu có ở cache gần?"}
    L1 -->|"Có"| H["Cache hit: sử dụng dữ liệu"]
    L1 -->|"Không"| L2["Tìm ở cache xa hơn / RAM"]
    L2 --> F["Nạp khối dữ liệu thích hợp"]
    F --> H
    H --> N["Truy cập địa chỉ kế tiếp"]
    N --> S{"Gần khối vừa nạp<br/>hoặc tái sử dụng?"}
    S -->|"Có"| B["Có cơ hội tận dụng cache"]
    S -->|"Không"| O["Có thể phải nạp thêm khối khác"]
```

Để minh họa, giả sử một máy có **cache line 64 byte** và dãy `Float64Array` (mỗi phần tử 8 byte) được căn chỉnh thuận lợi. Một cache line có thể chứa khoảng **8 giá trị số liên tiếp**. Nếu chỉ đọc một giá trị rồi bỏ qua bảy giá trị gần đó, ta có thể không tận dụng hết khối vừa nạp. Nếu duyệt cả tám giá trị liên tiếp, nhiều lần truy cập có khả năng dùng chung dòng cache.

Đây chỉ là **mô hình minh họa**:

- Không phải mọi kiến trúc và mọi mức cache đều có cùng cấu hình.
- Điểm bắt đầu của typed array hoặc vùng dữ liệu có thể không căn đúng ranh giới cache line.
- CPU có thể *prefetch* dữ liệu kế tiếp khi nhận thấy mẫu truy cập; một số cache miss được che giấu bởi thực thi song song ngoài thứ tự.
- Một cache line vừa nạp có thể bị thay thế do sức chứa, xung đột ánh xạ hoặc hoạt động của luồng khác.
- Chương trình có thể bị giới hạn bởi băng thông bộ nhớ, phép toán hoặc phụ thuộc dữ liệu, không nhất thiết bởi độ trễ của từng lần miss.

Vì thế **spatial locality tăng cơ hội sử dụng các byte lân cận đã được nạp**, còn **temporal locality tăng cơ hội dùng lại dữ liệu đang lưu trong cache**. Hai cơ chế có liên quan nhưng không đồng nhất.

## 3. Working set: phần dữ liệu thực sự được dùng trong một khoảng

**Working set** là tập dữ liệu được chương trình cần truy cập trong một giai đoạn nhất định. Khi working set nhỏ, dữ liệu dùng lại có nhiều cơ hội ở các mức cache gần. Khi working set lớn hơn khả năng lưu trữ hiệu quả, hoặc các truy cập cạnh tranh nhau, dữ liệu có thể bị thay thế trước lần dùng tiếp.

Ví dụ tính kích thước phần dữ liệu số thô:

| Bố trí | Số phần tử | Dung lượng lý thuyết |
|---|---:|---:|
| Một cột `Float64Array` | 1.000.000 | 8.000.000 byte (~7,63 MiB) |
| Bốn cột `Float64Array` | 1.000.000 dòng | 32.000.000 byte (~30,52 MiB) |
| Một cột `Float32Array` | 1.000.000 | 4.000.000 byte (~3,81 MiB) |
| Một cột `Int32Array` | 1.000.000 | 4.000.000 byte (~3,81 MiB) |

Các số chỉ bao gồm **buffer phần tử**, chưa tính `ArrayBuffer` metadata, ID, chỉ mục, runtime, bản sao hoặc object chứa buffer.

Nếu một phép tính chỉ cần cột `x` thì working set hữu ích của nó có thể gần một cột thay vì cả bốn cột. Nhưng nếu mỗi bước dùng đồng thời `x`, `y`, `vx` và `vy`, lợi ích của việc tách cột phải được đánh giá khác.

Không thể chỉ lấy dung lượng working set rồi so với một con số cache quảng cáo để suy ra tốc độ. **Kiểu truy cập, thời gian tái sử dụng, associativity, TLB, prefetch và tác vụ khác** cũng ảnh hưởng khả năng giữ dữ liệu. Working set là công cụ **phân tích và thiết kế phép đo**, không phải công thức dự báo latency tuyệt đối.

## 4. Spatial locality trong vòng lặp tuần tự và truy cập phân tán

### 4.1. Quét liên tiếp

```ts
function sumSequential(values: Int32Array): number {
  let total = 0;
  for (let i = 0; i < values.length; i++) {
    total += values[i];
  }
  return total;
}
```

Vòng lặp truy cập vị trí `0, 1, 2, ...`. Với typed array, phần tử có độ rộng cố định và bố trí liên tục, nên các lần đọc thường có cơ hội tận dụng cache line và prefetch. Đây là ví dụ trực tiếp của spatial locality.

### 4.2. Quét đủ phần tử nhưng theo thứ tự nhảy xa

Để minh họa **cùng dữ liệu và cùng số lượt đọc**, dùng hai mảng chỉ số: một mảng theo thứ tự liên tục, một mảng đi qua đủ các vị trí theo bước nhảy.

```ts
function sumInOrder(
  values: Int32Array,
  order: Uint32Array
): number {
  let total = 0;
  for (let i = 0; i < order.length; i++) {
    total += values[order[i]];
  }
  return total;
}

const n = 1 << 18; // 262.144 phần tử
const values = new Int32Array(n);
const linearOrder = new Uint32Array(n);
const jumpingOrder = new Uint32Array(n);

for (let i = 0; i < n; i++) {
  values[i] = i % 97;
  linearOrder[i] = i;
  // n là lũy thừa của 2; 4095 là số lẻ, nên phép
  // nhân modulo n tạo một hoán vị của các chỉ số.
  jumpingOrder[i] = (i * 4095) % n;
}

const expected = sumInOrder(values, linearOrder);
const actual = sumInOrder(values, jumpingOrder);
if (expected !== actual) {
  throw new Error("Hai thứ tự phải xử lý cùng tập phần tử");
}
```

Trong cả hai phiên bản, hàm `sumInOrder` và lượng chỉ số được duyệt là giống nhau; ta chỉ thay **trình tự địa chỉ dữ liệu**. Các tổng là số nguyên nằm trong phạm vi biểu diễn chính xác của `number` nên phép so sánh là hợp lý cho dữ liệu minh họa. Dù vậy, thứ tự nhảy và chi phí prefetch/cache còn phụ thuộc máy, **không có kết quả nhanh/chậm được khẳng định** khi chưa benchmark.

Hai mảng chỉ số cũng tiêu tốn bộ nhớ và chi phí đọc. Nếu ứng dụng vốn có danh sách chỉ số do truy vấn sinh ra, đây là tình huống thực tế. Nếu muốn so sánh một vòng lặp tuần tự trực tiếp với một vòng lặp gián tiếp, phải thừa nhận phép so sánh còn bao gồm **chi phí tra chỉ số**, không chỉ locality.

### 4.3. Truy cập theo stride

**Stride** là khoảng cách giữa địa chỉ hoặc chỉ số liên tiếp. Ví dụ `values[i * 16]` có stride 16 phần tử, tương đương bước 128 byte trên `Float64Array`. Một vòng lặp như vậy có thể dùng ít phần tử trong mỗi cache line. Tuy nhiên, không thể kết luận vòng lặp stride lớn luôn tốn nhiều thời gian hơn nếu nó **đọc ít phần tử hơn**. Benchmark phải chuẩn hóa theo đơn vị công việc và dữ liệu đầu ra.

## 5. Bố trí hàng-cột: cùng ma trận, khác thứ tự truy cập

Nhiều ngôn ngữ và thư viện lưu ma trận hai chiều trong một buffer tuyến tính. Nếu dùng **row-major**, phần tử ở hàng `r`, cột `c` được truy cập bằng công thức:

\[
\mathrm{offset}(r,c)=r\times\mathrm{columns}+c
\]

Với ma trận vuông kích thước `n`, hai vòng lặp sau đều cộng mọi phần tử **một lần**, nhưng có thứ tự bộ nhớ khác nhau:

```ts
function sumByRows(matrix: Float64Array, n: number): number {
  if (matrix.length !== n * n) {
    throw new Error("Kích thước ma trận không hợp lệ");
  }
  let sum = 0;
  for (let row = 0; row < n; row++) {
    for (let col = 0; col < n; col++) {
      sum += matrix[row * n + col];
    }
  }
  return sum;
}

function sumByColumns(matrix: Float64Array, n: number): number {
  if (matrix.length !== n * n) {
    throw new Error("Kích thước ma trận không hợp lệ");
  }
  let sum = 0;
  for (let col = 0; col < n; col++) {
    for (let row = 0; row < n; row++) {
      sum += matrix[row * n + col];
    }
  }
  return sum;
}

const n = 512;
const matrix = new Float64Array(n * n);
for (let i = 0; i < matrix.length; i++) {
  matrix[i] = i % 101;
}
console.log(sumByRows(matrix, n) === sumByColumns(matrix, n));
// true với các số nguyên nhỏ và tổng chính xác trong ví dụ.
```

Trong `sumByRows`, các cột của cùng hàng nằm cạnh nhau trong bộ đệm; đọc liên tục thường thuận lợi cho spatial locality. Trong `sumByColumns`, bước nhảy giữa các hàng bằng `n` phần tử, tức **4096 byte** khi `n = 512` và mỗi phần tử 8 byte. Mẫu này có thể phải chạm nhiều cache line và trang hơn.

**Lưu ý về đúng đắn:** phép cộng số thực có thể cho kết quả khác nhau khi đổi thứ tự tính do sai số dấu phẩy động. Dữ liệu ví dụ là số nguyên nhỏ và tổng đủ nhỏ để cộng chính xác, nên kiểm thử `===` phù hợp tại đây. Với số thực tổng quát, cần tiêu chí dung sai hoặc hợp đồng số học khác.

**Lưu ý về hiệu năng:** ngay cả khi thứ tự theo hàng được dự đoán tốt hơn, phải đo. JIT, cache hiện có, bộ prefetch, kích thước ma trận và chi phí tính địa chỉ đều có thể làm thay đổi mức lợi ích.

## 6. Temporal locality: dùng lại trước khi dữ liệu bị đẩy ra ngoài

Giả sử tác vụ cần áp dụng ba phép biến đổi lên cùng một khối dữ liệu. Có hai kiểu tổ chức:

```text
Cách A — đi qua toàn bộ tập dữ liệu nhiều lần
Pass 1: mọi phần tử → tính thống kê
Pass 2: mọi phần tử → tìm cảnh báo
Pass 3: mọi phần tử → chuẩn bị biểu đồ

Cách B — làm nhiều công việc cho từng khối
Block 1 → thống kê, cảnh báo, biểu đồ
Block 2 → thống kê, cảnh báo, biểu đồ
...
```

Cách B có thể tận dụng **temporal locality** vì phần tử hoặc block vừa đọc được sử dụng thêm cho các phép tính khác trước khi chuyển sang block mới. Đồng thời nó có spatial locality khi các phần tử trong block được duyệt liên tục.

Tuy nhiên, **gộp mọi xử lý vào một vòng lặp không luôn tốt hơn**:

- Các consumer có thể cần **thứ tự xử lý khác nhau** hoặc kết quả từ pass trước.
- Thêm nhánh điều kiện hoặc logic phức tạp có thể làm vòng lặp khó tối ưu/vector hóa.
- Không phải phép tổng hợp nào cũng có thể tách thành các phần rồi kết hợp.
- Một pass riêng đôi khi được runtime hoặc thư viện tối ưu tốt hơn.
- Gộp quá nhiều tác vụ có thể tăng **working set** của mã lệnh và dữ liệu tạm.

Đề xuất đúng là **xác định cơ hội tái sử dụng và đo lợi ích**, thay vì gộp vòng lặp chỉ vì “một pass thì nhanh”.

## 7. Ví dụ temporal locality trong xử lý cảm biến theo batch

Một batch gồm các mẫu có `sensorId`, thời điểm và giá trị. Hệ thống cần tính tổng, số mẫu và giá trị lớn nhất của từng cảm biến. Tách khỏi I/O, ta có thể giữ các bộ tích lũy theo ID và cập nhật chúng trong một lượt quét.

```ts
type SensorSample = Readonly<{
  sensorId: string;
  timestampMs: number;
  value: number;
}>;

type SensorSummary = Readonly<{
  sensorId: string;
  count: number;
  sum: number;
  max: number;
}>;

type MutableAccumulator = {
  count: number;
  sum: number;
  max: number;
};

function summarizeSensors(
  samples: ReadonlyArray<SensorSample>
): SensorSummary[] {
  const bySensor = new Map<string, MutableAccumulator>();
  for (const sample of samples) {
    if (!Number.isFinite(sample.value)) {
      throw new Error("Giá trị cảm biến phải hữu hạn");
    }

    const state = bySensor.get(sample.sensorId);
    if (state === undefined) {
      bySensor.set(sample.sensorId, {
        count: 1,
        sum: sample.value,
        max: sample.value,
      });
    } else {
      state.count += 1;
      state.sum += sample.value;
      state.max = Math.max(state.max, sample.value);
    }
  }

  return [...bySensor.entries()].map(([sensorId, state]) => ({
    sensorId,
    count: state.count,
    sum: state.sum,
    max: state.max,
  }));
}

const batch: SensorSample[] = [
  { sensorId: "s1", timestampMs: 1000, value: 10 },
  { sensorId: "s1", timestampMs: 1100, value: 14 },
  { sensorId: "s2", timestampMs: 1200, value: 5 },
  { sensorId: "s1", timestampMs: 1300, value: 12 },
];

const result = summarizeSensors(batch);
console.log(result.find((x) => x.sensorId === "s1"));
// { sensorId: "s1", count: 3, sum: 36, max: 14 }
```

Ở đây **các mẫu cùng ID dùng lại cùng accumulator**. Nếu các mẫu `s1` nằm sát nhau, trạng thái `s1` có thể còn nóng trong cache giữa các lần cập nhật; đó là một cơ hội temporal locality. Nếu hàng triệu cảm biến được truy cập ngẫu nhiên và tập trạng thái lớn, cơ hội này giảm. Bản thân `Map` không bảo đảm các accumulator nằm gần nhau trong RAM.

Điểm DOP đáng chú ý: **mutation bị giới hạn trong phạm vi thực thi của hàm**, không rò rỉ đối tượng accumulator ra ngoài. Kết quả trả về là các bản ghi mới, có hợp đồng đơn giản. Để bảo đảm output nhất quán giữa các lần chạy hoặc dễ so sánh, có thể sắp xếp `result` theo ID, nhưng phải tính chi phí sort.

**Giới hạn ví dụ:** timestamp không được dùng trong phép tổng hợp; khi cần kết quả theo cửa sổ thời gian phải xác định quy tắc window, event time, thứ tự và dữ liệu đến muộn. Với số thực rất lớn hoặc rất nhiều mẫu, `sum` có thể mất chính xác hay tràn; cần chọn biểu diễn và thuật toán cộng phù hợp với miền dữ liệu.

## 8. Blocking và tiling: kết hợp hai loại locality

Trong phép toán ma trận, xử lý toàn bộ hàng/cột dài đôi khi khiến dữ liệu phải nạp lại nhiều lần. **Blocking/tiling** chia dữ liệu thành các khối đủ nhỏ theo giả thuyết có thể được sử dụng lại hiệu quả.

Ví dụ phép **chuyển vị ma trận**: `out[c, r] = input[r, c]`. Nếu nguồn và đích cùng lưu row-major, khi ta đọc tuần tự theo hàng của nguồn, thao tác ghi đích có thể có stride lớn. Chia thành tile giúp giới hạn phạm vi dữ liệu đang xử lý, có thể hỗ trợ locality khi cùng khối được chạm nhiều lần.

### 8.1. Chuyển vị trực tiếp

```ts
function transposeNaive(
  input: Float64Array,
  n: number
): Float64Array {
  if (!Number.isSafeInteger(n) || n < 0 ||
      input.length !== n * n) {
    throw new Error("Kích thước không hợp lệ");
  }
  const output = new Float64Array(input.length);
  for (let row = 0; row < n; row++) {
    for (let col = 0; col < n; col++) {
      output[col * n + row] = input[row * n + col];
    }
  }
  return output;
}
```

### 8.2. Chuyển vị theo tile

```ts
function transposeTiled(
  input: Float64Array,
  n: number,
  tileSize: number
): Float64Array {
  if (!Number.isSafeInteger(n) || n < 0 ||
      input.length !== n * n) {
    throw new Error("Kích thước không hợp lệ");
  }
  if (!Number.isSafeInteger(tileSize) || tileSize <= 0) {
    throw new Error("tileSize phải là số nguyên dương");
  }

  const output = new Float64Array(input.length);
  for (let rowBase = 0; rowBase < n; rowBase += tileSize) {
    const rowEnd = Math.min(rowBase + tileSize, n);
    for (let colBase = 0; colBase < n; colBase += tileSize) {
      const colEnd = Math.min(colBase + tileSize, n);
      for (let row = rowBase; row < rowEnd; row++) {
        for (let col = colBase; col < colEnd; col++) {
          output[col * n + row] = input[row * n + col];
        }
      }
    }
  }
  return output;
}

const n = 137; // Cố ý không chia hết cho kích thước tile.
const input = new Float64Array(n * n);
for (let i = 0; i < input.length; i++) input[i] = i;

const expected = transposeNaive(input, n);
const tiled = transposeTiled(input, n, 32);
for (let i = 0; i < expected.length; i++) {
  if (expected[i] !== tiled[i]) {
    throw new Error("Tiling làm thay đổi kết quả");
  }
}
```

Phần `Math.min` bảo đảm tile cuối hoạt động đúng khi kích thước không chia hết. Hai thuật toán thực hiện cùng phép chuyển vị và tạo buffer đầu ra mới, không sửa input.

**Vì sao có thể giúp?** Trong một tile nhỏ, các dãy nguồn và đích thuộc phạm vi tương đối hạn chế. Việc tái sử dụng cache line giữa các lượt gần nhau có thể tốt hơn thao tác trên cột rất dài. **Nhưng** tile không bảo đảm nhanh hơn: chọn tile quá nhỏ gây overhead vòng lặp; quá lớn có thể không giữ được working set; mức liên kết giữa các cấp cache và thứ tự vòng lặp quyết định chi phí. Cần đo nhiều `tileSize` và kích thước ma trận.

Trong các thuật toán phức tạp hơn như nhân ma trận, dùng lại block A/B nhiều lần có thể tạo lợi ích temporal locality rõ rệt. Tuy nhiên, không được tùy tiện đổi thứ tự các phép tính nếu tính đúng của chương trình yêu cầu thứ tự cụ thể, đặc biệt với số thực.

## 9. Bố trí dữ liệu: AoS, SoA và các trường “hot/cold”

**AoS (Array of Structures)** nhóm các trường của cùng một thực thể; **SoA (Structure of Arrays)** nhóm giá trị của cùng một trường vào một dãy. Sự khác biệt ảnh hưởng spatial locality tùy phép xử lý:

| Truy cập | AoS có thể phù hợp | SoA có thể phù hợp |
|---|---|---|
| Đọc đầy đủ thông tin một thực thể theo ID | Các trường liên quan gần nhau về mặt logic | Phải lấy nhiều cột và ánh xạ cùng vị trí |
| Quét một trường số của hàng triệu thực thể | Có thể phải đi qua dữ liệu không liên quan | Dãy một trường liên tục, ít byte phụ hơn |
| Cập nhật nhiều trường của cùng thực thể | Thuận tiện thao tác một bản ghi | Phải giữ nhiều cột tương ứng và nhất quán |
| Quét đồng thời Position và Velocity | Có thể hợp lý nếu một record chỉ chứa trường cần thiết | Có thể thuận lợi khi đặt các cột/chunk có quan hệ |
| Chỉ đọc metadata hiếm khi dùng | Trường lạnh nằm cùng record có thể làm tăng footprint | Có thể tách metadata khỏi cột nóng |

### Ví dụ TypeScript

```ts
type Particle = Readonly<{
  x: number;
  y: number;
  vx: number;
  vy: number;
  label: string;
}>;

type ParticleColumns = Readonly<{
  x: Float64Array;
  y: Float64Array;
  vx: Float64Array;
  vy: Float64Array;
  labels: ReadonlyArray<string>;
}>;

function sumXFromAoS(particles: ReadonlyArray<Particle>): number {
  let result = 0;
  for (const particle of particles) result += particle.x;
  return result;
}

function sumXFromSoA(columns: ParticleColumns): number {
  let result = 0;
  for (let i = 0; i < columns.x.length; i++) {
    result += columns.x[i];
  }
  return result;
}
```

Nếu vòng lặp chỉ đọc `x`, cột `Float64Array` là ứng viên tốt cho spatial locality. Nếu vòng lặp cần mọi trường, đặc biệt `label`, lợi ích có thể nhỏ đi hoặc bị triệt tiêu. Các object JavaScript có bố trí vật lý do runtime quyết định; **không thể khẳng định mọi property của một object luôn nằm liền nhau trong một cache line**.

### Nhóm trường “hot” và “cold”

Trường **hot** được dùng thường xuyên trên đường xử lý chính; trường **cold** ít được truy cập. Trong hệ game, vị trí, vận tốc và cờ trạng thái có thể hot; mô tả văn bản và dữ liệu giao diện có thể cold. Chia dữ liệu theo **mẫu đồng truy cập** có thể làm giảm working set của vòng lặp nóng.

Đừng hiểu rằng “dữ liệu hot thì luôn phải để chung một struct”. Nếu hai system đọc hai nhóm trường khác nhau, giữ chúng riêng có thể giúp tránh tải trường thừa. Ngược lại, nếu một system luôn dùng `x` và `vx` cùng nhau, bố trí theo chunk/AoSoA có thể đáng thử. Quyết định phải dựa trên những consumer và thao tác cụ thể.

## 10. Temporal locality không đồng nghĩa cache mọi thứ

Có ba hình thức tái sử dụng dễ bị nhầm:

1. **CPU cache:** phần cứng tự giữ các cache line được truy cập. Chương trình thường không trực tiếp quyết định chính xác dòng nào còn trong cache.
2. **Tái sử dụng giá trị trong thuật toán:** giữ kết quả trung gian, accumulator hoặc block và dùng lại ngay thay vì tính/đọc lại.
3. **Application cache:** dùng `Map`, cache phân tán hoặc dữ liệu dẫn xuất để tránh một lần tính toán/I/O trong tương lai. Cache ứng dụng có quy tắc version, TTL, giới hạn dung lượng và invalidation.

Ba hình thức đều liên quan tới nguyên tắc **tái sử dụng**, nhưng vận hành ở những tầng khác nhau. Một `Map` lớn có thể tiết kiệm lượt gọi database nhưng lại làm working set CPU lớn hơn; không thể đồng nhất “cache hit của ứng dụng” với “CPU cache hit”.

### Ví dụ dữ liệu dẫn xuất có phiên bản

```ts
type CatalogSnapshot = Readonly<{
  version: number;
  pricesBySku: ReadonlyMap<string, number>;
}>;

type QuoteCacheEntry = Readonly<{
  version: number;
  valueMinor: number;
}>;

class QuoteLookup {
  private readonly cache = new Map<string, QuoteCacheEntry>();

  getPrice(snapshot: CatalogSnapshot, sku: string): number | null {
    const previous = this.cache.get(sku);
    if (previous !== undefined &&
        previous.version === snapshot.version) {
      return previous.valueMinor;
    }

    const price = snapshot.pricesBySku.get(sku);
    if (price === undefined) {
      this.cache.delete(sku);
      return null;
    }
    this.cache.set(sku, {
      version: snapshot.version,
      valueMinor: price,
    });
    return price;
  }
}
```

Ví dụ nêu rõ phiên bản snapshot để tránh dùng giá từ phiên bản cũ, nhưng **chưa phải cache production**: không giới hạn số SKU, chưa có chính sách thu hồi, không bảo đảm snapshot không bị sửa, và cần thiết kế version theo nguồn sự thật. Hơn nữa, nếu `pricesBySku.get` vốn là lookup RAM rất rẻ, thêm một cache `Map` thứ hai có thể **chậm hơn và tốn bộ nhớ hơn**; không có lý do sử dụng nếu chưa xác định tác vụ đắt cần tránh.

Trong sản phẩm, cache hợp lý khi việc tái sử dụng **bù được** chi phí lưu giữ, kiểm tra phiên bản, invalidation và nguy cơ stale data. Có những workload mà giải pháp tốt nhất là **không thêm cache ở ứng dụng**.

## 11. ECS và xử lý theo lô: locality theo system

Trong **Entity Component System (ECS)**, các thực thể được nhận diện bằng ID; dữ liệu hành vi nằm trong component như `Position`, `Velocity`, `Health` và `Sprite`. Các system thường cần các tập component khác nhau.

```text
Movement system:
  đọc Position, Velocity
  ghi Position

Damage system:
  đọc Health, IncomingDamage
  ghi Health

Render system:
  đọc Position, Sprite
  tạo lệnh vẽ
```

Để tăng locality, ta có thể tổ chức dữ liệu theo **nhóm component thường được truy cập cùng nhau**, rồi duyệt entity tương thích theo chunk. Movement system có thể quét Position/Velocity liên tục thay vì theo con trỏ đến một object lớn chứa cả logic, UI, âm thanh và dữ liệu khác.

**Spatial locality:** dữ liệu của các entity được xử lý liên tiếp có thể nằm trong vùng bộ nhớ gần nhau.

**Temporal locality:** nếu hai system cùng cần Position và chạy liên tiếp trên cùng một chunk, các dòng cache của Position **có thể** còn được dùng lại. Nhưng điều này không được bảo đảm: system trung gian, working set, scheduler và đa luồng có thể thay thế dữ liệu. Đổi thứ tự system cũng phải tôn trọng phụ thuộc đọc/ghi và tính đúng đắn của frame.

### Đánh đổi với bảng tra ID và thay đổi archetype

Một layout ECS dày đặc có thể cần mapping `entityId → offset`. Khi thêm/xóa component hoặc di chuyển entity giữa archetype, mapping phải được bảo trì. Nếu dùng **swap-and-remove**, entity chuyển vào vị trí trống khiến index của nó thay đổi; không cập nhật mapping sẽ gây đọc nhầm. Tối ưu locality không thể đánh đổi bất biến dữ liệu.

Khi xử lý theo lô, cần chọn batch size theo workload: batch quá nhỏ làm overhead điều phối lớn; batch quá lớn có thể vượt working set mục tiêu hoặc gây độ trễ giữa các tác vụ. Batching giúp **tổ chức mẫu truy cập**, nhưng chỉ số hiệu năng phải được đo trên kích thước dữ liệu và phần cứng thực.

## 12. Khi locality xung đột với độ phức tạp thuật toán

Một bài toán có thể giải bằng hai cách:

- **Quét mảng liên tục** để tìm một phần tử theo ID: spatial locality tốt, nhưng chi phí tìm kiếm có thể gần `O(n)`.
- **Hash map theo ID:** kỳ vọng tìm gần `O(1)`, nhưng truy cập bảng băm và object có thể phân tán hơn trong bộ nhớ.

Nếu hệ thống phải tìm một ID trong tập một triệu bản ghi hàng nghìn lần mỗi giây, việc dùng chỉ mục có thể tạo lợi ích lớn hơn nhiều so với chỉ cải thiện locality của một lượt quét tuyến tính.

Ngược lại, nếu mọi tác vụ cần **tổng hợp toàn bộ** một triệu phần tử, chỉ mục theo ID có thể tốn bộ nhớ và chi phí ghi mà không giúp phép quét.

| Workload | Ưu tiên cân nhắc trước | Vai trò của locality |
|---|---|---|
| Tra cứu từng ID | Thuật toán/chỉ mục theo khóa | Giảm cache miss của đường lookup nếu còn là hotspot |
| Quét toàn bộ một trường số | Layout theo cột, vòng lặp liên tiếp | Spatial locality và băng thông |
| Tính nhiều phép toán trên cùng block | Blocking, batching, tái sử dụng trung gian | Temporal + spatial locality |
| Truy vấn khoảng có thứ tự | Cấu trúc có thứ tự/index phù hợp | Duyệt lá/trang liên tục |
| Cập nhật liên tục | Chi phí ghi, đồng bộ, index maintenance | Giảm write amplification và false sharing khi phù hợp |
| Đọc dữ liệu từ database/mạng | Số request, query plan, byte truyền | Locality CPU ở ứng dụng có thể không phải nút thắt chính |

Nguyên tắc là **chọn đúng thuật toán và hợp đồng dữ liệu trước**, sau đó tối ưu bố trí và thứ tự truy cập của phần còn chiếm chi phí lớn.

## 13. Đồng thời, ghi bộ nhớ và false sharing

Locality khi **đọc** không đủ để mô tả hiệu năng khi có nhiều core **ghi**. Cache của các core phải tuân thủ cơ chế nhất quán bộ nhớ. Hai worker có thể sửa hai biến logic khác nhau nhưng dữ liệu của chúng nằm trên cùng một cache line: đây là tình huống **false sharing**.

```text
Cache line giả định:
+----------------+----------------+
| counter của A  | counter của B  |
+----------------+----------------+

Worker A: liên tục ghi counter A
Worker B: liên tục ghi counter B
```

Dù hai worker không ghi cùng biến, cache line có thể phải chuyển quyền sở hữu giữa các core, tăng chi phí đồng bộ. Một layout gom dữ liệu thật sát nhau có thể **tốt cho scan trên một core nhưng không tốt cho cập nhật song song**.

Những lựa chọn thường cần thử:

- Mỗi worker tích lũy kết quả **cục bộ**, sau đó reduce/kết hợp ở cuối.
- Phân vùng dữ liệu theo quyền ghi, hạn chế nhiều worker cùng sửa một vùng.
- Khi có bằng chứng false sharing, cân nhắc padding/alignment hoặc đổi vị trí bộ đếm.
- Dùng atomic/lock khi cần bảo đảm dữ liệu, nhưng đo contention của chúng.
- Xác định rõ snapshot, thứ tự thao tác và bất biến khi system ECS chạy đồng thời.

Không được suy ra rằng “hai biến gần nhau thì chắc chắn false sharing”. Cần biết **vị trí vật lý, mẫu ghi, cache line, số thread và máy thực**. Ngược lại, thêm padding ở khắp nơi có thể làm tăng memory footprint và giảm spatial locality cho việc đọc.

## 14. Benchmark locality: kiểm tra giả thuyết thay vì đoán

Từ mô hình trên, có thể hình thành một giả thuyết cụ thể:

> Với cùng dãy số và cùng số phép cộng, thứ tự truy cập theo chỉ số liên tục có thể nhanh hơn thứ tự nhảy xa khi working set đủ lớn, vì có cơ hội tận dụng cache line/prefetch tốt hơn.

Ta có thể đo `sumInOrder` ở mục 4 với hai mảng chỉ số. Ví dụ tiếp theo dùng Node.js và TypeScript sau khi đã khai báo `values`, `linearOrder`, `jumpingOrder`. Mã chỉ minh họa phương pháp, **không tạo số đo trong bài học này**.

```ts
import { performance } from "node:perf_hooks";

const STEPS_PER_SAMPLE = 10;
const PAIRS = 24;
const linear = () => sumInOrder(values, linearOrder);
const scattered = () => sumInOrder(values, jumpingOrder);

const expected = linear();
if (scattered() !== expected) {
  throw new Error("Đầu ra khác nhau; không được so sánh tốc độ");
}

let checksum = 0;
for (let i = 0; i < 10; i++) {
  checksum += linear();
  checksum += scattered();
}

function measureMs(run: () => number): number {
  const begin = performance.now();
  for (let i = 0; i < STEPS_PER_SAMPLE; i++) {
    checksum += run();
  }
  return (performance.now() - begin) / STEPS_PER_SAMPLE;
}

const linearTimes: number[] = [];
const scatteredTimes: number[] = [];
for (let pair = 0; pair < PAIRS; pair++) {
  if (pair % 2 === 0) {
    linearTimes.push(measureMs(linear));
    scatteredTimes.push(measureMs(scattered));
  } else {
    scatteredTimes.push(measureMs(scattered));
    linearTimes.push(measureMs(linear));
  }
}

function median(samples: ReadonlyArray<number>): number {
  if (samples.length === 0) throw new Error("Thiếu số đo");
  const xs = [...samples].sort((a, b) => a - b);
  const middle = Math.floor(xs.length / 2);
  return xs.length % 2 === 1
    ? xs[middle]
    : (xs[middle - 1] + xs[middle]) / 2;
}

console.log({
  linearMedianMs: median(linearTimes),
  scatteredMedianMs: median(scatteredTimes),
  checksum,
});
```

### Những gì benchmark này chưa bảo đảm

1. **Kích thước thử cố định** có thể nằm trong cache trên máy này nhưng vượt cache trên máy khác. Thử nhiều `n` trong phạm vi bộ nhớ cho phép.
2. **Mảng chỉ số là overhead chung** cho cả hai cách, nhưng không giống trường hợp truy cập trực tiếp bằng chỉ số vòng lặp. Mục tiêu ở đây là cô lập tương đối ảnh hưởng của *thứ tự chỉ số*, không thay thế benchmark end-to-end.
3. **Warm-up JIT** không bảo đảm engine đã đạt trạng thái tối ưu; có thể xảy ra deoptimization, GC hoặc thay đổi xung nhịp.
4. **Số đo lặp trong cùng process** không hoàn toàn độc lập; cần thêm các run độc lập, lặp ở nhiều thời điểm, kiểm soát tác vụ nền.
5. **Chênh lệch nhỏ có thể là nhiễu.** Không kết luận từ một con số median; cần xem phân bố, p95/p99 khi có ý nghĩa và biến thiên giữa run.
6. **Đo đúng mục tiêu sản phẩm.** Nếu sản phẩm chủ yếu đợi database hoặc mạng, cải thiện vòng lặp quét có thể không làm thay đổi đáng kể latency tổng.
7. **Có thể đo bằng profiler/hardware counters** nếu môi trường hỗ trợ, nhưng phải giải thích các counter và điều kiện đo, không biến chỉ số cache miss thành kết luận duy nhất.

Không được làm phép benchmark mất tính đúng đắn: nếu một biến thể xử lý ít phần tử hơn, thay đổi độ chính xác hoặc bỏ qua điều kiện nghiệp vụ, kết quả nhanh hơn không phải tối ưu tương đương.

## 15. Quy trình cải thiện locality trong dự án thật

1. **Xác định SLO và hotspot.** Đo latency/throughput tổng thể, profile phần CPU/bộ nhớ tốn thời gian. Không tối ưu phần chưa gây vấn đề.
2. **Ghi mẫu truy cập.** Hàm đọc những trường nào, theo ID hay tuần tự, quét bao nhiêu lần, mỗi lần dùng lại sau bao lâu?
3. **Ước lượng working set.** Tính byte của các cột/buffer thực sự dùng, dữ liệu trung gian, chỉ mục và kết quả.
4. **Đặt giả thuyết riêng.** Ví dụ “lọc chỉ một trường trong một triệu bản ghi có thể hưởng lợi từ SoA” hoặc “chuyển vị theo tile có thể giảm truy cập bộ nhớ không thuận lợi”.
5. **Bảo toàn hợp đồng.** Bảo đảm kết quả, thứ tự, precision, quyền sở hữu, quan hệ ID/offset và đồng thời vẫn đúng.
6. **Tạo baseline đại diện.** Kích thước tập dữ liệu, phân bố, tỷ lệ đọc/ghi và số worker cần gần ứng dụng thực.
7. **Thay đúng một cơ chế chính.** Thứ tự vòng lặp, layout, tiling hay batching; tránh thay tất cả đồng thời khiến không biết nguyên nhân.
8. **Đo và kiểm chứng.** Chạy nhiều lần, so sánh cả tạo/chuyển đổi dữ liệu, GC, memory footprint, p95/p99, latency end-to-end.
9. **Ghi lại đánh đổi.** Cải thiện scan nhưng tăng chi phí ghi và duy trì index? Giảm CPU nhưng tăng độ trễ do batching? Làm rõ.
10. **Chỉ triển khai khi đủ lợi ích.** Theo dõi kết quả ở workload thật; chuẩn bị rollback nếu đặc tính dữ liệu thay đổi.

### Chọn kỹ thuật theo cơ chế muốn cải thiện

| Triệu chứng đo được | Kỹ thuật đáng thử | Nguy cơ phải cân nhắc |
|---|---|---|
| Quét nhiều trường không dùng trong record | SoA, tách hot/cold | Chi phí chuyển đổi và lấy đầy đủ một record |
| Truy cập ma trận với stride lớn | Đổi thứ tự vòng lặp, tiling | Phụ thuộc dữ liệu, số thực, overhead tile |
| Đọc lại cùng block sau rất nhiều công việc khác | Làm việc theo block, đổi lịch xử lý | Đúng thứ tự nghiệp vụ và phụ thuộc giữa tác vụ |
| Lookup một ID bằng quét tuyến tính | Hash/index theo khóa | Bộ nhớ index và chi phí duy trì khi ghi |
| Cùng một phép quét chạy nhiều lần độc lập | Batch/fuse khi ngữ nghĩa cho phép | Nhánh phức tạp, không còn vector hóa |
| Nhiều core cập nhật sát nhau | Local accumulator, phân vùng ghi | Chi phí reduce, memory footprint |
| Dữ liệu ít thay đổi và tính toán dẫn xuất rất đắt | Cache theo version | TTL, stale data, invalidation, giới hạn bộ nhớ |

**Ghi nhớ:** locality của **một** vòng lặp tốt lên không đủ chứng minh toàn hệ thống nhanh hơn. Cần tính cả ghi, cấp phát, serialize, cache invalidation, công việc chuyển đổi và thời gian I/O.

## 16. Nhầm lẫn phổ biến

**“Spatial locality chỉ có ở array.”** Sai. Mọi mẫu đọc các địa chỉ gần nhau đều có thể thể hiện spatial locality; tính liên tục của typed array chỉ giúp cơ chế ấy dễ hình dung và kiểm soát hơn.

**“Dữ liệu nằm sát nhau nghĩa là temporal locality tốt.”** Không. Temporal locality phụ thuộc **khi nào địa chỉ cũ được dùng lại**; hai phần tử nằm gần nhau nhưng chỉ đọc một lần chủ yếu thể hiện spatial locality.

**“Dùng `Map` là cache nên tự động nhanh hơn.”** Không. `Map` có chi phí cấp phát và lookup; một cache ở ứng dụng còn cần version/invalidation. Nó khác với CPU cache.

**“Mọi cache miss đều tốn một khoảng thời gian cố định.”** Không. Độ trễ phụ thuộc tầng nhớ, prefetch, memory-level parallelism, hệ thống và loại truy cập. Có thể có nhiều miss được xử lý chồng lấp.

**“SoA luôn nhanh hơn AoS.”** Không. Cần xét số trường dùng cùng nhau, kích thước, chuyển đổi, thao tác ghi/xóa, runtime và workload.

**“Tiling lớn nhất sẽ giữ dữ liệu trong cache tốt nhất.”** Không. Tile quá lớn có thể vượt working set phù hợp, quá nhỏ lại tăng overhead; phải đo.

**“Có typed array thì CPU sẽ chạy SIMD.”** Không. Vector hóa phụ thuộc compiler/JIT và phép toán. Locality thuận lợi không đồng nghĩa tự phát sinh SIMD.

**“False sharing là hai thread sửa cùng biến.”** Không. Đó là tranh chấp thật trên cùng biến; false sharing nói tới những vị trí logic **khác nhau** nhưng cùng một cache line.

**“Benchmark một lần là chứng minh thiết kế.”** Không. Phải đo trên workload đại diện, kiểm soát nhiễu, xác thực kết quả và so sánh end-to-end.

## 17. Bài tập và tình huống áp dụng

### Tình huống A — Quét một trường trên một triệu bản ghi

Một hệ có một triệu object gồm `id`, `name`, `temperature`, `timestamp` và `metadata`. Một tác vụ chạy mỗi giây chỉ cần trung bình `temperature`. Bạn sẽ xem xét spatial locality như thế nào?

> **Gợi ý:** Đánh giá biểu diễn theo cột cho temperature, hoặc một snapshot numeric riêng nếu nguồn hiện có là AoS. Đo chi phí xây/sync snapshot so với số lần quét; không quên độ chính xác và tính mới dữ liệu.

### Tình huống B — Ma trận duyệt theo cột

Ma trận `Float64Array` được lưu row-major. Một hàm có vòng lặp ngoài theo cột, vòng lặp trong theo hàng, liên tục đọc `matrix[row * n + col]`. Bạn có thể thay đổi gì?

> **Gợi ý:** Nếu các phép toán độc lập và kết quả cho phép, thử đảo thứ tự vòng lặp để đọc theo hàng, hoặc chia tile. Đảm bảo không thay đổi thứ tự cần thiết của phép toán không giao hoán hoặc sai số vượt giới hạn. Đo theo nhiều kích thước.

### Tình huống C — Nhiều consumer cùng đọc một batch

Một batch cảm biến được duyệt ba lần: tính tổng, tạo cảnh báo và dựng điểm biểu đồ. Nhóm phát triển muốn gộp tất cả thành một vòng lặp. Điều này cải thiện temporal locality trong mọi trường hợp?

> **Gợi ý:** Có thể tăng tái sử dụng dữ liệu còn nóng và giảm số lượt quét. Nhưng cần xét phụ thuộc giữa các bước, nhánh điều kiện, vector hóa, bộ nhớ trung gian và chi phí phát triển. Viết benchmark cùng hợp đồng đầu ra.

### Tình huống D — Tăng thread làm chậm hơn

Hai worker tăng hai bộ đếm khác nhau trong một buffer. Chạy song song chậm hơn chạy một worker. Đây có chắc là lỗi của temporal locality?

> **Gợi ý:** Chưa đủ dữ kiện. Xem contention, false sharing, cache coherence, scheduling và overhead phân công. Đo với bộ đếm riêng theo worker, reduce cuối hoặc padding có kiểm soát; không khẳng định nguyên nhân trước khi đo.

### Tình huống E — Cache ứng dụng quá lớn

Service giữ một `Map` hàng triệu kết quả “để tận dụng cache”, nhưng RAM và GC tăng, còn CPU time không giảm. Vì sao?

> **Gợi ý:** Cache ứng dụng không đồng nghĩa CPU cache; có thể hit rate thấp, chi phí lookup lớn, dữ liệu dẫn xuất rẻ hoặc stale/invalidation đắt. Đo hit rate, working set, allocation, GC, RAM và thời gian tính toán được tiết kiệm trước khi giữ cache.

### Tình huống F — ECS xóa entity

ECS lưu Position và Velocity theo các cột dày đặc, có ánh xạ `entityId → offset`. Khi xóa một entity bằng swap-and-remove, system bắt đầu đọc nhầm Position của entity khác. Cải thiện locality đã gây lỗi gì?

> **Gợi ý:** Phần tử cuối bị chuyển vào vị trí xóa nhưng ánh xạ ID/offset không được cập nhật, hoặc các cột không được hoán đổi đồng bộ. Đảm bảo bất biến dữ liệu và kiểm thử thêm/xóa/di chuyển entity trước khi kết luận layout tối ưu.

## Kết luận

**Tính cục bộ theo không gian** mô tả việc truy cập những vị trí gần nhau; **tính cục bộ theo thời gian** mô tả việc tái sử dụng dữ liệu sau một khoảng ngắn. Cả hai giúp giải thích vì sao **thứ tự duyệt, layout, working set, blocking, batching và cách phân công system** có thể ảnh hưởng tới cache và băng thông bộ nhớ. Chúng thường kết hợp: xử lý liên tục một block và dùng lại block trước khi chuyển sang block tiếp theo.

Trong DOP, hãy biểu diễn hợp đồng dữ liệu rõ, tách xử lý khỏi I/O và quản lý mutation theo quyền sở hữu; từ đó có thể thay đổi layout hoặc thứ tự xử lý mà vẫn kiểm chứng tính đúng. Trong DOD, hãy chọn AoS, SoA, ECS, tiling hay chỉ mục từ **mẫu truy cập thực tế**. **Locality là một mô hình hữu ích để xây giả thuyết, không phải bảo đảm hiệu năng**: đo đúng workload, kiểm tra kết quả và tính mọi chi phí chuyển đổi, ghi, đồng bộ, GC và I/O trước khi quyết định tối ưu.
