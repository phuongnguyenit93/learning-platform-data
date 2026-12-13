# Giới thiệu SIMD và xử lý nhiều phần tử trong một lệnh

Khi phải tính toán trên hàng triệu phần tử, cách bố trí dữ liệu và cách CPU thực hiện lệnh có thể ảnh hưởng mạnh đến hiệu năng. **SIMD** (*Single Instruction, Multiple Data*) là kỹ thuật thực hiện **cùng một phép toán trên nhiều phần tử dữ liệu** trong một thao tác vector. Đây là một trong những công cụ giúp xử lý theo lô hiệu quả hơn, nhưng SIMD không tự giải quyết mọi vấn đề về truy cập bộ nhớ, thuật toán hay đồng thời.

Bài thuộc chương **Mô hình phần cứng** của module **DATA_ORIENTED_PROGRAMMING**. Theo phạm vi module, chúng ta vừa quan tâm đến hợp đồng và biểu diễn dữ liệu dễ hiểu, vừa xem xét bộ nhớ, tính cục bộ, ECS, xử lý theo lô và SIMD. Bài này xây dựng mô hình tư duy về SIMD, minh họa bằng số học mảng và mã C++/TypeScript, sau đó trình bày cách áp dụng có kiểm chứng mà không đánh đổi tính đúng đắn.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích SIMD là gì và phân biệt nó với xử lý từng phần tử, đa luồng và GPU.
2. Hiểu **lane**, **thanh ghi vector**, **độ rộng vector**, thao tác **load / compute / store** và giới hạn do bộ nhớ.
3. Nhận ra những vòng lặp dễ và khó vector hóa: phép toán độc lập, truy cập liên tiếp, nhánh điều kiện, phụ thuộc vòng lặp, gather/scatter.
4. Viết ví dụ xử lý bốn số `float32` bằng lệnh vector và xử lý chính xác phần tử còn thừa (*tail*).
5. Hiểu vì sao **AoS/SoA**, TypedArray, ECS và batch có thể hỗ trợ SIMD nhưng **không bảo đảm** SIMD sẽ được sử dụng.
6. Thiết kế kiểm thử về kết quả số, giới hạn kiểu dữ liệu và cách benchmark trước khi tối ưu.

## 2. Từ một phần tử đến nhiều phần tử

Xét hai mảng số và yêu cầu cộng từng cặp:

~~~text
a = [1, 2, 3, 4, 5, 6, 7, 8]
b = [9, 8, 7, 6, 5, 4, 3, 2]

out[i] = a[i] + b[i]
out    = [10, 10, 10, 10, 10, 10, 10, 10]
~~~

Ở cách tính *scalar* (vô hướng), ta hình dung CPU xử lý một phần tử mỗi lần:

~~~text
Lần 1: out[0] = a[0] + b[0]
Lần 2: out[1] = a[1] + b[1]
Lần 3: out[2] = a[2] + b[2]
Lần 4: out[3] = a[3] + b[3]
...
~~~

Với SIMD có **bốn lane số thực 32 bit**, một lệnh cộng vector có thể cộng bốn cặp phần tử cùng lúc ở mức thao tác vector:

~~~text
Vector a:    [1 | 2 | 3 | 4]
Vector b:    [9 | 8 | 7 | 6]
             ---------------
Vector out: [10 |10 |10 |10]

Vector a:    [5 | 6 | 7 | 8]
Vector b:    [5 | 4 | 3 | 2]
             ---------------
Vector out: [10 |10 |10 |10]
~~~

**Ý nghĩa của “một lệnh”:** một chỉ thị vector mô tả phép cộng trên nhiều phần tử; không có nghĩa tất cả dữ liệu được tải từ RAM, tính toán và ghi ra chỉ trong **một chu kỳ xung nhịp**. Độ trễ, thông lượng và số vi thao tác bên trong còn tùy kiến trúc CPU, đơn vị thực thi và trạng thái bộ nhớ.

### Bốn khái niệm cốt lõi

| Khái niệm | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Lane** | Một vị trí chứa phần tử trong vector | Lane 0, 1, 2, 3 của vector bốn `float32`. |
| **Vector register** | Thanh ghi dùng để giữ nhiều phần tử cùng lúc | Một thanh ghi 128 bit giữ 4 × 32 bit. |
| **Vector width** | Tổng số bit xử lý ở dạng vector | 128, 256, 512 bit trên một số tập lệnh. |
| **Vector instruction** | Một thao tác áp dụng cho nhiều lane | Cộng, nhân, so sánh, dịch bit, chọn theo mask. |

Số lane phụ thuộc cả **độ rộng vector** và **kiểu phần tử**:

\[
\text{số lane} = \frac{\text{độ rộng vector (bit)}}{\text{số bit mỗi phần tử}}.
\]

Ví dụ với vector 128 bit: 4 lane số `float32` hoặc 2 lane số `float64`; với phép toán số nguyên 8 bit, cùng 128 bit chứa 16 phần tử. Khả năng thực hiện phép toán cụ thể còn phụ thuộc tập lệnh; không phải mọi CPU đều hỗ trợ mọi tổ hợp kiểu và thao tác.

## 3. SIMD nằm ở đâu trong mô hình CPU?

SIMD là **song song dữ liệu bên trong một luồng thực thi**. CPU vẫn phải lấy dữ liệu từ bộ nhớ, giải mã/phát lệnh, thực hiện phép toán và ghi kết quả.

~~~mermaid
flowchart LR
    A["Bộ nhớ / cache: mảng liên tiếp"] --> B["Load vector"]
    B --> C["Thanh ghi vector: nhiều lane"]
    C --> D["Vector ALU: một phép toán theo lane"]
    D --> E["Store vector"]
    E --> F["Bộ nhớ / cache: kết quả"]
~~~

Trong thực tế:

- **Load / store** thường là phần quan trọng của chi phí, đặc biệt với mảng lớn.
- **Cache** giúp truy cập dữ liệu gần CPU hơn bộ nhớ chính khi dữ liệu có tính cục bộ tốt.
- **Thanh ghi vector** cho phép xử lý nhiều giá trị mà không cần đọc/ghi từng giá trị giữa các bước.
- **Đơn vị thực thi** có giới hạn thông lượng; CPU có thể thực hiện nhiều loại lệnh, nhưng không có bảo đảm “k lệnh scalar sẽ được thay bằng đúng một lệnh chạy nhanh gấp k lần”.

Một cache line trên nhiều CPU phổ biến có kích thước **64 byte**, nhưng đây không phải hằng số của mọi phần cứng. Đọc tuần tự các phần tử nằm gần nhau giúp bộ nhớ và cache dễ hoạt động hiệu quả hơn so với truy cập nhảy ngẫu nhiên nhiều địa chỉ.

### Phân biệt song song dữ liệu và song song tác vụ

| Kỹ thuật | Đơn vị song song | Ví dụ |
| --- | --- | --- |
| **Scalar loop** | Thường biểu diễn một phép toán mỗi phần tử ở mức mã nguồn | Cộng từng phần tử mảng. |
| **SIMD** | Một thao tác áp dụng cho nhiều lane dữ liệu | Cộng bốn hoặc tám cặp số mỗi thao tác vector. |
| **Đa luồng** | Nhiều luồng chạy những vùng công việc khác nhau | Mỗi thread xử lý một phần mảng. |
| **GPU** | Rất nhiều nhóm luồng/đơn vị xử lý theo mô hình song song thích hợp | Shader xử lý hàng triệu pixel hoặc phép tính ma trận. |

**SIMD và đa luồng có thể kết hợp.** Ví dụ bốn thread xử lý bốn vùng dữ liệu riêng; bên trong từng thread, compiler dùng SIMD để tính nhiều phần tử cùng lúc. Tuy nhiên cần tránh nhiều thread ghi vào cùng một vùng đệm không được đồng bộ.

GPU cũng dựa trên các cơ chế thực thi đồng dạng trên nhiều phần tử/luồng, nhưng mô hình lập trình và chi phí chuyển dữ liệu khác CPU SIMD. Không đồng nhất SIMD của CPU với GPU hay khẳng định mọi workload đều thích hợp cho GPU.

## 4. Những tập lệnh SIMD thường gặp

SIMD là **khái niệm chung**; từng kiến trúc có tập lệnh riêng:

| Nền tảng / họ tập lệnh | Độ rộng điển hình | Ghi chú |
| --- | --- | --- |
| x86 **SSE** | 128 bit | Ví dụ bốn phép cộng `float32` trong một vector. |
| x86 **AVX / AVX2** | 256 bit cho nhiều thao tác | AVX hỗ trợ vector floating-point; AVX2 mở rộng nhiều thao tác số nguyên 256 bit. |
| x86 **AVX-512** | Tối đa 512 bit theo tập lệnh/biến thể | Có mask và các tập lệnh mở rộng; mức hỗ trợ khác nhau giữa CPU. |
| ARM **NEON / Advanced SIMD** | Thường 128 bit | Phổ biến trong hệ ARM hiện đại, nhất là thiết bị di động và nhiều máy chủ. |
| ARM **SVE / SVE2** | Độ rộng có thể thay đổi theo triển khai | Lập trình kiểu vector-length agnostic, có cơ chế predication. |
| RISC-V **V extension** | Vector-length agnostic | Số phần tử xử lý phụ thuộc cấu hình phần cứng và trạng thái vector. |
| **WebAssembly SIMD** | 128 bit với `simd128` | Cung cấp các phép toán vector trong môi trường WebAssembly hỗ trợ tính năng này. |

**Không suy ra hỗ trợ chỉ từ tên hệ điều hành.** Tập lệnh khả dụng phụ thuộc phần cứng, cấu hình, compiler, runtime và đôi khi cả chính sách hệ thống. Mã dùng intrinsics phải được biên dịch đúng mục tiêu; mã phát hành cho nhiều CPU cần cơ chế phát hiện khả năng và **fallback** nếu muốn hỗ trợ máy không có tập lệnh đó.

Ngoài độ rộng danh nghĩa, hai CPU có cùng khả năng ISA vẫn có thể khác về số đơn vị thực thi, băng thông bộ nhớ, tần số hoạt động và chi phí lệnh. Đó là lý do tối ưu phải được đo trên máy mục tiêu.

## 5. Ví dụ đơn giản: cộng hai mảng

Trước khi viết lệnh vector cụ thể, hãy xác nhận **hợp đồng của phép tính**:

- Hai mảng đầu vào có cùng `n` phần tử.
- Các con trỏ trỏ tới vùng nhớ hợp lệ cho `n` phần tử tương ứng.
- Buffer đầu ra có đủ `n` vị trí ghi.
- Trong ví dụ C++ SIMD dưới đây, các vùng đầu vào và đầu ra **không chồng lấn theo cách làm thay đổi phần tử chưa đọc**; cách đơn giản nhất là dùng ba vùng riêng.
- Phép cộng dùng số thực 32 bit. Ta chấp nhận những khác biệt làm tròn phù hợp với kiểu và phần cứng; nếu yêu cầu số nguyên hoặc decimal chính xác, cần đổi biểu diễn và phép toán.

### 5.1. Phiên bản scalar, dễ kiểm chứng

~~~cpp
#include <cstddef>

void addScalar(
    const float* a,
    const float* b,
    float* out,
    std::size_t n
) {
    for (std::size_t i = 0; i < n; ++i) {
        out[i] = a[i] + b[i];
    }
}
~~~

Đây là bản tham chiếu tốt để kiểm thử. **Mã nguồn scalar không nhất thiết tạo mã máy scalar**: với cờ tối ưu, compiler có thể tự vector hóa vòng lặp nếu chứng minh hoặc kiểm tra được các điều kiện an toàn.

### 5.2. Phiên bản explicit SIMD trên x86 SSE

Ví dụ sau dùng intrinsics của x86 SSE, mỗi vector chứa **bốn `float32`**. Đây là mã minh họa cho mục tiêu đã hỗ trợ SSE, không phải C++ có thể chạy nguyên dạng trên mọi kiến trúc.

~~~cpp
#include <cstddef>
#include <xmmintrin.h> // x86 SSE intrinsics

void addSse(
    const float* a,
    const float* b,
    float* out,
    std::size_t n
) {
    std::size_t i = 0;

    // Mỗi lượt tính bốn phần tử. Các con trỏ và bộ đệm đã hợp lệ.
    for (; i + 4 <= n; i += 4) {
        const __m128 va = _mm_loadu_ps(a + i);
        const __m128 vb = _mm_loadu_ps(b + i);
        const __m128 vs = _mm_add_ps(va, vb);
        _mm_storeu_ps(out + i, vs);
    }

    // Phần đuôi ít hơn bốn phần tử.
    for (; i < n; ++i) {
        out[i] = a[i] + b[i];
    }
}
~~~

Giải thích từng thao tác:

1. `_mm_loadu_ps` tải bốn giá trị `float32` từ một địa chỉ không bắt buộc căn chỉnh 16 byte vào thanh ghi vector.
2. `_mm_add_ps` cộng từng lane của hai vector.
3. `_mm_storeu_ps` ghi kết quả bốn lane ra mảng đầu ra.
4. Vòng lặp thứ hai xử lý **tail**, tức `n % 4` phần tử chưa được xử lý.

Ví dụ `n = 10`: hai lượt vector xử lý phần tử 0–7, vòng scalar xử lý phần tử 8–9. Không được tải vector vượt cuối mảng chỉ vì “sẽ bỏ qua kết quả dư”: **đọc quá phạm vi hợp lệ vẫn là lỗi bộ nhớ**, ngay cả khi lane cuối không được sử dụng.

**Lưu ý:** trên một số kiến trúc và phiên bản tập lệnh khác, ta có thể dùng **masked load/store** hoặc predication để xử lý phần đuôi; mã trên dùng vòng scalar cho tính dễ hiểu. Intrinsics là giao diện phụ thuộc ISA/compiler và không phải API chuẩn C++ portable.

### Vì sao dùng load không yêu cầu căn chỉnh?

`_mm_loadu_ps` có nghĩa là **unaligned load**, có thể tải từ địa chỉ không căn chỉnh 16 byte, miễn vùng nhớ cần đọc vẫn hợp lệ. Một số lệnh load căn chỉnh có yêu cầu địa chỉ chặt chẽ hơn. Tùy CPU và vị trí dữ liệu qua ranh giới cache line, truy cập không căn chỉnh có thể phát sinh chi phí khác; không nên phán đoán tốc độ chỉ từ tên hàm.

## 6. Auto-vectorization: để compiler tạo SIMD

Không phải lúc nào cũng nên tự viết intrinsics. Với những vòng lặp đơn giản, compiler tối ưu có thể tự nhận diện các phép tính độc lập và sinh lệnh SIMD.

~~~cpp
void scaleAndBias(
    const float* input,
    float* output,
    std::size_t n,
    float factor,
    float bias
) {
    for (std::size_t i = 0; i < n; ++i) {
        output[i] = input[i] * factor + bias;
    }
}
~~~

Vòng lặp này có đặc điểm thuận lợi:

- Mỗi phần tử `output[i]` dựa trên `input[i]`, không phụ thuộc `output[i - 1]`.
- Truy cập bộ nhớ tuần tự, dễ dự đoán.
- Không có nhánh nghiệp vụ khác nhau cho từng phần tử.
- Phép toán số học giống nhau ở mọi lượt.

Để compiler vector hóa, còn cần biết hoặc có cơ chế kiểm tra an toàn liên quan đến **aliasing** của các vùng nhớ. Nếu `output` chồng lấn một phần với `input`, một cách sắp lịch vector khác vòng scalar có thể làm thay đổi kết quả. Compiler có thể từ chối, tạo nhánh runtime kiểm tra chồng lấn, hoặc sinh mã phù hợp khi có điều kiện bảo đảm.

### Lý do compiler có thể không vector hóa

| Trở ngại | Ví dụ | Hướng xử lý |
| --- | --- | --- |
| **Phụ thuộc vòng lặp** | `x[i] = x[i - 1] + a[i]` | Cần thuật toán khác như prefix-scan có quy tắc rõ; không tùy tiện đảo thứ tự. |
| **Aliasing không rõ** | Hai con trỏ có thể trỏ tới cùng dữ liệu theo cách nguy hiểm | Thiết kế hợp đồng bộ đệm rõ, dùng kiểm tra hoặc chỉ thị compiler đúng sự thật. |
| **Truy cập gián tiếp** | `sum += values[index[i]]` | Gather nếu ISA hỗ trợ, đổi layout hoặc đổi thuật toán khi hợp lý. |
| **Nhánh khác nhau theo lane** | Mỗi phần tử gọi một hàm/phân nhánh phức tạp | Dùng mask, tách batch hoặc chấp nhận scalar nếu chi phí chuyển đổi cao. |
| **Lời gọi có tác dụng phụ** | Log, I/O hoặc cập nhật trạng thái chung trong mỗi lượt | Tách phần tính toán thuần khỏi phần tác dụng phụ. |
| **Quy tắc số học chặt chẽ** | Yêu cầu thứ tự cộng chính xác hoặc xử lý NaN đặc biệt | Giữ quy tắc số học hoặc chọn giải pháp vector hóa chứng minh tương đương. |

Nhiều compiler có tùy chọn xem **vectorization report**. Hãy kiểm tra mã máy hoặc báo cáo tối ưu hóa của compiler trước khi khẳng định một vòng lặp đã dùng SIMD. Cờ tối ưu chỉ cho phép compiler thử tối ưu, **không bảo đảm** mọi vòng lặp đều vector hóa hoặc chạy nhanh hơn.

## 7. Bố trí dữ liệu: AoS và SoA

Với xử lý dữ liệu lớn, **dữ liệu nằm ở đâu trong bộ nhớ** có thể quan trọng tương đương phép toán.

Xét các điểm có vị trí và vận tốc:

~~~cpp
struct Particle {
    float x;
    float y;
    float vx;
    float vy;
};
~~~

### AoS — Array of Structures

~~~text
particles:
  [x0,y0,vx0,vy0] [x1,y1,vx1,vy1] [x2,y2,vx2,vy2] ...
~~~

**AoS** thuận tiện khi thao tác cần toàn bộ thuộc tính của một thực thể. Nhưng nếu muốn cập nhật riêng `x` bằng `vx` cho hàng triệu phần tử, các giá trị `x0, x1, x2...` nằm xen giữa nhiều trường khác.

### SoA — Structure of Arrays

~~~text
x:  [x0,  x1,  x2,  x3, ...]
y:  [y0,  y1,  y2,  y3, ...]
vx: [vx0, vx1, vx2, vx3, ...]
vy: [vy0, vy1, vy2, vy3, ...]
~~~

**SoA** đặt mỗi cột cần xử lý ở một vùng liên tiếp. Nếu phép tính là:

\[
x_i^{\text{mới}} = x_i^{\text{cũ}} + v_{x,i}\,\Delta t,
\]

CPU có thể tải các giá trị `x` và `vx` liên tiếp vào vector, nhân rồi cộng theo lane.

~~~mermaid
flowchart TD
    A["AoS: [x,y,vx,vy] cho từng entity"] --> B["Có thể cần truy cập xen kẽ hoặc chuyển layout"]
    C["SoA: x[] và vx[] liên tiếp"] --> D["Duyệt tuần tự nhiều giá trị cùng trường"]
    D --> E["Ứng viên tốt cho vector hóa"]
    B --> F["Hiệu năng thực tế phụ thuộc workload"]
    E --> F
~~~

**Không có quy tắc SoA luôn nhanh hơn AoS.** Nếu mỗi thao tác cần đủ bốn trường của cùng một phần tử, AoS có thể tận dụng cache tốt. Đổi sang SoA cũng có chi phí duy trì các cột, di chuyển dữ liệu đồng bộ và có thể khiến những truy vấn theo thực thể kém thuận tiện hơn.

### Gắn với ECS

Trong **Entity Component System (ECS)**, các component giống nhau có thể được lưu theo cột hoặc theo *archetype chunk* để system quét nhanh những entity có đúng tập component cần xử lý. Ví dụ system chuyển động chỉ đọc/ghi `Position` và đọc `Velocity`:

~~~text
Dense entity IDs: [E10, E20, E30, E40]
posX:             [1.0, 2.0, 3.0, 4.0]
velX:             [0.1, 0.0, 0.2, 0.1]
~~~

Vòng xử lý có thể quét hai cột số. Nhưng **vị trí trong mảng** không phải ID bền vững: khi xóa/sắp xếp entity, system phải cập nhật ánh xạ, di chuyển các cột nhất quán và không để hai system đồng thời ghi cùng dữ liệu nếu chưa đồng bộ.

SIMD là **một khả năng tối ưu** của layout phù hợp, không phải điều kiện để một thiết kế được xem là ECS hoặc DOP.

## 8. Ví dụ TypeScript: dữ liệu theo cột

Trong JavaScript/TypeScript, `Float32Array` cung cấp vùng lưu số thực 32 bit liên tiếp. Đây là cách biểu diễn hữu ích cho xử lý số liệu và trao đổi buffer với một số API khác.

~~~typescript
type MotionColumns = Readonly<{
  x: Float32Array;
  vx: Float32Array;
}>;

function advance(columns: MotionColumns, dt: number): Float32Array {
  if (columns.x.length !== columns.vx.length ||
      !Number.isFinite(dt)) {
    throw new Error("Đầu vào không hợp lệ");
  }

  // Giữ nguyên input; tạo bản sao đầu ra.
  const nextX = new Float32Array(columns.x.length);
  for (let i = 0; i < nextX.length; i++) {
    const position = columns.x[i];
    const velocity = columns.vx[i];
    if (!Number.isFinite(position) ||
        !Number.isFinite(velocity)) {
      throw new Error("Vị trí hoặc vận tốc không hữu hạn");
    }
    nextX[i] = position + velocity * dt;
  }
  return nextX;
}

const columns: MotionColumns = {
  x: new Float32Array([0, 10, 20, 30]),
  vx: new Float32Array([1, 2, 3, 4])
};
const after = advance(columns, 0.5);
console.log(Array.from(after)); // [0.5, 11, 21.5, 32]
~~~

Mã này minh họa **hợp đồng dữ liệu** và **layout thuận lợi cho quét tuần tự**. `Float32Array` **không có nghĩa** đoạn JavaScript trên chắc chắn được JIT biên dịch thành SIMD. Tùy engine và phiên bản, compiler có thể thực hiện tối ưu khác nhau. Nếu bắt buộc dùng tập lệnh vector cụ thể, một lựa chọn là sử dụng WebAssembly SIMD hoặc mã native phù hợp, có kiểm tra hỗ trợ.

Khi dùng typed array, cũng cần biết:

- Giá trị được lưu dưới dạng `float32`, nên các số như `0.1` được làm tròn về giá trị nhị phân gần nhất.
- Hai cột phải có **cùng số hàng logic**, không chỉ cùng tên hoặc định dạng.
- Phép tính có thể tạo `Infinity` nếu giá trị quá lớn; hợp đồng đầu vào và đầu ra phải quyết định cách xử lý.
- Trong ví dụ, đầu vào được đọc mà không bị sửa. Với hệ thống yêu cầu cập nhật tại chỗ, phải quy định quyền sở hữu buffer và tránh đọc trạng thái nửa chừng.

## 9. Tail, mask và nhánh theo từng phần tử

### 9.1. Phần đuôi không đủ số lane

Nếu vector chứa bốn phần tử nhưng dữ liệu có mười phần tử:

~~~text
Vector #1: [0, 1, 2, 3]
Vector #2: [4, 5, 6, 7]
Tail:      [8, 9]
~~~

Có ba cách xử lý phổ biến:

1. Xử lý phần đuôi bằng vòng lặp scalar.
2. Dùng masked load/store hoặc predication nếu tập lệnh hỗ trợ và dùng đúng API.
3. Padding bộ đệm để có đủ phần tử, **chỉ khi** dữ liệu đệm được cấp phát thật, không làm thay đổi ý nghĩa tính toán và không vô tình ghi vào vùng ngoài dữ liệu hợp lệ.

Không được giả định rằng vì vector rộng bốn lane thì luôn đọc được bốn phần tử cuối. Các lỗi đọc/ghi vượt mảng không được phép dù chương trình “chỉ tính thử”.

### 9.2. Mask để biểu diễn điều kiện

Giả sử ta cần lấy giá trị lớn hơn 0 của mỗi phần tử, ngược lại trả 0:

~~~text
input:     [-2, 5, -1, 7]
mask x>0:  [ 0, 1,  0, 1]
output:    [ 0, 5,  0, 7]
~~~

Trên các tập lệnh hỗ trợ phù hợp, chương trình có thể tạo mask so sánh và chọn kết quả theo lane. Tuy nhiên **mỗi lane không chạy một chương trình độc lập tùy ý**. Các nhánh phức tạp, gọi hàm có tác dụng phụ hoặc truy cập bộ nhớ bất thường có thể khiến việc vector hóa khó hơn.

Các kiểu mask/predication khác nhau giữa SSE/AVX, AVX-512, NEON, SVE và những ISA khác. Cần đọc đúng quy tắc của tập lệnh và bảo đảm phép truy cập bộ nhớ cho lane bị tắt không gây lỗi khi sử dụng masked operation.

### 9.3. Gather và scatter

Vòng lặp với truy cập `values[index[i]]` sử dụng **gather** nếu gom các giá trị ở những địa chỉ khác nhau vào một vector; ghi ra `out[index[i]]` là dạng **scatter**. Một số ISA hỗ trợ những lệnh này nhưng:

- Vẫn có thể cần nhiều truy cập cache line khác nhau.
- Chi phí có thể cao hơn truy cập liên tiếp.
- Scatter có thể làm hai lane cùng ghi một vị trí, dẫn đến yêu cầu giải quyết xung đột hoặc ràng buộc dữ liệu.

**Hợp đồng phải nói rõ chỉ mục hợp lệ và có được trùng hay không.** Vector hóa không cho phép bỏ qua kiểm tra phạm vi hoặc sửa đổi thứ tự ghi khi điều đó ảnh hưởng kết quả.

## 10. Tính kết hợp, tổng hợp và sai số dấu phẩy động

SIMD có thể tăng tốc cả phép cộng dồn, nhưng khi giảm nhiều giá trị thành một tổng (**reduction**) cần quan tâm đến **thứ tự cộng**.

Ví dụ:

~~~text
Scalar sum:
  (((a0 + a1) + a2) + a3) + ...

Vector partial sums:
  lane0 = a0 + a4 + a8 + ...
  lane1 = a1 + a5 + a9 + ...
  lane2 = a2 + a6 + a10 + ...
  lane3 = a3 + a7 + a11 + ...
  sum = lane0 + lane1 + lane2 + lane3
~~~

Toán học thực có tính kết hợp của phép cộng, nhưng phép cộng **floating-point** bị làm tròn và nhìn chung không kết hợp tuyệt đối:

\[
(a+b)+c \ne a+(b+c)
\]

trong một số trường hợp số dấu phẩy động hữu hạn. Vì vậy, đổi thứ tự cộng khi vector hóa hoặc chạy song song có thể cho kết quả khác vài đơn vị cuối cùng. Nếu xử lý tiền, định mức kế toán hoặc dữ liệu yêu cầu chính xác, nên xem xét số nguyên theo đơn vị nhỏ nhất hoặc decimal theo hợp đồng thay vì dùng `float32`.

**Sai khác số học không tự động là lỗi**, nhưng phải được kiểm soát: xác định kiểu, độ chính xác, quy tắc làm tròn và ngưỡng sai số trong kiểm thử. Nếu yêu cầu **bitwise identical** giữa các nền tảng, bài toán khó hơn và phải hạn chế những phép tái sắp xếp hay tối ưu phá vỡ thứ tự tính.

### Integer SIMD cũng có ranh giới

Phép cộng số nguyên ở lane có thể có chính sách **wrap-around** hoặc **saturating**, tùy lệnh cụ thể. Hai phép toán này không tương đương:

~~~text
Giả sử integer unsigned 8 bit, miền 0..255
250 + 20 = 270 (giá trị toán học)

Wrap-around (mod 256): 14
Saturating:             255
~~~

Không được tự suy mọi lệnh cộng vector đều saturating hoặc đều phát hiện tràn. Chọn lệnh và kiểu số theo hợp đồng, đồng thời kiểm thử giá trị cận biên.

## 11. Khi nào SIMD thực sự giúp tăng tốc?

Các vòng lặp có nhiều phần tử, ít phụ thuộc giữa các lượt, truy cập mảng liên tiếp và áp dụng phép tính đều đặn thường là **ứng viên tốt**:

| Bài toán | Khả năng hưởng lợi | Ghi chú |
| --- | --- | --- |
| Cộng/nhân/chuẩn hóa nhiều số | Thường tốt | Đọc/ghi tuần tự, phép toán đồng dạng. |
| Tính vị trí từ vận tốc trong hệ mô phỏng | Thường tốt với SoA | Cần giữ các cột đồng bộ và dữ liệu hợp lệ. |
| Xử lý điểm ảnh, tín hiệu số | Thường có cơ hội tốt | Cần kiểm soát kiểu số, padding và biên ảnh. |
| Quét và lọc cột số có mask | Có thể tốt | Kết quả còn tùy phần trăm phần tử được chọn. |
| Parse JSON hoặc chuỗi không đồng đều | Tùy thuật toán | Có thuật toán SIMD chuyên dụng, nhưng không thể coi mọi parser tự được vector hóa. |
| Traversal danh sách liên kết | Thường khó hơn | Pointer chasing, cache miss và phụ thuộc dữ liệu. |
| Truy vấn với nhiều nhánh và hash lookup | Khó dự đoán | Có thể tốn chi phí gather, mask và điều phối. |
| Công việc rất nhỏ | Có thể không đáng | Chi phí chuẩn bị, dispatch và xử lý tail. |

SIMD chỉ thay đổi **một phần** chi phí thực thi. Nếu một hàm mất phần lớn thời gian chờ dữ liệu từ RAM, tăng thông lượng đơn vị số học không nhất thiết giúp nhiều.

### Mô hình giới hạn băng thông

Vòng cộng hai mảng thường cần đọc hai mảng và ghi một mảng. Với `float32`, lượng dữ liệu **có ích ở cấp phần tử** khoảng:

\[
4\ \text{byte đọc A} + 4\ \text{byte đọc B}
+ 4\ \text{byte ghi out} = 12\ \text{byte/phần tử}.
\]

Đây là mô hình đơn giản: lưu lượng thực tế còn phụ thuộc cache, write-allocate, chính sách store, khả năng tái sử dụng dữ liệu và cách triển khai phần cứng. Khi CPU đã bị giới hạn bởi băng thông bộ nhớ, mở rộng từ 128 sang 256 hoặc 512 bit có thể **không** tăng throughput tương ứng.

### Amdahl: tối ưu một phần không tăng tốc cả chương trình theo cùng tỷ lệ

Giả sử 30% thời gian chạy thuộc về một vòng lặp có thể tăng tốc **4 lần**, còn 70% không đổi:

\[
S = \frac{1}{(1-0.30) + 0.30/4}
  = \frac{1}{0.775}
  \approx 1.29.
\]

Toàn chương trình chỉ nhanh khoảng **1,29 lần**, không phải 4 lần. Đây là ví dụ lý tưởng hóa; hiệu năng thực tế còn phụ thuộc chi phí chuyển layout, băng thông và các phần của pipeline khác.

**Thông điệp:** Tập trung vào đoạn mã chiếm thời gian đáng kể thay vì vector hóa mọi thứ.

## 12. Đo hiệu năng có kiểm soát

Một phép benchmark có ích cần trả lời **SIMD có làm nhanh hơn workload thực tế không**, không chỉ chứng minh rằng một đoạn mã trông “thấp cấp” hơn.

### Quy trình benchmark cơ bản

1. **Xác định phép toán và hợp đồng:** cùng input, cùng kết quả cần đạt, cùng độ chính xác và chính sách sai số.
2. **Tạo bản scalar chuẩn:** dùng làm tham chiếu kiểm thử.
3. **Xác minh vector hóa:** kiểm tra báo cáo compiler, mã máy hoặc công cụ profiling phù hợp.
4. **Chạy trên nhiều kích thước:** ví dụ nhỏ nằm trong cache, vừa, lớn vượt cache; quan sát ngưỡng mà lợi ích xuất hiện.
5. **Lặp lại đủ lần và đo biến động:** tránh kết luận từ một lần chạy, có thể xem median hoặc phân phối.
6. **Theo dõi bộ nhớ và CPU:** thời gian, thông lượng, cấp phát, cache misses, mức sử dụng CPU và điều kiện môi trường.
7. **Đo end-to-end:** tính cả chi phí tạo batch, chuyển AoS/SoA, encode/decode và copy dữ liệu.

Khi có nhiều phiên bản, hãy so sánh cùng compiler/runtime, cấu hình build, dữ liệu và CPU mục tiêu. Với mã native, cờ như tối ưu compiler và lựa chọn ISA có thể thay đổi kết quả lớn; xác định rõ binary được chạy trên máy nào.

### Các bẫy thường gặp

- **Dead-code elimination:** benchmark tính ra kết quả nhưng không sử dụng, compiler có thể bỏ cả phép tính.
- **Chỉ đo mảng quá nhỏ:** toàn bộ dữ liệu nằm trong cache, không phản ánh pipeline sản phẩm.
- **Chỉ đo mảng rất lớn:** bị giới hạn băng thông, che đi lợi ích tính toán của SIMD.
- **Đánh đồng độ rộng vector với tốc độ:** vector 256 bit không đương nhiên nhanh gấp đôi 128 bit.
- **Không tính chuyển layout:** chuyển dữ liệu từ object sang cột trước mỗi lần chạy có thể tốn hơn lợi ích của phép tính.
- **Không so sánh tính đúng:** bản vector bỏ phần tail hoặc thay đổi phép làm tròn không đáp ứng hợp đồng ban đầu.
- **Không xem CPU throttling:** nhiệt độ, điện năng và cơ chế thay đổi xung có thể ảnh hưởng kết quả.

### Một biểu mẫu báo cáo kết quả

| Thông số | Bản scalar | Bản vector | Cách kết luận |
| --- | --- | --- | --- |
| Số phần tử | Cùng `n` | Cùng `n` | Kiểm tra tải công việc tương đương. |
| Kiểu số | `float32` | `float32` | Kiểm tra giới hạn độ chính xác. |
| Thời gian trung vị | Đo thực tế | Đo thực tế | Không điền số giả định. |
| Throughput (phần tử/giây) | Đo | Đo | So sánh cùng điều kiện. |
| Bộ nhớ/chi phí chuyển layout | Đo | Đo | Tính chi phí end-to-end. |
| Sai khác kết quả | Bản tham chiếu | So với bản tham chiếu | Trong hợp đồng sai số. |

Nếu SIMD nhanh hơn trong microbenchmark nhưng không cải thiện latency thực tế, có thể bottleneck nằm ở nơi khác (I/O, database, cấp phát hoặc đồng bộ luồng).

## 13. Kết hợp SIMD với pipeline DOP

Một hệ thống hướng dữ liệu không cần để các phần tử thô đi thẳng tới bộ tính SIMD. Nên tách các bước để phần tính toán có **đầu vào đã kiểm tra và cấu trúc phù hợp**.

~~~mermaid
flowchart TD
    A["Dữ liệu ngoài: JSON, file, message"] --> B["Kiểm tra cấu trúc và hợp đồng"]
    B -->|Lỗi| X["Issues / quarantine"]
    B -->|Hợp lệ| C["Chuẩn hóa kiểu, đơn vị, khóa"]
    C --> D["Tạo batch/cột liên tiếp"]
    D --> E["Kernel tính toán scalar hoặc SIMD"]
    E --> F["Kiểm tra kết quả và ánh xạ output"]
    F --> G["API / lưu trữ / hệ xử lý tiếp"]
~~~

Trong pipeline đó:

- **Decoder** chịu trách nhiệm kiểm tra dữ liệu ngoài có đúng kiểu, số lượng trường và phạm vi không.
- **Converter** biến chuỗi số, thời gian hoặc đơn vị thành dạng nội bộ có ý nghĩa.
- **Batch builder** quyết định layout, mask trạng thái hợp lệ, độ dài cột và ID → chỉ mục.
- **Kernel** chỉ làm phép số học trên buffer đáp ứng hợp đồng; không trộn việc parse JSON hoặc cập nhật database vào vòng lặp nóng.
- **Output adapter** chuyển kết quả về hợp đồng API hoặc lưu trữ; không để chi tiết như register, slot hoặc padding rò rỉ ra ngoài.

### Dữ liệu thiếu và mask

Một cột có thể chứa giá trị không có mặt. Nếu ta dùng số 0 để biểu diễn cả **giá trị thật bằng 0** và **giá trị thiếu**, một phép tổng hợp sẽ không còn biết sự khác nhau. Có thể dùng bitmap/mask riêng:

~~~text
values: [4, 0, 8, 0]
valid:  [1, 0, 1, 1]

Các giá trị hợp lệ: 4, 8, 0
Tổng hợp lệ:       12
Số phần tử hợp lệ:  3
~~~

Kiểu mask phải được định nghĩa rõ. Một cột có `NaN` không tự có nghĩa là giá trị thiếu, trừ khi hợp đồng cụ thể quy định như vậy. Trong các phép vector có hỗ trợ mask, ta có thể tránh tính trên lane không hợp lệ hoặc chọn giá trị trung tính, nhưng **vẫn phải bảo đảm điều kiện truy cập bộ nhớ** và xử lý đúng kết quả khi giá trị không có mặt.

### Phân chia để xử lý nhiều luồng

Nếu dữ liệu được chia thành các batch độc lập, mỗi thread có thể nhận một khoảng chỉ mục không chồng lấn:

~~~text
Thread 0: rows [0, 9999]
Thread 1: rows [10000, 19999]
Thread 2: rows [20000, 29999]
...

Trong mỗi thread: vectorize các phép tính trên cột.
~~~

Cần kiểm soát thứ tự commit và quyền ghi. Nếu có tổng hợp toàn cục, mỗi thread nên tạo kết quả tạm rồi dùng phép gộp có tính chất phù hợp. SIMD không thay thế transaction, đồng bộ hay kiểm tra kết hợp của phép tổng hợp.

## 14. Những nhầm lẫn quan trọng

| Nhận định dễ sai | Điều cần hiểu |
| --- | --- |
| “SIMD nghĩa là bốn thread chạy cùng lúc.” | SIMD là một thao tác theo nhiều lane; đa luồng là cơ chế khác và có thể phối hợp. |
| “Vector 256 bit chắc chắn nhanh gấp đôi 128 bit.” | Tốc độ phụ thuộc dữ liệu, ISA, CPU, băng thông, độ trễ, mã sinh ra và tần số. |
| “TypedArray tự động dùng SIMD.” | TypedArray hỗ trợ layout số liên tiếp; JIT có vector hóa hay không cần xác minh. |
| “SoA luôn tốt hơn AoS.” | Phụ thuộc trường nào được đọc cùng nhau, chi phí chuyển đổi và tính cục bộ thực tế. |
| “Có thể đọc bốn phần tử cuối dù mảng còn hai.” | Không: phải xử lý tail/mask hoặc cấp phát padding an toàn thực sự. |
| “SIMD làm giảm đúng bốn lần số lần truy cập RAM.” | Lượng dữ liệu có ích thường không giảm; cách load/store và cache có thể đổi. |
| “Chỉ cần bật cờ tối ưu compiler là mọi loop sẽ SIMD.” | Cần kiểm tra phụ thuộc, alias, ISA và báo cáo compiler. |
| “Đổi thứ tự cộng không ảnh hưởng kết quả.” | Với floating-point, kết quả có thể khác vì làm tròn. |
| “Cộng số nguyên vector luôn phát hiện overflow.” | Lệnh có thể wrap hoặc saturate; phải chọn theo hợp đồng. |
| “Tối ưu SIMD quan trọng hơn kiểm tra dữ liệu.” | Một phép tính nhanh trên dữ liệu sai vẫn cho kết quả sai nhanh hơn. |

## 15. Bài tập và lời giải định hướng

### Bài tập 1 — Đếm lane

Một thanh ghi 256 bit dùng để tính với các phần tử 32 bit. Có tối đa bao nhiêu lane 32 bit? Nếu thay bằng phần tử 64 bit thì sao?

**Đáp án:** `256 / 32 = 8` lane 32 bit; `256 / 64 = 4` lane 64 bit. Đây là số phần tử chứa trong vector; việc một lệnh cụ thể có thực hiện được phép toán mong muốn hay không vẫn phụ thuộc tập lệnh.

### Bài tập 2 — Phần tail

Một kernel xử lý 8 phần tử `float32` mỗi lượt, input có 19 phần tử. Có bao nhiêu lượt vector và bao nhiêu phần tử còn lại?

**Đáp án:** 2 lượt vector (16 phần tử), còn 3 phần tử tail. Không được đọc vector thứ ba khi không có bộ nhớ hợp lệ cho đủ lane.

### Bài tập 3 — Chọn layout

Một hệ mô phỏng có một triệu entity, mỗi entity có `x, y, vx, vy, health, name`. Vòng cập nhật vị trí chỉ cần `x, y, vx, vy`. Hãy đề xuất một bố trí thuận lợi cho truy cập tuần tự và cho biết đánh đổi.

**Gợi ý:** Tách các cột chuyển động thành SoA hoặc các chunk theo archetype; các trường `health` và `name` không cần đọc trong vòng lặp nóng. Đánh đổi gồm công sức giữ các cột đồng bộ, đổi layout khi entity thêm/xóa và chi phí truy vấn nguyên entity. Đo throughput trước khi kết luận.

### Bài tập 4 — Scalar và vector có luôn bằng nhau?

Một phép tổng `float32` cho kết quả khác nhau ở chữ số cuối khi đổi từ vòng scalar sang tổng hợp vector. Có nên mặc định coi bản SIMD sai?

**Gợi ý:** Không. Kiểm tra liệu thay thứ tự cộng có được phép theo hợp đồng, rồi so sánh bằng độ chính xác/sai số đã xác định. Nếu yêu cầu bitwise-identical, không dùng phép biến đổi thay đổi thứ tự hoặc phải dùng thuật toán được thiết kế cho mục tiêu tái lập.

### Bài tập 5 — Đo độ tăng tốc toàn hệ thống

Một chương trình dành 40% thời gian cho một kernel có thể tăng tốc 8 lần; 60% thời gian khác không đổi. Theo mô hình Amdahl lý tưởng, toàn chương trình có thể tăng tốc bao nhiêu?

**Đáp án:**

\[
S = 1/(0.6 + 0.4/8) = 1/0.65 \approx 1.54.
\]

Không thể kỳ vọng chương trình nhanh 8 lần chỉ vì kernel nhanh 8 lần. Trong thực tế còn có overhead dữ liệu và giới hạn phần cứng.

### Bài tập 6 — Tối ưu không đúng hợp đồng

Một nhà phát triển chuyển tất cả giá trị doanh thu dạng số nguyên chính xác thành `Float32Array`, sau đó cộng hàng triệu giá trị bằng SIMD. Vì sao kết quả có thể không phù hợp với báo cáo tài chính?

**Gợi ý:** `float32` có độ chính xác hữu hạn; số nguyên lớn hoặc phép cộng nhiều lần có thể làm tròn, không giữ nguyên giá trị chính xác. Cần xác định đơn vị, kiểu và giới hạn; có thể dùng số nguyên chính xác/decimal hoặc giải pháp khác rồi đo hiệu năng theo tiêu chí đúng đắn.

### Bài tập 7 — SIMD và nhánh

Một vòng lặp duyệt danh sách các object, mỗi object có thể cần xác thực, tải thông tin từ database, gửi log hoặc cộng hai số. Phần nào là ứng viên tốt để tách thành batch SIMD?

**Gợi ý:** Chỉ phần phép toán số học độc lập trên dữ liệu đã được giải mã và chuẩn hóa, tốt nhất là nằm liên tiếp. Các thao tác I/O, phân quyền và lỗi dữ liệu cần bước riêng; không vì muốn SIMD mà bỏ kiểm tra hoặc gộp tác dụng phụ vào kernel.

## 16. Tổng kết

- **SIMD = Single Instruction, Multiple Data:** áp dụng một thao tác vector lên nhiều lane, không đồng nhất với đa luồng hay GPU.
- **Độ rộng vector và số lane** phụ thuộc ISA và kiểu dữ liệu; số lane lớn hơn **không bảo đảm** tăng tốc tuyến tính.
- **Load / compute / store** cần dữ liệu hợp lệ và bố trí phù hợp. Truy cập liên tiếp thường thân thiện với cache hơn việc nhảy ngẫu nhiên, nhưng băng thông bộ nhớ có thể trở thành giới hạn.
- **Tail, aliasing, mask, gather/scatter và phụ thuộc vòng lặp** là những điều kiện cần xét khi vector hóa.
- **AoS, SoA, ECS và TypedArray** là lựa chọn biểu diễn hỗ trợ xử lý theo lô; không tự đảm bảo compiler sẽ dùng SIMD.
- **Đúng trước, nhanh sau:** xác định kiểu số, overflow, sai số floating-point, dữ liệu thiếu, tính nhất quán cột và quyền sở hữu buffer trước khi tối ưu.
- **Profile và đo end-to-end:** dùng compiler report, benchmark trên kích thước thực tế và tính cả chi phí chuyển layout; SIMD chỉ cải thiện phần công việc có thể vector hóa.

**Câu hỏi chốt:** Với một vòng lặp xử lý nhiều phần tử, bạn có chỉ ra được **dữ liệu nào được xử lý giống nhau, chúng nằm ở đâu trong bộ nhớ, có phụ thuộc giữa các lượt không, phần tail được xử lý thế nào, kết quả số phải chính xác đến mức nào và phép đo nào chứng minh SIMD thật sự có lợi** hay không?
