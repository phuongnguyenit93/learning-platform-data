# Xử lý lazy loading và tránh phụ thuộc vào phiên ORM trong domain hoặc presenter

**Lazy loading** là kỹ thuật hoãn nạp dữ liệu liên quan cho đến khi có đoạn mã thực sự truy cập dữ liệu đó. Trong nhiều ORM, kỹ thuật này được triển khai bằng **proxy**, **persistent collection** hoặc property có khả năng kích hoạt truy vấn. Nó có thể giúp tiết kiệm truy vấn khi quan hệ không được sử dụng, nhưng cũng dễ biến một thao tác đọc property tưởng như thuần túy thành I/O phụ thuộc vào **phiên ORM (session)**.

Trong Clean Architecture, vấn đề không nằm ở việc ORM có hỗ trợ lazy loading hay không. Vấn đề xuất hiện khi **Domain Entity, Use Case hoặc Presenter phải biết đối tượng đang gắn với session nào, liệu session còn mở không, hoặc khi nào một property sẽ bí mật chạy SQL**.

Bài này tập trung vào cách giữ lazy loading **bên trong persistence adapter**; khôi phục đối tượng miền có dữ liệu cần thiết và không mang proxy; dùng **read projection** cho màn hình; ngăn N+1 query; và thiết kế transaction, mapping cùng kiểm thử ở đúng ranh giới.

Bài thuộc chương **Ánh xạ lưu trữ** của module `SOFTWARE_DESIGN_ARCHITECTURE_ARCHITECTURAL_PATTERN_CLEAN_ARCHITECTURE`. Theo mục tiêu của module, người học áp dụng Clean Architecture để tách Entity, Use Case, boundary, adapter và composition root khỏi chi tiết giao diện, database, framework theo **Dependency Rule**, qua đó kiểm thử phụ thuộc và tái cấu trúc hệ thống dễ thay đổi hơn.

**Mục tiêu học tập:** giải thích cách lazy loading tương tác với ORM session; nhận diện session leak, N+1 và lỗi serialization; phân biệt nạp Aggregate với read projection; thiết kế mapper và Repository đúng ranh giới; kiểm thử cả functional correctness và các vấn đề truy vấn tiềm ẩn.

## 1. Lazy loading hoạt động như thế nào?

Giả sử hệ thống học tập có bảng `courses` và `course_lessons`. Một khóa học có nhiều bài học.

Khi truy vấn Course, ORM có thể xử lý quan hệ theo nhiều chiến lược:

| Chiến lược | Ý nghĩa | Khi nào hữu ích | Rủi ro chính |
| --- | --- | --- | --- |
| **Lazy loading** | Chỉ tải Course trước; lúc truy cập Lessons mới thực hiện query | Luồng ít khi dùng quan hệ | Query ẩn, N+1, phụ thuộc session |
| **Eager loading có chủ đích** | Tải những quan hệ cần thiết cho tác vụ ngay khi query | Use Case biết cần Lesson để kiểm tra bất biến | Tải dư, join nhiều dòng, pagination khó |
| **Explicit loading** | Adapter tự gọi truy vấn nạp quan hệ ở thời điểm xác định | Muốn kiểm soát thứ tự và độ lớn dữ liệu | Dễ quên tải hoặc đọc không nhất quán nếu thiếu snapshot |
| **Read projection** | Query thẳng ra dữ liệu thuần đúng trường màn hình cần | Trang danh sách, dashboard, báo cáo | Không phải Aggregate để dùng cho lệnh ghi |

**Lazy loading không tự động sai.** Nó là quyết định triển khai ở tầng persistence. Vấn đề bắt đầu khi một lớp trong vòng chính sách coi proxy của ORM là đối tượng miền thuần, hoặc UI vô tình truy cập một quan hệ khiến database query xảy ra trong lúc render.

### Phiên ORM là gì?

Phiên ORM (ví dụ session, persistence context, unit-of-work context hoặc entity manager tùy công nghệ) quản lý các object đang được theo dõi, identity map, dirty checking và việc nạp quan hệ. Một lazy proxy có thể cần phiên đó **còn sống và đúng phạm vi** để truy vấn dữ liệu chưa tải.

Đừng hiểu session là một đặc tính chung của mọi thư viện. Chẳng hạn:

- Một số ORM như Hibernate có proxy/persistent collections có thể truy vấn khi getter được gọi.
- TypeORM có thể cấu hình lazy relation bằng promise ở một số mô hình; việc truy cập có thể sinh query.
- Prisma thông thường sử dụng các truy vấn rõ ràng và `include/select` thay vì property proxy tự động lazy theo cơ chế của Hibernate.

Vì vậy, **kiểm tra đúng hành vi của ORM đang dùng**. Nguyên tắc kiến trúc vẫn giống nhau: Use Case và Presenter không được dựa vào khả năng gọi I/O ẩn từ object trả về.

## 2. Phản ví dụ: Presenter đọc lazy relation sau khi session đóng

Mã sau minh họa một kiểu ORM có lazy relation, không phải API chung của mọi ORM:

~~~typescript
// PHẢN VÍ DỤ: pseudocode kiểu TypeORM lazy relation.
class CourseOrmEntity {
  id!: string;
  title!: string;
  lessons!: Promise<LessonOrmEntity[]>;
}

async function handleCourseRequest(courseId: string) {
  const course = await ormCourseRepository.findOneById(courseId);

  // Phiên truy vấn có thể kết thúc tại đây.
  return renderCourseDetails(course);
}

async function renderCourseDetails(course: CourseOrmEntity) {
  const lessons = await course.lessons; // Có thể kích hoạt SQL.
  return {
    heading: course.title,
    lessonCount: lessons.length
  };
}
~~~

Nếu session đã đóng, đoạn `await course.lessons` có thể gặp lỗi kiểu *lazy initialization/session closed*. Nếu session vẫn mở, Presenter có thể chạy một query không được dự kiến, rồi nhân số query theo số khóa học đang render.

Dù mã chạy thành công trong môi trường phát triển, nó vẫn có vấn đề ranh giới:

- Presenter phải biết quan hệ của ORM và có thể chờ I/O.
- Khả năng render phụ thuộc vòng đời session, một chi tiết của persistence.
- Test View Model cần fake quan hệ lazy hoặc ORM context.
- Thay đổi DB schema hoặc cách cấu hình ORM có thể làm thay đổi kết quả render.
- Lỗi truy vấn xuất hiện rất muộn, ở tầng trình bày, khó xác định nguồn gốc.

**Giải pháp:** chuyển ORM object thành **Domain Entity hoặc DTO/projection đã materialize hoàn chỉnh** trước khi rời persistence adapter. Presenter chỉ sử dụng dữ liệu ứng dụng đã sẵn sàng.

## 3. “Lazy loading leak” vi phạm Dependency Rule như thế nào?

Dependency Rule yêu cầu phụ thuộc **mã nguồn** hướng về chính sách phía trong. Khi Domain import ORM entity hoặc Presenter cần một ORM session, chi tiết tầng ngoài đã xâm nhập vào nơi không thuộc trách nhiệm của nó.

~~~mermaid
flowchart LR
    HTTP["HTTP / UI Adapter"] --> UC["Use Case"]
    UC --> PORT["Repository / Query Port"]
    SQL["Persistence Adapter"] --> PORT
    SQL --> DOM["Domain Entity"]
    UC --> DOM
    UC --> OUT["Use Case Output"]
    PRES["Presenter"] --> OUT
    PRES --> VM["View Model"]
    SQL --> ORM["ORM Session / SQL / Proxy"]
~~~

Trong sơ đồ, **mũi tên là phụ thuộc mã nguồn**, không phải thứ tự runtime của mỗi thao tác. Use Case gọi port, adapter thực hiện truy vấn ở runtime; nhưng Domain không import proxy/ORM entity hoặc transaction manager.

Một đường đi không nên có:

~~~mermaid
flowchart TD
    ORM["ORM Lazy Collection"] --> DOMAIN["Domain Entity giữ proxy"]
    DOMAIN --> UC["Use Case"]
    UC --> P["Presenter truy cập relation"]
    P --> S["Cần session còn mở"]
~~~

Dù các import hình thức đã được “giấu” trong một interface, nếu hành vi của Domain Entity chỉ đúng khi còn session, hệ thống vẫn bị **coupling ở mức runtime và ngữ nghĩa**.

### Bốn ranh giới trách nhiệm

| Thành phần | Nên biết | Không nên biết |
| --- | --- | --- |
| **Domain Entity** | Identity, trạng thái, bất biến, hành vi miền | ORM session, lazy proxy, SQL, fetch strategy |
| **Use Case** | Mục tiêu ứng dụng, Entity/projection, port, kết quả | Khi nào ORM mở/đóng, cách lazy property chạy query |
| **Persistence Adapter** | Row/ORM object, mapper, query plan, session/transaction | HTML, CSS, nhãn UI |
| **Presenter** | Output Model, locale, format, View Model/Response DTO | ORM entity, lazy relation, SQL query, transaction |

**Phép thử đơn giản:** nếu ngắt database ngay sau khi Repository/Query Port đã trả về, Domain Entity và Presenter có thể tiếp tục xử lý dữ liệu đã trả **mà không nảy sinh truy vấn mới** hay không?

## 4. Vì sao “Open Session in View” không phải lời giải kiến trúc?

Một số stack có cách vận hành thường được gọi là **Open Session in View (OSIV)** hoặc tương tự: giữ phiên ORM mở xuyên qua một phần hoặc toàn bộ quá trình xử lý request, để layer trình bày vẫn có thể nạp lazy relation.

Cách làm này có thể giúp tránh lỗi session closed ngắn hạn. Tuy nhiên, nó **không xóa coupling**:

1. View có thể tạo SQL query không được kiểm soát.
2. Thời gian giữ connection/session kéo dài theo việc render và serialize response.
3. N+1 query có thể xuất hiện ở template hoặc serializer.
4. Khi job/background worker, GraphQL resolver hoặc CLI không dùng cùng request lifecycle, lỗi có thể quay lại.
5. Một số transaction đã commit hoặc kết thúc trước lúc view nạp thêm dữ liệu; query muộn có thể quan sát snapshot khác.
6. Test tầng trình bày có thể vô tình phụ thuộc môi trường có OSIV bật.

**Kết luận:** OSIV là một lựa chọn vận hành của một số framework, không thay thế thiết kế boundary rõ. Không cần coi “tắt OSIV” là đích đến độc lập với mọi dự án, nhưng **lõi ứng dụng và Presenter không nên cần OSIV để hoạt động đúng**.

## 5. N+1 query: chi phí ẩn khi duyệt danh sách

Một trang danh sách hiển thị 30 khóa học, mỗi khóa học kèm số bài học. Nếu ORM nạp danh sách Course bằng 1 query và mỗi lần lấy Lessons lại chạy 1 query, tổng cộng có thể là:

\[
Q(N) = 1 + N
\]

Với \(N = 30\), đó là **31 truy vấn** thay vì một số truy vấn nhỏ được chủ động thiết kế.

Ví dụ phản diện:

~~~typescript
// Pseudocode cho ORM có lazy relation.
const courses = await ormCourseRepository.findMany();

const cards = [];
for (const course of courses) {
  const lessons = await course.lessons;
  cards.push({
    id: course.id,
    title: course.title,
    lessonCount: lessons.length
  });
}
~~~

Đây là N+1 ngay cả khi tất cả chạy trong session hợp lệ. Nếu trang có 300 khóa học, độ trễ và tải database có thể tăng mạnh.

**Khắc phục không đồng nghĩa “eager load mọi thứ”.** Một danh sách card chỉ cần count có thể dùng projection SQL aggregate hoặc batch query. Nếu cần cả danh sách Lessons cho 10 khóa học, adapter có thể nạp theo tập ID trong 1–2 query có kế hoạch.

### Dấu hiệu cần theo dõi

- Số query tăng gần tuyến tính với số phần tử hiển thị.
- Log có hàng chục câu SQL giống nhau, chỉ khác course ID.
- Latency tăng khi dữ liệu trang dài hơn, dù payload JSON ít thay đổi.
- Tầng template/serializer có thời gian bất thường hoặc xuất hiện call database.
- Test với một Course luôn pass nhưng môi trường thật chậm khi nhiều Course.

Tối ưu là **giảm truy vấn và giữ kết quả chính xác**, không đơn thuần ép mọi quan hệ sang EAGER.

## 6. Hai nhu cầu dữ liệu khác nhau: Command Aggregate và Read Projection

Để tránh dùng lazy proxy trong lõi, cần phân biệt **lệnh sửa nghiệp vụ** với **đọc cho trình bày**.

| Tác vụ | Cần gì? | Hợp đồng phù hợp |
| --- | --- | --- |
| Công bố Course | Aggregate Course có trạng thái và dữ liệu đủ kiểm tra bất biến | `CourseRepository.findById()` trả Entity đã materialize và version |
| Xem trang Course | ID, tiêu đề, trạng thái, danh sách lesson title/duration | `CourseOverviewReader.getPublished()` trả projection thuần |
| Danh sách Course | Card summary, count, phân trang | `CourseCatalogReader.listPublished()` trả page projection |
| Báo cáo tiến độ | Số liệu tổng hợp từ nhiều Course/Enrollment | Reporting/analytics read port |
| Sửa Lesson trong Course | Aggregate Root hoặc Use Case/port theo quyền sở hữu | Repository tải đơn vị nhất quán |

**Không nên buộc mọi màn hình phải nạp toàn bộ Aggregate.** Cũng không nên đưa một read projection vào Use Case ghi để trực tiếp cập nhật cột, bỏ qua invariant của Entity.

Trong bài này ta minh họa hai đường dữ liệu độc lập nhưng cùng tôn trọng Dependency Rule.

## 7. Ví dụ miền: Course tự bảo vệ việc công bố

Giả sử Course Aggregate quản lý danh sách định danh bài học, và quy tắc công bố là:

- Khóa học ở `DRAFT` mới được công bố.
- Khóa học phải chứa ít nhất một Lesson ID hợp lệ.
- Danh sách Lesson ID không được trùng lặp.
- Sau khi công bố, trạng thái thay đổi thông qua hành vi Entity, không qua một phép `UPDATE status` tùy ý trong Use Case.

~~~typescript
// domain/Course.ts
export type CourseStatus = "DRAFT" | "PUBLISHED";

export type CourseSnapshot = Readonly<{
  id: string;
  ownerId: string;
  title: string;
  status: CourseStatus;
  lessonIds: readonly string[];
}>;

export class Course {
  #status: CourseStatus;
  readonly #lessonIds: readonly string[];

  constructor(
    readonly id: string,
    readonly ownerId: string,
    readonly title: string,
    status: CourseStatus,
    lessonIds: readonly string[]
  ) {
    if (![id, ownerId, title].every(
      value => typeof value === "string" && value.trim().length > 0
    )) {
      throw new Error("INVALID_COURSE_DATA");
    }

    if (status !== "DRAFT" && status !== "PUBLISHED") {
      throw new Error("INVALID_COURSE_STATUS");
    }

    if (lessonIds.some(id =>
        typeof id !== "string" || id.trim().length === 0) ||
        new Set(lessonIds).size !== lessonIds.length) {
      throw new Error("INVALID_LESSON_IDS");
    }

    if (status === "PUBLISHED" && lessonIds.length === 0) {
      throw new Error("PUBLISHED_COURSE_WITHOUT_LESSONS");
    }

    this.#status = status;
    this.#lessonIds = Object.freeze([...lessonIds]);
  }

  publicationReadiness(): "READY" | "NOT_DRAFT" | "NO_LESSONS" {
    if (this.#status !== "DRAFT") return "NOT_DRAFT";
    if (this.#lessonIds.length === 0) return "NO_LESSONS";
    return "READY";
  }

  publish(): void {
    if (this.publicationReadiness() !== "READY") {
      throw new Error("COURSE_NOT_READY");
    }
    this.#status = "PUBLISHED";
  }

  lessonIds(): readonly string[] {
    return this.#lessonIds;
  }

  snapshot(): CourseSnapshot {
    return Object.freeze({
      id: this.id,
      ownerId: this.ownerId,
      title: this.title,
      status: this.#status,
      lessonIds: Object.freeze([...this.#lessonIds])
    });
  }
}
~~~

**Điểm quan trọng:** `lessonIds()` trả về **mảng bất biến đã được nạp**, không phải `Promise<LessonOrmEntity[]>`. Gọi phương thức này không kết nối database và không cần session.

Trong hệ thống thực, nếu bài học là một Aggregate độc lập, Course có thể chỉ giữ tham chiếu hoặc thông tin cần cho invariant. **Không xác định ranh giới Aggregate bằng cách đi theo mọi foreign key.** Ví dụ lựa chọn danh sách ID là một giả định thiết kế để minh họa.

## 8. Repository port trả Aggregate đã sẵn sàng cho Use Case

~~~typescript
// application/ports/CourseRepository.ts
import { Course } from "../../domain/Course";

export type LoadedCourse = Readonly<{
  course: Course;
  version: number;
}>;

export interface CourseRepository {
  findById(courseId: string): Promise<LoadedCourse | null>;

  savePublished(
    course: Course,
    expectedVersion: number
  ): Promise<"SAVED" | "VERSION_CONFLICT">;
}
~~~

Hợp đồng thực sự nằm ở **ý nghĩa**, không chỉ ở TypeScript shape:

- `findById()` phải trả một Course hợp lệ, có đủ dữ liệu thuộc Aggregate để dùng các hành vi công bố.
- Không có collection lazy/persistent proxy được đưa qua boundary.
- Không có session ORM hoặc transaction object cần được caller truyền tiếp.
- `savePublished()` bảo vệ expectedVersion khi ghi, tránh ghi đè snapshot cũ.
- Không tìm thấy trả `null`; lỗi database/invalid persisted row **không** được ngụy trang thành null.

Đây là một cách thiết kế phù hợp cho Use Case ghi. Với read-only dashboard, port này có thể quá nặng; ta sẽ dùng projection ở mục sau.

### Cái bẫy của interface “trả Entity nhưng chứa proxy”

~~~typescript
// PHẢN VÍ DỤ: type nói Course nhưng runtime là ORM object.
async findById(id: string): Promise<Course> {
  return orm.findCourse(id) as unknown as Course;
}
~~~

Ép kiểu không loại proxy, không bảo vệ invariant và không biến một object của ORM thành Domain Entity thực. Repository cần **map, khôi phục và kiểm tra** object thuộc domain bằng factory/constructor.

## 9. Persistence Adapter quản lý session và materialize dữ liệu

Để minh họa không phụ thuộc ORM cụ thể, adapter định nghĩa một interface kỹ thuật **chỉ tồn tại ở persistence layer**.

~~~typescript
// adapters/persistence/DbClient.ts
export interface ReadSession {
  oneOrNone(
    sql: string,
    params: readonly unknown[]
  ): Promise<unknown | null>;

  many(
    sql: string,
    params: readonly unknown[]
  ): Promise<readonly unknown[]>;
}

export interface DbClient {
  // Implementation bảo đảm một read snapshot phù hợp.
  withReadSnapshot<T>(
    work: (session: ReadSession) => Promise<T>
  ): Promise<T>;

  execute(
    sql: string,
    params: readonly unknown[]
  ): Promise<{ affectedRows: number }>;
}
~~~

Tên `ReadSession` ở đây **chỉ thuộc adapter**, không phải port của Use Case. Implementation có thể dùng ORM, SQL driver hoặc query runner trong một read-only transaction.

### Mapper trả dữ liệu miền thuần

~~~typescript
// adapters/persistence/CourseMapper.ts
import { Course, CourseStatus } from "../../domain/Course";

type CourseRow = Readonly<{
  courseId: string;
  ownerId: string;
  title: string;
  status: CourseStatus;
  version: number;
}>;

function record(value: unknown): Record<string, unknown> {
  if (value === null || typeof value !== "object" ||
      Array.isArray(value)) {
    throw new Error("INVALID_PERSISTED_ROW");
  }
  return value as Record<string, unknown>;
}

export function parseCourseRow(raw: unknown): CourseRow {
  const row = record(raw);

  const status =
    row.publication_state === "draft" ? "DRAFT" :
    row.publication_state === "published" ? "PUBLISHED" :
    null;

  if (typeof row.course_id !== "string" ||
      typeof row.owner_id !== "string" ||
      typeof row.title !== "string" ||
      status === null ||
      typeof row.version !== "number" ||
      !Number.isSafeInteger(row.version) ||
      row.version < 0) {
    throw new Error("INVALID_PERSISTED_COURSE");
  }

  return {
    courseId: row.course_id,
    ownerId: row.owner_id,
    title: row.title,
    status,
    version: row.version
  };
}

export function parseLessonIds(
  rawRows: readonly unknown[]
): readonly string[] {
  return Object.freeze(rawRows.map(raw => {
    const row = record(raw);
    if (typeof row.lesson_id !== "string" ||
        row.lesson_id.trim().length === 0) {
      throw new Error("INVALID_PERSISTED_LESSON");
    }
    return row.lesson_id;
  }));
}

export function hydrateCourse(
  row: CourseRow,
  lessonIds: readonly string[]
): Course {
  return new Course(
    row.courseId,
    row.ownerId,
    row.title,
    row.status,
    lessonIds
  );
}
~~~

Mapper không trả `CourseOrmEntity`, `PersistentCollection`, lazy proxy hoặc function giữ session. Nó tạo **một instance Course thật** và để constructor bảo vệ các bất biến.

Việc parse từ `unknown` quan trọng: dùng generic `query<CourseRow>()` trong ORM/SQL helper **không** tự xác minh dữ liệu runtime. Với legacy schema, dữ liệu sai, enum mới và trường null ngoài dự kiến, mapper cần phát hiện thay vì ép kiểu rồi đưa vào lõi.

## 10. Repository nạp quan hệ trước khi đóng session

~~~typescript
// adapters/persistence/SqlCourseRepository.ts
import {
  CourseRepository,
  LoadedCourse
} from "../../application/ports/CourseRepository";
import { Course } from "../../domain/Course";
import { DbClient } from "./DbClient";
import {
  hydrateCourse,
  parseCourseRow,
  parseLessonIds
} from "./CourseMapper";

export class SqlCourseRepository implements CourseRepository {
  constructor(private readonly db: DbClient) {}

  async findById(courseId: string): Promise<LoadedCourse | null> {
    return this.db.withReadSnapshot(async session => {
      const rawCourse = await session.oneOrNone(
        "SELECT course_id, owner_id, title, " +
        "publication_state, version " +
        "FROM courses WHERE course_id = $1",
        [courseId]
      );
      if (rawCourse === null) return null;

      const row = parseCourseRow(rawCourse);

      // Cố ý nạp dữ liệu cần cho invariant trong adapter.
      const rawLessons = await session.many(
        "SELECT lesson_id " +
        "FROM course_lessons " +
        "WHERE course_id = $1 ORDER BY position, lesson_id",
        [courseId]
      );

      const lessonIds = parseLessonIds(rawLessons);
      const course = hydrateCourse(row, lessonIds);

      // Sau return, phiên ORM/SQL được adapter đóng.
      return { course, version: row.version };
    });
  }

  async savePublished(
    course: Course,
    expectedVersion: number
  ): Promise<"SAVED" | "VERSION_CONFLICT"> {
    const state = course.snapshot();
    if (state.status !== "PUBLISHED") {
      throw new Error("COURSE_NOT_PUBLISHED");
    }

    const outcome = await this.db.execute(
      "UPDATE courses SET publication_state = 'published', " +
      "version = version + 1 " +
      "WHERE course_id = $1 AND version = $2 " +
      "AND publication_state = 'draft'",
      [state.id, expectedVersion]
    );

    return outcome.affectedRows === 1
      ? "SAVED"
      : "VERSION_CONFLICT";
  }
}
~~~

**Ranh giới cốt lõi:** cả Course row và Lesson IDs được nạp **bên trong** `withReadSnapshot()`. Sau khi `findById()` hoàn tất, Use Case nhận Domain Course có đủ dữ liệu cho hành vi `publish()`, không phải một object hứa sẽ truy vấn sau.

Trong ví dụ, `withReadSnapshot()` là một **hợp đồng kỹ thuật của adapter**; implementation phải bảo đảm cách đọc Course và Lessons nhất quán theo yêu cầu nghiệp vụ. Chỉ dùng chung connection nhưng không kiểm soát isolation **không tự đảm bảo** cùng một snapshot. Tùy database, có thể dùng repeatable-read snapshot, một query được materialize hoàn chỉnh hoặc lock/version check phù hợp.

### Lưu ý quan trọng về tính nhất quán

Nếu sau khi đọc, người khác thêm Lesson hoặc đổi trạng thái, phiên bản đã tải có thể cũ. `savePublished()` chỉ an toàn với assumption **mọi thay đổi có thể ảnh hưởng invariant của Course phải tăng cùng version**. Nếu phần ghi Lesson xảy ra ở bảng khác mà không tăng version Course, optimistic version check có thể không phát hiện thay đổi quan trọng.

Đây không phải lỗi của lazy/eager loading; nó là yêu cầu thiết kế **Aggregate consistency**. Cần gắn việc sửa tập Lesson với version/transaction của Aggregate hoặc một cơ chế tương đương.

### Không lặp lại toàn bộ dữ liệu khi chỉ cần một quyết định

Nếu invariant công bố chỉ cần “có ít nhất một Lesson”, có thể thiết kế một snapshot nhỏ hoặc trường `lessonCount` được duy trì nhất quán, thay vì tải hàng nghìn Lesson ID. Lựa chọn phụ thuộc vào định nghĩa Aggregate và hành vi khác mà Course cần. Không nên dùng `findById()` trả Aggregate thiếu dữ liệu rồi hy vọng getter lazy nạp nốt.

## 11. Use Case không biết transaction hay lazy relation

~~~typescript
// application/PublishCourse.ts
import {
  CourseRepository
} from "./ports/CourseRepository";

export type PublishCourseResult =
  | Readonly<{ kind: "PUBLISHED"; courseId: string }>
  | Readonly<{
      kind: "REJECTED";
      reason:
        | "INVALID_INPUT"
        | "NOT_FOUND_OR_FORBIDDEN"
        | "ALREADY_PUBLISHED"
        | "NO_LESSONS"
        | "VERSION_CONFLICT";
    }>;

export class PublishCourse {
  constructor(private readonly courses: CourseRepository) {}

  async execute(input: Readonly<{
    courseId: string;
    actorId: string;
  }>): Promise<PublishCourseResult> {
    if (!input.courseId.trim() || !input.actorId.trim()) {
      return { kind: "REJECTED", reason: "INVALID_INPUT" };
    }

    const loaded = await this.courses.findById(input.courseId);
    if (!loaded ||
        loaded.course.snapshot().ownerId !== input.actorId) {
      // Ví dụ che việc tài nguyên của người khác có tồn tại.
      return {
        kind: "REJECTED",
        reason: "NOT_FOUND_OR_FORBIDDEN"
      };
    }

    const readiness = loaded.course.publicationReadiness();
    if (readiness === "NOT_DRAFT") {
      return { kind: "REJECTED", reason: "ALREADY_PUBLISHED" };
    }
    if (readiness === "NO_LESSONS") {
      return { kind: "REJECTED", reason: "NO_LESSONS" };
    }

    loaded.course.publish();

    const save = await this.courses.savePublished(
      loaded.course,
      loaded.version
    );

    if (save === "VERSION_CONFLICT") {
      return { kind: "REJECTED", reason: "VERSION_CONFLICT" };
    }

    return { kind: "PUBLISHED", courseId: loaded.course.id };
  }
}
~~~

Use Case không gọi `session.initialize()`, `orm.loadRelation()`, `entityManager.refresh()` hoặc `transaction.commit()`. Nó chỉ sử dụng Repository contract, Domain Entity và application result.

**Điểm cần cải tiến trong production:** ví dụ này tải Course theo ID rồi mới kiểm tra owner. Nếu dữ liệu cần bảo vệ nghiêm ngặt trước cả bước load, có thể định nghĩa port `findOwnedById(courseId, actorId)` để adapter áp dụng scope ngay trong query. Các chính sách phân quyền khác (admin/editor) vẫn thuộc Application/Domain, không giao toàn bộ cho ORM.

Khi version conflict, object Course trong bộ nhớ đã chuyển sang PUBLISHED nhưng **không chứng minh database đã lưu**. Không sử dụng lại object này như bản đã commit; hãy đọc Aggregate mới trước khi quyết định bước tiếp theo.

## 12. Đường đọc riêng: trả projection thay vì ORM Entity

Trang chi tiết khóa học công khai có thể cần:

- Mã khóa học, tiêu đề.
- Danh sách tiêu đề bài học và thời lượng.
- Tổng số bài học, tổng thời lượng.
- Trạng thái được phép hiển thị.

Không cần nạp Domain Course Aggregate rồi cho Presenter duyệt lazy relation. Một **query port** trả read model thuần sẽ phù hợp hơn.

~~~typescript
// application/queries/CourseOverviewReader.ts
export type LessonSummary = Readonly<{
  lessonId: string;
  title: string;
  durationSeconds: number;
}>;

export type CourseOverview = Readonly<{
  courseId: string;
  title: string;
  lessons: ReadonlyArray<LessonSummary>;
}>;

export interface CourseOverviewReader {
  getPublished(
    courseId: string
  ): Promise<CourseOverview | null>;
}
~~~

`CourseOverview` là **application read model**; nó không có các hành vi `publish()`, `enroll()` hay collection lazy. Một screen khác có thể cần projection khác.

**Lưu ý bảo mật:** port tên `getPublished()` nêu điều kiện chỉ trả khóa học đã công bố. Nếu thông tin còn phụ thuộc quyền của actor, input/port phải có ngữ cảnh đã xác thực và điều kiện truy cập tương ứng.

## 13. Read Adapter dùng một truy vấn có kế hoạch rõ

Ta có thể lấy Course cùng danh sách Lessons bằng một câu query có `LEFT JOIN`; adapter ghép các dòng kết quả thành projection.

~~~typescript
// adapters/persistence/SqlCourseOverviewReader.ts
import {
  CourseOverview,
  CourseOverviewReader,
  LessonSummary
} from "../../application/queries/CourseOverviewReader";
import { DbClient } from "./DbClient";

type OverviewRow = Readonly<{
  courseId: string;
  courseTitle: string;
  lessonId: string | null;
  lessonTitle: string | null;
  durationSeconds: number | null;
}>;

function toOverviewRow(raw: unknown): OverviewRow {
  if (raw === null || typeof raw !== "object" ||
      Array.isArray(raw)) {
    throw new Error("INVALID_COURSE_OVERVIEW_ROW");
  }

  const row = raw as Record<string, unknown>;
  const hasLesson = row.lesson_id !== null;

  if (typeof row.course_id !== "string" ||
      typeof row.course_title !== "string" ||
      (hasLesson && (
        typeof row.lesson_id !== "string" ||
        typeof row.lesson_title !== "string" ||
        typeof row.duration_seconds !== "number" ||
        !Number.isSafeInteger(row.duration_seconds) ||
        row.duration_seconds < 0
      )) ||
      (!hasLesson && (
        row.lesson_title !== null ||
        row.duration_seconds !== null
      ))) {
    throw new Error("INVALID_COURSE_OVERVIEW_ROW");
  }

  return {
    courseId: row.course_id,
    courseTitle: row.course_title,
    lessonId: hasLesson ? row.lesson_id as string : null,
    lessonTitle: hasLesson ? row.lesson_title as string : null,
    durationSeconds:
      hasLesson ? row.duration_seconds as number : null
  };
}

export class SqlCourseOverviewReader implements CourseOverviewReader {
  constructor(private readonly db: DbClient) {}

  async getPublished(
    courseId: string
  ): Promise<CourseOverview | null> {
    return this.db.withReadSnapshot(async session => {
      const raw = await session.many(
        "SELECT c.course_id, c.title AS course_title, " +
        "l.lesson_id, l.title AS lesson_title, " +
        "l.duration_seconds " +
        "FROM courses c " +
        "LEFT JOIN course_lessons l ON l.course_id = c.course_id " +
        "WHERE c.course_id = $1 " +
        "AND c.publication_state = 'published' " +
        "ORDER BY l.position, l.lesson_id",
        [courseId]
      );

      const rows = raw.map(toOverviewRow);
      if (rows.length === 0) return null;

      const first = rows[0];
      const lessons: LessonSummary[] = rows.flatMap(row => {
        if (row.courseId !== first.courseId ||
            row.courseTitle !== first.courseTitle) {
          throw new Error("INCONSISTENT_COURSE_PROJECTION");
        }

        if (row.lessonId === null) return [];
        return [{
          lessonId: row.lessonId,
          title: row.lessonTitle as string,
          durationSeconds: row.durationSeconds as number
        }];
      });

      return Object.freeze({
        courseId: first.courseId,
        title: first.courseTitle,
        lessons: Object.freeze(lessons.map(
          item => Object.freeze(item)
        ))
      });
    });
  }
}
~~~

Lúc `getPublished()` trả về, mọi `LessonSummary` đều đã tồn tại trong mảng thuần; **không có lời hứa sẽ truy vấn thêm khi Presenter duyệt danh sách**.

**Giả định schema minh họa:** `course_lessons` có `lesson_id, title, duration_seconds, position`; truy vấn trả đúng các alias như code. Với Course đã công bố không có Lesson (nếu dữ liệu legacy sai), `LEFT JOIN` tạo một dòng có lesson fields null, kết quả projection có mảng rỗng. Có thể biến trường hợp này thành lỗi dữ liệu nếu invariant miền bắt buộc có ít nhất một Lesson; read projection không nên tự che giấu lỗi dữ liệu quan trọng.

### Khi JOIN không phải giải pháp tối ưu

Một query `LEFT JOIN` là ví dụ dễ hiểu, nhưng không luôn là lựa chọn tốt nhất:

- Course có nhiều quan hệ 1–N và join đồng thời có thể tạo **Cartesian explosion** (nhân số dòng).
- Phân trang Course trên kết quả join có thể làm thiếu bài học hoặc trùng Course nếu cắt dòng trước khi group.
- Có thể cần **hai query có kế hoạch**: lấy Course IDs của một trang, rồi batch load Lesson bằng `WHERE course_id IN (...)`.
- Có thể dùng aggregate SQL, read model được lưu sẵn hoặc materialized view khi đó là nhu cầu thực tế.

**Tiêu chí là số query có giới hạn và dữ liệu đúng**, không nhất thiết “một truy vấn bằng mọi giá”.

## 14. Use Case đọc projection và Presenter render dữ liệu thuần

~~~typescript
// application/GetCourseOverview.ts
import {
  CourseOverview,
  CourseOverviewReader
} from "./queries/CourseOverviewReader";

export type GetCourseOverviewResult =
  | Readonly<{ kind: "FOUND"; output: CourseOverview }>
  | Readonly<{ kind: "NOT_FOUND" }>
  | Readonly<{ kind: "INVALID_INPUT" }>;

export class GetCourseOverview {
  constructor(private readonly reader: CourseOverviewReader) {}

  async execute(
    input: Readonly<{ courseId: string }>
  ): Promise<GetCourseOverviewResult> {
    if (!input.courseId.trim()) {
      return { kind: "INVALID_INPUT" };
    }

    const overview = await this.reader.getPublished(input.courseId);
    return overview
      ? { kind: "FOUND", output: overview }
      : { kind: "NOT_FOUND" };
  }
}
~~~

Presenter chỉ chuyển dữ liệu đã có sang View Model:

~~~typescript
// adapters/web/CourseOverviewPresenter.ts
import {
  CourseOverview
} from "../../application/queries/CourseOverviewReader";

export type CourseOverviewViewModel = Readonly<{
  heading: string;
  lessonCountText: string;
  totalDurationText: string;
  lessons: ReadonlyArray<Readonly<{
    id: string;
    title: string;
    durationText: string;
  }>>;
}>;

function minutesText(seconds: number): string {
  return Math.ceil(seconds / 60) + " phút";
}

export function presentCourseOverview(
  output: CourseOverview
): CourseOverviewViewModel {
  const totalSeconds = output.lessons.reduce(
    (sum, lesson) => sum + lesson.durationSeconds,
    0
  );

  return {
    heading: output.title,
    lessonCountText: output.lessons.length + " bài học",
    totalDurationText: minutesText(totalSeconds),
    lessons: output.lessons.map(lesson => ({
      id: lesson.lessonId,
      title: lesson.title,
      durationText: minutesText(lesson.durationSeconds)
    }))
  };
}
~~~

Ở đây:

- Use Case không import HTTP, UI framework hoặc SQL.
- Presenter không import ORM, không gọi `await lesson.load()`, không cần transaction.
- View Model chứa các chuỗi và số dùng để hiển thị; Domain không biết “phút” hoặc locale.
- Công thức làm tròn ở ví dụ là quy ước hiển thị. Nếu sản phẩm cần hiển thị giờ/phút hoặc ngôn ngữ khác, Presenter thay đổi mà không cần sửa Repository hoặc Domain.

**Không nên dùng View Model để quyết định nghiệp vụ** như cấp chứng chỉ hoặc tính học phí. Đó là dữ liệu trình bày, không phải Aggregate.

## 15. Session lifetime thuộc adapter, không được truyền qua port

Có ba cách thiết kế hay gặp:

| Thiết kế | Kết quả | Đánh giá |
| --- | --- | --- |
| Repository trả ORM proxy và giữ session mở đến Presenter | Quan hệ có thể lazy load khi render | Rò trách nhiệm, query ẩn, N+1 |
| Repository trả ORM proxy nhưng session đóng | Dễ lỗi khi truy cập quan hệ chưa tải | Thiếu dữ liệu khi rời boundary |
| Repository/Reader nạp đủ dữ liệu cần, map sang Entity/DTO thuần, đóng session | Lõi và Presenter không cần ORM | **Mặc định nên ưu tiên** |

**Không truyền Session vào Use Case:**

~~~typescript
// PHẢN VÍ DỤ
interface CourseRepository {
  findById(
    id: string,
    session: HibernateSession
  ): Promise<CourseOrmEntity>;
}
~~~

**Cũng không để Domain Entity tự giữ loader callback:**

~~~typescript
// PHẢN VÍ DỤ
class Course {
  constructor(
    readonly id: string,
    private readonly loadLessons: () => Promise<LessonOrmEntity[]>
  ) {}

  async lessons() {
    return this.loadLessons(); // Domain giờ biết I/O và ORM row.
  }
}
~~~

Một Domain Entity có thể có hành vi bất đồng bộ trong các mô hình khác, nhưng **phụ thuộc vào loader ORM/SQL để duy trì invariant của chính nó** là dấu hiệu ranh giới không rõ.

### Có được dùng closure lazy thuần không?

Một hàm thunk để tính toán thuần trên dữ liệu đã có không tương đương với ORM lazy loading. Nếu nó không tạo I/O, không yêu cầu session và không làm vỡ invariant, đó là chuyện khác. Vấn đề ở đây là **I/O và trạng thái persistence ngầm** đã bị đưa vào Domain/Presenter.

## 16. Dữ liệu cần dùng phải được xác định trước ranh giới truy vấn

Không nên “đẩy toàn bộ object graph” vào memory để giải quyết mọi lỗi lazy loading. Thay vào đó, hãy xác định trước **mỗi Use Case thật sự cần gì**.

Ví dụ:

| Use Case | Dữ liệu tối thiểu | Cách nạp phù hợp |
| --- | --- | --- |
| `PublishCourse` | Course status, owner, Lesson membership hoặc count, version | Aggregate snapshot |
| `GetCourseOverview` | Title, Lesson title/duration | Read projection |
| `ListPublishedCourses` | ID, title, summary, lessonCount, cursor | Batched/card projection |
| `CalculateEnrollmentEligibility` | Course requirements và snapshot học viên | Đọc các Aggregate/snapshot theo policy |
| `ExportCourseSyllabus` | Course, thứ tự Lesson, nội dung được phép xuất | Export read port có streaming/batching nếu lớn |

**Thiết kế port theo nhu cầu**, thay vì thêm parameter `include: string[]` vào mọi Repository. Nếu Application phải biết tên quan hệ ORM, ranh giới kỹ thuật vẫn bị lộ.

Ví dụ port không nên dùng:

~~~typescript
// PHẢN VÍ DỤ
interface CourseRepository {
  findById(
    courseId: string,
    include: string[],
    session: unknown
  ): Promise<unknown>;
}
~~~

Tên quan hệ, session và object không định kiểu khiến Use Case vừa phụ thuộc ORM vừa khó kiểm thử.

Tốt hơn là một port có ngữ nghĩa:

~~~typescript
interface CoursePublicationReader {
  getPublicationSnapshot(
    courseId: string
  ): Promise<PublicationSnapshot | null>;
}
~~~

hoặc Repository Aggregate hoàn chỉnh nếu phạm vi và chi phí hợp lý. **Không cần tạo port mới cho mỗi lần đổi SQL**, nhưng cần bảo đảm port thực sự phản ánh năng lực của phía sử dụng.

## 17. Loading strategy: một quyết định có chủ đích ở persistence adapter

Có nhiều cách nạp dữ liệu mà không để proxy thoát ra ngoài:

### 17.1. Eager fetch theo yêu cầu

Adapter biết cần Lessons cho một Use Case và cấu hình ORM fetch/join thích hợp. Khi mapper chạy, nó duyệt toàn bộ dữ liệu cần thiết **trong phiên**, rồi tạo Domain Entity hoặc DTO thuần.

### 17.2. Explicit load trong cùng ranh giới

Adapter đọc Course, sau đó đọc Lesson bằng một câu SQL rõ ràng, rồi map. Mã `SqlCourseRepository.findById()` ở mục 10 minh họa lựa chọn này.

### 17.3. Batch load cho nhiều Course

Adapter lấy danh sách Course trước, sau đó query Lesson của tất cả Course IDs:

~~~sql
SELECT course_id, lesson_id, title, position
FROM course_lessons
WHERE course_id IN (:courseIds)
ORDER BY course_id, position, lesson_id;
~~~

Adapter group các dòng vào một cấu trúc map theo Course ID. Cách này có thể giảm từ `1+N` query xuống một số query giới hạn, nhưng phải quản lý giới hạn số tham số/batch size theo database.

### 17.4. Projection SQL cho màn hình

Query trả đúng field đã được Use Case yêu cầu; không khôi phục toàn bộ Aggregate, không mang lazy collection.

### 17.5. Truy vấn tổng hợp thay vì tải collection

Nếu chỉ cần số bài học, có thể dùng `COUNT(*)` hoặc read model cập nhật nhất quán:

~~~sql
SELECT c.course_id, c.title, COUNT(l.lesson_id) AS lesson_count
FROM courses c
LEFT JOIN course_lessons l ON l.course_id = c.course_id
WHERE c.publication_state = 'published'
GROUP BY c.course_id, c.title;
~~~

Chọn chiến lược dựa trên kích thước dữ liệu, query plan, isolation và yêu cầu nhất quán; **không phải cứ EAGER là tốt hơn LAZY**.

## 18. Cạm bẫy khi eager load: quá nhiều dữ liệu và nhân dòng

“Bật eager cho mọi relation” có thể tạo vấn đề mới:

- Một Course có 100 Lessons, mỗi Lesson có 20 Resources và mỗi Resource có 30 Events: join sâu có thể nhân số dòng rất lớn.
- ORM materialization phải deduplicate hàng nghìn dòng thành object graph.
- Serialization vô tình trả dữ liệu không cần hoặc nhạy cảm.
- Phân trang dùng `LIMIT/OFFSET` trên joined rows có thể cắt mất Lesson của Course hoặc gây trùng Course.
- Read transaction hoặc connection giữ lâu hơn cần thiết.

### Quy trình chọn fetch plan

1. Xác định đúng **dữ liệu mà Use Case sử dụng**.
2. Xác định đó là Aggregate để giữ invariant hay projection chỉ đọc.
3. Chọn một hoặc vài query có kế hoạch rõ, cân nhắc batch.
4. Materialize rồi loại ORM object/proxy trước khi trả.
5. Đo **query count, độ trễ, số dòng đọc, memory** bằng dữ liệu có độ lớn thực tế.
6. Kiểm thử khi session đã đóng.
7. Với trang phân trang, **phân trang Course IDs trước**, sau đó batch nạp quan hệ cần thiết cho đúng trang.

Không đo performance bằng số query duy nhất. Một query khổng lồ trả 100.000 dòng đôi khi tệ hơn ba query nhỏ có index phù hợp.

## 19. Kết hợp read snapshot, transaction và optimistic concurrency

Lazy loading và session lifetime là vấn đề kiến trúc/hiệu năng; song khi tách các lần đọc, cần bảo đảm kết quả phù hợp yêu cầu nhất quán.

Ví dụ hai query:

~~~text
T1: đọc Course (version=7, status=DRAFT)
T2: người khác thêm/xóa Lesson và tăng version lên 8
T3: đọc Lesson IDs (tập mới)
T4: tạo Course gắn status cũ + Lesson mới
~~~

Nếu không có snapshot isolation hoặc kiểm tra version phù hợp, Aggregate có thể được khôi phục từ **hai thời điểm khác nhau**. Ngay cả khi không có lazy proxy, dữ liệu vẫn có thể sai.

Các cách xử lý tùy yêu cầu:

- Nạp bằng một query có snapshot nhất quán trong database.
- Dùng read-only transaction với isolation thích hợp; tên cấp độ isolation và bảo đảm thực tế phụ thuộc DB.
- Đọc version trước/sau và retry có giới hạn nếu phát hiện thay đổi; cách này cần thiết kế để tránh race và không tự động đủ cho mọi trường hợp.
- Khi ghi, áp dụng expectedVersion/optimistic concurrency để tránh cập nhật dựa trên snapshot cũ.
- Với nhiều Aggregate, xác định invariant nào phải nhất quán mạnh và invariant nào chấp nhận eventual consistency.

**Không** coi “dùng chung connection” là bảo đảm cùng snapshot. Cũng không giữ transaction qua thời gian người dùng đang xem UI chỉ vì Presenter muốn lazy load.

### Thao tác ghi và outbox

Nếu công bố Course phải phát một sự kiện `CoursePublished`, adapter có thể dùng **transactional outbox** để ghi trạng thái và sự kiện trong một transaction. Presenter không cần biết transaction đó. Một Repository port đơn giản có thể phát triển thành port commit nghiệp vụ có bảo đảm, nhưng không đưa `Prisma.TransactionClient` vào Application.

## 20. Cache và serialization cũng có thể đưa proxy lọt ra ngoài

ORM proxy có thể không chỉ xuất hiện trong Presenter:

- Serialize object ORM trực tiếp sang JSON.
- Đưa ORM entity vào cache phân tán hoặc session web.
- Đặt ORM model trong message event.
- Truyền object ORM cho background job sau request.
- Gửi object tới worker/thread khác.
- Lưu một entity qua nhiều transaction dài hạn.

Các tình huống này có thể gặp lỗi lazy initialization, dữ liệu stale, field bị bỏ qua, vòng tham chiếu hoặc serialization vô tình kích hoạt I/O.

**Nguyên tắc an toàn:** ở boundary, chuyển object sang dữ liệu **thuần, tường minh, có quyền sở hữu và version hợp đồng rõ**.

Ví dụ message payload:

~~~typescript
type CoursePublishedEvent = Readonly<{
  eventId: string;
  courseId: string;
  occurredAtEpochMs: number;
}>;

// Không gửi nguyên CourseOrmEntity hoặc lazy relation vào event.
~~~

Cần suy nghĩ riêng về khả năng dữ liệu trong cache bị cũ; việc đã detach ORM entity không tự tạo cache invalidation hoặc consistency. Các adapter chịu trách nhiệm về cơ chế lưu trữ và version thích hợp.

## 21. Kiểm thử không phụ thuộc session bằng fake Repository

### 21.1. Use Case vẫn hoạt động với một Domain Entity thuần

~~~typescript
// tests/PublishCourse.test.ts
import test from "node:test";
import assert from "node:assert/strict";
import { Course } from "../domain/Course";
import { PublishCourse } from "../application/PublishCourse";
import {
  CourseRepository
} from "../application/ports/CourseRepository";

test("Use Case công bố Course không cần session ORM", async () => {
  const course = new Course(
    "course-1", "owner-1", "Clean Architecture",
    "DRAFT", ["lesson-1"]
  );

  const calls: string[] = [];
  const repository: CourseRepository = {
    findById: async () => {
      calls.push("find");
      return { course, version: 5 };
    },
    savePublished: async () => {
      calls.push("save");
      return "SAVED";
    }
  };

  const result = await new PublishCourse(repository).execute({
    courseId: "course-1",
    actorId: "owner-1"
  });

  assert.deepEqual(result, {
    kind: "PUBLISHED",
    courseId: "course-1"
  });
  assert.deepEqual(calls, ["find", "save"]);
  assert.deepEqual(course.lessonIds(), ["lesson-1"]);
});
~~~

Test này chứng minh Use Case chỉ cần port và Domain Entity. Nó **không** chứng minh adapter thật đã detach proxy đúng cách; đó là trách nhiệm của adapter test.

### 21.2. Từ chối sớm khi Aggregate không đủ dữ liệu

~~~typescript
test("Course rỗng không yêu cầu save", async () => {
  const course = new Course(
    "course-1", "owner-1", "Clean Architecture",
    "DRAFT", []
  );

  let writes = 0;
  const repository: CourseRepository = {
    findById: async () => ({ course, version: 5 }),
    savePublished: async () => {
      writes++;
      return "SAVED";
    }
  };

  const result = await new PublishCourse(repository).execute({
    courseId: "course-1",
    actorId: "owner-1"
  });

  assert.deepEqual(result, {
    kind: "REJECTED",
    reason: "NO_LESSONS"
  });
  assert.equal(writes, 0);
});
~~~

Nếu Repository trả Course thiếu dữ liệu rồi âm thầm lazy load khi gọi `publicationReadiness()`, test với fake thuần có thể không phát hiện bug adapter. Do đó cần test tiếp theo ở integration boundary.

## 22. Kiểm thử adapter: đóng session rồi mới dùng kết quả

Mục tiêu quan trọng: **khi lời gọi repository kết thúc, không còn query ngầm nào cần được thực hiện để dùng Entity đã trả về**.

### Fake session kiểm tra materialization

~~~typescript
// tests/SqlCourseRepository.test.ts (minh họa)
import test from "node:test";
import assert from "node:assert/strict";
import { DbClient } from "../adapters/persistence/DbClient";
import {
  SqlCourseRepository
} from "../adapters/persistence/SqlCourseRepository";

test("Repository materialize Lesson IDs trước khi đóng session", async () => {
  let sessionOpen = false;
  let queries = 0;

  const db: DbClient = {
    withReadSnapshot: async work => {
      sessionOpen = true;
      try {
        return await work({
          oneOrNone: async () => {
            assert.equal(sessionOpen, true);
            queries++;
            return {
              course_id: "course-1",
              owner_id: "owner-1",
              title: "Clean Architecture",
              publication_state: "draft",
              version: 5
            };
          },
          many: async () => {
            assert.equal(sessionOpen, true);
            queries++;
            return [{ lesson_id: "lesson-1" }];
          }
        });
      } finally {
        sessionOpen = false;
      }
    },
    execute: async () => ({ affectedRows: 1 })
  };

  const repository = new SqlCourseRepository(db);
  const loaded = await repository.findById("course-1");

  assert.ok(loaded);
  assert.equal(sessionOpen, false);
  assert.equal(queries, 2);

  // Những lời gọi này không cần DB/session.
  assert.equal(loaded.course.publicationReadiness(), "READY");
  assert.deepEqual(loaded.course.lessonIds(), ["lesson-1"]);
  assert.equal(queries, 2);
});
~~~

Đây là test giúp xác nhận **thiết kế adapter trong ví dụ**: hai query xảy ra trước khi `findById()` trả về, sau đó chỉ có object miền thuần.

Nó chưa thay thế được **integration test với ORM thật** vì fake không mô phỏng đầy đủ proxy/identity map/lazy relation. Với ORM có lazy loading, hãy thêm test tạo dữ liệu, gọi repository thật, đóng session/request scope rồi truy cập tất cả hành vi cần thiết của Entity.

### Test lỗi persisted data

~~~typescript
test("Repository không chuyển row sai trạng thái thành Course", async () => {
  const db: DbClient = {
    withReadSnapshot: async work => work({
      oneOrNone: async () => ({
        course_id: "course-1",
        owner_id: "owner-1",
        title: "Clean Architecture",
        publication_state: "unknown",
        version: 5
      }),
      many: async () => [{ lesson_id: "lesson-1" }]
    }),
    execute: async () => ({ affectedRows: 1 })
  };

  await assert.rejects(
    () => new SqlCourseRepository(db).findById("course-1"),
    /INVALID_PERSISTED_COURSE/
  );
});
~~~

Một row invalid là **lỗi persistence contract/data integrity**, không phải Course không tồn tại. Không nên swallow exception rồi trả null.

## 23. Kiểm thử Presenter không có đường dẫn đến ORM

~~~typescript
// tests/CourseOverviewPresenter.test.ts
import test from "node:test";
import assert from "node:assert/strict";
import {
  presentCourseOverview
} from "../adapters/web/CourseOverviewPresenter";

test("Presenter chỉ xử lý projection thuần", () => {
  const view = presentCourseOverview({
    courseId: "course-1",
    title: "Clean Architecture",
    lessons: [
      {
        lessonId: "lesson-1",
        title: "Dependency Rule",
        durationSeconds: 90
      },
      {
        lessonId: "lesson-2",
        title: "Use Case",
        durationSeconds: 150
      }
    ]
  });

  assert.equal(view.heading, "Clean Architecture");
  assert.equal(view.lessonCountText, "2 bài học");
  assert.equal(view.totalDurationText, "4 phút");
  assert.deepEqual(
    view.lessons.map(item => item.durationText),
    ["2 phút", "3 phút"]
  );
});
~~~

Không cần mock database, session hoặc ORM entity. Presenter chỉ biết DTO do Application công bố và cách chuyển nó thành View Model.

**Cẩn thận với thời lượng:** từng Lesson hiển thị làm tròn 90 giây thành 2 phút, 150 giây thành 3 phút; tổng 240 giây hiển thị 4 phút. Tổng hiển thị có thể khác tổng các dòng đã làm tròn. Đây là quy tắc presentation cần được ghi rõ, không phải lỗi database.

## 24. Integration test: phát hiện N+1, session leak và fetch plan sai

Kiểm thử đơn vị là cần thiết nhưng chưa đủ. Với ORM/DB thật, cần thử các trường hợp:

| Tình huống | Điều cần xác minh |
| --- | --- |
| **Session đã đóng** | Không có lazy loading exception khi dùng Domain Entity/DTO trả từ port |
| **Nhiều Course** | Query count không tăng thành 1+N khi render 10/50/100 Course |
| **Course không có Lesson** | DTO có mảng rỗng hoặc lỗi invariant đúng contract |
| **Course có nhiều Lesson** | Không bị trùng, thiếu hoặc sai thứ tự do join |
| **Pagination** | Không cắt mất Lessons hoặc lặp Course vì LIMIT trên joined rows |
| **Concurrent update** | Read snapshot và expectedVersion xử lý nhất quán |
| **Row dữ liệu sai** | Mapper từ chối, không đưa proxy/dữ liệu sai vào Domain |
| **Lazy property ở serializer** | Serialization không sinh SQL ngoài adapter |
| **Loading quá mức** | Không đọc thừa quan hệ/field lớn không cần thiết |
| **Transaction/connection scope** | Không giữ session mở ngoài ranh giới dự kiến |

### Đếm truy vấn một cách có chủ đích

Có thể bật query logging/instrumentation tại adapter trong integration test. So sánh số query cho N=1 và N=20 đối với cùng loại dữ liệu:

~~~text
Tình trạng N+1 minh họa:
  N=1  -> 2 queries
  N=20 -> 21 queries

Truy vấn có batch/materialization:
  N=1  -> 2 queries
  N=20 -> 2–4 queries tùy batch/pagination strategy
~~~

Đừng cố định một con số query làm tiêu chuẩn tuyệt đối cho mọi driver, cache hoặc cấu hình. Test nên bảo vệ **độ tăng có giới hạn, loại query không xuất hiện ngoài adapter và độ đúng của dữ liệu**.

Một test concurrency với database thực cần tạo tranh chấp có kiểm soát (barrier, hai transaction) thay vì chỉ dùng `sleep()` và hy vọng có race.

## 25. Các sai lầm phổ biến và cách khắc phục

| Dấu hiệu | Vì sao nguy hiểm | Cách sửa |
| --- | --- | --- |
| Domain Entity extends ORM entity | Domain gắn vào lifecycle/annotation/proxy | Tách Domain Entity, mapper ở adapter |
| Repository trả `CourseOrmEntity` giả làm `Course` | Invariant và type bị đánh lừa; lazy session leak | Materialize Domain Entity thật trước return |
| Presenter gọi `await course.lessons` | SQL có thể chạy khi render, lỗi session closed | Trả Use Case Output / View Model từ projection thuần |
| OSIV được dùng để che mọi lỗi lazy loading | Che coupling, N+1, connection giữ lâu | Thiết kế fetch plan và mapping tại adapter |
| EAGER cho mọi relation | Tải dư, join explosion, pagination sai | Nạp theo nhu cầu, query projection/batch |
| Mỗi item tự lazy load collection | N+1 | Batch fetch, aggregate/query port |
| Use Case gọi ORM `initialize()` | Phụ thuộc công nghệ, sai boundary | Adapter nạp quan hệ trước return |
| Trả DTO chứa function `loadLessons()` | DTO vẫn giữ loader I/O ẩn | Trả mảng giá trị đã materialize |
| Dùng `as Course` với ORM object | Chỉ ép kiểu, không tạo invariant | Constructor/factory Domain + runtime validation |
| ORM session được lưu trong singleton Presenter | Lifetime/cạnh tranh khó kiểm soát | Presenter thuần và session cục bộ adapter |
| Query nhiều bước không có snapshot phù hợp | Aggregate ghép từ thời điểm khác nhau | Read transaction/consistency strategy rõ |
| Không tăng version khi child relation thay đổi | Optimistic lock bỏ sót cập nhật | Version Aggregate nhất quán với mọi thay đổi quan trọng |
| JOIN mọi relation rồi LIMIT | Cắt trang giữa các child rows | Phân trang root ID rồi batch relation |
| DB timeout bị trả null | Sai nghĩa not found | Phân loại lỗi storage và outcome |
| Serialize nguyên ORM graph | Rò dữ liệu, recursion, query ẩn | DTO/output có chủ đích |

**Ghi nhớ:** ORM chỉ là một công cụ ở vòng ngoài. Không cần phê phán lazy loading tuyệt đối; hãy xác định nơi nào nó **được phép tồn tại và kết thúc**.

## 26. Quy trình refactor hệ thống đang phụ thuộc ORM session

Một hệ thống legacy có thể đang trả Entity của ORM từ repository và để controller serialize thẳng:

~~~typescript
// PHẢN VÍ DỤ: HTTP trả ORM object.
const course = await ormRepository.findOneById(courseId);
return res.json(course);
~~~

Refactor từng bước:

1. **Ghi nhận hành vi và truy vấn thực tế.** Bật SQL logging, đo số query và các endpoint gặp session closed/N+1.
2. **Xác định mỗi Use Case cần dữ liệu nào.** Phân biệt lệnh ghi cần Aggregate và truy vấn đọc cần projection.
3. **Định nghĩa output port phía trong.** Ví dụ `CourseRepository.findById` trả Domain Course; `CourseOverviewReader.getPublished` trả DTO thuần.
4. **Viết mapper ở persistence adapter.** Chuyển ORM row thành Domain Entity/VO hoặc DTO; tránh trả proxy.
5. **Chủ động chọn loading strategy.** Fetch đúng quan hệ cần thiết trong adapter, có batch khi nhiều root.
6. **Giữ session/transaction trong adapter.** Không đưa session, EntityManager hoặc ORM context vào Use Case/Presenter.
7. **Chuyển Presenter sang Output Model thuần.** Không nạp quan hệ ở giai đoạn format JSON/HTML.
8. **Bổ sung unit và integration tests.** Đặc biệt test sau khi đóng session, query count, pagination, concurrency.
9. **Giảm dần phụ thuộc vào OSIV nếu phù hợp.** Chỉ thay cấu hình runtime sau khi các luồng đã được xác minh.
10. **Đặt architecture rule** để domain/application không import ORM hoặc adapter.

~~~mermaid
flowchart TD
    OLD["ORM entity + lazy proxy lọt vào controller"] --> STUDY["Xác định hành vi và truy vấn"]
    STUDY --> PATH{"Mục tiêu là gì?"}
    PATH -- "Lệnh ghi có invariant" --> AGG["Repository nạp Aggregate đầy đủ"]
    PATH -- "Màn hình / báo cáo" --> PROJ["Query port trả projection"]
    AGG --> MAP["Mapper trong persistence adapter"]
    PROJ --> MAP
    MAP --> CLEAN["Entity / Output thuần<br/>không cần session"]
    CLEAN --> TEST["Test session closed, N+1, consistency"]
    TEST --> UI["Presenter không truy cập ORM"]
~~~

Mục tiêu của refactor không nhất thiết là thay ORM hoặc bỏ hết lazy loading trong persistence. Mục tiêu là **đưa quyền kiểm soát truy vấn về nơi biết cách truy vấn, và đưa dữ liệu ổn định cho phía trong cùng Presenter**.

## 27. Checklist khi code review

- [ ] Repository port trả **Domain Entity/Value Object hoặc read model thuần**, không trả ORM proxy/row.
- [ ] Session/transaction được tạo và kết thúc trong adapter; Use Case không phải truyền `EntityManager`.
- [ ] Domain Entity không chứa `Promise<OrmRelation>`, lazy callback hoặc decorator/annotation chỉ dành cho persistence.
- [ ] Dữ liệu cần cho invariant của Aggregate được nạp đầy đủ/đúng snapshot trước khi Repository trả về.
- [ ] Presenter không gọi lazy property, ORM service hay database query.
- [ ] Có read/query port riêng khi màn hình chỉ cần projection.
- [ ] Không eager-load toàn bộ object graph thiếu chủ đích.
- [ ] N+1 được quan sát bằng query logging/test ở quy mô dữ liệu thực tế.
- [ ] Pagination không cắt giữa các joined child rows hoặc tạo duplicate root.
- [ ] Mapper xác thực dữ liệu persisted trước khi khôi phục Domain Entity.
- [ ] Không dùng ép kiểu để biến ORM row thành Entity mà không kiểm tra invariant.
- [ ] Lỗi not found, lỗi dữ liệu và lỗi kết nối được phân biệt.
- [ ] Có bảo đảm consistency phù hợp khi nạp nhiều query hoặc ghi nhiều bảng.
- [ ] Optimistic version phản ánh các thay đổi quan trọng trong phạm vi Aggregate.
- [ ] Serialization và cache không lưu/đẩy proxy ORM sang tầng ngoài.
- [ ] Có unit tests cho Domain/Use Case/Presenter và integration tests cho adapter thực.
- [ ] Dependency Rule được bảo vệ bằng quy tắc import/architecture tests.

## 28. Câu hỏi vận dụng

**A.** Một Presenter hoạt động nếu OSIV bật, nhưng lỗi “session closed” khi OSIV tắt. Đây chủ yếu là lỗi của ORM hay lỗi boundary?

*Đáp án:* Có thể ORM báo lỗi đúng theo lifecycle, còn thiết kế để Presenter cần lazy session là **vấn đề boundary**. Cần materialize dữ liệu trong persistence adapter và trả output thuần.

**B.** Trang danh sách 50 khóa học thực hiện 51 SQL query vì lấy Lessons trong vòng lặp. Giải pháp có bắt buộc là bật EAGER toàn bộ quan hệ không?

*Đáp án:* Không. Có thể dùng projection/count, batch query, fetch join có giới hạn hoặc adapter query phù hợp. Chọn theo dữ liệu cần và chi phí.

**C.** Repository trả object có type `Course` nhưng thực chất là ORM model được ép `as unknown as Course`. Đã đáp ứng Clean Architecture chưa?

*Đáp án:* Chưa. Ép kiểu không loại ORM proxy/session, không tạo hành vi/invariant của Entity. Cần mapper/factory tạo Domain Course thật.

**D.** Use Case chỉ cần tên và tổng thời lượng bài học. Có nên nạp Course Aggregate đầy đủ với tất cả nội dung bài học?

*Gợi ý:* Thường không. Một read port projection hoặc truy vấn tổng hợp sẽ hiệu quả và độc lập session hơn.

**E.** ORM đã nạp Course trong query thứ nhất, Lesson trong query thứ hai. Hai query sử dụng cùng connection. Đã đủ bảo đảm consistent snapshot chưa?

*Đáp án:* Chưa chắc. Tùy isolation/database, dữ liệu có thể đổi giữa hai query. Cần read snapshot, version check hoặc cơ chế nhất quán khác theo invariant.

**F.** Một `Course` đã được mapper materialize đầy đủ và đóng session, nhưng người khác cập nhật Course sau đó. Entity còn “đúng” không?

*Đáp án:* Nó là snapshot miền hợp lệ ở thời điểm đọc, nhưng có thể **stale** so với database hiện tại. Khi ghi cần version/transaction phù hợp; khi hiển thị cần quyết định freshness theo yêu cầu.

**G.** Một màn hình phân trang 10 Course nhưng dùng `LEFT JOIN lessons LIMIT 10`. Có thể xảy ra điều gì?

*Đáp án:* Giới hạn áp dụng lên **joined rows**, không nhất thiết 10 Course. Có thể cắt mất Lesson của một Course hoặc trả ít Course hơn; nên phân trang root IDs rồi batch load relations hoặc dùng thiết kế query phù hợp.

**H.** Presenter nhận DTO có `loadLessons: () => Promise<Lesson[]>`. Không import ORM nên đã tốt chưa?

*Đáp án:* Không nhất thiết. DTO vẫn chứa một loader I/O ngầm khiến Presenter phụ thuộc lifecycle/truy vấn. Nếu đây là dữ liệu trình bày, tốt hơn trả mảng đã materialize hoặc một use case phân trang rõ ràng.

**I.** Khi Course không có Lesson và chuẩn bị publish, Use Case có nên gọi ORM `initialize(course.lessons)`?

*Đáp án:* Không. Repository contract phải cung cấp Aggregate đủ dữ liệu để Domain quyết định; Use Case không nên thao tác ORM session.

**J.** Một cache chứa nguyên ORM Entity rồi được dùng ở background worker. Rủi ro gì?

*Đáp án:* Proxy có thể mất session, serialization thay đổi dữ liệu, lazy load phát sinh query ngoài ý muốn, và cache stale. Nên lưu snapshot/DTO được version hóa và có chính sách invalidation.

**K.** Test Unit Use Case pass với fake Repository, nhưng production vẫn gặp N+1. Cần bổ sung gì?

*Đáp án:* Integration/performance test cho persistence adapter với ORM/DB thật, nhiều Course, query instrumentation và kiểm tra query count/latency.

**L.** Nếu ORM hỗ trợ fetch graph động, có nên thêm `include: string[]` vào interface Repository application để Use Case tự chọn quan hệ?

*Gợi ý:* Tránh mặc định. Port nên phản ánh dữ liệu cần cho mục tiêu nghiệp vụ, còn fetch graph thuộc adapter. Nếu có nhiều nhu cầu đọc thật, tách projection/read port hoặc thiết kế contract riêng có ý nghĩa.

## 29. Tổng kết

**Lazy loading là kỹ thuật persistence; sự phụ thuộc vào lazy session không nên trở thành đặc tính của Domain Entity, Use Case hoặc Presenter.**

- **ORM session, proxy và fetch strategy thuộc persistence adapter.** Việc truy vấn dữ liệu phải kết thúc hoặc được kiểm soát rõ trước khi trả kết quả qua port.
- **Repository cho lệnh ghi** nên trả Aggregate đã khôi phục đầy đủ phần dữ liệu cần bảo vệ bất biến; không cho Entity tự nạp quan hệ từ DB.
- **Query/read port cho màn hình** nên trả projection thuần đúng trường cần, giúp tránh N+1 và không bắt Presenter biết ORM.
- **OSIV có thể che lỗi session closed nhưng không sửa coupling**; nó còn có thể làm query xuất hiện ở template/serializer.
- **Không mặc định EAGER mọi thứ.** Chọn load strategy bằng dữ liệu thực, batching, tổng hợp, pagination và fetch plan có chủ đích.
- **Nhất quán vẫn quan trọng:** nạp qua nhiều query cần snapshot/isolation phù hợp; ghi cần version/transaction cho invariant.
- **Kiểm thử phải đi qua ranh giới:** unit test Domain/Use Case/Presenter, adapter integration test sau khi session đóng, query-count/performance test và architecture test.

Trước khi để một object rời Repository, hãy hỏi: **“Các dữ liệu mà phía sử dụng cần đã thật sự có sẵn chưa, hay một lần truy cập property sau này sẽ lén gọi lại database và đòi session còn mở?”** Nếu vẫn cần session, ranh giới persistence chưa được đóng gói đủ rõ.
