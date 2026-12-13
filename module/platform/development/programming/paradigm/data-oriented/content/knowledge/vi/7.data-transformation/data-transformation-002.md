# Lọc, chọn trường và loại bỏ dữ liệu không cần thiết

Trong **Data Oriented Programming (DOP)**, một chương trình thường tiếp nhận dữ liệu có cấu trúc rõ ràng rồi áp dụng các phép biến đổi để tạo kết quả mới. Hai phép biến đổi cơ bản nhất là **lọc** (*filter*) — giữ những bản ghi thỏa điều kiện — và **chọn trường**, hay **phép chiếu** (*projection*) — chỉ giữ những thuộc tính cần cho công việc tiếp theo. Kết hợp hai thao tác này giúp mô tả ý định xử lý, giảm dữ liệu phải truyền hoặc lưu tạm, và tránh đưa thông tin không cần thiết qua các ranh giới hệ thống.

Bài học thuộc chương **Biến đổi dữ liệu**. Mục tiêu là hiểu rõ điều gì được giữ, điều gì bị loại bỏ, cách bảo toàn ý nghĩa của dữ liệu và lúc nào việc giảm dữ liệu mang lại lợi ích về khả năng bảo trì hoặc hiệu năng. Tư duy này phù hợp với định hướng của DOP: hợp đồng dữ liệu tường minh, thao tác tách khỏi cấu trúc lưu trữ và hạn chế sửa trạng thái dùng chung. Trong những đường xử lý lớn, nó cũng liên quan đến xử lý theo lô, tính cục bộ bộ nhớ và bố trí dữ liệu tối ưu.

## 1. Phân biệt lọc bản ghi và chọn trường

Giả sử hệ thống có một tập bản ghi tiến độ học tập. Mỗi bản ghi gồm học viên, khóa học, bài học, trạng thái, thời gian cập nhật và một số trường quản trị nội bộ.

Ta có thể đặt hai câu hỏi độc lập:

1. **Giữ bản ghi nào?** Ví dụ, chỉ chọn tiến độ của học viên `L-01` trong khóa `COURSE-DOP`. Đây là **lọc theo hàng** (row filtering/selection).
2. **Giữ thuộc tính nào trong mỗi bản ghi?** Ví dụ, chỉ hiển thị `lessonId`, `status` và `updatedAtIso`. Đây là **chọn trường** (column projection).

```text
Dữ liệu gốc: 4 bản ghi, mỗi bản ghi có nhiều trường
     │
     ├── Lọc: learnerId = L-01 và courseId = COURSE-DOP
     ▼
   2 bản ghi, vẫn còn toàn bộ trường
     │
     ├── Chọn trường: lessonId, status, updatedAtIso
     ▼
   2 bản ghi, mỗi bản ghi chỉ còn 3 trường cần hiển thị
```

Viết bằng ký hiệu quan hệ, với tập bản ghi `R`:

- Lọc: `σ_{điều_kiện}(R)` — giữ những dòng thỏa điều kiện.
- Chiếu: `π_{trường_1, trường_2, ...}(R)` — chỉ giữ những thuộc tính đã chọn.

**Lưu ý:** Phép chiếu trong đại số quan hệ cổ điển dùng ngữ nghĩa tập hợp nên loại bỏ các bộ trùng nhau. Trong mảng JavaScript hoặc truy vấn `SELECT` SQL thông thường, chọn trường **không tự loại trùng bản ghi**. Nếu cần loại trùng, phải quy định một phép xử lý riêng (`DISTINCT`, `Set` hoặc gom nhóm theo khóa phù hợp).

## 2. Ví dụ xuyên suốt bằng TypeScript

Hãy thiết kế mô hình dữ liệu nguồn độc lập với màn hình hiển thị:

```ts
type LessonStatus = "not_started" | "in_progress" | "completed";

type ProgressRecord = Readonly<{
  learnerId: string;
  learnerEmail: string;
  courseId: string;
  lessonId: string;
  status: LessonStatus;
  secondsSpent: number;
  updatedAtIso: string;
  internalNote?: string;
}>;

const progressRecords: readonly ProgressRecord[] = [
  {
    learnerId: "L-01", learnerEmail: "l01@example.test",
    courseId: "COURSE-DOP", lessonId: "LESSON-01",
    status: "completed", secondsSpent: 300,
    updatedAtIso: "2026-12-01T09:00:00Z", internalNote: "Đã đối soát"
  },
  {
    learnerId: "L-01", learnerEmail: "l01@example.test",
    courseId: "COURSE-DOP", lessonId: "LESSON-02",
    status: "in_progress", secondsSpent: 120,
    updatedAtIso: "2026-12-02T10:00:00Z"
  },
  {
    learnerId: "L-02", learnerEmail: "l02@example.test",
    courseId: "COURSE-DOP", lessonId: "LESSON-01",
    status: "completed", secondsSpent: 240,
    updatedAtIso: "2026-12-02T11:00:00Z"
  },
  {
    learnerId: "L-01", learnerEmail: "l01@example.test",
    courseId: "COURSE-SQL", lessonId: "LESSON-01",
    status: "completed", secondsSpent: 180,
    updatedAtIso: "2026-12-03T11:00:00Z"
  }
];
```

Các trường nguồn mô tả sự thật nghiệp vụ; chúng không cần chứa phương thức `render()` hoặc `save()`. Màn hình tiến độ của học viên không cần biết email, ghi chú nội bộ hay tổng số giây đã học để hiển thị tên bài và trạng thái.

### Bước 1 — lọc đúng bản ghi

```ts
const learnerRows = progressRecords.filter(row =>
  row.learnerId === "L-01" && row.courseId === "COURSE-DOP"
);

console.log(learnerRows.length); // 2
```

Hàm `filter()` trả về **mảng mới** gồm các phần tử thỏa điều kiện. Mảng gốc vẫn có bốn phần tử. Tuy nhiên, các phần tử được giữ **vẫn là tham chiếu đến các đối tượng cũ**; `filter()` không sao chép sâu từng bản ghi.

### Bước 2 — chiếu đúng các trường cần thiết

```ts
type LearnerProgressView = Readonly<{
  lessonId: string;
  status: LessonStatus;
  updatedAtIso: string;
}>;

function toLearnerProgressView(row: ProgressRecord): LearnerProgressView {
  return {
    lessonId: row.lessonId,
    status: row.status,
    updatedAtIso: row.updatedAtIso
  };
}

const viewRows = learnerRows.map(toLearnerProgressView);

console.log(viewRows);
// [
//   { lessonId: "LESSON-01", status: "completed",
//     updatedAtIso: "2026-12-01T09:00:00Z" },
//   { lessonId: "LESSON-02", status: "in_progress",
//     updatedAtIso: "2026-12-02T10:00:00Z" }
// ]
```

Hàm `map()` trả về mảng mới; `toLearnerProgressView()` tạo đối tượng mới với **danh sách trường được cho phép**. Như vậy, kết quả không chứa `learnerEmail`, `secondsSpent`, `internalNote` hoặc `courseId`. Không có dữ liệu nguồn nào bị xóa khỏi kho lưu trữ chỉ vì không xuất hiện trong kết quả.

### Bước 3 — ghép thành một hàm biến đổi độc lập

```ts
function getLearnerProgressView(
  rows: readonly ProgressRecord[],
  learnerId: string,
  courseId: string
): readonly LearnerProgressView[] {
  return rows
    .filter(row =>
      row.learnerId === learnerId && row.courseId === courseId
    )
    .map(toLearnerProgressView);
}

const displayed = getLearnerProgressView(
  progressRecords, "L-01", "COURSE-DOP"
);
console.log(displayed.length); // 2
```

Hàm này không truy vấn SQL, không sửa dữ liệu gốc, không đọc biến toàn cục và không biết giao diện sẽ dựng bằng framework nào. Cùng đầu vào sẽ cho cùng kết quả. Ta có thể kiểm thử bằng mảng mẫu, sau đó để lớp điều phối quyết định khi nào lấy dữ liệu và khi nào trả JSON.

## 3. Điều kiện lọc phải mô tả đúng nghiệp vụ

Về mặt kỹ thuật, một bộ lọc thường là hàm `predicate` nhận bản ghi và trả `boolean`. Về mặt nghiệp vụ, điều kiện phải phản ánh **chính xác định nghĩa của tập kết quả**.

Ví dụ, lọc những bài đã hoàn thành trong một khóa:

```ts
function completedInCourse(
  rows: readonly ProgressRecord[],
  courseId: string
): readonly ProgressRecord[] {
  return rows.filter(row =>
    row.courseId === courseId && row.status === "completed"
  );
}

console.log(completedInCourse(progressRecords, "COURSE-DOP").length);
// 2: L-01/LESSON-01 và L-02/LESSON-01
```

Trong ví dụ này, `status === "completed"` chính xác hơn điều kiện “khác `not_started`”, bởi trạng thái `in_progress` **chưa có nghĩa là hoàn thành**.

Một số điểm dễ gây lỗi:

- **Kiểu dữ liệu:** so sánh `"1"` và `1` trong JavaScript cho kết quả khác nhau với `===`; không tự ép kiểu dữ liệu từ nguồn ngoài nếu hợp đồng không quy định.
- **Giá trị `0`, `false`, chuỗi rỗng:** `filter(row => row.secondsSpent)` sẽ loại cả bản ghi có `secondsSpent === 0`, dù số giây bằng 0 có thể là giá trị hợp lệ. Hãy viết điều kiện rõ ý nghĩa như `row.secondsSpent >= 0` hoặc `row.secondsSpent > 0`.
- **Trường tùy chọn:** `internalNote` vắng mặt khác với một ghi chú có nội dung; điều kiện `if (row.internalNote)` gộp cả `undefined` và chuỗi rỗng thành trường hợp sai.
- **Thời gian:** muốn lọc theo ngày/tháng cần xác định múi giờ và cách so sánh. Chuỗi ISO 8601 được chuẩn hóa cùng chuẩn UTC có thể so sánh theo từ điển, nhưng không nên giả định mọi chuỗi ngày giờ đều có cùng định dạng và múi giờ.
- **Quyền truy cập:** lọc trên `learnerId` do người gọi tùy ý gửi không đủ để bảo vệ dữ liệu. Máy chủ phải xác định và kiểm tra danh tính/quyền truy cập trước khi chọn bản ghi trả ra.

Nếu tập bản ghi biểu diễn **sự kiện lịch sử** thay vì trạng thái hiện tại, cùng một học viên và bài học có thể có nhiều dòng. Khi đó `filter(status === "completed")` sẽ đếm số *sự kiện hoàn thành*, chưa chắc là số *bài đã hoàn thành duy nhất*. Cần thống nhất khóa, quy tắc chọn trạng thái mới nhất hoặc cách gom nhóm trước khi diễn giải kết quả.

## 4. Chọn trường theo danh sách cho phép

Khi trả dữ liệu qua API, cách chiếu trường thường an toàn và dễ bảo trì nhất là **tạo bản ghi đích bằng danh sách trường được phép**:

```ts
function toSafeView(row: ProgressRecord): LearnerProgressView {
  return {
    lessonId: row.lessonId,
    status: row.status,
    updatedAtIso: row.updatedAtIso
  };
}
```

Không nên mặc định sao chép toàn bản ghi rồi xóa vài trường:

```ts
// Ví dụ cần tránh khi xây dựng dữ liệu API:
const copied = { ...progressRecords[0] };
delete copied.internalNote;
// copied vẫn chứa learnerEmail, secondsSpent và những trường khác.
// Nếu mô hình sau này thêm một trường nhạy cảm mới, nó có thể bị gửi đi.
```

Đoạn minh họa trên thể hiện một **rủi ro thiết kế**: danh sách loại trừ phải được cập nhật mỗi khi mô hình nguồn mở rộng. Còn với danh sách cho phép (`toSafeView`), trường mới của nguồn không tự lọt vào DTO. Trong TypeScript, phép `delete` còn chịu ràng buộc kiểu và chỉ phù hợp với các thuộc tính có thể xóa; ở đây `internalNote` là trường tùy chọn.

Tương tự, cú pháp rest:

```ts
const { learnerEmail, internalNote, ...rest } = progressRecords[0];
// `rest` vẫn chứa mọi trường nguồn khác, gồm cả các trường thêm sau này.
```

Hữu ích khi nội bộ thực sự muốn “mọi trường trừ hai trường”, nhưng **không nên coi đó là cơ chế kiểm soát các trường được công khai**. Với các cấu trúc lồng nhau, spread/rest còn là phép sao chép nông; tham chiếu con có thể vẫn được chia sẻ.

### Phép chiếu làm thay đổi hợp đồng đầu ra

Sau phép chiếu, kiểu dữ liệu là `LearnerProgressView`, **không còn là `ProgressRecord`**. Một hàm cần `secondsSpent` không thể tính tổng từ DTO đã bỏ trường đó. Vì vậy, các bước biến đổi phải được sắp xếp sao cho mọi phép xử lý vẫn có đủ dữ liệu cần thiết.

Ví dụ, nếu cần tổng thời gian học và danh sách bài:

```ts
type LearnerProgressSummary = Readonly<{
  totalSeconds: number;
  lessons: readonly LearnerProgressView[];
}>;

function summarizeLearnerProgress(
  rows: readonly ProgressRecord[],
  learnerId: string,
  courseId: string
): LearnerProgressSummary {
  const selected = rows.filter(row =>
    row.learnerId === learnerId && row.courseId === courseId
  );
  return {
    totalSeconds: selected.reduce(
      (total, row) => total + row.secondsSpent, 0
    ),
    lessons: selected.map(toLearnerProgressView)
  };
}
```

Ta tính `totalSeconds` từ nguồn đã lọc **trước hoặc song song với** việc chiếu sang DTO, vì trường này không còn tồn tại ở bản ghi giao diện. Nếu `secondsSpent` là số từ API ngoài, cần kiểm tra nó là số nguyên không âm và tổng không vượt phạm vi số an toàn trước khi tính; khai báo `number` một mình không đảm bảo điều đó.

## 5. Thứ tự lọc và chọn trường

Một pipeline phổ biến trong ứng dụng là:

```mermaid
flowchart LR
    R[Dữ liệu nguồn] --> V[Kiểm tra hợp đồng]
    V --> F[Lọc những bản ghi cần thiết]
    F --> A[Tính toán còn cần trường gốc]
    A --> P[Chiếu sang hợp đồng kết quả]
    P --> O[Trả API / lưu / hiển thị]
```

**Lọc trước, chiếu sau** thường hợp lý khi điều kiện lọc cần những trường sẽ bị loại khỏi đầu ra, và khi việc tạo DTO có chi phí đáng kể. Trong ví dụ tiến độ, ta lọc bằng `learnerId` và `courseId`, rồi mới bỏ những trường ấy khỏi kết quả hiển thị.

Tuy nhiên, thứ tự không phải quy luật cố định. Nếu phép chiếu đã bao gồm đủ trường dùng để lọc, hai thứ tự có thể tạo kết quả tương đương; nếu phép chiếu bỏ mất trường dùng để lọc, không thể đổi thứ tự tùy ý. Các phép biến đổi khác như sắp xếp, gom nhóm, lấy trang (`pagination`) và khử trùng cũng ảnh hưởng ý nghĩa:

```text
Lọc → Sắp xếp → Lấy 10 bản ghi đầu → Chọn trường
```

Luồng trên khác với:

```text
Lấy 10 bản ghi đầu → Lọc → Chọn trường
```

Ở luồng thứ hai, nếu 10 bản ghi đầu có ít phần tử thỏa điều kiện thì kết quả có thể chưa đủ 10 bản ghi, dù toàn bộ tập dữ liệu còn nhiều phần tử hợp lệ. Khi làm phân trang, cần chọn bộ lọc, thứ tự ổn định và cách tính tổng số bản ghi cho phù hợp.

### Lọc, chiếu và khử trùng là ba việc khác nhau

```ts
const codes = ["A", "A", "B"];
const projected = codes.map(code => ({ code }));
console.log(projected.length); // 3 — không tự khử trùng

const uniqueCodes = [...new Set(codes)];
console.log(uniqueCodes); // ["A", "B"]
```

Với bản ghi phức tạp, muốn loại trùng cần xác định **khóa nghiệp vụ**. Hai bản ghi khác nhau về thời điểm có thể cùng `learnerId` và `lessonId` nhưng phản ánh hai sự kiện khác nhau; xóa bừa một bản ghi có thể làm mất lịch sử quan trọng.

## 6. Loại bỏ dữ liệu không cần thiết khác với xóa dữ liệu gốc

Trong công việc thực tế, cụm “loại bỏ dữ liệu” có thể chỉ ba hành động rất khác nhau:

| Hành động | Thực chất | Ví dụ | Tác động |
|---|---|---|---|
| **Bỏ khỏi kết quả** | Tạo bản chiếu ít trường hơn | Trả `lessonId` và `status` cho giao diện | Dữ liệu nguồn vẫn còn nguyên. |
| **Loại khỏi tập làm việc** | Bỏ các dòng không thỏa điều kiện | Chỉ xử lý tiến độ của `COURSE-DOP` | Không thay đổi dữ liệu bền vững. |
| **Xóa ở nguồn lưu trữ** | Thay đổi dữ liệu có tính bền vững | Xóa bản ghi khỏi SQL | Cần quyền, giao dịch, chính sách lưu giữ và xử lý khôi phục nếu có. |

Phần lớn phép `filter()` và `map()` trong ví dụ là **biến đổi dữ liệu đọc**, không phải lệnh xóa ở cơ sở dữ liệu. Việc bỏ trường nhạy cảm khỏi một DTO không tự động xóa trường đó khỏi cơ sở dữ liệu, log, cache hay bản sao đã được gửi trước đó.

Tách rõ ba ý nghĩa này quan trọng khi bàn về bảo mật và vòng đời dữ liệu. Chẳng hạn, giảm dữ liệu trả về API giúp hạn chế lộ thông tin không cần thiết, nhưng không thay thế kiểm tra quyền và chính sách xử lý dữ liệu cá nhân của hệ thống.

## 7. Thực hiện lọc và chiếu ngay tại cơ sở dữ liệu

Nếu dữ liệu đang nằm trong một cơ sở dữ liệu quan hệ và ứng dụng chỉ cần một phần nhỏ, có thể đẩy lọc và chọn trường xuống truy vấn:

```sql
SELECT lesson_id, status, updated_at_iso
FROM lesson_progress
WHERE learner_id = :learner_id
  AND course_id = :course_id
ORDER BY lesson_id;
```

`WHERE` chọn những dòng đáp ứng điều kiện; danh sách cột sau `SELECT` xác định những trường được trả về. Trình điều khiển hoặc lớp ánh xạ có thể chuyển tên cột `lesson_id` thành `lessonId` trong DTO ứng dụng. Cú pháp tham số `:learner_id` là dạng minh họa; cú pháp thực tế thay đổi theo hệ quản trị/driver. **Luôn dùng tham số truy vấn**, không ghép trực tiếp chuỗi định danh người dùng vào SQL.

So với `SELECT *` rồi lọc/chiếu toàn bộ ở ứng dụng, truy vấn trên có thể giảm số dòng, số cột và dữ liệu truyền qua mạng. Tuy nhiên, lợi ích thực tế còn phụ thuộc chỉ mục, kế hoạch truy vấn, kích thước bảng và mức độ phù hợp của bộ lọc. Với tập lớn, kiểm tra `EXPLAIN` và đo thời gian truy vấn cùng lượng dữ liệu trả về để quyết định.

Không nên nhầm phép chiếu SQL với việc xóa dữ liệu khỏi bảng. Cũng không nên giả định `SELECT` không có `DISTINCT` tự khử các hàng trùng. Nếu cần đếm số học viên duy nhất đã hoàn thành một bài, có thể cần `COUNT(DISTINCT learner_id)` hoặc quy tắc nhóm dữ liệu đã được xác định.

Đối với API gọi sang dịch vụ khác, nguyên tắc tương tự: chỉ yêu cầu trường và tập bản ghi cần thiết nếu giao thức hỗ trợ, thay vì tải toàn bộ rồi bỏ đi phần lớn. Đầu ra vẫn cần được kiểm tra theo hợp đồng trước khi chuyển cho hàm nghiệp vụ.

## 8. Hiệu năng: giảm bộ nhớ, xử lý theo lô và tính cục bộ

Mỗi lần `filter()` hoặc `map()` trên mảng có `n` phần tử thường phải duyệt dữ liệu một lần, với độ phức tạp thời gian **O(n)** cho mỗi phép khi điều kiện và phép chiếu có chi phí hằng số. Trong ví dụ hai bước, `filter` tạo một mảng tạm chứa `k` phần tử thỏa điều kiện và `map` tạo tiếp `k` đối tượng kết quả. Chi phí có thể hoàn toàn chấp nhận được với dữ liệu thông thường; khi xử lý hàng triệu bản ghi, cần đo lượng cấp phát và thời gian thực tế.

### Gộp thao tác vào một vòng lặp khi có lý do

Để tránh mảng tạm do `filter()` tạo ra, có thể dùng một vòng lặp và chỉ cấp phát bản ghi đích cho phần tử được giữ:

```ts
function getLearnerProgressViewOnePass(
  rows: readonly ProgressRecord[],
  learnerId: string,
  courseId: string
): readonly LearnerProgressView[] {
  const result: LearnerProgressView[] = [];
  for (const row of rows) {
    if (row.learnerId !== learnerId || row.courseId !== courseId) {
      continue;
    }
    result.push(toLearnerProgressView(row));
  }
  return result;
}
```

`result.push()` là **biến đổi một bộ đệm cục bộ chỉ hàm sở hữu**; nó không sửa `rows` hay những đối tượng nguồn. Đây là một sự đánh đổi hợp lý trong DOP khi muốn giảm cấp phát trung gian mà vẫn giữ hợp đồng đầu vào/đầu ra rõ ràng. Không nên khẳng định vòng lặp luôn nhanh hơn `filter().map()`; trình tối ưu, loại dữ liệu và kích thước tập có thể tạo kết quả khác nhau. Hãy benchmark với tải đại diện nếu hiệu năng là yêu cầu quan trọng.

### Biểu diễn vật lý có thể khác biểu diễn nghiệp vụ

Khi tính thống kê trên số lượng lớn bản ghi, chương trình có thể không cần đọc `learnerEmail` hoặc `internalNote` trong vòng lặp nóng. Một số đường xử lý chuyên biệt có thể chuyển dữ liệu đã kiểm tra thành **Structure of Arrays (SoA)**:

```text
Array of Structures (AoS):
[
  { lessonId: "A", statusCode: 2, secondsSpent: 300 },
  { lessonId: "B", statusCode: 1, secondsSpent: 120 }
]

Structure of Arrays (SoA):
lessonIds:      ["A", "B"]
statusCodes:    [2,   1]
secondsSpent:   [300, 120]
```

Để giữ đúng nghĩa của mỗi bản ghi, các cột phải có **cùng số phần tử**, và các phần tử cùng chỉ số phải thuộc cùng một đối tượng logic. Nếu chỉ tính số lượng theo trạng thái, dữ liệu dạng cột giúp đọc liên tiếp `statusCodes` mà không cần các trường khác. Những phép tính trên mảng số đồng nhất có thể được bộ biên dịch hoặc công cụ tính toán tận dụng **SIMD** trong điều kiện phù hợp; còn **ECS** trong trò chơi/mô phỏng dùng các component và system để xử lý những tập thực thể có dữ liệu phù hợp. Đó là các cách tổ chức chuyên biệt có liên hệ với tư duy chọn đúng dữ liệu cần xử lý.

Tính cục bộ bộ nhớ, SIMD và batch **không tự động làm một phép chiếu nhanh hơn**. Việc mã hóa lại dữ liệu, chuyển từ AoS sang SoA và quản lý bộ đệm đều có chi phí. Chỉ tối ưu sau khi xác định truy cập nào là điểm nghẽn, sau đó đo thông lượng, thời gian, bộ nhớ và chi phí chuyển đổi.

## 9. Xác thực hợp đồng sau phép biến đổi

Lọc và chiếu **không tự xác thực dữ liệu đầu vào**. Nếu `status` từ API là chuỗi sai chính tả như `"compeleted"`, phép `map` vẫn có thể sao chép giá trị đó vào DTO nếu dữ liệu chưa qua bước kiểm tra khi chạy. Khai báo `ProgressRecord` trong TypeScript không tự kiểm tra JSON từ mạng.

Hợp đồng đầu ra của ví dụ có thể ghi rõ:

- `lessonId` phải là chuỗi không rỗng; `status` phải thuộc đúng tập `LessonStatus`.
- `updatedAtIso` phải biểu diễn thời điểm theo định dạng thời gian đã thống nhất.
- Các trường `learnerEmail` và `internalNote` không xuất hiện trong DTO công khai.
- Mỗi bản ghi kết quả thuộc đúng học viên, khóa học và phạm vi dữ liệu người gọi được phép xem.
- Nếu cần danh sách không trùng bài học, phải xác định khóa và quy tắc chọn bản ghi, vì `filter`/`map` không bảo đảm điều đó.

Nên tách các bước **xác thực dữ liệu bên ngoài → xác thực quyền/ngữ cảnh → lọc và biến đổi → định dạng đầu ra**. Việc xác thực đầu ra cũng hữu ích ở các ranh giới quan trọng, nhất là khi nhiều nguồn hoặc nhiều phiên bản schema cùng cung cấp dữ liệu.

### Kiểm thử tính đúng đắn và bất biến

Với dữ liệu mẫu ở trên, những kiểm tra đáng làm gồm:

| Trường hợp | Kết quả mong đợi |
|---|---|
| Học viên `L-01`, khóa `COURSE-DOP` | Hai dòng: `LESSON-01` hoàn thành, `LESSON-02` đang học. |
| Học viên `L-02`, khóa `COURSE-DOP` | Một dòng: `LESSON-01` hoàn thành. |
| Học viên không có bản ghi | Mảng rỗng `[]`, không phát sinh lỗi bất thường. |
| Mô hình nguồn thêm trường `internalToken` | DTO vẫn chỉ có ba trường được cho phép. |
| Đầu vào chứa dữ liệu sai kiểu hoặc sai trạng thái | Bị từ chối tại bước xác thực, không âm thầm đưa vào DTO. |
| Sau khi lấy kết quả, kiểm tra `progressRecords` | Mảng gốc và các đối tượng nguồn không bị thay đổi. |

Cũng cần kiểm thử thứ tự kết quả nếu giao diện hoặc phân trang phụ thuộc vào thứ tự. `filter()` và `map()` giữ thứ tự tương đối của các phần tử được chọn, nhưng **không tự sắp xếp**. Nếu cần thứ tự theo thời gian, phải thêm bước sắp xếp tường minh; ví dụ dùng `[...selected].sort(...)` để không sửa mảng nguồn, hoặc `toSorted()` ở môi trường hỗ trợ.

## 10. Những sai lầm thường gặp

| Sai lầm | Vì sao có vấn đề | Cách xử lý |
|---|---|---|
| Trả nguyên bản ghi nguồn cho client rồi nhờ client bỏ trường | Gửi thừa thông tin và tăng khả năng lộ dữ liệu | Chiếu trường được phép ở phía máy chủ trước khi trả kết quả. |
| Sao chép `{ ...record }` rồi xóa một vài khóa | Trường mới có thể vô tình xuất hiện trong kết quả | Dùng danh sách cho phép khi xây dựng DTO. |
| Chiếu quá sớm làm mất trường cần tính toán | Hàm tiếp theo thiếu dữ liệu hoặc phải tải lại nguồn | Định nghĩa pipeline theo nhu cầu của từng bước. |
| Lọc theo giá trị truthy thay vì điều kiện nghiệp vụ | Loại sai `0`, `false` hoặc giá trị tùy chọn hợp lệ | Viết biểu thức so sánh rõ ràng. |
| Dùng `map` rồi tưởng đã loại trùng | Có thể còn nhiều bản ghi cùng khóa | Khử trùng hoặc gom nhóm theo khóa nghiệp vụ. |
| Lấy trang trước khi lọc | Kết quả không phản ánh đúng tập dữ liệu cần xem | Xác định đúng thứ tự lọc, sắp xếp và phân trang. |
| Lặp `filter` trong vòng lặp để tìm các bản ghi liên quan | Có thể tạo chi phí quét lặp lại lớn | Gom nhóm/index bằng `Map` hoặc truy vấn phù hợp. |
| Tối ưu SoA/SIMD trước khi đo đạc | Chi phí chuyển đổi có thể cao hơn lợi ích | Benchmark trên dữ liệu và tác vụ thực tế. |

## 11. Bài tập vận dụng

Một nền tảng học tập có danh sách bản ghi tiến độ với `learnerId`, `courseId`, `lessonId`, `status`, `secondsSpent`, `updatedAtIso`, `learnerEmail` và `internalNote`. Tính năng mới cần hiển thị một bảng các bài chưa hoàn thành của một học viên, đồng thời trả tổng thời gian học cho khóa đang xem.

1. Viết điều kiện lọc để giữ đúng học viên, đúng khóa và trạng thái `not_started` hoặc `in_progress`. Tại sao không nên lọc bằng `status !== "completed"` khi hệ thống có thể thêm trạng thái mới trong tương lai?
2. Thiết kế DTO công khai chỉ có `lessonId`, `status` và `updatedAtIso`. Giải thích vì sao chọn trường bằng danh sách cho phép dễ kiểm soát hơn việc xóa `learnerEmail` khỏi một bản sao toàn bộ.
3. Tổng thời gian học nên được tính trên **mọi bài thuộc khóa** hay chỉ trên **các bài chưa hoàn thành**? Hãy xác định yêu cầu nghiệp vụ trước khi chọn thứ tự lọc và tổng hợp.
4. Nếu cần sắp xếp theo thời điểm cập nhật rồi phân trang, nên đặt hai thao tác này ở đâu so với bước lọc và chiếu?
5. Nếu có hàng triệu bản ghi trong SQL, hãy viết một truy vấn chỉ lấy các cột cần thiết, rồi nêu cách dùng chỉ mục, `EXPLAIN` và phép đo để đánh giá hiệu năng.
6. Nếu dữ liệu được chuyển sang các mảng SoA, hãy chỉ ra những bất biến cần giữ để các cột không bị lệch hàng.

**Ghi nhớ:** Lọc xác định **những bản ghi được giữ**; phép chiếu xác định **những trường được giữ trong mỗi bản ghi**. Loại bỏ dữ liệu khỏi kết quả không đồng nghĩa với xóa dữ liệu gốc. Trong DOP, hãy mô tả các phép biến đổi bằng hàm có hợp đồng rõ, chọn đúng dữ liệu cho từng tác vụ, tránh sao chép hoặc công khai trường không cần thiết và chỉ tối ưu bố trí bộ nhớ khi phép đo cho thấy lợi ích.
