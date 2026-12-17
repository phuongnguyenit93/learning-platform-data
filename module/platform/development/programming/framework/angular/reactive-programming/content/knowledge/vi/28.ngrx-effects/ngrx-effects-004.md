# Phát action thành công hoặc thất bại với dữ liệu cần thiết

> **Chương:** NgRx Effects  
> **Module:** `ANGULAR_REACTIVE_PROGRAMMING` — Tổ chức trạng thái và luồng sự kiện trong Angular với Signals, RxJS và NgRx. Kết hợp dữ liệu đồng bộ và bất đồng bộ, kiểm soát đăng ký, hủy yêu cầu cũ và kiểm thử các chuyển đổi trạng thái.

Trong ứng dụng Angular dùng NgRx Store, một Effect thường nhận action yêu cầu tải dữ liệu, gọi HTTP rồi phát một action báo **thành công** hoặc **thất bại**. Điều tưởng như đơn giản này lại quyết định mức độ nhất quán của toàn bộ state: nếu action thành công chỉ chứa mảng dữ liệu mà không cho biết nó thuộc truy vấn nào, reducer có thể đưa kết quả của bộ lọc cũ lên màn hình mới; nếu action thất bại chứa nguyên `HttpErrorResponse`, Store có thể chứa đối tượng khó tuần tự hóa hoặc thông tin không nên ghi log; nếu Effect chỉ nuốt lỗi mà không phát action, giao diện có thể mắc kẹt ở `loading`.

Bài này tập trung vào câu hỏi: **Một Effect nên phát action kết quả gì, lúc nào, và với dữ liệu tối thiểu nào để reducer cập nhật state đúng?** Ta sẽ thiết kế đầy đủ luồng `requested → succeeded/failed` cho trang danh sách đơn thuê, truyền `requestId` và `queryKey` để chống response lỗi thời, ánh xạ lỗi HTTP thành dữ liệu thuần, phân biệt “thành công nhưng rỗng” với “thất bại”, và kiểm thử thứ tự response bằng RxJS `Subject` cùng `HttpTestingController`.

## 1. Vai trò của action kết quả trong luồng NgRx

NgRx tách **ý định**, **công việc bên ngoài** và **kết quả đã xảy ra**:

```mermaid
flowchart LR
    UI[Component / Router] -->|loadRequested| A[Actions stream]
    A --> RED[Reducer thuần]
    RED --> ST[Store state]
    A --> E[Effect]
    E --> API[HTTP API]
    API --> E
    E -->|loadSucceeded / loadFailed| A
    ST --> SEL[Selector / selectSignal]
    SEL --> UI
```

- **Action yêu cầu** ghi lại sự kiện “người dùng/hệ thống cần tải dữ liệu X”.
- **Effect** làm công việc bất đồng bộ, xử lý thành công/thất bại và phát action mới.
- **Action kết quả** mang thông tin đã biết sau công việc: dữ liệu thành công hoặc lỗi có cấu trúc cùng định danh yêu cầu.
- **Reducer** tính state kế tiếp chỉ từ state hiện tại và action; không gọi API hoặc đọc đồng hồ.
- **Selector** dẫn xuất dữ liệu đồng bộ để component hiển thị.

Một chuỗi ví dụ:

```text
[Rentals Page] Load Requested
  requestId: "req-17", queryKey: "active:2:newest"

[Rentals API] Load Succeeded
  requestId: "req-17", queryKey: "active:2:newest"
  page: { items: [...], totalCount: 42, page: 2 }
```

Khi lỗi:

```text
[Rentals Page] Load Requested
  requestId: "req-18", queryKey: "completed:1:newest"

[Rentals API] Load Failed
  requestId: "req-18", queryKey: "completed:1:newest"
  failure: { code: "SERVER", httpStatus: 503, message: "Không thể tải đơn thuê." }
```

**Chốt nguyên tắc:** reducer không tự đoán action result thuộc bộ lọc nào. Điều kiện để **chấp nhận** kết quả phải đủ dữ liệu trong action và state, kiểm tra được bằng một phép so sánh thuần.

## 2. Action thành công và thất bại khác nhau ở điều gì?

| Khía cạnh | Action thành công | Action thất bại |
| --- | --- | --- |
| Ý nghĩa | Tác vụ đã hoàn tất theo hợp đồng | Tác vụ không hoàn tất như mong muốn |
| Dữ liệu chính | DTO/domain đã kiểm tra, ID hoặc metadata server | Mã lỗi chuẩn hóa và thông điệp an toàn |
| Request metadata | `requestId`, `queryKey` nếu cần correlation | Cùng metadata để xác định đúng yêu cầu |
| Reducer | Chuyển sang success, cập nhật dữ kiện nguồn | Chuyển sang error, giữ/xóa dữ liệu theo policy |
| UI | Hiển thị dữ liệu, kể cả mảng rỗng hợp lệ | Hiển thị lỗi và hành động thử lại |
| Không nên mang | Subscription, Observable, DOM/File không cần thiết | Nguyên `Error`/`HttpErrorResponse`, stack, token, toàn bộ raw response |

Không có luật rằng mọi thành công phải mang cả response JSON hoặc mọi lỗi phải có `httpStatus`. **Payload phải đủ nhưng không thừa** theo nhu cầu reducer, UI và truy vết:

1. Kết quả thuộc yêu cầu nào?
2. Nếu thành công, dữ kiện mới nào phải vào Store?
3. Nếu lỗi, UI và nghiệp vụ cần biết loại lỗi nào để phản ứng?
4. Có metadata đáng tin cậy nào từ server như `totalCount`, `version`, `updatedAtIso`?
5. Dữ liệu nào không được lưu/log trong action?

Đối với một lệnh chỉ thay đổi server, action thành công đôi khi **chỉ cần ID hoặc version**. Đối với GET danh sách phân trang, chỉ gửi `items` mà bỏ `totalCount` thường là **thiếu dữ liệu**, vì tổng server không thể suy ra từ số phần tử trên trang.

## 3. Ví dụ xuyên suốt: màn hình danh sách đơn thuê

Giả sử backend có endpoint:

```text
GET /api/rentals?status=active&page=2&sort=newest
```

Response minh họa:

```json
{
  "items": [
    {
      "id": "R-105",
      "equipment": "Máy ảnh",
      "dailyRateVnd": 120000,
      "days": 2
    },
    {
      "id": "R-106",
      "equipment": "Máy chiếu",
      "dailyRateVnd": 50000,
      "days": 1
    }
  ],
  "totalCount": 42,
  "page": 2
}
```

Trong ví dụ, `totalCount = 42` là tổng số đơn khớp bộ lọc ở backend, còn `items.length = 2` chỉ là số phần tử trong response hiện tại. Tổng tiền **trên trang** được tính từ hai đơn: `2 × 120.000 + 1 × 50.000 = 290.000 VND`; không suy ra tổng doanh thu của 42 đơn từ đó.

### 3.1. Kiểu dữ liệu nguồn

```ts
// rentals.models.ts
export type RentalStatusFilter = 'all' | 'active' | 'completed';
export type RentalSort = 'newest' | 'oldest';

export interface RentalQuery {
  readonly status: RentalStatusFilter;
  readonly page: number;
  readonly sort: RentalSort;
}

export interface Rental {
  readonly id: string;
  readonly equipment: string;
  readonly dailyRateVnd: number;
  readonly days: number;
}

export interface RentalPage {
  readonly items: readonly Rental[];
  readonly totalCount: number;
  readonly page: number;
}

export function queryKey(query: RentalQuery): string {
  return [query.status, query.page, query.sort].join(':');
}
```

Hàm `queryKey()` thuần, không gọi HTTP và không có trạng thái ẩn. Với các enum không chứa dấu `:` và trang là số nguyên, format này đủ cho ví dụ. Khi key có phần tử tùy ý từ người dùng (chuỗi tìm kiếm, tổ chức, ID chứa dấu phân cách), cần cách mã hóa không nhập nhằng, ví dụ một tuple được serialize theo hợp đồng rõ ràng.

### 3.2. Vì sao cần cả queryKey và requestId?

Hai loại định danh đáp ứng hai câu hỏi khác nhau:

| Trường | Ý nghĩa | Khi nào khác nhau? |
| --- | --- | --- |
| `queryKey` | Dữ liệu của **bộ tham số** nào | Đổi status/page/sort |
| `requestId` | Đây là **lượt yêu cầu** nào | Nhấn Refresh hai lần trên cùng query |

Ví dụ:

```text
req-17: active:2:newest
req-18: active:2:newest  ← Refresh cùng query
req-19: completed:1:newest
```

Nếu chỉ so `queryKey`, request `req-17` có thể về muộn và ghi đè `req-18`, dù cả hai đều cùng bộ lọc. Nếu cần chính sách **latest request wins**, requestId giúp reducer phân biệt hai lượt.

**Yêu cầu quan trọng:** requestId phải duy nhất trong phạm vi những yêu cầu có thể tranh chấp cùng state. Ở màn hình có một owner, một counter cục bộ được quản lý ở facade có thể đủ; nếu nhiều nơi cùng phát yêu cầu, dùng một request-id factory dùng chung hoặc cơ chế định danh phù hợp. Không tạo ID bằng `Math.random()` hoặc đồng hồ **trong reducer** vì điều đó làm reducer không deterministic.

## 4. Thiết kế action với payload có kiểu

NgRx `createAction()` kết hợp `props<T>()` cho payload rõ ràng ở compile time.

```ts
// rentals.actions.ts
import { createAction, props } from '@ngrx/store';
import { RentalPage, RentalQuery } from './rentals.models';
import { LoadFailure } from './rentals.failure';

export const rentalsLoadRequested = createAction(
  '[Rentals Page] Load Requested',
  props<{
    requestId: string;
    queryKey: string;
    query: RentalQuery;
  }>()
);

export const rentalsLoadSucceeded = createAction(
  '[Rentals API] Load Succeeded',
  props<{
    requestId: string;
    queryKey: string;
    page: RentalPage;
  }>()
);

export const rentalsLoadFailed = createAction(
  '[Rentals API] Load Failed',
  props<{
    requestId: string;
    queryKey: string;
    failure: LoadFailure;
  }>()
);
```

Ba action trên dùng cùng `requestId/queryKey` để tương quan chính xác:

- Requested chứa `query` để Effect thực hiện GET đúng tham số.
- Succeeded chứa `page` **đã được parse/validate** thành dữ liệu ứng dụng cần dùng.
- Failed chứa `failure` thuần và an toàn để reducer/selector render lỗi hoặc chọn hành động tương ứng.

Không nhất thiết lặp lại toàn bộ query trong success/failure. Nếu Store giữ query của yêu cầu đang active và đã có ID/key đối chiếu, metadata này đủ. Ngược lại, nếu một action result cần đi vào **entity cache theo nhiều khóa** hoặc hỗ trợ nhiều request song song, action có thể cần ID tài nguyên, key tập dữ liệu hoặc phân vùng cache để reducer biết cập nhật nơi nào.

### Cùng ý tưởng với createActionGroup

NgRx cũng hỗ trợ `createActionGroup()` để nhóm các action cùng nguồn, nhưng đó chỉ là **cách tổ chức action creator**; không làm thay đổi nguyên tắc payload. Dù dùng `createAction()` hay `createActionGroup()`, action thành công vẫn cần dữ liệu kết quả và correlation, còn action lỗi vẫn cần cấu trúc lỗi có ý nghĩa.

## 5. Lỗi có cấu trúc: không dispatch nguyên HttpErrorResponse

Khi HTTP lỗi, Angular phát `HttpErrorResponse`. Đối tượng này thuộc tầng transport; có thể mang nhiều chi tiết kỹ thuật, object lồng sâu và nội dung không nên log. Không đẩy nó nguyên vẹn vào Store:

```ts
// Anti-pattern: failure payload phụ thuộc đối tượng HTTP.
// export const failed = createAction(
//   '[Rentals API] Failed',
//   props<{ error: HttpErrorResponse }>()
// );
```

Thay vào đó, chuẩn hóa thành một mô hình lỗi nhỏ:

```ts
// rentals.failure.ts
import { HttpErrorResponse } from '@angular/common/http';

export type LoadFailureCode =
  | 'NETWORK'
  | 'UNAUTHORIZED'
  | 'NOT_FOUND'
  | 'INVALID_RESPONSE'
  | 'SERVER'
  | 'UNKNOWN';

export interface LoadFailure {
  readonly code: LoadFailureCode;
  readonly httpStatus: number | null;
  readonly message: string;
}

export class InvalidRentalResponseError extends Error {
  constructor() {
    super('Rental API response does not match expected schema');
  }
}

export function toLoadFailure(error: unknown): LoadFailure {
  if (error instanceof InvalidRentalResponseError) {
    return {
      code: 'INVALID_RESPONSE',
      httpStatus: null,
      message: 'Dữ liệu máy chủ trả về chưa hợp lệ.'
    };
  }

  if (!(error instanceof HttpErrorResponse)) {
    return {
      code: 'UNKNOWN',
      httpStatus: null,
      message: 'Không thể tải danh sách đơn thuê.'
    };
  }

  if (error.status === 0) {
    return {
      code: 'NETWORK',
      httpStatus: 0,
      message: 'Không thể kết nối máy chủ.'
    };
  }

  if (error.status === 401 || error.status === 403) {
    return {
      code: 'UNAUTHORIZED',
      httpStatus: error.status,
      message: 'Bạn không có quyền truy cập dữ liệu này.'
    };
  }

  if (error.status === 404) {
    return {
      code: 'NOT_FOUND',
      httpStatus: 404,
      message: 'Không tìm thấy dữ liệu yêu cầu.'
    };
  }

  return {
    code: 'SERVER',
    httpStatus: error.status,
    message: 'Không thể tải danh sách đơn thuê.'
  };
}
```

**Các lựa chọn cần có chủ đích:**

1. Mã lỗi trong Store là **nhãn nghiệp vụ/giao diện**, không phải toàn bộ HTTP response.
2. `httpStatus` là number có thể serialize; `message` là thông điệp an toàn, không mặc định dùng `error.message` từ server.
3. Trong hệ thống xác thực thực tế, 401/403 có thể cần hai chiến lược UI khác nhau. Ví dụ gộp chúng thành `UNAUTHORIZED` chỉ để bài ngắn gọn; có thể tách `UNAUTHENTICATED` và `FORBIDDEN` theo yêu cầu.
4. HTTP 404 cho danh sách không mặc nhiên nghĩa là “success với 0 mục”. Chỉ khi backend có **hợp đồng 404 đại diện danh sách rỗng** mới được xử lý theo policy đó.
5. Một lỗi decode có thể là error không phải HTTP; action lỗi nên đủ rộng để phản ánh sự cố dữ liệu, không gắn mọi failure vào mã 500.
6. Tránh ghi access token, cookie, dữ liệu cá nhân hoặc toàn bộ response body vào action và DevTools. Runtime checks serializability không phải công cụ lọc bảo mật.

### Không dùng thông báo lỗi làm nguồn điều khiển nghiệp vụ

Đừng phân nhánh UI theo chuỗi:

```ts
// Không nên:
// if (failure.message.includes('kết nối')) showRetry();
```

Hãy dùng `failure.code` hoặc loại lỗi tường minh. Văn bản có thể thay đổi theo ngôn ngữ hay UX, còn mã ổn định hơn cho reducer và test.

## 6. Adapter HTTP: đưa dữ liệu đúng hợp đồng về Effect

Generic của `HttpClient.get<RentalPage>()` chỉ là lời hứa với TypeScript; JSON trả về tại runtime có thể sai schema. Ta có thể xác thực tối thiểu tại adapter để action `Succeeded` không mang dữ liệu lỗi.

```ts
// rentals.api.ts
import { HttpClient } from '@angular/common/http';
import { Injectable, inject } from '@angular/core';
import { Observable, map } from 'rxjs';
import {
  Rental, RentalPage, RentalQuery
} from './rentals.models';
import {
  InvalidRentalResponseError
} from './rentals.failure';

function isRecord(value: unknown): value is Record<string, unknown> {
  return value !== null &&
    typeof value === 'object' &&
    !Array.isArray(value);
}

function decodeRental(raw: unknown): Rental {
  if (!isRecord(raw) ||
      typeof raw['id'] !== 'string' ||
      raw['id'].trim() === '' ||
      typeof raw['equipment'] !== 'string' ||
      typeof raw['dailyRateVnd'] !== 'number' ||
      !Number.isSafeInteger(raw['dailyRateVnd']) ||
      raw['dailyRateVnd'] < 0 ||
      typeof raw['days'] !== 'number' ||
      !Number.isSafeInteger(raw['days']) ||
      raw['days'] < 1) {
    throw new InvalidRentalResponseError();
  }

  return {
    id: raw['id'],
    equipment: raw['equipment'],
    dailyRateVnd: raw['dailyRateVnd'],
    days: raw['days']
  };
}

function decodePage(raw: unknown): RentalPage {
  if (!isRecord(raw) ||
      !Array.isArray(raw['items']) ||
      typeof raw['totalCount'] !== 'number' ||
      !Number.isSafeInteger(raw['totalCount']) ||
      raw['totalCount'] < 0 ||
      typeof raw['page'] !== 'number' ||
      !Number.isSafeInteger(raw['page']) ||
      raw['page'] < 1) {
    throw new InvalidRentalResponseError();
  }

  return {
    items: raw['items'].map(decodeRental),
    totalCount: raw['totalCount'],
    page: raw['page']
  };
}

@Injectable({ providedIn: 'root' })
export class RentalsApi {
  private readonly http = inject(HttpClient);

  loadPage(query: RentalQuery): Observable<RentalPage> {
    if (!Number.isSafeInteger(query.page) || query.page < 1) {
      throw new Error('Invalid page requested');
    }

    return this.http.get<unknown>('/api/rentals', {
      params: {
        status: query.status,
        page: query.page,
        sort: query.sort
      }
    }).pipe(
      map(decodePage)
    );
  }
}
```

Đây là một schema hợp đồng minh họa, không phải decoder tổng quát cho mọi API. Nếu API có DTO `snake_case`, trang rỗng hợp lệ hoặc cấu trúc lồng nhau, adapter phải map đúng mô hình thật. Ở đây `decodePage` trả `RentalPage` chỉ khi dữ liệu có cấu trúc đủ điều kiện; nếu một mục sai kiểu, lỗi đi vào nhánh failure thay vì được coi là mảng rỗng.

**Lưu ý về exception đồng bộ:** Ví dụ `loadPage()` có guard `throw new Error` **trước khi trả Observable**. Guard query nên chạy ở facade trước khi dispatch và dữ liệu từ action phải được coi là có contract. Để Effect luôn xử lý cả trường hợp service throw đồng bộ, có thể dùng `defer(() => api.loadPage(query))`; phần tiếp theo chọn cách đó.

## 7. Effect phát đúng một trong hai action kết quả

Một Effect nhận action yêu cầu, thực hiện I/O và **trả Observable<Action>**. Với GET theo bộ lọc mới nhất, `switchMap` là lựa chọn phù hợp.

```ts
// rentals.effects.ts
import { Injectable, inject } from '@angular/core';
import {
  Actions, createEffect, ofType
} from '@ngrx/effects';
import {
  catchError, defer, map, of, switchMap
} from 'rxjs';
import { RentalsApi } from './rentals.api';
import {
  rentalsLoadRequested,
  rentalsLoadSucceeded,
  rentalsLoadFailed
} from './rentals.actions';
import {
  toLoadFailure
} from './rentals.failure';

@Injectable()
export class RentalsEffects {
  private readonly actions$ = inject(Actions);
  private readonly api = inject(RentalsApi);

  readonly load$ = createEffect(() =>
    this.actions$.pipe(
      ofType(rentalsLoadRequested),
      switchMap(({ query, queryKey, requestId }) =>
        defer(() => this.api.loadPage(query)).pipe(
          map(page =>
            rentalsLoadSucceeded({
              requestId,
              queryKey,
              page
            })
          ),
          catchError((error: unknown) => of(
            rentalsLoadFailed({
              requestId,
              queryKey,
              failure: toLoadFailure(error)
            })
          ))
        )
      )
    )
  );
}
```

**Tại sao các toán tử ở vị trí này?**

- `ofType(rentalsLoadRequested)` xác định rõ sự kiện kích hoạt.
- `switchMap` tạo subscription cho GET mới và unsubscribe GET đang chờ khi một action mới đến. Nó phù hợp với màn hình “chỉ dữ liệu query hiện hành”.
- `defer()` trì hoãn gọi method service tới lúc inner được subscribe; guard ném exception đồng bộ từ service vẫn trở thành lỗi Observable để `catchError` xử lý.
- `map()` biến **response thành công** thành action chứa request metadata + dữ liệu.
- `catchError()` được đặt **bên trong** nhánh `switchMap` để một lần lỗi không kết thúc `Actions` stream bên ngoài.
- `of(failureAction)` phát một action bình thường mà NgRx sẽ dispatch theo mặc định.

### Có nên gọi store.dispatch() bên trong Effect?

Không cần khi Effect được khai báo dạng `createEffect(() => actions$.pipe(...))` như trên. Effect trả action, NgRx Effects tự dispatch emission thành action mới:

```ts
// Tránh việc dispatch thủ công trong tap rồi trả thêm action:
// tap(page => store.dispatch(rentalsLoadSucceeded(...))),
// map(page => rentalsLoadSucceeded(...)) // Có nguy cơ phát hai lần.
```

Với Effect chỉ ghi analytics hay storage mà **không phát action**, dùng `{ dispatch: false }`. Với Effect phát `Succeeded/Failed`, giữ mặc định dispatch để action kết quả đi qua reducer.

## 8. Reducer phải kiểm tra kết quả thuộc yêu cầu hiện hành

Một Effect dùng `switchMap` đã giúp không nhận response cũ từ nhánh GET bị unsubscribe. Tuy nhiên reducer vẫn nên có **lớp bảo vệ theo request metadata** khi dữ liệu có thể đến từ cache, một Effect khác, WebSocket hoặc sự kiện replay:

```ts
// rentals.reducer.ts
import { createReducer, on } from '@ngrx/store';
import {
  RentalPage, RentalQuery
} from './rentals.models';
import {
  LoadFailure
} from './rentals.failure';
import {
  rentalsLoadRequested,
  rentalsLoadSucceeded,
  rentalsLoadFailed
} from './rentals.actions';

export interface ActiveRentalRequest {
  readonly requestId: string;
  readonly queryKey: string;
  readonly query: RentalQuery;
}

export type RentalsLoadState =
  | { readonly kind: 'idle' }
  | { readonly kind: 'loading'; readonly request: ActiveRentalRequest }
  | {
      readonly kind: 'success';
      readonly request: ActiveRentalRequest;
      readonly page: RentalPage;
    }
  | {
      readonly kind: 'error';
      readonly request: ActiveRentalRequest;
      readonly failure: LoadFailure;
    };

export interface RentalsFeatureState {
  readonly load: RentalsLoadState;
}

export const initialRentalsFeatureState: RentalsFeatureState = {
  load: { kind: 'idle' }
};

function matchesCurrent(
  state: RentalsFeatureState,
  requestId: string,
  queryKey: string
): boolean {
  const load = state.load;
  return load.kind === 'loading' &&
    load.request.requestId === requestId &&
    load.request.queryKey === queryKey;
}

export const rentalsReducer = createReducer(
  initialRentalsFeatureState,

  on(rentalsLoadRequested, (_state, { query, queryKey, requestId }) => ({
    load: {
      kind: 'loading' as const,
      request: {
        query: { ...query },
        queryKey,
        requestId
      }
    }
  })),

  on(rentalsLoadSucceeded, (state, { requestId, queryKey, page }) => {
    if (!matchesCurrent(state, requestId, queryKey)) {
      return state; // Không nhận result đã lỗi thời.
    }

    const current = state.load;
    if (current.kind !== 'loading') return state;

    return {
      ...state,
      load: {
        kind: 'success' as const,
        request: current.request,
        page: {
          ...page,
          items: [...page.items]
        }
      }
    };
  }),

  on(rentalsLoadFailed, (state, { requestId, queryKey, failure }) => {
    if (!matchesCurrent(state, requestId, queryKey)) {
      return state;
    }

    const current = state.load;
    if (current.kind !== 'loading') return state;

    return {
      ...state,
      load: {
        kind: 'error' as const,
        request: current.request,
        failure: { ...failure }
      }
    };
  })
);
```

Reducer không cần HTTP, Angular DI, đồng hồ hoặc navigation. Chỉ với state/action, nó biết liệu có được chấp nhận action result hay không.

**Vì sao dùng discriminated union `idle/loading/success/error`?** UI không thể truy cập `page` trước khi thành công hoặc `failure` khi chưa lỗi. TypeScript thu hẹp kiểu theo `load.kind`; không cần đồng bộ bốn cờ `isLoading/isSuccess/hasError/data` có thể tạo những tổ hợp trái ngược.

### Chính sách state cũ khi load mới

Ví dụ đặt `load = { kind: 'loading', request }` khi load mới nên **không giữ dữ liệu cũ trong state hiển thị**. Đây là lựa chọn đơn giản:

```text
success(A) → loading(B) → success(B)
```

Nếu UX muốn “hiển thị A trong lúc làm mới B”, cần mô hình hóa rõ `stalePage` kèm key của A và cờ refreshing; tuyệt đối không render dữ liệu A dưới nhãn B mà không thông báo. Khi lỗi B, policy có thể hiển thị A kèm cảnh báo; nó là yêu cầu UX riêng, không phải tác dụng mặc định của Effect.

## 9. Selector dẫn xuất UI và tính toán dữ liệu

```ts
// rentals.selectors.ts
import {
  createFeatureSelector,
  createSelector
} from '@ngrx/store';
import {
  RentalsFeatureState
} from './rentals.reducer';

export const selectRentalsFeature =
  createFeatureSelector<RentalsFeatureState>('rentals');

export const selectLoad = createSelector(
  selectRentalsFeature,
  state => state.load
);

export const selectRentalsPageVm = createSelector(
  selectLoad,
  load => {
    switch (load.kind) {
      case 'idle':
        return { kind: 'idle' as const };
      case 'loading':
        return {
          kind: 'loading' as const,
          query: load.request.query
        };
      case 'error':
        return {
          kind: 'error' as const,
          code: load.failure.code,
          message: load.failure.message
        };
      case 'success': {
        const items = load.page.items;
        return {
          kind: 'ready' as const,
          items,
          totalCount: load.page.totalCount,
          page: load.page.page,
          pageTotalVnd: items.reduce(
            (total, item) =>
              total + item.dailyRateVnd * item.days,
            0
          ),
          isEmpty: items.length === 0
        };
      }
    }
  }
);
```

Selector chỉ tính từ state đã có. Nó **không gọi API để tìm dữ liệu còn thiếu** và không quyết định tự retry. Khi success với `items: []`, `isEmpty === true`; khi lỗi hoặc đang tải, UI hiển thị thông điệp theo nhánh tương ứng.

Nếu tổng tiền trên tất cả trang cần được hiển thị, hãy yêu cầu backend cung cấp `totalAmountVnd` theo bộ lọc; selector không thể tính chính xác tổng của những đơn mà client chưa tải.

## 10. Component phát yêu cầu và đọc kết quả bằng Signal

Một component Angular có thể tạo requestId cho những lần tải thuộc chính owner của màn hình. Ở đây dùng counter tăng đơn giản để thấy rõ cách tương quan yêu cầu:

```ts
// rentals-page.component.ts
import { Component, inject } from '@angular/core';
import { Store } from '@ngrx/store';
import {
  RentalQuery, RentalStatusFilter, queryKey
} from './rentals.models';
import { rentalsLoadRequested } from './rentals.actions';
import { selectRentalsPageVm } from './rentals.selectors';

@Component({
  selector: 'app-rentals-page',
  standalone: true,
  template: `
    <button type="button" (click)="load('all')">Tất cả</button>
    <button type="button" (click)="load('active')">Đang thuê</button>

    @let vm = page();
    @switch (vm.kind) {
      @case ('idle') {
        <p>Chọn bộ lọc để bắt đầu.</p>
      }
      @case ('loading') {
        <p role="status">Đang tải trang
          {{ vm.query.page }}...</p>
      }
      @case ('error') {
        <p role="alert">{{ vm.message }}</p>
      }
      @case ('ready') {
        @for (item of vm.items; track item.id) {
          <p>{{ item.id }} — {{ item.equipment }}</p>
        } @empty {
          <p>Không có đơn thuê trong trang này.</p>
        }
        <p>Trang {{ vm.page }}</p>
        <p>Tổng số đơn theo bộ lọc: {{ vm.totalCount }}</p>
        <p>Tổng tiền trên trang: {{ vm.pageTotalVnd }} VND</p>
      }
    }
  `
})
export class RentalsPageComponent {
  private readonly store = inject(Store);
  private requestSeq = 0;

  readonly page = this.store.selectSignal(selectRentalsPageVm);

  load(status: RentalStatusFilter): void {
    const query: RentalQuery = {
      status,
      page: 1,
      sort: 'newest'
    };

    const requestId = 'rentals-page-' + ++this.requestSeq;
    this.store.dispatch(rentalsLoadRequested({
      requestId,
      queryKey: queryKey(query),
      query
    }));
  }
}
```

**Điều kiện của counter:** ví dụ giả định một component/facade là **owner duy nhất** phát load cho slice `rentals`. Nếu nhiều component cùng tạo `rentals-page-1`, requestId có thể trùng. Dự án thực tế nên sử dụng ID factory dùng chung hoặc quy tắc tạo ID duy nhất theo scope đã định.

Component không subscribe HTTP, không tự lưu một bản `pageData` khác với Store. `selectSignal()` chuyển selector NgRx thành Signal chỉ đọc cho template. Một nút Retry có thể dispatch lại action với **requestId mới** và **cùng query**; chỉ nên làm vậy khi policy cho phép thử lại.

## 11. Bốn tình huống cần phân biệt trong lifecycle

### 11.1. Thành công với dữ liệu rỗng không phải thất bại

Server trả:

```json
{
  "items": [],
  "totalCount": 0,
  "page": 1
}
```

Đây là action `rentalsLoadSucceeded` bình thường: transport thành công và body đúng schema. Reducer chuyển `success`, selector `isEmpty = true`. Không tạo action failed chỉ vì `items.length === 0`.

Nếu server trả trang 3 rỗng nhưng tổng 8, cần quyết định UI điều hướng về trang hợp lệ hay hiển thị rỗng theo hợp đồng pagination; đó là **logic điều hướng**, không phải lý do tự biến response HTTP 200 thành lỗi transport.

### 11.2. HTTP 404 và dữ liệu không tồn tại

Với GET **chi tiết một rental**, 404 thường biểu thị tài nguyên không tồn tại; action failed có mã `NOT_FOUND` hữu ích. Với GET **danh sách**, API thông thường trả 200 + mảng rỗng cho kết quả không có mục. Không áp đặt “404 là empty” chung cho mọi endpoint.

### 11.3. HTTP 503 rồi người dùng tải lại

`catchError` ở inner stream phát action failed và kết thúc **inner Observable**; `Actions` bên ngoài vẫn sống. Lần `rentalsLoadRequested` tiếp theo có thể chạy lại và phát succeeded. Nếu đặt `catchError` bên ngoài `switchMap` rồi trả `of(failed)`, outer pipeline có thể complete sau lỗi đầu và không xử lý yêu cầu tiếp theo.

### 11.4. Request cũ bị hủy không nhất thiết là action failed

`switchMap` unsubscribe GET cũ khi yêu cầu mới đến. Với `HttpClient`, việc này thường hủy request ở phía client. Đây là **cancellation do chuyển sang lựa chọn mới**, không phải “server lỗi”:

```text
Requested(A) → Requested(B)
                ↳ unsubscribe GET(A)
                ↳ GET(B) → Succeeded(B)
```

Không tự phát `Failed(A)` chỉ vì A bị hủy bởi B. Reducer đã chuyển sang loading B. Nếu UI cần phân biệt “người dùng chủ động hủy” với lỗi, thiết kế **action cancel có định danh yêu cầu** và reducer tương ứng; action này nên phản ánh một sự kiện nghiệp vụ thực, không tự xem mọi unsubscribe là failure.

## 12. Vì sao request metadata rất quan trọng khi HTTP về sai thứ tự?

Giả sử:

```mermaid
sequenceDiagram
    participant U as Người dùng
    participant E as Effect
    participant H as HTTP
    participant R as Reducer
    U->>E: Requested A (req-10)
    E->>H: GET A
    U->>E: Requested B (req-11)
    E--xH: unsubscribe GET A
    E->>H: GET B
    H-->>E: Response B
    E->>R: Succeeded(req-11, B)
    Note over R: Chấp nhận req-11
    Note over R: Result req-10 nếu có từ nguồn khác sẽ bị từ chối
```

**Hai lớp bảo vệ độc lập:**

1. `switchMap` đảm bảo nhánh GET cũ không còn phát kết quả thông qua subscription Effect này.
2. Reducer kiểm tra `requestId/queryKey` để ngăn một action result từ nguồn khác hoặc bản ghi cũ được apply sai.

Nếu cùng query được Refresh hai lần:

```text
Request 21: active:1:newest
Request 22: active:1:newest
Response 22 về trước → reducer chỉ nhận requestId 22
Response 21 đến sau → reducer bỏ vì requestId 21 không còn active
```

**Giới hạn:** Một requestId được tạo ở frontend chỉ bảo vệ tính nhất quán của **state client**. Nó không chứng minh response backend thuộc đúng resource nếu API trả body sai ID. Với API đòi tính toàn vẹn, adapter phải kiểm tra body tương ứng khóa đã yêu cầu.

## 13. Thành công của mutation cần payload gì?

Không phải tất cả Effects đều tải danh sách. Xét tác vụ cập nhật ngày trả của một đơn thuê:

```text
PATCH /api/rentals/R-105
Body: { "dueDate": "2026-12-19" }
Response: { "id": "R-105", "dueDate": "2026-12-19", "version": 8 }
```

Một action success có thể:

```ts
export const rentalDueDateUpdated = createAction(
  '[Rentals API] Due Date Updated',
  props<{
    requestId: string;
    rentalId: string;
    dueDate: string;
    version: number;
  }>()
);
```

Không cần mang toàn bộ payload HTTP nếu reducer chỉ cập nhật `dueDate` và `version` của rental. Nhưng **phải mang metadata mà reducer cần**:

- `rentalId` xác định entity cập nhật.
- `dueDate` là giá trị server xác nhận, có thể khác draft người dùng vừa nhập.
- `version` hỗ trợ xử lý optimistic concurrency nếu backend cung cấp.
- `requestId` gắn kết quả với một thao tác đang chờ, tránh kết quả cũ ghi đè phiên bản mới.

### Failure của mutation nên có thông tin nào?

```ts
export type UpdateFailureCode =
  | 'VALIDATION'
  | 'CONFLICT'
  | 'FORBIDDEN'
  | 'NETWORK'
  | 'UNKNOWN';

export const rentalDueDateUpdateFailed = createAction(
  '[Rentals API] Due Date Update Failed',
  props<{
    requestId: string;
    rentalId: string;
    code: UpdateFailureCode;
    message: string;
  }>()
);
```

Với HTTP 409 conflict, code `CONFLICT` có thể hướng UI tải lại dữ liệu mới nhất hoặc hiển thị giải quyết xung đột. Với 422 validation, có thể cần **fieldErrors** đã được kiểm tra schema, ví dụ `{ dueDate: 'Ngày không hợp lệ' }`; không lưu tùy tiện toàn bộ server body vì có thể chứa chi tiết kỹ thuật hoặc dữ liệu nhạy cảm.

### Không dùng switchMap cho mọi mutation

Với GET truy vấn, `switchMap` giúp latest-wins. Với POST tạo đơn, PATCH cập nhật hay lệnh thanh toán, unsubscribe **không đồng nghĩa backend hủy thao tác**. Lựa chọn toán tử phụ thuộc semantics:

| Toán tử | Hành vi | Khi cân nhắc |
| --- | --- | --- |
| `switchMap` | Bỏ subscription cũ, dùng mới | GET tìm kiếm, bộ lọc, route mới nhất |
| `exhaustMap` | Bỏ yêu cầu mới khi một request đang chạy | Chặn bấm submit trùng trong cùng owner |
| `concatMap` | Xếp hàng và thực hiện tuần tự | Những cập nhật phải giữ thứ tự |
| `mergeMap` | Cho nhiều request chạy song song | Các lệnh độc lập theo nhiều entity |

Với mutation quan trọng, cần idempotency key, version kiểm soát xung đột và validation backend theo nghiệp vụ. Action success phải biểu diễn **điều server đã xác nhận**, không chỉ “đã dispatch”.

## 14. Không phát quá nhiều action kết quả một cách vô ý

Một Effect kết hợp nhiều endpoint có thể phát hơn một emission. Ví dụ:

```ts
// Anti-pattern khi service trả stream cập nhật liên tục:
// api.watchRentals().pipe(
//   map(items => rentalsLoadSucceeded({ ... }))
// )
```

Nếu Observable trả nhiều giá trị, nó có thể phát nhiều success cho cùng request, điều này **không nhất thiết sai**, nhưng phải có semantics rõ ràng. Với HTTP GET một response, mong đợi thường là:

```text
1 Requested → tối đa 1 Succeeded hoặc 1 Failed
              (có thể không có kết quả nếu bị cancel)
```

Với WebSocket/SSE stream liên tục, nên dùng action như `rentalsSnapshotReceived` hoặc `rentalChanged` cho mỗi thông điệp, không gọi mọi event là “load succeeded” nếu UI cần phân biệt việc kết nối thành công và các bản cập nhật dữ liệu sau đó.

### Side effect không phát action

Analytics, logging an toàn hoặc ghi storage không cần phản hồi vào Store có thể dùng:

```ts
// Phác thảo: action đã được khai báo trong module liên quan.
readonly analytics$ = createEffect(() =>
  this.actions$.pipe(
    ofType(rentalsLoadSucceeded),
    tap(({ requestId }) => {
      this.analytics.track('rentals_loaded', { requestId });
    })
  ),
  { dispatch: false }
);
```

Trong đoạn phác thảo giả định đã import `tap` và inject `analytics`. Đây là **tác động của sự kiện**, không phải một action kết quả giả cần dispatch. Với analytics có khả năng throw, xử lý lỗi ở ranh giới để lỗi tracking không ảnh hưởng luồng action nghiệp vụ.

## 15. Nếu muốn retry, nên phát action nào?

Có hai mô hình:

1. **Retry ở trong Effect** (cho lỗi mạng tạm thời, có giới hạn): một `Requested` có thể đợi nhiều lần HTTP thử lại, rồi mới phát `Succeeded` hoặc `Failed` khi hết khả năng.
2. **Retry do người dùng**: sau `Failed`, user nhấn Thử lại → dispatch `Requested` **mới**, với requestId mới. State chuyển loading, hoàn toàn minh bạch.

```text
Requested(req-1) → HTTP 503 → Failed(req-1)
User nhấn Thử lại
Requested(req-2) → HTTP 200 → Succeeded(req-2)
```

Không nên tạo vòng `Failed → Requested → Failed → ...` không giới hạn ngay trong Effects. Với retry tự động, cần giới hạn số lần, backoff hợp lý, khả năng dừng khi người dùng đổi route và phân biệt lỗi có thể thử lại. HTTP 401, 403 hoặc 422 validation thường không được retry vô hạn theo mặc định.

### Khi chưa phát được kết quả thất bại

Một lỗi có thể bị bỏ quên:

```ts
// Không nên: lỗi bị nuốt khiến state có thể đứng ở loading.
// catchError(() => EMPTY)
```

Nếu nghiệp vụ thực sự muốn **im lặng** (ví dụ tải gợi ý không quan trọng), state tương ứng phải được thiết kế để không mắc kẹt: phát một action “gợi ý không có sẵn”, hoặc đặt trạng thái không yêu cầu hiển thị lỗi. Với lệnh load quan trọng, nên phát `Failed` khi thất bại thay vì nuốt lỗi.

## 16. Kiểm thử reducer: result được nhận đúng và lỗi không ghi đè

Unit test reducer không cần TestBed, HTTP, Router hoặc thời gian thật. Đây là phần kiểm chứng quan trọng nhất cho **hợp đồng payload**.

```ts
// rentals.reducer.spec.ts
import {
  rentalsReducer,
  initialRentalsFeatureState
} from './rentals.reducer';
import {
  rentalsLoadRequested,
  rentalsLoadSucceeded,
  rentalsLoadFailed
} from './rentals.actions';
import {
  RentalPage, queryKey
} from './rentals.models';

describe('rentalsReducer - action correlation', () => {
  const query = {
    status: 'active' as const,
    page: 2,
    sort: 'newest' as const
  };

  const page: RentalPage = {
    items: [{
      id: 'R-105',
      equipment: 'Máy ảnh',
      dailyRateVnd: 120000,
      days: 2
    }],
    totalCount: 42,
    page: 2
  };

  function requested(requestId: string) {
    return rentalsLoadRequested({
      requestId,
      queryKey: queryKey(query),
      query
    });
  }

  it('nhận đúng dữ liệu success của request hiện hành', () => {
    const loading = rentalsReducer(
      initialRentalsFeatureState,
      requested('req-1')
    );

    const result = rentalsReducer(
      loading,
      rentalsLoadSucceeded({
        requestId: 'req-1',
        queryKey: queryKey(query),
        page
      })
    );

    expect(result.load.kind).toBe('success');
    if (result.load.kind !== 'success') return;
    expect(result.load.page.totalCount).toBe(42);
    expect(result.load.page.items[0].id).toBe('R-105');
  });

  it('bỏ success cũ dù hai lượt cùng queryKey', () => {
    const afterFirst = rentalsReducer(
      initialRentalsFeatureState, requested('req-1')
    );
    const afterRefresh = rentalsReducer(
      afterFirst, requested('req-2')
    );

    const oldSuccess = rentalsLoadSucceeded({
      requestId: 'req-1',
      queryKey: queryKey(query),
      page
    });

    expect(rentalsReducer(afterRefresh, oldSuccess))
      .toBe(afterRefresh);
  });

  it('bỏ failed của request cũ, giữ loading request mới', () => {
    const state = rentalsReducer(
      initialRentalsFeatureState, requested('req-2')
    );
    const oldFailure = rentalsLoadFailed({
      requestId: 'req-1',
      queryKey: queryKey(query),
      failure: {
        code: 'SERVER',
        httpStatus: 503,
        message: 'Không thể tải danh sách đơn thuê.'
      }
    });

    expect(rentalsReducer(state, oldFailure)).toBe(state);
    expect(state.load.kind).toBe('loading');
  });

  it('nhận failure của yêu cầu hiện hành', () => {
    const state = rentalsReducer(
      initialRentalsFeatureState, requested('req-2')
    );
    const failed = rentalsReducer(state, rentalsLoadFailed({
      requestId: 'req-2',
      queryKey: queryKey(query),
      failure: {
        code: 'NETWORK',
        httpStatus: 0,
        message: 'Không thể kết nối máy chủ.'
      }
    }));

    expect(failed.load.kind).toBe('error');
    if (failed.load.kind !== 'error') return;
    expect(failed.load.failure.code).toBe('NETWORK');
  });
});
```

Các test kiểm chứng điều mà `switchMap` **không thể tự bảo đảm nếu action result được dispatch từ nhiều nguồn**: reducer từ chối action không thuộc request hiện hành. Kiểm tra `toBe(sameState)` còn cho thấy reducer không tạo state mới vô ích khi bỏ result cũ.

## 17. Kiểm thử Effects với Subject: phát đúng action, không nuốt lỗi

Sử dụng `provideMockActions()` và fake API để chủ động cho request thành công/thất bại, không dùng mạng:

```ts
// rentals.effects.spec.ts
import { TestBed } from '@angular/core/testing';
import { HttpErrorResponse } from '@angular/common/http';
import { provideMockActions } from '@ngrx/effects/testing';
import { Action } from '@ngrx/store';
import { Subject } from 'rxjs';
import { RentalsEffects } from './rentals.effects';
import { RentalsApi } from './rentals.api';
import {
  rentalsLoadRequested,
  rentalsLoadSucceeded,
  rentalsLoadFailed
} from './rentals.actions';
import {
  RentalPage, RentalQuery, queryKey
} from './rentals.models';

describe('RentalsEffects - result actions', () => {
  let actions$: Subject<Action>;
  let effect: RentalsEffects;
  let responses: Subject<RentalPage>[];

  const query: RentalQuery = {
    status: 'active',
    page: 2,
    sort: 'newest'
  };

  const page: RentalPage = {
    items: [{
      id: 'R-105', equipment: 'Máy ảnh',
      dailyRateVnd: 120000, days: 2
    }],
    totalCount: 42,
    page: 2
  };

  beforeEach(() => {
    actions$ = new Subject<Action>();
    responses = [];

    TestBed.configureTestingModule({
      providers: [
        RentalsEffects,
        provideMockActions(() => actions$),
        {
          provide: RentalsApi,
          useValue: {
            loadPage: (_query: RentalQuery) => {
              const stream = new Subject<RentalPage>();
              responses.push(stream);
              return stream.asObservable();
            }
          }
        }
      ]
    });

    effect = TestBed.inject(RentalsEffects);
  });

  afterEach(() => {
    actions$.complete();
    responses.forEach(stream => stream.complete());
  });

  function ask(id: string): void {
    actions$.next(rentalsLoadRequested({
      requestId: id,
      queryKey: queryKey(query),
      query
    }));
  }

  it('phát Succeeded có đủ requestId, key và page', () => {
    const emitted: Action[] = [];
    const sub = effect.load$.subscribe(a => emitted.push(a));

    ask('req-1');
    responses[0].next(page);

    expect(emitted).toEqual([
      rentalsLoadSucceeded({
        requestId: 'req-1',
        queryKey: queryKey(query),
        page
      })
    ]);
    sub.unsubscribe();
  });

  it('phát Failed khi HTTP 503 và vẫn nhận request mới', () => {
    const emitted: Action[] = [];
    const sub = effect.load$.subscribe(a => emitted.push(a));

    ask('req-1');
    responses[0].error(new HttpErrorResponse({
      status: 503,
      statusText: 'Service Unavailable'
    }));

    expect(emitted).toEqual([
      rentalsLoadFailed({
        requestId: 'req-1',
        queryKey: queryKey(query),
        failure: {
          code: 'SERVER',
          httpStatus: 503,
          message: 'Không thể tải danh sách đơn thuê.'
        }
      })
    ]);

    ask('req-2');
    responses[1].next(page);
    expect(emitted[1]).toEqual(rentalsLoadSucceeded({
      requestId: 'req-2',
      queryKey: queryKey(query),
      page
    }));
    sub.unsubscribe();
  });

  it('bỏ emission cũ sau khi request mới thay thế', () => {
    const emitted: Action[] = [];
    const sub = effect.load$.subscribe(a => emitted.push(a));

    ask('req-1');
    const old = responses[0];

    ask('req-2');
    const current = responses[1];

    current.next(page);
    old.next({
      items: [],
      totalCount: 0,
      page: 2
    });

    expect(emitted).toEqual([
      rentalsLoadSucceeded({
        requestId: 'req-2',
        queryKey: queryKey(query),
        page
      })
    ]);
    sub.unsubscribe();
  });
});
```

Ở test cuối, `old.next()` cố phát sau khi `switchMap` đã unsubscribe observer của stream cũ. Không có action `req-1` nào được phát thêm. Đây là test về **luồng Observable**, không phải bằng chứng backend HTTP thật đã ngừng xử lý.

## 18. Kiểm thử HTTP bằng HttpTestingController

Khi cần xác minh URL, params và cancellation của `HttpClient`, dùng backend testing:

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

  it('giữ dữ liệu page và totalCount trong response', () => {
    const query: RentalQuery = {
      status: 'active', page: 2, sort: 'newest'
    };
    let actual: RentalPage | undefined;
    api.loadPage(query).subscribe(page => {
      actual = page;
    });

    const request = httpMock.expectOne(req =>
      req.url === '/api/rentals' &&
      req.method === 'GET' &&
      req.params.get('status') === 'active' &&
      req.params.get('page') === '2' &&
      req.params.get('sort') === 'newest'
    );
    request.flush({
      items: [{
        id: 'R-105', equipment: 'Máy ảnh',
        dailyRateVnd: 120000, days: 2
      }],
      totalCount: 42,
      page: 2
    });

    expect(actual?.items.length).toBe(1);
    expect(actual?.totalCount).toBe(42);
  });

  it('body sai schema đi vào nhánh error, không giả success', () => {
    const query: RentalQuery = {
      status: 'all', page: 1, sort: 'newest'
    };
    let failed = false;
    api.loadPage(query).subscribe({
      error: () => { failed = true; }
    });

    httpMock.expectOne(req =>
      req.url === '/api/rentals' &&
      req.params.get('status') === 'all'
    ).flush({
      items: [{ id: 'R-1', dailyRateVnd: '120000' }],
      totalCount: 1,
      page: 1
    });

    expect(failed).toBeTrue();
  });
});
```

Các test này chỉ kiểm tra API adapter. Unit test Effect ở phần 17 kiểm tra **action success/failure**, còn reducer test kiểm tra **state chấp nhận kết quả đúng yêu cầu**. Khi kết hợp Store+Effects thật, nên thêm một integration test xác minh action Requested tạo đúng một HTTP GET và state trở thành success/error sau `flush()`. Cách tách tầng giúp xác định lỗi ở hợp đồng HTTP, phép ánh xạ lỗi hay reducer.

### Tránh flush một request đã hủy

Trong integration test đổi nhanh A → B, có thể giữ:

```ts
// Phác thảo bên trong test đã cấu hình Store/Effects/HTTP:
// const a = httpMock.expectOne('/api/rentals?...');
// store.dispatch(loadB);
// expect(a.cancelled).toBeTrue();
// const b = httpMock.expectOne(...);
// b.flush(validPage);
```

Không gọi `a.flush(...)` sau khi `a.cancelled === true`: testing backend có thể từ chối flush request đã hủy. Nếu cần giả lập một nguồn cố phát response cũ sau khi bị unsubscribe, hãy dùng `Subject` ở unit test Effect như phần 17.

## 19. Lỗi phổ biến khi phát action kết quả

| Anti-pattern | Hệ quả | Cách sửa |
| --- | --- | --- |
| Success chỉ chứa `items` | Mất totalCount và khóa truy vấn | Mang dữ liệu nguồn và correlation cần thiết |
| Failure chỉ chứa chuỗi chung `"Error"` | UI không phân biệt network/permission/not found | Dùng mã lỗi có cấu trúc |
| Dispatch nguyên `HttpErrorResponse` | Khó serialize, nguy cơ lộ thông tin | Chuẩn hóa `LoadFailure` trong Effect/adapter |
| `catchError(() => EMPTY)` | Có thể kẹt loading | Phát Failed hoặc thiết kế state “silent unavailable” |
| `catchError` ngoài `switchMap` | Luồng action có thể complete sau lỗi | Đặt trong inner HTTP |
| Effect `tap(store.dispatch(...))` rồi `map(action)` | Có thể dispatch trùng | Return action từ Effect |
| Không có requestId khi refresh cùng query | Result cũ có thể được chấp nhận | Request ID/revision riêng cho mỗi lượt |
| Reducer chỉ kiểm key nhưng không kiểm version | Khó phân biệt hai lần refresh cùng bộ lọc | So requestId + queryKey |
| Treat HTTP 200 với `items=[]` là Failed | Hiển thị lỗi sai | Succeeded, UI ready/empty |
| Treat mọi HTTP 404 là danh sách rỗng | Che lỗi hợp đồng API | Theo semantics từng endpoint |
| Dùng `switchMap` cho lệnh thanh toán rồi nghĩ server đã hủy | Mutation có thể đã xảy ra | Semantics/idempotency backend |
| Success không mang ID khi cập nhật entity | Reducer không biết bản ghi nào đổi | Mang ID và dữ liệu server xác nhận |
| Failure thiếu ID của thao tác | Không gắn lỗi vào form/đơn đúng | Correlation và mã lỗi phù hợp |
| Dùng message để điều khiển logic | Locale thay đổi làm logic sai | Mã lỗi ổn định, message chỉ để hiển thị |
| Action chứa secret/raw response | Có thể lộ qua log/DevTools | Tối thiểu hóa payload |
| Mặc định mọi Observable chỉ phát một lần | Có thể dispatch nhiều success | Xác định semantics single-shot vs streaming |
| Đặt retry vô hạn trong Effect | Request bão hòa, khó dừng | Retry giới hạn, backoff và policy |

## 20. Bài thực hành: tìm kiếm đơn thuê, lỗi và refresh

Ứng dụng có URL:

```text
/rentals?status=active&page=2&sort=newest
```

Backend trả:

```json
{
  "items": [
    {"id": "R-21", "equipment": "Máy ảnh", "dailyRateVnd": 80000, "days": 3},
    {"id": "R-22", "equipment": "Máy chiếu", "dailyRateVnd": 50000, "days": 1}
  ],
  "totalCount": 48,
  "page": 2
}
```

Người dùng có thể đổi bộ lọc ngay khi GET đang chờ, nhấn Refresh hai lần trên cùng query, hoặc gặp HTTP 503 rồi thử lại. Khi chỉnh một đơn, backend có thể trả 409 conflict với version mới.

**Yêu cầu:**

1. Định nghĩa `RentalQuery`, `RentalPage` và một state union `idle/loading/success/error`. Giữ `totalCount` từ backend, không thay bằng `items.length`.
2. Tạo `loadRequested` mang `query`, `queryKey` và `requestId`. Nêu rõ owner tạo requestId và bảo đảm tính duy nhất.
3. Tạo `loadSucceeded` mang `requestId/queryKey/page`. Cho ví dụ success rỗng và giải thích vì sao nó khác failed.
4. Tạo `loadFailed` mang `requestId/queryKey/failure`, với code network, unauthorized, not found, server và invalid response theo policy đã chọn.
5. Viết Effect dùng `switchMap` cho GET hiện hành; đặt `catchError` trong inner pipeline. Thử HTTP 503 rồi phát yêu cầu mới và xác nhận Effect vẫn hoạt động.
6. Viết reducer guard cả requestId lẫn queryKey; test result của lượt Refresh cũ không ghi đè lượt mới dù queryKey giống nhau.
7. Viết selector tính tổng tiền các đơn **trên trang đã tải**; UI chỉ có nhánh empty khi `success` với `items.length === 0`.
8. Với PATCH đơn thuê, thiết kế action success mang ID entity, ngày server xác nhận và version; failure mang request ID, entity ID và code conflict. Giải thích vì sao HTTP mutation không được xem như GET có thể “hủy an toàn”.
9. Viết test Effect với `Subject` để cho response B đến trước A, và test HTTP adapter bằng `HttpTestingController`.

**Dữ kiện tự đối chiếu:**

- R-21: `3 × 80.000 = 240.000 VND`.
- R-22: `1 × 50.000 = 50.000 VND`.
- Tổng tiền **trang 2**: **290.000 VND**.
- Số mục nhận được: **2**, tổng số đơn khớp bộ lọc: **48**.
- Nếu lượt `req-101` và `req-102` cùng `queryKey = active:2:newest`, reducer chỉ chấp nhận response có `requestId` đang active (giả định req-102 là lượt mới).
- Nếu `req-102` thất bại HTTP 503, state chuyển error của req-102; `req-103` là lượt retry mới, không tiếp tục dùng ID đã thất bại.

Không dùng dữ liệu từ một trang để khẳng định tổng tiền của tất cả 48 đơn. Không coi UI disable nút sửa là kiểm tra quyền: backend vẫn phải xác minh và kiểm tra version khi PATCH.

## 21. Checklist khi review NgRx Effects

1. **Có action Requested tường minh?** User/route/facade xác định khi nào thực hiện công việc.
2. **Succeeded mang đủ thông tin?** Dữ kiện server cần lưu, ID entity/query và metadata nguồn như totalCount/version.
3. **Failed mang thông tin hành động được?** Mã lỗi ổn định, message an toàn và correlation.
4. **Action payload là dữ liệu thuần?** Không `HttpErrorResponse`, Promise, Observable, File/DOM không cần thiết hoặc secret.
5. **Có phân biệt queryKey và requestId?** Bộ tham số khác với lượt refresh của cùng bộ tham số.
6. **Correlation ID thực sự duy nhất trong scope?** Tránh hai owner cùng tạo `req-1`.
7. **Reducer có guard stale response?** Result không thuộc request hiện hành phải bị bỏ.
8. **Đã phân biệt empty/success/error?** Mảng rỗng hợp lệ không phải thất bại.
9. **catchError đặt trong inner stream?** Lỗi một request không giết nguồn Actions.
10. **Effect có trả action, không tự dispatch hai lần?** `createEffect()` mặc định dispatch emission.
11. **Toán tử phù hợp nghiệp vụ?** `switchMap` cho latest GET; mutation có policy riêng.
12. **Cancellation không bị xem thành server failure?** Unsubscribe do chuyển query không nhất thiết phát Failed.
13. **Có retry policy?** Phân biệt lỗi có thể thử lại, giới hạn số lần và ID của từng lượt.
14. **Decoder ở ranh giới HTTP?** Generic TypeScript không xác minh JSON runtime.
15. **Action mutation có version/ID server xác nhận?** Không dùng bản nháp như dữ liệu chắc chắn đã lưu.
16. **Có test riêng ba tầng?** Reducer correlation, Effect output actions, HTTP contract.
17. **Có test phản hồi sai thứ tự?** B thành công trước A, lỗi cũ không ghi đè mới.
18. **Có test lỗi rồi thành công?** 503 không làm Effect ngừng phục vụ request tiếp theo.
19. **Có giữ dữ liệu tối thiểu?** Không đưa stack trace, token hoặc raw response nhạy cảm vào DevTools.
20. **Có xác định UI policy?** Giữ/ẩn stale data, lỗi gắn form, empty state và nút Thử lại.

## Kết luận

**NgRx Effect không chỉ gọi API; nó biến kết quả bất đồng bộ thành một sự kiện có thể xử lý nhất quán trong Store.** Action thành công phải mang dữ liệu **đã được xác nhận** cùng định danh cần thiết để reducer cập nhật đúng entity, trang hoặc request. Action thất bại phải mang **một mô hình lỗi thuần, có ý nghĩa và an toàn**, cùng correlation để không gắn lỗi của yêu cầu cũ lên màn hình mới. Với truy vấn latest-wins, `switchMap`, `catchError` đặt trong inner Observable và reducer guard theo `requestId/queryKey` là các lớp bảo vệ bổ sung; với mutation, cần semantics/idempotency riêng. Khi kết hợp action có kiểu, reducer thuần, selector/Signal dẫn xuất và kiểm thử chủ động thứ tự response, ứng dụng Angular có thể hiển thị đúng cả thành công, lỗi, rỗng, retry và chuyển bộ lọc nhanh — đúng mục tiêu của `ANGULAR_REACTIVE_PROGRAMMING`.

## Tài liệu tham khảo

- NgRx — [Effects](https://ngrx.io/guide/effects): tạo Effect, `ofType` và quản lý tác động bất đồng bộ.
- NgRx — [Actions](https://ngrx.io/guide/store/actions): `createAction()`, `props()` và thiết kế action có kiểu.
- NgRx — [Reducers](https://ngrx.io/guide/store/reducers): cập nhật state thuần dựa trên action.
- NgRx — [Selectors](https://ngrx.io/guide/store/selectors): dữ liệu dẫn xuất và memoization.
- NgRx — [Testing Effects](https://ngrx.io/guide/effects/testing): `provideMockActions()` và kiểm thử action phát ra.
- Angular — [HTTP client](https://angular.dev/guide/http): `HttpClient` và xử lý response.
- Angular — [HTTP testing](https://angular.dev/guide/http/testing): `HttpTestingController`, `flush()` và cancellation.
- RxJS — [switchMap](https://rxjs.dev/api/operators/switchMap): thay thế inner Observable theo emission mới.
