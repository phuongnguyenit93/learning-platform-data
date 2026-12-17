# Kiểm thử selector projector và tổ hợp view model

## Mục tiêu học tập

Trong module **ANGULAR_REACTIVE_PROGRAMMING**, chúng ta tổ chức trạng thái và luồng sự kiện trong Angular bằng **Signals, RxJS và NgRx**: kết hợp dữ liệu đồng bộ/bất đồng bộ, quản lý đăng ký, hủy yêu cầu cũ và kiểm thử các chuyển đổi trạng thái. Bên cạnh kiểm thử reducers và Effects, một mắt xích rất quan trọng là **selector**: nơi dữ liệu nguồn được biến thành thông tin đúng để component hiển thị.

Bài thuộc chương **Kiểm thử NgRx** và tập trung đúng đề mục **“Kiểm thử selector projector và tổ hợp view model”**. Ta xây một ứng dụng quản lý khóa học với state chuẩn hóa theo ID, bộ lọc, lựa chọn và tùy chọn bố cục. Từ đó, ta thử hai cấp độ riêng biệt:

- **Projector unit test:** gọi trực tiếp hàm ánh xạ bên trong selector để xác nhận logic dẫn xuất.
- **Selector composition test:** gọi toàn selector với state thực tế, xác nhận dependencies, memoization và kết quả view model được ghép từ nhiều nguồn.

Ngoài ra, ta phân biệt **MockStore tests** chỉ kiểm tra consumer của selector với **Store integration tests** sử dụng reducer thật để xác nhận luồng state → selectors → view model.

Sau bài, bạn có thể:

1. Giải thích `createSelector`, **input selectors**, **projector**, **memoization** và **composed selectors**.
2. Gọi `selectVisibleCourses.projector(...)` với đúng thứ tự, đúng kiểu tham số.
3. Kiểm thử projector lọc danh sách từ `ids + entities`, query, level và giữ thứ tự mong muốn.
4. Kiểm thử trường hợp thiếu entity, ID không tồn tại, query rỗng, chữ hoa/thường và kết quả không có item.
5. Tổ hợp `CourseCardVm` và `CoursesPageVm` từ nhiều selector con, gồm cả state hai feature khác nhau.
6. Kiểm tra trạng thái `idle/loading/success/error` và thông điệp empty state mà không nhầm lỗi HTTP với danh sách rỗng.
7. Hiểu vì sao **`projector(...)` không kiểm thử memoization**; dùng selector đầy đủ để xác nhận giữ lại reference khi inputs không đổi.
8. Dùng fixtures immutable và tránh test làm đột biến shared state.
9. Biết khi nào cần `provideMockStore`/`overrideSelector`, khi nào phải dùng reducer thật và `provideStore`.
10. Xây một bộ test nhiều tầng, dễ đọc, độc lập và không dựa vào HTTP, DOM hay thời gian thật khi chỉ thử projector.

> **Ý chính:** Projector test chứng minh **công thức biến đổi dữ liệu**; composition test chứng minh **các giá trị đầu vào đã được nối đúng từ state**; MockStore/component test chứng minh **view sử dụng hợp đồng selector**. Không loại test nào tự động thay thế được tất cả các loại còn lại.

## 1. Tại sao cần kiểm thử selector?

Một trang quản lý khóa học có thể có các dữ kiện:

- Kho entity theo `id`, để các màn hình cùng đọc một đối tượng khóa học.
- Danh sách `ids` giữ thứ tự từ server hoặc reducer.
- Từ khóa tìm kiếm.
- Bộ lọc trình độ `basic/advanced`.
- ID đang được chọn.
- Trạng thái tải `idle/loading/success/error`.
- Tùy chọn bố cục `list/grid` của người dùng.

Component cần một object dễ render:

```ts
interface CoursesPageVm {
  readonly cards: readonly CourseCardVm[];
  readonly visibleCount: number;
  readonly selectedCourse: Course | null;
  readonly isLoading: boolean;
  readonly errorMessage: string | null;
  readonly emptyMessage: string | null;
  readonly canClearSelection: boolean;
  readonly layout: 'list' | 'grid';
}
```

Nếu component tự inject Store rồi dùng nhiều `map`/`combineLatest` để ghép logic tùy hứng, những trường hợp “loading nhưng không có data”, “selected ID đã mất” và “lỗi có dữ liệu cũ” dễ bị xử lý không thống nhất.

Thay vào đó:

```text
State hiện hành
   │
   ├── courses.ids + courses.entities
   │            │
   ├── courses.query + courses.levelFilter
   │            └── selectVisibleCourses
   │                       │
   ├── courses.selectedId ─┴── selectCourseCards
   │            │
   │            └── selectSelectedCourse
   │
   ├── courses.status + courses.error
   │
   └── preferences.layout
                │
                ▼
          selectCoursesPageVm
                │
                ▼
          Angular component
```

Đây là **tổ hợp view model**: nhiều selectors nhỏ, có trách nhiệm rõ, cùng tạo ra một kết quả mà UI có thể đọc trực tiếp.

### 1.1. Những bug thường gặp

| Bug | Nguyên nhân | Test nên bắt |
| --- | --- | --- |
| Lọc title sai chữ hoa/thường | Projector chuẩn hóa sai | `.projector(...)` |
| Thứ tự cards bị đảo | Dùng `Object.values(entities)` thay `ids` | Projector |
| ID thiếu tạo phần tử `undefined` | Không lọc missing entity | Projector |
| UI báo “Không có kết quả” khi HTTP lỗi | Empty state không xét `status` | VM projector |
| UI hiện selected item đã bị xóa | Lookup không có fallback `null` | Projector selected |
| Thay layout làm lọc lại tất cả courses | Dependencies/memoization không cần thiết | Selector đầy đủ |
| Component hiển thị sai field | Template/AsyncPipe | MockStore component test |
| Reducer dispatch đúng nhưng VM không đổi | Selector nối sai feature/state key | Integration Store test |

Không cần test mọi việc bằng một test E2E; đặt từng khẳng định ở **đúng tầng** giúp phản hồi nhanh và phát hiện chính xác nguyên nhân.

## 2. `createSelector`, projector và memoization

Cú pháp cơ bản:

```ts
import { createSelector } from '@ngrx/store';

export const selectDoubleCount = createSelector(
  selectCount,
  count => count * 2
);
```

Thành phần:

1. `selectCount` là **input selector**; nó nhận root state và trả một giá trị nguồn.
2. `count => count * 2` là **projector**; nó nhận **kết quả input selector**, không nhận toàn bộ root state.
3. `selectDoubleCount` là selector có memoization; NgRx có thể tái sử dụng kết quả trước khi input references/values không đổi.

### 2.1. Hai cách gọi có mục đích khác nhau

```ts
// Gọi selector đầy đủ với root state:
const doubled = selectDoubleCount(appState);

// Gọi trực tiếp projector với giá trị selectCount đã trả:
const direct = selectDoubleCount.projector(5);
```

Nếu `selectCount(appState) === 5`, cả hai trả 10. Nhưng chúng **không kiểm tra cùng điều**:

- `selectDoubleCount.projector(5)` chỉ thử phép nhân 2.
- `selectDoubleCount(appState)` thử cả đường đi qua `selectCount` và memoization của selector.

### 2.2. Projector không nhận root state

Sai ý định:

```ts
// SAI nếu projector có chữ ký (count: number) => number:
selectDoubleCount.projector(appState);
```

Đúng:

```ts
selectDoubleCount.projector(
  selectCount(appState)
);
```

Với selector có nhiều inputs, projector nhận các **giá trị đầu ra theo đúng thứ tự** khai báo inputs.

### 2.3. Memoization không đồng nghĩa caching server

NgRx `createSelector` giúp tránh tính lại projection khi những tham số đầu vào được xem là không đổi. Nó **không tự tạo** TTL, cache theo endpoint, invalidation của HTTP, phân quyền tenant hay server-side data synchronization.

Đừng dùng selector memoization làm lý do bỏ kiểm tra kết quả mạng hoặc giữ dữ liệu riêng tư trong store sau logout.

### 2.4. Memoization phụ thuộc equality/identity

Với object/array, memoization mặc định thường dựa trên **reference equality** của arguments. Nếu reducer thay một mảng bằng mảng mới có cùng phần tử, projector có thể chạy lại, bởi reference mới khác reference cũ.

Do đó selector projector nên là **hàm thuần**, và reducers phải cập nhật state **bất biến**.

## 3. Mô hình dữ liệu cho ví dụ xuyên suốt

Ta dùng mã khóa học và giá cố định trong dữ liệu bài học. Đây là **fixtures giả định**, không phải dữ liệu sản phẩm thật.

### 3.1. Domain models

```ts
// courses.models.ts

export type CourseLevel = 'basic' | 'advanced';

export interface Course {
  readonly id: string;
  readonly title: string;
  readonly level: CourseLevel;
  readonly priceVnd: number;
}

export type CourseLevelFilter = CourseLevel | 'all';

export type LoadStatus =
  | 'idle'
  | 'loading'
  | 'success'
  | 'error';

export interface CoursesState {
  readonly ids: readonly string[];
  readonly entities: Readonly<Record<string, Course>>;
  readonly query: string;
  readonly levelFilter: CourseLevelFilter;
  readonly selectedId: string | null;
  readonly status: LoadStatus;
  readonly error: string | null;
}

export interface PreferencesState {
  readonly layout: 'list' | 'grid';
}

export interface AppState {
  readonly courses: CoursesState;
  readonly preferences: PreferencesState;
}
```

### 3.2. Dữ liệu minh họa

| ID | Tiêu đề | Trình độ | Giá |
| --- | --- | --- | ---: |
| C101 | Angular Signals | basic | 250.000 VND |
| C202 | RxJS Operators | advanced | 180.000 VND |
| C303 | NgRx State | advanced | 300.000 VND |

Thứ tự dữ liệu trong `ids` là **C202, C101, C303**. Ta cố ý dùng thứ tự khác thứ tự bảng để kiểm tra projector có **tôn trọng `ids`**, không vô tình sort bằng object key.

### 3.3. State chuẩn hóa

```ts
// courses.fixtures.ts

import {
  AppState,
  Course,
  CoursesState,
  PreferencesState
} from './courses.models';

export const C101: Course = {
  id: 'C101',
  title: 'Angular Signals',
  level: 'basic',
  priceVnd: 250_000
};

export const C202: Course = {
  id: 'C202',
  title: 'RxJS Operators',
  level: 'advanced',
  priceVnd: 180_000
};

export const C303: Course = {
  id: 'C303',
  title: 'NgRx State',
  level: 'advanced',
  priceVnd: 300_000
};

export const courseEntities:
  Readonly<Record<string, Course>> = {
    C101,
    C202,
    C303
  };

export const initialCoursesState: CoursesState = {
  ids: ['C202', 'C101', 'C303'],
  entities: courseEntities,
  query: '',
  levelFilter: 'all',
  selectedId: null,
  status: 'idle',
  error: null
};

export const initialPreferencesState:
  PreferencesState = {
    layout: 'list'
  };

export const initialAppState: AppState = {
  courses: initialCoursesState,
  preferences: initialPreferencesState
};
```

Đây là dữ liệu nền để học. Trong test, thay đổi query hoặc selectedId bằng **object spread**, không làm biến đổi `initialCoursesState`.

### 3.4. Vì sao không dùng `Object.values(entities)` trực tiếp?

`ids` là một phần của contract state: nó xác định thứ tự hiển thị. Ngay cả khi runtime object có thứ tự property được định nghĩa, **thứ tự object keys không phải order nghiệp vụ**. Projector sẽ duyệt `ids` rồi lookup entity theo từng ID.

### 3.5. Record thiếu entity có thể xảy ra không?

Trong state chuẩn hóa lý tưởng, mọi ID trong `ids` đều có entity. Tuy nhiên khi loading từng page, cache eviction, dữ liệu server không đồng bộ hoặc reducer có bug, có thể tồn tại ID thiếu entity. Bài test cần **xác định chính sách**: projector sẽ **bỏ ID không resolve được**, không phát `undefined` cho template.

Nếu thiếu entity là một lỗi bất biến không được chấp nhận theo domain, có thể lựa chọn assert/throw trong development; đây là policy của ví dụ, không phải quy tắc bắt buộc cho mọi NgRx app.

## 4. Những selector nguồn nhỏ, dễ kiểm tra

Selector nguồn nên có tên rõ, cùng một feature key và không làm biến đổi dữ liệu.

```ts
// courses.selectors.ts

import {
  createFeatureSelector,
  createSelector
} from '@ngrx/store';

import {
  Course,
  CoursesState,
  CourseLevelFilter,
  LoadStatus,
  PreferencesState
} from './courses.models';

export const selectCoursesState =
  createFeatureSelector<CoursesState>('courses');

export const selectPreferencesState =
  createFeatureSelector<PreferencesState>(
    'preferences'
  );

export const selectCourseIds = createSelector(
  selectCoursesState,
  state => state.ids
);

export const selectCourseEntities = createSelector(
  selectCoursesState,
  state => state.entities
);

export const selectQuery = createSelector(
  selectCoursesState,
  state => state.query
);

export const selectLevelFilter = createSelector(
  selectCoursesState,
  state => state.levelFilter
);

export const selectSelectedId = createSelector(
  selectCoursesState,
  state => state.selectedId
);

export const selectLoadStatus = createSelector(
  selectCoursesState,
  state => state.status
);

export const selectLoadError = createSelector(
  selectCoursesState,
  state => state.error
);

export const selectLayout = createSelector(
  selectPreferencesState,
  preferences => preferences.layout
);
```

### 4.1. Trách nhiệm của source selectors

`selectQuery` chỉ lấy `courses.query`. `selectLayout` chỉ lấy `preferences.layout`. Chúng **không** gọi HTTP, không dispatch action, không tạo subscription và không chứa side effect.

Tại component boundary, có thể dùng `store.select(selectQuery)` hoặc `store.selectSignal(selectQuery)` (trong phiên bản NgRx phù hợp). Đừng bọc một selector thuần bằng thêm mutable state chỉ để dùng ở template.

### 4.2. Nếu sai feature key, projector test không phát hiện

Giả sử ta lỡ viết:

```ts
createFeatureSelector<CoursesState>('course');
// Key thật trong AppState là 'courses', không phải 'course'.
```

`selectVisibleCourses.projector(...)` vẫn có thể pass vì nó không đọc `AppState`. Đó là lý do phải có test **selector đầy đủ hoặc integration Store** ở các mục sau.

### 4.3. Các imports chưa được sử dụng

Trong đoạn `courses.selectors.ts` minh họa ở mục 4, chỉ cần `CoursesState` và `PreferencesState` để khai báo feature selectors; các kiểu `Course`, `CourseLevelFilter` và `LoadStatus` sẽ được dùng ở các phần mở rộng tiếp theo. Khi tổ chức file thật, gộp selectors ở mục 5–8 vào cùng file hoặc bỏ import thừa theo lint rules của dự án.

## 5. Projector đầu tiên: danh sách nhìn thấy từ entities, IDs và filters

Đây là selector quan trọng nhất để hiểu **kiểm thử projector nhiều tham số**.

### 5.1. Định nghĩa `selectVisibleCourses`

```ts
// Tiếp tục trong courses.selectors.ts

export const selectVisibleCourses = createSelector(
  selectCourseIds,
  selectCourseEntities,
  selectQuery,
  selectLevelFilter,

  (
    ids,
    entities,
    query,
    levelFilter
  ): readonly Course[] => {
    const needle = query
      .trim()
      .toLocaleLowerCase('vi-VN');

    return ids
      .map(id => entities[id])
      .filter(
        (course): course is Course =>
          course !== undefined
      )
      .filter(course =>
        levelFilter === 'all' ||
        course.level === levelFilter
      )
      .filter(course =>
        course.title
          .toLocaleLowerCase('vi-VN')
          .includes(needle)
      );
  }
);
```

Chú ý projector nhận **bốn đầu vào theo thứ tự**:

1. `ids` — kết quả của `selectCourseIds`.
2. `entities` — kết quả của `selectCourseEntities`.
3. `query` — kết quả của `selectQuery`.
4. `levelFilter` — kết quả của `selectLevelFilter`.

Nó **không nhận `AppState`**, không truy cập `store.select(...)` và không gọi service.

### 5.2. Chính sách lọc được định nghĩa tường minh

- Query trim khoảng trắng hai đầu.
- Query và title được chuyển lowercase theo locale `vi-VN`.
- Query rỗng khớp mọi title (vì `title.includes('')` là true).
- `levelFilter='all'` chấp nhận cả hai levels.
- ID không có entity được bỏ qua.
- Kết quả giữ thứ tự từ `ids`.
- Không sort, không mutate `ids` hoặc `entities`.
- Với một state snapshot xác định, projector cho kết quả xác định.

**Không tự hiểu** việc lowercase là hỗ trợ tìm kiếm không dấu. `'đ'` và `'d'` có thể cần normalization/diacritic removal riêng nếu đó là yêu cầu sản phẩm.

### 5.3. Kết quả theo query

| Query | Level | IDs hiển thị theo `ids` |
| --- | --- | --- |
| `''` | `all` | C202, C101, C303 |
| `'  ANGULAR  '` | `all` | C101 |
| `'rxjs'` | `all` | C202 |
| `'state'` | `advanced` | C303 |
| `''` | `advanced` | C202, C303 |
| `'rxjs'` | `basic` | Không có |
| `'không tồn tại'` | `all` | Không có |

Bảng này là **hợp đồng học tập**. Test sẽ đối chiếu cả thứ tự và nội dung, không chỉ số phần tử.

### 5.4. Tại sao projector nên thuần?

Sai:

```ts
const selectVisibleWrong = createSelector(
  selectCourseIds,
  ids => ids.sort()
);
```

`Array.prototype.sort()` làm biến đổi mảng gốc; nếu `ids` thuộc state, selector đã gây mutation. Với dữ liệu đầu vào immutable/frozen, code có thể throw; nếu không freeze, nó có thể làm thứ tự trong Store bị thay đổi ngoài reducer.

Đúng nếu cần sort:

```ts
const safeSortedIds = [...ids].sort();
```

Nhưng trong selector ví dụ, chúng ta **không sort** vì contract yêu cầu giữ `ids`.

## 6. Lookup selected entity và khi ID không tồn tại

Selector chọn một entity theo ID:

```ts
export const selectSelectedCourse = createSelector(
  selectCourseEntities,
  selectSelectedId,

  (entities, selectedId): Course | null => {
    if (selectedId === null) return null;

    return entities[selectedId] ?? null;
  }
);
```

### 6.1. Test mục tiêu

- `selectedId=null` → `null`.
- `selectedId='C202'` → entity C202.
- `selectedId='MISSING'` → `null`, không trả `undefined`.
- Selected ID không nhất thiết phải có trong danh sách đang được lọc.

Ví dụ người dùng chọn C202 rồi gõ query `angular`: danh sách nhìn thấy chỉ có C101, nhưng **selectedCourse có thể vẫn là C202** nếu domain định nghĩa selection tồn tại độc lập với filter. Nếu sản phẩm yêu cầu tự clear selection khi lọc, việc đó nên là một transition có owner hoặc selector dẫn xuất theo policy khác; đừng để hành vi này phát sinh ngầm không được test.

### 6.2. Không sửa selectedId trong projector

Anti-pattern:

```ts
// SAI:
(entities, selectedId) => {
  if (!entities[selectedId]) {
    store.dispatch(clearSelection());
  }

  return entities[selectedId];
}
```

Projector phải thuần. Dispatch trong selector làm lẫn read path với write path, có thể tạo vòng lặp hoặc kết quả khó dự đoán khi memoization thay đổi.

Nếu selectedId không còn hợp lệ sau action xóa entity, reducer/effect hoặc command domain chịu trách nhiệm reconcile state; selector có thể trả null an toàn cho UI.

## 7. Từ entity sang card view model

Một khóa học có thể cần cờ `isSelected` chỉ để template biết card nào đang được chọn.

### 7.1. Kiểu `CourseCardVm`

```ts
// courses.vm.ts

import { Course } from './courses.models';

export interface CourseCardVm {
  readonly id: string;
  readonly title: string;
  readonly level: Course['level'];
  readonly priceVnd: number;
  readonly isSelected: boolean;
}
```

### 7.2. Projector card

```ts
// Tiếp tục trong courses.selectors.ts

import {
  CourseCardVm
} from './courses.vm';

export const selectCourseCards = createSelector(
  selectVisibleCourses,
  selectSelectedId,

  (
    visibleCourses,
    selectedId
  ): readonly CourseCardVm[] =>
    visibleCourses.map(course => ({
      id: course.id,
      title: course.title,
      level: course.level,
      priceVnd: course.priceVnd,
      isSelected: course.id === selectedId
    }))
);
```

### 7.3. Tại sao `isSelected` là dẫn xuất?

Một card không cần có writable flag `selected` song song với `courses.selectedId`. Cờ được tính từ:

```text
course.id === selectedId
```

Nếu lưu cả hai nơi, reducer phải đồng bộ mọi card khi lựa chọn thay đổi; dễ sinh tình huống hai cards đều selected hoặc selection ID lệch UI.

### 7.4. Số lượng item đã lọc

`selectCourseCards` trả một mảng. `visibleCount` có thể tính trực tiếp từ `cards.length` khi xây page VM, không cần thêm một field state chỉ để lưu số lượng này.

Tuy nhiên, `visibleCount` chỉ là **số items sau lọc trong bộ dữ liệu đã tải**, không tự động là `totalCount` của server với phân trang. Nếu API có tổng số bản ghi của một query trên nhiều pages, cần metadata tổng từ server và một tên khác, không dùng hai ý nghĩa cho một count.

## 8. Tổ hợp `CoursesPageVm` từ nhiều selectors

View model ghép:

- `cards` do `selectCourseCards` trả.
- `selectedCourse` do `selectSelectedCourse` trả.
- `status` và `error` của feature courses.
- `layout` từ feature preferences.

### 8.1. Contract view model

```ts
// courses.vm.ts

export interface CoursesPageVm {
  readonly cards: readonly CourseCardVm[];
  readonly visibleCount: number;
  readonly selectedCourse: Course | null;
  readonly isLoading: boolean;
  readonly errorMessage: string | null;
  readonly emptyMessage: string | null;
  readonly canClearSelection: boolean;
  readonly layout: 'list' | 'grid';
}
```

### 8.2. Selector tổng hợp

```ts
// Tiếp tục trong courses.selectors.ts

import {
  CoursesPageVm
} from './courses.vm';

export const selectCoursesPageVm = createSelector(
  selectCourseCards,
  selectSelectedCourse,
  selectLoadStatus,
  selectLoadError,
  selectLayout,

  (
    cards,
    selectedCourse,
    status,
    error,
    layout
  ): CoursesPageVm => ({
    cards,
    visibleCount: cards.length,
    selectedCourse,
    isLoading: status === 'loading',

    errorMessage:
      status === 'error'
        ? error?.trim() ||
          'Không thể tải danh sách khóa học.'
        : null,

    emptyMessage:
      status === 'success' && cards.length === 0
        ? 'Không có khóa học phù hợp.'
        : null,

    canClearSelection: selectedCourse !== null,
    layout
  })
);
```

### 8.3. Vì sao input của VM là selectors, không là root state?

Một projector như:

```ts
(
  cards,
  selectedCourse,
  status,
  error,
  layout
) => ...
```

chỉ cần những giá trị đó; nó **không cần biết** entities nằm ở `courses.entities`, locale nằm ở đâu hoặc key chính xác của feature. Đây là ranh giới giúp unit test thật nhanh.

### 8.4. Chính sách trạng thái UI

| `status` | `cards` | `errorMessage` | `emptyMessage` | `isLoading` |
| --- | --- | --- | --- | --- |
| `idle` | Rỗng | null | null | false |
| `loading` | Rỗng | null | null | true |
| `loading` | Có stale data | null | null | true |
| `success` | Có item | null | null | false |
| `success` | Rỗng | null | Có thông báo empty | false |
| `error` | Có hay không | Có thông báo lỗi | null | false |

**Lý do:** nếu còn đang tải hoặc request lỗi, UI không nên tự diễn giải một mảng rỗng thành **“Không có kết quả”**. Chỉ khi trạng thái là **success** và mảng kết quả rỗng, thông báo empty mới đúng.

### 8.5. Ưu tiên lỗi tường minh; fallback an toàn

`errorMessage` hiển thị một string an toàn, không chuyển nguyên `HttpErrorResponse`/stack trace vào VM. Trong ví dụ:

```ts
status === 'error'
  ? error?.trim() || 'Không thể tải danh sách khóa học.'
  : null
```

Nếu reducer đặt status error nhưng message rỗng, UI vẫn có lời giải thích. Ngược lại, nếu status success nhưng field `error` cũ chưa clear, VM **không hiển thị** thông điệp lỗi cũ. Reducer vẫn nên clear error đúng; projector chỉ tạo một lớp bảo vệ trình bày.

### 8.6. Không tự lấy dữ liệu trong selector

Không gọi `HttpClient` hoặc `store.dispatch(load())` từ projector. Selector là **read model**. Async work thuộc Effect/service/resource, còn chuyển trạng thái thuộc reducer/updater.

## 9. Bộ fixtures immutable cho projector tests

Một test projector tốt cung cấp **đầu vào đã được tính sẵn**, không phải dựng cả Store mỗi lần.

### 9.1. Giữ fixtures nguyên bản

```ts
// courses.selectors.spec.ts

import {
  C101,
  C202,
  C303,
  courseEntities,
  initialAppState,
  initialCoursesState
} from './courses.fixtures';

import {
  selectVisibleCourses,
  selectSelectedCourse,
  selectCourseCards,
  selectCoursesPageVm
} from './courses.selectors';

import {
  Course,
  CoursesState,
  AppState
} from './courses.models';

describe('NgRx course selectors', () => {
  // Các tests được bổ sung ở các mục sau.
});
```

Với test thuần projector, thường không cần `TestBed`, `provideStore`, `provideMockStore`, HTTP mocks, Router hoặc `fakeAsync`.

### 9.2. Tạo state mới bằng spread

```ts
const withQuery = (
  query: string
): CoursesState => ({
  ...initialCoursesState,
  query
});

const rootWithCourses = (
  courses: CoursesState
): AppState => ({
  ...initialAppState,
  courses
});
```

Không viết:

```ts
// SAI: thay đổi fixture dùng chung của các tests.
(initialCoursesState as any).query = 'angular';
```

Một test làm mutation object chung có thể làm test sau fail tùy thứ tự, gây khó điều tra. Dùng immutable fixtures và mỗi ca có state riêng.

### 9.3. `Object.freeze` hỗ trợ bắt mutation trong test

```ts
const ids = Object.freeze([
  'C202',
  'C101',
  'C303'
]);

const entities = Object.freeze({
  C101: Object.freeze({ ...C101 }),
  C202: Object.freeze({ ...C202 }),
  C303: Object.freeze({ ...C303 })
});

const actual = selectVisibleCourses.projector(
  ids,
  entities,
  '',
  'all'
);

expect(actual.map(x => x.id))
  .toEqual(['C202', 'C101', 'C303']);
```

`Object.freeze` là **shallow freeze**. Ở ví dụ `Course` chỉ có primitive fields, freeze nested entity từng cái là đủ cho những phép cập nhật đang kiểm tra. Với object lồng sâu, cần chiến lược immutable phù hợp; không xem shallow freeze là bảo đảm deep immutability toàn bộ runtime.

### 9.4. Không kiểm tra projectors bằng data tự tính từ chúng

Sai về mặt độ độc lập:

```ts
const expected = selectVisibleCourses.projector(
  ids, entities, query, level
);

expect(selectVisibleCourses.projector(
  ids, entities, query, level
)).toEqual(expected);
```

Hai bên dùng **cùng code đang cần kiểm thử**, nên bug có thể xuất hiện ở cả expected và actual. Expected phải được định nghĩa **độc lập** từ yêu cầu nghiệp vụ, ví dụ danh sách IDs `['C202','C303']`.

## 10. Unit test `selectVisibleCourses.projector`

Ta bắt đầu từ behavior đơn giản rồi thêm ranh giới khó.

### 10.1. Query rỗng và level all

```ts
it('giữ đúng thứ tự ids khi query rỗng', () => {
  const result = selectVisibleCourses.projector(
    ['C202', 'C101', 'C303'],
    courseEntities,
    '',
    'all'
  );

  expect(result.map(course => course.id)).toEqual([
    'C202',
    'C101',
    'C303'
  ]);
});
```

Nếu projector dùng `Object.values(entities)` không xét `ids`, test sẽ bắt lỗi thứ tự.

### 10.2. Trim và case-insensitive

```ts
it('lọc title không phân biệt chữ hoa/thường', () => {
  const result = selectVisibleCourses.projector(
    ['C202', 'C101', 'C303'],
    courseEntities,
    '  ANGULAR  ',
    'all'
  );

  expect(result.map(course => course.id))
    .toEqual(['C101']);
});
```

Test này kiểm tra **quy tắc chuẩn hóa query**. Nó không chứng minh tìm kiếm không dấu vì chưa có policy bỏ dấu.

### 10.3. Level advanced

```ts
it('lọc level advanced và giữ thứ tự', () => {
  const result = selectVisibleCourses.projector(
    ['C202', 'C101', 'C303'],
    courseEntities,
    '',
    'advanced'
  );

  expect(result.map(course => course.id))
    .toEqual(['C202', 'C303']);
});
```

### 10.4. Hai bộ lọc kết hợp

```ts
it('áp dụng cả query và level', () => {
  const result = selectVisibleCourses.projector(
    ['C202', 'C101', 'C303'],
    courseEntities,
    'rxjs',
    'basic'
  );

  expect(result).toEqual([]);
});
```

Nếu bỏ quên level filter, test có thể trả C202 sai.

### 10.5. Không phát `undefined` khi ID thiếu entity

```ts
it('bỏ qua ID không resolve được thành entity', () => {
  const result = selectVisibleCourses.projector(
    ['C404', 'C202', 'C999', 'C101'],
    courseEntities,
    '',
    'all'
  );

  expect(result.map(course => course.id))
    .toEqual(['C202', 'C101']);

  expect(result.every(Boolean)).toBeTrue();
});
```

Đừng chỉ assert length=2: một bug có thể trả đúng số lượng nhưng sai IDs/thứ tự.

### 10.6. Không tự động sort theo giá

```ts
it('không sắp xếp theo giá khi chưa được yêu cầu', () => {
  const result = selectVisibleCourses.projector(
    ['C303', 'C101', 'C202'],
    courseEntities,
    '',
    'all'
  );

  expect(result.map(course => course.id))
    .toEqual(['C303', 'C101', 'C202']);
});
```

Các giá lần lượt là 300.000, 250.000, 180.000 VND. Nếu projector sort ascending ngầm, test bắt được vì order sẽ đổi.

### 10.7. Test không mutate source

```ts
it('không thay đổi ids hoặc entities đầu vào', () => {
  const ids = Object.freeze([
    'C202',
    'C101',
    'C303'
  ]);

  const entities = Object.freeze({
    C101: Object.freeze({ ...C101 }),
    C202: Object.freeze({ ...C202 }),
    C303: Object.freeze({ ...C303 })
  });

  const beforeIds = [...ids];
  const beforeEntities = { ...entities };

  selectVisibleCourses.projector(
    ids,
    entities,
    '  RXJS ',
    'advanced'
  );

  expect(ids).toEqual(beforeIds);
  expect(entities).toEqual(beforeEntities);
});
```

Với strict mode, mutate frozen arrays/objects có thể throw; dù không throw, asserts cũng giúp phát hiện thay đổi không mong muốn. Nếu nested fields phức tạp, thêm deep freeze/immutable helper phù hợp.

### 10.8. Test data cases theo bảng

Khi có nhiều cặp query/level, có thể viết một parameterized table:

```ts
const cases = [
  {
    query: '',
    level: 'all' as const,
    expectedIds: ['C202', 'C101', 'C303']
  },
  {
    query: 'angular',
    level: 'all' as const,
    expectedIds: ['C101']
  },
  {
    query: 'state',
    level: 'advanced' as const,
    expectedIds: ['C303']
  },
  {
    query: 'rxjs',
    level: 'basic' as const,
    expectedIds: []
  }
];

for (const testCase of cases) {
  it(
    'lọc query=' + testCase.query +
    ' level=' + testCase.level,
    () => {
      const result = selectVisibleCourses.projector(
        ['C202', 'C101', 'C303'],
        courseEntities,
        testCase.query,
        testCase.level
      );

      expect(result.map(x => x.id))
        .toEqual(testCase.expectedIds);
    }
  );
}
```

Không cần tham số hóa mọi điều kiện đặc biệt. Những ca thiếu entity, immutability, query edge case nên giữ test có tên riêng để dễ hiểu lỗi.

## 11. Unit test selected entity và card view model

### 11.1. Selected ID tồn tại

```ts
it('tìm đúng selected entity', () => {
  const course = selectSelectedCourse.projector(
    courseEntities,
    'C202'
  );

  expect(course).toEqual(C202);
});
```

### 11.2. Selected ID không tồn tại

```ts
it('trả null khi selected ID không có entity', () => {
  expect(
    selectSelectedCourse.projector(
      courseEntities,
      'MISSING'
    )
  ).toBeNull();

  expect(
    selectSelectedCourse.projector(
      courseEntities,
      null
    )
  ).toBeNull();
});
```

### 11.3. Card VM giữ dữ liệu và đánh dấu lựa chọn

```ts
it('tạo cards và đánh dấu đúng duy nhất C202', () => {
  const cards = selectCourseCards.projector(
    [C202, C101, C303],
    'C202'
  );

  expect(cards.map(card => card.id))
    .toEqual(['C202', 'C101', 'C303']);

  expect(cards.map(card => card.isSelected))
    .toEqual([true, false, false]);

  expect(cards[0]).toEqual({
    id: 'C202',
    title: 'RxJS Operators',
    level: 'advanced',
    priceVnd: 180_000,
    isSelected: true
  });
});
```

### 11.4. Selected item đã bị lọc khỏi cards

```ts
it('selection không bắt buộc phải xuất hiện trong visible cards', () => {
  const cards = selectCourseCards.projector(
    [C101],
    'C202'
  );

  expect(cards).toEqual([{
    id: 'C101',
    title: 'Angular Signals',
    level: 'basic',
    priceVnd: 250_000,
    isSelected: false
  }]);

  // selectSelectedCourse là selector độc lập:
  const selected = selectSelectedCourse.projector(
    courseEntities,
    'C202'
  );

  expect(selected?.id).toBe('C202');
});
```

Đây là policy đã chọn: filter danh sách không tự xóa selection. Nếu UX của dự án yêu cầu selection bám danh sách filtered, cần thay contract và test theo yêu cầu đó, không “sửa” ngầm.

### 11.5. Không làm thay đổi entity khi tạo card

```ts
it('tạo card mới mà không gắn isSelected vào Course', () => {
  const source = Object.freeze({ ...C202 });

  const cards = selectCourseCards.projector(
    [source],
    'C202'
  );

  expect(cards[0].isSelected).toBeTrue();
  expect('isSelected' in source).toBeFalse();
  expect(source).toEqual(C202);
});
```

`Course` là domain data, còn `isSelected` là trình bày UI. Không thêm field chỉ phục vụ một màn hình vào entity chung nếu không thật sự thuộc business state.

## 12. Test projector của page view model

Ở tầng này, projector nhận **kết quả đã được chọn/lọc**, không nhận entities/map/root state.

### 12.1. Fixture một danh sách cards

```ts
const cards = selectCourseCards.projector(
  [C202, C101],
  'C202'
);

// cards: [
//   {id:'C202',...,isSelected:true},
//   {id:'C101',...,isSelected:false}
// ]
```

### 12.2. Trạng thái loading

```ts
it('loading không hiển thị empty/error message', () => {
  const vm = selectCoursesPageVm.projector(
    [],
    null,
    'loading',
    null,
    'grid'
  );

  expect(vm).toEqual({
    cards: [],
    visibleCount: 0,
    selectedCourse: null,
    isLoading: true,
    errorMessage: null,
    emptyMessage: null,
    canClearSelection: false,
    layout: 'grid'
  });
});
```

### 12.3. Thành công với danh sách rỗng

```ts
it('success [] hiển thị empty state', () => {
  const vm = selectCoursesPageVm.projector(
    [],
    null,
    'success',
    null,
    'list'
  );

  expect(vm.isLoading).toBeFalse();
  expect(vm.errorMessage).toBeNull();
  expect(vm.emptyMessage).toBe(
    'Không có khóa học phù hợp.'
  );
});
```

Đây là một success hợp lệ, khác HTTP failure.

### 12.4. Lỗi HTTP và không có data

```ts
it('error không bị hiển thị thành empty state', () => {
  const vm = selectCoursesPageVm.projector(
    [],
    null,
    'error',
    'Máy chủ đang gặp sự cố.',
    'list'
  );

  expect(vm.isLoading).toBeFalse();
  expect(vm.errorMessage).toBe(
    'Máy chủ đang gặp sự cố.'
  );
  expect(vm.emptyMessage).toBeNull();
});
```

### 12.5. Fallback khi error thiếu message

```ts
it('error với message rỗng có fallback an toàn', () => {
  const vm = selectCoursesPageVm.projector(
    [],
    null,
    'error',
    '   ',
    'grid'
  );

  expect(vm.errorMessage).toBe(
    'Không thể tải danh sách khóa học.'
  );

  expect(vm.emptyMessage).toBeNull();
});
```

### 12.6. Success không để lộ error cũ

```ts
it('status success không hiển thị error string stale', () => {
  const vm = selectCoursesPageVm.projector(
    [],
    null,
    'success',
    'Lỗi từ request trước',
    'list'
  );

  expect(vm.errorMessage).toBeNull();
  expect(vm.emptyMessage).toBe(
    'Không có khóa học phù hợp.'
  );
});
```

State gốc vẫn nên được reducer cập nhật nhất quán, nhưng VM có chính sách rõ ràng nếu dữ liệu state đang chuyển trạng thái.

### 12.7. Selection và count

```ts
it('ghép selected course, count và layout', () => {
  const cards = selectCourseCards.projector(
    [C202, C101],
    'C202'
  );

  const vm = selectCoursesPageVm.projector(
    cards,
    C202,
    'success',
    null,
    'grid'
  );

  expect(vm.cards).toBe(cards);
  expect(vm.visibleCount).toBe(2);
  expect(vm.selectedCourse).toBe(C202);
  expect(vm.canClearSelection).toBeTrue();
  expect(vm.layout).toBe('grid');
  expect(vm.isLoading).toBeFalse();
  expect(vm.errorMessage).toBeNull();
  expect(vm.emptyMessage).toBeNull();
});
```

### 12.8. Loading có stale cards vẫn không báo empty

```ts
it('loading có cards cũ không làm lệch trạng thái UI', () => {
  const staleCards = selectCourseCards.projector(
    [C101],
    null
  );

  const vm = selectCoursesPageVm.projector(
    staleCards,
    null,
    'loading',
    null,
    'list'
  );

  expect(vm.visibleCount).toBe(1);
  expect(vm.isLoading).toBeTrue();
  expect(vm.emptyMessage).toBeNull();
});
```

Không có một chính sách stale-while-revalidate chung cho mọi app. Bài này cho phép giữ cards cũ trong loading và **công khai isLoading=true** để component có thể gắn nhãn đang refresh nếu muốn.

## 13. Test full selector composition bằng `AppState`

Sau khi projector tests pass, vẫn cần chứng minh input selectors được nối **đúng thứ tự và đúng feature key**.

### 13.1. Root state đầy đủ

```ts
const state: AppState = {
  courses: {
    ...initialCoursesState,
    query: 'rxjs',
    levelFilter: 'advanced',
    selectedId: 'C202',
    status: 'success',
    error: null
  },

  preferences: {
    layout: 'grid'
  }
};
```

### 13.2. Gọi selector tổng hợp

```ts
it('tổ hợp đủ dữ liệu từ hai feature slices', () => {
  const vm = selectCoursesPageVm(state);

  expect(vm.cards.map(card => card.id))
    .toEqual(['C202']);

  expect(vm.cards[0].isSelected).toBeTrue();
  expect(vm.selectedCourse?.id).toBe('C202');
  expect(vm.visibleCount).toBe(1);
  expect(vm.layout).toBe('grid');
  expect(vm.isLoading).toBeFalse();
  expect(vm.errorMessage).toBeNull();
  expect(vm.emptyMessage).toBeNull();
  expect(vm.canClearSelection).toBeTrue();
});
```

Test này **không** mock từng projector, mà gọi selector thật từ `AppState`: nó kiểm tra đường đi:

```text
state.courses.ids/entities/query/levelFilter
  → selectVisibleCourses
  → selectCourseCards
  → selectCoursesPageVm

state.courses.selectedId
  → selectSelectedCourse / selectCourseCards

state.courses.status/error + state.preferences.layout
  → selectCoursesPageVm
```

### 13.3. Nếu selectedId không tồn tại nhưng filter có results

```ts
it('lookup selected ID thiếu thì VM không cho clear selection', () => {
  const state: AppState = {
    ...initialAppState,

    courses: {
      ...initialCoursesState,
      selectedId: 'MISSING',
      status: 'success'
    }
  };

  const vm = selectCoursesPageVm(state);

  expect(vm.selectedCourse).toBeNull();
  expect(vm.canClearSelection).toBeFalse();
  expect(vm.cards.every(card => !card.isSelected))
    .toBeTrue();
});
```

Đây là một **fallback UI**. Nếu domain yêu cầu không bao giờ có selected ID thiếu, reducer/validator nên enforce invariant; selector vẫn có thể xử lý gracefully.

### 13.4. Vì sao test projector không thay test này?

Nếu `selectQuery` lấy nhầm `state.levelFilter` hoặc `selectPreferencesState` trỏ sai feature key, projector vẫn cho đúng output khi được cấp đúng arguments. Composition test nhận **root state** nên mới phát hiện input đã nối sai.

## 14. Memoization: projector call và selector call không giống nhau

NgRx selector memoize kết quả để tránh tính toán lại khi các input selectors trả **cùng arguments theo equality policy**.

### 14.1. Test giữ reference khi chỉ root object đổi

```ts
it('giữ visibleCourses reference khi inputs không đổi', () => {
  const state1: AppState = {
    ...initialAppState,
    courses: {
      ...initialCoursesState,
      status: 'success'
    }
  };

  const first = selectVisibleCourses(state1);

  const state2: AppState = {
    ...state1,
    preferences: {
      layout: 'grid'
    }
  };

  const second = selectVisibleCourses(state2);

  expect(second).toBe(first);
});
```

NgRx selector chỉ cần `ids/entities/query/levelFilter` để tính visibleCourses. `preferences.layout` đổi không làm bốn input ấy thay đổi, nên result đã memoize có thể được tái sử dụng.

### 14.2. View model phải thay khi layout đổi

```ts
it('VM đổi khi layout đổi nhưng cards có thể reuse', () => {
  const state1: AppState = {
    courses: {
      ...initialCoursesState,
      status: 'success'
    },
    preferences: {
      layout: 'list'
    }
  };

  const vm1 = selectCoursesPageVm(state1);

  const state2: AppState = {
    ...state1,
    preferences: {
      layout: 'grid'
    }
  };

  const vm2 = selectCoursesPageVm(state2);

  expect(vm1.layout).toBe('list');
  expect(vm2.layout).toBe('grid');
  expect(vm2).not.toBe(vm1);

  // Courses chưa đổi; cards selector không cần project lại.
  expect(vm2.cards).toBe(vm1.cards);
});
```

Đây là ví dụ rõ về **composition nhiều nguồn**: chỉ `layout` đổi làm VM tổng hợp đổi, nhưng danh sách cards có thể được giữ nguyên reference.

### 14.3. `projector` không có memoization wrapper

```ts
const ids = ['C202', 'C101'];
const args = [
  ids,
  courseEntities,
  '',
  'all'
] as const;

const a = selectVisibleCourses.projector(...args);
const b = selectVisibleCourses.projector(...args);

// Với implementation ví dụ, mỗi lần projector
// thực hiện map/filter sẽ tạo mảng kết quả mới.
expect(a).not.toBe(b);
expect(a).toEqual(b);
```

Không kết luận “selector memoization hỏng” từ bài test này. `.projector(...)` gọi trực tiếp logic biến đổi và **bỏ qua wrapper memoization**. Muốn kiểm tra memoization, gọi **selector đầy đủ với root state**.

### 14.4. Một input mới có reference mới có thể tính lại

```ts
const state1: AppState = initialAppState;

const state2: AppState = {
  ...initialAppState,
  courses: {
    ...initialCoursesState,
    ids: [...initialCoursesState.ids]
  }
};

const first = selectVisibleCourses(state1);
const second = selectVisibleCourses(state2);

expect(second).toEqual(first);

// Reference ids mới có thể khiến projector chạy lại.
expect(second).not.toBe(first);
```

Điều này không mâu thuẫn với tính bất biến: reducer chỉ nên tạo reference mới cho phần đã thay đổi thật sự. Không clone toàn bộ arrays trên mỗi action vô can nếu performance là mục tiêu.

### 14.5. Đừng biến reference identity thành yêu cầu nghiệp vụ nếu không cần

Một selector cho output đúng về dữ liệu là ưu tiên hàng đầu. Reference equality là contract performance/memoization có thể đáng test ở những điểm có ảnh hưởng đến change detection, nhưng không nên có hàng chục test `toBe` chỉ vì muốn kiểm soát implementation details của memoizer.

Tách **test logic đúng** (deep equality/IDs/flags) và **test ổn định reference** (khi inputs thực sự giống nhau) để kết quả test rõ nghĩa.


## 15. Integration test với reducer và `provideStore` thật

Projector tests không phát hiện reducer cập nhật nhầm field, feature key sai hoặc component nhận dữ liệu từ một state tree không đúng cấu trúc. Để kiểm chứng luồng **dispatch → reducer → selectors → VM**, ta dùng Store thật nhưng vẫn **không cần HTTP**.

### 15.1. Actions cho trang khóa học

```ts
// courses.actions.ts

import {
  createActionGroup,
  emptyProps,
  props
} from '@ngrx/store';

import {
  Course,
  CourseLevelFilter
} from './courses.models';

export const CoursesActions = createActionGroup({
  source: 'Courses Page',

  events: {
    'Query Changed':
      props<{ query: string }>(),

    'Level Filter Changed':
      props<{ levelFilter: CourseLevelFilter }>(),

    'Selection Changed':
      props<{ id: string | null }>(),

    'Load Started': emptyProps(),

    'Load Succeeded':
      props<{ courses: readonly Course[] }>(),

    'Load Failed':
      props<{ message: string }>()
  }
});
```

Chúng ta chỉ định nghĩa action nhằm phục vụ integration example; không tạo network Effect trong bài này vì trọng tâm là **selector projector và view model**.

### 15.2. Reducer bất biến

```ts
// courses.reducer.ts

import {
  createReducer,
  on
} from '@ngrx/store';

import { CoursesActions } from './courses.actions';
import {
  CoursesState
} from './courses.models';

// State ban đầu của production phải nằm ở code domain,
// không import dữ liệu mẫu từ test fixtures.
const emptyCoursesState: CoursesState = {
  ids: [],
  entities: {},
  query: '',
  levelFilter: 'all',
  selectedId: null,
  status: 'idle',
  error: null
};

export const coursesReducer = createReducer(
  emptyCoursesState,

  on(
    CoursesActions.queryChanged,
    (state, { query }): CoursesState => ({
      ...state,
      query
    })
  ),

  on(
    CoursesActions.levelFilterChanged,
    (state, { levelFilter }): CoursesState => ({
      ...state,
      levelFilter
    })
  ),

  on(
    CoursesActions.selectionChanged,
    (state, { id }): CoursesState => ({
      ...state,
      selectedId: id
    })
  ),

  on(
    CoursesActions.loadStarted,
    (state): CoursesState => ({
      ...state,
      status: 'loading',
      error: null
    })
  ),

  on(
    CoursesActions.loadSucceeded,
    (state, { courses }): CoursesState => ({
      ...state,
      ids: courses.map(course => course.id),

      entities: Object.fromEntries(
        courses.map(course => [course.id, course])
      ),

      status: 'success',
      error: null
    })
  ),

  on(
    CoursesActions.loadFailed,
    (state, { message }): CoursesState => ({
      ...state,
      status: 'error',
      error: message
    })
  )
);
```

`loadSucceeded` ở đây thay **toàn bộ dataset** như một response danh sách đầy đủ; nếu ứng dụng phân trang, không tự dùng `setAll`/replace làm mất các trang trước. Phải có reducer phù hợp merge entity và page membership — đó là một bài toán khác với logic projector.

### 15.3. Preference action/reducer

```ts
// preferences.reducer.ts

import {
  createActionGroup,
  createReducer,
  on,
  props
} from '@ngrx/store';

import {
  PreferencesState
} from './courses.models';

const defaultPreferencesState: PreferencesState = {
  layout: 'list'
};

export const PreferencesActions = createActionGroup({
  source: 'Preferences',

  events: {
    'Layout Changed':
      props<{ layout: 'list' | 'grid' }>()
  }
});

export const preferencesReducer = createReducer(
  defaultPreferencesState,

  on(
    PreferencesActions.layoutChanged,
    (state, { layout }): PreferencesState => ({
      ...state,
      layout
    })
  )
);
```

### 15.4. Test Store với root providers

```ts
// courses-store-integration.spec.ts

import { TestBed } from '@angular/core/testing';
import {
  Store,
  provideStore
} from '@ngrx/store';
import {
  firstValueFrom,
  take
} from 'rxjs';

import { CoursesActions } from './courses.actions';
import {
  coursesReducer
} from './courses.reducer';
import {
  PreferencesActions,
  preferencesReducer
} from './preferences.reducer';
import {
  selectCoursesPageVm
} from './courses.selectors';
import { C101, C202, C303 } from './courses.fixtures';

describe('Courses selectors with real Store', () => {
  beforeEach(() => {
    TestBed.configureTestingModule({
      providers: [
        provideStore({
          courses: coursesReducer,
          preferences: preferencesReducer
        })
      ]
    });
  });

  it('dispatch query, status và layout → VM đúng', async () => {
    const store = TestBed.inject(Store);

    store.dispatch(
      CoursesActions.queryChanged({
        query: 'rxjs'
      })
    );

    store.dispatch(
      CoursesActions.levelFilterChanged({
        levelFilter: 'advanced'
      })
    );

    store.dispatch(
      CoursesActions.selectionChanged({
        id: 'C202'
      })
    );

    store.dispatch(
      CoursesActions.loadSucceeded({
        courses: [C101, C202, C303]
      })
    );

    store.dispatch(
      PreferencesActions.layoutChanged({
        layout: 'grid'
      })
    );

    const vm = await firstValueFrom(
      store.select(selectCoursesPageVm).pipe(
        take(1)
      )
    );

    expect(vm.cards.map(card => card.id))
      .toEqual(['C202']);

    expect(vm.cards[0].isSelected).toBeTrue();
    expect(vm.selectedCourse?.id).toBe('C202');
    expect(vm.visibleCount).toBe(1);
    expect(vm.layout).toBe('grid');
    expect(vm.isLoading).toBeFalse();
    expect(vm.errorMessage).toBeNull();
  });
});
```

Trong project thật, chọn cấu hình Store đúng phiên bản NgRx và tránh đăng ký trùng một root Store đã được TestBed/app providers tạo sẵn.

### 15.5. Test success rỗng từ reducer thật

```ts
it('loadSucceeded([]) tạo empty VM chứ không lỗi', async () => {
  const store = TestBed.inject(Store);

  store.dispatch(
    CoursesActions.loadSucceeded({
      courses: []
    })
  );

  const vm = await firstValueFrom(
    store.select(selectCoursesPageVm).pipe(take(1))
  );

  expect(vm.visibleCount).toBe(0);
  expect(vm.emptyMessage).toBe(
    'Không có khóa học phù hợp.'
  );
  expect(vm.errorMessage).toBeNull();
});
```

### 15.6. Test lỗi giữ dữ liệu cũ

```ts
it('loadFailed hiển thị error, không ép empty state', async () => {
  const store = TestBed.inject(Store);

  store.dispatch(
    CoursesActions.loadFailed({
      message: 'HTTP 503'
    })
  );

  const vm = await firstValueFrom(
    store.select(selectCoursesPageVm).pipe(take(1))
  );

  expect(vm.errorMessage).toBe('HTTP 503');
  expect(vm.emptyMessage).toBeNull();
  expect(vm.isLoading).toBeFalse();
});
```

Reducer minh họa **giữ dữ liệu trước lỗi** theo policy của state hiện hành. Nếu project muốn xóa data trên lỗi, test reducer khác đi; VM projector vẫn cần thể hiện error theo trạng thái, không tự suy lỗi từ data rỗng.

### 15.7. Integration không phải E2E

Bài test dùng Store/reducer thật nhưng không có router, browser, backend hay HTTP network. Nó xác nhận **sự kết nối của model và selector**. Để kiểm tra request được dispatch bởi Effect và kết quả đưa vào reducer, cần thêm Effects/HTTP integration tests đúng tầng.

## 16. `provideMockStore`: kiểm thử component dùng view model

Trong các component tests, ta thường chỉ cần biết **component hiển thị đúng khi nhận một view model**, không muốn cấu hình toàn bộ reducers và hiệu ứng mạng. `@ngrx/store/testing` cung cấp `provideMockStore`.

### 16.1. Component nhận một selector duy nhất

```ts
// courses-panel.component.ts

import {
  AsyncPipe
} from '@angular/common';
import {
  Component,
  inject
} from '@angular/core';
import { Store } from '@ngrx/store';

import {
  selectCoursesPageVm
} from './courses.selectors';

@Component({
  standalone: true,
  selector: 'app-courses-panel',
  imports: [AsyncPipe],
  template: `
    @if (vm$ | async; as vm) {
      <p data-testid="visible-count">
        {{ vm.visibleCount }} khóa học
      </p>

      @if (vm.isLoading) {
        <p>Đang tải...</p>
      }

      @if (vm.errorMessage) {
        <p role="alert">{{ vm.errorMessage }}</p>
      }

      @if (vm.emptyMessage) {
        <p>{{ vm.emptyMessage }}</p>
      }

      <section [class.grid]="vm.layout === 'grid'">
        @for (card of vm.cards; track card.id) {
          <article>
            <h3>{{ card.title }}</h3>

            @if (card.isSelected) {
              <strong>Đang chọn</strong>
            }
          </article>
        }
      </section>
    }
  `
})
export class CoursesPanelComponent {
  readonly vm$ = inject(Store).select(
    selectCoursesPageVm
  );
}
```

**Component không biết** danh sách nguồn nằm trong `courses.entities`, selectedId lưu thế nào hoặc preferences thuộc feature nào. Nó phụ thuộc vào **contract của `CoursesPageVm`**.

### 16.2. Fixture VM độc lập với selector logic

```ts
// courses-panel.component.spec.ts

import { TestBed } from '@angular/core/testing';
import {
  MockStore,
  provideMockStore
} from '@ngrx/store/testing';

import {
  CoursesPanelComponent
} from './courses-panel.component';
import {
  selectCoursesPageVm
} from './courses.selectors';
import {
  CoursesPageVm
} from './courses.vm';
import { C202 } from './courses.fixtures';

const mockVm: CoursesPageVm = {
  cards: [
    {
      id: 'C202',
      title: 'RxJS Operators',
      level: 'advanced',
      priceVnd: 180_000,
      isSelected: true
    }
  ],

  visibleCount: 1,
  selectedCourse: C202,
  isLoading: false,
  errorMessage: null,
  emptyMessage: null,
  canClearSelection: true,
  layout: 'grid'
};

describe('CoursesPanelComponent', () => {
  beforeEach(() => {
    TestBed.configureTestingModule({
      imports: [CoursesPanelComponent],
      providers: [
        provideMockStore({
          selectors: [
            {
              selector: selectCoursesPageVm,
              value: mockVm
            }
          ]
        })
      ]
    });
  });

  it('hiển thị VM mà MockStore cung cấp', () => {
    const fixture = TestBed.createComponent(
      CoursesPanelComponent
    );

    fixture.detectChanges();

    const text =
      fixture.nativeElement.textContent as string;

    expect(text).toContain('1 khóa học');
    expect(text).toContain('RxJS Operators');
    expect(text).toContain('Đang chọn');
  });
});
```

Không tạo `mockVm` bằng cách gọi `selectCoursesPageVm.projector(...)` rồi dùng chính output đó làm expected UI: component test nên **độc lập với logic selector**.

### 16.3. Thay selector bằng `overrideSelector`

```ts
it('cập nhật UI khi selector override thay đổi', () => {
  const fixture = TestBed.createComponent(
    CoursesPanelComponent
  );

  const store = TestBed.inject(MockStore);

  fixture.detectChanges();

  store.overrideSelector(
    selectCoursesPageVm,
    {
      ...mockVm,
      cards: [],
      visibleCount: 0,
      selectedCourse: null,
      isLoading: true,
      canClearSelection: false,
      layout: 'list'
    }
  );

  store.refreshState();
  fixture.detectChanges();

  const text =
    fixture.nativeElement.textContent as string;

  expect(text).toContain('Đang tải...');
  expect(text).toContain('0 khóa học');
});
```

**Nhớ `refreshState()`** khi cần phát lại state cho những consumers đang subscribe sau thay đổi override. Tùy pattern, bạn có thể giữ selector override trả về từ `overrideSelector` rồi gọi `setResult(...)`; cần đọc docs phiên bản NgRx dùng thật khi phối hợp nhiều overrides.

### 16.4. MockStore đang và không đang kiểm thử gì?

**Đang kiểm thử:**

- Component subscribe đúng `selectCoursesPageVm`.
- AsyncPipe/template hiển thị dữ liệu view model.
- UI branches loading/error/empty/selection hoạt động theo input.

**Không kiểm thử:**

- `selectVisibleCourses.projector` có lọc đúng không.
- NgRx memoization có giữ reference không.
- `selectCoursesPageVm` có nối đúng `courses.status` hay `preferences.layout` không.
- Reducer xử lý action đúng không.
- HTTP endpoint, request cancellation hoặc race conditions.

Một test chỉ sử dụng `overrideSelector(selectCoursesPageVm, mockVm)` **không được tuyên bố là đã kiểm thử logic selector tổng hợp**.

### 16.5. Có nên mock các selector con rồi kỳ vọng selector cha tự tính lại?

Không nên phụ thuộc vào behavior đó làm tiêu chí duy nhất. Khi override một selector con bằng MockStore, cách memoization và vị trí override có thể khiến selector cha không tự tái tính như một state tree thật.

Nếu muốn kiểm thử composition, gọi **selector đầy đủ trên `AppState`** hoặc dùng Store thật; nếu muốn kiểm thử component, override **selector cha mà component đọc**. Mỗi test một mục đích.

## 17. Projector test không chạy Effect và không cần async

Vì projector là hàm đồng bộ, ta không cần:

- `fakeAsync`/`tick` của Angular.
- `HttpTestingController`.
- `TestScheduler` của RxJS.
- `Actions` mock của NgRx Effects.
- `RouterTestingHarness`.
- `TestBed.configureTestingModule` khi chỉ gọi projector.

Ví dụ:

```ts
it('projector lọc query đồng bộ', () => {
  const result = selectVisibleCourses.projector(
    ['C202', 'C101', 'C303'],
    courseEntities,
    'ngrx',
    'advanced'
  );

  expect(result.map(course => course.id))
    .toEqual(['C303']);
});
```

Công việc ở đây chỉ là phép tính thuần trên arguments. Thêm fake timers/HTTP mocking không làm test chính xác hơn; nó làm phát sinh nhiều nguồn lỗi không liên quan.

### 17.1. Khi nào cần kiểm thử Effects?

Nếu UI có lệnh tải danh sách và `CoursesEffects` phải gọi HTTP, dispatch `loadSucceeded`/`loadFailed`, thì đó là **test Effects**: dùng mock Actions và API service hoặc `HttpTestingController` tùy scope.

Kết quả của Effect trở thành **state qua reducer**; selector sẽ đọc state ấy. Đừng đưa gọi HTTP vào projector chỉ vì test Effects muốn dễ thao tác.

### 17.2. Khi nào cần marble test?

Nếu một Effect dùng `switchMap` để hủy request cũ hoặc `debounceTime` cho tìm kiếm, marble test có thể kiểm tra thời điểm subscription/notification. Nhưng `selectCoursesPageVm.projector(...)` không có timing; thử nó bằng marble chỉ thêm độ phức tạp.

### 17.3. Khi nào cần Signal test?

NgRx `Store.selectSignal(selectCoursesPageVm)` hoặc `SignalStore` expose state dưới dạng Signals. Dữ liệu dẫn xuất vẫn cần đúng, nhưng việc Signal cập nhật/cleanup dưới lifecycle Angular cần TestBed/Signal tests đúng tầng. Projector test chỉ kiểm tra phép biến đổi dữ liệu, không kiểm tra Angular effects hay Signal scheduling.

## 18. `Store.select` và `Store.selectSignal` đọc cùng hợp đồng selector

Một selector thuần không cần hai bộ projector khác nhau cho Observable và Signal.

### 18.1. Observable consumer

```ts
export class CoursesComponent {
  private readonly store = inject(Store);

  readonly vm$ = this.store.select(
    selectCoursesPageVm
  );
}
```

### 18.2. Signal consumer

```ts
export class CoursesSignalComponent {
  private readonly store = inject(Store);

  readonly vm = this.store.selectSignal(
    selectCoursesPageVm
  );
}
```

Template dùng `vm()` đối với Signal hoặc `vm$ | async` đối với Observable. **Projector của `selectCoursesPageVm` vẫn như cũ**.

### 18.3. Test selector và test Signal khác gì?

- Test `selectCoursesPageVm.projector(cards,...)`: chỉ kiểm logic projection.
- Test `selectCoursesPageVm(appState)`: kiểm dependencies và memoization.
- Test `Store.selectSignal(selectCoursesPageVm)` trong Angular TestBed: kiểm Store/Signal wiring, cập nhật state và Signal consumer.
- Test component template: kiểm change detection/rendering.

NgRx `Store.selectSignal` trong các phiên bản hỗ trợ nhận selector, nhưng chi tiết scheduling có thể khác Observable. Không suy từ một projector pass rằng template lập tức cập nhật sau action mà không cần change detection.

## 19. NgRx Entity adapters và selectors chuẩn hóa

Nhiều dự án dùng `@ngrx/entity` thay vì tự quản lý `ids`/`entities`. Concept vẫn tương tự: entity adapter cung cấp selectors như `selectIds`, `selectEntities`, `selectAll`, `selectTotal` để dùng làm đầu vào cho các selectors dẫn xuất.

### 19.1. Tạo adapter minh họa

```ts
import {
  createEntityAdapter,
  EntityState
} from '@ngrx/entity';
import {
  createFeatureSelector,
  createSelector
} from '@ngrx/store';

interface CoursesEntityState extends EntityState<Course> {
  readonly query: string;
}

const coursesAdapter = createEntityAdapter<Course>({
  selectId: course => course.id,

  // Chọn sortComparer:false để adapter không
  // tự áp thứ tự sort ngoài ý định nghiệp vụ.
  sortComparer: false
});

const initialEntityState =
  coursesAdapter.getInitialState({
    query: ''
  });

// Map adapter selectors vào feature state ở root.
// CoursesEntityState của ví dụ này khác CoursesState mục 3.
const selectCoursesEntityState =
  createFeatureSelector<CoursesEntityState>(
    'courses'
  );

const entitySelectors =
  coursesAdapter.getSelectors(selectCoursesEntityState);
```

`entitySelectors.selectAll` có thể dùng trong một selector memoized tiếp theo. Ví dụ chỉ lấy những khóa học trình độ advanced:

```ts
const selectVisibleEntityCourses = createSelector(
  entitySelectors.selectAll,
  (courses): readonly Course[] =>
    courses.filter(course =>
      course.level === 'advanced'
    )
);
```

### 19.2. Chọn đúng tầng kiểm thử

Với `@ngrx/entity`:

- Test reducer dùng `adapter.upsertMany`/`setAll` khi muốn xác minh entity merge/order.
- Test adapter selectors nếu có cấu hình sortComparer/custom ID quan trọng; đừng lặp test nội bộ framework vô ích.
- Test **projector tự viết** khi thêm filter, selection hoặc view model.
- Test composition nếu adapter selectors được nối từ feature state/root state.

### 19.3. Tránh nhầm `selectTotal` với count sau filter

`entitySelectors.selectTotal` trả tổng entity trong state adapter, còn `visibleCount` của page VM là **số cards còn nhìn thấy sau filter**. Hai giá trị có thể khác. Với API phân trang, tổng từ server lại là một metadata khác. Đặt tên/kiểm thử đúng contract.

### 19.4. `sortComparer` có thể làm thứ tự thay đổi

Nếu adapter cấu hình `sortComparer`, `selectAll` có thể trả theo thứ tự sorted IDs của adapter. Projector của bạn không nên tự sort lại nếu không có yêu cầu. Trong test, xác định **order owner** là reducer/adapter hay projector, tránh hai tầng sắp xếp mâu thuẫn.

## 20. Selector factory cho tham số động thay vì props cũ

Đôi khi component cần selected entity **theo tham số `id` riêng** chứ không qua selectedId trong Store.

### 20.1. Selector factory

```ts
export const selectCourseById = (id: string) =>
  createSelector(
    selectCourseEntities,
    entities => entities[id] ?? null
  );
```

Sử dụng:

```ts
const selectC101 = selectCourseById('C101');

const course = selectC101(initialAppState);

expect(course?.title).toBe('Angular Signals');
```

### 20.2. Projector của factory

```ts
it('factory selector lookup đúng ID cố định', () => {
  const selector = selectCourseById('C202');

  expect(
    selector.projector(courseEntities)
  ).toEqual(C202);

  expect(
    selector(initialAppState)
  ).toEqual(C202);
});
```

Ở đây `id` là giá trị được **capture trong closure của selector factory**. Projector chỉ nhận `entities`.

### 20.3. Cache mỗi factory instance

`selectCourseById('C101')` mỗi lần gọi **tạo một selector mới** với cache memoization riêng. Nếu tạo selector factory lặp lại trong một template getter hoặc render path:

```ts
// Anti-pattern:
get courseSelector() {
  return selectCourseById(this.courseId);
}
```

có thể tạo nhiều selectors mới và mất lợi ích memoization. Tạo selector theo lifecycle ổn định của component, hoặc cân nhắc state/selector khác nếu tập IDs động rất lớn.

### 20.4. Vì sao tránh patterns `props` cũ?

Một số code NgRx cũ có `createSelector(..., (state, props) => ...)` và truyền props qua `store.select(selector, props)`. API/pattern này có lịch sử deprecated hoặc thay đổi theo phiên bản. Với code mới, ưu tiên **selector factory có tham số tường minh** và tham khảo hướng dẫn phiên bản NgRx đã pin.

Nếu ID thay đổi liên tục, có thể kết hợp một Observable ID với `switchMap` sang `store.select(selectCourseById(id))` hoặc thiết kế một selector nhận ID từ state. Quan trọng là **chọn một nguồn ID rõ ràng**, không tạo selectors ở mỗi lần change detection một cách vô ý.

## 21. Cấu trúc test suite để không bỏ sót cấp độ

Một bộ kiểm thử hiệu quả có thể chia theo mục tiêu:

| Tầng | Đối tượng | Tool | Lỗi muốn bắt |
| --- | --- | --- | --- |
| 1 | `selectVisibleCourses.projector` | Jasmine thuần | Filter, order, missing IDs |
| 2 | `selectSelectedCourse/projector` | Jasmine thuần | Selected null/ID missing |
| 3 | `selectCourseCards.projector` | Jasmine thuần | Card mapping, selected flag |
| 4 | `selectCoursesPageVm.projector` | Jasmine thuần | Status, error, empty, count |
| 5 | `selectCoursesPageVm(appState)` | Jasmine thuần | Feature key, input composition |
| 6 | Selector memoization | Jasmine thuần | Reference ổn định theo inputs |
| 7 | Root Store + reducers | `provideStore` | Action/reducer/selector flow |
| 8 | Component consumer | `provideMockStore` | Template nhận VM/AsyncPipe |
| 9 | Effect/HTTP | Mock Actions/API, HttpTestingController | Request/concurrency/error |
| 10 | User journey | Component/E2E | Nhiều màn hình/vòng đời |

Đừng dùng một test thật nặng cho tất cả. Projector test nên chạy nhanh và lỗi rõ; integration test chỉ bổ sung những đảm bảo thực sự cần.

### 21.1. Tổ chức files minh họa

```text
courses/
├── courses.models.ts
├── courses.vm.ts
├── courses.fixtures.ts
├── courses.actions.ts
├── courses.reducer.ts
├── preferences.reducer.ts
├── courses.selectors.ts
├── courses.selectors.spec.ts
├── courses-store-integration.spec.ts
├── courses-panel.component.ts
└── courses-panel.component.spec.ts
```

Đây là gợi ý tổ chức ví dụ, không phải convention Angular bắt buộc. Trong dự án lớn, nên gom fixtures/test helpers hợp lý, nhưng không để thư viện test trở thành dependency của production source.

### 21.2. Không tạo selector logic thứ hai trong test

Nếu projector trong source đã có helper `normalizeQuery`, test có thể sử dụng dữ kiện đầu vào để xác minh output, nhưng **không** copy toàn bộ thuật toán normalize+filter sang test chỉ để tính expected. Khi source và test cùng copy một bug, test sẽ xanh giả.

## 22. Đánh giá correctness và performance riêng biệt

Một selector có thể **đúng logic nhưng hiệu năng kém** hoặc **memoize tốt nhưng sai nghiệp vụ**. Hai loại test phục vụ hai câu hỏi khác nhau.

### 22.1. Correctness: chính sách dữ liệu

Ví dụ `query='  ANGULAR  '` + level `all` phải ra C101; `status='error'` + cards=[] không được hiển thị “Không có kết quả”. Đây là **hợp đồng sản phẩm**.

### 22.2. Memoization: tránh projection không cần thiết

Với inputs ổn định, `createSelector` tái sử dụng result. Nhưng một reducer tạo `ids=[...ids]` trên mọi action vô can sẽ làm thay reference và có thể khiến projector chạy lại.

Test memoization nên dùng **state objects mới nhưng input selector values thật sự giống nhau**, rồi so reference của output. Đừng trộn assertion performance với logic snapshot theo cách làm test dễ flaky.

### 22.3. Đừng mutate array được memoize

```ts
// SAI: có thể biến đổi mảng thuộc state.
const bad = createSelector(
  selectCourseIds,
  ids => ids.reverse()
);
```

`reverse` và `sort` mutate array tại chỗ. Nếu reducer/share state vô tình bị mutate, memoizer có thể thấy **reference không đổi** và trả output đã stale, hoặc nhiều consumers quan sát thứ tự sai.

Sửa bằng copy:

```ts
const safe = createSelector(
  selectCourseIds,
  ids => [...ids].reverse()
);
```

Cũng nên tránh lưu trực tiếp các mutable Date, Map, Set trong state nếu không có policy immutable/serialization rõ.

### 22.4. Tránh selector làm việc quá nặng

Một projector:

- Lọc toàn bộ hàng chục nghìn entities.
- Format hàng nghìn tiền tệ bằng `Intl.NumberFormat` mới mỗi lần.
- Sort với comparator phức tạp.
- Group dữ liệu nhiều tầng.

có thể gây độ trễ nếu inputs thay đổi thường xuyên. Nên đo thực tế, memoize/chuẩn hóa dữ liệu đúng tầng, hoặc giới hạn dữ liệu UI bằng pagination/virtualization. Unit test correctness không thay profile performance.

### 22.5. Giá/locale formatting trong view model

Ví dụ VM giữ `priceVnd:number`, để UI format bằng Angular CurrencyPipe hoặc adapter chuyên dụng. Nếu đưa format string vào projector, phải test **locale/currency/Intl environment** rõ ràng, vì ký tự khoảng trắng/biểu tượng tiền có thể khác runtime.

Đối với phép tính tiền quan trọng, không sử dụng formatted string làm nguồn sự thật cho số học.

## 23. Những anti-pattern trong kiểm thử selectors

### 23.1. Gọi projector với root state thay vì values

```ts
// SAI khi selector nhận (ids, entities, query, level):
selectVisibleCourses.projector(appState);
```

Dùng đúng bốn arguments theo thứ tự input selectors, hoặc gọi `selectVisibleCourses(appState)` để kiểm composition.

### 23.2. Chỉ test projector, không test composition

Logic lọc có thể đúng nhưng `selectQuery` đọc nhầm feature key. Thêm ít nhất một test root state đầy đủ.

### 23.3. Chỉ override selector cha trong MockStore rồi gọi là selector test

`provideMockStore({selectors:[{selector:selectCoursesPageVm,value:mockVm}]})` bỏ qua projector thật. Đây là **consumer test**, không phải phép kiểm chứng composition.

### 23.4. Test cùng reference ở hai lần gọi projector

`projector` không qua memoizer. So `toBe` cho hai array mới của projector là sai mục tiêu. Dùng selector đầy đủ để test memoization.

### 23.5. Dùng `toEqual` duy nhất khi order quan trọng

`expect(result.length).toBe(3)` hoặc `expect(result).toContain(C101)` có thể bỏ qua sai thứ tự. Khi order thuộc contract, assert danh sách IDs **theo thứ tự**.

### 23.6. Mutable fixtures bị dùng lại

Nếu một test `push` vào `ids` rồi không khôi phục, test sau có thể fail tùy thứ tự. Dùng spread/immutable fixture, freeze khi kiểm mutation.

### 23.7. Không kiểm tra missing entity

`ids.map(id=>entities[id])` có thể tạo `undefined`. Template dễ lỗi khi đọc `course.title`. Test chính sách thiếu entity.

### 23.8. Mutate state trong selector

Một selector gọi `sort`/`reverse` trực tiếp trên state hoặc dispatch action trong projector vi phạm pure read path. Sửa ở projection hoặc reducer.

### 23.9. Xem empty array là lỗi HTTP

`status='success', cards=[]` là success rỗng; `status='error'` là failure, dù dữ liệu rỗng. VM phải phân biệt.

### 23.10. Test lỗi mà không kiểm emptyMessage

Nếu UI vừa hiện error vừa hiện “Không có kết quả”, test chỉ assert `errorMessage` có thể không phát hiện. Assert đồng thời `emptyMessage===null` trong error case.

### 23.11. Dùng selected ID như entity object không thể null

ID đã bị xóa hoặc chưa tải có thể lookup thành `undefined`. Projector nên trả `null` theo hợp đồng và test rõ. Với null, template dễ dùng optional chaining.

### 23.12. Nhầm count đã lọc với total server

`visibleCount=cards.length` không phải tổng record trong database. Không test `visibleCount=totalCount` nếu API phân trang.

### 23.13. Dùng mutable `props` object chung cho nhiều selector instances

Khi dùng tham số động, nên tạo selector factory với ID ổn định hoặc nhận ID từ state. Đừng để shared mutable props khiến memoization và concurrent components lẫn nhau.

### 23.14. Snapshot VM quá lớn mà thiếu assertions có ý nghĩa

Một snapshot 200 field có thể đổi khi UI refactor và không chỉ ra nguyên nhân. Ưu tiên assertions về lọc, thứ tự, selection, error/empty, count và layout.

### 23.15. Assert chính xác string tiền tệ mà không cố định locale

`Intl.NumberFormat` phụ thuộc runtime/locale. Nếu format là trách nhiệm UI, test rendering phù hợp và kiểm tra ký hiệu/format theo môi trường đã định nghĩa.

### 23.16. Đưa async/HTTP vào projector test

Không cần mock HttpClient hoặc fake timers để gọi hàm thuần. Test chậm hơn nhưng không có coverage ý nghĩa mới.

### 23.17. Không test layout từ feature khác

Selector tổng hợp có thể đọc `preferences.layout` qua input selector sai. Một test trực tiếp projector chỉ có layout argument sẽ không bắt được sai key. Root-state composition test mới có ích.

### 23.18. Quên test reference stability khi app dựa vào memoization

Nếu performance của view phụ thuộc reference ổn định, cần một vài test memoization đúng. Nhưng đừng dùng `.projector` để test tính năng ấy.

### 23.19. Tạo selector mới ở mỗi render

Selector factory gọi trong template getter khiến mất cache và tạo object mới liên tục. Tạo selector một lần theo component lifecycle hoặc dùng một selector đã được định nghĩa ổn định.

### 23.20. Quên phiên bản NgRx của dự án

`createSelector`, `createFeatureSelector`, `createFeature`, `provideStore`, `provideMockStore` có thể có typing/migration differences. Không dùng `as any` để che errors thay vì đối chiếu docs và package versions.

## 24. Bài tập thực hành: từ projectors đến trang hoàn chỉnh

Thiết kế trang khóa học với dữ kiện **cố định của bài học**. Không dùng dữ liệu sản phẩm thật hoặc một backend tự suy đoán.

### 24.1. Dữ liệu nguồn

| ID | Title | Level | Giá |
| --- | --- | --- | ---: |
| C101 | Angular Signals | basic | 250.000 VND |
| C202 | RxJS Operators | advanced | 180.000 VND |
| C303 | NgRx State | advanced | 300.000 VND |

State ban đầu:

```ts
const initial: AppState = {
  courses: {
    ids: ['C202', 'C101', 'C303'],
    entities: { C101, C202, C303 },
    query: '',
    levelFilter: 'all',
    selectedId: null,
    status: 'idle',
    error: null
  },
  preferences: {
    layout: 'list'
  }
};
```

Hợp đồng cần kiểm thử:

- `selectVisibleCourses` lọc theo query/level, giữ `ids` order và bỏ missing entities.
- `selectSelectedCourse` lookup entity hoặc null.
- `selectCourseCards` gắn `isSelected` theo `selectedId`.
- `selectCoursesPageVm` ghép cards, selected, status, error và layout.
- `emptyMessage` chỉ hiển thị khi `status='success'` và cards rỗng.
- `errorMessage` chỉ hiển thị khi `status='error'`.
- `visibleCount` là số cards **đã lọc**.

Mỗi ca A–M **độc lập**, tạo state/fixtures phù hợp ngay trong test. Không cộng counts của ca trước vào ca sau.

### 24.2. Ca A — query rỗng giữ order

Gọi projector với `ids=['C202','C101','C303']`, query rỗng và level all.

**Kỳ vọng:** C202, C101, C303 theo đúng thứ tự. Không sort giá.

### 24.3. Ca B — query có khoảng trắng/chữ hoa

Gọi `selectVisibleCourses.projector(...)` với `query='  ANGULAR  '` và level all.

**Kỳ vọng:** chỉ C101. Không chấp nhận C202 hoặc C303.

### 24.4. Ca C — level advanced

Input query rỗng, level advanced.

**Kỳ vọng:** C202, C303. Giá giữ nguyên 180.000 và 300.000 VND; projector không tự format string.

### 24.5. Ca D — filter kết hợp không có kết quả

Input query `rxjs`, level basic.

**Kỳ vọng:** `[]`. Bài này chỉ tính projector; nếu status của state success thì VM có empty message, nhưng projector visibleCourses tự nó không biết status.

### 24.6. Ca E — ID bị thiếu entity

Input `ids=['C202','C404','C101']`, entities không có C404.

**Kỳ vọng:** C202, C101; không chứa `undefined`, không làm mutate source map.

### 24.7. Ca F — selected ID không tồn tại

`selectSelectedCourse.projector(entities,'C404')` và trường hợp null.

**Kỳ vọng:** cả hai là `null`. VM dùng selected null và `canClearSelection=false`.

### 24.8. Ca G — cards với selection

VisibleCourses = C202, C101; selectedId=C202.

**Kỳ vọng:** hai cards, cờ `isSelected` lần lượt true/false, card C202 giữ `priceVnd=180000`.

### 24.9. Ca H — loading/empty/error

Ba phép gọi `selectCoursesPageVm.projector(...)` độc lập:

1. Cards rỗng, status loading.
2. Cards rỗng, status success.
3. Cards rỗng, status error với message `'HTTP 503'`.

**Kỳ vọng:** 1 chỉ isLoading true, không empty/error; 2 empty message nhưng không error; 3 error message nhưng không empty.

### 24.10. Ca I — selected item bị filter khỏi danh sách

SelectedId=C202, nhưng query `angular` làm visibleCourses chỉ chứa C101.

**Kỳ vọng:** cards C101 với `isSelected=false`; `selectedCourse` vẫn C202 và `canClearSelection=true` theo policy bài học.

### 24.11. Ca J — root composition qua hai features

Root state với query `rxjs`, level advanced, selected C202, status success, preferences layout grid.

**Kỳ vọng:** VM có một card C202 selected, layout grid, count=1. Thử đổi sai feature key `preferences` để hiểu tại sao projector-only test không bắt lỗi này.

### 24.12. Ca K — memoization theo reference

1. Gọi `selectVisibleCourses(rootA)`.
2. Tạo `rootB` là object root mới chỉ thay `preferences.layout`, còn inputs visibleCourses giữ nguyên references/values.
3. Gọi `selectVisibleCourses(rootB)`.
4. Gọi `selectCoursesPageVm` với rootA và rootB.

**Kỳ vọng:** visibleCourses giữ cùng reference, VM layout thay và VM object đổi; cards có thể cùng reference.

### 24.13. Ca L — MockStore component test

Component đọc `selectCoursesPageVm` và hiển thị visibleCount, title, selection, loading/error/empty.

1. Override selector bằng VM có C202 selected.
2. Render và assert C202 + “Đang chọn”.
3. Override bằng VM loading rỗng, `refreshState` và detectChanges.
4. Assert text “Đang tải...” xuất hiện.

**Kỳ vọng:** đây là test **component consuming VM**, không tuyên bố projector đã được test.

### 24.14. Ca M — reducer/Store integration

1. Cấu hình `provideStore({ courses: coursesReducer, preferences: preferencesReducer })`.
2. Dispatch queryChanged `'rxjs'`, levelFilterChanged advanced, selectionChanged C202.
3. Dispatch loadSucceeded với C101/C202/C303.
4. Dispatch preferences layoutChanged grid.
5. Lấy một giá trị từ `store.select(selectCoursesPageVm)`.

**Kỳ vọng:** một card C202, selected true, layout grid, isLoading false, error null. Không cần HTTP vì bạn đang test reducer/selector composition, không test Effect.

### 24.15. Các yêu cầu tự hoàn thiện

1. Định nghĩa types `Course`, `CoursesState`, `PreferencesState`, `AppState` và `CoursesPageVm`.
2. Viết input selectors theo đúng keys `courses` và `preferences`.
3. Viết các projectors thuần, không mutate source.
4. Viết projector tests A–I, bao gồm empty/error/missing ID.
5. Viết test J để xác nhận root composition qua hai features.
6. Viết test K chỉ kiểm memoization **ở selector đầy đủ**.
7. Dùng `provideMockStore` cho component test L.
8. Dùng reducer thật + `provideStore` cho integration M.
9. Chỉ dùng `HttpTestingController` nếu thêm API/Effect scope riêng.
10. Giải thích ít nhất ba điểm khác nhau giữa `projector`, `selectCoursesPageVm(appState)` và `MockStore.overrideSelector(...)`.

### 24.16. Bảng tự đối chiếu

| Ca | Đầu vào/behavior | Kết quả |
| --- | --- | --- |
| A | Query rỗng, all | C202, C101, C303 |
| B | Query `'  ANGULAR  '` | C101 |
| C | Level advanced | C202, C303 |
| D | `rxjs` + basic | Rỗng |
| E | Missing entity C404 | C202, C101 |
| F | Selected C404/null | SelectedCourse=null |
| G | Cards C202/C101, selected C202 | true/false; 180.000 VND cho C202 |
| H | Loading/success/error với [] | Không empty khi loading/error; empty khi success |
| I | Selected C202 nhưng filter chỉ thấy C101 | Card C101 không selected; selectedCourse C202 |
| J | Root courses + preferences | C202 selected, layout grid |
| K | Chỉ thay layout | visibleCourses reference giữ; VM thay layout |
| L | MockStore override VM | UI nhận đúng contract, không test projector |
| M | Dispatch reducers thật | VM đúng sau actions |

Đối chiếu từng ca riêng; không lấy giá C202 cộng giá C303 vì đề này **không yêu cầu tính doanh thu**. Các con số chỉ dùng để phát hiện card mapping sai.

## 25. Checklist review test selector và view model

- [ ] Xác định rõ đâu là **input selectors**, đâu là **projector** và đâu là selector composite.
- [ ] Gọi `selector.projector(...)` với đúng **số lượng/thứ tự** arguments.
- [ ] Test expected độc lập với logic projector đang kiểm.
- [ ] Projector thuần, không dispatch, HTTP, subscription hay mutate state.
- [ ] Test query trim/case-insensitive theo hợp đồng rõ ràng.
- [ ] Test filter level và kết hợp query+level.
- [ ] Test order theo IDs, không chỉ length hoặc `toContain`.
- [ ] Test missing entity không phát `undefined`.
- [ ] Test selectedId null/missing và selection ngoài filter nếu policy cho phép.
- [ ] Test `isSelected` không làm mutate entity.
- [ ] Test count là số items **sau lọc**, không nhầm total server.
- [ ] Test success rỗng khác error rỗng.
- [ ] Test error message fallback nếu status error và string rỗng.
- [ ] Test loading không tự báo empty.
- [ ] Test root composition qua các feature keys thực.
- [ ] Test layout thay nhưng visibleCourses inputs không đổi.
- [ ] Không kỳ vọng `.projector` memoize; test bằng selector đầy đủ.
- [ ] Reducers giữ state immutable, tạo reference mới cho phần thực sự đổi.
- [ ] Không tạo selector factory lặp lại mỗi render.
- [ ] Nếu dùng `@ngrx/entity`, phân biệt adapter order và filter order.
- [ ] MockStore tests chỉ kiểm consumer khi selector được override.
- [ ] Integration Store tests dùng reducer thật khi muốn chứng minh action → VM.
- [ ] Không cần HTTP/Router/fakeAsync cho projector test đồng bộ.
- [ ] Test framework/tooling phù hợp Angular/NgRx version thật.
- [ ] Fixtures độc lập, không bị mutation giữa tests.
- [ ] Assertions có ý nghĩa nghiệp vụ, không chỉ snapshot một object lớn.
- [ ] Không cho raw server errors/secrets lọt vào UI view model.
- [ ] Nếu dữ liệu nhiều pages/query, không giả định visibleCount là total database.
- [ ] Tách kiểm thử logic selector khỏi Effects, HTTP và component lifecycle.
- [ ] Phân biệt file Markdown hoàn chỉnh về kỹ thuật với code đã chạy test trong dự án.

## 26. Nguồn tham khảo và phạm vi phiên bản

Các ví dụ sử dụng API chính thức của NgRx và Angular:

- [NgRx Store — Selectors](https://ngrx.io/guide/store/selectors)
- [NgRx Store — Testing](https://ngrx.io/guide/store/testing)
- [NgRx Store — Reducers](https://ngrx.io/guide/store/reducers)
- [NgRx Store — Actions](https://ngrx.io/guide/store/actions)
- [NgRx Entity — Overview](https://ngrx.io/guide/entity)
- [NgRx Store — API](https://ngrx.io/api/store)
- [Angular — Component Testing](https://angular.dev/guide/testing/components-basics)
- [Angular — Signals](https://angular.dev/guide/signals)

NgRx và Angular phát triển liên tục. `createFeatureSelector`/`createSelector`, `provideStore`, `provideMockStore`, `MockStore.overrideSelector` và `Store.selectSignal` nên được đối chiếu với **các package versions đã pin** trước khi sử dụng trong ứng dụng. Test code trong tài liệu là ví dụ độc lập, **chưa được chạy build/TestBed/Jasmine trong repository thực tế**.

Các ID và dữ liệu C101/C202/C303 là fixtures minh họa. Khi chuyển snippets vào một source file, hãy gom imports/exports và nối modules thật theo cấu trúc dự án; nếu dùng NgRx `createFeature` có generated selectors hoặc adapter selectors, điều chỉnh tên nguồn đúng với feature đang triển khai. Kiểm tra nội dung chuyên sâu và loại bỏ trùng lặp trong kho bài thuộc bước QA tiếp theo.

## Ghi nhớ

- **Projector là phép biến đổi thuần giữa input selector values và output**. Gọi `selector.projector(...)` để test logic cục bộ nhanh và chính xác.
- **Projector không tự kiểm tra feature keys và memoization**. Gọi selector đầy đủ với `AppState` để kiểm wiring, dùng reference assertions có mục đích để kiểm caching.
- **Selector composition tạo view model** từ danh sách entities, filter, selectedId, status, error và preferences; UI không cần sao chép các phép tính vào component.
- **Empty state phải xét cả status**: `success + []` khác `error + []` và `loading + []`.
- **Immutable fixtures và reducer updates** giữ memoization đáng tin và ngăn selector làm biến đổi state.
- **`provideMockStore` phù hợp để test component tiêu thụ VM**, nhưng override selector bỏ qua projector logic. Muốn kiểm logic, test projectors/composition thật.
- **`provideStore` với reducer thật** xác minh đường đi action → reducer → selector → VM mà không cần HTTP.
- **Thứ tự `ids`, missing entities, null selection và stale error** là các edge cases cần assertions tường minh, không chỉ kiểm số lượng.
- **Tách đúng tầng kiểm thử** giúp nhanh, rõ lỗi và tránh dùng HTTP/timers khi chỉ kiểm hàm selector đồng bộ.
