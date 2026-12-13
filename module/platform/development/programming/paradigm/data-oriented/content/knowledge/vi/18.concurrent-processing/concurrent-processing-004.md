# Kết hợp kết quả cục bộ bằng phép tổng hợp phù hợp

## Mục tiêu và bối cảnh

Trong chương **Xử lý đồng thời** của **Data Oriented Programming**, việc chia dữ liệu thành nhiều lô để các worker xử lý độc lập mới chỉ giải quyết **một nửa bài toán**. Nửa còn lại là **kết hợp các kết quả cục bộ** thành một kết quả cuối đúng, ổn định và có thể kiểm chứng.

Giả sử có tám worker, mỗi worker tính số bản ghi, tổng, trung bình, giá trị lớn nhất hoặc thống kê theo khách hàng từ một phần dữ liệu. Ta có thể cộng các tổng cục bộ; nhưng **không thể mặc nhiên lấy trung bình của các trung bình**, cộng các số lượng phần tử phân biệt hoặc chọn trung vị của các trung vị. Một phép gộp sai có thể trả kết quả trông hợp lý, thậm chí chạy rất nhanh, nhưng sai về mặt dữ liệu.

Một thiết kế lấy dữ liệu làm trung tâm cần mô tả rõ **kiểu kết quả cục bộ**, **phép gộp**, **phần tử rỗng**, **tính chất đại số**, **phiên bản nguồn**, và **quy tắc xử lý lại** khi một worker thất bại.

Sau bài học, bạn có thể:

1. Phân biệt **partition/map**, **partial aggregation**, **merge/reduce** và **finalization** trong pipeline đồng thời.
2. Chọn phép gộp dựa trên **tính kết hợp**, **tính giao hoán khi cần**, **phần tử đơn vị** và những bất biến nghiệp vụ.
3. Xây kết quả cục bộ đủ thông tin cho **sum, count, min/max, average, group-by** và thống kê phương sai.
4. Giải thích vì sao **median, distinct count, top-k, phép nối chuỗi, số thực** đòi hỏi quy tắc bổ sung.
5. Tổ chức worker theo quyền sở hữu vùng nhớ, lô không chồng lấn và kết quả có metadata phiên bản.
6. Chống **gộp trùng sau retry**, thiếu lô, sai thứ tự, lỗi một phần và tính không xác định.
7. Đo chi phí **chia lô + xử lý song song + truyền kết quả + merge**, thay vì chỉ đo vòng lặp của worker.

> **Ngữ cảnh:** ví dụ dùng TypeScript và số đo từ cảm biến để tập trung vào phép tổng hợp. `value` là một số đo hữu hạn, **không phải tiền hay chỉ số tài chính**. Các phép cộng số thực trong JavaScript chịu quy tắc làm tròn IEEE 754; “kết hợp được” trong mô hình toán học không tự bảo đảm **cùng bit kết quả** khi đổi thứ tự cộng.

## 1. Pipeline: một dữ liệu nguồn, nhiều phần, một kết quả

Một pipeline điển hình:

~~~mermaid
flowchart TD
    S["Snapshot dữ liệu nguồn có phiên bản"] --> P["Chia thành partition/chunk"]
    P --> A["Worker A: tổng hợp cục bộ"]
    P --> B["Worker B: tổng hợp cục bộ"]
    P --> C["Worker C: tổng hợp cục bộ"]
    A --> M["Reducer: kiểm tra và gộp partial"]
    B --> M
    C --> M
    M --> F["Finalize: DTO / báo cáo"]
~~~

Mỗi bước có một trách nhiệm:

| Bước | Đầu vào | Đầu ra | Điều cần bảo đảm |
| --- | --- | --- | --- |
| **Partition** | Snapshot nguồn | Các chunk với ID và phạm vi rõ ràng | Không bỏ sót, không đếm trùng ngoài chủ đích |
| **Map / local fold** | Một chunk | Partial summary | Không sửa dữ liệu của worker khác; tuân thủ cùng schema |
| **Transfer** | Partial summary + metadata | Kết quả đến reducer | Nhận biết ID chunk, phiên bản, retry |
| **Merge / reduce** | Nhiều partial | Summary gộp | Phép gộp hợp lệ, không áp dụng cùng chunk hai lần |
| **Finalize** | Summary nội bộ | Giá trị cho người dùng | Xử lý tập rỗng, đơn vị đo, phép chia và định dạng |

Ở đây, **partial summary** có thể rất nhỏ so với chunk đầu vào: một lô hàng triệu số có thể chỉ trả `count`, `sum`, `min` và `max`. Điều này giảm dữ liệu phải chuyển về nơi gộp. Nhưng không phải phép toán nào cũng có summary nhỏ mà vẫn giữ **độ chính xác tuyệt đối**.

### Ví dụ dữ liệu xuyên suốt

Ta có sáu bản ghi đã được kiểm tra và gắn ID duy nhất:

| ID | Cảm biến | Giá trị |
| --- | --- | ---: |
| R-01 | A | 10 |
| R-02 | B | 4 |
| R-03 | A | 20 |
| R-04 | A | 30 |
| R-05 | B | 6 |
| R-06 | A | 40 |

Nếu chia thành hai chunk ba bản ghi:

- **Chunk 0:** A có hai giá trị `10, 20`; B có giá trị `4`.
- **Chunk 1:** A có hai giá trị `30, 40`; B có giá trị `6`.

Kết quả đúng cuối cùng:

| Cảm biến | Count | Sum | Min | Max | Mean |
| --- | ---: | ---: | ---: | ---: | ---: |
| A | 4 | 100 | 10 | 40 | 25 |
| B | 2 | 10 | 4 | 6 | 5 |
| **Toàn bộ** | **6** | **110** | **4** | **40** | **110/6 ≈ 18,3333** |

Chỉ cần cộng tổng của các chunk rồi tính trung bình ở cuối; không nên tạo “trung bình chung” từ những trung bình cục bộ mà bỏ qua số phần tử.

## 2. Phép gộp phù hợp là một hợp đồng đại số

Ký hiệu phép kết hợp hai summary là `⊕`. Để kết hợp tự do theo nhiều nhóm mà không thay đổi **ý nghĩa toán học**, ta thường muốn:

**Tính kết hợp (associativity)**

\[
(a \oplus b) \oplus c = a \oplus (b \oplus c).
\]

Nếu phép gộp có tính kết hợp, ta có thể gộp cây hai nhánh, kết hợp dần khi worker hoàn tất hoặc nhóm partial theo từng tầng. Tính chất này rất quan trọng khi số worker và thứ tự hoàn tất thay đổi.

**Phần tử đơn vị (identity)**

\[
a \oplus e = e \oplus a = a.
\]

`e` đại diện cho “chưa có dữ liệu”. Nhờ đó reducer có thể bắt đầu từ kết quả rỗng và xử lý chunk rỗng.

**Tính giao hoán (commutativity) — khi cần gộp không phụ thuộc thứ tự**

\[
a \oplus b = b \oplus a.
\]

Tính giao hoán hữu ích nếu reducer nhận partial theo thứ tự hoàn thành bất kỳ. **Không phải mọi phép gộp hợp lệ đều giao hoán.** Nối chuỗi theo thứ tự là phép kết hợp, nhưng `"AB"` khác `"BA"`; nếu thứ tự mang ý nghĩa, phải lưu index và gộp theo trật tự đã định.

Một phép gộp có tính kết hợp và phần tử đơn vị thường được mô tả bằng khái niệm **monoid**. Không cần dùng thuật ngữ này trong mọi API, nhưng cần hiểu lý do nó giúp thiết kế reduce nhiều nhánh.

| Bài toán | Summary cục bộ | Phép gộp | Ghi chú |
| --- | --- | --- | --- |
| Số phần tử | `count` | Cộng | Phải ngăn đếm trùng; giới hạn số nguyên |
| Tổng số | `sum` | Cộng | Số thực không kết hợp tuyệt đối ở cấp bit |
| Nhỏ nhất/lớn nhất | `min/max` | Lấy min/max | Tập rỗng cần biểu diễn riêng hoặc sentinel nội bộ |
| Trung bình | `count, sum` | Cộng từng trường | Chỉ chia `sum/count` khi finalize |
| Đếm theo nhóm | `Map<key, count>` | Hợp các khóa, cộng count | Phải chuẩn hóa khóa và xử lý trùng |
| Histogram | Mảng số đếm theo bin | Cộng từng bin | Mọi worker phải dùng cùng ranh giới bin |
| Tập phần tử phân biệt | `Set<id>` | Hợp tập hợp | Chính xác nhưng bộ nhớ có thể lớn |
| Ghép danh sách theo thứ tự | Chunk + chỉ số thứ tự | Nối theo chỉ số | Không tự giao hoán |
| Mô-men phương sai | `count, mean, M2` | Công thức merge thống kê | Không được lấy trung bình phương sai trực tiếp |

**Cẩn thận với “phép cộng là kết hợp”:** điều đó đúng với số thực trong toán học lý tưởng và số nguyên không tràn. Khi dùng `number` trong JavaScript, phép cộng số thực có làm tròn; một thay đổi thứ tự gộp có thể đổi vài bit kết quả. Với tiền hoặc số đếm lớn, cần hợp đồng kiểu số riêng.

## 3. Các phép gộp dễ sai nhất

### 3.1. Trung bình của các trung bình không luôn đúng

Chunk A chứa `[10, 20, 30]` nên trung bình là `20`. Chunk B chứa `[100]` nên trung bình là `100`.

Nếu tính:

\[
\frac{20+100}{2}=60
\]

thì sai. Trung bình toàn bộ bốn số là:

\[
\frac{10+20+30+100}{4}=40.
\]

Cách đúng là lưu `(count, sum)`:

~~~text
A: count = 3, sum = 60
B: count = 1, sum = 100

Merge: count = 4, sum = 160
Finalize: mean = 160 / 4 = 40
~~~

Nếu đã tính mean từng chunk, có thể dùng **trung bình có trọng số theo count**; nhưng giữ `sum/count` thường dễ kiểm chứng và linh hoạt hơn khi còn cần tổng.

### 3.2. Không cộng các số lượng phần tử phân biệt khi có chồng lấn

Chunk A có ID `{X, Y}`; chunk B có `{Y, Z}`. Cộng `2 + 2 = 4` là sai vì tập hợp hợp nhất chỉ có **3** phần tử.

Để đếm chính xác trên các chunk có thể chồng lấn, có thể gộp `Set` bằng phép hợp rồi lấy kích thước, nhưng chi phí bộ nhớ có thể tăng theo số ID khác nhau. Nếu dùng cấu trúc xấp xỉ như một loại *cardinality sketch*, phải chọn thuật toán có **phép merge hợp lệ và sai số được công bố**; không thể tùy tiện cộng hai ước lượng.

Nếu các partition đã được bảo đảm **không trùng khóa quan sát cần đếm** thì mới có thể cộng count theo hợp đồng đó.

### 3.3. Trung vị của các trung vị không phải trung vị toàn tập

Chunk A là `[1, 2, 3, 4, 5]`, median là `3`; chunk B là `[100]`, median là `100`. Trung vị của hai median theo quy tắc số chẵn là `(3+100)/2 = 51,5`. Trung vị đúng của sáu giá trị đã sắp xếp là `(3+4)/2 = 3,5`.

Median và percentile thường cần **phân bố dữ liệu**, dữ liệu đã sắp xếp đủ chi tiết, hoặc cấu trúc xấp xỉ có phép gộp rõ. Một summary chỉ gồm một median không đủ thông tin để khôi phục median của hợp tập.

### 3.4. Ghép kết quả theo thời gian hoàn tất có thể làm đổi nghĩa

Nếu chunk 0 chứa các dòng `[A, B]` và chunk 1 chứa `[C, D]`, việc nối theo thứ tự worker trả kết quả có thể thành `[C, D, A, B]`. Phép nối danh sách vẫn hợp lệ nếu yêu cầu chỉ là tập, nhưng sai nếu API hứa giữ thứ tự nguồn.

**Giải pháp:** gắn `chunkIndex` hoặc `offset`, xác minh không thiếu/trùng rồi nối theo thứ tự nguồn. Không nhầm “gộp có tính kết hợp” với “gộp không quan tâm thứ tự”.

## 4. Chia dữ liệu đúng trước khi tính song song

Một phép reduce tốt không cứu được một phép partition sai.

**Bất biến chia lô** của ví dụ:

- Mỗi bản ghi đã được chấp nhận xuất hiện **đúng một lần** trong các chunk (nếu nghiệp vụ yêu cầu không đếm trùng).
- Chunk có `index` rõ ràng, không có hai chunk được coi là cùng công việc khác nhau.
- Mọi chunk thuộc **cùng snapshot và phiên bản** của nguồn.
- Worker không tự sửa nội dung chunk của worker khác.
- Không gộp summary của tập dữ liệu đã đổi ngữ nghĩa mà không có quy tắc phiên bản.
- Nếu phép toán cần thứ tự, phải giữ phạm vi chỉ số hoặc khóa thứ tự.

### Dữ liệu và bước kiểm tra trước partition

~~~ts
type Reading = Readonly<{
  readingId: string;
  sensorId: string;
  value: number;
}>;

type ReadingSnapshot = Readonly<{
  revision: number;
  readings: readonly Reading[];
}>;

const source: ReadingSnapshot = {
  revision: 7,
  readings: [
    { readingId: "R-01", sensorId: "A", value: 10 },
    { readingId: "R-02", sensorId: "B", value: 4 },
    { readingId: "R-03", sensorId: "A", value: 20 },
    { readingId: "R-04", sensorId: "A", value: 30 },
    { readingId: "R-05", sensorId: "B", value: 6 },
    { readingId: "R-06", sensorId: "A", value: 40 },
  ],
};

function validateSnapshot(data: ReadingSnapshot): void {
  if (!Number.isSafeInteger(data.revision) || data.revision <= 0) {
    throw new Error("revision phải là số nguyên dương an toàn");
  }

  const seen = new Set<string>();
  for (const reading of data.readings) {
    if (!reading.readingId || !reading.sensorId ||
        typeof reading.readingId !== "string" ||
        typeof reading.sensorId !== "string") {
      throw new Error("ID dữ liệu không hợp lệ");
    }
    if (!Number.isFinite(reading.value)) {
      throw new Error("Giá trị đo phải hữu hạn");
    }
    if (seen.has(reading.readingId)) {
      throw new Error("readingId bị trùng: " + reading.readingId);
    }
    seen.add(reading.readingId);
  }
}

function partition<T>(
  values: readonly T[],
  chunkSize: number
): readonly (readonly T[])[] {
  if (!Number.isSafeInteger(chunkSize) || chunkSize <= 0) {
    throw new Error("chunkSize phải là số nguyên dương");
  }
  const result: T[][] = [];
  for (let start = 0; start < values.length; start += chunkSize) {
    result.push(values.slice(start, start + chunkSize));
  }
  return result;
}

validateSnapshot(source);
const chunks = partition(source.readings, 3);
console.log(chunks.map((chunk) => chunk.length)); // [3, 3]
~~~

`slice` tạo mảng chunk mới nhưng vẫn dùng chung tham chiếu đến object `Reading` bên trong. Các object đó phải thực sự được đối xử là **bất biến** trong vòng đời phép tính; `Readonly` chỉ kiểm tra ở cấp TypeScript. Trong hệ thống nhiều tiến trình, dữ liệu có thể được tuần tự hóa hoặc sao chép qua biên Worker. Trong `SharedArrayBuffer`, một view chung cần chính sách quyền ghi và đồng bộ thật sự.

Bước `validateSnapshot` ở đây kiểm tra ID không trùng **trên toàn tập trước khi chia**. Trong dữ liệu streaming hoặc phân tán lớn, bước toàn cục có thể tốn bộ nhớ; khi đó phải dùng **khóa idempotency/unique constraint, partition theo khóa hoặc dedupe có trạng thái** tại ranh giới thích hợp. Một reducer chỉ nhận `count/sum` **không thể tự phát hiện** hai chunk đếm cùng bản ghi.

## 5. Tạo một kiểu partial đủ để gộp nhiều cấp

Ta muốn trả thống kê theo `sensorId` gồm `count`, `sum`, `min` và `max`. Không đưa `mean` vào partial làm giá trị cần cộng trực tiếp.

~~~ts
type Stats = Readonly<{
  count: number;
  sum: number;
  min: number;
  max: number;
}>;

type GroupStats = ReadonlyMap<string, Stats>;

function emptyStats(): Stats {
  return {
    count: 0,
    sum: 0,
    min: Infinity,
    max: -Infinity,
  };
}

function addValue(previous: Stats, value: number): Stats {
  if (!Number.isFinite(value)) {
    throw new Error("Giá trị không hữu hạn");
  }
  const count = previous.count + 1;
  const sum = previous.sum + value;

  if (!Number.isSafeInteger(count) || !Number.isFinite(sum)) {
    throw new Error("Tràn phạm vi số học");
  }

  return {
    count,
    sum,
    min: Math.min(previous.min, value),
    max: Math.max(previous.max, value),
  };
}

function mergeStats(a: Stats, b: Stats): Stats {
  const count = a.count + b.count;
  const sum = a.sum + b.sum;

  if (!Number.isSafeInteger(count) || !Number.isFinite(sum)) {
    throw new Error("Tràn phạm vi số học khi merge");
  }

  return {
    count,
    sum,
    min: Math.min(a.min, b.min),
    max: Math.max(a.max, b.max),
  };
}
~~~

`emptyStats()` là **phần tử đơn vị nội bộ**: `count = 0` và `sum = 0`, trong khi `min = +Infinity` và `max = -Infinity` giúp min/max bỏ qua summary rỗng khi gộp.

**Không xuất trực tiếp trạng thái này ra JSON.** Trong JavaScript, `JSON.stringify` biến các giá trị `Infinity` thành `null`, làm mất ngữ nghĩa. Trước khi trả DTO phải chuyển trường hợp `count = 0` thành một kết quả rỗng có kiểu rõ ràng.

Các phép cộng trong ví dụ dùng `number` để hỗ trợ dữ liệu số thực. `Number.isFinite` giúp phát hiện vượt phạm vi hữu hạn nhưng **không bảo đảm không mất độ chính xác do làm tròn**. Với số đếm cực lớn, phép cộng count cần `BigInt` hoặc giới hạn hợp đồng phù hợp.

### Fold một chunk

~~~ts
function aggregateChunk(chunk: readonly Reading[]): GroupStats {
  const bySensor = new Map<string, Stats>();

  for (const reading of chunk) {
    if (!Number.isFinite(reading.value)) {
      throw new Error("Giá trị đo không hợp lệ");
    }
    const previous = bySensor.get(reading.sensorId) ?? emptyStats();
    bySensor.set(
      reading.sensorId,
      addValue(previous, reading.value)
    );
  }

  return bySensor;
}
~~~

`aggregateChunk` dùng `Map` mutable **cục bộ trong worker** để tránh chia sẻ trạng thái ghi. Mỗi bản ghi chỉ được fold một lần; kết quả trả ra dưới giao diện `ReadonlyMap`. Để bảo vệ dữ liệu qua ranh giới không tin cậy, có thể sao chép/serialize khi chuyển kết quả.

### Merge hai group summary mà không sửa đầu vào

~~~ts
function mergeGroups(left: GroupStats, right: GroupStats): GroupStats {
  const result = new Map<string, Stats>(left);

  for (const [sensorId, next] of right) {
    const previous = result.get(sensorId) ?? emptyStats();
    result.set(sensorId, mergeStats(previous, next));
  }

  return result;
}

type SensorSummary = Readonly<{
  sensorId: string;
  count: number;
  sum: number;
  min: number;
  max: number;
  mean: number;
}>;

function finalizeGroups(groups: GroupStats): readonly SensorSummary[] {
  return [...groups.entries()]
    .sort(([a], [b]) => a < b ? -1 : a > b ? 1 : 0)
    .map(([sensorId, stats]) => {
      if (stats.count <= 0) {
        throw new Error("Không xuất một nhóm rỗng thành số đo");
      }

      return {
        sensorId,
        count: stats.count,
        sum: stats.sum,
        min: stats.min,
        max: stats.max,
        mean: stats.sum / stats.count,
      };
    });
}

const partial0 = aggregateChunk(chunks[0]!);
const partial1 = aggregateChunk(chunks[1]!);
const combined = mergeGroups(partial0, partial1);

console.log(finalizeGroups(combined));
/*
[
  { sensorId: "A", count: 4, sum: 100, min: 10, max: 40, mean: 25 },
  { sensorId: "B", count: 2, sum: 10, min: 4, max: 6, mean: 5 }
]
*/
~~~

`mergeGroups` tạo một `Map` mới và gán những `Stats` mới ở khóa được gộp; nó không sửa dữ liệu của hai worker. Việc gộp bằng cách sao chép map thuận tiện cho minh họa; với số lượng nhóm rất lớn, có thể dùng **một reducer sở hữu độc quyền một map mutable** để tránh tạo lại map mỗi lần, miễn là reader không được quan sát trạng thái trung gian.

**Phân biệt hai trường hợp rỗng:** một chunk rỗng trả `Map` rỗng và không đổi kết quả khi gộp; một nhóm được tạo nhưng có `count = 0` không phải nhóm đầu ra hợp lệ của ví dụ. Tập nguồn rỗng trả danh sách summary rỗng, không trả `NaN` hoặc `Infinity`.

## 6. Kết quả cục bộ cần metadata để gộp an toàn

Trong một hệ thống đồng thời, partial của worker có thể đến **không theo thứ tự**, được gửi lại sau timeout hoặc thuộc snapshot cũ. Vì vậy, nên gói thêm định danh công việc.

~~~ts
type PartialResult = Readonly<{
  sourceRevision: number;
  chunkIndex: number;
  groups: GroupStats;
}>;

function createPartial(
  snapshotRevision: number,
  chunkIndex: number,
  chunk: readonly Reading[]
): PartialResult {
  return {
    sourceRevision: snapshotRevision,
    chunkIndex,
    groups: aggregateChunk(chunk),
  };
}

function combinePartials(
  partials: readonly PartialResult[],
  expectedChunkCount: number,
  expectedRevision: number
): GroupStats {
  if (!Number.isSafeInteger(expectedChunkCount) ||
      expectedChunkCount < 0) {
    throw new Error("Số chunk dự kiến không hợp lệ");
  }
  if (partials.length !== expectedChunkCount) {
    throw new Error("Thiếu hoặc thừa kết quả chunk");
  }

  const ordered = [...partials]
    .sort((a, b) => a.chunkIndex - b.chunkIndex);

  for (let i = 0; i < ordered.length; i++) {
    const result = ordered[i]!;
    if (result.sourceRevision !== expectedRevision ||
        result.chunkIndex !== i) {
      throw new Error("Trùng, thiếu hoặc sai phiên bản chunk");
    }
  }

  let merged: GroupStats = new Map<string, Stats>();
  for (const partial of ordered) {
    merged = mergeGroups(merged, partial.groups);
  }
  return merged;
}

const parts = chunks.map((chunk, index) =>
  createPartial(source.revision, index, chunk)
);

// Giả lập worker 1 trả kết quả trước worker 0.
const reverseArrival = [...parts].reverse();
const safeResult = combinePartials(
  reverseArrival,
  chunks.length,
  source.revision
);

console.log(finalizeGroups(safeResult).map((x) => [x.sensorId, x.sum]));
// [["A", 100], ["B", 10]]
~~~

`combinePartials` kiểm tra đúng một kết quả ứng với mỗi `chunkIndex` từ `0` tới `expectedChunkCount - 1`, cùng `sourceRevision`. Nó còn **sắp xếp cố định** trước khi gộp, giúp diễn đạt rõ thứ tự giảm tổng, dù điều đó không bảo đảm số thực có kết quả bitwise giống mọi nền tảng.

**Giới hạn của kiểm tra này:** metadata không chứng minh worker thực sự đã xử lý đúng nội dung chunk. Trong production, cần ánh xạ cố định `(jobId, sourceRevision, chunkIndex) → phạm vi/chữ ký dữ liệu`, kiểm soát integrity và không chấp nhận kết quả từ job khác. Việc kiểm tra count cuối cùng cũng không đủ để phát hiện một ID bị đếm hai lần trong khi ID khác bị thiếu.

### Đừng gộp một partial hai lần

Phép cộng không có tính **idempotent**:

\[
a \oplus a \ne a
\]

khi `a` chứa count/sum khác 0. Vì vậy, worker bị timeout rồi trả lại cùng partial sau khi đã retry là trường hợp nguy hiểm. Reducer phải **chỉ commit một kết quả đã chấp nhận cho mỗi khóa chunk**; nếu nhận hai kết quả khác nhau cùng khóa, phải đối chiếu và xử lý xung đột, không chọn ngẫu nhiên.

Một map `chunkKey → partial` trong reducer có thể giúp loại bỏ retry lặp trong bộ nhớ. Với pipeline bền vững qua restart, trạng thái đã gộp và dấu mốc chunk hoàn tất còn phải được ghi/khôi phục nhất quán để tránh đếm lại sau crash.

## 7. Chạy nhiều worker: đồng thời I/O khác với song song CPU

Một cách phân chia trách nhiệm ở mức kiến trúc:

~~~text
Main/coordinator:
  - Ghim snapshot và phân chia chunk
  - Cấp công việc với jobId, revision, chunkIndex
  - Giới hạn số chunk đang chạy (in-flight)
  - Thu partial và kiểm tra định danh
  - Merge rồi finalize sau khi đủ chunk

Worker:
  - Chỉ đọc dữ liệu chunk được giao
  - Tính partial bằng state cục bộ
  - Trả partial + metadata
  - Không tự ghi lên accumulator dùng chung
~~~

TypeScript có thể dùng một interface cho worker pool:

~~~ts
interface ChunkWorkerPool {
  // Cài đặt thật phải có hàng đợi và giới hạn concurrency.
  execute(
    revision: number,
    chunkIndex: number,
    chunk: readonly Reading[]
  ): Promise<PartialResult>;
}

async function aggregateWithPool(
  snapshot: ReadingSnapshot,
  chunkSize: number,
  pool: ChunkWorkerPool
): Promise<readonly SensorSummary[]> {
  validateSnapshot(snapshot);
  const split = partition(snapshot.readings, chunkSize);

  // Chỉ phù hợp khi pool.execute tự giới hạn in-flight.
  const results = await Promise.all(
    split.map((chunk, chunkIndex) =>
      pool.execute(snapshot.revision, chunkIndex, chunk)
    )
  );

  const merged = combinePartials(
    results, split.length, snapshot.revision
  );
  return finalizeGroups(merged);
}
~~~

**`Promise.all` không tạo thêm lõi CPU.** Nếu `pool.execute` chỉ chạy một hàm đồng bộ trong cùng JavaScript event loop, ta không thu được tính toán song song trên nhiều lõi. Để chạy CPU-bound thật sự có thể dùng **Web Workers, Node.js Worker Threads, process hoặc một runtime hỗ trợ**; đi kèm là chi phí truyền dữ liệu, khởi tạo worker, hàng đợi và đồng bộ.

Hàm trên cố tình để việc **giới hạn số công việc in-flight** thuộc pool. Nếu tạo hàng chục nghìn promise và gửi tất cả chunk tới worker cùng lúc mà không có giới hạn, ta có thể tiêu tốn quá nhiều RAM. Một pool nên có hàng đợi hữu hạn, backpressure và timeout/retry; kích thước chunk phải phù hợp với chi phí dispatch.

Ví dụ một adapter **tuần tự để kiểm thử hợp đồng**, không giả vờ song song CPU:

~~~ts
const localPool: ChunkWorkerPool = {
  async execute(revision, chunkIndex, chunk) {
    return createPartial(revision, chunkIndex, chunk);
  },
};

// Trong môi trường hỗ trợ top-level await:
// const summaries = await aggregateWithPool(source, 3, localPool);
// console.log(summaries);
~~~

Tách port `ChunkWorkerPool` khỏi phép gộp giúp thay executor thật bằng test double mà vẫn kiểm thử cùng điều kiện dữ liệu đầu vào và kết quả.

## 8. Tổng hợp phương sai: lưu đủ thống kê trung gian

Phương sai là ví dụ quan trọng vì **trung bình của phương sai cục bộ** cũng thường sai. Một phương án số học tốt hơn việc tính trực tiếp `sum(x²) - sum(x)²/n` trên dữ liệu có giá trị lớn gần nhau là dùng **Welford's algorithm** cho từng chunk và một công thức gộp các thống kê cục bộ.

Biểu diễn một nhóm:

- `count = n`;
- `mean` là trung bình của nhóm;
- `M2 = Σ(x - mean)²` là tổng bình phương độ lệch so với mean của nhóm.

Với hai nhóm A, B có số phần tử `n_A, n_B`, trung bình `μ_A, μ_B` và `M2_A, M2_B`, đặt `δ = μ_B - μ_A`, `n = n_A + n_B`:

\[
\mu = \mu_A + \delta \frac{n_B}{n}
\]

\[
M2 = M2_A + M2_B +
\delta^2 \frac{n_A n_B}{n}.
\]

Nếu `n = 0`, nhóm rỗng là phần tử đơn vị. Phương sai **tổng thể** là `M2/n` nếu `n > 0`; phương sai **mẫu** là `M2/(n-1)` nếu `n > 1`. Hai định nghĩa không được dùng lẫn.

~~~ts
type Moments = Readonly<{
  count: number;
  mean: number;
  m2: number;
}>;

function emptyMoments(): Moments {
  return { count: 0, mean: 0, m2: 0 };
}

function addMoment(current: Moments, value: number): Moments {
  if (!Number.isFinite(value)) {
    throw new Error("Giá trị không hữu hạn");
  }
  const count = current.count + 1;
  if (!Number.isSafeInteger(count)) {
    throw new Error("Số phần tử vượt giới hạn");
  }

  const delta = value - current.mean;
  const mean = current.mean + delta / count;
  const delta2 = value - mean;
  const m2 = current.m2 + delta * delta2;

  if (!Number.isFinite(mean) || !Number.isFinite(m2)) {
    throw new Error("Thống kê vượt phạm vi hữu hạn");
  }
  return { count, mean, m2 };
}

function momentsOf(values: readonly number[]): Moments {
  return values.reduce(addMoment, emptyMoments());
}

function mergeMoments(a: Moments, b: Moments): Moments {
  if (a.count === 0) return b;
  if (b.count === 0) return a;

  const count = a.count + b.count;
  if (!Number.isSafeInteger(count)) {
    throw new Error("Số phần tử vượt giới hạn");
  }

  const delta = b.mean - a.mean;
  const mean = a.mean + delta * (b.count / count);
  const m2 = a.m2 + b.m2 +
    delta * delta * (a.count * (b.count / count));

  if (!Number.isFinite(mean) || !Number.isFinite(m2)) {
    throw new Error("Thống kê vượt phạm vi hữu hạn");
  }
  return { count, mean, m2 };
}

function populationVariance(moments: Moments): number | null {
  if (moments.count === 0) return null;
  // Sai số làm tròn rất nhỏ có thể khiến m2 âm sát 0.
  return Math.max(0, moments.m2) / moments.count;
}

const aMoments = momentsOf([2, 4, 4, 4]);
const bMoments = momentsOf([5, 5, 7, 9]);
const mergedMoments = mergeMoments(aMoments, bMoments);

console.log(mergedMoments.count); // 8
console.log(mergedMoments.mean);  // 5
console.log(mergedMoments.m2);    // 32 (trong ví dụ)
console.log(populationVariance(mergedMoments)); // 4
~~~

Đây là một thuật toán số thực **ổn định hơn trong nhiều trường hợp**, không phải bảo đảm chính xác tuyệt đối với mọi dữ liệu cực đoan. Với yêu cầu thống kê nghiêm ngặt, cần kiểm tra sai số, tràn số, định nghĩa dữ liệu thiếu, phân vùng và thứ tự gộp. Kết quả `M2` âm đáng kể không nên bị che giấu bằng `Math.max(0, ...)`; khi đó phải coi là lỗi hoặc có chính sách số học rõ ràng.

Một summary `(count, mean, M2)` cho phép gộp thống kê mà không cần giữ toàn bộ số đo gốc trong reducer, đồng thời minh họa một nguyên tắc chung: **chọn kiểu partial phù hợp với phép finalization, không chỉ chọn con số dễ tính nhất trong từng worker**.

## 9. Group-by, histogram, max và top-k cần hợp đồng riêng

### Group-by

Ví dụ `Map<sensorId, Stats>` ở mục 5 là một phép **group-by rồi reduce**. Mỗi worker tạo Map theo nhóm, reducer hợp nhất các khóa rồi gộp Stats theo từng khóa.

Chi phí có thể không nhỏ nếu số nhóm rất lớn. Nếu cùng một nhóm cực kỳ phổ biến (**skewed key**), có thể xuất hiện reducer nóng, giữ map quá lớn hoặc tạo nhiều partial cho cùng khóa. Phân vùng theo khóa có thể giúp giảm dữ liệu truyền, nhưng phải tránh mọi bản ghi của một nhóm dồn vào một worker quá tải mà không có phương án chia/gộp phụ.

Khóa nhóm phải có cùng ngữ nghĩa ở mọi worker: `"A"` và `"a"` có được coi là một nhóm không? Có trim khoảng trắng hay không? Không nên chuẩn hóa khóa tùy ý vì có thể làm gộp hai danh tính khác nhau.

### Histogram

Một histogram có thể lưu `counts[i]` cho các khoảng giá trị đã định nghĩa. Hai histogram chỉ gộp bằng cộng từng bin khi:

- Có **cùng số bin và cùng ranh giới**;
- Cùng quy tắc mở/đóng khoảng (ví dụ `[a,b)`);
- Cùng đơn vị đo;
- Cùng cách xử lý giá trị nằm ngoài miền hoặc dữ liệu thiếu.

Nếu một worker dùng bin `[0,10)` và worker khác dùng `[0,5)`, cộng phần tử ở cùng chỉ số sẽ vô nghĩa. Thông tin cấu hình histogram cần nằm trong schema/metadata của partial, không chỉ ẩn trong mã worker.

### Min/max và giá trị có tie

Nếu chỉ cần số nhỏ nhất/lớn nhất, phép `Math.min`/`Math.max` thường đủ trong phạm vi số hợp lệ. Nhưng nếu cần trả **ID của bản ghi đạt max**, phải có chính sách khi nhiều bản ghi bằng nhau.

Ví dụ một phép chọn ổn định: ưu tiên `value` lớn hơn; nếu bằng nhau, chọn `readingId` nhỏ hơn theo thứ tự từ điển. Như vậy gộp ở nhiều nhánh có cùng quy tắc tie-break, không chọn “bản đến trước” một cách không ổn định.

### Top-k

Để lấy **k giá trị lớn nhất**, mỗi worker có thể lưu top-k cục bộ, reducer lấy hợp ứng viên rồi chọn top-k lần nữa theo **cùng thứ tự toàn phần** (giá trị giảm dần, ID tăng dần khi bằng nhau). Với các tập chunk không trùng bản ghi, ứng viên không nằm trong top-k của chính chunk thường không thể nằm trong top-k toàn cục; cách đó cho phép giảm dữ liệu chuyển.

Điều kiện quan trọng là định nghĩa `k`, tie-break, khóa định danh và quy tắc xử lý trùng **nhất quán**. Nếu yêu cầu trả **tất cả bản ghi đồng hạng ở hạng k**, giới hạn top-k đúng k ứng viên cục bộ có thể không giữ đủ những bản ghi đồng hạng; phải đổi hợp đồng hoặc mở rộng tập ứng viên.

### Median và percentile

Không thể gộp median cục bộ bằng một phép cộng hoặc lấy median trên các median. Nếu cần kết quả **chính xác**, có thể cần hợp nhất các dòng số đã sắp xếp hoặc lưu thêm thông tin phân bố đủ để xác định thứ hạng toàn cục. Nếu chấp nhận **xấp xỉ**, có thể dùng một sketch hỗ trợ merge có sai số và tính chất được mô tả rõ, rồi kiểm chứng trên dữ liệu đại diện.

## 10. Số thực, thứ tự gộp và tính xác định

Phép cộng số thực theo IEEE 754 nói chung **không kết hợp tuyệt đối**:

~~~ts
const left = (1e16 + -1e16) + 1;
const right = 1e16 + (-1e16 + 1);

console.log(left);  // 1
console.log(right); // 0 (1 bị làm tròn khi cộng với -1e16)
~~~

Do đó:

- Hai lịch song song khác nhau có thể tạo hai thứ tự cộng khác nhau, trả tổng gần nhau nhưng không cùng bit.
- Kết quả của `reduce` theo cây có thể khác `reduce` tuần tự dù cả hai thực hiện đúng phép cộng toán học lý tưởng.
- Sắp xếp chunk theo index cố định giúp **cố định thứ tự gộp partial**, nhưng phép tổng cục bộ cũng phải có thứ tự xác định và môi trường số học phù hợp nếu yêu cầu tái lập từng bit.
- Với số thực, có thể dùng **pairwise summation**, thuật toán cộng bù (*compensated summation*) và kiểm thử sai số. Chúng giảm sai số trong nhiều tình huống chứ không tự đảm bảo kết quả chính xác tuyệt đối.
- Đừng dùng một phép so sánh `===` cứng nhắc giữa hai tổng số thực nếu hợp đồng cho phép sai khác nhỏ; cần dung sai **có cơ sở theo miền dữ liệu**. Nếu muốn chính xác đến đơn vị tiền, không được dùng dung sai thay cho bảo vệ kiểu số.

### Khi dữ liệu là tiền hoặc số đếm lớn

Với tiền có đơn vị nhỏ nhất xác định (ví dụ đồng VND trong một hợp đồng không có phần lẻ), có thể dùng **số nguyên có kiểm tra tràn** hoặc `BigInt` nếu cần vượt phạm vi `Number.MAX_SAFE_INTEGER`. `BigInt` không thể trộn trực tiếp với `number` trong phép cộng và không thể được `JSON.stringify` theo mặc định; phải có chính sách serialization (ví dụ decimal string).

Một phép tổng chính xác trên số nguyên **không tràn** có thể hỗ trợ gộp theo thứ tự bất kỳ mà vẫn cùng giá trị. Nhưng điều kiện “không tràn” là một phần của hợp đồng, không phải điều có thể bỏ qua ở môi trường dùng số nguyên kích thước cố định.

### Có cần kết quả lặp lại từng bit không?

Không phải báo cáo nào cũng yêu cầu bitwise determinism. Có thể chấp nhận sai khác số thực nhỏ nếu không đổi quyết định nghiệp vụ và nếu dung sai được định nghĩa, đo lường. Tuy nhiên, mô phỏng lockstep, kiểm toán hoặc kiểm thử snapshot nghiêm ngặt có thể yêu cầu **thứ tự reduce cố định** hoặc một thiết kế số học chính xác hơn.

**Chọn mức determinism trước khi thiết kế scheduler**, không chỉ sửa khi test bị flake.

## 11. Worker an toàn: ưu tiên kết quả cục bộ rồi gộp

Một cách tiếp cận sai thường gặp là cho mọi worker **cộng trực tiếp vào một biến tổng dùng chung**.

~~~text
Shared total = 0

Worker A đọc total = 0
Worker B đọc total = 0
Worker A cộng 10 rồi ghi 10
Worker B cộng 20 rồi ghi 20

Kết quả = 20 thay vì 30 nếu không có đồng bộ.
~~~

Đây là **lost update**. Cache coherence phần cứng không khiến phép đọc–sửa–ghi thông thường của ngôn ngữ trở thành nguyên tử.

Cách dễ suy luận hơn:

~~~text
Worker A chỉ sở hữu localSumA → 10
Worker B chỉ sở hữu localSumB → 20

Sau barrier/await:
Reducer sở hữu total → 10 + 20 = 30
~~~

Các điểm cần bảo vệ:

- Mỗi worker có **vùng kết quả cục bộ** hoặc trả object summary bất biến về coordinator.
- Dữ liệu nguồn không bị sửa trong lúc worker đọc, hoặc mỗi worker dùng snapshot/phiên bản nhất quán.
- Khi gộp, không còn worker nào đang sửa partial đã được gửi.
- Reducer chỉ có một owner ghi vào accumulator nếu dùng merge mutable.
- Nếu truyền buffer giữa Worker, phân biệt **copy/transfer** với **SharedArrayBuffer**; không cho hai writer chia sẻ view chồng lấn mà thiếu đồng bộ.
- Với nhiều lõi, kể cả hai worker sửa **hai biến khác nhau** trên cùng cache line cũng có thể gây **false sharing**, làm giảm hiệu năng. Mỗi worker giữ buffer riêng rồi gộp thường giảm tranh chấp.

### Có nên dùng Atomics cho mọi phép tổng?

Trong JavaScript, `Atomics.add` hỗ trợ phép cập nhật nguyên tử trên một số kiểu typed array nguyên phù hợp dùng với shared buffer. Nó **không phải** công cụ cộng trực tiếp mọi phần tử `Float64Array`.

Có thể dùng atomic counter cho một số thống kê, nhưng hàng triệu thao tác atomic lên cùng một ô thường gây contention. Đối với tổng hoặc histogram lớn, phép tổng hợp **cục bộ theo worker**, rồi gộp ở cuối, thường là hướng đáng thử. Nếu histogram có nhiều bin, vẫn cần xét các bin nóng được nhiều worker truy cập, băng thông và false sharing.

**Mục tiêu không phải cấm mọi trạng thái mutable.** Một `Map` riêng của worker hoặc một `Float64Array` riêng của chunk có thể được cập nhật tại chỗ vì chỉ một owner có quyền ghi. Sự an toàn đến từ **quyền sở hữu và ranh giới công bố**, không phải chỉ từ cú pháp `readonly`.

## 12. Retry, thất bại một phần và merge đúng một lần

Phân tán công việc thường dẫn đến ba tình huống:

1. Một worker hoàn tất, nhưng kết quả đến reducer bị mất.
2. Worker chậm quá timeout nên coordinator giao lại cùng chunk cho worker khác.
3. Một số chunk thành công, một chunk lỗi và cần retry riêng.

Nếu reducer cộng cả **kết quả lần đầu** lẫn **kết quả retry**, count/sum tăng sai. Nếu reducer thấy đủ “số kết quả” nhưng có hai kết quả của cùng chunk và thiếu chunk khác, đầu ra vẫn sai.

### Khóa định danh công việc

Một khóa có thể gồm:

~~~text
jobId
sourceRevision
chunkIndex
chunkRange hoặc chunkHash (theo hợp đồng)
aggregationVersion (phiên bản thuật toán/schema)
~~~

Các kết quả có cùng khóa phải là **cùng công việc logic**. Khi nhận kết quả lần hai, reducer phải không áp dụng hiệu ứng cộng lần nữa. Nếu nội dung khác nhau, đó là xung đột cần điều tra, không nên âm thầm chọn kết quả về sau.

Với pipeline có checkpoint bền vững, thao tác “đánh dấu chunk đã gộp” và “cập nhật accumulator” phải có bảo đảm nguyên tử hoặc một thiết kế tái dựng idempotent. Nếu chỉ ghi dấu hoàn tất trước rồi crash trước khi cộng, chunk bị mất; nếu chỉ cộng trước rồi crash trước khi ghi dấu, retry có thể cộng hai lần.

### Khi một chunk lỗi

Không nên công bố kết quả “thành công” chỉ vì 7/8 chunk đã xong, trừ khi API **công bố rõ kết quả thiếu** và hợp đồng cho phép partial result. Những lựa chọn:

- **Fail toàn job:** ghi lỗi và cho retry theo chính sách.
- **Retry riêng chunk lỗi:** giữ partial đã xác nhận của các chunk khác; chống trùng khi chunk được giao lại.
- **Quarantine dữ liệu lỗi:** chỉ nếu nghiệp vụ cho phép xử lý phần hợp lệ; cần đếm số bị loại và giữ dấu vết.
- **Cập nhật kết quả theo stream:** có thể xuất summary tạm thời kèm `processedCount`, `expectedCount` hoặc watermark; **không** trình bày như tổng đã hoàn chỉnh.

Đối với bài toán theo **cửa sổ thời gian**, còn cần quy tắc event time, late event và watermark. Việc tính tổng “hôm nay” tại hai worker theo hai múi giờ hoặc hai quy tắc biên cửa sổ khác nhau sẽ không thể sửa chỉ bằng merge.

## 13. Giảm số lần gộp và chọn hình thức reduction

### Merge tuyến tính

Một reducer nhận lần lượt `P` partial:

~~~text
acc = identity
for partial in partials:
    acc = merge(acc, partial)
~~~

Có `P` bước merge theo trình tự. Nếu partial là một số đơn giản, chi phí thường nhỏ. Nếu partial là một `Map` lớn và mỗi lần merge phải tạo map mới, chi phí cấp phát/sao chép có thể đáng kể.

### Tree reduction

Với `P = 8` partial, có thể gộp theo ba tầng:

~~~text
Tầng 0: A  B  C  D  E  F  G  H
          \ /    \ /    \ /    \ /
Tầng 1:   AB     CD     EF     GH
            \    /        \    /
Tầng 2:      ABCD          EFGH
                  \        /
Tầng 3:           ABCDEFGH
~~~

Trong mô hình ideal, độ sâu phụ thuộc tuần tự của cây cân bằng là khoảng `O(log P)`, với điều kiện các merge ở cùng tầng có thể chạy đồng thời và không tranh chấp. Tổng số phép merge hai ngôi vẫn là `P - 1`. Cần tính chi phí di chuyển partial, đặt worker, copy object và bộ nhớ trung gian.

**Tree reduction chỉ được tự do đổi cách nhóm khi phép gộp có tính kết hợp theo hợp đồng.** Với số thực, thay cách nhóm có thể làm kết quả thay đổi do làm tròn. Nếu yêu cầu tính xác định, hãy cố định cây và thứ tự, không để lịch hoàn tất tự quyết định cấu trúc reduce.

### Chọn chunk size và số worker

Chunk quá nhỏ: overhead dispatch, serialization, tạo partial và merge nhiều.

Chunk quá lớn: ít cơ hội cân bằng tải, worker cuối giữ phần việc dài, tăng latency và bộ nhớ một lần xử lý.

Nhiều worker không luôn giúp nhanh hơn do cạnh tranh CPU, memory bandwidth, cache, GC và chi phí transfer. Một số khóa group-by có thể gây **skew**, khiến các chunk có cùng số record nhưng khác thời gian xử lý. Cần benchmark các kích thước chunk và số worker khác nhau trên **phân bố dữ liệu thật**, không chỉ đo ở tập đều lý tưởng.

## 14. Đo hiệu năng và độ chính xác của toàn pipeline

Tổng thời gian không chỉ bằng thời gian chạy worker. Một mô hình chi phí:

\[
T_{\mathrm{total}}
=
T_{\mathrm{partition}}
+ T_{\mathrm{dispatch}}
+ T_{\mathrm{processing}}
+ T_{\mathrm{transfer}}
+ T_{\mathrm{merge}}
+ T_{\mathrm{finalize}}.
\]

Khi nhiều bước chồng lấn hoặc chạy bất đồng bộ, phép cộng là **mô hình phân tích**, không phải một công thức chính xác cho wall-clock. Nên đo mốc thời gian thực của từng pha.

| Metric | Ý nghĩa |
| --- | --- |
| Số bản ghi/chunk và số chunk | Đầu vào và mức độ chia việc |
| Thời gian trung bình và p95/p99 mỗi chunk | Phân bố tải, chunk chậm bất thường |
| Worker utilization, queue/in-flight | Mức bận và backpressure |
| Thời gian serialize/transfer | Chi phí chuyển dữ liệu giữa worker/process |
| Thời gian merge và kích thước summary | Reducer có trở thành nút thắt không? |
| Bộ nhớ đỉnh, allocation và GC | Giá phải trả cho partial/copy |
| Tỷ lệ retry, duplicate result, missing chunk | Khả năng gộp đúng khi thất bại |
| Sai khác số học so với baseline | Độ chính xác sau khi đổi thứ tự reduce |
| Tổng throughput và p95 latency | Hiệu quả end-to-end theo yêu cầu ứng dụng |

### Quy trình benchmark

1. **Định nghĩa baseline tuần tự đúng:** quét một snapshot nguồn và tính summary theo cùng quy tắc dữ liệu.
2. **Dữ liệu đại diện:** số record, số nhóm, tỷ lệ phân bố nhóm nóng, số thực lớn/nhỏ, chunk rỗng, payload lớn.
3. **Đo đầy đủ chi phí:** đọc nguồn, validation, partition, dispatch, transfer, local aggregate, merge và finalize.
4. **Chạy nhiều quy mô và mức song song:** 1/2/4/8 worker nếu môi trường hỗ trợ; chọn chunk theo số record và byte.
5. **Làm nóng runtime và đo lặp:** tránh kết luận từ một lần chạy; công bố median, phân vị và độ biến thiên.
6. **Kiểm tra tính đúng sau mỗi lần:** group count/sum/min/max, tổng count, không thiếu/trùng chunk, quy tắc sai số số thực.
7. **Thử điều kiện lỗi:** worker trả sai thứ tự, retry cùng chunk, crash sau commit, một chunk thiếu, summary phiên bản cũ.
8. **Theo dõi chi phí vận hành:** bộ nhớ, GC, số kết nối worker và băng thông; điều chỉnh concurrency để tránh quá tải.

### Một kiểm thử tính đúng đơn giản

~~~ts
function expectEqualNumber(
  actual: number,
  expected: number,
  label: string
): void {
  const tolerance = 1e-12 *
    Math.max(1, Math.abs(actual), Math.abs(expected));

  if (!Number.isFinite(actual) ||
      Math.abs(actual - expected) > tolerance) {
    throw new Error(label + ": giá trị không khớp");
  }
}

const oneChunk = aggregateChunk(source.readings);
const twoChunks = combinePartials(
  parts, chunks.length, source.revision
);

const direct = finalizeGroups(oneChunk);
const parallelStyle = finalizeGroups(twoChunks);

if (direct.length !== parallelStyle.length) {
  throw new Error("Số nhóm khác nhau");
}

for (let i = 0; i < direct.length; i++) {
  const a = direct[i]!, b = parallelStyle[i]!;
  if (a.sensorId !== b.sensorId ||
      a.count !== b.count) {
    throw new Error("Sai nhóm hoặc count");
  }
  expectEqualNumber(a.sum, b.sum, "sum");
  expectEqualNumber(a.min, b.min, "min");
  expectEqualNumber(a.max, b.max, "max");
  expectEqualNumber(a.mean, b.mean, "mean");
}

console.log(parallelStyle.map((x) => [x.sensorId, x.count, x.sum]));
// [["A", 4, 100], ["B", 2, 10]]
~~~

Dung sai `1e-12` trong đoạn minh họa chỉ để kiểm tra **tập dữ liệu nhỏ**; với dữ liệu cực lớn hoặc độ chính xác miền nghiệp vụ khắt khe, cần thiết kế bound sai số hợp lý thay vì sao chép con số này như hằng số chung.

## 15. Bảng lỗi thiết kế thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Trung bình các mean cục bộ không theo count | Bias khi chunk có kích thước khác nhau | Gộp `sum/count` hoặc mean có trọng số |
| Cộng distinct count của chunk chồng lấn | Đếm trùng | Dedupe/Set hoặc sketch có phép merge |
| Lấy median của median | Sai thứ hạng toàn cục | Merge dữ liệu phân bố hoặc thuật toán phù hợp |
| Gộp partial theo thứ tự đến khi output có thứ tự | Kết quả đổi thứ tự | Giữ `chunkIndex`/offset và sắp cố định |
| Không định nghĩa phần tử rỗng | `NaN`, `Infinity` hoặc exception không rõ | Summary nội bộ rỗng + finalize rõ |
| Gộp hai lần một chunk retry | Sum/count tăng sai | Idempotency key và commit đúng một lần ở reducer |
| Bỏ sót chunk nhưng vẫn trả kết quả đầy đủ | Số liệu thiếu không được báo | Xác nhận danh sách chunk kỳ vọng |
| Trộn partial của nhiều phiên bản nguồn | Snapshot không nhất quán | Ghim revision và kiểm tra metadata |
| Cho nhiều worker ghi chung một accumulator | Lost update/contended atomic | Local results rồi reduce có owner |
| Tin rằng `Readonly` đóng băng buffer | Alias có thể sửa dữ liệu | Ownership, copy/transfer hoặc đồng bộ |
| Dùng số thực mà đòi bằng nhau từng bit sau đổi thứ tự | Test không ổn định | Định nghĩa sai số hoặc thứ tự giảm cố định |
| Không tính chi phí transfer và merge | Kết luận speedup thiếu cơ sở | Benchmark toàn pipeline |

## 16. Bài tập vận dụng

**Bài 1 – Trung bình có trọng số.** Chunk A chứa `[10,20,30]`; chunk B chứa `[100]`. Tính mean mỗi chunk, mean sai khi lấy trung bình hai mean và mean đúng bằng `sum/count`. Hãy nêu summary tối thiểu cần giữ để gộp chính xác về mặt toán học.

**Bài 2 – Phân loại phép gộp.** Với `sum`, `min`, `max`, `set union`, nối chuỗi, median và `top-k`, hãy điền bảng: có phần tử đơn vị không, có tính kết hợp không, có giao hoán không, cần lưu metadata gì? Phân biệt kết hợp trên số thực lý tưởng với thực thi `number`.

**Bài 3 – Chạy chương trình mẫu.** Chia sáu `Reading` thành hai chunk. Tính bảng Stats cục bộ, gộp bằng `mergeGroups`, xác nhận kết quả A: `count=4, sum=100, min=10, max=40` và B: `count=2, sum=10, min=4, max=6`. Thử đảo thứ tự hai chunk và so sánh.

**Bài 4 – Kiểm tra retry.** Cho bốn chunk `0,1,2,3`. Reducer nhận thứ tự `[2,0,1,2,3]` vì chunk 2 được giao lại. Thiết kế cách chỉ chấp nhận **một** kết quả cho chunk 2, phát hiện payload khác nhau với cùng khóa và khôi phục sau crash.

**Bài 5 – Thống kê phương sai.** Dùng hai chunk `[2,4,4,4]` và `[5,5,7,9]`. Tính `(n, mean, M2)` của từng nhóm, áp dụng `mergeMoments` và xác nhận variance tổng thể là `4`. Vì sao trung bình hai variance cục bộ không đủ?

**Bài 6 – Group-by skew.** Có một triệu bản ghi, trong đó 90% cùng `sensorId = A`. Phân tích vì sao chia theo sensorId có thể làm một worker quá tải; đề xuất chia theo khoảng record rồi merge các partial nhóm A. Metric nào chứng minh phương án mới hiệu quả?

**Bài 7 – Vùng nhớ và ECS.** Một hệ thống ECS cập nhật một triệu entity theo chunk, mỗi worker tính một `localMaxSpeed`. Hãy vẽ pipeline từ component `Velocity` đến giá trị max cuối, nêu quyền sở hữu chunk, phần tử đơn vị và quy tắc khi không có entity phù hợp.

**Bài 8 – Tổng số thực không xác định.** Dùng biểu thức `(1e16 + -1e16) + 1` và `1e16 + (-1e16 + 1)`. Giải thích sự khác biệt, đề xuất cách kiểm thử nếu chỉ cần sai số nhỏ và cách kiểm soát nếu cần kết quả có thể tái lập.

**Bài 9 – Benchmark end-to-end.** So sánh một hàm group-by tuần tự với 2/4/8 worker. Đo partition, local aggregate, transfer, merge, finalize, đỉnh bộ nhớ và p95 thời gian. Khi nào phương án nhiều worker chậm hơn?

**Bài 10 – Kết quả rỗng và thiếu lô.** Nguồn không có bản ghi, hãy cho biết `partition`, `aggregateChunk`, `combinePartials` và `finalizeGroups` trả gì. Sau đó bỏ mất một partial trong job có ba chunk và giải thích vì sao reducer không được công bố kết quả như đầy đủ.

## Ghi nhớ

**Kết quả cục bộ chỉ có thể gộp đúng khi kiểu summary và phép merge giữ được ý nghĩa của phép toán cuối cùng.** Một phép cộng count/sum, một cấu trúc `(sum,count)` cho trung bình hay `(count,mean,M2)` cho phương sai là những ví dụ cho việc **biểu diễn dữ liệu theo hợp đồng sử dụng**. Không nên suy rằng median, distinct count, top-k và phép nối có cùng quy tắc merge.

Với xử lý đồng thời, hãy phân vùng snapshot không trùng, cho worker sở hữu kết quả cục bộ, gắn metadata `jobId/revision/chunkIndex`, kiểm tra đủ chunk và bảo vệ reducer khỏi retry lặp. Chỉ sau khi bảo đảm tính đúng mới chọn kiểu reduce tuyến tính/cây, SoA, batch, ECS hoặc SIMD để cải thiện tốc độ. **Tối ưu kết quả cuối cùng là tối ưu cả phép chia công việc, cách tổng hợp, chi phí truyền dữ liệu và khả năng phục hồi**, không chỉ thời gian chạy từng worker.
