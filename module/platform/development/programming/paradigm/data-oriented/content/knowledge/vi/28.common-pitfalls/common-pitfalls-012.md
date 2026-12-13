# Đánh đổi tính đúng đắn hoặc khả năng bảo trì chỉ vì một phép đo nhanh hơn

Trong chương **Lỗi thường gặp** của module **DATA_ORIENTED_PROGRAMMING**, một sai lầm đặc biệt nguy hiểm là lấy một con số benchmark nhỏ hơn làm lý do đủ mạnh để bỏ kiểm tra dữ liệu, thay đổi kết quả tính toán, phá hợp đồng API, đưa mutation khó kiểm soát vào hệ thống hoặc viết lại toàn bộ ứng dụng dưới dạng mảng chỉ số khó đọc. **Nhanh hơn khi làm sai công việc không phải là tối ưu.** Nhanh hơn trong một phép đo không đại diện cho workload cũng chưa chứng minh hệ thống thực tế sẽ tốt hơn.

Data-Oriented Programming (DOP) hướng tới **dữ liệu và hợp đồng tường minh**, tách xử lý khỏi biểu diễn lưu trữ khi phù hợp và hạn chế trạng thái biến đổi ẩn. Data-Oriented Design (DOD) giúp cân nhắc **bố trí bộ nhớ, tính cục bộ, ECS, xử lý theo lô và SIMD** trên cơ sở mẫu truy cập thực. Hai góc nhìn này hữu ích cho cả tính đúng đắn lẫn hiệu năng; không hướng nào nói phải hy sinh correctness, security hoặc khả năng bảo trì để lấy một chỉ số microbenchmark đẹp.

Hãy hình dung một kernel nén các thực thể active: phiên bản cũ cho ra đúng 10.000 entity theo thứ tự. Phiên bản mới nhanh hơn 35% nhưng bỏ entity có giá trị 0. Hoặc một đường chuyển dữ liệu từ binary64 sang float32 chạy nhanh hơn, nhưng làm sai phép tính tiền. Hoặc một bảng SoA quét nhanh hơn trong một tick, nhưng mỗi request phải chuyển object→SoA→object, dẫn đến p99 chậm hơn và bộ nhớ đỉnh vượt giới hạn. Những trường hợp này không chỉ là “một vài bug”; chúng minh họa **thiếu tiêu chuẩn quyết định tối ưu**.

**Sau bài học, người học có thể:**

- Phân biệt **tính tương đương ngữ nghĩa**, **giới hạn sai số được chấp thuận** và **thay đổi sản phẩm có chủ đích**.
- Viết invariant cho lọc dữ liệu, tổng hợp, ID/entity mapping, SoA/ECS, phép toán số và quyền sở hữu buffer.
- Kiểm thử một tối ưu bằng oracle độc lập, kiểm thử biên, differential/property/metamorphic tests và lỗi đồng thời.
- Phân biệt số đo **kernel-only** với thời gian end-to-end, thông lượng thành công, p99, cấp phát và peak memory.
- Nhận diện shortcut như bỏ validation, biến đổi không stable, giảm precision âm thầm, aliasing và bỏ qua lỗi.
- Đưa ra quyết định dựa trên **ngân sách hiệu năng, rủi ro correctness, độ phức tạp bảo trì và bằng chứng lặp lại được**.
- Triển khai thay đổi theo phạm vi nhỏ, có regression tests, quan sát production và kế hoạch rollback/forward-fix.

## 1. Tốc độ chỉ có nghĩa khi hai phiên bản giải cùng một bài toán

Để so hai triển khai A và B, trước hết phải biết **chúng có cùng hợp đồng đầu vào/đầu ra không**.

| Khía cạnh | Câu hỏi cần trả lời |
|---|---|
| Phạm vi input | Có nhận cùng những record hợp lệ và từ chối cùng những record sai không? |
| Kết quả | Cùng giá trị, count, danh tính entity và quan hệ giữa các field không? |
| Thứ tự | Kết quả có bắt buộc stable order hay có thể hoán vị? |
| Sai số | Có giới hạn sai số float/decimal rõ hoặc bắt buộc bitwise equivalence? |
| Side effects | Cùng số lần ghi, cùng transaction, không gửi thông điệp trùng? |
| Mutation | Input có bị sửa hoặc output có alias backing buffer không? |
| Lỗi | Cùng quy tắc báo lỗi, timeout, retry, quarantine và validation? |
| Concurrency | Có giữ snapshot/epoch và publication barrier đúng không? |
| Bảo mật | Kiểm tra quyền, giới hạn tài nguyên, input validation còn nguyên? |
| Phạm vi đo | Cùng tính parsing, conversion, I/O và materialization khi đó là chi phí thật? |

Nếu A xử lý 100% record còn B bỏ 1% record “khó”, `records/s` của B cao hơn **không** đồng nghĩa khả năng xử lý đúng tốt hơn. Nếu A ghi bền vững xuống database còn B chỉ enqueue vào memory, `latency` của hai phương án có **điểm kết thúc khác nhau**.

### Ví dụ: một phép đổi nhanh nhưng không tương đương

```ts
type Payment = Readonly<{
  id: string;
  amountMinor: number;
  settled: boolean;
}>;

function totalSettledCorrect(rows: ReadonlyArray<Payment>): number {
  let total = 0;
  for (const row of rows) {
    if (!row.settled) continue;
    total += row.amountMinor;
  }
  return total;
}

function totalSettledWrong(rows: ReadonlyArray<Payment>): number {
  let total = 0;
  for (const row of rows) {
    // Lỗi: chỉ cộng các khoản có amount dương.
    if (row.settled && row.amountMinor > 0) {
      total += row.amountMinor;
    }
  }
  return total;
}

const payments: Payment[] = [
  { id: "charge", amountMinor: 10_000, settled: true },
  { id: "refund", amountMinor: -3_000, settled: true },
  { id: "draft", amountMinor: 50_000, settled: false }
];
console.log(totalSettledCorrect(payments)); // 7000.
console.log(totalSettledWrong(payments));   // 10000: sai nghiệp vụ.
```

Không có số đo nhanh hơn nào biến kết quả sai thành “một tradeoff hiệu năng hợp lý”. Muốn thay đổi cách tính refund, cần một **quyết định nghiệp vụ và migration contract**, không phải một commit ghi “optimized loop”.

## 2. Ba loại thay đổi cần phân biệt ngay từ đầu

| Loại | Ví dụ | Điều kiện chấp nhận |
|---|---|---|
| **Tối ưu tương đương** | Quét SoA thay AoS, vẫn trả cùng kết quả và hợp đồng | Kiểm chứng tính tương đương, hiệu năng và resource budget |
| **Xấp xỉ có hợp đồng** | Dùng float32 với sai số cho phép trong hình ảnh | Sai số, phân bố và trường hợp biên được chủ sản phẩm chấp thuận; kiểm chứng |
| **Thay đổi tính năng/semantics** | Sort không stable, bỏ field, giảm validation, chỉ xử lý một phần | Review như thay đổi sản phẩm/API/bảo mật, version/migration, không gọi thuần túy là optimization |

Phân loại này quyết định **ai có quyền phê duyệt**, cần test nào và có thể triển khai âm thầm hay không. Bớt precision có thể hoàn toàn hợp lý trong một simulation đồ họa đã quy định tolerance; nó **không phải** lựa chọn mặc định cho số tiền, ID, authorization hoặc phép kiểm toán.

### Tối ưu được phép thay điều gì?

Thông thường, tối ưu nên được tự do thay:

- Thứ tự phép duyệt nội bộ **nếu** output order và kết quả không bị ảnh hưởng.
- Bố trí dữ liệu, batch size hoặc data structure ở ranh giới không công khai.
- Cách cấp phát/reuse buffer **nếu** lifetime, ownership và memory limits vẫn đúng.
- Thuật toán **nếu** kết quả, side effects và mức lỗi vẫn tuân hợp đồng.
- Mức song song **nếu** consistency, snapshot, race safety và completion semantics vẫn giữ.

Điều tối ưu không nên tự ý thay: đơn vị, dữ liệu đủ/thiếu, quyền truy cập, persistent identity, schema version, quy tắc retry, thứ tự có nghĩa hoặc độ chính xác mà hợp đồng yêu cầu.

## 3. Bản cam kết tối thiểu: invariant và phép kiểm chứng

Trước khi thay kernel, hãy mô tả **bất biến phải giữ** theo cách test được.

```text
Input:
  N slot, mỗi slot có id, value, activeMask.
  activeMask[i] ∈ {0,1}; các cột cùng N.
  ID active là duy nhất, không âm.
  Giá trị active phải hữu hạn.
  Inactive slot có thể giữ sentinel NaN và KHÔNG được đọc làm giá trị.

Output:
  K = số mask==1.
  K phần tử được nén liên tiếp.
  Giữ thứ tự xuất hiện của active slots.
  Giữ nguyên từng (id,value) theo slot nguồn.
  Không sửa input, output không alias input.

Error:
  Mask sai, cột lệch độ dài, ID trùng, active NaN -> báo lỗi.
```

Từ đó có thể viết những phép kiểm cụ thể:

\[
K=\sum_{i=0}^{N-1}[active_i=1]
\]

và với dãy chỉ số active tăng dần `i_0 < i_1 < ... < i_{K-1}`:

\[
output.id_j=input.id_{i_j},\quad
output.value_j=input.value_{i_j}.
\]

**Đây là hợp đồng ví dụ** cho stable compaction. Một thuật toán unstable compaction có thể hợp lệ ở bài toán khác, nhưng khi đó cần thay đặc tả và test tương ứng, không tự ý đánh đổi thứ tự của API hiện hữu.

## 4. Tách microbenchmark khỏi kết quả sản phẩm

```mermaid
flowchart TD
    A["Input thực / lịch đến request"] --> B["Parse + validate"]
    B --> C["Mapping / build SoA / ECS query"]
    C --> D["Hot kernel"]
    D --> E["Gộp, materialize / serialize"]
    E --> F["I/O, commit, response"]
    A -.-> G["End-to-end latency + success throughput"]
    F -.-> G
    D -.-> H["Microbenchmark kernel-only"]
    H --> I["Giải thích nguyên nhân, không phải quyết định cuối"]
    G --> J["Kiểm tra budget + correctness"]
    I --> J
```

Một benchmark chỉ đo D có thể rất hữu ích để biết **có nên tiếp tục thử một tối ưu**. Nhưng không thể dùng nó làm bằng chứng rằng toàn đường A→F đã nhanh hơn, bởi B, C, E và F có thể thay đổi theo bố cục dữ liệu.

Ví dụ những thứ kernel-only thường bỏ qua:

- Parse JSON/Protobuf, kiểm tra schema và quyền truy cập.
- AoS→SoA hoặc sparse→dense conversion.
- Cấp buffer, tái sử dụng pool, GC và retained memory.
- Query matching/archetype migration trong ECS.
- Barrier, queueing và synchronization giữa worker.
- Ghi transaction, durability và ACK.
- Chuyển output về API DTO và serialization.

**Tối ưu có ích khi cải thiện đúng metric mục tiêu của hệ thống**, không chỉ vài nano/micro-giây trên một đường chạy cô lập.

## 5. Một phép đo nhanh hơn phải vượt qua “cổng correctness”

Trước khi xem biểu đồ thời gian, phiên bản mới phải qua:

1. **Golden fixtures:** những trường hợp đã xác định độc lập với code tối ưu.
2. **Differential tests:** output của reference implementation và candidate trên cùng input.
3. **Property/metamorphic tests:** bất biến với nhiều kích thước, phân bố và phép biến đổi input.
4. **Negative tests:** input sai, overflow, schema không hợp lệ, duplicate ID, dữ liệu thiếu.
5. **Ownership/concurrency tests:** buffer lifetime, cancellation, retry, barrier và stale references.
6. **Resource guards:** không cấp phát vượt ngân sách, không vòng lặp vô hạn ở input rỗng hoặc N lớn.
7. **Business invariants:** tổng theo currency, uniqueness, authorization, referential integrity và audit nơi cần.

Không nhất thiết mọi kernel đều phải có tất cả loại test với cùng độ sâu. Nhưng **bỏ toàn bộ test để lấy thêm vài phần trăm tốc độ** là một quyết định không có cơ sở. Những kiểm tra ở ranh giới input có thể được tách khỏi vòng nóng *khi đã chứng minh* dữ liệu bên trong vùng được tin cậy; chúng không biến mất khỏi hệ thống.

## 6. Đừng bỏ nhánh bằng cách bỏ luôn phần tử hợp lệ

Trong dữ liệu sparse, `0` là giá trị hợp lệ. Nếu viết:

```ts
// Sai: value=0 bị coi là không tồn tại.
if (active[i] && value[i]) {
  output.push(value[i]);
}
```

thì output ngắn hơn mà thời gian chạy có thể “tốt hơn” vì ít ghi hơn. Bản chất là **làm ít công việc hơn một cách sai**. Tương tự:

- `if (amount > 0)` bỏ refund âm;
- `if (timestamp)` bỏ timestamp tại epoch 0;
- `if (id)` bỏ ID 0 nếu hệ cho phép;
- `if (payload)` bỏ chuỗi rỗng hợp lệ;
- `if (!record.deleted)` có thể sai khi field thiếu và contract yêu cầu từ chối input.

Một optimization review nên hỏi: “Những case nào code cũ xử lý nhưng code mới đã loại bỏ?” trước khi xem con số `ops/s`.

## 7. Mô hình SoA dùng trong ví dụ xuyên suốt

Chọn một batch entity:

```ts
type Slots = Readonly<{
  ids: Int32Array;
  values: Float64Array;
  active: Uint8Array;
}>;

type Packed = Readonly<{
  ids: Int32Array;
  values: Float64Array;
}>;

function validateSlots(input: Slots): void {
  const n = input.ids.length;
  if (input.values.length !== n || input.active.length !== n) {
    throw new Error("SoA columns have different lengths");
  }

  const seenActiveIds = new Set<number>();
  for (let i = 0; i < n; i++) {
    const bit = input.active[i];
    if (bit !== 0 && bit !== 1) {
      throw new Error("active mask must contain only 0 or 1");
    }
    if (bit === 0) continue; // Không đọc inactive value.

    const id = input.ids[i];
    if (id < 0 || seenActiveIds.has(id)) {
      throw new Error("Duplicate or negative active ID");
    }
    seenActiveIds.add(id);
    if (!Number.isFinite(input.values[i])) {
      throw new Error("Non-finite active value");
    }
  }
}
```

**Quy định minh họa:** ID nằm trong miền int32 không âm; slot inactive có thể chứa NaN hoặc giá trị cũ. Cột `ids[i]` là **danh tính logic**, còn `i` chỉ là offset tại thời điểm đọc. `Readonly` trên object khóa việc gán lại thuộc tính ở cấp TypeScript; nó **không làm typed array immutable ở runtime**. Việc nhiều worker dùng chung bộ đệm đòi hỏi ownership hoặc synchronization riêng.

Trong code giáo dục, `Set` giúp kiểm tra unique active IDs nhưng dùng thêm bộ nhớ `O(K)`. Với dữ liệu rất lớn, có thể chuyển validation tới ranh giới đã có unique constraints, kiểm tra theo partition hoặc dùng cấu trúc khác — **nhưng không được im lặng bỏ uniqueness invariant**.

## 8. Stable compaction đúng và một biến thể “nhanh” sai

### Triển khai tham chiếu có hợp đồng rõ

```ts
function packStable(input: Slots): Packed {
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

Hàm trên quét `O(N)`, cấp output `O(K)` và kiểm tra ID bằng `O(K)` bộ nhớ phụ. Nó giữ đúng thứ tự input, không sửa source và tạo buffer output độc lập.

### Biến thể sai: lọc theo truthiness của value

```ts
function packWrong(input: Slots): Packed {
  const ids: number[] = [];
  const values: number[] = [];
  for (let i = 0; i < input.active.length; i++) {
    if (input.active[i] && input.values[i]) {
      ids.push(input.ids[i]);
      values.push(input.values[i]);
    }
  }
  return {
    ids: Int32Array.from(ids),
    values: Float64Array.from(values)
  };
}

const source: Slots = {
  ids: Int32Array.from([17, 23, 99, 101]),
  values: Float64Array.from([0, NaN, -3, 8]),
  active: Uint8Array.from([1, 0, 1, 1])
};

console.log(Array.from(packStable(source).ids));
// [17,99,101] — các slot active, bao gồm value=0.
console.log(Array.from(packWrong(source).ids));
// [99,101] — mất entity 17 có value=0.
```

Trong thực hành, **không cần benchmark** để bác bỏ `packWrong`: nó vi phạm invariant `K=3`. Nếu kết quả benchmark báo nhanh hơn, sự khác biệt không có giá trị làm cơ sở triển khai.

## 9. Kiểm thử differential độc lập

Không nên lấy output của `packStable` để tự tính expected cho chính `packStable`. Một oracle dùng representation khác sẽ bắt lỗi dễ hơn:

```ts
import assert from "node:assert/strict";

type Row = Readonly<{ id: number; value: number }>;

function referenceRows(input: Slots): Row[] {
  validateSlots(input);
  const rows: Row[] = [];
  for (let i = 0; i < input.active.length; i++) {
    if (input.active[i] === 1) {
      rows.push({ id: input.ids[i], value: input.values[i] });
    }
  }
  return rows;
}

function unpack(output: Packed): Row[] {
  assert.equal(output.ids.length, output.values.length);
  const rows: Row[] = [];
  for (let i = 0; i < output.ids.length; i++) {
    rows.push({
      id: output.ids[i],
      value: output.values[i]
    });
  }
  return rows;
}

assert.deepStrictEqual(unpack(packStable(source)), [
  { id: 17, value: 0 },
  { id: 99, value: -3 },
  { id: 101, value: 8 }
]);
assert.deepStrictEqual(
  unpack(packStable(source)),
  referenceRows(source)
);
assert.notDeepStrictEqual(
  unpack(packWrong(source)),
  referenceRows(source)
);
```

Oracle và triển khai tối ưu vẫn chia sẻ định nghĩa mask, nên không thể tự chứng minh hợp đồng sản phẩm đúng chỉ bằng cách so hai đường code. **Golden fixtures do người sở hữu nghiệp vụ phê duyệt** và các kiểm tra độc lập (cơ sở dữ liệu, đặc tả dữ liệu, định luật toán học) giúp giảm rủi ro “hai implementation cùng sai”.

## 10. Kiểm thử biên và phân bố: N, K và vị trí active

Các trường hợp cần kiểm:

| Trường hợp | Input mask | Điều dễ sai |
|---|---|---|
| N=0 | `[]` | Đọc `[0]`, chia 0, cấp buffer sai |
| N=1 inactive | `[0]` | Trả một output rác |
| N=1 active, value=0 | `[1]` | Bỏ số 0 hợp lệ |
| Có slot nhưng K=0 | `[0,0,0]` | Đọc sentinel inactive |
| K=N | `[1,1,1]` | Count sai hoặc buffer quá nhỏ |
| Chỉ active đầu | `[1,0,0]` | Lỗi offset đầu |
| Chỉ active cuối | `[0,0,1]` | Lỗi điều kiện `i<n-1` |
| Xen kẽ | `[1,0,1,0,1]` | Pointer write/read lệch |
| Ranh vector/chunk | N=31,32,33 hoặc W±1 | Tail bị bỏ qua |
| Mask sai | `[0,2,1]` | Bản tối ưu coi 2 là true |
| ID trùng | Hai slot active cùng ID | Lặp entity/nghiệp vụ |

**N=0 khác K=0 với N lớn**: cả hai cho output rỗng nhưng khác chi phí quét và đường code xử lý dữ liệu. Một test bộ nhớ/hiệu năng có thể kiểm tra tối ưu cho no-active, nhưng phải bảo toàn validation đầu vào khi contract yêu cầu.

## 11. Tăng tốc phép toán số nhưng âm thầm thay precision

Một đề xuất phổ biến trong DOD là thay `Float64Array` bằng `Float32Array` để giảm số byte và tăng cơ hội vector hóa. Quyết định này **có thể rất hợp lý**, nhưng không phải lúc nào cũng là một tối ưu tương đương.

```ts
const original = 0.1;
const inFloat32 = Math.fround(original);

console.log(original === inFloat32); // false.
console.log(inFloat32); // Một xấp xỉ binary32 của 0.1.
```

Một số ví dụ khác:

- Các số nguyên đến `2^24` còn biểu diễn chính xác trong binary32; nhiều số lớn hơn không còn chính xác từng đơn vị.
- `Infinity`, `NaN` và `-0` có semantics riêng; phép biến đổi có thể làm mất phân biệt nếu code dùng truthiness hoặc ép kiểu.
- Cộng số thực theo thứ tự khác có thể cho kết quả khác do làm tròn.
- Dùng phép cộng song song theo chunk/worker có thể đổi **reduction tree**, kéo theo sai khác.
- Compiler có thể thay phép nhân/cộng bằng fused multiply-add hoặc phép toán khác nếu chế độ tối ưu cho phép; kết quả phải được kiểm tra theo contract.

### Hai kiểu hợp đồng số học

| Hợp đồng | Ví dụ | Cách kiểm |
|---|---|---|
| **Chính xác theo đơn vị/nghiệp vụ** | Tiền nguyên minor units; ID; số lượng giao dịch | So đúng giá trị; kiểm tra overflow, currency, đơn vị |
| **Xấp xỉ với tolerance** | Simulation vị trí, rendering, thống kê gần đúng | Chọn absolute/relative error, range, percentile/worst-case và kiểm tra invariant |

Với approximate computation, có thể định nghĩa:

\[
|actual-expected|
\le \epsilon_{abs}+\epsilon_{rel}|expected|.
\]

Tuy nhiên, **công thức này không xử lý đầy đủ NaN/Infinity/đơn vị** và chỉ kiểm tra từng giá trị. Một simulation còn có thể cần bảo toàn khối lượng, năng lượng hoặc thứ tự sự kiện; một error tolerance nhỏ ở từng bước không đảm bảo sai lệch dài hạn luôn nhỏ.

### Hàm so số thực có điều kiện rõ

```ts
function nearlyEqual(
  actual: number,
  expected: number,
  absTol: number,
  relTol: number
): boolean {
  if (![actual, expected, absTol, relTol]
       .every(Number.isFinite) ||
      absTol < 0 || relTol < 0) {
    return false;
  }
  return Math.abs(actual - expected) <=
    absTol + relTol * Math.abs(expected);
}

assert.equal(nearlyEqual(
  Math.fround(0.1), 0.1, 1e-7, 1e-6
), true);
assert.equal(nearlyEqual(
  999, 1000, 1e-6, 1e-6
), false);
assert.equal(nearlyEqual(NaN, NaN, 1e-6, 1e-6), false);
```

Ngưỡng trong ví dụ **chỉ là test minh họa**, không được sao chép nguyên sang lĩnh vực tài chính, vật lý hoặc địa lý. **Business owner và đặc tả thuật toán** phải quyết định sai số nào được chấp thuận.

## 12. Tràn số và mất miền giá trị vì “ép kiểu cho nhanh”

Một vài shortcut có vẻ rẻ:

```ts
const largeId = 2 ** 32 + 1;
console.log(Int32Array.of(largeId)[0]); // 1, mất danh tính.

const largeLength = 2 ** 31 + 7;
console.log(largeLength | 0); // Số âm vì ép signed 32-bit.

const amount = Number.MAX_SAFE_INTEGER;
console.log(amount + 2 === amount + 1); // true do làm tròn.
```

**Khi dữ liệu là số tiền, ID, offset, count hoặc timestamp**, các phép chuyển kiểu này không được coi là “chi tiết triển khai không quan trọng”. Một `Int32Array` là representation có giới hạn; nếu domain ID lớn hơn giới hạn đó, phải có mapping hoặc kiểu khác trước khi tối ưu.

Ví dụ kiểm tra số byte cấp phát:

```ts
function requiredBytes(
  count: number,
  strideBytes: number,
  maxBytes: number
): number {
  if (!Number.isSafeInteger(count) || count < 0 ||
      !Number.isSafeInteger(strideBytes) || strideBytes <= 0 ||
      !Number.isSafeInteger(maxBytes) || maxBytes < 0) {
    throw new Error("Invalid capacity arguments");
  }
  const result = count * strideBytes;
  if (!Number.isSafeInteger(result) || result > maxBytes) {
    throw new Error("Capacity overflows or exceeds budget");
  }
  return result;
}

assert.equal(requiredBytes(0, 8, 1_000_000), 0);
assert.equal(requiredBytes(125_000, 8, 1_000_000), 1_000_000);
assert.throws(() => requiredBytes(
  Number.MAX_SAFE_INTEGER, 8, Number.MAX_SAFE_INTEGER
));
```

Kiểm tra này bảo vệ **phép tính capacity**, nhưng runtime vẫn có thể từ chối cấp phát do giới hạn đối tượng hoặc RAM. Không dùng số N rất lớn để cấp buffer thử một cách vô hạn; hãy tách **test metadata** và **stress test có ngân sách**.

## 13. Đổi thứ tự dữ liệu: stable, unstable và side effects

Một số thuật toán bỏ phần tử không hợp lệ bằng cách **swap phần tử cuối vào vị trí đang xóa**. Cách đó có thể tiết kiệm thao tác dịch mảng và hợp lý trong ECS dense storage, nhưng **không bảo toàn thứ tự**.

```text
Input theo thứ tự logic:
  [A, B, C, D, E]

Xóa B bằng swap-with-last:
  [A, E, C, D]

Xóa B bằng stable erase:
  [A, C, D, E]
```

Nếu hệ thống coi tập entity là unordered, cả hai có thể là kết quả hợp lệ của thao tác xóa. Nếu đây là thứ tự sự kiện, thứ tự hiển thị, ưu tiên công việc, số thứ tự invoice hoặc thứ tự replay, **thay đổi order là thay đổi semantics**.

### Tình huống nguy hiểm

- Audit log yêu cầu các sự kiện theo `sequence`; unstable compaction làm đổi thứ tự.
- Một reducer không giao hoán (*non-commutative*) thay kết quả khi đổi thứ tự.
- Cộng số thực thứ tự khác dẫn đến khác rounding; không nhất thiết qua tolerance.
- ECS dùng runtime offset làm entity identity; swap-remove làm reference cũ trỏ nhầm.
- Stable sort được thay bằng sort không ổn định làm các record cùng key đảo vị trí.

**Quy tắc:** nếu optimization muốn đổi thứ tự, nêu rõ contract cho phép **set/multiset** hay bắt buộc **ordered sequence**. Test bằng key/ID, không chỉ so `sum` hay `count`.

## 14. “Zero-copy” không có nghĩa dữ liệu luôn an toàn

Thay copy output bằng view như `subarray` có thể giảm allocation, nhưng thay đổi **lifetime/ownership contract**.

```ts
const buffer = Float64Array.from([10, 20, 30, 40]);
const view = buffer.subarray(1, 3);
const independentCopy = buffer.slice(1, 3);

buffer[1] = 99;
assert.equal(view[0], 99);
assert.equal(independentCopy[0], 20);
```

Một pipeline tuần tự có thể được thiết kế để consumer sử dụng view **trước khi** producer tái sử dụng backing buffer. Nhưng nếu consumer async còn đang giữ view khi producer ghi batch tiếp theo, kết quả đã nhận có thể đổi **sau khi task được báo hoàn thành**.

### Các câu hỏi cần trả lời khi dùng buffer pool

1. Ai là owner hiện tại của backing buffer?
2. Ai được quyền đọc, ai được quyền ghi, trong epoch nào?
3. Khi nào producer được tái sử dụng buffer?
4. Consumer có cần snapshot bất biến hay view tạm thời?
5. Pool có giới hạn số bytes giữ khi idle không?
6. Lỗi, hủy task hoặc timeout có trả lease đúng một lần không?
7. Có chia sẻ giữa worker/thread, cần barrier/atomic/fence hay không?

**Bản copy đắt hơn không nhất thiết là “thiết kế kém”**: nó có thể là cách đơn giản nhất để bảo đảm độc lập thời gian sống ở ranh giới API. Ngược lại, view zero-copy là một tối ưu hợp lý khi được bảo vệ bằng protocol ownership, không phải khi được đưa vào âm thầm.

## 15. ECS: bỏ kiểm tra handle để tăng tốc có thể gây lỗi rất khó tìm

Một ECS có thể ánh xạ:

```text
Entity ID 1001 → dense index 0, generation 4
Entity ID 2002 → dense index 1, generation 7
Entity ID 3003 → dense index 2, generation 2
```

Sau swap-remove, entity 3003 có thể chuyển sang index 1. Nếu tối ưu bỏ bước xác minh generation hoặc giữ dense offset trong cache quá lâu, một handle cũ có thể trỏ sang entity khác.

```ts
type EntityHandle = Readonly<{
  index: number;
  generation: number;
}>;

type SlotState = Readonly<{
  generation: Uint32Array;
  alive: Uint8Array;
}>;

function isLiveHandle(
  handle: EntityHandle,
  state: SlotState
): boolean {
  const i = handle.index;
  return Number.isSafeInteger(i) &&
    i >= 0 && i < state.generation.length &&
    state.alive.length === state.generation.length &&
    state.alive[i] === 1 &&
    state.generation[i] === handle.generation;
}

const state: SlotState = {
  generation: Uint32Array.from([4, 8]),
  alive: Uint8Array.from([1, 1])
};
assert.equal(isLiveHandle(
  { index: 1, generation: 7 }, state
), false);
assert.equal(isLiveHandle(
  { index: 1, generation: 8 }, state
), true);
```

**Đây là mô hình kiểm tra handle theo slot minh họa**: trong ECS có sparse map, world ID hoặc entity ID riêng, validator cần kiểm tra thêm các trường đó; `generation` có thể wrap trong một miền hữu hạn và cần policy tái sử dụng thích hợp. Bỏ kiểm tra handle để giảm một nhánh chỉ đúng nếu **điểm gọi đã thiết lập invariant bằng một protocol xác minh khác**.

### Structural change cần barrier

Nếu system A đang quét các component của archetype, system B không nên thay đổi layout của những component ấy giữa chừng nếu không có protocol đồng bộ. Không thể dùng việc “vòng quét nhanh hơn” để biện minh cho việc đọc snapshot bị biến đổi nửa chừng. Test cần thử add/remove entity, đổi archetype và dùng lại handle qua các epoch.

## 16. Xử lý song song: nhanh hơn nhưng thiếu barrier là sai

Một parallel compaction có thể hoạt động theo ba pha:

```mermaid
flowchart TD
    A["Input snapshot bất biến"] --> B["Mỗi worker đếm active trong chunk"]
    B --> C["Barrier: tất cả count đã hoàn thành"]
    C --> D["Prefix offsets theo thứ tự chunk"]
    D --> E["Scatter vào các output ranges không chồng lấn"]
    E --> F["Barrier: tất cả output được ghi xong"]
    F --> G["Công bố snapshot output cho consumer"]
```

Nếu bỏ một trong hai barrier để benchmark nhanh hơn:

- Prefix có thể đọc count mặc định 0 của worker chưa xong.
- Scatter có thể đọc offset chưa cuối cùng.
- Consumer có thể đọc output chưa ghi đủ.
- Retry có thể ghi hai lần hoặc ghi đè output ở epoch mới.
- Một worker có thể giữ view tới input mà producer đã tái sử dụng.

### Kiểm tra prefix có overflow guard

```ts
function exclusiveOffsets(counts: ReadonlyArray<number>): {
  offsets: number[];
  total: number;
} {
  const offsets: number[] = [];
  let total = 0;
  for (const count of counts) {
    if (!Number.isSafeInteger(count) || count < 0 ||
        count > Number.MAX_SAFE_INTEGER - total) {
      throw new Error("Invalid or overflowing count");
    }
    offsets.push(total);
    total += count;
  }
  return { offsets, total };
}

assert.deepStrictEqual(exclusiveOffsets([3, 0, 2, 1]), {
  offsets: [0, 3, 3, 5],
  total: 6
});
assert.deepStrictEqual(exclusiveOffsets([]), {
  offsets: [],
  total: 0
});
assert.throws(() => exclusiveOffsets([-1]));
assert.throws(() =>
  exclusiveOffsets([Number.MAX_SAFE_INTEGER, 1])
);
```

**Một prefix đúng không tự bảo đảm scatter đúng.** Integration tests phải xác minh mỗi output slot được ghi đúng một lần theo ID, không có gap/overlap, và chỉ công bố sau khi mọi worker đã hoàn thành thành công. Kết quả không xác định được (*nondeterministic result*) cũng là thay đổi hợp đồng nếu consumer cần determinism.

## 17. Validation không phải “phần thừa để bỏ cho nhanh”

Trong một parser hoặc API boundary, validation giúp ngăn:

- Đọc sai mảng do length lệch.
- Nhập mask không trong `{0,1}`.
- Số tiền/ID vượt miền biểu diễn an toàn.
- Timestamp hay currency sai đơn vị.
- Chuỗi/trường có độ dài quá giới hạn, gây tiêu tốn CPU/RAM.
- Dữ liệu thiếu hoặc biến thể schema chưa hỗ trợ.
- Payload giả dạng hợp lệ nhưng không được authorization.

Tối ưu hợp lệ có thể **di chuyển một kiểm tra** tới ranh giới tin cậy, rồi giữ dữ liệu được xác minh trong một invariant có thể kiểm soát.

```text
Input chưa tin cậy
       |
       v
Decode + schema validation + authorization
       |
       v
Trusted batch (shape, units, ownership đã cam kết)
       |
       v
Hot loop không lặp lại các kiểm tra bất biến mỗi phần tử
       |
       v
Output verification / trusted publication boundary
```

Đây khác hẳn việc bỏ validation:

- Có bằng chứng dữ liệu đi qua bước kiểm tra nào?
- Bước sau có thể nhận buffer bị mutate không?
- Schema có thể thay đổi qua async/worker boundary không?
- Có phép toán vẫn cần kiểm tra runtime trong hot loop (như overflow) không?
- Nếu batch bị hỏng, lỗi được phát hiện trước khi commit hay đã quá muộn?

**Không coi một `as SomeType` trong TypeScript là runtime validation.** Cũng không dùng việc đưa dữ liệu vào typed array như bằng chứng nó có đơn vị, currency hoặc ID đúng. Validation và authorization phải tồn tại ở nơi cần thiết trong kiến trúc.

## 18. “Không cần log/lỗi” cũng là một thay đổi hợp đồng

Một tối ưu bỏ logging chi tiết trong hot loop có thể hợp lý để giảm I/O, nhưng **không được xóa khả năng điều tra lỗi**.

| Cách thực hiện | Kết quả |
|---|---|
| Log toàn bộ payload nhạy cảm mỗi record | Tốn I/O, rủi ro privacy |
| Bỏ mọi thông tin về record lỗi | Nhanh nhưng không biết record nào hỏng |
| Tập trung metrics theo reason code, log có sampling, trace ID và audit phù hợp | Cân bằng quan sát, hiệu năng và bảo mật |

Một batch có 1.000 record, 10 record không hợp lệ; phiên bản mới im lặng `continue` sẽ có throughput cao hơn, nhưng output thiếu dữ liệu. Nếu hợp đồng yêu cầu **all-or-nothing**, đó là lỗi. Nếu nghiệp vụ cho phép quarantine, phải có `accepted/rejected counts`, reason codes và chính sách tính completeness.

**Bỏ việc đo vì “instrumentation tốn thời gian” không biến hệ thống thành nhanh hơn một cách tin cậy**. Nên chọn sampling, histograms và instrumentation overhead phù hợp, đồng thời giữ các signal quan trọng ở mức sản phẩm.

## 19. Memory optimization phải tính cả peak và retention

Một pool buffer có thể làm giảm **allocation rate** nhưng giữ bộ nhớ rất lớn sau tải đỉnh:

```text
Trước:
  cấp buffer cho từng batch → allocation rate cao
  → GC/release sau khi xử lý

Sau:
  giữ 200 buffer × 4 MiB trong pool
  → ít allocation lặp lại
  → có thể giữ khoảng 800 MiB payload dù idle
```

Các metric khác nhau:

\[
\text{Allocation rate}=
\frac{\text{bytes mới cấp phát}}{\text{giây}},
\]

\[
\text{Peak RSS}=
\max_{t\in\text{measurement interval}}RSS(t).
\]

**Chênh lệch heap used trước/sau không phải tổng bytes đã cấp phát.** GC có thể giải phóng đối tượng trong khoảng đo, typed array backing có thể nằm ở external memory và allocator có thể giữ vùng đã cấp.

Khi chuyển sang object pooling, SoA buffers hoặc double buffering, đo:

- bytes/op cấp phát (profiler thích hợp);
- RSS, heap used, external/native/arrayBuffers ở runtime tương ứng;
- số bytes đang dùng, số bytes pool idle và peak retained;
- p95/p99 latency khi GC hoặc pool lock xảy ra;
- OOM/rejection tại ngân sách container;
- throughput của toàn pipeline chứ không riêng producer.

**Nếu kernel nhanh hơn 20% nhưng process vượt memory limit và bị OOM-killed, tối ưu không đạt yêu cầu.**

## 20. Khả năng bảo trì là chi phí thật, không phải sở thích cá nhân

Một bản tối ưu có thể:

- Nhân bản cùng một phép tính trong nhiều system để tránh gọi hàm.
- Dùng các chỉ số khó hiểu thay vì tên trường.
- Thêm hàng chục flags cấu hình không có test kết hợp.
- Kết hợp validation, parsing, query và mutation vào một vòng lặp dài.
- Buộc mọi developer hiểu một layout nhị phân không được tài liệu hóa.
- Phụ thuộc “thứ tự may mắn” của worker hoặc trạng thái cache.
- Đưa những mẹo JIT/compiler không ổn định qua phiên bản runtime.

Chi phí bảo trì xuất hiện dưới dạng **thời gian review, đào tạo, phân tích incident, sửa lỗi, mở rộng schema và nâng cấp runtime**. Một thay đổi giảm 2 µs nhưng tăng nhiều ngày gỡ lỗi không đương nhiên là quyết định tốt, đặc biệt nếu đoạn code chỉ chiếm phần rất nhỏ của request.

### Thang đánh đổi hữu ích khi review

| Mức | Đặc điểm | Hướng quyết định |
|---|---|---|
| **Tốt** | Code vẫn rõ, có test, lợi ích có ý nghĩa, dễ rollback | Có thể chấp nhận sau đo |
| **Có điều kiện** | Code phức tạp hơn nhưng nằm trong hot kernel cô lập | Chấp nhận nếu tài liệu, oracle và ngưỡng hiệu năng đủ mạnh |
| **Đáng ngờ** | Benchmark đơn lẻ nhanh hơn chút ít, không có số đo hệ thống | Giữ baseline, đo lại |
| **Không chấp nhận** | Sai kết quả, mất dữ liệu, bỏ security, race hoặc vượt memory budget | Chặn trước khi triển khai |

Đây là **khung đánh giá**, không phải công thức định lượng phổ quát cho mọi doanh nghiệp. Một ứng dụng realtime có thể chấp nhận code kernel phức tạp hơn một công cụ quản trị ít tải; nhưng **nợ kỹ thuật vẫn cần được ghi nhận và kiểm soát**.

## 21. Định luật Amdahl: tăng tốc phần nhỏ không tạo phép màu

Giả sử phần kernel chiếm tỷ lệ `f` của thời gian end-to-end và được tăng tốc `s` lần, trong mô hình các phần khác không đổi:

\[
S_{\text{total}} = \frac{1}{(1-f)+f/s}.
\]

Nếu kernel chiếm 5% request và được tăng tốc 2×:

\[
S_{\text{total}}
=\frac{1}{0{,}95+0{,}05/2}
=\frac{1}{0{,}975}
\approx1{,}026.
\]

Đây là **khoảng 2,6% tăng tốc toàn request trong mô hình lý tưởng**, trước khi cộng chi phí conversion/synchronization mới. Nếu bản tối ưu làm code khó hiểu hơn nhiều, lợi ích có thể không tương xứng chi phí duy trì.

**Giới hạn của Amdahl:** tỷ lệ f có thể thay đổi khi tăng tải, thêm worker hoặc working set lớn lên; queueing, GC và tài nguyên chia sẻ có thể phi tuyến. Dùng công thức để **ưu tiên nghiên cứu**, không thay thế benchmark end-to-end và stress test.

### Chi phí chuyển đổi data layout

Với dữ liệu đầu vào là AoS, nếu một request cần quét `k` lần:

\[
T_{\mathrm{AoS}}(k)=kT_{\mathrm{scan,AoS}},
\]

\[
T_{\mathrm{SoA}}(k)
=T_{\mathrm{import}}+kT_{\mathrm{scan,SoA}}
+T_{\mathrm{export}}.
\]

Giả sử minh họa:

| Thành phần | Thời gian giả định |
|---|---:|
| Một lần scan AoS | 5 ms |
| Một lần scan SoA | 3 ms |
| Import AoS→SoA | 8 ms |
| Export SoA→API | 2 ms |

Với `k=1`, AoS 5 ms và SoA 13 ms; với `k=10`, AoS 50 ms và SoA 40 ms. Điểm hòa vốn của mô hình là `k>5`. **Đây không phải số đo thực**, chỉ là ví dụ về amortization: một tối ưu tốt cho simulation cập nhật hàng chục tick có thể tệ cho một API chỉ truy cập một lần.

## 22. Đừng nhầm throughput với độ trễ và tỷ lệ thành công

Một thay đổi tăng throughput trung bình có thể làm:

- p99 latency tăng vì batch chờ đủ phần tử;
- một số request timeout khiến histogram chỉ còn các request thành công nhanh;
- queue tích tụ khi offered rate vượt capacity;
- ghi dữ liệu trễ hoặc mất do chính sách drop/reject mới;
- thời gian xử lý mỗi record giảm nhưng serialization/commit chậm đi.

| Metric | Cần định nghĩa |
|---|---|
| **Offered rate** | Tổng công việc nguồn phát đến |
| **Accepted rate** | Công việc hệ thống đã nhận |
| **Success throughput** | Công việc hoàn thành đúng hợp đồng/giây |
| **Latency end-to-end** | Từ thời điểm đến/enqueue cho tới điểm hoàn thành được định nghĩa |
| **p50/p95/p99** | Phân vị trên mẫu nào, bao nhiêu quan sát, loại lỗi/timeout xử lý thế nào? |
| **Backlog và queue wait** | Bao nhiêu việc đang chờ, mất bao lâu trước khi chạy? |
| **Resource budgets** | Peak memory, CPU, I/O, GC và worker contention |

**Percentile không cộng tuyến tính:** p99 của queue và p99 của service không cộng thành p99 end-to-end. Cần đo từng request từ đúng mốc. Nếu load generator gửi request mới chỉ sau khi response cũ hoàn thành, hãy xét **coordinated omission** nếu workload thật có lịch đến độc lập.

### Ví dụ quyết định có nhiều tiêu chí

Giả sử **số liệu minh họa** trên một workload:

| Phương án | Success throughput | p99 E2E | Peak RSS | Correctness |
|---|---:|---:|---:|---|
| Baseline | 20.000 records/s | 180 ms | 350 MiB | PASS |
| FastKernel A | 26.000 records/s | 190 ms | 360 MiB | PASS |
| Pool B | 25.000 records/s | 155 ms | 900 MiB | PASS |
| SkipValidate C | 31.000 records/s | 120 ms | 340 MiB | **FAIL** |

Nếu hợp đồng yêu cầu p99 ≤ 180 ms và bộ nhớ ≤ 512 MiB, **không phương án nào trong A/B/C đạt cả ba tiêu chí** dù các con số throughput đều tăng. Có thể cần một tối ưu khác hoặc điều chỉnh mục tiêu qua quy trình ra quyết định nghiệp vụ. Không hợp thức hóa C vì “rất nhanh”.

## 23. Viết benchmark có kiểm tra đúng và đo cùng phạm vi

Một harness đơn giản có thể làm rõ khác biệt giữa **benchmark kernel** và **benchmark đường đầy đủ**. Đoạn TypeScript dưới dùng các hàm `packStable`, `packWrong` và `referenceRows` đã định nghĩa trước đó; trong project thực, các snippet thuộc cùng module hoặc được import phù hợp.

```ts
import { performance } from "node:perf_hooks";

type BenchResult = Readonly<{
  label: string;
  operations: number;
  elapsedMs: number;
  operationsPerSecond: number;
  checksum: number;
}>;

function benchPacked(
  label: string,
  operation: () => Packed,
  warmup: number,
  runs: number
): BenchResult {
  if (!Number.isSafeInteger(warmup) || warmup < 0 ||
      !Number.isSafeInteger(runs) || runs <= 0) {
    throw new Error("Invalid benchmark iterations");
  }

  let checksum = 0;
  for (let i = 0; i < warmup; i++) {
    const out = operation();
    checksum += out.ids.length;
  }
  const start = performance.now();
  for (let i = 0; i < runs; i++) {
    const out = operation();
    checksum += out.ids.length;
  }
  const elapsedMs = performance.now() - start;
  if (!(elapsedMs > 0) || !Number.isFinite(checksum)) {
    throw new Error("Invalid benchmark timing");
  }
  return {
    label,
    operations: runs,
    elapsedMs,
    operationsPerSecond: runs / (elapsedMs / 1000),
    checksum
  };
}

const data: Slots = {
  ids: Int32Array.from([10, 20, 30, 40, 50]),
  values: Float64Array.from([0, NaN, 2, 0, 9]),
  active: Uint8Array.from([1, 0, 1, 1, 1])
};

// Đúng đắn là cổng chặn trước phép đo:
assert.deepStrictEqual(
  unpack(packStable(data)),
  referenceRows(data)
);
assert.notDeepStrictEqual(
  unpack(packWrong(data)),
  referenceRows(data)
);

const result = benchPacked("stable pack", () => packStable(data),
  100, 1000);
console.log(result);

// KHÔNG đưa packWrong vào bảng so tối ưu:
// nó bỏ phần tử hợp lệ có value=0.
```

**Giới hạn:** input năm slot là **test correctness**, không đại diện performance. Benchmark nghiêm túc cần hàng nghìn/hàng triệu slot tùy máy, N/mật độ/phân bố khác nhau, nhiều lần chạy độc lập, tránh GC/JIT bias và measure theo đúng scope. Hàm `benchPacked` đếm **lượt pack/giây**, không phải request/s hay record/s của dịch vụ. `checksum` giúp kết quả được quan sát nhưng không đảm bảo compiler không tối ưu mọi đường code không cần thiết; nên dùng công cụ benchmark chuyên dụng khi cần kết luận chính xác.

## 24. Benchmark công bằng: cùng input, cùng chức năng, cùng phạm vi

Một phép đo có thể thiên lệch mà không cố ý:

| Sai lệch | Kết luận sai dễ xuất hiện | Cách khắc phục |
|---|---|---|
| A có validation, B không | B nhanh hơn vì làm thiếu việc | So end-to-end cùng security/shape contract; có thể đo riêng validation |
| A copy output, B trả view tạm | B ít allocation | Kiểm tra ownership và thời gian sống; so cùng output contract |
| A xử lý 100% nguồn, B bỏ lỗi | B nhiều record/s | Báo accepted, rejected, completed-success; so coverage |
| A mới chạy cold, B đã warm | B nhanh nhờ JIT/cache | Warm-up độc lập, đảo thứ tự, nhiều process/fork |
| A test random mask, B all-active | B ít branch miss | Cùng seed, N, K/N và phân bố mask |
| A dữ liệu lớn, B vừa L1 cache | B nhanh vì working set nhỏ | So cùng input size và tái sử dụng |
| A chứa conversion, B kernel-only | B nhanh vì bỏ chi phí | Cùng đường end-to-end hoặc tách nhãn rõ |
| A có output verification, B không | B ít tốn thời gian test | Tách correctness suite khỏi khoảng đo hoặc đo cùng instrumentation |
| A chạy 1 core, B nhiều core | B có tài nguyên nhiều hơn | Báo threads, CPU time, energy và cost khi cần |
| B chạy khi máy rảnh, A khi bận | B thắng do môi trường | Nhiều run, thu thông tin tải nền/hardware |

**Mục tiêu không phải ép mọi phép đo giống hệt** — microbenchmark kernel-only vẫn có ích. Mục tiêu là ghi **đúng nhãn phép đo** và tránh dùng kết quả của một phép đo hẹp để kết luận về một mục tiêu rộng.

### Chọn metric theo ứng dụng

- **Batch ETL:** records/s hoàn thành hợp lệ, wall time toàn job, completeness, peak memory, retry cost.
- **API realtime:** p95/p99 end-to-end, tỷ lệ timeout/lỗi, throughput tại offered rate mục tiêu, CPU/RSS.
- **Simulation ECS:** time/tick, deadline misses, xác định theo snapshot, allocation rate, component mapping.
- **Storage:** bytes ghi bền vững/s, read/write amplification, latency commit, consistency/durability.
- **Analytics:** time/query, exact/approx semantics, memory/I/O spill và error bounds.

**Không có một metric chung đủ cho mọi workload.** Ngay trong cùng hệ thống, hot loop và endpoint có thể tối ưu theo tiêu chí khác nhau.

## 25. Property-based và metamorphic tests: bảo vệ contract với dữ liệu đa dạng

Một bộ fixture nhỏ bắt được lỗi dễ thấy, nhưng khó bao phủ nhiều kích thước và mask. Hãy thêm phép sinh dữ liệu xác định theo seed:

```ts
function makeRandom(seedValue: number): () => number {
  let seed = seedValue >>> 0;
  return () => {
    seed ^= seed << 13;
    seed ^= seed >>> 17;
    seed ^= seed << 5;
    return (seed >>> 0) / 0x1_0000_0000;
  };
}

function generateSlots(
  count: number,
  activeProbability: number,
  seed: number
): Slots {
  if (!Number.isSafeInteger(count) || count < 0 ||
      count > 100_000 ||
      !Number.isFinite(activeProbability) ||
      activeProbability < 0 || activeProbability > 1) {
    throw new Error("Invalid generator arguments");
  }
  const rand = makeRandom(seed);
  const ids = new Int32Array(count);
  const values = new Float64Array(count);
  const active = new Uint8Array(count);
  for (let i = 0; i < count; i++) {
    ids[i] = i; // Unique, nonnegative, within int32 budget.
    active[i] = rand() < activeProbability ? 1 : 0;
    values[i] = active[i] === 1
      ? Math.floor(rand() * 201) - 100
      : NaN; // Sentinel được contract cho phép ở inactive slot.
  }
  return { ids, values, active };
}

for (const n of [0, 1, 2, 3, 31, 32, 33, 257, 4097]) {
  for (const probability of [0, 0.01, 0.5, 0.99, 1]) {
    for (const seed of [1, 7, 12345]) {
      const input = generateSlots(n, probability, seed);
      assert.deepStrictEqual(
        unpack(packStable(input)),
        referenceRows(input)
      );
    }
  }
}
```

**Cảnh báo:** đây là generator thủ công cho tập test hữu hạn, không phải thư viện property-based hoàn chỉnh có shrinking và phân phối xác suất đặc biệt. Các ca `ID trùng`, `mask=2`, `active NaN` hoặc N vượt ngân sách phải được kiểm thử **âm** riêng.

### Metamorphic relations cho compaction

Nếu hợp đồng nói inactive slot không ảnh hưởng kết quả:

1. Thêm một slot inactive vào cuối không đổi output.
2. Thay giá trị bất kỳ ở slot inactive (kể cả NaN) không đổi output.
3. Chuyển một slot sang active làm K tăng đúng một và giữ thứ tự.
4. Hoán vị input thì output theo đúng thứ tự các active slot trong input đã hoán vị.
5. Nén từng chunk theo thứ tự rồi nối kết quả phải bằng nén cả source, nếu không có rule xuyên chunk.

Thử một thuộc tính quan trọng:

```ts
const first: Slots = {
  ids: Int32Array.from([1, 2, 3]),
  values: Float64Array.from([10, NaN, 30]),
  active: Uint8Array.from([1, 0, 1])
};
const second: Slots = {
  ids: Int32Array.from([1, 2, 3]),
  values: Float64Array.from([10, Infinity, 30]),
  active: Uint8Array.from([1, 0, 1])
};
assert.deepStrictEqual(packStable(first), packStable(second));

// Sentinel inactive được phép, nhưng active phải hợp lệ.
assert.throws(() => packStable({
  ids: Int32Array.of(5),
  values: Float64Array.of(NaN),
  active: Uint8Array.of(1)
}));
assert.throws(() => packStable({
  ids: Int32Array.of(5),
  values: Float64Array.of(5),
  active: Uint8Array.of(2)
}));
```

Property test **không thay thế golden cases của nghiệp vụ**. Một implementation và oracle cùng hiểu sai luật lọc vẫn có thể pass mọi input ngẫu nhiên. Kết hợp test theo cấu trúc, quy tắc kinh doanh và các trường hợp biên có chủ đích.

## 26. Kiểm thử dữ liệu lớn mà không làm công cụ test tự OOM

Với hàng triệu hoặc hàng tỷ slot logic, việc cấp cả input, output, oracle và bản sao JSON chỉ để test có thể hết RAM. Phân biệt:

1. **Test logic metadata:** chỉ xử lý độ dài, key range và các offset lớn; không tạo buffer kích thước N.
2. **Test correctness nhỏ/vừa:** so từng phần tử với oracle và input đa dạng.
3. **Test streaming/batch:** nguồn tạo dần theo chunk, không giữ toàn bộ dataset.
4. **Test integration thật:** đọc file/DB hoặc cấp buffer thật trong ngân sách.
5. **Stress/performance:** đo memory/time trên hạ tầng đại diện, có giới hạn và kịch bản lỗi.

Một phép tính index có thể được kiểm tra với N lớn hơn capacity của typed array mà không cấp phát:

```ts
type Range = Readonly<{ start: number; end: number }>;

function chunkRanges(
  total: number,
  size: number,
  maxRanges = 100_000
): Range[] {
  if (!Number.isSafeInteger(total) || total < 0 ||
      !Number.isSafeInteger(size) || size <= 0 ||
      !Number.isSafeInteger(maxRanges) || maxRanges < 0 ||
      Math.ceil(total / size) > maxRanges) {
    throw new Error("Invalid chunk plan");
  }
  const ranges: Range[] = [];
  for (let start = 0; start < total;) {
    const end = start + Math.min(size, total - start);
    ranges.push({ start, end });
    start = end;
  }
  return ranges;
}

function validateCoverage(total: number, ranges: ReadonlyArray<Range>) {
  if (!Number.isSafeInteger(total) || total < 0) {
    throw new Error("Invalid total");
  }
  let nextStart = 0;
  for (const range of ranges) {
    if (!Number.isSafeInteger(range.start) ||
        !Number.isSafeInteger(range.end) ||
        range.start !== nextStart || range.end <= range.start ||
        range.end > total) {
      throw new Error("Gap, overlap or invalid range");
    }
    nextStart = range.end;
  }
  if (nextStart !== total) throw new Error("Incomplete coverage");
}

const large = 2 ** 32 + 17;
const ranges = chunkRanges(large, 2 ** 30);
validateCoverage(large, ranges);
assert.deepStrictEqual(chunkRanges(0, 100), []);
assert.deepStrictEqual(chunkRanges(1, 100), [
  { start: 0, end: 1 }
]);
assert.throws(() => chunkRanges(100, 0));
assert.throws(() => chunkRanges(1_000_001, 1));
```

**Đây chỉ là test kế hoạch phân chunk.** Một implementation thật có thể viết sai output hoặc xảy ra race dù ranges cover đủ. Ví dụ đã đặt `maxRanges` để từ chối số lượng range vượt ngân sách; production còn cần giới hạn task đang chạy và bộ nhớ buffer. Với một nguồn thực sự lớn, có thể phát range theo demand bằng iterator thay vì vật hóa toàn bộ range list.

## 27. Code review một tối ưu nên đòi hỏi bằng chứng gì?

Một pull request nói “nhanh hơn 25%” nên kèm ít nhất:

| Phần | Bằng chứng |
|---|---|
| **Mục tiêu** | Chậm ở đâu, yêu cầu nào chưa đạt, tại sao đoạn này được chọn? |
| **Thay đổi** | Data layout, algorithm, mutation/ownership, vectorization, validation thay đổi gì? |
| **Hợp đồng** | Điều gì phải giữ nguyên? Có trường hợp sai số hoặc order được phép thay không? |
| **Correctness** | Golden/reference tests, invariants, negative/boundary/concurrency cases |
| **Benchmark** | Source revision, hardware/runtime, N/K, dataset seed, warm-up, runs, metric units |
| **Chi phí bị thêm** | Conversion, allocation, cache index, synchronization, pool retention |
| **Ảnh hưởng sản phẩm** | E2E latency, throughput thành công, error rate, memory peak và SLO |
| **Bảo trì** | Tài liệu layout, tests cho assumptions và vị trí tối ưu được cô lập |
| **Rollout** | Feature flag nếu có, canary, monitoring, rollback/forward-fix |

Không nhất thiết mọi PR phải có một báo cáo khoa học dài. Nhưng **độ sâu bằng chứng phải tương xứng rủi ro**: thay một vòng lặp hiển thị đơn giản khác với thay cách tính giá, hệ ECS realtime hoặc pipeline thanh toán nhiều triệu bản ghi.

### Câu hỏi review đặc biệt hiệu quả

“Nếu code mới nhanh hơn vì **không làm một phần công việc cũ**, test nào sẽ bắt điều đó?” Đây là cách rất ngắn để phát hiện benchmark không công bằng.

“Nếu hot path trở thành bottleneck khác sau khi triển khai, liệu thiết kế mới vẫn dễ sửa?” Câu hỏi này nhắc rằng maintainability là một **khả năng thích nghi** quan trọng, không chỉ phong cách code.

## 28. Cô lập tối ưu: contract rõ ở bên ngoài, kernel nhanh ở bên trong

Một phương án thực dụng:

```mermaid
flowchart LR
    A["API/Domain DTO có type"] --> B["Boundary validation"]
    B --> C["Immutable trusted snapshot"]
    C --> D["Adapter ánh xạ AoS → SoA/Chunk"]
    D --> E["Fast kernel có invariant rõ"]
    E --> F["Verify/normalize result"]
    F --> G["API/Domain result"]
```

Giữ kernel tối ưu trong một module có:

- Tên schema/column và đơn vị rõ.
- Input preconditions viết bằng văn bản và test.
- Ownership và thời gian sống buffer.
- Reference implementation đơn giản cùng phép differential test.
- Bench harness có version/dataset.
- Public API không lộ implementation detail ngoài chủ ý.

Nếu dữ liệu ban đầu đã nằm trong layout tối ưu và được tái sử dụng nhiều lần, có thể **không cần chuyển đổi mỗi lần**. Nếu consumer khác cần object, tạo projection ở ranh giới. Điều quan trọng là **không ép toàn hệ thống từ bỏ kiểu dữ liệu để phục vụ một hot loop duy nhất**.

### Khi in-place mutation có thể hợp lệ

Không phải mọi tối ưu có mutation đều sai. Có thể chấp nhận in-place khi:

1. Buffer có một owner ghi duy nhất ở epoch hiện tại.
2. Không có reader khác cần snapshot cũ.
3. API công bố rõ nó **sửa input** hoặc trả handle cập nhật.
4. Aliasing được cấm hoặc xử lý có chủ đích.
5. Cancellation/error không để lộ trạng thái nửa cập nhật ngoài hợp đồng.
6. Test kiểm tra điều kiện trên, bao gồm nhiều worker nếu có.

Thay vì áp đặt “cấm mutation” hay “cấm copy”, hãy chọn **quy tắc ownership dễ kiểm soát và đo được**.

## 29. Triển khai thử có kiểm soát: shadow, canary và điều kiện dừng

Một benchmark ở môi trường phát triển chưa thể bao phủ:

- Phân bố input thực (đặc biệt dữ liệu thưa, cực trị, schema cũ).
- Khác biệt CPU, JIT, GC, mạng, filesystem và database.
- Concurrency, queue pressure, backpressure và dữ liệu thay đổi.
- Dữ liệu có quan hệ và yêu cầu truy vết/audit.
- Tải nền, lỗi hạ tầng, retry, cancellation.

Một kế hoạch rollout có thể gồm:

1. **Shadow/cross-check:** chạy candidate trên snapshot input phù hợp, đối chiếu output với baseline mà không tạo side effect nghiệp vụ lần hai.
2. **Canary nhỏ:** chuyển một phần traffic theo key/tenant ổn định và quan sát correctness, tail latency, errors và memory.
3. **Tăng dần:** chỉ mở rộng khi các gate không còn báo mismatch và tài nguyên còn trong ngân sách.
4. **Rollback/forward-fix:** biết khi nào nên quay về code cũ và khi nào dữ liệu cần được khôi phục/sửa.
5. **Regression:** giữ những case làm canary fail thành test tự động.

### Shadow phải dùng input/version tương thích

Nếu baseline đọc source tại version `v1` và candidate đọc version `v2` đã được cập nhật, chênh lệch không tự là bug. Cần snapshot, watermark, event sequence hoặc cơ chế so sánh cùng thế hệ dữ liệu.

**Đối với tác vụ có side effects** như gửi email, ghi tiền, thay quyền truy cập, shadow run **không được thực hiện hành động thật hai lần**. Nó nên dùng input snapshot và output mô phỏng, hoặc adapter read-only được kiểm soát.

### Ví dụ điều kiện dừng minh họa

| Tín hiệu | Điều kiện dừng/điều tra |
|---|---|
| Output mismatch | **Bất kỳ** mismatch nghiêm trọng nào về tiền/ID/quyền cần dừng và phân loại |
| Duplicate/missing record | Chặn rollout nếu vượt hợp đồng completeness; có domain yêu cầu ngưỡng 0 |
| Error/timeout | Tăng ngoài ngưỡng đã duyệt |
| p99 end-to-end | Tăng vượt budget ở mức tải mục tiêu |
| Peak RSS | Đến gần giới hạn process/container |
| GC/queue lag | Tăng có hệ thống hoặc backlog không tiêu hết |
| Audit/provenance gap | Không thể truy vết thay đổi quan trọng |

**Ngưỡng thực tế phải được nhóm sở hữu sản phẩm xác định trước**. Không dùng một bảng ví dụ để quyết định lỗi chấp nhận được trong một hệ thống tài chính hoặc an toàn.

## 30. Rollback một tối ưu dữ liệu không phải lúc nào cũng là đổi feature flag

Nếu tối ưu chỉ thay cách tính trong memory và giữ input/output format, rollback code có thể đơn giản. Nhưng nếu tối ưu đã:

- đổi schema lưu trữ;
- chuyển từ binary64 sang binary32 và làm mất precision;
- compact/đổi mapping ID;
- bỏ field hoặc loại record theo policy mới;
- nhận writes chỉ theo format mới;
- tạo kết quả side effect đã commit;

thì **không thể bảo đảm khôi phục bằng cách chạy phép nghịch đảo**. Một phép nén mất thông tin hoặc ghi dữ liệu sai có thể cần replay từ snapshot nguồn được giữ hợp lệ, migration sửa chữa, đối soát lại và audit.

### Phân biệt ba hành động

| Hành động | Khi nào |
|---|---|
| **Rollback code/routing** | Đường dữ liệu cũ vẫn tương thích, không mất writes mới |
| **Discard staging / chạy lại** | Output chưa công bố, nguồn snapshot và manifest còn có |
| **Forward-fix có truy vết** | Dữ liệu mới đã được ghi/tiêu thụ, không có phép nghịch đảo an toàn |

Với dữ liệu quan trọng, mỗi migration hoặc optimization có side effect nên ghi:

```text
changeId
codeVersion
inputSnapshot / sourceWatermark
schemaVersion
mappingRuleVersion
resultDigest / verificationReport
cutoverEpoch
owner / approval
```

Những metadata này phục vụ truy vết, nhưng phải tuân theo quyền truy cập và retention; không lưu PII/secret thừa thãi chỉ vì muốn debug.

**Một chi phí rollback không thể chấp nhận có thể là lý do từ chối tối ưu**, dù benchmark trước triển khai đẹp.

## 31. Case study tổng hợp: “nhanh hơn 38%” nhưng không được duyệt

Giả sử một hệ thống cập nhật trạng thái 500.000 thực thể. Nhóm đề xuất thay pipeline stable compaction dùng object thành SoA branchless, kết hợp buffer pool.

**Giả thuyết:** kernel SoA giảm băng thông đọc và allocation; output vẫn tương đương baseline.

### Kịch bản đo có kiểm soát

| Đặc điểm | Cấu hình minh họa |
|---|---|
| Workload | 500.000 slot, 10% active, có active value=0 |
| Đầu vào | IDs bền vững, mask và timestamp theo snapshot |
| Phép đo | Kernel-only + full tick + end-to-end request |
| Correctness | Golden cases, ID mapping, ổn định thứ tự, dữ liệu rỗng/biên |
| Resources | Peak RSS, allocation bytes/op, GC, barrier wait |
| Tải | 1/4/8 worker, nhiều kích thước chunk |

### Kết quả **giả định**, không phải benchmark thật

| Metric | Baseline | Candidate |
|---|---:|---:|
| Kernel time | 10 ms | 6,2 ms |
| Full tick p95 | 18 ms | 19 ms |
| End-to-end p99 | 80 ms | 115 ms |
| Peak RSS | 420 MiB | 880 MiB |
| Active entity count | 50.000 | 49.992 |
| Correct order / entity mapping | PASS | FAIL |
| Buffer lease errors | 0 | 3 trong stress test |

Candidate có kernel time giảm **38%**, nhưng không qua correctness gate và có p99/memory xấu hơn. **Không được chấp nhận** chỉ vì kernel time nhỏ hơn. Những giả thuyết nên kiểm tra:

- Vì sao thiếu tám entity? Có thể bị lọc vì value=0 hoặc bỏ tail vector/chunk.
- Vì sao thứ tự sai? Có swap-remove hoặc scatter offset sai?
- Vì sao p99 tăng? Có thể thêm conversion, queue wait, pool lock hoặc GC.
- Vì sao peak RSS tăng? Buffer pool giữ backing memory lâu hơn?
- Vì sao lease errors? Có consumer còn đọc buffer đã trả pool?

### Hướng sửa theo từng nguyên nhân

1. Khôi phục **correctness** bằng stable mask-based filtering và count verification.
2. Sửa ownership với lease/version, không công bố output trước barrier.
3. Cô lập SoA hot kernel, giảm conversion bằng cách tái sử dụng trusted layout **khi hợp đồng cho phép**.
4. Đặt pool idle-byte budget, quan sát memory sau tải đỉnh.
5. Benchmark lại với error/timeout và p99 trên input đại diện.
6. Chỉ xem xét rollout khi đáp ứng **đồng thời** correctness, E2E budget và memory budget.

Một tối ưu phù hợp có thể giữ **một phần** ý tưởng mới — ví dụ SoA cho hot path nhưng không dùng pool chung — thay vì chọn “giữ toàn bộ” hoặc “xóa toàn bộ”. Đó là cách cân bằng DOP và DOD thực dụng.

## 32. Những ngộ nhận cần tránh

**“Nhanh hơn 30% là đủ để merge.”** Không nếu output, side effects, tài nguyên hoặc SLO thay đổi theo cách không được chấp nhận.

**“Bỏ phần tử có giá trị 0 giúp xử lý sparse nhanh hơn.”** Không nếu 0 hợp lệ. Presence phải dựa vào mask/schema.

**“Tổng khớp nghĩa là mọi entity khớp.”** Không. Có thể mất record này và lặp record khác hoặc tráo ID.

**“Một sort không stable luôn thay được sort stable.”** Không khi thứ tự của phần tử có khóa bằng nhau có ý nghĩa.

**“Float32 chỉ giúp dùng ít RAM, không đổi kết quả.”** Sai. Precision và range khác, phải có tolerance/contract.

**“Dùng bitwise để ép integer cho nhanh là an toàn.”** Không với ID/offset lớn vượt signed 32-bit.

**“Bỏ validation trong hot loop là giống bỏ validation ở API.”** Không. Có thể chuyển validation tới trusted boundary, nhưng không được xóa hợp đồng.

**“Có type là đủ để tin JSON từ mạng.”** Không. Runtime decoder/validator vẫn cần thiết.

**“Readonly TS bảo đảm không có mutation.”** Không. Typed array và alias vẫn mutable; cần ownership.

**“Zero-copy không làm thay đổi API.”** Có thể làm output phụ thuộc lifetime của input/pool; đây là khác biệt quan trọng.

**“ECS dense index chính là entity ID.”** Không. Swap-remove và generation làm hai khái niệm khác nhau.

**“Bỏ barrier chỉ tăng tốc, không ảnh hưởng kết quả.”** Không. Nó có thể công bố output chưa hoàn chỉnh hoặc tạo race.

**“Có nhiều worker thì throughput sẽ tăng tương ứng.”** Không. CPU, memory bandwidth, lock và queue có thể bão hòa.

**“Không có log nghĩa là code sạch và nhanh.”** Không. Mất khả năng truy vết; log phải có mức độ và quyền phù hợp.

**“Không có lỗi trong dữ liệu mẫu nên không cần negative test.”** Không. Input production có thể sai schema, thiếu, trùng hoặc quá lớn.

**“Một lần benchmark với N=100 đủ chứng minh scalability.”** Không. Working set, density và runtime thay đổi với N.

**“GC heap delta bằng số byte cấp phát.”** Không. Allocation, live heap và RSS là các đại lượng khác.

**“p99 thấp trên success đủ chứng minh trải nghiệm tốt.”** Không nếu timeout/drop tăng và các request lỗi không được tính/đánh giá.

**“Kết quả microbenchmark là end-to-end performance.”** Không nếu bỏ import/export, validation, I/O hoặc queue.

**“Có thể cộng p99 của các pha để ra p99 tổng.”** Không. Percentile của tổng cần đo trực tiếp.

**“SoA, SIMD, batch luôn tốt hơn object/AoS.”** Không. Phụ thuộc workload và chi phí conversion/ownership.

**“Một thay đổi khó đọc nhưng nhanh hơn 1% luôn đáng.”** Không. Xem độ ổn định số đo, tầm quan trọng của nút thắt và chi phí bảo trì.

**“Có thể rollback mọi phép thay layout bằng chạy transform ngược.”** Không nếu dữ liệu đã bị mất hoặc writes mới không biểu diễn được bằng schema cũ.

**“Đã deploy rồi thì lỗi correctness nhỏ có thể để sau.”** Không đối với invariant quan trọng. Cần điều kiện dừng và sửa có kiểm chứng.

## 33. Bài tập và tình huống áp dụng

### Tình huống A — Value=0 biến mất sau tối ưu

Một phép nén lấy record active nhưng code mới dùng `if (value)` vì benchmark nhanh hơn. Input có nhiều vị trí đúng bằng 0; số phần tử output giảm.

> **Gợi ý:** So theo active mask, không theo truthiness. Test K, danh sách ID, thứ tự và active zero ở đầu/giữa/cuối. Coi phiên bản mới là FAIL trước khi so thời gian.

### Tình huống B — Cộng tiền nhanh nhưng bỏ refund

Nhóm thêm `if (amount > 0)` để tối ưu bảng tổng hợp, làm số tiền âm của refund bị bỏ qua. Dashboard vẫn tăng thông lượng.

> **Gợi ý:** Đây là thay đổi nghiệp vụ sai. Khôi phục định nghĩa tổng đúng theo loại nghiệp vụ và đơn vị; thêm golden cases charge/refund, kiểm tra tổng đối soát.

### Tình huống C — Float32 làm giá trị sai ngoài tolerance

Vị trí của một simulation chuyển từ float64 sang float32. Ở test nhỏ sai số rất ít, nhưng sau nhiều tick quỹ đạo lệch quá giới hạn.

> **Gợi ý:** Đặt tolerance/long-run invariant do domain phê duyệt; thử N, số tick, giá trị cực trị, tích lũy lỗi và so scalar reference. Chỉ chấp nhận nếu thuộc kiểu tối ưu xấp xỉ có contract.

### Tình huống D — Mất ID vì int32

Một ID backend bằng `2^32+1` được lưu qua `Int32Array`, đọc lại thành 1. Benchmark nói dùng int32 tiết kiệm hơn 50% storage.

> **Gợi ý:** Lợi ích storage không bù mất identity. Dùng stable dictionary mapping tới dense offset hoặc representation ID đủ miền; test round-trip nhiều giá trị biên.

### Tình huống E — Đổi stable thành unstable

Hệ thống replay sự kiện theo thứ tự thời gian. Nhóm dùng swap-with-last để xóa nhanh bản ghi không hợp lệ, làm đảo thứ tự những sự kiện còn lại.

> **Gợi ý:** Stable order là phần hợp đồng. Dùng stable compaction hoặc thay đổi hợp đồng/logic replay có kiểm chứng; không chỉ so count hay tổng.

### Tình huống F — Zero-copy view bị thay đổi sau trả kết quả

Một API trả view trỏ vào pool; producer ghi lô mới trước khi consumer đọc xong. Dữ liệu trả cho client thỉnh thoảng đổi ngẫu nhiên.

> **Gợi ý:** Định nghĩa lease/ownership và ACK, copy nếu cần snapshot, kiểm thử reuse/hủy/retry đồng thời. Không chấp nhận chỉ vì số allocations/s giảm.

### Tình huống G — ECS bỏ generation check

Để giảm một nhánh, code chỉ dùng dense index của handle. Sau khi entity cũ bị xóa và slot tái sử dụng, thao tác cập nhật ghi sang entity khác.

> **Gợi ý:** Giữ generation/world/ID validation tại ranh giới truy cập hoặc chứng minh protocol trusted handle tương đương. Test stale handles và structural change.

### Tình huống H — Parallel prefix chưa có barrier

Một worker tính xong `count` chậm hơn các worker khác. Prefix sử dụng số 0 cũ, làm output chunks chồng lấn.

> **Gợi ý:** Barrier sau count, prefix exclusive theo thứ tự chunk, scatter vào dải độc quyền, barrier trước publish. Test delay/worker failure và no-gap/no-overlap.

### Tình huống I — Parser bỏ validation để nhanh hơn

Sau thay đổi, raw JSON thiếu `currency` được mặc định gán USD; hệ thống xử lý nhanh hơn vì không ném lỗi.

> **Gợi ý:** Đây là sai hợp đồng hoặc silent data fabrication. Giữ validation và policy sửa lỗi tại trust boundary; không dùng default nếu không có căn cứ nghiệp vụ.

### Tình huống J — Histogram chỉ tính request thành công

Ứng viên B có p99 thành công giảm từ 140 còn 90 ms, nhưng timeout tăng từ 0,2% lên 5%. Báo cáo gọi B là “cải thiện trải nghiệm”.

> **Gợi ý:** Tính success/error/rejection, latency tới timeout và offered rate. Có thể B loại những request khó khỏi histogram. Ra quyết định theo SLO end-to-end.

### Tình huống K — Buffer pool vượt RAM

Ứng dụng giữ 300 buffer 4 MiB để tránh cấp phát lại, nhưng container chỉ có 1 GiB RAM.

> **Gợi ý:** Payload idle đã khoảng 1,2 GiB, chưa kể overhead. Pool cần ngân sách/chính sách thu nhỏ, stress test OOM, đo peak RSS. Đừng ưu tiên allocation rate hơn sống còn của process.

### Tình huống L — Lợi ích kernel bị conversion xóa sạch

Hot scan AoS mất 8 ms, SoA mất 4 ms, nhưng import/export tốn 7 ms và chỉ có một lần scan/request.

> **Gợi ý:** AoS ~8 ms so với SoA ~11 ms theo mô hình đơn giản. Đo end-to-end, cân nhắc chỉ chuyển layout cho những trường hợp dữ liệu được dùng lại nhiều lượt.

### Tình huống M — Benchmark không dùng output

Một microbenchmark lặp phép tính nhưng bỏ hoàn toàn kết quả. JIT/optimizer có thể giảm hoặc loại những phép tính không quan sát được.

> **Gợi ý:** Dùng output/checksum có kiểm soát, benchmark framework và kiểm tra kết quả độc lập; tránh đổi work unit giữa hai biến thể.

### Tình huống N — Refactor thành mảng vô danh để tăng tốc

Một hệ thống có DTO có tên trường. Nhóm đổi thành `number[][]` với comment “index 5 là status”, tạo thêm hàng trăm dòng code mapping và lỗi schema.

> **Gợi ý:** Chỉ dùng layout mảng ở kernel thực sự cần, giữ contract/type và adapter tại ranh giới. Đo hiệu năng sau mapping và chi phí bảo trì.

### Tình huống O — Shadow run gây side effect hai lần

Để so code cũ/mới, nhóm chạy cả hai đường trên request thanh toán thật, khiến mỗi đường gửi một lệnh ghi tiền.

> **Gợi ý:** Shadow trên snapshot và adapter read-only/dry-run, chặn side effects và đối chiếu output theo cùng version. Không bao giờ nhân đôi hành động chỉ để benchmark.

### Tình huống P — Dữ liệu đã biến đổi mất thông tin

Candidate đổi storage sang float32 và bỏ cột cũ, sau đó phát hiện sai lệch. Nhóm định rollback bằng cách cast float32 thành float64.

> **Gợi ý:** Cast ngược không khôi phục bit đã mất. Cần snapshot nguồn đủ quyền lưu, verification report và run sửa/forward-fix; kế hoạch rollback phải tính từ trước.

### Tình huống Q — Một counter đẹp hơn nhưng E2E xấu

Một candidate giảm LLC misses/record 20% nhưng tăng instructions/record và làm p99 end-to-end tăng 10%.

> **Gợi ý:** Counter là bằng chứng chẩn đoán chứ không phải mục tiêu cuối. Kiểm tra conversion, work tăng, CPU/GC/queue, rồi đo lại workload; không chốt bằng một PMU event.

### Tình huống R — Tối ưu có lợi nhỏ nhưng cost review lớn

Một mẹo JIT rút ngắn khoảng 0,5% latency của kernel không quan trọng, nhưng thêm layout đặc biệt, global flags và code phụ thuộc phiên bản runtime.

> **Gợi ý:** Tính mức ảnh hưởng end-to-end, sai số benchmark, rủi ro regression và thời gian bảo trì. Có thể giữ baseline đơn giản và tối ưu nút thắt lớn hơn.

### Tình huống S — Tối ưu batch đổi thứ tự xử lý

Pipeline gom các events có key giống nhau để tăng cache locality. Một số events cùng key được đảo thứ tự nên trạng thái cuối khác nhau.

> **Gợi ý:** Nếu phép biến đổi không giao hoán, cần xử lý theo sequence/version của mỗi key, partition có thứ tự và test replay. Không dùng throughput batch để hợp thức hóa kết quả khác.

### Tình huống T — CI chỉ test đầu vào all-active

Candidate SIMD chạy đúng khi N chia hết vector width và mọi phần tử active. Production có K=0, tail W+1 và NaN inactive, gây sai count/NaN.

> **Gợi ý:** Test N=0,1,W-1,W,W+1, K=0,1,N, nhiều mask, scalar oracle và buffer lifetime. Tốc độ chỉ đo sau correctness gate.

## 34. Mẫu ghi nhận quyết định tối ưu có thể kiểm toán

Một bản **performance decision record** giúp người đến sau biết vì sao nhóm chấp nhận một kernel phức tạp hơn:

```text
Change: <ID / commit / tác giả / ngày>
Question: <Nút thắt nào ảnh hưởng mục tiêu nào?>
Hypothesis: <Thay đổi nào được kỳ vọng cải thiện?>

Contracts preserved:
  Input schema / units / accepted values: <...>
  Output values / order / IDs: <...>
  Validation + error semantics: <...>
  Ownership + concurrency: <...>
  Exact vs tolerance: <...>

Verification:
  Reference implementation / golden fixtures: <...>
  Boundary/property/negative tests: <...>
  Scenario-specific security/integrity checks: <...>
  Failures and resolutions: <...>

Benchmark:
  Hardware / OS / runtime / flags: <...>
  Dataset version / seed / N / active density: <...>
  Warm-up / run count / histogram: <...>
  Kernel-only baseline vs candidate: <...>
  End-to-end baseline vs candidate: <...>
  Success/error/timeout: <...>
  Allocation/peak RSS: <...>
  Confidence and limitations: <...>

Maintainability:
  New invariants / layout docs: <...>
  Code complexity / API compatibility: <...>
  Reviewers and owners: <...>

Rollout:
  Canary / shadow plan: <...>
  Stop conditions: <...>
  Rollback / forward-fix: <...>

Decision: ACCEPT / REJECT / INVESTIGATE
Reason: <sự cân bằng correctness, benefit, risk và cost>
```

**Không tự điền số liệu giả thành benchmark thật**. Khi số liệu chưa có, ghi `NOT_MEASURED` hoặc `N/A` và quyết định điều kiện nào cần đo thêm. Với một thay đổi nhỏ, template có thể rút gọn; với storage migration, security-sensitive code hoặc realtime simulation, bằng chứng nên sâu hơn.

## 35. Checklist trước khi chấp nhận một tối ưu “nhanh hơn”

1. **Nêu mục tiêu sản phẩm:** p99, throughput, tick budget, memory hay cost.
2. **Biết đoạn code này chiếm bao nhiêu chi phí end-to-end** trước khi tối ưu.
3. **Xác định cùng work unit** và cùng lượng công việc hợp lệ ở baseline/candidate.
4. **Viết input/output contract** và các trường có đơn vị/precision.
5. **Nêu rõ order semantics:** stable sequence hay unordered set/multiset.
6. **Kiểm tra ID và relationship**, không chỉ tổng hay count.
7. **Kiểm tra K=0, N=0, singleton và value=0**.
8. **Thử inactive sentinel, sparse/dense mask và tail vector/chunk**.
9. **Từ chối input sai mask, lệch cột, ID trùng** theo hợp đồng.
10. **Không bỏ validation/authorization** để benchmark nhanh.
11. **Ghi ranh giới trusted data** nếu dời validation ra khỏi vòng nóng.
12. **Kiểm tra overflow** khi dùng int32/byte offset/count.
13. **Định nghĩa sai số** trước khi đổi float64→float32 hoặc reduction order.
14. **Giữ snapshot/epoch đúng** khi kết quả được tính song song.
15. **Kiểm tra barrier và no-gap/no-overlap** của output partition.
16. **Kiểm tra entity generation, persistent ID và stale handles**.
17. **Ghi ownership và lifetime** nếu chuyển từ copy sang zero-copy/view.
18. **Thử cancellation, retry và buffer reuse** để phát hiện race.
19. **Giữ lỗi/timeout/record rejection có thể quan sát**, không silent skip.
20. **Có oracle độc lập/golden fixtures**, không tự so code với chính nó.
21. **Dùng differential/property/metamorphic tests** với seed tái lập.
22. **Tách correctness suite và benchmark suite** để không đo nhầm assertion overhead.
23. **Đo cùng N, density, pattern, data version** giữa các biến thể.
24. **Ghi cùng scope benchmark:** kernel-only, conversion hay end-to-end.
25. **Tính import/export và allocation** nếu phát sinh trong đường thực.
26. **Có warm-up, nhiều process/run** và kiểm soát load/JIT/GC.
27. **Báo độ biến thiên, cỡ mẫu và đơn vị đo**, không chỉ phần trăm đẹp nhất.
28. **Phân biệt offered/accepted/success throughput**, tính lỗi/timeout.
29. **Đo p95/p99 từ đúng boundary**, không cộng p99 của từng pha.
30. **Đo allocation bytes/op bằng công cụ thích hợp**, không suy từ heap delta.
31. **Đo peak RSS, retained pool, GC và container limits**.
32. **Không suy SIMD/cache benefits chỉ từ layout**, xác minh khi có công cụ.
33. **Đánh giá conversion amortization/Amdahl**, tránh tối ưu phần không đáng kể.
34. **Cô lập code phức tạp trong hot kernel** có contract và module boundary.
35. **Tài liệu hóa layout, invariants và assumption về compiler/runtime**.
36. **Review chi phí bảo trì, sự linh hoạt khi thay schema và khả năng debug**.
37. **Nếu kết quả khác, phân loại thay đổi sản phẩm** thay vì gọi optimization.
38. **Có shadow/canary không nhân đôi side effects**, đối chiếu cùng snapshot.
39. **Định nghĩa stop conditions và rollback/forward-fix** trước rollout.
40. **Giữ test regression và decision record** sau khi tối ưu được chấp nhận.

## Kết luận

**Đánh đổi tính đúng đắn hoặc khả năng bảo trì chỉ vì một phép đo nhanh hơn** là một lỗi tư duy: nó đặt một con số ngoài bối cảnh lên trên công việc thực sự mà hệ thống phải hoàn thành. Tối ưu theo DOP phải bảo vệ **schema, hợp đồng, danh tính, thứ tự, đơn vị, phạm vi sai số và side effects**; tối ưu theo DOD phải cân nhắc **layout, locality, ECS, batch, SIMD và quyền sở hữu buffer** trên dữ liệu cùng semantics.

Một kết quả kernel-only nhanh hơn có thể là tín hiệu tốt để nghiên cứu tiếp, nhưng chỉ có giá trị triển khai khi **correctness gate đã pass**, end-to-end performance tốt hơn trên workload đại diện, tài nguyên nằm trong ngân sách và rủi ro bảo trì được chấp nhận có chủ đích. Nếu tối ưu cần làm kết quả bớt chính xác hoặc thay đổi behavior, hãy đưa nó qua quy trình **thay đổi hợp đồng/thiết kế sản phẩm**, không ngụy trang dưới nhãn performance. **Tối ưu bền vững là làm đúng công việc với chi phí thấp hơn, đồng thời giữ hệ thống đủ rõ ràng để kiểm chứng, vận hành và tiếp tục phát triển.**





