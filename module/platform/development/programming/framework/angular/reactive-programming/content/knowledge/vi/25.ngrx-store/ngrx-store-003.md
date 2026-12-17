# Thiết lập root store, feature store và provider theo cấu trúc dự án

## Mục tiêu học tập

Trong module **ANGULAR_REACTIVE_PROGRAMMING**, chúng ta tổ chức trạng thái và luồng sự kiện bằng **Angular Signals, RxJS và NgRx**; phối hợp dữ liệu đồng bộ và bất đồng bộ, kiểm soát vòng đời đăng ký, hủy request cũ và kiểm thử các chuyển đổi trạng thái. Khi chọn **NgRx Store** cho một ứng dụng, câu hỏi không chỉ là tạo reducer hoặc dispatch action, mà còn là: **Store được đăng ký ở đâu, feature được kích hoạt khi nào, Effects sống trong injector nào, và component nào cùng nhìn thấy một state?**

Bài thuộc chương **NgRx Store**, trực tiếp giải quyết đề mục **“Thiết lập root store, feature store và provider theo cấu trúc dự án”**.

Sau bài này, bạn có thể:

1. Phân biệt **root Store** với **feature state slice** và với **NgRx SignalStore** — những khái niệm dễ bị gọi chung là “feature store”.
2. Khởi tạo Store trong ứng dụng **Angular standalone** bằng `provideStore()`, `provideEffects()` và `provideStoreDevtools()` khi cần.
3. Tách feature thành `actions`, `reducer`, `createFeature`, `selectors`, `effects` và các component/facade đọc state.
4. Đăng ký một feature theo **lazy route** bằng `provideState(coursesFeature)` và `provideEffects(CoursesEffects)` đúng vị trí.
5. So sánh với kiến trúc **NgModule** dùng `StoreModule.forRoot/forFeature` và `EffectsModule.forRoot/forFeature`.
6. Nhận diện lỗi thường gặp: khai báo root Store nhiều lần, đăng ký feature/effect trùng, đặt provider sai injector, tưởng route rời là state tự reset.
7. Kết hợp `Store.selectSignal`, `createSelector`, RxJS `switchMap`, xử lý lỗi và hủy HTTP theo chính sách nghiệp vụ.
8. Kiểm thử reducer, selector, đăng ký provider, Effect + HTTP và hành vi reset state mà không cần mạng thật.

> **Nguyên tắc:** `provideStore` tạo **hạ tầng Store gốc**; `provideState` đăng ký **một phần state có tên** vào Store đó. `provideEffects` đăng ký logic bất đồng bộ ở phạm vi injector thích hợp. Không tạo một root Store độc lập cho mỗi feature.

## 1. Mô hình tư duy: một Store, nhiều feature slice

Giả sử ứng dụng khóa học có những vùng:

- `session`: thông tin phiên được nhiều màn hình dùng.
- `courses`: danh sách, trạng thái tải và lựa chọn trong feature Khóa học.
- `checkout`: quy trình thanh toán độc lập.
- Modal đang mở và input chưa commit: state local của component.
- Dữ liệu HTTP theo ID/khóa truy vấn có TTL: có thể thuộc query cache, không mặc định đưa hết vào Store.

NgRx Store chứa một **state tree**. Feature state là **nhánh được đặt tên** trong cùng tree:

```text
Application NgRx Store (root)
│
├── session
│   ├── user
│   └── ...
│
├── courses                 ← đăng ký khi feature tải, nếu lazy
│   ├── items
│   ├── selectedId
│   ├── loading
│   └── error
│
└── checkout                ← feature khác (nếu có)
    ├── step
    └── ...
```

Trong NgRx Store thông thường:

- **Action** mô tả một sự kiện/ý định đã xảy ra.
- **Reducer** là hàm thuần chuyển `state + action → newState`.
- **Selector** tính dữ liệu cần đọc, có memoization theo input.
- **Effect** quan sát action và phối hợp HTTP, timer, router hoặc tác vụ bất đồng bộ.
- **Store** giữ state và cung cấp `dispatch`/`select`/`selectSignal`.
- **Feature registration** gắn reducer của một nhánh vào state tree theo tên.

```mermaid
flowchart TD
  UI["Component / Facade"] -->|dispatch Action| STORE["NgRx Store"]
  STORE -->|Action| RED["Reducer: state transition"]
  RED --> TREE["Root state tree"]
  TREE --> SEL["Selectors / selectSignal"]
  SEL --> UI
  STORE -->|Action| FX["Effect"]
  FX -->|HTTP / asynchronous work| API["Backend"]
  API -->|Success / Failure Action| STORE
```

Không phải tất cả action đều cần Effect. Chọn một khóa học hiện có có thể chỉ cập nhật `selectedId` bằng reducer. Tải danh sách qua HTTP mới cần Effect hoặc một cơ chế tải server data có chủ sở hữu khác.

### 1.1. Root vs feature không phải hai Store khác nhau

| Thành phần | Khái niệm | API standalone phổ biến |
| --- | --- | --- |
| Root Store | Hạ tầng Store và reducer map gốc | `provideStore(...)` |
| Root effect | Effect áp dụng trong phạm vi app | `provideEffects(RootEffects)` |
| Feature slice | Nhánh state có tên và reducer riêng | `createFeature(...)` |
| Feature registration | Đăng ký nhánh vào Store gốc | `provideState(feature)` |
| Feature effect | Effect cho nghiệp vụ của feature | `provideEffects(FeatureEffects)` trong route/feature provider |
| Devtools | Quan sát action và state khi phát triển | `provideStoreDevtools(...)` |
| Component local | UI state chỉ thuộc instance | `signal(...)` trong component |
| SignalStore | Một API store dựa trên Signals của `@ngrx/signals` | **Khác** `@ngrx/store` và `provideState` |

**Phân biệt quan trọng:** cách gọi “feature store” trong đội ngũ đôi khi nghĩa là “feature slice của NgRx Store”, đôi khi nghĩa là **NgRx SignalStore**. Bài này thiết lập **feature state cho `@ngrx/store`**. SignalStore được đề cập để tránh nhầm khái niệm, không thay thế các API đăng ký Store ở đây.

### 1.2. Khi nào phải có Store?

Một ứng dụng nhỏ chỉ dùng `signal` và một vài service không bắt buộc phải thêm NgRx. NgRx phù hợp khi bạn cần action, reducer, selector, Effect và tổ chức state theo feature có thể kiểm thử độc lập.

Việc dùng NgRx không miễn trách nhiệm quyết định:

- State nào là local, feature, global?
- Response nào là dữ liệu server có thể stale?
- Khi nào xóa dữ liệu phiên người dùng?
- Khi nào một HTTP bị hủy?
- Ai được phép gửi mutation và theo chính sách gì?

## 2. Cấu trúc thư mục theo phạm vi nghiệp vụ

Một cách tổ chức dễ mở rộng là để root có **cấu hình hạ tầng**, còn feature sở hữu **action/reducer/selector/effect** của mình:

```text
src/
├── main.ts
├── app/
│   ├── app.component.ts
│   ├── app.config.ts                  ← root providers
│   ├── app.routes.ts                  ← entrypoint lazy routes
│   │
│   ├── core/
│   │   └── state/
│   │       ├── session.models.ts
│   │       ├── session.actions.ts
│   │       └── session.reducer.ts     ← root state nếu cần
│   │
│   └── features/
│       └── courses/
│           ├── courses.routes.ts      ← feature providers
│           ├── state/
│           │   ├── courses.models.ts
│           │   ├── courses.actions.ts
│           │   ├── courses.reducer.ts
│           │   ├── courses.selectors.ts
│           │   └── courses.effects.ts
│           ├── data-access/
│           │   └── courses.api.ts     ← tùy chọn, HTTP service
│           ├── courses-list.component.ts
│           └── course-details.component.ts
```

Đây là **gợi ý**, không phải tên file Angular/NgRx bắt buộc. Quy tắc quan trọng là:

- Root config **không import eager tất cả component lazy** chỉ để khai báo reducer.
- Feature chủ động sở hữu state và Effects của nó.
- Các thành phần dùng chung toàn app nên có lý do rõ khi ở `core`.
- Không tạo một kho `store/` khổng lồ ở root buộc mọi thay đổi feature phải sửa file trung tâm.

### 2.1. Tách mô hình domain khỏi bề mặt UI

`Course` thuộc mô hình dữ liệu; `CoursesState` là trạng thái feature; một spinner riêng của dialog có thể là local Signal. Không nên đưa mọi state UI vào cùng model server hoặc ngược lại.

```ts
// features/courses/state/courses.models.ts

export interface Course {
  readonly id: string;
  readonly title: string;
  readonly level: 'basic' | 'advanced';
}

export interface CoursesState {
  readonly items: readonly Course[];
  readonly selectedId: string | null;
  readonly loading: boolean;
  readonly error: string | null;
}

export const initialCoursesState: CoursesState = {
  items: [],
  selectedId: null,
  loading: false,
  error: null
};
```

Một state shape tốt thể hiện những điều được feature **sở hữu thực sự**, không chứa một bản sao của mỗi giá trị có thể `computed`/select được. Ví dụ `selectedCourse` có thể suy từ `items` và `selectedId`; chưa cần lưu một `selectedCourse` writable khác.

## 3. Thiết lập root Store với standalone application

Với Angular standalone, `ApplicationConfig.providers` là nơi đăng ký hạ tầng ở cấp ứng dụng:

```ts
// src/app/app.config.ts

import { ApplicationConfig, isDevMode } from '@angular/core';
import { provideHttpClient } from '@angular/common/http';
import { provideRouter } from '@angular/router';
import { provideStore } from '@ngrx/store';
import { provideEffects } from '@ngrx/effects';
import { provideStoreDevtools } from '@ngrx/store-devtools';

import { routes } from './app.routes';
import { sessionReducer } from './core/state/session.reducer';

export const appConfig: ApplicationConfig = {
  providers: [
    provideRouter(routes),
    provideHttpClient(),

    // Một lần tại root injector:
    provideStore({
      session: sessionReducer
    }),

    // Khởi tạo hạ tầng Effects ở root.
    // Chưa có root Effect cụ thể nên truyền danh sách rỗng.
    provideEffects(),

    // Chỉ bật instrumentation trong dev để tránh lộ dữ liệu nhạy cảm.
    ...(isDevMode()
      ? [provideStoreDevtools({ maxAge: 25 })]
      : [])
  ]
};
```

```ts
// src/main.ts

import { bootstrapApplication } from '@angular/platform-browser';
import { AppComponent } from './app/app.component';
import { appConfig } from './app/app.config';

bootstrapApplication(AppComponent, appConfig)
  .catch(error => console.error(error));
```

### 3.1. Vai trò từng provider

| Provider | Đăng ký ở đâu? | Ý nghĩa |
| --- | --- | --- |
| `provideStore({session:sessionReducer})` | Root app config | Tạo Store, đăng ký reducer gốc `session` |
| `provideEffects()` | Root app config | Thiết lập hệ Effects ở root, chưa đăng ký effect cụ thể |
| `provideRouter(routes)` | Root | Cho phép cấu hình route lazy và route-level providers |
| `provideHttpClient()` | Root | Hạ tầng HTTP cho Effects/service |
| `provideStoreDevtools({maxAge:25})` | Root, thường dev-only | Ghi lịch sử action/state phục vụ debug |
| `provideState(coursesFeature)` | Route/feature cần `courses` | Đăng ký reducer nhánh `courses` khi feature được kích hoạt |
| `provideEffects(CoursesEffects)` | Cùng route/feature | Đăng ký Effect liên quan feature |

**Không có yêu cầu mọi root Store phải có sẵn reducer.** Nếu các nhánh đều được đăng ký dưới feature providers, có thể cấu hình:

```ts
provideStore()
```

thay vì `provideStore({})` hay một object có reducer giả. Với ví dụ học tập này, ta có `sessionReducer` gắn root để minh họa khác biệt.

### 3.2. Tại sao chỉ một `provideStore` ở root?

`provideStore` là hạ tầng chung để selector/action/reducer của các feature làm việc trên **cùng state tree**. Đặt thêm `provideStore` vào từng route để “tạo Store riêng cho feature” là một sai lầm kiến trúc.

Để thêm nhánh vào Store có sẵn, dùng **`provideState`**. Nếu cần state độc lập chỉ thuộc component, cân nhắc service Signals/SignalStore có owner rõ thay vì cố tạo một bản root Store mới.

### 3.3. Root Effects có bắt buộc có class?

Không. `provideEffects()` có thể khởi tạo hệ Effects mà chưa có effect class. Nếu có `SessionEffects` toàn ứng dụng:

```ts
provideEffects(SessionEffects)
```

ở root config, rồi **không đăng ký chính class đó lần nữa trong feature route**. Mỗi effect class nên có owner đăng ký rõ ràng để tránh gửi HTTP hoặc dispatch success action hai lần.

### 3.4. Không bật Devtools vô điều kiện trong production

Devtools có thể hiển thị action payload và state snapshot. Với app chứa thông tin cá nhân hoặc token, cần **không đưa secret vào Store/action**, giới hạn instrumentation, dùng bộ lọc/sanitizer theo chính sách dự án và không tự động bật tại production.

`isDevMode()` chỉ giúp quyết định bật provider theo build mode; nó **không phải** cơ chế bảo mật của dữ liệu ứng dụng.

## 4. Ví dụ root reducer: session metadata

Ta xây một nhánh `session` nhỏ để minh họa reducer root. Phần này không thực hiện đăng nhập thật; thông tin phiên phải được xác minh bằng backend và cơ chế xác thực đúng.

### 4.1. Model và action

```ts
// core/state/session.models.ts
export interface SessionUser {
  readonly userId: string;
  readonly displayName: string;
}

export interface SessionState {
  readonly user: SessionUser | null;
}

export const initialSessionState: SessionState = { user: null };
```

```ts
// core/state/session.actions.ts
import { createActionGroup, emptyProps, props } from '@ngrx/store';
import { SessionUser } from './session.models';

export const SessionActions = createActionGroup({
  source: 'Session',
  events: {
    'Session Restored': props<{ user: SessionUser }>(),
    'Logged Out': emptyProps()
  }
});
```

NgRx tạo action creators có tên camelCase:

- `SessionActions.sessionRestored({ user })`.
- `SessionActions.loggedOut()`.

Tên source/action giúp phân biệt sự kiện khi xem log và Devtools.

### 4.2. Reducer root

```ts
// core/state/session.reducer.ts
import { createReducer, on } from '@ngrx/store';
import { SessionActions } from './session.actions';
import { initialSessionState } from './session.models';

export const sessionReducer = createReducer(
  initialSessionState,

  on(SessionActions.sessionRestored, (_, { user }) => ({
    user
  })),

  on(SessionActions.loggedOut, () => initialSessionState)
);
```

`sessionReducer` chỉ chuyển state đồng bộ, không đọc HTTP, không truy cập `localStorage` và không điều hướng. Những side effect thuộc service/Effect/luồng bootstrap có owner rõ.

### 4.3. Root registration không có nghĩa có quyền xác thực

Khi reducer nhận `sessionRestored`, nó lưu metadata của một phiên **đã được lớp xác thực kiểm tra**. Reducer không tự xác nhận token hay vai trò người dùng. Backend phải xác minh quyền cho từng API.

Ở logout, reset `session` là một bước; feature state và server cache riêng tư có thể **vẫn còn dữ liệu**. Cần quy trình reset/invalidation xuyên các owner, không nghĩ rằng `session.user=null` tự xóa mọi nhánh khác.

## 5. Feature Khóa học: actions diễn đạt sự kiện

Feature `courses` cần hai nhóm action:

1. **Course Page**: sự kiện UI — vào trang, bấm tải lại, chọn một khóa học.
2. **Courses API**: kết quả HTTP — tải thành công hoặc thất bại.

```ts
// features/courses/state/courses.actions.ts

import {
  createActionGroup,
  emptyProps,
  props
} from '@ngrx/store';

import { Course } from './courses.models';

export const CoursesPageActions = createActionGroup({
  source: 'Courses Page',
  events: {
    Entered: emptyProps(),
    'Reload Clicked': emptyProps(),
    'Course Selected': props<{ id: string }>()
  }
});

export const CoursesApiActions = createActionGroup({
  source: 'Courses API',
  events: {
    'Load Succeeded': props<{ courses: readonly Course[] }>(),
    'Load Failed': props<{ message: string }>()
  }
});
```

### 5.1. Tại sao tách action UI và API?

Một action `entered` không hứa HTTP đã thành công. Nó diễn đạt **người dùng/ứng dụng vào trang**; Effect có thể bắt đầu tải, còn `loadSucceeded` là kết quả thật.

Nếu chỉ có action `setCourses(courses)` được component gọi với dữ liệu từ HTTP do component tự subscribe, bạn đã phân tán logic tải, lỗi và hủy request ở nhiều nơi; Effect không còn kiểm soát luồng tải.

### 5.2. Action không phải method để sửa trực tiếp State

`store.dispatch(CoursesPageActions.courseSelected({id}))` gửi một sự kiện. Reducer quyết định cập nhật state nào. Component không gọi `store.setState` và không được tự sửa mảng trong selector.

Các action nên có payload tối thiểu, đủ mô tả sự kiện và không chứa object runtime khó serialize như `Subscription`, `HttpClient`, DOM element hoặc Signal function.

## 6. Feature reducer + `createFeature`

```ts
// features/courses/state/courses.reducer.ts

import { createFeature, createReducer, on } from '@ngrx/store';

import {
  CoursesApiActions,
  CoursesPageActions
} from './courses.actions';

import {
  initialCoursesState
} from './courses.models';

const reducer = createReducer(
  initialCoursesState,

  on(
    CoursesPageActions.entered,
    CoursesPageActions.reloadClicked,
    state => ({
      ...state,
      loading: true,
      error: null
    })
  ),

  on(
    CoursesPageActions.courseSelected,
    (state, { id }) => ({
      ...state,
      selectedId: id
    })
  ),

  on(
    CoursesApiActions.loadSucceeded,
    (state, { courses }) => ({
      ...state,
      items: courses,
      loading: false,
      error: null
    })
  ),

  on(
    CoursesApiActions.loadFailed,
    (state, { message }) => ({
      ...state,
      loading: false,
      error: message
    })
  )
);

export const coursesFeature = createFeature({
  name: 'courses',
  reducer
});
```

NgRx biết feature này theo tên **`courses`**, trùng key được đăng ký vào state tree. `createFeature` còn sinh các selector cơ bản tương ứng các field `items`, `selectedId`, `loading` và `error`, cùng selector cho toàn feature.

### 6.1. Vì sao `createFeature` hữu ích?

Thay vì phải viết thủ công:

```ts
// Cách cũ vẫn có thể dùng:
createFeatureSelector<CoursesState>('courses');
```

một feature object cung cấp các selector gắn với cùng tên và reducer:

```ts
coursesFeature.selectCoursesState
coursesFeature.selectItems
coursesFeature.selectSelectedId
coursesFeature.selectLoading
coursesFeature.selectError
```

Đặt tên/kiểu dữ liệu trong một `createFeature` giúp tránh tình trạng reducer đăng ký key `courseList` nhưng selector lại tìm key `courses`.

### 6.2. Tính bất biến của reducer

```ts
// SAI: sửa trực tiếp state đang có.
on(CoursesApiActions.loadSucceeded, (state, { courses }) => {
  state.items = courses;
  return state;
});
```

`CoursesState.items` trong ví dụ có `readonly`, nên TypeScript cũng có thể bắt lỗi gán. Ngay cả khi không dùng readonly, reducer không nên mutate object hiện tại: điều đó làm hỏng giả định về equality/memoization, thời gian và các công cụ debug.

Cách đúng là tạo state mới:

```ts
on(CoursesApiActions.loadSucceeded, (state, { courses }) => ({
  ...state,
  items: courses,
  loading: false,
  error: null
}));
```

Nếu cần cập nhật một item trong mảng, dùng `map`/spread hoặc `@ngrx/entity` theo ID; không gọi `push`/`splice` lên mảng state cũ.

### 6.3. `loading` và `error` thuộc feature nào?

`loading` ở đây nghĩa là **đang tải danh sách khóa học**, không phải mọi HTTP trong app. Tránh một boolean `globalLoading` duy nhất cho hàng chục request, vì nó không thể thể hiện nhiều tác vụ đang chạy cùng lúc.

Một UI cần phân biệt `initial loading`, `refresh`, `pagination` và `error` theo request có thể dùng một union state chi tiết hơn; ví dụ này cố ý giữ state nhỏ để tập trung vào việc thiết lập provider.

## 7. Feature selector dẫn xuất dữ liệu

Đừng lưu `selectedCourse` như một nguồn writable khi đã có `items` và `selectedId`. Dẫn xuất bằng selector:

```ts
// features/courses/state/courses.selectors.ts

import { createSelector } from '@ngrx/store';
import { coursesFeature } from './courses.reducer';

export const selectSelectedCourse = createSelector(
  coursesFeature.selectItems,
  coursesFeature.selectSelectedId,
  (items, id) =>
    id === null
      ? null
      : items.find(course => course.id === id) ?? null
);

export const selectCourseCount = createSelector(
  coursesFeature.selectItems,
  items => items.length
);

export const selectHasCourses = createSelector(
  selectCourseCount,
  count => count > 0
);
```

Selectors nên **thuần**: không gọi HTTP, không `dispatch` action, không ghi `localStorage`, không tạo `toSignal` hoặc `subscribe`.

### 7.1. `createSelector` memoize theo input

Khi các input selector giữ cùng identity và kết quả vẫn hợp lệ, NgRx có thể dùng lại kết quả memoized. Điều này giúp giảm phép tính dẫn xuất không cần thiết, nhưng không đồng nghĩa selector có cache server TTL hoặc tự biết khi nào refetch.

Không giữ dữ liệu server thành một mảng writable thứ hai ở component rồi dùng Effect để copy từ Store sang Signal. Component có thể đọc trực tiếp:

```ts
readonly courses = this.store.selectSignal(
  coursesFeature.selectItems
);

readonly selectedCourse = this.store.selectSignal(
  selectSelectedCourse
);
```

`Store.selectSignal` cung cấp Signal từ selector; không cần `toSignal(this.store.select(selector))` nếu bạn đã dùng API này.

### 7.2. Selector đúng trước/sau khi feature đăng ký

Nếu selector tìm `state.courses` nhưng feature reducer chưa được đăng ký, slice có thể không tồn tại và selector không nhận state mong đợi. Vì vậy **đăng ký `provideState` trong injector của route feature trước khi component bắt đầu dùng selector**.

Không giải quyết bằng cách đọc feature state ở root component trước khi lazy feature kích hoạt rồi mặc định nó luôn có dữ liệu. Muốn thông tin cần xuất hiện từ lúc bootstrap, cân nhắc đăng ký feature tại root.

## 8. Feature Effect: tải danh sách theo action

```ts
// features/courses/state/courses.effects.ts

import { Injectable, inject } from '@angular/core';
import { HttpClient } from '@angular/common/http';
import { Actions, createEffect, ofType } from '@ngrx/effects';
import {
  catchError,
  map,
  of,
  switchMap
} from 'rxjs';

import {
  CoursesApiActions,
  CoursesPageActions
} from './courses.actions';

import { Course } from './courses.models';

@Injectable()
export class CoursesEffects {
  private readonly actions$ = inject(Actions);
  private readonly http = inject(HttpClient);

  readonly loadCourses$ = createEffect(() =>
    this.actions$.pipe(
      ofType(
        CoursesPageActions.entered,
        CoursesPageActions.reloadClicked
      ),
      switchMap(() =>
        this.http.get<readonly Course[]>('/api/courses').pipe(
          map(courses =>
            CoursesApiActions.loadSucceeded({ courses })
          ),
          // Bắt lỗi trong inner để action tiếp theo còn tải được.
          catchError(() =>
            of(CoursesApiActions.loadFailed({
              message: 'Không thể tải danh sách khóa học.'
            }))
          )
        )
      )
    )
  );
}
```

### 8.1. Vì sao chọn `switchMap` cho ví dụ này?

Ở đây `entered` và `reloadClicked` đều yêu cầu **danh sách mới nhất**. Nếu request A chưa xong và người dùng reload B, `switchMap` unsubscribe request A rồi chuyển sang B. HTTP của Angular thường hủy request đang chờ khi unsubscribe ở client.

**Giới hạn:** unsubscribe không đảm bảo backend đã rollback side effect. Ví dụ dùng HTTP **GET**, không dùng `switchMap` cho thanh toán hoặc lệnh ghi bắt buộc hoàn tất nếu chưa có hợp đồng nghiệp vụ.

### 8.2. `catchError` nằm ở đâu?

Nếu đưa `catchError` ra ngoài toàn `actions$.pipe(...)` và trả `of(loadFailed)`, Effect có thể hoàn tất sau một lỗi, khiến các action tương lai không kích hoạt tải nữa. Ở đây, lỗi được bắt **trong inner HTTP** của `switchMap` nên nguồn action dài hạn vẫn sống.

### 8.3. Bản chất Effect là một nguồn action mới

Effect không nên sửa Store bằng cách gọi `store.setState`. Với mẫu có `createEffect` mặc định dispatch, Observable phát `loadSucceeded` hoặc `loadFailed`; NgRx dispatch các action đó, reducer mới cập nhật state.

Nếu có một Effect chỉ để analytics/logging và không phát action, dùng cấu hình `{ dispatch: false }` và thiết kế teardown/error riêng. Không dùng Effect làm nơi nhân bản state đã có trong selector.

## 9. Đăng ký feature ở lazy route

Đây là phần quan trọng nhất khi ứng dụng đã chia code theo tính năng: **root đã có Store**, feature chỉ cần đăng ký reducer và effect trong route khi được tải.

### 9.1. Route gốc chỉ khai báo entrypoint lazy

```ts
// src/app/app.routes.ts

import { Routes } from '@angular/router';

export const routes: Routes = [
  {
    path: 'courses',
    loadChildren: () =>
      import('./features/courses/courses.routes')
        .then(module => module.COURSES_ROUTES)
  },
  {
    path: '',
    redirectTo: 'courses',
    pathMatch: 'full'
  }
];
```

`loadChildren` ở đây tải **một tập Routes standalone**, không cần NgModule để lazy-load. Việc import dynamic chỉ kích hoạt khi router cần nhánh đó; root `app.config.ts` không eager import component feature.

### 9.2. Route con là owner đăng ký state/effect

```ts
// src/app/features/courses/courses.routes.ts

import { Routes } from '@angular/router';
import { provideState } from '@ngrx/store';
import { provideEffects } from '@ngrx/effects';

import { coursesFeature } from './state/courses.reducer';
import { CoursesEffects } from './state/courses.effects';

export const COURSES_ROUTES: Routes = [
  {
    path: '',
    providers: [
      // Thêm key "courses" vào Store gốc.
      provideState(coursesFeature),

      // Effect được gắn với injector của route này.
      provideEffects(CoursesEffects)
    ],
    children: [
      {
        path: '',
        loadComponent: () =>
          import('./courses-list.component')
            .then(module => module.CoursesListComponent)
      },
      {
        path: ':id',
        loadComponent: () =>
          import('./course-details.component')
            .then(module => module.CourseDetailsComponent)
      }
    ]
  }
];
```

**Ý nghĩa của cấu trúc này:**

- Khi router xử lý feature `courses`, route-level providers tạo môi trường DI cho nhánh.
- `provideState(coursesFeature)` đăng ký reducer theo key `courses` vào **Store gốc**.
- `provideEffects(CoursesEffects)` đăng ký effect theo phạm vi phù hợp.
- Component list và detail có thể sử dụng cùng Store/selector của feature.
- Không cần gọi `provideStore()` ở đây.

### 9.3. Vì sao đặt provider ở route cha thay vì hai route con?

Nếu đăng ký `provideState(coursesFeature)` trong cả route danh sách và route chi tiết, bạn có thể **đăng ký cùng feature nhiều lần** khi điều hướng qua các nhánh. Nếu Effects cũng đăng ký trùng, action `entered` có thể dẫn tới nhiều HTTP hoặc nhiều success action.

Đặt provider ở **route cha chung** biểu đạt một owner cho cả feature. Các màn hình con dùng cùng đăng ký.

### 9.4. `providers` của route không giống `providers` của component

`provideStore`, `provideState` và `provideEffects` thuộc dạng provider dành cho **environment injector** ở app/route/module phù hợp.

```ts
// Không nên đặt environment provider vào Component.providers:
@Component({
  providers: [
    // provideState(coursesFeature)   // SAI vị trí
  ]
})
class WrongComponent {}
```

Với standalone Angular, khai báo ở:

```ts
// ApplicationConfig.providers
// hoặc Routes[].providers
providers: [
  provideState(coursesFeature),
  provideEffects(CoursesEffects)
]
```

Nếu muốn state **riêng từng component instance**, một feature slice trong root Store không tự trở thành instance riêng chỉ nhờ khai báo provider component. Với state UI riêng view, dùng `signal` hoặc service được cung cấp cấp component; với NgRx Store cần thiết kế instance/key rõ ràng.

### 9.5. Lưu ý về vòng đời route

Route provider có thể được khởi tạo trong một environment injector được Router duy trì theo cấu hình route/reuse. **Không mặc định rằng rời URL `/courses` là NgRx tự xóa mọi bản ghi trong state `courses`**.

Cần phân biệt:

- **Code splitting/lazy loading**: khi nào mã feature được tải.
- **Registration**: khi nào reducer/effect được gắn vào Store.
- **State reset**: sự kiện nào làm dữ liệu trở về initial state.
- **Eviction/cache invalidation**: lúc nào xóa dữ liệu server cũ.
- **Injector destruction**: thời điểm scope DI thực sự kết thúc.

Khi cần xóa khi logout, đổi tenant hoặc bắt đầu wizard mới, dùng action reset hay một cơ chế lifecycle có hợp đồng rõ, không đoán dựa trên việc URL đổi.

## 10. Đọc và ghi state từ component

```ts
// features/courses/courses-list.component.ts

import { Component, OnInit, inject } from '@angular/core';
import { Store } from '@ngrx/store';

import { CoursesPageActions } from './state/courses.actions';
import { coursesFeature } from './state/courses.reducer';
import {
  selectCourseCount,
  selectSelectedCourse
} from './state/courses.selectors';

@Component({
  selector: 'app-courses-list',
  standalone: true,
  template: `
    <h2>Khóa học</h2>

    <button
      type="button"
      (click)="reload()"
      [disabled]="loading()"
    >
      Tải lại
    </button>

    @if (loading()) {
      <p>Đang tải khóa học...</p>
    }

    @if (error(); as message) {
      <p role="alert">{{ message }}</p>
    }

    <p>Số khóa học: {{ count() }}</p>

    <ul>
      @for (course of courses(); track course.id) {
        <li>
          <button
            type="button"
            (click)="selectCourse(course.id)"
          >
            {{ course.title }}
          </button>
        </li>
      } @empty {
        @if (!loading() && !error()) {
          <li>Chưa có khóa học.</li>
        }
      }
    </ul>

    @if (selectedCourse(); as course) {
      <p>Đã chọn: {{ course.title }}</p>
    }
  `
})
export class CoursesListComponent implements OnInit {
  private readonly store = inject(Store);

  // Cùng selector, không tạo subscription tay trong template.
  readonly courses = this.store.selectSignal(
    coursesFeature.selectItems
  );

  readonly loading = this.store.selectSignal(
    coursesFeature.selectLoading
  );

  readonly error = this.store.selectSignal(
    coursesFeature.selectError
  );

  readonly count = this.store.selectSignal(selectCourseCount);

  readonly selectedCourse = this.store.selectSignal(
    selectSelectedCourse
  );

  ngOnInit(): void {
    this.store.dispatch(CoursesPageActions.entered());
  }

  reload(): void {
    this.store.dispatch(CoursesPageActions.reloadClicked());
  }

  selectCourse(id: string): void {
    this.store.dispatch(
      CoursesPageActions.courseSelected({ id })
    );
  }
}
```

Component:

- Chỉ **dispatch action** cho thay đổi thuộc Store.
- Đọc state bằng `selectSignal`, phù hợp với Angular Signals.
- Không gọi HTTP, không tự đẩy `loading=false` sau response.
- Không tạo `toSignal` nhiều lần trong getter/template.
- Có thể vẫn có local `signal` cho modal, tab, input form chưa commit.

### 10.1. Vì sao không tự subscribe selector?

Với Observable API truyền thống, component có thể dùng:

```ts
readonly courses$ = this.store.select(
  coursesFeature.selectItems
);
```

rồi dùng `AsyncPipe`. Nếu chỉ cần Signal để đọc trong template, `selectSignal` tránh một cầu nối `toSignal` tự tạo. Không nên:

```ts
// Không cần; tạo bridge mới nếu được gọi trong getter:
get courses() {
  return toSignal(
    this.store.select(coursesFeature.selectItems),
    { initialValue: [] }
  );
}
```

Cách này có thể tạo nhiều subscription và còn có thể vi phạm injection/reactive context. Chọn một API đọc ổn định theo lifecycle component.

### 10.2. Component detail có thể dùng cùng feature

Route `:id` có thể đọc `ActivatedRoute.paramMap` để lấy ID và dispatch một action tương ứng. Nếu người dùng truy cập trực tiếp URL chi tiết mà danh sách chưa từng tải, selector `selectSelectedCourse` có thể trả `null`.

Do đó **không giả định chỉ cần chọn ID là đã có dữ liệu chi tiết**. Một feature hoàn chỉnh thường có effect `detailRequested({id})` và selector theo entity ID, hoặc dùng query cache/resource theo ID để tải chi tiết. Ví dụ ở đây cố ý chỉ hiện danh sách để trọng tâm nằm ở provider setup.

## 11. Các cấu hình hợp lệ khác: eager feature và root-only

### 11.1. Đăng ký feature ngay ở root

Nếu feature được dùng ngay khi app khởi chạy, có thể đăng ký eager:

```ts
export const appConfig: ApplicationConfig = {
  providers: [
    provideRouter(routes),
    provideHttpClient(),
    provideStore({ session: sessionReducer }),

    // Courses được đăng ký ngay khi bootstrap.
    provideState(coursesFeature),

    // Root effect infrastructure và feature effect.
    provideEffects(CoursesEffects)
  ]
};
```

Trong mô hình này, **không đồng thời giữ** `provideState(coursesFeature)` và `provideEffects(CoursesEffects)` ở lazy route. Chọn **một nơi đăng ký** cho cùng một feature/effect.

### 11.2. Root Store rỗng, mọi feature lazy

```ts
providers: [
  provideRouter(routes),
  provideHttpClient(),
  provideStore(),
  provideEffects()
]
```

Root không bắt buộc có một reducer `session` nếu ứng dụng chưa cần. Các feature có thể đăng ký `provideState(...)` khi nhánh route của chúng được sử dụng.

### 11.3. Root + feature theo cùng key

```ts
// Anti-pattern: root đã có "courses" ...
provideStore({
  courses: coursesReducer
});

// ... route lại đăng ký key "courses" một lần nữa:
provideState('courses', coursesReducer);
```

Đừng coi việc này là hai lớp state khác nhau. Nó là **cùng tên nhánh**, có nguy cơ trùng registration/override state và lifecycle khó dự đoán.

Nếu một feature cần tải lazy, chỉ đăng ký trong route. Nếu cần sẵn ngay từ đầu, đăng ký root **một lần**.

### 11.4. `provideState` bằng tên và reducer

Ngoài feature object, có thể dùng:

```ts
provideState('courses', reducer);
```

nhưng `provideState(coursesFeature)` gắn rõ tên/reducer/selector từ cùng một nguồn nên thường ít sai hơn. Điều quan trọng nhất là tên đăng ký khớp với selector.

## 12. NgModule: `forRoot`/`forFeature` khi dự án chưa chuyển sang standalone

Không phải ứng dụng Angular nào cũng dùng `bootstrapApplication`. Với dự án NgModule, NgRx có API tương ứng:

| Standalone/Environment providers | NgModule |
| --- | --- |
| `provideStore({session:sessionReducer})` | `StoreModule.forRoot({session:sessionReducer})` |
| `provideEffects()` | `EffectsModule.forRoot([])` |
| `provideState(coursesFeature)` | `StoreModule.forFeature(coursesFeature.name, coursesFeature.reducer)` |
| `provideEffects(CoursesEffects)` trong feature | `EffectsModule.forFeature([CoursesEffects])` |
| `provideStoreDevtools({...})` | `StoreDevtoolsModule.instrument({...})` |

### 12.1. Root NgModule

```ts
// app.module.ts — chỉ dùng trong kiến trúc NgModule cũ.
// Giả định AppComponent là component không standalone.

import { NgModule } from '@angular/core';
import { BrowserModule } from '@angular/platform-browser';
import { HttpClientModule } from '@angular/common/http';

import { StoreModule } from '@ngrx/store';
import { EffectsModule } from '@ngrx/effects';

import { AppComponent } from './app.component';
import { sessionReducer } from './core/state/session.reducer';

@NgModule({
  declarations: [AppComponent],
  imports: [
    BrowserModule,
    HttpClientModule,
    StoreModule.forRoot({
      session: sessionReducer
    }),
    EffectsModule.forRoot([])
  ],
  bootstrap: [AppComponent]
})
export class AppModule {}
```

Trong ví dụ `AppModule`, `AppComponent` được giả định khai báo `standalone: false` nên thuộc `declarations`. Nếu component là standalone thì chuyển nó sang `imports` thay vì `declarations` và cấu hình bootstrap tương ứng. Ở kiến trúc mới, `provideHttpClient()` và standalone app config thường là lựa chọn phù hợp hơn. Ví dụ NgModule nhằm giúp bạn **hiểu và bảo trì codebase hiện có**, không khuyến nghị dùng đồng thời cả hai kiểu bootstrap.

### 12.2. Lazy feature NgModule

```ts
// courses.module.ts — ví dụ cho kiến trúc NgModule cũ.

import { CommonModule } from '@angular/common';
import { NgModule } from '@angular/core';
import { RouterModule } from '@angular/router';
import { StoreModule } from '@ngrx/store';
import { EffectsModule } from '@ngrx/effects';

import { CoursesListComponent } from './courses-list.component';
import { coursesFeature } from './state/courses.reducer';
import { CoursesEffects } from './state/courses.effects';

@NgModule({
  imports: [
    CommonModule,

    // CourseListComponent ở ví dụ là standalone,
    // nên được import chứ không declaration.
    CoursesListComponent,

    RouterModule.forChild([
      { path: '', component: CoursesListComponent }
    ]),

    StoreModule.forFeature(
      coursesFeature.name,
      coursesFeature.reducer
    ),
    EffectsModule.forFeature([CoursesEffects])
  ]
})
export class CoursesModule {}
```

Root Router có thể lazy-load module này với `loadChildren` trỏ đến `CoursesModule`. Khi chuyển sang standalone routes, dùng `provideState/provideEffects` thay đăng ký trong NgModule; **không giữ cả hai cùng đăng ký một feature**.

### 12.3. Không trộn `forRoot` và `provideStore` cùng tầng bootstrap

Một ứng dụng trong quá trình migration có thể dùng cả NgModule feature và standalone component, nhưng **hạ tầng root Store chỉ nên được đăng ký một lần**.

Ví dụ không đúng:

```ts
// Sai về ý định: vừa StoreModule.forRoot(...) ở module root
// vừa provideStore(...) ở app bootstrap cho cùng app.
```

Khi migration, xác định root bootstrap đang theo kiến trúc nào, chuyển các provider root có kiểm soát, sau đó chuyển feature theo từng bước và kiểm tra không có duplicate Effects.

## 13. Ranh giới provider, code splitting và lifecycle

Đặt `provideState` đúng chỗ giúp cấu trúc feature rõ ràng, nhưng không giải quyết tự động mọi vấn đề vòng đời.

### 13.1. Mỗi provider có một phạm vi

```text
Application environment injector
   ├── NgRx root Store
   ├── Root Effects infrastructure
   ├── Session root reducer
   └── Router
        │
        ▼
Courses route environment injector
   ├── provideState(coursesFeature)
   ├── provideEffects(CoursesEffects)
   └── child routes / components
```

Đây là sơ đồ DI/registration, **không** phải hai bản Store. Feature route tiêu thụ cùng root `Store` đã được tạo ở application injector.

### 13.2. Lazy code chưa tải và feature state chưa đăng ký

Khi người dùng chưa truy cập route `courses`, code của feature có thể chưa được nạp và reducer `courses` chưa đăng ký. Một component **ngoài feature** không nên giả định `state.courses` đã có ngay lúc bootstrap.

Nếu header toàn ứng dụng cần số lượng khóa học trước khi route mở, có thể:

- Đặt một **summary riêng** ở root với API riêng.
- Đăng ký phần state thực sự cần sớm ở root.
- Dùng một repository/query service có lifecycle phù hợp.

Không eager import cả feature lớn chỉ để một badge nhỏ có dữ liệu.

### 13.3. Rời route không mặc định xóa `courses`

NgRx Store quản lý state tree; route activation/reuse quyết định injector và provider lifecycle. Không nên dựa vào điều hướng để tự động reset state đúng ý nghiệp vụ. Nếu UX yêu cầu:

- Vào trang mới lần đầu: reset filter và selection khi thực sự cần.
- Trở lại danh sách: có thể giữ bộ lọc/selection.
- Đăng xuất: xóa data riêng tư.
- Đổi tenant: clear state và cache của tenant cũ.

thì định nghĩa **action/event** cho các ranh giới này.

### 13.4. Các Effects bị đăng ký hai lần sẽ nguy hiểm thế nào?

Một effect lắng nghe `entered` và phát HTTP `GET /api/courses`. Nếu hai instance Effect cùng subscribe vào action stream, **một action có thể tạo hai request**.

Khi gặp triệu chứng request trùng sau khi mở feature, rà soát:

1. Effect có ở root `provideEffects` **và** route `provideEffects` không?
2. Feature route/module có bị import/đăng ký hai lần không?
3. Component có dispatch `entered` hai lần ngoài ý muốn không?
4. HTTP call có được thực hiện cả trong component lẫn Effect không?
5. Dev mode có khiến bạn hiểu nhầm log từ hai nguồn không?

Không sửa bằng `shareReplay` mù quáng trên mỗi `http.get` tạo mới; hãy giải quyết **owner của request và registration** trước.

## 14. Thiết kế root, feature và local state cùng tồn tại

Có NgRx không có nghĩa mọi thứ phải vào Store.

| Dữ liệu | Vị trí gợi ý | Lý do |
| --- | --- | --- |
| `session.user` | Root Store/service | Dùng xuyên nhiều feature |
| `courses.items` | Feature Store hoặc server query cache | Thuộc tính năng và dữ liệu server |
| `courses.selectedId` | Feature state hoặc route param | Cần chia sẻ trong một phạm vi |
| `dialogOpen` | Local `signal` | Chỉ thuộc view/dialog |
| `searchDraftTerm` | Local `FormControl` | Đang nhập, chưa commit |
| `appliedFilters` | Feature state hoặc Router query params | Có nhiều consumer và navigation |
| `selectedCourse` | Selector từ `items` và `selectedId` | Derived, không là nguồn ghi mới |
| `loading/error` của request khóa học | Feature request state | Không cần global loading chung |
| `courseDetail(id)` đã tải | Feature entity state hoặc query cache theo ID | Server authoritative, cần invalidation |

### 14.1. NgRx Store không tự có server-cache TTL

NgRx lưu dữ liệu theo reducer. Nếu bạn muốn danh sách theo query với cache 60 giây, invalidation sau `PATCH` hoặc dedupe request khi nhiều component cùng hỏi key, **phải thiết kế thêm chính sách**.

Một selector memoize là cache **phép tính dẫn xuất**, không phải cache HTTP. Cần phân biệt hai khái niệm này.

### 14.2. Khi nào chọn `@ngrx/signals` SignalStore?

`@ngrx/signals` dùng những API như `signalStore`, `withState`, `withComputed`, `withMethods` để tạo store dựa trên Signals. Nó có thể phù hợp cho feature state nhỏ hoặc state theo scope DI.

Nhưng `signalStore` không phải là một alias của `createFeature` hay `provideState`:

- `@ngrx/store` tổ chức action/reducer/selectors/effects trên state tree.
- `@ngrx/signals` xây state và method theo Signal-based store.
- Có thể cùng tồn tại trong một ứng dụng, nhưng phải xác định **một owner cho mỗi dữ liệu**.

Không chuyển qua SignalStore chỉ vì muốn “có Signal”: NgRx Store đã có `selectSignal`.

## 15. Chống race và request identity khi feature có bộ lọc

Ví dụ hiện tại dùng `GET /api/courses` không tham số. Nếu feature có `filters` và người dùng chọn A rồi B nhanh, chỉ dispatch kết quả `loadSucceeded({courses})` có thể chưa đủ khi có nhiều nguồn HTTP ngoài Effect.

### 15.1. Thêm query key

```ts
interface CoursesQuery {
  readonly term: string;
  readonly category: string;
  readonly sort: 'recent' | 'title';
}

function keyOf(query: CoursesQuery): string {
  return JSON.stringify([
    query.term.trim(),
    query.category,
    query.sort
  ]);
}
```

Khi bắt đầu tải, action có thể mang `queryKey`. Khi thành công, success action cũng mang key/requestId để reducer chỉ nhận response thuộc truy vấn còn hiệu lực.

### 15.2. `A → B → A` cần phân biệt lượt request

```text
A#1 bắt đầu (chậm)
B#2 bắt đầu
A#3 bắt đầu (mới), trả kết quả revision mới
A#1 về muộn, cùng key A nhưng là request cũ
```

Chỉ so `response.queryKey === currentKey` không phân biệt A#1 với A#3. Với state được ghi từ nhiều Effect/API hoặc nguồn không hủy được, cần **requestId/generation**. Reducer có thể kiểm tra:

```ts
// Minh họa logic, không phải reducer hoàn chỉnh.
if (action.requestId !== state.activeRequestId) {
  return state;
}
```

Với một pipeline `switchMap` thuần và `HttpClient`, subscription inner cũ đã bị bỏ khi emission mới tới, nhưng reducer guard có thể giúp khi hệ thống có **nhiều writer hoặc nhiều kênh kết quả**.

### 15.3. Đừng dùng `switchMap` cho mọi mutation

`switchMap` hợp lý cho **đọc dữ liệu cần kết quả mới nhất**. Đối với lưu bản nháp, gửi đơn hàng hoặc thanh toán, client unsubscribe không bảo đảm backend chưa commit. Cần chọn `concatMap`, `exhaustMap`, `mergeMap` hoặc server-side idempotency/version theo nghiệp vụ.

## 16. SSR và security: root Store không phải bộ nhớ dùng chung an toàn cho mọi request

Khi ứng dụng có Angular SSR, phải phân biệt **store trên một request render** với state/module singleton có thể tồn tại trong process server.

### 16.1. Không lưu private state ở biến module-level

```ts
// KHÔNG nên dùng cho session của người dùng khi SSR:
const globalSession = {
  userId: 'someone'
};
```

Một biến module-level có thể được dùng lại giữa các SSR request, gây nguy cơ rò dữ liệu. Cần cô lập dữ liệu phiên theo request/injector thích hợp, đúng cơ chế xác thực và transfer/hydration của ứng dụng.

### 16.2. Store không tự xác thực action

Người dùng có thể sửa dữ liệu client hoặc gọi API trực tiếp. Action `sessionRestored` và selector `signedIn` chỉ là biểu diễn trạng thái giao diện; **server vẫn xác minh quyền**.

Không đưa token, mật khẩu, dữ liệu nhạy cảm không cần thiết vào action payload/Devtools. Đăng xuất phải phối hợp reset feature state/cache riêng tư và hủy request còn chờ theo security scope.

### 16.3. Hydration và hai lần fetch

Nếu SSR đã tải danh sách, client có thể bắt đầu một HTTP mới sau hydrate nếu không có cơ chế chuyển state/cache phù hợp. Đừng mặc định mọi Effect được gọi trong SSR sẽ không chạy lại phía browser. Cần kiến trúc transfer state, request dedupe hoặc policy revalidation dựa trên phiên bản Angular/NgRx trong dự án.

## 17. Kiểm thử reducer và selector độc lập

Reducer và selector có thể kiểm tra mà **không cần TestBed**, vì chúng là phép tính thuần.

### 17.1. Reducer nhận action `entered`

```ts
import { CoursesPageActions, CoursesApiActions } from './courses.actions';
import {
  initialCoursesState
} from './courses.models';
import { coursesFeature } from './courses.reducer';

describe('courses reducer', () => {
  it('bắt đầu loading khi vào trang', () => {
    const next = coursesFeature.reducer(
      initialCoursesState,
      CoursesPageActions.entered()
    );

    expect(next.loading).toBeTrue();
    expect(next.error).toBeNull();
    expect(next.items).toEqual([]);
  });

  it('đưa danh sách từ loadSucceeded vào state', () => {
    const courses = [
      { id: 'c1', title: 'Angular Signals', level: 'basic' }
    ] as const;

    const next = coursesFeature.reducer(
      initialCoursesState,
      CoursesApiActions.loadSucceeded({ courses })
    );

    expect(next.items).toEqual(courses);
    expect(next.loading).toBeFalse();
    expect(initialCoursesState.items).toEqual([]);
  });
});
```

### 17.2. Selector kiểm tra giá trị dẫn xuất

```ts
import { selectSelectedCourse } from './courses.selectors';

describe('courses selectors', () => {
  it('tìm đúng course theo selectedId', () => {
    const courses = [
      { id: 'c1', title: 'Angular Signals', level: 'basic' },
      { id: 'c2', title: 'RxJS', level: 'advanced' }
    ] as const;

    const result = selectSelectedCourse.projector(
      courses,
      'c2'
    );

    expect(result?.title).toBe('RxJS');
  });

  it('không có course khi chưa chọn', () => {
    const result = selectSelectedCourse.projector(
      [],
      null
    );

    expect(result).toBeNull();
  });
});
```

`projector` ở đây kiểm thử riêng phần dẫn xuất; test không xác minh key `courses` đã được đăng ký đúng trong state tree. Kiểm thử tích hợp provider ở mục tiếp theo làm việc đó.

## 18. Kiểm thử đăng ký root + feature provider

### 18.1. Một TestBed có root Store và một feature

```ts
import { TestBed } from '@angular/core/testing';
import { Store, provideState, provideStore } from '@ngrx/store';

import { sessionReducer } from '../../core/state/session.reducer';
import {
  CoursesApiActions
} from './courses.actions';
import {
  coursesFeature
} from './courses.reducer';

describe('NgRx root + feature integration', () => {
  beforeEach(() => {
    TestBed.configureTestingModule({
      providers: [
        provideStore({
          session: sessionReducer
        }),
        provideState(coursesFeature)
      ]
    });
  });

  it('đọc được slice courses khi đã đăng ký feature', () => {
    const store = TestBed.inject(Store);
    const courses = store.selectSignal(
      coursesFeature.selectItems
    );

    expect(courses()).toEqual([]);

    store.dispatch(CoursesApiActions.loadSucceeded({
      courses: [
        { id: 'c1', title: 'NgRx Basics', level: 'basic' }
      ]
    }));

    expect(courses().map(course => course.id))
      .toEqual(['c1']);
  });
});
```

Test này chứng minh **đăng ký đúng feature key và reducer**. Không cần chạy Router thật để xác minh reducer hoạt động, nhưng chưa chứng minh lazy-route provider được kích hoạt đúng thời điểm.

### 18.2. `provideMockStore` cho component chỉ cần selector

```ts
import { TestBed } from '@angular/core/testing';
import { Store } from '@ngrx/store';
import { provideMockStore } from '@ngrx/store/testing';

import { coursesFeature } from './courses.reducer';
import { initialCoursesState } from './courses.models';

describe('component store consumer', () => {
  it('có thể đọc selector bằng mock Store', () => {
    TestBed.configureTestingModule({
      providers: [
        provideMockStore({
          initialState: {
            courses: {
              ...initialCoursesState,
              items: [
                {
                  id: 'c2',
                  title: 'RxJS Operators',
                  level: 'advanced'
                }
              ]
            }
          }
        })
      ]
    });

    const store = TestBed.inject(Store);
    const items = store.selectSignal(coursesFeature.selectItems);

    expect(items().length).toBe(1);
    expect(items()[0].id).toBe('c2');
  });
});
```

`provideMockStore` hữu ích khi cần kiểm tra component dispatch/selector mà không chạy đầy đủ reducer hoặc Effects. Nhưng test MockStore **không chứng minh feature provider được đăng ký đúng tại route thật**.

### 18.3. Cần thêm RouterTestingHarness khi kiểm tra lazy route

Muốn bảo đảm `/courses` thực sự đăng ký `provideState` và `provideEffects` khi điều hướng, viết test tích hợp router với `provideRouter(routes)` và `RouterTestingHarness` (theo phiên bản Angular của dự án), rồi:

1. Trước khi vào `/courses`, xác định feature chưa được kích hoạt theo chính sách app.
2. Navigate đến `/courses`.
3. Khẳng định component render và selector đọc đúng initial feature state.
4. Dispatch `entered`, xác nhận Effect gọi HTTP.
5. Navigate sang detail và xác định state được giữ/reset đúng theo **chính sách đã định**, không suy đoán dựa vào URL.
6. Nếu rời hẳn feature, kiểm tra hành vi theo Router reuse và lifecycle thực tế.

MockStore chỉ phù hợp kiểm tra hành vi component; test Router mới phản ánh chuyện route-level providers được lắp đúng ở runtime.

## 19. Kiểm thử Effects và hủy HTTP lỗi thời

Một test Effect có thể chạy với Store và HTTP giả; không gọi API thật.

```ts
import { TestBed } from '@angular/core/testing';
import { Store, provideState, provideStore } from '@ngrx/store';
import { provideEffects } from '@ngrx/effects';
import { provideHttpClient } from '@angular/common/http';
import {
  HttpTestingController,
  provideHttpClientTesting
} from '@angular/common/http/testing';

import {
  CoursesPageActions
} from './courses.actions';
import {
  coursesFeature
} from './courses.reducer';
import { CoursesEffects } from './courses.effects';

describe('CoursesEffects HTTP integration', () => {
  let store: Store;
  let httpMock: HttpTestingController;

  beforeEach(() => {
    TestBed.configureTestingModule({
      providers: [
        provideStore(),
        provideState(coursesFeature),
        provideEffects(CoursesEffects),
        provideHttpClient(),
        provideHttpClientTesting()
      ]
    });

    store = TestBed.inject(Store);
    httpMock = TestBed.inject(HttpTestingController);
  });

  afterEach(() => {
    httpMock.verify({ ignoreCancelled: true });
  });

  it('reload thay request cũ bằng request mới', () => {
    store.dispatch(CoursesPageActions.entered());

    const requestA = httpMock.expectOne('/api/courses');

    // A chưa hoàn tất, người dùng reload.
    store.dispatch(CoursesPageActions.reloadClicked());

    // switchMap unsubscribe HTTP A.
    expect(requestA.cancelled).toBeTrue();

    const requestB = httpMock.expectOne('/api/courses');

    requestB.flush([
      {
        id: 'c2',
        title: 'Angular Reactive Programming',
        level: 'advanced'
      }
    ]);

    const items = store.selectSignal(
      coursesFeature.selectItems
    );

    expect(items().map(item => item.id)).toEqual(['c2']);
  });

  it('HTTP lỗi không làm Effect chết', () => {
    store.dispatch(CoursesPageActions.entered());

    httpMock.expectOne('/api/courses').flush('Service Unavailable', {
      status: 503,
      statusText: 'Service Unavailable'
    });

    const error = store.selectSignal(
      coursesFeature.selectError
    );

    expect(error()).toBe(
      'Không thể tải danh sách khóa học.'
    );

    // Sau lỗi, action mới vẫn phải tạo request.
    store.dispatch(CoursesPageActions.reloadClicked());

    httpMock.expectOne('/api/courses').flush([]);

    expect(error()).toBeNull();
  });
});
```

Các test trên xác minh:

- Chỉ một HTTP đang có quyền cung cấp kết quả mới nhất của Effect.
- `switchMap` hủy subscription HTTP cũ.
- `catchError` ở inner cho phép action tiếp theo tiếp tục chạy.
- Reducer nhận `loadSucceeded/loadFailed` và update state tương ứng.

**Quan trọng:** `requestA.cancelled` là thông tin của HTTP testing backend. Nó **không khẳng định server production đã ngừng xử lý request**. Nếu test phụ thuộc scheduling riêng của NgRx/Angular phiên bản dự án, sử dụng cơ chế flush/scheduler test phù hợp thay vì thêm delay thật.

## 20. Chẩn đoán lỗi provider trong dự án thật

### 20.1. Feature selector trả `undefined` hoặc sai dữ liệu

Kiểm tra theo trình tự:

1. `provideStore` hoặc `StoreModule.forRoot` đã đăng ký chưa?
2. `provideState(coursesFeature)` có được kích hoạt trong injector của route không?
3. `coursesFeature.name` có đúng là key `courses` mà state tree đang dùng không?
4. Component có được khởi tạo ngoài feature route (ví dụ dialog root) trước khi reducer đăng ký không?
5. Có đăng ký feature bằng tên khác mà selector vẫn đọc `courses` không?
6. Test có đang dùng MockStore initialState sai shape không?

Không sửa bằng non-null assertion hoặc `as any` ngay lập tức; phải làm rõ **state shape và thời điểm feature được đăng ký**.

### 20.2. Một click gọi HTTP hai lần

Kiểm tra:

- Effect class có hai provider registration?
- Component dispatch action hai lần?
- Component vừa gọi HTTP tay vừa dispatch?
- Có hai Effect cùng lắng nghe action và gọi cùng endpoint?
- Route registration được lặp ngoài ý muốn?

Chỉ có **một nơi chịu trách nhiệm HTTP** theo một yêu cầu nghiệp vụ, trừ khi bạn chủ ý thiết kế nhiều consumer với request deduplication.

### 20.3. Rời route rồi quay lại vẫn có dữ liệu

Đây **không mặc định là bug**. Root Store/feature reducer có thể giữ state sau lần rời route; router có thể giữ một phần injector/route. Hãy xác định yêu cầu UX:

- Giữ danh sách/filter để quay lại nhanh?
- Refetch sau TTL?
- Reset selection khi rời?
- Xóa dữ liệu theo session khi logout?

Định nghĩa action lifecycle/invalidation phù hợp. Đừng ép hủy/tạo Store mỗi lần navigation chỉ để giả lập reset.

### 20.4. Devtools hiển thị action nhưng state không đổi

Có thể action chưa được reducer xử lý, feature reducer chưa đăng ký, payload không thỏa điều kiện guard, hoặc selector đang đọc nhánh khác. Kiểm tra action type, reducer `on(...)`, feature name, registration và state sau action.

### 20.5. Feature cần đọc root session

Trong component/Effect của feature, có thể `select` từ root `session` vì cùng Store tree. Không tạo một bản sao `session.user` writable trong mỗi feature chỉ để hiển thị tên người dùng. Nếu feature cần tạo query key theo user/tenant, đưa **identity scope** vào query/cache key và có chính sách reset khi session đổi.

## 21. Bài tập thực hành

Xây dựng ứng dụng Angular standalone có **root session state** và **lazy feature khóa học**. Các dữ liệu dưới đây là tình huống học tập độc lập, không được giả định là tài nguyên đã tồn tại trên server thật.

### 21.1. Cấu trúc đề bài

- Root key: `session`.
- Feature key: `courses`.
- Root session ban đầu: `{ user: null }`.
- Feature state ban đầu: `{ items: [], selectedId: null, loading: false, error: null }`.
- Route: `/courses` lazy-load một file `courses.routes.ts`.
- API giả định: `GET /api/courses`.
- Một khóa học có `id`, `title` và `level` (`basic` hoặc `advanced`).

Backend giả cho request đầu thành công:

```json
[
  { "id": "C101", "title": "Angular Signals", "level": "basic" },
  { "id": "C202", "title": "RxJS nâng cao", "level": "advanced" }
]
```

### 21.2. Yêu cầu cấu hình

1. Tạo `app.config.ts` với `provideRouter(routes)`, `provideHttpClient()`, **một** `provideStore({session:sessionReducer})`, `provideEffects()` và Devtools chỉ ở dev.
2. Tạo `courses.models.ts`, `courses.actions.ts`, `courses.reducer.ts` và `courses.selectors.ts`; dùng `createFeature({ name:'courses', reducer })`.
3. Trong `courses.routes.ts`, đăng ký **`provideState(coursesFeature)`** và **`provideEffects(CoursesEffects)`** ở route cha; không gọi `provideStore()` tại đây.
4. Tạo component danh sách đọc bằng `store.selectSignal(coursesFeature.selectItems)`, `selectLoading` và `selectError`.
5. Khi vào trang, dispatch `CoursesPageActions.entered()` để Effect tải danh sách.
6. Khi chọn `C202`, dispatch action chọn khóa học; `selectSelectedCourse` phải trả khóa học `C202` nếu items đã tải.
7. Nút tải lại dispatch `reloadClicked()`; nếu request A còn chờ, request B được quyền thay A theo `switchMap`.
8. Viết phương án tương đương cho NgModule `forRoot/forFeature` nhưng **không đăng ký cả hai kiểu đồng thời**.
9. Nêu event/action reset dữ liệu theo phiên người dùng, tránh để khóa học private của U1 được dùng sau khi U2 đăng nhập.
10. Đề xuất test provider, reducer, selector, Effect và lazy route.

### 21.3. Ca A — root và feature

- Bootstrap ứng dụng: `session.user=null`.
- Vào `/courses`: feature `courses` được đăng ký.
- Dispatch `entered`: `loading=true`.
- HTTP trả hai khóa học C101/C202: `loading=false`, `items.length=2`.
- Chọn C202: selector `selectSelectedCourse` trả `{id:'C202',title:'RxJS nâng cao',level:'advanced'}`.

**Kỳ vọng:** chỉ có **một Store gốc** và một feature key `courses`; component không giữ bản copy writable của `items`.

### 21.4. Ca B — request trả theo thứ tự bất lợi

- Request A bắt đầu do `entered` nhưng còn pending.
- Người dùng bấm **Tải lại**, tạo request B.
- B trả response chứa một khóa học `{id:'C303',title:'NgRx Store',level:'basic'}`.
- Request A đã bị unsubscribe khi B được kích hoạt.

**Kỳ vọng:** `items` cuối cùng chỉ chứa C303. Kiểm thử với `HttpTestingController` cần xác nhận `requestA.cancelled=true`; **không flush** request đã cancelled như một request hợp lệ.

### 21.5. Ca C — lỗi HTTP rồi thử lại

- Request đầu trả HTTP 503.
- `error` chứa thông báo, `loading=false`.
- Người dùng bấm tải lại.
- Request tiếp theo trả `[]` thành công.

**Kỳ vọng:** `error=null`, `loading=false`, `items=[]`; Effect vẫn hoạt động vì `catchError` được đặt trong inner HTTP.

### 21.6. Tự đối chiếu

| Ca | Kết quả cần đạt |
| --- | --- |
| A — root | `session` có mặt khi app khởi tạo |
| A — feature | `courses` được đăng ký trong lazy route |
| A — HTTP thành công | Hai item C101/C202, loading false, error null |
| A — chọn C202 | Selector trả đúng object C202 |
| B — reload khi A pending | HTTP A cancelled, B thành current |
| B — B thành công | Chỉ còn C303 trong items |
| C — 503 | Error được set, luồng Effect chưa chết |
| C — retry thành công `[]` | Error được clear, danh sách rỗng hợp lệ |
| Đổi user/logout | Có reset/invalidation riêng, không rò dữ liệu |
| Kiến trúc provider | Không trùng `provideStore`/`provideState`/`provideEffects` |

**Các ca A, B, C là những test độc lập.** Không cộng kết quả C303 của Ca B vào C101/C202 của Ca A; không dùng `error` của Ca C làm trạng thái kết thúc Ca A.

## 22. Checklist trước khi merge feature NgRx

- [ ] Root app có **một** `provideStore` hoặc `StoreModule.forRoot`.
- [ ] Root Effects infrastructure được cấu hình phù hợp, không nhân đôi.
- [ ] Root reducers chỉ chứa state có scope app thật sự cần.
- [ ] Feature có tên ổn định, reducer và selectors cùng key.
- [ ] `createFeature`/`createReducer` không có side effect hoặc mutation trực tiếp.
- [ ] Feature lazy đăng ký **một lần** bằng `provideState` trong đúng route.
- [ ] Feature Effects được đăng ký đúng owner, không đồng thời root + route.
- [ ] Component chỉ đọc selector và dispatch action nghiệp vụ.
- [ ] `selectSignal`/`AsyncPipe` dùng theo nhu cầu, không tạo bridge lặp trong render.
- [ ] HTTP lỗi bắt ở inner; một lỗi không làm Effect chết vĩnh viễn.
- [ ] Concurrency operator được chọn theo GET/POST nghiệp vụ, không mặc định `switchMap` cho mọi lệnh.
- [ ] State cần reset sau logout/đổi tenant có action hoặc cơ chế rõ.
- [ ] Server data có policy cache/invalidation; selector memoization không bị nhầm là HTTP cache.
- [ ] Devtools được giới hạn, không giữ token/secret trong action/state.
- [ ] Test reducer, selector, provider integration, HTTP cancellation và route lazy.
- [ ] Khi migration, không trộn đăng ký standalone và NgModule cho cùng reducer/effect.

## Ghi nhớ

- **`provideStore` thuộc root; `provideState` gắn feature reducer vào Store đó.** Feature không tạo một root Store độc lập.
- **`provideEffects` cần có owner rõ**: root cho logic toàn app, lazy route cho logic thuộc feature; tránh đăng ký cùng Effect nhiều lần.
- **`createFeature` gói name, reducer và selectors theo cùng key**, giúp tổ chức folder và giảm lỗi selector đọc sai nhánh.
- **Component đọc bằng `selectSignal` hoặc `AsyncPipe` và dispatch action**, không tự mutate state, không copy selector sang WritableSignal nếu không cần.
- **Reducer thuần, selector dẫn xuất, Effect xử lý bất đồng bộ**; `catchError` ở trong inner để action mới còn hoạt động.
- **Lazy loading khác state reset.** Rời route không phải hợp đồng tự xóa feature state; logout/đổi scope cần reset/invalidation có chủ đích.
- **NgModule và standalone là hai cách đăng ký tương ứng**, không nên khai báo lặp cả `forRoot` lẫn `provideStore` hoặc cùng feature ở hai chỗ.
- **NgRx Store không đồng nghĩa query cache**, và `@ngrx/signals` SignalStore không phải alias của `@ngrx/store`.
- **Kiểm thử provider ngoài test reducer/selector**: bảo đảm route thực sự đăng ký feature, Effect không nhân đôi request và HTTP cũ bị hủy đúng chính sách.
