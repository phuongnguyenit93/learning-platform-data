# Kết hợp sự kiện UI, router và trạng thái xác thực

Một màn hình chi tiết khóa học Angular có ba nguồn thông tin cùng tác động đến giao diện: người dùng bấm **Xem khóa học khác** hoặc **Làm mới**; URL thay đổi từ `/courses/C-101` sang `/courses/C-202?tab=reviews`; và trạng thái đăng nhập có thể chuyển từ **đang kiểm tra phiên** sang **đã đăng nhập** hoặc **hết phiên**. Nếu mỗi nguồn tự phát HTTP và tự sửa trạng thái, ứng dụng rất dễ tải trùng, hiển thị dữ liệu thuộc khóa học cũ sau điều hướng, hoặc vẫn lộ thông tin cũ trên màn hình khi người dùng đăng xuất.

Vấn đề không phải chỉ là lắng nghe `Router.events` hay gọi `combineLatest`. Ta cần phân biệt **event** với **state**, **điều hướng** với **URL đã được xác nhận**, **bảo vệ route phía client** với **quyền truy cập do server xác thực**, và **nguồn nào sở hữu HTTP**. Bài học này xây dựng một luồng rõ ràng:

```text
UI command ──> Router.navigate(...) ──> URL/ActivatedRoute state
      |                                        |
      +── refresh command                      +── route paramMap/queryParamMap
                                                |
AuthSessionStore ──> authentication state ──> combineLatest
                                                |
                                         request identity
                                                |
                                       switchMap + HttpClient
                                                |
                                        readonly UI state
                                                |
                                         Angular template
```

Bài thuộc chương **Router và sự kiện** của mô-đun **ANGULAR_REACTIVE_PROGRAMMING**. Mô-đun tập trung tổ chức trạng thái và luồng sự kiện bằng **Signals, RxJS và NgRx**, phối hợp đồng bộ/bất đồng bộ, kiểm soát subscription, hủy yêu cầu cũ và kiểm thử chuyển đổi trạng thái. Ở đây, ta kết hợp cả ba nguồn **UI, router và auth** mà vẫn giữ một nơi điều phối dữ liệu, một chính sách hủy và các ranh giới bảo mật đúng nghĩa.

**Phạm vi API:** ví dụ dùng Angular standalone components, `provideRouter`, functional guards, RxJS interop `toSignal`, `takeUntilDestroyed` và `RouterTestingHarness` theo các API Angular hiện đại. Cần đối chiếu với phiên bản `@angular/core`/`@angular/router` thực tế của dự án trước khi áp dụng; ví dụ không giả định project có sẵn NgRx hay SSR. Đoạn `/api/courses/:id` là API minh họa, không phải một endpoint được cung cấp sẵn bởi Angular.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **UI event**, **router navigation event**, **route state** và **authentication state**, giải thích nguồn nào là command và nguồn nào là snapshot.
2. Chọn đúng `ActivatedRoute.paramMap`, `queryParamMap`, `Router.events` và `Router.navigate` cho từng nhu cầu.
3. Xây `AuthSessionStore` có trạng thái `checking/anonymous/authenticated`, không nhầm “chưa kiểm tra xong” với “chưa đăng nhập”.
4. Viết `CanActivateFn` đợi kết quả xác thực rồi trả `true` hoặc `UrlTree`; giải thích vì sao guard phía client không thay thế authorization ở backend.
5. Kết hợp route ID và auth identity bằng `combineLatest`; hủy HTTP trước đó bằng `switchMap` khi ID hoặc người dùng thay đổi.
6. Tách query parameter chỉ điều khiển giao diện khỏi request identity để tránh tải lại HTTP vô ích; thêm UI refresh command không cần làm giả thay đổi URL.
7. Dùng Angular Signals cho state đọc trong template, RxJS cho event/I/O và nêu khi nào NgRx actions/Effects phù hợp.
8. Kiểm thử điều hướng được phép/bị chặn, tab không làm phát GET, route mới hủy request cũ, logout dọn dữ liệu và refresh sau lỗi.

## 2. Bốn nguồn thông tin: không phải cái gì thay đổi cũng là một event nghiệp vụ

| Nguồn | Ví dụ | Kiểu/hợp đồng | Mục đích |
| --- | --- | --- | --- |
| **UI event** | Click C-202, click Làm mới, chọn tab | Command do người dùng phát tại thời điểm cụ thể | Yêu cầu điều hướng hoặc tải lại; cần bảo toàn những intent thực sự quan trọng |
| **Router navigation event** | `NavigationStart`, `NavigationEnd`, `NavigationCancel`, `NavigationError` | Các sự kiện theo vòng đời điều hướng | Progress indicator, analytics khi thành công, ghi log điều hướng |
| **Route state** | `paramMap.get('courseId')`, `queryParamMap.get('tab')` | Giá trị tham số hiện hành dưới dạng Observable/snapshot | Xác định bản ghi và cấu hình giao diện phải hiển thị |
| **Auth state** | `checking` → `authenticated(user-7)` → `anonymous` | Snapshot phiên xác thực hiện hành | Quyết định có tải dữ liệu riêng hay không; làm sạch khi đổi phiên |

Một nút “Xem C-202” là **ý định**; việc gọi `router.navigate(['/courses','C-202'])` trả một Promise về kết quả điều hướng và có thể **không thành công** vì guard, lỗi resolver hoặc điều hướng khác thay thế. Do đó, không nên coi click đồng nghĩa URL đã thành C-202.

Ngược lại, `NavigationEnd` biểu thị **một điều hướng đã hoàn tất thành công**, nhưng không nên tự parse URL và gửi lại HTTP trên **mọi** lần nhận `Router.events`. Một navigation có nhiều event, và query-param UI có thể đổi mà entity ID vẫn giữ nguyên. Đọc `ActivatedRoute.paramMap` và `queryParamMap` thường đúng trách nhiệm hơn.

### 2.1. Event khác state như thế nào?

Giả sử người dùng bấm hai lần **Làm mới** khi vẫn ở C-101. Hai click là hai event riêng. Nhưng:

```ts
const selectedId = signal('C-101');
selectedId.set('C-101'); // Giá trị không đổi; không phải refresh command.
```

Signal giữ **giá trị hiện tại**, có equality và Angular có thể gộp việc xử lý reactive sau nhiều lần `set`. Không dùng số lượt `effect` chạy để đếm click. Hãy đưa mỗi click có ý nghĩa thành một **command** hoặc action, sau đó chọn chính sách nếu một lần refresh đang pending: bỏ qua, thay thế hoặc xếp hàng.

### 2.2. URL phải là một nguồn sự thật rõ ràng

Nếu course đang hiển thị được xác định bởi `/courses/:courseId`, nên coi **route param** là nguồn sự thật về ID đang chọn. Handler UI chỉ **yêu cầu điều hướng**:

```ts
import { Injectable, inject } from '@angular/core';
import { Router } from '@angular/router';

@Injectable()
export class CourseNavigationActions {
  private readonly router = inject(Router);

  goToCourse(id: string): void {
    void this.router.navigate(['/courses', id]);
  }
}
```

Không cập nhật riêng một `selectedCourseId.set(id)` trước rồi hy vọng router cũng điều hướng thành công: khi guard từ chối, state cục bộ có thể lệch URL. Nếu cần hiển thị “đang chuyển sang C-202” trong lúc navigation pending, đó là **pending navigation state** riêng, không phải entity ID đã được chấp nhận.

## 3. Router APIs: dùng đúng dữ kiện theo đúng vòng đời

### 3.1. `ActivatedRoute.paramMap`: bản ghi nào đang được chọn?

Định nghĩa route `path: 'courses/:courseId'`. Trong component thuộc route đó:

```ts
import { Injectable, inject } from '@angular/core';
import { ActivatedRoute } from '@angular/router';
import { distinctUntilChanged, map } from 'rxjs';

// Provide class này tại routed component (không phải root service).
@Injectable()
export class CourseRouteIdSource {
  private readonly route = inject(ActivatedRoute);

  readonly courseId$ = this.route.paramMap.pipe(
    map(params => params.get('courseId')),
    distinctUntilChanged()
  );
}
```

Khi điều hướng từ `/courses/C-101` sang `/courses/C-202` bằng **cùng route configuration**, Angular có thể **tái sử dụng component instance**. Lúc đó `ngOnInit` không phải lúc nào cũng chạy lần nữa; `paramMap` tiếp tục phát ID mới. Vì thế không nên chỉ lấy `route.snapshot.paramMap.get(...)` **một lần** trong `ngOnInit` nếu màn hình phải phản ứng với việc ID thay đổi khi component được reuse.

`route.snapshot` vẫn hữu ích để lấy **giá trị hiện hành tại một thời điểm**, ví dụ khi tạo giá trị khởi tạo cho một Signal UI, nhưng bản thân snapshot không phải subscription theo dõi những navigation tương lai.

### 3.2. `queryParamMap`: cấu hình giao diện, không mặc định là request identity

Ví dụ URL:

```text
/courses/C-101?tab=overview
/courses/C-101?tab=reviews
```

Nếu `tab` chỉ quyết định hiện phần giới thiệu hay đánh giá đã có trên client, đổi `tab` **không cần gọi lại GET khóa học**. Nếu `tab` làm server trả một dữ liệu khác (chẳng hạn API reviews riêng), cần đưa nó vào **identity của request đó**; quyết định dựa trên nghiệp vụ, không dựa vào việc “query param nào cũng nên fetch”.

```ts
import { Injectable, inject } from '@angular/core';
import { ActivatedRoute } from '@angular/router';
import { map, distinctUntilChanged } from 'rxjs';

type CourseTab = 'overview' | 'reviews';
const normalizeTab = (raw: string | null): CourseTab =>
  raw === 'reviews' ? 'reviews' : 'overview';

@Injectable()
export class CourseTabSource {
  private readonly route = inject(ActivatedRoute);

  readonly tab$ = this.route.queryParamMap.pipe(
    map(query => normalizeTab(query.get('tab'))),
    distinctUntilChanged()
  );
}
```

Ở đây `tab` là **state dẫn xuất từ URL**. Không cần lưu một writable Signal `tab` riêng rồi đồng bộ hai chiều với router bằng một `effect`: dễ tạo vòng điều hướng, URL lệch view hoặc request thừa.

### 3.3. `Router.events`: tiến trình điều hướng, không phải nguồn entity data

Một navigation có thể phát `NavigationStart`, các event nhận dạng route/guard/resolver, rồi kết thúc bằng `NavigationEnd`, `NavigationCancel`, `NavigationError` hoặc `NavigationSkipped` tùy kết quả. **Không có bảo đảm mỗi `NavigationStart` đều dẫn tới `NavigationEnd` tương ứng**: guard có thể redirect hoặc điều hướng bị thay thế.

Vì vậy:

- Hiển thị “đang điều hướng”: quan sát `NavigationStart` và các event kết thúc để tắt indicator.
- Ghi analytics “đã xem trang” cho điều hướng thành công: quan sát `NavigationEnd` với chính sách dedupe, auth và browser/SSR phù hợp.
- Tải entity theo route ID: ưu tiên `ActivatedRoute.paramMap`, không tự lọc mọi `Router.events` rồi gọi GET.
- Khi `NavigationCancel` do redirect, đừng ghi dữ liệu của URL bị từ chối như thể nó đã được truy cập.

## 4. Authentication state có ít nhất ba trạng thái

Trong ứng dụng thực, khi khởi tạo trang có thể cần gọi `/api/session` hoặc xác minh token với backend. Trong khoảng đó, **chưa biết** người dùng có đăng nhập hay không. Nếu dùng một boolean `isLoggedIn=false`, guard dễ redirect sớm trước khi kiểm tra phiên xong.

### 4.1. Kiểu trạng thái xác thực

```ts
export interface AppUser {
  readonly id: string;
  readonly displayName: string;
}

export type AuthState =
  | { readonly kind: 'checking' }
  | { readonly kind: 'anonymous' }
  | {
      readonly kind: 'authenticated';
      readonly user: AppUser;
    };
```

Đây là một **discriminated union**: mọi consumer phải xử lý `checking`, `anonymous` và `authenticated` tường minh, không đọc `user.id` khi user chưa tồn tại.

**Quy tắc bảo mật:** Signal/BehaviorSubject phía client là **đầu vào cho UI và guard**, không tự cấp quyền truy cập dữ liệu. Backend luôn phải kiểm tra cookie/token, phân quyền từng Course/tenant và không tin vào `auth.kind === 'authenticated'` gửi từ browser.

### 4.2. Service có cả Observable và Signal read-only

Tệp `auth-session.store.ts`:

```ts
import { Injectable } from '@angular/core';
import { toSignal } from '@angular/core/rxjs-interop';
import { BehaviorSubject } from 'rxjs';

export interface AppUser {
  readonly id: string;
  readonly displayName: string;
}

export type AuthState =
  | { readonly kind: 'checking' }
  | { readonly kind: 'anonymous' }
  | {
      readonly kind: 'authenticated';
      readonly user: AppUser;
    };

@Injectable({ providedIn: 'root' })
export class AuthSessionStore {
  private readonly stateSubject = new BehaviorSubject<AuthState>({
    kind: 'checking'
  });

  readonly state$ = this.stateSubject.asObservable();
  readonly state = toSignal(this.state$, { requireSync: true });

  markAuthenticated(user: AppUser): void {
    this.stateSubject.next({ kind: 'authenticated', user });
  }

  markAnonymous(): void {
    this.stateSubject.next({ kind: 'anonymous' });
  }

  markChecking(): void {
    this.stateSubject.next({ kind: 'checking' });
  }
}
```

`BehaviorSubject` mang snapshot mới nhất và phát đồng bộ cho subscriber, nên `toSignal(..., {requireSync:true})` có giá trị ngay khi tạo trong injection context của root service. Consumer Angular đọc `auth.state()`, còn guard/RxJS dùng `auth.state$`. **Chỉ có một source writable là `stateSubject`**, không tạo một Signal riêng rồi đồng bộ hai chiều để tránh vòng cập nhật.

Trong ứng dụng production, `markAuthenticated` chỉ được gọi **sau kết quả đăng nhập/khôi phục phiên hợp lệ từ backend**; đây không phải phương thức component bất kỳ được phép gọi để tự khai báo mình đã đăng nhập. Có thể giới hạn API và tách service adapter xác thực để bảo vệ ranh giới ghi, nhưng client code không thể thay cho kiểm tra của server.

**Vòng đời:** `AuthSessionStore` được provide tại root; trạng thái tồn tại qua điều hướng cho tới khi ứng dụng/phiên bị reset. Hủy một component không tự làm nguồn auth complete, vì các component khác vẫn cần dùng nó.

### 4.3. Khởi tạo phiên phải có kết quả cuối

Một quy trình hợp lý:

```text
App bắt đầu              -> {kind:'checking'}
GET /api/session 200     -> {kind:'authenticated', user}
GET /api/session 401     -> {kind:'anonymous'}
Lỗi mạng / timeout       -> chính sách riêng: thông báo hoặc anonymous
Đăng xuất thành công     -> {kind:'anonymous'}
Phiên hết hạn (401)      -> cập nhật auth và dọn state user-scoped
```

Nếu ứng dụng **không bao giờ** kết thúc `checking`, một guard chờ xác thực sẽ có thể giữ navigation pending mãi. Production phải có timeout/error policy hoặc màn hình thông báo sự cố phiên. Đừng dùng một `timer(0)` để đoán phiên đã xác thực xong.

## 5. Functional guard: chờ auth, trả `UrlTree` khi cần đăng nhập

Angular Router cho phép route guard trả `boolean`, `UrlTree` hoặc Observable/Promise của kết quả tương ứng. Nếu auth chưa có kết luận, guard có thể **chờ** trạng thái xác thực kết thúc `checking` rồi quyết định. Không nên gọi `router.navigate(...)` imperatively bên trong guard rồi trả `false`: trả `UrlTree` cho Router xử lý redirect tường minh, tránh những navigation chồng nhau.

Tệp `auth.guard.ts`:

```ts
import { inject } from '@angular/core';
import {
  CanActivateFn, Router
} from '@angular/router';
import { filter, map, take } from 'rxjs';
import { AuthSessionStore } from './auth-session.store';
import type { AuthState } from './auth-session.store';

const isChecked = (
  state: AuthState
): state is Exclude<AuthState, { kind: 'checking' }> =>
  state.kind !== 'checking';

export const authCanActivate: CanActivateFn = (_route, state) => {
  const auth = inject(AuthSessionStore);
  const router = inject(Router);

  return auth.state$.pipe(
    filter(isChecked),
    take(1),
    map(session =>
      session.kind === 'authenticated'
        ? true
        : router.createUrlTree(['/login'], {
            queryParams: { returnUrl: state.url }
          })
    )
  );
};
```

### Vì sao `filter` rồi `take(1)`?

- `BehaviorSubject` phát snapshot hiện tại khi guard subscribe. Nếu là `authenticated` hoặc `anonymous`, guard có thể quyết định ngay.
- Khi đang `checking`, guard bỏ qua snapshot chưa đủ thông tin và đợi kết quả tiếp theo.
- `take(1)` khiến Observable guard hoàn tất sau **quyết định đầu tiên có thể dùng**, không giữ navigation mắc với một stream auth sống mãi.
- Nếu quyết định `anonymous`, Router nhận `UrlTree` cho trang đăng nhập với `returnUrl` nội bộ để quay lại sau khi đăng nhập hợp lệ.

**Quan trọng:** guard chạy khi Router đánh giá việc truy cập route. Khi người dùng đang ở một route mà auth **sau đó** chuyển thành anonymous, guard **không nhất thiết được tự chạy lại chỉ vì auth state đổi**. Component/facade đang hiển thị vẫn phải dọn dữ liệu riêng, và application shell/session coordinator phải xác định việc điều hướng về login nếu chính sách yêu cầu.

### Tránh redirect loop và open redirect

Route `/login` không nên dùng cùng guard yêu cầu đã đăng nhập; nếu không, anonymous có thể bị redirect mãi. Khi đưa `returnUrl` vào trang login, chỉ điều hướng đến **đường dẫn nội bộ được cho phép** sau khi server đã xác thực:

```ts
function safeInternalReturnUrl(
  raw: string | null,
  fallback = '/courses/C-101'
): string {
  if (!raw || !raw.startsWith('/') || raw.startsWith('//')) {
    return fallback;
  }
  return raw;
}

// Sau khi login API xác minh phiên thành công:
// const destination = safeInternalReturnUrl(
//   activatedRoute.snapshot.queryParamMap.get('returnUrl')
// );
// await router.navigateByUrl(destination);
```

Đoạn trên là **kiểm tra cơ bản**, không thay thế chính sách điều hướng/allowlist của sản phẩm. Không chuyển `returnUrl` không tin cậy vào `window.location.href` hoặc một redirect HTTP bên ngoài ứng dụng. Guard của route đích vẫn được Router kiểm tra, backend vẫn phải kiểm quyền.

### Guard khác với server authorization

Các thao tác của người dùng trong Developer Tools có thể thay đổi state JS phía client. Do đó:

1. Guard phục vụ **trải nghiệm điều hướng**, không phải biện pháp bảo vệ dữ liệu duy nhất.
2. API `GET /api/courses/:id` phải xác minh phiên và quyền đối với ID/tenant.
3. Lỗi `401` có thể khiến auth store chuyển anonymous và hủy các request/user-scoped state. Lỗi `403` có thể nghĩa là vẫn đăng nhập nhưng **không được xem đúng dữ liệu đó** — không tự kết luận logout.
4. Nếu cần chặn việc tải một bundle/feature trước khi match route, có thể cân nhắc `CanMatchFn`, nhưng contract và tham số của `CanMatchFn` khác `CanActivateFn`. Không sao chép trực tiếp `RouterStateSnapshot.url` từ một guard sang loại guard không nhận đối số đó.

## 6. Cấu hình route và component host

Tệp `app.routes.ts` minh họa:

```ts
import { Routes } from '@angular/router';
import { authCanActivate } from './auth.guard';
import { CoursePageComponent } from './course-page.component';
import { LoginPlaceholderComponent } from './login-placeholder.component';

export const routes: Routes = [
  {
    path: '',
    pathMatch: 'full',
    redirectTo: 'courses/C-101'
  },
  {
    path: 'login',
    component: LoginPlaceholderComponent
  },
  {
    path: 'courses/:courseId',
    canActivate: [authCanActivate],
    component: CoursePageComponent
  },
  {
    path: '**',
    redirectTo: 'courses/C-101'
  }
];
```

Tệp `login-placeholder.component.ts`:

```ts
import { Component } from '@angular/core';

@Component({
  selector: 'app-login-placeholder',
  standalone: true,
  template: `
    <h1>Đăng nhập</h1>
    <p>Trang minh họa. Tích hợp API đăng nhập thật tại đây.</p>
  `
})
export class LoginPlaceholderComponent {}
```

Tệp `app.component.ts`:

```ts
import { Component } from '@angular/core';
import { RouterOutlet } from '@angular/router';

@Component({
  selector: 'app-root',
  standalone: true,
  imports: [RouterOutlet],
  template: `<router-outlet />`
})
export class AppComponent {}
```

Và `main.ts`:

```ts
import { bootstrapApplication } from '@angular/platform-browser';
import { provideHttpClient } from '@angular/common/http';
import { provideRouter } from '@angular/router';
import { AppComponent } from './app.component';
import { routes } from './app.routes';

bootstrapApplication(AppComponent, {
  providers: [
    provideRouter(routes),
    provideHttpClient()
  ]
});
```

Trang đăng nhập ở ví dụ cố ý chỉ là placeholder; một ứng dụng hoàn chỉnh phải có login/logout API và bước khởi tạo auth state thật. Nếu chưa có logic gọi `auth.markAuthenticated(...)`/`markAnonymous()` theo response hợp lệ, guard đang `checking` sẽ tiếp tục chờ. Trong test, chúng ta **thiết lập auth state có chủ đích** để mô phỏng kết quả đó, không coi việc gán state ở client là cách xác thực production.

## 7. Xác định danh tính request từ **route ID + phiên người dùng**

Giả sử hai người dùng A và B đều có thể nhìn thấy URL `/courses/C-101` nhưng dữ liệu/khả năng truy cập khác nhau. Chỉ dùng `courseId` làm khóa cache hoặc điều kiện `distinctUntilChanged` là **không đủ** nếu session thay đổi mà route không đổi.

Thiết kế một identity rõ nghĩa:

```ts
export type RequestIdentity =
  | { readonly kind: 'checking' }
  | { readonly kind: 'anonymous' }
  | { readonly kind: 'missing-id' }
  | {
      readonly kind: 'ready';
      readonly courseId: string;
      readonly userId: string;
    };
```

Nếu auth là `checking`/`anonymous`, không khởi động HTTP riêng tư. Nếu đã xác thực nhưng route không có ID, hiển thị trạng thái lỗi route/idle, không gọi API với một `undefined`. Khi auth chuyển user A → B trong cùng URL, request identity **phải khác**, request cũ bị hủy và state cũ bị xóa.

### 7.1. Hàm tạo identity thuần, có type guard

```ts
import type { AuthState } from './auth-session.store';

export type RequestIdentity =
  | { readonly kind: 'checking' }
  | { readonly kind: 'anonymous' }
  | { readonly kind: 'missing-id' }
  | {
      readonly kind: 'ready';
      readonly courseId: string;
      readonly userId: string;
    };

export function identifyRequest(
  courseId: string | null,
  auth: AuthState
): RequestIdentity {
  if (auth.kind === 'checking') return { kind: 'checking' };
  if (auth.kind === 'anonymous') return { kind: 'anonymous' };
  if (!courseId) return { kind: 'missing-id' };

  return {
    kind: 'ready',
    courseId,
    userId: auth.user.id
  };
}

export function sameIdentity(
  previous: RequestIdentity,
  current: RequestIdentity
): boolean {
  if (previous.kind !== current.kind) return false;
  if (previous.kind !== 'ready' || current.kind !== 'ready') {
    return true;
  }
  return previous.courseId === current.courseId &&
    previous.userId === current.userId;
}
```

`identifyRequest` và `sameIdentity` là **hàm thuần**, có thể unit test riêng. Chúng chỉ so các field thật sự quyết định request: `courseId` và `userId`. Thay đổi `displayName` của cùng user hoặc đổi query parameter `tab` **không** làm HTTP khóa học chạy lại.

**Bảo mật:** `userId` trong key chỉ dùng để ngăn state của các phiên khác bị hòa trộn trong UI. Backend vẫn phải kiểm quyền. Nếu access data còn phụ thuộc tenant, project hoặc role, identity/cache key phải bao gồm **đúng ngữ cảnh phân quyền đó**, hoặc reset cache theo sự kiện đổi quyền. Không coi client key là security boundary.

## 8. Facade hoàn chỉnh: kết hợp route + auth + refresh command

Tình huống: trang `/courses/:courseId` có nút chuyển course, nút làm mới và hai tab `overview`/`reviews`. Nội dung Course được tải từ `GET /api/courses/:courseId` khi **ID hoặc user ID** thay đổi. Đổi tab chỉ thay view. Nếu người dùng đăng xuất/đổi phiên, state đang hiển thị phải biến mất và HTTP đang chờ bị hủy.

### 8.1. Kiểu view state rõ ràng

Tệp `course-page.facade.ts`:

```ts
import {
  DestroyRef, Injectable, inject
} from '@angular/core';
import { HttpClient, HttpErrorResponse } from '@angular/common/http';
import {
  ActivatedRoute, Router
} from '@angular/router';
import {
  takeUntilDestroyed, toSignal
} from '@angular/core/rxjs-interop';
import {
  BehaviorSubject, Subject, catchError,
  combineLatest, concat, distinctUntilChanged,
  map, merge, of, switchMap
} from 'rxjs';
import { AuthSessionStore } from './auth-session.store';
import { identifyRequest, sameIdentity } from './request-identity';
import type { RequestIdentity } from './request-identity';

export interface Course {
  readonly id: string;
  readonly title: string;
  readonly summary: string;
}

export type CourseTab = 'overview' | 'reviews';
type ReadyIdentity = Extract<RequestIdentity, { kind: 'ready' }>;

export type CoursePageState =
  | {
      readonly status: 'checking-auth' | 'sign-in-required' | 'idle';
      readonly context: null;
      readonly course: null;
      readonly message: null;
    }
  | {
      readonly status: 'loading' | 'reloading' | 'success';
      readonly context: ReadyIdentity;
      readonly course: Course | null;
      readonly message: null;
    }
  | {
      readonly status: 'error';
      readonly context: ReadyIdentity;
      readonly course: Course | null;
      readonly message: string;
    };

export const initialPageState: CoursePageState = {
  status: 'checking-auth',
  context: null,
  course: null,
  message: null
};

export function parseTab(value: string | null): CourseTab {
  return value === 'reviews' ? 'reviews' : 'overview';
}

@Injectable()
export class CoursePageFacade {
  private readonly route = inject(ActivatedRoute);
  private readonly router = inject(Router);
  private readonly http = inject(HttpClient);
  private readonly auth = inject(AuthSessionStore);
  private readonly destroyRef = inject(DestroyRef);

  private readonly refreshCommands$ = new Subject<void>();
  private readonly stateSubject =
    new BehaviorSubject<CoursePageState>(initialPageState);

  // Một nguồn writable private (BehaviorSubject), hai API đọc.
  readonly state$ = this.stateSubject.asObservable();
  readonly state = toSignal(this.state$, { requireSync: true });

  // Tab là state URL, không nằm trong HTTP request identity.
  readonly tab = toSignal(
    this.route.queryParamMap.pipe(
      map(params => parseTab(params.get('tab'))),
      distinctUntilChanged()
    ),
    {
      initialValue: parseTab(
        this.route.snapshot.queryParamMap.get('tab')
      )
    }
  );

  constructor() {
    const identity$ = combineLatest([
      this.route.paramMap.pipe(
        map(params => params.get('courseId')),
        distinctUntilChanged()
      ),
      this.auth.state$
    ]).pipe(
      map(([courseId, session]) =>
        identifyRequest(courseId, session)
      ),
      distinctUntilChanged(sameIdentity)
    );

    identity$.pipe(
      // Một identity mới cancel toàn bộ branch và HTTP trước đó.
      switchMap(identity => {
        if (identity.kind === 'checking') {
          return of<CoursePageState>({
            status: 'checking-auth',
            context: null,
            course: null,
            message: null
          });
        }

        if (identity.kind === 'anonymous') {
          return of<CoursePageState>({
            status: 'sign-in-required',
            context: null,
            course: null,
            message: null
          });
        }

        if (identity.kind === 'missing-id') {
          return of<CoursePageState>({
            status: 'idle',
            context: null,
            course: null,
            message: null
          });
        }

        // Chỉ nhánh authenticated + có ID mới được truy cập API.
        return merge(
          of('route' as const),
          this.refreshCommands$.pipe(
            map(() => 'refresh' as const)
          )
        ).pipe(
          switchMap(cause => {
            const previous = this.stateSubject.getValue();
            const sameContext =
              previous.context?.courseId === identity.courseId &&
              previous.context?.userId === identity.userId;

            // Chỉ giữ dữ liệu cũ khi refresh CÙNG course + user.
            const retained =
              cause === 'refresh' && sameContext
                ? previous.course
                : null;

            const waiting: CoursePageState = {
              status: retained ? 'reloading' : 'loading',
              context: identity,
              course: retained,
              message: null
            };

            const fetch$ = this.http.get<Course>(
              '/api/courses/' +
              encodeURIComponent(identity.courseId)
            ).pipe(
              map((course): CoursePageState => {
                // API contract: response phải thuộc đúng ID đã yêu cầu.
                if (!course || course.id !== identity.courseId) {
                  throw new Error('Response không khớp courseId');
                }
                return {
                  status: 'success',
                  context: identity,
                  course,
                  message: null
                };
              }),
              catchError((error: unknown) =>
                of<CoursePageState>({
                  status: 'error',
                  context: identity,
                  course: retained,
                  message: error instanceof HttpErrorResponse &&
                    error.status === 403
                    ? 'Bạn không có quyền xem khóa học này.'
                    : 'Không tải được khóa học. Hãy thử lại.'
                })
              )
            );

            return concat(of(waiting), fetch$);
          })
        );
      }),
      // Dừng cả switchMap inner HTTP khi routed component bị destroy.
      takeUntilDestroyed(this.destroyRef)
    ).subscribe(state => this.stateSubject.next(state));
  }

  openCourse(id: string): void {
    // URL là nguồn sự thật; không tự set selectedId trước navigation.
    void this.router.navigate(['/courses', id]);
  }

  selectTab(tab: CourseTab): void {
    void this.router.navigate([], {
      relativeTo: this.route,
      queryParams: { tab },
      queryParamsHandling: 'merge'
    });
  }

  refresh(): boolean {
    const current = this.state();

    // Không nhận refresh khi auth chưa hợp lệ hoặc HTTP đang loading.
    if (current.status !== 'success' &&
        current.status !== 'error') {
      return false;
    }

    this.refreshCommands$.next();
    return true;
  }
}
```

Giả định tệp `request-identity.ts` chứa đúng `RequestIdentity`, `identifyRequest` và `sameIdentity` đã định nghĩa ở mục 7. Các import trong ví dụ dùng tên tệp minh họa; khi tích hợp vào một workspace, điều chỉnh đường dẫn cho cấu trúc thực tế.

### 8.2. Ranh giới xử lý của facade

Có **ba source** đi vào facade:

1. `this.route.paramMap` phát ID từ Router. Nó là nguồn có quyền xác định **khóa học nào** được xem.
2. `this.auth.state$` phát trạng thái phiên. Nó quyết định **được phép bắt đầu request riêng tư hay không**; khi phiên đổi, identity cũng đổi.
3. `this.refreshCommands$` phát click Làm mới. Nó không thay URL, chỉ yêu cầu tải lại **identity hiện tại**.

Kết quả `CoursePageState` được giữ trong `BehaviorSubject` private; `toSignal` chỉ tạo một adapter đọc để template sử dụng. **Không có vòng cập nhật hai nguồn writable.**

### 8.3. Vì sao có hai `switchMap`?

`switchMap` bên ngoài xử lý **request identity**. Khi `courseId` hoặc `userId` đổi, nó unsubscribe toàn bộ branch của identity trước, bao gồm HTTP đang pending và subscription vào refresh command.

`switchMap` bên trong xử lý **yêu cầu refresh cùng identity**. Nếu người dùng refresh khi request cũ chưa xong, policy có thể hủy request trước để chỉ giữ kết quả mới nhất. Trong ví dụ, `refresh()` chủ động **không nhận click khi loading/reloading**, nên duplicate HTTP ít xảy ra; việc dùng `switchMap` bên trong vẫn tạo ranh giới newest-wins rõ ràng nếu API mở rộng.

Tác vụ là **GET đọc dữ liệu**; hủy request cũ hợp lý. Không sao chép nguyên policy `switchMap` sang POST thanh toán hay các mutation không thể đảo ngược: unsubscribe client không hoàn tác thao tác đã đến server.

### 8.4. Cách giữ stale data khi refresh nhưng không giữ sai user/course

`retained` chỉ được đặt khi:

```ts
const retained =
  cause === 'refresh' &&
  previous.context?.courseId === identity.courseId &&
  previous.context?.userId === identity.userId
    ? previous.course
    : null;
```

Nếu cùng course và cùng user, UI có thể tiếp tục hiển thị `course` đã có trong khi trạng thái là `reloading`. Nếu route đổi C-101 → C-202 hoặc auth đổi user A → B, `retained = null` và state trở về `loading`/không còn dữ liệu riêng. Đây là **cách tránh leak dữ liệu phiên trước trong giao diện**, nhưng backend vẫn phải kiểm tra quyền.

Khi refresh thất bại, `status: 'error'` có thể giữ `course: retained` kèm thông báo rằng dữ liệu đang hiển thị là **bản cũ**. Đây là **chính sách UX** của facade; không nên gọi dữ liệu ấy là “đã xác nhận mới nhất”. Nếu không chấp nhận stale data trong sản phẩm, thay bằng `course: null` trong state error.

### 8.5. Khi auth chuyển anonymous trong lúc GET đang chờ

`BehaviorSubject.next({kind:'anonymous'})` làm `combineLatest` phát identity mới. `switchMap` ngoài hủy subscription HTTP của identity cũ rồi phát state `sign-in-required` với `course:null`. Với Angular `HttpClient`, unsubscribe một request đang pending sẽ yêu cầu hủy request ở phía client.

**Không suy rằng một session bị xóa ở UI làm quyền server hết hạn ngay lập tức**. Logout phải gọi endpoint/revoke session phù hợp; backend phải kiểm tra quyền của mỗi request. Không dùng `userId` truyền từ URL như bằng chứng xác thực.

## 9. Routed component: UI command, URL và Signals

Tệp `course-page.component.ts`:

```ts
import { Component, inject } from '@angular/core';
import { CoursePageFacade } from './course-page.facade';

@Component({
  selector: 'app-course-page',
  standalone: true,
  providers: [CoursePageFacade],
  template: `
    <section>
      <h1>Chi tiết khóa học</h1>

      <nav aria-label="Khóa học">
        <button type="button" (click)="facade.openCourse('C-101')">
          Xem C-101
        </button>
        <button type="button" (click)="facade.openCourse('C-202')">
          Xem C-202
        </button>
      </nav>

      @if (state(); as current) {
        @switch (current.status) {
          @case ('checking-auth') {
            <p role="status">Đang kiểm tra phiên đăng nhập...</p>
          }
          @case ('sign-in-required') {
            <p role="alert">Phiên đã kết thúc. Vui lòng đăng nhập.</p>
          }
          @case ('idle') {
            <p>Chưa xác định được khóa học.</p>
          }
          @case ('loading') {
            <p role="status">Đang tải khóa học mới...</p>
          }
          @case ('reloading') {
            <p role="status">Đang làm mới bản ghi hiện tại...</p>
          }
          @case ('error') {
            <p role="alert">{{ current.message }}</p>
            @if (current.course) {
              <small>Đang hiển thị dữ liệu đã tải trước đó.</small>
            }
          }
          @case ('success') {
            <p>Đã tải dữ liệu từ server.</p>
          }
        }

        @if (current.course; as course) {
          <article>
            <h2>{{ course.title }}</h2>
            <p>{{ course.summary }}</p>
          </article>

          <button type="button"
                  (click)="facade.refresh()"
                  [disabled]="current.status === 'loading' ||
                              current.status === 'reloading'">
            Làm mới khóa học này
          </button>

          <nav aria-label="Tab khóa học">
            <button type="button" (click)="facade.selectTab('overview')">
              Giới thiệu
            </button>
            <button type="button" (click)="facade.selectTab('reviews')">
              Đánh giá
            </button>
          </nav>

          @if (tab() === 'overview') {
            <p>Đang xem phần giới thiệu.</p>
          } @else {
            <p>Đang xem phần đánh giá.</p>
          }
        }

        @if (current.status === 'error') {
          <button type="button" (click)="facade.refresh()">
            Thử tải lại
          </button>
        }
      }
    </section>
  `
})
export class CoursePageComponent {
  readonly facade = inject(CoursePageFacade);
  readonly state = this.facade.state;
  readonly tab = this.facade.tab;
}
```

Component **không lưu một selectedId writable song song** với Router. Nó chỉ gửi lệnh `openCourse`/`selectTab`/`refresh`, rồi đọc `state()` và `tab()`. Nhờ `providers: [CoursePageFacade]`, mỗi instance routed component có một facade và subscription gắn với vòng đời instance ấy.

Nếu Angular tái sử dụng chính instance `CoursePageComponent` khi `:courseId` thay đổi, `ActivatedRoute.paramMap` vẫn phát giá trị mới và facade hủy HTTP cũ. Nếu component bị destroy hẳn, `takeUntilDestroyed` dừng subscription còn lại.

**Một lựa chọn UX quan trọng:** khi request đầu thất bại, `current.course === null` nên nút refresh gắn với nội dung Course không xuất hiện. Template đã có nút **Thử tải lại** riêng trong nhánh `error`; vì `facade.refresh()` cho phép trạng thái này, người dùng vẫn có thể retry mà không phải điều hướng ra/vào route.

## 10. Quan sát `Router.events` đúng mục đích: tiến trình và thành công

`NavigationStart` và `NavigationEnd` không đồng nghĩa với “bắt đầu/kết thúc tải khóa học”: HTTP của routed component còn phụ thuộc auth, refresh command và quyền API. `Router.events` hữu ích để biểu diễn **trạng thái điều hướng toàn ứng dụng**. Ví dụ một service root chỉ giữ indicator:

Tệp `navigation-activity.store.ts`:

```ts
import {
  DestroyRef, Injectable, inject, signal
} from '@angular/core';
import {
  NavigationCancel, NavigationEnd,
  NavigationError, NavigationSkipped,
  NavigationStart, Router
} from '@angular/router';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';

export type NavigationPhase =
  | 'idle'
  | 'navigating'
  | 'failed';

@Injectable({ providedIn: 'root' })
export class NavigationActivityStore {
  private readonly router = inject(Router);
  private readonly destroyRef = inject(DestroyRef);
  private readonly phaseState = signal<NavigationPhase>('idle');

  readonly phase = this.phaseState.asReadonly();

  constructor() {
    this.router.events.pipe(
      takeUntilDestroyed(this.destroyRef)
    ).subscribe(event => {
      if (event instanceof NavigationStart) {
        this.phaseState.set('navigating');
      } else if (
        event instanceof NavigationEnd ||
        event instanceof NavigationCancel ||
        event instanceof NavigationSkipped
      ) {
        this.phaseState.set('idle');
      } else if (event instanceof NavigationError) {
        this.phaseState.set('failed');
      }
    });
  }
}
```

`NavigationActivityStore` là một minh họa nhỏ. Nếu app có thể có nhiều navigation chồng nhau, cần cân nhắc **navigation ID** và chính sách nhận kết quả, tránh event kết thúc của navigation cũ đặt phase thành idle trong lúc navigation mới đang chạy. Việc này quan trọng nếu dùng phase để hiển thị indicator chính xác, không chỉ log chẩn đoán.

Component root có thể inject store để hiển thị:

```ts
import { Component, inject } from '@angular/core';
import { RouterOutlet } from '@angular/router';
import { NavigationActivityStore } from './navigation-activity.store';

@Component({
  selector: 'app-root-with-status',
  standalone: true,
  imports: [RouterOutlet],
  template: `
    @if (navigation.phase() === 'navigating') {
      <p role="status">Đang chuyển trang...</p>
    }
    @if (navigation.phase() === 'failed') {
      <p role="alert">Không thể điều hướng đến trang yêu cầu.</p>
    }
    <router-outlet />
  `
})
export class AppRootWithStatusComponent {
  readonly navigation = inject(NavigationActivityStore);
}
```

Hai root component `AppComponent` và `AppRootWithStatusComponent` chỉ là **hai phương án minh họa**; khi tích hợp, chọn một component để bootstrap, không cần bootstrap cả hai.

### 10.1. Chỉ ghi nhận page view khi navigation thành công

```ts
import { Injectable, DestroyRef, inject } from '@angular/core';
import { NavigationEnd, Router } from '@angular/router';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { filter } from 'rxjs';

@Injectable({ providedIn: 'root' })
export class NavigationDiagnostics {
  private readonly router = inject(Router);
  private readonly destroyRef = inject(DestroyRef);

  constructor() {
    this.router.events.pipe(
      filter((event): event is NavigationEnd =>
        event instanceof NavigationEnd
      ),
      takeUntilDestroyed(this.destroyRef)
    ).subscribe(event => {
      console.debug('Navigation succeeded:', event.urlAfterRedirects);
    });
  }
}
```

Đây là **diagnostics**, chưa phải analytics production. Trong sản phẩm thực:

- Không log URL chứa token/email/tham số nhạy cảm.
- Không ghi nhận `NavigationStart` như một page view đã hoàn tất.
- Xác định chính sách duplicate và auth (đã đăng nhập/được phép gửi analytics).
- Với SSR và hydration, cần xác định sự kiện analytics gửi ở **browser** hay ở backend, tránh ghi nhận hai lần ngoài ý muốn.

### 10.2. Route reuse không đồng nghĩa navigation mới luôn tạo component mới

Angular Router có chiến lược reuse mặc định cho cùng route config. Vì thế `constructor`/`ngOnInit` không phải event “mỗi URL mới”. Nếu cần phản ứng theo `:courseId`, subscribe `paramMap`. Nếu cần side effect sau điều hướng **thành công** như analytics, nghe `NavigationEnd`. Nếu cần dọn tài nguyên khi component thật sự bị destroy, dùng `DestroyRef`/`takeUntilDestroyed`.

Đó là ba vòng đời khác nhau: **URL parameter**, **navigation**, **component instance**.

## 11. Khi auth đổi giữa chừng: các trường hợp cần xác minh

### 11.1. Đang tải C-101 thì người dùng chọn C-202

```text
T0  /courses/C-101, auth=authenticated(user-A)
T1  GET /api/courses/C-101 đang pending
T2  click C-202 -> Router.navigate(['/courses','C-202'])
T3  navigation thành công; ActivatedRoute.paramMap phát C-202
T4  combineLatest tạo identity (C-202,user-A)
T5  switchMap hủy GET C-101 đang pending; state=loading, course=null
T6  GET /api/courses/C-202 hoàn tất -> state=success(C-202)
```

**T2 khác T3:** command điều hướng ở T2 không bảo đảm thành công. Chỉ khi `paramMap` thực sự phát ID mới theo Router, HTTP của facade mới thay. Nếu guard chặn navigation, vẫn ở ID hiện hành; không được tự ghi dữ liệu C-202 vào state.

### 11.2. Đang xem C-101 thì auth hết hạn

```text
T0  auth=authenticated(user-A), C-101 đang hiển thị
T1  HTTP khác nhận 401, session coordinator xác minh hết phiên
T2  AuthSessionStore -> anonymous
T3  identity mới=anonymous; switchMap hủy GET còn chạy
T4  facade.state() -> sign-in-required, course=null
T5  app chủ động điều hướng tới /login (nếu policy yêu cầu)
```

**Không chờ guard tự chạy lại** ở T3: component đã activate trước đó vẫn tồn tại cho tới khi router điều hướng hoặc bị hủy. Facade phải **xóa giá trị riêng của user A ngay khi auth state đổi**.

Một handler logout minh họa:

```ts
import { Injectable, inject } from '@angular/core';
import { Router } from '@angular/router';
import { AuthSessionStore } from './auth-session.store';

@Injectable({ providedIn: 'root' })
export class SessionActions {
  private readonly router = inject(Router);
  private readonly auth = inject(AuthSessionStore);

  async logoutAfterServerConfirmed(): Promise<void> {
    // Giả định logout API đã thành công hoặc chính sách session đã
    // xác định cần loại bỏ quyền ở client. Không giả vờ gọi API ở đây.
    const returnUrl = this.router.url;
    this.auth.markAnonymous();
    await this.router.navigate(['/login'], {
      queryParams: { returnUrl }
    });
  }
}
```

`SessionActions` chỉ là phác thảo class có injection; trong ứng dụng thật hãy cung cấp nó qua injector hoặc đặt logic trong service/component. Logout backend phải xử lý cookie/token, session invalidation, reset cache và các request pending thuộc phiên cũ. Khi backend logout lỗi nhưng client cần đóng phiên local, cần chính sách an toàn, không chỉ “đổi boolean”.

### 11.3. Cùng URL nhưng user A chuyển thành user B

Ví dụ quản trị viên chuyển tài khoản/tenant trong cùng tab:

```text
URL vẫn /courses/C-101
auth.user.id: user-A -> user-B
request identity: (C-101,user-A) -> (C-101,user-B)
```

Facade phải hủy request của user A và xóa dữ liệu trước khi GET của B được xác nhận. Vì `sameIdentity` bao gồm `userId`, điều đó xảy ra ngay cả khi `paramMap` không đổi. Nếu sản phẩm còn phân quyền theo `tenantId`/role, mở rộng identity hoặc reset state theo phiên tương ứng; **đừng chỉ so sánh URL**.

### 11.4. Query parameter thay đổi nhưng vẫn cùng bản ghi

```text
URL: /courses/C-101?tab=overview
  -> /courses/C-101?tab=reviews

route.paramMap courseId: C-101 -> C-101 (không đổi)
auth userId: user-A -> user-A (không đổi)
identity: (C-101,user-A) -> (C-101,user-A)
HTTP: không cần GET mới chỉ vì tab đổi
UI tab Signal: overview -> reviews
```

Nếu dữ liệu tab `reviews` được tải từ một API riêng `GET /api/courses/:id/reviews`, tạo **một resource/stream riêng có identity gồm courseId + tab thích hợp**, thay vì đưa mọi query param vào GET Course chính. Tách ownership theo **dữ liệu thực sự cần** giúp tránh HTTP thừa và hủy các tác vụ không liên quan.

## 12. Cầu nối Signals, RxJS và auth state: chọn một writable source

Trong facade, luồng auth từ `BehaviorSubject` và route `paramMap` được xử lý với RxJS, còn template đọc `toSignal(state$)`. Đây là sự phân tầng có chủ đích:

| Tầng | Công cụ | Vai trò |
| --- | --- | --- |
| Identity từ URL | `ActivatedRoute.paramMap` | Đọc ID hiện tại sau mỗi route update |
| Trạng thái auth | `BehaviorSubject<AuthState>` + `toSignal` | Snapshot auth chung, API Observable và Signal readonly |
| UI refresh command | `Subject<void>` | Phát yêu cầu mới ngay cả khi course ID không đổi |
| Kết hợp và hủy | `combineLatest`, `distinctUntilChanged`, `switchMap` | Điều phối dependency và GET mới nhất |
| State hiển thị | `BehaviorSubject<CoursePageState>` + `toSignal` | Đầu ra readonly cho template |
| Component lifecycle | `takeUntilDestroyed` | Dọn subscription và HTTP inner |
| Điều hướng | `Router.navigate` | Yêu cầu thay đổi URL, không tự thay route state |

### 12.1. Vì sao không dùng `toObservable(authSignal)` làm command queue?

`toObservable(signal)` phản ánh **state Signal sau khi ổn định**, không bảo đảm bảo toàn từng lần `set` như một hàng đợi event. Với auth, ta quan tâm snapshot phiên **đang có hiệu lực**, nên việc dedupe theo user ID hoàn toàn hợp lý. Nhưng với lệnh “gửi báo cáo” hay “làm mới”, phải giữ intent riêng — `Subject`/NgRx action là lựa chọn phù hợp.

### 12.2. Vì sao tránh một `effect` đồng bộ URL hai chiều?

Anti-pattern:

```ts
// KHÔNG NÊN: hai nguồn writable cùng cố làm nguồn sự thật.
// Giả định các biến được khai báo trong một class component.
effect(() => {
  void router.navigate(['/courses', selectedId()]);
});

route.paramMap.subscribe(params => {
  selectedId.set(params.get('courseId') ?? '');
});
```

Một thay đổi URL làm Signal đổi rồi effect lại navigate; một click đổi Signal trước khi Router chấp nhận navigation có thể đưa UI vào trạng thái sai. Nếu URL đại diện selection, **đọc từ Router** và chỉ **yêu cầu điều hướng** khi UI có command. Không cần hai hướng đồng bộ tự động.

### 12.3. Khi nào dùng `computed` và khi nào dùng `effect`?

`computed` phù hợp cho state dẫn xuất thuần:

```ts
import { Component, computed, inject } from '@angular/core';
import { CoursePageFacade } from './course-page.facade';

@Component({
  selector: 'app-course-heading',
  standalone: true,
  template: `<h2>{{ title() }}</h2>`
})
export class CourseHeadingComponent {
  private readonly facade = inject(CoursePageFacade);
  readonly title = computed(() =>
    this.facade.state().course?.title ?? 'Chưa có dữ liệu'
  );
}
```

Ví dụ heading component giả định được tạo **bên dưới** `CoursePageComponent`, nơi có `providers: [CoursePageFacade]`, nên inject cùng facade. Nếu tạo ở ngoài subtree, phải provide facade phù hợp hoặc truyền dữ liệu qua input.

`effect` có thể dùng để đồng bộ Signal với hệ thống imperative như `Title` hoặc một widget, nhưng **không nên** phát HTTP cho mỗi lần thay ID nếu đã có một pipeline `combineLatest + switchMap` sở hữu request. Với DOM sau render, dùng API render callback thích hợp thay vì mặc định đọc layout trong effect.

## 13. Khi nào nâng luồng điều hướng và auth lên NgRx?

Nếu chỉ có một trang chi tiết, một facade scoped ở routed component như mục 8 thường đủ. Khi nhiều route cần chia sẻ entity cache, logout phải reset nhiều feature, hoặc đội dự án muốn action log/audit, có thể dùng **NgRx Store + Effects**:

```text
UI click
    -> Router.navigate(...)
    -> ActivatedRoute.paramMap (page adapter)
    -> dispatch coursePageEntered({id})
                                   |
Auth state / session action -----> |-----> reducer / selectors
                                   |
                            NgRx Effects
                                   |
                               HttpClient
                                   |
                           success/failure action
                                   |
                                Store state
                                   |
                           selectSignal / select
```

**Điểm cốt lõi:** `Router.events` và NgRx action không cùng một nguồn. Có thể dùng `@ngrx/router-store` khi ứng dụng cần đưa router state vào NgRx, nhưng không nên vừa tự dispatch `coursePageEntered` ở nhiều chỗ vừa tự fetch trên `NavigationEnd` nếu không có chính sách dedupe. Một owner phải chịu trách nhiệm khởi động I/O.

### 13.1. Action thể hiện identity và session

Tệp `course.actions.ts`:

```ts
import { createAction, props } from '@ngrx/store';

export interface Course {
  readonly id: string;
  readonly title: string;
  readonly summary: string;
}

export const coursePageEntered = createAction(
  '[Router UI] Course Page Entered',
  props<{ courseId: string; userId: string }>()
);

export const courseRefreshRequested = createAction(
  '[Course Page] Refresh Requested',
  props<{ courseId: string; userId: string }>()
);

export const courseLoadSucceeded = createAction(
  '[Courses API] Load Succeeded',
  props<{ courseId: string; userId: string; course: Course }>()
);

export const courseLoadFailed = createAction(
  '[Courses API] Load Failed',
  props<{ courseId: string; userId: string; message: string }>()
);

export const userSessionCleared = createAction(
  '[Auth] Session Cleared'
);
```

### 13.2. Reducer chỉ thay đổi state, không chạy Router/HTTP

```ts
import { createReducer, on } from '@ngrx/store';
import {
  Course, coursePageEntered, courseRefreshRequested,
  courseLoadSucceeded, courseLoadFailed, userSessionCleared
} from './course.actions';

interface RequestKey {
  readonly courseId: string;
  readonly userId: string;
}

export interface CourseFeatureState {
  readonly status: 'idle' | 'loading' | 'success' | 'error';
  readonly key: RequestKey | null;
  readonly course: Course | null;
  readonly error: string | null;
}

export const initialCourseFeatureState: CourseFeatureState = {
  status: 'idle',
  key: null,
  course: null,
  error: null
};

function isCurrent(
  state: CourseFeatureState,
  action: RequestKey
): boolean {
  return state.key?.courseId === action.courseId &&
    state.key?.userId === action.userId;
}

export const courseFeatureReducer = createReducer(
  initialCourseFeatureState,
  on(coursePageEntered, (_state, key): CourseFeatureState => ({
    status: 'loading',
    key: { courseId: key.courseId, userId: key.userId },
    course: null,
    error: null
  })),
  on(courseRefreshRequested, (state, key): CourseFeatureState =>
    isCurrent(state, key)
      ? { ...state, status: 'loading', error: null }
      : state
  ),
  on(courseLoadSucceeded, (state, action): CourseFeatureState =>
    isCurrent(state, action)
      ? {
          ...state,
          status: 'success',
          course: action.course,
          error: null
        }
      : state
  ),
  on(courseLoadFailed, (state, action): CourseFeatureState =>
    isCurrent(state, action)
      ? { ...state, status: 'error', error: action.message }
      : state
  ),
  on(userSessionCleared, (): CourseFeatureState =>
    initialCourseFeatureState
  )
);
```

Reducer dùng key `courseId + userId` để không nhận response của **ID hoặc người dùng đã đổi**. Với request lặp cho **cùng key**, reducer này chưa phân biệt operation ID; nếu cho phép hai GET cùng key chạy song song và kết thúc không theo thứ tự, cần thêm `requestId`/epoch hoặc chọn policy chỉ một request cho key. **State key không thay thế cancellation.**

### 13.3. Effect chọn request mới nhất, bắt lỗi bên trong

```ts
import { HttpClient } from '@angular/common/http';
import { Injectable, inject } from '@angular/core';
import { Actions, createEffect, ofType } from '@ngrx/effects';
import { catchError, map, of, switchMap, takeUntil } from 'rxjs';
import {
  Course, coursePageEntered, courseRefreshRequested,
  courseLoadSucceeded, courseLoadFailed, userSessionCleared
} from './course.actions';

@Injectable()
export class CourseEffects {
  private readonly http = inject(HttpClient);
  private readonly actions$ = inject(Actions);

  readonly load$ = createEffect(() => {
    const loads$ = this.actions$.pipe(
      ofType(coursePageEntered, courseRefreshRequested)
    );

    return loads$.pipe(
      switchMap(({ courseId, userId }) =>
        this.http.get<Course>(
          '/api/courses/' + encodeURIComponent(courseId)
        ).pipe(
          // Với xác thực thực tế, server kiểm session; userId chỉ
          // dùng để liên kết action với state, không cấp quyền.
          map(course =>
            course.id === courseId
              ? courseLoadSucceeded({ courseId, userId, course })
              : courseLoadFailed({
                  courseId, userId,
                  message: 'API trả không đúng bản ghi.'
                })
          ),
          catchError(() => of(courseLoadFailed({
            courseId, userId,
            message: 'Không tải được khóa học.'
          }))),
          // Khi logout, hủy request pending ngay.
          takeUntil(this.actions$.pipe(ofType(userSessionCleared)))
        )
      )
    );
  });
}
```

`switchMap` làm request load mới nhất thay thế request cũ. `catchError` nằm trong inner HTTP, nên lỗi một GET không kết thúc Effect nhận action mới. `takeUntil` theo logout hủy inner HTTP đang chạy, nhưng nếu còn action load phát *sau logout*, chúng vẫn có thể khởi động GET; vì thế adapter dispatch và auth guard phải ngăn hành động khi chưa xác thực, hoặc Effect phải kết hợp session state để gate requests.

**Lưu ý giao thức:** `userId` trong action không được đưa làm quyền truy cập API. Đó chỉ là correlation key cho reducer; backend dựa vào phiên thực tế (cookie/token) để quyết định quyền. Nếu dùng multi-tenant, khóa state phải phản ánh tenant/permission context và reset đầy đủ khi đổi phiên.

### 13.4. Bridge Router state vào NgRx tại một nơi

Một adapter ở routed component có thể subscribe `paramMap` và auth state, dispatch `coursePageEntered` khi identity đổi:

```ts
import {
  Component, DestroyRef, inject
} from '@angular/core';
import { ActivatedRoute } from '@angular/router';
import { Store } from '@ngrx/store';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import {
  combineLatest, distinctUntilChanged, map
} from 'rxjs';
import { AuthSessionStore } from './auth-session.store';
import { identifyRequest, sameIdentity } from './request-identity';
import { coursePageEntered, userSessionCleared } from './course.actions';

@Component({
  selector: 'app-course-router-adapter',
  standalone: true,
  template: `<p>Dữ liệu được hiển thị bởi các selector feature.</p>`
})
export class CourseRouterAdapterComponent {
  private readonly route = inject(ActivatedRoute);
  private readonly auth = inject(AuthSessionStore);
  private readonly store = inject(Store);
  private readonly destroyRef = inject(DestroyRef);

  constructor() {
    combineLatest([
      this.route.paramMap.pipe(
        map(params => params.get('courseId')),
        distinctUntilChanged()
      ),
      this.auth.state$
    ]).pipe(
      map(([id, session]) => identifyRequest(id, session)),
      distinctUntilChanged(sameIdentity),
      takeUntilDestroyed(this.destroyRef)
    ).subscribe(identity => {
      if (identity.kind === 'ready') {
        this.store.dispatch(coursePageEntered({
          courseId: identity.courseId,
          userId: identity.userId
        }));
      } else if (identity.kind === 'anonymous') {
        this.store.dispatch(userSessionCleared());
      }
    });
  }
}
```

Đây là **phương án thay thế** facade tự gọi HTTP trong mục 8, không phải phần chạy đồng thời trên cùng route. Nếu hai cơ chế cùng hoạt động, mỗi lần navigation có thể gửi **hai GET**. Chỉ định một owner I/O cho feature, rồi test số request.

## 14. Kiểm thử Router, auth và HTTP cùng nhau

Test một luồng router phản ứng không thể chỉ assert một hàm `map`. Ta cần kiểm chứng:

- URL/guard thật sự có điều hướng như mong đợi không?
- Khi route ID đổi, HTTP pending có bị hủy không?
- Khi auth hết phiên, state nhạy cảm có bị xóa ngay không?
- Nếu đổi query param tab nhưng ID không đổi, có phát GET thừa không?
- Nếu người dùng refresh cùng course ID, một request mới có được bắt đầu không?

`RouterTestingHarness` giúp điều hướng trong TestBed đến routed component, còn `HttpTestingController` giúp giữ request ở trạng thái pending, `flush` response và kiểm tra `cancelled`. Đừng gọi `await fixture.whenStable()` khi đang cố tình để HTTP không được flush nếu môi trường test chờ pending async tasks; hãy điều hướng, bắt request, flush, rồi mới assert kết quả UI.

### 14.1. TestBed dùng route thật và HTTP test backend

Tệp `course-page.router.spec.ts`:

```ts
import { provideHttpClient } from '@angular/common/http';
import {
  HttpTestingController, provideHttpClientTesting
} from '@angular/common/http/testing';
import { Router, provideRouter } from '@angular/router';
import { RouterTestingHarness } from '@angular/router/testing';
import { TestBed } from '@angular/core/testing';

import { AuthSessionStore } from './auth-session.store';
import { CoursePageComponent } from './course-page.component';
import { routes } from './app.routes';

describe('Router + authentication + course state', () => {
  let auth: AuthSessionStore;
  let controller: HttpTestingController;

  const userA = { id: 'user-A', displayName: 'Alice' };
  const userB = { id: 'user-B', displayName: 'Bob' };

  beforeEach(() => {
    TestBed.configureTestingModule({
      providers: [
        provideRouter(routes),
        provideHttpClient(),
        provideHttpClientTesting()
      ]
    });
    auth = TestBed.inject(AuthSessionStore);
    controller = TestBed.inject(HttpTestingController);
  });

  afterEach(() => controller.verify({ ignoreCancelled: true }));

  it('anonymous bị guard chuyển sang login, không GET course', async () => {
    auth.markAnonymous();
    const harness = await RouterTestingHarness.create();

    await harness.navigateByUrl('/courses/C-101');
    const url = TestBed.inject(Router).url;

    expect(url.startsWith('/login?')).toBeTrue();
    expect(url).toContain('returnUrl=');
    controller.expectNone('/api/courses/C-101');
  });

  it('authenticated cho phép vào C-101 và tải đúng bản ghi', async () => {
    auth.markAuthenticated(userA);
    const harness = await RouterTestingHarness.create();
    const page = await harness.navigateByUrl(
      '/courses/C-101',
      CoursePageComponent
    );

    expect(page.state().status).toBe('loading');
    const request = controller.expectOne('/api/courses/C-101');
    expect(request.request.method).toBe('GET');

    request.flush({
      id: 'C-101',
      title: 'Angular',
      summary: 'Khóa học Signals'
    });

    expect(page.state().status).toBe('success');
    expect(page.state().course?.id).toBe('C-101');
    expect(page.state().context?.userId).toBe('user-A');
    harness.detectChanges();
    expect(harness.routeNativeElement?.textContent)
      .toContain('Angular');
  });

  it('route ID mới hủy GET cũ và chỉ nhận dữ liệu mới', async () => {
    auth.markAuthenticated(userA);
    const harness = await RouterTestingHarness.create();
    await harness.navigateByUrl('/courses/C-101', CoursePageComponent);

    const requestA = controller.expectOne('/api/courses/C-101');
    expect(requestA.cancelled).toBeFalse();

    const page = await harness.navigateByUrl(
      '/courses/C-202',
      CoursePageComponent
    );
    expect(requestA.cancelled).toBeTrue();
    expect(page.state().status).toBe('loading');
    expect(page.state().course).toBeNull();

    const requestB = controller.expectOne('/api/courses/C-202');
    requestB.flush({
      id: 'C-202',
      title: 'NgRx',
      summary: 'Store và Effects'
    });

    expect(page.state().status).toBe('success');
    expect(page.state().course?.id).toBe('C-202');
  });

  it('đổi tab bằng query param không gửi lại GET Course', async () => {
    auth.markAuthenticated(userA);
    const harness = await RouterTestingHarness.create();
    await harness.navigateByUrl(
      '/courses/C-101?tab=overview',
      CoursePageComponent
    );
    controller.expectOne('/api/courses/C-101').flush({
      id: 'C-101',
      title: 'Angular',
      summary: 'Signals'
    });

    const page = await harness.navigateByUrl(
      '/courses/C-101?tab=reviews',
      CoursePageComponent
    );

    expect(page.tab()).toBe('reviews');
    expect(page.state().status).toBe('success');
    controller.expectNone('/api/courses/C-101');
  });

  it('refresh cùng URL có request mới và giữ dữ liệu cũ', async () => {
    auth.markAuthenticated(userA);
    const harness = await RouterTestingHarness.create();
    const page = await harness.navigateByUrl(
      '/courses/C-101',
      CoursePageComponent
    );
    controller.expectOne('/api/courses/C-101').flush({
      id: 'C-101',
      title: 'Angular v1',
      summary: 'Old'
    });

    expect(page.facade.refresh()).toBeTrue();
    expect(page.state().status).toBe('reloading');
    expect(page.state().course?.title).toBe('Angular v1');

    const refreshed = controller.expectOne('/api/courses/C-101');
    refreshed.flush({
      id: 'C-101',
      title: 'Angular v2',
      summary: 'New'
    });

    expect(page.state().status).toBe('success');
    expect(page.state().course?.title).toBe('Angular v2');
    expect(TestBed.inject(Router).url).toBe('/courses/C-101');
  });
});
```

**Về tính tự chứa của test:** các đoạn nằm trong cùng `describe` nên dùng chung `beforeEach`/`afterEach` và `userA`. Nếu chạy lẻ từng `it` trong một file khác, cần đưa chúng trở lại cùng scope hoặc khởi tạo lại TestBed. Không gắn `provideHttpClientTesting` trước `provideHttpClient`, vì provider test phải thay backend của client đã cấu hình.

### 14.2. Auth đổi trong cùng URL phải xóa state và hủy request

Thêm các test sau vào **cùng `describe`**:

```ts
it('logout khi GET pending hủy request và xóa course cũ', async () => {
  auth.markAuthenticated(userA);
  const harness = await RouterTestingHarness.create();
  const page = await harness.navigateByUrl(
    '/courses/C-101',
    CoursePageComponent
  );
  const pending = controller.expectOne('/api/courses/C-101');

  auth.markAnonymous();

  expect(pending.cancelled).toBeTrue();
  expect(page.state().status).toBe('sign-in-required');
  expect(page.state().course).toBeNull();
  controller.expectNone('/api/courses/C-101');

  // Guard được chạy khi activate; route đã activate không nhất thiết
  // tự điều hướng chỉ vì auth đổi. Session coordinator xử lý redirect.
  expect(TestBed.inject(Router).url).toBe('/courses/C-101');
});

it('đổi user trong cùng URL không giữ Course của user trước', async () => {
  auth.markAuthenticated(userA);
  const harness = await RouterTestingHarness.create();
  const page = await harness.navigateByUrl(
    '/courses/C-101',
    CoursePageComponent
  );

  controller.expectOne('/api/courses/C-101').flush({
    id: 'C-101',
    title: 'Course for A',
    summary: 'Visible to user A'
  });
  expect(page.state().context?.userId).toBe('user-A');
  expect(page.state().course?.title).toBe('Course for A');

  auth.markAuthenticated(userB); // URL không đổi.
  expect(page.state().status).toBe('loading');
  expect(page.state().context?.userId).toBe('user-B');
  expect(page.state().course).toBeNull();

  controller.expectOne('/api/courses/C-101').flush({
    id: 'C-101',
    title: 'Course for B',
    summary: 'Visible to user B'
  });
  expect(page.state().status).toBe('success');
  expect(page.state().course?.title).toBe('Course for B');
});

it('HTTP lỗi có thể retry cùng route mà không điều hướng lại', async () => {
  auth.markAuthenticated(userA);
  const harness = await RouterTestingHarness.create();
  const page = await harness.navigateByUrl(
    '/courses/C-101',
    CoursePageComponent
  );

  controller.expectOne('/api/courses/C-101').flush(
    { message: 'Unavailable' },
    { status: 503, statusText: 'Service Unavailable' }
  );
  expect(page.state().status).toBe('error');
  expect(page.state().course).toBeNull();

  expect(page.facade.refresh()).toBeTrue();
  controller.expectOne('/api/courses/C-101').flush({
    id: 'C-101',
    title: 'Angular after retry',
    summary: 'Recovered'
  });
  expect(page.state().status).toBe('success');
  expect(page.state().course?.title).toBe('Angular after retry');
});
```

**Ý nghĩa của test logout:** `switchMap` phải hủy HTTP cũ và xóa Course khỏi facade **ngay cả khi Router chưa chuyển sang login**. Guard chỉ quyết định lúc activate route, không tự xóa cache của component đã activate. Trong sản phẩm, việc redirect khi phiên kết thúc là một trách nhiệm riêng của session coordinator/application shell.

### 14.3. Guard phải phân biệt `checking` và `anonymous`

`AuthSessionStore` khởi tạo bằng `checking`. Ta không nên redirect ngay khi chưa kiểm tra xong. Một test cho việc **guard chờ kết luận**:

```ts
it('guard chờ checking, không quyết định anonymous quá sớm', async () => {
  // Mặc định auth là {kind:'checking'} trong beforeEach.
  const harness = await RouterTestingHarness.create();
  const navigation = harness.navigateByUrl(
    '/courses/C-101',
    CoursePageComponent
  );

  // Không có course HTTP khi chưa có kết quả kiểm tra phiên.
  controller.expectNone('/api/courses/C-101');

  // Giả lập bootstrap/session API đã xác minh người dùng.
  auth.markAuthenticated(userA);
  const page = await navigation;

  expect(page.state().status).toBe('loading');
  controller.expectOne('/api/courses/C-101').flush({
    id: 'C-101', title: 'Angular', summary: 'Authenticated'
  });
  expect(page.state().status).toBe('success');
});
```

Nếu session API có thể lỗi/timeout, guard cần được thông báo một state quyết định cuối (`anonymous` hoặc state lỗi riêng có UI xử lý). Không viết code production giữ `checking` vĩnh viễn và không giả định guard tự biết khi nào một Promise bên ngoài đã kết thúc.

### 14.4. Test click UI thực sự phát lệnh điều hướng

Test trước dùng `harness.navigateByUrl` để tập trung vào Router. Với event thật từ template, có thể click button và chờ `NavigationEnd`:

```ts
import { NavigationEnd, Router } from '@angular/router';
import { firstValueFrom, filter, take } from 'rxjs';

it('click Xem C-202 chuyển URL, đổi ID và hủy GET A', async () => {
  auth.markAuthenticated(userA);
  const harness = await RouterTestingHarness.create();
  await harness.navigateByUrl('/courses/C-101', CoursePageComponent);
  const requestA = controller.expectOne('/api/courses/C-101');

  const router = TestBed.inject(Router);
  const navigationFinished = firstValueFrom(router.events.pipe(
    filter((event): event is NavigationEnd =>
      event instanceof NavigationEnd
    ),
    take(1)
  ));

  const buttons = Array.from(
    harness.routeNativeElement?.querySelectorAll('button') ?? []
  );
  const nextButton = buttons.find(button =>
    button.textContent?.includes('Xem C-202')
  );
  expect(nextButton).toBeDefined();
  nextButton!.click();

  await navigationFinished;
  expect(router.url).toBe('/courses/C-202');
  expect(requestA.cancelled).toBeTrue();

  controller.expectOne('/api/courses/C-202').flush({
    id: 'C-202', title: 'NgRx', summary: 'Updated after click'
  });
});
```

Chờ `NavigationEnd` là kiểm tra điều hướng đã **thành công**, khác với việc chỉ gọi `router.navigate` rồi đoán URL sẽ đổi. Nếu guard redirect/cancel, Promise chờ riêng `NavigationEnd` có thể nhận NavigationEnd của trang đích khác hoặc không nhận event mong đợi; test sản phẩm cần phân biệt `NavigationCancel`/`NavigationError` theo yêu cầu. Với trường hợp này, auth đã authenticated và route hợp lệ nên kỳ vọng `/courses/C-202`.

### 14.5. Marble test: kết hợp route identity và auth state

`TestScheduler` hữu ích khi tách logic combineLatest ra thành các Observable thuần. Ví dụ kiểm tra ba thời điểm:

```ts
import {
  combineLatest, distinctUntilChanged, map
} from 'rxjs';
import { TestScheduler } from 'rxjs/testing';

it('route mới và logout làm identity đổi đúng thời điểm', () => {
  const scheduler = new TestScheduler((actual, expected) => {
    expect(actual).toEqual(expected);
  });

  scheduler.run(({ hot, expectObservable }) => {
    const ids$ = hot('a---b---|', {
      a: 'C-101',
      b: 'C-202'
    });
    const users$ = hot('--u---x-|', {
      u: 'user-A',
      x: null
    });

    const keys$ = combineLatest([ids$, users$]).pipe(
      map(([id, userId]) =>
        userId ? userId + '/' + id : 'anonymous'
      ),
      distinctUntilChanged()
    );

    expectObservable(keys$).toBe('--a-b-c-|', {
      a: 'user-A/C-101',
      b: 'user-A/C-202',
      c: 'anonymous'
    });
  });
});
```

Marble test chứng minh **thời điểm phát identity**, không chứng minh HTTP thật đã được hủy. Để kiểm cancellation, dùng `HttpTestingController` và `request.cancelled` như mục 14.1–14.2. Đây là lý do cần cả **unit test operators** và **integration test Angular Router/HTTP**.

### 14.6. Test reducer: response của người dùng cũ không làm rò dữ liệu

Với phương án NgRx ở mục 13, kiểm tra reducer không nhận một response cũ sau session reset:

```ts
import {
  coursePageEntered, courseLoadSucceeded,
  userSessionCleared
} from './course.actions';
import {
  courseFeatureReducer, initialCourseFeatureState
} from './course.reducer';

it('reducer bỏ success thuộc session trước', () => {
  const entered = courseFeatureReducer(
    initialCourseFeatureState,
    coursePageEntered({
      courseId: 'C-101',
      userId: 'user-A'
    })
  );

  const cleared = courseFeatureReducer(
    entered,
    userSessionCleared()
  );
  expect(cleared.course).toBeNull();
  expect(cleared.key).toBeNull();

  const stale = courseFeatureReducer(
    cleared,
    courseLoadSucceeded({
      courseId: 'C-101',
      userId: 'user-A',
      course: {
        id: 'C-101',
        title: 'Private content of user A',
        summary: 'Do not render after logout'
      }
    })
  );
  expect(stale).toBe(cleared);
});
```

Test này kiểm tra lớp phòng vệ reducer. Nó không thay việc **hủy HTTP**, invalidation cache hoặc kiểm quyền server. Trong ứng dụng thật, cache shared của root service/NgRx phải có chính sách reset khi đổi phiên, không chỉ ẩn một component.

## 15. Edge cases: đừng để event, state và side effect lệch nhau

### 15.1. User click lại cùng course đang hiển thị

Giả sử URL đã là `/courses/C-101`. Gọi:

```ts
void router.navigate(['/courses', 'C-101']);
```

không phải một refresh command đáng tin cậy. Tùy Router config `onSameUrlNavigation` và reuse strategy, navigation tới cùng URL có thể bị bỏ qua hoặc component không được tạo lại. Ngay cả nếu Router đánh giá navigation, `paramMap` vẫn có ID không đổi và `distinctUntilChanged` trong facade không khởi động GET.

Nếu nghiệp vụ muốn **Làm mới C-101**, gọi `facade.refresh()`. Nếu cần reload router state/guard/resolver toàn route, hãy định nghĩa rõ `onSameUrlNavigation` và `runGuardsAndResolvers` theo mục tiêu Router; chúng **không thay** quy tắc freshness của HTTP trong facade.

### 15.2. Auth chuyển từ authenticated sang checking để làm mới phiên

Ứng dụng có thể đặt `auth.kind='checking'` khi bắt đầu xác minh lại phiên. Với facade đã xây, điều này làm identity đổi và **hủy HTTP hiện tại, xóa Course** cho tới khi xác thực được xác nhận. Đây là chính sách an toàn với dữ liệu riêng; đổi lại có thể tạo nhấp nháy khi refresh phiên thường xuyên.

Nếu sản phẩm muốn kiểm tra lại token **trong nền** mà vẫn giữ quyền đang có cho tới khi backend xác nhận hết hạn, mô hình auth cần biểu diễn rõ:

```ts
type RichAuthState =
  | { kind: 'uninitialized' }
  | { kind: 'anonymous' }
  | {
      kind: 'authenticated';
      userId: string;
      revalidating: boolean;
    };
```

Khi ấy `revalidating` chỉ mô tả quá trình kiểm tra trong nền; việc có được tiếp tục hiển thị dữ liệu hay không là **chính sách bảo mật của ứng dụng**, không nên ngầm suy từ boolean. Với dữ liệu đặc biệt nhạy cảm, có thể lựa chọn che nội dung trong thời gian xác minh lại.

### 15.3. Có nhiều tầng `ActivatedRoute`

Nếu route config là:

```ts
const routes = [
  {
    path: 'courses/:courseId',
    children: [
      { path: 'details', component: CourseDetailsComponent }
    ]
  }
];
```

thì component được activate ở **child route** có thể cần đọc `this.route.parent?.paramMap` thay vì `this.route.paramMap` để lấy `:courseId`. Ví dụ chính của bài dùng component trực tiếp ở `courses/:courseId` nên `ActivatedRoute` hiện tại chứa param. Không mặc định rằng tất cả params của mọi parent route luôn xuất hiện trong `paramMap` của child trong mọi cấu hình inheritance.

Nếu dùng cùng một course facade ở nhiều cấp, định nghĩa rõ route node nào là owner của `courseId` và cung cấp/đưa route vào đúng service.

### 15.4. Query params không phải toàn bộ là UI-only

Một trang có:

```text
/courses/C-101?tab=reviews&sort=newest&page=2
```

Nếu tab đánh giá gọi API riêng, `sort` và `page` ảnh hưởng **request danh sách reviews**. Khi đó:

- GET Course detail có key `courseId + userId`.
- GET Reviews có key `courseId + userId + sort + page`.
- UI chọn tab có thể quyết định **có subscribe** vào stream Reviews hay không.

Không đưa mọi query param vào **tất cả** request. Ngược lại, đừng bỏ qua query params thật sự thay đổi nội dung server. Chia request identity theo **đầu ra dữ liệu** là cách giảm fetch dư và tách cancellation.

### 15.5. `NavigationEnd` không đồng nghĩa tất cả HTTP đã xong

Một route được activate và `NavigationEnd` phát khi navigation thành công, nhưng HTTP do component bắt đầu **sau activation** vẫn có thể pending. Vì vậy, một global loading bar dựa duy nhất vào `Router.events` có thể tắt trong khi dữ liệu detail vẫn đang `loading`.

Thiết kế hai chỉ báo riêng:

- **Navigation progress:** đang điều hướng/guard/resolver.
- **Data loading progress:** đang chờ một HTTP cụ thể của màn hình.

Nếu UX muốn một chỉ báo tổng hợp, phải có mô hình gộp state với quy tắc ưu tiên và teardown rõ ràng, không suy “navigation end là tất cả API đã hoàn tất”.

### 15.6. Resolver, guard và HTTP trong component có thể tạo tải trùng

Angular Router có thể dùng resolver để tải dữ liệu **trước khi activate** route. Nếu cùng lúc component/facade cũng gọi GET Course theo `paramMap`, bạn có thể gửi **hai request** cho cùng ID.

Chọn một trong hai chiến lược hoặc chia trách nhiệm:

- **Resolver làm owner dữ liệu ban đầu:** component nhận resolved data và không tự GET lại ngay khi activate; refresh dùng cơ chế riêng.
- **Facade làm owner dữ liệu:** guard chỉ kiểm điều kiện điều hướng; component tự tải/hủy theo route và auth.
- **Shared cache owner:** cả resolver và component cùng truy cập một nguồn cache có dedupe, invalidation và quyền truy cập rõ.

Không nghĩ rằng cùng URL tự động làm mọi HTTP Observable dùng chung một subscription.

### 15.7. Lỗi 401 trong lúc người dùng vẫn đang xem route

Một response `401` từ endpoint yêu cầu đăng nhập là tín hiệu cần **xác minh/invalidate phiên** theo chính sách auth. Bạn có thể tổ chức bằng một interceptor thay vì mỗi component tự sửa auth:

```ts
import { inject } from '@angular/core';
import {
  HttpErrorResponse, HttpInterceptorFn
} from '@angular/common/http';
import { tap } from 'rxjs';
import { AuthSessionStore } from './auth-session.store';

export const protectedApiSessionInterceptor: HttpInterceptorFn =
  (request, next) => {
    const auth = inject(AuthSessionStore);

    return next(request).pipe(
      tap({
        error: (error: unknown) => {
          if (
            error instanceof HttpErrorResponse &&
            error.status === 401 &&
            request.url.startsWith('/api/courses/')
          ) {
            // Đây là policy cho protected API trong ví dụ.
            // Production cần thống nhất session coordinator,
            // tránh coi mọi 401 của public/login endpoint là logout.
            auth.markAnonymous();
          }
        }
      })
    );
  };
```

Đăng ký ở bootstrap khi thật sự chọn chính sách này:

```ts
import {
  provideHttpClient, withInterceptors
} from '@angular/common/http';

// Trong providers của bootstrapApplication:
provideHttpClient(
  withInterceptors([protectedApiSessionInterceptor])
);
```

Không thêm `provideHttpClient()` lần thứ hai song song với provider này. Khi interceptor chuyển auth sang anonymous, facade dọn dữ liệu; session coordinator có thể điều hướng tới login sau đó. Nếu backend trả 403 cho thiếu quyền Course nhưng người dùng vẫn còn phiên hợp lệ, không tự logout toàn hệ thống.

### 15.8. SSR/hydration và Browser API

Router, guard và một phần logic xác thực có thể tham gia SSR tùy cấu hình. Không đọc trực tiếp `window.localStorage`/`document` từ một guard hoặc service khởi tạo chung server/client mà không kiểm tra môi trường. Server rendering cũng cần context **theo mỗi request**: không dùng biến module-global/static chứa thông tin auth của một user rồi chia sẻ cho request SSR khác.

Nếu dùng pre-rendering tĩnh, không thể giả định một trang HTML đã chứa dữ liệu riêng của người dùng đang xem. Sau hydration, client phải xác minh session theo hợp đồng và tránh nhấp nháy/leak dữ liệu giữa server snapshot và client auth. Analytics navigation chỉ chạy nơi được phép, không mặc định gửi cả SSR và browser.

## 16. Bảng lỗi thường gặp

| Triệu chứng | Nguyên nhân khả dĩ | Hướng kiểm tra/sửa |
| --- | --- | --- |
| Click C-202 nhưng UI đổi trước khi URL thật sự thay | Ghi local selectedId ngay tại handler, Router có thể từ chối | URL/`paramMap` làm nguồn ID, handler chỉ `navigate` |
| Đổi C-101 → C-202 nhưng component không gọi `ngOnInit` nữa | Router reuse cùng component | Lắng nghe `ActivatedRoute.paramMap` |
| Chọn tab đánh giá làm tải lại Course GET | Query param không liên quan nằm trong request identity | Tách `tab` UI state khỏi HTTP Course key |
| Bấm Làm mới cùng ID nhưng không có GET | Chỉ `selectedId.set(id)`/navigate cùng URL | Command `refresh$` hoặc `resource.reload()` có owner rõ |
| Hai GET cho mỗi navigation | Vừa resolver vừa facade/Effect tự fetch | Chỉ định một owner I/O hoặc cache/dedupe |
| Redirect sang login quá sớm khi mới mở app | Coi `checking` là anonymous | Guard đợi trạng thái auth đã xác định |
| Navigation cứ quay mãi | Guard chờ `checking` vĩnh viễn, hoặc login bị guard | Có timeout/error policy; tránh redirect loop |
| Vẫn hiển thị Course A sau logout | Route guard không tự re-run; cache không reset | Auth state vào pipeline, xóa state và hủy HTTP |
| User B nhìn thấy state của user A cùng URL | Key chỉ theo courseId hoặc cache root không phân phiên | Key theo session/user/tenant, reset khi đổi phiên |
| Response GET cũ ghi đè Course mới | Nested subscribe/không hủy nguồn cũ | `switchMap` theo request identity + stale guard |
| Click refresh liên tiếp gây HTTP dư | Không có concurrency policy | Disable trong loading, queue hoặc newest-wins |
| `NavigationStart` bị tính là page view | Navigation có thể cancel/error/redirect | Chỉ tính `NavigationEnd` và dedupe |
| Spinner tắt khi navigation xong dù Course chưa có | Gộp navigation pending và data loading | Theo dõi riêng hai loại trạng thái |
| Lỗi HTTP làm facade không nhận route mới | `catchError` ở bên ngoài stream route dài hạn | Catch trong inner HTTP, emit error state |
| Đặt `takeUntilDestroyed` trước `switchMap` | Inner HTTP có thể còn sống khi outer source complete | Đặt operator sau toàn pipeline kết quả |
| Dùng `effect` để sync hai chiều Signal ID/URL | Vòng điều hướng, state lệch khi guard từ chối | Router là source of truth, command navigate |
| Gọi `toSignal` trong getter/template | Subscription mới và có thể GET trùng | Tạo một adapter ở field/injection context |
| Dùng `toObservable(signal)` làm nhật ký từng click | Signal stabilization có thể gom cập nhật | Dùng `Subject` hoặc action stream |
| Đọc route param ở sai cấp child | ID nằm ở parent `ActivatedRoute` | Kiểm tra `route.parent`/route tree |
| Dùng local auth flag làm authorization | Browser state có thể bị sửa; quyền cần server | Guard UX + API check 401/403 |
| Logout client bị hiểu là server đã hủy mọi request | Abort không đảm bảo server chưa xử lý | Server session invalidation + idempotency khi ghi |
| Test chỉ gọi `fixture.detectChanges()` | Có thể che thiếu notification/lifecycle | Test Router thực, HTTP request và stability có chủ đích |

## 17. Bài tập thực hành

### Bài 1 — Phân loại nguồn và nhiệm vụ

Cho một trang `/courses/C-101?tab=reviews`, có nút **C-202**, nút **Làm mới**, và trạng thái auth `checking`. Hãy phân loại những dữ kiện sau thành **UI command**, **navigation event**, **route state** hay **auth state**:

1. Người dùng bấm **C-202**.
2. Router phát `NavigationStart`.
3. `ActivatedRoute.paramMap` phát `C-202`.
4. `queryParamMap.get('tab')` trả `reviews`.
5. `AuthSessionStore` phát `authenticated(user-A)`.
6. Người dùng bấm **Làm mới** trong khi vẫn ở C-202.

Nêu dữ kiện nào **được phép làm thay đổi HTTP Course** và dữ kiện nào chỉ là tín hiệu tiến trình/UI.

### Bài 2 — Guard không redirect quá sớm

Ban đầu `AuthState = {kind:'checking'}`. Sau một HTTP kiểm tra session, server trả 200 với user A. Vì sao guard dưới đây sai?

```ts
export const badGuard: CanActivateFn = () => {
  const auth = inject(AuthSessionStore);
  return auth.state().kind === 'authenticated';
};
```

Viết lại guard dưới dạng Observable, dùng `filter`, `take(1)` và `UrlTree` để chuyển sang `/login` **chỉ khi đã xác định anonymous**.

### Bài 3 — Một URL mới, component cũ

Một component được activate ở route `courses/:courseId` và chỉ lấy `courseId` trong `ngOnInit`. Người dùng chuyển C-101 → C-202 bằng cùng route config, nhưng component không bị destroy và URL đã thay. Vì sao HTTP vẫn tải C-101? Viết một stream từ `route.paramMap` dùng `map` và `distinctUntilChanged`.

### Bài 4 — Query parameter có ảnh hưởng HTTP không?

Giả sử ứng dụng có:

```text
/courses/C-101?tab=overview
/courses/C-101?tab=reviews
/courses/C-101?tab=reviews&sort=popular
```

GET Course detail chỉ phụ thuộc Course ID; GET Reviews phụ thuộc ID, `sort` và `page`. Đề xuất **hai request identity** để tránh tải lại detail khi người dùng chỉ thay tab hoặc sắp xếp reviews.

### Bài 5 — Hai click có được coi là một Signal change?

Người dùng đang xem C-101 bấm nút **Làm mới** hai lần. Nếu code chỉ gọi `selectedId.set('C-101')` thì điều gì có thể xảy ra? Hãy đề xuất một `Subject<void>` hoặc NgRx action `courseRefreshRequested` và policy khi request đang pending.

### Bài 6 — Auth A → B trong cùng route

URL giữ nguyên `/courses/C-101`. Auth đổi từ `authenticated(user-A)` sang `authenticated(user-B)`. Nếu `distinctUntilChanged` chỉ so Course ID thì có rủi ro gì? Thiết kế `RequestIdentity` và điều kiện so sánh để GET của B có thể được tạo và dữ liệu A không tiếp tục xuất hiện.

### Bài 7 — Logout trong lúc GET pending

Tình huống:

```text
GET /api/courses/C-101 pending (user A)
auth.next(anonymous)
Router URL vẫn /courses/C-101
```

Nêu điều facade phải thực hiện **ngay khi auth state đổi**, lý do không nên chỉ trông chờ guard và cách xác minh với `HttpTestingController`. Client cancel có bảo đảm backend chưa xử lý GET không?

### Bài 8 — Đặt `catchError` và `takeUntilDestroyed` đúng vị trí

So sánh hai pipelines:

```ts
// A
route.paramMap.pipe(
  catchError(() => of(null)),
  switchMap(params => http.get('/api/courses/' + params))
);

// B
route.paramMap.pipe(
  switchMap(params =>
    http.get('/api/courses/' + params).pipe(
      catchError(() => of({status:'error'}))
    )
  ),
  takeUntilDestroyed(destroyRef)
);
```

Vì sao B giữ khả năng tiếp tục nhận route mới sau một HTTP lỗi và hủy inner khi component bị destroy? Cần sửa thêm những gì về type `params` để pipeline B thực sự an toàn?

### Bài 9 — Router events và page-view analytics

Một navigation phát `NavigationStart` rồi `NavigationCancel` vì auth guard redirect tới login. Một developer gửi analytics “đã xem trang Course” ngay ở `NavigationStart`. Sai ở đâu? Sự kiện nào phù hợp hơn để đo **điều hướng thành công**, và cần thêm điều kiện nào về URL nhạy cảm/SSR/deduplication?

### Bài 10 — Unit test và integration test

Viết một test Angular theo các bước:

```text
auth = user-A
navigate '/courses/C-101'
GET C-101 pending
navigate '/courses/C-202'
EXPECT: C-101 cancelled
GET C-202 success
EXPECT: page course.id = C-202
```

Nêu vì sao một unit test chỉ gọi `identifyRequest` không chứng minh HTTP cũ đã bị hủy. Test nên dùng `RouterTestingHarness` và `HttpTestingController` như thế nào?

### Bài 11 — Navigation đang chờ và dữ liệu chưa tải xong

`NavigationEnd` đã phát, nhưng `CoursePageState.status === 'loading'`. Có mâu thuẫn không? Thiết kế hai spinner khác nhau để giải thích tiến trình chuyển route và tiến trình tải dữ liệu.

### Bài 12 — NgRx và duplicate GET

Một ứng dụng đã dùng `@ngrx/router-store` để dispatch action khi Router navigation; đồng thời component `CoursePageComponent` tự gọi `http.get` trong `ngOnInit`; một NgRx Effect khác cũng GET Course khi nhận route action. Một lần navigate tới C-101 có thể sinh bao nhiêu GET? Hãy xác định một owner I/O duy nhất và nêu cách kiểm chứng số request.

### Bài 13 — Mô hình auth phong phú

Người dùng đã đăng nhập, app bắt đầu refresh token trong nền. Nếu chuyển auth sang `checking` và facade che dữ liệu/abort GET, UX có thể bị gì? Thiết kế thêm `revalidating` trong state authenticated và nêu trường hợp nên tiếp tục hiển thị dữ liệu, trường hợp cần ẩn theo chính sách bảo mật.

### Bài 14 — SSR và quyền riêng tư

Một root service có biến static chứa `currentUserId` và khóa cache GET chỉ theo `courseId`. Trong môi trường SSR xử lý nhiều request cùng lúc, có rủi ro gì? Đề xuất phạm vi owner và khóa cache đúng; nêu vì sao client-side Router guard vẫn không thay authorization API.

### Bài 15 — Review một implementation không an toàn

```ts
@Component({
  selector: 'app-bad-course',
  template: `
    <button (click)="selectedId.set('C-202')">C-202</button>
    <p>{{ selectedId() }}: {{ courseTitle() }}</p>
  `
})
class BadCourseComponent {
  selectedId = signal('C-101');
  courseTitle = signal('');

  constructor() {
    effect(() => {
      this.http.get<{title: string}>(
        '/api/courses/' + this.selectedId()
      ).subscribe(result => this.courseTitle.set(result.title));
    });
  }
}
```

Hãy tìm **ít nhất sáu lỗi/rủi ro** liên quan Router, auth, URL consistency, subscription/teardown, race condition, error handling, quyền truy cập và testing. Đề xuất một facade thay thế.

## 18. Đáp án và gợi ý tự đối chiếu

1. **Bài 1:** (1) và (6) là UI command; (2) navigation event; (3), (4) route state; (5) auth state. GET Course chỉ nên thay khi **route ID đã được chấp nhận** hoặc **user/session identity đổi**; refresh command hợp lệ cho cùng identity tạo GET mới. `NavigationStart` và tab chỉ điều khiển tiến trình/giao diện trong bài toán đã định nghĩa.
2. **Bài 2:** Guard sai vì `checking` bị coi như chưa đăng nhập; route có thể bị từ chối trước khi session API hoàn thành. Dùng `auth.state$.pipe(filter(s => s.kind !== 'checking'), take(1), map(s => s.kind === 'authenticated' ? true : router.createUrlTree(['/login'], ...)))`. Phải có policy xử lý khi checking lỗi/quá lâu; guard phía client không cấp quyền API.
3. **Bài 3:** Router mặc định có thể reuse component khi cùng route config; `ngOnInit` không chạy lại. Dùng `route.paramMap.pipe(map(p => p.get('courseId')), distinctUntilChanged(), switchMap(...))` hoặc facade ở mục 8.
4. **Bài 4:** Request detail: `courseId + userId/tenantId`. Request Reviews: `courseId + userId/tenantId + sort + page` (và các filter thật sự ảnh hưởng server); tab chỉ quyết định có dùng Reviews hay không. Không đưa `sort` vào detail GET.
5. **Bài 5:** Same-value `Signal.set` thường không thông báo một thay đổi mới. Dùng `refresh$ = new Subject<void>()` hoặc dispatch action riêng. Policy trong facade đã học là bỏ refresh khi loading/reloading, cho phép refresh ở success/error; có thể thay bằng queue hoặc newest-wins nếu nghiệp vụ yêu cầu.
6. **Bài 6:** Chỉ so ID sẽ coi hai phiên là cùng request, có thể giữ dữ liệu A khi user B đã đăng nhập. Key phải gồm `courseId + userId` hoặc khóa session/tenant thích hợp; khi đổi, clear state ngay và `switchMap` unsubscribe GET cũ trước khi tải B.
7. **Bài 7:** Facade phải hủy GET A, phát `sign-in-required` và `course:null` ngay khi auth anonymous; Router guard không tự re-run đối với route đã activate. `HttpTestingController.expectOne` bắt pending request, sau khi đổi auth assert `request.cancelled === true` và state không còn Course. Client abort không khẳng định server chưa nhận GET.
8. **Bài 8:** Catch trong HTTP inner chuyển lỗi một request thành state mà không complete nguồn route dài hạn; `takeUntilDestroyed` cuối pipeline dừng inner khi owner destroy. Pipeline phải lấy `params.get('courseId')` từ ParamMap, kiểm null và encodeURIComponent, không nối chuỗi `ParamMap` vào URL; type của success/error phải là union hợp lệ.
9. **Bài 9:** `NavigationStart` chưa phải một page view thành công, có thể bị cancel/redirect. Dùng `NavigationEnd` với chính sách analytics, không log token/query riêng tư, cân nhắc SSR/hydration và dedupe event.
10. **Bài 10:** Dùng `provideRouter`, `RouterTestingHarness.navigateByUrl`, `provideHttpClient` và `provideHttpClientTesting`. Giữ request C-101 pending, chuyển route, assert `cancelled`, flush C-202, assert state. Unit test `identifyRequest` chỉ chứng minh mapping key, không đo subscription/HTTP teardown.
11. **Bài 11:** Không mâu thuẫn: navigation đã activate URL, nhưng GET component có thể pending. Một spinner dựa `Router.events`, một spinner dựa `CoursePageState.status`; không dùng `NavigationEnd` để suy HTTP đã complete.
12. **Bài 12:** Có thể có ít nhất hai GET từ component và Effect, thậm chí nhiều hơn nếu các consumer subscribe cold HTTP khác nhau. Chọn **một** facade/Effect/resolver/cache owner để gọi HTTP, các nơi khác dùng state selector/read-only. Test `expectOne` và `verify` đảm bảo không có GET dư.
13. **Bài 13:** Nếu chuyển sang checking mỗi lần refresh token, UI có thể nhấp nháy và hủy request cần thiết. Có thể giữ `{kind:'authenticated', userId, revalidating:true}` khi quyền còn được coi là hợp lệ theo chính sách và chỉ dọn state nếu kết quả refresh xác nhận hết phiên; dữ liệu nhạy cảm có thể yêu cầu che trong giai đoạn kiểm tra.
14. **Bài 14:** Static root state trong SSR có thể rò user A sang request B. Auth state và cache phải có owner theo request/session thích hợp, khóa theo quyền/user/tenant và chính sách xóa; API luôn kiểm token/cookie và quyền dữ liệu, không tin vào client Router guard.
15. **Bài 15:** (i) writable selectedId có thể lệch URL; (ii) không dùng `ActivatedRoute.paramMap` khi route tái sử dụng; (iii) không gate auth; (iv) `effect` tạo nested HTTP subscription không cleanup; (v) response C-101 có thể đến sau C-202 và ghi đè; (vi) không có error/loading state; (vii) thiếu bảo vệ quyền API; (viii) khó test cancellation; (ix) không phân biệt refresh với đổi ID. Thay bằng route-param + auth combineLatest, `switchMap`, private state + readonly Signal, command refresh, guard và HttpTestingController.

## 19. Ghi nhớ

**Kết hợp UI, Router và auth hiệu quả bắt đầu từ việc xác định ai là nguồn sự thật:**

- **UI event** biểu diễn ý định: điều hướng, đổi tab hoặc refresh. Handler yêu cầu Router/command stream, không tùy ý sửa dữ liệu server.
- **Router** quyết định navigation có thành công; `ActivatedRoute.paramMap`/`queryParamMap` cung cấp state URL thực tế; `Router.events` cho biết vòng đời điều hướng.
- **Auth state** phải phân biệt `checking`, `anonymous`, `authenticated`. Guard đợi kết quả đã xác định và trả `UrlTree` khi cần redirect, nhưng API server vẫn quyết định quyền.
- **Request identity** phải gồm những dependency thực sự ảnh hưởng dữ liệu: course ID và session/tenant/user, không tự động bao gồm mọi query param chỉ điều khiển UI.
- **RxJS** dùng `combineLatest`/`distinctUntilChanged`/`switchMap` để phối hợp state và hủy GET cũ. **Signals** giúp template đọc state hiện tại; `Subject` hoặc NgRx action thể hiện refresh command.
- **Lifecycle** gắn với owner: `takeUntilDestroyed` cuối pipeline dọn subscription và HTTP; root caches cần reset khi logout/chuyển phiên.
- **Kiểm thử** phải chứng minh cả navigation, auth gating, số GET và hủy request; một unit test mapping key không thay được `HttpTestingController`.

Một luồng được thiết kế tốt không phụ thuộc vào việc click nào chạy trước microtask nào. Nó giữ đúng **bản ghi đang được Router chấp nhận**, chỉ tải khi **phiên được xác thực**, không giữ dữ liệu cũ khi identity thay đổi, và vẫn cho người dùng làm mới **cùng bản ghi** một cách có chủ đích.

## Tài liệu tham khảo

- [Angular — Routing guide](https://angular.dev/guide/routing): cấu hình Router, route parameters, query parameters, navigation.
- [Angular — Read route state](https://angular.dev/guide/routing/read-route-state): `ActivatedRoute`, `paramMap`, `queryParamMap` và snapshot.
- [Angular — Router lifecycle and events](https://angular.dev/guide/routing/lifecycle-and-events): `NavigationStart`, `NavigationEnd`, `NavigationCancel` và các event.
- [Angular — Route guards](https://angular.dev/guide/routing/route-guards): `CanActivateFn`, `CanMatchFn`, redirect `UrlTree` và lưu ý bảo mật.
- [Angular — Router API](https://angular.dev/api/router/Router): `navigate`, `navigateByUrl` và events.
- [Angular — ActivatedRoute](https://angular.dev/api/router/ActivatedRoute): route node, params, query params và snapshots.
- [Angular — RouterTestingHarness](https://angular.dev/api/router/testing/RouterTestingHarness): navigation trong integration test.
- [Angular — Testing routing and navigation](https://angular.dev/guide/routing/testing): `provideRouter`, test route và guard.
- [Angular — Signals](https://angular.dev/guide/signals): Signal/computed/effect và dependency tracking.
- [Angular — RxJS interop](https://angular.dev/ecosystem/rxjs-interop): `toSignal`, `toObservable`, `takeUntilDestroyed`.
- [Angular — HTTP requests](https://angular.dev/guide/http/making-requests): HttpClient cold Observable và unsubscribe.
- [Angular — HTTP testing](https://angular.dev/guide/http/testing): `HttpTestingController`, `expectOne`, `flush` và `cancelled`.
- [Angular — SSR](https://angular.dev/guide/ssr): phân biệt server/browser và ngữ cảnh render.
- [RxJS — combineLatest](https://rxjs.dev/api/index/function/combineLatest): kết hợp các state streams.
- [RxJS — switchMap](https://rxjs.dev/api/operators/switchMap): hủy Observable inner khi identity mới đến.
- [RxJS — distinctUntilChanged](https://rxjs.dev/api/operators/distinctUntilChanged): tránh load trùng khi dependency không đổi.
- [RxJS — Marble testing](https://rxjs.dev/guide/testing/marble-testing): thời gian ảo và test luồng reactive.
- [NgRx — Store](https://ngrx.io/guide/store): actions, reducers, selectors và state dùng chung.
- [NgRx — Effects](https://ngrx.io/guide/effects): điều phối HTTP theo action.
- [NgRx — Router Store](https://ngrx.io/guide/router-store): đồng bộ Router state với NgRx khi feature cần.







