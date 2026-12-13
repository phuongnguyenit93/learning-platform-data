# Kiểm thử trường hợp rỗng, một phần tử, dữ liệu thưa và dữ liệu lớn

Trong chương **Kiểm thử** của module **Data-Oriented Programming (DOP)**, các trường hợp biên không phải là một phần trang trí thêm sau khi thuật toán đã “chạy đúng” với dữ liệu mẫu. Chúng thường chính là nơi **hợp đồng dữ liệu, cách bố trí bộ nhớ và giả định về hiệu năng** bị kiểm chứng nghiêm ngặt nhất.

Hãy xét một hệ thống cập nhật hàng triệu thực thể hoặc xử lý các lô đo cảm biến. Khi có 100 phần tử hợp lệ, phép lọc và tổng hợp có vẻ đơn giản. Nhưng khi lô rỗng, chia theo ba worker có thể tạo các khoảng không hợp lệ; khi chỉ có một phần tử, lỗi `off-by-one` có thể làm mất toàn bộ kết quả; khi dữ liệu thưa, giá trị `0` có thể bị nhầm là “không tồn tại”; còn khi dữ liệu rất lớn, cách kiểm thử dùng bản sao toàn bộ mảng có thể hết bộ nhớ **trước cả khi kiểm tra được thuật toán**.

Trong DOP, mục tiêu là biểu diễn dữ liệu, điều kiện hợp lệ, đầu vào và đầu ra một cách **tường minh**, giảm trạng thái biến đổi chia sẻ và tách xử lý khỏi biểu diễn lưu trữ. Trong Data-Oriented Design (DOD), các phép duyệt SoA, ECS, xử lý theo lô, tính cục bộ và SIMD làm những sai lầm về chỉ số, mask, chunk, capacity hay aliasing càng đáng chú ý. Vì vậy, bài học dùng **TypeScript/Node.js** làm ngôn ngữ minh họa, nhưng các nguyên lý áp dụng cho Java/JVM, C++, Rust, database và pipeline dữ liệu.

**Sau bài học**, người đọc có thể:

- Viết hợp đồng rõ cho đầu vào rỗng, đúng một phần tử và không có phần tử hợp lệ.
- Phân biệt dữ liệu thưa với dữ liệu chứa nhiều số 0; phân biệt **hole, undefined, null, inactive và tombstone**.
- Kiểm thử thuật toán quét, lọc, nén ổn định, tổng hợp và chia chunk bằng các bất biến định lượng.
- Tạo oracle tham chiếu độc lập, kiểm thử differential, property-based và metamorphic.
- Kiểm tra dữ liệu lớn bằng **nguồn dữ liệu ảo, streaming và chia lô**, không cấp phát khổng lồ.
- Phát hiện overflow chỉ số, lỗi giới hạn, bất nhất SoA/ECS, use-after-release và lỗi đồng bộ.
- Đo chi phí end-to-end theo kích thước, mật độ và phân bố, không khẳng định nhanh hơn khi chưa có số đo.

## 1. Vì sao bốn nhóm dữ liệu này phải được kiểm thử riêng?

| Nhóm dữ liệu | Rủi ro thường gặp | Điều cần chứng minh |
|---|---|---|
| **Rỗng (`N=0`)** | Chia cho 0, lấy phần tử đầu, tạo chunk rỗng, kết quả aggregate mơ hồ | Hàm xác định được kết quả hoặc lỗi theo contract, không truy cập index |
| **Một phần tử (`N=1`)** | Lỗi `start/end`, điều kiện vòng lặp, truy cập láng giềng ngoài biên | Phần tử được xử lý đúng một lần; quy tắc biên rõ |
| **Thưa (`K \ll N`)** | Nhầm giá trị 0 với vắng mặt, duyệt sai mask, mapping ID↔offset sai | Chỉ phần tử hợp lệ được xử lý; thứ tự và danh tính được giữ |
| **Lớn (`N` rất lớn)** | Overflow, memory spike, OOM, trễ GC, chi phí chuyển đổi vượt lợi ích | Dung lượng và thời gian trong ngân sách; kết quả đúng khi chia batch/chunk |

Một bộ test chỉ có những mảng độ dài 10, 100, 1.000 và toàn phần tử active dễ bỏ qua cả bốn nhóm trên. “Test trên dữ liệu lớn” cũng không thay thế “test rỗng”: một thuật toán có thể chạy tốt với một triệu phần tử nhưng lỗi ngay ở `N=0`.

Một điểm dễ nhầm: **N=0** (không có slot) khác **N>0, K=0** (có slot nhưng không slot nào hợp lệ). Một hàng đợi rỗng và một mảng ECS có hàng triệu slot inactive đều tạo kết quả xử lý active rỗng, nhưng có chi phí và ý nghĩa cấu trúc khác nhau.

## 2. Viết hợp đồng trước khi viết test

Giả sử một kernel cần tổng hợp giá trị của các thực thể active. Phải quyết định:

1. **Input shape:** các cột `ids`, `values`, `active` có cùng số slot không?
2. **Thế nào là active:** `active[i] === 1` hay mọi giá trị khác 0 đều được coi là true?
3. **ID có ý nghĩa gì:** chỉ số slot `i` có phải entity ID không?
4. **Giá trị của slot inactive:** có thể chứa NaN, dữ liệu cũ hoặc sentinel không?
5. **Aggregate rỗng:** `sum=0`, `count=0` và `mean=null` hay ném lỗi?
6. **Kết quả có giữ thứ tự:** nén active theo thứ tự slot hay có thể đổi thứ tự?
7. **Mutation:** hàm có sửa dữ liệu nguồn, hoặc trả view chia sẻ backing buffer không?
8. **Giới hạn:** tổng độ dài, số lượng active và bộ nhớ tối đa là bao nhiêu?
9. **Độ chính xác:** dùng binary64, float32, số nguyên an toàn hay decimal?
10. **Lỗi:** mask sai, cột lệch chiều dài, ID trùng hoặc giá trị active không hữu hạn xử lý ra sao?

Đây là một **hợp đồng mẫu**, không phải quy định chung cho mọi ứng dụng. Bài học sẽ chọn những quyết định trên để viết code và test tự nhất quán. Nếu sản phẩm có hợp đồng khác, test phải phản ánh sản phẩm, không buộc code “vượt qua test” bằng cách thay đổi dữ liệu một cách tùy tiện.

### Trách nhiệm của test

```mermaid
flowchart TD
    A["Viết hợp đồng và miền dữ liệu hợp lệ"] --> B["Xây bản tham chiếu đơn giản"]
    B --> C["Test biên: N=0, N=1, K=0, K=1"]
    C --> D["Test sparse: mask, zero, hole, ID"]
    D --> E["Test large: chunk, overflow, memory"]
    E --> F["So sánh tối ưu với oracle + bất biến"]
    F --> G["Benchmark cùng semantics"]
    G --> H["Giám sát và regression tests"]
```

Nếu thay cách lưu trữ từ object sang SoA hoặc thêm SIMD/worker, **hợp đồng đầu ra nên giữ nguyên** trừ khi có quyết định thay đổi được ghi rõ. Khi đó test tham chiếu là công cụ phân biệt lỗi hiệu năng và lỗi ngữ nghĩa.

## 3. Phân biệt các kiểu “rỗng”

Chữ “rỗng” có ít nhất bốn tình huống:

| Tình huống | Ví dụ | Đầu ra thường hợp lý |
|---|---|---|
| Không có slot | `new Float64Array(0)` | Mảng kết quả dài 0 |
| Có slot, không có active | `values.length=500, mask toàn 0` | Active count 0, output đã nén rỗng |
| Có bản ghi nhưng field mang giá trị rỗng | `note=""`, `value=0` | **Không tự coi bản ghi là vắng mặt** |
| Chưa có dữ liệu vì stream chưa hoàn tất | Frame chưa nhận đủ | Chưa công bố kết quả cuối; đợi thêm hoặc báo incomplete |

**Không nên đánh đồng “không có phần tử” và “kết quả trung bình bằng 0”.** Trung bình của tập rỗng không xác định nếu không có quy tắc nghiệp vụ. Một API có thể trả `null` hoặc kiểu `Option`; trả 0 im lặng làm mất khả năng phân biệt “không có dữ liệu” với “giá trị trung bình thực sự bằng 0”.

Ví dụ kiểm thử quy tắc aggregate:

```ts
type Aggregate = Readonly<{
  count: number;
  sum: number;
  mean: number | null;
}>;

function aggregateValues(values: ReadonlyArray<number>): Aggregate {
  let sum = 0;
  for (const value of values) {
    if (!Number.isFinite(value)) {
      throw new Error("Values must be finite");
    }
    sum += value;
    if (!Number.isFinite(sum)) {
      throw new Error("Sum overflowed");
    }
  }
  return {
    count: values.length,
    sum,
    mean: values.length === 0 ? null : sum / values.length
  };
}

console.log(aggregateValues([]));
// { count: 0, sum: 0, mean: null }
console.log(aggregateValues([0]));
// { count: 1, sum: 0, mean: 0 }
```

**Lưu ý về số thực:** phép cộng binary64 có sai số làm tròn; giá trị `sum` có thể khác nhau khi đổi thứ tự reduction, mặc dù bài toán về mặt toán học tương đương. Test các phép tổng nên chọn chính sách so sánh số thực rõ ràng, không tự mặc định bit-for-bit cho mọi phép cộng song song.

## 4. Trường hợp N=0 trong các thuật toán phổ biến

| Thuật toán | Câu hỏi bắt buộc |
|---|---|
| `map` | Trả mảng rỗng hay bỏ qua kết quả? |
| `filter/compaction` | Trả mảng rỗng đúng kiểu, đúng capacity không? |
| `reduce(sum)` | Phần tử trung lập là 0 có được định nghĩa không? |
| `min/max` | Có sentinel an toàn hay phải trả `null/Option`? |
| `average` | Tránh chia 0 và công bố NaN ngoài ý muốn? |
| `prefix sum` | Trả array rỗng hoặc exclusive prefix với phần tử 0? |
| `partition/chunk` | Có sinh task ảo hoặc chia cho 0 không? |
| `sort/search` | Search trả “không thấy” đúng hợp đồng không? |
| `ECS system` | Không có entity match query: system có chạy sạch không? |
| `serialization` | Frame/array độ dài 0 có đúng format hay bị coi là lỗi? |

Ví dụ:

```ts
function minimum(values: ReadonlyArray<number>): number | null {
  if (values.length === 0) return null;
  let best = Number.POSITIVE_INFINITY;
  for (const value of values) {
    if (!Number.isFinite(value)) {
      throw new Error("Non-finite input");
    }
    if (value < best) best = value;
  }
  return best;
}

console.log(minimum([])); // null.
console.log(minimum([0])); // 0.
console.log(minimum([-5])); // -5.
```

Đừng viết `Math.min(...values)` cho một tập lớn chỉ vì test rỗng dễ pass: spread hàng triệu phần tử vào danh sách tham số có thể gặp giới hạn runtime hoặc tốn bộ nhớ. Vòng quét rõ ràng vừa dễ kiểm soát giới hạn vừa dễ mở rộng sang streaming.

## 5. Một phần tử là bài kiểm tra ranh giới mạnh

Với `N=1`, những giả định như “luôn có phần tử thứ hai” bị lộ ngay. Đặc biệt chú ý:

- vòng `for (let i=0; i<n-1; i++)` không chạy: có đúng là phép xử lý mong muốn không?
- khoảng `[start,end)` có `start=0,end=1`, không phải `end=0`;
- tìm láng giềng `i-1`/`i+1` phải dùng quy tắc biên;
- compaction của một phần tử active có output dài 1, inactive có output dài 0;
- min/max của singleton bằng chính giá trị ấy;
- prefix sum của một phần tử phải có định nghĩa inclusive/exclusive rõ;
- batch size lớn hơn N không nên tạo hàng trăm chunk rỗng nếu không cần.

### Ví dụ stencil có chính sách biên xác định

Quy tắc: khi không có láng giềng ở ngoài mảng, dùng chính phần tử biên thay thế.

```ts
function smoothOnce(current: Float64Array): Float64Array {
  const next = new Float64Array(current.length);
  const n = current.length;
  for (let i = 0; i < n; i++) {
    const left = current[i === 0 ? 0 : i - 1];
    const right = current[i === n - 1 ? n - 1 : i + 1];
    next[i] = (left + current[i] + right) / 3;
  }
  return next;
}

console.log(Array.from(smoothOnce(new Float64Array(0)))); // []
console.log(Array.from(smoothOnce(Float64Array.of(9)))); // [9]
console.log(Array.from(smoothOnce(Float64Array.of(3, 6))));
// [4,5]
```

Với singleton, `left=center=right=9`, nên output bằng 9. Với `N=0`, vòng lặp không chạy và output dài 0; không có phép đọc `current[-1]`.

**Cảnh báo:** đây là kernel minh họa, giả định input hữu hạn và không biến đổi trong khi chạy. Nếu đầu vào có NaN hoặc bị worker khác sửa, cần validation/snapshot phù hợp. Không phải mọi thuật toán hàng xóm đều có chính sách “lặp lại biên” như ví dụ; hãy kiểm tra đúng contract của ứng dụng.

## 6. Test ma trận rỗng và singleton bằng Node.js

Những đoạn code kiểm thử TypeScript dưới đây giả định chạy trong môi trường Node hỗ trợ `node:assert/strict`, và các hàm ở các mục được đặt trong **cùng module** hoặc import phù hợp. Các snippet minh họa logic, chưa phải một project test runner dựng sẵn.

```ts
import assert from "node:assert/strict";

assert.deepStrictEqual(aggregateValues([]), {
  count: 0, sum: 0, mean: null
});
assert.deepStrictEqual(aggregateValues([0]), {
  count: 1, sum: 0, mean: 0
});
assert.deepStrictEqual(aggregateValues([-7]), {
  count: 1, sum: -7, mean: -7
});

assert.equal(minimum([]), null);
assert.equal(minimum([15]), 15);

assert.deepStrictEqual(
  smoothOnce(new Float64Array(0)),
  new Float64Array(0)
);
assert.deepStrictEqual(
  smoothOnce(Float64Array.of(-11)),
  Float64Array.of(-11)
);
```

Với test runner như `node:test` hoặc Vitest/Jest, các `assert` có thể được tổ chức thành nhiều case để biết chính xác điều kiện nào fail. Hành vi của hàm là trọng tâm; framework không làm thay việc chọn expected result theo hợp đồng.

## 7. “Dữ liệu thưa” có nhiều cách biểu diễn

**Dữ liệu thưa** (*sparse data*) nghĩa là phần tử có ích chỉ chiếm một phần nhỏ trong một miền chỉ số/khóa lớn; không có nghĩa mọi giá trị nhỏ hoặc bằng 0.

Ví dụ miền gồm 10.000 entity ID nhưng chỉ 37 entity active. Có nhiều cách lưu:

| Biểu diễn | Thế mạnh | Rủi ro/chi phí |
|---|---|---|
| Mảng dense + `activeMask` | Duyệt tuần tự, dễ quét batch | Mất chỗ cho slot inactive |
| `Map<ID,Value>` | Không phải giữ slot trống | Overhead hash/entry, locality không đồng đều |
| Các cặp `(index,value)` đã sort | Chỉ lưu phần tử có mặt, thuận lợi sparse traversal | Lookup ngẫu nhiên cần search/index |
| Bitset/bitmap | Biểu diễn cờ active gọn | Cần giải mã bit, xác định tail bits |
| CSR/CSC (ma trận thưa) | Duyệt row/column có cấu trúc | Bất biến offset khó hơn; mutation cấu trúc tốn |
| ECS sparse set | Mapping entity ID ↔ dense component offset | ID/generation, swap-remove và stale index |

Nếu `K` là số phần tử active và `N` là số slot khả dĩ, mật độ:

\[
\rho=\frac{K}{N},\quad N>0.
\]

Với `N=0`, **không định nghĩa `K/N` như một phép chia số thông thường**; API đo mật độ có thể trả `null` hoặc một giá trị quy ước được document rõ.

Ví dụ: `N=1.000.000, K=100` có mật độ `0,0001` (tức `0,01%`). Nhưng một phần tử **active với value=0** vẫn được tính vào K. Quy tắc “`value !== 0` nghĩa active” là sai nếu 0 là giá trị hợp lệ.

## 8. Phân biệt hole, undefined, null, zero và tombstone

Trong JavaScript, những trạng thái sau có thể khác nhau:

```ts
const holes = new Array<number | undefined>(3);
holes[1] = 0;
holes[2] = undefined;

console.log(0 in holes); // false: hole.
console.log(1 in holes); // true: value=0.
console.log(2 in holes); // true: explicit undefined.
console.log(holes[0]);   // undefined, nhưng không có property tại index 0.
console.log(holes[2]);   // undefined, có property.

const typed = new Float64Array(3);
console.log(Array.from(typed)); // [0,0,0]: zero-initialized.
```

| Khái niệm | Thể hiện | Có phải dữ liệu hợp lệ? |
|---|---|---|
| Hole trong sparse JS array | `!(i in array)` | Tùy schema |
| `undefined` được ghi tường minh | `i in array` và `array[i]===undefined` | Tùy schema |
| `null` | Giá trị tường minh | Tùy schema |
| `0` | Giá trị số hoàn chỉnh | **Có**, nếu số 0 nằm trong miền hợp lệ |
| Inactive mask | `active[i]===0` | Slot tồn tại nhưng không được xử lý |
| Tombstone | Trạng thái đã xóa nhưng cần nhớ lịch sử/version | Không đồng nghĩa slot chưa từng tồn tại |
| `NaN` | Giá trị number không hữu hạn | Có thể là dữ liệu lỗi hoặc sentinel theo contract |

`new Float64Array(3)` tự khởi tạo mọi phần tử thành 0, nên **không thể suy ra phần tử đã được ghi hay chưa** chỉ từ giá trị. Nếu hệ thống muốn phân biệt slot chưa có dữ liệu, nên có `validMask`/`activeMask`, số lượng thực sự đã ghi, hoặc cấu trúc biểu diễn presence rõ ràng.

**Lưu ý:** `Array.prototype.map` có thể bỏ qua holes, trong khi một số phép duyệt khác coi holes như `undefined`. Đổi thuật toán hoặc chuyển qua `Array.from` có thể đổi semantics. Test cần phân biệt miền dữ liệu “sparse array có holes” với “dense array chứa undefined”.

## 9. Mô hình SoA kiểm thử xuyên suốt: ID, giá trị và mask

Ta chọn ba cột có cùng độ dài:

```text
index:       0    1    2    3    4
ids:        42   10   99  101  120
values:    4.0   NaN  -3.0 0.0  8.0
active:      1    0    1    1    0

Phần tử active: 42→4, 99→-3, 101→0
Kết quả nén ổn định:
  ids      = [42,99,101]
  values   = [4,-3,0]
```

`NaN` ở slot 1 là **dữ liệu không hợp lệ để tính**, nhưng vì mask ghi slot đó inactive và contract không đọc giá trị inactive, ví dụ này **cho phép bỏ qua** nó. Đây là quyết định quan trọng: nếu tính checksum trên **toàn bộ storage** hoặc serialize cả slot inactive, NaN còn phải được xử lý theo contract riêng.

```ts
type Slots = Readonly<{
  ids: Int32Array;
  values: Float64Array;
  active: Uint8Array;
}>;

function validateSlots(input: Slots): void {
  const n = input.ids.length;
  if (input.values.length !== n || input.active.length !== n) {
    throw new Error("All columns must have equal length");
  }
  const activeIds = new Set<number>();
  for (let i = 0; i < n; i++) {
    const mask = input.active[i];
    if (mask !== 0 && mask !== 1) {
      throw new Error("active mask must be 0 or 1");
    }
    if (mask === 0) continue; // Không đọc value inactive.

    const id = input.ids[i];
    if (id < 0 || activeIds.has(id)) {
      throw new Error("Active IDs must be unique and nonnegative");
    }
    activeIds.add(id);
    if (!Number.isFinite(input.values[i])) {
      throw new Error("Active value must be finite");
    }
  }
}
```

**Bất biến SoA:** slot `i` trên các cột tương ứng với cùng một thực thể. `ids[i]` là định danh logic, `i` chỉ là offset lưu trữ hiện tại. Cách dùng `Set` trong validator giữ code dễ hiểu nhưng tốn bộ nhớ `O(K)` cho các ID active; với dữ liệu rất lớn có thể dùng unique constraint, sorted ID hoặc hash partition để kiểm tra ngoài bộ nhớ giới hạn.

## 10. Hàm tổng hợp chỉ đọc phần tử active

Áp dụng hợp đồng: `sum=0`, `count=0` và `mean=null` khi không có active; chỉ đọc giá trị active; input không bị sửa.

```ts
function aggregateActive(input: Slots): Aggregate {
  validateSlots(input);
  let count = 0;
  let sum = 0;
  for (let i = 0; i < input.active.length; i++) {
    if (input.active[i] !== 1) continue;
    sum += input.values[i];
    count++;
    if (!Number.isFinite(sum)) {
      throw new Error("Active sum overflowed");
    }
  }
  return {
    count,
    sum,
    mean: count === 0 ? null : sum / count
  };
}

const exampleSlots: Slots = {
  ids: Int32Array.from([42, 10, 99, 101, 120]),
  values: Float64Array.from([4, NaN, -3, 0, 8]),
  active: Uint8Array.from([1, 0, 1, 1, 0])
};

console.log(aggregateActive(exampleSlots));
// { count: 3, sum: 1, mean: 1/3 (xấp xỉ) }
```

**Một rủi ro khi tối ưu hóa:** nếu kernel thay `if (active[i])` cho `active[i] === 1`, nó có thể chấp nhận mask 2. Vì validator đã từ chối mask ngoài `{0,1}`, hai cách có thể cùng cho output trên **miền input hợp lệ**; nhưng bỏ validation ở đường biên sẽ làm thay đổi semantics. Test phải bao gồm mask sai để tránh biến tối ưu thành lỗi âm thầm.

### Trường hợp biên của tổng hợp active

```ts
const emptySlots: Slots = {
  ids: new Int32Array(0),
  values: new Float64Array(0),
  active: new Uint8Array(0)
};

const noActive: Slots = {
  ids: Int32Array.from([5, 7]),
  values: Float64Array.from([NaN, Infinity]),
  active: Uint8Array.from([0, 0])
};

const oneActiveZero: Slots = {
  ids: Int32Array.of(77),
  values: Float64Array.of(0),
  active: Uint8Array.of(1)
};

assert.deepStrictEqual(aggregateActive(emptySlots), {
  count: 0, sum: 0, mean: null
});
assert.deepStrictEqual(aggregateActive(noActive), {
  count: 0, sum: 0, mean: null
});
assert.deepStrictEqual(aggregateActive(oneActiveZero), {
  count: 1, sum: 0, mean: 0
});

assert.throws(() => aggregateActive({
  ids: Int32Array.of(1),
  values: Float64Array.of(5),
  active: Uint8Array.of(2)
}));
assert.throws(() => aggregateActive({
  ids: Int32Array.of(1),
  values: new Float64Array(0),
  active: Uint8Array.of(1)
}));
```

Một test như `noActive` giúp phát hiện code **lỡ đọc giá trị inactive**: nếu thay hàm bằng `values.reduce(...)`, có thể nhận NaN dù không có phần tử active nào.

## 11. Stable compaction: đầu ra rỗng, singleton và sparse

Compaction là phép **nén phần tử hợp lệ** vào vùng kết quả liên tiếp. Với DOP/DOD, stable compaction có hợp đồng:

- Chỉ giữ những slot có `active[i] === 1`.
- Các cột output cùng độ dài `K`.
- Thứ tự các phần tử active trong output **giống thứ tự slot trong input**.
- Giá trị và ID không bị đổi.
- Không sửa input và không lộ view trỏ vào input.

Một implementation hai lượt dễ kiểm chứng:

```ts
type Packed = Readonly<{
  ids: Int32Array;
  values: Float64Array;
}>;

function compactActive(input: Slots): Packed {
  validateSlots(input);
  let count = 0;
  for (let i = 0; i < input.active.length; i++) {
    if (input.active[i] === 1) count++;
  }

  const result: Packed = {
    ids: new Int32Array(count),
    values: new Float64Array(count)
  };
  let write = 0;
  for (let read = 0; read < input.active.length; read++) {
    if (input.active[read] !== 1) continue;
    result.ids[write] = input.ids[read];
    result.values[write] = input.values[read];
    write++;
  }
  if (write !== count) {
    throw new Error("Compaction count mismatch");
  }
  return result;
}
```

Implementation này có thời gian `O(N)` và dùng bộ nhớ output `O(K)` (ngoài tập ID kiểm tra `O(K)` ở validator). Với `K=0`, cả hai output có độ dài 0; với `K=1`, output chỉ có phần tử được chọn, bất kể nó nằm đầu, giữa hay cuối input.

### Các kiểm thử điển hình

```ts
assert.deepStrictEqual(compactActive(emptySlots), {
  ids: new Int32Array(0),
  values: new Float64Array(0)
});
assert.deepStrictEqual(compactActive(noActive), {
  ids: new Int32Array(0),
  values: new Float64Array(0)
});
assert.deepStrictEqual(compactActive(oneActiveZero), {
  ids: Int32Array.of(77),
  values: Float64Array.of(0)
});
assert.deepStrictEqual(compactActive(exampleSlots), {
  ids: Int32Array.from([42, 99, 101]),
  values: Float64Array.from([4, -3, 0])
});

// Phần tử duy nhất active nằm cuối input.
assert.deepStrictEqual(compactActive({
  ids: Int32Array.from([1, 2, 3]),
  values: Float64Array.from([9, 8, 7]),
  active: Uint8Array.from([0, 0, 1])
}), {
  ids: Int32Array.of(3),
  values: Float64Array.of(7)
});
```

**Đừng lấy `ids[0]` làm đại diện cho “có dữ liệu”**: ID 0 có thể hợp lệ theo hệ thống khác. Tính presence phải được quyết định bằng mask hoặc độ dài có nghĩa, không phải giá trị tình cờ.

## 12. Oracle tham chiếu độc lập với kernel tối ưu

Nếu test viết expected result bằng cách gọi lại chính `compactActive`, lỗi của thuật toán sẽ xuất hiện trong cả “actual” và “expected”, khiến test vô nghĩa. Một oracle **độc lập về cấu trúc** giúp bắt lỗi.

Ví dụ xây dữ liệu tham chiếu bằng các object có tên trường và `Array` thông thường:

```ts
type Row = Readonly<{ id: number; value: number }>;

function referencePacked(input: Slots): Row[] {
  // Oracle chỉ dùng cho test trong miền input hợp lệ.
  const rows: Row[] = [];
  for (let i = 0; i < input.active.length; i++) {
    if (input.active[i] === 1) {
      rows.push({
        id: input.ids[i],
        value: input.values[i]
      });
    }
  }
  return rows;
}

function unpackPacked(packed: Packed): Row[] {
  assert.equal(packed.ids.length, packed.values.length);
  const rows: Row[] = [];
  for (let i = 0; i < packed.ids.length; i++) {
    rows.push({ id: packed.ids[i], value: packed.values[i] });
  }
  return rows;
}

assert.deepStrictEqual(
  unpackPacked(compactActive(exampleSlots)),
  referencePacked(exampleSlots)
);
```

Oracle vẫn dùng **đúng định nghĩa active của hợp đồng**, nhưng có cấu trúc điều khiển và biểu diễn kết quả khác. Điều này giúp phát hiện lỗi offset/chiều dài trong implementation SoA. Khi có yêu cầu ngữ nghĩa phức tạp, oracle có thể do chuyên gia miền xác định hoặc đến từ một implementation khác (Java, SQL, golden fixtures) để tránh **hai đường cùng mắc một lỗi**.

## 13. Ma trận test cho dữ liệu thưa

Mật độ `K/N` chỉ là **một** trục. Phân bố vị trí active cũng rất quan trọng:

| Trường hợp | Input mask minh họa | Lỗi dễ lộ |
|---|---|---|
| Tất cả inactive | `000000` | Kernel vẫn đọc slot vô hiệu |
| Tất cả active | `111111` | Count sai, copy thừa/mất |
| Chỉ active đầu | `100000` | Không giữ phần tử đầu |
| Chỉ active cuối | `000001` | Off-by-one tại tail |
| Xen kẽ | `101010` | Sai read/write pointer |
| Một cụm ở giữa | `001110` | Quản lý offset sai |
| Hai cụm xa nhau | `11000011` | Bộ lọc dừng sớm |
| Active có value 0 | `101` với middle/last bằng 0 | Nhầm giá trị 0 thành absent |
| Inactive có NaN/sentinel | `010` với inactive NaN | Đọc dữ liệu không thuộc contract |
| ID thưa và không liên tiếp | `ids=[4,1000,99]` | Nhầm ID với index |

**Không chỉ test tỷ lệ 1% active** rồi coi đã đủ. Một phân bố có 1% active dồn vào đầu mảng có đặc điểm khác nhiều cụm nằm rải đều, cả về tính đúng của compaction lẫn branch prediction/cache. Mỗi workload cần chọn phân bố đại diện và các trường hợp biên có chủ đích.

## 14. Sinh dữ liệu ngẫu nhiên có thể tái lập

Property-based testing nên có **seed**, để khi fail CI có thể tái tạo. Mã dưới đây tạo dữ liệu hợp lệ với `N` nhỏ/vừa và nhiều mật độ:

```ts
function seededRandom(seedValue: number): () => number {
  let seed = seedValue >>> 0;
  return () => {
    seed ^= seed << 13;
    seed ^= seed >>> 17;
    seed ^= seed << 5;
    return (seed >>> 0) / 0x1_0000_0000;
  };
}

function generateSlots(
  n: number,
  density: number,
  seed: number
): Slots {
  if (!Number.isSafeInteger(n) || n < 0 ||
      !Number.isFinite(density) ||
      density < 0 || density > 1) {
    throw new Error("Invalid generator arguments");
  }
  const next = seededRandom(seed);
  const ids = new Int32Array(n);
  const values = new Float64Array(n);
  const active = new Uint8Array(n);

  for (let i = 0; i < n; i++) {
    ids[i] = i; // Unique within Int32 range of this small test.
    active[i] = next() < density ? 1 : 0;
    values[i] = active[i] === 1
      ? Math.trunc(next() * 2001) - 1000
      : Number.NaN;
  }
  return { ids, values, active };
}

for (const n of [0, 1, 2, 3, 31, 32, 33, 257]) {
  for (const density of [0, 0.01, 0.5, 0.99, 1]) {
    for (const seed of [1, 7, 12345]) {
      const input = generateSlots(n, density, seed);
      const actual = compactActive(input);
      assert.deepStrictEqual(
        unpackPacked(actual),
        referencePacked(input)
      );
      const aggregate = aggregateActive(input);
      assert.equal(aggregate.count, actual.ids.length);
      // Oracle dùng các giá trị nguyên nhỏ: phép tổng chính xác.
      const oracleSum = referencePacked(input)
        .reduce((sum, row) => sum + row.value, 0);
      assert.equal(aggregate.sum, oracleSum);
    }
  }
}
```

**Giới hạn của phép sinh:** đây không phải thư viện property-based hoàn chỉnh và không tự shrink input gây lỗi. Mã chỉ sinh ID trong miền nhỏ để không tràn `Int32Array`; nếu muốn kiểm thử ID 64-bit hoặc ID dạng string cần một mô hình khác. Kiểm thử theo seed không thay các case thủ công như active chỉ ở index cuối, mask không hợp lệ hoặc row mang ID duplicate.

## 15. Metamorphic tests: những biến đổi có hệ quả tiên đoán được

Khi khó viết expected output cho tất cả dữ liệu lớn, có thể kiểm tra **quan hệ giữa hai lần chạy**:

1. Thêm một slot inactive vào cuối không đổi danh sách active và tổng.
2. Đổi giá trị của slot inactive không đổi output.
3. Chuyển một slot từ inactive sang active tăng `count` đúng một và thêm phần tử theo vị trí slot.
4. Giữ nguyên active rows nhưng đổi ID active thì value output giữ nguyên, ID output đổi tương ứng.
5. Chia dữ liệu thành các chunk và ghép stable compaction theo thứ tự chunk phải bằng compaction toàn bộ.
6. Một bước xử lý độc lập theo phần tử phải cho cùng kết quả khi thay kích thước batch/chunk.

Ví dụ với slot inactive có giá trị cũ khác nhau:

```ts
const first: Slots = {
  ids: Int32Array.from([10, 20, 30]),
  values: Float64Array.from([1, NaN, 3]),
  active: Uint8Array.from([1, 0, 1])
};
const second: Slots = {
  ids: Int32Array.from([10, 20, 30]),
  values: Float64Array.from([1, Infinity, 3]),
  active: Uint8Array.from([1, 0, 1])
};
assert.deepStrictEqual(compactActive(first), compactActive(second));
assert.deepStrictEqual(aggregateActive(first), aggregateActive(second));
```

Điều này đúng **vì hợp đồng đã quy định không đọc inactive values**. Nếu mục tiêu là snapshot binary bảo toàn tất cả byte — kể cả slot inactive — đây không còn là một phép biến đổi tương đương. Metamorphic relation phải xuất phát từ contract, không phải chọn vì test dễ viết.

## 16. Dữ liệu lớn: kiểm thử đúng trước khi cấp phát

Với dữ liệu lớn, ta cần tách hai câu hỏi:

1. **Thuật toán có đúng với chỉ số/độ dài lớn và những phân bố hiếm gặp không?**
2. **Triển khai có chạy trong giới hạn thời gian và bộ nhớ của hệ thống không?**

Hai câu hỏi cần **hai loại test**. Không nên cố tạo một `Float64Array` hàng chục GiB trong unit test chỉ để xem hàm chia partition có xử lý được một số N lớn hay không. Ngược lại, một nguồn dữ liệu ảo chỉ mô phỏng độ dài **không thể chứng minh** chương trình thật dùng bộ nhớ đúng khi cấp các buffer lớn.

| Loại test | Cách tiếp cận | Chứng minh được điều gì |
|---|---|---|
| Unit test biên độ dài | Truyền N lớn vào phép tính chỉ số, không tạo mảng | Không overflow/sai khoảng trong logic metadata |
| Unit test oracle nhỏ | N trong vài trăm/phần nghìn | Kết quả chi tiết, thứ tự, loại bỏ/hợp nhất đúng |
| Test streaming trung bình | N hàng trăm nghìn hoặc vài triệu, nguồn sinh theo chỉ số | Logic xử lý theo chunk, không phụ thuộc toàn bộ dữ liệu ở RAM |
| Integration test thực | File/DB/buffer thật trong ngân sách | I/O, allocation, GC, schema, backpressure |
| Performance/stress test | Tăng N, density, chunk size và worker count | Latency/throughput/RSS và giới hạn tài nguyên |

**N rất lớn không đồng nghĩa K rất lớn.** Một miền 2 tỷ ID với 100 bản ghi active không nên bắt buộc phải cấp 2 tỷ phần tử chỉ để test cấu trúc sparse. Cách biểu diễn và kiểu test phải phù hợp với mật độ và câu hỏi cần trả lời.

## 17. Nguồn dữ liệu ảo để kiểm tra thuật toán theo chunk

Thay vì tạo mảng khổng lồ, ta biểu diễn **nguồn chỉ đọc được truy cập theo chỉ số**:

```ts
type VirtualSource = Readonly<{
  length: number;
  isActive(index: number): boolean;
  valueAt(index: number): number;
}>;

function everyFifth(n: number): VirtualSource {
  if (!Number.isSafeInteger(n) || n < 0) {
    throw new Error("Invalid virtual length");
  }
  return {
    length: n,
    isActive: (i) => i % 5 === 0,
    valueAt: (i) => (i % 11) - 5
  };
}

function foldVirtual(
  source: VirtualSource,
  chunkSize: number
): { count: number; sum: number } {
  if (!Number.isSafeInteger(source.length) ||
      source.length < 0 ||
      !Number.isSafeInteger(chunkSize) ||
      chunkSize <= 0) {
    throw new Error("Invalid source length or chunk size");
  }

  let count = 0;
  let sum = 0;
  for (let start = 0; start < source.length;) {
    // Dùng length-start để tránh cộng vượt miền số nguyên an toàn.
    const take = Math.min(chunkSize, source.length - start);
    const end = start + take;
    for (let i = start; i < end; i++) {
      if (!source.isActive(i)) continue;
      const value = source.valueAt(i);
      if (!Number.isFinite(value)) {
        throw new Error("Active source value must be finite");
      }
      sum += value;
      count++;
      if (!Number.isFinite(sum)) {
        throw new Error("Virtual sum overflowed");
      }
    }
    start = end;
  }
  return { count, sum };
}
```

Mô hình này lưu **O(1) bộ nhớ cho phép quét**, không tạo mảng theo `source.length`. Nó tách **logical length** khỏi **storage capacity**, một ý tưởng quan trọng trong DOP. Dù vậy, thời gian vẫn `O(N)`: nhập `N=10^{12}` sẽ khiến vòng lặp chạy cực lâu, không phải một phép test unit hợp lý.

### Test tính bất biến khi đổi chunk size

```ts
for (const n of [0, 1, 2, 5, 6, 31, 32, 33, 1_001]) {
  const source = everyFifth(n);
  const expected = foldVirtual(source, 1);
  for (const size of [2, 3, 7, 64, 1_024]) {
    assert.deepStrictEqual(
      foldVirtual(source, size),
      expected
    );
  }
  // Các index active: 0,5,10,... < n.
  assert.equal(expected.count, Math.ceil(n / 5));
}

const largeVirtual = everyFifth(1_000_001);
const a = foldVirtual(largeVirtual, 1_024);
const b = foldVirtual(largeVirtual, 65_536);
assert.deepStrictEqual(a, b);
assert.equal(a.count, 200_001);

assert.throws(() => foldVirtual(everyFifth(10), 0));
assert.throws(() => everyFifth(Number.MAX_SAFE_INTEGER + 1));
```

Ở đây các `valueAt` trả về số nguyên nhỏ, tổng không vượt miền biểu diễn chính xác trong những test đã chọn, nên so sánh `sum` trực tiếp là phù hợp. **Không suy rộng** rằng reduction số thực tùy ý theo nhiều chunk luôn cho cùng bit; nếu mỗi chunk có subtotal riêng và ghép khác thứ tự, cần dung sai hoặc quy tắc reduction xác định.

## 18. Partition theo khoảng: kiểm tra bằng số học trước khi cấp bitmap

Một hàm chia khoảng `[start,end)` phải bảo đảm:

\[
[0,N)=\bigcup_j[start_j,end_j)
\]

và các khoảng không chồng lấn, không bỏ sót phần tử. Với `N=0`, kết quả có thể là **danh sách partition rỗng**. Với `N=1`, một partition `[0,1)` là đủ dù yêu cầu 64 worker.

```ts
type Range = Readonly<{
  workerId: number;
  start: number;
  end: number;
}>;

function partitionRanges(
  total: number,
  requestedWorkers: number
): Range[] {
  if (!Number.isSafeInteger(total) || total < 0 ||
      !Number.isSafeInteger(requestedWorkers) ||
      requestedWorkers <= 0) {
    throw new Error("Invalid partition arguments");
  }
  if (total === 0) return [];

  const count = Math.min(total, requestedWorkers);
  const quotient = Math.floor(total / count);
  const remainder = total % count;
  const ranges: Range[] = [];
  let cursor = 0;

  for (let workerId = 0; workerId < count; workerId++) {
    const size = quotient + (workerId < remainder ? 1 : 0);
    const end = cursor + size;
    ranges.push({ workerId, start: cursor, end });
    cursor = end;
  }
  return ranges;
}

function verifyRangeCover(total: number, ranges: ReadonlyArray<Range>) {
  if (!Number.isSafeInteger(total) || total < 0) {
    throw new Error("Invalid total");
  }
  let expectedStart = 0;
  for (let i = 0; i < ranges.length; i++) {
    const part = ranges[i];
    if (part.workerId !== i ||
        !Number.isSafeInteger(part.start) ||
        !Number.isSafeInteger(part.end) ||
        part.start !== expectedStart ||
        part.end <= part.start ||
        part.end > total) {
      throw new Error("Gap, overlap or invalid partition");
    }
    expectedStart = part.end;
  }
  if (expectedStart !== total) {
    throw new Error("Partitions do not cover the source");
  }
}
```

**Ưu điểm của kiểm tra theo khoảng:** chỉ duyệt **số partition**, không cần tạo `Uint8Array(N)` để đánh dấu phần tử đã xử lý. Có thể dùng test này cho N lớn hơn giới hạn dung lượng của một typed array thực tế.

```ts
for (const n of [0, 1, 2, 3, 31, 32, 33, 1000]) {
  for (const workers of [1, 2, 3, 8, 64]) {
    verifyRangeCover(n, partitionRanges(n, workers));
  }
}

// Chỉ kiểm tra metadata, KHÔNG cấp mảng hơn 4 tỷ phần tử.
const hugeLength = 2 ** 32 + 17;
const hugeRanges = partitionRanges(hugeLength, 8);
verifyRangeCover(hugeLength, hugeRanges);

assert.deepStrictEqual(partitionRanges(0, 4), []);
assert.deepStrictEqual(partitionRanges(1, 4), [
  { workerId: 0, start: 0, end: 1 }
]);
assert.throws(() => partitionRanges(8, 0));
assert.throws(() => partitionRanges(-1, 4));
```

**Điều chưa được chứng minh:** `verifyRangeCover` chỉ xác nhận **kế hoạch phân vùng**. Nó không thể bảo đảm một worker thật không ghi ngoài vùng được giao, không viết lại phần tử hai lần hoặc không bỏ dở task. Với code chạy song song cần thêm instrumentation, barrier và đối soát output.

## 19. Lỗi lớn về chỉ số: safe integer, bitwise và offset

Trong JavaScript, `number` biểu diễn chính xác số nguyên trong miền:

\[
-(2^{53}-1)\le n\le 2^{53}-1.
\]

Một số lỗi chỉ xuất hiện khi N lớn:

- Dùng `n | 0` để “ép về số nguyên” làm chuyển sang **signed 32-bit**, có thể thành số âm.
- Dùng `index << 2` để tính byte offset cũng chịu phép toán bitwise 32-bit.
- Dùng `count * stride` mà không kiểm tra safe integer/giới hạn cấp phát.
- Cộng `start + chunkSize` gần `Number.MAX_SAFE_INTEGER` có thể mất chính xác.
- Giả định `TypedArray.length` có thể lên tới mọi giá trị safe integer: giới hạn thực tế còn phụ thuộc runtime, vùng nhớ và tài nguyên hệ thống.
- Chuyển ID từ 64-bit database vào `Int32Array` làm cắt/tràn; trong test nhỏ có thể chưa phát hiện.

```ts
const largeIndex = 2 ** 32 + 3;
console.log(largeIndex | 0); // 3, không còn là 4294967299.

function byteCount(
  elements: number,
  stride: number,
  maxAllowedBytes: number
): number {
  if (!Number.isSafeInteger(elements) || elements < 0 ||
      !Number.isSafeInteger(stride) || stride <= 0 ||
      !Number.isSafeInteger(maxAllowedBytes) ||
      maxAllowedBytes < 0) {
    throw new Error("Invalid size arguments");
  }
  const total = elements * stride;
  if (!Number.isSafeInteger(total) ||
      total > maxAllowedBytes) {
    throw new Error("Size exceeds supported budget");
  }
  return total;
}

assert.equal(byteCount(0, 8, 1_000_000), 0);
assert.equal(byteCount(1, 8, 1_000_000), 8);
assert.equal(byteCount(125_000, 8, 1_000_000), 1_000_000);
assert.throws(() => byteCount(125_001, 8, 1_000_000));
assert.throws(() => byteCount(
  Number.MAX_SAFE_INTEGER, 8, Number.MAX_SAFE_INTEGER
));
```

**Lưu ý:** ngay cả khi `byteCount` trả một số hợp lệ, allocator vẫn có thể từ chối vì RAM, giới hạn đối tượng, fragmentation hoặc cấu hình runtime. **Kiểm tra số học là điều kiện cần, không phải cam kết cấp phát thành công**.

## 20. Prefix sum và số lượng phần tử hợp lệ ở quy mô lớn

Stable compaction song song thường cần:

1. Mỗi chunk đếm số phần tử active `count_j`.
2. Tính **exclusive prefix sum** để biết offset output của mỗi chunk.
3. Mỗi worker ghi phần tử của chunk vào dải output không chồng lấn.
4. Chỉ công bố output sau khi tất cả scatter hoàn thành.

```text
chunkCounts:  [3, 0, 2, 1]
offsets:      [0, 3, 3, 5]
totalActive:   6

Chunk 0: ghi [0,3)
Chunk 1: ghi [3,3)  (rỗng)
Chunk 2: ghi [3,5)
Chunk 3: ghi [5,6)
```

### Hàm prefix test được ngay cả khi có chunk rỗng

```ts
type PrefixPlan = Readonly<{
  offsets: number[];
  totalActive: number;
}>;

function planCompaction(counts: ReadonlyArray<number>): PrefixPlan {
  const offsets: number[] = [];
  let cursor = 0;
  for (const count of counts) {
    if (!Number.isSafeInteger(count) || count < 0) {
      throw new Error("Invalid active count");
    }
    offsets.push(cursor);
    if (count > Number.MAX_SAFE_INTEGER - cursor) {
      throw new Error("Prefix count exceeds safe integer range");
    }
    cursor += count;
  }
  return { offsets, totalActive: cursor };
}

assert.deepStrictEqual(planCompaction([]), {
  offsets: [], totalActive: 0
});
assert.deepStrictEqual(planCompaction([0]), {
  offsets: [0], totalActive: 0
});
assert.deepStrictEqual(planCompaction([1]), {
  offsets: [0], totalActive: 1
});
assert.deepStrictEqual(planCompaction([3, 0, 2, 1]), {
  offsets: [0, 3, 3, 5], totalActive: 6
});
assert.throws(() => planCompaction([-1]));
assert.throws(() =>
  planCompaction([Number.MAX_SAFE_INTEGER, 1])
);
```

Những test này bắt lỗi **bỏ qua chunk rỗng nhưng vẫn làm lệch offset** hoặc tính total bằng signed 32-bit. Với một output typed array thật, còn phải kiểm tra `totalActive` có thể cấp phát theo budget. Việc prefix đúng trên metadata không chứng minh memory allocator có thể tạo output lớn tương ứng.

### Bất biến của scatter

Với `offset_j` và `count_j`:

\[
[offset_j, offset_j+count_j)
\]

phải không chồng lấn và hợp lại thành `[0,totalActive)`. Nếu scatter chỉ đọc snapshot input và mỗi worker ghi đúng dải được giao, không cần một global atomic counter cho từng phần tử. **Barrier trước khi prefix** và **barrier sau scatter** là điều kiện quan trọng để output hoàn chỉnh.

## 21. Bitset và những ca biên ở ranh giới 32 bit

Khi chỉ cần lưu trạng thái active/inactive, bitmap có thể giảm bộ nhớ so với `Uint8Array`: lý thuyết **1 bit/slot** thay vì 1 byte/slot. Nhưng nó tạo thêm test biên quanh mỗi word 32-bit:

```text
N=0    → 0 word
N=1    → 1 word, chỉ bit 0 có nghĩa
N=31   → 1 word
N=32   → 1 word, bit 31 có nghĩa
N=33   → 2 word, bit 0 của word thứ hai có nghĩa
```

```ts
function packMask(mask: Uint8Array): Uint32Array {
  const words = new Uint32Array(Math.ceil(mask.length / 32));
  for (let i = 0; i < mask.length; i++) {
    if (mask[i] !== 0 && mask[i] !== 1) {
      throw new Error("Mask must be 0 or 1");
    }
    if (mask[i] === 1) {
      words[Math.floor(i / 32)] |= 1 << (i % 32);
    }
  }
  return words;
}

function unpackMask(
  words: Uint32Array,
  logicalLength: number
): Uint8Array {
  if (!Number.isSafeInteger(logicalLength) ||
      logicalLength < 0 ||
      logicalLength > 1_000_000 || // Ngân sách demo; tăng có kiểm soát.
      words.length !== Math.ceil(logicalLength / 32)) {
    throw new Error("Invalid bitmap length");
  }
  const out = new Uint8Array(logicalLength);
  for (let i = 0; i < logicalLength; i++) {
    out[i] = (words[Math.floor(i / 32)] >>> (i % 32)) & 1;
  }
  return out;
}

for (const n of [0, 1, 2, 31, 32, 33, 63, 64, 65, 129]) {
  const mask = new Uint8Array(n);
  for (let i = 0; i < n; i++) {
    mask[i] = i % 3 === 0 ? 1 : 0;
  }
  if (n > 0) mask[n - 1] = 1; // Bit cuối có ý nghĩa.
  if (n > 31) mask[31] = 1;  // Bit cao của word đầu.
  assert.deepStrictEqual(unpackMask(packMask(mask), n), mask);
}
```

Trong JavaScript, toán tử `<<`/`>>>` làm việc với toán hạng 32-bit. `1 << 31` có biểu diễn signed âm ở bước tính, nhưng khi lưu vào `Uint32Array` bit pattern được giữ; thao tác `>>>` ở decoder trả lại bit cần kiểm tra.

**Tail bits:** những bit ngoài `logicalLength` trong word cuối không phải slot hợp lệ. Code trên khởi tạo buffer bằng 0 và chỉ set bit hợp lệ. Nếu nhận bitmap từ bên ngoài, schema phải quyết định **từ chối tail bits khác 0 hay bỏ qua**, không để chúng bị đếm như entity đang tồn tại. Test nên thao tác trực tiếp các bit tail để bảo đảm policy được thực thi.

## 22. Dữ liệu thưa trong ECS: entity ID không phải offset

Một ECS có thể dùng:

```text
Entity ID:    7     42     9001
Dense index:  0      1        2
Position:     x7    x42      x9001
```

Nếu code dùng `position[entityId]`, nó sẽ sai khi ID lớn hoặc thưa. Mapping `entityId → dense index` phải được cập nhật khi thêm/xóa entity, đặc biệt với thao tác **swap-and-remove**.

### Một kiểm thử nhỏ bắt lỗi stale offset

```ts
type DenseEntity = Readonly<{ id: number; value: number }>;

function removeBySwap(
  rows: DenseEntity[],
  removeIndex: number
): void {
  if (!Number.isInteger(removeIndex) ||
      removeIndex < 0 || removeIndex >= rows.length) {
    throw new Error("Invalid remove index");
  }
  const lastIndex = rows.length - 1;
  rows[removeIndex] = rows[lastIndex];
  rows.pop();
}

const entities: DenseEntity[] = [
  { id: 7, value: 10 },
  { id: 42, value: 20 },
  { id: 9001, value: 30 }
];

removeBySwap(entities, 1);
assert.deepStrictEqual(entities, [
  { id: 7, value: 10 },
  { id: 9001, value: 30 }
]);
assert.equal(entities[1].id, 9001);
```

Sau thao tác, **dense index 1 không còn là entity 42**. Một reference cũ chứa `index=1` sẽ trỏ tới entity 9001. Trong ECS thật, cần cập nhật map ID→index, kiểm tra generation của entity handle và ngăn reader còn giữ stale query view qua structural-change barrier.

### Ma trận ECS nên có

| Trạng thái | Kỳ vọng |
|---|---|
| Không entity match query | Output rỗng, không đọc chunk rác |
| Một entity match | Xử lý đúng một lần |
| ID rất lớn nhưng chỉ vài component | Lookup theo ID không cấp mảng theo max ID ngoài ý muốn |
| Slot inactive còn dữ liệu cũ | System bỏ qua theo mask/query |
| Xóa entity đầu/giữa/cuối | Swap-remove và mapping nhất quán |
| Component sparse không có ở một entity | Không đọc default như thể component tồn tại |
| Entity ID reuse | Handle cũ bị phát hiện theo generation |
| Archetype chuyển chunk | ID giữ đúng, offset/query version được cập nhật |
| Parallel query | Các chunk/partition ghi độc lập và có barrier |

Một test chỉ so **số component** mà không so **ID và quan hệ** dễ bỏ sót dữ liệu “đúng số lượng nhưng gắn nhầm entity”.

## 23. Snapshot, aliasing và buffer reuse khi test

Một output trông đúng ngay sau khi tính nhưng bị thay đổi ở bước kế tiếp có thể là lỗi lifetime. Ví dụ `subarray` chỉ tạo view, không copy:

```ts
const input = Float64Array.from([10, 20, 30, 40]);
const view = input.subarray(1, 3);
const snapshot = input.slice(1, 3);

input[1] = 99;
assert.equal(view[0], 99);      // Cùng backing buffer.
assert.equal(snapshot[0], 20);  // Bản sao độc lập.
```

Trong compaction mẫu, output được cấp bằng `new Int32Array(K)` và `new Float64Array(K)` nên không chia sẻ input:

```ts
const source: Slots = {
  ids: Int32Array.from([1, 2]),
  values: Float64Array.from([10, 20]),
  active: Uint8Array.from([1, 0])
};
const packed = compactActive(source);
source.values[0] = 999;
assert.equal(packed.values[0], 10);
```

Khi tối ưu để trả **view zero-copy**, hợp đồng khác hẳn: caller không được giữ view sau khi producer trả buffer vào pool, ghi frame kế tiếp hoặc swap double buffer. Test phải kéo dài vòng đời consumer và thử producer tái sử dụng buffer sớm. Nếu có nhiều worker, chưa thể khẳng định an toàn chỉ vì mỗi worker ghi index khác nhau; còn cần memory ordering và barrier khi công bố kết quả.

**`Readonly` trong TypeScript không đóng băng typed array ở runtime.** Với dữ liệu đang được chia sẻ, test cần kiểm tra quy tắc ownership thực tế, không chỉ khai báo type.

## 24. Kiểm tra partition thực thi không bỏ sót hoặc ghi trùng

Hàm kiểm tra khoảng ở mục 18 chỉ kiểm tra kế hoạch. Trong test với N vừa phải, ta có thể gắn **visitation bitmap** để xác nhận mỗi slot được xử lý đúng một lần:

```ts
function assertExactlyOnce(
  n: number,
  ranges: ReadonlyArray<Range>
): void {
  // Chỉ dùng với N nhỏ/vừa trong test; không cấp mảng
  // khổng lồ cho một bài kiểm tra metadata.
  if (!Number.isSafeInteger(n) || n < 0 || n > 1_000_000) {
    throw new Error("Test size exceeds bitmap budget");
  }
  const visits = new Uint8Array(n);
  for (const range of ranges) {
    for (let i = range.start; i < range.end; i++) {
      if (i < 0 || i >= n || visits[i] !== 0) {
        throw new Error("Out-of-range or duplicate visit");
      }
      visits[i] = 1;
    }
  }
  for (let i = 0; i < n; i++) {
    if (visits[i] !== 1) {
      throw new Error("Unvisited slot " + i);
    }
  }
}

for (let n = 0; n <= 300; n++) {
  for (const workers of [1, 2, 3, 4, 8, 16, 64]) {
    assertExactlyOnce(n, partitionRanges(n, workers));
  }
}
```

Với output xử lý song song thật, bạn cần một cách quan sát khác:

- Mỗi task gửi `partitionId`, `start`, `end`, `inputVersion`, `outputDigest` và status.
- Coordinator chặn completion trùng, kết quả của epoch cũ hoặc dải ngoài phạm vi.
- Barrier chỉ mở khi mọi partition **bắt buộc** hoàn tất thành công.
- Có checksum/so sánh theo key để phát hiện giá trị sai, không chỉ đếm số task.
- Nếu một worker chết sau khi ghi một phần, output chưa được commit hoặc có retry idempotent.

Đối với một số kernel, có thể gắn sentinel “chưa ghi” vào output, nhưng **đừng dùng giá trị hợp lệ như 0 hoặc NaN làm sentinel nếu nó có thể xuất hiện bình thường**. Một visitation mask riêng trong test thường rõ ràng hơn.

## 25. Kiểm thử đồng thời và thứ tự pha trên dữ liệu biên

Thêm worker tạo ra các case mới:

| Case | Lỗi có thể phát hiện |
|---|---|
| N=0, P>0 | Đợi barrier có participant không tồn tại, deadlock |
| N=1, P=64 | Tạo 63 task rỗng hoặc ghi chồng một slot |
| K=0 | Phân phối output 0 byte nhưng vẫn cố scatter |
| K=1 ở chunk cuối | Prefix offset sai tại tail |
| Một chunk hoàn thành rất chậm | Pha sau đọc kết quả chưa đủ |
| Một task báo lỗi | `Promise.all` reject nhưng worker khác vẫn còn ghi |
| Task cũ trả về sau retry | Kết quả epoch cũ ghi đè snapshot mới |
| Các partition cùng increment global count | Lost update nếu không có atomic/reduction |
| Structural change ECS giữa pha | Offset được đọc sau khi mapping đổi |
| Consumer giữ view của output cũ | Swap/reuse buffer làm thay đổi snapshot |

### Cùng một thuật toán, nhiều mức độ song song

1. **Tham chiếu tuần tự**: xử lý input bằng code rõ ràng.
2. **Partitioned sequential**: chạy lần lượt các partition, xác minh kết quả bằng tham chiếu.
3. **Parallel actual**: chạy trên worker/thread và chờ barrier; so kết quả với tham chiếu.
4. **Stress lịch chạy**: inject delay, fault, cancellation, retry và kết quả đến sai thứ tự.

Test ở bước 2 không chứng minh bước 3 có memory safety hoặc thứ tự đúng. Tuy nhiên, nếu bước 2 còn sai, không nên chuyển sang bước 3 để tăng độ phức tạp. **Phân tách correctness của phép chia dữ liệu khỏi correctness của scheduler** giúp truy lỗi nhanh hơn.

## 26. Kiểm thử performance theo cả N lẫn density

Hai thuật toán có cùng độ phức tạp O(N) vẫn có chi phí khác khi:

- N nhỏ hoặc lớn;
- K/N gần 0%, 1%, 50% hay 100%;
- các phần tử active tập trung thành một cụm hoặc xen kẽ;
- field được đọc theo AoS hay SoA;
- input/output được cấp mới hoặc lấy từ buffer pool;
- chạy trên một hay nhiều worker;
- phần tử cần nhiều phép tính hoặc chỉ một phép cộng;
- có conversion giữa dense/sparse hoặc serialize output.

### Ma trận benchmark nên lập trước

| N | Mật độ active | Phân bố | Câu hỏi |
|---:|---:|---|---|
| 0 | Không áp dụng | Rỗng | Overhead/semantics của empty path |
| 1 | 0% và 100% | Singleton | Có xử lý ngắn gọn đúng không |
| 32/33 | 0–100% | Biên word 32-bit | Bitmap/tail/loop |
| 1.024 | 1%, 50%, 99% | Ngẫu nhiên và cụm | Overhead branch/copy |
| 100.000 | 0%, 1%, 50%, 100% | Phân bố đại diện | Throughput trung bình |
| 1.000.000 | 0%, 1%, 50%, 100% | Đều và lệch | Băng thông, GC, allocation |
| Lớn hơn | Theo ngân sách máy | Dữ liệu thật | Peak memory, batching, backpressure |

**Không cần chạy mọi ô** trong unit tests. Trường hợp rỗng/singleton là test nhanh trong CI; benchmark/stress lớn thường chạy theo lịch hoặc trên môi trường đại diện, với giới hạn tài nguyên rõ.

### Khung đo đơn giản bằng Node.js

```ts
import { performance } from "node:perf_hooks";

function benchmarkCompaction(
  n: number,
  density: number,
  runs = 30
) {
  if (!Number.isSafeInteger(runs) || runs <= 0) {
    throw new Error("runs must be positive");
  }
  const input = generateSlots(n, density, 20261213);
  const durations: number[] = [];
  let checksum = 0;

  // Warm-up trong phạm vi budget hiện tại.
  for (let k = 0; k < 10; k++) compactActive(input);

  for (let k = 0; k < runs; k++) {
    const start = performance.now();
    const output = compactActive(input);
    durations.push(performance.now() - start);
    checksum += output.ids.length;
    // Không đưa oracle hoặc assert vào khoảng đo.
    assert.deepStrictEqual(
      unpackPacked(output),
      referencePacked(input)
    );
  }

  durations.sort((a, b) => a - b);
  return {
    n,
    density,
    medianMs: durations[Math.floor(durations.length / 2)],
    checksum
  };
}

console.log(benchmarkCompaction(1_024, 0.01));
// Kết quả thời gian phụ thuộc máy và runtime; không đoán số.
```

**Đọc số đo đúng cách:** khung này đo `compactActive` **bao gồm validation, đếm K, cấp output và ghi output**. Nếu mục tiêu là thời gian end-to-end của pipeline, còn phải cộng import/chuyển đổi dữ liệu, chạy kernel tiếp theo và serialize/export. Nên đo riêng `allocation rate`, `process.memoryUsage()`, số lần GC và p95/p99 trên workload đại diện. Việc `assert` sau phép đo vẫn có thể ảnh hưởng GC của vòng tiếp theo; benchmark nghiêm túc nên tách correctness suite và measurement suite hoặc dùng công cụ benchmark phù hợp.

**Đặc biệt với test N=0:** thời gian rất nhỏ dễ bị nhiễu bởi overhead gọi hàm/timer. Đừng kết luận thuật toán nào nhanh hơn chỉ dựa trên vài lần `performance.now()` của một mảng rỗng.

## 27. Bộ nhớ và dữ liệu lớn: tránh test làm OOM không cần thiết

Một số phép toán vô hại với N nhỏ nhưng nhân đôi hoặc nhân ba memory footprint ở N lớn:

```text
Input SoA:
  ids    : N × 4 bytes
  values : N × 8 bytes
  active : N × 1 byte
  → Payload lý thuyết ≈ 13N bytes.

Stable compaction hai lượt:
  output.ids    : K × 4 bytes
  output.values : K × 8 bytes
  → Output payload ≈ 12K bytes.

Ngoài ra:
  Set kiểm tra ID, object/Map, alignment, GC metadata,
  buffer trung gian, task queue, checksum, snapshot...
```

Với `N=1.000.000` và `K=N`, **payload mảng thô** khoảng 13 MB input cộng 12 MB output, **chưa tính** `Set` ID và bộ nhớ khác. Nếu thực hiện nhiều bản sao output để test, memory peak tăng. Đây là phép tính sơ bộ, không phải đo RSS thực tế.

### Những quy tắc nên đưa vào bộ test lớn

- Giới hạn số byte cấp phát cho mỗi fixture; tính `length × stride` bằng số nguyên an toàn.
- Dùng **nguồn ảo** cho kiểm tra metadata/partition và một số thuật toán streaming.
- Dùng **file/chunk generator** nếu cần kiểm thử đường I/O mà không giữ toàn bộ dữ liệu trong RAM.
- Không dùng `[...hugeArray]`, `Math.max(...hugeArray)` hoặc stringify toàn bộ kết quả để assert.
- Giữ oracle đủ nhỏ hoặc kiểm tra bằng chunk/golden hash có đặc tả; dùng so sánh theo ID để tránh phụ thuộc thứ tự đọc ngoài hợp đồng.
- Không giữ lịch sử mọi output trong benchmark nếu mục tiêu đo memory/throughput.
- Thử đường **hủy, timeout, lỗi worker và data source kết thúc sớm** để phát hiện buffer/lease chưa được giải phóng.

### Không dùng hash thay cho mọi test

Hash toàn kết quả có thể hữu ích để so nhanh hai bộ dữ liệu lớn, nhưng:

1. Cần **canonical serialization** theo schema, thứ tự, kiểu số và version.
2. Có thể có lỗi business logic mà cả hai đường dùng cùng một rule sai.
3. Một checksum đơn giản có thể che lỗi vì các sai khác bù nhau.
4. Hash không chứng minh consumer không giữ view tới buffer đã bị trả pool.

Với dữ liệu quan trọng, kết hợp **per-key invariants, counts, group totals, golden cases, hash/chunk checks** và sampling có tiêu chí. Đối với dữ liệu được lưu qua schema migration, giữ metadata để truy vết lỗi.

## 28. Fault injection: thử cách hệ thống thất bại

Không chỉ test đường “mọi thứ hợp lệ và hoàn thành”. Các lỗi có chủ đích:

| Lỗi được tiêm | Kỳ vọng hợp đồng |
|---|---|
| N âm hoặc không là safe integer | Từ chối trước khi cấp phát/chạy |
| Chunk size 0 hoặc âm | Từ chối, không vòng lặp vô hạn |
| Mask chứa 2/255 | Từ chối hoặc chuẩn hóa theo policy **được ghi rõ** |
| Active value NaN/Infinity | Từ chối, không tạo aggregate hợp lệ giả |
| Các cột SoA khác length | Từ chối, không bỏ qua phần tail |
| Duplicate active ID | Từ chối hoặc xử lý theo policy xác định |
| Source bị cắt giữa batch | Không công bố kết quả của batch chưa đủ |
| Worker bị hủy giữa scatter | Không commit output nửa chừng |
| Trả buffer pool sớm | Consumer không được dùng dữ liệu đã tái cấp |
| Retry một chunk | Không tạo duplicate output/side effect |
| Mất kết nối sau khi ghi | Tách “ghi đã commit” và “ACK đã nhận” |
| N lớn vượt memory budget | Lỗi có kiểm soát, không tiếp tục cấp phát vô hạn |

### Một số assertions âm

```ts
assert.throws(() => aggregateActive({
  ids: Int32Array.from([1, 1]),
  values: Float64Array.from([2, 3]),
  active: Uint8Array.from([1, 1])
}));

assert.throws(() => compactActive({
  ids: Int32Array.of(5),
  values: Float64Array.of(Infinity),
  active: Uint8Array.of(1)
}));

assert.throws(() => planCompaction([0, -3, 2]));
assert.throws(() => partitionRanges(5, Number.NaN));
assert.throws(() => byteCount(100_000, 16, 100));
```

Trong một số hệ thống phân tán, không phải lỗi nào cũng ném exception ngay: parser có thể trả `Result`, batch được cách ly, worker bị hủy hoặc queue từ chối task. Test phải kiểm tra **trạng thái hoàn tất và tác động bên ngoài**, không chỉ “hàm có throw không”.

## 29. Những ngộ nhận và lỗi thường gặp

**“Mảng rỗng nghĩa là tính trung bình bằng 0.”** Không. Sum có phần tử trung lập 0; mean của tập rỗng cần hợp đồng riêng, ví dụ `null`.

**“Nếu test với N=10^6 pass thì không cần N=0 và N=1.”** Không. Các lỗi chia cho 0, index đầu/cuối hoặc tạo task rỗng có thể chỉ lộ ở N nhỏ.

**“Zero nghĩa là missing trong sparse data.”** Không. Một số đo, vị trí hoặc health bằng 0 có thể hoàn toàn hợp lệ.

**“Holes và explicit undefined trong JavaScript array giống nhau.”** Không. Khả năng tồn tại property và hành vi một số phép duyệt khác nhau.

**“TypedArray ban đầu toàn 0 nghĩa là mọi slot có dữ liệu hợp lệ.”** Không. Presence phải có mask/count/schema.

**“Chỉ cần test density 1% là đủ.”** Không. Vị trí active đầu/cuối, cụm, xen kẽ, all-active/all-inactive cũng quan trọng.

**“ID entity và index trong dense component array là một.”** Không. ECS có mapping và generation; structural change có thể đổi offset.

**“Partition cover đúng nghĩa là worker không ghi trùng.”** Không. Đó mới là metadata; execution phải được test riêng.

**“Data generator random là đủ và không cần lưu seed.”** Không. Seed giúp tái lập lỗi, còn các trường hợp biên phải được ép thử riêng.

**“Một oracle dùng lại cùng thuật toán tối ưu là bằng chứng độc lập.”** Không. Hai đường có thể chia sẻ cùng bug.

**“Tổng, count và hash khớp thì mọi bản ghi đúng.”** Không. Tráo giá trị, sai mapping hoặc lỗi nghiệp vụ có thể không bị phát hiện.

**“Một typed array có thể dùng độ dài bất kỳ trong miền safe integer.”** Không. Runtime và bộ nhớ thực tế có giới hạn nhỏ hơn.

**“Dùng `n|0` là cách chuyển N lớn sang integer an toàn.”** Không. Nó cắt xuống signed 32-bit.

**“Dùng `subarray` là sao chép dữ liệu.”** Không. Nó thường chia sẻ backing buffer và thay đổi theo nguồn.

**“Promise.all hoàn thành một task là tất cả output đã sẵn sàng.”** Không. Chỉ khi mọi task cần thiết hoàn tất thành công và scheduler có barrier/publication đúng.

**“Code SIMD hoặc SoA chắc chắn nhanh hơn với dữ liệu thưa.”** Không. Phải tính chi phí mask, nhánh, compaction, conversion và băng thông trên workload đại diện.

**“Benchmark nhanh nhất là bỏ validation.”** Không công bằng nếu baseline và phiên bản tối ưu không cùng hợp đồng an toàn.

**“N lớn bắt buộc phải thử bằng cấp phát một mảng cực lớn.”** Không. Test metadata, nguồn ảo và streaming có thể kiểm chứng nhiều bất biến mà không OOM; integration test vẫn cần đo bộ nhớ thật.

## 30. Bài tập và tình huống áp dụng

### Tình huống A — Tổng của tập rỗng và trung bình

Hàm thống kê trả `sum=0, mean=0` khi `values=[]`. Một dashboard xem đây là số đo trung bình bằng 0. Lỗi gì và sửa test ra sao?

> **Gợi ý:** Sum rỗng có thể là 0 nhưng mean chưa có dữ liệu. Trả `count=0, mean=null` hoặc kiểu `Option`; test phân biệt với `values=[0]`.

### Tình huống B — N=1 với stencil

Một kernel đọc `values[i-1]` và `values[i+1]` mà không có chính sách biên. Khi N=1, output thành NaN. Cần gì?

> **Gợi ý:** Xác định boundary policy (lặp lại biên, periodic, zero-padding...) rồi test `N=0,1,2`. Không tự chọn một policy khác chỉ để làm test pass.

### Tình huống C — Sparse mask và giá trị 0

Một slot có `active=1` nhưng `value=0`. Code dùng `if (value)` để nén, làm mất thực thể. Bắt lỗi bằng cách nào?

> **Gợi ý:** Test active zero ở đầu/giữa/cuối; lọc theo mask, không theo truthiness của value.

### Tình huống D — ID thưa trong ECS

Các entity ID là 10, 1.000 và 9.000.001; system cấp `new Float64Array(maxId+1)` và dùng ID làm offset. Có tối ưu nào phù hợp?

> **Gợi ý:** Tách ID logic khỏi dense index, dùng sparse-set/map mapping; test với ID lớn nhưng K nhỏ để phát hiện allocation phụ thuộc max ID.

### Tình huống E — Stable compaction

Input mask `[0,1,0,1]`, IDs `[40,50,60,70]`. Output phải là gì nếu thứ tự có ý nghĩa?

> **Gợi ý:** `ids=[50,70]`, output đúng hai phần tử, giữ thứ tự nguồn. Test thêm `[0,0,0,0]` và `[1]`.

### Tình huống F — Lỗi word cuối của bitmap

Bitmap 33 slot có hai word. Code dùng `N/32` làm số word, làm tròn xuống 1. Case nào bắt được?

> **Gợi ý:** N=31,32,33 và bit active tại index 32. Số word cần `ceil(N/32)`.

### Tình huống G — N lớn làm index âm

Một bộ lập lịch ghi `total | 0` để ép integer. Khi total lớn hơn 2^31, giá trị thành âm. Sửa hợp đồng và test?

> **Gợi ý:** `Number.isSafeInteger` và giới hạn ứng dụng; không dùng bitwise 32-bit cho logical length lớn. Test bằng metadata thay vì cấp mảng khổng lồ.

### Tình huống H — Chunk rỗng giữa compaction

Counts từng chunk là `[3,0,2,1]`. Prefix và total đúng là gì?

> **Gợi ý:** Offsets `[0,3,3,5]`, totalActive=6. Test không cho chunk 1 làm lệch offset của chunk 2.

### Tình huống I — Dùng lại buffer trong pipeline bất đồng bộ

Worker trả view `subarray` rồi producer tái sử dụng backing buffer cho batch kế tiếp. Consumer cũ thấy dữ liệu đổi. Làm gì?

> **Gợi ý:** Copy snapshot, chuyển ownership/lease hoặc giữ producer không ghi cho tới consumer ACK. Test vòng đời thay vì chỉ test ngay sau khi tạo view.

### Tình huống J — Stress test gây OOM trong CI

Nhóm thử `N=10^9` bằng cách cấp vài typed arrays và bản sao oracle. CI hết RAM trước khi chạy assertion. Thiết kế lại thế nào?

> **Gợi ý:** Tách kiểm tra metadata bằng `partitionRanges(N,P)`, nguồn ảo/streaming cho logic, và integration test có budget trên máy đại diện. Không bỏ kiểm thử lớn, chỉ đổi phương pháp phù hợp.

### Tình huống K — 100% processed nhưng missing record

Mỗi worker báo “đã xử lý xong chunk”. Một worker quên ghi phần tử cuối, output mặc định 0 nên checksum tổng vẫn vô tình khớp. Cần thêm gì?

> **Gợi ý:** Visitation bitmap trong test, đối soát per-key/per-range, count và output digest; barrier chỉ công bố sau khi mọi chunk đã được xác minh.

### Tình huống L — Benchmark sparse chỉ dùng một mật độ

Một tối ưu branchless nhanh hơn với 50% active nhưng chậm hơn rất nhiều với 0,1% active. Nhóm định công bố “nhanh hơn” chung. Cách báo cáo phù hợp?

> **Gợi ý:** Đo theo N, K/N, pattern (clustered/random), phần cứng và chi phí nhập/xuất; phân biệt kernel-only với end-to-end và không suy rộng từ một điểm đo.

## 31. Checklist kiểm thử empty, singleton, sparse và large

1. **Định nghĩa N, K và presence:** số slot, số active và mask có semantics gì?
2. **Ghi rõ kết quả rỗng:** sum, min/max, average, filter, prefix, serialization.
3. **Test N=0 trước:** không truy cập index, không tạo participant/barrier sai.
4. **Test N=1:** active/inactive, giá trị 0, âm và policy biên.
5. **Test N=2 và các ranh word/chunk:** 31/32/33, chunkSize±1.
6. **Phân biệt absent/null/undefined/hole/zero/NaN/tombstone.**
7. **Kiểm tra kích thước tất cả cột SoA bằng nhau.**
8. **Định nghĩa ID khác offset:** thử ID lớn, sparse, duplicate, generation và structural change.
9. **Test K=0, K=1, K=N:** ngay cả khi N rất lớn.
10. **Test nhiều phân bố sparse:** đầu, cuối, cụm, xen kẽ, ngẫu nhiên và tất cả active.
11. **Kiểm tra input bất biến:** output không sửa nguồn hoặc alias sai contract.
12. **So với oracle độc lập:** không dùng kernel cần test làm expected.
13. **Dùng property-based có seed:** lưu case gây lỗi, shrink nếu có thư viện.
14. **Dùng metamorphic properties:** thêm inactive, đổi chunk, hoán vị hợp lệ.
15. **Kiểm tra prefix/compaction stable:** count, order, offset và no-gap/no-overlap.
16. **Test partition metadata mà không cấp mảng lớn.**
17. **Kiểm tra số nguyên và byte offsets:** không overflow 32-bit/safe integer.
18. **Dùng nguồn ảo và streaming:** test logic N lớn trong giới hạn RAM.
19. **Test I/O/thực thi thật theo budget:** memory peak, GC, network/file chunks.
20. **Kiểm tra fail-fast cho input sai:** mask, length, NaN active, duplicate ID.
21. **Kiểm thử retry/cancellation:** không có double write hoặc output nửa chừng.
22. **Đồng bộ theo pha:** barrier, epoch, snapshot và lifetime của buffer.
23. **Bảo vệ buffer pool/view:** không dùng sau khi trả, không tái cấp trước ACK.
24. **Test nhiều density khi benchmark:** không chỉ N hoặc một sample “đẹp”.
25. **Đo end-to-end:** validation, conversion, compaction, allocation, combine, export.
26. **Không chấp nhận mất đúng đắn để tăng tốc:** phiên bản tối ưu phải cùng contract.
27. **Giám sát production:** số lượng rỗng, density, p95/p99, retry, OOM và mismatch.
28. **Giữ regression fixtures:** mọi lỗi thực tế trở thành case tái lập được.

## Kết luận

**Kiểm thử trường hợp rỗng, một phần tử, dữ liệu thưa và dữ liệu lớn** là cách trực tiếp nhất để phát hiện những giả định ẩn trong thuật toán lấy dữ liệu làm trung tâm: giả định luôn có phần tử, nhầm 0 với vắng mặt, trộn ID và offset, đọc slot inactive, mất phần tử cuối, tính sai prefix hoặc cấp phát vượt ngân sách. Mỗi nhóm dữ liệu cần **bất biến và chiến lược kiểm thử riêng**, không thể thay nhau bằng một test kích thước “đủ lớn”.

Trong DOP, hãy viết contract tường minh cho **presence, mutation, ID, thứ tự, miền số và kết quả rỗng**, dùng reference implementation và phép kiểm tính chất để bảo vệ ngữ nghĩa. Trong DOD, hãy kiểm chứng cả **mẫu truy cập, SoA/ECS, batch, bitmap, compaction, lifetime và barrier**, rồi mới đo lợi ích locality hay SIMD. Với dữ liệu rất lớn, kết hợp **metadata tests, nguồn dữ liệu ảo, streaming và stress tests có ngân sách** thay vì cấp phát vô kiểm soát. **Một tối ưu đáng tin chỉ thật sự tốt khi vẫn đúng ở mọi biên đã công bố, an toàn với dữ liệu không hợp lệ, và có hiệu năng được xác minh bằng workload đại diện.**
