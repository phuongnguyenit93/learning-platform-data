# Quét liên tiếp thay vì truy cập ngẫu nhiên khi bài toán cho phép

## Mục tiêu học tập

Sau bài học này, bạn có thể:

1. Giải thích **tính cục bộ theo không gian** (*spatial locality*) và **theo thời gian** (*temporal locality*), cách cache line, hardware prefetch và TLB ảnh hưởng đến truy cập bộ nhớ.
2. Nhận biết các mẫu **quét liên tiếp**, **truy cập theo bước nhảy (stride)**, **truy cập ngẫu nhiên (random access)**, **gather/scatter** và **pointer chasing**; phân biệt chi phí thuật toán với chi phí thực thi trên phần cứng.
3. Biết **khi nào được phép thay đổi thứ tự truy cập** mà vẫn giữ nguyên hợp đồng nghiệp vụ, thứ tự đầu ra, khả năng tái hiện và ngữ nghĩa xử lý lỗi.
4. So sánh cách duyệt **row-major/column-major**, AoS/SoA, typed array, lọc từng record và xử lý theo lô/chunk để tận dụng dữ liệu được nạp vào cache.
5. Viết ví dụ TypeScript thực hiện phép tính tuần tự, duyệt bằng permutation, sắp xếp truy cập để tăng locality và **khôi phục thứ tự kết quả**.
6. Phân tích trường hợp **truy cập ngẫu nhiên là lựa chọn đúng**: tra khóa thưa, graph traversal, truy cập điểm, ràng buộc thứ tự hoặc dữ liệu vượt RAM.
7. Thiết kế phép đo công bằng về latency, throughput, cache/memory behavior, GC, chi phí chuẩn bị và tính đúng, thay vì mặc định rằng quét liên tiếp luôn nhanh hơn.

---

## 1. Câu hỏi trọng tâm: CPU sẽ đọc những địa chỉ nào, theo thứ tự nào?

Giả sử hệ thống phân tích đơn hàng cần tính tổng một triệu giá trị số. Cùng một tập dữ liệu, bạn có thể duyệt từ phần tử đầu đến cuối, hoặc đọc các phần tử theo một danh sách chỉ số được xáo trộn.

Về mặt toán học, cả hai có thể cần \(N\) phép cộng, tức là cùng độ phức tạp \(O(N)\). Nhưng máy tính không thực hiện các phép cộng một cách trừu tượng: **CPU phải mang dữ liệu tới nơi tính toán**. Khi dữ liệu liên tiếp, phần cứng thường có nhiều cơ hội đọc theo khối và dự đoán địa chỉ tiếp theo. Với những địa chỉ ngẫu nhiên, cache và bộ tiền nạp có thể kém hiệu quả hơn.

Trong **Data-Oriented Programming (DOP)**, dữ liệu được mô tả bằng hợp đồng rõ ràng và xử lý bằng các phép biến đổi tường minh. Khi quan tâm hiệu năng, câu hỏi tiếp theo của **Data-Oriented Design (DOD)** là:

> “Phép xử lý nào được thực hiện nhiều nhất, và nó có thể đọc các giá trị cần thiết theo một đường truy cập đơn giản, liên tiếp hơn mà **không thay đổi kết quả đúng** hay không?”

Cụm từ **“khi bài toán cho phép”** quan trọng không kém cụm từ “quét liên tiếp”. Một thuật toán tìm đường phải đi theo các cạnh của graph; một API tra một SKU trong hàng triệu sản phẩm không nên quét toàn bộ chỉ để có truy cập tuần tự. Thứ tự của phép tính có thể mang ngữ nghĩa nghiệp vụ hoặc tác động đến sai số số thực.

### 1.1. Ví dụ tình huống thực tế

Một service có bốn tác vụ:

| Tác vụ | Mẫu truy cập tự nhiên | Điều cần ưu tiên |
|---|---|---|
| Tính tổng toàn bộ doanh thu ngày | Quét các dòng hoặc cột cần thiết | Projection, duyệt tuần tự, giảm lượt quét |
| Tra đúng một đơn hàng bằng ID | Truy cập theo khóa/chỉ mục | Không đọc hàng triệu đơn không liên quan |
| Chạy mô phỏng vị trí một triệu thực thể | Quét các thành phần số theo frame | SoA/typed array, chunk, reuse |
| Duyệt dependency từ một công việc | Theo cạnh của graph | Cấu trúc adjacency phù hợp, visited, tính đúng |

Bốn tác vụ đều xử lý dữ liệu nhưng cách bố trí tốt nhất có thể khác nhau. **Không tối ưu một kiểu truy cập bằng cách làm chậm hoặc sai một kiểu khác** nếu đó là đường sử dụng quan trọng.

## 2. Tính cục bộ là gì?

### 2.1. Tính cục bộ theo không gian — spatial locality

**Spatial locality** là xu hướng sau khi truy cập một địa chỉ, chương trình sẽ sớm truy cập những địa chỉ ở gần đó.

Ví dụ duyệt một typed array:

```typescript
function sumSequentialIntro(values: Float64Array): number {
  let sum = 0;

  for (let i = 0; i < values.length; i++) {
    sum += values[i];
  }

  return sum;
}
```

`Float64Array` chứa các phần tử 8 byte nối tiếp trong vùng dữ liệu của typed array. Khi CPU đọc `values[i]`, phần tử `values[i + 1]` thường nằm gần đó. Truy cập đều đặn như vậy có thể tận dụng cache line và prefetch tốt.

**Không có nghĩa** toàn bộ mảng được đưa vào L1 hoặc mọi lượt đọc là cache hit. Nếu mảng lớn hơn working set của cache, CPU vẫn cần mang dữ liệu mới từ những tầng xa.

### 2.2. Tính cục bộ theo thời gian — temporal locality

**Temporal locality** là khả năng một dữ liệu vừa được đọc sẽ được dùng lại trong thời gian ngắn.

Ví dụ một phép xử lý cần tính vài thuộc tính từ cùng record. Nếu đọc record một lần và dùng các trường liên quan ngay, dữ liệu có thể vẫn đang ở cache, thay vì phải đi lại qua tập lớn nhiều lần.

```typescript
type OrderMetric = Readonly<{
  quantity: number;
  unitPriceVnd: number;
  discountVnd: number;
}>;

function summarizeOrders(
  rows: ReadonlyArray<OrderMetric>
): Readonly<{ grossVnd: number; discountVnd: number }> {
  let grossVnd = 0;
  let discountVnd = 0;

  for (const row of rows) {
    grossVnd += row.quantity * row.unitPriceVnd;
    discountVnd += row.discountVnd;
  }

  return { grossVnd, discountVnd };
}
```

Đây là ví dụ về **gom phép xử lý trên một lần duyệt**. Vì không kiểm tra tràn số, nó chưa phải hàm tính tiền sản xuất; với tiền thật cần đơn vị, miền số và chính sách rounding chính xác.

### 2.3. Instruction locality

Ngoài cache dữ liệu, CPU còn có **instruction cache** và những tối ưu liên quan đường thực thi lặp lại. Một vòng lặp có mã đơn giản và đường nhánh dự đoán được có thể tận dụng tốt instruction locality.

Nhưng bài học này tập trung vào **đường đọc dữ liệu**: chọn các trường nào, ở những vị trí nào, và tái sử dụng ra sao.

## 3. Cache line, DRAM, TLB và prefetch liên quan thế nào?

Một mô hình khái niệm:

```mermaid
flowchart LR
    L["Vòng lặp CPU"] --> C1["L1 data cache"]
    C1 --> C2["L2 cache"]
    C2 --> C3["Last-level cache nếu có"]
    C3 --> D["DRAM / RAM"]
    L -.-> T["TLB<br/>dịch địa chỉ"]
    T -.-> C1
```

Bộ nhớ có nhiều tầng; CPU thường giữ những vùng dữ liệu đã dùng gần đây ở cache. Cache và TLB là hai vai trò khác nhau: cache dữ liệu giữ các byte cần đọc; **TLB giữ thông tin dịch địa chỉ ảo sang địa chỉ vật lý**.

### 3.1. Cache line và truy cập theo khối

Nhiều CPU thông dụng có **cache line 64 byte**. Con số này chỉ là giả định minh họa; kiến trúc khác có thể khác.

Với `Float64Array` có phần tử 8 byte, một vùng 64 byte có thể chứa:

\[
64/8=8\ \text{phần tử float64}.
\]

Nếu vòng lặp đọc `x[0], x[1], ..., x[7]`, các phần tử gần nhau có thể hưởng lợi từ cùng một line đang có trong cache. Nếu đọc `x[0], x[8], x[16], ...`, trong trường hợp line 64 byte, mỗi lượt sử dụng có thể chỉ dùng 8 byte trong mỗi line.

Điều đó **không tương đương** nói chắc chắn “stride 8 có cache miss rate 100%”: cache đã có dữ liệu, alignment, hardware prefetch và những phần tử được đọc lại đều ảnh hưởng kết quả.

### 3.2. Cache miss không tự động đồng nghĩa truy cập SSD

Một lần truy cập bị miss trong L1 có thể được phục vụ từ L2, LLC, cache của lõi khác hoặc RAM. **Page fault** và I/O lưu trữ là những cơ chế khác.

Với dữ liệu phân tán qua rất nhiều trang bộ nhớ, chương trình còn có thể chịu **TLB miss**; khi đó phần cứng cần thêm công việc dịch địa chỉ. Không nên suy ra TLB miss từ một chỉ số latency đơn lẻ: cần quan sát counter/profiler thích hợp.

### 3.3. Hardware prefetch

**Hardware prefetcher** cố dự đoán các địa chỉ tiếp theo và nạp dữ liệu sớm. Một chuỗi địa chỉ tăng đều hoặc có stride ổn định thường dễ phát hiện hơn chuỗi địa chỉ phụ thuộc dữ liệu ngẫu nhiên.

Ví dụ:

```text
Sequential: 0, 1, 2, 3, 4, 5, 6, 7 ...
Stride 4:   0, 4, 8, 12, 16, 20 ...
Random:     8, 1, 7, 2, 0, 6, 3, 5 ...
```

Sequential không chỉ có **spatial locality** mà còn có mẫu **dễ dự đoán**. Một stride cố định cũng có thể được prefetch, dù dùng cache line kém hiệu quả khi khoảng cách lớn.

### 3.4. Latency và bandwidth không phải một

- **Latency:** thời gian đợi một yêu cầu nhớ phụ thuộc hoàn tất.
- **Bandwidth:** lượng byte có thể truyền trong một đơn vị thời gian khi hệ thống có nhiều yêu cầu và thực hiện liên tục.

Quét một vùng liên tiếp rất lớn thường có xu hướng chịu **giới hạn băng thông**. Đi theo một chuỗi con trỏ mà địa chỉ bước tiếp theo chỉ xuất hiện sau bước trước thường có nguy cơ **giới hạn bởi latency**.

Trong thực tế còn có compute-bound, lock-bound, database/network-bound. Trước khi thay bố cục dữ liệu, cần chắc chắn đường CPU/memory là nút thắt thực sự.

## 4. Nhận diện các mẫu truy cập trong một đoạn mã

| Mẫu | Ví dụ | Tác động dự kiến | Cần hỏi |
|---|---|---|---|
| **Sequential scan** | `for i = 0..N-1: a[i]` | Địa chỉ liên tiếp, tốt cho spatial locality | Có cần duyệt toàn bộ không? |
| **Fixed stride** | `a[i * stride]` | Địa chỉ đều nhưng có thể đọc thừa line | Stride lớn bao nhiêu byte? |
| **Random gather** | `a[indices[i]]` | Địa chỉ khó dự đoán, cache hit phụ thuộc working set | Có thể nhóm/sắp thứ tự không? |
| **Random scatter** | `output[indices[i]] = value` | Ghi rải rác, có thể tốn cache-line traffic | Có xung đột khi ghi một index? |
| **Pointer chasing** | `node = node.next` | Chuỗi load phụ thuộc | Có thể dùng index/adjacency liên tục không? |
| **Nested loop row-major** | `a[row * cols + col]` theo dòng | Thuận tiện cho ma trận row-major | Các phép toán có phụ thuộc thứ tự? |
| **Hash lookup** | `byId.get(id)` | Tra thưa thường tốt về tổng chi phí | Có bao nhiêu lookup? Index có sống lâu không? |

Hai điều dễ nhầm:

1. **Sequential scan không phải thuật toán tối ưu cho mọi truy vấn**: nếu chỉ cần một bản ghi, quét \(N\) phần tử lãng phí ngay cả khi cache-friendly.
2. **Độ phức tạp Big-O không quyết định hằng số thực thi**: cả hai phép duyệt \(O(N)\) vẫn có số cache miss, số vòng lặp, branch và allocation khác nhau.

## 5. Cụm từ “khi bài toán cho phép” là một hợp đồng bắt buộc

Chuyển từ random access sang sequential scan có thể làm khác **thứ tự quan sát được**. Trước khi tối ưu, phải xác định điều gì được phép thay đổi và điều gì không.

### 5.1. Những thao tác thường cho phép đổi thứ tự

- Đọc độc lập các phần tử để tạo kết quả **theo chính vị trí nguồn** rồi ghi về đúng vị trí.
- Tính những thống kê có phép kết hợp/giao hoán phù hợp **với kiểu số và yêu cầu chính xác đã nêu**.
- Đọc nhiều bản ghi theo ID, sắp xếp thao tác **đọc**, rồi khôi phục thứ tự trả kết quả như request.
- Xử lý nhiều đối tượng độc lập, không tạo side effect, khi mỗi đối tượng dùng snapshot giống nhau.

### 5.2. Những thao tác không được đảo tùy tiện

- Sự kiện phải thực thi theo trình tự thời gian.
- “First match wins” hoặc lựa chọn phần tử xuất hiện đầu tiên.
- Lệnh `set`, `delete` và `increment` trên cùng một đối tượng.
- Phép cộng floating-point cần **bitwise reproducibility**.
- Transaction cập nhật nhiều bước với thứ tự bất biến.
- Ghi log, gửi email, đặt hàng, ghi DB, trừ tồn kho — những side effect có ý nghĩa thứ tự.
- Phép xử lý phụ thuộc vào trạng thái tạo ra bởi phần tử trước.

Ví dụ:

```typescript
const commands = [
  { type: "set", value: 2 },
  { type: "multiply", value: 3 }
] as const;

let state = 1;

for (const command of commands) {
  if (command.type === "set") state = command.value;
  else state *= command.value;
}

console.log(state); // 6

// Đảo thứ tự: multiply trước, set sau -> 2.
```

Không thể nói “quét theo SKU để tăng locality” rồi đảo tùy tiện các command tác động tới cùng trạng thái. Chỉ tối ưu đổi thứ tự khi có **chứng minh về tính độc lập hoặc phép toán giao hoán**.

### 5.3. Kết quả giống nhau về toán học chưa chắc giống nhau về số thực

Phép cộng floating-point có thể không kết hợp:

\[
(a+b)+c\ne a+(b+c)
\]

ở độ chính xác hữu hạn.

```typescript
const a = 1e16;
const b = -1e16;
const c = 1;

console.log((a + b) + c); // 1
console.log(a + (b + c)); // 0 trong double thông thường
```

Trong ví dụ, việc đổi thứ tự cộng làm kết quả khác nhau. Nếu phần mềm xử lý tiền, dùng đơn vị tiền và kiểu số chính xác theo hợp đồng (ví dụ số nguyên an toàn, bigint hoặc decimal phù hợp); không dùng việc “các phép cộng giao hoán về toán học” làm lý do bỏ qua precision.

## 6. Thực hành 1: quét tuần tự và truy cập qua permutation

Ta dùng một `Float64Array` và một danh sách chỉ số `Uint32Array`.

### 6.1. Quét liên tiếp

```typescript
function sumSequential(values: Float64Array): number {
  let sum = 0;

  for (let i = 0; i < values.length; i++) {
    sum += values[i];
  }

  return sum;
}
```

### 6.2. Quét theo một permutation

```typescript
function sumInIndexOrder(
  values: Float64Array,
  order: Uint32Array
): number {
  let sum = 0;

  for (let k = 0; k < order.length; k++) {
    const index = order[k];

    if (index >= values.length) {
      throw new RangeError("Chỉ số vượt phạm vi dữ liệu");
    }

    sum += values[index];
  }

  return sum;
}
```

**Quan trọng:** để hai hàm đọc **cùng multiset các phần tử**, `order` phải là một **hoán vị (permutation)** của các chỉ số từ 0 đến \(N-1\) và có độ dài đúng \(N\). Nếu thiếu hoặc lặp index, hai phép tính không còn cùng nội dung. Với số thực, ngay cả permutation hợp lệ cũng có thể thay đổi sai số làm tròn.

### 6.3. Tạo permutation với Fisher–Yates

```typescript
function makeShuffledIndices(length: number): Uint32Array {
  if (
    !Number.isSafeInteger(length) ||
    length < 0 ||
    length > 0xffffffff
  ) {
    throw new Error("Độ dài không hợp lệ cho Uint32Array index");
  }

  const indices = new Uint32Array(length);

  for (let i = 0; i < length; i++) {
    indices[i] = i;
  }

  for (let i = length - 1; i > 0; i--) {
    const j = Math.floor(Math.random() * (i + 1));
    const tmp = indices[i];
    indices[i] = indices[j];
    indices[j] = tmp;
  }

  return indices;
}
```

`Math.random()` phù hợp cho thí nghiệm minh họa nhưng không dùng làm bộ sinh số ngẫu nhiên an toàn mật mã. Để benchmark có thể lặp lại chính xác, hãy dùng seed và bộ sinh số giả ngẫu nhiên có đặc tính đã biết hoặc tạo hoán vị trước rồi dùng lại cho cả hai phương án.

### 6.4. Kiểm tra kết quả trên dữ liệu nhỏ

```typescript
const values = new Float64Array([10, 20, 30, 40]);

const order = new Uint32Array([2, 0, 3, 1]);

console.log(sumSequential(values));           // 100
console.log(sumInIndexOrder(values, order));   // 100
```

Với dữ liệu nhỏ và giá trị nguyên biểu diễn chính xác, cả hai trả 100. Với tập số thực lớn, cần kiểm tra sai số theo hợp đồng, không mặc định hai kết quả giống từng bit.

### 6.5. Ba chi phí cùng tồn tại

`sumSequential` đọc tuần tự một cột số. `sumInIndexOrder`:

1. Đọc thêm một phần tử từ mảng `order`.
2. Xác định vị trí tiếp theo trong `values`.
3. Thực hiện truy cập dữ liệu có thể không tuần tự.

Do vậy chênh lệch thời gian không chỉ do cache: còn có **lượt đọc index, kiểm tra biên và đường thực thi khác**. Nếu cần nghiên cứu riêng locality, nên dùng các biến thể được kiểm soát và profiler phần cứng; trong ứng dụng, chỉ cần kết luận phương án nào **tốt hơn cho workload thật**.

## 7. Định lượng cache line và working set

Giả sử:

- Cache line 64 byte.
- `Float64Array` có 8 byte/phần tử.
- Tập dữ liệu có \(N=1.000.000\) số.

Payload mảng:

\[
M = 1.000.000\times8
  =8.000.000\text{ byte}
  =8\text{ MB theo hệ thập phân}.
\]

Về mặt lý thuyết, một line 64 byte chứa **8 giá trị float64** nếu vùng đọc nằm đúng trong line. Một lượt quét tuần tự dùng nhiều byte liên tiếp trong line, trong khi truy cập cách 8 phần tử có thể chỉ dùng 1/8 payload của line mỗi lượt nếu line chưa nằm trong cache.

### 7.1. Cache line utilization không phải cache miss rate

Có hai khái niệm khác nhau:

- **Cache line utilization:** bao nhiêu byte trong line được phép xử lý thực sự sử dụng.
- **Cache miss rate:** tỷ lệ truy cập gây miss theo một tầng cache cụ thể.

Ngay cả khi một lượt chỉ dùng 1/8 payload, các line có thể đã nằm ở cache gần từ lượt trước, hoặc prefetcher có thể chuẩn bị line sớm. Không được gọi con số **12,5% sử dụng payload** là “87,5% cache miss”.

### 7.2. Mảng index cũng dùng bộ nhớ

Nếu một hoán vị của một triệu phần tử dùng `Uint32Array`, riêng `order` có payload:

\[
M_{\text{indices}} = 1.000.000\times4
=4\text{ MB}.
\]

Tổng hai vùng số là khoảng 12 MB thập phân, chưa tính buffer metadata và runtime. Truy cập bằng hoán vị có thể tốn thêm bandwidth cho `order`; muốn tính peak memory của benchmark phải kể cả dữ liệu gốc và các hoán vị, kết quả tạm.

### 7.3. Working set thay đổi kết quả

Nếu chỉ có 100 số, cả mảng và index có thể nằm trong cache; chênh lệch do cache miss có thể rất nhỏ hoặc chìm trong overhead vòng lặp.

Nếu mảng lớn hơn cache và cách truy cập gần ngẫu nhiên, một số line được đưa vào có thể bị đẩy ra trước khi tái sử dụng. Truy cập tuần tự thường dễ đạt throughput ổn định hơn. Nhưng muốn xác định giới hạn là **bandwidth, latency hay TLB**, hãy đo trên CPU thật.

## 8. Thực hành 2: thứ tự duyệt ma trận row-major

Một ma trận \(R\times C\) có thể lưu trong một typed array theo **row-major layout**:

\[
\operatorname{offset}(r,c)=r\times C+c.
\]

Hai phép xử lý đều có thể tính đúng cùng giá trị ở từng ô, nhưng thứ tự địa chỉ đọc/ghi khác nhau.

### 8.1. Kiểm tra kích thước ma trận

```typescript
function validateMatrix(
  input: Float64Array,
  rows: number,
  cols: number,
  factor: number
): void {
  if (
    !Number.isSafeInteger(rows) ||
    !Number.isSafeInteger(cols) ||
    rows < 0 ||
    cols < 0 ||
    !Number.isSafeInteger(rows * cols) ||
    rows * cols !== input.length ||
    !Number.isFinite(factor)
  ) {
    throw new Error("Kích thước hoặc hệ số không hợp lệ");
  }
}
```

Ở đây phép nhân với `factor` vẫn có thể tràn thành `Infinity` nếu phần tử đầu vào quá lớn; ví dụ tập trung vào **thứ tự truy cập**, còn hệ thống cần đảm bảo phạm vi dữ liệu trước khi tính.

### 8.2. Duyệt theo dòng — liên tiếp

```typescript
function scaleRowFirst(
  input: Float64Array,
  rows: number,
  cols: number,
  factor: number
): Float64Array {
  validateMatrix(input, rows, cols, factor);

  const output = new Float64Array(input.length);

  for (let row = 0; row < rows; row++) {
    const base = row * cols;

    for (let col = 0; col < cols; col++) {
      const i = base + col;
      output[i] = input[i] * factor;
    }
  }

  return output;
}
```

Địa chỉ truy cập đi theo dãy `0, 1, 2, ..., R*C-1`. Mỗi lần đọc và ghi kế tiếp chạm phần tử liền kề. Kiểu truy cập này thường thuận lợi cho cache line và prefetch.

### 8.3. Duyệt theo cột — stride

```typescript
function scaleColumnFirst(
  input: Float64Array,
  rows: number,
  cols: number,
  factor: number
): Float64Array {
  validateMatrix(input, rows, cols, factor);

  const output = new Float64Array(input.length);

  for (let col = 0; col < cols; col++) {
    for (let row = 0; row < rows; row++) {
      const i = row * cols + col;
      output[i] = input[i] * factor;
    }
  }

  return output;
}
```

Cùng mỗi ô được **nhân đúng một lần** và ghi về đúng địa chỉ trong mảng kết quả. Đây là phép biến đổi **độc lập theo ô**, nên việc đổi thứ tự không đổi công thức của từng ô. Khi `cols` lớn, vòng lặp bên trong nhảy qua một bước dài `cols * 8` byte giữa các phần tử.

```typescript
const matrix = new Float64Array([
  1, 2, 3,
  4, 5, 6
]);

const byRow = scaleRowFirst(matrix, 2, 3, 2);
const byColumn = scaleColumnFirst(matrix, 2, 3, 2);

console.log(Array.from(byRow));    // [2, 4, 6, 8, 10, 12]
console.log(Array.from(byColumn)); // [2, 4, 6, 8, 10, 12]
```

**Vì sao chọn phép nhân theo ô mà không chọn tổng?** Tổng floating-point chịu ảnh hưởng của thứ tự cộng; phép nhân riêng từng ô với cùng một hệ số và cùng dữ liệu đầu vào tránh vấn đề đổi thứ tự cộng. Nếu muốn tối ưu phép tổng, phải giữ yêu cầu tính xác định/sai số theo hợp đồng.

### 8.4. Nếu dữ liệu lưu theo column-major?

Không phải mọi ma trận đều là row-major. Với **column-major layout**:

\[
\operatorname{offset}(r,c)=c\times R+r.
\]

Lúc này duyệt theo cột mới có thể là cách truy cập liên tiếp. Do đó đừng áp dụng công thức “vòng lặp theo dòng luôn tốt” mà không biết **bố cục bộ nhớ thực**.

## 9. Thực hành 3: gom truy cập theo vị trí nhưng khôi phục thứ tự kết quả

Một API nhận danh sách các vị trí cần đọc từ một bảng giá trị, ví dụ:

```text
Request indices: [8, 2, 7, 2, 4]
Expected output: [value[8], value[2], value[7], value[2], value[4]]
```

Thứ tự kết quả **phải trùng thứ tự request**, và vị trí `2` xuất hiện hai lần phải được trả hai lần. Nhưng nếu chỉ là **phép đọc thuần trên snapshot ổn định**, hệ thống có thể đọc theo thứ tự vị trí tăng dần để cải thiện locality rồi ghi kết quả về vị trí ban đầu.

### 9.1. Phiên bản trực tiếp: gather theo thứ tự input

```typescript
function gatherDirect(
  values: Float64Array,
  indices: ReadonlyArray<number>
): Float64Array {
  const output = new Float64Array(indices.length);

  for (let i = 0; i < indices.length; i++) {
    const index = indices[i];

    if (
      !Number.isSafeInteger(index) ||
      index < 0 ||
      index >= values.length
    ) {
      throw new RangeError("Index không hợp lệ");
    }

    output[i] = values[index];
  }

  return output;
}
```

### 9.2. Phiên bản nhóm theo vị trí — sort/gather/scatter

```typescript
type ReadRequest = Readonly<{
  outputPosition: number;
  sourceIndex: number;
}>;

function gatherSorted(
  values: Float64Array,
  indices: ReadonlyArray<number>
): Float64Array {
  const requests: ReadRequest[] = [];

  for (let i = 0; i < indices.length; i++) {
    const index = indices[i];

    if (
      !Number.isSafeInteger(index) ||
      index < 0 ||
      index >= values.length
    ) {
      throw new RangeError("Index không hợp lệ");
    }

    requests.push({
      outputPosition: i,
      sourceIndex: index
    });
  }

  requests.sort(
    (a, b) => a.sourceIndex - b.sourceIndex
  );

  const output = new Float64Array(indices.length);

  for (const request of requests) {
    // Nguồn đọc tăng dần theo vị trí; kết quả vẫn theo request.
    output[request.outputPosition] =
      values[request.sourceIndex];
  }

  return output;
}
```

Ví dụ:

```typescript
const source = new Float64Array([
  100, 200, 300, 400, 500,
  600, 700, 800, 900
]);

const query = [8, 2, 7, 2, 4];

console.log(Array.from(gatherDirect(source, query)));
// [900, 300, 800, 300, 500]

console.log(Array.from(gatherSorted(source, query)));
// [900, 300, 800, 300, 500]
```

**Tại sao cần `outputPosition`?** Nếu chỉ sort các chỉ số rồi trả luôn kết quả đã sort, bạn đã đổi thứ tự response — một lỗi hợp đồng API. `outputPosition` ghi nhớ vị trí gốc để **scatter kết quả về đúng nơi**.

### 9.3. Đánh đổi: đây không phải tối ưu miễn phí

- Phiên bản trực tiếp cần \(O(Q)\) phép tra với \(Q\) vị trí.
- Phiên bản sort có chi phí **\(O(Q\log Q)\)** kỳ vọng/điển hình cho sort so sánh, tạo danh sách request và một lượt ghi output theo thứ tự có thể rải rác.
- Việc đọc `values` thuận locality hơn, nhưng **ghi `output` lại có thể rải rác**.
- Nếu `Q` nhỏ, toàn bộ index nằm trong cache hoặc giá trị đã gần nhau, sort thường có thể **chậm hơn**.
- Nếu source có truy cập I/O đắt hơn nhiều so với RAM, nhóm theo vị trí có thể hữu ích hơn.
- Với nhiều chỉ số trùng, có thể đọc từng vị trí duy nhất rồi phục hồi kết quả, nhưng phải cân nhắc overhead của grouping.

**Điều kiện áp dụng:** source là snapshot ổn định trong suốt phép đọc, không có side effect trên mỗi lookup và việc trả kết quả về đúng vị trí ban đầu được phép. Nếu giá trị thay đổi giữa các lần đọc, hai chiến lược có thể quan sát các phiên bản khác nhau; cần định nghĩa consistency.

## 10. Scan toàn bộ hay truy cập theo index?

Đây là một lựa chọn **khác** với đổi thứ tự duyệt cùng một tập dữ liệu.

Giả sử có \(N=1.000.000\) sản phẩm và chỉ cần tra đúng một SKU.

- **Quét toàn bộ mảng:** chi phí tìm theo tuyến tính \(O(N)\).
- **Tra `Map` theo SKU:** thường kỳ vọng gần \(O(1)\) cho mỗi lookup sau khi đã xây index, đổi lại là chi phí dựng và RAM.
- **Truy vấn database có index:** có thể tránh tải toàn bộ bảng vào process.

**Truy cập ngẫu nhiên theo chỉ mục là lựa chọn đúng** khi chỉ cần rất ít phần tử. Tính cục bộ của phép quét không bù được việc đọc **hàng triệu phần tử không liên quan**.

### 10.1. Mô hình chi phí đơn giản

Gọi:

- \(N\): số record.
- \(Q\): số lần tra cứu.
- \(T_{\text{build}}\): chi phí tạo index.
- \(T_{\text{scan}}\): chi phí quét một lần.
- \(T_{\text{lookup}}\): chi phí tra một khóa.

Khi đó:

\[
T_{\text{scan-all}}\approx Q\times T_{\text{scan}},
\]

\[
T_{\text{indexed}}\approx T_{\text{build}}+Q\times T_{\text{lookup}}.
\]

Nếu index đã tồn tại và được tái sử dụng rất nhiều, tra khóa có thể tiết kiệm rõ. Nếu dữ liệu chỉ dùng một lượt để tính tổng, **đừng xây map của mọi phần tử chỉ để đi qua chúng lần nữa**.

### 10.2. Chọn đúng dạng câu hỏi

| Câu hỏi | Hướng dữ liệu nên cân nhắc |
|---|---|
| “Giá trị của ID này là gì?” | Index/Map hoặc query theo khóa |
| “Tổng mọi giá trị trong ngày?” | Quét/projection/aggregation |
| “Top 20 gần đây?” | Thứ tự/index phù hợp, giới hạn và pagination |
| “Trong 100.000 ID, lấy thuộc tính A” | Batch lookup, sorted ID hoặc database join |
| “Tất cả hàng thỏa điều kiện trên một cột số” | Scan cột/columnar nếu chi phí hợp lý |
| “Đi tới các nút reachable từ node X” | Adjacency/graph traversal, không phải quét mọi node mặc định |

Đừng tối ưu nhầm **việc đọc đúng dữ liệu** thành **việc đọc dữ liệu thừa nhưng liên tiếp**.

## 11. AoS và SoA: truy cập những trường nào?

**Array of Structures (AoS)** tổ chức dữ liệu theo record:

```typescript
type Particle = Readonly<{
  id: number;
  x: number;
  y: number;
  vx: number;
  vy: number;
  displayName: string;
}>;

const particles: ReadonlyArray<Particle> = [
  { id: 1, x: 1, y: 2, vx: 0.5, vy: 0.1, displayName: "A" },
  { id: 2, x: 3, y: 4, vx: 0.2, vy: 0.3, displayName: "B" }
];
```

Trong JavaScript, mảng object **không bảo đảm** các trường của mọi object được xếp liên tục giống mảng struct trong C. Một phép duyệt một triệu object có thể phải lấy dữ liệu thông qua nhiều tham chiếu.

**Structure of Arrays (SoA)** chia theo cột:

```typescript
type ParticleSoA = Readonly<{
  entityIds: Uint32Array;
  x: Float64Array;
  y: Float64Array;
  vx: Float64Array;
  vy: Float64Array;
}>;

const columns: ParticleSoA = {
  entityIds: new Uint32Array([1, 2]),
  x: new Float64Array([1, 3]),
  y: new Float64Array([2, 4]),
  vx: new Float64Array([0.5, 0.2]),
  vy: new Float64Array([0.1, 0.3])
};
```

Nếu system chỉ cập nhật `x` từ `vx`, nó có thể đọc hai cột liên tục:

```typescript
function advanceXOwned(data: ParticleSoA, dt: number): void {
  const n = data.x.length;

  if (
    data.entityIds.length !== n ||
    data.y.length !== n ||
    data.vx.length !== n ||
    data.vy.length !== n ||
    !Number.isFinite(dt)
  ) {
    throw new Error("Cột không cùng độ dài hoặc dt không hợp lệ");
  }

  for (let i = 0; i < n; i++) {
    data.x[i] += data.vx[i] * dt;
  }
}
```

**Lưu ý về bất biến:** `Readonly<ParticleSoA>` không ngăn sửa phần tử bên trong `Float64Array`. Hàm này chỉ thích hợp khi caller sở hữu các buffer, không có reader nào yêu cầu snapshot cũ giữ nguyên.

### 11.1. Tách hot/cold data

Khi chỉ vài trường được dùng liên tục:

```text
Hot:
entityId[] | x[] | vx[]

Cold:
Map<entityId, { displayName, description, auditInfo }>
```

Có thể tăng locality bằng cách **không đưa trường ít dùng vào đường quét nóng**. Tuy nhiên mỗi lần tách dữ liệu cần giữ mapping entity ID ↔ vị trí cột nhất quán khi thêm/xóa/reorder. Không được lén trộn `x` của entity A với `vx` của entity B.

### 11.2. Khi nào AoS lại hợp lý?

Nếu mỗi request chỉ xử lý **một entity** và cần gần như mọi thuộc tính, AoS có thể dễ hiểu và tránh chi phí tra nhiều cột. Nếu dữ liệu nhỏ, việc bố trí SoA có thể không cải thiện được latency tổng.

Một hệ thống có thể dùng cả hai: **DTO/AoS ở API**, **SoA ở vòng xử lý số lớn**, với một ranh giới chuyển đổi rõ. Phải tính cả chi phí chuyển đổi và bộ nhớ giữ song song hai biểu diễn.

### 11.3. Chọn kiểu số cũng là hợp đồng

`Float32Array` dùng 4 byte/phần tử nhưng có precision thấp hơn `Float64Array` dùng 8 byte/phần tử. `Int32Array` có miền số nguyên có dấu 32-bit.

Không dùng typed array chỉ để tăng throughput rồi làm thay đổi ngữ nghĩa tiền tệ, định danh hoặc phép tính. Với số tiền, cần biểu diễn và rounding chính xác theo hợp đồng. “Đọc ít byte hơn” không phải lý do đủ để **mất tính đúng**.

## 12. Truy cập graph và pointer chasing

Một graph thường có các cạnh do dữ liệu quyết định: từ node hiện tại mới biết node tiếp theo ở đâu.

```typescript
type GraphNode = Readonly<{
  id: string;
  value: number;
  next: ReadonlyArray<GraphNode>;
}>;
```

Khi duyệt `node.next`, ứng dụng có thể đọc mảng tham chiếu, sau đó đọc payload của những object đích. Các object có thể phân tán trong heap; đây là dạng **pointer chasing**, khó tận dụng prefetch như vòng lặp tuần tự trên một typed array.

### 12.1. Adjacency dạng phẳng

Với graph có hướng \(V\) node và \(E\) cạnh, **Compressed Sparse Row (CSR)** có thể dùng:

- `offsets` độ dài \(V+1\).
- `neighbors` độ dài \(E\), lưu các index đích liên tiếp theo node.
- `values` cho thuộc tính node.

```text
A -> B, C
B -> C
C -> A

Index A=0, B=1, C=2
offsets:   [0, 2, 3, 4]
neighbors: [1, 2, 2, 0]

Cạnh của B:
neighbors[offsets[1] .. offsets[2]) = [2]
```

CSR làm danh sách cạnh của một node **liên tục**, nhưng lần theo node đích vẫn có thể là truy cập ngẫu nhiên vào `values[neighbor]`. Vì thế không thể nói “CSR xóa được mọi cache miss”.

### 12.2. Graph có thể bắt buộc truy cập không tuần tự

Nếu cần BFS/DFS từ một node, thuật toán phải tôn trọng các cạnh thực tế. Không thể thay bằng một vòng quét liên tiếp qua toàn bộ index rồi tuyên bố tương đương, nếu nó làm thay đổi tập node reachable hoặc thứ tự có nghĩa.

Tối ưu đúng có thể là:

- Duyệt adjacency list của mỗi node liên tục.
- Dùng visited dạng bitset/typed array với dense index.
- Đánh số node theo snapshot và cân nhắc reorder nếu ID có mapping rõ.
- Dùng queue có head index để tránh overhead `Array.shift`.
- Chia graph thành partition/chunk phù hợp nếu số lượt duyệt lớn.

Nếu graph thay đổi cạnh liên tục, CSR có thể rất đắt để cập nhật; adjacency list hoặc object graph nhỏ vẫn có thể tốt hơn.

## 13. Chunking, blocking và xử lý theo lô

**Blocking/tiling** là cách chia một phép xử lý thành các khối, nhằm dùng dữ liệu trong một khối nhiều lần trước khi chuyển khối khác. Nó đặc biệt hữu ích với những phép toán như nhân ma trận, convolution hoặc phân tích dữ liệu có nhiều bước trên cùng tập.

### 13.1. Khối dữ liệu và working set

Giả sử một phép phân tích cần ba cột float64, mỗi cột một triệu phần tử. Tổng payload số là:

\[
3\times1.000.000\times8=24\text{ MB}.
\]

Nếu chỉ cần ba cột cho mỗi phép quét, dùng chung một chỉ số `i` có thể hợp lý hơn việc rải các trường trong rất nhiều object. Nếu một chuỗi nhiều phép biến đổi chỉ cần dữ liệu của một chunk, có thể xử lý từng chunk để tăng reuse.

### 13.2. Ví dụ xử lý từng chunk nhưng giữ nguyên kết quả

```typescript
function transformByChunks(
  input: Float64Array,
  chunkSize: number,
  factor: number
): Float64Array {
  if (
    !Number.isSafeInteger(chunkSize) ||
    chunkSize <= 0 ||
    !Number.isFinite(factor)
  ) {
    throw new Error("Kích thước chunk hoặc factor sai");
  }

  const output = new Float64Array(input.length);

  for (let begin = 0; begin < input.length; begin += chunkSize) {
    const end = Math.min(begin + chunkSize, input.length);

    for (let i = begin; i < end; i++) {
      output[i] = input[i] * factor;
    }
  }

  return output;
}
```

Hàm trả cùng phép biến đổi theo vị trí với một vòng lặp tuần tự một lớp. **Chia chunk không tự động làm nhanh hơn**: nếu không có reuse trong chunk hoặc overlap với I/O, vòng lặp bổ sung có thể chỉ tăng overhead.

### 13.3. Batch với dữ liệu đọc từ database

Một API cần lấy thuộc tính của 1.000 ID có thể:

- Gửi 1.000 query lẻ.
- Dùng một hoặc vài truy vấn batch `WHERE id IN (...)`, database index/join thích hợp.
- Đọc projection của những trường cần, tạo snapshot trong RAM.
- Phục hồi thứ tự response theo request nếu API yêu cầu.

Trong tình huống này, **giảm round-trip I/O** có thể đem lại lợi ích lớn hơn việc tối ưu CPU cache. Đừng nhầm “dữ liệu phân tán trong heap” với “dữ liệu ở nhiều dịch vụ”: hai kiểu chi phí rất khác.

### 13.4. Batch size có đánh đổi

| Batch | Ưu điểm thường gặp | Rủi ro |
|---|---|---|
| Nhỏ | Phản hồi sớm, ít bộ nhớ tạm | Overhead mỗi phần tử lớn |
| Vừa | Cân bằng throughput và latency | Cần ngưỡng flush rõ |
| Rất lớn | Có thể giảm overhead/round-trip hơn | Peak memory, thời gian chờ, rollback/retry tăng |

Một hệ thống tương tác có thể flush khi **đủ số lượng hoặc hết thời gian chờ**. Một batch vô hạn sẽ làm tăng backlog và không đáp ứng deadline. Trong streaming, cần backpressure khi downstream không xử lý kịp.

## 14. SIMD, ECS và xử lý nhiều phần tử độc lập

### 14.1. SIMD và dữ liệu liên tục

**SIMD (Single Instruction, Multiple Data)** thực hiện cùng loại phép toán trên nhiều phần tử trong một lệnh vector, khi CPU/compiler/runtime hỗ trợ. Các mảng số liên tục thường thuận lợi hơn cho vector load/store.

Nhưng:

- Dữ liệu liên tục không bảo đảm vòng lặp **được vectorize**.
- Phép toán có nhánh phức tạp hoặc phụ thuộc giữa phần tử có thể khó vectorize.
- Truy cập gather/scatter có thể vẫn đắt tùy CPU.
- Nếu chương trình bị giới hạn DRAM bandwidth, tăng số phép toán mỗi lệnh chưa chắc tăng throughput.
- Precision và thứ tự tổng floating-point có thể thay đổi nếu phép tính được tái cấu trúc.

Để biết một đường mã đã dùng SIMD hay chưa, cần inspect mã máy, profiler hoặc benchmark phù hợp runtime; đừng suy từ việc đã đổi sang `Float32Array`.

### 14.2. ECS và các system quét component

Trong **Entity–Component–System (ECS)**, entity là ID/handle; component chứa dữ liệu như Position, Velocity; system truy vấn và xử lý các entity có đủ component.

Một system vật lý có thể quét **Position và Velocity** của hàng triệu entity. Nếu component storage được bố trí tốt theo chunk/archetype, system có thể đọc nhiều phần tử liên tiếp.

Tuy nhiên, ECS không phải yêu cầu bắt buộc để đạt locality. Nó có thêm chi phí quản lý entity/component, chuyển archetype và mapping ID. Với CRUD đơn giản hoặc một tập vài chục object, ECS thường không cần thiết.

### 14.3. Phân vùng theo worker

Khi xử lý song song, có thể phân mỗi worker một **dải chỉ số liên tiếp, không chồng lấp** để tránh ghi cùng vị trí:

```text
Worker 0: [0 ................ 249999]
Worker 1: [250000 .......... 499999]
Worker 2: [500000 .......... 749999]
Worker 3: [750000 .......... 999999]
```

Nhưng cần chú ý:

- **Data race** khi hai worker sửa cùng một phần tử hoặc vùng buffer.
- **False sharing** khi hai worker ghi những vị trí khác nhau nhưng cùng cache line.
- **NUMA** trên máy nhiều miền CPU/RAM, nơi dữ liệu gần/xa lõi có thể ảnh hưởng latency/bandwidth.
- Kết quả tổng hợp floating-point có thể phụ thuộc thứ tự reduce giữa worker.

Một phép xử lý tuần tự có thể dễ đúng hơn; chỉ song song hóa khi workload đủ lớn và có cơ chế ownership/đồng bộ rõ.

## 15. Quét liên tiếp trong hệ thống bất biến

Trong DOP, ta có thể muốn một phép biến đổi không sửa snapshot gốc:

```typescript
function doubleValues(source: Float64Array): Float64Array {
  const result = new Float64Array(source.length);

  for (let i = 0; i < source.length; i++) {
    result[i] = source[i] * 2;
  }

  return result;
}
```

Hàm tạo buffer mới và không ghi vào `source`. Cả đầu vào và đầu ra được duyệt **liên tiếp**. Việc có tính bất biến ở biên **không bắt buộc phải dùng object graph**.

### 15.1. Tính bất biến là hợp đồng, không phải kiểu TS

`Readonly<{ values: Float64Array }>` không ngăn caller sửa `values[0]` qua alias. Để giữ snapshot cũ:

- Đóng gói buffer trong module và không công bố con đường ghi.
- Sao chép khi nhận input không tin cậy nếu cần.
- Tạo bản kết quả mới khi có reader giữ bản cũ.
- Dùng double buffering có giao thức vòng đời rõ; không ghi đè buffer đang được reader cũ dùng.

### 15.2. Mutation cục bộ vẫn tương thích với phép biến đổi thuần

Một builder tạo mảng mới rồi dùng `push` trong phạm vi hàm **không tự làm toàn bộ phép xử lý mất tính thuần**, nếu mảng đó chưa chia sẻ và hàm không làm thay đổi dữ liệu bên ngoài.

Ví dụ `gatherSorted` có mutation nội bộ đối với `requests` và `output`, nhưng không sửa nguồn và trả cùng kết quả cho cùng snapshot. Đây là cách cân bằng **rõ hợp đồng với chi phí cấp phát hợp lý**.

### 15.3. Copy-on-write và locality

Nếu cập nhật một phần tử trong một typed array rất lớn bằng `slice()` mỗi lần, chương trình có thể copy cả vùng số lớn. Có thể cần chunked buffers, persistent structure hoặc vùng cập nhật thuộc sở hữu riêng.

**Structural sharing** giảm phần phải copy nhưng có thể tăng indirection, làm mất một phần locality. Cần đo tổng thể khi thiết kế bất biến trên dữ liệu lớn.

## 16. Những điều kiện phải kiểm tra trước khi reorder

Hãy dùng checklist này khi muốn sắp xếp lại chỉ số truy cập:

1. **Tập phần tử:** mỗi phần tử cần xử lý vẫn được xử lý đúng số lần?
2. **Quan hệ phụ thuộc:** phép xử lý phần tử sau có cần trạng thái phần tử trước?
3. **Thứ tự đầu ra:** có phải trả theo thứ tự input, thời gian hoặc ưu tiên không?
4. **Tính duy nhất:** trùng ID được cho phép hay phải báo lỗi?
5. **Lỗi:** fail-fast trả lỗi đầu tiên theo thứ tự nào? Reorder có đổi lỗi người dùng nhìn thấy?
6. **Precision:** có cộng số thực hoặc phép tính không kết hợp không?
7. **Side effect:** có ghi DB, gọi API, trừ tồn hoặc gửi thông báo không?
8. **Consistency:** nguồn có được giữ snapshot ổn định trong quá trình xử lý?
9. **Độ trễ:** sort/gom lô có làm request đầu tiên chờ quá lâu?
10. **Bộ nhớ:** cần mảng index, bảng permutation, vùng output hoặc bản sao bao nhiêu?
11. **Khả năng tái hiện:** kết quả có cần cố định khi replay và khi chạy đa luồng?
12. **Chính sách dữ liệu:** việc nhóm/sort có làm lộ hoặc trộn dữ liệu giữa người dùng/tenant?

Nếu không chứng minh được các điều kiện liên quan, **đừng đổi thứ tự** chỉ để mong cải thiện cache hit.

## 17. Kiểm thử tính đúng khi đổi bố cục hoặc thứ tự truy cập

Một thay đổi từ random access sang sequential scan không được chỉ kiểm tra tốc độ. Phải kiểm tra **quan hệ tương đương của kết quả**.

### 17.1. Ma trận kiểm thử

| Tình huống | Điều cần kiểm tra |
|---|---|
| Mảng rỗng | Hàm trả kết quả hợp lệ, không truy cập vượt biên |
| Mảng một phần tử | Hai đường xử lý có kết quả giống nhau |
| Hoán vị đủ và không trùng | Đọc đúng toàn bộ phần tử |
| Chỉ số lặp lại | Giữ duplicate khi hợp đồng cần |
| Chỉ số ngoài phạm vi | Trả lỗi xác định |
| Truy cập ngẫu nhiên trên snapshot ổn định | Kết quả đúng về giá trị, vị trí |
| Ma trận \(R\times C\) không vuông | Công thức offset không nhầm hàng/cột |
| Nhiều số thực cực lớn/nhỏ | Kiểm tra tolerance hoặc bitwise theo hợp đồng |
| Hai worker chia đoạn | Không ghi chồng hoặc false-sharing nghiêm trọng |
| Data source bị thay giữa hai lượt | Cơ chế snapshot/version hoặc hành vi được nêu rõ |

### 17.2. Kiểm tra hai cách gather

```typescript
function sameFloat64Array(
  a: Float64Array,
  b: Float64Array
): boolean {
  if (a.length !== b.length) return false;

  for (let i = 0; i < a.length; i++) {
    if (!Object.is(a[i], b[i])) return false;
  }

  return true;
}

const inputValues = new Float64Array([4, 2, 9, 2, 6]);
const wanted = [4, 0, 2, 0];

const direct = gatherDirect(inputValues, wanted);
const sorted = gatherSorted(inputValues, wanted);

if (!sameFloat64Array(direct, sorted)) {
  throw new Error("Sắp xếp truy cập đã làm đổi output");
}
```

Với phép **copy từng giá trị độc lập** như gather, hai hàm phải cho kết quả bằng nhau từng phần tử trên cùng snapshot, kể cả index trùng.

Với phép tổng floating-point, cần chọn quy tắc so sánh khác: sai số tuyệt đối/tương đối phù hợp hoặc yêu cầu giữ nguyên thứ tự cộng để bitwise giống nhau.

### 17.3. Property-based testing

Những bất biến có thể thử với nhiều dữ liệu sinh tự động:

- `gatherSorted(values, indices)` bằng `gatherDirect(values, indices)` với mọi `indices` hợp lệ.
- `scaleRowFirst` bằng `scaleColumnFirst` về giá trị từng ô nếu phép tính độc lập, cùng precision và factor.
- Biến đổi không làm thay đổi `input`.
- Mỗi index output tương ứng đúng index input.
- Với permutation, số lần đọc mỗi phần tử logic đúng một lần.
- Khi mảng lớn hơn giới hạn, code báo lỗi hoặc kiểm soát bộ nhớ thay vì lặng lẽ làm tròn chỉ số.

Cần bổ sung test tích hợp cho đường I/O nếu việc đổi thứ tự còn liên quan tới database, queue hoặc event.

## 18. Đo hiệu năng: một thí nghiệm có kiểm soát

Để so sánh phép duyệt tuần tự và ngẫu nhiên, cần xác định chính xác **điều đang đo**.

### 18.1. Khung microbenchmark TypeScript

```typescript
type TimedValue = Readonly<{
  elapsedMs: number;
  checksum: number;
}>;

function timeOperation(
  repetitions: number,
  operation: () => number
): TimedValue {
  if (
    !Number.isSafeInteger(repetitions) ||
    repetitions <= 0
  ) {
    throw new Error("Số lần lặp không hợp lệ");
  }

  let checksum = 0;
  const start = performance.now();

  for (let i = 0; i < repetitions; i++) {
    checksum += operation();
  }

  return {
    elapsedMs: performance.now() - start,
    checksum
  };
}

// Dữ liệu ví dụ, không phải phép đo được công bố.
const data = Float64Array.from(
  { length: 100_000 },
  (_, i) => i % 97
);

const randomOrder = makeShuffledIndices(data.length);

const linearTime = timeOperation(
  10, () => sumSequential(data)
);

const randomTime = timeOperation(
  10, () => sumInIndexOrder(data, randomOrder)
);

console.log({ linearTime, randomTime });
```

Đoạn mã **không đưa ra kết quả benchmark có sẵn**. Timer, JIT, GC, CPU frequency, bộ nhớ còn trong cache và môi trường chạy làm số đo biến thiên.

**Lưu ý về công bằng:** phương án random còn đọc mảng `randomOrder`. Vì vậy đây là so sánh của **hai cách triển khai cho cùng mục tiêu tổng**, chứ không phải một thí nghiệm cô lập duy nhất hiệu ứng cache. Để nghiên cứu bộ nhớ sâu, cần thêm biến thể, counter phần cứng và so sánh lưu lượng/index overhead.

### 18.2. Cách tổ chức benchmark tốt hơn

1. Tạo cùng một dataset và xác minh kết quả đúng.
2. Chạy **warm-up** cả hai đường trước khi ghi số.
3. Thay đổi kích thước để thử tập **nằm trong cache** và tập **lớn hơn cache**.
4. Lặp nhiều lượt độc lập; xem trung vị và độ phân tán.
5. Đảo thứ tự thực hiện để tránh đường chạy sau luôn được hưởng cache đã nóng.
6. Theo dõi checksum để tránh benchmark vô tình đo phép tính đã bị loại bỏ.
7. Đo peak RAM, allocation và GC khi thêm mảng index hoặc sort.
8. Nếu có thể, đọc cache misses, memory stalls, TLB misses và memory bandwidth qua profiler phù hợp.
9. So sánh cả **thời gian chuẩn bị** như xây permutation, sort và chuyển sang SoA.
10. Kiểm tra **latency end-to-end** nếu tối ưu phục vụ ứng dụng thực.

### 18.3. Những số liệu nên theo dõi

| Chỉ số | Hỏi điều gì? |
|---|---|
| Thời gian xử lý một lượt | Có giảm thời gian CPU thực tế? |
| Throughput | Xử lý được bao nhiêu phần tử/giây? |
| p50/p95/p99 | Tối ưu có làm tăng tail latency không? |
| Cache miss / memory stall | Mẫu truy cập mới có giảm chờ dữ liệu không? |
| Memory bandwidth | Có đang chạm giới hạn đường truyền nhớ? |
| TLB misses | Footprint trang và mẫu truy cập có vấn đề không? |
| Allocation/GC | Sort/index/builder có tạo chi phí phụ? |
| Peak heap/RSS | Có đủ RAM cho cả source, permutation và kết quả? |
| Build/sort time | Có bù được lợi ích của các lượt dùng lại? |
| Correctness / reproducibility | Kết quả có giữ nguyên hợp đồng không? |

Không phải runtime nào cũng truy cập được mọi hardware counter. Nếu không có số liệu, hãy nêu giới hạn bằng chứng thay vì khẳng định chắc chắn “đã giảm cache miss”.

## 19. Case study: xử lý nhật ký sự kiện và chỉ số truy cập

Giả sử một hệ thống cần phân tích 20 triệu sự kiện. Mỗi sự kiện có:

- `eventId`, `timestamp`, `userId`.
- `amount`, `currency`.
- `payload` JSON lớn chỉ dùng để xem chi tiết.
- Các truy vấn thống kê theo ngày và truy vấn riêng một event ID.

### 19.1. Thiết kế ban đầu

Toàn bộ sự kiện nằm trong một mảng object. Để tính tổng `amount` trong ngày, code:

1. Duyệt toàn bộ mảng.
2. Đọc `timestamp` và `amount` từ từng object.
3. Dùng `filter` tạo mảng trung gian, rồi `map` tạo mảng amount, rồi `reduce`.

Những chi phí có thể có: nhiều vòng quét, mảng tạm, object payload lạnh, GC và cache miss từ tham chiếu.

### 19.2. Đề xuất cải thiện có kiểm soát

Không thay đổi ngay toàn bộ hệ thống. Trước hết:

- Dùng **projection** để truy vấn chỉ hai trường cần thống kê.
- **Filter theo thời gian ở database/storage** nếu có index hoặc partition thích hợp.
- Nếu cần xử lý nhiều lần trong RAM, cân nhắc hai cột `timestamps` và `amounts` (kiểu số phù hợp).
- Duyệt tuần tự một lần hoặc theo chunk, không xây ba mảng trung gian khi profiler cho thấy chúng tốn kém.
- Giữ `eventId → vị trí` cho các truy vấn tra riêng, vì scan cả 20 triệu event để lấy một event là không hợp lý.

### 19.3. Cách tách hai đường sử dụng

```mermaid
flowchart TD
    S["Nguồn sự kiện"] --> Q["Projection/filter theo nhu cầu"]
    Q --> A["Đường tổng hợp lớn<br/>quét cột liên tiếp / streaming"]
    Q --> B["Đường tra một ID<br/>index / lookup trực tiếp"]
    A --> R1["Số liệu thống kê"]
    B --> R2["Chi tiết một sự kiện"]
```

Hai đường phục vụ hai access pattern khác nhau. Không cần dùng cùng một bố cục dữ liệu cho cả hai.

### 19.4. Bất biến phải giữ

- Đơn vị tiền và rounding đúng.
- Không trộn dữ liệu khác tenant.
- Timestamp và timezone theo hợp đồng.
- Kết quả có thể tái hiện nếu đã chốt phiên bản dữ liệu.
- Mọi thao tác lặp với dữ liệu không tin cậy phải có giới hạn và kiểm soát tài nguyên.
- Index và projection không được trở thành nguồn sự thật mâu thuẫn với dữ liệu gốc.

### 19.5. Những chỉ số giúp quyết định

Nếu thống kê chủ yếu chờ SQL hoặc network, tối ưu CPU cache có thể chỉ cải thiện nhỏ. Nếu job đọc dữ liệu từ file columnar và phần lớn thời gian nằm trong vòng quét CPU, projection, chunk và locality có thể quan trọng.

**Tập trung vào bottleneck được đo**, không phải tên kỹ thuật trông “data-oriented”.

## 20. Những hiểu lầm thường gặp

| Hiểu lầm | Điều cần hiểu đúng |
|---|---|
| “Quét liên tiếp luôn nhanh hơn tra index.” | Quét \(N\) phần tử không đáng nếu chỉ cần vài khóa. |
| “Cùng Big-O nghĩa là cùng tốc độ.” | Cache, prefetch, bandwidth, branch và allocation khác nhau. |
| “Đổi thứ tự truy cập không đổi kết quả.” | Có thể đổi side effect, fail-fast, thứ tự output và rounding. |
| “Stride đều luôn nhanh như sequential.” | Stride lớn có thể dùng ít byte trên mỗi cache line. |
| “Random access luôn gây cache miss.” | Tập nhỏ có thể nằm trong cache; kết quả phụ thuộc working set. |
| “Cache miss đồng nghĩa đọc SSD.” | Có thể được phục vụ từ cache khác hoặc DRAM; page fault là chuyện khác. |
| “Sort index để đọc liên tục luôn có lợi.” | Chi phí sort, mảng tạm và scatter output có thể lớn hơn phần tiết kiệm. |
| “SoA luôn nhanh hơn AoS.” | Phụ thuộc trường cần dùng, kiểu dữ liệu và chi phí chuyển đổi. |
| “Typed array tự làm phép tính chính xác.” | Precision/overflow vẫn là hợp đồng của miền. |
| “SIMD tự xuất hiện khi dùng Float32Array.” | Cần compiler/runtime, dạng phép toán và benchmark xác nhận. |
| “ECS bắt buộc để xử lý dữ liệu lớn.” | ECS chỉ phù hợp một số mẫu entity/component, không phải mọi API. |
| “Readonly bảo vệ buffer ở runtime.” | TypeScript không ngăn mutation qua alias. |
| “Một index Map đồng nghĩa dữ liệu luôn mới.” | Cache/index cần chính sách version/invalidation. |
| “Tối ưu locality giải quyết N+1 SQL.” | N+1 là overhead I/O; cần batch fetch/query/projection. |
| “Benchmark một lần là đủ.” | JIT, GC, cache nóng, clock và background load tạo biến thiên. |
| “Có thể đổi thứ tự mọi phép cộng.” | Floating-point không kết hợp tuyệt đối; tiền cần kiểu số phù hợp. |

## 21. Bài tập thực hành

### Bài 1 — phân biệt mẫu truy cập

Xét bốn đoạn:

```typescript
// A
for (let i = 0; i < x.length; i++) consume(x[i]);

// B
for (let i = 0; i < index.length; i++) consume(x[index[i]]);

// C
for (let i = 0; i < x.length; i += 16) consume(x[i]);

// D
while (node !== null) {
  consume(node.value);
  node = node.next;
}
```

**Yêu cầu:** phân loại sequential scan, gather, stride và pointer chasing. Với dữ liệu rất lớn, trường hợp nào thường thuận lợi cho prefetch nhất?

**Gợi ý:** lần lượt A tuần tự, B gather, C stride 16, D pointer chasing. A thường dễ dự đoán và dùng cache line tốt; phải đo khi working set và cache state khác nhau.

### Bài 2 — tính cache-line utilization

Giả định cache line 64 byte, dữ liệu `Float64Array` có 8 byte/phần tử.

**Yêu cầu:** tính số phần tử mỗi line và tỷ lệ payload được sử dụng trong mô hình đọc một phần tử rồi nhảy tới line kế tiếp. Vì sao không thể đổi con số đó thành cache miss rate?

**Gợi ý:** 8 phần tử/line, 1/8 = 12,5% payload/line được dùng trong mô hình. Cache miss rate còn phụ thuộc dữ liệu đã ở cache, prefetch và các lần tái sử dụng.

### Bài 3 — giữ thứ tự response

Một API nhận `indices = [7, 1, 4, 1]` trên một snapshot.

**Yêu cầu:** mô tả cách sort request theo index để đọc thuận locality nhưng trả kết quả theo đúng thứ tự input, kể cả index 1 lặp lại.

**Gợi ý:** giữ cặp `{outputPosition, sourceIndex}`, sort theo `sourceIndex`, đọc rồi ghi `output[outputPosition]`.

### Bài 4 — tìm phản ví dụ cho reorder

Có ba lệnh: `set(5)`, `multiply(2)`, `add(1)` trên một biến số.

**Yêu cầu:** tính kết quả theo thứ tự và theo một thứ tự bị đổi. Giải thích tại sao “đổi thứ tự để tăng locality” là tối ưu không hợp lệ với command có phụ thuộc.

**Gợi ý:** thứ tự gốc cho \(5\times2+1=11\); nếu đưa `set(5)` tới cuối, kết quả là 5, không phải 11.

### Bài 5 — row-major hay column-major

Một ma trận 10.000 × 1.000 lưu theo row-major.

**Yêu cầu:** mô tả stride byte giữa hai giá trị liên tiếp khi duyệt theo cột với `Float64Array` và nêu cách duyệt thuận spatial locality hơn.

**Gợi ý:** stride theo cột là \(1.000\times8=8.000\) byte giữa hai dòng. Duyệt theo dòng đọc gần liên tiếp.

### Bài 6 — chọn index hay scan

Catalog có một triệu sản phẩm và hai workload:

- Tra 3 SKU cụ thể.
- Tính tổng giá hiện tại của toàn bộ sản phẩm đang bán.

**Yêu cầu:** chọn một hoặc hai cấu trúc/query phù hợp, giải thích vì sao không nên áp dụng duy nhất một chiến lược cho cả hai.

**Gợi ý:** lookup theo Map/database index cho truy vấn thưa; scan/projection/aggregation cho truy vấn tất cả. Đo số lần tra và chi phí dựng index.

### Bài 7 — tính chi phí hoán vị

Có 5 triệu phần tử `Float64Array` và một hoán vị `Uint32Array` cùng độ dài.

**Yêu cầu:** tính payload số của hai buffer theo MB thập phân. Nêu thêm ba loại chi phí chưa tính.

**Gợi ý:** 40 MB cho giá trị, 20 MB cho chỉ số = 60 MB. Chưa tính output, object metadata, GC, mảng sort, cache state và phần dữ liệu gốc khác.

### Bài 8 — dữ liệu nóng và lạnh

Một triệu entity có `x, vx, y, vy, displayName, notes`, nhưng system chỉ cập nhật `x` từ `vx`.

**Yêu cầu:** phác thảo bố cục SoA/hot-cold split, xác định các bất biến của ID và mô tả khi nào AoS có thể phù hợp hơn.

**Gợi ý:** tách cột `x`, `vx` liên tục và metadata tra theo ID; không phá mapping vị trí, đặc biệt khi xóa entity.

### Bài 9 — số thực và tính xác định

Một nhóm đổi thứ tự cộng các giao dịch số thực để quét liên tiếp, khiến tổng chênh lệch một vài đơn vị ở chữ số cuối.

**Yêu cầu:** khi nào khác biệt có thể chấp nhận? Khi nào không? Với tiền cần biểu diễn thế nào?

**Gợi ý:** tính toán khoa học có thể dùng tolerance đã xác định; dữ liệu tài chính nên dùng số nguyên đơn vị nhỏ hoặc decimal đúng chính sách, tránh float32/float64 tùy ý.

### Bài 10 — đánh giá sort-gather

Bạn có 20 truy vấn ngẫu nhiên trong mảng 50 phần tử và 100.000 truy vấn trong mảng 10 triệu phần tử.

**Yêu cầu:** với mỗi workload, có nên sort chỉ số trước khi đọc không? Cần đo những gì?

**Gợi ý:** trường hợp nhỏ thường không đáng sort; trường hợp lớn có thể thử, nhưng phải tính sort, index memory, scatter output, cache misses và end-to-end latency.

### Bài 11 — phân biệt CPU cache và database

Một API mất 120 ms; tracing cho thấy 110 ms nằm ở database và 3 ms ở xử lý mảng trong RAM.

**Yêu cầu:** nên ưu tiên tối ưu SQL/index/batch fetch hay đổi Array thành SoA? Vì sao?

**Gợi ý:** ưu tiên ranh giới I/O rõ ràng vì nơi đó chiếm phần lớn latency; chỉ tối ưu 3 ms nếu mục tiêu và số liệu chứng minh đáng làm.

### Bài 12 — thiết kế benchmark

Hãy thiết kế một thí nghiệm so sánh `sumSequential` và `sumInIndexOrder` trên mảng 10 nghìn, 1 triệu và 10 triệu phần tử.

**Yêu cầu:** nêu cách tạo permutation, warm-up, lặp đo, kiểm tra kết quả, thống kê thời gian, bộ nhớ và giới hạn diễn giải.

**Gợi ý:** dùng seed cố định hoặc lưu permutation, đo nhiều lượt, so checksum/tolerance, theo dõi allocation/GC và nhớ rằng đường random phải đọc thêm index.

## 22. Checklist chọn quét liên tiếp hay truy cập ngẫu nhiên

Trước khi thay đổi thuật toán hoặc bố cục, hãy trả lời:

1. **Đầu ra là gì?** Một bản ghi, một tập con hay toàn bộ dữ liệu?
2. **Tập đầu vào cần đọc lớn bao nhiêu?** \(N\), \(Q\), số byte/trường, kích thước working set?
3. **Có phải giữ thứ tự không?** Theo request, thời gian, ID hay command?
4. **Có side effect không?** Ghi database, gọi API, cập nhật trạng thái hoặc fail-fast?
5. **Có thể reorder phép đọc và restore output không?** Nếu có, chi phí sort/gather/scatter là bao nhiêu?
6. **Dữ liệu nằm ở đâu?** Trong typed array, mảng object, graph, database hay service khác?
7. **Bottleneck là gì?** Compute, bandwidth, latency phụ thuộc, TLB/GC hay network/I/O?
8. **Có cần index không?** Chi phí dựng index được dùng lại bao nhiêu lần?
9. **Có thể đọc ít trường hơn không?** Projection, hot/cold split, SoA hoặc lọc ở nguồn.
10. **Batch/chunk có giúp reuse không?** Peak RAM, thời gian chờ, deadline và backpressure?
11. **Dùng kiểu số nào?** Precision, overflow và rounding phải phù hợp hợp đồng.
12. **Ai sở hữu buffer?** Bất biến/snapshot, alias, đồng thời và version đã rõ?
13. **Có thể đo công bằng không?** Build/sort/conversion, thời gian chạy, cache, GC, tính đúng.
14. **Độ phức tạp mới đáng không?** Một cải thiện nhỏ ở microbenchmark có chuyển thành lợi ích ứng dụng không?

## 23. Ghi nhớ

- **Quét liên tiếp** thường tận dụng cache line, spatial locality và prefetch tốt khi phép xử lý thực sự cần nhiều giá trị liền kề.
- **Truy cập ngẫu nhiên** không phải sai: với truy vấn thưa, graph hoặc index, nó có thể là cách đọc ít dữ liệu nhất.
- **Locality là tính chất của cả bố cục lẫn mẫu truy cập**. Mảng phẳng vẫn có thể bị truy cập rải rác; object graph nhỏ vẫn có thể chạy rất nhanh.
- **Đổi thứ tự chỉ hợp lệ khi giữ nguyên hợp đồng** về tập phần tử, lỗi, output, side effect và precision.
- **Row-major/column-major** minh họa tại sao cùng \(O(N)\) nhưng thứ tự duyệt tạo hành vi cache khác nhau.
- **SoA/typed array, chunking, ECS và SIMD** hỗ trợ xử lý dữ liệu lớn trong đúng điều kiện; chúng không tự bảo đảm tăng tốc.
- **Index/Map và sequential scan có nhiệm vụ khác nhau**: chọn theo số lượng truy vấn và kích thước dữ liệu cần đọc.
- **Tính bất biến, ownership và snapshot** vẫn cần được bảo vệ khi sắp xếp lại phép đọc hoặc tái sử dụng buffer.
- **Đo trước và sau**: tính cả chi phí xây index, sort, chuyển đổi, output, RAM, GC và end-to-end latency.

Trong Data-Oriented Programming, cải thiện hiệu năng không bắt đầu bằng việc thêm cấu trúc dữ liệu phức tạp. Nó bắt đầu bằng **hợp đồng dữ liệu rõ ràng, một đường xử lý có thể quan sát và một giả thuyết đo được**. Khi bài toán cho phép xử lý nhiều giá trị độc lập theo thứ tự liên tiếp, hãy tận dụng locality; khi bài toán cần truy cập một vài khóa hoặc đi theo các cạnh, hãy ưu tiên đọc **đúng dữ liệu cần thiết**. Đó là cách cân bằng khả năng hiểu, tính đúng và hiệu năng trên bộ nhớ thực.
