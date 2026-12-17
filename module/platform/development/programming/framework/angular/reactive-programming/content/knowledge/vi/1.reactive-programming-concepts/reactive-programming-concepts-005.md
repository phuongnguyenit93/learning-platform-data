# Tách trạng thái, giá trị dẫn xuất và side effect

Trong lập trình phản ứng với Angular, một thay đổi nhỏ như nhập từ khóa tìm kiếm có thể kéo theo nhiều việc: lưu từ khóa, lọc danh sách, cập nhật số lượng kết quả, gửi HTTP request và báo lỗi. Nếu tất cả được thực hiện trong cùng một hàm hoặc nhiều nơi cùng lưu một giá trị, giao diện rất dễ hiển thị dữ liệu cũ, khó kiểm thử và khó hủy tác vụ bất đồng bộ.

Bài học này thuộc chương **Tư duy phản ứng** của module **ANGULAR_REACTIVE_PROGRAMMING**: tổ chức trạng thái và luồng sự kiện trong Angular bằng **Signals, RxJS và NgRx**; kết hợp dữ liệu đồng bộ/bất đồng bộ, quản lý vòng đời đăng ký, hủy yêu cầu cũ và kiểm thử chuyển đổi trạng thái. Trọng tâm là phân định rõ **trạng thái gốc (source state)**, **giá trị dẫn xuất (derived value)** và **side effect (tác động phụ)**.

## 1. Ba vai trò trong luồng dữ liệu

Xét trang danh sách khóa học. Người dùng có thể nhập từ khóa, chọn cấp độ và xem những khóa học phù hợp. Trang cũng có thể tìm kiếm trên máy chủ.

| Vai trò | Câu hỏi nhận diện | Ví dụ | Cách tổ chức |
| --- | --- | --- | --- |
| **Trạng thái gốc** | Giá trị nào phải được lưu vì nó đến từ người dùng, máy chủ hoặc một sự kiện? | `keyword`, `selectedLevel`, danh sách khóa học đã tải, trạng thái HTTP `loading/error` | `signal`, luồng state RxJS, NgRx Store |
| **Giá trị dẫn xuất** | Giá trị nào có thể tính lại hoàn toàn từ trạng thái hiện có? | Danh sách sau lọc, số kết quả, có nút “Xóa bộ lọc” hay không | `computed`, `map`/`combineLatest`, NgRx selector |
| **Side effect** | Thao tác nào tương tác với hệ thống bên ngoài quá trình tính toán thuần? | Gọi HTTP, ghi local storage, gửi analytics, đổi tiêu đề trang | Service/RxJS pipeline và điểm `subscribe`, Angular `effect`, NgRx Effect |

Ví dụ, `visibleCount = visibleCourses.length` là giá trị dẫn xuất: không cần một biến lưu riêng rồi cập nhật ở nhiều nơi. Ngược lại, kết quả do máy chủ trả về không thể được tính chỉ từ từ khóa; đó là dữ liệu bất đồng bộ cần đưa trở lại trạng thái gốc. Việc **gọi** máy chủ là side effect, còn dữ liệu **nhận được** là đầu vào của một lần chuyển trạng thái.

Một phép tính được coi là **thuần (pure)** khi cùng đầu vào luôn cho cùng kết quả và không làm thay đổi trạng thái bên ngoài. Lọc mảng, tính tổng, kiểm tra một nút có bị vô hiệu hóa hay không là các phép tính thuần. `fetch`, `HttpClient`, ghi log, cập nhật tài liệu DOM hoặc ghi storage là các thao tác có tác động phụ.

```mermaid
flowchart LR
    A["Sự kiện người dùng"] --> B["Cập nhật state gốc"]
    B --> C["Giá trị dẫn xuất: computed / selector"]
    C --> D["Giao diện"]
    A --> E["Luồng tác vụ bất đồng bộ"]
    E --> F["HTTP / storage / dịch vụ bên ngoài"]
    F --> G["Kết quả hoặc lỗi"]
    G --> B
```

Đây là **luồng dữ liệu một chiều**: sự kiện làm đổi state; derived value được tính lại từ state; view đọc derived value. Side effect xử lý công việc bên ngoài rồi công bố kết quả dưới dạng cập nhật state rõ ràng. Không để derived value âm thầm kích hoạt HTTP hoặc tự ghi vào một state khác.

## 2. Phân tách với Angular Signals

Giả sử danh sách khóa học đã có trong bộ nhớ. `courses`, `keyword` và `selectedLevel` là state gốc. `visibleCourses` và `visibleCount` là derived value. Đổi tiêu đề tab trình duyệt theo số kết quả là side effect.

```ts
import { Injectable, computed, effect, inject, signal } from '@angular/core';
import { Title } from '@angular/platform-browser';

export type Level = 'beginner' | 'advanced';
export type LevelFilter = Level | 'all';

export interface Course {
  readonly id: string;
  readonly title: string;
  readonly level: Level;
}

@Injectable()
export class CatalogState {
  private readonly titleService = inject(Title);

  // State gốc: có thể thay đổi từ sự kiện hoặc dữ liệu bên ngoài.
  readonly courses = signal<readonly Course[]>([
    { id: 'ng-101', title: 'Angular cơ bản', level: 'beginner' },
    { id: 'rx-201', title: 'RxJS nâng cao', level: 'advanced' },
    { id: 'ng-301', title: 'Signals nâng cao', level: 'advanced' },
  ]);
  readonly keyword = signal('');
  readonly selectedLevel = signal<LevelFilter>('all');

  // Giá trị dẫn xuất: không tự lưu bản sao danh sách sau lọc.
  readonly visibleCourses = computed(() => {
    const text = this.keyword().trim().toLocaleLowerCase('vi');
    const level = this.selectedLevel();

    return this.courses().filter(
      course =>
        (level === 'all' || course.level === level) &&
        course.title.toLocaleLowerCase('vi').includes(text),
    );
  });
  readonly visibleCount = computed(() => this.visibleCourses().length);

  constructor() {
    // Side effect: đồng bộ giá trị đã tính sang hệ thống bên ngoài.
    effect(() => {
      this.titleService.setTitle(`Khóa học (${this.visibleCount()})`);
    });
  }

  updateKeyword(value: string): void {
    this.keyword.set(value);
  }

  selectLevel(value: LevelFilter): void {
    this.selectedLevel.set(value);
  }
}
```

Store này có thể được cung cấp trong `providers: [CatalogState]` của component để mỗi màn hình có trạng thái riêng. Component đọc `store.visibleCourses()` và `store.visibleCount()` trong template; khi người dùng nhập chữ, event handler chỉ gọi `store.updateKeyword(value)`. Angular tự xác định những `computed` phụ thuộc vào signal đã đổi và cập nhật vùng giao diện liên quan.

Điểm cần phân biệt:

- `signal` giữ một giá trị có thể được cập nhật bằng `set` hoặc `update`.
- `computed` **đọc** signal và tính giá trị mới khi dependency thay đổi; không gọi API, ghi storage hoặc sửa signal khác trong callback tính toán.
- Angular `effect` phục vụ đồng bộ ra bên ngoài (chẳng hạn `Title` hoặc API trình diễn biểu đồ không có giao diện signal). Với một giá trị có thể tính từ signal, hãy dùng `computed` thay vì tạo `effect` chỉ để sao chép sang một signal khác.
- `effect` của Angular được gắn với **injection context**; khi tạo trong constructor/service/component, Angular quản lý việc dọn dẹp theo vòng đời context đó. Khi effect mở một tài nguyên cần đóng (listener, timer, kết nối), dùng cơ chế cleanup phù hợp thay vì chỉ dựa vào việc callback được chạy lại.

**Một lỗi phổ biến: lưu dư state dẫn xuất.**

```ts
// Dễ lệch nhau nếu một nhánh thay courses mà quên cập nhật count.
class ProblematicCatalogState {
  readonly courses = signal<readonly Course[]>([]);
  readonly count = signal(0);
  // effect(() => this.count.set(this.courses().length)); // Không nên sao chép state.
}

// Đúng: chỉ có một nguồn dữ liệu.
class BetterCatalogState {
  readonly courses = signal<readonly Course[]>([]);
  readonly count = computed(() => this.courses().length);
}
```

Nếu cần thay đổi `count` độc lập với danh sách, hãy xem lại mô hình nghiệp vụ: khi đó nó có thể là một dữ kiện khác do API cung cấp (ví dụ `totalItems` của phân trang phía server), chứ không còn là `courses.length`.

## 3. Tách I/O và state bằng RxJS khi gọi HTTP

Trong tìm kiếm từ xa, `query` là state gốc; việc gửi request là side effect; phản hồi thành công/thất bại tạo **chuyển trạng thái**; `count` vẫn tính từ dữ liệu đã nhận. Điều kiện quan trọng: người dùng gõ truy vấn mới thì kết quả của truy vấn cũ không được ghi đè kết quả mới.

Ví dụ sau sử dụng Angular `HttpClient`, `toObservable` và RxJS `switchMap`. API `/api/courses` là endpoint minh họa; ứng dụng phải cấu hình `provideHttpClient()`.

```ts
import { HttpClient } from '@angular/common/http';
import { DestroyRef, Injectable, computed, inject, signal } from '@angular/core';
import { takeUntilDestroyed, toObservable } from '@angular/core/rxjs-interop';
import {
  catchError, distinctUntilChanged, map, of,
  startWith, switchMap, timer,
} from 'rxjs';

// Dùng lại kiểu Course ở ví dụ trước.
type SearchStatus = 'idle' | 'waiting' | 'loading' | 'loaded' | 'error';
interface SearchState {
  readonly status: SearchStatus;
  readonly courses: readonly Course[];
  readonly error: string | null;
}

function makeState(
  status: SearchStatus,
  courses: readonly Course[] = [],
  error: string | null = null,
): SearchState {
  return { status, courses, error };
}

@Injectable({ providedIn: 'root' })
export class CourseApi {
  private readonly http = inject(HttpClient);

  search(query: string) {
    return this.http.get<readonly Course[]>('/api/courses', {
      params: { q: query },
    });
  }
}

@Injectable()
export class RemoteCourseSearch {
  private readonly api = inject(CourseApi);
  private readonly destroyRef = inject(DestroyRef);

  readonly query = signal('');
  readonly result = signal<SearchState>(makeState('idle'));
  readonly resultCount = computed(() => this.result().courses.length);
  readonly isBusy = computed(() =>
    this.result().status === 'waiting' ||
    this.result().status === 'loading',
  );

  constructor() {
    toObservable(this.query).pipe(
      map(query => query.trim()),
      distinctUntilChanged(),
      // Query mới hủy cả thời gian đợi và request cũ đang chạy.
      switchMap(query => {
        if (query === '') {
          return of(makeState('idle'));
        }

        return timer(300).pipe(
          switchMap(() => this.api.search(query).pipe(
            map(courses => makeState('loaded', courses)),
            // Bắt lỗi ở luồng request để lần tìm kiếm sau vẫn hoạt động.
            catchError(() => of(makeState('error', [], 'Không tải được khóa học'))),
            startWith(makeState('loading')),
          )),
          startWith(makeState('waiting')),
        );
      }),
      takeUntilDestroyed(this.destroyRef),
    ).subscribe(nextState => this.result.set(nextState));
  }

  search(value: string): void {
    this.query.set(value);
  }
}
```

Trong ví dụ này, cung cấp `RemoteCourseSearch` ở `providers` của màn hình tìm kiếm để `DestroyRef` gắn với vòng đời màn hình. Một lần tìm kiếm có các bước:

1. Gọi `search('angular')` làm đổi signal `query`.
2. `toObservable` chuyển thay đổi signal thành luồng RxJS; `map` chuẩn hóa và `distinctUntilChanged` tránh lặp cùng truy vấn đã chuẩn hóa.
3. `switchMap` ngoài hủy nhánh của truy vấn trước ngay khi truy vấn mới được phát ra. Nhánh mới phát `waiting`, đợi 300 ms, sau đó phát `loading` và gọi API.
4. Phản hồi phát `loaded` cùng `courses`; lỗi phát `error` cùng thông điệp. Cả hai được ghi qua **một** điểm `subscribe` để cập nhật state.
5. `resultCount` và `isBusy` được tính từ `result`. `takeUntilDestroyed` hủy đăng ký khi màn hình bị hủy.

`switchMap` hủy **subscription** đến request cũ. Với Angular `HttpClient`, hủy đăng ký thường khiến request phía trình duyệt bị abort; dù máy chủ có thể đã bắt đầu xử lý, phản hồi cũ không còn được chuyển đến subscriber hiện tại. Vì thế không dùng kết quả đã lỗi thời để cập nhật giao diện. `toObservable(signal)` phát theo cơ chế ổn định của Angular nên nhiều lần `set` đồng bộ có thể được gộp trước khi xuất hiện ở luồng quan sát.

Đặt `timer(300)` **bên trong** `switchMap` ngoài có dụng ý: thay đổi query có thể hủy ngay cả request đang chạy, kể cả khi truy vấn mới còn trong thời gian đợi. Nếu viết `debounceTime(300)` **trước** `switchMap`, request cũ chỉ bị hủy khi truy vấn mới đi qua bước debounce, nên nó có thể kịp trả dữ liệu cũ trong khoảng đợi đó.

Một vài toán tử RxJS khác giải quyết nhu cầu khác nhau: `concatMap` xếp hàng công việc (phù hợp tác vụ phải thực hiện theo thứ tự), `exhaustMap` bỏ sự kiện mới khi tác vụ cũ chưa xong (phù hợp chống gửi form lặp), `mergeMap` cho phép tác vụ chạy đồng thời. Với **tìm kiếm chỉ quan tâm truy vấn mới nhất**, `switchMap` phù hợp hơn.

> `catchError` nằm **bên trong** luồng request của `switchMap`, để một HTTP error không làm chết luồng theo dõi `query`. Nếu đặt `catchError` không phù hợp ở ngoài cùng rồi trả về `of(...)`, chuỗi có thể hoàn thành và bỏ qua các lần nhập tiếp theo.

## 4. Cùng nguyên tắc khi dùng NgRx Store

Khi nhiều màn hình chia sẻ cùng trạng thái và cần luồng sự kiện có thể theo dõi, NgRx Store diễn đạt sự phân tách bằng **action → reducer → selector**, còn tác vụ ngoài được đưa vào **NgRx Effect**.

| Vai trò | Tổ chức bằng NgRx | Điều không nên làm |
| --- | --- | --- |
| Sự kiện | `loadCourses({ query })`, `setLevel({ level })` | Gọi HTTP ngay trong reducer |
| State gốc | `courses`, `level`, `status`, `error` trong Store | Lưu thêm `visibleCourses` nếu có thể tính từ state |
| Chuyển trạng thái | Reducer thuần, trả object state mới | Sửa trực tiếp mảng/object trong state |
| Giá trị dẫn xuất | Selector được memoize | Tính lại thủ công trong nhiều component rồi đồng bộ bằng side effect |
| Side effect | NgRx Effect nghe action, gọi API, phát action kết quả | Đưa thao tác I/O vào selector |

Ví dụ rút gọn sau dùng cùng kiểu `Course`, `LevelFilter` và `CourseApi` ở trên:

```ts
import { Injectable, inject } from '@angular/core';
import { Actions, createEffect, ofType } from '@ngrx/effects';
import {
  createAction, createFeatureSelector, createReducer,
  createSelector, on, props,
} from '@ngrx/store';
import { catchError, map, of, switchMap } from 'rxjs';

export const loadCourses = createAction(
  '[Catalog] Load', props<{ query: string }>(),
);
export const loadCoursesSuccess = createAction(
  '[Catalog] Load success', props<{ courses: readonly Course[] }>(),
);
export const loadCoursesFailure = createAction(
  '[Catalog] Load failure', props<{ error: string }>(),
);
export const setLevel = createAction(
  '[Catalog] Set level', props<{ level: LevelFilter }>(),
);

interface CatalogStoreState {
  readonly courses: readonly Course[];
  readonly level: LevelFilter;
  readonly status: 'idle' | 'loading' | 'loaded' | 'error';
  readonly error: string | null;
}

const initialState: CatalogStoreState = {
  courses: [], level: 'all', status: 'idle', error: null,
};

export const catalogReducer = createReducer(
  initialState,
  on(loadCourses, state => ({ ...state, status: 'loading' as const, error: null })),
  on(loadCoursesSuccess, (state, { courses }) => ({
    ...state, courses, status: 'loaded' as const, error: null,
  })),
  on(loadCoursesFailure, (state, { error }) => ({
    ...state, courses: [], status: 'error' as const, error,
  })),
  on(setLevel, (state, { level }) => ({ ...state, level })),
);

const selectCatalog = createFeatureSelector<CatalogStoreState>('catalog');
const selectCourses = createSelector(selectCatalog, state => state.courses);
const selectLevel = createSelector(selectCatalog, state => state.level);

export const selectVisibleCourses = createSelector(
  selectCourses,
  selectLevel,
  (courses, level) => courses.filter(
    course => level === 'all' || course.level === level,
  ),
);

@Injectable()
export class CatalogEffects {
  private readonly actions$ = inject(Actions);
  private readonly api = inject(CourseApi);

  readonly load$ = createEffect(() => this.actions$.pipe(
    ofType(loadCourses),
    switchMap(({ query }) => this.api.search(query).pipe(
      map(courses => loadCoursesSuccess({ courses })),
      catchError(() => of(loadCoursesFailure({ error: 'Không tải được khóa học' }))),
    )),
  ));
}
```

Feature state phải được đăng ký đúng khóa `'catalog'` (ví dụ `provideState('catalog', catalogReducer)`), và effect được đăng ký trong DI (ví dụ `provideEffects(CatalogEffects)`). Khi component dispatch `loadCourses({ query })`, reducer chuyển sang `loading`; effect gọi API và phát action kết quả; reducer nhận action kết quả và cập nhật state; selector tính danh sách lọc. Những bước này có thể kiểm tra độc lập.

Trong NgRx, `switchMap` ở ví dụ trên hủy request trước khi có action `loadCourses` mới. Nếu muốn debounce từ thao tác gõ phím, xử lý ở luồng input trước khi dispatch action (hoặc thiết kế luồng debounce có chủ đích), tránh để mỗi ký tự trở thành một request không cần thiết. Các action kết quả nên mang dữ liệu/lỗi rõ ràng để reducer vẫn là hàm thuần.

## 5. Chọn cơ chế nào và kiểm soát vòng đời ra sao?

Các công cụ không loại trừ nhau: một feature Angular có thể dùng Signals cho trạng thái giao diện, RxJS cho tác vụ bất đồng bộ và NgRx khi trạng thái dùng chung cần quy trình action/reducer/effect.

| Nhu cầu | Gợi ý | Lý do |
| --- | --- | --- |
| Một giá trị UI thay đổi đồng bộ | `signal` | Đơn giản, dễ đọc/ghi tại event handler |
| Giá trị tính lại từ nhiều signal | `computed` | Một nguồn sự thật, tự theo dõi dependency |
| Phối hợp HTTP, thời gian, hủy request, nhiều sự kiện | RxJS (`switchMap`, `timer`, `catchError`, …) | Diễn đạt vòng đời của luồng bất đồng bộ |
| Đổi tiêu đề trang, cập nhật API thư viện ngoài | Angular `effect` | Đồng bộ state ra hệ thống ngoài; quản lý cleanup |
| State nhiều feature cần truy vết action | NgRx Store + selector + Effect | Reducer thuần, dữ liệu dễ truy vết và kiểm thử |

**Nguyên tắc vòng đời:** mỗi subscription tự tạo phải có chủ sở hữu và điểm kết thúc. Trong Angular component/service theo vòng đời component, `takeUntilDestroyed` là cách thông dụng. Khi dùng `async` pipe hoặc `toSignal` trong template/component, Angular có thể quản lý subscription theo context; tránh tạo nhiều `subscribe()` rời rạc ở các event handler. Dù chọn cách nào, việc hủy đăng ký phải đi cùng vòng đời của nơi sở hữu dữ liệu.

Một `effect` cũng không nên được dùng để phát tán thay đổi sang một chuỗi signal khác (`A → effect → B → effect → C`). Chuỗi đó che mất phụ thuộc và có thể gây vòng lặp cập nhật. Hãy biểu diễn `B`, `C` bằng `computed` nếu chúng chỉ phụ thuộc vào `A`; dùng sự kiện hoặc một hàm cập nhật rõ ràng nếu thực sự có quyết định thay đổi state.

## 6. Kiểm thử đúng ranh giới

Phân tách ba vai trò giúp bài kiểm thử gọn hơn vì mỗi kiểm thử có đúng một nguyên nhân và kết quả mong đợi:

| Kiểm thử | Đầu vào/hành động | Điều cần khẳng định |
| --- | --- | --- |
| Derived value | `courses` có ba khóa học; `selectedLevel = 'advanced'` | `visibleCourses()` có đúng hai khóa học, `visibleCount()` bằng `2` |
| Thay đổi state | Đổi `keyword` từ rỗng sang `RxJS` | Danh sách lọc được tính lại mà không phải gọi `set` cho `visibleCount` |
| Side effect ngoài UI | Thay đổi số khóa học đang hiển thị | `Title.setTitle` được gọi với số mới; `computed` không trực tiếp gọi service |
| Hủy request cũ | Nhập `ang`, khởi chạy request; sau đó nhập `angular` | Subscription của request `ang` bị hủy, phản hồi cũ không ghi đè state mới |
| Chuyển trạng thái lỗi | Request trả lỗi rồi người dùng thử lại | State chuyển sang `error`; lần sau vẫn có thể chuyển `waiting → loading → loaded` |
| Kết thúc vòng đời | Hủy component sở hữu `RemoteCourseSearch` | Không còn subscription của màn hình để cập nhật state sau khi hủy |
| NgRx reducer/selector | Gửi action success và chọn cấp độ | Reducer trả state mới thuần; selector chỉ trả khóa học phù hợp |

Với HTTP, có thể dùng `HttpTestingController` để chủ động phản hồi và kiểm tra request bị hủy; với RxJS stream độc lập có thể dùng `TestScheduler` để kiểm thử thứ tự sự kiện theo thời gian ảo. Kiểm thử reducer và selector không cần gọi HTTP. Không nên kiểm tra bằng cách đợi request thật hoặc phụ thuộc vào tốc độ mạng.

## 7. Bài tập tự thực hành

Một trang có ba điều kiện lọc: `keyword`, `selectedLevel` và `onlyFavorites`. API trả về danh sách khóa học cùng trạng thái request. Trang phải hiển thị số kết quả, đặt tiêu đề tab theo số đó và tự động tìm kiếm khi từ khóa đổi; mỗi request mới phải thay thế request cũ.

**Yêu cầu:**

1. Liệt kê các giá trị thuộc state gốc và các giá trị có thể dẫn xuất. Giải thích vì sao `loading` là state nhưng `isBusy` có thể là giá trị dẫn xuất từ `status`.
2. Viết `computed` (hoặc selector) lọc đồng thời theo ba điều kiện mà không lưu thêm một bản sao danh sách đã lọc.
3. Chọn chỗ đặt HTTP và cách hủy request cũ; đảm bảo một lỗi HTTP không làm mất khả năng tìm kiếm tiếp.
4. Chọn chỗ cập nhật tiêu đề trình duyệt; giải thích vì sao không thực hiện trong `computed`.
5. Viết ba ca kiểm thử: thay bộ lọc, request cũ bị hủy, lỗi rồi tìm kiếm lại thành công.

<details>
<summary>Gợi ý tự đối chiếu</summary>

- State gốc gồm bộ lọc, danh sách do API trả về và trạng thái tải/lỗi. `visibleCourses`, `visibleCount`, `isBusy` là giá trị dẫn xuất.
- Biểu thức lọc dùng điều kiện `course.title.includes(keyword)` kết hợp kiểm tra cấp độ và yêu thích; không lưu `filteredCourses` bằng một `signal` cập nhật thủ công.
- Dùng luồng RxJS với `switchMap` cho tìm kiếm mới nhất và `catchError` trong nhánh request; giới hạn vòng đời bằng `takeUntilDestroyed` khi tự subscribe.
- Dùng `effect` đồng bộ `visibleCount` đến `Title`, hoặc một cơ chế tác động phụ tương ứng nếu đang dùng NgRx; không đặt `Title.setTitle` trong selector.
- Mỗi ca kiểm thử nên xác nhận chuyển trạng thái hoặc hành vi từ đầu vào quan sát được, không phụ thuộc vào triển khai nội bộ.

</details>

## Ghi nhớ

Hãy hỏi theo thứ tự: **Dữ kiện này có phải lưu không? Nếu tính được thì phụ thuộc vào đâu? Nếu cần tương tác bên ngoài thì ai chịu trách nhiệm và khi nào kết thúc?** Lưu tối thiểu state gốc, dẫn xuất thuần từ state đó và đặt side effect tại ranh giới có thể quản lý lỗi, hủy và kiểm thử. Đây là cùng một tư duy dù triển khai bằng Signals, RxJS hay NgRx.
