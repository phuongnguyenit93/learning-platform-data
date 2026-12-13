# Phân tách bước nạp, chuyển đổi, tính toán và ghi kết quả

## 1. Một batch không chỉ là một vòng lặp lớn

Trong **Data Oriented Programming (DOP)**, dữ liệu nên được biểu diễn bằng hợp đồng rõ ràng, trạng thái biến đổi được giới hạn và phép xử lý được tách khỏi nơi lưu trữ. Khi có hàng trăm nghìn hoặc hàng triệu bản ghi, cùng tư duy đó có thể áp dụng cho **batch processing (xử lý theo lô)**: chia một công việc lớn thành những nhóm dữ liệu có kích thước kiểm soát được, rồi xử lý qua các giai đoạn có trách nhiệm riêng.

Một thiết kế dễ gặp là hàm vừa mở kết nối, vừa đọc dữ liệu, sửa các object, tính điểm, ghi database và gửi thông báo. Mọi việc nằm trong một vòng lặp nên khó xác định lỗi xảy ra ở đâu, bước nào có thể chạy lại, điều kiện nào bảo đảm tính đúng và mức sử dụng bộ nhớ thực tế.

Thay vì vậy, hãy tách thành bốn giai đoạn:

1. **Nạp (load):** lấy dữ liệu từ nguồn theo ranh giới snapshot, cursor, trang hoặc batch.
2. **Chuyển đổi (transform):** xác thực, chuẩn hóa và đưa dữ liệu vào mô hình nội bộ có hợp đồng rõ.
3. **Tính toán (compute):** áp dụng quy tắc nghiệp vụ trên dữ liệu đã chuẩn hóa, ưu tiên hàm thuần khi phù hợp.
4. **Ghi kết quả (write):** lưu kết quả, bảo vệ tính nguyên tử, xử lý ghi lại và cập nhật checkpoint.

Mục tiêu của việc tách này **không phải tạo bốn service hoặc bốn lần cấp phát bắt buộc**. Mục tiêu là phân biệt bốn trách nhiệm để dễ kiểm thử và quan sát; khi có bằng chứng hiệu năng, ta có thể gộp các vòng lặp bên trong một kernel mà vẫn giữ ranh giới ngữ nghĩa.

### Sau bài học, bạn có thể

- Thiết kế một luồng batch có dữ liệu đầu vào/đầu ra rõ cho từng bước.
- Quy định snapshot, thứ tự đọc, cursor và kích thước lô mà không bỏ sót bản ghi.
- Tách validation/normalization khỏi công thức tính.
- Ghi kết quả theo cách có thể retry và phục hồi sau crash.
- Kiểm soát bộ nhớ, backpressure, số worker, thứ tự xử lý và hành vi khi batch lỗi.
- Đo riêng chi phí đọc, chuyển đổi, tính toán, ghi và thời gian end-to-end.

Ví dụ xuyên suốt là **tính projection tiến độ học viên** từ dữ liệu nguồn: với từng học viên trong một khóa học, ta có số bài đã hoàn thành, tổng số bài và phiên bản nguồn; kết quả là tỷ lệ hoàn thành cùng trạng thái `not-started`, `in-progress` hoặc `completed`. Đây là phép tính đủ cụ thể để làm rõ bốn giai đoạn mà không trộn logic tiền bạc, email hoặc tài nguyên bên ngoài vào ví dụ chính.

## 2. Luồng dữ liệu và ranh giới trách nhiệm

~~~text
                 SOURCE / IMMUTABLE SNAPSHOT
                  (snapshotId, sequence)
                             |
                             v
      +------------------ LOAD -------------------+
      | Đọc trang, điều khiển cursor, I/O, timeout |
      +-------------------------------------------+
                             |
                       Raw rows + metadata
                             |
                             v
      +--------------- TRANSFORM -----------------+
      | Validate schema, chuẩn hóa ID và đơn vị,   |
      | từ chối hoặc phân loại dữ liệu không hợp lệ|
      +-------------------------------------------+
                             |
                         Typed facts
                             |
                             v
      +----------------- COMPUTE -----------------+
      | Quy tắc nghiệp vụ thuần, projection,       |
      | aggregation hoặc vector/batch kernel       |
      +-------------------------------------------+
                             |
                    Result rows / changes
                             |
                             v
      +------------------ WRITE ------------------+
      | Transaction, upsert/CAS, checkpoint,       |
      | outbox nếu có tác dụng phụ sang hệ khác     |
      +-------------------------------------------+
                             |
                       COMMIT DURABLE
                             |
                    Next cursor / next batch
~~~

### Bảng hợp đồng cho bốn bước

| Giai đoạn | Đầu vào | Đầu ra | Tác dụng phụ | Khi lỗi |
|---|---|---|---|---|
| Load | Snapshot ID, cursor, giới hạn trang | Các hàng thô và vị trí tiếp tục | Đọc database/file/network | Retry có giới hạn; không tự nâng checkpoint |
| Transform | Hàng thô | Facts đã kiểm tra | Lý tưởng là không có | Từ chối, ghi nhận lỗi hoặc quarantine theo chính sách |
| Compute | Facts hợp lệ, tham số tính toán | Kết quả/phép biến đổi | Lý tưởng là không có | Dừng, báo lỗi quy tắc hoặc hoàn trả kết quả lỗi có kiểu |
| Write | Kết quả, checkpoint kỳ vọng | Commit xác nhận/metadata | Ghi database, outbox | Rollback hoặc phục hồi/retry có idempotency |

**Phân biệt rõ:** “không có tác dụng phụ” trong transform/compute là một mục tiêu thiết kế. Nếu cần đọc bảng tỷ giá, cấu hình tính toán hoặc thời gian hiện tại, hãy nạp chúng thành **dữ liệu đầu vào có phiên bản** trước khi tính, thay vì để hàm tính tự đọc nguồn ẩn.

## 3. Chuẩn bị hợp đồng dữ liệu trước khi chia lô

Một batch chỉ đúng khi từng bản ghi có hình dạng, danh tính và quy tắc hợp lệ. Giả sử nguồn cung cấp:

~~~json
{
  "sequence": 18,
  "courseId": "course-42",
  "learnerId": "learner-7",
  "completedLessons": 6,
  "totalLessons": 8,
  "sourceVersion": 4
}
~~~

Trong ví dụ:

- `sequence` là số thứ tự tăng trong **một snapshot cố định**, dùng để phân trang và checkpoint, **không phải** ID nghiệp vụ.
- `courseId` và `learnerId` xác định khóa logic của projection: `(courseId, learnerId)`.
- `completedLessons` và `totalLessons` là số nguyên không âm, `completedLessons <= totalLessons`.
- `sourceVersion` là phiên bản của dữ liệu nguồn cho cặp khóa, dùng để tránh bản cũ ghi đè bản mới.
- Định dạng nguồn bảo đảm **mỗi cặp khóa xuất hiện tối đa một lần trong một snapshot**. Nếu không có bảo đảm đó, phải định nghĩa rõ cách hợp nhất nhiều bản ghi trước khi upsert.

Kết quả mong muốn:

~~~json
{
  "courseId": "course-42",
  "learnerId": "learner-7",
  "completedLessons": 6,
  "totalLessons": 8,
  "completionBps": 7500,
  "state": "in-progress",
  "sourceVersion": 4
}
~~~

`completionBps` là **basis points**, trong đó `10000` tương đương 100%. Dùng số nguyên cho tỷ lệ giúp API và phép so sánh rõ ràng hơn so với tự làm tròn số phần trăm ở nhiều nơi.

### 3.1. Những quyết định nghiệp vụ không được giấu trong code

| Câu hỏi | Quy ước của ví dụ | Nếu sản phẩm khác |
|---|---|---|
| Tổng số bài bằng 0? | `completionBps = 0` và `not-started` | Có thể chọn `not-applicable` hoặc `completed` nhưng phải công bố |
| Số bài hoàn thành lớn hơn tổng? | Lỗi dữ liệu | Không âm thầm chặn về 100% |
| Cùng học viên thuộc hai khóa? | Hai projection khác nhau | Khóa ghép phải chứa course |
| Tỷ lệ làm tròn? | Làm tròn đến basis point gần nhất | Phải giữ cùng quy tắc cho mọi lô |
| Bản ghi nguồn thay đổi khi job chạy? | Đọc một snapshot bất biến | Nếu không có snapshot, cần CDC/high-watermark và chiến lược nhất quán |
| Hàng lỗi thì sao? | Dừng lô, không advance checkpoint | Có thể quarantine và tiếp tục nếu nghiệp vụ cho phép |

Một mục tiêu quan trọng của DOP là biến các lựa chọn này thành **hợp đồng dữ liệu có thể kiểm thử**, không để hành vi phụ thuộc thứ tự chạy hoặc cách database trả hàng.

## 4. LOAD: nạp dữ liệu bằng snapshot, cursor và giới hạn lô

Load là nơi biết về file, database, phân trang, xác thực nguồn, mạng, timeout và retry. Nó không nên tự tính projection hoặc ghi kết quả nghiệp vụ.

### 4.1. Vì sao đọc toàn bộ một lần thường không tốt?

~~~text
SELECT tất cả 8 triệu hàng
       |
       v
Tạo 8 triệu object trong heap
       |
       v
Chuyển đổi và tính toán
       |
       v
Ghi tất cả kết quả
~~~

Cách này có thể tạo đỉnh bộ nhớ lớn, làm tăng áp lực GC, khó phục hồi khi lỗi ở cuối và buộc công việc phải hoàn tất trước khi giải phóng dữ liệu. Ngược lại, đọc theo trang giúp giữ working set và thời gian xử lý mỗi lô có giới hạn.

### 4.2. Offset pagination và keyset pagination

Offset pagination dùng `LIMIT :limit OFFSET :offset`. Nếu nguồn thay đổi hoặc có hàng được thêm/xóa trước offset, việc đọc nhiều trang có thể bỏ qua hoặc lặp hàng. Offset lớn cũng có thể khiến database phải duyệt/bỏ qua nhiều kết quả.

Keyset pagination dùng một khóa sắp xếp ổn định:

~~~sql
SELECT sequence, course_id, learner_id,
       completed_lessons, total_lessons, source_version
FROM progress_snapshot_row
WHERE snapshot_id = :snapshot_id
  AND sequence > :last_sequence
ORDER BY sequence ASC
LIMIT :batch_size;
~~~

Trong ví dụ này, `sequence` phải **duy nhất và tăng ổn định trong cùng snapshot**. Nếu thứ tự thực tế dùng `(updated_at, id)`, cursor phải chứa **cả hai trường** và phép so sánh phải cùng quy tắc với `ORDER BY`; chỉ lưu timestamp có thể làm bỏ sót các hàng trùng thời điểm.

### 4.3. Snapshot nhất quán mới là điều kiện quan trọng

Keyset pagination **không tự tạo snapshot**. Nếu các hàng nguồn bị sửa hoặc xóa giữa hai lần nạp, job có thể kết hợp dữ liệu ở nhiều thời điểm. Một vài phương án:

- Dựng một snapshot đầu vào bất biến và gán `snapshotId` cho tất cả trang.
- Dùng snapshot isolation/exported snapshot nếu database và vòng đời transaction hỗ trợ; cân nhắc chi phí transaction dài.
- Dùng log/CDC bất biến với watermark và quy tắc xử lý sự kiện.
- Dùng phiên bản nguồn và chính sách phát hiện thay đổi, rồi khởi động lại hoặc reconcile.

**Không được** chỉ ghi một timestamp lúc bắt đầu rồi giả định mọi lần `SELECT` sau đó thấy cùng một trạng thái nếu nguồn vẫn cập nhật. Cần cam kết thực sự từ hệ lưu trữ.

### 4.4. Load nên trả metadata rõ ràng

Một trang dữ liệu nên có, trực tiếp hoặc theo hợp đồng nguồn:

- `snapshotId`: định danh phiên chụp dữ liệu.
- `afterSequence`: cursor dùng để yêu cầu trang.
- Danh sách hàng, đã sắp theo `sequence`.
- `lastSequence` sau trang, tính từ hàng cuối.
- Giới hạn số hàng, byte hoặc thời gian đọc.

Nếu lỗi xảy ra, **chưa được advance checkpoint**. Cursor chỉ được xem là hoàn tất sau khi kết quả của trang đó đã được ghi bền vững.

## 5. TRANSFORM: đưa đầu vào về dạng chuẩn, không âm thầm “chữa lỗi”

Transform nhận dữ liệu thô và trả **facts có kiểu cùng bất biến**. Nó có thể chuyển định dạng ngày, chuẩn hóa đơn vị, kiểm tra ID, loại trường không dùng hoặc tạo các cột liên tục từ object.

~~~text
RawRow (unknown)
     |
     +-- kiểm tra hình dạng object
     +-- kiểm tra ID và phạm vi
     +-- kiểm tra số đếm và phiên bản
     +-- chuyển đơn vị/định dạng nếu được quy định
     |
     v
ProgressFacts (validated, immutable-by-contract)
~~~

### 5.1. Validation khác normalization

**Validation** trả lời “giá trị này có thỏa hợp đồng không?”. **Normalization** chuyển các cách biểu diễn được chấp nhận về cùng một dạng chuẩn.

Ví dụ:

- Parse chuỗi ISO 8601 có timezone thành timestamp nếu schema cho phép.
- Chuyển số tiền từ một đơn vị đã công bố sang đơn vị nguyên (cents), có quy tắc làm tròn.
- Chuẩn hóa mã trạng thái của hệ thống ngoài sang một union có kiểu.
- Giữ nguyên `learnerId` đã được phát hành; không tự lower-case/trim ID nếu điều đó có thể gây va chạm.

Đừng tự sửa `completedLessons=12`, `totalLessons=10` thành 10 nếu hợp đồng coi đó là lỗi. Việc che giấu lỗi nguồn làm kết quả trông hợp lệ nhưng sai sự thật.

### 5.2. Phân loại hàng lỗi

| Loại lỗi | Ví dụ | Quyết định nên mô tả |
|---|---|---|
| Hình dạng sai | Thiếu `learnerId`, counter là chuỗi | Từ chối hoặc quarantine |
| Vi phạm invariant | `completedLessons > totalLessons` | Không tính projection giả |
| Ngoài phạm vi | `courseId` không thuộc tenant được phép | Từ chối và kiểm tra quyền |
| Lỗi tạm thời do phụ thuộc | Không tải được bảng quy tắc phiên bản | Retry cả bước phụ thuộc, không sửa facts tùy ý |
| Dữ liệu trùng theo khóa | Hai bản trong snapshot cùng `(courseId, learnerId)` | Báo lỗi hoặc hợp nhất bằng quy tắc đã công bố |

Với batch cần độ chính xác cao, lựa chọn an toàn mặc định là **dừng trang lỗi, ghi nhận lý do và không checkpoint**. Nếu được phép bỏ qua hàng sai, cần một quarantine được ghi bền vững cùng ranh giới checkpoint, nếu không việc “đã xử lý” có thể khiến hàng lỗi biến mất khỏi khả năng sửa và chạy lại.

## 6. COMPUTE: giữ công thức nghiệp vụ độc lập I/O

Compute nên làm việc trên facts đã chuẩn hóa. Trong ví dụ tiến độ, đầu vào là hai số đếm hợp lệ, đầu ra là basis points và trạng thái.

### Tính toán thuần có lợi gì?

- Cùng đầu vào và phiên bản quy tắc cho cùng kết quả.
- Không cần database/network để test.
- Có thể chạy song song trên các hàng **độc lập**.
- Có thể thay cách bố trí dữ liệu (AoS, SoA, typed arrays) mà không đổi hợp đồng.
- Không phải suy luận về retry khi hàm chỉ trả một giá trị.

### 6.1. Khi kết quả phụ thuộc toàn bộ tập

Không phải phép tính nào cũng độc lập theo từng hàng. Ví dụ tính trung bình điểm **cả khóa học**, top 10 toàn cục, percentile hoặc distinct count có thể cần thông tin của nhiều trang.

Nếu chỉ tính trung bình riêng từng batch rồi lấy trung bình của các trung bình, kết quả có thể sai khi kích thước lô khác nhau:

~~~text
Batch A: [10, 20]          mean = 15, count = 2
Batch B: [100]             mean = 100, count = 1

Sai: (15 + 100) / 2 = 57.5
Đúng: (10 + 20 + 100) / 3 = 43.333...
~~~

Với phép trung bình, hãy giữ cặp `(sum, count)` và hợp nhất:

\[
(\mathrm{sum}_1,\mathrm{count}_1)
\oplus
(\mathrm{sum}_2,\mathrm{count}_2)
=
(\mathrm{sum}_1+\mathrm{sum}_2,\mathrm{count}_1+\mathrm{count}_2)
\]

Sau khi đã xử lý hết nguồn, mới tính `mean = sum/count`. Phép hợp nhất này có tính kết hợp về mặt toán học; với floating-point thực tế, thứ tự cộng có thể gây sai số khác nhau, nên cần quy tắc độ chính xác.

**Phân loại phép tính trước khi chạy parallel:** map độc lập từng hàng, filter, reduction có thể hợp nhất, phép đòi thứ tự, phép cần cửa sổ (window), hoặc phép có phụ thuộc giữa nhiều hàng.

## 7. WRITE: ghi bền vững, có điều kiện và có thể phục hồi

Write không chỉ là gọi `INSERT` hoặc `UPDATE`. Nó phải trả lời:

1. Kết quả nào được coi là **đã ghi thành công**?
2. Nếu worker dừng sau commit nhưng trước khi nhận được phản hồi, chạy lại có tạo bản trùng không?
3. Nếu chỉ một nửa lô được lưu, checkpoint có được advance không?
4. Nếu bản nguồn mới hơn đã được ghi, liệu lô cũ có được phép ghi đè?
5. Nếu cần gửi sự kiện ngoài database, làm thế nào giữ nhất quán?

### 7.1. Quy tắc then chốt: ghi kết quả và checkpoint cùng ranh giới

Giả sử một trang chứa các hàng có `sequence 101..150`. Sau khi transform và compute thành công:

~~~text
BEGIN TRANSACTION
  upsert results for rows 101..150
  update checkpoint from 100 -> 150 IF current checkpoint = 100
COMMIT
~~~

Nếu transaction rollback, cả projection lẫn checkpoint không được xem là hoàn tất. Nếu commit xong nhưng mạng mất phản hồi, khi worker khởi động lại, nó đọc checkpoint 150 và **không cần ghi lại trang 101..150**.

Nếu không thể đặt output và checkpoint trong cùng transaction vì chúng ở hai hệ thống khác nhau, cần một giao thức phục hồi rõ: idempotency key, outbox/inbox, immutable output theo batch ID, hoặc state machine điều phối. Không tuyên bố toàn bộ chuỗi “exactly once” chỉ vì có một cột `checkpoint`.

### 7.2. Ghi idempotent

Đối với projection theo khóa `(courseId, learnerId)`, thao tác **upsert theo version** thường an toàn hơn một phép “tăng counter thêm N” không có idempotency.

~~~text
Replay result (course-42, learner-7, sourceVersion=4):
  completionBps = 7500

Upsert lần 1 -> projection version 4
Upsert lần 2 -> vẫn projection version 4, cùng nội dung
~~~

**Lũy đẳng không đồng nghĩa cùng HTTP response từng byte**, và cũng không có nghĩa toàn bộ hệ thống chỉ thực thi một lần. Nó có nghĩa tác dụng nghiệp vụ của cùng một ý định không bị nhân đôi khi replay.

Nếu phép tính có thay đổi theo phiên bản thuật toán, hãy lưu **computeVersion / projectionSchemaVersion**, hoặc bắt đầu lại một job rebuild riêng. Cùng `sourceVersion` nhưng hai công thức khác nhau không được âm thầm ghi lẫn vào cùng một projection mà không có chính sách chuyển đổi.

## 8. Ví dụ TypeScript: pipeline bốn bước với hợp đồng rõ

Ví dụ dưới đây minh họa **một worker xử lý một snapshot bất biến**; phần kết nối database được đặt sau interface. Nó đủ đầy để thấy ranh giới đọc, chuẩn hóa, tính và commit mà không phụ thuộc một ORM cụ thể.

### 8.1. Kiểu dữ liệu

~~~typescript
type ProgressFacts = Readonly<{
  sequence: number;
  courseId: string;
  learnerId: string;
  completedLessons: number;
  totalLessons: number;
  sourceVersion: number;
}>;

type ProgressState = "not-started" | "in-progress" | "completed";

type ProgressProjection = Readonly<{
  courseId: string;
  learnerId: string;
  completedLessons: number;
  totalLessons: number;
  completionBps: number;
  state: ProgressState;
  sourceVersion: number;
}>;

interface ProgressSource {
  // Hàng thuộc snapshot bất biến, sắp theo sequence tăng nghiêm ngặt.
  // Trong toàn snapshot mỗi (courseId, learnerId) chỉ có 1 hàng.
  loadPage(
    snapshotId: string,
    afterSequence: number,
    limit: number
  ): Promise<readonly unknown[]>;
}

type PageCommit = Readonly<{
  snapshotId: string;
  expectedAfterSequence: number;
  nextSequence: number;
  projections: readonly ProgressProjection[];
}>;

interface ProgressSink {
  // Checkpoint gắn với job và snapshot, khởi đầu bằng 0.
  loadCheckpoint(snapshotId: string): Promise<number>;

  // Transaction: upsert projection + compare-and-swap checkpoint.
  // Nếu điều kiện checkpoint không khớp, rollback và ném lỗi.
  commitPage(page: PageCommit): Promise<void>;
}
~~~

Các interface phơi bày rõ phụ thuộc I/O. `ProgressSource` chỉ đọc. `ProgressSink` chỉ ghi kết quả đã tính và quản lý checkpoint. Không tầng nào âm thầm tạo email hoặc thanh toán.

### 8.2. Transform: xác thực đầu vào không tin cậy

~~~typescript
function isRecord(value: unknown): value is Record<string, unknown> {
  return value !== null &&
    typeof value === "object" &&
    !Array.isArray(value);
}

function validId(value: unknown): value is string {
  return typeof value === "string" &&
    value.length > 0 &&
    value.length <= 128 &&
    value.trim() === value;
}

function validCounter(value: unknown): value is number {
  return typeof value === "number" &&
    Number.isSafeInteger(value) &&
    value >= 0 && value <= 1_000_000;
}

function normalizeProgress(raw: unknown): ProgressFacts {
  if (!isRecord(raw)) {
    throw new Error("INVALID_ROW: cần object");
  }
  if (!Number.isSafeInteger(raw.sequence) ||
      (raw.sequence as number) <= 0) {
    throw new Error("INVALID_SEQUENCE");
  }
  if (!validId(raw.courseId) || !validId(raw.learnerId)) {
    throw new Error("INVALID_COMPOSITE_ID");
  }
  if (!validCounter(raw.completedLessons) ||
      !validCounter(raw.totalLessons)) {
    throw new Error("INVALID_COUNTS");
  }
  if (raw.completedLessons > raw.totalLessons) {
    throw new Error("COMPLETED_EXCEEDS_TOTAL");
  }
  if (!Number.isSafeInteger(raw.sourceVersion) ||
      (raw.sourceVersion as number) < 0) {
    throw new Error("INVALID_SOURCE_VERSION");
  }

  return {
    sequence: raw.sequence as number,
    courseId: raw.courseId,
    learnerId: raw.learnerId,
    completedLessons: raw.completedLessons,
    totalLessons: raw.totalLessons,
    sourceVersion: raw.sourceVersion as number
  };
}
~~~

Ví dụ giữ ID đã được phát hành thay vì tự chuyển hoa/thường. Giới hạn số bài **1.000.000** làm phép nhân cho basis points ở giai đoạn compute nằm trong phạm vi số nguyên an toàn của JavaScript. Trong ứng dụng thật, các giới hạn phải được suy ra từ nghiệp vụ và schema.

### 8.3. Compute: quyết định nghiệp vụ thuần

~~~typescript
function computeProgress(facts: ProgressFacts): ProgressProjection {
  const {
    courseId, learnerId,
    completedLessons, totalLessons, sourceVersion
  } = facts;

  // totalLessons = 0 được định nghĩa là chưa bắt đầu.
  const completionBps = totalLessons === 0
    ? 0
    : Math.round(completedLessons * 10_000 / totalLessons);

  const state: ProgressState =
    completedLessons === 0 ? "not-started" :
    completedLessons === totalLessons ? "completed" :
    "in-progress";

  return {
    courseId,
    learnerId,
    completedLessons,
    totalLessons,
    completionBps,
    state,
    sourceVersion
  };
}

const facts = normalizeProgress({
  sequence: 18,
  courseId: "course-42",
  learnerId: "learner-7",
  completedLessons: 6,
  totalLessons: 8,
  sourceVersion: 4
});

const projection = computeProgress(facts);
// projection.completionBps === 7500
// projection.state === "in-progress"
~~~

Hàm compute không đọc đồng hồ hay database, không biến đổi đầu vào và không cần biết batch size. Đó là đặc điểm quan trọng: **cùng một hàng đầu vào sẽ cho cùng một kết quả dù nằm trong trang 1 hay trang 100**.

### 8.4. Điều phối: load → transform → compute → write

~~~typescript
type RunSummary = Readonly<{
  processedThisRun: number;
  lastSequence: number;
}>;

async function runProgressJob(
  snapshotId: string,
  source: ProgressSource,
  sink: ProgressSink,
  batchSize = 1000
): Promise<RunSummary> {
  if (!validId(snapshotId) ||
      !Number.isSafeInteger(batchSize) ||
      batchSize < 1 || batchSize > 10_000) {
    throw new Error("INVALID_JOB_CONFIG");
  }

  let cursor = await sink.loadCheckpoint(snapshotId);
  if (!Number.isSafeInteger(cursor) || cursor < 0) {
    throw new Error("INVALID_CHECKPOINT");
  }
  let processedThisRun = 0;

  while (true) {
    // 1. LOAD: đọc sau cursor, từ cùng snapshot bất biến.
    const rawPage = await source.loadPage(snapshotId, cursor, batchSize);
    if (rawPage.length === 0) {
      return { processedThisRun, lastSequence: cursor };
    }
    if (rawPage.length > batchSize) {
      throw new Error("SOURCE_PAGE_TOO_LARGE");
    }

    // 2. TRANSFORM: xác thực toàn trang trước khi ghi bất kỳ hàng nào.
    const factsPage = rawPage.map(normalizeProgress);
    let previousSequence = cursor;
    const pageKeys = new Set<string>();
    for (const row of factsPage) {
      if (row.sequence <= previousSequence) {
        throw new Error("SOURCE_ORDER_VIOLATION");
      }
      previousSequence = row.sequence;

      // Khóa ghép không phụ thuộc ký tự phân cách trong ID.
      const pair = JSON.stringify([row.courseId, row.learnerId]);
      if (pageKeys.has(pair)) {
        throw new Error("DUPLICATE_SOURCE_PAIR_IN_PAGE");
      }
      pageKeys.add(pair);
    }

    // 3. COMPUTE: mỗi hàng độc lập, không có I/O.
    const projections = factsPage.map(computeProgress);

    // 4. WRITE: ghi kết quả và checkpoint trong MỘT transaction.
    const nextSequence = factsPage[factsPage.length - 1].sequence;
    await sink.commitPage({
      snapshotId,
      expectedAfterSequence: cursor,
      nextSequence,
      projections
    });

    // Chỉ advance cursor trong bộ nhớ SAU khi commit xác nhận.
    cursor = nextSequence;
    processedThisRun += projections.length;
  }
}
~~~

**Các tiền điều kiện quan trọng:**

- `loadPage` trả các hàng đã sắp tăng nghiêm ngặt theo `sequence`; không trả trùng hoặc hàng vượt khỏi snapshot.
- Nguồn bảo đảm khóa `(courseId, learnerId)` không lặp **trên toàn snapshot**, không chỉ trong một trang. Kiểm tra `pageKeys` ở trên bắt lỗi tại trang; kiểm tra toàn snapshot cần ràng buộc nguồn hoặc một cơ chế dedup rộng hơn.
- `commitPage` phải thực thi bằng transaction/compare-and-swap, không chỉ là hai lời gọi ghi rời nhau.
- Một job chỉ có **một worker sở hữu checkpoint tại một thời điểm**, hoặc phải dùng lease/CAS để giải quyết cạnh tranh. Ví dụ chọn một worker để dễ hiểu.
- Khi `commitPage` báo lỗi sau timeout, tiến trình **không đoán** đã commit hay chưa. Khởi động lại, đọc checkpoint bền vững và tiếp tục từ đó.

Đây là ví dụ về **thiết kế interface và driver**; việc kết nối cụ thể đến PostgreSQL, queue hoặc file là phần phụ thuộc hạ tầng và cần kiểm thử tích hợp riêng. Mã không tuyên bố bảo đảm transactional nếu implementation của `ProgressSink` không làm đúng hợp đồng.

## 9. SQL minh họa: upsert projection và checkpoint nguyên tử

Giả sử database có bảng projection mang khóa ghép và bảng checkpoint đã được tạo cho job:

~~~sql
CREATE TABLE learner_progress_projection (
  course_id VARCHAR(128) NOT NULL,
  learner_id VARCHAR(128) NOT NULL,
  completed_lessons INTEGER NOT NULL,
  total_lessons INTEGER NOT NULL,
  completion_bps INTEGER NOT NULL,
  state VARCHAR(20) NOT NULL,
  source_version BIGINT NOT NULL,
  PRIMARY KEY (course_id, learner_id)
);

CREATE TABLE batch_checkpoint (
  job_id VARCHAR(128) NOT NULL,
  snapshot_id VARCHAR(128) NOT NULL,
  last_sequence BIGINT NOT NULL,
  updated_at TIMESTAMP WITH TIME ZONE NOT NULL,
  PRIMARY KEY (job_id, snapshot_id)
);
~~~

Đây là sơ đồ minh họa; production cần thêm CHECK, foreign key, tenant scope, audit và index tùy hệ thống. Checkpoint của một job/snapshot ban đầu có `last_sequence = 0`; mã điều phối phải biết chính xác `job_id` nào đang chạy.

### 9.1. Upsert có điều kiện theo source version

Ví dụ cú pháp PostgreSQL cho **một** projection:

~~~sql
INSERT INTO learner_progress_projection (
  course_id, learner_id,
  completed_lessons, total_lessons,
  completion_bps, state, source_version
)
VALUES (
  :course_id, :learner_id,
  :completed_lessons, :total_lessons,
  :completion_bps, :state, :source_version
)
ON CONFLICT (course_id, learner_id) DO UPDATE
SET completed_lessons = EXCLUDED.completed_lessons,
    total_lessons = EXCLUDED.total_lessons,
    completion_bps = EXCLUDED.completion_bps,
    state = EXCLUDED.state,
    source_version = EXCLUDED.source_version
WHERE learner_progress_projection.source_version <= EXCLUDED.source_version;
~~~

**Giả định cần hiểu:** nếu cùng phiên bản nguồn được replay, compute phải **deterministic và cùng phiên bản thuật toán**. Điều kiện `<=` cho phép viết lại cùng một kết quả, nên không được dùng nó để “đếm số lần xử lý” hay gửi sự kiện phụ mỗi lần upsert. Nếu phiên bản mới hơn đã được ghi, snapshot cũ không ghi đè.

Khi dùng một câu lệnh multi-row `INSERT ... ON CONFLICT` của PostgreSQL, dữ liệu đầu vào cần có khóa ghép duy nhất trong câu lệnh. Nếu hai hàng đầu vào cùng tranh một khóa đích trong cùng lệnh, có thể bị lỗi; điều kiện nguồn “một hàng cho mỗi cặp” giúp tránh vấn đề này.

### 9.2. Chốt checkpoint bằng compare-and-swap

Sau khi upsert **toàn bộ projection của trang** trong cùng transaction:

~~~sql
UPDATE batch_checkpoint
SET last_sequence = :next_sequence,
    updated_at = CURRENT_TIMESTAMP
WHERE job_id = :job_id
  AND snapshot_id = :snapshot_id
  AND last_sequence = :expected_sequence;
~~~

Phải kiểm tra **đúng một hàng** được cập nhật; nếu 0 hàng thì checkpoint đã thay đổi hoặc job sai, cần **ROLLBACK** toàn transaction thay vì commit projection riêng.

~~~text
BEGIN
  upsert mọi hàng của trang
  compare-and-swap checkpoint (expected -> next)
  kiểm tra số hàng cập nhật checkpoint = 1
  COMMIT

Nếu bất kỳ bước nào lỗi:
  ROLLBACK
~~~

Không thể suy luận transaction/cạnh tranh chỉ từ hai đoạn SQL đứng riêng lẻ. **Implementation của sink phải gom chúng vào cùng giao dịch** và kiểm tra tất cả điều kiện trước commit. Đặc tính isolation/locking, deadlock retry và giới hạn số hàng cho mỗi transaction phụ thuộc database.

### 9.3. Khi kết quả phải gửi sang hệ thống khác

Nếu còn gửi thông báo “tiến độ đã cập nhật” vào broker, có thể ghi **outbox event** cùng transaction projection và checkpoint. Sau commit, worker riêng publish event có `eventId` ổn định. Consumer phải chống giao lặp, vì worker outbox có thể publish thành công rồi crash trước khi đánh dấu `published`.

Outbox giúp trạng thái nghiệp vụ và ý định gửi sự kiện được ghi cùng nhau, **không bảo đảm broker nhận đúng một lần**. Nếu cần gửi email, thanh toán hoặc webhook, phải thiết kế idempotency/đối soát cho tác dụng phụ bên ngoài.

## 10. Checkpoint, retry và crash: xem một trang đã xử lý đến đâu

Một checkpoint an toàn trả lời câu hỏi: **“Những dữ liệu nào đã có kết quả bền vững và có thể bỏ qua khi chạy lại?”**

| Thời điểm lỗi | Projection đã ghi? | Checkpoint đã ghi? | Hành động khi chạy lại |
|---|---|---|---|
| Trước khi load | Chưa | Chưa | Đọc từ checkpoint cũ |
| Trong load | Chưa | Chưa | Retry nạp với cùng snapshot/cursor |
| Trong transform/compute | Chưa | Chưa | Xử lý nguyên nhân; không bỏ qua hàng lỗi |
| Trong transaction trước commit | Rollback theo giao dịch | Rollback | Đọc và xử lý lại trang |
| Sau commit nhưng mất phản hồi | Đã ghi | Đã tiến | Đọc checkpoint mới, tiếp tục từ trang kế |
| Khi publish outbox | DB đã ghi | Đã tiến | Retry publish cùng event ID; consumer dedup |

**Điều kiện cốt lõi:** nếu checkpoint tăng mà projection chưa bền vững, một phần dữ liệu sẽ bị bỏ qua vĩnh viễn. Nếu projection ghi nhưng checkpoint chưa tăng, có thể replay; khi đó writer phải lũy đẳng hoặc phải có cơ chế dedup rõ.

### 10.1. Retry có phân loại

| Lỗi | Có retry nguyên request không? | Lý do |
|---|---|---|
| Timeout đọc nguồn | Có giới hạn, với cùng cursor/snapshot | Không thay đổi dữ liệu đã xử lý |
| Lỗi kết nối DB hoặc deadlock tạm thời | Có, sau rollback và đọc lại checkpoint | Cần tránh lặp tác dụng phụ không idempotent |
| Lỗi schema/hàng sai | Không retry mù | Đầu vào không tự trở nên hợp lệ |
| Không đủ quyền | Không retry liên tục | Phải sửa quyền hoặc cấu hình |
| Source snapshot đã bị xóa/hết hạn | Cần tái khởi tạo job hoặc quy trình phục hồi | Cursor cũ không còn hợp lệ |
| CAS checkpoint không khớp | Đọc trạng thái hiện tại, giải quyết cạnh tranh | Worker khác có thể đã commit trang |

Retry nên có giới hạn, exponential backoff, jitter và log correlation ID/job ID. Việc retry vô hạn có thể làm hệ thống bị quá tải hoặc khiến cùng lỗi tồn tại mãi mà không có cảnh báo.

## 11. Lỗi một hàng và chính sách partial success

Một batch có 1.000 hàng, trong đó hàng thứ 999 sai schema. Có ba nhóm chính sách:

### Chính sách A — All-or-nothing theo trang

Validation toàn bộ trước khi ghi. Nếu có một hàng sai, không ghi trang và không checkpoint. Thích hợp khi độ đúng dữ liệu quan trọng và nguồn phải sửa lỗi.

### Chính sách B — Quarantine hàng lỗi

Ghi hàng sai và lý do vào vùng cách ly có ID ổn định; tiếp tục xử lý hàng tốt. **Checkpoint chỉ tăng khi cả kết quả hợp lệ lẫn bản ghi quarantine được ghi bền vững** theo giao thức đã định. Phải có cách chạy lại dữ liệu sau sửa lỗi và ngăn nhân đôi khi retry.

### Chính sách C — Thành công từng phần

Writer nhận và ghi từng kết quả, trả danh sách thành công/thất bại. Đây là hợp đồng khác: không được dùng một cursor trang chung nếu vẫn còn hàng thất bại mà sau đó không còn cách tìm lại. Cần checkpoint per-record, retry queue hoặc danh sách ID chưa hoàn tất.

Không có chính sách nào phù hợp cho mọi hệ thống. Nhưng **không được âm thầm bỏ hàng lỗi rồi đánh dấu trang thành công** nếu nghiệp vụ yêu cầu xử lý đủ mọi bản ghi.

### 11.1. Ranh giới nguyên tử không nhất thiết là cả job

Một job 20 triệu hàng có thể cần hàng nghìn transaction. **Atomic per-page** nghĩa là trang nào được commit thì bền vững; nó không có nghĩa toàn bộ job sẽ hiện ra cùng lúc với consumer.

Nếu downstream chỉ được thấy projection sau khi **toàn job hoàn tất**, có thể viết vào bảng staging theo `jobId/snapshotId`, kiểm tra số hàng/checksum, rồi **publish một version/manifest nguyên tử**. Khi đó người đọc dùng bản đã publish, không đọc trực tiếp phần staging đang được dựng.

## 12. Batch size và bộ nhớ: không phải càng lớn càng tốt

Lô nhỏ có nhiều overhead trên mỗi trang: nhiều round-trip, transaction và lời gọi hàm. Lô lớn giảm overhead nhưng tăng working set, bộ nhớ tạm, thời gian khóa và chi phí retry khi một trang lỗi.

Mô hình ước lượng:

\[
T(B) \approx
\left\lceil \frac{N}{B}\right\rceil
\times T_{\mathrm{fixed\ per\ batch}}
+ N\times T_{\mathrm{per\ row}}
+ T_{\mathrm{contention}}(B)
\]

Trong đó:

- `N` là tổng số hàng.
- `B` là số hàng trong một batch.
- `T_fixed` là overhead cố định cho một trang, ví dụ round-trip/transaction.
- `T_per_row` là chi phí xử lý một hàng trong điều kiện đo.
- `T_contention(B)` biểu diễn các chi phí biến đổi theo kích thước lô, như GC, cache miss, lock hoặc write amplification.

Đây là mô hình tư duy, **không phải công thức dự đoán tuyệt đối**. Các hạng trong thực tế không hoàn toàn tuyến tính; batch size và tỷ lệ hit cache có thể làm độ trễ thay đổi đột ngột.

### 12.1. Ước lượng peak memory

Nếu một lô 5.000 hàng cần trung bình 200 byte raw, 100 byte facts và 100 byte projection, payload tạm theo mô hình là:

\[
5{,}000\times(200+100+100)=2{,}000{,}000\ \text{byte}.
\]

Con số 2 MB chỉ là **minh họa**, chưa tính object header, mảng trung gian, capacity dư, serialization, driver DB và GC. Với pipeline ba `map()` tạo mảng, peak heap có thể cao hơn đáng kể. Trong runtime có object overhead lớn, hãy đo bằng công cụ profiler thực tế.

### 12.2. Ma trận thử kích thước lô

| Batch size | Ưu điểm có thể có | Rủi ro cần đo |
|---:|---|---|
| 100 | Thời gian mỗi lô ngắn, ít bộ nhớ | Nhiều round-trip và transaction |
| 1.000 | Cân bằng tham khảo ban đầu | Phụ thuộc kích thước mỗi hàng |
| 10.000 | Ít overhead theo trang | Heap lớn hơn, lock/rollback lâu hơn |
| 100.000 | Thích hợp một số kernel streaming | Có thể vượt giới hạn payload/transaction và tăng p95 |

Các mức trên chỉ để **thiết kế thử nghiệm**, không phải lời khuyên chọn sẵn cho production. Với chuỗi/binary độ dài không đều, nên giới hạn theo **số byte** và số hàng đồng thời, thay vì chỉ dựa vào count.

## 13. Backpressure: tốc độ đọc phải theo kịp tốc độ ghi

Trong một pipeline có các bước chạy bất đồng bộ, Load có thể nhanh hơn Write. Nếu ta đọc trước không giới hạn:

~~~text
LOAD  ------ 10.000 trang/giây ------> queue
WRITE <-----    500 trang/giây ------ queue cứ lớn dần
~~~

Hàng đợi tăng liên tục cho đến khi hết bộ nhớ hoặc hệ thống giảm hiệu năng nghiêm trọng.

**Backpressure** là cơ chế buộc producer giảm tốc khi consumer không theo kịp. Một số cách:

- Dùng queue có sức chứa tối đa theo số batch/byte.
- Chỉ load trang kế khi sink đã commit trang hiện tại (pipeline tuần tự đơn giản).
- Dùng semaphore giới hạn số batch đang xử lý.
- Đặt timeout và giới hạn tổng bộ nhớ của các task inflight.
- Theo dõi queue depth và thời gian chờ từng bước; giảm concurrency khi Write bão hòa.

### 13.1. Nhiều stage bất đồng bộ không đồng nghĩa cần nhiều bộ đệm

Một pipeline có thể giữ **bốn ranh giới logic** nhưng thực hiện transform/compute ngay trên từng chunk khi vừa được nạp. Tránh tạo queue/mảng trung gian nếu chúng không giúp overlap I/O với compute hoặc không cung cấp isolation cần thiết.

Điều kiện để gộp vòng lặp là **ngữ nghĩa không bị thay đổi**: dữ liệu vẫn phải được xác thực, phép tính vẫn cho cùng kết quả và sink chỉ nhận trang hoàn tất theo hợp đồng.

## 14. Tối ưu layout, locality và SIMD trong mỗi stage

Batch processing rất phù hợp với tư duy hướng dữ liệu vì cho phép tổ chức dữ liệu thành các **khối có thể quét tuần tự**. Tuy nhiên, các giai đoạn có mẫu truy cập khác nhau:

| Stage | Mẫu truy cập thường gặp | Hướng tối ưu |
|---|---|---|
| Load | Đọc file/DB tuần tự, decode hàng hoặc cột | Prefetch, paging, I/O batching, projection chỉ lấy trường cần |
| Transform | Kiểm tra/chuẩn hóa từng giá trị | Hạn chế cấp phát, typed arrays, validate theo batch |
| Compute | Quét/trộn/cộng nhiều giá trị cùng loại | SoA, blocking, SIMD, parallel reduction khi phù hợp |
| Write | Ghi theo key/index, transaction, serialize | Batch insert/upsert, prepared statement, giới hạn transaction |

### 14.1. AoS, SoA và bố trí lai

**AoS (Array of Structures)** thuận tiện khi xử lý đầy đủ một record, ví dụ tính projection cần cả `completedLessons`, `totalLessons` và ID.

**SoA (Structure of Arrays)** có thể thuận lợi khi compute quét hàng triệu số đếm nhưng không cần ID cho từng phép tính, hoặc khi cần áp dụng SIMD:

~~~text
AoS:
  row0: [id0, completed0, total0]
  row1: [id1, completed1, total1]
  row2: [id2, completed2, total2]

SoA:
  ids:       [id0, id1, id2]
  completed: [  3,   6,   2]
  total:     [  8,   8,  10]
~~~

Với một kernel chỉ cần hai cột số, SoA có thể giảm số byte không liên quan được tải và giúp vectorization. Nhưng nếu phải đổi AoS → SoA → AoS cho mọi batch nhỏ, chi phí chuyển đổi có thể xóa lợi ích. Cần **đo cả conversion và end-to-end**, không chỉ thời gian compute riêng.

### 14.2. Lưu ý về thứ tự và SIMD

- Phép map từng hàng độc lập thường dễ chia batch.
- Reduction có thể song song khi phép gộp có tính kết hợp và kết quả chấp nhận sai số số học.
- Thứ tự cộng số thực và FMA có thể thay đổi sai số; không mặc định kết quả phải bit-identical.
- Các hàng không hợp lệ không được bỏ qua chỉ vì SIMD/vectorization khó xử lý mask.
- SIMD không tự giúp một thao tác bị chi phối bởi network hoặc database latency.

**Không tối ưu stage Compute trước khi đo.** Nếu tổng thời gian là 80% Write, tăng tốc Compute gấp đôi chỉ cải thiện end-to-end tối đa rất hạn chế.

## 15. Song song hóa có những điều kiện

Một batch gồm các phép map độc lập có thể chia cho nhiều worker. Nhưng song song hóa thay đổi cách xử lý thứ tự, kiểm soát bộ nhớ, checkpoint và tranh chấp ghi.

### 15.1. Chia theo trang độc lập

Nếu hai trang ghi vào **hai tập khóa đích tách biệt**, chúng có thể được xử lý song song. Nếu các trang cùng sửa một khóa hoặc cần một tổng tích lũy theo thứ tự, phải có giao thức phối hợp.

### 15.2. Checkpoint đơn không được nhảy qua “lỗ”

Giả sử trang 1 là sequence 1–100, trang 2 là 101–200. Trang 2 commit trước, trang 1 còn lỗi. **Không được đặt checkpoint = 200** nếu điều đó khiến khởi động lại bỏ qua trang 1.

Hai chiến lược:

1. **Commit theo thứ tự:** compute song song nhưng writer chốt checkpoint theo prefix đã hoàn tất liên tục.
2. **Trạng thái per-partition/per-page:** lưu trang nào đã hoàn tất, khi restart đọc danh sách chưa hoàn tất; sau đó tiến watermark prefix khi tất cả trang trước đã xong.

Với nhiều worker, còn cần job lease hoặc conditional checkpoint để tránh hai worker cùng nghĩ mình sở hữu trang. Nếu thứ tự kết quả có ý nghĩa nghiệp vụ, phải bảo toàn nó theo hợp đồng.

### 15.3. Bài toán aggregation xuyên batch

Nếu mỗi worker tính `sum, count` cho một phân vùng, có thể gộp kết quả cuối. Nhưng nếu worker trực tiếp cộng vào một hàng tổng kết và retry sau timeout, **cộng trùng** sẽ xảy ra.

Một cách an toàn hơn là ghi **partial result có khóa duy nhất `(jobId, partitionId)`**, rồi tổng hợp các partial đã commit; hoặc dùng transaction + dedup marker để mỗi partition đóng góp đúng một lần theo ID.

## 16. Quan sát và đo hiệu năng từng giai đoạn

Một pipeline bốn stage có lợi ích vận hành: ta có thể biết công việc bị chậm ở đâu thay vì chỉ thấy job mất nhiều thời gian.

| Metric | Đo điều gì | Vì sao hữu ích |
|---|---|---|
| `load_ms` / `rows_loaded` | Thời gian và số hàng nạp | Phát hiện truy vấn chậm, phân trang kém |
| `transform_ms` / `invalid_rows` | Chi phí chuẩn hóa và tỷ lệ lỗi | Phát hiện lỗi schema, chi phí parse |
| `compute_ms` / `rows_computed` | Thời gian kernel | Đánh giá SoA/SIMD/batch |
| `write_ms` / `rows_committed` | Thời gian giao dịch, upsert | Phát hiện lock, index contention |
| `checkpoint_lag` | Mức tiến độ so với nguồn/snapshot | Theo dõi tiến trình và khả năng bắt kịp |
| `retry_count` / `CAS_conflict` | Số retry/xung đột | Nhận ra lỗi tạm thời hoặc nhiều worker tranh chấp |
| `queue_depth` / `inflight_bytes` | Tồn đọng giữa các stage | Kiểm soát backpressure và bộ nhớ |
| `peak_heap` / `GC_pause` | Bộ nhớ và thời gian dừng | Phát hiện batch quá lớn, cấp phát quá nhiều |

### 16.1. Đừng nhầm tổng thời gian với tổng các stage

Với pipeline tuần tự, thời gian gần bằng tổng stage và overhead. Với pipeline chồng lấp I/O và compute, tổng thời gian end-to-end có thể **nhỏ hơn tổng thời gian các stage cộng lại** vì chúng chạy đồng thời trên các batch khác nhau.

Ngược lại, tổng latency của từng trang và throughput toàn job là hai metric khác nhau. Khi có queue, thời gian chờ trong queue có thể lớn hơn thời gian compute. Hãy báo cáo cả **wall-clock end-to-end** và **thời gian từng stage**, cùng số hàng thành công.

### 16.2. Log và truy vết

Ghi `jobId`, `snapshotId`, cursor bắt đầu/kết thúc, số hàng, số lỗi, stage, thời gian và mã lỗi. Không log dữ liệu cá nhân, thông tin nhạy cảm hoặc toàn bộ payload không cần thiết.

Một dòng log “job failed” không đủ để phục hồi. Để điều tra, cần biết trang nào lỗi, lỗi thuộc dữ liệu hay hạ tầng, checkpoint nào đã commit và thao tác nào có thể chạy lại an toàn.

## 17. Kiểm thử bốn stage và khả năng phục hồi

Thiết kế test theo nhiều tầng:

### 17.1. Test thuần cho Transform và Compute

~~~typescript
function assert(condition: boolean, message: string): void {
  if (!condition) throw new Error(message);
}

const valid = normalizeProgress({
  sequence: 1,
  courseId: "C",
  learnerId: "L",
  completedLessons: 3,
  totalLessons: 4,
  sourceVersion: 2
});
const result = computeProgress(valid);

assert(result.completionBps === 7500, "Sai basis points");
assert(result.state === "in-progress", "Sai trạng thái");
assert(
  computeProgress({ ...valid, completedLessons: 0 }).state === "not-started",
  "Sai trường hợp chưa bắt đầu"
);
assert(
  computeProgress({ ...valid, completedLessons: 4 }).state === "completed",
  "Sai trường hợp đã hoàn thành"
);
~~~

Thêm test cho `totalLessons=0`, dữ liệu null/sai kiểu, số âm, overflow, ID có khoảng trắng hoặc quá dài. Với dữ liệu Unicode, cần xác định quy tắc ID và encoding tương thích.

### 17.2. Test hợp đồng Load

- Trang được sắp theo `sequence` tăng nghiêm ngặt.
- Cursor `afterSequence` loại đúng những hàng đã xử lý.
- Trang cuối có thể nhỏ hơn `batchSize`.
- Nguồn không đổi trong toàn snapshot; thử cập nhật nguồn ngoài snapshot và xác nhận job vẫn đọc nhất quán.
- Không lặp cặp khóa ở hai trang trong cùng snapshot nếu hợp đồng yêu cầu duy nhất.
- Giới hạn trang và timeout hoạt động.

### 17.3. Test Sink và crash

1. Tạo checkpoint 0 và nguồn 2 trang.
2. Ghi trang 1; xác nhận projection và checkpoint cùng commit.
3. Giả lập lỗi trước commit trang 2; xác nhận cả projection và checkpoint trang 2 không commit.
4. Chạy lại từ checkpoint; chỉ xử lý trang chưa hoàn tất.
5. Giả lập mất phản hồi **sau commit**; chạy lại và xác nhận không nhân đôi projection/tác dụng phụ.
6. Cho hai worker tranh cùng checkpoint; một worker phải gặp CAS conflict thay vì âm thầm ghi đè.
7. Ghi sourceVersion cũ hơn projection đã có; xác nhận không rollback dữ liệu mới.

### 17.4. Test thuộc tính khi thay batch size

Một bất biến mạnh cho công việc **map theo hàng** là:

> Với cùng snapshot, cùng phiên bản thuật toán và không có lỗi, kết quả cuối phải giống nhau khi batch size là 1, 10, 1.000 hoặc khi phân lô theo một cách hợp lệ khác.

Nếu đổi batch size làm kết quả khác, có thể logic đang phụ thuộc sai vào ranh giới lô, tích lũy thiếu trạng thái, xử lý không đúng thứ tự hoặc làm tròn không nhất quán.

## 18. Sai lầm thường gặp

| Sai lầm | Hệ quả | Cách xử lý |
|---|---|---|
| Load toàn bộ nguồn vào một mảng khổng lồ | Peak memory và GC tăng, khó phục hồi | Đọc theo trang/chunk có giới hạn |
| Đọc theo OFFSET trên nguồn đang đổi | Bỏ sót hoặc đọc trùng bản ghi | Snapshot ổn định và keyset cursor |
| Tưởng có cursor là đủ nhất quán | Các trang có thể thấy trạng thái nguồn khác nhau | Bảo vệ snapshot/version |
| Transform tự đọc DB hoặc thời gian hiện tại | Kết quả phụ thuộc trạng thái ẩn, khó test/retry | Truyền phụ thuộc vào như dữ liệu |
| Lặng lẽ sửa counter sai | Che giấu lỗi dữ liệu và sai nghiệp vụ | Validation, báo lỗi/quarantine |
| Compute tự ghi trạng thái | Khó tách retry và đơn vị test | Hàm thuần và sink rõ ràng |
| Ghi checkpoint trước khi kết quả bền vững | Mất dữ liệu khi crash | Cùng transaction hoặc giao thức phục hồi |
| Retry phép cộng dồn không dedup | Nhân đôi kết quả | Idempotent upsert hoặc partial IDs |
| Tăng checkpoint qua trang chưa commit | Bỏ sót “lỗ” trong processing song song | Checkpoint prefix hoặc per-page tracking |
| Xây projection từ nhiều phiên bản quy tắc | Kết quả không tái lập | Version input/config/algorithm |
| Chỉ đo Compute mà bỏ Load/Write | Tối ưu sai nút thắt | Đo end-to-end và từng stage |
| Batch quá lớn | Lock lâu, OOM, retry tốn | Giới hạn hàng/byte/thời gian |
| Prefetch không giới hạn | Queue phình và hết RAM | Backpressure, bounded buffers |
| Dùng SoA mọi nơi | Conversion cost có thể lớn hơn lợi ích | So cùng workload/đo thật |
| Cho nhiều worker cùng cập nhật một key không quy tắc | Race/lost update | Partition by key, CAS, transaction |
| Coi outbox là publish đúng một lần | Message có thể được gửi lại | Consumer idempotent |
| Không phân biệt null với thiếu trường | Quy tắc tính và cập nhật sai | Schema rõ, validation chặt |
| Không có kiểm thử crash sau commit | Retry có thể nhân đôi tác dụng | Fault injection + integration tests |

## 19. Quy trình thiết kế batch processing từng bước

**Bước 1 — Viết hợp đồng công việc.** Job tạo/cập nhật gì? Khóa duy nhất là gì? Kết quả cuối có cần snapshot toàn cục hay chấp nhận từng trang?

**Bước 2 — Chọn nguồn ổn định.** Snapshot, log bất biến hoặc giao thức phiên bản. Định nghĩa thứ tự, cursor, số trang và giới hạn.

**Bước 3 — Chia bốn trách nhiệm.** Load chỉ đọc, Transform chuẩn hóa, Compute tính toán, Write commit. Ghi đầu vào/đầu ra và lỗi của từng stage.

**Bước 4 — Xác định phép tính độc lập hay tích lũy.** Nếu cần aggregate toàn cục, chọn reducer/partial result và quy tắc gộp tương ứng; không giả định mọi trang tự đứng độc lập.

**Bước 5 — Thiết kế ghi phục hồi.** Idempotency, upsert có điều kiện, checkpoint và transaction; khi cần giao tiếp hệ ngoài, dùng outbox/workflow.

**Bước 6 — Đặt ngân sách tài nguyên.** Giới hạn số hàng/byte, concurrency, queue depth, timeout và peak memory.

**Bước 7 — Xây test failure-mode.** Hàng sai, trang rỗng, timeout, rollback, mất phản hồi sau commit, cạnh tranh worker và nguồn đổi phiên bản.

**Bước 8 — Đo baseline theo stage.** Thời gian Load/Transform/Compute/Write, end-to-end throughput, p95, memory và retry. Tìm bottleneck thật.

**Bước 9 — Tối ưu có chọn lọc.** Batch size, vectorization, SoA, prefetch, bulk upsert, parallelism hoặc stage fusion; kiểm chứng kết quả sau mỗi thay đổi.

**Bước 10 — Vận hành và đối soát.** Theo dõi checkpoint, số hàng đọc/ghi/quarantine, checksum, backlog, SLO và khả năng chạy lại từ snapshot.

## 20. Bài tập thực hành

### Bài tập A — Nhận diện ranh giới tác dụng phụ

Cho một hàm duy nhất thực hiện: đọc hàng từ CSV, parse số, tính điểm, gọi API thông báo, ghi database. Hãy tách nó thành Load/Transform/Compute/Write. Chỉ rõ bước nào có thể trở thành hàm thuần, bước nào cần retry, và bước nào phải có transaction.

**Tiêu chí đạt:** không để phép tính tự đọc file/database; thông báo ngoài không bị lặp ngoài ý muốn khi ghi retry.

### Bài tập B — Pagination và snapshot

Một bảng có các hàng với `sequence = [1, 2, 4, 7, 8]`. Với `batchSize = 2`, hãy viết các giá trị cursor của keyset pagination và các trang trả về. Sau đó giải thích điều gì xảy ra nếu nguồn bị xóa hoặc thêm hàng vào giữa các lần đọc khi không có snapshot nhất quán.

**Gợi ý kiểm tra:** các trang có thể là `[1,2]`, `[4,7]`, `[8]`; cursor sau mỗi trang là `2, 7, 8`, không phải số lượng hàng đã đọc.

### Bài tập C — Thay đổi batch size

Viết một chương trình dùng `normalizeProgress` và `computeProgress` trên cùng 1.000 hàng nhưng chia thành các lô kích thước 1, 7, 128 và 1.000. So sánh tập projection cuối cùng theo khóa ghép.

**Tiêu chí đạt:** tất cả cách chia lô cho cùng kết quả; các bản ghi lỗi được xử lý theo chính sách nhất quán.

### Bài tập D — Crash và idempotency

Giả lập hai trang: 1–100 và 101–200. Worker commit trang 1, bắt đầu trang 2 rồi crash trước commit; lần khác giả lập crash sau commit trang 2 nhưng trước phản hồi. Mô tả trạng thái bảng projection/checkpoint sau mỗi trường hợp và cách khởi động lại.

**Tiêu chí đạt:** không có trang bị bỏ sót; replay không nhân đôi tác dụng nghiệp vụ.

### Bài tập E — Aggregation qua nhiều lô

Cho hai batch điểm: `[10,20]` và `[100]`. Tính trung bình đúng bằng cách giữ `(sum,count)`, sau đó mô tả cách lưu partial result để retry không cộng trùng một batch. Thử đổi cách chia batch.

**Tiêu chí đạt:** kết quả không đổi khi chia lô, partial result có ID ổn định và policy merge rõ.

### Bài tập F — Chọn batch size bằng số đo

Với dữ liệu 2 triệu hàng, đo `batchSize` lần lượt 100, 1.000, 5.000 và 20.000. Ghi thời gian từng stage, end-to-end throughput, peak heap, độ trễ mỗi trang, số transaction và retry. Lập bảng quyết định cho ứng dụng có giới hạn peak memory.

**Tiêu chí đạt:** không chọn batch size chỉ vì Compute nhanh nhất; tính cả Write, backpressure và độ bền khi lỗi.

### Bài tập G — Song song hóa mà không bỏ sót trang

Cho bốn trang sequence 1–100, 101–200, 201–300 và 301–400. Hai worker tính song song; trang 3 thành công trước trang 2. Hãy thiết kế trạng thái theo trang hoặc writer chốt prefix để không đặt checkpoint vượt trang chưa commit.

**Tiêu chí đạt:** checkpoint chỉ biểu diễn prefix đã hoàn tất; retry đúng những trang còn thiếu.

## 21. Checklist tự đánh giá

- [ ] Load, Transform, Compute, Write có hợp đồng đầu vào/đầu ra rõ.
- [ ] Không có tác dụng phụ ẩn trong phép tính có thể viết thuần.
- [ ] Nguồn được đọc từ một snapshot/phiên bản nhất quán.
- [ ] Cursor có thứ tự ổn định, không bỏ sót hàng khi phân trang.
- [ ] Transform kiểm tra schema, danh tính, đơn vị và invariant.
- [ ] Compute trả cùng kết quả cho cùng dữ liệu và phiên bản quy tắc.
- [ ] Đã phân biệt phép tính độc lập với aggregate xuyên batch.
- [ ] Writer dùng upsert/conditional write và idempotency khi cần.
- [ ] Projection và checkpoint được commit cùng ranh giới hoặc có giao thức phục hồi tương đương.
- [ ] Khi timeout sau commit, hệ thống không đoán thao tác chưa xảy ra.
- [ ] Hàng lỗi có chính sách stop/quarantine/partial success tường minh.
- [ ] Batch size và queue/inflight được giới hạn theo RAM và tải thực tế.
- [ ] Song song hóa không cho checkpoint nhảy qua trang chưa commit.
- [ ] Layout/SoA/SIMD được tối ưu sau khi đo, không thay đổi hợp đồng dữ liệu.
- [ ] Có metric và log cho từng stage, checkpoint, retry và tổng thời gian.
- [ ] Có test crash, retry, concurrent writes, đổi batch size và aggregate.
- [ ] Bộ test và benchmark dùng workload đại diện, đo cả I/O/GC và chi phí chuyển đổi.

## Kết luận

**Phân tách nạp, chuyển đổi, tính toán và ghi kết quả** giúp batch processing trở thành một quy trình có hợp đồng và điểm phục hồi rõ ràng. Load quản lý nguồn và cursor; Transform bảo vệ chất lượng dữ liệu; Compute áp dụng quy tắc tường minh; Write quyết định khi nào kết quả và checkpoint thật sự bền vững.

Thiết kế này liên kết trực tiếp hai mặt của lập trình lấy dữ liệu làm trung tâm: **tính đúng đắn** nhờ trạng thái, quyền ghi và bất biến được kiểm soát; **hiệu năng** nhờ chunking, tính cục bộ, SoA, batch, xử lý song song và SIMD khi workload cho phép. Hãy bắt đầu từ cùng hợp đồng và các test phục hồi, đo đúng nút thắt từng giai đoạn, rồi tối ưu mà không làm thay đổi ý nghĩa của dữ liệu.
