# Giữ tính đúng đắn và chi phí bảo trì trong tiêu chí lựa chọn

> **Chương:** Đo hiệu năng  
> **Module:** DATA_ORIENTED_PROGRAMMING — tư duy lập trình lấy dữ liệu làm trung tâm: biểu diễn rõ hợp đồng dữ liệu, giảm trạng thái biến đổi không cần thiết, tách xử lý khỏi mô hình dữ liệu; đồng thời cân nhắc cách bố trí bộ nhớ, locality, ECS, xử lý theo lô và SIMD. Bài này giải thích cách ra quyết định tối ưu hiệu năng mà **không đánh đổi tính đúng đắn hoặc tạo chi phí bảo trì không tương xứng**.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích vì sao một phiên bản nhanh hơn trong microbenchmark vẫn có thể là lựa chọn kém hơn cho sản phẩm.
2. Viết **hợp đồng đúng đắn** và chọn các bất biến không được phá vỡ trước khi tối ưu.
3. Phân biệt tiêu chí **bắt buộc (hard constraints)** với tiêu chí **có thể đánh đổi (trade-offs)**.
4. Đo throughput, latency p50/p95/p99, allocation, GC, peak memory và chi phí đầu cuối trên cùng workload.
5. Tránh so hai implementation không tương đương về dữ liệu, precision, validation, lỗi, thứ tự hoặc side effects.
6. Dùng reference implementation, unit/property/metamorphic tests và differential testing làm correctness gate.
7. Định lượng speedup, phần thời gian được tối ưu theo Amdahl, độ nhiễu đo và độ nhạy theo dữ liệu.
8. Nhận diện chi phí bảo trì do code phức tạp, coupling, versioning, ownership, kiểm thử, debugging và vận hành.
9. Thiết kế bảng quyết định có ràng buộc, trọng số minh bạch và mức độ tin cậy của bằng chứng.
10. Lập kế hoạch thử nghiệm, rollout, giám sát, fallback và tiêu chí loại bỏ tối ưu.
11. Áp dụng cách đánh giá với AoS/SoA, typed arrays, ECS, batch, SIMD, buffer pooling, cache và serialization.
12. Trình bày quyết định thành hồ sơ ngắn mà nhóm khác có thể tái lập và bảo trì.

## 2. Tối ưu là bài toán lựa chọn dưới ràng buộc

Giả sử một nhóm có ba phiên bản xử lý một triệu sự kiện:

- **A:** Code `map`/`filter`/`reduce` dễ hiểu, đáp ứng mọi yêu cầu.
- **B:** Một vòng lặp thủ công, ít allocation trung gian hơn.
- **C:** Chuyển sang SoA/typed arrays, sử dụng SIMD hoặc batch chuyên biệt.

Nếu phép đo chỉ cho thấy “C nhanh nhất”, kết luận vẫn thiếu những câu hỏi quan trọng:

- C có trả cùng tập kết quả không?
- C có làm tròn số tiền hoặc bỏ phần tử cuối mảng không?
- Thời gian chuyển dữ liệu từ DTO sang SoA đã được tính chưa?
- Peak memory, p99 latency, lỗi retry và lỗi dữ liệu có tăng không?
- Nhóm phát triển có thể debug, sửa schema và triển khai C an toàn trong hai năm tới không?
- Lợi ích có lớn ở workload thật hay chỉ ở input ngắn, luôn nằm trong cache của CPU?

**Lựa chọn tốt là phiên bản thỏa hợp đồng và ràng buộc vận hành, sau đó cho lợi ích có thể chứng minh lớn hơn tổng chi phí và rủi ro phát sinh.**

### 2.1. Không có một “điểm hiệu năng” duy nhất

| Trục đánh giá | Đại lượng | Ví dụ |
| --- | --- | --- |
| Correctness | Count, ID, giá trị, thứ tự, lỗi, concurrency semantics | Không được sai một event |
| Latency | p50, p95, p99, worst-case theo workload | p99 phải dưới ngưỡng SLO |
| Throughput | Events/s, requests/s tại giới hạn tài nguyên | 50.000 events/s |
| CPU | CPU time/event, CPU utilization khi tải ổn định | Giảm 20% CPU |
| Memory | Peak RSS, heap, external buffers, retained set | Phải nằm trong limit |
| Allocation/GC | Allocated bytes/event, GC time | Giảm pressure hot path |
| Băng thông/I/O | Wire bytes, disk writes, DB operations | Giảm chi phí truyền |
| Bảo trì | Complexity, tests, debugging, integration, ownership | Thêm 3 lớp adapter |
| Rủi ro | Race, aliasing, precision loss, rollout/rollback | Stale view trong async |
| Chi phí vận hành | Telemetry, incident response, migrations | Tăng số đường xử lý cần hỗ trợ |

Không cộng tất cả cột thành một điểm khi chưa định nghĩa ngưỡng bắt buộc và đơn vị. Một số tiêu chí là **điều kiện loại**: phiên bản sai kết quả hoặc không đáp ứng quota bộ nhớ không thể được cứu bằng điểm throughput cao.

### 2.2. Lợi ích kỹ thuật và mục tiêu sản phẩm

Ví dụ, giảm 10% CPU có giá trị nếu:

- CPU đang là nút thắt;
- giúp đáp ứng thông lượng hoặc giảm tài nguyên phải dùng;
- không tăng tail latency và memory;
- không đòi đội vận hành gánh thêm rủi ro bất hợp lý.

Nếu bottleneck là truy vấn database và CPU kernel chỉ chiếm 2% request, 10% nhanh hơn tại kernel có thể không thay đổi đáng kể cảm nhận của người dùng.

## 3. Định nghĩa tính đúng đắn trước khi định nghĩa “nhanh”

Một phép đo hiệu năng chỉ có ý nghĩa khi hai ứng viên thực hiện **cùng nhiệm vụ có thể quan sát**.

### 3.1. Những gì có thể thuộc hợp đồng

- **Giá trị:** các trường được tính đúng, cùng đơn vị, cùng độ chính xác.
- **Số lượng:** cardinality đúng theo map/filter/group/split/join.
- **Định danh:** output liên kết đúng input ID; không trùng hoặc mất event.
- **Thứ tự:** phải giữ nếu API yêu cầu; được phép thay nếu hợp đồng coi unordered.
- **Missing/null/unknown:** các trường hợp được xử lý theo schema.
- **Lỗi:** validation failure, overflow, unsupported version và partial failure được xử lý tương đương.
- **Side effects:** database writes, event publishes, metrics nghiệp vụ và retries không bị nhân đôi.
- **Concurrency:** kết quả tuân theo snapshot, transaction và idempotency đã cam kết.
- **Bảo mật:** không bỏ xác thực hoặc kiểm tra input để nhanh hơn.
- **Tài nguyên:** không giữ buffer sau lifecycle, không vượt quota.

### 3.2. “Nhanh hơn” bằng cách bỏ công việc là sai so sánh

Ví dụ baseline:

```ts
function processRecords(
  raw: readonly unknown[]
): readonly ValidRecord[] {
  return raw.map(decodeAndValidate);
}
```

Ứng viên tối ưu:

```ts
function processRecordsFast(
  raw: readonly unknown[]
): readonly ValidRecord[] {
  return raw as ValidRecord[];
}
```

Ứng viên “nhanh” bỏ validation ở boundary, có thể tạo data corruption hoặc lỗi về sau. Dù số đo tốt, đây **không phải** một tối ưu semantics-preserving.

Tương tự, so kernel chạy trên typed array đã được pack với baseline phải parse JSON và tạo typed array là so hai phạm vi khác nhau. Có thể đo kernel-only để tìm nguyên nhân, nhưng phải báo thêm end-to-end.

### 3.3. Bảo toàn theo phép biến đổi

| Phép biến đổi | Count | ID | Giá trị |
| --- | --- | --- | --- |
| Map 1–1 | Giữ count | Mapping 1–1 | Theo transformation contract |
| Sort | Giữ count | Giữ multiset ID | Per-ID values không đổi |
| Filter | Count accepted + rejected = input | Mỗi source được phân loại | Tổng chỉ trên giá trị hợp lệ, hoặc đối soát cả nhóm |
| Dedup | Physical count có thể giảm | Unique key hợp đồng | Replay không cộng hai lần |
| Group | Số nhóm có thể giảm | Có provenance theo nguồn | Tổng từng group và toàn cục chính xác |
| Split | Số dòng có thể tăng | Giữ parent/child mapping | Tổng phần con bằng nguồn |
| Join 1–n | Số dòng có thể tăng | Rõ multiplicity | Tránh nhân tổng ngoài ý muốn |
| AoS↔SoA | Giữ active count | ID đi cùng mọi cột | Bảo toàn numeric representation |
| ECS spawn/destroy | Count đổi có chủ đích | Handle generation hợp lệ | Component thuộc đúng entity |
| Serialize↔decode | Theo schema | ID không đổi | Giá trị round-trip đúng miền |

Không dùng quy tắc “output length bằng input length” cho mọi pipeline. Test phải mô tả chính xác thứ được bảo toàn.

## 4. Tách correctness gate khỏi tiêu chí tối ưu có trọng số

Đặt:

\[
C(v) =
\begin{cases}
1 & \text{nếu phiên bản }v\text{ thỏa mọi hợp đồng bắt buộc}\\
0 & \text{nếu có vi phạm}
\end{cases}
\]

Chỉ so lợi ích của các ứng viên thỏa `C(v)=1`.

Một quá trình lựa chọn hợp lý:

```mermaid
flowchart TD
  A["Ứng viên tối ưu"] --> B{"Đúng semantics và invariant?"}
  B -->|Không| R["Loại hoặc sửa"]
  B -->|Có| C{"Đạt SLO / memory / security budget?"}
  C -->|Không| R
  C -->|Có| D["Benchmark cùng workload, đủ mẫu"]
  D --> E["Đánh giá công sức và rủi ro bảo trì"]
  E --> F{"Lợi ích có ý nghĩa, có thể tái lập?"}
  F -->|Không| G["Ưu tiên baseline dễ bảo trì"]
  F -->|Có| H["Canary / rollout / theo dõi / fallback"]
```

### 4.1. Vì sao không dùng weighted score để bù lỗi đúng đắn?

Một bài toán giả định cho “tính đúng đắn” 30%, “throughput” 70% có thể khiến phiên bản làm mất 0,1% sự kiện vẫn đạt điểm cao nếu nhanh gấp đôi. Điều đó không hợp lý khi mất dữ liệu là điều cấm.

Dùng **hard constraints** trước: kết quả sai, vi phạm luật hoặc lộ dữ liệu là lỗi loại, không phải trừ vài điểm. Sau khi các ứng viên đủ điều kiện, mới dùng trade-off giữa thời gian, memory, CPU, complexity và cost.

### 4.2. Correctness gate có thể có sai số cho phép

Trong mô phỏng vật lý, thay vòng lặp scalar bằng SIMD có thể tạo sai số do thứ tự phép tính. Nếu hợp đồng cho phép, gate dùng tolerance có nguồn gốc toán học và dữ liệu thử đại diện.

Trong tiền tệ, ID, count, mã trạng thái, việc bỏ/lặp event, thường phải **exact**. Không thêm epsilon để che lỗi định danh hoặc sai một đơn vị tiền nhỏ nhất.

## 5. Chi phí bảo trì là gì và đo thế nào?

Chi phí bảo trì không chỉ là số dòng code. Nó là tổng công sức và rủi ro để tiếp tục thay đổi, sửa lỗi và vận hành giải pháp trong vòng đời sản phẩm.

### 5.1. Các thành phần

| Thành phần | Câu hỏi | Tín hiệu quan sát |
| --- | --- | --- |
| **Độ phức tạp hiểu code** | Người mới có hiểu đúng invariants không? | Thời gian review/onboarding, số điểm branch |
| **Độ phức tạp thay đổi schema** | Thêm một field cần sửa bao nhiêu nơi? | Số adapter, serializer, test fixtures |
| **Chi phí kiểm thử** | Có thêm concurrency/ownership states? | Test matrix và regression time |
| **Debuggability** | Khi p99 tăng hoặc data sai, có truy được nguyên nhân? | Tracing, logs, deterministic repro |
| **Độ phụ thuộc** | Có khóa vào runtime/hardware/compiler? | Build variants, platform compatibility |
| **Chi phí release** | Có cần feature flags/canary/rollback riêng? | Runbook, gates, deployment steps |
| **Rủi ro nhân sự** | Chỉ một người hiểu custom optimizer? | Bus factor, tài liệu thiết kế |
| **Chi phí incident** | Sai một byte/ID có gây khó khôi phục? | Impact, MTTR, data repair |
| **Technical debt** | Có TODO “sửa sau” không có deadline? | Số path legacy, tiêu chí xóa |
| **Quan sát vận hành** | Có cần thêm metrics/profiling? | Instrumentation và tài nguyên |

### 5.2. Không tuyệt đối hóa một chỉ số

Số dòng code ít không luôn dễ bảo trì: một loop SIMD intrinsics khó đọc có thể ngắn hơn một pipeline khai báo. Cyclomatic complexity có ích để phát hiện nhánh phức tạp nhưng không đo trọn độ khó ownership hoặc schema evolution.

Ngược lại, code dài hơn do validate và giải thích invariants có thể **dễ bảo trì hơn**, dù thêm nhiều dòng.

### 5.3. Đặt rủi ro thành công việc cụ thể

Thay vì ghi “SoA phức tạp”, hãy chỉ ra:

- Có thêm mapping `entityId ↔ denseIndex`.
- Delete/swap-remove phải cập nhật sáu cột.
- Mọi parser/serializer phải dùng cùng active count.
- Snapshot cần barrier khi world mutate.
- Từng field cần kiểm tra alignment/precision.
- Thêm test handle generation và tail processing.

Các điều này giúp nhóm dự toán thực tế, review có mục tiêu và tạo guardrails.

## 6. Bảy câu hỏi tối thiểu trước khi sửa code cho nhanh

1. **Workload thật là gì?** Bao nhiêu dòng, field, kích thước, concurrency, phân bố ID và lỗi?
2. **Nút thắt ở đâu?** CPU compute, parser, allocation, GC, copy, I/O, lock hay queue?
3. **Hợp đồng bất biến nào áp dụng?** Count/ID/value/order/error/side effect.
4. **Baseline đã đo tin cậy chưa?** Version, hardware, warm-up, sample, p95/peak?
5. **Tối ưu thay đổi những representation nào?** Có pack/copy/grow/retention cost không?
6. **Ai sẽ vận hành và sửa đổi nó?** Schema changes, test matrix, ownership, fallback?
7. **Bằng chứng nào đủ để giữ tối ưu?** Ngưỡng lợi ích, uncertainty, regression gate, rollback?

Không cần câu trả lời hoàn hảo trước mọi thử nghiệm nhỏ. Nhưng trước khi quyết định mang thay đổi vào production, các câu hỏi phải có câu trả lời hoặc rủi ro được ghi rõ.

## 7. Tình huống xuyên bài: tổng hợp sự kiện đơn hàng

Giả sử hệ thống nhận sự kiện thanh toán. Mỗi event có `eventId` ổn định, `orderId` và `amountMinor` (số nguyên theo đơn vị nhỏ nhất của một currency duy nhất trong ví dụ).

Yêu cầu:

- Loại delivery trùng theo `eventId`.
- Không gộp các event khác nhau chỉ vì cùng `orderId`.
- Tổng hợp tiền chính xác.
- Cho phép source order không cố định nếu kết quả hợp đồng là map theo order.
- Ghi một lần cho mỗi event unique có payload nhất quán.
- Có cơ chế phát hiện cùng ID nhưng khác payload.
- Không bỏ validation vì lý do tốc độ.
- Dữ liệu raw không tin cậy phải được decode theo hợp đồng.
- Kết quả phải bền vững qua retry.

### 7.1. Domain types

```ts
type Event = Readonly<{
  eventId: string;
  orderId: string;
  amountMinor: bigint;
}>;

type Totals = ReadonlyMap<string, bigint>;

type AggregateResult = Readonly<{
  acceptedCount: number;
  replayCount: number;
  totalsByOrder: Totals;
}>;
```

Bài này dùng `bigint` cho tiền để tránh cộng dồn `number` vượt số nguyên an toàn. `bigint` không serialize được trực tiếp qua JSON theo mặc định; encoder boundary cần decimal string hoặc binary integer format có validation.

### 7.2. Tiền đề cho hàm aggregate

Hàm ở mục sau nhận event **đã validate và chuyển đổi thành Event**. Nó không thay parser hoặc idempotent database transaction. Một event khác payload nhưng cùng `eventId` là conflict; phải từ chối, không im lặng dùng giá trị đầu tiên.

### 7.3. Reference implementation dễ đọc

```ts
function sameEvent(a: Event, b: Event): boolean {
  return a.eventId === b.eventId &&
    a.orderId === b.orderId &&
    a.amountMinor === b.amountMinor;
}

function aggregateReference(
  events: readonly Event[]
): AggregateResult {
  const seen = new Map<string, Event>();
  const totals = new Map<string, bigint>();
  let replayCount = 0;

  for (const event of events) {
    if (
      event.eventId.length === 0 ||
      event.orderId.length === 0 ||
      event.amountMinor < 0n
    ) {
      throw new Error("Invalid domain Event");
    }

    const prior = seen.get(event.eventId);

    if (prior !== undefined) {
      if (!sameEvent(prior, event)) {
        throw new Error(
          "Conflicting payload for ID " + event.eventId
        );
      }
      replayCount++;
      continue;
    }

    seen.set(event.eventId, event);
    totals.set(
      event.orderId,
      (totals.get(event.orderId) ?? 0n) +
        event.amountMinor
    );
  }

  return {
    acceptedCount: seen.size,
    replayCount,
    totalsByOrder: totals
  };
}
```

Điều kiện quan sát:

- `acceptedCount + replayCount === events.length` nếu không có conflict.
- `sum(totals)===sum(unique accepted amounts)`.
- `orderId` giữ đúng association với từng event.
- Sự kiện trùng `eventId` với payload khác phải gây lỗi.
- Thứ tự iteration của Map không phải một phần hợp đồng response nếu sản phẩm không yêu cầu nó; khi serialize, có thể sort keys một cách nhất quán.

### 7.4. Những gì reference chưa làm

Nó chưa kiểm tra giới hạn batch size, input bytes, currency ID hay transaction durability. Nếu dùng production, cần lớp boundary decode, request quotas và storage idempotency. Khi so ứng viên tối ưu, **đừng bỏ các lớp đó ở chỉ một phía**.

## 8. Một ứng viên tối ưu có thể làm thay đổi semantics

Phiên bản dùng `Number` và typed arrays:

```ts
// Ví dụ cố ý SAI với tổng tiền lớn:
function fastButIncorrect(
  amounts: Float32Array
): number {
  let total = 0;

  for (let i = 0; i < amounts.length; i++) {
    total += amounts[i];
  }

  return total;
}
```

`Float32Array` giảm kích thước lưu số so với một số layout khác, nhưng có thể làm tròn từng amount. Nó cũng không giữ event IDs, order IDs hoặc logic dedup. **Không thể tuyên bố tương đương** với `aggregateReference` chỉ dựa trên throughput cao.

### 8.1. Khi nào tối ưu vẫn hợp lệ?

Nếu dữ liệu vốn là đo lường Float32, domain cho phép sai số và output là tổng xấp xỉ, đây có thể là kernel phù hợp. Nhưng đó là **hợp đồng khác** với tổng tiền nguyên chính xác.

Để tối ưu bài toán tiền, có thể:

- Giữ `bigint` cho tổng với event IDs nguyên vẹn.
- Tối ưu parser hoặc giảm intermediate allocations mà không thay miền số.
- Partition accepted events theo order, xử lý từng batch có idempotency.
- Dùng integer typed arrays nếu miền từng record được giới hạn và có chiến lược accumulator không overflow, nhưng phải tính conversion, endianness và cost của BigInt.
- Cải thiện query/DB path nếu profiler chỉ ra bottleneck ở I/O, không phải số học.

### 8.2. Cùng tổng nhưng sai identity

```text
Input:  (E1, O1, 100), (E2, O2, 100)
Output: (E1, O1, 100), (E1, O1, 100)
```

Count và tổng đều đúng nhưng event E2 mất. Tối ưu dedup hoặc SoA phải giữ identity mapping; chỉ so aggregate sum là chưa đủ.


## 9. Xây dựng correctness gate trước benchmark

Một correctness gate cần đủ sức phát hiện ứng viên cho ra kết quả sai dù thời gian tốt.

### 9.1. Kiểm tra kết quả tổng hợp theo key

```ts
function assertSameTotals(
  expected: Totals,
  actual: Totals
): void {
  if (expected.size !== actual.size) {
    throw new Error("Different order group count");
  }

  for (const [orderId, amount] of expected) {
    if (!actual.has(orderId)) {
      throw new Error("Missing orderId " + orderId);
    }

    if (actual.get(orderId) !== amount) {
      throw new Error("Wrong amount for " + orderId);
    }
  }
}

function assertSameAggregate(
  expected: AggregateResult,
  actual: AggregateResult
): void {
  if (
    expected.acceptedCount !== actual.acceptedCount ||
    expected.replayCount !== actual.replayCount
  ) {
    throw new Error("Count conservation failed");
  }

  assertSameTotals(
    expected.totalsByOrder,
    actual.totalsByOrder
  );
}
```

Nếu business contract yêu cầu bảo toàn từng `eventId` được accepted, output `AggregateResult` có thể chưa đủ để kiểm tra provenance. Khi đó, thêm receipt/accepted IDs hoặc dùng separate audit trên fixtures. Không đòi mọi bản tổng hợp lưu toàn bộ IDs trong production chỉ để thuận tiện cho test.

### 9.2. Test case tính tay

```ts
const fixture: Event[] = [
  { eventId: "E-1", orderId: "O-1", amountMinor: 120n },
  { eventId: "E-2", orderId: "O-2", amountMinor: 50n },
  { eventId: "E-1", orderId: "O-1", amountMinor: 120n },
  { eventId: "E-3", orderId: "O-2", amountMinor: 30n }
];

const expected = aggregateReference(fixture);

if (
  expected.acceptedCount !== 3 ||
  expected.replayCount !== 1 ||
  expected.totalsByOrder.get("O-1") !== 120n ||
  expected.totalsByOrder.get("O-2") !== 80n
) {
  throw new Error("Reference fixture mismatch");
}
```

Ngay cả oracle cũng cần test với kết quả tính tay. Nếu baseline và optimized cùng gọi một helper bị lỗi, differential test có thể cho kết quả giống nhau nhưng cả hai sai.

### 9.3. Test các lỗi phải bị từ chối

```ts
const conflicting: Event[] = [
  { eventId: "E-1", orderId: "O-1", amountMinor: 5n },
  { eventId: "E-1", orderId: "O-1", amountMinor: 6n }
];

let rejected = false;

try {
  aggregateReference(conflicting);
} catch {
  rejected = true;
}

if (!rejected) {
  throw new Error("Conflict must be rejected");
}
```

Ứng viên tối ưu phải xử lý cùng lỗi với mức quan sát tương đương: có thể khác nội dung error message, nhưng không được lặng lẽ cộng 11n hoặc chỉ giữ payload cuối nếu hợp đồng đã quy định reject.

### 9.4. Test các hình dạng dữ liệu

- Empty/singleton, count ngay trước và sau chunk width.
- Tất cả ID khác nhau; nhiều replay cùng ID.
- Nhiều event thuộc một order.
- Một event có giá trị 0; giá trị lớn; tổng vượt miền `Number.MAX_SAFE_INTEGER`.
- ID Unicode/độ dài tối đa theo schema; unknown/missing fields ở decoder.
- Sự kiện khác payload nhưng trùng ID; thay thứ tự hai conflict.
- Input thay đổi thứ tự; partition batch size thay đổi.
- Retried message đã commit ở storage; concurrent workers.
- Schema/version cũ và mới cần hỗ trợ.
- Allocation failure/timeout nếu có contract xử lý.

### 9.5. Một property chỉ đúng trên tập input phù hợp

Ví dụ “hoán vị input không đổi accepted events” không đúng nếu first-wins policy xử lý **hai payload khác nhau cùng ID**. Với input không có conflict, có thể test hoán vị bảo toàn unique totals. Với input có conflict, phải kiểm tra từ chối và không commit, bất kể thứ tự.

## 10. Bảo toàn đúng đắn khi chuyển AoS sang SoA

**AoS:** mỗi event là object riêng.

```ts
type Particle = Readonly<{
  id: number;
  x: number;
  y: number;
  vx: number;
  vy: number;
}>;

const particles: Particle[] = [
  { id: 10, x: 1, y: 2, vx: 0.5, vy: -1 },
  { id: 20, x: 3, y: 4, vx: -2, vy: 0.25 }
];
```

**SoA:** các trường được lưu thành cột, giảm object theo entity và có thể cải thiện locality:

```ts
type ParticleColumns = Readonly<{
  id: Uint32Array;
  x: Float32Array;
  y: Float32Array;
  vx: Float32Array;
  vy: Float32Array;
  count: number;
}>;
```

SoA có thể phù hợp vòng lặp cập nhật vị trí, nhưng đặt thêm các trách nhiệm mới:

- Mọi cột phải có active length tương thích.
- ID ở index `i` phải ứng với chính `x/y/vx/vy` tại index đó.
- Khi swap-remove một entity, phải di chuyển đúng toàn bộ cột và cập nhật ID→index map.
- Khi grow buffer, view cũ có thể không còn là view active.
- `Float32Array` làm tròn giá trị từ `number`; lựa chọn phải theo numeric tolerance.
- Serialization và API adapters phải biết format/endianness khi cần.
- Một World đang mutate có thể yêu cầu snapshot/barrier cho read consistency.

### 10.1. Chọn SoA đúng khi lợi ích đủ lớn

SoA thường đáng thử nếu:

- Hot loop đọc ít cột cho nhiều entity.
- Phần lớn dữ liệu có kiểu đồng nhất.
- Layout có thể giữ qua nhiều system, giảm số lần pack/unpack.
- Benchmark cho thấy cache locality hoặc memory footprint là bottleneck.
- Có test kỹ cho sparse/dense mappings và lifecycle.

SoA chưa chắc đáng triển khai nếu mỗi request đều nhận JSON AoS, chuyển sang SoA để tính một phép rất nhỏ rồi chuyển ngược về AoS. Khi đó conversion cost có thể vượt lợi ích vòng lặp.

### 10.2. Thử nghiệm phải đo cả chuyển đổi

```text
Baseline:
  parse JSON → validate → AoS compute → serialize

Candidate:
  parse JSON → validate → pack SoA → SoA compute
  → unpack DTO → serialize
```

So kernel-only chỉ trả lời câu hỏi *kernel SoA nhanh hơn không?*; chỉ phép đo toàn đường mới cho biết user-facing latency, CPU và memory có cải thiện.

### 10.3. Tính đúng đắn của phép đổi precision

`Float32Array` có thể hữu ích cho mô phỏng với tolerance, nhưng không thay `bigint` cho tổng tiền chính xác. Nếu một ứng viên thay đổi precision, đó là quyết định domain, không phải chỉ là lựa chọn layout.

## 11. Chọn workload đại diện, không tối ưu cho dữ liệu đẹp

Một phép đo có ích phải gần các điều kiện mà tối ưu dự kiến chạy.

### 11.1. Những chiều workload cần khảo sát

| Chiều | Câu hỏi | Ví dụ fixture |
| --- | --- | --- |
| Kích thước | Bao nhiêu record/batch? | 0, 1, 128, 4.096, 100.000 |
| Phân bố trường | Dài/ngắn, null, optional, Unicode? | ID ngắn, ID dài |
| Cardinality | Bao nhiêu unique keys? | 10/1.000/100.000 order IDs |
| Trùng lặp | Bao nhiêu replay/conflict? | 0%, 1%, 20% |
| Thứ tự | Sorted/random/clustered? | Theo order hoặc shuffled |
| Cache locality | Working set có vừa L1/L2/L3 không? | Dataset nhiều mức dung lượng |
| Concurrency | Bao nhiêu requests/jobs? | 1, 8, 64 |
| I/O | Local buffer hay network/storage? | In-memory và end-to-end |
| Độ dài xử lý | Vài ms hay chạy hàng giờ? | Burst, steady state, soak |
| Lỗi | Retry, invalid, sink chậm? | Fault injection |
| Phần dư | Có chia hết SIMD lane/chunk size? | N=15,16,17; 127,128,129 |
| Retention | Queue/cache tồn tại bao lâu? | TTL, warm cache, cold cache |

### 11.2. Không chỉ dùng dataset quá nhỏ

Nếu một tập 100 phần tử nằm trong cache và toàn bộ object đã warm, kết quả có thể rất khác khi production xử lý 1 triệu phần tử, allocate nhiều buffers và có GC.

Ngược lại, không thể chỉ benchmark mảng cực lớn nếu 99% request thật có 20–200 records. Nên đo nhiều điểm theo phân bố thực, gắn trọng số theo volume/importance khi đưa vào quyết định.

### 11.3. Không dùng dữ liệu ngẫu nhiên một cách mù quáng

Dữ liệu random đều có thể không mô tả được hot keys, skewed distributions, sparse components, fan-out join hoặc access patterns. Cần dùng dữ liệu tổng hợp có seed **đã hiệu chỉnh theo phân bố thực** hoặc dữ liệu đã ẩn danh đúng chính sách.

Không đưa dữ liệu nhận dạng cá nhân hoặc secrets vào báo cáo benchmark.

### 11.4. Cold-start và steady-state khác nhau

JIT/compiler, cache warming, pool initialization và DB connection setup có thể tạo khác biệt:

- **Cold-start:** ảnh hưởng startup, serverless, CLI hoặc worker ngắn.
- **Steady-state:** ảnh hưởng service sống lâu, hot loop.
- **Burst:** ảnh hưởng peak memory, queue, GC spike.
- **Soak:** phát hiện retention tăng theo thời gian, leaks và retry backlog.

Một phiên bản nhanh khi warm nhưng chậm cold-start có thể không phù hợp workload khởi động thường xuyên.

## 12. Tách các tầng đo để biết tối ưu chạm tới đâu

```mermaid
flowchart LR
  A["Input bytes"] --> B["Parse/validate"]
  B --> C["Normalize/pack"]
  C --> D["Compute kernel"]
  D --> E["Aggregate/unpack"]
  E --> F["Serialize"]
  F --> G["Queue/I-O"]
```

### 12.1. Kernel-only

Đo riêng vòng tính toán, dùng khi xác định nút thắt CPU và so thuật toán/layout. Đảm bảo input đã chuẩn bị **tương đương** cho hai ứng viên, ghi rõ không tính prepare cost.

### 12.2. Boundary-inclusive

Đo từ dữ liệu đã decode và validate cho tới output domain model hoàn chỉnh, tính cả pack/unpack và intermediate allocations. Mức này phù hợp chọn representation nội bộ.

### 12.3. End-to-end

Đo từ khi nhận bytes/request cho tới khi hệ thống hoàn thành mốc mà người dùng quan tâm, bao gồm decode, validate, compute, serialize, enqueue hoặc commit theo contract.

Nếu API trả response sau DB commit, đo end-to-end phải bao gồm commit. Nếu một API bất đồng bộ chỉ ACK enqueue, báo mốc enqueue riêng và đo completion latency của job ở cấp pipeline.

### 12.4. Phải ghi tiêu chí kết thúc

`await write(bytes)` không luôn có nghĩa bytes đã vào disk hoặc consumer đã xử lý; nó có thể chỉ có nghĩa được enqueue. Khi đo, ghi rõ “write scheduled”, “socket callback completed”, “DB commit completed” hay “downstream ACK received”.

## 13. Harness benchmark tối giản bằng TypeScript

Mã sau minh họa cách đo một hàm đồng bộ sau khi correctness gate đã pass. Mục tiêu là tạo **quy trình tái lập**, không phải giả định `performance.now()` đủ cho mọi workload.

### 13.1. Thống kê sample

```ts
type SampleSummary = Readonly<{
  minMs: number;
  medianMs: number;
  p95Ms: number;
  p99Ms: number;
  maxMs: number;
  sampleCount: number;
}>;

function quantileNearestRank(
  sorted: readonly number[],
  fraction: number
): number {
  if (
    sorted.length === 0 ||
    !Number.isFinite(fraction) ||
    fraction < 0 ||
    fraction > 1
  ) {
    throw new RangeError("Invalid quantile");
  }

  const index = Math.max(
    0,
    Math.ceil(sorted.length * fraction) - 1
  );

  return sorted[index];
}

function summarize(samples: readonly number[]): SampleSummary {
  if (
    samples.length === 0 ||
    samples.some((s) => !Number.isFinite(s) || s < 0)
  ) {
    throw new RangeError("Invalid sample set");
  }

  const sorted = [...samples].sort((a, b) => a - b);
  const middle = Math.floor(sorted.length / 2);

  const medianMs = sorted.length % 2 === 1
    ? sorted[middle]
    : (sorted[middle - 1] + sorted[middle]) / 2;

  return {
    minMs: sorted[0],
    medianMs,
    p95Ms: quantileNearestRank(sorted, 0.95),
    p99Ms: quantileNearestRank(sorted, 0.99),
    maxMs: sorted[sorted.length - 1],
    sampleCount: sorted.length
  };
}
```

`p95/p99` bằng nearest-rank trong ví dụ; thư viện khác có thể nội suy khác. Ghi rõ định nghĩa khi so kết quả ở nhiều hệ thống. P99 ước lượng từ 10–20 sample thường không ổn định; cần đủ sample và dùng telemetry thực khi đánh giá tail latency.

### 13.2. Benchmark nhiều lượt

```ts
type BenchmarkCase = Readonly<{
  name: string;
  run: () => number;
}>;

function benchmarkSync(
  candidate: BenchmarkCase,
  warmupRounds: number,
  sampleCount: number,
  iterationsPerSample: number
) {
  for (const value of [
    warmupRounds, sampleCount, iterationsPerSample
  ]) {
    if (!Number.isSafeInteger(value) || value < 0) {
      throw new RangeError("Invalid benchmark settings");
    }
  }

  if (sampleCount === 0 || iterationsPerSample === 0) {
    throw new RangeError("Need positive sample sizes");
  }

  let observed = 0;

  for (let i = 0; i < warmupRounds; i++) {
    observed += candidate.run();
  }

  const samples: number[] = [];

  for (let s = 0; s < sampleCount; s++) {
    const start = performance.now();

    for (let i = 0; i < iterationsPerSample; i++) {
      observed += candidate.run();
    }

    const elapsed = performance.now() - start;

    samples.push(elapsed / iterationsPerSample);
  }

  return {
    name: candidate.name,
    ...summarize(samples),
    observed
  };
}
```

Đây là benchmark học tập cho synchronous function. Nó chưa cô lập GC, thermal throttling, OS scheduling, JIT optimization, async I/O hoặc resource contention. `observed` giúp tiêu thụ một đại lượng từ output, nhưng không đảm bảo compiler không tối ưu thêm code.

### 13.3. Khi benchmark bất đồng bộ

Với network/database:

- Đo từ khi bắt đầu request tới mốc hoàn thành có nghĩa.
- Ghi concurrency và arrival rate.
- Tránh `Promise.all` hàng trăm nghìn tác vụ không quota.
- Phân biệt service time và time waiting in queue.
- Đo p95/p99 per-request và throughput trong cùng giai đoạn steady state.
- Đảm bảo hai phiên bản có cùng retries/timeouts/validation.

Không dùng harness synchronous này để thay một load test end-to-end thật.

### 13.4. Đầu vào và đầu ra phải được quan sát

Một phép đo trên hàm không sử dụng kết quả có thể không phản ánh workload thật. Khi dùng `checksum`, phải xác định nó không làm sai semantics hoặc tiêu tốn chi phí bất đối xứng giữa ứng viên. Với output phức tạp, tách correctness test khỏi timing và dùng cách tiêu thụ kết quả có căn cứ.

## 14. Đọc số đo: biến động, thống kê và tái lập

Hai lần benchmark cùng code có thể khác nhau do:

- JIT tiering, hidden classes hoặc runtime heuristics.
- Garbage collection.
- OS scheduler, CPU frequency và thermal throttling.
- Heap state, allocator và page faults.
- Cache warmth, branch prediction.
- Network/DB latency hoặc contention từ workload khác.
- Dataset seed/distribution, kích thước payload hoặc concurrency.

### 14.1. Quy trình thu mẫu

1. Ghi hardware/OS/runtime version/commit/build flags.
2. Chốt dataset hoặc seed và độ lớn input.
3. Xác minh correctness của mọi biến thể.
4. Warm-up hợp lý với dữ liệu đại diện.
5. Chạy nhiều sample, luân phiên thứ tự baseline/candidate.
6. Không ghi log hoặc benchmark process khác gây nhiễu trong vùng đo.
7. Báo min/median/p95/p99 hoặc interval khi có đủ mẫu; không chỉ báo “best run”.
8. Lặp với các batch size và concurrency có ý nghĩa.
9. Đo end-to-end và peak memory bên cạnh compute.
10. Nếu kết quả không ổn định, báo uncertainty chứ không tự chọn số đẹp.

### 14.2. Mức chênh nhỏ hơn nhiễu không phải chiến thắng

Nếu baseline median dao động 9,7–10,4 ms còn candidate 9,5–10,2 ms, không đủ bằng chứng ứng viên tốt hơn có ý nghĩa trong môi trường thật.

Có thể chạy paired samples, confidence interval/bootstrapping hoặc kiểm định phù hợp, nhưng trước hết cần đảm bảo workload, đồng hồ và điều kiện đo được kiểm soát. Một p-value không sửa được benchmark so hai công việc khác nhau.

### 14.3. Đừng dùng một lần p99 quá ít mẫu

Với 30 mẫu, nearest-rank p99 gần bằng max, rất nhạy với outlier. Tail latency của service cần đủ số request, kết hợp phân vị theo khoảng thời gian có traffic tương đương và phân tích nguyên nhân queue/GC.

### 14.4. Không che regression bằng trung bình

Một ứng viên có thể giảm median từ 8 xuống 6 ms nhưng tăng p99 từ 25 lên 90 ms. Với API có SLO tail-latency, điều đó có thể là thất bại dù throughput cao.

## 15. Amdahl: cải thiện phần nhỏ không làm toàn hệ thống nhanh gấp đôi

Giả sử một phần `p` của tổng thời gian được tối ưu nhanh lên `s` lần, các phần khác không đổi.

\[
S_{\mathrm{overall}}=
\frac{1}{(1-p)+p/s}
\]

Ví dụ, kernel chiếm 20% request time (`p=0,2`), tối ưu nhanh lên 4 lần (`s=4`):

\[
S=\frac{1}{0,8+0,2/4}
=\frac{1}{0,85}\approx1,176
\]

Tổng latency lý thuyết giảm khoảng 15%, **không phải 75%**.

### 15.1. Amdahl là mô hình định hướng

Công thức giả định những phần còn lại không đổi, workload tuần tự theo tỷ lệ đã đo và không có overhead mới. Trong thực tế, chuyển layout, GC, contention hoặc request concurrency có thể làm tỷ lệ thay đổi. Không dùng Amdahl thay phép đo đầu cuối.

### 15.2. Tối ưu xong, bottleneck chuyển chỗ

Giảm CPU compute có thể làm network/queue trở thành bottleneck. Cần profile lại sau thay đổi; không tiếp tục tối ưu cùng kernel chỉ vì nó từng là nút thắt.

### 15.3. Tối ưu phần đường đi được gọi nhiều hơn

Giảm 10 µs cho một path được gọi 100.000 lần/s có thể quan trọng hơn giảm 100 ms cho một job chạy mỗi ngày. Nhưng nếu job hằng ngày nằm trên đường critical hoặc deadline cứng, ưu tiên có thể đảo lại. Trọng số phải đến từ yêu cầu sản phẩm.

## 16. Memory, allocation và latency đuôi

Một phiên bản nhanh về CPU có thể xấu đi vì giữ dữ liệu lâu hơn hoặc cấp buffer quá lớn.

### 16.1. Các khái niệm cần đo riêng

| Thước đo | Câu hỏi |
| --- | --- |
| Allocation rate | Bao nhiêu byte/object được cấp trong mỗi request hoặc mỗi giây? |
| Heap used | Managed heap đang dùng bao nhiêu ở thời điểm đo? |
| External/ArrayBuffer memory | Các backing buffers ngoài heap có lớn không? |
| RSS | Bộ nhớ cư trú của tiến trình là bao nhiêu? |
| Peak RSS/heap | Có spike gây OOM không? |
| GC time | Runtime mất bao nhiêu thời gian cho GC? |
| Retained set | Object hoặc buffer nào vẫn còn reference dù không cần? |
| Buffer capacity | Có bao nhiêu bộ nhớ dự trữ không hoạt động? |
| Queue bytes | Bao nhiêu dữ liệu đang đợi downstream xử lý? |

### 16.2. Preallocate có thể tăng peak

Preallocate một scratch buffer 100 MiB cho mọi request có thể giảm allocation trong kernel, nhưng 50 request đồng thời có thể giữ nhiều GiB nếu mỗi request sở hữu workspace riêng. Nếu pool toàn cục, lại phải có synchronization và lifetime contract để tránh hai request ghi đè nhau.

### 16.3. Object pooling cũng có chi phí

Pooling có thể giảm allocation rate nhưng tăng live set, tạo stale-reference bugs và yêu cầu reset đầy đủ. Với những object nhỏ, GC đã tối ưu tốt, pool có thể không cải thiện. Chỉ giữ pooling nếu profiler cho thấy lợi ích và lifecycle được kiểm thử.

### 16.4. View không copy có thể giữ backing buffer lớn

```ts
const packet = new Uint8Array(1024 * 1024);
const headerView = packet.subarray(0, 8);

// Giữ headerView lâu có thể giữ cả backing buffer 1 MiB.
```

Copy 8 bytes sang buffer nhỏ có thể giảm retained memory nếu chỉ cần header lâu dài. “Zero-copy” không đồng nghĩa “ít bộ nhớ hơn” trên mọi vòng đời.

### 16.5. Kiểm tra backpressure

Một pipeline streaming không giữ toàn dataset trong một array, nhưng nếu sink chậm và producer vẫn enqueue không giới hạn, queue có thể tăng tới OOM. Đo max bytes in flight, backlog, retry và latency, không chỉ throughput của kernel encode.


## 17. Tính đúng đắn số học: exact và approximate

Một tối ưu vector hóa có thể thay thứ tự các phép toán và làm khác kết quả floating point dù công thức đại số trông giống nhau.

### 17.1. Số tiền và định danh thường phải exact

```ts
const exactTotal = 9007199254740991n + 10n;

if (exactTotal !== 9007199254741001n) {
  throw new Error("Exact total failed");
}
```

Không dùng `Float32Array` cho tiền lớn hoặc `Math.abs(expected-actual)<1` để bỏ qua một đồng sai. Nếu giá trị đầu vào đã bị làm tròn khi parse từ `number` không an toàn, đổi sang `BigInt` về sau không cứu được độ chính xác.

### 17.2. Dữ liệu mô phỏng có thể có tolerance

Nếu domain chấp nhận sai số:

\[
|a-b| \le \varepsilon_{\mathrm{abs}}+
\varepsilon_{\mathrm{rel}}\max(|a|,|b|)
\]

```ts
function assertClose(
  expected: number,
  actual: number,
  absTol: number,
  relTol: number
): void {
  if (
    !Number.isFinite(expected) ||
    !Number.isFinite(actual) ||
    !Number.isFinite(absTol) ||
    !Number.isFinite(relTol) ||
    absTol < 0 ||
    relTol < 0
  ) {
    throw new Error("Invalid numeric comparison");
  }

  const distance = Math.abs(expected - actual);
  const allowed = absTol +
    relTol * Math.max(Math.abs(expected), Math.abs(actual));

  if (distance > allowed) {
    throw new Error("Difference exceeds tolerance");
  }
}
```

Ngưỡng phải đến từ domain, độ lớn số, số vòng lặp và yêu cầu đầu ra. Không tăng epsilon tới khi test pass.

### 17.3. Những bất biến vẫn cần exact với SIMD

- Count và entity IDs không được thay đổi sai.
- Mỗi ID vẫn gắn đúng các cột position/velocity.
- Mọi phần tử tail được xử lý khi `N` không chia hết lane width.
- Không đọc/ghi vượt `activeCount`.
- Không có NaN/Infinity ngoài hợp đồng.
- Không tạo data race khi chia partition.
- Nếu ứng dụng cần replay deterministic bit-for-bit, thay thứ tự phép cộng có thể không đáp ứng, dù số sai lệch nhỏ.

Tiền, số lượng bản ghi và định danh không được nới tolerance chỉ vì một kernel mới dùng SIMD.

## 18. Concurrency và lifetime: nguồn chi phí bảo trì khó thấy

Song song hóa, buffer pooling và reuse có thể tăng số trạng thái chương trình mà nhóm phải hiểu.

### 18.1. Ví dụ scratch buffer có aliasing

```ts
const scratch = new Float64Array(4096);

async function processA(
  input: Float64Array,
  sink: (data: Float64Array) => Promise<void>
) {
  if (input.length > scratch.length) {
    throw new RangeError("Input too large");
  }

  scratch.set(input);
  await sink(scratch.subarray(0, input.length));
}
```

Nếu `sink` chỉ enqueue view rồi resolve, call khác có thể ghi vào `scratch` trước khi consumer thật sự xử lý. Đây là lỗi lifetime, không chỉ lỗi timing. Ngay cả một event loop cũng có async tasks xen kẽ tại `await`.

### 18.2. Ownership contract cần trả lời

1. Ai cấp phát buffer và ai có quyền ghi?
2. Callback có được giữ view ngoài lifetime call không?
3. `await` xác nhận bytes đã được tiêu thụ hay chỉ enqueue?
4. Khi nào buffer được reuse/detach?
5. Có worker song song hoặc request xen kẽ không?
6. Có cần copy để cô lập dữ liệu của client/tenant không?
7. Structural change của ECS có thể làm view row cũ mất hiệu lực không?

Nếu không xác định được, “giảm copy” có thể tạo data corruption khó tái hiện hơn chi phí một bản sao nhỏ.

### 18.3. Parallel kernel có chi phí

Parallel processing có thể tăng throughput nhưng thêm:

- Partition scheduling và merge output.
- Locks/atomics hoặc exclusive ownership.
- Ordering và nondeterminism.
- Error propagation và cancellation.
- Backpressure, queue và memory mỗi worker.
- Test concurrency và race detection.
- Khả năng replay/debug khi lỗi hiếm.

Với workload nhỏ, overhead có thể làm chậm hơn. Với shared state, race có thể làm sai kết quả. Đo tại concurrency thực, không chỉ một process chạy không tranh chấp.

### 18.4. ECS generation

Dùng free list và slot reuse có thể giảm allocation, nhưng entity handle chỉ chứa `index` sẽ trỏ nhầm entity khi slot được tái dùng. Cần generation, cleanup, tests spawn/destroy/reuse và giới hạn vùng buffer có hiệu lực. Chúng là một phần maintenance cost của thiết kế chứ không phải yêu cầu tùy chọn.

## 19. Ma trận quyết định: lọc điều kiện loại trước

Bảng dưới đây **chỉ minh họa kỹ thuật**, không phải số benchmark thực:

| Thuộc tính | A: Pipeline dễ đọc | B: Một vòng lặp | C: SoA và custom buffer |
| --- | ---: | ---: | ---: |
| Correctness toàn hợp đồng | Pass | Pass | Fail: đổi sai ID khi sort |
| p95 end-to-end | 42 ms | 35 ms | 30 ms |
| p99 end-to-end | 85 ms | 70 ms | 120 ms |
| Peak RSS | 420 MiB | 390 MiB | 610 MiB |
| Throughput | 18k/s | 22k/s | 27k/s |
| Chi phí thay đổi schema | Thấp | Trung bình | Cao |
| Dễ rollback | Có | Có | Phức tạp |
| Test coverage | Baseline đủ | Differential pass | Thiếu ID/tail tests |

### 19.1. Ví dụ hard constraints

Giả sử service quy định:

- Không được mất, trùng hoặc đổi nhầm business event.
- p99 không vượt 100 ms tại workload thử được công bố.
- Peak RSS dưới 512 MiB khi chạy concurrency mục tiêu.
- Phải hỗ trợ rollback trong cửa sổ một release.

Ứng viên C bị loại ngay vì correctness, đồng thời chưa đạt p99 và memory budget, dù throughput cao nhất. Không dùng điểm throughput để bù vi phạm cứng.

### 19.2. A và B: so lợi ích với bảo trì

Sau khi lọc ứng viên đủ điều kiện, hỏi:

- Cải thiện 42→35 ms có vượt nhiễu?
- p99 85→70 ms có bền trên burst/soak?
- Có cần thêm module/branch/flags nào không?
- Có bao nhiêu test cần bảo trì mỗi lần schema thay đổi?
- Lợi ích có giải quyết SLO hoặc giúp giảm tài nguyên thật không?

Nếu có bằng chứng và chi phí thấp, B là ứng viên tốt. Nếu khác biệt biến mất trên workload phổ biến, A có thể là lựa chọn ít rủi ro hơn.

### 19.3. Weighted score có giới hạn

Nếu tổ chức dùng điểm có trọng số:

- Ghi metric, đơn vị, cách chuẩn hóa và hướng tốt hơn.
- Ghi người/nhóm chọn trọng số, tại sao.
- Làm sensitivity analysis khi đổi trọng số.
- Ghi khoảng bất định của phép đo.
- Không cộng millisecond và MiB như các số trần.
- **Không đưa ứng viên đã vi phạm hard constraints vào cuộc đua chấm điểm.**

Một phương pháp khác là so **Pareto dominance**: một ứng viên đáng ưu tiên nếu không kém ở các trục quan trọng và tốt hơn ít nhất một trục, khi điều kiện loại đã đạt. Nếu trade-offs xung đột, quyết định phải phản ánh ưu tiên sản phẩm.

### 19.4. Ngưỡng “đáng tăng độ phức tạp”

Team có thể quy định rằng một custom pool/SoA conversion chỉ được giữ nếu đem lại cải thiện rõ về SLO, capacity hoặc chi phí và có owner, tests, runbook. Không có ngưỡng “nhanh hơn 10%” đúng cho mọi sản phẩm; yêu cầu sản phẩm và rủi ro thay đổi.


## 20. Total cost of ownership: nhìn cả vòng đời

Một thay đổi có thể tiết kiệm CPU mỗi giây nhưng tốn thêm công sức mỗi lần fix bug hoặc nâng schema.

Khung phân loại:

\[
TCO_{\mathrm{candidate}}=
C_{\mathrm{build}}+
C_{\mathrm{test}}+
C_{\mathrm{operate}}+
C_{\mathrm{change}}+
C_{\mathrm{risk}}
\]

Đây không phải một phương trình cho ra “tiền chính xác” nếu không có dữ liệu đo. Nó nhắc nhóm ghi lại mọi loại chi phí thay vì chỉ đo `elapsedMs`.

### 20.1. Chi phí ban đầu

- Thiết kế layout và invariant.
- Viết serializer, adapter, data migration.
- Viết reference algorithm và differential tests.
- Thiết lập benchmark/telemetry.
- Review ownership, concurrency và security.
- Tạo feature flag, fallback, runbook.
- Đào tạo nhóm bảo trì.

### 20.2. Chi phí mỗi lần thay đổi

Giả sử thêm trường `z` vào Particle:

**AoS:** có thể chỉ thêm property và sửa logic quan tâm.

**SoA:** thường cần thêm cột `z`, allocation/grow, move/swap-remove, load/save, schema version, copy/transfer, world migration và test mapping. Tùy cấu trúc code, có thể dùng code generation để giảm thủ công, nhưng lại thêm dependency và tooling.

Câu hỏi hữu ích: một thay đổi schema nhỏ cần sửa bao nhiêu mô-đun, bao nhiêu test, bao nhiêu migration và bao nhiêu ngày review?

### 20.3. Cost of incident

Một lỗi integer overflow hoặc stale ECS handle có thể hiếm nhưng tạo data corruption khó phát hiện. Cần xem:

- Blast radius và số bản ghi bị ảnh hưởng.
- Khả năng phát hiện sớm.
- Khả năng tái hiện với seed/checkpoint.
- Công cụ repair/rollback.
- Thời gian khôi phục.
- Chi phí vận hành các đường compatibility.

Nếu rủi ro không lượng hóa được đáng tin, ghi rõ giả định, owner và biện pháp giảm thiểu; không tạo “điểm rủi ro 0,713” giả chính xác.

### 20.4. Chi phí cơ hội

Vài tuần làm một SIMD kernel chiếm 2% total time có thể khiến nhóm bỏ qua một DB query tốn 60% latency. Trước khi đầu tư, dùng profiler và Amdahl để ước lượng giới hạn lợi ích, so với hạng mục khác trong backlog.

## 21. Sáu quyết định DOP thường gặp

### 21.1. Pipeline map/filter/reduce hay một vòng lặp?

**Lợi ích kỳ vọng:** loop giảm arrays trung gian, có thể giảm GC, tăng throughput.

**Chi phí:** kết hợp validation/filter/aggregate trong một loop có thể khó review, dễ bỏ phần tử hoặc thay error policy.

**Tiêu chí chọn:** nếu baseline đáp ứng SLO, giữ cách rõ ràng. Nếu profiler cho thấy intermediate allocation thực sự là hotspot, thử loop, giữ reference test và đo end-to-end với toàn bộ validation.

### 21.2. AoS hay SoA?

**Lợi ích:** SoA có thể cải thiện locality khi system đọc một vài cột của nhiều entity và giúp vòng lặp có cơ hội vector hóa.

**Chi phí:** ID↔slot mapping, capacity/active count, buffer growth, serialization conversion, stale view và swap-remove.

**Tiêu chí:** chọn SoA khi dữ liệu được tái sử dụng qua nhiều system, compute dominates packing cost, correctness tests cho entity membership đạt và memory/latency đều trong ngân sách.

### 21.3. Object mới hay pool?

**Lợi ích:** có thể giảm allocation rate cho object/buffer có shape tương tự.

**Chi phí:** retained set tăng, reset state không đầy đủ, stale reference, concurrency và dữ liệu tenant cũ.

**Tiêu chí:** chỉ dùng pool khi allocation profile chứng minh bottleneck, có bounded capacity, exclusive lease và tests release/reuse.

### 21.4. Copy hay view?

**Lợi ích:** `subarray` hoặc transfer buffer có thể tránh một payload copy.

**Chi phí:** aliasing, backing memory retention, lifecycle, detached buffer và data race.

**Tiêu chí:** view dùng tốt trong một phase ownership rõ. Copy nhỏ đôi khi ít tốn bộ nhớ hơn nếu view giữ buffer khổng lồ lâu dài.

### 21.5. Batch lớn hay streaming?

**Batch lớn:** có thể giảm overhead I/O và tăng throughput nhưng peak memory, p99 và retry cost tăng.

**Streaming:** giới hạn working set nếu backpressure end-to-end, nhưng thêm framing, cancellation và partial failure semantics.

**Tiêu chí:** thử nhiều batch sizes, giới hạn bytes-in-flight/concurrency và so throughput, p95/p99, peak RSS cùng kết quả cuối.

### 21.6. Scalar hay SIMD?

**SIMD:** cải thiện throughput số học trong hot loop có data layout phù hợp.

**Chi phí:** tail handling, precision, compiler/platform dependency và debug complexity.

**Tiêu chí:** giữ scalar oracle; test lengths `0,1,w−1,w,w+1` với `w` là lane width; kiểm tra per-ID mapping, tolerance và long-run drift. Đo cả AoS→SoA conversion, không chỉ SIMD kernel.

## 22. Thiết kế để dễ bảo trì

### 22.1. Tách boundary và kernel

```text
Raw input / wire bytes
      |
      v
parse + validate
      |
      v
canonical domain data
      |
      v
pure or well-scoped processing kernel
      |
      v
encode / persist / external side effect
```

Tách các phần giúp:

- Test input validation độc lập.
- Có oracle cho kernel.
- Đo compute-only và end-to-end đúng ranh giới.
- Giảm coupling giữa storage schema và vòng lặp số học.
- Bảo toàn error policy và side effects khi thay implementation.

### 22.2. Ghi lifetime và invariants ở API

```ts
type Workspace = {
  values: Float32Array;
  activeCount: number;
};

/**
 * Preconditions:
 * - 0 <= activeCount <= values.length.
 * - Caller owns exclusive write access during the call.
 * - Values may be modified only within active range.
 *
 * Postconditions:
 * - Same activeCount and buffer shape.
 * - Every active element multiplied by 2.
 * - No view may outlive a workspace reuse boundary
 *   unless the caller explicitly copies it.
 */
function multiplyActiveByTwo(data: Workspace): void {
  if (
    !Number.isSafeInteger(data.activeCount) ||
    data.activeCount < 0 ||
    data.activeCount > data.values.length
  ) {
    throw new RangeError("Invalid activeCount");
  }

  for (let i = 0; i < data.activeCount; i++) {
    data.values[i] *= 2;
  }
}
```

Docstring không tự đảm bảo ownership; cần tests, code review và kiểm soát API để tránh consumer giữ view sai. Ví dụ nhân hai có thể overflow đến Infinity với giá trị Float32 cực lớn; nếu domain cấm non-finite, thêm pre/postcondition tương ứng và test.

### 22.3. Đặt tên theo semantics

`activeCount` khác `capacity`. `eventId` khác `orderId`. `amountMinor` khác `amountVnd`. `committedCount` khác `receivedAttempts`.

Một tên sai có thể khiến code “đúng arithmetic” nhưng sai nghiệp vụ. Đặt tên rõ là biện pháp giảm chi phí bảo trì lẫn bug risk.

### 22.4. Giữ reference algorithm cho test

Version scalar dễ đọc có thể được lưu làm oracle trong tests, dù production dùng SIMD hoặc SoA. Khi schema thay đổi, update oracle và candidate cùng nhau, dựa trên một hợp đồng ngoài code.

Không nhất thiết chạy cả hai production vĩnh viễn. Việc giữ nhiều đường code trong runtime tăng branch, testing và migration cost; chỉ giữ fallback lâu dài nếu có lý do đáng tin.

### 22.5. Chọn mức trừu tượng vừa đủ

Một custom abstraction cực chung cho tất cả layout có thể thêm indirection và làm khó profiler. Một loop viết tay lặp ở 30 nơi lại tăng nguy cơ sai schema. Chọn abstraction sao cho invariants tập trung, callsites đơn giản và hot path còn có thể đo/tối ưu khi cần.

## 23. Rollout, quan sát và rollback

Một tối ưu chỉ được xem là thành công sau khi nó hoạt động đúng trên workload và điều kiện vận hành mục tiêu.

### 23.1. Trước release

- Chốt reference tests và data contract.
- Đo baseline với workload/cạnh tranh thực.
- Định nghĩa hard constraints và ngưỡng lợi ích trước khi xem kết quả.
- Review buffer ownership, concurrency, schema và errors.
- Thêm metrics cho performance, peak memory và correctness.
- Chuẩn bị feature flag/fallback/rollback.
- Xác định owner và runbook sửa dữ liệu nếu có lỗi.

### 23.2. Shadow compute và canary

**Shadow:** chạy candidate để so với baseline nhưng không dùng kết quả candidate cho side effects. Cần tránh commit hai lần, hạn chế tài nguyên tính toán kép và chỉ log dữ liệu theo chính sách bảo mật.

**Canary:** áp dụng candidate cho một phần traffic, giám sát mismatch, error rate, p95/p99, throughput, heap/RSS/GC, retry và queue bytes.

**Gradual rollout:** tăng traffic theo từng gate. Nếu đúng đắn hoặc SLO xấu đi, dừng và dùng đường fallback an toàn.

### 23.3. Rollback code có thể không đủ

Nếu tối ưu đồng thời đổi schema, numeric precision, serialization hoặc ID format, code cũ có thể không đọc được dữ liệu do code mới đã ghi. Cần versioned decoder, expand–migrate–contract, checkpoint hoặc forward-fix policy.

Khả năng rollback là tiêu chí lựa chọn: một candidate nhanh nhưng không rollback được có risk cost lớn hơn.

### 23.4. Định nghĩa ngưỡng go/no-go

Một ví dụ về gate:

1. Correctness: không mismatch theo domain invariants.
2. p99 latency: không vượt SLO đã công bố.
3. Peak memory: còn headroom ở concurrency cao.
4. Error/retry: không tăng quá ngưỡng.
5. Lợi ích: improvement vượt nhiễu và đạt ngưỡng có ý nghĩa.
6. Bảo trì: tests, docs, runbook, owner và khả năng rollback đã sẵn.

Không nên chọn ngưỡng sau khi thấy benchmark để làm kết quả trông tốt hơn.

## 24. Case study ra quyết định có đủ bằng chứng

Một service tính số liệu cho dashboard, 98% requests chỉ có dưới 1.000 records, 2% requests có 100.000–500.000 records. Thí nghiệm ba ứng viên:

| Chỉ số (minh họa) | A: Declarative | B: Loop fusion | C: SoA custom |
| --- | ---: | ---: | ---: |
| Correctness gate | PASS | PASS | PASS sau sửa ID mapping |
| p95 toàn bộ requests | 20 ms | 19 ms | 21 ms |
| p99 toàn bộ requests | 90 ms | 70 ms | 86 ms |
| P99 trên large requests | 260 ms | 190 ms | 130 ms |
| Peak RSS khi 32 concurrent | 430 MiB | 400 MiB | 590 MiB |
| Allocation bytes/request | Baseline | −18% | −35% |
| Thời gian thêm field mới (ước tính) | 1 ngày | 1–2 ngày | 4–6 ngày |
| Rủi ro mới | Thấp | Trung bình | High: ownership/packing |

Các giá trị trong bảng chỉ nhằm luyện suy luận; không phải kết quả đo trên engine/hardware cụ thể.

### 24.1. Tại sao p95 nhỏ có thể quan trọng hơn kernel speed?

Đa số request nhỏ có thể bị chi phối bởi parse/serialize/I/O. SoA làm thêm pack/unpack nên p95 chung tăng, dù kernel xử lý batch lớn nhanh hơn.

Nếu product SLO áp dụng cho mọi request, C không thể được chọn chỉ vì p99 trên large requests nhanh. Nếu large requests là use case quan trọng với SLO riêng, có thể cân nhắc **routing có điều kiện** khi kích thước đủ lớn.

### 24.2. Nhưng routing tạo thêm chi phí

Một chiến lược:

```text
if workload is small:
  use simple implementation
else:
  use optimized SoA implementation
```

cần thêm:

- Ngưỡng cutoff từ benchmark có nhiễu.
- Hai code paths phải giữ cùng contract.
- Routing kiểm tra kích thước/shape đầu vào.
- Test cả vùng quanh ngưỡng.
- Quan sát fairness, peak memory và concurrency.
- Cập nhật threshold khi runtime/hardware/data distribution đổi.

Có thể B đơn giản hơn mà vẫn đáp ứng mọi SLO. Không giữ cả A/B/C chỉ để chọn con số nhanh nhất cho mỗi microcase nếu chi phí bảo trì vượt lợi ích.

### 24.3. Quyết định minh họa

Nếu giới hạn peak RSS ở concurrency mục tiêu là 512 MiB, C trong bảng **không đạt điều kiện loại**. B đạt correctness, cải thiện p99 và giảm memory, chi phí phát triển vừa phải. Khi đo có đủ độ tin cậy, chọn B là quyết định có căn cứ hơn chọn C.

Nếu giới hạn memory nới rộng và large request là yêu cầu chiến lược, có thể nghiên cứu C thêm; khi đó cần profiling full pipeline và chứng cứ về lợi ích đủ lớn để bù ownership/packing cost.

### 24.4. Ghi lại điều kiện sẽ xem xét lại

Một quyết định tốt nên có điều kiện phản chứng:

- Nếu p99 của B không cải thiện trên production traffic, quay về A.
- Nếu workload lớn tăng đáng kể và C được sửa peak memory, thử nghiệm lại.
- Nếu schema thay đổi thường xuyên khiến B khó bảo trì, xem xét refactor.
- Nếu bottleneck chuyển sang database, không tiếp tục tối ưu kernel.

Điều kiện xem xét lại làm quyết định bớt phụ thuộc vào sở thích của tác giả code.


## 25. Performance regression gate trong vòng đời phát triển

Benchmark local chỉ là một lần kiểm tra. Khi phần mềm thay đổi theo tuần/tháng, cần cách phát hiện regression.

### 25.1. Phân loại regression

- **Correctness regression:** count/ID/value/error policy bị thay đổi ngoài hợp đồng.
- **Performance regression:** latency, throughput hoặc CPU xấu đi trên workload có kiểm soát.
- **Memory regression:** peak RSS, retained set, allocation rate hoặc cache growth tăng vượt budget.
- **Scalability regression:** ứng viên tốt ở N=1.000 nhưng xấu khi N=1.000.000 hoặc concurrency tăng.
- **Maintenance regression:** thêm một field bỗng phải sửa nhiều file, tăng phức tạp hoặc giảm test coverage.
- **Operability regression:** metrics, tracing, rollback hoặc failure handling trở nên khó thực hiện.

### 25.2. Test nào chạy ở đâu?

| Giai đoạn | Bắt buộc | Có thể chạy theo lịch |
| --- | --- | --- |
| Code review | Contract tests, input/edge validation, unit oracle | So mô hình dữ liệu/mutation test |
| CI thông thường | Deterministic correctness tests, lint/types, small benchmark smoke | Stress test lớn nếu quá tốn |
| CI benchmark chuyên dụng | Fixed hardware/runtime, multiple samples, controlled workload | Phân tích phân vị, profiling sâu |
| Staging | End-to-end load,  concurrency, queue, peak RSS | Failover, chaos/fault injection |
| Canary production | Correctness mismatch, SLO, error/GC/memory | Shadow compare, long-running soak |
| Theo lịch | Baseline drift, workload distribution, allocation profile | Rebenchmark sau runtime upgrade |

Không chạy benchmark nặng ở mỗi pull request nếu môi trường CI chia sẻ gây nhiễu lớn rồi dùng số đó làm gate cứng. Nên dùng máy/quy trình chuyên dụng hoặc so với biên độ regression rộng có căn cứ; vẫn chạy correctness gates thường xuyên.

### 25.3. So theo workload nhiều kích thước

Một báo cáo dạng:

```text
candidate: loop-fusion-v2
runtime: Node.js <version đang đo>
commit: <git sha>
hardware: <CPU/RAM/OS>
warmup: 100 rounds
samples: 100
sizes: [0, 1, 16, 17, 1000, 100000]
concurrency: [1, 8, 32]

correctness: PASS (scalar oracle + ID/value)
median: measured
p95/p99: measured
peak RSS: measured
GC time: measured
allocation rate: measured/profiled
end-to-end SLO: PASS/FAIL
```

Các placeholder trong mẫu này là trường cần điền bằng dữ liệu thực, **không phải số đo đã thu**.

### 25.4. Regression gate không thay test đúng đắn

Một phiên bản có median nhanh hơn nhưng thiếu ID trong output phải fail ngay. Bài này cố ý đặt correctness gate ở vị trí đầu; performance threshold chỉ được xét khi hợp đồng đạt.

### 25.5. Đo diff khi schema đổi

Thêm trường mới có thể thay:

- JSON size và parse cost.
- SoA pack/unpack cost.
- Memory footprint hoặc cache locality.
- SIMD lane workload.
- SQL query/index behavior.

Khi schema thay đổi, cần chạy lại các benchmark quan trọng. Số đo trên schema cũ có thể không còn đại diện.

## 26. Viết hồ sơ quyết định (decision record)

Một **ADR — Architecture Decision Record** hoặc tài liệu ngắn có thể ghi các mục sau.

### 26.1. Mẫu hồ sơ

```md
# Decision: Chọn cách xử lý batch <tên pipeline>

## Bối cảnh
- Hot path:
- Workload thực và phân bố kích thước:
- Nút thắt được profiler xác nhận:
- SLO và giới hạn bộ nhớ:

## Hợp đồng bắt buộc
- Cardinality / stable IDs / giá trị:
- Numeric precision / error policy:
- Concurrency / transaction / retry:
- Security / input validation:

## Các lựa chọn
- A: baseline / vì sao đang dùng
- B: ứng viên 1
- C: ứng viên 2

## Bằng chứng
- Dataset, seed, runtime, hardware, commit
- Correctness tests và các trường hợp biên
- Kernel-only / boundary-inclusive / end-to-end
- p50/p95/p99 / throughput / CPU / memory
- Độ nhiễu, khoảng bất định, regression thresholds

## Chi phí bảo trì
- Invariants và ownership mới
- Code paths/adapters/migrations
- Tests cần chạy khi thêm field
- Khả năng debug, rollback, person responsible

## Quyết định
- Chọn:
- Vì sao:
- Điều kiện loại và trade-offs:
- Rủi ro còn lại:
- Điều kiện phải đo lại hoặc rollback:

## Rollout
- Canary/shadow scope
- Go/no-go metrics
- Kill switch / incident runbook
```

Cấu trúc này giúp người đọc trong tương lai biết không chỉ **chọn gì** mà **tại sao** và **khi nào lựa chọn không còn đúng**.

### 26.2. Phân biệt fact, estimate và giả thuyết

- **Đã đo:** “p99 giảm từ 85 ms xuống 70 ms trên workload X, phần cứng Y, 100.000 requests”.
- **Ước tính:** “thêm field mới vào SoA cần khoảng 2–3 ngày”.
- **Giả thuyết:** “locality tốt hơn là nguyên nhân của speedup”.
- **Chưa biết:** “ảnh hưởng của stream retry khi storage lag 30 phút”.

Nhãn thông tin theo mức chắc chắn. Không viết một giả thuyết về CPU cache như kết luận đã chứng minh nếu chưa có profiler phù hợp.

### 26.3. Chọn chỉ số chính và guardrails

Ví dụ:

- Primary metric: p99 end-to-end.
- Secondary metric: throughput/CPU/event.
- Guardrail: exact count/ID/value, peak RSS, error/retry.
- Maintainability gate: có reference tests, docs và owner.
- Rollback criterion: bất kỳ mismatch domain nào hoặc p99 vượt ngưỡng.

Không đổi primary metric sau khi nhìn thấy ứng viên nào thắng ở cột khác.

### 26.4. Quyết định “không tối ưu” cũng đáng được ghi

Nếu baseline đã đáp ứng mọi SLO và phép cải thiện chỉ 1% trong khoảng nhiễu, giữ code rõ ràng có thể là quyết định đúng. Ghi lại thí nghiệm giúp nhóm không lặp một tối ưu kém giá trị trong tương lai.

## 27. Các sai lầm cần tránh

| Sai lầm | Vì sao sai | Cách sửa |
| --- | --- | --- |
| Chỉ chọn theo một con số ms | Không xét correctness, tail, memory | Hard constraints + nhiều metrics |
| Chỉ đo kernel compute | Bỏ qua parse, pack, serialize, I/O | Đo full path |
| Bỏ validation ở candidate | Đổi nhiệm vụ cần thực hiện | Cùng contract cho hai bên |
| So baseline cold với candidate warm | So điều kiện khác nhau | Warm-up/luân phiên |
| Chỉ dùng input 100 phần tử | Không thấy GC/cache/grow | Workload nhiều kích thước |
| Chạy một lần, báo best time | Nhiễu rất lớn | Nhiều sample, median/percentile |
| p99 lấy từ vài mẫu | Không ổn định | Số sample đủ lớn/telemetry |
| Dùng `Float32` cho tiền | Mất precision | Integer exact/BigInt |
| So tổng mà không so ID | Không bắt lỗi hoán đổi/duplicate | Per-ID equality |
| Bỏ phần tử tail SIMD | Kết quả thiếu nhưng nhanh | Length edge tests |
| So `Set` mà quên multiplicity | Không thấy duplicate | Multiset/unique precondition |
| Dùng shared scratch cho async calls | Aliasing và data corruption | Ownership/buffer lease |
| Coi view là không giữ memory | Giữ backing buffer lớn | Audit lifetime; copy khi cần |
| Dùng pool vô hạn | Retained memory tăng | Bounded pool |
| SoA mà bỏ pack cost | Speedup ảo | Boundary-inclusive benchmark |
| Chỉ xem average memory | Không thấy OOM spike | Peak RSS/heap |
| Không đo concurrency | Không thấy queue/races | Load test ở target concurrency |
| Weighted score bù lỗi logic | Chấp nhận sản phẩm sai | Correctness là điều kiện loại |
| Không có fallback | Incident khó khôi phục | Rollout và kill switch |
| Giữ hai code path mãi | Tăng test matrix/technical debt | Có thời điểm xóa legacy |
| Không ghi hardware/runtime/seed | Không tái lập | Benchmark metadata |
| Tối ưu theo cảm giác | Sai bottleneck | Profile trước, đo sau |
| Không cập nhật sau schema change | Benchmark cũ không đại diện | Regression suite |

## 28. Bài tập thực hành

### Bài 1 — Lựa chọn dưới hard constraints

Ba ứng viên A, B, C có throughput lần lượt 10k, 12k, 15k events/s. A và B giữ đúng identity; C làm mất 0,01% event. Nếu hợp đồng cấm mất event, có được chọn C vì throughput cao hơn không? Cần bước gì trước khi so lại?

### Bài 2 — Amdahl

Kernel chiếm 30% request time, tối ưu kernel nhanh 3 lần. Tính speedup toàn hệ thống theo Amdahl và phần trăm giảm latency khi giả định các phần khác không đổi.

### Bài 3 — Kernel-only vs end-to-end

Baseline AoS mất 5 ms compute, không cần packing. SoA mất 2 ms kernel, 2 ms pack và 2 ms unpack. Hai phương án có thời gian end-to-end của phần xử lý này bao nhiêu? Vì sao nói “SoA nhanh 2,5×” có thể sai ngữ cảnh?

### Bài 4 — Correctness gate theo ID

Input `(A,30),(B,70)`; output `(A,70),(B,30)`. Count, ID set và tổng đều bằng nhau. Viết assertion nào bắt được lỗi?

### Bài 5 — Float32 và BigInt

Một ứng viên chuyển tiền nguyên từ BigInt sang Float32 để vector hóa. Cần kiểm tra những rủi ro nào? Khi nào có thể cho phép tolerance và khi nào phải loại ứng viên?

### Bài 6 — P95 giảm, p99 tăng

A có p95=40 ms, p99=85 ms. B có p95=32 ms, p99=150 ms. SLO đặt p99 không quá 100 ms. Nên chọn gì và vì sao?

### Bài 7 — Pool tăng bộ nhớ

Object pool giúp giảm allocation rate 25%, nhưng peak RSS tăng từ 400 MiB lên 600 MiB, container limit 512 MiB. Phân tích quyết định và thay đổi nào có thể thử.

### Bài 8 — Copy hay view?

Caller cần giữ header 8 bytes suốt một ngày, còn buffer nhận 64 MiB có thể được giải phóng sau parse. Nên dùng `subarray` hay `slice`? Giải thích cả allocation và retained memory.

### Bài 9 — Batch size và retries

Batch 10.000 records có throughput cao nhất trong benchmark thành công, nhưng sink chậm có thể giữ 50 batches in flight. Nếu mỗi batch payload 5 MiB, ước lượng payload giữ đồng thời và nêu các phần memory chưa tính. Đề xuất quota/batch điều chỉnh.

### Bài 10 — Cache locality vs I/O bottleneck

Profiler cho thấy JSON parse chiếm 10%, DB query 75%, SoA kernel 5% tổng latency. Nhóm định tối ưu kernel nhanh 4×. Lợi ích tối đa xấp xỉ bao nhiêu nếu mọi thứ khác không đổi? Nên ưu tiên điều tra phần nào?

### Bài 11 — Bảo trì sau schema change

SoA store có 8 cột, thêm một trường `z`. Liệt kê các nơi cần kiểm tra để tránh ID/value mismatch và estimate bảo trì minh bạch. Vì sao chỉ đếm dòng code mới không đủ?

### Bài 12 — SIMD tail

Kernel SIMD xử lý mỗi lần 8 entity. Với N=17, một implementation chỉ xử lý 16 entity. Vì sao microbenchmark có thể vẫn nhanh? Cần những test và invariant nào?

### Bài 13 — Stale view khi async

Một hàm đặt `subarray` của scratch buffer vào queue rồi reuse scratch trước khi queue ghi bytes. Mô tả lỗi và hai hướng sửa có đánh đổi khác nhau.

### Bài 14 — Thiết kế benchmark có khả năng tái lập

Viết một benchmark plan so declarative, fused loop và SoA trên input nhỏ/lớn, sorted/shuffled, với concurrency 1/32. Nêu metadata, warm-up, samples, correctness gate, performance metrics và loại dữ liệu bị cấm đưa vào báo cáo.

### Bài 15 — ADR và quyết định không tối ưu

Một ứng viên chỉ cải thiện median 1% ±3% nhiễu, tăng độ phức tạp và cần thêm feature flag. Hãy viết quyết định ngắn và điều kiện nào khiến bạn đánh giá lại.

### Bài 16 — Rollback data format

Một codec mới lưu snapshot v2 có layout khác. Khi lỗi xảy ra, code v1 không đọc được snapshot đã ghi. Vì sao rollback binary cũ không đủ? Cần chuẩn bị gì trước release?

<details>
<summary>Gợi ý đáp án</summary>

**Bài 1.** Không được chọn C khi correctness là hard constraint. Cần sửa lỗi và chạy lại unit/property/differential tests, đặc biệt count/ID/value, rồi benchmark lại; throughput không bù được data loss.

**Bài 2.** `S=1/(0,7+0,3/3)=1/0,8=1,25×`. Thời gian từ 100 xuống 80 đơn vị, giảm 20%.

**Bài 3.** AoS=5 ms, SoA=2+2+2=6 ms cho những phần được xét. Kernel SoA 2,5× nhanh hơn nhưng pipeline liên quan lại chậm hơn; cần tính đủ parse/serialize nếu có.

**Bài 4.** So mapping `eventId→amount` cho từng ID bằng oracle; tổng và ID set không đủ. Test `A` phải bằng 30, `B` phải bằng 70.

**Bài 5.** Float32 có thể mất precision, đổi numeric domain, overflow/rounding, ID alignment. Với tiền nguyên chính xác phải exact, không tolerance. Chỉ dùng tolerance với dữ liệu domain thật sự cho phép xấp xỉ và có error budget.

**Bài 6.** B vi phạm p99 SLO nên không đủ điều kiện, dù p95 tốt hơn. Chọn A nếu các điều kiện khác đạt; hoặc sửa B rồi kiểm thử lại.

**Bài 7.** Pool vi phạm memory limit, cần loại hoặc sửa: giới hạn pool, trả bớt buffer sau peak, giảm concurrency/size, kiểm tra retained references. Đo p99 và RSS sau sửa, không chỉ allocation rate.

**Bài 8.** `slice` copy 8 bytes tạo buffer độc lập và có thể cho backing buffer 64 MiB được thu hồi khi không còn reference khác. `subarray` không copy nhưng giữ toàn backing buffer reachable; snapshot sống lâu thường nên copy.

**Bài 9.** 50×5 MiB=250 MiB payload, chưa tính parse objects, retry copies, capacities, GC, native memory. Đặt max bytes-in-flight và concurrency, giảm batch hoặc dùng backpressure.

**Bài 10.** Tối ưu 5% thời gian lên 4× tiết kiệm tối đa 3,75% tổng thời gian: `1/(0,95+0,05/4)≈1,039×`. Ưu tiên điều tra DB query 75% nếu cải thiện được.

**Bài 11.** Thêm cột allocation/grow, swap-remove, entity→index mapping, reset/reuse, serialization/schema migration, buffer copy/transfer, tests mapping/activeCount/tail. Độ khó nằm ở invariants, lỗi lifetime và số lần đổi schema, không chỉ số dòng.

**Bài 12.** Làm ít công việc hơn nên có thể nhanh hơn nhưng sai. Test `N=0,1,7,8,9,15,16,17`, active count, identity per-ID và giá trị phần tử cuối.

**Bài 13.** Consumer đọc bytes đã bị ghi đè; có thể copy payload trước enqueue, hoặc dùng exclusive leased buffer và release chỉ sau khi sink xác nhận bytes không còn được dùng.

**Bài 14.** Cùng input và logic, tests count/ID/value, fixed seeds/versions/hardware, warm-up, nhiều sample, median/p95/p99, GC/peak RSS/throughput/end-to-end; concurrency 1/32 và input có phân bố thực. Không đưa secrets/PII vào log/report.

**Bài 15.** Giữ baseline dễ hiểu vì cải thiện chưa vượt nhiễu và maintenance cost cao hơn. Đánh giá lại nếu workload/SLO/bottleneck đổi, có benchmark chính xác hơn hoặc candidate giảm complexity.

**Bài 16.** Data v2 đã được ghi, code v1 không đọc được; cần versioned decoder/migration, dual-format compatibility, checkpoint, backup/forward-fix hoặc giới hạn thời điểm contract; rollout/rollback phải được thử trước.

</details>

## 29. Checklist lựa chọn tối ưu có trách nhiệm

### Tính đúng đắn

- [ ] Hợp đồng input/output và error policy được mô tả.
- [ ] Cardinality, ID, value, order và side effects được xác định.
- [ ] Có unit fixtures tính tay và reference/differential tests.
- [ ] Có property/metamorphic tests trên trường hợp phù hợp.
- [ ] Có test null/invalid/overflow/large sums.
- [ ] Có test SIMD tails và AoS/SoA per-ID mapping.
- [ ] Có concurrency, retry, idempotency và buffer lifetime tests khi cần.
- [ ] Không bỏ validation/security để lấy speedup.

### Đo hiệu năng

- [ ] Có baseline, profiler và bottleneck được xác nhận.
- [ ] Workload, dữ liệu, runtime và hardware được lưu.
- [ ] Chạy warm-up, nhiều sample và xử lý nhiễu.
- [ ] Đo kernel-only và end-to-end với phạm vi rõ.
- [ ] Có throughput, p50/p95/p99 phù hợp sản phẩm.
- [ ] Có peak RSS, allocation/GC và bytes-in-flight khi liên quan.
- [ ] Có test cold/burst/steady-state và concurrency.
- [ ] Lợi ích vượt nhiễu và giới hạn Amdahl hợp lý.

### Chi phí bảo trì

- [ ] Có owner cho implementation.
- [ ] Các invariants và ownership được tài liệu hóa.
- [ ] Có test cho thêm field/schema changes.
- [ ] Có debugging/telemetry để tìm regressions.
- [ ] Số code paths/flags được quản lý.
- [ ] Có tài liệu benchmark và decision record.
- [ ] Lợi ích đủ lớn để bù development, testing và incident risk.

### Vận hành

- [ ] Đạt hard constraints và SLO tại workload mục tiêu.
- [ ] Có feature flag, canary hoặc shadow strategy phù hợp.
- [ ] Có rollback/forward-fix nếu schema dữ liệu thay đổi.
- [ ] Có kill switch và runbook khi có mismatch.
- [ ] Có regression test sau runtime/compiler/hardware upgrade.
- [ ] Đã xác định khi nào tối ưu cần được xem xét lại hoặc gỡ bỏ.

## 30. Thuật ngữ và kết luận

- **Correctness gate:** điều kiện đúng đắn phải đạt trước so hiệu năng.
- **Hard constraint:** điều kiện không được đánh đổi bằng một chỉ số tốt khác.
- **Latency:** thời gian hoàn thành một request/tác vụ theo mốc định nghĩa.
- **Throughput:** số tác vụ/đơn vị thời gian tại workload xác định.
- **p95/p99:** phân vị của phân bố latency, nhạy với điều kiện tải và cỡ mẫu.
- **SLO:** Service Level Objective, mục tiêu dịch vụ có định lượng.
- **Baseline:** cách thực hiện/đo chuẩn dùng làm mốc so sánh.
- **Reference implementation:** phiên bản đơn giản, đúng, dùng làm oracle.
- **Differential testing:** so đầu ra nhiều implementation trên cùng input.
- **Property-based testing:** sinh nhiều input để kiểm tra bất biến.
- **Metamorphic testing:** kiểm tra quan hệ giữa đầu ra khi input được biến đổi hợp lệ.
- **End-to-end benchmark:** đo toàn đường xử lý thực sự có nghĩa với sản phẩm.
- **Allocation rate:** số byte/bộ nhớ được cấp phát trong một thời gian.
- **Peak memory:** giá trị cao nhất trong khoảng đo; có thể quyết định OOM.
- **Retained set:** vùng dữ liệu còn được giữ tham chiếu.
- **Amdahl’s law:** mô hình giới hạn lợi ích khi chỉ tối ưu một phần công việc.
- **Pareto dominance:** không kém ở các chiều xét và tốt hơn ít nhất một chiều.
- **Total cost of ownership:** chi phí xây dựng, thay đổi, kiểm thử, vận hành và rủi ro.
- **AoS / SoA:** Array of Structures / Structure of Arrays.
- **ECS:** Entity–Component–System.
- **SIMD:** Single Instruction, Multiple Data.
- **Backpressure:** điều tiết tốc độ producer khi consumer chậm.
- **Ownership/lifetime contract:** ai sở hữu buffer/view và thời điểm hợp lệ.
- **Canary/shadow:** triển khai có kiểm soát để phát hiện lỗi/rủi ro sớm.
- **Rollback/forward-fix:** quay về phiên bản an toàn hoặc sửa tiến tới khi dữ liệu đã đổi.
- **ADR:** Architecture Decision Record, ghi bối cảnh, bằng chứng và quyết định.

**Kết luận:** Trong DOP, tối ưu layout, batch, ECS và SIMD có thể đem lại cải thiện quan trọng, nhưng chỉ khi chúng phục vụ cùng hợp đồng dữ liệu và được đo đúng. **Tính đúng đắn là điều kiện đầu vào, không phải một trọng số có thể bù bằng throughput.** Sau khi vượt correctness gate, hãy so latency, throughput, CPU, GC, peak memory và chi phí bảo trì trên workload đại diện; ghi mức bất định, rủi ro ownership, schema evolution và khả năng rollback. Nếu một tối ưu làm code khó hiểu hơn mà không đem lại lợi ích đầu cuối đủ lớn, giữ giải pháp đơn giản hơn là một quyết định kỹ thuật có cơ sở.
