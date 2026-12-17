# Thiết kế public API của feature để hạn chế phụ thuộc nội bộ

Một ứng dụng Angular dùng NgRx Store để quản lý đơn hàng. Ban đầu, trang danh sách gọi trực tiếp `store.dispatch(ordersLoadRequested(...))`, phần header đọc `selectOrderEntities`, dialog dùng `selectSelectedOrderId`, còn một feature báo cáo import cả `OrdersState` để tự lọc dữ liệu. Mọi màn hình đều chạy được, nhưng khi đội phát triển đổi cấu trúc state từ `entities` sang một query cache, gần như mọi consumer phải sửa theo. Một chi tiết triển khai nội bộ đã trở thành hợp đồng của cả ứng dụng.

**Public API của feature** giải quyết điều đó: nó xác định chính xác **consumer được đọc gì, được yêu cầu thao tác gì và được phép phụ thuộc vào đâu**. Những thông tin như action nội bộ, reducer, cách lưu entity và số lần HTTP là trách nhiệm bên trong feature. Consumer chỉ biết các khái niệm ổn định như “danh sách đơn hàng”, “đang tải”, “chọn một đơn” hoặc “làm mới”.

Bài thuộc chương **NgRx Store** của module **ANGULAR_REACTIVE_PROGRAMMING**, tập trung tổ chức trạng thái và luồng sự kiện trong Angular bằng Signals, RxJS và NgRx; phối hợp đồng bộ/bất đồng bộ, quản lý subscription, hủy yêu cầu cũ và kiểm thử các chuyển đổi trạng thái. Mục tiêu trực tiếp là **thiết kế public API của feature để hạn chế phụ thuộc nội bộ**, không phải chỉ tạo một file `index.ts` xuất tất cả mọi thứ.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Nhận diện sự khác nhau giữa **feature boundary**, **public contract** và những tệp TypeScript có `export` bên trong feature.
2. Chỉ ra các dấu hiệu **coupling** khi consumer import action, entity adapter, selector hoặc state shape riêng tư.
3. Thiết kế API đọc theo **view model chỉ đọc** và API ghi theo **intent/command có nghĩa nghiệp vụ**.
4. Quyết định khi nào nên công khai facade, selector ổn định, action tích hợp hoặc chỉ một route entrypoint.
5. Tổ chức một feature NgRx gồm actions, reducer, selectors, effects, API service, facade và public entrypoint mà không phụ thuộc vòng.
6. Dùng `createFeature`, `createReducer`, `createSelector`, `Store.selectSignal` và `Store.select` mà không rò cấu trúc Store nội bộ ra component.
7. Đặt logic request key, loading/error và guard outcome lỗi thời bên trong feature; consumer không phải biết `requestId`.
8. Đăng ký Store/Effects ở phạm vi thích hợp bằng `provideState`/`provideEffects`, tránh nhầm provider scope với quyền sở hữu state.
9. Thiết kế kiểm thử public contract, reducer, Effects và consumer sao cho **refactor nội bộ không buộc sửa tất cả test**.
10. Tạo kế hoạch chuyển từ deep imports sang một API có versioning và quy tắc kiểm soát dependency.

## 2. API công khai là một lời hứa, không phải danh sách file export

Trong TypeScript, một class có thể dùng `export` để các file **cùng feature** import lẫn nhau. Điều đó **không có nghĩa** class phải được xem là public API cho toàn ứng dụng.

Ví dụ cấu trúc:

```text
features/
  orders/
    index.ts                 <-- public entrypoint
    orders.contract.ts       <-- kiểu dữ liệu công khai
    orders.facade.ts         <-- API đọc và command
    orders.providers.ts      <-- đăng ký providers
    orders.routes.ts         <-- route entrypoint
    orders-page.component.ts
    internal/
      orders.actions.ts      <-- internal
      orders.feature.ts      <-- reducer + feature key
      orders.selectors.ts    <-- selector chi tiết
      orders.effects.ts      <-- kết nối action -> HTTP
      orders.api.ts          <-- HttpClient, DTO/transport
      orders-request-ids.ts  <-- ID của request hiện hành
```

Trong ví dụ này, chỉ nội dung **được re-export có chọn lọc trong `index.ts`** mới là lời hứa hỗ trợ chính thức đối với feature khác.

**Cần phân biệt:** Không xuất qua barrel **chưa đủ tạo ranh giới cứng**. Một consumer vẫn có thể viết deep import tương đối tới `internal/orders.actions.ts` nếu công cụ build cho phép. Dùng module boundary lint, TypeScript path alias/package `exports` và code review để củng cố hợp đồng.

### 2.1. Coupling khó thấy hơn import lỗi

| Consumer làm gì? | Phụ thuộc nội bộ hình thành | Khi refactor xảy ra |
| --- | --- | --- |
| Import `OrdersState`, đọc `state.entities[id]` | Hình dạng lưu state | Chuyển sang adapter/cache làm consumer vỡ |
| Dispatch `OrdersActions.searchRequested` | Tên action, payload, request ID | Đổi debounce/retry/request key ảnh hưởng consumer |
| Import `selectOrderIds` rồi tự map entity | Cấu trúc normalization | Đổi selector và cách lưu dữ liệu lan rộng |
| Gọi trực tiếp `OrdersApi.search` từ component | HTTP endpoint, DTO, lỗi transport | Đổi API làm component phải xử lý lại |
| Chọn dữ liệu bằng `store.select('orders')` | Feature key là string | Đổi tên feature hoặc lazy setup làm lỗi |
| Dùng `OrdersFacade.search(filter)` và `vm()` | Hợp đồng intent + view model | Có thể thay reducer/cache mà consumer giữ nguyên |

Một API hẹp không nhất thiết có ít method nhất, mà là **chỉ phơi bày những khái niệm consumer thực sự cần**.

### 2.2. Câu hỏi cần trả lời trước khi export

- Ai là consumer: component trong feature, route cha, feature khác hay một thư viện bên ngoài?
- Consumer cần **đọc dữ liệu nào** để render hoặc quyết định thao tác?
- Consumer được phép **yêu cầu thao tác gì**, với điều kiện/validation nào?
- Có phải consumer cần biết **một action đã phát** hay chỉ cần biết **kết quả nghiệp vụ**?
- Nếu đổi NgRx Store sang SignalStore, service local hoặc query cache, consumer có cần sửa không?
- API này sống trong một route, trong một feature module hay toàn ứng dụng?
- Làm sao kiểm thử và giám sát những thay đổi tương thích/không tương thích?

## 3. Bốn lớp thường có trong một feature NgRx

```mermaid
flowchart LR
    C[Consumer ở ngoài feature] --> P[Public API: facade / contract / route]
    P --> SEL[Private selectors]
    P --> ACT[Private actions]
    SEL --> STORE[NgRx Store: private state / reducer]
    ACT --> STORE
    ACT --> EFF[Effects]
    EFF --> API[HTTP/API adapter]
    API --> EFF
    EFF --> STORE
    STORE --> SEL
```

| Lớp | Trách nhiệm | Thường public? |
| --- | --- | --- |
| **Contract** | Kiểu input/output ổn định, ngôn ngữ feature | Có, nếu consumer cần dùng |
| **Facade / gateway** | View model chỉ đọc, command, orchestration ở ranh giới | Có |
| **NgRx internals** | Reducer, state shape, actions kỹ thuật, selectors theo entity | Không, trừ API ổn định đã quyết định |
| **Infrastructure** | HTTP, DTO, request ID, cache, persistence | Không |
| **Routing/providers** | Gắn feature vào app và injector phù hợp | Có thể public qua entrypoint riêng |

Điểm mấu chốt: **facade không phải một Store thứ hai**. Nó không cần giữ bản sao writable của tất cả dữ liệu NgRx; đọc bằng selector và phát command vào Store là đủ. Nếu facade giữ thêm state UI cục bộ, quyền sở hữu và vòng đời của state đó phải được giải thích riêng.

## 4. Chọn mức public API theo nhu cầu thật

Không phải feature nào cũng buộc phải có facade. Có ba lựa chọn thường gặp:

| Lựa chọn | Public cho consumer | Phù hợp khi | Chi phí cần xét |
| --- | --- | --- | --- |
| **Facade-first** | `OrdersFacade` + contract nhỏ | Muốn giấu NgRx implementation và giữ component đơn giản | Một lớp trung gian, cần thiết kế method ổn định |
| **Selectors/actions có chủ đích** | Một số selector/action nghiệp vụ được cam kết | Nhiều Effects/features cần compose qua Store trực tiếp | Consumer bị gắn với NgRx và action semantics |
| **Route-only entrypoint** | `ORDERS_ROUTES`/component route | Feature phần lớn tự chứa, không có consumer dữ liệu bên ngoài | Trao đổi liên feature qua routing/domain events |

Một dự án NgRx thuần dùng `Store.dispatch` và selector công khai **không tự động sai**. Điều sai là export **mọi internals theo mặc định** rồi không quản lý contract. Bài này chọn facade-first để người học thấy rõ ranh giới, đồng thời thảo luận những trường hợp công khai action/selector ổn định ở mục 13.

## 5. Ví dụ xuyên suốt: feature đơn hàng có public contract nhỏ

Màn hình danh sách đơn hàng cần:

- Tìm theo từ khóa và trạng thái đơn.
- Hiển thị danh sách, thông báo loading/error.
- Giữ dữ liệu cũ của **cùng query** khi refresh.
- Chọn một đơn hàng để xem thông tin.
- Không nhận dữ liệu từ request trước sau khi người dùng đổi bộ lọc.
- Có thể có nhiều consumer cùng đọc view model mà **không gửi HTTP trùng chỉ vì có nhiều người đọc**.

Feature sẽ quyết định cách lưu entity, query key, request ID và HTTP. Consumer chỉ dùng:

```ts
// Public contract mong muốn:
orders.vm();             // Signal<OrdersListVm>
orders.vm$;              // Observable<OrdersListVm> nếu cần RxJS
orders.search(filter);   // Yêu cầu thay bộ lọc và tải dữ liệu
orders.refresh();        // Buộc tải lại theo bộ lọc hiện hành
orders.selectOrder(id);  // Chọn một đơn hàng theo ID
```

**Không** có phương thức `setEntities(...)`, `setLoading(...)`, `clearInternalCache()` hoặc `dispatch(action: Action)` trong API public. Các method đó buộc consumer hiểu hoặc phá invariant nội bộ.

### 5.1. Định nghĩa kiểu public cho consumer

File ý tưởng: `orders.contract.ts`.

```ts
export type OrderStatus =
  | 'draft'
  | 'paid'
  | 'cancelled';

export type OrdersFilter = Readonly<{
  search: string;
  status: OrderStatus | 'all';
}>;

export type OrdersPhase =
  | 'idle'
  | 'loading'
  | 'ready'
  | 'error';

export type OrderSummary = Readonly<{
  id: string;
  label: string;
  amountCents: number;
  status: OrderStatus;
}>;

export type OrdersListVm = Readonly<{
  filter: OrdersFilter;
  phase: OrdersPhase;
  items: readonly OrderSummary[];
  selectedOrderId: string | null;
  errorMessage: string | null;
  hasStaleData: boolean;
  canRetry: boolean;
}>;

export const DEFAULT_ORDERS_FILTER: OrdersFilter = {
  search: '',
  status: 'all',
};
```

Đây là **hợp đồng hiển thị**, không phải mô hình DTO của HTTP hoặc `OrdersState`. `OrderSummary` chứa đúng trường cần cho UI; nếu backend có thêm `internalRiskScore` hoặc dữ liệu nội bộ, consumer không nhận nó chỉ vì endpoint có trả.

`Readonly` và mảng `readonly` giúp chặn thay đổi bằng TypeScript ở các điểm sử dụng đúng kiểu, nhưng không deep-freeze dữ liệu runtime. Reducer/selector vẫn phải bất biến; không dựa vào public typing như một cơ chế bảo mật.

### 5.2. API công khai nên nói ngôn ngữ nghiệp vụ

| Public API tốt | API làm lộ implementation | Vấn đề với API thứ hai |
| --- | --- | --- |
| `search(filter)` | `dispatchSearchRequestedAction(filter, requestId)` | Consumer phải tạo request ID |
| `refresh()` | `reloadWhenCacheExpired(force: true)` | Consumer biết cache policy |
| `selectOrder(id)` | `updateSelectedEntityIdInStore(id)` | Rò state shape và cơ chế Store |
| `vm: Signal<OrdersListVm>` | `entities$: Observable<EntityState<...>>` | Consumer tự normalize/join |
| `provideOrdersFeature()` | Từng consumer tự `provideState` và `provideEffects` | Cấu hình bị rải rác |

Tên API tốt cũng cần rõ **side effect**: `search` trong bài sẽ kích hoạt load, không chỉ cập nhật bộ lọc cục bộ. Nếu API chỉ đổi một giá trị mà chưa fetch, nên đặt tên `setFilter` và cung cấp lệnh load rõ ràng để tránh hiểu sai.

## 6. Cấu trúc nội bộ: DTO khác public summary

Bên trong feature, API có thể trả một kiểu khác:

```ts
// internal/orders.api.ts
import { HttpClient } from '@angular/common/http';
import { Injectable, inject } from '@angular/core';
import { Observable } from 'rxjs';
import type { OrdersFilter, OrderStatus } from '../orders.contract';

export type OrderRecord = Readonly<{
  id: string;
  code: string;
  totalCents: number;
  status: OrderStatus;
  internalRiskScore?: number;
}>;

@Injectable({ providedIn: 'root' })
export class OrdersApi {
  private readonly http = inject(HttpClient);

  search(filter: OrdersFilter): Observable<readonly OrderRecord[]> {
    return this.http.get<readonly OrderRecord[]>('/api/orders', {
      params: {
        // Contract tìm kiếm không phân biệt chữ hoa/chữ thường,
        // thống nhất với cách tạo query key trong Store.
        q: filter.search.trim().toLowerCase(),
        status: filter.status,
      },
    });
  }
}
```

File `OrdersApi` là infrastructure adapter bên trong feature, **không export qua public entrypoint**. Khai báo generic `HttpClient.get<T>` không tự validate JSON runtime. Nếu dữ liệu ngoài mạng phải được kiểm tra schema/authorization, đặt kiểm tra tại boundary adapter này.

### 6.1. Chuyển DTO thành view model, không đưa DTO đi khắp app

```ts
// Pure mapping, dùng bên trong selector:
function toSummary(record: OrderRecord): OrderSummary {
  return {
    id: record.id,
    label: record.code,
    amountCents: record.totalCents,
    status: record.status,
  };
}
```

Trong ví dụ, public `amountCents` là số nguyên đơn vị nhỏ, tránh mơ hồ về làm tròn tiền. UI có thể format theo locale/currency khi render. Nếu domain có nhiều currency, contract phải có `currency` thay vì ngầm coi mọi đơn đều dùng cùng một loại tiền.

### 6.2. Query key là implementation, không bắt consumer quản lý

```ts
// internal/orders.query-key.ts
import type { OrdersFilter } from '../orders.contract';

export function ordersFilterKey(filter: OrdersFilter): string {
  return JSON.stringify([
    filter.search.trim().toLowerCase(),
    filter.status,
  ]);
}
```

Sử dụng mảng thứ tự trường cố định để tránh key mơ hồ. Nếu API còn phụ thuộc workspace, tenant, locale, sort hoặc page, **phải thêm chúng vào key và contract trước khi dùng cache/replay**. Ví dụ này giả định Orders feature chỉ có một phạm vi người dùng đang đăng nhập; khi thay phiên cần xóa state dữ liệu và chặn leak từ request cũ.

**Không** công khai `ordersFilterKey` nếu consumer không có nhu cầu với query key. Nó là chi tiết tối ưu/invariant nội bộ, không phải ngôn ngữ nghiệp vụ của giao diện.

## 7. Actions nội bộ: event intent khác outcome HTTP

File `internal/orders.actions.ts`:

```ts
import {
  createActionGroup,
  emptyProps,
  props,
} from '@ngrx/store';

import type { OrdersFilter } from '../orders.contract';
import type { OrderRecord } from './orders.api';

export const OrdersEvents = createActionGroup({
  source: 'Orders Feature',
  events: {
    'Search Requested': props<{
      filter: OrdersFilter;
      requestId: number;
      origin: 'input' | 'refresh';
    }>(),
    'Search Succeeded': props<{
      requestId: number;
      key: string;
      orders: readonly OrderRecord[];
    }>(),
    'Search Failed': props<{
      requestId: number;
      key: string;
      message: string;
    }>(),
    'Order Selected': props<{ id: string | null }>(),
    'Reset For Session': emptyProps(),
  },
});
```

`createActionGroup` tạo các action creators như `OrdersEvents.searchRequested` và `OrdersEvents.searchSucceeded`. Dù action creators phải được `export` ở **tệp nội bộ** để reducer/Effects sử dụng, **không re-export `OrdersEvents` trong `index.ts`**.

### 7.1. Vì sao không để consumer tự dispatch?

Ví dụ coupling:

```ts
// Anti-pattern ở một feature ngoài Orders:
store.dispatch(OrdersEvents.searchRequested({
  filter: { search: 'angular', status: 'all' },
  requestId: 17,
  origin: 'input',
}));
```

Consumer vừa phải hiểu `requestId` vừa phải quyết định debounce. Nếu hai nơi cùng dùng `requestId=17`, reducer có thể nhầm kết quả cũ. Khi thay đổi caching policy, mọi consumer lại cần cập nhật.

Public `orders.search(filter)` cho phép facade tạo ID, chọn origin, normalize input và dispatch đúng action. Nếu app cần cross-feature orchestration có tính nghiệp vụ, có thể công khai **action domain ổn định** riêng, không phải kỹ thuật load request; xem mục 13.

### 7.2. NgRx action không phải quyền truy cập dữ liệu

Dù `OrdersEvents` internal, event/payload chạy trong client và devtools có thể quan sát được. Không đặt token bí mật, dữ liệu nhạy cảm không cần thiết hoặc backend authorization logic vào action với giả định “không export tức là an toàn”. Backend vẫn phải xác thực quyền và dữ liệu đầu vào.

## 8. State nội bộ: owner của cache data và request đang chạy

Một state slice tối giản:

```ts
// internal/orders.feature.ts
import {
  createFeature,
  createReducer,
  on,
} from '@ngrx/store';

import {
  DEFAULT_ORDERS_FILTER,
} from '../orders.contract';
import type {
  OrdersFilter,
  OrdersPhase,
} from '../orders.contract';
import type { OrderRecord } from './orders.api';
import { OrdersEvents } from './orders.actions';
import { ordersFilterKey } from './orders.query-key';

export type OrdersState = Readonly<{
  filter: OrdersFilter;
  ids: readonly string[];
  entities: Readonly<Record<string, OrderRecord>>;
  dataKey: string | null;
  phase: OrdersPhase;
  activeRequestId: number | null;
  activeRequestKey: string | null;
  selectedOrderId: string | null;
  errorMessage: string | null;
}>;

export const initialOrdersState: OrdersState = {
  filter: DEFAULT_ORDERS_FILTER,
  ids: [],
  entities: {},
  dataKey: null,
  phase: 'idle',
  activeRequestId: null,
  activeRequestKey: null,
  selectedOrderId: null,
  errorMessage: null,
};

export const ordersReducer = createReducer(
  initialOrdersState,

  on(OrdersEvents.searchRequested, (
    state, { filter, requestId },
  ): OrdersState => {
    const key = ordersFilterKey(filter);
    const sameData = state.dataKey === key;

    return {
      ...state,
      filter,
      ids: sameData ? state.ids : [],
      entities: sameData ? state.entities : {},
      dataKey: sameData ? state.dataKey : null,
      phase: 'loading',
      activeRequestId: requestId,
      activeRequestKey: key,
      selectedOrderId:
        sameData ? state.selectedOrderId : null,
      errorMessage: null,
    };
  }),

  on(OrdersEvents.searchSucceeded, (
    state, { requestId, key, orders },
  ): OrdersState => {
    if (state.activeRequestId !== requestId ||
        state.activeRequestKey !== key) {
      return state; // Bỏ outcome lỗi thời.
    }

    // Dictionary không có Object.prototype: ID từ API không thể
    // vô tình va chạm với key đặc biệt như "__proto__".
    const entities: Record<string, OrderRecord> =
      Object.create(null) as Record<string, OrderRecord>;
    const ids: string[] = [];

    for (const order of orders) {
      if (!entities[order.id]) ids.push(order.id);
      entities[order.id] = order;
    }

    return {
      ...state,
      ids,
      entities,
      dataKey: key,
      phase: 'ready',
      activeRequestId: null,
      activeRequestKey: null,
      selectedOrderId:
        state.selectedOrderId && entities[state.selectedOrderId]
          ? state.selectedOrderId
          : null,
      errorMessage: null,
    };
  }),

  on(OrdersEvents.searchFailed, (
    state, { requestId, key, message },
  ): OrdersState => {
    if (state.activeRequestId !== requestId ||
        state.activeRequestKey !== key) {
      return state;
    }

    return {
      ...state,
      phase: 'error',
      activeRequestId: null,
      activeRequestKey: null,
      errorMessage: message,
      // Dữ liệu cũ cùng key vẫn còn trong ids/entities
      // nếu load mới là refresh.
    };
  }),

  on(OrdersEvents.orderSelected, (state, { id }): OrdersState => ({
    ...state,
    selectedOrderId: id && state.entities[id] ? id : null,
  })),

  on(OrdersEvents.resetForSession, (): OrdersState =>
    initialOrdersState,
  ),
);

export const ordersFeature = createFeature({
  name: 'orders',
  reducer: ordersReducer,
});
```

`createFeature` tự tạo selector gốc như `ordersFeature.selectOrdersState` và selector cho các thuộc tính trong state. Những selector đó là **công cụ nội bộ**, không phải API bắt buộc cho consumer ngoài feature.

### 8.1. Những invariant đã được reducer bảo vệ

| Invariant | Bảo vệ ở đâu? |
| --- | --- |
| Outcome cũ không ghi đè query mới | So sánh cả `requestId` và `key` |
| Khi đổi query, không hiển thị entity của query trước | Xóa `ids/entities` nếu `dataKey` khác |
| Khi refresh cùng key, có thể giữ dữ liệu đang xem | Giữ `ids/entities` nếu cùng `dataKey` |
| HTTP lỗi không tự biến cache thành “danh sách rỗng thành công” | Nhánh `searchFailed` đặt `phase='error'` |
| Order được chọn phải nằm trong tập hiện hành | Kiểm tra `entities[id]` trước khi nhận |
| Request state được kết thúc sau success/failure hợp lệ | Đặt `activeRequestId/Key=null` |
| Đổi user/session không mang theo state cũ | Có event reset, cần dispatch đúng lúc |

Đây là ràng buộc nghiệp vụ/feature. Consumer **không cần biết** nó dùng `Record`, entity adapter hay query cache. Nếu sau này chuyển sang `@ngrx/entity`, hợp đồng `OrdersListVm` có thể giữ nguyên.

### 8.2. Khi nào không được giữ cache cùng key?

Ví dụ này không chứa tenant/user ID trong filter, vì giả định mỗi instance Store có một scope tài khoản đang đăng nhập. **Nếu ứng dụng đổi tài khoản mà vẫn giữ Store instance**, phải dispatch reset/invalidate **ngay khi thay phiên**, hủy request cũ và ngăn dữ liệu cũ lộ ra màn hình mới.

Với ứng dụng multi-tenant, một lựa chọn rõ ràng hơn là thêm `scopeId` vào key và filter của feature, có kiểm thử session isolation. **Request ID chỉ bảo vệ race, không thay thế authorization ở backend.**

## 9. Selectors nội bộ xây public view model ổn định

File `internal/orders.selectors.ts`:

```ts
import { createSelector } from '@ngrx/store';

import type {
  OrderSummary,
  OrdersListVm,
} from '../orders.contract';
import type { OrderRecord } from './orders.api';
import { ordersFeature } from './orders.feature';
import { ordersFilterKey } from './orders.query-key';

function toSummary(order: OrderRecord): OrderSummary {
  return {
    id: order.id,
    label: order.code,
    amountCents: order.totalCents,
    status: order.status,
  };
}

export const selectOrdersVm = createSelector(
  ordersFeature.selectOrdersState,
  (state): OrdersListVm => {
    const items = state.ids
      .map(id => state.entities[id])
      .filter((order): order is OrderRecord => order !== undefined)
      .map(toSummary);

    const sameQueryData =
      state.dataKey === ordersFilterKey(state.filter);

    return {
      filter: state.filter,
      phase: state.phase,
      items: sameQueryData ? items : [],
      selectedOrderId: sameQueryData
        ? state.selectedOrderId
        : null,
      errorMessage: state.errorMessage,
      hasStaleData:
        sameQueryData &&
        (state.phase === 'loading' || state.phase === 'error') &&
        state.dataKey !== null,
      canRetry: state.phase === 'error',
    };
  },
);
```

Selector chuyển dữ liệu nội bộ thành `OrdersListVm`. Nếu reducer đổi sang entity adapter, chỉ selector mapping này cần thay; component vẫn đọc `vm().items`.

### 9.1. Selector cần thuần và không mutate

```ts
// Anti-pattern trong selector:
state.ids.sort(); // Mutate mảng thuộc Store.

const sorted = [...state.ids].sort(); // Có thể sắp trên bản sao.
```

Selector nên là hàm thuần: input state giống nhau → output giống nhau, không gọi HTTP và không dispatch action. NgRx memoization giúp tránh tính toán lại không cần thiết khi các input không đổi; nó không thay thế việc giữ reducer bất biến.

### 9.2. Không xuất toàn bộ Store State qua view model

Nếu `OrdersListVm` chứa `entities: Record<string,OrderRecord>` chỉ để component tự join, thì facade chưa thực sự tạo ranh giới. Public nên phục vụ **use case hiển thị**, không buộc consumer hiểu chuẩn hóa entity.

Một API có thể có nhiều view model ổn định:

- `ordersListVm` cho danh sách.
- `orderDetailVm(id)` cho chi tiết.
- `ordersSummaryVm` cho header/tổng quan.

Nhưng không cần tạo một public getter cho từng thuộc tính trong reducer. Những getter như `getActiveRequestId()` hoặc `getDataKey()` thường là dấu hiệu đang leak implementation.

## 10. Effects nội bộ: hủy HTTP cũ và bảo vệ thứ tự kết quả

File `internal/orders.effects.ts`:

```ts
import { Injectable, inject } from '@angular/core';
import { Actions, createEffect, ofType } from '@ngrx/effects';
import {
  catchError,
  map,
  of,
  switchMap,
  takeUntil,
  timer,
} from 'rxjs';

import { OrdersApi } from './orders.api';
import { OrdersEvents } from './orders.actions';
import { ordersFilterKey } from './orders.query-key';

@Injectable()
export class OrdersEffects {
  private readonly actions$ = inject(Actions);
  private readonly api = inject(OrdersApi);

  readonly search$ = createEffect(() => this.actions$.pipe(
    ofType(OrdersEvents.searchRequested),

    // Mỗi yêu cầu mới khiến inner timer/HTTP cũ bị unsubscribe.
    switchMap(({ filter, requestId, origin }) => {
      const key = ordersFilterKey(filter);

      // Input chờ 250 ms; Refresh bỏ qua debounce.
      const gate$ = origin === 'input' ? timer(250) : of(0);

      return gate$.pipe(
        switchMap(() => this.api.search(filter).pipe(
          map(orders => OrdersEvents.searchSucceeded({
            requestId,
            key,
            orders,
          })),
          catchError(() => of(OrdersEvents.searchFailed({
            requestId,
            key,
            message: 'Không tải được đơn hàng.',
          }))),
        )),
        // Logout/reset không chỉ xóa reducer state; còn cần
        // unsubscribe timer/HTTP thuộc phiên cũ.
        takeUntil(this.actions$.pipe(
          ofType(OrdersEvents.resetForSession),
        )),
      );
    }),
  ));
}
```

**Vì sao `switchMap` bên ngoài quan trọng?** Khi có `searchRequested` mới, inner timer/HTTP cũ bị unsubscribe ngay khi **action mới đến Effect**. Nếu đặt `debounceTime(250)` trước outer `switchMap`, request đang chạy cho query cũ có thể tiếp tục sống suốt khoảng đợi query mới.

HTTP lỗi được catch **bên trong** từng lần search để Effect tiếp tục xử lý những action sau. Reducer còn kiểm tra `requestId/key`, bảo vệ khi outcome cũ xuất hiện qua đường khác hoặc do một thay đổi tương lai trong concurrency policy.

### 10.1. Đọc đúng quan hệ action → HTTP → reducer

```text
OrdersFacade.search(filter B)
    -> tạo requestId và dispatch searchRequested(B)
       -> reducer: filter B, phase loading, activeRequestId=B
       -> Effect: hủy timer/HTTP A
          -> sau 250ms: GET /api/orders B
             -> searchSucceeded(B) / searchFailed(B)
                -> reducer chỉ chấp nhận nếu activeRequestId=B
                   -> selectOrdersVm -> facade.vm()
```

**Request IDs chỉ là cơ chế nội bộ.** Không bắt consumer phải truyền `requestId` hoặc ghi logic “nếu request cũ thì đừng hiển thị” ở mọi component.

### 10.2. Refresh không bị chặn bởi query giống nhau

Với API `refresh()`, facade dispatch một `searchRequested` mới có origin `refresh`, request ID mới, dù filter không đổi. Không đặt `distinctUntilChanged` vào toàn bộ action stream rồi làm mất lệnh refresh. Ngược lại, thao tác search liên tục với cùng nội dung có thể được tối ưu nếu contract sản phẩm yêu cầu; đó là quyết định bên trong feature và cần test.

### 10.3. HTTP complete khác request state

`HttpClient` tạo cold Observable theo subscription; một GET thành công thường phát một body và complete. `search$` là **Effect dài hạn** nghe nhiều action, nên một HTTP complete không làm Effect hoàn tất. `switchMap` tiếp tục nhận action mới, và `catchError` trong inner ngăn một lỗi HTTP kết thúc stream outer.

### 10.4. Khi `switchMap` không đủ cho nghiệp vụ ghi

Đối với search latest-only, hủy request cũ phù hợp. Với lệnh ghi như “Thanh toán”, unsubscribe client không chứng minh backend đã rollback. Public API có thể có `pay(orderId)` nhưng implementation cần idempotency key, confirm/reconcile, hoặc `exhaustMap`/`concatMap` theo contract. Không mặc định copy `switchMap` cho mọi Effects chỉ vì nó giúp loại kết quả cũ.

## 11. Facade: chuyển intent công khai thành action nội bộ

Một facade tốt không phải Store thứ hai. Nó đọc selectors và phát commands; không giữ thêm một `BehaviorSubject` copy toàn bộ entity list để tự đồng bộ với NgRx.

### 11.1. Cấp request ID tại một owner chung

File `internal/orders-request-ids.ts`:

```ts
import { Injectable } from '@angular/core';

@Injectable({ providedIn: 'root' })
export class OrdersRequestIds {
  private counter = 0;

  next(): number {
    return ++this.counter;
  }
}
```

Bộ đếm được chia sẻ bởi các facade trong **cùng root injector** và đủ để phân biệt request trong một phiên Store. Nó không bền vững qua reload, không phải khóa idempotency của backend và không có giá trị bảo mật. Với nhiều Store độc lập hoặc workflow dài hạn, request identity cần scope rõ ràng hơn.

### 11.2. Facade công khai

File `orders.facade.ts`:

```ts
import { Injectable, inject } from '@angular/core';
import type { Signal } from '@angular/core';
import { Store } from '@ngrx/store';
import type { Observable } from 'rxjs';

import type { OrdersFilter, OrdersListVm } from './orders.contract';
import { OrdersEvents } from './internal/orders.actions';
import { OrdersRequestIds } from './internal/orders-request-ids';
import { selectOrdersVm } from './internal/orders.selectors';

@Injectable()
export class OrdersFacade {
  private readonly store = inject(Store);
  private readonly ids = inject(OrdersRequestIds);

  // Signal đọc từ Store. Consumer không thể gọi vm.set(...).
  readonly vm: Signal<OrdersListVm> =
    this.store.selectSignal(selectOrdersVm);

  // Dành cho consumer thật sự cần RxJS/AsyncPipe.
  readonly vm$: Observable<OrdersListVm> =
    this.store.select(selectOrdersVm);

  search(filter: OrdersFilter): void {
    this.store.dispatch(OrdersEvents.searchRequested({
      filter: {
        search: filter.search,
        status: filter.status,
      },
      requestId: this.ids.next(),
      origin: 'input',
    }));
  }

  refresh(): void {
    this.store.dispatch(OrdersEvents.searchRequested({
      filter: this.vm().filter,
      requestId: this.ids.next(),
      origin: 'refresh',
    }));
  }

  selectOrder(id: string | null): void {
    this.store.dispatch(OrdersEvents.orderSelected({ id }));
  }
}
```

Consumer biết `vm`, `vm$`, `search`, `refresh`, `selectOrder`. Họ không biết action nào được dispatch, request ID tăng ra sao, debounce dài bao lâu, và reducer lưu entities bằng `Record` hay entity adapter.

### 11.3. Hai cách đọc Store, chọn vừa đủ

- `Store.selectSignal(selector)` đưa selector NgRx thành một **Signal chỉ đọc**, phù hợp template Angular dùng `vm()` và `computed`.
- `Store.select(selector)` trả **Observable**, phù hợp `AsyncPipe` hoặc khi consumer thật sự cần các RxJS operator.
- Dùng cả `vm` và `vm$` chỉ khi có consumer cần cả hai. Một API hẹp hơn có thể chỉ công khai một cách đọc để giảm số contract phải duy trì.
- Không cần gọi thêm `toSignal(store.select(...))` ở mỗi component nếu đã có `Store.selectSignal` phù hợp. Với Observable khác ngoài Store, `toSignal` vẫn hữu ích theo injection context.

Việc subscribe hai selector từ cùng một NgRx Store **không tự tạo HTTP**. Trong thiết kế này, **dispatch action** mới khiến Effect khởi động HTTP. Đừng đặt HTTP trực tiếp trong getter `vm$` để rồi mỗi consumer tạo request riêng.

### 11.4. Không biến facade thành cổng dispatch bất kỳ action

```ts
// Anti-pattern: không thật sự che internals.
dispatch(action: Action): void {
  this.store.dispatch(action);
}
```

Nếu public facade cho phép dispatch mọi action, consumer vẫn phải biết tên và payload action riêng. Cần các method mang intent, ví dụ `search(filter)` thay vì `dispatchSearchRequested(filter, requestId)`. Một số domain events ổn định có thể được công khai **chủ đích**, nhưng không mở toàn bộ technical actions chỉ để tiện import.

### 11.5. Đừng trả đối tượng writable của Store

`OrdersListVm` dùng kiểu readonly, nhưng `Readonly` của TypeScript không deep-freeze runtime. Reducer phải cập nhật bất biến, selector không mutate input. Consumer cũng không được `push` vào `vm().items` hay sửa property của `OrderSummary` bằng type cast. Nếu cần phát hiện sớm, bật runtime immutability checks cho môi trường dev/test theo cấu hình dự án.

## 12. Provider và route entrypoint công khai

Nếu mọi component phải biết cách gọi `provideState(ordersFeature)` và `provideEffects(OrdersEffects)`, cấu hình nội bộ lại bị phơi ra nhiều nơi. Một provider function tạo điểm đăng ký ổn định.

### 12.1. Export hàm đăng ký, không export reducer để app tự cấu hình

File `orders.providers.ts`:

```ts
import {
  makeEnvironmentProviders,
} from '@angular/core';
import type { EnvironmentProviders } from '@angular/core';
import { provideEffects } from '@ngrx/effects';
import { provideState } from '@ngrx/store';

import { OrdersFacade } from './orders.facade';
import { OrdersEffects } from './internal/orders.effects';
import { ordersFeature } from './internal/orders.feature';

export function provideOrdersFeature(): EnvironmentProviders {
  return makeEnvironmentProviders([
    provideState(ordersFeature),
    provideEffects(OrdersEffects),
    OrdersFacade,
  ]);
}
```

App chỉ biết `provideOrdersFeature()` trong một nơi có thể nhận `EnvironmentProviders`, chẳng hạn route providers hay application providers. Nó không phải import `OrdersEffects` hoặc `ordersFeature`.

### 12.2. Một entrypoint route dùng cho lazy loading

File `orders.routes.ts`:

```ts
import type { Routes } from '@angular/router';
import { provideOrdersFeature } from './orders.providers';

export const ORDERS_ROUTES: Routes = [{
  path: '',
  providers: [provideOrdersFeature()],
  loadComponent: () =>
    import('./orders-page.component')
      .then(module => module.OrdersPageComponent),
}];
```

Ở tầng app composition:

```ts
// app.routes.ts
import type { Routes } from '@angular/router';

export const routes: Routes = [{
  path: 'orders',
  loadChildren: () =>
    import('./features/orders')
      .then(feature => feature.ORDERS_ROUTES),
}];
```

Trong cấu hình ứng dụng, root NgRx và HTTP có thể được đăng ký như sau:

```ts
// Snippet trong ApplicationConfig.providers:
providers: [
  provideRouter(routes),
  provideHttpClient(),
  provideStore(),
  provideEffects(),
],
```

Những symbol trên đến từ `@angular/router`, `@angular/common/http`, `@ngrx/store` và `@ngrx/effects`. Ví dụ này dùng root Store và root Effects setup, còn feature reducer/Effects được đăng ký ở route.

**Không suy rằng route providers đồng nghĩa Store state tự reset ngay khi navigate.** Vòng đời injector, route reuse và NgRx feature registration có thể khác kỳ vọng; cần chính sách reset hoặc rehydrate khi business yêu cầu.

### 12.3. Component-scoped facade không tự tạo Store slice độc lập

Dù có nhiều `OrdersFacade` instance ở những injector khác nhau, `ordersFeature` đăng ký slice theo **feature key trong Store tương ứng**. Hai component cùng Store/root feature key có thể dùng chung dữ liệu. Nếu cần nhiều widget Orders độc lập trên một màn hình, phải thiết kế state keyed theo `widgetId/queryId` hoặc dùng component-local state/ComponentStore cho chiều state riêng. Không cho rằng mỗi facade là một bản NgRx Store khác.

### 12.4. Scope là một phần của public API

Nếu `OrdersFacade` chỉ được provide trong route Orders, feature ngoài route đó không thể mặc nhiên inject service. Muốn dùng liên feature, cần owner có scope phù hợp: một provider cấp app, một public domain interface hoặc integration event. Thay vị trí provider có thể làm consumer vỡ dù chữ ký method không đổi.

### 12.5. Tích hợp logout mà không xuất action reset nội bộ

Một giải pháp là feature Orders nghe **domain event công khai từ feature xác thực**, sau đó tự dispatch `OrdersEvents.resetForSession`. Consumer ngoài Orders chỉ biết event session, không biết key của reducer hoặc cách Orders lưu dữ liệu.

```ts
// Biến thể tích hợp: giả định Auth đã công khai
// SessionEvents.signedOut ở một public entrypoint.
import { Injectable, inject } from '@angular/core';
import { Actions, createEffect, ofType } from '@ngrx/effects';
import { map } from 'rxjs';
import { SessionEvents } from '@app/session-events';

import { OrdersEvents } from './orders.actions';

@Injectable()
export class OrdersSessionEffects {
  private readonly actions$ = inject(Actions);

  readonly reset$ = createEffect(() => this.actions$.pipe(
    ofType(SessionEvents.signedOut),
    map(() => OrdersEvents.resetForSession()),
  ));
}
```

Nếu ứng dụng thật có event như vậy, `provideOrdersFeature()` có thể đăng ký thêm `OrdersSessionEffects` cùng `OrdersEffects`. Action reset đưa reducer về state ban đầu; `takeUntil` trong Effect tìm kiếm ở mục 10 cũng ngắt timer/HTTP đang chờ.

**Giới hạn của route lazy:** Nếu Orders không được load hoặc Effect không hoạt động tại thời điểm logout, một event `signedOut` có thể bị bỏ lỡ. Vì vậy khi feature kích hoạt cần kiểm tra **session/scope hiện hành** hoặc dùng session owner cấp app để invalidate state bền vững, không dựa duy nhất vào một notification thoáng qua. Event Auth ở snippet là **contract giả định**, không phải dependency bắt buộc của ví dụ tối giản ở mục 12.1.

## 13. Public entrypoint xuất có chọn lọc

File `index.ts`:

```ts
export { OrdersFacade } from './orders.facade';
export { provideOrdersFeature } from './orders.providers';
export { ORDERS_ROUTES } from './orders.routes';

export { DEFAULT_ORDERS_FILTER } from './orders.contract';

export type {
  OrderStatus,
  OrdersFilter,
  OrdersPhase,
  OrderSummary,
  OrdersListVm,
} from './orders.contract';
```

Không dùng:

```ts
// Anti-pattern: re-export mọi thứ.
export * from './internal/orders.actions';
export * from './internal/orders.feature';
export * from './internal/orders.selectors';
export * from './internal/orders.effects';
export * from './internal/orders.api';
```

Một file public index không làm `export` trong tệp nội bộ biến mất, nhưng nó là **điểm import được hỗ trợ chính thức**. Boundary phải được bảo vệ thêm bằng lint/module graph/package exports (mục 18).

### 13.1. Public selector: một lựa chọn có trade-off

NgRx có thể là integration API chính của cả ứng dụng. Khi một feature khác thật sự cần compose selector, có thể công khai `selectOrdersSummary` với **kiểu VM ổn định**, thay vì đưa `OrdersState` hoặc `EntityState<OrderRecord>` ra ngoài.

Đổi lại, consumer bị phụ thuộc NgRx selector API. Hãy ghi rõ trường hợp dùng, tính tương thích và kiểm thử khi selector public được thay đổi. Không export `ordersFeature.selectEntities` chỉ vì consumer muốn tự join dữ liệu.

### 13.2. Public domain events: khác technical actions

Một feature khác có thể cần biết sự kiện nghiệp vụ `orderPaymentConfirmed({orderId})`. Nếu đó là contract tích hợp, định nghĩa một **public domain event** với payload tối thiểu, semantics rõ và chủ sở hữu xác định. Nó khác `OrdersEvents.searchSucceeded({requestId,key,orders})` là kết quả HTTP nội bộ.

Nếu event cần audit, tồn tại qua reload hay phát giữa nhiều thiết bị, một action NgRx trong bộ nhớ **không đủ**; backend/domain event stream mới là cơ sở bền vững.

### 13.3. Barrel có thể tác động bundling

`index.ts` re-export nhiều thứ có thể ảnh hưởng dependency graph và lazy chunking, đặc biệt khi file có side effect tại top level. Dùng export tường minh, tránh import vòng từ internals sang public route/barrel; feature lớn có thể có entrypoint `contracts` và `routes` riêng nếu cần. Kiểm tra bundle thực tế thay vì giả định một barrel luôn giúp tree-shaking.

## 14. Consumer: chỉ đọc VM và gửi intent

Component dưới đây chỉ dùng **contract hành vi** của Orders. Vì `OrdersPageComponent` nằm **bên trong chính feature**, nó import trực tiếp facade/contract qua đường local để tránh vòng phụ thuộc với public barrel. **Consumer ở feature khác** chỉ được import từ `@app/orders`, như các public contract test ở mục 16.

```ts
import { Component, inject } from '@angular/core';
import { OrdersFacade } from './orders.facade';
import type { OrderStatus } from './orders.contract';

@Component({
  selector: 'app-orders-page',
  standalone: true,
  template: `
    <section aria-label="Danh sách đơn hàng">
      <h2>Đơn hàng</h2>

      <label for="orders-search">Tìm theo mã đơn</label>
      <input
        id="orders-search"
        [value]="orders.vm().filter.search"
        (input)="onSearch($event)"
      />

      <label for="orders-status">Trạng thái</label>
      <select
        id="orders-status"
        [value]="orders.vm().filter.status"
        (change)="onStatus($event)"
      >
        <option value="all">Tất cả</option>
        <option value="draft">Nháp</option>
        <option value="paid">Đã thanh toán</option>
        <option value="cancelled">Đã hủy</option>
      </select>

      <button type="button" (click)="orders.refresh()">
        Làm mới
      </button>

      @if (orders.vm(); as vm) {
        @if (vm.phase === 'loading') {
          <p>Đang tải đơn hàng...</p>
        }

        @if (vm.phase === 'error') {
          <p role="alert">{{ vm.errorMessage }}</p>
          @if (vm.canRetry) {
            <button type="button" (click)="orders.refresh()">
              Thử lại
            </button>
          }
        }

        @if (vm.hasStaleData) {
          <p>Đang hiển thị dữ liệu từ lần tải trước.</p>
        }

        <ul>
          @for (order of vm.items; track order.id) {
            <li>
              <button
                type="button"
                [attr.aria-pressed]="vm.selectedOrderId === order.id"
                (click)="orders.selectOrder(order.id)"
              >
                {{ order.label }} – {{ order.amountCents }} xu
              </button>
            </li>
          } @empty {
            @if (vm.phase === 'ready') {
              <li>Không có đơn hàng nào.</li>
            }
          }
        </ul>
      }
    </section>
  `,
})
export class OrdersPageComponent {
  readonly orders = inject(OrdersFacade);

  onSearch(event: Event): void {
    const search = (event.target as HTMLInputElement).value;

    this.orders.search({
      ...this.orders.vm().filter,
      search,
    });
  }

  onStatus(event: Event): void {
    const raw = (event.target as HTMLSelectElement).value;
    const status: OrderStatus | 'all' =
      raw === 'draft' || raw === 'paid' || raw === 'cancelled'
        ? raw
        : 'all';

    this.orders.search({
      ...this.orders.vm().filter,
      status,
    });
  }
}
```

**Lưu ý:** Ví dụ hiển thị giá bằng số `amountCents` để tránh làm phức tạp bài bằng cấu hình locale; ứng dụng thực phải format tiền tệ và đưa currency vào public contract khi có nhiều loại tiền. Alias `@app/orders` cần được trỏ tới đúng `index.ts` trong cấu hình TypeScript/build. Chính các file nội bộ của Orders không nhất thiết phải import qua alias public, và nên tránh làm vậy khi nó gây dependency vòng.

### 14.1. Những điều component không cần biết

Component không import Store, OrdersActions, `ordersFeature`, `OrderRecord`, HTTP service, request ID, query key hay `switchMap`. Đó là kết quả chính của public boundary.

Nếu nội bộ đổi `Record<id,OrderRecord>` thành `@ngrx/entity`, thêm cache hoặc thay Effects bằng query data source khác, chỉ cần giữ nguyên `OrdersFacade` và `OrdersListVm` là component vẫn có thể hoạt động. Nhưng nếu `refresh()` đột nhiên đổi semantics từ “buộc tải lại” thành “chỉ dùng cache”, đó vẫn là **thay đổi hành vi public** dù TypeScript compile bình thường.

### 14.2. API public không thay backend authorization

Dù consumer không thấy `OrderRecord.internalRiskScore` hoặc action nội bộ, mọi request backend vẫn phải kiểm tra quyền. Public typing và barrel bảo vệ kiến trúc/coupling, không phải một lớp bảo mật để che dữ liệu khỏi người dùng có thể quan sát traffic hoặc code chạy trong browser.

## 15. Test public contract và test implementation phải tách biệt

Không nên dùng **một kiểu test** cho mọi tầng. Một feature được đóng gói tốt thường có ba nhóm test:

| Nhóm | Có thể import internals? | Câu hỏi kiểm chứng |
| --- | --- | --- |
| **Reducer/selector unit test** nằm trong Orders | Có | Request cũ có bị bỏ, selector có map đúng, state bất biến không? |
| **Effect/HTTP test** nằm trong Orders | Có | Có đúng một GET, timer/hủy/lỗi hoạt động không? |
| **Public contract test** nhìn từ bên ngoài | Không | `OrdersFacade` trả VM đúng và command có hành vi đã cam kết không? |
| **Consumer UI test** | Không | Component chỉ gọi public command và render public VM đúng không? |

Bài học **không** yêu cầu mọi test đều che internals. Reducer unit test kiểm tra thuật toán cụ thể thì cần thấy reducer. Mục tiêu boundary là **consumer ngoài feature không phải phụ thuộc vào cách lưu state**, nhờ đó refactor nội bộ không tạo làn sóng sửa các test UI.

### 15.1. Unit test reducer: bỏ outcome cũ

Đoạn sau nằm trong test **nội bộ feature**, nơi được phép import `ordersReducer`, `OrdersEvents` và `ordersFilterKey`.

```ts
const A: OrdersFilter = { search: 'ban', status: 'all' };
const B: OrdersFilter = { search: 'chuot', status: 'all' };

it('bỏ response A khi B là request hiện hành', () => {
  let state = ordersReducer(
    initialOrdersState,
    OrdersEvents.searchRequested({
      filter: A,
      requestId: 1,
      origin: 'input',
    }),
  );

  state = ordersReducer(
    state,
    OrdersEvents.searchRequested({
      filter: B,
      requestId: 2,
      origin: 'input',
    }),
  );

  const stale = ordersReducer(
    state,
    OrdersEvents.searchSucceeded({
      requestId: 1,
      key: ordersFilterKey(A),
      orders: [{
        id: 'O-A',
        code: 'A-001',
        status: 'draft',
        totalCents: 1000,
      }],
    }),
  );

  expect(stale).toBe(state);
  expect(stale.filter.search).toBe('chuot');
  expect(stale.phase).toBe('loading');
});
```

Đây là cách tiêm **outcome lỗi thời** trực tiếp vào reducer. Đừng cố `flush` request HTTP A đã bị `switchMap` hủy; backend kiểm thử có thể từ chối phát response trên một `TestRequest.cancelled`.

### 15.2. Unit test selector: không lộ dữ liệu DTO nội bộ

```ts
it('selector chỉ trả trường thuộc public OrderSummary', () => {
  const filter: OrdersFilter = {
    search: 'ban',
    status: 'all',
  };

  const state: OrdersState = {
    ...initialOrdersState,
    filter,
    ids: ['O-1'],
    entities: {
      'O-1': {
        id: 'O-1',
        code: 'ORD-001',
        status: 'paid',
        totalCents: 250000,
        internalRiskScore: 99,
      },
    },
    dataKey: ordersFilterKey(filter),
    phase: 'ready',
  };

  const vm = selectOrdersVm.projector(state);

  expect(vm.items).toEqual([{
    id: 'O-1',
    label: 'ORD-001',
    amountCents: 250000,
    status: 'paid',
  }]);

  expect('internalRiskScore' in vm.items[0]).toBeFalse();
});
```

`selectOrdersVm.projector` kiểm tra projector thuần mà không dựng Store. Nếu sửa DTO thêm field nhạy cảm, test giúp phát hiện việc vô tình để field đó lọt vào `OrderSummary`. Tuy vậy, backend vẫn phải kiểm soát dữ liệu nào được trả theo quyền người dùng; ẩn field khỏi VM không thay thế authorization.

### 15.3. Unit test giữ dữ liệu cùng key khi refresh

```ts
it('refresh cùng query giữ snapshot cũ, lỗi vẫn phân biệt', () => {
  const filter: OrdersFilter = {
    search: 'ban',
    status: 'all',
  };
  const key = ordersFilterKey(filter);

  let state = ordersReducer(
    initialOrdersState,
    OrdersEvents.searchRequested({
      filter,
      requestId: 1,
      origin: 'input',
    }),
  );

  state = ordersReducer(
    state,
    OrdersEvents.searchSucceeded({
      requestId: 1,
      key,
      orders: [{
        id: 'O-1',
        code: 'ORD-001',
        status: 'paid',
        totalCents: 250000,
      }],
    }),
  );

  state = ordersReducer(
    state,
    OrdersEvents.searchRequested({
      filter,
      requestId: 2,
      origin: 'refresh',
    }),
  );

  const loadingVm = selectOrdersVm.projector(state);

  expect(loadingVm.phase).toBe('loading');
  expect(loadingVm.items.map(row => row.id)).toEqual(['O-1']);
  expect(loadingVm.hasStaleData).toBeTrue();

  const failed = ordersReducer(
    state,
    OrdersEvents.searchFailed({
      requestId: 2,
      key,
      message: 'Không tải được đơn hàng.',
    }),
  );

  const errorVm = selectOrdersVm.projector(failed);

  expect(errorVm.phase).toBe('error');
  expect(errorVm.items.map(row => row.id)).toEqual(['O-1']);
  expect(errorVm.hasStaleData).toBeTrue();
  expect(errorVm.canRetry).toBeTrue();
});
```

Hai biến `phase='error'` và `items=[O-1]` không mâu thuẫn: chúng có nghĩa **lần refresh gần nhất lỗi**, còn O-1 đến từ lần GET thành công trước đó **cùng key**. Component có trách nhiệm gắn nhãn dữ liệu stale, không gọi đó là dữ liệu đã cập nhật mới nhất.

## 16. Integration test public API với Store, Effects và HTTP

Kiểm thử theo contract được viết như một consumer bên ngoài: chỉ import `OrdersFacade`, public types và `provideOrdersFeature()`. Test có thể quan sát HTTP testing backend để đảm bảo hiệu ứng đúng, nhưng **không cần dispatch action nội bộ**.

### 16.1. Cấu hình TestBed

```ts
import {
  TestBed,
  fakeAsync,
  tick,
} from '@angular/core/testing';
import { provideHttpClient } from '@angular/common/http';
import {
  HttpTestingController,
  provideHttpClientTesting,
} from '@angular/common/http/testing';
import { provideEffects } from '@ngrx/effects';
import { provideStore } from '@ngrx/store';

import {
  OrdersFacade,
  provideOrdersFeature,
} from '@app/orders';

import type { OrdersFilter } from '@app/orders';

describe('Orders public API', () => {
  let facade: OrdersFacade;
  let http: HttpTestingController;

  beforeEach(() => {
    TestBed.configureTestingModule({
      providers: [
        provideHttpClient(),
        provideHttpClientTesting(),
        provideStore(),
        provideEffects(),
        provideOrdersFeature(),
      ],
    });

    facade = TestBed.inject(OrdersFacade);
    http = TestBed.inject(HttpTestingController);
  });

  afterEach(() => {
    http.verify();
  });

  function expectSearch(q: string) {
    return http.expectOne(req =>
      req.method === 'GET' &&
      req.url === '/api/orders' &&
      req.params.get('q') === q,
    );
  }

  // Các ca test ở 16.2–16.5 dùng khung này.
});
```

`provideHttpClient()` phải được đặt **trước** `provideHttpClientTesting()`. Để test debounce, `fakeAsync/tick` điều khiển `timer(250)` dùng scheduler trong môi trường zone test. Với zoneless hoặc scheduler được inject riêng, dùng cơ chế đồng bộ hóa phù hợp của TestBed hoặc RxJS TestScheduler.

### 16.2. Public search → loading → ready

```ts
it('public search tạo loading rồi ready', fakeAsync(() => {
  const filter: OrdersFilter = {
    search: 'ban',
    status: 'all',
  };

  facade.search(filter);

  expect(facade.vm().phase).toBe('loading');
  expect(facade.vm().filter).toEqual(filter);

  tick(249);
  http.expectNone(req => req.url === '/api/orders');

  tick(1);
  const request = expectSearch('ban');

  expect(request.request.params.get('status')).toBe('all');

  request.flush([{
    id: 'O-1',
    code: 'ORD-001',
    status: 'paid',
    totalCents: 250000,
    internalRiskScore: 99,
  }]);

  expect(facade.vm().phase).toBe('ready');
  expect(facade.vm().items).toEqual([{
    id: 'O-1',
    label: 'ORD-001',
    status: 'paid',
    amountCents: 250000,
  }]);
}));
```

Consumer chỉ biết `OrdersListVm`. Sau này có thể thay reducer/entity adapter/Effects nhưng public assertion vẫn có ý nghĩa.

### 16.3. Query mới hủy HTTP cũ

```ts
it('search B hủy request A và VM chỉ nhận B', fakeAsync(() => {
  facade.search({ search: 'ban', status: 'all' });
  tick(250);

  const requestA = expectSearch('ban');
  expect(requestA.cancelled).toBeFalse();

  facade.search({ search: 'chuot', status: 'all' });

  expect(requestA.cancelled).toBeTrue();

  tick(250);
  const requestB = expectSearch('chuot');

  requestB.flush([{
    id: 'O-B',
    code: 'ORD-B',
    status: 'draft',
    totalCents: 40000,
  }]);

  expect(facade.vm().filter.search).toBe('chuot');
  expect(facade.vm().phase).toBe('ready');
  expect(facade.vm().items.map(row => row.id))
    .toEqual(['O-B']);
}));
```

`requestA.cancelled` chỉ chứng minh **subscription HttpClient phía client** bị ngắt. Không chứng minh backend chưa nhận/không xử lý A. Nếu muốn kiểm tra reducer chống outcome A lỗi thời, dùng unit test ở mục 15.

### 16.4. Refresh không bị debounce và giữ stale data

```ts
it('refresh giữ list cũ dù HTTP mới thất bại', fakeAsync(() => {
  facade.search({ search: 'ban', status: 'all' });
  tick(250);

  expectSearch('ban').flush([{
    id: 'O-1',
    code: 'ORD-001',
    status: 'paid',
    totalCents: 250000,
  }]);

  facade.refresh();

  expect(facade.vm().phase).toBe('loading');
  expect(facade.vm().hasStaleData).toBeTrue();
  expect(facade.vm().items.map(row => row.id))
    .toEqual(['O-1']);

  // Origin refresh -> gate$ = of(0), không chờ 250ms.
  expectSearch('ban').flush('temporary failure', {
    status: 503,
    statusText: 'Service Unavailable',
  });

  expect(facade.vm().phase).toBe('error');
  expect(facade.vm().hasStaleData).toBeTrue();
  expect(facade.vm().canRetry).toBeTrue();
}));
```

### 16.5. Hai consumer của cùng public VM không tạo hai HTTP

```ts
it('thêm consumer VM không tạo request dư', fakeAsync(() => {
  const seenA: string[] = [];
  const seenB: string[] = [];

  const subA = facade.vm$.subscribe(vm =>
    seenA.push(vm.phase),
  );
  const subB = facade.vm$.subscribe(vm =>
    seenB.push(vm.phase),
  );

  facade.search({ search: 'ban', status: 'all' });
  tick(250);

  // expectOne thất bại nếu có hơn một HTTP phù hợp.
  expectSearch('ban').flush([]);

  expect(seenA).toContain('ready');
  expect(seenB).toContain('ready');
  expect(facade.vm().items).toEqual([]);

  subA.unsubscribe();
  subB.unsubscribe();
}));
```

Sở dĩ không nhân đôi HTTP là **Effects nhận một action search**, còn `Store.select` chỉ đọc state. Đây không phải bằng chứng `shareReplay` tự cache mọi HTTP từ mọi service; NgRx Store và RxJS HTTP cache là các cấu trúc khác nhau.

## 17. Test consumer bằng fake facade và không cần Store

Một component chỉ cần contract public thì test UI của nó nên có thể thay facade bằng fake. Nhờ vậy refactor reducer và Effects không buộc những test nút bấm phải dựng lại HTTP backend.

```ts
import { signal } from '@angular/core';
import { of } from 'rxjs';
import {
  DEFAULT_ORDERS_FILTER,
} from '@app/orders';
import type {
  OrdersFilter,
  OrdersListVm,
} from '@app/orders';

const initialVm: OrdersListVm = {
  filter: DEFAULT_ORDERS_FILTER,
  phase: 'ready',
  items: [{
    id: 'O-1',
    label: 'ORD-001',
    status: 'paid',
    amountCents: 250000,
  }],
  selectedOrderId: null,
  errorMessage: null,
  hasStaleData: false,
  canRetry: false,
};

class FakeOrdersFacade {
  private readonly state = signal<OrdersListVm>(initialVm);

  readonly vm = this.state.asReadonly();
  readonly vm$ = of(initialVm);

  readonly searches: OrdersFilter[] = [];
  readonly selections: Array<string | null> = [];
  refreshCount = 0;

  search(filter: OrdersFilter): void {
    this.searches.push(filter);
  }

  refresh(): void {
    this.refreshCount++;
  }

  selectOrder(id: string | null): void {
    this.selections.push(id);
  }
}
```

Đây là fake tối giản: `vm$` được tạo bằng `of(initialVm)`, đủ cho test chỉ kiểm tra rendering/click, **không** phản ánh liên tục mọi thay đổi `state`. Nếu consumer thực sự cần dòng VM thay đổi liên tục, fake có thể cung cấp `toObservable(this.vm)` trong injection context hoặc `Subject` riêng, và cần có test cho emission.

Test nút chọn:

```ts
import { TestBed } from '@angular/core/testing';
import { OrdersFacade } from '@app/orders';

it('consumer chỉ gọi public selectOrder()', () => {
  const fake = new FakeOrdersFacade();

  TestBed.configureTestingModule({
    imports: [OrdersPageComponent],
    providers: [
      { provide: OrdersFacade, useValue: fake },
    ],
  });

  const fixture = TestBed.createComponent(OrdersPageComponent);
  fixture.detectChanges();

  const button = fixture.nativeElement.querySelector(
    'li button',
  ) as HTMLButtonElement;

  button.click();

  expect(fake.selections).toEqual(['O-1']);
  fixture.destroy();
});
```

**Lưu ý scope:** Ví dụ `OrdersPageComponent` không tự khai báo `providers:[OrdersFacade]`; facade được cung cấp bởi route/test. Nếu component có local provider cùng token, provider đó có thể che provider test, khi đó cần `TestBed.overrideComponent(...)` phù hợp.

Test ở tầng consumer chỉ cần public facade methods/VM. **Không** import `ordersReducer` hoặc `OrdersEvents` để giả lập kết quả một cú click.

## 18. Bảo vệ boundary bằng công cụ, không chỉ bằng quy ước

Một `index.ts` đẹp không đủ nếu consumer vẫn viết đường dẫn `../../features/orders/internal/orders.actions`. Trong JavaScript/TypeScript, `export` ở từng tệp được dùng để các mô-đun nội bộ phối hợp; công cụ build mặc định không chắc đã chặn deep imports.

### 18.1. Một import path chính thức cho consumer ngoài feature

Ví dụ cấu hình TypeScript path alias:

```json
{
  "compilerOptions": {
    "paths": {
      "@app/orders": ["src/app/features/orders/index.ts"]
    }
  }
}
```

Đây là đoạn minh họa cấu hình, **không phải một file cần tạo trong nhiệm vụ soạn bài**. Với mono-repo/thư viện, package exports hoặc project references có thể phù hợp hơn path alias trỏ trực tiếp source.

Consumer ngoài feature viết:

```ts
import { OrdersFacade } from '@app/orders';
import type { OrdersListVm } from '@app/orders';
```

Không viết:

```ts
// Deep imports ngoài feature: coupling vào internal path.
import { ordersFeature } from
  '../features/orders/internal/orders.feature';

import { OrdersEvents } from
  '../features/orders/internal/orders.actions';
```

**Quy tắc khác cho code trong chính Orders:** file `orders.facade.ts` và `orders-page.component.ts` ở **bên trong feature** có thể import `./orders.facade` hoặc `./internal/orders.actions` theo quyền nội bộ. Không nên bắt chúng import ngược `@app/orders` nếu alias trỏ `index.ts` đang re-export route, tránh vòng phụ thuộc/bundling không cần thiết.

### 18.2. Dùng lint và dependency graph

Những công cụ/ràng buộc thường dùng:

- ESLint `no-restricted-imports` đối với các đường `@app/orders/internal/*` và các path tương đối xuyên feature.
- Ràng buộc module boundaries theo tag/owner trong mono-repo, ví dụ quy tắc dependency của Nx nếu dự án dùng Nx.
- `package.json exports` của thư viện để giới hạn entrypoint cho consumer ngoài package.
- Code review và CI kiểm tra import graph, circular dependencies và API surface.

Minh họa một phần quy tắc ESLint (chưa phải toàn bộ cấu hình):

```json
{
  "no-restricted-imports": [
    "error",
    {
      "patterns": [
        {
          "group": ["@app/orders/internal/*"],
          "message": "Dùng public API @app/orders."
        }
      ]
    }
  ]
}
```

Chỉ pattern trên **chưa bắt được** `../../../orders/internal/...`. Muốn boundary đáng tin, phải định nghĩa quy tắc áp cho nhóm consumer ngoài feature, cấm import tương đối vượt boundary hoặc dùng tooling phân tích graph. Nội bộ feature vẫn được phép import private modules.

### 18.3. Kiểm tra circular dependency

Một vòng dễ mắc:

```text
orders/index.ts
  -> orders.routes.ts
     -> orders-page.component.ts
        -> orders/index.ts
```

Nếu page ở **trong feature**, nên import trực tiếp `./orders.facade` và type từ `./orders.contract`. Consumer **ở ngoài feature** mới import `@app/orders`. Dù lazy `loadComponent` có thể tách chunk và không chạy đồng bộ tất cả imports, không nên cố tình xây một vòng dependency như vậy.

### 18.4. Public API có versioning hành vi

| Thay đổi | Đánh giá |
| --- | --- |
| Đổi `Record` sang `@ngrx/entity` nhưng giữ VM và commands | Thường là refactor internal |
| Đổi tên `ordersFeature.name` nhưng provider/selector được cập nhật | Có thể internal |
| Xóa `OrdersListVm.selectedOrderId` | Breaking với consumer đang sử dụng |
| Đổi `refresh()` từ force HTTP sang cache-hit-only | Behavioral breaking dù chữ ký không đổi |
| Đổi `search` từ latest-only sang xử lý mọi request | Thay đổi concurrency contract |
| Chuyển `OrdersFacade` từ root provider sang route-only | Có thể gây lỗi DI cho consumer ngoài route |
| Thay `errorMessage` bằng `errorCode` | Cần migration public type/template |
| Thêm selector công khai mới với type ổn định | Mở rộng API có chủ đích |

Public contract phải ghi cả semantics: **khi gọi method thì có tác vụ nào, loading/error thế nào, có giữ stale rows không, sự kiện cũ có bị loại không**. Chỉ nhìn TypeScript signature không đủ bảo vệ consumer khi thay implementation.

## 19. Chống facade “khổng lồ” và rò ownership

Facade không nên thành nơi chứa mọi HTTP, validation, business rules, persistence và UI event. Mỗi tầng có trách nhiệm:

- **Reducer:** state transition thuần, bất biến, không IO.
- **Selector:** derived state/view model thuần.
- **Effect:** orchestration giữa action và HTTP/side effects.
- **API adapter:** transport/DTO/schema ở boundary mạng.
- **Facade:** public read model và commands, không rò Store internals.
- **Component:** tương tác, accessibility, rendering; không giữ bản copy entity Store nếu không cần.

### 19.1. Dấu hiệu API bị lạm dụng

| Dấu hiệu | Hệ quả | Cách sửa |
| --- | --- | --- |
| Một facade method cho mọi action kỹ thuật | Không giảm coupling | Thiết kế intent theo use case |
| Public `getEntities()`, `getActiveRequestId()`, `getCacheMap()` | Lộ state shape | Công khai VM/summary theo nhu cầu |
| Facade vừa subscribe HTTP vừa có Effect gọi cùng API | Request trùng, state khó hiểu | Một owner cho side effect |
| Facade giữ `BehaviorSubject` copy Store cho dữ liệu giống hệt | Hai nguồn sự thật | Dùng Store selector trực tiếp |
| Internal imports ngược page/consumer | Dependency vòng | Đảo phụ thuộc qua contract hoặc callback |
| Root Store giữ dữ liệu phiên cũ sau logout | Rò dữ liệu hoặc stale UI | Reset theo session/scope, kiểm tra quyền |
| Facade expose `Subject.next` hoặc `WritableSignal.set` | Consumer phá invariant | Chỉ cung cấp read-only state và commands |

### 19.2. Khi nào tách nhiều facade?

Feature lớn có thể có:

```text
OrdersListFacade
  vm()
  search(filter)
  refresh()

OrderDetailFacade
  selected()
  open(id)

OrderPaymentFacade
  paymentState()
  confirmPayment(intent)
```

Nên tách khi consumer, vòng đời hoặc chính sách nghiệp vụ khác nhau, không chỉ vì class đã dài. Tránh tạo một `OrdersFacade` 80 getters cho mọi field Store hoặc một `GlobalFacade` cho cả ứng dụng.

### 19.3. Khi nào không cần facade?

Một component chỉ được sử dụng **bên trong chính feature** có thể dùng selector/action nội bộ trực tiếp. Boundary chủ yếu ngăn **feature khác** phụ thuộc vào implementation Orders. Nếu team cam kết một số public NgRx selectors/actions ổn định thay vì facade, đó cũng có thể là thiết kế tốt; cần quản lý contract và test tương ứng.

## 20. Bài thực hành: refactor Orders mà consumer không đổi

Một ứng dụng có trang danh sách Orders, header thống kê và dialog chọn một đơn. Hiện tại cả ba deep import `OrdersState`, `OrdersEvents` và `ordersFeature.selectEntities`. Đội muốn chuyển từ `Record<id,OrderRecord>` sang `@ngrx/entity` và thêm cache/query orchestration, nhưng không muốn sửa mọi màn hình.

**Hợp đồng sản phẩm giả định:**

- Consumer dùng public `OrdersFacade` và `OrdersListVm`.
- Search input debounce **250 ms**, với latest-query-wins.
- Khi query B thay A, HTTP A đang chạy được unsubscribe phía client.
- Refresh cùng key vẫn gọi HTTP mới, giữ dữ liệu cũ có gắn nhãn stale.
- HTTP lỗi không bị biến thành danh sách rỗng thành công.
- Nhiều subscriber đọc `vm$` không tự tạo GET riêng.
- Khi đổi phiên người dùng, dữ liệu cũ bị ẩn/xóa và outcome cũ không được nhận.
- Backend kiểm tra quyền với mỗi request, độc lập với cấu trúc public API của frontend.

### 20.1. Timeline dùng đồng hồ ảo

| Mốc | Hành động | HTTP và VM kỳ vọng |
| --- | --- | --- |
| `t=0ms` | `search({search:'ban',status:'all'})` | `loading`, timer 250 ms |
| `t=249ms` | Quan sát request | Chưa có GET |
| `t=250ms` | Timer A kết thúc | GET A (`q=ban`) bắt đầu |
| `t=280ms` | `search({search:'chuot',status:'all'})` | A cancelled phía client; VM loading query B |
| `t=529ms` | Quan sát request | Chưa có GET B |
| `t=530ms` | Timer B kết thúc | GET B (`q=chuot`) bắt đầu |
| `t=600ms` | B trả `[O02]` | VM ready, public summary O02 |
| `t=620ms` | `refresh()` | GET B2 ngay; VM loading, O02 vẫn hiện với stale flag |
| `t=650ms` | B2 trả HTTP 503 | VM error, O02 vẫn là snapshot cũ, có nút retry |
| `t=700ms` | Hai view subscribe `vm$` | Không thêm GET chỉ vì có subscriber |
| `t=800ms` | Session owner reset feature | Không hiển thị dữ liệu phiên trước |

Các mốc logic là thời gian mô phỏng **trong một kịch bản**, không phải lịch chạy nền. `t=280ms` hủy A khi action B đến Effect; `t=530ms` đủ 250 ms kể từ B. Nếu backend đã nhận A trước khi hủy, nó có thể vẫn xử lý; client cancellation không đồng nghĩa server rollback.

### 20.2. Nhiệm vụ

1. Vẽ dependency graph hiện tại, xác định mỗi consumer đang deep import file nào và vì sao điều đó gây coupling.
2. Thiết kế public `OrdersFilter`, `OrderSummary` và `OrdersListVm`; loại các field như `requestId` và `internalRiskScore` khỏi contract.
3. Tạo facade `search/refresh/selectOrder` với `vm` hoặc `vm$` chỉ đọc; không expose generic `dispatch`.
4. Đặt actions/reducer/selectors/Effects/API adapter trong nội bộ feature.
5. Dùng `createFeature`, `createReducer`, `createSelector` để tổ chức NgRx Store; reducer guard cả `requestId` lẫn `key`.
6. Dùng `switchMap` để unsubscribe HTTP cũ khi search mới tới; kiểm thử debounce 249/250 ms.
7. Tạo `provideOrdersFeature()` và route entrypoint, không bắt app import `ordersReducer`/`OrdersEffects`.
8. Viết public `index.ts` chỉ re-export những phần consumer được phép dùng.
9. Viết test reducer: tiêm `searchSucceeded(A)` sau `searchRequested(B)`, xác nhận state không đổi.
10. Viết test selector: `OrderRecord.internalRiskScore` không xuất hiện trong `OrderSummary`.
11. Viết test HTTP: A bị hủy, B thành công; một lỗi refresh giữ stale data đúng key.
12. Viết consumer test với fake facade, không cần import action/reducer.
13. Thêm chính sách lint/module graph chặn deep imports từ feature khác.
14. Lập kế hoạch chuyển implementation sang `@ngrx/entity` mà vẫn giữ public types và facade, kiểm tra test nào cần đổi và test nào phải giữ nguyên.
15. Nêu cách xử lý session reset khi route lazy-loaded và vì sao đó không phải authorization backend.

### 20.3. Gợi ý tự đối chiếu

- `t=249ms` chưa GET; `t=250ms` có đúng một GET A.
- `t=280ms`, A bị unsubscribe. Không cố `flush` một `TestRequest` đã cancelled để mô phỏng response chậm; thay bằng unit test reducer nhận outcome stale.
- `t=530ms` mới tạo GET B; `t=600ms`, B thành công và VM chứa O02.
- `t=620ms` refresh không qua debounce 250 ms vì origin `refresh`; cùng key giữ O02 làm stale.
- `t=650ms` status `error` không xóa O02 hoặc coi nó là dữ liệu mới.
- Hai consumer của `Store.select` không tự tạo HTTP; Effect xử lý action, không xử lý số subscriber.
- Việc đổi `Record` sang `EntityAdapter` chỉ nên thay reducer/selectors nội bộ, không sửa `OrdersFacade.search/refresh` và public `OrderSummary`.
- Nếu consumer còn tự tạo `requestId` và dispatch action kỹ thuật, public boundary vẫn bị thủng.
- Session reset phải thuộc owner có thẩm quyền. Không xem việc không export action reset như một cơ chế kiểm soát quyền.

## 21. Checklist review public API của NgRx feature

- [ ] Biết chính xác ai là consumer ngoài feature và use case họ cần.
- [ ] Có public entrypoint và quy tắc import; không `export *` toàn bộ thư mục nội bộ.
- [ ] Public types diễn tả view/domain, không lộ `OrdersState`, HTTP DTO hoặc entity adapter.
- [ ] Consumer không phải biết Store feature key, request ID hay cache key.
- [ ] Public read API chỉ đọc, không để ngoài feature mutate state.
- [ ] Public write API theo intent, không cho dispatch action tùy ý.
- [ ] Có một source of truth của dữ liệu, facade không sao chép Store sang writable Subject/Signal.
- [ ] Reducer thuần, bất biến và guard outcome lỗi thời theo request ID/key.
- [ ] Selectors thuần, mapping thành view model và không gọi HTTP.
- [ ] Effects quản lý HTTP, cancellation, error trong đúng scope.
- [ ] Search và refresh có semantics rõ dù filter giống nhau.
- [ ] Error state khác kết quả rỗng hợp lệ; stale data có nhãn.
- [ ] Feature provider/route che cách đăng ký NgRx internals.
- [ ] Scope DI rõ ràng; component-scoped facade không có nghĩa Store slice riêng.
- [ ] Chính sách session/tenant reset và cancellation có owner, test đầy đủ.
- [ ] Public selectors/actions nếu có đều là exports có chủ đích và có contract.
- [ ] Consumer bên ngoài không deep import tệp internal qua alias hoặc relative path.
- [ ] Có ESLint/package/module boundaries được kiểm tra trong CI, không chỉ ghi quy ước.
- [ ] Public contract test bền vững khi đổi reducer/selector hoặc adapter.
- [ ] Reducer/Effects test riêng cho loading, race, error, teardown và immutability.
- [ ] Consumer test có thể mock facade khi chỉ cần kiểm tra UI.
- [ ] Đổi public type, provider scope, hành vi search/refresh được review như thay đổi API.
- [ ] Boundary TypeScript không thay backend validation/authorization.

**Ghi nhớ:** Public API của feature NgRx không chỉ là `index.ts`; đó là **cam kết hành vi** giữa những màn hình sử dụng feature và phần implementation có thể thay đổi. Hãy công khai **view model chỉ đọc và command có ý nghĩa nghiệp vụ**, giữ actions kỹ thuật, reducer, selectors chi tiết, HTTP, cache và request IDs ở nội bộ. Dùng `Store.selectSignal`/`Store.select` để Angular tiêu thụ dữ liệu phản ứng, quản lý phạm vi providers và session, kiểm thử contract độc lập với implementation và dùng công cụ để chặn deep imports. Khi ranh giới đúng, một thay đổi lớn bên trong NgRx Store sẽ không buộc sửa đồng loạt những consumer chỉ cần danh sách đơn hàng.

