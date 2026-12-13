# Đánh dấu rồi dọn dẹp so với xóa ngay trong vòng lặp

## Mục tiêu học tập

Sau bài học này, bạn có thể:

1. Giải thích vì sao **xóa phần tử ngay trong vòng lặp** có thể làm **bỏ sót phần tử, xử lý trùng, làm mất hiệu lực iterator hoặc thay đổi thứ tự**.
2. Phân biệt **xóa ngay**, **duyệt ngược**, **swap-remove**, **lọc tạo mảng mới**, **đánh dấu rồi dọn dẹp** (*mark then sweep*) và **nén ổn định** (*stable compaction*).
3. Chọn chiến lược dựa trên **tỷ lệ phần tử bị xóa, yêu cầu giữ thứ tự, quyền sở hữu buffer, cấu trúc chỉ mục, độ lớn tập dữ liệu** và ngân sách bộ nhớ.
4. Dùng marker/tombstone hoặc **hàng đợi lệnh trì hoãn** (*deferred command buffer*) để tránh sửa một tập đang được đọc bởi system, iterator hoặc worker khác.
5. Viết TypeScript có **kiểm tra dữ liệu đầu vào**, **tách giai đoạn quyết định khỏi giai đoạn ghi**, **bảo toàn snapshot** và cập nhật các chỉ mục một cách nhất quán.
6. Phân biệt **atomicity trong một owner ở RAM** với **transaction, soft delete, tombstone và garbage collection** ở database/hệ thống phân tán.
7. Thiết kế kiểm thử và benchmark so sánh **độ phức tạp tổng, locality, allocation, GC, peak memory, throughput, p95/p99** và tính đúng.

---

## 1. Vấn đề: vòng lặp đang thay đổi tập dữ liệu mà nó duyệt

Trong một pipeline xử lý theo lô, ta thường muốn loại bỏ các phần tử không còn hợp lệ:

- Xóa job đã hoàn tất và hết thời gian lưu.
- Hủy entity đã chết trong một lượt cập nhật ECS.
- Loại sản phẩm đã hết hiệu lực khỏi danh sách kết quả.
- Dọn các kết nối đã đóng khỏi registry.
- Loại event trùng, session hết hạn hoặc phần tử không qua validation.

Cách viết dễ nghĩ đến nhất là **đang duyệt tới đâu, thấy cần xóa thì xóa tới đó**:

```typescript
const numbers = [1, 2, 4, 5];

for (let i = 0; i < numbers.length; i++) {
  if (numbers[i] % 2 === 0) {
    numbers.splice(i, 1);
  }
}

console.log(numbers); // [1, 4, 5] — sai: số 4 còn lại!
```

Tại sao `4` bị bỏ sót?

```text
Ban đầu:
index:   0  1  2  3
value:  [1, 2, 4, 5]
            ^
            i = 1

Xóa phần tử tại i = 1:
value:  [1, 4, 5]
            ^
            số 4 đã dồn về index 1

Vòng lặp tăng i lên 2:
value:  [1, 4, 5]
               ^
               i = 2, đang đọc số 5

=> số 4 không được xét.
```

Đây là **lỗi về dịch chuyển vị trí**, không liên quan trực tiếp đến hiệu năng cache. Tuy nhiên, cùng một thao tác `splice` còn có thể phải dịch nhiều phần tử trong bộ nhớ, khiến phương án vừa **khó đúng** vừa **tốn công** khi thực hiện rất nhiều lần.

### 1.1. “Xóa” có nhiều nghĩa

Trước khi chọn thuật toán, hãy làm rõ yêu cầu:

| Nghĩa của xóa | Ví dụ | Điều kiện bắt buộc |
|---|---|---|
| **Loại khỏi kết quả** | Không trả hàng không hợp lệ | Không nhất thiết sửa nguồn |
| **Loại khỏi bộ sưu tập RAM** | Dọn mảng job | Không để index hoặc tham chiếu phụ bị lệch |
| **Hủy entity trong ECS** | Entity chết sau damage system | Không làm hỏng iteration/query và handle |
| **Đánh dấu xóa logic** | `deletedAt`, `isDeleted` | Mọi reader có chính sách lọc rõ |
| **Xóa bền vững** | Xóa record database | Transaction, khóa ngoại, audit, isolation |
| **Giải phóng bộ nhớ** | Cho phép GC thu hồi object | Không còn tham chiếu giữ object sống |
| **Thu hồi tài nguyên ngoài heap** | Đóng socket, file, GPU buffer | Gọi cleanup đúng vòng đời, xử lý lỗi |

**Mark then sweep trong nghiệp vụ không phải là gọi `delete` trên mọi loại tài nguyên.** Nhiều khi mục tiêu chỉ là **tính tập phần tử cần loại bỏ**, sau đó **thực hiện thay đổi ở một ranh giới an toàn**.

## 2. Các câu hỏi cần trả lời trước khi xóa

Một lựa chọn đúng dựa trên **hợp đồng dữ liệu** và **mẫu truy cập**:

1. **Thứ tự có ý nghĩa không?** Ví dụ lịch sử event phải giữ đúng thứ tự thời gian.
2. **Có ai còn giữ tham chiếu/index vào collection không?** Dịch hoặc swap phần tử có thể làm chúng sai.
3. **Tiêu chí loại bỏ có phụ thuộc các phần tử khác không?** Nếu có, xóa sớm có thể thay đổi quyết định sau.
4. **Có side effect không?** Ghi database, gửi thông báo hay giải phóng tài nguyên không nên xảy ra giữa giai đoạn chưa chắc thành công.
5. **Tỷ lệ xóa là bao nhiêu?** 1/1.000.000 hay 70% mỗi lượt?
6. **Có bao nhiêu lượt quét?** Dọn một lần, mỗi frame hay sau một số batch?
7. **Dữ liệu có rất lớn không?** Có thể giữ cả mảng cũ và mới trong RAM cùng lúc?
8. **Cần tính nguyên khối không?** Nếu một phần tử sai, được phép xóa những phần tử trước đó chưa?
9. **Có reader chạy song song không?** Snapshot và ownership được tổ chức thế nào?
10. **Chỉ mục phụ có tồn tại không?** `Map<ID, index>`, `Set<ID>`, secondary indexes, adjacency list...
11. **Xóa có cần hoàn tác, audit hoặc retry không?** Xóa logic có thể phù hợp hơn xóa vật lý tức thời.
12. **Khi nào cần dọn thật?** Có ngưỡng backlog, memory budget hoặc SLA không?

**Data-Oriented Programming (DOP)** khuyến khích làm rõ dữ liệu, hợp đồng và phép biến đổi, giảm trạng thái thay đổi ngầm. **Data-Oriented Design (DOD)** bổ sung cách nhìn về vòng duyệt, locality, số lần dịch chuyển và cấp phát. Hai hướng cùng gợi ý: **quyết định xóa và thực hiện xóa là hai trách nhiệm có thể tách ra**.

## 3. Xóa ngay trong vòng lặp: cách sửa lỗi nhưng vẫn có đánh đổi

Không phải mọi trường hợp xóa ngay đều sai. Nếu phép xóa **độc lập**, cấu trúc được sở hữu độc quyền và code quản lý chỉ số đúng, có những cách an toàn.

### 3.1. Duyệt từ cuối về đầu

```typescript
const values = [1, 2, 4, 5];

for (let i = values.length - 1; i >= 0; i--) {
  if (values[i] % 2 === 0) {
    values.splice(i, 1);
  }
}

console.log(values); // [1, 5]
```

Khi xóa index `i`, các phần tử phía trước (có chỉ số nhỏ hơn `i`) không bị đẩy ra khỏi vùng chưa duyệt. Vì vậy không bỏ sót do tăng chỉ số.

**Điều kiện:** predicate phải được xác định độc lập đối với những phần tử còn lại, và yêu cầu không buộc thực hiện phép xử lý theo thứ tự từ đầu đến cuối. Duyệt ngược có thể đổi **thứ tự phát hiện lỗi, log hoặc side effect**.

### 3.2. Duyệt tiến nhưng chỉ tăng chỉ số khi giữ phần tử

```typescript
const values = [1, 2, 4, 5];

let i = 0;

while (i < values.length) {
  if (values[i] % 2 === 0) {
    values.splice(i, 1);
    // Không tăng i: phần tử mới dồn vào vị trí i cần được xét.
  } else {
    i++;
  }
}

console.log(values); // [1, 5]
```

Đây là cách giữ thứ tự kiểm tra từ trái qua phải. Nhưng việc nhiều lần gọi `splice` trên mảng lớn vẫn có thể đắt.

### 3.3. Tại sao các cách trên chưa chắc hiệu quả?

Với một mảng dài \(N\), xóa một phần tử giữa mảng có thể cần dời nhiều phần tử phía sau. Nếu có \(K\) lần xóa tại những vị trí bất lợi, lượng công việc dịch chuyển có thể tăng tới bậc:

\[
O(KN),
\]

và trong trường hợp \(K=O(N)\) có thể thành \(O(N^2)\).

Đây là mô hình chi phí **thao tác mảng thông thường**; triển khai JavaScript `Array` cụ thể do engine quyết định, nên không suy ra một con số nanosecond cố định.

Nếu \(N=100\), `splice` vài lần có thể đơn giản và đủ nhanh. Nếu \(N=1.000.000\) và cần xóa nhiều phần tử mỗi tick, nên cân nhắc **đánh dấu rồi nén một lượt**.

### 3.4. Iterator không có cùng quy tắc ở mọi cấu trúc

Một iterator của `vector` trong C++ có thể bị vô hiệu khi xóa/chèn. Một thư viện Java có iterator fail-fast khi collection thay đổi ngoài giao diện iterator. Một vòng `for...of` qua `Array` hoặc `Map` JavaScript có hành vi được ngôn ngữ định nghĩa nhưng **không đồng nghĩa an toàn về nghiệp vụ** nếu đang sửa cấu trúc đó.

Đừng viết quy tắc chung “cứ dùng iterator là xóa an toàn”. Hãy đọc hợp đồng collection/framework. Trong ECS, xóa component có thể làm entity **di chuyển giữa storage/archetype**; ngay cả iterator có thể tiếp tục chạy cũng không bảo đảm đúng tập entity phải xử lý.

## 4. Swap-remove: xóa nhanh nếu được phép đổi thứ tự

Khi **thứ tự phần tử không quan trọng**, có thể thay phần tử cần xóa bằng phần tử cuối rồi `pop`:

```typescript
function swapRemoveAt<T>(items: T[], index: number): T {
  if (
    !Number.isSafeInteger(index) ||
    index < 0 ||
    index >= items.length
  ) {
    throw new RangeError("index nằm ngoài mảng");
  }

  const removed = items[index];
  const last = items.length - 1;

  if (index !== last) {
    items[index] = items[last];
  }

  items.pop();
  return removed;
}

const entities = ["A", "B", "C", "D"];
swapRemoveAt(entities, 1);
console.log(entities); // ["A", "D", "C"]
```

Lợi ích: nếu đã biết index, chỉ cần số bước thao tác hằng số (mô hình \(O(1)\)), không dời cả phần đuôi.

**Đánh đổi:**

- Không giữ thứ tự ban đầu.
- Nếu có `Map<ID, index>`, phải cập nhật index của phần tử được chuyển từ cuối vào chỗ trống.
- Nếu reader đang giữ index hoặc handle không có generation, nó có thể đọc **nhầm thực thể** sau khi swap.
- Nếu duyệt bằng index tăng, khi xóa phải **xét lại vị trí hiện tại**, vì phần tử cuối vừa được chuyển tới đó.

### 4.1. Duyệt với swap-remove không bỏ sót

```typescript
const entities = [
  { id: "A", dead: false },
  { id: "B", dead: true },
  { id: "C", dead: true },
  { id: "D", dead: false }
];

let i = 0;

while (i < entities.length) {
  if (entities[i].dead) {
    swapRemoveAt(entities, i);
    // Phần tử được swap từ cuối cần được xét ở chính i.
  } else {
    i++;
  }
}

console.log(entities.map(e => e.id)); // ["A", "D"]
```

Nếu việc xử lý entity còn tạo side effect phụ thuộc thứ tự, swap-remove có thể làm khác kết quả ngay cả khi không bỏ sót entity. Đây là một công cụ thích hợp cho **dense component storage** khi thứ tự chưa được hứa, không phải lựa chọn mặc định cho đơn hàng, nhật ký hay hàng đợi FIFO.

## 5. Đánh dấu rồi dọn dẹp: tách quyết định khỏi thay đổi cấu trúc

Ý tưởng **mark–then–sweep** trong xử lý ứng dụng gồm hai giai đoạn:

1. **Mark (đánh dấu):** duyệt một tập dữ liệu ổn định, xác định **phần tử nào cần loại**. Giai đoạn này chưa xóa khỏi cấu trúc đang duyệt.
2. **Sweep/compact (dọn dẹp/nén):** áp dụng tất cả quyết định đã chọn ở một **ranh giới có quyền sở hữu**, rồi cập nhật index và công bố kết quả.

```mermaid
flowchart LR
    A["Snapshot đầu vào"] --> B["Đánh giá điều kiện"]
    B --> C["Bộ dấu / tập ID cần loại"]
    C --> V{"Bất biến và quyền ghi hợp lệ?"}
    V -->|Không| E["Hủy kế hoạch / báo lỗi<br/>Không xóa một phần"]
    V -->|Có| S["Nén / tạo snapshot mới"]
    S --> I["Xây hoặc cập nhật các index"]
    I --> P["Công bố trạng thái kế tiếp"]
```

### 5.1. Minh họa với danh sách công việc

```text
Ban đầu:
[A-live, B-dead, C-live, D-dead, E-live]

Giai đoạn MARK:
[A-live, B-dead, C-live, D-dead, E-live]
          ^                 ^
        đánh dấu           đánh dấu

Giai đoạn SWEEP:
[A-live, C-live, E-live]

Reader duyệt tập ban đầu không bị đảo thứ tự hoặc dịch chỗ
trong giai đoạn xác định điều kiện.
```

Tách giai đoạn có những lợi ích:

- Không làm biến đổi cấu trúc trong lúc đang duyệt tìm phần tử cần xóa.
- Có thể **kiểm tra toàn bộ** trước khi ghi bất kỳ thay đổi nào.
- Có thể gom, khử trùng, sắp thứ tự hoặc lập kế hoạch cleanup.
- Có thể giảm số lần dời phần tử bằng **một lượt nén**.
- Dễ kiểm thử predicate và giai đoạn ghi riêng.
- Thuận cho ECS/system cần **deferred commands** sau một lượt query.

**Nhưng không miễn phí:** có thể phải thêm một lượt quét, buffer/tập dấu và giữ các phần tử “đã chết” trong RAM tới khi cleanup.

### 5.2. Đánh dấu bằng gì?

| Cách lưu dấu | Ưu điểm | Điều cần chú ý |
|---|---|---|
| `boolean deleted` trên record | Trực quan, đọc trực tiếp | Thay đổi object, aliasing, snapshot cũ |
| `Set<ID>` cần xóa | Không phải sửa nguồn, dễ dedupe | Hash/metadata; ID phải ổn định và duy nhất |
| `Uint8Array` theo dense index | Một byte/slot, duyệt liên tục | Index có thể đổi khi swap/reorder; cần version |
| Bitset | Ít byte trên mỗi cờ | Thao tác bit và giới hạn/căn chỉnh |
| Command buffer `Despawn(entityHandle)` | Tách quyết định khỏi thay đổi ECS | Handle có thể stale; cần tái kiểm tra |
| Tombstone có lý do/thời điểm | Audit, retry, cleanup theo chính sách | Reader phải lọc và dọn bền vững đúng hạn |

**Chọn ID hoặc index theo vòng đời.** Một marker bằng index `5` chỉ còn đúng nếu phần tử ở slot 5 vẫn là cùng thực thể khi sweep. Với ECS có swap-remove hoặc tái sử dụng slot, **entity handle gồm ID + generation** thường an toàn hơn chỉ số trần.

## 6. Dọn dẹp bằng stable compaction trong một lượt

Nếu phải **giữ thứ tự tương đối của các phần tử còn lại**, có thể dùng hai con trỏ:

- `read` đọc từng phần tử của mảng ban đầu.
- `write` chỉ vị trí kế tiếp cần ghi một phần tử được giữ.

### 6.1. Thuật toán nén tại chỗ

```typescript
type Keyed = Readonly<{ id: string }>;

function sweepMarkedInPlace<T extends Keyed>(
  rows: T[],
  markedIds: ReadonlySet<string>
): number {
  const before = rows.length;
  let write = 0;

  for (let read = 0; read < before; read++) {
    const row = rows[read];

    if (markedIds.has(row.id)) {
      continue;
    }

    rows[write] = row;
    write++;
  }

  // Bỏ các tham chiếu còn ở phần đuôi, cho phép GC nếu không có alias khác.
  rows.length = write;
  return before - write;
}

const rows = [
  { id: "A" },
  { id: "B" },
  { id: "C" },
  { id: "D" },
  { id: "E" }
];

const marked = new Set(["B", "D"]);
const removed = sweepMarkedInPlace(rows, marked);

console.log(removed);             // 2
console.log(rows.map(r => r.id)); // ["A", "C", "E"]
```

### 6.2. Vì sao giữ được thứ tự?

Mọi phần tử được giữ xuất hiện **một lần theo thứ tự `read` tăng dần**, và được ghi vào các vị trí `write` liên tiếp, cũng tăng dần. Không có thao tác đưa phần tử cuối vào một vị trí ở giữa.

Bất biến sau khi đã xử lý các phần tử `0..read-1`:

> Đoạn `rows[0..write-1]` chứa **đúng những phần tử phải giữ** trong đoạn đã đọc, theo **thứ tự ban đầu**.

Thuật toán có:

- Thời gian \(O(N)\) trong mô hình membership trung bình gần \(O(1)\) của `Set`.
- Bộ nhớ tạm \(O(1)\) cho **giai đoạn compact**, **chưa tính** `Set` dấu đã tạo.
- Một lượt duyệt tuyến tính, thường thuận cho locality hơn nhiều lần `splice` ở giữa.

### 6.3. Điều kiện sử dụng an toàn

Đây là **mutation tại chỗ**. Chỉ dùng khi:

- Caller sở hữu riêng `rows` và không có reader đang yêu cầu snapshot mảng cũ.
- Giai đoạn đánh dấu đã hoàn tất; trong sweep không có callback/async tùy ý làm lỗi nửa chừng.
- Các marker dựa trên **ID ổn định**, không phải index đã thay đổi.
- Bất kỳ `Map<ID, index>` nào cũng được cập nhật/rebuild sau compaction.
- Nguồn đầu vào đã được xác minh không có ID trùng nếu nghiệp vụ yêu cầu duy nhất.

TypeScript `ReadonlySet` chỉ giới hạn API ở mức type, **không đóng băng runtime** của set. Bộ dấu không được bị sửa đồng thời trong khi sweep.

### 6.4. Dùng mảng cờ theo index

Nếu dữ liệu được giữ ở dense slot ổn định trong cả batch, có thể tạo:

```typescript
function sweepFlagsInPlace<T>(
  rows: T[],
  flags: Uint8Array
): number {
  if (flags.length !== rows.length) {
    throw new Error("Số marker và số phần tử không khớp");
  }

  const before = rows.length;
  let write = 0;

  for (let read = 0; read < before; read++) {
    if (flags[read] !== 0) continue;
    rows[write++] = rows[read];
  }

  rows.length = write;
  return before - write;
}
```

`flags[read]` tương ứng với **vị trí của phần tử ở đầu giai đoạn**. Nếu ai đó xóa/chèn/swap phần tử trước sweep, mapping này **không còn hợp lệ**. Cần khóa cấu trúc, version kiểm tra hoặc chuyển sang ID/generation.

## 7. Lọc tạo mảng mới: đơn giản và thuận snapshot

Nếu không muốn sửa mảng đầu vào:

```typescript
type Item = Readonly<{
  id: string;
  expired: boolean;
}>;

const input: ReadonlyArray<Item> = [
  { id: "A", expired: false },
  { id: "B", expired: true },
  { id: "C", expired: false }
];

const retained = input.filter(item => !item.expired);

console.log(retained.map(item => item.id)); // ["A", "C"]
console.log(input.length);                 // 3: nguồn không đổi
```

`filter` giữ thứ tự phần tử còn lại và có chi phí \(O(N)\) trong mô hình phổ biến, nhưng cấp phát một mảng kết quả mới chứa các tham chiếu tới phần tử được giữ. Nó **không tự deep-clone** các object.

Khi cần nhiều reader giữ snapshot cũ, tạo một mảng mới rồi **công bố nguyên mảng** có thể dễ thiết kế hơn mutation tại chỗ. Chi phí:

- Cấp phát mảng mới.
- Trong giai đoạn chuyển tiếp có thể giữ **cả mảng cũ và mới**.
- Nếu object bên trong vẫn có thể bị sửa qua alias, snapshot cũ **không bất biến sâu** chỉ nhờ copy mảng.

### 7.1. Khi nào `filter` hợp lý hơn cờ rồi compact?

- Dữ liệu vừa phải, công việc dọn dẹp không thường xuyên.
- Ưu tiên sự đơn giản và snapshot cũ phải còn truy cập được.
- Không có nhiều index phụ cần sửa gia tăng.
- Predicate thuần, không tạo side effect và không có yêu cầu transaction phức tạp.

### 7.2. Khi nào nên tách mark khỏi `filter`?

- Predicate cần kiểm tra **toàn bộ** rồi mới được thực hiện thay đổi.
- Có nhiều system cùng đóng góp danh sách ID cần xóa.
- Cần dedupe, audit hoặc xác nhận quyền trước commit.
- Có nhiều chỉ mục liên quan phải được cập nhật đồng thời.
- Cần phát hiện kế hoạch cũ qua version.
- Muốn test độc lập “ai cần xóa” và “sweep giữ lại cái gì”.

## 8. So sánh tổng hợp các chiến lược

Giả sử mảng có \(N\) phần tử, \(K\) phần tử cần xóa; bỏ qua chi tiết engine và phân bố vị trí cụ thể.

| Chiến lược | Công việc ước lượng | Bộ nhớ phụ | Giữ thứ tự | Có sửa nguồn? |
|---|---|---|---|---|
| `splice` khi duyệt tiến có quản lý index | Có thể \(O(KN)\) | Thường ít | Có | Có |
| `splice` khi duyệt ngược | Có thể \(O(KN)\) | Thường ít | Có | Có |
| Swap-remove với index đã biết | \(O(K)\) để xóa; còn chi phí tìm | \(O(1)\) mỗi thao tác | **Không** | Có |
| `filter` tạo mảng mới | \(O(N)\) | \(O(N-K)\) tham chiếu | Có | Không |
| Mark bằng `Set<ID>` + stable compaction | Kỳ vọng \(O(N+K)\) nếu đã biết K ID; cộng chi phí chọn | \(O(K)\) dấu, \(O(1)\) cho compact | Có | Có |
| Mark bằng flags + stable compaction | \(O(N)\) cho compact, cộng công chọn | \(O(N)\) byte flags | Có | Có |
| Mark + build snapshot mới và index | Kỳ vọng \(O(N+K)\) cùng chi phí chọn | \(O(N)\) snapshot/index mới | Có | Không sửa snapshot cũ |
| Tombstone rồi dọn định kỳ | Mark có thể \(O(1)\) mỗi ID; sweep tùy cấu trúc | Tồn đọng dữ liệu chưa dọn | Tùy | Có thay đổi logic |

**Không có hàng nào là “luôn nhanh nhất”.**

- Với \(N=20\), vài lần `splice` có thể là lựa chọn dễ đọc nhất.
- Với \(N=1.000.000\), \(K=400.000\) cần loại khỏi mảng có thứ tự, nén một lượt thường đáng cân nhắc.
- Với \(K=3\) và đã có index trực tiếp vào một sparse set **không cần thứ tự**, swap-remove có thể tránh quét \(N\) phần tử.
- Nếu cần giữ snapshot cũ cho reader, `filter` hoặc build một snapshot mới có thể đúng kiến trúc dù dùng nhiều RAM hơn.
- Nếu dữ liệu nằm trong database, việc duyệt một mảng RAM chưa giải quyết tính bền vững và isolation.

### 8.1. Mô hình break-even

Gọi \(c_s\) là chi phí tương đối cho mỗi lần dời phần tử khi `splice`, và \(c_c\) là chi phí trung bình trên mỗi phần tử trong một lượt compact.

Trong trường hợp bất lợi:

\[
T_{\text{splice}}\sim c_sKN,
\qquad
T_{\text{compact}}\sim c_cN+T_{\text{mark}}.
\]

Nếu \(K\) lớn, compact dễ có lợi. Nếu \(K\) rất nhỏ và tìm được index trực tiếp, công việc quét toàn bộ trong compact có thể đắt hơn. **Đây chỉ là mô hình quyết định**, không phải thời gian đo được: phải tính chi phí tạo marker, GC, cache locality và chỉ mục phụ.

## 9. Đánh dấu gì và vào thời điểm nào?

Một điểm quan trọng của mark–then–sweep là **tập cần xóa phải có ngữ nghĩa rõ**.

Giả sử job có:

- `status`: `queued` hoặc `done`.
- `expiresAtMs`: thời điểm hết hạn lưu dữ liệu.
- Quy tắc: chỉ xóa job **đã xong** và **đã qua hạn lưu**.

Điều kiện đúng:

\[
shouldRemove(job, cutoff)
= (job.status=\text{done})\land(job.expiresAtMs\le cutoff).
\]

Một job còn `queued` **không được xóa** chỉ vì `expiresAtMs` đã qua, nếu hợp đồng coi đây là thời hạn lưu cho bản ghi hoàn tất. Nếu nghiệp vụ muốn xóa cả job queued quá thời hạn, đó là **một chính sách khác**, cần thiết kế riêng.

### 9.1. Chốt thời điểm quyết định

Không nên gọi `Date.now()` cho từng phần tử khi muốn dọn một snapshot theo cùng cutoff: job ở đầu và cuối mảng có thể được so với hai thời điểm khác nhau. Hãy **chốt `cutoffMs` một lần** ở đầu batch.

```typescript
type PurgeCandidate = Readonly<{
  id: string;
  status: "queued" | "done";
  expiresAtMs: number;
}>;

function shouldPurge(
  row: PurgeCandidate,
  cutoffMs: number
): boolean {
  return row.status === "done" &&
    row.expiresAtMs <= cutoffMs;
}
```

Đây là một **predicate thuần**: cùng record và cutoff cho cùng kết quả, không phụ thuộc đồng hồ hệ thống ngầm.

### 9.2. Marker có thể cần lý do

Nếu có nhiều lý do khác nhau:

```typescript
type RemovalReason =
  | "RETENTION_EXPIRED"
  | "INVALIDATED_BY_POLICY"
  | "EXPLICIT_USER_REQUEST";

type RemovalMark = Readonly<{
  id: string;
  reason: RemovalReason;
  decidedAtMs: number;
}>;
```

Đừng để lý do thành một nhãn trang trí. Lý do xóa theo yêu cầu người dùng có thể có **deadline, quyền và audit** khác dọn cache tạm; event retention có thể cần đáp ứng luật lưu trữ. Nếu tất cả được gộp vào một cờ boolean, mất khả năng xác minh chính sách.

## 10. Ví dụ TypeScript xuyên suốt: dọn kho job bằng hai giai đoạn

Ví dụ minh họa một **kho job cục bộ** giữ danh sách theo thứ tự, index bằng ID và phiên bản snapshot. Ta thực hiện:

1. Parse dữ liệu không tin cậy thành record đạt hợp đồng.
2. **Mark:** quyết định toàn bộ ID của job đủ điều kiện dọn.
3. **Sweep:** dựng mảng mới và index mới, giữ đúng thứ tự phần tử còn lại.
4. **Publish:** thay snapshot/index/version trong một owner đồng bộ sau khi dựng xong.
5. Kiểm tra snapshot cũ, tình huống không có gì để dọn và lỗi hợp đồng.

Các khối TypeScript từ `10.1` đến `10.6` có thể ghép **theo thứ tự vào cùng một file**. Đây là ví dụ xử lý RAM, **không phải transaction database**.

### 10.1. Hợp đồng dữ liệu và lỗi

```typescript
type JobStatus = "queued" | "done";

type JobRecord = Readonly<{
  id: string;
  status: JobStatus;
  expiresAtMs: number;
  payloadBytes: number;
}>;

type BatchErrorCode =
  | "INVALID_SHAPE"
  | "INVALID_ID"
  | "INVALID_STATUS"
  | "INVALID_TIME"
  | "INVALID_SIZE"
  | "DUPLICATE_ID"
  | "TOO_MANY_RECORDS"
  | "VERSION_OVERFLOW";

type BatchError = Readonly<{
  code: BatchErrorCode;
  path: string;
  message: string;
}>;

type Result<T> =
  | Readonly<{ ok: true; value: T }>
  | Readonly<{ ok: false; error: BatchError }>;

function success<T>(value: T): Result<T> {
  return { ok: true, value };
}

function failure<T = never>(
  code: BatchErrorCode,
  path: string,
  message: string
): Result<T> {
  return {
    ok: false,
    error: { code, path, message }
  };
}

function isRecord(value: unknown): value is Record<string, unknown> {
  return value !== null &&
    typeof value === "object" &&
    !Array.isArray(value);
}

function validJobId(value: unknown): value is string {
  return typeof value === "string" &&
    value.length >= 1 &&
    value.length <= 128 &&
    value.trim() === value;
}

function validTimestamp(value: unknown): value is number {
  return typeof value === "number" &&
    Number.isSafeInteger(value) &&
    value >= 0;
}
```

**Phạm vi minh họa:** ID được yêu cầu là duy nhất trên toàn bộ store. Ứng dụng đa tenant thường cần khóa kết hợp `(tenantId, jobId)` hoặc phân vùng rõ, không dùng một ID không có phạm vi để truy cập dữ liệu giữa tenant. `payloadBytes` là metadata số byte, **không phải payload được giữ thực sự** trong ví dụ.

### 10.2. Kiểm tra đầu vào trước khi dựng index

```typescript
function parseJobs(raw: unknown): Result<ReadonlyArray<JobRecord>> {
  if (!Array.isArray(raw)) {
    return failure(
      "INVALID_SHAPE",
      "$",
      "Kho job phải được biểu diễn bằng một mảng."
    );
  }

  if (raw.length > 1_000_000) {
    return failure(
      "TOO_MANY_RECORDS",
      "$",
      "Vượt giới hạn một triệu job trong ví dụ."
    );
  }

  const seen = new Set<string>();
  const jobs: JobRecord[] = [];

  for (let i = 0; i < raw.length; i++) {
    const value: unknown = raw[i];
    const path = "$[" + i + "]";

    if (!isRecord(value)) {
      return failure(
        "INVALID_SHAPE",
        path,
        "Mỗi job phải là object."
      );
    }

    if (!validJobId(value.id)) {
      return failure(
        "INVALID_ID",
        path + ".id",
        "ID không hợp lệ hoặc chưa chuẩn hóa."
      );
    }

    if (value.status !== "queued" && value.status !== "done") {
      return failure(
        "INVALID_STATUS",
        path + ".status",
        "Trạng thái job không hợp lệ."
      );
    }

    if (!validTimestamp(value.expiresAtMs)) {
      return failure(
        "INVALID_TIME",
        path + ".expiresAtMs",
        "Thời điểm hết hạn phải là số nguyên không âm."
      );
    }

    if (!validTimestamp(value.payloadBytes)) {
      return failure(
        "INVALID_SIZE",
        path + ".payloadBytes",
        "Kích thước payload phải là số nguyên không âm."
      );
    }

    if (seen.has(value.id)) {
      return failure(
        "DUPLICATE_ID",
        path + ".id",
        "ID job phải duy nhất trong store."
      );
    }

    seen.add(value.id);

    // Các trường nguyên thủy được copy; không giữ alias tới input.
    jobs.push(Object.freeze({
      id: value.id,
      status: value.status,
      expiresAtMs: value.expiresAtMs,
      payloadBytes: value.payloadBytes
    }));
  }

  return success(jobs);
}
```

**Không dùng `JSON.parse(payload) as JobRecord[]` thay cho validation runtime.** TypeScript cast không kiểm tra kiểu. Adapter thực còn phải giới hạn bytes, số record, độ sâu JSON, thời gian parse và quyền truy cập trước khi chấp nhận dữ liệu.

### 10.3. Kho job và kết quả dọn dẹp

```typescript
type JobSnapshot = Readonly<{
  version: number;
  rows: ReadonlyArray<JobRecord>;
}>;

type PurgeSummary = Readonly<{
  scanned: number;
  marked: number;
  removed: number;
  remaining: number;
  version: number;
}>;

class JobBatchStore {
  #rows: ReadonlyArray<JobRecord>;
  #byId: Map<string, JobRecord>;
  #version = 0;

  private constructor(rows: ReadonlyArray<JobRecord>) {
    this.#rows = Object.freeze(rows.slice());
    this.#byId = new Map(
      rows.map(row => [row.id, row] as const)
    );
  }

  static create(raw: unknown): Result<JobBatchStore> {
    const parsed = parseJobs(raw);
    if (!parsed.ok) {
      return { ok: false, error: parsed.error };
    }

    return success(new JobBatchStore(parsed.value));
  }

  get version(): number {
    return this.#version;
  }

  get size(): number {
    return this.#rows.length;
  }

  readById(id: string): JobRecord | undefined {
    return this.#byId.get(id);
  }

  snapshot(): JobSnapshot {
    return Object.freeze({
      version: this.#version,
      rows: this.#rows
    });
  }

  purgeCompleted(cutoffMs: number): Result<PurgeSummary> {
    if (!validTimestamp(cutoffMs)) {
      return failure(
        "INVALID_TIME",
        "cutoffMs",
        "Thời điểm dọn không hợp lệ."
      );
    }

    const before = this.#rows;
    const markedIds = new Set<string>();

    // MARK: đánh giá trên một snapshot, chưa thay cấu trúc.
    for (const row of before) {
      if (
        row.status === "done" &&
        row.expiresAtMs <= cutoffMs
      ) {
        markedIds.add(row.id);
      }
    }

    if (markedIds.size === 0) {
      // Không có thay đổi: không tăng version và không cấp phát
      // một bản sao toàn bộ chỉ để giữ lại dữ liệu cũ.
      return success({
        scanned: before.length,
        marked: 0,
        removed: 0,
        remaining: before.length,
        version: this.#version
      });
    }

    if (this.#version >= Number.MAX_SAFE_INTEGER) {
      return failure(
        "VERSION_OVERFLOW",
        "version",
        "Không thể công bố phiên bản tiếp theo."
      );
    }

    // SWEEP: tạo trạng thái mới nhưng CHƯA công bố.
    const nextRows: JobRecord[] = [];
    const nextById = new Map<string, JobRecord>();

    for (const row of before) {
      if (markedIds.has(row.id)) continue;

      nextRows.push(row);          // Giữ thứ tự ổn định.
      nextById.set(row.id, row);  // Xây index khớp snapshot mới.
    }

    // COMMIT: không có await/callback ngoài giữa các phép gán.
    // Chỉ owner của store mới được thay hai cấu trúc này.
    this.#rows = Object.freeze(nextRows);
    this.#byId = nextById;
    this.#version++;

    return success({
      scanned: before.length,
      marked: markedIds.size,
      removed: markedIds.size,
      remaining: this.#rows.length,
      version: this.#version
    });
  }
}
```

### 10.4. Điều gì làm hai giai đoạn này an toàn?

Trong `purgeCompleted`:

- Dùng `cutoffMs` của caller, **không đọc đồng hồ giữa vòng lặp**.
- Mark dựa trên dữ liệu đã parse và snapshot hiện tại; **chưa sửa nguồn**.
- Dấu là **ID**, không phụ thuộc vị trí khi compact.
- Nếu không có gì cần xóa, giữ snapshot/version nguyên vẹn.
- Nếu không thể tăng version, báo lỗi **trước khi sửa dữ liệu**.
- Tạo đầy đủ **mảng và index mới**; chỉ sau đó mới công bố.
- Không có `await` hoặc callback bên ngoài trong vùng commit.
- Snapshot cũ là mảng được `Object.freeze` và các record chứa trường nguyên thủy được `Object.freeze`; reader không thấy nội dung cũ bị sửa ngầm thông qua đường API này.

Một phép gán nhiều trường **không phải giao dịch nguyên tử phần cứng hoặc đa luồng**. Trong mô hình JavaScript đồng bộ một owner, code khác thông thường không thể chen vào giữa các câu lệnh gán nếu không có callback/yield. Hệ thống sử dụng shared memory, native addons hoặc nhiều process phải thiết kế cơ chế đồng bộ riêng.

### 10.5. Chạy thử: xóa đúng tập, giữ thứ tự và snapshot

```typescript
const created = JobBatchStore.create([
  {
    id: "A",
    status: "done",
    expiresAtMs: 500,
    payloadBytes: 128
  },
  {
    id: "B",
    status: "queued",
    expiresAtMs: 100,
    payloadBytes: 256
  },
  {
    id: "C",
    status: "done",
    expiresAtMs: 2_000,
    payloadBytes: 512
  },
  {
    id: "D",
    status: "done",
    expiresAtMs: 1_000,
    payloadBytes: 64
  }
]);

if (created.ok) {
  const store = created.value;
  const oldSnapshot = store.snapshot();

  const result = store.purgeCompleted(1_000);

  if (result.ok) {
    console.log(result.value.removed);   // 2
    console.log(result.value.remaining); // 2
    console.log(result.value.version);   // 1
  }

  console.log(
    store.snapshot().rows.map(row => row.id)
  ); // ["B", "C"]

  console.log(
    oldSnapshot.rows.map(row => row.id)
  ); // ["A", "B", "C", "D"] — snapshot cũ không bị sửa

  console.log(store.readById("A")); // undefined
  console.log(store.readById("C")?.status); // "done"

  const repeated = store.purgeCompleted(1_000);

  if (repeated.ok) {
    console.log(repeated.value.removed); // 0
    console.log(repeated.value.version); // 1, không tăng vô ích
  }
}
```

Quy tắc `expiresAtMs <= cutoffMs` loại đúng các job `A` và `D`, kể cả `D` hết hạn **đúng tại cutoff**. `B` đã qua thời hạn nhưng còn `queued`, nên **không bị xóa**. `C` đã `done` nhưng chưa đến hạn lưu.

### 10.6. Test lỗi: không tạo trạng thái nửa chừng

```typescript
const invalid = JobBatchStore.create([
  {
    id: "A",
    status: "done",
    expiresAtMs: 100,
    payloadBytes: 10
  },
  {
    id: "A",
    status: "done",
    expiresAtMs: 200,
    payloadBytes: 20
  }
]);

console.log(invalid.ok); // false: DUPLICATE_ID

const good = JobBatchStore.create([
  {
    id: "X",
    status: "done",
    expiresAtMs: 100,
    payloadBytes: 1
  }
]);

if (good.ok) {
  const before = good.value.snapshot();

  const failureResult = good.value.purgeCompleted(NaN);
  console.log(failureResult.ok); // false: INVALID_TIME

  console.log(good.value.version === before.version); // true
  console.log(good.value.size === before.rows.length); // true
}
```

Bài học chính: **một vòng lặp xóa nhanh nhưng làm thay đổi dữ liệu trước khi biết toàn bộ input hợp lệ là thiết kế rủi ro**. Tách mark/sweep có thể làm failure boundary rõ ràng hơn.

## 11. Đổi từ copy snapshot sang compact tại chỗ khi nào?

Ví dụ `JobBatchStore` tạo snapshot mới để giữ tính bất biến theo phiên bản. Khi số record rất lớn và batch chạy liên tục, chi phí mảng mới và index mới có thể đáng kể.

Có thể chọn **compact tại chỗ** nếu:

1. Chỉ **một owner** được quyền sửa buffer.
2. Không có reader đang giữ mảng/index cũ.
3. Mark đã được xác minh xong và không có thay đổi cấu trúc chen vào.
4. Có cách rebuild index hoặc cập nhật mọi vị trí bị thay đổi.
5. Có chiến lược dọn marker và giải phóng tham chiếu.

### 11.1. Rebuild index sau compact

```typescript
type IndexedItem = Readonly<{ id: string; score: number }>;

function rebuildIndex(
  rows: ReadonlyArray<IndexedItem>
): Map<string, number> {
  const byId = new Map<string, number>();

  for (let i = 0; i < rows.length; i++) {
    if (byId.has(rows[i].id)) {
      throw new Error("ID trùng sau compact");
    }
    byId.set(rows[i].id, i);
  }

  return byId;
}
```

Nếu mảng cũ có index `A→0, B→1, C→2` và B bị xóa, index của C đổi sang 1. Nếu chỉ xóa `B` khỏi Map mà vẫn giữ `C→2`, lookup sau đó sẽ sai hoặc vượt mảng.

**Không bao giờ coi `Map<ID, index>` tự cập nhật** khi array bị `splice`, `filter`, stable compact hoặc swap-remove.

### 11.2. Tính ổn định của handle

Một index thô `2` không phải danh tính ổn định khi các record di chuyển. Có thể giải quyết bằng:

- ID ổn định + mapping từ ID đến vị trí hiện tại.
- Entity handle gồm `slot + generation` trong ECS.
- Không để reader giữ vị trí cũ qua lần structural change.
- Snapshot version và truy cập theo API thay vì alias buffer.

Tránh dùng chỉ số mảng như khóa chính nghiệp vụ nếu lifecycle liên tục thay đổi.

## 12. ECS và deferred despawn: trường hợp điển hình của mark–sweep

Một system nhận diện entity chết sau khi cập nhật Health. Nếu nó **hủy entity ngay trong lúc duyệt query**, storage có thể dùng swap-remove khiến entity khác bị chuyển tới vị trí đang xét, hoặc entity chuyển archetype.

```text
Query: all(Health, Position)
System: nếu Health.current <= 0 thì Despawn

Rủi ro khi xóa ngay:
  entity bị chuyển slot
  iterator / query cache có thể mất hiệu lực
  entity kế tiếp bị bỏ sót
  component reference cũ trở nên stale
```

### 12.1. Lưu lệnh, áp dụng sau vòng duyệt

```typescript
type EntityHandle = Readonly<{
  id: number;
  generation: number;
}>;

type DespawnCommand = Readonly<{
  entity: EntityHandle;
  reason: "HEALTH_DEPLETED";
}>;

// Pseudocode theo một giao diện World có lifecycle checks:
function collectDeadEntities(
  world: {
    queryHealth(): ReadonlyArray<EntityHandle>;
    getHealth(e: EntityHandle): number | undefined;
  }
): ReadonlyArray<DespawnCommand> {
  const commands: DespawnCommand[] = [];

  for (const entity of world.queryHealth()) {
    const health = world.getHealth(entity);

    if (health !== undefined && health <= 0) {
      commands.push({
        entity,
        reason: "HEALTH_DEPLETED"
      });
    }
  }

  return commands;
}
```

Sau đó, ở ranh giới an toàn:

```text
commands = collectDeadEntities(world)

for command in deduplicated(commands):
    if world.isAlive(command.entity):
        world.destroy(command.entity)
    else:
        apply policy for stale command

world.refreshQueryIndexesIfRequired()
```

Đây là **deferred structural command**. Lợi ích:

- Không thay đổi tập entity trong giai đoạn quyết định.
- Có thể gom lệnh từ nhiều system rồi giải quyết xung đột.
- Có chỗ kiểm tra **generation** và trạng thái trước commit.
- Có thể ghi log hoặc metric trên số lệnh đã lên kế hoạch mà không làm thay đổi vòng duyệt.

### 12.2. Không được quên conflict giữa các lệnh

Một entity có thể bị hai system cùng đánh dấu:

```text
Damage System:  Despawn(E)
Lifetime System: Despawn(E)
Spawner System:  AddComponent(E, Trail)
```

Cần chính sách:

- Dedupe `Despawn(E)` theo entity handle, **bao gồm generation**.
- Lệnh gắn component vào entity đã bị despawn có được bỏ qua hay báo lỗi?
- Thứ tự commit các nhóm lệnh có ý nghĩa hay không?
- Hủy entity có cần phát event đúng **một lần**?
- Khi một ID được tái sử dụng, lệnh cũ có thể nhầm entity mới không?

**Một `Set<number>` chỉ lưu slot ID có thể không đủ** nếu slot đã được tái sử dụng. Trong một world có generation, key lệnh hoặc phép kiểm tra cuối phải bao gồm generation.

### 12.3. Mark–sweep không phải snapshot toàn bộ trạng thái

Danh sách entity được query ở đầu frame có thể ổn định, nhưng **Health và Position có thể bị sửa** bởi các system khác. Nếu quyết định despawn phải dựa trên cùng một tick, cần snapshot, thứ tự scheduler hoặc quyền ghi/đọc được quy định.

Deferred command giải quyết vấn đề **thay đổi cấu trúc khi đang duyệt**; nó không tự giải quyết mọi data race, snapshot consistency hay side effect.

## 13. Khi điều kiện xóa phụ thuộc vào các phần tử khác

Mark–sweep đặc biệt hữu ích khi quyết định “xóa ai” không độc lập.

### 13.1. Ví dụ: chỉ giữ event cuối của mỗi ID

```text
Input theo thứ tự:
  A@1, B@2, A@3, C@4, B@5

Yêu cầu:
  chỉ giữ event cuối của mỗi ID, giữ thứ tự tương đối.

Output:
  A@3, C@4, B@5
```

Nếu xóa những event cũ ngay khi gặp event mới, bạn phải quản lý cả index, vị trí bị dịch và thứ tự đầu ra. Một cách hai giai đoạn:

1. Duyệt input từ cuối về đầu; `Set<ID>` ghi nhận ID đã thấy và **đánh dấu những event trùng trước đó**.
2. Duyệt input từ đầu; chỉ copy những event không bị đánh dấu.

```typescript
type VersionedEvent = Readonly<{
  id: string;
  sequence: number;
}>;

function keepLastById(
  events: ReadonlyArray<VersionedEvent>
): ReadonlyArray<VersionedEvent> {
  const seen = new Set<string>();
  const remove = new Uint8Array(events.length);

  for (let i = events.length - 1; i >= 0; i--) {
    if (seen.has(events[i].id)) {
      remove[i] = 1;
    } else {
      seen.add(events[i].id);
    }
  }

  const kept: VersionedEvent[] = [];
  for (let i = 0; i < events.length; i++) {
    if (remove[i] === 0) kept.push(events[i]);
  }

  return kept;
}

const events: ReadonlyArray<VersionedEvent> = [
  { id: "A", sequence: 1 },
  { id: "B", sequence: 2 },
  { id: "A", sequence: 3 },
  { id: "C", sequence: 4 },
  { id: "B", sequence: 5 }
];

console.log(keepLastById(events).map(e => e.sequence));
// [3, 4, 5]
```

**Điều kiện hợp đồng:** input đã được sắp theo thứ tự mong muốn và “cuối” nghĩa là **vị trí xuất hiện cuối trong input**. Nếu thực tế cần event có timestamp lớn nhất bất kể vị trí, thuật toán phải so timestamp, tie-break và xử lý event đến muộn.

### 13.2. Phân biệt tính toán và tác động phụ

Hàm `keepLastById` không gửi email, trừ tiền hoặc ghi DB cho mỗi event. Nó chỉ **chọn dữ liệu**. Nếu mỗi event có side effect, việc loại event “cũ” sau khi đã phát side effect không thể đảo ngược hậu quả.

Cần thiết kế **dedupe trước khi tác động** hoặc idempotency ở ranh giới lưu trữ. Không dùng mark–sweep sau xử lý để tuyên bố “exactly once” nếu tác động đã xảy ra nhiều lần.

## 14. Tombstone và xóa logic: dọn dẹp có thể bị trì hoãn

Một **tombstone** là dấu cho biết bản ghi/slot đã bị xóa **về mặt logic** nhưng có thể chưa được thu hồi hoàn toàn trong cấu trúc vật lý.

Ví dụ một danh sách session:

```typescript
type Session = Readonly<{
  id: string;
  closedAtMs: number | null;
}>;

// Nếu closedAtMs != null, reader thông thường không được coi session active.
```

Khi một session bị đóng, ta có thể đánh dấu `closedAtMs` thay vì ngay lập tức di chuyển tất cả entry. Sau đó một job định kỳ **compact** danh sách hoặc loại bản ghi theo chính sách giữ lại.

### 14.1. Vì sao tombstone hữu ích?

- Tránh structural change ngay lúc đang duyệt.
- Có thể ghi nhận thời điểm/lý do xóa.
- Cho phép xử lý nhiều lần mark trước một lần sweep.
- Trong một số cấu trúc hash hoặc log, tombstone giữ thông tin cần thiết cho tìm kiếm/đồng bộ.
- Trong hệ thống phân tán, dấu xóa có thể cần để replica chậm biết bản ghi từng tồn tại rồi bị xóa.

### 14.2. Chi phí của tombstone

- Bản ghi và payload có thể vẫn chiếm RAM/đĩa.
- Reader phải loại tombstone ở mọi đường đọc có liên quan.
- Index có thể có nhiều entry “chết”, khiến hiệu năng suy giảm.
- Cleanup phải có SLA, watermark hoặc ngưỡng; nếu bỏ quên, backlog có thể tăng vô hạn.
- Xóa tombstone quá sớm trong một hệ thống đồng bộ/replication có thể khiến dữ liệu **xuất hiện trở lại** ở replica chưa nhận được thông tin xóa, tùy giao thức.

Tombstone **không tự bảo đảm xóa dữ liệu nhạy cảm** khỏi mọi bản sao, log, backup hoặc cache. Chính sách bảo mật và lưu giữ phải được xử lý ở tầng hệ thống.

### 14.3. Mark–sweep của ứng dụng khác garbage collector

Trong bộ thu gom rác **mark-and-sweep GC** cổ điển, giai đoạn mark thường đánh dấu **đối tượng còn reachable từ roots để GIỮ**, rồi sweep thu hồi đối tượng **không được mark**.

Trong ví dụ ứng dụng ở bài này, marker thường nghĩa là **cần XÓA**. Hai quy ước có thể **ngược nhau**!

Đừng lấy tên “mark-and-sweep” rồi giả định bit marker có cùng ý nghĩa trong mọi hệ thống. Đặt tên rõ: `markedForRemoval` hoặc `reachableForRetention`, và test quy tắc tương ứng.

### 14.4. Xóa khỏi mảng không đồng nghĩa GC sẽ thu hồi ngay

Sau compact, object cũ chỉ có thể được thu hồi khi **không còn tham chiếu sống** nào giữ nó. Những nơi khác có thể vẫn tham chiếu:

- `Map`/`Set` index phụ chưa được xóa.
- Snapshot cũ vẫn được reader giữ.
- Closure, hàng đợi sự kiện, cache hoặc timer.
- Log/buffer tạm hoặc reference trong subsystem khác.

Ngay cả khi object không còn reachable, **thời điểm GC thực chạy do runtime quyết định**. Không dùng việc `array.length` giảm như bằng chứng rằng RSS phải giảm tức thì.

## 15. Xóa trong database: soft delete và cleanup vật lý

Một cơ sở dữ liệu có cơ chế transaction, khóa ngoại, query plan và concurrency; không thể suy từ thao tác `Array.splice` sang chiến lược xóa hàng triệu record trong SQL.

### 15.1. Xóa logic trước

```sql
-- Ví dụ PostgreSQL với cột deleted_at.
UPDATE jobs
SET deleted_at = CURRENT_TIMESTAMP
WHERE id = $1
  AND deleted_at IS NULL;
```

Các query đọc “job đang hoạt động” phải lọc đúng `deleted_at IS NULL`, hoặc có view/chính sách đọc chuẩn. Unique constraint, foreign key, audit và bản sao còn phải được thiết kế theo hợp đồng ứng dụng.

**Soft delete không tự xóa vật lý**, không tự đáp ứng mọi yêu cầu xóa dữ liệu và cũng không bảo đảm cập nhật nhiều bảng nguyên tử nếu không có transaction phù hợp.

### 15.2. Dọn vật lý theo lô có giới hạn

Một mẫu SQL minh họa cho PostgreSQL:

```sql
WITH candidates AS (
  SELECT id
  FROM jobs
  WHERE status = 'done'
    AND expires_at <= $1
  ORDER BY id
  LIMIT $2
  FOR UPDATE SKIP LOCKED
)
DELETE FROM jobs AS j
USING candidates AS c
WHERE j.id = c.id
RETURNING j.id;
```

Ý tưởng:

1. Chọn một số record có thể dọn theo điều kiện.
2. Khóa những record phù hợp trong transaction của lệnh.
3. Xóa nhóm đó theo một thao tác SQL.
4. Trả ID để ghi nhận kết quả.

**Lưu ý:** đây là ví dụ của một loại database và một schema giả định. `SKIP LOCKED` có thể bỏ qua record đang bị khóa, nên cần chạy lại để dọn phần còn lại. Cần limit an toàn, index, quan sát lock/WAL, foreign keys, transaction scope và quyền/tenant. Nếu dùng nhiều worker, cần chiến lược tránh việc hai worker cùng dọn hoặc làm starvation.

### 15.3. Ranh giới atomicity

Trong RAM, việc dựng `nextRows` rồi thay biến tham chiếu trong một owner là một bước **công bố snapshot cục bộ**.

Trong database, xóa/đánh dấu nhiều record cần **transaction và isolation** để bảo vệ đúng các điều kiện khi có writer đồng thời.

Trong hệ thống nhiều dịch vụ, **gửi event “đã xóa” và commit database** là hai tác động có thể thất bại riêng. Cần outbox, idempotency, retry và recovery theo thiết kế — không thể chỉ dùng một `Set` marker trong process để bảo đảm exactly-once.

## 16. Thời điểm dọn: mỗi tick, theo ngưỡng hay ở cuối batch?

Có ba lịch cleanup phổ biến:

| Thời điểm | Lợi ích | Đánh đổi |
|---|---|---|
| **Ngay sau khi mark trong cùng batch** | Trạng thái gọn và dễ hiểu, ít tombstone tồn đọng | Sweep nhiều lần nếu batch quá nhỏ |
| **Cuối frame/tick** | Không phá iteration ECS; đồng bộ với scheduler | Entity “chờ despawn” còn tồn tại tạm thời |
| **Định kỳ hoặc khi vượt ngưỡng** | Có thể gom nhiều lần mark thành một lượt cleanup | Bộ nhớ tồn đọng, reader cần lọc marker, spike cleanup |

### 16.1. Một chính sách theo tỷ lệ tombstone

Giả sử một mảng chứa \(N\) slot và \(D\) slot được mark. Có thể chọn dọn khi:

\[
\frac{D}{N} \ge \tau,
\]

với \(\tau\) là ngưỡng do hệ thống định nghĩa, chẳng hạn 0,2 **chỉ như giá trị thí nghiệm**. Không có tỷ lệ tối ưu phổ quát. Nếu \(N=0\), phải xử lý riêng để tránh chia cho 0.

Ngoài tỷ lệ, cần quan sát:

- Số byte retained bởi tombstone, không chỉ số slot.
- Thời gian dọn một lượt và p99 latency.
- Số marker mới mỗi giây.
- Tốc độ dọn/s, giới hạn backlog.
- Thời gian tối đa một item được phép giữ sau khi mark.
- Tác động của giữ snapshot cũ và GC.

### 16.2. Bài toán backlog

Giả sử mỗi giây có 5.000 bản ghi bị mark, nhưng cleanup chỉ dọn bền vững 4.000 bản ghi/s. Trong giai đoạn tải ổn định trước các biện pháp điều tiết, backlog sẽ tăng khoảng **1.000 bản ghi/s**.

Việc “đã mark” không có nghĩa “đã giải phóng tài nguyên”. Cần tăng năng lực dọn, giảm đầu vào, chia batch, backpressure, giới hạn retention hoặc điều chỉnh kiến trúc lưu trữ, tùy hợp đồng.

### 16.3. Cân bằng throughput và tail latency

Một lần quét/compact 10 triệu phần tử có thể tạo **spike CPU, allocation hoặc pause**. Chia cleanup thành nhiều chunk có thể giảm thời gian một lượt, nhưng làm tăng trạng thái trung gian cần quản lý.

Nếu cần đảm bảo mỗi tick không quá một ngân sách thời gian, có thể dùng **incremental sweep** với cursor. Nhưng phải xác định:

- Cursor tham chiếu snapshot/version nào?
- Trong lúc cursor chưa xong có ai được sửa mảng không?
- Reader có thấy những phần tử đã đánh dấu chưa dọn không?
- Khi dừng/khôi phục giữa chừng, làm sao không xử lý trùng hoặc bỏ sót?

Đây là chỗ đánh đổi giữa **đơn giản, tính nguyên khối và latency**.

## 17. Streaming và dữ liệu không thể giữ hết trong RAM

Với một file hoặc stream rất lớn, không nên tải toàn bộ dữ liệu, tạo một `Set` marker khổng lồ rồi mới quyết định dọn nếu không cần.

Một pipeline streaming có thể:

1. Đọc từng chunk.
2. Kiểm tra record và áp dụng predicate.
3. Ghi record được giữ vào **đầu ra tạm**.
4. Flush/sync theo giao thức lưu trữ thích hợp.
5. Chỉ khi toàn bộ thành công mới công bố file/phiên bản mới.

```mermaid
flowchart TD
    S["Input stream"] --> C["Đọc chunk có giới hạn"]
    C --> V["Validate và chọn giữ/xóa"]
    V --> O["Ghi vào output tạm"]
    O --> Q{"Còn dữ liệu?"}
    Q -->|Có| C
    Q -->|Không| F["Kiểm tra toàn vẹn đầu ra"]
    F --> P["Publish/swap phiên bản"]
```

Đây là dạng **stable filtering/compaction qua stream**. Không cần giữ toàn bộ input trong RAM nếu mỗi record có thể quyết định độc lập.

Nhưng nếu luật xóa phụ thuộc vào **sự kiện cuối cùng của cùng ID** nằm tận cuối file, một lượt streaming đơn giản chưa đủ. Có thể cần:

- Hai lượt đọc.
- External sort hoặc index trên đĩa.
- State bounded trong database/kv-store.
- Watermark, cửa sổ thời gian và chính sách event đến muộn.

**Không thay thuật toán chỉ để có tính tuần tự** nếu điều đó khiến điều kiện nghiệp vụ không còn đúng.

## 18. Quyền sở hữu, đồng thời và phiên bản

Mark và sweep có thể diễn ra ở hai thời điểm. Nếu một writer khác thay đổi dữ liệu giữa chúng, marker có thể **stale**.

### 18.1. Stale index

```text
Tại version 8:
  index 3 = Entity A
  đánh dấu slot 3 cần xóa

Trong lúc chờ:
  Entity A bị xóa
  slot 3 được dùng cho Entity B

Sweep dựa trên index 3:
  có thể xóa nhầm Entity B.
```

Để tránh:

- Mark bằng **ID/generation** chứ không chỉ slot khi vòng đời có tái sử dụng.
- Gắn marker với `structuralVersion` hoặc epoch.
- Không cho thay đổi cấu trúc giữa mark/sweep, hoặc phải kiểm tra và **lập kế hoạch lại** nếu version không khớp.
- Revalidate luật nghiệp vụ tại commit nếu có nguồn thay đổi.
- Thực hiện qua một command queue thuộc sở hữu một writer.

### 18.2. Snapshot danh sách khác snapshot dữ liệu

Một `Array<EntityHandle>` copy tại thời điểm query chỉ giữ **danh sách handle**. Component values có thể đổi ngay sau đó. Một `ReadonlyArray<JobRecord>` giữ các record immutable trong ví dụ job cho snapshot giá trị tốt hơn, nhưng việc đọc dữ liệu **ngoài process** vẫn có thể thay đổi.

Nếu quyết định xóa cần nhất quán với trạng thái database, hãy dùng transaction/snapshot read hoặc optimistic version phù hợp.

### 18.3. Không có `await` giữa prepare và commit cục bộ

Một hàm:

```typescript
// Pseudocode phản ví dụ:
const toRemove = await findCandidates();
await notifyExternalService();
compactArray(toRemove);
```

không có nghĩa cấu trúc vẫn y như khi `findCandidates` chạy. Trong thời gian `await`, các tác vụ khác có thể sửa dữ liệu.

Nếu phải làm I/O:

1. Chụp snapshot/version và danh sách ID.
2. Thực hiện I/O bên ngoài vùng ghi.
3. Khi quay lại, kiểm tra **version, quyền, điều kiện xóa và vòng đời**.
4. Commit có kiểm soát; nếu conflict, retry hoặc từ chối có ghi nhận.

Một biến `isDeleting=true` tự đặt cũng chưa đủ làm khóa đa process.

### 18.4. Data race và false sharing

Với nhiều worker ghi cùng buffer, cần lock/atomic hoặc phân vùng độc quyền. Ngay cả khi worker ghi các slot khác nhau, nếu slot nằm trên **cùng cache line**, vẫn có thể gặp false sharing và coherence traffic.

Nếu chạy trên `SharedArrayBuffer`, JavaScript `Atomics` có phạm vi áp dụng riêng đối với các typed array hợp lệ; không được coi một vòng gán trên Array bình thường là transaction xuyên worker.

## 19. Xử lý lỗi: fail-fast, thu thập lỗi và cleanup tài nguyên

Một batch có thể chứa phần tử sai hợp đồng.

### 19.1. Fail-fast trước khi sửa

Nếu phải bảo đảm **không xóa gì khi batch có lỗi**, hãy:

1. Validate toàn bộ input, ID, quyền và điều kiện.
2. Xây kế hoạch mark.
3. Kiểm tra mọi điều kiện còn lại.
4. Dựng trạng thái mới.
5. Chỉ commit khi không có lỗi.

Đây là lý do ví dụ `JobBatchStore` parse trước và build snapshot mới trước khi công bố.

### 19.2. Partial success có chủ đích

Nếu bài toán cho phép “100 job, 3 sai, 97 job vẫn được xử lý”, hãy biểu diễn tường minh:

```typescript
type PerItemOutcome =
  | Readonly<{ id: string; status: "REMOVED" }>
  | Readonly<{ id: string; status: "SKIPPED" }>
  | Readonly<{
      id: string;
      status: "FAILED";
      code: string;
    }>;
```

Khi đó client phải biết **job nào đã bị xóa, job nào chưa** để retry an toàn. Không trả một boolean `true` cho cả batch khi có kết quả một phần.

### 19.3. Cleanup ngoài heap có thể thất bại

Giả sử một entity sở hữu file handle hoặc resource GPU. Xóa entity khỏi danh sách không tự đóng file hay giải phóng resource. Có thể phải:

- Phân biệt **prepare-to-destroy** và **resource release**.
- Dùng `try/finally` hoặc scope-based resource management phù hợp ngôn ngữ.
- Đảm bảo close/release idempotent nếu retry.
- Theo dõi trạng thái thất bại để dọn tiếp; không đánh dấu “đã giải phóng” khi thực tế còn resource.
- Không gọi I/O bất định trong critical section đang giữ các bất biến mảng/index.

Mark–sweep giúp tổ chức **thời điểm**, không giải quyết mọi lỗi của giải phóng tài nguyên.

## 20. Đo hiệu năng công bằng giữa xóa ngay và mark–sweep

Một microbenchmark hợp lý phải làm **cùng công việc và cho cùng kết quả**.

### 20.1. Ba phương án cần so

1. **Reverse splice:** duyệt từ cuối và xóa bằng `splice`.
2. **Stable compaction:** tạo marker trước, nén trong một lượt.
3. **Filter snapshot:** tạo mảng mới, không sửa nguồn.

Nếu thêm **swap-remove**, phải xác định rằng thứ tự không quan trọng hoặc so **tập ID** chứ không so đúng thứ tự mảng.

### 20.2. Khung benchmark minh họa

```typescript
type BenchRow = Readonly<{
  id: number;
  remove: boolean;
}>;

function reverseSplice(rows: BenchRow[]): void {
  for (let i = rows.length - 1; i >= 0; i--) {
    if (rows[i].remove) rows.splice(i, 1);
  }
}

function stableCompact(rows: BenchRow[]): void {
  let write = 0;
  for (let read = 0; read < rows.length; read++) {
    if (!rows[read].remove) {
      rows[write++] = rows[read];
    }
  }
  rows.length = write;
}

function filterSnapshot(
  rows: ReadonlyArray<BenchRow>
): ReadonlyArray<BenchRow> {
  return rows.filter(row => !row.remove);
}

function ids(rows: ReadonlyArray<BenchRow>): number[] {
  return rows.map(row => row.id);
}

function sameIds(a: number[], b: number[]): boolean {
  return a.length === b.length &&
    a.every((id, i) => id === b[i]);
}
```

Để so sánh ba phương án, **tạo bản sao input cho từng lượt**, gọi hàm tương ứng và kiểm tra `sameIds` trước khi xem kết quả tốc độ. `reverseSplice` và `stableCompact` sửa bản sao riêng; `filterSnapshot` trả mảng mới.

**Đây là các hàm phục vụ phép thử**, không phải kết quả benchmark được chạy trong bài.

### 20.3. Mẫu dữ liệu cần thử

| Kịch bản | \(N\) | Tỷ lệ xóa | Điều cần quan sát |
|---|---:|---:|---|
| Rất nhỏ | 20 | 10% | Overhead hàm, độ đơn giản |
| Xóa thưa | 100.000 | 0,01% | Có đáng quét toàn bộ? |
| Xóa vừa | 100.000 | 10% | Splice dồn phần tử và compaction |
| Xóa dày | 1.000.000 | 70% | Throughput, peak RAM, GC |
| Xóa ở đầu | 100.000 | 10% đầu mảng | Trường hợp bất lợi cho splice |
| Xóa ở cuối | 100.000 | 10% cuối mảng | Trường hợp thuận lợi hơn cho splice |
| Dữ liệu có payload lớn | 100.000 | 20% | Retained references và GC |
| Nhiều index phụ | 100.000 | 20% | Chi phí rebuild/update index |

Không dùng chỉ một phân bố ngẫu nhiên rồi kết luận “compaction nhanh gấp X lần trong mọi trường hợp”. Vị trí các phần tử cần xóa có thể thay đổi kết quả đáng kể.

### 20.4. Đo đầy đủ chứ không chỉ vòng lặp

Cần báo:

- Thời gian **đánh dấu** theo predicate.
- Thời gian **sweep/compact/filter**.
- Thời gian **cập nhật index** hoặc query cache.
- Thời gian **giải phóng tài nguyên** ngoài RAM, nếu có.
- Allocation rate, GC pause, peak heap/RSS.
- Tính đúng: thứ tự, ID, số lượng, duplicate, lỗi.
- Độ trễ của từng tick hoặc p95/p99 khi cleanup chạy cạnh request khác.
- Mức sử dụng CPU và memory bandwidth nếu phần cứng hỗ trợ profiling.

**So công bằng:** nếu reverse splice tự kiểm tra predicate còn mark–sweep có bước đánh dấu riêng, tổng thời gian của mark–sweep phải **bao gồm bước mark**. Nếu một bên cần rebuild index còn bên kia không, phải giải thích tại sao hoặc tính cùng nghĩa tổng công việc.

### 20.5. Kiểm soát môi trường đo

- Warm-up JIT khi dùng TypeScript/JavaScript runtime.
- Lặp nhiều lần và xem trung vị/phân bố.
- Tránh thay đổi input rồi vô tình benchmark một mảng đã được dọn từ lượt trước.
- Dùng cùng N, cùng tập cần xóa, cùng điều kiện đúng.
- Đảo thứ tự chạy các biến thể để giảm thiên lệch cache/GC.
- Bỏ qua những con số dưới độ phân giải timer một cách không phê phán.
- Không giả định `Array` trong JS có cùng layout/chi phí `vector` C++.
- Tính cả **thời gian đọc từ DB/network** nếu đây là luồng ứng dụng thật.

## 21. Lỗi thiết kế thường gặp

| Sai lầm | Hậu quả | Cách cải thiện |
|---|---|---|
| Duyệt tiến, `splice` rồi luôn `i++` | Bỏ sót phần tử bị dồn tới index cũ | Duyệt ngược, giữ index hoặc mark–sweep |
| Duyệt ngược và gọi side effect có thứ tự | Thứ tự quan sát thay đổi | Tách predicate và commit theo thứ tự nghiệp vụ |
| Dùng swap-remove trong danh sách có thứ tự | Lẫn thứ tự event/đơn hàng | Stable compact hoặc tạo snapshot mới |
| Xóa khỏi mảng mà giữ `Map<ID,index>` cũ | Đọc sai item hoặc out-of-bounds | Rebuild hoặc cập nhật mapping |
| Đánh dấu theo index nhưng giữa chừng reorder | Xóa nhầm phần tử | Structural version hoặc ID/generation |
| Dùng `Set<object>` để dedupe theo ID | Object khác tham chiếu không tự bằng nhau | Lưu ID canonical trong Set |
| Mark rồi quên sweep | Tombstone/backlog/retained memory tăng | Cleanup cadence, ngưỡng và metric |
| Sweep trực tiếp dữ liệu có nhiều reader | Snapshot cũ thay đổi ngầm | New snapshot hoặc ownership nghiêm |
| Dùng `ReadonlyArray` như bất biến runtime | Alias mutable vẫn sửa được | Đóng gói, freeze/copy khi phù hợp |
| Coi mark–sweep RAM là transaction DB | Lost update hoặc dữ liệu lệch sau restart | Transaction, version/CAS, recovery |
| Nghĩ xóa khỏi array là đã giải phóng object | Map/closure/snapshot vẫn giữ tham chiếu | Dọn mọi strong reference và đo retained heap |
| Đánh dấu bằng cờ có ý nghĩa không rõ | Nhầm “giữ” với “xóa” | Tên `markedForRemoval` và test |
| Dọn tất cả trong một request tương tác | P99 tăng do spike CPU/GC | Batch size/deadline, cleanup nền có kiểm soát |
| Dedupe event sau khi đã phát side effect | Tác động trùng không đảo ngược được | Idempotency trước I/O hoặc commit |
| Quét toàn bộ khi chỉ xóa vài ID đã biết | Công việc \(O(N)\) không cần thiết | Index + delete nếu cấu trúc/thứ tự cho phép |
| Benchmark bỏ chi phí mark/index | So sánh không công bằng | Đo toàn bộ pipeline |
| Xóa ngay chỉ vì nhìn code ngắn hơn | Khó kiểm tra lỗi cuối batch | Quy định failure semantics trước |
| Dùng soft delete nhưng reader quên filter | Bản ghi đã xóa vẫn hiển thị | Query/view/permission chuẩn hóa |
| Dùng cùng rule xóa cho nhiều tenant | Nguy cơ xóa nhầm hoặc lộ dữ liệu | Khóa dữ liệu theo tenant/scope |

## 22. Bài tập thực hành

### Bài 1 — tìm lỗi bỏ sót

Cho:

```typescript
const values = [1, 2, 4, 6, 7];

for (let i = 0; i < values.length; i++) {
  if (values[i] % 2 === 0) values.splice(i, 1);
}
```

**Yêu cầu:** mô phỏng từng lần xóa và cho biết output sai. Viết hai cách sửa: duyệt ngược và một vòng lặp `while` không tăng `i` khi xóa.

**Gợi ý:** những số chẵn kề nhau có thể bị bỏ sót do dịch vị trí. Kiểm tra lại toàn bộ đầu ra là `[1,7]`.

### Bài 2 — chọn cách giữ thứ tự

Có một triệu event theo thời gian. 300.000 event bị đánh dấu trùng nhưng hệ thống phải giữ thứ tự tương đối của event còn lại.

**Yêu cầu:** chọn stable compact, swap-remove hay xóa liên tiếp; giải thích Big-O, bộ nhớ và lý do nghiệp vụ.

**Gợi ý:** stable compaction hoặc filter snapshot; swap-remove không bảo toàn thứ tự.

### Bài 3 — tại sao swap-remove cần cập nhật index?

```text
rows: [A, B, C, D]
byId: A→0, B→1, C→2, D→3
```

Xóa B bằng cách đưa D vào slot 1.

**Yêu cầu:** viết `rows` và `byId` sau thao tác. Chỉ ra lỗi nếu vẫn để `D→3`.

**Gợi ý:** `rows=[A,D,C]`, `D→1` và xóa `B` khỏi Map.

### Bài 4 — mark theo ID hay vị trí?

Một entity mang handle `(slot=8,generation=2)` bị mark để hủy. Trước cleanup, entity bị hủy và slot 8 tái sử dụng cho entity generation 3.

**Yêu cầu:** nếu marker chỉ lưu slot 8, điều gì có thể xảy ra? Đề xuất phép kiểm tra trước khi despawn.

**Gợi ý:** phải kiểm tra generation khớp, structural version hoặc owner policy.

### Bài 5 — tính chi phí ước lượng

Một mảng có \(N=100.000\) phần tử và \(K=40.000\) lần xóa ở vị trí phân bố bất lợi.

**Yêu cầu:** so mô hình \(O(KN)\) cho nhiều `splice` với \(O(N+K)\) cho mark + compact. Vì sao không thể tuyên bố số lần nhanh hơn chỉ từ Big-O?

**Gợi ý:** hằng số, cache, allocation, vị trí xóa và cấu trúc index ảnh hưởng đáng kể.

### Bài 6 — kiểm tra cutoff và trạng thái

Bốn job:

```text
A: done,   expiresAt=500
B: queued, expiresAt=200
C: done,   expiresAt=2000
D: done,   expiresAt=1000
```

**Yêu cầu:** với cutoff 1000 và quy tắc “done và đã hết hạn”, job nào bị xóa? Tại sao B không bị xóa?

**Gợi ý:** A và D; B còn queued, C chưa đến hạn.

### Bài 7 — kiểm thử atomicity của batch

Một batch mark 99 job hợp lệ, phần tử thứ 100 có ID không tồn tại. Hệ thống yêu cầu all-or-nothing.

**Yêu cầu:** mô tả quy trình validate/plan/commit để không xóa một phần. Phân biệt với yêu cầu atomicity khi job nằm trong database.

**Gợi ý:** validate tất cả trước; chỉ commit một owner. DB cần transaction/version riêng.

### Bài 8 — phân biệt marker của GC

Một tài liệu nói “mark những object cần giữ”, tài liệu khác nói “mark những job cần xóa”.

**Yêu cầu:** giải thích vì sao hai câu không mâu thuẫn và đề xuất tên biến giúp tránh nhầm.

**Gợi ý:** quy ước của GC mark reachable khác quy ước tombstone cần removal của ứng dụng.

### Bài 9 — tombstone và memory retention

Một service đánh dấu 10.000 session đã đóng mỗi giây nhưng chỉ dọn 8.000 session/s.

**Yêu cầu:** ước lượng backlog sau 60 giây nếu tốc độ không đổi và chưa có biện pháp giảm tải. Nêu vì sao GC không thể tự thu hồi các session vẫn được `Map` tham chiếu.

**Gợi ý:** backlog tăng khoảng 120.000 session; còn strong references thì object vẫn reachable.

### Bài 10 — ECS deferred command

Một Damage System và Lifetime System đều lên kế hoạch hủy cùng entity trong frame.

**Yêu cầu:** đề xuất command buffer, chính sách dedupe và thứ tự apply. Tại sao cần generation nếu slot được tái sử dụng?

**Gợi ý:** dedupe theo handle đầy đủ, validate alive, định nghĩa conflict và event emission.

### Bài 11 — keep-last theo ID

Dữ liệu:

```text
A@1, B@2, A@3, C@4, B@5
```

**Yêu cầu:** dùng `Set<ID>` và một mảng cờ để mark từ cuối, sau đó lọc từ đầu. Cho kết quả và phân tích độ phức tạp.

**Gợi ý:** `A@3,C@4,B@5`; kỳ vọng \(O(N)\) thời gian, \(O(N)\) byte marker cộng bộ nhớ Set.

### Bài 12 — khi nào nên dọn cuối frame?

Một game có 50.000 entity, một system đọc Position và Health, system khác gắn tag Dead rồi hủy entity.

**Yêu cầu:** so xóa ngay trong iterator và deferred despawn cuối frame. Phải kiểm tra những rủi ro nào?

**Gợi ý:** swap-remove, stale query handle, conflict giữa systems và thứ tự event.

### Bài 13 — stream có ranh giới tài nguyên

Một file log có 200 GB, quá lớn để nạp hết RAM. Điều kiện xóa chỉ phụ thuộc riêng từng record.

**Yêu cầu:** đề xuất pipeline streaming loại record, dùng output tạm và publish an toàn. Nếu cần giữ event **cuối cùng của mỗi ID** nhưng chúng xuất hiện rải rác, cần thay đổi thuật toán gì?

**Gợi ý:** filter theo chunk cho điều kiện độc lập; có thể cần hai lượt, external sort hoặc index bền vững cho keep-last.

### Bài 14 — benchmark công bằng

Một nhóm đo `stableCompact` nhưng không tính việc tạo `Set` mark, còn nhóm khác đo `reverseSplice` gồm kiểm tra predicate.

**Yêu cầu:** thiết kế phép thử công bằng, nêu các biến cần giữ giống nhau và những chi phí cần cộng.

**Gợi ý:** cùng tập dữ liệu, cùng predicate, cùng output, cộng mark/compact/index rebuild, đo GC/peak memory.

### Bài 15 — stale plan và optimistic version

Reader lập danh sách ID cần xóa tại version 12. Trước khi cleanup, writer khác cập nhật job và tăng version lên 13.

**Yêu cầu:** có nên áp dụng kế hoạch version 12 một cách mù quáng? Nêu ít nhất hai chiến lược hợp lệ.

**Gợi ý:** kiểm tra expected version rồi retry/replan; hoặc revalidate từng ID và điều kiện xóa trong transaction.

## 23. Checklist lựa chọn chiến lược dọn dẹp

1. **Điều kiện xóa đã rõ chưa?** Predicate thuần, cutoff, trạng thái, lý do, quyền và thời điểm?
2. **Có giữ thứ tự không?** Nếu có, tránh swap-remove không có cơ chế khôi phục thứ tự.
3. **Tỷ lệ xóa \(K/N\) là bao nhiêu?** Xóa vài ID qua index hay cần sweep toàn mảng?
4. **Reader có giữ snapshot cũ không?** Nếu có, dùng copy/snapshot hoặc ownership protocol.
5. **Marker gắn với ID hay index?** Index có thể dịch/slot có thể tái sử dụng không?
6. **Có nhiều system cùng mark không?** Dedupe và giải quyết conflict trước commit.
7. **Có thay đổi cấu trúc trong lúc query đang chạy không?** Dùng deferred commands hoặc iterator có hợp đồng rõ.
8. **Có chỉ mục phụ không?** Rebuild hoặc update theo mapping sau compaction.
9. **Nếu batch lỗi giữa chừng thì sao?** Fail-fast, all-or-nothing hay partial success có báo cáo?
10. **Có I/O/transaction không?** RAM mutation không thay thế durability/DB atomicity.
11. **Tombstone giữ lại bao lâu?** Có ngân sách backlog và deadline dọn không?
12. **Có cần giải phóng tài nguyên đặc biệt không?** Close/release ngoài heap, idempotent retry?
13. **Có dữ liệu quá lớn so với RAM không?** Streaming, chunked sweep hoặc external processing?
14. **Có cần version/generation không?** Stale plan, stale handle, multi-writer và retry?
15. **Đã đo cả mark, sweep và index chưa?** Không chỉ một hàm nhanh mà bỏ chi phí khác.
16. **Có test đủ các vị trí xóa không?** Đầu, giữa, cuối, liền kề, tất cả, không có gì, trùng ID?
17. **Ngữ nghĩa marker có được đặt tên rõ không?** Phân biệt marked-for-removal với marked-live.
18. **Độ phức tạp mới có đáng bảo trì không?** Giữ cách đơn giản nếu số đo không chứng minh lợi ích.

## 24. Ghi nhớ

- **Xóa ngay trong vòng duyệt tiến** có thể bỏ sót phần tử khi `splice` làm dịch chỉ số; duyệt ngược hoặc giữ nguyên index khi xóa giúp sửa lỗi logic, nhưng không xóa chi phí dịch chuyển.
- **Swap-remove** có thể xóa \(O(1)\) khi đã có index và **không cần giữ thứ tự**; phải cập nhật mapping và vòng đời handle.
- **Mark–then–sweep** tách quyết định khỏi thay đổi cấu trúc, thuận tiện cho kiểm tra toàn batch, deferred ECS commands và cập nhật nhiều index nhất quán.
- **Stable compaction** giữ thứ tự còn lại trong một lượt quét \(O(N)\); có thể làm tại chỗ khi có owner độc quyền hoặc dựng snapshot mới cho nhiều reader.
- **Marker phải gắn đúng danh tính và phiên bản**; index đã reorder hoặc slot được tái sử dụng có thể khiến sweep xóa nhầm entity.
- **Tombstone và cleanup trễ** giảm số lần thay đổi cấu trúc nhưng tăng retained memory, backlog và chi phí filter; phải có ngưỡng và chính sách dọn.
- **GC mark-and-sweep và application mark-for-removal có thể dùng dấu ngược nghĩa**; tránh nhầm “đánh dấu sống” với “đánh dấu cần xóa”.
- **Bộ nhớ và database có ranh giới khác nhau:** một lần công bố snapshot cục bộ không phải transaction SQL hay bảo đảm exactly-once ở hệ thống phân tán.
- **Hiệu năng phải đo theo workload**: số phần tử bị xóa, vị trí, tỷ lệ read/write, allocation, GC, peak memory, build/index và latency toàn hệ thống.
- **Tính đúng là ràng buộc đầu tiên**: thứ tự, idempotency, quyền xóa, snapshot, error semantics và cleanup tài nguyên phải rõ trước khi tối ưu.

Khi cần loại phần tử trong một batch, hãy hỏi **“được phép thay đổi cấu trúc ngay khi đang duyệt không?”** trước khi chọn cách viết ngắn nhất. Nếu cấu trúc đang được nhiều system đọc, nếu phải giữ thứ tự, hoặc nếu cần kiểm tra toàn bộ rồi mới được commit, **đánh dấu rồi dọn dẹp** thường giúp ranh giới trạng thái rõ và dễ chứng minh đúng hơn. Nếu chỉ xóa vài phần tử ở vị trí đã biết và cấu trúc cho phép, **xóa ngay** vẫn có thể là lựa chọn đơn giản và hiệu quả. Sự lựa chọn đúng nằm ở **mẫu truy cập, hợp đồng dữ liệu, quyền sở hữu và phép đo**, không nằm ở tên thuật toán.
