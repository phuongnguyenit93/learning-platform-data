# Xử lý phần dư khi số phần tử không chia hết cho độ rộng vector

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích **SIMD** (*Single Instruction, Multiple Data*), **độ rộng vector**, **số lane** và vì sao dữ liệu có \(N\) phần tử thường không chia hết cho một nhóm xử lý \(W\) phần tử.
2. Tính chính xác **số nhóm vector đầy đủ** và **phần dư (tail/remainder)** bằng phép chia nguyên và phép chia lấy dư; xử lý đúng \(N=0\), \(N<W\), \(N=W\), \(N=kW\) và \(N=kW+r\).
3. Cài đặt **vector loop + scalar tail** (vòng lặp vector và phần đuôi vô hướng) mà không đọc/ghi vượt phạm vi bộ nhớ.
4. So sánh **scalar epilogue**, **masked/predicated vector operations**, **padding**, **prologue xử lý lệch căn chỉnh** và **vector length linh hoạt** trên những kiến trúc khác nhau.
5. Viết ví dụ TypeScript minh họa chia batch, đồng thời phân biệt **nhóm vòng lặp trong JavaScript** với **SIMD thực thi trên phần cứng**.
6. Đọc và giải thích một ví dụ C++ **AVX2 intrinsics** cùng biến thể **AVX-512 masked tail**, biết điều kiện biên dịch, hỗ trợ CPU và các rủi ro truy cập ngoài mảng.
7. Xác định những trường hợp **phần dư ảnh hưởng tính đúng**: phép reduce, convolution, ma trận, nhiều cột SoA, dữ liệu phức hợp, số học dấu phẩy động và xử lý side effect.
8. Thiết kế kiểm thử, instrumentation và benchmark đánh giá **tính đúng, an toàn bộ nhớ, throughput, latency, overhead tail, locality** và chi phí chuyển đổi dữ liệu.

---

## 1. Vấn đề cốt lõi: không phải mọi mảng đều vừa một số nhóm SIMD

Một phép xử lý vô hướng (*scalar*) có thể cập nhật mỗi phần tử bằng một phép toán:

```typescript
for (let i = 0; i < values.length; i++) {
  values[i] = values[i] * 2;
}
```

SIMD có thể thực hiện một phép toán tương tự trên **nhiều lane** của một vector register trong một nhóm. Ví dụ minh họa, CPU hỗ trợ một vector chứa **8 số float32** cùng lúc:

```text
N = 19 phần tử, W = 8 lane float32/vector.

Chỉ số:       0  1  2  3  4  5  6  7 | 8  9 10 11 12 13 14 15 |16 17 18
             └──────── vector 0 ────────┘ └──────── vector 1 ────────┘ └ tail ┘

Nhóm đủ:     2 nhóm, xử lý 16 phần tử.
Phần dư:     3 phần tử, chưa xử lý.
```

Nếu vòng lặp chỉ đi qua hai nhóm đủ, **ba phần tử cuối bị bỏ sót**. Nếu cố đọc vector thứ ba 8 lane bắt đầu ở chỉ số 16, các lane ứng với 19–23 **vượt ngoài phạm vi logic** của mảng.

Câu hỏi của bài học **“Xử lý phần dư khi số phần tử không chia hết cho độ rộng vector”** là:

> Làm thế nào để tận dụng SIMD cho phần dữ liệu đủ một nhóm, nhưng vẫn xử lý **đúng một lần** từng phần tử còn lại, không vượt biên, không tạo side effect sai và không làm thay đổi hợp đồng tính toán?

Chủ đề nằm trong chương **Vòng lặp và SIMD** của module **DATA_ORIENTED_PROGRAMMING**. Nó kết nối hai tư duy:

- **Data-Oriented Programming (DOP):** tách dữ liệu và phép biến đổi, bảo vệ hợp đồng biên, kiểm soát mutation.
- **Data-Oriented Design (DOD):** bố trí dữ liệu, vòng lặp đều đặn, cache locality, CPU registers, SIMD và các chi phí thực thi.

SIMD là **một công cụ**, không phải mục tiêu tự thân: nếu đường xử lý chờ database/network hoặc chỉ có vài phần tử, tối ưu tail bằng intrinsics có thể không đáng công.

## 2. Từ độ rộng thanh ghi đến số lane hữu ích

**Độ rộng vector** có thể được nói dưới hai đơn vị khác nhau:

- **Độ rộng register theo bit**: ví dụ 128, 256 hoặc 512 bit trên những tập lệnh cụ thể.
- **Số lane \(W\)**: số phần tử kiểu dữ liệu có thể nằm trong một register hoặc được xử lý trong một thao tác vector tương ứng.

Với phép xử lý các phần tử có độ rộng \(b\) bit và vector rộng \(V\) bit, công thức trực giác:

\[
W=\frac{V}{b}
\]

khi tập lệnh hỗ trợ đúng phép toán trên kiểu phần tử đó và sử dụng đầy đủ độ rộng.

| Độ rộng vector ví dụ | float32 (32 bit) | float64 (64 bit) | byte (8 bit) |
|---|---:|---:|---:|
| 128 bit | 4 lane | 2 lane | 16 lane |
| 256 bit | 8 lane | 4 lane | 32 lane |
| 512 bit | 16 lane | 8 lane | 64 lane |

Bảng là **sức chứa lý thuyết theo bit**, **không bảo đảm** mọi instruction/kiểu dữ liệu đều được hỗ trợ trên mọi CPU. Ví dụ AVX2 hỗ trợ nhiều thao tác vector 256 bit; một instruction byte hoặc integer có thể có bộ điều kiện khác với float32. AVX-512 có nhiều phần mở rộng; không nên suy rằng mọi CPU có 512-bit vector đều hỗ trợ toàn bộ thao tác.

### 2.1. Lane là gì?

Với một vector 8 lane float32:

```text
vectorA = [a0, a1, a2, a3, a4, a5, a6, a7]
vectorB = [b0, b1, b2, b3, b4, b5, b6, b7]

vectorSum = vectorA + vectorB
          = [a0+b0, a1+b1, ..., a7+b7]
```

Mỗi lane biểu diễn một phần tử của kiểu dữ liệu tương ứng. Trong ví dụ này, **cùng một phép cộng** được áp dụng cho từng cặp phần tử độc lập.

**Không phải mọi thuật toán đều dễ vector hóa:** một phép tính có phụ thuộc từ `i-1` sang `i`, gọi I/O cho từng phần tử hay dừng ngay tại lỗi đầu tiên thường cần tổ chức khác.

### 2.2. \(W\) không nhất thiết bất biến ở mọi kiến trúc

Ở một số instruction set như x86 SSE/AVX, mã nguồn thường chọn chiều rộng register nhất định tại thời điểm biên dịch. Ở những mô hình vector có độ dài khả biến như **Arm SVE** hay **RISC-V Vector**, số lane thực sự có thể phụ thuộc triển khai phần cứng và cấu hình runtime.

Vì vậy, tư duy nên dựa vào **“bao nhiêu lane đang hoạt động trong bước này”**, không gắn cứng “SIMD luôn bằng 8 phần tử”.

## 3. Công thức nền: chia nhóm đủ và phần dư

Cho:

- \(N\): số phần tử logic cần xử lý, là số nguyên không âm.
- \(W\): số phần tử trên một nhóm vector, là số nguyên dương.
- \(q=\lfloor N/W\rfloor\): số nhóm vector đầy đủ.
- \(r=N\bmod W\): số phần tử còn dư.

Khi đó:

\[
N=qW+r,\qquad 0\le r<W.
\]

Vị trí kết thúc của vùng xử lý toàn vector:

\[
L=qW=N-r.
\]

Đoạn `[0, L)` chứa phần tử được xử lý bằng vector; đoạn `[L, N)` chứa **chính xác \(r\)** phần tử còn lại. Ký hiệu khoảng nửa mở `[a,b)` bao gồm chỉ số từ `a` đến `b-1`.

### 3.1. Một bảng trường hợp biên

Với \(W=8\):

| \(N\) | \(q=\lfloor N/8\rfloor\) | \(r=N\bmod8\) | Vector xử lý | Scalar tail |
|---:|---:|---:|---|---|
| 0 | 0 | 0 | Không có | Không có |
| 1 | 0 | 1 | Không có | Chỉ số 0 |
| 7 | 0 | 7 | Không có | Chỉ số 0–6 |
| 8 | 1 | 0 | Chỉ số 0–7 | Không có |
| 9 | 1 | 1 | Chỉ số 0–7 | Chỉ số 8 |
| 15 | 1 | 7 | Chỉ số 0–7 | Chỉ số 8–14 |
| 16 | 2 | 0 | Chỉ số 0–15 | Không có |
| 19 | 2 | 3 | Chỉ số 0–15 | Chỉ số 16–18 |
| 24 | 3 | 0 | Chỉ số 0–23 | Không có |

**Vì sao phải test \(N<W\)?** Vì không có vector đầy đủ nào, nhưng phần dữ liệu thật vẫn phải được xử lý. Một thuật toán chỉ có vòng SIMD sẽ bỏ qua toàn bộ input ngắn.

**Vì sao phải test \(N=0\)?** Để không đọc `a[0]` hoặc tạo mask vô nghĩa khi không có dữ liệu. Nhiều API xử lý mảng rỗng như trường hợp hợp lệ.

### 3.2. Tính bằng TypeScript

```typescript
type TailPlan = Readonly<{
  count: number;
  width: number;
  fullGroups: number;
  vectorEnd: number;
  remainder: number;
}>;

function planTail(count: number, width: number): TailPlan {
  if (
    !Number.isSafeInteger(count) ||
    !Number.isSafeInteger(width) ||
    count < 0 ||
    width <= 0
  ) {
    throw new RangeError(
      "count phải là số nguyên không âm; width phải là số nguyên dương"
    );
  }

  const fullGroups = Math.floor(count / width);
  const remainder = count % width;
  const vectorEnd = count - remainder;

  return {
    count,
    width,
    fullGroups,
    vectorEnd,
    remainder
  };
}

console.log(planTail(19, 8));
// {
//   count: 19, width: 8, fullGroups: 2,
//   vectorEnd: 16, remainder: 3
// }
```

Trong JavaScript, `%` là toán tử lấy phần dư theo quy tắc ngôn ngữ. Với `count >= 0` và `width > 0` là số nguyên an toàn, giá trị `remainder` nằm trong đoạn `0..width-1` đúng như mô hình bài học.

**Không dùng phép chia bitwise** như `count >> 3` để thay mọi trường hợp chia 8: toán tử bitwise của JavaScript ép giá trị về miền số nguyên 32-bit, có thể làm sai các giá trị lớn.

## 4. Phương án cơ bản nhất: vector loop + scalar tail

Cấu trúc phổ biến:

```text
vectorEnd = N - N % W

for (i = 0; i < vectorEnd; i += W):
    xử lý W phần tử bằng SIMD

for (i = vectorEnd; i < N; i++):
    xử lý từng phần tử phần dư bằng scalar
```

Tên **scalar epilogue** hoặc **scalar tail** nhấn mạnh phần xử lý vô hướng **sau** vùng vector.

### 4.1. Chứng minh đủ và không trùng

Với \(L=N-(N\bmod W)\):

- Vòng vector xử lý các block bắt đầu ở `0, W, 2W, ..., L-W` khi \(L>0\).
- Mỗi block có \(W\) lane, tức các chỉ số `[kW,(k+1)W)`.
- Các khoảng block **không giao nhau** và hợp thành `[0,L)`.
- Vòng scalar xử lý từng chỉ số trong `[L,N)`.
- Hai khoảng `[0,L)` và `[L,N)` không giao nhau, hợp lại thành `[0,N)`.

Vậy **mỗi phần tử hợp lệ được xử lý đúng một lần**. Phép chứng minh này độc lập với độ rộng cụ thể, miễn \(W>0\) và các phép tính không tràn miền integer của ngôn ngữ.

### 4.2. Vì sao điều kiện `i + W <= N` cần cẩn thận?

Nhiều ví dụ viết:

```cpp
for (std::size_t i = 0; i + width <= count; i += width) {
    // Xử lý đủ một vector.
}
```

Nếu kiểu số nguyên không dấu và `i` gần giá trị tối đa, phép `i + width` có thể **wraparound**. Với mảng thực tế thường chưa chạm giới hạn đó, nhưng biểu thức không có bảo đảm toán học tổng quát.

Cách rõ hơn:

```cpp
const std::size_t vector_end =
    count - count % width;

for (std::size_t i = 0; i < vector_end; i += width) {
    // i <= vector_end - width, nên bước kế tiếp
    // không vượt quá count nếu count hợp lệ.
}
```

Không cần tính `ceil(count / width) * width` chỉ để tìm giới hạn: công thức làm tròn lên có thể vượt phạm vi count và gây nguy cơ đọc vượt mảng nếu dùng sai.

### 4.3. Phân biệt độ dài logic và độ dài cấp phát

Một buffer có thể cấp phát **24 float32** nhưng chỉ có **19 phần tử logic**. Khi đó:

- `logicalCount = 19`.
- `physicalCapacity = 24`.

Vòng xử lý tail phải tuân thủ **hợp đồng**: có được phép đọc/ghi phần đệm hay không, padding đã được khởi tạo, và output có bị lộ phần đệm không.

Một buffer lớn hơn không tự chứng minh rằng đọc qua phạm vi logic luôn đúng. Nếu phần ngoài `logicalCount` thuộc một record khác, có giá trị không khởi tạo hoặc mang dữ liệu nhạy cảm, đọc/ghi vượt logic có thể gây sai nghiêm trọng.

## 5. TypeScript: minh họa chia lane nhưng không giả vờ có SIMD thật

TypeScript/JavaScript không cung cấp một cú pháp intrinsics AVX2 thông thường như C++. Việc chia vòng lặp thành nhóm 8 phần tử trong TypeScript chỉ minh họa **cấu trúc thuật toán**. Runtime có thể JIT/vectorize trong vài điều kiện, nhưng **không được tuyên bố đã dùng SIMD CPU** khi chưa kiểm tra generated code hoặc profiler.

### 5.1. Reference scalar độc lập

```typescript
function addScalar(
  a: Float32Array,
  b: Float32Array
): Float32Array {
  if (a.length !== b.length) {
    throw new RangeError("a và b phải cùng số phần tử");
  }

  const result = new Float32Array(a.length);

  for (let i = 0; i < a.length; i++) {
    result[i] = a[i] + b[i];
  }

  return result;
}
```

`Float32Array` nhận giá trị dạng 32-bit float khi đọc/ghi phần tử; toán `+` trong JavaScript sử dụng ngữ nghĩa `number` trước khi ghi kết quả vào float32. Với ví dụ cộng từng cặp, kết quả lưu ở output có precision của float32.

### 5.2. Chunked loop có scalar tail

```typescript
function addInGroups(
  a: Float32Array,
  b: Float32Array,
  width: number
): Float32Array {
  if (a.length !== b.length) {
    throw new RangeError("a và b phải cùng số phần tử");
  }

  const plan = planTail(a.length, width);
  const result = new Float32Array(a.length);

  // Đây là nhóm vòng lặp JS, không bảo đảm vector instruction.
  for (let base = 0; base < plan.vectorEnd; base += width) {
    for (let lane = 0; lane < width; lane++) {
      const index = base + lane;
      result[index] = a[index] + b[index];
    }
  }

  // Epilogue: phần dư được xử lý riêng.
  for (let i = plan.vectorEnd; i < plan.count; i++) {
    result[i] = a[i] + b[i];
  }

  return result;
}
```

Hàm này có những đặc tính quan trọng:

- Không xử lý `i >= N`.
- Không để lại phần tử cuối có giá trị mặc định 0 nếu nó cần được cộng.
- Hỗ trợ \(W=1\), \(W>N\), \(N=0\) vì `planTail` kiểm tra miền.
- Tạo output mới, không mutate input.
- Nếu `width` rất lớn, vòng lặp inner vẫn phải xử lý từng phần tử, không có phép SIMD thần kỳ.

### 5.3. Chạy thử với số phần tử không chia hết

```typescript
const a = new Float32Array([
  1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11
]);

const b = new Float32Array([
  10, 20, 30, 40, 50, 60, 70, 80, 90, 100, 110
]);

const grouped = addInGroups(a, b, 8);
const reference = addScalar(a, b);

console.log(Array.from(grouped));
// [11, 22, 33, 44, 55, 66, 77, 88, 99, 110, 121]

console.log(Array.from(reference));
// [11, 22, 33, 44, 55, 66, 77, 88, 99, 110, 121]
```

Ở đây \(N=11\), \(W=8\), nên phần tử cuối `8, 9, 10` thuộc tail. Nếu bỏ scalar epilogue, kết quả ở ba vị trí đó sẽ là 0 của buffer mới — **một lỗi logic có thể không bị phát hiện khi test chỉ dùng N chia hết cho 8**.

### 5.4. Khởi tạo output bằng 0 không phải kiểm thử tính đúng

`new Float32Array(N)` tạo buffer zero-initialized. Nếu công thức thật tình cờ cho ra 0 ở những vị trí bị bỏ sót, test đơn giản có thể không phát hiện.

Trong kiểm thử, hãy dùng input mà output của mọi phần tử có thể được phân biệt, hoặc dùng **sentinel/coverage counter** trong bản reference. Đừng coi việc “không crash” là bằng chứng các lane đã được xử lý đủ.

## 6. Ví dụ C++ AVX2: cộng mảng với scalar tail an toàn

Để thấy SIMD thật, xem một ví dụ **C++ sử dụng AVX2 intrinsics**. Với float32, một vector 256 bit chứa **8 lane**.

**Phạm vi:** giả định các buffer `a`, `b` và `out` có ít nhất `n` phần tử hợp lệ; các vùng output không chồng lấp một phần theo cách gây phụ thuộc giữa những lần load/store. Cho phép `out` trùng hoàn toàn `a` hoặc `b` khi thao tác cộng từng phần tử độc lập, nhưng không tùy tiện truyền những con trỏ trỏ vào các offset chồng lấp khác nhau. Ví dụ dùng `std::vector` trong test để bảo đảm cấp phát.

### 6.1. Hàm có nhánh AVX2 và fallback

```cpp
#include <cstddef>
#include <cstdint>
#include <vector>
#include <cassert>
#include <cmath>

#if defined(__AVX2__)
  #include <immintrin.h>
#endif

void add_arrays(
    const float* a,
    const float* b,
    float* out,
    std::size_t n
) {
#if defined(__AVX2__)
    constexpr std::size_t W = 8;
    const std::size_t vector_end = n - n % W;

    std::size_t i = 0;
    for (; i < vector_end; i += W) {
        // loadu: không đòi địa chỉ căn chỉnh 32 byte.
        const __m256 va = _mm256_loadu_ps(a + i);
        const __m256 vb = _mm256_loadu_ps(b + i);
        const __m256 vc = _mm256_add_ps(va, vb);

        _mm256_storeu_ps(out + i, vc);
    }

    // Xử lý từ vector_end đến n - 1.
    for (; i < n; ++i) {
        out[i] = a[i] + b[i];
    }
#else
    // Đường fallback không yêu cầu AVX2.
    for (std::size_t i = 0; i < n; ++i) {
        out[i] = a[i] + b[i];
    }
#endif
}

int main() {
    for (std::size_t n = 0; n <= 33; ++n) {
        std::vector<float> a(n);
        std::vector<float> b(n);
        std::vector<float> out(n);

        for (std::size_t i = 0; i < n; ++i) {
            a[i] = static_cast<float>(i);
            b[i] = static_cast<float>(i * 2);
        }

        add_arrays(a.data(), b.data(), out.data(), n);

        for (std::size_t i = 0; i < n; ++i) {
            assert(out[i] == a[i] + b[i]);
        }
    }
}
```

**Tại sao vòng đầu không vượt biên?**

- `vector_end` là bội số của 8 không lớn hơn `n`.
- Mọi vòng được thực thi khi `i < vector_end`.
- Với mỗi vòng, vị trí cuối được đọc là `i + 7 < vector_end <= n`.
- `_mm256_loadu_ps` và `_mm256_storeu_ps` chỉ được gọi cho **8 phần tử đã được bảo đảm nằm trong mảng**.
- Scalar tail không đọc địa chỉ `n`.

### 6.2. Về khả năng chạy trên CPU

`#if defined(__AVX2__)` chỉ cho biết **nhánh mã được biên dịch** khi cờ mục tiêu hỗ trợ AVX2. Nếu biên dịch toàn binary với AVX2 và chạy trên CPU/OS không hỗ trợ, chương trình có thể gặp **illegal instruction**. Đây **không phải cơ chế runtime detection**.

Trong ứng dụng cần chạy trên nhiều loại CPU, có thể:

1. Biên dịch các phiên bản scalar và AVX2 bằng cờ/target phù hợp.
2. Chỉ thực thi nhánh AVX2 sau khi kiểm tra khả năng CPU/OS (hoặc dùng cơ chế multiversioning/dispatch đáng tin cậy).
3. Luôn giữ scalar fallback.
4. Kiểm thử các binary và điều kiện CPU được hỗ trợ.

Không tự giả định “x86-64 nghĩa là AVX2”; hỗ trợ và cấu hình OS khác nhau.

### 6.3. Load căn chỉnh và không căn chỉnh

`_mm256_loadu_ps` là unaligned load; không yêu cầu `a + i` được căn chỉnh 32 byte. Ngược lại, `_mm256_load_ps` là intrinsic load có yêu cầu căn chỉnh phù hợp; dùng sai có thể gây lỗi hoặc hành vi không hợp lệ theo nền tảng.

Căn chỉnh và hiệu năng là vấn đề **khác** với xử lý tail:

- **Tail:** số phần tử còn lại nhỏ hơn W.
- **Alignment:** địa chỉ bắt đầu có thẳng hàng với ranh giới mong muốn không.

Một buffer có địa chỉ căn chỉnh hoàn hảo vẫn có tail khi \(N\bmod W\ne0\). Ngược lại, dữ liệu có \(N\) chia hết cho W vẫn có thể không căn chỉnh.

## 7. Masked/predicated vector tail: xử lý lane còn lại trong một vector

Một số tập lệnh hỗ trợ **mask register/predication**, cho phép chỉ kích hoạt những lane hợp lệ của phép load, tính và store.

Với \(N=19\), \(W=8\):

```text
vector 0: [● ● ● ● ● ● ● ●]
vector 1: [● ● ● ● ● ● ● ●]
tail:     [● ● ● ○ ○ ○ ○ ○]

●: lane hợp lệ, phải xử lý.
○: lane không thuộc miền logic, không được đọc/ghi ngoài buffer.
```

Đây thường được gọi là **masked tail**. Nó có thể giảm overhead của scalar epilogue trong một số workload, nhưng hiệu quả phụ thuộc CPU, tập lệnh, độ dài tail và loại phép toán.

### 7.1. Phân biệt mask dữ liệu với masked memory access

Một cách **sai**:

```text
Sai:
    vector = unmasked_load(a + vectorEnd)   // đọc đủ W lane
    vector = blend(vector, 0, mask)         // sau đó mới lọc lane

Nếu chỉ còn r < W phần tử được cấp phát hợp lệ,
unmasked_load đã đọc vượt biên trước khi blend.
```

Một mask chỉ loại bỏ kết quả **sau khi load** không làm load vốn đã vượt mảng trở nên an toàn.

Phải dùng **instruction load/store có ngữ nghĩa mask bảo vệ truy cập bộ nhớ**, hoặc bảo đảm vùng padding được cấp phát/khởi tạo, hoặc xử lý bằng scalar. Mỗi instruction set có quy tắc riêng: **không tự suy từ tên “mask” rằng mọi phép truy cập được fault-suppressing**.

### 7.2. Ví dụ AVX-512F cho float32 với masked tail

Một ví dụ thứ hai cho CPU có AVX-512F và một vector float32 **16 lane**:

```cpp
#include <cstddef>

#if defined(__AVX512F__)
  #include <immintrin.h>

void add_avx512_masked(
    const float* a,
    const float* b,
    float* out,
    std::size_t n
) {
    constexpr std::size_t W = 16;
    const std::size_t vector_end = n - n % W;

    std::size_t i = 0;
    for (; i < vector_end; i += W) {
        const __m512 va = _mm512_loadu_ps(a + i);
        const __m512 vb = _mm512_loadu_ps(b + i);
        const __m512 sum = _mm512_add_ps(va, vb);
        _mm512_storeu_ps(out + i, sum);
    }

    const std::size_t tail = n - i;
    if (tail != 0) {
        // 1 <= tail <= 15, nên 1u << tail là hợp lệ.
        const __mmask16 mask =
            static_cast<__mmask16>((1u << tail) - 1u);

        const __m512 va =
            _mm512_maskz_loadu_ps(mask, a + i);
        const __m512 vb =
            _mm512_maskz_loadu_ps(mask, b + i);

        const __m512 sum = _mm512_add_ps(va, vb);
        _mm512_mask_storeu_ps(out + i, mask, sum);
    }
}
#endif
```

**Điểm cần nhớ:**

- `_mm512_maskz_loadu_ps` chỉ tải các lane được mask bật và đặt lane không hoạt động thành zero theo ngữ nghĩa intrinsic/tập lệnh tương ứng.
- `_mm512_mask_storeu_ps` chỉ ghi những lane được bật.
- Phần tử `n` trở đi không nằm trong tập lane được bật.
- `if (tail != 0)` tránh thao tác tail không cần thiết khi \(N\) chia hết cho 16.
- Giá trị `tail` luôn trong `0..15`. Dịch `1u << tail` không dùng `tail=32`, do đó không gặp undefined behavior do shift quá số bit kiểu `unsigned int` ở ví dụ này.
- Mã này yêu cầu nhánh AVX-512F thực sự được biên dịch và chạy trên CPU/OS hỗ trợ; sản phẩm chạy đa cấu hình cần runtime dispatch/fallback.

**Không khẳng định masked tail luôn nhanh hơn scalar tail.** Mask operations, decode/dispatch và chênh lệch tần số CPU trên một số kiến trúc có thể làm tradeoff khác nhau. Nếu tail trung bình chỉ 1–2 phần tử, scalar fallback có thể rất hợp lý.

## 8. Padding: làm tròn vùng cấp phát thay vì xử lý tail riêng

Một phương án là **cấp phát thêm phần đệm** để chiều dài vật lý trở thành bội số của W:

\[
N_{\text{padded}}=\left\lceil\frac NW\right\rceil W.
\]

Ví dụ \(N=19,W=8\) ⇒ \(N_{\text{padded}}=24\).

```text
Logical:  [x0 x1 ... x18]
Physical: [x0 x1 ... x18 pad pad pad pad pad]
                         └──── 5 lane thêm ────┘
```

Nếu **được phép xử lý cả vùng vật lý** và padding đã được khởi tạo, code có thể chạy ba vector đầy đủ. Nhưng padding không phải lựa chọn mặc định: nó **thay đổi hợp đồng kích thước**, yêu cầu ownership và có thể tạo kết quả phụ không mong muốn.

### 8.1. Tính kích thước padding mà không tràn

Công thức làm tròn lên kiểu `((N+W-1)/W)*W` có thể tràn ở `N+W-1` trước khi chia. Với số nguyên có giới hạn, hãy tính phần dư trước:

```typescript
function paddedCount(count: number, width: number): number {
  const plan = planTail(count, width);
  const needed =
    plan.remainder === 0 ? 0 : width - plan.remainder;

  if (count > Number.MAX_SAFE_INTEGER - needed) {
    throw new RangeError("Kích thước padded vượt số nguyên an toàn");
  }

  return count + needed;
}

console.log(paddedCount(19, 8)); // 24
console.log(paddedCount(16, 8)); // 16
console.log(paddedCount(0, 8));  // 0
```

Việc kiểm tra `Number.MAX_SAFE_INTEGER` chỉ bảo vệ phép tính số trong JavaScript; **không bảo đảm** runtime cho phép cấp phát typed array lớn đến thế. Allocator và giới hạn bộ nhớ vẫn phải được kiểm soát.

### 8.2. Giá trị padding phải đúng phép toán

Với phép cộng tổng (*sum reduction*), phần tử đệm có thể dùng **0** vì \(x+0=x\). Với phép nhân tích, có thể dùng **1**. Với phép tìm max/min, giá trị trung tính toán học thường là \(-\infty\)/\(+\infty\) theo ngữ nghĩa phép toán; nhưng **NaN, sentinel, giá trị khởi tạo và chính sách không số** cần được xử lý rõ.

Không thể đưa 0 vào mọi padding:

| Phép toán | Giá trị đệm thường cần, nếu dùng để reduce | Rủi ro |
|---|---|---|
| Tổng các số | 0 | Sai số float khi thay thứ tự cộng |
| Tích các số | 1 | Overflow/underflow, NaN |
| Max | \(-\infty\) | Nếu dữ liệu cho phép NaN, định nghĩa max khác nhau |
| Min | \(+\infty\) | Tương tự NaN và comparators |
| Trung bình | Tổng dùng 0, **đếm chỉ N logic** | Chia cho N padded sẽ sai |
| Đếm phần tử thỏa | Lane đệm phải không được tính | Predicate có thể chọn padding |
| Ghi output theo ID | Không được xuất lane đệm | Có nguy cơ tạo bản ghi giả |
| Có side effect mỗi phần tử | Padding thường không được phép gây effect | Gọi I/O/ghi event thừa |

### 8.3. Padding vật lý khác thêm phần tử nghiệp vụ

Khi API nói có **19 cảm biến**, không thể tăng số cảm biến lên **24** chỉ để thuận SIMD. Padding phải là chi tiết nội bộ và output chỉ công bố đúng 19 phần tử logic.

Nếu dùng AoS/SoA, các cột có thể cùng padding nhưng vẫn phải giữ **cùng mapping entity → index** trong đoạn hợp lệ. Không để “entity giả” ở tail tham gia logic cảnh báo, thanh toán hay truy vấn.

### 8.4. So sánh padding với scalar tail

- **Padding:** có thể làm vòng lặp nội bộ đơn giản; đổi lại cấp phát, khởi tạo và có thể xử lý thêm lane.
- **Scalar tail:** không cần cấp phát thêm; xử lý một đoạn ngắn, đơn giản và an toàn.
- **Masked tail:** giữ độ rộng vector nhưng chỉ bật lane hợp lệ; cần ISA hỗ trợ và code đúng.
- **Vector length linh hoạt:** trên ISA phù hợp có thể chọn số lane hoạt động theo phần còn lại.

Hãy chọn theo workload, không theo cảm giác rằng “code luôn chạy vector là tối ưu”.

## 9. Alignment prologue và tail là hai bài toán riêng

Khi địa chỉ đầu vào không căn chỉnh theo ranh giới vector mong muốn, compiler hoặc lập trình viên có thể chạy **scalar prologue** để đi tới địa chỉ căn chỉnh, sau đó mới chạy vector loop và cuối cùng là tail.

```text
[scalar head] [vector full blocks] [scalar or masked tail]
  prologue          main                  epilogue
```

Ví dụ cần căn chỉnh theo 32 byte, nhưng con trỏ bắt đầu lệch 8 byte. Nếu mỗi float32 rộng 4 byte, có thể xử lý vài phần tử đầu để tới địa chỉ phù hợp. **Số phần tử phải peel phụ thuộc địa chỉ, kích thước phần tử và điều kiện alignment**, không phải chỉ phụ thuộc \(N\bmod W\).

### 9.1. Hai trường hợp cần phân biệt

- **Unaligned load/store:** intrinsic như `_mm256_loadu_ps` thường tránh yêu cầu căn chỉnh nghiêm, có thể phù hợp hơn việc tự peel.
- **Aligned load/store:** nếu muốn dùng chỉ dẫn có yêu cầu căn chỉnh, phải bảo đảm địa chỉ thực sự đáp ứng, không chỉ vì `i` là bội số của W.

Nếu `a`, `b` và `out` có **độ lệch căn chỉnh khác nhau**, peel theo `a` không tự khiến tất cả cùng aligned. Chọn instruction hoặc layout theo các địa chỉ thực.

### 9.2. Lợi ích không phải lúc nào cũng lớn

Trên CPU hiện đại, nhiều kiểu unaligned load/store có thể khá hiệu quả khi không cắt qua ranh giới bất lợi. Tự thêm prologue và các nhánh có thể làm code khó hơn mà không cải thiện đáng kể.

Chỉ thực hiện kỹ thuật peeling khi có **điều kiện an toàn rõ** và đo được lợi ích.

## 10. Loop unrolling và tail của một nhóm lớn hơn

Một phép tối ưu khác là **unrolling**: xử lý nhiều vector trên mỗi vòng.

Giả sử mỗi vector có \(W=8\) lane và unroll factor \(U=4\). Một vòng chính có thể xử lý:

\[
B=U\times W=32\text{ phần tử}.
\]

Khi \(N=77\):

```text
Hai vòng unrolled:   2 × 32 = 64
Vector còn đủ:       1 × 8  =  8
Scalar tail:         5
Tổng:               64 + 8 + 5 = 77
```

Mẫu ba cấp:

```text
i = 0

while i + B <= N:
    xử lý U vector đầy đủ
    i += B

while i + W <= N:
    xử lý 1 vector đầy đủ
    i += W

while i < N:
    xử lý 1 phần tử
    i += 1
```

**Trong mã integer production**, nên tính giới hạn bằng `N - N%B` và `N - N%W` để tránh biểu thức `i+B` overflow. Với các đoạn song song nhiều tầng, phải chứng minh các khoảng không giao nhau.

### 10.1. Vì sao không chỉ xử lý tail bằng scalar sau unroll?

Nếu kết thúc phần unrolled tại 64 rồi dùng scalar xử lý 13 phần tử, có thể mất một vector đầy đủ 8 lane. Phương án hai mức vector giúp tận dụng thêm nhóm đủ trước khi tới tail thật sự.

Nhưng unrolling có đánh đổi:

- Code size và pressure lên instruction cache.
- Register pressure và spilling.
- Số nhánh và cách scheduler thực thi.
- Mẫu truy cập memory và dependency.
- Overhead khi mảng thường rất ngắn.

Không tự viết unroll lớn khi compiler đã tối ưu tốt hoặc instruction cache trở thành bottleneck.

## 11. Auto-vectorization và xử lý tail do compiler sinh ra

Trong nhiều trường hợp, **vòng lặp scalar đơn giản** đã đủ để compiler tự vectorize:

```cpp
#include <cstddef>

void add_plain(
    const float* a,
    const float* b,
    float* out,
    std::size_t n
) {
    for (std::size_t i = 0; i < n; ++i) {
        out[i] = a[i] + b[i];
    }
}
```

Compiler tối ưu có thể tạo:

1. Kiểm tra kích thước đủ lớn để vector hóa hay không.
2. Kiểm tra alias/alignment nếu cần.
3. Vector loop xử lý các block đủ.
4. Scalar tail hoặc masked tail.
5. Scalar fallback với input ngắn hoặc không đáp ứng điều kiện.

Tất cả **phụ thuộc compiler, cờ build, target ISA, các aliasing preconditions và loại phép toán**. Không có bảo đảm compiler đã vectorize chỉ vì code dùng `for`.

### 11.1. Chẩn đoán khi compiler không vectorize

Các nguyên nhân thường gặp:

- Có phụ thuộc giữa các vòng lặp.
- Hai con trỏ output và input có thể **overlap** theo cách làm thứ tự ghi ảnh hưởng kết quả.
- Gọi hàm không inline hoặc có side effect.
- Kiểm tra điều kiện có nhánh phức tạp.
- Loop trip count thường quá ngắn.
- Cấu trúc dữ liệu không có mẫu load/store phù hợp.
- Yêu cầu số học chính xác/có exception hoặc thứ tự cố định cản trở phép biến đổi.
- Cờ build chưa bật tối ưu hay chưa chọn target.

Một bước nên làm trước khi viết intrinsics là **xem compiler vectorization report hoặc disassembly** trên toolchain đang dùng. Điều chỉnh layout và hợp đồng alias có thể giúp compiler sinh mã tốt mà vẫn giữ một implementation đơn giản.

### 11.2. Không đánh đổi tính đúng lấy khả năng vector hóa

Một số cờ tối ưu “fast math” cho phép compiler thay đổi quy tắc số thực, giả định không có NaN/Infinity hoặc tái kết hợp phép cộng. Điều này có thể không đáp ứng hợp đồng tính toán.

Với tiền tệ, số điểm, tổng thống kê cần tái lập và hệ thống kiểm toán, cần chọn **kiểu dữ liệu, precision, xử lý overflow, thứ tự và điều kiện tương đương** trước khi bật những cờ nới lỏng.

## 12. Reduction: phần dư không chỉ là các lần store bị thiếu

Với phép biến đổi từng phần tử như `out[i]=a[i]+b[i]`, mỗi index độc lập. Với phép **reduction** như sum, max, min hoặc dot product, phần dư phải được **gộp đúng vào kết quả tích lũy**.

### 12.1. Tổng bằng lane accumulator

Giả sử vector có \(W=4\) lane, \(N=10\):

```text
Dữ liệu:       x0 x1 x2 x3 | x4 x5 x6 x7 | x8 x9
accumulator:   a0 a1 a2 a3

Sau 2 vector:
 a0 = x0 + x4
 a1 = x1 + x5
 a2 = x2 + x6
 a3 = x3 + x7

Reduce lane accumulators:
 total = a0 + a1 + a2 + a3

Scalar tail:
 total += x8
 total += x9
```

Tất cả 10 phần tử đã được tính đúng **về mặt tập phần tử**.

Tuy nhiên, thứ tự cộng **khác** với vòng scalar từ `x0` đến `x9`. Với float32/float64, phép cộng không kết hợp tuyệt đối: kết quả có thể khác nhau ở bit thấp.

### 12.2. Reference và grouped reduction bằng TypeScript

```typescript
function sumReference(values: Float32Array): number {
  let total = 0;
  for (let i = 0; i < values.length; i++) {
    total += values[i];
  }
  return total;
}

function sumByLanes(
  values: Float32Array,
  width: number
): number {
  const plan = planTail(values.length, width);
  const laneSums = new Float64Array(width);

  for (let base = 0; base < plan.vectorEnd; base += width) {
    for (let lane = 0; lane < width; lane++) {
      laneSums[lane] += values[base + lane];
    }
  }

  let total = 0;
  for (let lane = 0; lane < width; lane++) {
    total += laneSums[lane];
  }

  for (let i = plan.vectorEnd; i < values.length; i++) {
    total += values[i];
  }

  return total;
}
```

`sumByLanes` minh họa cách tách lane accumulator và tail, **không bảo đảm chạy SIMD**. `Float64Array` giữ accumulator ở độ chính xác double khi làm trong JavaScript; nếu muốn so với native SIMD float32 accumulator, cần bảo đảm **cùng kiểu accumulator và quy tắc rounding**.

**Hợp đồng cần phân biệt:**

- **Đúng tập dữ liệu:** mọi phần tử đã được cộng một lần.
- **Đúng số học tuyệt đối:** tổng toán học lý tưởng.
- **Đúng kết quả bitwise:** thứ tự và precision thực thi phải được kiểm soát.

Một phép kiểm thử có thể yêu cầu **tolerance** khi bài toán cho phép; nếu hệ thống cần bitwise reproducibility, phải thiết kế thứ tự reduce nhất quán hoặc thuật toán tổng có tính xác định.

### 12.3. Trung bình: không chia cho độ dài đã padding

Giả sử \(N=10,W=8\), padding thành 16 số và điền số 0. Tổng các số thật có thể không đổi, nhưng:

\[
\mathrm{mean}=\frac{\sum_{i=0}^{9}x_i}{10}
\]

**không phải** chia cho 16.

Nếu một pipeline đếm số lane hoặc số record để tính thống kê, phải phân biệt **logical count** và **physical capacity**.

### 12.4. Max/min cần giá trị khởi tạo đúng

Dùng `0` làm giá trị khởi tạo của phép max trên mảng toàn số âm có thể sai:

```typescript
const values = [-7, -3, -10];

// Sai nếu dùng max = 0: kết quả thành 0 dù không có phần tử 0.
```

Với max, giá trị khởi tạo thường là \(-\infty\) hoặc phần tử đầu tiên khi mảng không rỗng. Nhưng nếu `NaN` được phép, hãy định nghĩa rõ `NaN` bị bỏ qua, lan truyền hay gây lỗi. Tail/padding phải giữ cùng chính sách.

## 13. Tại sao masked tail không tự giải quyết dependency giữa các lane?

SIMD thích hợp khi phép toán trên các lane **độc lập**. Tail masking chỉ nói **lane nào hợp lệ**, không xóa phụ thuộc giữa các phần tử.

Ví dụ prefix sum:

\[
y_i=\sum_{j=0}^{i}x_j.
\]

Giá trị `y[i]` phụ thuộc kết quả những phần tử trước. Không thể thay bằng `y[i]=x[i]` theo vector rồi xử lý tail mà vẫn đúng. Cần thuật toán **parallel prefix/scan**, mang trạng thái giữa block và xử lý tail phù hợp.

Tương tự:

- **Moving average** cần các phần tử lân cận.
- **Convolution** có halo ở đầu/cuối.
- **Mô phỏng thời gian** có thể phụ thuộc trạng thái vừa cập nhật.
- **State machine** phải xử lý event theo thứ tự.
- **Early exit** phải trả phần tử thỏa điều kiện đầu tiên theo thứ tự nguồn.

Một tail mask không làm những bài toán này thành independent-lane map.

### 13.1. Giữ thứ tự khi tìm first match

Nếu API yêu cầu chỉ số **nhỏ nhất** có giá trị vượt ngưỡng, vector comparison có thể tạo bitmask các lane thỏa. Kết quả đúng phải lấy:

1. Vector block được xét **theo thứ tự chỉ số tăng**.
2. Trong bitmask, chọn **lane có chỉ số thấp nhất** được bật.
3. Tail cũng xét theo thứ tự tương ứng.

Nếu thực thi nhiều chunk song song, kết quả cuối phải chọn chỉ số toàn cục nhỏ nhất, không phải “worker nào báo trước”.

### 13.2. Fail-fast và lỗi đầu tiên

Nếu mỗi phần tử có thể gây lỗi, một vector xử lý nhiều lane cùng lúc có thể phát hiện nhiều lỗi. Chính sách phải xác định:

- Dừng ở lỗi đầu tiên theo index hay trả tất cả lỗi?
- Có được phép tính các phần tử sau lỗi không?
- Có side effect nào đã xảy ra trước khi phát hiện lỗi?
- Bản ghi nào được coi là đã commit?

Với batch yêu cầu all-or-nothing, có thể tách **validate toàn bộ** khỏi **transform/commit**, tránh trộn phép tối ưu SIMD với các hiệu ứng nửa chừng.

## 14. Ma trận, hàng và phần dư theo từng chiều

Một ma trận row-major có \(R\) hàng, \(C\) cột:

\[
\operatorname{offset}(r,c)=rC+c.
\]

Nếu xử lý theo **hàng** và mỗi hàng có \(C=13\) phần tử, \(W=8\), mỗi hàng có:

- 1 vector đầy đủ chứa cột 0–7.
- 5 phần tử tail chứa cột 8–12.

```text
Row 0: [ 8 phần tử SIMD ][ 5 phần tử tail ]
Row 1: [ 8 phần tử SIMD ][ 5 phần tử tail ]
Row 2: [ 8 phần tử SIMD ][ 5 phần tử tail ]
```

### 14.1. Không được “vô tình” đọc sang hàng kế tiếp

Nếu tính toán yêu cầu **mỗi hàng độc lập**, vector load từ cuối hàng trước sang đầu hàng sau có thể sai mặc dù địa chỉ bộ nhớ vẫn nằm trong cùng buffer vật lý.

Ví dụ:

- Convolution theo hàng cần biết ranh giới từng hàng.
- Row-wise mean cần đếm đúng \(C\).
- Mỗi hàng có trạng thái hoặc ngưỡng riêng.
- Padding của mỗi hàng có thể là vùng không hợp lệ về logic.

Do đó cần dựa trên **row length và row stride**, không chỉ tổng kích thước \(R\times C\).

### 14.2. TypeScript: row-wise transform với tail

```typescript
function scaleRowsInGroups(
  input: Float32Array,
  rows: number,
  cols: number,
  factor: number,
  width: number
): Float32Array {
  if (
    !Number.isSafeInteger(rows) ||
    !Number.isSafeInteger(cols) ||
    rows < 0 ||
    cols < 0 ||
    !Number.isSafeInteger(rows * cols) ||
    rows * cols !== input.length ||
    !Number.isFinite(factor)
  ) {
    throw new RangeError("Ma trận hoặc factor không hợp lệ");
  }

  const rowPlan = planTail(cols, width);
  const output = new Float32Array(input.length);

  for (let row = 0; row < rows; row++) {
    const base = row * cols;

    for (let col = 0; col < rowPlan.vectorEnd; col += width) {
      for (let lane = 0; lane < width; lane++) {
        const i = base + col + lane;
        output[i] = input[i] * factor;
      }
    }

    for (let col = rowPlan.vectorEnd; col < cols; col++) {
      const i = base + col;
      output[i] = input[i] * factor;
    }
  }

  return output;
}
```

Ví dụ dùng **mỗi hàng một tail riêng**. Nó tương thích với nhiều phép toán độc lập theo ô; nếu bài toán chỉ cần scale mọi phần tử và không phân biệt hàng, có thể quét toàn bộ mảng liên tục rồi xử lý **một tail tổng**. Hai hướng có hiệu năng khác, nhưng chỉ được chọn sau khi xác nhận hợp đồng.

### 14.3. Pitch và row stride có padding

Một số ảnh/ma trận có `rowStride > cols`, vì mỗi hàng được căn chỉnh theo block. Khi đó địa chỉ:

\[
\operatorname{offset}(r,c)=r\cdot rowStride+c.
\]

Không dùng `r * cols + c` nếu bố cục vật lý có stride khác. Nếu tail bị bỏ sót, lỗi có thể chỉ xuất hiện ở mép phải của ảnh, rất khó phát hiện khi test với kích thước đẹp như 64×64.

## 15. SoA, nhiều cột và tail nhất quán

Trong **Structure of Arrays (SoA)**, một phép biến đổi thường truy cập nhiều cột theo **cùng entity index**:

```text
entityIds:      [id0 id1 id2 ... idN-1]
positionX:      [ x0  x1  x2 ...  xN-1]
velocityX:      [vX0 vX1 vX2 ... vXN-1]
enabled:        [  1   0   1 ...    1 ]
```

Nếu \(N=19\), \(W=8\), tất cả các cột liên quan phải có đủ **19 phần tử logic** và cùng mapping entity → index. Không được để `positionX` xử lý tail đến index 18 nhưng `velocityX` dừng ở index 15.

### 15.1. Ví dụ update theo batch với scalar tail

```typescript
type MotionColumns = Readonly<{
  positionX: Float32Array;
  velocityX: Float32Array;
  enabled: Uint8Array;
}>;

function advanceMotionOwned(
  data: MotionColumns,
  dt: number,
  width: number
): void {
  const n = data.positionX.length;

  if (
    data.velocityX.length !== n ||
    data.enabled.length !== n ||
    !Number.isFinite(dt)
  ) {
    throw new RangeError("Cột không khớp hoặc dt không hữu hạn");
  }

  const plan = planTail(n, width);

  for (let base = 0; base < plan.vectorEnd; base += width) {
    for (let lane = 0; lane < width; lane++) {
      const i = base + lane;
      if (data.enabled[i] !== 0) {
        data.positionX[i] += data.velocityX[i] * dt;
      }
    }
  }

  for (let i = plan.vectorEnd; i < n; i++) {
    if (data.enabled[i] !== 0) {
      data.positionX[i] += data.velocityX[i] * dt;
    }
  }
}
```

**Đây vẫn là nhóm vòng lặp JavaScript**, không bảo đảm CPU SIMD. Hàm **mutate `positionX` tại chỗ**: chỉ dùng khi caller có quyền sở hữu riêng buffer và không có reader cần snapshot cũ.

### 15.2. Phép tính hai bước và FMA

Compiler/hardware có thể dùng **fused multiply-add (FMA)** để tính `position + velocity * dt`, làm phép nhân và cộng trong một phép toán có quy tắc rounding khác với hai phép riêng biệt. Nếu kết quả phải giống bitwise với đường scalar tham chiếu, cần xác định chính sách FMA và kiểu dữ liệu.

Một phép toán ở float32 dùng SIMD có thể làm tròn khác so với JavaScript `number` được ghi vào `Float32Array`. Với hệ thống yêu cầu cùng kết quả trên nhiều CPU, không nên hứa bitwise equality chỉ vì công thức toán học giống nhau.

### 15.3. Hiệu năng tail khi tỷ lệ entity bật rất thấp

Nếu phần lớn `enabled[i]=0`, việc duyệt toàn bộ cột có thể lãng phí. Có thể cân nhắc compact danh sách active entity, bitset hoặc index, thay vì chỉ tối ưu scalar tail.

**Chọn thuật toán và tập dữ liệu cần đọc trước**, sau đó mới tối ưu độ rộng vector.

## 16. Filter/compaction: output length cũng có tail

Một bài toán phổ biến của data-oriented processing là lọc \(N\) phần tử thành \(K\) phần tử còn lại:

```text
Input: [4, 9, 2, 7, 8, 1, 6]
Giữ số chẵn: [4, 2, 8, 6]
N = 7, K = 4
```

SIMD comparison có thể tạo một mask những lane thỏa predicate, nhưng **số phần tử output trên mỗi vector thay đổi**. Không thể luôn store đủ W lane vào một output dense mà không tạo lỗ hoặc ghi thừa.

Cần tách:

1. **Load/compare mask** với phần dư input.
2. **Compact/compress/scan** những lane thỏa.
3. Cập nhật con trỏ output theo **số lane được giữ**, không phải mặc định \(W\).
4. Đảm bảo output capacity và thứ tự nếu contract yêu cầu ổn định.

### 16.1. Reference stable filter

```typescript
function filterEvenStable(source: Int32Array): Int32Array {
  const retained: number[] = [];

  for (let i = 0; i < source.length; i++) {
    if (source[i] % 2 === 0) {
      retained.push(source[i]);
    }
  }

  return Int32Array.from(retained);
}
```

Hàm này bảo toàn thứ tự các phần tử thỏa điều kiện. Một implementation SIMD có thể tối ưu việc xác định mask/compact, nhưng **phải tạo đúng thứ tự và đúng độ dài logic \(K\)**.

### 16.2. Không ghi cả vector khi chỉ giữ vài lane

Một lỗi nguy hiểm là store cả 8 giá trị vào `output + cursor` khi chỉ có 3 lane hợp lệ, rồi tăng `cursor += 3`. Lần store này có thể:

- Ghi qua cuối output nếu capacity chỉ đủ \(K\).
- Ghi đè các giá trị từ vector trước/sau.
- Lộ các lane không hợp lệ.
- Tạo kết quả nhìn đúng trong vài trường hợp đơn giản nhưng sai khi phân bố predicate đổi.

Dùng instruction **compress-store** được hỗ trợ, store scalar theo những lane bật, hoặc buffer tạm có giới hạn và copy đúng số phần tử.

### 16.3. Khi output khác kích thước input

Một số API cần **hai lượt**: lượt 1 đếm bao nhiêu phần tử sẽ giữ; lượt 2 cấp phát chính xác và ghi output. Một API khác cấp phát tối đa \(N\), ghi số `K` thực rồi trả view/slice theo `K`. Cả hai có đánh đổi allocation/bandwidth và phải bảo vệ phép tính dung lượng.

## 17. Gather/scatter với tail: chỉ số hợp lệ không được tự suy ra

Một vectorized gather đọc:

\[
y_j=x_{index_j}.
\]

Có hai loại giới hạn:

1. **Tail của danh sách request**: số `j` còn lại nhỏ hơn \(W\).
2. **Biên của nguồn**: mọi `index_j` phải thuộc `0..source.length-1`.

Masked tail **chỉ xử lý loại 1**, không tự chứng minh chỉ số gather trong các lane đang hoạt động là hợp lệ.

### 17.1. Ví dụ scalar reference có kiểm tra

```typescript
function gatherValidated(
  source: Float32Array,
  indices: Uint32Array
): Float32Array {
  const result = new Float32Array(indices.length);

  for (let i = 0; i < indices.length; i++) {
    const sourceIndex = indices[i];

    if (sourceIndex >= source.length) {
      throw new RangeError("Index gather vượt phạm vi source");
    }

    result[i] = source[sourceIndex];
  }

  return result;
}
```

Khi chuyển sang SIMD gather, **mọi lane được bật** phải có chỉ số hợp lệ trước khi load. Lane tail bị tắt không được tự thực hiện truy cập bộ nhớ.

### 17.2. Scatter còn có vấn đề write conflict

Nếu hai lane scatter tới **cùng một output index**, thứ tự ghi và hành vi tranh chấp có thể quan trọng. Không được mặc định kết quả là “lane cuối thắng” trừ khi ISA/thuật toán và hợp đồng quy định rõ.

Với concurrent workers hoặc atomics, còn có vấn đề data race và memory ordering. Xử lý tail đúng **không thay thế đồng bộ**.

## 18. Vector width đa cấu hình và runtime dispatch

Một hệ thống có thể chạy trên:

- CPU chỉ hỗ trợ scalar hoặc vector 128-bit.
- CPU có AVX2 256-bit.
- CPU có AVX-512 cho một số kiểu phép toán.
- CPU Arm hỗ trợ NEON hoặc SVE.
- CPU RISC-V hỗ trợ vector extension, nếu có.

Vì vậy số lane \(W\) và chiến lược tail có thể khác nhau giữa các nhánh.

### 18.1. Interface ổn định, implementation thay đổi

```text
                   ┌─ scalar fallback
process(data, N) ──┼─ SIMD 128-bit + scalar tail
                   ├─ SIMD 256-bit + scalar/masked tail
                   ├─ SIMD 512-bit + masked tail
                   └─ vector-length-agnostic loop
```

Một API có thể **giữ nguyên semantics** dù đường thực thi khác:

- Mọi phần tử logic được xử lý đúng một lần.
- Đúng kiểu dữ liệu, rounding theo hợp đồng.
- Không OOB.
- Output order và error semantics giống nhau.
- Mọi nhánh đạt cùng yêu cầu an toàn khi input rỗng/ngắn.

Nếu mục tiêu yêu cầu **kết quả bitwise giống nhau** giữa các nhánh, cần thêm quy định về FMA, reduction order, NaN/signed zero và các phép toán có tính không kết hợp.

### 18.2. Vector-length-agnostic / predicated loop

Một mô hình mang tính khái niệm cho ISA có **vector length linh hoạt**:

```text
index = 0

while index < N:
    activeLaneCount = chooseVL(N - index)

    load only activeLaneCount lanes
    transform active lanes
    store only activeLaneCount lanes

    index += activeLaneCount
```

Với Arm SVE, predicate như `whilelt` có thể đánh dấu những lane có chỉ số còn trong phạm vi; với RISC-V Vector, thuật toán có thể đặt VL dựa trên số phần tử còn lại. Cú pháp và bảo đảm chính xác phụ thuộc ISA và compiler; pseudocode này **không phải mã intrinsic chạy trực tiếp**.

Điểm hay là mỗi bước chỉ xử lý **số lane đang còn dữ liệu**, thay vì bắt buộc một scalar loop riêng.

### 18.3. WebAssembly SIMD

WebAssembly SIMD truyền thống sử dụng vector `v128` cho nhiều phép toán. Mô hình float32 trên v128 có 4 lane. Khi xử lý một `TypedArray` dài không chia hết cho 4, vẫn phải quan tâm tail.

Với WebAssembly, **một phép load nguyên v128 không tự trở thành an toàn** nếu chỉ còn 1–3 phần tử của input ở cuối linear memory. Các cách thường gặp:

- Vòng vector chỉ trên block đủ, rồi scalar tail.
- Copy các phần tử còn lại vào một vùng tạm đủ 16 byte đã khởi tạo, xử lý vector rồi chỉ ghi số phần tử logic.
- Dùng các instruction/lane operation được hỗ trợ với chứng minh biên thích hợp.

**Không giả định rằng JavaScript gọi một hàm WebAssembly thì runtime tự xử lý tail an toàn.** Trách nhiệm là của implementation SIMD hoặc compiler đã sinh mã từ ngôn ngữ nguồn.

## 19. Số lượng phần tử thay đổi theo mỗi batch

Trong hệ thống xử lý theo lô, kích thước \(N\) có thể thay đổi liên tục:

```text
Batch 1:  8 phần tử  -> 1 vector, tail 0
Batch 2:  9 phần tử  -> 1 vector, tail 1
Batch 3:  2 phần tử  -> 0 vector, tail 2
Batch 4: 65 phần tử  -> 8 vector, tail 1
Batch 5:  0 phần tử  -> 0 vector, tail 0
```

Nếu phần lớn batch chỉ chứa 1–3 phần tử, việc gọi một kernel vector có setup/dispatch đáng kể có thể không hiệu quả. Một chiến lược có thể là **scalar fast path cho batch nhỏ**.

### 19.1. Mẫu lựa chọn nhánh theo kích thước

```text
if N < threshold:
    scalar processing
else:
    vector processing + tail
```

`threshold` không nhất thiết bằng \(W\). Nó phụ thuộc:

- Chi phí chuẩn bị và dispatch.
- ISA và độ rộng vector.
- Cách đọc/ghi memory.
- JIT/compiler.
- Bộ nhớ đầu vào đã nóng trong cache chưa.
- Số phép toán trên mỗi phần tử.
- Frequency scaling hoặc overhead runtime.

Không đưa ra một ngưỡng duy nhất như “luôn scalar nếu N<64” mà không đo.

### 19.2. Gom batch để giảm phần dư

Giả sử một service nhận 10.000 batch, mỗi batch 3 phần tử, \(W=8\). Nếu xử lý riêng từng batch, **không có block vector đủ** trong từng batch.

Nếu bài toán cho phép gom nhiều batch thành một buffer liên tục, có thể tạo những nhóm đủ và giảm tail tổng. Nhưng phải chứng minh:

- Có thể đổi/chuyển thứ tự xử lý giữa batch không?
- Mỗi batch có tenant, timestamp, version, policy khác nhau không?
- Output cần trả riêng cho từng request như thế nào?
- Gom batch có làm tăng **queue wait và p99 latency** không?
- Batch lỗi có phải rollback độc lập không?

**Không gom dữ liệu của các quyền hoặc ngữ nghĩa khác nhau chỉ để dùng SIMD.** Tính đúng và ranh giới I/O có thể quan trọng hơn một vài lane dư.

## 20. An toàn bộ nhớ: không chỉ tránh crash

### 20.1. Tail bug dễ bị che khuất

Một load quá 8 phần tử có thể vẫn không crash nếu địa chỉ vượt logic nhưng vẫn nằm trong:

- Vùng cấp phát rộng hơn.
- Cùng memory page hợp lệ.
- Buffer của record khác.
- Memory mapping có phần dữ liệu kế tiếp.

Điều đó **không biến load thành đúng**. Vẫn có thể đọc dữ liệu không thuộc input, dữ liệu không khởi tạo hoặc gây lỗi logic/bảo mật.

Trong C/C++, truy cập ngoài đối tượng/mảng theo quy tắc ngôn ngữ có thể là undefined behavior ngay cả khi chưa gây crash. Compiler có thể tối ưu dựa trên giả định chương trình không thực hiện undefined behavior.

### 20.2. Viết vượt biên nguy hiểm hơn nhiều

Một store đủ W lane khi chỉ còn r lane có thể ghi đè:

- Mảng khác nằm sau output.
- Metadata của allocator.
- Guard bytes.
- Dữ liệu nhạy cảm của request khác trong một buffer dùng chung.

Không dùng cách “store thừa rồi sửa lại” trừ khi mọi byte được ghi đều thuộc vùng đệm mà kernel **sở hữu** và được phép thay đổi.

### 20.3. Tránh đọc quá một phần tử ở C++

Một vòng vector full block phải đảm bảo:

\[
base + W - 1 < N.
\]

Điều kiện này cần đúng cho **mọi buffer** được load/store. Nếu `a` dài \(N\) nhưng `b` ngắn \(N-1\), tính `vector_end` từ `a` vẫn không bảo vệ `b`.

### 20.4. Kiểm tra length và alias ở API boundary

Một API safe có thể nhận `std::span<const float>` và `std::span<float>`, kiểm tra các độ dài bằng nhau trước khi dùng intrinsics. Với pointer API đơn giản, caller phải bảo đảm precondition.

Nếu các buffer overlap ở những offset khác nhau, việc vector hóa có thể làm thay đổi thứ tự đọc/ghi so với scalar. Phải:

- Cấm partial overlap bằng contract; hoặc
- Sao chép input khi cần; hoặc
- Thiết kế thuật toán theo hướng truy cập phù hợp; hoặc
- Dùng công cụ alias analysis/lifetime đúng của ngôn ngữ.

Tail xử lý đúng không tự bảo đảm tính đúng khi aliasing sai.

## 21. Bài kiểm thử toàn diện cho vector tail

Một test chỉ dùng \(N=16\) với \(W=8\) sẽ không phát hiện lỗi tail vì \(r=0\). Cần test nhiều giá trị quanh **ranh giới vector**.

### 21.1. Bộ kích thước tối thiểu

Với W bất kỳ, nên kiểm tra:

```text
N = 0
N = 1
N = W - 1   (nếu W > 1)
N = W
N = W + 1
N = 2W - 1
N = 2W
N = 2W + 1
N = 3W - 1
N = 3W
N = 3W + 1
N = kW + r  với nhiều k và 0 < r < W
```

Với \(W=1\), mọi \(N\) đều chia hết cho W; tail luôn bằng 0. Không nên ép một test `W-1` thành trường hợp “tail dương” khi \(W=1\).

### 21.2. Test cả phạm vi input/output và canary

Với C++ native, tạo output có **guard sentinel** trước/sau vùng cần ghi. Sau khi kernel chạy, xác minh guard không đổi. Điều này phát hiện một số kiểu **write overflow**:

```cpp
#include <vector>
#include <cassert>
#include <cstddef>

void test_write_guards(std::size_t n) {
    std::vector<float> a(n, 1.0f);
    std::vector<float> b(n, 2.0f);

    constexpr float GUARD = -12345.0f;
    std::vector<float> out(n + 2, GUARD);

    add_arrays(a.data(), b.data(), out.data() + 1, n);

    assert(out.front() == GUARD);
    assert(out.back() == GUARD);

    for (std::size_t i = 0; i < n; ++i) {
        assert(out[i + 1] == 3.0f);
    }
}
```

**Lưu ý:** guard ở output **không phát hiện mọi out-of-bounds read**. Nên chạy các bản build native với **AddressSanitizer**, **UndefinedBehaviorSanitizer** (theo khả năng hỗ trợ compiler) và công cụ kiểm tra bộ nhớ phù hợp. Nếu pointer alias hoặc input ngắn hơn khai báo, cần test riêng.

### 21.3. Kiểm tra mọi phần tử được ghi đúng một lần

Đối với thuật toán có side effect hoặc output không mặc định:

- Một reference scalar là nguồn so sánh kết quả.
- Nếu phù hợp, bản debug có thể dùng `writeCount[i]` để kiểm tra **mỗi phần tử được ghi đúng một lần**.
- Test với giá trị sentinel khác output hợp lệ.
- Kiểm tra không có store ở vùng padding không thuộc quyền sở hữu.
- Kiểm tra zero-length không truy cập phần tử đầu tiên.

Nếu output là kết quả của phép reduce, dùng phép kiểm tra **tổng số phần tử được tính** và chính sách tolerance/precision.

### 21.4. Property-based testing

Một thuộc tính mạnh cho phép map độc lập:

\[
\forall N\ge0,\ W>0,\ \forall i\in[0,N):
\quad result_{\text{vector+tail}}[i]
= result_{\text{reference}}[i]
\]

với sự tương đương đã định nghĩa (bitwise/tolerance/kiểu số). Các generator nên chọn nhiều \(N\) quanh bội của \(W\), kể cả \(N<W\), và nhiều \(W\) nếu implementation cho phép.

### 21.5. Test NaN, Infinity, signed zero và overflow khi phù hợp

Với số thực:

- `+0` và `-0` có thể mang dấu khác trong một số phép toán.
- NaN có nhiều biểu diễn và cách lan truyền phụ thuộc phép toán/ISA.
- Cộng hai giá trị lớn có thể ra Infinity.
- Subnormal có thể chịu chế độ flush-to-zero tùy CPU/compiler.
- FMA có thể thay đổi rounding so với multiply rồi add.

Không chỉ so `a === b` để chứng minh mọi semantics: `NaN===NaN` là false, còn `Object.is(-0,+0)` là false dù `-0===+0` là true. Hợp đồng phải xác định tính tương đương nào cần bảo vệ.

## 22. Benchmark: phần dư ảnh hưởng hiệu năng đến mức nào?

Bài toán hiệu năng gồm ít nhất ba thành phần:

\[
T_{\text{total}}
=T_{\text{setup}}
+qT_{\text{vector-block}}
+T_{\text{tail}}(r)
+T_{\text{memory/other}}.
\]

Đây chỉ là mô hình định tính. Cache, memory bandwidth, branch prediction, vector frequency và compiler có thể làm các thành phần không cộng tuyến tính đơn giản.

### 22.1. Một khung đo TypeScript

**Chỉ đo cấu trúc chia nhóm trong JS**, không phải tốc độ instruction AVX/NEON thực.

```typescript
type Timing = Readonly<{
  elapsedMs: number;
  checksum: number;
}>;

function timeTransform(
  runs: number,
  transform: () => Float32Array
): Timing {
  if (!Number.isSafeInteger(runs) || runs <= 0) {
    throw new RangeError("runs phải là số nguyên dương");
  }

  let checksum = 0;
  const started = performance.now();

  for (let run = 0; run < runs; run++) {
    const out = transform();
    if (out.length > 0) {
      checksum += out[0] + out[out.length - 1];
    }
  }

  return {
    elapsedMs: performance.now() - started,
    checksum
  };
}

const count = 1_000_003;
const sourceA = Float32Array.from(
  { length: count },
  (_, i) => i % 97
);
const sourceB = Float32Array.from(
  { length: count },
  (_, i) => i % 11
);

const scalarRun = timeTransform(
  5,
  () => addScalar(sourceA, sourceB)
);

const groupedRun = timeTransform(
  5,
  () => addInGroups(sourceA, sourceB, 8)
);

console.log({ scalarRun, groupedRun });
```

**Giới hạn đo:** mỗi run ở đây đều cấp phát output mới, nên thời gian có thể chịu overhead allocation và GC. `checksum` chỉ dùng một phần output để tránh bỏ hoàn toàn kết quả nhưng **không chứng minh mọi phần tử đúng**. Cần test full output riêng. Kết quả không được suy thành số lane CPU đã xử lý thực tế.

### 22.2. Các kích thước benchmark hữu ích

Chọn \(W=8\) làm giả định cho một kernel float32 AVX2:

| Kích thước | Remainder | Giá trị thử nghiệm |
|---:|---:|---|
| 0 | 0 | Overhead và an toàn input rỗng |
| 1 | 1 | Scalar-only |
| 7 | 7 | N nhỏ hơn W |
| 8 | 0 | Một vector |
| 9 | 1 | Một vector + tail nhỏ |
| 15 | 7 | Một vector + tail gần đầy |
| 16 | 0 | Hai vector |
| 17 | 1 | Hai vector + tail |
| 1.000.000 | 0 | Tập lớn chia hết |
| 1.000.001 | 1 | Tập lớn tail rất nhỏ |
| 1.000.007 | 7 | Tập lớn tail gần đầy |

Khi \(N\) rất lớn, phần tail tối đa \(W-1\) thường là **tỷ lệ phần tử nhỏ**. Khi \(N\) rất nhỏ, overhead xử lý vector setup/tail có thể chiếm tỷ lệ lớn.

### 22.3. So sánh công bằng các cách tail

Nếu muốn so:

- Scalar epilogue.
- AVX-512 masked tail.
- Padding.
- Vector-length-agnostic loop.

thì các biến thể phải cùng:

1. Kiểu phần tử và miền giá trị.
2. Phép toán, output, aliasing/ownership.
3. Số phần tử logic.
4. Chính sách NaN, rounding, overflow, side effect.
5. CPU/OS/compiler và cờ build được ghi nhận.
6. Điều kiện cấp phát và padding.
7. Warm-up/caches nếu workload thực có liên quan.
8. Số lần lặp và độ phân tán kết quả.
9. Peak memory, allocation và end-to-end latency.

Đừng so một kernel padded đã được chuẩn bị sẵn với scalar loop phải **tự cấp phát và copy dữ liệu** mỗi lần, trừ khi đó chính là workload thực và chi phí đã được tính.

### 22.4. Quan sát thêm từ profiler

Nếu có công cụ, thu thập:

- Thời gian CPU thực và cycles.
- Số vector instructions được thực thi.
- IPC/µops, register pressure/spills.
- Cache misses, memory bandwidth, memory stalls.
- Branch prediction và chi phí tail branching.
- p50/p95/p99 latency của request hoặc frame.
- Peak heap/RSS/allocated bytes.
- Power/thermal/frequency behavior trên máy mục tiêu.
- Kết quả chính xác của mọi phiên bản.

Một microbenchmark nhanh hơn không chắc khiến ứng dụng nhanh hơn nếu đoạn mã chỉ chiếm một phần nhỏ của end-to-end path.

## 23. Trường hợp tail không phải bottleneck thật sự

Giả sử một job phân tích một triệu vector phần tử, mất 120 ms:

```text
Đọc database/network:   105 ms
Giải mã và validation:     8 ms
Tính toán CPU:             5 ms
Serialize output:          2 ms
Tổng:                    120 ms
```

Nếu thay scalar tail bằng masked tail giúp **một phần rất nhỏ trong 5 ms** nhanh hơn, tổng thời gian có thể hầu như không đổi. Tối ưu I/O, batch fetch hoặc chỉ đọc những trường cần có thể đem lại lợi ích lớn hơn.

### 23.1. Định luật Amdahl

Nếu phần hot loop chiếm \(f\) tỷ lệ tổng thời gian và tăng tốc \(s\) lần, speedup lý tưởng của toàn bộ pipeline:

\[
S=\frac{1}{(1-f)+f/s}.
\]

Nếu loop chỉ chiếm 5% tổng thời gian, dù tăng tốc loop **2 lần**, toàn bộ pipeline có speedup:

\[
S=\frac{1}{0.95+0.05/2}\approx1.026.
\]

Tức là **khoảng 2,6%** nhanh hơn trong mô hình lý tưởng; tối ưu riêng **tail** sẽ thường còn ít hơn nếu nó chỉ là một phần của loop.

### 23.2. Đừng nhầm tail xử lý sai với hiệu năng tốt

Một kernel bỏ qua 3 phần tử tail có thể “nhanh hơn” vì làm **ít công việc hơn**. Không được đưa nó vào benchmark như một phiên bản hợp lệ. **Tính đúng là điều kiện tiên quyết** của mọi so sánh hiệu năng.

## 24. Quy trình lựa chọn chiến lược tail theo workload

### 24.1. Mẫu ra quyết định

```mermaid
flowchart TD
    S["Có N phần tử logic, W lane"] --> V{"Đã kiểm tra N, W,<br/>chiều dài mọi buffer?"}
    V -->|Chưa| E["Validate contract và ownership"]
    V -->|Rồi| Q{"N có đủ block vector?"}
    Q -->|Không| SC["Scalar cho N phần tử<br/>hoặc predication phù hợp"]
    Q -->|Có| F["Vector loop trên q*W phần tử"]
    F --> R{"r = N % W"}
    R -->|0| DONE["Hoàn thành"]
    R -->|r > 0| P{"ISA có masked tail<br/>an toàn và có lợi?"}
    P -->|Có| MASK["Chỉ load/store r lane"]
    P -->|Không| T{"Padding được sở hữu,<br/>khởi tạo và đúng phép toán?"}
    T -->|Có, đo thấy có lợi| PAD["Dùng vùng padded,<br/>không lộ phần giả"]
    T -->|Không| TAIL["Scalar epilogue r phần tử"]
    SC --> DONE
    MASK --> DONE
    PAD --> DONE
    TAIL --> DONE
```

Đây là sơ đồ định hướng **chứ không khẳng định padding luôn là lựa chọn sau masked tail**. Trên ISA vector length linh hoạt, một vòng predicated với VL thay đổi có thể không cần tách vòng chính/tail.

### 24.2. Những ranh giới phải xác nhận

- **Logical count** \(N\) và **physical capacity**.
- **Lane width** \(W\), kiểu phần tử, ISA và khả năng runtime.
- **Buffer lengths** cho mọi input và output.
- **Aliasing**: có chồng lấp khiến thứ tự đọc/ghi khác không?
- **Alignment**: dùng load/store tương thích địa chỉ thực.
- **Math contract**: precision, NaN, signed zero, reduction order.
- **Business contract**: có side effect, early exit, thứ tự hoặc trạng thái giữa phần tử?
- **Ownership**: ai có quyền ghi vùng output và padding?
- **Concurrency**: có worker khác sửa dữ liệu giữa validate và commit?
- **Benchmark**: có số liệu chứng minh kỹ thuật phức tạp hơn đáng dùng không?

## 25. Lỗi thường gặp và cách tránh

| Lỗi | Triệu chứng | Cách bảo vệ |
|---|---|---|
| Vòng SIMD chỉ xử lý `floor(N/W)*W` | Thiếu phần tử cuối | Scalar/masked tail |
| Dùng `ceil(N/W)` lần load nguyên vector không padding | Đọc/ghi vượt biên | Chỉ load full block hợp lệ |
| Khi \(N<W\) bỏ qua cả mảng | Kết quả rỗng/0 sai | Scalar path hoặc mask đúng |
| Khi \(N=0\) vẫn load `a[0]` | Crash/undefined behavior | Kiểm tra empty |
| Khi \(N%W=0\) vẫn xử lý tail không điều kiện | Dư lượt hoặc truy cập sai | Kiểm tra `r>0` nếu cần |
| Dùng mask blend sau unmasked load vượt mảng | Có thể OOB ngay tại load | Masked load thực sự hoặc padding |
| Padding bằng 0 cho phép max trên số âm | Kết quả sai | Giá trị trung tính theo phép toán |
| Chia mean cho padded length | Trung bình lệch | Dùng logical N |
| Dùng `i+W<=N` với integer gần tràn | Có thể wraparound | `vectorEnd=N-N%W` |
| Tính vectorEnd theo input dài nhưng output ngắn | Store vượt output | Validate mọi buffer |
| Nhầm 256 bit là luôn 8 lane | Sai với float64/byte | Tính W theo kiểu |
| Dùng aligned load với pointer không aligned | Lỗi memory access | Loadu hoặc bảo đảm alignment |
| Hiểu masked arithmetic là masked memory access | OOB vẫn xảy ra | Xem đúng semantics ISA |
| Tạo buffer padded mà không khởi tạo | Rác/NaN/UB | Zero/neutral init và logical length |
| Reorder reduction mà không kiểm tra precision | Kết quả khác bitwise | Quy định tolerance/determinism |
| Scatter nhiều lane vào cùng index | Write conflict | Quy tắc thứ tự/atomics |
| SIMD filter store đủ W thay vì K phần tử thỏa | Ghi dư và sai output | Compress/compact-store đúng |
| Chỉ test N chia hết cho W | Không phát hiện lỗi tail | Test W−1, W+1, 2W−1... |
| Chỉ test output guard | Bỏ sót OOB read | Sanitizer + test input |
| Nghĩ TypeScript grouped loop là AVX2 | Kết luận sai về phần cứng | Disassembly/profiler |
| Bật fast-math để benchmark nhanh hơn | Thay nghĩa số học | Chỉ dùng khi contract cho phép |
| Bỏ scalar fallback trên binary đa CPU | Illegal instruction | Runtime dispatch/capability check |
| Chỉ tối ưu tail dù job chủ yếu chờ I/O | Ít cải thiện end-to-end | Profile toàn pipeline |

## 26. Bài tập thực hành

### Bài 1 — tính nhóm vector và phần dư

Với \(W=8\), hãy tính \(q\), \(r\), `vectorEnd` và các chỉ số tail cho:

```text
N = 0, 1, 7, 8, 9, 16, 17, 23, 24, 25.
```

**Gợi ý:** \(q=\lfloor N/8\rfloor\), \(r=N\bmod8\), `vectorEnd=N-r`. Với `N=23`, có 2 vector đủ và 7 phần tử tail 16–22.

### Bài 2 — phát hiện lỗi thiếu tail

Đoạn mã sau:

```typescript
const vectorEnd = Math.floor(values.length / 8) * 8;

for (let i = 0; i < vectorEnd; i += 8) {
  // Giả sử có xử lý 8 lane tại đây.
}
```

**Yêu cầu:** chỉ ra phần chưa được xử lý khi `values.length=19` và viết scalar epilogue đúng.

**Gợi ý:** còn chỉ số 16, 17, 18; cần vòng `for (let i=vectorEnd; i<values.length; i++)`.

### Bài 3 — test N nhỏ hơn W

Một kernel có `W=16`, input chỉ có 3 phần tử.

**Yêu cầu:** có bao nhiêu vector đầy đủ? Masked tail có thể bật bao nhiêu lane? Nếu không hỗ trợ mask, giải pháp an toàn là gì?

**Gợi ý:** 0 vector đủ, 3 lane hợp lệ; dùng scalar 3 phần tử hoặc một masked load/store an toàn.

### Bài 4 — phân biệt register width và lane count

Một CPU có instruction vector 256 bit.

**Yêu cầu:** 256 bit chứa bao nhiêu lane của float32, float64 và uint8? Vì sao không được dùng một giá trị `W=8` cho mọi phép toán?

**Gợi ý:** lần lượt 8, 4, 32 lane theo kích thước bit, còn hỗ trợ instruction cụ thể phải kiểm tra ISA.

### Bài 5 — chứng minh không xử lý trùng

Một thuật toán vector xử lý `[0, vectorEnd)` và scalar xử lý `[vectorEnd, N)`.

**Yêu cầu:** chứng minh hai khoảng không giao nhau, hợp thành `[0,N)` và có đúng \(r\) chỉ số trong tail.

**Gợi ý:** dùng `N=qW+r` và `vectorEnd=qW`.

### Bài 6 — lỗi load rồi mới mask

Một lập trình viên đọc `_mm256_loadu_ps(a+16)` khi `N=19`, sau đó dùng mask chỉ lấy ba lane đầu.

**Yêu cầu:** phân tích vì sao thao tác có thể OOB dù kết quả bị mask, và đề xuất hai hướng sửa.

**Gợi ý:** đọc nguyên 8 float từ index 16–23 đã vượt 18; dùng scalar tail hoặc masked memory instruction có bảo đảm / vùng padding hợp lệ.

### Bài 7 — AVX-512 mask

Có \(N=34\) số float32, vector width \(W=16\).

**Yêu cầu:** tính `vectorEnd`, tail và mask các lane hợp lệ ở vector cuối (theo bit từ thấp lên).

**Gợi ý:** hai vector đủ, `vectorEnd=32`, tail 2; mask có hai bit thấp bật, giá trị hex `0x0003`.

### Bài 8 — padding và mean

Có 19 phần tử thực và 5 phần tử padding về 0 để chạy nhóm W=8.

**Yêu cầu:** nếu tổng là 190, mean đúng bằng bao nhiêu? Điều gì xảy ra nếu chia cho 24?

**Gợi ý:** mean \(=190/19=10\); chia 24 cho kết quả khoảng 7,9167 — sai logic.

### Bài 9 — sentinel và sanitizer

Một kernel C++ điền output dài `N=9` và kernel có W=8.

**Yêu cầu:** thiết kế test với guard trước/sau output, N=0,7,8,9,15,16,17. Vì sao chỉ có guard output chưa đủ?

**Gợi ý:** guard giúp phát hiện một số store vượt biên, nhưng không phát hiện đầy đủ các read OOB; cần ASan và preconditions.

### Bài 10 — tail theo từng hàng ma trận

Một ma trận row-major có 4 hàng, mỗi hàng 13 cột, vector W=8.

**Yêu cầu:** tính số vector full và tail **mỗi hàng**. Phân tích vì sao load đủ W ở 8..15 có thể sai khi xử lý hàng độc lập.

**Gợi ý:** mỗi hàng 1 vector và 5 tail. Ba lane cuối có thể nằm ở đầu hàng kế tiếp, không phải cùng row.

### Bài 11 — FMA và reproducibility

Hai kernel xử lý `position += velocity * dt`, một kernel dùng FMA còn một kernel thực hiện phép nhân rồi phép cộng riêng.

**Yêu cầu:** liệu có thể khẳng định mọi bit float32 đều giống nhau không? Khi nào cần yêu cầu bitwise reproducibility?

**Gợi ý:** không; FMA có thể chỉ round một lần, còn phép tách có thể round hai lần. Cần policy cho ứng dụng replay/kiểm toán.

### Bài 12 — filter output nhỏ hơn input

Một nhóm 8 lane có ba giá trị thỏa predicate.

**Yêu cầu:** tại sao store nguyên 8 giá trị là sai nếu output chỉ dành chỗ 3 phần tử? Hãy mô tả compact/compress-store hoặc scalar store theo lane.

**Gợi ý:** con trỏ output tăng theo **số lane hợp lệ được giữ**, không mặc định W.

### Bài 13 — unrolling tạo hai lớp phần dư

Cho \(W=8\), unroll factor \(U=4\), \(N=77\).

**Yêu cầu:** tính số vòng unrolled 32 phần tử, số vector 8 phần tử còn lại, và số scalar tail. Giải thích vì sao chỉ chạy scalar cho tất cả 13 phần tử sau unroll bỏ lỡ cơ hội dùng một vector đủ.

**Gợi ý:** 2 vòng × 32, thêm 1 vector × 8, tail 5.

### Bài 14 — ISA khác nhau

Một sản phẩm chạy trên CPU scalar, AVX2 và một CPU hỗ trợ AVX-512.

**Yêu cầu:** đề xuất interface thống nhất và runtime dispatch, lưu ý các điều kiện an toàn/tính đúng chung của mọi nhánh.

**Gợi ý:** chọn implementation theo capability, giữ fallback, test size boundaries và precision cùng contract.

### Bài 15 — batch nhỏ và tail overhead

Có 100.000 request, mỗi request chỉ cần cộng ba số float32 vào output.

**Yêu cầu:** có nhất thiết cần SIMD không? Nếu gom batch, những hợp đồng nào phải giữ nguyên?

**Gợi ý:** scalar có thể đủ tốt; gom batch phải giữ tenant, thời điểm, output order, failure boundary và latency budget.

### Bài 16 — gather có hai giới hạn

`source` có 10 phần tử; `indices` có 19 request, W=8; trong những index request có giá trị 10.

**Yêu cầu:** xử lý tail của request có đủ để tránh lỗi không? Kiểm tra nào còn cần thiết?

**Gợi ý:** không. Tail kiểm soát số request lane; `sourceIndex=10` vẫn nằm ngoài `0..9`.

### Bài 17 — thay đổi width không đổi semantics

Viết property-based test cho `addInGroups` với `width` là 1, 2, 4, 8, 16, 31; `N` được sinh quanh bội của từng width.

**Yêu cầu:** so mọi phần tử với `addScalar` và kiểm tra không mutate input.

**Gợi ý:** cùng công thức cộng từng phần tử, output length phải bằng N và mọi index phải được ghi đúng một lần.

### Bài 18 — chọn nơi tối ưu đầu tiên

Pipeline mất 100 ms: 85 ms database, 10 ms decode, 4 ms CPU transform, 1 ms serialize. Tail chiếm một phần nhỏ trong 4 ms.

**Yêu cầu:** đề xuất thứ tự điều tra và giải thích vì sao intrinsics có thể không giúp mục tiêu p95 nhiều.

**Gợi ý:** ưu tiên tracing/query/batch fetch và decode trước; tối ưu CPU phải dựa trên tỷ lệ thời gian thật.

## 27. Checklist triển khai một SIMD tail đúng

- [ ] Đã biết **số phần tử logic \(N\)** và số lane thực `W` theo kiểu dữ liệu/ISA.
- [ ] Đã kiểm tra \(N\ge0\), \(W>0\) và **độ dài mọi input/output**.
- [ ] Đã tính `vectorEnd=N-(N%W)` mà không overflow.
- [ ] Full vector loop chỉ load/store khi **toàn bộ W lane hợp lệ**.
- [ ] Tail xử lý **mọi chỉ số trong `[vectorEnd,N)` đúng một lần**.
- [ ] Đã test `N=0`, `N<W`, `N=W`, `N=W+1` và nhiều bội W ± 1.
- [ ] Nếu dùng mask, đó là **masked memory access an toàn**, không chỉ mask giá trị sau unmasked load.
- [ ] Nếu dùng padding, buffer vật lý thực sự được cấp phát và khởi tạo đúng giá trị trung tính.
- [ ] Output không bao giờ công bố các lane padding như record nghiệp vụ.
- [ ] Có kiểm tra alignment nếu dùng aligned intrinsics.
- [ ] Alias/overlap giữa các buffer được quy định, không để vector hóa phá dependency.
- [ ] Reduction có quy định **precision, thứ tự, NaN, overflow và logical count**.
- [ ] Các phép có side effect hoặc first-match giữ thứ tự nghiệp vụ.
- [ ] Row/column stride và tail theo từng hàng được xử lý đúng nếu cần.
- [ ] SIMD filter/gather/scatter phân biệt **mask, chỉ số nguồn và số phần tử output**.
- [ ] Có scalar fallback và kiểm tra CPU/OS capability với mã native đa cấu hình.
- [ ] Có test reference scalar, sanitizer/guard cho native code và kiểm tra output đầy đủ.
- [ ] Benchmark tính cả setup, allocation, GC, padding, tail và end-to-end latency.
- [ ] Kết quả tối ưu đo được **xứng với độ phức tạp và rủi ro bảo trì**.

## 28. Ghi nhớ

- **Phần dư là \(r=N\bmod W\)**; \(q=\lfloor N/W\rfloor\) nhóm đủ xử lý \(qW\) phần tử, còn đoạn cuối `[qW,N)` cần được xử lý riêng nếu \(r>0\).
- **Vector loop + scalar tail** là baseline thường **đơn giản, dễ kiểm chứng và an toàn**, miễn mọi buffer đủ dài và chỉ số được tính đúng.
- **Masked/predicated tail** có thể xử lý lane còn lại bằng vector, nhưng phải bảo đảm **load/store chỉ truy cập lane hợp lệ**.
- **Padding** cần vùng nhớ được sở hữu/khởi tạo đúng, giá trị trung tính phù hợp và output không lộ phần tử giả.
- **Alignment head, unrolling và tail** là các vấn đề khác nhau nhưng có thể cùng xuất hiện trong một kernel.
- **Reduction** cần gộp phần dư và cân nhắc **thứ tự phép toán/sai số**, không chỉ kiểm tra đủ số phần tử.
- **Ma trận, SoA, filter và gather/scatter** có ranh giới logic riêng: tail đúng về byte chưa đủ nếu làm sai row, ID mapping hay output length.
- **TypeScript grouped loop không chứng minh CPU SIMD**; cần compiler reports, disassembly hoặc profiler để xác nhận đường máy thực thi.
- **SIMD không tự bảo đảm nhanh hơn**, nhất là với input nhỏ, memory-bound job hoặc pipeline chủ yếu chờ I/O.
- **Tính đúng và an toàn bộ nhớ là điều kiện đầu tiên**: benchmark một kernel bỏ tail hay đọc vượt mảng không có giá trị.

Khi thiết kế một vòng lặp SIMD cho Data-Oriented Programming, hãy bắt đầu từ **hợp đồng phần tử logic**, sau đó chia chính xác đoạn đầy đủ và đoạn dư. Việc tách phần main vector và scalar/masked tail giúp code dễ chứng minh **không bỏ sót, không xử lý trùng và không vượt phạm vi**. Khi cần tối ưu hơn, hãy thử masked operations, padding, unrolling hay vector-length-agnostic execution trên nền tảng phù hợp, nhưng luôn giữ **đường scalar tham chiếu và phép đo thực tế** để bảo đảm cải thiện hiệu năng không đánh đổi tính đúng.
