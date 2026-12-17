# Triển khai cùng feature bằng service Signals và NgRx để so sánh

Một nhóm phát triển Angular chuẩn bị xây trang **Course Catalogue**: nhập từ khóa để tải danh sách khóa học, chọn một khóa để xem chi tiết, nhấn **Tải lại** khi dữ liệu có thể thay đổi, hiển thị loading/error, và không cho phản hồi HTTP cũ ghi đè kết quả mới. Nhóm đang cân nhắc hai giải pháp: một **service sử dụng Angular Signals** được cung cấp tại page, và **NgRx Store + Actions + Reducer + Selectors + Effects**.

Nếu mỗi nhóm triển khai một feature khác nhau rồi so lượng code hoặc số lần render, phép so sánh sẽ không đáng tin. Bài thực hành này dựng **cùng một hợp đồng nghiệp vụ, cùng API, cùng hàm chuyển trạng thái và cùng các ca kiểm thử**. Chỉ phần điều phối reactive và vị trí sở hữu state khác nhau. Nhờ đó người học có thể trả lời một câu hỏi thiết kế thực tế: *Với phạm vi feature và yêu cầu cộng tác đã biết, độ phức tạp của NgRx mang lại lợi ích gì so với một service Signals?*

Bài **“Triển khai cùng feature bằng service Signals và NgRx để so sánh”** thuộc chương **Thực hành tổng hợp** của module **ANGULAR_REACTIVE_PROGRAMMING**. Module tập trung vào trạng thái và luồng sự kiện Angular với **Signals, RxJS và NgRx**, kết hợp dữ liệu đồng bộ/bất đồng bộ, kiểm soát đăng ký, hủy request cũ và kiểm thử chuyển trạng thái. Đây là lab **hai cách giải cho cùng một feature**, không phải lời khuyên rằng một công cụ luôn nhanh hơn hoặc tốt hơn công cụ kia.

> **Nguyên tắc xuyên suốt:** giữ nguyên dữ kiện đầu vào và tiêu chí thành công; kiểm thử semantics trước, rồi mới đánh giá ownership, mức độ boilerplate, khả năng mở rộng, debugging, lifecycle và hiệu năng.

## 1. Kết quả cần đạt

Sau lab, người học có thể:

1. Viết một đặc tả có thể kiểm thử cho tìm kiếm, tải lại, chọn Course, lỗi và request đến sai thứ tự.
2. Tách **pure state transitions** và HTTP adapter khỏi framework-specific wiring để hai cách triển khai dùng chung business rules.
3. Tạo service Angular dùng `signal`, `computed`, `asReadonly`, RxJS `Subject`/`switchMap` và `takeUntilDestroyed`.
4. Tạo NgRx feature bằng `createActionGroup`, `createReducer/on`, `createSelector`, `createEffect` và `Store.selectSignal`.
5. Xây một presentational component dùng chung để tránh so sánh hai giao diện có logic khác nhau.
6. Viết test với `HttpTestingController` cho GET, lỗi HTTP, hủy request, refresh liên tiếp và kết quả cũ.
7. Kiểm tra invariant cho `selectedId`, `phase`, `activeRequestId` và `error` sau từng action.
8. Phân biệt request cancellation ở client với rollback công việc trên server.
9. Đánh giá khác biệt giữa **component-scoped Signals service** và **feature/global NgRx state** về lifecycle, nhiều consumers và khả năng quan sát.
10. Quyết định chọn công cụ dựa trên yêu cầu thật, không dựa trên số dòng code hay một benchmark chưa đo.

## 2. Bài toán và hợp đồng chấp nhận

### Dữ liệu mẫu

API trả về khóa học có ID ổn định:

~~~json
[
  {
    "id": "C-101",
    "title": "Angular Signals",
    "revision": 1
  },
  {
    "id": "C-102",
    "title": "RxJS Patterns",
    "revision": 3
  },
  {
    "id": "C-103",
    "title": "NgRx Architecture",
    "revision": 2
  }
]
~~~

Endpoint của lab:

~~~http
GET /api/courses?q=angular
Accept: application/json
~~~

Đây là **API giả định để luyện tập**, không phải endpoint của một hệ thống cụ thể. `q` là từ khóa đã `trim()`; chuỗi rỗng có nghĩa tìm tất cả. Server trả **một mảng JSON**, bao gồm `[]` khi không có kết quả. Response `null` hoặc payload sai schema là lỗi hợp đồng, **không tự biến thành danh sách rỗng**.

### Chức năng và tiêu chí nghiệm thu

| ID | Hành vi phải đúng | Bằng chứng kiểm thử |
| --- | --- | --- |
| AC-01 | Submit một query gọi GET với query đã trim | `expectOne` kiểm tra `q` |
| AC-02 | Trong lúc tải, `phase=loading` và có request ID | Assert state ngay trước `flush` |
| AC-03 | HTTP success thay danh sách và kết thúc loading | Status ready, error null |
| AC-04 | Chọn ID hiện có thì derived `selectedCourse` đúng | Assert value từ selector/computed |
| AC-05 | Chọn ID không có trong list không tạo selection mồ côi | State giữ nguyên |
| AC-06 | Search mới xóa list/selection của query trước ngay khi bắt đầu | Kiểm tra snapshot ở `loadRequested` |
| AC-07 | Refresh **cùng query** vẫn gọi GET, tạm giữ list và selection cũ | HTTP request mới, state loading giữ data |
| AC-08 | Response mới không còn Course được chọn thì reset selection về null | Pure transition/HTTP test |
| AC-09 | Error kết thúc loading, hiển thị message, outer intent stream còn sống | HTTP 503 rồi refresh thành công |
| AC-10 | A đang pending, user search B: A bị unsubscribe phía client | `TestRequest.cancelled` |
| AC-11 | Callback A đến muộn từ nguồn không abort được không có quyền commit | `requestId`/generation guard |
| AC-12 | Rời page Signals hủy request thuộc page; NgRx lifecycle theo Store/Effects owner đã cấu hình | Kiểm tra đúng provider scope |
| AC-13 | Hai cách cho cùng hành vi với các event/domain data giống nhau | Contract tests dùng cùng transitions |

### Policy về dữ liệu cũ trong loading

- **Search query mới:** kết quả thuộc query cũ được xóa ngay; `selectedId=null`; không cho hiển thị kết quả cũ như thể thuộc query mới.
- **Refresh đúng query hiện tại:** danh sách cũ được giữ trong lúc chờ, nhưng UI phải thể hiện rõ **đang cập nhật**. Khi response mới tới, giữ selection chỉ khi ID còn tồn tại.
- **Refresh thất bại:** status error, có thể giữ danh sách cũ dưới nhãn **dữ liệu tải trước đó**, không tuyên bố nó là dữ liệu mới nhất.
- **Search thất bại:** list đã được xóa tại lúc bắt đầu search; state error và có thể Retry.

Các policy này là lựa chọn **cố định của lab**. Sản phẩm thật có thể chọn stale-while-revalidate hoặc skeleton khác, nhưng phải áp **cùng policy** cho cả Signals và NgRx trước khi đo.

## 3. Sơ đồ luồng dữ liệu của hai phương án

### Phương án A — Service Signals

~~~mermaid
flowchart LR
  UI["Page view"] --> SVC["Signals Service"]
  SVC --> STATE["signal + computed"]
  SVC --> INTENT["RxJS intents"]
  INTENT --> API["HttpClient"]
  API --> PURE["Pure transition"]
  PURE --> STATE
  STATE --> UI
~~~

### Phương án B — NgRx

~~~mermaid
flowchart LR
  UI["Page container"] --> ACT["Actions"]
  ACT --> RED["Reducer"]
  ACT --> EFF["Effects"]
  EFF --> API["HttpClient"]
  API --> ACT
  RED --> PURE["Pure transition"]
  PURE --> STORE["Store + selectors"]
  STORE --> UI
~~~

Hai sơ đồ giống nhau ở dữ liệu và nghiệp vụ, khác **đường vận chuyển intents/results và owner của state**. Trong service Signals, method cập nhật Signal và đẩy request vào Observable. Trong NgRx, action đi tới reducer để cập nhật state, đồng thời Effect thực hiện HTTP và phát result action.

### Phạm vi so sánh công bằng

Bài dùng **một Course Catalogue page** trong các test tương đương. Signals service được provide tại component nên có vòng đời page. NgRx feature trong ví dụ được register tại root application để thể hiện khả năng chia sẻ; nếu muốn **route-scoped NgRx feature**, có thể register ở route theo phiên bản dự án. Vì vậy không kết luận *“Signals tự hủy còn NgRx không”* như một ưu điểm tuyệt đối: **teardown phụ thuộc owner/providing scope**, không phải do tên thư viện.

## 4. Cấu trúc bài lab đề xuất

Các đoạn code dưới đây mô tả các tệp logic có thể dùng khi thực hành; **worker chỉ ghi bài Markdown này, không tạo các source files**.

~~~text
src/app/course-lab/
  shared/
    catalogue.model.ts
    catalogue.transition.ts
    catalogue.api.ts
    request-ids.service.ts
    catalogue-view.component.ts
  signals/
    signals-catalogue.service.ts
    signals-catalogue-page.component.ts
  ngrx/
    catalogue.actions.ts
    catalogue.reducer.ts
    catalogue.selectors.ts
    catalogue.effects.ts
    ngrx-catalogue-page.component.ts
  tests/
    catalogue.transition.spec.ts
    signals-catalogue.spec.ts
    ngrx-catalogue.spec.ts
~~~

Điều quan trọng là **dùng lại file shared**, chứ không copy-paste model rồi âm thầm khác nhau ở policy. Tách backend HTTP adapter làm một dependency giúp hai bên có cùng decode và cùng lỗi.

## 5. Model dùng chung

~~~typescript
// shared/catalogue.model.ts
export interface Course {
  readonly id: string;
  readonly title: string;
  readonly revision: number;
}

export type LoadPhase = 'idle' | 'loading' | 'ready' | 'error';
export type LoadMode = 'search' | 'refresh';

export interface CatalogueState {
  readonly query: string;
  readonly courses: readonly Course[];
  readonly selectedId: string | null;
  readonly phase: LoadPhase;
  readonly activeRequestId: string | null;
  readonly error: string | null;
}

export const initialCatalogueState: CatalogueState = {
  query: '',
  courses: [],
  selectedId: null,
  phase: 'idle',
  activeRequestId: null,
  error: null
};

export type CatalogueEvent =
  | {
      readonly type: 'loadRequested';
      readonly query: string;
      readonly mode: LoadMode;
      readonly requestId: string;
    }
  | {
      readonly type: 'loadSucceeded';
      readonly requestId: string;
      readonly courses: readonly Course[];
    }
  | {
      readonly type: 'loadFailed';
      readonly requestId: string;
      readonly message: string;
    }
  | {
      readonly type: 'courseSelected';
      readonly id: string | null;
    }
  | { readonly type: 'reset' };

export const FIXTURE_COURSES: readonly Course[] = [
  { id: 'C-101', title: 'Angular Signals', revision: 1 },
  { id: 'C-102', title: 'RxJS Patterns', revision: 3 },
  { id: 'C-103', title: 'NgRx Architecture', revision: 2 }
];
~~~

Giữ `selectedId` thay vì copy thêm `selectedCourse` vào state. Derived value tìm Course từ danh sách hiện hành giúp tránh hai nguồn sự thật.

## 6. Viết invariant trước khi viết framework code

~~~typescript
// shared/catalogue.transition.ts
import {
  CatalogueState, CatalogueEvent, Course,
  initialCatalogueState
} from './catalogue.model';

export function invariantErrors(
  state: CatalogueState
): readonly string[] {
  const issues: string[] = [];
  const ids = state.courses.map(course => course.id);
  const unique = new Set(ids);

  if (unique.size !== ids.length) {
    issues.push('Course ID trùng');
  }
  if (state.selectedId !== null &&
      !unique.has(state.selectedId)) {
    issues.push('selectedId không tồn tại trong courses');
  }
  if ((state.phase === 'loading') !==
      (state.activeRequestId !== null)) {
    issues.push('loading không khớp activeRequestId');
  }
  if ((state.phase === 'error') !==
      (state.error !== null)) {
    issues.push('error không khớp phase');
  }
  if (state.error !== null && !state.error.trim()) {
    issues.push('error message rỗng');
  }
  return issues;
}

export function assertInvariant(state: CatalogueState): void {
  const errors = invariantErrors(state);
  if (errors.length) throw new Error(errors.join('; '));
}

export function validCourses(courses: readonly Course[]): boolean {
  const seen = new Set<string>();
  for (const course of courses) {
    if (!course ||
        typeof course.id !== 'string' ||
        !course.id.trim() ||
        typeof course.title !== 'string' ||
        !course.title.trim() ||
        !Number.isSafeInteger(course.revision) ||
        course.revision < 0 ||
        seen.has(course.id)) {
      return false;
    }
    seen.add(course.id);
  }
  return true;
}
~~~

Ở đây `phase` là nguồn sự thật cho trạng thái tải; `isLoading` sẽ được derive. Invariant `phase='error' ↔ error khác null` là **quy ước của lab**, không phải bắt buộc đối với mọi ứng dụng Angular.

### Test invariant bằng các trạng thái sai

~~~typescript
const badSelection: CatalogueState = {
  ...initialCatalogueState,
  courses: [{ id: 'C-101', title: 'Angular', revision: 1 }],
  selectedId: 'MISSING',
  phase: 'ready'
};

expect(invariantErrors(badSelection))
  .toContain('selectedId không tồn tại trong courses');

const badLoading: CatalogueState = {
  ...initialCatalogueState,
  phase: 'loading',
  activeRequestId: null
};
expect(invariantErrors(badLoading))
  .toContain('loading không khớp activeRequestId');
~~~

Negative tests bảo đảm checker không chỉ “luôn pass”. Mỗi invalid fixture nên vi phạm một quy tắc chính để lỗi kiểm thử có ý nghĩa.

## 7. Hàm chuyển trạng thái thuần dùng chung

~~~typescript
// shared/catalogue.transition.ts — tiếp theo
export function evolve(
  state: CatalogueState,
  event: CatalogueEvent
): CatalogueState {
  switch (event.type) {
    case 'loadRequested': {
      if (!event.requestId.trim()) {
        throw new Error('requestId không được rỗng');
      }
      const query = event.query.trim();
      const preserve = event.mode === 'refresh' &&
        query === state.query;

      return {
        ...state,
        query,
        courses: preserve ? state.courses : [],
        selectedId: preserve ? state.selectedId : null,
        phase: 'loading',
        activeRequestId: event.requestId,
        error: null
      };
    }

    case 'loadSucceeded': {
      if (state.phase !== 'loading' ||
          state.activeRequestId !== event.requestId) {
        return state; // Result cũ: giữ nguyên reference.
      }
      if (!validCourses(event.courses)) {
        throw new Error('Course response không hợp lệ');
      }

      // Ownership chuyển sang state; không giữ mutable DTO gốc.
      const courses = event.courses.map(course => ({ ...course }));
      const selectedId = state.selectedId !== null &&
        courses.some(course => course.id === state.selectedId)
        ? state.selectedId
        : null;

      return {
        ...state,
        courses,
        selectedId,
        phase: 'ready',
        activeRequestId: null,
        error: null
      };
    }

    case 'loadFailed': {
      if (state.phase !== 'loading' ||
          state.activeRequestId !== event.requestId) {
        return state;
      }
      return {
        ...state,
        phase: 'error',
        activeRequestId: null,
        error: event.message.trim() ||
          'Không thể tải khóa học.'
      };
    }

    case 'courseSelected': {
      const allowed = event.id === null ||
        state.courses.some(course => course.id === event.id);
      if (!allowed || event.id === state.selectedId) {
        return state;
      }
      return { ...state, selectedId: event.id };
    }

    case 'reset':
      return { ...initialCatalogueState };
  }
}
~~~

**Một điểm commit** là quan trọng: mỗi event trả một object chứa đồng thời `courses` và `selectedId`, không `set` từng field rồi cho phép một synchronous read thấy selection mồ côi. Tuy nhiên, một immutable state transition trong browser **không phải transaction của backend**.

### Các quy tắc quyết định để so sánh công bằng

- `search('angular')` là **intent mới**, kể cả query giống trước: xóa kết quả và gọi GET; không tự dedupe user command.
- `refresh()` lấy query hiện tại, gửi GET mới, tạm giữ list và selection cũ.
- `loadSucceeded` chỉ nhận `requestId` đang active.
- `courseSelected` với ID không tồn tại trả **same state reference**.
- Cùng request không được có hai terminal outcomes: sau success/failure, request ID thành null; outcome trùng đến sau bị bỏ.
- Nếu response rỗng `[]`, status vẫn **ready** và selection reset nếu không còn item.

Trong production có thể bổ sung cache, optimistic update và entity revision conflict handling, nhưng **không thay luật giữa hai implementations trong lab**.

## 8. Shared HTTP adapter: nguồn bất đồng bộ là Observable

~~~typescript
// shared/catalogue.api.ts
import { Injectable, inject } from '@angular/core';
import { HttpClient } from '@angular/common/http';
import { map, Observable } from 'rxjs';
import { Course } from './catalogue.model';
import { validCourses } from './catalogue.transition';

function decodeCourses(raw: unknown): readonly Course[] {
  if (!Array.isArray(raw)) {
    throw new Error('Expected Course[]');
  }

  const parsed: Course[] = raw.map(value => {
    if (typeof value !== 'object' || value === null) {
      throw new Error('Invalid Course object');
    }
    const record = value as Record<string, unknown>;
    const id = record['id'];
    const title = record['title'];
    const revision = record['revision'];
    if (typeof id !== 'string' ||
        typeof title !== 'string' ||
        typeof revision !== 'number') {
      throw new Error('Invalid Course fields');
    }
    return { id, title, revision };
  });

  if (!validCourses(parsed)) {
    throw new Error('Invalid Course data or duplicate IDs');
  }
  return parsed;
}

@Injectable({ providedIn: 'root' })
export class CatalogueApi {
  private readonly http = inject(HttpClient);

  search(query: string): Observable<readonly Course[]> {
    return this.http.get<unknown>('/api/courses', {
      params: { q: query }
    }).pipe(map(decodeCourses));
  }
}
~~~

**Vì sao dùng `get<unknown>`?** TypeScript generic không kiểm chứng JSON runtime; decoder bắt mảng sai, Course thiếu fields, ID trùng và revision không hợp lệ **trước khi kết quả đi vào state**. Nếu API trả HTTP 204 với body null theo contract khác, phải xử lý rõ ở adapter; không mặc định biến null thành success empty list.

### Test adapter ngắn

~~~typescript
const sub = api.search('angular').subscribe({
  next: courses => expect(courses[0].id).toBe('C-101')
});

const req = http.expectOne(r =>
  r.url === '/api/courses' &&
  r.params.get('q') === 'angular'
);
req.flush([{
  id: 'C-101',
  title: 'Angular Signals',
  revision: 1
}]);
sub.unsubscribe();
http.verify();
~~~

Snippet giả định `api` và `http` lấy từ `TestBed.inject(CatalogueApi)` và `TestBed.inject(HttpTestingController)`; test hoàn chỉnh ở phần kiểm thử của bài. **GET là cold Observable**: một subscription mới thường kích hoạt một HTTP attempt mới. Kết quả sẽ được chia sẻ/không chia sẻ theo cache owner, không phải do Signals hay NgRx tự động làm HTTP miễn phí.

## 9. Dịch vụ tạo request ID cho cả hai cách

~~~typescript
// shared/request-ids.service.ts
import { Injectable } from '@angular/core';

@Injectable({ providedIn: 'root' })
export class RequestIds {
  private nextNumber = 0;

  next(): string {
    this.nextNumber += 1;
    return 'course-request-' + this.nextNumber;
  }
}
~~~

Trong một browser app instance, ID tăng dần này đủ để **phân biệt các request đồng thời của lab**. Nó không phải globally unique ID trên mọi browser tab/server process. Đối với các workflow có nhiều producers hoặc cần correlation cross-tab/backend, dùng request-ID provider phù hợp (UUID/request metadata) và revision authoritative.

## 10. Phương án A: service Angular Signals

Service giữ một `WritableSignal<CatalogueState>` tư nhân, expose **readonly Signal** ra page. Mọi thay đổi domain đi qua `evolve`. Một Subject chỉ mang **request intents**; nó không phải nơi lưu current state.

~~~typescript
// signals/signals-catalogue.service.ts
import {
  DestroyRef, Injectable, computed, inject, signal
} from '@angular/core';
import {
  takeUntilDestroyed
} from '@angular/core/rxjs-interop';
import {
  Subject, catchError, map, of, switchMap, takeUntil
} from 'rxjs';
import {
  CatalogueEvent, CatalogueState, LoadMode,
  initialCatalogueState
} from '../shared/catalogue.model';
import { evolve } from '../shared/catalogue.transition';
import { CatalogueApi } from '../shared/catalogue.api';
import { RequestIds } from '../shared/request-ids.service';

type LoadRequested = Extract<
  CatalogueEvent, { type: 'loadRequested' }
>;

@Injectable()
export class SignalsCatalogueService {
  private readonly api = inject(CatalogueApi);
  private readonly ids = inject(RequestIds);
  private readonly destroyRef = inject(DestroyRef);
  private readonly requests$ = new Subject<LoadRequested>();
  private readonly cancelPending$ = new Subject<void>();
  private readonly stateSource =
    signal<CatalogueState>(initialCatalogueState);

  readonly state = this.stateSource.asReadonly();
  readonly courses = computed(() => this.state().courses);
  readonly isLoading = computed(
    () => this.state().phase === 'loading'
  );
  readonly selectedCourse = computed(() => {
    const snapshot = this.state();
    return snapshot.courses.find(
      course => course.id === snapshot.selectedId
    ) ?? null;
  });

  constructor() {
    this.requests$.pipe(
      switchMap(request =>
        this.api.search(request.query).pipe(
          map(courses => ({
            type: 'loadSucceeded' as const,
            requestId: request.requestId,
            courses
          })),
          catchError(() => of({
            type: 'loadFailed' as const,
            requestId: request.requestId,
            message: 'Không tải được khóa học.'
          })),
          takeUntil(this.cancelPending$)
        )
      ),
      takeUntilDestroyed(this.destroyRef)
    ).subscribe(result => {
      this.stateSource.update(current =>
        evolve(current, result)
      );
    });
  }

  search(query: string): void {
    this.load(query, 'search');
  }

  refresh(): void {
    this.load(this.state().query, 'refresh');
  }

  select(id: string | null): void {
    this.stateSource.update(current =>
      evolve(current, { type: 'courseSelected', id })
    );
  }

  reset(): void {
    // Reset hủy inner GET hiện hành, rồi commit state idle.
    // requestId guard vẫn bảo vệ callback ngoài pipeline.
    this.cancelPending$.next();
    this.stateSource.update(current =>
      evolve(current, { type: 'reset' })
    );
  }

  private load(query: string, mode: LoadMode): void {
    const request: LoadRequested = {
      type: 'loadRequested',
      query: query.trim(),
      mode,
      requestId: this.ids.next()
    };

    // Commit loading trước khi HTTP bắt đầu.
    this.stateSource.update(current =>
      evolve(current, request)
    );

    // Subject emit đồng bộ. switchMap sẽ unsubscribe GET cũ,
    // rồi subscribe GET mới trong cùng pipeline.
    this.requests$.next(request);
  }
}
~~~

### Phân tích từng quyết định

1. **Một state source:** `stateSource` là writable nhưng private; consumer không thể gọi `set` để bỏ qua invariant.
2. **Pure transition:** service không tự sửa từng field `courses/selectedId/error`; mọi action đi qua `evolve`.
3. **Current state vs event stream:** `signal` giữ snapshot cuối, `requests$` truyền intent tải mới. Không dùng `effect` để “phát request mỗi khi state đổi”.
4. **HTTP và lỗi:** `catchError` nằm trong **inner Observable** của `switchMap`, do đó một lỗi 503 không làm chết `requests$`.
5. **Hủy:** `switchMap` unsubscribe request cũ khi có request mới; `takeUntil(cancelPending$)` hủy GET khi Reset; `takeUntilDestroyed` sau `switchMap` dọn inner hiện hành khi service owner bị destroy.
6. **Stale result:** `evolve` so `requestId` ở điểm ghi, chặn callback không còn quyền cập nhật.
7. **Snapshot derivation:** `selectedCourse` là computed; không lưu một writable copy của Course đã chọn.

**Giới hạn:** `stateSource.asReadonly()` chỉ giới hạn quyền ghi qua API Signal, không deep-freeze object/array bên trong. Data adapter và pure transition giữ immutable updates; consumers cũng phải tôn trọng `readonly` và không mutate nested records.

### Vì sao không đặt service này `providedIn:'root'`?

Trong lab, Catalogue chỉ cần một service **riêng cho mỗi page instance**. Vì vậy `@Injectable()` không khai báo root và **container component sẽ đặt nó trong `providers`**. Nếu đổi sang root provider, hai page instances có thể chia sẻ query/selection/error không mong muốn. Đây là lựa chọn ownership, không phải giới hạn kỹ thuật của Signals.

## 11. Component giao diện dùng chung cho cả hai phương án

Muốn so sánh công bằng, tránh hai template hoàn toàn khác nhau. Tạo một component nhận **snapshot readonly** và phát intents; nó không biết state đến từ Signal service hay NgRx.

~~~typescript
// shared/catalogue-view.component.ts
import {
  ChangeDetectionStrategy, Component,
  computed, input, output
} from '@angular/core';
import { CatalogueState } from './catalogue.model';

@Component({
  selector: 'app-catalogue-view',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <section>
      <form (submit)="onSubmit($event, queryBox.value)">
        <label for="course-query">Từ khóa</label>
        <input
          #queryBox
          id="course-query"
          [value]="snapshot().query"
          autocomplete="off"
        />
        <button type="submit">Tìm kiếm</button>
      </form>

      <button
        type="button"
        (click)="refreshClicked.emit()"
      >
        Tải lại
      </button>

      @if (snapshot().phase === 'loading') {
        <p role="status">Đang tải...</p>
      }
      @if (snapshot().phase === 'error') {
        <p role="alert">{{ snapshot().error }}</p>
      }
      @if (snapshot().phase === 'idle') {
        <p>Chưa thực hiện tìm kiếm.</p>
      }

      <p data-testid="query">
        Query đã submit: {{ snapshot().query }}
      </p>
      <p data-testid="count">
        {{ snapshot().courses.length }} khóa học
      </p>

      @if (snapshot().phase === 'error' &&
           snapshot().courses.length > 0) {
        <p>Dữ liệu bên dưới là từ lần tải trước.</p>
      }

      <ul>
        @for (course of snapshot().courses; track course.id) {
          <li [attr.data-course-id]="course.id">
            <button
              type="button"
              (click)="courseSelected.emit(course.id)"
            >
              {{ course.title }} (v{{ course.revision }})
            </button>
          </li>
        }
      </ul>

      <p data-testid="selected">
        Đang chọn: {{ selectedCourse()?.title ?? '(none)' }}
      </p>
    </section>
  `
})
export class CatalogueViewComponent {
  readonly snapshot = input.required<CatalogueState>();
  readonly searchSubmitted = output<string>();
  readonly refreshClicked = output<void>();
  readonly courseSelected = output<string>();

  readonly selectedCourse = computed(() => {
    const state = this.snapshot();
    return state.courses.find(
      course => course.id === state.selectedId
    ) ?? null;
  });

  onSubmit(event: Event, query: string): void {
    event.preventDefault();
    this.searchSubmitted.emit(query);
  }
}
~~~

**Quan trọng với query draft:** user có thể nhập text trong DOM input nhưng chỉ submit mới thay `snapshot().query`. Đây là policy của lab nhằm phân biệt **draft input** với **committed search query** và tránh phát GET mỗi phím gõ. Nếu muốn search-as-you-type, thêm debounce/cancellation theo yêu cầu và áp vào **cả hai cách**.

**Mức độ tương đương:** bản Signals và NgRx dùng chính `CatalogueViewComponent`; Angular `@for track course.id` giữ DOM identity theo Course ID, còn version/title mới vẫn được render khi data đổi.

## 12. Container cho service Signals

~~~typescript
// signals/signals-catalogue-page.component.ts
import {
  ChangeDetectionStrategy, Component, inject
} from '@angular/core';
import {
  CatalogueViewComponent
} from '../shared/catalogue-view.component';
import {
  SignalsCatalogueService
} from './signals-catalogue.service';

@Component({
  selector: 'app-signals-catalogue-page',
  standalone: true,
  imports: [CatalogueViewComponent],
  providers: [SignalsCatalogueService],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <app-catalogue-view
      [snapshot]="catalogue.state()"
      (searchSubmitted)="catalogue.search($event)"
      (refreshClicked)="catalogue.refresh()"
      (courseSelected)="catalogue.select($event)"
    />
  `
})
export class SignalsCataloguePageComponent {
  readonly catalogue = inject(SignalsCatalogueService);
}
~~~

Hai instances của `SignalsCataloguePageComponent` nhận hai `SignalsCatalogueService` instances khác nhau. Cùng một singleton `CatalogueApi` có thể được inject mà không có shared local UI state. HTTP attempts do mỗi service phát vẫn độc lập trừ khi service/API chủ động cấu hình cache/shared request.

### Đường đi khi user nhấn Tìm kiếm

~~~mermaid
sequenceDiagram
    participant UI as CatalogueView
    participant S as SignalsService
    participant R as RxJS requests$
    participant H as HttpClient
    UI->>S: search(" Angular ")
    S->>S: evolve(loadRequested, query="Angular")
    S->>R: next(loadRequested r1)
    R->>H: GET /api/courses?q=Angular
    H-->>R: Course[]
    R-->>S: loadSucceeded(r1)
    S->>S: evolve(success) -> state.set via update
    S-->>UI: state Signal mới
~~~

Khi một intent mới đến, `switchMap` unsubscribe inner request trước đó trong cùng pipeline. Result cũ đã phát tới một writer ngoài pipeline vẫn cần guard tại `evolve`.

## 13. Những điều service Signals **không** tự giải quyết

Signals không phải hệ thống:

- Tự hủy request cũ khi một input mới xuất hiện; chính `switchMap`/cancellation policy thực hiện.
- Tự kiểm tra schema của JSON trả về; adapter kiểm tra.
- Tự ngăn state mutation vào object lồng nhau; cần immutable contract.
- Tự tạo transaction hoặc concurrency control ở server.
- Tự ghi lại mọi event; `computed/effect` không thay thế action/event history.
- Tự chia sẻ state giữa route/component instances; provider scope quyết định owner.
- Tự persist state qua reload; cần persistence policy nếu có yêu cầu.

Một service Signals có thể vừa ngắn gọn vừa khó debug nếu tất cả side effects nằm rải rác trong `effect`, component callbacks và manual subscriptions. Tách state transition và HTTP stream như ví dụ giúp giữ cấu trúc rõ ngay cả khi chưa dùng NgRx.

## 14. Phương án B: định nghĩa NgRx Actions

NgRx làm rõ ranh giới **intent** và **outcome** bằng action. Dùng `createActionGroup` để tránh các event types lặp, đồng thời giữ nguyên payload của `CatalogueEvent`.

~~~typescript
// ngrx/catalogue.actions.ts
import {
  createActionGroup, emptyProps, props
} from '@ngrx/store';
import {
  Course, LoadMode
} from '../shared/catalogue.model';

export const LabCatalogueActions = createActionGroup({
  source: 'Catalogue Lab Page',
  events: {
    'Load Requested': props<{
      query: string;
      mode: LoadMode;
      requestId: string;
    }>(),
    'Course Selected': props<{ id: string | null }>(),
    'Reset': emptyProps()
  }
});

export const LabCatalogueApiActions = createActionGroup({
  source: 'Catalogue Lab API',
  events: {
    'Load Succeeded': props<{
      requestId: string;
      courses: readonly Course[];
    }>(),
    'Load Failed': props<{
      requestId: string;
      message: string;
    }>()
  }
});
~~~

Ở đây `Load Requested` là lệnh của page; `Load Succeeded/Failed` là kết quả của API. Không dispatch success khi mới bắt đầu HTTP. Một click Refresh với cùng query vẫn phát **một action mới** vì đó là intent, không phải một snapshot filter thừa.

### Tại sao cho requestId vào action?

Request ID là correlation giữa Started và terminal outcome. Nó cũng giúp:

- Reducer từ chối kết quả cũ.
- DevTools hiển thị một timeline dễ truy.
- Test xác minh A1/B/A2 không bị nhầm dù query quay lại giá trị cũ.
- Tách business state consistency khỏi khả năng HTTP thực sự hỗ trợ abort.

Không dùng query string làm request ID: hai lần tải query `'angular'` có thể xảy ra ở hai thời điểm khác nhau với dữ liệu server khác nhau.

## 15. NgRx Reducer dùng **cùng pure transition**

~~~typescript
// ngrx/catalogue.reducer.ts
import { createReducer, on } from '@ngrx/store';
import {
  CatalogueState, initialCatalogueState
} from '../shared/catalogue.model';
import { evolve } from '../shared/catalogue.transition';
import {
  LabCatalogueActions,
  LabCatalogueApiActions
} from './catalogue.actions';

export const labCatalogueReducer = createReducer(
  initialCatalogueState,

  on(LabCatalogueActions.loadRequested,
    (state, { query, mode, requestId }): CatalogueState =>
      evolve(state, {
        type: 'loadRequested', query, mode, requestId
      })
  ),

  on(LabCatalogueApiActions.loadSucceeded,
    (state, { requestId, courses }): CatalogueState =>
      evolve(state, {
        type: 'loadSucceeded', requestId, courses
      })
  ),

  on(LabCatalogueApiActions.loadFailed,
    (state, { requestId, message }): CatalogueState =>
      evolve(state, {
        type: 'loadFailed', requestId, message
      })
  ),

  on(LabCatalogueActions.courseSelected,
    (state, { id }): CatalogueState =>
      evolve(state, { type: 'courseSelected', id })
  ),

  on(LabCatalogueActions.reset,
    (state): CatalogueState =>
      evolve(state, { type: 'reset' })
  )
);
~~~

**Không viết hai business reducers khác nhau để so sánh**: dùng `evolve` ở cả service Signals và NgRx là cách kiểm soát biến số. Sau này, nếu production team chọn hẳn NgRx, có thể chuyển code pure transition vào reducer mà vẫn phải giữ những tests tương đương.

### Reducer trong NgRx có gì khác Signal update?

- Reducer nhận **state + action** và trả state mới, hoàn toàn synchronous/thuần.
- `Store` sở hữu state, với selector để đọc; component **không gọi `set`** lên Store.
- NgRx Effects quan sát `Actions` và tạo side effects, còn reducer không gọi HTTP.
- Same state reference khi no-op giúp memoized selector tránh computation thừa.

`evolve` đã giữ đúng `return state` khi result stale hoặc selection invalid, và tạo object mới cho transition hợp lệ; do đó cả hai implementations có tương đương về reference semantics tại boundary này.

## 16. NgRx Selectors: derived state bằng memoization

~~~typescript
// ngrx/catalogue.selectors.ts
import {
  createFeatureSelector, createSelector
} from '@ngrx/store';
import {
  CatalogueState
} from '../shared/catalogue.model';

export const selectLabCatalogue =
  createFeatureSelector<CatalogueState>('labCatalogue');

export const selectCourses = createSelector(
  selectLabCatalogue,
  state => state.courses
);

export const selectSelectedId = createSelector(
  selectLabCatalogue,
  state => state.selectedId
);

export const selectPhase = createSelector(
  selectLabCatalogue,
  state => state.phase
);

export const selectQuery = createSelector(
  selectLabCatalogue,
  state => state.query
);

export const selectSelectedCourse = createSelector(
  selectCourses,
  selectSelectedId,
  (courses, id) =>
    courses.find(course => course.id === id) ?? null
);

export const selectCourseCount = createSelector(
  selectCourses,
  courses => courses.length
);

export const selectIsLoading = createSelector(
  selectPhase,
  phase => phase === 'loading'
);
~~~

`selectSelectedCourse` ở đây tương ứng với `computed selectedCourse` của service Signals. Cả hai đọc **canonical courses và selectedId**, không lưu writable `selectedCourse` riêng. NgRx selector được memoize dựa trên input references/values; Signals computed theo dependency tracking và equality tương ứng.

### Input selector hẹp vs toàn feature

Nếu một selector tốn kém chỉ phụ thuộc `courses`, nên đọc `selectCourses` thay vì `selectLabCatalogue` và lọc trong projector mỗi khi `phase` đổi. Điều này tránh recomputation không liên quan, giống như việc chỉ đọc slice Signal liên quan thay vì root object rộng.

**Không kết luận bằng một biến:** một NgRx action không mặc nhiên khiến mọi selector projector chạy, và một Signal `set` không mặc nhiên khiến toàn DOM bị tạo lại. Dùng instrumentation ở đúng tầng khi so hiệu năng.

## 17. NgRx Effects: cùng HTTP nhưng tách side effects khỏi reducer

~~~typescript
// ngrx/catalogue.effects.ts
import { inject } from '@angular/core';
import {
  Actions, createEffect, ofType
} from '@ngrx/effects';
import {
  catchError, map, of, switchMap, takeUntil
} from 'rxjs';
import { CatalogueApi } from '../shared/catalogue.api';
import {
  LabCatalogueActions,
  LabCatalogueApiActions
} from './catalogue.actions';

export const loadLabCatalogueEffect = createEffect(
  (
    actions$ = inject(Actions),
    api = inject(CatalogueApi)
  ) =>
    actions$.pipe(
      ofType(LabCatalogueActions.loadRequested),
      switchMap(({ query, requestId }) =>
        api.search(query.trim()).pipe(
          map(courses =>
            LabCatalogueApiActions.loadSucceeded({
              requestId,
              courses
            })
          ),
          catchError(() =>
            of(LabCatalogueApiActions.loadFailed({
              requestId,
              message: 'Không tải được khóa học.'
            }))
          ),
          // Reset action cắt inner GET hiện hành.
          takeUntil(actions$.pipe(
            ofType(LabCatalogueActions.reset)
          ))
        )
      )
    ),
  { functional: true }
);
~~~

### Vì sao không catchError ở outer?

~~~typescript
// PHẢN VÍ DỤ:
actions$.pipe(
  ofType(LabCatalogueActions.loadRequested),
  switchMap(action => api.search(action.query)),
  catchError(() => of(LabCatalogueApiActions.loadFailed({
    requestId: 'unknown',
    message: 'error'
  })))
);
~~~

Nếu outer `catchError` chuyển lỗi thành một Observable hoàn tất, **Effect source có thể kết thúc**, làm các lần Search/Refresh sau không còn được xử lý theo mong đợi. Trong bản đúng, mỗi HTTP error được map thành `Load Failed` **bên trong `switchMap`**, action stream sống tiếp. Request ID của failure cũng chính xác.

### Câu hỏi concurrency

Với endpoint **GET latest-only**, `switchMap` phù hợp: khi request mới tới, request cũ bị unsubscribe. Nếu operation là POST tạo Course cần thực hiện cho mọi click, `switchMap` có thể bỏ attempt trước và vẫn không rollback backend; khi ấy phải chọn `concatMap`, `exhaustMap` hay `mergeMap` theo nghiệp vụ, kèm idempotency/version policy. **Không chọn operator chỉ vì “đang dùng NgRx”.**

## 18. Container NgRx dùng đúng View component đã tạo

~~~typescript
// ngrx/ngrx-catalogue-page.component.ts
import {
  ChangeDetectionStrategy, Component, inject
} from '@angular/core';
import { Store } from '@ngrx/store';
import {
  CatalogueViewComponent
} from '../shared/catalogue-view.component';
import { LoadMode } from '../shared/catalogue.model';
import { RequestIds } from '../shared/request-ids.service';
import {
  LabCatalogueActions
} from './catalogue.actions';
import {
  selectLabCatalogue
} from './catalogue.selectors';

@Component({
  selector: 'app-ngrx-catalogue-page',
  standalone: true,
  imports: [CatalogueViewComponent],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <app-catalogue-view
      [snapshot]="state()"
      (searchSubmitted)="search($event)"
      (refreshClicked)="refresh()"
      (courseSelected)="select($event)"
    />
  `
})
export class NgrxCataloguePageComponent {
  private readonly store = inject(Store);
  private readonly ids = inject(RequestIds);

  readonly state = this.store.selectSignal(selectLabCatalogue);

  search(query: string): void {
    this.dispatchLoad(query, 'search');
  }

  refresh(): void {
    this.dispatchLoad(this.state().query, 'refresh');
  }

  select(id: string): void {
    this.store.dispatch(LabCatalogueActions.courseSelected({
      id
    }));
  }

  private dispatchLoad(query: string, mode: LoadMode): void {
    this.store.dispatch(LabCatalogueActions.loadRequested({
      query: query.trim(),
      mode,
      requestId: this.ids.next()
    }));
  }
}
~~~

**Điểm khác với service Signals:** container NgRx không tạo Subject riêng và không cập nhật state trực tiếp; nó dispatch actions. Container cũng không subscribe Observable thủ công: `selectSignal` cung cấp Signal view của selector; Angular template đọc state và cập nhật phù hợp.

### Timeline khi user bấm Tải lại

~~~mermaid
sequenceDiagram
    participant UI as CatalogueView
    participant C as NgRx Container
    participant S as Store/Reducer
    participant E as Effects
    participant H as HttpClient
    UI->>C: refreshClicked
    C->>S: dispatch Load Requested(r2, refresh)
    S->>S: evolve -> loading, giữ courses
    S-->>C: selectLabCatalogue phát snapshot mới
    C-->>UI: loading + dữ liệu cũ
    S->>E: Actions stream
    E->>H: GET q hiện tại
    H-->>E: Course[]
    E->>S: dispatch Load Succeeded(r2)
    S->>S: evolve -> ready + list mới
    S-->>UI: selector/Signal state mới
~~~

Đối với NgRx, action DevTools có thể trình bày timeline `Load Requested → Load Succeeded/Failed`. Đối với Signals service, muốn timeline tương đương phải instrument methods/requests/result events hoặc dùng logs có cấu trúc. **DevTools là lợi thế quan sát**, nhưng không đủ lý do đưa mọi hover/focus/form dirty state lên global Store.

## 19. Đăng ký dependencies đúng phạm vi

Trong một standalone Angular app có thể register NgRx như sau (trong root app configuration):

~~~typescript
// app.config.ts — phần liên quan lab
import { ApplicationConfig } from '@angular/core';
import { provideHttpClient } from '@angular/common/http';
import { provideStore } from '@ngrx/store';
import { provideEffects } from '@ngrx/effects';
import {
  labCatalogueReducer
} from './course-lab/ngrx/catalogue.reducer';
import {
  loadLabCatalogueEffect
} from './course-lab/ngrx/catalogue.effects';

export const appConfig: ApplicationConfig = {
  providers: [
    provideHttpClient(),
    provideStore({ labCatalogue: labCatalogueReducer }),
    provideEffects(loadLabCatalogueEffect)
  ]
};
~~~

**Không cần** register `SignalsCatalogueService` ở root: container Signals đã có `providers:[SignalsCatalogueService]`. `CatalogueApi` và `RequestIds` dùng `providedIn:'root'`, được cả hai cách sử dụng.

Nếu ứng dụng đã đăng ký Store/Effects trong một cấu hình khác, không thêm `provideStore` lần nữa một cách tùy tiện. Với lazy feature có route provider, NgRx có các API `provideState`/`provideEffects` để đăng ký theo feature scope; cần xem kỹ lifecycle state registration và số lần Effect được cung cấp để tránh duplicate HTTP requests.

### Lưu ý khi để hai implementations cùng xuất hiện

Trong bài lab có thể mở hai route demo độc lập **để so sánh UI**, nhưng không nên để cả hai tự động xử lý một global action namespace giống nhau rồi gọi GET hai lần. Phương án Signals có Subject riêng và NgRx có Actions riêng trong ví dụ này; test behavior độc lập. Nếu triển khai feature thật, **chọn một source of truth** hoặc xây migration adapter một chiều, không đồng bộ hai writable states bằng vòng Effects.

## 20. Tóm tắt code mapping

| Nhu cầu | Signals service | NgRx |
| --- | --- | --- |
| State source | `signal<CatalogueState>` private | Feature Store/reducer |
| Đọc state | `state.asReadonly()` | `Store.selectSignal(selector)` |
| Derived selected Course | `computed` | `createSelector` |
| Event từ page | Method `search/refresh/select` | `dispatch(action)` |
| Khởi động GET | Subject + `switchMap` | Actions + Effect `switchMap` |
| Success/failure | `state.update(evolve)` | Result action + reducer `evolve` |
| Request correlation | `activeRequestId` | Cùng field `activeRequestId` |
| Hủy GET cũ | `switchMap` | `switchMap` |
| Destroy owner | `takeUntilDestroyed` sau inner | Scope Effects/Store đã register |
| Hỗ trợ DevTools actions | Cần instrument hoặc tool riêng | NgRx Store DevTools |
| Share giữa routes | Cần đổi service/provider scope | Thường dùng shared feature Store |
| Test domain | Pure transition tests | **Chung** pure transition tests |
| Test HTTP | HttpTestingController | HttpTestingController |

Đây là bảng **đặc điểm của hai bản triển khai trong lab**, không phải một tuyên bố rằng Signals không thể dùng global scope, NgRx không thể dùng route scope, hay một bên luôn nhanh hơn. Sự khác biệt thực tế được quyết định bởi **thiết kế ownership và tooling**.

## 21. Pure transition tests: chuẩn vàng dùng cho cả hai

Trước khi thử Angular TestBed, kiểm tra trực tiếp `evolve`. Một test ở tầng này **không phụ thuộc** Effect scheduler, HTTP hay DOM.

~~~typescript
// tests/catalogue.transition.spec.ts
import {
  CatalogueState, FIXTURE_COURSES,
  initialCatalogueState
} from '../shared/catalogue.model';
import {
  assertInvariant, evolve, validCourses
} from '../shared/catalogue.transition';

describe('Shared Catalogue transitions', () => {
  it('search mới xóa list cũ; refresh giữ list cùng query', () => {
    const ready: CatalogueState = {
      query: 'angular',
      courses: FIXTURE_COURSES,
      selectedId: 'C-101',
      phase: 'ready',
      activeRequestId: null,
      error: null
    };

    const refreshing = evolve(ready, {
      type: 'loadRequested',
      query: 'angular',
      mode: 'refresh',
      requestId: 'r1'
    });
    expect(refreshing.phase).toBe('loading');
    expect(refreshing.courses).toBe(ready.courses);
    expect(refreshing.selectedId).toBe('C-101');
    assertInvariant(refreshing);

    const searching = evolve(ready, {
      type: 'loadRequested',
      query: 'rxjs',
      mode: 'search',
      requestId: 'r2'
    });
    expect(searching.query).toBe('rxjs');
    expect(searching.courses).toEqual([]);
    expect(searching.selectedId).toBeNull();
    expect(searching.activeRequestId).toBe('r2');
    expect(ready.courses).toBe(FIXTURE_COURSES);
    assertInvariant(searching);
  });

  it('success giữ selection nếu ID còn; xóa nếu mất', () => {
    const ready: CatalogueState = {
      query: 'rxjs',
      courses: FIXTURE_COURSES,
      selectedId: 'C-102',
      phase: 'ready',
      activeRequestId: null,
      error: null
    };

    const started = evolve(ready, {
      type: 'loadRequested',
      query: 'rxjs',
      mode: 'refresh',
      requestId: 'r1'
    });
    const stillThere = evolve(started, {
      type: 'loadSucceeded',
      requestId: 'r1',
      courses: [
        { id: 'C-102', title: 'RxJS Patterns v2', revision: 4 }
      ]
    });
    expect(stillThere.selectedId).toBe('C-102');
    expect(stillThere.courses[0].revision).toBe(4);
    expect(stillThere.phase).toBe('ready');

    const restarted = evolve(stillThere, {
      type: 'loadRequested',
      query: 'rxjs',
      mode: 'refresh',
      requestId: 'r2'
    });
    const vanished = evolve(restarted, {
      type: 'loadSucceeded',
      requestId: 'r2',
      courses: []
    });
    expect(vanished.courses).toEqual([]);
    expect(vanished.selectedId).toBeNull();
    expect(vanished.phase).toBe('ready');
    assertInvariant(vanished);
  });

  it('response stale và terminal lặp không tạo state mới', () => {
    let state = evolve(initialCatalogueState, {
      type: 'loadRequested',
      query: 'angular',
      mode: 'search',
      requestId: 'r1'
    });
    state = evolve(state, {
      type: 'loadRequested',
      query: 'rxjs',
      mode: 'search',
      requestId: 'r2'
    });
    const awaitingR2 = state;

    state = evolve(state, {
      type: 'loadSucceeded',
      requestId: 'r1',
      courses: FIXTURE_COURSES
    });
    expect(state).toBe(awaitingR2);
    expect(state.query).toBe('rxjs');

    state = evolve(state, {
      type: 'loadFailed',
      requestId: 'r2',
      message: 'HTTP 503'
    });
    expect(state.phase).toBe('error');
    expect(state.activeRequestId).toBeNull();
    const terminal = state;

    state = evolve(state, {
      type: 'loadSucceeded',
      requestId: 'r2',
      courses: FIXTURE_COURSES
    });
    expect(state).toBe(terminal);
    assertInvariant(state);
  });

  it('selection invalid là no-op; Course dữ liệu sai bị từ chối', () => {
    const state: CatalogueState = {
      query: 'angular',
      courses: FIXTURE_COURSES,
      selectedId: 'C-101',
      phase: 'ready',
      activeRequestId: null,
      error: null
    };
    expect(evolve(state, {
      type: 'courseSelected', id: 'NOT-FOUND'
    })).toBe(state);

    expect(validCourses([
      { id: 'DUP', title: 'A', revision: 1 },
      { id: 'DUP', title: 'B', revision: 2 }
    ])).toBeFalse();
    expect(() => evolve(
      { ...state, phase: 'loading', activeRequestId: 'r3' },
      {
        type: 'loadSucceeded',
        requestId: 'r3',
        courses: [
          { id: 'DUP', title: 'A', revision: 1 },
          { id: 'DUP', title: 'B', revision: 2 }
        ]
      }
    )).toThrowError(/không hợp lệ/);
  });
});
~~~

### Ý nghĩa các assertions

`toBe` kiểm tra **reference identity** (đặc biệt no-op/stale), còn `toEqual` kiểm tra **nội dung**. Dùng cả hai để tránh clone giả hoặc mutation. Pure test không cần chờ Effect/`detectChanges`, vì `evolve` là hàm đồng bộ.

## 22. Dùng một contract driver để test hai implementations

Thay vì copy toàn bộ HTTP test thành hai versions dễ lệch, định nghĩa adapter tối thiểu:

~~~typescript
// tests/catalogue.contract.ts
import {
  HttpTestingController
} from '@angular/common/http/testing';
import {
  CatalogueState, Course
} from '../shared/catalogue.model';
import {
  assertInvariant
} from '../shared/catalogue.transition';

export interface CatalogueDriver {
  readonly read: () => CatalogueState;
  readonly search: (query: string) => void;
  readonly refresh: () => void;
  readonly select: (id: string) => void;
  readonly reset: () => void;
}

function findCourseRequest(
  http: HttpTestingController,
  query: string
) {
  return http.expectOne(request =>
    request.method === 'GET' &&
    request.url === '/api/courses' &&
    request.params.get('q') === query
  );
}

export function verifyCatalogueContract(
  driver: CatalogueDriver,
  http: HttpTestingController
): void {
  // 1. Search A.
  driver.search(' angular ');
  expect(driver.read().query).toBe('angular');
  expect(driver.read().phase).toBe('loading');
  const requestA = findCourseRequest(http, 'angular');
  assertInvariant(driver.read());

  // 2. Search B khi A đang pending.
  driver.search('rxjs');
  expect(requestA.cancelled).toBeTrue();
  expect(driver.read().query).toBe('rxjs');
  expect(driver.read().courses).toEqual([]);
  const requestB = findCourseRequest(http, 'rxjs');
  assertInvariant(driver.read());

  // 3. B success; selection hợp lệ.
  const resultB: readonly Course[] = [{
    id: 'C-102', title: 'RxJS Patterns', revision: 3
  }];
  requestB.flush(resultB);
  expect(driver.read().phase).toBe('ready');
  expect(driver.read().courses).toEqual(resultB);
  driver.select('C-102');
  expect(driver.read().selectedId).toBe('C-102');
  assertInvariant(driver.read());

  // 4. Refresh cùng query: giữ list trong lúc tải.
  const beforeRefreshCourses = driver.read().courses;
  driver.refresh();
  expect(driver.read().phase).toBe('loading');
  expect(driver.read().courses).toBe(beforeRefreshCourses);
  expect(driver.read().selectedId).toBe('C-102');
  const refresh1 = findCourseRequest(http, 'rxjs');
  refresh1.flush([]);
  expect(driver.read().phase).toBe('ready');
  expect(driver.read().courses).toEqual([]);
  expect(driver.read().selectedId).toBeNull();
  assertInvariant(driver.read());

  // 5. Lỗi HTTP không làm intent stream chết.
  driver.refresh();
  findCourseRequest(http, 'rxjs').flush(
    'Service Unavailable',
    { status: 503, statusText: 'Service Unavailable' }
  );
  expect(driver.read().phase).toBe('error');
  expect(driver.read().error).not.toBeNull();
  expect(driver.read().activeRequestId).toBeNull();
  assertInvariant(driver.read());

  // 6. Retry/Refresh sau error vẫn thành công.
  driver.refresh();
  findCourseRequest(http, 'rxjs').flush(resultB);
  expect(driver.read().phase).toBe('ready');
  expect(driver.read().error).toBeNull();
  expect(driver.read().courses).toEqual(resultB);
  assertInvariant(driver.read());

  // 7. Không chấp nhận ID không nằm trong result list.
  const beforeInvalidSelection = driver.read();
  driver.select('MISSING');
  expect(driver.read()).toBe(beforeInvalidSelection);

  // 8. Reset khi có GET pending phải hủy request, không
  // chỉ bỏ response tại reducer.
  driver.refresh();
  const last = findCourseRequest(http, 'rxjs');
  expect(driver.read().phase).toBe('loading');
  driver.reset();
  expect(last.cancelled).toBeTrue();
  expect(driver.read().phase).toBe('idle');
  expect(driver.read().activeRequestId).toBeNull();
  expect(driver.read().courses).toEqual([]);
  assertInvariant(driver.read());

  http.verify({ ignoreCancelled: true });
}
~~~

**Tại sao helper này hữu ích?** Nó không biết state nằm trong Signal hay Store; chỉ cần bốn khả năng `read/search/refresh/select`. Khi semantics của hai bản khác nhau, **cùng assertion** sẽ fail, thay vì hai bài test được viết với kỳ vọng khác nhau để che sai lệch.

### Cảnh báo về `HttpTestingController`

`TestRequest.cancelled` xác minh unsubscribe trong Angular HTTP testing backend. Điều này **không chứng minh** server production đã dừng xử lý request hoặc rollback side effects. Hơn nữa, `http.verify({ ignoreCancelled: true })` bỏ qua những request đã được match/canceled hợp lệ theo test; không nên dùng nó để che những pending requests không mong muốn.

## 23. Chạy contract cho service Signals

~~~typescript
// tests/signals-catalogue.spec.ts
import { provideHttpClient } from '@angular/common/http';
import {
  HttpTestingController, provideHttpClientTesting
} from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import {
  SignalsCatalogueService
} from '../signals/signals-catalogue.service';
import {
  verifyCatalogueContract
} from './catalogue.contract';

describe('SignalsCatalogueService contract', () => {
  beforeEach(() => {
    TestBed.configureTestingModule({
      providers: [
        provideHttpClient(),
        provideHttpClientTesting(),
        SignalsCatalogueService
      ]
    });
  });

  it('tuân thủ cùng hành vi Catalogue', () => {
    const service = TestBed.inject(SignalsCatalogueService);
    const http = TestBed.inject(HttpTestingController);

    verifyCatalogueContract({
      read: () => service.state(),
      search: query => service.search(query),
      refresh: () => service.refresh(),
      select: id => service.select(id),
      reset: () => service.reset()
    }, http);
  });
});
~~~

Trong spec này, service được provide tại **TestBed root injector** để tiện test một instance; trong ứng dụng chạy thật, `SignalsCataloguePageComponent` provide service tại **component injector**, nên vòng đời theo page. Test teardown đúng scope sẽ được viết riêng.

## 24. Chạy contract cho NgRx

~~~typescript
// tests/ngrx-catalogue.spec.ts
import { provideHttpClient } from '@angular/common/http';
import {
  HttpTestingController, provideHttpClientTesting
} from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import { Store, provideStore } from '@ngrx/store';
import { provideEffects } from '@ngrx/effects';
import {
  labCatalogueReducer
} from '../ngrx/catalogue.reducer';
import {
  loadLabCatalogueEffect
} from '../ngrx/catalogue.effects';
import {
  selectLabCatalogue
} from '../ngrx/catalogue.selectors';
import {
  LabCatalogueActions
} from '../ngrx/catalogue.actions';
import {
  LoadMode
} from '../shared/catalogue.model';
import {
  RequestIds
} from '../shared/request-ids.service';
import {
  verifyCatalogueContract
} from './catalogue.contract';

describe('NgRx Catalogue contract', () => {
  beforeEach(() => {
    TestBed.configureTestingModule({
      providers: [
        provideStore({ labCatalogue: labCatalogueReducer }),
        provideEffects(loadLabCatalogueEffect),
        provideHttpClient(),
        provideHttpClientTesting()
      ]
    });
  });

  it('tuân thủ cùng hành vi Catalogue', () => {
    const store = TestBed.inject(Store);
    const http = TestBed.inject(HttpTestingController);
    const ids = TestBed.inject(RequestIds);
    const snapshot = store.selectSignal(selectLabCatalogue);

    const dispatchLoad = (
      query: string,
      mode: LoadMode
    ) => store.dispatch(LabCatalogueActions.loadRequested({
      query: query.trim(), mode,
      requestId: ids.next()
    }));

    verifyCatalogueContract({
      read: () => snapshot(),
      search: query => { dispatchLoad(query, 'search'); },
      refresh: () => {
        dispatchLoad(snapshot().query, 'refresh');
      },
      select: id => {
        store.dispatch(LabCatalogueActions.courseSelected({ id }));
      },
      reset: () => {
        store.dispatch(LabCatalogueActions.reset());
      }
    }, http);
  });
});
~~~

**Cấu hình TestBed:** Đăng ký `provideStore` và `provideEffects` đúng một lần trong mỗi test injector. Các phiên bản NgRx/Angular có thể yêu cầu cấu hình Effect registration/testing utilities khác nhau; sử dụng API của phiên bản dự án. Không để một app-level Effect registration sẵn có chạy thêm một instance trong cùng test, vì sẽ gây GET trùng và phá điều kiện so sánh.

### Kết luận từ contract tests

Khi hai test đều đạt, ta đã kiểm chứng **parity về hành vi quan sát được** cho một chuỗi Search → cancel → Success → Select → Refresh → Empty → Failure → Retry. Điều đó **chưa chứng minh** hai implementations tương đương về memory footprint, lifecycle khi route reuse, khả năng multi-page sharing hoặc latency production.

## 25. Bảng timeline expected từ contract

| Bước | Event | Query | Courses | Selection | Phase | Request |
| ---: | --- | --- | --- | --- | --- | --- |
| 0 | Init | `''` | `[]` | null | idle | null |
| 1 | Search A | angular | `[]` | null | loading | rA |
| 2 | Search B, A canceled | rxjs | `[]` | null | loading | rB |
| 3 | B Success | rxjs | C-102 | null | ready | null |
| 4 | Select C-102 | rxjs | C-102 | C-102 | ready | null |
| 5 | Refresh | rxjs | C-102 | C-102 | loading | rR1 |
| 6 | Refresh Success `[]` | rxjs | `[]` | null | ready | null |
| 7 | Refresh | rxjs | `[]` | null | loading | rR2 |
| 8 | HTTP 503 | rxjs | `[]` | null | error | null |
| 9 | Retry/Refresh | rxjs | `[]` | null | loading | rR3 |
| 10 | Success C-102 | rxjs | C-102 | null | ready | null |
| 11 | Select MISSING | rxjs | C-102 | null | ready | null |
| 12 | Refresh lần nữa | rxjs | C-102 | null | loading | rR4 |
| 13 | Reset, hủy rR4 | `''` | `[]` | null | idle | null |

Ký hiệu `rA/rB/rR1/rR2/rR3` trong bảng đại diện **các request IDs khác nhau**, không phải giá trị ID cố định do `RequestIds` nhất thiết tạo. ID được kiểm tra bằng correlation, không dựa trên thứ tự test toàn suite.

## 26. Kiểm tra A → B → A và response cũ đến muộn

`switchMap` unsubscribe A1 khi B bắt đầu, và unsubscribe B khi A2 bắt đầu. Nhưng giả sử callback từ một SDK ngoài pipeline vẫn có thể về sau:

~~~text
t0  Search "angular" requestId=r1
t1  Search "rxjs"    requestId=r2
t2  Search "angular" requestId=r3
t3  SDK result r1 = Course revision 1 (stale)
t4  HTTP result r3 = Course revision 4 (current)
~~~

**Không thể chỉ guard bằng query**: lúc t3, query đã quay lại `angular`, nên so query bằng nhau sẽ nhận nhầm r1. Cần phân biệt **lượt request**:

~~~typescript
it('A1 không được ghi vào A2 dù query giống nhau', () => {
  let state = initialCatalogueState;

  for (const [requestId, query] of [
    ['r1', 'angular'],
    ['r2', 'rxjs'],
    ['r3', 'angular']
  ] as const) {
    state = evolve(state, {
      type: 'loadRequested',
      query,
      mode: 'search',
      requestId
    });
    assertInvariant(state);
  }

  const awaitingR3 = state;
  state = evolve(state, {
    type: 'loadSucceeded',
    requestId: 'r1',
    courses: [{
      id: 'C-101',
      title: 'Angular cũ',
      revision: 1
    }]
  });
  expect(state).toBe(awaitingR3);

  state = evolve(state, {
    type: 'loadSucceeded',
    requestId: 'r3',
    courses: [{
      id: 'C-101',
      title: 'Angular mới',
      revision: 4
    }]
  });

  expect(state.phase).toBe('ready');
  expect(state.courses[0].title).toBe('Angular mới');
  expect(state.courses[0].revision).toBe(4);
  assertInvariant(state);

  // Stale callback r1 sau cả success r3 cũng không ghi.
  const accepted = state;
  state = evolve(state, {
    type: 'loadSucceeded',
    requestId: 'r1',
    courses: [{
      id: 'C-101',
      title: 'Angular cũ',
      revision: 1
    }]
  });
  expect(state).toBe(accepted);
});
~~~

**Giới hạn r1/r3:** Lab chỉ có **một active request** tại một thời điểm. Nếu nhiều operations độc lập chạy song song (ví dụ Course list và Course details), chúng phải có **correlation theo resource/request slot**, không dùng một `activeRequestId` toàn cục cho cả hai request streams. Nếu nhiều writers cùng cập nhật canonical Course revision, còn cần server-authoritative version ordering.

## 27. Lifecycle test A: component-scoped service hủy request

Điểm khác biệt cần nhìn thấy là **phạm vi provider**. Trong bản Signals, một `SignalsCataloguePageComponent` có service riêng; hủy component phải đóng subscription bên trong service.

~~~typescript
// tests/signals-lifecycle.spec.ts
import { provideHttpClient } from '@angular/common/http';
import {
  HttpTestingController,
  provideHttpClientTesting
} from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import {
  SignalsCataloguePageComponent
} from '../signals/signals-catalogue-page.component';

describe('Signals page scope', () => {
  beforeEach(() => {
    TestBed.configureTestingModule({
      imports: [SignalsCataloguePageComponent],
      providers: [
        provideHttpClient(),
        provideHttpClientTesting()
      ]
    });
  });

  it('destroy A chỉ hủy GET thuộc A, không hủy B', () => {
    const http = TestBed.inject(HttpTestingController);
    const a = TestBed.createComponent(SignalsCataloguePageComponent);
    const b = TestBed.createComponent(SignalsCataloguePageComponent);
    a.detectChanges();
    b.detectChanges();

    expect(a.componentInstance.catalogue)
      .not.toBe(b.componentInstance.catalogue);

    a.componentInstance.catalogue.search('angular');
    b.componentInstance.catalogue.search('rxjs');

    const reqA = http.expectOne(request =>
      request.url === '/api/courses' &&
      request.params.get('q') === 'angular'
    );
    const reqB = http.expectOne(request =>
      request.url === '/api/courses' &&
      request.params.get('q') === 'rxjs'
    );

    a.destroy();
    expect(reqA.cancelled).toBeTrue();
    expect(reqB.cancelled).toBeFalse();

    reqB.flush([{
      id: 'C-102',
      title: 'RxJS Patterns',
      revision: 3
    }]);
    expect(b.componentInstance.catalogue.state().phase)
      .toBe('ready');
    expect(b.componentInstance.catalogue.state().query)
      .toBe('rxjs');

    b.destroy();
    http.verify({ ignoreCancelled: true });
  });
});
~~~

**Đừng diễn giải sai:** hai service instances riêng biệt là **policy của lab**. Có thể dùng `providedIn:'root'` Signals service để chia sẻ một state như NgRx; khi ấy destroy một page không nên hủy global request. Lifecycle được quyết định bởi **DI owner**, không phải công nghệ reactivity.

## 28. Lifecycle test B: root NgRx Store/Effects vẫn sống sau page destroy

Nếu Store và Effect được đăng ký ở **application root**, chỉ destroy một page container không có nghĩa global request tự động bị hủy. Đây có thể là điều **mong muốn** nếu dữ liệu được nhiều routes sử dụng.

~~~typescript
// tests/ngrx-lifecycle.spec.ts
import { provideHttpClient } from '@angular/common/http';
import {
  HttpTestingController, provideHttpClientTesting
} from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import { provideStore } from '@ngrx/store';
import { provideEffects } from '@ngrx/effects';
import {
  NgrxCataloguePageComponent
} from '../ngrx/ngrx-catalogue-page.component';
import { labCatalogueReducer } from '../ngrx/catalogue.reducer';
import { loadLabCatalogueEffect } from '../ngrx/catalogue.effects';

it('destroy container không tự hủy GET của root Effect', () => {
  TestBed.configureTestingModule({
    imports: [NgrxCataloguePageComponent],
    providers: [
      provideStore({ labCatalogue: labCatalogueReducer }),
      provideEffects(loadLabCatalogueEffect),
      provideHttpClient(),
      provideHttpClientTesting()
    ]
  });

  const fixture = TestBed.createComponent(
    NgrxCataloguePageComponent
  );
  fixture.detectChanges();
  const http = TestBed.inject(HttpTestingController);

  fixture.componentInstance.search('angular');
  const req = http.expectOne(request =>
    request.url === '/api/courses' &&
    request.params.get('q') === 'angular'
  );

  fixture.destroy();
  expect(req.cancelled).toBeFalse();

  // Root owner vẫn active, request có thể hoàn tất.
  req.flush([{
    id: 'C-101',
    title: 'Angular Signals',
    revision: 1
  }]);
  http.verify();
});
~~~

**Đây không phải leak mặc định.** Root NgRx Effect nhận nhiệm vụ lưu/cache dữ liệu dùng chung nên nó tiếp tục sống sau khi một view biến mất. Nếu nghiệp vụ đòi hủy request khi rời route, cung cấp Effect/feature tại route scope phù hợp hoặc dispatch cancellation action/lắng nghe router lifecycle; **phải thiết kế owner trước**.

### Hai NgRx containers root chia sẻ state

~~~typescript
it('hai root containers đọc cùng query/state', () => {
  TestBed.configureTestingModule({
    imports: [NgrxCataloguePageComponent],
    providers: [
      provideStore({ labCatalogue: labCatalogueReducer }),
      provideEffects(loadLabCatalogueEffect),
      provideHttpClient(),
      provideHttpClientTesting()
    ]
  });

  const a = TestBed.createComponent(NgrxCataloguePageComponent);
  const b = TestBed.createComponent(NgrxCataloguePageComponent);
  a.detectChanges();
  b.detectChanges();

  a.componentInstance.search('angular');
  expect(b.componentInstance.state().query).toBe('angular');

  const http = TestBed.inject(HttpTestingController);
  http.expectOne(request =>
    request.url === '/api/courses' &&
    request.params.get('q') === 'angular'
  ).flush([]);

  a.destroy();
  b.destroy();
  http.verify();
});
~~~

Hai containers chia sẻ global query theo policy của demo NgRx; nếu product cần **hai tabs/panels độc lập trong cùng app**, phải dùng instance-scoped feature state hoặc key theo panel ID. NgRx Store ở root trong một browser app **không tự đồng bộ với Store ở một browser tab khác**; shared canonical backend data cần refetch/realtime sync theo chính sách.

## 29. Kiểm tra DOM theo cùng component view

Vì cả hai containers dùng `CatalogueViewComponent`, test UI chủ yếu cần chứng minh **wiring từ user intent tới adapter**. Một ví dụ cho Signals:

~~~typescript
// tests/signals-ui.spec.ts
import { provideHttpClient } from '@angular/common/http';
import {
  HttpTestingController, provideHttpClientTesting
} from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import {
  SignalsCataloguePageComponent
} from '../signals/signals-catalogue-page.component';

it('form submit gọi Search và DOM hiện Course mới', () => {
  TestBed.configureTestingModule({
    imports: [SignalsCataloguePageComponent],
    providers: [
      provideHttpClient(),
      provideHttpClientTesting()
    ]
  });
  const fixture = TestBed.createComponent(
    SignalsCataloguePageComponent
  );
  fixture.detectChanges();

  const root = fixture.nativeElement as HTMLElement;
  const form = root.querySelector('form')!;
  const input = root.querySelector<HTMLInputElement>(
    'input#course-query'
  )!;
  input.value = ' angular ';
  form.dispatchEvent(new Event('submit', {
    bubbles: true,
    cancelable: true
  }));

  const http = TestBed.inject(HttpTestingController);
  const req = http.expectOne(request =>
    request.url === '/api/courses' &&
    request.params.get('q') === 'angular'
  );
  fixture.detectChanges();
  expect(root.querySelector('[role=status]')?.textContent)
    .toContain('Đang tải');

  req.flush([{
    id: 'C-101', title: 'Angular Signals', revision: 1
  }]);
  fixture.detectChanges();

  expect(
    root.querySelectorAll('li[data-course-id]').length
  ).toBe(1);
  expect(
    root.querySelector('li[data-course-id="C-101"]')
      ?.textContent
  ).toContain('Angular Signals');
  expect(
    root.querySelector('[data-testid=count]')?.textContent
  ).toContain('1 khóa học');

  fixture.destroy();
  http.verify();
});
~~~

Đối với NgRx UI, dùng cùng thao tác `input.value` + `form.dispatchEvent` trên `NgrxCataloguePageComponent` với TestBed providers của NgRx; outcome DOM phải tương đương. Tách một view component chung giúp giảm khả năng sự khác biệt DOM đến từ template chứ không phải state architecture.

### Một bài test thứ hai rất đáng làm

Sau khi render Course ID `C-101`, refresh nhận **cùng ID** nhưng title/revision mới. Assert rằng text đổi thành title mới, và `li` được giữ identity do `@for track course.id`. Điều này bắt comparator chỉ so ID làm stale data và đảm bảo user không mất focus/row local state không cần thiết.

~~~typescript
const before = root.querySelector(
  'li[data-course-id="C-101"]'
);

// Sau khi bấm Refresh + flush response:
// { id:'C-101', title:'Angular Signals 2', revision:2 }
fixture.detectChanges();

const after = root.querySelector(
  'li[data-course-id="C-101"]'
);
expect(after).toBe(before);
expect(after?.textContent).toContain('Angular Signals 2');
~~~

Đoạn cuối là **phần assertion** của test tích hợp cần thêm thao tác Refresh/`flush` tương ứng trước `fixture.detectChanges()`; không tự xem nó là test độc lập có sẵn response.

## 30. So sánh ownership bằng một ma trận quyết định

Tính năng không chỉ cần chạy đúng trong một trang; còn phải trả lời **ai dùng dữ liệu và state cần sống bao lâu**.

| Tình huống | Signals service tại component | NgRx Store tại root |
| --- | --- | --- |
| Một trang Catalogue độc lập | Phù hợp, ít wiring | Phù hợp nhưng có thể nhiều boilerplate |
| Hai pages cần query/selection riêng | Mỗi page có instance riêng | Một global slice sẽ chia sẻ; cần key/route scope nếu muốn tách |
| Nhiều routes cần một canonical Course list | Cần promote service/cache lên shared owner | Shared feature Store hợp lý |
| Hủy pending GET khi page destroy | Tự nhiên nếu service là page-scoped và có teardown | Root Effect không tự hủy; cần route scope/cancel policy |
| Nhiều thành viên team cùng thêm feature logic | Method facade cần quy ước tổ chức | Actions/reducers/selectors/effects cho ranh giới rõ |
| Audit từng business action trong DevTools | Cần event log/instrumentation riêng | Store DevTools theo actions nếu cấu hình |
| Form draft và focus/hover local | Nên giữ trong page/form owner | Không cần đẩy lên global chỉ để “dùng NgRx” |
| Cần share state xuyên browser tabs | Cần backend/SyncChannel/persistence tùy yêu cầu | **Cũng** cần cơ chế ngoài Store |
| Cache dữ liệu có TTL/revalidation | Phải thiết kế policy | Cũng phải thiết kế policy |

**So sánh đúng:** Signals có thể được cung cấp `providedIn:'root'` và share rộng; NgRx feature có thể được route scoped. Bảng mô tả **hai cấu hình cụ thể** trong bài. Không dùng ma trận này làm chứng cứ rằng thư viện nào tự động có behavior mà kiến trúc chưa cấu hình.

## 31. Không đồng nghĩa root scope với “một state cho tất cả users”

Trong browser, root Angular DI/NgRx Store thuộc **một application runtime**. Hai cửa sổ/tab trình duyệt thường có hai instances riêng; việc cả hai gọi cùng backend không làm memory Store tự đồng bộ.

Nếu có yêu cầu **multi-tab sync**, phải quyết định rõ:

- Refetch khi tab quay lại foreground hoặc nhận tín hiệu invalidation.
- WebSocket/SSE/push stream nếu cần cập nhật tức thời.
- Shared storage/BroadcastChannel nếu cần sự kiện cross-tab, nhưng vẫn xem xét nguồn server authoritative và security.
- Cache partition theo user/tenant/permission scope.
- Conflict policy khi hai tabs cùng chỉnh một Course revision.

Không giải quyết bài toán này chỉ bằng cách chọn “NgRx thay vì Signals”; hai phương án đều cần hạ tầng đồng bộ dữ liệu.

## 32. Phân biệt state và event bằng một luồng thao tác

Trong lab, hai hành động khác nhau có thể dùng **cùng query**:

~~~text
Input: user nhập "angular"
Search Submitted("angular")  → request r1
Loading → Ready
Refresh Clicked()            → request r2 vẫn q=angular
Loading → Ready
~~~

Nếu đặt `distinctUntilChanged()` trên toàn bộ command stream chỉ so `query`, lần Refresh thứ hai có thể bị bỏ, vi phạm AC-07. Trong Signals service, `requests$.next(request)` phát cho **mỗi intent**; trong NgRx, `dispatch(loadRequested)` tạo action cho **mỗi intent**. Cả hai đều kiểm soát concurrency bằng `switchMap`.

Nếu muốn **search-as-you-type** thay vì submit:

~~~typescript
// Một nhánh local input events: ví dụ thay thế, không tích hợp
// trực tiếp vào code lab nếu chưa đồng bộ cả hai versions.
const submittedSearch$ = rawInput$.pipe(
  map(value => value.trim()),
  debounceTime(250),
  distinctUntilChanged()
);

const allRequests$ = merge(
  submittedSearch$.pipe(
    map(query => ({ kind: 'search' as const, query }))
  ),
  refreshClicks$.pipe(
    map(() => ({ kind: 'refresh' as const }))
  )
);
~~~

Snippet này giả định đã import `map`, `debounceTime`, `distinctUntilChanged`, `merge` từ RxJS và hai sources `rawInput$`/`refreshClicks$` của UI. **Chỉ dùng để minh họa phân nhánh**; cần bổ sung current query resolver và call `load`/dispatch đúng semantics để chạy được.

### Một góc hủy dễ bỏ sót

Nếu `debounceTime` đặt **trước `switchMap`**, GET cũ có thể tiếp tục trong khoảng debounce, vì intent query mới chưa emit tới `switchMap`. Nếu sản phẩm yêu cầu cancel ngay lúc phím mới được gõ, cần thiết kế thêm **immediate cancellation channel** hoặc điều phối query source khác. Không thêm debounce rồi mặc nhiên tuyên bố latest-only từ thời điểm user bấm phím.

## 33. Concurrency operator: cùng một operator cho cùng một yêu cầu

Trong feature này chỉ GET kết quả **mới nhất** có quyền thay list:

| Operator | Khi một request mới tới mà request trước chưa complete | Có phù hợp lab không? |
| --- | --- | --- |
| `switchMap` | Unsubscribe request trước, subscribe request mới | **Có**, latest-only search |
| `concatMap` | Xếp request mới chờ request trước complete | Không tối ưu cho search mới nhất; nếu trước `NEVER`, hàng chờ bị khóa |
| `exhaustMap` | Bỏ intent mới trong khi request trước đang active | Có thể bỏ user Search B khi A pending |
| `mergeMap` | Cho nhiều requests chạy đồng thời | Phải guard tại commit; tốn mạng nếu kết quả cũ không cần |

Chọn `switchMap` cho **cả hai** giúp contract về hủy nhất quán. Khi chuyển feature sang **submit order/charge payment**, không mang operator này sang mù quáng: mỗi nghiệp vụ cần chính sách concurrency/idempotency riêng.

### Nếu nguồn không hỗ trợ hủy

Một SDK dùng Promise không abort được có thể hoàn tất sau khi user tìm query mới. Dù wrapped bằng `from(promise)` và unsubscribe Observable, Promise thật vẫn chạy. Nếu SDK callback ghi trực tiếp ra store/service ngoài pipeline, nó có thể bypass cancellation.

**Quy tắc:** result phải mang request ID/attempt ID và chỉ được commit nếu còn active. Trong lab, `evolve` chặn điều đó ở cả hai phương án; nếu sau này thêm nguồn write độc lập, hãy tái sử dụng guard ở cùng một state owner, không ghi thẳng vào nested array.

## 34. Một tài nguyên, nhiều subscribers: sharing không tự xuất hiện

Một service Angular chỉ có một Observable không đồng nghĩa nó chỉ GET một lần nếu nhiều consumers subscribe:

~~~typescript
// Hai subscriptions lên HTTP Observable lạnh:
const cold$ = api.search('angular');
cold$.subscribe();
cold$.subscribe();
// Thông thường là hai HTTP attempts.
~~~

Muốn share cùng một attempt, đặt sharing **vào source instance do một owner quản lý**:

~~~typescript
const shared$ = api.search('angular').pipe(
  shareReplay({ bufferSize: 1, refCount: true })
);
~~~

Snippet giả định import `shareReplay` từ RxJS. `shared$` chỉ chia sẻ trong **cùng instance** và theo các lifecycle semantics của `shareReplay`; nếu mỗi lời gọi method tạo một `shared$` mới thì vẫn có request riêng.

### Sharing khác caching

`shareReplay` không tự có TTL, cache key theo query/tenant/permission hay tự biết server vừa thay Course. Nếu chọn root NgRx Entity cache, cũng phải định nghĩa invalidation, revision ordering và fetch policy. **Cả hai implementations đều phải thiết kế freshness**, không thể so hai bản khi một bên dùng cache còn bên kia luôn GET mà vẫn kết luận bên nào “nhanh hơn”.

## 35. Hiệu năng: đo đúng tầng, không so số dòng code

Một phép so sánh performance đáng tin cần cùng dataset, browser, build mode, thao tác và test inputs. Gợi ý số đo:

| Tầng | Metric | Công cụ/bằng chứng |
| --- | --- | --- |
| Intent | Số lần user Search/Refresh | Bộ contract driver |
| Network | Số GET và số request bị unsubscribe | `HttpTestingController`/Network |
| State | Số state transitions hợp lệ và no-op stale | `evolve` assertions |
| Derived | `computed` recomputations / selector projector runs | Local counters trong test |
| Angular | Component checks và duration | Angular DevTools Profiler |
| DOM | Node identity, rows added/removed | DOM reference test, browser Performance |
| Memory | Retained stores/subscriptions/cache | Heap profiling sau destroy |
| UX | Interaction latency, responsiveness | Browser trace/field metrics |

**Không đặt một hard assertion** kiểu `expect(renderMs).toBeLessThan(2)` trên shared CI rồi dùng pass/fail làm kết luận framework nào nhanh hơn. Timing có nhiễu bởi JIT, GC, CPU load và browser scheduling. Các tests về **số lần thực hiện một projector/hủy GET/reference identity** thường giúp bắt regression kiến trúc ổn định hơn.

### Đo computed trong Signals service

~~~typescript
const courses = signal(FIXTURE_COURSES);
const unrelatedLoading = signal(false);
let derivedRuns = 0;

const ids = computed(() => {
  derivedRuns++;
  return courses().map(course => course.id);
});

expect(ids()).toEqual(['C-101', 'C-102', 'C-103']);
expect(derivedRuns).toBe(1);
unrelatedLoading.set(true);
expect(ids()).toEqual(['C-101', 'C-102', 'C-103']);
expect(derivedRuns).toBe(1);
~~~

Đây là lý do `computed` nên đọc đúng dependencies. Nếu computation đọc một root state Signal chứa cả loading, nó có thể bị invalidated mỗi khi root object đổi dù danh sách không đổi. NgRx selectors cũng có nguyên tắc tương tự: truyền vào projector những input selectors hẹp (courses/query/selection), không phụ thuộc whole feature object nếu không cần.

### Đo selector projector trong NgRx

~~~typescript
let projectorRuns = 0;
const selectIds = createSelector(
  selectCourses,
  courses => {
    projectorRuns++;
    return courses.map(course => course.id);
  }
);

const first = selectIds(rootState1);
const second = selectIds(rootState2);

// rootState2 chỉ thay phase, giữ cùng courses reference.
expect(second).toBe(first);
expect(projectorRuns).toBe(1);
~~~

Trong snippet, `rootState1/rootState2` là fixtures có `labCatalogue` feature và `courses` cùng reference; khi đem vào test thật phải khai báo rõ. Nếu reducer clone `courses` khi chỉ phase đổi, selector sẽ nhận input reference mới và projector có thể chạy lại. **Đo sau khi định nghĩa state shape và immutable update policy đúng**.

### Performance không thay correctness

Comparator chỉ so danh sách Course IDs có thể khiến two result arrays được coi là bằng nhau dù Course `C-101` đổi `title/revision`. Khi đó UI có vẻ “không render thừa” nhưng hiển thị dữ liệu stale. Benchmark phải kèm test **same ID, new title** để không thưởng cho lỗi bị nuốt.

## 36. Đánh giá độ phức tạp triển khai, không chỉ boilerplate

Một service Signals thường ít thành phần ban đầu: state, methods và subscriptions. NgRx tách thành nhiều khái niệm: action, reducer, selector, effect, provider registration. **Nhiều file không đồng nghĩa kém thiết kế** nếu feature có nhiều teams và consumers.

### Phân tích chi phí

| Chiều so sánh | Signals service | NgRx |
| --- | --- | --- |
| Feature một page nhỏ | Đơn giản, ít wiring | Có thể hơi nhiều cấu hình |
| Side effects phức tạp | Cần tổ chức RxJS pipeline/adapter có kỷ luật | Effects cho ranh giới actions rõ |
| Unit test state | Test service hoặc pure `evolve` | Test reducer/selector hoặc pure `evolve` |
| DevTools action timeline | Cần logging có chủ đích | Thuận lợi nếu bật Store DevTools |
| Nhiều readers/write intents | Service API phải phân quyền, ownership | Actions/selectors theo domain conventions |
| Dependency/reuse | Angular DI provider scopes | NgRx feature registration scopes |
| Local UI state ngắn hạn | Rất tự nhiên với Signals | Không nhất thiết đưa vào global Store |
| Mở rộng enterprise workflow | Làm được nếu facade/feature store rõ | Thường thích hợp khi event semantics và team boundary rõ |
| Async cancellation | RxJS operators + lifecycle | RxJS operators trong Effects + lifecycle |
| Freshness/invariants | Tự thiết kế (ở đây `evolve`) | Cũng phải thiết kế (ở đây `evolve`) |

**Không chọn giải pháp dựa trên danh sách ưu/nhược điểm chung**. Chọn theo yêu cầu quan sát, ownership, số consumers, quy mô workflow, conventions của team, khả năng bảo trì và kết quả đo với workload đại diện.

## 37. HTTP 200 sai schema, 204/null và empty list

Ba phản hồi sau **không tương đương**:

~~~text
HTTP 200: []                    → success: danh sách rỗng.
HTTP 200: null                  → error: sai hợp đồng mảng.
HTTP 200: [{id:'x'},{id:'x'}]   → error: ID trùng.
~~~

HTTP 204 thường đi với body null; theo **hợp đồng API của lab** yêu cầu array, nó cũng phải được xử lý như thiếu payload, trừ khi adapter/backend contract chính thức định nghĩa 204 có nghĩa danh sách rỗng.

### Contract helper cho response invalid

~~~typescript
// tests/catalogue.invalid-payload.contract.ts
import {
  HttpTestingController
} from '@angular/common/http/testing';
import {
  CatalogueDriver
} from './catalogue.contract';
import {
  assertInvariant
} from '../shared/catalogue.transition';

export function verifyInvalidPayload(
  driver: CatalogueDriver,
  http: HttpTestingController
): void {
  driver.search('broken');
  http.expectOne(req =>
    req.url === '/api/courses' &&
    req.params.get('q') === 'broken'
  ).flush(null);

  expect(driver.read().phase).toBe('error');
  expect(driver.read().activeRequestId).toBeNull();
  expect(driver.read().courses).toEqual([]);
  assertInvariant(driver.read());

  // Một lỗi decode cũng không làm request-intent stream chết.
  driver.search('angular');
  http.expectOne(req =>
    req.url === '/api/courses' &&
    req.params.get('q') === 'angular'
  ).flush([{
    id: 'C-101',
    title: 'Angular Signals',
    revision: 1
  }]);

  expect(driver.read().phase).toBe('ready');
  expect(driver.read().error).toBeNull();
  expect(driver.read().courses.length).toBe(1);
  assertInvariant(driver.read());
  http.verify();
}
~~~

Gọi helper này với **cùng driver** như mục 23 hoặc 24 trong một `it` riêng cho từng implementation. `catchError` nằm ở inner HTTP pipeline nên exception do `map(decodeCourses)` cũng được map thành `loadFailed` và lượt Search sau vẫn hoạt động.

### Test duplicate IDs

~~~typescript
const duplicatePayload = [
  { id: 'C-101', title: 'Angular', revision: 1 },
  { id: 'C-101', title: 'Angular khác', revision: 2 }
];

driver.search('duplicate');
http.expectOne(req =>
  req.url === '/api/courses' &&
  req.params.get('q') === 'duplicate'
).flush(duplicatePayload);

expect(driver.read().phase).toBe('error');
expect(driver.read().courses).toEqual([]);
~~~

Đoạn này giả định đã tạo `driver/http` bằng một `it` riêng; **không** đưa nguyên snippet vào cuối `verifyCatalogueContract` sau `http.verify()` mà quên tiếp tục kiểm tra lifecycle. Điều phải giữ là **decoder không cho success với payload sai**.

## 38. Phản ví dụ về optimistic update và revision

Lab ban đầu chỉ GET danh sách. Nếu bổ sung chức năng sửa tiêu đề khóa học, có hai lựa chọn:

- **Pessimistic save:** giữ draft tại Reactive Form; chỉ khi API Save success mới update canonical Course.
- **Optimistic save:** update UI ngay, nhưng phải quản lý rollback/reconciliation, server revision và lỗi xung đột rõ ràng.

~~~typescript
interface SaveTitleIntent {
  readonly id: string;
  readonly newTitle: string;
  readonly expectedRevision: number;
}
~~~

Không cho FormControl `valueChanges` ghi trực tiếp vào cả Signal list hoặc NgRx Entity canonical mỗi phím gõ nếu nghiệp vụ chỉ muốn commit sau khi Save. Nếu hai writers độc lập gửi revision khác nhau, `switchMap` cho GET không giải quyết version conflict của POST.

### Tại sao so cùng feature phải giữ scope?

Một thử nghiệm sai là bản Signals chỉ GET và bản NgRx làm thêm optimistic update, cache và background revalidation. Khi ấy bản NgRx có nhiều code và nhiều updates hơn, nhưng **không cùng chức năng**. Trước khi benchmark hoặc so developer effort, hãy đóng băng feature contract (AC-01 đến AC-13), rồi bổ sung extension tương đương nếu muốn so tiếp.

## 39. Ma trận các lỗi hay làm hai cách “khác nhau giả”

| Lỗi khi triển khai/test | Biểu hiện | Cách sửa |
| --- | --- | --- |
| Bản A debounce, bản B không | Số GET khác | Áp cùng input timing policy |
| Bản A giữ stale list khi refresh, bản B xóa | UI khác | Dùng chung `evolve` |
| Bản A component-scoped, bản B root nhưng đo destroy | Một bên cancel, một bên tiếp tục | Ghi rõ owner, hoặc so cùng scope |
| NgRx Effects bị provide 2 lần | Hai GET cho một action | Chỉ register một Effect owner |
| Signals service `providedIn:root` vô ý | Hai pages chia sẻ selection | Provide đúng component/route |
| Action từ test dispatch trực tiếp nhưng Effect chưa khởi tạo | Không thấy request | Cấu hình TestBed/provider lifecycle đúng |
| `takeUntilDestroyed` đặt trước `switchMap` với inner dài hạn | Destroy không dọn active inner đúng như kỳ vọng | Đặt teardown sau higher-order pipeline |
| `catchError` ở ngoài Effects switchMap | Lỗi đầu làm mất khả năng retry | Bắt lỗi trong inner |
| `distinctUntilChanged` trên toàn bộ Refresh commands | Refresh cùng query bị bỏ | Tách events với query state |
| Dùng `switchMap` nhưng SDK callback ngoài pipeline ghi state | A1 ghi đè A2 | RequestId/generation guard tại commit |
| Selector clone array mỗi khi loading đổi | NgRx trông như render nhiều hơn | Input selector hẹp + immutable sharing |
| Signals mutate list tại chỗ rồi `set(sameArray)` | UI stale dù dữ liệu object đổi | Copy-on-write |
| Custom comparator chỉ so ID | Title/revision mới bị nuốt | So semantics thật hoặc dùng reference immutable |
| Hai HTTP subscriptions từ template/service | GET trùng | Kiểm tra source ownership/sharing |
| Test dùng timer thật để chờ HTTP | Flaky/treo | `HttpTestingController` |
| Test chỉ assert cuối chuỗi | Bỏ trạng thái trung gian sai | Assert invariant sau mỗi event |
| Test `ngDoCheck` rồi suy toàn DOM tái tạo | Kết luận performance sai | DOM identity/Profiler riêng |
| Compare lines of code nhưng bỏ auto-testing/devtools | Đánh giá chi phí bảo trì thiếu | Tiêu chí quan sát/ownership/team |
| Bản A có cache mới còn B không | API latency khác giả | Chuẩn hóa cache/TTL policy |
| Dùng browser tabs nhưng kỳ vọng Store JS chung | Test isolation sai | Refetch/sync cross-tab riêng |

## 40. Quy trình debug khi contract test thất bại

~~~mermaid
flowchart TD
    FAIL["Contract assertion failed"]
    REQ{"HTTP request đúng q?"}
    ACT{"Intent đã được nhận?"}
    STATE{"Start transition đúng?"}
    HTTP{"HTTP success/error tới?"}
    GUARD{"requestId còn active?"}
    RESULT{"Result transition đúng?"}
    DOM{"DOM đọc snapshot đúng?"}
    INPUT["Kiểm tra input/command adapter"]
    WIRE["Kiểm tra Subject vs Actions/Effects"]
    TRANS["Kiểm tra shared evolve + invariant"]
    API["Kiểm tra HttpTestingController/decoder"]
    RACE["Kiểm tra cancellation/correlation"]
    VIEW["Kiểm tra input Signal/selector/OnPush"]
    FAIL --> REQ
    REQ -->|Không| INPUT
    REQ -->|Có| ACT
    ACT -->|Không| WIRE
    ACT -->|Có| STATE
    STATE -->|Không| TRANS
    STATE -->|Có| HTTP
    HTTP -->|Không| API
    HTTP -->|Có| GUARD
    GUARD -->|Không| RACE
    GUARD -->|Có| RESULT
    RESULT -->|Không| TRANS
    RESULT -->|Có| DOM
    DOM -->|Không| VIEW
~~~

### Những câu hỏi giúp khoanh vùng

1. **HTTP không được gửi:** service `requests$` có subscriber chưa? NgRx Effect đã đăng ký và Actions stream đang hoạt động chưa? Search click có đi đúng output event của view?
2. **Hai GET:** có hai subscribers lên cold HTTP source? Effect đã register hai lần? User thực sự phát hai intents?
3. **Loading không tắt:** response không phát, decoder throw, Effect outer đã complete, request ID mismatch hay result bị reducer bỏ? Kiểm tra `next/error/complete/unsubscribe`.
4. **Selection mồ côi:** có writer nào bypass `evolve` và patch riêng `courses` không? API response loại Course đang chọn có được reset cùng transition không?
5. **Response A cũ xuất hiện:** có SDK callback ngoài `switchMap`? Guard có so query thay vì request attempt ID?
6. **DOM không cập nhật:** computed/selector dependencies có đúng không? Có mutation cùng reference, custom `equal` sai hoặc quên change detection trong TestBed không?
7. **Destroy không cancel:** service thật sự component-scoped hay root? `takeUntilDestroyed` đang ở đúng pipeline? Với NgRx root, có yêu cầu cancel khi page đóng không?

Tránh sửa test bằng `setTimeout(1000)` hoặc biến tất cả failures thành `[]` chỉ để làm status ready. Chẩn đoán tại **boundary đầu tiên có hành vi khác contract**.

## 41. Bài tập tổng hợp — triển khai hai biến thể của cùng Catalogue

### Dữ kiện độc lập để thực hành

Sử dụng đúng hợp đồng từ mục 2; không thay behavior cho một bên để làm ngắn code. Dataset của bài tập:

~~~json
{
  "angularResult": [
    {"id":"C-101","title":"Angular Signals","revision":1},
    {"id":"C-103","title":"NgRx Architecture","revision":2}
  ],
  "rxjsResult": [
    {"id":"C-102","title":"RxJS Patterns","revision":3}
  ],
  "refreshedRxjsResult": [
    {"id":"C-104","title":"RxJS Testing","revision":1}
  ],
  "emptyResult": []
}
~~~

Trong lab này, ID `C-101`/`C-102`/`C-103`/`C-104` là unique trong từng danh sách; revision là số nguyên không âm. Server hỗ trợ GET `/api/courses?q=...`. Request IDs được tạo mới mỗi lần submit/refresh.

### Timeline cần phân tích

~~~text
T0  Initial state: query='', courses=[], phase=idle.
T1  Search('angular')   → request r1 pending.
T2  Search('rxjs')      → request r2 pending; r1 canceled.
T3  Callback SDK của r1 tới muộn với angularResult.
T4  r2 success với rxjsResult [C-102].
T5  Select('C-102').
T6  Refresh()           → request r3, giữ [C-102] đang chọn.
T7  r3 failure HTTP 503.
T8  Refresh()           → request r4, giữ [C-102], xóa error cũ.
T9  r4 success với refreshedRxjsResult [C-104].
T10 Select('C-102') từ một click cũ.
T11 Refresh()           → request r5 pending.
T12 Reset()             → hủy r5, state idle.
~~~

Không có hai requests nào cùng request ID. Ở T3, callback SDK giả lập nằm **ngoài** HttpClient pipeline; sử dụng `evolve` trực tiếp để mô phỏng nó vào tới state owner. Với HTTP thực tại T2, `TestRequest.cancelled` của r1 phải true.

### Phần A — Dựng model trước

Viết `CatalogueState`, `CatalogueEvent` và `evolve` theo tiêu chí:

1. State chỉ chứa `query/courses/selectedId/phase/activeRequestId/error`.
2. `selectedCourse` là derived value, không lưu writable copy.
3. `search` query mới xóa courses và selection trong cùng transition.
4. `refresh` đúng query giữ stale list/selection đang loading.
5. `loadSucceeded/Failed` phải kiểm tra request ID.
6. `courseSelected` với ID không tồn tại là no-op.
7. Error phase phải có message; loading phase phải có active ID.
8. Decoder không chấp nhận null, Course ID trùng hoặc revision không hợp lệ.

Viết test **ngay sau mỗi transition**, không chỉ T12.

### Phần B — Signals service

Hoàn thành service với:

~~~typescript
interface SignalsCatalogueContract {
  readonly state: Signal<CatalogueState>;
  readonly selectedCourse: Signal<Course | null>;
  search(query: string): void;
  refresh(): void;
  select(id: string | null): void;
  reset(): void;
}
~~~

Đề yêu cầu `state` readonly với consumer, không tạo public writable Signal. Inject `CatalogueApi` và `RequestIds`, sử dụng `Subject` cho request intents, `switchMap` cho GET latest-only, `catchError` trong inner, `takeUntilDestroyed` cho owner và cleanup khi Reset.

Trả lời: nếu provide service tại component thì hai instances có cùng query không? Nếu chuyển thành `providedIn:'root'` thì lifecycle thay đổi ra sao?

### Phần C — NgRx

Viết các thành phần:

1. `LabCatalogueActions.loadRequested` nhận `query/mode/requestId`.
2. `LabCatalogueApiActions.loadSucceeded/Failed` nhận result tương ứng.
3. Reducer gọi **cùng `evolve`** của phần A.
4. Selector `selectSelectedCourse` derive từ `selectCourses` + `selectSelectedId`.
5. Functional Effect dùng `ofType`, `switchMap`, inner `catchError`.
6. Reset action vừa reset state vừa hủy GET hiện hành theo policy.
7. Container dùng `Store.selectSignal` và `CatalogueViewComponent` chung.

Trả lời: khi root Effect được register, destroy một page có tự động hủy GET không? Nếu feature chỉ dùng trong một lazy route, có thể thay đổi provider scope thế nào?

### Phần D — Cùng một bộ HTTP tests

Dùng `HttpTestingController` để kiểm tra:

- r1 bị canceled khi r2 bắt đầu.
- r2 được flush success, hiện Course C-102.
- Refresh r3 giữ C-102 khi loading.
- HTTP 503 của r3 chuyển error; Refresh r4 còn hoạt động.
- r4 success chỉ có C-104 làm selectedId reset.
- Reset khi r5 pending làm r5 canceled.
- Response `[]` là ready empty, không phải error.
- Response `null`/duplicate IDs là error, không commit success.

Với mỗi ca, ghi **snapshot** và **subscription behavior**, không chỉ một boolean “test pass”.

### Phần E — Phát hiện ba anti-pattern

Ba implementation sai:

~~~typescript
// SAI 1: ghi nhiều Signals tách rời, tạo snapshot trung gian.
courses.set(freshCourses);
selectedId.set(null);

// SAI 2: NgRx Effect đặt catchError ngoài switchMap.
actions$.pipe(
  ofType(LabCatalogueActions.loadRequested),
  switchMap(a => api.search(a.query)),
  catchError(() => of(
    LabCatalogueApiActions.loadFailed({
      requestId: 'unknown',
      message: 'error'
    })
  ))
);

// SAI 3: loại mọi request cùng query, kể cả manual refresh.
requestIntents$.pipe(
  distinctUntilChanged((a, b) => a.query === b.query)
);
~~~

Giải thích hậu quả và sửa bằng các nguyên tắc của lab. Không trả lời chung chung “cần dùng NgRx” hoặc “chuyển sang Signals”; cả hai vẫn có thể mắc những lỗi này.

### Phần F — So sánh theo ba bối cảnh

**Bối cảnh 1 — Widget độc lập:** một popup Course Search gắn trong duy nhất một page; đóng popup thì mọi request của popup nên hủy, không cần chia sẻ state với route khác.

**Bối cảnh 2 — Data platform trong ứng dụng:** Catalogue, Course Detail và Enrollment đọc cùng canonical Course cache; nhiều business actions được các teams khác nhau thực hiện, cần inspect event timeline, normalized entities và retry coordination.

**Bối cảnh 3 — Hai tabs/panels độc lập:** hai panels trong cùng SPA tìm hai query khác nhau, nhưng vẫn phải chia sẻ canonical Course entity revisions. Đồng thời hai **browser tabs** ngoài SPA cũng có thể cùng kết nối backend.

Với mỗi bối cảnh, chọn Signals/NgRx hoặc hybrid; xác định owner query, owner entities, vòng đời HTTP và cơ chế đồng bộ cross-tab nếu có. Trình bày **lý do**, không chỉ khoanh công nghệ.

### Phần G — Đo lường trước/sau

Dataset giả định 10.000 Course entities. Trong một phiên thực hành:

| Metric giả định | Signals implementation | NgRx implementation |
| --- | ---: | ---: |
| Search/Refresh intents | 12 | 12 |
| HTTP requests sau cancellation/dedupe | 9 | 9 |
| HTTP requests client unsubscribed | 3 | 3 |
| Pure business transitions | 21 | 21 |
| Expensive derived computations | 7 | 7 |
| Components checked | 30 | 35 |
| DOM rows recreated sau reorder với stable track | 0 | 0 |

Các con số là **dữ liệu giả định của bài**, không phải benchmark Angular/NgRx. Hãy giải thích vì sao chênh 30 vs 35 component checks **không đủ** để kết luận NgRx chậm hơn, và đo thêm những thông tin gì trước khi chọn framework.

## 42. Đáp án tự đối chiếu — timeline và invariant

| Mốc | Query | Courses | Selected | Phase | Active ID | Error | Ghi chú |
| --- | --- | --- | --- | --- | --- | --- | --- |
| T0 | `''` | `[]` | null | idle | null | null | Khởi tạo |
| T1 | angular | `[]` | null | loading | r1 | null | Search mới |
| T2 | rxjs | `[]` | null | loading | r2 | null | r1 client canceled |
| T3 | rxjs | `[]` | null | loading | r2 | null | SDK callback r1 **bị guard bỏ** |
| T4 | rxjs | C-102 | null | ready | null | null | r2 success |
| T5 | rxjs | C-102 | C-102 | ready | null | null | Select hợp lệ |
| T6 | rxjs | C-102 | C-102 | loading | r3 | null | Refresh giữ stale list |
| T7 | rxjs | C-102 | C-102 | error | null | Thông báo lỗi | r3 failed |
| T8 | rxjs | C-102 | C-102 | loading | r4 | null | Xóa error cũ khi retry |
| T9 | rxjs | C-104 | null | ready | null | null | C-102 biến mất |
| T10 | rxjs | C-104 | null | ready | null | null | Chọn ID cũ: no-op |
| T11 | rxjs | C-104 | null | loading | r5 | null | Refresh mới |
| T12 | `''` | `[]` | null | idle | null | null | Reset + unsubscribe r5 |

**Bằng chứng quan trọng:**

- **T3:** không chỉ giữ giá trị giống cũ mà giữ **cùng reference của snapshot đang chờ r2**; result r1 không được commit.
- **T7:** error message phải khác null/non-empty; `activeRequestId` đã reset null.
- **T8:** status loading đi với r4, error r3 đã được xóa; giữ data C-102 theo refresh policy.
- **T9:** cùng transition thay list bằng C-104 và reset selection C-102; không có trạng thái trung gian selectedId mồ côi.
- **T12:** state reset và observable request r5 bị unsubscribe; chỉ làm reset state mà không cancel thì correctness ở reducer vẫn đúng nhưng **lifecycle/network policy** chưa được thực hiện đầy đủ.

### Expected subscriptions

~~~text
r1: subscribe tại T1, unsubscribe tại T2 do switchMap.
r2: subscribe tại T2, complete tại T4 khi HTTP trả result.
r3: subscribe tại T6, kết thúc error tại T7.
r4: subscribe tại T8, complete tại T9.
r5: subscribe tại T11, unsubscribe tại T12 do reset.
~~~

Không đoán thời lượng milliseconds từ các mốc T0–T12; timeline chỉ biểu diễn **thứ tự logical events**. Khi cần test timing RxJS chính xác, dùng TestScheduler với virtual frames và subscription marble assertions riêng.

## 43. Đáp án — ba anti-pattern và lựa chọn kiến trúc

### Sai 1 — Hai writable Signals

`courses.set(freshCourses)` có thể làm selectedId hiện hành trỏ Course không còn tồn tại trước khi `selectedId.set(null)` chạy. Sửa bằng **một state snapshot Signal** hoặc một pure transition cập nhật cả hai field đồng thời:

~~~typescript
stateSource.update(current =>
  evolve(current, {
    type: 'loadSucceeded',
    requestId: current.activeRequestId!,
    courses: freshCourses
  })
);
~~~

Đây là snippet minh họa: chỉ dùng non-null assertion nếu runtime đã kiểm tra request đang active; production code nên nhận request ID thực từ result event như implementation chính, không tạo success giả chỉ để patch selection.

### Sai 2 — catchError ở outer Effect

Một error có thể thay toàn bộ outer stream bằng Observable hoàn tất và làm những lệnh sau không được xử lý. Sửa bằng `catchError` nằm **bên trong inner `api.search(...).pipe(...)`**, kèm đúng `requestId` ở `loadFailed` và test Retry sau HTTP 503.

### Sai 3 — distinctUntilChanged cho user commands

Hai lần Refresh cùng query không nhất thiết tương đương về **intent**: server có thể đổi Course revision giữa hai lần. Sửa bằng cách dedupe **query snapshots** khi chúng chỉ phản ánh state, nhưng để Refresh command đi một nhánh riêng, vẫn qua latest-only `switchMap`.

### Lựa chọn theo bối cảnh

| Bối cảnh | Đề xuất hợp lý | Lý do |
| --- | --- | --- |
| Widget một page, destroy phải cancel | Component-scoped Signals service | Owner nhỏ, lifecycle trực tiếp, ít plumbing |
| Canonical entities qua nhiều routes/teams | NgRx feature Store/Effects hoặc shared canonical service có cấu trúc tương đương | Nhiều readers, actions, shared ownership, DevTools |
| Hai panels query độc lập nhưng Course data shared | Hybrid: global entity cache + page-scoped query/selection Signals | Tránh trộn query, giữ canonical entities |
| Hai browser tabs cùng backend | Bất kỳ local state architecture nào + server sync/revalidation | JS Store không tự share cross-tab |

Đây là **gợi ý dựa trên yêu cầu**, không phải ép chọn một framework. Nếu tổ chức đang có conventions NgRx mạnh, có thể dùng feature-scoped NgRx cho widget; nếu có Signals service/shared cache được thiết kế tốt, nhiều routes vẫn có thể dùng nó. Điều quan trọng là **owner, consistency và testability**.

### Diễn giải metric 30 vs 35 checks

Chênh năm checks không phản ánh chi phí mỗi check, DOM mutation hay user-visible latency. Cần xem:

- Các checks có làm projector/filter/sort hàng nghìn rows chạy lại không?
- DOM nodes có được giữ theo `track course.id` không?
- `loading`/error UI có được cập nhật đúng trong cả hai?
- Browser script/layout/paint time và interaction responsiveness thế nào?
- Có khác nhau về cache/network requests/CPU load/SSR hydration không?
- Sự khác biệt có bền qua nhiều lần đo không, hay chỉ nhiễu profiler?

Không được coi “ít render hơn” là thành công nếu title/revision mới bị comparator làm mất hoặc Refresh không còn gửi request.

## 44. Rubric tự chấm lab

Đánh giá **hai implementations cùng contract**, không cộng điểm chỉ vì một bản có nhiều classes hơn.

| Hạng mục | Điểm tối đa | Điều kiện đạt |
| --- | ---: | --- |
| Shared model, invariant và pure transition | 25 | Search/Refresh/selection/status/error đúng; không mutation; stale result no-op |
| Signals service | 15 | Private writable Signal, readonly view, computed, inner catch, switchMap, DestroyRef |
| NgRx feature | 15 | Actions, reducer thuần, selectors đúng dependency, functional Effect, root/route registration rõ |
| Contract tests chung | 20 | Search A→B, Refresh, empty, 503, retry, reset/cancel, selection invalid |
| Lifecycle và DOM | 10 | Test đúng DI owner, OnPush view, `@for track`, stale title/revision |
| Error/schema/races | 10 | Payload sai bị từ chối, A→B→A, request ID guard, HTTP vs SDK cancellation |
| Phân tích quyết định | 5 | Lý do chọn công cụ theo scope/team/freshness, không claim benchmark chưa đo |
| **Tổng** | **100** | Đánh giá theo bằng chứng, không theo số dòng |

### Những lỗi chặn đạt điểm cao

- Chỉ có một bản triển khai, bản còn lại được “mô tả” mà không có state/event/HTTP wiring.
- Hai bản có behavior khác nhau rồi gọi đó là khác biệt thư viện.
- Bỏ `requestId`, chỉ rely `switchMap` để xử lý mọi writers.
- Dùng `catchError` ngoài Effect làm Retry không hoạt động.
- Chọn course ID mồ côi hoặc mutate list hiện hành rồi `set(sameArray)`.
- HTTP 200/null được coi như success empty mà không có API contract cho phép.
- Test chỉ assert state cuối sau Reset, không kiểm tra r1 canceled hoặc trạng thái trung gian.
- Kết luận “NgRx chậm hơn” chỉ từ số component checks giả định.

## 45. Checklist trước khi báo lab hoàn thành

1. **Phạm vi bài:** cả hai phương án sử dụng cùng `Course` schema, query normalization và status policy?
2. **Input UI:** text đang gõ là draft, Search submit là command?
3. **Search:** query mới xóa old results/selection trong một transition?
4. **Refresh:** cùng query vẫn gửi GET và giữ danh sách cũ trong lúc loading?
5. **Trạng thái:** `phase/activeRequestId/error` không mâu thuẫn sau mỗi event?
6. **Selection:** selected ID chỉ null hoặc thuộc courses?
7. **Derived:** `selectedCourse` đến từ computed/selector, không từ writable duplicate?
8. **HTTP adapter:** JSON unknown được validate, duplicate IDs và revision sai bị từ chối?
9. **Network:** mỗi intent trong contract kích hoạt GET đúng query?
10. **Cancellation:** Search B hủy inner A, Reset hủy GET đang pending?
11. **Error:** `catchError` nằm trong inner và có thể Retry?
12. **Stale:** r1 không ghi vào r3 dù query A lặp lại?
13. **Terminal:** result thứ hai của cùng request bị no-op?
14. **Immutability:** không `push/splice/sort` trên Store/Signal state array?
15. **No-op:** invalid select/stale result giữ cùng state reference?
16. **Signals:** WritableSignal private và service provider scope đã xác định?
17. **NgRx:** Effects được provide đúng một lần, Store slice key khớp selectors?
18. **Lifecycle:** destroy page Signals cancel request; root NgRx behavior được hiểu đúng?
19. **UI:** dùng cùng presentational view trong cả hai containers?
20. **DOM:** same ID nhưng title/revision mới cập nhật, `track course.id` giữ row identity?
21. **Tests:** có một contract suite dùng lại cho hai versions?
22. **State scope:** khi mở hai page instances, muốn shared hay isolated và đã test?
23. **Data sharing:** nếu có nhiều routes, canonical Course owner có một policy rõ?
24. **Cache:** không tuyên bố `shareReplay`/Store tự có TTL/invalidation?
25. **Performance:** kết luận dựa trên profile và correctness, không dựa vào boilerplate?

## 46. Tài liệu tham khảo

- [Angular — Signals](https://angular.dev/guide/signals): `signal`, `computed`, equality và effect.
- [Angular — Dependency Injection](https://angular.dev/guide/di): provider scope, injection context và lifecycle.
- [Angular — RxJS interop](https://angular.dev/ecosystem/rxjs-interop): `takeUntilDestroyed`, `toSignal`, `toObservable`.
- [Angular — HttpClient](https://angular.dev/guide/http/making-requests): cold HTTP Observables, response và error handling.
- [Angular — HTTP testing](https://angular.dev/guide/http/testing): `provideHttpClientTesting`, `HttpTestingController`, `TestRequest.cancelled`.
- [Angular — Component testing](https://angular.dev/guide/testing/components-basics): `TestBed`, fixture/change detection và DOM tests.
- [Angular — Control flow](https://angular.dev/guide/templates/control-flow): `@for` và `track` theo entity ID.
- [Angular — Angular DevTools](https://angular.dev/tools/devtools): inspect/profiling cho component tree.
- [NgRx — Store](https://ngrx.io/guide/store): actions, reducers, selectors và state management.
- [NgRx — Actions](https://ngrx.io/guide/store/actions): `createActionGroup` và action source.
- [NgRx — Reducers](https://ngrx.io/guide/store/reducers): pure transitions và immutable state.
- [NgRx — Selectors](https://ngrx.io/guide/store/selectors): `createSelector`, memoization và composition.
- [NgRx — Effects](https://ngrx.io/guide/effects): side effects từ Actions streams.
- [NgRx — SignalStore](https://ngrx.io/guide/signals/signal-store): một cách khác để tổ chức feature-scoped Signals.
- [NgRx — Store DevTools](https://ngrx.io/guide/store-devtools): quan sát action/state timeline.
- [RxJS — switchMap](https://rxjs.dev/api/operators/switchMap): latest-only flattening/cancellation.
- [RxJS — catchError](https://rxjs.dev/api/operators/catchError): recovery trong inner request.
- [RxJS — takeUntil](https://rxjs.dev/api/operators/takeUntil): cancellation theo notifier next.
- [RxJS — shareReplay](https://rxjs.dev/api/operators/shareReplay): share/replay source đúng lifecycle.
- [RxJS — TestScheduler](https://rxjs.dev/api/testing/TestScheduler): virtual-time tests khi mở rộng debounce/concurrency.

### Kiểm tra tương thích phiên bản

Ví dụ dùng phong cách **standalone Angular**, signal inputs/outputs, `@for`, NgRx `provideStore`/`provideEffects`, functional Effects và `Store.selectSignal`. Trước khi đưa code vào dự án thật, đối chiếu **phiên bản Angular, NgRx, RxJS và TypeScript** đang cài; thay đổi imports/test providers theo APIs được hỗ trợ. Các snippets trong bài mô tả một lab có các tệp mẫu, **chưa chạy build/test trong repository của người học**; STEP 4 chỉ hoàn thiện nội dung bài, còn QA học thuật/biên dịch thực hành là công việc riêng.

## Tổng kết

**Triển khai cùng feature bằng service Signals và NgRx để so sánh** cho thấy hai kiến trúc có thể đạt **chính xác cùng một hợp đồng nghiệp vụ** khi chia sẻ model, pure transition, HTTP adapter, presentational view và contract tests. Service Signals dùng `signal/computed` để giữ snapshot và derived values, RxJS `switchMap` cho request intents và `takeUntilDestroyed` theo component owner. NgRx dùng **Actions → Reducer → Store/Selectors** cho chuyển trạng thái và **Effects → HttpClient → Result Actions** cho bất đồng bộ; nó thuận tiện khi cần event timeline và shared state có cấu trúc. Cả hai vẫn phải tự thiết kế **immutability, error handling, request correlation, lifecycle, stale response guards và API validation**. Khác biệt cần đánh giá không phải “có hay không có reactivity”, mà là **ownership/lifetime, nhu cầu chia sẻ, chi phí phối hợp team, khả năng quan sát và kết quả kiểm thử/profiling thực tế**. Chọn công cụ sau khi chứng minh cả **đúng behavior** lẫn **đúng phạm vi tác động** — không đánh đổi correctness lấy ít files hoặc ít lượt render trên giấy.
