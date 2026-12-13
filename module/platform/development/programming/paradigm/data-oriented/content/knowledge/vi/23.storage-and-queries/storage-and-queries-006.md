# Tổng hợp theo nhóm và phân vùng dữ liệu

Trong **DATA_ORIENTED_PROGRAMMING**, nhiều tác vụ không cần từng bản ghi riêng lẻ mà cần **kết quả theo nhóm**: tổng thời gian học theo khóa học, doanh thu theo ngày, số sự kiện theo loại, hoặc thống kê trạng thái của các entity. Nếu dữ liệu lớn, không thể mặc định tải toàn bộ bản ghi vào một mảng rồi gọi `groupBy`. Ta cần quyết định **nhóm dựa trên khóa nào**, **giữ trạng thái tổng hợp ở đâu**, **phân vùng dữ liệu như thế nào** và **bao giờ có thể công bố kết quả**.

**Tổng hợp theo nhóm (grouped aggregation)** biến nhiều bản ghi thành một tập kết quả theo khóa. **Phân vùng dữ liệu (partitioning)** chia dữ liệu thành những phần có quy tắc rõ ràng để lưu trữ, truy vấn, xử lý hoặc phân phối công việc. Hai kỹ thuật gắn bó nhưng không đồng nghĩa: có thể phân vùng để giảm lượng dữ liệu phải đọc, cũng có thể phân vùng để những bản ghi cùng nhóm được đưa tới một nơi tính toán.

Bài thuộc chương **Lưu trữ và truy vấn** của module **DATA_ORIENTED_PROGRAMMING**. Trọng tâm là hợp đồng dữ liệu rõ ràng, tách biến đổi khỏi mô hình lưu trữ, kiểm soát trạng thái mutable và bộ nhớ; từ đó cân nhắc cache locality, xử lý theo lô, ECS và SIMD khi đường xử lý đủ nóng. Chúng ta sẽ xây một ví dụ TypeScript/Node.js có thể kiểm chứng, rồi mở rộng sang dữ liệu lớn, phân vùng trên đĩa và hệ thống nhiều worker.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

- Mô tả chính xác **khóa nhóm**, phép tổng hợp, điều kiện lọc, miền số và quy tắc xử lý `null`, bản ghi trùng, thời gian.
- Phân biệt `GROUP BY` với `PARTITION BY` ở cấp lưu trữ/phân phối, cùng vai trò của `WHERE`, `HAVING`, `ORDER BY` và window function.
- So sánh **hash aggregation**, **sort/streaming aggregation** và chiến lược **partial aggregation + merge**.
- Lý giải vì sao hash aggregation dùng bộ nhớ theo **số nhóm phân biệt**, không chỉ theo kích thước batch.
- Chọn **hash partition**, **range/time partition** hoặc phân vùng kết hợp theo workload và hiểu khi nào có **partition pruning** hay cần **shuffle**.
- Viết ví dụ TypeScript tổng hợp theo `(courseId, dayUTC)`, phân vùng bằng một hàm băm ổn định, gộp partial result và kiểm tra tính đúng bằng kết quả một lượt.
- Nhận diện dữ liệu lệch (*skew*), khóa quá nóng, quá nhiều partition/file nhỏ, trùng sự kiện và lỗi khi retry.
- Thiết kế phương án ghi tạm ra đĩa, external merge, giới hạn số batch và trạng thái, version hóa hash/partition rule.
- Đo throughput, peak memory, I/O và tính đúng đầu ra trước khi tối ưu theo cột, ECS hoặc SIMD.

## 2. Đặt câu hỏi nghiệp vụ trước khi chọn thuật toán

Giả sử nền tảng học tập nhận sự kiện với dạng:

```json
{
  "eventId": "EV-1001",
  "courseId": "CO-A",
  "occurredAt": "2025-06-15T10:20:30.000Z",
  "durationMs": "2000"
}
```

Nghiệp vụ yêu cầu báo cáo **mỗi khóa học, mỗi ngày UTC**:

- Số sự kiện đã ghi nhận trong nhóm.
- Tổng thời lượng học theo **mili giây**, chính xác theo số nguyên.

Khóa nhóm là **cặp `(courseId, dayUTC)`**, trong đó `dayUTC` lấy từ instant UTC của `occurredAt`. Sự kiện `CO-A` trong hai ngày **không** thuộc cùng nhóm. Hai sự kiện khác nhau trong cùng khóa học/ngày **thuộc cùng nhóm**, kể cả khi `durationMs = 0`.

| `eventId` | `courseId` | Ngày UTC | Thời lượng (ms) |
| --- | --- | --- | ---: |
| EV-01 | CO-A | 2025-06-15 | 2.000 |
| EV-02 | CO-B | 2025-06-15 | 1.000 |
| EV-03 | CO-A | 2025-06-15 | 500 |
| EV-04 | CO-A | 2025-06-16 | 2.000 |
| EV-05 | CO-B | 2025-06-15 | 0 |

Kết quả đúng:

| `courseId` | `dayUTC` | `eventCount` | `totalDurationMs` |
| --- | --- | ---: | ---: |
| CO-A | 2025-06-15 | 2 | 2.500 |
| CO-A | 2025-06-16 | 1 | 2.000 |
| CO-B | 2025-06-15 | 2 | 1.000 |

Lưu ý: ở ví dụ này **mỗi dòng là một sự kiện cần đếm**. Nếu cùng `eventId` bị giao lại do retry, bài toán cần một hợp đồng dedup riêng; không nên gọi kết quả đếm trùng là số sự kiện duy nhất.

## 3. Hợp đồng khóa nhóm quyết định kết quả

Một toán tử tổng hợp có thể được mô tả:

```text
Input : Event[]
Key   : key(event) = (courseId, dayUTC)
Value : (count = 1, durationMs = event.durationMs)
Reduce: cộng count và durationMs trong cùng key
Output: một GroupSummary cho mỗi key phân biệt
```

Những quyết định không thể bỏ qua:

1. **Khóa là gì?** `courseId` hay `(courseId, dayUTC)`? Có phân biệt hoa/thường, khoảng trắng và Unicode normalization không?
2. **Ngày theo múi giờ nào?** Ngày UTC khác ngày theo múi giờ địa phương khi sự kiện gần nửa đêm. Nếu báo cáo theo khu vực, phải dùng IANA time zone và chính sách DST được xác định.
3. **Thiếu khóa:** `courseId = null` hay không có thuộc tính sẽ bị từ chối, gom vào nhóm “unknown”, hay bị loại? Không có một mặc định đúng cho mọi nghiệp vụ.
4. **Giá trị âm và đơn vị:** thời lượng âm có hợp lệ không? `durationMs` là số nguyên, số thực hay chuỗi? Phép cộng có tràn không?
5. **Tính duy nhất:** nhiều dòng cùng `eventId` có được xem là sự kiện khác hay retry? Nếu dedup, theo `eventId` hay theo cặp `(eventId, sourceVersion)`?
6. **Thứ tự kết quả:** một bảng băm không bảo đảm thứ tự nghiệp vụ. Nếu API yêu cầu sắp theo ngày rồi khóa học, phải nói rõ và thêm bước sort.
7. **Thời điểm công bố:** tổng chỉ tính các sự kiện đã đến, hay tổng cuối sau khi kết thúc ngày? Dữ liệu đến muộn có được sửa kết quả đã công bố không?

Không nên chọn `Map<object, ...>` trong JavaScript với key dạng `{ courseId, dayUTC }` mới được tạo cho từng dòng rồi mong các object có cùng nội dung trở thành cùng một key. `Map` so khóa object theo **identity**, không phải so cấu trúc. Có thể dùng hai cấp `Map<courseId, Map<dayUTC, ...>>`, một khóa chuỗi chuẩn, hoặc kiểu khóa có quy tắc equality/hash rõ ràng.

## 4. `GROUP BY` trong SQL và câu hỏi nó giải quyết

Một truy vấn minh họa, giả sử bảng đã có trường `day_utc` tính và lưu theo đúng quy tắc UTC:

```sql
SELECT
    course_id,
    day_utc,
    COUNT(*) AS event_count,
    SUM(duration_ms) AS total_duration_ms
FROM learning_events
WHERE day_utc >= DATE '2025-06-01'
  AND day_utc <  DATE '2025-07-01'
GROUP BY course_id, day_utc
HAVING COUNT(*) >= 2
ORDER BY day_utc, course_id;
```

Trong truy vấn này:

- `WHERE` lọc **hàng đầu vào trước khi nhóm**, giúp giảm dữ liệu phải xử lý.
- `GROUP BY` xác định mỗi cặp `(course_id, day_utc)` là một nhóm.
- `COUNT(*)` đếm mọi hàng qua lọc, còn `COUNT(duration_ms)` thường **không đếm NULL** ở cột đó.
- `SUM(duration_ms)` tổng hợp giá trị không null theo ngữ nghĩa SQL; với nhóm chỉ có giá trị NULL, nhiều DB trả `NULL` chứ không phải `0`.
- `HAVING` lọc **nhóm sau tổng hợp**, không thay thế `WHERE`.
- `ORDER BY` chỉ định thứ tự đầu ra; không có nó, không được dựa vào thứ tự kết quả ngẫu nhiên.

**SQL không mặc nhiên xử lý số học giống TypeScript.** `SUM` trên kiểu nguyên/decimal có miền và quy tắc overflow phụ thuộc hệ quản trị/kiểu dữ liệu. Nếu tổng có thể lớn, chọn `DECIMAL` hoặc kiểu đủ rộng theo hợp đồng. Không tự đổi sang `FLOAT` khi thời lượng hay tiền tệ cần tính chính xác.

### `NULL` khi nhóm khác `NULL` khi đếm

Trong SQL, `GROUP BY` thường xếp các giá trị `NULL` của cùng khóa vào một nhóm, dù so sánh `NULL = NULL` trong biểu thức SQL không trả `TRUE`. Điều đó **không** có nghĩa một bản ghi thiếu `course_id` nên được tự động nhóm với những khóa học khác: chính sách `NULL` phải được đưa vào hợp đồng dữ liệu.

Ngoài ra, `GROUP BY` **giảm số hàng** thành một hàng trên nhóm. **Window function** như `SUM(duration_ms) OVER (PARTITION BY course_id)` thường **giữ các hàng gốc** và gắn thêm kết quả cửa sổ; `PARTITION BY` trong window function không đồng nghĩa phân vùng vật lý của bảng trên ổ đĩa.

## 5. Ba cách thực hiện tổng hợp theo nhóm

### 5.1. Hash aggregation

Với mỗi bản ghi, tính khóa nhóm, tìm accumulator trong bảng băm và cập nhật:

```text
groups = Map<GroupKey, Accumulator>
for each event:
    key = keyOf(event)
    acc = groups.get(key) or zeroAccumulator()
    acc.count += 1
    acc.totalDurationMs += event.durationMs
return groups
```

Chi phí kỳ vọng khoảng **`O(N)` lần thao tác bảng băm** cho `N` bản ghi, nhưng phụ thuộc chất lượng hash, độ lớn key, va chạm, cấp phát và trạng thái bộ nhớ. Bộ nhớ chủ yếu tăng theo **`U` = số khóa nhóm phân biệt**, không chỉ theo số phần tử của batch.

Nếu có 100 triệu bản ghi nhưng chỉ 50 nhóm, bảng accumulator nhỏ. Nếu 100 triệu bản ghi đều có một khóa duy nhất, bảng băm có thể tăng gần theo số bản ghi.

### 5.2. Sort-based aggregation

Nếu dữ liệu được sắp theo **toàn bộ khóa nhóm**, các bản ghi của một nhóm xuất hiện liên tiếp. Ta chỉ cần accumulator của **nhóm hiện tại**, phát kết quả khi khóa thay đổi:

```text
currentKey = none
currentAcc = zero
for event in input sorted by group key:
    if keyOf(event) != currentKey:
        emit(currentKey, currentAcc)  // nếu đã có nhóm
        currentKey = keyOf(event)
        currentAcc = zero
    add(currentAcc, event)
emit(last group)
```

Phần trạng thái tổng hợp có thể là **`O(1)` theo số nhóm**, cộng buffer đọc/ghi, **nếu** nguồn đã được sắp và đầu ra được ghi dần. Nhưng chi phí **sắp xếp** đầu vào không miễn phí: sort trong RAM thường tốn `O(N log N)` phép so sánh và bộ nhớ; external sort cần tệp tạm và nhiều lượt I/O.

### 5.3. Streaming aggregation khi nguồn đã có thứ tự

Một truy vấn trên index sắp theo `(course_id, day_utc)` hoặc tệp được chuẩn bị theo thứ tự đó có thể duyệt và gộp **mà không tự sort lại**. Điều kiện là thứ tự thực sự do nguồn bảo đảm và cùng quy tắc so sánh khóa; không được chỉ nhìn vài dòng đầu rồi giả định dữ liệu đã sắp.

| Phương án | Cần đầu vào sắp? | Trạng thái nhóm trong RAM | Chi phí nổi bật |
| --- | --- | --- | --- |
| Hash aggregation | Không | `O(U)` | Hash, key materialization, memory pressure |
| Sort rồi aggregate | Không, nhưng phải sắp | Tùy sort; giai đoạn merge giữ ít nhóm | Sort, spill/I/O |
| Stream trên nguồn đã sắp | Có | Một nhóm đang mở | I/O tuần tự, kiểm tra ranh giới nhóm |
| Partial aggregate + merge | Không | Tùy số nhóm/batch/partition | Shuffle, merge và đồng bộ |

Khi so sánh, phải xét **toàn pipeline**: nếu muốn nhóm theo một khóa mới mà không có index, đọc + hash có thể rẻ hơn sort; nếu nhiều truy vấn cùng cần thứ tự đó, một layout/index sắp sẵn có thể đáng chi phí ghi.

## 6. Trạng thái tổng hợp có thể gộp được là gì?

Xử lý theo lô và phân vùng thường cần gộp nhiều **partial result**. Muốn đúng, accumulator phải có phép kết hợp rõ ràng.

| Phép thống kê | Trạng thái partial | Phép merge |
| --- | --- | --- |
| `COUNT(*)` | `count` | Cộng `count` |
| `SUM` chính xác | `sum` | Cộng `sum` theo miền số đủ rộng |
| `MIN` / `MAX` | `min` / `max` hoặc trạng thái rỗng | Lấy min/max |
| `AVG` | **`(sum, count)`** | Cộng từng thành phần rồi chia ở cuối |
| Phương sai | `(count, mean, M2)` hoặc trạng thái toán học tương thích | Dùng công thức kết hợp hai nhóm có độ ổn định số được kiểm chứng |
| Số phần tử phân biệt chính xác | Tập ID hoặc thuật toán external dedup | Hợp tập/loại trùng toàn cục |
| Số phần tử phân biệt gần đúng | Sketch như HyperLogLog có tham số và hợp đồng | Merge sketch tương thích, chấp nhận sai số |

**Sai lầm phổ biến:** tính trung bình của từng batch rồi lấy trung bình các trung bình:

```text
Batch A: count=2, sum=20, avg=10
Batch B: count=8, sum=160, avg=20
Trung bình sai: (10 + 20) / 2 = 15
Trung bình đúng: (20 + 160) / (2 + 8) = 18
```

`(sum, count)` là trạng thái có thể merge. Với `bigint` hoặc số nguyên chính xác, phép cộng có tính kết hợp trong miền toán học nếu không ép trở lại số nguyên hữu hạn gây tràn. Với `float`, thứ tự cộng thay đổi theo partition có thể gây khác biệt làm tròn; muốn tái lập bitwise cần quy tắc reduction riêng.

Các phép như **median chính xác**, `COUNT DISTINCT` chính xác trên miền ID rộng, hoặc một chuỗi cập nhật có phụ thuộc thứ tự **không tự có** accumulator kích thước hằng số. Cần chọn thuật toán và chấp nhận chi phí bộ nhớ/I/O phù hợp.

## 7. Phân vùng vật lý, phân vùng logic và phân phối worker

**Phân vùng lưu trữ** có thể nằm trong cấu trúc thư mục, partition của bảng database, shard hoặc file độc lập. **Phân vùng xử lý** là cách đưa bản ghi/batch đến worker hoặc reducer. Hai cách chia **có thể khác nhau**:

```text
Kho lưu trữ: partition theo ngày để quét một tháng nhanh
    day=2025-06-15/...
    day=2025-06-16/...

Khi xử lý: shuffle theo hash(courseId)
    worker 0: CO-A, CO-D...
    worker 1: CO-B, CO-E...
    worker 2: CO-C, CO-F...
```

Một partition vật lý có thể chứa nhiều nhóm, và một nhóm logic có thể xuất hiện trong nhiều partition vật lý. Nếu muốn tính tổng thời lượng theo **`courseId` trên toàn tháng**, các partial từ nhiều ngày vẫn phải **merge theo cùng khóa**.

### Ba chiến lược hay gặp

| Cách chia | Hàm phân vùng | Hữu ích với | Đánh đổi |
| --- | --- | --- | --- |
| **Hash partition** | `hash(groupKey) % P` | Phân tán nhóm tương đối đều khi hash/key phù hợp | Truy vấn theo khoảng ngày có thể phải đọc nhiều partition; thay P thường remap khóa |
| **Range/time partition** | Ngày/tháng hoặc khoảng giá trị | Filter theo thời gian, retention, xóa dữ liệu cũ, partition pruning | Dữ liệu không đều theo thời gian; nhóm trải qua nhiều ngày cần merge |
| **Hybrid partition** | Ngày/tháng rồi hash khóa | Vừa prune theo thời gian vừa chia tải trong mỗi khoảng | Nhiều partition/file, metadata và quy tắc định tuyến phức tạp |

**Mục đích quyết định khóa phân vùng.** Nếu phần lớn truy vấn chỉ đọc một tháng, partition theo tháng có thể rất hữu ích. Nếu phần lớn phép tính nhóm theo một khóa có giá trị phân bố tốt, hash theo khóa đó giúp đồng vị trí những bản ghi cần merge. Không phải chia hash luôn nhanh hơn hoặc thời gian luôn tốt hơn.

## 8. Phải giữ cùng khóa nhóm ở đâu?

Đối với một phép tổng hợp toàn cục theo khóa `K`, điều kiện quan trọng khi đưa dữ liệu tới các reducer là:

```text
Nếu key(a) = key(b)
thì partition(a) = partition(b)
```

Điều này có thể đạt được bằng `partition = hash(key) mod P` với **cùng cách mã hóa khóa, cùng hàm hash và cùng P** ở mọi nơi. Không nhất thiết các khóa khác nhau phải tới partition khác nhau; va chạm hash/partition chỉ làm chúng chia sẻ reducer, **không làm mất ranh giới nhóm** nếu trong partition vẫn dùng đầy đủ key để tổng hợp.

Với key gồm nhiều trường, **đừng nối chuỗi mơ hồ**:

```text
("AB", "C")  → "ABC"
("A",  "BC") → "ABC"  // va chạm do mã hóa khóa sai!
```

Thay bằng một tuple có encoding không mơ hồ: JSON array được chuẩn hóa, độ dài tiền tố, hoặc bộ mã hóa nhị phân có version và delimiter/escape rõ ràng. Trong ví dụ TypeScript của bài, key dùng `JSON.stringify([courseId, dayUTC])`, với hai thành phần đã được validate và thống nhất cách viết.

**Lưu ý đặc biệt về trùng sự kiện:** nếu dedup theo `eventId` nhưng các lần gửi lại có `courseId` khác nhau, hash theo `(courseId, dayUTC)` sẽ đưa chúng tới **những partition khác nhau**. Không thể dedup toàn cục theo eventId chỉ bằng cách dedup bên trong mỗi partition nhóm; cần dedup theo `eventId` ở một bước riêng, hoặc hợp đồng bảo đảm cùng ID luôn có cùng nhóm và cùng phiên bản nguồn.

## 9. Ví dụ TypeScript: kiểu dữ liệu và bộ giải mã

Ví dụ dùng **Node.js 20+ và TypeScript**. Toàn bộ các đoạn `ts` liên tiếp ở mục 9–12 có thể ghép theo thứ tự thành một file `group-partition-demo.ts`. Mẫu chỉ thao tác trên một tập nhỏ **đã có trong bộ nhớ** để chứng minh hợp đồng; việc xử lý file nhiều GB sẽ được bàn riêng ở mục 13. Không được coi ví dụ in-memory là giải pháp streaming với RAM hữu hạn.

### 9.1. Hợp đồng bản ghi

```ts
type StudyEvent = Readonly<{
  eventId: string;
  courseId: string;
  dayUTC: string;
  durationMs: bigint;
}>;

type GroupSummary = Readonly<{
  courseId: string;
  dayUTC: string;
  eventCount: bigint;
  totalDurationMs: bigint;
}>;

const ID = /^[A-Z0-9-]{1,32}$/;
const UTC_MS =
  /^[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}\.[0-9]{3}Z$/;
const DECIMAL = /^(0|[1-9][0-9]*)$/;
const MAX_DURATION_MS = 86_400_000n;

function decodeEvent(input: unknown): StudyEvent {
  if (input === null ||
      typeof input !== "object" ||
      Array.isArray(input)) {
    throw new TypeError("Sự kiện phải là JSON object");
  }
  const raw = input as Record<string, unknown>;
  const fields = ["eventId", "courseId", "occurredAt", "durationMs"];
  for (const key of Object.keys(raw)) {
    if (!fields.includes(key)) {
      throw new TypeError("Trường không được hỗ trợ: " + key);
    }
  }
  for (const key of fields) {
    if (!Object.prototype.hasOwnProperty.call(raw, key)) {
      throw new TypeError("Thiếu trường: " + key);
    }
  }

  if (typeof raw.eventId !== "string" ||
      !ID.test(raw.eventId) ||
      typeof raw.courseId !== "string" ||
      !ID.test(raw.courseId)) {
    throw new TypeError("ID không hợp lệ");
  }
  if (typeof raw.occurredAt !== "string" ||
      !UTC_MS.test(raw.occurredAt)) {
    throw new TypeError("occurredAt phải là UTC ISO mili giây");
  }
  const epochMs = Date.parse(raw.occurredAt);
  if (!Number.isSafeInteger(epochMs) ||
      new Date(epochMs).toISOString() !== raw.occurredAt) {
    throw new RangeError("occurredAt không hợp lệ");
  }
  if (typeof raw.durationMs !== "string" ||
      raw.durationMs.length > 8 ||
      !DECIMAL.test(raw.durationMs)) {
    throw new TypeError("durationMs phải là chuỗi số nguyên chuẩn");
  }
  const durationMs = BigInt(raw.durationMs);
  if (durationMs > MAX_DURATION_MS) {
    throw new RangeError("durationMs vượt miền");
  }
  return Object.freeze({
    eventId: raw.eventId,
    courseId: raw.courseId,
    dayUTC: raw.occurredAt.slice(0, 10),
    durationMs,
  });
}
```

Ta dùng `bigint` cho tổng để không làm tròn khi tích lũy số lượng bản ghi rất lớn. `dayUTC` lấy từ thời điểm **đã validate và chuẩn hóa UTC**, không lấy bằng `new Date().getDate()` phụ thuộc timezone máy chạy.

Phần mềm ở môi trường thật cần giới hạn **số byte JSON đầu vào trước khi parse**, số trường và độ sâu; đoạn `decodeEvent` nhận một object đã parse cho mục đích minh họa. Nếu cần cấm khóa JSON trùng, phải kiểm tra ở parser/tokenizer trước `JSON.parse`, không thể phát hiện sau khi object đã được tạo.

## 10. TypeScript: nhóm một lượt và gộp partial result

Trước hết, định nghĩa khóa nhóm và phép gộp. Mỗi `GroupSummary` chỉ có các giá trị primitive; không giữ tham chiếu tới `StudyEvent` gốc:

```ts
function keyOf(event: Pick<StudyEvent, "courseId" | "dayUTC">): string {
  return JSON.stringify([event.courseId, event.dayUTC]);
}

function merge(
  first: GroupSummary,
  second: GroupSummary
): GroupSummary {
  if (keyOf(first) !== keyOf(second)) {
    throw new Error("Không được merge hai nhóm khác khóa");
  }
  return {
    courseId: first.courseId,
    dayUTC: first.dayUTC,
    eventCount: first.eventCount + second.eventCount,
    totalDurationMs: first.totalDurationMs + second.totalDurationMs,
  };
}

function groupRows(events: readonly StudyEvent[]): Map<string, GroupSummary> {
  const groups = new Map<string, GroupSummary>();
  for (const event of events) {
    const key = keyOf(event);
    const one: GroupSummary = {
      courseId: event.courseId,
      dayUTC: event.dayUTC,
      eventCount: 1n,
      totalDurationMs: event.durationMs,
    };
    const previous = groups.get(key);
    groups.set(key, previous === undefined ? one : merge(previous, one));
  }
  return groups;
}
```

`groupRows` trả một `Map` với **một entry cho mỗi khóa**. Ví dụ chọn tạo accumulator mới khi merge để hợp đồng giá trị dễ quan sát, nhưng tạo thêm object trong vòng lặp nóng. Trong hệ thống thực, một worker có quyền sở hữu độc quyền có thể cập nhật **accumulator mutable nội bộ** rồi công bố snapshot bất biến khi kết thúc batch, giúp giảm cấp phát.

Với dữ liệu không tin cậy, nếu `events` không được validate trước, việc tạo khóa và tổng hợp có thể phát sinh sai miền/kiểu. Nên giữ ranh giới `decode/validate → groupRows` tường minh.

## 11. TypeScript: phân vùng theo khóa và tính hai giai đoạn

Ta dùng hàm băm FNV-1a 32 bit **chỉ để minh họa một cách định tuyến xác định**. Nó không phải hàm băm mật mã hoặc giải pháp chống hash flooding với khóa đối kháng.

```ts
function hashKey(key: string): number {
  let hash = 0x811c9dc5;
  for (const byte of Buffer.from(key, "utf8")) {
    hash ^= byte;
    hash = Math.imul(hash, 0x01000193) >>> 0;
  }
  return hash >>> 0; // unsigned 32-bit
}

function partitionOf(key: string, partitions: number): number {
  if (!Number.isSafeInteger(partitions) ||
      partitions < 1 || partitions > 1024) {
    throw new RangeError("Số partition phải thuộc 1..1024");
  }
  return hashKey(key) % partitions;
}

function aggregateInBatches(
  events: readonly StudyEvent[],
  partitions: number,
  batchRows: number
): Map<string, GroupSummary> {
  if (!Number.isSafeInteger(batchRows) || batchRows < 1) {
    throw new RangeError("batchRows phải là số nguyên dương");
  }
  if (!Number.isSafeInteger(partitions) ||
      partitions < 1 || partitions > 1024) {
    throw new RangeError("partitions phải thuộc 1..1024");
  }

  // Minh họa: một accumulator Map cho mỗi shard.
  // Các shard này vẫn ở trong RAM, không phải external partitioning.
  const shards: Array<Map<string, GroupSummary>> =
    Array.from({ length: partitions }, () => new Map());

  for (let offset = 0; offset < events.length; offset += batchRows) {
    // Partial aggregate giới hạn bởi một batch của nguồn có sẵn.
    const local = groupRows(events.slice(offset, offset + batchRows));
    for (const [key, partial] of local) {
      const shardId = partitionOf(key, partitions);
      const target = shards[shardId];
      const previous = target.get(key);
      target.set(
        key,
        previous === undefined ? partial : merge(previous, partial)
      );
    }
  }

  const result = new Map<string, GroupSummary>();
  for (const shard of shards) {
    for (const [key, summary] of shard) {
      if (result.has(key)) {
        throw new Error("Cùng nhóm bị định tuyến sang nhiều shard");
      }
      result.set(key, summary);
    }
  }
  return result;
}
```

Mọi partial của một khóa đều được chuyển tới cùng shard vì `partitionOf(key, P)` là hàm xác định với cùng `key` và `P`. Dữ liệu trong một shard vẫn dùng **đầy đủ khóa nhóm** để merge, nên hai key khác nhau tình cờ có cùng giá trị hash modulo `P` không bị nhập nhầm.

Ví dụ vẫn phải **giữ cả tập `events` đầu vào và tất cả map shard**: bộ nhớ tăng theo `N` và `U`. Mục tiêu của ví dụ là chứng minh phép nhóm một lượt và phép nhóm hai giai đoạn cho kết quả tương đương. Muốn giới hạn bộ nhớ thực sự, cần thay nguồn bằng stream và thay các map shard quá lớn bằng spill/external merge ở mục 13–14.

## 12. TypeScript: đối chiếu tính đúng và thứ tự kết quả

```ts
function wire(
  eventId: string,
  courseId: string,
  occurredAt: string,
  durationMs: string
): unknown {
  return { eventId, courseId, occurredAt, durationMs };
}

const input = [
  wire("EV-01", "CO-A", "2025-06-15T10:20:30.000Z", "2000"),
  wire("EV-02", "CO-B", "2025-06-15T10:20:31.000Z", "1000"),
  wire("EV-03", "CO-A", "2025-06-15T10:20:32.000Z", "500"),
  wire("EV-04", "CO-A", "2025-06-16T00:00:00.000Z", "2000"),
  wire("EV-05", "CO-B", "2025-06-15T10:21:00.000Z", "0"),
].map(decodeEvent);

function canonicalOutput(groups: Map<string, GroupSummary>): string {
  return JSON.stringify(
    [...groups.entries()]
      .sort(([a], [b]) => a < b ? -1 : a > b ? 1 : 0)
      .map(([, value]) => ({
        courseId: value.courseId,
        dayUTC: value.dayUTC,
        eventCount: value.eventCount.toString(),
        totalDurationMs: value.totalDurationMs.toString(),
      }))
  );
}

const onePass = groupRows(input);
const partitioned = aggregateInBatches(input, 3, 2);

if (canonicalOutput(onePass) !== canonicalOutput(partitioned)) {
  throw new Error("Tổng hợp theo partition không tương đương một lượt");
}
if (onePass.size !== 3 ||
    onePass.get(keyOf({ courseId: "CO-A", dayUTC: "2025-06-15" }))
      ?.totalDurationMs !== 2500n ||
    onePass.get(keyOf({ courseId: "CO-B", dayUTC: "2025-06-15" }))
      ?.eventCount !== 2n) {
  throw new Error("Kết quả nhóm sai");
}

console.log(canonicalOutput(partitioned));
```

Kết quả được sắp **sau** khi tổng hợp để có đầu ra ổn định. JavaScript `Map` lưu thứ tự chèn, nhưng thứ tự các sự kiện, các batch và shard có thể thay đổi khi chạy song song; **không dùng thứ tự chèn như thứ tự nghiệp vụ**. Ví dụ ID chỉ chứa ASCII nên so chuỗi theo `<` là xác định cho khóa minh họa; nếu nhóm theo văn bản Unicode người dùng nhập, cần quy tắc collation/normalization có phiên bản.

JSON không mã hóa `bigint` trực tiếp, nên `canonicalOutput` chuyển `eventCount` và `totalDurationMs` thành **chuỗi thập phân**. Khi API trả kết quả, bên nhận phải biết schema/đơn vị của hai trường này.

## 13. Từ ví dụ in-memory đến pipeline thực sự có giới hạn RAM

Đối với tệp NDJSON vài trăm GB, ta không thể gọi `input = allEvents.map(decodeEvent)`. Một pipeline theo lô thực tế có thể:

```mermaid
flowchart TD
    A["Byte stream / nguồn có snapshot"] --> B["Framing + validate + limit record"]
    B --> C["Batch tối đa B bản ghi"]
    C --> D["Partial GROUP BY theo khóa"]
    D --> E["Hash key vào P partition tạm"]
    E --> F["Đọc lại từng partition"]
    F --> G["Merge accumulator / spill tiếp"]
    G --> H["Đối soát và công bố"]
```

Đây là **thiết kế external hash aggregation**, không phải code sản xuất đầy đủ. Các bước:

1. **Đọc streaming:** giới hạn `maxRecordBytes`, xử lý byte UTF-8 và ranh giới NDJSON đúng cách. `readStream` không bảo đảm một chunk chứa đúng một dòng.
2. **Validate:** kiểm tra ID, timestamp, số nguyên, đơn vị và schema trước khi nhóm; áp dụng chính sách lỗi rõ ràng.
3. **Gom tối đa B bản ghi:** tạo local partial `(groupKey, count, sum)`. Một batch có thể chứa nhiều lần xuất hiện của cùng key.
4. **Phân vùng partial:** hash **key nhóm canonical**, ghi từng summary vào một trong `P` tệp/bucket tạm. Chờ writer theo backpressure; không tạo vô hạn promise ghi.
5. **Giải phóng batch:** sau khi kết quả partial được ghi theo chính sách xác nhận, bỏ tham chiếu tới input rows và local map.
6. **Duyệt từng bucket:** với mỗi bucket, đọc partial, merge những partial cùng key, xuất kết quả hoặc spill tiếp.
7. **Kiểm tra:** tổng count toàn bộ summary phải bằng số bản ghi đã chấp nhận, tổng thời lượng phải phù hợp và số lỗi/loại bỏ phải được công bố.
8. **Commit:** chỉ công bố output sau khi tất cả bucket hoàn tất, đối soát pass và metadata version được ghi đầy đủ.

**Điểm sống còn:** không thể cam kết giới hạn bộ nhớ chỉ bằng việc có `P` bucket. Nếu một bucket chứa quá nhiều khóa phân biệt để giữ map trong RAM, phải **partition lại có kiểm soát**, **external sort theo key**, hoặc dùng một cơ chế lưu trữ/index hỗ trợ upsert theo khóa. Nếu một key quá nóng, nó có thể chiếm phần lớn thời gian dù accumulator của chính key đó chỉ là một object.

### Bộ nhớ đỉnh phụ thuộc vào những gì?

```text
memoryPeak ≈ readerBuffers + maxRecordBytes
           + maxInFlightBatches × localBatchMemory
           + activeBucketAccumulator
           + writerBuffers + runtimeOverhead
```

Trong mô hình này, `activeBucketAccumulator` **phải có ngân sách hoặc chiến lược spill**; nếu không có, RAM vẫn có thể tăng theo số group trong một bucket. Chi phí object sau khi parse có thể lớn hơn số byte wire, nên cần đo heap thực tế, không chỉ tính kích thước tệp.

## 14. External sort/merge và phân vùng lại khi dữ liệu lệch

Một giải pháp khác là **sắp dữ liệu thành các run nhỏ** rồi trộn:

1. Đọc lượng partial summary vừa với RAM.
2. Sắp theo `groupKey`, gộp các key trùng ngay trong run và ghi run đã sắp ra đĩa.
3. Lặp lại tới khi hết nguồn.
4. Dùng **k-way merge** trên những run đã sắp, giữ một đầu đọc mỗi run (hoặc merge nhiều lượt với giới hạn số file handle).
5. Khi các bản ghi cùng key đi qua, cộng accumulator rồi xuất một summary duy nhất.

External sort thường đổi thêm I/O và dung lượng tệp tạm lấy khả năng xử lý **số nhóm rất lớn** mà không giữ toàn bộ chúng trong RAM. Việc sắp xếp phải sử dụng cùng mã hóa khóa/collation như bước nhóm.

### Dữ liệu lệch và hot key

Giả sử 80% sự kiện thuộc `CO-A` trong một ngày, trong khi những khóa khác rất thưa. Hash theo `(courseId, dayUTC)` sẽ đưa **tất cả** sự kiện `CO-A` ngày đó tới cùng một reducer. Một shard có thể trở thành nút thắt CPU/I/O, dù những shard khác nhàn rỗi.

Giảm skew có thể làm bằng:

- **Local combining trước shuffle:** 1 triệu sự kiện của cùng nhóm trong một batch thành **một partial**. Giảm đáng kể lưu lượng mạng/I/O.
- **Salting hot key ở giai đoạn đầu:** tạm chia khóa nóng thành `(groupKey, salt)`, tổng hợp song song, rồi **gộp lần cuối** về `groupKey` gốc. Không công bố salt như một nhóm nghiệp vụ.
- **Chia nguồn theo vùng liên tiếp/batch:** cân bằng chi phí parse và biến đổi trước khi tới reducer.
- **Partition thích ứng hoặc external merge:** khi một bucket quá lớn, không tiếp tục cấp phát một bảng băm không giới hạn.
- **Giới hạn concurrency và queue:** tránh producer gây bùng bộ nhớ khi một reducer chậm.

Không được áp dụng salting cho một phép tính có trạng thái phụ thuộc thứ tự mà chưa chứng minh phép gộp tương đương. Với `SUM`/`COUNT` nguyên chính xác, partial merge đơn giản; với phép lấy “bản ghi cuối theo thời gian”, phải giữ timestamp, quy tắc hòa và thứ tự nghiệp vụ.

## 15. Partition pruning và bố trí dữ liệu cho truy vấn

Một mục tiêu khác của partitioning là **không phải đọc những phần không liên quan**. Giả sử dữ liệu trên đĩa được phân vùng theo tháng:

```text
events/
  month=2025-05/part-000.parquet
  month=2025-06/part-000.parquet
  month=2025-06/part-001.parquet
  month=2025-07/part-000.parquet
```

Nếu truy vấn chỉ cần tháng 6 và công cụ biết rằng partition metadata chính xác, có thể chỉ đọc tệp thuộc `month=2025-06`. Đây là **partition pruning**. Nó giảm lượng dữ liệu I/O phải xem xét, khác với **predicate pushdown** ở mức row group/column statistics hoặc bộ lọc ở engine.

| Kỹ thuật | Giảm chi phí nào? | Điều kiện |
| --- | --- | --- |
| Partition pruning | Bỏ qua toàn bộ partition/file ngoài phạm vi | Predicate tương thích partition key, metadata đúng |
| Predicate pushdown | Lọc gần nguồn, đôi khi bỏ qua row group/page | Engine/định dạng/loại predicate hỗ trợ |
| Column pruning | Không đọc các cột không dùng | Định dạng cột và query planner tận dụng projection |
| Index lookup | Tìm phạm vi/key phù hợp nhanh | Index được duy trì, chọn lọc tốt |
| Partial aggregation | Giảm số bản ghi phải shuffle | Phép tổng hợp hỗ trợ merge |
| Materialized view | Không phải tính lại tổng từ toàn bộ dữ liệu | Có chính sách cập nhật, version, độ mới |

**Đổi khóa partition để phù hợp một truy vấn có thể làm hại truy vấn khác.** Ví dụ, partition theo từng `courseId` khi có hàng triệu khóa tạo rất nhiều thư mục/tệp nhỏ, làm tăng metadata, thời gian listing, file handle và overhead lập lịch. Một cách thường tốt hơn là partition theo tháng **và bucket hash** với số bucket vừa phải, sau đó dùng index/metadata thích hợp cho truy vấn theo khóa.

## 16. Đừng tạo quá nhiều partition hoặc quá nhiều file nhỏ

Khi ghi dữ liệu theo ngày, khóa học và một trăm bucket, số đường phân vùng tiềm năng có thể lớn:

```text
365 ngày × 10.000 khóa học × 100 bucket
= 365.000.000 tổ hợp phân vùng tiềm năng
```

Không nhất thiết mọi tổ hợp đều có dữ liệu, nhưng nếu tạo file cho mỗi tổ hợp có dữ liệu thưa, hệ thống phải quản lý rất nhiều **small files**. Mỗi file có overhead metadata, mở/đóng, scheduling và đọc header/footer. Với object storage, số thao tác listing/GET và độ trễ cũng có thể trở thành chi phí đáng kể.

Một số nguyên tắc thiết kế:

- Partition theo **trường có khả năng prune rõ**, ví dụ tháng hoặc ngày khi truy vấn chủ yếu theo thời gian.
- Chọn số bucket hash theo tải thực tế, **không** lấy cardinality của khóa làm số partition vật lý.
- Dùng **compaction** gom nhiều file nhỏ thành file có kích thước hợp lý, đồng thời giữ đúng schema/snapshot và tránh ghi trùng.
- Có chính sách **retention** và xóa partition cũ khi được phép, thay vì xóa từng hàng trong file bất biến nếu không cần thiết.
- Đặt ngân sách cho metadata, số file handle, số file tạm và dung lượng scratch disk.

**Không có kích thước file lý tưởng cho mọi workload.** Hệ thống và thiết bị lưu trữ khác nhau về throughput, latency, giới hạn metadata và tính chất truy vấn. Quyết định dựa trên phép đo end-to-end.

## 17. Thay đổi số partition và phiên bản quy tắc định tuyến

Với chiến lược `partition = hash(key) % P`, thay `P = 16` thành `P = 32` sẽ **đổi vị trí của nhiều khóa**. Thay hàm hash, encoding của khóa hoặc quy tắc Unicode cũng có thể đổi partition dù tên group vẫn giống nhau. Vì vậy, metadata nên ghi rõ:

```text
partitionSchemeVersion
hashAlgorithm + encodingVersion
numberOfPartitions
groupKeyDefinition + collation/timezone
sourceSnapshotId / sourceRevision
schemaVersion
```

Khi chuyển từ 16 sang 32 bucket, cần **rehash/repartition** dữ liệu hoặc có bộ định tuyến biết xử lý đồng thời cả hai cách bố trí. Không thể bắt reader mới chỉ tìm 32 bucket trong dữ liệu cũ được hash theo 16 bucket rồi coi kết quả thiếu là “không có nhóm”.

**Consistent hashing** hoặc một bảng định tuyến shard có thể giúp giảm lượng dữ liệu phải di chuyển khi thêm node trong một số thiết kế. Nhưng đó không thay thế migration, kiểm tra idempotency và metadata: nếu partition rule đổi, hệ thống vẫn phải xử lý khóa đang ở vị trí cũ trong giai đoạn chuyển tiếp.

Hàm FNV-1a trong ví dụ **không bảo đảm chống khóa do người dùng cố tình tạo để dồn vào một bucket**. Với nguồn đối kháng, phải có giới hạn đầu vào, theo dõi skew và cân nhắc thuật toán phân phối hoặc hash keyed phù hợp yêu cầu bảo mật.

## 18. Dữ liệu đến muộn, incremental aggregation và kết quả đã công bố

Tổng hợp theo ngày đặt ra một câu hỏi về **thời gian sự kiện** và **thời gian hệ thống nhận dữ liệu**. Ví dụ sự kiện xảy ra lúc 23:59 UTC ngày 15 nhưng đến sau 00:10 ngày 16 vẫn thuộc nhóm **ngày 15**, nếu hợp đồng dùng event time.

Ba cách công bố:

1. **Batch cuối kỳ:** đợi đến khi tập nguồn/snapshot được đóng rồi tính tổng cuối. Dễ kiểm tra nhưng độ trễ cao.
2. **Incremental view:** cập nhật summary khi sự kiện đến. Nhanh nhưng cần xử lý dữ liệu đến muộn, retry và phiên bản của kết quả.
3. **Window với watermark:** có chính sách độ trễ cho phép, công bố kết quả tạm hoặc cuối và xử lý late events theo quy tắc đã công bố.

Nếu một bản ghi ngày 15 đến muộn sau khi dashboard đã công bố “tổng ngày 15”, hệ thống phải quyết định **sửa lại tổng**, **đánh dấu điều chỉnh**, **quarantine** hay chỉ chấp nhận theo một SLA đóng sổ. Không được im lặng tính sự kiện đó vào ngày 16 vì nó đến trong ngày 16.

### Gộp gia tăng có tính idempotent

Nếu một worker xử lý lại partial `(key, count=5, sum=9000)` sau timeout, phép:

```text
UPDATE totals SET count = count + 5, sum = sum + 9000
```

có thể cộng **hai lần** nếu lần đầu đã commit nhưng worker không nhận được ACK. Muốn exactly-once effect, cần cơ chế đích xác nhận mỗi `(jobId, sourceRevision, partitionId, batchSequence)` đã áp dụng hoặc một giao thức transaction/upsert phù hợp.

Một **partial result** phải có danh tính và nguồn cố định. Bản ghi thiếu `eventId`/chính sách dedup rõ sẽ khó kiểm soát trùng khi chuyển đổi từ at-least-once delivery sang tổng có ý nghĩa chính xác.

## 19. SoA, ECS, SIMD và dữ liệu tổng hợp theo cột

Sau khi validate dữ liệu, một batch có thể được lưu theo **cột (SoA)** thay vì mảng object:

```text
courseIdIndex[] : Uint32Array   // mã từ dictionary
dayIndex[]      : Uint32Array   // ngày UTC đã mã hóa
durationMs[]    : BigInt64Array // số nguyên đã kiểm tra miền
validityMask[]  : bitmap        // nếu schema cho phép missing/null
```

Những cột có cùng chỉ số phải thuộc **cùng sự kiện**. Nếu dictionary hóa `courseId`, phải có bảng ánh xạ `courseId ↔ index` gắn với **phiên bản/snapshot**; không được lấy index của dictionary A để hiểu dữ liệu dictionary B.

Điểm mạnh:

- Bỏ qua các cột không dùng cho phép tổng, như tên hiển thị hoặc metadata sự kiện.
- Quét các cột số liên tiếp giúp cache/prefetch thuận lợi; có thể nhóm theo **một cột key đã mã hóa**.
- Nhiều tác vụ có thể xử lý batch riêng, tạo partial trước khi đưa đến reducer.
- Trong ECS, system có thể duyệt các cột component nằm cùng hàng của một archetype/chunk.

Nhưng phải giữ hợp đồng:

- `BigInt64Array` lưu phần tử signed 64 bit; tổng của hàng triệu giá trị có thể vượt 64 bit, nên accumulator cần `bigint` hoặc kiểu đủ rộng và chính sách tràn rõ.
- SIMD trên typed array **không tự được bảo đảm**; kiểu dữ liệu và runtime/compiler quyết định. Không ép một tổng chính xác sang `Float32Array` chỉ để có nhiều lane hơn.
- Nếu group key cần hash/string lookup, chi phí tra khóa và truy cập ngẫu nhiên có thể chi phối, dù phép cộng số đã vector hóa.
- Nếu trong ECS có **swap-remove**, dense index có thể thay đổi. Không được ghép các cột từ hai component store khác thứ tự chỉ vì đều có index `i`.
- Cần giới hạn mutable state của worker và thời điểm công bố summary; hai worker cùng ghi một `Map` hay counter không đồng bộ vẫn có thể có data race, bất kể layout.

Với workload ít khóa, có thể dùng **mảng accumulator được index trực tiếp theo dictionary ID** thay vì hash map để giảm overhead; nhưng phải kiểm tra số ID và mật độ sử dụng. Với miền ID lớn/thưa, cấp một mảng theo giá trị ID tối đa có thể lãng phí hơn bảng băm.

## 20. Benchmark và kiểm thử: đo toàn bộ truy vấn

Không đánh giá một kế hoạch tổng hợp chỉ bằng thời gian cập nhật một `Map` với dữ liệu đã nằm trong RAM. Một pipeline thực tế còn có đọc file, parse, validate, tìm khóa, chia partition, shuffle, spill, merge, sort output và ghi kết quả.

| Chỉ số | Câu hỏi |
| --- | --- |
| **Throughput** (rows/s, MB/s) | Bao nhiêu dòng có ích được xử lý mỗi giây? |
| **End-to-end latency** | Bao lâu từ khi đọc nguồn đến khi kết quả được commit? |
| **Peak heap/RSS** | Bộ nhớ đỉnh có tăng theo số dòng hay số group? |
| **Number of groups** | Cardinality `U` và phân bố số dòng/group như thế nào? |
| **Partition skew** | Partition lớn nhất so với trung bình chênh bao nhiêu lần? |
| **Shuffle/spill bytes** | Có bao nhiêu byte partial/file tạm được ghi/đọc? |
| **Input/partition pruning** | Bao nhiêu phần trăm file/row group được bỏ qua? |
| **GC/allocations** | Việc tạo key/accumulator có gây áp lực GC? |
| **CPU và I/O** | Nút thắt do parse, hash, sort, disk, network hay reduction? |
| **Correctness** | Count/sum, số nhóm, thứ tự và thống kê lỗi có khớp baseline? |

### Ma trận thí nghiệm

| Workload | Cách nhóm cần so | Điều đáng quan sát |
| --- | --- | --- |
| 10 triệu dòng, 20 nhóm | Hash vs partial+merge | Overhead chia partition có đáng không? |
| 10 triệu dòng, 8 triệu nhóm | Hash vs external sort | RAM tăng thế nào theo `U`? |
| 80% dòng cùng một khóa | Hash partition, local combine, salted partial | Hot shard được giảm tải không? |
| Truy vấn một ngày trong kho một năm | Toàn kho vs time partition/pruning | I/O tiết kiệm và chi phí metadata |
| Truy vấn tháng theo `courseId` | Time partitions rồi merge theo course | Chi phí hợp partial qua ngày |
| Sự kiện đến muộn/retry | Incremental view có idempotency | Có cộng trùng hoặc sai ngày không? |

**Kiểm thử giá trị** nên bao gồm tập rỗng, một khóa, nhiều khóa, khóa chứa số 0 đầu, tổng vượt miền `number` an toàn, bản ghi trùng, ngày UTC sát nửa đêm, batch cuối ngắn, `P=1`, `P>U`, số lượng nhóm lớn và toàn bộ một khóa nóng.

**Kiểm thử tính chất** có thể tạo sự kiện hợp lệ ngẫu nhiên rồi so:

```text
groupRows(allEvents)
    ==
mergeGroups(
    groupRows(batch1),
    groupRows(batch2),
    ...
)
```

với cùng định nghĩa khóa, cùng phép tính và **một bước chuẩn hóa thứ tự đầu ra**. Ngoài ra, hoán vị thứ tự sự kiện đầu vào không được đổi kết quả đếm/tổng nguyên chính xác (khi không có quy tắc “lấy bản ghi đầu/giữ bản ghi cuối”).

### Bài toán quyền sở hữu và đồng thời

Một worker có thể giữ và sửa **`Map` local** trong pha tính. Nếu muốn thực thi song song, không cho nhiều worker sửa cùng map thông thường mà không có hợp đồng đồng bộ. Thiết kế rõ ràng hơn:

```text
Worker i: đọc partition/batch của mình → partial summary bất biến
Reducer : nhận các partial theo key → merge tại một chủ sở hữu
Commit  : công bố output sau khi kiểm tra phiên bản và trạng thái job
```

Nếu mỗi worker giữ một map rất lớn, tổng memory vẫn bằng số worker nhân với phần state của từng worker; song song hóa **không tự giải quyết** bài toán cardinality lớn.

## 21. Những sai lầm thường gặp

1. **Nhầm group key với partition key:** chia dữ liệu theo ngày không tự giải quyết tổng theo khóa học cả năm.
2. **Chọn khóa nhóm không có hợp đồng timezone:** một instant có thể thuộc các ngày khác nhau theo UTC và múi giờ địa phương.
3. **Dùng `Map<object,...>` với object khóa mới mỗi dòng:** object so theo identity, cùng nội dung vẫn thành nhóm khác.
4. **Nối khóa ghép không có encoding rõ:** `("AB","C")` và `("A","BC")` có thể bị nhập nhầm.
5. **Cho rằng batch size nhỏ ⇒ bộ nhớ nhóm hữu hạn:** map vẫn tăng theo số khóa phân biệt.
6. **Cho rằng hash partition tự bảo đảm cân tải:** hot key hoặc phân bố lệch có thể làm một reducer nghẽn.
7. **Cho rằng `P` bucket ⇒ mỗi bucket chắc chắn vừa RAM:** phân bố khó đoán; phải có spill/repartition.
8. **Chỉ cộng trung bình các batch:** sai nếu số dòng mỗi batch khác nhau; giữ `(sum,count)`.
9. **Đổi `bigint` thành `number` để lưu JSON:** có thể làm mất chính xác; cần wire schema rõ.
10. **Không phân biệt missing, null và 0:** `COUNT(*)`, `COUNT(col)` và `SUM` có ngữ nghĩa khác nhau.
11. **Dựa vào thứ tự bảng băm để xuất API:** kết quả không có thứ tự bảo đảm nếu không sort.
12. **Tính dedup theo eventId sau khi đã partition theo key khác:** sự kiện trùng có thể nằm ở nhiều bucket.
13. **Retry partial bằng phép cộng không idempotent:** có thể cộng đôi khi ACK mất.
14. **Chia một group nóng sang nhiều salt mà quên merge lần cuối:** thay đổi kết quả nghiệp vụ.
15. **Partition theo từng ID có cardinality cao:** tạo rất nhiều small files/metadata.
16. **Đổi hash/P mà không version hóa định tuyến:** query có thể không đọc đúng partition cũ.
17. **Tưởng partition pruning luôn xảy ra:** filter không dùng đúng partition key hoặc metadata sai vẫn phải quét.
18. **Tổng theo event time nhưng nhóm theo thời gian nhận:** late events đi nhầm ngày.
19. **Đưa việc tính hash/parse JSON vào vòng SIMD nóng mà không profile:** parse/tra key có thể là nút thắt lớn hơn phép cộng.
20. **Ghép cột ECS khác thứ tự dense bằng cùng index:** nhanh nhưng sai entity.
21. **Chỉ benchmark phép cộng mà bỏ shuffle/spill/commit:** không phản ánh chi phí của truy vấn thực.

## 22. Bài tập vận dụng

Một nền tảng giáo dục ghi nhận **120 triệu sự kiện học tập mỗi ngày** từ nhiều khu vực. Sự kiện có `eventId`, `courseId`, `studentId`, `occurredAt`, `eventType`, `durationMs`. Hệ thống cần hai báo cáo:

- **Báo cáo A:** tổng thời lượng và số sự kiện theo `(courseId, dayUTC)`.
- **Báo cáo B:** số người học **duy nhất** theo khóa học mỗi tháng.

Dữ liệu lưu trên object storage, có các batch job đọc/ghi và một dashboard incremental gần thời gian thực. Một khóa học phổ biến có thể chiếm **75%** sự kiện trong một giờ; nguồn có retry và có sự kiện đến muộn.

Hãy thực hiện:

1. Viết **hợp đồng** cho `eventId`, `courseId`, `studentId`, UTC day, thời lượng, tính hợp lệ của `null` và định nghĩa sự kiện trùng. Giải thích vì sao hai báo cáo dùng những khóa và trạng thái khác nhau.
2. Với báo cáo A, viết SQL `GROUP BY` có `WHERE` theo khoảng ngày và `ORDER BY` theo ngày/khóa; nếu chỉ cần nhóm có từ 100 dòng trở lên, thêm `HAVING`.
3. So sánh hash aggregation và streaming aggregation trên nguồn đã sắp. Dự đoán bộ nhớ theo `N` và `U`, không dùng batch size làm đại diện cho cardinality.
4. Thiết kế hash partition cho A bằng khóa ghép canonical. Chỉ ra điều kiện để mọi partial của cùng nhóm luôn tới một reducer.
5. Đề xuất **time partition + hash bucket** cho object storage. Giải thích cách truy vấn một ngày prune file và vì sao một truy vấn cả tháng theo course vẫn phải merge qua ngày.
6. Khi khóa học nóng chiếm 75%, hãy áp dụng local combine hoặc salting giai đoạn đầu và mô tả bước merge lần cuối. Nêu rủi ro đối với các phép tính không kết hợp.
7. Với báo cáo B, giải thích tại sao `COUNT(*)` không tương đương **số studentId duy nhất**, và vì sao `Map<studentId,...>` hoặc `Set` có thể vượt RAM. Đề xuất external sort/partition hoặc sketch gần đúng nếu nghiệp vụ chấp nhận sai số.
8. Thiết kế backpressure, giới hạn `maxRecordBytes`, `maxBatchRows`, `maxInFlightBatches`, `maxBucketMemory` và chính sách spill. Mô tả phải làm gì nếu một partition vẫn vượt giới hạn.
9. Đề xuất checkpoint `(jobId, sourceRevision, partitionId, batchSequence)`, chiến lược ghi tạm và commit idempotent để retry không cộng đôi.
10. Đặt chính sách cho **late event** thuộc ngày đã công bố: cập nhật phiên bản summary, điều chỉnh hay quarantine? Chọn một cách và giải thích dữ liệu dashboard hiển thị.
11. Thiết kế cột `courseIdIndex`, `dayIndex`, `durationMs`, `studentIdIndex` cùng dictionary/validity mask; xác định yêu cầu ánh xạ cùng hàng và quyền sở hữu worker. Cân nhắc ECS/SoA/SIMD.
12. Lập ma trận benchmark thay đổi số khóa phân biệt, tỷ lệ hot key, số bucket và kích thước tệp; đo CPU, I/O, peak memory, spill bytes, số file nhỏ, latency và **độ đúng** của kết quả.

**Tự kiểm tra:** với 120 triệu dòng nhưng chỉ 10 nhóm, trạng thái `GROUP BY` có thể rất nhỏ; với 12 triệu nhóm, một map không giới hạn có thể vượt RAM dù mỗi batch chỉ 1.000 dòng. Ngược lại, hash partition ra 100 bucket không tự đảm bảo mỗi bucket vừa bộ nhớ. Hãy phân biệt **tổng số bản ghi `N`**, **số nhóm phân biệt `U`**, **số partition `P`** và **số batch đang xử lý**, rồi đặt ngân sách cho từng thành phần.

**Ghi nhớ:** tổng hợp theo nhóm là một **hợp đồng về khóa và phép reduction**; phân vùng dữ liệu là một **chiến lược bố trí và định tuyến** để thực hiện hợp đồng đó hiệu quả. Cùng khóa phải được gộp đúng chỗ, partial phải có phép merge đúng, và bộ nhớ phải được giới hạn theo **số nhóm**, không chỉ theo batch. Chọn hash, range/time, external sort hoặc hybrid dựa trên truy vấn và phân bố dữ liệu; kiểm soát skew, duplicate, late events và phiên bản partition. Chỉ sau khi tính đúng, có khả năng phục hồi và bộ nhớ được kiểm soát, mới tối ưu locality, SoA, ECS hoặc SIMD theo phép đo của toàn pipeline.
