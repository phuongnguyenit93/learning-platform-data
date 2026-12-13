# Biểu diễn quan hệ lồng nhau hoặc liên kết bằng định danh

## 1. Mục tiêu và bối cảnh

Trong **Data Oriented Programming (DOP)**, dữ liệu được mô tả thành những cấu trúc có ý nghĩa rõ ràng; phép xử lý nhận dữ liệu thông qua hợp đồng tường minh, hạn chế trạng thái biến đổi khó kiểm soát. Khi hai thực thể có quan hệ với nhau, câu hỏi đầu tiên thường là: **đặt dữ liệu của thực thể liên quan bên trong đối tượng cha, hay chỉ lưu định danh để tham chiếu đến thực thể đó?**

Hai cách biểu diễn này ảnh hưởng đến tính đúng đắn, độ rõ của hợp đồng, cách cập nhật, cách đọc dữ liệu và chi phí truy cập bộ nhớ. Không có đáp án chung cho mọi hệ thống: một cây cấu hình nhỏ, danh sách bài học của khóa học và hàng triệu lượt đăng ký học có mẫu truy cập rất khác nhau.

Sau bài này, bạn có thể:

1. Phân biệt **quan hệ lồng nhau** (*embedding/nesting*) và **quan hệ bằng định danh** (*ID references*).
2. Chọn cách biểu diễn dựa trên quyền sở hữu, vòng đời, số lượng phần tử, tần suất đọc/ghi và các bất biến nghiệp vụ.
3. Viết kiểu dữ liệu, phép biến đổi và hàm tra cứu có đầu vào/đầu ra rõ ràng.
4. Nhận diện lỗi tham chiếu treo, trùng bản sao, vòng tham chiếu, cập nhật một phần và truy vấn N+1.
5. Phân biệt **mô hình dữ liệu logic** với cách hiện thực vật lý trong SQL, document store hoặc bộ nhớ.

## 2. Hai cách biểu diễn cùng một quan hệ

Giả sử một nền tảng học tập có khóa học gồm nhiều bài học. Có hai phương án logic:

### 2.1. Lồng dữ liệu của thực thể con trong thực thể cha

~~~json
{
  "courseId": "course-42",
  "title": "Lập trình hướng dữ liệu",
  "lessons": [
    {
      "lessonId": "lesson-1",
      "title": "Dữ liệu và xử lý",
      "durationMinutes": 15
    },
    {
      "lessonId": "lesson-2",
      "title": "Hợp đồng dữ liệu",
      "durationMinutes": 20
    }
  ]
}
~~~

Một khóa học chứa trực tiếp dữ liệu những bài học mà nó sở hữu. Để hiển thị trang tổng quan có tên và thời lượng từng bài, một lần đọc bản ghi logic có thể cung cấp đủ thông tin.

**Điều kiện quan trọng:** cách này hợp lý khi bài học trong ví dụ là phần tử thuộc khóa học, quy mô vừa phải, thường được sử dụng cùng khóa học, và quy tắc sửa đổi phù hợp với ranh giới khóa học. Không được suy ra rằng mọi nội dung bài học thực tế đều phải chứa bên trong một document khổng lồ.

### 2.2. Liên kết bằng định danh

~~~json
{
  "courseId": "course-42",
  "title": "Lập trình hướng dữ liệu",
  "lessonIds": ["lesson-1", "lesson-2"]
}
~~~

~~~json
{
  "lessonId": "lesson-1",
  "courseId": "course-42",
  "title": "Dữ liệu và xử lý",
  "durationMinutes": 15
}
~~~

Khóa học giữ danh sách định danh; nội dung chi tiết của bài học nằm ở nơi khác. Để hiển thị tiêu đề các bài, hệ thống phải tra cứu hoặc ghép dữ liệu tương ứng. Nếu chỉ muốn xử lý một bài học có nội dung lớn, không cần tải toàn bộ khóa học.

**Lưu ý về mô hình:** ví dụ cố ý cho cả `lessonIds` ở khóa học và `courseId` ở bài học để dễ hình dung, nhưng hai trường có thể tạo ra hai nguồn thông tin quan hệ không nhất quán. Trong triển khai thật cần **chọn nguồn có thẩm quyền**, hoặc xác định rõ một trường là dữ liệu dẫn xuất/được đồng bộ. Không nhất thiết phải lưu cả hai chiều.

### So sánh trực quan

~~~text
Lồng nhau (một cấu trúc dữ liệu logic)

Course(course-42)
  |-- Lesson(lesson-1)
  |-- Lesson(lesson-2)
  '-- Lesson(lesson-3)

Liên kết bằng định danh (nhiều thực thể độc lập)

Course(course-42) -- lesson-1 --> Lesson(lesson-1)
                  -- lesson-2 --> Lesson(lesson-2)
                  '-- lesson-3 --> Lesson(lesson-3)
~~~

Trong cả hai cách, `lessonId` có thể vẫn có giá trị: dùng để xác định bài cụ thể khi đổi thứ tự, sửa nội dung hoặc gửi yêu cầu cập nhật. **Lồng nhau không đồng nghĩa với không có định danh.** Khác biệt nằm ở việc dữ liệu con được truyền và thay đổi trong cùng cấu trúc hay được tìm qua một quan hệ tham chiếu.

## 3. Những tiêu chí quyết định

| Tiêu chí | Nghiêng về lồng nhau | Nghiêng về tham chiếu ID |
|---|---|---|
| **Quyền sở hữu** | Phần tử con do một cha sở hữu rõ ràng | Nhiều cha dùng chung hoặc thực thể có đời sống độc lập |
| **Vòng đời** | Xóa cha thường đồng nghĩa xóa con; con không còn ý nghĩa riêng | Con vẫn tồn tại khi một liên kết bị xóa; nhiều nơi dùng chung |
| **Giới hạn kích thước** | Số con ít, có giới hạn thực tế và kích thước ổn định | Tập con có thể tăng lớn, không bị chặn hoặc cần phân trang |
| **Cách đọc** | Thường đọc cả cha và con cùng lúc | Thường tra cứu con độc lập hoặc theo nhiều cách |
| **Cách ghi** | Nhiều trường của cha/con thay đổi như một đơn vị nhất quán | Các thực thể được cập nhật độc lập hoặc rất thường xuyên |
| **Sử dụng lại** | Con chỉ thuộc một ngữ cảnh | Con được tham chiếu từ nhiều ngữ cảnh |
| **Khả năng truy vấn** | Chủ yếu đi từ cha đến các phần tử con | Cần tìm kiếm, lập chỉ mục, ghép và truy vấn quan hệ đa chiều |
| **Hiệu năng** | Ít lần tra cứu khi đọc trọn một nhóm nhỏ | Đọc chọn lọc, tránh tải dữ liệu không cần; cần chiến lược join/batch |

### 3.1. Hỏi ai sở hữu dữ liệu

Một **địa chỉ giao hàng tại thời điểm đặt đơn** có thể là một phần của đơn hàng: người dùng sau này đổi địa chỉ trong hồ sơ thì đơn cũ vẫn giữ địa chỉ giao hàng đã xác nhận. Ngược lại, **tài khoản khách hàng** có đời sống riêng, được nhiều đơn cùng tham chiếu.

Ở đây có hai vai trò khác nhau:

- **Tham chiếu đến thực thể đang sống:** `customerId` cho biết đơn thuộc tài khoản nào; muốn thông tin tài khoản hiện tại thì tra cứu theo ID.
- **Ảnh chụp nghiệp vụ (snapshot):** `shippingAddressAtCheckout` là dữ liệu đã được chốt cùng đơn; không nên thay đổi khi hồ sơ khách hàng thay đổi.

Đừng gộp hai nhu cầu vào một trường chỉ vì chúng có nội dung giống nhau ở thời điểm tạo đơn.

### 3.2. Hỏi dữ liệu có thể lớn đến đâu

Danh sách ba địa chỉ liên hệ có thể lồng trong một hồ sơ. Danh sách hàng triệu sự kiện hoạt động của người dùng không phù hợp để lồng không giới hạn vào cùng một bản ghi.

Rủi ro của một danh sách con không giới hạn gồm: bản ghi phình lớn, phải tải quá nhiều dữ liệu khi chỉ cần một mục, cạnh tranh khi nhiều tác vụ sửa cùng cha và khó phân trang. Có thể tách thành các bản ghi mang `parentId`, truy vấn theo phạm vi, hoặc lưu một bản tóm tắt nhỏ trong cha.

### 3.3. Hỏi các phần có phải thay đổi cùng một giao dịch

Nếu một thao tác luôn phải cập nhật một nhóm trường và chỉ hợp lệ khi **tất cả** cập nhật thành công, giữ chúng trong một aggregate nhỏ có thể làm quy tắc dễ hiểu hơn. Tuy nhiên, **lồng dữ liệu trong object JavaScript không tự tạo tính nguyên tử** khi ghi database.

Ngược lại, những thực thể được sửa độc lập với tần suất cao có thể cần định danh và giao thức ghi riêng, dù giao diện hiển thị thường đặt chúng cạnh nhau.

### 3.4. Hỏi quan hệ thuộc loại nào

- **Một–một:** thuộc tính chi tiết nhỏ thường có thể lồng, nhưng dữ liệu có quyền truy cập hoặc vòng đời riêng nên cân nhắc tách.
- **Một–nhiều:** có thể lồng nếu tập con nhỏ, thuộc cha và được đọc cùng; dùng ID nếu tập con lớn hoặc cần truy vấn/cập nhật độc lập.
- **Nhiều–nhiều:** thường cần bảng/đối tượng liên kết bằng ID. Chẳng hạn học viên tham gia nhiều khóa học và một khóa học có nhiều học viên.
- **Đồ thị hoặc cây có liên kết chéo:** tham chiếu ID thường tránh sao chép vô hạn hoặc tạo vòng khi tuần tự hóa; cần xác định quy tắc duyệt và giới hạn độ sâu.

## 4. Ví dụ quan trọng: khóa học, bài học và lượt đăng ký

Trong cùng một hệ thống, **không cần chọn duy nhất một cách biểu diễn cho tất cả quan hệ**. Ta có thể lồng danh sách bài học tóm tắt trong một khóa học, nhưng liên kết lượt đăng ký qua ID:

~~~typescript
type LessonSummary = Readonly<{
  lessonId: string;
  title: string;
  durationMinutes: number;
}>;

type Course = Readonly<{
  courseId: string;
  title: string;
  version: number;
  lessons: readonly LessonSummary[];
}>;

type Enrollment = Readonly<{
  enrollmentId: string;
  courseId: string;
  learnerId: string;
  status: "active" | "completed" | "cancelled";
  enrolledAtIso: string;
}>;

type Learner = Readonly<{
  learnerId: string;
  displayName: string;
}>;
~~~

Mỗi `LessonSummary` nằm trong `Course` vì đây là thông tin ngắn, có giới hạn hợp lý và thường phục vụ cùng trang khóa học. Mỗi `Enrollment` lại mang `courseId` và `learnerId` vì khóa học và học viên có vòng đời riêng, có nhiều quan hệ đăng ký theo thời gian.

Hợp đồng dữ liệu cần nói rõ:

1. `courseId`, `learnerId` và `enrollmentId` là định danh duy nhất trong phạm vi được quy định; định danh không được sử dụng lại tùy tiện.
2. `version` phản ánh lần sửa cấu trúc khóa học để hỗ trợ kiểm tra xung đột cập nhật.
3. `durationMinutes` là số nguyên không âm theo đơn vị phút; `enrolledAtIso` phải là thời điểm có múi giờ chuẩn hóa theo hợp đồng.
4. Các `lessonId` trong cùng khóa học không được trùng nếu dùng làm khóa cập nhật.
5. Một lượt đăng ký chỉ được tạo khi các tham chiếu đến khóa học và học viên hợp lệ theo quy tắc nghiệp vụ.
6. Nếu chỉ cho phép một lượt đăng ký còn hiệu lực trên mỗi cặp (`courseId`, `learnerId`), cần có cơ chế ràng buộc cả khi các yêu cầu đến đồng thời.

Các khai báo `type` của TypeScript hỗ trợ kiểm tra lúc biên dịch nhưng **không xác thực JSON lúc chạy**. Hệ thống vẫn cần kiểm tra định danh, thời gian, miền giá trị và các bất biến khi nhận dữ liệu bên ngoài.

### 4.1. Cập nhật dữ liệu lồng nhau mà không sửa đầu vào

Một phép biến đổi thêm bài học có thể nhận toàn bộ khóa học và trả khóa học mới:

~~~typescript
function addLesson(
  course: Course,
  lesson: LessonSummary
): Course {
  if (
    lesson.lessonId.trim() === "" ||
    lesson.title.trim() === "" ||
    !Number.isSafeInteger(lesson.durationMinutes) ||
    lesson.durationMinutes < 0
  ) {
    throw new Error("Thông tin bài học không hợp lệ");
  }

  if (course.lessons.some(
    current => current.lessonId === lesson.lessonId
  )) {
    throw new Error("lessonId đã tồn tại trong khóa học");
  }

  return {
    ...course,
    version: course.version + 1,
    lessons: [...course.lessons, lesson],
  };
}
~~~

Hàm thể hiện rõ bất biến “không trùng ID bài học” và không sửa mảng `course.lessons` của đầu vào. `version` được tăng trên bản ghi kết quả, nhưng **chỉ có tác dụng chống mất cập nhật** nếu nơi lưu trữ hỗ trợ kiểm tra phiên bản nguyên tử, ví dụ `saveIfVersionMatches(courseId, expectedVersion, next)`. Với bản ghi lớn, sao chép mảng mỗi lần sửa có thể tốn chi phí; khi đó cần xem lại biên aggregate hoặc chiến lược cập nhật.

### 4.2. Tra cứu một quan hệ bằng định danh

Giả sử danh sách khóa học đã được nạp vào bộ nhớ dưới dạng `ReadonlyMap`:

~~~typescript
type CourseLookup =
  | Readonly<{ ok: true; course: Course }>
  | Readonly<{
      ok: false;
      reason: "MISSING_COURSE_REFERENCE";
      courseId: string;
    }>;

function findCourseForEnrollment(
  enrollment: Enrollment,
  coursesById: ReadonlyMap<string, Course>
): CourseLookup {
  const course = coursesById.get(enrollment.courseId);
  if (course === undefined) {
    return {
      ok: false,
      reason: "MISSING_COURSE_REFERENCE",
      courseId: enrollment.courseId,
    };
  }
  return { ok: true, course };
}
~~~

Hàm không tự gọi database và không đoán ra một khóa học mặc định khi tham chiếu bị mất. Một giá trị trả về có phân nhánh như vậy giúp người gọi xử lý sự cố liên kết một cách tường minh. Trong ứng dụng thật, bước nạp `coursesById` có thể được thực hiện bằng **truy vấn theo lô** thay vì một lần gọi mạng cho mỗi lượt đăng ký.

## 5. Định danh: ý nghĩa và hợp đồng

ID không phải vị trí bộ nhớ hay đường dẫn tuyệt đối đến bản ghi. ID là **giá trị có ý nghĩa định danh trong một phạm vi**: mã học viên trong tổ chức, mã khóa học trên nền tảng hoặc mã sự kiện trong một luồng.

Một hợp đồng ID tốt cần làm rõ:

| Thuộc tính | Câu hỏi |
|---|---|
| **Phạm vi duy nhất** | Duy nhất toàn hệ thống, trong tenant hay chỉ trong một khóa học? |
| **Tính ổn định** | Đổi tên, di chuyển hoặc sắp xếp dữ liệu có làm thay ID không? |
| **Vòng đời** | Có được tái sử dụng ID của phần tử đã xóa không? |
| **Kiểu và hình dạng** | Chuỗi, số nguyên, UUID hay kiểu có namespace? |
| **Quyền tra cứu** | Biết ID có được phép đọc thực thể liên quan không? |
| **Cách giải quyết khi mất liên kết** | Trả lỗi, để trạng thái không xác định, đánh dấu tham chiếu treo hay thực hiện sửa chữa dữ liệu? |

**Không dùng ID làm cơ chế phân quyền.** Dù ID khó đoán, API vẫn phải kiểm tra người dùng có quyền truy cập thực thể được tham chiếu hay không. Nếu ID có ý nghĩa công khai, tránh đưa thông tin nhạy cảm trực tiếp vào nó.

Nếu ID chỉ duy nhất trong từng tenant, khóa tham chiếu phải có cả `tenantId` và `entityId` (hoặc dùng kiểu ID mang phạm vi tương đương). Nếu nhiều loại thực thể đều dùng chuỗi `"42"`, nên có cách phân biệt `courseId` và `learnerId` trong hợp đồng để tránh liên kết nhầm.

### Định danh ổn định khác chỉ số mảng

Đừng sử dụng vị trí thứ `i` của phần tử trong mảng như định danh lâu dài nếu danh sách có thể sắp xếp, chèn hoặc xóa. Chỉ số mảng là **vị trí hiện tại**; ID là **danh tính logic**.

Ở các hệ thống xử lý số lượng lớn thực thể như ECS hoặc cấu trúc SoA, ID có thể được ánh xạ sang một vị trí trong mảng để truy cập nhanh. Nếu vị trí bị tái sử dụng, phải có biện pháp như **generation counter** hoặc kiểm tra ánh xạ để tránh tham chiếu cũ trỏ nhầm sang thực thể mới. Đây là một vấn đề của hiện thực bộ nhớ, độc lập với việc quan hệ nghiệp vụ được mô tả bằng ID như thế nào.

## 6. Mô hình logic và lưu trữ vật lý là hai quyết định khác nhau

Một quan hệ **lồng nhau về mặt logic** không bắt buộc nằm trong một cột JSON. Ví dụ, mô hình `Course { lessons: [...] }` có thể được lưu bằng hai bảng quan hệ:

~~~sql
CREATE TABLE course (
  course_id VARCHAR(100) PRIMARY KEY,
  title VARCHAR(500) NOT NULL,
  version BIGINT NOT NULL
);

CREATE TABLE lesson (
  lesson_id VARCHAR(100) PRIMARY KEY,
  course_id VARCHAR(100) NOT NULL REFERENCES course(course_id),
  title VARCHAR(500) NOT NULL,
  duration_minutes INTEGER NOT NULL CHECK (duration_minutes >= 0),
  position INTEGER NOT NULL
);

CREATE TABLE enrollment (
  enrollment_id VARCHAR(100) PRIMARY KEY,
  course_id VARCHAR(100) NOT NULL REFERENCES course(course_id),
  learner_id VARCHAR(100) NOT NULL REFERENCES learner(learner_id),
  status VARCHAR(20) NOT NULL,
  enrolled_at TIMESTAMP WITH TIME ZONE NOT NULL
);
~~~

Đây là **phác thảo có tính minh họa**: bảng `learner` cần tồn tại trước khi tạo `enrollment`; cú pháp và khả năng hỗ trợ ràng buộc khác nhau theo hệ quản trị. Chưa trình bày đầy đủ khóa duy nhất cho vị trí bài học, giá trị trạng thái, ràng buộc “một đăng ký còn hiệu lực” hoặc chính sách xóa.

Ứng dụng có thể tải các hàng `lesson` của một `courseId`, sắp xếp theo `position`, rồi dựng lại cấu trúc `Course` có `lessons` lồng nhau. Điều này giúp các hàm nghiệp vụ xử lý một aggregate dễ hiểu, trong khi cơ sở dữ liệu vẫn sử dụng bảng và chỉ mục.

Ngược lại, một document store có thể chứa `Enrollment` với `courseId` và `learnerId`: việc lưu bằng document không bắt buộc phải nhúng tất cả quan hệ vào cùng document. Cách tổ chức logic và cách lưu trữ vật lý phải được kết nối bằng một lớp ánh xạ rõ ràng.

### Ranh giới transaction quan trọng hơn hình dạng JSON

Với các cập nhật cần nguyên tử, hãy chỉ ra dữ liệu nào phải thay đổi đồng thời và nơi nào thực thi bảo đảm đó:

- Một khóa học nhỏ và danh sách bài học của nó có thể được ghi như một aggregate với kiểm tra `version`.
- Đăng ký học liên quan đến cả học viên và khóa học; có thể phải dùng transaction và ràng buộc duy nhất.
- Nếu các thực thể thuộc nhiều dịch vụ hoặc kho dữ liệu khác nhau, có thể cần sự kiện, idempotency, bù trừ và trạng thái trung gian. Không thể chỉ lồng dữ liệu để có transaction xuyên dịch vụ.

## 7. Tham chiếu treo, cập nhật và chính sách xóa

**Tham chiếu treo (dangling reference)** xảy ra khi một bản ghi giữ ID nhưng thực thể đích không tồn tại hoặc không còn được truy cập trong ngữ cảnh cần thiết.

Ví dụ: `Enrollment.courseId = "course-42"` nhưng khóa học đã bị xóa. Hệ thống cần xác định trường hợp này là:

- **Không hợp lệ:** cấm xóa khóa học đang có đăng ký bằng ràng buộc tham chiếu.
- **Được phép nhưng có chủ đích:** khóa học bị ẩn/ngừng cung cấp, bản ghi vẫn tồn tại để xem lịch sử.
- **Được khôi phục hoặc hòa giải:** phát hiện bản ghi tham chiếu thiếu, ghi sự cố rồi sửa dữ liệu qua quy trình riêng.

Đừng mặc định xóa lan truyền mọi thứ. Xóa một khóa học có thể không đồng nghĩa với xóa chứng chỉ, lịch sử thanh toán hay lượt đăng ký đã phục vụ mục đích kiểm toán.

| Chính sách | Khi phù hợp | Rủi ro cần cân nhắc |
|---|---|---|
| **RESTRICT / không cho xóa** | Thực thể còn đang được tham chiếu hợp lệ | Cần luồng ngừng hoạt động hoặc lưu trữ |
| **CASCADE / xóa phụ thuộc** | Con thực sự thuộc cha và không cần giữ riêng | Có thể xóa dữ liệu nhiều hơn người dùng dự kiến |
| **Soft delete / tombstone** | Cần giữ lịch sử, tránh ID cũ bị tái sử dụng | Mọi truy vấn và chính sách lưu giữ phải xử lý trạng thái đã xóa |
| **Snapshot dữ liệu tại thời điểm giao dịch** | Cần giữ giá, tên, địa chỉ hoặc hợp đồng như lúc chốt | Phải đặt tên rõ để không nhầm với dữ liệu hiện tại |
| **Reconciliation định kỳ** | Liên kết trải qua nhiều kho dịch vụ, có thể nhất quán sau | Phải có cơ chế phát hiện, theo dõi và xử lý sai lệch |

### Cập nhật dữ liệu dùng chung

Nếu nhiều đơn hàng cùng lồng một bản sao thông tin khách hàng và những bản sao đó được hiểu là dữ liệu **hiện tại**, khi khách đổi tên ta phải cập nhật nhiều nơi. Ngược lại, nếu đó là tên tại **thời điểm đặt hàng** thì việc không cập nhật lại có thể là hành vi đúng.

Do đó, trước khi sao chép một trường từ thực thể liên quan vào thực thể cha, hãy ghi rõ:

1. Trường này là **snapshot lịch sử**, **cache/bản sao dẫn xuất**, hay **dữ liệu chuẩn có quyền ghi**?
2. Ai có quyền cập nhật và thời điểm nào cần đồng bộ?
3. Nếu hai bản sao khác nhau, bản nào là nguồn có thẩm quyền?
4. Có cần tái tạo, sửa lỗi hoặc kiểm tra tính nhất quán giữa các bản sao không?

## 8. Hiệu năng: đọc cùng nhau, đọc riêng, và chi phí ghép

Đặt dữ liệu cạnh nhau trong một cấu trúc có thể giúp xử lý thuận tiện, nhưng chi phí thực tế còn phụ thuộc bộ nhớ, mạng, công cụ lưu trữ, kích thước dữ liệu và mẫu truy cập.

| Tình huống | Lồng nhau có thể có lợi | ID có thể có lợi |
|---|---|---|
| Mở trang tóm tắt khóa học với 10 bài nhỏ | Có sẵn tiêu đề và thứ tự trong một lần đọc logic | Cần join hoặc tra cứu thêm nếu chỉ giữ ID |
| Chỉ mở nội dung một bài dài | Có thể phải tải dữ liệu ngoài nhu cầu | Chỉ tải bài cần thiết |
| Hàng nghìn học viên cùng tham gia một khóa | Không cần sao chép toàn bộ khóa học vào mỗi đăng ký | Mỗi đăng ký lưu `courseId`, tránh lặp nội dung |
| Nhiều tiến trình sửa các bài khác nhau | Ghi toàn aggregate có thể tạo xung đột | Có thể cập nhật từng bài độc lập |
| Duyệt nhiều thuộc tính liên tiếp trong vòng lặp nóng | Cần xét layout và kích thước bản ghi | Có thể nhóm dữ liệu theo cột/ID, nhưng tra cứu ngẫu nhiên cũng có chi phí |

### Cẩn thận với truy vấn N+1

Ví dụ: lấy 100 lượt đăng ký, sau đó gọi database 100 lần để lấy tên khóa học theo từng `courseId`. Đây là một dạng **N+1 query**; thời gian phản hồi thường bị tăng do nhiều lượt I/O.

Hướng cải thiện gồm:

- Thu thập các ID khóa học duy nhất rồi tải **một lô** bằng câu truy vấn `WHERE course_id IN (...)` hoặc cơ chế tương đương.
- Dùng `JOIN` khi phù hợp và cần dữ liệu liên quan trong cùng truy vấn.
- Đọc từ cache có chính sách hết hạn và nhất quán rõ ràng.
- Chỉ sao chép một bản tóm tắt nhỏ có lý do nghiệp vụ/hiệu năng, xác định cơ chế cập nhật.

Sử dụng ID không có nghĩa chấp nhận truy vấn theo từng bản ghi; lớp truy cập dữ liệu phải được thiết kế theo mẫu sử dụng thực tế.

### Liên hệ với tính cục bộ bộ nhớ, ECS và xử lý theo lô

Khi xử lý lượng dữ liệu lớn, một mảng các đối tượng lồng nhau nằm rải rác trong bộ nhớ có thể khiến CPU phải lần theo nhiều tham chiếu. Một cách tổ chức theo mảng liên tục, Structure of Arrays (SoA) hoặc hệ thống ECS đôi khi hiệu quả hơn nếu chương trình lặp lại trên cùng vài trường dữ liệu.

Tuy nhiên, **ID trong mô hình nghiệp vụ không tự động khiến dữ liệu nằm liên tục trong RAM**. Muốn tối ưu cần đo profile, hiểu cách truy cập và chọn layout phù hợp. Kỹ thuật xử lý theo lô và SIMD chỉ có giá trị trong những phép tính cho phép áp dụng, không phải lý do để chuyển mọi quan hệ sang ID.

## 9. Cây, đồ thị và quan hệ vòng

Với dữ liệu dạng cây như danh mục hoặc menu, lồng con trong cha giúp phản ánh cấu trúc tự nhiên khi độ sâu và kích thước được giới hạn. Nhưng có những tình huống khó:

- **Cây sâu hoặc rất lớn:** tuần tự hóa hay đệ quy có thể tốn bộ nhớ và gặp giới hạn độ sâu.
- **Liên kết chéo:** một nút thuộc nhiều nhóm khiến việc lồng toàn bộ nút gây sao chép.
- **Quan hệ vòng:** người A tham chiếu người B, B lại tham chiếu A; nếu lồng toàn bộ đối tượng vào nhau, quá trình duyệt có thể không kết thúc.
- **Di chuyển nút:** sửa cấu trúc cây có thể cần cập nhật một nhánh lớn nếu lưu cả đường dẫn hoặc toàn bộ cấu trúc lồng.

Trong đồ thị, dùng ID để biểu diễn cạnh thường rõ ràng hơn:

~~~json
{
  "nodes": [
    { "id": "a", "label": "Bài A" },
    { "id": "b", "label": "Bài B" },
    { "id": "c", "label": "Bài C" }
  ],
  "edges": [
    { "fromId": "a", "toId": "b" },
    { "fromId": "b", "toId": "c" },
    { "fromId": "c", "toId": "a" }
  ]
}
~~~

Đồ thị này có một chu trình. Cách lưu `edges` bằng ID tuần tự hóa được bình thường, nhưng thuật toán duyệt phải đánh dấu ID đã thăm và có giới hạn công việc phù hợp. Nếu nghiệp vụ là **đồ thị phụ thuộc phải không có chu trình**, còn cần quy tắc xác thực chống tạo chu trình; bản thân cách dùng ID không tự bảo đảm tính đúng đắn.

## 10. Những lỗi thiết kế thường gặp

| Sai lầm | Hậu quả | Cách xử lý |
|---|---|---|
| Lồng toàn bộ đối tượng liên quan vào mọi bản ghi | Dữ liệu lặp lớn; mỗi lần sửa phải đồng bộ nhiều bản sao | Tham chiếu ID cho thực thể độc lập; chỉ giữ snapshot khi có ý nghĩa |
| Chỉ giữ ID cho mọi thuộc tính nhỏ | Phải ghép dữ liệu không cần thiết, tăng I/O và độ phức tạp | Lồng dữ liệu con nhỏ, thuộc cùng vòng đời, thường được dùng cùng |
| Dùng chỉ số mảng làm khóa bền vững | Chèn hoặc sắp xếp làm liên kết trỏ nhầm | Dùng ID ổn định và bảng ánh xạ nếu cần |
| Có cả `childIds` và `parentId` nhưng không xác định nguồn chuẩn | Hai chiều quan hệ có thể lệch nhau | Chọn nguồn có thẩm quyền hoặc cơ chế đồng bộ/kiểm tra rõ |
| Cập nhật JSON lồng nhau mà không khóa phiên bản | Hai yêu cầu ghi đè thay đổi của nhau | Kiểm tra phiên bản nguyên tử hoặc thao tác cập nhật có điều kiện |
| Chỉ kiểm tra tồn tại ID ở ứng dụng rồi ghi | Xóa/chỉnh sửa đồng thời tạo tham chiếu treo | Ràng buộc DB, transaction hoặc giao thức nhất quán phù hợp |
| Cho rằng dữ liệu cache luôn mới | Hiển thị/sử dụng quan hệ đã thay đổi | Xác định thời gian trễ chấp nhận, invalidation và fallback |
| Nhúng cả lịch sử vào bản ghi cha không giới hạn | Kích thước tăng, đọc/ghi chậm, khó phân trang | Tách lịch sử thành bản ghi/sự kiện, giữ tóm tắt khi cần |
| Xóa cha rồi mặc định xóa mọi con/tham chiếu | Mất dữ liệu có vòng đời hoặc nghĩa vụ giữ lại khác | Phân loại ownership; chọn restrict, cascade, tombstone hay snapshot |
| Đánh đồng hình dạng JSON với schema database | Thiết kế bị khóa vào một cơ chế lưu trữ | Tách mô hình logic khỏi mapping vật lý |

## 11. Quy trình lựa chọn cho một quan hệ mới

**Bước 1 — Nêu rõ ý nghĩa.** Phát biểu hai thực thể liên hệ với nhau ra sao, cái nào có đời sống riêng, cái nào thuộc quyền sở hữu của cái nào.

**Bước 2 — Chỉ ra bất biến.** Định nghĩa uniqueness, cardinality, quan hệ bắt buộc, quy tắc tồn tại, vòng đời và điều kiện xóa.

**Bước 3 — Thống kê mẫu truy cập.** Ai đọc quan hệ, đọc theo chiều nào, cần bao nhiêu phần tử, có phân trang không, ghi đồng thời ra sao.

**Bước 4 — Ước lượng kích thước.** Số phần tử trung bình/cực đại, dung lượng mỗi phần tử, tốc độ tăng và cách xử lý trường hợp ngoài dự đoán.

**Bước 5 — Chọn biểu diễn logic.** Lồng các giá trị thuộc cha và dùng cùng; dùng ID cho thực thể độc lập hoặc liên kết nhiều–nhiều; nếu cần snapshot thì đặt tên và phiên bản rõ.

**Bước 6 — Thiết kế cách cập nhật.** Kiểm soát đồng thời, transaction, unique/foreign key, đồng bộ dữ liệu dẫn xuất và chính sách xóa.

**Bước 7 — Ánh xạ sang lưu trữ.** Quyết định bảng, document, chỉ mục, cấu trúc bộ nhớ và cách batch/join mà không làm thay đổi ngữ nghĩa nghiệp vụ.

**Bước 8 — Kiểm thử và đo.** Kiểm tra tham chiếu sai, cập nhật trùng, xóa, phân trang, N+1 và thời gian/độ lớn dữ liệu trong workload đại diện.

### Ma trận quyết định nhanh

| Câu hỏi | Nếu câu trả lời là “có” |
|---|---|
| Con chỉ tồn tại cùng cha và kích thước bị giới hạn rõ ràng? | Cân nhắc lồng nhau |
| Luôn đọc phần con nhỏ cùng cha? | Cân nhắc lồng nhau hoặc projection tóm tắt |
| Con có nhiều cha, được dùng chung hoặc có vòng đời riêng? | Ưu tiên liên kết bằng ID |
| Tập con rất lớn hoặc cần phân trang/truy vấn độc lập? | Ưu tiên tách bản ghi và tham chiếu ID |
| Cần giữ thông tin như lúc giao dịch dù nguồn thay đổi? | Dùng snapshot có ý nghĩa nghiệp vụ |
| Cần cập nhật nhiều thực thể cùng lúc để bảo toàn bất biến? | Thiết kế transaction/giao thức nhất quán, bất kể chọn biểu diễn nào |

## 12. Bài tập thực hành

### Bài tập A — Giỏ hàng và sản phẩm

Một giỏ hàng có nhiều dòng hàng. Mỗi dòng chứa `productId`, số lượng và đơn giá tại lúc tính tiền. Hãy giải thích:

1. Vì sao dòng hàng có thể lồng trong giỏ?
2. Vì sao danh mục sản phẩm đầy đủ nên được tham chiếu bằng `productId`?
3. Đơn giá trong đơn hàng đã chốt nên được xem là dữ liệu sống hay snapshot?
4. Nếu giỏ có hàng chục nghìn dòng, bạn sẽ thay đổi biểu diễn hoặc cách phân trang như thế nào?

**Tiêu chí đạt:** phân biệt được ownership, ID của thực thể độc lập và snapshot lịch sử; không phụ thuộc cách chọn SQL hay document store.

### Bài tập B — Bài học và tiến độ học viên

Một bài học có nội dung, câu hỏi luyện tập và hàng triệu bản ghi tiến độ của học viên. Thiết kế tối thiểu hai kiểu dữ liệu: `Lesson` và `LearningProgress`.

**Gợi ý:** nội dung có thể thuộc bài học; tiến độ là dữ liệu của từng cặp học viên–bài học và cần được truy vấn/cập nhật độc lập. Hãy bổ sung ID, bất biến duy nhất và ví dụ truy vấn “lấy tiến độ của một học viên trong một khóa”.

**Tiêu chí đạt:** không sao chép đầy đủ bài học vào từng bản ghi tiến độ; có chiến lược tải theo lô, tránh N+1.

### Bài tập C — Xóa và tham chiếu treo

Cho `Enrollment` tham chiếu `Course`. Liệt kê các trường hợp khi khóa học bị ẩn, ngừng tuyển sinh, xóa mềm hoặc xóa hẳn. Viết quyết định cho từng trạng thái: có được xem lịch sử không, có được đăng ký mới không, có cần xóa lượt đăng ký không?

**Tiêu chí đạt:** chính sách xóa thể hiện quy tắc nghiệp vụ và bảo toàn dữ liệu cần giữ; có cách phát hiện tham chiếu không giải quyết được.

### Bài tập D — Dữ liệu đồ thị

Cho các bài học có danh sách `prerequisiteLessonIds`. Hãy thiết kế hàm kiểm tra ID tồn tại và không tạo chu trình, đồng thời giới hạn số nút duyệt. Thử dữ liệu có liên kết A → B, B → C, C → A.

**Tiêu chí đạt:** hiểu vì sao dùng ID biểu diễn được chu trình nhưng không tự xác minh điều kiện “không có chu trình”.

## 13. Checklist tự đánh giá

- [ ] Quan hệ được mô tả bằng ngôn ngữ nghiệp vụ trước khi chọn bảng, JSON hoặc công nghệ lưu trữ.
- [ ] Đã xác định phần nào sở hữu phần nào và vòng đời của từng thực thể.
- [ ] Đã mô tả số lượng liên kết, giới hạn kích thước và khả năng phát triển theo thời gian.
- [ ] ID có phạm vi duy nhất, ổn định, có chính sách không tái sử dụng và có kiểm tra quyền truy cập.
- [ ] Đã phân biệt tham chiếu dữ liệu hiện tại với snapshot lịch sử và bản sao dẫn xuất.
- [ ] Có chiến lược xử lý tham chiếu treo, xóa và thay đổi quan hệ.
- [ ] Cập nhật đồng thời và bất biến xuyên thực thể có cơ chế thực thi phù hợp.
- [ ] Đã xác định cách đọc theo lô, join hoặc cache để tránh N+1 khi cần.
- [ ] Hợp đồng dữ liệu được xác thực ở biên; không dựa hoàn toàn vào kiểu tĩnh.
- [ ] Việc tối ưu layout/bộ nhớ chỉ được quyết định từ mẫu truy cập và phép đo.

## Kết luận

**Lồng nhau** phù hợp khi dữ liệu con thực sự thuộc cha, có vòng đời gắn với cha, quy mô có thể kiểm soát và thường được xử lý cùng nhau. **Liên kết bằng định danh** phù hợp khi các thực thể tồn tại độc lập, dùng chung, phát triển lớn hoặc được truy cập/cập nhật theo những cách khác nhau. Nhiều hệ thống tốt dùng cả hai trong cùng một mô hình.

Hãy luôn hỏi **dữ liệu biểu diễn điều gì, ai sở hữu nó, thay đổi ra sao và cần bảo đảm bất biến nào** trước khi quyết định lồng dữ liệu hay tham chiếu ID. Sau đó mới chọn cách lưu trữ, cách tải dữ liệu và cách tối ưu tính cục bộ, xử lý theo lô hoặc ECS nếu workload thực sự cần.
