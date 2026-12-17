# Không gọi HTTP, ghi storage hoặc lấy thời gian trực tiếp trong reducer

> **Chương:** Action và reducer  
> **Module:** `ANGULAR_REACTIVE_PROGRAMMING` — Tổ chức trạng thái và luồng sự kiện trong Angular với Signals, RxJS và NgRx. Kết hợp dữ liệu đồng bộ và bất đồng bộ, kiểm soát đăng ký, hủy yêu cầu cũ và kiểm thử các chuyển đổi trạng thái.

Một reducer NgRx nhận trạng thái hiện tại và action để tính trạng thái tiếp theo. Nếu ngay trong reducer ta gọi `HttpClient`, ghi `localStorage` hoặc đọc `Date.now()`, việc tính state không còn chỉ phụ thuộc vào hai tham số đầu vào. Cùng một chuỗi action có thể tạo kết quả khác nhau, gây thêm HTTP request, ghi lại dữ liệu cũ vào storage hoặc làm hỏng khả năng kiểm thử và phát lại lịch sử trạng thái.

**Nguyên tắc:** reducer là **hàm thuần và đồng bộ**: với cùng state/action, nó trả cùng state tiếp theo và **không gây tác động ra bên ngoài**. HTTP, browser storage, đồng hồ, định danh ngẫu nhiên, analytics và thao tác với môi trường được thực hiện ở **ranh giới có quản lý** như NgRx Effects, service hoặc adapter. Kết quả quan trọng của tác động đó được đưa về reducer qua **một action mới mang dữ liệu rõ ràng**.

Bài này dùng màn hình quản lý đơn thuê: người dùng chọn bộ lọc, ứng dụng tải danh sách qua HTTP, ghi thời điểm tải thành công và lưu tùy chọn giao diện. Ta sẽ cố ý viết mã sai, chuyển các side effect sang Effects/adapter, giải thích lựa chọn toán tử RxJS, chống response lỗi thời và kiểm thử tính xác định của reducer. Đây là kỹ thuật nền tảng để tổ chức trạng thái đồng bộ/bất đồng bộ bằng **Signals, RxJS và NgRx**.

## 1. Reducer thuần nghĩa là gì?

Trong NgRx Store, mô hình rút gọn là:

```ts
type Reducer<State, Action> =
  (previousState: State, action: Action) => State;
```

Hai tính chất cần giữ:

1. **Deterministic:** với cùng giá trị `previousState` và `action`, reducer tạo kết quả tương đương, không phụ thuộc đồng hồ, mạng, trình duyệt hoặc hệ thống tập tin.
2. **Không side effect:** reducer không gửi HTTP, ghi storage, tạo timer, thao tác DOM, dispatch thêm action hoặc mutate tham số đầu vào.

```mermaid
flowchart LR
    UI[Component / Router / User event] --> A[Action: Load Requested]
    A --> R[Reducer thuần]
    R --> S[State: loading]
    A --> E[NgRx Effect]
    E --> API[HTTP / Clock / Storage adapter]
    API --> E
    E --> B[Action: Load Succeeded / Failed]
    B --> R
    S --> SEL[Selector / selectSignal]
    SEL --> UI
```

Reducer **được phép xử lý dữ liệu**: lọc mảng, cộng số, tạo object mới, kiểm tra điều kiện, đổi status và chọn ID. Không phải mọi câu lệnh có độ phức tạp cao đều là side effect. Ranh giới nằm ở việc reducer có truy cập **thế giới bên ngoài những tham số của nó** hay không.

| Thao tác | Trong reducer? | Lý do |
| --- | --- | --- |
| `state.items.filter(...)` rồi trả state mới | Có | Biến đổi dữ liệu thuần |
| Kiểm tra `action.requestKey === state.requestKey` | Có | Điều kiện từ đầu vào |
| Tính tổng từ `state.items` | Có, nhưng thường ưu tiên selector | Tính toán xác định |
| `this.http.get(...).subscribe()` | **Không** | Gửi request, bất đồng bộ và có vòng đời subscription |
| `localStorage.setItem(...)` | **Không** | Ghi trạng thái bên ngoài |
| `Date.now()`, `new Date()` để tạo timestamp | **Không** | Đọc đồng hồ thay đổi theo thời gian |
| `crypto.randomUUID()`, `Math.random()` | **Không** | Tạo kết quả bất định |
| `console.log(...)`, analytics event | Không nên | Tác động bên ngoài, lặp khi replay |
| `return { ...state, updatedAtIso: action.updatedAtIso }` | Có | Timestamp đã trở thành input của action |

**Nguyên tắc phát lại:** Giả sử DevTools replay chuỗi action `A1, A2, A3` trên cùng initial state. Nếu reducer chỉ dùng action/state, có thể tính lại cùng lịch sử. Nếu reducer tự gọi đồng hồ, lần replay sẽ cho thời điểm khác; nếu reducer tự gửi HTTP, replay có thể tạo thêm request hoặc tác động nghiệp vụ không mong muốn.

## 2. Ba anti-pattern trọng tâm

### 2.1. Gọi HTTP ngay trong reducer

```ts
// CỐ Ý SAI — ví dụ khái niệm.
const brokenReducer = createReducer(
  initialState,
  on(rentalsLoadRequested, (state, { requestKey }) => {
    http.get('/api/rentals', {
      params: { filter: requestKey }
    }).subscribe(result => {
      // Không có một luồng cập nhật state hợp lệ từ callback này.
      console.log(result);
    });
    return { ...state, status: 'loading' };
  })
);
```

Ở đây `http`, `createReducer`, action và state được giả định đã có; đoạn mã chỉ để chỉ ra lỗi thiết kế, **không** phải một reducer hoàn chỉnh có thể đăng ký.

Những vấn đề phát sinh:

- Reducer trả state **đồng bộ**, nhưng HTTP phát sau đó; callback không thể “trả thêm một state” cho lần gọi reducer đã kết thúc.
- NgRx không sở hữu subscription do reducer tự tạo, vì vậy việc người dùng chuyển bộ lọc không tự hủy request cũ.
- Nếu reducer được chạy lại để debug/replay, yêu cầu mạng có thể được gửi lại.
- Không có nơi rõ ràng để biểu diễn `success/error/cancelled` thành những action có thể ghi log và kiểm thử.

**Sửa:** reducer chỉ chuyển trạng thái sang `loading`; Effect nghe `rentalsLoadRequested`, gọi API và dispatch `rentalsLoadSucceeded`/`rentalsLoadFailed`.

### 2.2. Ghi storage ngay trong reducer

```ts
// CỐ Ý SAI — reducer có side effect ghi browser storage.
on(preferencesUpdated, (state, { preferences }) => {
  localStorage.setItem(
    'rental-preferences',
    JSON.stringify(preferences)
  );
  return { ...state, preferences };
});
```

Mã này vừa tạo tác động ngoài state, vừa có rủi ro khi chạy **Angular SSR** (không có `window.localStorage`), trong chế độ riêng tư hạn chế storage hoặc khi trình duyệt báo `QuotaExceededError`. Replay action cũng có thể ghi lại một snapshot cũ đè lên storage thực.

**Sửa:** reducer cập nhật `preferences` thuần. Một Effect hoặc application service sở hữu thao tác ghi storage, thông qua adapter có thể thay trong unit test. Khi chạy SSR, dùng provider phù hợp cho browser/server hoặc chỉ kích hoạt thao tác browser sau ranh giới rendering thích hợp.

### 2.3. Tự lấy thời gian trong reducer

```ts
// CỐ Ý SAI — timestamp phụ thuộc thời điểm reducer chạy.
on(rentalsLoadSucceeded, (state, { items }) => ({
  ...state,
  items,
  fetchedAtIso: new Date().toISOString()
}));
```

Ngay cả khi kết quả là **chuỗi ISO có thể serialize**, reducer vẫn không xác định: cùng state/action chạy vào hai thời điểm sẽ sinh hai timestamp khác nhau. Runtime check về serializability có thể **không** bắt lỗi này, vì string là dữ liệu thuần.

**Sửa:** một `Clock` adapter đọc thời gian ở ranh giới Effect, rồi tạo action:

```ts
rentalsLoadSucceeded({
  requestKey: 'active',
  items,
  fetchedAtIso: clock.nowIso()
});
```

Reducer chỉ gán `action.fetchedAtIso`. Khi replay action, mốc thời gian giữ nguyên. Nếu timestamp có ý nghĩa pháp lý hoặc dùng để tính giá thanh toán, **server** nên là nguồn xác nhận thay vì đồng hồ client; ranh giới clock ở Effect chỉ minh họa thời điểm client nhận dữ liệu.

## 3. Đặt HTTP, storage và thời gian ở đâu?

| Nhu cầu | Nơi phù hợp | Kết quả về Store |
| --- | --- | --- |
| GET dữ liệu khi người dùng chọn bộ lọc | NgRx Effect + HTTP repository | Action success/error mang dữ liệu thuần |
| POST/PUT/DELETE khi người dùng xác nhận | Effect/application service theo semantics nghiệp vụ | Action succeeded/failed, ID và metadata |
| Lưu tùy chọn UI vào browser storage | Effect hoặc service sau state change | Thường không cần action mới khi ghi thành công; có thể dispatch lỗi nếu nghiệp vụ quan tâm |
| Khôi phục tùy chọn từ storage | Effect/khởi tạo ứng dụng qua adapter | Action hydrated/default/error |
| Ghi thời điểm client nhận response | Effect dùng `Clock` injection token | Action chứa ISO string/epoch number |
| Đồng hồ liên tục/tick để tính countdown | Timer/Clock service phát sự kiện | Action `clockTicked({ nowMs })` hoặc Signal riêng |
| Focus input/scroll view | Component/dedicated UI adapter | Không cần lưu DOM object vào Store |
| Tính tổng tiền, số bản ghi từ state | Selector / `computed()` | Không tạo side effect, không thêm state ghi được |

**Không phải mọi side effect buộc phải là NgRx Effect.** Một component có thể gọi API qua facade/service nếu tính năng nhỏ và ownership rõ. NgRx Effects đặc biệt hữu ích khi sự kiện được phát qua Store và nhiều consumer cần cùng kết quả. Quy tắc không đổi là: **đừng làm side effect bên trong reducer**.

## 4. Mô hình dữ liệu và action cho màn hình đơn thuê

Giả sử dashboard có hai bộ lọc `'all'` và `'active'`. API trả danh sách đơn thuê với giá theo ngày và số ngày. Thời điểm tải thành công được lưu dưới dạng ISO string do Effect cung cấp.

```ts
// rentals.models.ts
export type RentalQueryKey = 'all' | 'active';

export interface Rental {
  readonly id: string;
  readonly dailyRateVnd: number;
  readonly days: number;
}

export type LoadStatus = 'idle' | 'loading' | 'success' | 'error';

export interface RentalsState {
  readonly requestKey: RentalQueryKey | null;
  readonly items: readonly Rental[];
  readonly selectedId: string | null;
  readonly status: LoadStatus;
  readonly errorMessage: string | null;
  readonly fetchedAtIso: string | null;
}

export const initialRentalsState: RentalsState = {
  requestKey: null,
  items: [],
  selectedId: null,
  status: 'idle',
  errorMessage: null,
  fetchedAtIso: null
};
```

Các action diễn đạt **sự kiện**; reducer không cần biết ai gọi HTTP hoặc đồng hồ:

```ts
// rentals.actions.ts
import { createAction, props } from '@ngrx/store';
import { Rental, RentalQueryKey } from './rentals.models';

export const rentalsLoadRequested = createAction(
  '[Rentals Page] Load Requested',
  props<{ requestKey: RentalQueryKey }>()
);

export const rentalsLoadSucceeded = createAction(
  '[Rentals API] Load Succeeded',
  props<{
    requestKey: RentalQueryKey;
    items: readonly Rental[];
    fetchedAtIso: string;
  }>()
);

export const rentalsLoadFailed = createAction(
  '[Rentals API] Load Failed',
  props<{
    requestKey: RentalQueryKey;
    message: string;
  }>()
);

export const rentalSelected = createAction(
  '[Rentals Page] Rental Selected',
  props<{ id: string | null }>()
);
```

**Tại sao action success có cả `requestKey`?** Người dùng có thể chuyển từ bộ lọc `all` sang `active` khi request `all` chưa hoàn thành. Kết quả HTTP cũ không còn là dữ liệu màn hình hiện hành. Reducer có thể kiểm tra `requestKey` và **bỏ result không khớp**, kể cả khi nguồn bất đồng bộ khác không tuân theo cùng `switchMap`.

**Tại sao action success có `fetchedAtIso`?** Bởi thời gian là thông tin từ ranh giới ngoài, không phải một phép tính thuần từ rental. Cùng action sẽ tạo cùng state khi replay; không tạo timestamp mới lúc reducer chạy.

## 5. Reducer chỉ xử lý state và action

```ts
// rentals.reducer.ts
import { createReducer, on } from '@ngrx/store';
import {
  initialRentalsState
} from './rentals.models';
import {
  rentalSelected,
  rentalsLoadFailed,
  rentalsLoadRequested,
  rentalsLoadSucceeded
} from './rentals.actions';

export const rentalsReducer = createReducer(
  initialRentalsState,

  on(rentalsLoadRequested, (state, { requestKey }) => ({
    ...state,
    requestKey,
    items: [],               // Chính sách: bỏ dữ liệu query cũ.
    selectedId: null,
    status: 'loading' as const,
    errorMessage: null,
    fetchedAtIso: null
  })),

  on(rentalsLoadSucceeded, (
    state,
    { requestKey, items, fetchedAtIso }
  ) => {
    // Không nhận kết quả lỗi thời từ query trước.
    if (state.requestKey !== requestKey) return state;

    return {
      ...state,
      items: [...items],
      status: 'success' as const,
      errorMessage: null,
      fetchedAtIso
    };
  }),

  on(rentalsLoadFailed, (state, { requestKey, message }) => {
    if (state.requestKey !== requestKey) return state;
    return {
      ...state,
      items: [],
      status: 'error' as const,
      errorMessage: message,
      fetchedAtIso: null
    };
  }),

  on(rentalSelected, (state, { id }) => {
    if (id !== null &&
        !state.items.some(rental => rental.id === id)) {
      return state;
    }
    return state.selectedId === id
      ? state
      : { ...state, selectedId: id };
  })
);
```

Trong cả bốn nhánh, reducer:

- Không import `HttpClient`, `localStorage`, `Date`, `NgZone` hay lớp infrastructure nào.
- Không gọi `subscribe()`, không gọi `dispatch()` và không truy cập biến toàn cục.
- Không sửa trực tiếp `state.items` hoặc payload action; nó tạo state mới khi có thay đổi.
- Coi `requestKey` là điều kiện nhất quán của dữ liệu. Request cũ có thể đã đến server, nhưng reducer không nhận result cũ khi key đã đổi.
- Gán timestamp **đã có trong action**, chứ không lấy giờ máy tại thời điểm reducer chạy.

Chính sách xóa `items` khi loading làm ví dụ dễ hiểu: UI không hiển thị danh sách của query cũ dưới tiêu đề query mới. Với yêu cầu **stale-while-revalidate**, có thể giữ dữ liệu cũ nhưng cần lưu key của snapshot và hiển thị trạng thái refreshing rõ ràng, không giả vờ dữ liệu cũ thuộc request mới.

### Selector là nơi tính dữ liệu dẫn xuất

```ts
// rentals.selectors.ts
import {
  createFeatureSelector,
  createSelector
} from '@ngrx/store';
import { RentalsState } from './rentals.models';

export const selectRentalsState =
  createFeatureSelector<RentalsState>('rentals');

export const selectRentals = createSelector(
  selectRentalsState,
  state => state.items
);

export const selectRentalsTotalVnd = createSelector(
  selectRentals,
  items => items.reduce(
    (sum, rental) =>
      sum + rental.dailyRateVnd * rental.days,
    0
  )
);

export const selectSelectedRental = createSelector(
  selectRentalsState,
  state =>
    state.items.find(item => item.id === state.selectedId) ?? null
);

export const selectRentalsStatus = createSelector(
  selectRentalsState,
  state => state.status
);
```

Không lưu đồng thời `items` và một writable `totalVnd` nếu tổng đã tính được từ items. Selector cũng phải thuần: **đừng gọi `Date.now()` ngay trong selector** rồi mong nó tự cập nhật khi đồng hồ trôi; memoization chỉ theo dependency Store mà selector đọc.

## 6. HTTP thuộc về API adapter và NgRx Effect

### 6.1. API service trả Observable, không tự dispatch

```ts
// rentals.api.ts
import { Injectable, inject } from '@angular/core';
import { HttpClient } from '@angular/common/http';
import { Observable } from 'rxjs';
import {
  Rental, RentalQueryKey
} from './rentals.models';

@Injectable({ providedIn: 'root' })
export class RentalsApi {
  private readonly http = inject(HttpClient);

  list(
    requestKey: RentalQueryKey
  ): Observable<readonly Rental[]> {
    return this.http.get<readonly Rental[]>(
      '/api/rentals',
      { params: { status: requestKey } }
    );
  }
}
```

Đây là **API minh họa**: server chấp nhận `status=all` hoặc `status=active` và trả thẳng mảng `Rental[]`. Ứng dụng thật có thể dùng DTO và mã trạng thái khác; khi đó adapter phải map/validate JSON. Generic `get<Rental[]>()` của TypeScript **không tự xác minh payload runtime**.

### 6.2. Clock port làm nguồn thời gian có thể thay thế

```ts
// clock.ts
import { InjectionToken } from '@angular/core';

export interface Clock {
  nowIso(): string;
}

export const CLOCK = new InjectionToken<Clock>(
  'Rental Clock',
  {
    providedIn: 'root',
    factory: () => ({
      nowIso: () => new Date().toISOString()
    })
  }
);
```

Trong factory, ta **tạo hàm đọc thời gian**, không tạo một timestamp cố định tại thời điểm khởi động ứng dụng. Mỗi lần Effect cần ghi nhận thời điểm response, nó gọi `clock.nowIso()`. Trong test, thay CLOCK bằng fake có giá trị định trước.

Nếu timestamp phải phản ánh **thời gian tạo đơn trên server**, hãy lấy từ HTTP response được backend xác nhận; clock phía client chỉ phù hợp cho mốc “client nhận dữ liệu” hoặc hoạt động UI không cần thời gian có thẩm quyền.

### 6.3. Effect gửi request và đưa kết quả về action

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
import { CLOCK } from './clock';
import {
  rentalsLoadFailed,
  rentalsLoadRequested,
  rentalsLoadSucceeded
} from './rentals.actions';

@Injectable()
export class RentalsEffects {
  private readonly actions$ = inject(Actions);
  private readonly api = inject(RentalsApi);
  private readonly clock = inject(CLOCK);

  readonly load$ = createEffect(() =>
    this.actions$.pipe(
      ofType(rentalsLoadRequested),
      switchMap(({ requestKey }) =>
        this.api.list(requestKey).pipe(
          map(items =>
            rentalsLoadSucceeded({
              requestKey,
              items,
              fetchedAtIso: this.clock.nowIso()
            })
          ),
          catchError(() => of(
            rentalsLoadFailed({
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

Hành vi ở từng bước:

1. UI dispatch `rentalsLoadRequested({ requestKey: 'all' })`.
2. Reducer chuyển state sang `loading` ngay, đồng bộ với action.
3. Effect nhận action từ stream `Actions` và subscribe GET tương ứng.
4. Nếu user đổi sang `active` trong khi GET cũ còn chờ, `switchMap` unsubscribe inner GET `all`, rồi subscribe GET `active`. Với `HttpClient`, unsubscribe khi request còn chờ thường hủy ở client.
5. Khi GET mới thành công, Effect đọc đồng hồ và tạo **action success thuần** với items + request key + ISO timestamp.
6. Reducer nhận action success, kiểm tra key, cập nhật dữ liệu đồng bộ; selector/Signal phát view mới.
7. Nếu GET lỗi, `catchError` **nằm trong** inner observable để stream `Actions` tiếp tục nghe yêu cầu lần sau.

**Lưu ý quan trọng về cancellation:** unsubscribe ở client không chứng minh backend đã dừng xử lý. Với GET phục vụ màn hình, bỏ kết quả cũ thường phù hợp. Với POST tạo đơn, gửi thanh toán hoặc sửa dữ liệu, `switchMap` có thể bỏ việc theo dõi response nhưng **server vẫn có thể xử lý mutation đã nhận**; không dùng nó để tự “hủy giao dịch” mà chưa có hợp đồng backend/idempotency.

## 7. Chọn toán tử RxJS theo ý nghĩa hành động

Việc chuyển HTTP ra khỏi reducer chưa đủ; Effect còn phải **giữ đúng semantics khi nhiều action liên tiếp**.

| Toán tử | Hành vi với action mới | Thường phù hợp | Rủi ro khi dùng sai |
| --- | --- | --- | --- |
| `switchMap` | Hủy subscription cũ, dùng request mới | Lọc/tìm kiếm/đổi route: chỉ dữ liệu mới nhất | Không phù hợp làm cơ chế hủy mutation server đã gửi |
| `exhaustMap` | Bỏ action mới khi request đang chạy | Một thao tác submit mà muốn chặn bấm lặp | Có thể bỏ ý định mới cần được xử lý |
| `concatMap` | Xếp hàng và chạy từng request theo thứ tự | Thao tác cần giữ thứ tự | Hàng đợi dài nếu action phát nhiều |
| `mergeMap` | Cho nhiều request cùng chạy | Tác vụ độc lập hoặc nhiều khóa riêng | Response có thể về không theo thứ tự |

Ví dụ với sự kiện **tìm kiếm dữ liệu mới nhất**, dùng `switchMap` như Effect ở phần 6. Với nút **tạo đơn thuê** có thể bị bấm hai lần, dùng `exhaustMap` chỉ khi nghiệp vụ cho phép bỏ lần bấm thứ hai trong lúc request đầu đang chạy. Dù vậy, chống giao dịch trùng quan trọng phải có **idempotency key** hoặc chính sách server-side; không chỉ dựa vào client.

### Sai vị trí catchError có thể làm Effect ngừng nghe

```ts
// Phác thảo SAI: bắt lỗi ở ngoài toàn bộ chuỗi.
actions$.pipe(
  ofType(rentalsLoadRequested),
  switchMap(({ requestKey }) => api.list(requestKey)),
  catchError(() => of(rentalsLoadFailed({
    requestKey: 'all',
    message: 'Không tải được.'
  })))
);
```

Khi outer stream lỗi, `catchError` ở cuối có thể thay toàn bộ stream bằng một Observable phát một lần rồi complete. Những action load về sau không được xử lý như ý định ban đầu. Giải pháp: **bắt lỗi ở trong** inner stream được tạo bởi `switchMap`, giữ outer `Actions` sống.

### Cùng một action có thể được nhiều nơi xử lý

Nếu hai component cùng dispatch `rentalsLoadRequested({ requestKey: 'active' })`, hai action là hai sự kiện, không có “dedup miễn phí” chỉ vì dùng NgRx. Với `switchMap`, request đầu có thể bị hủy và request thứ hai mở lại; nếu đã thành công, Effect cũng có thể gọi lại dữ liệu. Khi muốn cache/dedup, đặt ownership rõ cho hành động load, dùng request key và kiểm tra cache/status ở facade/Effect theo chính sách sản phẩm. **Reducer không gọi HTTP để tự xử lý chuyện trùng này**.

## 8. Storage: reducer giữ preference, adapter làm công việc IO

Ví dụ người dùng chọn giao diện sáng/tối và số bản ghi mỗi trang. Đây là state người dùng cần khôi phục giữa các lần mở ứng dụng, nhưng ghi `localStorage` không thuộc reducer.

### 8.1. State và action preference thuần

```ts
// preferences.models.ts
export interface Preferences {
  readonly theme: 'light' | 'dark';
  readonly pageSize: 10 | 20 | 50;
}

export const defaultPreferences: Preferences = {
  theme: 'light',
  pageSize: 20
};
```

```ts
// preferences.actions.ts
import { createAction, props } from '@ngrx/store';
import { Preferences } from './preferences.models';

export const preferencesHydrationRequested = createAction(
  '[App] Preferences Hydration Requested'
);

export const preferencesHydrated = createAction(
  '[Storage API] Preferences Hydrated',
  props<{ preferences: Preferences }>()
);

export const preferencesHydrationFailed = createAction(
  '[Storage API] Preferences Hydration Failed'
);

export const preferencesUpdated = createAction(
  '[Settings Page] Preferences Updated',
  props<{ preferences: Preferences }>()
);
```

```ts
// preferences.reducer.ts
import { createReducer, on } from '@ngrx/store';
import { defaultPreferences } from './preferences.models';
import {
  preferencesHydrated,
  preferencesUpdated
} from './preferences.actions';

export const preferencesReducer = createReducer(
  defaultPreferences,
  on(preferencesHydrated, (_state, { preferences }) => ({
    ...preferences
  })),
  on(preferencesUpdated, (_state, { preferences }) => ({
    ...preferences
  }))
);
```

Reducer không biết dữ liệu `preferencesHydrated` đến từ storage, server hay một test. Nó chỉ nhận payload đã được kiểm tra và thay state. Trong ví dụ này `preferencesHydrationFailed` giữ nguyên default, nên reducer không cần một nhánh đổi state; nếu UI phải báo lỗi khôi phục, hãy thêm một slice trạng thái hydration riêng thay vì nuốt lỗi.

### 8.2. Storage port để có thể mock và chạy SSR

```ts
// preferences-storage.ts
import {
  InjectionToken, PLATFORM_ID, inject
} from '@angular/core';
import { isPlatformBrowser } from '@angular/common';
import { Preferences } from './preferences.models';

export interface PreferencesStorage {
  read(): Preferences | null;
  write(preferences: Preferences): void;
}

class BrowserPreferencesStorage implements PreferencesStorage {
  read(): Preferences | null {
    const raw = window.localStorage.getItem('rental:prefs:v1');
    if (raw === null) return null;

    const parsed: unknown = JSON.parse(raw);
    if (parsed === null ||
        typeof parsed !== 'object' ||
        Array.isArray(parsed)) {
      throw new Error('Storage preferences phải là object.');
    }

    const value = parsed as Record<string, unknown>;
    const theme = value['theme'];
    const pageSize = value['pageSize'];
    if ((theme !== 'light' && theme !== 'dark') ||
        (pageSize !== 10 && pageSize !== 20 && pageSize !== 50)) {
      throw new Error('Storage preferences sai schema.');
    }
    return { theme, pageSize };
  }

  write(preferences: Preferences): void {
    window.localStorage.setItem(
      'rental:prefs:v1',
      JSON.stringify(preferences)
    );
  }
}

class ServerPreferencesStorage implements PreferencesStorage {
  read(): Preferences | null {
    return null;
  }

  write(_preferences: Preferences): void {
    // Không ghi vào storage dùng chung giữa các SSR requests.
  }
}

export const PREFERENCES_STORAGE =
  new InjectionToken<PreferencesStorage>(
    'Preferences Storage',
    {
      providedIn: 'root',
      factory: () => isPlatformBrowser(inject(PLATFORM_ID))
        ? new BrowserPreferencesStorage()
        : new ServerPreferencesStorage()
    }
  );
```

Ví dụ trên dùng `isPlatformBrowser` ở **factory** để minh họa cách không truy cập `window` trên server; trong ứng dụng SSR phức tạp, Angular khuyến khích **provider riêng cho từng platform** ở ranh giới bootstrap. Không đưa `localStorage` vào top-level module hoặc vào initial state factory chạy trên server.

**Storage không hoàn toàn đáng tin cậy:** JSON có thể bị thay đổi, phiên bản cũ có thể thiếu field, hoặc browser không cho đọc/ghi. Adapter xác minh schema khi đọc và có key version `v1`. Việc `JSON.parse()` hoặc `setItem()` có thể ném lỗi sẽ được Effect bắt và xử lý.

**Không lưu bí mật** như access token, mật khẩu hay dữ liệu cá nhân không cần thiết trong localStorage chỉ vì nó thuận tiện. Nếu phải lưu trạng thái người dùng, xác định vòng đời logout/account switch, partition dữ liệu và kiểm soát rủi ro bảo mật.

### 8.3. Effect khôi phục dữ liệu và Effect ghi khi người dùng cập nhật

```ts
// preferences.effects.ts
import {
  ErrorHandler, Injectable, inject
} from '@angular/core';
import {
  Actions, createEffect, ofType
} from '@ngrx/effects';
import { Store } from '@ngrx/store';
import {
  catchError, concatMap, defer, exhaustMap,
  map, of, take, tap
} from 'rxjs';
import {
  PREFERENCES_STORAGE
} from './preferences-storage';
import {
  defaultPreferences
} from './preferences.models';
import {
  preferencesHydrationFailed,
  preferencesHydrationRequested,
  preferencesHydrated,
  preferencesUpdated
} from './preferences.actions';
import { selectPreferences } from './preferences.selectors';

@Injectable()
export class PreferencesEffects {
  private readonly actions$ = inject(Actions);
  private readonly store = inject(Store);
  private readonly storage = inject(PREFERENCES_STORAGE);
  private readonly errors = inject(ErrorHandler);

  // Thực hiện read đúng lúc action hydration được dispatch.
  readonly hydrate$ = createEffect(() =>
    this.actions$.pipe(
      ofType(preferencesHydrationRequested),
      exhaustMap(() =>
        defer(() => of(this.storage.read())).pipe(
          map(preferences =>
            preferencesHydrated({
              preferences: preferences ?? defaultPreferences
            })
          ),
          catchError(() => of(preferencesHydrationFailed()))
        )
      )
    )
  );

  // Action đã được reduce; đọc snapshot preference hiện hành.
  readonly persist$ = createEffect(() =>
    this.actions$.pipe(
      ofType(preferencesUpdated),
      concatMap(() =>
        this.store.select(selectPreferences).pipe(
          take(1),
          tap(preferences => {
            try {
              this.storage.write(preferences);
            } catch (error) {
              this.errors.handleError(error);
            }
          })
        )
      )
    ),
    { dispatch: false }
  );
}
```

Để đoạn Effect trên hoạt động, selector là:

```ts
// preferences.selectors.ts
import { createFeatureSelector } from '@ngrx/store';
import { Preferences } from './preferences.models';

export const selectPreferences =
  createFeatureSelector<Preferences>('preferences');
```

**Tại sao hai Effects khác nhau?**

- `hydrate$` **đọc storage**, phát action `preferencesHydrated` hoặc `preferencesHydrationFailed`. Reducer không tự đọc storage.
- `persist$` chạy sau một action chỉnh preference, đọc state hiện hành và **ghi storage**. Vì không tạo action kết quả, nó được khai báo `{ dispatch: false }` để NgRx không hiểu emission Preferences là action mới.
- `exhaustMap` ở `hydrate$` bỏ các yêu cầu hydration lặp đang chồng nhau; với storage đọc đồng bộ, nhánh thường hoàn tất nhanh. Nếu hydration có request thực sự bất đồng bộ, cần đánh giá lại semantics.
- `concatMap` ở `persist$` cho các thao tác ghi theo thứ tự action; storage ví dụ đồng bộ. Với autosave tần suất cao hoặc backend persistence bất đồng bộ, cần chính sách debounce, giới hạn ghi và retry rõ ràng.
- `try/catch` giữ một lỗi ghi storage thông thường không tự làm hỏng luồng Effect. Ứng dụng có thể dispatch action báo lỗi hoặc hiển thị cảnh báo “tùy chọn chưa được lưu” khi cần; `ErrorHandler` ở đây chỉ đại diện cho reporting.

**Ranh giới quan trọng khi khởi tạo:** mã ví dụ **không tự dispatch** `preferencesHydrationRequested`. Ứng dụng phải phát action vào lúc phù hợp, chẳng hạn từ một bootstrap/feature-init owner trên browser. Nếu người dùng được phép chỉnh preferences **trước khi hydration hoàn tất**, action hydrated đến muộn có thể ghi đè lựa chọn mới; cần khóa UI đến khi khôi phục xong hoặc có guard/version để không ghi đè bản chỉnh gần hơn. Không đặt `localStorage.getItem()` vào reducer để né bài toán vòng đời đó.

## 9. Thời gian là dữ kiện từ bên ngoài, không phải phép tính của reducer

### 9.1. Client-received timestamp và server-authoritative timestamp

Có ít nhất ba loại thời điểm:

| Loại | Nguồn nên dùng | Mục đích |
| --- | --- | --- |
| **Nhận response tại client** | Clock tại Effect | Debug UI, thông báo “cập nhật gần nhất” |
| **Tạo/thanh toán/duyệt đơn có giá trị pháp lý** | Backend/database | Quyền, tranh chấp, hóa đơn, quy tắc kinh doanh |
| **Đồng hồ hiển thị đang đếm ngược** | Clock stream / timer ở tầng UI | Cập nhật theo thời gian trôi |

Đừng lấy `Date.now()` trong reducer để “lấy mốc thực” khi timestamp từ server đã được trả trong API. Nếu backend trả `createdAtIso`, mapper chuyển thành dữ liệu thuần và Effect dispatch action success chứa field đó; reducer chỉ lưu.

### 9.2. Tạo ID hoặc thời gian trước khi dispatch

```ts
// Application service/Effect có thể tạo ID và thời điểm
// thông qua các port, rồi dispatch action với dữ liệu rõ ràng.
export interface NewDraftMetadata {
  readonly id: string;
  readonly createdAtIso: string;
}

function makeDraftMetadata(
  clock: Clock,
  ids: { nextId(): string }
): NewDraftMetadata {
  return {
    id: ids.nextId(),
    createdAtIso: clock.nowIso()
  };
}
```

Reducer nhận `draftCreated({ id, createdAtIso })` và cập nhật state. Với cùng action, replay cho ra cùng ID/thời điểm. Nếu ID là định danh tài nguyên backend, hãy dùng ID server trả; client không tự quyết định ID có thẩm quyền khi chưa được phép.

### 9.3. Một computed hay selector gọi Date.now() không phải đồng hồ phản ứng

```ts
// Anti-pattern: selector đọc Date.now() không có dependency state.
const selectIsOverdue = createSelector(
  selectDueAtMs,
  dueAtMs => dueAtMs < Date.now()
);
```

Selector memoize theo input `dueAtMs`. Khi thời gian trôi mà input không đổi, nó **không có lý do tính lại**, nên “quá hạn” có thể giữ sai tới lần thay state khác. Nguyên tắc tương tự với `computed(() => dueAt() < Date.now())` của Signals.

Nếu cần tính theo thời gian thực, đưa **now** thành dữ kiện nguồn:

```ts
// Selector thuần có hai input.
export const selectIsOverdue = createSelector(
  selectDueAtMs,
  selectCurrentTimeMs,
  (dueAtMs, nowMs) =>
    dueAtMs !== null && dueAtMs < nowMs
);
```

Một Effect/clock service có thể phát `clockTicked({ nowMs })` theo một tần suất phù hợp, hoặc một Signal clock riêng phục vụ UI. Đừng dispatch mỗi mili giây vào global Store nếu không có giá trị nghiệp vụ; cân nhắc vòng đời, hiệu năng, tần suất và phạm vi local/global.

## 10. Component Angular chỉ dispatch ý định và đọc selector

```ts
import { Component, inject } from '@angular/core';
import { Store } from '@ngrx/store';
import {
  rentalsLoadRequested
} from './rentals.actions';
import {
  selectRentals,
  selectRentalsStatus,
  selectRentalsTotalVnd
} from './rentals.selectors';

@Component({
  selector: 'app-rentals-dashboard',
  standalone: true,
  template: `
    <button type="button" (click)="load('all')">Tất cả</button>
    <button type="button" (click)="load('active')">Đang thuê</button>

    @switch (status()) {
      @case ('idle') {
        <p>Chọn bộ lọc để bắt đầu.</p>
      }
      @case ('loading') {
        <p role="status">Đang tải danh sách...</p>
      }
      @case ('error') {
        <p role="alert">Không tải được danh sách.</p>
      }
      @case ('success') {
        @for (item of rentals(); track item.id) {
          <p>{{ item.id }}: {{ item.days }} ngày</p>
        } @empty {
          <p>Không có đơn thuê phù hợp.</p>
        }
        <p>Tổng tiền theo dữ liệu đã tải: {{ totalVnd() }} VND</p>
      }
    }
  `
})
export class RentalsDashboardComponent {
  private readonly store = inject(Store);

  readonly rentals = this.store.selectSignal(selectRentals);
  readonly status = this.store.selectSignal(selectRentalsStatus);
  readonly totalVnd = this.store.selectSignal(selectRentalsTotalVnd);

  load(requestKey: RentalQueryKey): void {
    this.store.dispatch(rentalsLoadRequested({ requestKey }));
  }
}
```

Component không tự thực hiện GET. Nó không đọc storage và cũng không cần biết đồng hồ; các giá trị đó được thu thập ở ranh giới riêng rồi chuyển qua action. `Store.selectSignal()` cho phép template đọc selector trực tiếp như Signal mà không cần giữ một writable Signal khác để sao chép kết quả.

**Phạm vi tổng tiền:** `selectRentalsTotalVnd` cộng những rental **đang có trong state**, không mặc nhiên là tổng toàn hệ thống nếu API phân trang. Nếu backend trả tổng toàn bộ kết quả (ví dụ `totalAmountVnd`), đây là dữ kiện server độc lập cần được đưa vào response/action/state; không suy ra từ một trang dữ liệu.

### Cấu hình Store và Effects standalone

```ts
import { ApplicationConfig } from '@angular/core';
import { provideHttpClient } from '@angular/common/http';
import { provideStore } from '@ngrx/store';
import { provideEffects } from '@ngrx/effects';
import { rentalsReducer } from './rentals.reducer';
import { preferencesReducer } from './preferences.reducer';
import { RentalsEffects } from './rentals.effects';
import { PreferencesEffects } from './preferences.effects';

export const appConfig: ApplicationConfig = {
  providers: [
    provideHttpClient(),
    provideStore({
      rentals: rentalsReducer,
      preferences: preferencesReducer
    }),
    provideEffects(RentalsEffects, PreferencesEffects)
  ]
};
```

Trong ứng dụng đã có Store/Effects root, đăng ký reducer/effect mới tại feature hoặc root **đúng một lần** theo kiến trúc hiện tại; đừng tạo thêm root Store chỉ để minh họa. Cấu hình trên tập trung vào cơ chế side effect, chưa bao gồm Router, SSR bootstrap hay các provider khác của dự án.

## 11. Lỗi tinh vi khi chuyển side effect ra Effect

Việc dùng Effect giúp reducer thuần, nhưng Effect vẫn có thể sai:

### 11.1. Ghi storage theo action kết quả đã lỗi thời

Nếu Effect tải dữ liệu rồi ghi `localStorage` **ngay khi bất kỳ response nào về**, một response cũ có thể ghi đè dữ liệu mới, dù reducer đã có guard `requestKey` và bỏ qua action cũ.

```ts
// Không nên làm theo cách này nếu mục tiêu là lưu snapshot hiện hành:
// loadSucceeded$.pipe(tap(action => storage.write(action.items)))
// vì reducer có thể bỏ action do requestKey đã thay đổi.
```

Khi muốn persist **snapshot thực sự đã được chấp nhận**, đọc state sau reducer từ Store hoặc đặt cơ chế nhất quán ở owner của state. Với preference do người dùng cập nhật, Effect ở phần 8 đọc chính `selectPreferences` sau action; nó không tự tin rằng payload action luôn là state cuối.

### 11.2. Một lỗi storage làm chết toàn bộ effect

```ts
// Sai khi không bắt lỗi phù hợp:
// actions$.pipe(ofType(preferencesUpdated), tap(() => storage.write(...)))
```

`localStorage.setItem()` có thể throw đồng bộ. Nếu lỗi thoát khỏi stream, việc quản lý lỗi và resubscribe phụ thuộc cơ chế của NgRx và cấu hình effect; thao tác ghi kế tiếp có thể không còn hành vi như mong muốn. Xử lý lỗi **ở ranh giới storage** bằng `try/catch`/Observable error handler rõ ràng, rồi báo lỗi theo nhu cầu nghiệp vụ.

### 11.3. Lưu state theo từng thay đổi mà không giới hạn tần suất

Một form gõ từng ký tự có thể dispatch action liên tục. Ghi toàn bộ Store vào localStorage mỗi action gây chi phí serialize và chặn main thread. Chọn dữ liệu nhỏ cần persist, thời điểm commit (ví dụ “Áp dụng” hoặc “Lưu”) và debounce/throttle nếu có autosave. Không chuyển một side effect quá thường xuyên sang Effect rồi coi đó là đã tối ưu.

### 11.4. Hydration đến sau thao tác mới của người dùng

Kịch bản:

```text
t0  app khởi tạo preferences mặc định
t1  bắt đầu khôi phục preferences từ storage hoặc API
t2  người dùng đổi theme = dark
t3  action hydration cũ trả theme = light
t4  reducer thuần vẫn có thể nhận payload cũ và ghi đè lựa chọn mới
```

Đây là **race nghiệp vụ**, không phải lỗi purity. Giải pháp là có trạng thái hydration, chặn chỉnh sửa cho đến khi khôi phục xong hoặc dùng revision/timestamp/version theo policy. Reducer có thể **kiểm tra action key/version** vì đó là phép tính thuần.

### 11.5. Hai Effects cùng xử lý một action ngoài ý muốn

Nếu đăng ký trùng một effect hoặc hai Effects đều nghe `rentalsLoadRequested` và cùng gọi API, ứng dụng có thể phát hai GET. Đảm bảo một owner tải dữ liệu và test số request bằng `HttpTestingController.expectOne()`. Reducer thuần **không bảo đảm** việc không gửi nguồn trùng.

## 12. Kiểm thử reducer: cùng input cho cùng output

Unit test reducer không cần TestBed, HTTP client, storage hay đồng hồ thật. Đó chính là lợi ích lớn của purity.

```ts
// rentals.reducer.spec.ts
import { rentalsReducer } from './rentals.reducer';
import {
  rentalsLoadRequested,
  rentalsLoadSucceeded,
  rentalsLoadFailed
} from './rentals.actions';
import {
  initialRentalsState
} from './rentals.models';

describe('rentalsReducer - pure', () => {
  const item = {
    id: 'R-101',
    dailyRateVnd: 120000,
    days: 2
  };

  it('đưa state sang loading mà không gọi môi trường ngoài', () => {
    const action = rentalsLoadRequested({ requestKey: 'active' });
    const before = initialRentalsState;

    const after = rentalsReducer(before, action);

    expect(before.status).toBe('idle');
    expect(after.status).toBe('loading');
    expect(after.requestKey).toBe('active');
    expect(after.items).toEqual([]);
    expect(after).not.toBe(before);
  });

  it('cùng state/action cho cùng kết quả, timestamp từ action', () => {
    const loading = rentalsReducer(
      initialRentalsState,
      rentalsLoadRequested({ requestKey: 'active' })
    );
    const action = rentalsLoadSucceeded({
      requestKey: 'active',
      items: [item],
      fetchedAtIso: '2026-12-16T10:00:00.000Z'
    });

    const first = rentalsReducer(loading, action);
    const second = rentalsReducer(loading, action);

    expect(first).toEqual(second);
    expect(first.fetchedAtIso)
      .toBe('2026-12-16T10:00:00.000Z');
    expect(first.status).toBe('success');
    expect(loading.items).toEqual([]);
    expect(action.items).toEqual([item]);
  });

  it('bỏ response của requestKey cũ', () => {
    const current = rentalsReducer(
      initialRentalsState,
      rentalsLoadRequested({ requestKey: 'active' })
    );
    const lateSuccess = rentalsLoadSucceeded({
      requestKey: 'all',
      items: [item],
      fetchedAtIso: '2026-12-16T10:00:01.000Z'
    });

    expect(rentalsReducer(current, lateSuccess)).toBe(current);
  });

  it('lỗi của request cũ không làm hỏng query mới', () => {
    const current = rentalsReducer(
      initialRentalsState,
      rentalsLoadRequested({ requestKey: 'active' })
    );
    expect(rentalsReducer(
      current,
      rentalsLoadFailed({
        requestKey: 'all',
        message: 'Lỗi cũ'
      })
    )).toBe(current);
  });
});
```

Kiểm tra `first.toEqual(second)` **không tự chứng minh tuyệt đối không có side effect**, nhưng cùng với kiến trúc tách dependency và static review giúp xác minh tính xác định. Có thể thêm `Object.freeze`/deep-freeze trong test để bắt mutation; NgRx runtime checks immutability cũng hỗ trợ phát hiện ghi trực tiếp vào state/action ở development mode.

**Cách kiểm tra mạnh hơn:** thực hiện một chuỗi action giống hệt trên initial state độc lập hai lần, assert mọi snapshot bằng nhau và đầu vào không bị mutate. Nếu reducer gọi HTTP hoặc storage, các fake/spy adapter trong integration test sẽ phát hiện gọi sai; phần lý thuyết pure vẫn nên được kiểm tra qua thiết kế và code review, không chỉ một assertion duy nhất.

## 13. Kiểm thử Effect: mock API và Clock, chủ động điều khiển response

Với Effect, ta **muốn** kiểm tra side effect, nhưng không cần mạng hoặc thời gian thật. Dùng `provideMockActions()`, API fake trả `Subject` và một Clock cố định.

```ts
// rentals.effects.spec.ts
import { TestBed } from '@angular/core/testing';
import { provideMockActions } from '@ngrx/effects/testing';
import { Action } from '@ngrx/store';
import { Subject } from 'rxjs';
import { RentalsEffects } from './rentals.effects';
import { RentalsApi } from './rentals.api';
import { CLOCK } from './clock';
import {
  rentalsLoadRequested,
  rentalsLoadSucceeded
} from './rentals.actions';
import {
  Rental,
  RentalQueryKey
} from './rentals.models';

describe('RentalsEffects - HTTP và Clock', () => {
  let actions$: Subject<Action>;
  let effect: RentalsEffects;
  let streams: Map<RentalQueryKey, Subject<readonly Rental[]>>;

  beforeEach(() => {
    actions$ = new Subject<Action>();
    streams = new Map();

    const fakeApi = {
      list: (key: RentalQueryKey) => {
        const stream = new Subject<readonly Rental[]>();
        streams.set(key, stream);
        return stream.asObservable();
      }
    };

    TestBed.configureTestingModule({
      providers: [
        RentalsEffects,
        provideMockActions(() => actions$),
        { provide: RentalsApi, useValue: fakeApi },
        {
          provide: CLOCK,
          useValue: {
            nowIso: () => '2026-12-16T10:00:00.000Z'
          }
        }
      ]
    });

    effect = TestBed.inject(RentalsEffects);
  });

  afterEach(() => {
    actions$.complete();
    streams.forEach(stream => stream.complete());
  });

  it('kết quả dùng Clock fake và requestKey đúng', () => {
    const emitted: Action[] = [];
    const sub = effect.load$.subscribe(action => {
      emitted.push(action);
    });

    actions$.next(rentalsLoadRequested({ requestKey: 'active' }));
    streams.get('active')!.next([{
      id: 'R-101', dailyRateVnd: 120000, days: 2
    }]);

    expect(emitted).toEqual([
      rentalsLoadSucceeded({
        requestKey: 'active',
        items: [{
          id: 'R-101', dailyRateVnd: 120000, days: 2
        }],
        fetchedAtIso: '2026-12-16T10:00:00.000Z'
      })
    ]);
    sub.unsubscribe();
  });

  it('bỏ response cũ khi query mới thay thế', () => {
    const emitted: Action[] = [];
    const sub = effect.load$.subscribe(action => {
      emitted.push(action);
    });

    actions$.next(rentalsLoadRequested({ requestKey: 'all' }));
    const oldStream = streams.get('all')!;

    actions$.next(rentalsLoadRequested({ requestKey: 'active' }));
    const newStream = streams.get('active')!;

    newStream.next([{
      id: 'R-new', dailyRateVnd: 50000, days: 1
    }]);
    oldStream.next([{
      id: 'R-old', dailyRateVnd: 100000, days: 1
    }]);

    expect(emitted.length).toBe(1);
    expect(emitted[0]).toEqual(rentalsLoadSucceeded({
      requestKey: 'active',
      items: [{
        id: 'R-new', dailyRateVnd: 50000, days: 1
      }],
      fetchedAtIso: '2026-12-16T10:00:00.000Z'
    }));
    sub.unsubscribe();
  });
});
```

`Subject.next()` từ stream cũ sau khi `switchMap` unsubscribe **không còn observer** trong Effect để nhận, nên kết quả cũ không phát action. Đây là test thứ tự emission ở mức Observable. Để chứng minh HTTP client thực sự nhận cancellation, dùng `HttpTestingController` trong một integration test khác và assert `TestRequest.cancelled`; **không flush request đã canceled**.

**Vì sao mock Clock là điều cốt lõi?** Test không phụ thuộc thời gian hiện tại trên máy CI. Reducer không cần Clock; Effect chỉ hỏi Clock khi nhận response, và action chứa giá trị cố định do fake cung cấp.

## 14. Kiểm thử storage Effect: không cần localStorage thật

Một fake adapter cho phép kiểm tra rằng ghi storage diễn ra **ngoài reducer**, đúng một lần sau action preference.

```ts
import { TestBed } from '@angular/core/testing';
import { Action } from '@ngrx/store';
import { provideMockStore } from '@ngrx/store/testing';
import { provideMockActions } from '@ngrx/effects/testing';
import { Subject } from 'rxjs';
import {
  PreferencesEffects
} from './preferences.effects';
import { Preferences } from './preferences.models';
import {
  PREFERENCES_STORAGE
} from './preferences-storage';
import {
  preferencesUpdated
} from './preferences.actions';
import {
  selectPreferences
} from './preferences.selectors';

describe('PreferencesEffects - persistence', () => {
  it('ghi state thuần, không ghi trong reducer', () => {
    const actions$ = new Subject<Action>();
    const writes: Preferences[] = [];
    const preferences: Preferences = {
      theme: 'dark',
      pageSize: 50
    };

    const fakeStorage = {
      read: () => null,
      write: (value: Preferences) => {
        writes.push({ ...value });
      }
    };

    TestBed.configureTestingModule({
      providers: [
        PreferencesEffects,
        provideMockActions(() => actions$),
        provideMockStore({
          selectors: [{
            selector: selectPreferences,
            value: preferences
          }]
        }),
        {
          provide: PREFERENCES_STORAGE,
          useValue: fakeStorage
        }
      ]
    });

    const effect = TestBed.inject(PreferencesEffects);
    const sub = effect.persist$.subscribe();

    actions$.next(preferencesUpdated({ preferences }));

    expect(writes).toEqual([preferences]);
    sub.unsubscribe();
    actions$.complete();
  });
});
```

Đây là test tập trung vào cơ chế Effect: `provideMockStore()` cấp selector snapshot đã biết; fake storage ghi nhận các lần gọi. Nó **không** tự kiểm tra reducer preference. Cần thêm test reducer riêng bằng `preferencesReducer(before, action)` để chứng minh cập nhật state là thuần; integration test Store + Effects mới xác minh thời điểm store reduce trước khi Effect lấy state.

**Lưu ý:** Production Effect inject `ErrorHandler` từ `@angular/core`. Test này chỉ kiểm tra đường ghi thành công nên không cần gọi `ErrorHandler` trực tiếp; khi kiểm tra lỗi storage, có thể cung cấp fake `ErrorHandler` để assert việc báo lỗi và giữ stream tiếp tục hoạt động.

### Test đọc storage và lỗi schema

Ngoài happy path, cần thử:

- `read()` trả `null` → dispatch hydrated với defaults theo chính sách.
- `read()` trả object hợp lệ → hydrated mang đúng theme/pageSize.
- `JSON.parse()` ném exception hoặc `localStorage.getItem()` bị chặn → action hydration failed, không làm chết stream.
- `write()` ném lỗi quota → báo lỗi/ghi log theo chính sách, reducer vẫn giữ preference hiện hành.
- Dữ liệu lưu phiên bản `v0` có schema khác → migration hoặc reset có thông báo, không cast mù quáng.
- Hydration trả về muộn sau thao tác đổi theme → giữ lựa chọn mới theo guard/version.

Không cần mock đối tượng `window.localStorage` trong mọi test. Fake qua `PREFERENCES_STORAGE` thường ngắn gọn, chạy được cả trong môi trường test không có DOM thật và tránh phụ thuộc trạng thái browser của máy phát triển.

## 15. Kiểm thử HTTP bằng HttpTestingController

Khi muốn xác minh endpoint và cancellation của `HttpClient` thật (được thay bằng testing backend), kiểm tra HTTP adapter/Effect:

```ts
import { TestBed } from '@angular/core/testing';
import { provideHttpClient } from '@angular/common/http';
import {
  HttpTestingController,
  provideHttpClientTesting
} from '@angular/common/http/testing';

describe('RentalsApi HTTP contract', () => {
  let api: RentalsApi;
  let httpMock: HttpTestingController;

  beforeEach(() => {
    TestBed.configureTestingModule({
      providers: [
        RentalsApi,
        provideHttpClient(),
        provideHttpClientTesting()
      ]
    });
    api = TestBed.inject(RentalsApi);
    httpMock = TestBed.inject(HttpTestingController);
  });

  afterEach(() => httpMock.verify());

  it('GET dùng đúng filter, trả dữ liệu mà không dispatch', () => {
    let actual: readonly Rental[] | undefined;
    api.list('active').subscribe(items => {
      actual = items;
    });

    const request = httpMock.expectOne(req =>
      req.method === 'GET' &&
      req.url === '/api/rentals' &&
      req.params.get('status') === 'active'
    );
    request.flush([{
      id: 'R-101', dailyRateVnd: 120000, days: 2
    }]);

    expect(actual?.length).toBe(1);
    expect(actual?.[0].id).toBe('R-101');
  });
});
```

`RentalsApi` trong ví dụ không phụ thuộc NgRx; nó không dispatch action và không ghi state. Test Effect ở phần 13 chứng minh điều phối; test reducer ở phần 12 chứng minh pure state change; test HTTP ở đây chứng minh đường dẫn/params. Việc **tách mức kiểm thử** giúp lỗi được định vị rõ hơn.

## 16. SSR, hydration và giới hạn của side effect

Trong Angular SSR, code có thể chạy trên server nơi `window`, `localStorage` hoặc API DOM không tồn tại. Một reducer đọc storage sẽ có khả năng throw ngay khi xử lý action và còn làm kiến trúc khó tách theo môi trường. Một số ràng buộc:

1. **Không truy cập browser globals trong reducer**, selector hoặc initial-state factory dùng chung giữa browser/server.
2. **Inject adapter theo platform**: browser đọc/ghi storage; server trả giá trị mặc định hoặc đọc từ nguồn request-specific đã được cấp quyền.
3. **Không dùng biến module-level/cache singleton chứa dữ liệu riêng của người dùng trên SSR server**, bởi các lần render cho nhiều request có thể dùng chung process.
4. **Giữ HTML đầu tiên tương thích hydration**: nếu server render light theme nhưng client đọc dark theme trước/hai bên render khác nhau, có thể gây nhấp nháy hoặc mismatch; chọn thời điểm hydrate/apply preferences phù hợp.
5. **Không giả định server và browser cùng chia sẻ một Clock**. Nếu timestamp có ý nghĩa nghiệp vụ, dùng dữ liệu server xác nhận; nếu chỉ đo thời điểm client nhận dữ liệu, xem nó là metadata client.
6. **Không truy cập localStorage để lưu dữ liệu nhạy cảm**; API storage của browser không có cơ chế bảo vệ như kho bí mật.

Các ghi chú này không có nghĩa mọi Effect đều chạy trên server. Việc chạy HTTP và Effects trong SSR phụ thuộc cấu hình rendering/khởi tạo. Hãy kiểm soát điểm dispatch action và adapter ở nơi có ownership rõ; code reducer vẫn thuần trên cả hai nền tảng.

## 17. Các bẫy thường gặp và cách sửa

| Anti-pattern | Hậu quả | Sửa ở đâu? |
| --- | --- | --- |
| `http.get().subscribe()` trong reducer | Request trùng khi replay, không quản lý cancellation | NgRx Effect + HTTP API service |
| `localStorage.setItem()` trong reducer | Side effect, lỗi SSR/quota, replay ghi đè | Storage adapter + Effect |
| `Date.now()` / `new Date()` trong reducer | Cùng action cho timestamp khác | Clock ở Effect, ISO trong action |
| `Math.random()` để tạo ID trong reducer | Replay không deterministic | ID service hoặc backend, đưa ID vào action |
| `console.log()`/analytics trong reducer | Debug replay có thể phát log nhiều lần | Logging instrumentation/Effect/service |
| `catchError` ngoài `switchMap` của Effect | Lỗi một request có thể kết thúc stream action | Bắt lỗi trong inner Observable |
| Dùng `switchMap` cho POST thanh toán | Không bảo đảm server hủy mutation | Chọn semantics + idempotency backend |
| Lưu result cũ không theo request key | Dữ liệu query A ghi lên màn B | Guard key trong reducer |
| Tự gọi `Date.now()` trong selector | Giá trị thời gian không tự cập nhật | Clock tick state/Signal làm dependency |
| Mỗi widget dispatch load trong `ngOnInit()` | GET thừa dù cùng Store | Một owner load/caching + test request count |
| Effect storage ghi theo payload action lỗi thời | Storage lệch với state đã reduce | Đọc snapshot được chấp nhận từ selector |
| Hydration storage đến muộn | Đè lên lựa chọn mới của user | Hydration status/version guard |
| Action chứa `Error`, `File` hoặc token | Khó serialize/log; rủi ro thông tin | DTO thuần và tối thiểu |
| Dùng generic `HttpClient.get<T>()` như runtime validation | JSON ngoài sai kiểu vào Store | Decode/validate ở adapter |
| Chỉ unit test Effect, không test reducer | Lỗi tính trạng thái bị bỏ sót | Test pure reducer, Effect, HTTP riêng |

## 18. Bài thực hành: đơn thuê, tùy chọn và đồng hồ

Một trang quản lý đơn thuê có:

- `GET /api/rentals?status=active` trả các đơn có `id`, `dailyRateVnd` và `days`.
- Người dùng chuyển nhanh giữa hai bộ lọc `all` và `active`.
- UI hiển thị tổng tiền từ danh sách đã tải và thời điểm tải gần nhất.
- Người dùng chọn số hàng mỗi trang là `10`, `20` hoặc `50`; tùy chọn này được lưu trong browser storage.
- Ứng dụng có thể chạy SSR, nên không được giả định lúc nào cũng có `window`.

**Yêu cầu:**

1. Thiết kế action `loadRequested/loadSucceeded/loadFailed`, trong đó success có `requestKey` và `fetchedAtIso`; reducer không lấy `Date.now()`.
2. Viết reducer thuần cập nhật loading/success/error, bỏ response nếu key không khớp query hiện hành, không mutate state.
3. Tạo `RentalsApi` dùng `HttpClient`; Effect dùng `switchMap` để tải bộ lọc mới nhất và Clock fake cho timestamp.
4. Tạo preference state riêng, action `preferencesUpdated`; dùng adapter storage trong Effect để đọc/ghi. Cân nhắc trường hợp storage lỗi hoặc hydration đến muộn.
5. Viết selector tính tổng `Σ(dailyRateVnd × days)`. Không lưu tổng thành writable state và không gọi giờ hiện tại trong selector.
6. Viết unit test reducer với cùng state/action chạy hai lần, assert kết quả giống nhau; test Effect dùng Subject để B thành công trước A; test storage với fake adapter.
7. Viết HTTP test xác minh một GET với đúng query và unsubscribe request cũ. Nếu muốn test backend hủy thực, phân biệt cancellation ở client với server đã nhận POST.

**Dữ liệu tự đối chiếu:** phản hồi `active` có hai đơn: `R-11` thuê 2 ngày với `dailyRateVnd = 120000`; `R-12` thuê 1 ngày với `dailyRateVnd = 50000`. Tổng từ danh sách đã tải là `2 × 120.000 + 1 × 50.000 = 290.000 VND`. Nếu Clock fake trả `2026-12-16T10:00:00.000Z`, action success mang chính chuỗi này; reducer replay cùng action phải cho cùng `fetchedAtIso`, không chuyển thành giờ thực khi test chạy.

**Trường hợp nâng cao:** Khi người dùng chuyển từ `all` sang `active`, request `all` có thể hoàn tất muộn. `switchMap` phải bỏ subscription cũ; reducer vẫn nên kiểm `requestKey` của mọi action success. Khi người dùng chọn page size 50 rồi hydration storage cũ trả page size 10, hãy áp dụng chính sách “ý định mới của người dùng thắng” hoặc khóa chỉnh sửa cho đến khi hydrate xong, không chỉ nhận action theo thứ tự đến.

## 19. Checklist trước khi chốt implementation

1. **Reducer có thể chạy mà không cần Angular TestBed không?** Nếu cần inject HTTP, storage hoặc Clock, đó là dấu hiệu sai ranh giới.
2. **Cùng state/action có cho cùng kết quả không?** Không đọc đồng hồ, random, global mutable state.
3. **Có side effect trong reducer không?** Không HTTP, storage, DOM, timer, analytics, dispatch, subscribe.
4. **Action mang đủ dữ kiện bên ngoài?** Timestamp, ID hoặc response đã được cung cấp dưới dạng plain data.
5. **Effect có ownership rõ chưa?** Một nơi gọi nguồn, biết cách hủy/tiếp tục và xử lý lỗi.
6. **Đã chọn flattening operator theo nghiệp vụ?** `switchMap` cho latest query, cẩn thận với POST mutation.
7. **Có chống stale response?** Guard request key ở reducer khi cần, không chỉ dựa trên UI.
8. **Có phân biệt success rỗng với loading/error?** Không dùng `[]` làm lỗi giả.
9. **Storage có qua adapter?** Có fake cho test, schema/version và xử lý ngoại lệ.
10. **Có SSR-safe không?** Không truy cập `window/localStorage` trên server, không cache dữ liệu riêng toàn process.
11. **Hydration có policy?** Tránh result lưu cũ ghi đè thao tác người dùng mới.
12. **Time source có đúng thẩm quyền?** Client clock cho metadata UI; server cho event nghiệp vụ.
13. **Selector/Signal có được dẫn xuất thuần?** Không `Date.now()` trong selector/computed không có clock dependency.
14. **Không gửi dữ liệu nhạy cảm vào Store/action/storage?** Tối thiểu hóa payload và log.
15. **Test tách ba tầng?** Pure reducer; Effect với fake Clock/API/storage; HTTP adapter bằng `HttpTestingController`.
16. **Đã thử lỗi và chuyển nhanh?** HTTP 503, request cũ hủy, action success sai key, storage quota.

## Kết luận

**Reducer NgRx không phải nơi thực hiện công việc.** Nó chỉ là nơi **quyết định state tiếp theo** từ state trước và action. Khi cần HTTP, ghi browser storage hoặc lấy thời gian hiện tại, hãy đặt hoạt động đó tại Effect/service/adapter có owner và vòng đời rõ; sau đó đưa dữ liệu kết quả về Store dưới dạng action thuần. Nhờ vậy reducer chạy nhanh, đồng bộ, không phụ thuộc môi trường, phát lại được và kiểm thử không cần network/đồng hồ thật. Các side effect vẫn cần chính sách lỗi, hủy request cũ, SSR, hydration và bảo mật riêng; chuyển chúng ra khỏi reducer là điều kiện cần, không phải mọi vấn đề tự biến mất. Cách tổ chức này liên kết đúng vai trò của **NgRx Store, RxJS Effects và Angular Signals** trong `ANGULAR_REACTIVE_PROGRAMMING`.

## Tài liệu tham khảo

- NgRx — [Store](https://ngrx.io/guide/store): actions, reducers thuần và selectors.
- NgRx — [Reducers](https://ngrx.io/guide/store/reducers): pure functions và immutable updates.
- NgRx — [Effects](https://ngrx.io/guide/effects): xử lý side effects, HTTP và flattening operators.
- NgRx — [Testing Effects](https://ngrx.io/guide/effects/testing): `provideMockActions()` và mock dependencies.
- Angular — [HTTP testing](https://angular.dev/guide/http/testing): `HttpTestingController`, kiểm tra request và cancellation.
- Angular — [SSR](https://angular.dev/guide/ssr): ranh giới API trình duyệt và server rendering.
- Angular — [Signals](https://angular.dev/guide/signals): state đồng bộ, computed và dependency tracking.
