# Quản lý nhiều yêu cầu cùng loại bằng request ID hoặc entity ID

Một màn hình Angular quản lý thiết bị cho thuê cho phép mở đồng thời chi tiết của nhiều thiết bị. Người dùng mở **E-14** và **E-27**; cả hai đều cần HTTP GET tới cùng một kiểu endpoint. Trong lúc E-14 vẫn đang tải, người dùng bấm **Tải lại E-14**. Lần tải mới có thể trả về trước lần tải cũ. Nếu NgRx Store chỉ giữ một cờ `loading` và một biến `selectedEquipment`, kết quả E-27 có thể ghi đè E-14; nếu chỉ ghi `success` theo `entityId`, phản hồi **E-14 cũ** có thể ghi đè **E-14 mới**.

Giải pháp không phải dùng một toán tử RxJS duy nhất cho mọi trường hợp. Ta cần phân biệt:

- **`entityId`** — *đang tải tài nguyên nào?* Ví dụ E-14 hoặc E-27.
- **`requestId`** — *đang xử lý lượt tải nào của tài nguyên ấy?* Ví dụ `req-a1` hoặc `req-a2`.
- **`scopeEpoch`** — *request thuộc lần đăng nhập/tenant/ngữ cảnh nào?* Cùng E-14 nhưng sang phiên khác không được tái dùng kết quả cũ.
- **Chính sách concurrency** — cùng entity cần “latest wins” hay bỏ lượt nhấn trùng; khác entity có được chạy đồng thời không?

Bài thuộc chương **NgRx Effects** của module **ANGULAR_REACTIVE_PROGRAMMING**. Module tập trung tổ chức trạng thái và luồng sự kiện với **Signals, RxJS và NgRx**, kết hợp dữ liệu đồng bộ/bất đồng bộ, kiểm soát đăng ký, hủy request cũ và kiểm thử những chuyển đổi state. Chủ đề trực tiếp của bài là **quản lý nhiều yêu cầu cùng loại bằng request ID hoặc entity ID**, với hợp đồng action, reducer guard, Effect, selector, UI và test xuyên suốt.

Các ví dụ sử dụng Angular standalone, NgRx Store/Effects, RxJS và TypeScript `strict`. API, thiết bị và số liệu chỉ là tình huống học tập. **Backend luôn phải kiểm tra quyền xem theo user/tenant và entity ID**; cơ chế hủy/guard của frontend không phải hệ thống phân quyền.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích chính xác khác biệt giữa **định danh thực thể**, **định danh một lần yêu cầu** và **định danh ngữ cảnh**.
2. Nhận diện lỗi `switchMap` toàn cục làm hủy sai request khác ID và lỗi `mergeMap` toàn cục gây phản hồi cũ ghi đè mới.
3. Thiết kế action `Load Requested/Loaded/Load Failed` có đủ `entityId`, `requestId` và `scopeEpoch`.
4. Mô hình hóa **trạng thái theo từng entity ID** bằng discriminated union và reducer thuần.
5. Chỉ áp dụng response khi **entity ID, request ID và scope** đều còn hợp lệ.
6. Viết NgRx Effect cho phép **khác entity chạy song song**, trong khi **request mới cùng entity hủy lượt trước**.
7. Phân biệt guard kết quả và cancellation tài nguyên; biết giới hạn của HTTP abort đối với backend.
8. Thiết kế selector theo ID và VM để các card/detail độc lập có `loading/error/success` riêng.
9. Chọn chiến lược `mergeMap`, `switchMap`, `exhaustMap`, `concatMap` theo nhu cầu nghiệp vụ và theo khóa.
10. Kiểm thử các thứ tự trả về bất lợi, logout/đổi tenant, lỗi riêng một ID, request trùng ID và tài nguyên được dọn đúng vòng đời.

## 2. Ba lớp định danh: entity, request và scope

| Trường | Trả lời | Ví dụ | Ý nghĩa vòng đời |
|---|---|---|---|
| `entityId` | Lấy bản ghi **nào**? | `E-14` | Có thể dùng lâu dài để tra dữ liệu/entity state |
| `requestId` | Đây là **lượt tải thứ mấy**? | `req-a1`, `req-a2` | Mới cho mỗi lượt cần phân biệt; gắn vào action kết quả |
| `scopeEpoch` | Yêu cầu thuộc **ngữ cảnh nào**? | `7`, `8` | Tăng khi đổi user/tenant/phiên theo hợp đồng auth |

**Không dùng `entityId` thay `requestId`.** Hai GET cho E-14 vẫn có cùng entityId nhưng có thể đến theo thứ tự đảo ngược; reducer chỉ so entityId sẽ không phát hiện response cũ.

**Không dùng `requestId` thay `entityId`.** `req-a1` và `req-b1` có thể đang cùng tải E-14 và E-27. UI cần lưu/loading theo **tài nguyên**, không theo ID ngẫu nhiên của request rồi mất khả năng tra state ở E-14.

**Không dùng `scopeEpoch` làm quyền truy cập.** Epoch là số phiên bản trong app; nó giúp chặn response phiên cũ nhưng không chứng minh user có quyền với E-14. Server phải dùng session đã xác thực và kiểm tra authorization.

Ví dụ hai lần tải E-14 và một lần tải E-27:

```text
Epoch 7 (tenant A)

requestId=req-a1, entityId=E-14  ────────────────→ response cũ
requestId=req-b1, entityId=E-27  ────→ response E-27
requestId=req-a2, entityId=E-14     ─────→ response mới

Store hiện tại cho E-14 chờ req-a2:
  → req-a1 không được commit, dù đến sau.
Store hiện tại cho E-27 chờ req-b1:
  → req-b1 vẫn được commit, không bị request E-14 hủy.
```

## 3. Những lỗi thường gặp khi chỉ nhìn toán tử RxJS

Giả sử `loadRequests$` là luồng action yêu cầu tải, `api.load(id)` trả Observable HTTP.

### Lỗi 1 — `switchMap` trên mọi entity ID

```ts
// Chống mẫu khi card E-14 và E-27 cần tải song song.
loadRequests$.pipe(
  switchMap(action => api.load(action.entityId)),
);
```

Khi E-27 được yêu cầu trong lúc HTTP E-14 đang chạy, `switchMap` hủy HTTP E-14 **dù hai thiết bị độc lập**. Operator này chỉ phù hợp nếu **toàn màn hình có một truy vấn duy nhất** và mỗi request mới phải thay tất cả request cũ.

### Lỗi 2 — `mergeMap` không có correlation guard

```ts
// Có concurrency nhưng chưa giải quyết response cũ của cùng E-14.
loadRequests$.pipe(
  mergeMap(action => api.load(action.entityId)),
);
```

`mergeMap` cho nhiều request chạy cùng lúc. Nếu lượt `req-a1` của E-14 trả sau `req-a2`, một reducer vô điều kiện `items[entityId] = response` sẽ đưa dữ liệu **cũ** trở lại UI.

### Lỗi 3 — Một cờ loading cho nhiều request

```ts
interface FragileState {
  readonly loading: boolean;
  readonly item: Equipment | null;
  readonly error: string | null;
}
```

E-14 còn chờ nhưng E-27 vừa hoàn tất; đặt `loading = false` sẽ làm cả màn hình trông như đã tải xong. Lỗi E-27 còn có thể thay thông báo lỗi của E-14. Với nhiều tài nguyên hoạt động độc lập, cần **trạng thái theo khóa**, không phải một tập cờ toàn cục.

## 4. Mô hình domain và dữ liệu minh họa

Giả sử endpoint `GET /api/equipment/:id` trả thiết bị cho thuê theo ID:

```ts
// equipment.models.ts
export interface Equipment {
  readonly id: string;
  readonly title: string;
  readonly cityId: string;
  readonly pricePerDayVnd: number;
  readonly available: boolean;
}
```

Hai thiết bị độc lập:

| Entity ID | Tên thiết bị | Thành phố | Giá/ngày | Tình trạng |
|---|---|---|---:|---|
| `E-14` | Xe đạp địa hình | `HCM` | 60.000 VND | Sẵn sàng |
| `E-27` | Máy ảnh | `HN` | 120.000 VND | Sẵn sàng |

Kịch bản tải trong **cùng scope epoch 7**:

1. `LoadRequested(E-14, req-a1)` — response A1 chưa về.
2. `LoadRequested(E-27, req-b1)` — response B1 chưa về.
3. `LoadRequested(E-14, req-a2)` — người dùng tải lại E-14; **A1 trở nên lỗi thời**.
4. Response `req-b1` về cho E-27.
5. Response `req-a2` về cho E-14 với giá mới 65.000 VND.
6. Một callback ngoài hoặc response `req-a1` trả muộn với giá 60.000 VND.

Kết quả mong muốn: E-27 có dữ liệu B1, E-14 có giá **65.000 VND**, không bị A1 ghi đè về 60.000 VND. Đây là **một kịch bản chung có thứ tự**, không cộng giá của hai thiết bị thành một tổng nghiệp vụ.

## 5. Hợp đồng action: mang cả ID thực thể lẫn ID request

Sử dụng `createActionGroup` để phân biệt **nguồn UI phát yêu cầu** và **nguồn API trả kết quả**:

```ts
// equipment-details.actions.ts
import { createActionGroup, props } from '@ngrx/store';

export type EquipmentFailureCode =
  | 'NOT_FOUND'
  | 'NETWORK_OR_SERVER'
  | 'INVALID_RESPONSE';

export const EquipmentDetailsPageActions = createActionGroup({
  source: 'Equipment Details Page',
  events: {
    'Load Requested': props<{
      entityId: string;
      requestId: string;
      scopeEpoch: number;
    }>(),
  },
});

export const EquipmentDetailsApiActions = createActionGroup({
  source: 'Equipment Details API',
  events: {
    'Load Succeeded': props<{
      entityId: string;
      requestId: string;
      scopeEpoch: number;
      item: Equipment;
    }>(),
    'Load Failed': props<{
      entityId: string;
      requestId: string;
      scopeEpoch: number;
      reasonCode: EquipmentFailureCode;
    }>(),
  },
});

export const SessionActions = createActionGroup({
  source: 'Session',
  events: {
    'Context Activated': props<{ scopeEpoch: number }>(),
    'Signed Out': props<{ scopeEpoch: number }>(),
  },
});
```

Từng message có nghĩa:

- `[Equipment Details Page] Load Requested`: **ý định** tải entity đã được trang phát; chưa nói request đã thành công.
- `[Equipment Details API] Load Succeeded`: HTTP trả dữ liệu đã được parser kiểm tra và gắn **đúng requestId**.
- `[Equipment Details API] Load Failed`: lượt request không có kết quả hợp lệ; không được chuyển lỗi của E-27 thành lỗi của E-14.
- `[Session] Context Activated/Signed Out`: auth/session adapter đã xác minh một lần chuyển ngữ cảnh và tăng epoch.

Ví dụ action:

```ts
const loadA2 = EquipmentDetailsPageActions.loadRequested({
  entityId: 'E-14',
  requestId: 'req-a2',
  scopeEpoch: 7,
});

console.log(loadA2.type);
// '[Equipment Details Page] Load Requested'
```

### Vì sao phải giữ request ID qua API?

Nếu Effect tạo `requestId` mới khi HTTP hoàn tất, nó không còn nhận diện được **lượt yêu cầu đã thực sự tạo HTTP**. ID nên được sinh tại điểm dispatch intent (hoặc bởi một command handler quyết định duy nhất), đi qua request và quay về trong action kết quả **không thay đổi**.

`requestId` không nhất thiết phải được backend biết đối với GET, vì nó phục vụ ghép kết quả trong client. Nếu đưa nó vào header để tracing, backend phải hỗ trợ hợp đồng ấy. Cũng không được suy `requestId` là khóa idempotency cho POST; retry nghiệp vụ cần quy tắc riêng.

## 6. State theo entity ID: mỗi thiết bị có một trạng thái riêng

Thay vì `loading:boolean` toàn feature, lưu một dictionary **`byId[entityId]`**:

```ts
// equipment-details.state.ts
export type DetailEntry =
  | { readonly kind: 'loading'; readonly requestId: string }
  | {
      readonly kind: 'success';
      readonly requestId: string;
      readonly item: Equipment;
    }
  | {
      readonly kind: 'failure';
      readonly requestId: string;
      readonly reasonCode: EquipmentFailureCode;
    };

export interface EquipmentDetailsState {
  readonly scopeEpoch: number;
  readonly sessionActive: boolean;
  readonly byId: Readonly<Record<string, DetailEntry>>;
}

export const initialEquipmentDetailsState: EquipmentDetailsState = {
  scopeEpoch: 0,
  sessionActive: false,
  byId: {},
};
```

Không có entry mang nghĩa **`idle` (chưa từng tải trong scope này)**. Mỗi entry khi tồn tại chỉ có **một** trạng thái loading/success/failure; không có tổ hợp mâu thuẫn như `loading = true` đồng thời `error != null` và `success = true`.

`sessionActive` là cờ phản ánh sự kiện từ nguồn Session, **không phải tự xác thực quyền**. Khi logout hoặc đổi user/tenant, reducer xóa `byId` và đổi epoch. Nếu một app có auth feature chính thức, có thể thiết kế selector kết hợp với auth state thay cho bản sao cờ này.

Ví dụ state lúc E-14 chờ A2, E-27 đã xong B1:

```ts
const exampleState: EquipmentDetailsState = {
  scopeEpoch: 7,
  sessionActive: true,
  byId: {
    'E-14': { kind: 'loading', requestId: 'req-a2' },
    'E-27': {
      kind: 'success',
      requestId: 'req-b1',
      item: {
        id: 'E-27',
        title: 'Máy ảnh',
        cityId: 'HN',
        pricePerDayVnd: 120000,
        available: true,
      },
    },
  },
};
```

Nếu cần hiển thị dữ liệu cũ trong lúc reload **cùng scope**, có thể thêm `previousItem` vào nhánh loading, nhưng phải định nghĩa freshness và clear nó khi scope đổi. Bài này chọn chính sách **không dùng stale data trong loading**, để dễ chứng minh kết quả không lẫn phiên.

## 7. Reducer: correlation guard quyết định kết quả nào được commit

Reducer là hàm thuần. Nó nhận action và state cũ, trả state mới bất biến hoặc giữ nguyên nếu action đã lỗi thời.

```ts
// equipment-details.reducer.ts
import { createReducer, on } from '@ngrx/store';

function resetDetails(
  state: EquipmentDetailsState,
  scopeEpoch: number,
  sessionActive: boolean,
): EquipmentDetailsState {
  return scopeEpoch > state.scopeEpoch
    ? { scopeEpoch, sessionActive, byId: {} }
    : state;
}

export const equipmentDetailsReducer = createReducer(
  initialEquipmentDetailsState,

  on(SessionActions.contextActivated, (state, { scopeEpoch }) =>
    resetDetails(state, scopeEpoch, true)),

  on(SessionActions.signedOut, (state, { scopeEpoch }) =>
    resetDetails(state, scopeEpoch, false)),

  on(EquipmentDetailsPageActions.loadRequested, (state, action) => {
    if (!state.sessionActive
      || action.scopeEpoch !== state.scopeEpoch
      || !action.entityId.trim()
      || !action.requestId.trim()) {
      return state;
    }
    return {
      ...state,
      byId: {
        ...state.byId,
        [action.entityId]: {
          kind: 'loading',
          requestId: action.requestId,
        },
      },
    };
  }),

  on(EquipmentDetailsApiActions.loadSucceeded, (state, action) => {
    const current = state.byId[action.entityId];
    if (!state.sessionActive
      || action.scopeEpoch !== state.scopeEpoch
      || current?.kind !== 'loading'
      || current.requestId !== action.requestId
      || action.item.id !== action.entityId) {
      return state;
    }

    return {
      ...state,
      byId: {
        ...state.byId,
        [action.entityId]: {
          kind: 'success',
          requestId: action.requestId,
          item: action.item,
        },
      },
    };
  }),

  on(EquipmentDetailsApiActions.loadFailed, (state, action) => {
    const current = state.byId[action.entityId];
    if (!state.sessionActive
      || action.scopeEpoch !== state.scopeEpoch
      || current?.kind !== 'loading'
      || current.requestId !== action.requestId) {
      return state;
    }

    return {
      ...state,
      byId: {
        ...state.byId,
        [action.entityId]: {
          kind: 'failure',
          requestId: action.requestId,
          reasonCode: action.reasonCode,
        },
      },
    };
  }),
);
```

### Bốn kiểm tra quan trọng

1. **`sessionActive`:** không commit sau logout; trang không được tự quyết định đăng nhập thành công.
2. **`scopeEpoch`:** request epoch 7 không thể cập nhật state epoch 8, kể cả cùng entity ID.
3. **`current.requestId`:** A1 không thể ghi đè A2 cùng E-14.
4. **`item.id === entityId`:** response trả sai thực thể không được commit như dữ liệu của E-14.

`loadFailed` cũng phải có guard: nếu E-14 A1 báo lỗi sau E-14 A2 đã thành công, UI không được chuyển từ success sang failure vì lỗi của lượt trước.

**Giới hạn:** reducer guard chỉ ngăn **ghi state**; nó không tự unsubscribe GET A1. NgRx Effects sẽ xử lý cancellation. Ngược lại, cancellation không thay thế reducer guard vì các callback ngoài Observable, cache và event gửi đến từ nguồn khác vẫn có thể đến muộn.

## 8. Vì sao một `requestId` dùng chung toàn feature cũng không đủ?

Giả sử feature giữ:

```ts
// Chống mẫu khi nhiều entity tải độc lập.
interface TooGlobal {
  readonly latestRequestId: string | null;
  readonly loading: boolean;
}
```

E-14 đang chờ `req-a1`; dispatch yêu cầu E-27 `req-b1` làm `latestRequestId` thành `req-b1`. Nếu reducer chỉ chấp nhận **latestRequestId toàn feature**, phản hồi E-14 A1 bị bỏ dù nó không lỗi thời đối với E-14. Sai lầm ở đây là **phạm vi của request ID**: “lượt mới nhất” phải được xác định **trong từng entity lane**, không áp dụng như một khóa toàn cục.

Mô hình đúng là:

```text
byId:
  E-14 → requestId req-a1 (có quyền commit E-14)
  E-27 → requestId req-b1 (có quyền commit E-27)

Dispatch LoadRequested(E-14, req-a2):
  E-14 → req-a2
  E-27 → req-b1  (giữ nguyên)
```

Nếu nghiệp vụ thật sự chỉ cho phép **một lựa chọn duy nhất toàn màn hình**, một request ID toàn feature có thể hợp lý. Nhưng với **nhiều card/detail độc lập**, key theo entity mới mô tả đúng sự song song.

## 9. Data-access service: kiểm tra response theo ID yêu cầu

API service nhận **entity ID**, trả một Observable cold và không tự subscribe. Cấu trúc response phải được kiểm tra ở runtime: generic `http.get<Equipment>()` không tự xác minh JSON.

```ts
// equipment-details-api.service.ts
import { Injectable, inject } from '@angular/core';
import { HttpClient } from '@angular/common/http';
import { Observable, map } from 'rxjs';

export class EquipmentResponseError extends Error {
  constructor() {
    super('Response thiết bị không đúng hợp đồng');
    this.name = 'EquipmentResponseError';
  }
}

function parseEquipment(value: unknown, expectedId: string): Equipment {
  if (typeof value !== 'object' || value === null) {
    throw new EquipmentResponseError();
  }
  const raw = value as Record<string, unknown>;
  const price = raw['pricePerDayVnd'];

  if (raw['id'] !== expectedId
    || typeof raw['title'] !== 'string'
    || raw['title'].trim().length === 0
    || typeof raw['cityId'] !== 'string'
    || typeof raw['available'] !== 'boolean'
    || typeof price !== 'number'
    || !Number.isFinite(price)
    || !Number.isInteger(price)
    || price < 0) {
    throw new EquipmentResponseError();
  }

  return {
    id: expectedId,
    title: raw['title'],
    cityId: raw['cityId'],
    available: raw['available'],
    pricePerDayVnd: price,
  };
}

@Injectable({ providedIn: 'root' })
export class EquipmentDetailsApiService {
  private readonly http = inject(HttpClient);

  load(entityId: string): Observable<Equipment> {
    return this.http.get<unknown>(
      '/api/equipment/' + encodeURIComponent(entityId)
    ).pipe(
      map(value => parseEquipment(value, entityId)),
    );
  }
}
```

Ở đây parser trả dữ liệu đúng `id` được yêu cầu hoặc ném `EquipmentResponseError`. Nếu backend trả E-27 trong request E-14, kết quả **không được phát như E-14 success**. Reducer vẫn có guard `item.id === entityId` như một lớp kiểm tra hợp đồng của action.

Ví dụ dùng số nguyên VND không âm. Quy tắc chi tiết về tiền và dữ liệu thực tế tùy sản phẩm; backend cần validate, xác thực user/tenant và giới hạn quyền truy cập theo ID.

**Không cache toàn cục một response “thiết bị vừa tải” không có scope/ID.** Nếu data-access layer có cache, key phải phân biệt entity và phạm vi quyền, đồng thời có cơ chế invalidation khi đổi user/tenant/phiên.

## 10. Effect dùng `mergeMap` giữa các entity, hủy lượt cũ cùng entity

Chính sách của màn hình là:

1. **E-14 và E-27 chạy độc lập, đồng thời** — dùng `mergeMap` ở tầng các action đã được chấp nhận.
2. **Load Requested mới cho E-14 hủy GET E-14 cũ** — inner có `takeUntil` nghe một action mới cùng entity ID.
3. **Session đổi hoặc logout** — mọi inner GET đang chạy phải unsubscribe.
4. **Outcome chỉ được commit nếu requestId/epoch vẫn khớp** — reducer giữ trách nhiệm kiểm tra.

```ts
// equipment-details.effects.ts
import { Injectable, inject } from '@angular/core';
import { HttpErrorResponse } from '@angular/common/http';
import { Actions, createEffect, ofType } from '@ngrx/effects';
import { Store } from '@ngrx/store';
import {
  catchError,
  filter,
  map,
  merge,
  mergeMap,
  of,
  takeUntil,
  withLatestFrom,
} from 'rxjs';

function classifyEquipmentError(
  error: unknown
): EquipmentFailureCode {
  if (error instanceof EquipmentResponseError) {
    return 'INVALID_RESPONSE';
  }
  if (error instanceof HttpErrorResponse && error.status === 404) {
    return 'NOT_FOUND';
  }
  return 'NETWORK_OR_SERVER';
}

@Injectable()
export class EquipmentDetailsEffects {
  private readonly actions$ = inject(Actions);
  private readonly store = inject(Store);
  private readonly api = inject(EquipmentDetailsApiService);

  readonly load$ = createEffect(() => this.actions$.pipe(
    ofType(EquipmentDetailsPageActions.loadRequested),

    // Trong NgRx, Effects nhận action sau khi reducer xử lý.
    // Chỉ gọi API nếu action hiện đã được reducer chấp nhận.
    withLatestFrom(this.store.select(selectEquipmentDetailsState)),
    filter(([action, state]) => {
      const entry = state.byId[action.entityId];
      return state.sessionActive
        && action.scopeEpoch === state.scopeEpoch
        && entry?.kind === 'loading'
        && entry.requestId === action.requestId;
    }),

    // Khác entity: được phép có nhiều HTTP song song.
    mergeMap(([action]) => {
      const newerRequestForSameEntity$ = this.actions$.pipe(
        ofType(EquipmentDetailsPageActions.loadRequested),
        withLatestFrom(this.store.select(selectEquipmentDetailsState)),
        filter(([next, state]) => {
          const active = state.byId[next.entityId];
          return state.sessionActive
            && next.entityId === action.entityId
            && next.scopeEpoch === state.scopeEpoch
            && active?.kind === 'loading'
            && active.requestId === next.requestId;
        }),
      );

      const contextEnded$ = this.actions$.pipe(
        ofType(SessionActions.contextActivated, SessionActions.signedOut),
        withLatestFrom(this.store.select(selectEquipmentDetailsState)),
        filter(([next, state]) =>
          next.scopeEpoch > action.scopeEpoch
          && next.scopeEpoch === state.scopeEpoch
        ),
      );

      return this.api.load(action.entityId).pipe(
        map(item => EquipmentDetailsApiActions.loadSucceeded({
          entityId: action.entityId,
          requestId: action.requestId,
          scopeEpoch: action.scopeEpoch,
          item,
        })),
        catchError(error => of(
          EquipmentDetailsApiActions.loadFailed({
            entityId: action.entityId,
            requestId: action.requestId,
            scopeEpoch: action.scopeEpoch,
            reasonCode: classifyEquipmentError(error),
          })
        )),

        // Hủy khi có yêu cầu mới CÙNG ID đã được reducer chấp nhận,
        // hoặc khi context mới thực sự được kích hoạt/kết thúc.
        takeUntil(merge(newerRequestForSameEntity$, contextEnded$)),
      );
    }),
  ));
}
```

### Vì sao kết hợp `mergeMap` và `takeUntil`?

`mergeMap` sở hữu nhiều inner Observable cùng lúc. Mỗi inner tự đăng ký notifier:

```text
Load(E-14, req-a1) → HTTP A1
Load(E-27, req-b1) → HTTP B1
Load(E-14, req-a2) → hủy HTTP A1, mở HTTP A2
                         giữ nguyên HTTP B1
```

Một action E-27 mới **không khớp** notifier `next.entityId === 'E-14'`, nên không hủy A1/A2. Một action E-14 mới **được reducer chấp nhận** làm notifier của inner E-14 cũ phát, nhờ đó `takeUntil` unsubscribe GET cũ. Nếu response của một request đã hoàn tất trước lúc action mới đến, nó không thể bị “thu hồi” bằng unsubscribe; reducer sẽ đặt entry vào loading cho lượt mới và chỉ cho outcome đúng request ID cập nhật tiếp.

**Vì sao notifier còn kiểm tra Store?** Nếu chỉ `filter(next => next.entityId === action.entityId)`, một action E-14 mang **epoch sai** có thể bị reducer từ chối nhưng vẫn hủy HTTP E-14 hợp lệ. UI sẽ kẹt ở `loading` vì không có request mới được mở. Vì vậy notifier chỉ coi request là “mới” khi state **đã chuyển sang `loading` với chính requestId của action mới**. Tương tự, một Session action quá cũ không được phép hủy mọi HTTP; notifier context chỉ nhận một epoch mới thực sự đã vào state.

### Tại sao có `withLatestFrom` trước HTTP?

Reducer ở mục 7 có thể từ chối `Load Requested` khi session đã hết hiệu lực, epoch sai hoặc ID rỗng. Nếu Effect cứ nghe mọi action rồi gọi API, dù state không nhận action vẫn tạo request không cần thiết. Vì vậy Effect kiểm tra **state sau khi reducer chấp nhận** trước khi mở HTTP. Đây là pattern dành cho luồng action đã xử lý qua Store; test với `MockStore` cần cung cấp snapshot **đã ở trạng thái loading của cùng requestId**.

**Giới hạn cần hiểu:** `withLatestFrom` kiểm tra tại thời điểm action đến; sau đó state vẫn có thể thay đổi. Reducer guard bảo vệ commit. Event hủy theo Session giúp teardown tài nguyên kịp thời. Để phân quyền, backend phải tự kiểm tra user/tenant; không dựa vào state `sessionActive` trên client.

### `takeUntil` không hoàn tác việc backend đã làm

Với GET, unsubscribing thường khiến Angular `HttpClient` abort request phía client, tiết kiệm dữ liệu không còn cần. Nhưng server có thể đã nhận và xử lý request; với POST/PATCH có side effect, hủy subscription **không đồng nghĩa giao dịch đã bị rollback**. Chính sách “latest wins” ở bài này áp dụng **đọc chi tiết thiết bị**, không được sao chép nguyên xi sang mọi thao tác ghi.

### Bắt lỗi bên trong request

`catchError` trong từng inner biến lỗi riêng của E-27 thành `Load Failed(E-27, req-b1)`. E-14 vẫn có thể tải thành công, và nguồn Effect dài hạn vẫn nghe các action tiếp theo. Nếu `catchError` đặt **ngoài cùng** theo cách khiến source Effect hoàn tất sau một lỗi, các lần tải sau có thể không còn được xử lý.

`NETWORK_OR_SERVER` là fallback của ví dụ; nó **không kết luận chắc chắn** lỗi mạng, vì còn có thể là HTTP 500/403 hoặc lỗi kỹ thuật khác. Production nên phân biệt unauthorized, forbidden, rate-limit hoặc hợp đồng lỗi chi tiết nếu UI/retry cần.

## 11. Theo từng key với `groupBy` và `switchMap`: một biến thể khác

RxJS có một lối diễn đạt khác cho cùng ý tưởng: **tạo một luồng riêng theo entity ID**, rồi dùng `switchMap` trong từng nhóm.

```ts
// Phác thảo toán tử, không thay nguyên Effect ở mục 10.
import { groupBy, mergeMap, switchMap } from 'rxjs';

const requestResults$ = acceptedLoadActions$.pipe(
  groupBy(action => action.entityId),
  mergeMap(group$ =>
    group$.pipe(
      switchMap(action => api.load(action.entityId).pipe(
        map(item => ({
          entityId: action.entityId,
          requestId: action.requestId,
          item,
        })),
      )),
    ),
  ),
);
```

Trong snippet này, `acceptedLoadActions$` là nguồn action đã qua kiểm tra session/epoch, `api` là data-access service, `map` cần import từ `rxjs`, và cần bổ sung `catchError`, scope cancellation cũng như action outcome theo ví dụ hoàn chỉnh. Ý tưởng là **khác key ⇒ khác group ⇒ chạy đồng thời**; **cùng key ⇒ cùng group ⇒ `switchMap` thay inner cũ**.

**Cảnh báo vòng đời:** `groupBy` có thể giữ rất nhiều group nếu luồng action ngoài cùng sống lâu và gặp vô số entity ID. Nhóm không tự biến mất ngay khi request HTTP của ID ấy hoàn tất. Khi dùng cách này trong app thực, cần có chính sách **group lifetime** (chẳng hạn reset toàn nguồn khi scope đổi, hoặc duration/eviction hợp lý), tránh tích lũy group vô hạn.

So sánh:

| Giải pháp | Ưu điểm | Cần lưu ý |
|---|---|---|
| `mergeMap` + inner `takeUntil` cùng ID | Mỗi HTTP có teardown rõ, không giữ group lâu dài | Notifier cần đúng key, session action và test race |
| `groupBy(entityId)` + `switchMap` mỗi group | Thể hiện “lane theo entity” trực quan | Phải quản lý số lượng/vòng đời group |
| `mergeMap` không hủy, reducer guard requestId | Dễ hiểu, không mất kết quả đúng state | Vẫn chạy các HTTP cũ, tốn tài nguyên |
| Một `switchMap` toàn cục | Rất gọn khi toàn trang chỉ có một truy vấn | Hủy nhầm request độc lập khác ID |

Không có chiến lược nào thay được **correlation guard** trong reducer, nhất là khi kết quả còn đến từ SDK, cache, worker hoặc một callback không bị RxJS kiểm soát.

## 12. `switchMap`, `exhaustMap`, `concatMap` theo khóa: chọn theo nghiệp vụ

Với **nhiều yêu cầu cùng loại**, đừng chỉ hỏi “dùng flatten operator nào?”, mà phải hỏi **“áp dụng chính sách ấy trên nhóm nào?”**.

| Đầu vào | Chính sách trong **mỗi entity ID** | Khác entity ID | Thích hợp |
|---|---|---|---|
| GET chi tiết, reload nhanh | **Latest wins** (`switchMap` theo key) | Chạy song song | Màn hình tải E-14/E-27 |
| Click tải trùng khi đang tải | **Bỏ lượt lặp** (`exhaustMap` theo key) | Chạy song song | Không muốn GET lại cho cùng ID |
| Những lệnh phải xử lý theo thứ tự | **Queue** (`concatMap` theo key) | Có thể chạy song song giữa key | Ghi log/đồng bộ có thứ tự theo entity |
| Tác vụ độc lập ngay cả cùng ID | **Parallel** (`mergeMap` theo key) | Chạy song song | Một số phép đọc không chia sẻ “latest state” |

**Ví dụ 1:** Người dùng bấm “Tải lại E-14” năm lần; nếu chỉ cần dữ liệu mới nhất, latest wins hợp lý. **Ví dụ 2:** Người dùng bấm “Tải” khi đã có GET E-14 pending; nếu không có lý do tải mới, bỏ lần nhấn thứ hai tiết kiệm tài nguyên hơn. **Ví dụ 3:** Hai lệnh cập nhật trạng thái hợp đồng khác nhau mà cả hai phải được ghi nhận, dùng `switchMap` để bỏ lệnh cũ có thể sai nghiêm trọng; cần queue và chính sách idempotency/backend phù hợp.

Khi dùng một `exhaustMap` **toàn cục**, GET E-14 có thể chiếm chỗ và làm mất GET E-27. Khi dùng một `concatMap` **toàn cục**, E-27 phải chờ E-14 dù hai tài nguyên độc lập. Phân vùng theo entity chính là sự khác biệt giữa một luồng ứng dụng đúng và một luồng vô tình tuần tự hóa/hủy sai công việc.

### Mức concurrency toàn hệ thống

Nếu mở hàng nghìn card cùng lúc, `mergeMap` không giới hạn có thể tạo quá nhiều HTTP. RxJS hỗ trợ giới hạn concurrency cho `mergeMap`, nhưng khi **xếp hàng các action** cần xét lại ở thời điểm thực thi: scope có thể đã đổi, requestId mới có thể đã thay thế requestId cũ. Chỉ kiểm tra state **trước khi đưa vào queue** là chưa đủ nếu job chờ rất lâu.

Có thể dùng scheduler/queue có keyed deduplication, giới hạn kết nối, hủy tác vụ lỗi thời và guard theo requestId trước khi thật sự gọi API. Đừng tùy tiện đặt `mergeMap(project, 4)` rồi khẳng định không còn vấn đề race; nó chỉ giới hạn số inner đồng thời, **không giải quyết logic latest-wins**.

## 13. Selector theo entity ID: mỗi card đọc đúng một trạng thái

Một lợi ích của dictionary `byId` là template không phải tìm trong một `currentItem` toàn cục. Selector cơ sở lấy feature; selector factory chỉ lấy entry của một ID:

```ts
// equipment-details.selectors.ts
import {
  createFeatureSelector,
  createSelector,
} from '@ngrx/store';

export const selectEquipmentDetailsState =
  createFeatureSelector<EquipmentDetailsState>('equipmentDetails');

export function selectEquipmentEntry(entityId: string) {
  return createSelector(
    selectEquipmentDetailsState,
    state => state.byId[entityId] ?? null,
  );
}
```

`'equipmentDetails'` phải trùng với feature key mà ứng dụng đăng ký qua `provideState`. `selectEquipmentEntry('E-14')` không gọi HTTP; `null` có nghĩa entry chưa tồn tại trong Store tại scope hiện hành, không tự động là backend 404.

Một VM có thể có đầy đủ pha:

```ts
// equipment-details.vm.ts
export type EquipmentDetailVm =
  | { readonly kind: 'signed-out' }
  | { readonly kind: 'idle' }
  | { readonly kind: 'loading' }
  | {
      readonly kind: 'success';
      readonly item: Equipment;
    }
  | {
      readonly kind: 'failure';
      readonly reasonCode: EquipmentFailureCode;
    };

export function detailVmFor(
  state: EquipmentDetailsState,
  entityId: string,
): EquipmentDetailVm {
  if (!state.sessionActive) {
    return { kind: 'signed-out' };
  }
  const entry = state.byId[entityId];
  if (!entry) return { kind: 'idle' };

  switch (entry.kind) {
    case 'loading':
      return { kind: 'loading' };
    case 'success':
      return { kind: 'success', item: entry.item };
    case 'failure':
      return { kind: 'failure', reasonCode: entry.reasonCode };
  }
}

export function selectEquipmentDetailVm(entityId: string) {
  return createSelector(
    selectEquipmentDetailsState,
    state => detailVmFor(state, entityId),
  );
}
```

**Không giữ một `selectedEquipment` khác trong Store chỉ để mỗi card hiển thị ID.** Cùng một trang có thể chứa E-14 và E-27; cả hai đọc từ cùng `byId` theo khóa khác nhau. Nếu người dùng chuyển route và chỉ cần một ID, selector factory theo ID vẫn hữu ích.

`createSelector` memoize theo **instance**: nên tạo factory một lần cho mỗi ID khi ID ổn định, không tạo selector trong getter chạy mỗi lượt render. Nếu ID đầu vào đổi theo Signal hoặc route, dùng một Signal từ selector Store cơ sở rồi `computed` như mục tiếp theo.

## 14. Angular Signals + `OnPush`: nhiều card độc lập

Một request ID generator cục bộ của ứng dụng cho phép mỗi lượt tải mới mang một nhãn khác:

```ts
// client-request-id.factory.ts
import { Injectable } from '@angular/core';

@Injectable({ providedIn: 'root' })
export class ClientRequestIdFactory {
  private sequence = 0;

  next(): string {
    return 'load-' + ++this.sequence;
  }
}
```

Bộ đếm này đủ để phân biệt các GET trong **một instance ứng dụng đang chạy**; nó không được dùng làm token, ID session hoặc idempotency key xuyên tab/refresh. Khi cần ID duy nhất trên nhiều tiến trình, hãy dùng một bộ tạo UUID/correlation ID phù hợp và quy ước với backend.

Component card nhận entity ID bằng Signal input. Nó đọc **một selector Store ổn định**, còn `computed` chọn entry theo ID:

```ts
// equipment-detail-card.component.ts
import {
  ChangeDetectionStrategy,
  Component,
  computed,
  inject,
  input,
} from '@angular/core';
import { Store } from '@ngrx/store';

@Component({
  selector: 'app-equipment-detail-card',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    @if (vm(); as view) {
      <article>
        <h3>Thiết bị {{ entityId() }}</h3>

        @if (view.kind === 'signed-out') {
          <p>Vui lòng đăng nhập.</p>
        } @else if (view.kind === 'idle') {
          <p>Chưa tải thiết bị này.</p>
        } @else if (view.kind === 'loading') {
          <p role="status">Đang tải...</p>
        } @else if (view.kind === 'failure') {
          <p role="alert">Không tải được: {{ view.reasonCode }}</p>
        } @else {
          <p>{{ view.item.title }}</p>
          <p>{{ view.item.pricePerDayVnd }} VND/ngày</p>
        }

        <button type="button"
                [disabled]="!state().sessionActive"
                (click)="reload()">
          Tải lại
        </button>
      </article>
    }
  `,
})
export class EquipmentDetailCardComponent {
  private readonly store = inject(Store);
  private readonly ids = inject(ClientRequestIdFactory);

  readonly entityId = input.required<string>();
  readonly state = this.store.selectSignal(selectEquipmentDetailsState);
  readonly vm = computed(() =>
    detailVmFor(this.state(), this.entityId())
  );

  reload(): void {
    const state = this.state();
    const entityId = this.entityId();
    if (!state.sessionActive || !entityId.trim()) return;

    this.store.dispatch(EquipmentDetailsPageActions.loadRequested({
      entityId,
      requestId: this.ids.next(),
      scopeEpoch: state.scopeEpoch,
    }));
  }
}
```

Component này không tự subscribe HTTP và không tạo selector factory bên trong `computed`. `state` nhận dữ liệu từ Store qua `selectSignal`, `entityId` là Signal input, `vm` chỉ dẫn xuất từ hai giá trị đã có. Angular `OnPush` theo dõi Signal được đọc trong template.

Một host có thể hiển thị hai card:

```ts
// equipment-dashboard.component.ts
@Component({
  standalone: true,
  selector: 'app-equipment-dashboard',
  imports: [EquipmentDetailCardComponent],
  template: `
    @for (id of ids; track id) {
      <app-equipment-detail-card [entityId]="id" />
    }
  `,
})
export class EquipmentDashboardComponent {
  readonly ids = ['E-14', 'E-27'];
}
```

Hai card dùng chung Store nhưng **khác khóa**. Nếu E-14 `loading` và E-27 `success`, template phản ánh hai trạng thái độc lập. Dòng `@for ... track id` dùng ID ổn định của card, không dùng vị trí mảng làm định danh request.

### Cấu hình standalone cho ví dụ

```ts
// app.config.ts — ví dụ tối thiểu về các provider cần thiết.
import { ApplicationConfig } from '@angular/core';
import { provideHttpClient } from '@angular/common/http';
import { provideStore, provideState } from '@ngrx/store';
import { provideEffects } from '@ngrx/effects';

export const appConfig: ApplicationConfig = {
  providers: [
    provideStore(),
    provideState('equipmentDetails', equipmentDetailsReducer),
    provideEffects(EquipmentDetailsEffects),
    provideHttpClient(),
  ],
};
```

Nguồn Session phải phát `contextActivated` sau khi xác minh ngữ cảnh và `signedOut` khi auth xác nhận kết thúc phiên. Ví dụ provider không bao gồm toàn bộ cơ chế auth thật. Trong ứng dụng có root Store/Effects đã đăng ký, hãy thêm feature đúng vị trí thay vì tạo trùng provider.

## 15. Mô phỏng luồng A1/B1/A2 bằng bảng state

Ban đầu reducer nhận `Context Activated(epoch 7)`, state là `{sessionActive:true, scopeEpoch:7, byId:{}}`.

| Bước | Action hoặc kết quả | `byId['E-14']` | `byId['E-27']` |
|---|---|---|---|
| 1 | `Load Requested(E-14, req-a1)` | loading A1 | Chưa có |
| 2 | `Load Requested(E-27, req-b1)` | loading A1 | loading B1 |
| 3 | `Load Requested(E-14, req-a2)` | loading A2 | loading B1 |
| 4 | `Load Succeeded(E-27, req-b1)` | loading A2 | success B1 |
| 5 | `Load Succeeded(E-14, req-a2)` | success A2 (65.000) | success B1 |
| 6 | Callback cũ `Load Succeeded(E-14, req-a1)` | **Giữ success A2** | success B1 |

Ở bước 3, Effect hủy HTTP A1 còn đang chạy nếu subscription vẫn active. Ở bước 6, dù một nguồn khác cố dispatch action A1 cũ, reducer nhìn thấy `current.requestId = req-a2` (đã `success`) và từ chối. Hai biện pháp này độc lập.

Nếu đổi thứ tự bước 4 và 5, trạng thái cuối vẫn phải như nhau. Nếu B1 lỗi, chỉ `byId['E-27']` trở thành `failure`; A2 vẫn có thể thành công. **Đó là bất biến của quản lý nhiều request cùng loại.**

## 16. Session, tenant và chuỗi A → B → A

Giả sử user xem tenant A tại epoch 7, rồi chuyển sang B ở epoch 8 và trở lại A ở epoch 9. Cả ba lần có thể xuất hiện cùng chuỗi entity ID **E-14**, nhưng dữ liệu thực tế thuộc quyền khác nhau.

```text
Context Activated(epoch=7, tenant A)
  → Load(E-14, req-a1)
Context Activated(epoch=8, tenant B)
  → reset byId, hủy request đang chạy của epoch 7
  → Load(E-14, req-b1) nếu backend xác minh quyền ở B
Context Activated(epoch=9, tenant A)
  → reset byId, hủy epoch 8
  → Load(E-14, req-a2)

Outcome(req-a1, epoch 7) đến sau:
  → reducer so epoch 7 với state epoch 9
  → không commit.
```

Số epoch tăng theo **sự kiện thay đổi scope đã xác minh**, không phụ thuộc entityId khác hay giống. Nếu cùng một user đăng xuất rồi đăng nhập lại, nên coi đó là **lượt scope mới**, ngay cả khi tenant và user ID trùng.

**Không nhầm reset giao diện với bảo mật:** backend vẫn phải xác thực quyền trên từng `GET /api/equipment/E-14`. Client không được gửi `scopeEpoch` như một chứng chỉ phân quyền. Cache HTTP/ngữ cảnh cũng phải được vô hiệu hóa theo user/tenant/phiên; reducer reset không tự xóa một `shareReplay` hoặc Map cache giữ dữ liệu cũ ở nơi khác.

### Request cũ đã hoàn tất trước scope change thì sao?

Nếu dữ liệu A đã được commit trước khi user đổi scope, nó vẫn cần được **xóa hoặc ẩn** ngay khi scope mới được công bố. `contextActivated` trong reducer trả `byId: {}`; selector VM không thể lấy lại item A từ dictionary của feature này. Nếu một cache khác vẫn giữ A, phải có chính sách riêng cho cache đó.

## 17. Lỗi của từng request và retry có chủ đích

`Load Failed` có cả entityId/requestId/epoch, nên reducer quyết định chính xác entry nào được đặt vào `failure`.

Ví dụ:

```text
E-14 / req-a2 → success với 65.000 VND
E-27 / req-b1 → HTTP 404

State:
  E-14: success(req-a2, item)
  E-27: failure(req-b1, NOT_FOUND)
```

Một nút “Thử lại E-27” phải phát **`Load Requested(E-27, req-b2, epoch 7)`**. Khi đó chỉ E-27 chuyển sang loading; E-14 giữ success. Nếu một lỗi B1 đến muộn sau B2, reducer bỏ nó vì requestId sai.

### Có nên retry tự động?

Với GET, một retry giới hạn trong cùng request có thể hữu ích khi backend trả lỗi tạm thời. Nhưng cần định nghĩa:

- **Request ID có đổi không?** Retry nội bộ của **cùng ý định** thường giữ nguyên requestId; người dùng bấm tải lại mới là một command mới với ID mới.
- **Khi scope đổi thì sao?** Retry/timeout cũ phải bị unsubscribe và không commit vào scope mới.
- **HTTP 404 có retry không?** Thường 404 không phải lỗi mạng tạm thời; không retry mọi mã lỗi như nhau.
- **Ai giữ loading?** State `loading(reqId)` tồn tại đến success/failure cuối của lượt được phép commit.
- **Backoff/rate limit?** Không tạo vòng retry vô hạn trên lỗi 429/5xx, và không làm ngập server.

Nếu đưa `retry` vào API/inner Effect, đặt nó **trong scope của HTTP mà `takeUntil` sở hữu**, để sự kiện hủy cùng ID hoặc logout cũng ngắt các lần retry còn chờ. Không đặt một retry ngoài toàn bộ Effect khiến action listener được subscribe lại hoặc lặp nghiệp vụ không mong đợi.

### Retry và phát request mới không phải cùng một thao tác

`retry({count:2})` trên Observable HTTP là thử lại cùng một luồng dữ liệu; còn `Load Requested` mới là một **ý định mới** (và thường có requestId mới). Với lệnh ghi POST/PATCH, retry phải xem xét idempotency vì timeout không chứng minh backend chưa ghi dữ liệu; bài này chỉ áp dụng chính sách GET.

## 18. Unit test reducer: correlation theo ID và epoch

Phần quan trọng nhất của reducer có thể kiểm thử **không cần HTTP hay Angular TestBed**. Ta xây action đúng thứ tự và cố phát một outcome sai requestId.

```ts
// equipment-details.reducer.spec.ts
const e14Old: Equipment = {
  id: 'E-14',
  title: 'Xe đạp địa hình',
  cityId: 'HCM',
  pricePerDayVnd: 60000,
  available: true,
};

const e14Fresh: Equipment = {
  ...e14Old,
  pricePerDayVnd: 65000,
};

const e27: Equipment = {
  id: 'E-27',
  title: 'Máy ảnh',
  cityId: 'HN',
  pricePerDayVnd: 120000,
  available: true,
};

function activeState(): EquipmentDetailsState {
  return equipmentDetailsReducer(
    undefined,
    SessionActions.contextActivated({ scopeEpoch: 7 }),
  );
}

function loadRequested(
  state: EquipmentDetailsState,
  entityId: string,
  requestId: string,
): EquipmentDetailsState {
  return equipmentDetailsReducer(
    state,
    EquipmentDetailsPageActions.loadRequested({
      entityId, requestId, scopeEpoch: 7,
    }),
  );
}

describe('equipmentDetailsReducer', () => {
  it('giữ hai request đang loading theo hai entity ID', () => {
    let state = activeState();
    state = loadRequested(state, 'E-14', 'req-a1');
    state = loadRequested(state, 'E-27', 'req-b1');

    expect(state.byId['E-14']).toEqual({
      kind: 'loading', requestId: 'req-a1',
    });
    expect(state.byId['E-27']).toEqual({
      kind: 'loading', requestId: 'req-b1',
    });
  });

  it('bỏ success A1 khi A2 mới là request hiện hành', () => {
    let state = activeState();
    state = loadRequested(state, 'E-14', 'req-a1');
    state = loadRequested(state, 'E-27', 'req-b1');
    state = loadRequested(state, 'E-14', 'req-a2');

    const afterOld = equipmentDetailsReducer(
      state,
      EquipmentDetailsApiActions.loadSucceeded({
        entityId: 'E-14',
        requestId: 'req-a1',
        scopeEpoch: 7,
        item: e14Old,
      }),
    );
    expect(afterOld).toBe(state);

    const afterFresh = equipmentDetailsReducer(
      state,
      EquipmentDetailsApiActions.loadSucceeded({
        entityId: 'E-14',
        requestId: 'req-a2',
        scopeEpoch: 7,
        item: e14Fresh,
      }),
    );
    expect(afterFresh.byId['E-14']).toEqual({
      kind: 'success', requestId: 'req-a2', item: e14Fresh,
    });
    expect(afterFresh.byId['E-27']).toBe(state.byId['E-27']);
  });

  it('lỗi request E-27 không thay đổi success E-14', () => {
    let state = loadRequested(activeState(), 'E-14', 'req-a2');
    state = loadRequested(state, 'E-27', 'req-b1');
    state = equipmentDetailsReducer(
      state,
      EquipmentDetailsApiActions.loadSucceeded({
        entityId: 'E-14',
        requestId: 'req-a2',
        scopeEpoch: 7,
        item: e14Fresh,
      }),
    );
    state = equipmentDetailsReducer(
      state,
      EquipmentDetailsApiActions.loadFailed({
        entityId: 'E-27',
        requestId: 'req-b1',
        scopeEpoch: 7,
        reasonCode: 'NOT_FOUND',
      }),
    );

    expect(state.byId['E-14']?.kind).toBe('success');
    expect(state.byId['E-27']).toEqual({
      kind: 'failure',
      requestId: 'req-b1',
      reasonCode: 'NOT_FOUND',
    });
  });

  it('logout reset mọi entry và bỏ outcome epoch cũ', () => {
    let state = loadRequested(activeState(), 'E-14', 'req-a1');
    state = equipmentDetailsReducer(
      state,
      SessionActions.signedOut({ scopeEpoch: 8 }),
    );
    expect(state.sessionActive).toBeFalse();
    expect(state.byId).toEqual({});

    const late = equipmentDetailsReducer(
      state,
      EquipmentDetailsApiActions.loadSucceeded({
        entityId: 'E-14',
        requestId: 'req-a1',
        scopeEpoch: 7,
        item: e14Old,
      }),
    );
    expect(late).toBe(state);
  });
});
```

`toBe(state)` trong test outcome lỗi thời xác minh reducer **trả đúng reference cũ**, không mutate state và không vô tình thông báo một update mới. `toEqual` kiểm tra dữ liệu kỳ vọng. Bốn test này chưa chứng minh HTTP bị hủy; đó là trách nhiệm của Effect/integration test.

### Trường hợp có cùng entity nhưng khác scope

Một test bổ sung cần tạo chuỗi:

```text
Context Activated(epoch 7)
Load(E-14, req-a1)
Context Activated(epoch 8) → byId rỗng
Load(E-14, req-b1, epoch 8)
Outcome(E-14, req-a1, epoch 7)
  → bỏ qua dù entityId vẫn là E-14
```

So cả **requestId và scopeEpoch** là cần thiết. Nếu chỉ so requestId mà ID generator khởi động lại từ `load-1` sau login mới, một kết quả có cùng requestId từ phiên cũ vẫn không được chấp nhận.

## 19. Integration test NgRx Effect với `HttpTestingController`

Ở lớp này, test có **Store thật trong TestBed**, reducer thật, Effect thật và backend HTTP giả lập. Nhờ vậy có thể quan sát cả **request thật được mở** lẫn state cuối.

```ts
// equipment-details.effects.spec.ts
import { TestBed } from '@angular/core/testing';
import { provideHttpClient } from '@angular/common/http';
import {
  HttpTestingController,
  provideHttpClientTesting,
} from '@angular/common/http/testing';
import { Store, provideState, provideStore } from '@ngrx/store';
import { provideEffects } from '@ngrx/effects';

describe('EquipmentDetailsEffects cùng reducer', () => {
  let store: Store;
  let http: HttpTestingController;

  beforeEach(() => {
    TestBed.configureTestingModule({
      providers: [
        provideStore(),
        provideState('equipmentDetails', equipmentDetailsReducer),
        provideEffects(EquipmentDetailsEffects),
        provideHttpClient(),
        provideHttpClientTesting(),
      ],
    });

    store = TestBed.inject(Store);
    http = TestBed.inject(HttpTestingController);
    store.dispatch(SessionActions.contextActivated({ scopeEpoch: 7 }));
  });

  function load(entityId: string, requestId: string): void {
    store.dispatch(EquipmentDetailsPageActions.loadRequested({
      entityId, requestId, scopeEpoch: 7,
    }));
  }

  it('E-14 và E-27 chạy đồng thời; reload E-14 chỉ hủy A1', () => {
    load('E-14', 'req-a1');
    const requestA1 = http.expectOne('/api/equipment/E-14');

    load('E-27', 'req-b1');
    const requestB1 = http.expectOne('/api/equipment/E-27');

    expect(requestA1.cancelled).toBeFalse();
    expect(requestB1.cancelled).toBeFalse();

    load('E-14', 'req-a2');
    const requestA2 = http.expectOne('/api/equipment/E-14');

    expect(requestA1.cancelled).toBeTrue();
    expect(requestB1.cancelled).toBeFalse();

    // Response E-27 có thể tới trước E-14 lượt mới.
    requestB1.flush(e27);
    requestA2.flush(e14Fresh);

    let latest!: EquipmentDetailsState;
    const sub = store.select(selectEquipmentDetailsState)
      .subscribe(state => { latest = state; });

    expect(latest.byId['E-27']).toEqual({
      kind: 'success',
      requestId: 'req-b1',
      item: e27,
    });
    expect(latest.byId['E-14']).toEqual({
      kind: 'success',
      requestId: 'req-a2',
      item: e14Fresh,
    });

    // Mô phỏng một callback ngoài RxJS cố gửi outcome cũ.
    store.dispatch(EquipmentDetailsApiActions.loadSucceeded({
      entityId: 'E-14',
      requestId: 'req-a1',
      scopeEpoch: 7,
      item: e14Old,
    }));
    expect(latest.byId['E-14']).toEqual({
      kind: 'success',
      requestId: 'req-a2',
      item: e14Fresh,
    });

    sub.unsubscribe();
    http.verify({ ignoreCancelled: true });
  });

  it('lỗi HTTP E-27 không giết luồng E-14 hoặc request tương lai', () => {
    load('E-14', 'req-a1');
    const a = http.expectOne('/api/equipment/E-14');
    load('E-27', 'req-b1');
    const b = http.expectOne('/api/equipment/E-27');

    b.flush(
      { message: 'Không tồn tại' },
      { status: 404, statusText: 'Not Found' },
    );
    a.flush(e14Old);

    let snapshot!: EquipmentDetailsState;
    const sub = store.select(selectEquipmentDetailsState)
      .subscribe(value => { snapshot = value; });

    expect(snapshot.byId['E-27']).toEqual({
      kind: 'failure',
      requestId: 'req-b1',
      reasonCode: 'NOT_FOUND',
    });
    expect(snapshot.byId['E-14']?.kind).toBe('success');

    load('E-27', 'req-b2');
    http.expectOne('/api/equipment/E-27').flush(e27);
    expect(snapshot.byId['E-27']?.kind).toBe('success');

    sub.unsubscribe();
    http.verify();
  });

  it('action cũ sai epoch không được hủy GET hợp lệ', () => {
    load('E-14', 'req-a1');
    const active = http.expectOne('/api/equipment/E-14');

    // Reducer bỏ yêu cầu epoch 6 vì state đang ở epoch 7.
    store.dispatch(EquipmentDetailsPageActions.loadRequested({
      entityId: 'E-14',
      requestId: 'req-stale',
      scopeEpoch: 6,
    }));
    // Session event cũng đã lỗi thời, không thực sự đổi scope.
    store.dispatch(SessionActions.contextActivated({ scopeEpoch: 6 }));

    expect(active.cancelled).toBeFalse();
    http.expectNone('/api/equipment/E-14');

    active.flush(e14Old);
    let snapshot!: EquipmentDetailsState;
    const sub = store.select(selectEquipmentDetailsState)
      .subscribe(value => { snapshot = value; });

    expect(snapshot.scopeEpoch).toBe(7);
    expect(snapshot.byId['E-14']).toEqual({
      kind: 'success',
      requestId: 'req-a1',
      item: e14Old,
    });

    sub.unsubscribe();
    http.verify();
  });
});
```

**Cách đọc test:**

- `http.expectOne` trả `TestRequest` và đánh dấu request đó đã được match. Khi có A1 và A2 cùng URL, ta match A1 **trước khi** dispatch A2; như vậy biết rõ cái nào bị cancel.
- `requestA1.cancelled === true` chứng minh client đã unsubscribe request cũ. Không gọi `flush` cho A1 đã hủy để giả vờ server vẫn phát response; thay vào đó dispatch một **action outcome cũ** trực tiếp để test reducer guard.
- `requestB1.cancelled === false` chứng minh action mới của E-14 **không hủy nhầm** request E-27.
- `http.verify({ignoreCancelled:true})` cho phép kết thúc test khi các request được match nhưng đã bị hủy; các request còn hoạt động đều phải được flush/xử lý.
- Lỗi E-27 trả `Load Failed(E-27)` trong inner, còn E-14 và các action sau vẫn xử lý được.

Các fixture `e14Old/e14Fresh/e27` được định nghĩa ở mục 18 và sử dụng lại trong bài kiểm thử; trong repository thật, có thể đưa chúng vào file fixture thuộc test suite, không biến dữ liệu giả thành production code.

## 20. Kiểm thử logout khi hai request còn pending

Đặt trường hợp E-14/E-27 đều đang tải rồi user logout:

```ts
// Test này nằm trong describe/beforeEach của mục 19.
it('Signed Out hủy tất cả request và chặn command mới', () => {
  load('E-14', 'req-a1');
  const a = http.expectOne('/api/equipment/E-14');
  load('E-27', 'req-b1');
  const b = http.expectOne('/api/equipment/E-27');

  store.dispatch(SessionActions.signedOut({ scopeEpoch: 8 }));

  expect(a.cancelled).toBeTrue();
  expect(b.cancelled).toBeTrue();

  let snapshot!: EquipmentDetailsState;
  const sub = store.select(selectEquipmentDetailsState)
    .subscribe(value => { snapshot = value; });
  expect(snapshot.scopeEpoch).toBe(8);
  expect(snapshot.sessionActive).toBeFalse();
  expect(snapshot.byId).toEqual({});

  // Có thể cố dispatch từ code khác dù nút UI đã disable.
  store.dispatch(EquipmentDetailsPageActions.loadRequested({
    entityId: 'E-14',
    requestId: 'req-illegal',
    scopeEpoch: 8,
  }));
  http.expectNone('/api/equipment/E-14');
  expect(snapshot.byId).toEqual({});

  sub.unsubscribe();
  http.verify({ ignoreCancelled: true });
});
```

Vì reducer `loadRequested` chỉ chấp nhận khi `sessionActive === true`, action sau signout không tạo entry loading. Effect với `withLatestFrom` nhìn thấy action không được chấp nhận nên cũng không mở HTTP. **Dù vậy đây không phải auth thật**: logout còn phải thực hiện ở identity provider/backend và mọi endpoint vẫn phải xác minh quyền.

### Test thêm để tránh A → B → A

Nên test:

1. `ContextActivated(7)` và `Load(E-14, req-a1, 7)`.
2. `ContextActivated(8)` và `Load(E-14, req-b1, 8)`.
3. `ContextActivated(9)` và `Load(E-14, req-a2, 9)`.
4. Dispatch muộn `LoadSucceeded(E-14, req-a1, 7)` và `LoadFailed(E-14, req-b1, 8)`.
5. Xác minh state epoch 9 **không đổi**; chỉ outcome `req-a2/9` được chấp nhận.

Trong test HTTP cần dispatch `scopeEpoch` đúng từng lượt, khác với helper `load()` cố định epoch 7 ở ví dụ mục 19. Cũng cần flush request hiện hành hoặc hủy rõ ràng khi kết thúc test.

## 21. Test policy theo key bằng `TestScheduler`

Nếu team chọn `groupBy(entityId)` + `switchMap` thay cho `mergeMap/takeUntil`, kiểm thử RxJS bằng thời gian ảo giúp chứng minh **A1 bị hủy, B1 vẫn được phát, A2 thắng**.

```ts
// keyed-concurrency.spec.ts
import { groupBy, mergeMap, switchMap } from 'rxjs';
import { TestScheduler } from 'rxjs/testing';

describe('per-entity latest wins', () => {
  it('hủy A1 khi A2 tới nhưng không hủy B1', () => {
    const scheduler = new TestScheduler((actual, expected) => {
      expect(actual).toEqual(expected);
    });

    scheduler.run(({
      hot, cold, expectObservable, expectSubscriptions,
    }) => {
      const commands = hot('-a--b--c------|', {
        a: { entityId: 'E-14', requestId: 'a1' },
        b: { entityId: 'E-27', requestId: 'b1' },
        c: { entityId: 'E-14', requestId: 'a2' },
      });

      const a1$ = cold('--------x|', { x: 'old E-14' });
      const b1$ = cold('--y|', { y: 'E-27' });
      const a2$ = cold('--z|', { z: 'fresh E-14' });

      const result$ = commands.pipe(
        groupBy(command => command.entityId),
        mergeMap(group$ => group$.pipe(
          switchMap(command =>
            command.requestId === 'a1' ? a1$
              : command.requestId === 'b1' ? b1$ : a2$
          ),
        )),
      );

      expectObservable(result$).toBe('------b--c----|', {
        b: 'E-27',
        c: 'fresh E-14',
      });

      expectSubscriptions(a1$.subscriptions).toBe('-^-----!');
      expectSubscriptions(b1$.subscriptions).toBe('----^--!');
      expectSubscriptions(a2$.subscriptions).toBe('-------^--!');
    });
  });
});
```

`a` đến ở frame 1, `b` ở frame 4, `c` ở frame 7. A1 đáng lẽ phát ở frame 9 nhưng bị ngắt ở frame 7. B1 phát ở frame 6; A2 phát ở frame 9. Luồng command hoàn tất ở frame 14, kết quả có đủ B1 và A2, không có A1.

Test này chỉ kiểm tra **chính sách flatten theo key** của biến thể `groupBy`; nó chưa kiểm tra `NgRx Actions`, reducer guard, HTTP parser hoặc authorization. Các test ở mục 18–20 bổ sung những ranh giới ấy.

## 22. Kiểm thử DOM `OnPush`: kết quả hai card không bị trộn

Một test ở mức component kiểm tra đường đi **action → HTTP → reducer → selectSignal → computed → template**. Ở đây hai card được render trong một dashboard, nhưng một card lỗi không khiến card còn lại mất dữ liệu.

```ts
// equipment-dashboard.component.spec.ts
import { TestBed } from '@angular/core/testing';
import { provideHttpClient } from '@angular/common/http';
import {
  HttpTestingController,
  provideHttpClientTesting,
} from '@angular/common/http/testing';
import { Store, provideStore, provideState } from '@ngrx/store';
import { provideEffects } from '@ngrx/effects';

describe('EquipmentDashboardComponent', () => {
  it('hiển thị success E-14 và failure E-27 độc lập', async () => {
    await TestBed.configureTestingModule({
      imports: [EquipmentDashboardComponent],
      providers: [
        provideStore(),
        provideState('equipmentDetails', equipmentDetailsReducer),
        provideEffects(EquipmentDetailsEffects),
        provideHttpClient(),
        provideHttpClientTesting(),
      ],
    }).compileComponents();

    const fixture = TestBed.createComponent(EquipmentDashboardComponent);
    const store = TestBed.inject(Store);
    const http = TestBed.inject(HttpTestingController);
    store.dispatch(SessionActions.contextActivated({ scopeEpoch: 7 }));
    fixture.detectChanges();

    const root = fixture.nativeElement as HTMLElement;
    const cards = root.querySelectorAll('app-equipment-detail-card');
    expect(cards.length).toBe(2);

    const firstButton = cards[0].querySelector('button')!;
    const secondButton = cards[1].querySelector('button')!;
    firstButton.click();
    secondButton.click();

    const a = http.expectOne('/api/equipment/E-14');
    const b = http.expectOne('/api/equipment/E-27');
    a.flush(e14Old);
    b.flush(
      { message: 'Không tồn tại' },
      { status: 404, statusText: 'Not Found' },
    );

    await fixture.whenStable();
    fixture.detectChanges();

    expect(cards[0].textContent).toContain('Xe đạp địa hình');
    expect(cards[0].textContent).not.toContain('NOT_FOUND');
    expect(cards[1].textContent).toContain('NOT_FOUND');
    expect(cards[1].textContent).not.toContain('Xe đạp địa hình');

    fixture.destroy();
    http.verify();
  });
});
```

`cards[0]` và `cards[1]` được lấy theo thứ tự ID đã khai báo trong `EquipmentDashboardComponent`. Trong production, nếu danh sách card có thể đổi thứ tự, hãy tìm chúng theo entity ID hoặc thuộc tính test phù hợp, không mặc định index là định danh nghiệp vụ.

Trong template dùng Signals và `OnPush`, cần gọi `detectChanges()/whenStable()` theo môi trường test sau khi dispatch/flush. **Không giả định DOM đã cập nhật đồng bộ ngay tại dòng `store.dispatch(...)`**.

### Test payload API trả sai ID

Parser ở mục 9 cần một test riêng. Nếu request E-14 trả object có `id: 'E-27'`, Effect phải phát `Load Failed(E-14, INVALID_RESPONSE)`; UI **không được** hiển thị thiết bị E-27 dưới card E-14.

```ts
// Test này nằm trong describe/beforeEach của mục 19.
it('response sai entity ID trở thành failure', () => {
  load('E-14', 'req-a1');
  const request = http.expectOne('/api/equipment/E-14');
  request.flush({ ...e27, id: 'E-27' });

  let state!: EquipmentDetailsState;
  const sub = store.select(selectEquipmentDetailsState)
    .subscribe(value => { state = value; });

  expect(state.byId['E-14']).toEqual({
    kind: 'failure',
    requestId: 'req-a1',
    reasonCode: 'INVALID_RESPONSE',
  });
  expect(state.byId['E-27']).toBeUndefined();

  sub.unsubscribe();
  http.verify();
});
```

Test này không thay thế kiểm tra authorization server-side. Nó chỉ ngăn client gắn **payload sai định danh** vào key E-14 hoặc hiển thị dữ liệu bị hỏng hợp đồng.

## 23. Dọn state và tài nguyên khi số entity tăng lớn

Dictionary theo ID giải quyết tính đúng của nhiều request nhưng có thể tăng kích thước nếu người dùng mở hàng nghìn thiết bị:

```text
byId:
  E-01 → success
  E-02 → success
  ...
  E-99999 → success
```

Không nên mặc định “mỗi ID từng được xem phải giữ kết quả mãi mãi”. Hãy định nghĩa chính sách phù hợp:

| Phạm vi | Chính sách thường dùng |
|---|---|
| Component chỉ mở một card rồi destroy | Có thể dùng component-scoped state/cache thay Store toàn cục |
| Trang mở nhiều card trong một phiên | Giữ các ID đang hiển thị và các ID gần đây theo giới hạn |
| Dữ liệu cần chia sẻ giữa nhiều route | Store normalized có invalidate theo entity, TTL hoặc thay phiên |
| Có cache server per query | Key chứa user/tenant/query, kiểm tra freshness và giới hạn bộ nhớ |
| Logout/đổi quyền | Xóa hoặc vô hiệu hóa dữ liệu nhạy cảm, hủy request và chặn response cũ |

Việc xóa entry E-14 khi card đóng không nhất thiết phải hủy mọi GET E-14 nếu có **nhiều consumer khác** còn dùng bản ghi ấy. Cần chọn một chủ sở hữu state/request hoặc reference-counting rõ ràng; đừng phát action xóa dữ liệu chung chỉ vì một component bị destroy khi nơi khác còn phụ thuộc.

**Điểm khác nhau giữa request cache và selector memoization:** reducer `byId` là dữ liệu trong Store; một `shareReplay` ở service khác có thể giữ response riêng; còn `createSelector` chỉ memoize phép dẫn xuất từ state. Xóa `byId` không tự xóa cache HTTP, và unsubscribe selector không tự xóa dữ liệu state. Mỗi tầng cần chính sách vòng đời riêng.

### Request bị hủy nhưng loading entry còn lưu?

Trong ví dụ, một action `Load Requested(E-14, req-a2)` vừa làm reducer đặt `loading(A2)`, vừa làm inner A1 bị hủy. Vì thế entry E-14 được chuyển thành loading của A2, không bị kẹt ở loading A1. Logout hoặc Context Activated reset toàn bộ dictionary. Nếu thiết kế thêm action **Cancel Load** mà không thay bằng request mới, reducer còn phải chuyển entry từ loading sang idle/cancelled hoặc restore previous snapshot theo hợp đồng; chỉ unsubscribe HTTP có thể khiến UI **kẹt ở loading mãi**.

Với trường hợp route bị đóng mà feature state vẫn sống, cần quyết định có giữ một request đang chạy để cache hay hủy nó. Đó là chính sách khác với **latest-wins trong cùng entity**.

## 24. Checklist và những sai lầm nên tránh

| Triệu chứng | Nguyên nhân | Khắc phục |
|---|---|---|
| Bấm tải E-27 làm GET E-14 bị hủy | `switchMap` toàn cục theo mọi Load Requested | Song song giữa ID, latest-wins **bên trong** từng ID |
| E-14 cũ ghi đè E-14 mới | `mergeMap` không guard requestId | Lưu `requestId` hiện hành theo entity trong reducer |
| E-27 xong làm spinner E-14 biến mất | Một biến `loading` toàn feature | Dictionary `byId` có state riêng từng ID |
| Lỗi E-27 xuất hiện trong card E-14 | Error state toàn cục hoặc thiếu entityId outcome | `Load Failed` mang đúng ID và reducer cập nhật đúng entry |
| Một request toàn cục mới làm response ID khác bị bỏ | Chỉ có `latestRequestId` ở root | `byId[entityId].requestId` |
| A → B → A vẫn hiển thị response của A trước | So entity ID, không so phiên bản scope | `scopeEpoch` và reset cache/state khi đổi scope |
| Reducer từ chối action nhưng Effect vẫn gọi HTTP | Effect không kiểm tra state đã chấp nhận | `withLatestFrom` + guard ở Effect |
| Response có id khác URL vẫn được commit | Tin mù quáng `get<Equipment>` | Parse runtime + kiểm tra `item.id === entityId` |
| E-27 HTTP lỗi làm các request khác không còn chạy | `catchError` sai cấp hoặc error thoát outer | Bắt lỗi trong inner và phát Failed theo ID |
| Logout mà HTTP vẫn chạy | Chỉ reset Store, chưa unsubscribe | `takeUntil` Session event và guard epoch |
| `groupBy` giữ quá nhiều entity key | Không có vòng đời group/eviction | Chọn duration/teardown theo scope hoặc dùng per-inner notifier |
| `exhaustMap` toàn cục làm mất GET khác ID | Dùng một chính sách khóa cho toàn feature | Phân nhóm theo entity trước khi exhaust |
| Ngàn card làm hàng loạt GET quá tải | `mergeMap` không giới hạn, không cache | Cân nhắc giới hạn concurrency, ưu tiên, dedupe và kiểm tra lại job khi dequeued |
| Button disabled được coi là quyền truy cập | Chỉ chặn UI, không chặn action hoặc HTTP thủ công | Guard client + authorization backend |
| `Cancelled` được hiểu là backend rollback | Nhầm unsubscribe với hoàn tác nghiệp vụ | Dùng cơ chế hủy nghiệp vụ riêng cho POST/PATCH |
| Cache lưu dữ liệu user A sang user B | Không phân vùng/invalidate scope | Key theo phạm vi quyền và reset khi phiên đổi |
| Tạo selector factory mới trong getter | Mất memoization và có thể tạo subscription dư | Giữ selector theo vòng đời hoặc dùng `selectSignal` + `computed` |
| Xóa entry xong spinner vẫn “loading” | Chỉ cancel HTTP, không phát transition state | Reducer có trạng thái Cancelled/Idle theo chính sách |
| Request ID được sinh lại ở Effect sau HTTP | Mất correlation giữa intent và outcome | ID được tạo khi phát command, giữ qua toàn pipeline |

### Trước khi viết Effect, hãy trả lời

1. **Key của công việc là gì?** Entity ID, query key, user ID hay một “lane” logic?
2. **Lượt nào là hiện hành?** Request ID được tạo ở đâu và giữ ra sao?
3. **Có cần giữ song song giữa key khác nhau không?** Nếu có, tránh global `switchMap/exhaustMap` không phù hợp.
4. **Khi request mới cùng key đến thì sao?** Hủy lượt cũ, bỏ lượt mới, xếp hàng hay chạy song song?
5. **Reducer chấp nhận outcome theo điều kiện nào?** ID, request ID, scope, trạng thái loading?
6. **Sau logout/đổi tenant, điều gì được hủy/xóa?** Subscription, cache, Store, retry/timer?
7. **Khi request bị hủy mà không có lượt thay thế, UI trở về trạng thái nào?**
8. **Có cần kiểm thử thứ tự đảo ngược và lỗi từng ID không?** Chỉ test happy path một request không đủ.

## 25. Bài tập thực hành: E-14 và E-27 tải đồng thời

Một hệ thống Angular/ngRx cho hai card tải chi tiết thiết bị bằng HTTP GET. Dữ liệu bài tập:

| Thông tin | Giá trị |
|---|---|
| Ngữ cảnh hiện hành | Epoch `7`, session active |
| Thiết bị A | `E-14`, “Xe đạp địa hình”, `HCM` |
| Thiết bị B | `E-27`, “Máy ảnh”, `HN` |
| Giá E-14 cũ | `60.000 VND/ngày` |
| Giá E-14 mới | `65.000 VND/ngày` |
| Giá E-27 | `120.000 VND/ngày` |
| Endpoint | `GET /api/equipment/:id` |

Các request phát theo thứ tự:

```text
t0: Load Requested(E-14, req-a1, epoch 7)
t1: Load Requested(E-27, req-b1, epoch 7)
t2: Load Requested(E-14, req-a2, epoch 7)
t3: E-27 / req-b1 trả success
t4: E-14 / req-a2 trả success với 65.000 VND/ngày
t5: Callback cũ / req-a1 cố phát success 60.000 VND/ngày
```

### Phần A — Thiết kế state/action

1. Khai báo `Equipment`, `DetailEntry` union và `EquipmentDetailsState` có `byId`, `scopeEpoch`, `sessionActive`.
2. Khai báo `Load Requested`, `Load Succeeded`, `Load Failed` bằng `createActionGroup`. Giải thích vì sao mỗi action kết quả cần cả `entityId` và `requestId`.
3. Tại `t1`, vẽ state loading của E-14 và E-27. Tại `t2`, trường nào đổi, trường nào giữ nguyên?
4. Viết reducer guard theo `current.requestId`, `action.scopeEpoch` và `item.id`. Khi nhận callback `req-a1` ở `t5`, reducer phải trả gì?
5. Nếu E-27 báo lỗi 404 thay vì success ở `t3`, trạng thái E-14 tại `t4` có bị ảnh hưởng không?

### Phần B — Chọn policy Effect

6. Vì sao một `switchMap` toàn cục không phù hợp với E-14/E-27?
7. Viết Effect dùng `mergeMap` cho các ID khác nhau và `takeUntil` khi có `Load Requested` mới cho cùng entity ID.
8. Viết biến thể `groupBy(entityId)` + `switchMap` trong group. Nêu nguy cơ tích lũy group và cách giới hạn vòng đời.
9. Nếu sản phẩm muốn **bỏ lượt nhấn lại cùng ID trong lúc pending** thay vì hủy request cũ, nên dùng toán tử/phương pháp nào theo key?
10. Nếu mỗi lệnh cập nhật hợp đồng **đều phải thực hiện**, vì sao không áp dụng latest-wins của GET cho POST?

### Phần C — Ngữ cảnh, retry và hiệu năng

11. Giả sử `Context Activated(epoch 8)` xảy ra trước `t4`. Cần hủy gì, reset gì và từ chối những outcome nào?
12. Với chuỗi tenant A epoch 7 → B epoch 8 → A epoch 9, vì sao chỉ so E-14 không đủ để bảo vệ dữ liệu?
13. Cùng request GET thất bại tạm thời rồi được retry nội bộ; có nên đổi request ID sau mỗi retry không? Khác gì một action `Load Requested` mới từ người dùng?
14. 5.000 entity ID được tải trong một phiên có thể gây vấn đề gì với Store/cache/`groupBy`? Hãy đề xuất chính sách giới hạn và dọn dẹp.

### Phần D — Kiểm thử

15. Viết unit test reducer cho A1/B1/A2, xác nhận callback A1 không ghi đè kết quả A2.
16. Dùng `HttpTestingController` gửi A1 rồi B1 rồi A2; xác minh A1 bị cancel còn B1 không bị cancel.
17. Viết test E-27 404 nhưng E-14 vẫn thành công và có thể retry E-27.
18. Viết test logout khi cả hai request đang pending và test action mới sau signout không gọi API.
19. Viết test parser khi response E-14 có `id = 'E-27'`, bảo đảm state thành `INVALID_RESPONSE` thay vì success sai.
20. Viết test DOM `OnPush` cho hai card, và nếu chọn `groupBy` thì thêm marble test chứng minh ngắt A1 nhưng giữ B1.

### Tự đối chiếu

Ở `t1`, `byId['E-14'] = loading(req-a1)` và `byId['E-27'] = loading(req-b1)`. Tại `t2`, chỉ E-14 đổi sang `loading(req-a2)`; E-27 vẫn chờ B1. Effect hủy A1 ở client, không hủy B1. Tại `t3`, E-27 success với `120.000 VND/ngày`. Tại `t4`, E-14 success với **65.000 VND/ngày**. Callback A1 ở `t5` bị reducer từ chối vì không còn là request ID hiện hành; E-14 **không** quay lại 60.000.

Nếu E-27 lỗi 404, chỉ entry E-27 chuyển `failure(req-b1, NOT_FOUND)`. Retry của E-27 là `req-b2`; E-14 vẫn giữ success. Khi epoch 8 được công bố, state được reset và mọi outcome epoch 7 bị bỏ, kể cả khi request/SDK trả kết quả muộn. Một request mới thuộc epoch 8 phải có ngữ cảnh hợp lệ và được backend phân quyền.

`switchMap` toàn cục hủy sai GET của entity khác; `exhaustMap` toàn cục có thể bỏ nhầm GET E-27 khi E-14 đang tải. Policy theo **khóa entity** và guard theo **requestId + epoch** là hai lớp cần đi cùng nhau. Với một POST đã được server xử lý, unsubscribe không bảo đảm rollback; cần quy tắc idempotency và xác nhận nghiệp vụ riêng.

## 26. Ghi nhớ

**Entity ID xác định *cái gì* đang tải; request ID xác định *lượt nào*; scope epoch xác định *phiên nào*.** Màn hình có nhiều card/detail cần state theo từng entity, không chỉ một biến `loading` hoặc `latestRequestId` toàn cục. Reducer chỉ commit kết quả khi cả ba định danh còn hợp lệ và trạng thái hiện tại đang chờ đúng request.

Trong NgRx Effects, có thể dùng **`mergeMap` giữa các ID** và `takeUntil` để hủy request cũ cùng ID, hoặc `groupBy(entityId)` rồi `switchMap` trong từng group với chính sách vòng đời rõ ràng. Lỗi HTTP phải được bắt ở inner và gắn đúng ID; logout/đổi tenant phải reset state, dọn subscription và vô hiệu dữ liệu phiên cũ. Signals và selectors chỉ dẫn xuất VM để card đọc trạng thái riêng, không thay trách nhiệm điều phối request của Effect.

Cuối cùng, hãy kiểm thử **hai ID khác nhau chạy đồng thời**, **hai request cùng ID trả đảo thứ tự**, **một ID lỗi không làm chết ID khác**, **logout khi pending**, **response sai entity** và **kết quả cũ cố ghi đè state**. Một luồng reactive đáng tin cậy không chỉ tải được dữ liệu mà còn xác định chính xác **kết quả nào còn quyền xuất hiện ở từng card và từng thời điểm**.
