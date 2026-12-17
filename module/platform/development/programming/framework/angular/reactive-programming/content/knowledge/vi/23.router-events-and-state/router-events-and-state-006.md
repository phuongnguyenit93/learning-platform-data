# Phân biệt resolver, guard và tải dữ liệu trong component

Một người dùng nhấn vào liên kết **/orders/42**. Ứng dụng Angular cần kiểm tra họ đã đăng nhập chưa, xác định có được vào màn hình đơn hàng không, lấy dữ liệu đơn hàng và hiển thị những phần có thể tải chậm như lịch sử giao hàng. Tất cả đều liên quan tới Router và HTTP, nhưng **không nên giải quyết bằng cùng một công cụ**.

- **Guard** trả lời: *Có cho phép điều hướng này, chuyển sang route khác hay không?*
- **Resolver** trả lời: *Dữ liệu tối thiểu nào phải sẵn sàng trước khi route được kích hoạt?*
- **Tải dữ liệu trong component** trả lời: *Sau khi màn hình đã hiện, dữ liệu nào có thể tải, làm mới và báo lỗi một cách phản ứng theo tham số?*

Chọn sai ranh giới có thể làm điều hướng bị treo khi network chậm, gọi HTTP trùng, làm lộ trạng thái loading sai, hủy request không đúng lúc hoặc giữ một guard như lớp bảo mật duy nhất. Bài học tập trung vào **phân biệt resolver, guard và tải dữ liệu trong component**, không chỉ ghi nhớ tên API.

Bài thuộc chương **Router và sự kiện** trong **ANGULAR_REACTIVE_PROGRAMMING**, module tổ chức trạng thái và luồng sự kiện Angular với **Signals, RxJS và NgRx**. Các ví dụ kết hợp tham số URL, Observable HTTP, state đồng bộ/bất đồng bộ, hủy yêu cầu cũ và kiểm thử chuyển đổi trạng thái.

## 1. Mục tiêu học tập và bản đồ ra quyết định

Sau bài học, bạn có thể:

1. Phân biệt mục đích, đầu vào, đầu ra, thời điểm chạy và ảnh hưởng UX của **CanActivateFn**, **CanMatchFn**, **CanDeactivateFn**, **ResolveFn** và **component HTTP**.
2. Giải thích vì sao **guard không phải cơ chế phân quyền server**, và vì sao **resolver làm navigation chờ**.
3. Viết route có cả guard và resolver, rồi đọc dữ liệu resolve bằng **ActivatedRoute.data** hoặc Signal.
4. Tải dữ liệu sau khi vào route bằng **paramMap/queryParamMap**, **switchMap**, **toSignal** và state có kiểu **idle/loading/success/empty/error**.
5. Tránh request trùng giữa resolver và component, tránh stale response khi đi từ **/products/1** sang **/products/2** trên cùng component instance.
6. Theo dõi **Router.events** để phân biệt navigation đang diễn ra với HTTP loading của component.
7. Chọn một chiến lược cho **404, 401/403, lỗi mạng, timeout, redirect**, và kiểm thử bằng **RouterTestingHarness** cùng **HttpTestingController**.
8. Cân nhắc **route resources**, **NgRx Effects** hoặc feature store khi yêu cầu tải dữ liệu rộng hơn một GET đơn giản.

### Ba câu hỏi trước khi viết code

| Câu hỏi | Câu trả lời | Công cụ ưu tiên |
| --- | --- | --- |
| *Có được vào route / rời route không?* | true, false hoặc redirect | **Guard** |
| *Thiếu dữ liệu này thì route không nên xuất hiện?* | Một DTO tối thiểu hoặc redirect/error | **Resolver** |
| *Route có thể xuất hiện trước và báo loading bên trong?* | State phản ứng theo param/query và HTTP | **Component**, service, Resource hoặc RxJS |

**Không có quy tắc “mọi HTTP phải nằm trong resolver” hay “mọi quyền truy cập phải đi qua component”.** Chọn theo **hợp đồng UX, vòng đời và quyền sở hữu dữ liệu**.

## 2. Thời điểm hoạt động trong một lần điều hướng

Một sơ đồ đơn giản cho navigation từ **/orders** sang **/orders/42**:

~~~text
Người dùng click /orders/42
          |
          v
Router: nhận và nhận diện URL
          |
          v
Guard: có được vào/ra route không?
          |--- false ------> NavigationCancel
          |--- UrlTree ----> điều hướng tới route đích khác
          |
          v
Resolver: lấy dữ liệu bắt buộc trước activation
          |--- Promise/Observable pending ---> navigation vẫn chờ
          |--- lỗi không xử lý -----------> NavigationError
          |
          v
Router kích hoạt route / component
          |
          +-- Component đọc resolved route.data
          |
          +-- Component tự tải dữ liệu bổ sung nếu cần
                         |
                         +-- loading / success / empty / error
~~~

**Guard và resolver nằm trên đường điều hướng tới route**, nên tác vụ chậm ở đây thường làm người dùng chờ trước khi nhìn thấy component đích. **Component loading** cho phép component xuất hiện trước, sau đó hiển thị skeleton, retry, lỗi riêng phần hoặc nội dung từng bước.

Sơ đồ là mô hình khái niệm, không phải danh sách đầy đủ mọi event hoặc một cam kết thứ tự tuyệt đối giữa các route lồng nhau. Router còn có bước lazy loading, route recognition, nhiều guards, child resolvers và chính sách tái sử dụng route.

### Bảng so sánh trọng tâm

| Tiêu chí | Guard | Resolver | HTTP trong component |
| --- | --- | --- | --- |
| Mục tiêu | Quyết định navigation | Cung cấp dữ liệu *trước activation* | Cung cấp dữ liệu *sau khi view có thể xuất hiện* |
| API thường gặp | CanActivateFn, CanMatchFn, CanDeactivateFn | ResolveFn<T> | HttpClient, toSignal, resource, RxJS |
| Đầu vào | Route/snapshot, state, session, chính sách | ActivatedRouteSnapshot, RouterStateSnapshot | ActivatedRoute.paramMap/queryParamMap, input Signals |
| Đầu ra | boolean / UrlTree / RedirectCommand, có thể async | Dữ liệu T hoặc kết quả điều hướng phù hợp, có thể async | Observable/Signal của request state |
| Chặn navigation? | Có, tới khi quyết định | Có, tới khi dữ liệu cần thiết được giải quyết | Không chặn vì HTTP của view |
| Xử lý lỗi | Từ chối/redirect hoặc lỗi navigation | Redirect, fallback hoặc NavigationError | Lỗi trong panel, nút retry |
| Khi param đổi trên cùng route | Theo runGuardsAndResolvers | Theo runGuardsAndResolvers | Theo nguồn route param/query mà component subscribe |
| Cleanup | Router quản lý navigation guard đang chờ; không tự tạo subscription lâu dài | Router quản lý navigation resolver đang chờ; không tự subscribe thủ công | takeUntilDestroyed, AsyncPipe, toSignal, switchMap, Resource |
| Lưu dữ liệu | Không nên là nơi chứa response của page | route.data cho lần navigation đã resolve | Local/feature store/cache theo nhu cầu |

### Phân biệt hai loại loading

- **Navigation loading**: router chưa hoàn thành điều hướng (ví dụ đang chờ guard/resolver).
- **Data loading trong component**: route đã được kích hoạt; một GET do component/feature service điều phối chưa có kết quả.

Chúng có thể trùng nhau trong các kiến trúc khác nhau, nhưng không có nghĩa một biến **loading** duy nhất nên quản lý cả hai.

## 3. Guard: kiểm soát đường đi, không phải nơi tải cả màn hình

Angular có các dạng guard khác nhau:

| Guard | Câu hỏi chính | Tình huống |
| --- | --- | --- |
| **CanActivateFn** | Có thể kích hoạt route này? | Yêu cầu đăng nhập hoặc điều kiện hợp lệ |
| **CanActivateChildFn** | Có thể kích hoạt route con trong khu vực này? | Bảo vệ một nhóm route con |
| **CanMatchFn** | Route definition này có phù hợp lúc matching? | Feature flag, chọn phiên bản màn hình |
| **CanDeactivateFn** | Có thể rời component hiện tại? | Form chưa lưu cần xác nhận |

Guard có thể trả **true**, **false**, **UrlTree**, **RedirectCommand** hoặc **Promise/Observable** cho các kết quả hợp lệ đó. Với Observable, Router dùng kết quả phát phù hợp để quyết định navigation rồi dừng quan sát.

**Ngoại lệ quan trọng:** **CanMatchFn** trả **false** khiến Router thử các route definition khác có thể khớp, thay vì đồng nghĩa từ chối toàn bộ URL. Vì thế, cùng một path có thể chọn màn hình beta hoặc màn hình mặc định.

### 3.1. CanActivateFn cho đăng nhập: trả UrlTree thay vì tự navigate

~~~typescript
// auth.guard.ts
import { inject } from '@angular/core';
import {
  CanActivateFn,
  Router,
} from '@angular/router';
import { SessionStore } from './session.store';

export const authGuard: CanActivateFn = (_route, state) => {
  const session = inject(SessionStore);
  const router = inject(Router);

  if (session.isAuthenticated()) {
    return true;
  }

  return router.createUrlTree(['/login'], {
    queryParams: {
      returnUrl: state.url,
    },
  });
};
~~~

**SessionStore** là service ứng dụng được cung cấp qua DI; ví dụ giả định **isAuthenticated()** đọc Signal boolean hoặc method trả boolean đồng bộ.

Không nên làm:

~~~typescript
// Khó điều phối, không được khuyến nghị cho redirect:
router.navigate(['/login']);
return false;
~~~

Hãy **trả UrlTree/RedirectCommand** để Router xử lý một quyết định navigation nhất quán. Khi authentication phải kiểm tra bất đồng bộ, guard có thể trả Promise/Observable kết quả, nhưng **không biến guard thành nơi lấy toàn bộ dữ liệu danh sách sản phẩm**.

**Bảo mật bắt buộc:** Client-side guard chỉ điều khiển trải nghiệm điều hướng. Người dùng có thể sửa JavaScript phía trình duyệt. **Server phải kiểm tra xác thực và phân quyền cho từng API**; không bao giờ xem việc guard cho qua là bằng chứng user có quyền đọc/ghi dữ liệu.

### 3.2. CanMatchFn cho feature flag

~~~typescript
import { inject } from '@angular/core';
import { CanMatchFn } from '@angular/router';
import { FeatureFlags } from './feature-flags.service';

export const newDashboardEnabled: CanMatchFn = () =>
  inject(FeatureFlags).isEnabled('dashboard-v2');
~~~

~~~typescript
import type { Routes } from '@angular/router';
import { newDashboardEnabled } from './new-dashboard.guard';
import { NewDashboardComponent } from './new-dashboard.component';
import { LegacyDashboardComponent } from './legacy-dashboard.component';

export const dashboardRoutes: Routes = [
  {
    path: 'dashboard',
    component: NewDashboardComponent,
    canMatch: [newDashboardEnabled],
  },
  {
    path: 'dashboard',
    component: LegacyDashboardComponent,
  },
];
~~~

Nếu flag false, Router có thể dùng route định nghĩa sau với cùng path. Đây là **điều kiện chọn route**, không phải cơ chế kiểm tra quyền API trên server.

### 3.3. CanDeactivateFn cho bản nháp chưa lưu

~~~typescript
// unsaved.guard.ts
import { CanDeactivateFn } from '@angular/router';

export interface CanLeaveEditor {
  hasUnsavedChanges(): boolean;
}

export const unsavedGuard: CanDeactivateFn<CanLeaveEditor> = (
  component,
) => {
  if (!component.hasUnsavedChanges()) return true;

  // Minh họa cho ứng dụng chạy trong browser.
  return window.confirm(
    'Có thay đổi chưa lưu. Bạn có muốn rời trang?',
  );
};
~~~

~~~typescript
{
  path: 'orders/:id/edit',
  component: OrderEditorComponent,
  canDeactivate: [unsavedGuard],
}
~~~

Trong ứng dụng có SSR, accessibility phức tạp hoặc dialog thiết kế riêng, thay **window.confirm** bằng một service điều phối dialog trả **Promise<boolean>** hoặc **Observable<boolean>**. Guard không nên tự ghi data để “cứu” form, trừ khi chính sách nghiệp vụ quy định rõ lệnh lưu nào cần chạy.

**CanDeactivate trả false** giữ người dùng ở route hiện tại; nó không có nghĩa dữ liệu đã được lưu. Nếu muốn cho người dùng rời sau khi save thành công, cần một luồng save rõ rồi trả kết quả tương ứng.

## 4. Resolver: tải dữ liệu bắt buộc trước khi kích hoạt route

**ResolveFn<T>** có thể trả giá trị đồng bộ, Promise hoặc Observable, và kết quả được gắn vào **ActivatedRoute.data** theo key cấu hình **resolve**.

Ví dụ trang chi tiết đơn hàng **không có ý nghĩa nếu không có đơn hàng**. Người dùng chỉ được nhìn thấy trang khi DTO đơn hàng cơ bản đã có, còn lịch sử giao hàng có thể tải sau.

~~~typescript
// order.model.ts
export type Order = {
  id: string;
  customerName: string;
  total: number;
};
~~~

~~~typescript
// order.resolver.ts
import { inject } from '@angular/core';
import {
  RedirectCommand,
  ResolveFn,
  Router,
} from '@angular/router';
import {
  catchError,
  of,
} from 'rxjs';
import { HttpClient, HttpErrorResponse } from '@angular/common/http';
import type { Order } from './order.model';

export const orderResolver: ResolveFn<Order | RedirectCommand> = (
  route,
) => {
  const http = inject(HttpClient);
  const router = inject(Router);
  const id = route.paramMap.get('id');

  if (!id) {
    return new RedirectCommand(router.parseUrl('/orders'));
  }

  return http.get<Order>(
    '/api/orders/' + encodeURIComponent(id),
  ).pipe(
    catchError((error: unknown) => {
      // 404: đơn hàng không tồn tại hoặc không được tiết lộ.
      if (
        error instanceof HttpErrorResponse &&
        error.status === 404
      ) {
        return of(
          new RedirectCommand(router.parseUrl('/orders/not-found')),
        );
      }

      // Các lỗi còn lại được đưa sang xử lý lỗi navigation chung.
      throw error;
    }),
  );
};
~~~

Ở đây **HttpClient.get<Order>** trả Observable phát DTO rồi hoàn tất. Resolver trả **RedirectCommand** khi ID không có hoặc API báo 404; trường hợp 500/network error được cho phép đi theo cơ chế **NavigationError**. Trong thực tế, phải định nghĩa chính sách riêng cho **401/403** theo phân quyền và dữ liệu có được phép tiết lộ hay không.

**Không nên dùng resolver để tải một danh sách hàng nghìn record tùy chọn** nếu màn hình có thể hiện ngay rồi cho người dùng thấy skeleton. Mỗi resolver bắt buộc khiến navigation chờ lâu hơn.

### 4.1. Đưa guard và resolver vào cùng route

~~~typescript
// app.routes.ts
import type { Routes } from '@angular/router';
import { authGuard } from './auth.guard';
import { orderResolver } from './order.resolver';
import { OrderDetailComponent } from './order-detail.component';

export const routes: Routes = [
  {
    path: 'orders/:id',
    component: OrderDetailComponent,
    canActivate: [authGuard],
    resolve: {
      order: orderResolver,
    },
  },
];
~~~

**Lưu ý:** cấu hình này chỉ thể hiện một route; ứng dụng thật cần route **/login**, **/orders** và **/orders/not-found** tương ứng. Guard quyết định có được điều hướng; resolver sau đó chuẩn bị DTO order. Component không cần gọi GET order thêm lần nữa nếu chỉ cần chính DTO đã resolved.

### 4.2. Đọc resolved data bằng ActivatedRoute và Signals

~~~typescript
// order-detail.component.ts
import { Component, computed, inject } from '@angular/core';
import { ActivatedRoute } from '@angular/router';
import { toSignal } from '@angular/core/rxjs-interop';
import { map } from 'rxjs';
import type { Order } from './order.model';

@Component({
  standalone: true,
  selector: 'app-order-detail',
  templateUrl: './order-detail.html',
})
export class OrderDetailComponent {
  private readonly route = inject(ActivatedRoute);

  readonly order = toSignal(
    this.route.data.pipe(
      map((data) => data['order'] as Order),
    ),
  );

  readonly heading = computed(() => {
    const order = this.order();
    return order
      ? 'Đơn hàng ' + order.id
      : 'Đang nhận dữ liệu định tuyến...';
  });
}
~~~

~~~html
<h1>{{ heading() }}</h1>

@if (order(); as item) {
  <p>Khách hàng: {{ item.customerName }}</p>
  <p>Tổng tiền: {{ item.total }}</p>
}
~~~

**route.data** là Observable của dữ liệu route đã được resolved, gồm dữ liệu tĩnh/resolve phù hợp. **toSignal** quản lý subscription theo injection context của component. Khi route param thay đổi và resolver chạy lại trên một component được tái sử dụng, **route.data** có thể phát DTO mới; tránh chỉ đọc **route.snapshot.data** một lần trong constructor nếu cần phản ứng với những navigation tiếp theo.

### 4.3. Vì sao resolver không thay thế mọi loading state?

Sau khi resolver hoàn thành, component có thể hiển thị DTO bắt buộc ngay. Nhưng:

- Navigation đã phải **chờ** network trong thời gian resolver chạy.
- Những widget phụ vẫn có thể tải dữ liệu riêng sau activation.
- Khi người dùng bấm **Refresh** trong cùng component, resolver không tự chạy lại theo ý định đó, trừ khi kích hoạt navigation/rerun theo chính sách.
- Resolver không mặc định là **cache đa key** hay state lưu sống qua nhiều route.

Vì vậy, một thiết kế thường là: **resolver cho dữ liệu định danh quan trọng**, **component/service cho dữ liệu thay đổi thường xuyên**.


## 5. Tải dữ liệu trong component: route xuất hiện trước, HTTP diễn ra sau

Trang danh sách khóa học **/courses?keyword=angular&page=1** có thể hiện ngay ô tìm kiếm, nút lọc và skeleton. Kết quả API được tải bất đồng bộ. **Không có lý do buộc toàn bộ navigation phải chờ danh sách** nếu sản phẩm chấp nhận trải nghiệm progressive loading.

Ta kết hợp **ActivatedRoute.queryParamMap**, **HttpClient**, **switchMap**, **toSignal** và union state. Khi keyword/page thay đổi, request cũ được unsubscribe; khi component destroy, subscription do toSignal tạo được dọn theo owner.

### 5.1. Mô hình trạng thái không mâu thuẫn

~~~typescript
// course-search.types.ts
export type Course = {
  id: string;
  title: string;
};

export type CourseQuery = {
  keyword: string;
  page: number;
};

export type CourseSearchState =
  | { status: 'idle' }
  | { status: 'loading'; query: CourseQuery }
  | {
      status: 'success';
      query: CourseQuery;
      items: readonly Course[];
    }
  | {
      status: 'error';
      query: CourseQuery;
      message: string;
    };
~~~

**Success có items = []** có nghĩa đã tải thành công nhưng rỗng. **Idle** là chưa có một truy vấn hợp lệ; **loading/error** gắn với chính **query** gây ra chúng. Không dùng một **loading** chung không biết thuộc URL nào.

### 5.2. Component đọc query params và hủy HTTP cũ

~~~typescript
// course-search.component.ts
import {
  ChangeDetectionStrategy,
  Component,
  inject,
} from '@angular/core';
import { HttpClient } from '@angular/common/http';
import {
  ActivatedRoute,
  Router,
} from '@angular/router';
import { toSignal } from '@angular/core/rxjs-interop';
import {
  catchError,
  distinctUntilChanged,
  map,
  of,
  startWith,
  switchMap,
} from 'rxjs';

import type {
  Course,
  CourseQuery,
  CourseSearchState,
} from './course-search.types';

function parseCourseQuery(
  keyword: string | null,
  rawPage: string | null,
): CourseQuery {
  const number = Number(rawPage ?? 1);

  return {
    keyword: (keyword ?? '').trim(),
    page: Number.isInteger(number) && number >= 1
      ? number
      : 1,
  };
}

@Component({
  standalone: true,
  selector: 'app-course-search',
  changeDetection: ChangeDetectionStrategy.OnPush,
  templateUrl: './course-search.html',
})
export class CourseSearchComponent {
  private readonly route = inject(ActivatedRoute);
  private readonly router = inject(Router);
  private readonly http = inject(HttpClient);

  readonly view = toSignal(
    this.route.queryParamMap.pipe(
      map((params) =>
        parseCourseQuery(
          params.get('keyword'),
          params.get('page'),
        ),
      ),
      distinctUntilChanged(
        (before, after) =>
          before.keyword === after.keyword &&
          before.page === after.page,
      ),
      switchMap((query) => {
        if (query.keyword.length === 0) {
          return of<CourseSearchState>({ status: 'idle' });
        }

        return this.http.get<readonly Course[]>('/api/courses', {
          params: {
            keyword: query.keyword,
            page: String(query.page),
          },
        }).pipe(
          map((items): CourseSearchState => ({
            status: 'success',
            query,
            items,
          })),
          catchError(() =>
            of<CourseSearchState>({
              status: 'error',
              query,
              message: 'Không thể tải danh sách khóa học.',
            }),
          ),
          startWith({
            status: 'loading',
            query,
          } as CourseSearchState),
        );
      }),
    ),
    { initialValue: { status: 'idle' } as CourseSearchState },
  );

  changeKeyword(keyword: string): void {
    void this.router.navigate([], {
      relativeTo: this.route,
      queryParams: {
        keyword: keyword.trim() || null,
        page: 1,
      },
      queryParamsHandling: 'merge',
    });
  }
}
~~~

Ở đây **Router URL là nguồn sự thật** cho truy vấn đã commit: khi người dùng đổi keyword, component gọi **navigate** với query params; từ thay đổi đó, **route.queryParamMap** phát giá trị mới và dẫn tới HTTP. Không có một Signal thứ hai độc lập cần được đồng bộ hai chiều với URL.

**switchMap** hủy inner HTTP cũ khi query mới được phát. **catchError nằm trong inner HTTP** nên lỗi một lần tải không kết thúc vĩnh viễn stream queryParamMap. **distinctUntilChanged** tránh request thừa nếu URL được viết khác nhưng keyword/page đã chuẩn hóa không đổi.

### 5.3. Template hiển thị từng trạng thái

~~~html
<label for="course-keyword">Tìm khóa học</label>
<input
  id="course-keyword"
  #keywordInput
  type="search"
  (change)="changeKeyword(keywordInput.value)"
/>

@let current = view();

@switch (current.status) {
  @case ('idle') {
    <p>Nhập từ khóa và xác nhận để tìm kiếm.</p>
  }
  @case ('loading') {
    <p role="status">
      Đang tìm "{{ current.query.keyword }}"...
    </p>
  }
  @case ('error') {
    <p role="alert">
      {{ current.message }}
    </p>
  }
  @case ('success') {
    @if (current.items.length === 0) {
      <p>Không tìm thấy khóa học phù hợp.</p>
    } @else {
      <ul>
        @for (course of current.items; track course.id) {
          <li>{{ course.title }}</li>
        }
      </ul>
    }
  }
}
~~~

Với ví dụ này, người dùng mở route **/courses** không keyword vẫn thấy giao diện và state idle. Đổi URL thành **?keyword=signals** khiến view thành loading rồi success/empty/error. **Không có Resolver** trong đường đi, nên trang vẫn hiển thị trong lúc GET pending.

Nếu muốn input phản ánh lại keyword của URL sau khi người dùng nhấn Back/Forward, nên dẫn xuất giá trị input từ **queryParamMap** (ví dụ một Signal query riêng dùng chung Observable đã được share) hoặc form state đồng bộ có guard. Đoạn template tập trung vào request state, chưa giải quyết toàn bộ UX đồng bộ input.

### 5.4. Param path đổi trên cùng component instance

Ví dụ route **/products/:id** dùng một component và người dùng đi từ **/products/1** sang **/products/2**. Router có thể **tái sử dụng component instance** khi route configuration không đổi. Nếu chỉ gọi GET một lần ở **ngOnInit** dựa vào **snapshot.paramMap**, component có thể tiếp tục hiển thị P-1.

Không nên:

~~~typescript
ngOnInit(): void {
  const id = this.route.snapshot.paramMap.get('id');

  if (id) {
    this.http.get<Product>('/api/products/' + id)
      .subscribe((product) => this.product.set(product));
  }
}
~~~

Mẫu này còn thiếu teardown, error state và quyền áp dụng kết quả hiện hành. Khi cần phản ứng với param thay đổi, dùng:

~~~typescript
readonly productView = toSignal(
  this.route.paramMap.pipe(
    map((params) => params.get('id')),
    distinctUntilChanged(),
    switchMap((id) => {
      if (!id) {
        return of<ProductState>({ status: 'idle' });
      }

      return this.http.get<Product>(
        '/api/products/' + encodeURIComponent(id),
      ).pipe(
        map((data): ProductState => ({
          status: 'success',
          id,
          data,
        })),
        catchError(() =>
          of<ProductState>({
            status: 'error',
            id,
            message: 'Không tải được sản phẩm.',
          }),
        ),
        startWith({
          status: 'loading',
          id,
        } as ProductState),
      );
    }),
  ),
  { initialValue: { status: 'idle' } as ProductState },
);
~~~

Đoạn code thuộc một component có **this.route** và **this.http** đã được inject; **Product** và **ProductState** là các kiểu tương tự **Course/CourseSearchState**. Mục đích là thể hiện **lifecycle paramMap → request → view state**, không phụ thuộc vào việc component có bị tạo mới khi URL thay đổi hay không.

### 5.5. Khi HTTP là công việc dài hoặc liên tục

Với polling, WebSocket, infinite scroll hoặc nhiều nguồn dữ liệu phối hợp, một **route param Observable + switchMap** có thể điều phối vòng đời theo ID, nhưng không nên nhồi mọi luồng vào một component dài. Có thể tách sang **feature service** nhận ID và trả Observable<ViewState>, hoặc dùng NgRx/Signal store nếu nhiều widget cùng chia sẻ.

**Vòng đời view** và **vòng đời dữ liệu** là hai thứ khác nhau: cache dùng chung có thể sống lâu hơn component, nhưng **selection/local loading UI** vẫn phải gắn đúng route hiện hành.

## 6. Ví dụ kết hợp: guard + resolver + component loading cho cùng một route

Giả sử trang **/orders/42** cần:

1. **Đăng nhập** trước khi vào trang.
2. **Order summary** bắt buộc để xác định trang có hợp lệ.
3. **Shipping history** được phép tải sau khi trang đã hiện.
4. **Draft note** chỉ là trạng thái UI cục bộ.

Phân công:

| Công việc | Nơi thực hiện | Lý do |
| --- | --- | --- |
| Kiểm tra session/redirect login | **CanActivate guard** | Cần quyết định navigation |
| Lấy order summary theo :id | **Resolver** | Không hiện trang nếu order không tồn tại |
| Lấy shipping events | **Component/service HTTP** | Phần phụ có thể dùng skeleton và retry |
| Note form chưa lưu | **Local FormControl/Signal** | State draft chỉ thuộc editor hiện tại |
| Ngăn rời trang khi note chưa lưu | **CanDeactivate guard** | Quyết định rời route dựa trên draft |
| Giữ order cache giữa nhiều màn hình | **Feature data service/cache** nếu cần | Resolver/component không tự là cache toàn ứng dụng |

### 6.1. Routes và component boundary

~~~typescript
import type { Routes } from '@angular/router';
import { authGuard } from './auth.guard';
import { orderResolver } from './order.resolver';
import { unsavedGuard } from './unsaved.guard';
import { OrderDetailComponent } from './order-detail.component';

export const orderRoutes: Routes = [
  {
    path: 'orders/:id',
    component: OrderDetailComponent,
    canActivate: [authGuard],
    canDeactivate: [unsavedGuard],
    resolve: {
      order: orderResolver,
    },
    runGuardsAndResolvers: 'paramsChange',
  },
];
~~~

**CanDeactivate** trong ví dụ chỉ phù hợp nếu **OrderDetailComponent** triển khai method **hasUnsavedChanges()**; nếu component chỉ đọc, bỏ guard này. Các chức năng chưa có trong code mẫu không được coi là đã được triển khai. Đây là cấu hình để minh họa trách nhiệm từng phần.

### 6.2. Phần dữ liệu bổ sung tải sau activation

~~~typescript
// shipping-history.component.ts
import {
  ChangeDetectionStrategy,
  Component,
  inject,
} from '@angular/core';
import { ActivatedRoute } from '@angular/router';
import { HttpClient } from '@angular/common/http';
import { toSignal } from '@angular/core/rxjs-interop';
import {
  catchError,
  distinctUntilChanged,
  map,
  of,
  startWith,
  switchMap,
} from 'rxjs';

type ShipmentEvent = {
  id: string;
  description: string;
};

type ShipmentState =
  | { status: 'idle' }
  | { status: 'loading'; orderId: string }
  | { status: 'success'; orderId: string; items: readonly ShipmentEvent[] }
  | { status: 'error'; orderId: string; message: string };

@Component({
  standalone: true,
  selector: 'app-shipping-history',
  changeDetection: ChangeDetectionStrategy.OnPush,
  templateUrl: './shipping-history.html',
})
export class ShippingHistoryComponent {
  private readonly route = inject(ActivatedRoute);
  private readonly http = inject(HttpClient);

  readonly view = toSignal(
    this.route.paramMap.pipe(
      map((params) => params.get('id')),
      distinctUntilChanged(),
      switchMap((id) => {
        if (!id) return of<ShipmentState>({ status: 'idle' });

        return this.http.get<readonly ShipmentEvent[]>(
          '/api/orders/' + encodeURIComponent(id) + '/shipping-events',
        ).pipe(
          map((items): ShipmentState => ({
            status: 'success',
            orderId: id,
            items,
          })),
          catchError(() =>
            of<ShipmentState>({
              status: 'error',
              orderId: id,
              message: 'Chưa tải được lịch sử giao hàng.',
            }),
          ),
          startWith({
            status: 'loading',
            orderId: id,
          } as ShipmentState),
        );
      }),
    ),
    { initialValue: { status: 'idle' } as ShipmentState },
  );
}
~~~

~~~html
@let current = view();

@switch (current.status) {
  @case ('idle') {
    <p>Chưa chọn đơn hàng.</p>
  }
  @case ('loading') {
    <p role="status">Đang tải lịch sử giao hàng...</p>
  }
  @case ('error') {
    <p role="alert">{{ current.message }}</p>
  }
  @case ('success') {
    @if (current.items.length === 0) {
      <p>Đơn hàng chưa có sự kiện giao hàng.</p>
    } @else {
      <ol>
        @for (event of current.items; track event.id) {
          <li>{{ event.description }}</li>
        }
      </ol>
    }
  }
}
~~~

Trong ứng dụng có route child **shipping-history** riêng, inject **ActivatedRoute** phải hướng tới route thực sự chứa tham số **:id**; nếu ID nằm ở route cha, đọc **route.parent?.paramMap** hoặc truyền **orderId** từ component cha qua input. Code trên giả định widget nằm trong context của route có **:id**.

**Không dùng resolver cho lịch sử giao hàng** nếu lịch sử chậm nhưng trang order summary vẫn có ích. Khi shipping API lỗi, người dùng vẫn xem được order và chỉ phần shipping hiện lỗi.

### 6.3. Dòng thời gian trải nghiệm

~~~text
Người dùng nhấn /orders/42
  Guard session: 2 ms (giả định)
  Resolver order: 350 ms
  Router kích hoạt OrderDetailComponent, order đã có
  ShippingHistory HTTP: 800 ms sau khi widget bắt đầu

Sau khoảng 350 ms + chi phí router:
  người dùng thấy order summary và skeleton shipping

Khi shipping trả về:
  skeleton biến mất; chỉ widget shipping cập nhật
~~~

Các con số **2/350/800 ms** là **giả định minh họa**, không phải SLA của Angular. Một resolver 800 ms cộng thêm có thể kéo dài thời gian trước activation; tải shipping trong component giúp trang chính hiện sớm hơn, dù hoàn tất toàn bộ dữ liệu có thể mất thời gian tương tự.

## 7. Cách Router chạy lại guard và resolver khi URL thay đổi

Một lỗi thường gặp: trang dùng **?page=2**, nhưng resolver chỉ chạy khi route path params thay đổi. Developer tưởng resolver sẽ tải lại mỗi khi query parameter đổi, rồi nhìn thấy dữ liệu cũ.

Angular có **Route.runGuardsAndResolvers** để quyết định khi nào guard/resolver chạy lại trên một route vẫn được coi là cùng route.

| Chính sách | Tình huống kích hoạt thường gặp |
| --- | --- |
| **'paramsChange'** (mặc định) | Path hoặc path params thay đổi; không bao gồm query params |
| **'pathParamsChange'** | Path params thay đổi; không so matrix/query params |
| **'pathParamsOrQueryParamsChange'** | Path params hoặc query params thay đổi; không so matrix params |
| **'paramsOrQueryParamsChange'** | Path, matrix params hoặc query params thay đổi |
| **'always'** | Chạy khi có navigation phù hợp với route đang xét |
| **Hàm predicate** | Tự quyết định theo from/to ActivatedRouteSnapshot |

Ví dụ resolver thực sự phụ thuộc **?currency=VND**:

~~~typescript
import type { Routes } from '@angular/router';

export const routes: Routes = [
  {
    path: 'products/:id',
    component: ProductDetailComponent,
    resolve: {
      product: productResolver,
    },
    runGuardsAndResolvers: 'paramsOrQueryParamsChange',
  },
];
~~~

Khi query param thay đổi, Router xem xét chạy lại resolver theo policy này. **Không nên đặt 'always' chỉ để khắc phục một component không subscribe queryParamMap**, vì điều đó có thể làm navigation chờ lại những resolver nặng không cần thiết.

### Resolver phụ thuộc dữ liệu nào thì mới cần rerun?

- Dữ liệu order summary chỉ theo **:id** → mặc định **paramsChange** thường đủ.
- Dữ liệu giá theo **:id và currency từ query** → chọn policy có query params.
- Lịch sử shipping được refresh bởi nút bấm mà URL không đổi → tải trong component/service và gọi refresh command, không ép một navigation giả.
- Cần chính sách tinh vi → dùng predicate đọc from/to params; bảo đảm không vô tình bỏ qua thay đổi cần thiết.

**Đổi queryParamMap trong component** và **rerun resolver do Router** là hai hệ thống kích hoạt khác nhau. Nếu cùng một thông số điều khiển cả hai, hãy xác định ranh giới để tránh hai GET trùng.

### Parent-child resolvers và độ trễ

Với route lồng nhau, resolver của **route cha** có thể cung cấp dữ liệu cho resolver con. Angular xử lý theo tầng cha → con khi có dependency, nên nếu mỗi tầng đều chờ HTTP chậm, navigation chịu **network waterfall**.

Ví dụ giả định:

~~~text
Parent resolver: 200 ms
Child resolver: 300 ms
Grandchild resolver: 200 ms
--------------------------
Navigation có thể chờ khoảng 700 ms (chưa tính overhead).
~~~

Nếu các dữ liệu độc lập và không cần chặn navigation, đưa một phần vào component hoặc dùng cơ chế **non-blocking route resources** phù hợp phiên bản Angular. Tối ưu không chỉ nằm ở số request mà ở **request nào nằm trên đường chặn navigation**.

## 8. Chọn error behavior: 401, 403, 404, 500 và timeout

Cùng là lỗi HTTP nhưng cách xử lý khác nhau theo trách nhiệm API.

| Biến cố | Guard | Resolver | Component loading |
| --- | --- | --- | --- |
| Chưa đăng nhập | Redirect login | Thường không chạy nếu guard chặn | Chỉ thấy màn hình login |
| Không có quyền API | Guard có thể chặn UX; server vẫn quyết định | 403 có thể redirect hoặc NavigationError | Panel báo không được phép và ẩn dữ liệu |
| ID không tồn tại, 404 | Không phải quyền trừ khi có policy riêng | Redirect not-found hoặc NavigationError | Trang vẫn hiện, panel báo not found |
| HTTP 500/network fail | Không nên biến tất cả thành false | NavigationError hoặc fallback có chủ đích | State error + retry |
| API chậm | Guard chỉ chờ kiểm tra tối thiểu | Navigation đang chờ | Component hiện skeleton/progress |
| Timeout | Chọn policy và thông điệp tương ứng | Timeout → lỗi/redirect/fallback | Error hoặc retry ở phần dữ liệu |
| Query cũ bị hủy | Không phải quyết định quyền | Navigation mới có thể hủy lượt cũ | switchMap cancel inner cũ |

### Không nuốt mọi lỗi thành một giá trị thành công

~~~typescript
// Sai nếu không có chính sách fallback thật:
return this.http.get<Order>('/api/orders/42').pipe(
  catchError(() => of({} as Order)),
);
~~~

Một DTO **{} as Order** không hợp lệ có thể khiến navigation thành công, rồi component ném lỗi khi đọc **id/customerName/total**. Nếu phải fallback, hãy dùng một **union result** có nhãn rõ hoặc chuyển sang một route lỗi; không giả vờ dữ liệu thành công.

### Khi resolver lỗi không được xử lý

Resolver throw/reject có thể làm navigation phát **NavigationError** và route đích không được kích hoạt. Nếu ứng dụng cần một trang lỗi có thể khôi phục, cấu hình **withNavigationErrorHandler** ở Router hoặc xử lý **NavigationError** tập trung. Tránh để mỗi resolver tự gọi **router.navigate** trong catchError và đồng thời trả một giá trị giả: gây hai nơi cạnh tranh điều hướng.

Một ví dụ cấu hình tập trung:

~~~typescript
import {
  provideRouter,
  Router,
  RedirectCommand,
  withNavigationErrorHandler,
} from '@angular/router';
import { inject } from '@angular/core';
import { routes } from './app.routes';

export const appRouterProviders = [
  provideRouter(
    routes,
    withNavigationErrorHandler((navigationError) => {
      const router = inject(Router);

      // Có thể ghi telemetry đã loại bỏ dữ liệu nhạy cảm.
      console.error('Navigation thất bại:', navigationError.error);

      // Chuyển tới màn hình lỗi chung theo API error handler.
      return new RedirectCommand(
        router.createUrlTree(['/navigation-error']),
      );
    }),
  ),
];
~~~

**Chú ý:** với **withNavigationErrorHandler**, cần trả **RedirectCommand** nếu muốn biến lỗi thành redirect. Trả **UrlTree đơn lẻ** không có tác dụng redirect qua error handler này (khác với guard, nơi UrlTree là kết quả hợp lệ). Nếu handler chỉ log lỗi, Router vẫn có thể phát NavigationError. Đừng để route lỗi lại phụ thuộc một resolver cũng thất bại, gây vòng lặp.

### Timeout cho resolver HTTP

~~~typescript
import { timeout } from 'rxjs';

export const slowDataResolver: ResolveFn<Data> = () => {
  const http = inject(HttpClient);

  return http.get<Data>('/api/essential-data').pipe(
    timeout({ first: 5000 }),
  );
};
~~~

**Data** ở đây là DTO do ứng dụng định nghĩa; 5.000 ms chỉ là ngưỡng minh họa. Nếu vượt timeout, Observable lỗi; Router xử lý theo chính sách NavigationError/redirect của ứng dụng. **Timeout không bảo đảm server chưa xử lý GET**, cũng không thay retry/backoff khi endpoint thực sự không ổn định.


## 9. Router.events: quan sát navigation, không dùng như response state

**Router.events** là Observable các event mô tả tiến trình điều hướng. Các event quan trọng:

| Event | Ý nghĩa | Cách dùng đúng |
| --- | --- | --- |
| **NavigationStart** | Bắt đầu một navigation | Telemetry, tiến trình điều hướng |
| **RoutesRecognized** | Router đã nhận dạng cấu hình route | Debug matching |
| **GuardsCheckStart** | Bắt đầu kiểm tra guard | Quan sát thời gian gating |
| **GuardsCheckEnd** | Hoàn tất pha kiểm tra guard | Theo dõi quyết định, không coi là route activated |
| **ResolveStart** | Bắt đầu pha resolve data | Đo phần navigation chờ data |
| **ResolveEnd** | Kết thúc pha resolve | Phân biệt route data với HTTP component |
| **NavigationEnd** | Navigation hoàn thành thành công | Page analytics, cập nhật title/focus theo quy tắc |
| **NavigationCancel** | Navigation bị hủy (guard/redirect/superseded...) | Không coi là error HTTP của component |
| **NavigationError** | Navigation thất bại vì lỗi | Error handler hoặc telemetry |
| **NavigationSkipped** | Navigation bị bỏ qua theo chính sách Router | Không tự coi là một lần page activation thành công |

Thứ tự và sự hiện diện event tùy route, lazy loading, redirects, navigation bị hủy và chính sách cấu hình. Không viết logic dựa trên giả định rằng mỗi **NavigationStart** nhất thiết có đúng một **NavigationEnd** của cùng URL.

### 9.1. Hiển thị tiến trình navigation riêng với HTTP trong view

Các phiên bản Angular hiện đại có **Router.currentNavigation** dạng Signal. Nó hữu ích để dẫn xuất trạng thái navigation đang hoạt động:

~~~typescript
import {
  Component,
  computed,
  inject,
} from '@angular/core';
import {
  Router,
  RouterOutlet,
} from '@angular/router';

@Component({
  standalone: true,
  selector: 'app-shell',
  imports: [RouterOutlet],
  template: './app-shell.html',
})
export class AppShellComponent {
  private readonly router = inject(Router);

  readonly isNavigating = computed(
    () => this.router.currentNavigation() !== null,
  );
}
~~~

~~~html
@if (isNavigating()) {
  <div role="status" aria-live="polite">
    Đang chuyển trang...
  </div>
}

<router-outlet />
~~~

**isNavigating()** biểu thị Router đang thực hiện navigation; nó **không biết các HTTP request do component đích gửi sau khi được kích hoạt** còn pending hay đã thành công. Một widget có thể tiếp tục hiển thị loading sau khi navigation bar biến mất — đó là hành vi đúng khi dùng component loading.

Nếu dự án dùng phiên bản Angular chưa có **currentNavigation Signal** tương ứng, có thể dẫn xuất trạng thái từ Router.events kèm xử lý các event kết thúc. Đừng giả định event stream chỉ chứa Start/End.

### 9.2. Lắng nghe event với cleanup đúng vòng đời

~~~typescript
import { Component, inject } from '@angular/core';
import {
  NavigationCancel,
  NavigationEnd,
  NavigationError,
  NavigationStart,
  Router,
} from '@angular/router';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';

@Component({
  standalone: true,
  selector: 'app-router-telemetry',
  template: '',
})
export class RouterTelemetryComponent {
  private readonly router = inject(Router);

  constructor() {
    this.router.events.pipe(
      takeUntilDestroyed(),
    ).subscribe((event) => {
      if (event instanceof NavigationStart) {
        console.log('Navigation bắt đầu:', event.id);
      } else if (event instanceof NavigationEnd) {
        console.log('Navigation thành công:', event.id);
      } else if (event instanceof NavigationCancel) {
        console.log('Navigation bị hủy:', event.id);
      } else if (event instanceof NavigationError) {
        console.log('Navigation lỗi:', event.id);
      }
    });
  }
}
~~~

**takeUntilDestroyed()** gắn subscription vào vòng đời owner/component trong injection context. Nếu Router telemetry phải sống toàn ứng dụng, chọn owner rộng hơn và ghi rõ chính sách privacy của log.

**Không subscribe Router.events trong mỗi component để tự phát HTTP chi tiết bất cứ khi nào có NavigationEnd.** Component có thể dùng **ActivatedRoute.paramMap** để biết đúng ID đang thuộc mình; một event navigation toàn cục không xác định data owner cụ thể.

### 9.3. Vì sao spinner dựa vào một boolean Router.events có thể nhấp nháy?

Một navigation A có thể bị hủy vì redirect và lập tức có navigation B. Nếu code đặt **isBusy = false** khi **NavigationCancel(A)** rồi **true** khi **NavigationStart(B)**, UI có thể nháy dù người dùng vẫn đang ở giữa một chuỗi redirect. Nếu có concurrent/superseded navigation, còn phải đối chiếu **event.id** để không cho event kết thúc cũ tắt spinner mới.

**Router.currentNavigation Signal** hoặc một state machine navigation theo ID thường an toàn hơn cách bật/tắt boolean không xét danh tính navigation.

## 10. Resolver và guard không phải cache, cũng không phải state machine của toàn feature

Một trang có nhiều dữ liệu:

~~~text
/orders/:id
  ├─ order summary       (bắt buộc)
  ├─ payment status      (cần làm mới thường xuyên)
  ├─ shipping timeline   (tải chậm, có thể lỗi riêng)
  └─ notes draft         (chỉ tồn tại ở editor)
~~~

Phân công tự nhiên:

- **Guard**: xem navigation này có được phép theo trạng thái phiên/điều kiện không.
- **Resolver**: chuẩn bị **order summary** nếu thiếu nó thì route không thể hữu ích.
- **Component/service**: **payment status** và **shipping timeline** phản ứng theo ID hiện hành, có loading/retry riêng.
- **Local Signal/FormControl**: draft notes cho tới khi người dùng commit.
- **Feature store/cache**: nếu nhiều widget và route cần chung order, tách data ownership khỏi cả guard lẫn component.

### 10.1. Tránh hai GET cùng một DTO

Nếu route có:

~~~typescript
resolve: { order: orderResolver }
~~~

mà component lại gọi:

~~~typescript
this.http.get<Order>(
  '/api/orders/' + encodeURIComponent(id),
).subscribe(...);
~~~

thì **cùng một navigation có thể tạo hai HTTP GET** cho order summary. Việc HTTP là cold Observable đồng nghĩa mỗi subscription riêng thường kích hoạt request riêng, trừ khi có cache/sharing ở tầng service.

**Sửa:** Component đọc **route.data['order']** đã resolve. Nếu cần refresh sau activation, tạo một command/state riêng có kế hoạch merge với DTO resolved (ví dụ khởi tạo store từ dữ liệu resolve rồi gọi refresh); không đơn giản tự fetch thêm ngay khi constructor chạy.

### 10.2. Resolver lấy từ cache cũng có thể đúng

Resolver không nhất thiết phải gọi network mỗi lần. Nó có thể gọi **OrderDataStore.getOrLoad(id)** — phương thức trả một snapshot đã cache còn hợp lệ hoặc Observable/Promise tải mới. Vấn đề cần rõ:

- **Cache key** gồm mọi tham số/scope ảnh hưởng response.
- **Freshness/invalidation** được định nghĩa.
- **Hai navigation** dùng cùng key có được deduplicate không?
- **Cancel navigation** có ảnh hưởng tới một source đang được consumer khác dùng không?
- **Logout** có hủy/làm sạch dữ liệu phiên cũ không?

Nếu một shared HTTP cache phục vụ nhiều nơi, **một navigation bị hủy không nhất thiết nên hủy nguồn mà consumer khác vẫn cần**. Đây là quyết định **owner của data layer**, không thể suy ra chỉ từ resolver.

### 10.3. CanActivate không phải phép kiểm tra phân quyền cuối cùng

Một guard có thể đọc quyền từ **SessionStore** để tránh mở UI không phù hợp, nhưng quyền thực sự để đọc Order 42 phải được kiểm tra ở API:

~~~text
Guard client:    "user đang đăng nhập?"
        |
        v
Route/Resolver:  GET /api/orders/42
        |
        v
Server:          xác thực session + kiểm tra quyền với order 42
        |
        +--- 200/404/403 theo chính sách tiết lộ dữ liệu
~~~

Một route được phép vào không đồng nghĩa mọi record ID trong URL đều hợp lệ. Không ghi quyền server ở client bằng một boolean rồi xem đó là rào chắn bảo mật đầy đủ.

## 11. Khi nào dùng Route Resource, Resource, RxJS hoặc NgRx?

Angular hiện đại có những API **resource** và cơ chế **route resources** cho tải dữ liệu phản ứng. Chúng bổ sung lựa chọn **không chặn navigation** cho dữ liệu gắn với route.

| Nhu cầu | Phương án | Điểm cần kiểm tra |
| --- | --- | --- |
| Kiểm tra session/feature flag trước navigation | **Guard** | Server vẫn phải kiểm tra quyền |
| DTO tối thiểu bắt buộc trước route activation | **Resolver** | Thời gian navigation bị chặn |
| GET phụ có loading/empty/error sau activation | **Component + HttpClient/RxJS** | switchMap, teardown, request ownership |
| Giá trị bất đồng bộ phụ thuộc Signal params | **resource({params,loader})** | Promise, AbortSignal, status |
| GET reactive dùng Angular HttpClient stack | **httpResource/rxResource** | Phiên bản API, dữ liệu và cancellation |
| Data gắn route nhưng muốn non-blocking lifecycle | **Route resources** nếu phiên bản hỗ trợ | Route hierarchy, status, SSR, compatibility |
| Nhiều feature cùng đọc/ghi state, cần action history | **NgRx Store/Effects** | reducer/selector/effect, hủy và cache |
| Bộ lọc cần bookmark/Back-Forward | **URL + ActivatedRoute** | Parse/normalize, một nguồn sự thật |

**Route resources** khác resolver cổ điển ở điểm một số dạng **không chặn navigation** và cung cấp resource state để view hiển thị tiến trình. API thay đổi theo phiên bản Angular; hãy xem tài liệu chính thức của dự án trước khi áp dụng. Không kết luận mọi resolver sẽ được thay bằng route resources: với dữ liệu **bắt buộc trước activation**, resolver vẫn có vai trò rõ.

### 11.1. RxJS và Signals bổ sung chứ không loại trừ nhau

Ví dụ luồng:

~~~text
ActivatedRoute.paramMap (Observable)
  → map lấy id
  → distinctUntilChanged
  → switchMap HttpClient (Observable)
  → map thành RequestState
  → toSignal
  → template @switch(view().status)
~~~

**RxJS** biểu đạt thời điểm thay request cũ và xử lý lỗi; **Signals** giữ giá trị hiện hành để template đọc; **Router** quyết định khi nào route được kích hoạt. Không cần dùng effect để “copy từng emission vào WritableSignal” nếu **toSignal** đáp ứng vòng đời và API.

### 11.2. NgRx Effect điều phối HTTP, nhưng không thay guard

Một feature có action **OrderIdSelected**, **LoadOrderSucceeded**, **LoadOrderFailed** có thể dùng NgRx Effect và reducer để lưu request state theo ID. Nhưng quyền vào URL vẫn do Router guard/route policy xử lý, còn server vẫn là nguồn xác thực quyền.

Nếu người dùng chuyển ID A → B, **switchMap** phù hợp khi **chỉ một chi tiết hiện hành**; nếu hai entity phải tải song song, cần xử lý theo key, không dùng global switchMap để hủy nhầm A. Việc chọn operator và cache không tự biến một NgRx Effect thành resolver.

## 12. Các hiểu nhầm thường gặp

| Nhận định sai | Giải thích chính xác |
| --- | --- |
| “Guard trả true nghĩa là user có quyền đọc Order 42” | Server vẫn phải xác thực/phân quyền cho API |
| “Guard dùng để lấy sẵn toàn bộ page data” | Guard quyết định navigation; resolver/data layer chịu trách nhiệm tải dữ liệu |
| “Resolver làm trang có spinner trong component” | Resolver chặn activation; component đích thường chưa xuất hiện |
| “Resolver luôn tốt vì component không thấy loading” | Navigation có thể chậm/treo trước khi view hiển thị |
| “Tất cả GET nên ở component vì luôn nhanh” | Dữ liệu tối thiểu thật sự bắt buộc có thể hợp lý ở resolver |
| “Resolver lỗi 404 thì Router tự sang not-found” | Cần xử lý redirect/error policy rõ; không có phép map 404 thành route not-found tự động cho mọi app |
| “Mỗi query param đổi thì resolver tự rerun” | Tùy **runGuardsAndResolvers**; mặc định không rerun chỉ vì query param đổi |
| “Snapshot đủ để xử lý route reuse” | Cần paramMap/data Observable khi cùng component sống qua nhiều navigation |
| “Component subscribe một lần trong ngOnInit không cần unsubscribe” | Cold HTTP có thể complete, nhưng stale result và long-lived stream vẫn cần ownership đúng |
| “switchMap global phù hợp mọi HTTP” | Có thể hủy nhầm các yêu cầu độc lập hoặc thao tác ghi bắt buộc |
| “Router.events NavigationEnd nghĩa là mọi HTTP xong” | HTTP tải sau activation vẫn có thể pending |
| “CanMatch false giống CanActivate false” | CanMatch false cho phép thử route definition khác |
| “Một guard async phải chờ guard đứng trước hoàn tất để đọc dữ liệu” | Các guard cùng danh sách có thể được thực thi bất đồng bộ song song; không phụ thuộc vào side effect của guard trước |
| “Redirect bằng navigate() rồi return false tương đương UrlTree” | Trả UrlTree/RedirectCommand giúp Router điều phối redirect nhất quán |
| “withNavigationErrorHandler trả UrlTree là redirect” | API error handler cần RedirectCommand để chuyển lỗi navigation thành redirect |
| “toSignal tự hủy request cũ mỗi khi route param đổi” | **switchMap/resource policy** xử lý thay inner; toSignal chủ yếu quản subscription theo owner |
| “Route resource và Resolver luôn cùng chặn navigation” | Cần phân biệt non-blocking route resources với resolver trước activation theo phiên bản |

### Một lưu ý về nhiều guard async

Trong một danh sách nhiều guard, Router có thể **khởi tạo kiểm tra bất đồng bộ song song**; đừng xây guard B giả định guard A đã gọi API xong để khởi tạo session. Hãy đưa điều kiện phụ thuộc vào **một service chung** hoặc kết hợp logic quyết định trong một guard rõ ràng. Guard phải **trả một quyết định**, không chỉ tạo side effect rồi kết thúc Observable không phát giá trị.

Một Observable guard trả **EMPTY** có thể khiến navigation lỗi vì không có quyết định nào được phát. Nếu nguồn có thể complete rỗng, dùng chính sách fallback phát **false** hoặc UrlTree thích hợp, và kiểm thử rõ đường đi đó.


## 13. Kiểm thử guard bằng RouterTestingHarness

**RouterTestingHarness** giúp chạy navigation gần hành vi thật của Angular Router, thay vì gọi một hàm guard rồi tự giả lập toàn bộ router state. Ta dùng **provideRouter** với các component test độc lập.

### 13.1. Test redirect khi chưa đăng nhập

~~~typescript
import { Component } from '@angular/core';
import { TestBed } from '@angular/core/testing';
import {
  Router,
  provideRouter,
} from '@angular/router';
import { RouterTestingHarness } from '@angular/router/testing';

import { authGuard } from './auth.guard';
import { SessionStore } from './session.store';

@Component({
  standalone: true,
  template: '<h1>Trang được bảo vệ</h1>',
})
class ProtectedTestPage {}

@Component({
  standalone: true,
  template: '<h1>Trang đăng nhập</h1>',
})
class LoginTestPage {}

describe('authGuard', () => {
  it('redirect tới login khi không có session', async () => {
    TestBed.configureTestingModule({
      providers: [
        {
          provide: SessionStore,
          useValue: {
            isAuthenticated: () => false,
          },
        },
        provideRouter([
          {
            path: 'admin',
            component: ProtectedTestPage,
            canActivate: [authGuard],
          },
          {
            path: 'login',
            component: LoginTestPage,
          },
        ]),
      ],
    });

    const harness = await RouterTestingHarness.create();
    await harness.navigateByUrl('/admin', LoginTestPage);

    expect(harness.routeNativeElement?.textContent)
      .toContain('Trang đăng nhập');

    const router = TestBed.inject(Router);
    const destination = router.parseUrl(router.url);

    expect(router.url.startsWith('/login')).toBeTrue();
    expect(destination.queryParams['returnUrl']).toBe('/admin');
  });
});
~~~

**Điểm test:** guard đã đưa navigation tới login, và đích ban đầu được giữ trong **returnUrl** để phục vụ đăng nhập trở lại nếu nghiệp vụ cho phép. Không lấy thông số returnUrl từ URL không đáng tin rồi redirect tùy tiện tới domain khác; cần giới hạn đích an toàn.

### 13.2. Test cho phép route khi đã đăng nhập

~~~typescript
it('kích hoạt protected page khi có session', async () => {
  TestBed.configureTestingModule({
    providers: [
      {
        provide: SessionStore,
        useValue: {
          isAuthenticated: () => true,
        },
      },
      provideRouter([
        {
          path: 'admin',
          component: ProtectedTestPage,
          canActivate: [authGuard],
        },
        {
          path: 'login',
          component: LoginTestPage,
        },
      ]),
    ],
  });

  const harness = await RouterTestingHarness.create();

  await harness.navigateByUrl('/admin', ProtectedTestPage);

  expect(harness.routeNativeElement?.textContent)
    .toContain('Trang được bảo vệ');
  expect(TestBed.inject(Router).url).toBe('/admin');
});
~~~

Hai test cho phép/redirect nên chạy với **TestBed setup độc lập**, không tái sử dụng Router đã hoàn thành navigation từ test trước. Code trên minh họa hai ca riêng; khi đưa vào test suite, có thể dùng helper setup được gọi từ mỗi test.

### 13.3. Test CanMatch false chọn route khác

~~~typescript
@Component({
  standalone: true,
  template: '<h1>Dashboard mới</h1>',
})
class NewDashboardTestPage {}

@Component({
  standalone: true,
  template: '<h1>Dashboard mặc định</h1>',
})
class LegacyDashboardTestPage {}

it('CanMatch false cho phép route cùng path tiếp theo', async () => {
  TestBed.configureTestingModule({
    providers: [
      provideRouter([
        {
          path: 'dashboard',
          component: NewDashboardTestPage,
          canMatch: [() => false],
        },
        {
          path: 'dashboard',
          component: LegacyDashboardTestPage,
        },
      ]),
    ],
  });

  const harness = await RouterTestingHarness.create();
  await harness.navigateByUrl('/dashboard', LegacyDashboardTestPage);

  expect(harness.routeNativeElement?.textContent)
    .toContain('Dashboard mặc định');
});
~~~

Kết quả này khác **CanActivate false**: CanMatch false không nhất thiết hủy cả URL nếu còn route definition phù hợp sau nó.

### 13.4. Test CanDeactivate giữ người dùng ở editor

Với guard **unsavedGuard** sử dụng window.confirm trong ví dụ browser:

~~~typescript
@Component({
  standalone: true,
  template: '<h1>Editor</h1>',
})
class EditorTestPage {
  readonly dirty = signal(true);

  hasUnsavedChanges(): boolean {
    return this.dirty();
  }
}

@Component({
  standalone: true,
  template: '<h1>Danh sách</h1>',
})
class ListTestPage {}

it('ngăn rời editor khi người dùng chọn ở lại', async () => {
  TestBed.configureTestingModule({
    providers: [
      provideRouter([
        {
          path: 'edit',
          component: EditorTestPage,
          canDeactivate: [unsavedGuard],
        },
        {
          path: 'list',
          component: ListTestPage,
        },
      ]),
    ],
  });

  const confirmSpy = spyOn(window, 'confirm').and.returnValue(false);
  const harness = await RouterTestingHarness.create();

  await harness.navigateByUrl('/edit', EditorTestPage);
  await harness.navigateByUrl('/list');

  expect(confirmSpy).toHaveBeenCalled();
  expect(TestBed.inject(Router).url).toBe('/edit');
  expect(harness.routeNativeElement?.textContent).toContain('Editor');
});
~~~

Đoạn test cần import **signal**, **unsavedGuard** và những class test liên quan từ đúng file trong ứng dụng. Nó dành cho **test runner có window**; nếu code dùng dialog service thì mock dialog service và trả Promise/Observable tương ứng thay vì spy window.confirm. **Một navigation bị cancel không phải HTTP error**.

## 14. Kiểm thử resolver: navigation phải chờ dữ liệu bắt buộc

Để kiểm tra Resolver mà không phụ thuộc tốc độ API thật, dùng một fake service với Promise được điều khiển thời điểm resolve. Đây là cách chứng minh **route đích không xuất hiện trước khi loader hoàn thành**.

### 14.1. Fake gateway báo khi resolver bắt đầu

~~~typescript
import { Injectable } from '@angular/core';
import { Subject } from 'rxjs';

type Order = {
  id: string;
  customerName: string;
  total: number;
};

@Injectable()
class DeferredOrderGateway {
  readonly started = new Subject<string>();

  private completeCurrent?: (order: Order) => void;

  load(id: string): Promise<Order> {
    return new Promise<Order>((resolve) => {
      this.completeCurrent = resolve;
      this.started.next(id);
    });
  }

  resolve(order: Order): void {
    this.completeCurrent?.(order);
  }
}
~~~

Fake chỉ phục vụ test minh họa một request. Nếu thử nhiều navigation đồng thời, cần registry theo requestId thay vì một biến **completeCurrent** dùng chung.

### 14.2. Route dùng fake resolver

~~~typescript
import { Component, inject } from '@angular/core';
import {
  ActivatedRoute,
  ResolveFn,
  provideRouter,
  Router,
} from '@angular/router';
import { RouterTestingHarness } from '@angular/router/testing';
import { TestBed } from '@angular/core/testing';
import { firstValueFrom } from 'rxjs';

const deferredResolver: ResolveFn<Order> = (route) =>
  inject(DeferredOrderGateway).load(
    route.paramMap.get('id') ?? '',
  );

@Component({
  standalone: true,
  template: '<p>Đơn hàng: {{ orderId }}</p>',
})
class OrderTestPage {
  private readonly route = inject(ActivatedRoute);

  get orderId(): string {
    return (this.route.snapshot.data['order'] as Order).id;
  }
}
~~~

Test chờ **gateway.started** thay vì đoán số microtask Router cần xử lý:

~~~typescript
it('chờ resolver xong mới kích hoạt trang order', async () => {
  TestBed.configureTestingModule({
    providers: [
      DeferredOrderGateway,
      provideRouter([
        {
          path: 'orders/:id',
          component: OrderTestPage,
          resolve: { order: deferredResolver },
        },
      ]),
    ],
  });

  const gateway = TestBed.inject(DeferredOrderGateway);
  const router = TestBed.inject(Router);
  const harness = await RouterTestingHarness.create();

  // Đăng ký trước để không bỏ lỡ event gateway.started.
  const started = firstValueFrom(gateway.started);
  const pendingNavigation = harness.navigateByUrl(
    '/orders/42',
    OrderTestPage,
  );

  expect(await started).toBe('42');

  // Resolver đang pending: route /orders/42 chưa hoàn thành.
  expect(router.url).not.toBe('/orders/42');

  gateway.resolve({
    id: '42',
    customerName: 'An',
    total: 120,
  });

  await pendingNavigation;

  expect(router.url).toBe('/orders/42');
  expect(harness.routeNativeElement?.textContent)
    .toContain('Đơn hàng: 42');
});
~~~

**Bất biến quan trọng:** navigation chỉ hoàn tất sau khi resolver có kết quả. Dùng một **pendingNavigation Promise** rồi chờ giả lập loader giúp test phản ánh tác động của resolver lên UX.

**Không gọi await pendingNavigation trước khi gateway.resolve(...)**, nếu không test tự chờ một Promise chưa thể hoàn tất.

### 14.3. 404 và lỗi navigation

Một bộ test bổ sung nên kiểm tra:

- API 404 được resolver đổi thành **RedirectCommand** tới not-found, không activate trang order.
- HTTP 500 throw ra khỏi resolver làm **NavigationError** hoặc được handler chung xử lý.
- Lỗi đó không làm một component cũ vô tình nhận dữ liệu giả **{} as Order**.
- Navigation bị thay bằng navigation mới không được để response của resolver cũ kích hoạt lại route không còn đích.

Có thể dùng **HttpTestingController** để cấp lỗi:

~~~typescript
const request = http.expectOne('/api/orders/42');

request.flush(
  { message: 'Không tìm thấy' },
  { status: 404, statusText: 'Not Found' },
);
~~~

Nhưng phải khởi động navigation **mà chưa await completion**, sau đó cho HTTP test backend phát response, rồi mới await navigation. Khi cần đồng bộ việc resolver đã subscribe HTTP, nên dùng một fake gateway hoặc event/observable báo request bắt đầu thay vì thêm những delay thời gian thực tùy tiện.

## 15. Kiểm thử component HTTP khi route query param đổi

Đây là test khác với resolver: **navigation đã hoàn tất dù HTTP response chưa về**, và chuyển URL mới phải unsubscribe inner HTTP cũ.

Ta dùng **CourseSearchComponent** ở phần 5. Cấu hình với **provideHttpClient()**, **provideHttpClientTesting()** và Router thật.

~~~typescript
import { TestBed } from '@angular/core/testing';
import { provideHttpClient } from '@angular/common/http';
import {
  HttpTestingController,
  provideHttpClientTesting,
} from '@angular/common/http/testing';
import { provideRouter } from '@angular/router';
import { RouterTestingHarness } from '@angular/router/testing';
import { CourseSearchComponent } from './course-search.component';

describe('CourseSearchComponent route query HTTP', () => {
  let http: HttpTestingController;

  beforeEach(() => {
    TestBed.configureTestingModule({
      providers: [
        provideRouter([
          {
            path: 'courses',
            component: CourseSearchComponent,
          },
        ]),
        provideHttpClient(),
        provideHttpClientTesting(),
      ],
    });

    http = TestBed.inject(HttpTestingController);
  });

  afterEach(() => {
    http.verify({ ignoreCancelled: true });
  });

  it('hiển thị loading sau navigation, rồi success khi HTTP trả về', async () => {
    const harness = await RouterTestingHarness.create();
    const component = await harness.navigateByUrl(
      '/courses?keyword=signals&page=1',
      CourseSearchComponent,
    );

    // Navigation đã xong, response HTTP vẫn đang chờ.
    expect(component.view().status).toBe('loading');

    const request = http.expectOne(
      (req) =>
        req.url === '/api/courses' &&
        req.params.get('keyword') === 'signals' &&
        req.params.get('page') === '1',
    );

    request.flush([
      { id: 'c-1', title: 'Signals cơ bản' },
    ]);

    harness.detectChanges();

    expect(component.view().status).toBe('success');
    expect(harness.routeNativeElement?.textContent)
      .toContain('Signals cơ bản');
  });

  it('hủy request cũ khi query URL chuyển từ A sang B', async () => {
    const harness = await RouterTestingHarness.create();

    const component = await harness.navigateByUrl(
      '/courses?keyword=angular',
      CourseSearchComponent,
    );

    const requestA = http.expectOne(
      (req) => req.params.get('keyword') === 'angular',
    );

    await harness.navigateByUrl(
      '/courses?keyword=rxjs',
      CourseSearchComponent,
    );

    expect(requestA.cancelled).toBeTrue();
    expect(component.view().status).toBe('loading');

    const requestB = http.expectOne(
      (req) => req.params.get('keyword') === 'rxjs',
    );

    requestB.flush([
      { id: 'c-2', title: 'RxJS bậc cao' },
    ]);

    harness.detectChanges();

    expect(harness.routeNativeElement?.textContent)
      .toContain('RxJS bậc cao');
    expect(harness.routeNativeElement?.textContent)
      .not.toContain('Signals cơ bản');
  });
});
~~~

**Tại sao test này quan trọng?** Nó chứng minh **component không bị chặn bởi HTTP**, đồng thời **switchMap** làm request cũ mất hiệu lực khi queryParamMap phát truy vấn mới.

**Lưu ý TestBed và RouterTestingHarness:** test code sử dụng API test tiêu biểu của Angular hiện đại. Dự án thật cần import các type/component từ đúng file và bảo đảm phiên bản Router/Testing hỗ trợ các helper tương ứng. Không chạy network thật trong test.

## 16. Kiểm thử runGuardsAndResolvers khi chỉ query param thay đổi

Resolver cho danh sách dữ liệu phụ thuộc query param phải có policy rerun phù hợp. Ta dùng một resolver đếm số lần được gọi:

~~~typescript
import { Component } from '@angular/core';
import {
  ResolveFn,
  provideRouter,
} from '@angular/router';
import { RouterTestingHarness } from '@angular/router/testing';
import { TestBed } from '@angular/core/testing';

@Component({
  standalone: true,
  template: '<p>Danh sách</p>',
})
class ListPage {}

it('rerun resolver khi policy tính query params', async () => {
  let resolverCalls = 0;

  const resolver: ResolveFn<number> = () => {
    resolverCalls++;
    return resolverCalls;
  };

  TestBed.configureTestingModule({
    providers: [
      provideRouter([
        {
          path: 'items',
          component: ListPage,
          resolve: { version: resolver },
          runGuardsAndResolvers: 'paramsOrQueryParamsChange',
        },
      ]),
    ],
  });

  const harness = await RouterTestingHarness.create();

  await harness.navigateByUrl('/items?page=1', ListPage);
  await harness.navigateByUrl('/items?page=2', ListPage);

  expect(resolverCalls).toBe(2);
});
~~~

Nếu không cấu hình **runGuardsAndResolvers** và chỉ đổi **?page**, mặc định **paramsChange** có thể không rerun resolver của cùng route. Test cần phản ánh **chính sách đã chọn**, không dựa trên giả định “mọi thay đổi URL đều kích hoạt lại mọi resolver”.

### 16.1. Test CanDeactivate và resolver với cùng trang

Một luồng cần quan tâm: user đang sửa order A nhưng đổi sang order B. **CanDeactivate** có thể chạy khi route được deactivated; nếu Router **reuse cùng component** cho path param khác thì có thể cần thiết kế thêm guard hoặc xác nhận khi param change theo lifecycle cụ thể của ứng dụng. Đừng coi **canDeactivate** là callback tổng quát chạy ở mọi lần query/param change trong một component instance reused.

Nếu nghiệp vụ yêu cầu xác nhận khi đổi ID dù không destroy component, hãy xét **param change event** hoặc một navigation policy riêng thích hợp và kiểm thử chính xác trường hợp **/orders/1/edit → /orders/2/edit**. Giữ data draft theo đúng ID và không để request/callback của A ghi vào draft B.


## 17. Ma trận lựa chọn cho một feature có nhiều loại dữ liệu

Đây là quy trình quyết định có thể áp dụng trước khi viết routes.

| Câu hỏi | Nếu có | Nếu không |
| --- | --- | --- |
| Việc này có quyết định user được vào/rời route không? | Dùng guard; trả quyết định hoặc redirect | Tiếp tục xét nhu cầu dữ liệu |
| Dữ liệu có bắt buộc để route hữu ích không? | Cân nhắc resolver, có timeout/error policy | Để component/service tải non-blocking |
| Chỉ dùng một GET và một view duy nhất? | Component HttpClient/RxJS/Resource có thể đủ | Cân nhắc feature data store |
| Dữ liệu phụ thuộc route params/query? | Đọc Observable/Signal phản ứng theo URL | Dùng trigger khác phù hợp |
| Cùng DTO đã được resolver tải? | Dùng route.data/cache, tránh GET lặp | Tự tải theo nhu cầu riêng |
| Query mới phải thay query cũ? | switchMap hoặc requestId/cancel tương đương | Chạy song song/queue theo key nếu cần |
| Nhiều widget cùng một data owner? | Service/store với cache/key rõ | Giữ local state đơn giản |
| Tham số cần bookmark, Back/Forward? | URL làm nguồn sự thật | Không ép state local lên URL |
| Một lỗi khiến cả trang không thể dùng? | Cân nhắc navigation failure | Hiện lỗi/Retry riêng trong widget |
| Muốn trang hiện nhanh với skeleton? | Ưu tiên component loading | Resolver chỉ cho dữ liệu thực sự bắt buộc |

### Ba ví dụ tương phản

**Màn hình A — Hồ sơ cá nhân:** Route **/profile** yêu cầu session. Chọn **CanActivate** kiểm tra session; API profile có thể tải trong component nếu trang vẫn hiển thị skeleton và cho phép retry. Nếu phải có profile để xác định tổ chức trước khi render, cân nhắc resolver cho DTO tối thiểu.

**Màn hình B — Chi tiết đơn hàng:** Route **/orders/:id** cần kiểm tra đăng nhập và phải có order summary để biết ID hợp lệ. Chọn **guard + resolver order summary**; shipping timeline và comments tải trong component/service. Lỗi shipping không làm cả navigation thất bại.

**Màn hình C — Tìm kiếm:** Route **/courses?keyword=...&page=...** cần xuất hiện ngay để người dùng thao tác. Chọn **component/service RxJS** lấy queryParamMap, **switchMap** HTTP và **toSignal** cho template. Không bắt toàn bộ kết quả search đi qua resolver.

Một trang có thể cần 10 API calls nhưng chỉ **một DTO trước activation**. Đưa đúng DTO đó vào resolver và những GET còn lại vào component/service thường giúp cải thiện thời điểm người dùng nhìn thấy nội dung chính.

## 18. Bài tập tình huống và tự đối chiếu

### Bài tập A — Đăng nhập và dashboard

Một màn hình **/admin/dashboard** có session check, báo cáo doanh thu 1 giây và danh sách thông báo 400 ms. Không có session phải chuyển login; có session được xem skeleton trước khi doanh thu xong.

**Yêu cầu:** Phân chia guard, resolver và component.

**Tự đối chiếu:** **Guard** kiểm tra session, trả **UrlTree** tới login nếu chưa đăng nhập. Doanh thu/thông báo tải ở **component/service** sau activation. Không cần resolver nếu không có DTO bắt buộc trước khi hiện route. Server vẫn phải kiểm tra quyền đọc doanh thu.

### Bài tập B — Order summary bắt buộc

Route **/orders/42** không nên hiện trang nếu order không tồn tại. API summary mất 300 ms; shipping history 700 ms và có thể lỗi riêng.

**Yêu cầu:** Đặt dữ liệu ở đâu? Ước lượng thời điểm thấy order summary nếu bỏ qua overhead.

**Tự đối chiếu:** **Order summary** trong resolver; **shipping history** trong component. Trang có thể hiện summary khoảng **300 ms**, còn shipping khoảng **1.000 ms tính từ navigation** nếu nó bắt đầu sau activation. Nếu cả hai resolver bắt buộc chạy nối tiếp, trang có thể chờ khoảng 1.000 ms trước khi hiện. Những con số là ví dụ minh họa, không phải bảo đảm scheduling Angular.

### Bài tập C — Query param đổi nhưng resolver không chạy

Route **/products/:id?currency=VND** có resolver lấy giá theo id và currency. Người dùng đổi sang currency=USD nhưng ID giữ nguyên.

**Yêu cầu:** Tại sao giá vẫn cũ và cách sửa?

**Tự đối chiếu:** Mặc định **paramsChange** không rerun resolver khi chỉ query param đổi. Có thể cấu hình **runGuardsAndResolvers: 'paramsOrQueryParamsChange'** nếu giá phải được resolve trước activation; hoặc chuyển riêng phần giá theo currency vào component/service, đọc queryParamMap và switchMap HTTP.

### Bài tập D — Reuse component khi đổi ID

Người dùng đi từ **/products/1** sang **/products/2**. Component đọc **route.snapshot.paramMap.get('id')** một lần trong ngOnInit rồi subscribe HttpClient.

**Yêu cầu:** Lỗi gì có thể xảy ra?

**Tự đối chiếu:** Router có thể reuse cùng component, ngOnInit không chạy lại. Dùng **ActivatedRoute.paramMap** phản ứng, **distinctUntilChanged**, **switchMap** theo id và **toSignal/AsyncPipe**. Trạng thái loading/error/empty phải gắn với ID hiện hành.

### Bài tập E — CanMatch khác CanActivate

Hai route cùng path **/dashboard**: route beta có CanMatch feature flag, route sau là bản cũ.

**Yêu cầu:** Khi flag false, Router có thể làm gì? Khác CanActivate false ra sao?

**Tự đối chiếu:** **CanMatch false** cho phép Router thử route definition kế tiếp nên có thể vào bản cũ; **CanActivate false** từ chối navigation route đã chọn thay vì chọn bản cũ theo cùng cơ chế. Redirect cần trả UrlTree hoặc RedirectCommand hợp lệ.

### Bài tập F — Guard tự navigate

~~~typescript
if (!session.isAuthenticated()) {
  router.navigate(['/login']);
  return false;
}
return true;
~~~

**Yêu cầu:** Vì sao không nên ưu tiên mẫu này?

**Tự đối chiếu:** Guard đang tạo một navigation phụ bằng side effect trong lúc trả quyết định false cho navigation hiện tại. Nên **trả router.createUrlTree(['/login'])** để Router tự điều phối redirect và giữ một hợp đồng rõ.

### Bài tập G — GET trùng giữa resolver và component

Route **/orders/:id** dùng resolver GET order. Component trong ngOnInit lại GET cùng order để hiển thị tên khách hàng.

**Yêu cầu:** Hậu quả và cách sửa?

**Tự đối chiếu:** Hai subscription HTTP riêng có thể tạo hai GET. Component nên đọc **route.data** chứa DTO order đã resolve. Nếu cần refresh, xác định cache/command rõ thay vì luôn GET tiếp ngay sau activation.

### Bài tập H — Lỗi HTTP 500 trong resolver

Resolver trả **of({} as Order)** trong catchError để navigation không thất bại.

**Yêu cầu:** Vì sao nguy hiểm?

**Tự đối chiếu:** Object giả có thể thiếu field bắt buộc và gây lỗi trong component. Nếu order là dữ liệu bắt buộc, cho lỗi theo **NavigationError/withNavigationErrorHandler** hoặc redirect tới trang lỗi. Nếu view có thể hiện trước, đưa GET vào component rồi báo error/Retry; đừng gọi DTO giả là thành công.

### Bài tập I — NavigationEnd trong khi HTTP còn pending

Route **/courses?keyword=rxjs** được kích hoạt ngay, component GET dữ liệu mất 800 ms.

**Yêu cầu:** NavigationEnd có nghĩa GET xong chưa? Hai loading đặt ở đâu?

**Tự đối chiếu:** Chưa. **NavigationEnd** chỉ là navigation thành công. Shell có thể ngừng navigation progress, còn component vẫn ở **loading** tới khi HTTP trả về. Không dùng một boolean chung rồi suy ra mọi dữ liệu đã sẵn sàng.

### Bài tập J — Draft chưa lưu và đổi param cùng route

Editor **/orders/1/edit** có note chưa lưu. Người dùng mở **/orders/2/edit**, Router có thể reuse cùng component.

**Yêu cầu:** Có thể chỉ dựa vào CanDeactivate không?

**Tự đối chiếu:** Không mặc định. CanDeactivate liên quan tới deactivation, không bảo đảm chạy cho mọi param change của route được reuse. Cần kiểm tra lifecycle thực và có chính sách xác nhận khi đổi ID. Test **/orders/1/edit → /orders/2/edit** để bảo đảm draft của order 1 không bị gắn sang order 2.

### Bài tập K — Observable guard hoàn tất rỗng

Guard trả **EMPTY** khi session chưa được tải.

**Yêu cầu:** Router có quyết định cho phép/từ chối không?

**Tự đối chiếu:** Không có emission quyết định, nên navigation có thể lỗi. Map nguồn sang boolean hoặc redirect; nếu nguồn có thể complete rỗng, cân nhắc **defaultIfEmpty(false)** và test trường hợp đó.

### Bài tập L — Data bắt buộc và data bổ sung

Một trang sản phẩm có ID/tên (100 ms), đánh giá (2 giây), gợi ý liên quan và báo cáo tồn kho.

**Yêu cầu:** Dữ liệu nào nên chặn navigation?

**Tự đối chiếu:** Nếu chỉ ID/tên đủ xác định sản phẩm, resolver có thể lấy DTO đó; đánh giá và gợi ý tải sau activation. Giá/tồn kho còn cần chính sách freshness khi thực hiện giao dịch, không nên xem cache cũ là xác nhận thanh toán. Có thể không dùng resolver nếu UX chấp nhận skeleton cho mọi phần.


## 19. Checklist thiết kế Router và request state

Trước khi đưa một tính năng Router + HTTP vào production, hãy rà soát:

1. **Đây là quyết định vào/rời route hay dữ liệu của trang?** Đã chọn đúng trách nhiệm chưa?
2. Guard có dùng đúng **CanActivate, CanMatch, CanDeactivate hoặc CanActivateChild** không?
3. Guard có **trả kết quả navigation** hợp lệ trên cả đường success, false, redirect, error và Observable rỗng không?
4. Guard có tránh tự gọi navigate rồi return false nếu có thể **trả UrlTree/RedirectCommand** không?
5. Có hiểu **guard phía client không thay phân quyền server** không?
6. Nếu dùng resolver, DTO đó có thật sự **bắt buộc trước route activation** không?
7. Có giới hạn việc resolver chờ network bằng chính sách **timeout, fallback, lỗi hoặc redirect** phù hợp không?
8. Khi API trả **401/403/404/500**, đã phân biệt tình huống session, quyền, không tồn tại và lỗi server chưa?
9. Component có đọc **route.data** đã resolve, thay vì tự gọi trùng cùng một GET không?
10. Các widget dữ liệu tùy chọn có thể **tải non-blocking** và tự báo loading/error/empty/Retry không?
11. Khi route **:id** hoặc **query params** thay đổi, component có đọc **paramMap/queryParamMap** phản ứng thay vì snapshot một lần không?
12. Khi cùng component được reuse, **request cũ** có bị hủy hoặc bị chặn quyền cập nhật state hiện hành chưa?
13. Nếu resolver phụ thuộc query param, đã cấu hình **runGuardsAndResolvers** phù hợp chưa?
14. Nếu filter cần Back/Forward hoặc bookmark, **URL** đã được xét làm nguồn sự thật chưa?
15. Có phân biệt **NavigationStart/End/Cancel/Error/Skipped** thay vì chỉ Start/End không?
16. Có phân biệt **navigation loading** và **HTTP loading trong component** không?
17. Các guard async có đang phụ thuộc một cách không an toàn vào side effect của guard khác không?
18. Với nested resolvers, đã xem xét **network waterfall** và dữ liệu độc lập có thể tải sau activation chưa?
19. Nếu dùng service/cache chung, có **key/TTL/invalidation/user scope** và owner rõ chưa?
20. Có cân nhắc **resource, httpResource, rxResource, route resources** đúng theo phiên bản Angular đang dùng không?
21. Nếu dùng NgRx, có tách **Router navigation decision**, **Effect tải data** và **server authorization** không?
22. Test có đủ **allow/redirect, CanMatch fallback, CanDeactivate, resolver pending/error, component loading, param-change cancel và rerun policy** không?
23. Logging Router có tránh **token, dữ liệu riêng tư và query nhạy cảm**, đồng thời có cleanup theo owner không?

## 20. Tóm tắt: ba trách nhiệm, ba ranh giới

~~~text
Người dùng chọn URL
        |
        v
Guard: Có đi tới / rời route được không?
        |--- false / redirect ---> NavigationCancel / route khác
        |
        v
Resolver: Dữ liệu nào bắt buộc trước activation?
        |--- pending -----------> Navigation đang chờ
        |--- error -------------> NavigationError / redirect policy
        |
        v
Component được kích hoạt
        |
        +-- route.data: DTO đã được resolver chuẩn bị
        |
        +-- paramMap/queryParamMap: tham số phản ứng
                 |
                 v
             RxJS switchMap / Resource / feature store
                 |
                 +-- loading
                 +-- success (bao gồm empty)
                 +-- error + retry
                 +-- hủy request cũ khi ID/query đổi
~~~

**Guard** quyết định điều hướng, nhưng **không phân quyền thay server**. **Resolver** bảo đảm dữ liệu thật sự cần thiết đã sẵn sàng trước khi route được kích hoạt, đổi lại navigation bị chặn tới khi có kết quả. **Component/service** tải dữ liệu sau activation, cho phép skeleton, retry và cập nhật theo ID/query mà không bắt toàn bộ trang chờ.

**Nguyên tắc thiết kế:** chỉ chặn navigation vì điều kiện thực sự cần giải quyết trước; đặt dữ liệu bổ sung trong owner phản ứng có teardown rõ ràng; không tải trùng; và kiểm thử **quyết định navigation** tách khỏi **trạng thái HTTP**.

### Tài liệu Angular chính thức để đối chiếu phiên bản API

- [Control route access with guards](https://angular.dev/guide/routing/route-guards)
- [Route data resolvers](https://angular.dev/guide/routing/data-resolvers)
- [Testing routing and navigation](https://angular.dev/guide/routing/testing)
- [RunGuardsAndResolvers](https://angular.dev/api/router/RunGuardsAndResolvers)
- [withNavigationErrorHandler](https://angular.dev/api/router/withNavigationErrorHandler)
- [Data fetching with route resources](https://angular.dev/guide/routing/data-fetching-with-resources)

Các ví dụ trong bài minh họa hợp đồng thiết kế và kiểm thử. Việc chạy test tích hợp và vòng **Content QA chuyên môn** thuộc bước kiểm tra tiếp theo của quy trình.










