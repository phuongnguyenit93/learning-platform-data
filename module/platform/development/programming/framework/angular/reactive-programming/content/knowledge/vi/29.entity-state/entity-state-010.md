# Tạo selector cho danh sách và chi tiết từ dữ liệu chuẩn hóa

Một nền tảng học tập Angular hiển thị **danh sách khóa học**, bộ lọc theo trình độ và **trang chi tiết khóa học**. Mỗi khóa học có nhiều bài học, có thể đổi tên, tải lại từ API và đánh dấu hoàn thành từng bài. Nếu Store lưu toàn bộ cây `Course → Lesson[]` lặp lại trong nhiều màn hình, mỗi lần cập nhật một bài có thể phải sao chép nhiều nhánh và dễ làm **danh sách** khác với **chi tiết**. Nếu Store đã chuẩn hóa dữ liệu mà UI vẫn tự ghép chúng bằng `subscribe()` hoặc lấy toàn bộ state trong template, logic dẫn xuất phân tán và khó kiểm thử.

Bài **“Tạo selector cho danh sách và chi tiết từ dữ liệu chuẩn hóa”** thuộc chương **Entity state**, module **ANGULAR_REACTIVE_PROGRAMMING**. Phạm vi module là tổ chức trạng thái và sự kiện trong Angular bằng **Signals, RxJS và NgRx**, kết hợp dữ liệu đồng bộ và bất đồng bộ, kiểm soát đăng ký, hủy yêu cầu cũ và kiểm thử chuyển đổi trạng thái. Bài này tập trung vào **lớp đọc**: dùng selector ổn định để chuyển dữ liệu **chuẩn hóa theo ID** thành view model phù hợp cho danh sách và chi tiết mà không nhân đôi nguồn chân lý.

Sau bài học, bạn có thể:

1. Giải thích normalized entity state, `ids`, `entities`, quan hệ `lessonIds` và lợi ích tách **lưu trữ** khỏi **trình bày**.
2. Dùng `@ngrx/entity` `createEntityAdapter`, `getInitialState`, `getSelectors` để tạo `selectIds`, `selectEntities`, `selectAll`, `selectTotal`.
3. Kết hợp selector với `createFeature`, `createSelector` thành danh sách đã lọc, lựa chọn hiện hành và chi tiết có bài học.
4. Viết selector factory theo ID mà không tạo instance mới trong đường render.
5. Hiểu memoization, structural sharing, no-op reducer và việc thay đổi tham chiếu.
6. Tránh nhầm `loading`, `error`, `not found`, danh sách rỗng và dữ liệu stale.
7. Xử lý Angular Router `paramMap`, RxJS `switchMap`, `AsyncPipe` và Signals `selectSignal`/`computed`.
8. Thiết kế tác vụ HTTP để cập nhật entity state, hủy request đọc cũ và guard request ID.
9. Kiểm thử pure selectors, identity của kết quả, feature reducer và integration Router/Store.
10. Nhận diện lỗi khi sort/filter trực tiếp array trong Store, quên join quan hệ hoặc giữ selector cache vô hạn.

## 1. Tại sao dữ liệu chuẩn hóa cần selector?

Giả sử màn hình danh sách hiển thị khóa học A với số bài đã học, còn trang chi tiết hiển thị những bài thuộc A. Nếu lưu cùng một `Course` ở nhiều nơi:

```ts
// PHẢN VÍ DỤ: hai bản sao dữ liệu nghiệp vụ trong state.
interface BadState {
  readonly catalogCourses: readonly CourseWithLessons[];
  readonly selectedCourse: CourseWithLessons | null;
}
```

Khi đánh dấu `Lesson L1.completed=true`, code phải sửa **cả** `catalogCourses` và `selectedCourse`. Chỉ cần quên một chỗ là UI mâu thuẫn.

Chuẩn hóa giải bài toán này bằng cách lưu một bản entity theo khóa:

```text
courses.ids          = ['A', 'B']
courses.entities     = { A: Course A, B: Course B }
lessons.ids          = ['L1', 'L2', 'L3']
lessons.entities     = { L1: Lesson L1, L2: Lesson L2, L3: Lesson L3 }

Course A.lessonIds = ['L1', 'L2']
Course B.lessonIds = ['L3']
```

Khi L1 hoàn thành, chỉ entity L1 trong `lessons.entities` cần được cập nhật bất biến. **Selector** chịu trách nhiệm biến các bảng entity đó thành:

- Danh sách khóa học đã lọc và sắp xếp.
- Khóa học được chọn theo ID.
- Chi tiết khóa học gồm các bài học theo thứ tự `lessonIds`.
- Số bài hoàn thành, tiến độ và trạng thái empty.

```mermaid
flowchart LR
  API["HTTP response"] --> E["Effect"]
  E --> ACT["Action"]
  ACT --> R["NgRx reducer / EntityAdapter"]
  R --> DATA["ids + entities + lessonIds"]
  DATA --> S1["Selector danh sách"]
  DATA --> S2["Selector chi tiết"]
  S1 --> V1["CourseList UI"]
  S2 --> V2["CourseDetail UI"]
```

**Quan trọng:** normalized state là **cấu trúc lưu trữ**; selector là **hợp đồng đọc**. Không cố định UI vào hình dạng nội bộ `ids/entities`.

## 2. Chuẩn hóa không đồng nghĩa chỉ có một mảng ID

Một collection normalized trong NgRx Entity thường có hai thành phần:

```ts
interface EntityState<T> {
  ids: string[] | number[];
  entities: Record<string | number, T>;
}
```

Đây là sơ đồ khái niệm: chữ ký kiểu chính xác phụ thuộc phiên bản NgRx và ID type (`EntityState<T>` sử dụng `EntityId`, có thể gồm string/number); trong code bài này dùng ID **chuỗi**.

- `ids`: định nghĩa **tập ID** và thứ tự dùng khi `selectAll`.
- `entities`: tra cứu entity theo ID gần \(O(1)\) trung bình.
- Quan hệ được biểu diễn bằng ID như `Course.lessonIds`.
- UI dùng selector để tạo danh sách/entity detail từ các bảng.

Không cần duplicate `Course.lessons: Lesson[]` **và** `Course.lessonIds` trong state. Nếu cần cả hai cho UI, `CourseDetailVm.lessons` là giá trị **dẫn xuất** qua selector.

### Một thực thể có thể xuất hiện ở nhiều nơi

Ví dụ L1 được cùng một component danh sách và chi tiết tham chiếu. Nếu cả hai selector đọc `lessons.entities['L1']`, khi reducer cập nhật L1, cả hai màn hình có thể dẫn xuất state mới từ **cùng dữ liệu canonical**, không cần “synchronize” hai object writable.

### Giới hạn của chuẩn hóa

Normalized entity state **không tự**:

- Bảo đảm ID duy nhất khi dữ liệu từ backend bị lỗi.
- Xác minh Lesson thuộc đúng Course.
- Hủy HTTP request hoặc chống race.
- Giữ memoization khi reducer mutate object trực tiếp.
- Tạo selector phù hợp UX; `selectAll` chỉ tạo danh sách collection, không biết filter/query/view model của sản phẩm.

Những điều đó phải được thiết kế trong reducer, selector, effect và test.

## 3. Mô hình nghiệp vụ xuyên suốt

Ta có khóa học A, B và các bài học L1, L2, L3. Một Course giữ **danh sách Lesson IDs có thứ tự**; mỗi Lesson còn mang `courseId` để kiểm tra tính nhất quán khi nhận dữ liệu.

```ts
// catalog.models.ts
export type CourseLevel = 'beginner' | 'advanced';
export type LevelFilter = 'all' | CourseLevel;

export interface Course {
  readonly id: string;
  readonly title: string;
  readonly level: CourseLevel;
  readonly lessonIds: readonly string[];
}

export interface Lesson {
  readonly id: string;
  readonly courseId: string;
  readonly title: string;
  readonly completed: boolean;
}

export interface CourseListItemVm {
  readonly id: string;
  readonly title: string;
  readonly level: CourseLevel;
  readonly completedCount: number;
  readonly totalCount: number;
  readonly isComplete: boolean;
}

export interface CourseDetailVm {
  readonly id: string;
  readonly title: string;
  readonly level: CourseLevel;
  readonly lessons: readonly Lesson[];
  readonly completedCount: number;
  readonly totalCount: number;
  readonly missingLessonIds: readonly string[];
  readonly isComplete: boolean;
}
```

Fixture minh họa:

```ts
// catalog.fixtures.ts
import type { Course, Lesson } from './catalog.models';

export const COURSES: readonly Course[] = [
  {
    id: 'A',
    title: 'Angular Reactive Programming',
    level: 'advanced',
    lessonIds: ['L1', 'L2'],
  },
  {
    id: 'B',
    title: 'RxJS căn bản',
    level: 'beginner',
    lessonIds: ['L3'],
  },
];

export const LESSONS: readonly Lesson[] = [
  {
    id: 'L1',
    courseId: 'A',
    title: 'Writable Signals',
    completed: true,
  },
  {
    id: 'L2',
    courseId: 'A',
    title: 'Computed Signals',
    completed: false,
  },
  {
    id: 'L3',
    courseId: 'B',
    title: 'Observable cơ bản',
    completed: false,
  },
];
```

Đặt bất biến nghiệp vụ:

1. Mỗi `Course.id` duy nhất trong collection Courses.
2. Mỗi `Lesson.id` duy nhất trong collection Lessons.
3. Mỗi `course.lessonIds` không chứa ID trùng lặp.
4. `Lesson.courseId` khớp Course chứa ID đó trong `lessonIds`, nếu quan hệ là một-nhiều.
5. Thứ tự bài học phải theo `course.lessonIds`, **không** theo thứ tự duyệt `entities`.
6. `selectedCourseId` là `null` hoặc trỏ đến một Course tồn tại.
7. Chỉnh completion của L1 không sửa object Course A hoặc Lessons khác.
8. List/detail lấy từ cùng entity state, không lưu một bản view model writable khác.

Các bất biến 1–5 nên được kiểm tra khi chuyển payload API thành state. Nếu dữ liệu chưa đầy đủ, selector có thể bảo vệ UI khỏi crash nhưng **không thay thế validation backend/ingestion**.

## 4. Định nghĩa hai EntityAdapters

`@ngrx/entity` hỗ trợ `createEntityAdapter<T>()`, các thao tác CRUD và `getSelectors`.

```ts
// catalog.adapters.ts
import {
  createEntityAdapter,
} from '@ngrx/entity';
import type { Course, Lesson } from './catalog.models';

export const courseAdapter = createEntityAdapter<Course>({
  selectId: course => course.id,

  // IDs được adapter duy trì theo tiêu đề (và ID khi bằng tên).
  sortComparer: (a, b) =>
    a.title.localeCompare(b.title) || a.id.localeCompare(b.id),
});

export const lessonAdapter = createEntityAdapter<Lesson>({
  selectId: lesson => lesson.id,

  // Thứ tự lesson theo từng Course.lessonIds, không theo adapter.
  sortComparer: false,
});
```

### `selectId`

Với `id: string`, NgRx có thể sử dụng ID property mặc định; viết `selectId` rõ ràng vẫn hữu ích. Nếu API dùng `courseCode` thay vì `id`, selector identity phải phản ánh khóa nghiệp vụ thật.

### `sortComparer`

- `false`: không chủ động sort collection; thứ tự `ids` phụ thuộc các thao tác adapter.
- Comparator: adapter duy trì `ids` theo thứ tự được xác định.
- Comparator không được mutate entity.
- `selectAll` dùng `ids` để tạo array, nên Course list được sắp thứ tự theo tiêu đề trong ví dụ.
- **Không** mặc định sort Lessons theo tiêu đề, vì thứ tự bài học có thể do người biên soạn chỉ định qua `lessonIds`.

**Cảnh báo:** với API không bảo đảm ổn định của locale/ordering giữa client và server, cần chính sách sort rõ ràng (locale/collation, tie-breaker). Ví dụ thêm tie-break `id` để giảm trường hợp hai Course trùng title có thứ tự mơ hồ.

## 5. State kết hợp Course collection và Lesson collection

Ta dùng Course EntityState làm root của feature và đặt Lesson EntityState như một thuộc tính lồng. Điều này giúp dùng `courseAdapter.getSelectors(...)` trực tiếp trên feature state, đồng thời tách Lessons riêng.

```ts
// catalog.state.ts
import type { EntityState } from '@ngrx/entity';
import { courseAdapter, lessonAdapter } from './catalog.adapters';
import type {
  Course, Lesson, LevelFilter,
} from './catalog.models';

export type LoadStatus = 'idle' | 'loading' | 'success' | 'error';

export interface CatalogState extends EntityState<Course> {
  readonly lessons: EntityState<Lesson>;
  readonly selectedCourseId: string | null;
  readonly query: string;
  readonly levelFilter: LevelFilter;
  readonly loadStatus: LoadStatus;
  readonly pendingRequestId: string | null;
  readonly errorMessage: string | null;
}

export const initialCatalogState: CatalogState =
  courseAdapter.getInitialState({
    lessons: lessonAdapter.getInitialState(),
    selectedCourseId: null,
    query: '',
    levelFilter: 'all' as LevelFilter,
    loadStatus: 'idle' as LoadStatus,
    pendingRequestId: null as string | null,
    errorMessage: null as string | null,
  });
```

Đọc state:

```text
catalog:
  ids: ['A','B']
  entities:
    A: {id:'A', title:'...', lessonIds:['L1','L2'], ...}
    B: {id:'B', title:'...', lessonIds:['L3'], ...}
  lessons:
    ids: ['L1','L2','L3']
    entities: {L1:..., L2:..., L3:...}
  selectedCourseId: 'A'
  query: ''
  levelFilter: 'all'
  loadStatus: 'success'
  pendingRequestId: null
  errorMessage: null
```

### Tách trạng thái dữ liệu và trạng thái request

`ids/entities` là dữ liệu có thể được cache trong Store. `loadStatus`, `pendingRequestId` và `errorMessage` mô tả **request lifecycle**.

Nếu API lỗi nhưng cache cũ vẫn còn, app phải quyết định có tiếp tục hiển thị cache không. Ví dụ giữ cache trong khi loading/error và UI phân biệt `stale` với `fresh`. **Không** tự hiểu `selectAllCourses().length===0` là “API lỗi”, vì danh sách rỗng cũng có thể là kết quả hợp lệ.

## 6. Action cho tải và cập nhật entity

```ts
// catalog.actions.ts
import { createActionGroup, emptyProps, props } from '@ngrx/store';
import type {
  Course, Lesson, LevelFilter,
} from './catalog.models';

export const catalogActions = createActionGroup({
  source: 'Catalog',
  events: {
    'Load Requested': props<{ requestId: string }>(),
    'Load Succeeded': props<{
      requestId: string;
      courses: readonly Course[];
      lessons: readonly Lesson[];
    }>(),
    'Load Failed': props<{
      requestId: string;
      message: string;
    }>(),
    'Course Selected': props<{ courseId: string | null }>(),
    'Query Changed': props<{ query: string }>(),
    'Level Filter Changed': props<{ level: LevelFilter }>(),
    'Course Title Changed': props<{
      courseId: string;
      title: string;
    }>(),
    'Lesson Completion Changed': props<{
      lessonId: string;
      completed: boolean;
    }>(),
    'Feature Reset': emptyProps(),
  },
});
```

Các action mô tả **ý định hoặc kết quả nghiệp vụ**, không có `Observable`/`HttpErrorResponse` trong payload. Khi tải API bất đồng bộ, Effect chuyển response thành `loadSucceeded` hoặc `loadFailed`; reducer chỉ thực hiện transition đồng bộ.

`CourseLevel` import trong snippet được khai báo ở model để phục vụ type chung; action `levelFilterChanged` dùng `LevelFilter` nên không cần thêm một `CourseLevel` khác. Khi sao chép thành file thực, có thể bỏ import không sử dụng.

## 7. Reducer bất biến sử dụng EntityAdapter

```ts
// catalog.reducer.ts
import { createReducer, on } from '@ngrx/store';
import { catalogActions } from './catalog.actions';
import { courseAdapter, lessonAdapter } from './catalog.adapters';
import { initialCatalogState, type CatalogState } from './catalog.state';

export const catalogReducer = createReducer(
  initialCatalogState,

  on(catalogActions.loadRequested,
    (state, { requestId }): CatalogState => ({
      ...state,
      loadStatus: 'loading',
      pendingRequestId: requestId,
      errorMessage: null,
    }),
  ),

  on(catalogActions.loadSucceeded,
    (state, { requestId, courses, lessons }): CatalogState => {
      if (state.pendingRequestId !== requestId) {
        return state; // Không nhận response của lượt tải cũ.
      }

      // Payload readonly vẫn được giữ nguyên khi cập nhật entity state.
      const withCourses = courseAdapter.setAll([...courses], state);
      const withLessons = lessonAdapter.setAll(
        [...lessons],
        withCourses.lessons,
      );

      // Không giữ selectedId trỏ đến entity đã biến mất.
      const selectedCourseId =
        state.selectedCourseId !== null
        && withCourses.entities[state.selectedCourseId] !== undefined
          ? state.selectedCourseId
          : null;

      return {
        ...withCourses,
        lessons: withLessons,
        selectedCourseId,
        loadStatus: 'success',
        pendingRequestId: null,
        errorMessage: null,
      };
    },
  ),

  on(catalogActions.loadFailed,
    (state, { requestId, message }): CatalogState =>
      state.pendingRequestId !== requestId
        ? state
        : {
            ...state,
            loadStatus: 'error',
            pendingRequestId: null,
            errorMessage: message,
          },
  ),

  on(catalogActions.courseSelected,
    (state, { courseId }): CatalogState => {
      if (courseId === state.selectedCourseId) {
        return state;
      }

      if (
        courseId !== null
        && state.entities[courseId] === undefined
      ) {
        return state;
      }

      return { ...state, selectedCourseId: courseId };
    },
  ),

  on(catalogActions.queryChanged,
    (state, { query }): CatalogState => {
      const clean = query.trim();

      return state.query === clean
        ? state
        : { ...state, query: clean };
    },
  ),

  on(catalogActions.levelFilterChanged,
    (state, { level }): CatalogState =>
      state.levelFilter === level
        ? state
        : { ...state, levelFilter: level },
  ),

  on(catalogActions.courseTitleChanged,
    (state, { courseId, title }): CatalogState => {
      const current = state.entities[courseId];

      if (current === undefined || current.title === title) {
        return state;
      }

      return courseAdapter.updateOne({
        id: courseId,
        changes: { title },
      }, state);
    },
  ),

  on(catalogActions.lessonCompletionChanged,
    (state, { lessonId, completed }): CatalogState => {
      const current = state.lessons.entities[lessonId];

      if (current === undefined || current.completed === completed) {
        return state;
      }

      return {
        ...state,
        lessons: lessonAdapter.updateOne({
          id: lessonId,
          changes: { completed },
        }, state.lessons),
      };
    },
  ),

  on(catalogActions.featureReset,
    (): CatalogState => initialCatalogState,
  ),
);
```

### Bốn điều đáng chú ý

1. `courseAdapter.setAll` trả state có `ids/entities` cập nhật; nó vẫn giữ các thuộc tính feature thêm vào. `lessonAdapter.setAll` cập nhật **collection Lessons riêng**, không trộn khóa Course và Lesson vào cùng map.
2. Khi sửa `Lesson L1.completed`, reducer tạo `lessons` collection mới nhưng giữ **`catalog.ids` và `catalog.entities` Course** cùng reference. Selector list chỉ phụ thuộc Course có thể tái dùng kết quả.
3. Khi sửa `Course.title`, adapter nhận `changes:{title}`; đây là **shallow update**. Nếu thay nested object như `metadata`, phải copy nested đúng cách.
4. Guard `requestId` từ chối `loadSucceeded/loadFailed` quá hạn. `EntityAdapter` không có trách nhiệm tự hủy HTTP hoặc xác định “response mới nhất”.

### `setAll` khác `upsertMany`

`setAll` mang ý nghĩa **thay toàn bộ collection bằng snapshot authoritative**. Nó có thể loại entity không còn trong response. `upsertMany` chỉ thêm/cập nhật những entity trong payload, giữ các entity khác.

Không dùng `setAll` với **một trang kết quả phân trang** nếu Store cần giữ những trang đã tải trước đó; khi ấy phải thiết kế query/page cache hoặc `upsertMany` cộng danh sách ID theo query. Không dùng `upsertMany` cho một response authoritative nếu cần xóa entity đã biến mất, trừ khi có policy invalidation riêng.

## 8. Tạo feature selector một lần

`createFeature` tạo một feature object có selector feature và selectors cho các thuộc tính của state.

```ts
// catalog.feature.ts
import { createFeature } from '@ngrx/store';
import { catalogReducer } from './catalog.reducer';

export const catalogFeature = createFeature({
  name: 'catalog',
  reducer: catalogReducer,
});

// Những selector được sinh theo property name:
// catalogFeature.selectCatalogState
// catalogFeature.selectSelectedCourseId
// catalogFeature.selectQuery
// catalogFeature.selectLevelFilter
// catalogFeature.selectLoadStatus
// catalogFeature.selectPendingRequestId
// catalogFeature.selectErrorMessage
// catalogFeature.selectLessons
```

Đăng ký feature theo đúng tên:

```ts
// app.config.ts — đoạn providers minh họa
import { provideStore } from '@ngrx/store';
import { provideState } from '@ngrx/store';
import { catalogFeature } from './catalog.feature';

export const appConfig = {
  providers: [
    provideStore(),
    provideState(catalogFeature),
  ],
};
```

Nếu app đã có `provideStore()` ở bootstrap, chỉ thêm `provideState(catalogFeature)` ở scope được phép; không đăng ký Store root lặp.

**Lưu ý kiểu:** `createFeature` suy luận tên selector từ **state property names**. Với TypeScript và NgRx versions khác nhau, chữ ký API cụ thể phải khớp package đang dùng. Ở bài này dùng một feature `catalog` và các field tên cố định để các selector phía sau nhất quán.

## 9. `EntityAdapter.getSelectors`: bốn selector nền

Bây giờ dùng **chính adapter** để lấy selectors đã biết cách đọc `ids/entities`.

```ts
// catalog.selectors.ts
import { createSelector } from '@ngrx/store';
import type {
  Course, CourseListItemVm,
} from './catalog.models';
import { courseAdapter, lessonAdapter } from './catalog.adapters';
import { catalogFeature } from './catalog.feature';

export const {
  selectIds: selectCourseIds,
  selectEntities: selectCourseEntities,
  selectAll: selectAllCourses,
  selectTotal: selectCourseTotal,
} = courseAdapter.getSelectors(
  catalogFeature.selectCatalogState,
);

export const {
  selectIds: selectLessonIds,
  selectEntities: selectLessonEntities,
  selectAll: selectAllLessons,
  selectTotal: selectLessonTotal,
} = lessonAdapter.getSelectors(
  catalogFeature.selectLessons,
);
```

Các selector được **khai báo tại module-level một lần**. Không tạo lại `getSelectors(...)` trong `get`, template hoặc mỗi lượt render.

| Selector | Đầu ra | Khi nên dùng |
| --- | --- | --- |
| `selectCourseIds` | Collection IDs theo thứ tự adapter | Khi cần danh sách ID, không cần object đầy đủ |
| `selectCourseEntities` | Dictionary `id → Course` | Lookup theo ID, join với entity khác |
| `selectAllCourses` | `Course[]` theo `ids` | Danh sách khóa học |
| `selectCourseTotal` | Tổng số Course | Số lượng entity, chưa tính filter |
| `selectLessonEntities` | Dictionary `id → Lesson` | Join detail, tính progress |
| `selectAllLessons` | Danh sách toàn bộ Lesson | Thống kê toàn feature, debug, aggregate |
| `selectLessonTotal` | Số Lesson trong collection | Thống kê tổng, **không phải** số Lesson của một Course |

Điểm cần nhớ: `selectAll` không gửi HTTP, không mutate Store. Nó **dẫn xuất array** từ collection trong Store. `selectTotal` đếm entity trong collection, không phải số dòng đang hiển thị sau filter.

### Adapter selectors memoize như thế nào?

Các selectors từ `getSelectors` được xây trên những đầu vào phù hợp (`ids`, `entities`). Khi một action chỉ sửa `query`, các references `ids/entities` không đổi; việc tính lại `selectAll` thường có thể tránh nhờ memoization. Khi thay `Course.title` có sort comparer, `ids/entities` đổi theo cập nhật thực; `selectAll` có lý do tạo array mới.

## 10. Selector cho danh sách được lọc

Danh sách course UI cần tìm theo title và lọc theo level. `query`/`levelFilter` đã nằm trong Store; không lưu `visibleCourses` như một field writable thứ hai.

```ts
// catalog.selectors.ts (tiếp)
export const selectVisibleCourses = createSelector(
  selectAllCourses,
  catalogFeature.selectQuery,
  catalogFeature.selectLevelFilter,
  (courses, query, level): readonly Course[] => {
    const normalized = query.trim().toLocaleLowerCase();

    return courses.filter(course => {
      const matchesQuery =
        course.title.toLocaleLowerCase().includes(normalized);
      const matchesLevel =
        level === 'all' || course.level === level;

      return matchesQuery && matchesLevel;
    });
  },
);
```

`Course` đã được import từ `catalog.models.ts` ở đầu `catalog.selectors.ts`; không cần thêm import trùng lặp trong cùng file thực.

Ví dụ:

| Query | Level | Course hiện ra |
| --- | --- | --- |
| `''` | `all` | A, B (theo sortComparer) |
| `'angular'` | `all` | A |
| `''` | `beginner` | B |
| `'rxjs'` | `advanced` | Rỗng — **không đồng nghĩa API lỗi** |

**Lưu ý:** `selectVisibleCourses` trả array mới **khi projector thật sự chạy**; memoization cho phép trả lại array cũ khi inputs vẫn như cũ. Nếu `queryChanged` đặt lại cùng query và reducer trả chính state cũ, selector không phải tính lại vô ích.

Không dùng `.sort()` trực tiếp trên array lấy từ Store nếu array đó thuộc shared state. Nếu sort ở selector:

```ts
const sorted = [...courses].sort(
  (a, b) => a.title.localeCompare(b.title),
);
```

Ở ví dụ, `courseAdapter.sortComparer` đã duy trì thứ tự title. Không cần sort lần nữa trừ khi UI có **thứ tự tùy chọn khác**.

### Tên hiển thị của danh sách không cần lưu lại vào Store

Chẳng hạn `courseCountLabel = "2 khóa học"`, có thể dẫn xuất bằng `computed`/selector hoặc trực tiếp từ length. Không tạo thêm action `'Course Count Label Updated'` cho dữ liệu suy ra từ collection.

## 11. Selector cho một entity theo ID

Trang `/courses/A` cần một Course, không cần lọc toàn mảng ở mỗi lần render. Lookup chuẩn hóa trực tiếp:

```ts
const course = entities['A'] ?? null;
```

Đưa phép đọc vào selector factory:

```ts
// catalog.selectors.ts (tiếp)
export const selectCourseById = (courseId: string) =>
  createSelector(
    selectCourseEntities,
    entities => entities[courseId] ?? null,
  );
```

Nếu ID cố định trong vòng đời component:

```ts
private readonly courseSelector = selectCourseById('A');
readonly course$ = this.store.select(this.courseSelector);
```

**Factory không mặc định cache theo ID.** Hai lời gọi `selectCourseById('A')` trả hai instance, mỗi instance có bộ memoization riêng. Tránh:

```ts
// SAI: getter có thể chạy mỗi lần template được kiểm tra.
get course$() {
  return this.store.select(selectCourseById(this.courseId));
}
```

Mỗi lần gọi tạo selector và Observable mới. `AsyncPipe` nhận Observable reference mới có thể hủy subscription cũ rồi subscribe lại. Định nghĩa selector/Observable theo **owner**, không theo đường render.

Nếu ID đổi mà component không bị tạo lại, selector cố định `'A'` cũng sai về **tính đúng**; xem phần Router ở dưới.

## 12. Selector cho Course được chọn

State chỉ cần lưu `selectedCourseId`, không lưu thêm một bản `selectedCourse` writable.

```ts
// catalog.selectors.ts (tiếp)
export const selectSelectedCourse = createSelector(
  selectCourseEntities,
  catalogFeature.selectSelectedCourseId,
  (entities, id) => id === null ? null : entities[id] ?? null,
);
```

- Chọn A → trả object Course A từ dictionary.
- Chọn B → trả B.
- Chọn null → trả null.
- ID không tồn tại → trả null, không crash.

Tuy nhiên `null` có thể có nghĩa **chưa chọn** hoặc **chưa tải được**. Khi UI cần phân biệt, kết hợp `selectedCourseId`, `loadStatus` và selection:

```ts
export const selectSelectionUi = createSelector(
  catalogFeature.selectSelectedCourseId,
  selectSelectedCourse,
  catalogFeature.selectLoadStatus,
  (id, course, status) => ({
    id,
    course,
    status,
    notFound:
      id !== null && status === 'success' && course === null,
  }),
);
```

Không hiển thị “không tìm thấy” trong lúc dữ liệu cần thiết vẫn đang `loading`.

## 13. Join Course và Lessons thành chi tiết

Course canonical chứa `lessonIds`, còn UI cần `Lesson[]`, số bài hoàn thành và phát hiện quan hệ thiếu. Dùng một hàm thuần để test và tái sử dụng:

```ts
// catalog.view-model.ts
import type {
  Course, Lesson, CourseDetailVm, CourseListItemVm,
} from './catalog.models';

export type LessonIndex =
  Readonly<Record<string, Lesson | undefined>>;

export function buildCourseDetail(
  course: Course | null,
  lessonEntities: LessonIndex,
): CourseDetailVm | null {
  if (course === null) {
    return null;
  }

  const lessons: Lesson[] = [];
  const missingLessonIds: string[] = [];

  for (const id of course.lessonIds) {
    const lesson = lessonEntities[id];

    if (lesson === undefined || lesson.courseId !== course.id) {
      missingLessonIds.push(id);
      continue;
    }

    lessons.push(lesson);
  }

  return {
    id: course.id,
    title: course.title,
    level: course.level,
    lessons,
    completedCount: lessons.filter(l => l.completed).length,
    totalCount: course.lessonIds.length,
    missingLessonIds,
    isComplete: missingLessonIds.length === 0,
  };
}
```

`CourseDetailVm` đã khai báo `missingLessonIds` và `isComplete` ở phần 3. Nếu Course A trỏ `['L1','L2']` nhưng dictionary chỉ có L1, output:

```text
detail A:
  lessons: [L1]
  completedCount: 1
  totalCount: 2
  missingLessonIds: ['L2']
  isComplete: false
```

Không tự coi “bài học chưa được tải” là “chưa hoàn thành”. `totalCount` ở đây là số ID được Course khai báo; khi dữ liệu thiếu, `completedCount` là số **đã xác minh**, không phải tiến độ đầy đủ.

### Selector theo selected ID

```ts
// catalog.selectors.ts (tiếp)
import { buildCourseDetail } from './catalog.view-model';

export const selectSelectedCourseDetail = createSelector(
  selectSelectedCourse,
  selectLessonEntities,
  buildCourseDetail,
);
```

### Selector factory theo route ID

```ts
export const selectCourseDetailById = (courseId: string) =>
  createSelector(
    selectCourseById(courseId),
    selectLessonEntities,
    buildCourseDetail,
  );
```

Quan trọng: duyệt `course.lessonIds` theo **đúng thứ tự**. Không duyệt `Object.values(lessonEntities)` rồi tự suy thứ tự: dictionary là bảng tra cứu, không phải business ordering.

## 14. Danh sách course có tiến độ

List card chỉ cần `id/title/level/completedCount/totalCount/isComplete`, không cần nhúng toàn bộ Lesson objects.

```ts
// catalog.view-model.ts (tiếp)
export function buildCourseListItem(
  course: Course,
  lessonsById: LessonIndex,
): CourseListItemVm {
  let completed = 0;
  let missing = 0;

  for (const id of course.lessonIds) {
    const lesson = lessonsById[id];

    if (lesson === undefined || lesson.courseId !== course.id) {
      missing += 1;
      continue;
    }

    if (lesson.completed) {
      completed += 1;
    }
  }

  return {
    id: course.id,
    title: course.title,
    level: course.level,
    completedCount: completed,
    totalCount: course.lessonIds.length,
    isComplete: missing === 0,
  };
}
```

Selector:

```ts
// catalog.selectors.ts (tiếp)
import { buildCourseListItem } from './catalog.view-model';

export const selectVisibleCourseCards = createSelector(
  selectVisibleCourses,
  selectLessonEntities,
  (courses, lessons): readonly CourseListItemVm[] =>
    courses.map(c => buildCourseListItem(c, lessons)),
);
```

Với fixtures phần 3:

| Course | Đã học | Tổng bài | Dữ liệu |
| --- | ---: | ---: | --- |
| A — Angular Reactive Programming | 1 | 2 | Đầy đủ |
| B — RxJS căn bản | 0 | 1 | Đầy đủ |

Khi L2 chưa được tải, card A có `isComplete=false`; UI có thể hiện “1/2 đã xác minh — đang chờ dữ liệu bài học”, thay vì tự kết luận tiến độ hoàn chỉnh.

### View model là dữ liệu dẫn xuất, không phải bản sao Store

Không thêm `listCards: CourseListItemVm[]` làm một field writable trong reducer rồi cố cập nhật song song với `courses/entities/lessons`: điều đó tạo một **nguồn chân lý thứ hai**.

### Chi phí phép join

`selectVisibleCourseCards` có thể tính lại toàn bộ list khi `lessonEntities` thay đổi, kể cả chỉ một Lesson thuộc Course khác. Đây là lựa chọn rõ ràng cho danh sách vừa phải. Nếu data lớn và cập nhật nhiều, đo bằng profiler rồi cân nhắc selector theo entity hoặc cache kết quả có giới hạn; đừng dùng comparator chỉ so ID để chặn thay đổi completedCount.

## 15. Bộ lọc liên quan đến quan hệ

Lọc theo title/level không cần Lessons. Nhưng bộ lọc “chưa hoàn thành” cần tra đúng `lessonIds`:

```ts
// Ý tưởng: một selector riêng cho unfinished Course.
export const selectIncompleteCourses = createSelector(
  selectAllCourses,
  selectLessonEntities,
  (courses, lessons) => courses.filter(course =>
    course.lessonIds.some(id => {
      const lesson = lessons[id];

      return lesson === undefined
        || lesson.courseId !== course.id
        || !lesson.completed;
    }),
  ),
);
```

Chính sách minh họa: Lesson thiếu được xem là “cần xem xét”, nên Course vẫn xuất hiện. Nhưng với `lessonIds=[]`, `.some()` trả `false`. Nếu sản phẩm xem Course chưa có bài là “chưa bắt đầu”, phải thêm case đó **tường minh**.

Một lựa chọn nhất quán hơn là lọc trên `selectVisibleCourseCards`:

```ts
export const selectVisibleIncompleteCards = createSelector(
  selectVisibleCourseCards,
  cards => cards.filter(
    card =>
      !card.isComplete
      || card.completedCount < card.totalCount,
  ),
);
```

Kết hợp view model và policy giúp không có hai hàm diễn giải `missing lesson` khác nhau.

## 16. Trạng thái giao diện: empty, loading, error, partial, not-found

`selectAllCourses` không thể tự nói request đã thành công chưa. `selectTotal===0` có thể nghĩa chưa tải, API lỗi, filter rỗng hoặc collection thật sự không có entity.

Xây một selector view state:

```ts
// catalog.selectors.ts (tiếp)
type ListUi =
  | { readonly kind: 'loading'; readonly rows: readonly CourseListItemVm[] }
  | { readonly kind: 'error'; readonly rows: readonly CourseListItemVm[]; readonly message: string }
  | { readonly kind: 'empty'; readonly rows: readonly CourseListItemVm[] }
  | { readonly kind: 'ready'; readonly rows: readonly CourseListItemVm[] };

export const selectCourseListUi = createSelector(
  selectVisibleCourseCards,
  catalogFeature.selectLoadStatus,
  catalogFeature.selectErrorMessage,
  (rows, status, error): ListUi => {
    if (status === 'idle' || status === 'loading') {
      return { kind: 'loading', rows };
    }

    if (status === 'error') {
      return {
        kind: 'error',
        rows,
        message: error ?? 'Không tải được khóa học.',
      };
    }

    return rows.length === 0
      ? { kind: 'empty', rows }
      : { kind: 'ready', rows };
  },
);
```

Đây là **một policy**: giữ `rows` cũ khi đang loading/error để có thể trình bày stale cache có nhãn. Nếu security/UX yêu cầu ẩn cache cũ, selector có thể trả `rows:[]` trong những trạng thái đó.

| Điều kiện | Hiển thị đúng |
| --- | --- |
| `loadStatus='loading'`, entities rỗng | Đang tải |
| `loadStatus='error'`, entities còn dữ liệu cũ | Có lỗi; có thể hiện cache cũ được gắn nhãn |
| `loadStatus='success'`, filter không có match | Không có kết quả lọc |
| Route ID chưa có trong Store nhưng đang load | Chờ dữ liệu |
| Route ID không có sau snapshot đầy đủ | Không tìm thấy |
| Course tham chiếu Lesson chưa có | Đang thiếu quan hệ/đang tải bổ sung |

**`selectCourseTotal` là số entity đang lưu trong Store**, không phải số Course khớp filter, cũng không mặc nhiên là tổng record backend khi có phân trang.

## 17. Component Angular danh sách dùng `Store.selectSignal`

```ts
// course-list.component.ts
import {
  ChangeDetectionStrategy, Component, inject,
} from '@angular/core';
import { FormControl, ReactiveFormsModule } from '@angular/forms';
import { Store } from '@ngrx/store';
import { catalogActions } from './catalog.actions';
import {
  selectCourseListUi, selectCourseTotal,
} from './catalog.selectors';
import type { LevelFilter } from './catalog.models';

@Component({
  selector: 'app-course-list',
  standalone: true,
  imports: [ReactiveFormsModule],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <label for="query">Tìm khóa học</label>
    <input id="query" [formControl]="queryControl" />
    <button type="button" (click)="search()">Lọc</button>
    <button type="button" (click)="setLevel('all')">Tất cả</button>
    <button type="button" (click)="setLevel('beginner')">Cơ bản</button>
    <button type="button" (click)="setLevel('advanced')">Nâng cao</button>

    <p>Tổng Course đã tải: {{ totalCourses() }}</p>

    @if (listState(); as vm) {
      @switch (vm.kind) {
        @case ('loading') { <p>Đang tải...</p> }
        @case ('error') { <p role="alert">{{ vm.message }}</p> }
        @case ('empty') { <p>Không có khóa học phù hợp.</p> }
        @case ('ready') { <p>{{ vm.rows.length }} khóa học</p> }
      }

      @for (row of vm.rows; track row.id) {
        <article>
          <h2>{{ row.title }}</h2>
          <p>{{ row.completedCount }}/{{ row.totalCount }} bài học</p>
          @if (!row.isComplete) {
            <p>Đang thiếu dữ liệu bài học.</p>
          }
        </article>
      }
    }
  `,
})
export class CourseListComponent {
  private readonly store = inject(Store);

  readonly queryControl = new FormControl('', {
    nonNullable: true,
  });

  readonly listState = this.store.selectSignal(selectCourseListUi);
  readonly totalCourses = this.store.selectSignal(selectCourseTotal);

  search(): void {
    this.store.dispatch(catalogActions.queryChanged({
      query: this.queryControl.value,
    }));
  }

  setLevel(level: LevelFilter): void {
    this.store.dispatch(
      catalogActions.levelFilterChanged({ level }),
    );
  }
}
```

Không có `subscribe()` thủ công; `selectSignal` được tạo một lần theo lifecycle component. `@for (...; track row.id)` cho Angular identity của DOM views khi array view model thay đổi, nhưng **không thay thế selector memoization**.

Ví dụ này lọc **dữ liệu đã nạp vào Store**. Nếu tìm kiếm thực chất cần backend query, hãy dùng action/Effect tải theo query và cache các ID theo query thay vì tưởng `selectVisibleCourses` tự gọi HTTP.

## 18. Chi tiết route động với RxJS và `AsyncPipe`

Router có thể tái sử dụng cùng component khi `/courses/A` chuyển sang `/courses/B` theo cùng route config. Chọn ID trực tiếp từ `ActivatedRoute.paramMap`:

```ts
// course-detail-rx.component.ts
import { AsyncPipe } from '@angular/common';
import {
  Component, ChangeDetectionStrategy, inject,
} from '@angular/core';
import { ActivatedRoute } from '@angular/router';
import { Store } from '@ngrx/store';
import { distinctUntilChanged, map, of, switchMap } from 'rxjs';

import { selectCourseDetailById } from './catalog.selectors';
import type { CourseDetailVm } from './catalog.models';

@Component({
  selector: 'app-course-detail-rx',
  standalone: true,
  imports: [AsyncPipe],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    @if (detail$ | async; as vm) {
      <h1>{{ vm.title }}</h1>
      <p>Đã học: {{ vm.completedCount }}/{{ vm.totalCount }}</p>
      @if (!vm.isComplete) {
        <p role="status">Cần tải thêm bài học.</p>
      }
      @for (lesson of vm.lessons; track lesson.id) {
        <p>{{ lesson.title }}: {{ lesson.completed ? 'Xong' : 'Chưa xong' }}</p>
      }
    } @else {
      <p>Chưa có dữ liệu khóa học đang chọn.</p>
    }
  `,
})
export class CourseDetailRxComponent {
  private readonly route = inject(ActivatedRoute);
  private readonly store = inject(Store);

  readonly detail$ = this.route.paramMap.pipe(
    map(params => params.get('courseId')),
    distinctUntilChanged(),
    switchMap(id =>
      id === null
        ? of<CourseDetailVm | null>(null)
        : this.store.select(selectCourseDetailById(id)),
    ),
  );
}
```

Ở đây `detail$` là **một Observable property ổn định**; `AsyncPipe` subscribe theo view. Khi route ID thay đổi, `switchMap` unsubscribe selector A và subscribe selector B. Factory tạo selector **khi ID thay đổi**, không phải mỗi lần template được đánh giá.

`switchMap` trên `store.select(...)` **không tự hủy GET HTTP** do Effect khác sở hữu. Nếu có Effect tải Course theo route, cancellation và guard request ID phải được thiết kế ở Effect/reducer.

Nếu chỉ đổi `?tab=` mà `courseId` vẫn A, `distinctUntilChanged` tránh xây lại selector A.

## 19. Chi tiết bằng Signals: một computed ổn định

Thay vì dùng selector factory theo mỗi route ID, có thể lấy hai dictionary dưới dạng Signal, rồi join bằng `computed`.

```ts
// course-detail-signal.component.ts
import {
  ChangeDetectionStrategy, Component, computed, inject,
} from '@angular/core';
import { ActivatedRoute } from '@angular/router';
import { toSignal } from '@angular/core/rxjs-interop';
import { Store } from '@ngrx/store';
import { distinctUntilChanged, map } from 'rxjs';
import {
  selectCourseEntities, selectLessonEntities,
} from './catalog.selectors';
import { buildCourseDetail } from './catalog.view-model';

@Component({
  selector: 'app-course-detail-signal',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    @if (detail(); as vm) {
      <h1>{{ vm.title }}</h1>
      <p>{{ vm.completedCount }}/{{ vm.totalCount }} đã học</p>
      @for (lesson of vm.lessons; track lesson.id) {
        <p>{{ lesson.title }}: {{ lesson.completed ? 'Xong' : 'Chưa xong' }}</p>
      }
    } @else {
      <p>Chưa có dữ liệu.</p>
    }
  `,
})
export class CourseDetailSignalComponent {
  private readonly route = inject(ActivatedRoute);
  private readonly store = inject(Store);

  private readonly courses = this.store.selectSignal(
    selectCourseEntities,
  );
  private readonly lessons = this.store.selectSignal(
    selectLessonEntities,
  );

  readonly courseId = toSignal(
    this.route.paramMap.pipe(
      map(params => params.get('courseId')),
      distinctUntilChanged(),
    ),
    { initialValue: this.route.snapshot.paramMap.get('courseId') },
  );

  readonly detail = computed(() => {
    const id = this.courseId();
    const course = id === null ? null : this.courses()[id] ?? null;
    return buildCourseDetail(course, this.lessons());
  });
}
```

- `selectSignal` và `toSignal` được tạo một lần trong injection context của component.
- `computed` chỉ **đọc Signals** đã tạo; không tạo `toSignal` hoặc selector mới bên trong.
- ID A → B khiến `detail` chọn B từ dictionary canonical.
- Thay Lesson L1 bất biến khiến `lessons` Signal đổi và detail A tính lại.

Đây là **hai cách biểu diễn cùng một data model**, không cần lưu thêm một `WritableSignal<CourseDetailVm>` độc lập.

## 20. Memoization và structural sharing

Hãy tách bốn tầng:

| Tầng | Công cụ | Tại sao quan trọng |
| --- | --- | --- |
| State transition | Reducer + EntityAdapter | Đổi đúng object/array, giữ reference không liên quan |
| Selector | `createSelector`, `getSelectors` | Memoize projector theo input references |
| UI bridge | `Store.select`, `selectSignal`, `toSignal` | Quản lý emission, subscription/lifecycle |
| Template | `OnPush`, `@for track` | Quản lý render/view identity |

Ví dụ chỉ cập nhật `query`:

```ts
return { ...state, query: nextQuery };
```

`catalog` root mới nhưng `ids/entities/lessons` giữ reference. `selectAllCourses` có thể giữ array đã memoize; `selectVisibleCourses` tính lại vì query thật sự thay đổi.

Ví dụ cập nhật L1:

```ts
return {
  ...state,
  lessons: lessonAdapter.updateOne(
    { id: 'L1', changes: { completed: true } },
    state.lessons,
  ),
};
```

`selectAllCourses` có thể giữ array cũ; selector tiến độ và detail cần tính lại. Với selector detail sử dụng **toàn bộ `selectLessonEntities`**, thay một Lesson của Course B cũng có thể làm detail A recompute; đó là đúng nhưng có thể tối ưu khi có số đo hiệu năng.

**Không dùng comparator chỉ so `Course.id` để chặn update**: đổi `title` hoặc `completedCount` của cùng A vẫn là thay đổi có ý nghĩa.

## 21. Phân trang: `selectAll` không phải tổng dữ liệu server

Giả sử API phân trang:

```text
GET /api/courses?page=1 → 20 courses
GET /api/courses?page=2 → 20 courses
Server header/body totalCount = 5000
```

Nếu reducer gọi `courseAdapter.setAll(page2, state)` khi trang 2 đến, các Course trang 1 **biến mất** khỏi collection. Nếu gọi `upsertMany(page2, state)`, Course trang 1 vẫn có, nhưng `selectAllCourses` lúc này có **40 Course đã tải**, không phải trang 2 và không phải 5.000 bản ghi server.

Một mô hình phù hợp hơn cho danh sách phân trang:

```ts
export interface CourseQueryPage {
  readonly queryKey: string;
  readonly ids: readonly string[];
  readonly serverTotal: number;
  readonly fetchedAt: number;
}

export interface CourseQueryCache {
  readonly pagesByKey: Readonly<Record<string, CourseQueryPage>>;
}
```

`queryKey` đại diện cho một tập tham số đã chuẩn hóa như `{query:'angular',level:'all',page:2,size:20}`. Nếu ứng dụng nhiều tài khoản hoặc tenant, cache key phải chứa namespace có ý nghĩa tương ứng.

Selector/helper cho một trang:

```ts
import type { Course } from './catalog.models';

export function coursesForPage(
  entities: Readonly<Record<string, Course | undefined>>,
  page: CourseQueryPage | undefined,
): readonly Course[] {
  if (page === undefined) {
    return [];
  }

  return page.ids
    .map(id => entities[id])
    .filter((course): course is Course => course !== undefined);
}
```

Nếu các ID trong page chưa có entity, helper trên bỏ qua để không crash. Production nên trả thêm `missingIds` hoặc trạng thái `partial`, không âm thầm xem dữ liệu thiếu là một trang đầy đủ.

**Ba con số khác nhau:**

- `selectCourseTotal`: số Course **đang ở Entity Store**.
- `selectVisibleCourses.length`: số Course khớp filter ở client.
- `serverTotal`: số record backend báo cáo cho một query/page.

Không đặt nhãn `selectCourseTotal` là “Tổng mọi khóa học” nếu Store mới tải một vài trang.

## 22. Kết hợp với Effects: HTTP cập nhật bảng entities, selector chỉ đọc

Selector **không** gọi HTTP. Luồng đúng:

```mermaid
flowchart TD
  A["UI dispatch Load Requested(r1)"] --> E["NgRx Effect"]
  E --> H["GET /api/catalog"]
  H -->|"OK"| S["Load Succeeded(r1, snapshot)"]
  H -->|"Error"| F["Load Failed(r1, message)"]
  S --> R["EntityAdapter setAll"]
  F --> R
  R --> C["Canonical CatalogState"]
  C --> L["selectVisibleCourseCards"]
  C --> D["selectCourseDetailById"]
```

API service:

```ts
// catalog.api.ts
import { HttpClient } from '@angular/common/http';
import { Injectable, inject } from '@angular/core';
import type { Observable } from 'rxjs';
import type { Course, Lesson } from './catalog.models';

export interface CatalogSnapshot {
  readonly courses: readonly Course[];
  readonly lessons: readonly Lesson[];
}

@Injectable({ providedIn: 'root' })
export class CatalogApi {
  private readonly http = inject(HttpClient);

  load(): Observable<CatalogSnapshot> {
    return this.http.get<CatalogSnapshot>('/api/catalog');
  }
}
```

Effect:

```ts
// catalog.effects.ts
import { Injectable, inject } from '@angular/core';
import { Actions, createEffect, ofType } from '@ngrx/effects';
import {
  catchError, map, of, switchMap, takeUntil,
} from 'rxjs';

import { catalogActions } from './catalog.actions';
import { CatalogApi } from './catalog.api';

@Injectable()
export class CatalogEffects {
  private readonly actions$ = inject(Actions);
  private readonly api = inject(CatalogApi);

  readonly load$ = createEffect(() =>
    this.actions$.pipe(
      ofType(catalogActions.loadRequested),

      switchMap(({ requestId }) =>
        this.api.load().pipe(
          map(({ courses, lessons }) =>
            catalogActions.loadSucceeded({
              requestId,
              courses,
              lessons,
            }),
          ),

          // Lỗi một HTTP không được kết thúc effect dài hạn.
          catchError(() => of(
            catalogActions.loadFailed({
              requestId,
              message: 'Không tải được dữ liệu khóa học.',
            }),
          )),

          // Feature reset chủ động hủy request thuộc owner cũ.
          takeUntil(this.actions$.pipe(
            ofType(catalogActions.featureReset),
          )),
        ),
      ),
    ),
  );
}
```

Trong ứng dụng thật, `CatalogSnapshot` đến từ HTTP phải được kiểm tra shape, ID uniqueness, quan hệ lessonId/courseId và quyền truy cập **trước khi** dispatch `loadSucceeded`; generic `http.get<CatalogSnapshot>` chỉ là kiểm tra kiểu tĩnh, **không validate JSON runtime**.

Để effect hoạt động trong ứng dụng standalone, cần cấu hình `provideHttpClient()` từ `@angular/common/http` và `provideEffects(CatalogEffects)` từ `@ngrx/effects` cùng với `provideStore()`/`provideState(catalogFeature)` ở phần 8 (chỉ đăng ký mỗi provider ở scope phù hợp, không tạo Store root trùng). Component không gọi `CatalogApi.load()` trong selector.

### Vì sao `catchError` ở trong `switchMap`?

Nếu GET r1 lỗi, inner trả `loadFailed(r1)` rồi complete; effect ngoài vẫn nhận `loadRequested(r2)`. Nếu catch ở ngoài, effect có thể hoàn thành và bỏ những action sau. Đây là ranh giới lỗi chung của lập trình phản ứng Angular/NgRx.

### Vì sao cần cả `switchMap` và guard `requestId`?

- `switchMap` hủy subscription GET r1 khi load r2 được yêu cầu.
- Reducer từ chối `loadSucceeded(r1)` nếu hiện đang chờ r2, kể cả nếu một kết quả khác đi vào Store từ cache/WebSocket/Effect khác.
- `takeUntil(featureReset)` hủy request khi owner feature reset (ví dụ logout), trong khi reducer reset state.

Unsubscribe GET ở client không đồng nghĩa backend chưa nhận request. Với mutation `POST/PATCH` cần policy khác; không tự dùng `switchMap` chỉ vì nó tiện.

## 23. Quan hệ bị thiếu, bản ghi bị xóa và reset theo phiên

Một normalized collection có thể rơi vào trạng thái **không đồng bộ tạm thời**:

```text
Course A.lessonIds = ['L1','L2']
lessons.entities = { L1: { ... } }
```

Có ba cách sản phẩm có thể chọn:

1. **Tải bổ sung L2** và hiển thị `partial`/loading cho quan hệ đó.
2. **Từ chối cả snapshot** do API vi phạm contract (nếu tất cả Lesson phải được tải cùng Course).
3. **Chấp nhận partial snapshot** nhưng `missingLessonIds` phải được biểu thị công khai, không hiển thị “A chỉ có một Lesson”.

Với thao tác xóa Course A, reducer phải quyết định:

- Chỉ xóa Course A, giữ Lesson L1/L2 vì có cache độc lập? 
- Hay xóa các Lesson không còn owner theo policy cascade?
- Nếu đang `selectedCourseId='A'`, chọn `null` hoặc Course khác?
- Nếu danh sách query page có `ids=['A', ...]`, phải invalidate page/query cache?

**Không mặc định adapter `removeOne('A')` sẽ tự xóa L1/L2** trong một collection Lessons tách riêng. Adapter quản lý **collection được gọi**, không tự hiểu quan hệ nghiệp vụ.

### Logout và multi-tenant

Nếu tenant A và tenant B đều có khóa học `id='42'`, dùng cùng global entities map mà không reset hoặc namespace sẽ gây **lộ dữ liệu giữa scope**.

Những cách xử lý:

- Coi `(tenantId, courseId)` là composite identity.
- Giữ Store/feature theo scope và reset khi auth/tenant đổi.
- Không restore cache cũ trước khi xác nhận user có quyền với entity.
- Selector factory cache nếu có phải xóa hoặc namespace theo tenant.

`encodeURIComponent(id)` hay việc đặt prefix vào storage **không phải cơ chế xác thực**. Backend vẫn là nơi kiểm tra quyền.

## 24. Anti-pattern: tạo selector trong template, clone deep hoặc mutate

### 24.1. Tạo selector instance ở getter

```ts
get detail$() {
  return this.store.select(
    selectCourseDetailById(this.courseId),
  );
}
```

Sai vì mỗi lần getter chạy tạo selector instance và Observable mới. Nếu `AsyncPipe` nhận input mới, nó có thể unsubscribe/resubscribe.

**Sửa:** tạo `detail$` ổn định ở field từ route stream như phần 18 hoặc một selector cố định khi ID không đổi.

### 24.2. Lưu view model trở lại Store

```ts
// Thiết kế dễ lệch:
interface BadCatalogState {
  readonly entities: Record<string, Course>;
  readonly selectedDetail: CourseDetailVm | null;
}
```

Sau khi Lesson L1 đổi, phải cập nhật thêm `selectedDetail`, dễ quên. **Sửa:** chỉ lưu `selectedCourseId` và canonical Lessons; view model dẫn xuất bằng selector.

### 24.3. Mutate dictionary

```ts
// SAI:
(state.entities['A'] as { title: string }).title = 'Mới';
return state;
```

Selector memoization có thể không nhận thay đổi vì input reference không đổi. Dùng `courseAdapter.updateOne` hoặc object spread bất biến.

### 24.4. Sort array của Store trực tiếp

```ts
// Không làm:
const sorted = state.ids.sort();
```

`sort()` mutate array được gọi. Dùng comparator của adapter, hoặc tạo copy ở selector:

```ts
const sorted = [...state.ids].sort();
```

### 24.5. Deep clone mọi state

```ts
const next = structuredClone(state);
next.query = 'rxjs';
return next;
```

Dù query là field duy nhất đổi, clone này tạo references mới cho Course/Lesson dictionaries. Nó có thể làm các selector khác recompute không cần thiết. Structural sharing chỉ copy nhánh thay đổi.

### 24.6. Comparator bỏ qua thay đổi

```ts
distinctUntilChanged((a, b) => a?.id === b?.id)
```

Dùng cho luồng **identity** có thể đúng, nhưng dùng cho Course/detail object sẽ chặn thay đổi title/completedCount của cùng ID. Đừng tối ưu sai tính đúng dữ liệu.

## 25. Unit test helper join: đúng thứ tự, đúng quan hệ và missing IDs

Hàm `buildCourseDetail` không cần Angular `TestBed`, chỉ cần đối số thuần.

```ts
// catalog.view-model.spec.ts
import { buildCourseDetail } from './catalog.view-model';
import { COURSES, LESSONS } from './catalog.fixtures';
import type { Lesson } from './catalog.models';

describe('buildCourseDetail', () => {
  const courseA = COURSES[0]!;

  it('giữ thứ tự lessonIds, không duyệt dictionary tùy ý', () => {
    const byId: Record<string, Lesson> = {
      L2: LESSONS[1]!, // Cố ý đặt L2 trước trong dictionary.
      L1: LESSONS[0]!,
      L3: LESSONS[2]!,
    };

    const detail = buildCourseDetail(courseA, byId);

    expect(detail).not.toBeNull();
    expect(detail?.lessons.map(l => l.id)).toEqual(['L1', 'L2']);
    expect(detail?.completedCount).toBe(1);
    expect(detail?.totalCount).toBe(2);
    expect(detail?.missingLessonIds).toEqual([]);
    expect(detail?.isComplete).toBeTrue();
  });

  it('thiếu L2 thì báo partial, không crash', () => {
    const detail = buildCourseDetail(courseA, {
      L1: LESSONS[0]!,
    });

    expect(detail?.lessons.map(l => l.id)).toEqual(['L1']);
    expect(detail?.totalCount).toBe(2);
    expect(detail?.missingLessonIds).toEqual(['L2']);
    expect(detail?.isComplete).toBeFalse();
  });

  it('Lesson trùng ID nhưng thuộc Course khác bị coi là sai quan hệ', () => {
    const detail = buildCourseDetail(courseA, {
      L1: { ...LESSONS[0]!, courseId: 'B' },
      L2: LESSONS[1]!,
    });

    expect(detail?.missingLessonIds).toEqual(['L1']);
    expect(detail?.lessons.map(l => l.id)).toEqual(['L2']);
  });

  it('course null trả null, không tự dựng bản rỗng', () => {
    expect(buildCourseDetail(null, {})).toBeNull();
  });
});
```

Các test này chứng minh **ngữ nghĩa quan hệ**; chúng không tự chứng minh NgRx selectors được nối đúng feature state. Phần sau test cả adapters và selectors.

## 26. Test EntityAdapter và selector trên root state

Dựng state thật qua `catalogReducer`, không tự đoán thứ tự `ids` hoặc thủ công sửa `entities`:

```ts
// catalog.selectors.spec.ts
import { catalogReducer } from './catalog.reducer';
import { initialCatalogState } from './catalog.state';
import { catalogActions } from './catalog.actions';
import { COURSES, LESSONS } from './catalog.fixtures';
import {
  selectAllCourses,
  selectCourseIds,
  selectCourseTotal,
  selectCourseEntities,
  selectLessonEntities,
  selectVisibleCourses,
  selectVisibleCourseCards,
  selectCourseDetailById,
  selectSelectedCourseDetail,
} from './catalog.selectors';

function loadedState() {
  const loading = catalogReducer(
    initialCatalogState,
    catalogActions.loadRequested({ requestId: 'r1' }),
  );

  return catalogReducer(
    loading,
    catalogActions.loadSucceeded({
      requestId: 'r1',
      courses: COURSES,
      lessons: LESSONS,
    }),
  );
}

describe('Entity selectors', () => {
  it('getSelectors trả IDs, dictionary, all và total', () => {
    const root = { catalog: loadedState() };

    expect(selectCourseTotal(root)).toBe(2);
    expect(selectCourseIds(root)).toEqual(['A', 'B']);
    expect(selectCourseEntities(root)['A']?.title)
      .toBe('Angular Reactive Programming');
    expect(selectLessonEntities(root)['L3']?.courseId).toBe('B');
    expect(selectAllCourses(root).map(c => c.id)).toEqual(['A', 'B']);
  });

  it('selectVisibleCourses lọc theo query/level', () => {
    let feature = loadedState();

    feature = catalogReducer(
      feature,
      catalogActions.queryChanged({ query: 'rxjs' }),
    );

    const root = { catalog: feature };
    expect(selectVisibleCourses(root).map(c => c.id)).toEqual(['B']);

    const onlyAdvanced = catalogReducer(
      feature,
      catalogActions.levelFilterChanged({ level: 'advanced' }),
    );

    expect(selectVisibleCourses({
      catalog: onlyAdvanced,
    })).toEqual([]);
  });

  it('selector detail A join đúng L1/L2 và tiến độ', () => {
    const root = { catalog: loadedState() };
    const detail = selectCourseDetailById('A')(root);

    expect(detail?.title).toBe('Angular Reactive Programming');
    expect(detail?.lessons.map(l => l.id)).toEqual(['L1', 'L2']);
    expect(detail?.completedCount).toBe(1);
    expect(detail?.totalCount).toBe(2);
  });

  it('selector list trả hai card có tiến độ', () => {
    const root = { catalog: loadedState() };
    const cards = selectVisibleCourseCards(root);

    expect(cards.map(c => [c.id, c.completedCount, c.totalCount]))
      .toEqual([['A', 1, 2], ['B', 0, 1]]);
    expect(cards.every(c => c.isComplete)).toBeTrue();
  });

  it('selector selected detail đọc đúng ID trong Store', () => {
    const selected = catalogReducer(
      loadedState(),
      catalogActions.courseSelected({ courseId: 'A' }),
    );

    const root = { catalog: selected };
    expect(selectSelectedCourseDetail(root)?.id).toBe('A');
  });
});
```

**Khi dùng trong project thật:** Các snippets được đặt theo tên file ghi trong comment; điều chỉnh đường import theo cấu trúc thư mục thực tế, nhưng vẫn dùng một model và feature state thống nhất để test/selector không bị lệch type.

### Vì sao test không tự tạo dictionary bằng index array?

`@ngrx/entity` có thể duy trì sorted IDs theo `sortComparer`, nên việc tự dựng `ids` từ thứ tự API rồi giả định đó là behavior adapter là thiếu kiểm chứng. Dùng reducer/adapter thật trong fixture khiến test phản ánh đúng cơ chế.

## 27. Test memoization và structural sharing, không chỉ output

Khi chỉ đổi query, `ids/entities/lessons` nên giữ reference. Selector `selectAllCourses` không cần tạo array mới, nhưng `selectVisibleCourses` phải được phép trả kết quả đã lọc mới.

```ts
import {
  initialCatalogState,
} from './catalog.state';
import {
  catalogReducer,
} from './catalog.reducer';
import {
  catalogActions,
} from './catalog.actions';

it('query đổi: selectAll giữ reference nhưng visible lọc lại', () => {
  const feature1 = loadedState();
  const root1 = { catalog: feature1 };

  const allBefore = selectAllCourses(root1);
  const visibleBefore = selectVisibleCourses(root1);

  const feature2 = catalogReducer(
    feature1,
    catalogActions.queryChanged({ query: 'rxjs' }),
  );

  const root2 = { catalog: feature2 };

  expect(feature2.entities).toBe(feature1.entities);
  expect(feature2.ids).toBe(feature1.ids);
  expect(feature2.lessons).toBe(feature1.lessons);

  expect(selectAllCourses(root2)).toBe(allBefore);
  expect(selectVisibleCourses(root2)).not.toBe(visibleBefore);
  expect(selectVisibleCourses(root2).map(c => c.id)).toEqual(['B']);
});
```

Khi cập nhật Lesson L1, Course entities không đổi nhưng card/detail A có tiến độ mới:

```ts
it('Lesson đổi: list/detail cập nhật nhưng Course array giữ reference', () => {
  const state1 = loadedState();
  const root1 = { catalog: state1 };
  const allBefore = selectAllCourses(root1);
  const cardsBefore = selectVisibleCourseCards(root1);
  const detailSelectorA = selectCourseDetailById('A');
  const detailBefore = detailSelectorA(root1);

  const state2 = catalogReducer(
    state1,
    catalogActions.lessonCompletionChanged({
      lessonId: 'L2',
      completed: true,
    }),
  );

  const root2 = { catalog: state2 };

  expect(state2.entities).toBe(state1.entities);
  expect(state2.ids).toBe(state1.ids);
  expect(state2.lessons).not.toBe(state1.lessons);
  expect(selectAllCourses(root2)).toBe(allBefore);

  const cardsAfter = selectVisibleCourseCards(root2);
  expect(cardsAfter).not.toBe(cardsBefore);
  expect(cardsAfter[0].completedCount).toBe(2);

  const detailAfter = detailSelectorA(root2);
  expect(detailAfter).not.toBe(detailBefore);
  expect(detailAfter?.completedCount).toBe(2);

  // Bản cũ không bị mutate.
  expect(detailBefore?.completedCount).toBe(1);
});
```

Test `CourseTitleChanged(A, sameTitle)` nên assert `expect(next).toBe(previous)`; ID sai cũng là no-op. `readonly` compile-time **không phải deep freeze**: thêm development freeze/test mutation nếu team cần phát hiện lỗi cập nhật trực tiếp.

## 28. Test Router A → B với `RouterTestingHarness` và MockStore

Màn hình detail Signals phần 19 cho phép test route reuse và việc đọc đúng ID mới:

```ts
// course-detail-signal.component.spec.ts
import { TestBed } from '@angular/core/testing';
import { provideRouter } from '@angular/router';
import { RouterTestingHarness } from '@angular/router/testing';
import { provideMockStore, MockStore } from '@ngrx/store/testing';
import { CourseDetailSignalComponent } from './course-detail-signal.component';
import { catalogReducer } from './catalog.reducer';
import { catalogActions } from './catalog.actions';
import { initialCatalogState } from './catalog.state';
import { COURSES, LESSONS } from './catalog.fixtures';

function makeLoadedState() {
  const loading = catalogReducer(
    initialCatalogState,
    catalogActions.loadRequested({ requestId: 'test' }),
  );

  return catalogReducer(
    loading,
    catalogActions.loadSucceeded({
      requestId: 'test',
      courses: COURSES,
      lessons: LESSONS,
    }),
  );
}

describe('CourseDetailSignalComponent', () => {
  beforeEach(() => {
    TestBed.configureTestingModule({
      imports: [CourseDetailSignalComponent],
      providers: [
        provideRouter([{
          path: 'courses/:courseId',
          component: CourseDetailSignalComponent,
        }]),
        provideMockStore({
          initialState: { catalog: makeLoadedState() },
        }),
      ],
    });
  });

  it('A→B: component có thể reuse, detail luôn theo route ID mới', async () => {
    const harness = await RouterTestingHarness.create();

    const first = await harness.navigateByUrl(
      '/courses/A', CourseDetailSignalComponent,
    );
    expect(first.detail()?.id).toBe('A');
    expect(first.detail()?.lessons.map(l => l.id)).toEqual(['L1','L2']);

    const second = await harness.navigateByUrl(
      '/courses/B', CourseDetailSignalComponent,
    );

    expect(second).toBe(first); // Reuse mặc định cùng route config.
    expect(second.detail()?.id).toBe('B');
    expect(second.detail()?.lessons.map(l => l.id)).toEqual(['L3']);

    harness.fixture.destroy();
  });

  it('Store cập nhật Lesson A, UI detail A dẫn xuất tiến độ mới', async () => {
    const harness = await RouterTestingHarness.create();
    const mockStore = TestBed.inject(MockStore);
    const component = await harness.navigateByUrl(
      '/courses/A', CourseDetailSignalComponent,
    );

    expect(component.detail()?.completedCount).toBe(1);

    const nextCatalog = catalogReducer(
      makeLoadedState(),
      catalogActions.lessonCompletionChanged({
        lessonId: 'L2', completed: true,
      }),
    );

    mockStore.setState({ catalog: nextCatalog });
    harness.fixture.detectChanges();

    expect(component.detail()?.completedCount).toBe(2);
    harness.fixture.destroy();
  });
});
```

Test này kiểm tra **Router + Signal + Store selector**, không test HTTP. Nếu app có custom `RouteReuseStrategy`, test phải dùng strategy thực tế hoặc nêu rõ khác với default.

## 29. Test Effects: GET cũ bị hủy, request mới cập nhật canonical state

Khi một module thực sự load dữ liệu từ server, test teardown ở tầng HTTP riêng:

```ts
// catalog.effects.spec.ts — ví dụ độc lập
import { provideHttpClient } from '@angular/common/http';
import {
  HttpTestingController, provideHttpClientTesting,
} from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import { provideMockActions } from '@ngrx/effects/testing';
import type { Action } from '@ngrx/store';
import { Subject } from 'rxjs';
import { CatalogApi } from './catalog.api';
import { CatalogEffects } from './catalog.effects';
import { catalogActions } from './catalog.actions';
import { COURSES, LESSONS } from './catalog.fixtures';

describe('CatalogEffects HTTP lifecycle', () => {
  it('load r2 hủy GET r1', () => {
    const actions$ = new Subject<Action>();

    TestBed.configureTestingModule({
      providers: [
        provideHttpClient(),
        provideHttpClientTesting(),
        provideMockActions(() => actions$.asObservable()),
        CatalogApi,
        CatalogEffects,
      ],
    });

    const httpMock = TestBed.inject(HttpTestingController);
    const effects = TestBed.inject(CatalogEffects);
    const emitted: Action[] = [];
    const sub = effects.load$.subscribe(a => emitted.push(a));

    actions$.next(catalogActions.loadRequested({requestId:'r1'}));
    const request1 = httpMock.expectOne('/api/catalog');
    expect(request1.cancelled).toBeFalse();

    actions$.next(catalogActions.loadRequested({requestId:'r2'}));
    expect(request1.cancelled).toBeTrue();

    const request2 = httpMock.expectOne('/api/catalog');
    request2.flush({ courses: COURSES, lessons: LESSONS });

    expect(emitted.length).toBe(1);
    expect(emitted[0].type).toBe(catalogActions.loadSucceeded.type);

    sub.unsubscribe();
    actions$.complete();
    httpMock.verify();
  });
});
```

Trong ví dụ hai request cùng URL, `expectOne('/api/catalog')` lần thứ hai nhận request còn hoạt động vì request1 đã được match bằng `expectOne` trước đó. Nếu thêm nhiều request song song, chọn matcher theo params/correlation ID để tránh test bắt nhầm.

`TestRequest.cancelled` chứng minh **subscription HTTP đã bị hủy**; test reducer guard chứng minh **kết quả quá hạn không ghi đè state**. Hai bài kiểm tra là bổ sung, không thay thế.

## 30. Bảng chẩn đoán khi list và detail không khớp

| Hiện tượng | Nguyên nhân có thể | Hướng kiểm tra |
| --- | --- | --- |
| List có Course nhưng detail trả null | Route ID khác key entities; feature chưa load; tenant sai | Kiểm `selectCourseEntities`, route param và namespace |
| Detail có Course nhưng Lessons rỗng | `lessonIds` thiếu hoặc `lessons.entities` chưa nạp | Kiểm `missingLessonIds` và request lifecycle |
| Lesson hiện sai thứ tự | Duyệt `Object.values(lessons.entities)` | Duyệt `course.lessonIds` theo thứ tự |
| Course A đổi title nhưng list không đổi | Reducer mutate entity / selector equality sai | Dùng adapter immutable và test references |
| Query đổi làm detail A recompute vô ích | Deep-clone Course/lessons khi chỉ đổi query | Structural sharing, giữ dictionaries |
| `selectAll` mất page trước | Dùng `setAll` cho một trang riêng | Query page cache hoặc `upsertMany` theo policy |
| Tổng course khác server total | Nhầm EntityAdapter total với backend total | Lưu `serverTotal` riêng cho query |
| Selector được tạo lại liên tục | Factory trong getter/template | Khởi tạo module-level hoặc theo owner |
| Detail A xuất hiện sau khi mở B | Component giữ selector A; request cũ không guard | Theo `paramMap`, cancel GET, guard requestId |
| Change Detection chạy nhiều | Selector projector nặng, VM array mới | Profile và phân tách selectors, `track id` |
| Toggle Lesson làm Course B đổi object | Reducer deep-clone cả entities | Chỉ update Lesson collection |
| Một Course sai tiến độ | Lesson ID trùng hoặc sai `courseId` | Validate payload và join guard |
| Feature không có dữ liệu trong test | Feature name không khớp `provideMockStore` root | Kiểm `name:'catalog'`, key `catalog` |
| Không biết empty hay error | UI chỉ nhìn length | Kết hợp `loadStatus/errorMessage` vào view state |
| Chuyển tenant thấy dữ liệu cũ | Store/cache không reset theo auth scope | Namespace, reset và authorization |

## 31. Checklist thiết kế selector từ entity state

Trước khi đưa một normalized feature vào production, kiểm tra từng lớp:

### Dữ liệu và adapter

- [ ] Mỗi entity có ID duy nhất theo **scope nghiệp vụ**.
- [ ] Có `courseAdapter` và `lessonAdapter` tách collection.
- [ ] `selectId` nhất quán với IDs server và route.
- [ ] `sortComparer` phản ánh thứ tự danh sách mong muốn, có tie-break khi cần.
- [ ] Quan hệ `lessonIds`/`courseId` được validate ở ingress.
- [ ] `setAll`, `upsertMany`, `updateOne`, `removeOne` được dùng theo semantics đúng.
- [ ] Reducer không mutate, action no-op giữ reference.
- [ ] `selectedCourseId` không trỏ entity đã bị xóa hoặc trái scope.
- [ ] Data auth/tenant được reset hoặc namespace theo owner.
- [ ] Khi phân trang, có `query page ids` và `serverTotal` tách khỏi entity count.

### Selector

- [ ] `getSelectors(...)` được gọi **một lần tại module-level** cho feature.
- [ ] `selectIds`, `selectEntities`, `selectAll`, `selectTotal` được đặt tên rõ.
- [ ] `selectVisibleCourses` đọc filter, không persist bản danh sách đã lọc.
- [ ] `selectCourseById` có chính sách lifecycle selector factory.
- [ ] `selectSelectedCourseDetail` join đúng `Course → lessonIds → Lesson`.
- [ ] Thứ tự chi tiết theo `lessonIds`, không theo object dictionary iteration.
- [ ] Có xử lý ID thiếu hoặc Lesson thuộc sai Course.
- [ ] `notFound`/`loading`/`error`/`empty`/`partial` không bị đánh đồng.
- [ ] Projectors thuần, không HTTP, storage, `dispatch` hoặc subscription.
- [ ] Không dùng comparator bỏ qua `title`, `completed`, quyền hoặc field có ý nghĩa.
- [ ] Không tạo `createSelector`, `store.select`, `toSignal` trong getter/template.

### Angular/RxJS/NgRx lifecycle

- [ ] List component đọc một Signal/Observable **ổn định**.
- [ ] Detail route theo `paramMap` và `distinctUntilChanged` theo đúng ID.
- [ ] Route reuse A → B không giữ selector hoặc view model của A.
- [ ] `switchMap` HTTP GET nằm ở Effect, có `catchError` trong inner.
- [ ] Reducer guard `requestId` để chống action kết quả quá hạn.
- [ ] `takeUntil(featureReset)` hoặc phương án hủy phù hợp auth/route.
- [ ] `AsyncPipe`/`toSignal`/`selectSignal` quản lý subscription theo owner.
- [ ] `@for track course.id` giữ identity view khi view-model array đổi.
- [ ] Cache selector factory nếu có phải có giới hạn, eviction và tenant scope.

### Kiểm thử

- [ ] Pure helper `buildCourseDetail` test thứ tự và dữ liệu thiếu.
- [ ] Selector test đúng list/filter/detail/selection.
- [ ] Test structural sharing khi query hoặc Lesson cập nhật.
- [ ] Test no-op action giữ state reference.
- [ ] Test route A → B trong cùng component nếu dùng Router reuse mặc định.
- [ ] Test HTTP cancellation và guard stale result riêng biệt.
- [ ] Test phân trang và `serverTotal` khi có server pagination.
- [ ] Test clear/logout không lộ entity giữa tài khoản.

## 32. Bài tập thực hành: catalog chuẩn hóa và hai màn hình

Cho dữ liệu:

```ts
const courses: readonly Course[] = [
  {
    id: 'A',
    title: 'Angular Reactive Programming',
    level: 'advanced',
    lessonIds: ['L1', 'L2'],
  },
  {
    id: 'B',
    title: 'RxJS căn bản',
    level: 'beginner',
    lessonIds: ['L3'],
  },
];

const lessons: readonly Lesson[] = [
  { id: 'L1', courseId: 'A', title: 'Writable Signals', completed: true },
  { id: 'L2', courseId: 'A', title: 'Computed Signals', completed: false },
  { id: 'L3', courseId: 'B', title: 'Observable cơ bản', completed: false },
];
```

Mặc định đã load thành công tất cả entity và `query=''`, `levelFilter='all'`, `selectedCourseId=null`. **Mỗi ca trong bảng là độc lập từ state mặc định**, trừ ca ghi rõ một chuỗi thay đổi. Không cộng dồn các ca không liên quan.

| Ca | Thao tác | Kết quả cần kiểm tra |
| --- | --- | --- |
| A | `selectCourseIds`, `selectAllCourses`, `selectCourseTotal` | IDs A/B theo sort; total 2 |
| B | `query='angular'` | Visible chỉ A |
| C | `levelFilter='beginner'` | Visible chỉ B |
| D | Query `'rxjs'` + level `'advanced'` | Visible rỗng, nhưng total vẫn 2 |
| E | Chọn Course A | `selectSelectedCourseDetail` có L1, L2 đúng thứ tự |
| F | Không chọn Course | `selectSelectedCourseDetail === null` |
| G | `selectCourseDetailById('MISSING')` | Null, không throw |
| H | L2.completed chuyển từ false → true | Detail A có completedCount 2 |
| I | Chỉ `queryChanged` | Course/lesson entities giữ reference |
| J | Sửa title A → `'Z Angular'` | Adapter cập nhật A và thứ tự Course theo comparator |
| K | Bị mất Lesson L2 khỏi snapshot | Detail A `isComplete=false`, `missingLessonIds=['L2']` |
| L | Lesson L1 có `courseId='B'` nhưng Course A trỏ L1 | Không join nhầm; báo missing L1 |
| M | Action `courseTitleChanged('A', sameTitle)` | Reducer trả chính state cũ |
| N | `loadRequested(r2)` rồi nhận `loadSucceeded(r1)` | Guard bỏ response cũ |
| O | `/courses/A` → `/courses/B` trên cùng route config | Detail cập nhật B mà không cần remount component |
| P | `/courses/A?tab=overview` → `?tab=progress` | Không tạo selector theo ID mới khi ID vẫn A |
| Q | `loadRequested(r1)` rồi `featureReset` | Hủy GET r1, reset state |
| R | Backend phân trang, đã nạp 40/5000 Course | `selectTotal=40` khác `serverTotal=5000` |
| S | Hai tenant đều có Course `'42'` | Namespace/authorization ngăn lộ chéo |
| T | List cards sau toggle L2 | Progress A đổi; Course B object giữ reference |

### Yêu cầu triển khai

1. Tạo `Course`, `Lesson`, `CourseListItemVm`, `CourseDetailVm`.
2. Tạo Course và Lesson adapters, giải thích `sortComparer` của từng collection.
3. Thiết kế `CatalogState` có entity maps, filter, selection và trạng thái load.
4. Tạo action group và reducer dùng `setAll`, `updateOne`, guard `requestId`.
5. Đăng ký `createFeature({name:'catalog',reducer})`.
6. Gọi `getSelectors(...)` ở module-level để lấy bốn selectors cơ sở cho hai collections.
7. Tạo `selectVisibleCourses` và `selectVisibleCourseCards`.
8. Tạo `selectSelectedCourse` và `selectSelectedCourseDetail`.
9. Tạo `selectCourseById(id)` và `selectCourseDetailById(id)` factory, giải thích memoization của từng instance.
10. Viết `buildCourseDetail` giữ thứ tự `lessonIds`.
11. Xử lý Lesson thiếu hoặc sai `courseId` bằng `isComplete/missingLessonIds`.
12. Tạo component list với `selectSignal` và `@for track`.
13. Tạo component chi tiết với `paramMap → switchMap(store.select(...))`.
14. Tạo bản chi tiết Signals với `selectSignal` + `toSignal` + `computed`.
15. Dùng Jasmine test `selectAllCourses(root)` và `selectCourseTotal(root)`.
16. Test query thay đổi nhưng `selectAllCourses(rootNew) === selectAllCourses(rootOld)`.
17. Test Lesson L2 thay đổi: tiến độ A được cập nhật và Course dictionaries không bị mutate.
18. Test `RouterTestingHarness` điều hướng A → B.
19. Test GET r1 bị hủy khi r2 được phát.
20. Đề xuất policy `serverTotal`, pagination, reset tenant và stale/partial state.

### Câu hỏi tự kiểm tra

1. Vì sao `selectAllCourses` trả `Course[]` nhưng `selectCourseEntities` trả dictionary?
2. Nếu `Course A.lessonIds=['L1','L2']`, điều gì đảm bảo thứ tự L1 trước L2?
3. Tại sao `selectCourseTotal===0` chưa chứng minh server trả danh sách rỗng?
4. Vì sao việc gọi `selectCourseDetailById(id)` trong getter có thể tốn thêm chi phí?
5. Khi chỉ sửa `query`, selector nào có lý do recompute, selector nào có thể giữ cache?
6. Khi `Lesson L2` thay đổi, vì sao `Course A` object có thể giữ nguyên reference?
7. `setAll` khác `upsertMany` ở ngữ nghĩa gì?
8. Tại sao `selectAllCourses` không đại diện cho một page trong server pagination?
9. `switchMap` ở route selector khác `switchMap` trong Effect HTTP ở điểm nào?
10. Vì sao không dùng `distinctUntilChanged((a,b)=>a?.id===b?.id)` cho CourseDetailVm?
11. `isComplete=false` khác `completedCount=0` như thế nào?
12. Nếu Course A bị xóa, adapter có tự xóa Lessons L1/L2 không?

<details>
<summary>Gợi ý tự đối chiếu</summary>

1. `selectAll` dựng array theo `ids`; `selectEntities` dùng lookup theo ID.
2. Selector join duyệt **`course.lessonIds`**, không duyệt dictionary.
3. Chưa load, lỗi, filter không match hoặc cache trống đều có thể cho 0.
4. Mỗi factory call tạo selector instance/memoization mới; getter và Observable mới có thể tạo subscription churn.
5. Filter selector phải tính lại khi query đổi; `selectAll` có thể giữ reference nếu `ids/entities` cũ.
6. Lessons là collection tách riêng; immutable update chỉ đổi nhánh Lessons.
7. `setAll` thay toàn collection, có thể xóa entity vắng mặt; `upsertMany` giữ entity khác.
8. Entity Store có thể chứa nhiều pages; cần query-specific IDs và server total.
9. Route selector chỉ đổi subscription đọc Store; Effect HTTP mới sở hữu request cancellation.
10. Cùng Course ID vẫn có thể đổi title, Lesson progress, quyền và nội dung detail.
11. Thiếu Lesson nghĩa chưa có dữ liệu đầy đủ; không đồng nghĩa Lesson đã được xác nhận chưa học.
12. Không; adapter chỉ cập nhật collection đã gọi; cascade thuộc policy nghiệp vụ.

</details>

## 33. Ghi nhớ

**Entity state chuẩn hóa giúp có một nguồn dữ liệu canonical theo ID; selector chuyển dữ liệu đó thành hình dạng mà UI cần.** Với `@ngrx/entity`, dùng adapter `getSelectors` để có `selectIds`, `selectEntities`, `selectAll`, `selectTotal`; kết hợp chúng bằng `createSelector` thành danh sách lọc, card tiến độ và chi tiết được join qua `lessonIds`. Giữ thứ tự và quan hệ đúng, biểu thị dữ liệu thiếu thay vì che giấu. Selector phải **thuần, ổn định, không có HTTP**, còn reducer cập nhật bằng adapter bất biến và Effect xử lý async/cancellation. Khi route ID đổi, dùng một stream hoặc Signal có owner rõ, không tạo selector factory trong template. Kiểm thử phải chứng minh **output đúng, reference ổn định khi không đổi, join không sai entity, Router reuse và teardown HTTP**.

## 34. Tham khảo chính thức

- [NgRx — Entity](https://ngrx.io/guide/entity): `createEntityAdapter`, `EntityState`, CRUD và selectors.
- [NgRx — Entity adapter API](https://ngrx.io/guide/entity/adapter): `getSelectors`, `setAll`, `updateOne`, `upsertMany`, `sortComparer`.
- [NgRx — Store selectors](https://ngrx.io/guide/store/selectors): `createSelector`, memoization và selector composition.
- [NgRx — Feature creators](https://ngrx.io/guide/store/feature-creators): `createFeature` và generated selectors.
- [NgRx — Reducers](https://ngrx.io/guide/store/reducers): reducers thuần và cập nhật immutable.
- [NgRx — Effects](https://ngrx.io/guide/effects): side effect HTTP, concurrency, error handling.
- [NgRx — Testing](https://ngrx.io/guide/store/testing): MockStore và selector tests.
- [Angular — Signals](https://angular.dev/guide/signals): `computed` và reactive state.
- [Angular — RxJS interop](https://angular.dev/ecosystem/rxjs-interop): `toSignal`, injection context và cleanup.
- [Angular — Router testing](https://angular.dev/guide/routing/testing): `RouterTestingHarness` và route param changes.
- [Angular — HTTP testing](https://angular.dev/guide/http/testing): `HttpTestingController` và request cancellation.
- [RxJS — switchMap](https://rxjs.dev/api/operators/switchMap): thay inner subscription khi nguồn phát giá trị mới.
