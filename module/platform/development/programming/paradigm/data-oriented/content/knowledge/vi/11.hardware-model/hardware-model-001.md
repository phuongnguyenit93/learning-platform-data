# Từ lệnh chương trình đến dữ liệu được CPU đọc và ghi

## Mục tiêu bài học

Trong **Data Oriented Programming**, quyết định đặt những trường nào cạnh nhau không chỉ liên quan đến kiểu dữ liệu hoặc tính thẩm mỹ của mã. Nó liên quan đến câu hỏi rất cụ thể: **CPU thực sự phải lấy dữ liệu nào, từ đâu, bao nhiêu lần và theo thứ tự nào để hoàn thành công việc?**

Chương **Mô hình phần cứng** cung cấp chiếc cầu nối giữa thuật toán ở cấp ngôn ngữ và các thao tác thực tế trên máy. Một câu lệnh trông đơn giản như `total += items[i].price` có thể liên quan đến kiểm tra chỉ số, tính địa chỉ, đọc bộ nhớ, nạp dữ liệu vào thanh ghi, phép cộng và ghi kết quả. Nhưng các bước này **không có ánh xạ một-một cố định** trong mọi chương trình: trình biên dịch, JIT và CPU có thể tối ưu, đổi lịch hoặc loại bỏ các thao tác nếu vẫn giữ đúng ngữ nghĩa quan sát được.

Sau bài học, bạn có thể:

1. Phân biệt **giá trị trong mã nguồn**, **lệnh máy**, **thanh ghi**, **bộ nhớ ảo** và **dữ liệu trong cache/DRAM**.
2. Mô tả ý nghĩa của thao tác **load/store**, tính địa chỉ, cache line, cache hit/miss và độ trễ truy cập.
3. Giải thích vì sao các mẫu truy cập **tuần tự**, **nhảy bước** hoặc **theo chuỗi con trỏ** thường có đặc tính hiệu năng khác nhau.
4. Liên hệ bố trí dữ liệu **Array of Structures (AoS)** và **Structure of Arrays (SoA)** với tính cục bộ và khả năng xử lý theo lô/SIMD.
5. Nhận biết vấn đề **nhiều lõi, cache coherence, thứ tự bộ nhớ và đồng bộ**, tránh nhầm cache có tính nhất quán với chương trình tự động an toàn luồng.
6. Đo một phép biến đổi bằng dữ liệu đại diện, phân biệt lợi ích thực tế với trực giác hoặc benchmark quá đơn giản.

> Các ví dụ dùng TypeScript/JavaScript, giả mã ở mức lệnh máy và một đoạn C ngắn để làm rõ vùng nhớ liên tiếp. Mọi con số như kích thước cache line, chu kỳ CPU và kích thước trang bộ nhớ đều **phụ thuộc kiến trúc và môi trường**; ví dụ sẽ ghi rõ khi đang dùng giả định minh họa, không xem đó là quy luật phổ quát.

## 1. Từ mã nguồn đến các thao tác của máy

Xét hàm tính tổng trên một mảng số:

```ts
function sum(values: Float64Array): number {
  let total = 0;
  for (let i = 0; i < values.length; i++) {
    total += values[i]!;
  }
  return total;
}
```

Đối với người lập trình, hàm này gồm một vòng lặp, thao tác đọc phần tử và cộng dồn. Đối với môi trường thực thi, công việc có thể đi qua những lớp sau:

```mermaid
flowchart TD
    A["Mã nguồn TypeScript"] --> B["Chuyển thành JavaScript"]
    B --> C["JavaScript engine: phân tích, thông dịch / JIT"]
    C --> D["Lệnh máy cho kiến trúc CPU mục tiêu"]
    D --> E["CPU: lấy, giải mã, thực thi lệnh"]
    E --> F["Thanh ghi và các phép toán"]
    E --> G["Lệnh truy cập dữ liệu: load / store"]
    G --> H["Cache, bộ nhớ ảo, RAM"]
    H --> G
```

Có ba điều quan trọng:

- **TypeScript không chạy trực tiếp như lệnh CPU.** Trong quy trình thông dụng, mã TypeScript được chuyển thành JavaScript; JavaScript engine mới quyết định cách thực thi, có thể dùng thông dịch và biên dịch JIT. Các engine và phiên bản khác nhau có thể đưa ra mã máy khác nhau.
- **Cùng một phép toán cấp cao có nhiều cách thực thi hợp lệ.** Engine có thể giữ biến cộng dồn trong thanh ghi, loại bỏ một số kiểm tra sau khi đã chứng minh an toàn, vector hóa một số phép toán hoặc từ bỏ một tối ưu khi giả định kiểu không còn đúng.
- **Lệnh máy và việc truy cập DRAM là hai cấp khác nhau.** Một lệnh load có thể được phục vụ bởi cache gần CPU; dữ liệu có thể đã nằm trong thanh ghi; hoặc CPU phải chờ nhiều cấp bộ nhớ. Không phải mỗi `values[i]` trong mã nguồn đều biến thành một lần đọc DRAM.

Với ngôn ngữ biên dịch trước như C/C++ hoặc Rust, nhiều quyết định ánh xạ xuống mã máy được thực hiện bởi trình biên dịch trước khi chương trình chạy. Nhưng CPU vẫn có quyền thực hiện vi kiến trúc ở phía dưới, bao gồm lấy lệnh trước, dự đoán nhánh và thực thi ngoài thứ tự trong giới hạn mô hình kiến trúc cho phép.

## 2. Lệnh load, store và thanh ghi

CPU tính toán chủ yếu trên dữ liệu nằm trong **thanh ghi** (*registers*) hoặc các toán hạng mà kiến trúc lệnh hỗ trợ. Trong một chương trình thông thường, dữ liệu lớn hơn dung lượng thanh ghi phải nằm ở một vùng bộ nhớ nào đó.

- **Load:** đưa giá trị từ địa chỉ bộ nhớ mà chương trình có quyền truy cập vào nơi CPU có thể tính toán, thường là thanh ghi.
- **Arithmetic/logic:** cộng, nhân, so sánh hoặc thực hiện các phép toán vector.
- **Store:** ghi một giá trị từ CPU về địa chỉ bộ nhớ theo quy tắc của kiến trúc và hệ thống bộ nhớ.

Ví dụ C giúp minh họa địa chỉ phần tử mảng liên tiếp:

```c
#include <stddef.h>
#include <stdint.h>

int32_t add_one(const int32_t *a, size_t i) {
    return a[i] + 1;
}
```

Nếu `sizeof(int32_t) == 4`, địa chỉ của phần tử thứ `i` được tính về mặt logic bằng:

```text
address(a[i]) = base_address(a) + i × 4 bytes
```

Một chuỗi lệnh **giả mã**, không phải kết quả biên dịch bảo đảm của một CPU cụ thể:

```text
LOAD    r1, [base + index * 4]   ; đọc a[i]
ADD     r1, r1, 1                ; cộng 1
RETURN  r1                       ; kết quả có thể nằm trong thanh ghi
```

Ở hàm chỉ trả về giá trị, **không cần** ghi phần tử đã tăng về mảng. Nếu ý định là sửa mảng, mã nguồn phải nói rõ:

```c
void increment_at(int32_t *a, size_t i) {
    a[i] += 1;
}
```

Khi đó, cách thực thi điển hình còn bao gồm thao tác **store** vào địa chỉ `a[i]`. Trình biên dịch có thể chọn một lệnh đọc–sửa–ghi đặc thù kiến trúc hoặc chuỗi lệnh khác. Không được suy ra sự nguyên tử hay an toàn khi nhiều luồng cùng ghi chỉ từ việc nhìn thấy một phép `+=` trong mã nguồn.

### Thanh ghi không đồng nghĩa với biến nguồn

Một biến `total` có thể được đặt trong thanh ghi suốt vòng lặp; đôi khi trình biên dịch phải đưa nó tạm ra bộ nhớ (*spill*) nếu thiếu thanh ghi hoặc do ràng buộc khác. CPU có thanh ghi nguyên, số thực và/hoặc vector tùy kiến trúc. Người lập trình thường không chỉ định trực tiếp biến nào bắt buộc vào thanh ghi; quyết định thuộc công cụ biên dịch, ABI và ngữ cảnh thực thi.

**Kết luận:** nhìn số dòng mã không đủ để biết chương trình phải tải bao nhiêu dữ liệu. Cần xét dữ liệu được truy cập, cách bố trí, trình biên dịch/runtime và số lần thao tác thực tế.

## 3. Địa chỉ ảo, trang bộ nhớ và TLB

Khi chạy trong hệ điều hành thông dụng, chương trình thường làm việc với **địa chỉ ảo** (*virtual addresses*). Địa chỉ này không nhất thiết là địa chỉ vật lý trên DRAM.

Hệ điều hành và phần cứng quản lý phép ánh xạ từ trang địa chỉ ảo đến trang vật lý. Một trang thông dụng trên nhiều hệ thống là **4 KiB**, nhưng kích thước trang khác nhau và các trang lớn cũng tồn tại.

```text
CPU tạo địa chỉ ảo
       │
       ▼
TLB tra cứu bản dịch địa chỉ gần đây
       │
       ├── TLB hit ──► đã có thông tin ánh xạ
       │
       └── TLB miss ─► tra cứu bảng trang (page walk)
                         │
                         ▼
               địa chỉ vật lý / kiểm tra quyền
                         │
                         ▼
                truy cập hệ thống cache/bộ nhớ
```

**TLB (Translation Lookaside Buffer)** lưu đệm thông tin dịch địa chỉ. Nếu vùng làm việc trải rộng qua quá nhiều trang và mẫu truy cập phân tán, tỷ lệ TLB miss có thể tăng. Khi đó CPU có thể phải thực hiện thêm thao tác tra bảng trang; một số cấu trúc phục vụ dịch địa chỉ cũng có cache riêng.

Không phải TLB miss luôn kéo theo đọc DRAM: dữ liệu bảng trang có thể có sẵn trong cache. Ngược lại, **page fault** khác với TLB miss: page fault phát sinh khi việc dịch hoặc quyền truy cập cần hệ điều hành xử lý, ví dụ trang chưa được ánh xạ phù hợp. Hai thuật ngữ này không nên dùng thay thế nhau.

### Vì sao quan trọng với Data Oriented Programming?

Một vòng lặp đi tuần tự qua một mảng số liên tiếp thường đi qua các trang theo cách có quy luật. Một đồ thị các đối tượng phân tán có thể đưa CPU đến nhiều trang khác nhau và làm tăng chi phí dịch địa chỉ. Tuy nhiên, không thể kết luận chính xác mức phạt chỉ từ sơ đồ dữ liệu: việc cấp phát, bộ quản lý bộ nhớ, kích thước trang và cache của hệ thống thực tế đều ảnh hưởng.

## 4. Phân cấp bộ nhớ: nhanh, gần và có giới hạn

Để giảm số lần chờ bộ nhớ ngoài chip, CPU hiện đại thường có nhiều cấp lưu trữ dữ liệu gần đơn vị thực thi:

| Thành phần | Vai trò khái quát | Lưu ý |
| --- | --- | --- |
| **Thanh ghi** | Giữ toán hạng và kết quả đang tính | Dung lượng rất nhỏ; nhanh nhưng phụ thuộc lệnh và luồng dữ liệu |
| **L1 cache** | Cache gần lõi CPU, thường tách lệnh và dữ liệu | Nhỏ, ưu tiên độ trễ thấp |
| **L2 cache** | Cache trung gian, thường lớn hơn L1 | Quy mô và mức chia sẻ tùy CPU |
| **L3 / Last-Level Cache** | Cache cấp cuối trước bộ nhớ chính, có thể dùng chung | Không phải mọi CPU đều có cùng số cấp |
| **DRAM** | Chứa phần lớn dữ liệu đang hoạt động | Dung lượng lớn; độ trễ thường cao hơn cache |
| **SSD / lưu trữ** | Dữ liệu lâu dài, không phải cache CPU | Được hệ điều hành/ứng dụng nạp vào bộ nhớ trước khi CPU xử lý thông thường |

Sơ đồ tư duy:

```text
         CPU
      Registers
          ⇅
       L1 cache
          ⇅
       L2 cache
          ⇅
   L3 / cache cuối
          ⇅
         DRAM
          ⇅
  Lưu trữ qua hệ điều hành
```

**Cache hit** là khi một yêu cầu truy cập được đáp ứng ở cấp cache đang xét. **Cache miss** là khi cấp đó không có dữ liệu và phải lấy từ cấp thấp hơn hoặc từ nơi khác trong hệ thống. Dữ liệu có thể chuyển giữa các cấp dưới dạng khối, không phải từng trường object theo ngữ nghĩa ứng dụng.

Độ trễ, băng thông và cấu trúc chia sẻ các cache phụ thuộc CPU. Không nên ghi nhớ một bảng “L1 luôn N chu kỳ, RAM luôn M chu kỳ” rồi dùng như giá trị phổ quát cho mọi nền tảng.

### Cache line: CPU thường chuyển dữ liệu theo khối

Trên **nhiều** CPU phổ biến, kích thước một cache line là **64 byte**. Dùng giả định đó cho ví dụ, nếu một mảng `Float64Array` chứa các số 64 bit liên tiếp thì một line 64 byte có chỗ cho:

\[
64\ \text{byte} \div 8\ \text{byte/phần tử} = 8\ \text{phần tử}.
\]

```text
Giả định: 1 cache line = 64 B, mảng căn đúng biên line

Địa chỉ ...       line số 0
                 ┌──────────────────────────────────────┐
Float64Array:    │ v0 v1 v2 v3 v4 v5 v6 v7              │
                 └──────────────────────────────────────┘
                   8 B mỗi phần tử

                 line số 1
                 ┌──────────────────────────────────────┐
                 │ v8 v9 v10 v11 v12 v13 v14 v15         │
                 └──────────────────────────────────────┘
```

Nếu đọc `v0`, phần cứng có thể nạp line chứa `v0 ... v7` về cache. Nếu vòng lặp đọc tiếp `v1` đến `v7`, nhiều truy cập có thể được đáp ứng từ line vừa có, tùy trạng thái cache và cạnh tranh với dữ liệu khác.

Ví dụ trên **không** bảo đảm mỗi 8 phần tử chỉ tốn đúng một lần truy cập vật lý: căn chỉnh, cơ chế prefetch, các mức cache, quyền ghi, chia sẻ nhiều lõi và việc thay thế line đều có thể làm tình hình phức tạp hơn.

## 5. Tính cục bộ thời gian và không gian

Hai khái niệm thường xuất hiện khi giải thích tốc độ truy cập:

- **Tính cục bộ không gian (spatial locality):** nếu đọc một địa chỉ, chương trình sớm đọc các địa chỉ gần đó.
- **Tính cục bộ thời gian (temporal locality):** nếu đọc một giá trị, chương trình sớm đọc lại chính giá trị đó.

Ví dụ đọc tuần tự:

```ts
function sumSequential(values: Float64Array): number {
  let total = 0;
  for (let i = 0; i < values.length; i++) {
    total += values[i]!;
  }
  return total;
}
```

Ví dụ đọc theo bước nhảy:

```ts
function sumWithStride(
  values: Float64Array,
  stride: number
): number {
  if (!Number.isSafeInteger(stride) || stride <= 0) {
    throw new Error("stride phải là số nguyên dương");
  }

  let total = 0;
  for (let i = 0; i < values.length; i += stride) {
    total += values[i]!;
  }
  return total;
}
```

Nếu `stride = 1`, hai hàm quét mọi phần tử. Nếu `stride = 16`, hàm thứ hai **chỉ lấy một phần nhỏ của tập dữ liệu** nên không thể đem thời gian chạy của nó so với `sumSequential` rồi kết luận nhanh/chậm trên cùng công việc. Để nghiên cứu ảnh hưởng của locality, cần thiết kế workload có cùng số lượng phép tính và phạm vi phần tử hợp lý, chẳng hạn truy cập toàn bộ tập theo các thứ tự khác nhau.

Trong mã có đối tượng lồng nhau, thao tác `order.lines[i].unitPriceVnd` có thể cần truy theo một hoặc nhiều tham chiếu trước khi lấy giá trị. Với mảng số liên tiếp, vòng lặp có thể đọc qua vùng bộ nhớ đều đặn hơn. Nhưng JavaScript engine có thể tối ưu object shapes và truy cập thuộc tính; dữ liệu đối tượng không nhất thiết phân tán hoàn toàn theo cách ta vẽ.

### Truy cập ngẫu nhiên và phụ thuộc dữ liệu

Một chuỗi liên kết có thể buộc bước sau chờ kết quả load bước trước:

```text
đọc node A.next
      ↓
biết địa chỉ node B
      ↓
đọc node B.next
      ↓
biết địa chỉ node C
```

Đây là **phụ thuộc dữ liệu**. CPU khó thực hiện sớm một phép tải tiếp theo khi chưa biết địa chỉ của nó. Trong vòng quét mảng tuần tự, địa chỉ các phần tử kế tiếp dễ dự đoán hơn; phần cứng có thể prefetch hoặc duy trì nhiều yêu cầu bộ nhớ đang chờ, tùy kiến trúc.

Kết quả phụ thuộc quy mô tập dữ liệu. Một danh sách liên kết nhỏ nằm trọn trong cache có thể đáp ứng rất nhanh; mảng cực lớn với truy cập phức tạp chưa chắc tốt hơn trong mọi phép toán.

## 6. Đọc dữ liệu là một phần của chi phí thuật toán

Độ phức tạp `O(n)` nói rằng số thao tác tăng tỷ lệ với `n` theo mô hình phân tích. Nó **không** cho biết mỗi thao tác phải di chuyển bao nhiêu byte hoặc chờ bao lâu.

Hai thuật toán cùng `O(n)` có thể khác nhau ở:

- **Lượng dữ liệu đọc thực tế:** chỉ một trường cần thiết hay cả các trường không dùng?
- **Số cache line / trang bộ nhớ được chạm đến:** dữ liệu liên tiếp hay phân tán?
- **Số phép truy cập phụ thuộc nhau:** CPU có thể chạy chồng các load không?
- **Số lần cấp phát, kiểm tra kiểu hoặc tra cứu thuộc tính:** chi phí runtime.
- **Bộ nhớ ghi và số vùng phải giữ nhất quán:** đặc biệt quan trọng khi nhiều lõi.

Khái niệm **working set** là phần dữ liệu mà chương trình thực sự sử dụng trong một khoảng thời gian. Nếu working set nằm gọn trong một cấp cache, chương trình có thể nhanh hơn so với khi liên tục đẩy dữ liệu ra/vào cấp đó. Tuy nhiên, dung lượng cache danh nghĩa không đồng nghĩa toàn bộ đều dành riêng cho một hàm; hệ điều hành, luồng khác và ứng dụng khác cùng sử dụng tài nguyên.

### Một ví dụ định lượng có điều kiện

Giả sử một công việc chỉ cần đọc trường `price` 8 byte của **1.000.000 dòng**. Nếu dùng một biểu diễn cột liên tiếp:

```text
1.000.000 × 8 B = 8.000.000 B ≈ 7,63 MiB
```

Đó là **lượng dữ liệu phần tử tối thiểu của cột** (chưa kể overhead và những cấp cache trung gian); không phải cam kết về byte thực sự di chuyển giữa CPU và DRAM. Trong một cấu trúc mỗi dòng chứa nhiều trường, lượng dữ liệu được đưa vào cache có thể lớn hơn nếu các trường không cần thiết nằm cùng cache line hoặc việc lấy giá phải theo nhiều tham chiếu. Muốn biết sự khác biệt thực, cần đo trên biểu diễn được chọn.

## 7. AoS và SoA: thay đổi những byte CPU phải chạm vào

**Array of Structures (AoS)** nhóm các trường của cùng một bản ghi. **Structure of Arrays (SoA)** nhóm các giá trị của cùng một trường.

Ví dụ mô phỏng chuyển động: mỗi thực thể có tọa độ `x`, `y` và vận tốc `vx`, `vy`. Tác vụ chỉ cần cộng `x += vx * deltaTime`.

AoS ở mức ý niệm:

```text
entity 0: x0 y0 vx0 vy0
entity 1: x1 y1 vx1 vy1
entity 2: x2 y2 vx2 vy2
...
```

SoA:

```text
x:  [x0, x1, x2, ...]
y:  [y0, y1, y2, ...]
vx: [vx0, vx1, vx2, ...]
vy: [vy0, vy1, vy2, ...]
```

Trong SoA, một vòng quét chỉ cần đọc liên tục `x` và `vx`; có thể không phải tải `y` và `vy` vào cache cho tác vụ này.

### Ví dụ TypeScript dễ chạy và so sánh tính đúng

```ts
type Particle = {
  x: number;
  y: number;
  vx: number;
  vy: number;
};

function stepAoS(
  particles: readonly Particle[],
  dt: number
): Particle[] {
  return particles.map((p) => ({
    ...p,
    x: p.x + p.vx * dt,
  }));
}

type ParticlesSoA = Readonly<{
  x: Float64Array;
  y: Float64Array;
  vx: Float64Array;
  vy: Float64Array;
}>;

function stepSoA(
  p: ParticlesSoA,
  dt: number
): ParticlesSoA {
  const n = p.x.length;
  if (
    p.y.length !== n ||
    p.vx.length !== n ||
    p.vy.length !== n
  ) {
    throw new Error("Các cột phải cùng số phần tử");
  }

  const nextX = new Float64Array(n);
  for (let i = 0; i < n; i++) {
    nextX[i] = p.x[i]! + p.vx[i]! * dt;
  }

  // Các cột không đổi được chia sẻ có chủ đích.
  // Bên nhận phải tuân thủ hợp đồng không ghi vào các cột này.
  return { ...p, x: nextX };
}

const aoS: readonly Particle[] = [
  { x: 1, y: 2, vx: 3, vy: 0 },
  { x: 5, y: 6, vx: -1, vy: 2 },
];

const soA: ParticlesSoA = {
  x: new Float64Array([1, 5]),
  y: new Float64Array([2, 6]),
  vx: new Float64Array([3, -1]),
  vy: new Float64Array([0, 2]),
};

const afterAoS = stepAoS(aoS, 2);
const afterSoA = stepSoA(soA, 2);

console.log(afterAoS.map((p) => p.x)); // [7, 3]
console.log(Array.from(afterSoA.x));   // [7, 3]
```

Hai hàm có cùng kết quả theo `x` cho đầu vào minh họa. Cả hai tạo kết quả mới để không sửa tọa độ gốc. `stepAoS` tạo một object mới cho **mọi** particle; `stepSoA` tạo một buffer `x` mới và dùng lại các buffer `y`, `vx`, `vy`. Đó là hai chính sách cấp phát khác nhau, không chỉ khác cách xếp byte.

Nếu tác vụ được cho phép sở hữu độc quyền các buffer và **không** cần giữ phiên bản cũ, có thể dùng cập nhật SoA tại chỗ:

```ts
function stepXInPlace(
  x: Float64Array,
  vx: Float64Array,
  dt: number
): void {
  if (x.length !== vx.length) {
    throw new Error("Kích thước không khớp");
  }

  for (let i = 0; i < x.length; i++) {
    x[i] = x[i]! + vx[i]! * dt;
  }
}
```

Hàm này **thay đổi dữ liệu đầu vào**, vì vậy chỉ nên dùng khi hợp đồng thể hiện rõ quyền ghi, vòng đời buffer và việc không có reader nào cần snapshot cũ. Đây là lý do tối ưu bộ nhớ phải đi cùng phân tích sở hữu/aliasing; `subarray()` tạo view cùng buffer, còn `slice()` của `TypedArray` sao chép phần tử.

### Không xem AoS/SoA là một công thức tuyệt đối

| Câu hỏi | AoS có thể phù hợp hơn | SoA có thể phù hợp hơn |
| --- | --- | --- |
| Luồng đọc cần gì? | Đọc nhiều trường của từng thực thể | Quét một vài trường của nhiều thực thể |
| Cần thêm/xóa thực thể? | Có thể biểu diễn thuận tiện bằng object | Cần cập nhật cùng vị trí trên nhiều cột |
| Truy cập ngẫu nhiên một thực thể? | Dễ lấy đủ dữ liệu liên quan | Có thể cần nhiều lượt truy cập đến các cột |
| Có một vòng lặp số lặp lại nhiều lần? | Vẫn có thể đủ nhanh | Đáng thử vì dữ liệu liên tiếp và kiểu đồng nhất |
| Nguồn từ JSON / DB? | Có thể gần với hình dạng ban đầu | Có chi phí chuyển đổi và đồng bộ |
| Cần SIMD? | Tùy cách bố trí thực tế | Cột số liên tiếp thường thuận lợi hơn |

Trong JavaScript, mảng các object **không bảo đảm** có layout vật lý giống một C `struct[]`. Nó là biểu diễn AoS ở cấp logic; runtime có thể đặt thông tin, phần tử và đối tượng ở những vùng nhớ khác nhau. Ngược lại, `Float64Array` lưu các phần tử số trong vùng bộ nhớ liên tiếp có kích thước phần tử xác định, nhưng chi phí truy cập vẫn phụ thuộc engine và kiến trúc.

## 8. Lệnh điều khiển: nhánh, phụ thuộc và SIMD

Không phải chỉ cache mới ảnh hưởng hiệu năng. CPU còn phải thực thi các nhánh, phép toán và các chuỗi phụ thuộc.

### Rẽ nhánh và dự đoán nhánh

```ts
function sumPositive(values: Float64Array): number {
  let total = 0;
  for (let i = 0; i < values.length; i++) {
    if (values[i]! > 0) {
      total += values[i]!;
    }
  }
  return total;
}
```

Một CPU có thể **dự đoán nhánh** để tiếp tục thực thi trong khi chưa xác định kết quả điều kiện. Nếu dự đoán sai, một phần công việc đầu cơ phải bị loại bỏ và luồng lệnh được điều chỉnh. Mẫu dữ liệu có điều kiện khó dự đoán đôi khi làm vòng lặp chậm hơn; tuy nhiên, trình biên dịch có thể chuyển điều kiện thành các phép chọn không nhánh tùy trường hợp.

Không nên “tối ưu” bằng cách loại bỏ kiểm tra nghiệp vụ hoặc thay đổi thuật toán khi chưa xác minh tính đúng và đo hiệu quả. Số nhánh trong mã nguồn không tương đương số lệnh branch thực tế.

### Phụ thuộc dữ liệu và khả năng song song trong CPU

Vòng cộng dồn:

```text
total_1 = total_0 + v0
total_2 = total_1 + v1
total_3 = total_2 + v2
```

Có chuỗi phụ thuộc giữa các kết quả. Trình biên dịch có thể dùng nhiều biến cộng dồn, unroll vòng lặp hoặc vector hóa khi quy tắc ngữ nghĩa số cho phép. Với số thực, đổi thứ tự cộng có thể làm kết quả bit-level khác do làm tròn; ngôn ngữ và chế độ biên dịch quyết định phép biến đổi nào hợp lệ.

### SIMD: một lệnh thao tác trên nhiều phần tử

**SIMD (Single Instruction, Multiple Data)** xử lý một phép toán với nhiều phần tử dữ liệu trong các lane của thanh ghi vector. Ví dụ về mặt ý niệm, thanh ghi vector chứa bốn số:

```text
a = [1, 2, 3, 4]
b = [5, 6, 7, 8]
a+b → [6, 8, 10, 12]
```

Số lane, độ rộng vector và bộ lệnh tùy CPU. SoA thường giúp các phần tử cần xử lý nằm gần nhau, tạo điều kiện để compiler phát sinh load vector hoặc auto-vectorize. Nhưng **chỉ dùng `TypedArray` không bảo đảm JavaScript engine phát lệnh SIMD**, và không phải vòng lặp nào cũng dễ vector hóa (phụ thuộc dữ liệu, nhánh, kiểu số, điều kiện căn chỉnh hoặc quy tắc tính toán có thể cản trở).

**ECS (Entity–Component–System)** và **batch processing** thường tổ chức các system theo nhóm component và tập dữ liệu cần quét. Những mẫu truy cập đó có thể hỗ trợ cache và SIMD, nhưng tên kiến trúc tự nó không tạo ra tăng tốc. Cần xem system thực sự đọc những trường nào và kiểm tra mỗi phép chuyển dữ liệu.

## 9. Đọc và ghi trên nhiều lõi: cache coherence không phải khóa

Khi nhiều lõi CPU cùng dùng bộ nhớ chia sẻ, mỗi lõi có thể có cache riêng. Hệ thống phần cứng cần một **giao thức nhất quán cache** (*cache coherence*) để các lõi phối hợp quyền sở hữu/phiên bản cache line khi đọc và ghi.

Điều này không có nghĩa mọi luồng tự nhìn thấy mọi thao tác ở cùng thứ tự, cũng không làm các phép đọc–sửa–ghi nhiều bước trở thành nguyên tử.

Giả sử hai luồng cùng muốn cộng 1 vào một biến đếm:

```text
Giá trị ban đầu count = 0

Luồng A: đọc count = 0
Luồng B: đọc count = 0
Luồng A: tính 1
Luồng B: tính 1
Luồng A: ghi 1
Luồng B: ghi 1

Kết quả có thể là 1 thay vì 2 nếu không phối hợp.
```

Để đảm bảo kết quả đúng, cần cơ chế đồng bộ theo ngôn ngữ/runtime, chẳng hạn mutex, atomic read-modify-write hoặc một kiến trúc mỗi dữ liệu chỉ có một writer.

Trong JavaScript, mã đồng bộ trên một event loop không có nghĩa tất cả các trường hợp đồng thời đều được giải quyết: các thao tác bất đồng bộ có thể xen kẽ sau `await`; khi dùng Worker và `SharedArrayBuffer`, các vùng nhớ thực sự có thể được chia sẻ giữa các agent.

### Ví dụ nguyên tử với SharedArrayBuffer

```ts
// Trong môi trường hỗ trợ SharedArrayBuffer và Atomics.
// Một Int32Array có thể truy cập từ nhiều worker trên cùng buffer.
const shared = new SharedArrayBuffer(4);
const counter = new Int32Array(shared);

Atomics.add(counter, 0, 1);
Atomics.add(counter, 0, 1);

console.log(Atomics.load(counter, 0)); // 2
```

`Atomics.add` đảm bảo thao tác đọc–sửa–ghi nguyên tử theo mô hình bộ nhớ của JavaScript đối với phần tử được hỗ trợ. Ví dụ trên chỉ chạy hai phép cộng tuần tự để minh họa API; một bài thử đa worker thực tế còn cần tạo worker, chia sẻ buffer và chờ chúng hoàn thành.

**Atomics không tự bảo vệ mọi cấu trúc liên quan.** Nếu một quyết định kinh doanh cần kiểm tra hai trường rồi cập nhật ba trường như một giao dịch, một phép `Atomics.add` trên một ô không đủ. Cần chọn ranh giới và giao thức đồng bộ phù hợp.

### False sharing

Hai luồng có thể ghi **hai biến khác nhau** nhưng các biến đó vô tình nằm cùng một cache line. Khi mỗi lõi liên tục ghi, line có thể phải chuyển quyền sở hữu hoặc bị vô hiệu hóa nhiều lần dù hai luồng không tranh chấp cùng giá trị logic. Hiện tượng này gọi là **false sharing**.

Giải pháp có thể gồm phân vùng dữ liệu theo luồng, làm việc trên buffer riêng rồi hợp nhất, hoặc căn chỉnh/padding các vùng ghi trong môi trường cho phép kiểm soát layout. Đổi lại, padding làm tăng bộ nhớ và có thể giảm tính cục bộ cho các phép đọc khác; phải đo trước khi áp dụng.

## 10. Giao điểm giữa dữ liệu bất biến và khả năng tận dụng cache

Tính bất biến giúp người lập trình biết reader đang dùng phiên bản nào. Nhưng “bất biến” không phải một hiệu ứng phần cứng trực tiếp:

- **Snapshot bất biến** cho phép nhiều reader chia sẻ cùng dữ liệu mà không có writer sửa nó giữa lúc đọc, nếu hợp đồng được thực thi.
- **Copy-on-write/structural sharing** tạo bản mới ở vùng thay đổi và giữ lại phần không đổi. Điều đó giảm số object cần sao chép nhưng cũng cần xét locality của các node.
- **Buffer mutable do một task sở hữu độc quyền** có thể nhanh và đơn giản hơn khi xử lý một lô lớn. Sau khi hoàn tất và công bố, reader có thể xem nó như snapshot chỉ đọc theo hợp đồng.
- **Cấu trúc persistent** giữ được nhiều phiên bản nhưng có thể tạo thêm mức truy cập gián tiếp. Tác động lên cache phải được đo cùng nhu cầu lưu lịch sử.

Ví dụ một pipeline:

```text
Dữ liệu đầu vào có hợp đồng
      │
      ▼
Chuyển thành các cột số khi cần
      │
      ▼
Task A sở hữu riêng buffer đầu ra
      │  ghi một lượt theo batch
      ▼
Kết thúc pha ghi, công bố phiên bản
      │
      ├── Reader báo cáo quét dữ liệu
      └── Reader mô phỏng / hệ thống hiển thị
```

Điểm quan trọng là **ranh giới chuyển quyền sở hữu và thời điểm công bố**, không phải biến mọi phép toán thành thao tác cấp phát mới. Nếu các buffer thực sự được chia sẻ đồng thời giữa worker, việc công bố dữ liệu còn cần đồng bộ bộ nhớ đúng theo môi trường thực thi.

## 11. Cách đo để tránh tối ưu theo trực giác

Một benchmark hữu ích không chỉ đo thời gian chạy vòng lặp. Nó phải phản ánh **khối lượng công việc mà ứng dụng thật cần làm**.

### Bước 1 — Giữ kết quả đúng và công việc tương đương

Trước khi so sánh AoS và SoA, chạy cùng dữ liệu, cùng công thức, cùng quy tắc số và xác minh các kết quả bằng nhau. Với số thực, cần xác định độ sai lệch chấp nhận được nếu một phiên bản thay đổi thứ tự cộng; đừng dùng benchmark như lý do bỏ qua sai khác nghiệp vụ.

Nếu một phiên bản chỉ đọc 1/16 phần tử, nó không thể được so trực tiếp với phiên bản đọc toàn bộ dữ liệu.

### Bước 2 — Đo cả chuyển đổi và sử dụng

```text
Phương án A: tạo AoS → xử lý AoS N lần
Phương án B: tạo AoS → chuyển sang SoA → xử lý SoA N lần

Tổng thời gian = tạo/chuẩn hóa + chuyển đổi + xử lý + chi phí đồng bộ
```

Nếu dữ liệu đã được lưu tự nhiên dưới dạng cột thì chi phí chuyển đổi có thể không xuất hiện ở runtime cần đo. Ngược lại, nếu mỗi request đều nhận JSON object, việc bỏ chi phí dựng SoA khỏi phép đo sẽ làm kết luận quá lạc quan.

### Bước 3 — Kiểm soát các biến gây nhiễu

- Làm nóng (warm-up) phù hợp cho engine JIT; không xem một lượt đầu tiên là đại diện.
- Chạy nhiều lượt, công bố phân bố kết quả thay vì một con số tốt nhất.
- Sử dụng dữ liệu đủ lớn và phân bố giá trị giống thực tế; thử cả tập vừa cache và vượt cache.
- Kiểm tra ảnh hưởng garbage collector, cấp phát, bộ nhớ và các tác vụ khác chạy cùng máy.
- Bảo đảm kết quả thực sự được sử dụng để tránh công cụ tối ưu loại bỏ phép tính không có tác động quan sát được.
- So sánh trên cùng runtime, kiến trúc CPU và điều kiện môi trường; ghi lại các phiên bản quan trọng.
- Khi có công cụ phù hợp, dùng profiler và hardware performance counters để quan sát cache miss, nhánh, băng thông hoặc chi phí allocation. Chú ý phương pháp lấy mẫu và giới hạn quyền truy cập công cụ.

### Bước 4 — Đặt câu hỏi phần cứng cụ thể

| Quan sát thực tế | Giả thuyết nên kiểm chứng | Hướng thử |
| --- | --- | --- |
| Quét một cột trong nhiều object chậm | Đang tải dữ liệu không dùng hoặc truy theo nhiều tham chiếu | Thử phép chiếu cột SoA và đo cả chuyển đổi |
| Thời gian tăng mạnh khi dữ liệu lớn | Working set vượt cache hoặc nhiều page/TLB miss | Thử kích thước mảng khác nhau, profiler |
| Duyệt con trỏ ngẫu nhiên chậm | Có các load phụ thuộc và cache miss | Thử index/mảng liên tiếp, giữ thuật toán đúng |
| Nhiều worker ghi các vùng gần nhau chậm | False sharing hoặc tranh chấp băng thông | Thử tách vùng ghi, hợp nhất sau |
| Vòng lặp có nhiều nhánh khó dự đoán | Branch misprediction | Thử phân nhóm dữ liệu, thuật toán không đổi nghĩa |
| SoA nhanh trong vòng lặp nhưng chậm tổng thể | Chi phí chuyển đổi/cấp phát lớn | Đo toàn bộ pipeline và số lượt quét |

**Mọi hàng là một giả thuyết**, không phải chẩn đoán chắc chắn. Profiler và phép đo phải xác nhận nguyên nhân trước khi thay đổi kiến trúc.

## 12. Bài tập xuyên suốt: xử lý một triệu đơn vị dữ liệu

Giả sử hệ thống mô phỏng có **1.000.000 particle**. Mỗi particle chứa `x`, `y`, `vx`, `vy` dưới dạng bốn số 64 bit. Mỗi tick cần cập nhật `x` và `y`.

### Ước lượng dữ liệu số

Lượng dữ liệu **phần tử thuần**, bỏ qua object/header/alignment:

\[
1{,}000{,}000 \times 4 \times 8
= 32{,}000{,}000\ \text{byte}
\approx 30{,}5\ \text{MiB}.
\]

Đây là lượng payload của bốn cột `Float64Array`. Một triệu object JavaScript có thể cần nhiều hơn vì còn tham chiếu, header và cách engine lưu object; không thể suy ra đúng dung lượng AoS object từ phép tính 32 MB.

Nếu chỉ cập nhật `x`, SoA cho phép vòng lặp tập trung vào cột `x` và `vx`. Nếu cập nhật cả `x` và `y`, cả bốn cột có thể được dùng. Lợi thế của SoA thay đổi theo **những trường thực sự được đọc và ghi**.

### Hỏi trước khi tối ưu

1. Có cần giữ `x` ở tick trước để hệ thống khác đọc không? Nếu có, cần double buffering, snapshot hoặc chính sách phiên bản.
2. Các particle được xử lý độc lập hay có tương tác lẫn nhau? Tương tác gần nhau và tìm hàng xóm có thể làm mẫu truy cập khác hẳn quét cột liên tiếp.
3. Có thể chia batch theo khoảng chỉ số không chồng lấn không? Nếu được, mỗi task có thể viết vùng riêng.
4. Những component nào được ECS system đọc? Nếu rendering chỉ cần vị trí, không cần nạp toàn bộ dữ liệu vật lý vào pipeline render.
5. Chi phí chuyển đổi dữ liệu từ hệ thống lưu trữ/API sang buffer số xuất hiện bao nhiêu lần?
6. Có thử nghiệm tính đúng trước/sau khi chuyển sang phép toán SIMD không, nhất là với quy tắc tính số thực?

Đây là ví dụ để lập giả thuyết về bộ nhớ; không có dữ liệu benchmark nên **không thể kết luận** SoA nhanh hơn một số lần cố định.

## 13. Bài tập tự luyện và câu hỏi phản tư

**Bài 1 — Load/store.** Với `a[i] += 1` trong C, giải thích những thao tác đọc và ghi có thể xảy ra. So sánh với `return a[i] + 1`. Vì sao không thể kết luận một câu lệnh C ứng với đúng ba lệnh máy trong mọi bản biên dịch?

**Bài 2 — Cache line.** Giả định line 64 byte, mỗi phần tử `Float64Array` là 8 byte, mảng căn đúng biên line. Có bao nhiêu phần tử vừa một line? Một mảng 1.024 phần tử chiếm bao nhiêu byte payload và tối thiểu bao nhiêu line lý tưởng nếu quét toàn bộ? *Đáp án kiểm tra:* 8 phần tử/line, 8.192 byte, 128 line (chỉ tính payload và giả định căn chỉnh đã nêu).

**Bài 3 — Quy trình dịch địa chỉ.** Phân biệt **TLB miss**, **cache miss** và **page fault**. Vì sao ba hiện tượng này không thể gộp thành “CPU phải đọc RAM”?

**Bài 4 — AoS/SoA.** Xét tập particle với `x`, `y`, `vx`, `vy`. Hãy viết hai phương án cập nhật chỉ `x`, một dùng mảng object, một dùng `Float64Array`. Nêu các quy tắc giữ cột cùng chỉ số thuộc cùng particle và quyền sở hữu buffer.

**Bài 5 — Đếm byte có điều kiện.** Với 1.000.000 phần tử `Float64`, cột `x` có bao nhiêu byte payload? Nếu quét `x` và `vx` thì tổng payload của hai cột là bao nhiêu? *Đáp án:* 8.000.000 byte mỗi cột; 16.000.000 byte hai cột, không phải con số băng thông DRAM thực đo.

**Bài 6 — Đồng thời.** Hai worker muốn cộng vào hai biến đếm khác nhau trên cùng `SharedArrayBuffer`. Phân biệt tranh chấp logic, lost update và false sharing. Khi nào cần `Atomics`, khi nào nên phân vùng hoặc buffer riêng?

**Bài 7 — Đo hiệu năng.** Thiết kế benchmark để kiểm tra câu “SoA tốt hơn AoS khi xử lý lặp lại trên hai trường”. Viết rõ khối lượng dữ liệu, phép tính tương đương, số lượt quét, warm-up, chi phí chuyển đổi và cách xác minh đầu ra. Kết quả đo nào sẽ khiến bạn quyết định **không** chuyển sang SoA?

## Ghi nhớ

Một dòng mã nguồn không tương ứng với một lần truy cập DRAM. Đường đi từ mã đến giá trị mà CPU xử lý gồm **runtime/trình biên dịch, lệnh máy, thanh ghi, địa chỉ ảo, TLB, các cấp cache và bộ nhớ chính**. Hiệu năng phụ thuộc vào những byte được chạm đến, mẫu truy cập, phụ thuộc dữ liệu, nhánh, băng thông, quyền ghi và khả năng chia sẻ của nhiều lõi.

Tư duy **Data Oriented Programming** giúp chọn biểu diễn theo hợp đồng sử dụng: dữ liệu nên được đặt để các phép xử lý quan trọng có thể đọc và ghi những trường cần thiết một cách thuận tiện, nhất quán và đo được. **AoS, SoA, ECS, batch hay SIMD là công cụ, không phải mục tiêu tự thân.** Hãy bảo đảm tính đúng và quyền sở hữu dữ liệu trước, lập giả thuyết về phần cứng sau, rồi đo toàn bộ pipeline để quyết định có tối ưu hay không.
