# Chẩn đoán update thừa từ comparator, reference và selector

Một trang quản lý khóa học Angular có 5.000 bản ghi. Khi người dùng gõ vào ô tìm kiếm, danh sách cần lọc lại. Nhưng khi một HTTP request **không liên quan** đổi trạng thái `loading`, hàm lọc cũng chạy lại, component con bị kiểm tra, thậm chí các DOM rows bị tạo lại. Nhìn bên ngoài, giao diện không đổi; trong Profiler, CPU và thời gian render vẫn tăng. Trường hợp khác còn nguy hiểm hơn: lập trình viên thêm comparator “chống update thừa” chỉ so `id`, khiến tiêu đề mới của khóa học **không xuất hiện**.

Bài **“Chẩn đoán update thừa từ comparator, reference và selector”** thuộc chương **Hiệu năng và chẩn đoán** của module **ANGULAR_REACTIVE_PROGRAMMING**. Trong module này, **Signals** mô tả trạng thái hiện hành và giá trị suy ra, **RxJS** điều phối những luồng sự kiện/bất đồng bộ, còn **NgRx** tổ chức action, reducer, selector và Effects. Việc chẩn đoán cần nhìn xuyên cả ba tầng: vì sao có một update, nó kéo theo tính toán nào, và giao diện thật sự phải làm việc gì.

**Nguyên tắc chính:** tối ưu không phải là “ngăn mọi emission”. Phải giữ **mọi thay đổi có ý nghĩa** (dữ liệu, error, version, hành động retry), đồng thời tránh công việc lặp khi trạng thái không liên quan thay đổi. Comparator sai có thể làm ứng dụng nhanh hơn vì đã **bỏ mất dữ liệu hợp lệ** — đó là lỗi correctness, không phải tối ưu.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt request trùng, Observable emission thừa, state write thừa, selector projector chạy lại, computed recalculation, component được kiểm tra và DOM node bị thay thế.
2. Đọc và giải thích equality mặc định của Signals, `distinctUntilChanged` của RxJS, memoization của NgRx `createSelector` và hành vi `OnPush`.
3. Phát hiện mutation cùng reference làm update **bị mất**, cũng như tạo object/array mới không cần thiết làm update **bị phát dư**.
4. Thiết kế reducer bất biến có structural sharing; giữ reference cũ cho phần không đổi và return nguyên state khi action không tạo thay đổi.
5. Chia selector theo input thực sự phụ thuộc, tránh gọi `filter/map/sort` trên toàn feature state khi chỉ `loading` đổi.
6. Đặt comparator trên đúng boundary với các field mang ý nghĩa nghiệp vụ; tránh lọc mất retry, error hoặc revision.
7. Dùng `computed`/`withComputed` thay tính toán tốn kém ngay trong template, không tạo writable state copy.
8. Biết vai trò riêng của `@for track`, `AsyncPipe`, `Store.selectSignal`, `ChangeDetectionStrategy.OnPush` và `shareReplay`.
9. Đo thời gian, số lần projector chạy, emissions, số lượt check và DOM identity bằng những bài test/chẩn đoán có thể tái lập.
10. Đánh giá tối ưu bằng **bằng chứng trước–sau**, bao gồm correctness, chi phí comparator, tài nguyên giữ lại và khả năng stale data.

## 1. Trước hết, “update thừa” là update ở tầng nào?

~~~mermaid
flowchart LR
    I["User / Router / HTTP event"]
    R["RxJS emissions"]
    A["Action / Reducer"]
    S["NgRx selector"]
    G["Signal / computed"]
    C["Angular change detection"]
    D["DOM updates / paint"]
    I --> R --> A --> S --> G --> C --> D
~~~

**Một lần event không nhất thiết bằng một lần render.** Một event có thể bị lọc trước khi gọi HTTP; một action có thể được reducer bỏ qua; một state object mới có thể vẫn giữ array cũ; một selector có thể không chạy projector nếu input reference không đổi; một Signal có thể không invalidated nếu giá trị được coi là bằng nhau; một component có thể được check nhưng DOM không thay đổi.

| Hiện tượng | Dấu hiệu đo | Ý nghĩa chính |
| --- | --- | --- |
| HTTP trùng | Network có hai GET cùng logical query | Công việc mạng/parse thừa |
| Emission thừa | `tap` ghi hai values tương đương | Có thể làm downstream operators chạy |
| Reducer cập nhật dư | `nextState !== previousState` dù không có khác biệt nghiệp vụ | Reference của feature đổi |
| Selector projector chạy lại | Counter trong projector tăng | Tính lại derived state, có thể lọc/sort thừa |
| Signal computed tính lại | Counter trong computation tăng sau read | Dependency bị invalidated hoặc đổi |
| Component check | `ngDoCheck`/Profiler tăng | Angular đã kiểm tra view, chưa chắc DOM đổi |
| DOM node bị tạo lại | Reference của `li`/component instance thay | Có thể mất focus/state và tốn dựng node |
| Paint/layout tốn CPU | Chrome Performance trace | Chi phí trình duyệt thực tế |

**Không kết luận “Angular render lại toàn bộ danh sách” chỉ vì `ngDoCheck` tăng**. Angular có thể kiểm tra binding nhưng không thay DOM node. Ngược lại, DOM có thể thay nhiều vì key của `@for` không ổn định dù selector đã memoize.

## 2. Quy trình chẩn đoán có thứ tự

Trước khi thêm `distinctUntilChanged` hay comparator mới:

1. **Định nghĩa vấn đề đo được:** người dùng thấy lag khi gõ? CPU tăng khi `loading` đổi? Network phát GET trùng? Focus nhảy khi sắp xếp?
2. **Tái hiện trong điều kiện cố định:** cùng tập dữ liệu, cùng query, cùng build/profile mode, cùng đường đi tương tác.
3. **Ghi baseline:** số HTTP, số lần projector, số lần computed tính, số check component, DOM node được giữ/tạo và thời gian tương tác.
4. **Tìm boundary đầu tiên xuất hiện công việc dư:** từ event tới RxJS, reducer, selector, Signal, template.
5. **Đặt một giả thuyết:** ví dụ `loadingSet(true)` tạo feature state mới và selector đang lọc theo **toàn bộ feature**.
6. **Chỉ sửa một nguyên nhân:** đổi input selectors hoặc giữ reference; không cùng lúc thêm debounce, comparator sâu và OnPush vì khó xác định tác dụng.
7. **Test correctness lẫn performance:** thay title, retry cùng ID, đảo thứ tự, response stale và error vẫn hoạt động?
8. **Đo lại trước–sau:** workload tương đương, nhiều lượt đo, chú ý warmup và noise của CI/browser.

### Bảng phân biệt tính chất bất biến và mục tiêu tối ưu

| Điều đúng cần giữ | Điều có thể tối ưu |
| --- | --- |
| Course mới thay title thì UI phải thấy title mới | Selector không lọc lại khi `loading` đổi |
| User bấm Refresh cùng query phải gửi request mới | Route emit lại cùng ID liên tiếp có thể bỏ |
| State store không bị mutate tại chỗ | Action no-op nên trả state cũ |
| Mỗi row phải gắn đúng Course ID khi reorder | DOM row nên được tái sử dụng theo ID |
| Lỗi API phải tới UI | Comparator không được bỏ trường `error` |
| Request A1 cũ không ghi đè A2 | Không tạo thêm derived array khi input không đổi |

## 3. Mô hình dữ liệu dùng xuyên bài

Ứng dụng minh họa quản lý khóa học:

~~~typescript
// catalogue.model.ts
export interface Course {
  readonly id: string;
  readonly title: string;
  readonly category: string;
  readonly price: number;
  readonly revision: number;
}

export interface CatalogueState {
  readonly courses: readonly Course[];
  readonly query: string;
  readonly category: string | null;
  readonly loading: boolean;
  readonly error: string | null;
}

export const initialCatalogueState: CatalogueState = {
  courses: [],
  query: '',
  category: null,
  loading: false,
  error: null
};

export const initialCourses: readonly Course[] = [
  {
    id: 'a',
    title: 'Angular Signals',
    category: 'frontend',
    price: 100,
    revision: 1
  },
  {
    id: 'b',
    title: 'RxJS Streams',
    category: 'frontend',
    price: 80,
    revision: 1
  },
  {
    id: 'c',
    title: 'Database Fundamentals',
    category: 'backend',
    price: 90,
    revision: 1
  }
];
~~~

Trong ví dụ, `revision` giúp phân biệt một Course mới hơn dù `id` không đổi. Các trường `title/category/price` đều có thể ảnh hưởng UI/filter. Vì vậy comparator chỉ so `id` sẽ là **không đủ** cho phần lớn view của bài.

### Workload baseline giả định để thảo luận

~~~text
T0  courses = [a,b,c], query = 'angular', loading = false
T1  loading = true
T2  loading = false
T3  course b nhận title mới và revision=2
T4  query được emit lại 'angular' từ một nguồn khác
T5  user chủ động bấm Refresh với cùng query
~~~

T1/T2 **không** cần lọc lại nếu `courses/query/category` không đổi. T3 phải làm derived list và view liên quan thấy dữ liệu mới. T4 có thể dedupe như input query state; T5 **không** được bỏ vì đó là user intent refresh.

## 4. Reference identity: cùng nội dung không đồng nghĩa cùng object

JavaScript so sánh primitive theo giá trị, còn array/object thường được so theo identity tham chiếu:

~~~typescript
const first = [{ id: 'a' }];
const second = [{ id: 'a' }];
const third = first;

console.log(first === second); // false
console.log(first === third);  // true

console.log(Object.is('a', 'a')); // true
console.log(Object.is(NaN, NaN)); // true
~~~

Angular Signals mặc định sử dụng phép so sánh theo semantics `Object.is`. RxJS `distinctUntilChanged` mặc định sử dụng strict equality `===`; khác biệt nhỏ với `NaN` không phải vấn đề lớn nhất ở đây. Điều quan trọng nhất trong state object là **cùng nội dung có thể mang tham chiếu mới**, và **cùng tham chiếu có thể đã bị mutate**.

### Hai mặt của một bug

~~~typescript
import { signal } from '@angular/core';

const state = signal({
  courses: [...initialCourses],
  loading: false
});

const old = state();
state.set({ ...old, loading: false });
// Object root mới dù không có khác biệt nghiệp vụ.

const previousCourses = state().courses;
const mutable = previousCourses as Course[];
mutable.push({
  id: 'd', title: 'Unsafe mutation',
  category: 'frontend', price: 50, revision: 1
});
state.set(state());
// Root reference vẫn cũ; có nguy cơ không invalidated.
// Array riêng của snippet này tránh mutate fixture initialCourses.
~~~

Hai đoạn là **phản ví dụ**, không dùng trong production. `readonly` của TypeScript không tạo runtime deep-freeze; cast có thể vượt qua và thay dữ liệu đang được chia sẻ giữa components.

### Invariant về reference có thể kiểm thử

- Nếu action không đổi dữ liệu, trả **cùng reference** (no-op).
- Nếu một Course thay title, tạo object mới cho Course ấy và array mới chứa nó.
- Những Course không đổi có thể được giữ nguyên reference.
- Nếu chỉ loading đổi, giữ nguyên `courses` array reference.

Đây là **structural sharing**: copy phần cần thay, chia sẻ phần còn lại. Nó giúp selectors, Signals và các component con nhận diện thay đổi chính xác mà không phải chạy deep compare tốn kém.

## 5. Reducer bất biến: gốc rễ của selector memoization

Trong NgRx, reducer nên trả một state mới **khi có thay đổi thật**, nhưng không làm mới mọi cấu trúc con tùy tiện.

~~~typescript
// catalogue.actions.ts
import {
  createActionGroup, props
} from '@ngrx/store';
import { Course } from './catalogue.model';

export const CatalogueActions = createActionGroup({
  source: 'Catalogue Page',
  events: {
    'Query Changed': props<{ query: string }>(),
    'Category Changed': props<{ category: string | null }>(),
    'Loading Changed': props<{ loading: boolean }>(),
    'Course Upserted': props<{ course: Course }>(),
    'Load Failed': props<{ message: string }>()
  }
});
~~~

~~~typescript
// catalogue.reducer.ts
import { createReducer, on } from '@ngrx/store';
import {
  CatalogueState, Course, initialCatalogueState
} from './catalogue.model';
import { CatalogueActions } from './catalogue.actions';

function sameCourse(a: Course, b: Course): boolean {
  return a.id === b.id &&
    a.title === b.title &&
    a.category === b.category &&
    a.price === b.price &&
    a.revision === b.revision;
}

export const catalogueReducer = createReducer(
  initialCatalogueState,

  on(CatalogueActions.queryChanged, (state, { query }) => {
    const normalized = query.trim();
    if (normalized === state.query) return state;
    return { ...state, query: normalized };
  }),

  on(CatalogueActions.categoryChanged,
    (state, { category }) => {
      if (state.category === category) return state;
      return { ...state, category };
    }
  ),

  on(CatalogueActions.loadingChanged,
    (state, { loading }) => {
      if (state.loading === loading) return state;
      return { ...state, loading };
    }
  ),

  on(CatalogueActions.courseUpserted,
    (state, { course }) => {
      const index = state.courses.findIndex(
        item => item.id === course.id
      );

      if (index === -1) {
        return {
          ...state,
          courses: [...state.courses, { ...course }]
        };
      }
      const existing = state.courses[index];
      if (sameCourse(existing, course)) return state;

      const nextCourses = state.courses.map(item =>
        item.id === course.id ? { ...course } : item
      );
      return { ...state, courses: nextCourses };
    }
  ),

  on(CatalogueActions.loadFailed,
    (state, { message }) => {
      const normalized = message.trim() ||
        'Không tải được dữ liệu.';
      if (!state.loading && state.error === normalized) {
        return state;
      }
      return {
        ...state,
        loading: false,
        error: normalized
      };
    }
  )
);
~~~

**Giới hạn ví dụ:** action `courseUpserted` không làm stale/revision ordering. Trong hệ thống thật, nếu response có thể đến sai thứ tự, cần so `revision` hoặc `requestId` trước khi commit. `sameCourse` chỉ phục vụ nhận diện **cùng nội dung của một Course** theo hợp đồng dữ liệu này; không dùng nó làm quy tắc giải quyết xung đột phiên bản giữa các nguồn.

### Vì sao `return state` tốt hơn `{...state}` cho no-op?

~~~typescript
// Kém:
if (state.loading === loading) return { ...state };

// Tốt:
if (state.loading === loading) return state;
~~~

Cách thứ nhất tạo object root mới dù state có cùng ý nghĩa. Nếu selector có input là **toàn bộ feature state**, nó thấy reference thay đổi và có thể chạy lại projector. Cách thứ hai giữ identity, cho phép nhiều tầng memoization bỏ công việc không cần thiết.

## 6. NgRx createSelector memoize **đầu vào projector**, không “mọi thứ”

`createSelector` dùng những input selectors để tính ra các đối số đưa vào **projector**. Khi các input được coi là giống lần trước, projector có thể được bỏ qua và giá trị kết quả trước đó được tái sử dụng.

~~~typescript
// catalogue.selectors.ts
import {
  createFeatureSelector, createSelector
} from '@ngrx/store';
import { CatalogueState } from './catalogue.model';

export const selectCatalogue =
  createFeatureSelector<CatalogueState>('catalogue');

export const selectCourses = createSelector(
  selectCatalogue,
  state => state.courses
);

export const selectQuery = createSelector(
  selectCatalogue,
  state => state.query
);

export const selectCategory = createSelector(
  selectCatalogue,
  state => state.category
);

export const selectLoading = createSelector(
  selectCatalogue,
  state => state.loading
);

export const selectVisibleCourses = createSelector(
  selectCourses,
  selectQuery,
  selectCategory,
  (courses, query, category) => {
    const normalizedQuery = query.toLocaleLowerCase('vi');

    if (normalizedQuery === '' && category === null) {
      return courses; // Giữ reference khi không có filter.
    }

    return courses.filter(course => {
      const matchesQuery = normalizedQuery === '' ||
        course.title.toLocaleLowerCase('vi')
          .includes(normalizedQuery);
      const matchesCategory = category === null ||
        course.category === category;
      return matchesQuery && matchesCategory;
    });
  }
);

export const selectVisibleCount = createSelector(
  selectVisibleCourses,
  courses => courses.length
);
~~~

### Khi chỉ loading đổi thì chuyện gì xảy ra?

~~~text
State S0:
  courses = reference C0
  query   = "angular"
  category= null
  loading = false

Action loadingChanged(true):
  state root = reference S1 (khác S0)
  courses    = reference C0 (giữ nguyên)
  query      = "angular"      (giữ nguyên)
  category   = null           (giữ nguyên)
  loading    = true           (thay đổi)

selectVisibleCourses projector:
  đầu vào = (C0, "angular", null)
  → không có thay đổi → có thể trả kết quả memoized.
~~~

Các **input selectors** `selectCourses/selectQuery/selectCategory` vẫn có thể được gọi khi feature state mới được đọc, nhưng projector **lọc danh sách** của `selectVisibleCourses` không cần chạy lại. Phân biệt “selector function được gọi” với “projector tốn kém đã chạy” là nền tảng của chẩn đoán chính xác.

### So sánh selector quá rộng

~~~typescript
// PHẢN VÍ DỤ: phụ thuộc cả feature state.
export const selectVisibleCoursesBroad = createSelector(
  selectCatalogue,
  state => state.courses.filter(course =>
    course.title.toLocaleLowerCase('vi')
      .includes(state.query.toLocaleLowerCase('vi'))
  )
);
~~~

Với selector rộng, thay `loading` tạo feature object mới, nên projector có thể lọc lại toàn bộ danh sách và trả **array reference mới**, dù `query/courses` không đổi. Mọi subscriber của derived list có thể nhận “thay đổi” do array mới, gây thêm computation/view checks.

**Không phải mọi selector chứa input là feature state đều sai.** Nếu projector tính một view model **thật sự** phụ thuộc loading, error và courses, input feature có thể hợp lý. Nhưng với phép lọc chỉ phụ thuộc courses/query/category, dùng input selector hẹp giúp thể hiện rõ dependency và giảm tính toán thừa.

## 7. Test chính xác số lần projector chạy

Kiểm thử selector bằng `createSelector` trong một spec thuần, không cần HTTP hay DOM.

~~~typescript
// catalogue.selectors.spec.ts
import {
  createSelector, createFeatureSelector
} from '@ngrx/store';
import {
  CatalogueState, initialCourses
} from './catalogue.model';

interface RootState {
  readonly catalogue: CatalogueState;
}

const catalogue = createFeatureSelector<CatalogueState>('catalogue');
const coursesInput = createSelector(catalogue, s => s.courses);
const queryInput = createSelector(catalogue, s => s.query);

it('input hẹp không lọc lại khi chỉ loading đổi', () => {
  let projectorRuns = 0;
  const visible = createSelector(
    coursesInput,
    queryInput,
    (courses, query) => {
      projectorRuns++;
      return courses.filter(course =>
        course.title.toLowerCase().includes(query)
      );
    }
  );

  const base: RootState = {
    catalogue: {
      courses: initialCourses,
      query: 'angular',
      category: null,
      loading: false,
      error: null
    }
  };
  const first = visible(base);
  expect(projectorRuns).toBe(1);
  expect(first.map(course => course.id)).toEqual(['a']);

  const loadingOnly: RootState = {
    catalogue: {
      ...base.catalogue,
      loading: true
    }
  };

  const second = visible(loadingOnly);
  expect(second).toBe(first);
  expect(projectorRuns).toBe(1);
});

it('input rộng chạy lại khi loading đổi', () => {
  let projectorRuns = 0;
  const broad = createSelector(catalogue, state => {
    projectorRuns++;
    return state.courses.filter(course =>
      course.title.toLowerCase().includes(state.query)
    );
  });

  const base: RootState = {
    catalogue: {
      courses: initialCourses,
      query: 'angular',
      category: null,
      loading: false,
      error: null
    }
  };
  const result1 = broad(base);
  const result2 = broad({
    catalogue: { ...base.catalogue, loading: true }
  });

  expect(projectorRuns).toBe(2);
  expect(result2).not.toBe(result1);
  expect(result2).toEqual(result1); // Nội dung bằng nhau.
});
~~~

Hai test dùng một instance selector mới trong mỗi test để tránh memoization cache từ `it` khác. **Dấu hiệu quan trọng:** `result2 !== result1` dù `toEqual` pass; downstream có thể thấy một update theo reference dù tập bản ghi không thay.

### Counter là công cụ test/diagnostics, không phải logic ứng dụng

Đừng tăng một writable Signal trong selector projector để “đếm” như một dependency mới — dễ tạo vòng phản ứng không cần thiết. Dùng biến local/spies của test, hoặc đo ở một wrapper instrumentation ngoài logic được kiểm tra. Không giữ console logging ở mỗi render của một danh sách hàng nghìn item trong production.

## 8. Selector output: không tạo object mới ngay trong subscribe/map

Ngay cả khi `selectVisibleCourses` ổn định, một tầng RxJS phía sau có thể tạo object mới trên **mỗi emission**:

~~~typescript
// Nếu nguồn phát do lý do khác:
const viewModel$ = state$.pipe(
  map(state => ({
    loading: state.loading,
    courses: state.courses.filter(matchesQuery)
  }))
);
~~~

Mỗi lần `map` chạy sẽ tạo object mới và có thể array mới. Nếu màn hình chỉ cần `visibleCourses` và `loading`, một cách rõ nghĩa hơn là derive mỗi thứ theo dependency:

~~~typescript
// NgRx selectors có memoization theo dependency.
const selectCatalogueVm = createSelector(
  selectVisibleCourses,
  selectLoading,
  (courses, loading) => ({ courses, loading })
);
~~~

Lúc `loading` đổi, view model **phải** đổi vì UI có thể hiển thị spinner; nhưng `courses` reference trong VM vẫn giữ nguyên, cho phép row components/list bindings tránh tính lại không cần thiết. Đừng cố so VM chỉ theo `courses` rồi bỏ `loading`: người dùng sẽ mất trạng thái loading.

### Phân biệt “VM thay đổi hợp lý” và “list tính lại thừa”

~~~text
Loading changed:
  VM object          → mới (đúng)
  VM.loading         → true (đúng)
  VM.courses         → cùng array reference (nên giữ)
  filtered projector → không chạy (nên giữ)
  loading indicator  → cập nhật
  course rows        → có cơ hội được tái sử dụng
~~~

Một profiler báo component cha được check thêm một lần không phải bug nếu spinner cần thay đổi. Cần đo tiếp **chi phí lọc, hàng con và DOM**.

## 9. RxJS distinctUntilChanged: so **giá trị liên tiếp**, không lưu lịch sử

~~~typescript
import {
  distinctUntilChanged, from, toArray
} from 'rxjs';

it('distinctUntilChanged bỏ giá trị giống nhau liền kề', done => {
  from(['A', 'A', 'B', 'A', 'A']).pipe(
    distinctUntilChanged(),
    toArray()
  ).subscribe(values => {
    expect(values).toEqual(['A', 'B', 'A']);
    done();
  });
});
~~~

`distinctUntilChanged` mặc định so bằng `===`; hai object mới có cùng fields **không bằng nhau** theo reference. Nó không chặn A → B → A, vì A cuối không bằng B vừa được emit.

~~~typescript
import { Subject } from 'rxjs';

const filters$ = new Subject<{ query: string; category: string | null }>();
const emitted: string[] = [];

filters$.pipe(
  distinctUntilChanged()
).subscribe(value => emitted.push(value.query));

filters$.next({ query: 'angular', category: null });
filters$.next({ query: 'angular', category: null });

console.log(emitted); // ['angular', 'angular']
~~~

Hai object filters khác identity; operator mặc định không loại event trùng nội dung.

### Comparator theo *semantics của filter*

~~~typescript
type Filters = {
  readonly query: string;
  readonly category: string | null;
};

function sameFilters(a: Filters, b: Filters): boolean {
  return a.query === b.query && a.category === b.category;
}

const deduped$ = filters$.pipe(
  distinctUntilChanged(sameFilters)
);
~~~

Ở luồng filters **có mục đích chỉ tạo request khi filter thực sự đổi**, comparator này đủ nếu hai field là toàn bộ input cho query. Nếu API còn phân trang, tenant, sort, locale hoặc feature flags làm đổi kết quả, cần đưa những dependency đó vào key/equality.

### Làm chuẩn hóa trước khi so

~~~typescript
import { map } from 'rxjs';

const normalizedFilters$ = filters$.pipe(
  map(value => ({
    query: value.query.trim().toLocaleLowerCase('vi'),
    category: value.category
  })),
  distinctUntilChanged(sameFilters)
);
~~~

Nhờ chuẩn hóa trước, `' Angular '` và `'angular'` có thể coi như cùng query theo policy. Không phải mọi trường hợp đều nên lowercase: tìm kiếm phân biệt chữ hoa, mã định danh case-sensitive và dữ liệu có quy tắc locale đặc biệt phải có normalization đúng hợp đồng backend.

## 10. Đừng dùng comparator để chặn user intent Refresh

Người dùng bấm **Tải lại** hai lần với cùng query là hai **lệnh tải lại có chủ đích**. Nếu đặt `distinctUntilChanged((a,b)=>a.query===b.query)` lên **toàn bộ** stream gồm cả filter changes và refresh, click thứ hai có thể bị bỏ.

### Thiết kế tách thay đổi filter khỏi lệnh refresh

~~~typescript
import {
  Subject, merge, startWith, shareReplay,
  withLatestFrom, switchMap, map,
  distinctUntilChanged
} from 'rxjs';

const refreshClicks$ = new Subject<void>();

// queryControl là FormControl<string> nonNullable của component.
const query$ = queryControl.valueChanges.pipe(
  startWith(queryControl.value),
  map(value => value.trim()),
  distinctUntilChanged(),
  shareReplay({ bufferSize: 1, refCount: true })
);

const requestTriggers$ = merge(
  query$.pipe(map(query => ({ query, reason: 'query' as const }))),
  refreshClicks$.pipe(
    withLatestFrom(query$),
    map(([, query]) => ({
      query,
      reason: 'manualRefresh' as const
    }))
  )
);

const results$ = requestTriggers$.pipe(
  switchMap(trigger => api.search(trigger.query))
);
~~~

**Lưu ý snippet:** `queryControl` và `api.search` là dependencies của component/service đã được định nghĩa, không phải globals của RxJS. `shareReplay` giúp hai nhánh dùng chung một nguồn query; nếu nguồn `valueChanges` có side effects khác, cần kiểm tra lifecycle phù hợp. Một trigger refresh cùng query vẫn emit vì nó nằm ở nhánh **không có `distinctUntilChanged` theo query**.

### Tách hai mục tiêu

- **Filter state:** hai snapshot bằng nhau có thể loại để giảm tìm kiếm lặp.
- **Command/event:** hai lần refresh có thể đều cần xử lý, nhưng dùng `switchMap` latest-only cho GET; với POST/PUT còn phải xét idempotency và concurrency riêng.

Nếu user gõ rất nhanh, `debounceTime` có thể giúp giảm số request, nhưng nó khác deduplication và ảnh hưởng thời điểm hủy GET cũ: đặt debounce **trước** `switchMap` nghĩa là GET cũ có thể chưa bị hủy cho tới khi debounce emit query mới. Đây là quyết định timing cần kiểm thử, không phải chỉ thêm “300ms” tùy hứng.

## 11. Angular Signals: equality và lazy computed

~~~typescript
import { computed, signal } from '@angular/core';

const courses = signal<readonly Course[]>(initialCourses);
const query = signal('angular');
let projectorRuns = 0;

const visible = computed(() => {
  projectorRuns++;
  const term = query().toLocaleLowerCase('vi');
  return courses().filter(item =>
    item.title.toLocaleLowerCase('vi').includes(term)
  );
});

expect(projectorRuns).toBe(0); // computed chưa được đọc.
const first = visible();
expect(projectorRuns).toBe(1);
expect(visible()).toBe(first);
expect(projectorRuns).toBe(1);

query.set('rxjs');
expect(visible().map(item => item.id)).toEqual(['b']);
expect(projectorRuns).toBe(2);
~~~

`computed` lazy/memoized theo dependencies được đọc. Một thay đổi vào `loading` Signal độc lập không thể invalidated `visible` nếu computation không đọc `loading()`. **Đừng dùng Angular `effect` làm phép đo chính xác “một callback cho mỗi synchronous set”**: Effects chạy theo scheduling/stabilization, có thể không quan sát mọi giá trị trung gian.

### Chỗ dễ làm computed phụ thuộc quá rộng

~~~typescript
const state = signal<CatalogueState>({
  ...initialCatalogueState,
  courses: initialCourses,
  query: 'angular'
});

const visibleBroad = computed(() => {
  const snapshot = state();
  return snapshot.courses.filter(course =>
    course.title.toLowerCase().includes(snapshot.query)
  );
});

state.update(current => ({ ...current, loading: true }));
// Root state reference đổi → computed được invalidated.
~~~

Nếu toàn bộ feature nằm trong một object Signal, việc chỉ đổi `loading` vẫn đổi **root reference**. Mô hình có thể giữ tính nhất quán tốt, nhưng một `computed` đọc root sẽ quan sát mọi thay đổi root. Để tối ưu phần lọc tốn kém, có thể tách **state owner/sub-Signals theo dependency** hoặc dùng SignalStore `withState` và `withComputed` tạo derived Signals đọc các slices; cân nhắc cùng với yêu cầu atomic invariant của feature.

**Không tách writable Signals bất chấp ràng buộc:** nếu `courses` và `selectedId` phải luôn nhất quán, tách để đạt performance nhưng cho phép snapshot trung gian sai là một đánh đổi không chấp nhận được. Thiết kế owner có transition thống nhất và derived state đúng dependency.

## 12. Custom equal: loại update dư hay che mất dữ liệu?

Angular cho phép truyền comparator `equal` vào `signal`/`computed`. Comparator trả true khi hai giá trị được xem tương đương; đó là một phần của **hợp đồng nhận diện thay đổi**.

~~~typescript
const selected = signal(
  { id: 'a', title: 'Angular Signals', revision: 1 },
  {
    equal: (oldValue, newValue) =>
      oldValue.id === newValue.id
  }
);

selected.set({
  id: 'a',
  title: 'Angular Signals 2',
  revision: 2
});

// Vì equal chỉ so id, Signal vẫn có thể giữ giá trị cũ.
expect(selected().revision).toBe(1);
~~~

Nếu UI chỉ cần biết **cùng entity ID đang được chọn** và title/revision được đọc từ **một entity store khác**, một `selectedId: Signal<string>` là mô hình sạch hơn. Nếu Signal chứa **cả entity**, thì title và revision là những trường cần được phát hiện khi thay đổi.

### Comparator phù hợp với một snapshot đơn giản

~~~typescript
interface FilterState {
  readonly query: string;
  readonly category: string | null;
}

function sameFilterState(a: FilterState, b: FilterState): boolean {
  return a.query === b.query && a.category === b.category;
}

const filterState = signal<FilterState>(
  { query: '', category: null },
  { equal: sameFilterState }
);
~~~

Comparator này hợp lý khi `FilterState` **chỉ có hai field**; một filter mới như `sortOrder` được thêm vào interface mà không cập nhật comparator sẽ trở thành bug dễ bỏ sót. Test nên cố ý thay đổi **mỗi field có ý nghĩa** và xác nhận comparator trả false.

### Test đảm bảo comparator không nuốt update

~~~typescript
it('comparator của filter phải nhận diện cả category', () => {
  const filters = signal<FilterState>(
    { query: 'angular', category: null },
    { equal: sameFilterState }
  );

  const before = filters();
  filters.set({ query: 'angular', category: null });
  expect(filters()).toBe(before);

  filters.set({
    query: 'angular',
    category: 'frontend'
  });
  expect(filters()).not.toBe(before);
  expect(filters().category).toBe('frontend');
});
~~~

### Không dùng comparator làm deep-clone hay normalizer

`equal(a,b)` được dùng để quyết định bằng nhau, không phải nơi sửa `a/b`. Nếu muốn chuẩn hóa query, thực hiện **trước khi set**. Comparator nên thuần, nhanh và có ngữ nghĩa đối xứng/chuyển tiếp phù hợp; hàm gây side effect hoặc phụ thuộc đồng hồ sẽ khiến hệ thống khó chẩn đoán.

## 13. Chi phí deep equality: một tối ưu có thể đắt hơn điều nó cứu

Một cách thường gặp:

~~~typescript
// CẨN THẬN: không dùng cho mọi state object tùy ý.
const sameDeep = (a: unknown, b: unknown) =>
  JSON.stringify(a) === JSON.stringify(b);
~~~

Các vấn đề:

- `JSON.stringify` phải duyệt và cấp phát chuỗi theo kích thước object; với 5.000 courses, chi phí mỗi update có thể lớn.
- Key order, `undefined`, `Date`, `Map`, `BigInt`, circular reference và dữ liệu phi JSON có thể dẫn đến so sánh không đúng hoặc exception.
- Nếu hai object giữ nội dung giống nhưng có **revision/identity** có ý nghĩa, deep equality kiểu tùy tiện có thể nuốt một event cần được xử lý.
- Comparator được gọi ngay ở điểm ghi; nếu chặn một lần computed nhẹ nhưng phải so toàn bộ object nặng, tổng chi phí có thể tăng.

### Ước lượng định tính chi phí

| Cơ chế | Chi phí trên mỗi so sánh (mô hình) | Phù hợp khi |
| --- | --- | --- |
| Primitive equality | Gần `O(1)` | ID, boolean, status |
| Reference equality | Gần `O(1)` | Immutable objects và structural sharing |
| So vài field chọn lọc | `O(k)` với k nhỏ | Filter/DTO nhỏ và contract rõ |
| So toàn array các ID | `O(n)` | List nhỏ khi thật sự cần |
| Deep traversal hoặc stringify | `O(size of object)` và có thể allocation | Chỉ sau profiling, trên dữ liệu có kiểm soát |

**Ưu tiên kiến trúc immutable + memoization theo reference** trước khi thêm deep equality. Nếu vẫn cần comparator đắt, đo chi phí trực tiếp và chứng minh các trường hợp update có ý nghĩa vẫn đi qua.

## 14. Signal computed equality không có nghĩa không cần tính

Một `computed` có thể sử dụng tùy chọn `equal` để **so kết quả tính mới với kết quả cache**. Tuy nhiên comparator ở **đầu ra** không ngăn chi phí projector đầu vào nếu dependencies đã invalidated.

~~~typescript
const source = signal([1, 2, 3]);
let computations = 0;

const evenNumbers = computed(() => {
  computations++;
  return source().filter(value => value % 2 === 0);
}, {
  equal: (a, b) =>
    a.length === b.length &&
    a.every((value, index) => value === b[index])
});

expect(evenNumbers()).toEqual([2]);
expect(computations).toBe(1);

source.set([1, 2, 3, 5]);
expect(evenNumbers()).toEqual([2]);
expect(computations).toBe(2);
~~~

Ở lượt sau, computation **vẫn phải chạy** để có list `[2]` rồi comparator mới có thể nhận ra kết quả tương đương. Tùy cách dependency được quan sát, comparator kết quả có thể giúp ngăn invalidation xuống các consumers tiếp theo, **không cứu việc phải lọc input ở bước này**.

### Cách xử lý tốt hơn nếu chỉ cờ loading đổi

Nếu `loading` đổi nhưng `courses` không đổi, hãy đảm bảo computed `evenNumbers` phụ thuộc **courses Signal**, không phụ thuộc một root state object rộng. Khi input không invalidated, computation không cần chạy lại ngay từ đầu.

### Cách xử lý tốt hơn nếu input thực sự đổi rất nhiều

Khi query thay đổi mỗi phím gõ và phải lọc hàng chục nghìn rows, comparator output không loại được phần lớn chi phí tính toán. Hãy xem xét:

- Debounce input phù hợp khi latency người dùng cho phép.
- Chia nhỏ state và không gắn calculation với loading/error flags.
- Precompute một search index bất biến theo data version nếu profiling chứng minh cần.
- Sử dụng virtualization/pagination để hạn chế DOM work.
- Offload tính toán nặng ra worker hoặc server khi quy mô đủ lớn và có trade-off phù hợp.

**Không tối ưu bằng comparator trước khi biết chi phí chính nằm ở filter, DOM hay network.**

## 15. NgRx SignalStore: withComputed đọc đúng slice

NgRx SignalStore có thể expose từng field dưới dạng Signals; `withComputed` nên đọc những field trực tiếp phục vụ view.

~~~typescript
// catalogue.signal-store.ts
import { computed } from '@angular/core';
import {
  patchState, signalStore,
  withComputed, withMethods, withState
} from '@ngrx/signals';
import {
  Course, CatalogueState,
  initialCatalogueState
} from './catalogue.model';

export const CatalogueSignalStore = signalStore(
  withState<CatalogueState>(initialCatalogueState),

  withComputed(({ courses, query, category }) => ({
    visibleCourses: computed(() => {
      const items = courses();
      const text = query().toLocaleLowerCase('vi');
      const group = category();
      if (text === '' && group === null) return items;

      return items.filter(course =>
        (text === '' ||
          course.title.toLocaleLowerCase('vi').includes(text)) &&
        (group === null || course.category === group)
      );
    })
  })),

  withMethods(store => ({
    setLoading(loading: boolean): void {
      if (store.loading() === loading) return;
      patchState(store, { loading });
    },
    setQuery(query: string): void {
      const normalized = query.trim();
      if (store.query() === normalized) return;
      patchState(store, { query: normalized });
    },
    replaceCourses(courses: readonly Course[]): void {
      // API adapter đã validate schema và version;
      // snapshot mới chỉ được commit khi thực sự có dữ liệu mới.
      patchState(store, { courses });
    }
  }))
);
~~~

### Test tách việc loading đổi khỏi computation lọc

~~~typescript
import { TestBed } from '@angular/core/testing';

it('loading update không đổi visibleCourses reference', () => {
  TestBed.configureTestingModule({
    providers: [CatalogueSignalStore]
  });
  const store = TestBed.inject(CatalogueSignalStore);

  store.replaceCourses(initialCourses);
  store.setQuery('angular');
  const first = store.visibleCourses();

  store.setLoading(true);
  const second = store.visibleCourses();

  expect(second).toBe(first);
  expect(store.loading()).toBeTrue();

  store.setLoading(true); // No-op, không patch lần nữa.
  expect(store.visibleCourses()).toBe(first);
});
~~~

**Lưu ý:** `replaceCourses` ở đây nhận một snapshot array mới từ boundary đã validate, không tự kiểm tra semantic equality của cả list. Nếu API thường phát **cùng dữ liệu nhưng array mới**, có thể giữ reference cũ tại normalized entity cache/adapter hoặc dùng version/hash đáng tin; việc thêm một deep array comparator cần được **đo**.

### State consistency quan trọng hơn tối ưu cục bộ

Nếu state có invariant liên kết `selectedId` với `courses`, `replaceCourses` phải đồng thời reset selection khi item bị loại. Một method chỉ patch `courses` để “giữ comparator nhanh” nhưng phá invariant là sai. Khi đó thiết kế một pure transition tính mọi field liên quan rồi commit một lần.

## 16. OnPush không có nghĩa “component chỉ render khi @Input reference đổi”

`ChangeDetectionStrategy.OnPush` giúp Angular bỏ qua các view không cần check theo các trigger phù hợp, nhưng một OnPush component có thể cần được check do:

- `@Input` được thay đổi trong quá trình template binding.
- Event được xử lý trong view/descendant.
- Signal được đọc trong template thay đổi và Angular đánh dấu view.
- `AsyncPipe` nhận emission và đánh dấu để check.
- Component được markForCheck hoặc được kích hoạt bởi các cơ chế framework khác.

**Đừng** giải thích OnPush là “chỉ check khi input mới”. Điều đó bỏ qua events, Signals và async notifications. Cũng đừng kết luận một lần check chắc chắn có DOM mutation.

### Template gọi hàm lọc trực tiếp

~~~typescript
// PHẢN VÍ DỤ:
@Component({
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    @for (course of filterCourses(); track course.id) {
      <p>{{ course.title }}</p>
    }
  `
})
class DirectFilterComponent {
  readonly courses = signal(initialCourses);
  readonly query = signal('');

  filterCourses() {
    return this.courses().filter(course =>
      course.title.includes(this.query())
    );
  }
}
~~~

Mỗi lần Angular kiểm tra binding này, phương thức `filterCourses()` có thể chạy và cấp phát array mới, kể cả khi `query/courses` không đổi. Dùng một `computed`, selector hoặc pure pipe ở nơi thích hợp thay vì tính filter nặng trong template.

~~~typescript
class BetterFilterModel {
  readonly courses = signal<readonly Course[]>(initialCourses);
  readonly query = signal('');
  readonly visibleCourses = computed(() => {
    const text = this.query();
    const items = this.courses();
    if (text === '') return items;
    return items.filter(course => course.title.includes(text));
  });
}
~~~

Không nên biến câu này thành quy tắc “tuyệt đối không gọi method trong template”. Những method thuần O(1) có thể hợp lý; vấn đề là chi phí thực, reference cấp phát mới và tần suất check được đo từ workload.

## 17. @for track giải quyết **DOM identity**, không selector recomputation

Khi hiển thị danh sách, Angular cần biết item nào trong kết quả mới tương ứng với item cũ. Với control flow `@for`, biểu thức `track` nên đại diện cho identity ổn định của entity.

~~~typescript
@Component({
  standalone: true,
  selector: 'app-course-list',
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <ul>
      @for (course of courses(); track course.id) {
        <li [attr.data-course-id]="course.id">
          {{ course.title }} — {{ course.price }}
        </li>
      }
    </ul>
  `
})
export class CourseListComponent {
  readonly courses = signal<readonly Course[]>(initialCourses);
}
~~~

Khi đảo thứ tự list, `track course.id` cho phép Angular liên kết đúng DOM rows với Course IDs và tái sử dụng/move nodes. **Điều đó không tránh chi phí lọc** nếu selector vẫn tạo list mới mỗi lần loading đổi.

### Chọn track key đúng domain

| Track key | Khi phù hợp | Rủi ro |
| --- | --- | --- |
| `course.id` | ID duy nhất, ổn định trong collection | ID trùng gây lỗi/nhầm row |
| `course` (object identity) | Object references được giữ cố ý | Backend trả DTO objects mới dễ mất identity |
| `$index` | Danh sách tĩnh không thêm/xóa/reorder | Local state/focus có thể “đi theo vị trí” thay vì entity |
| Ghép `tenantId + course.id` | ID chỉ unique trong tenant | Cần key thực sự không collision |
| Random ID tại mỗi render | Không nên dùng | DOM identity thay liên tục |

**Đừng gộp track key với comparator của state.** `track id` bảo vệ DOM identity; component vẫn phải cập nhật title/price nếu entity cùng id có data mới.

### Test DOM node được giữ khi reorder

~~~typescript
// course-list.component.spec.ts
import { TestBed } from '@angular/core/testing';
import { CourseListComponent } from './course-list.component';

it('track theo ID giữ DOM li khi chỉ đổi thứ tự', () => {
  TestBed.configureTestingModule({
    imports: [CourseListComponent]
  });
  const fixture = TestBed.createComponent(CourseListComponent);
  fixture.detectChanges();

  const root = fixture.nativeElement as HTMLElement;
  const row = (id: string) =>
    root.querySelector<HTMLLIElement>(
      'li[data-course-id="' + id + '"]'
    );

  const aBefore = row('a');
  const bBefore = row('b');
  expect(aBefore).not.toBeNull();
  expect(bBefore).not.toBeNull();

  fixture.componentInstance.courses.set([
    initialCourses[2],
    initialCourses[0],
    initialCourses[1]
  ]);
  fixture.detectChanges();

  expect(row('a')).toBe(aBefore);
  expect(row('b')).toBe(bBefore);
  expect(
    Array.from(root.querySelectorAll('li'))
      .map(element => element.getAttribute('data-course-id'))
  ).toEqual(['c', 'a', 'b']);

  fixture.destroy();
});
~~~

### Test same ID nhưng title mới vẫn cập nhật

~~~typescript
it('track id không chặn update dữ liệu mới của row', () => {
  TestBed.configureTestingModule({
    imports: [CourseListComponent]
  });
  const fixture = TestBed.createComponent(CourseListComponent);
  fixture.detectChanges();

  const root = fixture.nativeElement as HTMLElement;
  const before = root.querySelector(
    'li[data-course-id="b"]'
  );
  expect(before?.textContent).toContain('RxJS Streams');

  fixture.componentInstance.courses.update(items =>
    items.map(item =>
      item.id === 'b'
        ? {
            ...item,
            title: 'RxJS Advanced',
            revision: 2
          }
        : item
    )
  );
  fixture.detectChanges();

  const after = root.querySelector(
    'li[data-course-id="b"]'
  );
  expect(after).toBe(before);
  expect(after?.textContent).toContain('RxJS Advanced');
  fixture.destroy();
});
~~~

Đây là hai assertions khác nhau: **DOM node ổn định** và **content có ý nghĩa cập nhật**. Comparator chỉ so ID làm stale title sẽ khiến test thứ hai fail dù DOM identity test pass.

## 18. OnPush component con: @Input reference và data correctness

Một component con có `@Input`/`input` nhận object Course thường được check khi input mới được truyền. Khi chỉ loading của parent đổi, nếu danh sách rows vẫn giữ **same Course objects**, parent có thể cập nhật spinner mà không phát input object mới cho từng row.

~~~typescript
// course-row.component.ts
import {
  ChangeDetectionStrategy, Component, input
} from '@angular/core';
import { Course } from './catalogue.model';

@Component({
  standalone: true,
  selector: 'app-course-row',
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <strong>{{ course().title }}</strong>
    <span>{{ course().price }}</span>
  `
})
export class CourseRowComponent {
  readonly course = input.required<Course>();
}
~~~

~~~typescript
// Trong template của list component:
// @for (course of visibleCourses(); track course.id) {
//   <app-course-row [course]="course" />
// }
~~~

Nếu reducer vô cớ chạy `state.courses.map(c => ({...c}))` mỗi khi loading đổi, mọi Course objects thành references mới; mỗi row nhận input mới dù dữ liệu không đổi. Ngược lại, nếu state mutate `course.title` trong object cũ mà không tạo reference mới, OnPush/Scheduler có thể không biết để cập nhật template đúng. **Structural sharing** giải quyết cả hai phía.

### Không coi @for track là điều kiện đủ

`@for track course.id` có thể giữ lại **row component instance** nhưng parent vẫn có thể gửi **object input mới** tới row và gây thêm checks. Track giúp tái sử dụng identity, còn reducer/selector quyết định input references có ổn định không.

## 19. Angular change detection check khác DOM mutation

Có thể dùng một counter chẩn đoán tạm ở lifecycle hook:

~~~typescript
import { DoCheck } from '@angular/core';

class CheckProbe implements DoCheck {
  checks = 0;
  ngDoCheck(): void {
    this.checks++;
  }
}
~~~

Trong thực tế, gắn probe vào component cần đo (hoặc dùng Angular DevTools Profiler); đừng ghi lại `checks` vào một Signal đang được template đọc ngay trong `ngDoCheck` vì có nguy cơ tạo feedback loop/change-detection error.

### Diễn giải đúng số đo

~~~text
Scenario 1:
  checks:  10 → 11
  DOM node recreated: 0
  selector projector reruns: 0
  UI spinner changed: yes

Scenario 2:
  checks:  10 → 11
  DOM node recreated: 1000
  selector projector reruns: 1
  UI list content changed: no
~~~

Scenario 1 có thể hoàn toàn hợp lý. Scenario 2 đáng điều tra vì khối công việc lớn không mang lợi ích hiển thị. Số liệu trên **chỉ là số giả lập để diễn giải**, không phải benchmark Angular thật.

### Đo DOM identity bằng reference

Không cần MutationObserver trong mọi test: giữ reference từ `querySelector` rồi so `toBe` sau rerender/reorder đã đủ kiểm tra node được tái sử dụng. Nếu cần biết bao nhiêu nodes thực sự added/removed trong một interaction, `MutationObserver` có thể hỗ trợ test browser tích hợp, nhưng observer phải được disconnect khi test kết thúc.

## 20. Memoization không có nghĩa mọi subscriber dùng chung một computation

NgRx `createSelector` memoize kết quả trên **selector instance**. Nếu bạn tạo selector factory mới liên tục:

~~~typescript
// PHẢN VÍ DỤ:
getVisibleForCategory(category: string) {
  return createSelector(
    selectCourses,
    courses => courses.filter(c => c.category === category)
  );
}

// Trong template hoặc mỗi change detection:
// store.select(getVisibleForCategory('frontend'))
~~~

Mỗi lời gọi tạo **selector instance và cache mới**, làm mất lợi ích memoization ổn định, thậm chí có thể tạo subscriptions nếu người dùng gọi `select` mới trong code không dọn đúng vòng đời.

### Cách tiếp cận tốt hơn

- Nếu category là **state của feature**, đưa nó vào `selectCategory` và tạo một `selectVisibleCourses` ổn định như mục 6.
- Nếu category là tham số component, tạo selector instance **một lần theo input ổn định**, cache có giới hạn nếu dùng nhiều categories.
- Nếu cần entity theo ID, dùng selector entity map + stable input ID; cân nhắc các selectors từ NgRx Entity khi dự án sử dụng.
- Không tạo selector trong template getter được gọi mỗi lần change detection.

### Cẩn thận với cache tăng vô hạn

Giữ một `Map<string, MemoizedSelector>` cho mọi query từng gõ có thể tăng memory vô hạn. Nếu tạo selector theo keys động, cần lifecycle/eviction hoặc thiết kế normalized state tránh per-query selectors. Chẩn đoán memory và CPU phải đi cùng nhau.

## 21. Chia nhỏ data computation đúng dependency, không phá state invariant

Một feature có thể cần giữ `courses` và `selectedId` atomic khi refresh để selection không trỏ tới Course đã xóa. Tách chúng thành hai writable Signals chỉ để tránh invalidation có thể tạo trạng thái trung gian sai:

~~~typescript
// RỦI RO:
courses.set(newCourses);
selectedId.set(null); // Giữa hai set selection đã mồ côi.
~~~

Thiết kế thay thế:

1. Một **pure transition** tính snapshot hợp lệ gồm `courses + selectedId`.
2. Commit cả snapshot qua một state owner.
3. Các derived selectors theo slice có identity ổn định khi field liên quan không đổi.
4. Đo lại projector/filter và DOM trên workload đã xác định.

**Đúng trước, nhanh sau.** Nếu điều chỉnh state shape để đạt performance làm vi phạm invariant, bạn phải đổi kiến trúc, không dùng comparator để che lỗi cập nhật.

## 22. Instrumentation theo tầng: biết *chỗ nào* tạo công việc dư

Đừng thêm `console.log` ở mọi template expression rồi so số dòng log: logging có thể làm lệch hiệu năng, và trong Angular một lượt check không tương ứng một render toàn bộ DOM.

### Sơ đồ phép đo từ đầu vào tới DOM

~~~mermaid
flowchart TD
    U["Input event"]
    R1["RxJS upstream tap count"]
    R2["RxJS after distinct count"]
    ACT["NgRx action count"]
    RED["Reducer next-state identity"]
    SEL["Selector projector counter"]
    COMP["Computed recomputation counter"]
    CHECK["ngDoCheck / Angular Profiler"]
    DOM["DOM identity / browser trace"]
    U --> R1 --> R2 --> ACT --> RED --> SEL --> COMP --> CHECK --> DOM
~~~

Với mỗi boundary, ghi **tỷ lệ** thay vì chỉ một con số độc lập:

~~~text
Raw query emissions:             120
Normalized changes:               45
HTTP requests thực sự subscribe:  18
NgRx actions:                      36
Expensive selector projector:     15
Component checks:                 60
DOM row creations:                 4
~~~

Số liệu trong bảng **chỉ là dữ liệu giả định để luyện chẩn đoán**. Tỷ lệ nào hợp lý phụ thuộc chức năng: nếu 18 request gồm các lần refresh chủ động thì không thể coi 18 là dư chỉ vì normalized queries có 15 giá trị khác nhau.

## 23. Đếm emission trước và sau comparator

~~~typescript
import {
  Subject, distinctUntilChanged, tap
} from 'rxjs';

interface QueryEvent {
  readonly query: string;
  readonly category: string | null;
}

const input$ = new Subject<QueryEvent>();
const diagnostic = {
  raw: 0,
  accepted: 0
};

const normalized$ = input$.pipe(
  tap(() => diagnostic.raw++),
  distinctUntilChanged(
    (a, b) =>
      a.query === b.query &&
      a.category === b.category
  ),
  tap(() => diagnostic.accepted++)
);

const subscription = normalized$.subscribe();

input$.next({ query: 'angular', category: null });
input$.next({ query: 'angular', category: null });
input$.next({ query: 'rxjs', category: null });

expect(diagnostic).toEqual({ raw: 3, accepted: 2 });
subscription.unsubscribe();
~~~

Đây là test một subscription; `tap` trước và sau comparator để nhìn **dữ liệu bị loại ở ranh giới nào**. Không có nghĩa mọi emission bị loại đều là bug hoặc mọi emission đi qua đều phải gửi HTTP. Sau `distinctUntilChanged` còn có `debounceTime`, cancellation và chính sách request.

### Marble test cho comparator liên tiếp

~~~typescript
import { TestScheduler } from 'rxjs/testing';

it('loại object cùng filter liên tiếp, không chặn A-B-A', () => {
  const scheduler = new TestScheduler((actual, expected) =>
    expect(actual).toEqual(expected)
  );

  scheduler.run(({ cold, expectObservable }) => {
    const filterA = { query: 'angular', category: null };
    const filterB = { query: 'rxjs', category: null };
    const source$ = cold('a-b-c-d-e-|', {
      a: filterA,
      b: { ...filterA },
      c: filterB,
      d: { ...filterA },
      e: { ...filterA }
    });

    const result$ = source$.pipe(
      distinctUntilChanged(
        (left, right) =>
          left.query === right.query &&
          left.category === right.category
      )
    );
    expectObservable(result$).toBe('a---c-d---|', {
      a: filterA,
      c: filterB,
      d: filterA
    });
  });
});
~~~

Điểm quan trọng là A sau B vẫn được phát. Nếu cần bỏ mọi key lặp trong 30 giây thì đó là **caching/dedupe window theo key với lifecycle riêng**, không phải mặc định của `distinctUntilChanged`.

## 24. Đếm selector projector nhưng không thay đổi kết quả

NgRx `createSelector` được phép chạy projector khi input arguments đổi; instrumentation nên thuần:

~~~typescript
function makeVisibleSelectorForTest() {
  let runs = 0;

  const selector = createSelector(
    selectCourses,
    selectQuery,
    (courses, query) => {
      runs++;
      return courses.filter(course =>
        course.title.toLowerCase().includes(query)
      );
    }
  );
  return { selector, getRuns: () => runs };
}
~~~

Test:

~~~typescript
it('projector chỉ chạy lại khi input thực đổi', () => {
  const { selector, getRuns } = makeVisibleSelectorForTest();
  const s1: RootState = {
    catalogue: {
      ...initialCatalogueState,
      courses: initialCourses,
      query: 'angular'
    }
  };
  const r1 = selector(s1);
  expect(getRuns()).toBe(1);

  const s2: RootState = {
    catalogue: { ...s1.catalogue, loading: true }
  };
  const r2 = selector(s2);
  expect(r2).toBe(r1);
  expect(getRuns()).toBe(1);

  const s3: RootState = {
    catalogue: { ...s2.catalogue, query: 'rxjs' }
  };
  const r3 = selector(s3);
  expect(r3.map(course => course.id)).toEqual(['b']);
  expect(getRuns()).toBe(2);
});
~~~

`RootState` là test fixture có field `catalogue: CatalogueState` ở mục 7. Nhớ tạo selector mới **cho mỗi test** khi cần assert exact counters: memoization cache từ một test trước có thể làm kết quả phụ thuộc thứ tự chạy.

## 25. Performance API: đo thời gian thay vì dựa vào cảm giác

Trong browser có thể dùng `performance.now()` hoặc `performance.mark/measure` để kiểm tra chi phí một computation. Ví dụ minh họa:

~~~typescript
function filterCoursesForQuery(
  courses: readonly Course[],
  query: string
): readonly Course[] {
  const needle = query.toLocaleLowerCase('vi');
  return courses.filter(course =>
    course.title.toLocaleLowerCase('vi').includes(needle)
  );
}

function measureFilterOnce(
  courses: readonly Course[],
  query: string
): { elapsedMs: number; count: number } {
  const start = performance.now();
  const visible = filterCoursesForQuery(courses, query);
  const elapsedMs = performance.now() - start;
  return {
    elapsedMs,
    count: visible.length
  };
}
~~~

**Giới hạn:** đây là phép đo trong browser có `performance`; SSR/test Node có thể cần adapter cho clock. Một lượt đo nhỏ có nhiễu lớn do JIT, garbage collector, CPU throttling, browser tabs, warmup, chế độ dev/prod và các extensions.

### Cách làm benchmark có giá trị hơn

1. Chuẩn bị data kích thước thực tế và dataset representative (phân bố title/category, nhiều kết quả hoặc không kết quả).
2. Chạy warmup trước khi đo.
3. Lặp các lượt trong một harness có kiểm soát, thu median/p95 hoặc phân bố thay vì chỉ một số.
4. Không `console.log` trong inner loop đang đo.
5. Đo **cả CPU computation và DOM interaction**; tối ưu filter không nhất thiết làm UI nhanh nếu DOM có 10.000 rows.
6. So cùng chức năng trước/sau, bảo đảm kết quả output đúng bằng nhau về **ngữ nghĩa** và test cập nhật có ý nghĩa vẫn pass.

Đừng đặt assertion CI kiểu `expect(elapsed).toBeLessThan(2)` cho microbenchmark trên máy chạy shared runner. Các kiểm thử **số lần projector/subscription/DOM identity** thường ổn định hơn để ngăn hồi quy cấu trúc; benchmark timing nên được đo trong môi trường có kiểm soát riêng.

## 26. Angular DevTools và browser Performance trace

Một chuỗi kiểm tra thực tế:

1. Dùng **Angular DevTools Profiler** để xem component nào được check và phân bố thời gian change detection trong luồng thao tác.
2. Dùng **Chrome DevTools Performance** để phân biệt script execution, layout, style recalculation và paint; tránh gọi mọi chi phí là “Angular render”.
3. Dùng **NgRx Store DevTools** (nếu dự án có cấu hình) xem action nào gây state change và liệu action có dispatch lặp hay không.
4. Dùng Network panel để đếm requests thật, xem request bị canceled, query/body và timing.
5. Chèn temporary counters ở selector projector/`computed` và compare với kết quả profiler.
6. Lặp lại sau khi sửa, bỏ instrumentation nặng trước khi đánh giá performance production.

### Không phán đoán từ một công cụ

| Thấy trong công cụ | Có thể suy ra | Chưa đủ để kết luận |
| --- | --- | --- |
| Angular Profiler: view được check nhiều | Có nhiều lượt check | DOM node bị tạo lại |
| Network: hai GET cùng URL | Có hai HTTP attempts ở browser | Cả hai đều dư hay backend cùng xử lý |
| NgRx DevTools: hai actions | Hai actions được dispatch | Cả hai làm projector/DOM đổi |
| Projector counter tăng | Derived computation đã chạy | User có thấy paint hay không |
| MutationObserver: nhiều DOM changes | DOM thực sự bị sửa | Có phải selector là nguyên nhân gốc |
| Memory heap tăng | Có thể đang giữ references/subscriptions | Cần thêm allocation/retention analysis |

Đặc biệt, khi `AsyncPipe` unsubscribe request do view destroy hoặc `switchMap`, Network panel có thể báo canceled; điều đó **không chứng minh backend đã rollback mutation**. Với POST/PUT cần idempotency và server-side verification nếu nghiệp vụ có yêu cầu đó.

## 27. Nhiều subscriptions tạo công việc thừa dù comparator đã tốt

Với một **cold Observable** từ HttpClient, mỗi `subscribe` thường khởi tạo một HTTP request riêng:

~~~typescript
// PHẢN VÍ DỤ nếu không muốn hai GET:
const courses$ = http.get<readonly Course[]>('/api/courses');

courses$.subscribe(/* widget A */);
courses$.subscribe(/* widget B */);
// Có thể hai GET thật.
~~~

`distinctUntilChanged` ở downstream **không chặn được GET đã được subscribe** nếu nguồn tạo request trước khi nó phát kết quả.

### Chia sẻ source có chủ đích

~~~typescript
import { shareReplay } from 'rxjs';

const sharedCourses$ = http.get<readonly Course[]>(
  '/api/courses'
).pipe(
  shareReplay({ bufferSize: 1, refCount: true })
);
~~~

Nếu các consumers subscribe **cùng instance** `sharedCourses$` khi request đang active, `shareReplay` có thể chia sẻ một upstream. Nhưng một method tạo `http.get(...).pipe(shareReplay(...))` **mới mỗi lần gọi** vẫn tạo các instances độc lập; refCount/teardown/caching semantics cần được test.

### Không mặc định shareReplay là cache có TTL

`shareReplay` không tự định nghĩa:

- Key gồm tenant/user/locale/filter hay không.
- Dữ liệu server thay đổi thì invalidation xảy ra lúc nào.
- Có cần refresh sau mutation không.
- Cache được giải phóng khi không còn consumers không.
- Lỗi HTTP/complete và subscribe lại có policy gì.

Sharing giải quyết fan-out/subscription; selector memoization giải quyết derived computation; idempotency bảo vệ side effect backend. **Ba loại tối ưu khác nhau**.

## 28. toSignal/toObservable: snapshot không phải event log

`toObservable(signal)` dùng cơ chế effect/stabilization của Angular để bridge Signal sang RxJS. Nhiều lời gọi `signal.set` đồng bộ có thể chỉ tạo emission của **giá trị đã ổn định**, chứ không có bảo đảm một emission cho từng phép ghi.

~~~typescript
import { signal } from '@angular/core';

const query = signal('');
query.set('a');
query.set('an');
query.set('ang');
expect(query()).toBe('ang');
~~~

Nếu cần audit ba user intents, hãy ghi vào `Subject/Actions` tại event boundary; không kiểm tra `toObservable(query)` và kết luận Angular đã “đánh mất” sự kiện dựa trên việc không thấy cả ba giá trị.

### toSignal từ Observable không tự đảm bảo semantic equality

~~~typescript
// Chạy trong Angular injection context:
import { toSignal } from '@angular/core/rxjs-interop';

const courses = toSignal(courses$, {
  initialValue: [] as readonly Course[]
});
~~~

Nếu `courses$` phát hai **array instances** khác nhau nhưng cùng nội dung, Signal có thể coi đó là thay đổi reference. Có thể cân nhắc `equal` option của `toSignal` ở phiên bản Angular hỗ trợ, hoặc dedupe ngay trong nguồn Observable — nhưng **chỉ khi comparator an toàn**. Dedupe response giống nhau không đồng nghĩa bỏ các lần retry request/intent ở upstream.

### Vòng đời vẫn phải rõ

`toSignal` tạo subscription theo injection context; `AsyncPipe` quản lý subscription theo view. Nếu cùng Observable lạnh được dùng ở cả hai mà không chia sẻ source, có thể có hai HTTP requests. Đừng vừa tự `subscribe` vừa dùng hai bridges cho cùng công việc nếu không có lý do; đo số upstream subscriptions thay vì đo “có hai nơi đọc”.

## 29. HttpTestingController: chứng minh GET trùng đến từ subscriptions

~~~typescript
// http-sharing.spec.ts
import { provideHttpClient, HttpClient } from '@angular/common/http';
import {
  HttpTestingController, provideHttpClientTesting
} from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import { shareReplay } from 'rxjs';

describe('HTTP subscription fan-out', () => {
  beforeEach(() => {
    TestBed.configureTestingModule({
      providers: [
        provideHttpClient(),
        provideHttpClientTesting()
      ]
    });
  });

  it('cold HTTP được subscribe 2 lần tạo 2 requests', () => {
    const client = TestBed.inject(HttpClient);
    const testing = TestBed.inject(HttpTestingController);
    const cold$ = client.get('/api/courses');
    const seen: unknown[] = [];

    cold$.subscribe(value => seen.push(value));
    cold$.subscribe(value => seen.push(value));

    const requests = testing.match('/api/courses');
    expect(requests.length).toBe(2);
    for (const request of requests) {
      request.flush([]);
    }
    expect(seen).toEqual([[], []]);
    testing.verify();
  });

  it('shareReplay cùng source instance chia sẻ request đang pending', () => {
    const client = TestBed.inject(HttpClient);
    const testing = TestBed.inject(HttpTestingController);
    const shared$ = client.get('/api/courses').pipe(
      shareReplay({ bufferSize: 1, refCount: true })
    );
    const seen: unknown[] = [];

    const a = shared$.subscribe(value => seen.push(value));
    const b = shared$.subscribe(value => seen.push(value));

    const requests = testing.match('/api/courses');
    expect(requests.length).toBe(1);
    requests[0].flush([{ id: 'a' }]);

    expect(seen).toEqual([
      [{ id: 'a' }],
      [{ id: 'a' }]
    ]);
    a.unsubscribe();
    b.unsubscribe();
    testing.verify();
  });
});
~~~

Test này chỉ chứng minh **hai subscriptions có share một GET hay không**. Nó không chứng minh cache hết hạn đúng lúc; cũng không chứng minh `shareReplay` có thể ngăn một POST được gửi từ tab khác.

## 30. Reducer test: reference sharing và action no-op

~~~typescript
// catalogue.reducer.spec.ts
import { catalogueReducer } from './catalogue.reducer';
import { CatalogueActions } from './catalogue.actions';
import {
  CatalogueState, initialCatalogueState, initialCourses
} from './catalogue.model';

describe('catalogueReducer references', () => {
  const ready: CatalogueState = {
    ...initialCatalogueState,
    courses: initialCourses
  };

  it('loadingChanged(false) khi đã false là no-op', () => {
    const result = catalogueReducer(
      ready,
      CatalogueActions.loadingChanged({ loading: false })
    );
    expect(result).toBe(ready);
  });

  it('loading đổi nhưng courses reference vẫn nguyên', () => {
    const result = catalogueReducer(
      ready,
      CatalogueActions.loadingChanged({ loading: true })
    );
    expect(result).not.toBe(ready);
    expect(result.courses).toBe(ready.courses);
    expect(result.query).toBe(ready.query);
  });

  it('upsert cùng dữ liệu dù object mới không tạo state mới', () => {
    const result = catalogueReducer(
      ready,
      CatalogueActions.courseUpserted({
        course: { ...initialCourses[0] }
      })
    );
    expect(result).toBe(ready);
  });

  it('chỉ Course đổi mới cần reference mới', () => {
    const newCourse = {
      ...initialCourses[1],
      title: 'RxJS Advanced',
      revision: 2
    };
    const next = catalogueReducer(
      ready,
      CatalogueActions.courseUpserted({ course: newCourse })
    );

    expect(next).not.toBe(ready);
    expect(next.courses).not.toBe(ready.courses);
    expect(next.courses[0]).toBe(ready.courses[0]);
    expect(next.courses[1]).not.toBe(ready.courses[1]);
    expect(next.courses[2]).toBe(ready.courses[2]);
    expect(next.courses[1].title).toBe('RxJS Advanced');
    expect(ready.courses[1].title).toBe('RxJS Streams');
  });
});
~~~

Những assertion `toBe` kiểm tra reference identity; `toEqual` kiểm tra content. **Cần cả hai**: test chỉ dùng `toEqual` có thể bỏ sót việc clone 5.000 Course objects không cần thiết; test chỉ dùng `toBe` có thể không kiểm tra data đã được cập nhật đúng.

## 31. Test comparator chống mất revision, error và loading

### Comparator sai: chỉ so entity ID

~~~typescript
// Phản ví dụ dùng để hiểu bug, không phải policy nên áp dụng:
function sameIdOnly(a: Course, b: Course): boolean {
  return a.id === b.id;
}

it('sameIdOnly nuốt revision mới — chứng minh một regression', () => {
  const value = signal<Course>(initialCourses[0], {
    equal: sameIdOnly
  });
  value.set({
    ...initialCourses[0],
    title: 'Angular Signals 2',
    revision: 2
  });

  expect(value().revision).toBe(1);
  expect(value().title).toBe('Angular Signals');
  // Test pass để CHỈ RA tác hại của comparator sai.
});
~~~

### Comparator đúng cần định nghĩa theo view contract

~~~typescript
function sameCourseView(a: Course, b: Course): boolean {
  return a.id === b.id &&
    a.title === b.title &&
    a.category === b.category &&
    a.price === b.price &&
    a.revision === b.revision;
}

it('comparator của Course nhận diện cập nhật title/revision', () => {
  const value = signal<Course>(initialCourses[0], {
    equal: sameCourseView
  });
  const before = value();

  value.set({ ...before }); // Không có thay đổi ngữ nghĩa.
  expect(value()).toBe(before);

  value.set({ ...before, title: 'Angular 2', revision: 2 });
  expect(value()).not.toBe(before);
  expect(value().revision).toBe(2);
  expect(value().title).toBe('Angular 2');
});
~~~

Nếu một UI chỉ render title/price, có thể lập luận revision nội bộ không cần trigger view. Nhưng nếu revision dùng để chống stale writes hoặc làm invalidation key, bỏ nó ở boundary **state canonical** có thể vẫn sai; cần xác định đâu là comparator cho domain state, đâu là comparator cho view model.

### Lỗi phải là một phần của state nếu template hiển thị lỗi

~~~typescript
interface LoadVm {
  readonly courses: readonly Course[];
  readonly loading: boolean;
  readonly error: string | null;
}

// PHẢN VÍ DỤ:
function sameVmByCoursesOnly(a: LoadVm, b: LoadVm): boolean {
  return a.courses === b.courses;
}
~~~

Comparator trên có thể bỏ cả `loading=true` lẫn `error='HTTP 503'` khi array reference không đổi. Test cần riêng:

~~~typescript
it('VM phải nhận diện loading/error dù courses reference giữ', () => {
  const base: LoadVm = {
    courses: initialCourses,
    loading: false,
    error: null
  };
  const loading: LoadVm = { ...base, loading: true };
  const failed: LoadVm = {
    ...base,
    error: 'HTTP 503'
  };

  expect(sameVmByCoursesOnly(base, loading)).toBeTrue();
  expect(sameVmByCoursesOnly(base, failed)).toBeTrue();

  // Chính vì hai phép so trên đều true nên comparator này
  // KHÔNG được dùng cho VM có hiển thị loading/error.
});
~~~

Test trên là **negative demonstration**; một test hồi quy production phải chọn comparator đúng và assert `loading/error` thực sự đến template.

## 32. selectSignal/AsyncPipe: một source có ý nghĩa, tránh subscribe thừa

Một component NgRx có thể đọc derived list qua `Store.selectSignal`:

~~~typescript
import {
  ChangeDetectionStrategy, Component, inject
} from '@angular/core';
import { Store } from '@ngrx/store';
import {
  selectVisibleCourses, selectLoading
} from './catalogue.selectors';
import { CourseRowComponent } from './course-row.component';

@Component({
  standalone: true,
  imports: [CourseRowComponent],
  selector: 'app-catalogue-view',
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    @if (loading()) {
      <p role="status">Đang tải...</p>
    }
    @for (course of visibleCourses(); track course.id) {
      <app-course-row [course]="course" />
    }
  `
})
export class CatalogueViewComponent {
  private readonly store = inject(Store);
  readonly visibleCourses = this.store.selectSignal(
    selectVisibleCourses
  );
  readonly loading = this.store.selectSignal(selectLoading);
}
~~~

Với kiến trúc này, `visibleCourses` là Signal của kết quả selector và `loading` là một Signal khác. `selectVisibleCourses` memoized theo `courses/query/category`; khi loading đổi, list reference ổn định theo dữ liệu, dù spinner được cập nhật.

**Không nhất thiết chuyển mọi Observable thành Signal.** Nếu một service đã expose Observable và template dùng `AsyncPipe` đúng vòng đời, điều đó hợp lý. Vấn đề là double-subscribe cold sources và logic mapping không có memoization, không phải tên loại reactive primitive.

## 33. Không quên cancellation và response stale khi tối ưu GET

`distinctUntilChanged` giúp tránh GET thừa cho cùng filter; `switchMap` giúp hủy GET cũ khi filter mới đến. Nhưng chúng là **hai mục tiêu khác nhau**:

~~~typescript
const results$ = query$.pipe(
  distinctUntilChanged(),
  switchMap(query => api.search(query))
);
~~~

- Input query liên tiếp giống nhau: `distinctUntilChanged` bỏ giá trị sau.
- Query A rồi B: `switchMap` unsubscribe inner A trước khi chạy B.
- Query A → B → A: A cuối vẫn được chấp nhận; dữ liệu mới có thể khác A đầu.
- Một Promise SDK ngoài pipeline có callback riêng: `switchMap` **không quản lý** callback ấy.

### Bản thân request ID cũng quan trọng

Nếu nhiều writer có thể cập nhật cùng canonical state, đừng chỉ so `query==='A'` rồi chấp nhận response A1 khi UI đã tới A2. Dùng `requestId`/generation hoặc revision tại commit boundary:

~~~typescript
interface SearchState {
  readonly query: string;
  readonly requestId: string | null;
  readonly results: readonly Course[];
}

function commitSearch(
  state: SearchState,
  outcome: {
    requestId: string;
    results: readonly Course[];
  }
): SearchState {
  if (state.requestId !== outcome.requestId) return state;
  return {
    ...state,
    results: outcome.results,
    requestId: null
  };
}
~~~

Guard freshness bảo vệ correctness, không nên bị bỏ chỉ để tăng “hit rate” của comparator/cache. Một array kết quả mới có cùng IDs nhưng Course revision mới là thay đổi có ý nghĩa.

## 34. sort() trong selector có thể mutate state đầu vào

Một bug nghiêm trọng thường bị nhầm là vấn đề performance: selector nhận array từ Store rồi gọi `sort` **trực tiếp trên array ấy**.

~~~typescript
// SAI — sort mutate array ngay trong Store:
const selectSortedCoursesWrong = createSelector(
  selectCourses,
  courses => courses.sort(
    (a, b) => a.title.localeCompare(b.title)
  )
);
~~~

Nếu TypeScript khai báo `readonly Course[]`, lời gọi `sort` sẽ bị từ chối theo type; đó là điều tốt. Một cast `as Course[]` để vượt lỗi là dấu hiệu phá immutable contract. Mutate tại chỗ có thể thay dữ liệu trong cache mà không tạo state update, khiến các consumers nhìn thấy giá trị mới **nhưng không được invalidated**, làm debugging cực khó.

### Đúng: tạo array mới để sort

~~~typescript
export const selectSortedCourses = createSelector(
  selectCourses,
  courses => [...courses].sort(
    (a, b) => a.title.localeCompare(b.title)
  )
);
~~~

Với input `courses` reference ổn định, projector memoization giữ sorted output. Nếu courses đổi thật, phép sort mới là cần thiết. Nếu sort theo category/price/order từ UI, đưa các tham số đó vào input selectors để memoization chính xác.

### Test không mutate input

~~~typescript
it('selector sort không thay original Store array', () => {
  const courses = Object.freeze([
    { ...initialCourses[1] },
    { ...initialCourses[0] }
  ]);

  const root: RootState = {
    catalogue: {
      ...initialCatalogueState,
      courses
    }
  };
  const result = selectSortedCourses(root);

  expect(result.map(course => course.id)).toEqual(['a', 'b']);
  expect(root.catalogue.courses.map(course => course.id))
    .toEqual(['b', 'a']);
  expect(result).not.toBe(root.catalogue.courses);
});
~~~

Sử dụng `Object.freeze` trong test để phát hiện đường đi cố mutate source. Nó chỉ đóng băng array; nếu Course có nested mutable objects, cần kiểm tra sâu theo domain. Cũng đừng kết luận một selector cứ trả array mới là sai: **khi input thực đổi**, array mới là kết quả bình thường và đúng.

## 35. Kích thước dữ liệu và lựa chọn tối ưu khác nhau

Với 20 Course objects, mọi thứ có thể đủ nhanh. Với 50.000 Course objects và filter/sort mỗi keystroke, chi phí thay đổi đáng kể. Nhưng giải pháp không tự động là deep equality:

| Vấn đề đo được | Hướng xử lý đầu tiên | Chưa nên làm |
| --- | --- | --- |
| Loading khiến filter lại dù list không đổi | Narrow selector inputs | Deep compare toàn feature |
| Same course snapshot bị clone hàng loạt | Reducer structural sharing | Comparator stringify 50.000 items |
| Mỗi phím gõ gửi GET | Chuẩn hóa + debounce đúng policy | Chặn mọi request có cùng ID suốt phiên |
| Cùng GET bị subscribe 3 lần | Shared source/cache owner rõ | So response arrays sau khi đã gửi 3 GET |
| View phải giữ 20.000 DOM rows | Virtualization/pagination, track key | Chỉ thêm memoized selector rồi kỳ vọng DOM hết nặng |
| List reorder làm focus/local row state sai | Track stable entity key | Track `$index` với list reorder |
| Title mới không hiển thị | Sửa mutation/comparator semantics | Gọi `detectChanges` vòng lặp |
| 1000 selectors được tạo theo từng query | Tái dùng instance, bounded cache | Map vô hạn selectors |
| API stale result ghi đè | switchMap/requestId/revision guard | Dedupe theo entity ID đơn thuần |

### Độ phức tạp không thay cho profiling

Nói phép lọc danh sách có độ phức tạp `O(n)` là đúng ở mức thuật toán, nhưng chưa xác định **nó chiếm bao nhiêu phần thời gian thực**. Có thể bottleneck là layout, template expression, image decoding hoặc network. Đo toàn luồng, rồi ưu tiên tối ưu điểm có ảnh hưởng tới trải nghiệm.

## 36. Stress test 1.000 lần cập nhật cờ không liên quan

Một test có tính tái lập cao dùng counters thay vì thời gian tính bằng millisecond. Chúng ta xác nhận selector tính toán tốn kém **không chạy lại** khi chỉ `loading` đổi:

~~~typescript
it('1000 loading toggles không chạy filter projector lại', () => {
  const { selector, getRuns } = makeVisibleSelectorForTest();
  let state: RootState = {
    catalogue: {
      ...initialCatalogueState,
      courses: initialCourses,
      query: 'angular'
    }
  };

  const first = selector(state);
  expect(getRuns()).toBe(1);

  for (let index = 0; index < 1000; index++) {
    state = {
      catalogue: {
        ...state.catalogue,
        loading: index % 2 === 0
      }
    };
    const current = selector(state);
    expect(current).toBe(first);
  }

  expect(getRuns()).toBe(1);
});
~~~

Test này chứng minh **projector count**, không nói component được check bao nhiêu lần. Đừng kết luận mọi loading toggles đều dư: nếu spinner/HTTP state thực sự đổi, `loading` update có thể cần thiết; mục tiêu là không lọc lại 1.000 lần.

### Test broad selector để chứng minh khác biệt

~~~typescript
it('broad selector lọc lại khi feature reference đổi', () => {
  let runs = 0;
  const broad = createSelector(
    selectCatalogue,
    state => {
      runs++;
      return state.courses.filter(course =>
        course.title.toLowerCase().includes(state.query)
      );
    }
  );

  let state: RootState = {
    catalogue: {
      ...initialCatalogueState,
      courses: initialCourses,
      query: 'angular'
    }
  };
  broad(state);
  for (let index = 0; index < 10; index++) {
    state = {
      catalogue: {
        ...state.catalogue,
        loading: index % 2 === 0
      }
    };
    broad(state);
  }

  expect(runs).toBe(11);
});
~~~

So sánh hai test chứng minh **đúng nguyên nhân**: projector phụ thuộc feature root vs các trường có liên quan. Cả hai vẫn có thể trả list content đúng, nhưng khác chi phí.

## 37. Dùng dữ liệu version/revision để tránh đánh đồng cache và freshness

Ngay cả khi hai arrays chứa cùng danh sách IDs, entity có thể đã đổi nội dung:

~~~text
Response 1:
  [{id:"b", title:"RxJS Streams", revision:1}]

Response 2:
  [{id:"b", title:"RxJS Advanced", revision:2}]
~~~

Một comparator so chỉ danh sách IDs sẽ trả **bằng nhau**, làm downstream không thấy title mới. Một cache có khóa `'/api/courses'` nhưng không xét tenant/query/revision/invalidation có thể giữ dữ liệu stale.

### Khóa cache phải bao gồm input quyết định kết quả

Ví dụ logic:

~~~text
Cache key = (
  authenticatedTenant,
  user-visible permission scope,
  query,
  category,
  sort,
  page,
  locale
)
~~~

Không phải mọi API đều cần tất cả trường đó. Chỉ đưa field thực sự làm thay kết quả vào key, nhưng **không bỏ identity/permission scope** khi response phụ thuộc người dùng. Key cache là cơ chế phân vùng dữ liệu, không phải authentication; backend vẫn phải kiểm tra quyền.

### Khi data thay đổi ở server

Ngay cả cache key đúng vẫn cần refresh/invalidation khi server có cập nhật. Một `shareReplay` hoặc memoized selector local không tự biết revision authoritative đã tăng. Nếu có optimistic update hoặc NgRx Entity cache, version conflict handling cần được test riêng, không dùng `Object.is`/`distinctUntilChanged` để chọn winner.

## 38. Diagnostic decision tree

~~~mermaid
flowchart TD
    START["Người dùng thấy lag/stale UI"]
    NET{"Có HTTP trùng?"}
    EMIT{"RxJS input emit lặp?"}
    RED{"Reducer no-op có tạo state mới?"}
    SEL{"Projector filter chạy lại?"}
    SIG{"Computed dependency quá rộng?"}
    DOM{"DOM nodes có bị thay?"}
    FIXNET["Kiểm tra subscriptions/share/trigger"]
    FIXEMIT["Comparator/normalize đúng source"]
    FIXRED["Return state và structural sharing"]
    FIXSEL["Input selector hẹp, cache ổn định"]
    FIXSIG["Đọc đúng slices, comparator an toàn"]
    FIXDOM["track ID + OnPush + virtualization nếu cần"]
    END["Đo trước-sau và test correctness"]
    START --> NET
    NET -->|Có| FIXNET --> END
    NET -->|Không| EMIT
    EMIT -->|Có| FIXEMIT --> END
    EMIT -->|Không| RED
    RED -->|Có| FIXRED --> END
    RED -->|Không| SEL
    SEL -->|Có| FIXSEL --> END
    SEL -->|Không| SIG
    SIG -->|Có| FIXSIG --> END
    SIG -->|Không| DOM
    DOM -->|Có| FIXDOM --> END
    DOM -->|Không| END
~~~

Sơ đồ là **thứ tự điều tra gợi ý**, không phải luật “thấy một nguyên nhân thì không cần kiểm tra các tầng còn lại”. Một màn hình có thể vừa tạo GET trùng vừa sort mutate state. Khi performance và correctness đều lỗi, nên ưu tiên sửa mutation/stale data trước khi tối ưu CPU.

## 39. Những anti-pattern hay gặp

| Anti-pattern | Triệu chứng | Thay bằng |
| --- | --- | --- |
| `map(c => ({...c}))` sau mọi action | Rows nhận object references mới | Structural sharing có điều kiện |
| No-op reducer `return {...state}` | Feature reference đổi giả | `return state` |
| Selector lọc từ toàn feature object | Loading/error kích hoạt filter | Select courses/query/category |
| Tạo selector factory mỗi lượt render | Cache mất và CPU tăng | Selector instance ổn định |
| Dùng `filter/sort` trực tiếp trong template | Mỗi check cấp phát array | Selector/computed/pure pipe phù hợp |
| `Array.sort()` trực tiếp trong selector | Mutate Store state | `[...courses].sort(...)` |
| Signal `set(sameArray)` sau mutation | Không invalidation | Copy-on-write |
| Comparator chỉ so `id` cho Course data | Title/price/revision stale | So các field có nghĩa hoặc dùng reference immutable |
| Comparator chỉ so courses cho VM | Loading/error bị nuốt | So đầy đủ VM contract |
| `JSON.stringify` mọi state lớn | So sánh đắt, sai dữ liệu phi JSON | Narrow input + immutable sharing |
| `distinctUntilChanged` cho mọi user commands | Refresh/retry bị bỏ | Tách input state và command events |
| `shareReplay` sinh mới trong mỗi method call | Vẫn gửi nhiều GET | Một shared source instance/cache có owner |
| `shareReplay` giữ data vô hạn | Stale/memory tăng | Invalidation và lifecycle policy |
| `@for track $index` khi reorder | Row local state/focus theo vị trí | Track stable entity ID |
| Nghĩ OnPush không bao giờ check lại | Bỏ sót signal/event triggers | Profiling thực tế |
| Dựa vào số lần ngDoCheck để suy DOM tạo lại | Chẩn đoán sai tầng | Test DOM identity/Performance |
| Cache key không gồm tenant/permissions | Dữ liệu trộn người dùng | Scope cache đúng + authorization |
| Dedupe response theo IDs trước khi so revision | Bỏ title mới | Freshness/version-aware commit |
| Tối ưu không có baseline | Không biết sửa có ích không | Measurement + regression test |
| Timing assertion cứng trên CI | Test flaky | Structural counters, benchmark riêng |

### Đừng tự tạo vòng lặp từ instrumentation

Một anti-pattern khác là đọc một Signal và cập nhật **Signal khác trong computed/effect** chỉ để lưu số lần selector chạy; update ấy có thể làm chẩn đoán tự kích hoạt thêm checks. Dùng counters local trong test hoặc công cụ profiler, không biến instrumentation thành một reactive dependency của feature.

## 40. Checklist code review

Trước khi merge một thay đổi “tối ưu update”:

1. **Tầng vấn đề:** update dư là HTTP, emission, reducer, projector, computed, check hay DOM?
2. **Baseline:** có phép đo/tập thao tác tái lập trước khi sửa?
3. **Source identity:** cùng cold Observable có bị subscribe ngoài ý muốn nhiều lần không?
4. **RxJS equality:** đã chuẩn hóa và so đúng input query/filter chưa?
5. **Command semantics:** manual refresh/retry cùng ID có bị comparator nuốt không?
6. **Reducer no-op:** action không đổi gì có trả **same state reference**?
7. **Structural sharing:** chỉ object/array thực sự đổi mới có reference mới?
8. **Immutability:** có dùng `sort/push/splice` trên Store state không?
9. **Selector inputs:** derived list có thật sự cần cả `loading/error` không?
10. **Selector instance:** có đang tạo selectors trong getter/template/lặp render?
11. **Projector counter:** loading-only update có làm lọc/sort lại không?
12. **Signal dependencies:** computed có đọc root state quá rộng hoặc incidental signals?
13. **Custom equal:** mọi field có ý nghĩa (title, price, revision, loading, error) có được xét?
14. **Equality cost:** comparator có đắt hơn phép tính được tránh?
15. **View binding:** có tính toán nặng/cấp phát mới trong template method?
16. **OnPush:** đã hiểu trigger view check, không dùng OnPush như giải pháp thần kỳ?
17. **DOM identity:** `@for track` theo key ổn định, không theo `$index` khi reorder?
18. **Row data:** cùng ID nhưng nội dung mới có được cập nhật trong DOM?
19. **Data freshness:** request ID/revision guard có bỏ response stale nhưng nhận response mới?
20. **Cache scope:** query/tenant/user/locale/permission được phân vùng phù hợp?
21. **Cache invalidation:** API server có thay đổi thì refresh/revalidation thế nào?
22. **Memory/lifecycle:** shared Observables/selectors có được dọn khi owner biến mất?
23. **Tests:** có test reference identity **và** semantic correctness?
24. **Benchmarks:** có đo nhiều lượt, workload đại diện, tránh assertion ms cứng trong CI?
25. **Production safety:** instrumentation có lộ query/PII hoặc làm chậm chính trải nghiệm?

## 41. Bài tập tổng hợp: trang Catalogue bị update thừa

### Đầu vào

Trang Angular dùng NgRx global Store cho catalogue. Dữ liệu:

~~~typescript
const exerciseCourses: readonly Course[] = [
  {
    id: 'a',
    title: 'Angular Signals',
    category: 'frontend',
    price: 100,
    revision: 1
  },
  {
    id: 'b',
    title: 'RxJS Streams',
    category: 'frontend',
    price: 80,
    revision: 1
  },
  {
    id: 'c',
    title: 'Database Fundamentals',
    category: 'backend',
    price: 90,
    revision: 1
  }
];
~~~

Feature state ban đầu:

~~~typescript
const exerciseState: CatalogueState = {
  courses: exerciseCourses,
  query: 'angular',
  category: null,
  loading: false,
  error: null
};
~~~

Các tình huống cần chạy lần lượt:

~~~text
1. loadingChanged(true).
2. loadingChanged(false).
3. queryChanged('angular') — cùng normalized query.
4. courseUpserted({...course b, title:'RxJS Advanced', revision:2}).
5. Query Changed('rxjs').
6. Gõ lại Query Changed('rxjs') không đổi.
7. User bấm Refresh với cùng query 'rxjs'.
8. loadFailed('HTTP 503').
9. Reorder courses [c,a,b] theo một response hợp lệ.
~~~

### Code lỗi được giao để chẩn đoán

~~~typescript
// PHẢN VÍ DỤ 1: reducer clone toàn bộ records mọi action.
function naiveReducer(
  state: CatalogueState
): CatalogueState {
  return {
    ...state,
    courses: state.courses.map(course => ({ ...course }))
  };
}

// PHẢN VÍ DỤ 2: selector dùng cả feature state.
const badSelector = createSelector(
  selectCatalogue,
  state => state.courses.filter(course =>
    course.title.toLowerCase().includes(state.query)
  )
);

// PHẢN VÍ DỤ 3: comparator so ID, bỏ title/revision.
const badCompare = (a: Course, b: Course) =>
  a.id === b.id;

// PHẢN VÍ DỤ 4: lọc cả retry command theo query.
const allRequests$ = requestEvents$.pipe(
  distinctUntilChanged((a, b) => a.query === b.query)
);

// PHẢN VÍ DỤ 5: row dùng vị trí thay vì entity identity.
// @for (course of visibleCourses(); track $index) { ... }
~~~

Ở đây `requestEvents$` là nguồn event giả định, có cả filter change và manual refresh. Snippet cố tình sai để phân tích, không phải code production hoàn chỉnh.

### Phần A — Phân biệt công việc cần thiết

Đối với từng bước 1–9, trả lời:

- Có cần thay **root feature state** không?
- Có cần tạo `courses` array mới không?
- Có cần chạy lại `visibleCourses` projector không?
- UI phải hiển thị dữ liệu nào thay đổi?
- Nếu input query giống, hành động ấy là state echo hay manual refresh thật?

Không cộng các bước thành một snapshot duy nhất; đánh giá theo từng event và điều kiện.

### Phần B — Sửa reducer/selector

1. Viết reducer `loadingChanged` trả nguyên state nếu cờ không đổi.
2. Viết `courseUpserted` giữ references của những Course không thay đổi.
3. Viết input selectors `selectCourses`, `selectQuery`, `selectCategory` và derived list từ đúng ba input ấy.
4. Đo số lần projector trên chuỗi **chỉ thay loading**.
5. Không dùng `sort` trực tiếp trên array đọc từ Store.
6. Giải thích vì sao một `LoadVm` có cả courses/loading/error không được so bằng courses reference đơn thuần.

### Phần C — Sửa RxJS

1. Áp normalization lên query trước `distinctUntilChanged`.
2. Dedupe những snapshot filter giống nhau **liên tiếp**.
3. Đưa manual refresh vào một event branch riêng, vẫn có thể gửi GET khi query không đổi.
4. Dùng `switchMap` cho GET latest-only; giải thích chính xác giới hạn cancellation của nó.
5. Nếu hai widgets cùng dùng `http.get('/api/courses')`, viết test chứng minh trước/sau sharing theo đúng source instance.

### Phần D — Test UI và dữ liệu

1. Khởi tạo component `OnPush` và render list có `@for track course.id`.
2. Đảo thứ tự [a,b,c] → [c,a,b], giữ references của `li[data-course-id]`.
3. Thay title/revision Course b, chứng minh DOM vẫn có row b **nhưng text được cập nhật**.
4. Thay `loading=false → true`, chứng minh spinner đổi và visible list vẫn đúng.
5. Đặt comparator cố tình chỉ so ID, giải thích vì sao title test phải fail.
6. Thử cùng query hai lần và bấm Refresh, chứng minh lần Refresh không bị chặn bởi filter comparator.

### Phần E — Thiết kế phép đo

Đề cho số liệu **giả định** trong một lần tương tác:

| Chỉ số | Trước tối ưu |
| --- | ---: |
| Query input snapshots | 20 |
| Normalized query changes | 9 |
| HTTP GET attempts | 20 |
| Loading-only actions | 12 |
| Expensive selector projector runs | 32 |
| DOM rows recreated khi reorder | 150 |

Hãy nêu **ít nhất ba giả thuyết** từ số đo này, và một phép kiểm chứng cho mỗi giả thuyết. Không khẳng định số lượng HTTP lý tưởng bằng đúng 9 khi đề chưa cho biết bao nhiêu manual refresh hoặc những nguồn GET khác.

### Phần F — Sự kiện bất đồng bộ và cache

~~~text
t0  GET query=A requestId=r1
t1  GET query=B requestId=r2
t2  GET query=A requestId=r3
t3  Callback SDK r1 trả Course A revision 1
t4  HTTP r3 trả Course A revision 2
~~~

Giải thích:

- `distinctUntilChanged` trên query có lọc A lần thứ hai (sau B) không?
- `switchMap` có quản lý callback SDK nằm ngoài pipeline HTTP không?
- Guard ở điểm commit nên dựa trên entity ID hay request ID/generation?
- Cache comparator chỉ so Course IDs sẽ có rủi ro gì khi revision tăng?
- Nếu `shareReplay` giữ kết quả của tenant khác, tối ưu có được xem là thành công không?

## 42. Đáp án tự đối chiếu

### Phần A — Các thay đổi cần thiết

| Bước | Root state | Courses ref | Visible projector | Ý nghĩa |
| ---: | --- | --- | --- | --- |
| 1. Loading true | Mới | Giữ | Không cần | Spinner bật |
| 2. Loading false | Mới | Giữ | Không cần | Spinner tắt |
| 3. Query 'angular' lần nữa | Giữ | Giữ | Không cần | No-op filter |
| 4. Course b title/revision mới | Mới | Mới | Cần khi derived list được đọc | Dữ liệu b mới phải có thể thấy |
| 5. Query 'rxjs' | Mới | Giữ | Cần | List chuyển sang b |
| 6. Query 'rxjs' lần nữa | Giữ | Giữ | Không cần | No-op |
| 7. Manual Refresh 'rxjs' | Lệnh mới tùy state loading | Không cần đổi ngay | Không chỉ vì click | GET chủ động vẫn chạy |
| 8. Load Failed 503 | Mới | Giữ | Không cần | Error hiển thị |
| 9. Reorder [c,a,b] | Mới | Mới | Cần khi list đọc | DOM row theo ID được tái sử dụng |

Ở bước 4, dù `query='angular'` có thể khiến Course b không nằm trong filtered result, `courses` input đã thay; selector có thể chạy lại để chứng minh derived result. Một comparator kết quả an toàn có thể giữ downstream list nếu output thật không đổi, nhưng **không được bỏ update entity b khỏi canonical state**. Nếu UI có nơi khác hiển thị Course b, title/revision mới vẫn phải được quan sát.

Ở bước 7, reducer có thể cập nhật `loading` khi request bắt đầu, nhưng không cần tự clone courses hoặc lọc lại list chỉ vì user bấm Refresh.

### Phần B — Reducer và selector

Reducer `loadingChanged` nên `return state` nếu giá trị mới bằng cũ. Với upsert, trả state cũ nếu Course không đổi theo semantic comparator, còn khi title/revision đổi thì tạo array mới, chỉ tạo object mới cho Course b, giữ object a/c cũ. Derived selector nhận input `(courses, query, category)`; loading không phải một input. `sort` trên state array phải được thay bằng copy rồi sort.

### Phần C — Event và HTTP

Query state snapshots có thể đi qua normalization + `distinctUntilChanged`. Manual Refresh là **command** phải có nhánh riêng, không bị comparator của filter ngăn. `switchMap` latest-only có thể unsubscribe GET cũ trong chính pipeline; callback Promise ngoài pipeline, backend side effect và request từ Effect instance khác không được bảo vệ bằng một `switchMap` này. Hai widgets chỉ chia sẻ GET khi sử dụng một shared Observable/caching layer có owner rõ ràng.

### Phần D — View

`@for track course.id` giữ association row theo entity khi reorder; test so DOM references bằng `toBe`. Cùng ID nhưng title mới thì row text phải cập nhật. `loading` chỉ thay spinner; filtered list vẫn có cùng dữ liệu/reference nếu dependency không đổi. Comparator chỉ so ID sẽ làm mất title/revision mới và phải bị loại.

### Phần E — Giả thuyết kiểm chứng

Ba giả thuyết hợp lý:

1. **Query input lặp:** 20 snapshots nhưng 9 normalized changes; kiểm chứng bằng `tap` trước/sau comparator. Nếu có manual refresh, phải phân loại trước khi kết luận emission nào dư.
2. **Selector quá rộng/reducer clone toàn bộ:** 12 loading-only actions nhưng 32 projector runs; kiểm chứng bằng projector counter khi chỉ toggle loading trên một dataset cố định.
3. **Track key không ổn định:** reorder tạo lại 150 rows; kiểm chứng bằng giữ DOM element references qua reorder và theo dõi chính xác key.

Giả thuyết thứ tư: 20 GET attempts có thể do hai consumers subscribe một cold HTTP Observable độc lập; kiểm chứng với `HttpTestingController.match` và thay bằng shared source có chủ đích. Không suy số GET “tối ưu” cụ thể từ dataset khi đề chưa cho số manual refresh/route changes.

### Phần F — Freshness

A → B → A vẫn phát A cuối với `distinctUntilChanged` chuẩn. `switchMap` không quản lý Promise SDK callback ngoài pipeline. Commit phải so `requestId=r3`/generation thay vì chỉ Course ID=A để chặn r1. Nếu Course A có revision 2, comparator chỉ so ID sẽ đánh đồng revision 1 với revision 2 — lỗi dữ liệu stale. Cache phải phân vùng đúng tenant/identity và có revalidation; dữ liệu người dùng khác bị trộn là vi phạm correctness/security, không phải tối ưu.

## 43. Câu hỏi tự đánh giá

### 1. Hai arrays bằng nhau theo `toEqual` nhưng khác `toBe`, có chắc là bug?

Không. Nếu dữ liệu mới thực sự đến, array mới có thể hợp lý. Đó là **dấu hiệu cần điều tra** khi input business không đổi, đặc biệt nếu projector được gọi lại chỉ do loading flag thay đổi.

### 2. NgRx selector memoization có thay thế `@for track` không?

Không. Selector kiểm soát recomputation/output reference; `track` kiểm soát identity của DOM rows khi list thay đổi/reorder. Cả hai giải quyết tầng khác nhau.

### 3. Comparator chỉ so ID cho Course có an toàn không?

Chỉ nếu giá trị đang so **thật sự chỉ biểu diễn identity**. Với Course object chứa title/price/revision mà view hoặc freshness logic cần, so ID là không đủ.

### 4. Vì sao `JSON.stringify` cả state thường không phải giải pháp tốt?

Nó duyệt/cấp phát theo kích thước state, có giới hạn với dữ liệu phi JSON và có thể mắc lỗi semantics. Thường nên giảm dependency scope và dùng immutable structural sharing.

### 5. Vì sao component được check một lần không đồng nghĩa DOM row được dựng lại?

Change detection có thể đánh giá binding nhưng không thay node khi kết quả không đổi. DOM identity phải kiểm tra riêng bằng element reference/Performance trace.

### 6. Tại sao một lần bấm Refresh cùng query vẫn phải được xử lý?

Vì đó là **intent mới**, không chỉ một snapshot filter trùng. Dedupe state echoes và điều phối commands là hai bài toán riêng.

### 7. Có nên deep compare 50.000 Courses trước mọi Signal.set?

Không mặc định. So sánh ấy có thể tốn hơn việc tính toán cần tránh. Cần đo bottleneck và thường ưu tiên structural sharing/normalized entity cache trước.

### 8. Vì sao kiểm thử projector count hữu ích hơn assertion “lọc dưới 1 ms” trên CI?

Count xác minh dependency/memoization cấu trúc theo cách deterministic; timing chịu nhiễu CPU/JIT/GC và môi trường shared CI. Benchmark timing vẫn hữu ích nếu được làm trong môi trường có kiểm soát.

### 9. Nếu selector không chạy lại khi loading đổi, tại sao OnPush component vẫn check?

Vì loading indicator có thể cần cập nhật; event, Signal hoặc `AsyncPipe` thay đổi có thể kích hoạt check theo cơ chế Angular. Đó không chứng minh projector hay DOM list đã chạy lại.

### 10. Vì sao mutation cùng reference còn nguy hiểm hơn cập nhật dư?

Nó có thể khiến cache/Signals giữ giá trị derived cũ trong khi object bên dưới đã thay; UI xuất hiện dữ liệu không đồng nhất. Cần bảo vệ immutability ở reducer/adapter và test không-mutate input.

### 11. Bộ nhớ dùng cho selector cache có tự miễn phí không?

Không bảo đảm. Selector instances được giữ bởi các references còn sống; một map toàn bộ queries/IDs từng gõ có thể giữ nhiều caches. Thiết kế cache cần giới hạn kích thước, scope owner và chiến lược dọn phù hợp.

### 12. Có cần dùng deep equality khi API liên tục trả data trùng?

Chỉ sau khi xác định rõ boundary và chi phí. Một data adapter/normalized entity store có thể giữ stable references cho entities không đổi. Nếu phải so semantic equality, hãy định nghĩa đầy đủ field có ý nghĩa và đo overhead của phép so.

## 44. Tài liệu tham khảo và điểm kiểm tra phiên bản

- [Angular — Signals](https://angular.dev/guide/signals): `signal`, `computed`, dependency tracking, effect và equality.
- [Angular — ChangeDetectionStrategy](https://angular.dev/api/core/ChangeDetectionStrategy): semantics của `OnPush`.
- [Angular — Skipping component subtrees](https://angular.dev/best-practices/skipping-subtrees): những trigger làm Angular kiểm tra OnPush views.
- [Angular — Control flow](https://angular.dev/guide/templates/control-flow): `@for`, `track` và DOM identity.
- [Angular — Angular DevTools](https://angular.dev/tools/devtools): công cụ inspect và profiling ứng dụng Angular.
- [Angular — RxJS interop](https://angular.dev/ecosystem/rxjs-interop): `toSignal`, `toObservable` và lifecycle.
- [Angular — HTTP testing](https://angular.dev/guide/http/testing): kiểm tra số requests và cancellation.
- [NgRx — Selectors](https://ngrx.io/guide/store/selectors): `createSelector`, memoization và composed selectors.
- [NgRx — Reducers](https://ngrx.io/guide/store/reducers): pure reducers, state immutability.
- [NgRx — SignalStore](https://ngrx.io/guide/signals/signal-store): `withState`, `withComputed`, `withMethods` và `patchState`.
- [NgRx — Store DevTools](https://ngrx.io/guide/store-devtools): quan sát action/state trong quá trình chẩn đoán.
- [RxJS — distinctUntilChanged](https://rxjs.dev/api/operators/distinctUntilChanged): cách so các emissions liền kề.
- [RxJS — shareReplay](https://rxjs.dev/api/operators/shareReplay): multicasting/replay và refCount.
- [RxJS — switchMap](https://rxjs.dev/api/operators/switchMap): latest-only inner subscription cancellation.
- [MDN — Performance API](https://developer.mozilla.org/en-US/docs/Web/API/Performance): `performance.now`, marks và measurements.
- [Chrome DevTools — Performance](https://developer.chrome.com/docs/devtools/performance/): ghi trace, phân tích script/style/layout/paint.

**Theo phiên bản dự án:** API `@for`, `Store.selectSignal`, `withComputed` và tùy chọn comparator có thể có khác biệt giữa các bản Angular/NgRx. Khi đem snippets vào dự án thật, cần dùng version tương thích giữa Angular, NgRx và RxJS; xác minh import, cấu hình TestBed và lựa chọn profiler theo tài liệu chính thức của phiên bản đang chạy. Các số liệu hiệu năng giả định trong bài chỉ phục vụ phân tích, **không phải benchmark đã đo trên dự án của người học**.

## Tổng kết

**Chẩn đoán update thừa từ comparator, reference và selector** là phân tích đúng **nguồn gốc công việc**, không chỉ làm ít emissions nhất có thể. Ở RxJS, `distinctUntilChanged` loại những giá trị **liền kề** tương đương nhưng không nên lọc mất user intent Refresh/retry. Ở reducer, `return state` khi no-op và **structural sharing** giữ references ổn định mà vẫn phát hiện thay đổi thật. Ở NgRx, `createSelector` nên nhận các input **đúng dependency** để projector không lọc/sort lại khi `loading/error` không liên quan thay đổi. Ở Signals, `computed`/`withComputed` giúp cache derived state, nhưng comparator sai hoặc mutate object tại chỗ có thể làm UI **stale**. Ở Angular, `OnPush` giảm công việc kiểm tra không cần thiết, còn `@for track` bảo vệ DOM identity; chúng không thay thế memoization của dữ liệu hay kiểm soát HTTP subscriptions. Cách tối ưu bền vững là **đo đúng tầng, sửa một nguyên nhân, kiểm tra correctness bằng test reference/semantic/DOM, rồi đo lại trước–sau** — tuyệt đối không đổi tính đúng đắn lấy một biểu đồ CPU thấp hơn.
