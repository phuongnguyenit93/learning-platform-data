# Công khai selector qua ranh giới feature thay vì lộ cấu trúc state

Một ứng dụng Angular dùng NgRx Store có ba màn hình cùng đọc đơn hàng: danh sách, trang chi tiết và ô tổng quan trên dashboard. Ban đầu, reducer lưu một mảng `orders.items`. Các component truy cập trực tiếp:

~~~typescript
// PHẢN VÍ DỤ: consumer biết cấu trúc lưu trữ của feature.
readonly orders$ = this.store.select(
  (root: AppState) => root.orders.items
);
~~~

Sau này, team tối ưu feature bằng NgRx Entity Adapter: thay mảng bằng `ids` và `entities`, thêm `status`, `workspaceId` và `activeRequestId`. Nếu nhiều component đã dùng `root.orders.items`, mỗi lần thay state nội bộ lại trở thành một thay đổi xuyên cả ứng dụng. Một component còn có thể lấy cả `entities` hoặc dữ liệu không phù hợp để hiển thị, rồi tự diễn giải `status` khác với component còn lại.

Bài toán không nằm ở cú pháp `createSelector` đơn thuần. Nó là thiết kế **ranh giới feature**: feature tự sở hữu cấu trúc state và các chuyển đổi, còn bên ngoài chỉ phụ thuộc **selector công khai có ý nghĩa nghiệp vụ** như `selectOrdersListVm`, `selectSelectedOrderSummary` hoặc `selectOrderCount`.

Bài học thuộc chương **Selector** của mô-đun **ANGULAR_REACTIVE_PROGRAMMING**, nơi chúng ta tổ chức trạng thái và luồng sự kiện Angular với **Signals, RxJS và NgRx**, phối hợp dữ liệu đồng bộ/bất đồng bộ, quản lý subscription, hủy yêu cầu cũ và kiểm thử chuyển đổi trạng thái. Chủ đề trực tiếp là **“Công khai selector qua ranh giới feature thay vì lộ cấu trúc state”**.

**Mục tiêu học tập**

- Nhận diện khi một component đang phụ thuộc vào **hình dạng lưu trữ bên trong Store** thay vì read model cần dùng.
- Thiết kế feature public API xuất selector và kiểu dữ liệu được chủ đích công khai, nhưng không xuất reducer internals, adapter, feature key hoặc root-state shape cho consumer.
- Dùng `createFeature`, `createSelector` và `@ngrx/entity` để giữ normalized state riêng, tạo read model nhất quán.
- Dùng cùng selector qua `store.select(...)` Observable hoặc `store.selectSignal(...)` Signal trên phiên bản NgRx hỗ trợ.
- Phân biệt selector với command/action, local UI state, facade và hiệu lực của HTTP response.
- Thay đổi cấu trúc state nội bộ mà giữ hợp đồng đọc ổn định; hiểu giới hạn của memoization và TypeScript `readonly`.
- Viết unit/integration test tại ranh giới feature, kiểm tra stale response, empty/loading/error và quy tắc không rò dữ liệu theo workspace.
- Tránh barrel export quá rộng, vòng import giữa các feature, selector trộn side effect và “god selector” đọc toàn bộ root.

## 1. Vì sao selector cần là một ranh giới kiến trúc?

NgRx Store là một nơi tập trung state client, nhưng **không có nghĩa mọi module đều cần biết từng field bên trong đó**. Giả sử feature đơn hàng hiện lưu:

~~~text
root state
└── orders                   (feature key)
    ├── ids                  (Entity Adapter)
    ├── entities             (Entity Adapter)
    ├── selectedOrderId
    ├── status
    ├── error
    ├── workspaceId
    └── activeRequestId
~~~

Màn hình danh sách chỉ cần:

~~~text
{ status, rows, totalCount, isEmpty, error }
~~~

Còn dashboard chỉ cần:

~~~text
{ activeOrderCount, totalConfirmedVnd }
~~~

Nếu consumer biết `entities` và tự `Object.values(...)`, nó đang gắn vào một quyết định lưu trữ của feature. Khi normalized state đổi shape, team phải sửa UI ở nhiều nơi, và logic chuyển từ entity sang view row có thể bị lặp.

**Ranh giới đúng:** feature công bố *kết quả được phép đọc*, không buộc consumer hiểu *state được cất thế nào*.

~~~mermaid
flowchart LR
    subgraph Feature["Bên trong feature Orders"]
      ACT["Actions + reducers"]
      ST["State / Entity adapter"]
      PR["Private selectors"]
      PUB["Public selectors / Read models"]
      ACT --> ST
      ST --> PR
      PR --> PUB
    end
    subgraph Consumers["Consumer bên ngoài"]
      A["OrderListComponent"]
      B["DashboardComponent"]
      C["OrderDetailsComponent"]
    end
    PUB --> A
    PUB --> B
    PUB --> C
~~~

Các component có thể đọc trực tiếp một selector công khai trong Store, nhưng **không import** `ordersFeature.selectEntities`, `ordersAdapter` hay `AppState.orders` từ các file nội bộ.

### Hai quyền khác nhau

- **Quyền đọc:** feature cho phép consumer đọc read model có ý nghĩa, qua selector ổn định.
- **Quyền ghi:** consumer phát intent/command; reducer nhận action và cập nhật state. Việc có một public selector **không cấp quyền gọi `set`** lên Store hoặc sửa object trả về tại chỗ.

Selector là một **hợp đồng đọc trong client**, không phải cơ chế bảo mật. Backend vẫn phải xác thực và phân quyền dữ liệu thực tế, nhất là nếu raw state chứa trường nhạy cảm.

## 2. Ví dụ phản diện: consumer truy cập thẳng root và tự dựng ViewModel

Một component tự lấy dữ liệu qua root path:

~~~typescript
import { Store } from '@ngrx/store';
import { inject } from '@angular/core';

interface AppState {
  orders: {
    items: Array<{
      id: string;
      orderCode: string;
      amountVnd: number;
    }>;
    pending: boolean;
  };
}

const store = inject(Store<AppState>);

const orders$ = store.select((state) => state.orders.items);
const pending$ = store.select((state) => state.orders.pending);
~~~

Vấn đề không nằm ở `Store<AppState>` tự nó, mà là **đặt cấu trúc private làm dependency của một component nằm ngoài feature**:

1. Feature key `orders` bị hard-code ở mọi consumer.
2. Mảng `items` trở thành một hợp đồng không được đặt tên, dù team có thể cần đổi sang entity dictionary.
3. Consumer tự diễn dịch `pending`, dễ khác với trang khác khi có lỗi hoặc trạng thái retry.
4. Consumer có thể dựng view model bằng `map` riêng, sao chép logic sắp xếp/nhãn trạng thái.
5. Refactor state làm phát sinh nhiều lỗi compile hoặc, nguy hiểm hơn, hiển thị sai mà vẫn compile nếu có `any`.

Một hình thức khác cũng không tốt:

~~~typescript
// PHẢN VÍ DỤ: component xuyên qua feature boundary.
import { ordersFeature } from '../orders/internal/orders.reducer';

readonly entities = this.store.selectSignal(
  ordersFeature.selectEntities
);
~~~

`createFeature` tạo selector trường rất hữu ích **bên trong feature**. Nhưng export cả `ordersFeature` và cho mọi consumer phụ thuộc `selectEntities` sẽ làm normalized storage trở thành public API ngoài ý muốn.

**Sửa hướng phụ thuộc:** consumer chỉ import từ `orders/public-api` và gọi `selectOrderListVm`, không biết reducer dùng array, EntityAdapter hay một cache khác.

## 3. Vẽ ranh giới thư mục: public API và internal implementation

Một cấu trúc đề xuất, chỉ để minh họa vai trò các file (không phải quy ước thư mục Angular bắt buộc):

~~~text
features/
  orders/
    public-api.ts                 # Đường export cho consumer khác feature
    models/
      order-read.model.ts         # Kiểu đọc public, không lộ EntityState
    state/
      orders.actions.ts           # Ý định/sự kiện, chỉ export có chọn lọc
      orders.reducer.ts           # Internal createFeature + normalized state
      orders.adapter.ts           # Internal Entity Adapter
      orders.selectors.ts         # Selectors tạo từ state internal
      orders.effects.ts           # HTTP / side effects
      orders.providers.ts         # Đăng ký feature đúng scope
    ui/
      order-list.component.ts     # Consumer thuộc feature
      order-details.component.ts
  dashboard/
    dashboard.component.ts        # Chỉ import orders/public-api
~~~

Trong nội bộ feature, reducer cần import adapter, selector cần import `ordersFeature`. Đó là **quan hệ nội bộ hợp lệ**. Ranh giới chỉ cấm *consumer bên ngoài* phụ thuộc những chi tiết ấy.

| Công khai có chủ đích | Giữ private với consumer |
|---|---|
| `selectOrderListVm` | `ordersFeature.selectOrdersState` |
| `selectSelectedOrderSummary` | `ordersFeature.selectEntities` |
| `selectOpenOrderCount` | `ordersAdapter.getSelectors(...)` |
| `OrderRow`, `OrderListVm` kiểu read model | `OrdersState extends EntityState<OrderRecord>` |
| Command API / action intent được phép dispatch | Action success nội bộ của HTTP nếu không cần xuất |
| `provideOrdersFeature()` nếu app host cần cấu hình | Helper reducer/adapter, feature key string |

**“Private” ở đây là ranh giới module và kiến trúc**, không phải bí mật được bảo mật bằng JavaScript. TypeScript export và barrel cấu hình cách sử dụng chính thức; code chạy trong cùng ứng dụng có thể vẫn truy cập qua đường khác nếu không có quy tắc lint/module boundary. Nên bảo vệ ranh giới bằng kiểm thử kiến trúc, code review và quy ước import.

### Dễ nhận diện một public API quá rộng

~~~typescript
// public-api.ts — PHẢN VÍ DỤ:
export * from './state/orders.reducer';
export * from './state/orders.adapter';
export * from './state/orders.selectors';
export * from './state/orders.effects';
~~~

Barrel này tiện gõ import nhưng **biến mọi symbol export thành một API có thể được consumer dùng trực tiếp**. Một lựa chọn an toàn hơn là **explicit named exports**, chỉ công bố những selector/type/command được review là ổn định.

## 4. Bài toán mẫu: feature Orders thuộc workspace hiện hành

Giả sử ứng dụng quản lý đơn hàng nội bộ. Backend trả một bản ghi có thông tin nghiệp vụ và một số field chỉ cần trong feature:

~~~typescript
// state/order-record.ts — internal
export interface OrderRecord {
  readonly id: string;
  readonly orderCode: string;
  readonly customerEmail: string; // Internal: không đưa vào list public
  readonly amountVnd: number;
  readonly status: 'draft' | 'approved' | 'shipped';
  readonly createdAtIso: string;
  readonly version: number;
}
~~~

**API giả định:** `GET /api/workspaces/:workspaceId/orders` trả danh sách `OrderRecord[]` đã được server kiểm tra quyền. Dữ liệu chỉ thuộc workspace hiện hành; khi đổi workspace, feature phải xóa hoặc cô lập snapshot cũ.

Consumer danh sách chỉ cần một read model:

~~~typescript
// models/order-read.model.ts — public
export type OrderRowStatus =
  | 'draft'
  | 'approved'
  | 'shipped';

export interface OrderRow {
  readonly id: string;
  readonly title: string;        // Nhãn hiển thị mã đơn
  readonly amountVnd: number;
  readonly status: OrderRowStatus;
}

export type OrdersLoadStatus =
  | 'idle'
  | 'loading'
  | 'ready'
  | 'error';

export interface OrderListVm {
  readonly workspaceId: string | null;
  readonly status: OrdersLoadStatus;
  readonly rows: readonly OrderRow[];
  readonly totalCount: number;
  readonly errorMessage: string | null;
  readonly isEmpty: boolean;
  readonly isLoading: boolean;
  readonly canRetry: boolean;
}
~~~

**Điểm cần lưu ý:**

- `OrderRow` không mang `customerEmail` và `version` vì màn hình danh sách không cần. Tránh rò trường từ entity nội bộ qua `{...entity}`.
- `OrderListVm` có semantics đủ rõ để component không cần hiểu `ids/entities`.
- `rows` chỉ đọc ở tầng TypeScript; vẫn cần cập nhật bất biến trong reducer, không sửa object trả về tại chỗ.
- `status='ready'` + `rows=[]` mới biểu thị “server xác nhận danh sách rỗng”, không phải `loading` hoặc `error`.
- `workspaceId` giúp consumer kiểm tra phạm vi dữ liệu hiện hành. Selector không thay thế authorization của backend.

### Việc giữ type ổn định là một hợp đồng có nghĩa

Một ngày feature có thể thay `OrderRecord` bằng entity khác hoặc dùng normalized state; miễn vẫn đáp ứng `OrderListVm`, dashboard và list component không phải sửa import hoặc logic đọc. Nếu nghiệp vụ đổi ý nghĩa “Đơn mở” hoặc dữ liệu phải được permission-filter, cần **cập nhật hợp đồng read model** có chủ đích, không lặng lẽ thay semantics.

## 5. Actions và reducer nội bộ: state có thể thay đổi mà consumer không biết

Ví dụ dùng NgRx `createActionGroup`, `createFeature` và Entity Adapter. Để code dễ theo dõi, các phần tương ứng với các file minh họa trong mục 3.

### 5.1. Actions nội bộ của feature

~~~typescript
// state/orders.actions.ts
import { createActionGroup, props } from '@ngrx/store';
import { OrderRecord } from './order-record';

export const OrdersActions = createActionGroup({
  source: 'Orders',
  events: {
    'Workspace Changed': props<{
      workspaceId: string | null;
    }>(),
    'Load Requested': props<{
      workspaceId: string;
      requestId: string;
    }>(),
    'Load Succeeded': props<{
      workspaceId: string;
      requestId: string;
      orders: readonly OrderRecord[];
    }>(),
    'Load Failed': props<{
      workspaceId: string;
      requestId: string;
      message: string;
    }>(),
    'Order Selected': props<{
      orderId: string | null;
    }>(),
  },
});
~~~

Action success là **sự kiện do Effect sau khi API xác nhận**; component bên ngoài feature không nên tự phát `Load Succeeded` để “đổ” dữ liệu vào Store. Trong bài, chúng ta công bố public selectors cho đọc; command/facade cho ghi sẽ được bàn riêng.

### 5.2. Adapter và entity state riêng bên trong

~~~typescript
// state/orders.adapter.ts
import {
  createEntityAdapter,
  EntityState,
} from '@ngrx/entity';
import { OrderRecord } from './order-record';

export interface OrdersState extends EntityState<OrderRecord> {
  readonly workspaceId: string | null;
  readonly selectedOrderId: string | null;
  readonly status: 'idle' | 'loading' | 'ready' | 'error';
  readonly activeRequestId: string | null;
  readonly error: string | null;
}

export const ordersAdapter = createEntityAdapter<OrderRecord>({
  selectId: (order) => order.id,
  sortComparer: false,
});

export const initialOrdersState: OrdersState =
  ordersAdapter.getInitialState({
    workspaceId: null,
    selectedOrderId: null,
    status: 'idle' as const,
    activeRequestId: null,
    error: null,
  });
~~~

`createEntityAdapter` duy trì hai cấu trúc `ids` và `entities` để hỗ trợ tra cứu/đổi entity. Đó là **quyết định triển khai**, không phải dữ liệu mà component dashboard cần biết.

### 5.3. Reducer bảo vệ identity và trạng thái

~~~typescript
// state/orders.reducer.ts
import {
  createFeature,
  createReducer,
  on,
} from '@ngrx/store';
import {
  initialOrdersState,
  ordersAdapter,
} from './orders.adapter';
import { OrdersActions } from './orders.actions';

export const ordersFeature = createFeature({
  name: 'orders',
  reducer: createReducer(
    initialOrdersState,

    on(OrdersActions.workspaceChanged, (_state, { workspaceId }) =>
      ordersAdapter.removeAll({
        ...initialOrdersState,
        workspaceId,
      })
    ),

    on(OrdersActions.loadRequested, (state, { workspaceId, requestId }) => {
      if (state.workspaceId !== workspaceId) {
        return state;
      }

      // Chính sách demo: clear dữ liệu cũ khi bắt đầu GET mới.
      return ordersAdapter.removeAll({
        ...state,
        activeRequestId: requestId,
        status: 'loading' as const,
        selectedOrderId: null,
        error: null,
      });
    }),

    on(OrdersActions.loadSucceeded,
      (state, { workspaceId, requestId, orders }) => {
        if (
          state.status !== 'loading'
          || state.workspaceId !== workspaceId
          || state.activeRequestId !== requestId
        ) {
          return state; // Response cũ không được commit.
        }

        return ordersAdapter.setAll(orders, {
          ...state,
          activeRequestId: null,
          status: 'ready' as const,
          error: null,
        });
      }
    ),

    on(OrdersActions.loadFailed,
      (state, { workspaceId, requestId, message }) => {
        if (
          state.status !== 'loading'
          || state.workspaceId !== workspaceId
          || state.activeRequestId !== requestId
        ) {
          return state;
        }

        return {
          ...state,
          activeRequestId: null,
          status: 'error' as const,
          error: message,
        };
      }
    ),

    on(OrdersActions.orderSelected, (state, { orderId }) => {
      if (
        orderId !== null
        && !state.entities[orderId]
      ) {
        return state;
      }

      return {
        ...state,
        selectedOrderId: orderId,
      };
    })
  ),
});
~~~

Reducer chỉ thay state, không chạy HTTP. `Load Succeeded` với request ID cũ hoặc workspace cũ bị bỏ qua. Điều này quan trọng vì **selector công khai chỉ giúp consumer bớt phụ thuộc cấu trúc**, không thể sửa một nguồn Store bị reducer cập nhật sai.

Trong production đa tài khoản, `workspaceId` có thể chưa đủ: bổ sung `sessionEpoch`/auth identity cùng request ID cho các trường hợp logout rồi đăng nhập lại vào cùng workspace. Backend cũng phải xác thực/phân quyền từng request. Các chi tiết này nằm ở **state machine/Effects**, không phải ở component đọc selector.

## 6. Private selector: giải mã EntityState ngay bên trong feature

Khi dùng Entity Adapter, feature cần chuyển `ids/entities` thành danh sách. Hãy làm việc đó **một lần ở tầng selector của feature** thay vì mỗi component tự `Object.values(state.entities)`.

~~~typescript
// state/orders.selectors.ts
import { createSelector } from '@ngrx/store';
import { ordersAdapter } from './orders.adapter';
import { ordersFeature } from './orders.reducer';

// Đây là helper nội bộ; không re-export từ public-api.ts.
const entitySelectors = ordersAdapter.getSelectors(
  ordersFeature.selectOrdersState
);

const selectAllOrderRecords = entitySelectors.selectAll;
const selectOrderEntities = entitySelectors.selectEntities;

const selectActiveRecords = createSelector(
  selectAllOrderRecords,
  (records) =>
    records.filter((order) =>
      order.status === 'approved'
      || order.status === 'shipped'
    )
);
~~~

`getSelectors(selectState)` tạo selector được gắn với vị trí lưu feature, không bắt consumer biết cách duyệt `EntityState`. Khi reducer chuyển từ `EntityState` sang mảng, chỉ phần code nội bộ tương ứng cần sửa; các public selectors ở bước sau vẫn có thể trả cùng kiểu.

**Không xuất `selectOrderEntities` một cách vô thức** nếu consumer chỉ cần rows hoặc tổng số. Nếu cần tra cứu một order theo ID, công bố selector có hợp đồng cụ thể, ví dụ `selectOrderById(id)` trả summary đã được ánh xạ.

## 7. Public selectors: trả khái niệm nghiệp vụ, không trả state raw

Những selector công khai nên có tên **diễn tả câu hỏi consumer muốn trả lời**:

- `selectOrdersListVm`: danh sách sẵn sàng render, loading/error/empty đúng ngữ nghĩa.
- `selectSelectedOrderSummary`: đơn đã chọn dưới dạng summary, không lộ toàn bộ record.
- `selectActiveOrderCount`: số đơn được duyệt/đã giao, không buộc dashboard tự lọc entity status.
- `selectOrderById(id)`: summary của một đơn, nếu phải hiển thị chi tiết.

### 7.1. Hàm ánh xạ từ record private sang row public

~~~typescript
// Trong state/orders.selectors.ts
import {
  OrderRow,
  OrderListVm,
} from '../models/order-read.model';
import { OrderRecord } from './order-record';

function toOrderRow(record: OrderRecord): OrderRow {
  return {
    id: record.id,
    title: record.orderCode,
    amountVnd: record.amountVnd,
    status: record.status,
  };
}
~~~

Hàm `toOrderRow` không export; nó cố ý bỏ `customerEmail`, `version` và những field không thuộc hợp đồng đọc danh sách. **Không dùng `{...record}`** để tránh vô tình đẩy private field sang ViewModel.

### 7.2. ViewModel từ source đã memoize

~~~typescript
// Trong state/orders.selectors.ts, dùng selector/helper đã định nghĩa.
export const selectOrdersListVm = createSelector(
  selectAllOrderRecords,
  ordersFeature.selectWorkspaceId,
  ordersFeature.selectStatus,
  ordersFeature.selectError,
  (records, workspaceId, status, error): OrderListVm => {
    const rows = records
      .slice()
      .sort((a, b) =>
        b.createdAtIso.localeCompare(a.createdAtIso)
      )
      .map(toOrderRow);

    return {
      workspaceId,
      status,
      rows,
      totalCount: rows.length,
      errorMessage: status === 'error' ? error : null,
      isEmpty: status === 'ready' && rows.length === 0,
      isLoading: status === 'loading',
      canRetry: status === 'error',
    };
  }
);
~~~

**Vì sao selector này thuộc public API?** Consumer đọc `rows`, `status` và `isEmpty` mà không cần biết normalized shape, sort comparer hay metadata. Khi state đổi, `createSelector` sử dụng memoization theo input selector; projector không cần chạy lại cho mọi action không ảnh hưởng nguồn đã chọn.

**Giới hạn ví dụ:** API trả **toàn bộ đơn** của workspace, nên `totalCount = rows.length` là hợp lý. Với pagination server, `totalCount` phải đến từ metadata API/Store, **không** lấy từ số rows của một trang. Nếu thứ tự phụ thuộc ngôn ngữ hoặc sort field nghiệp vụ, thay `localeCompare` bằng quy tắc được sản phẩm xác nhận; không tự suy tất cả timestamp chuỗi đều có cùng timezone.

### 7.3. Selector tổng hợp cho dashboard

~~~typescript
// Trong state/orders.selectors.ts
export const selectActiveOrderCount = createSelector(
  selectActiveRecords,
  (records) => records.length
);

export const selectSelectedOrderSummary = createSelector(
  selectOrderEntities,
  ordersFeature.selectSelectedOrderId,
  (entities, selectedId): OrderRow | null => {
    if (selectedId === null) {
      return null;
    }

    const record = entities[selectedId];

    return record ? toOrderRow(record) : null;
  }
);
~~~

Dashboard không cần biết trạng thái được lưu dưới `entities`, field internal `selectedOrderId` hay định nghĩa chi tiết “active”. Nếu semantics active đổi, update một selector và các test của feature, không chỉnh biểu thức lọc trong nhiều template.

### 7.4. Selector theo tham số ID

~~~typescript
// Trong state/orders.selectors.ts
export function selectOrderById(id: string) {
  return createSelector(
    selectOrderEntities,
    (entities): OrderRow | null => {
      const order = entities[id];
      return order ? toOrderRow(order) : null;
    }
  );
}
~~~

Factory này tạo **một selector mới mỗi lần gọi**. Consumer cần tạo selector cho một ID ổn định nên khởi tạo **một lần trong component/facade**, không gọi `selectOrderById(id)` trong mỗi template check hoặc mỗi lần render. Nếu ID liên tục đổi theo route, dùng selector kết hợp ID hiện hành và entities từ Observable/Signal hoặc một cache factory có vòng đời phù hợp; không tạo vô hạn selector instances rồi giữ chúng trong root map.

### 7.5. Chỉ export những gì thực sự được hứa hỗ trợ

Trong file public, công bố các read API đã được review:

~~~typescript
// features/orders/public-api.ts
export type {
  OrderRow,
  OrderListVm,
  OrdersLoadStatus,
} from './models/order-read.model';

export {
  selectOrdersListVm,
  selectSelectedOrderSummary,
  selectActiveOrderCount,
  selectOrderById,
} from './state/orders.selectors';
~~~

**Không export** `ordersFeature`, `ordersAdapter`, `OrdersState`, `selectOrderEntities` hoặc `selectAllOrderRecords` từ barrel này. Nếu một consumer có nhu cầu mới, cân nhắc **thêm selector mô tả nhu cầu** thay vì nới cả state internals thành public.

## 8. Consumer ngoài feature chỉ import public selectors

Khi một component thuộc feature khác cần danh sách đơn hàng, import từ **đường public API** thay vì `orders.reducer.ts`, `orders.adapter.ts` hoặc một `AppState` tổng.

### 8.1. Angular + NgRx Observable với AsyncPipe

~~~typescript
// dashboard/orders-widget.component.ts
import {
  ChangeDetectionStrategy,
  Component,
  inject,
} from '@angular/core';
import { AsyncPipe } from '@angular/common';
import { Store } from '@ngrx/store';

// Đường public duy nhất được feature Orders cam kết.
import {
  selectOrdersListVm,
} from '../orders/public-api';

@Component({
  selector: 'app-orders-widget',
  standalone: true,
  imports: [AsyncPipe],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    @if (ordersVm$ | async; as vm) {
      @switch (vm.status) {
        @case ('idle') {
          <p>Chưa chọn workspace để xem đơn hàng.</p>
        }
        @case ('loading') {
          <p role="status">Đang tải đơn hàng...</p>
        }
        @case ('error') {
          <p role="alert">{{ vm.errorMessage }}</p>
        }
        @case ('ready') {
          <p>Có {{ vm.totalCount }} đơn.</p>
          @if (vm.isEmpty) {
            <p>Chưa có đơn hàng.</p>
          } @else {
            <ul>
              @for (row of vm.rows; track row.id) {
                <li>{{ row.title }} — {{ row.amountVnd }} VND</li>
              }
            </ul>
          }
        }
      }
    }
  `,
})
export class OrdersWidgetComponent {
  private readonly store = inject(Store);

  readonly ordersVm$ = this.store.select(selectOrdersListVm);
}
~~~

`Store.select(selector)` trả `Observable<T>`. `AsyncPipe` subscribe và tự dọn khi view bị hủy. Component không cần tự giải mã `entities`, không biết feature key `'orders'` và không phải đụng tới Entity Adapter.

**Lợi ích thực tế:** đổi cách feature sắp xếp danh sách hoặc normalized representation không cần sửa template. Tất cả consumer vẫn nhận `OrderListVm` theo hợp đồng.

### 8.2. Angular Signal với Store.selectSignal ở NgRx hỗ trợ

Với `@ngrx/store` có `Store.selectSignal` (API giới thiệu từ NgRx v16), consumer có thể đọc selector thành Angular Signal:

~~~typescript
// dashboard/orders-count.component.ts
import {
  ChangeDetectionStrategy,
  Component,
  inject,
} from '@angular/core';
import { Store } from '@ngrx/store';

import {
  selectActiveOrderCount,
} from '../orders/public-api';

@Component({
  selector: 'app-orders-count',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <p>Số đơn đang hoạt động: {{ activeCount() }}</p>
  `,
})
export class OrdersCountComponent {
  private readonly store = inject(Store);

  readonly activeCount = this.store.selectSignal(
    selectActiveOrderCount
  );
}
~~~

`activeCount` là `Signal<number>` chỉ đọc. Component không có `activeCount.set(...)`. Cùng selector `selectActiveOrderCount` cũng có thể được đọc bằng `this.store.select(...)` trên dự án dùng Observable.

**Quan trọng:** `selectSignal` đổi **cách tiêu thụ state**, không đổi thẩm quyền ghi. NgRx reducer và action vẫn là nơi áp transition. Không phải vì Signals hỗ trợ `set` trên `WritableSignal` mà kết quả `Store.selectSignal` có quyền ghi Store.

### 8.3. Bảng so sánh cách đọc ở feature boundary

| Nhu cầu consumer | API đọc | Dạng dữ liệu | Điều không nên làm |
|---|---|---|---|
| Màn hình legacy/NgRx trước v16 | `store.select(selectOrdersListVm)` | `Observable<OrderListVm>` | Đọc lại `root.orders.entities` trong component |
| Màn hình Signal/NgRx v16+ | `store.selectSignal(selectOrdersListVm)` | `Signal<OrderListVm>` | Tạo writable copy và sync hai chiều |
| Template cần dữ liệu local + Store | `computed`/`combineLatest` với public selector | Derived read model | Đưa mọi hover/tab local lên global Store |
| Dùng Angular có `toSignal`, NgRx Store chưa có Signal API | `toSignal(store.select(publicSelector))` | Signal bridge | Tạo bridge lại nhiều lần trong getter |
| Xem danh sách đơn từ dashboard | `selectOrdersListVm` hoặc selector chuyên biệt | UI contract | Import `OrdersState` hoặc `EntityState` |
| Lấy selected order | `selectSelectedOrderSummary` | `OrderRow | null` | Tự đọc `selectedOrderId` và `entities` |

Khi dùng `toSignal`, có subscription được tạo ngay và cần injection context/`DestroyRef` phù hợp. Không phải mọi `Observable` phát đồng bộ; nếu dùng `requireSync:true`, phải chắc chắn stream có giá trị ngay, hoặc chọn `initialValue`/trạng thái chưa sẵn sàng. Với một Store selector trực tiếp, luồng thường phát snapshot đồng bộ khi được subscribe trong app cấu hình đúng, nhưng đừng suy rộng điều đó sang HTTP/`debounceTime`.

## 9. Route ID thay đổi: selector factory chỉ là một phần của API

Một trang chi tiết đơn hàng có route `/orders/:id`. Nó cần selector theo ID động, nhưng không cần nhận raw `entities`.

### 9.1. ID cố định trong một instance component

~~~typescript
// Trong một component nhận ID ổn định qua input/route snapshot.
const selectedOrder = store.select(
  selectOrderById(orderIdAtCreation)
);
~~~

Đây là cách dùng ổn khi ID không đổi suốt vòng đời consumer. **Không gọi factory mỗi lần Change Detection**, vì mỗi lời gọi sẽ tạo một selector object mới và một memoization cache mới.

### 9.2. ID thay đổi trong cùng component

Khi Angular tái sử dụng component và route param thay đổi, selector đã tạo từ ID ban đầu không tự đổi tham số. Ta có thể dùng một luồng RxJS chỉ phụ thuộc public API:

~~~typescript
// orders-order-detail.component.ts
import {
  ChangeDetectionStrategy,
  Component,
  inject,
} from '@angular/core';
import { AsyncPipe } from '@angular/common';
import { ActivatedRoute } from '@angular/router';
import { Store } from '@ngrx/store';
import {
  distinctUntilChanged,
  map,
  of,
  switchMap,
} from 'rxjs';

import {
  selectOrderById,
} from '../orders/public-api';

@Component({
  selector: 'app-order-summary',
  standalone: true,
  imports: [AsyncPipe],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    @if (order$ | async; as order) {
      <h2>{{ order.title }}</h2>
      <p>{{ order.amountVnd }} VND</p>
    } @else {
      <p>Không tìm thấy đơn trong dữ liệu đã tải.</p>
    }
  `,
})
export class OrderSummaryComponent {
  private readonly route = inject(ActivatedRoute);
  private readonly store = inject(Store);

  readonly order$ = this.route.paramMap.pipe(
    map((params) => params.get('id')),
    distinctUntilChanged(),
    switchMap((id) =>
      id === null
        ? of(null)
        : this.store.select(selectOrderById(id))
    )
  );
}
~~~

`switchMap` ở đây chỉ **đổi subscription đọc selector** theo route ID. Nó không gọi HTTP; khi ID mới đến, subscription cho selector ID cũ bị ngắt. Nếu trang chi tiết cần fetch entity riêng khi ID không có trong cache, đó là một command/Effect khác, không phải việc selector tự gửi GET.

### 9.3. Tránh biến selector factory thành bộ nhớ không giới hạn

~~~typescript
// PHẢN VÍ DỤ:
get dynamicOrder() {
  const id = this.route.snapshot.paramMap.get('id') ?? '';
  return this.store.selectSignal(selectOrderById(id));
}
~~~

Một getter có thể được đọc nhiều lần và tạo nhiều selector/Signal. Với dynamic ID, khởi tạo pipeline một lần như phần 9.2 hoặc có cơ chế tạo và giải phóng selector theo vòng đời component. Không lưu mọi selector theo ID vào một `Map` ở root vĩnh viễn nếu không có giới hạn hoặc invalidation.

### 9.4. Selector “missing” không tự nói được vì sao vắng mặt

`selectOrderById(id)` trả `null` khi entity không nằm trong snapshot. Nó **không thể tự biết** đó là vì chưa tải, chưa được cấp quyền, không tồn tại hay không thuộc trang cache hiện hành. Nếu UI cần phân biệt, tạo public read model chi tiết kết hợp `status`/`workspace`/`error` với entity:

~~~typescript
export type OrderLookupVm =
  | { readonly kind: 'idle' }
  | { readonly kind: 'loading' }
  | { readonly kind: 'error'; readonly message: string }
  | { readonly kind: 'notFound' }
  | { readonly kind: 'ready'; readonly order: OrderRow };
~~~

Đây là một **hợp đồng đọc** tốt hơn việc để mỗi consumer tự suy luận `null` nghĩa là “404”. Đặc biệt khi backend có phân quyền, UI không được tự tuyên bố tài nguyên không tồn tại dựa trên cache chưa tải.

## 10. Feature public API không đồng nghĩa phải tạo một facade

Có hai kiểu tổ chức hợp lệ:

1. **Public selectors + public intent API:** consumer import selector và dispatch những action request được cho phép.
2. **Facade:** consumer inject một service có các read-only Observables/Signals và methods `loadOrders()`, `selectOrder(...)`, `refresh()`; facade tự biết actions/selectors.

Cả hai đều có thể ẩn state internals. Facade hữu ích khi feature cần thống nhất quyền phát command, sinh request ID, kiểm soát nhiều consumer hoặc dễ thay thế NgRx khỏi consumer.

### 10.1. Facade đọc public selector và phát intent

~~~typescript
// orders.facade.ts — feature-owned API
import { Injectable, inject } from '@angular/core';
import { Store } from '@ngrx/store';
import {
  selectOrdersListVm,
  selectSelectedOrderSummary,
} from './state/orders.selectors';
import { OrdersActions } from './state/orders.actions';

@Injectable()
export class OrdersFacade {
  private readonly store = inject(Store);
  private sequence = 0;

  // Chọn Observable để hỗ trợ các NgRx Store phiên bản phù hợp.
  readonly listVm$ = this.store.select(selectOrdersListVm);
  readonly selected$ = this.store.select(
    selectSelectedOrderSummary
  );

  load(workspaceId: string): void {
    this.sequence += 1;
    this.store.dispatch(OrdersActions.loadRequested({
      workspaceId,
      requestId: 'orders-' + this.sequence,
    }));
  }

  select(orderId: string | null): void {
    this.store.dispatch(
      OrdersActions.orderSelected({ orderId })
    );
  }
}
~~~

**Giới hạn của ví dụ facade:** dùng số đếm instance chỉ hợp lý khi facade là **một command owner duy nhất** cho vòng đời các request liên quan. Nếu có nhiều instance phát cùng action, ID phải được cấp từ shared generator, và owner phải biết workspace đang có quyền truy cập. Trong feature production, có thể xác thực/gate scope trước khi dispatch. Không coi `load('someWorkspace')` là xác thực: backend vẫn kiểm tra quyền.

### 10.2. Barrel công khai facade nếu cần

~~~typescript
// public-api.ts — có thể thêm, nếu facade là hợp đồng feature:
export { OrdersFacade } from './orders.facade';

// Và host đăng ký OrdersFacade trong providers tại scope phù hợp.
~~~

Consumer có thể chọn facade thay cho việc biết action creator. Nhưng **đừng tạo facade chỉ để đổi tên `store.select(selector)`** nếu nó không đem lại giá trị kiến trúc. Public selectors có thể đủ cho feature đơn giản.

### 10.3. Facade không được phá tính thuần của selector

Không đưa lệnh `dispatch` vào projector `createSelector`, không gọi `http.get` trong `computed` của facade để “tự tải mỗi khi đọc”. Selector nên là phép tính từ state; Effect hoặc method command là nơi tạo side effect. Ranh giới read/write vẫn cần rõ dù có facade.

## 11. Angular Signals và RxJS: chia trách nhiệm ở phía consumer

Một consumer muốn lọc đơn theo một ô tìm kiếm cục bộ. Store sở hữu danh sách đã tải, còn input là **draft UI** của component. Cả hai có thể kết hợp nhưng không cần đẩy từng ký tự vào global Store.

### 11.1. Consumer dùng Signal + computed

~~~typescript
import { computed, signal, inject } from '@angular/core';
import { Store } from '@ngrx/store';
import {
  selectOrdersListVm,
} from '../orders/public-api';

const store = inject(Store);

const vm = store.selectSignal(selectOrdersListVm);
const query = signal('');

const visibleRows = computed(() => {
  const term = query().trim().toLocaleLowerCase('vi');

  return vm().rows.filter((row) =>
    row.title.toLocaleLowerCase('vi').includes(term)
  );
});
~~~

Đoạn này nằm trong **injection context** của component/service. `query` là writable local UI state; `vm` là read-only Store state; `visibleRows` là derived Signal và **không được set trực tiếp**. Khi reducer đổi danh sách, computed cập nhật theo source; khi người dùng đổi query, computed cập nhật phần hiển thị.

**Lưu ý bảo mật:** lọc trên client chỉ lọc những rows đã được server trả. Nó không làm người dùng có thêm quyền đọc, cũng không đảm bảo kết quả đại diện toàn bộ đơn nếu API phân trang.

### 11.2. Consumer dùng Observable + combineLatest

~~~typescript
import {
  combineLatest,
  map,
  startWith,
  debounceTime,
  distinctUntilChanged,
} from 'rxjs';
import {
  FormControl,
} from '@angular/forms';

const queryControl = new FormControl('', {
  nonNullable: true,
});

const filtered$ = combineLatest({
  vm: store.select(selectOrdersListVm),
  query: queryControl.valueChanges.pipe(
    startWith(queryControl.value),
    map((text) => text.trim().toLowerCase()),
    debounceTime(200),
    distinctUntilChanged()
  ),
}).pipe(
  map(({ vm, query }) =>
    vm.rows.filter((row) =>
      row.title.toLowerCase().includes(query)
    )
  )
);
~~~

`store` là dependency đã được inject ở class/container. Ở hướng này, `AsyncPipe` quản lý subscription nếu dùng trong template. `debounceTime` có ý nghĩa khi muốn giảm nhịp tính toán sau input; nó **không cần thiết** với một array nhỏ và không phát HTTP. Dùng tín hiệu nào phù hợp với consumer, không chuyển qua lại `Observable → Signal → Observable` nhiều lần nếu không có lợi ích rõ.

### 11.3. Tránh copy Store sang writable local Signal

~~~typescript
// PHẢN VÍ DỤ:
const localOrders = signal<OrderRow[]>([]);

store.select(selectOrdersListVm).subscribe((vm) => {
  localOrders.set([...vm.rows]);
});

// Một nơi khác lại sửa localOrders, nhưng Store không biết.
// Hai nơi bây giờ cùng tự coi mình là nguồn dữ liệu canonical.
~~~

Nếu local UI thực sự cần **bản nháp chỉnh sửa**, đặt tên `draftOrders` và có quy tắc riêng về Save/Cancel; không gọi nó là mirror của Store rồi cho ghi tùy ý. Dùng `toSignal(store.select(selectOrdersListVm))` chỉ để tạo **bridge đọc** khi cần tương thích NgRx/Angular version, không tạo state writable thứ hai.

## 12. Memoization và identity: public selector vẫn cần projector thuần

NgRx `createSelector` memoize projector theo input đã chọn. Điều này giúp một selector public trả lại cùng reference khi những dependency của nó không đổi, tránh các consumer tính lại vô nghĩa.

~~~typescript
import { createSelector } from '@ngrx/store';

// Một ví dụ tính từ các selector nội bộ:
export const selectTotalApprovedVnd = createSelector(
  selectActiveRecords,
  (records) => records.reduce(
    (sum, order) => sum + order.amountVnd,
    0
  )
);
~~~

Mặc dù `selectTotalApprovedVnd` có thể là public API tốt cho dashboard, nó phải **có định nghĩa nghiệp vụ chính xác**. Ở ví dụ này, `selectActiveRecords` gồm cả approved và shipped; tên `selectTotalApprovedVnd` dễ gây hiểu nhầm. Một tên phù hợp hơn là `selectActiveOrderAmountVnd`, hoặc đổi tập record được lọc để chỉ gồm approved.

### 12.1. Cập nhật bất biến là điều kiện quan trọng

~~~typescript
// PHẢN VÍ DỤ trong reducer:
state.entities['o1']!.amountVnd = 999999;
return state;

// Selector có thể giữ kết quả memoize vì input reference không đổi.
// Cả AsyncPipe lẫn selectSignal có thể không thấy transition đúng.
~~~

Đúng là tạo state mới qua adapter/reducer:

~~~typescript
return ordersAdapter.updateOne(
  {
    id: 'o1',
    changes: { amountVnd: 999999 },
  },
  state
);
~~~

Code được gọi **bên trong reducer và sau action hợp lệ**. Trên thực tế, tiền/giá trị đơn hàng đã xác nhận phải đến từ response backend, không cho component tự phát một action bất kỳ để sửa số tiền.

### 12.2. Projector không được tự tạo side effect

Không gọi `store.dispatch`, HTTP, random ID, `Date.now()` hoặc ghi Signal trong projector:

~~~typescript
// PHẢN VÍ DỤ:
const badSelector = createSelector(
  selectAllOrderRecords,
  (records) => {
    // http.get(...) hoặc store.dispatch(...) là side effect.
    return records.map(toOrderRow);
  }
);
~~~

Memoization có thể làm projector chạy **ít lần hơn bạn nghĩ**, và input mới có thể làm nó chạy **nhiều lần hơn bạn nghĩ**. Nó không phải một nơi đáng tin để thực hiện command. Selector cần trả cùng kết quả logic khi cùng input, giúp test và replay xác định.

### 12.3. Đừng dùng equality chỉ dựa vào độ dài

Một comparator `a.length === b.length` không nhận ra trường hợp đơn hàng đổi giá/status nhưng số dòng không đổi. Lúc tối ưu, trước tiên sửa **dependency selector và reducer bất biến**, sau đó mới cân nhắc custom equality nếu đã đo hiệu năng và hiểu toàn bộ trường ảnh hưởng UI.

### 12.4. Dữ liệu object vẫn có thể bị mutate qua reference

`readonly rows: readonly OrderRow[]` là giới hạn compile-time của TypeScript, không tự deep-freeze mảng/record trong runtime. Consumer không được ép kiểu để thay `row.amountVnd` hoặc `rows.push(...)`. Nếu cần bảo vệ runtime trong môi trường có plugin không đáng tin cậy, cân nhắc copy/freeze tại boundary và thiết kế ranh giới dữ liệu tương ứng.

## 13. Public selector phải giữ ngữ nghĩa trạng thái bất đồng bộ

Một component không nên phải tự đoán ý nghĩa của `[]`. Read model cần phân biệt **chưa tải**, **đang tải**, **đã tải rỗng**, **đã tải có dữ liệu** và **lỗi**.

| State nội bộ | `OrderListVm` công khai | Thông điệp UI đúng |
|---|---|---|
| `idle`, không workspace | `status='idle'`, rows=[] | Chọn workspace |
| `loading` | `status='loading'`, `isLoading=true` | Đang tải |
| `ready`, không entity | `status='ready'`, `isEmpty=true` | Chưa có đơn |
| `ready`, có entity | `status='ready'`, rows khác rỗng | Danh sách đơn |
| `error` | `status='error'`, `errorMessage` | Không tải được, thử lại |
| Đổi workspace/logout | `idle` cho scope mới, không giữ rows cũ | Không phát lộ dữ liệu scope trước |

### 13.1. Khi muốn stale-while-revalidate

Reducer ví dụ chọn **clear-on-request**. Một sản phẩm khác có thể giữ dữ liệu đã xác nhận trong lúc refresh. Khi đó, public API phải biểu đạt rõ:

~~~typescript
export interface OrdersRefreshingVm {
  readonly status: 'idle' | 'refreshing' | 'ready' | 'error';
  readonly requestedWorkspaceId: string | null;
  readonly dataWorkspaceId: string | null;
  readonly rows: readonly OrderRow[];
  readonly isStale: boolean;
  readonly errorMessage: string | null;
}
~~~

Không đặt `rows` của workspace A dưới `requestedWorkspaceId='B'` mà không có `dataWorkspaceId` và chính sách che dữ liệu. Nếu auth scope đổi, **không giữ stale private data chỉ vì thích UX không nhấp nháy**.

### 13.2. Kết quả đến muộn không thể được sửa chỉ bằng selector

~~~text
t=0  GET workspace Alpha pending
t=40 Chuyển sang Beta, GET Beta pending
t=90 Beta trả -> reducer lưu Beta
t=130 Alpha trả muộn -> reducer vô tình lưu Alpha
~~~

Nếu reducer không guard `workspaceId/requestId/sessionEpoch`, selector public chỉ đọc một state **đã sai**. Một selector thêm điều kiện che theo workspace có thể giảm tác hại UI, nhưng **không thay thế việc từ chối stale action ở reducer**. NgRx Effects cần chính sách `switchMap/takeUntil` phù hợp, và reducer cần request identity guard.

### 13.3. NgRx selector không thay thế HTTP/cache layer

Feature có thể dùng `EntityAdapter`, NgRx Store, một client query cache hoặc HTTP resource theo phiên bản Angular. Selector là **đường đọc state NgRx**, không tự tải dữ liệu. Một component chỉ gọi `store.select(selectOrdersListVm)` không khiến GET xảy ra; command `LoadRequested` và Effect/service mới làm việc đó. Việc có nhiều consumer đọc selector không nên khiến có nhiều GET; nhưng nhiều consumer cùng dispatch request vẫn có thể tạo request lặp và cần owner điều phối.

## 14. Backend, quyền truy cập và contract đọc dữ liệu

Ẩn `customerEmail` khỏi `OrderRow` giúp public read model **không phơi trường dư thừa qua API nội bộ feature**. Nhưng nếu backend đã gửi email vào toàn bộ Store, dữ liệu ấy **vẫn tồn tại trong memory của ứng dụng client**. Nó có thể bị nhìn thấy bởi code chạy trong cùng app hoặc qua công cụ debug; selector không phải hàng rào phân quyền.

**Ranh giới bảo mật thực tế:**

1. Backend chỉ trả field mà người dùng được phép xem; tránh fetch dữ liệu nhạy cảm không cần thiết.
2. Backend kiểm tra user/tenant/workspace ở từng request và từng mutation.
3. Khi auth scope đổi, feature clear/invalidate state private.
4. Public selectors chỉ truyền dữ liệu cần thiết cho consumer có chức năng rõ.
5. Không đưa toàn bộ raw object vào debug logs, analytics hoặc error reports nếu chứa PII.
6. Nếu ứng dụng có persisted Store/local storage, phải có chính sách scope, expiry và xóa dữ liệu phù hợp.

**Semantic contract và privacy contract liên quan nhưng không đồng nhất.** Một selector tên `selectOrderListVm` được thiết kế đúng có thể hạn chế coupling và accidental exposure, nhưng không thể sửa một backend trả thông tin không được phép hoặc một Store cache phát dữ liệu của phiên cũ.

## 15. Đăng ký feature đúng phạm vi: selector không tự tạo Store

Mặc dù consumer chỉ import public selector, `ordersFeature` vẫn phải được đăng ký với NgRx trước khi nó được đọc. Public selector là giao diện đọc; nó **không khởi tạo reducer**, không tự đăng ký feature và cũng không gửi request.

### 15.1. Đăng ký ở composition root

~~~typescript
// app.config.ts: composition root có quyền biết wiring nội bộ.
import { ApplicationConfig } from '@angular/core';
import { provideHttpClient } from '@angular/common/http';
import {
  provideStore,
  provideState,
} from '@ngrx/store';
import { provideEffects } from '@ngrx/effects';

import { ordersFeature } from './features/orders/state/orders.reducer';
import { OrdersEffects } from './features/orders/state/orders.effects';

export const appConfig: ApplicationConfig = {
  providers: [
    provideHttpClient(),
    provideStore(),
    provideState(ordersFeature),
    provideEffects(OrdersEffects),
  ],
};
~~~

Component UI không cần biết `ordersFeature` để đọc; chỉ application wiring/feature wiring cần truy cập reducer. Nếu muốn composition root cũng không import internals, feature có thể xuất một API cấu hình `provideOrdersFeature()` qua đường public, bên trong đăng ký `provideState` và `provideEffects`.

Khi app root đã có `provideStore()`, không thêm trùng lặp chỉ vì một route cần feature. Trong ứng dụng dùng NgModule, cấu hình tương ứng có thể dùng `StoreModule.forRoot/forFeature` và `EffectsModule.forRoot/forFeature` phù hợp phiên bản NgRx.

### 15.2. Lazy feature không nhất thiết sẵn ở dashboard

~~~typescript
// features/orders/orders.routes.ts: wiring nội bộ Orders.
import { Routes } from '@angular/router';
import { provideState } from '@ngrx/store';
import { provideEffects } from '@ngrx/effects';

import { ordersFeature } from './state/orders.reducer';
import { OrdersEffects } from './state/orders.effects';
import { OrdersPageComponent } from './ui/orders-page.component';

export const ORDERS_ROUTES: Routes = [
  {
    path: '',
    component: OrdersPageComponent,
    providers: [
      provideState(ordersFeature),
      provideEffects(OrdersEffects),
    ],
  },
];
~~~

Nếu feature chỉ được đăng ký sau khi lazy route được kích hoạt, một dashboard đọc selector Orders **trước khi route ấy tải** có thể không có state để đọc như kỳ vọng. Chọn một trong hai hướng:

1. Đăng ký reducer Orders ở scope cao hơn nếu nhiều route luôn cần dữ liệu đó.
2. Cho dashboard dùng một query/facade API tồn tại độc lập và bảo đảm registration khi cần.

**Không chữa bằng cách truy cập `root.orders?.entities ?? {}` ở dashboard**. Nó vừa phá boundary, vừa che sự cố đăng ký feature. Public selector có điều kiện tiên quyết: **feature hiện hữu trong scope đã thỏa thuận**.

### 15.3. Feature key cũng là một chi tiết nội bộ

Tên `'orders'`, cách chia reducer, đường lưu `entities` là quyết định của feature. Nếu key đổi, composition root, persisted state, DevTools hydration và các private selectors có thể cần chỉnh. Consumer chỉ import `selectOrdersListVm` nên không phải sửa đường root. Dẫu vậy, đổi key vẫn là thay đổi runtime cần migration/test, không thể coi là “hoàn toàn không ảnh hưởng” mọi tầng.

## 16. NgRx Effects: workflow nội bộ phục vụ read model công khai

Để danh sách có dữ liệu, feature cần một workflow gọi API, validate response và dispatch `Load Succeeded` hoặc `Load Failed`. Selector không thực hiện những công việc này.

~~~typescript
// state/orders.effects.ts
import { Injectable, inject } from '@angular/core';
import { HttpClient } from '@angular/common/http';
import { Store } from '@ngrx/store';
import { Actions, createEffect, ofType } from '@ngrx/effects';
import {
  catchError,
  filter,
  map,
  of,
  switchMap,
  takeUntil,
  withLatestFrom,
} from 'rxjs';

import { OrdersActions } from './orders.actions';
import { ordersFeature } from './orders.reducer';
import { OrderRecord } from './order-record';

// Một parser thực cần xác minh schema các trường;
// ví dụ này kiểm tra cấu trúc sơ bộ trước khi dispatch.
function parseOrders(input: unknown): readonly OrderRecord[] {
  if (
    !Array.isArray(input)
    || !input.every((item) =>
      item !== null
      && typeof item === 'object'
      && typeof item.id === 'string'
      && typeof item.orderCode === 'string'
      && typeof item.customerEmail === 'string'
      && typeof item.amountVnd === 'number'
      && (
        item.status === 'draft'
        || item.status === 'approved'
        || item.status === 'shipped'
      )
      && typeof item.createdAtIso === 'string'
      && typeof item.version === 'number'
    )
  ) {
    throw new Error('Invalid orders payload');
  }

  return input as readonly OrderRecord[];
}

@Injectable()
export class OrdersEffects {
  private readonly actions$ = inject(Actions);
  private readonly store = inject(Store);
  private readonly http = inject(HttpClient);

  readonly load$ = createEffect(() =>
    this.actions$.pipe(
      ofType(OrdersActions.loadRequested),
      withLatestFrom(
        this.store.select(ordersFeature.selectWorkspaceId)
      ),
      filter(([action, currentWorkspaceId]) =>
        action.workspaceId === currentWorkspaceId
      ),
      switchMap(([{ workspaceId, requestId }]) =>
        this.http.get<unknown>(
          '/api/workspaces/'
          + encodeURIComponent(workspaceId)
          + '/orders'
        ).pipe(
          map(parseOrders),
          map((orders) =>
            OrdersActions.loadSucceeded({
              workspaceId,
              requestId,
              orders,
            })
          ),
          catchError(() =>
            of(OrdersActions.loadFailed({
              workspaceId,
              requestId,
              message: 'Không tải được danh sách đơn.',
            }))
          ),
          takeUntil(this.actions$.pipe(
            ofType(OrdersActions.workspaceChanged)
          ))
        )
      )
    )
  );
}
~~~

Trong ví dụ, `switchMap` thay GET cũ khi có Load Requested mới hợp lệ; `takeUntil` dừng GET khi workspace đổi. Reducer vẫn guard `requestId` và `workspaceId` trước khi commit. Với phiên đăng nhập có khả năng đổi user nhưng quay lại cùng workspace, cần bổ sung `sessionEpoch` hoặc auth scope. Backend vẫn phải kiểm tra quyền trên từng request.

**Đừng coi parser minh họa là xác thực runtime đầy đủ:** production cần validate schema sâu hơn, như số tiền không âm/safe integer, ID hợp lệ, ISO time, duplicate IDs và quy tắc dữ liệu phù hợp domain. NgRx selector công khai không sửa được dữ liệu đã được reducer cho phép vào Store một cách sai.

### Những thay đổi bên trong Effect không làm đổi public API

Feature có thể chuyển từ `HttpClient` sang một service query có cache, đổi chính sách `switchMap` khi nghiệp vụ cho phép, hoặc thêm retry/timeout. Consumer vẫn dùng `selectOrdersListVm`. Tuy nhiên, khi semantics loading/stale data đổi, hợp đồng `OrderListVm` và test cần được đánh giá lại.

## 17. Thay array state bằng EntityState mà giữ hợp đồng đọc

Một feature cũ có thể lưu mảng:

~~~typescript
// Trước refactor — mô tả cấu trúc nội bộ.
interface OldOrdersState {
  readonly items: readonly OrderRecord[];
  readonly workspaceId: string | null;
  readonly status: 'idle' | 'loading' | 'ready' | 'error';
  readonly error: string | null;
}

// Trong private selector ở triển khai cũ:
const selectAllOrderRecords = oldOrdersFeature.selectItems;
~~~

`oldOrdersFeature` chỉ là tên tượng trưng cho feature trước refactor. Consumer không import nó, nên nó không phải public contract.

Sau refactor:

~~~typescript
// Sau refactor: private selector từ EntityAdapter.
const entitySelectors = ordersAdapter.getSelectors(
  ordersFeature.selectOrdersState
);
const selectAllOrderRecords = entitySelectors.selectAll;
~~~

Public selector vẫn có thể giữ cùng tên và kiểu:

~~~typescript
export const selectOrdersListVm = createSelector(
  selectAllOrderRecords,
  ordersFeature.selectWorkspaceId,
  ordersFeature.selectStatus,
  ordersFeature.selectError,
  // Projector trả OrderListVm theo cùng semantics.
);
~~~

Consumer ở Dashboard:

~~~typescript
import { selectOrdersListVm } from '../orders/public-api';

readonly vm$ = this.store.select(selectOrdersListVm);
// Không cần đổi khi feature chuyển array -> EntityState.
~~~

**Tiêu chí refactor thành công vượt ngoài compile pass:**

- Rows có cùng thứ tự, ID, amount và nhãn đúng.
- `isEmpty` chỉ true sau trạng thái ready.
- Lỗi mạng không bị biến thành danh sách rỗng đã xác nhận.
- Chuyển workspace/logout không hiển thị dữ liệu phiên trước.
- Dữ liệu nội bộ như `customerEmail` không xuất hiện trong read model danh sách.
- Selected order và active count có cùng ý nghĩa trước/sau refactor.

Nếu feature đổi từ full-list sang server pagination, `totalCount` phải có hợp đồng mới rõ ràng; không giữ cách tính `rows.length` rồi âm thầm coi đó là tổng số bản ghi toàn hệ thống.

## 18. Cross-feature selectors: kết hợp qua public APIs mà không tạo vòng phụ thuộc

Feature Payments cần order được chọn và giá trị giảm giá. Payments nên import **public selector của Orders**, không import adapter/reducer Orders:

~~~typescript
// payments/state/payment.selectors.ts
import { createSelector } from '@ngrx/store';
import {
  selectSelectedOrderSummary,
} from '../../orders/public-api';
import { paymentFeature } from './payment.reducer';

export const selectPaymentPreview = createSelector(
  selectSelectedOrderSummary,
  paymentFeature.selectDiscountVnd,
  (order, discountVnd) => ({
    orderTitle: order?.title ?? null,
    payableVnd: order
      ? Math.max(0, order.amountVnd - discountVnd)
      : 0,
  })
);
~~~

Ví dụ trả **preview client**, không phải số tiền thanh toán đã được server xác nhận. Backend vẫn quyết định giá, thuế, discount và quyền giao dịch. Nếu Orders feature chưa được đăng ký tại nơi Payments dùng selector, cần giải quyết wiring trước.

### Khi có vòng import

~~~text
Orders internals -> Payments internals -> Orders internals
              (vòng dependency nguy hiểm)
~~~

Nếu Orders cũng cần dữ liệu Payments, đừng cho hai feature tự import internals của nhau. Hãy đặt selector tổng hợp ở một **tầng composition/query coordinator** có chủ sở hữu rõ, hoặc thiết kế một contract chung không vòng. Public APIs làm giảm coupling nhưng không tự bảo đảm không có circular imports nếu hướng phụ thuộc bị thiết kế sai.

**Không được tự phát `OrdersActions.loadSucceeded` từ Payments** để thay state Orders vì muốn có preview. Payments có thể đọc public selector, còn mutation phải đi qua command workflow đúng owner và được backend xác minh.

## 19. Tối ưu selector không làm lỏng ranh giới công khai

### 19.1. Công bố dữ liệu theo nhu cầu consumer

Nếu header chỉ cần số đơn đang hoạt động, dùng `selectActiveOrderCount`. Không bắt buộc đọc cả `OrderListVm` rồi lấy `rows.length` nếu định nghĩa “active” khác tổng số dòng. Một read model quá lớn khiến nhiều component phụ thuộc fields không cần thiết và có thể re-render khi thay đổi không liên quan.

### 19.2. Memoization và immutable update

`createSelector` memoize projector theo đầu vào; việc reducer tạo reference mới khi state thực sự đổi là quan trọng. Nếu reducer mutate `state.entities[id].amountVnd` tại chỗ rồi trả cùng state, selectors có thể không nhận ra. Dùng `ordersAdapter.updateOne(...)` trong reducer sau action hợp lệ để tạo bản cập nhật bất biến.

Không thêm equality comparator chỉ so `rows.length`: đơn có thể đổi status/amount mà vẫn cùng số rows.

### 19.3. Tránh god selector xuyên toàn root

Một `selectAppEverythingVm` phụ thuộc mọi feature là đường tắt dẫn đến coupling. Tốt hơn là mỗi feature có public selectors theo consumer và một tầng composition chỉ kết hợp vài public outputs khi thật sự cần. Đừng để một selector trong Orders tự biết mọi field của Billing, Auth, Preferences, Search và Catalog.

### 19.4. Factory selectors cần vòng đời

`selectOrderById(id)` tạo một selector mới mỗi lần gọi. Dùng một instance cho ID cố định hoặc dựng pipeline đổi selector khi route ID đổi; không tạo factory trong getter được gọi liên tục, và không cache vô hạn selector cho mọi ID từng xuất hiện.

### 19.5. Custom equality và phép tính nặng

Đo hiệu năng trước khi thêm comparator tùy biến. Đối với 10.000 đơn, có thể dùng pagination, virtualization, selector chuyên biệt và backend sort/filter thay vì gửi toàn bộ record rồi sort lại ở mọi màn hình. Những tối ưu này **không yêu cầu công khai EntityState**.

## 20. Kiểm thử hợp đồng selector ở ngay ranh giới feature

Một bài test hiệu quả không chỉ kiểm tra projector trả đúng số dòng. Nó còn phải chứng minh rằng **consumer không cần biết cách lưu state** và các trạng thái `idle/loading/ready/error` được chuyển thành ViewModel nhất quán.

### 20.1. Test projector của public selector bằng dữ liệu nội bộ

Vì đây là **test nằm trong feature Orders**, nó được phép tạo `OrderRecord` để kiểm tra phép chuyển đổi. Consumer test bên ngoài feature thì chỉ nên dùng `OrderListVm`.

~~~typescript
// state/orders.selectors.spec.ts
import {
  selectOrdersListVm,
  selectActiveOrderCount,
} from './orders.selectors';
import { OrderRecord } from './order-record';

const orders: readonly OrderRecord[] = [
  {
    id: 'o1',
    orderCode: 'DH-001',
    customerEmail: 'private@example.test',
    amountVnd: 150000,
    status: 'approved',
    createdAtIso: '2026-01-02T00:00:00.000Z',
    version: 4,
  },
  {
    id: 'o2',
    orderCode: 'DH-002',
    customerEmail: 'another@example.test',
    amountVnd: 250000,
    status: 'draft',
    createdAtIso: '2026-01-03T00:00:00.000Z',
    version: 1,
  },
];

describe('Orders public selector contract', () => {
  it('trả rows theo ngày mới nhất và không lộ customerEmail', () => {
    const vm = selectOrdersListVm.projector(
      orders,
      'alpha',
      'ready',
      null
    );

    expect(vm.status).toBe('ready');
    expect(vm.totalCount).toBe(2);
    expect(vm.rows.map((row) => row.title)).toEqual([
      'DH-002',
      'DH-001',
    ]);

    expect(vm.rows[0]).toEqual({
      id: 'o2',
      title: 'DH-002',
      amountVnd: 250000,
      status: 'draft',
    });

    // Object public không mang raw private field.
    expect(
      Object.prototype.hasOwnProperty.call(
        vm.rows[0],
        'customerEmail'
      )
    ).toBeFalse();
  });

  it('chỉ đánh dấu empty khi dữ liệu đã ready', () => {
    const idle = selectOrdersListVm.projector(
      [], null, 'idle', null
    );
    const loading = selectOrdersListVm.projector(
      [], 'alpha', 'loading', null
    );
    const ready = selectOrdersListVm.projector(
      [], 'alpha', 'ready', null
    );

    expect(idle.isEmpty).toBeFalse();
    expect(loading.isEmpty).toBeFalse();
    expect(ready.isEmpty).toBeTrue();
  });

  it('không biến lỗi thành empty success', () => {
    const vm = selectOrdersListVm.projector(
      [],
      'alpha',
      'error',
      'Máy chủ đang bận.'
    );

    expect(vm.status).toBe('error');
    expect(vm.errorMessage).toBe('Máy chủ đang bận.');
    expect(vm.canRetry).toBeTrue();
    expect(vm.isEmpty).toBeFalse();
  });
});
~~~

Phần `projector(...)` kiểm tra mapping và semantics của public ViewModel **không cần TestBed**. Vì truyền trực tiếp output của các input selectors, test độc lập với `EntityState` và không chứng minh pipeline chọn đúng state root. Cần thêm một **integration test với Store thật**.

### 20.2. Store thật: từ normalized entities đến read model

~~~typescript
// orders.feature.integration.spec.ts
import { TestBed } from '@angular/core/testing';
import {
  provideState,
  provideStore,
  Store,
} from '@ngrx/store';

import {
  selectOrdersListVm,
  selectSelectedOrderSummary,
} from '../public-api';
import { ordersFeature } from './orders.reducer';
import { OrdersActions } from './orders.actions';

describe('Orders feature public boundary', () => {
  beforeEach(() => {
    TestBed.configureTestingModule({
      providers: [
        provideStore(),
        provideState(ordersFeature),
      ],
    });
  });

  it('consumer đọc được dữ liệu mà không cần entities', () => {
    const store = TestBed.inject(Store);
    const vm = store.selectSignal(selectOrdersListVm);
    const selected = store.selectSignal(
      selectSelectedOrderSummary
    );

    store.dispatch(OrdersActions.workspaceChanged({
      workspaceId: 'alpha',
    }));
    store.dispatch(OrdersActions.loadRequested({
      workspaceId: 'alpha',
      requestId: 'r1',
    }));

    expect(vm().status).toBe('loading');
    expect(vm().isEmpty).toBeFalse();

    store.dispatch(OrdersActions.loadSucceeded({
      workspaceId: 'alpha',
      requestId: 'r1',
      orders: [{
        id: 'o1',
        orderCode: 'DH-001',
        customerEmail: 'internal@example.test',
        amountVnd: 150000,
        status: 'approved',
        createdAtIso: '2026-01-02T00:00:00.000Z',
        version: 4,
      }],
    }));

    expect(vm().status).toBe('ready');
    expect(vm().rows.map((row) => row.title))
      .toEqual(['DH-001']);

    store.dispatch(OrdersActions.orderSelected({
      orderId: 'o1',
    }));

    expect(selected()?.title).toBe('DH-001');
    expect(selected()?.amountVnd).toBe(150000);
  });
});
~~~

Test nội bộ này có quyền import `ordersFeature` và `OrdersActions` để setup feature/dispatch. **Consumer source code thực tế không phải import chúng**. Khi refactor sang array/EntityAdapter cách khác, test có thể đổi setup nhưng phải giữ assertions của public read model.

### 20.3. Test response cũ không được xuất ra qua selector

~~~typescript
it('không hiển thị success của workspace cũ',
  () => {
    const store = TestBed.inject(Store);
    const vm = store.selectSignal(selectOrdersListVm);

    store.dispatch(OrdersActions.workspaceChanged({
      workspaceId: 'alpha',
    }));
    store.dispatch(OrdersActions.loadRequested({
      workspaceId: 'alpha',
      requestId: 'a1',
    }));

    store.dispatch(OrdersActions.workspaceChanged({
      workspaceId: 'beta',
    }));
    store.dispatch(OrdersActions.loadRequested({
      workspaceId: 'beta',
      requestId: 'b1',
    }));

    const before = vm();

    store.dispatch(OrdersActions.loadSucceeded({
      workspaceId: 'alpha',
      requestId: 'a1',
      orders: [{
        id: 'old',
        orderCode: 'OLD',
        customerEmail: 'old@example.test',
        amountVnd: 1,
        status: 'draft',
        createdAtIso: '2026-01-01T00:00:00.000Z',
        version: 1,
      }],
    }));

    expect(vm()).toBe(before); // Reducer bỏ stale action.
    expect(vm().workspaceId).toBe('beta');
    expect(vm().status).toBe('loading');
    expect(vm().rows).toEqual([]);
  }
);
~~~

Ở đây `requestId` và `workspaceId` guard nằm trong reducer, không phải chỉ ẩn `OLD` ở template. Nếu ứng dụng đa user có thể logout rồi đăng nhập lại vào cùng workspace, test cần mở rộng theo `sessionEpoch`.

### 20.4. Consumer test bằng public selector và MockStore

Test component ngoài feature không cần tạo EntityState, fake reducer hay HTTP:

~~~typescript
// dashboard/orders-widget.component.spec.ts
import { TestBed } from '@angular/core/testing';
import { provideMockStore } from '@ngrx/store/testing';
import { selectOrdersListVm } from '../orders/public-api';
import { OrdersWidgetComponent } from './orders-widget.component';

const exampleVm = {
  workspaceId: 'alpha',
  status: 'ready' as const,
  rows: [{
    id: 'o1',
    title: 'DH-001',
    amountVnd: 150000,
    status: 'approved' as const,
  }],
  totalCount: 1,
  errorMessage: null,
  isEmpty: false,
  isLoading: false,
  canRetry: false,
};

it('widget render public OrderListVm', () => {
  TestBed.configureTestingModule({
    providers: [
      provideMockStore({
        selectors: [
          { selector: selectOrdersListVm, value: exampleVm },
        ],
      }),
    ],
    imports: [OrdersWidgetComponent],
  });

  const fixture = TestBed.createComponent(
    OrdersWidgetComponent
  );
  fixture.detectChanges();

  expect(
    fixture.nativeElement.textContent
  ).toContain('DH-001');
});
~~~

Consumer test sử dụng **contract public**, không biết `EntityState`, `selectedOrderId` hay private feature key. Nếu sau refactor selector vẫn trả `OrderListVm`, test widget không cần đổi. Với các phiên bản NgRx/Angular dùng setup test khác, chỉnh provider/rendering theo version nhưng giữ ranh giới import.

### 20.5. Kiểm thử cả dữ liệu không có và lỗi

| Kịch bản | Kết luận public API cần giữ |
|---|---|
| Chưa đăng ký feature trong scope | Test wiring/app composition phải phát hiện, không giấu bằng `any` |
| `idle` | Không bị hiển thị là danh sách rỗng đã tải |
| `loading` | `isLoading=true`, không kết luận không có đơn |
| `ready` với zero entities | `isEmpty=true` |
| `error` | Thông báo lỗi, không dùng `[]` như success |
| Chọn ID không tồn tại | `selectSelectedOrderSummary` trả `null` theo reducer/selector policy |
| Chuyển workspace | Dữ liệu cũ bị xóa/cô lập |
| Response request ID cũ | Selector không phản ánh response đó |
| Refactor array → EntityState | Consumer nhận cùng data/status/ordering |
| Raw record thêm email/metadata | Public `OrderRow` không tự lan truyền field |
| Hai consumer cùng đọc | Không nhân HTTP chỉ vì đọc selector |
| Status cùng count nhưng field đơn đổi | Read model phản ánh cập nhật, không bị equality sai che |

## 21. Chặn import xuyên ranh giới bằng convention và CI

Một `public-api.ts` chỉ có ý nghĩa khi team thực sự dùng nó. Nếu consumer vẫn import `features/orders/state/orders.reducer`, ranh giới vẫn bị phá.

### 21.1. Quy ước import

~~~typescript
// CHO PHÉP từ Dashboard/Payments:
import {
  selectOrdersListVm,
  selectActiveOrderCount,
} from '@app/orders';

// KHÔNG CHO PHÉP từ module khác:
import { ordersFeature } from
  '@app/orders/state/orders.reducer';

import { ordersAdapter } from
  '@app/orders/state/orders.adapter';
~~~

`@app/orders` là ví dụ alias cần cấu hình đúng trong workspace TypeScript/build system. Không tự giả định dự án đã có alias đó.

### 21.2. Bảo vệ bằng công cụ

Tùy tổ chức, có thể áp dụng:

- ESLint `no-restricted-imports` chặn pattern `features/orders/state/**` từ ngoài feature.
- Module boundary rules của công cụ monorepo đang dùng, ví dụ phân loại module theo domain/layer.
- TypeScript package exports trong package feature riêng để chỉ lộ entrypoint công khai.
- Test tĩnh trong CI kiểm tra import nội bộ trái quy ước.
- Review kiểm tra một selector mới có trả **read model cần thiết** hay vô tình xuất raw state.

Không nhất thiết cài mọi công cụ cùng lúc. Điều cần thiết là **quyền phụ thuộc phải được bảo vệ ở đúng nơi**. Trong một TypeScript app đơn lẻ với alias và relative imports, barrel export chỉ là hướng dẫn; nếu không có rule kiểm soát, code khác vẫn có thể import đường file nội bộ.

### 21.3. Linter không thay thế semantic test

Một component chỉ import `selectOrdersListVm` vẫn có thể hiển thị sai nếu selector projector đánh đồng `loading` và `ready`. Hãy kết hợp **module boundary rules** với **unit tests của public read model**; hai cơ chế bảo vệ hai loại lỗi khác nhau.

## 22. Lỗi thường gặp khi công khai selector qua feature boundary

| Dấu hiệu | Nguyên nhân khả dĩ | Hướng xử lý |
|---|---|---|
| Đổi `items` sang `entities` phải sửa hàng chục component | Component import root state hoặc private field selector | Tạo public `selectOrdersListVm` với read model ổn định |
| Dashboard import `orders.reducer.ts` | Public API không được định nghĩa hoặc không được tuân thủ | Export selector qua `public-api.ts`, có rule hạn chế deep import |
| `public-api.ts` dùng `export *` từ toàn bộ state folder | Lộ mọi implementation symbol | Chỉ dùng named exports cần hỗ trợ |
| Consumer phải đọc `ids`, `entities` để dựng list | Feature chưa chuyển normalized state thành read model | Internal adapter selectors → public selector |
| UI hiểu `[]` là “chưa có đơn” khi GET chưa chạy | View model thiếu `status` hoặc `isEmpty` sai | Phân biệt idle/loading/ready/error |
| UI thông báo lỗi thành empty state | Error được catch và map thành `[]` rồi coi ready | Giữ error state và expose lỗi qua read model |
| Selected order không đổi khi entity thay | Projector dùng snapshot/cached variable hoặc reducer mutate tại chỗ | Derived selector từ entities + selected ID, immutable update |
| Selector factory được tạo liên tục | Gọi `selectOrderById(id)` trong getter/render | Tạo một lần theo lifetime ID hoặc route stream |
| Bộ nhớ selector cache tăng dần | Root Map giữ selector cho mọi ID từng xem | Scope cache và eviction, tránh memoization không giới hạn |
| Cùng rows.length nhưng giá khác không update | Comparator chỉ so length hoặc mutate object | Equality đúng dependencies, reducer bất biến |
| Hai component cùng đọc làm hai GET | Cả hai dispatch `LoadRequested` hoặc HTTP nằm trong custom stream | Một command owner, Effects/HTTP riêng, selector chỉ đọc |
| Selector tự dispatch action | Side effect trong projector | Chuyển vào Effect/command handler |
| Selector gọi Date.now/random | Không thuần, không deterministic | Dữ liệu thời gian phải do action/source hợp lệ cung cấp |
| Dashboard đọc selector nhưng feature chưa có | Lazy reducer đăng ký ở route khác | Đăng ký feature tại scope đáp ứng mọi consumer |
| Dashboard báo count=0 khi feature chưa tải | Selector chỉ trả number, thiếu status semantics | Công bố CountVm gồm status/count |
| Nhiều features import reducer nhau | Hỏng hướng phụ thuộc và có thể tạo import cycle | Cross-feature chỉ dùng public APIs; compose ở tầng trên |
| Refactor compile pass nhưng danh sách đảo thứ tự | Thay `sortComparer`/map mà không test semantics | Contract tests cho ordering/field/empty/error |
| Response Alpha xuất hiện trong Beta | Reducer không guard request/scope | RequestId/session guard + Effect cancellation |
| User mới thấy row user cũ sau logout | Root Store/cache không reset | Reset/invalidate theo auth scope; backend authorization |
| `asReadonly()`/`readonly` vẫn bị mutate | Ép kiểu hoặc mutate nested object | Immutable reducer, không ép kiểu, cân nhắc freeze/copy |
| Public row vô tình lộ email | Map bằng spread record `{...order}` | Explicit mapping từng field cần hiển thị |
| Màn chi tiết báo 404 khi chưa load | `selectOrderById` null bị hiểu là “không tồn tại” | DetailVm có loading/error/notFound/ready |
| Sort tốn nhiều CPU | Projector trả array mới khi input quá rộng, nhiều data | Memoized selector, scope dependencies, pagination |
| Field private bị sửa sau khi public | Consumer dùng deep import ngoài quy ước | Lint/package exports/architecture review |
| `Store.selectSignal` không có trong version | NgRx Store trước v16 | Dùng `Store.select` hoặc bridge Angular tương thích |

### Checklist chẩn đoán một component phụ thuộc quá sâu

Khi thấy component import `AppState` hoặc `ordersFeature`, hãy làm lần lượt:

1. **Xác định câu hỏi thực tế:** component muốn “tổng đơn đang hoạt động”, “list rows” hay “chi tiết ID”?
2. **Tìm nguồn logic đang bị lặp:** có nhiều component cùng `Object.values(entities).filter(...).map(...)` không?
3. **Định nghĩa read model:** tên selector, trường kết quả, type, semantics idle/loading/error và scope.
4. **Chuyển mapping vào feature:** giữ adapter, feature key và raw DTO ở tầng nội bộ.
5. **Tạo public API nhỏ:** export selector + type, không export nguyên reducer/adapter.
6. **Đổi import consumer:** dùng public entrypoint và loại bỏ biểu thức root state.
7. **Kiểm thử trước refactor:** chụp behavior danh sách, sort, count, not-found và permission scope.
8. **Refactor internal state:** đổi array → EntityState hoặc cấu trúc cần thiết.
9. **Kiểm thử sau refactor:** public ViewModel giữ semantics, không chỉ compile được.
10. **Thêm guard tổ chức:** ngăn deep import quay lại trong PR sau.

**Một số việc không thuộc selector:** nếu test phát hiện GET cũ ghi vào workspace mới, lỗi có thể ở reducer/Effects, không phải ở public selector. Nếu backend gửi trường không được phép, lỗi chính ở data-access/auth boundary. Chẩn đoán đúng tầng tránh thêm workaround `if (vm.workspaceId !== ...)` rải rác vào các component mà state root vẫn sai.

## 23. Bài thực hành: đổi cấu trúc feature Orders mà không sửa dashboard

Giả sử ứng dụng Angular có ba màn hình:

- **Orders List**: hiển thị mã đơn, tiền tạm tính và trạng thái theo ngày tạo mới nhất.
- **Dashboard**: hiển thị số đơn đã phê duyệt hoặc đã giao (active orders).
- **Order Detail**: hiển thị summary của một `orderId` từ route; khi chưa tải cần hiện loading chứ không báo 404 giả.

Backend có API `GET /api/workspaces/:workspaceId/orders`. Sau một lần tải thành công, dữ liệu của workspace `'alpha'` là:

~~~json
[
  {
    "id": "o1",
    "orderCode": "DH-101",
    "customerEmail": "a@example.test",
    "amountVnd": 120000,
    "status": "approved",
    "createdAtIso": "2026-06-01T08:00:00.000Z",
    "version": 2
  },
  {
    "id": "o2",
    "orderCode": "DH-102",
    "customerEmail": "b@example.test",
    "amountVnd": 200000,
    "status": "draft",
    "createdAtIso": "2026-06-03T09:00:00.000Z",
    "version": 1
  },
  {
    "id": "o3",
    "orderCode": "DH-103",
    "customerEmail": "c@example.test",
    "amountVnd": 350000,
    "status": "shipped",
    "createdAtIso": "2026-06-02T10:00:00.000Z",
    "version": 5
  }
]
~~~

**Yêu cầu sản phẩm:**

- Danh sách sắp giảm dần theo `createdAtIso`, nếu timestamps có chuẩn ISO thống nhất như dữ liệu mẫu.
- Không xuất `customerEmail` hoặc `version` trong public `OrderRow` của danh sách.
- Active count tính đơn `approved` và `shipped`.
- Khi HTTP còn pending, hiển thị loading. Khi HTTP 200 trả `[]`, hiển thị empty. HTTP 503 là error.
- Đổi workspace/logout không cho UI mới thấy danh sách cũ.
- Team muốn thay state từ `{items: OrderRecord[]}` sang normalized Entity Adapter mà **không sửa Dashboard component**.
- Store sử dụng NgRx; UI có thể đọc bằng Observable hoặc Signal tùy phiên bản hỗ trợ.

### Phần A — Thiết kế public API

Hãy đề xuất tối thiểu ba public selectors có tên mang nghĩa nghiệp vụ. Với mỗi selector, ghi:

- Giá trị trả về (type/fields);
- Semantics của loading/ready/error;
- Vì sao không cần export `ordersFeature.selectEntities`;
- Consumer nào cần selector đó;
- Trường hợp nào cần thêm một selector mới thay vì tự deep import.

**Câu hỏi:** cần export `OrdersState` và `EntityAdapter<OrderRecord>` hay không? Vì sao?

### Phần B — Tính dữ liệu đúng

Với ba đơn ở trên:

1. Danh sách theo thứ tự `orderCode` nào?
2. `selectActiveOrderCount` trả số mấy?
3. Nếu chọn `orderId='o3'`, `selectSelectedOrderSummary` trả những trường nào?
4. Nếu chọn ID `'o999'` không có trong Store, reducer nên làm gì và selector có nên trả một object giả không?
5. `totalCount` trong `OrderListVm` đang là bao nhiêu khi GET trả toàn bộ ba đơn? Có thể giữ cách tính đó nếu backend chuyển sang pagination không?
6. Mảng ready rỗng khác gì với `idle` hoặc `error` có rows rỗng?
7. Vì sao không dùng `{...order}` trong `toOrderRow`?

### Phần C — Tránh stale data

Timeline:

| Thời điểm | Sự kiện |
|---|---|
| t=0 ms | Workspace Alpha, GET A với `requestId='a1'` pending |
| t=40 ms | User đổi workspace Beta, reducer reset |
| t=50 ms | GET B bắt đầu, `requestId='b1'` |
| t=90 ms | GET B trả danh sách Beta |
| t=130 ms | Một callback GET A cũ vẫn cố dispatch `Load Succeeded(a1)` |
| t=160 ms | User logout |
| t=190 ms | Một callback Beta khác trả muộn |

**Câu hỏi:**

1. Public selector có đủ để ngăn Load Succeeded(a1) ghi đè Beta không?
2. Reducer/Effect cần đảm bảo gì ở t=130 ms?
3. Sau logout, có thể chỉ unsubscribe UI rồi giữ Store cache không?
4. Nếu user đăng nhập lại cùng workspace Alpha, `workspaceId` đã đủ xác định phiên chưa?
5. Selector public có thể che field email khỏi widget, nhưng có thay thế backend authorization không?

### Phần D — Thực hành refactor

Một legacy component đang viết:

~~~typescript
const orders$ = store.select(
  (state: AppState) => state.orders.items
);
~~~

Hãy sửa thành:

~~~typescript
// Public selector giữ giao diện ổn định.
const vm$ = store.select(selectOrdersListVm);
~~~

Sau đó đổi reducer từ mảng sang Entity Adapter, giữ `vm$` và template đọc `vm.rows`. Chỉ sửa tầng state, private selectors, Effects/registration nếu cần; không làm component phụ thuộc `ids/entities`.

### Phần E — Kiểm thử cần nộp

1. Unit test `selectOrdersListVm` với ba OrderRecord, xác nhận đúng sort và fields public.
2. Unit test `isEmpty` chỉ true ở trạng thái ready rỗng.
3. Unit test `selectActiveOrderCount` trả giá trị hợp lệ.
4. Integration test reducer + Store: LoadRequested → LoadSucceeded và public selector cập nhật đúng.
5. Test Load Succeeded(a1) đến muộn khi workspace Beta đang hiện hành **không được thay state**.
6. Consumer test Dashboard dùng MockStore/public selector, không import reducer/adapter.
7. Kiểm tra đường import bằng linter hoặc review: Dashboard không được truy cập `orders.state` internals.
8. Nếu dùng NgRx v16+, test component đọc bằng `selectSignal`; nếu dùng version cũ, `Store.select` + `AsyncPipe`.
9. Test khi chưa đăng ký lazy feature: composition layer phải đảm bảo đúng scope trước khi dashboard đọc.
10. Bổ sung test không rò `customerEmail` qua public read model.

### Hướng dẫn tự đối chiếu

**Kết quả với dữ liệu mẫu:**

- Thứ tự danh sách: **DH-102**, **DH-103**, **DH-101** (ngày 03, 02, 01 tháng 06 năm 2026).
- Active count = **2** vì `o1` approved và `o3` shipped; `o2` draft không tính.
- Selected summary cho `o3`: `{id:'o3',title:'DH-103',amountVnd:350000,status:'shipped'}`. Không có `customerEmail`/`version`.
- ID `o999` không tồn tại: theo reducer ví dụ, action chọn ID này bị bỏ qua; public selector tiếp tục phản ánh selection trước đó. Nếu sản phẩm muốn chuyển thành “không chọn”, hãy đổi policy reducer rõ ràng và test, không tự bịa entity.
- `totalCount=3` vì ví dụ GET trả **toàn bộ**. Khi API phân trang server, count phải dựa vào metadata từ backend chứ không mặc định `rows.length`.
- `ready + []` nghĩa là server xác nhận không có đơn; `idle + []` nghĩa là chưa tải; `error + []` nghĩa là tải thất bại.
- Explicit mapping ngăn private fields tình cờ thoát ra từ `OrderRecord`.

**Timeline và quyền cập nhật:**

- Public selector không tự ngăn stale action; reducer phải từ chối `Load Succeeded(a1)` sau khi scope/request B thành active. Effect nên cancel GET cũ khi đổi workspace.
- Logout phải reset private Store/cache và ngừng theo dõi HTTP còn pending; chỉ unsubscribe widget chưa đủ.
- Cùng workspace nhưng khác phiên có thể cần `sessionEpoch`/auth identity. Backend vẫn xác thực quyền ở từng request.
- Đổi array → EntityState chỉ nên thay **internal representation**. Consumer dùng `selectOrdersListVm` sẽ không biết cách state được lưu.

**Tự đánh giá:** nếu bạn có thể thay đổi cấu trúc normalized state, giữ template Dashboard như cũ và giải thích chính xác vì sao selector không thay thế reducer guard/backend permission, bạn đã đạt mục tiêu kiến trúc của bài.

## 24. Checklist trước khi công khai một selector của feature

- [ ] Đã xác định consumer cần **thông tin nghiệp vụ nào**, thay vì xuất một field Store vì nó sẵn có?
- [ ] Public selector có tên phản ánh ý nghĩa (list, count, selected summary, status), không phản ánh `ids/entities`?
- [ ] Kiểu public `OrderRow`/`OrderListVm` không lộ `OrdersState`, `EntityState`, feature key hay adapter?
- [ ] `public-api.ts` dùng explicit exports, không `export *` toàn bộ folder internal?
- [ ] Components/feature khác import từ public entrypoint, không deep import reducer/adapter?
- [ ] Nếu cần composite selector đa feature, đã đặt dependency theo một chiều rõ ràng, tránh vòng?
- [ ] Các selector là hàm thuần, không gọi HTTP, dispatch, random hoặc time side effect?
- [ ] Derived state dùng `createSelector`/`computed`, không tạo writable copy đồng bộ hai chiều?
- [ ] Reducer cập nhật bất biến để memoization/equality phản ánh dữ liệu mới?
- [ ] Projector chỉ map public fields cần dùng, không spread raw record chứa dữ liệu không nên phơi?
- [ ] Với arrays/objects, đã tránh mutate reference lấy từ public selector?
- [ ] `idle/loading/ready/error` được giữ đúng nghĩa, empty chỉ là ready rỗng?
- [ ] Có hiểu `null` từ selector theo ID không luôn có nghĩa backend 404?
- [ ] Selector factory được tạo theo vòng đời hợp lý, không gọi vô hạn trong getter?
- [ ] Consumer dùng Observable với `AsyncPipe` hoặc Signal với `selectSignal` đúng NgRx version?
- [ ] Nếu dùng `toSignal`, đã quản lý injection context, initialValue/requireSync và subscription?
- [ ] Feature registration phù hợp scope của mọi consumer, kể cả dashboard và lazy routes?
- [ ] NgRx Effects quản lý GET/error/cancellation; selector không tự tạo request?
- [ ] Reducer có requestId/scope/session guard, không tin mọi response HTTP là current?
- [ ] Logout/đổi tenant xóa hoặc cô lập private state, không chỉ unsubscribe consumer?
- [ ] Backend vẫn kiểm tra quyền và giới hạn dữ liệu; read model không bị coi là hàng rào bảo mật?
- [ ] Refactor array → EntityState được bảo vệ bằng test semantics, ordering, count, error và privacy?
- [ ] Có MockStore/consumer test **chỉ phụ thuộc public selector** không?
- [ ] Lint/module boundary rules đã ngăn consumer quay lại deep import internal state?
- [ ] Các thay đổi hợp đồng đọc được version/review đúng, không đổi ngữ nghĩa âm thầm?

**Ghi nhớ:** NgRx selector không chỉ là cách rút dữ liệu từ một object lớn. Khi được dùng làm **ranh giới public của feature**, selector trở thành một hợp đồng đọc ổn định giữa nhóm sở hữu state và các màn hình tiêu thụ. Feature có thể đổi mảng thành Entity Adapter, bổ sung request IDs hay tổ chức reducer lại; consumer vẫn đọc `selectOrdersListVm`, `selectActiveOrderCount` và `selectSelectedOrderSummary` qua Observable hoặc Signal. **Giữ normalized state và quyền ghi ở bên trong; công khai đúng những read model mà bên ngoài cần.**

### Tài liệu tham khảo

- [NgRx — Selectors](https://ngrx.io/guide/store/selectors)
- [NgRx — Store](https://ngrx.io/guide/store)
- [NgRx — Reducers](https://ngrx.io/guide/store/reducers)
- [NgRx — Feature creators](https://ngrx.io/guide/store/feature-creators)
- [NgRx — Entity](https://ngrx.io/guide/entity)
- [NgRx — Entity Adapter](https://ngrx.io/guide/entity/adapter)
- [NgRx — Testing](https://ngrx.io/guide/store/testing)
- [NgRx — Effects](https://ngrx.io/guide/effects)
- [NgRx — Component Store](https://ngrx.io/guide/component-store)
- [NgRx — SignalStore](https://ngrx.io/guide/signals/signal-store)
- [Angular — Signals](https://angular.dev/guide/signals)
- [Angular — RxJS interop with Signals](https://angular.dev/ecosystem/rxjs-interop)
- [Angular — Reactive Forms](https://angular.dev/guide/forms/reactive-forms)
- [Angular — Router](https://angular.dev/guide/routing)
- [Angular — Dependency injection hierarchy](https://angular.dev/guide/di/hierarchical-dependency-injection)
- [Angular — HTTP requests](https://angular.dev/guide/http/making-requests)
- [Angular — HTTP testing](https://angular.dev/guide/http/testing)
- [RxJS — combineLatest](https://rxjs.dev/api/index/function/combineLatest)
- [RxJS — switchMap](https://rxjs.dev/api/operators/switchMap)










