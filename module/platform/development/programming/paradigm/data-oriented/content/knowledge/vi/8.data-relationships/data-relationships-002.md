# Lồng dữ liệu so với chuẩn hóa thành các tập bản ghi

Trong **DATA_ORIENTED_PROGRAMMING**, việc một đối tượng chứa trực tiếp đối tượng khác hay chỉ giữ **mã tham chiếu** đến một bản ghi riêng là quyết định quan trọng. Cả hai đều biểu diễn cùng một quan hệ nghiệp vụ, nhưng dẫn đến cách đọc, cập nhật, kiểm tra tính nhất quán và bố trí bộ nhớ rất khác nhau. Lựa chọn này tác động đến khả năng tách xử lý khỏi dữ liệu, giảm trạng thái biến đổi và mô tả hợp đồng rõ ràng.

Bài học thuộc chương **Quan hệ dữ liệu**, tập trung vào hai cách biểu diễn: **lồng dữ liệu** (*nested/embedded representation*) và **chuẩn hóa thành các tập bản ghi** (*normalized record collections*). Ta dùng một nền tảng học tập có sinh viên, khóa học và lượt đăng ký để minh họa quan hệ một-nhiều, nhiều-nhiều, tránh cập nhật không nhất quán, phép biến đổi dữ liệu và các đánh đổi về truy cập, bộ nhớ, xử lý theo lô, ECS và SIMD.

## 1. Kết quả cần đạt

Sau bài này, bạn có thể:

- Nhận diện dữ liệu có quan hệ **một-một**, **một-nhiều** và **nhiều-nhiều**, xác định thực thể nào có danh tính độc lập.
- So sánh chi phí và bất biến của biểu diễn lồng với biểu diễn gồm các tập bản ghi liên kết bằng ID.
- Thiết kế hợp đồng gồm **khóa chính**, **khóa tham chiếu**, **khóa ghép**, quy tắc thứ tự và chính sách cập nhật/xóa.
- Viết phép biến đổi từ dữ liệu lồng thành các bản ghi đã chuẩn hóa mà không sửa đầu vào; phát hiện trùng khóa hoặc mâu thuẫn dữ liệu.
- Tạo một *view* lồng để hiển thị từ dữ liệu đã chuẩn hóa; tránh tra cứu lặp không cần thiết.
- Chọn biểu diễn theo cách truy cập thực tế và đo chi phí trước khi tối ưu bố trí bộ nhớ, batch hoặc SIMD.

## 2. Ví dụ xuất phát: sinh viên đăng ký khóa học

Một sinh viên có thể tham gia nhiều khóa; một khóa có thể có nhiều sinh viên. Tiến độ học tập thuộc về **cặp sinh viên–khóa học**, còn tên khóa là thông tin chung cho mọi sinh viên.

Một phản hồi API tiện cho màn hình danh sách sinh viên có thể **lồng** khóa học bên trong mỗi sinh viên:

```json
[
  {
    "studentId": "S-01",
    "name": "An",
    "enrollments": [
      {
        "course": { "courseId": "C-TS", "title": "TypeScript" },
        "progressPercent": 80
      },
      {
        "course": { "courseId": "C-DOP", "title": "Data-Oriented Programming" },
        "progressPercent": 20
      }
    ]
  },
  {
    "studentId": "S-02",
    "name": "Bình",
    "enrollments": [
      {
        "course": { "courseId": "C-TS", "title": "TypeScript" },
        "progressPercent": 40
      }
    ]
  }
]
```

Dạng này dễ dùng ở UI: lấy một sinh viên rồi duyệt `enrollments` để hiển thị các khóa cùng tiến độ. Nhưng thông tin của khóa `C-TS` xuất hiện hai lần. Nếu tiêu đề khóa đổi, hai bản sao có thể trở nên khác nhau nếu một đường cập nhật bỏ sót bản ghi.

Điều đó không có nghĩa lồng dữ liệu luôn sai. Nếu dữ liệu con **chỉ thuộc về cha**, có vòng đời gắn với cha và thường được đọc cùng cha, lồng có thể là thiết kế đơn giản và hiệu quả. Vấn đề xảy ra khi một thực thể **có danh tính, vòng đời hoặc nơi cập nhật độc lập** nhưng bị sao chép vào nhiều nơi.

## 3. Biểu diễn chuẩn hóa: tách thực thể và liên kết

Ta có thể lưu cùng một trạng thái nghiệp vụ bằng ba tập bản ghi:

**Students**

| studentId | name |
| --- | --- |
| S-01 | An |
| S-02 | Bình |

**Courses**

| courseId | title |
| --- | --- |
| C-TS | TypeScript |
| C-DOP | Data-Oriented Programming |

**Enrollments**

| studentId | courseId | progressPercent |
| --- | --- | ---: |
| S-01 | C-TS | 80 |
| S-01 | C-DOP | 20 |
| S-02 | C-TS | 40 |

Mỗi khóa học có một bản ghi mô tả chung; bảng liên kết `Enrollments` chứa thuộc tính của **mối quan hệ**. Khóa logic cho một lượt đăng ký trong ví dụ là `(studentId, courseId)`, vì hệ thống quy định mỗi sinh viên chỉ có một tiến độ hiện hành cho mỗi khóa. Nếu nghiệp vụ cho phép học lại nhiều lần, phải bổ sung `attemptId`, `enrollmentId` hoặc trường phân biệt khác và thay đổi quy tắc trùng.

```mermaid
flowchart LR
    S["Students<br/>studentId, name"]
    E["Enrollments<br/>studentId, courseId, progressPercent"]
    C["Courses<br/>courseId, title"]
    S -->|"1 sinh viên có nhiều liên kết"| E
    C -->|"1 khóa có nhiều liên kết"| E
```

Ở cách biểu diễn này, `studentId` và `courseId` trong `Enrollments` là **tham chiếu logic** tới các bản ghi của tập tương ứng. Từ các tập bản ghi, ta có thể xây view lồng cho một màn hình, thống kê số người học trên mỗi khóa hoặc tìm tất cả khóa đã đăng ký của một sinh viên mà không cần sao chép metadata khóa vào từng enrollment.

**Lưu ý thuật ngữ:** “chuẩn hóa thành các tập bản ghi” trong thiết kế mô hình dữ liệu là ý tưởng tách thực thể và liên kết để giảm lặp thông tin. Nó liên hệ với *database normalization* nhưng không tự động đồng nghĩa đã thỏa tất cả các dạng chuẩn quan hệ như 1NF, 2NF, 3NF hoặc BCNF. Muốn kết luận theo lý thuyết quan hệ cần xét **phụ thuộc hàm** và các ràng buộc của schema cụ thể.

## 4. Bốn quyết định hợp đồng trước khi lựa chọn cách lưu

### 4.1. Danh tính: cái gì có ID ổn định?

Nếu `Course` có ID độc lập và được nhiều sinh viên tham chiếu, nó phù hợp thành thực thể riêng. Cùng một tên hiển thị không đủ chứng minh hai khóa học là một: hai khóa có thể trùng tên nhưng khác ID. Ngược lại, một đối tượng `Address` chỉ là địa chỉ giao hàng *tại thời điểm đặt đơn* có thể nên được chụp và lồng vào đơn hàng, vì thay đổi địa chỉ hiện tại của khách hàng **không được phép** làm đổi thông tin đơn cũ.

### 4.2. Quyền sở hữu và vòng đời

Ai tạo, cập nhật hoặc xóa bản ghi? Một chú thích chỉ tồn tại trong một tài liệu có thể thuộc quyền sở hữu của tài liệu. Nhưng dữ liệu `Course` có thể được cập nhật bởi người quản trị, độc lập với sinh viên. Nếu hai nơi cùng sửa một bản sao nội dung, cần cơ chế đồng bộ; thay vì vậy, có thể quy định một nguồn cập nhật có thẩm quyền.

### 4.3. Bất biến quan hệ

Với ba tập bản ghi trong ví dụ:

1. Mỗi `studentId` xuất hiện tối đa một lần trong `Students`.
2. Mỗi `courseId` xuất hiện tối đa một lần trong `Courses`.
3. Mỗi cặp `(studentId, courseId)` xuất hiện tối đa một lần trong `Enrollments`.
4. Mọi enrollment phải trỏ đến **sinh viên và khóa học đang tồn tại** trong cùng snapshot.
5. `progressPercent` là số hữu hạn trong khoảng `0–100`; ví dụ này cho phép phần thập phân.

Nếu thiếu điều kiện 4, ta có **tham chiếu treo** (*dangling reference*) và không thể tái dựng view một cách đáng tin cậy.

### 4.4. Thứ tự có phải là một phần của dữ liệu?

Một quan hệ nhiều-nhiều không tự có “thứ tự đầu tiên”. Nếu UI cần hiển thị khóa học theo thứ tự đăng ký, hợp đồng phải lưu `enrolledAt` hoặc `position` rõ ràng. Nếu chỉ cần thứ tự ổn định theo ID, bước dựng view có thể sắp theo ID. **Thứ tự chèn của Map, thứ tự truy vấn SQL không có ORDER BY hay vị trí bản ghi trên đĩa** không thay thế quy tắc thứ tự nghiệp vụ.

## 5. Ưu điểm và chi phí của hai cách biểu diễn

| Tiêu chí | Dữ liệu lồng | Các tập bản ghi chuẩn hóa |
| --- | --- | --- |
| Đọc trọn một đối tượng cùng dữ liệu con | Thường thuận tiện, ít bước nối | Cần tra cứu/nối các bản ghi liên quan hoặc dựng view |
| Thông tin được nhiều đối tượng tham chiếu | Có thể bị lặp lại tại nhiều nơi | Thông tin chung thường có một bản ghi theo ID |
| Cập nhật metadata dùng chung | Phải xác định cập nhật tất cả bản sao hay chấp nhận snapshot | Thay một bản ghi chung, người đọc dùng dữ liệu mới |
| Kiểm tra tính toàn vẹn | Quan hệ trong cây thường được phản ánh qua cấu trúc cha–con | Cần kiểm tra khóa, tham chiếu và hành vi xóa |
| Lấy tất cả sinh viên trong một khóa | Có thể phải quét nhiều cây sinh viên | Có thể tạo index theo `courseId` hoặc dùng truy vấn join |
| Đồng bộ qua API | Tự chứa, thuận lợi cho một phản hồi hướng UI | Linh hoạt cho đồng bộ thay đổi theo từng thực thể |
| Dung lượng và locality | Có thể liên tiếp nếu lưu theo đối tượng; cũng có thể lặp metadata | Giảm lặp nhưng thêm ID, index và phép nối; locality tùy bố trí |
| Quy tắc cập nhật | Một cây thuộc sở hữu duy nhất dễ cập nhật nhất quán | Phải phối hợp nhiều tập khi thay đổi quan hệ |

**Lồng hay chuẩn hóa không tự quyết định tốc độ.** Hai thiết kế có thể có chi phí rất khác nhau trên từng workload: đọc một đơn cùng 5 dòng hàng khác với cập nhật tên một khóa được hàng triệu người học; chọn theo tần suất truy cập, kích thước và yêu cầu nhất quán, rồi đo.

## 6. TypeScript: định nghĩa kiểu cho hai cách biểu diễn

Ví dụ dùng dữ liệu sinh viên đã được **kiểm tra hình dạng tại biên**. `studentId`, `courseId`, `name` và `title` được giả định là chuỗi hợp lệ, mã đã chuẩn hóa thành định danh kỹ thuật; `progressPercent` sẽ được kiểm tra miền giá trị ở phép biến đổi. Tên khóa là thuộc tính thống nhất trong **một snapshot danh mục**. Nếu nhập bản ghi từ nhiều phiên bản danh mục khác nhau, phải đưa phiên bản vào hợp đồng hoặc chọn snapshot có thẩm quyền trước khi chuẩn hóa.

```ts
type NestedCourse = Readonly<{
  courseId: string;
  title: string;
}>;

type NestedEnrollment = Readonly<{
  course: NestedCourse;
  progressPercent: number;
}>;

type NestedStudent = Readonly<{
  studentId: string;
  name: string;
  enrollments: readonly NestedEnrollment[];
}>;

type StudentRow = Readonly<{
  studentId: string;
  name: string;
}>;

type CourseRow = Readonly<{
  courseId: string;
  title: string;
}>;

type EnrollmentRow = Readonly<{
  studentId: string;
  courseId: string;
  progressPercent: number;
}>;

type NormalizedData = Readonly<{
  students: readonly StudentRow[];
  courses: readonly CourseRow[];
  enrollments: readonly EnrollmentRow[];
}>;

type NormalizeError = Readonly<{
  code:
    | "DUPLICATE_STUDENT"
    | "CONFLICTING_COURSE"
    | "DUPLICATE_ENROLLMENT"
    | "INVALID_PROGRESS";
  studentId: string;
  courseId?: string;
}>;

type NormalizeResult =
  | Readonly<{ ok: true; value: NormalizedData }>
  | Readonly<{ ok: false; error: NormalizeError }>;
```

Kiểu tĩnh mô tả **hợp đồng giao tiếp**; nó không tự bảo đảm JSON nhận từ mạng có đúng cấu trúc. Adapter phải đọc đầu vào dưới dạng `unknown`, kiểm tra các trường, danh sách và chuỗi ID trước khi tạo `NestedStudent`. Ép kiểu bằng `as NestedStudent[]` không thay thế bước giải mã. Các ràng buộc quan hệ như trùng khóa hoặc metadata mâu thuẫn được xử lý ở bước tiếp theo.

## 7. Biến đổi dữ liệu lồng thành các tập bản ghi

Phép `normalizeStudents` dưới đây không ghi cơ sở dữ liệu và không sửa dữ liệu nguồn. Nó tạo các tập bản ghi mới trong một lần duyệt, kiểm tra trùng khóa và phát hiện khi cùng `courseId` nhưng tiêu đề khác nhau. Để đầu ra không phụ thuộc thứ tự đến của dữ liệu hợp lệ, ba tập kết quả được sắp theo mã kỹ thuật; với ID đã chuẩn hóa dạng ASCII, so sánh `<`/`>` cung cấp thứ tự xác định.

```ts
function compareId(a: string, b: string): number {
  return a < b ? -1 : a > b ? 1 : 0;
}

function normalizeStudents(
  input: readonly NestedStudent[]
): NormalizeResult {
  const students: StudentRow[] = [];
  const coursesById = new Map<string, CourseRow>();
  const enrollments: EnrollmentRow[] = [];
  const seenStudentIds = new Set<string>();

  for (const student of input) {
    if (seenStudentIds.has(student.studentId)) {
      return {
        ok: false,
        error: {
          code: "DUPLICATE_STUDENT",
          studentId: student.studentId,
        },
      };
    }
    seenStudentIds.add(student.studentId);
    students.push({
      studentId: student.studentId,
      name: student.name,
    });

    const seenCoursesForStudent = new Set<string>();

    for (const enrollment of student.enrollments) {
      const course = enrollment.course;
      const courseId = course.courseId;

      if (seenCoursesForStudent.has(courseId)) {
        return {
          ok: false,
          error: {
            code: "DUPLICATE_ENROLLMENT",
            studentId: student.studentId,
            courseId,
          },
        };
      }
      seenCoursesForStudent.add(courseId);

      if (
        !Number.isFinite(enrollment.progressPercent) ||
        enrollment.progressPercent < 0 ||
        enrollment.progressPercent > 100
      ) {
        return {
          ok: false,
          error: {
            code: "INVALID_PROGRESS",
            studentId: student.studentId,
            courseId,
          },
        };
      }

      const knownCourse = coursesById.get(courseId);
      if (knownCourse !== undefined && knownCourse.title !== course.title) {
        return {
          ok: false,
          error: {
            code: "CONFLICTING_COURSE",
            studentId: student.studentId,
            courseId,
          },
        };
      }
      if (knownCourse === undefined) {
        coursesById.set(courseId, {
          courseId,
          title: course.title,
        });
      }

      enrollments.push({
        studentId: student.studentId,
        courseId,
        progressPercent: enrollment.progressPercent,
      });
    }
  }

  // Chỉ sort các mảng cục bộ do hàm tạo.
  students.sort((a, b) => compareId(a.studentId, b.studentId));
  const courses = [...coursesById.values()].sort(
    (a, b) => compareId(a.courseId, b.courseId)
  );
  enrollments.sort(
    (a, b) =>
      compareId(a.studentId, b.studentId) ||
      compareId(a.courseId, b.courseId)
  );

  return {
    ok: true,
    value: { students, courses, enrollments },
  };
}
```

Ví dụ sử dụng với dữ liệu đã qua kiểm tra cấu trúc:

```ts
const nested: readonly NestedStudent[] = [
  {
    studentId: "S-01",
    name: "An",
    enrollments: [
      {
        course: { courseId: "C-TS", title: "TypeScript" },
        progressPercent: 80,
      },
      {
        course: {
          courseId: "C-DOP",
          title: "Data-Oriented Programming",
        },
        progressPercent: 20,
      },
    ],
  },
  {
    studentId: "S-02",
    name: "Bình",
    enrollments: [
      {
        course: { courseId: "C-TS", title: "TypeScript" },
        progressPercent: 40,
      },
    ],
  },
];

const normalized = normalizeStudents(nested);
if (normalized.ok) {
  console.log(normalized.value.students.length);    // 2
  console.log(normalized.value.courses.length);     // 2
  console.log(normalized.value.enrollments.length); // 3
}
```

Nếu một sinh viên đăng ký `C-TS` hai lần, phép biến đổi trả `DUPLICATE_ENROLLMENT`. Nếu `C-TS` xuất hiện ở hai sinh viên với tiêu đề mâu thuẫn, kết quả là `CONFLICTING_COURSE`, thay vì lặng lẽ chọn tiêu đề xuất hiện đầu tiên. Nếu nghiệp vụ thực sự cho phép các bản ghi metadata khác nhau theo thời điểm, hợp đồng phải được mở rộng bằng `catalogVersion` hoặc phiên bản của khóa học; tránh dùng một trường `title` không có ngữ cảnh thời gian.

Các mảng và bản ghi trong kết quả là **giá trị mới**, chỉ chứa `string` và `number`; không chia sẻ tham chiếu với object của input. Tuy nhiên, `Readonly` trong TypeScript chỉ hạn chế việc gán ở thời điểm kiểm tra kiểu, còn mảng/đối tượng kết quả **chưa được đóng băng ở runtime**. Nếu có nhiều nơi cùng giữ `NormalizedData` và cần bảo đảm bất biến lúc chạy, hãy áp dụng quyền sở hữu rõ, bản sao bảo vệ hoặc đóng băng từng mức cấu trúc.

## 8. Dựng view lồng từ tập bản ghi: nối đúng cách

Đối với màn hình một sinh viên, ta thường muốn biến dữ liệu chuẩn hóa trở lại dạng lồng. Nếu mỗi dòng enrollment tự đi quét toàn bộ `courses`, chi phí có thể tăng lớn khi số khóa học và lượt đăng ký tăng lên. Tạo **index tạm** từ tập dữ liệu sẵn có giúp tra cứu nhanh hơn:

```ts
type StudentView = Readonly<{
  studentId: string;
  name: string;
  enrollments: readonly Readonly<{
    course: CourseRow;
    progressPercent: number;
  }>[];
}>;

function buildStudentViews(data: NormalizedData): StudentView[] {
  const courseById = new Map(
    data.courses.map((course) => [course.courseId, course] as const)
  );

  const enrollmentsByStudent = new Map<string, EnrollmentRow[]>();
  for (const enrollment of data.enrollments) {
    const group = enrollmentsByStudent.get(enrollment.studentId) ?? [];
    group.push(enrollment);
    enrollmentsByStudent.set(enrollment.studentId, group);
  }

  return data.students.map((student) => {
    const rows = enrollmentsByStudent.get(student.studentId) ?? [];
    const details = rows.map((row) => {
      const course = courseById.get(row.courseId);
      if (course === undefined) {
        // Bất biến tham chiếu của snapshot bị vi phạm.
        throw new Error("Missing course: " + row.courseId);
      }
      return {
        course: { courseId: course.courseId, title: course.title },
        progressPercent: row.progressPercent,
      };
    });

    return {
      studentId: student.studentId,
      name: student.name,
      enrollments: details,
    };
  });
}

if (normalized.ok) {
  const views = buildStudentViews(normalized.value);
  console.log(views[0].studentId); // "S-01" với dữ liệu mẫu
  console.log(views[0].enrollments.length); // 2
}
```

Với giả định các ID hợp lệ và tham chiếu đầy đủ, `buildStudentViews` chỉ biến đổi dữ liệu; nó không phải gọi kho lưu trữ hay HTTP. Các `CourseRow` ở đầu ra được sao chép theo giá trị để view không vô tình giữ một object tham chiếu có thể thay đổi từ tập đầu vào. Nếu bản ghi là cấu trúc sâu hơn, phải xem xét các trường mutable lồng nhau.

Ở mức thuật toán, việc xây index và ghép view thường cần **O(S + C + E)** thời gian kỳ vọng với hash map, trong đó `S` là số sinh viên, `C` số khóa và `E` số enrollment. Khi chỉ dựng view cho *một sinh viên*, có thể dùng sẵn index `enrollmentsByStudentId` được duy trì cùng snapshot thay vì tạo lại index mỗi lần. Nhưng nếu index là cache lâu dài, phải có hợp đồng rõ ràng về **làm mới hoặc vô hiệu hóa** khi dữ liệu đổi.

Một điểm quan trọng: `normalizeStudents` chỉ tái tạo những khóa **xuất hiện trong bản lồng được truyền vào**. Nếu danh mục có khóa chưa có sinh viên nào đăng ký, những khóa đó sẽ **không tự xuất hiện** trong `courses`. Đây là **phép trích xuất từ một view**, không mặc nhiên thay thế được kho danh mục đầy đủ. Muốn chuẩn hóa trạng thái toàn hệ thống, phải lấy nguồn dữ liệu có thẩm quyền cho từng tập.

## 9. Cập nhật, xóa và toàn vẹn tham chiếu

Giả sử quản trị viên đổi tên `C-TS` thành “TypeScript nâng cao”:

- **Biểu diễn lồng:** nếu tiêu đề ở enrollment là bản sao nhằm phản ánh **metadata hiện hành**, phải tìm và cập nhật các bản sao. Nếu nó được định nghĩa là snapshot lịch sử, **không nên** cập nhật.
- **Biểu diễn chuẩn hóa:** sửa đúng bản ghi `CourseRow` có `courseId = C-TS`. Các view dựng lại từ snapshot mới sẽ hiển thị tên mới.

Với tiến độ của An trong `C-TS`, cả hai biểu diễn đều có một trường thuộc về **quan hệ**. Ở dạng chuẩn hóa, thao tác cập nhật phải xác định đúng cặp `(S-01, C-TS)`; ở dạng lồng, thao tác tìm đúng enrollment trong cây của sinh viên.

Xóa dữ liệu cần chính sách cụ thể:

| Hành động | Câu hỏi cần chốt |
| --- | --- |
| Xóa sinh viên | Xóa các enrollment liên quan, từ chối xóa, hay lưu lịch sử theo cơ chế khác? |
| Xóa khóa học | Có được xóa khi còn sinh viên đăng ký không? Có dùng soft delete hoặc lưu snapshot báo cáo? |
| Xóa enrollment | Chỉ xóa quan hệ hay cũng xóa bản ghi khóa? Thông thường xóa quan hệ **không xóa** thực thể được nhiều nơi dùng |
| Cập nhật ID | Có cho phép đổi ID không? Nếu có, mọi tham chiếu được cập nhật trong cùng giao dịch thế nào? |

Ở database quan hệ, **primary key**, **unique constraint**, **foreign key** và **transaction** có thể thực thi nhiều bất biến. Trong bộ nhớ, ta phải giữ các index đồng nhất với tập bản ghi; nếu có cập nhật đồng thời, cần cơ chế công bố snapshot nguyên vẹn hoặc đồng bộ phù hợp. Chỉ kiểm tra trước khi ghi **không bảo đảm** không có giao dịch khác làm dữ liệu thay đổi ở giữa.

## 10. Mẫu kết hợp: chuẩn hóa để quản lý, lồng để trao đổi

Không cần buộc toàn bộ hệ thống dùng một dạng duy nhất:

1. **Nguồn sự thật:** lưu thực thể chung theo ID và liên kết dưới dạng bản ghi riêng; đặt ràng buộc khóa/quan hệ.
2. **Xử lý nghiệp vụ:** thực hiện phép biến đổi trên các tập dữ liệu hoặc index phù hợp, có đầu vào/đầu ra rõ ràng và không tự truy cập I/O trong hàm tính.
3. **View/DTO:** dựng dữ liệu lồng có chủ đích cho màn hình hoặc phản hồi API; quy định dữ liệu là snapshot tại thời điểm nào, gồm trường nào và thứ tự ra sao.
4. **Cache:** chỉ lưu view đã kết xuất nếu đo thấy cần; gắn phiên bản hoặc chính sách vô hiệu hóa để tránh thông tin cũ bị xem là hiện hành.

```mermaid
flowchart LR
    A["Nguồn dữ liệu<br/>Students / Courses / Enrollments"] --> B["Lấy snapshot + index"]
    B --> C["Phép biến đổi<br/>join / group / filter"]
    C --> D["View lồng cho UI/API"]
    B --> E["Thống kê theo khóa học"]
    B --> F["Xử lý hàng loạt"]
```

Đây thường là thiết kế thực dụng: **bên trong** ưu tiên hợp đồng và tính toàn vẹn của thực thể; **ở biên** ưu tiên định dạng thuận tiện cho người dùng cụ thể. Việc trao đổi bằng JSON lồng không buộc dữ liệu phải được lưu lồng trên đĩa. Tương tự, lưu ở các bảng chuẩn hóa không buộc mỗi caller phải tự thực hiện hàng chục truy vấn để nối dữ liệu.

### Tránh lỗi N+1 khi lấy dữ liệu từ dịch vụ hoặc database

Một hàm dựng view thuần có thể nối các tập bản ghi **đã có trong bộ nhớ** rất hiệu quả. Nhưng nếu vòng lặp qua 1.000 enrollment rồi gọi database/API để lấy từng `Course`, ứng dụng có thể thực hiện thêm 1.000 lượt I/O — **N+1 query problem**. Giải pháp là lấy khóa liên quan theo lô, thực hiện join trong truy vấn thích hợp hoặc cache có chính sách rõ, sau đó truyền dữ liệu cho phép biến đổi. Tách I/O khỏi phép nối giúp quan sát và kiểm soát chi phí này.

## 11. Hiệu năng: mô hình quan hệ khác bố trí vật lý

Chuẩn hóa là quyết định về **danh tính, tham chiếu và tránh trùng thông tin**; còn AoS (*array of structures*) và SoA (*structure of arrays*) là quyết định về **bố trí dữ liệu trong bộ nhớ**. Hai trục này có liên hệ nhưng không đồng nhất.

Ví dụ `Enrollments` có thể lưu dạng:

```ts
// AoS: mỗi dòng có đủ các trường
const enrollmentsAoS = [
  { studentId: "S-01", courseId: "C-TS", progressPercent: 80 },
  { studentId: "S-02", courseId: "C-TS", progressPercent: 40 },
];

// SoA: các cột có cùng chỉ số biểu diễn một dòng
const enrollmentColumns = {
  studentIds: ["S-01", "S-02"],
  courseIds: ["C-TS", "C-TS"],
  progressPercents: new Float64Array([80, 40]),
};
```

SoA có thể thuận lợi khi chỉ quét `progressPercent` để tính trung bình hoặc lọc theo ngưỡng, vì các giá trị số nằm liên tiếp. Nhưng nếu thao tác cần đi theo quan hệ qua `studentId` và `courseId`, index hoặc cấu trúc ánh xạ ID mới là phần quan trọng. Việc chuyển đổi giữa AoS/SoA có chi phí; bố trí tối ưu cho một vòng lặp không nhất thiết tối ưu cho mọi truy vấn.

**Batch processing:** gom truy vấn khóa học và enrollment trong một số lần I/O thay vì gọi từng bản ghi; dùng index theo khóa để tránh quét lại toàn bộ dữ liệu ở mỗi lượt.

**ECS (Entity Component System):** cùng nguyên tắc tách thực thể và dữ liệu liên quan có thể giúp truy cập theo ID, nhưng ECS thường tối ưu việc nhóm và quét *component* để chạy hệ thống nhanh; **nó không phải bản sao trực tiếp của chuẩn hóa cơ sở dữ liệu**. Khi chọn representation cho component, cần xét truy vấn thường gặp và chi phí di chuyển thực thể giữa các nhóm.

**SIMD:** phép toán trên mảng số đồng nhất có thể được vector hóa, ví dụ tính tiến độ trên một lô enrollment. Tuy nhiên, thao tác nối quan hệ theo chuỗi ID, truy vấn hash map hoặc xử lý lỗi không tự nhận lợi ích SIMD chỉ vì dữ liệu đã chuẩn hóa.

**Đo đạc:** so sánh các thiết kế trên workload thật bằng thời gian truy vấn, số lượt I/O, số byte lưu trữ, số bản sao metadata, chi phí index, số byte cấp phát, GC, cache miss và độ trễ p95/p99. Một phương án giảm lặp dữ liệu nhưng làm tăng thời gian đọc view phổ biến có thể chưa phù hợp; ngược lại, lồng cả thực thể chung vào hàng triệu bản ghi gây chi phí cập nhật và bộ nhớ lớn.

## 12. Kiểm thử theo các bất biến của quan hệ

Hãy kiểm thử cả **hình dạng đầu ra** lẫn **ý nghĩa của mối quan hệ**:

| Tình huống | Kết quả mong đợi |
| --- | --- |
| Hai sinh viên cùng đăng ký `C-TS` với cùng tiêu đề | Một `CourseRow`, hai `EnrollmentRow` khác sinh viên |
| Một sinh viên xuất hiện hai lần trong đầu vào | `DUPLICATE_STUDENT` |
| Một sinh viên có hai enrollment cùng `courseId` | `DUPLICATE_ENROLLMENT` |
| Hai bản ghi cùng `courseId` nhưng khác `title` | `CONFLICTING_COURSE`, không chọn bản theo thứ tự đầu vào |
| `progressPercent = -1`, `101`, `NaN` hoặc `Infinity` | `INVALID_PROGRESS` |
| Hai nguồn dữ liệu hợp lệ có cùng bản ghi theo thứ tự khác nhau | Cùng tập bản ghi đầu ra với thứ tự đã công bố |
| Biến đổi xong rồi caller sửa object của mảng đầu vào | Kết quả đã tạo không bị thay đổi |
| Enrollment tham chiếu tới khóa không có trong tập `Courses` khi dựng view | Bị phát hiện là vi phạm bất biến tham chiếu |
| Một khóa chưa có người học | Chỉ có trong tập `Courses` nếu nguồn danh mục đưa khóa đó vào; không được bịa từ view sinh viên |

Những tính chất hữu ích cho kiểm thử theo dữ liệu sinh tự động:

- Các ID trong `students` và `courses` không trùng nhau **trong từng tập**.
- Mỗi cặp khóa của `enrollments` là duy nhất; mọi ID tham chiếu đều có bản ghi tương ứng.
- Tổng số enrollment của đầu vào hợp lệ bằng số bản ghi `enrollments` đầu ra.
- Chuyển `nested → normalized → student views` giữ nguyên **quan hệ nghiệp vụ và tiến độ**; thứ tự có thể thay đổi theo chính sách đã công bố, và metadata không liên quan không được tự bổ sung.
- Phép chuẩn hóa không sửa đầu vào; kết quả khi gọi lại với cùng snapshot đã ổn định có giá trị tương đương.

Lưu ý: kiểm thử *round-trip* không bảo đảm có thể khôi phục đúng từng byte JSON ban đầu. Nếu bước chuẩn hóa sắp theo ID, bỏ trường không dùng hoặc chuẩn hóa chuỗi ở biên, hình thức dữ liệu có thể khác nhưng **ngữ nghĩa hợp đồng** vẫn giữ.

## 13. Sai lầm thường gặp

1. **Lồng mọi thực thể có ID độc lập:** có thể gây lặp dữ liệu, cập nhật lệch và khó tìm kiếm theo chiều ngược quan hệ.
2. **Tách mọi trường thành tập riêng:** dẫn tới quá nhiều phép nối và hợp đồng phức tạp dù dữ liệu con chỉ thuộc một cha và luôn được đọc cùng cha.
3. **Nhầm ID với tên hiển thị:** tên có thể trùng hoặc đổi; định danh cần quy tắc ổn định phù hợp nghiệp vụ.
4. **Không kiểm tra tham chiếu treo:** enrollment trỏ đến sinh viên/khóa không tồn tại sẽ khiến view lỗi hoặc phải tự đoán dữ liệu.
5. **Quên khóa ghép của quan hệ:** với quan hệ nhiều-nhiều, cùng cặp ID có thể xuất hiện nhiều lần nếu không có unique constraint hoặc kiểm tra tương ứng.
6. **Coi thứ tự bản ghi là mặc định:** tập quan hệ không có thứ tự nghiệp vụ trừ khi hợp đồng lưu hoặc tính thứ tự đó.
7. **Lẫn snapshot lịch sử với metadata hiện hành:** sửa tên khóa không nhất thiết phải sửa tiêu đề đã lưu trong một chứng chỉ cũ; phải quyết định ngữ nghĩa trước.
8. **Dùng Map/index mutable chia sẻ mà không quản lý vòng đời:** index có thể lệch với tập bản ghi sau cập nhật; nên tái tạo từ snapshot hoặc cập nhật nguyên tử.
9. **Tạo N+1 truy vấn khi dựng view:** phép nối trong bộ nhớ không tự bảo đảm I/O hiệu quả; cần lấy dữ liệu theo lô.
10. **Đồng nhất chuẩn hóa logic với layout tối ưu CPU:** chuẩn hóa giảm lặp còn SoA/AoS, batch và SIMD phụ thuộc thuật toán nóng và phép đo.

## 14. Bài tập vận dụng

Một ứng dụng quản lý dự án có `Projects`, `Members` và `Assignments`; một thành viên có thể tham gia nhiều dự án, mỗi assignment có `role` và `joinedAt`.

1. Viết một JSON **lồng theo dự án** gồm ít nhất hai dự án, trong đó một thành viên tham gia cả hai. Xác định dữ liệu nào bị lặp và liệu đó là metadata hiện hành hay snapshot lịch sử.
2. Chuyển sang ba tập bản ghi, đặt khóa chính cho dự án/thành viên và khóa ghép cho assignment. Quy định có cho phép một thành viên giữ nhiều role trong cùng dự án hay không.
3. Thiết kế hàm `normalizeProjects(input)` trả kết quả thành công hoặc lỗi có cấu trúc khi ID trùng, member metadata mâu thuẫn hoặc assignment trùng khóa.
4. Thiết kế phép `buildProjectView(projectId, records)`, dùng index để lấy thành viên và vai trò. Xác định thứ tự hiện thị và cách xử lý tham chiếu thiếu.
5. Cho ví dụ cập nhật tên thành viên, rời dự án và xóa dự án; mô tả bất biến cần giữ khi cập nhật các tập.
6. Với 1 triệu assignment, đề xuất hai mẫu truy cập cần benchmark (ví dụ xem thành viên của dự án và đếm số dự án mỗi thành viên). So sánh index theo ID với quét tuần tự, và cho biết khi nào đáng cân nhắc SoA/batch.

**Tự kiểm tra:** biểu diễn lồng và chuẩn hóa phải diễn tả cùng quy tắc nghiệp vụ đã chọn. Nếu một thực thể có danh tính dùng chung, cần quyết định nơi dữ liệu có thẩm quyền được quản lý; nếu một trường thuộc chính mối quan hệ, nó phải gắn với liên kết thích hợp. Bất biến về ID, tham chiếu, thứ tự và vòng đời là một phần của hợp đồng.

**Ghi nhớ:** lồng dữ liệu giúp một view tự chứa và dễ đọc; chuẩn hóa thành các tập bản ghi giúp biểu diễn thực thể dùng chung và quan hệ nhiều-nhiều một cách nhất quán. Tách mô hình quan hệ khỏi phép nối và I/O làm hệ thống dễ kiểm thử, còn lựa chọn layout/index/batch phù hợp cần dựa trên mẫu truy cập và số đo thực tế.
