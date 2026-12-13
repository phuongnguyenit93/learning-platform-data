# Tranh chấp dữ liệu và điều kiện để nhiều tác vụ không cần khóa

> **Chương:** Xử lý đồng thời  
> **Module:** DATA_ORIENTED_PROGRAMMING  
> **Trọng tâm:** Phân biệt tranh chấp dữ liệu với tranh chấp logic và *false sharing*; thiết kế dữ liệu, quyền sở hữu vùng ghi và điểm công bố để nhiều tác vụ xử lý song song mà không cần khóa trong **pha tính toán**, đồng thời hiểu giới hạn của atomic, barrier, message passing và thuật toán lock-free.

Một hệ thống xử lý hàng triệu bản ghi thường muốn chia công việc cho nhiều lõi CPU. Cách dễ nghĩ là cho bốn worker cùng truy cập một mảng lớn và xử lý mỗi worker một phần. Nhưng nếu hai worker vô tình cập nhật cùng một vị trí, nếu một worker đọc dữ liệu trong lúc worker khác đang sửa, hoặc nếu một bản ghi được chuyển sang chunk khác khi system đang duyệt, kết quả có thể sai và khó tái hiện.

Một phản ứng quen thuộc là đặt **khóa (lock/mutex)** quanh vùng dữ liệu chung. Khóa có thể đúng và cần thiết, nhưng cũng có chi phí tranh chấp, chờ đợi, nguy cơ deadlock và làm giảm lợi ích song song nếu vùng bảo vệ quá rộng.

Một hướng tư duy mạnh hơn của **Data-Oriented Programming (DOP)** là thiết kế dữ liệu và cách phân việc sao cho **các worker không cần tranh quyền ghi ngay từ đầu**:

- Mỗi worker chỉ ghi một vùng dữ liệu **được sở hữu độc quyền**.
- Nhiều worker được phép đọc **cùng một snapshot ổn định**.
- Kết quả riêng được ghép ở một **điểm đồng bộ rõ ràng**.
- Những thao tác thật sự chia sẻ trạng thái được chuyển sang giai đoạn phối hợp, message passing hoặc dùng primitive đồng bộ phù hợp.
- Entity ID, vị trí lưu trữ và thời điểm công bố được tách bạch để hệ thống không “đúng ở từng vòng lặp nhưng sai ở toàn quy trình”.

**Không cần lock trong một pha** không có nghĩa **không cần đồng bộ ở đâu cả**. Và **lock-free** theo nghĩa thuật toán đồng thời là một cam kết kỹ thuật chặt chẽ hơn rất nhiều so với “code không viết `mutex`”. Bài học sẽ làm rõ cả hai.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **race condition**, **data race**, **false sharing** và **contention** với những ví dụ cụ thể.
2. Xác định tập địa chỉ **đọc** và **ghi** của từng tác vụ, từ đó chứng minh khi nào các tác vụ có thể chạy cùng lúc.
3. Thiết kế **phân vùng dữ liệu không chồng lấp**, dữ liệu đầu vào ổn định và kết quả theo worker để tránh khóa trong pha xử lý.
4. Giải thích vì sao **atomic một phép ghi** không tự làm nhiều phép ghi trở thành transaction.
5. Phân biệt **happens-before**, barrier, publication và visibility với thứ tự chương trình quan sát được.
6. Viết ví dụ TypeScript và Node.js `worker_threads` sử dụng `SharedArrayBuffer` cho các dải output độc quyền.
7. Áp dụng `Atomics` đúng chỗ và nhận ra giới hạn của atomic trên từng kiểu dữ liệu.
8. Xử lý **reduction** bằng partial results theo worker, cân nhắc độ chính xác số học và tính lặp lại.
9. Liên hệ thiết kế phân vùng với **SoA, ECS chunks, structural barrier, batching, cache locality và SIMD**.
10. Kiểm thử và đo lường để chứng minh thiết kế vừa **race-free theo hợp đồng**, vừa có lợi trên workload thực.

## 2. Khái niệm nền: đồng thời, song song và chia sẻ

**Đồng thời (concurrency)** là khả năng quản lý nhiều tác vụ có thời gian thực thi chồng lấp về mặt logic. Các tác vụ có thể xen kẽ trên một lõi hoặc chạy trên nhiều lõi.

**Song song (parallelism)** là thực sự thực hiện nhiều phần công việc cùng lúc, chẳng hạn trên các lõi CPU khác nhau.

**Shared memory** là vùng dữ liệu mà nhiều tác vụ/worker có thể truy cập. Nếu tất cả chỉ đọc một snapshot đã hoàn tất, vùng chung đó thường không cần khóa trong pha đọc. Nếu có tác vụ ghi, phải xác định ai đọc/ghi lúc nào và bằng cơ chế gì.

**Synchronization** là những cơ chế tạo trật tự và phối hợp giữa các tác vụ: mutex, semaphore, atomic, barrier, message, queue hoặc join.

| Thuật ngữ | Câu hỏi cần đặt | Ví dụ |
| --- | --- | --- |
| Concurrency | Tác vụ có thể xen kẽ nhau không? | Hai request cùng truy cập tài khoản |
| Parallelism | Có thực thi đồng thời trên nhiều lõi không? | Bốn worker xử lý bốn chunk |
| Ownership | Ai được phép ghi vùng dữ liệu này? | Worker 2 sở hữu hàng 20.000–29.999 |
| Data race | Có truy cập xung đột thiếu đồng bộ theo mô hình bộ nhớ không? | Hai thread C++ cùng ghi `counter` thường |
| Logical race | Kết quả có phụ thuộc thứ tự sự kiện không? | Hai lệnh kiểm tra–trừ số dư |
| False sharing | Hai vùng ghi riêng có cùng cache line không? | Hai worker sửa hai counter kề nhau |
| Publication | Khi nào kết quả được xem là đã hoàn tất? | Parent chỉ đọc sau khi join tất cả worker |

### 2.1. Đừng đánh đồng “không dùng lock” với “không có trạng thái chia sẻ”

Một tác vụ có thể dùng một vùng `SharedArrayBuffer` và vẫn không cần mutex nếu chỉ ghi vào **dải không chồng lấp**. Ngược lại, một ứng dụng chỉ dùng message passing có thể vẫn tạo **race logic** nếu hai request cập nhật cùng tài nguyên ngoài theo thứ tự không kiểm soát.

### 2.2. Không có tính đúng đắn chỉ từ sơ đồ luồng

Sơ đồ chia dữ liệu thành bốn phần chỉ là một đề xuất. Muốn kết luận an toàn, phải xác định **tập địa chỉ thật sự được đọc/ghi**, bao gồm buffer phụ, bảng ánh xạ, bộ đếm, cache, allocator, logging và thao tác ẩn trong các hàm được gọi.

## 3. Race condition và data race khác nhau như thế nào?

**Race condition** là một tình huống mà kết quả phụ thuộc vào thứ tự hoặc thời điểm tương đối của các tác vụ, và sự phụ thuộc đó gây kết quả trái hợp đồng.

**Data race** có định nghĩa kỹ thuật theo mô hình ngôn ngữ. Trong C++ chẳng hạn, hai lần truy cập vào cùng một vị trí bộ nhớ, ít nhất một bên ghi, xảy ra đồng thời mà không có quan hệ đồng bộ phù hợp và không phải những thao tác atomic thích hợp sẽ tạo data race; hành vi của chương trình có thể là **undefined behavior**.

Không phải mọi race condition đều là data race.

### 3.1. Ví dụ lỗi logic dù từng phép truy cập là atomic

Giả sử số vé còn lại là 1. Hai tác vụ đều:

```text
A: đọc số vé = 1
B: đọc số vé = 1
A: thấy >0 nên xác nhận đơn
B: thấy >0 nên xác nhận đơn
A: ghi số vé = 0
B: ghi số vé = 0
```

Nếu mọi lần đọc/ghi số vé đều dùng atomic riêng lẻ, ta có thể tránh data race ở biến `tickets`, nhưng **hai đơn đều được xác nhận từ một vé**. Hợp đồng “không bán quá số vé” vẫn bị vi phạm.

Đây là lỗi **check-then-act**: đọc điều kiện và thực hiện hành động phải là một đơn vị phối hợp logic. Có thể giải quyết bằng transaction trong database, CAS loop với semantics phù hợp hoặc một chủ sở hữu xử lý các lệnh theo thứ tự.

### 3.2. Ví dụ data race điển hình trong C++

```cpp
#include <thread>

int counter = 0;

void increment() {
    for (int i = 0; i < 100000; ++i) {
        ++counter; // Không có đồng bộ.
    }
}

int main() {
    std::thread a(increment);
    std::thread b(increment);
    a.join();
    b.join();
}
```

Hai thread cùng sửa biến `counter` không atomic, tạo **data race theo C++**. Không được coi kết quả chỉ đơn giản là “đôi khi ít hơn 200.000”; vì đây là undefined behavior, compiler có thể tạo hành vi khó đoán. `join` ở cuối chỉ chờ thread hoàn tất, **không sửa chữa các truy cập tranh chấp đã xảy ra**.

Một cách đúng cho **bộ đếm đơn lẻ**:

```cpp
#include <atomic>
#include <thread>

std::atomic<int> counter{0};

void increment() {
    for (int i = 0; i < 100000; ++i) {
        counter.fetch_add(1, std::memory_order_relaxed);
    }
}

int main() {
    std::thread a(increment);
    std::thread b(increment);
    a.join();
    b.join();
    const int result = counter.load(std::memory_order_relaxed);
    // result == 200000 nếu không có lỗi logic khác.
}
```

`memory_order_relaxed` phù hợp ở đây khi chỉ cần **tính nguyên tử của bộ đếm**, không dùng nó để công bố các dữ liệu khác. Nếu bộ đếm đóng vai trò tín hiệu “dữ liệu đã sẵn sàng”, cần xem lại **release/acquire hoặc cơ chế đồng bộ tương đương**.

## 4. Mô hình suy luận bằng tập đọc và tập ghi

Với hai tác vụ `A` và `B`, đặt:

- \(R_A\): tập vị trí mà A đọc.
- \(W_A\): tập vị trí mà A ghi.
- \(R_B\): tập vị trí mà B đọc.
- \(W_B\): tập vị trí mà B ghi.

Để hai tác vụ chạy đồng thời **không có truy cập ghi/đọc xung đột trên dữ liệu đang xét**, có thể yêu cầu:

\[
W_A\cap W_B=\varnothing,
\]

\[
W_A\cap R_B=\varnothing,
\]

\[
W_B\cap R_A=\varnothing.
\]

Hai tác vụ **được phép cùng đọc**:

\[
R_A\cap R_B
\]

có thể khác rỗng, miễn dữ liệu chung không bị ghi trong pha đọc.

Đây là một điều kiện đủ trực quan cho **độc lập theo địa chỉ**. Nó không đủ để kết luận toàn bộ chương trình đúng nếu có I/O, đồng hồ, allocator, ngoại lệ, thứ tự sự kiện hoặc tài nguyên ngoài.

### 4.1. Một ví dụ hình học trên mảng

```text
Input A: [0 ................................ N-1]
             cả hai worker chỉ đọc

Output B:
  Worker 0 ghi [0 ........ M-1]
  Worker 1 ghi [M ........ N-1]
              ranh giới không chồng lấp
```

Với input A **không bị sửa** và output B ban đầu **không chứa kết quả được consumer đọc**, hai worker có thể tính độc lập. Parent chờ cả hai hoàn tất rồi mới công bố B.

### 4.2. Bảng xung đột truy cập

| Tác vụ A | Tác vụ B | Có thể an toàn không cần mutex? | Điều kiện |
| --- | --- | --- | --- |
| Đọc X | Đọc X | Có | X là snapshot ổn định |
| Ghi X | Đọc Y | Có | X và Y không alias |
| Ghi dải X[0..99] | Ghi dải X[100..199] | Có thể | Không có truy cập chéo, quyền sở hữu rõ |
| Ghi X[i] | Ghi X[i] | Không tự an toàn | Cần phối hợp hoặc đổi thiết kế |
| Đọc X[i] | Ghi X[i] | Không tự an toàn | Cần thứ tự/snapshot/atomic thích hợp |
| Ghi hai vùng cùng cache line | Ghi hai ô khác nhau | Có thể đúng nhưng chậm | Xem false sharing |
| Hai lệnh DB trên hai hàng | Hai lệnh DB trên một chỉ mục chung | Cần xét | Constraint/transaction có thể gây tương tác |

### 4.3. Bộ nhớ ẩn làm hỏng chứng minh

Nếu worker A/B mỗi bên được giao một dải output khác nhau, nhưng cả hai cùng cập nhật:

```text
globalProcessedCount++
globalErrors.push(...)
sharedScratchBuffer[0] = ...
```

thì phân vùng output **không còn đủ**. Có thể thay những dữ liệu chung bằng:

- Bộ đếm cục bộ của từng worker, cộng lại sau join.
- Danh sách lỗi cục bộ, merge theo thứ tự xác định.
- Scratch buffer riêng theo worker.
- Atomic counter nếu thật sự cần công bố tiến độ trong lúc chạy.

## 5. Năm điều kiện để một pha xử lý không cần khóa

Một thiết kế phân vùng không cần mutex trong **pha compute** thường đòi đồng thời:

1. **Quyền ghi độc quyền:** mỗi vị trí mutable được đúng một worker ghi trong pha ấy, hoặc thao tác chia sẻ được đồng bộ riêng.
2. **Input ổn định:** worker không đọc dữ liệu đang bị worker khác sửa trái hợp đồng.
3. **Không alias ngoài dự kiến:** các view, slice hoặc component không trỏ chồng lên những vùng tưởng là độc lập.
4. **Không có side effect phụ thuộc thứ tự:** hoặc chúng được hoãn/gom vào một pha xử lý riêng.
5. **Có điểm hoàn tất và công bố:** không consumer nào đọc output như kết quả hoàn chỉnh trước khi mọi worker liên quan kết thúc.

Những điều kiện này cho phép **tránh nhu cầu mutex trong mỗi vòng lặp**. Nhưng cách chờ worker, trao dữ liệu, chuyển quyền sở hữu và công bố kết quả vẫn là các cơ chế phối hợp.

### 5.1. Một công thức dễ nhớ

**Đọc chung dữ liệu bất biến + ghi riêng theo vùng + ghép sau đồng bộ** là một mẫu thiết kế mạnh:

```mermaid
flowchart TD
    A["Snapshot input đã validate"] --> B["Phân vùng công việc"]
    B --> C["Worker 0: vùng output 0"]
    B --> D["Worker 1: vùng output 1"]
    B --> E["Worker 2: vùng output 2"]
    C --> F["Join/barrier"]
    D --> F
    E --> F
    F --> G["Kiểm tra postcondition"]
    G --> H["Publish snapshot"]
```

Không được biến sơ đồ thành lời hứa “lock-free” theo nghĩa thuật toán: worker có thể chờ join và runtime có thể dùng mutex trong scheduler/allocator.

## 6. Phân dải không chồng lấp

Với \(N\) phần tử và \(P\) worker, một công thức đơn giản để chia các dải gần bằng nhau:

\[
start_w=\left\lfloor \frac{wN}{P}\right\rfloor
\]

\[
end_w=\left\lfloor \frac{(w+1)N}{P}\right\rfloor,\quad 0\le w<P.
\]

Mỗi worker sở hữu nửa khoảng `[start,end)`. Các nửa khoảng:

- Không chồng lấp.
- Phủ toàn bộ `[0,N)`.
- Có thể rỗng nếu `P>N`.
- Có độ dài chênh nhau tối đa 1.

Ví dụ \(N=10\), \(P=3\):

| Worker | `start` | `end` | Số phần tử |
| --- | ---: | ---: | ---: |
| 0 | 0 | 3 | 3 |
| 1 | 3 | 6 | 3 |
| 2 | 6 | 10 | 4 |

### 6.1. Hàm TypeScript chia phạm vi

```typescript
type Range = Readonly<{
  start: number;
  end: number;
}>;

function partitionRanges(
  length: number,
  workerCount: number
): readonly Range[] {
  if (
    !Number.isSafeInteger(length) ||
    length < 0 ||
    !Number.isSafeInteger(workerCount) ||
    workerCount < 1
  ) {
    throw new RangeError("length/workerCount không hợp lệ");
  }

  const ranges: Range[] = [];

  // Tránh nhân length * workerCount trong công thức.
  for (let w = 0; w < workerCount; w++) {
    ranges.push({
      start: Math.floor(w * (length / workerCount)),
      end: Math.floor((w + 1) * (length / workerCount)),
    });
  }

  return ranges;
}
```

**Ghi chú về độ chính xác:** công thức TypeScript trên dùng phép chia và nhân số thực để tránh phép nhân hai số nguyên lớn theo cách ngây thơ, nhưng không phải thuật toán chia chính xác tuyệt đối cho mọi cặp số nguyên an toàn rất lớn. Với những mảng thực tế bị giới hạn kích thước cấp phát, ta vẫn nên xác minh các dải **phủ đủ, không chồng lấp**. Nếu cần kiểm toán mọi giá trị đến giới hạn `Number.MAX_SAFE_INTEGER`, dùng phép chia nguyên dựa trên thương và số dư, không dựa vào làm tròn dấu phẩy động.

Một phiên bản chia chính xác theo thương–số dư:

```typescript
function partitionExactly(
  length: number,
  workerCount: number
): readonly Range[] {
  if (
    !Number.isSafeInteger(length) ||
    length < 0 ||
    !Number.isSafeInteger(workerCount) ||
    workerCount < 1
  ) {
    throw new RangeError("Tham số không hợp lệ");
  }

  const base = Math.floor(length / workerCount);
  const extra = length % workerCount;
  const ranges: Range[] = [];

  let cursor = 0;

  for (let w = 0; w < workerCount; w++) {
    const size = base + (w < extra ? 1 : 0);
    const start = cursor;
    cursor += size;
    ranges.push({ start, end: cursor });
  }

  if (cursor !== length) {
    throw new Error("Phân dải không phủ đúng");
  }
  return ranges;
}
```

Hàm sau cho mỗi worker một phần chênh nhau tối đa 1; thứ tự độ dài các dải có thể khác công thức floor đầu tiên, nhưng hai cách đều hợp lệ khi mục tiêu chỉ là phân vùng.

### 6.2. Kiểm thử phân dải

```typescript
import { strict as assert } from "node:assert";

const ranges = partitionExactly(10, 3);

assert.deepEqual(ranges, [
  { start: 0, end: 4 },
  { start: 4, end: 7 },
  { start: 7, end: 10 },
]);

const visited = new Uint8Array(10);
for (const { start, end } of ranges) {
  for (let i = start; i < end; i++) {
    assert.equal(visited[i], 0); // Không trùng.
    visited[i] = 1;
  }
}
assert.ok(visited.every(x => x === 1));
assert.deepEqual(partitionExactly(0, 4), [
  { start: 0, end: 0 },
  { start: 0, end: 0 },
  { start: 0, end: 0 },
  { start: 0, end: 0 },
]);
```

## 7. Vòng lặp xử lý dải: hàm thuần ở biên, mutation cục bộ bên trong

Giả sử mỗi phần tử đầu vào là số thực `float64`; công việc:

\[
out[i] = input[i]\times scale + bias.
\]

Mỗi `out[i]` chỉ phụ thuộc `input[i]` và hai tham số ổn định. Dễ chứng minh các chỉ số khác nhau **không có phụ thuộc dữ liệu giữa các kết quả**.

```typescript
function transformRange(
  input: Float64Array,
  output: Float64Array,
  start: number,
  end: number,
  scale: number,
  bias: number
): void {
  if (
    !Number.isSafeInteger(start) ||
    !Number.isSafeInteger(end) ||
    start < 0 ||
    start > end ||
    end > input.length ||
    output.length !== input.length ||
    !Number.isFinite(scale) ||
    !Number.isFinite(bias)
  ) {
    throw new RangeError("Range hoặc tham số không hợp lệ");
  }

  for (let i = start; i < end; i++) {
    output[i] = input[i] * scale + bias;
  }
}

function transformSequential(
  input: Float64Array,
  scale: number,
  bias: number
): Float64Array {
  const output = new Float64Array(input.length);
  transformRange(
    input, output, 0, input.length, scale, bias
  );
  return output;
}
```

**Hợp đồng áp dụng song song:** các worker dùng cùng `input` không bị sửa; mỗi worker nhận output disjoint; `output` không alias với input theo cách làm dữ liệu nguồn thay đổi trước khi worker khác đọc; không ai đọc output như kết quả hoàn chỉnh trước join.

### 7.1. Tại sao một `Readonly` không đủ?

`Readonly<...>` ở TypeScript không chặn mutation runtime của các phần tử `Float64Array`. Nếu một worker giữ reference tới typed array input và vẫn có quyền ghi, hợp đồng “read-only” chỉ là lời hứa, không phải cơ chế kỹ thuật.

Có thể:

- Sao chép input rồi không cấp reference writable cho bên khác.
- Chuyển ownership bằng transferable `ArrayBuffer`.
- Dùng một SharedArrayBuffer có quy tắc pha: **không worker nào được ghi input trong pha compute**.
- Dùng hệ thống kiểu sở hữu/borrow của ngôn ngữ có thể kiểm tra tĩnh và primitive đồng bộ thích hợp.

### 7.2. Không thay input bằng output tại chỗ khi còn alias

Nếu một worker xử lý input/output cùng buffer và một worker khác đọc cùng buffer ở một dải **khác hẳn**, về địa chỉ vẫn có thể không xung đột nếu không bao giờ có halo/cross-range read. Nhưng điều này khó chứng minh hơn khi thuật toán dùng lân cận hoặc nhiều pass. Giữ input/output riêng là lựa chọn an toàn, dễ kiểm tra ban đầu.

## 8. Từ một vòng lặp sang nhiều worker không tự làm chương trình nhanh

Tổng thời gian có thể gồm:

\[
T_{\mathrm{total}}
=
T_{\mathrm{startup}}
+
T_{\mathrm{partition}}
+
T_{\mathrm{compute}}
+
T_{\mathrm{join}}
+
T_{\mathrm{publish}}.
\]

Nếu kernel chỉ mất 0,1 ms mà tạo bốn worker mới tốn nhiều hơn, chạy song song có thể chậm đi. Với kernel đọc/ghi mảng khổng lồ nhưng ít phép tính, tất cả worker có thể **cạnh tranh cùng băng thông DRAM**, khiến tốc độ không tăng tuyến tính với số lõi.

### 8.1. Speedup không chỉ do số worker

\[
Speedup(P)=\frac{T(1)}{T(P)}
\]

Tốc độ có thể bị giới hạn bởi:

- Phần công việc bắt buộc tuần tự.
- Chi phí tạo/đánh thức worker, scheduling và join.
- Memory bandwidth, cache/TLB, NUMA và địa chỉ dữ liệu.
- Phân bố tải không đều.
- False sharing và giao tiếp qua cache coherence.
- Tác vụ I/O bị giới hạn ở service/database ngoài.
- GC/allocator và contention bên trong runtime.

Giảm lock contention là có giá trị, nhưng **nếu bottleneck chuyển sang băng thông thì thêm worker cũng không giúp**.

## 9. Thực hành Node.js: SharedArrayBuffer với dải ghi độc quyền

Đây là một chương trình JavaScript **ES module** chạy được trong Node.js, minh họa một pha song song thật. Ta dùng file duy nhất `disjoint-workers.mjs`:

- Parent cấp phát `SharedArrayBuffer` cho input và output.
- Worker đọc input và chỉ ghi nửa khoảng output được giao.
- Parent chờ **sự kiện hoàn tất của tất cả worker** trước khi đọc kết quả.
- **Không dùng `Atomics` để ghi từng `float64`**, vì không có hai worker ghi cùng phần tử và output không được công bố giữa chừng.

```javascript
// disjoint-workers.mjs
import { Worker, isMainThread, workerData } from "node:worker_threads";
import assert from "node:assert/strict";

const N = 10_001;
const SCALE = 2.5;
const BIAS = 7;

function runWorker() {
  const {
    inputBuffer,
    outputBuffer,
    start,
    end,
    scale,
    bias,
  } = workerData;

  const input = new Float64Array(inputBuffer);
  const output = new Float64Array(outputBuffer);

  if (
    !Number.isInteger(start) ||
    !Number.isInteger(end) ||
    start < 0 ||
    end < start ||
    end > input.length ||
    output.length !== input.length
  ) {
    throw new Error("Dải worker không hợp lệ");
  }

  for (let i = start; i < end; i++) {
    output[i] = input[i] * scale + bias;
  }
}

function startRangeWorker(data) {
  return new Promise((resolve, reject) => {
    const worker = new Worker(
      new URL(import.meta.url),
      { workerData: data }
    );

    worker.once("error", reject);
    worker.once("exit", (code) => {
      if (code === 0) resolve();
      else reject(new Error("Worker exit code: " + code));
    });
  });
}

async function runParent() {
  const inputBuffer = new SharedArrayBuffer(
    Float64Array.BYTES_PER_ELEMENT * N
  );
  const outputBuffer = new SharedArrayBuffer(
    Float64Array.BYTES_PER_ELEMENT * N
  );

  const input = new Float64Array(inputBuffer);
  const output = new Float64Array(outputBuffer);

  for (let i = 0; i < N; i++) {
    input[i] = i / 4;
  }

  const middle = Math.floor(N / 2);

  // Hai dải [0,middle) và [middle,N) không chồng.
  // Chờ tất cả worker kết thúc, kể cả khi một worker thất bại.
  const outcomes = await Promise.allSettled([
    startRangeWorker({
      inputBuffer,
      outputBuffer,
      start: 0,
      end: middle,
      scale: SCALE,
      bias: BIAS,
    }),
    startRangeWorker({
      inputBuffer,
      outputBuffer,
      start: middle,
      end: N,
      scale: SCALE,
      bias: BIAS,
    }),
  ]);

  const failure = outcomes.find(
    (item) => item.status === "rejected"
  );
  if (failure !== undefined && failure.status === "rejected") {
    throw failure.reason;
  }

  // Chỉ sau khi cả hai worker thoát thành công:
  for (let i = 0; i < N; i++) {
    assert.equal(
      output[i],
      input[i] * SCALE + BIAS
    );
  }

  console.log("PASS:", N, "phần tử");
}

if (isMainThread) {
  await runParent();
} else {
  runWorker();
}
```

Chạy bằng:

```text
node disjoint-workers.mjs
```

Đây là minh họa Node.js, không phải cách tự động chạy nhiều CPU trong trình duyệt. **Trình duyệt và Worker API** có cách tạo worker và điều kiện dùng `SharedArrayBuffer` khác, chẳng hạn yêu cầu môi trường bảo mật/cô lập phù hợp.

### 9.1. Tại sao không cần mutex cho output?

Mỗi chỉ số output thuộc chính xác một worker trong pha này. Hai worker không ghi cùng vị trí, không đọc output của nhau và không làm thay đổi input. Parent chờ `Promise.allSettled` nhận kết quả thoát của **cả hai worker**, kiểm tra có worker thất bại hay không, rồi mới đọc output để kiểm chứng. Nếu có lỗi, không công bố buffer dở dang.

Tuy nhiên, vẫn có **đồng bộ hoàn tất** qua sự kiện worker exit/join. Nếu parent đọc `output` trước khi cả hai worker kết thúc, nó có thể thấy dữ liệu chưa tính xong.

### 9.2. Có lock ẩn ở runtime hay không?

Node.js và hệ điều hành có thể dùng những cơ chế đồng bộ bên trong worker runtime, scheduler và allocator. Cụm từ **“không cần mutex trong kernel dữ liệu”** chính xác hơn tuyên bố **“toàn chương trình lock-free”**.

### 9.3. Nếu hai dải vô tình chồng?

Nếu worker 0 ghi `[0, 7000)` và worker 1 ghi `[5000, N)`, cả hai ghi các phần tử `[5000,7000)`. Dù trong ví dụ cả hai dùng cùng công thức và có thể tình cờ ghi cùng số, **hợp đồng ownership bị phá**. Với công thức khác hoặc tích lũy, kết quả có thể không xác định theo thứ tự chạy; phải sửa cách phân vùng chứ không nên dựa vào sự trùng hợp đầu ra.

## 10. SharedArrayBuffer không biến mọi phép cập nhật thành atomic

Một `SharedArrayBuffer` cho phép các worker dùng chung vùng nhớ. Nó **không tự bảo đảm** rằng biểu thức:

```javascript
counter[0] = counter[0] + 1;
```

là một thao tác cập nhật nguyên tử. Đây là thao tác **đọc → tính → ghi**, có thể bị xen kẽ. Nhiều worker cùng tăng một ô có thể làm mất increment.

Với typed array nguyên thích hợp, JavaScript cung cấp **`Atomics`**.

```javascript
const buffer = new SharedArrayBuffer(4);
const counter = new Int32Array(buffer);

// Giả sử nhiều worker có reference tới buffer này:
Atomics.add(counter, 0, 1);

// Đọc giá trị một cách atomic:
const current = Atomics.load(counter, 0);
```

**Giới hạn:** các phép `Atomics.add`/`load` không áp dụng trực tiếp cho `Float32Array` hoặc `Float64Array`. Các integer typed arrays được hỗ trợ tùy thao tác theo đặc tả, chẳng hạn `Int32Array` và `BigInt64Array`. Ví dụ dùng `Int32Array` có miền giá trị 32-bit có dấu; bộ đếm có thể **quay vòng khi vượt miền**, nên cần giới hạn hoặc chọn kiểu/chiến lược phù hợp.

### 10.1. Atomic làm được gì?

Một atomic read-modify-write trên **một vị trí** giúp tránh lost update của vị trí đó theo semantics tương ứng. Nó cũng tham gia vào các quy tắc đồng bộ/ordering của môi trường.

Atomic **không tự làm nguyên tử** một chuỗi thao tác như:

```text
đọc số dư
kiểm tra đủ tiền
ghi số dư mới
ghi giao dịch
phát thông báo
```

Đây là nhiều bước có bất biến xuyên suốt, cần thiết kế transaction, CAS loop có đúng semantics, một chủ sở hữu hoặc cơ chế khác.

## 11. Không nhầm data race với false sharing

Hai worker có thể ghi **hai biến độc lập**, không có data race, nhưng cache coherence vẫn phải quản lý cùng một **cache line**.

Giả sử một dòng cache 64 byte trên máy đang xét; hai counter 8 byte nằm gần nhau:

```text
Cache line:
+-----------------------------------------------------+
| counterA | counterB | dữ liệu khác ...              |
+-----------------------------------------------------+

Worker A chỉ ghi counterA
Worker B chỉ ghi counterB
```

Về mặt logic, worker A/B ghi vùng khác nhau. Nhưng vì cùng một cache line, các lõi có thể phải trao quyền sở hữu dòng thường xuyên, gây **false sharing** và làm giảm throughput.

### 11.1. Cách xử lý hợp lý

- Phân chia work theo **dải/chunk đủ lớn**.
- Đặt counter thường xuyên ghi của mỗi worker ở những vùng phù hợp, cân nhắc padding/alignment khi đã đo thấy false sharing.
- Giữ partial counters trong bộ nhớ riêng của worker, chỉ merge cuối pha.
- Tránh nhiều worker cùng ghi metadata ở cùng một cache line.
- Đo profiler/coherence events khi có công cụ thích hợp.

**Không phải mọi phần tử kề nhau đều gây false sharing nghiêm trọng.** Nếu mỗi worker ghi một dải lớn một lần, ranh giới chỉ có vài line chung và chi phí thường nhỏ. False sharing đáng quan tâm hơn với các ô/counter bị cập nhật lặp đi lặp lại trên cùng line.

### 11.2. Data race phải sửa để đúng; false sharing là tối ưu

Một chương trình có data race theo C++ là vấn đề correctness. Một chương trình không có data race nhưng có false sharing có thể cho kết quả đúng mà chậm.

Không nên “sửa” data race chỉ bằng padding: nếu hai thread vẫn ghi **cùng một biến**, cần thay ownership hoặc cơ chế đồng bộ, không chỉ di chuyển địa chỉ.

## 12. Dùng partial results thay shared counter nóng

Một cách tránh tranh chấp bộ đếm toàn cục:

**Cách có shared counter:**

```text
Worker 0 ── Atomics.add(counter,1) ─┐
Worker 1 ── Atomics.add(counter,1) ─┼── cùng một cache line
Worker 2 ── Atomics.add(counter,1) ─┘
```

**Cách dùng partial counter:**

```text
Worker 0 → localCount0
Worker 1 → localCount1
Worker 2 → localCount2
                   ↓
              Join / reduce
                   ↓
              totalCount
```

Trong khi compute, mỗi worker chỉ cập nhật biến riêng trong phạm vi sở hữu. Parent cộng các partial sau join.

### 12.1. Ví dụ đếm theo dải

```typescript
type CountResult = Readonly<{
  range: Range;
  positive: number;
  nonPositive: number;
}>;

function countRange(
  input: Float64Array,
  range: Range
): CountResult {
  let positive = 0;
  let nonPositive = 0;

  for (let i = range.start; i < range.end; i++) {
    if (input[i] > 0) positive++;
    else nonPositive++;
  }

  return { range, positive, nonPositive };
}

function countAll(
  input: Float64Array,
  workerCount: number
): Readonly<{ positive: number; nonPositive: number }> {
  const ranges = partitionExactly(
    input.length, workerCount
  );

  // Minh họa thuật toán chia/merge, đang chạy tuần tự.
  const partials = ranges.map(r => countRange(input, r));

  let positive = 0;
  let nonPositive = 0;

  for (const part of partials) {
    positive += part.positive;
    nonPositive += part.nonPositive;
  }

  return { positive, nonPositive };
}
```

Code này cố ý **chưa chạy worker thật**; nó cho thấy data contract và cách merge. Khi chạy song song, mỗi worker tạo `CountResult` riêng rồi gửi kết quả về parent. Bộ đếm `number` phải nằm trong giới hạn số nguyên an toàn hoặc dùng kiểu phù hợp nếu tập quá lớn.

### 12.2. Không phải lúc nào merge cũng đơn giản

Nếu kết quả là một tập ID, cần quyết định giữ thứ tự nào, xử lý trùng ra sao. Nếu kết quả là histogram, mỗi worker có thể tạo bảng cục bộ và merge, nhưng với hàng triệu bucket, bộ nhớ `workers × buckets` có thể vượt ngân sách. Khi đó cần phân vùng theo key hoặc dùng cấu trúc đồng bộ thích hợp.

## 13. Reduction số thực và tính xác định

Một tổng song song thường được tính:

\[
S=\sum_{w=0}^{P-1}S_w,
\]

trong đó \(S_w\) là tổng trên dải của worker \(w\). Nhưng số thực nhị phân không kết hợp tuyệt đối:

\[
(a+b)+c \neq a+(b+c)
\]

ở mức biểu diễn do làm tròn.

Nếu chia dải và merge theo thứ tự worker, kết quả có thể khác một vòng lặp tuần tự trên toàn bộ input. Không nhất thiết là lỗi nếu hợp đồng cho phép **sai số số học**, nhưng không được tuyên bố hai phiên bản luôn bit-for-bit giống nhau.

### 13.1. Quy tắc reproducibility

Nếu cần kết quả lặp lại ổn định trên cùng môi trường:

1. Chọn phân vùng cố định và thứ tự phần tử trong từng dải.
2. Mỗi worker tính partial theo quy tắc cố định.
3. Merge partial theo thứ tự worker cố định.
4. Cố định kiểu số và các yêu cầu về phép tính dấu phẩy động.
5. Kiểm tra compiler/runtime và khác biệt phần cứng nếu cần tái lập liên nền tảng.

Một reduction tree cố định có thể ổn định hơn merge tùy thứ tự worker hoàn tất. Nhưng nó **không tự bảo đảm bit-for-bit trên mọi kiến trúc**.

### 13.2. Ví dụ dữ liệu phụ thuộc thứ tự

```typescript
const values = [1e16, 1, -1e16];

const leftToRight = (values[0] + values[1]) + values[2];
const anotherOrder = (values[0] + values[2]) + values[1];

// Trên JavaScript Number (IEEE-754 double):
// leftToRight có thể bằng 0.
// anotherOrder có thể bằng 1.
```

Khi dùng tiền tệ, dùng số nguyên/decimal đúng đơn vị và giới hạn miền có thể cần thiết. Không được lấy `Float64Array` để cộng những khoản tiền lớn chỉ vì dễ vector hóa.

## 14. Dùng message passing để chuyển ownership

Một lựa chọn khác với shared mutable memory là **mỗi worker sở hữu dữ liệu riêng** và trao kết quả qua message:

```text
Parent:
  chia công việc → gửi Worker 0/1/2

Worker:
  nhận input riêng
  tính vào buffer của mình
  gửi kết quả hoặc transfer buffer

Parent:
  nhận tất cả message
  kiểm tra index/ID
  ghép kết quả
  công bố
```

Với Node.js `worker_threads` và một số môi trường JavaScript, `postMessage` dùng structured clone; một số `ArrayBuffer` có thể được **transfer** thay vì clone. Khi transfer thành công, `ArrayBuffer` ở bên gửi có thể bị detach, khiến quyền truy cập cũ không còn như trước.

**`SharedArrayBuffer` không được chuyển ownership theo cách detach giống `ArrayBuffer` thường**; nhiều worker có thể tiếp tục dùng chung dữ liệu và cần quy tắc đồng bộ.

### 14.1. Message passing không loại bỏ mọi race logic

Hai worker có thể gửi hai message “giảm tồn kho” cùng lúc. Nếu parent xử lý sai bất biến hoặc các callback cập nhật dữ liệu ngoài theo thứ tự không kiểm soát, hệ thống vẫn có thể bán quá số lượng.

Message passing giúp **thu hẹp vùng chia sẻ và xác định nơi phối hợp**. Nó không thay transaction hoặc quy tắc nghiệp vụ.

### 14.2. Bảo toàn ID khi trả kết quả

Khi chia các đoạn dữ liệu rồi nhận kết quả về không theo thứ tự, message nên mang:

```typescript
type PartitionResult<T> = Readonly<{
  partitionId: number;
  start: number;
  end: number;
  values: readonly T[];
}>;
```

Parent phải kiểm tra phạm vi, tổng số phần tử, không trùng partition và cùng version input trước khi ghép. Không được giả định message của worker 0 luôn đến trước worker 1.

## 15. Atomic publication và điểm hoàn tất

Nếu một worker tạo dữ liệu ở buffer `payload` rồi gắn cờ `ready`, consumer phải biết **khi nào được phép đọc payload** và **các phép ghi đã được công bố như thế nào**.

```text
Producer:
  ghi payload[0..N)
  publish ready

Consumer:
  chờ ready
  đọc payload[0..N)
```

Nếu `ready` chỉ là một biến thường không có đồng bộ, consumer có thể quan sát không đúng theo mô hình bộ nhớ của ngôn ngữ.

### 15.1. Minh họa C++ với release/acquire

```cpp
#include <atomic>

struct Slot {
    int payload = 0;
    std::atomic<bool> ready{false};
};

void produce(Slot& slot) {
    slot.payload = 42;
    slot.ready.store(true, std::memory_order_release);
}

int consume(Slot& slot) {
    while (!slot.ready.load(std::memory_order_acquire)) {
        // Demo: busy-spin. Production cần backoff/wait.
    }
    return slot.payload;
}
```

Khi consumer đọc `true` từ release store phù hợp bằng acquire load, những ghi trước release được công bố theo quan hệ **synchronizes-with/happens-before**. Ví dụ này chỉ hợp lệ khi:

- Producer là người ghi payload và không sửa payload khi consumer đang đọc.
- Có protocol cho **một lần publish** hoặc tái sử dụng slot được thiết kế riêng.
- Consumer không đọc payload trước khi thấy `ready`.
- Không có tác vụ khác phá ownership.
- Slot tồn tại suốt vòng đời truy cập.

Nếu producer lại đặt `ready=false` rồi sửa payload để publish lần hai trong lúc consumer cũ đang đọc, **một cờ boolean không còn đủ**. Cần protocol nhiều trạng thái, sequence number, double buffering hoặc queue đồng bộ.

### 15.2. “Đã ghi xong” và “đã nhìn thấy” khác nhau

Một worker có thể hoàn tất phép tính nhưng consumer khác vẫn cần **quan hệ thứ tự và đồng bộ** để đọc kết quả an toàn. `join`, message nhận được, mutex hoặc release/acquire là những cách thiết lập điểm công bố theo mô hình và API phù hợp.

**Không dùng `setTimeout` hoặc một khoảng sleep cố định** để giả định một worker đã hoàn tất; scheduling không bảo đảm tác vụ kết thúc trong khoảng thời gian đó.

## 16. Memory ordering: atomic không phải lúc nào cũng chỉ là “đọc/ghi nguyên tử”

Khi nhiều thread có shared memory, ngoài câu hỏi “có mất cập nhật không?” còn phải hỏi **thứ tự những lần đọc/ghi được bảo đảm thế nào**.

Trong C++ có các mức memory order thường gặp:

| Thứ tự | Ý nghĩa chính | Trường hợp dùng điển hình |
| --- | --- | --- |
| `memory_order_relaxed` | Atomicity cho vị trí atomic; không tạo ordering công bố dữ liệu khác | Đếm số sự kiện độc lập |
| `memory_order_release` | Phát tín hiệu sau khi chuẩn bị dữ liệu để bên acquire tương ứng quan sát | Producer công bố slot |
| `memory_order_acquire` | Nhận tín hiệu từ release tương ứng để quan sát dữ liệu đã công bố | Consumer đọc slot sau cờ ready |
| `memory_order_acq_rel` | Vừa nhận vừa công bố trong read-modify-write | CAS hoặc queue protocol |
| `memory_order_seq_cst` | Có thêm ràng buộc trật tự tuần tự nhất quán trên những atomic tương ứng | Khi cần mô hình đơn giản hơn nhưng vẫn phải thiết kế đúng |

Không thể nói “release/acquire nhanh hơn seq_cst nên luôn chọn” mà không chứng minh giao thức. Dùng sai memory ordering có thể khiến consumer quan sát dữ liệu chưa được công bố hợp lệ.

### 16.1. Relaxed counter và cờ publication là hai bài toán khác nhau

Một bộ đếm số request hoàn tất có thể không cần ràng buộc về dữ liệu kèm theo nếu chỉ dùng làm số liệu tổng hợp. `fetch_add(relaxed)` có thể phù hợp.

Nhưng nếu consumer đọc `completedCount == N` rồi dựa vào đó để đọc kết quả từ **các buffer non-atomic**, cần một cơ chế publication có quan hệ đồng bộ đúng. Không được mặc định “atomic counter đạt N” làm mọi dữ liệu ngoài được công bố, trừ khi giao thức memory ordering và tiến trình ghi đã được thiết kế để bảo đảm điều đó.

### 16.2. Đừng suy ra quy tắc C++ áp nguyên xi cho JavaScript

C++ quy định data race trên non-atomic có thể dẫn tới undefined behavior. JavaScript với `SharedArrayBuffer` có mô hình chia sẻ bộ nhớ và `Atomics` riêng trong ECMAScript; không nên bê nguyên kết luận “mọi race đều là C++ UB” sang JS.

Tuy nhiên, **những nguy cơ logic** — đọc dữ liệu dở dang, lost update, không có thứ tự giữa tác vụ — vẫn có thể xảy ra. Dùng đúng primitive và thử nghiệm theo mô hình ngôn ngữ/nền tảng đang chạy.

### 16.3. Thời điểm công bố phải thuộc hợp đồng

Một cấu trúc kết quả có thể có trạng thái:

```text
UNINITIALIZED → WRITING → READY → CONSUMED
```

Nếu consumer chỉ được đọc ở `READY`, phải có tín hiệu đồng bộ phù hợp để nhận trạng thái đó và dữ liệu liên quan. Tái sử dụng slot còn cần quy tắc ngăn producer ghi lại khi consumer chưa đọc xong. **Chỉ một flag ready không tự giải quyết vòng đời nhiều lượt.**

## 17. Lock-free, wait-free và “không cần lock” khác nhau

Đây là một trong những khác biệt thuật ngữ quan trọng nhất.

**Lock avoidance / lockless in a phase:** thiết kế tác vụ để không cần mutex khi xử lý, thường nhờ ownership và phân vùng. Ví dụ mỗi worker độc quyền ghi một output slice.

**Lock-free (theo bảo đảm tiến triển):** thuật toán đồng thời bảo đảm **toàn hệ thống vẫn có tiến triển** dù một số thread bị chậm hoặc tạm dừng, trong các giả định của mô hình thuật toán. Không có nghĩa từng thread đều luôn hoàn thành nhanh, và không có nghĩa code đơn giản “không chứa mutex”.

**Wait-free:** mỗi thao tác của mỗi thread có bảo đảm hoàn tất trong một số bước hữu hạn bị chặn trên theo thuật toán, dưới các giả định tương ứng. Đây là bảo đảm mạnh hơn lock-free.

**Obstruction-free:** một thao tác có thể hoàn tất nếu cuối cùng nó chạy đủ lâu mà không có tác vụ khác cạnh tranh.

| Khái niệm | Bảo đảm điển hình | Điều dễ nhầm |
| --- | --- | --- |
| Không mutex trong kernel | Không cần lock cho vùng dữ liệu đã chia | Vẫn có barrier/join |
| Lock-free | Ít nhất một thao tác tiếp tục tiến triển dưới cạnh tranh | Một thread cụ thể có thể bị starvation |
| Wait-free | Mỗi thao tác có giới hạn số bước tiến triển | Khó thiết kế hơn nhiều |
| Obstruction-free | Tiến triển khi không bị can thiệp | Có thể bị livelock khi tranh chấp |
| Mutex-based | Bảo vệ vùng critical section | Có thể chờ chủ khóa, nhưng dễ chứng minh bất biến phức hợp hơn |

### 17.1. Một CAS loop không tự chứng minh lock-free

`compare_exchange` là primitive hữu ích để xây thuật toán không dùng mutex. Tuy nhiên, thuật toán tổng thể còn liên quan:

- Cấp phát bộ nhớ và reclamation.
- ABA problem.
- Thao tác với nhiều field và node.
- Vòng retry và điều kiện thất bại.
- Các callback hoặc bước blocking khác.
- Bảo đảm tiến triển của atomic primitive trên nền tảng thực.

**Không thể khẳng định một queue là lock-free chỉ vì nó dùng `CAS` trong một đoạn code.**

### 17.2. Khi nên dùng khóa

Nếu nhiều thread cần sửa một cấu trúc phức hợp theo invariant rõ, mutex với critical section **ngắn và dễ kiểm tra** có thể là lựa chọn đúng. Tránh khóa không phải mục tiêu tuyệt đối; mục tiêu là **đúng đắn và hiệu năng phù hợp**.

Một phương án kiến trúc tốt hơn đôi khi là **gom command về một chủ sở hữu**, thay vì đòi một cây dữ liệu mutable phức tạp trở thành lock-free bằng mọi giá.

## 18. CAS: ví dụ đặt chỗ một tài nguyên hữu hạn

Giả sử có `remaining` suất; mỗi tác vụ có thể thử dành một suất. Chúng ta muốn bảo đảm chỉ thành công nếu `remaining > 0` và không bao giờ giảm xuống âm.

Mã C++:

```cpp
#include <atomic>

std::atomic<int> remaining{2};

bool tryReserveOne() {
    int oldValue =
        remaining.load(std::memory_order_relaxed);

    while (oldValue > 0) {
        if (remaining.compare_exchange_weak(
                oldValue,
                oldValue - 1,
                std::memory_order_relaxed,
                std::memory_order_relaxed)) {
            return true;
        }

        // Khi CAS thất bại, oldValue được cập nhật
        // theo giá trị quan sát mới; thử lại nếu > 0.
    }

    return false;
}
```

Trong ví dụ này, atomic áp dụng trên **một counter duy nhất**, và mọi phép đặt chỗ phải đi qua cùng quy tắc. `memory_order_relaxed` là đủ cho invariant về số lượng của counter, vì không dùng counter để công bố một payload khác.

**Nhưng:** khi thành công, nếu tác vụ còn phải ghi một record DB, phát email hay cập nhật lịch sử giao dịch, những bước đó **không trở thành một transaction** cùng với CAS. Nếu một bước ngoài thất bại sau khi trừ suất, cần có quy tắc compensation/retry và idempotency. Với tồn kho thật trong database, một phép UPDATE có điều kiện trong transaction thường là nơi thực thi bất biến, không phải chỉ dùng counter C++ trong RAM.

### 18.1. ABA problem và thay đổi vòng đời

Trong một thuật toán queue/stack không khóa, một thread có thể đọc con trỏ tới node A, sau đó các thread khác xóa A, thêm B, rồi tái sử dụng địa chỉ cũ cho một A mới. Khi thread đầu CAS, giá trị bit có vẻ như không đổi từ A đến A, nhưng vòng đời đã khác.

Đó là **ABA problem**. Các giải pháp có thể gồm tag/version của pointer, hazard pointers, epoch-based reclamation hoặc cơ chế quản lý bộ nhớ phù hợp.

Entity handle với generation trong ECS có **ý tưởng tương tự về vòng đời định danh**, nhưng không được xem nó là giải pháp tự động cho mọi vấn đề memory reclamation trong cấu trúc lock-free.

## 19. Race condition có thể xảy ra khi chỉ có một event loop

Trong Node.js, một JavaScript event loop thường chạy callback đồng bộ theo thứ tự. Nhưng các hàm `async` có thể **xen kẽ** khi `await`. Không cần hai thread cùng chạy một lệnh CPU để có race logic.

Ví dụ:

```typescript
type AccountRepo = {
  getBalance(id: string): Promise<number>;
  setBalance(id: string, balance: number): Promise<void>;
};

async function unsafeWithdraw(
  repo: AccountRepo,
  accountId: string,
  amount: number
): Promise<boolean> {
  const oldBalance = await repo.getBalance(accountId);

  if (oldBalance < amount) return false;

  await repo.setBalance(
    accountId,
    oldBalance - amount
  );

  return true;
}
```

Hai request cùng đọc số dư 100, mỗi request rút 80, đều có thể ghi số dư 20 và trả thành công. Chương trình không cần shared-memory data race để sai nghiệp vụ.

### 19.1. Đưa invariant vào thao tác có tính nguyên tử ở storage

Một cách thiết kế ở database là một cập nhật có điều kiện, bên trong cơ chế concurrency control của database:

```sql
UPDATE accounts
SET balance_minor = balance_minor - :amount_minor
WHERE account_id = :account_id
  AND balance_minor >= :amount_minor;
```

Ứng dụng kiểm tra số hàng bị tác động. Với các hệ cơ sở dữ liệu khác nhau, còn phải xem isolation level, constraint, transaction và cách xử lý nhiều bảng. Phép UPDATE này **không phải lời hứa rằng database không dùng lock**; database có thể dùng khóa hoặc MVCC để thực hiện đúng.

Điểm cốt lõi: **không thể sửa logical race chỉ bằng chia các array trong memory** nếu nguồn sự thật nằm ở database và nhiều request cùng cập nhật một thực thể.

### 19.2. Idempotency giải bài toán khác với lock

Một lệnh rút tiền hoặc tạo đơn có thể được gửi lại vì timeout. **Idempotency key** giúp tránh áp dụng cùng một yêu cầu nhiều lần, nhưng nó không tự ngăn hai yêu cầu hợp lệ **khác key** cùng cạnh tranh số dư. Cần cả hai hợp đồng khi workload yêu cầu.

## 20. ECS: chia chunk theo quyền sở hữu và hoãn structural changes

Trong ECS, một `MovementSystem` có thể đọc `Velocity` và ghi `Position` của từng entity. Nếu các entity được chia thành những **chunk không chồng lấp**, mỗi worker có thể độc quyền cập nhật vị trí của chunk mình.

```text
Archetype {Position, Velocity}

Chunk 0: E1..E1024  → Worker 0 ghi Position trong chunk 0
Chunk 1: E1025..    → Worker 1 ghi Position trong chunk 1
Chunk 2: ...         → Worker 2 ghi Position trong chunk 2

Tất cả có thể đọc cấu hình dt bất biến.
```

Đây là một mẫu điển hình của **disjoint mutable access**. Nhưng còn các điều kiện:

- Chunk không được reallocate hoặc compact trong lúc worker dùng view.
- Không system khác ghi `Position` của cùng entity trong cùng pha mà thiếu phối hợp.
- Các cột Position/Velocity phải giữ mapping **cùng entity tại cùng row**.
- Input dùng chung như `dt` hoặc bảng hệ số phải ổn định trong pha.
- Kết quả được công bố sau khi tất cả chunk hoàn tất.

### 20.1. Thêm/bỏ component là thay đổi cấu trúc

Nếu một worker thấy entity cần bỏ Velocity và gọi remove ngay trong lúc các worker khác đang duyệt:

- Entity có thể chuyển archetype.
- Hàng cuối bị swap lên lấp chỗ trống.
- Location mapping của entity khác thay đổi.
- Iterator/view của worker khác có thể bị vô hiệu.

Vì thế, worker nên **enqueue structural commands** trong pha tính, rồi áp dụng ở **structural barrier** sau khi các iterator đã kết thúc.

```mermaid
flowchart TD
    A["Layout ECS ổn định"] --> B["Worker xử lý các chunk độc quyền"]
    B --> C["Mỗi worker ghi command buffer riêng"]
    C --> D["Join/barrier"]
    D --> E["Kiểm tra lệnh trùng và xung đột"]
    E --> F["Commit structural changes"]
    F --> G["Layout mới được công bố"]
```

### 20.2. Command buffers cũng cần merge đúng

Hai system có thể gửi:

```text
Worker A: add Velocity(E, V1)
Worker B: destroy(E)
```

Nếu không có quy tắc thứ tự, kết quả khác nhau tùy worker hoàn tất trước. Giải pháp có thể dùng thứ tự pha, priority, sequence number hoặc luật hòa giải xung đột; **không nên merge theo thứ tự đến của message nếu nghiệp vụ yêu cầu xác định**.

### 20.3. ECS archetype không tự bảo đảm race-free

Ngay cả khi hai system đọc hai loại component, chúng có thể đụng metadata chunk, bảng quản lý entity hoặc một resource khác. Một scheduler ECS đúng thường cần xét **read/write component sets** của system **và** side effects ngoài storage.

## 21. Stencil, halo và trường hợp “mỗi worker ghi riêng nhưng đọc chéo”

Với mô phỏng trên lưới, một ô đầu ra phụ thuộc lân cận:

\[
out[r,c]=\frac{in[r,c]+in[r-1,c]+in[r+1,c]}{3}
\]

(một ví dụ theo chiều dọc, cần quy tắc cho biên).

Ta có thể chia output thành dải hàng, mỗi worker ghi những hàng riêng, nhưng worker vẫn **đọc input từ dải lân cận** tại ranh giới.

### 21.1. Khi nào đọc halo an toàn?

Nếu có một **snapshot input bất biến** và output ở buffer khác:

```text
Worker 0:
  đọc input rows 0..100, kể cả halo 100
  ghi output rows 1..99

Worker 1:
  đọc input rows 99..200, kể cả halo 99
  ghi output rows 100..199
```

Input bị đọc chồng lấp là **được phép** vì không ai ghi input trong pha. Output không chồng lấp nên không tranh quyền ghi.

### 21.2. Ghi tại chỗ có thể phá điều kiện

Nếu worker 0 ghi `input[100]` trong khi worker 1 cần đọc `input[100]` như dữ liệu cũ, hai worker không còn độc lập. Kết quả có thể phụ thuộc thứ tự.

Cần:

- Double buffering: `old` chỉ đọc, `next` ghi theo dải.
- Hoặc một thuật toán in-place có thứ tự phụ thuộc và synchronization rõ.
- Hoặc domain decomposition với halo exchange theo các bước thời gian.

Không nên kết luận “mỗi worker ghi hàng riêng” là đủ cho stencil **nếu đọc lân cận ở vùng đang bị worker khác sửa**.

## 22. Dynamic scheduling: nhận việc bằng atomic, xử lý không chồng lấp

Chia dải tĩnh đơn giản, nhưng nếu một số phần tử tốn công hơn nhiều, worker được giao dải nặng sẽ chậm hơn. Một chiến lược là **dynamic chunk claiming**:

1. Một atomic counter lưu chỉ số chunk tiếp theo.
2. Worker dùng atomic fetch-add để nhận một dải chỉ số chưa ai nhận.
3. Worker xử lý **chỉ dải vừa nhận** và ghi output tương ứng.
4. Tiếp tục nhận dải tiếp theo cho đến hết.

```javascript
// Minh họa đoạn worker dùng chung một Int32Array next
// trên SharedArrayBuffer; N phải trong miền Int32 an toàn.
const CHUNK = 256;
const N = 100_000;

function claimChunk(next) {
  const start = Atomics.add(next, 0, CHUNK);
  if (start >= N) return null;

  return {
    start,
    end: Math.min(start + CHUNK, N),
  };
}
```

Vì `Atomics.add` trả giá trị cũ và cập nhật counter một cách atomic, hai worker không nhận cùng một `start` khi counter chưa tràn và protocol được dùng đúng.

**Các giới hạn quan trọng:**

- Mã này chỉ minh họa claiming; `next` phải là `Int32Array` chia sẻ được và khởi tạo đúng.
- Giới hạn `N`, `CHUNK` và số lần claim phải tránh overflow/wrap của Int32.
- Atomic counter có thể thành **điểm contention** nếu chunk quá nhỏ.
- Việc claim công việc không chứng minh kết quả đã commit thành công. Nếu worker chết giữa chừng, chunk đã nhận có thể **chưa hoàn tất**.
- Nếu cần retry/recovery, phải có metadata trạng thái task hoặc mô hình idempotent để không nhân đôi tác dụng phụ.

### 22.1. Vì sao atomic claiming không biến mọi công việc thành lock-free?

Hệ thống này vẫn có join/barrier, có thể chờ I/O hoặc worker failure, và còn những cơ chế lập lịch nội bộ. Một primitive atomic giúp cấp phát dải không trùng; nó không tự chứng minh bảo đảm tiến triển lock-free của **toàn pipeline**.

### 22.2. Chọn kích thước chunk

Chunk quá nhỏ làm tăng atomic operations và overhead scheduler. Chunk quá lớn làm worker mất cân bằng khi công việc khác nhau. Có thể thử một số kích thước đại diện và đo:

- Số lần claim.
- Mức lệch thời gian hoàn tất giữa worker.
- Thời gian chờ cuối pha.
- Cache locality và memory bandwidth.
- Chi phí đồng bộ quanh queue.
- Độ trễ hủy hoặc retry từng chunk.

## 23. Barrier, lỗi và hủy tác vụ

Một vấn đề thường bị bỏ quên: **worker thất bại trong khi những worker khác vẫn đang ghi**.

Nếu parent thấy một worker lỗi rồi lập tức công bố output, nó có thể trả dữ liệu chỉ hoàn thành một phần. Nếu parent giải phóng hoặc tái sử dụng shared buffer trong khi worker khác vẫn đang chạy, có thể vi phạm lifecycle/ownership.

### 23.1. Quy trình thất bại an toàn hơn

```text
Parent:
  khởi tạo workspace
  phân vùng và khởi chạy workers
  chờ tất cả hoàn tất hoặc thất bại
  nếu có lỗi:
      yêu cầu hủy/thu hồi hoặc join mọi worker còn chạy
      không publish buffer partial
      phân tích retry hoặc bỏ workspace
  nếu tất cả thành công:
      kiểm tra postcondition
      publish snapshot
```

Trong Node.js, `Promise.all` **reject sớm** nếu một promise reject; nó không tự hủy các promise/worker khác. Nếu cần bảo đảm mọi worker đều được thu hồi trước khi cleanup, có thể dùng `Promise.allSettled` để quan sát tất cả, hoặc một cơ chế cancel + join được thiết kế riêng.

### 23.2. Cancellation có quan hệ với ownership

Nếu consumer hủy request, worker có thể chỉ kiểm tra cờ hủy tại ranh giới chunk. Khi thấy cờ, nó ngừng xử lý và bỏ workspace partial. Nếu worker đang giữ resource ngoài hoặc lock, cancellation còn cần cleanup an toàn.

Một cờ cancel shared dùng atomic có thể phối hợp ý định hủy, nhưng không thay thế join và giải phóng tài nguyên.

### 23.3. Khả năng retry không có nghĩa công việc idempotent

Một tính toán thuần trên snapshot input và ghi output riêng có thể chạy lại tương đối dễ. Nhưng worker đã gửi email, ghi DB hoặc phát lệnh thanh toán không thể đơn giản “rerun chunk” mà không có idempotency/transaction.

**Tách compute khỏi side effect** thường giúp thiết kế đồng thời dễ kiểm thử, retry và phục hồi hơn.

## 24. Publishing một snapshot nhất quán thay vì lộ buffer đang ghi

Hãy hình dung một dashboard muốn đọc dữ liệu mô phỏng mỗi frame, còn worker cập nhật Position liên tục.

**Không nên:** để dashboard giữ view writable/readable tới cùng buffer `next` đang bị worker viết, rồi đọc bất kỳ lúc nào như snapshot hoàn chỉnh.

**Nên cân nhắc double buffering:**

```text
Buffer A = trạng thái đã công bố (read-only trong pha)
Buffer B = workspace cho frame kế

Workers:
  đọc Buffer A
  ghi các dải riêng của Buffer B

Barrier:
  tất cả worker hoàn tất
  validate B
  chuyển phiên bản published sang B
  A trở thành workspace tái sử dụng sau khi không còn reader
```

### 24.1. Một bước swap pointer cũng cần giao thức

Nếu một thread giữ reference tới buffer A trong lúc parent đổi “current buffer”, engine phải quy định A có thể được tái sử dụng khi nào. Chỉ đổi một con trỏ chưa đủ nếu có reader chưa kết thúc.

Các kỹ thuật như reference count, epochs, reader quiescence hoặc RCU có thể giải quyết trong hệ thống phức tạp. Nhưng RCU có quy tắc memory reclamation và progress riêng; **không nên gọi mọi kiểu double buffering là RCU**.

### 24.2. Version và snapshot identity

Có thể kèm:

```typescript
type SnapshotMeta = Readonly<{
  frame: number;
  inputVersion: number;
  completedPartitions: number;
  partitionCount: number;
}>;
```

Chỉ công bố khi `completedPartitions===partitionCount` **và đã có đồng bộ hoàn tất hợp lệ**. Các số đếm là metadata xác nhận; không nên dùng một phép đọc không đồng bộ của counter thường để giả định dữ liệu đã được công bố.

## 25. Memory locality, SoA và SIMD khi chạy nhiều worker

Phân vùng an toàn chưa chắc hiệu quả. **Data-Oriented Programming** yêu cầu nhìn cả mẫu truy cập bộ nhớ.

### 25.1. SoA và quyền ghi

Với SoA:

```text
posX: [x0,x1,x2, ...]
posY: [y0,y1,y2, ...]
velX: [v0,v1,v2, ...]
velY: [w0,w1,w2, ...]
```

Một worker có thể sở hữu dải entity `[start,end)` và cập nhật `posX[pos]`, `posY[pos]` ở cùng phạm vi. Các worker khác ghi dải khác.

Bố trí liên tiếp giúp:

- Vòng lặp truy cập tuần tự theo hàng/cột.
- CPU prefetch thuận lợi hơn với stride đều.
- Kernel có cơ hội auto-vectorization hoặc explicit SIMD khi nền tảng hỗ trợ.
- Chia chunk theo cache budget và worker count.

### 25.2. AoS có thể hữu ích ở các hệ thống khác

Nếu mỗi tác vụ dùng mọi trường của một bản ghi nhỏ, AoS cũng có locality tốt. Không có định luật “SoA luôn nhanh”. Chọn layout theo những cột được dùng trong kernel và tần suất truy cập.

### 25.3. SIMD không loại bỏ nhu cầu phân quyền ghi

Một vector store xử lý 4 hoặc 8 phần tử cùng lúc vẫn phải thuộc phạm vi mà worker sở hữu. Tail ở ranh giới chunk phải xử lý đúng; không được vì vector width mà đọc/ghi vượt dải sang worker khác.

Nếu compiler thực hiện vector store chạm nhiều byte hơn vùng logic được giao, phải thiết kế alignment/tail để không tạo truy cập xung đột. Không được dựa vào điều kiện “hai worker ghi các chỉ số khác nhau” mà bỏ qua kích thước truy cập thật ở tầng native.

## 26. Phân chia theo khóa thay vì theo index

Không phải tác vụ nào cũng độc lập theo vị trí trong array. Ví dụ một stream sự kiện cập nhật tài khoản, giỏ hàng hoặc phiên người dùng. Một khóa có thể xuất hiện ở nhiều index khác nhau.

Nếu chia dải index đều cho worker mà **cùng account ID xuất hiện ở hai dải**, hai worker có thể cập nhật cùng state. Phân vùng index không bảo đảm độc lập nghiệp vụ.

Một chiến lược khác là **partition by key**:

```text
accountId → hash(accountId) mod P → worker sở hữu account đó
```

Mọi event của cùng khóa được gửi tới một owner; owner xử lý theo **thứ tự được quy định**. Các khóa khác nhau có thể được xử lý song song nếu thật sự không có invariant chung.

### 26.1. Cần làm rõ định nghĩa khóa độc lập

Nếu có giao dịch chuyển tiền giữa tài khoản A và B, một event có thể liên quan **hai khóa**. Không thể nói mỗi tài khoản có owner riêng là đã giải quyết toàn bộ giao dịch hai tài khoản. Cần transaction/coordination hoặc thiết kế chuyển giao có invariant rõ.

Tương tự, hai đơn khác nhau có thể cạnh tranh **cùng tồn kho SKU**. Phân vùng theo order ID chưa tách được tài nguyên chung.

### 26.2. Skewed keys và cân bằng tải

Nếu 90% event thuộc một khóa nóng, hash partition đơn giản tạo một worker quá tải. Có thể dùng batching theo khóa, phân tách dữ liệu có thể hợp nhất, hoặc cơ chế serial owner tối ưu hơn, nhưng không được **chia một invariant duy nhất thành nhiều owner đồng thời** chỉ để đều CPU.

## 27. Kiểm thử tính đúng đắn của thiết kế đồng thời

Các lỗi cạnh tranh dễ biến mất khi bật logging, chạy debug hoặc đổi máy. Không thể dựa vào việc “thử vài lần thấy đúng”.

### 27.1. Kiểm thử phạm vi và định danh

Với thuật toán disjoint output:

- Mỗi output index phải được ghi **đúng một lần**.
- Không index nào bị bỏ sót hoặc ghi trùng.
- Tất cả dải nằm trong `[0,N)`.
- Dữ liệu input không đổi trong toàn pha.
- Các kết quả ghép theo đúng index/ID.
- Không consumer nào thấy output partial như dữ liệu hoàn chỉnh.

Ví dụ kiểm chứng coverage bằng một pass tuần tự trong test:

```typescript
function assertExactCoverage(
  length: number,
  ranges: readonly Range[]
): void {
  const visited = new Uint8Array(length);

  for (const { start, end } of ranges) {
    if (
      !Number.isSafeInteger(start) ||
      !Number.isSafeInteger(end) ||
      start < 0 ||
      start > end ||
      end > length
    ) {
      throw new Error("Range không hợp lệ");
    }

    for (let i = start; i < end; i++) {
      if (visited[i]) {
        throw new Error("Output index bị ghi hai lần");
      }
      visited[i] = 1;
    }
  }

  for (let i = 0; i < length; i++) {
    if (!visited[i]) {
      throw new Error("Output index bị bỏ sót");
    }
  }
}
```

Đây là **checker trong test**, không phải thuật toán runtime cho mọi request. Checker chỉ kiểm tra các range được khai báo, nên test tích hợp còn phải xác minh worker thực sự **tôn trọng range**.

### 27.2. So với reference tuần tự

Dùng cùng input và một hàm tham chiếu tuần tự dễ hiểu. So mọi output, không chỉ checksum một vài phần tử. Với số thực, chọn sai số phù hợp với hợp đồng; với index/ID, so chính xác.

### 27.3. Stress và phân bố lịch

- Chạy với số worker 1, 2, 3, 4, 8 khi môi trường cho phép.
- Thử dữ liệu rỗng, 1 phần tử, N không chia hết số worker.
- Chạy nhiều lần với thứ tự tác vụ khác nhau.
- Thêm trường hợp một worker lỗi/timeout/hủy.
- Thử nhiều worker cùng trả kết quả theo thứ tự khác nhau.
- Thử workload có dữ liệu lệch và chunk rất nhỏ/lớn.
- Test structural changes ECS xảy ra đúng barrier.
- Đưa vào test các trường hợp stale entity handle hoặc key trùng.
- Với C++/native, dùng ThreadSanitizer hoặc công cụ phát hiện race phù hợp.

Một test pass **không chứng minh** thuật toán data-race-free theo mọi interleaving, nhất là với lock-free structure. Cần kết hợp **lập luận bất biến, memory model và công cụ**.

### 27.4. Kiểm thử linearizability khi có shared concurrent object

Nếu một đối tượng concurrent hỗ trợ `enqueue/dequeue`, `reserve/release` hoặc `get/set`, có thể kiểm tra lịch sử gọi/trả kết quả để xem có thể sắp các thao tác thành một thứ tự tuần tự hợp lệ tôn trọng thời gian thực hay không. Đây là khái niệm **linearizability**.

Không phải mọi hệ thống cần linearizability; ví dụ các hệ thống cuối cùng nhất quán có hợp đồng khác. Nhưng nếu API hứa mỗi thao tác như xảy ra nguyên tử tại một thời điểm, kiểm thử linearizability là công cụ quan trọng, không chỉ kiểm tra tổng cuối.

## 28. Benchmark không cần khóa: đo gì để biết có lợi?

Khi bỏ shared writes bằng partition, số mutex waits có thể về 0, nhưng chương trình vẫn có thể chậm vì bộ nhớ, chi phí khởi chạy hoặc mất cân bằng.

### 28.1. Những biến thể cần so

1. **Sequential baseline:** một luồng xử lý toàn dữ liệu.
2. **Parallel disjoint:** các dải độc quyền, input read-only.
3. **Parallel with shared atomic:** một shared counter/histogram khi phù hợp, để thấy contention.
4. **Per-worker partial + merge:** giảm hot shared writes.
5. **Static partition vs dynamic chunk claiming:** so load balance và atomic claiming.
6. **AoS vs SoA hoặc chunked layout:** đo locality, nếu đây là phần workload đáng tối ưu.

### 28.2. Ma trận workload đề xuất

| Tình huống | N | Work mỗi phần tử | Số worker | Điều cần quan sát |
| --- | ---: | --- | --- | --- |
| A | 1.000 | Nhân cộng đơn giản | 1–8 | Overhead worker |
| B | 1.000.000 | Nhân cộng đơn giản | 1–8 | Memory bandwidth |
| C | 1.000.000 | Công thức tốn CPU | 1–8 | Compute scalability |
| D | 1.000.000 | Một số phần tử nặng bất thường | 1–8 | Load imbalance |
| E | 1.000.000 | Tăng shared counter mỗi item | 1–8 | Atomic contention |
| F | 1.000.000 | Per-worker count + merge | 1–8 | Lợi ích local state |
| G | Nhiều chunk ECS | Structural changes giữa frame | 1–8 | Barrier, migration |
| H | Nhiều key sự kiện | Skew 90% một key | 1–8 | Hot-key bottleneck |

### 28.3. Chỉ số cần thu thập

| Chỉ số | Ý nghĩa | Lưu ý |
| --- | --- | --- |
| Wall-clock latency | Người dùng chờ bao lâu? | Tính cả prepare/join/publish |
| Throughput | Số phần tử hoặc task/s | Các phiên bản phải làm cùng việc |
| CPU utilization | Các lõi có thực sự làm việc? | CPU cao không bảo đảm hiệu quả |
| Worker startup | Chi phí tạo/đánh thức | Worker pool có thể giúp |
| Barrier waiting | Chênh lệch tải và thời gian chờ | Tăng worker chưa chắc giảm |
| Cache/LLC miss | Dấu hiệu locality | L1 miss không đồng nghĩa DRAM |
| DRAM bandwidth | Giới hạn truyền dữ liệu | Nhiều worker có thể bão hòa sớm |
| Coherence traffic | Gợi ý true/false sharing | Cần profiler thích hợp |
| Allocation/GC | Buffer tạm và object | Rất liên quan JS/TS |
| Correctness | Đủ, đúng, không partial | Điều kiện tiên quyết |

### 28.4. Cách đọc một kết quả giả định

Giả sử:

- Sequential: 100 ms.
- Hai worker: 60 ms.
- Bốn worker: 42 ms.
- Tám worker: 40 ms.

Speedup tương ứng khoảng 1,67×, 2,38× và 2,5×. Có thể workload đã gần bão hòa bộ nhớ, tốn barrier hoặc có phần tuần tự.

**Đây là ví dụ số học**, không phải kết quả đo trên máy người học. Không nên suy thêm một định luật từ bốn con số ấy; hãy đo profile các thành phần thực tế.

## 29. Khi nào vẫn nên dùng khóa?

Một mutex không phải dấu hiệu thiết kế kém. Những tình huống cần cân nhắc khóa hoặc transaction:

- Nhiều worker phải sửa **một invariant chung** mà không thể phân vùng.
- Một cấu trúc mutable lớn cần giữ nhất quán xuyên nhiều trường.
- Chi phí tranh chấp thực tế thấp và critical section rất ngắn.
- Cần ưu tiên code dễ kiểm tra hơn một cấu trúc lock-free khó chứng minh.
- Lifecycle resource hoặc library bên ngoài yêu cầu serialized access.
- Có giao thức transaction gắn với database/file/device.

### 29.1. Nguyên tắc giảm phạm vi tranh chấp

Trước khi thay mutex bằng CAS loop phức tạp, thử:

1. **Giảm vùng khóa:** chuẩn bị tính toán ngoài critical section.
2. **Tách dữ liệu theo owner:** mỗi worker có local state, merge sau.
3. **Đọc snapshot:** không phải giữ khóa suốt phép đọc lớn.
4. **Batch các thay đổi:** giảm số lần vào critical section.
5. **Một chủ sở hữu xử lý command:** thay shared mutable data bằng message.
6. **Giảm false sharing:** kiểm tra layout/counter, không chỉ lock waits.
7. **Đo:** xác nhận thời gian thật sự bị chặn vì contention.

Một thiết kế không có khóa trong kernel nhưng có một barrier rõ và một coordinator commit thay đổi thường dễ duy trì hơn một thuật toán lock-free tổng quát.

## 30. Những sai lầm và ngộ nhận thường gặp

**“Hai worker xử lý hai nửa mảng thì chắc chắn an toàn.”** Chưa đủ. Cần xác nhận toàn bộ read/write sets, alias, halo, dữ liệu phụ, side effects và thời điểm công bố.

**“Nếu chỉ đọc chung thì phải dùng lock.”** Không nhất thiết. Nhiều worker có thể đọc cùng snapshot ổn định mà không cần mutex trong pha đọc.

**“Cùng ghi `counter++` trên SharedArrayBuffer là tự nguyên tử.”** Không. Read–modify–write cần atomic hoặc phối hợp phù hợp.

**“Có dùng `Atomics` là hết race condition.”** Không. Atomic từng ô không tự bảo toàn invariant xuyên nhiều biến hoặc tác vụ I/O.

**“`join` cuối cùng sẽ sửa data race lúc chạy.”** Không. Nó chờ hoàn tất; truy cập xung đột thiếu đồng bộ trước đó vẫn là lỗi.

**“Không dùng mutex trong code nghĩa là thuật toán lock-free.”** Không. Lock-free là bảo đảm tiến triển; runtime và những thao tác khác vẫn có thể blocking.

**“CAS là giải pháp tốt hơn mutex cho mọi trường hợp.”** Không. CAS có retry, contention, ABA và memory reclamation; mutex có thể đơn giản, chính xác và nhanh trong workload ít tranh chấp.

**“Hai worker không ghi trùng biến thì không thể làm nhau chậm.”** Sai. False sharing và băng thông chia sẻ vẫn có thể gây tranh chấp hiệu năng.

**“Thêm càng nhiều worker càng nhanh.”** Không. Worker startup, bandwidth, scheduling và barrier có thể chiếm ưu thế.

**“SharedArrayBuffer giúp gửi data mà không cần xác định ownership.”** Không. Shared memory khiến ownership càng cần được thiết kế rõ.

**“`Readonly` trong TypeScript khiến typed array bất biến với mọi worker.”** Không. Nó không ngăn các phần tử bị sửa qua view khác.

**“Một atomic ready flag tự làm được double buffering nhiều lượt.”** Không. Tái sử dụng buffer cần xác định reader đã kết thúc và bộ nhớ không bị ghi trong lúc đọc.

**“Một request Node.js chỉ chạy một event loop nên không có race.”** Không. `await` tạo interleaving và logical race trên DB hoặc state.

**“Không shared memory tức không có race nghiệp vụ.”** Không. Hai worker có thể tranh cùng hàng DB, cùng tồn kho hoặc tài nguyên ngoài.

**“Reduction song song luôn cho cùng bit output với tuần tự.”** Không với số thực, vì thứ tự cộng thay đổi làm tròn.

**“Phát hiện race bằng một lần test là đủ.”** Không. Race có thể phụ thuộc scheduling; cần chứng minh invariants và stress/tooling phù hợp.

## 31. Checklist thiết kế một pha xử lý song song

| Nhóm | Câu hỏi trước khi chạy nhiều worker |
| --- | --- |
| **Đầu vào** | Snapshot đã validate? Có writer nào được phép thay đổi trong pha không? |
| **Tập đọc/ghi** | Các worker đọc/ghi những vùng thật nào, kể cả metadata và tài nguyên ngoài? |
| **Phân vùng** | Các dải có phủ đủ, không chồng, không vượt biên? |
| **Alias** | Hai view có trỏ cùng buffer và byte range không? |
| **Owner** | Ai được ghi mỗi chunk? Ai giữ quyền giải phóng/transfer buffer? |
| **Vòng đời** | Input/output tồn tại đến khi mọi worker hoàn tất không? |
| **Điểm công bố** | Có join/barrier hoặc message/atomic protocol đúng memory model không? |
| **Thứ tự nghiệp vụ** | Các tác vụ độc lập thật, hay phải xử lý theo key/sequence? |
| **Reduction** | Có partial state riêng, thứ tự merge và sai số được định nghĩa? |
| **Atomic** | Nếu dùng, có đúng kiểu, ordering, miền giá trị và invariant được bảo vệ? |
| **Lỗi/hủy** | Khi một worker thất bại, có ngăn publish partial và thu hồi các worker khác? |
| **ECS** | Có hoãn structural changes đến barrier, giữ mapping ID/chunk đúng không? |
| **Hiệu năng** | Đã đo workload đủ lớn, memory bandwidth, false sharing và barrier? |
| **Kiểm thử** | Có reference tuần tự, coverage, stress và kiểm thử lỗi không? |
| **Vận hành** | Có metrics, timeout, backpressure và giới hạn tài nguyên không? |

## 32. Bài tập thực hành

### Bài tập 1: Phân biệt ba loại tranh chấp

Một worker tăng `counter` không atomic, hai worker khác cập nhật hai ô kề nhau trên cùng cache line, và hai request ngân hàng cùng đọc số dư rồi ghi số dư mới.

**Yêu cầu:** Phân loại data race, false sharing và logical race. Chỉ ra tình huống có thể thuộc nhiều loại và nguyên nhân.

**Gợi ý:** Shared non-atomic `counter` trong C++ có data race. Hai ô độc lập cùng cache line có thể false share. Hai request ngân hàng có race logic ngay cả khi không cùng thread/bộ nhớ.

### Bài tập 2: Chứng minh phân vùng

Cho \(N=23\), \(P=4\). Dùng cách chia thương–dư của `partitionExactly`.

**Yêu cầu:** Viết bốn nửa khoảng, chứng minh tổng độ dài 23 và không chồng lấp.

**Gợi ý:** \(23=4\times5+3\), nên độ dài có thể là 6,6,6,5.

### Bài tập 3: Phân tích tập đọc/ghi

Worker A đọc `input[0..100]` và ghi `output[0..99]`; worker B đọc `input[99..200]` và ghi `output[100..199]`.

**Yêu cầu:** Hai worker có thể chạy cùng lúc không nếu input là snapshot bất biến? Điều gì thay đổi nếu `output` chính là `input`?

**Gợi ý:** Đọc halo chồng lấp an toàn trên input ổn định. Ghi tại chỗ có thể khiến worker đọc dữ liệu vừa bị worker khác sửa.

### Bài tập 4: Cập nhật số dư qua atomic

Hai luồng cùng làm:

```text
if (tickets > 0) {
  tickets = tickets - 1
  confirmBooking()
}
```

**Yêu cầu:** Giải thích vì sao đọc/ghi atomic riêng lẻ chưa đủ, và nêu cách bảo vệ điều kiện không bán quá số vé.

**Gợi ý:** Sử dụng CAS loop/atomic reservation với giao thức đúng, hoặc transaction có UPDATE điều kiện tại nguồn sự thật.

### Bài tập 5: Đồng bộ công bố

Producer ghi payload rồi `ready=true`. Consumer chờ ready rồi đọc payload.

**Yêu cầu:** Viết nguyên tắc release/acquire trong C++; chỉ ra điều kiện khiến một cờ ready không đủ khi tái sử dụng buffer.

**Gợi ý:** Producer không sửa payload khi consumer còn đọc; cần protocol để biết slot đã được tiêu thụ trước khi ghi lại.

### Bài tập 6: Tranh chấp atomic counter

Mỗi worker xử lý một triệu phần tử và gọi `Atomics.add(globalCount,0,1)` trên mỗi phần tử.

**Yêu cầu:** Đề xuất cách dùng partial counters, giải thích vì sao có thể giảm coherence traffic và chi phí merge.

**Gợi ý:** Một worker giữ một counter local; chỉ gửi một partial cuối pha. Parent cộng các partial sau join.

### Bài tập 7: Tính xác định của tổng số thực

Cho `[1e16, 1, -1e16]`.

**Yêu cầu:** Tính hai thứ tự cộng khác nhau bằng JavaScript `Number` và giải thích tại sao reduction song song cần hợp đồng về sai số.

**Gợi ý:** Tính \((1e16+1)-1e16\) và \((1e16-1e16)+1\).

### Bài tập 8: Kiểm thử lỗi worker

Một trong bốn worker lỗi ở 50% công việc, những worker khác vẫn chạy.

**Yêu cầu:** Thiết kế quy trình không công bố partial output, thu hồi tài nguyên và cân nhắc retry. Vì sao `Promise.all` reject không đồng nghĩa hủy mọi worker?

**Gợi ý:** Cần join/hủy các worker còn chạy trước cleanup; compute thuần dễ retry hơn tác vụ đã gửi email hoặc ghi DB.

### Bài tập 9: ECS structural barrier

`MovementSystem` đang quét `Position + Velocity`. Một entity cần mất component Velocity trong pha này.

**Yêu cầu:** Vì sao không nên remove trực tiếp nếu iterator không bảo đảm an toàn? Nêu các bước command buffer + barrier và mapping phải sửa.

**Gợi ý:** Entity có thể chuyển archetype, row khác bị swap. Enqueue lệnh, commit sau khi iterator/worker hoàn tất.

### Bài tập 10: Dynamic work claiming

Bạn có \(N=100000\) tác vụ, mỗi worker claim dải 256 bằng `Atomics.add`.

**Yêu cầu:** Tính số claim dải không rỗng, mô tả trường hợp cuối và cách xử lý worker chết giữa dải.

**Gợi ý:** \(\lceil100000/256\rceil=391\) dải không rỗng; dải cuối có 160 phần tử. Claim thành công không chứng minh commit thành công.

### Bài tập 11: Tối ưu false sharing

Hai worker cập nhật hai counter `int64` khác nhau hàng triệu lần; hai counter nằm trong cùng cache line.

**Yêu cầu:** Đề xuất hai cách giảm false sharing không thay đổi semantics của counter; phân biệt chúng với cách sửa data race.

**Gợi ý:** Counter cục bộ + merge hoặc đặt các counter trên những cache line riêng nếu đo thấy cần thiết. Không có data race chỉ từ việc chung cache line.

### Bài tập 12: Phân vùng theo key

Một stream gồm các event tài khoản A, B và C. Mỗi tài khoản cần giữ thứ tự event của chính nó.

**Yêu cầu:** Đề xuất cách partition theo account ID, giải thích trường hợp giao dịch chuyển tiền A→B cần gì thêm.

**Gợi ý:** Hash theo account ID cho owner ổn định; giao dịch nhiều khóa đòi coordination/transaction.

### Bài tập 13: Kết quả độc quyền nhưng dữ liệu phụ dùng chung

Hai worker ghi dải output khác nhau, nhưng cả hai cùng `sharedErrors.push(error)` và `globalTotal += value`.

**Yêu cầu:** Chỉ ra những xung đột còn lại và thay bằng thiết kế local scratch/partial result.

**Gợi ý:** Lỗi và tổng nằm trong state chung. Mỗi worker giữ array lỗi và tổng cục bộ, merge tại barrier.

### Bài tập 14: Kiến trúc worker pool

Một ứng dụng chạy 60 frame/giây, mỗi frame cần xử lý vài trăm nghìn entity.

**Yêu cầu:** So tạo worker mới mỗi frame với worker pool lâu sống; nêu ràng buộc khi tái sử dụng shared buffer và publish snapshot.

**Gợi ý:** Worker pool giảm startup nhưng cần lifecycle, queue, barrier, ownership và tránh consumer đọc buffer đang ghi.

### Bài tập 15: Khi không dùng lock là sai mục tiêu

Một cache quan trọng chứa nhiều field có invariant liên kết, tần suất ghi thấp, thời gian giữ lock rất ngắn. Nhóm muốn thay mutex bằng một CAS loop phức tạp.

**Yêu cầu:** Nêu những rủi ro bổ sung và một tiêu chí có thể khiến mutex tiếp tục là lựa chọn tốt.

**Gợi ý:** Tính đúng đắn, ABA/memory reclamation, retry, maintainability và số liệu contention thực tế.

## 33. Ghi nhớ

**Nhiều tác vụ có thể xử lý dữ liệu chung mà không cần mutex trong vòng lặp nóng** khi ta thiết kế được các pha có **đầu vào ổn định, vùng ghi độc quyền, không có side effect xung đột và một điểm công bố sau đồng bộ**. Đây là tư duy tổ chức dữ liệu và quyền sở hữu, không phải mẹo loại bỏ từ khóa `lock`.

Các nguyên tắc cốt lõi:

- **Tách đúng khái niệm:** data race là lỗi truy cập bộ nhớ theo mô hình ngôn ngữ; logical race là lỗi phụ thuộc thứ tự; false sharing là một dạng contention hiệu năng.
- **Phân vùng theo tập đọc/ghi thật:** hai worker có thể cùng đọc, nhưng không được ghi/đọc chồng vùng đang thay đổi nếu thiếu protocol.
- **Local state trước shared state:** partial counters, scratch buffers và output slices riêng thường dễ chứng minh và ít contention hơn atomic shared hotspot.
- **Atomic có phạm vi:** một atomic operation không tự trở thành transaction nhiều bước; memory ordering và publication phải đúng.
- **Barrier có mục đích:** join, command buffer, structural barrier và snapshot version xác định khi nào kết quả an toàn để đọc.
- **Lock-free là một bảo đảm tiến triển riêng:** tránh mutex nhờ ownership không đồng nghĩa thuật toán lock-free; khi invariant chung phức tạp, mutex hoặc transaction có thể là lựa chọn tốt.
- **Kết nối với DOP:** SoA, ECS chunk, batch và SIMD có thể tăng locality và chia việc rõ, nhưng chỉ hiệu quả khi ID, quyền ghi và dữ liệu lân cận được bảo toàn.
- **Đo cả hiệu năng lẫn đúng đắn:** phân dải, read/write sets, memory bandwidth, false sharing, error handling và reduction determinism đều cần được kiểm chứng.

Trong **DATA_ORIENTED_PROGRAMMING**, câu hỏi không phải “làm sao để mọi thứ chạy không khóa?”, mà là **“làm sao biểu diễn dữ liệu và phân quyền xử lý để phần lớn công việc vốn không phải tranh chấp, còn những điểm bắt buộc phối hợp được đặt tại các ranh giới rõ và có hợp đồng kiểm chứng?”**. Khi trả lời được câu hỏi đó, hệ thống có thể tận dụng nhiều lõi, giữ tính cục bộ và giảm chi phí đồng bộ mà không đánh đổi tính đúng đắn của dữ liệu.


