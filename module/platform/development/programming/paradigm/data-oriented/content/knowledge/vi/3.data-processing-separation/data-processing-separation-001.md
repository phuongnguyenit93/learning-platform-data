# Mô hình dữ liệu độc lập với các thao tác sử dụng dữ liệu

Trong **Data Oriented Programming (DOP)**, dữ liệu được xem là đầu vào và đầu ra tường minh của các phép xử lý. Một quyết định thiết kế quan trọng là xây dựng **mô hình dữ liệu có ý nghĩa riêng**, không phụ thuộc vào việc hiện tại đang có những hàm, màn hình hay quy trình nào sử dụng nó. Khi đó, một tập dữ liệu có thể được dùng để kiểm tra hợp lệ, tính toán, tổng hợp, lưu trữ hoặc hiển thị mà không buộc các thao tác ấy phải được cài đặt bên trong chính cấu trúc dữ liệu.

Chủ đề này thuộc chương **Tách dữ liệu và xử lý**. Nó là nền tảng để viết chương trình dễ hiểu, giảm trạng thái biến đổi, kiểm thử từng phép biến đổi độc lập và, khi cần, thay đổi cách tổ chức dữ liệu để xử lý theo lô, khai thác tính cục bộ bộ nhớ, ECS hoặc SIMD. Những kỹ thuật hiệu năng đó là các lựa chọn bổ sung, không phải điều kiện bắt buộc của một mô hình dữ liệu độc lập.

## 1. “Độc lập” nghĩa là gì?

Giả sử một bản ghi tiến độ học tập chứa mã học viên, mã khóa học, mã bài học và trạng thái hoàn thành. Cùng một bản ghi có thể được dùng bởi nhiều yêu cầu:

- Giao diện học viên hiển thị bài đã hoàn thành.
- Hệ thống kiểm tra điều kiện cấp chứng chỉ.
- Bộ phận phân tích thống kê tỷ lệ hoàn thành theo khóa học.
- Tác vụ nền xuất báo cáo hoặc đồng bộ sang dịch vụ khác.

**Mô hình dữ liệu** trả lời: *Đây là dữ liệu gì, gồm những trường nào, mỗi trường có ý nghĩa và ràng buộc gì?* **Thao tác xử lý** trả lời: *Với dữ liệu này, cần tính toán hoặc tạo ra kết quả nào?* **Lớp tích hợp** trả lời: *Dữ liệu đi vào/ra bằng HTTP, SQL, tệp hay hàng đợi như thế nào?*

Mô hình độc lập có các đặc điểm:

1. **Đại diện cho khái niệm miền nghiệp vụ:** trường `lessonId` biểu diễn danh tính bài học, không biểu diễn tên cột của một màn hình cụ thể.
2. **Không gắn với một thao tác duy nhất:** thêm chức năng tính tiến độ không đòi hỏi thêm phương thức vào từng bản ghi.
3. **Có hợp đồng rõ ràng:** người đọc biết kiểu, đơn vị, tập giá trị hợp lệ và các bất biến cần duy trì.
4. **Có thể chuyển qua nhiều ranh giới:** dữ liệu có thể được ánh xạ từ cơ sở dữ liệu sang cấu trúc trong bộ nhớ rồi sang DTO của API mà logic nghiệp vụ không phụ thuộc vào cách truyền tải.
5. **Dễ suy luận và kiểm thử:** có thể đưa dữ liệu mẫu vào một hàm xử lý và so sánh với kết quả kỳ vọng.

“Độc lập” **không có nghĩa là không có quan hệ nào với thao tác xử lý**. Mô hình vẫn cần được thiết kế theo nhu cầu miền nghiệp vụ và kiểu truy cập thực tế. Nó cũng không có nghĩa là bỏ qua ràng buộc, phân quyền hay vòng đời dữ liệu; những quy tắc đó cần được thực thi ở vị trí thích hợp.

## 2. Ví dụ xuyên suốt: dữ liệu tiến độ học tập

Một nền tảng học trực tuyến cần lưu **trạng thái hiện tại của mỗi bài học đối với mỗi học viên**. Hãy bắt đầu bằng kiểu dữ liệu thuần trong TypeScript:

```ts
type LessonStatus = "not_started" | "in_progress" | "completed";

type LessonProgress = Readonly<{
  learnerId: string;
  courseId: string;
  lessonId: string;
  status: LessonStatus;
  updatedAtIso: string; // Thời điểm cập nhật, UTC ISO 8601
}>;

const progress: readonly LessonProgress[] = [
  {
    learnerId: "learner-01",
    courseId: "course-dop",
    lessonId: "lesson-01",
    status: "completed",
    updatedAtIso: "2026-12-01T09:00:00Z"
  },
  {
    learnerId: "learner-01",
    courseId: "course-dop",
    lessonId: "lesson-02",
    status: "in_progress",
    updatedAtIso: "2026-12-02T09:00:00Z"
  }
];
```

Mỗi phần tử mô tả **một trạng thái tại một thời điểm**, không chứa phương thức `display()`, `save()`, `sendNotification()` hay `calculateCompletion()`. Kiểu `LessonProgress` không cần biết ai sẽ đọc nó. Đây là một quyết định thiết kế: dữ liệu và hành vi tiêu thụ dữ liệu được mô tả riêng.

### Hợp đồng dữ liệu cần nói rõ hơn kiểu TypeScript

| Thành phần | Ý nghĩa và quy tắc |
|---|---|
| `learnerId`, `courseId`, `lessonId` | Định danh không rỗng; bộ ba `(learnerId, courseId, lessonId)` là khóa duy nhất của **bản ghi trạng thái hiện tại**. |
| `status` | Chỉ nhận `not_started`, `in_progress` hoặc `completed`. |
| `updatedAtIso` | Thời điểm cập nhật theo chuẩn thời gian đã thống nhất; ở ví dụ này dùng chuỗi UTC ISO 8601. |
| Tập bản ghi | Không có hai bản ghi trạng thái hiện tại mang cùng khóa; bản ghi thuộc đúng học viên, khóa học và bài học hợp lệ. |

Ràng buộc duy nhất là một phần của **hợp đồng cấp tập dữ liệu**, không thể biểu đạt chỉ bằng kiểu của từng đối tượng. Trong triển khai thực tế, có thể dùng khóa duy nhất ở cơ sở dữ liệu và xác thực đầu vào. Dữ liệu kiểu *sự kiện lịch sử* (mỗi lần chuyển trạng thái là một sự kiện) sẽ có mô hình khác; không nên dùng lẫn với ảnh chụp trạng thái hiện tại.

`Readonly<T>` và `readonly T[]` ngăn một số thao tác gán lại khi kiểm tra kiểu, nhưng **không tự bất biến hóa dữ liệu tại thời gian chạy**, không kiểm tra JSON từ bên ngoài và không ngăn mọi kiểu biến đổi sâu. Nếu cần bảo đảm bất biến khi chạy, phải kiểm soát tham chiếu, sao chép hoặc dùng cơ chế bảo vệ phù hợp.

## 3. Viết thao tác thành hàm riêng

Với cấu trúc dữ liệu đã xác định, các thao tác có thể nhận và trả về giá trị tường minh. Ví dụ, một hàm đếm bài hoàn thành và một hàm tạo danh sách trạng thái cho giao diện sử dụng chung kiểu `LessonProgress`:

```ts
function countCompleted(
  rows: readonly LessonProgress[],
  learnerId: string,
  courseId: string
): number {
  return rows.filter(
    row =>
      row.learnerId === learnerId &&
      row.courseId === courseId &&
      row.status === "completed"
  ).length;
}

function lessonStatesForLearner(
  rows: readonly LessonProgress[],
  learnerId: string,
  courseId: string
): ReadonlyArray<Readonly<{ lessonId: string; status: LessonStatus }>> {
  return rows
    .filter(row => row.learnerId === learnerId && row.courseId === courseId)
    .map(row => ({ lessonId: row.lessonId, status: row.status }));
}

console.log(countCompleted(progress, "learner-01", "course-dop"));
// 1

console.log(lessonStatesForLearner(progress, "learner-01", "course-dop"));
// [{ lessonId: 'lesson-01', status: 'completed' },
//  { lessonId: 'lesson-02', status: 'in_progress' }]
```

Hai hàm không phụ thuộc lẫn nhau, không phải mở rộng một lớp `LessonProgress` bằng phương thức mới và không làm thay đổi mảng đầu vào. Muốn thêm thao tác thống kê số bài đang học, có thể thêm **một hàm mới** với cùng hợp đồng dữ liệu.

Đây cũng là lý do các phép xử lý thuần thuận tiện khi kiểm thử: không cần khởi động cơ sở dữ liệu hoặc giả lập trình duyệt chỉ để chứng minh hai bản ghi mẫu có đúng một bài đã hoàn thành.

### Thao tác cập nhật cũng có thể được biểu diễn rõ ràng

Một thao tác thay đổi tiến độ không nhất thiết phải sửa trực tiếp bản ghi đang được chia sẻ. Có thể nhận dữ liệu cũ và trả về **giá trị mới**:

```ts
type ProgressKey = Pick<
  LessonProgress,
  "learnerId" | "courseId" | "lessonId"
>;

function sameKey(row: LessonProgress, key: ProgressKey): boolean {
  return row.learnerId === key.learnerId &&
    row.courseId === key.courseId &&
    row.lessonId === key.lessonId;
}

function markCompleted(
  rows: readonly LessonProgress[],
  key: ProgressKey,
  updatedAtIso: string
): readonly LessonProgress[] {
  const completed: LessonProgress = {
    ...key,
    status: "completed",
    updatedAtIso
  };

  const exists = rows.some(row => sameKey(row, key));

  return exists
    ? rows.map(row => sameKey(row, key) ? completed : row)
    : [...rows, completed];
}

const updated = markCompleted(
  progress,
  { learnerId: "learner-01", courseId: "course-dop", lessonId: "lesson-02" },
  "2026-12-03T10:00:00Z"
);

console.log(countCompleted(updated, "learner-01", "course-dop")); // 2
console.log(countCompleted(progress, "learner-01", "course-dop")); // 1
```

Hàm `markCompleted` không gọi `Date.now()` và không ghi trực tiếp vào kho dữ liệu; thời điểm cập nhật được **truyền qua tham số**, nên cùng đầu vào sẽ cho cùng kết quả. Mảng đầu vào giữ nguyên. Hàm giả định tập bản ghi đã thỏa ràng buộc khóa duy nhất nêu ở trên; nếu có dữ liệu trùng khóa từ nguồn ngoài, cần xử lý lỗi hoặc chuẩn hóa trước.

Việc tạo mảng mới giúp giới hạn vùng có thể bị tác động bởi một thay đổi. Tuy nhiên, sao chép mảng có chi phí theo kích thước dữ liệu; khi xử lý lô lớn, có thể dùng vùng nhớ sở hữu cục bộ và cập nhật tại chỗ có kiểm soát sau khi chứng minh yêu cầu hiệu năng.

## 4. Tách mô hình khỏi cơ sở dữ liệu, API và giao diện

Một lỗi thiết kế thường gặp là dùng nguyên **định dạng lưu trữ** hoặc **định dạng hiển thị** làm mô hình dùng chung cho mọi tầng. Chẳng hạn, trong SQL cột có thể tên `learner_id`, còn API công khai có thể cần `learnerId` và chỉ trả một số trường. Nếu logic nghiệp vụ truy cập tên cột SQL hoặc biết cấu trúc trang HTML, nó sẽ bị ràng buộc với chi tiết kỹ thuật của nơi tiêu thụ.

Ta có thể bố trí các ranh giới như sau:

```mermaid
flowchart TD
    DB[(Cơ sở dữ liệu)] --> A[Ánh xạ và kiểm tra dữ liệu]
    API[HTTP / thông điệp] --> A
    A --> M[LessonProgress: hợp đồng miền nghiệp vụ]
    M --> F1[Đếm bài hoàn thành]
    M --> F2[Cập nhật tiến độ]
    M --> F3[Tổng hợp báo cáo]
    F1 --> OUT[Định dạng kết quả cho bên nhận]
    F2 --> OUT
    F3 --> OUT
    OUT --> UI[Giao diện / API]
    OUT --> S[Lưu trạng thái qua adapter]
```

Sơ đồ diễn tả **luồng khái niệm**, không quy định rằng mọi lần tính toán đều phải đọc dữ liệu từ cả hai nguồn hoặc mọi kết quả đều phải ghi trở lại cơ sở dữ liệu. Trong quy trình thực tế, lớp điều phối chọn tác vụ cần thiết, gọi hàm và tổ chức các tác dụng phụ.

Ví dụ ánh xạ một hàng dữ liệu đã được kiểm tra từ cơ sở dữ liệu sang mô hình chung:

```ts
type ValidatedProgressRow = Readonly<{
  learner_id: string;
  course_id: string;
  lesson_id: string;
  state: LessonStatus;
  updated_at_iso: string;
}>;

function fromDatabaseRow(row: ValidatedProgressRow): LessonProgress {
  return {
    learnerId: row.learner_id,
    courseId: row.course_id,
    lessonId: row.lesson_id,
    status: row.state,
    updatedAtIso: row.updated_at_iso
  };
}

function toLearnerApiView(row: LessonProgress) {
  return {
    lessonId: row.lessonId,
    status: row.status,
    lastUpdatedAt: row.updatedAtIso
  };
}
```

Tên `ValidatedProgressRow` nhắc rằng kiểu khai báo ở đây chỉ an toàn **sau khi đầu vào đã được xác thực**. Dữ liệu đọc từ JSON, driver SQL hoặc hàng đợi có thể thiếu trường, sai kiểu hoặc vi phạm ràng buộc; nó không tự hợp lệ vì đã được ép kiểu TypeScript. Kiểm tra `status`, định danh, thời gian và khóa duy nhất cần diễn ra tại biên dữ liệu phù hợp.

Sau khi tách lớp ánh xạ, ta có thể thay thư viện truy cập SQL, đổi tên cột lưu trữ hoặc sửa cách hiển thị mà không buộc `countCompleted` và `markCompleted` biết về thay đổi ấy. Ngược lại, nếu *ý nghĩa nghiệp vụ* của `status` thay đổi thì hợp đồng dữ liệu và các thao tác liên quan có thể **phải** thay đổi có chủ đích; tính độc lập không thay thế quản lý phiên bản schema.

## 5. Tách hàm xử lý thuần khỏi tác dụng phụ

Mô hình dữ liệu độc lập thường đi cùng ranh giới rõ giữa **phần tính toán** và **phần tương tác với thế giới bên ngoài**.

| Phần việc | Thực hiện ở đâu | Vì sao |
|---|---|---|
| Kiểm tra đầu vào và quyền truy cập | Biên hệ thống / lớp điều phối | Dữ liệu chưa được tin cậy; thao tác có thể phụ thuộc danh tính người gọi. |
| Tính số bài hoàn thành | Hàm nhận `LessonProgress[]` | Kết quả xác định từ đầu vào, dễ kiểm thử. |
| Tạo trạng thái tiến độ mới | Hàm biến đổi dữ liệu | Nhìn rõ giá trị trước/sau mà chưa gây ghi bền vững. |
| Lấy thời gian hiện tại | Lớp điều phối / clock được truyền vào | Thời gian là phụ thuộc bên ngoài. |
| Ghi SQL, gọi HTTP, gửi thông báo | Adapter / dịch vụ điều phối | Đây là tác dụng phụ; có lỗi mạng, giao dịch và yêu cầu thử lại. |

Ví dụ luồng đánh dấu hoàn thành một bài:

```text
1. Nhận yêu cầu và xác thực học viên có quyền cập nhật bài học.
2. Đọc bản ghi trạng thái hiện tại theo khóa (học viên, khóa học, bài học).
3. Xác thực hợp đồng dữ liệu nhận được.
4. Tạo trạng thái mới bằng một hàm biến đổi tường minh.
5. Ghi trạng thái bằng upsert/giao dịch phù hợp với quy tắc đồng thời.
6. Đọc hoặc tính lại kết quả cần trả về; phát sự kiện nếu có yêu cầu.
```

Hai yêu cầu cập nhật đồng thời có thể tranh chấp dữ liệu. Một hàm thuần **không giải quyết tính nguyên tử** của bước ghi; lớp lưu trữ vẫn phải dùng ràng buộc duy nhất, giao dịch, khóa hoặc cơ chế kiểm soát phiên bản khi cần. Nếu gửi thông báo, phải quyết định việc gửi diễn ra sau khi giao dịch thành công và cách xử lý thử lại, tránh thông báo sai hoặc lặp ngoài ý muốn.

Tách biệt như vậy làm rõ lỗi thuộc nhóm nào: dữ liệu đầu vào không hợp lệ, logic biến đổi sai hay giao tiếp với dịch vụ ngoài thất bại.

## 6. Thêm thao tác mới mà không phá mô hình

Một mô hình độc lập phát huy lợi ích khi sản phẩm phát triển. Giả sử hệ thống vừa cần hiển thị tiến độ cá nhân, vừa cần tìm số học viên đã hoàn thành một bài cụ thể. Có thể bổ sung hàm phân tích sau mà không chỉnh kiểu `LessonProgress`:

```ts
function countLearnersCompletedLesson(
  rows: readonly LessonProgress[],
  courseId: string,
  lessonId: string
): number {
  return new Set(
    rows
      .filter(row =>
        row.courseId === courseId &&
        row.lessonId === lessonId &&
        row.status === "completed"
      )
      .map(row => row.learnerId)
  ).size;
}
```

Phép tổng hợp này không cần biết có trang dashboard nào đang hiển thị kết quả. `Set` còn tránh đếm trùng học viên trong kết quả của chính hàm; tuy vậy, nếu dữ liệu trạng thái chứa nhiều bản ghi cùng khóa với các `status` mâu thuẫn nhau, **vẫn cần xử lý vi phạm hợp đồng** thay vì xem `Set` như công cụ sửa dữ liệu nguồn.

Có thể thêm nhiều thao tác khác: lọc bài học còn dang dở, lập báo cáo theo ngày, tạo đầu vào cho mô hình gợi ý hoặc xuất dữ liệu phục vụ phân tích. Những thao tác ấy chia sẻ cấu trúc và quy tắc dữ liệu; chúng có thể được triển khai, thay đổi và kiểm thử độc lập khi đúng ranh giới phụ thuộc.

### Khi nào phải sửa mô hình?

Không nên giữ mô hình bất biến bằng mọi giá. Nếu nghiệp vụ bổ sung thông tin thực sự mới, ví dụ **số lần làm bài kiểm tra** hoặc **nguồn xác nhận hoàn thành**, hợp đồng có thể cần trường mới. Lúc này nên:

1. Xác định trường mới là **dữ liệu gốc** hay **giá trị tính được**. Không lưu số bài hoàn thành trong mọi bản ghi nếu có thể tính tin cậy từ các bản ghi đó và việc lưu trùng gây rủi ro không đồng bộ.
2. Chọn cách chuyển đổi rõ ràng từ phiên bản dữ liệu cũ sang mới; quy định ý nghĩa của trường thiếu thay vì lặng lẽ đoán.
3. Cập nhật trình đọc/ghi, quy tắc xác thực, thao tác bị ảnh hưởng và các trường hợp kiểm thử.
4. Với hệ thống nhiều dịch vụ, cân nhắc khả năng tương thích trước/sau và thứ tự triển khai schema, bộ ghi, bộ đọc.

**Nguyên tắc:** thêm thao tác có thể chỉ cần thêm hàm; đổi ý nghĩa dữ liệu cần thay đổi hợp đồng có kiểm soát.

## 7. Liên hệ với bố trí bộ nhớ và hiệu năng

Biểu diễn như `readonly LessonProgress[]` rất thuận tiện cho nghiệp vụ, API và xử lý số lượng vừa phải. Trong vòng lặp phân tích hàng triệu bản ghi, một chương trình có thể chỉ quan tâm `status` hoặc `courseId`. Lúc đó cần xét **cách đọc dữ liệu trong bộ nhớ**.

```text
Array of Structures (AoS):
records = [
  { learnerId, courseId, lessonId, status, updatedAtIso },
  { learnerId, courseId, lessonId, status, updatedAtIso },
  ...
]

Structure of Arrays (SoA):
learnerIds     = [ ..., ... ]
courseIds      = [ ..., ... ]
lessonIds      = [ ..., ... ]
statusCodes    = [ ..., ... ]
updatedAtTimes = [ ..., ... ]
```

Trong SoA, các phần tử cùng chỉ số phải thuộc **cùng một bản ghi logic**. Dữ liệu có thể được mã hóa thành số, ví dụ `statusCodes = [0, 1, 2]`, sau khi đã thống nhất bảng mã. Mô hình miền nghiệp vụ vẫn có thể dùng tên trạng thái có nghĩa; bước chuyển đổi sang dạng cột là quyết định của đường xử lý cần tối ưu.

Sự tách biệt giữa mô hình và thao tác mở ra những lựa chọn:

- **Xử lý theo lô:** đọc một nhóm bản ghi rồi lọc/tổng hợp trong một lượt, tránh chi phí khởi tạo và gọi dịch vụ trên từng bản ghi.
- **Tính cục bộ (memory locality):** dữ liệu cần đọc liền kề có thể giảm truy cập bộ nhớ không cần thiết và tận dụng bộ nhớ đệm CPU tốt hơn.
- **SIMD:** phép xử lý số đồng dạng trên các cột mã hóa thích hợp có thể được vector hóa, tùy ngôn ngữ, bộ biên dịch, môi trường và kiểu dữ liệu.
- **ECS (Entity Component System):** trong hệ thống có nhiều thực thể và loại thành phần, component chứa dữ liệu, system thao tác trên tập component. Đây là một cách tổ chức dữ liệu và xử lý tách biệt, đặc biệt phổ biến trong trò chơi và mô phỏng; không cần áp dụng ECS cho mọi ứng dụng quản lý tiến độ học.

**Không nên suy ra rằng SoA, batch hoặc SIMD luôn nhanh hơn.** Chuyển dạng dữ liệu tốn thời gian và bộ nhớ; thao tác đọc một bản ghi đầy đủ có thể phù hợp với AoS. Hãy đo thời gian xử lý, cấp phát, lượng dữ liệu đọc và chi phí chuyển đổi trên tải thực tế trước khi chọn cấu trúc tối ưu.

Quan trọng hơn, **mô hình logic độc lập không nhất thiết đồng nghĩa với một cách bố trí vật lý cố định**. Một kiểu dữ liệu miền nghiệp vụ có thể được ánh xạ sang JSON ở API, các cột SQL trong lưu trữ và mảng SoA cho một tác vụ phân tích mà vẫn giữ hợp đồng ngữ nghĩa nhất quán.

## 8. So sánh với việc gắn thao tác vào đối tượng

Lập trình hướng đối tượng có thể gom trạng thái và hành vi trong cùng một thực thể, ví dụ `progress.markCompleted()` hoặc `progress.toReportRow()`. Cách tổ chức này hữu ích nếu đối tượng cần bảo vệ bất biến hoặc điều phối vòng đời phức tạp. Tuy nhiên, nếu mỗi nhu cầu đọc dữ liệu lại thêm một phương thức vào cùng lớp, lớp dễ phải biết cả hiển thị, truy vấn, báo cáo và lưu trữ.

| Câu hỏi thiết kế | Mô hình dữ liệu và hàm riêng | Đối tượng chứa trạng thái và hành vi |
|---|---|---|
| Thêm một báo cáo mới | Thường thêm hàm nhận dữ liệu hiện có | Có thể thêm phương thức hoặc dịch vụ nhận đối tượng |
| Truyền qua API hoặc hàng đợi | Dữ liệu đơn giản thường dễ tuần tự hóa | Có thể cần DTO/mapping để tránh gửi cả hành vi hoặc chi tiết nội bộ |
| Kiểm thử một phép tính | Truyền giá trị đầu vào cụ thể | Có thể cần khởi tạo đối tượng theo bất biến của lớp |
| Bảo vệ chuyển trạng thái phức tạp | Cần thiết kế hàm chuyển trạng thái và lớp điều phối rõ ràng | Đóng gói trong đối tượng có thể diễn đạt tự nhiên |
| Xử lý tập bản ghi lớn | Có thể chọn cách quét, nhóm và bố trí dữ liệu theo tác vụ | Vẫn có thể tối ưu nhưng cần cân nhắc đồ thị đối tượng và cách truy cập |

Hai cách không loại trừ nhau. Có thể giữ một lớp điều phối phiên học, giao dịch và phân quyền trong khi phần tính toán tiến độ dùng các bản ghi dữ liệu tường minh. Cũng không nên kết luận rằng mọi mô hình có phương thức đều xấu hoặc mọi mô hình dữ liệu thuần đều nhanh hơn: quyết định hợp lý phụ thuộc vào yêu cầu và phép đo.

## 9. Lỗi thiết kế thường gặp và cách nhận biết

| Dấu hiệu | Vì sao gây vấn đề | Cách cải thiện |
|---|---|---|
| Mô hình chứa `saveToSql()`, `renderHtml()` và `sendEmail()` | Phụ thuộc vào nhiều hệ thống ngoài; thay đổi giao diện/lưu trữ chạm vào mô hình | Đưa thao tác I/O và trình bày sang adapter, giữ dữ liệu/logic nghiệp vụ tách biệt |
| Mọi giá trị là `Record<string, any>` | Mất hợp đồng, khó phát hiện lỗi trường và trạng thái | Dùng kiểu dữ liệu rõ, union hữu hạn và xác thực lúc chạy |
| Mỗi màn hình có một bản sao mô hình miền nghiệp vụ | Ý nghĩa và quy tắc dễ lệch nhau | Duy trì hợp đồng miền cốt lõi; chỉ ánh xạ sang DTO chuyên biệt ở ranh giới |
| Hàm lặng lẽ sửa đối tượng được truyền vào | Gây tác dụng phụ khó theo dấu và khó kiểm thử | Ưu tiên trả giá trị mới hoặc khai báo rõ nơi được phép biến đổi |
| Tính lại tổng/nhóm cho từng phần tử bằng nhiều lần quét | Có thể tăng chi phí đến bậc hai với tập lớn | Gom thao tác theo lô, dùng chỉ mục/`Map`, hoặc đẩy tổng hợp phù hợp xuống SQL |
| Dữ liệu mới làm đổi nghĩa trường cũ nhưng không đổi schema | Dịch vụ tiêu thụ có thể hiểu sai và tính sai | Phiên bản hóa hợp đồng, di trú dữ liệu và cập nhật các bên phụ thuộc |

Tránh hai cực đoan. Một mặt, **không biến mô hình dữ liệu thành túi khóa-giá trị không quy tắc**. Mặt khác, **không ép mọi quyết định nghiệp vụ vào một lớp chứa hàng chục phương thức** chỉ để chứng minh việc đóng gói. Hợp đồng dữ liệu phải đủ rõ, còn chức năng được đặt tại nơi có trách nhiệm phù hợp.

## 10. Quy trình áp dụng trong dự án

Khi thiết kế một tính năng mới theo tư duy dữ liệu làm trung tâm, có thể đi theo trình tự:

1. **Xác định sự thật cần biểu diễn.** Viết tên thực thể, trường dữ liệu, đơn vị, trạng thái, khóa và quan hệ giữa các bản ghi. Phân biệt dữ liệu gốc với dữ liệu có thể tính ra.
2. **Ghi hợp đồng và bất biến.** Xác định trường bắt buộc, tập giá trị hợp lệ, tính duy nhất, thời gian, quy tắc cập nhật và cách xử lý dữ liệu thiếu.
3. **Liệt kê các thao tác tiêu thụ.** Ví dụ: đếm bài hoàn thành, hiển thị tiến độ, xác nhận điều kiện cấp chứng chỉ, xuất báo cáo.
4. **Viết hàm nhận và trả giá trị rõ ràng.** Đưa đồng hồ hệ thống, cấu hình và dữ liệu cần thiết vào qua tham số; tránh ẩn phụ thuộc bên ngoài trong logic tính toán.
5. **Đặt I/O tại ranh giới.** Chuẩn hóa/kiểm tra dữ liệu từ HTTP, SQL và hàng đợi; ánh xạ từ mô hình sang định dạng đáp ứng từng bên nhận.
6. **Xem xét đồng thời và hiệu năng.** Bảo vệ ghi dữ liệu bằng ràng buộc và giao dịch; tối ưu theo tập lệnh/truy cập thực tế nếu đo lường chỉ ra điểm nghẽn.
7. **Kiểm thử theo hợp đồng.** Thử dữ liệu hợp lệ, sai kiểu, thiếu trường, trùng khóa, chuyển trạng thái, cập nhật đồng thời và trường hợp tập rỗng.

### Tình huống tự luyện

Hệ thống muốn bổ sung tính năng **gửi nhắc nhở cho học viên chưa học tiếp trong bảy ngày**. Hãy thử thiết kế mà không sửa `LessonProgress` chỉ để gắn thêm phương thức `sendReminder()`:

- Hàm thuần nào nhận danh sách tiến độ và **mốc thời gian hiện tại được truyền vào** để trả về danh sách ứng viên cần nhắc?
- Cần thêm dữ liệu gì để phân biệt “chưa học tiếp” với “đã hoàn thành toàn bộ khóa học” (ví dụ danh sách bài thuộc khóa học)?
- Việc kiểm tra quyền nhận thông báo, chống gửi trùng và thực sự gửi thông báo thuộc tầng nào?
- Nếu cần lọc hàng triệu bản ghi, bạn sẽ thử xử lý theo lô ở ứng dụng hay truy vấn có chỉ mục trong cơ sở dữ liệu trước? Cần đo số liệu nào?

**Điểm cốt lõi:** Mô hình dữ liệu độc lập là một **hợp đồng có ý nghĩa và ranh giới rõ ràng**. Các phép xử lý lấy dữ liệu làm đầu vào, sinh kết quả hoặc trạng thái mới; phần đọc/ghi bên ngoài được điều phối riêng. Cách tổ chức này giúp chương trình dễ giải thích, dễ mở rộng và có cơ sở để tối ưu cách truy cập dữ liệu khi yêu cầu hiệu năng thực sự xuất hiện.
