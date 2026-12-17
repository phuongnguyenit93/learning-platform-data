# Cập nhật object, array và cấu trúc lồng nhau theo nguyên tắc bất biến

Một trang quản trị khóa học trong Angular hiển thị nhiều khóa học; mỗi khóa học có **chương**, mỗi chương chứa **bài học**. Người dùng đổi tiêu đề khóa học, đánh dấu hoàn thành một bài hoặc xóa một khóa học. Nếu code sửa trực tiếp object/array đang nằm trong Store, màn hình có thể không được cập nhật đúng, selector có thể tiếp tục dùng kết quả cũ, tính năng undo trở nên khó tin cậy và unit test bị phụ thuộc vào thứ tự chạy.

Bài học **“Cập nhật object, array và cấu trúc lồng nhau theo nguyên tắc bất biến”** thuộc chương **Action và reducer** của module **ANGULAR_REACTIVE_PROGRAMMING**. Module tập trung tổ chức trạng thái và luồng sự kiện trong Angular với **Signals, RxJS và NgRx**, phối hợp dữ liệu đồng bộ/bất đồng bộ, kiểm soát đăng ký, hủy yêu cầu cũ và kiểm thử các chuyển đổi trạng thái.

Tư duy cốt lõi: **không chỉnh sửa snapshot cũ; hãy tạo snapshot mới ở phần thực sự thay đổi và tái sử dụng những nhánh không đổi**. Trong NgRx, quy tắc này giữ reducer thuần và giúp selector memoization hoạt động dự đoán được. Với Angular Signals, nó giúp `.set()`/`.update()` nhìn thấy thay đổi theo tham chiếu thay vì nhận lại chính object cũ đã bị mutate.

Sau bài, bạn có thể:

1. Phân biệt **mutation**, **immutable update** và **structural sharing**.
2. Cập nhật object với spread mà không sửa input, kể cả nested object.
3. Thêm, xóa, sửa, thay thế và sắp xếp phần tử trong array bất biến.
4. Viết hàm cập nhật chính xác đường dẫn `Course → Section → Lesson`.
5. Duy trì bất biến nghiệp vụ và trả lại **đúng tham chiếu cũ** khi action không có tác dụng.
6. Thiết kế `CatalogAction` và reducer thuần có thể kiểm thử bằng TypeScript/Jasmine.
7. Dùng cùng quy tắc cập nhật trong Angular `signal.update`, NgRx `createReducer` và `@ngrx/entity`.
8. Tránh các bẫy `sort`, `splice`, spread nông, `readonly` và cache/memoization.
9. Hiểu khi nào nên chuẩn hóa (*normalize*) state để tránh copy nhiều cấp.
10. Kiểm thử cả **giá trị cuối cùng**, **không mutate input** và **tham chiếu các nhánh không đổi**.

## 1. Vì sao “bất biến” quan trọng trong lập trình phản ứng?

Giả sử component có:

```ts
import { signal } from '@angular/core';

interface Course {
  readonly id: string;
  readonly title: string;
}

const courses = signal<readonly Course[]>([
  { id: 'A', title: 'Angular' },
  { id: 'B', title: 'RxJS' },
]);
```

Phản ví dụ:

```ts
// SAI: lấy tham chiếu đến mảng đang nằm trong Signal.
const sameArray = courses() as Course[];
sameArray[0] = { ...sameArray[0], title: 'Angular nâng cao' };

// SAI tiếp: đặt lại cùng tham chiếu đã mutate.
courses.set(sameArray);
```

Giá trị trong bộ nhớ có thể đã đổi nhưng **Signal không nhất thiết thông báo** vì equality mặc định thường dựa vào `Object.is`: `sameArray` vẫn là chính mảng cũ. Về phía NgRx, selector được memoize cũng có thể không tính lại khi đầu vào vẫn cùng reference.

Cách đúng:

```ts
courses.update(previous =>
  previous.map(course =>
    course.id === 'A'
      ? { ...course, title: 'Angular nâng cao' }
      : course,
  ),
);
```

Bây giờ:

- Array kết quả là **array mới**.
- Object khóa học A là **object mới**.
- Object khóa học B vẫn là **cùng object cũ**.
- Không có đoạn nào sửa `previous` hoặc một phần tử đang được chia sẻ từ snapshot cũ.

### Phân biệt ba điều

| Khái niệm | Mô tả | Ví dụ |
| --- | --- | --- |
| **Mutation** | Sửa object/array đang tồn tại | `items.push(x)`, `state.course.title='X'` |
| **Immutable update** | Tạo phiên bản mới, giữ phiên bản trước nguyên vẹn | `{ ...course, title:'X' }` |
| **Structural sharing** | Chỉ copy đường dẫn thay đổi; phần khác vẫn chia sẻ reference | Thay 1 Lesson, giữ nguyên các Course khác |

Bất biến **không** nghĩa là phải deep-clone toàn bộ application state sau mỗi action. Nếu làm vậy, các phần không đổi cũng nhận tham chiếu mới, làm tăng công việc render/selector mà không có ích.

## 2. Mô hình tư duy: Snapshot trước + Action → Snapshot sau

Reducer thuần có dạng:

\[
S_{\mathrm{next}} = R(S_{\mathrm{previous}}, A)
\]

Trong đó:

- `S_previous` là snapshot cũ.
- `A` là action mang đủ dữ liệu mô tả điều vừa xảy ra.
- `R` là reducer không có side effect.
- `S_next` là snapshot mới hoặc **chính `S_previous`** nếu action không làm gì.

```mermaid
flowchart LR
  UI["Component / Form"] --> ACT["Action: lessonCompletionChanged"]
  FX["HTTP / Effect"] --> ACT
  ACT --> R["Reducer thuần"]
  OLD["Snapshot cũ"] --> R
  R --> NEW["Snapshot mới"]
  NEW --> STORE["Signal / NgRx Store"]
  STORE --> VIEW["computed / selector / template"]
```

Bốn nguyên tắc:

1. **Không mutate** đầu vào `state` và `action`.
2. Với cùng `state + action` thì kết quả giống nhau.
3. **Có thay đổi thật** → tạo reference mới tại mọi cấp trên đường tới phần thay đổi.
4. **Không có thay đổi thật** → trả `state` cũ, tránh cập nhật thừa.

### Vì sao phải copy mọi cấp trên đường dẫn?

Nếu state có cấu trúc:

```text
CatalogState
  └── courses[]
       ├── Course A
       │    └── sections[]
       │         └── Section A-1
       │              └── lessons[]
       │                   └── Lesson L-1
       └── Course B
```

Khi đổi `Lesson L-1.completed`, các tham chiếu mới cần xuất hiện trên **đường dẫn vừa thay**:

```text
CatalogState'            ← mới
  └── courses[]'          ← mới
       ├── Course A'      ← mới
       │    └── sections[]' ← mới
       │         └── Section A-1' ← mới
       │              └── lessons[]' ← mới
       │                   └── Lesson L-1' ← mới
       └── Course B       ← GIỮ NGUYÊN reference
```

Dấu `'` biểu thị phiên bản mới; nó không có ý nghĩa một đối tượng bị mutate.

## 3. `readonly` của TypeScript không phải deep-freeze runtime

Khai báo:

```ts
interface Lesson {
  readonly id: string;
  readonly title: string;
  readonly completed: boolean;
}

interface Section {
  readonly id: string;
  readonly title: string;
  readonly lessons: readonly Lesson[];
}
```

TypeScript ngăn nhiều thao tác sai **ở thời điểm biên dịch**:

```ts
declare const section: Section;

// TypeScript báo lỗi:
// section.title = 'Tên khác';
// section.lessons.push({ id: 'L', title: 'Bài', completed: false });
```

Nhưng:

- `readonly` là ràng buộc **kiểu**, không tự gọi `Object.freeze()` lúc runtime.
- `Readonly<T>` chỉ readonly nông đối với thuộc tính trực tiếp; nested object vẫn có thể được sửa nếu kiểu nested cho phép.
- `as const` hữu ích cho literal nhưng không đóng băng dữ liệu đã được lấy từ HTTP.
- Type assertion như `as any` có thể bỏ qua kiểm tra kiểu; không vì vậy mà code có tính bất biến.
- `Object.freeze(obj)` mặc định cũng chỉ đóng băng **một cấp**.

### Cách đặt hợp đồng dữ liệu

Ưu tiên cho nested state:

```ts
interface CourseMetadata {
  readonly language: 'vi' | 'en';
  readonly tags: readonly string[];
}

interface Course {
  readonly id: string;
  readonly title: string;
  readonly sections: readonly Section[];
  readonly metadata: Readonly<CourseMetadata>;
}
```

Nếu một API trả object mutable, bạn có thể tạo snapshot ứng dụng tại **ranh giới tiếp nhận** và cam kết không chỉnh object đó về sau. Với dữ liệu phức tạp, cân nhắc validator/mapper để không đưa shape chưa được kiểm tra vào Store.

## 4. Mô hình dữ liệu cho ví dụ xuyên suốt

Chúng ta dùng catalog có khóa học, chương và bài. Trạng thái lựa chọn và bộ lọc cùng nằm trong một state.

```ts
// catalog-state.ts
export interface Lesson {
  readonly id: string;
  readonly title: string;
  readonly completed: boolean;
}

export interface Section {
  readonly id: string;
  readonly title: string;
  readonly lessons: readonly Lesson[];
}

export interface CourseMetadata {
  readonly language: 'vi' | 'en';
  readonly tags: readonly string[];
}

export interface Course {
  readonly id: string;
  readonly title: string;
  readonly sections: readonly Section[];
  readonly metadata: Readonly<CourseMetadata>;
}

export interface CatalogFilters {
  readonly query: string;
  readonly onlyIncomplete: boolean;
}

export interface CatalogState {
  readonly courses: readonly Course[];
  readonly selectedCourseId: string | null;
  readonly filters: Readonly<CatalogFilters>;
}

export const initialCatalogState: CatalogState = {
  courses: [],
  selectedCourseId: null,
  filters: {
    query: '',
    onlyIncomplete: false,
  },
};
```

### Dữ liệu minh họa

```ts
// catalog-fixtures.ts
import type { Course } from './catalog-state';

export const COURSE_A: Course = {
  id: 'A',
  title: 'Angular Reactive Programming',
  sections: [
    {
      id: 'S1',
      title: 'Signals',
      lessons: [
        { id: 'L1', title: 'Writable Signal', completed: false },
        { id: 'L2', title: 'Computed Signal', completed: true },
      ],
    },
  ],
  metadata: {
    language: 'vi',
    tags: ['Angular', 'Signals'],
  },
};

export const COURSE_B: Course = {
  id: 'B',
  title: 'RxJS căn bản',
  sections: [],
  metadata: {
    language: 'vi',
    tags: ['RxJS'],
  },
};
```

**Giả định nghiệp vụ:** `Course.id` duy nhất trong catalog; `Section.id` duy nhất trong một course; `Lesson.id` duy nhất trong một section. Nếu backend không tuân thủ, cần validate ở ranh giới dữ liệu; reducer không thể tự suy đoán phần tử nào đúng.

### Bất biến sẽ được duy trì

1. `selectedCourseId` phải là `null` hoặc tồn tại trong `courses`.
2. Xóa course đang chọn sẽ chuyển selection sang phần tử đầu còn lại, nếu có.
3. Action nhắm ID không tồn tại trả lại **cùng state**.
4. Action đặt lại đúng giá trị hiện tại cũng là **no-op**.
5. Không có action nào được sửa trực tiếp `previous` hoặc payload action.
6. Thay một lesson không làm đổi reference Course B hoặc các section khác.
7. Bộ lọc `filters` thay đổi độc lập với reference `courses` khi chỉ nhập query.

Một app khác có thể chọn `selectedCourseId=null` sau khi xóa selection thay vì chọn phần tử đầu; quan trọng là **policy nhất quán và có test**.

## 5. Cập nhật object một cấp bằng spread

Công thức thông dụng nhất:

```ts
const previous = {
  id: 'A',
  title: 'Angular',
  published: false,
};

const next = {
  ...previous,
  title: 'Angular nâng cao',
};

console.log(previous.title); // 'Angular'
console.log(next.title);     // 'Angular nâng cao'
console.log(next === previous); // false
```

`{ ...previous }` tạo object **mới ở cấp ngoài**. Các thuộc tính primitive được copy theo giá trị; các object/array lồng bên trong vẫn chia sẻ reference nếu không copy thêm.

### Phản ví dụ với `Object.assign` vào state cũ

```ts
// SAI: target của Object.assign chính là object đang dùng.
const mutated = Object.assign(previous, { title: 'Mới' });
```

Hãy dùng target mới nếu chọn cách đó:

```ts
const next = Object.assign({}, previous, { title: 'Mới' });
```

Dù đúng, object spread thường rõ nghĩa hơn trong reducer.

### Kiểm tra no-op trước khi copy

```ts
function renameCourseObject(
  course: Course,
  title: string,
): Course {
  return course.title === title
    ? course
    : { ...course, title };
}
```

Đặt lại cùng tên nên trả **chính object cũ**, tránh tạo reference mới vô ích. Việc này đặc biệt hữu ích khi `Course` nằm trong một danh sách lớn và selector phải cập nhật thường xuyên.

## 6. Spread chỉ copy nông: ví dụ nested object

Giả sử muốn thêm tag vào `metadata.tags`.

**Sai:**

```ts
// KHÔNG dùng khi course đang nằm trong state:
const copied = { ...COURSE_A };

// metadata vẫn là chính object cũ.
(copied.metadata.tags as string[]).push('NgRx');
```

`copied !== COURSE_A`, nhưng `copied.metadata === COURSE_A.metadata`. Lệnh `push` đã sửa mảng nằm trong **snapshot gốc**.

**Đúng:**

```ts
export function addTag(course: Course, tag: string): Course {
  const clean = tag.trim();

  if (!clean || course.metadata.tags.includes(clean)) {
    return course;
  }

  return {
    ...course,
    metadata: {
      ...course.metadata,
      tags: [...course.metadata.tags, clean],
    },
  };
}
```

Những reference được tạo mới:

- `Course` mới.
- `metadata` mới.
- `tags` array mới.

Những reference không đổi:

- `sections` array cũ (vì không sửa nội dung chương).
- Từng `Section`, `Lesson` cũ.

### Xóa tag bất biến

```ts
function removeTag(course: Course, tag: string): Course {
  if (!course.metadata.tags.includes(tag)) {
    return course;
  }

  return {
    ...course,
    metadata: {
      ...course.metadata,
      tags: course.metadata.tags.filter(value => value !== tag),
    },
  };
}
```

`filter` tạo array mới; không cần `splice` trên array cũ.

## 7. Thêm một phần tử vào array: không dùng `push` trên state

Với một danh sách readonly:

```ts
const existing: readonly Course[] = [COURSE_A];
```

**Sai:**

```ts
// SAI: làm thay đổi array hiện tại.
(existing as Course[]).push(COURSE_B);
```

**Đúng:**

```ts
const added: readonly Course[] = [
  ...existing,
  COURSE_B,
];
```

Hoặc muốn thêm đầu:

```ts
const prepended: readonly Course[] = [
  COURSE_B,
  ...existing,
];
```

Nếu muốn chèn tại một vị trí:

```ts
function insertAt<T>(
  previous: readonly T[],
  index: number,
  item: T,
): readonly T[] {
  const safeIndex = Math.max(0, Math.min(index, previous.length));

  return [
    ...previous.slice(0, safeIndex),
    item,
    ...previous.slice(safeIndex),
  ];
}
```

`slice` **không mutate** input. Hàm vẫn trả array mới kể cả khi input rỗng.

### Thêm course với guard trùng ID

```ts
export function appendCourse(
  previous: readonly Course[],
  course: Course,
): readonly Course[] {
  if (previous.some(item => item.id === course.id)) {
    return previous;
  }

  return [...previous, course];
}
```

Chính sách ví dụ: **ID đã tồn tại thì không thêm lần nữa**. Nếu nghiệp vụ cho phép cập nhật dữ liệu hiện có, hãy dùng action khác như `courseReplaced`, không âm thầm cộng bản ghi trùng.

## 8. Xóa phần tử: `filter` và điều chỉnh state liên quan

Xóa khóa học A:

```ts
const nextCourses = previous.courses.filter(
  course => course.id !== 'A',
);
```

`filter` luôn tạo array mới khi chạy, **kể cả nếu không xóa phần tử nào**. Vì vậy, với reducer cần tối ưu no-op, hãy kiểm tra tồn tại trước:

```ts
export function removeCourse(
  state: CatalogState,
  courseId: string,
): CatalogState {
  if (!state.courses.some(course => course.id === courseId)) {
    return state;
  }

  const courses = state.courses.filter(
    course => course.id !== courseId,
  );

  const selectedCourseId =
    state.selectedCourseId === courseId
      ? courses[0]?.id ?? null
      : state.selectedCourseId;

  return {
    ...state,
    courses,
    selectedCourseId,
  };
}
```

Không chỉ thay `courses` mà quên sửa `selectedCourseId`: state có thể còn trỏ tới ID đã bị xóa.

### Phân biệt xóa cục bộ và xóa server

Reducer chỉ cập nhật **state trong RAM**. Hành động:

```ts
{ type: 'courseRemovedLocally', courseId: 'A' }
```

không có nghĩa backend đã xóa A. Nếu người dùng bấm **Xóa trên máy chủ**, cần command/Effect `HttpClient.delete()`, rồi phát action thành công/thất bại theo hợp đồng. Không cho reducer gọi HTTP.

## 9. Sửa đúng một phần tử: `map` và giữ object không đổi

Mẫu phổ biến:

```ts
const nextCourses = previous.courses.map(course =>
  course.id === 'A'
    ? { ...course, title: 'Angular mới' }
    : course,
);
```

**Tốt**, vì không sửa mảng hay Course cũ. Nhưng có hai điều đáng cải thiện:

1. Nếu A không tồn tại, `map` vẫn trả array mới.
2. Nếu tên mới bằng tên hiện tại, `map` vẫn có thể tạo object mới.

Hàm có guard:

```ts
function updateCourseTitle(
  courses: readonly Course[],
  courseId: string,
  title: string,
): readonly Course[] {
  const target = courses.find(course => course.id === courseId);

  if (target === undefined || target.title === title) {
    return courses;
  }

  return courses.map(course =>
    course.id === courseId
      ? { ...course, title }
      : course,
  );
}
```

Khi kết quả thay đổi:

```ts
const oldB = previous.courses.find(course => course.id === 'B');

const next = updateCourseTitle(previous.courses, 'A', 'Tên mới');

console.log(next !== previous.courses); // true
console.log(next.find(course => course.id === 'B') === oldB); // true
```

Chia sẻ reference không đổi là **chủ ý**, không phải lỗi.

### Thay thế phần tử bằng object mới

Nếu nhận một snapshot khóa học từ API:

```ts
function replaceCourse(
  courses: readonly Course[],
  incoming: Course,
): readonly Course[] {
  const current = courses.find(item => item.id === incoming.id);

  if (current === undefined) {
    return courses; // Chính sách: chỉ thay, không thêm.
  }

  return courses.map(item =>
    item.id === incoming.id ? incoming : item,
  );
}
```

Hàm này giả định `incoming` tuân thủ immutable contract sau khi đi vào state. Nếu bên ngoài có thể tiếp tục mutate `incoming`, hãy map/clone ở **ranh giới API** hoặc dùng cơ chế freezing trong development để giảm nguy cơ chia sẻ object mutable.

## 10. Cập nhật array bằng index: copy trước, không `splice` lên state

Đôi khi thao tác dựa vào index, như kéo-thả sắp xếp thứ tự. `Array.prototype.splice` **mutate array được gọi**, nhưng có thể dùng nó **trên một bản copy thuộc riêng hàm**.

```ts
function moveItem<T>(
  previous: readonly T[],
  from: number,
  to: number,
): readonly T[] {
  const length = previous.length;

  if (
    !Number.isInteger(from) || !Number.isInteger(to)
    || from < 0 || from >= length
    || to < 0 || to >= length
    || from === to
  ) {
    return previous;
  }

  const next = [...previous]; // TẠO COPY trước.
  const moved = next.splice(from, 1)[0]!;
  next.splice(to, 0, moved);

  return next;
}
```

Đúng vì:

- `next` là array mới không còn thuộc state cũ.
- `splice` chỉ sửa `next`, không sửa `previous`.
- Các item object giữ reference cũ (vì nội dung item không đổi).
- Nếu `from===to`, trả `previous` làm no-op.

### Khi không cần copy

`map`, `filter`, `slice`, `concat` tự tạo array mới theo hợp đồng của chúng. `push`, `pop`, `shift`, `unshift`, `splice`, `sort`, `reverse` **mutate array đang gọi**. Phải thực hiện trên copy hoặc dùng toán tử mới có ngữ nghĩa non-mutating khi môi trường được hỗ trợ.

### Cảnh báo `sort`

```ts
// SAI: sort ngay trên array thuộc state.
const sorted = state.courses.sort((a, b) =>
  a.title.localeCompare(b.title),
);
```

Với `readonly Course[]`, TypeScript thường báo lỗi; cast sang mutable để làm vậy không giải quyết sai lầm.

```ts
// Đúng, tương thích với nhiều phiên bản JS:
const sorted = [...state.courses].sort((a, b) =>
  a.title.localeCompare(b.title),
);
```

Nếu danh sách đã ở đúng thứ tự, ứng dụng có thể kiểm tra kết quả và trả state cũ để tránh thay đổi reference vô nghĩa. Ngược lại, nếu sort là **view-derived data**, hãy tính bằng `computed`/selector thay vì ghi đè thứ tự gốc trong Store.

## 11. Nested update: Course → Section → Lesson

Yêu cầu: đánh dấu `Lesson L1` trong `Section S1` của `Course A` thành `completed=true`.

Phản ví dụ thường gặp:

```ts
// SAI dù đã spread state ngoài:
const nextState = { ...state };
const target = nextState.courses[0];
const lesson = target.sections[0].lessons[0];

// Object lesson vẫn thuộc snapshot trước.
(lesson as { completed: boolean }).completed = true;
```

`{ ...state }` chỉ tạo root mới; `courses`, `sections`, `lessons` vẫn chia sẻ reference của snapshot cũ. Đây là **mutation xuyên qua tham chiếu lồng nhau**.

### Cập nhật bất biến với `map` từng cấp

```ts
export function setLessonCompleted(
  previous: CatalogState,
  courseId: string,
  sectionId: string,
  lessonId: string,
  completed: boolean,
): CatalogState {
  const course = previous.courses.find(c => c.id === courseId);
  const section = course?.sections.find(s => s.id === sectionId);
  const lesson = section?.lessons.find(l => l.id === lessonId);

  if (
    course === undefined
    || section === undefined
    || lesson === undefined
    || lesson.completed === completed
  ) {
    return previous;
  }

  const courses = previous.courses.map(c =>
    c.id !== courseId
      ? c
      : {
          ...c,
          sections: c.sections.map(s =>
            s.id !== sectionId
              ? s
              : {
                  ...s,
                  lessons: s.lessons.map(l =>
                    l.id === lessonId
                      ? { ...l, completed }
                      : l,
                  ),
                },
          ),
        },
  );

  return {
    ...previous,
    courses,
  };
}
```

Đây là ví dụ quan trọng nhất của bài.

- `previous` **không bị sửa**.
- Không tìm thấy ID → trả cùng `previous`.
- Đặt lại đúng giá trị cũ → trả cùng `previous`.
- Tìm thấy lesson thật sự thay đổi → tạo `CatalogState` mới, `courses[]` mới, `Course A` mới, `sections[]` mới, `Section S1` mới, `lessons[]` mới, `Lesson L1` mới.
- `Course B` vẫn cùng reference; mọi Section và Lesson không liên quan cũng giữ reference.
- `filters` và `selectedCourseId` giữ nguyên.

### Kiểm tra bằng tham chiếu

```ts
const before = {
  ...initialCatalogState,
  courses: [COURSE_A, COURSE_B],
};

const after = setLessonCompleted(
  before, 'A', 'S1', 'L1', true,
);

console.log(after !== before); // true
console.log(after.courses !== before.courses); // true
console.log(after.courses[0] !== before.courses[0]); // true
console.log(after.courses[1] === before.courses[1]); // true

console.log(
  after.courses[0].sections[0].lessons[0].completed,
); // true

console.log(
  before.courses[0].sections[0].lessons[0].completed,
); // false
```

Không so sánh sâu `JSON.stringify(before) !== JSON.stringify(after)` như cách chính để test: nó cho biết dữ liệu khác nhưng **không chứng minh** các tham chiếu khác được giữ hoặc input không bị mutate trong suốt quá trình.

## 12. Tách helper thuần khi nhiều action sửa cùng đường dẫn

Khi có nhiều hành động như `lessonRenamed`, `lessonCompletionChanged`, `lessonDurationUpdated`, việc viết lại ba tầng `.map` sẽ dễ sai và dài.

Một cách là tách helper chỉ cập nhật khi `updater` thực sự trả object khác.

```ts
export function updateCourse(
  courses: readonly Course[],
  courseId: string,
  updater: (course: Course) => Course,
): readonly Course[] {
  const index = courses.findIndex(course => course.id === courseId);
  if (index < 0) {
    return courses;
  }

  const current = courses[index]!;
  const updated = updater(current);

  if (updated === current) {
    return courses;
  }

  return courses.map((course, i) =>
    i === index ? updated : course,
  );
}

export function updateSection(
  course: Course,
  sectionId: string,
  updater: (section: Section) => Section,
): Course {
  const index = course.sections.findIndex(
    section => section.id === sectionId,
  );

  if (index < 0) {
    return course;
  }

  const current = course.sections[index]!;
  const updated = updater(current);

  if (updated === current) {
    return course;
  }

  return {
    ...course,
    sections: course.sections.map((section, i) =>
      i === index ? updated : section,
    ),
  };
}

export function updateLesson(
  section: Section,
  lessonId: string,
  updater: (lesson: Lesson) => Lesson,
): Section {
  const index = section.lessons.findIndex(
    lesson => lesson.id === lessonId,
  );

  if (index < 0) {
    return section;
  }

  const current = section.lessons[index]!;
  const updated = updater(current);

  if (updated === current) {
    return section;
  }

  return {
    ...section,
    lessons: section.lessons.map((lesson, i) =>
      i === index ? updated : lesson,
    ),
  };
}
```

Sau đó:

```ts
export function changeLessonTitle(
  previous: CatalogState,
  courseId: string,
  sectionId: string,
  lessonId: string,
  title: string,
): CatalogState {
  const courses = updateCourse(
    previous.courses,
    courseId,
    course => updateSection(
      course,
      sectionId,
      section => updateLesson(
        section,
        lessonId,
        lesson =>
          lesson.title === title
            ? lesson
            : { ...lesson, title },
      ),
    ),
  );

  return courses === previous.courses
    ? previous
    : { ...previous, courses };
}
```

Ưu điểm: helper truyền reference cũ **ngược lên** khi không thay đổi; root reducer không cần copy state nếu helper trả cùng mảng cũ.

### Giới hạn của helper

- `updater` phải là **hàm thuần**, không mutate object đầu vào.
- Không viết updater chứa HTTP, logging hoặc `Date.now()`.
- Helper này tạo `map` khi có thay đổi, chi phí \(O(n)\) theo số phần tử mỗi cấp. Với dữ liệu khổng lồ, cân nhắc chuẩn hóa state (phần 20).
- `readonly` là bước phòng thủ tốt nhưng không thay thế unit test bất biến.

## 13. Action phải mô tả thay đổi có ý nghĩa nghiệp vụ

Không nên thiết kế tất cả action kiểu “sửa một thuộc tính tùy ý”:

```ts
// Quá chung, khó review:
{ type: 'update', path: ['courses', 0, 'sections', 1], value: ... }
```

Nó làm mờ ranh giới nghiệp vụ, phụ thuộc vào vị trí mảng và dễ tạo trạng thái không hợp lệ.

Hãy dùng **discriminated union** rõ payload:

```ts
// Tiếp tục trong catalog-state.ts
export type CatalogAction =
  | {
      readonly type: 'courseAdded';
      readonly course: Course;
    }
  | {
      readonly type: 'courseRemovedLocally';
      readonly courseId: string;
    }
  | {
      readonly type: 'courseRenamed';
      readonly courseId: string;
      readonly title: string;
    }
  | {
      readonly type: 'courseTagAdded';
      readonly courseId: string;
      readonly tag: string;
    }
  | {
      readonly type: 'lessonCompletionChanged';
      readonly courseId: string;
      readonly sectionId: string;
      readonly lessonId: string;
      readonly completed: boolean;
    }
  | {
      readonly type: 'lessonRenamed';
      readonly courseId: string;
      readonly sectionId: string;
      readonly lessonId: string;
      readonly title: string;
    }
  | {
      readonly type: 'courseSelected';
      readonly courseId: string | null;
    }
  | {
      readonly type: 'queryChanged';
      readonly query: string;
    }
  | {
      readonly type: 'onlyIncompleteChanged';
      readonly value: boolean;
    }
  | { readonly type: 'filtersReset' }
  | { readonly type: 'catalogReset' };
```

Action payload đưa vào reducer phải là **dữ liệu đã có**, không phải chức năng để chạy side effect. Với action `courseAdded`, lớp ngoài cần tạo ID và validate dữ liệu mới; reducer không sinh ID bằng random hay đọc đồng hồ.

### Vì sao dùng ID thay vì index?

Nếu `courses` được sort/filter, index 0 hôm nay có thể là khóa học khác hôm sau. Action:

```ts
{ type: 'courseRenamed', index: 0, title: 'X' }
```

có thể sửa nhầm entity khi danh sách đổi thứ tự. ID ổn định có ý nghĩa nghiệp vụ an toàn hơn:

```ts
{
  type: 'courseRenamed',
  courseId: 'A',
  title: 'Angular nâng cao',
}
```

## 14. Reducer thuần đầy đủ cho object, array và nested state

Ta kết hợp các helper ở trên thành một reducer tự chứa. Để giữ code rõ ràng, giả định `CatalogState`, `Course`, `CatalogAction`, `initialCatalogState`, `removeCourse`, `addTag`, `appendCourse`, `updateCourse`, `setLessonCompleted`, `changeLessonTitle` đã được định nghĩa trong cùng module theo các phần trước.

**Cách tách file để chạy thật:** đặt type/state/action trong `catalog-state.ts`; gom các helper đã đánh dấu `export` của phần 6–12 và `removeCourse` phần 8 vào `catalog-updates.ts`; đặt `COURSE_A`, `COURSE_B` ở `catalog-fixtures.ts` để dùng trong test. `catalog-reducer.ts` nhập các symbol tương ứng. Những đoạn code nhỏ ở phần đầu được viết theo thứ tự để giải thích mỗi phép cập nhật, không phải nhiều định nghĩa trùng tên trong cùng file.

```ts
// catalog-reducer.ts
import {
  type CatalogAction, type CatalogState,
  initialCatalogState,
} from './catalog-state';
import {
  appendCourse, removeCourse, updateCourse, addTag,
  setLessonCompleted, changeLessonTitle,
} from './catalog-updates';

export function reduceCatalog(
  previous: CatalogState,
  action: CatalogAction,
): CatalogState {
  switch (action.type) {
    case 'courseAdded': {
      const courses = appendCourse(
        previous.courses,
        action.course,
      );

      return courses === previous.courses
        ? previous
        : { ...previous, courses };
    }

    case 'courseRemovedLocally':
      return removeCourse(previous, action.courseId);

    case 'courseRenamed': {
      const courses = updateCourse(
        previous.courses,
        action.courseId,
        course =>
          course.title === action.title
            ? course
            : { ...course, title: action.title },
      );

      return courses === previous.courses
        ? previous
        : { ...previous, courses };
    }

    case 'courseTagAdded': {
      const courses = updateCourse(
        previous.courses,
        action.courseId,
        course => addTag(course, action.tag),
      );

      return courses === previous.courses
        ? previous
        : { ...previous, courses };
    }

    case 'lessonCompletionChanged':
      return setLessonCompleted(
        previous,
        action.courseId,
        action.sectionId,
        action.lessonId,
        action.completed,
      );

    case 'lessonRenamed':
      return changeLessonTitle(
        previous,
        action.courseId,
        action.sectionId,
        action.lessonId,
        action.title,
      );

    case 'courseSelected': {
      const id = action.courseId;

      if (id === previous.selectedCourseId) {
        return previous;
      }

      if (
        id !== null
        && !previous.courses.some(course => course.id === id)
      ) {
        return previous;
      }

      return { ...previous, selectedCourseId: id };
    }

    case 'queryChanged': {
      const query = action.query.trim();

      return query === previous.filters.query
        ? previous
        : {
            ...previous,
            filters: {
              ...previous.filters,
              query,
            },
          };
    }

    case 'onlyIncompleteChanged':
      return action.value === previous.filters.onlyIncomplete
        ? previous
        : {
            ...previous,
            filters: {
              ...previous.filters,
              onlyIncomplete: action.value,
            },
          };

    case 'filtersReset': {
      if (
        previous.filters.query === ''
        && previous.filters.onlyIncomplete === false
      ) {
        return previous;
      }

      return {
        ...previous,
        filters: {
          query: '',
          onlyIncomplete: false,
        },
      };
    }

    case 'catalogReset':
      return initialCatalogState;

    default: {
      // Compiler báo lỗi nếu union có action mới chưa xử lý.
      const unreachable: never = action;
      return unreachable;
    }
  }
}
```

### Các cấp tham chiếu được thay đúng phạm vi

| Action | `state` | `courses` | Course liên quan | `filters` |
| --- | --- | --- | --- | --- |
| `courseRenamed` với tên mới | Mới | Mới | Mới | Giữ |
| `lessonCompletionChanged` với flag mới | Mới | Mới | Mới theo nhánh lesson | Giữ |
| `queryChanged` thật sự khác | Mới | **Giữ** | Giữ | Mới |
| `courseSelected` hợp lệ | Mới | **Giữ** | Giữ | Giữ |
| `courseRenamed` ID không tìm thấy | **Giữ** | Giữ | Giữ | Giữ |
| `courseRenamed` đặt cùng tên | **Giữ** | Giữ | Giữ | Giữ |
| `filtersReset` khi đang mặc định | **Giữ** | Giữ | Giữ | Giữ |
| `courseRemovedLocally` có chọn đúng course | Mới | Mới | Những course còn lại giữ | Giữ |

**Lưu ý:** `catalogReset` luôn trả `initialCatalogState` của ví dụ, một object hằng có nested array và filter được xử lý như immutable. Không mutate hằng này ở bất kỳ nơi nào. Nếu cần kết quả khởi tạo mới theo tenant/user, hãy có factory tạo state mặc định từ tham số hợp lệ ở lớp điều phối.

## 15. Một action cập nhật nhiều trường vẫn phải giữ bất biến

Reducer không bị giới hạn **chỉ sửa một field**. Nếu action xóa khóa học, việc sửa `courses` và `selectedCourseId` cùng nhau là đúng vì chúng có liên quan nghiệp vụ.

Phản ví dụ:

```ts
case 'courseRemovedLocally':
  return {
    ...state,
    courses: state.courses.filter(c => c.id !== action.courseId),
    // Quên selectedCourseId → có thể trỏ vào bản ghi không tồn tại.
  };
```

Cách đúng đã có trong `removeCourse`:

```ts
return {
  ...state,
  courses,
  selectedCourseId:
    state.selectedCourseId === courseId
      ? courses[0]?.id ?? null
      : state.selectedCourseId,
};
```

### Bất biến không tự xuất hiện từ bất biến tham chiếu

Hai khái niệm cần phân biệt:

- **Immutability:** không sửa snapshot cũ.
- **Business invariant:** snapshot mới hợp lệ theo nghiệp vụ.

Bạn có thể viết reducer **hoàn toàn immutable** nhưng vẫn tạo state sai, chẳng hạn xóa course A mà giữ selection A. Vì vậy, test phải kiểm tra **cả hai**.

### Ví dụ thêm một bài vào section

```ts
function addLesson(
  previous: CatalogState,
  courseId: string,
  sectionId: string,
  lesson: Lesson,
): CatalogState {
  const courses = updateCourse(
    previous.courses,
    courseId,
    course => updateSection(course, sectionId, section => {
      if (section.lessons.some(l => l.id === lesson.id)) {
        return section;
      }

      return {
        ...section,
        lessons: [...section.lessons, lesson],
      };
    }),
  );

  return courses === previous.courses
    ? previous
    : { ...previous, courses };
}
```

Nếu không tìm thấy course/section hoặc lesson ID đã tồn tại, helper trả state cũ. Đó là **một chính sách**: không tự tạo section mới khi action thêm lesson tới section không tồn tại.

## 16. Signals: dùng `.update` cho phép chuyển trạng thái

Trong Angular, một local store bằng Signals có thể giữ state và phơi ra API chỉ đọc.

```ts
import { Injectable, computed, signal } from '@angular/core';
import {
  type CatalogAction,
  type CatalogState,
  initialCatalogState,
} from './catalog-state';
import { reduceCatalog } from './catalog-reducer';

@Injectable()
export class CatalogLocalStore {
  private readonly stateWritable = signal<CatalogState>(
    initialCatalogState,
  );

  readonly state = this.stateWritable.asReadonly();

  readonly selectedCourse = computed(() => {
    const current = this.state();

    return current.courses.find(
      course => course.id === current.selectedCourseId,
    ) ?? null;
  });

  readonly completedLessonsCount = computed(() => {
    const courses = this.state().courses;

    return courses.reduce((total, course) =>
      total + course.sections.reduce((sectionTotal, section) =>
        sectionTotal + section.lessons.filter(
          lesson => lesson.completed,
        ).length,
      0),
    0);
  });

  dispatch(action: CatalogAction): void {
    this.stateWritable.update(previous =>
      reduceCatalog(previous, action),
    );
  }
}
```

Điểm tốt:

- Chỉ `CatalogLocalStore` giữ Signal **có quyền ghi**.
- Component gửi `dispatch(action)`, không mutate thẳng state.
- `computed` chỉ dẫn xuất; không cập nhật `stateWritable`.
- Action no-op trả cùng reference khiến `.update` không phải thông báo thay đổi không cần thiết theo equality mặc định.
- Đọc `selectedCourse()`/`completedLessonsCount()` nhiều lần **không tạo thêm HTTP subscription**.

### Cảnh báo `asReadonly()`

`asReadonly()` không deep-freeze object bên trong Signal. Code ngoài vẫn có thể thực hiện mutation thông qua cast hoặc JS nếu cố ý. Do đó phải **tôn trọng readonly contract**, kiểm soát nơi ghi và thêm test.

### Component dùng store

```ts
import { Component, inject } from '@angular/core';
import { CatalogLocalStore } from './catalog-local.store';

@Component({
  selector: 'app-catalog',
  standalone: true,
  providers: [CatalogLocalStore],
  template: `
    <button type="button" (click)="select('A')">
      Chọn khóa học A
    </button>

    <p>Đã hoàn thành: {{ store.completedLessonsCount() }}</p>

    @if (store.selectedCourse(); as selected) {
      <p>Đang chọn: {{ selected.title }}</p>
    }
  `,
})
export class CatalogComponent {
  readonly store = inject(CatalogLocalStore);

  select(id: string): void {
    this.store.dispatch({
      type: 'courseSelected',
      courseId: id,
    });
  }
}
```

`providers: [CatalogLocalStore]` giúp store thuộc component; state chỉ tồn tại trong owner đó. Nếu nhiều route/component cần chia sẻ state, scope provider phải theo chính sách feature, không mặc nhiên chuyển mọi local state thành singleton root.

## 17. NgRx `createReducer`/`on`: cùng một nguyên tắc bất biến

NgRx reducers cũng phải tạo **snapshot mới bất biến**. Có thể dùng `createActionGroup` cùng `createReducer`/`on` để định nghĩa action có kiểu rõ ràng.

```ts
// catalog.actions.ts
import {
  createActionGroup, emptyProps, props,
} from '@ngrx/store';

export const catalogActions = createActionGroup({
  source: 'Catalog',
  events: {
    'Course Renamed': props<{
      courseId: string;
      title: string;
    }>(),
    'Lesson Completion Changed': props<{
      courseId: string;
      sectionId: string;
      lessonId: string;
      completed: boolean;
    }>(),
    'Course Removed Locally': props<{
      courseId: string;
    }>(),
    'Query Changed': props<{
      query: string;
    }>(),
    'Filters Reset': emptyProps(),
  },
});
```

Action creators được NgRx tạo từ tên sự kiện, chẳng hạn `catalogActions.courseRenamed(...)`, `catalogActions.lessonCompletionChanged(...)`.

```ts
// catalog.ngrx-reducer.ts
import { createReducer, on } from '@ngrx/store';
import {
  initialCatalogState,
  type CatalogState,
} from './catalog-state';
import { reduceCatalog } from './catalog-reducer';
import { catalogActions } from './catalog.actions';

export const catalogReducer = createReducer(
  initialCatalogState,

  on(catalogActions.courseRenamed,
    (state, { courseId, title }): CatalogState =>
      reduceCatalog(state, {
        type: 'courseRenamed',
        courseId,
        title,
      }),
  ),

  on(catalogActions.lessonCompletionChanged,
    (state, { courseId, sectionId, lessonId, completed }) =>
      reduceCatalog(state, {
        type: 'lessonCompletionChanged',
        courseId,
        sectionId,
        lessonId,
        completed,
      }),
  ),

  on(catalogActions.courseRemovedLocally,
    (state, { courseId }) =>
      reduceCatalog(state, {
        type: 'courseRemovedLocally',
        courseId,
      }),
  ),

  on(catalogActions.queryChanged,
    (state, { query }) =>
      reduceCatalog(state, {
        type: 'queryChanged',
        query,
      }),
  ),

  on(catalogActions.filtersReset,
    state => reduceCatalog(state, { type: 'filtersReset' }),
  ),
);
```

Đây là một **mẫu tái sử dụng business transition** giữa local Signal store và NgRx. Trong một feature NgRx thuần, có thể viết logic immutable trực tiếp trong từng callback `on(...)` thay vì đi qua một switch reducer riêng. Điều quan trọng là **hàm chuyển trạng thái không có side effect và không mutate**.

### `createReducer` có tự sửa mutation không?

**Không.** Việc dùng `createReducer`/`on` không tự biến mutation thành immutable update. Đây vẫn là lỗi:

```ts
// SAI:
on(catalogActions.courseRenamed, (state, { courseId, title }) => {
  const course = state.courses.find(c => c.id === courseId);

  if (course) {
    (course as { title: string }).title = title;
  }

  return state;
});
```

NgRx có thể có runtime checks trong môi trường development tùy cấu hình để phát hiện mutation, nhưng đừng dựa vào chúng như cơ chế tạo state mới. Reducer phải **đúng ngay từ code**.

### Một action, một loại dữ liệu mới có ý nghĩa

Không nhất thiết tạo thêm action `'Set Entire Catalog State'` để mọi nơi có thể thay state tùy ý. Những action có ý nghĩa như `courseRenamed`, `lessonCompletionChanged`, `courseRemovedLocally` khiến test rõ ràng và giúp tránh ghi đè nhiều trường không liên quan.

## 18. Selector memoization và structural sharing

NgRx selector thường được memoize: nó dùng thông tin đầu vào để quyết định có cần chạy lại projector hay không. Signals `computed` cũng theo dõi các phụ thuộc Signal và equality.

Giả sử:

```ts
const selectCatalogState =
  createFeatureSelector<CatalogState>('catalog');

const selectCourses = createSelector(
  selectCatalogState,
  state => state.courses,
);

const selectSelectedCourseId = createSelector(
  selectCatalogState,
  state => state.selectedCourseId,
);

const selectSelectedCourse = createSelector(
  selectCourses,
  selectSelectedCourseId,
  (courses, id) =>
    courses.find(course => course.id === id) ?? null,
);
```

Với NgRx cần import `createFeatureSelector`, `createSelector` từ `@ngrx/store` và đăng ký feature `'catalog'` đúng theo cấu hình app. Các selector trên minh họa cách dẫn xuất; không chứa side effect.

### Sai do mutation

Nếu reducer mutate `state.courses[0].title` rồi trả cùng `state`, projector có thể không chạy lại như mong đợi vì các tham chiếu đầu vào chưa đổi.

### Sai do deep-copy quá mức

Nếu action chỉ sửa `filters.query` mà bạn deep-clone **toàn bộ `courses`**, selector dựa trên `selectCourses` nhận array mới dù nội dung khóa học y hệt; nó có thể tính lại và component có thể render nhiều hơn cần thiết.

### Tốt nhờ structural sharing

Khi `queryChanged`:

```ts
return {
  ...state,
  filters: { ...state.filters, query },
};
```

`courses` vẫn cùng reference. Selectors phụ thuộc **chỉ** `courses` có thể giữ kết quả memoized phù hợp.

Khi `lessonCompletionChanged`:

```text
courses[] mới
  Course A mới
    Section S1 mới
      Lesson L1 mới
  Course B giữ reference cũ
```

Selector chọn riêng Course B vẫn có thể giữ cùng object B trong kết quả.

**Ghi chú:** memoization và change detection là những cơ chế riêng của framework, với điều kiện và cấu hình khác nhau. Structural sharing tạo **tín hiệu tham chiếu chính xác**, nhưng không hứa mọi component/selectors sẽ không bao giờ chạy lại. Hãy dùng profiler khi tối ưu hóa, đừng đoán chỉ từ số lần copy.

## 19. Khi state lồng nhau quá sâu: chuẩn hóa dữ liệu

Một object `Course` có `sections[]` và `lessons[]` dễ đọc khi lượng dữ liệu nhỏ. Nhưng nếu có hàng nghìn bài học cần cập nhật theo ID liên tục, reducer lồng `.map` nhiều cấp có thể khó review và tốn công.

Một hướng khác là **normalize**:

```ts
interface NormalizedCatalog {
  readonly courseIds: readonly string[];
  readonly coursesById: Readonly<Record<string, {
    readonly id: string;
    readonly title: string;
    readonly sectionIds: readonly string[];
  }>>;
  readonly sectionsById: Readonly<Record<string, {
    readonly id: string;
    readonly title: string;
    readonly lessonIds: readonly string[];
  }>>;
  readonly lessonsById: Readonly<Record<string, Lesson>>;
}
```

Thay vì cập nhật đường dẫn qua ba mảng, cập nhật một map theo `lessonId`:

```ts
function setNormalizedLessonCompleted(
  state: NormalizedCatalog,
  lessonId: string,
  completed: boolean,
): NormalizedCatalog {
  const current = state.lessonsById[lessonId];

  if (current === undefined || current.completed === completed) {
    return state;
  }

  return {
    ...state,
    lessonsById: {
      ...state.lessonsById,
      [lessonId]: {
        ...current,
        completed,
      },
    },
  };
}
```

Những phần khác giữ reference:

```text
state                  mới
  lessonsById          mới
    L1                 mới
    L2                 giữ
  coursesById          giữ
  sectionsById         giữ
  courseIds            giữ
```

### Khi normalize, cần có ràng buộc rõ

- Entity ID phải duy nhất trong phạm vi map.
- Parent chứa danh sách child IDs; khi xóa entity phải xử lý quan hệ hoặc orphan.
- Thứ tự nằm trong `courseIds`, `sectionIds`, `lessonIds`, không tự suy ra thứ tự từ key của object.
- Những selector ghép parent/child thành view model phải tính toán, có thể memoize.
- Nhiều ID namespace khác nhau cần key không va chạm; ví dụ Lesson ID chỉ duy nhất trong một Section có thể phải dùng key tổng hợp.

Normalize giúp cập nhật theo ID dễ hơn, nhưng **không tự tạo phép cập nhật bất biến** nếu bạn làm:

```ts
// Vẫn sai:
(state.lessonsById[lessonId] as { completed: boolean }).completed = true;
```

## 20. Dùng `@ngrx/entity` và giới hạn của update nông

Trong NgRx, `@ngrx/entity` cung cấp `EntityState<T>`, `createEntityAdapter` cùng các hàm `addOne`, `updateOne`, `removeOne`, `upsertMany` để quản lý collection theo ID.

```ts
import {
  createEntityAdapter,
  type EntityState,
} from '@ngrx/entity';
import {
  createReducer, on,
} from '@ngrx/store';

import { catalogActions } from './catalog.actions';
import type { Course } from './catalog-state';

interface CourseEntitiesState extends EntityState<Course> {
  readonly selectedCourseId: string | null;
}

const adapter = createEntityAdapter<Course>({
  selectId: course => course.id,
});

const initialState: CourseEntitiesState =
  adapter.getInitialState({
    selectedCourseId: null,
  });

export const courseEntitiesReducer = createReducer(
  initialState,

  on(catalogActions.courseRenamed, (state, { courseId, title }) =>
    adapter.updateOne({
      id: courseId,
      changes: { title },
    }, state),
  ),

  on(catalogActions.courseRemovedLocally, (state, { courseId }) => {
    const next = adapter.removeOne(courseId, state);

    return state.selectedCourseId === courseId
      ? {
          ...next,
          selectedCourseId:
            next.ids.length === 0 ? null : String(next.ids[0]),
        }
      : next;
  }),
);
```

Trong ứng dụng thực tế, cần bảo đảm type của `ids` và `selectId` khớp. `EntityState<T>` dùng `ids` cùng `entities`; dùng adapter phù hợp khi kho chứa nhiều entity theo ID.

### Cảnh báo: `updateOne` thay đổi **nông** theo `changes`

Nếu muốn sửa `metadata.tags` mà viết:

```ts
adapter.updateOne({
  id: 'A',
  changes: {
    metadata: {
      // Nếu quên spread các field khác, sẽ mất thông tin.
      tags: ['Angular', 'NgRx'],
    } as CourseMetadata,
  },
}, state);
```

thì dù adapter không mutate, **toàn bộ `metadata`** của course đã được thay bằng object bạn cung cấp. Các field như `language` có thể bị thiếu.

Cách đúng là tạo `metadata` đầy đủ trước:

```ts
const original = state.entities['A'];

if (original) {
  return adapter.updateOne({
    id: 'A',
    changes: {
      metadata: {
        ...original.metadata,
        tags: [...original.metadata.tags, 'NgRx'],
      },
    },
  }, state);
}

return state;
```

Đoạn trên là **snippet bên trong callback reducer**, nơi có biến `state` và `adapter`. Trong code production cần kiểm tra **tag đã tồn tại** trước khi thêm, để tránh trùng và không tạo update không cần thiết. Không được hiểu `@ngrx/entity` là cơ chế deep merge tùy ý.

### Khi nào nên dùng adapter?

- Danh sách entity lớn, thay đổi theo ID thường xuyên.
- Nhiều action CRUD có hợp đồng giống nhau.
- Cần selector entity, `ids`/`entities` và collection management nhất quán.
- Muốn tái sử dụng helper chuẩn của NgRx thay vì tự viết map lồng nhiều lần.

Nếu chỉ có vài item local, một array `readonly` với reducer thuần vẫn có thể đơn giản hơn.

## 21. Thư viện hỗ trợ như Immer: hiểu tính bất biến thực sự

Có thư viện cho phép viết cú pháp **giống mutation trên draft proxy** rồi tạo state mới:

```ts
// Ví dụ chỉ chạy khi dự án đã cài thư viện Immer:
import { produce } from 'immer';

const next = produce(previous, draft => {
  const course = draft.courses.find(c => c.id === 'A');
  if (course) {
    course.title = 'Angular nâng cao';
  }
});
```

Ở đây `draft` là proxy do Immer sở hữu; việc sửa draft không tương đương sửa trực tiếp `previous`. Nhưng:

- Immer **không tự được bật** chỉ vì đang dùng Angular hoặc NgRx.
- Phải hiểu phạm vi `produce`, dữ liệu hỗ trợ và chi phí.
- Không mutate `previous` bên ngoài callback `produce`.
- Side effect HTTP, storage, logging vẫn không thuộc reducer.
- Test immutable contract và bất biến nghiệp vụ vẫn cần thiết.
- Nếu codebase đã chuẩn hóa dùng spread/EntityAdapter, không nhất thiết thêm dependency chỉ để tránh nested map.

### `structuredClone` và JSON clone không phải giải pháp chung

```ts
const cloned = structuredClone(previous);
cloned.courses[0] = { ...cloned.courses[0], title: 'X' };
```

`structuredClone` có thể deep-clone một số loại dữ liệu, nhưng:

- Copy **toàn bộ graph** có thể tốn bộ nhớ và làm mất structural sharing.
- Không phải mọi value đều clone được theo cùng cách.
- Kết quả clone cần được xem xét nếu state chứa class instance, methods hoặc dữ liệu đặc biệt.
- Deep-clone không tự bảo đảm **business invariant**, chỉ ngăn chia sẻ tham chiếu theo phạm vi clone.

`JSON.parse(JSON.stringify(...))` còn làm thay đổi/mất một số kiểu dữ liệu và không kiểm tra shape. Đừng dùng nó làm “bản vá tổng quát” cho các reducer bị mutation.

## 22. Một flow Angular: HTTP Effect → Action → Reducer → Selector

Phần nội dung chính đã xử lý object/array nested trong reducer. Khi dữ liệu đến từ HTTP, cần giữ rõ **ranh giới side effect**.

```mermaid
flowchart TD
  FORM["Form / Button / Router"] --> REQUEST["searchRequested / saveRequested"]
  REQUEST --> EFFECT["RxJS switchMap / exhaustMap trong Effect"]
  EFFECT --> HTTP["HttpClient"]
  HTTP --> RESULT["loadSucceeded / saveSucceeded / loadFailed"]
  RESULT --> REDUCER["NgRx reducer thuần"]
  REDUCER --> STATE["State immutable"]
  STATE --> SELECTOR["Selectors / selectSignal / UI"]
```

- `switchMap` phù hợp cho **truy vấn đọc** mà kết quả mới nhất thắng.
- `exhaustMap` hoặc `concatMap` có thể phù hợp hơn cho mutation tùy nghiệp vụ; unsubscribe client không đảm bảo backend rollback.
- Reducer không `subscribe` và không gửi HTTP.
- Action HTTP thành công mang payload đã kiểm tra thuộc entity/request hiện hành nếu có điều kiện stale response.
- Khi API trả array Course mới, mapper ở ranh giới HTTP nên chuẩn hóa dữ liệu và cân nhắc immutable contract trước khi đưa vào Store.

### Tránh ghi đè dữ liệu hiện tại bằng response cũ

Nếu hai lượt load có thể chạy song song ngoài cùng một pipeline `switchMap`, reducer có thể chứa `requestId`/`generation` để từ chối action quá hạn. Đó là một bất biến **khác** với việc bất biến tham chiếu:

```ts
interface LoadOwner {
  readonly pendingRequestId: number | null;
}

function acceptsResult(
  owner: LoadOwner,
  requestId: number,
): boolean {
  return owner.pendingRequestId === requestId;
}
```

Khi một action bị từ chối, reducer nên **trả chính state cũ**. Nhưng guard ID không hủy HTTP; lớp RxJS/Effect vẫn cần quản lý subscription.

### Không lưu `loading` hoặc `error` bằng mutation tùy tiện

Nếu một action `loadSucceeded` vừa thay `courses`, vừa chuyển `status='loaded'` và xóa `errorMessage`, thực hiện trong **một transition bất biến**:

```ts
return {
  ...state,
  courses: normalizedCourses,
  status: 'loaded',
  errorMessage: null,
  pendingRequestId: null,
};
```

Snippet này thuộc reducer có các field HTTP bổ sung; không phải object `CatalogState` tối giản ở phần 4. Cập nhật nhiều trường một lần là đúng nếu chúng cùng thuộc một hợp đồng.

## 23. Unit test: giá trị đúng chưa đủ

Hàm `reduceCatalog` là code TypeScript thuần, nên test không cần Angular `TestBed`. Ta cần kiểm tra ba lớp:

1. **Giá trị sau action** đúng.
2. **Snapshot trước action** còn nguyên.
3. **Reference** ở đường dẫn thay đổi là mới, phần không liên quan giữ nguyên.

### 23.1. Test thay đổi lesson lồng ba tầng

```ts
import {
  type CatalogState,
  type Course,
  type CatalogAction,
  initialCatalogState,
} from './catalog-state';
import { reduceCatalog } from './catalog-reducer';

describe('catalog immutable transitions', () => {
  const courseA: Course = {
    id: 'A',
    title: 'Angular',
    metadata: { language: 'vi', tags: ['Signals'] },
    sections: [{
      id: 'S1',
      title: 'Chương 1',
      lessons: [
        { id: 'L1', title: 'Bài 1', completed: false },
        { id: 'L2', title: 'Bài 2', completed: true },
      ],
    }],
  };

  const courseB: Course = {
    id: 'B',
    title: 'RxJS',
    metadata: { language: 'vi', tags: [] },
    sections: [],
  };

  function stateWithCourses(): CatalogState {
    return {
      ...initialCatalogState,
      courses: [courseA, courseB],
      selectedCourseId: 'A',
    };
  }

  it('đổi lesson: chỉ nhánh liên quan có reference mới', () => {
    const previous = stateWithCourses();

    const next = reduceCatalog(previous, {
      type: 'lessonCompletionChanged',
      courseId: 'A',
      sectionId: 'S1',
      lessonId: 'L1',
      completed: true,
    });

    expect(next).not.toBe(previous);
    expect(next.courses).not.toBe(previous.courses);
    expect(next.courses[0]).not.toBe(previous.courses[0]);
    expect(next.courses[0].sections)
      .not.toBe(previous.courses[0].sections);
    expect(next.courses[0].sections[0])
      .not.toBe(previous.courses[0].sections[0]);
    expect(next.courses[0].sections[0].lessons)
      .not.toBe(previous.courses[0].sections[0].lessons);

    // Không liên quan thì chia sẻ reference.
    expect(next.courses[1]).toBe(previous.courses[1]);
    expect(next.filters).toBe(previous.filters);
    expect(next.courses[0].metadata)
      .toBe(previous.courses[0].metadata);
    expect(next.courses[0].sections[0].lessons[1])
      .toBe(previous.courses[0].sections[0].lessons[1]);

    // State mới đúng, state cũ còn nguyên.
    expect(next.courses[0].sections[0].lessons[0].completed)
      .toBeTrue();
    expect(previous.courses[0].sections[0].lessons[0].completed)
      .toBeFalse();
  });

  it('cùng giá trị hoặc ID sai là no-op', () => {
    const previous = stateWithCourses();

    const noChange = reduceCatalog(previous, {
      type: 'lessonCompletionChanged',
      courseId: 'A', sectionId: 'S1', lessonId: 'L1',
      completed: false,
    });

    const missing = reduceCatalog(previous, {
      type: 'lessonCompletionChanged',
      courseId: 'A', sectionId: 'S1', lessonId: 'MISSING',
      completed: true,
    });

    expect(noChange).toBe(previous);
    expect(missing).toBe(previous);
  });

  it('đổi query giữ nguyên reference courses', () => {
    const previous = stateWithCourses();

    const next = reduceCatalog(previous, {
      type: 'queryChanged',
      query: 'rxjs',
    });

    expect(next).not.toBe(previous);
    expect(next.filters).not.toBe(previous.filters);
    expect(next.courses).toBe(previous.courses);
    expect(next.filters.query).toBe('rxjs');
    expect(previous.filters.query).toBe('');
  });

  it('xóa course đang chọn vẫn giữ selected ID hợp lệ', () => {
    const previous = stateWithCourses();

    const next = reduceCatalog(previous, {
      type: 'courseRemovedLocally',
      courseId: 'A',
    });

    expect(next.courses.map(c => c.id)).toEqual(['B']);
    expect(next.selectedCourseId).toBe('B');
    expect(previous.courses.map(c => c.id)).toEqual(['A', 'B']);
    expect(previous.selectedCourseId).toBe('A');
  });
});
```

**Trong file test thực tế**, các case trên cùng một `describe` nên có các fixture được tạo mới mỗi test. `Course` và nested fields có kiểu `readonly`, nhưng Jasmine assertions còn xác nhận những object cũ không bị đổi.

## 24. Test chống mutation với deep-freeze và no-op

Sự thật quan trọng: một test chỉ so `next` có thể pass **ngay cả khi reducer đã sửa trực tiếp input**. Một cách tăng độ an toàn là freeze input trong test.

```ts
function deepFreeze<T>(value: T): T {
  if (
    value === null
    || typeof value !== 'object'
  ) {
    return value;
  }

  for (const child of Object.values(value)) {
    deepFreeze(child);
  }

  return Object.freeze(value);
}
```

Hàm trên thích hợp cho **plain object/array acyclic trong fixture**; nó không được thiết kế làm thư viện hỗ trợ Map/Set/circular references hoặc object đặc biệt trong sản phẩm.

Test:

```ts
it('không mutate state/action đầu vào', () => {
  const state = deepFreeze({
    ...initialCatalogState,
    courses: [
      {
        id: 'A',
        title: 'Angular',
        metadata: { language: 'vi' as const, tags: ['Signals'] },
        sections: [{
          id: 'S1',
          title: 'Chương 1',
          lessons: [{
            id: 'L1',
            title: 'Bài 1',
            completed: false,
          }],
        }],
      },
    ],
  });

  const action = deepFreeze({
    type: 'lessonCompletionChanged' as const,
    courseId: 'A',
    sectionId: 'S1',
    lessonId: 'L1',
    completed: true,
  });

  const next = reduceCatalog(state, action);

  expect(next.courses[0].sections[0].lessons[0].completed)
    .toBeTrue();
  expect(state.courses[0].sections[0].lessons[0].completed)
    .toBeFalse();
});
```

Nếu reducer cố `push`, `splice` hoặc gán vào object frozen, runtime trong strict mode thường phát lỗi. Không dùng freeze để thay cho kiểm thử chính sách nghiệp vụ; nó chỉ tăng khả năng bắt mutation.

### Kiểm tra action payload không bị mutate

Ví dụ code sai:

```ts
case 'courseAdded':
  (action.course.metadata.tags as string[]).push('default');
```

Không những sửa payload action, reducer còn làm cho **cùng action object** có thể tạo ra kết quả khác ở lần chạy sau. Điều này phá tính thuần và khiến debug/action replay khó tin cậy.

Hãy tạo object riêng khi cần chuẩn hóa:

```ts
const incoming: Course = {
  ...action.course,
  metadata: {
    ...action.course.metadata,
    tags: [...action.course.metadata.tags],
  },
};
```

Chỉ clone ở ranh giới cần thiết, không deep-copy mọi payload không có lý do.

## 25. Test reducer theo chuỗi action và property-based thinking

Các action đơn lẻ không chứng minh mọi quan hệ state đều hợp lệ sau một chuỗi. Thử đi qua:

```text
courseAdded(A)
courseAdded(B)
courseSelected(A)
lessonCompletionChanged(A,S1,L1,true)
courseRemovedLocally(A)
queryChanged('rxjs')
filtersReset
```

Sau **mỗi action**, kiểm tra invariant:

```ts
function expectValidCatalog(state: CatalogState): void {
  const ids = state.courses.map(c => c.id);

  // ID course duy nhất.
  expect(new Set(ids).size).toBe(ids.length);

  // Selection luôn null hoặc tồn tại trong danh sách.
  if (state.selectedCourseId !== null) {
    expect(ids).toContain(state.selectedCourseId);
  }

  // Metadata và nested collection có shape mong muốn.
  for (const course of state.courses) {
    expect(Array.isArray(course.sections)).toBeTrue();

    for (const section of course.sections) {
      expect(Array.isArray(section.lessons)).toBeTrue();
    }
  }
}
```

Ví dụ test chuỗi:

```ts
// Đặt COURSE_A và COURSE_B từ phần 4 trong catalog-fixtures.ts.
import { COURSE_A, COURSE_B } from './catalog-fixtures';

it('giữ bất biến khi kết hợp nhiều hành động', () => {
  const actions: CatalogAction[] = [
    { type: 'courseAdded', course: COURSE_A },
    { type: 'courseAdded', course: COURSE_B },
    { type: 'courseSelected', courseId: 'A' },
    {
      type: 'lessonCompletionChanged',
      courseId: 'A',
      sectionId: 'S1',
      lessonId: 'L1',
      completed: true,
    },
    { type: 'courseRemovedLocally', courseId: 'A' },
    { type: 'queryChanged', query: 'rxjs' },
    { type: 'filtersReset' },
  ];

  let current: CatalogState = initialCatalogState;

  for (const action of actions) {
    const before = current;
    current = reduceCatalog(current, action);

    expectValidCatalog(current);

    // Không yêu cầu state mới luôn khác before;
    // no-op hợp lệ thì phải được phép giữ reference cũ.
    expect(before.courses.every(c => typeof c.id === 'string'))
      .toBeTrue();
  }

  expect(current.courses.map(c => c.id)).toEqual(['B']);
  expect(current.selectedCourseId).toBe('B');
  expect(current.filters.query).toBe('');
});
```

Khi dùng property-based testing, có thể sinh các chuỗi action nhiều thứ tự và kiểm tra invariant. Tuy nhiên, test sinh ngẫu nhiên **không thay thế** những case có tên rõ như “xóa item đang chọn”, “target không tồn tại”, “toggle cùng giá trị” và “nested update chỉ tạo reference mới trên đường dẫn”.

## 26. Các trường hợp khó: `undefined`, `null`, ID trùng, array rỗng và API mutable

### 26.1. `undefined` không phải lệnh xóa mặc định

```ts
const next = {
  ...previous,
  title: maybeTitle,
};
```

Nếu `maybeTitle === undefined`, bạn vừa thay trường `title` bằng `undefined`; không phải “không sửa title”. Hãy dùng action mang kiểu rõ hoặc điều kiện trước khi spread.

Với optional field, muốn xóa hẳn field:

```ts
const { optionalNote: _ignored, ...rest } = previous;
const next = rest;
```

Đừng coi `undefined`, `null` và **vắng mặt thuộc tính** là một điều nếu API/nghiệp vụ phân biệt chúng.

### 26.2. Cập nhật ID không tìm thấy

Nên có policy tường minh:

- `courseRenamed` vào ID không có → no-op hoặc action lỗi ở lớp ngoài.
- `courseAdded` với ID đã có → no-op hoặc validation error.
- `courseUpserted` → insert nếu thiếu, update nếu có, **phải có action riêng** để biểu đạt ý định.

Không tạo placeholder Course rỗng trong reducer chỉ vì một update nhắm ID chưa có.

### 26.3. Mảng rỗng

```ts
const removed = courses.filter(c => c.id !== 'A');
```

Nếu sau khi xóa mảng rỗng, `selectedCourseId` phải là `null`. Test case chỉ có một Course rất quan trọng, vì code lấy `courses[0].id` mà không dùng optional chaining có thể throw.

### 26.4. Payload tới từ nguồn mutable

HTTP JSON mặc định là object/array runtime có thể mutate. Một nơi khác có thể giữ cùng object và sửa nó nếu bạn truyền thẳng reference vào Store.

Có thể quy định: **sau khi nhận response, mã nguồn ngoài reducer không được mutate những object đã giao cho Store**. Ở ranh giới dữ liệu nhạy cảm hoặc adapter bên ngoài không tin cậy, hãy tạo bản mapper/cloner theo shape có kiểm soát:

```ts
function mapCourseFromApi(raw: Course): Course {
  return {
    ...raw,
    metadata: {
      ...raw.metadata,
      tags: [...raw.metadata.tags],
    },
    sections: raw.sections.map(section => ({
      ...section,
      lessons: section.lessons.map(lesson => ({
        ...lesson,
      })),
    })),
  };
}
```

Đây là ví dụ **clone theo cấu trúc biết trước**, không phải validation của dữ liệu từ API. Với JSON không đáng tin cậy, cần thêm bước kiểm tra runtime shape, ID và giá trị.

### 26.5. Tham chiếu trùng ở hai vị trí

Nếu cùng object Lesson xuất hiện ở nhiều nơi do cache hoặc reuse, việc mutate nó trực tiếp có thể ảnh hưởng **nhiều vị trí cùng lúc**. Immutable update sẽ tạo object mới chỉ cho vị trí được sửa. Nếu Lesson thực sự là một entity dùng chung, cân nhắc normalize để có **một bản canonical theo ID**.

## 27. Khi nào nên tính lại, khi nào nên lưu state?

Không phải mọi giá trị cần nằm trong reducer.

Ví dụ số bài đã hoàn thành có thể được suy ra:

```ts
const completedCount = computed(() =>
  store.state().courses.reduce(
    (total, course) =>
      total + course.sections.reduce(
        (sum, section) =>
          sum + section.lessons.filter(
            lesson => lesson.completed,
          ).length,
        0,
      ),
    0,
  ),
);
```

Nếu đã lưu `completed` ở từng Lesson, giữ thêm `completedCount` **writable** sẽ yêu cầu mỗi action liên quan bài học phải sửa cả hai. Điều đó tạo nguy cơ lệch state. Dùng `computed` hoặc NgRx selector làm **giá trị dẫn xuất** trừ khi có lý do hiệu năng/nguồn dữ liệu riêng.

Tương tự:

- `selectedCourse` suy ra từ `selectedCourseId + courses`.
- `visibleCourses` suy ra từ `filters + courses`.
- `canSave` suy ra từ validity, dirty state và request state.
- `isEmpty` suy ra từ danh sách, nhưng **không** đánh đồng empty với API error.

### Tránh side effect trong selector

```ts
// Sai về ý nghĩa selector:
const selectedCourse = computed(() => {
  const found = state().courses.find(...);
  localStorage.setItem('selected-course', found?.id ?? '');
  return found;
});
```

Selector/computed phải là phép dẫn xuất. Lưu bền hoặc logging là side effect cần owner/lifecycle và chính sách riêng.

## 28. Checklist code review và các lỗi thường gặp

| Sai lầm | Hậu quả | Cách sửa |
| --- | --- | --- |
| `state.courses.push(course)` | Sửa snapshot cũ | `[...state.courses, course]` |
| `state.courses.splice(index, 1)` | Mutation array cũ | `filter`, hoặc `splice` trên bản copy |
| `state.courses.sort(...)` | Đổi thứ tự state cũ | `[...state.courses].sort(...)` |
| `state.course.title = ...` | Mutation object | `{ ...course, title }` |
| `{...state}` rồi `state.courses[0].title=...` | Spread ngoài **không copy nested** | Copy từng cấp trên đường dẫn |
| `return {...state}` cho mọi action | Recompute không cần thiết | Trả `state` cho no-op |
| Action target không có vẫn `.map` tất cả | Array mới dù không có thay đổi | Guard tồn tại trước |
| `readonly` bị hiểu là deep-freeze | Mutate runtime vẫn có thể xảy ra | Immutable contract + test |
| Deep-copy toàn state cho mỗi lần gõ | Tốn chi phí, phá structural sharing | Chỉ copy đường dẫn sửa |
| Không cập nhật selection sau xóa | State vi phạm invariant | Cập nhật nhiều field trong một transition |
| Action dùng array index làm identity | Có thể sửa nhầm khi sort/filter | Dùng ID nghiệp vụ |
| Dùng `Object.assign(state, changes)` | Sửa state cũ | Object spread hoặc target mới |
| Chỉ so giá trị output trong test | Không phát hiện mutation quá trình | Freeze input và test reference |
| Dùng `@ngrx/entity` rồi nhét nested object thiếu field | Thay nông làm mất metadata | Spread nested object đầy đủ |
| Coi NgRx `createReducer` tự làm immutable | Mutation vẫn sai | Dùng spread/map/filter/adapter đúng |
| Reducer gọi HTTP hoặc storage | Side effect lặp, khó test/replay | Effect/facade/service có owner |
| Tạo ID bằng `Math.random()` trong reducer | Kết quả không xác định | Sinh ID ngoài rồi gửi action |
| Store và Signal giữ hai bản writable giống nhau | Dễ lệch trạng thái | Chọn nguồn chân lý |
| Cập nhật course mới từ HTTP stale | Data mới bị ghi đè | Guard request ID + RxJS cancellation |
| Mutation với `switchMap` không xét backend | Unsubscribe không rollback server | Chọn concurrency/idempotency phù hợp |

### Checklist tối thiểu

- [ ] Action có `type` và payload rõ, dùng **ID** thay vì index nếu có thể.
- [ ] Reducer không truy cập Router, HttpClient, storage, clock, random hoặc logging.
- [ ] Không mutate `previous`, `action` hay nested object đã chia sẻ.
- [ ] Mọi cấp trên đường dẫn thay đổi đều có reference mới.
- [ ] Những nhánh không liên quan giữ reference cũ.
- [ ] No-op trả `previous`.
- [ ] Các bất biến nghiệp vụ vẫn đúng khi thêm/xóa/cập nhật.
- [ ] Chỉ có một owner cho writable state; derived state dùng `computed`/selector.
- [ ] Với collection lớn, đã xem xét normalization/EntityAdapter.
- [ ] Nếu dùng adapter, hiểu rằng update là **nông**, không tự deep-merge.
- [ ] Có test nested update và `Object.freeze`/deep-freeze.
- [ ] Có test ID không tìm thấy, cùng giá trị, mảng rỗng và xóa item đang chọn.
- [ ] Thời điểm HTTP/Effect thực thi tách khỏi transition.
- [ ] Đã xác định khi nào incoming API object được chuẩn hóa/validate.

## 29. Bài tập thực hành: cập nhật catalog bất biến

Cho state ban đầu:

```ts
const start: CatalogState = {
  courses: [
    {
      id: 'A',
      title: 'Angular',
      metadata: {
        language: 'vi',
        tags: ['Signals'],
      },
      sections: [
        {
          id: 'S1',
          title: 'Signals',
          lessons: [
            { id: 'L1', title: 'signal()', completed: false },
            { id: 'L2', title: 'computed()', completed: true },
          ],
        },
      ],
    },
    {
      id: 'B',
      title: 'RxJS',
      metadata: {
        language: 'vi',
        tags: ['Observable'],
      },
      sections: [],
    },
  ],
  selectedCourseId: 'A',
  filters: {
    query: '',
    onlyIncomplete: false,
  },
};
```

Mỗi bài toán dưới đây là **một ca độc lập** bắt đầu từ `start`, trừ khi có mô tả một chuỗi hành động rõ ràng. Không cộng dồn các thay đổi của hai ca độc lập rồi dùng kết quả làm giả định cho ca tiếp theo.

| Ca | Action | Kết quả cần chứng minh |
| --- | --- | --- |
| A | Đổi title Course A thành `'Angular nâng cao'` | A object mới, Course B giữ reference |
| B | Đổi `Lesson L1.completed` thành `true` | Đủ cấp mới; `Lesson L2` giữ reference |
| C | Đặt `Lesson L1.completed=false` như cũ | Reducer trả `start` |
| D | Đổi `filters.query='rxjs'` | `filters` mới, `courses` giữ reference |
| E | Thêm tag `'NgRx'` vào Course A | `metadata` và `tags` mới, không sửa array cũ |
| F | Thêm tag `'Signals'` đã có | No-op, không trùng tag |
| G | Xóa Course A đang được chọn | Danh sách `[B]`, selection chuyển B |
| H | Xóa Course B rồi xóa Course A (chuỗi) | Danh sách rỗng, selection `null` |
| I | Chuyển vị trí Course B lên trước A | Array mới, Course object giữ reference |
| J | Sửa course ID không tồn tại | No-op, không tạo array mới |
| K | Nhận payload API có reference mutable | Tạo snapshot riêng theo contract |
| L | Chuyển sang `@ngrx/entity` | Giữ ID và bất biến nested khi `updateOne` |

### Yêu cầu chi tiết

1. Viết `CatalogState` và `CatalogAction` có typed readonly.
2. Viết `reduceCatalog` thuần với action `courseRenamed`, `courseRemovedLocally`, `lessonCompletionChanged`, `queryChanged`, `courseTagAdded`.
3. Với A, assert `next.courses[0] !== start.courses[0]`, `next.courses[1] === start.courses[1]`.
4. Với B, assert reference mới ở `state`, `courses[]`, `Course A`, `sections[]`, `Section S1`, `lessons[]`, `Lesson L1`; reference `Course B` và `Lesson L2` giữ.
5. Với C/J, assert `expect(next).toBe(start)`.
6. Với D, assert `next.courses === start.courses` và `next.filters !== start.filters`.
7. Với E/F, không sửa `metadata.tags` cũ bằng `push`.
8. Với G/H, test business invariant `selectedCourseId === null || courses.some(c=>c.id===selectedCourseId)`.
9. Viết `moveItem<T>` trả `previous` nếu index sai hoặc bằng nhau.
10. Viết một `deepFreeze` cho fixture plain object/array và dùng nó để bắt mutation.
11. Chuyển action trong ví dụ sang NgRx `createActionGroup`/`createReducer` mà vẫn giữ transition thuần.
12. Chuyển state `courses` sang `EntityState<Course>`, dùng `adapter.updateOne`; giải thích giới hạn update nông.
13. Dùng Signals `.update` để dispatch reducer và `computed` tính `completedLessonsCount`.
14. Giải thích tại sao `structuredClone` mọi lần thường không tối ưu bằng structural sharing.
15. Nêu ít nhất ba trường hợp mà immutable update **vẫn có thể tạo state nghiệp vụ sai** nếu thiếu guard.

<details>
<summary>Gợi ý tự đối chiếu</summary>

1. `readonly Course[]`, `readonly Section[]`, `readonly Lesson[]` và type union cho action.
2. Mỗi nhánh tạo state mới chỉ nếu thật sự thay đổi; dùng `map/filter/spread` và guard.
3. Đường dẫn A mới, B reference cũ.
4. Chỉ copy đúng đường tới L1, mọi nhánh không liên quan giữ reference.
5. ID sai hoặc giá trị không đổi là no-op, không tạo object mới chỉ để render.
6. Nested filters mới nhưng courses và course objects cũ.
7. `{ ...course, metadata: {...course.metadata, tags:[...course.metadata.tags,'NgRx']} }`.
8. Xóa A rồi B (trong chuỗi) phải đưa selection về null khi array rỗng.
9. Copy array rồi dùng `splice` trên **copy**, hoặc `slice/spread` đúng chỉ số.
10. Deep-freeze test plain object; nếu reducer mutate thì test có thể throw ở strict mode.
11. NgRx `on`/`createReducer` không tự làm immutable; callback vẫn cần phép cập nhật thuần.
12. `EntityAdapter` giúp CRUD theo ID; nested changes cần spread đầy đủ, không deep-merge tự động.
13. `stateWritable.update(prev => reduceCatalog(prev, action))`; `computed` chỉ tính derived state.
14. Deep clone làm mọi nhánh đổi reference và tăng chi phí; structural sharing chỉ copy đường dẫn sửa.
15. Xóa course mà quên selection; thêm ID trùng; dùng array index thay ID sau sort; cập nhật nested field không phù hợp schema.

</details>

## Ghi nhớ

**Cập nhật bất biến là tạo state mới mà không sửa state cũ, đồng thời chỉ copy những object/array nằm trên đường dẫn thực sự thay đổi.** Với object, dùng spread; với array, dùng `map`, `filter`, `slice`, `[...items]` hoặc thao tác `splice/sort` trên **bản copy**. Với cấu trúc `Course → Section → Lesson`, phải tạo reference mới ở từng cấp từ root tới lesson được sửa và giữ reference mọi nhánh không liên quan. Action không tác dụng cần trả lại `previous`, còn action có tác dụng phải duy trì bất biến nghiệp vụ như selection hợp lệ. Angular Signals, NgRx reducers, selectors và EntityAdapter đều hưởng lợi từ structural sharing; nhưng **`readonly`, `createReducer` hoặc adapter không tự sửa code mutation**. Đặt HTTP và side effect ở lớp có owner rõ ràng, và kiểm thử cả **giá trị, không mutate input, no-op và identity của nhánh không đổi**.

## Tham khảo chính thức

- [Angular — Signals](https://angular.dev/guide/signals): `signal`, `.update`, `computed`, equality và dẫn xuất state.
- [NgRx — Store](https://ngrx.io/guide/store): action, reducer và selector trong kiến trúc NgRx.
- [NgRx — Reducers](https://ngrx.io/guide/store/reducers): `createReducer`, `on`, bất biến và reducer thuần.
- [NgRx — Actions](https://ngrx.io/guide/store/actions): `createActionGroup`, payload có kiểu và action creators.
- [NgRx — Selectors](https://ngrx.io/guide/store/selectors): selector, memoization và dẫn xuất state.
- [NgRx — Entity](https://ngrx.io/guide/entity): `EntityState`, `createEntityAdapter`, các thao tác update theo ID.
- [JavaScript — Array.prototype.map (MDN)](https://developer.mozilla.org/en-US/docs/Web/JavaScript/Reference/Global_Objects/Array/map): tạo array mới từ các phần tử.
- [JavaScript — Array.prototype.filter (MDN)](https://developer.mozilla.org/en-US/docs/Web/JavaScript/Reference/Global_Objects/Array/filter): tạo array mới khi lọc.
