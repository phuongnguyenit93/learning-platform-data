# Chuẩn hóa dữ liệu có quan hệ bằng định danh

Một nền tảng học Angular hiển thị nhiều khóa học, mỗi khóa có giảng viên và danh sách bài học. Hai khóa học cùng dùng một giảng viên. Người quản trị sửa tên giảng viên, nhưng trang danh sách khóa học đã giữ hai bản sao thông tin giảng viên từ hai phản hồi API khác nhau. Kết quả: có thẻ hiển thị tên mới, có thẻ vẫn hiển thị tên cũ. Nếu người dùng đổi khóa học trong lúc request đang chạy, bản dữ liệu đến muộn còn có thể **ghi đè quan hệ vừa cập nhật**.

Vấn đề không nhất thiết nằm ở Angular change detection. Gốc rễ có thể là **mô hình state lưu nhiều bản sao của cùng một thực thể**, không xác định rõ khóa định danh và không có một nơi chịu trách nhiệm cập nhật quan hệ. **Chuẩn hóa dữ liệu có quan hệ bằng định danh** là cách đưa entity về các bảng tra cứu theo ID, mô tả quan hệ bằng khóa tham chiếu và tạo view model bằng selector/`computed` khi cần render.

Bài thuộc chương **Thiết kế trạng thái** của module **ANGULAR_REACTIVE_PROGRAMMING**. Phạm vi module là tổ chức trạng thái và luồng sự kiện trong Angular với **Signals, RxJS và NgRx**, kết hợp dữ liệu đồng bộ/bất đồng bộ, kiểm soát subscription, hủy request cũ và kiểm thử chuyển đổi trạng thái. Ở bài này, ta nối **state modeling** với **reactivity, identity, phép join, cập nhật bất biến, đồng bộ từ HTTP và kiểm thử các bất biến của quan hệ**.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Nhận ra dấu hiệu state đang bị **nhân bản entity** hoặc lưu trùng quan hệ.
2. Thiết kế `entities` tra cứu theo ID, danh sách ID xác định thứ tự và khóa ngoại nối quan hệ một–nhiều, nhiều–nhiều.
3. Chọn định danh ổn định, phân vùng ID theo loại entity, tenant và ngữ cảnh dữ liệu.
4. Chuyển payload API lồng nhau thành state chuẩn hóa bằng hàm thuần, có kiểm tra ID trùng và tham chiếu không tồn tại.
5. Tạo view model từ bảng entity bằng Angular `computed`, `@for (...; track id)` hoặc NgRx `createSelector`.
6. Cập nhật một entity hoặc xóa quan hệ mà không sửa các bản sao ở nhiều nơi.
7. Phân biệt **thay toàn bộ snapshot**, **upsert một phần**, **dữ liệu stale** và **mutation optimistic**.
8. Thiết kế đường dữ liệu HTTP/RxJS/NgRx không để response cũ hoặc request sai tenant ghi đè state hiện hành.
9. Kiểm thử các bất biến: identity, tính toàn vẹn quan hệ, độ ổn định thứ tự, cập nhật bất biến và quyền ghi theo request.

## 1. Vì sao state lồng nhau gây dữ liệu mâu thuẫn?

Giả sử API gửi:

~~~json
[
  {
    "id": "course-101",
    "title": "Angular Signals",
    "instructor": { "id": "teacher-7", "name": "Minh" },
    "lessons": [
      { "id": "lesson-1", "title": "Signal cơ bản", "position": 1 },
      { "id": "lesson-2", "title": "Computed", "position": 2 }
    ]
  },
  {
    "id": "course-202",
    "title": "RxJS trong Angular",
    "instructor": { "id": "teacher-7", "name": "Minh" },
    "lessons": [
      { "id": "lesson-3", "title": "Observable", "position": 1 }
    ]
  }
]
~~~

Cấu trúc này phù hợp để **truyền dữ liệu cho một màn hình**: mở một object khóa học là có ngay tên giảng viên và các bài học. Nhưng nếu copy nguyên nó vào nhiều khu vực state độc lập, mỗi khóa đang sở hữu một bản sao của `teacher-7`.

~~~mermaid
flowchart TD
    C1["Course 101"]
    C2["Course 202"]
    I1["Bản sao Instructor teacher-7: Minh"]
    I2["Bản sao Instructor teacher-7: Minh"]
    L1["Lessons 1, 2"]
    L2["Lesson 3"]
    C1 --> I1
    C2 --> I2
    C1 --> L1
    C2 --> L2
    I1 -. "Sửa tên tại một nơi" .-> D["Bản sao còn lại có thể stale"]
    I2 -. "Chưa cập nhật" .-> D
~~~

Tình huống xấu có thể xảy ra:

- Trang chi tiết sửa tên giảng viên thành “Minh Nguyễn”, nhưng danh sách khóa học vẫn giữ “Minh”.
- Có hai HTTP request cho hai vùng UI, request cũ trả về sau và ghi lại một bản snapshot khác.
- Một bài học bị xóa nhưng danh sách bài học trong một object khóa học cũ vẫn còn phần tử đó.
- Nhiều component giữ `selectedCourse` là **object**, còn bảng khóa học ở nơi khác đã cập nhật phiên bản mới của cùng ID.
- Reducer phải “quét mọi khóa học” chỉ để sửa một trường tên giảng viên.

Điểm mấu chốt: **đối tượng hiển thị lồng nhau không có nghĩa phải lưu state nội bộ đúng theo cùng hình dạng ấy**. Khi cùng entity được đọc và cập nhật tại nhiều nơi, tách entity theo ID giúp giảm các bản sao cần đồng bộ.

## 2. Chuẩn hóa là mô hình dữ liệu, không phải phép gọi API

Chuẩn hóa state ở đây là áp dụng một số nguyên tắc gần với relational modeling:

1. **Mỗi entity có một identity ổn định** trong phạm vi đã xác định.
2. **Một nơi giữ dữ liệu canonical của entity** tại thời điểm hiện hành: ví dụ `instructors.entities['teacher-7']`.
3. **Quan hệ được biểu diễn bằng ID**: `course.instructorId`, `lesson.courseId`, `enrollment.courseId`.
4. **Danh sách có thứ tự được biểu diễn rõ** bằng mảng ID hoặc trường `position`, không trông cậy thứ tự object map.
5. **View model được tạo khi đọc**: giảng viên đầy đủ và danh sách bài học được join từ bảng entity.
6. **Phép cập nhật giữ bất biến**: tham chiếu phải hợp lệ, không xuất hiện ID trùng, state mới không mutate state cũ.

Ví dụ trạng thái chuẩn hóa:

~~~json
{
  "instructors": {
    "ids": ["teacher-7"],
    "entities": {
      "teacher-7": { "id": "teacher-7", "name": "Minh" }
    }
  },
  "courses": {
    "ids": ["course-101", "course-202"],
    "entities": {
      "course-101": {
        "id": "course-101",
        "title": "Angular Signals",
        "instructorId": "teacher-7"
      },
      "course-202": {
        "id": "course-202",
        "title": "RxJS trong Angular",
        "instructorId": "teacher-7"
      }
    }
  },
  "lessons": {
    "ids": ["lesson-1", "lesson-2", "lesson-3"],
    "entities": {
      "lesson-1": {
        "id": "lesson-1",
        "courseId": "course-101",
        "title": "Signal cơ bản",
        "position": 1
      },
      "lesson-2": {
        "id": "lesson-2",
        "courseId": "course-101",
        "title": "Computed",
        "position": 2
      },
      "lesson-3": {
        "id": "lesson-3",
        "courseId": "course-202",
        "title": "Observable",
        "position": 1
      }
    }
  },
  "selectedCourseId": "course-101"
}
~~~

~~~mermaid
erDiagram
    INSTRUCTOR ||--o{ COURSE : teaches
    COURSE ||--o{ LESSON : contains
    LEARNER ||--o{ ENROLLMENT : creates
    COURSE ||--o{ ENROLLMENT : has
    INSTRUCTOR {
      string id PK
      string name
    }
    COURSE {
      string id PK
      string instructorId FK
      string title
    }
    LESSON {
      string id PK
      string courseId FK
      string title
      int position
    }
    LEARNER {
      string id PK
      string name
    }
    ENROLLMENT {
      string id PK
      string learnerId FK
      string courseId FK
    }
~~~

**Giải thích:** cùng giảng viên `teacher-7` chỉ có **một record trong bảng instructors**, dù nhiều khóa học tham chiếu tới giảng viên này. Khi đổi tên tại record đó, mọi view model join bằng `instructorId` sẽ đọc tên mới. Tuy nhiên, nếu payload còn trỏ tới giảng viên không tồn tại, state chuẩn hóa **vẫn có thể lỗi**; cần chính sách kiểm tra và xử lý tham chiếu (mục 6).

## 3. Hình dạng state: entities, ids, khóa ngoại và selection

Trước hết định nghĩa kiểu dữ liệu bằng TypeScript:

~~~typescript
// catalog-model.ts
export type InstructorId = string;
export type CourseId = string;
export type LessonId = string;

export interface Instructor {
  readonly id: InstructorId;
  readonly name: string;
}

export interface Course {
  readonly id: CourseId;
  readonly title: string;
  readonly instructorId: InstructorId;
}

export interface Lesson {
  readonly id: LessonId;
  readonly courseId: CourseId;
  readonly title: string;
  readonly position: number;
}

export type EntityIndex<T> =
  Readonly<Record<string, T | undefined>>;

export interface EntityTable<T> {
  readonly ids: readonly string[];
  readonly entities: EntityIndex<T>;
}

export interface CatalogEntities {
  readonly instructors: EntityTable<Instructor>;
  readonly courses: EntityTable<Course>;
  readonly lessons: EntityTable<Lesson>;
}

export interface CatalogState extends CatalogEntities {
  readonly selectedCourseId: CourseId | null;
}
~~~

**Tại sao `Record<string, T | undefined>` thay vì `Record<string, T>`?** Việc TypeScript cho phép `entities['missing-id']` về mặt cú pháp không biến một ID chưa có thành entity thật. Ở runtime, lookup có thể trả `undefined`; kiểu dữ liệu biểu diễn điều đó để người dùng **bắt buộc xét trường hợp thiếu**. Với `NgRx Entity`, `EntityState<T>` cũng có bảng `entities` và danh sách `ids`; chi tiết typing phụ thuộc phiên bản và adapter.

| Trường | Vai trò | Bất biến cần giữ |
| --- | --- | --- |
| `instructors.entities` | Record giảng viên theo `instructorId` | Một ID không trỏ tới hai record mâu thuẫn |
| `courses.entities` | Record khóa học theo `courseId` | `course.instructorId` tham chiếu giảng viên hợp lệ nếu chính sách yêu cầu |
| `lessons.entities` | Record bài học theo `lessonId` | `lesson.courseId` tham chiếu khóa học hợp lệ |
| `courses.ids` | Danh sách ID cho view danh sách | Không trùng ID; chứa ID có record; thứ tự rõ nghĩa |
| `lessons.ids` | Thứ tự nhập/hiển thị hoặc index nền | Đúng với `lessons.entities`; không phụ thuộc thứ tự key object |
| `selectedCourseId` | **Identity của lựa chọn** | `null` khi không chọn; xử lý nếu entity bị xóa |

**Không lưu cả `selectedCourseId` và một bản sao mutable `selectedCourse` nếu giá trị thứ hai chỉ là dẫn xuất.** Một lựa chọn tốt là lưu ID, rồi join tại thời điểm đọc. Nếu screen cần bản nháp có thể sửa khác server record, hãy lưu **draft tách biệt theo ID**, không gọi nó là bản sao canonical.

### Vì sao cần mảng ids nếu đã có object map?

`entities` tối ưu tra cứu `O(1)` trung bình theo khóa. Nhưng thứ tự danh sách từ API, sort ưu tiên, phân trang hay kéo-thả **không nên phụ thuộc thứ tự liệt kê key** của object JavaScript. `ids` thể hiện rõ danh sách và thứ tự tại mức nghiệp vụ:

~~~typescript
const orderedCourses = state.courses.ids
  .map(id => state.courses.entities[id])
  .filter((course): course is Course => course !== undefined);
~~~

Nếu một danh sách luôn là **truy vấn có điều kiện** (ví dụ tìm theo keyword), có thể giữ **mảng ID theo query** tách khỏi bảng entity canonical, thay vì thay `courses.ids` toàn cục mỗi lần filter đổi. Mảng ID đó diễn tả **kết quả truy vấn/thứ tự**, không phải bản sao của nội dung entity.

## 4. Identity phải ổn định và có phạm vi

Chuẩn hóa chỉ đúng nếu định danh phản ánh **cùng một thực thể qua các lần tải**.

| Nguồn ID | Nên dùng? | Lý do |
| --- | --- | --- |
| ID ổn định từ backend, ví dụ `course-101` | **Có** | Cùng entity qua các response, dùng để update/delete và track |
| Index trong mảng, ví dụ `0`, `1` | **Không** cho identity entity | Reorder/filter làm item đổi vị trí |
| Tên khóa học | Không nên | Có thể trùng hoặc được sửa |
| `Math.random()` ở mỗi lần tải | Không | Khác identity dù cùng record |
| UUID tạm cho entity đang tạo | Có điều kiện | Cần ánh xạ sang server ID khi create thành công |
| Composite key ổn định của một quan hệ | Có điều kiện | Cần escape/encoding không mơ hồ và đúng scope |

**Phân vùng bảng:** ID `'7'` của giảng viên và ID `'7'` của khóa học không xung đột nếu lưu trong **hai bảng khác nhau**. Nhưng nếu backend chỉ bảo đảm ID duy nhất **trong một tenant**, hai tenant có thể cùng có `course-101`. Khi lưu trong một cache đa tenant, key phải bao gồm tenant/owner:

~~~typescript
type TenantId = string;

function tenantCourseKey(
  tenantId: TenantId,
  courseId: CourseId
): string {
  // JSON.stringify([a,b]) tạo composite key không mơ hồ,
  // khác với ghép thẳng a + ':' + b khi từng ID có thể chứa ':'.
  return JSON.stringify([tenantId, courseId]);
}

tenantCourseKey('tenant:a', 'course:1');
// '["tenant:a","course:1"]'
~~~

Ở một ứng dụng chỉ có **một tenant hiện hành** và luôn xóa state khi đổi tenant, có thể giữ mỗi bảng theo course ID trong phạm vi store đó. Ở cache chung dùng nhiều tenant đồng thời, phải phân vùng ID và quyền truy cập tại **boundary truy vấn/cache**, không chỉ thêm hậu tố trong template.

**Bảo mật:** frontend normalization không thay thế xác thực/ủy quyền server. ID là identity để tra cứu, không phải bằng chứng người dùng có quyền đọc/sửa entity. Đừng mang state của user/tenant cũ sang user/tenant mới chỉ vì các ID bằng nhau.

## 5. Từ payload lồng nhau sang entity tables

Backend có thể trả cấu trúc thuận tiện để render; frontend có thể **chuẩn hóa ở ranh giới API/store**. Đặt phép biến đổi thành **hàm thuần**, độc lập Angular, giúp kiểm thử dễ và không lẫn side effect HTTP.

### DTO từ API

~~~typescript
// catalog-normalize.ts
import {
  CatalogEntities, Course, EntityTable,
  Instructor, Lesson
} from './catalog-model';

export interface LessonDto {
  readonly id: string;
  readonly title: string;
  readonly position: number;
}

export interface CourseDto {
  readonly id: string;
  readonly title: string;
  readonly instructor: {
    readonly id: string;
    readonly name: string;
  };
  readonly lessons: readonly LessonDto[];
}
~~~

### Tạo index theo ID và phát hiện duplicate

~~~typescript
export function indexById<T extends { readonly id: string }>(
  rows: readonly T[]
): EntityTable<T> {
  // Object.create(null) tránh prototype-key trap ở các ID
  // như '__proto__', 'constructor' do dữ liệu ngoài cung cấp.
  const entities: Record<string, T | undefined> =
    Object.create(null) as Record<string, T | undefined>;
  const ids: string[] = [];

  for (const row of rows) {
    if (typeof row.id !== 'string' || row.id.trim() === '') {
      throw new Error('Entity thiếu ID hợp lệ');
    }
    if (Object.prototype.hasOwnProperty.call(entities, row.id)) {
      throw new Error('ID trùng trong cùng bảng: ' + row.id);
    }
    entities[row.id] = row;
    ids.push(row.id);
  }

  return { ids, entities };
}
~~~

**Chính sách duplicate ở đây là “từ chối snapshot mâu thuẫn”.** Một số ứng dụng chọn “bản mới nhất thắng” dựa trên `version` hay thời điểm server cập nhật; đó là lựa chọn khác, nhưng phải **được định nghĩa rõ**. Nếu tự dùng `entities[row.id] = row` và chấp nhận trùng ID trong `ids`, map và danh sách dễ bất nhất.

### Chuẩn hóa và kiểm tra tham chiếu

~~~typescript
export function normalizeCourses(
  source: readonly CourseDto[]
): CatalogEntities {
  const courseRows: Course[] = [];
  const lessonRows: Lesson[] = [];
  const instructorById = new Map<string, Instructor>();

  for (const dto of source) {
    if (!dto.instructor || !dto.instructor.id) {
      throw new Error('Khóa học thiếu định danh giảng viên');
    }

    const proposed: Instructor = {
      id: dto.instructor.id,
      name: dto.instructor.name
    };
    const existing = instructorById.get(proposed.id);
    if (existing && existing.name !== proposed.name) {
      throw new Error(
        'Thông tin instructor ID ' + proposed.id + ' mâu thuẫn'
      );
    }
    instructorById.set(proposed.id, proposed);

    courseRows.push({
      id: dto.id,
      title: dto.title,
      instructorId: proposed.id
    });

    for (const lesson of dto.lessons) {
      lessonRows.push({
        id: lesson.id,
        title: lesson.title,
        position: lesson.position,
        courseId: dto.id
      });
    }
  }

  const instructors = indexById([...instructorById.values()]);
  const courses = indexById(courseRows);
  const lessons = indexById(lessonRows);

  // Referential integrity: không có khóa/bài học trỏ tới
  // parent vắng mặt trong snapshot hoàn chỉnh này.
  for (const courseId of courses.ids) {
    const course = courses.entities[courseId]!;
    if (!instructors.entities[course.instructorId]) {
      throw new Error('Course tham chiếu instructor không tồn tại');
    }
  }
  for (const lessonId of lessons.ids) {
    const lesson = lessons.entities[lessonId]!;
    if (!courses.entities[lesson.courseId]) {
      throw new Error('Lesson tham chiếu course không tồn tại');
    }
  }

  return { instructors, courses, lessons };
}
~~~

Với DTO lồng nhau hợp lệ, hàm trên tạo **một record cho mỗi giảng viên**, **một record cho mỗi khóa** và **một record cho mỗi bài học**; hai khóa cùng instructor ID cùng tham chiếu tới một record. Một bài học ID trùng trong hai khóa bị `indexById` phát hiện thay vì âm thầm nhập nhằng quan hệ.

**Giả định quan trọng:** `normalizeCourses` nhận **snapshot đầy đủ** của những khóa học đang được đưa vào state. Nếu endpoint trả **chỉ một trang** hoặc **một phần relation**, không được suy ra “mọi entity không có trong response đã bị xóa” hoặc “mọi tham chiếu ngoài response đều sai”. Trong tình huống partial, phải có chính sách merge và trạng thái “tham chiếu chưa tải” phù hợp.

### Sử dụng

~~~typescript
const sample: CourseDto[] = [
  {
    id: 'course-101',
    title: 'Angular Signals',
    instructor: { id: 'teacher-7', name: 'Minh' },
    lessons: [
      { id: 'lesson-1', title: 'Signal cơ bản', position: 1 },
      { id: 'lesson-2', title: 'Computed', position: 2 }
    ]
  },
  {
    id: 'course-202',
    title: 'RxJS trong Angular',
    instructor: { id: 'teacher-7', name: 'Minh' },
    lessons: [
      { id: 'lesson-3', title: 'Observable', position: 1 }
    ]
  }
];

const normalized = normalizeCourses(sample);
console.log(normalized.instructors.ids); // ['teacher-7']
console.log(normalized.courses.entities['course-202']?.instructorId);
// 'teacher-7'
~~~

**Dữ liệu ngoài cần validate trước hoặc ngay tại ranh giới normalize.** Khai báo tham số `CourseDto[]` chỉ giúp TypeScript kiểm tra những caller đã có kiểu; JSON HTTP ở runtime vẫn có thể thiếu `lessons`, chứa `position` sai hoặc dùng ID không hợp lệ. Trong production, nên dùng schema/validator runtime với thông báo lỗi và chính sách reject/quarantine rõ ràng.

## 6. Tham chiếu thiếu và tính toàn vẹn quan hệ

Một khi đã chọn mô hình bằng ID, **mọi selector đều phải xét khả năng lookup trả undefined**. Nguyên nhân có thể là:

- API lỗi dữ liệu: `course.instructorId` không tồn tại.
- Chỉ tải một page khóa học mà chưa tải bảng giảng viên tương ứng.
- Entity vừa bị xóa nhưng tham chiếu chưa được cập nhật.
- Cache của hai endpoint có freshness khác nhau.
- Chuyển tenant nhưng một bảng entity chưa được reset.
- Một optimistic insert vừa có ID tạm, chưa được server xác nhận.

Ba chính sách phổ biến:

| Chính sách | Khi nào dùng | Hệ quả |
| --- | --- | --- |
| **Reject** cả snapshot hoặc transaction | Quan hệ bắt buộc, response được khẳng định đầy đủ | Dễ phát hiện lỗi dữ liệu, không render state sai |
| **Giữ quan hệ unresolved** | Tải dữ liệu từng phần, có lazy loading | Selector phải hiển thị loading/placeholder hợp lệ |
| **Cascade/nullify/restrict** lúc xóa | Xóa entity theo quy tắc nghiệp vụ | Phải cập nhật tất cả quan hệ liên quan nhất quán |

**Không nên tạo entity giả với cùng ID và dữ liệu mặc định nếu chưa định nghĩa trạng thái “placeholder”.** Một giảng viên `{id:'teacher-7',name:''}` có thể bị UI hiểu là bản ghi thật đã tải thành công. Nếu cần placeholder, nên biểu diễn status riêng `'unresolved'` hoặc view-model union.

### Phân biệt “ID không tồn tại” và “chưa tải”

~~~typescript
type InstructorLookup =
  | { kind: 'resolved'; instructor: Instructor }
  | { kind: 'pending'; instructorId: InstructorId }
  | { kind: 'missing'; instructorId: InstructorId };

function lookupInstructor(
  state: CatalogEntities,
  instructorId: string,
  loadedAllInstructors: boolean
): InstructorLookup {
  const instructor = state.instructors.entities[instructorId];
  if (instructor) return { kind: 'resolved', instructor };
  return loadedAllInstructors
    ? { kind: 'missing', instructorId }
    : { kind: 'pending', instructorId };
}
~~~

**Một lookup không thể tự phân biệt pending và missing** chỉ từ phép `entities[id]`; nó cần thông tin **phạm vi đã tải**. Boolean `loadedAllInstructors` ở đây chỉ là minh họa; ứng dụng lớn thường giữ trạng thái theo query/page/tenant để biết một lookup đã được server xác nhận “không tồn tại” hay đơn giản chưa được yêu cầu.

## 7. Quan hệ một–nhiều: khóa ngoại hay danh sách ID?

Với Course → Lessons, hai cách biểu diễn quen thuộc:

**Cách A — foreign key ở child:**

~~~typescript
interface Lesson {
  readonly id: LessonId;
  readonly courseId: CourseId;
  readonly title: string;
  readonly position: number;
}
~~~

**Cách B — parent giữ mảng ID:**

~~~typescript
interface CourseWithLessonOrder {
  readonly id: CourseId;
  readonly title: string;
  readonly lessonIds: readonly LessonId[];
}
~~~

Không bắt buộc hai cách loại trừ nhau, nhưng nếu lưu **cả `lesson.courseId` và `course.lessonIds`** như hai nguồn writable độc lập, cần duy trì bất biến:

~~~text
lesson.courseId === course.id
  ⇔ lesson.id thuộc đúng danh sách lessonIds của course
~~~

Đặc biệt khi chuyển bài học sang khóa học khác hoặc reorder, hai nguồn phải cập nhật **trong một transaction state**. Nếu không có yêu cầu hiệu năng hoặc thứ tự riêng, chọn **một quan hệ canonical** rồi tạo index còn lại bằng selector. Khi danh sách rất lớn và truy vấn “các bài học của course X” xuất hiện thường xuyên, có thể duy trì một `lessonIdsByCourseId` **như index dẫn xuất** được tính hoặc cập nhật tại một boundary duy nhất.

**Thứ tự bài học** là dữ liệu nghiệp vụ nếu người dùng có thể sắp xếp. Có thể dùng `position` hoặc mảng `lessonIds` có thứ tự; không nên suy thứ tự từ `Object.keys(entities)`.

## 8. Quan hệ nhiều–nhiều: lưu entity nối thay vì nhân bản khóa học

Một học viên có thể đăng ký nhiều khóa học, và một khóa học có nhiều học viên. Nếu lưu một bản sao `Course` trong mỗi `Learner.enrolledCourses`, việc đổi tên khóa sẽ cần sửa hàng loạt bản sao.

Quan hệ **Learner ↔ Course** nên có một entity nối `Enrollment`:

~~~typescript
// enrollments-model.ts
import {
  CourseId, EntityTable
} from './catalog-model';

export interface Learner {
  readonly id: string;
  readonly name: string;
}

export interface Enrollment {
  readonly id: string;
  readonly learnerId: string;
  readonly courseId: CourseId;
  readonly enrolledAtUtc: string;
  readonly progressPercent: number;
}

export interface EnrollmentState {
  readonly learners: EntityTable<Learner>;
  readonly enrollments: EntityTable<Enrollment>;
}
~~~

~~~json
{
  "learners": {
    "ids": ["user-9", "user-11"],
    "entities": {
      "user-9": { "id": "user-9", "name": "An" },
      "user-11": { "id": "user-11", "name": "Bình" }
    }
  },
  "enrollments": {
    "ids": ["enroll-1", "enroll-2", "enroll-3"],
    "entities": {
      "enroll-1": {
        "id": "enroll-1", "learnerId": "user-9",
        "courseId": "course-101",
        "enrolledAtUtc": "2026-01-10T09:00:00Z",
        "progressPercent": 50
      },
      "enroll-2": {
        "id": "enroll-2", "learnerId": "user-9",
        "courseId": "course-202",
        "enrolledAtUtc": "2026-01-11T09:00:00Z",
        "progressPercent": 0
      },
      "enroll-3": {
        "id": "enroll-3", "learnerId": "user-11",
        "courseId": "course-101",
        "enrolledAtUtc": "2026-01-12T09:00:00Z",
        "progressPercent": 100
      }
    }
  }
}
~~~

Ở đây:

- `enroll-1` là quan hệ giữa `user-9` và `course-101`, có dữ liệu riêng `progressPercent`.
- Tên khóa học chỉ thuộc `courses.entities['course-101']`; không nằm trong mọi `Enrollment`.
- Thay đổi tiến độ chỉ sửa `Enrollment` liên quan, không sửa đối tượng `Course`.
- Khi xóa khóa học/học viên, phải xử lý **tất cả enrollment liên quan** theo quy tắc nghiệp vụ.

### Một enrollment có ID riêng hay dùng composite key?

Nếu backend đã cung cấp `enrollment.id` ổn định, hãy dùng ID đó. Nếu nghiệp vụ chỉ cho phép tối đa một quan hệ đang hoạt động cho mỗi cặp `(learnerId, courseId)`, có thể tạo **composite key ổn định**:

~~~typescript
function enrollmentKey(
  learnerId: string,
  courseId: string
): string {
  return JSON.stringify([learnerId, courseId]);
}
~~~

Nhưng **cặp ID chỉ thay thế ID riêng khi domain thật sự xem một cặp là một quan hệ duy nhất**. Nếu người học có thể đăng ký lại nhiều lần, có lịch sử enrollment hoặc một enrollment có identity riêng để audit, dùng `enrollment.id` do server cung cấp sẽ phù hợp hơn. Đừng xóa các lần đăng ký lịch sử chỉ vì chúng cùng learner/course.

### Derived join cho danh sách khóa học đã đăng ký

~~~typescript
import {
  CatalogEntities, Course
} from './catalog-model';
import {
  EnrollmentState
} from './enrollments-model';

function coursesForLearner(
  catalog: CatalogEntities,
  memberships: EnrollmentState,
  learnerId: string
): readonly Course[] {
  return memberships.enrollments.ids
    .map(id => memberships.enrollments.entities[id])
    .filter((enrollment): enrollment is NonNullable<typeof enrollment> =>
      enrollment !== undefined &&
      enrollment.learnerId === learnerId
    )
    .map(enrollment => catalog.courses.entities[enrollment.courseId])
    .filter((course): course is Course => course !== undefined);
}
~~~

Đoạn join ưu tiên **thứ tự của danh sách enrollment**. Nếu UI yêu cầu sort theo `enrolledAtUtc` hay tên khóa, phải thêm sort rõ ràng. Với dữ liệu lớn, có thể tạo index `enrollmentIdsByLearnerId` để không quét toàn bộ bảng mỗi lần join; tuy nhiên index đó phải cập nhật nhất quán với bảng canonical khi thêm/xóa enrollment.

## 9. Selector: chuẩn hóa khi lưu, denormalize khi đọc

Không nên ép template dùng trực tiếp nhiều phép lookup dài dòng:

~~~html
<!-- Không nên để logic join phức tạp dàn trải khắp template. -->
<!-- courses.entities[id]?.instructorId -> instructors.entities[...] -->
~~~

Thay vào đó, tạo **view model** từ state chuẩn hóa. Việc *denormalize khi đọc* không trái với chuẩn hóa khi lưu: view model chỉ là **giá trị dẫn xuất**, không phải một kho canonical writable thứ hai.

### Hàm join thuần cho màn hình chi tiết

~~~typescript
// catalog-selectors.ts
import {
  CatalogEntities, Instructor, Lesson
} from './catalog-model';

export interface CourseDetailsView {
  readonly id: string;
  readonly title: string;
  readonly instructor: Instructor;
  readonly lessons: readonly Lesson[];
}

export function selectCourseDetails(
  state: CatalogEntities,
  id: string | null
): CourseDetailsView | null {
  if (id === null) return null;
  const course = state.courses.entities[id];
  if (!course) return null;

  const instructor = state.instructors.entities[course.instructorId];
  if (!instructor) return null; // Ví dụ dùng chính sách strict.

  const lessons = state.lessons.ids
    .map(lessonId => state.lessons.entities[lessonId])
    .filter((lesson): lesson is Lesson =>
      lesson !== undefined && lesson.courseId === id
    )
    .sort((a, b) =>
      a.position - b.position || a.id.localeCompare(b.id)
    );

  return {
    id: course.id,
    title: course.title,
    instructor,
    lessons
  };
}
~~~

Hàm này chọn **strict view policy**: thiếu Course hoặc Instructor thì trả `null`. Trong ứng dụng cần phân biệt “chưa tải” với “không tồn tại”, nên trả union `loading/unresolved/error/ready` thay vì dùng `null` cho tất cả nguyên nhân.

**Thứ tự deterministic:** bài học được sort theo `position`, rồi theo `id` khi trùng position. Nếu nghiệp vụ quy định position là duy nhất trong mỗi khóa học, hãy kiểm tra bất biến đó lúc normalize; tiebreak ở đây chỉ giữ kết quả ổn định cho dữ liệu chưa được chuẩn hóa hoàn toàn.

### Bảo vệ độ phức tạp của join

Hàm trên quét `lessons.ids`, độ phức tạp xấp xỉ `O(L + k log k)` cho `L` bài học toàn cục và `k` bài học thuộc khóa đang xem. Với vài chục bài học không đáng lo. Với hàng trăm nghìn bài học và nhiều selector chạy thường xuyên, có thể:

- Duy trì index `lessonIdsByCourseId` theo entity IDs.
- Chỉ tải bài học cho khóa đang xem; state có metadata về page/status.
- Chia Signal store thành những slice nhỏ hơn thay vì mọi computed đọc nguyên object global.
- Dùng memoized selector theo tham số và theo identity, tránh sort lại liên tục.

**Chuẩn hóa không đồng nghĩa “không bao giờ tạo mảng mới”**. Một view model mới là bình thường; tối ưu sau khi đo thời gian render và tần suất invalidation, không lạm dụng cache trước khi có nhu cầu.

## 10. Angular Signals: giữ entity canonical, derive view bằng computed

Một store nhỏ dùng `signal` và `computed` có thể quản lý state chuẩn hóa mà chưa cần NgRx. Bắt đầu bằng state khởi tạo:

~~~typescript
// catalog-store.ts
import {
  Injectable, computed, signal
} from '@angular/core';
import {
  CatalogState, EntityTable,
  Instructor, Course, Lesson
} from './catalog-model';
import { CourseDto, normalizeCourses } from './catalog-normalize';
import { selectCourseDetails } from './catalog-selectors';

function emptyTable<T>(): EntityTable<T> {
  return {
    ids: [],
    entities: Object.create(null) as Record<string, T | undefined>
  };
}

function emptyCatalog(): CatalogState {
  return {
    instructors: emptyTable<Instructor>(),
    courses: emptyTable<Course>(),
    lessons: emptyTable<Lesson>(),
    selectedCourseId: null
  };
}

export interface CourseCardView {
  readonly id: string;
  readonly title: string;
  readonly instructorName: string;
}

@Injectable()
export class CatalogStore {
  private readonly writable = signal<CatalogState>(emptyCatalog());

  // Chỉ expose khả năng đọc; không cho consumer gọi .set().
  readonly state = this.writable.asReadonly();

  readonly selectedCourseId = computed(
    () => this.writable().selectedCourseId
  );

  readonly selectedDetails = computed(() => {
    const state = this.writable();
    return selectCourseDetails(state, state.selectedCourseId);
  });

  readonly courseCards = computed(() => {
    const state = this.writable();

    return state.courses.ids
      .map(id => {
        const course = state.courses.entities[id];
        if (!course) return null;
        const instructor =
          state.instructors.entities[course.instructorId];

        return {
          id: course.id,
          title: course.title,
          instructorName:
            instructor?.name ?? '(Giảng viên chưa tải)'
        } satisfies CourseCardView;
      })
      .filter((card): card is CourseCardView => card !== null);
  });

  replaceSnapshot(dto: readonly CourseDto[]): void {
    const normalized = normalizeCourses(dto);
    this.writable.update(previous => {
      const id = previous.selectedCourseId;
      return {
        ...normalized,
        selectedCourseId:
          id !== null && normalized.courses.entities[id] ? id : null
      };
    });
  }

  selectCourse(id: string | null): boolean {
    if (id === null) {
      this.writable.update(state =>
        state.selectedCourseId === null
          ? state
          : { ...state, selectedCourseId: null }
      );
      return true;
    }

    if (!this.writable().courses.entities[id]) return false;
    this.writable.update(state =>
      state.selectedCourseId === id
        ? state
        : { ...state, selectedCourseId: id }
    );
    return true;
  }

  renameInstructor(id: string, newName: string): boolean {
    const current = this.writable().instructors.entities[id];
    if (!current) return false;

    this.writable.update(state => {
      const before = state.instructors.entities[id];
      if (!before || before.name === newName) return state;

      return {
        ...state,
        instructors: {
          ...state.instructors,
          entities: {
            ...state.instructors.entities,
            [id]: { ...before, name: newName }
          }
        }
      };
    });
    return true;
  }
}
~~~

Trong ví dụ, `satisfies` dùng TypeScript hỗ trợ toán tử này (TS 4.9+). Nếu dự án dùng cấu hình TypeScript cũ, thay bằng type annotation thích hợp. `signal.asReadonly()` chỉ chặn API writable Signal ở bên ngoài: nó **không deep-freeze** object lồng nhau. Các trường `readonly` là bảo vệ tĩnh ở TypeScript, còn code vẫn phải tuân thủ update bất biến.

**Quy tắc cập nhật:**

- `replaceSnapshot` thay các bảng trong **một** `signal.update`, tránh render giữa chừng khi Course đã có mà Instructor chưa có.
- `selectedCourseId` được giữ nếu ID còn tồn tại trong snapshot mới; nếu bị xóa, nó về `null`.
- `renameInstructor` tạo object giảng viên và map mới, **không mutate** state hiện hành.
- `courseCards` và `selectedDetails` tự tạo view khi dependencies thay đổi; không cần effect sao chép cả danh sách vào Signal khác.

### Vì sao thay tên giảng viên ở một nơi là đủ?

~~~text
Trước:
instructors.entities['teacher-7'].name === 'Minh'
course-101.instructorId === 'teacher-7'
course-202.instructorId === 'teacher-7'

Sau renameInstructor('teacher-7', 'Minh Nguyễn'):
instructors.entities['teacher-7'].name === 'Minh Nguyễn'
course-101.instructorId không đổi
course-202.instructorId không đổi

Hai course cards cùng join đến tên mới.
~~~

**Không thay `course.instructorId` chỉ để sửa tên Instructor** — đó là hai chiều dữ liệu khác nhau: một bên là thông tin entity, một bên là liên kết giữa entity.

### Template standalone, OnPush

~~~typescript
// catalog-page.component.ts
import {
  ChangeDetectionStrategy, Component, inject
} from '@angular/core';
import { CatalogStore } from './catalog-store';

@Component({
  selector: 'app-catalog-page',
  standalone: true,
  providers: [CatalogStore],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <h2>Khóa học</h2>
    <ul>
      @for (card of store.courseCards(); track card.id) {
        <li>
          <button type="button" (click)="store.selectCourse(card.id)">
            {{ card.title }}
          </button>
          — Giảng viên: {{ card.instructorName }}
        </li>
      } @empty {
        <li>Chưa có khóa học.</li>
      }
    </ul>

    @if (store.selectedDetails(); as details) {
      <article>
        <h3>{{ details.title }}</h3>
        <p>Giảng viên: {{ details.instructor.name }}</p>
        <ol>
          @for (lesson of details.lessons; track lesson.id) {
            <li>{{ lesson.title }}</li>
          } @empty {
            <li>Chưa có bài học.</li>
          }
        </ol>
      </article>
    } @else {
      <p>Chưa chọn khóa học hoặc quan hệ chưa được tải đầy đủ.</p>
    }
  `
})
export class CatalogPageComponent {
  readonly store = inject(CatalogStore);
}
~~~

Khi `store.courseCards()`/`store.selectedDetails()` đổi, Angular theo dõi Signal đọc trong template và cập nhật view phù hợp với `OnPush`. `track card.id` và `track lesson.id` dùng **identity ổn định**, không dùng `$index` khiến component row bị gắn nhầm state khi reorder.

Ở đây `CatalogStore` được provide tại chính page, nên **instance store đi theo vòng đời page**. Nếu cần giữ selection khi điều hướng qua các child views, đặt provider ở feature shell/route owner phù hợp hoặc đưa selection lên URL/NgRx; không mặc định mọi state nên là root singleton.

## 11. Cập nhật bất biến: một entity đổi, các quan hệ không bị sao chép

Một lỗi với Signals là sửa object lồng rồi đợi Angular tự nhận biết:

~~~typescript
// SAI: mutate nested data trong state hiện hành.
const state = store.state();
const teacher = state.instructors.entities['teacher-7'];
// (teacher as Instructor).name = 'Tên mới';
// Chưa gọi writableSignal.set/update; làm hỏng contract bất biến.
~~~

Ngay cả khi cố gọi `set` lại cùng reference sau mutation, mặc định Signal so sánh theo `Object.is` ở mức value; cùng reference có thể không làm consumer invalidated. Hơn nữa, mutation phá những snapshot trước đó dùng trong test, memoized selectors, undo/redo hoặc devtools.

**Hướng đúng:** tạo giá trị entity mới và thay map ở nhánh liên quan, như `renameInstructor` ở mục 10. Giữ các phần không đổi theo reference giúp những selector chuyên biệt có thể memoize hiệu quả.

~~~mermaid
flowchart LR
    OLD["State trước"]
    NEW["State sau"]
    OC["courses: cùng reference"]
    NL["lessons: cùng reference"]
    OI["instructors map cũ"]
    NI["instructors map mới"]
    OLD --> OC
    NEW --> OC
    OLD --> NL
    NEW --> NL
    OLD --> OI
    NEW --> NI
    NI --> TEACHER["teacher-7: object mới"]
~~~

**Đọc biểu đồ:** trong update tên giảng viên, `courses` và `lessons` có thể giữ tham chiếu cũ vì không bị thay. Bảng `instructors` thay reference và record `teacher-7` thay reference. Không cần deep clone mọi record trong catalog chỉ vì một trường thay đổi.

## 12. Xóa khóa học: phải có chính sách referential integrity

Giả sử người quản trị xóa `course-101`. Những bài học có `courseId='course-101'` sẽ ra sao? Enrollment của học viên thì sao?

Ba chính sách dữ liệu có thể chọn:

| Chính sách | Hành vi | Khi phù hợp |
| --- | --- | --- |
| **Restrict** | Không cho xóa nếu còn lesson/enrollment tham chiếu | Bảo toàn lịch sử, yêu cầu nghiệp vụ |
| **Cascade** | Xóa course và những dependent entities/links được quy định | Dữ liệu thật sự thuộc vòng đời course |
| **Soft delete / archive** | Giữ entity nhưng đánh dấu đã xóa/ẩn | Audit, pháp lý, đơn hàng/lịch sử cần lưu |

Trong ví dụ catalog không có bảng enrollment, ta có thể minh họa **cascade chỉ tới lessons**:

~~~typescript
// catalog-mutations.ts
import { CatalogState } from './catalog-model';

export function removeCourseWithLessons(
  state: CatalogState,
  courseId: string
): CatalogState {
  if (!state.courses.entities[courseId]) return state;

  const nextCourses = { ...state.courses.entities };
  delete nextCourses[courseId];

  const nextLessons = { ...state.lessons.entities };
  const lessonIds = state.lessons.ids.filter(id => {
    const lesson = state.lessons.entities[id];
    const shouldDelete = lesson?.courseId === courseId;
    if (shouldDelete) delete nextLessons[id];
    return !shouldDelete;
  });

  return {
    ...state,
    courses: {
      ids: state.courses.ids.filter(id => id !== courseId),
      entities: nextCourses
    },
    lessons: {
      ids: lessonIds,
      entities: nextLessons
    },
    selectedCourseId:
      state.selectedCourseId === courseId
        ? null
        : state.selectedCourseId
  };
}
~~~

**Quan trọng:** đây là một **chính sách giả định**, không phải mặc định thích hợp cho mọi nền tảng học tập. Trong sản phẩm có lịch sử đăng ký, tiến độ, hóa đơn hoặc chứng chỉ, xóa cascade enrollment có thể gây mất dữ liệu. Backend phải là nguồn sự thật cho phép xóa/không xóa và quyền thao tác. Frontend nên nhận kết quả authoritative hoặc thể hiện optimistic deletion có rollback, không coi việc xóa entity trong local Signal là đã xóa server.

### Vì sao phải cập nhật trong một state transition?

Nếu làm:

~~~typescript
// Phản ví dụ về hai cập nhật tách rời:
// courses.update(xóa course);
// lessons.update(xóa các lesson của course);
~~~

giữa hai cập nhật, selector có thể nhìn thấy lesson orphan hoặc selection trỏ tới course đã bị xóa. Với một `CatalogState` Signal thống nhất, trả về snapshot mới có cả courses, lessons và selection đã xử lý. Với NgRx, reducer cũng nên xem action xóa như **một chuyển đổi state logic** có bất biến rõ.

## 13. NgRx Entity: quản lý collection theo ID với adapter

Khi ứng dụng lớn có nhiều luồng action, Effects, feature boundaries và nhu cầu test reducer/selector, `@ngrx/entity` giúp chuẩn hóa kiểu collection.

### EntityState, adapter và reducer

~~~typescript
// courses.reducer.ts
import {
  createEntityAdapter, EntityState
} from '@ngrx/entity';
import {
  createReducer, on
} from '@ngrx/store';
import { Course } from './catalog-model';
import {
  coursesSnapshotLoaded, courseSelected, courseTitleEdited
} from './courses.actions';

export interface CoursesState extends EntityState<Course> {
  readonly selectedCourseId: string | null;
}

export const coursesAdapter = createEntityAdapter<Course>({
  selectId: course => course.id,
  sortComparer: false
});

export const initialCoursesState: CoursesState =
  coursesAdapter.getInitialState({
    selectedCourseId: null
  });

export const coursesReducer = createReducer(
  initialCoursesState,
  on(coursesSnapshotLoaded, (state, { courses }) => {
    const selected = state.selectedCourseId;
    return coursesAdapter.setAll(courses, {
      ...state,
      selectedCourseId:
        selected !== null && courses.some(c => c.id === selected)
          ? selected
          : null
    });
  }),
  on(courseSelected, (state, { id }) => ({
    ...state,
    selectedCourseId:
      id !== null && state.entities[id] ? id : null
  })),
  on(courseTitleEdited, (state, { id, title }) =>
    coursesAdapter.updateOne({
      id,
      changes: { title }
    }, state)
  )
);
~~~

Đoạn code giả định đã khai báo các actions tương ứng: `coursesSnapshotLoaded({courses})`, `courseSelected({id})` và `courseTitleEdited({id,title})`. `EntityState<T>` chứa danh sách `ids` và map `entities`; adapter cung cấp `setAll`/`upsertMany`/`updateOne`/`removeOne`, giúp giảm code thao tác collection thủ công.

**Ranh giới semantics quan trọng:**

- `setAll` có nghĩa **snapshot collection đầy đủ trong phạm vi slice đó**. Không dùng `setAll` với một trang kết quả HTTP rồi xóa mất các entity của trang trước, trừ khi đó là chủ đích.
- `upsertMany` có nghĩa merge/insert record vào collection; **không tự xóa** record vắng mặt khỏi response.
- `updateOne` chỉ thay những trường cung cấp của record có ID tương ứng; bản thân action update không xác thực quan hệ.
- `sortComparer:false` giữ thứ tự do adapter quản lý thay vì tự sort collection; nếu cần thứ tự theo domain, phải thiết kế rõ `ids`/query-order hoặc comparator.

### Selector join dữ liệu từ nhiều bảng

~~~typescript
// courses.selectors.ts
import {
  createFeatureSelector, createSelector
} from '@ngrx/store';
import {
  EntityState, createEntityAdapter
} from '@ngrx/entity';
import {
  Course, Instructor
} from './catalog-model';
import {
  coursesAdapter, CoursesState
} from './courses.reducer';

export const selectCoursesState =
  createFeatureSelector<CoursesState>('courses');

const {
  selectEntities: selectCourseEntities
} = coursesAdapter.getSelectors(selectCoursesState);

const instructorAdapter = createEntityAdapter<Instructor>();
const selectInstructorState =
  createFeatureSelector<EntityState<Instructor>>('instructors');
const { selectEntities: selectInstructorEntities } =
  instructorAdapter.getSelectors(selectInstructorState);

export const selectSelectedCourse = createSelector(
  selectCoursesState,
  selectCourseEntities,
  (state, entities) =>
    state.selectedCourseId === null
      ? null
      : entities[state.selectedCourseId] ?? null
);

export const selectSelectedCourseCard = createSelector(
  selectSelectedCourse,
  selectInstructorEntities,
  (course, instructors) =>
    course === null
      ? null
      : {
          id: course.id,
          title: course.title,
          instructorName:
            instructors[course.instructorId]?.name ??
            '(Chưa tải giảng viên)'
        }
);
~~~

Các feature keys `'courses'`/`'instructors'` trong ví dụ phải trùng với cách đăng ký NgRx feature của ứng dụng. `InstructorState` ở đây dùng một adapter để lấy selector; trong sản phẩm thật nên xuất selector từ feature giảng viên tương ứng, tránh tạo definitions không cần thiết ở từng nơi.

**Tại sao dùng `createSelector`?** NgRx selector có memoization theo input selectors. Khi những input chưa thay reference, projector không cần chạy lại. Nhưng nếu ứng dụng mutate object in-place hoặc mọi action đều thay toàn bộ reference không cần thiết, lợi ích memoization có thể giảm hoặc kết quả stale. Chuẩn hóa theo ID và update bất biến hỗ trợ việc tái sử dụng selector.

### NgRx Store và Angular Signals

~~~typescript
// Trong Angular component đã inject Store và đăng ký feature:
import { inject } from '@angular/core';
import { Store } from '@ngrx/store';
import { selectSelectedCourseCard } from './courses.selectors';

const store = inject(Store);
const selectedCard = store.selectSignal(selectSelectedCourseCard);
~~~

`selectSignal` trả Signal cho giá trị selector hiện hành. Không cần tạo thêm writable Signal rồi `effect` sao chép toàn bộ `selectedCard`; khi Store là nguồn sự thật, đọc qua selector là đủ. Với app dùng `Store.select(...)` Observable, có thể dùng `AsyncPipe` hoặc `toSignal` theo lifecycle phù hợp.

## 14. Toàn bộ snapshot, phân trang và upsert là ba thao tác khác nhau

Một trong những lỗi lớn nhất khi chuẩn hóa là **ghi đè toàn bộ bảng entity bằng response không đầy đủ**.

Ví dụ:

~~~text
t0: store đã có course-101 và course-202
t1: GET /api/courses?page=1 trả chỉ course-101
t2: code gọi coursesAdapter.setAll([course-101], state)
t3: course-202 biến mất khỏi toàn bộ store,
    dù nó chỉ không có trong page=1
~~~

**Phải phân biệt ý nghĩa response:**

| Loại response | Nghĩa dữ liệu | Phép cập nhật phù hợp |
| --- | --- | --- |
| Full snapshot của toàn bộ entity scope | Các entity vắng mặt không còn thuộc snapshot | `setAll/replaceSnapshot` nếu server thật sự bảo đảm đầy đủ |
| Trang 1 của một list query | Chỉ có ID thuộc trang 1 | `upsertMany` entity + lưu IDs của riêng query/page |
| GET chi tiết một khóa | Một entity và có thể quan hệ con | Upsert/merge có chủ đích, không xóa khóa khác |
| PATCH cập nhật tiêu đề | Một vài field của một entity | `updateOne` hoặc merge theo field |
| DELETE thành công | Entity không còn tồn tại theo chính sách server | `removeOne` và xử lý quan hệ phụ thuộc |
| WebSocket event với revision | State mới một phần | Chỉ nhận nếu revision hợp lệ và đúng identity |

### Hàm upsert thuần cho EntityTable

~~~typescript
// catalog-upsert.ts
import {
  EntityTable
} from './catalog-model';
import { indexById } from './catalog-normalize';

export function upsertById<T extends { readonly id: string }>(
  previous: EntityTable<T>,
  incoming: readonly T[]
): EntityTable<T> {
  // Validate duplicate và ID rỗng trong một batch.
  const verified = indexById(incoming);
  if (verified.ids.length === 0) return previous;

  const entities: Record<string, T | undefined> = {
    ...previous.entities
  };
  const ids = [...previous.ids];

  for (const id of verified.ids) {
    if (entities[id] === undefined) ids.push(id);
    entities[id] = verified.entities[id];
  }
  return { ids, entities };
}
~~~

Hàm này giữ record cũ không được nhắc trong `incoming`. Khi một record hiện có được gửi lại, nó thay record bằng payload mới. **Không có chính sách version ở đây**, nên nếu response cũ tới sau response mới, hàm vẫn có thể ghi đè với giá trị stale. Quyền chấp nhận response và so khớp version phải được xử lý ở **lớp orchestration hoặc reducer** (mục 16).

### Merge một DTO chi tiết vào catalog

~~~typescript
import {
  CatalogState
} from './catalog-model';
import {
  CourseDto, normalizeCourses
} from './catalog-normalize';
import { upsertById } from './catalog-upsert';

export function mergeCourseDetails(
  current: CatalogState,
  dto: CourseDto
): CatalogState {
  // Normalize riêng một course cùng những relation được cấp.
  const incoming = normalizeCourses([dto]);
  const instructorRows = incoming.instructors.ids
    .map(id => incoming.instructors.entities[id]!);
  const courseRows = incoming.courses.ids
    .map(id => incoming.courses.entities[id]!);
  const lessonRows = incoming.lessons.ids
    .map(id => incoming.lessons.entities[id]!);

  return {
    ...current,
    instructors: upsertById(current.instructors, instructorRows),
    courses: upsertById(current.courses, courseRows),
    lessons: upsertById(current.lessons, lessonRows)
  };
}
~~~

**Giả định của merge:** DTO chi tiết cung cấp những lesson xuất hiện, nhưng **không tuyên bố bài học cũ nào đã bị xóa**. Nếu endpoint có hợp đồng “`lessons` là toàn bộ danh sách bài học hiện hành của khóa này”, cần reconcile các lesson cũ **của chính khóa đó** rồi mới upsert, không xóa toàn bộ bài học của những khóa khác. Việc xóa thiếu dữ liệu trong một partial response là lỗi state modeling thường gặp.

### Query result IDs tách khỏi entity canonical

Với tìm kiếm và phân trang:

~~~typescript
interface QueryPage {
  readonly ids: readonly string[];
  readonly status: 'idle' | 'loading' | 'success' | 'error';
  readonly errorMessage?: string;
  readonly loadedAtMs?: number;
}

interface CatalogQueryCache {
  readonly pages: Readonly<Record<string, QueryPage | undefined>>;
}

function queryKey(input: {
  readonly tenantId: string;
  readonly q: string;
  readonly page: number;
  readonly sort: 'recent' | 'title';
}): string {
  return JSON.stringify([
    input.tenantId,
    input.q.trim().toLowerCase(),
    input.page,
    input.sort
  ]);
}
~~~

`pages[key].ids` chỉ là **danh sách kết quả của một truy vấn**, còn `courses.entities` giữ entity canonical. Một entity có thể xuất hiện ở nhiều query/page mà không bị nhân bản record. Nếu server có phân trang đổi thứ tự sau mutation, các query IDs có thể stale; cần invalidation/revalidation theo chính sách của ứng dụng.

## 15. Tách entity state khỏi trạng thái HTTP và selection

Đừng dùng mỗi `courses.ids.length === 0` để kết luận “chưa tải”, “đã tải mà rỗng” hay “HTTP lỗi”. Đó là ba trạng thái khác nhau.

~~~typescript
type LoadStatus = 'idle' | 'loading' | 'success' | 'error';

interface EntityLoadState {
  readonly status: LoadStatus;
  readonly activeRequestId: string | null;
  readonly errorMessage: string | null;
}
~~~

Trong một màn hình chi tiết, lựa chọn `selectedCourseId` có thể **đến trước entity**: người dùng điều hướng trực tiếp tới `/courses/course-303`, nhưng bảng `courses.entities` chưa có record. Không nên bắt route selection về null chỉ vì record chưa được tải. Phân biệt:

1. **Route intent:** `requestedCourseId = 'course-303'` — định danh người dùng yêu cầu xem.
2. **Entity cache:** `courses.entities['course-303']` — có thể chưa tồn tại.
3. **Request status:** `loading/error/success` cho ID hoặc query hiện hành.
4. **View model:** chỉ render Course/Instructor/Lessons đầy đủ sau khi lookup hợp lệ.

Ví dụ state rõ nghĩa:

~~~typescript
interface CourseDetailsPageState {
  readonly requestedCourseId: string | null;
  readonly request: {
    readonly status: LoadStatus;
    readonly requestId: string | null;
    readonly error: string | null;
  };
}
~~~

Nếu không tách “ID đang được yêu cầu” khỏi “ID đã có trong cache”, một component có thể không gửi được HTTP cho route mới vì hàm `selectCourse` từ chối mọi ID chưa có entity. Store mẫu ở mục 10 chỉ là **catalog đã tải** và chấp nhận chọn những record hiện có; màn hình deep link cần mở rộng state như trên hoặc giữ route param làm nguồn intent.

### Không lưu dư các cờ được dẫn xuất

~~~typescript
// Dư thừa dễ sai:
// status = 'loading'; isLoading = false; hasError = true.

const isLoading = computed(() =>
  requestState().status === 'loading'
);
~~~

Trong đó `requestState` là một Signal đã được cung cấp ở component/facade. Nếu `isLoading` hoàn toàn suy ra từ `status`, nên dùng `computed`/selector thay vì một writable field khác có thể bất nhất. Mức độ tách state phụ thuộc nghiệp vụ: “đang reload và vẫn có dữ liệu cũ” có thể cần status hoặc freshness rõ hơn một boolean.

## 16. RxJS/HttpClient: kết quả cũ không được ghi đè state mới

Chuẩn hóa giúp sửa một giảng viên ở một nơi, **nhưng không tự giải quyết thứ tự response HTTP**.

Giả sử:

~~~text
t0: route chọn course-101; HTTP A bắt đầu.
t1: route đổi sang course-202; HTTP B bắt đầu.
t2: B trả dữ liệu mới, người dùng thấy course-202.
t3: A trả muộn và một subscriber cũ gọi replaceSnapshot([A]).
t4: course-202 biến mất hoặc UI nhảy lại A.
~~~

Đây là lỗi **quyền ghi theo yêu cầu**, không chỉ là lỗi dữ liệu lồng nhau.

### Mẫu switchMap theo route intent

~~~typescript
// course-detail-load.ts
import { HttpClient } from '@angular/common/http';
import {
  Observable, catchError, concat, distinctUntilChanged,
  map, of, switchMap
} from 'rxjs';
import {
  CourseDto
} from './catalog-normalize';

export type DetailEvent =
  | { kind: 'idle' }
  | { kind: 'loading'; id: string }
  | { kind: 'success'; id: string; dto: CourseDto }
  | { kind: 'error'; id: string; message: string };

export function loadCourseDetails(
  requestedId$: Observable<string | null>,
  http: HttpClient
): Observable<DetailEvent> {
  return requestedId$.pipe(
    distinctUntilChanged(),
    switchMap(id => {
      if (id === null) {
        return of<DetailEvent>({ kind: 'idle' });
      }

      return concat(
        of<DetailEvent>({ kind: 'loading', id }),
        http.get<CourseDto>(
          '/api/courses/' + encodeURIComponent(id)
        ).pipe(
          map((dto): DetailEvent => ({ kind: 'success', id, dto })),
          catchError(() => of<DetailEvent>({
            kind: 'error',
            id,
            message: 'Không tải được khóa học.'
          }))
        )
      );
    })
  );
}
~~~

Một component/facade có thể consume event này:

~~~typescript
// Snippet đặt trong owner có http, requestedId$, destroyRef,
// catalogState Signal và detailLoadState Signal đã khai báo.
import {
  takeUntilDestroyed
} from '@angular/core/rxjs-interop';
import {
  mergeCourseDetails
} from './catalog-upsert';

loadCourseDetails(requestedId$, http).pipe(
  takeUntilDestroyed(destroyRef)
).subscribe(event => {
  switch (event.kind) {
    case 'idle':
      detailLoadState.set({ kind: 'idle' });
      return;
    case 'loading':
      detailLoadState.set({ kind: 'loading', id: event.id });
      return;
    case 'error':
      detailLoadState.set({
        kind: 'error', id: event.id, message: event.message
      });
      return;
    case 'success':
      catalogState.update(state =>
        mergeCourseDetails(state, event.dto)
      );
      detailLoadState.set({ kind: 'success', id: event.id });
      return;
  }
});
~~~

Đoạn consumer là **mẫu cách sử dụng**; các Signal/Observable và kiểu `detailLoadState` phải được khai báo tương ứng trong component/service thật. `takeUntilDestroyed` hủy theo vòng đời owner; `switchMap` hủy inner HTTP khi route ID đổi **trong cùng owner**. Hai trục hủy này khác nhau.

**Quan trọng:** đoạn consumer minh họa hai Signal riêng nên có thể tạo một khoảng quan sát giữa update entity và update request status. Nếu giao diện cần **một snapshot tuyệt đối nhất quán**, đưa cả normalized entities và request status vào **một state transition** trong một facade/NgRx reducer. Tránh template đọc đồng thời hai nguồn writable mà không có hợp đồng nhất quán.

### Dùng HTTP cancellation đúng phạm vi

`HttpClient.get` thường là cold Observable; khi `switchMap` unsubscribe inner A, Angular có thể abort request A phía client. Điều đó giúp A **không phát success vào subscription này**, nhưng **không chứng minh máy chủ ngừng xử lý**, không tự hủy một Promise/SDK chạy bên ngoài Observable và không ngăn một writer độc lập khác ghi cache.

Đối với GET theo lựa chọn mới nhất, `switchMap` là chính sách hợp lý. Đối với POST/PUT/DELETE, **không dùng `switchMap` vô điều kiện** nếu mỗi thao tác ghi phải được hoàn tất hoặc đối soát; server có thể đã commit dù browser unsubscribe.

## 17. RequestId, revision và generation guard cho nhiều writer

`switchMap` bảo vệ một đường subscription, nhưng ứng dụng có thể đồng thời có:

- Effect A tải danh sách.
- Effect B tải chi tiết cùng entity.
- WebSocket cập nhật giảng viên.
- SDK Promise không hỗ trợ abort.
- Một optimistic edit của người dùng.

Nếu mọi writer ghi vào `courses.entities` mà không phân biệt version, **response đến sau không đồng nghĩa mới hơn**.

### Bảo vệ điểm ghi bằng request ID

~~~typescript
interface DetailLoadTracker {
  readonly activeCourseId: string | null;
  readonly activeRequestId: string | null;
  readonly status: 'idle' | 'loading' | 'success' | 'error';
}

interface DetailSucceeded {
  readonly courseId: string;
  readonly requestId: string;
  readonly dto: CourseDto;
}

function acceptDetailResponse(
  tracker: DetailLoadTracker,
  response: DetailSucceeded
): boolean {
  return tracker.activeCourseId === response.courseId &&
    tracker.activeRequestId === response.requestId;
}
~~~

Khi bắt đầu request mới, owner tạo **requestId duy nhất trong phạm vi xử lý** và lưu trong tracker; callback/NgRx action success mang lại **chính requestId đó**, không tự tạo một ID khác. Chỉ khi `acceptDetailResponse(...)` true mới được merge DTO vào entity store. Sau đó nên cập nhật tracker và entities **atomically** nếu chúng nằm trong cùng state.

### Vì sao so mỗi ID entity chưa đủ?

~~~text
t0: Request A1 cho course-101 bắt đầu.
t1: Request B  cho course-202 bắt đầu.
t2: Request A2 cho course-101 mới bắt đầu.
t3: A1 trả về muộn.

currentCourseId === 'course-101' là true,
nhưng A1 KHÔNG phải yêu cầu A2 và không có quyền ghi.
~~~

Trường hợp **A → B → A** yêu cầu phân biệt **thế hệ yêu cầu**, không chỉ giá trị route ID. Với WebSocket/server push, có thể cần revision tăng dần từ backend để biết bản nào mới hơn; chỉ một requestId phía client không bảo vệ đủ khi update đến từ nhiều loại source.

### Chặn Promise/SDK không thể abort

~~~typescript
// latest-course-writer.ts
import { CourseDto } from './catalog-normalize';

export class LatestCourseWriter {
  private generation = 0;
  private active = true;

  constructor(
    private readonly sdk: {
      lookup(id: string): Promise<CourseDto>;
    },
    private readonly apply: (dto: CourseDto) => void
  ) {}

  async select(id: string): Promise<void> {
    const myGeneration = ++this.generation;
    try {
      const dto = await this.sdk.lookup(id);
      if (!this.active || myGeneration !== this.generation) {
        return;
      }
      this.apply(dto);
    } catch {
      if (!this.active || myGeneration !== this.generation) {
        return;
      }
      // Báo lỗi của yêu cầu hiện hành qua một state channel riêng.
    }
  }

  destroy(): void {
    this.active = false;
    this.generation++;
  }
}
~~~

Class này là adapter minh họa. Ứng dụng Angular có thể gọi `destroy()` từ `DestroyRef.onDestroy`. **Guard chỉ bảo vệ callback `this.apply`**, không dừng Promise/SDK và không chặn side effect mà SDK tự thực hiện bên trong. Nếu SDK cho phép abort, nên truyền cancellation token vào nó thay vì chỉ bỏ kết quả muộn.

## 18. Cập nhật optimistic và ánh xạ ID tạm → ID server

Một người dùng tạo khóa học mới khi offline hoặc khi POST chưa trả. UI có thể tạm tạo:

~~~typescript
const temporaryId = 'temp:client-83';
// Sau POST thành công, server trả 'course-303'.
~~~

Nếu chỉ sửa `courses.entities['temp:client-83'].id` thành `'course-303'` mà **không đổi key map và mọi tham chiếu**, state sẽ mâu thuẫn:

~~~text
entities['temp:client-83'].id === 'course-303'
ids vẫn chứa 'temp:client-83'
lessons[].courseId vẫn là 'temp:client-83'
selectedCourseId vẫn là 'temp:client-83'
~~~

Khi server xác nhận ID thật, phép chuyển identity phải **atomic** trên những nơi tham chiếu:

~~~typescript
// catalog-optimistic.ts
import {
  CatalogState, Course
} from './catalog-model';

export function replaceTemporaryCourseId(
  current: CatalogState,
  temporaryId: string,
  confirmed: Course
): CatalogState {
  if (!current.courses.entities[temporaryId]) return current;
  if (current.courses.entities[confirmed.id] &&
      confirmed.id !== temporaryId) {
    throw new Error('Server ID đã tồn tại, cần giải quyết xung đột');
  }

  const courseEntities = { ...current.courses.entities };
  delete courseEntities[temporaryId];
  courseEntities[confirmed.id] = confirmed;

  const lessonEntities = { ...current.lessons.entities };
  for (const lessonId of current.lessons.ids) {
    const lesson = lessonEntities[lessonId];
    if (lesson?.courseId === temporaryId) {
      lessonEntities[lessonId] = {
        ...lesson, courseId: confirmed.id
      };
    }
  }

  return {
    ...current,
    courses: {
      ids: current.courses.ids.map(id =>
        id === temporaryId ? confirmed.id : id
      ),
      entities: courseEntities
    },
    lessons: {
      ...current.lessons,
      entities: lessonEntities
    },
    selectedCourseId:
      current.selectedCourseId === temporaryId
        ? confirmed.id
        : current.selectedCourseId
  };
}
~~~

Đoạn ví dụ chỉ bao gồm **CatalogState gồm courses, lessons và selectedCourseId**. Nếu còn Enrollment, query results, router URL hoặc selection ở nơi khác trỏ tới temporary ID, **phải remap chúng theo cùng hợp đồng**. Không được gọi code này là đã hoàn chỉnh cho mọi state của ứng dụng.

**Không dùng ID tạm chỉ dựa trên array index**; cần ID tạm duy nhất trong phiên thao tác. Khi POST thất bại, domain phải quy định rollback, giữ bản nháp offline hay cho retry. Trong trường hợp nhiều update optimistic chồng lên nhau, rollback nguyên snapshot cũ có thể ghi đè edit mới hơn; nên quản lý transaction/revision hoặc inverse patch theo đúng lệnh.

## 19. Đồng bộ backend có revision: thứ tự response không phải độ mới

Giả sử server gửi:

~~~typescript
// catalog-version.ts
export interface VersionedCourse {
  readonly id: string;
  readonly title: string;
  readonly revision: number;
}
~~~

Nếu cùng entity có hai bản:

~~~text
HTTP A gửi về revision = 12 ở t = 500 ms.
WebSocket B gửi revision = 13 ở t = 400 ms.

Response A đến SAU nhưng CŨ HƠN.
~~~

Một phép upsert tối giản có thể kiểm tra revision:

~~~typescript
export function acceptVersionedCourse(
  current: VersionedCourse | undefined,
  incoming: VersionedCourse
): VersionedCourse {
  if (current && incoming.revision < current.revision) {
    return current;
  }
  if (current && incoming.revision === current.revision) {
    // Hợp đồng ví dụ: cùng revision phải tương đương.
    if (current.title !== incoming.title) {
      throw new Error('Một revision có hai nội dung khác nhau');
    }
    return current;
  }
  return incoming;
}
~~~

**Giả định:** `revision` tăng đơn điệu theo **cùng entity tại server authoritative**. Nếu nguồn không có revision như vậy, so số không giải quyết xung đột được. Với mutation dùng ETag/version, server cần kiểm tra điều kiện cập nhật để tránh lost update; frontend không thể thay thế kiểm soát đồng thời ở backend.

## 20. Kiểm thử chuẩn hóa bằng hàm thuần

Vì `normalizeCourses` không phụ thuộc Angular, có thể test mà không khởi động `TestBed`. Bộ test cần xác nhận **chỉ một instructor record**, quan hệ đúng và lỗi dữ liệu bị phát hiện.

~~~typescript
// catalog-normalize.spec.ts
import {
  CourseDto, normalizeCourses
} from './catalog-normalize';

const payload: readonly CourseDto[] = [
  {
    id: 'course-101',
    title: 'Angular Signals',
    instructor: { id: 'teacher-7', name: 'Minh' },
    lessons: [
      { id: 'lesson-2', title: 'Computed', position: 2 },
      { id: 'lesson-1', title: 'Signal cơ bản', position: 1 }
    ]
  },
  {
    id: 'course-202',
    title: 'RxJS trong Angular',
    instructor: { id: 'teacher-7', name: 'Minh' },
    lessons: [
      { id: 'lesson-3', title: 'Observable', position: 1 }
    ]
  }
];

describe('normalizeCourses', () => {
  it('chỉ lưu một record cho giảng viên dùng chung', () => {
    const data = normalizeCourses(payload);

    expect(data.instructors.ids).toEqual(['teacher-7']);
    expect(data.courses.ids).toEqual([
      'course-101', 'course-202'
    ]);
    expect(data.courses.entities['course-101']?.instructorId)
      .toBe('teacher-7');
    expect(data.courses.entities['course-202']?.instructorId)
      .toBe('teacher-7');
    expect(data.lessons.entities['lesson-1']?.courseId)
      .toBe('course-101');
    expect(data.lessons.entities['lesson-3']?.courseId)
      .toBe('course-202');
  });

  it('phát hiện course ID trùng trong một snapshot', () => {
    expect(() => normalizeCourses([
      payload[0], payload[0]
    ])).toThrowError(/ID trùng/);
  });

  it('không âm thầm hợp nhất hai phiên bản giảng viên mâu thuẫn', () => {
    const conflicting: CourseDto = {
      ...payload[1],
      instructor: {
        id: 'teacher-7',
        name: 'Tên khác'
      }
    };
    expect(() => normalizeCourses([
      payload[0], conflicting
    ])).toThrowError(/mâu thuẫn/);
  });

  it('không cho hai khóa học dùng cùng một lesson ID', () => {
    const conflicting: CourseDto = {
      ...payload[1],
      lessons: [
        { id: 'lesson-1', title: 'Bản khác', position: 1 }
      ]
    };
    expect(() => normalizeCourses([
      payload[0], conflicting
    ])).toThrowError(/ID trùng/);
  });
});
~~~

Các test có ý nghĩa hơn việc chỉ so độ dài mảng: chúng kiểm tra **identity chia sẻ** và **khóa ngoại**. Nếu hệ thống cho phép hai snapshot không đầy đủ cung cấp giảng viên cùng ID nhưng khác tên theo revision, policy là **merge có version**, không dùng thẳng `normalizeCourses` theo chính sách strict cho một tập hợp DTO mâu thuẫn.

### Test khóa đặc biệt không phá object index

~~~typescript
import { indexById } from './catalog-normalize';

it('ID là tên thuộc tính đặc biệt vẫn được lưu đúng', () => {
  const table = indexById([
    { id: '__proto__', label: 'Giá trị có ID đặc biệt' },
    { id: 'constructor', label: 'Giá trị thứ hai' }
  ]);
  expect(table.ids).toEqual(['__proto__', 'constructor']);
  expect(table.entities['__proto__']?.label)
    .toBe('Giá trị có ID đặc biệt');
  expect(table.entities['constructor']?.label)
    .toBe('Giá trị thứ hai');
});
~~~

Đây là test về **hình thức index phía client**, không khuyến khích backend cho phép ID tùy tiện. Trong môi trường có yêu cầu bảo mật hoặc định dạng ID cụ thể, nên validate giới hạn ký tự/độ dài trước khi chuẩn hóa. Không dùng một object thường với assignment không kiểm soát cho ID từ nguồn không tin cậy.

## 21. Kiểm thử selector và cập nhật bất biến với Signals

Tạo store rồi đưa payload của mục 20 vào, chọn một khóa học và cập nhật giảng viên:

~~~typescript
// catalog-store.spec.ts
import { TestBed } from '@angular/core/testing';
import { CatalogStore } from './catalog-store';
import { CourseDto } from './catalog-normalize';

const sample: readonly CourseDto[] = [
  {
    id: 'course-101',
    title: 'Angular Signals',
    instructor: { id: 'teacher-7', name: 'Minh' },
    lessons: [
      { id: 'lesson-2', title: 'Computed', position: 2 },
      { id: 'lesson-1', title: 'Signal cơ bản', position: 1 }
    ]
  },
  {
    id: 'course-202',
    title: 'RxJS',
    instructor: { id: 'teacher-7', name: 'Minh' },
    lessons: []
  }
];

describe('CatalogStore', () => {
  beforeEach(() => {
    TestBed.configureTestingModule({
      providers: [CatalogStore]
    });
  });

  it('đổi tên instructor một lần cập nhật mọi view join theo ID', () => {
    const store = TestBed.inject(CatalogStore);
    store.replaceSnapshot(sample);
    expect(store.selectCourse('course-101')).toBeTrue();
    const before = store.state();

    expect(store.selectedDetails()?.instructor.name).toBe('Minh');
    expect(store.courseCards().map(card => card.instructorName))
      .toEqual(['Minh', 'Minh']);

    expect(store.renameInstructor('teacher-7', 'Minh Nguyễn'))
      .toBeTrue();
    const after = store.state();

    expect(after).not.toBe(before);
    expect(after.instructors).not.toBe(before.instructors);
    expect(after.courses).toBe(before.courses);
    expect(after.lessons).toBe(before.lessons);
    expect(before.instructors.entities['teacher-7']?.name)
      .toBe('Minh'); // Snapshot cũ không bị mutate.
    expect(store.selectedDetails()?.instructor.name)
      .toBe('Minh Nguyễn');
    expect(store.courseCards().map(card => card.instructorName))
      .toEqual(['Minh Nguyễn', 'Minh Nguyễn']);
  });

  it('join bài học theo đúng course và sort theo position', () => {
    const store = TestBed.inject(CatalogStore);
    store.replaceSnapshot(sample);
    store.selectCourse('course-101');

    expect(store.selectedDetails()?.lessons.map(lesson => lesson.id))
      .toEqual(['lesson-1', 'lesson-2']);
    store.selectCourse('course-202');
    expect(store.selectedDetails()?.lessons).toEqual([]);
  });

  it('selection là ID; snapshot mới xóa entity thì reset selection', () => {
    const store = TestBed.inject(CatalogStore);
    store.replaceSnapshot(sample);
    expect(store.selectCourse('course-101')).toBeTrue();

    store.replaceSnapshot([sample[1]]);
    expect(store.selectedCourseId()).toBeNull();
    expect(store.selectedDetails()).toBeNull();
    expect(store.selectCourse('course-101')).toBeFalse();
  });
});
~~~

**Điểm đáng kiểm tra:** `after.courses === before.courses` chứng minh update tên giảng viên không clone/ghi đè collection khóa học. Trong khi đó, selector join từ `instructorId` vẫn nhìn thấy tên mới. Đây là lợi ích thực tế của state chuẩn hóa kết hợp immutable update.

### Test riêng cho xóa khóa học

~~~typescript
import { normalizeCourses } from './catalog-normalize';
import { removeCourseWithLessons } from './catalog-mutations';

it('cascade lesson theo khóa và xóa selection atomically', () => {
  const normalized = normalizeCourses(sample);
  const before = {
    ...normalized,
    selectedCourseId: 'course-101'
  };

  const after = removeCourseWithLessons(before, 'course-101');
  expect(after.courses.entities['course-101']).toBeUndefined();
  expect(after.courses.entities['course-202']).toBeDefined();
  expect(after.lessons.entities['lesson-1']).toBeUndefined();
  expect(after.lessons.entities['lesson-2']).toBeUndefined();
  expect(after.selectedCourseId).toBeNull();

  // Không xóa teacher-7: course-202 vẫn đang tham chiếu.
  expect(after.instructors.entities['teacher-7']).toBeDefined();
  expect(before.courses.entities['course-101']).toBeDefined();
  expect(before.lessons.entities['lesson-1']).toBeDefined();
});
~~~

Trong ứng dụng có `Enrollment`, test phải bổ sung assert theo chính sách restrict/soft-delete/cascade **được nghiệp vụ phê duyệt**. Không tự dùng một hàm xóa local để quyết định xóa lịch sử học tập server.

## 22. Test HTTP: switchMap bảo vệ nguồn ghi entity

Test này dùng `HttpTestingController` để kiểm tra **request theo ID**. Chuyển từ A sang B trước khi A hoàn tất phải hủy request A phía client và chỉ phát event success B.

~~~typescript
import {
  HttpClient, provideHttpClient
} from '@angular/common/http';
import {
  HttpTestingController, provideHttpClientTesting
} from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import { Subject } from 'rxjs';
import { CourseDto } from './catalog-normalize';
import { loadCourseDetails } from './course-detail-load';

it('route đổi A → B thì HTTP A bị hủy', () => {
  TestBed.configureTestingModule({
    providers: [
      provideHttpClient(),
      provideHttpClientTesting()
    ]
  });
  const http = TestBed.inject(HttpClient);
  const testing = TestBed.inject(HttpTestingController);
  const requestedId$ = new Subject<string | null>();
  const receivedIds: string[] = [];

  const subscription = loadCourseDetails(requestedId$, http)
    .subscribe(event => {
      if (event.kind === 'success') {
        receivedIds.push(event.id);
      }
    });

  requestedId$.next('course-101');
  const first = testing.expectOne('/api/courses/course-101');

  requestedId$.next('course-202');
  expect(first.cancelled).toBeTrue();
  const second = testing.expectOne('/api/courses/course-202');

  const response: CourseDto = {
    id: 'course-202',
    title: 'RxJS',
    instructor: { id: 'teacher-7', name: 'Minh' },
    lessons: []
  };
  second.flush(response);
  expect(receivedIds).toEqual(['course-202']);

  subscription.unsubscribe();
  testing.verify({ ignoreCancelled: true });
});
~~~

Test này chỉ chứng minh hủy và emission ở **client testing backend**. Nó không khẳng định request A đã bị server từ chối, hay một SDK bên ngoài `HttpClient` đã dừng side effect. Đừng dựa vào `testing.verify({ignoreCancelled:true})` một mình: phải assert `first.cancelled` cho request cần kiểm chứng.

### NgRx reducer: test stale request ID ngay ở điểm commit

Reducer có thể kiểm tra `requestId` trước khi nhận entity payload:

~~~typescript
// Pseudocode reducer helper cho một detail-load state.
interface DetailState {
  readonly activeCourseId: string | null;
  readonly activeRequestId: string | null;
  readonly title: string | null;
}

function onDetailSucceeded(
  state: DetailState,
  action: {
    courseId: string;
    requestId: string;
    title: string;
  }
): DetailState {
  if (state.activeCourseId !== action.courseId ||
      state.activeRequestId !== action.requestId) {
    return state;
  }
  return { ...state, title: action.title };
}

it('cũ A1 không ghi đè A2 trong chuỗi A → B → A', () => {
  const current: DetailState = {
    activeCourseId: 'course-101',
    activeRequestId: 'A2',
    title: null
  };

  const afterA1 = onDetailSucceeded(current, {
    courseId: 'course-101',
    requestId: 'A1',
    title: 'Bản cũ'
  });
  expect(afterA1).toBe(current);

  const afterA2 = onDetailSucceeded(current, {
    courseId: 'course-101',
    requestId: 'A2',
    title: 'Bản mới'
  });
  expect(afterA2.title).toBe('Bản mới');
});
~~~

Đây là **kiểm thử logic quyền ghi**, không phải ví dụ reducer đầy đủ gồm entities. Trong reducer thật, hãy kiểm tra request ID **trước khi upsert các entity và quan hệ**, sau đó cập nhật entity tables và load state trong cùng transition.

## 23. Test optimistic remap và version gate

~~~typescript
import {
  replaceTemporaryCourseId
} from './catalog-optimistic';
import { indexById } from './catalog-normalize';
import { acceptVersionedCourse } from './catalog-version';

it('remap ID tạm và mọi lesson reference trong một snapshot', () => {
  const old = {
    instructors: indexById([
      { id: 'teacher-7', name: 'Minh' }
    ]),
    courses: indexById([
      {
        id: 'temp:1',
        title: 'Bản nháp',
        instructorId: 'teacher-7'
      }
    ]),
    lessons: indexById([
      {
        id: 'lesson-draft',
        courseId: 'temp:1',
        title: 'Giới thiệu',
        position: 1
      }
    ]),
    selectedCourseId: 'temp:1'
  };

  const next = replaceTemporaryCourseId(old, 'temp:1', {
    id: 'course-303',
    title: 'Bản nháp',
    instructorId: 'teacher-7'
  });

  expect(next.courses.entities['temp:1']).toBeUndefined();
  expect(next.courses.entities['course-303']).toBeDefined();
  expect(next.courses.ids).toEqual(['course-303']);
  expect(next.lessons.entities['lesson-draft']?.courseId)
    .toBe('course-303');
  expect(next.selectedCourseId).toBe('course-303');

  expect(old.selectedCourseId).toBe('temp:1');
  expect(old.lessons.entities['lesson-draft']?.courseId)
    .toBe('temp:1');
});

it('không nhận revision thấp hơn dù response đến sau', () => {
  const current = {
    id: 'course-101',
    title: 'Tên mới',
    revision: 13
  };
  const stale = {
    id: 'course-101',
    title: 'Tên cũ',
    revision: 12
  };

  expect(acceptVersionedCourse(current, stale)).toBe(current);
});
~~~

Những helper được export từ các module minh họa tương ứng. Đây là những **test độc lập ở tầng mô hình**, không cần TestBed hay HTTP. Chúng bắt lỗi quan trọng: key map/ID nội bộ đã đổi nhưng relation vẫn trỏ về ID tạm.

## 24. Chuẩn hóa không có nghĩa luôn chia nhỏ mọi object

Chuẩn hóa có ích khi một entity:

- Được tham chiếu từ **nhiều vị trí** trong ứng dụng.
- Có **identity ổn định** và thường xuyên được cập nhật độc lập.
- Được load từ **nhiều endpoint, trang hoặc nguồn event**.
- Cần selection, optimistic update, caching hoặc reducer theo ID.
- Có quan hệ một–nhiều/nhiều–nhiều và cần bảo vệ tính nhất quán.

Nhưng không phải mọi object đều cần một bảng riêng.

| Loại dữ liệu | Chuẩn hóa theo ID? | Lý do |
| --- | --- | --- |
| Course, Instructor được nhiều màn hình chia sẻ | Thường **nên** | Cần một nguồn canonical và join ổn định |
| Enrollment giữa Learner và Course | Thường **nên** | Quan hệ có identity và metadata riêng |
| Một dialog xác nhận mở/đóng | Thường **không** | Một boolean cục bộ không phải entity |
| Một field `title` đang được chỉnh sửa trong form | Thường **không** cần tách map | Bản draft thuộc vòng đời form |
| Một địa chỉ giao hàng chỉ thuộc một order, không chia sẻ | **Tùy** | Có thể giữ value object lồng nếu không có identity độc lập |
| Dữ liệu view model chỉ để render một component | Không làm canonical store riêng | Nên derive từ source |
| Một cây menu thuần hiển thị, không thay đổi | Có thể giữ nested | Độ đơn giản quan trọng hơn chi phí normalize/join |
| Danh sách kết quả search có cùng Course ở nhiều trang | Lưu **IDs theo query**, entities theo ID | Không nhân bản record Course |

**Chuẩn hóa có chi phí:** thêm map, phép join, các bất biến tham chiếu và cách xử lý partial loading. Nếu một object nested có vòng đời đúng bằng cha, không được chia sẻ và không có cập nhật độc lập, việc tách nó ra một entity riêng có thể chỉ tăng độ phức tạp.

**Nguyên tắc cân bằng:** chuẩn hóa **identity và quan hệ có giá trị nghiệp vụ**, không chuẩn hóa mọi trường scalar hoặc mọi object chỉ vì đã nhìn thấy `@ngrx/entity`.

## 25. Hiệu năng: giảm duplication nhưng vẫn phải thiết kế selectors

Lưu entity theo ID không tự động làm mọi thao tác rẻ:

| Thao tác | Chi phí điển hình | Ghi chú |
| --- | --- | --- |
| Lookup `entities[id]` | Gần `O(1)` trung bình | Cần xử lý undefined |
| Upsert một record vào object map | Copy map `O(N)` với immutable spread | Có thể dùng adapter/structural sharing; đo khi N lớn |
| Join lessons bằng cách quét tất cả `lessons.ids` | `O(L)` trước khi sort | Có thể duy trì index theo Course |
| Sort `k` lesson cho một course | `O(k log k)` | Giữ thứ tự canonical nếu sort thường xuyên |
| Render danh sách hàng nghìn rows | Phụ thuộc số view nodes và change detection | `@for track id`, phân trang/virtual scroll |
| Memoized NgRx selector | Tránh projector khi inputs giữ reference | Phụ thuộc immutable updates và selector boundaries |
| Angular computed | Cache kết quả đến khi dependency invalidated | Không tự phân biệt thay đổi nhỏ trong một object lớn |

### Tránh một giant state Signal cho tất cả interaction

Ở `CatalogStore` mục 10, cả `courseCards` và `selectedDetails` đọc cùng `this.writable()`. Khi bất kỳ trường nào trong root state đổi, các computed liên quan có thể **bị invalidated** rồi đánh giá lại khi được đọc. Với dataset nhỏ điều này thường chấp nhận được; với ứng dụng lớn:

- Chia state thành slices `instructors`, `courses`, `lessons`, `selection` nếu có lý do.
- Dùng selector chuyên biệt theo ID, thay vì join toàn bảng cho một detail view.
- Giữ references của các bảng không đổi khi cập nhật bảng khác.
- Cân nhắc cache/index dẫn xuất cho quan hệ hay truy vấn đắt tiền.
- Test hiệu năng ở dữ liệu lớn thực tế trước khi thêm cơ chế cache thủ công.

### Khi nào index dẫn xuất có thể trở nên sai?

Giả sử lưu cả:

~~~typescript
interface CourseIndexes {
  readonly lessonIdsByCourseId:
    Readonly<Record<string, readonly string[] | undefined>>;
}
~~~

Nếu chuyển bài học từ `course-101` sang `course-202` mà chỉ sửa `lesson.courseId`, index cũ không còn đúng. Do đó, index dẫn xuất phải:

1. **Được tính bằng selector** từ bảng canonical; hoặc
2. **Được cập nhật cùng transaction** với bảng entity bằng một reducer/facade duy nhất.

Không để các component độc lập vừa sửa `Lesson` vừa tự sửa `lessonIdsByCourseId`; việc phân tán writer tạo lỗi mà chuẩn hóa ban đầu muốn tránh.

## 26. Checklist bất biến khi thiết kế relational state

Trước khi chấp nhận một payload hoặc mutation:

1. **Identity:** mỗi entity có ID ổn định, đúng scope tenant/user và đúng loại bảng chưa?
2. **Dữ liệu trùng:** cùng ID xuất hiện hai lần có được kiểm tra/merge theo version không?
3. **Quan hệ:** foreign key thiếu có nghĩa “chưa tải” hay “dữ liệu sai”? Policy đã rõ chưa?
4. **Danh sách:** `ids` có trùng hoặc chứa ID không tồn tại trong `entities` không?
5. **Thứ tự:** có cần thứ tự từ server, `position` hay query-specific sort không?
6. **Nguồn canonical:** thông tin Instructor/Course có bị copy vào nhiều writable objects không?
7. **View model:** quan hệ được join qua selector/`computed` hay lưu dư một bản thứ hai?
8. **Immutable update:** chỉ đổi nhánh cần thiết, không mutate snapshot cũ?
9. **Xóa:** có policy restrict/cascade/soft delete đúng nghiệp vụ và đúng backend không?
10. **Partial response:** đang `setAll` một trang dữ liệu hay `upsert` đúng phạm vi?
11. **Async status:** có phân biệt chưa tải, tải thành công rỗng, lỗi và dữ liệu stale không?
12. **Stale writer:** response có gắn requestId/revision/tenant để kiểm tra quyền ghi không?
13. **Mutation optimistic:** ID tạm, rollback, concurrency và cache invalidation đã xử lý chưa?
14. **Lifecycle:** subscription HTTP có teardown khi ID đổi hoặc owner bị hủy không?
15. **Test:** đã kiểm tra số entity, khóa ngoại, selector join, thứ tự, deletion và A → B → A chưa?
16. **Bảo mật:** state của tenant/user trước có bị giữ sau khi identity thay đổi không?

### Hộp kiểm nhanh khi debug giao diện stale

~~~text
Giao diện đang hiện tên giảng viên cũ?
  ├─ Có nhiều bản sao Instructor cùng ID trong các Course objects?
  ├─ Selector có thực sự đọc bảng instructors canonical?
  ├─ Reducer/Signal update có tạo reference mới đúng cách?
  ├─ Một HTTP/WebSocket response cũ có ghi đè record không?
  ├─ Query cache đang giữ ID đúng nhưng entity data stale?
  └─ Component row có track theo ID ổn định hay theo index?
~~~

Chỉ khi tìm đúng tầng gây lỗi mới chọn cách sửa phù hợp: normalize entity, sửa selector, đặt revision guard, xử lý cache invalidation hay thay `track` của template.

## 27. Các lỗi thiết kế thường gặp

| Sai lầm | Vì sao nguy hiểm | Hướng xử lý |
| --- | --- | --- |
| Lưu cả `selectedCourseId` lẫn writable `selectedCourse` | Hai nguồn có thể bất đồng | Chỉ lưu ID, derive record theo ID |
| Nhúng Instructor hoàn chỉnh vào từng Course trong store | Một update cần sửa nhiều nơi | Bảng Instructor riêng, `instructorId` |
| Dùng array index như entity ID | Reorder/filter làm lệch identity | Dùng ID backend |
| ID chỉ unique trong tenant nhưng cache không phân vùng | Trộn dữ liệu nhiều tenant | Scope ID và cache key |
| `Record<string,T>` rồi tin lookup luôn tồn tại | Runtime có thể undefined | Khai báo index có undefined và guard |
| Object index chịu ID không tin cậy không có biện pháp | Prototype-key và dữ liệu không hợp lệ | Null-prototype/Map và validate ID |
| Gán đè record cùng ID dù tên/version mâu thuẫn | Mất dữ liệu mới hoặc nhập nhằng | Quy định reject/merge/version |
| Chỉ kiểm tra ID không trùng mà không kiểm tra foreign key | Orphan không được phát hiện | Referential integrity policy |
| Lưu hai chiều relation độc lập | `course.lessonIds` và `lesson.courseId` lệch nhau | Một source hoặc update atomic |
| Suy thứ tự từ object-map keys | UI reorder khó kiểm soát | Mảng IDs hoặc trường order |
| Dùng `setAll` với một response page | Xóa nhầm entities của trang khác | Upsert records + IDs theo query |
| Upsert response cũ không kiểm tra version | State mới bị ghi đè | RequestId/revision gate |
| Normalize trước khi validate JSON runtime | Exception không rõ hoặc dữ liệu hỏng | Schema validation ở boundary |
| Mutate nested record của Signal | Consumer có thể không invalidated | Immutable updates |
| Có Instructor mới rồi sao chép tên vào mọi Course | Lặp state và mất lợi ích normalization | Join bằng selector |
| `computed` join cả bảng quá thường xuyên | CPU cao khi state lớn | Index/selectors chuyên biệt, đo hiệu năng |
| Render `@for track $index` khi reorder | State component hàng gắn nhầm entity | Track ID ổn định |
| Xóa Course nhưng không xử lý Lessons | Orphan, selector lỗi | Restrict/cascade/soft delete |
| Xóa Course và luôn xóa Enrollment history | Mất lịch sử nghiệp vụ | Domain/backend quyết định |
| Đổi ID tạm nhưng quên remap references | Entity không thể truy cập qua lookup mới | Transaction remap tất cả nơi liên quan |
| Promise không abort vẫn tự ghi Store | Stale data qua A → B → A | Generation guard tại điểm ghi |
| Lưu `isLoading` riêng dù đã có `status` | Hai cờ mâu thuẫn | Derive `isLoading` |
| Coi normalization là thay thế authorization | Lộ dữ liệu nếu ID đoán được | Backend kiểm soát quyền |

## 28. Bài tập thực hành: chuẩn hóa dữ liệu khóa học và lịch đăng ký

**Tình huống:** trang quản trị một nền tảng học tập Angular tải dữ liệu có quan hệ. API trả hai khóa cùng giảng viên:

~~~json
[
  {
    "id": "c101",
    "title": "Signals",
    "instructor": { "id": "i7", "name": "Minh" },
    "lessons": [
      { "id": "l2", "title": "Computed", "position": 2 },
      { "id": "l1", "title": "Signal", "position": 1 }
    ]
  },
  {
    "id": "c202",
    "title": "RxJS",
    "instructor": { "id": "i7", "name": "Minh" },
    "lessons": [
      { "id": "l3", "title": "Observable", "position": 1 }
    ]
  }
]
~~~

Ngoài ra, hệ thống có quan hệ đăng ký:

~~~json
[
  {
    "id": "e1", "learnerId": "u9",
    "courseId": "c101", "progressPercent": 30
  },
  {
    "id": "e2", "learnerId": "u9",
    "courseId": "c202", "progressPercent": 0
  }
]
~~~

Giả định có record Learner `{id:'u9',name:'An'}`; ngày giờ đăng ký không nằm trong payload rút gọn này nên không được tự bịa khi trả lời bài tập.

### Các yêu cầu

1. Thiết kế bảng `instructors`, `courses`, `lessons`, `learners`, `enrollments` theo ID, không nhúng nguyên Instructor vào từng Course.
2. Giữ thứ tự khóa học là `['c101','c202']`; khi render bài học của `c101` thì sort theo `position`.
3. Giải thích vì sao sau chuẩn hóa chỉ có **một** Instructor `i7`.
4. Tạo `selectedCourseId` và selector join `CourseDetailsView`, có xử lý Instructor chưa tải.
5. Viết cập nhật bất biến để đổi tên `i7` thành “Minh Nguyễn”. Giải thích vì sao cả hai thẻ khóa học cập nhật mà không cần sửa `Course`.
6. Viết selector liệt kê khóa học của `u9` bằng các `Enrollment.courseId`.
7. Đưa một response HTTP chỉ có `c101` của trang 1 vào state **mà không làm mất c202**.
8. Cho hai request chi tiết chạy theo chuỗi A=`c101`, B=`c202`; test A bị hủy khi B tới.
9. Mở rộng sang A → B → A khi một SDK Promise không abort được; thiết kế requestId/generation guard tại điểm ghi.
10. Nếu xóa `c101`, đề xuất **restrict/cascade/soft delete** cho Lesson và Enrollment, nêu lý do; không được âm thầm xóa lịch sử `e1`.
11. Thêm kiểm thử duplicate `l1` ở hai khóa, Instructor `i7` có hai tên mâu thuẫn, và lesson tham chiếu khóa không tồn tại.

### Tự đối chiếu: hình dạng chính sau chuẩn hóa

~~~text
instructors.ids = ['i7']
instructors.entities['i7'].name = 'Minh'

courses.ids = ['c101', 'c202']
courses.entities['c101'].instructorId = 'i7'
courses.entities['c202'].instructorId = 'i7'

lessons.ids chứa 'l1', 'l2', 'l3' mỗi ID đúng một lần.
lessons.entities['l1'].courseId = 'c101'
lessons.entities['l2'].courseId = 'c101'
lessons.entities['l3'].courseId = 'c202'

selectedCourseId = 'c101' (ví dụ người dùng đã chọn).

enrollments.entities['e1'].learnerId = 'u9'
enrollments.entities['e1'].courseId = 'c101'
enrollments.entities['e2'].learnerId = 'u9'
enrollments.entities['e2'].courseId = 'c202'
~~~

**Kết quả join mong đợi:**

| Câu hỏi | Kết quả |
| --- | --- |
| Có bao nhiêu Instructor record cho hai khóa? | **1** (`i7`) |
| Các khóa của học viên `u9`? | `c101` và `c202` |
| Bài học của `c101` theo position? | `l1`, rồi `l2` |
| Đổi tên giảng viên `i7` cập nhật bao nhiêu Instructor record? | **1**, cả hai Course views đọc cùng record |
| GET trang 1 chỉ có `c101` có được `setAll` toàn bộ courses không? | **Không**, nếu store đang chứa dữ liệu nhiều trang |
| HTTP A bị `cancelled` chứng minh server đã dừng? | **Không**; chỉ chứng minh hủy ở client testing backend |
| Nếu A1 cũ trả sau A2 cùng ID thì chỉ so course ID có đủ không? | **Không**, cần requestId/revision |

### Tự kiểm tra logic thay vì chỉ hình dạng

~~~typescript
// Các assert minh họa sau khi normalize và join:
expect(normalized.instructors.ids).toEqual(['i7']);
expect(normalized.courses.entities['c101']?.instructorId).toBe('i7');
expect(normalized.courses.entities['c202']?.instructorId).toBe('i7');

const state = { ...normalized, selectedCourseId: 'c101' };
expect(selectCourseDetails(state, 'c101')?.lessons.map(x => x.id))
  .toEqual(['l1', 'l2']);
~~~

Trong snippet trên, `normalized` được tạo bằng `normalizeCourses(apiResponse)` với payload đề bài, còn `selectCourseDetails` là selector thuần đã định nghĩa ở mục 9. Để test enrollment, tạo bảng riêng theo `indexById` và assert quan hệ hai chiều theo ID; không thêm dữ liệu ngày giờ không có trong đề.

## Tài liệu đối chiếu

- [Angular — Signals](https://angular.dev/guide/signals): `signal`, `computed`, dependency tracking và cập nhật bất biến.
- [Angular — HTTP requests](https://angular.dev/guide/http/making-requests): HTTP Observable, subscribe và cancellation phía client.
- [Angular — RxJS interop](https://angular.dev/ecosystem/rxjs-interop): `toSignal` và lifecycle Observable trong Angular.
- [NgRx — Entity](https://ngrx.io/guide/entity): `EntityState`, adapter, update và selector theo collection.
- [NgRx — Selectors](https://ngrx.io/guide/store/selectors): `createSelector`, memoization và join state từ các feature.

## Tổng kết

**Chuẩn hóa dữ liệu có quan hệ bằng định danh nghĩa là giữ một bản canonical cho mỗi entity và mô tả các liên kết qua ID ổn định.** `entities[id]` giúp tra cứu/cập nhật đúng entity, `ids` biểu diễn thứ tự hoặc kết quả truy vấn, còn `computed`/NgRx selectors dựng view model lồng nhau khi cần render. Một tên giảng viên được sửa **một lần** có thể cập nhật nhiều khóa học, nhưng normalization không tự bảo đảm foreign key hợp lệ, response mới hơn hay server đã lưu thành công. Phải thêm quy tắc **referential integrity**, phân biệt **snapshot với partial upsert**, cập nhật bất biến, kiểm soát xóa/ID tạm và bảo vệ **requestId/revision** ở điểm ghi. Kết hợp những nguyên tắc đó với Angular Signals, RxJS cancellation và NgRx reducers giúp state không trùng lặp, quan hệ không lệch nhau và kết quả bất đồng bộ không âm thầm ghi đè dữ liệu mới.
