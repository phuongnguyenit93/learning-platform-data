# Tránh tạo selector instance mới trong đường render

Một trang chi tiết khóa học trong Angular hiển thị tên khóa học, số bài đã học và danh sách bài. Dữ liệu lưu trong NgRx Store; component đọc qua selector. Ở phiên bản đầu, lập trình viên viết một getter tạo `createSelector(...)` hoặc `store.select(...)` mỗi khi template cần dữ liệu. Màn hình vẫn có thể hiển thị đúng, nhưng **mỗi lần change detection** lại có cơ hội tạo thêm selector instance, làm bộ nhớ đệm (*memoization*) khó phát huy tác dụng, đồng thời tạo Observable mới khiến `AsyncPipe` có thể unsubscribe/subscribe lại.

Bài học **“Tránh tạo selector instance mới trong đường render”** thuộc chương **Selector** của module **ANGULAR_REACTIVE_PROGRAMMING**. Phạm vi module là tổ chức trạng thái và luồng sự kiện trong Angular với **Signals, RxJS và NgRx**, kết hợp dữ liệu đồng bộ/bất đồng bộ, kiểm soát đăng ký, hủy yêu cầu cũ và kiểm thử các chuyển đổi trạng thái.

**Mục tiêu thiết kế:** *định nghĩa selector một lần ở phạm vi sở hữu thích hợp; dùng lại chính selector đó khi render; tạo selector động khi đầu vào mang ý nghĩa nghiệp vụ thật sự thay đổi, không phải khi Angular đánh giá lại một biểu thức.*

Sau bài học, bạn sẽ:

1. Phân biệt **selector definition/instance**, **projector execution**, **Observable subscription** và **template rendering**.
2. Hiểu vì sao mỗi lời gọi `createSelector(...)` thường tạo một bộ memoization riêng.
3. Nhận diện các anti-pattern tạo selector/Observable/Signal trong getter, method gọi từ template và vòng lặp render.
4. Định nghĩa selector module-level và giữ kết quả `store.select(...)` như một property ổn định.
5. Xử lý selector factory có tham số ID cố định hoặc ID thay đổi theo Router.
6. Chọn giữa `switchMap` với selector factory và selector ổn định + `selectSignal`/`computed`.
7. Dùng cache theo khóa có giới hạn khi cần dùng lại selector factory, đồng thời tránh giữ selector vô hạn.
8. Tách state gốc, dữ liệu dẫn xuất và side effect theo đúng ranh giới.
9. Giữ structural sharing trong reducer để selector không phải tính lại không cần thiết.
10. Viết unit/integration test đo **tham chiếu selector**, số lần chạy projector, subscription và điều hướng A → B.

## 1. Selector làm gì — và “instance mới” nghĩa là gì?

Trong NgRx, selector là **hàm thuần chọn hoặc dẫn xuất dữ liệu từ state**. `createSelector` kết hợp input selectors và một hàm projector; kết quả thường được memoize theo input của chính selector instance.

Giả sử state:

```ts
interface Course {
  readonly id: string;
  readonly title: string;
}

interface CatalogState {
  readonly entities: Readonly<Record<string, Course>>;
  readonly selectedId: string | null;
}

interface AppState {
  readonly catalog: CatalogState;
}
```

Một selector thuần đơn giản:

```ts
import { createSelector } from '@ngrx/store';

const selectCatalog = (state: AppState) => state.catalog;
const selectEntities = createSelector(
  selectCatalog,
  catalog => catalog.entities,
);

const selectSelectedId = createSelector(
  selectCatalog,
  catalog => catalog.selectedId,
);

const selectSelectedCourse = createSelector(
  selectEntities,
  selectSelectedId,
  (entities, id) => id === null ? null : entities[id] ?? null,
);
```

Dòng `createSelector(...)` **tạo ra một selector instance** — tức một hàm có vùng nhớ memoization riêng.

```ts
const sameA = selectSelectedCourse;
const sameB = selectSelectedCourse;
console.log(sameA === sameB); // true
```

Nhưng:

```ts
const first = createSelector(selectEntities, entities => entities['A']);
const second = createSelector(selectEntities, entities => entities['A']);

console.log(first === second); // false
```

Hai selector có thể chứa logic giống hệt nhưng không cùng instance, không dùng chung lịch sử memoization của projector.

**Phân biệt bốn thao tác thường bị đánh đồng:**

| Thao tác | Ý nghĩa | Có tạo selector instance mới không? |
| --- | --- | --- |
| `createSelector(...)` | Tạo selector với projector và memoization | **Có** |
| `selectSelectedCourse(rootState)` | Gọi selector đã có để tính/đọc kết quả | **Không** |
| `store.select(selectSelectedCourse)` | Tạo Observable chọn state từ Store | Không tạo selector mới nếu đối số ổn định; **tạo Observable mới** |
| `store.selectSignal(selectSelectedCourse)` | Tạo một Signal đọc state từ Store | Không tạo selector mới nếu đối số ổn định; **tạo Signal mới** |
| `computed(() => ...)` | Tạo Angular computed Signal | **Tạo computed mới**, dù không phải NgRx selector |
| `course()` | Đọc Signal đã tạo | Không |

**Kết luận ban đầu:** gọi selector hoặc đọc Signal **không phải vấn đề tự thân**. Vấn đề là **xây lại các đối tượng phản ứng có bộ nhớ/lifecycle** mỗi lần render.

## 2. Đường render trong Angular có thể đánh giá biểu thức nhiều lần

Angular có thể đánh giá lại template bindings mỗi khi thực hiện change detection. Mức độ phụ thuộc ứng dụng, change-detection strategy, event, Signal dependencies và framework version; không nên dựa vào một con số “luôn chạy N lần”.

Phản ví dụ:

```ts
import { Component, inject } from '@angular/core';
import { Store, createSelector } from '@ngrx/store';
import { AsyncPipe } from '@angular/common';

@Component({
  selector: 'app-course-bad',
  standalone: true,
  imports: [AsyncPipe],
  template: `
    @if (course$ | async; as course) {
      <h1>{{ course.title }}</h1>
    }
  `,
})
export class CourseBadComponent {
  private readonly store = inject(Store<AppState>);

  readonly courseId = 'A';

  // SAI: mỗi lần template đọc course$ lại tạo selector và Observable.
  get course$() {
    const selector = createSelector(
      selectEntities,
      entities => entities[this.courseId] ?? null,
    );

    return this.store.select(selector);
  }
}
```

Tại mỗi lần getter chạy:

1. `createSelector` tạo một **instance mới**.
2. `store.select` tạo một **Observable mới**.
3. `AsyncPipe` thấy input Observable khác tham chiếu so với lần trước.
4. `AsyncPipe` có thể hủy subscription cũ và đăng ký Observable mới.
5. Projector mới chưa có cache của instance cũ, nên dễ phải tính lại.

```text
Change detection #1:
  getter → Selector S1 → Observable O1 → AsyncPipe subscribe O1

Change detection #2:
  getter → Selector S2 → Observable O2 → AsyncPipe đổi O1→O2

Change detection #3:
  getter → Selector S3 → Observable O3 → AsyncPipe đổi O2→O3
```

Ví dụ dùng Store nên **không được suy ra** mỗi lần như vậy sẽ tự gửi HTTP: `store.select(...)` đọc Store, không phải `HttpClient.get(...)`. Nhưng nếu getter tạo lại một **pipeline cold có side effect** hoặc gọi hàm chọn dữ liệu kèm I/O ở sai tầng, resubscribe có thể kích hoạt công việc ngoài ý muốn.

### `OnPush` không phải bản vá cho getter

Dùng `ChangeDetectionStrategy.OnPush` có thể giảm số lượt kiểm tra khi điều kiện phù hợp, nhưng không bảo đảm getter chỉ được gọi một lần. Vẫn phải **đặt selector/Observable ở nơi có lifecycle ổn định**.

## 3. Anti-pattern thứ hai: template trực tiếp gọi selector factory

Một selector factory hợp lệ:

```ts
export function selectCourseById(id: string) {
  return createSelector(
    selectEntities,
    entities => entities[id] ?? null,
  );
}
```

Điều **không** nên làm:

```html
<!-- Không tạo selector mới từ một expression được đánh giá khi render. -->
@if ((store.select(selectCourseById(courseId)) | async); as course) {
  <h1>{{ course.title }}</h1>
}
```

Ngoài việc expose Store và selector factory ra template khiến logic khó review, biểu thức này còn **tạo selector và Observable mới mỗi lần được đánh giá**.

Một phương án cũng dễ mắc lỗi:

```ts
getSelectedCourse$() {
  return this.store.select(selectCourseById(this.courseId));
}
```

```html
@if (getSelectedCourse$() | async; as course) {
  <h1>{{ course.title }}</h1>
}
```

Không nên chữa bằng cách thêm một `shareReplay` **bên trong getter**:

```ts
getSelectedCourse$() {
  return this.store.select(
    selectCourseById(this.courseId),
  ).pipe(shareReplay({ bufferSize: 1, refCount: true }));
}
```

Vì mỗi lần getter chạy vẫn tạo **một pipeline mới** và một bộ nhớ chia sẻ mới; `shareReplay` chỉ chia sẻ **các subscriber cùng một instance Observable**.

### Cũng tránh tạo selector trong vòng lặp render

```html
@for (id of courseIds(); track id) {
  <!-- SAI: template tạo selector theo id khi render. -->
  @if ((store.select(selectCourseById(id)) | async); as course) {
    <p>{{ course.title }}</p>
  }
}
```

Nên tạo một **view-model selector/Signal ổn định** cho danh sách hoặc để mỗi child component sở hữu một Signal dẫn xuất cố định. Phần 14 trình bày mẫu list tốt hơn.

## 4. Cách đúng khi ID cố định trong vòng đời component

Nếu một component được tạo riêng cho ID A và ID không đổi trong vòng đời của nó:

```ts
import { AsyncPipe } from '@angular/common';
import { ChangeDetectionStrategy, Component, inject } from '@angular/core';
import { Store } from '@ngrx/store';
import { selectCourseById } from './catalog.selectors';

@Component({
  selector: 'app-fixed-course',
  standalone: true,
  imports: [AsyncPipe],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    @if (course$ | async; as course) {
      <h1>{{ course.title }}</h1>
    } @else {
      <p>Chưa tìm thấy khóa học.</p>
    }
  `,
})
export class FixedCourseComponent {
  private readonly store = inject(Store<AppState>);

  // Tạo selector đúng một lần khi instance component được tạo.
  private readonly courseSelector = selectCourseById('A');

  // Observable ổn định cho AsyncPipe.
  readonly course$ = this.store.select(this.courseSelector);
}
```

- Component mới → selector instance mới **một lần**, điều này bình thường.
- Mỗi lượt render → template chỉ đọc **cùng `course$`**.
- `AsyncPipe` quản lý subscription theo vòng đời view.
- Bộ nhớ memoization thuộc `courseSelector` được sử dụng lại trong suốt lifetime của component.

Có thể viết ngắn hơn:

```ts
readonly course$ = this.store.select(selectCourseById('A'));
```

Miễn dòng này là **field initializer** chạy một lần cho component instance.

**Giới hạn:** nếu `courseId` có thể thay đổi **mà component không bị tạo lại** (route reuse, `@Input` đổi), cố định selector A trong field initializer là **sai dữ liệu**, dù hiệu năng ổn. Cần phản ứng với identity mới theo phần 8–10.

## 5. Định nghĩa selector module-level cho state dùng chung

Các selector không phụ thuộc tham số runtime nên được định nghĩa một lần ở module-level.

```ts
// catalog.selectors.ts
import { createFeatureSelector, createSelector } from '@ngrx/store';

export interface Course {
  readonly id: string;
  readonly title: string;
  readonly level: 'beginner' | 'advanced';
  readonly completedLessons: number;
  readonly totalLessons: number;
}

export interface CatalogState {
  readonly entities: Readonly<Record<string, Course>>;
  readonly selectedId: string | null;
  readonly query: string;
  readonly onlyIncomplete: boolean;
}

export interface AppState {
  readonly catalog: CatalogState;
}

export const selectCatalogState =
  createFeatureSelector<CatalogState>('catalog');

export const selectCourseEntities = createSelector(
  selectCatalogState,
  catalog => catalog.entities,
);

export const selectSelectedId = createSelector(
  selectCatalogState,
  catalog => catalog.selectedId,
);

export const selectQuery = createSelector(
  selectCatalogState,
  catalog => catalog.query,
);

export const selectOnlyIncomplete = createSelector(
  selectCatalogState,
  catalog => catalog.onlyIncomplete,
);

export const selectSelectedCourse = createSelector(
  selectCourseEntities,
  selectSelectedId,
  (entities, id) =>
    id === null ? null : entities[id] ?? null,
);

export const selectVisibleCourses = createSelector(
  selectCourseEntities,
  selectQuery,
  selectOnlyIncomplete,
  (entities, query, onlyIncomplete) => {
    const normalized = query.trim().toLowerCase();

    return Object.values(entities).filter(course => {
      const matchesQuery =
        course.title.toLowerCase().includes(normalized);
      const matchesProgress =
        !onlyIncomplete
        || course.completedLessons < course.totalLessons;

      return matchesQuery && matchesProgress;
    });
  },
);
```

Các ví dụ sau giả định feature `catalog` đã được đăng ký bằng `provideState` hoặc cấu hình Store tương đương, đúng với key `'catalog'`. Nếu key khác, selector sẽ không đọc đúng nhánh state.

Kiểu `Course`/`CatalogState` ở mục 1 là phiên bản **rút gọn** để giải thích selector instance. Từ mục này trở đi, dùng các kiểu **đầy đủ** vừa định nghĩa trong `catalog.selectors.ts`; các snippets mang tên file khác nhau sẽ import các kiểu này thay vì khai báo hai interface cùng tên trong một file.

### Vì sao module-level là phù hợp?

- Selector identity ổn định trong phạm vi module.
- Các consumer có thể dùng **cùng selector**, thay vì tạo một bản sao logic.
- Mỗi selector giữ cache input/projector của chính nó.
- Code dễ kiểm thử và không phụ thuộc vào template/component.
- `selectVisibleCourses` là phép dẫn xuất; reducer **không cần** lưu thêm `visibleCourses` như một nguồn chân lý thứ hai.

**Không đưa `HttpClient`/router navigation/storage vào projector.** Nó phải thuần và đồng bộ.

## 6. Memoization: selector không phải cache “mọi tổ hợp tham số”

`createSelector(...)` thường memoize theo **các input selector outputs** trong phạm vi instance đó. Với input unchanged theo equality mặc định, projector có thể không chạy lại.

Ví dụ:

```ts
const selectCourseCount = createSelector(
  selectCourseEntities,
  entities => Object.keys(entities).length,
);
```

Nếu `entities` giữ cùng reference, projector count không cần chạy lại chỉ vì một field không liên quan trong Store thay đổi. Nhưng nếu reducer tạo `entities` map mới, projector có thể chạy lại, kể cả dữ liệu semantically giống nhau.

**Tại sao factory selector lại dễ mất cache?**

```ts
function selectCourseById(id: string) {
  return createSelector(
    selectCourseEntities,
    entities => entities[id] ?? null,
  );
}
```

```ts
const a1 = selectCourseById('A');
const a2 = selectCourseById('A');

console.log(a1 === a2); // false
```

`a1` và `a2` có input logic giống nhau nhưng memoization độc lập. **Factory không mặc định tự cache theo ID**.

Một selector factory tạo **một selector cho mỗi component/ID** là hoàn toàn hợp lệ. Vấn đề chỉ xuất hiện khi factory bị gọi **trong một đường thực thi lặp lại vô ích**, chẳng hạn getter/template.

### Không nhầm projector cache với cache HTTP

Memoization selector:

- Giúp tránh tính lại **dữ liệu dẫn xuất đồng bộ** nếu inputs không đổi.
- Không tự cache response HTTP.
- Không tự hủy subscription.
- Không tự sửa reducer bị mutate.
- Không mặc định lưu kết quả của tất cả ID từng xem nếu bạn tạo factory nhiều lần.

Nếu muốn cache dữ liệu server, hãy thiết kế Store/entity cache hoặc query layer riêng. Selector chỉ chọn từ dữ liệu đã có.

## 7. Structural sharing là điều kiện để selector memoize hợp lý

NgRx reducer nên cập nhật bất biến:

```ts
interface CatalogState {
  readonly entities: Readonly<Record<string, Course>>;
  readonly selectedId: string | null;
  readonly query: string;
  readonly onlyIncomplete: boolean;
}

function renameCourse(
  previous: CatalogState,
  id: string,
  title: string,
): CatalogState {
  const current = previous.entities[id];

  if (current === undefined || current.title === title) {
    return previous;
  }

  return {
    ...previous,
    entities: {
      ...previous.entities,
      [id]: {
        ...current,
        title,
      },
    },
  };
}
```

Khi đổi tiêu đề A:

```text
catalog state     mới
  entities        mới
    A             mới
    B             giữ reference
  selectedId      giữ primitive
  query           giữ primitive
```

Khi chỉ đổi `query`:

```ts
return {
  ...previous,
  query: nextQuery,
  // entities giữ reference cũ.
};
```

`selectCourseEntities` có thể giữ đầu ra `entities` cũ khi query đổi; `selectVisibleCourses` vẫn có lý do tính lại vì query thật sự khác.

**Phản ví dụ 1 — mutate state:**

```ts
(previous.entities['A'] as { title: string }).title = title;
return previous;
```

Đây là lỗi về tính đúng, không phải chỉ chậm. NgRx selector có thể không thấy inputs thay đổi theo reference.

**Phản ví dụ 2 — deep-clone toàn bộ:**

```ts
const next = structuredClone(previous);
next.query = 'rxjs';
return next;
```

Mặc dù `entities` không thay về nội dung, deep-clone làm tất cả object/array đổi reference; selector phụ thuộc entities có thể tính lại không cần thiết.

### No-op nên giữ reference

Nếu `title` bằng cũ hoặc ID không tồn tại, trả `previous`. Đây là cách giữ ổn định đầu vào selector, không phải mẹo để che giấu state sai.

## 8. ID đổi theo Router: tạo selector ở **sự kiện ID đổi**, không ở render

Route `/courses/:courseId` thường tái sử dụng cùng component khi chuyển `/courses/A` sang `/courses/B`. Vì vậy:

```ts
readonly course$ = this.store.select(selectCourseById('A'));
```

không đáp ứng yêu cầu dynamic route.

Một mẫu RxJS hợp lệ là:

```ts
import { AsyncPipe } from '@angular/common';
import {
  ChangeDetectionStrategy, Component, inject,
} from '@angular/core';
import { ActivatedRoute } from '@angular/router';
import { Store } from '@ngrx/store';
import { distinctUntilChanged, map, of, switchMap } from 'rxjs';
import { selectCourseById } from './catalog.selectors';

@Component({
  selector: 'app-course-detail-rx',
  standalone: true,
  imports: [AsyncPipe],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    @if (course$ | async; as course) {
      <h1>{{ course.title }}</h1>
    } @else {
      <p>Không có khóa học tương ứng.</p>
    }
  `,
})
export class CourseDetailRxComponent {
  private readonly route = inject(ActivatedRoute);
  private readonly store = inject(Store<AppState>);

  readonly course$ = this.route.paramMap.pipe(
    map(params => params.get('courseId')),
    distinctUntilChanged(),
    switchMap(id =>
      id === null
        ? of<Course | null>(null)
        : this.store.select(selectCourseById(id)),
    ),
  );
}
```

`selectCourseById(id)` **được gọi một lần mỗi khi `courseId` mới thực sự đến `switchMap`** — không phải mỗi lần template được render.

Dòng thời gian:

```text
Route ID      A ---------------- B --------------- B(query changed)
              │                  │                 │
select factory create S_A         create S_B        không tạo S_B lần hai
              │                  │
store.select  subscribe A         unsubscribe A → subscribe B
              │                  │
AsyncPipe     subscribe duy nhất vào course$ ổn định
```

### Hai tầng subscribe khác nhau

`AsyncPipe` chỉ subscribe một lần vào **`course$` property ổn định** (ngoại trừ lifecycle view bình thường). `switchMap` chủ động đổi **subscription bên trong** sang selector của ID mới.

Đó là một **lần chuyển đổi có nghĩa nghiệp vụ**, không phải lặp thừa của template.

### `switchMap` không hủy request HTTP ở ví dụ này

Inner ở đây là `store.select(...)`, **không phải HTTP**. `switchMap` bỏ theo dõi Course A khi ID chuyển B; nó không tự hủy request tải A do một NgRx Effect khác sở hữu. Nếu có Effect tải theo route, Effect cần tự quản lý cancellation/request ID.

## 9. Cùng bài toán bằng Signals: chọn selector ổn định và `computed`

Khi feature có một entity map tương đối phù hợp, có thể tránh factory selector theo từng ID bằng cách chọn **toàn bộ map một lần**, rồi dùng `computed` kết hợp với route ID đang là Signal.

```ts
import {
  ChangeDetectionStrategy, Component, computed, inject,
} from '@angular/core';
import { toSignal } from '@angular/core/rxjs-interop';
import { ActivatedRoute } from '@angular/router';
import { Store } from '@ngrx/store';
import { distinctUntilChanged, map } from 'rxjs';

import {
  selectCourseEntities,
  type Course,
} from './catalog.selectors';

@Component({
  selector: 'app-course-detail',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    @if (course(); as current) {
      <h1>{{ current.title }}</h1>
      <p>Đã học: {{ current.completedLessons }}/{{ current.totalLessons }}</p>
    } @else {
      <p>Chưa có dữ liệu cho ID hiện hành.</p>
    }
  `,
})
export class CourseDetailComponent {
  private readonly route = inject(ActivatedRoute);
  private readonly store = inject(Store<AppState>);

  // Một lần tạo Signal Store cho toàn bộ vòng đời component.
  private readonly entities = this.store.selectSignal(
    selectCourseEntities,
  );

  // Route ID chuyển thành Signal một lần trong injection context.
  readonly courseId = toSignal(
    this.route.paramMap.pipe(
      map(params => params.get('courseId')),
      distinctUntilChanged(),
    ),
    { initialValue: this.route.snapshot.paramMap.get('courseId') },
  );

  // Một computed được tạo một lần. Chỉ đọc input Signals khi chạy.
  readonly course = computed<Course | null>(() => {
    const id = this.courseId();

    return id === null
      ? null
      : this.entities()[id] ?? null;
  });
}
```

**Cách này làm gì?**

- `store.selectSignal(selectCourseEntities)` tạo một Signal đọc entity map theo selector **đã tồn tại**.
- `toSignal(route.paramMap...)` đăng ký một lần theo injection context component.
- `computed(...)` được tạo **một lần** khi component instance khởi tạo.
- Khi ID chuyển A → B, `course()` chọn B từ entity map **mà không tạo selector NgRx mới**.
- Nếu entity map thay đổi, `computed` có thể tính lại; việc chọn theo ID là tra cứu map đơn giản.
- Template có thể đọc `course()` nhiều lần mà không sinh subscription/selector mới.

Đây thường là mẫu dễ kiểm soát khi ID thay đổi nhanh và việc chọn phần tử theo ID rẻ.

### Chọn biến thể nào?

| Điều kiện | Mẫu phù hợp |
| --- | --- |
| Component chỉ dùng một ID cố định | Selector factory tạo một lần ở field |
| ID đổi theo `ActivatedRoute` | `route.paramMap → distinctUntilChanged → switchMap(store.select(factory(id)))` |
| Muốn Angular Signal + dynamic ID | `store.selectSignal(selectEntities)` ổn định + `toSignal(route ID)` + `computed` |
| Selector theo ID tính toán rất nặng | Factory selector được tái sử dụng theo ID, có cache được kiểm soát nếu cần |
| Dữ liệu có sẵn trong danh sách nhỏ | Một selector view model ổn định, tránh factory quá mức |
| Có nhiều ID đồng thời trên màn hình | Selector list ổn định hoặc component child có owner riêng |

Không có mẫu nào đúng cho **mọi** workload; chọn theo scope và số lượng entity, rồi đo thực tế.

## 10. Tránh `computed` tạo selector hoặc Signal khác bên trong

Anti-pattern mới hơn khi chuyển từ RxJS sang Signals:

```ts
// SAI: computed được dùng như nhà máy tạo Signal/selector mỗi lần chạy.
readonly course = computed(() => {
  const id = this.courseId();

  const selector = selectCourseById(id ?? '');
  return this.store.selectSignal(selector)();
});
```

Vấn đề:

- Khi computed chạy lại, nó tạo selector factory mới.
- Nó còn gọi `store.selectSignal` để tạo Signal mới trong quá trình dẫn xuất.
- `computed` nên **đọc Signals đã được tạo**, không tạo thêm graph phản ứng có lifecycle.
- Nếu code chuyển thành `toSignal(...)` bên trong computed, nó còn có thể gặp lỗi thiếu injection context tùy vị trí/lúc computed thực thi.

Cách đúng: **lấy Signal ổn định ở field**, rồi đọc trong computed.

```ts
private readonly entities = this.store.selectSignal(
  selectCourseEntities,
);

readonly course = computed(() => {
  const id = this.courseId();
  const entities = this.entities();

  return id ? entities[id] ?? null : null;
});
```

### `computed` có memoization riêng

Một `computed` được tạo một lần giữ snapshot dẫn xuất và theo dõi phụ thuộc Signal. Nhưng `computed` **mới mỗi lần getter chạy** lại làm mất lợi ích đó.

```ts
// SAI: mỗi lần đọc getter tạo một computed mới.
get courseComputed() {
  return computed(() => this.entities()[this.courseId() ?? '']);
}
```

```ts
// ĐÚNG: giữ một computed property.
readonly courseComputed = computed(() => {
  const id = this.courseId();
  return id === null ? null : this.entities()[id] ?? null;
});
```

**Nguyên tắc:** selector, computed, Observable bridge và owner subscription nên được **khai báo**, không được **xây lại để render**.

## 11. Input từ component cha: dùng `input()` + computed ổn định

Trong bảng khóa học, mỗi card có thể nhận một ID khác nhau. Angular Signals hỗ trợ `input.required<T>()` để tạo input Signal.

```ts
import {
  ChangeDetectionStrategy,
  Component,
  computed,
  inject,
  input,
} from '@angular/core';
import { Store } from '@ngrx/store';
import { selectCourseEntities } from './catalog.selectors';

@Component({
  selector: 'app-course-card',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    @if (course(); as item) {
      <article>
        <h2>{{ item.title }}</h2>
        <p>{{ item.level }}</p>
      </article>
    }
  `,
})
export class CourseCardComponent {
  readonly courseId = input.required<string>();

  private readonly store = inject(Store<AppState>);
  private readonly entities = this.store.selectSignal(
    selectCourseEntities,
  );

  readonly course = computed(() =>
    this.entities()[this.courseId()] ?? null,
  );
}
```

- Mỗi **component instance** tạo một `selectSignal` và một `computed`, không phải mỗi render.
- Nếu parent đổi input từ A sang B trong cùng child, `courseId()` thay đổi và `course()` tính theo B.
- Không giữ selector A tĩnh trong constructor nếu input chưa có hoặc có thể đổi.
- Trong template cha dùng `@for (course of courses(); track course.id)` để có identity ổn định, nhưng `track` **không thay thế** nguyên tắc tránh tạo selector trong render.

### Khi có hàng nghìn card

Mỗi child có một `selectSignal` riêng có thể vẫn là chi phí đáng kể dù không bị tạo lại mỗi render. Với danh sách rất dài, có thể:

- Để parent chọn `visibleCourses` một lần rồi truyền **Course object** xuống child qua input.
- Dùng virtual scrolling.
- Đo số lượng component/subscription.
- Giữ Store/selector logic ở parent nếu child chỉ hiển thị dữ liệu.

Không nên nhân hàng nghìn factory selectors nếu chỉ cần chiếu một danh sách đã chọn.

## 12. Nguồn chân lý: selector chỉ dẫn xuất, không lưu state lần hai

Một app có thể có:

```text
NgRx Store:
  catalog.entities
  catalog.selectedId
  catalog.query
```

Các selector:

```text
selectSelectedCourse
selectVisibleCourses
selectCompletedCount
```

Đây là **dữ liệu dẫn xuất**, không phải một bản state độc lập cần cập nhật qua Effect.

Phản ví dụ:

```ts
// Thiết kế dễ lệch:
readonly visibleCourses = signal<readonly Course[]>([]);

constructor() {
  this.store.select(selectVisibleCourses).subscribe(items => {
    this.visibleCourses.set(items);
  });
}
```

Việc chép state bằng subscribe có thể hợp lý **nếu đó là ranh giới đồng bộ có owner rõ**, nhưng với mục đích hiển thị đơn giản, nó thêm bản sao writable và yêu cầu teardown mà không tạo giá trị.

Tốt hơn:

```ts
readonly visibleCourses =
  this.store.selectSignal(selectVisibleCourses);
```

Hoặc:

```ts
readonly visibleCourses$ =
  this.store.select(selectVisibleCourses);
```

và dùng `AsyncPipe`.

### Tách dữ liệu đồng bộ và bất đồng bộ

Selector projector **không nên gọi HTTP**:

```ts
// SAI về ranh giới trách nhiệm:
const selectCourse = createSelector(
  selectSelectedId,
  id => http.get(`/api/courses/${id}`),
);
```

Projector này trả Observable, không trả Course. Mỗi lần memoization bị invalidated còn có thể tạo request Observable mới. Hãy chuyển I/O sang Effect/facade và đưa kết quả vào Store bằng action; selector chỉ chọn state đã được lưu.

## 13. Factory selector: một ID mới có thể cần một instance mới

Factory là công cụ hợp lệ để chọn theo tham số:

```ts
export const selectCourseById = (id: string) =>
  createSelector(
    selectCourseEntities,
    entities => entities[id] ?? null,
  );
```

Cần phân biệt:

- **Factory được gọi một lần khi tạo component A:** hợp lý.
- **Factory được gọi khi route ID đổi từ A sang B:** hợp lý.
- **Factory được gọi mỗi lần change detection với A không đổi:** lãng phí và mất cache.
- **Factory được gọi lại khi một subscriber mới đăng ký:** có thể đúng tùy owner, nhưng không mặc nhiên cần.
- **Factory trả selector cho ID có lifetime hữu hạn:** có thể không cần cache toàn cục.

Nếu input ID do Router quyết định, lớp điều phối sở hữu việc đổi ID, không phải template.

### Không dùng legacy selector props như giải pháp mặc định

Một số codebase NgRx cũ dùng `store.select(selector, props)` hay selector có props động. API và các khuyến nghị này thay đổi theo phiên bản; với code mới, **selector factory** hoặc **selector ổn định + derived input** thường rõ ràng hơn.

Đừng chuyển sang một mẫu props cũ chỉ để tránh suy nghĩ về vòng đời selector instance.

## 14. Cache factory selector theo ID: khi nào đáng và khi nào nguy hiểm?

Nếu một feature liên tục qua lại A ↔ B và projector theo ID thực sự nặng, có thể giữ **một selector instance cho mỗi ID được dùng gần đây**.

```ts
// course-selector-cache.ts
import { selectCourseById } from './catalog.selectors';

type CourseSelector = ReturnType<typeof selectCourseById>;

const MAX_SELECTORS = 32;

// Module-scoped cache chỉ nên dùng trong scope feature có lifecycle rõ.
const selectorCache = new Map<string, CourseSelector>();

export function selectorForCourse(id: string): CourseSelector {
  const cached = selectorCache.get(id);

  if (cached) {
    // Dời item vừa dùng về cuối Map để xấp xỉ LRU.
    selectorCache.delete(id);
    selectorCache.set(id, cached);
    return cached;
  }

  const created = selectCourseById(id);
  selectorCache.set(id, created);

  if (selectorCache.size > MAX_SELECTORS) {
    const oldest = selectorCache.keys().next().value as
      | string
      | undefined;

    if (oldest !== undefined) {
      selectorCache.delete(oldest);
    }
  }

  return created;
}
```

**Ý nghĩa:** với cùng ID còn nằm trong cache, hàm trả cùng selector instance, nên lịch sử projector memoization của nó có thể được tái sử dụng.

```ts
const a1 = selectorForCourse('A');
const a2 = selectorForCourse('A');
console.log(a1 === a2); // true nếu A chưa bị loại.
```

### Nhưng đừng cache vô hạn

Một `Map` toàn cục không giới hạn có thể giữ mãi selector và kết quả memoized cho hàng nghìn ID khác nhau. Đặc biệt nguy hiểm khi **ID do người dùng/route sinh ra với cardinality lớn** hoặc app sống nhiều giờ.

Hãy xác định:

1. **Owner của cache:** component, facade, feature service hay module singleton?
2. **Giới hạn:** số ID có thể giữ.
3. **Eviction:** xóa key cũ khi vượt giới hạn, clear theo logout/account boundary.
4. **Bảo mật:** key selector không được dùng lại bừa bãi giữa các tenant nếu cùng `id` nhưng dữ liệu khác scope.
5. **Lợi ích thực:** projector có đủ đắt để cần cache theo ID không?

Xóa một entry khỏi Map **không tự unsubscribe** những consumer vẫn đang giữ selector đó; consumer vẫn quản lý subscription riêng. Không gọi thủ công API giải phóng memoization của selector đang được subscriber dùng nếu chưa hiểu vòng đời.

### Không phải mọi factory đều cần cache

Với lookup:

```ts
entities[id] ?? null
```

chi phí projector thường rất nhỏ. Dùng **một selector theo mỗi component/route ID** mà không có cache toàn cục có thể đơn giản và an toàn hơn. Bắt đầu bằng cách tránh factory trong render; tối ưu cache chỉ khi profiler/test chứng minh cần.

## 15. Giá trị trả về cũng nên ổn định khi input không đổi

Ngay cả khi selector instance ổn định, một projector có thể tạo **array/object mới** mỗi khi inputs đổi.

Ví dụ:

```ts
export const selectCourseSummaries = createSelector(
  selectCourseEntities,
  entities => Object.values(entities).map(course => ({
    id: course.id,
    title: course.title,
  })),
);
```

Đây là code hợp lệ. Khi `entities` giữ cùng reference, memoization có thể giữ nguyên array summaries. Khi entities map đổi dù chỉ course B được cập nhật, projector có thể tạo **toàn bộ array và summary objects mới**.

Các biện pháp:

- Tránh deep-clone ở reducer khi chỉ có một field không liên quan thay đổi.
- Chọn input selector đủ hẹp theo nhu cầu.
- Tách selector theo từng entity nếu muốn các chi tiết khác không làm projector của A tính lại.
- Với danh sách lớn, cân nhắc `@ngrx/entity` và view-model selectors phù hợp.
- Sử dụng `track` ổn định trong `@for`; nhưng `track` không ngăn projector chạy lại.

### Không mutate bằng `sort`

```ts
// SAI: thay đổi array từ Store nếu array là của Store.
const selectSorted = createSelector(
  selectCourses,
  courses => courses.sort((a, b) => a.title.localeCompare(b.title)),
);
```

Đúng:

```ts
const selectSorted = createSelector(
  selectCourses,
  courses =>
    [...courses].sort((a, b) => a.title.localeCompare(b.title)),
);
```

Nên đặt `selectSorted` ở module-level, không tạo lại trong template chỉ vì danh sách cần sắp xếp. Việc sort là dữ liệu dẫn xuất, không tự ghi lại thứ tự canonical của Store.

## 16. Ranh giới equality: selector memoize không đồng nghĩa UI không bao giờ render

Ba mức cần tách biệt:

| Tầng | Câu hỏi | Cơ chế |
| --- | --- | --- |
| **Reducer** | Input selector có đổi reference không? | Immutable update, structural sharing |
| **Selector** | Projector có cần tính lại không? | Memoization input, instance ổn định |
| **Observable/Signal** | Output có được thông báo tới consumer không? | Equality/distinct theo API và cấu hình |
| **Angular view** | Binding có cần được kiểm tra/hiển thị lại không? | Change detection, Signals, `OnPush`, `track` |

Một selector **không chạy projector lại** không có nghĩa Angular sẽ không đánh giá bất kỳ biểu thức nào trong template. Ngược lại, template được kiểm tra không có nghĩa projector phải tính lại nếu inputs không đổi.

### Tránh `distinctUntilChanged` có comparator sai

Ví dụ:

```ts
course$.pipe(
  distinctUntilChanged((a, b) => a?.id === b?.id),
);
```

Nếu Course A đổi `title` nhưng ID vẫn A, comparator trên **sẽ chặn cập nhật mới**. Chỉ so ID là phù hợp cho một luồng **identity**, không phải luồng **nội dung Course**.

Đừng sử dụng comparator để giấu lỗi tạo object mới liên tục khi bản thân thay đổi đó có ý nghĩa. Trước tiên xác định state mới có hợp lệ và reducer giữ reference đúng không.

### `Store.select` cũng có distinct semantics

`store.select(selector)` thực hiện lựa chọn state và có cơ chế tránh phát lại khi kết quả chọn được coi là không đổi theo bình đẳng áp dụng. Nhưng điều đó **không bù** cho việc tạo một `store.select(...)` Observable mới mỗi lần getter chạy: subscriber mới vẫn phải đi qua subscription ban đầu và selector instance mới chưa có cache riêng.

## 17. `shareReplay`: đúng phạm vi của việc chia sẻ Observable

Nếu có nhiều binding/consumer cùng đọc một Observable `vm$`, có thể muốn chia sẻ upstream:

```ts
import { shareReplay } from 'rxjs';

readonly vm$ = this.store.select(selectVisibleCourses).pipe(
  shareReplay({ bufferSize: 1, refCount: true }),
);
```

Ví dụ được khai báo **một lần ở field**, nên các subscriber dùng **cùng Observable instance**. `shareReplay` có thể hữu ích nếu upstream có biến đổi nặng hoặc side effect có kiểm soát; với `Store.select` thuần, chưa chắc cần vì selector đã memoize.

Phản ví dụ:

```ts
get vm$() {
  return this.store.select(selectVisibleCourses).pipe(
    shareReplay({ bufferSize: 1, refCount: true }),
  );
}
```

Mỗi lượt gọi getter lại tạo pipeline và bộ replay mới. Vấn đề gốc **không được giải quyết**.

### `shareReplay` không sửa việc tạo selector mới

```ts
get vm$() {
  const selector = createSelector(
    selectCourseEntities,
    entities => Object.values(entities),
  );

  return this.store.select(selector).pipe(
    shareReplay({ bufferSize: 1, refCount: true }),
  );
}
```

Mỗi getter call vẫn là một selector khác và một Observable khác. Hãy đưa cả selector và `vm$` về **nơi sở hữu ổn định**.

### Lifecycle quan trọng hơn việc cache vô hạn

`shareReplay({bufferSize: 1, refCount: true})` khác cấu hình không refCount ở việc teardown upstream khi consumer cuối rời trong điều kiện phù hợp. Nhưng điều đó không tự quyết định chính sách cache HTTP hoặc lifetime của một feature. Không thêm `shareReplay` vào mọi selector theo thói quen.

## 18. Vòng đời của `toSignal`, `AsyncPipe` và `takeUntilDestroyed`

Ba cách nối Store/RxJS với UI đều cần một owner rõ.

### `AsyncPipe`

```ts
readonly course$ = this.store.select(selectSelectedCourse);
```

```html
@if (course$ | async; as course) {
  <p>{{ course.title }}</p>
}
```

`AsyncPipe` subscribe theo view và tự unsubscribe khi view bị destroy hoặc input Observable đổi. **Giữ input Observable ổn định** để không đổi subscription ngoài ý muốn.

### `toSignal`

```ts
import { toSignal } from '@angular/core/rxjs-interop';

readonly course = toSignal(
  this.store.select(selectSelectedCourse),
  { initialValue: null },
);
```

`toSignal` đăng ký **ngay khi được tạo**, cần injection context hoặc `Injector` được cung cấp phù hợp và thường tự dọn theo owner. Gọi `toSignal(...)` trong getter, method template hoặc bên trong `computed` là sai hướng thiết kế và có thể gây lỗi ngữ cảnh tiêm phụ thuộc.

### `store.selectSignal`

```ts
readonly course =
  this.store.selectSignal(selectSelectedCourse);
```

Đây là bridge riêng của NgRx để đọc selector dưới dạng Signal. Với API NgRx hỗ trợ, thường không cần chuyển `store.select(...)` qua `toSignal` chỉ để dùng trong template. Định nghĩa một property, rồi đọc `course()`.

### Manual subscription

```ts
import { DestroyRef, inject } from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';

private readonly destroyRef = inject(DestroyRef);

constructor() {
  this.store.select(selectSelectedCourse).pipe(
    takeUntilDestroyed(this.destroyRef),
  ).subscribe(course => {
    this.renderSideEffectIfTrulyNeeded(course);
  });
}
```

Đây là snippet **bên trong một class Angular**, với `renderSideEffectIfTrulyNeeded` là command minh họa. Đừng subscribe chỉ để copy selected Course sang một WritableSignal khác nếu `selectSignal` hoặc `toSignal` có thể đáp ứng trực tiếp.

**Quan trọng:** teardown giải quyết subscription khi component destroy; nó **không tự sửa** việc tạo selector/Observable mới ở mỗi render.

## 19. Angular Router, query param và ID kép

Đối với route lồng nhau:

```text
/organizations/orgA/courses/1
/organizations/orgB/courses/1
```

Entity identity thực sự là **(orgId, courseId)**, không phải chỉ `'1'`.

Selector factory key nếu cần:

```ts
interface CourseKey {
  readonly orgId: string;
  readonly courseId: string;
}

function selectCourseInOrganization(key: CourseKey) {
  return createSelector(
    selectCourseEntities,
    entities =>
      entities[`${key.orgId}:${key.courseId}`] ?? null,
  );
}
```

Đừng tạo key object mới rồi dùng tham chiếu object làm khóa Map nếu muốn cache theo giá trị: hai object `{orgId:'A',courseId:'1'}` khác reference. Dùng key chuỗi rõ hoặc nested Map với chính sách scope.

### Khi query param chỉ đổi tab

`/courses/A?tab=overview` → `/courses/A?tab=activity` không nhất thiết cần selector Course A mới. Với pipeline:

```ts
route.paramMap.pipe(
  map(params => params.get('courseId')),
  distinctUntilChanged(),
  switchMap(id => ...),
);
```

nếu path ID không đổi, `distinctUntilChanged` giữ selector đang hoạt động. Nếu selector còn phụ thuộc filter/query có ý nghĩa, đưa những tham số đó vào **khóa dữ liệu cần dẫn xuất**, không tự reset theo toàn URL.

### Cảnh báo kết hợp nhiều param

Nếu `orgId` nằm ở parent route còn `courseId` ở child, `combineLatest([parent.paramMap, route.paramMap])` có thể tạm sinh tổ hợp cũ/mới nếu hai Observable cập nhật khác thời điểm. Với truy vấn/identity đòi hỏi đồng bộ nguyên tử, lấy snapshot của cây route sau navigation thành công hoặc thiết kế một nguồn identity nguyên tử và kiểm thử tình huống đổi hai tham số cùng lúc.

## 20. Dữ liệu server đến bất đồng bộ không nên làm selector tạo HTTP

Một màn hình học có thể dùng NgRx Effect nhận action:

```text
routeCourseChanged({id:'A'})
    ↓
Effect gửi GET /api/courses/A
    ↓
courseLoaded({courseA})
    ↓
Reducer cập nhật entities bất biến
    ↓
selectCourseById('A') chọn từ Store
    ↓
Template hiển thị Course A
```

**Không viết:**

```ts
const selector = createSelector(
  selectCurrentCourseId,
  id => this.http.get(`/api/courses/${id}`),
);
```

Vì projector chỉ nên chọn/dẫn xuất state, không gửi side effect. Nó có thể được gọi nhiều lần theo input thay đổi, và return type là Observable chứ không phải Course.

### Thay query phải hủy HTTP cũ ở Effect

Nếu người dùng đổi course nhanh A → B, luồng **HTTP** cần `switchMap` và guard request ID theo chính sách. Nhưng `switchMap` trong phần 8 chỉ đổi **Store selector subscription**; nếu Effect GET đang chạy song song, nó vẫn có owner khác.

Một Event → Effect → Store đúng:

```ts
this.actions$.pipe(
  ofType(courseActions.opened),
  switchMap(({ id }) =>
    this.api.getById(id).pipe(
      map(course => courseActions.loaded({ id, course })),
      catchError(() => of(courseActions.loadFailed({ id }))),
    ),
  ),
);
```

Snippet nằm trong một NgRx Effect, với `this.actions$`, `this.api` và `courseActions` do feature định nghĩa; import `ofType` từ `@ngrx/effects`, `switchMap`, `map`, `catchError`, `of` từ `rxjs`. Tầng reducer vẫn kiểm tra owner nếu có nhiều nguồn có thể gửi result quá hạn.

**Ranh giới:** tránh tạo selector instance trong render không tự giải quyết race HTTP; hai vấn đề thuộc hai tầng khác nhau của ứng dụng phản ứng.

## 21. Test unit: cùng selector instance giữ memoization

Để hiểu hiệu ứng của việc tái sử dụng, test bằng `createSelector` và spy đếm **projector calls**.

```ts
import { createSelector } from '@ngrx/store';

interface TestState {
  readonly items: readonly number[];
  readonly unrelated: number;
}

describe('selector memoization', () => {
  it('cùng instance không chạy projector lại khi input giữ reference', () => {
    const projector = jasmine.createSpy('projector')
      .and.callFake((items: readonly number[]) =>
        items.filter(value => value % 2 === 0),
      );

    const selectItems = (state: TestState) => state.items;
    const selectEven = createSelector(selectItems, projector);

    const state1: TestState = {
      items: [1, 2, 3, 4],
      unrelated: 0,
    };

    const first = selectEven(state1);
    const second = selectEven(state1);

    expect(first).toEqual([2, 4]);
    expect(second).toBe(first);
    expect(projector).toHaveBeenCalledTimes(1);

    // Root state đổi nhưng items reference giữ nguyên.
    const state2: TestState = {
      ...state1,
      unrelated: 1,
    };

    expect(selectEven(state2)).toBe(first);
    expect(projector).toHaveBeenCalledTimes(1);

    // Nội dung giống nhau nhưng items reference MỚI.
    const state3: TestState = {
      ...state2,
      items: [...state2.items],
    };

    expect(selectEven(state3)).toEqual([2, 4]);
    expect(projector).toHaveBeenCalledTimes(2);
  });
});
```

**Lưu ý:** test trên đo projector, không đo chính việc Angular render. Nó chứng minh vì sao giữ instance + input references ổn định có ích cho phép tính tốn kém.

## 22. Test factory: hai lời gọi giống ID vẫn tạo hai selector

```ts
import { createSelector } from '@ngrx/store';

interface TestCourse {
  readonly id: string;
  readonly title: string;
}

interface TestRoot {
  readonly entities: Readonly<Record<string, TestCourse>>;
}

describe('selector factory identity', () => {
  let projectorCalls = 0;

  const selectEntities = (state: TestRoot) => state.entities;

  function makeById(id: string) {
    return createSelector(selectEntities, entities => {
      projectorCalls += 1;
      return entities[id] ?? null;
    });
  }

  it('factory tạo hai bộ memoization khác nhau', () => {
    projectorCalls = 0;

    const state: TestRoot = {
      entities: {
        A: { id: 'A', title: 'Angular' },
      },
    };

    const first = makeById('A');
    const second = makeById('A');

    expect(first).not.toBe(second);

    expect(first(state)?.title).toBe('Angular');
    expect(first(state)?.title).toBe('Angular');
    expect(projectorCalls).toBe(1);

    expect(second(state)?.title).toBe('Angular');
    expect(projectorCalls).toBe(2);
  });
});
```

Test này không nói factory là sai. Nó chỉ xác nhận: **mỗi lần tạo factory là một instance memoization riêng**, kể cả cùng ID.

### Test cache theo ID

Với helper `selectorForCourse` ở phần 14, có thể kiểm tra:

```ts
const selector1 = selectorForCourse('A');
const selector2 = selectorForCourse('A');

expect(selector2).toBe(selector1);
```

Nếu muốn test eviction và giới hạn, nên tạo cache thành **class/factory có thể khởi tạo riêng từng test**, thay vì để một biến `Map` module-scoped gây ảnh hưởng chéo giữa các test. Việc test cache nên bao gồm ID vượt quá `MAX_SELECTORS` và ranh giới logout/tenant.

## 23. Integration test: Router A → B dùng cùng component mà không tạo selector trong render

Ví dụ component Signals ở phần 9 dùng entity map và `computed` ổn định, phù hợp để test cả **giá trị** và **route reuse**.

```ts
import { TestBed } from '@angular/core/testing';
import { provideRouter } from '@angular/router';
import { RouterTestingHarness } from '@angular/router/testing';
import { provideMockStore, MockStore } from '@ngrx/store/testing';

import { CourseDetailComponent } from './course-detail.component';

describe('CourseDetailComponent selector ownership', () => {
  const initialState = {
    catalog: {
      entities: {
        A: {
          id: 'A', title: 'Angular',
          level: 'beginner', completedLessons: 1, totalLessons: 3,
        },
        B: {
          id: 'B', title: 'RxJS',
          level: 'advanced', completedLessons: 2, totalLessons: 5,
        },
      },
      selectedId: null,
      query: '',
      onlyIncomplete: false,
    },
  };

  beforeEach(() => {
    TestBed.configureTestingModule({
      imports: [CourseDetailComponent],
      providers: [
        provideRouter([
          {
            path: 'courses/:courseId',
            component: CourseDetailComponent,
          },
        ]),
        provideMockStore({ initialState }),
      ],
    });
  });

  it('A→B: component reuse nhưng computed đọc đúng entity mới', async () => {
    const harness = await RouterTestingHarness.create();

    const first = await harness.navigateByUrl(
      '/courses/A', CourseDetailComponent,
    );

    expect(first.course()?.id).toBe('A');
    expect(first.course()?.title).toBe('Angular');

    const second = await harness.navigateByUrl(
      '/courses/B', CourseDetailComponent,
    );

    // Cùng route config theo reuse mặc định.
    expect(second).toBe(first);

    expect(second.course()?.id).toBe('B');
    expect(second.course()?.title).toBe('RxJS');

    harness.fixture.destroy();
  });

  it('Store cập nhật Course A thì computed chọn A cập nhật', async () => {
    const harness = await RouterTestingHarness.create();
    const mockStore = TestBed.inject(MockStore);

    const component = await harness.navigateByUrl(
      '/courses/A', CourseDetailComponent,
    );

    expect(component.course()?.title).toBe('Angular');

    mockStore.setState({
      catalog: {
        ...initialState.catalog,
        entities: {
          ...initialState.catalog.entities,
          A: {
            ...initialState.catalog.entities.A,
            title: 'Angular nâng cao',
          },
        },
      },
    });

    expect(component.course()?.title).toBe('Angular nâng cao');

    harness.fixture.destroy();
  });
});
```

Những test này xác nhận:

- ID thay đổi qua Router thực.
- Không buộc component destroy/recreate để lấy dữ liệu B.
- Store thay đổi bất biến khiến `selectCourseEntities` và `computed` cập nhật theo A.
- Không cần tạo selector A/B mới trong template.

**Lưu ý cấu hình:** `provideMockStore` thuộc `@ngrx/store/testing`; API và cách phát state trong test có thể thay đổi theo phiên bản NgRx. Nếu dự án có feature selector được mock bằng `overrideSelector`, cần `refreshState()` phù hợp hoặc reset selector overrides giữa test. Ví dụ trên sử dụng `initialState` của root và `setState` thay vì override riêng.

## 24. Test subscription churn với getter tạo Observable mới

Nếu muốn **chứng minh** anti-pattern có thể làm nhiều lần subscription, có thể test thuần RxJS mà không cần Angular template:

```ts
import { Observable } from 'rxjs';

let subscriptions = 0;
let teardowns = 0;

function createNewViewStream(): Observable<string> {
  // Mỗi lần gọi tạo một Observable instance khác.
  return new Observable<string>(subscriber => {
    subscriptions += 1;
    subscriber.next('value');

    // Không complete ngay để có thể quan sát unsubscribe.
    return () => { teardowns += 1; };
  });
}

const first = createNewViewStream();
const subA = first.subscribe();

const second = createNewViewStream();
console.log(first !== second); // true: identity đã đổi.

// Minh họa đường chuyển input Observable của AsyncPipe:
subA.unsubscribe();
const subB = second.subscribe();
subB.unsubscribe();

console.log(subscriptions); // 2
console.log(teardowns);     // 2
```

Đây chỉ là minh họa hai **subscription độc lập**. Để kiểm tra riêng hành vi `AsyncPipe` khi input thay đổi, dùng component test với một getter trả **Observable instance mới** và theo dõi subscribe/teardown trong nguồn không hoàn thành ngay. Không nên khẳng định `store.select(...)` gọi HTTP; test anti-pattern nên chỉ ra **tham chiếu Observable đổi** và chi phí lifecycle.

### Test getter không tạo lại selector

Một kỹ thuật review đơn giản là đưa factory qua dependency có spy, rồi assert sau nhiều lượt `fixture.detectChanges()` số lần factory được gọi không tăng. Tuy nhiên số lượt change detection chính xác có thể phụ thuộc phiên bản Angular; test nên khẳng định **không có factory invocation từ template/getter**, thay vì đóng đinh rằng một binding luôn được chạy N lần.

### Test khi có HTTP thật

Nếu selector đi kèm luồng `route.paramMap → switchMap(api.getById)`, dùng `HttpTestingController` và `TestRequest.cancelled` để kiểm tra request A bị hủy khi B đến. Nhưng đó là **test lifecycle HTTP**, tách khỏi test selector memoization. Hai loại test bổ sung nhau, không thay thế.

## 25. Những quyết định sai do tối ưu hóa quá sớm

### 25.1. Cache mọi selector theo mọi ID

Một feature có 100.000 khóa học, và mỗi ID tạo selector trong một singleton cache không giới hạn. Bộ nhớ dùng cho selector và last result có thể tăng lâu dài. Không phải vì projector lookup đơn giản mà cần cache toàn bộ.

**Sửa:** tạo selector theo owner/component/ID khi cần; hoặc cache giới hạn, hoặc chọn `entities` một lần rồi lookup qua Signal.

### 25.2. Selector factory nhận object filter mới trên mỗi render

```ts
// SAI nếu mỗi render tạo object mới rồi tạo selector mới:
get filtered$() {
  return this.store.select(
    selectCoursesByFilter({ level: 'advanced' }),
  );
}
```

Nếu factory capture filter object mới, nó tạo instance mới; nếu selector cache keyed by object reference, mỗi object literal cũng là một key mới.

**Sửa:** filter là state/Signal ổn định; selector module-level nhận các **input selectors** cho filter, hoặc factory được khởi tạo khi filter thực sự đổi và key chuẩn hóa có giới hạn.

### 25.3. Tránh mọi factory bằng cách cho mọi component đọc toàn Store

Một component chỉ cần một Course nhưng subscribe `selectAppState` rồi tự lọc sâu mỗi render. Cách này có thể làm component phụ thuộc mọi thay đổi không liên quan.

**Sửa:** giữ selector ở phạm vi đủ hẹp. Đừng hiểu “không tạo factory trong render” thành “không dùng factory bao giờ”.

### 25.4. Dùng comparator chỉ so ID để ngăn rerender

Nếu Course A đổi tên nhưng comparator chỉ so `id`, giao diện sẽ giữ tên cũ. Tối ưu sai về **tính đúng dữ liệu**.

**Sửa:** duy trì immutability, selector đúng input và equality đúng ý nghĩa nội dung.

### 25.5. Dùng `track` để thay cho selector memoization

`@for (...; track course.id)` giúp Angular quản lý identity view khi array đổi. Nó **không giữ memoization** của `createSelector` được tạo lại trong getter.

### 25.6. `OnPush` để che giấu side effect trong render

`OnPush` giảm một số lần kiểm tra, nhưng không biến getter trở thành nơi khởi tạo subscriber an toàn. Vẫn phải sửa kiến trúc selector/Observable ổn định.

## 26. Bảng chọn mẫu và checklist review

| Tình huống | Không nên | Nên |
| --- | --- | --- |
| Selector không tham số | `createSelector` trong method render | `export const selector = createSelector(...)` module-level |
| Component ID cố định | `get course$() { return store.select(factory(id)); }` | `readonly course$ = store.select(factory(id))` một lần |
| Route ID thay đổi | Selector cố định A trong constructor | `paramMap → distinctUntilChanged → switchMap(factory(id))` |
| Dynamic ID + Signals | `computed(() => store.selectSignal(factory(id()))())` | `selectSignal(entities)` + `computed` lookup |
| Hàng trăm card | Mỗi render lại tạo selector | Parent view model hoặc child computed ổn định |
| Projector nặng với ID lặp lại | Cache vô hạn Map | Cache theo scope, giới hạn, eviction và đo lợi ích |
| Lựa chọn từ entity map | Copy entity map trong mỗi query change | Structural sharing reducer |
| Sort/filter danh sách | `.sort()` trực tiếp lên array Store | `[...items].sort(...)` trong selector ổn định |
| Nhiều subscriber cùng `vm$` | Tạo `shareReplay` trong getter | Property `vm$` tạo một lần, chia sẻ khi có lợi |
| Đọc từ Store ở template | Expose `Store` và gọi factory trực tiếp | Property Signal/Observable từ component |
| Muốn giảm HTTP | Chỉ thêm memoization selector | Cache/cancellation ở API/Effect và key request |
| So sánh update | `distinctUntilChanged((a,b)=>a.id===b.id)` cho Course | Equality phản ánh nội dung, hoặc dùng reference invariant |
| Component teardown | Trông chờ selector tự hủy HTTP | `AsyncPipe`, `toSignal`, `takeUntilDestroyed` đúng owner |

### Checklist trước khi merge

- [ ] Không có `createSelector`/selector factory trong template, getter hoặc method được gọi mỗi render.
- [ ] Không tạo `store.select(...)`/`toSignal(...)` mới trong getter/template.
- [ ] Selector không tham số được export module-level khi phù hợp.
- [ ] Selector factory được tạo một lần theo scope và ID có nghĩa, không theo change detection.
- [ ] Với dynamic ID, `distinctUntilChanged()` so đúng **identity**.
- [ ] Với Signal, `computed` chỉ đọc những Signal đã được khởi tạo.
- [ ] `AsyncPipe` nhận Observable reference ổn định.
- [ ] Có một owner rõ cho mỗi subscription và feature state.
- [ ] Projector thuần, không HTTP, storage, `subscribe`, `dispatch` hoặc navigation.
- [ ] Reducer cập nhật bất biến; nhánh không đổi giữ reference.
- [ ] Không mutate array trong selector bằng `sort/splice`.
- [ ] Cache selector nếu có phải có scope, giới hạn và eviction.
- [ ] Không dùng cache key object mới mỗi lần render nếu muốn reuse.
- [ ] Test projector calls, selector identity và route A → B.
- [ ] Phân biệt bài test memoization với test HTTP cancellation.
- [ ] Nếu Store là nguồn chân lý, không nhân bản thêm WritableSignal cùng dữ liệu.

## 27. Bài tập thực hành: màn hình catalog có nhiều card và route động

Ứng dụng có state:

```ts
interface Course {
  readonly id: string;
  readonly title: string;
  readonly completedLessons: number;
  readonly totalLessons: number;
}

interface CatalogState {
  readonly entities: Readonly<Record<string, Course>>;
  readonly selectedId: string | null;
}

const initialCatalog: CatalogState = {
  entities: {
    A: { id: 'A', title: 'Angular', completedLessons: 2, totalLessons: 5 },
    B: { id: 'B', title: 'RxJS', completedLessons: 1, totalLessons: 4 },
  },
  selectedId: 'A',
};
```

Giả định route `/courses/:courseId` và người dùng có thể chuyển từ A sang B. Các ca dưới đây **độc lập**, không cộng dồn trạng thái nếu không nêu rõ một chuỗi.

| Ca | Tình huống | Điều cần chứng minh |
| --- | --- | --- |
| A | Getter tạo `createSelector` mỗi lần đọc | Hai lần getter trả **hai selector khác instance** |
| B | Getter tạo `store.select(factory(id))` | Hai lần getter trả **hai Observable khác reference** |
| C | Selector được khởi tạo một lần trong field | Đọc nhiều lần vẫn dùng cùng instance |
| D | Store root thay field không liên quan nhưng entities giữ reference | Projector phụ thuộc entities không cần chạy lại |
| E | Reducer đổi Course A bất biến, giữ B reference | Selector B vẫn trả object B cũ; A được cập nhật |
| F | `/courses/A` → `/courses/B` trong cùng route config | Component có thể reuse, nhưng selected Course phải là B |
| G | Chỉ đổi `?tab=` khi ID vẫn A | Không cần tạo selector A mới |
| H | Cache selector theo ID quá giới hạn | Entry cũ được eviction; không giữ vô hạn |
| I | `toSignal` tạo trong getter/computed | Phải thay bằng một bridge ở injection context |
| J | Danh sách 500 card, mỗi card đọc Store | Cân nhắc parent view model/virtual scroll thay vì 500 factory per render |
| K | API GET A trả sau khi người dùng mở B | Giải quyết ở RxJS Effect/request guard, không trông chờ memoization |
| L | `distinctUntilChanged` chỉ so ID Course | Thay title của A không bị vô tình chặn |
| M | Projector sort trực tiếp `readonly Course[]` | Không mutate; copy trước khi sort |
| N | Người dùng logout rồi đăng nhập tenant khác cùng entity ID | Không dùng lại cache selector/data không đúng scope |

### Yêu cầu

1. Viết `selectCatalogState`, `selectCourseEntities`, `selectSelectedId`, `selectSelectedCourse` module-level.
2. Viết `selectCourseById(id)` factory; so sánh tham chiếu của hai lần gọi cùng ID.
3. Chuyển getter tạo `store.select` thành property `readonly course$` ổn định với ID cố định.
4. Với ID động, viết `route.paramMap.pipe(map(...),distinctUntilChanged(),switchMap(...))`.
5. Viết `CourseDetailComponent` dùng `store.selectSignal(selectCourseEntities)`, `toSignal(route.paramMap)` và `computed`.
6. Chứng minh bằng test projector spy rằng cùng input references chạy projector **một lần** khi gọi selector lặp.
7. Chứng minh root state mới nhưng entity map giữ reference không làm projector count tăng.
8. Viết một cache selector theo ID có giới hạn 32 entry và lý giải eviction.
9. Viết test Router A → B với `RouterTestingHarness`; xác nhận cùng component nếu dùng route reuse mặc định.
10. Viết một case reducer thay Course A mà giữ object B reference.
11. Nếu danh sách lớn, so sánh parent `visibleCourses` selector với child `selectSignal` riêng cho từng card.
12. Chỉ ra tại sao `shareReplay` trong getter không giúp reuse bộ nhớ giữa hai lần gọi getter.
13. Giải thích vì sao `store.select` không tự gọi HTTP và trường hợp nào có thể phát sinh request trùng.
14. Đặt một chính sách cache/logout đúng scope và không lộ dữ liệu giữa tenant.
15. Thiết kế test phân biệt **projector recompute**, **subscription churn** và **HTTP cancellation**.

<details>
<summary>Gợi ý tự đối chiếu</summary>

1. Selector không tham số được định nghĩa một lần ở module-level với `createSelector`.
2. Mỗi lời gọi factory trả một selector khác, có memoization độc lập.
3. Field initializer chạy một lần cho mỗi component instance; getter có thể chạy nhiều lần.
4. Selector input là `entities`; nếu giữ reference, projector memo có thể được tái sử dụng.
5. `selectSignal(entities)` + route ID Signal + `computed` không tạo selector NgRx per-ID trong render.
6. Dùng spy trong projector, gọi cùng selector hai lần với state không đổi → projector once.
7. Root state đổi field khác nhưng input `entities` giữ reference → count không tăng.
8. LRU Map giới hạn; khi vượt 32, xóa entry ít dùng; không cache vô hạn.
9. `RouterTestingHarness` test A→B trên một route config, `expect(second).toBe(first)`.
10. Cập nhật object A qua spread, entities map mới, B object giữ cùng reference.
11. Parent dùng một selector cho danh sách rồi truyền item xuống child nếu số lượng lớn.
12. Getter vẫn tạo Observable/replay instance mới; không có cùng cache giữa các instance.
13. Store chọn state đồng bộ/Observable, không phải `HttpClient`; request đến từ Effect/facade pipeline.
14. Cache có namespace theo owner/tenant hoặc được reset khi auth scope đổi.
15. Unit selector đếm projector; test Observable đo subscribe/teardown; HTTP testing kiểm `TestRequest.cancelled`.

</details>

## Ghi nhớ

**Đừng tạo selector instance mới trong đường render.** Với NgRx, `createSelector` tạo một bộ memoization riêng; factory selector bị gọi lặp trong getter/template sẽ phá khả năng tái sử dụng đó. `store.select(...)` tạo Observable mới; đưa nó vào getter có thể khiến `AsyncPipe` unsubscribe/subscribe lại. Cách đúng là định nghĩa selector không tham số **module-level**, giữ selector/Observable/Signal **trong property ổn định**, và tạo selector factory **khi identity nghiệp vụ thực sự thay đổi** — không phải khi Angular chạy change detection. Với route động, dùng `paramMap → distinctUntilChanged → switchMap(store.select(factory(id)))` hoặc một `selectSignal(entities)` cùng `computed` tra cứu ID. Giữ reducer bất biến và structural sharing để selector inputs có reference chính xác; giới hạn selector cache theo scope và số entry nếu cần. Kiểm thử **tham chiếu**, **projector count**, **component reuse** và **subscription lifetime** như các tầng khác nhau.

## Tham khảo chính thức

- [NgRx — Selectors](https://ngrx.io/guide/store/selectors): `createSelector`, memoization, selector composition và selector factories.
- [NgRx — Store](https://ngrx.io/guide/store): `Store.select`, state, action/reducer và selector.
- [NgRx — Signals integration](https://ngrx.io/guide/store/selectors#using-selectors): sử dụng selector trong ứng dụng NgRx, cùng API Signal theo phiên bản.
- [NgRx — Testing](https://ngrx.io/guide/store/testing): `MockStore`, `provideMockStore` và selector testing.
- [Angular — Signals](https://angular.dev/guide/signals): `signal`, `computed`, tracking và memoization.
- [Angular — RxJS interop](https://angular.dev/ecosystem/rxjs-interop): `toSignal`, injection context và cleanup.
- [Angular — AsyncPipe](https://angular.dev/api/common/AsyncPipe): subscribe/unsubscribe và phản ứng khi Observable input đổi.
- [Angular — Testing Router](https://angular.dev/guide/routing/testing): `RouterTestingHarness`, điều hướng route và params.
- [RxJS — switchMap](https://rxjs.dev/api/operators/switchMap): chuyển inner subscription khi nguồn phát giá trị mới.
