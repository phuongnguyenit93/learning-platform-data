# Giữ RxJS cho luồng cần thời gian, hủy và kết hợp sự kiện

## Mục tiêu học tập

Trong module **ANGULAR_REACTIVE_PROGRAMMING**, chúng ta tổ chức trạng thái và luồng sự kiện trong Angular bằng **Signals, RxJS và NgRx**: kết hợp dữ liệu đồng bộ và bất đồng bộ, kiểm soát đăng ký, hủy yêu cầu cũ và kiểm thử những chuyển đổi trạng thái. Khi hiện đại hóa một ứng dụng Angular, câu hỏi không phải **“thay hết RxJS bằng Signals được không?”** mà là **“đâu là trạng thái hiện hành, đâu là một chuỗi sự kiện có ngữ nghĩa thời gian và vòng đời?”**.

Bài thuộc chương **Di trú và kiến trúc**, đúng đề mục **“Giữ RxJS cho luồng cần thời gian, hủy và kết hợp sự kiện”**. Chúng ta sẽ thiết kế một trang tìm kiếm khóa học kết hợp route, ô tìm kiếm, bộ lọc, thao tác làm mới và HTTP. Đồng thời, ta phân tích autosave, kéo-thả, luồng realtime và NgRx Effects để chọn ranh giới giữa **Signals để đọc trạng thái** với **RxJS để điều phối sự kiện và tác vụ bất đồng bộ**.

Sau bài, bạn có thể:

1. Phân biệt **state snapshot** (giá trị mới nhất) với **event sequence** (nhiều sự kiện có thứ tự và có thể cần xử lý từng cái).
2. Nhận biết những yêu cầu nên tiếp tục dùng RxJS: `debounceTime`, `throttleTime`, `auditTime`, `switchMap`, `concatMap`, `mergeMap`, `exhaustMap`, `combineLatest`, `withLatestFrom`, `takeUntil` và retry có chính sách.
3. Chỉ ra những phần có thể di trú sang Signal/`computed` mà không đánh mất behavior.
4. Dùng `toSignal` và `toObservable` như **ranh giới một lần**, không tạo bridge trong template/getter/`computed`.
5. Thiết kế một pipeline tìm kiếm latest-only gồm route, query, filter, refresh, HTTP, loading/success/error và cancellation.
6. Phân biệt **hủy subscription phía client** với **hủy công việc backend**, đặc biệt đối với lệnh ghi.
7. Giải thích vì sao Signal stabilization có thể gom nhiều lần `set`, không phù hợp khi phải bảo toàn mọi command.
8. Chọn flattening operator đúng ngữ nghĩa nghiệp vụ: latest search, autosave tuần tự, submit chống trùng và công việc độc lập.
9. Cấu trúc vòng đời theo component, service, route hoặc root, tránh duplicated subscriptions và lỗi cache scope.
10. Kiểm thử thứ tự sự kiện/cancellation bằng RxJS TestScheduler, HTTP testing và kiểm tra state thông qua Signals.
11. Thực hiện kế hoạch di trú có baseline, adapter tạm, test parity, metrics và rollback, thay vì đổi API hàng loạt.
12. Đánh giá và giải thích trade-off về latency, memory, complexity và người dùng cuối.

> **Nguyên tắc kiến trúc:** **Signal diễn tả “giá trị hiện hành là gì?”; Observable có thể diễn tả “những gì đã xảy ra, theo trình tự nào, khi nào, và cách ngừng công việc cũ?”**. Đây là hai công cụ bổ sung nhau, không phải hai trường phái phải chọn một.

## 1. Bài toán di trú thường bắt đầu từ một hiểu nhầm

Một ứng dụng Angular ban đầu dùng:

```ts
readonly selectedCourse$ = this.store.select(
  selectSelectedCourse
);

readonly searchResults$ = this.searchQuery$.pipe(
  debounceTime(250),
  distinctUntilChanged(),
  switchMap(query => this.api.search(query))
);
```

Sau khi ứng dụng có Signals, nhóm phát triển thử đổi cả hai thành:

```ts
readonly selectedCourse = signal<Course | null>(null);
readonly searchQuery = signal('');

readonly searchResults = computed(() =>
  this.api.search(this.searchQuery())
);
```

Đoạn sau **không tương đương**:

- `computed` trả về **Observable object** từ `api.search(...)`, không trả dữ liệu đã tải.
- Không có `debounceTime`: không giữ chính sách chờ người dùng dừng gõ.
- Không có `switchMap`: không hủy subscription request trước.
- Không có owner của HTTP subscription hoặc error policy.
- Nếu đặt `subscribe()` trong `computed` để “sửa”, lại đưa side effect vào một derivation thuần và có nguy cơ mở request lặp.
- Việc chuyển `selectedCourse$` sang Signal **có thể** hợp lý, nhưng không đồng nghĩa luồng tìm kiếm cũng phải rời RxJS.

Một cách đúng hơn là **giữ RxJS xử lý tiến trình tìm kiếm**, sau đó expose kết quả cho template bằng `toSignal` một lần nếu UI muốn đọc Signal.

### 1.1. Cùng một feature có hai loại dữ liệu

| Đối tượng | Bản chất chính | Hướng mô hình hóa |
| --- | --- | --- |
| ID khóa học đang chọn | Giá trị hiện hành | `signal` hoặc NgRx state/selector |
| Danh sách đã tải | State snapshot hoặc server cache | Store/Signal/selector |
| Tổng số khóa học hiển thị | Giá trị dẫn xuất từ state | `computed`/NgRx selector |
| Trạng thái đang tải, lỗi, thành công | State của một tác vụ | Signal/Store read model |
| Mỗi phím nhập người dùng | Sự kiện có thứ tự và thời điểm | `valueChanges`/Observable |
| Chờ 250 ms sau khi ngừng gõ | Quy tắc thời gian | RxJS `debounceTime` |
| Hủy GET cũ khi query mới xuất hiện | Quy tắc concurrency và resource | RxJS `switchMap` |
| Mỗi lần bấm “Lưu” phải được xử lý | Command stream | RxJS + operator theo nghiệp vụ |
| Chuỗi pointerdown/move/up | Event session có điểm bắt đầu/kết thúc | RxJS `fromEvent`/`takeUntil` |
| Layout list/grid | Giá trị hiện hành | Signal/Store state |
| Refresh cùng query, dù query không đổi | Ý định sự kiện riêng | Subject/action/command stream |

### 1.2. Không lấy số dòng code làm tiêu chí di trú

Một đoạn `computed(...)` ngắn hơn `combineLatest(...).pipe(switchMap(...))` nhưng làm mất ordering hoặc cancellation **không phải kiến trúc tốt hơn**. Ngược lại, giữ cả một hệ Observable/Subject chỉ để tính `firstName + ' ' + lastName` có thể làm code khó hiểu không cần thiết.

Nên tối ưu **ngữ nghĩa và ownership**, sau đó mới tối giản syntax.

## 2. Giá trị hiện hành và lịch sử sự kiện khác nhau

### 2.1. Signal là nơi đọc giá trị mới nhất

```ts
import { computed, signal } from '@angular/core';

const quantity = signal(2);
const unitPriceVnd = signal(100_000);

const totalPriceVnd = computed(() =>
  quantity() * unitPriceVnd()
);

quantity.set(3);

console.log(totalPriceVnd()); // 300_000
```

Ở đây chỉ cần **số lượng hiện hành** và phép tính từ hai Signals. Không cần biết người dùng đã đặt quantity=1, rồi 2, rồi 3 bao nhiêu lần trước khi đọc.

### 2.2. Observable có thể giữ từng lệnh riêng biệt

```ts
import { Subject } from 'rxjs';

interface SaveCommand {
  readonly draftId: string;
  readonly version: number;
  readonly content: string;
}

const saveCommands$ = new Subject<SaveCommand>();

saveCommands$.next({
  draftId: 'D101',
  version: 1,
  content: 'Bản nháp 1'
});

saveCommands$.next({
  draftId: 'D101',
  version: 2,
  content: 'Bản nháp 2'
});
```

Nếu nghiệp vụ yêu cầu **mỗi phiên bản được gửi và có kết quả xác nhận riêng**, hai commands là hai events. Biến chúng thành một `signal<SaveCommand>` và chỉ đọc phiên bản cuối có thể **làm mất command đầu** trước khi consumer xử lý.

**Lưu ý:** `Subject` không replay những sự kiện được phát trước khi có subscriber. Nếu một command phải được lưu bền vững hoặc chắc chắn xử lý sau khi app đóng/mở lại, cần queue/backend persistence có hợp đồng riêng; `Subject` không phải durable message broker.

### 2.3. Signal stabilization và `toObservable`

```ts
const selectedId = signal('C101');

// Nếu các giá trị được set trước khi Angular effect dùng
// bởi toObservable được đồng bộ:
selectedId.set('C202');
selectedId.set('C303');
```

Một `toObservable(selectedId)` có thể chỉ phát **giá trị cuối sau stabilization**, thay vì nhất định phát C202 rồi C303. Điều này đúng với mục tiêu đồng bộ state hiện hành, nhưng **không tương đương** event log.

Không triển khai hàng đợi thanh toán, gửi audit event hoặc autosave mỗi command bằng cách đòi `toObservable(signal)` phải phát mọi giá trị trung gian.

### 2.4. Time, ordering, backpressure

Nếu yêu cầu là:

- “Chỉ gửi yêu cầu sau 250 ms không có chữ mới” → `debounceTime`.
- “Mỗi 100 ms lấy sự kiện mới nhất trong cửa sổ” → `auditTime`.
- “Lấy sự kiện đầu rồi bỏ bớt sự kiện trong cửa sổ” → `throttleTime` theo cấu hình.
- “Chỉ làm request mới nhất, bỏ request cũ” → `switchMap`.
- “Mọi lệnh đều cần hoàn tất theo thứ tự” → `concatMap`.
- “Bỏ submit mới trong khi submit đang chạy” → `exhaustMap`.
- “Cho phép công việc độc lập chạy song song, giới hạn concurrency” → `mergeMap(project, concurrency)`.

đó là **ngữ nghĩa theo sự kiện/thời gian**, không phải chỉ một công thức tính từ state snapshot.

## 3. Sơ đồ quyết định: giữ RxJS ở đâu?

```text
                  Một yêu cầu reactive
                           │
                  ┌────────┴────────┐
                  │                 │
       Chỉ cần giá trị hiện hành?   Cần mỗi event hoặc thời gian?
                  │                 │
                  ▼                 ▼
          signal / computed       Observable / RxJS
                  │                 │
           State/selector         debounce / merge
                  │               switch / concat
                  │               cancel / retry
                  └────────┬────────┘
                           ▼
                    View model cho UI
                           │
             toSignal một lần / AsyncPipe
                           │
                           ▼
                      Angular view
```

### 3.1. Ma trận lựa chọn

| Câu hỏi | Thường nghiêng về |
| --- | --- |
| Giá trị được đọc đồng bộ, có default rõ? | Signal |
| Có thể tính thuần từ những state nguồn? | `computed` hoặc NgRx selector |
| Có chuỗi input event có thể mất giá trị trung gian không? | RxJS để giữ những events cần thiết |
| Có time window/debounce/audit/scheduler? | RxJS |
| Có hủy task đang chạy khi khóa dữ liệu đổi? | RxJS `switchMap` hoặc `effect(onCleanup)` phù hợp |
| Có nhiều nguồn event cần merge, race, zip, combine? | RxJS combinators với đúng semantics |
| Cần reducers/actions/auditability trên nhiều features? | NgRx Store/Effects; selector có thể expose Observable hoặc Signal |
| Chỉ render Observable đã có? | `AsyncPipe` |
| Template thiên về Signals nhưng nguồn bất đồng bộ? | Pipeline RxJS → `toSignal` một lần |
| Resource thay theo một Signal duy nhất, không có nhu cầu timing/combining phức tạp? | Có thể dùng `effect(onCleanup)`/Angular resource phù hợp; phải quản lý race/owner |

### 3.2. Không cần biến toàn bộ Signals thành Observable

Nếu một component chỉ hiển thị:

```ts
readonly fullName = computed(() =>
  this.firstName().trim() + ' ' + this.lastName().trim()
);
```

thì tạo `toObservable(firstName)`, `combineLatest`, `map`, rồi `toSignal` trở lại chỉ thêm moving parts. RxJS hữu ích vì **ngữ nghĩa nguồn**, không phải vì mọi phép toán phải là stream.

### 3.3. Không cần biến toàn bộ Observables thành Signal

Một Observable dùng trong NgRx Effect để xử lý actions, không được template đọc trực tiếp, có thể **ở nguyên dạng RxJS**. Không tạo `toSignal` trong effect chỉ để rồi convert ngược thành Observable.

## 4. Kiểm kê kiến trúc trước khi di trú

Trước khi đổi API, kiểm kê **trách nhiệm** của từng stream, không chỉ tìm bằng chữ `Observable`.

### 4.1. Phiếu kiểm kê

| Trường | Câu hỏi |
| --- | --- |
| Tên và owner | Stream thuộc component, route, feature service hay root? |
| Loại nguồn | Form, Router, HTTP, timer, WebSocket, action, computed selector? |
| Giá trị hay sự kiện | Có mất event trung gian được không? |
| Tần suất | Ít khi đổi, mỗi keystroke, hàng chục lần/giây? |
| Thời gian | Có debounce/throttle/audit, timeout, delay, window? |
| Concurrency | Latest-only, queue, parallel, drop khi busy? |
| Lifecycle | Hủy khi ID đổi, route rời, component destroy hay logout? |
| Multicasting/cache | Có shareReplay? cache key/TTL/scope là gì? |
| Error/retry | Lỗi có kết thúc outer stream không? Cho phép thử lại thế nào? |
| Consumer | Template, imperative adapter, NgRx Effect, background process? |
| Tính đúng | Các trường hợp A→B→A, same ID, null, response sai thứ tự? |
| Bằng chứng | Test hiện có, contract API, telemetry và latency baseline? |

### 4.2. Phân nhóm xử lý

- **Giữ RxJS:** Stream có thời gian, event ordering, cancellation/concurrency, polling, multi-event orchestration.
- **Có thể chuyển sang Signal:** Trạng thái hiện hành của UI, selection, toggle, cờ loading, số liệu dẫn xuất thuần.
- **Giữ NgRx Store:** Feature/global state đã có action/reducer/selector contract và nhiều consumers; có thể expose `Store.selectSignal` cho Angular template nếu phù hợp.
- **Bridge tại ranh giới:** Dữ liệu đi từ RxJS sang Signal view model bằng `toSignal` một lần; hoặc từ Signal thay đổi sang Observable bằng `toObservable` khi thật sự cần operators.
- **Việc chưa nên di trú:** Luồng đang có race/cleanup bug chưa được hiểu; trước hết viết characterization tests và ghi nhận behavior.

### 4.3. Quy tắc bảo toàn semantics

Khi sửa:

```ts
search$.pipe(
  debounceTime(250),
  distinctUntilChanged(),
  switchMap(query => api.search(query))
);
```

đừng chỉ đối chiếu “UI vẫn hiển thị một danh sách”. Hãy so:

1. Có mấy HTTP requests khi gõ nhanh?
2. Request nào còn active sau khi query mới đến?
3. Lỗi HTTP có làm mất khả năng tìm tiếp không?
4. Nếu nhập lại cùng query bằng nút Refresh, request có chạy lại không?
5. Component bị hủy thì subscription có đóng không?
6. Có còn request của user/tenant trước sau khi chuyển quyền không?

Đây mới là **parity test** của một migration.

## 5. Ví dụ xuyên suốt: trang tìm khóa học

Ta dùng dữ liệu học tập cố định. Chúng chỉ là **fixtures minh họa**, không phải dữ liệu ứng dụng hoặc endpoint đã tồn tại.

### 5.1. Dữ liệu mẫu

| ID | Tiêu đề | Trình độ | Giá giả định |
| --- | --- | --- | ---: |
| C101 | Angular Signals | basic | 250.000 VND |
| C202 | RxJS Operators | advanced | 180.000 VND |
| C303 | NgRx Effects | advanced | 300.000 VND |

Yêu cầu sản phẩm giả định:

- Route chứa nhóm khóa học `category`.
- Người dùng gõ query; HTTP search chỉ chạy sau khi gõ tạm dừng.
- Level có thể chọn `all/basic/advanced`.
- Sort theo giá tăng hoặc tên tăng.
- Nút Refresh phải tải lại **cùng tiêu chí**, dù query không đổi.
- Khi tiêu chí thay, request trước **không được ghi dữ liệu UI**.
- Khi HTTP lỗi, form vẫn hoạt động để người dùng tìm tiếp.
- Khi route/component bị hủy, subscription thuộc trang phải được đóng.
- View hiển thị loading, ready, error và danh sách với IDs ổn định.

### 5.2. Domain types

```ts
// course-search.models.ts

export type CourseLevel = 'basic' | 'advanced';
export type LevelFilter = CourseLevel | 'all';
export type SortMode = 'price-asc' | 'title-asc';

export interface Course {
  readonly id: string;
  readonly title: string;
  readonly level: CourseLevel;
  readonly priceVnd: number;
}

export interface SearchCriteria {
  readonly category: string;
  readonly query: string;
  readonly level: LevelFilter;
  readonly sort: SortMode;
}

export interface SearchPage {
  readonly items: readonly Course[];
  readonly totalCount: number;
}

export type SearchVm =
  | { readonly kind: 'loading'; readonly criteria: SearchCriteria }
  | {
      readonly kind: 'ready';
      readonly criteria: SearchCriteria;
      readonly items: readonly Course[];
      readonly totalCount: number;
    }
  | {
      readonly kind: 'error';
      readonly criteria: SearchCriteria;
      readonly message: string;
    };
```

`totalCount` do API trả về là số records khớp trong toàn tập server **theo tiêu chí hiện hành**; không suy từ `items.length` nếu có phân trang. Giá là số nguyên VND trong dữ liệu giả; không có yêu cầu cộng tổng doanh thu.

### 5.3. API port với ownership rõ

```ts
// course-search.api.ts

import { InjectionToken } from '@angular/core';
import { Observable } from 'rxjs';
import {
  SearchCriteria,
  SearchPage
} from './course-search.models';

export interface CourseSearchApi {
  search(criteria: SearchCriteria): Observable<SearchPage>;
}

export const COURSE_SEARCH_API =
  new InjectionToken<CourseSearchApi>(
    'Course Search API'
  );
```

Mẫu endpoint có thể là `GET /api/courses` nhưng bài không giả định backend thật đã được khai báo. Adapter HTTP sẽ ánh xạ `SearchCriteria` sang query params và chịu trách nhiệm authentication/error normalization theo ứng dụng.

### 5.4. Sơ đồ luồng tổng thể

```text
ActivatedRoute.paramMap ─── category$
FormControl.valueChanges ── query$ (debounce)
FormControl.valueChanges ── level$
FormControl.valueChanges ── sort$
                 │
                 ▼
        combineLatest(criteria$)
                 │
       shareReplay(1, refCount)
                 │
                 ├───────────────────────┐
                 │                       │
                 ▼                       ▼
          criteria change         refresh click event
                 │                       │
                 └─────────┬─────────────┘
                           ▼
                    search intents$
                           │
                    switchMap(api.search)
                           │
                 loading / ready / error
                           │
                   toSignal (một lần)
                           │
                  Angular template
```

Đây là **kiến trúc hybrid**: RxJS giữ các quan hệ theo thời gian và nhiều nguồn, Signal làm read model tiện cho template.

## 6. Tạo streams nguồn một lần

### 6.1. Chuẩn hóa query

```ts
import {
  debounceTime,
  distinctUntilChanged,
  map,
  startWith
} from 'rxjs';

const query$ = searchControl.valueChanges.pipe(
  startWith(searchControl.value),
  map(value => value.trim().toLowerCase()),
  debounceTime(250),
  distinctUntilChanged()
);
```

`searchControl` ở đây là `FormControl<string>` với `nonNullable:true`. Mục đích:

- `map`: chuẩn hóa theo business rule.
- `debounceTime(250)`: giảm request khi người dùng còn gõ.
- `distinctUntilChanged`: không phát lại cùng query normalized chỉ vì form event lặp.

**Chú ý:** Với vị trí `startWith` trước `debounceTime`, **initial query cũng được debounce 250 ms**. Nếu trang cần tải ngay ở lần mở, cần đổi vị trí `startWith` hoặc thiết kế một initial-load intent riêng và kiểm tra lại việc duplicate emission. Không nên mặc định initial request luôn chạy tức thời.

### 6.2. Nguồn route

```ts
const category$ = route.paramMap.pipe(
  map(params => params.get('category') ?? 'all'),
  distinctUntilChanged()
);
```

`ActivatedRoute.paramMap` có thể phát khi điều hướng trong cùng component instance. Việc chỉ đọc `route.snapshot.paramMap` tại constructor sẽ không tự theo dõi các lần đổi param sau đó.

Nếu category ảnh hưởng quyền truy cập/tenant, đổi route phải được xem là **tiêu chí mới**, không đơn thuần là một nhãn UI. Không giữ data từ context trước khi chuyển scope mà thiếu guard.

### 6.3. Hai FormControl không cần debounce giống query

```ts
const level$ = levelControl.valueChanges.pipe(
  startWith(levelControl.value),
  distinctUntilChanged()
);

const sort$ = sortControl.valueChanges.pipe(
  startWith(sortControl.value),
  distinctUntilChanged()
);
```

Level/sort là lựa chọn rời rạc; có thể phản hồi ngay thay vì delay thêm 250 ms. Chỉ debounce nơi **tần suất và UX thực sự yêu cầu**.

### 6.4. Kết hợp thành một tiêu chí nhất quán

```ts
import {
  combineLatest,
  map
} from 'rxjs';

const criteria$ = combineLatest([
  category$,
  query$,
  level$,
  sort$
]).pipe(
  map(([category, query, level, sort]): SearchCriteria => ({
    category,
    query,
    level,
    sort
  }))
);
```

`combineLatest` phát khi **mọi nguồn đã emit ít nhất một giá trị**, sau đó phát khi một input đổi. Form controls có `startWith`, route paramMap thường có current param cho subscriber; nhưng không được giả định một custom source chưa emit mà cũng làm combineLatest phát ngay.

### 6.5. Khi nào `withLatestFrom` phù hợp hơn `combineLatest`?

Nếu user bấm Refresh, ta muốn một event **từ nút Refresh** kích hoạt request với **tiêu chí mới nhất**. `withLatestFrom(criteria$)` đúng: criteria đổi riêng lẻ không làm refresh event xảy ra, còn refresh click lấy snapshot criteria.

Ngược lại, nếu dùng `combineLatest([refresh$,criteria$])` để tạo refresh stream, sau lần refresh đầu, **mỗi lần criteria đổi** cũng có thể kích hoạt thêm một request trên nhánh refresh — điều rất dễ vô tình nhân đôi.

## 7. Giữ sự kiện Refresh riêng, không ép thành Signal state

Giả sử người dùng lọc C101 rồi bấm Refresh hai lần. Hai clicks có thể là **hai command events**; chúng không phải một giá trị Boolean “refresh=true”.

### 7.1. Subject cho intent được quản lý

```ts
import {
  Subject,
  merge,
  map,
  shareReplay,
  withLatestFrom
} from 'rxjs';

const refreshClicks$ = new Subject<void>();

const sharedCriteria$ = criteria$.pipe(
  shareReplay({
    bufferSize: 1,
    refCount: true
  })
);

const searchIntents$ = merge(
  sharedCriteria$,

  refreshClicks$.pipe(
    withLatestFrom(sharedCriteria$),
    map(([, criteria]) => criteria)
  )
);
```

Trong một **component instance**, `sharedCriteria$` cho phép hai nhánh trong `merge` dùng cùng một Observable criteria được multicast. Nếu không share, các form/route sources có thể bị subscribe hai lần; điều đó có thể ảnh hưởng side effects của upstream hoặc tăng việc không cần thiết.

**Quan trọng:** `shareReplay` không là cache vô hạn theo query, cũng không cung cấp TTL. Ở đây nó chỉ chia sẻ **criteria snapshot của owner trang**, với `refCount:true` để giảm khả năng giữ upstream khi không còn subscriber.

### 7.2. Vì sao không dùng `distinctUntilChanged` cuối toàn stream?

Nếu đặt:

```ts
const requests$ = searchIntents$.pipe(
  distinctUntilChanged(
    (a, b) => sameCriteria(a, b)
  )
);
```

thì **Refresh cùng criteria** có thể bị loại bỏ hoàn toàn. Ở đây `distinctUntilChanged` nên xử lý **query typing stream**, không áp dụng mù quáng lên **mọi command intents**.

### 7.3. Thứ tự subscribe cần được thiết kế

`refreshClicks$` là Subject không replay; nếu bấm refresh **trước khi pipeline có subscriber**, sự kiện có thể bị mất. Trong ví dụ trang, `toSignal(searchVm$)` được tạo lúc component khởi tạo nên subscribe theo owner, nhưng ở hệ thống thực phải xét thời điểm view/component bắt đầu sống.

Nếu refresh phải được chấp nhận ngay cả khi component chưa có subscriber hoặc app đang offline, cần command bus/queue có retention hoặc state machine rõ, không trông chờ `Subject` đơn thuần.

### 7.4. Repeated refresh và in-flight request

Với `switchMap`, bấm Refresh mới **hủy inner GET đang chạy** và mở request mới. Đây là policy phù hợp cho đọc “chỉ quan tâm kết quả mới nhất”. Nếu yêu cầu là “chỉ cho một refresh đang chạy, bỏ clicks tiếp theo”, `exhaustMap` có thể hợp lý hơn; nếu phải đếm mọi yêu cầu refresh, dùng operator khác và hợp đồng khác.

## 8. Một pipeline latest-only hoàn chỉnh

### 8.1. Tạo Search VM từ HTTP

```ts
import {
  catchError,
  map,
  of,
  startWith,
  switchMap
} from 'rxjs';

const searchVm$ = searchIntents$.pipe(
  switchMap(criteria =>
    api.search(criteria).pipe(
      map((page): SearchVm => ({
        kind: 'ready',
        criteria,
        items: page.items,
        totalCount: page.totalCount
      })),

      catchError(() =>
        of<SearchVm>({
          kind: 'error',
          criteria,
          message: 'Không thể tải danh sách khóa học.'
        })
      ),

      startWith({
        kind: 'loading',
        criteria
      } as SearchVm)
    )
  )
);
```

### 8.2. Ý nghĩa pipeline

- Criteria thay đổi hoặc có refresh event → phát một **search intent**.
- `switchMap` unsubscribe inner request cũ, chỉ giữ inner mới nhất cho subscriber.
- `startWith` trong inner phát trạng thái loading cho **mỗi** search intent.
- `map` chuyển thành ready VM.
- `catchError` **ở inner**, biến lỗi của request này thành error VM nhưng **không kết thúc outer event stream**.
- Mỗi VM chứa đúng `criteria` của request, giúp UI/log phân biệt kết quả và nguồn input.

### 8.3. Lỗi của `catchError` đặt sai tầng

```ts
// Không phù hợp nếu muốn tìm tiếp sau HTTP error:
const broken$ = searchIntents$.pipe(
  switchMap(criteria => api.search(criteria)),
  catchError(() => of({ items: [], totalCount: 0 }))
);
```

Sau lỗi đầu tiên, outer chain được thay bằng Observable fallback rồi có thể complete; query tiếp theo không còn được xử lý. Đặt `catchError` bên trong `switchMap` nếu policy là **mỗi request lỗi riêng, stream input vẫn sống**.

### 8.4. Success rỗng không phải error

Nếu API trả:

```ts
{
  items: [],
  totalCount: 0
}
```

đó là `kind:'ready'` với kết quả rỗng, không phải lỗi HTTP. Template có thể hiển thị “Không có khóa học phù hợp” ở ready branch nếu count 0. Khi API lỗi, dùng `kind:'error'`; không nuốt lỗi thành `[]` vì UI sẽ báo sai.

### 8.5. Cancellation không có nghĩa rollback

`switchMap` unsubscribe Angular `HttpClient` Observable cũ. Với HTTP GET, điều này thường là cơ chế hủy request phía client. Tuy nhiên:

- Browser/network có thể đã gửi request đến server.
- Server có thể vẫn hoàn tất xử lý.
- Với thao tác ghi, server có thể đã commit dù client hủy.
- Nếu adapter bọc Promise/SDK không thể cancel, công việc nền vẫn có thể tiếp diễn.
- Các callback side effect ngoài Observable chain vẫn cần ownership và request version guard.

Vì thế không dùng “switchMap đảm bảo transaction cũ không xảy ra” làm lý do thiết kế command writes.

## 9. Bridge sang Signal **một lần** ở ranh giới UI

Khi pipeline đã tạo đúng view model, Angular template có thể đọc kết quả như Signal.

### 9.1. `toSignal`

```ts
import {
  toSignal
} from '@angular/core/rxjs-interop';

const searchVm = toSignal(searchVm$, {
  initialValue: null as SearchVm | null
});
```

`toSignal` tạo subscription vào `searchVm$`, và theo cấu hình mặc định gắn cleanup với injection context sở hữu bridge. Nó **không** tự thêm `debounce`, `switchMap` hoặc retry; đó vẫn là trách nhiệm pipeline trước đó.

### 9.2. Không tạo trong `computed` hoặc getter

```ts
// SAI: gọi ở mỗi lần đọc template.
get result() {
  return toSignal(searchVm$, { initialValue: null });
}

// SAI: dùng computed để tạo RxJS subscription mới.
readonly result = computed(() =>
  toSignal(api.search(criteria()))
);
```

Ngoài nguy cơ subscriptions lặp, `toSignal` cần injection context hoặc `Injector` phù hợp và có những giới hạn khi gọi trong reactive context. Tạo bridge ở **field initializer/constructor** của owner thích hợp.

### 9.3. Không chuyển ngược qua lại vô cớ

```text
FormControl.valueChanges → RxJS operators → toSignal → template
```

là ranh giới có nghĩa.

```text
Signal → toObservable → toSignal → toObservable → ...
```

chỉ để chuyển hình thức không có lợi; còn tăng scheduling, DI/lifecycle và error-handling surfaces. Mỗi bridge nên trả lời câu hỏi: **consumer tiếp theo cần giá trị hiện hành hay event stream?**

### 9.4. `toObservable` không là event recorder

Nếu Signal bị set A → B → C rất nhanh trước stabilization, `toObservable(signal)` có thể chỉ emit C. Đây là hành vi hợp lý cho một search latest-only, nhưng không hợp lý để lưu **mọi** sự kiện bấm nút thanh toán.

Một Signal có thể là nguồn criteria hiện hành cho RxJS; **commands cần bảo toàn từng lần** nên đi vào RxJS event source hoặc action stream ngay từ điểm phát sinh.

## 10. Đoạn mã Angular component tích hợp

Đây là cấu trúc tham khảo của một component standalone có form, route và refresh. Nó thể hiện vị trí tạo các streams **một lần**.

### 10.1. Component và view model

```ts
// courses-search-page.component.ts

import {
  ChangeDetectionStrategy,
  Component,
  inject
} from '@angular/core';
import {
  FormControl,
  ReactiveFormsModule
} from '@angular/forms';
import {
  ActivatedRoute
} from '@angular/router';
import {
  toSignal
} from '@angular/core/rxjs-interop';

import {
  Subject,
  catchError,
  combineLatest,
  debounceTime,
  distinctUntilChanged,
  map,
  merge,
  of,
  shareReplay,
  startWith,
  switchMap,
  withLatestFrom
} from 'rxjs';

import {
  COURSE_SEARCH_API
} from './course-search.api';

import {
  LevelFilter,
  SearchCriteria,
  SearchVm,
  SortMode
} from './course-search.models';

@Component({
  standalone: true,
  selector: 'app-courses-search-page',
  imports: [ReactiveFormsModule],
  changeDetection: ChangeDetectionStrategy.OnPush,

  template: `
    <input
      [formControl]="queryControl"
      aria-label="Tìm khóa học"
    />

    <select
      [formControl]="levelControl"
      aria-label="Trình độ"
    >
      <option value="all">Tất cả</option>
      <option value="basic">Cơ bản</option>
      <option value="advanced">Nâng cao</option>
    </select>

    <select [formControl]="sortControl" aria-label="Sắp xếp">
      <option value="price-asc">Giá tăng dần</option>
      <option value="title-asc">Tên tăng dần</option>
    </select>

    <button type="button" (click)="refresh()">
      Làm mới
    </button>

    @if (vm(); as result) {
      @switch (result.kind) {
        @case ('loading') {
          <p>Đang tải...</p>
        }
        @case ('error') {
          <p role="alert">{{ result.message }}</p>
        }
        @case ('ready') {
          <p>Tìm thấy {{ result.totalCount }} khóa học.</p>
          @for (item of result.items; track item.id) {
            <p>{{ item.title }}</p>
          }
        }
      }
    }
  `
})
export class CoursesSearchPageComponent {
  private readonly route = inject(ActivatedRoute);
  private readonly api = inject(COURSE_SEARCH_API);

  readonly queryControl =
    new FormControl('', { nonNullable: true });

  readonly levelControl =
    new FormControl<LevelFilter>(
      'all',
      { nonNullable: true }
    );

  readonly sortControl =
    new FormControl<SortMode>(
      'price-asc',
      { nonNullable: true }
    );

  private readonly refreshSubject = new Subject<void>();

  private readonly category$ = this.route.paramMap.pipe(
    map(map => map.get('category') ?? 'all'),
    distinctUntilChanged()
  );

  private readonly query$ = this.queryControl.valueChanges.pipe(
    startWith(this.queryControl.value),
    map(value => value.trim().toLowerCase()),
    debounceTime(250),
    distinctUntilChanged()
  );

  private readonly level$ = this.levelControl.valueChanges.pipe(
    startWith(this.levelControl.value),
    distinctUntilChanged()
  );

  private readonly sort$ = this.sortControl.valueChanges.pipe(
    startWith(this.sortControl.value),
    distinctUntilChanged()
  );

  private readonly criteria$ = combineLatest([
    this.category$,
    this.query$,
    this.level$,
    this.sort$
  ]).pipe(
    map(
      ([category, query, level, sort]): SearchCriteria => ({
        category,
        query,
        level,
        sort
      })
    ),
    shareReplay({ bufferSize: 1, refCount: true })
  );

  private readonly intents$ = merge(
    this.criteria$,

    this.refreshSubject.pipe(
      withLatestFrom(this.criteria$),
      map(([, criteria]) => criteria)
    )
  );

  private readonly view$ = this.intents$.pipe(
    switchMap(criteria =>
      this.api.search(criteria).pipe(
        map((page): SearchVm => ({
          kind: 'ready',
          criteria,
          items: page.items,
          totalCount: page.totalCount
        })),

        catchError(() =>
          of<SearchVm>({
            kind: 'error',
            criteria,
            message: 'Không thể tải danh sách khóa học.'
          })
        ),

        startWith({
          kind: 'loading',
          criteria
        } as SearchVm)
      )
    )
  );

  readonly vm = toSignal(this.view$, {
    initialValue: null as SearchVm | null
  });

  refresh(): void {
    this.refreshSubject.next();
  }
}
```

### 10.2. Những điểm chủ đích

1. `queryControl`, `levelControl`, `sortControl` là **nguồn input**.
2. Các Observables là **fields**, không được tạo trong getter/template.
3. `criteria$` ghép route và form values, có shared instance.
4. `refreshSubject` biểu diễn **event**, không nhét refresh vào một Boolean Signal.
5. `switchMap` sở hữu inner requests; chỉ latest result được gửi tới VM subscriber.
6. `toSignal` được tạo **một lần** dưới injection context của component.
7. Template đọc `vm()` như một Signal read model.
8. Component `OnPush` giúp check view có chủ đích nhưng **không thay thế** debounce/cancellation.

### 10.3. Vòng đời component

Khi component bị destroy, subscription do `toSignal` tạo được cleanup theo injector mặc định; việc unsubscribe outer `view$` kéo theo active inner của `switchMap`. Không cần thêm một `subscribe()` trong `ngOnInit` chỉ để copy `view$` sang một writable Signal khác.

Nếu kiến trúc dùng route-scoped service hoặc root service giữ pipeline thay vì component, owner sẽ khác; phải xác định rõ khi nào resources được dispose.

### 10.4. Rủi ro cần lưu ý khi dùng RxJS với reactive forms

- Gọi `setValue` từ code có thể phát `valueChanges` và kích hoạt request, trừ khi dùng `emitEvent:false` theo ý đồ.
- Thay query và level ở hai call liên tiếp có thể tạo **hai criteria emissions**; nếu cần một transition nguyên tử, thiết kế một combined state/command hoặc cập nhật controls với emit policy rõ.
- `debounceTime` chỉ delay query, không delay sort/level. Có thể xuất hiện một request với **level mới nhưng query cũ đang debounce**, sau đó một request khác khi query ổn định. Đây không nhất thiết là bug; nếu UX không muốn, thay đổi chiến lược phối hợp inputs và test theo nghiệp vụ.
- Nếu người dùng đổi tenant/authorization, cancellation và reset dữ liệu riêng tư có thể cần diễn ra **ngay**, không đợi debounce của query; tách security scope khỏi event stream bị trì hoãn.

## 11. Một ví dụ refactor: từ subscriptions thủ công sang pipeline ổn định

### 11.1. Phiên bản dễ lỗi

```ts
search(query: string): void {
  this.api.search({
    category: this.category(),
    query,
    level: this.level(),
    sort: this.sort()
  }).subscribe(page => {
    this.items.set(page.items);
  });
}
```

Nếu người dùng gõ A rồi B, có thể có **hai HTTP subscriptions đồng thời**. Nếu response A đến sau B, callback A ghi đè data B. Ngoài ra còn thiếu error policy, loading, owner teardown.

### 11.2. Refactor theo từng bước

**Bước 1:** Gom tiêu chí vào một read model có typed contract (`SearchCriteria`).

**Bước 2:** Biến input theo thời gian thành Observable ổn định; đừng subscribe trong một getter.

**Bước 3:** Chọn `switchMap` cho tìm kiếm latest-only; đặt `catchError` trong inner.

**Bước 4:** Expose kết quả bằng `AsyncPipe` hoặc `toSignal` một lần.

**Bước 5:** Viết test query A→B, HTTP error, refresh same criteria và owner destroy.

**Bước 6:** So network count, state cuối và subscriptions trước/sau; chỉ xoá code cũ khi behavior parity đạt.

### 11.3. Không refactor bằng cách giấu side effect trong `computed`

```ts
// KHÔNG:
readonly results = computed(() => {
  this.api.search(this.criteria()).subscribe(page =>
    this.items.set(page.items)
  );

  return this.items();
});
```

`computed` là derived value, không phải một event processor. Side effect trong đó có thể xảy ra khi được đọc, không chạy nếu không có consumer, và không tự dọn những subscriptions do nó mở. Với asynchronous work, dùng RxJS hoặc resource/effect có lifecycle và cancellation policy rõ.

## 12. Chọn flattening operator dựa trên nghiệp vụ

| Operator | Khi inner đang chạy mà outer phát tiếp | Phù hợp điển hình | Rủi ro nếu chọn sai |
| --- | --- | --- | --- |
| `switchMap` | Unsubscribe inner trước, subscribe inner mới | Search, preview, latest GET | Có thể bỏ kết quả command ghi cũ |
| `concatMap` | Queue inner mới chờ inner trước hoàn thành | Ghi phải giữ thứ tự | Queue dài nếu producer nhanh/backend chậm |
| `mergeMap` | Cho nhiều inner cùng chạy; có thể giới hạn concurrency | Tác vụ độc lập | Kết quả đến sai thứ tự, race trên shared state |
| `exhaustMap` | Bỏ outer mới khi inner còn active | Submit chống bấm lặp | Bỏ thay đổi mới cần được xử lý |
| `map` | Không flatten Observable bên trong | Biến đổi đồng bộ | Dễ tạo higher-order Observable không được subscribe |

### 12.1. Search/latest-only

```ts
query$.pipe(
  switchMap(query =>
    api.search({ query })
  )
);
```

Nếu A đang tải mà B xuất hiện, Observable phía A bị unsubscribe theo policy latest-only. Không dùng `mergeMap` rồi chỉ `if (query===currentQuery)` để lờ dữ liệu cũ nếu công việc A có thể được hủy sớm; guard có thể vẫn cần, nhưng **không giải phóng resource cũ**.

### 12.2. Lưu nhiều phiên bản phải theo thứ tự

```ts
saveCommands$.pipe(
  concatMap(command =>
    api.save(command).pipe(
      map(result => ({
        kind: 'success' as const,
        result
      })),
      catchError(error =>
        of({
          kind: 'failure' as const,
          command,
          error
        })
      )
    )
  )
);
```

`concatMap` giữ các inner subscriptions tuần tự. Đây chỉ là **client-side queue**; không tạo durable delivery, exactly-once semantics hay transaction an toàn khi browser crash. Nếu lưu ảnh hưởng dữ liệu quan trọng, backend cần idempotency key/versioning policy.

### 12.3. Công việc độc lập song song

```ts
uploadCommands$.pipe(
  mergeMap(
    command => api.upload(command),
    3 // Giới hạn tối đa 3 uploads đồng thời.
  )
);
```

Phù hợp nếu uploads độc lập. Nếu sau đó tổng hợp kết quả vào **một object state** chung, cần khóa theo ID và tránh “response đến sau” ghi đè nhầm kết quả job khác.

### 12.4. Chống submit lặp

```ts
submitClicks$.pipe(
  exhaustMap(() => api.submit(currentPayload()))
);
```

Trong lúc submit trước còn active, clicks mới bị bỏ. Chỉ dùng nếu business thực sự muốn **bỏ** những lần nhấn mới. Với autosave thì điều này có thể làm mất chỉnh sửa, nên không chọn `exhaustMap` chỉ vì muốn “đỡ nhiều requests”.

## 13. Debounce, throttle, audit và sample không tương đương

Với các events đến tại các mốc nhanh:

```text
0 ms   40 ms  80 ms  120 ms            500 ms
 A       B      C       D                E
```

### 13.1. `debounceTime(100)`

Chỉ phát sau khi không có event mới trong 100 ms. Trong ví dụ lý tưởng, D có thể phát quanh 220 ms và E quanh 600 ms (tùy scheduler và completion). Dùng khi người dùng **gõ text**, muốn chờ input tạm ổn định.

### 13.2. `throttleTime(100)`

Theo cấu hình mặc định thường ưu tiên event đầu cửa sổ (leading). Nó có thể phát A, sau đó event đủ cách xa khoảng throttle. Không coi kết quả luôn giống debounce.

Các options leading/trailing thay đổi semantics; cần test chính xác phiên bản/cấu hình đang dùng nếu việc bỏ events ảnh hưởng nghiệp vụ.

### 13.3. `auditTime(100)`

Trong mỗi cửa sổ phát sinh từ event, giữ event **mới nhất** và phát ở cuối cửa sổ. Hữu ích để giới hạn cập nhật render/dữ liệu continuous thay vì chạy mỗi event.

### 13.4. `sampleTime(100)`

Lấy **giá trị mới nhất tính đến các nhịp lấy mẫu** của scheduler, không phải “100 ms tính từ mỗi event”. Khác với auditTime cả ở thời điểm phát và cửa sổ.

### 13.5. Vì sao vẫn cần RxJS?

Có thể dùng `setTimeout` thủ công trong một Angular effect, nhưng lúc đó bạn phải tự giải quyết:

- Hủy timer cũ.
- Trình tự event nhanh.
- Các cửa sổ time và scheduler.
- Owner destroy.
- Error/complete semantics khi kết hợp async requests.
- Virtual-time testing.

RxJS đã có operators diễn tả trực tiếp chính sách thời gian và có `TestScheduler` để kiểm chứng. Với một thao tác rất đơn giản, effect/timer có cleanup cũng có thể hợp lệ, nhưng không nên viết lại một bộ flattening/time operators phức tạp bằng mutable flags khi RxJS đã phù hợp.

## 14. Thời gian và hủy theo ba cấp vòng đời

Một ứng dụng có thể cần **ba thời điểm kết thúc** khác nhau.

### 14.1. Hủy từng task (request scope)

`switchMap` hủy inner request cũ khi criteria mới đến. Nếu dùng Angular `effect(onCleanup)` theo Signal ID, callback cleanup của lần chạy trước hủy resource của ID cũ.

### 14.2. Hủy theo component/route (UI owner)

`AsyncPipe` và `toSignal` theo injection context gắn subscription với view/owner. Với một manual RxJS subscription, dùng `takeUntilDestroyed(destroyRef)` hoặc explicit teardown.

### 14.3. Hủy theo phiên đăng nhập/tenant (security scope)

Một root-level cache hoặc live connection có thể tiếp tục tồn tại sau component destroy. Đổi user hoặc tenant cần chính sách **clear/reset/invalidate** riêng; không trông chờ UI destroy tự dọn tài nguyên root.

### 14.4. Bảng owner

| Tài nguyên | Owner thích hợp | Điểm dọn |
| --- | --- | --- |
| Search GET mới nhất | `switchMap` inner trong search stream | Criteria/refresh mới, outer unsubscribe |
| Template search stream | `toSignal` hoặc `AsyncPipe` trong page | Page/component view destroy |
| Một WebSocket dùng cho toàn feature | Feature service/route injector | Feature/session teardown theo thiết kế |
| Root auth state | Root Store/service | Logout/reset hoặc application destroy |
| Pointer-drag listeners cho một gesture | Inner Observable của drag session | Pointerup/cancel hoặc owner destroy |
| Autosave form một màn hình | Form component/facade | Destroy, với policy flush/cancel rõ |
| NgRx Effect cho feature | Effects provider/injector | Injector lifecycle; inner operator cleanup |

Đừng chỉ nhìn `providedIn:'root'` rồi mặc định service tự đóng khi navigation. Ownership của producer shared và consumer subscription phải được tách rõ.

## 15. `takeUntilDestroyed` và `effect(onCleanup)` không thay thế nhau

### 15.1. Subscription cố định theo owner

```ts
import {
  DestroyRef,
  inject
} from '@angular/core';

import {
  takeUntilDestroyed
} from '@angular/core/rxjs-interop';

const destroyRef = inject(DestroyRef);

stream$.pipe(
  takeUntilDestroyed(destroyRef)
).subscribe(value => {
  imperativeAdapter.apply(value);
});
```

Đoạn này minh họa code trong **injection context** có `stream$` và `imperativeAdapter` hợp lệ. Nó phù hợp khi subscription **sống suốt owner** và phải ngừng khi owner bị destroy.

### 15.2. Sai: mở nguồn mới trong mỗi lần effect chạy nhưng chỉ dọn ở owner destroy

```ts
// SAI khi selectedId thay:
effect(() => {
  api.watchCourse(selectedId())
    .pipe(takeUntilDestroyed(destroyRef))
    .subscribe();
});
```

Mỗi lần effect rerun có thể tạo một subscription mới, và tất cả được dọn **chỉ khi owner destroy**, không khi selectedId đổi.

### 15.3. Đúng: `onCleanup` cho resource của lần effect chạy

```ts
effect((onCleanup) => {
  const id = selectedId();

  if (id === null) return;

  const sub = api.watchCourse(id).subscribe(value => {
    // Tùy nghiệp vụ còn cần guard request ID/generation.
    currentCourse.set(value);
  });

  onCleanup(() => {
    sub.unsubscribe();
  });
});
```

Angular gọi cleanup trước lần effect rerun tiếp theo và khi effect bị destroy. Tuy nhiên, nếu **chỉ cần latest Observable và time operators phức tạp**, tạo một `toObservable(selectedId) → switchMap(...) → toSignal(...)` có thể rõ hơn việc tự subscribe trong effect.

### 15.4. `finalize` là vòng đời RxJS subscription

```ts
source$.pipe(
  finalize(() => diagnostics.recordClosed())
);
```

`finalize` chạy khi Observable complete, error **hoặc unsubscribe**. Đừng ghi `status='success'` vô điều kiện trong finalize; request bị hủy cũng khiến finalize chạy.

### 15.5. Hủy request không đồng nghĩa clear stale UI data

Sau khi A bị unsubscribe, UI có thể vẫn đang hiển thị response A đã đến **trước đó**. Cần quyết định:

- Hiển thị **loading và ẩn old data**.
- Hiển thị **stale data có nhãn đang làm mới**.
- Hiển thị skeleton.
- Giữ cache theo query và đánh dấu validity.

Pipeline ở mục 8 trả `kind:'loading'` để template không render data cũ dưới tiêu chí mới. Trong ứng dụng thật, có thể chọn stale-while-revalidate nhưng phải dùng **request identity và cache key** rõ.

## 16. Kết hợp nhiều nguồn: chọn đúng operator, không chỉ tên giống nhau

### 16.1. `combineLatest`: mỗi input hiện hành đều quan trọng

```ts
const criteria$ = combineLatest([
  category$,
  query$,
  level$,
  sort$
]).pipe(
  map(([category, query, level, sort]) => ({
    category, query, level, sort
  }))
);
```

Sau lần emit đầu của mọi nguồn, mỗi thay đổi ở bất kỳ nguồn nào cũng tạo criteria mới.

### 16.2. `withLatestFrom`: một event chính, các nguồn phụ cung cấp context

```ts
const refreshCriteria$ = refreshClicks$.pipe(
  withLatestFrom(criteria$),
  map(([, criteria]) => criteria)
);
```

Chỉ **refresh click** kích hoạt emission; criteria chỉ cung cấp latest snapshot. Lưu ý withLatestFrom chưa phát nếu criteria chưa từng emit — cần xác định initial state và thời điểm subscribe.

### 16.3. `merge`: nhiều event streams độc lập

```ts
const intents$ = merge(
  criteriaChanges$,
  refreshCommands$
);
```

Nếu cả hai streams có cùng data type `SearchCriteria`, `merge` là một cách hợp lý để mỗi intent tạo search. Không dùng merge nếu cần đợi **cả hai events** cùng xảy ra; dùng operator theo semantics khác.

### 16.4. `zip`: ghép theo từng vị trí emission

`zip(a$, b$)` chờ emission thứ nhất của a và b để tạo cặp, rồi thứ hai, v.v. Nó **không** thay `combineLatest` cho bộ lọc UI, vì người dùng đổi query nhưng level không phát nữa có thể khiến zip chờ sai.

### 16.5. `forkJoin`: chờ mọi source hoàn tất

`forkJoin` phù hợp cho **một nhóm finite tasks** cần cùng kết quả cuối khi tất cả complete. Không dùng nó với router/valueChanges/WebSocket vô hạn vì chúng có thể không complete, khiến kết quả không bao giờ phát.

### 16.6. `race`: lấy nguồn thắng đầu

`race` chọn nguồn phát đầu tiên theo behavior RxJS, không phải yêu cầu latest-only khi query mới tới. Đừng thay `switchMap` bằng `race` chỉ vì cả hai có “hủy”.

### 16.7. Thời điểm subscribe và multicast

Hai subscribers vào cùng `criteria$` nếu nó là **cold chain** có thể khiến mỗi subscriber tạo subscriptions riêng lên `FormControl.valueChanges`/`paramMap`. Điều đó không nhất thiết tạo HTTP trùng nếu HTTP nằm sau phần khác, nhưng có thể tăng computation hoặc side effects của nguồn.

`shareReplay({bufferSize:1,refCount:true})` trên một **instance ổn định** có thể chia sẻ current criteria cho các nhánh. Đừng đặt `shareReplay` trong getter trả Observable mới mỗi lần đọc; khi đó cache cũng mới mỗi lần.


## 17. Trường hợp nên giữ RxJS: phiên kéo-thả có thời điểm bắt đầu/kết thúc

Kéo-thả không chỉ là vị trí con trỏ hiện hành. Nó là một **phiên sự kiện**:

1. Người dùng nhấn pointerdown tại một tọa độ.
2. Trong phiên đang kéo, pointermove liên tục cập nhật khoảng dịch chuyển.
3. Pointerup/pointercancel kết thúc **phiên**.
4. Nếu component bị destroy giữa phiên, mọi listeners phải được dọn.

### 17.1. Mẫu stream phiên kéo

```ts
// drag-handle.component.ts

import {
  AfterViewInit,
  Component,
  DestroyRef,
  ElementRef,
  ViewChild,
  inject,
  signal
} from '@angular/core';

import {
  fromEvent,
  map,
  merge,
  switchMap,
  takeUntil
} from 'rxjs';

import {
  takeUntilDestroyed
} from '@angular/core/rxjs-interop';

@Component({
  standalone: true,
  selector: 'app-drag-handle',
  template: `
    <div #handle class="handle">
      Kéo đối tượng
    </div>
    <p>dx={{ deltaX() }}, dy={{ deltaY() }}</p>
  `
})
export class DragHandleComponent implements AfterViewInit {
  @ViewChild('handle', { static: true })
  private handle!: ElementRef<HTMLElement>;

  private readonly destroyRef = inject(DestroyRef);

  readonly deltaX = signal(0);
  readonly deltaY = signal(0);

  ngAfterViewInit(): void {
    const down$ = fromEvent<PointerEvent>(
      this.handle.nativeElement,
      'pointerdown'
    );

    const move$ = fromEvent<PointerEvent>(
      window,
      'pointermove'
    );

    const stop$ = merge(
      fromEvent<PointerEvent>(window, 'pointerup'),
      fromEvent<PointerEvent>(window, 'pointercancel')
    );

    down$.pipe(
      switchMap(start =>
        move$.pipe(
          map(move => ({
            dx: move.clientX - start.clientX,
            dy: move.clientY - start.clientY
          })),
          takeUntil(stop$)
        )
      ),
      takeUntilDestroyed(this.destroyRef)
    ).subscribe(({ dx, dy }) => {
      this.deltaX.set(dx);
      this.deltaY.set(dy);
    });
  }
}
```

### 17.2. Chỉ dùng Signal cho tọa độ hiện hành là chưa đủ

`deltaX` và `deltaY` là **state snapshot** thích hợp với Signals. Nhưng `pointerdown`, `pointermove`, `pointerup` là **sự kiện có quan hệ theo một session**, cần mở/đóng inner stream theo thời gian. RxJS diễn tả trực tiếp bằng `switchMap` và `takeUntil`.

### 17.3. Chú ý production

Mẫu đơn giản này chưa xử lý `pointer capture`, accessibility qua bàn phím, viewport scroll, element transforms hoặc `window.blur`. Với tương tác thực, cân nhắc Angular CDK DragDrop thay vì tự viết gesture nếu nó phù hợp. Nếu tự viết, phải định nghĩa behavior khi mất pointerup hoặc khi component disable giữa phiên.

Đây cũng là lý do không nên viết một `effect` có nhiều `addEventListener`/`removeEventListener` tùy hứng mà không có bài test session cleanup.

## 18. Trường hợp nên giữ RxJS: autosave và command queue

Từ “autosave” có thể chỉ hai nghiệp vụ **khác nhau**.

### 18.1. Autosave chỉ cần phiên bản mới nhất

Nếu bản nháp là tài liệu có thể gửi lại toàn bộ và các versions trung gian **không cần lưu**, ta có thể giảm request rate:

```ts
const draftSnapshots$ = form.valueChanges.pipe(
  auditTime(500),
  map(value => ({
    ...value
  }))
);
```

Nhưng sau `auditTime(500)`, những snapshots trung gian có thể **không được phát**. Đây là policy cố ý, không phải một hàng đợi bảo toàn mọi event.

Để gửi latest snapshot, có thể dùng `switchMap` **chỉ khi API lưu hỗ trợ hủy/đè đúng và nghiệp vụ chấp nhận bỏ result cũ**. Với ghi dữ liệu quan trọng, unsubscribe không đảm bảo server chưa commit, nên cần **version hoặc idempotency policy**.

### 18.2. Mỗi Save command phải xử lý theo thứ tự

Khi user bấm “Lưu phiên bản” và mỗi command cần được xác nhận, giữ một stream `SaveCommand`:

```ts
interface SaveCommand {
  readonly draftId: string;
  readonly version: number;
  readonly content: string;
}

type SaveOutcome =
  | {
      readonly kind: 'saved';
      readonly draftId: string;
      readonly version: number;
    }
  | {
      readonly kind: 'failed';
      readonly draftId: string;
      readonly version: number;
      readonly message: string;
    };

const outcomes$ = saveCommands$.pipe(
  concatMap(command =>
    api.save(command).pipe(
      map((): SaveOutcome => ({
        kind: 'saved',
        draftId: command.draftId,
        version: command.version
      })),

      catchError(() =>
        of<SaveOutcome>({
          kind: 'failed',
          draftId: command.draftId,
          version: command.version,
          message: 'Không lưu được phiên bản.'
        })
      )
    )
  )
);
```

**Ngữ nghĩa:** command 2 chỉ bắt đầu khi inner của command 1 hoàn tất. Inner `catchError` bảo đảm một lỗi được chuyển thành outcome, không làm outer queue chết sau một failure.

### 18.3. Queue trong browser không phải giao dịch bền vững

Ngay cả với `concatMap`, khi tab bị đóng hoặc owner unsubscribe, các commands chưa xử lý có thể mất. Nếu không thể mất thao tác lưu, cần cơ chế **server acknowledgements, durable queue, idempotency keys, version checks và recovery**. Không tuyên bố RxJS tự cấp exactly-once delivery.

### 18.4. Không dùng `exhaustMap` cho mọi autosave

`exhaustMap` sẽ bỏ các commands đến khi inner trước chưa kết thúc. Nếu người dùng chỉnh sửa trong lúc save đang chạy và version mới bị bỏ, dữ liệu có thể lỗi thời. Nó chỉ hợp lý khi nghiệp vụ **thật sự muốn bỏ lệnh mới** trong giai đoạn bận.

### 18.5. Một ví dụ lỗi A → B → A

Giả sử request lưu bản nháp phiên bản A1 đang chạy; user sửa B2 rồi quay lại nội dung giống A3. Một guard chỉ so string content có thể coi response A1 là hợp lệ dù nó thuộc **version 1**, không phải version 3.

Khi server hỗ trợ version/ETag/compare-and-swap, sử dụng chính **version identity** trong command và response. Đây là trách nhiệm nhất quán dữ liệu, không chỉ là hủy Observable.

## 19. Trường hợp nên giữ RxJS: nguồn realtime và shared subscriptions

Một nguồn WebSocket hoặc streaming notifications phát events liên tục. State hiện hành có thể biểu diễn bằng Signal, nhưng **transport và session lifecycle** vẫn là một stream.

### 19.1. Facade có một Observable ổn định

```ts
import {
  Injectable,
  InjectionToken,
  inject
} from '@angular/core';

import {
  Observable,
  shareReplay
} from 'rxjs';

interface PriceEvent {
  readonly courseId: string;
  readonly amountVnd: number;
}

interface PriceTransport {
  readonly events$: Observable<PriceEvent>;
}

export const PRICE_TRANSPORT =
  new InjectionToken<PriceTransport>('Price Transport');

@Injectable()
export class CoursePriceFacade {
  private readonly transport = inject(PRICE_TRANSPORT);

  readonly priceEvents$ = this.transport.events$.pipe(
    shareReplay({
      bufferSize: 1,
      refCount: true
    })
  );
}
```

Với code thực, cung cấp implementation cho `PRICE_TRANSPORT` trong DI và quyết định facade nằm ở component/feature/root scope. Đoạn trên minh họa ownership, không phải một WebSocket endpoint thật.

### 19.2. Shared source khác shared state

- `priceEvents$` là một **chuỗi biến động giá**.
- Một `scan` có thể tạo trạng thái mới nhất theo `courseId`.
- `toSignal` có thể expose map giá hiện hành cho template.
- `shareReplay` chia sẻ upstream trong cùng một facade instance cho nhiều downstream subscribers nếu có lý do.

`shareReplay` không phải cache theo khóa/course/user với TTL tự động, không bảo đảm kết nối đóng tức thì trong mọi cấu hình và không giải quyết isolation giữa tenants. Với dữ liệu riêng tư, owner và logout reset phải rõ.

### 19.3. Không tạo `shareReplay` trong getter

```ts
// SAI: mỗi lần getter đọc lại có cache riêng.
get prices$() {
  return this.transport.events$.pipe(
    shareReplay({ bufferSize: 1, refCount: true })
  );
}
```

Mỗi lần tạo một Observable instance mới sẽ phá ý tưởng chia sẻ upstream. Khai báo **readonly field ổn định** theo owner, không thiết lập pipelines trong render path.

### 19.4. Đừng ép mọi realtime event thành một Signal duy nhất

Nếu chỉ cần “giá mới nhất của C101”, Signal chứa giá hiện hành là phù hợp. Nếu cần **ghi lại từng price change để audit**, không dùng Signal snapshot rồi suy rằng mọi giá trung gian vẫn còn. Dùng event stream và storage có retention đúng.

## 20. NgRx Effects giữ RxJS ở đường điều phối actions

NgRx Store có thể dùng selectors và `Store.selectSignal` cho UI, nhưng **NgRx Effects** vẫn có vai trò quan trọng đối với bất đồng bộ và concurrency.

### 20.1. Feature actions

```ts
// courses.actions.ts

import {
  createActionGroup,
  props
} from '@ngrx/store';

import {
  SearchCriteria,
  SearchPage
} from './course-search.models';

export const CoursesActions = createActionGroup({
  source: 'Courses Search',

  events: {
    'Search Requested':
      props<{ criteria: SearchCriteria }>(),

    'Search Succeeded':
      props<{
        criteria: SearchCriteria;
        page: SearchPage;
      }>(),

    'Search Failed':
      props<{
        criteria: SearchCriteria;
        message: string;
      }>()
  }
});
```

### 20.2. Effect dùng `switchMap`

```ts
// courses.effects.ts

import {
  Injectable,
  inject
} from '@angular/core';

import {
  Actions,
  createEffect,
  ofType
} from '@ngrx/effects';

import {
  catchError,
  map,
  of,
  switchMap
} from 'rxjs';

import {
  CoursesActions
} from './courses.actions';

import {
  COURSE_SEARCH_API
} from './course-search.api';

@Injectable()
export class CoursesEffects {
  private readonly actions$ = inject(Actions);
  private readonly api = inject(COURSE_SEARCH_API);

  readonly search$ = createEffect(() =>
    this.actions$.pipe(
      ofType(CoursesActions.searchRequested),

      switchMap(({ criteria }) =>
        this.api.search(criteria).pipe(
          map(page =>
            CoursesActions.searchSucceeded({
              criteria,
              page
            })
          ),

          catchError(() =>
            of(
              CoursesActions.searchFailed({
                criteria,
                message: 'Không tải được khóa học.'
              })
            )
          )
        )
      )
    )
  );
}
```

### 20.3. Chúng ta giữ gì và chuyển gì?

**Giữ RxJS trong Effect:** Actions stream, `ofType`, `switchMap`, HTTP cancellation/error policy.

**Có thể chuyển read side sang Signals:** Component đọc `store.selectSignal(selectCoursesPageVm)` và template render `vm()`; selector vẫn thuần.

**Không đưa HTTP vào selector/projector:** Projector được gọi khi state cần projection, không phải nơi thực hiện side effect hoặc tạo resource.

**Không dùng NgRx Effect để làm mọi derived value:** Nếu số lượng item đang chọn có thể tính thuần từ normalized state, dùng selector hoặc `computed` thay vì dispatch action chỉ để lưu một số thứ có thể dẫn xuất.

### 20.4. Guard state trong một số trường hợp phức tạp

`switchMap` bảo đảm inner Observable cũ không còn phát downstream sau unsubscribe. Tuy nhiên nếu một kết quả được phát qua một đường **khác** (SDK Promise, callback ngoài Observable, service global), cần request generation/correlation ID trước khi reducer chấp nhận dữ liệu.

Với nhiều nguồn actions (pagination, refresh, upload), hãy quyết định mỗi effect chịu ownership của những requests nào. Không dùng một `switchMap` duy nhất cho các công việc độc lập nếu nó sẽ hủy nhầm tác vụ hợp lệ.

## 21. Kế hoạch di trú theo lát cắt, không thay hàng loạt

Migration nên là một quy trình **kiểm chứng được** và có khả năng rollback theo từng feature.

### 21.1. Giai đoạn 0 — Characterization

Trước khi sửa:

- Chụp contract hành vi của màn hình theo query, route, refresh, lỗi HTTP, hủy request.
- Kiểm tra path tạo subscription, nơi cleanup, owner/component scope.
- Ghi các bài test hiện có cho event ordering và state end.
- Đo baseline network request count và user-facing latency trên thiết bị mục tiêu.
- Xác định trường hợp có thể mất event trung gian và trường hợp không được mất.

Mục tiêu là **biết mình đang bảo toàn cái gì**, không phải tạo thêm hàng đống tests không liên quan.

### 21.2. Giai đoạn 1 — Tách commands khỏi read model

Ví dụ:

```text
Trước:
Component.subscribe → mutate fields → dispatch → template getters

Sau:
Events / Commands → RxJS orchestration → State/VM
                                      └──────→ Signal/UI read model
```

Một input command có owner; một view model có contract riêng. Không cho template gọi `subscribe()`/`dispatch()` để “đảm bảo dữ liệu đã tải”.

### 21.3. Giai đoạn 2 — Đổi phép tính thuần sang Signal/selector

Chuyển những nơi chỉ cần derived value:

```ts
readonly selectedCount = computed(() =>
  this.selectedIds().length
);

readonly canSubmit = computed(() =>
  this.selectedCount() > 0 &&
  !this.isSaving()
);
```

Không cần RxJS cho phép cộng, so sánh Boolean hoặc lọc một danh sách nhỏ nếu dependencies là Signals và ngữ nghĩa là snapshot hiện hành.

### 21.4. Giai đoạn 3 — Giữ RxJS orchestration, bridge ở biên

Thay template dùng nhiều `AsyncPipe` hoặc manual subscriptions bằng **một** VM bridge nếu phù hợp:

```ts
readonly vm = toSignal(this.vm$, {
  initialValue: initialVm
});
```

`initialVm` phải hợp với contract type và state ban đầu; tránh tự cho một ready VM giả khi chưa có dữ liệu. Không tạo `toSignal` mỗi lần render.

### 21.5. Giai đoạn 4 — Test parity và vận hành song song có kiểm soát

- So kết quả A→B khi A trả muộn.
- So HTTP 503 rồi query C vẫn chạy.
- So bấm Refresh cùng criteria.
- So owner destroy khi GET đang active.
- So số subscriptions trên hot streams.
- Nếu dùng feature flag để triển khai dần, tránh cả hai implementations đồng thời subscribe cùng HTTP/Socket rồi nhân traffic.
- Chỉ giữ một **single source of truth** cho dữ liệu ghi; không song song giữ hai writable caches mà không có đồng bộ rõ.

### 21.6. Giai đoạn 5 — Dọn adapters cũ

Khi migrations pass:

- Xóa Subjects/BehaviorSubjects chỉ dùng để sao chép state của một Signal.
- Xóa bridge ngược vô ích.
- Thu gọn manual subscriptions và side-effect code trong getters.
- Giữ RxJS operators nơi chúng vẫn diễn tả semantics.
- Cập nhật thiết kế error/cancellation/ownership.
- Ghi quyết định tại ranh giới feature để người sau không “đổi hết RxJS” thêm lần nữa.

### 21.7. Kế hoạch rollback

Mỗi feature có thể có một switch/toggle rollout ở layer phù hợp, nhưng không tự vận hành **hai pipelines có side effect** cùng lúc để đối chiếu production: có thể tạo hai writes, hai analytics events hoặc hai sockets.

Đối chiếu bằng fixture/staging/test doubles trước; ở production, chỉ bật một đường thực thi có quyền tạo external side effect. Ghi lại điều kiện rollback theo correctness, request volume và user latency.

## 22. Test virtual time cho semantics hủy request

Một selector/computed test có thể dùng dữ liệu đồng bộ. Nhưng **khi nào một stream emit, bị hủy hoặc complete** cần phép thử có thời gian điều khiển được.

RxJS `TestScheduler` cung cấp virtual time, giúp kiểm tra `switchMap` mà không đợi wall-clock timers.

### 22.1. Marble test: chỉ request B emit

```ts
// search-switch.spec.ts

import {
  TestScheduler
} from 'rxjs/testing';

import {
  switchMap
} from 'rxjs';

describe('search latest-only', () => {
  it('B đến trước khi A phát nên A bị hủy', () => {
    const scheduler = new TestScheduler(
      (actual, expected) => {
        expect(actual).toEqual(expected);
      }
    );

    scheduler.run(({
      hot,
      cold,
      expectObservable,
      expectSubscriptions
    }) => {
      const intents$ = hot(
        'a---b------|',
        { a: 'A', b: 'B' }
      );

      const requestA$ = cold(
        '-----x|',
        { x: 'A' }
      );

      const requestB$ = cold(
        '-----x|',
        { x: 'B' }
      );

      const results$ = intents$.pipe(
        switchMap(query =>
          query === 'A'
            ? requestA$
            : requestB$
        )
      );

      expectObservable(results$).toBe(
        '---------b-|',
        { b: 'B' }
      );

      // A subscribe ở frame 0, bị B hủy ở frame 4.
      expectSubscriptions(
        requestA$.subscriptions
      ).toBe('^---!');

      // B subscribe ở frame 4 và complete ở frame 10.
      expectSubscriptions(
        requestB$.subscriptions
      ).toBe('----^-----!');
    });
  });
});
```

### 22.2. Giải thích timeline

```text
frame 0      frame 4   frame 5    frame 9  frame 10
  A ----------- B ------ X(A) ------- X(B) ---- B hoàn tất
  │             │
  │             └── switchMap hủy A trước X(A)
  └── A sẽ phát tại frame 5 nếu không bị hủy

Kết quả thực: chỉ B ở frame 9.
```

Khái niệm “frame” là virtual scheduler frame, không tự là mili-giây thực. `TestScheduler.run` cung cấp helper để diễn đạt marble tương đối, điều khiển cold/hot subscriptions.

### 22.3. Tại sao cần assert subscriptions?

Nếu chỉ assert output B, implementation có thể vẫn giữ A chạy bên ngoài rồi lọc bằng một check ID sau khi A trả. UI đúng nhưng resource A vẫn sống. `expectSubscriptions` chứng minh **unsubscribe của inner A** xảy ra khi B bắt đầu.

### 22.4. Test `concatMap` bảo toàn thứ tự

```ts
import { concatMap } from 'rxjs';

it('concatMap đợi command A xong mới chạy B', () => {
  const scheduler = new TestScheduler(
    (actual, expected) => {
      expect(actual).toEqual(expected);
    }
  );

  scheduler.run(({
    hot,
    cold,
    expectObservable
  }) => {
    const commands$ = hot(
      'a-b------|',
      { a: 'A', b: 'B' }
    );

    const outcomes$ = commands$.pipe(
      concatMap(command =>
        cold('---x|', { x: command })
      )
    );

    expectObservable(outcomes$).toBe(
      '---a---b-|',
      { a: 'A', b: 'B' }
    );
  });
});
```

A inner phát ở frame 3, complete frame 4. B command đến frame 2 nhưng đợi A xong, bắt đầu ở frame 4 và phát tại frame 7. Không có “bỏ B” như `exhaustMap`. Đây là ví dụ phù hợp với command queue khi mỗi job phải được giữ.

### 22.5. Không lẫn virtual time với Angular change detection

`TestScheduler` kiểm tra RxJS emissions/subscriptions theo virtual frames. Nó **không tự render Angular template** hoặc chạy toàn bộ lifecycle `toSignal`/Signals của TestBed. Với mục tiêu đó, thêm TestBed tests riêng theo phiên bản Angular đang dùng.

## 23. Test HTTP thực thi cancellation của client

Một marble test chứng minh operator semantics. Test `HttpTestingController` chứng minh pipeline thực sự unsubscribe Angular HTTP request A khi B đến.

### 23.1. Adapter HTTP cho port

```ts
// http-course-search.api.ts

import {
  Injectable,
  inject
} from '@angular/core';

import { HttpClient } from '@angular/common/http';

import {
  CourseSearchApi
} from './course-search.api';

import {
  SearchCriteria,
  SearchPage
} from './course-search.models';

@Injectable()
export class HttpCourseSearchApi implements CourseSearchApi {
  private readonly http = inject(HttpClient);

  search(criteria: SearchCriteria) {
    return this.http.get<SearchPage>(
      '/api/courses',
      {
        params: {
          category: criteria.category,
          query: criteria.query,
          level: criteria.level,
          sort: criteria.sort
        }
      }
    );
  }
}
```

`'/api/courses'` chỉ là **URL trong ví dụ testing**. Không có yêu cầu user phải triển khai backend đó. Phần test chạy bằng HttpTestingController, không gửi request thật ra mạng.

### 23.2. Một facade có intent stream ổn định

```ts
// search-engine.ts

import {
  Injectable,
  inject
} from '@angular/core';

import {
  Subject,
  catchError,
  map,
  of,
  startWith,
  switchMap
} from 'rxjs';

import {
  COURSE_SEARCH_API
} from './course-search.api';

import {
  SearchCriteria,
  SearchVm
} from './course-search.models';

@Injectable()
export class SearchEngine {
  private readonly api = inject(COURSE_SEARCH_API);
  private readonly intents = new Subject<SearchCriteria>();

  readonly vm$ = this.intents.pipe(
    switchMap(criteria =>
      this.api.search(criteria).pipe(
        map((page): SearchVm => ({
          kind: 'ready',
          criteria,
          items: page.items,
          totalCount: page.totalCount
        })),

        catchError(() =>
          of<SearchVm>({
            kind: 'error',
            criteria,
            message: 'Không tải được khóa học.'
          })
        ),

        startWith({
          kind: 'loading',
          criteria
        } as SearchVm)
      )
    )
  );

  search(criteria: SearchCriteria): void {
    this.intents.next(criteria);
  }
}
```

Đây là **test facade đơn giản**, không thay thế component route/forms ở mục 10. Nó cách ly đúng điều cần thử: mỗi search intent có loading, inner HTTP và cancellation.

### 23.3. Test A bị hủy khi B đến

```ts
// search-engine.spec.ts

import {
  TestBed
} from '@angular/core/testing';

import {
  provideHttpClient
} from '@angular/common/http';

import {
  HttpTestingController,
  provideHttpClientTesting
} from '@angular/common/http/testing';

import {
  COURSE_SEARCH_API
} from './course-search.api';

import {
  HttpCourseSearchApi
} from './http-course-search.api';

import {
  SearchEngine
} from './search-engine';

import {
  SearchCriteria,
  SearchVm
} from './course-search.models';

describe('SearchEngine HTTP cancellation', () => {
  let engine: SearchEngine;
  let httpMock: HttpTestingController;

  beforeEach(() => {
    TestBed.configureTestingModule({
      providers: [
        provideHttpClient(),
        provideHttpClientTesting(),
        SearchEngine,
        {
          provide: COURSE_SEARCH_API,
          useClass: HttpCourseSearchApi
        }
      ]
    });

    engine = TestBed.inject(SearchEngine);
    httpMock = TestBed.inject(HttpTestingController);
  });

  afterEach(() => {
    httpMock.verify();
  });

  const criteriaA: SearchCriteria = {
    category: 'frontend',
    query: 'angular',
    level: 'all',
    sort: 'price-asc'
  };

  const criteriaB: SearchCriteria = {
    ...criteriaA,
    query: 'rxjs'
  };

  it('hủy A, chỉ nhận ready B', () => {
    const values: SearchVm[] = [];
    const sub = engine.vm$.subscribe(value => {
      values.push(value);
    });

    engine.search(criteriaA);

    const reqA = httpMock.expectOne(req =>
      req.url === '/api/courses' &&
      req.params.get('query') === 'angular'
    );

    engine.search(criteriaB);

    expect(reqA.cancelled).toBeTrue();

    const reqB = httpMock.expectOne(req =>
      req.url === '/api/courses' &&
      req.params.get('query') === 'rxjs'
    );

    reqB.flush({
      items: [{
        id: 'C202',
        title: 'RxJS Operators',
        level: 'advanced',
        priceVnd: 180_000
      }],
      totalCount: 1
    });

    expect(values.map(x => x.kind)).toEqual([
      'loading',
      'loading',
      'ready'
    ]);

    const last = values[values.length - 1];

    expect(last.kind).toBe('ready');

    if (last.kind === 'ready') {
      expect(last.criteria.query).toBe('rxjs');
      expect(last.items.map(item => item.id))
        .toEqual(['C202']);
    }

    sub.unsubscribe();
  });
});
```

### 23.4. Khi A error, B vẫn có thể tìm tiếp

```ts
it('inner HTTP error không giết outer intents', () => {
  const kinds: string[] = [];
  const sub = engine.vm$.subscribe(vm => {
    kinds.push(vm.kind);
  });

  engine.search(criteriaA);

  const reqA = httpMock.expectOne(req =>
    req.params.get('query') === 'angular'
  );

  reqA.flush(
    { message: 'Service unavailable' },
    { status: 503, statusText: 'Service Unavailable' }
  );

  engine.search(criteriaB);

  const reqB = httpMock.expectOne(req =>
    req.params.get('query') === 'rxjs'
  );

  reqB.flush({ items: [], totalCount: 0 });

  expect(kinds).toEqual([
    'loading',
    'error',
    'loading',
    'ready'
  ]);

  sub.unsubscribe();
});
```

### 23.5. Phạm vi chứng minh

- `reqA.cancelled` chứng minh cancellation **ở HttpClient testing layer** khi request bị unsubscribe.
- Không chứng minh backend đã rollback.
- Không chứng minh route/form view đã render xong; việc đó cần component test.
- Không chứng minh mọi nguồn API adapter khác đều cancel transport; một SDK Promise có thể phớt lờ unsubscribe.
- `httpMock.verify()` kiểm tra requests còn outstanding theo testing controller; test phải kiểm số lượng GET và params đúng phạm vi.

## 24. Kiểm thử bridge Signal và lifecycle của owner

### 24.1. `toObservable` phát state mới nhất, không bảo toàn mọi `set`

```ts
import {
  signal
} from '@angular/core';

import {
  TestBed
} from '@angular/core/testing';

import {
  toObservable
} from '@angular/core/rxjs-interop';

describe('Signal → RxJS bridge', () => {
  beforeEach(() => {
    TestBed.configureTestingModule({});
  });

  it('đọc giá trị ổn định sau các set liên tiếp', () => {
    const selectedId = signal('C101');
    const seen: string[] = [];

    const sub = TestBed.runInInjectionContext(() =>
      toObservable(selectedId).subscribe(value => {
        seen.push(value);
      })
    );

    TestBed.tick();

    selectedId.set('C202');
    selectedId.set('C303');
    TestBed.tick();

    expect(seen.at(-1)).toBe('C303');

    // Không yêu cầu seen phải có C202;
    // không dùng Signal này làm command event log.
    sub.unsubscribe();
  });
});
```

Test cố ý **không** assert mỗi intermediate value đều được phát. Điều cần chứng minh là bridge cho consumer thấy **giá trị đã ổn định**, không biến Signal thành message queue.

### 24.2. `toSignal` thuộc injection context

Một test có thể setup component/facade với `readonly vm = toSignal(vm$,{initialValue:null})`, fake source ghi `opened/closed`, gọi `fixture.destroy()` và assert subscription cuối đã đóng. Đừng tạo `toSignal` bên trong template helper để “lấy latest value”.

### 24.3. Một Signal effect không thay toàn bộ RxJS TestScheduler

Angular Signal test nên kiểm state dẫn xuất và effect scheduling. Với debounce/cancel/order theo virtual time, dùng RxJS tests; với component lifecycle, dùng TestBed và HTTP testing phù hợp. Tách các tầng giúp test lỗi rõ ràng và không phụ thuộc wall-clock timers.

## 25. Đo tác động migration ngoài correctness

Migration đúng ngữ nghĩa vẫn có thể tăng CPU/network nếu tạo trùng subscriptions hoặc bridges. Trước và sau cần đo cùng workload.

### 25.1. Chỉ số hữu ích

| Chỉ số | Vì sao quan trọng |
| --- | --- |
| GET count / query | Bắt duplicated requests do getter/bridge tạo lặp |
| Canceled GET count | Xác minh latest-only policy; không coi mọi cancel là lỗi |
| Active subscription count | Phát hiện leaks khi route/component destroy |
| p50/p95 thời gian search → ready | Đo UX latency, bao gồm debounce và network |
| Số outer stream errors làm mất input mới | Đảm bảo app còn hoạt động sau lỗi |
| Số save commands được ack | Không đánh mất writes khi đổi concurrency |
| DOM/update time | Tránh chỉ tối ưu pipeline nhưng render vẫn chậm |
| Memory retained sau navigation | Phát hiện caches/subscribers còn sống ngoài scope |

### 25.2. Không nói “giảm 40% request” nếu chưa đo

Một refactor loại bỏ getter subscribe lặp có thể **giảm request count**, nhưng không bịa số phần trăm. Nếu test chỉ chứng minh từ 3 subscriptions giả lập xuống 1, đó là kết quả **của test case** chứ chưa là production telemetry.

### 25.3. Instrument có kiểm soát

Dùng `defer`/`finalize` để đếm subscription boundaries:

```ts
import {
  Observable,
  defer,
  finalize
} from 'rxjs';

function traced<T>(
  sourceFactory: () => Observable<T>,
  counters: {
    opened: number;
    closed: number;
  }
): Observable<T> {
  return defer(() => {
    counters.opened++;

    return sourceFactory().pipe(
      finalize(() => {
        counters.closed++;
      })
    );
  });
}
```

`finalize` chạy cả khi complete, error và unsubscribe. Đừng dùng nó làm success callback. Trong production, cần tránh logging từng event quá dày hoặc ghi thông tin riêng tư vào console/telemetry.

## 26. Mối quan hệ với server cache và stale data

Đổi từ RxJS sang Signals không tự giải quyết cache. Một `toSignal(api.get(...))` có thể tạo một subscription theo owner, nhưng:

- Không tự cache theo query/tenant/ID.
- Không tự giới hạn memory.
- Không tự biết TTL hoặc stale-while-revalidate.
- Không tự invalidate khi quyền truy cập thay đổi.
- Không tự chuẩn hóa server errors thành domain states.
- Không tự bảo đảm request A và B trả theo thứ tự.

### 26.1. Cache identity

Nếu sử dụng query cache, key thường cần những yếu tố ảnh hưởng response:

```text
tenantId + category + query + level + sort + page + datasetVersion
```

Không lưu chỉ theo `query` nếu level hoặc tenant thay đổi có thể trả dữ liệu khác.

### 26.2. Hủy và giữ cache là hai quyết định riêng

Một GET A bị unsubscribe khi chuyển B không tự đồng nghĩa xóa cache kết quả A đã tải trước đó. Ngược lại, giữ cache A cũng không có nghĩa UI nên hiện dữ liệu A dưới nhãn B. View model cần biết **criteria/request identity** của dữ liệu.

### 26.3. Cẩn thận root state chứa dữ liệu riêng tư

Nếu người dùng đăng xuất, một root-scoped service hoặc NgRx Store có thể vẫn tồn tại. Feature phải có explicit reset/invalidate theo auth session. Không lấy việc component bị destroy làm bằng chứng dữ liệu đã được xóa khỏi mọi caches.

## 27. Những anti-pattern trong migration

### 27.1. Chuyển RxJS search thành `computed(() => api.search(...))`

Kết quả computed là Observable object, không phải dữ liệu. Mất debounce/cancel/errors. Dùng pipeline RxJS rồi bridge ở biên.

### 27.2. `subscribe` trong `computed`

Computed là phép dẫn xuất thuần; tạo subscription là side effect và có lifetime không xác định theo lần đọc. Sửa bằng RxJS pipeline hoặc `effect(onCleanup)` nếu resource thực sự phụ thuộc Signal.

### 27.3. Tạo `toSignal` lặp trong getter/template

Mỗi lần gọi có thể tạo subscription mới và có yêu cầu injection context. Tạo một lần tại owner.

### 27.4. Tin rằng `toObservable(signal)` phát mọi lần `set`

Có thể gom các thay đổi trước stabilization. Commands cần bảo toàn từng event phải dùng event stream hoặc durable queue.

### 27.5. Dùng `switchMap` cho thao tác ghi cần lưu tất cả

Có thể unsubscribe inner trước; backend có thể đã commit hoặc chưa. Với writes cần policy version/queue/idempotency, không áp “latest-only” máy móc.

### 27.6. Dùng `concatMap` cho tìm kiếm khi chỉ cần latest

Có thể tạo hàng đợi GET lâu, làm UI hiện kết quả cũ hoặc phải chờ requests vô ích. Dùng `switchMap` nếu chỉ cần kết quả mới nhất.

### 27.7. Dùng `exhaustMap` cho autosave mà mỗi update quan trọng

Những changes trong lúc busy bị bỏ. Test phải chứng minh bỏ command là behavior được phép.

### 27.8. Dùng `combineLatest` với refresh click thay `withLatestFrom`

Sau refresh đầu, mọi lần criteria đổi có thể tạo thêm emissions ở nhánh refresh, gây duplicate request. Phân biệt event trigger và context state.

### 27.9. Dùng `zip` với form controls

Có thể đợi một event level tiếp theo dù query đã thay, vì zip ghép theo lần thứ n, không phải latest snapshot.

### 27.10. Dùng `forkJoin` với luồng không complete

Router/valueChanges/WebSocket có thể không complete, khiến forkJoin không bao giờ phát. Chỉ dùng cho finite sources.

### 27.11. `distinctUntilChanged` ở cuối cả stream search intents

Refresh cùng criteria bị bỏ, dù user chủ động bấm làm mới. Đặt distinct đúng nguồn và identity.

### 27.12. `shareReplay` dựng lại ở mỗi getter

Cache không được chia sẻ giữa các Observable instances; còn có thể tạo duplicate subscriptions. Tạo một field ổn định và xác định owner/refCount/TTL.

### 27.13. Tin rằng `takeUntilDestroyed` dọn từng inner khi ID đổi

Nó gắn với **owner destroy**, không tự switch sources. Dùng `switchMap`/`onCleanup` cho resource gắn ID.

### 27.14. `catchError` ở outer làm mất input stream sau lỗi HTTP

Sau request lỗi, outer có thể complete. Catch trong inner nếu muốn tiếp tục nhận query mới.

### 27.15. Đếm callback thay vì teardown

Một callback cũ có guard ID có thể không ghi UI nhưng subscription vẫn sống. Test phải kiểm **opened/closed** hoặc `expectSubscriptions`.

### 27.16. Thực thi hai pipelines khi rollout

Hai versions có thể đồng thời gửi HTTP, telemetry hoặc writes. Feature flag không nên làm chạy song song external side effects chỉ để “so sánh” trừ khi môi trường được thiết kế và cô lập an toàn.

### 27.17. Mọi giá trị đều đưa vào root Store

Dễ tạo global state không cần thiết, phức tạp hóa lifecycle và reset/logout. Chọn local/feature/global state theo consumers và quyền sở hữu.

### 27.18. Mọi thứ chuyển hết sang Signals

Mất ý nghĩa thời gian, thứ tự, cancellation hoặc phải tự viết lại timer/queue. Giữ RxJS nơi có operator contract rõ.

### 27.19. Giữ mọi thứ RxJS chỉ vì code đã có

Một flag mở dialog có thể dùng Signal, một số lượng dẫn xuất có thể dùng computed. Không cần Subject/BehaviorSubject cho mọi phép tính đồng bộ.

### 27.20. Chỉ test dữ liệu cuối đúng

Có thể vẫn leak listeners hoặc duplicate requests. Test behavior và resource cleanup qua ID change/owner destroy.

### 27.21. Nhầm cancel GET client với server rollback

Kể cả `reqA.cancelled===true`, server có thể đã xử lý. Với writes, cần server-side transaction/version semantics.

### 27.22. Không tính latency debounce

Giảm requests nhưng thêm 250 ms chờ; hãy đo cả từ user input đến ready state, không chỉ CPU.

### 27.23. Tạo vòng Reactivity ngoài ý muốn

`effect` đọc một Signal rồi set Signal khác có thể tạo loop hoặc điều phối phức tạp nếu nguồn đọc lại state do chính nó ghi. Dùng computed cho dẫn xuất thuần; RxJS/state machine cho side effects có concurrency rõ.

### 27.24. Thiếu error branch khi chuyển từ Observable sang Signal

`toSignal` có thể expose error từ nguồn nếu không được xử lý; template đọc Signal có thể gặp lỗi. Với UI, chuẩn hóa thành discriminated VM `loading/ready/error` trước bridge nếu cần render lỗi thân thiện.

### 27.25. Cố chặn mọi intermediate value bằng equality sâu

Deep comparison các object/arrays lớn có thể đắt hoặc che business transitions. Tách identity và event policy trước, đo rồi mới chọn comparator.

## 28. Bài tập thực hành

Các ca A–P bên dưới là **những kịch bản độc lập** với dữ liệu C101/C202/C303 ở mục 5. Không cộng requests, events, subscribers hoặc thời gian từ một ca sang ca khác. Mỗi ca sử dụng fake API/virtual time/test owner mới.

### 28.1. Ca A — nhận diện state và event

Phân loại `selectedCourseId`, `visibleCount`, mỗi `SaveCommand`, `pointermove`, `layout`, `refresh click`, `HTTP error notification` thành state snapshot hay event sequence. Chọn Signal/selector hay RxJS tương ứng.

**Yêu cầu:** nêu lý do, không chỉ tên operator.

### 28.2. Ca B — chuyển derived value sang `computed`

Có `firstName= 'An'`, `lastName='Nguyễn'` và yêu cầu `displayName`. Viết `computed` thuần, chứng minh không cần `combineLatest`/`toSignal` cho phép nối string đồng bộ.

### 28.3. Ca C — Signal có nhiều `set` liên tiếp

Gọi `set('C101')`, `set('C202')`, `set('C303')` trước khi đồng bộ `toObservable`.

**Yêu cầu:** giải thích vì sao observer có thể chỉ nhìn giá trị cuối; không dùng bridge này để lưu mọi click.

### 28.4. Ca D — tìm kiếm latest-only

Nguồn phát A ở frame 0, B ở frame 4; mỗi request cold phát response sau 5 frames.

**Yêu cầu:** dùng `switchMap` và marble test. Chứng minh A bị unsubscribe ở frame 4 và kết quả B ở frame 9.

### 28.5. Ca E — Save commands tuần tự

Phát version 1 tại frame 0, version 2 tại frame 2; mỗi save mất 4 frames để complete.

**Yêu cầu:** chọn operator để version 2 chỉ bắt đầu sau version 1; nói rõ giới hạn browser queue và server idempotency.

### 28.6. Ca F — refresh cùng query

Criteria vẫn là query `angular`, level all, category frontend. User bấm Refresh hai lần.

**Yêu cầu:** giữ refresh là event, không đặt `distinctUntilChanged(sameCriteria)` sau stream đã merge làm mất commands. Nêu policy nếu clicks đến khi request còn chạy.

### 28.7. Ca G — kết hợp route/query/level/sort

Route category frontend; query angular; level advanced; sort price-asc.

**Yêu cầu:** dùng `combineLatest` với four inputs; khẳng định emitted criteria có đủ bốn fields. Phân biệt trường hợp một nguồn chưa emit.

### 28.8. Ca H — lỗi HTTP rồi tìm tiếp

GET query angular trả 503; sau đó query rxjs trả `{items:[C202],totalCount:1}`.

**Yêu cầu:** `catchError` trong inner, VM có `error` cho angular rồi `ready` cho rxjs. Không kết thúc outer input stream.

### 28.9. Ca I — client cancellation

GET A đang pending; phát B.

**Yêu cầu:** dùng `provideHttpClientTesting`, assert `reqA.cancelled` và ready B. Không suy ra backend rollback.

### 28.10. Ca J — drag session

Pointerdown ở (10,20), move tới (25,40), rồi pointerup.

**Yêu cầu:** dựa trên `fromEvent → switchMap → takeUntil`, kỳ vọng delta (15,20). Sau pointerup không cập nhật delta từ move mới, và owner destroy đóng listeners.

### 28.11. Ca K — autosave không được mất version

User phát hai SaveCommands version 1 và version 2 trong lúc request version 1 chưa xong.

**Yêu cầu:** giải thích vì sao `exhaustMap` có thể sai và `concatMap` phù hợp với policy “mỗi version đều phải được ack”.

### 28.12. Ca L — NgRx Effects và Signals

Một feature có actions `searchRequested` và selector `selectCoursesPageVm`.

**Yêu cầu:** giữ RxJS `switchMap` trong NgRx Effect, dùng `store.selectSignal(selectCoursesPageVm)` cho component; không gọi HTTP từ selector.

### 28.13. Ca M — phạm vi cache/user

Một root facade đang giữ `shareReplay` data của tenant T1; user đổi sang tenant T2.

**Yêu cầu:** thiết kế reset/invalidate theo auth scope, cache key và ownership, không tin component destroy tự xóa data root.

### 28.14. Ca N — refactor từng lát cắt

Legacy component dùng manual `subscribe` khi query đổi, đồng thời set view state.

**Yêu cầu:** viết kế hoạch audit→pipeline→bridge→parity tests→rollout; không bật hai pipelines ghi dữ liệu production song song.

### 28.15. Ca O — phân biệt combinators

Cho các tình huống:

- Route + form values luôn cần latest snapshot.
- Click Refresh lấy criteria mới nhất.
- Ba finite HTTP requests phải đợi tất cả complete.
- Ghép từng event thứ n của hai nguồn.
- Hai events streams cùng loại cần cùng kích hoạt xử lý.

**Yêu cầu:** ghép đúng `combineLatest`, `withLatestFrom`, `forkJoin`, `zip`, `merge` và giải thích tại sao dùng sai sẽ khác semantics.

### 28.16. Ca P — thống kê sau migration

Ghi được số GETs, số lần cancel GET, active subscriptions, p95 search latency và retained memory.

**Yêu cầu:** lập bảng trước/sau với **chỗ trống cho số đo thật**, không tự điền số. Chỉ kết luận cải thiện khi correctness parity giữ nguyên và điều kiện đo tương đương.

### 28.17. Tự đối chiếu

| Ca | Điều cần chứng minh |
| --- | --- |
| A | State snapshot khác event sequence; chọn công cụ theo semantics |
| B | `computed` thuần cho `displayName` |
| C | `toObservable` không hứa phát mọi `set` trung gian |
| D | A bị hủy ở frame 4; chỉ B phát frame 9 |
| E | `concatMap` giữ thứ tự SaveCommands |
| F | Refresh cùng criteria không bị distinct loại |
| G | `combineLatest` tạo đầy đủ category/query/level/sort |
| H | Inner error không giết outer; B vẫn ready |
| I | HttpTestingController xác nhận cancel GET A |
| J | Delta (15,20); kết thúc drag khi pointerup |
| K | Không dùng exhaustMap nếu mọi version phải được ack |
| L | Effect giữ RxJS; Store selector expose Signal cho UI |
| M | Cache user/tenant phải có invalidation riêng |
| N | Di trú có parity tests, metrics và rollout an toàn |
| O | Combinators có contract khác nhau; không đổi tên tùy ý |
| P | Báo cáo có số đo thực, điều kiện và limitation |

**Lưu ý:** Mỗi ca là một tình huống độc lập. Không cộng số requests trong ca D với ca I, không lấy phiên bản SaveCommand ở ca E ghép vào ca K. Các giá và ID chỉ là fixtures, không phải dữ liệu backend xác nhận.

## 29. Checklist review ranh giới Signals/RxJS

- [ ] Có phân biệt state hiện hành với sequence events cần giữ đủ?
- [ ] Các phép dẫn xuất thuần, đồng bộ dùng Signal/`computed`/selector khi phù hợp.
- [ ] Các time/concurrency policies được ghi rõ bằng RxJS operators.
- [ ] Không đổi toàn bộ Observables thành Signals theo phong trào.
- [ ] Không viết lại debounce/cancel/queue phức tạp bằng mutable timers thiếu lý do.
- [ ] Không subscribe hoặc tạo `toSignal` mới trong getter/template/`computed`.
- [ ] Bridge được tạo một lần trong injection context của owner.
- [ ] `toObservable(signal)` không bị dùng như event recorder có tính bền vững.
- [ ] Form controls có initial emission policy tường minh.
- [ ] Route param thay trong cùng component instance được theo dõi đúng.
- [ ] Query debounce và category/tenant change có latency policy rõ.
- [ ] Refresh dùng event riêng, không bị `distinctUntilChanged` trên toàn intents loại.
- [ ] `combineLatest`/`withLatestFrom` dùng đúng trigger semantics.
- [ ] Không dùng `zip` thay latest-form combination.
- [ ] Không dùng `forkJoin` cho source không complete.
- [ ] Lựa chọn `switchMap`/`concatMap`/`mergeMap`/`exhaustMap` theo nghiệp vụ.
- [ ] Ghi quan trọng có queue/version/idempotency policy, không tin client unsubscribe là rollback.
- [ ] HTTP errors được catch ở tầng không làm chết input stream ngoài ý muốn.
- [ ] Có VM phân biệt loading/ready/error/empty.
- [ ] Request response gắn criteria/request identity, không nhận stale kết quả.
- [ ] Test A→B và A→B→A theo ngữ nghĩa nguồn/SDK.
- [ ] Test HttpTestingController cancellation phía client khi phù hợp.
- [ ] Test RxJS virtual time với cả outputs và subscriptions.
- [ ] Test Signal state sau stabilization, không assert vô lý mọi intermediate sets.
- [ ] Chủ sở hữu của component/feature/root subscriptions được xác định.
- [ ] Destroy owner đóng subscription thuộc owner, không tự giả định root service chết.
- [ ] `shareReplay` được tạo trên instance ổn định, có refCount/cache scope/invalidation.
- [ ] Logout/tenant switch reset dữ liệu riêng tư và active requests đúng policy.
- [ ] NgRx selectors thuần; NgRx Effects quản lý Actions/HTTP bằng RxJS.
- [ ] Không chạy hai implementations có external side effects cùng lúc khi rollout.
- [ ] Có characterization tests trước khi thay kiến trúc.
- [ ] Có baseline network/latency/error trước và sau migration.
- [ ] Không bịa số cải thiện hiệu năng hoặc độ an toàn.
- [ ] Documentation giải thích vì sao RxJS còn được giữ ở một số feature.
- [ ] Chưa xem viết Markdown là đã chạy build, unit tests hoặc Content QA.

## 30. Tài liệu tham khảo và giới hạn áp dụng

Các API và khái niệm chính có tài liệu tham khảo:

- [Angular — Signals](https://angular.dev/guide/signals)
- [Angular — RxJS Interop](https://angular.dev/ecosystem/rxjs-interop)
- [Angular — toSignal](https://angular.dev/api/core/rxjs-interop/toSignal)
- [Angular — toObservable](https://angular.dev/api/core/rxjs-interop/toObservable)
- [Angular — takeUntilDestroyed](https://angular.dev/api/core/rxjs-interop/takeUntilDestroyed)
- [Angular — HttpClient Testing](https://angular.dev/guide/http/testing)
- [Angular — Reactive Forms](https://angular.dev/guide/forms/reactive-forms)
- [RxJS — switchMap](https://rxjs.dev/api/operators/switchMap)
- [RxJS — concatMap](https://rxjs.dev/api/operators/concatMap)
- [RxJS — combineLatest](https://rxjs.dev/api/index/function/combineLatest)
- [RxJS — withLatestFrom](https://rxjs.dev/api/operators/withLatestFrom)
- [RxJS — TestScheduler](https://rxjs.dev/api/testing/TestScheduler)
- [NgRx — Effects](https://ngrx.io/guide/effects)
- [NgRx — Selectors](https://ngrx.io/guide/store/selectors)

Angular, NgRx và RxJS APIs, typing và scheduling có thể khác theo **versions đã pin**. Các đoạn `TestBed.tick()`, standalone component control flow, `toSignal` và NgRx `selectSignal` cần được đối chiếu với dependencies thật trước khi sử dụng. Các snippets tách theo mục đích đào tạo; khi ghép chúng thành file source, bổ sung imports, DI providers, fixtures, UI styles và test setup tương ứng. Bộ dữ liệu C101/C202/C303 và `/api/courses` là giả định minh họa, không phải backend hiện có.

Bài hoàn thành **bản Markdown tại STEP 4**, chưa chạy build, TestScheduler, HttpTestingController hay Content QA của STEP 6. Những hành vi concurrency đã được diễn giải theo contract operator; project thật cần kiểm thử với adapter và yêu cầu nghiệp vụ đã chốt.

## Ghi nhớ

- **Giữ RxJS cho luồng có thời gian, hủy hoặc kết hợp sự kiện**; không đánh đổi những semantics ấy chỉ để chuyển code sang Signals.
- **Dùng Signal/`computed` để giữ và dẫn xuất trạng thái hiện hành**, không dùng nó như queue bảo toàn mọi command.
- **`toSignal` và `toObservable` là ranh giới có vòng đời và scheduling**, không phải thao tác chuyển kiểu vô hại để gọi lặp trong template.
- **Tìm kiếm latest-only thường dùng `switchMap`**, còn command writes cần operator/version/idempotency theo hợp đồng nghiệp vụ.
- **`combineLatest` khác `withLatestFrom`**: cái đầu cập nhật khi bất kỳ nguồn context đổi, cái sau phát khi trigger chính phát.
- **`shareReplay` chỉ chia sẻ một pipeline instance**, không tự có TTL, tenant isolation hoặc rollback.
- **Test cả kết quả và resource lifecycle**: marble subscription tests, HttpTestingController cancellation và Signal/owner tests phục vụ những đảm bảo khác nhau.
- **NgRx Effects tiếp tục dùng RxJS cho Actions/async work**, trong khi UI có thể dùng `Store.selectSignal` cho state snapshot.
- **Di trú dần theo feature, bảo toàn behavior, đo lại và có rollback**; công nghệ là công cụ, không phải mục tiêu.
