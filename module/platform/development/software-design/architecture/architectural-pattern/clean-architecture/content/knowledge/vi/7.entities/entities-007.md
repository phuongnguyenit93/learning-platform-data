# Kiểm soát quan hệ, collection và tính khả biến để tránh sửa trạng thái ngoài ý muốn

Trong Clean Architecture, **Entity** chứa những quy tắc nghiệp vụ cần được bảo vệ ngay cả khi giao diện, cơ sở dữ liệu hoặc framework thay đổi. Tuy nhiên, đưa quy tắc vào phương thức của Entity vẫn chưa đủ: nếu mã bên ngoài có thể trực tiếp sửa danh sách, thay đối tượng con hoặc thay đổi một tham chiếu đang được chia sẻ, **bất biến nghiệp vụ có thể bị phá vỡ mà không đi qua phương thức kiểm tra nào**.

Bài thuộc chương **Entity** của module `SOFTWARE_DESIGN_ARCHITECTURE_ARCHITECTURAL_PATTERN_CLEAN_ARCHITECTURE`. Mục tiêu của module là áp dụng **Dependency Rule** để tách chính sách nghiệp vụ khỏi UI, cơ sở dữ liệu và framework; người học thiết kế Entity, Use Case, boundary, adapter, composition root và kiểm thử phụ thuộc, từ đó tái cấu trúc hệ thống dễ thay đổi hơn.

Ở bài này, trọng tâm là ba câu hỏi:

1. Khi các Entity có quan hệ, **ai được quyền thay đổi quan hệ đó**?
2. Khi Entity chứa một **collection** (mảng, Map, Set), **ai được phép thêm, xóa và sắp xếp các phần tử**?
3. Khi một đối tượng được truyền qua nhiều lớp, **làm sao ngăn thay đổi trạng thái ngoài ý muốn thông qua tham chiếu chia sẻ**?

Ý tưởng xuyên suốt: **đối tượng sở hữu trạng thái phải kiểm soát các thao tác có thể làm thay đổi trạng thái đó**. Việc giữ mã nguồn phụ thuộc đúng chiều vào Entity không tự động đảm bảo trạng thái của Entity luôn đúng.

## 1. Trạng thái, bất biến và khả biến trong Entity

**Trạng thái (state)** là dữ liệu hiện tại của đối tượng, ví dụ danh sách bài học thuộc một khóa học. **Tính khả biến (mutability)** cho biết đối tượng có thể thay đổi trạng thái sau khi tạo hay không. **Bất biến nghiệp vụ (invariant)** là điều kiện bắt buộc phải đúng đối với mọi trạng thái hợp lệ.

Với Entity `Course` quản lý các bài học `Lesson`, giả sử có các quy tắc:

- Mã khóa học phải hợp lệ.
- Một khóa học không có hai bài học cùng mã.
- Tiêu đề bài học không được rỗng.
- Thứ tự bài học được thay đổi bằng một thao tác rõ ràng; không được mất bài hoặc lặp bài khi sắp xếp.
- Những thao tác bên ngoài như xem danh sách bài học không được tự ý sửa dữ liệu bên trong.

Điều kiện nghiệp vụ khác với điều kiện lưu trữ. Một unique constraint trên database có thể giúp chống mã trùng, nhưng **Entity cũng cần bảo vệ quy tắc khi chạy trong bộ nhớ**, chẳng hạn khi được sử dụng ở unit test hoặc một adapter khác.

### Vì sao public collection gây rủi ro?

~~~typescript
// Ví dụ có vấn đề: trạng thái nghiệp vụ bị lộ
type Lesson = { id: string; title: string };

class Course {
  constructor(
    readonly id: string,
    public lessons: Lesson[]
  ) {}

  addLesson(lesson: Lesson): void {
    if (this.lessons.some(item => item.id === lesson.id)) {
      throw new Error("DUPLICATE_LESSON");
    }
    this.lessons.push(lesson);
  }
}

const items = [{ id: "lesson-1", title: "Giới thiệu" }];
const course = new Course("course-1", items);

course.addLesson({ id: "lesson-2", title: "Kiến trúc" });
// Bỏ qua addLesson và quy tắc kiểm tra:
course.lessons.push({ id: "lesson-1", title: "Bản sao" });

// Cùng tham chiếu mảng từ constructor:
items.length = 0; // course.lessons cũng bị xóa sạch
~~~

Dù `addLesson()` có kiểm tra mã trùng, chương trình vẫn có ít nhất hai đường sửa trạng thái **không qua quy tắc**: trực tiếp dùng `course.lessons.push()` và sửa mảng `items` đã truyền cho constructor.

Nguyên nhân là **aliasing**: nhiều biến cùng tham chiếu một đối tượng có thể thay đổi. Đối tượng có quyền sửa dữ liệu trở thành một phần của giao diện điều khiển trạng thái dù người thiết kế không chủ ý cho phép.

## 2. Phân biệt Entity, Value Object và Aggregate khi thiết kế quan hệ

Một Entity có **định danh** và vòng đời. Value Object được nhận diện bằng **giá trị** và thường được thiết kế bất biến. Aggregate là một **ranh giới nhất quán** gồm một root và những đối tượng nằm dưới quyền kiểm soát của root cho các quy tắc cần được giữ đồng thời.

| Khái niệm | Đặc điểm | Ví dụ |
| --- | --- | --- |
| **Entity** | Có định danh, hành vi và trạng thái có thể thay đổi có kiểm soát | `Course` có `courseId`, `Lesson` có `lessonId` |
| **Value Object** | Không dựa vào định danh riêng; ưu tiên bất biến và so sánh theo giá trị | `LessonTitle`, `Duration`, `Money` |
| **Aggregate Root** | Điểm vào hợp lệ để thao tác với trạng thái của aggregate | `Course` quản lý các bài học thuộc cùng một chương trình |
| **Đối tượng ngoài aggregate** | Có vòng đời và quy tắc nhất quán riêng | `Learner`, `Enrollment`, `Payment` |

**Không phải mọi quan hệ dữ liệu đều phải chứa một object bên trong object khác.** Điều quan trọng là quy tắc nào cần được bảo đảm ngay trong một lần thay đổi và đối tượng nào chịu trách nhiệm bảo vệ quy tắc đó.

~~~mermaid
flowchart LR
    UC["Use Case<br/>EditCourseCurriculum"] --> ROOT["Course<br/>Aggregate Root"]
    ROOT --> CHILD["Lesson A / Lesson B<br/>Entity nội bộ"]
    UC --> REPO["CourseRepository<br/>Port"]
    SQL["Persistence Adapter"] --> REPO
    ENROLL["Enrollment Aggregate<br/>tham chiếu courseId"] -.-> ROOT
~~~

Sơ đồ là mô hình trách nhiệm giản lược. `Course` là nơi xử lý thêm, đổi tên, sắp xếp bài học. `Enrollment` chỉ giữ mã khóa học nếu không cần thao tác đồng bộ trên toàn bộ graph khóa học.

### Hai kiểu quan hệ cần phân biệt

**Quan hệ bên trong một aggregate**: ví dụ Course chứa Lesson và quy tắc sắp xếp. Có thể giữ các object con bên trong, nhưng **mọi thay đổi liên quan đến bất biến của Course đi qua Course**.

**Quan hệ giữa hai aggregate**: ví dụ Enrollment tham chiếu Learner và Course. Thường nên giữ **ID** của aggregate khác, thay vì giữ tham chiếu object sống để một aggregate tùy ý thay đổi aggregate kia. Use Case phối hợp nhiều aggregate và port khi quy trình cần nhiều dữ liệu.

Không có một kích thước aggregate đúng cho mọi hệ thống. Nếu một khóa học có hàng chục nghìn bài học và mỗi lần chỉnh sửa đều phải nạp toàn bộ, có thể cần tách ranh giới và điều chỉnh quy tắc nhất quán. Aggregate nên được thiết kế theo **bất biến và tần suất thay đổi**, không dựa đơn thuần vào quan hệ khóa ngoại.

## 3. Bao gói collection: chỉ cho phép thay đổi qua hành vi có tên

Thay vì để caller sở hữu mảng của Entity, Entity nên giữ trạng thái nội bộ và cung cấp các **hành vi nghiệp vụ** như `addLesson`, `renameLesson` và `reorderLessons`. Mỗi hành vi thực hiện kiểm tra trước khi thay đổi.

Ví dụ TypeScript sau dùng `#lessons` để che giấu collection ở mức runtime theo cú pháp private field của JavaScript hiện đại.

~~~typescript
// domain/Course.ts — phiên bản minh họa đầy đủ
export type LessonSeed = Readonly<{
  id: string;
  title: string;
}>;

export type LessonView = Readonly<{
  id: string;
  title: string;
}>;

class Lesson {
  readonly id: string;
  #title: string;

  constructor(id: string, title: string) {
    if (!id.trim()) throw new Error("INVALID_LESSON_ID");
    this.id = id;
    this.#title = Lesson.validateTitle(title);
  }

  get title(): string {
    return this.#title;
  }

  rename(nextTitle: string): void {
    this.#title = Lesson.validateTitle(nextTitle);
  }

  private static validateTitle(title: string): string {
    const normalized = title.trim();
    if (!normalized) throw new Error("EMPTY_LESSON_TITLE");
    return normalized;
  }
}

export class Course {
  readonly id: string;
  #lessons: Lesson[] = [];

  constructor(id: string, initialLessons: readonly LessonSeed[] = []) {
    if (!id.trim()) throw new Error("INVALID_COURSE_ID");
    this.id = id;

    // Tạo object nội bộ mới; không giữ tham chiếu đến mảng và seed bên ngoài.
    for (const seed of initialLessons) {
      this.addLesson(seed.id, seed.title);
    }
  }

  addLesson(id: string, title: string): void {
    if (this.#lessons.some(lesson => lesson.id === id)) {
      throw new Error("DUPLICATE_LESSON");
    }
    const lesson = new Lesson(id, title);
    this.#lessons.push(lesson);
  }

  renameLesson(id: string, nextTitle: string): void {
    const lesson = this.#lessons.find(item => item.id === id);
    if (!lesson) throw new Error("LESSON_NOT_FOUND");
    lesson.rename(nextTitle);
  }

  reorderLessons(orderedIds: readonly string[]): void {
    if (orderedIds.length !== this.#lessons.length ||
        new Set(orderedIds).size !== orderedIds.length) {
      throw new Error("INVALID_LESSON_ORDER");
    }

    const byId = new Map(this.#lessons.map(lesson => [lesson.id, lesson] as const));
    const reordered: Lesson[] = [];

    // Xác minh toàn bộ danh sách trước khi thay collection hiện tại.
    for (const id of orderedIds) {
      const lesson = byId.get(id);
      if (!lesson) throw new Error("INVALID_LESSON_ORDER");
      reordered.push(lesson);
    }

    this.#lessons = reordered;
  }

  listLessons(): ReadonlyArray<LessonView> {
    const views = this.#lessons.map(lesson =>
      Object.freeze({ id: lesson.id, title: lesson.title })
    );
    return Object.freeze(views);
  }
}
~~~

Những quyết định quan trọng trong ví dụ:

1. **Không giữ tham chiếu đầu vào:** constructor nhận các `LessonSeed` rồi tạo `Lesson` mới. Caller sửa mảng gốc hoặc phần tử của mảng gốc không làm thay đổi Course.
2. **Không trả object nội bộ:** `listLessons()` tạo các object chứa dữ liệu cần xem, thay vì trả `Lesson` thật hoặc mảng `#lessons`.
3. **Chặn đột biến tại boundary:** `Object.freeze()` chặn sửa mảng và các view nông trong ví dụ; phần tử chỉ chứa chuỗi nên không có object lồng nhau cần đóng băng.
4. **Hành vi có tên:** `renameLesson()` và `reorderLessons()` thể hiện ý nghĩa nghiệp vụ rõ hơn việc cho phép gọi `sort()` hoặc đổi phần tử theo index từ bên ngoài.
5. **Kiểm tra trước khi thay đổi:** `reorderLessons()` xác minh độ dài, ID trùng và ID không tồn tại trước khi thay mảng; khi thất bại, danh sách hiện tại giữ nguyên.
6. **Đổi trạng thái nội bộ là hợp lệ:** Course và Lesson vẫn có thể thay đổi; điều bị hạn chế là **đường thay đổi không được kiểm soát**.

Phương thức `addLesson()` hiện chặn trùng mã. Quy tắc khác như “khóa học đã xuất bản thì không được xóa bài học bắt buộc” có thể được bổ sung ở root hoặc chính sách miền phù hợp; không nên để controller tự sửa mảng để vượt qua quy tắc.

### Vì sao child Entity không được trả trực tiếp?

Nếu `Course.listLessons()` trả `Lesson[]` gồm các object `Lesson` thật, caller có thể gọi `lesson.rename(...)`, bỏ qua những kiểm tra ở `Course` như khóa học đã xuất bản hoặc thứ tự bài học. Trong ví dụ, `Lesson` chỉ được dùng bên trong aggregate, còn bên ngoài chỉ thấy `LessonView`.

Không phải child Entity **không bao giờ** được có hành vi riêng. Child vẫn có thể nắm quy tắc cục bộ. Điều quan trọng là các thao tác có ảnh hưởng đến bất biến của aggregate root được **điều khiển qua root**.

## 4. Readonly, private và immutable: các cơ chế khác nhau

Trong TypeScript/JavaScript, những từ có vẻ tương đương lại bảo đảm ở các mức khác nhau.

| Cơ chế | Bảo vệ được gì? | Chưa bảo vệ được gì? |
| --- | --- | --- |
| `readonly property` trong TypeScript | Ngăn gán lại property khi kiểm tra kiểu | Không ngăn sửa object/mảng lồng bên trong; không bảo đảm ở runtime |
| `ReadonlyArray<T>` | Ngăn gọi `push/splice/sort` trên biến có kiểu readonly khi biên dịch | Mảng thực vẫn có thể bị sửa qua alias hoặc code JS nếu không sao chép/đóng băng |
| `private` của TypeScript | Hạn chế truy cập trong mã TypeScript được type-check | Quyền riêng tư chủ yếu ở lúc kiểm tra kiểu, không phải cơ chế cách ly tuyệt đối tại runtime |
| `#field` của JavaScript | Ẩn field ở runtime khỏi truy cập property thông thường | Không làm dữ liệu bên trong tự bất biến nếu method làm lộ tham chiếu |
| `Object.freeze(object)` | Ngăn thêm/xóa/ghi lại property của object đã freeze ở runtime | Chỉ **shallow**, không tự đóng băng object lồng nhau hoặc bản thể đặc biệt |
| **Defensive copy** | Ngăn alias đầu vào/đầu ra sửa cùng object nội bộ | Bản sao nông vẫn chia sẻ các phần tử lồng nhau có thể thay đổi |
| **Immutable data model** | Mỗi thay đổi tạo giá trị mới; caller không sửa giá trị cũ | Cần quy ước cập nhật tham chiếu, kiểm soát performance và xử lý đồng thời |

Ví dụ sau cho thấy `readonly` **không đồng nghĩa với immutable sâu**:

~~~typescript
type CourseData = {
  readonly id: string;
  readonly lessons: readonly { id: string; title: string }[];
};

const rawLessons = [{ id: "l1", title: "Ban đầu" }];
const data: CourseData = {
  id: "c1",
  lessons: rawLessons
};

// data.lessons.push(...) bị TypeScript từ chối khi type-check.
rawLessons[0].title = "Đã thay đổi"; // Hoàn toàn hợp lệ!
console.log(data.lessons[0].title); // "Đã thay đổi"
~~~

Để an toàn, phải **sao chép ranh giới sở hữu** và kiểm soát quyền thay đổi tham chiếu. Dùng kiểu readonly rất hữu ích, nhưng nó là một phần của giải pháp.

### Object.freeze không phải “deep freeze” tổng quát

~~~typescript
const state = Object.freeze({
  title: "Clean Architecture",
  settings: { published: false }
});

// state.title = "..."; // Bị chặn trên object bên ngoài.
state.settings.published = true; // Object lồng bên trong vẫn có thể đổi.
~~~

Với object graph phức tạp, có thể dùng immutable value object, defensive copy ở từng cấp, cấu trúc dữ liệu bất biến hoặc hàm deep freeze được thiết kế cẩn thận. Không nên mặc định gọi `Object.freeze()` một lần sẽ bảo vệ toàn bộ graph; các loại như `Date`, `Map`, `Set` và đối tượng đặc biệt cần xử lý riêng.

## 5. Quan hệ và ownership: giữ object hay chỉ giữ ID?

Hai aggregate có thể liên kết về mặt nghiệp vụ mà không cần nắm object reference của nhau.

Ví dụ `Enrollment` liên hệ một người học với một khóa học:

~~~typescript
// domain/Enrollment.ts
export class Enrollment {
  constructor(
    readonly id: string,
    readonly learnerId: string,
    readonly courseId: string,
    private status: "ACTIVE" | "CANCELLED" = "ACTIVE"
  ) {}

  cancel(): void {
    if (this.status === "CANCELLED") {
      throw new Error("ALREADY_CANCELLED");
    }
    this.status = "CANCELLED";
  }

  currentStatus(): "ACTIVE" | "CANCELLED" {
    return this.status;
  }
}
~~~

Ở đây `Enrollment` giữ `learnerId` và `courseId`, không giữ trực tiếp hai object có thể thay đổi `Learner` và `Course`. Điều này giúp:

- Không tạo một graph object quá lớn khi nạp Enrollment.
- Tránh một aggregate tự ý thay đổi trạng thái của aggregate khác qua tham chiếu.
- Xác định rõ vòng đời và transaction của từng aggregate.
- Cho phép Use Case đọc trạng thái Course/Learner khi quy trình thực sự cần.

Nếu một quy tắc cần kiểm tra dữ liệu ở nhiều aggregate, Use Case hoặc domain service có thể điều phối các đối tượng và port. **Không nên biến một Entity thành nơi trực tiếp truy vấn cơ sở dữ liệu hoặc nhận toàn bộ repository chỉ để “tự kiểm tra mọi thứ”.**

### Với quan hệ nhiều-nhiều

Nhiều học viên tham gia nhiều khóa học thường được biểu diễn bằng một Entity liên kết như `Enrollment`. Nếu quan hệ có định danh, trạng thái, thời điểm đăng ký, tiến độ hoặc quyền hủy, đó là **khái niệm nghiệp vụ có vòng đời**, không đơn thuần là hai mảng đối xứng `course.learners` và `learner.courses`.

Tránh cập nhật thủ công hai collection ở hai aggregate riêng biệt để giữ “hai chiều” nhất quán. Dùng một nguồn sự thật cho quan hệ và các projection đọc phù hợp; khi cần nhất quán mạnh giữa nhiều bản ghi, xác định transaction và ràng buộc dữ liệu rõ ràng.

## 6. Quản lý thứ tự, trùng lặp và xóa phần tử có kiểm soát

Collection trong Entity thường mang ý nghĩa **miền nghiệp vụ**, không chỉ là cấu trúc dữ liệu.

| Cấu trúc | Phù hợp khi | Rủi ro cần xem xét |
| --- | --- | --- |
| **Array/List** | Thứ tự bài học là một quy tắc quan trọng | Duplicate, index sai, reorder không đầy đủ, bị lộ qua getter |
| **Set** | Cần tập ID hoặc giá trị không lặp | JS Set so sánh object theo tham chiếu, không theo ID nghiệp vụ |
| **Map** | Truy xuất nhanh theo business key | Trả Map trực tiếp cho caller sẽ cho phép `set/delete/clear` |
| **Collection bất biến** | Nhiều nơi đọc, ít thay đổi; ưu tiên snapshot | Chi phí tạo bản mới và cách xử lý identity/version |
| **Query từ repository** | Collection lớn hoặc thuộc aggregate khác | Đừng nạp cả graph nếu Use Case chỉ cần vài phần tử |

### Set không tự ngăn trùng Entity theo ID

~~~typescript
const a = { id: "lesson-1", title: "A" };
const b = { id: "lesson-1", title: "B" };

const lessons = new Set([a, b]);
console.log(lessons.size); // 2, vì a và b khác tham chiếu
~~~

Nếu quy tắc là **không trùng lessonId**, hãy kiểm tra ID hoặc dùng Map với key là ID. Không nên suy ra rằng `new Set(objects)` đáp ứng uniqueness nghiệp vụ.

### Reorder phải là một thao tác hợp lệ hoàn chỉnh

Giả sử Course có các bài học `["l1", "l2", "l3"]`. Một yêu cầu sắp xếp mới hợp lệ phải:

1. Chứa **đúng số bài học** hiện có.
2. **Không trùng ID**.
3. **Không chứa ID lạ**.
4. **Không làm mất ID** hiện có.
5. Chỉ cập nhật danh sách sau khi toàn bộ điều kiện đã đúng.

Trong phương thức `reorderLessons()` ở ví dụ trước, các điều kiện đều được kiểm tra. Nếu dữ liệu vào là `["l1", "l2", "l2"]`, phương thức ném lỗi và trạng thái cũ không đổi.

Nếu nghiệp vụ có quy tắc “bài giới thiệu phải đứng đầu” hoặc “chương đã xuất bản không thể thay thứ tự”, đây là nơi phù hợp để kiểm tra thêm, thay vì nhờ UI tự bảo đảm.

### Xóa và cascade cũng là chính sách

Ví dụ khi xóa một bài học, có thể có tiến độ học tập hoặc điểm số của người dùng tham chiếu bài đó. Việc “xóa bài học và mọi tiến độ liên quan” cần được cân nhắc theo **quy tắc nghiệp vụ và vòng đời dữ liệu**. Không nên tự động xem `ON DELETE CASCADE` là định nghĩa đầy đủ của nghiệp vụ.

Aggregate root có thể từ chối xóa bài bắt buộc hoặc chuyển sang trạng thái lưu trữ thay vì xóa. Adapter lưu trữ hiện thực cơ chế theo quyết định đó. Các quy tắc vượt nhiều aggregate cần được tổ chức ở use case/domain service cùng transaction hay workflow thích hợp.

## 7. Các nguồn rò rỉ khả biến thường gặp

### 7.1. Trả mảng nội bộ bằng getter

~~~typescript
// Không an toàn
class BadCourse {
  private items: string[] = ["l1", "l2"];

  getItems(): string[] {
    return this.items;
  }
}

const course = new BadCourse();
course.getItems().push("l3"); // Sửa trực tiếp trạng thái nội bộ.
~~~

Getter trông như thao tác đọc nhưng đã cung cấp **quyền ghi gián tiếp**. Có thể trả bản sao, snapshot readonly hoặc một projection chuyên biệt.

### 7.2. Sao chép nông với object lồng nhau

~~~typescript
const original = {
  settings: { published: false },
  lessons: [{ id: "l1", title: "Bài 1" }]
};

const copied = { ...original };
copied.settings.published = true;
copied.lessons[0].title = "Đã đổi";

// Cả original.settings và original.lessons[0] đều bị thay đổi.
~~~

Spread một object chỉ sao chép **lớp ngoài cùng**. Cần tạo object mới cho dữ liệu lồng nhau hoặc dùng value object bất biến.

### 7.3. Date là object có thể thay đổi

~~~typescript
class EnrollmentTime {
  #createdAt: Date;

  constructor(createdAt: Date) {
    this.#createdAt = new Date(createdAt.getTime());
  }

  get createdAt(): Date {
    return new Date(this.#createdAt.getTime());
  }
}

const input = new Date("2026-01-01T00:00:00.000Z");
const value = new EnrollmentTime(input);

input.setUTCFullYear(2030);
const output = value.createdAt;
output.setUTCFullYear(2040);

// value vẫn giữ thời gian ban đầu.
~~~

Nếu constructor giữ trực tiếp Date đầu vào hoặc getter trả chính Date nội bộ, caller có thể gọi các phương thức như `setTime()` để sửa nó, dù property được khai báo `readonly`.

Với thời gian trong domain, có thể cân nhắc lưu timestamp dạng number hoặc giá trị ISO chuẩn hóa, hay value object bất biến. Chọn cách phù hợp với quy tắc múi giờ và kiểu thời gian của nghiệp vụ.

### 7.4. Map/Set có thể thay đổi dù property readonly

~~~typescript
class BadEnrollmentIndex {
  readonly ids = new Set<string>();

  add(id: string): void {
    this.ids.add(id);
  }
}

const index = new BadEnrollmentIndex();
index.ids.clear(); // readonly không chặn gọi phương thức thay đổi Set.
~~~

Giữ Set hoặc Map ở private field, chỉ cung cấp thao tác cần thiết và trả dữ liệu kiểu primitive/snapshot khi đọc. `Object.freeze(new Set(...))` cũng không làm các phương thức `add()` hoặc `clear()` trở thành bất khả thi, vì trạng thái của Set được quản lý trong internal slots.

### 7.5. Event, cache và callback giữ tham chiếu sống

Nếu Entity truyền object nội bộ vào event hoặc callback, phía nhận có thể giữ và thay đổi tham chiếu đó về sau. Hãy truyền **sự kiện chứa dữ liệu bất biến theo giá trị** thay vì toàn bộ Entity/collection có thể thay đổi.

Ví dụ event nên mang `courseId`, `lessonId` và snapshot cần thiết, không nên chứa trực tiếp mảng `#lessons` của aggregate. Adapter có thể serialize event để truyền qua message broker mà không kéo đối tượng domain vào mã hạ tầng.

## 8. Dữ liệu qua boundary: tạo snapshot, không xuất object sống

Một Use Case có thể cần trả danh sách bài học cho controller. Nó nên trả **output DTO** hoặc view model đọc được, không phải trả aggregate root cùng object con để framework tùy ý serialize và sửa.

~~~mermaid
sequenceDiagram
    participant UI as HTTP Controller
    participant UC as GetCourseCurriculum Use Case
    participant C as Course Aggregate
    participant R as CourseRepository Port
    participant A as Database Adapter
    UI->>UC: execute(courseId)
    UC->>R: findById(courseId)
    R->>A: dispatch qua port
    A-->>R: Course được tái tạo
    R-->>UC: Course
    UC->>C: listLessons()
    C-->>UC: snapshot readonly
    UC-->>UI: CurriculumOutput DTO
~~~

Sơ đồ dùng một ký hiệu `Course Aggregate` riêng để nhấn mạnh nơi tạo snapshot; lúc chạy object Course được repository trả về, không nhất thiết là một service độc lập.

Ví dụ output DTO:

~~~typescript
// application/GetCourseCurriculum.ts
import { Course, LessonView } from "../domain/Course";

export interface CourseReader {
  findById(courseId: string): Promise<Course | null>;
}

export type CurriculumOutput = Readonly<{
  courseId: string;
  lessons: ReadonlyArray<LessonView>;
}>;

export class GetCourseCurriculum {
  constructor(private readonly courses: CourseReader) {}

  async execute(courseId: string): Promise<CurriculumOutput> {
    const course = await this.courses.findById(courseId);
    if (!course) throw new Error("COURSE_NOT_FOUND");

    return Object.freeze({
      courseId: course.id,
      lessons: course.listLessons()
    });
  }
}
~~~

Use Case biết hợp đồng của repository và Entity phía trong. HTTP adapter chuyển `CurriculumOutput` thành JSON; dữ liệu không cần chứa ORM model, framework request hoặc reference đến child Entity.

**Snapshot** có thể lỗi thời ngay sau khi trả về nếu có request khác sửa khóa học. Snapshot an toàn khỏi sửa do alias **không có nghĩa** nó luôn là dữ liệu mới nhất; bài toán cập nhật đồng thời cần cơ chế khác.

## 9. Tái tạo Entity từ cơ sở dữ liệu mà vẫn giữ bất biến

Persistence adapter không nên bypass constructor hoặc thay private fields một cách tùy ý để tạo trạng thái bất hợp lệ. Nó cần chuyển row/document thành dữ liệu hợp lệ để Entity tái lập được các quy tắc.

~~~typescript
// adapters/persistence/courseMapper.ts
import { Course } from "../../domain/Course";

type CourseRecord = {
  id: string;
  lessons: Array<{ id: string; title: string }>;
};

export function toDomain(record: CourseRecord): Course {
  return new Course(
    record.id,
    record.lessons.map(item => ({
      id: item.id,
      title: item.title
    }))
  );
}

export function toRecord(course: Course): CourseRecord {
  return {
    id: course.id,
    lessons: course.listLessons().map(lesson => ({
      id: lesson.id,
      title: lesson.title
    }))
  };
}
~~~

Nếu dữ liệu database có ID trùng hoặc tiêu đề rỗng, constructor có thể từ chối. Đây là tín hiệu **dữ liệu persisted không thỏa invariant**; adapter/ứng dụng cần xử lý bằng cơ chế kiểm tra, migration hoặc báo lỗi phù hợp, không nên âm thầm bỏ qua để “cho chạy”.

Khi dữ liệu lớn hoặc có nhiều trạng thái lịch sử, có thể định nghĩa factory tái tạo (rehydration) riêng, nhưng không nên tạo lỗ hổng cho phép bất kỳ dữ liệu nào được đưa vào Entity mà không được đánh giá hợp lệ. Một số invariant có thể được giữ bằng database constraint và transaction kết hợp với kiểm tra domain.

### Mapping khác với kéo ORM model vào Entity

Một class có decorator ORM, lazy-loaded collection hay proxy có thể bị tác động bởi session/transaction của database. Nếu đưa các object đó vào domain và trả từ getter, thao tác tưởng là đọc có thể kích hoạt truy vấn hoặc khiến caller sửa persistence state không chủ ý.

Clean Architecture ưu tiên **để persistence model ở adapter** và ánh xạ sang mô hình miền theo nhu cầu. Mức tách cụ thể phụ thuộc dự án, nhưng nguyên tắc cốt lõi là Entity không cần biết ORM để bảo vệ bất biến.

## 10. Bảo vệ trạng thái trước cập nhật đồng thời

Bao gói collection giải quyết **sửa ngoài ý muốn qua tham chiếu trong cùng bộ nhớ**. Nó **không tự giải quyết** hai request cùng sửa dữ liệu lưu trữ.

Giả sử hai request nạp Course ở version 8:

1. Request A thêm bài học `l3`.
2. Request B đổi tên `l2`.
3. A lưu version 9.
4. B lưu toàn bộ snapshot cũ thành version 9, làm mất `l3` nếu ghi đè không kiểm soát.

Đây là **lost update**. Một cách xử lý là **optimistic concurrency control** bằng version.

Port thuộc application hoặc domain có thể diễn tả yêu cầu lưu theo version mà không phụ thuộc SQL:

~~~typescript
// application/ports/CourseRepository.ts
import { Course } from "../../domain/Course";

export type LoadedCourse = Readonly<{
  course: Course;
  version: number;
}>;

export type SaveCourseResult = "SAVED" | "VERSION_CONFLICT";

export interface CourseRepository {
  load(courseId: string): Promise<LoadedCourse | null>;

  save(
    course: Course,
    expectedVersion: number
  ): Promise<SaveCourseResult>;
}
~~~

Adapter database có thể hiện thực phép ghi so sánh version:

~~~sql
UPDATE courses
SET serialized_lessons = :newLessons,
    version = version + 1
WHERE id = :courseId
  AND version = :expectedVersion;
~~~

Nếu số hàng cập nhật là 0, cần phân biệt **bản ghi không tồn tại** và **version đã thay đổi**, tùy hợp đồng hệ thống. Use Case có thể báo xung đột, yêu cầu người dùng tải lại, hoặc retry có kiểm soát khi có thể an toàn áp dụng lại thay đổi.

**Không nên tự động retry mọi thao tác:** khi quy tắc dựa vào thứ tự bài học hoặc có tác dụng phụ ngoài database, cần xác định hành vi khi reapply và idempotency trước khi retry.

Trong trường hợp yêu cầu nhất quán mạnh hơn, có thể cần transaction, lock hoặc kiến trúc khác. Ranh giới aggregate cho biết các invariant nào cần được bảo vệ cùng nhau; adapter chịu trách nhiệm cơ chế kỹ thuật để thực hiện điều đó.

## 11. Kiểm thử bất biến và rò rỉ tham chiếu

Để kiểm tra Entity đã kiểm soát quan hệ, collection và khả biến chưa, cần kiểm thử **những đường sửa không được phép**, ngoài happy path.

### 11.1. Không giữ tham chiếu từ constructor

~~~typescript
// tests/Course.test.ts
import test from "node:test";
import assert from "node:assert/strict";
import { Course } from "../domain/Course";

test("Course không bị thay đổi khi caller sửa seed đầu vào", () => {
  const seeds = [{ id: "l1", title: "Bài 1" }];
  const course = new Course("c1", seeds);

  seeds[0].title = "Bị sửa từ bên ngoài";
  seeds.push({ id: "l2", title: "Bài 2" });

  assert.deepEqual(course.listLessons(), [
    { id: "l1", title: "Bài 1" }
  ]);
});
~~~

### 11.2. Getter không cho phép sửa collection nội bộ

~~~typescript
test("listLessons trả snapshot đã đóng băng", () => {
  const course = new Course("c1", [
    { id: "l1", title: "Bài 1" }
  ]);
  const views = course.listLessons();

  assert.equal(Object.isFrozen(views), true);
  assert.equal(Object.isFrozen(views[0]), true);

  // Ép kiểu ở runtime không làm quyền sửa phát sinh.
  assert.throws(() => {
    (views as unknown as Array<{ id: string; title: string }>).push({
      id: "l2",
      title: "Bài 2"
    });
  }, TypeError);

  assert.deepEqual(course.listLessons(), [
    { id: "l1", title: "Bài 1" }
  ]);
});
~~~

Đây là test TypeScript dùng module chuẩn; cần cấu hình môi trường test/transpile tương ứng. `Object.freeze()` bảo vệ runtime với các object phẳng trong ví dụ, còn `ReadonlyArray` giúp trình biên dịch ngăn mã hợp lệ của TypeScript gọi phương thức sửa.

### 11.3. Thao tác thất bại không để lại trạng thái dở dang

~~~typescript
test("reorder lỗi giữ nguyên thứ tự cũ", () => {
  const course = new Course("c1", [
    { id: "l1", title: "Bài 1" },
    { id: "l2", title: "Bài 2" }
  ]);

  assert.throws(
    () => course.reorderLessons(["l1", "l1"]),
    /INVALID_LESSON_ORDER/
  );
  assert.throws(
    () => course.reorderLessons(["l1", "unknown"]),
    /INVALID_LESSON_ORDER/
  );

  assert.deepEqual(
    course.listLessons().map(item => item.id),
    ["l1", "l2"]
  );

  course.reorderLessons(["l2", "l1"]);
  assert.deepEqual(
    course.listLessons().map(item => item.id),
    ["l2", "l1"]
  );
});
~~~

### 11.4. Quy tắc thêm và đổi tên

~~~typescript
test("không cho mã bài học trùng hoặc tiêu đề rỗng", () => {
  const course = new Course("c1", [
    { id: "l1", title: "Bài 1" }
  ]);

  assert.throws(
    () => course.addLesson("l1", "Bản sao"),
    /DUPLICATE_LESSON/
  );
  assert.throws(
    () => course.renameLesson("l1", "   "),
    /EMPTY_LESSON_TITLE/
  );

  assert.deepEqual(course.listLessons(), [
    { id: "l1", title: "Bài 1" }
  ]);
});
~~~

Các kiểm thử trên quan sát trạng thái qua API công khai hợp lệ, không dùng reflection để can thiệp private field. Ngoài unit test, nên có **integration test của persistence adapter** để chứng minh dữ liệu sau khi lưu và nạp lại vẫn thỏa invariant và cơ chế version ngăn lost update.

## 12. Các sai lầm thường gặp khi refactor Entity

| Dấu hiệu | Rủi ro | Cách xử lý |
| --- | --- | --- |
| `public lessons: Lesson[]` | Caller thêm/xóa/sửa trực tiếp, bypass kiểm tra | Private collection; hành vi `add/rename/reorder` |
| Constructor nhận `Lesson[]` rồi gán trực tiếp | Caller sửa mảng đầu vào làm Entity đổi theo | Defensive copy và tạo phần tử thuộc sở hữu mới |
| Getter trả `this.#lessons` | Lộ tham chiếu sống ra ngoài | Trả snapshot/DTO hoặc readonly view được bảo vệ |
| Dùng `readonly Lesson[]` và cho rằng runtime bất biến | Có thể bị sửa qua alias hoặc JS | Sao chép boundary; cân nhắc freeze/immutable values |
| `new Set(lessonObjects)` để chống trùng lessonId | So sánh tham chiếu, không so ID | Kiểm tra business key hoặc Map theo ID |
| Hai aggregate giữ object reference của nhau và cập nhật hai chiều | Vòng phụ thuộc, graph lớn, khó consistency | Tham chiếu bằng ID; Use Case điều phối |
| Entity trả Date hoặc Map nội bộ | Caller dùng method mutate được | Trả bản sao hoặc dữ liệu thuần |
| ORM model được dùng trực tiếp như Entity ở mọi nơi | Rò rỉ framework, proxy/lazy-load gây side effect | Mapping tại persistence adapter khi cần |
| Hai request ghi toàn bộ aggregate không kiểm tra version | Lost update | Optimistic locking/transaction phù hợp |
| Entity không cho sửa gì nhưng controller trực tiếp cập nhật row | Chính sách vẫn bị bypass qua đường khác | Đưa write path qua Use Case và port, kiểm soát quyền DB |

Một hạn chế khác cần nhớ: **đóng băng toàn bộ object graph không phải luôn là lựa chọn tốt nhất**. Đôi khi mô hình mutable được bao gói tốt dễ hiểu, hiệu quả và an toàn hơn. Ngược lại, với value object nhỏ được chia sẻ rộng rãi, thiết kế bất biến hoàn toàn thường giảm rủi ro.

## 13. Checklist khi thiết kế Entity có quan hệ và collection

Trước khi cho phép mã khác sử dụng Entity, hãy kiểm tra:

- [ ] Định danh, vòng đời và invariant của Entity đã rõ.
- [ ] Ranh giới aggregate được quyết định từ quy tắc nhất quán, không chỉ dựa vào foreign key.
- [ ] Caller không thể thay collection hoặc object con mà bỏ qua hành vi nghiệp vụ.
- [ ] Constructor/factory sao chép dữ liệu mutable đầu vào khi cần.
- [ ] Getter không làm lộ mảng, Map, Set, Date hoặc nested object sống.
- [ ] Các thao tác thêm/xóa/đổi tên/sắp xếp có tên và kiểm tra điều kiện đầy đủ.
- [ ] Các thao tác thất bại không để lại trạng thái đã thay đổi một phần.
- [ ] Quan hệ giữa aggregate được biểu diễn bằng ID hoặc tham chiếu chỉ đọc phù hợp, có chiến lược tải rõ ràng.
- [ ] Adapter lưu trữ tái tạo Entity qua factory/constructor bảo vệ invariant.
- [ ] DTO và domain event được tạo từ snapshot an toàn.
- [ ] Khi nhiều request cùng sửa, có cơ chế version/transaction và xử lý xung đột.
- [ ] Unit test xác nhận cả hành vi hợp lệ lẫn đường sửa trái phép.

Checklist không có nghĩa mọi Entity bắt buộc dùng `Object.freeze()`, `Map`, aggregate root hoặc optimistic locking. Chọn cơ chế tương ứng với **nguy cơ, invariant và nhu cầu thực**.

## 14. Câu hỏi vận dụng

**Tình huống A.** Entity `Course` có `private readonly lessons: Lesson[]` và getter trả `this.lessons`. Caller có thể `push()` vào mảng trả về không?

**Đáp án:** Có thể. `readonly` ngăn gán lại property trong TypeScript, không làm mảng bất biến; getter làm lộ cùng tham chiếu. Cần trả snapshot hoặc một hình thức truy cập không cấp quyền sửa.

**Tình huống B.** Hai đối tượng Lesson khác nhau có cùng `id` được đưa vào `Set<Lesson>`. Set có tự chặn phần tử thứ hai không?

**Đáp án:** Không, nếu hai object có tham chiếu khác nhau. Set dùng danh tính object khi so sánh object, không dùng `lesson.id`. Quy tắc uniqueness theo ID phải được kiểm tra riêng.

**Tình huống C.** Use Case nhận `Enrollment` và gọi `enrollment.course.close()`, làm thay đổi Course từ bên trong một aggregate khác. Điều gì đáng xem lại?

**Gợi ý:** Cần kiểm tra ownership và ranh giới aggregate. Course có thể là aggregate root riêng; Enrollment nên giữ courseId, còn Use Case quyết định khi nào cần tải và thay đổi Course.

**Tình huống D.** `listLessons()` trả một mảng mới bằng `[...this.lessons]`, nhưng các phần tử là object mutable gốc. Đã an toàn chưa?

**Đáp án:** Chưa. Mảng mới ngăn thêm/xóa trên mảng gốc, nhưng các object bên trong vẫn được chia sẻ. Cần sao chép phần tử hoặc trả value object/DTO bất biến.

**Tình huống E.** Hai quản trị viên cùng sửa thứ tự bài học, mỗi người nạp snapshot version 5. Lưu version của người cuối sẽ luôn đúng không?

**Đáp án:** Không. Việc ghi sau có thể đè thay đổi trước. Nên kiểm tra expectedVersion hoặc dùng cơ chế đồng thời thích hợp, sau đó yêu cầu giải quyết xung đột.

**Tình huống F.** Vì sao kiểm thử Entity trong bộ nhớ chưa đủ để đảm bảo mọi dữ liệu trên hệ thống đều hợp lệ?

**Đáp án:** Cơ sở dữ liệu có thể bị thay qua nhiều đường, dữ liệu lịch sử có thể sai, và race condition có thể xảy ra giữa các request. Cần kết hợp validation miền, quyền ghi qua Use Case, constraint/transaction, kiểm thử adapter và chiến lược migration.

## 15. Ghi nhớ

- **Bảo vệ invariant** là mục tiêu; `private` hay `readonly` chỉ là công cụ.
- **Collection thuộc sở hữu Entity/Aggregate** cần được sửa qua hành vi nghiệp vụ, không qua mảng hay Map được trả trực tiếp.
- **Defensive copy và snapshot** ngăn rò rỉ tham chiếu; copy nông không đủ cho nested mutable objects.
- **Aggregate root** kiểm soát các thay đổi có ảnh hưởng đến tính nhất quán bên trong aggregate; giữa các aggregate thường giao tiếp qua ID và Use Case.
- **Readonly của TypeScript** chủ yếu là bảo đảm khi kiểm tra kiểu; cần hiểu rõ bảo đảm runtime của private field, freeze và các cấu trúc mutable.
- **Kiểm thử bất biến, aliasing, reorder và lỗi nửa chừng** để chắc chắn không tồn tại đường sửa ngoài ý muốn.
- **Optimistic locking hoặc transaction** bổ sung khả năng chống thay đổi ghi đè khi nhiều tác nhân sửa cùng dữ liệu; bao gói trong bộ nhớ không thay thế được chúng.
- Theo **Dependency Rule**, Entity giữ chính sách và cấu trúc trạng thái; adapter xử lý mapping và hạ tầng, Use Case điều phối mục tiêu người dùng.

Hãy đánh giá một Entity bằng câu hỏi: **“Có đường nào để mã bên ngoài làm trạng thái này thay đổi mà không thông qua một hành vi đã kiểm tra quy tắc nghiệp vụ không?”** Nếu có, đó là nơi cần thiết kế lại ranh giới sở hữu và quyền thay đổi.
