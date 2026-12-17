# Không thực hiện side effect hoặc gọi API trong selector

> **Chương:** Selector  
> **Module:** `ANGULAR_REACTIVE_PROGRAMMING` — Tổ chức trạng thái và luồng sự kiện trong Angular với Signals, RxJS và NgRx. Kết hợp dữ liệu đồng bộ và bất đồng bộ, kiểm soát đăng ký, hủy yêu cầu cũ và kiểm thử các chuyển đổi trạng thái.

Một dashboard thuê thiết bị có hai component cùng hiển thị danh sách đơn thuê và tổng tiền của những đơn đang được tải. Nếu đặt lời gọi `HttpClient.get()` vào selector `selectRentals`, việc **đọc** một giá trị từ Store lại tạo tác động lên mạng. Mỗi subscriber, lần thay state hoặc lần selector bị đánh giá lại có thể kích hoạt request, trong khi kết quả bất đồng bộ chưa thể trở thành giá trị trả về đồng bộ của selector. Một selector gọi `localStorage.setItem()` hoặc `store.dispatch()` cũng tạo vòng phụ thuộc và khiến việc đọc state không còn an toàn.

Trong NgRx, **selector là hàm thuần, đồng bộ dùng để chọn, kết hợp và dẫn xuất dữ liệu từ state đã có**. Nó không tải dữ liệu còn thiếu. Để có dữ liệu từ HTTP, một action hoặc facade phát ý định; **Effect hoặc service** thực hiện I/O và đưa kết quả đã xác minh vào Store; selector chỉ đọc state mới. Bài học giải thích ranh giới này, memoization của `createSelector()`, sự khác nhau giữa side effect và phép tính tốn CPU, cách dùng `selectSignal()` trong Angular, và kiểm thử để phát hiện cả kết quả sai lẫn tác động ngoài ý muốn.

## 1. Selector là gì và không phải là gì?

Trong sơ đồ NgRx Store, action đi qua reducer để cập nhật state. Selector đứng ở **chiều đọc**:

```mermaid
flowchart LR
    UI[Component / Facade] -->|dispatch loadRequested| A[Action stream]
    A --> R[Reducer]
    R --> S[Store state]
    S --> Q[Selector thuần, đồng bộ]
    Q -->|select hoặc selectSignal| UI
    A --> E[NgRx Effect]
    E --> API[HTTP / Storage / Clock]
    API --> E
    E -->|loadSucceeded / loadFailed| A
```

Định nghĩa đơn giản:

```ts
// Giải thích mô hình: selector là một phép biến đổi state -> giá trị.
type PureSelector<State, Value> = (state: State) => Value;
```

Hai tính chất chủ chốt:

1. **Không có side effect:** chỉ quan sát tham số/selector đầu vào và trả kết quả. Không mở network request, không ghi storage, không dispatch action, không sửa state và không đăng ký subscription mới.
2. **Deterministic theo đầu vào:** cùng các giá trị đầu vào hợp lệ sẽ cho kết quả tương đương, không phụ thuộc vào thời điểm hiện tại, số lần gọi hoặc thứ tự component đọc Store.

Một selector có thể trả `number`, `string`, object view model hoặc mảng được tính toán. Giá trị trả về có thể **thay đổi khi state thay đổi**, nhưng không phải vì selector đi tìm dữ liệu bên ngoài.

| Công việc | Trong selector? | Nơi thích hợp |
| --- | --- | --- |
| Lấy danh sách `state.rentals.items` | Có | Selector |
| Tính tổng từ `dailyRateVnd × days` | Có | Selector hoặc hàm thuần |
| Lọc/sắp xếp bản sao của mảng theo state | Có | Selector, nếu chi phí phù hợp |
| Kết hợp rental và customer đã nằm trong Store | Có | Selector |
| Format nhãn dựa trên locale **được đưa làm input** | Có, nếu phép biến đổi thuần | Selector/view-model mapper |
| Gửi `GET /api/rentals` | **Không** | NgRx Effect + API service |
| Đọc/ghi `localStorage` | **Không** | Service/Effect qua adapter |
| Gọi `Date.now()` hoặc `Math.random()` để tạo giá trị | **Không** | Clock/ID port ở ranh giới ngoài |
| `store.dispatch(...)` | **Không** | Component/facade/Effect |
| `subscribe()` hoặc tạo timer | **Không** | Component/Effect với lifecycle rõ |
| Chuyển kết quả selector thành Signal | Không ở bên trong projector | Component với `store.selectSignal()` |

Về mặt kiến trúc, **selector không phải Effect**. Cả hai đều tham gia luồng phản ứng, nhưng selector mô tả **giá trị hiện có**, còn Effect quản lý **công việc cần thực hiện**.

## 2. Vì sao gọi API trong selector là sai?

Xét cách viết cố ý sai:

```ts
// Anti-pattern KHÔNG sử dụng.
const selectProductsBad = createSelector(
  selectProductsFeature,
  state => {
    // api là một dependency bên ngoài selector.
    api.getProducts().subscribe(products => {
      console.log('Đã tải:', products);
    });
    return state.items;
  }
);
```

Giả định `api` và các selector đã tồn tại. Đoạn mã không có ownership của subscription, không có loading/error state, và kết quả HTTP cũng không được trả về từ projector. Nó gây ra một chuỗi vấn đề:

- **Side effect lúc đọc:** consumer chỉ muốn biết `state.items`, nhưng thao tác đọc lại phát HTTP.
- **Không quản lý vòng đời:** selector không biết khi nào component bị hủy, request nào lỗi thời, query nào vừa đổi.
- **Memoization không phải quyền kiểm soát request:** NgRx có thể bỏ qua một lần tính lại với đầu vào không đổi, nhưng selector vẫn có thể bị đánh giá lại khi input reference đổi; không có hợp đồng rằng một URL chỉ được gọi một lần.
- **Test khó:** projector cần API thực hoặc mock, việc assert trạng thái đòi chờ response; cùng state không còn đủ để tính kết quả.
- **Đọc lại có thể thay hệ thống ngoài:** DevTools, subscription khác, hot reload hoặc thay state có thể tác động lên mạng không chủ đích.

Một sai lầm khác: trả một Observable ra selector rồi để component subscribe:

```ts
// Anti-pattern: selector trả Observable HTTP, không phải dữ liệu hiện có.
const selectProductsRequestBad = createSelector(
  selectProductsFeature,
  _state => api.getProducts()
);
```

Projector đồng bộ trả một **đối tượng Observable**, nhưng HTTP vẫn là công việc bất đồng bộ. Ngay khi các component subscribe Observable cold này, chúng có thể gửi những GET riêng. Selector không biến request thành state và cũng không giải quyết loading/error/cache/cancellation. Nếu thật sự cần một Observable nguồn trong service, hãy quản lý nó bên ngoài selector, không dùng selector làm factory HTTP.

### Hình ảnh dòng thời gian

```text
t0  Component A gọi store.select(selectProductsBad)
t1  Selector được tính, tự mở GET 1
t2  Component B gọi store.select(selectProductsBad)
t3  Memoization có thể reuse output hoặc tính lại; không có hợp đồng dedup API
t4  Một action khác làm state feature đổi reference
t5  Projector được tính lại, tự mở GET 2
t6  GET 1/2 có thể về bất kỳ thứ tự; reducer không quản lý nguồn nào
```

Giải pháp: làm cho **request là một sự kiện nghiệp vụ rõ ràng**, không phải hệ quả bí mật của việc đọc state.

## 3. Nguyên tắc một chiều: action → Effect → reducer → selector

Một request HTTP đúng kiến trúc thường có ba action:

```text
[Rentals Page] Load Requested
[Rentals API] Load Succeeded
[Rentals API] Load Failed
```

Từng phần có trách nhiệm riêng:

| Phần | Đầu vào | Công việc | Đầu ra |
| --- | --- | --- | --- |
| Component/facade | Ý định user hoặc route | Dispatch loadRequested | Action |
| Reducer | State + action | Chuyển sang loading, success hoặc error | State mới |
| Effect | Action stream | Gọi HTTP, quản lý cancellation và lỗi | Action succeeded/failed |
| API adapter | Request params | Giao tiếp backend, parse/validate DTO | Observable domain result |
| Selector | State đã cập nhật | Chọn, lọc và dẫn xuất | Giá trị đồng bộ |
| Component | Selector Observable/Signal | Render và phát hành động | UI |

Tuyến đi này cũng giúp tránh **kết quả cũ ghi đè kết quả mới**: Effect dùng `switchMap` cho truy vấn mới nhất; reducer có thể guard theo request key; selector không cần tự hủy request vì nó chưa từng mở request.

## 4. Mô hình ví dụ: danh sách đơn thuê phân trang

Ta xây một feature `rentals` cho màn hình quản lý thiết bị thuê. Backend giả định hỗ trợ:

```text
GET /api/rentals?status=active&page=2
```

Response mẫu:

```json
{
  "items": [
    {
      "id": "R-105",
      "dailyRateVnd": 120000,
      "days": 2,
      "status": "active"
    },
    {
      "id": "R-106",
      "dailyRateVnd": 50000,
      "days": 1,
      "status": "active"
    }
  ],
  "totalCount": 42,
  "page": 2
}
```

Quy ước: `dailyRateVnd` là **đơn giá số nguyên VND/ngày**, `days` là số ngày nguyên dương. `totalCount=42` là tổng số đơn khớp bộ lọc ở backend, **không phải** số bản ghi của trang hiện tại là 2. Tổng tiền 290.000 VND được tính từ **hai mục đã tải**, không được mô tả nhầm là tổng doanh thu trên tất cả 42 đơn.

### Domain và state

```ts
// rentals.models.ts
export type RentalStatus = 'active' | 'completed';
export type RentalStatusFilter = 'all' | RentalStatus;

export interface Rental {
  readonly id: string;
  readonly dailyRateVnd: number;
  readonly days: number;
  readonly status: RentalStatus;
}

export interface RentalQuery {
  readonly status: RentalStatusFilter;
  readonly page: number;
}

export interface RentalPage {
  readonly items: readonly Rental[];
  readonly totalCount: number;
  readonly page: number;
}

export type LoadStatus = 'idle' | 'loading' | 'success' | 'error';

export interface RentalsState {
  readonly ids: readonly string[];
  readonly entities: Readonly<Record<string, Rental>>;
  readonly query: RentalQuery | null;
  readonly requestKey: string | null;
  readonly totalCount: number | null;
  readonly status: LoadStatus;
  readonly errorMessage: string | null;
}

export const initialRentalsState: RentalsState = {
  ids: [],
  entities: {},
  query: null,
  requestKey: null,
  totalCount: null,
  status: 'idle',
  errorMessage: null
};

export function rentalQueryKey(query: RentalQuery): string {
  return query.status + ':page=' + query.page;
}
```

Ở đây `ids` và `entities` mô hình hóa **các mục thuộc trang đã tải**, không phải cache của mọi trang. Khi query đổi, reducer sẽ làm rỗng chúng để UI không giữ dữ liệu của query cũ dưới tiêu đề query mới. Một cache nhiều trang hoặc nhiều filter là kiến trúc bổ sung có key/TTL/invalidation riêng, không tự xuất hiện chỉ vì sử dụng selector.

### Vì sao dùng state normalized?

Thay vì lưu cả `selectedRental` và `rentals[]` như hai bản có thể ghi, feature có thể lưu `selectedId` và selector tìm object từ `entities` khi cần. Ví dụ này chưa cần selectedId, nhưng cấu trúc theo ID hỗ trợ tìm kiếm nhất quán và tránh mutate object đang chia sẻ. NgRx Entity là lựa chọn giảm boilerplate khi tính năng lớn; bài học chỉ cần object/map-by-ID thuần.

## 5. Actions và reducer giữ dữ liệu nguồn

### Actions có requestKey

```ts
// rentals.actions.ts
import { createAction, props } from '@ngrx/store';
import { RentalPage, RentalQuery } from './rentals.models';

export const rentalsPageRequested = createAction(
  '[Rentals Page] Page Requested',
  props<{ query: RentalQuery; requestKey: string }>()
);

export const rentalsPageLoaded = createAction(
  '[Rentals API] Page Loaded',
  props<{ requestKey: string; page: RentalPage }>()
);

export const rentalsPageFailed = createAction(
  '[Rentals API] Page Failed',
  props<{ requestKey: string; message: string }>()
);
```

**Chọn key ở ranh giới:** Component/facade có thể dùng `rentalQueryKey(query)` trước khi dispatch, còn reducer so sánh key của action với request hiện hành. Thao tác tạo key từ query là **hàm thuần**, có thể được dùng trong reducer nếu cần. Ví dụ tách key ngay trong action để Effect và reducer quan sát cùng một điều kiện request.

### Reducer có trạng thái loading/error/success

```ts
// rentals.reducer.ts
import { createReducer, on } from '@ngrx/store';
import {
  initialRentalsState, Rental, RentalsState
} from './rentals.models';
import {
  rentalsPageRequested,
  rentalsPageLoaded,
  rentalsPageFailed
} from './rentals.actions';

export const rentalsReducer = createReducer(
  initialRentalsState,

  on(rentalsPageRequested, (state, { query, requestKey }) => ({
    ...state,
    ids: [],
    entities: {},
    query: { ...query },
    requestKey,
    totalCount: null,
    status: 'loading' as const,
    errorMessage: null
  })),

  on(rentalsPageLoaded, (state, { requestKey, page }) => {
    if (state.requestKey !== requestKey) return state;

    const entities: Record<string, Rental> = {};
    const ids: string[] = [];

    for (const rental of page.items) {
      if (entities[rental.id] === undefined) {
        ids.push(rental.id);
      }
      entities[rental.id] = { ...rental };
    }

    return {
      ...state,
      ids,
      entities,
      totalCount: page.totalCount,
      status: 'success' as const,
      errorMessage: null
    };
  }),

  on(rentalsPageFailed, (state, { requestKey, message }) => {
    if (state.requestKey !== requestKey) return state;

    return {
      ...state,
      status: 'error' as const,
      errorMessage: message,
      totalCount: null
    };
  })
);
```

Reducer chỉ xử lý object/action đã có. Nó **không** gọi HTTP, không ghi storage, không tính nhãn UI, không dispatch và không sửa state hiện tại.

Một lưu ý: requestKey dạng filter/page **chỉ phân biệt các truy vấn khác nhau**. Nếu cùng một query được refresh hai lần đồng thời, key giống nhau chưa đủ phân biệt response mới/cũ; khi nghiệp vụ cho phép nhiều request cùng key, thêm `requestId`/`revision` vào action và state hoặc dùng chính sách Effect chỉ giữ một request đang hoạt động. Selector không thể sửa race bằng cách tự gọi API.

## 6. Các selector thuần: chọn và dẫn xuất trạng thái

`createFeatureSelector()` lấy feature state, `createSelector()` kết hợp dữ liệu của các selector input:

```ts
// rentals.selectors.ts
import {
  createFeatureSelector, createSelector
} from '@ngrx/store';
import {
  Rental, RentalsState
} from './rentals.models';

export const selectRentalsFeature =
  createFeatureSelector<RentalsState>('rentals');

export const selectIds = createSelector(
  selectRentalsFeature,
  state => state.ids
);

export const selectEntities = createSelector(
  selectRentalsFeature,
  state => state.entities
);

export const selectPageItems = createSelector(
  selectIds,
  selectEntities,
  (ids, entities): readonly Rental[] =>
    ids.map(id => entities[id])
      .filter((item): item is Rental => item !== undefined)
);

export const selectLoadStatus = createSelector(
  selectRentalsFeature,
  state => state.status
);

export const selectCurrentQuery = createSelector(
  selectRentalsFeature,
  state => state.query
);

export const selectTotalCount = createSelector(
  selectRentalsFeature,
  state => state.totalCount
);

export const selectPageTotalVnd = createSelector(
  selectPageItems,
  items => items.reduce(
    (total, rental) =>
      total + rental.dailyRateVnd * rental.days,
    0
  )
);

export const selectPageRentalCount = createSelector(
  selectPageItems,
  items => items.length
);
```

**Phân tích:**

- `selectPageItems` chỉ dựng mảng từ `ids` và `entities` đã có trong Store.
- `selectPageTotalVnd` chỉ tính số, không mở endpoint tổng tiền.
- `selectTotalCount` trả **giá trị backend đã có trong state**, không tính bằng `items.length`.
- Mỗi projector là hàm đồng bộ, có thể gọi trực tiếp bằng những input giả trong unit test.
- Component có thể đọc hai selector cùng lúc mà **không làm phát sinh HTTP mới**.

### Selector tổng hợp trạng thái cho UI

Khi muốn template không phải tự ghép `status`, `query`, `items`, `totalCount`, có thể tạo view model dẫn xuất:

```ts
export type RentalsListVm =
  | { readonly kind: 'idle' }
  | { readonly kind: 'loading' }
  | { readonly kind: 'error'; readonly message: string }
  | {
      readonly kind: 'ready';
      readonly items: readonly Rental[];
      readonly page: number;
      readonly totalCount: number;
      readonly pageTotalVnd: number;
      readonly isEmpty: boolean;
    };

export const selectRentalsListVm = createSelector(
  selectRentalsFeature,
  selectPageItems,
  selectPageTotalVnd,
  (state, items, pageTotalVnd): RentalsListVm => {
    if (state.status === 'idle') {
      return { kind: 'idle' };
    }
    if (state.status === 'loading') {
      return { kind: 'loading' };
    }
    if (state.status === 'error') {
      return {
        kind: 'error',
        message: state.errorMessage ??
          'Không tải được danh sách.'
      };
    }

    // Ở nhánh success, query và totalCount phải đã được xác lập
    // theo hợp đồng của reducer. Guard để chống state không đầy đủ.
    if (state.query === null || state.totalCount === null) {
      return {
        kind: 'error',
        message: 'Trạng thái danh sách không nhất quán.'
      };
    }

    return {
      kind: 'ready',
      items,
      page: state.query.page,
      totalCount: state.totalCount,
      pageTotalVnd,
      isEmpty: items.length === 0
    };
  }
);
```

`isEmpty` chỉ xuất hiện trong nhánh `ready`. Nếu HTTP còn tải thì mảng state rỗng không có nghĩa server đã trả “không có dữ liệu”. Việc dùng union tường minh giúp loại lỗi hiển thị “0 đơn thuê” khi dữ liệu chưa về.

## 7. HTTP nằm trong Effect và API service, không nằm trong selector

### 7.1. Service làm công việc I/O

```ts
// rentals.api.ts
import { HttpClient } from '@angular/common/http';
import { Injectable, inject } from '@angular/core';
import { Observable } from 'rxjs';
import {
  RentalPage, RentalQuery
} from './rentals.models';

@Injectable({ providedIn: 'root' })
export class RentalsApi {
  private readonly http = inject(HttpClient);

  getPage(query: RentalQuery): Observable<RentalPage> {
    return this.http.get<RentalPage>('/api/rentals', {
      params: {
        status: query.status,
        page: query.page
      }
    });
  }
}
```

Ví dụ giả định backend chấp nhận `status=all` và trả DTO giống domain. API thực tế có thể có enum/định dạng khác; khi đó adapter phải map và kiểm tra JSON runtime. Generic `HttpClient.get<RentalPage>()` **không** tự xác thực nội dung JSON mà server trả.

### 7.2. Effect điều phối request và lỗi

```ts
// rentals.effects.ts
import { Injectable, inject } from '@angular/core';
import {
  Actions, createEffect, ofType
} from '@ngrx/effects';
import {
  catchError, map, of, switchMap
} from 'rxjs';
import { RentalsApi } from './rentals.api';
import {
  rentalsPageRequested,
  rentalsPageLoaded,
  rentalsPageFailed
} from './rentals.actions';

@Injectable()
export class RentalsEffects {
  private readonly actions$ = inject(Actions);
  private readonly api = inject(RentalsApi);

  readonly loadPage$ = createEffect(() =>
    this.actions$.pipe(
      ofType(rentalsPageRequested),
      switchMap(({ query, requestKey }) =>
        this.api.getPage(query).pipe(
          map(page =>
            rentalsPageLoaded({ requestKey, page })
          ),
          catchError(() => of(
            rentalsPageFailed({
              requestKey,
              message: 'Không tải được danh sách đơn thuê.'
            })
          ))
        )
      )
    )
  );
}
```

Effect này giải quyết đúng **công việc bất đồng bộ**:

1. Nhận action load một cách tường minh, không xuất phát từ lần đọc selector.
2. Gọi HTTP thông qua API adapter có owner/lifecycle rõ ràng.
3. Với màn hình “query hiện tại”, `switchMap` unsubscribe GET đang chờ nếu query mới được yêu cầu.
4. Khi thành công, tạo action mang dữ liệu và request key; reducer nhận action và cập nhật state đồng bộ.
5. Khi lỗi, `catchError` nằm **bên trong** `switchMap` để luồng `Actions` vẫn nghe lần yêu cầu kế tiếp.

Nếu nghiệp vụ đòi **xử lý mọi yêu cầu** (ví dụ mutations độc lập), không áp dụng `switchMap` máy móc. `concatMap`, `mergeMap` hoặc `exhaustMap` có semantics khác; tác vụ POST đã gửi có thể vẫn được server xử lý dù client unsubscribe. Đặt chính sách idempotency ở backend khi yêu cầu.

### 7.3. Cấu hình Store, Effects và HTTP

```ts
// app.config.ts — ví dụ root standalone.
import { ApplicationConfig } from '@angular/core';
import { provideHttpClient } from '@angular/common/http';
import { provideStore } from '@ngrx/store';
import { provideEffects } from '@ngrx/effects';
import { rentalsReducer } from './rentals.reducer';
import { RentalsEffects } from './rentals.effects';

export const appConfig: ApplicationConfig = {
  providers: [
    provideHttpClient(),
    provideStore({ rentals: rentalsReducer }),
    provideEffects(RentalsEffects)
  ]
};
```

Nếu ứng dụng đã có root Store, hãy đăng ký feature theo scope thích hợp, **không tạo hai root Store**. Phạm vi đăng ký Effect cũng quyết định ownership của request; tránh tạo nhiều luồng Effect cho cùng action do cấu hình thiếu nhất quán.

## 8. Component đọc selector qua Observable hoặc Signal

Một component Angular có thể dùng `store.select(selector)` để nhận Observable hoặc `store.selectSignal(selector)` để đọc giá trị đồng bộ qua Signal.

```ts
import { Component, inject } from '@angular/core';
import { Store } from '@ngrx/store';
import {
  rentalsPageRequested
} from './rentals.actions';
import {
  RentalStatusFilter,
  RentalQuery,
  rentalQueryKey
} from './rentals.models';
import { selectRentalsListVm } from './rentals.selectors';

@Component({
  selector: 'app-rentals-page',
  standalone: true,
  template: `
    <button type="button" (click)="load('all')">
      Tất cả
    </button>
    <button type="button" (click)="load('active')">
      Đang thuê
    </button>

    @let vm = page();
    @switch (vm.kind) {
      @case ('idle') {
        <p>Chọn bộ lọc để xem đơn thuê.</p>
      }
      @case ('loading') {
        <p role="status">Đang tải dữ liệu...</p>
      }
      @case ('error') {
        <p role="alert">{{ vm.message }}</p>
      }
      @case ('ready') {
        @for (rental of vm.items; track rental.id) {
          <p>{{ rental.id }} · {{ rental.days }} ngày</p>
        } @empty {
          <p>Trang này không có đơn thuê.</p>
        }
        <p>Tổng số đơn theo bộ lọc: {{ vm.totalCount }}</p>
        <p>Tổng tiền các đơn đã tải: {{ vm.pageTotalVnd }} VND</p>
      }
    }
  `
})
export class RentalsPageComponent {
  private readonly store = inject(Store);

  readonly page = this.store.selectSignal(selectRentalsListVm);

  load(status: RentalStatusFilter): void {
    const query: RentalQuery = { status, page: 1 };
    this.store.dispatch(rentalsPageRequested({
      query,
      requestKey: rentalQueryKey(query)
    }));
  }
}
```

Ở đây **component quyết định khi nào yêu cầu dữ liệu**. Selector không tự dispatch action load trong lần `page()` được đọc. Nếu hai component cùng đọc `selectRentalsListVm`, chúng nhận một góc nhìn từ Store; việc đọc thứ hai không tạo HTTP.

Nếu muốn tải ngay khi route active, điểm kích hoạt có thể là route/facade owner hoặc một action route-entered; tránh để mọi widget con tự dispatch load rồi tạo yêu cầu trùng. Nếu muốn khôi phục filter từ URL, hãy lấy route params/query params ở một nguồn có owner rồi dispatch yêu cầu phù hợp; **selector không đọc `window.location`**.

### Còn `AsyncPipe`?

```ts
// Alternative ở component:
readonly page$ = this.store.select(selectRentalsListVm);
```

Với template có `AsyncPipe`:

```html
@if (page$ | async; as vm) {
  <p>Trạng thái: {{ vm.kind }}</p>
}
```

Khi dùng `AsyncPipe` trong standalone component, import `AsyncPipe` từ `@angular/common` vào `imports`. Cả `selectSignal` và `AsyncPipe` đều **đọc Store**, không phải thủ tục tải HTTP; chính action/Effect mới quyết định tải.

## 9. Memoization: tối ưu phép tính, không phải cache request

NgRx `createSelector()` tạo selector có memoization cho kết quả projector. Về nguyên tắc, khi **các giá trị input selector vẫn tương đương theo chiến lược so sánh** (thường dựa trên tham chiếu `===`), NgRx có thể dùng lại kết quả trước mà không chạy projector.

```mermaid
flowchart TB
    A[Store state] --> B[Input selectors]
    B --> C{Input có thay đổi?}
    C -->|Không| D[Trả kết quả memoized]
    C -->|Có| E[Chạy projector thuần]
    E --> F[Lưu kết quả để lần đọc sau]
    D --> G[Component]
    F --> G
```

Ví dụ:

```ts
export const selectExpensiveSummary = createSelector(
  selectPageItems,
  items => ({
    count: items.length,
    totalVnd: items.reduce(
      (sum, item) =>
        sum + item.dailyRateVnd * item.days,
      0
    )
  })
);
```

Khi `selectPageItems` trả lại cùng mảng theo tham chiếu, projector có thể được bỏ qua, và kết quả object summary được tái sử dụng. Nhưng hãy nhớ:

- Memoization **không chứng minh** projector chỉ chạy một lần trong suốt ứng dụng.
- Nếu input state/object bị tạo mới mỗi lần, projector có thể được chạy lại dù nội dung “trông như nhau”.
- Một selector được tạo mới (ví dụ factory gọi mỗi lần template chạy) có cache riêng.
- Các input có thể đổi khi reducer xử lý action; khi đó selector có quyền tính lại.
- Memoization không thay thế resource caching, shareReplay, HTTP interceptor hay NgRx Effects.
- Không dùng cache của selector để giữ giá trị liên quan tới quyền/tài khoản ngoài phạm vi state đã thể hiện rõ.

**Kết luận:** Vì projector có thể được gọi lại, **projector phải an toàn để chạy lại**. Nếu một hành động có thể làm hệ thống khác thay đổi (POST/GET/ghi file/analytics), nó không thuộc projector.

### Cảnh báo về mutation và tham chiếu

```ts
// Anti-pattern: sort() sửa mảng state đầu vào.
const selectSortedBad = createSelector(
  selectPageItems,
  items => (items as Rental[]).sort(
    (a, b) => a.id.localeCompare(b.id)
  )
);
```

Đây là side effect **trên state đầu vào**, kể cả không gọi HTTP. Khi state bị mutate, memoization của selector khác có thể không nhận ra thay đổi vì tham chiếu vẫn giữ nguyên.

Viết thuần:

```ts
export const selectSortedRentals = createSelector(
  selectPageItems,
  items => [...items].sort(
    (a, b) => a.id.localeCompare(b.id)
  )
);
```

Selector được phép cấp phát một **mảng mới để trả về**. Điều không được làm là sửa mảng/object thuộc input state hoặc thay đổi môi trường ngoài. Với dữ liệu lớn, việc tạo/sort mảng là vấn đề hiệu năng; có thể dùng normalized state hoặc precompute dữ kiện tại đúng điểm nhận dữ liệu, nhưng không chuyển sang side effect trong projector.

## 10. Một selector có thể gọi Date.now() được không?

Về mặt TypeScript, việc gọi `Date.now()` trong projector sẽ biên dịch. Về mặt kiến trúc, nó làm selector **không xác định theo input**:

```ts
// Anti-pattern: thời gian trôi nhưng selector không có input tương ứng.
export const selectIsExpiredBad = createSelector(
  selectExpiryMs,
  expiryMs => expiryMs !== null && expiryMs < Date.now()
);
```

Trong khi `expiryMs` không đổi, NgRx có thể trả lại kết quả memoized nhiều lần dù đồng hồ thật đã qua thời hạn. Lỗi tương tự xảy ra với Angular `computed(() => dueAt() < Date.now())`: không có Signal thời gian làm dependency nên không tự cập nhật theo từng giây.

**Đưa thời gian thành input của phép tính thuần:**

```ts
export const selectIsExpired = createSelector(
  selectExpiryMs,
  selectClockNowMs,
  (expiryMs, nowMs) =>
    expiryMs !== null && expiryMs < nowMs
);
```

Ở ví dụ này `selectExpiryMs` và `selectClockNowMs` là selector giả định đã khai báo trong feature. Clock service/Effect có thể dispatch `clockTicked({ nowMs })` hoặc cung cấp Signal clock ở phạm vi UI. Chọn cadence phù hợp; không đưa đồng hồ 1 ms vào global Store nếu chỉ cần đếm ngược ở một component. Quan trọng là: **selector chỉ tính từ dữ kiện đã cấp**, không tự đọc đồng hồ.

Những hành vi khác cùng nguyên tắc:

| Đầu vào “ẩn” | Vì sao nguy hiểm trong selector? | Đưa qua ranh giới nào? |
| --- | --- | --- |
| `Math.random()`, UUID mới | Không deterministic, memoization giữ kết quả ngẫu nhiên lâu | Action/ID service |
| `window.innerWidth` | SSR không có window, kích thước đổi mà state không đổi | Layout/viewport observable hoặc Signal |
| `localStorage.getItem()` | I/O, có thể throw, không phản ứng với update đúng cách | Storage adapter và hydration action |
| `navigator.language` | Môi trường khác giữa SSR/browser, không có input locale | Locale state/Signal |
| User permission lấy qua network | Bất đồng bộ và có độ trễ | Effect/service, đưa quyền đã xác thực vào state |
| HTTP GET | Không trả dữ liệu đồng bộ, tạo subscription ngoài ý muốn | Effect/API adapter |

## 11. Side effect không chỉ là gọi API

Những mẫu mã sau đều cần tránh trong selector:

```ts
// Anti-pattern — các thao tác cố ý sai (không dùng).
const bad = createSelector(
  selectRentalsFeature,
  state => {
    localStorage.setItem('page', String(state.query?.page ?? 1));
    console.log('Đang chọn state', state);
    store.dispatch(rentalsPageRequested({
      query: { status: 'all', page: 1 },
      requestKey: 'all:page=1'
    }));
    analytics.track('rentals_selected');
    return state.ids;
  }
);
```

Ở đây `store` và `analytics` là dependencies giả định để minh họa lỗi, không phải import/biến của bài hoàn chỉnh.

Vì sao từng thao tác đều sai:

1. Ghi storage có thể xảy ra **mỗi lần projector chạy**, không nhất thiết tương ứng một sự kiện người dùng.
2. Log/analytics có thể ghi nhiều lần khi selector bị đánh giá lại hoặc khi DevTools phát lại state, làm lệch số liệu.
3. Dispatch trong selector tạo **đường vòng đọc → ghi → đọc**, có thể gây re-entrancy, vòng cập nhật hoặc hành vi rất khó đoán.
4. Selector được dùng trong môi trường SSR/test cũng sẽ cố truy cập tài nguyên trình duyệt không có hoặc không phù hợp.

**Nên đặt tác động ở đâu?**

- Ghi storage khi người dùng xác nhận một tùy chọn: Effect/service nghe action `preferencesUpdated`, ghi qua adapter.
- Analytics khi một event xảy ra: Effect `dispatch: false` hoặc service gọi từ event handler, có ownership rõ.
- Cần dữ liệu từ server: Effect thực hiện HTTP rồi dispatch action; Store giữ kết quả.
- Đọc URL: Router/ActivatedRoute stream tại façade; cập nhật Store hoặc dựng input cho view.

Nếu muốn chỉ log khi developer kiểm tra trạng thái, dùng instrumentation/DevTools ở ranh giới debug; không biến selector thuần thành bộ phát log có side effect.

## 12. Selector factory theo ID, không truy cập component hay API trực tiếp

Với màn hình nhiều đơn thuê, một component cần đọc bản ghi theo ID. Có thể viết **selector factory**:

```ts
export const selectRentalById = (id: string) =>
  createSelector(
    selectEntities,
    entities => entities[id] ?? null
  );
```

Ở đây ID được đưa làm **tham số khi tạo selector**, không phải lấy qua `window.location` hoặc `ActivatedRoute.snapshot` từ bên trong projector. Khi ID đổi, tạo/chọn selector phù hợp ở facade/route owner.

```ts
// Component đã biết id từ input hoặc route owner.
readonly rental = this.store.selectSignal(
  selectRentalById('R-105')
);
```

Mã minh họa này giả định component đã inject Store. Không gọi `selectRentalById(id)` liên tục trong template hay `computed()` mỗi lần render, vì mỗi lời gọi tạo **một selector instance** với cache mới. Nếu ID đến từ route Observable, có thể dùng `switchMap(id => store.select(selectRentalById(id)))` trong façade rồi chuyển thành Signal qua `toSignal()` một lần; subscription cũ được dọn khi ID đổi.

NgRx từng có cách truyền `props` trực tiếp vào selector ở các phiên bản cũ; với mã hiện đại, **selector factory** là hướng rõ kiểu và memoization hơn cho giá trị tham số. Nếu dùng rất nhiều ID động, phải cân nhắc vòng đời/cache selector factory thay vì giữ mọi instance mãi mãi trong Map toàn ứng dụng.

### Dẫn xuất có phụ thuộc hai nguồn state

Nếu UI cần nút “Có thể chỉnh sửa” tùy theo **rental.status** và **quyền user** đã ở Store:

```ts
export const selectCanEditSelectedRental = createSelector(
  selectSelectedRental,
  selectCurrentUserPermissions,
  (rental, permissions) =>
    rental !== null &&
    rental.status === 'active' &&
    permissions.canEditRentals
);
```

Hai selector input `selectSelectedRental` và `selectCurrentUserPermissions` được giả định đã có. Selector tổng hợp vẫn thuần vì nó **không gọi server xác minh quyền**. Kiểm tra quyền ở frontend chỉ phục vụ UI; backend vẫn phải kiểm tra authorization khi thực hiện thao tác.

## 13. Tránh selector quá nặng hoặc tạo object mới không cần thiết

Không gọi API trong selector không có nghĩa mọi phép tính CPU đều nên nhét vào đó. Một projector quá nặng có thể làm chậm change detection:

```ts
// Có thể hợp lệ về purity nhưng cần cân nhắc hiệu năng:
const selectSortedRentalsSlow = createSelector(
  selectPageItems,
  items => [...items]
    .sort((a, b) => a.id.localeCompare(b.id))
    .map(item => ({
      ...item,
      yearlyEstimateVnd:
        item.dailyRateVnd * item.days * 12
    }))
);
```

Nếu dữ liệu chỉ vài chục mục, việc tạo VM có thể phù hợp. Nếu có hàng chục nghìn bản ghi, hãy đo thời gian projector, kiểm tra input/reference, cân nhắc tính tổng ở backend (khi cần tổng toàn bộ tập phân trang), tiền xử lý một lần ở adapter hoặc dùng cơ chế phân trang/virtual scroll.

**Không đồng nghĩa “tối ưu” với “ghi trực tiếp vào state”:** mutate input để khỏi copy làm hỏng memoization và các consumer khác. Cần tối ưu ở cấu trúc dữ liệu, input selector, chiến lược cập nhật bất biến hoặc ranh giới tính toán phù hợp.

### Stable input quan trọng hơn số lần gọi select

Một reducer trả về object/mảng mới cho **mọi action không liên quan** có thể kích hoạt selector tính lại không cần thiết. Reducer nên trả state cũ nếu không có thay đổi thực. Ngược lại, khi state thật sự đổi, phải tạo reference mới; không mutate để mong selector tự phát hiện.

```ts
// Khi chọn lại cùng ID, không cần tạo state mới.
on(rentalSelected, (state, { id }) =>
  state.selectedId === id
    ? state
    : { ...state, selectedId: id }
);
```

Đoạn này giả định action `rentalSelected` và field `selectedId` của một feature khác đã được định nghĩa; đây là một minh họa độc lập về giữ reference ổn định, không phải phần bổ sung trực tiếp vào `RentalsState` ví dụ ở phần 4.

## 14. Kiểm thử selector bằng projector: không cần HTTP, không cần Angular

Vì selector thuần, có thể kiểm tra projector mà **không tạo TestBed hoặc backend giả**.

```ts
// rentals.selectors.spec.ts
import {
  selectPageTotalVnd,
  selectPageRentalCount,
  selectRentalsListVm
} from './rentals.selectors';
import { Rental } from './rentals.models';

describe('Rentals selectors', () => {
  const items: readonly Rental[] = [
    {
      id: 'R-105',
      dailyRateVnd: 120000,
      days: 2,
      status: 'active'
    },
    {
      id: 'R-106',
      dailyRateVnd: 50000,
      days: 1,
      status: 'active'
    }
  ];

  it('tính tổng từ dữ liệu đã có, không từ HTTP', () => {
    expect(selectPageTotalVnd.projector(items)).toBe(290000);
    expect(selectPageRentalCount.projector(items)).toBe(2);
  });

  it('không coi mảng rỗng khi loading là success rỗng', () => {
    const state: RentalsState = {
      ...initialRentalsState,
      query: { status: 'active', page: 2 },
      requestKey: 'active:page=2',
      status: 'loading'
    };

    const vm = selectRentalsListVm.projector(state, [], 0);
    expect(vm).toEqual({ kind: 'loading' });
  });

  it('giữ tổng backend, không thay bằng số phần tử trang', () => {
    const state: RentalsState = {
      ...initialRentalsState,
      query: { status: 'active', page: 2 },
      requestKey: 'active:page=2',
      status: 'success',
      totalCount: 42
    };

    const vm = selectRentalsListVm.projector(state, items, 290000);
    expect(vm.kind).toBe('ready');
    if (vm.kind !== 'ready') return;

    expect(vm.items.length).toBe(2);
    expect(vm.totalCount).toBe(42);
    expect(vm.pageTotalVnd).toBe(290000);
    expect(vm.isEmpty).toBe(false);
  });
});
```

Lưu ý rằng gọi `selector.projector(...)` **bỏ qua tầng memoization**. Đây là cách kiểm tra **đúng logic dẫn xuất**. Muốn kiểm tra khả năng sử dụng lại kết quả khi input không đổi, phải gọi **selector hoàn chỉnh** nhiều lần với state phù hợp (phần kế tiếp).

## 15. Kiểm thử memoization và đầu vào không bị mutate

### 15.1. Cùng input reference có thể tái sử dụng kết quả

```ts
it('giữ result reference với cùng root state và input', () => {
  const rental: Rental = {
    id: 'R-105',
    dailyRateVnd: 120000,
    days: 2,
    status: 'active'
  };

  const root = {
    rentals: {
      ...initialRentalsState,
      ids: [rental.id],
      entities: { [rental.id]: rental },
      query: { status: 'active' as const, page: 1 },
      requestKey: 'active:page=1',
      totalCount: 1,
      status: 'success' as const
    }
  };

  const first = selectRentalsListVm(root);
  const second = selectRentalsListVm(root);

  expect(second).toBe(first);
});
```

Test này xác nhận **kết quả selector được memoize khi giữ cùng state input**, không chứng minh selector chỉ chạy một lần trong mọi hoàn cảnh. Khi input reference đổi, NgRx có thể tính lại; khi cần cache nhiều selector theo khóa, chính sách cache là một vấn đề riêng.

### 15.2. Test sort không sửa mảng state đầu vào

```ts
it('sort không mutate mảng do Store cung cấp', () => {
  const items: readonly Rental[] = Object.freeze([
    {
      id: 'R-2',
      dailyRateVnd: 50000,
      days: 1,
      status: 'active'
    },
    {
      id: 'R-1',
      dailyRateVnd: 120000,
      days: 2,
      status: 'active'
    }
  ]);

  const result = selectSortedRentals.projector(items);

  expect(result.map(x => x.id)).toEqual(['R-1', 'R-2']);
  expect(items.map(x => x.id)).toEqual(['R-2', 'R-1']);
  expect(result).not.toBe(items);
});
```

`Object.freeze()` ở đây làm mảng đầu vào không thể bị `sort()`/`push()` trực tiếp; một selector sai sẽ gây lỗi trong các môi trường strict mode tương ứng. Nếu dữ liệu lồng sâu, cần thêm test nested immutability hoặc dùng NgRx runtime checks; đóng băng mảng một cấp **không** tự đóng băng tất cả object con.

### 15.3. Kiểm thử “không I/O” cần nhìn đúng ranh giới

Projector thuần không có quyền truy cập HTTP service nếu được định nghĩa chỉ từ các selector inputs. Nếu mã thực tế đã inject một repository vào selector factory, có thể tạo mock/spies để assert repository không được gọi, nhưng cách chắc chắn hơn là **không thiết kế dependency I/O trong module selector ngay từ đầu**.

Test `projector()` chỉ chứng minh logic với những input đã cung cấp; nếu vô tình dùng `Date.now()`, phép test có thể vẫn pass tại một thời điểm. Để bảo vệ purity lâu dài, kết hợp **review module imports**, ESLint rules, unit tests và runtime checks immutability của Store.

## 16. Kiểm thử end-to-end luồng action → HTTP → selector

Đừng kiểm thử HTTP bằng cách cố subscribe một selector. Hãy test ở **đúng tầng**:

1. Test selector thuần với state đã có: không cần API.
2. Test Effect/service với HTTP fake: request được tạo khi action load xảy ra.
3. Test reducer: action success chuyển state; response cũ không ghi đè query hiện hành.
4. Test component: đọc selector/Signal và dispatch đúng action khi có ý định của user.

### 16.1. HTTP request phát sinh từ Effect, không phải projector

Ví dụ kiểm tra tích hợp qua Store/Effects:

```ts
import { TestBed } from '@angular/core/testing';
import { provideHttpClient } from '@angular/common/http';
import {
  HttpTestingController,
  provideHttpClientTesting
} from '@angular/common/http/testing';
import { provideStore, Store } from '@ngrx/store';
import { provideEffects } from '@ngrx/effects';

describe('Rentals Store + Effects', () => {
  let store: Store;
  let httpMock: HttpTestingController;

  beforeEach(() => {
    TestBed.configureTestingModule({
      providers: [
        provideHttpClient(),
        provideHttpClientTesting(),
        provideStore({ rentals: rentalsReducer }),
        provideEffects(RentalsEffects)
      ]
    });
    store = TestBed.inject(Store);
    httpMock = TestBed.inject(HttpTestingController);
  });

  afterEach(() => httpMock.verify());

  it('chỉ HTTP khi dispatch load, không HTTP khi đọc selector', () => {
    const current = store.selectSignal(selectRentalsListVm);
    expect(current().kind).toBe('idle');

    // Đọc nhiều lần không phát sinh GET.
    current();
    current();
    httpMock.expectNone('/api/rentals');

    const query = { status: 'active' as const, page: 2 };
    store.dispatch(rentalsPageRequested({
      query,
      requestKey: rentalQueryKey(query)
    }));

    const request = httpMock.expectOne(req =>
      req.method === 'GET' &&
      req.url === '/api/rentals' &&
      req.params.get('status') === 'active' &&
      req.params.get('page') === '2'
    );
    request.flush({
      items: [
        {
          id: 'R-105',
          dailyRateVnd: 120000,
          days: 2,
          status: 'active'
        },
        {
          id: 'R-106',
          dailyRateVnd: 50000,
          days: 1,
          status: 'active'
        }
      ],
      totalCount: 42,
      page: 2
    });

    const vm = current();
    expect(vm.kind).toBe('ready');
    if (vm.kind !== 'ready') return;
    expect(vm.totalCount).toBe(42);
    expect(vm.pageTotalVnd).toBe(290000);

    // Đọc tiếp cũng không làm GET lần nữa.
    current();
    httpMock.expectNone('/api/rentals');
  });
});
```

Ví dụ này giả định toàn bộ class/action/selector ở các phần trước đã được import vào spec. Theo thiết lập cụ thể của phiên bản NgRx và Angular, đăng ký Effect có thể cần đồng bộ task khởi tạo trước khi assert request (chẳng hạn dùng `TestBed.tick()` ở testing setup hỗ trợ). Không thêm timeout thật chỉ để “đợi Effects”; dùng cơ chế đồng bộ dành cho phiên bản đang chạy.

Điều test quan trọng nhất: **chỉ dispatch load mới gây GET**. Selector dù được đọc nhiều lần cũng không được mở request mới.

### 16.2. Test request lỗi thời: trách nhiệm của Effect và reducer

```ts
it('bỏ kết quả cũ sau khi query thay đổi', () => {
  const firstQuery = { status: 'all' as const, page: 1 };
  const secondQuery = { status: 'active' as const, page: 1 };

  store.dispatch(rentalsPageRequested({
    query: firstQuery,
    requestKey: rentalQueryKey(firstQuery)
  }));
  const oldRequest = httpMock.expectOne(req =>
    req.url === '/api/rentals' &&
    req.params.get('status') === 'all'
  );

  store.dispatch(rentalsPageRequested({
    query: secondQuery,
    requestKey: rentalQueryKey(secondQuery)
  }));
  expect(oldRequest.cancelled).toBeTrue();

  httpMock.expectOne(req =>
    req.url === '/api/rentals' &&
    req.params.get('status') === 'active'
  ).flush({
    items: [{
      id: 'R-new',
      dailyRateVnd: 50000,
      days: 1,
      status: 'active'
    }],
    totalCount: 1,
    page: 1
  });

  // Selector đọc state mới, không có logic hủy request bên trong.
  const vm = store.selectSignal(selectRentalsListVm)();
  expect(vm.kind).toBe('ready');
  if (vm.kind !== 'ready') return;
  expect(vm.items.map(item => item.id)).toEqual(['R-new']);
});
```

Test ở đây chạy trong cùng `describe` của phần 16.1. `HttpTestingController` kiểm tra cancel của request HTTP cũ; không `flush()` một request đã bị hủy. Nếu muốn mô phỏng nguồn vẫn cố phát dữ liệu cũ sau khi unsubscribe, dùng fake API với `Subject` để test Effect. Reducer vẫn cần test guard key độc lập.

## 17. Những giới hạn của memoization và state

### 17.1. Khác nhau giữa “không phát emission” và “không chạy projector”

`store.select(selector)` có cơ chế phát những giá trị khác nhau theo so sánh phù hợp, còn `createSelector` memoize kết quả projector theo input. Chúng là **hai lớp tối ưu khác nhau**. Một selector trả object mới cho input đổi có thể khiến consumer nhận object khác; nếu cùng input giữ nguyên reference, kết quả memoized có thể tránh một emission không cần thiết.

Tuy nhiên, dù projector không chạy lại, HTTP **không tự được cache** bởi selector. Ngược lại, nếu projector chạy lại thì code vẫn phải đúng và không gây side effect.

### 17.2. Derived state hay dữ liệu nguồn?

| Giá trị | Có thể dẫn xuất từ Store hiện tại? | Quyết định |
| --- | --- | --- |
| Tổng tiền trên trang đã tải | Có, từ `items` | Selector |
| Số đơn trên trang đã tải | Có | Selector |
| Số đơn trên **mọi trang** | Không, nếu chỉ có một trang | Giữ `totalCount` từ backend |
| Trạng thái loading/error | Không suy ra từ `items=[]` | Store chứa status và error |
| Chữ “Đang thuê” từ status enum | Có | Selector/VM mapper nếu cần |
| Giá trị tồn kho mới nhất ở server | Không, nếu Store chưa có | Effect/API fetch rồi cập nhật Store |
| Quyền user do backend xác minh | Không, nếu chưa nạp | Auth/permission adapter và Store |
| Timestamp hiện tại | Không có trong state nếu chưa cấp Clock input | Clock service/Effect/Signal ngoài |

Không lưu nhiều bản writable của derived state vì sẽ cần đồng bộ thủ công. Đồng thời, không “tính” các dữ kiện mà backend có thẩm quyền nhưng Store chưa nhận.

### 17.3. Selector không quyết định khi nào tải lại

Một danh sách đã thành công có thể cũ sau khi user tạo đơn mới. Chính sách refresh phải được quyết định ở action/effect/facade:

- Sau action `rentalCreatedSucceeded`, dispatch `rentalsPageRequested` hoặc invalidate cache.
- Khi người dùng nhấn Refresh, dispatch một action refresh riêng.
- Nếu cache có TTL, kiểm tra thời hạn ở service/Effect dựa trên Clock được inject.
- Nếu route/query thay đổi, route owner phát action với request key mới.

Selector có thể cho biết dữ liệu đang `loading` hay `success`, nhưng không tự phát action để “sửa” tình trạng cũ. Nếu dùng một selector trong Effect để **đọc** state phục vụ quyết định tải, Effect vẫn là owner của side effect; selector đó vẫn phải thuần.

## 18. Dùng selector trong Effect: được phép đọc, không được biến nó thành Effect

Một Effect đôi khi cần biết state hiện tại trước khi gọi API, chẳng hạn bỏ yêu cầu load khi cache còn mới. Có thể kết hợp action với selector qua `concatLatestFrom()`:

```ts
import {
  Actions, concatLatestFrom, createEffect, ofType
} from '@ngrx/effects';
import { Store } from '@ngrx/store';
import {
  filter, map, switchMap, catchError, of
} from 'rxjs';

// Phác thảo: actions$, store, api đã được inject.
const loadIfNeeded$ = createEffect(() =>
  actions$.pipe(
    ofType(rentalsPageRequested),
    concatLatestFrom(() => store.select(selectRentalsFeature)),
    filter(([action, state]) =>
      state.status !== 'success' ||
      state.requestKey !== action.requestKey
    ),
    switchMap(([action]) =>
      api.getPage(action.query).pipe(
        map(page =>
          rentalsPageLoaded({
            requestKey: action.requestKey,
            page
          })
        ),
        catchError(() => of(
          rentalsPageFailed({
            requestKey: action.requestKey,
            message: 'Không tải được.'
          })
        ))
      )
    )
  )
);
```

Đoạn này chỉ **minh họa phối hợp Effect với selector**, chưa phải mã production cho mô hình reducer ở phần 5. Tại đó, action `rentalsPageRequested` được reducer xử lý **trước Effects**, đổi state sang `loading` ngay và xóa kết quả cũ; vì thế kiểm tra `state.status === 'success'` ở Effect **không còn thông tin cache trước action**. Muốn triển khai dedup/cache đúng, phải thiết kế action semantics và state cache nhất quán: có thể dùng action “Page Entered” không xóa cache, một selector cached page theo key, hoặc một facade kiểm tra trước khi dispatch. Không sao chép nguyên phác thảo này rồi mặc định đã có cache.

**Điểm cần học:** `concatLatestFrom()` chỉ cho Effect **đọc** một selector. Nó không cho phép projector của selector thực hiện GET. Việc HTTP vẫn nằm ở operator/adapter do Effect sở hữu, còn quyết định bỏ qua hay tải lại cần được kiểm thử theo hành vi reducer/action đã được thiết kế.

## 19. Các anti-pattern và cách sửa

| Anti-pattern | Vì sao sai? | Cách sửa |
| --- | --- | --- |
| Selector gọi `http.get().subscribe()` | Việc đọc state mở request không kiểm soát | Action + Effect + API adapter |
| Selector trả `http.get()` để component subscribe | HTTP cold, không có state loading/error và có thể GET trùng | Service/resource có owner, Effect đưa kết quả vào Store |
| Selector `store.dispatch(...)` | Vòng đọc–ghi, re-entrancy | Dispatch tại event handler/facade/Effect |
| Selector ghi `localStorage` | I/O, SSR không an toàn, replay làm ghi lại | Storage adapter/Effect |
| Selector gọi analytics | Log lặp khi projector được tính lại | Effect/service ở ranh giới event |
| Selector gọi `Date.now()` | Memoized result không tự đổi theo đồng hồ | Clock như input reactive |
| Selector dùng `Math.random()` | Không deterministic | ID generator ngoài reducer/selector, kết quả vào action |
| Projector chạy `items.sort()` | Mutate input Store | `[...items].sort(...)` |
| Selector phụ thuộc query nhưng gọi lại API của mọi trang | Sai ranh giới và tạo request thừa | Effect theo request key, cache theo key |
| Tạo selector factory mới trong mỗi render | Mất cache và thêm allocation | Tạo once theo ID/owner |
| Giữ `totalCount = items.length` | Sai khi phân trang | Dùng totalCount backend |
| Trả `[]` cho cả loading và error | UI hiểu sai nghĩa dữ liệu | Union idle/loading/success/error |
| Selector trực tiếp đọc Router snapshot | Input ẩn; route đổi nhưng memoization không biết | Route stream → action/query state |
| Cache nhiều khóa trong biến module của selector | Dễ rò bộ nhớ/dữ liệu người dùng | Cache ở service/store với ownership, TTL và partition |
| Tin rằng runtime checks bắt mọi purity violation | HTTP/clock trong projector có thể không bị phát hiện trực tiếp | Code review, test, kiến trúc module và lint |

## 20. Bài thực hành: dashboard đơn thuê có bộ lọc và cảnh báo

Một dashboard quản lý đơn thuê có URL:

```text
/rentals?status=active&page=2
```

Backend trả một trang:

```json
{
  "items": [
    {"id": "R-21", "dailyRateVnd": 80000, "days": 3, "status": "active"},
    {"id": "R-22", "dailyRateVnd": 50000, "days": 1, "status": "active"}
  ],
  "totalCount": 48,
  "page": 2
}
```

Màn hình có ba widget: bảng đơn thuê, tổng tiền **của trang**, và badge “Có đơn đang hoạt động”. Khi user chuyển bộ lọc từ active sang completed, GET cũ có thể trả sau GET mới. Một nút Refresh phải tải lại **cùng query**. Người dùng cũng có thể thay locale hiển thị tiền tệ.

**Yêu cầu:**

1. Định nghĩa state với danh sách rental, status load, error, query, request key và `totalCount` từ backend. Đừng tính totalCount bằng số item của trang.
2. Viết selector `selectRentalsOnPage`, `selectPageTotalVnd`, `selectHasActiveRentalOnPage`. Chúng chỉ tính từ state đã có; không gọi HTTP, Clock, storage hoặc dispatch.
3. Viết một selector VM trả các nhánh idle/loading/error/ready. Trong ready, giữ tổng backend 48 và tổng tiền của trang.
4. Thiết kế action load/success/fail và Effect gọi API. Dùng `switchMap` cho bộ lọc mới nhất; phân biệt request key của lần reload cùng query bằng `revision` hoặc `requestId` nếu có nhiều request chồng nhau.
5. Đưa locale như một input của phép format nếu chọn format ở selector, hoặc format trong Angular template bằng pipe với locale được cấu hình. Không gọi trực tiếp `navigator.language` trong projector.
6. Viết unit test projector với dữ liệu có sẵn; dùng `Object.freeze()` hoặc immutable data để phát hiện sort/mutation; viết test memoization qua selector hoàn chỉnh.
7. Viết integration test dùng `HttpTestingController` xác nhận **đọc selector không mở GET**; chỉ dispatch load mới tạo request. Test query A → B và error 503 rồi tiếp tục tải.

**Dữ kiện tự đối chiếu:** R-21 có `3 × 80.000 = 240.000 VND`; R-22 có `1 × 50.000 = 50.000 VND`. Tổng tiền của **trang đã tải** là **290.000 VND**, số đơn của trang là **2**, tổng số đơn theo bộ lọc backend là **48**, badge “Có đơn đang hoạt động” là **true**. Các giá trị này đều được dẫn xuất/đọc từ response đã có, nên **không có lý do mở thêm GET khi các widget đọc selector**. Nếu đổi trang, chỉ action/effect được phép quyết định request mới.

**Tình huống kiểm tra nâng cao:** Khi user chuyển sang `completed`, một response active cũ tới sau. Reducer nên chỉ chấp nhận result có request key hiện hành; selector không tự sửa state hoặc gọi API để “bù lại”. Khi user bấm Refresh hai lần cho cùng filter/page, key chỉ gồm filter/page không đủ phân biệt response theo lượt; hãy nêu rõ chính sách dedup/cancel/revision và test tương ứng.

## 21. Checklist khi review selector

1. **Có thể gọi projector trực tiếp với dữ liệu giả không?** Không cần inject API, Router, storage hay Clock.
2. **Projector có hoàn toàn đồng bộ không?** Không Promise, Observable HTTP hoặc `subscribe()` tạo mới bên trong.
3. **Có gây side effect không?** Không dispatch action, DOM, analytics, storage, console logging nghiệp vụ hay network.
4. **Có deterministic không?** Không tự đọc giờ, random, locale ẩn hoặc global mutable state.
5. **Có sửa state/action đầu vào không?** Không dùng `sort/splice/push` trên mảng Store; tạo bản sao nếu cần.
6. **Memoization có đúng input không?** Selector input phụ thuộc đầy đủ các giá trị dẫn xuất, gồm locale/permission/clock nếu có.
7. **Có tạo selector instance quá thường xuyên không?** Factory theo ID được tạo tại owner phù hợp, không ở template mỗi render.
8. **Derived data hay dữ kiện nguồn?** Tổng tiền trang tính từ items; tổng backend cần lưu từ API.
9. **Có phân biệt trạng thái bất đồng bộ?** Không suy loading/error từ `items=[]`.
10. **HTTP có owner rõ ràng?** Action/Effect/service đảm nhiệm tải, refresh, cancellation và lỗi.
11. **Có chống stale result?** Request key/revision và reducer guard khi cần, không để selector đi “sửa” response cũ.
12. **Có kiểm thử selector thuần?** Projector, memoization, immutable inputs và edge cases.
13. **Có kiểm thử request không trùng?** `HttpTestingController.expectNone()` khi chỉ đọc selector, `expectOne()` sau action load.
14. **Có tách quyền UI và quyền backend?** Selector chỉ tạo trạng thái render; authorization phải được xác minh khi API xử lý.
15. **Có xác minh version và API NgRx?** Dùng `createSelector()`/factory/selectSignal đúng phiên bản, không dựa vào props selector đã lỗi thời.

## Kết luận

Một **NgRx selector tốt không phải nơi làm việc**, mà là nơi **đọc và dẫn xuất giá trị đã có trong Store**. Hãy giữ projector thuần, đồng bộ, không mutate input và không gọi HTTP, storage, clock, analytics hoặc dispatch. Dùng `createSelector()` để kết hợp state và memoize phép tính; nhớ rằng **memoization không phải cache network** và không bảo đảm projector chỉ chạy một lần. Khi dữ liệu còn thiếu hoặc cần làm mới, component/facade phát action, Effect/service thực hiện I/O với chính sách hủy/lỗi rõ ràng, reducer cập nhật state, rồi selector cho UI nhìn một snapshot nhất quán. Tách đúng vai trò này giúp Angular Signals, RxJS và NgRx phối hợp ổn định, dễ kiểm thử, tránh request trùng và giữ trạng thái đáng tin cậy ngay cả khi route/filter đổi nhanh.

## Tài liệu tham khảo

- NgRx — [Store](https://ngrx.io/guide/store): các action, reducer thuần, selector thuần và state.
- NgRx — [Selectors](https://ngrx.io/guide/store/selectors): `createSelector()`, composition và memoization.
- NgRx — [Effects](https://ngrx.io/guide/effects): side effects, HTTP, cancellation và action kết quả.
- NgRx — [Selectors with props migration](https://ngrx.io/guide/migration/v12): chuyển sang selector factories.
- NgRx — [ESLint avoid-mapping-selectors](https://ngrx.io/guide/eslint-plugin/rules/avoid-mapping-selectors): đưa phép biến đổi thuần vào selector thay vì map trong component.
- Angular — [Signals](https://angular.dev/guide/signals): quản lý giá trị dẫn xuất và dependency tracking.
- Angular — [HTTP testing](https://angular.dev/guide/http/testing): `HttpTestingController` và kiểm tra request.
