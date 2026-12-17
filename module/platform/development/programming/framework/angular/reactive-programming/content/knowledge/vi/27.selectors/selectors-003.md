# Memoization, reference equality và điều kiện tính lại

## Mục tiêu học tập

Trong module **ANGULAR_REACTIVE_PROGRAMMING**, Angular tổ chức trạng thái và luồng sự kiện bằng **Signals, RxJS và NgRx**; kết hợp dữ liệu đồng bộ/bất đồng bộ, kiểm soát subscription, hủy yêu cầu cũ và kiểm thử những chuyển đổi trạng thái. Khi dữ liệu đi qua **NgRx selectors**, một câu hỏi quan trọng xuất hiện: **khi Store cập nhật, selector có phải tính lại không, và nếu tính lại thì giao diện có nhận một giá trị mới không?**

Bài thuộc chương **Selector**, với đề mục **“Memoization, reference equality và điều kiện tính lại”**. Trọng tâm là mô hình **input selectors → projector → kết quả memoized → consumer**, không chỉ thuộc cú pháp `createSelector`.

Sau bài này, bạn có thể:

1. Giải thích **memoization** là lưu kết quả của phép tính theo các input đã thấy; phân biệt với cache HTTP, persistence và RxJS replay.
2. Phân biệt **reference equality** của object/array với **value equality** của primitive và nội dung cấu trúc.
3. Hiểu khi nào NgRx `createSelector` **gọi lại projector**: các giá trị trả về từ input selector có thay đổi theo phép so sánh mặc định hay không.
4. Hiểu tại sao **projector tính lại** không đồng nghĩa **Store consumer nhận giá trị mới** và cũng không đồng nghĩa Angular luôn render lại DOM.
5. Viết reducer immutable, giữ **structural sharing** và `return state` cho action không đổi dữ liệu để giúp selector hoạt động hiệu quả.
6. Tránh input selector luôn tạo object/array mới, mutate dữ liệu nguồn, tạo selector mới trong template hoặc đưa side effect vào projector.
7. Thiết kế selector dẫn xuất theo nhánh state hẹp và selector factory ổn định khi cần tham số `id`.
8. Sử dụng `Store.selectSignal` hoặc `Store.select`/`AsyncPipe` mà không tự nhân bản một nguồn WritableSignal.
9. Viết kiểm thử xác định đếm số lần projector gọi, so tham chiếu kết quả, kiểm tra thay đổi cùng/khác nhánh và đối chiếu với Angular `computed`, RxJS `distinctUntilChanged`.

> **Điểm cốt lõi:** `createSelector` không quyết định tính lại chỉ vì **root state object** vừa có reference mới. Nó xét **đầu ra của các input selector** theo phép so sánh memoization; những đầu ra đó ổn định hay không phụ thuộc vào cách tổ chức state, reducer và selector.

## 1. Ba câu hỏi khác nhau

Giả sử app có danh sách khóa học và một nhánh theme. Khi người dùng đổi theme từ light sang dark, Store phát state root mới. Điều gì xảy ra với selector đếm khóa học?

Có ba tầng cần phân biệt:

1. **Selector function được gọi hay được đánh giá lại?** Store/subscriber có thể đánh giá selector sau một action.
2. **Projector của `createSelector` có chạy lại không?** Nếu input selector trả cùng các argument theo equality mặc định, NgRx dùng lại kết quả được nhớ.
3. **Consumer có nhận giá trị mới / template có đổi không?** Kết quả được so sánh ở bề mặt lựa chọn/phát giá trị, rồi Angular còn có cơ chế change detection riêng.

```mermaid
flowchart TD
  A["Action → reducer → state root tiếp theo"] --> B["Input selector 1, 2, ..."]
  B --> C{"Arguments có thay đổi?"}
  C -- "Không" --> D["Trả kết quả memoized"]
  C -- "Có" --> E["Chạy projector"]
  E --> F["Tạo/nhận kết quả mới"]
  D --> G["Store.select / selectSignal"]
  F --> G
  G --> H{"Kết quả có được xem là thay đổi?"}
  H -- "Có" --> I["Consumer thấy giá trị mới"]
  H -- "Không" --> J["Không phát giá trị trùng theo chính sách"]
  I --> K["Angular xử lý view theo cơ chế của nó"]
```

Một hành động chỉ thay `session.theme` có thể khiến Store đánh giá selector, nhưng nếu `courses.ids` vẫn cùng reference, projector `countIds(ids)` không cần chạy lại. Điều đó **không đồng nghĩa Store không xử lý action**; nó chỉ nghĩa là **một phép tính dẫn xuất đã được tiết kiệm**.

### 1.1. Bảng thuật ngữ

| Thuật ngữ | Diễn giải | Không nên đánh đồng với |
| --- | --- | --- |
| **Selector** | Hàm chọn/dẫn xuất dữ liệu từ Store | HTTP request |
| **Input selector** | Hàm trả những dữ liệu mà projector phụ thuộc | Luôn là root state |
| **Projector** | Hàm tính kết quả từ các input đã chọn | Toàn bộ selector gồm memoization |
| **Memoization** | Tái dùng kết quả cho bộ arguments phù hợp | Cache tất cả truy vấn mãi mãi |
| **Reference equality** | So sánh identity của array/object | So sánh nội dung sâu |
| **Structural sharing** | Dùng lại reference của nhánh không đổi trong state immutable | Mutate trực tiếp state cũ |
| **Result equality** | Kết quả selector mới có được coi là khác kết quả cũ? | Input equality |
| **Emission** | Giá trị được Observable/Signal đưa tới consumer | Projector chắc chắn vừa chạy |
| **Change detection** | Angular đánh giá/cập nhật view | Mỗi lần projector tính lại |

### 1.2. Một ví dụ trực quan

```ts
const courses = [
  { id: 'C101', title: 'Signals' },
  { id: 'C202', title: 'RxJS' }
];

const stateA = {
  courses,
  theme: 'light'
};

const stateB = {
  ...stateA,
  theme: 'dark'
};

stateA !== stateB;               // true: root mới
stateA.courses === stateB.courses; // true: nhánh courses giữ nguyên
```

Nếu selector chỉ phụ thuộc `state.courses`, reference đầu vào **không đổi**. Vì vậy projector memoized có thể không phải tính lại dù root state đổi.

Nếu selector lại phụ thuộc trực tiếp toàn bộ `state`, nó sẽ thấy root mới và có thể phải tính lại dù các khóa học không đổi. Vì vậy **chọn đầu vào hẹp** quan trọng không kém viết reducer immutable.

## 2. Reference equality không phải deep equality

JavaScript có kiểu primitive và các object/array được truy cập qua reference.

```ts
const first = [1, 2, 3];
const alias = first;
const clone = [1, 2, 3];

first === alias; // true: cùng reference
first === clone; // false: hai array khác reference

const x = { count: 3 };
const y = { count: 3 };

x === y; // false dù nội dung giống
3 === 3; // true
'abc' === 'abc'; // true
```

NgRx memoization mặc định dùng phép so sánh **strict equality** cho những argument được đưa vào projector: với object/array, đó là identity/reference chứ **không phải** tự động duyệt sâu từng field.

### 2.1. Bốn trường hợp thường gặp

| Trước | Sau | `===` | Memoization mặc định nhìn thấy |
| --- | --- | --- | --- |
| `5` | `5` | `true` | Input không đổi |
| `'angular'` | `'rxjs'` | `false` | Input đổi |
| Mảng `a` | Cùng mảng `a` | `true` | Input không đổi, kể cả nếu ai đó mutate sai |
| Mảng `a` | `[...a]` | `false` | Input đổi dù các phần tử giống nhau |

**Điểm nguy hiểm:** nếu một reducer mutate mảng trong chỗ rồi trả cùng reference, NgRx có thể bỏ qua phép tính khi đáng lẽ phải chạy. Đó là lý do **immutable update** liên quan trực tiếp đến tính đúng của selectors, không chỉ là sở thích phong cách code.

### 2.2. `===` và `Object.is` có điểm khác nhau

```ts
NaN === NaN;          // false
Object.is(NaN, NaN);  // true

0 === -0;             // true
Object.is(0, -0);     // false
```

Trong bài này, khi nói về equality mặc định của **NgRx selector arguments**, hãy nghĩ tới strict equality `===`. Khi đối chiếu với **Angular Signals**, equality mặc định thường dựa trên `Object.is`. Chúng giống nhau trong đa số trường hợp thực tế với reference object, nhưng không nên nói là **hoàn toàn cùng phép toán**.

### 2.3. Bất biến không phải cứ deep-clone toàn bộ

```ts
const previous = {
  session: { theme: 'light' },
  courses: { ids: ['C101', 'C202'] }
};

const next = {
  ...previous,
  session: { ...previous.session, theme: 'dark' }
};

previous !== next;                  // true
previous.session !== next.session;  // true
previous.courses === next.courses;  // true
```

Đây là **structural sharing**: nhánh được sửa có reference mới, nhánh không sửa vẫn cùng reference. Một reducer tốt vừa giữ tính bất biến vừa giữ cơ hội memoization.

## 3. Cấu tạo của `createSelector`

NgRx `createSelector` thường nhận một hoặc nhiều input selectors, rồi một **projector** ở cuối:

```ts
import { createSelector } from '@ngrx/store';

interface Course {
  readonly id: string;
  readonly title: string;
}

interface CoursesState {
  readonly items: readonly Course[];
  readonly selectedId: string | null;
}

interface AppState {
  readonly courses: CoursesState;
  readonly theme: string;
}

const selectCoursesState = (state: AppState) => state.courses;
const selectItems = createSelector(
  selectCoursesState,
  courses => courses.items
);

const selectSelectedId = createSelector(
  selectCoursesState,
  courses => courses.selectedId
);

export const selectSelectedCourse = createSelector(
  selectItems,
  selectSelectedId,
  (items, selectedId) => {
    if (selectedId === null) return null;
    return items.find(course => course.id === selectedId) ?? null;
  }
);
```

Ở đây:

- `selectCoursesState` chọn một nhánh.
- `selectItems` và `selectSelectedId` chọn hai argument.
- Projector của `selectSelectedCourse` chỉ phụ thuộc `items` và `selectedId`.
- Nếu hai arguments **giữ reference/giá trị như lần trước**, selector có thể tái dùng kết quả đã memoize.
- Nếu `theme` đổi, điều đó không tự làm `items`/`selectedId` đổi.

### 3.1. Giá trị tham chiếu của từng input

```text
AppState
  ├── courses
  │     ├── items ─────────┐
  │     └── selectedId ────┼──► projector → selected Course | null
  └── theme                │
                           │
theme không là input ──────┘
```

Vì `theme` không được truyền làm argument, một thay đổi ở `theme` không nhất thiết kích hoạt projector. Đây là khác biệt giữa selector **dẫn xuất từ state cần thiết** và selector cứ nhận cả root state.

### 3.2. Vì sao không đưa cả root state vào projector?

Phản ví dụ:

```ts
const selectSelectedCourseBad = createSelector(
  (state: AppState) => state,
  state =>
    state.courses.items.find(
      course => course.id === state.courses.selectedId
    ) ?? null
);
```

Input selector trả root state object. Với các reducer immutable, root reference thường đổi khi **bất kỳ slice nào** cập nhật. Projector sẽ có nhiều lần tính lại không cần thiết, mặc dù chỉ cần dữ liệu `courses.items/selectedId`.

Nên chọn input hẹp và rõ:

```ts
const selectSelectedCourseGood = createSelector(
  selectItems,
  selectSelectedId,
  (items, id) =>
    id === null
      ? null
      : items.find(course => course.id === id) ?? null
);
```

### 3.3. Có nhất thiết mọi input selector phải memoized?

Không. Một hàm chọn property thuần như:

```ts
const selectItemsDirect = (state: AppState) =>
  state.courses.items;
```

đã trả cùng reference nếu state giữ cùng mảng. `createSelector` bao ngoài vẫn memoize arguments của projector. Nhưng input selector **không nên tính array/object mới mỗi lần** nếu chỉ cần trích một nhánh; phần sau giải thích vì sao.

## 4. Memoization mặc định của NgRx: nhớ bộ arguments gần nhất

Với `createSelector` thông dụng, NgRx sử dụng cơ chế memoization theo những **giá trị input selectors truyền cho projector**. Cách hiểu thực hành là nó giữ **bộ arguments và kết quả gần nhất**, không tự xây cache vô hạn cho mọi bộ lọc từng gặp.

Giả sử selector:

```ts
interface FilterableCourse {
  readonly id: string;
  readonly level: 'basic' | 'advanced';
}

interface FilterState {
  readonly items: readonly FilterableCourse[];
  readonly level: 'all' | 'basic' | 'advanced';
}

const selectFilteredCourses = createSelector(
  (state: FilterState) => state.items,
  (state: FilterState) => state.level,
  (items, level) =>
    level === 'all'
      ? items
      : items.filter(course => course.level === level)
);
```

Một chuỗi argument có thể là:

```text
(itemsRef_A, "basic")    → tính lần 1
(itemsRef_A, "basic")    → dùng lại kết quả
(itemsRef_A, "advanced") → tính lần 2
(itemsRef_A, "basic")    → thường tính lần 3
```

Lần cuối có giá trị giống lần đầu, nhưng **khác bộ arguments vừa nhớ ngay trước đó**. Đừng nghĩ `createSelector` tự tạo một dictionary theo mọi bộ lọc đã từng chọn.

### 4.1. Memoization là tối ưu tính toán, không là nguồn sự thật

- Nó không lưu dữ liệu vào `localStorage` hoặc IndexedDB.
- Nó không tự có TTL.
- Nó không tự biết server đã cập nhật dữ liệu.
- Nó không ngăn HTTP request bị gửi trùng.
- Nó không phân biệt user/tenant nếu state và key không có thông tin đó.
- Nó không tự hủy HTTP khi input đổi.
- Nó không biến một reducer mutate sai thành đúng.

**Selector memoization khác server cache và khác RxJS `shareReplay`.** Một selector không thay thế repository/query cache khi ứng dụng cần dedup hoặc invalidation HTTP.

### 4.2. Ví dụ đếm lần tính

```ts
import { createSelector } from '@ngrx/store';

interface State {
  readonly items: readonly number[];
  readonly theme: string;
}

const selectNumbers = (state: State) => state.items;

let projectorCalls = 0;

const selectSum = createSelector(
  selectNumbers,
  items => {
    projectorCalls++;
    return items.reduce((sum, value) => sum + value, 0);
  }
);

const shared = [2, 3, 5];

const a: State = { items: shared, theme: 'light' };
const b: State = { items: shared, theme: 'dark' };

selectSum(a); // 10; projectorCalls = 1
selectSum(b); // 10; projectorCalls vẫn 1

const c: State = { items: [...shared], theme: 'dark' };

selectSum(c); // 10; projectorCalls = 2 vì array ref mới
```

Mặc dù kết quả `10` không đổi giữa `b` và `c`, projector vẫn chạy lại cho `c` vì argument là một **array mới**. Kết quả có thể được lọc trùng ở bề mặt consumer nếu so sánh giá trị cuối như `10 === 10`.

### 4.3. “Đã tính lại” khác “kết quả khác”

```text
Trước: itemsRef_A = [2,3,5]  → sum 10
Sau:   itemsRef_B = [2,3,5]  → sum 10
             ▲                   ▲
       input ref đổi        result bằng nhau
```

NgRx không bắt buộc phải tránh projector chạy ở đây; equality argument báo “khác”. Nhưng consumer đang đọc **number 10** có thể không nhận emission mới nếu kết quả cuối vẫn tương đương.

Đây là lý do phải đo **projector calls** và **emissions** riêng nếu đang tối ưu hiệu năng.

## 5. Ví dụ feature khóa học nhất quán từ action tới selector

Ta xây một feature `courses` với:

- Danh sách khóa học chuẩn hóa `ids/entities`.
- Bộ lọc theo cấp độ `all/basic/advanced`.
- ID khóa học đang chọn.
- Trạng thái `loading`.
- Các selector cho danh sách hiển thị, số khóa học và khóa học được chọn.

### 5.1. Model và initial state

```ts
// courses.models.ts

export type CourseLevel = 'basic' | 'advanced';
export type LevelFilter = 'all' | CourseLevel;

export interface Course {
  readonly id: string;
  readonly title: string;
  readonly level: CourseLevel;
  readonly priceVnd: number;
}

export interface CoursesState {
  readonly ids: readonly string[];
  readonly entities: Readonly<Record<string, Course>>;
  readonly selectedId: string | null;
  readonly levelFilter: LevelFilter;
  readonly loading: boolean;
}

export const initialCoursesState: CoursesState = {
  ids: [],
  entities: {},
  selectedId: null,
  levelFilter: 'all',
  loading: false
};
```

Ở đây `ids` chứa thứ tự danh sách, còn `entities` lưu thông tin theo ID. Nếu selected ID không có trong `entities`, selector sẽ trả `null`; reducer của ví dụ cũng bảo vệ không cho chọn ID lạ.

### 5.2. Actions có kiểu rõ

```ts
// courses.actions.ts

import {
  createActionGroup,
  props
} from '@ngrx/store';

import {
  Course,
  LevelFilter
} from './courses.models';

export const CoursesActions = createActionGroup({
  source: 'Courses',
  events: {
    'Courses Loaded': props<{ courses: readonly Course[] }>(),
    'Course Selected': props<{ id: string | null }>(),
    'Level Filter Changed': props<{ filter: LevelFilter }>(),
    'Loading Changed': props<{ loading: boolean }>(),
    'Course Updated': props<{ course: Course }>()
  }
});
```

Trong ứng dụng thật, action `coursesLoaded` cần xuất phát từ Effect/API với request identity nếu có nhiều query cùng lúc. Bài này tập trung **reference/memoization**, nên payload đã được coi là kết quả hợp lệ của một lượt tải được điều phối đúng.

### 5.3. Reducer immutable và giữ reference khi không đổi

```ts
// courses.reducer.ts

import {
  createFeature,
  createReducer,
  on
} from '@ngrx/store';

import { CoursesActions } from './courses.actions';
import {
  Course,
  initialCoursesState
} from './courses.models';

function toIndex(courses: readonly Course[]) {
  const ids = [...new Set(courses.map(course => course.id))];
  const entities = Object.fromEntries(
    courses.map(course =>
      [course.id, { ...course }] as const
    )
  ) as Record<string, Course>;

  return { ids, entities };
}

const reducer = createReducer(
  initialCoursesState,

  on(CoursesActions.coursesLoaded, (state, { courses }) => {
    const { ids, entities } = toIndex(courses);

    return {
      ...state,
      ids,
      entities,
      selectedId:
        state.selectedId !== null &&
        Object.prototype.hasOwnProperty.call(entities, state.selectedId)
          ? state.selectedId
          : null,
      loading: false
    };
  }),

  on(CoursesActions.courseSelected, (state, { id }) => {
    if (id === state.selectedId) return state;

    if (
      id !== null &&
      !Object.prototype.hasOwnProperty.call(state.entities, id)
    ) return state;

    return {
      ...state,
      selectedId: id
    };
  }),

  on(CoursesActions.levelFilterChanged, (state, { filter }) =>
    state.levelFilter === filter
      ? state
      : { ...state, levelFilter: filter }
  ),

  on(CoursesActions.loadingChanged, (state, { loading }) =>
    state.loading === loading
      ? state
      : { ...state, loading }
  ),

  on(CoursesActions.courseUpdated, (state, { course }) => {
    if (
      !Object.prototype.hasOwnProperty.call(
        state.entities,
        course.id
      )
    ) return state;

    const previous = state.entities[course.id];

    if (
      previous.title === course.title &&
      previous.level === course.level &&
      previous.priceVnd === course.priceVnd
    ) return state;

    return {
      ...state,
      entities: {
        ...state.entities,
        [course.id]: { ...course }
      }
    };
  })
);

export const coursesFeature = createFeature({
  name: 'courses',
  reducer
});
```

Các trường hợp đáng chú ý:

- `courseSelected` chỉ đổi `selectedId`; giữ nguyên reference `ids` và `entities`.
- `levelFilterChanged` chỉ đổi `levelFilter`; giữ nguyên danh sách gốc.
- `loadingChanged` chỉ đổi `loading`; các selector không phụ thuộc loading **không cần tính lại**.
- `courseUpdated` thay dictionary `entities` và entity được sửa, giữ `ids`; selector đếm từ `ids` không cần chạy lại.
- `coursesLoaded` tạo tập dữ liệu mới vì nội dung từ server có thể thay đổi. Nếu response giống nội dung cũ nhưng vẫn tạo array/dictionary mới, nhiều selector phụ thuộc chúng vẫn tính lại. Có thể tối ưu sâu hơn khi thực sự cần và có bảo đảm equality an toàn.

### 5.4. Không mutate những field readonly

```ts
// SAI — chỉ minh họa:
state.ids.push('C303');
state.entities['C101'].title = 'Tên mới';
state.ids.sort();
```

Ngoài việc bị TypeScript cảnh báo ở model readonly, những thao tác trên có thể phá **tính đúng** của memoization: projector đang giữ reference cũ không nhận biết nội dung bị mutate. Việc reducer tạo state mới theo đúng nhánh là nền tảng để selector làm việc đáng tin.

## 6. Selector của feature: chọn đầu vào hẹp

`createFeature` sinh các selector cho state fields, ví dụ:

```ts
coursesFeature.selectCoursesState
coursesFeature.selectIds
coursesFeature.selectEntities
coursesFeature.selectSelectedId
coursesFeature.selectLevelFilter
coursesFeature.selectLoading
```

Chúng ta định nghĩa các selector dẫn xuất:

```ts
// courses.selectors.ts

import { createSelector } from '@ngrx/store';

import {
  Course,
  LevelFilter
} from './courses.models';

import { coursesFeature } from './courses.reducer';

export const selectAllCourses = createSelector(
  coursesFeature.selectIds,
  coursesFeature.selectEntities,
  (ids, entities): readonly Course[] =>
    ids
      .map(id => entities[id])
      .filter((course): course is Course =>
        course !== undefined
      )
);

export const selectVisibleCourses = createSelector(
  selectAllCourses,
  coursesFeature.selectLevelFilter,
  (courses, filter: LevelFilter): readonly Course[] =>
    filter === 'all'
      ? courses
      : courses.filter(course => course.level === filter)
);

export const selectCourseCount = createSelector(
  coursesFeature.selectIds,
  ids => ids.length
);

export const selectSelectedCourse = createSelector(
  coursesFeature.selectEntities,
  coursesFeature.selectSelectedId,
  (entities, id): Course | null =>
    id === null ? null : entities[id] ?? null
);

export const selectVisibleCount = createSelector(
  selectVisibleCourses,
  courses => courses.length
);
```

**Chỉ những input thật sự cần thiết** được truyền cho từng projector.

- `selectCourseCount` chỉ phụ thuộc `ids`, không phụ thuộc `levelFilter` hay `loading`.
- `selectSelectedCourse` chỉ phụ thuộc `entities` và `selectedId`; đổi `levelFilter` không bắt nó tìm lại.
- `selectVisibleCourses` phụ thuộc dữ liệu đã chọn và filter; đổi filter cần tính lại.
- `selectVisibleCount` phụ thuộc array kết quả của `selectVisibleCourses`. Nếu projector trước tạo array mới, selector này thấy input reference mới, dù số lượng có thể không đổi.

### 6.1. Phối hợp selector để tái sử dụng phép dẫn xuất

```text
ids + entities
      │
      ▼
selectAllCourses ─────────┐
                         ▼
levelFilter ─────► selectVisibleCourses
                         │
                         ▼
                 selectVisibleCount

ids ────────────► selectCourseCount

entities + selectedId ───► selectSelectedCourse
```

Một chuỗi selector như trên giúp tránh lặp phép dựng array từ `ids/entities` ở nhiều nơi. Nếu các input giữ reference, kết quả trung gian cũng được tái sử dụng.

**Lưu ý hiệu năng:** khi `CourseUpdated` thay một entity, toàn bộ `entities` có reference mới, `selectAllCourses` sẽ dựng lại array. Ngay cả khi update thuộc một khóa học không được lọc hiện tại, danh sách dẫn xuất vẫn có thể tính lại. Với danh sách rất lớn, có thể thiết kế selector hẹp hơn theo ID hoặc dùng các chiến lược chuẩn hóa/virtualization; không cần tối ưu sớm khi chưa đo.

### 6.2. Ví dụ reference khi chỉ đổi selection

```ts
const before = {
  ...initialCoursesState,
  ids: ['C101'],
  entities: {
    C101: {
      id: 'C101',
      title: 'Angular Signals',
      level: 'basic' as const,
      priceVnd: 250_000
    }
  }
};

const after = coursesFeature.reducer(
  before,
  CoursesActions.courseSelected({ id: 'C101' })
);

before !== after;                 // true
before.ids === after.ids;         // true
before.entities === after.entities; // true
before.selectedId === after.selectedId; // false
```

Vì `ids` giữ cùng reference, `selectCourseCount` không phải tính lại. Vì `entities` giữ nguyên nhưng `selectedId` đổi, `selectSelectedCourse` phải tính lại — đúng với phụ thuộc thực tế.

### 6.3. Vì sao selector tính tổng tiền không cần giá trị lưu riêng?

```ts
export const selectTotalPriceVnd = createSelector(
  selectVisibleCourses,
  courses =>
    courses.reduce(
      (sum, course) => sum + course.priceVnd,
      0
    )
);
```

Nếu tổng tiền chỉ là hàm của danh sách hiển thị, không cần field `totalPriceVnd` trong reducer rồi cập nhật thủ công sau mỗi action. Selector giúp giữ **một nguồn sự thật** và tính lại khi input thật sự thay đổi.

Với giá/giỏ hàng dùng trong thanh toán, backend vẫn phải kiểm tra tổng cuối. Selector chỉ là phép dẫn xuất phía client, không thay server authority.

## 7. Ma trận: action nào làm selector nào phải tính lại?

Giả định các selector đã được gọi ít nhất một lần để tạo cache trước khi dispatch action, và reducer theo mục 5. “Tính lại” ở đây chỉ việc **projector** chạy lại theo arguments, không phải việc Store/Angular có đánh giá hàm selector ở tầng ngoài.

| Action | Tham chiếu thay đổi | `selectCourseCount` | `selectSelectedCourse` | `selectVisibleCourses` |
| --- | --- | --- | --- | --- |
| `loadingChanged(true)` | `loading` primitive, root feature mới | Không | Không | Không |
| `courseSelected('C101')` | `selectedId` primitive | Không | **Có** | Không |
| `levelFilterChanged('advanced')` | `levelFilter` primitive | Không | Không | **Có** |
| `courseUpdated(C101)` với nội dung mới | `entities` object mới | Không | **Có** | **Có** |
| `coursesLoaded([...])` | `ids` và `entities` mới | **Có** | **Có** | **Có** |
| `courseSelected('C101')` khi đã chọn C101 | `return state` | Không | Không | Không |
| Thay đổi `session.theme` ở root | Chỉ nhánh session mới | Không | Không | Không |

Ở hàng `courseUpdated`, projector `selectSelectedCourse` có thể chạy lại **dù đang chọn một khóa học khác**, vì input selector của nó trả cả dictionary `entities` có reference mới. Nếu điều đó trở thành điểm nghẽn thực tế, ta có thể tạo selector phụ thuộc vào **entity theo ID** thay vì toàn dictionary khi kiến trúc cho phép.

### 7.1. Không suy ra projector chạy chỉ từ tên action

NgRx không biết “action CourseUpdated thì chỉ selector Courses chạy” như một quy tắc dựa vào tên. Nó quan sát **state values/references** do reducer tạo. Một action name có thể bị reducer xử lý sai, mutate hoặc thay toàn bộ tree; khi đó behavior memoization cũng khác.

### 7.2. Update một nhánh không liên quan

```ts
interface RootState {
  readonly courses: CoursesState;
  readonly session: {
    readonly theme: 'light' | 'dark';
  };
}

const before: RootState = {
  courses: initialCoursesState,
  session: { theme: 'light' }
};

const after: RootState = {
  ...before,
  session: { theme: 'dark' }
};

before.courses === after.courses; // true
```

Đây là state transition hợp lý: selectors có input chỉ thuộc `courses` có thể dùng cache cũ. Nếu bạn vô tình deep-clone `courses` trong mọi action session, selector sẽ mất những cơ hội tối ưu đó.

## 8. Anti-pattern: input selector tạo giá trị mới mỗi lần

Một selector đơn giản có thể làm memoization mất hiệu quả nếu input luôn cấp reference mới.

### 8.1. `map/filter` ngay trong input selector

```ts
// SAI VỀ HIỆU NĂNG: input luôn trả array mới khi được gọi.
const selectTitlesBad = (state: AppState) =>
  state.courses.items.map(course => course.title);

const selectJoinedBad = createSelector(
  selectTitlesBad,
  titles => titles.join(', ')
);
```

`selectTitlesBad` chạy `map` mỗi lần được gọi. Dù `state.courses.items` không đổi, nó vẫn trả **array mới**. Vì vậy memoization của `selectJoinedBad` nhìn thấy argument khác, projector có thể phải chạy lại.

Đưa phép tính mảng vào projector:

```ts
const selectItemsStable = (state: AppState) =>
  state.courses.items;

const selectJoinedGood = createSelector(
  selectItemsStable,
  items => items.map(course => course.title).join(', ')
);
```

Khi `items` giữ cùng reference, `selectJoinedGood` tái sử dụng chuỗi kết quả, không phải `map`/`join`.

### 8.2. Spread object trong input selector

```ts
// SAI:
const selectCoursesSnapshotBad = (state: AppState) => ({
  ...state.courses
});

// TỐT HƠN:
const selectCoursesSlice = (state: AppState) =>
  state.courses;
```

Trong ví dụ này, `AppState` được hiểu là state có field `filters` ở feature; nếu model tại mục 5 không có field đó, hãy thêm `filters` trước khi dùng. Đoạn code nhằm minh họa **sự khác biệt identity**, không yêu cầu sửa model của ví dụ chính.

`selectCoursesSnapshotBad` tạo một object mới mỗi lần, khiến selector bên ngoài nhìn thấy input reference khác. Nếu cần tạo view model hoặc chuẩn hóa bộ lọc, đặt phép tính đó vào **projector memoized** hoặc vào reducer/command tại ranh giới cập nhật, tùy ý nghĩa.

### 8.3. Tạo một array mới chỉ để “an toàn”

```ts
// Dẫn xuất bị mất identity khi input được gọi:
const selectItemsCloned = (state: AppState) => [
  ...state.courses.items
];
```

Không nên dùng clone trong mọi input selector chỉ để phòng mutation từ consumer. Đúng hơn là:

- State có kiểu `readonly`.
- Reducer luôn cập nhật bất biến.
- Consumer không mutate object được chọn.
- Khi cần một bản editable draft, tạo bản sao **theo một lệnh rõ ràng**, không phải mọi lúc selector chạy.

### 8.4. Projector có side effect

```ts
// SAI: projector không thuần.
const selectCountBad = createSelector(
  selectItems,
  items => {
    analytics.track('countCalculated');
    return items.length;
  }
);
```

Một projector memoized có thể chạy **ít hơn số lần gọi selector**, vì vậy side effect có thể chạy không đều và phụ thuộc reference. Analytics, HTTP và logging thuộc Effect/service hoặc luồng tương tác có owner rõ, không nằm trong selector.

## 9. Kết quả memoized và emission không phải một khái niệm

Một selector có thể **tính lại** nhưng trả **cùng giá trị primitive**.

```ts
const selectCount = createSelector(
  selectItems,
  items => items.length
);
```

Hai state:

```text
State 1: itemsRef_A = [C101,C202] → count 2
State 2: itemsRef_B = [C101,C202] → count 2
```

Argument `items` đổi reference, nên projector có thể chạy lại. Nhưng kết quả `2` vẫn bằng `2`.

Với `store.select(selectCount)`, cơ chế chọn/phát giá trị của NgRx thường **lọc giá trị trùng theo equality mặc định**. Như vậy một lần projector chạy lại **không buộc** Observable phát thêm `2` tới subscriber.

### 9.1. Với object/array kết quả được tạo lại

```ts
const selectSummary = createSelector(
  selectItems,
  items => ({
    count: items.length,
    titles: items.map(item => item.title)
  })
);
```

Nếu `items` nhận reference mới nhưng nội dung như cũ:

- Projector chạy lại.
- Object kết quả mới có reference khác.
- Bề mặt đọc mặc định có thể xem đó là giá trị khác và phát tới consumer.
- Dù `count/titles` bằng về nội dung, equality mặc định **không duyệt sâu**.

Không nên sửa bằng deep compare trên **mọi** selector. Thay vào đó xem nguyên nhân: reducer có clone không cần thiết không? Selector input có đủ hẹp không? Có thể giữ các kết quả primitive riêng để consumer chỉ đọc phần cần thiết không?

### 9.2. So sánh ba tầng với một ví dụ

| Điều kiện | Projector chạy? | `store.select` có thể phát? | Có bắt buộc DOM render đổi? |
| --- | --- | --- | --- |
| Input selectors giữ giá trị/reference | Không cần | Thường không có giá trị mới | Không |
| Input reference đổi, output number bằng cũ | Có | Thường bị lọc trùng | Không bắt buộc |
| Input reference đổi, output array reference mới | Có | Thường phát array mới | Không bắt buộc DOM phải đổi từng node |
| Input đổi, projector trả cùng reference output | Có | Có thể không phát | Không bắt buộc |
| Một event UI khác gây change detection | Không liên quan trực tiếp | Không nhất thiết | Angular có thể kiểm tra view |

Bảng mô tả **cơ chế thông dụng**, không cam kết số lần Angular chạy change detection tuyệt đối: OnPush, Signals, zone scheduling, template structure và các event khác đều ảnh hưởng hoạt động view.

### 9.3. Vì sao `@for (...; track id)` vẫn quan trọng?

Ngay cả khi selector trả array reference mới, Angular có thể tái sử dụng DOM node theo track key:

```html
@for (course of courses(); track course.id) {
  <app-course-card [course]="course" />
}
```

`track course.id` giúp Angular nhận diện từng item trong danh sách, đặc biệt khi thứ tự hoặc array reference đổi. Nó **không** làm selector memoize tốt hơn; đây là tối ưu **rendering** ở một tầng khác.

## 10. `Store.selectSignal` và Observable `store.select`

NgRx Store cung cấp hai bề mặt đọc phổ biến:

```ts
import { Component, inject } from '@angular/core';
import { AsyncPipe } from '@angular/common';
import { Store } from '@ngrx/store';

@Component({
  selector: 'app-course-count',
  standalone: true,
  imports: [AsyncPipe],
  template: `
    <p>Đếm qua Signal: {{ count() }}</p>
    <p>Đếm qua Observable: {{ count$ | async }}</p>
  `
})
export class CourseCountComponent {
  private readonly store = inject(Store);

  readonly count = this.store.selectSignal(selectCourseCount);
  readonly count$ = this.store.select(selectCourseCount);
}
```

Trong một component thật, thường chỉ cần **một** cách cho cùng dữ liệu; ví dụ hiển thị cả hai để so sánh.

- `Store.selectSignal(selector)` trả Signal để đọc `count()`.
- `Store.select(selector)` trả Observable, thường dùng với `AsyncPipe`.
- Cả hai dựa trên selector và Store, không phải hai nguồn state có quyền ghi.
- Không cần `effect(() => localCount.set(count()))` để copy một selector đã có vào WritableSignal.

### 10.1. `selectSignal` không thay đổi memoization của `createSelector`

Các input selectors/projector vẫn hoạt động theo cơ chế memoization của NgRx. Đọc qua Signal không biến một selector được tạo mới mỗi lần thành selector có cache ổn định.

Đồng thời, Angular Signals có cơ chế **equality/change propagation** riêng. Không nên khẳng định `selectSignal`, `computed`, `store.select` và projector đều dùng y hệt một bước so sánh. Khi phân tích performance, hãy tách:

1. Số lần state/action thay đổi.
2. Số lần projector chạy.
3. Số giá trị khác nhau mà consumer quan sát.
4. Công việc render thực tế.

### 10.2. Không tạo selector trong getter/template

```ts
// KHÔNG NÊN:
get courses() {
  return this.store.selectSignal(
    createSelector(
      coursesFeature.selectEntities,
      entities => Object.values(entities)
    )
  );
}
```

Mỗi lần getter chạy, một `createSelector` mới có cache mới; còn việc tạo Signal trong getter có thể tạo các đối tượng phụ thuộc/logic không ổn định và chi phí không cần thiết.

Thay bằng field khởi tạo **một lần**:

```ts
readonly courses = this.store.selectSignal(selectAllCourses);
```

### 10.3. Không tự subscribe chỉ để giữ một bản sao

```ts
// Anti-pattern nếu count chỉ là dữ liệu được dẫn xuất:
private readonly _count = signal(0);

constructor() {
  this.store.select(selectCourseCount)
    .subscribe(value => this._count.set(value));
}
```

Ngoài nguy cơ quên teardown, `_count` trở thành nguồn WritableSignal thứ hai phải được đồng bộ. Dùng trực tiếp `store.selectSignal(selectCourseCount)` hoặc `AsyncPipe`.

Nếu ứng dụng cần tính toán cục bộ dựa trên Store và local Signal, dùng `computed` từ các đầu vào phù hợp.

## 11. So sánh NgRx selector memoization với Angular `computed`

Angular `computed` cũng memoize giá trị dẫn xuất, nhưng dependency model khác.

### 11.1. NgRx: dependencies khai báo bằng input selectors

```ts
const selectFiltered = createSelector(
  selectItems,
  selectLevel,
  (items, level) =>
    items.filter(item =>
      level === 'all' || item.level === level
    )
);
```

Projector nhận arguments từ các input selectors. NgRx so sánh **arguments** để quyết định có tính lại hay không.

### 11.2. Angular: dependencies được theo dõi khi Signal được đọc

```ts
import { computed, signal } from '@angular/core';

const items = signal<readonly Course[]>([]);
const level = signal<LevelFilter>('all');

const visible = computed(() =>
  items().filter(course =>
    level() === 'all' || course.level === level()
  )
);
```

Angular `computed` theo dõi các Signal thực sự được đọc trong lúc tính. Nếu `items`/`level` không đổi theo equality policy, nó có thể tái sử dụng giá trị đã tính. Dependency có thể **động**, theo những nhánh điều kiện đã đọc ở lần tính gần nhất.

### 11.3. Ngữ nghĩa equality

| Cơ chế | Cơ sở quan trọng |
| --- | --- |
| NgRx `createSelector` | Input argument equality, mặc định thường là `===` |
| Angular writable/computed Signals | Equality mặc định dựa trên `Object.is`; có thể cấu hình trong những API phù hợp |
| RxJS `distinctUntilChanged` | Mặc định dùng `===`; có thể truyền comparator |
| Template Angular | Có change detection và DOM diffing riêng |

Với array/object, cả `===` và `Object.is` đều dựa vào reference identity. Nhưng Angular computed còn có cơ chế **dynamic dependency** và lifecycle khác với NgRx selector; không đồng nhất hai thứ chỉ vì đều “memoize”.

### 11.4. `computed` không biến HTTP thành phép tính thuần

```ts
// Không nên gọi HTTP hoặc subscribe trong computed:
const bad = computed(() => {
  const id = selectedId();
  http.get('/api/courses/' + id).subscribe();
  return id;
});
```

`computed` và selector nên dùng cho **dữ liệu dẫn xuất đồng bộ**. HTTP thuộc Effect, RxJS pipeline, resource/query layer hoặc service có chủ sở hữu rõ, không lẫn vào phép tính thuần.

## 12. So sánh với RxJS `distinctUntilChanged`

NgRx selector memoization trả lời: **có phải chạy projector không?**

RxJS `distinctUntilChanged` trả lời: **có nên cho emission mới đi tiếp không?**

```ts
import { distinctUntilChanged, map } from 'rxjs';

const count$ = store.select(coursesFeature.selectIds).pipe(
  map(ids => ids.length),
  distinctUntilChanged()
);
```

Nếu `ids` đổi reference nhưng độ dài không đổi, `map` vẫn tính `length` khi nguồn phát, còn `distinctUntilChanged()` có thể chặn emission trùng `2`.

Trong NgRx:

```ts
const selectCount = createSelector(
  coursesFeature.selectIds,
  ids => ids.length
);
const count$ = store.select(selectCount);
```

`createSelector` có thể **không chạy projector** nếu `ids` cùng reference. Khi input khác mà kết quả count vẫn bằng, tầng lựa chọn/phát giá trị có thể không chuyển giá trị lặp đến subscriber.

### 12.1. Comparator tùy biến cho Observable

```ts
interface Summary {
  readonly count: number;
  readonly totalVnd: number;
}

// Các selector count/totalVnd đã định nghĩa ở phần trước.
const selectPaymentSummary = createSelector(
  selectCourseCount,
  selectTotalPriceVnd,
  (count, totalVnd): Summary => ({ count, totalVnd })
);

const summary$ = store.select(selectPaymentSummary).pipe(
  distinctUntilChanged(
    (a: Summary, b: Summary) =>
      a.count === b.count && a.totalVnd === b.totalVnd
  )
);
```

Ví dụ này chỉ áp dụng nếu consumer **chỉ quan tâm đúng hai field** `count/totalVnd`. Nếu có field `warning` khác mà comparator bỏ qua, consumer có thể **không nhận thay đổi quan trọng**.

So sánh sâu có chi phí; không tùy tiện thêm `JSON.stringify(a) === JSON.stringify(b)` cho mọi emission, nhất là object lớn hoặc có những kiểu dữ liệu phức tạp.

### 12.2. `shareReplay` không phải selector memoization

`shareReplay` có thể chia sẻ subscription và replay emission của Observable trong những cấu hình nhất định. NgRx selector memoization chỉ **lưu kết quả một phép tính dẫn xuất**; nó không tự share/hủy HTTP, không gộp request ở server.

Ví dụ:

```ts
// Cùng một object Observable được chia sẻ nếu
// các consumer dùng chung instance "shared$".
const shared$ = http.get<Course[]>('/api/courses').pipe(
  shareReplay({ bufferSize: 1, refCount: true })
);
```

Ở đây `shareReplay` thuộc một **luồng RxJS**. Để cache dữ liệu server theo ID/filter, cần thêm query key, invalidation, lifecycle, retry và chính sách bảo mật/identity. Đừng sử dụng selector chỉ vì muốn “cache HTTP”.

## 13. Selector factory cho tham số ID

Một màn hình detail cần tìm khóa học theo ID đang được route chọn. Bạn có thể tạo **selector factory**, mỗi instance selector đóng trên một ID cụ thể.

```ts
// courses.selectors.ts

export const selectCourseById = (id: string) =>
  createSelector(
    coursesFeature.selectEntities,
    entities => entities[id] ?? null
  );
```

### 13.1. Selector factory là khác biệt giữa function và selector instance

```ts
const selectC101 = selectCourseById('C101');
const againC101 = selectCourseById('C101');

selectC101 !== againC101; // true: hai instance selector mới
```

Mỗi lần gọi factory tạo một selector có **memoization state riêng**. Truyền cùng chuỗi `'C101'` **không tự bảo đảm hai lần gọi factory chia sẻ cache**.

Tạo một instance selector ổn định và dùng lại trong phạm vi consumer phù hợp:

```ts
const selectC101 = selectCourseById('C101');

// Có thể dùng cùng instance cho nhiều lần select trong scope.
const course$ = store.select(selectC101);
```

### 13.2. Tại sao không gọi factory trong template?

```ts
// Anti-pattern:
get course() {
  return this.store.selectSignal(
    selectCourseById(this.id)
  );
}
```

Nếu getter chạy nhiều lần, nó tạo selector mới liên tục. Cache cũ không được tận dụng; bề mặt Signal cũng bị tạo mới trong logic thường được gọi lại.

### 13.3. ID động từ Router

Với route `/courses/:id`, có thể dùng `ActivatedRoute.paramMap` kết hợp `store.select` để chuyển sang selector của ID mới:

```ts
import { AsyncPipe } from '@angular/common';
import { Component, inject } from '@angular/core';
import { ActivatedRoute } from '@angular/router';
import { Store } from '@ngrx/store';
import {
  distinctUntilChanged,
  map,
  of,
  switchMap
} from 'rxjs';

@Component({
  selector: 'app-course-detail',
  standalone: true,
  imports: [AsyncPipe],
  template: `
    @if (course$ | async; as course) {
      <h2>{{ course.title }}</h2>
      <p>Giá tham khảo: {{ course.priceVnd }} VND</p>
    } @else {
      <p>Chưa có dữ liệu khóa học tương ứng.</p>
    }
  `
})
export class CourseDetailComponent {
  private readonly route = inject(ActivatedRoute);
  private readonly store = inject(Store);

  readonly course$ = this.route.paramMap.pipe(
    map(params => params.get('id')),
    distinctUntilChanged(),
    switchMap(id =>
      id === null
        ? of(null)
        : this.store.select(selectCourseById(id))
    )
  );
}
```

Tại mỗi ID mới, factory tạo một selector phục vụ nhánh hiện tại. `switchMap` unsubscribe **subscription tới Store selector của ID cũ**, không phải hủy HTTP; ví dụ này **không tải dữ liệu từ server**. Khi route mở trực tiếp mà entity chưa có trong Store, cần một luồng tải chi tiết riêng (Effect/query cache/resource), không nhầm “selector trả null” là dữ liệu chắc chắn không tồn tại trên server.

### 13.4. Có cần cache mọi selector instance theo ID?

Không mặc định. Nếu tạo selector factory chỉ khi người dùng vào một detail và sau khi rời route không còn consumer, một instance selector theo lần truy cập thường đủ.

Nếu hàng nghìn card liên tục dựng selector theo ID, hoặc một ứng dụng cần tái sử dụng các instance xuyên nhiều consumer, có thể quản lý selector cache theo ID **có giới hạn/eviction và owner**. Nhưng đó là một cache object selector, khác với HTTP cache; nếu giữ mãi trong `Map` toàn cục có thể tăng bộ nhớ không giới hạn.

### 13.5. Một dictionary lớn có thể làm nhiều selector by-ID chạy lại

Factory ở trên dùng input là **toàn bộ `entities` dictionary**. Khi một entity khác được sửa, dictionary reference thay đổi; projector của selector `selectCourseById('C101')` có thể chạy lại, dù object C101 không đổi.

Một cách chọn đầu vào hẹp hơn:

```ts
export const selectCourseByIdNarrow = (id: string) =>
  createSelector(
    (state: { courses: CoursesState }) =>
      state.courses.entities[id] ?? null,
    course => course
  );
```

Với reducer immutable, nếu entity C101 giữ reference khi C202 được sửa, input selector ở trên có thể trả cùng reference, projector không phải chạy lại. **Đổi lại**, kiểu selector phụ thuộc trực tiếp hình dạng root state và vẫn cần chú ý reuse/factory lifecycle.

Trong dự án có `createFeature`/entity selectors cụ thể, hãy chọn cách tổ chức dễ bảo trì. Đo hiệu năng trước khi nhân thêm lớp factory tối ưu.

## 14. Selector và @ngrx/entity

`@ngrx/entity` cung cấp `EntityState<T>` và adapter giúp tổ chức dữ liệu theo ID, cập nhật immutable, tạo những selector cơ bản như `selectIds`, `selectEntities`, `selectAll`, `selectTotal`.

Ví dụ minh họa:

```ts
import {
  createEntityAdapter,
  EntityState
} from '@ngrx/entity';

interface CourseEntity {
  readonly id: string;
  readonly title: string;
}

interface CoursesEntitiesState
  extends EntityState<CourseEntity> {
  readonly selectedId: string | null;
}

const adapter = createEntityAdapter<CourseEntity>();

const initialState = adapter.getInitialState({
  selectedId: null
});

const entitySelectors = adapter.getSelectors();

const selectAllCourses = entitySelectors.selectAll;
const selectTotalCourses = entitySelectors.selectTotal;
```

Đoạn ví dụ này tạo selector adapter để dùng với **entity state trực tiếp** theo kiểu thường gặp. Nếu dữ liệu nằm trong feature root, dùng cách cấp selector đầu vào cho adapter tương ứng để định tuyến đến đúng nhánh.

`@ngrx/entity` không thay yêu cầu giữ reducer thuần hoặc xác định mutation hợp lệ. Nó giúp giảm code cập nhật entity và bảo toàn reference theo các helper của adapter, nhưng selector của adapter vẫn dựa trên state input/equality.

**Quan trọng:** chuẩn hóa entity không đồng nghĩa cache HTTP tự có TTL/invalidation. Nếu server cập nhật dữ liệu, app vẫn cần action/Effect/resource/query layer để làm mới.

## 15. Kiểm thử memoization: đếm số lần projector

Mục này dùng **unit test thuần**, không cần Angular TestBed, HTTP hoặc thời gian chờ. Mỗi test tạo selector mới để bộ nhớ memoization không bị ảnh hưởng bởi test khác. Những đoạn `it(...)` ở các mục 15.2–15.4 được đặt trong **cùng `describe`** và dùng kiểu `TestState` đã khai báo ở mục 15.1 khi ghép thành file test.

### 15.1. Cùng argument: projector chạy một lần

```ts
import { createSelector } from '@ngrx/store';

interface TestState {
  readonly items: readonly number[];
  readonly theme: 'light' | 'dark';
}

describe('selector memoization', () => {
  it('không tính lại khi input giữ cùng reference', () => {
    let calls = 0;

    const selectItems = (state: TestState) => state.items;

    const selectSum = createSelector(
      selectItems,
      items => {
        calls++;
        return items.reduce((sum, n) => sum + n, 0);
      }
    );

    const items = [100, 200];

    const before: TestState = {
      items,
      theme: 'light'
    };

    const after: TestState = {
      items,
      theme: 'dark'
    };

    expect(selectSum(before)).toBe(300);
    expect(selectSum(after)).toBe(300);
    expect(calls).toBe(1);
  });
});
```

Lần thứ hai root state là object khác, nhưng `selectItems` trả cùng mảng, nên projector không chạy lại.

### 15.2. Mảng mới với nội dung bằng nhau: projector chạy lại

```ts
it('tính lại khi array reference thay đổi', () => {
  let calls = 0;

  const selector = createSelector(
    (state: TestState) => state.items,
    items => {
      calls++;
      return items.reduce((sum, n) => sum + n, 0);
    }
  );

  const before: TestState = {
    items: [100, 200],
    theme: 'light'
  };

  const after: TestState = {
    ...before,
    items: [...before.items]
  };

  expect(selector(before)).toBe(300);
  expect(selector(after)).toBe(300);

  // Kết quả bằng nhau nhưng arguments khác reference.
  expect(calls).toBe(2);
});
```

### 15.3. Input selector tạo mảng mới: cache không có lợi

```ts
it('anti-pattern input map tạo reference mới mỗi lần', () => {
  let calls = 0;

  const selector = createSelector(
    (state: TestState) => state.items.map(x => x),
    items => {
      calls++;
      return items.length;
    }
  );

  const state: TestState = {
    items: [1, 2],
    theme: 'light'
  };

  expect(selector(state)).toBe(2);
  expect(selector(state)).toBe(2);

  // Input selector tự tạo array mới, dù state y nguyên.
  expect(calls).toBe(2);
});
```

**Lưu ý:** selector ngoài có thể là memoized object, nhưng input selector trực tiếp bị gọi mỗi lần và trả array mới. Cần đưa `map` vào projector, dùng input là reference ổn định.

### 15.4. Khác input nhưng output cùng primitive

```ts
it('projector tính lại nhưng kết quả primitive không đổi', () => {
  let calls = 0;

  const selector = createSelector(
    (state: TestState) => state.items,
    items => {
      calls++;
      return items.length;
    }
  );

  const before: TestState = {
    items: [10, 20],
    theme: 'light'
  };

  const after: TestState = {
    items: [30, 40],
    theme: 'light'
  };

  const first = selector(before);
  const second = selector(after);

  expect(calls).toBe(2);
  expect(first).toBe(second);
  expect(first).toBe(2);
});
```

Test này **không** chứng minh Store Observable đã phát hai lần hay một lần, vì nó chỉ gọi selector function. Muốn test emission, dùng `store.select(selector)` và subscription trong một TestBed riêng.

## 16. Kiểm thử output reference và structural sharing

### 16.1. Cùng arguments trả cùng reference kết quả

```ts
it('giữ cùng result reference nếu input không đổi', () => {
  const selectSorted = createSelector(
    (state: TestState) => state.items,
    items => [...items].sort((a, b) => a - b)
  );

  const shared = [3, 1, 2];
  const a: TestState = { items: shared, theme: 'light' };
  const b: TestState = { items: shared, theme: 'dark' };

  const first = selectSorted(a);
  const second = selectSorted(b);

  expect(first).toBe(second);
  expect(first).toEqual([1, 2, 3]);

  // Input không bị sort trực tiếp.
  expect(shared).toEqual([3, 1, 2]);
});
```

Cần lưu ý `sort` mutate array **được tạo trong projector** (bản sao), không mutate input `items` của Store. Đó là phép biến đổi thuần đối với dữ liệu đầu vào.

### 16.2. Input mới có thể tạo result array mới dù nội dung giống

```ts
it('kết quả array mới khi input reference mới', () => {
  const selectSorted = createSelector(
    (state: TestState) => state.items,
    items => [...items].sort((a, b) => a - b)
  );

  const a: TestState = {
    items: [3, 1, 2],
    theme: 'light'
  };

  const b: TestState = {
    ...a,
    items: [...a.items]
  };

  const first = selectSorted(a);
  const second = selectSorted(b);

  expect(first).toEqual(second);
  expect(first).not.toBe(second);
});
```

Không nên mặc định sửa vấn đề này bằng deep equality. Trong ví dụ, nếu reducer clone array ở mỗi action không liên quan, **sửa reducer** thường là giải pháp đầu tiên đúng hơn.

### 16.3. NgRx reducer trả cùng state khi action no-op

```ts
it('reducer no-op giữ reference', () => {
  const state: CoursesState = {
    ...initialCoursesState,
    ids: ['C101'],
    entities: {
      C101: {
        id: 'C101',
        title: 'Signals',
        level: 'basic',
        priceVnd: 250_000
      }
    },
    selectedId: 'C101'
  };

  const after = coursesFeature.reducer(
    state,
    CoursesActions.courseSelected({ id: 'C101' })
  );

  expect(after).toBe(state);
  expect(after.ids).toBe(state.ids);
  expect(after.entities).toBe(state.entities);
});
```

Bài test này kiểm tra hợp đồng reducer **không tạo state mới** khi selection đã bằng giá trị yêu cầu. Nó giúp tránh các phép tính lại vô ích ở tầng selector và change propagation.

## 17. Kiểm thử Store emission độc lập projector

Muốn biết **người subscribe có nhận emission mới hay không**, phải kiểm tra bề mặt Store, không chỉ gọi `selectCount.projector(...)`.

### 17.1. Tạo TestBed có Store và reducer nhỏ

```ts
import { TestBed } from '@angular/core/testing';
import {
  createAction,
  createReducer,
  createSelector,
  on,
  provideStore,
  props,
  Store
} from '@ngrx/store';

interface CountState {
  readonly items: readonly string[];
}

const itemsReplaced = createAction(
  '[Test] Items Replaced',
  props<{ items: readonly string[] }>()
);

const countReducer = createReducer(
  { items: ['A', 'B'] } as CountState,
  on(itemsReplaced, (state, { items }) => ({
    ...state,
    items
  }))
);

interface TestRoot {
  readonly sample: CountState;
}

const selectCount = createSelector(
  (root: TestRoot) => root.sample.items,
  items => items.length
);

describe('NgRx Store emission', () => {
  beforeEach(() => {
    TestBed.configureTestingModule({
      providers: [
        provideStore({
          sample: countReducer
        })
      ]
    });
  });

  it('không phát lại count bằng nhau theo equality mặc định', () => {
    const store = TestBed.inject(Store<TestRoot>);
    const received: number[] = [];

    const subscription = store.select(selectCount)
      .subscribe(count => received.push(count));

    expect(received).toEqual([2]);

    store.dispatch(itemsReplaced({ items: ['X', 'Y'] }));

    // Reducer tạo array mới; projector có thể tính lại.
    // Count vẫn 2, consumer không cần nhận một emission trùng.
    expect(received).toEqual([2]);

    store.dispatch(itemsReplaced({ items: ['X'] }));
    expect(received).toEqual([2, 1]);

    subscription.unsubscribe();
  });
});
```

Với Store trong cấu hình thông thường, reducers/selectors được xử lý đồng bộ với `dispatch`; nếu dự án tùy chỉnh scheduler/thiết lập NgRx, cần đồng bộ test theo framework. Test dùng `subscribe` chủ động và `unsubscribe` để không tạo listener tồn đọng giữa ca.

### 17.2. Vì sao không kiểm tra “DOM render đúng một lần”?

Một giá trị primitive không đổi có thể không phát lại qua `store.select`, nhưng Angular vẫn có thể chạy change detection vì một event khác hoặc thao tác của component. Test selector/performance nên tập trung **sự kiện có thể quan sát** mà nó kiểm soát, thay vì suy ra một con số DOM-render tuyệt đối từ `createSelector`.

### 17.3. Dùng `selectSignal` cũng cần một nguồn ổn định

```ts
const count = store.selectSignal(selectCount);
```

`count()` đọc giá trị hiện tại. Đừng nhân bản `count()` thành một WritableSignal phụ chỉ để dùng trong template. Nếu có một local filter Signal, có thể viết `computed` từ `count` và filter local, nhưng phải xác định semantics phù hợp.

## 18. Khi nào cần tùy chỉnh memoization?

Mặc định strict equality theo arguments phù hợp đa số reducers immutable. Chỉ xem xét custom comparator/memoization khi:

1. Đã đo thấy **projector thật sự là điểm nghẽn**.
2. Reducer và selector đầu vào đã được tổ chức hợp lý.
3. Dữ liệu có cách so sánh **rẻ, đúng về ngữ nghĩa** (ví dụ một tuple nhỏ).
4. Hiểu rõ khi nào phải invalidate kết quả và có test bảo đảm output không bị giữ sai.

NgRx cung cấp các API nâng cao như `createSelectorFactory` và cơ chế memoization tùy biến trong những phiên bản phù hợp. Tuy nhiên không nên bắt đầu bằng custom factory để che reducer clone không cần thiết.

### 18.1. Rủi ro của comparator tùy biến sai

Giả sử summary có:

```ts
interface Summary {
  readonly count: number;
  readonly hasError: boolean;
}
```

Nếu comparator chỉ so `count`, thay đổi `hasError=false → true` có thể bị coi là “không đổi”, khiến UI không hiện lỗi. Điều này **sai chức năng**, dù projector có thể ít chạy hơn.

Tối ưu equality phải dựa trên **mọi field mà consumer thực sự cần**, không chỉ field dễ so.

### 18.2. Deep equality có chi phí

So sánh hai mảng 10.000 item bằng deep equality ở **mỗi lần Store cập nhật** có thể tốn nhiều thời gian hơn chạy chính projector. Nếu object lồng nhau, dữ liệu có vòng tham chiếu hoặc chứa kiểu không serializable, logic còn phức tạp hơn.

Trước khi dùng deep compare:

- Đảm bảo reducer chỉ thay reference khi có thay đổi thực.
- Chọn input selectors hẹp.
- Giữ selector instance ổn định.
- Có thể tách selector primitive để một component không phụ thuộc cả object.
- Cân nhắc normalization/entity adapter và các selector theo ID.
- Đo số calls, thời gian projector và emission ở môi trường thực.

### 18.3. Memoization không chữa được lỗi mutate

Nếu một array bị mutate trong chỗ mà vẫn giữ cùng reference, comparator dù thông minh cũng có thể thấy input cũ bằng input mới vì **cùng object đã bị thay đổi**, không còn snapshot trước để đối chiếu.

Giải pháp là **immutable state transition**, không phải chèn deep compare sau một mutation sai.

## 19. Dữ liệu bất đồng bộ: selector không quyết định hủy request

Trong module này, RxJS thường xử lý các luồng HTTP:

```ts
const courses$ = query$.pipe(
  switchMap(query =>
    http.get<Course[]>('/api/courses', {
      params: { q: query.term }
    })
  )
);
```

`switchMap` quyết định giữ kết quả của **inner Observable hiện hành** khi query mới tới. Khi response hợp lệ được đưa vào NgRx Store, reducer cập nhật state; selector dẫn xuất dữ liệu từ state đó.

### 19.1. Đừng giao nhiệm vụ network cho projector

```ts
// SAI:
const selectCoursesBad = createSelector(
  selectQuery,
  query => http.get('/api/courses', { params: { q: query.term } })
);
```

Projector trả một cold Observable thay vì kết quả dẫn xuất, mỗi lần gọi có thể tạo đối tượng HTTP mới và phát sinh hiểu nhầm về subscription. Selector nên **thuần và đồng bộ**; HTTP thuộc Effect/repository/resource.

### 19.2. Response lỗi thời và request identity

Khi người dùng tìm A rồi B, HTTP A có thể tới muộn. NgRx Effect thường dùng `switchMap` để unsubscribe request cũ; reducer có thể dùng **query key/request ID** để bỏ action kết quả không còn thuộc request hiện hành, nhất là khi có nhiều nguồn dispatch.

Selector memoization **không** giải quyết race này. Nếu reducer đã nhận sai response A và cập nhật `entities`, selector có thể memoize **chính dữ liệu sai đó**. Cần bảo vệ state transition trước rồi mới tối ưu dẫn xuất.

### 19.3. Selector không tự cache HTTP theo query

Một selector `selectVisibleCourses` có thể nhớ kết quả lọc từ `entities` và `filter`, nhưng không trả lời:

- Request HTTP cho filter này đã gửi chưa?
- Cache còn fresh 60 giây không?
- Có request nào in-flight cho cùng query không?
- Có cần invalidate sau mutation không?
- Có đang trộn dữ liệu giữa tenant A và B không?

Đó là bài toán **server cache** có query identity, TTL, invalidation và security scope riêng.

## 20. Bài tập thực hành

Xây feature **Danh sách khóa học** trong Angular + NgRx. Mục tiêu là kiểm tra chính xác **projector tính lại lúc nào**, không chỉ xem UI cuối cùng có đúng dữ liệu.

### 20.1. Dữ liệu giả định

State ban đầu của feature:

```ts
interface ExerciseCourse {
  readonly id: string;
  readonly title: string;
  readonly level: 'basic' | 'advanced';
  readonly priceVnd: number;
}

interface ExerciseState {
  readonly ids: readonly string[];
  readonly entities: Readonly<Record<string, ExerciseCourse>>;
  readonly selectedId: string | null;
  readonly levelFilter: 'all' | 'basic' | 'advanced';
  readonly loading: boolean;
}

const exerciseInitialState: ExerciseState = {
  ids: ['C101', 'C202', 'C303'],
  entities: {
    C101: {
      id: 'C101',
      title: 'Angular Signals',
      level: 'basic',
      priceVnd: 250_000
    },
    C202: {
      id: 'C202',
      title: 'RxJS nâng cao',
      level: 'advanced',
      priceVnd: 180_000
    },
    C303: {
      id: 'C303',
      title: 'NgRx Store',
      level: 'advanced',
      priceVnd: 300_000
    }
  },
  selectedId: null,
  levelFilter: 'all',
  loading: false
};
```

Các ca bên dưới **độc lập**, trừ khi đề bài chỉ rõ một chuỗi nối tiếp. Mỗi ca tạo một selector instance mới, gọi selector một lần trên state khởi đầu để làm nóng memoization, rồi mới thử chuyển trạng thái.

### 20.2. Ca A — nhánh không liên quan

1. Tạo `selectCourseCount` chỉ phụ thuộc `ids`.
2. Gọi selector trên state ban đầu: kết quả **3**, projector chạy **1 lần**.
3. Tạo một root state mới chỉ đổi `session.theme: 'light' → 'dark'`; feature `courses` giữ cùng reference.
4. Gọi lại selector.

**Yêu cầu:** kết quả vẫn **3**, projector **không** chạy lần thứ hai nếu input `ids` giữ reference.

### 20.3. Ca B — chỉ đổi selection

1. Feature có ba course C101, C202, C303.
2. `selectedId` từ null đổi sang `C202` bằng reducer immutable.
3. `ids` và `entities` giữ reference cũ.
4. Gọi `selectCourseCount` và `selectSelectedCourse` sau khi đã warm cache.

**Yêu cầu:** projector count không chạy thêm; projector selected course **tính lại**. Selector selected course trả **C202 / RxJS nâng cao / 180.000 VND**.

### 20.4. Ca C — filter theo level

1. `levelFilter='all'`: danh sách hiển thị **C101,C202,C303**, count **3**.
2. Đổi `levelFilter='advanced'`: chỉ còn **C202,C303**, count **2**.
3. Đổi lại `levelFilter='all'`: lại **C101,C202,C303**, count **3**.

**Yêu cầu:** selector lọc phải tính khi levelFilter đổi. Với cache bộ arguments gần nhất, quay về `all` thường **không** tự lấy lại kết quả từ lượt `all` đầu nếu ngay trước đó là `advanced`. Không cần HTTP nào cho phép lọc cục bộ này.

### 20.5. Ca D — clone mảng vô ích

1. Hai state có `ids` là **hai array khác reference** nhưng đều chứa `['C101','C202','C303']`.
2. Selector đếm `ids.length` được gọi lần lượt với hai state.

**Yêu cầu:** projector được gọi **2 lần**, nhưng output ở cả hai lần vẫn là **3**. Giải thích vì sao việc projector chạy lại không buộc `store.select` phát số 3 hai lần.

### 20.6. Ca E — cập nhật entity không đổi số lượng

1. Chỉ update `entities.C101.title` từ **“Angular Signals”** thành **“Signals nâng cao”**, tạo dictionary và entity object mới.
2. `ids` giữ nguyên reference.
3. `selectedId` được đặt `C101` trước khi warm selector.
4. Đọc `selectCourseCount`, `selectSelectedCourse` và `selectVisibleCourses`.

**Yêu cầu:** count vẫn **3** và projector count không chạy lại; selected course nhận object title mới; visible courses có thể tính lại vì `entities` đổi reference. Tổng giá tham khảo ba course (nếu thêm selector tổng) vẫn là **730.000 VND**: 250.000 + 180.000 + 300.000.

### 20.7. Ca F — hai selector factory cùng ID

1. Gọi `selectCourseById('C101')` hai lần.
2. So sánh hai function selector.
3. Gọi lần lượt cả hai trên cùng state.

**Yêu cầu:** hai selector instances **khác reference**, mỗi instance có memoization riêng. Muốn tái sử dụng cache, giữ một selector instance ổn định thay vì gọi factory lặp trong getter.

### 20.8. Yêu cầu viết và kiểm thử

1. Dùng `createFeature({name:'courses',reducer})`, `createSelector` và typed state.
2. Viết `selectCourseCount`, `selectSelectedCourse`, `selectVisibleCourses`, `selectVisibleCount`.
3. Dùng `readonly` cho dữ liệu và reducer immutable; no-op trả nguyên `state`.
4. Viết test dùng bộ đếm `projectorCalls` cho Ca A–E, mỗi ca khởi tạo selector mới.
5. Test `toBe` (identity) và `toEqual` (nội dung) ở đúng chỗ.
6. Viết một anti-pattern input selector `items.map(...)` và chứng minh tại sao cache mất hiệu quả.
7. Viết component dùng `Store.selectSignal` thay vì tự subscribe và copy sang WritableSignal.
8. Viết selector factory theo ID và demo dùng với route `paramMap`; không tạo selector trong template.
9. Phân biệt số lần **projector chạy** với số **Store emission**.
10. Giải thích vì sao selector không xử lý HTTP, TTL hay hủy request cũ.

### 20.9. Bảng tự đối chiếu

| Ca | Thay đổi | Projector cần chạy lại? | Giá trị chính |
| --- | --- | --- | --- |
| A | Chỉ theme ở root | Count: **không** | `3` |
| B | `selectedId: null → C202` | Count: không; selected: **có** | `C202` |
| C | `all → advanced → all` | Visible: **có** ở mỗi lần đổi | `3 → 2 → 3` |
| D | Clone `ids` y hệt | Count: **có** khi đổi reference | `3 → 3` |
| E | Sửa title C101, giữ `ids` | Count: không; selected/visible: **có** | Count `3`, total `730.000 VND` |
| F | Factory cùng ID gọi 2 lần | Mỗi instance có cache riêng | Hai selector khác reference |

Không cộng kết quả của Ca A vào Ca B hoặc hiểu thay đổi title ở Ca E cũng xảy ra trong Ca C. Các ca là những thí nghiệm **độc lập**, kiểm tra một điều kiện mỗi lần.

## 21. Checklist review selector và performance

- [ ] Input selectors chỉ trả những giá trị/reference cần thiết, không trả root state nếu không cần.
- [ ] Projector thuần, không HTTP, random/time, router, storage, logging hoặc dispatch.
- [ ] Reducer immutable, giữ reference nhánh không đổi.
- [ ] Action no-op trả lại state/reference cũ.
- [ ] Không dùng `push/splice/sort` trên array/object state.
- [ ] Không `map/filter/spread` ngay trong input selector nếu nó tạo reference mới mỗi lần.
- [ ] Chỉ những dữ liệu cần tính mới được đưa vào `createSelector`; không lưu giá trị dẫn xuất thành WritableSignal độc lập.
- [ ] Không tạo `createSelector`/selector factory trong getter/template.
- [ ] Phân biệt selector projector calls với emission và render work.
- [ ] Không giả định memoization là cache vô hạn cho mọi arguments từng thấy.
- [ ] Không dùng deep equality tùy tiện khi reducer đang clone thừa.
- [ ] Comparator tùy biến không được bỏ sót field có ý nghĩa.
- [ ] Với ID động, selector factory có owner và lifecycle rõ.
- [ ] Với entity lớn, đo reference churn và cân nhắc selector theo ID.
- [ ] Dữ liệu server có policy cache/invalidation và request identity riêng.
- [ ] HTTP lỗi thời được xử lý ở Effect/reducer guard, không kỳ vọng selector chặn race.
- [ ] Test selector thuần đếm projector; test Store riêng đếm emissions.
- [ ] Test thay đổi nhánh không liên quan, nhánh liên quan và clone cùng nội dung.
- [ ] Test `toBe` cho reference và `toEqual` cho giá trị.
- [ ] Đo thực tế trước khi tối ưu sâu hoặc tạo custom memoization.

## Ghi nhớ

- **Memoization của `createSelector` dựa trên các argument được input selectors trả về**, không chỉ nhìn root state có đổi hay không.
- **Reference equality mặc định không so sánh sâu.** Hai array cùng nội dung nhưng khác reference sẽ được xem là input khác; mutate cùng reference có thể khiến selector giữ kết quả cũ sai.
- **Projector tính lại ≠ consumer phát giá trị mới ≠ Angular render lại DOM.** Đo và kiểm thử ba tầng riêng.
- **Reducer immutable + structural sharing + no-op trả state cũ** là nền tảng để selectors vừa đúng vừa hiệu quả.
- **Input selector nên hẹp và ổn định.** Đưa `map/filter` vào projector memoized thay vì tạo array mới mỗi lần ở input.
- **Selector factory tạo cache theo từng instance**; đừng gọi factory trong getter/template hoặc giữ vô hạn theo ID nếu không cần.
- **`Store.selectSignal` và `store.select`/`AsyncPipe` là bề mặt đọc**, không phải nguồn state writable mới. Angular `computed` và RxJS `distinctUntilChanged` có cơ chế riêng.
- **Selector không thay thế HTTP cache hoặc Effect.** Query freshness, request cancellation, retry, invalidation và security scope phải có owner riêng.
- **Kiểm thử dễ dàng bằng cùng input, tham chiếu ổn định, số lần projector và emissions** để chứng minh tối ưu thực sự và tránh lỗi state không cập nhật.
