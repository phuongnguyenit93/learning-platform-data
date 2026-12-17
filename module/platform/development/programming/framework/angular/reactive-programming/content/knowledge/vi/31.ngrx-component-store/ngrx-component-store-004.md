# Cập nhật bằng updater với logic thuần

Một màn hình quản lý kế hoạch học tập trong Angular cho phép đổi tên khóa học, đánh dấu bài đã hoàn thành, chọn khóa học hiện hành và tìm dữ liệu từ API. Nếu sửa trực tiếp `this.get().courses[0].title` hoặc cập nhật state trong các callback `subscribe` rời rạc, giá trị có thể bị thay đổi nhưng cơ chế chọn dữ liệu và render không nhận ra, hoặc nhiều yêu cầu bất đồng bộ ghi đè lên nhau.

Bài **“Cập nhật bằng updater với logic thuần”** thuộc chương **NgRx ComponentStore** của module **ANGULAR_REACTIVE_PROGRAMMING**. Module tập trung tổ chức trạng thái và luồng sự kiện trong Angular với **Signals, RxJS và NgRx**, kết hợp dữ liệu đồng bộ và bất đồng bộ, kiểm soát đăng ký, hủy yêu cầu cũ và kiểm thử các chuyển đổi trạng thái.

**Ý chính:** `ComponentStore.updater` nhận state hiện hành và một payload; logic bên trong trả về state kế tiếp, không sửa snapshot cũ, không làm side effect và bảo toàn các bất biến nghiệp vụ.

Sau bài học, bạn sẽ:

1. Phân biệt `updater`, `setState`, `patchState`, `select`, `selectSignal` và `effect`.
2. Viết hàm chuyển trạng thái thuần có kiểu `State × Payload → State`.
3. Cập nhật object, array và cấu trúc lồng nhau bằng structural sharing.
4. Dùng guard để action không có tác dụng trả chính state cũ.
5. Thiết kế updater giữ selection và dữ liệu danh sách nhất quán.
6. Tách I/O và cancellation sang ComponentStore Effect.
7. Dẫn xuất state với RxJS selectors hoặc Signals `computed`.
8. Kiểm thử giá trị, tham chiếu, lỗi HTTP, teardown và trường hợp request quá hạn.

## 1. Vì sao dùng ComponentStore?

`ComponentStore<State>` của `@ngrx/component-store` giúp tổ chức **local/feature state** khi một component có nhiều thao tác đồng bộ và bất đồng bộ. Nó cung cấp các cổng đọc/ghi có hợp đồng rõ ràng.

```mermaid
flowchart LR
  UI["Angular Component"] --> U["updater: đồng bộ"]
  UI --> FX["effect: bất đồng bộ"]
  FX --> HTTP["HttpClient"]
  HTTP --> U
  U --> ST["ComponentStore state"]
  ST --> SEL["select / selectSignal"]
  SEL --> VIEW["Template / computed"]
```

Ví dụ một màn hình kế hoạch học:

```text
PlannerState
  courses[]              — danh sách khóa học
  selectedCourseId       — khóa học đang xem
  progressFilter         — tất cả/chưa hoàn thành
  searchTerm             — từ khóa lọc cục bộ
  loadStatus             — idle/loading/success/error
  pendingRequestId       — ID request hiện hành
  errorMessage           — lỗi đã chuẩn hóa cho UI
```

`updater` thích hợp với việc đổi tên Course, đánh dấu Lesson và chọn Course. `effect` thích hợp với HTTP, retry, cancellation, logging và điều phối sự kiện bất đồng bộ. Selector chỉ đọc/dẫn xuất dữ liệu; UI không cần một bản WritableSignal riêng sao chép state của ComponentStore.

## 2. Hợp đồng: state trước và payload tạo state sau

Một updater có bản chất:

\[
S_{\text{next}} = U(S_{\text{previous}}, P)
\]

Trong đó `U` là hàm chuyển trạng thái thuần và `P` là payload.

Ví dụ nhỏ:

```ts
import { Injectable } from '@angular/core';
import { ComponentStore } from '@ngrx/component-store';

interface CounterState {
  readonly count: number;
}

@Injectable()
export class CounterStore extends ComponentStore<CounterState> {
  constructor() {
    super({ count: 0 });
  }

  readonly add = this.updater(
    (state, amount: number): CounterState => ({
      ...state,
      count: state.count + amount,
    }),
  );
}
```

Khi Angular inject một `CounterStore`, mã tiêu thụ có thể gọi `store.add(2)` hoặc `store.add(3)`. `updater` áp dụng transition lên state hiện tại, không cần component giữ thêm biến `count` rồi tự đồng bộ.

### Sáu tiêu chí của updater thuần

- **Không mutate:** không gán vào `state`, nested array/object hoặc payload.
- **Không I/O:** không gọi HTTP, `localStorage`, Router, `subscribe`, DOM hoặc analytics.
- **Có tính xác định:** cùng input cho cùng giá trị đầu ra.
- **Không đọc nguồn ẩn:** không tự gọi `Date.now()`, `Math.random()` hay mutable global.
- **Bảo vệ bất biến nghiệp vụ:** ID được chọn hợp lệ, không tạo entity trùng.
- **No-op đúng nghĩa:** không thay đổi thật thì trả chính `state` cũ.

Không nên viết:

```ts
readonly wrongSet = this.updater(
  (state, count: number) => {
    (state as { count: number }).count = count;
    return state;
  },
);
```

Với reference cũ, các cơ chế memoization/equality có thể không thấy thay đổi. Nếu cần ghi timestamp, hãy tạo nó **bên ngoài updater** rồi đưa qua payload:

```ts
interface SavedEvent {
  readonly savedAt: number;
}

function markSaved(
  state: { readonly savedAt: number | null },
  event: SavedEvent,
) {
  return state.savedAt === event.savedAt
    ? state
    : { ...state, savedAt: event.savedAt };
}
```

## 3. So sánh các API ghi và đọc

| API | Vai trò | Khi nên dùng |
| --- | --- | --- |
| `super(initialState)` | Khởi tạo snapshot | Trong constructor store |
| `setState(value)` | Thay toàn state | Thiết lập hoặc reset có chủ đích |
| `patchState(partial)` | Patch **nông** thuộc tính state | Thay vài field đơn giản |
| `updater((state,value)=>next)` | Transition đồng bộ có logic/invariant | Nested update, selection, no-op |
| `effect(origin$ => output$)` | Điều phối side effect và async | HTTP, retry, hủy request, logging |
| `select(...)` | Dẫn xuất Observable | `AsyncPipe`, RxJS composition |
| `selectSignal(...)` | Dẫn xuất Angular Signal | `computed`, template dùng Signals |

`patchState` không deep-merge một object lồng nhau. Ví dụ trong class:

```ts
this.patchState({ loadStatus: 'loading' });
```

có thể phù hợp khi chỉ thay trạng thái tải. Nhưng nếu muốn đổi `Lesson.completed` bên trong `courses[]`, không dùng:

```ts
const courses = this.get().courses;
(courses[0].lessons[0] as { completed: boolean }).completed = true;
this.patchState({ courses });
```

Đây là **mutation**: array và nested objects vẫn thuộc snapshot cũ. Hãy dùng một updater có helper pure, copy đúng các cấp bị thay.

`setState` thay toàn state, còn `updater` có thể diễn đạt nhiều luật liên quan cùng lúc. Updater không làm thay công việc async của Effect.

## 4. Mô hình dữ liệu xuyên suốt

```ts
// planner.model.ts
export interface Lesson {
  readonly id: string;
  readonly title: string;
  readonly completed: boolean;
  readonly estimateMinutes: number;
}

export interface Course {
  readonly id: string;
  readonly title: string;
  readonly lessons: readonly Lesson[];
}

export type ProgressFilter = 'all' | 'incomplete';
export type LoadStatus = 'idle' | 'loading' | 'success' | 'error';

export interface PlannerState {
  readonly courses: readonly Course[];
  readonly selectedCourseId: string | null;
  readonly progressFilter: ProgressFilter;
  readonly searchTerm: string;
  readonly loadStatus: LoadStatus;
  readonly pendingRequestId: string | null;
  readonly errorMessage: string | null;
}

export interface RenameCourse {
  readonly courseId: string;
  readonly title: string;
}

export interface SetLessonCompleted {
  readonly courseId: string;
  readonly lessonId: string;
  readonly completed: boolean;
}

export interface RemoveCourse {
  readonly courseId: string;
}

export interface BeginLoad {
  readonly query: string;
  readonly requestId: string;
}

export interface LoadSucceeded {
  readonly requestId: string;
  readonly courses: readonly Course[];
}

export interface LoadFailed {
  readonly requestId: string;
  readonly message: string;
}
```

Khởi tạo state bất biến:

```ts
// planner.state.ts
import type { PlannerState } from './planner.model';

export const initialPlannerState: PlannerState = {
  courses: [],
  selectedCourseId: null,
  progressFilter: 'all',
  searchTerm: '',
  loadStatus: 'idle',
  pendingRequestId: null,
  errorMessage: null,
};
```

Fixtures:

```ts
// planner.fixtures.ts
import type { Course } from './planner.model';

export const COURSE_A: Course = {
  id: 'A',
  title: 'Angular Reactive Programming',
  lessons: [
    { id: 'L1', title: 'Writable Signals', completed: false, estimateMinutes: 25 },
    { id: 'L2', title: 'Computed Signals', completed: true, estimateMinutes: 30 },
  ],
};

export const COURSE_B: Course = {
  id: 'B',
  title: 'RxJS căn bản',
  lessons: [
    { id: 'L3', title: 'Observable', completed: false, estimateMinutes: 40 },
  ],
};
```

Quy ước nghiệp vụ:

1. `Course.id` duy nhất trong `courses`.
2. `Lesson.id` duy nhất trong phạm vi một Course.
3. `selectedCourseId` bằng `null` hoặc tồn tại trong `courses`.
4. `estimateMinutes` hữu hạn, không âm; response từ HTTP được runtime-validate trước khi đưa vào state.
5. Danh sách Lesson có thể rỗng; policy xác định rõ nó có được tính là “chưa hoàn thành” hay không.
6. Đổi L1 không được mutate L2 hoặc Course B.

## 5. Hàm thuần cập nhật object và array

Tách transition ra khỏi ComponentStore để test mà không cần Angular:

```ts
// planner.transitions.ts
import type {
  PlannerState, RenameCourse,
} from './planner.model';

export function renameCourseInState(
  previous: PlannerState,
  payload: RenameCourse,
): PlannerState {
  const target = previous.courses.find(
    c => c.id === payload.courseId,
  );

  if (target === undefined || target.title === payload.title) {
    return previous;
  }

  return {
    ...previous,
    courses: previous.courses.map(course =>
      course.id === payload.courseId
        ? { ...course, title: payload.title }
        : course,
    ),
  };
}
```

Khi đổi tên Course A:

```text
PlannerState'       mới
  courses[]'        mới
    Course A'       mới
    Course B        giữ reference
  selectedCourseId  giữ
  progressFilter    giữ
```

`find` guard trước `map` tránh tạo array mới khi ID không tồn tại hoặc tiêu đề giống cũ.

**Sai:**

```ts
const course = previous.courses.find(c => c.id === payload.courseId);
if (course) {
  (course as { title: string }).title = payload.title;
}
return previous;
```

**Đúng:** trả snapshot mới và giữ Course B cùng reference.

Nếu thao tác đổi tên yêu cầu title không rỗng, lớp UI/command nên validate trước. Với **bản nháp đang gõ**, chuỗi rỗng tạm thời vẫn có thể hợp lệ; đừng áp validation của bản ghi đã submit để xóa trạng thái draft đang soạn.

## 6. Cập nhật nested Lesson mà không mutate state cũ

Một Lesson nằm trong Course, còn Course nằm trong array. Khi đánh dấu L1 là hoàn thành, cần copy **đường dẫn được thay**:

```ts
// planner.transitions.ts (tiếp)
import type { SetLessonCompleted } from './planner.model';

export function setLessonCompletedInState(
  previous: PlannerState,
  payload: SetLessonCompleted,
): PlannerState {
  const course = previous.courses.find(
    c => c.id === payload.courseId,
  );
  const lesson = course?.lessons.find(
    l => l.id === payload.lessonId,
  );

  if (
    course === undefined
    || lesson === undefined
    || lesson.completed === payload.completed
  ) {
    return previous;
  }

  const courses = previous.courses.map(c =>
    c.id !== payload.courseId
      ? c
      : {
          ...c,
          lessons: c.lessons.map(l =>
            l.id !== payload.lessonId
              ? l
              : { ...l, completed: payload.completed },
          ),
        },
  );

  return { ...previous, courses };
}
```

Khi `SetLessonCompleted({courseId:'A',lessonId:'L1',completed:true})`:

```text
PlannerState'                     mới
  courses[]'                      mới
    Course A'                     mới
      lessons[]'                  mới
        Lesson L1'                mới
        Lesson L2                 giữ reference
    Course B                      giữ reference
  selectedCourseId                giữ primitive
```

Hàm cập nhật này có đặc điểm quan trọng:

- Không tìm thấy Course → **no-op**, trả `previous`.
- Không tìm thấy Lesson → **no-op**.
- `completed` giống cũ → **no-op**.
- Có thay đổi → tạo `PlannerState`, `courses[]`, Course A, `lessons[]`, Lesson L1 mới.
- Course B và Lesson L2 giữ cùng object.

Phản ví dụ:

```ts
// SAI dù đã copy root object:
const next = { ...previous };
(next.courses[0].lessons[0] as { completed: boolean }).completed = true;
```

`next.courses` vẫn cùng array với `previous.courses`; object ở các cấp dưới cũng vẫn bị chia sẻ.

### Tại sao không deep-clone toàn state?

`structuredClone(previous)` có thể tạo một graph mới cho nhiều loại dữ liệu, nhưng nó đổi reference **cả phần không thay**, làm selectors tính lại vô ích và tốn bộ nhớ. Structural sharing chỉ copy những node trên đường dẫn thay đổi.

### `readonly` không phải `Object.freeze()`

TypeScript `readonly` bảo vệ một phần ở compile-time, không ngăn mọi mutation runtime qua cast hoặc JavaScript thuần. Viết updater đúng quy tắc và bổ sung test để phát hiện lỗi.

## 7. Cập nhật array: thêm, xóa, chọn khóa học

### Thêm Course không trùng ID

```ts
// planner.transitions.ts (tiếp)
import type { Course, RemoveCourse } from './planner.model';

export function addCourseInState(
  previous: PlannerState,
  newCourse: Course,
): PlannerState {
  if (previous.courses.some(c => c.id === newCourse.id)) {
    return previous;
  }

  return {
    ...previous,
    courses: [...previous.courses, newCourse],
  };
}
```

Không dùng:

```ts
// SAI: sửa array đang thuộc previous.
(previous.courses as Course[]).push(newCourse);
```

`newCourse` phải được coi là **immutable** sau khi đưa vào store. Nếu API hoặc một thư viện khác vẫn giữ reference và có thể sửa nó, hãy map/clone dữ liệu ở ranh giới nhận vào trước khi gọi updater.

### Xóa Course và xử lý selection liên quan

```ts
export function removeCourseInState(
  previous: PlannerState,
  payload: RemoveCourse,
): PlannerState {
  if (!previous.courses.some(c => c.id === payload.courseId)) {
    return previous;
  }

  const courses = previous.courses.filter(
    c => c.id !== payload.courseId,
  );

  const selectedCourseId =
    previous.selectedCourseId === payload.courseId
      ? courses[0]?.id ?? null
      : previous.selectedCourseId;

  return {
    ...previous,
    courses,
    selectedCourseId,
  };
}
```

Chính sách trong ví dụ: xóa Course đang chọn sẽ chọn Course đầu tiên còn lại; nếu không còn, selection là `null`. Một sản phẩm khác có thể chuyển selection về `null` ngay. Điều quan trọng là **invariant và test khớp nhau**, không phải chọn policy nào là mặc định của ComponentStore.

### Chọn Course hợp lệ

```ts
export function selectCourseInState(
  previous: PlannerState,
  courseId: string | null,
): PlannerState {
  if (previous.selectedCourseId === courseId) {
    return previous;
  }

  if (
    courseId !== null
    && !previous.courses.some(c => c.id === courseId)
  ) {
    return previous;
  }

  return { ...previous, selectedCourseId: courseId };
}
```

Invariant:

```ts
state.selectedCourseId === null
  || state.courses.some(c => c.id === state.selectedCourseId);
```

**Immutability** chỉ yêu cầu không mutate input. **Business invariant** yêu cầu state mới đúng về mặt nghiệp vụ. Có thể viết code immutable nhưng vẫn sai khi xóa Course A mà giữ `selectedCourseId='A'`.

## 8. Updater cho bộ lọc và trạng thái no-op

Bộ lọc là state có thể ghi; danh sách đã lọc là **derived state**.

```ts
// planner.transitions.ts (tiếp)
import type { ProgressFilter } from './planner.model';

export function setSearchTermInState(
  previous: PlannerState,
  term: string,
): PlannerState {
  const normalized = term.trim();

  return previous.searchTerm === normalized
    ? previous
    : { ...previous, searchTerm: normalized };
}

export function setProgressFilterInState(
  previous: PlannerState,
  filter: ProgressFilter,
): PlannerState {
  return previous.progressFilter === filter
    ? previous
    : { ...previous, progressFilter: filter };
}
```

`trim()` phù hợp khi input là **command áp dụng filter**. Nếu đang thiết kế ô nhập lưu bản nháp theo từng ký tự, phải phân biệt `FormControl` draft với query chuẩn hóa để tránh làm mất khoảng trắng người dùng cần nhập.

Hàm lọc thuần:

```ts
export function visibleCourses(
  state: PlannerState,
): readonly Course[] {
  const query = state.searchTerm.toLocaleLowerCase();

  return state.courses.filter(course => {
    const matchTitle =
      course.title.toLocaleLowerCase().includes(query);

    // Policy minh họa: Course chưa có Lesson vẫn tính chưa hoàn thành.
    const incomplete =
      course.lessons.length === 0
      || course.lessons.some(lesson => !lesson.completed);

    return matchTitle && (
      state.progressFilter === 'all' || incomplete
    );
  });
}
```

Nếu một sản phẩm khác coi Course không có Lesson là trạng thái `"not-started"`, hãy thêm policy thay vì tùy tiện dùng `.some()` trên array rỗng.

Không nên đưa thêm `visibleCourses: Course[]` thành một field writable trong Store rồi bắt updater vừa thay `courses` vừa thay `visibleCourses`. Khi có hai nguồn chân lý, chúng có thể lệch nhau. Dùng selector/computed ở tầng đọc.

## 9. Ghép pure helpers vào `CoursePlannerStore`

Các helper trên đã có thể kiểm thử như những hàm TypeScript thuần. ComponentStore công khai chúng dưới dạng updater methods có kiểu, là **ranh giới ghi** cho component.

```ts
// course-planner.store.ts
import { Injectable, computed } from '@angular/core';
import { ComponentStore } from '@ngrx/component-store';
import type {
  Course,
  PlannerState, ProgressFilter,
  RenameCourse, RemoveCourse, SetLessonCompleted,
} from './planner.model';
import { initialPlannerState } from './planner.state';
import {
  renameCourseInState,
  setLessonCompletedInState,
  addCourseInState,
  removeCourseInState,
  selectCourseInState,
  setSearchTermInState,
  setProgressFilterInState,
  visibleCourses,
} from './planner.transitions';

@Injectable()
export class CoursePlannerStore extends ComponentStore<PlannerState> {
  constructor() {
    super(initialPlannerState);
  }

  readonly renameCourse = this.updater(
    (state, payload: RenameCourse): PlannerState =>
      renameCourseInState(state, payload),
  );

  readonly setLessonCompleted = this.updater(
    (state, payload: SetLessonCompleted): PlannerState =>
      setLessonCompletedInState(state, payload),
  );

  readonly addCourse = this.updater(
    (state, course: Course): PlannerState =>
      addCourseInState(state, course),
  );

  readonly removeCourse = this.updater(
    (state, payload: RemoveCourse): PlannerState =>
      removeCourseInState(state, payload),
  );

  readonly selectCourse = this.updater(
    (state, courseId: string | null): PlannerState =>
      selectCourseInState(state, courseId),
  );

  readonly changeSearchTerm = this.updater(
    (state, term: string): PlannerState =>
      setSearchTermInState(state, term),
  );

  readonly changeProgressFilter = this.updater(
    (state, filter: ProgressFilter): PlannerState =>
      setProgressFilterInState(state, filter),
  );

  readonly resetPlanner = this.updater(
    (state): PlannerState =>
      state === initialPlannerState
        ? state
        : initialPlannerState,
  );

  // Các property selector và Effect được thêm ở phần kế tiếp.
}
```

Các snippet được tổ chức theo tên file; ở dự án thật, hãy đặt **một class `CoursePlannerStore` duy nhất**, thêm các property tiếp theo vào class này. Không định nghĩa lại cùng tên trong nhiều file độc lập.

### Cách gọi từ UI

```ts
store.renameCourse({
  courseId: 'A',
  title: 'Angular nâng cao',
});

store.setLessonCompleted({
  courseId: 'A',
  lessonId: 'L1',
  completed: true,
});

store.changeProgressFilter('incomplete');
store.selectCourse('A');
```

Những lời gọi này biểu thị **ý định có ý nghĩa nghiệp vụ**. Component không cần nhìn vào `.get()` rồi tự tính next state.

### Nguyên tắc một updater làm một transition

Không gọi một updater khác **bên trong callback updater** để tạo cascade side effect:

```ts
// SAI về ranh giới:
readonly wrongRemove = this.updater((state, id: string) => {
  this.selectCourse(null); // Side effect ghi state trong lúc tính state.
  return { ...state, courses: state.courses.filter(c => c.id !== id) };
});
```

Thay vào đó, `removeCourseInState` tính **cả** danh sách và selection trong một lần chuyển trạng thái thuần. Tránh trạng thái trung gian sai và giúp replay/test dự đoán được.

## 10. `select` và `selectSignal`: tách đọc khỏi ghi

Bên trong **cùng class `CoursePlannerStore`**, thêm các property đọc:

```ts
readonly state = this.selectSignal(state => state);
readonly courses = this.selectSignal(state => state.courses);
readonly selectedCourseId = this.selectSignal(
  state => state.selectedCourseId,
);
readonly loadStatus = this.selectSignal(
  state => state.loadStatus,
);

// Dùng computed từ @angular/core.
readonly selectedCourse = computed(() => {
  const id = this.selectedCourseId();
  return id === null
    ? null
    : this.courses().find(c => c.id === id) ?? null;
});

readonly filteredCourses = computed(() =>
  visibleCourses(this.state()),
);

readonly completedLessonsCount = computed(() =>
  this.courses().reduce(
    (total, course) =>
      total + course.lessons.filter(l => l.completed).length,
    0,
  ),
);

// Nếu cần RxJS:
readonly courses$ = this.select(state => state.courses);
readonly searchTerm$ = this.select(state => state.searchTerm);
readonly progressFilter$ = this.select(
  state => state.progressFilter,
);

readonly filteredCourses$ = this.select(
  this.courses$,
  this.searchTerm$,
  this.progressFilter$,
  (courses, searchTerm, filter) => {
    const query = searchTerm.toLocaleLowerCase();
    return courses.filter(c =>
      c.title.toLocaleLowerCase().includes(query)
      && (
        filter === 'all'
        || c.lessons.length === 0
        || c.lessons.some(l => !l.completed)
      ),
    );
  },
);
```

Cả Signal computed và RxJS selector đều dẫn xuất từ state canonical. Với một app thực, có thể **chọn một kiểu đọc** chủ đạo để giảm lặp logic, hoặc chuyển hàm thuần `visibleCourses` thành projector dùng chung.

### Sự ổn định của instance

- `this.updater(...)` được tạo khi store instance được khởi tạo, **không tạo trong template**.
- `this.selectSignal(...)` và `computed(...)` cũng được tạo một lần trong store.
- `store.filteredCourses()` chỉ **đọc Signal**.
- `store.filteredCourses$ | async` chỉ dùng Observable đã giữ thành property.
- Không viết getter trả `this.select(...)` mới mỗi lần Angular check template.

### Memoization và equality

Selectors/computed giúp tránh recompute trong những điều kiện thích hợp; nhưng nếu updater mutate object hoặc deep-clone toàn state, các tín hiệu tham chiếu bị sai. Bởi vậy pure immutable transition là **nền tảng** của việc cập nhật UI dự đoán được.

## 11. Scope của ComponentStore theo component

Một store cục bộ thường được cung cấp ngay tại component:

```ts
// course-planner.component.ts
import {
  ChangeDetectionStrategy, Component, inject,
} from '@angular/core';
import { CoursePlannerStore } from './course-planner.store';

@Component({
  selector: 'app-course-planner',
  standalone: true,
  providers: [CoursePlannerStore],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <button type="button" (click)="select('A')">Chọn A</button>

    @if (store.selectedCourse(); as course) {
      <h2>{{ course.title }}</h2>
      <p>{{ course.lessons.length }} bài học</p>
    }

    <p>Đã hoàn thành {{ store.completedLessonsCount() }} bài.</p>
  `,
})
export class CoursePlannerComponent {
  readonly store = inject(CoursePlannerStore);

  select(id: string): void {
    this.store.selectCourse(id);
  }
}
```

`providers: [CoursePlannerStore]` tạo một owner theo **component instance**. Khi component bị destroy, Angular phá provider instance cùng scope; ComponentStore quản lý việc hủy những subscriptions/effects thuộc nó theo lifecycle.

Nếu khai báo store `providedIn:'root'` hoặc đưa provider vào bootstrap, state có thể sống dài qua route và account. Cách đó **không tự sai** nhưng phải có policy reset, namespace và quyền truy cập. Đừng vô tình biến state của một dialog thành singleton toàn app.

## 12. Hai lỗi khó thấy: mutate rồi `.patchState`, và no-op giả

### 12.1. Mutate object trước khi gọi update

```ts
// SAI:
const oldCourses = this.get().courses;
const course = oldCourses.find(c => c.id === 'A');

if (course) {
  (course as { title: string }).title = 'Mới';
}

this.patchState({ courses: oldCourses });
```

Bản chất sai nằm ở mutation trước `patchState`, không phải việc gọi `patchState` tự thân. `patchState` shallow patch không tái tạo những nested references đã bị mutate.

**Sửa:** dùng `renameCourse({courseId:'A',title:'Mới'})`; helper tạo Course object và courses array mới.

### 12.2. Trả object mới cho action không thay gì

```ts
// Chưa tối ưu về identity:
readonly setName = this.updater(
  (state, name: string) => ({ ...state, name }),
);
```

Nếu `name` giống giá trị cũ, vẫn trả root mới. Không nhất thiết là lỗi tính đúng, nhưng làm các consumer phụ thuộc state root phát hiện một reference mới không cần thiết.

```ts
readonly setName = this.updater(
  (state, name: string) =>
    state.name === name ? state : { ...state, name },
);
```

Ở đây snippet dùng state có thuộc tính `name` riêng để minh họa. Với `PlannerState`, hãy dùng `changeSearchTerm`/`renameCourse` đã định nghĩa để không thêm một field `name` không có trong model.

**Nguyên tắc review:** no-op không phải “có next object nhưng data y hệt”; no-op tốt là **trả reference cũ**.

## 13. Không cần copy mọi nhánh khi chỉ đổi một trường

Giả sử updater chỉ thay `progressFilter`:

```ts
return { ...state, progressFilter: 'incomplete' };
```

Tham chiếu `state` mới nhưng `courses` giữ cùng reference; Courses và Lessons cũng giữ. Đây là **structural sharing**.

Bảng tham chiếu kỳ vọng:

| Transition | State root | `courses[]` | Course A | Lesson L1 |
| --- | --- | --- | --- | --- |
| Đổi `progressFilter` thật | Mới | Giữ | Giữ | Giữ |
| Đổi tên Course A | Mới | Mới | Mới | Giữ |
| Đổi `L1.completed` | Mới | Mới | Mới | Mới |
| Chọn Course B | Mới | Giữ | Giữ | Giữ |
| Chọn lại Course B | **Giữ** | Giữ | Giữ | Giữ |
| Sửa Course ID không tồn tại | **Giữ** | Giữ | Giữ | Giữ |

Nếu `Course B` không liên quan tới L1, reference của B vẫn phải giữ khi cập nhật L1. Test object identity (`toBe`) giúp kiểm tra điều này tốt hơn việc chỉ so deep-equal output.

Không có quy tắc “always deep clone” trong ComponentStore. **Copy đúng đường dẫn bị thay** vừa đủ bảo vệ state cũ và giữ memoization của các nhánh khác.

## 14. Updater cho vòng đời request: loading, success, error

State cục bộ còn có `loadStatus`, `pendingRequestId` và `errorMessage`. Chúng vẫn được cập nhật bằng **hàm transition thuần**, không gọi HTTP trong updater.

```ts
// planner.transitions.ts (tiếp)
import type {
  BeginLoad, LoadFailed, LoadSucceeded,
} from './planner.model';

export function beginLoadInState(
  previous: PlannerState,
  payload: BeginLoad,
): PlannerState {
  return {
    ...previous,
    pendingRequestId: payload.requestId,
    loadStatus: 'loading',
    errorMessage: null,
  };
}

export function loadSucceededInState(
  previous: PlannerState,
  payload: LoadSucceeded,
): PlannerState {
  if (previous.pendingRequestId !== payload.requestId) {
    return previous;
  }

  const courses = payload.courses;
  const selectedCourseId =
    previous.selectedCourseId !== null
    && courses.some(c => c.id === previous.selectedCourseId)
      ? previous.selectedCourseId
      : null;

  return {
    ...previous,
    courses,
    selectedCourseId,
    pendingRequestId: null,
    loadStatus: 'success',
    errorMessage: null,
  };
}

export function loadFailedInState(
  previous: PlannerState,
  payload: LoadFailed,
): PlannerState {
  if (previous.pendingRequestId !== payload.requestId) {
    return previous;
  }

  return {
    ...previous,
    pendingRequestId: null,
    loadStatus: 'error',
    errorMessage: payload.message,
  };
}
```

**Policy của ví dụ:** khi bắt đầu tải, giữ danh sách cũ nhưng chuyển `loadStatus='loading'`; khi lỗi, giữ danh sách cũ và lưu error; khi thành công, thay snapshot courses mới. Vì vậy UI phải biết rằng `courses` trong lúc loading/error có thể là **cache cũ**, không phải kết quả tươi.

### Vì sao có `requestId`?

Giả sử:

```text
r1: GET angular bắt đầu
r2: GET rxjs bắt đầu sau đó
r2: thành công → UI hiện rxjs
r1: response đến muộn qua một nguồn khác
```

Nếu không guard, kết quả r1 có thể ghi đè r2. `pendingRequestId` cho phép updater từ chối kết quả không còn thuộc request hiện hành.

```ts
if (previous.pendingRequestId !== payload.requestId) {
  return previous;
}
```

Bất biến này độc lập với HTTP cancellation. Một request bị hủy client vẫn có thể đã được xử lý ở server; dữ liệu cũng có thể đến từ một effect/cache khác không chịu cùng `switchMap`.

### Payload được chuẩn hóa trước khi vào state

`loadSucceededInState` giả định `payload.courses` đã được kiểm tra về shape, ID và nested Lessons. Đưa một array từ HTTP chưa validate trực tiếp vào state có thể khiến selector truy cập `lesson.completed` trên giá trị sai kiểu. TypeScript annotation không kiểm tra JSON runtime.

Nếu hệ thống khác vẫn giữ `payload.courses` và có thể mutate, cần tạo snapshot riêng ở ranh giới HTTP/mapper hoặc quy định ownership bất biến rõ ràng; không copy sâu mọi payload một cách vô nghĩa trong từng updater.

## 15. Đăng ký ba updater cho vòng đời tải

Bổ sung các imports và property sau vào **cùng class `CoursePlannerStore`** ở phần 9:

```ts
// Bổ sung trong course-planner.store.ts
import type {
  BeginLoad, LoadSucceeded, LoadFailed,
} from './planner.model';
import {
  beginLoadInState,
  loadSucceededInState,
  loadFailedInState,
} from './planner.transitions';

// Các property bên trong CoursePlannerStore:
readonly loadStarted = this.updater(
  (state, payload: BeginLoad): PlannerState =>
    beginLoadInState(state, payload),
);

readonly loadSucceeded = this.updater(
  (state, payload: LoadSucceeded): PlannerState =>
    loadSucceededInState(state, payload),
);

readonly loadFailed = this.updater(
  (state, payload: LoadFailed): PlannerState =>
    loadFailedInState(state, payload),
);
```

Khi Effect nhận kết quả:

```ts
this.loadSucceeded({
  requestId: 'r2',
  courses: incomingCourses,
});
```

updater chỉ chuyển state. Nó **không gửi request mới**, không retry, không log, không navigate và không quyết định request nào cần hủy.

### Cập nhật nhiều field trong một transition là đúng

`loadSucceeded` đổi cùng lúc `courses`, `selectedCourseId`, `loadStatus`, `pendingRequestId`, `errorMessage`. Điều đó **không làm updater kém thuần**: một hàm thuần có thể trả state mới với nhiều field, miễn cùng một payload và state luôn cho kết quả xác định.

Ngược lại, cập nhật từng field bằng bốn lệnh `patchState` rời nhau có thể tạo những trạng thái trung gian khó diễn giải:

```ts
// Tránh nếu một transaction logic cần giữ invariant:
this.patchState({ courses });
this.patchState({ loadStatus: 'success' });
this.patchState({ pendingRequestId: null });
```

Một `loadSucceeded` duy nhất thể hiện transition nguyên tử ở mức mô hình nghiệp vụ.

## 16. Service HTTP tách khỏi updater

HTTP thuộc `CourseApi`:

```ts
// courses-api.service.ts
import { HttpClient } from '@angular/common/http';
import { Injectable, inject } from '@angular/core';
import type { Observable } from 'rxjs';
import type { Course } from './planner.model';

@Injectable({ providedIn: 'root' })
export class CoursesApi {
  private readonly http = inject(HttpClient);

  search(query: string): Observable<readonly Course[]> {
    return this.http.get<readonly Course[]>(
      '/api/courses',
      { params: { q: query } },
    );
  }
}
```

`HttpClient.get` trả **cold Observable**: subscribe vào nó mới khởi chạy request. `ComponentStore.effect` sẽ là owner của subscription. Service không tự `subscribe()` hay cập nhật state.

### Để API input không phá reducer

Trong thực tế, mapping/validation nên được thực hiện sau HTTP nhưng **trước khi gọi updater**:

```ts
const courses = parseCoursesFromApi(rawResponse);
this.loadSucceeded({ requestId, courses });
```

`parseCoursesFromApi` là validator/mapper domain có thể báo lỗi riêng. Nếu nó ném exception trong RxJS pipeline, Effect phải bắt lỗi đó bằng `catchError` **trong từng inner** và chuyển thành failure thông tin phù hợp.

Không cho projector selector hoặc updater gọi parser có side effect; validation thuần có thể chạy trong Effect pipeline, nhưng hành vi lỗi và trạng thái UI phải rõ.

## 17. Effect điều phối search; updater chỉ chuyển state

Bổ sung vào class `CoursePlannerStore`:

```ts
// Bổ sung imports trong course-planner.store.ts
import { inject } from '@angular/core';
import {
  EMPTY, catchError, defer, switchMap, tap,
} from 'rxjs';
import { CoursesApi } from './courses-api.service';

// Field đặt trước effect property trong cùng class:
private readonly api = inject(CoursesApi);

// Effect property đặt sau các updater:
readonly loadCourses = this.effect<BeginLoad>(requests$ =>
  requests$.pipe(
    tap(request => {
      this.loadStarted(request);
    }),

    switchMap(({ query, requestId }) =>
      defer(() => this.api.search(query)).pipe(
        tap(courses => {
          this.loadSucceeded({ requestId, courses });
        }),

        // Error boundary CHỈ thuộc HTTP inner của request này.
        catchError((error: unknown) => {
          this.loadFailed({
            requestId,
            message: readableLoadError(error),
          });

          // ComponentStore Effect không cần dispatch NgRx action.
          // EMPTY hoàn tất inner thất bại; requests$ vẫn được lắng nghe.
          return EMPTY;
        }),
      ),
    ),
  ),
);
```

`readableLoadError(error: unknown): string` là hàm chuẩn hóa lỗi được định nghĩa ở phần 18. `BeginLoad` chứa `{ query, requestId }` do caller cấp, **không sinh ID trong updater**.

### Phân tách ba quyền sở hữu

- **UI/facade**: quyết định khi nào tải, cấp `requestId` duy nhất theo scope.
- **Effect**: sở hữu `HttpClient`, chọn `switchMap`, catch lỗi, hủy inner cũ.
- **Updater**: chỉ nhận `loadStarted/loadSucceeded/loadFailed` để cập nhật state.

Component gọi:

```ts
this.store.loadCourses({
  query: 'angular',
  requestId: 'search-r1',
});
```

Trong app thực, `requestId` phải được cấp bởi một service/counter/UUID có scope rõ; không hardcode ID tái sử dụng giữa hai lần request. Ngay cả khi query giống nhau, hai lượt tìm phải có identity khác nếu kết quả cần guard chính xác.

### Vì sao `tap` bên ngoài `switchMap` không vi phạm purity?

`tap(request => this.loadStarted(request))` nằm trong **Effect**, nơi side effect có owner rõ. Nó gọi updater thuần để cập nhật `loading` trước khi mở HTTP. Nó **không nằm trong callback updater**. Đây là cách dùng đúng: effect có side effect, updater tính state mới.

### `defer` bảo vệ trường hợp service ném exception đồng bộ

Nếu `this.api.search(query)` bất thường ném lỗi **trước khi trả Observable**, `defer` biến exception đó thành RxJS error notification của inner để `catchError` xử lý. Không vì vậy mà bỏ validation tại UI; `defer` chỉ làm error boundary chặt chẽ hơn.

## 18. Chuẩn hóa lỗi thay vì đưa `Error` vào state

NgRx ComponentStore là local state, nhưng vẫn nên để payload đơn giản, dễ hiển thị và kiểm thử.

```ts
// planner.errors.ts
import { HttpErrorResponse } from '@angular/common/http';

export function readableLoadError(error: unknown): string {
  if (!(error instanceof HttpErrorResponse)) {
    return 'Không thể xử lý dữ liệu phản hồi.';
  }

  if (error.status === 0) {
    return 'Không thể kết nối. Hãy kiểm tra đường truyền.';
  }

  if (error.status === 401 || error.status === 403) {
    return 'Bạn không có quyền tải nội dung này.';
  }

  if (error.status === 404) {
    return 'Không tìm thấy dữ liệu yêu cầu.';
  }

  if (error.status >= 500) {
    return 'Máy chủ tạm thời không phản hồi.';
  }

  return 'Yêu cầu không thể hoàn thành.';
}
```

Trong `course-planner.store.ts`, import:

```ts
import { readableLoadError } from './planner.errors';
```

Không lưu thẳng raw `HttpErrorResponse`, stack trace, token hoặc response body không được kiểm tra vào `PlannerState`. Nếu cần telemetry, log ở tầng effect/service với payload đã lọc thông tin nhạy cảm.

### `catchError` phải nằm trong inner của `switchMap`

Sai:

```ts
readonly loadWrong = this.effect<BeginLoad>(requests$ =>
  requests$.pipe(
    switchMap(request => this.api.search(request.query)),
    catchError(() => EMPTY),
  ),
);
```

Ở ví dụ sai, HTTP A lỗi làm lỗi đi đến `catchError` **ngoài cùng**. `EMPTY` thay **toàn effect output** và hoàn thành; Effect có thể không tiếp tục nghe request B. Trong ComponentStore Effect, handler nội bộ của thư viện có thể khác theo phiên bản, nhưng không nên dựa vào việc resubscribe sau lỗi ngoài thay vì đặt boundary đúng.

Đúng:

```ts
switchMap(request =>
  this.api.search(request.query).pipe(
    tap(courses => this.loadSucceeded({
      requestId: request.requestId,
      courses,
    })),
    catchError(error => {
      this.loadFailed({
        requestId: request.requestId,
        message: readableLoadError(error),
      });
      return EMPTY;
    }),
  ),
)
```

Lỗi A chỉ hoàn tất **inner A**, outer trigger stream vẫn nhận B. Đây là cùng nguyên tắc RxJS được áp dụng trong NgRx Effects, nhưng ComponentStore Effect **không bắt buộc trả action để dispatch lên Global Store**.

### Lỗi từ chính logger trong catch

Nếu `readableLoadError` hoặc logger tự ném exception, failure updater có thể không được gọi; phải viết adapter lỗi an toàn và giữ telemetry bên ngoài luồng chuyển state quan trọng. Không để lỗi logging biến một HTTP thành công thành trạng thái lỗi nếu không đúng nghiệp vụ.

## 19. Hủy HTTP cũ: `switchMap` và request guard giải quyết hai việc khác nhau

Giả sử người dùng tìm A rồi rất nhanh tìm B:

```text
t0  loadCourses({query:'angular', requestId:'r1'})
    → loadStatus='loading', pendingRequestId='r1'
    → HTTP A bắt đầu

t1  loadCourses({query:'rxjs', requestId:'r2'})
    → loadStatus='loading', pendingRequestId='r2'
    → switchMap unsubscribe HTTP A
    → HTTP B bắt đầu

t2  HTTP B trả dữ liệu
    → loadSucceeded(r2) → state success

t3  một đường cache cũ phát loadSucceeded(r1)
    → guard requestId loại bỏ, state không đổi
```

**`switchMap`** điều khiển subscription của request A/B. **Guard `pendingRequestId`** kiểm tra kết quả có còn thuộc request hiện hành trước khi ghi vào state.

### Cancel không giống error

Khi `switchMap` unsubscribe HTTP A vì B đến, không nhất thiết phát `loadFailed(r1)`. Đó là **cancellation có chủ đích**; UI cần hiển thị trạng thái B, không thấy một lỗi giả từ A.

### Không dùng `finalize` để tắt loading chung

```ts
// Dễ sai với request chồng nhau:
finalize(() => this.patchState({ loadStatus: 'idle' }))
```

`finalize` chạy khi complete, error **và unsubscribe**. Khi A bị hủy trong lúc B đã bắt đầu, finalize của A có thể ghi trạng thái `idle` đè lên `loading` của B. Dùng request ID guard trong updater nếu muốn ghi trạng thái cancel; không tắt loading chung vô điều kiện.

### Mutation không mặc định dùng `switchMap`

Đối với `POST/PATCH`, hủy subscription client không đảm bảo backend rollback lệnh ghi cũ. `switchMap` thường hợp lý cho GET/latest wins; với mutation cần lựa chọn `concatMap`, `exhaustMap`, `mergeMap`, idempotency hoặc optimistic concurrency theo nghiệp vụ.

## 20. Khi nào chọn `concatMap`, `mergeMap`, `exhaustMap`?

| Operator trong ComponentStore Effect | Tác dụng khi trigger mới đến | Mẫu nghiệp vụ |
| --- | --- | --- |
| `switchMap` | Hủy inner trước để theo inner mới | Tra cứu course, search latest wins |
| `concatMap` | Hàng đợi tuần tự | Lưu các thay đổi cần đúng thứ tự |
| `mergeMap` | Nhiều inner đồng thời | Tải các card độc lập |
| `exhaustMap` | Bỏ trigger mới khi inner đang chạy | Chống double-submit |

Với thao tác lưu một bản nháp theo đúng thứ tự:

```ts
readonly saveDraft = this.effect<DraftPayload>(changes$ =>
  changes$.pipe(
    concatMap(payload =>
      this.api.saveDraft(payload).pipe(
        tap(result => this.saveSucceeded(result)),
        catchError(error => {
          this.saveFailed(toSaveMessage(error));
          return EMPTY;
        }),
      ),
    ),
  ),
);
```

Đây là snippet cho **một store khác** có `DraftPayload`, `saveDraft`, `saveSucceeded`, `saveFailed`, `toSaveMessage` riêng; không copy trực tiếp vào `CoursePlannerStore` nếu chưa định nghĩa domain đó.

Với submit chống double click:

```ts
readonly submit = this.effect<Submission>(submits$ =>
  submits$.pipe(
    exhaustMap(data =>
      this.api.submit(data).pipe(
        tap(result => this.submitSucceeded(result)),
        catchError(error => {
          this.submitFailed(toSubmitMessage(error));
          return EMPTY;
        }),
      ),
    ),
  ),
);
```

Chọn operator theo **ý nghĩa của action**, không theo cảm giác “operator này nhanh hơn”. Dù chọn operator nào, error boundary vẫn nên nằm **trong từng inner** để một lần lỗi không làm Effect ngừng xử lý trigger về sau.

## 21. `updater` với Observable input: hiểu owner và tránh xử lý async trong reducer

Ở những phiên bản `@ngrx/component-store` hỗ trợ, updater được gọi bằng **giá trị đơn** hoặc **Observable các giá trị**:

```ts
// Payload typed SetLessonCompleted; source$ là Observable<SetLessonCompleted>.
const source$ = formEvents$.pipe(
  map(event => ({
    courseId: event.courseId,
    lessonId: event.lessonId,
    completed: event.completed,
  })),
);

store.setLessonCompleted(source$);
```

Điểm cần nhớ: truyền Observable cho updater là **nối một nguồn payload vào một transition đồng bộ**; không biến callback updater thành nơi cho HTTP, debounce hoặc retry.

Với các event streams phức tạp:

- Dùng `effect` để điều phối delay, cancellation, retry và error.
- `takeUntilDestroyed` hoặc lifecycle owner thích hợp cho manual subscriptions.
- Xác minh vòng đời subscription của **phiên bản NgRx đang dùng** nếu dùng Observable input trực tiếp; không tạo nguồn vô hạn ở nơi không có owner rõ.
- Ưu tiên truyền **giá trị** cho updater đối với command đơn giản để dễ đọc và test.

### Tránh lỗi double subscribe

Không làm:

```ts
source$.subscribe(value => store.setLessonCompleted(value));
store.setLessonCompleted(source$);
```

Hai cách cấp dữ liệu này cùng tồn tại có thể làm mỗi event được xử lý **hai lần**, đặc biệt nguy hiểm với updater kiểu toggle hoặc increment. Chọn **một owner** cho subscription.

## 22. `updater` không nên tự đọc Store hoặc hiệu ứng ngoài

Với cùng state/payload, logic transition phải có một nguồn dữ liệu duy nhất. Tránh:

```ts
readonly wrongSetLesson = this.updater(
  (state, payload: SetLessonCompleted) => {
    const currentSelected = this.get().selectedCourseId;
    const randomId = Math.random();

    // State/payload không còn đủ để hiểu output.
    return {
      ...state,
      selectedCourseId: currentSelected,
      pendingRequestId: String(randomId),
    };
  },
);
```

`this.get()` trong callback updater làm lu mờ input thực sự, `Math.random()` làm output không xác định. Nếu cần selected ID, nó đã nằm trong tham số `state`. Nếu cần ID mới, cấp ở lớp gọi và đưa qua payload.

### Không gọi một updater khác bên trong updater

```ts
readonly wrongRemove = this.updater(
  (state, id: string) => {
    this.selectCourse(null); // Lồng thao tác ghi trong transition.
    return {
      ...state,
      courses: state.courses.filter(c => c.id !== id),
    };
  },
);
```

Hàm `removeCourseInState` đúng ở phần 7 trả **cả** `courses` và `selectedCourseId` mới trong một transition thuần. Cách này giảm nguy cơ trạng thái trung gian sai và dễ kiểm thử hơn.

### `tap` trong Effect được phép gọi updater

```ts
tap(payload => this.loadSucceeded(payload))
```

vẫn đúng vì `tap` nằm trong **Effect** có owner rõ. Điều cấm là gọi `HttpClient`/logging/Router ở **callback tính state** của updater, không phải cấm mọi lời gọi updater xuất phát từ Effect.

## 23. Unit test transition: giá trị, no-op và reference

Các helper thuần có thể được kiểm thử **không cần Angular TestBed**. Điều quan trọng không chỉ là giá trị của state mới, mà còn chứng minh snapshot trước không bị sửa và những nhánh không liên quan giữ tham chiếu.

```ts
// planner.transitions.spec.ts
import {
  renameCourseInState,
  setLessonCompletedInState,
  removeCourseInState,
  selectCourseInState,
  setSearchTermInState,
} from './planner.transitions';
import { initialPlannerState } from './planner.state';
import { COURSE_A, COURSE_B } from './planner.fixtures';
import type { PlannerState } from './planner.model';

function seededState(): PlannerState {
  return {
    ...initialPlannerState,
    courses: [COURSE_A, COURSE_B],
    selectedCourseId: 'A',
  };
}

describe('planner pure transitions', () => {
  it('đổi tên A mà giữ B cùng reference', () => {
    const previous = seededState();

    const next = renameCourseInState(previous, {
      courseId: 'A',
      title: 'Angular nâng cao',
    });

    expect(next).not.toBe(previous);
    expect(next.courses).not.toBe(previous.courses);
    expect(next.courses[0]).not.toBe(previous.courses[0]);
    expect(next.courses[1]).toBe(previous.courses[1]);

    expect(next.courses[0].title).toBe('Angular nâng cao');
    expect(previous.courses[0].title)
      .toBe('Angular Reactive Programming');
  });

  it('ID không có hoặc tên y hệt là no-op', () => {
    const previous = seededState();

    expect(renameCourseInState(previous, {
      courseId: 'A',
      title: COURSE_A.title,
    })).toBe(previous);

    expect(renameCourseInState(previous, {
      courseId: 'INVALID',
      title: 'Bất kỳ',
    })).toBe(previous);
  });

  it('đổi L1 nhưng giữ L2 và Course B', () => {
    const previous = seededState();

    const next = setLessonCompletedInState(previous, {
      courseId: 'A',
      lessonId: 'L1',
      completed: true,
    });

    expect(next).not.toBe(previous);
    expect(next.courses[0]).not.toBe(previous.courses[0]);
    expect(next.courses[0].lessons)
      .not.toBe(previous.courses[0].lessons);
    expect(next.courses[0].lessons[0])
      .not.toBe(previous.courses[0].lessons[0]);

    expect(next.courses[0].lessons[1])
      .toBe(previous.courses[0].lessons[1]);
    expect(next.courses[1]).toBe(previous.courses[1]);

    expect(next.courses[0].lessons[0].completed).toBeTrue();
    expect(previous.courses[0].lessons[0].completed).toBeFalse();
  });

  it('đặt completed giống cũ hoặc Lesson thiếu là no-op', () => {
    const previous = seededState();

    expect(setLessonCompletedInState(previous, {
      courseId: 'A',
      lessonId: 'L1',
      completed: false,
    })).toBe(previous);

    expect(setLessonCompletedInState(previous, {
      courseId: 'A',
      lessonId: 'UNKNOWN',
      completed: true,
    })).toBe(previous);
  });

  it('xóa selected A rồi B, selection vẫn hợp lệ', () => {
    const previous = seededState();

    const afterA = removeCourseInState(previous, {
      courseId: 'A',
    });

    expect(afterA.courses.map(c => c.id)).toEqual(['B']);
    expect(afterA.selectedCourseId).toBe('B');

    const afterB = removeCourseInState(afterA, {
      courseId: 'B',
    });

    expect(afterB.courses).toEqual([]);
    expect(afterB.selectedCourseId).toBeNull();
    expect(previous.courses.map(c => c.id)).toEqual(['A', 'B']);
  });

  it('chọn ID sai, chọn ID cũ, filter rỗng đều no-op', () => {
    const previous = seededState();

    expect(selectCourseInState(previous, 'UNKNOWN')).toBe(previous);
    expect(selectCourseInState(previous, 'A')).toBe(previous);
    expect(setSearchTermInState(previous, '   ')).toBe(previous);
  });
});
```

**Lưu ý:** các ca độc lập đều bắt đầu từ `seededState()` của riêng chúng. Ca xóa A rồi xóa B là một **chuỗi có chủ đích** trong cùng test, không phải dữ liệu để áp cho ca khác.

## 24. Deep-freeze fixture để phát hiện mutation

`readonly` TypeScript chỉ có hiệu lực kiểu; trong test có thể đóng băng plain data cả các cấp để mutation không lọt qua:

```ts
function deepFreeze<T>(value: T): T {
  if (value === null || typeof value !== 'object') {
    return value;
  }

  for (const child of Object.values(value)) {
    deepFreeze(child);
  }

  return Object.freeze(value);
}
```

Helper này dành cho **plain object/array dạng cây, không chu kỳ**; không phải một thư viện chung cho Map/Set/class instances.

```ts
it('không mutate previous dù nested objects bị freeze', () => {
  const previous = deepFreeze({
    ...initialPlannerState,
    courses: [{
      id: 'A',
      title: 'Angular',
      lessons: [{
        id: 'L1',
        title: 'Signals',
        completed: false,
        estimateMinutes: 20,
      }],
    }],
  });

  const next = setLessonCompletedInState(previous, {
    courseId: 'A',
    lessonId: 'L1',
    completed: true,
  });

  expect(next.courses[0].lessons[0].completed).toBeTrue();
  expect(previous.courses[0].lessons[0].completed).toBeFalse();
});
```

Nếu code gọi `.push`, `.splice` hoặc gán vào property bị freeze, runtime ở strict mode thường throw. Nhưng freeze không chứng minh selection invariant; vẫn cần test nghiệp vụ như phần 23.

Action payload cũng phải bất biến. Không viết:

```ts
(payload as { title: string }).title = payload.title.trim();
```

Hãy tạo payload mới nếu cần chuẩn hóa:

```ts
const normalized = { ...payload, title: payload.title.trim() };
return renameCourseInState(previous, normalized);
```

## 25. Kiểm thử API ComponentStore và Signals

Khi logic thuần đã có test, thêm vài test dùng Angular DI để chứng minh `updater` thật sự cập nhật state và các Signal đã dẫn xuất. Vì Store ở phần 17 inject `CoursesApi`, test thuần updater có thể cung cấp API stub.

```ts
// course-planner.store.spec.ts
import { TestBed } from '@angular/core/testing';
import { of } from 'rxjs';
import { CoursePlannerStore } from './course-planner.store';
import { CoursesApi } from './courses-api.service';
import { COURSE_A, COURSE_B } from './planner.fixtures';

describe('CoursePlannerStore updaters', () => {
  let store: CoursePlannerStore;

  beforeEach(() => {
    TestBed.configureTestingModule({
      providers: [
        CoursePlannerStore,
        {
          provide: CoursesApi,
          useValue: { search: () => of([]) },
        },
      ],
    });

    store = TestBed.inject(CoursePlannerStore);
    store.addCourse(COURSE_A);
    store.addCourse(COURSE_B);
  });

  it('updater rename làm selectedCourse Signal cập nhật', () => {
    store.selectCourse('A');

    const beforeB = store.state().courses[1];

    store.renameCourse({
      courseId: 'A',
      title: 'Angular nâng cao',
    });

    expect(store.state().courses[0].title)
      .toBe('Angular nâng cao');
    expect(store.selectedCourse()?.title)
      .toBe('Angular nâng cao');
    expect(store.state().courses[1]).toBe(beforeB);
  });

  it('filter incomplete là derived state', () => {
    store.changeProgressFilter('incomplete');

    expect(store.filteredCourses().map(c => c.id))
      .toEqual(['A', 'B']);

    store.setLessonCompleted({
      courseId: 'A',
      lessonId: 'L1',
      completed: true,
    });

    expect(store.filteredCourses().map(c => c.id))
      .toEqual(['B']);
  });

  it('reset đưa state về mặc định', () => {
    store.selectCourse('A');
    store.changeSearchTerm('rxjs');
    store.resetPlanner();

    expect(store.state().courses).toEqual([]);
    expect(store.state().selectedCourseId).toBeNull();
    expect(store.state().searchTerm).toBe('');
    expect(store.state().loadStatus).toBe('idle');
  });
});
```

Test đầu đo reference và Signal UI; test thứ hai đo selector dẫn xuất từ canonical state; test thứ ba đo reset. Không dùng `fixture.detectChanges()` chỉ để giả lập những transition đồng bộ mà không có view.

## 26. HTTP test: lỗi A rồi request B vẫn chạy

Một `ComponentStore.effect` cần tiếp tục nhận trigger dù inner request trước lỗi. Dùng Angular HTTP testing, không gửi network thật.

```ts
// course-planner-http.spec.ts
import { provideHttpClient } from '@angular/common/http';
import {
  HttpTestingController,
  provideHttpClientTesting,
} from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import { CoursePlannerStore } from './course-planner.store';
import { COURSE_A, COURSE_B } from './planner.fixtures';

describe('CoursePlannerStore HTTP effect', () => {
  let store: CoursePlannerStore;
  let httpMock: HttpTestingController;

  beforeEach(() => {
    TestBed.configureTestingModule({
      providers: [
        CoursePlannerStore,
        provideHttpClient(),
        provideHttpClientTesting(),
      ],
    });

    store = TestBed.inject(CoursePlannerStore);
    httpMock = TestBed.inject(HttpTestingController);
  });

  afterEach(() => {
    httpMock.verify({ ignoreCancelled: true });
  });

  it('HTTP A lỗi 500 nhưng B thành công cùng Store instance', () => {
    store.loadCourses({
      query: 'angular', requestId: 'r1',
    });

    const requestA = httpMock.expectOne(req =>
      req.method === 'GET'
      && req.url === '/api/courses'
      && req.params.get('q') === 'angular',
    );

    requestA.flush('Server unavailable', {
      status: 500,
      statusText: 'Internal Server Error',
    });

    expect(store.state().loadStatus).toBe('error');
    expect(store.state().errorMessage)
      .toBe('Máy chủ tạm thời không phản hồi.');

    // Không tạo lại store/effect; chỉ trigger B.
    store.loadCourses({
      query: 'rxjs', requestId: 'r2',
    });

    const requestB = httpMock.expectOne(req =>
      req.method === 'GET'
      && req.url === '/api/courses'
      && req.params.get('q') === 'rxjs',
    );

    requestB.flush([COURSE_B]);

    expect(store.state().loadStatus).toBe('success');
    expect(store.state().pendingRequestId).toBeNull();
    expect(store.state().courses.map(c => c.id)).toEqual(['B']);
    expect(store.state().errorMessage).toBeNull();
  });

  it('B hủy GET A đang chờ, không tạo failure giả', () => {
    store.loadCourses({
      query: 'angular', requestId: 'r1',
    });

    const requestA = httpMock.expectOne(req =>
      req.url === '/api/courses'
      && req.params.get('q') === 'angular',
    );

    expect(requestA.cancelled).toBeFalse();

    store.loadCourses({
      query: 'rxjs', requestId: 'r2',
    });

    expect(requestA.cancelled).toBeTrue();

    const requestB = httpMock.expectOne(req =>
      req.url === '/api/courses'
      && req.params.get('q') === 'rxjs',
    );

    requestB.flush([COURSE_B]);

    expect(store.state().loadStatus).toBe('success');
    expect(store.state().courses.map(c => c.id)).toEqual(['B']);
  });

  it('stale success r1 bị updater từ chối khi đang chờ r2', () => {
    store.loadStarted({ query: 'angular', requestId: 'r1' });
    store.loadStarted({ query: 'rxjs', requestId: 'r2' });

    const before = store.state();

    store.loadSucceeded({
      requestId: 'r1',
      courses: [COURSE_A],
    });

    expect(store.state()).toBe(before);
    expect(store.state().pendingRequestId).toBe('r2');
    expect(store.state().loadStatus).toBe('loading');
  });
});
```

**Phân biệt ba assertion:**

1. HTTP A lỗi rồi B thành công → Effect **vẫn sống**.
2. `requestA.cancelled === true` → teardown HTTP cũ diễn ra khi B đến.
3. `loadSucceeded(r1)` trả same state khi r2 active → guard kết quả quá hạn.

Bỏ một trong ba tầng có thể khiến test bỏ sót lỗi khác: UI không bị stale không đồng nghĩa request cũ đã hủy; hủy HTTP không bảo đảm kết quả ngoài pipeline không thể tới Store.

## 27. Test teardown theo provider scope

Nếu Store được cung cấp trong `providers` của component, cần chứng minh request pending bị hủy khi component bị destroy.

```ts
import { Component, inject } from '@angular/core';
import { provideHttpClient } from '@angular/common/http';
import {
  HttpTestingController, provideHttpClientTesting,
} from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import { CoursePlannerStore } from './course-planner.store';

@Component({
  standalone: true,
  providers: [CoursePlannerStore],
  template: '',
})
class PlannerHost {
  readonly store = inject(CoursePlannerStore);
}

it('destroy host hủy HTTP đang được store effect sở hữu', () => {
  TestBed.configureTestingModule({
    imports: [PlannerHost],
    providers: [
      provideHttpClient(),
      provideHttpClientTesting(),
    ],
  });

  const fixture = TestBed.createComponent(PlannerHost);
  const httpMock = TestBed.inject(HttpTestingController);

  fixture.componentInstance.store.loadCourses({
    query: 'angular',
    requestId: 'owner-r1',
  });

  const pending = httpMock.expectOne(req =>
    req.url === '/api/courses'
    && req.params.get('q') === 'angular',
  );

  expect(pending.cancelled).toBeFalse();

  fixture.destroy();

  expect(pending.cancelled).toBeTrue();
  httpMock.verify({ ignoreCancelled: true });
});
```

Khi Store được cung cấp ở root thay vì component, `fixture.destroy()` **không** hủy singleton Store. Vòng đời kiểm thử phải khớp vòng đời provider thực. ComponentStore quản lý những subscriptions tạo qua Effect; một `subscribe` thủ công ngoài quản lý của Store vẫn cần owner riêng.

## 28. Các tình huống biên dễ làm updater mất tính thuần

### 28.1. Không tìm thấy ID

Một updater kiểu `renameCourse` nhắm `courseId` chưa tồn tại nên trả `previous` theo policy bài này. Không tự tạo Course mới chỉ vì một update gửi nhầm ID. Nếu sản phẩm cần báo lỗi, lớp command/effect có thể xác nhận hoặc phát một trạng thái validation riêng.

### 28.2. Trùng ID khi thêm

`addCourseInState` từ chối ID trùng. Nếu business muốn **upsert**, hãy tạo một updater mang đúng tên và semantics, không biến `addCourse` thành behavior thay thế khó đoán.

### 28.3. Xóa Course cuối cùng

`removeCourseInState` phải trả `courses=[]` và `selectedCourseId=null`. Dùng `courses[0]?.id ?? null` thay vì `courses[0].id`.

### 28.4. `toggle` so với `set` có giá trị tường minh

Một updater thuần có thể đảo giá trị:

```ts
readonly toggleLesson = this.updater(
  (state, key: { courseId: string; lessonId: string }) => {
    const course = state.courses.find(c => c.id === key.courseId);
    const lesson = course?.lessons.find(l => l.id === key.lessonId);

    return lesson
      ? setLessonCompletedInState(state, {
          ...key,
          completed: !lesson.completed,
        })
      : state;
  },
);
```

Nhưng nếu một event bị xử lý **hai lần**, toggle đảo hai lần và trở về ban đầu. Với tác vụ mạng, `setLessonCompleted({completed:true})` thường dễ idempotent và kiểm soát retry hơn. Chọn kiểu event theo nghiệp vụ.

### 28.5. Bản nháp form tạm thời không hợp lệ

Một tiêu đề đang gõ có thể là `''` giữa hai lần nhập. Nếu updater lưu draft, nó có thể cần cho phép trạng thái này; **validation trước submit** là quy tắc khác. Đừng làm mọi updater tự `trim`/từ chối rỗng nếu điều đó khiến người dùng không thể chỉnh sửa.

### 28.6. `NaN`, `Infinity`, `undefined` từ biên API

Khai báo `estimateMinutes: number` không có nghĩa JSON runtime là số hữu hạn. Dùng validation như `Number.isFinite(value)` và giới hạn nghiệp vụ trước khi đưa payload vào state. Updater thuần có thể guard dữ liệu, nhưng ranh giới ingestion phải chịu trách nhiệm về shape tổng thể.

### 28.7. Reset giữa lúc HTTP pending

`resetPlanner()` cập nhật state, **không tự hủy request**. Guard request ID có thể khiến result đến sau reset trở thành no-op, nhưng request vẫn tiêu thụ tài nguyên. Nếu tính năng yêu cầu hủy ngay, thiết kế một cancel event/trigger ở Effect hoặc destroy owner.

### 28.8. Nhiều request cùng query

`query='angular'` cho r1 và r3 vẫn là **hai lượt khác nhau**. Guard chỉ theo query có thể nhận nhầm kết quả cũ. Dùng request ID/generation khác nhau.

### 28.9. Component được tái sử dụng khi đổi route

Nếu Store được cung cấp tại component và Angular Router tái sử dụng instance cho một route config, Store cũng có thể tiếp tục sống. Khi route param đổi, component/Effect phải nhận identity mới và reset/chuyển state theo policy; provider scope không tự được làm mới chỉ vì URL đổi.

### 28.10. Server-side rendering

Pure updater không cần `window`/`localStorage`; nó thân thiện với SSR. Browser-only `crypto.randomUUID()` hoặc storage phải nằm ở adapter/service có khả năng phân biệt môi trường, không được gọi tùy tiện trong updater.

### 28.11. Tenant và logout

Local state có thể chứa dữ liệu nhạy cảm theo account. Provider scope, reset khi logout, cache namespace và authorization backend phải phối hợp; immutable update **không tự bảo vệ quyền riêng tư**.

### 28.12. Selector equality sai

Comparator chỉ so `Course.id` có thể bỏ qua title/progress đổi của cùng Course. Đừng dùng equality function để che vấn đề updater tạo reference quá nhiều nếu comparator làm mất thay đổi có ý nghĩa.

## 29. ComponentStore updater so với NgRx reducer và Angular Signals

Ba cơ chế đều có thể dựa trên hàm chuyển trạng thái thuần:

```ts
function rename(
  state: PlannerState,
  payload: RenameCourse,
): PlannerState {
  return renameCourseInState(state, payload);
}
```

### ComponentStore

```ts
readonly renameCourse = this.updater(
  (state, payload: RenameCourse) => rename(state, payload),
);
```

Phù hợp state theo component/feature và command có kiểu.

### Angular Signals

```ts
const planner = signal<PlannerState>(initialPlannerState);

function renameCourse(payload: RenameCourse): void {
  planner.update(state => rename(state, payload));
}
```

Signals `.update` cũng hưởng lợi từ việc trả object mới đúng nhánh và giữ reference khi no-op. `computed` chọn dữ liệu dẫn xuất; không đưa side effect bất đồng bộ vào callback `update`.

### NgRx Global Store

```ts
const reducer = createReducer(
  initialPlannerState,
  on(plannerActions.courseRenamed,
    (state, { courseId, title }) =>
      rename(state, { courseId, title }),
  ),
);
```

Đây là snippet có `plannerActions` được định nghĩa trong feature NgRx tương ứng; cần import `createReducer`/`on` từ `@ngrx/store`. Global Store phù hợp khi nhiều feature chia sẻ state, action cần được quan sát tập trung hoặc có yêu cầu debug/replay toàn app.

| Tiêu chí | ComponentStore updater | Signal `.update` | NgRx reducer |
| --- | --- | --- | --- |
| Nguồn state | ComponentStore instance | WritableSignal owner | NgRx Store feature/global |
| Transition | `(state,payload)=>state` | `(state)=>state` | `(state,action)=>state` |
| Side effect | ComponentStore `effect` | Service/effect owner riêng | NgRx Effects |
| Scope mặc định | Theo nơi cung cấp provider | Theo nơi tạo Signal | Theo Store registration |
| Giá trị dẫn xuất | `select`/`selectSignal` | `computed` | `createSelector`/`selectSignal` |
| Yêu cầu bất biến | **Có** | **Có để equality chính xác** | **Có** |
| No-op nên trả state cũ | Nên | Nên | Nên |

Không có công cụ nào tự biến mutation thành code thuần chỉ vì tên API có chữ `updater` hoặc `reducer`.

## 30. Bảng lỗi phổ biến và checklist review

| Sai lầm | Rủi ro | Sửa |
| --- | --- | --- |
| Mutate `state.courses[0]` | State cũ bị sửa, selector có thể không cập nhật | Copy từng cấp |
| `push`/`splice` trên array state | Mutation collection | Spread/filter hoặc splice trên copy |
| Deep-clone toàn state | Chi phí cao, mất structural sharing | Copy đường dẫn thay |
| Trả `{...state}` cho no-op | Emission/tính lại không cần thiết | Trả `state` cũ |
| Không guard ID sai | State sai hoặc crash | Guard target trước update |
| Xóa Course mà giữ selection cũ | Invariant selection sai | Cập nhật đồng thời trong một transition |
| Gọi HTTP trong updater | Mất purity, khó retry/cancel/test | HTTP ở `effect` |
| Tự `subscribe()` trong updater | Subscription ẩn, leak | Effect có owner |
| Dùng `Date.now()`/random trong updater | Không xác định, khó replay | Dữ liệu được cấp qua payload |
| Gọi updater khác trong callback updater | Nested write/trạng thái trung gian | Một helper tính transition nguyên tử |
| Gán `loadStatus='idle'` trong mọi `finalize` | Cancel A tắt loading B | Request ID guard |
| Catch lỗi HTTP ngoài `switchMap` | Effect có thể complete | Catch ở inner |
| `switchMap` cho mutation không xét server | Hủy client không rollback | Concurrency/idempotency phù hợp |
| Coi result cũ là result mới | Stale overwrite | `pendingRequestId` |
| Copy state vào WritableSignal thứ hai | Hai nguồn chân lý | Dùng selectors/computed |
| Cung cấp store ở root ngoài ý muốn | State rò qua route/account | Provider scope/reset |
| Chỉ test giá trị next | Không bắt mutation và reference sai | Deep-freeze + `toBe` identity |
| Chỉ test HTTP B thành công | Không chứng minh hủy GET A | Assert `TestRequest.cancelled` |
| Chỉ test error A | Không biết Effect còn sống | Gửi request B sau error A |
| Reset state mà quên hủy HTTP | Request vẫn chạy sau reset | Cancel Effect hoặc destroy owner |

### Checklist trước khi merge

- [ ] State và payload đều có type rõ, nested properties readonly.
- [ ] Updater trả state mới, không sửa state/payload cũ.
- [ ] Không gọi HTTP, Router, storage, logger, timer hoặc `subscribe` trong callback updater.
- [ ] Với nested state, copy đủ các cấp từ root đến field được thay.
- [ ] Những nhánh không liên quan giữ reference cũ.
- [ ] No-op trả **chính previous**.
- [ ] Selection, ID uniqueness và domain invariants được giữ.
- [ ] Giá trị dẫn xuất không lưu thành một bản writable state khác.
- [ ] `select`/`selectSignal`/`computed` được tạo ở scope ổn định.
- [ ] Effect điều phối async, catch lỗi request trong inner.
- [ ] Operator concurrency phù hợp nghiệp vụ.
- [ ] `requestId` hoặc version được dùng khi có khả năng kết quả quá hạn.
- [ ] Provider scope rõ ràng; logout/route reset theo chính sách.
- [ ] Có unit test helper pure, test ComponentStore và test HTTP lifecycle.
- [ ] Test giữ reference, no-op, lỗi rồi retry thành công và cancellation.
- [ ] Không nhầm hoàn thành kỹ thuật của bài với QA chuyên môn của module.

## 31. Bài tập thực hành: cập nhật kế hoạch học bằng pure updaters

Cho state ban đầu:

```ts
const start: PlannerState = {
  courses: [
    {
      id: 'A',
      title: 'Angular',
      lessons: [
        { id: 'L1', title: 'Signals', completed: false, estimateMinutes: 25 },
        { id: 'L2', title: 'Computed', completed: true, estimateMinutes: 30 },
      ],
    },
    {
      id: 'B',
      title: 'RxJS',
      lessons: [
        { id: 'L3', title: 'Observable', completed: false, estimateMinutes: 40 },
      ],
    },
  ],
  selectedCourseId: 'A',
  progressFilter: 'all',
  searchTerm: '',
  loadStatus: 'success',
  pendingRequestId: null,
  errorMessage: null,
};
```

**Mỗi ca là độc lập từ `start`**, trừ ca ghi rõ một chuỗi. Không cộng dồn các thay đổi giữa các ca độc lập.

| Ca | Command | Điều cần chứng minh |
| --- | --- | --- |
| A | Đổi title Course A thành `'Angular nâng cao'` | Course A mới, B giữ reference |
| B | Đánh dấu L1.completed=true | Root/courses/A/lessons/L1 mới, L2 và B giữ |
| C | Đặt L1.completed=false như cũ | Trả nguyên `start` |
| D | Đổi filter `'incomplete'` | Chỉ field filter khác, courses giữ reference |
| E | Chọn Course B | `selectedCourseId='B'`, courses giữ |
| F | Chọn ID không tồn tại | No-op |
| G | Xóa A đang chọn | B còn lại, selection chuyển B |
| H | Xóa A rồi xóa B trong cùng chuỗi | List rỗng, selection null |
| I | Thêm Course B có ID trùng | No-op, không sinh hai B |
| J | `loadStarted(r1)`, `loadStarted(r2)`, `loadSucceeded(r1)` | Result cũ bị loại |
| K | r1 HTTP 500, sau đó r2 HTTP 200 | Cùng store/effect vẫn tiếp tục |
| L | GET r3 pending rồi gửi r4 | `requestR3.cancelled=true` |
| M | Destroy component khi GET pending | Subscription HTTP bị teardown |
| N | Query thay đổi khi Course/lesson không đổi | Selector data không nhận mutation giả |
| O | API trả `estimateMinutes=-2` | Chặn ở validation trước Store |

### Nhiệm vụ

1. Viết `PlannerState`, payload typed và `initialPlannerState`.
2. Viết `renameCourseInState`, `setLessonCompletedInState`, `addCourseInState`, `removeCourseInState`.
3. Tạo ComponentStore với updaters chỉ gọi pure helpers.
4. Viết selector `selectedCourse`, `filteredCourses`, `completedLessonsCount`.
5. Chứng minh Course B giữ tham chiếu khi L1 đổi.
6. Chứng minh no-op giữ **cùng state root**.
7. Bổ sung request lifecycle updater với `pendingRequestId`.
8. Tách HTTP sang ComponentStore Effect có `switchMap`/inner `catchError`.
9. Dùng `HttpTestingController` chứng minh request A lỗi rồi B vẫn chạy.
10. Dùng `TestRequest.cancelled` chứng minh hủy request cũ.
11. Viết test destroy component dọn effect subscription.
12. Nêu trường hợp phù hợp dùng `concatMap` thay `switchMap`.
13. Giải thích tại sao `finalize` không phải nơi đánh dấu save/load thành công.
14. Thiết kế policy reset khi logout và route reuse.
15. Refactor đoạn `renameAndSave` sai bằng hai phần: pure updater và Effect.

<details>
<summary>Gợi ý tự đối chiếu</summary>

1. `readonly` cho state và nested Course/Lesson; payload có Course ID/Lesson ID rõ.
2. `map` trên courses/lessons, spread object thay đổi, giữ reference các nhánh không đổi.
3. `this.updater((state,payload)=>pureTransition(state,payload))`; không I/O.
4. `selectSignal`/`computed` chỉ đọc state; không thêm bản writable song song.
5. `next.courses[1] === previous.courses[1]`; Lesson L2 cũng vậy.
6. ID không có hoặc giá trị giống cũ trả `previous`.
7. `loadSucceeded` chỉ áp khi `payload.requestId===state.pendingRequestId`.
8. Effect sở hữu HTTP, `switchMap` chọn latest GET, catch trong inner rồi gọi `loadFailed`.
9. Sau flush lỗi A, gọi load B trên cùng Store instance và nhận success B.
10. Pending GET A bị unsubscribe khi trigger B đến; test `cancelled`.
11. Component provider được destroy thì store/effect theo scope cũng dọn.
12. Queue mutation cần ghi theo thứ tự có thể dùng `concatMap`, có idempotency/version.
13. `finalize` chạy cả complete, error và cancel, nên không phân biệt success.
14. Reset theo owner/auth; `resetPlanner` không tự hủy HTTP nếu Effect vẫn sống.
15. `renameCourseInState` thuần; Effect save có error boundary/owner và result guard.

</details>

## 32. Ghi nhớ

**`ComponentStore.updater` là cổng chuyển trạng thái đồng bộ có kiểu, không phải nơi thực hiện side effect.** Hãy tách hàm `(previous, payload) => next` thuần, không mutate input và chỉ copy các object/array trên đường dẫn thay đổi. Trả reference cũ khi no-op; cập nhật nhiều field liên quan trong một transition để giữ invariant. Dùng `select`/`selectSignal`/`computed` cho dữ liệu dẫn xuất, không nhân đôi WritableState. Đặt HTTP, retry, cancellation và logging ở `ComponentStore.effect` hoặc service có owner. Với request cạnh tranh, dùng `switchMap` khi latest wins và guard `requestId` chống kết quả muộn. Kiểm thử cả **giá trị, reference, no-op, HTTP lỗi rồi vẫn tiếp tục, cancellation và teardown khi component destroy**.

## 33. Tham khảo chính thức

- [NgRx ComponentStore — Overview](https://ngrx.io/guide/component-store): state cục bộ, updater, selector và Effect.
- [NgRx ComponentStore — Updaters](https://ngrx.io/guide/component-store/write): viết updater và xử lý cập nhật state.
- [NgRx ComponentStore — Selectors](https://ngrx.io/guide/component-store/read): các cách đọc/dẫn xuất state.
- [NgRx ComponentStore — Effects](https://ngrx.io/guide/component-store/effect): tổ chức async, tác vụ side effect và lifecycle.
- [NgRx ComponentStore — Lifecycle](https://ngrx.io/guide/component-store/lifecycle): owner, khởi tạo và destroy store.
- [Angular — Signals](https://angular.dev/guide/signals): `signal`, `.update`, `computed`, equality.
- [Angular — RxJS interop](https://angular.dev/ecosystem/rxjs-interop): `toSignal`, `takeUntilDestroyed`.
- [Angular — HTTP requests](https://angular.dev/guide/http/making-requests): cold Observables và cancellation.
- [Angular — HTTP testing](https://angular.dev/guide/http/testing): `HttpTestingController`, teardown và cancellation assertions.
- [RxJS — switchMap](https://rxjs.dev/api/operators/switchMap): đổi inner subscription theo giá trị mới.
- [RxJS — catchError](https://rxjs.dev/api/operators/catchError): bắt lỗi và tạo Observable thay thế.
