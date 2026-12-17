# Lưu trạng thái tải hoặc lỗi theo từng entity

Một trang quản trị sản phẩm mở đồng thời hai thẻ: **P-101** đang yêu cầu dữ liệu chi tiết, còn **P-202** đã tải thành công. Trong lúc đó, người dùng thử tải lại P-101 nhưng API trả HTTP 503. Màn hình cần báo **“Không thể cập nhật P-101”** ngay trên thẻ P-101, trong khi P-202 vẫn hiển thị bình thường. Nếu thiết kế state chỉ có một biến `loading` và một biến `error` cho cả collection, lỗi của P-101 có thể làm tất cả thẻ trông như đã lỗi; spinner của P-101 có thể khiến P-202 mất dữ liệu.

NgRx Entity giúp quản lý tập đối tượng chuẩn hóa dưới dạng **`ids` và `entities`**. Tuy nhiên, `@ngrx/entity` **không mặc định tạo trạng thái request riêng cho từng bản ghi**. Để lưu “entity nào đang tải?”, “entity nào lỗi?”, “lỗi nào?”, “request nào còn hiệu lực?” và “dữ liệu cũ có được hiển thị khi refresh không?”, ta cần thiết kế metadata có **key theo entity ID**, cùng cơ chế tương quan request và phân vùng theo tài khoản.

Bài nằm trong chương **Entity state** của module **ANGULAR_REACTIVE_PROGRAMMING**, tập trung tổ chức trạng thái và luồng sự kiện trong Angular bằng **Signals, RxJS và NgRx**, kết hợp dữ liệu đồng bộ/bất đồng bộ, kiểm soát đăng ký, hủy yêu cầu cũ và kiểm thử các chuyển đổi trạng thái. Ở đây ta xây dựng một feature `products` với `EntityState<Product>` và `readById`, rồi nối action, reducer, selector, Effect, Angular template và kiểm thử thành một luồng hoàn chỉnh.

> **Lưu ý phiên bản:** ví dụ sử dụng API hiện đại `@ngrx/entity` (`createEntityAdapter`, `getSelectors`, `upsertOne`, `removeOne`), `@ngrx/store` (`createActionGroup`, `createReducer`, `createFeature`, `createSelector`), `@ngrx/effects` và Angular standalone. Khi tích hợp dự án cần đối chiếu versions `@angular/*`, `@ngrx/*` và RxJS thực cài. Mã sản phẩm, đơn giá, revisions, trạng thái HTTP đều là dữ kiện **minh họa**; các endpoint giả định `/api/products/:id` phải được backend xác thực và phân quyền.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt **entity data**, **metadata tải/lỗi theo ID**, **trạng thái tải collection** và **trạng thái mutation theo ID**.
2. Giải thích vì sao một `loading: boolean` hoặc `error: string` ở root feature không diễn đạt được nhiều request độc lập.
3. Mở rộng `EntityState<Product>` bằng `readById: Record<ProductId, ReadMeta>` mà không đưa transient HTTP status vào đối tượng domain một cách máy móc.
4. Thiết kế status `idle/loading/success/error`, phân biệt **chưa tải**, **đang tải lần đầu**, **đang refresh**, **thành công rỗng/không tồn tại**, **lỗi tạm thời** và **không còn quyền**.
5. Sử dụng `productId`, `requestId`, `scopeKey` và `generation` để ngăn response đến muộn hoặc khác phiên ghi đè state.
6. Kết hợp `createEntityAdapter`, `createReducer` và `createFeature` để cập nhật collection bất biến, giữ metadata đúng entity.
7. Viết Effect cho phép nhiều ID tải đồng thời, hủy yêu cầu cũ **đúng ID** mà không hủy request của ID khác.
8. Không dùng `switchMap` trên toàn bộ action load nếu nghiệp vụ cần tải đồng thời nhiều entity.
9. Xây selector factory theo product ID, dẫn xuất view model có `isInitialLoading`, `isRefreshing`, `showStaleWarning` và `canRetry`.
10. Phân biệt lỗi HTTP 503 với 404/403 khi quyết định giữ hay xóa entity cached.
11. Xử lý cache freshness, delete/mutation, logout, scope và giới hạn bộ nhớ của `readById`.
12. Viết unit/integration tests cho response A/B đảo thứ tự, lỗi cục bộ, đồng thời nhiều ID, refresh, security boundary và cleanup.

## 2. Một cờ loading cho cả collection làm sai điều gì?

Giả sử hai thẻ có tiến trình:

```text
T0: P-101 chưa tải                 P-202 chưa tải
T1: GET P-101 bắt đầu             GET P-202 bắt đầu
T2: P-202 thành công              P-101 còn pending
T3: P-101 lỗi HTTP 503            P-202 vẫn có data
T4: User nhấn Thử lại P-101       P-202 không được reload
```

State thiết kế kém:

```ts
interface BadProductsState {
  products: Product[];
  loading: boolean;
  error: string | null;
}
```

Ở T2, đặt `loading=false` vì P-202 vừa trả có thể che mất spinner P-101. Nếu chờ cả hai request mới `loading=false`, P-202 đã có dữ liệu vẫn bị coi là đang tải. Ở T3, `error='HTTP 503'` không biết thuộc sản phẩm nào. Cách này chỉ phù hợp với một **operation collection duy nhất có lifecycle thống nhất**, chẳng hạn “tải toàn bộ bảng”.

Thiết kế đúng cho nhiều request độc lập:

```ts
interface ReadMeta {
  status: 'loading' | 'success' | 'error';
  requestId: string | null;
  errorCode: ReadErrorCode | null;
  lastSucceededAtMs: number | null;
}

interface ProductsFeatureState extends EntityState<Product> {
  // Mỗi ID có một lifecycle độc lập.
  readById: Record<string, ReadMeta>;
}
```

Ví dụ T3:

```json
{
  "ids": ["P-202"],
  "entities": {
    "P-202": {
      "id": "P-202",
      "name": "Sách RxJS",
      "priceVnd": 230000,
      "stock": 5,
      "revision": 4
    }
  },
  "readById": {
    "P-101": {
      "status": "error",
      "requestId": null,
      "errorCode": "server",
      "lastSucceededAtMs": null
    },
    "P-202": {
      "status": "success",
      "requestId": null,
      "errorCode": null,
      "lastSucceededAtMs": 1700000000000
    }
  }
}
```

Không có entry `readById['P-303']` nghĩa là **chưa có lifecycle GET riêng của P-303 trong scope hiện tại**; đó không tự động có nghĩa P-303 không tồn tại trên server.

### 2.1. Cần tách ít nhất ba loại operation

| Trạng thái | Đại diện | Key hợp lý | Ví dụ |
| --- | --- | --- | --- |
| `listStatus` | GET collection/trang/filter | Query key hoặc request ID collection | `GET /api/products?page=2` |
| `readById` | GET chi tiết một entity | Product ID + auth scope | `GET /api/products/P-101` |
| `writeById` | Save/delete/update entity | Product ID + command ID | `PATCH /api/products/P-101` |

Không dùng một `loading` cho cả ba vì request list thành công không có nghĩa mọi detail đã tải; một lệnh save thất bại cũng không nhất thiết làm lại GET detail thành công trở thành lỗi. Nếu có nhiều kiểu operation cùng lúc trên một entity, dùng metadata khác nhau hoặc state machine đủ rõ thay vì một status đơn lẻ.

### 2.2. Từ “chưa có entity” không suy ra lỗi 404

Không có `entities['P-101']` có thể do:

- Chưa từng yêu cầu dữ liệu.
- Đang GET lần đầu.
- GET lỗi mạng.
- Chưa có quyền xem.
- Server xác nhận 404.
- Collection mới chỉ tải một trang và chưa chứa P-101.
- Vừa đổi tài khoản, Store đã clear dữ liệu cũ.

Vì vậy, selector cần **cả entity và metadata lifecycle**, không chỉ kiểm tra `product ? 'success' : 'not_found'`.

## 3. Thiết kế state chuẩn hóa + metadata theo ID

### 3.1. TypeScript model

```ts
// products.models.ts
import { EntityState } from '@ngrx/entity';

export type ProductId = string;

export interface Product {
  readonly id: ProductId;
  readonly name: string;
  readonly priceVnd: number;
  readonly stock: number;
  // Số phiên bản tăng đơn điệu từ cùng một backend domain,
  // chỉ dùng so sánh nếu server cam kết hợp đồng này.
  readonly revision: number;
}

export type ReadStatus = 'idle' | 'loading' | 'success' | 'error';

export type ReadErrorCode =
  | 'network'
  | 'server'
  | 'not_found'
  | 'forbidden'
  | 'invalid_response'
  | 'stale_response';

export interface ReadMeta {
  readonly status: Exclude<ReadStatus, 'idle'>;
  readonly requestId: string | null;
  readonly errorCode: ReadErrorCode | null;
  // Timestamp do nguồn bên ngoài truyền vào action,
  // không được gọi Date.now() bên trong reducer.
  readonly lastSucceededAtMs: number | null;
}

export interface ProductsFeatureState extends EntityState<Product> {
  readonly scopeKey: string | null;
  readonly generation: number;
  readonly readById: Readonly<Record<ProductId, ReadMeta>>;
}

export interface ProductDetailVm {
  readonly id: ProductId;
  readonly product: Product | null;
  readonly status: ReadStatus | 'signedOut';
  readonly errorCode: ReadErrorCode | null;
  readonly isInitialLoading: boolean;
  readonly isRefreshing: boolean;
  readonly showStaleWarning: boolean;
  readonly showNotFound: boolean;
  readonly canRetry: boolean;
  readonly lastSucceededAtMs: number | null;
}
```

### 3.2. Vì sao không thêm `loading` và `error` vào mỗi `Product`?

Một entity `Product` thường đại diện dữ liệu **nghiệp vụ từ backend**. Lỗi GET hoặc spinner không phải thuộc tính bền vững của sản phẩm, và có thể khác giữa hai consumer đang tải cùng sản phẩm. Tách:

```text
products
├── ids:         ['P-101', 'P-202']
├── entities:    { 'P-101': Product, 'P-202': Product }
├── readById:    { 'P-101': ReadMeta, 'P-202': ReadMeta }
├── scopeKey:    'ACCOUNT-A/TENANT-1'
└── generation:  3
```

Tách metadata còn giúp reducer dùng adapter chuẩn cho CRUD. Nếu có `writeById`, thêm map tương tự nhưng **khác ngữ nghĩa** (mục 15).

### 3.3. Có phải lúc nào cũng lưu entry “idle” cho từng ID?

Không. Trong demo, **thiếu key** tương đương `status='idle'`. Cách này tránh tạo hàng nghìn entry idle khi tải danh sách ID nhưng chưa hề mở chi tiết. Nếu nghiệp vụ cần biết riêng “đã từng truy cập nhưng bị evict” hoặc “chưa từng request”, cần thêm metadata khác có nguồn rõ; không suy từ object không tồn tại.

### 3.4. Có dữ liệu cached không đồng nghĩa detail đã tải

Một API danh sách có thể trả `ProductSummary` thiếu trường chi tiết. `entities['P-101']` có object summary không có nghĩa detail GET đã thành công. Trong code demo, mọi `Product` đều có contract đầy đủ; production nên tách `ProductSummary`/`ProductDetail` hoặc lưu cờ completeness theo endpoint/version. Đừng `upsertOne` một object summary “thiếu field” lên entity detail rồi tưởng nó là partial update an toàn: **`upsertOne` không phải API partial update**.

## 4. Bộ dữ kiện chạy xuyên suốt

Hệ thống quản trị giả lập có user A, tenant T1 và một SPA runtime:

| Thuộc tính | Giá trị |
| --- | --- |
| `scopeKey` | `ACCOUNT-A/TENANT-1` |
| `generation` | `3` |
| P-101 | “Angular Signals”, 150.000 VND, stock 8, revision 5 |
| P-202 | “Sách RxJS”, 230.000 VND, stock 5, revision 4 |
| P-303 | “NgRx Entity”, 180.000 VND, stock 2, revision 7 |
| Khi server cập nhật P-202 | revision 5, stock 4, giá vẫn 230.000 VND |
| Khi user B login | `scopeKey='ACCOUNT-B/TENANT-1'`, generation 5 |
| Quy tắc thời gian mẫu | Metadata có timestamp để thử TTL 60 giây |

Đây là **những record độc lập**; không gộp kết quả ba GET thành một thao tác collection. Dù một màn hình hiển thị nhiều thẻ, mỗi ID có thể loading/success/error riêng.

Ví dụ timeline:

```mermaid
sequenceDiagram
    participant UI as UI ba thẻ
    participant E as NgRx Effect
    participant A as API
    participant S as Store / reducer
    UI->>S: Load Requested(P-101,A)
    UI->>S: Load Requested(P-202,B)
    S->>E: Actions A rồi B
    E->>A: GET /P-101
    E->>A: GET /P-202
    A-->>E: P-202 thành công trước
    E->>S: Load Succeeded(P-202,B)
    S-->>UI: P-202 success, P-101 vẫn loading
    A-->>E: P-101 HTTP 503
    E->>S: Load Failed(P-101,A,server)
    S-->>UI: P-101 error, P-202 giữ success
```

### 4.1. Cách hiểu status khi refresh

Nếu P-202 **đã có entity** và user nhấn Refresh, đặt `readById['P-202'].status='loading'` nhưng **giữ entities['P-202']**. UI lúc ấy có thể hiển thị sản phẩm cũ với nhãn “Đang cập nhật”, thay vì xóa toàn bộ card. Khi GET 503, giữ data cũ với cảnh báo stale; khi GET 404/403, policy demo sẽ xóa data khỏi entity collection để tránh tiếp tục hiển thị dữ liệu không hợp lệ.

## 5. NgRx Entity adapter và initial state

`@ngrx/entity` cung cấp `createEntityAdapter`, các method như `addOne`, `setOne`, `setAll`, `updateOne`, `upsertOne`, `removeOne` và selector helpers. Chúng giúp thao tác **`ids/entities` bất biến**; không tự thiết kế state machine network theo ID.

```ts
// products.adapter.ts
import { createEntityAdapter } from '@ngrx/entity';
import {
  Product,
  ProductsFeatureState
} from './products.models';

export const productsAdapter = createEntityAdapter<Product>({
  selectId: product => product.id,
  // Không sort ids ở adapter vì demo sắp xếp ở view layer.
  sortComparer: false
});

export const initialProductsState: ProductsFeatureState =
  productsAdapter.getInitialState({
    scopeKey: null,
    generation: 0,
    readById: {}
  });
```

**Vì sao `sortComparer:false`?** Bài tập trung tải từng ID; sắp xếp danh sách có thể khác tùy màn hình/filter. Nếu đặt comparer, adapter duy trì thứ tự `ids` theo comparator khi CRUD, có chi phí và hợp đồng riêng. Không coi `ids` luôn là thứ tự phù hợp với mọi màn hình.

### 5.1. Phân biệt các adapter methods

| Method | Hành vi về entity | Khi dùng |
| --- | --- | --- |
| `addOne(product,state)` | Thêm nếu ID chưa có | Thêm entity mới, không muốn ghi đè |
| `setOne(product,state)` | Thêm hoặc thay entity theo ID | Nhận snapshot đầy đủ authoritative |
| `upsertOne(product,state)` | Thêm hoặc cập nhật entity | Đồng bộ snapshot đầy đủ từ GET thành công |
| `updateOne({id,changes},state)` | Partial update entity hiện có | Mutation trả một số field theo contract |
| `removeOne(id,state)` | Loại entity khỏi `ids/entities` | Delete, 404/403 có policy clear cached |
| `setAll(products,state)` | Thay toàn bộ collection | GET tập đầy đủ thuộc đúng scope |
| `getSelectors(...)` | Tạo selector `ids/entities/all/total` | Đọc dữ liệu chuẩn hóa |

Theo tài liệu NgRx Entity, `upsertOne` **không hỗ trợ partial update theo nghĩa của `Update<T>`**; dùng `updateOne({id,changes})` hoặc tạo snapshot đủ contract để tránh làm mất field.

## 6. Action: sự kiện cho từng ID và từng request

Khi có request đồng thời, action cần mang **ID entity**, **ID request**, **scope** và **session generation**. TypeScript payload giúp không dispatch nhầm `Load Failed` cho ID khác.

```ts
// products.actions.ts
import {
  createActionGroup,
  props
} from '@ngrx/store';
import {
  Product,
  ProductId,
  ReadErrorCode
} from './products.models';

export const SessionActions = createActionGroup({
  source: 'Session',
  events: {
    'Changed': props<{
      scopeKey: string | null;
      generation: number;
    }>()
  }
});

export const ProductPageActions = createActionGroup({
  source: 'Product Page',
  events: {
    'Load Requested': props<{
      productId: ProductId;
      requestId: string;
      scopeKey: string;
      generation: number;
    }>()
  }
});

export const ProductApiActions = createActionGroup({
  source: 'Product API',
  events: {
    'Load Succeeded': props<{
      productId: ProductId;
      requestId: string;
      scopeKey: string;
      generation: number;
      product: Product;
      succeededAtMs: number;
    }>(),
    'Load Failed': props<{
      productId: ProductId;
      requestId: string;
      scopeKey: string;
      generation: number;
      errorCode: ReadErrorCode;
    }>()
  }
});
```

### 6.1. Hai request tới cùng một ID

```text
Load Requested(P-101,A)       -> readById[P-101].requestId = A
Load Requested(P-101,C)       -> readById[P-101].requestId = C
Load Succeeded(P-101,A) muộn -> bỏ vì activeRequestId hiện hành là C
Load Succeeded(P-101,C)      -> chấp nhận
```

Không đủ nếu outcome chỉ có `productId`. Phải nhận diện **request nào còn được phép cập nhật** entity P-101. Khi hai ID khác nhau load đồng thời, P-202 không bị `requestId` của P-101 đụng tới.

### 6.2. Scope là correlation, không phải quyền truy cập

`scopeKey` và `generation` phải đến từ **auth coordinator đáng tin**, không được gửi từ query param như một chứng cứ “đã được quyền”. Backend luôn kiểm tra token/session/authorization của HTTP. Nếu user A logout rồi B login, action thành công của A phải không được ghi vào state của B, dù cả hai xem cùng URL sản phẩm.

### 6.3. Timestamp phải đến từ ngoài reducer

`succeededAtMs` là mốc ghi nhận từ effect/clock service **khi nhận response**, không phải `Date.now()` bên trong reducer. Nhờ vậy cùng state/action cho cùng state kế tiếp; TTL quyết định theo clock được inject ở consumer/Effect, không làm selector tự đổi vì thời gian trôi mà không có Store action.

## 7. Reducer helper: so khớp request và chuẩn hóa lỗi

Các reducer cần cùng một điều kiện guard. Ta tách thành hàm thuần để code chính không phải lặp quá nhiều.

```ts
// products.reducer.ts
import { createReducer, on } from '@ngrx/store';
import {
  ProductApiActions,
  ProductPageActions,
  SessionActions
} from './products.actions';
import {
  Product,
  ProductId,
  ProductsFeatureState,
  ReadErrorCode,
  ReadMeta
} from './products.models';
import {
  productsAdapter,
  initialProductsState
} from './products.adapter';

const VALID_ID = /^[A-Za-z0-9][A-Za-z0-9_-]{0,63}$/;

function isCurrentRequest(
  state: ProductsFeatureState,
  args: {
    productId: ProductId;
    requestId: string;
    scopeKey: string;
    generation: number;
  }
): boolean {
  const meta = state.readById[args.productId];

  return state.scopeKey !== null &&
    state.scopeKey === args.scopeKey &&
    state.generation === args.generation &&
    meta?.status === 'loading' &&
    meta.requestId === args.requestId;
}

function errorForId(
  state: ProductsFeatureState,
  productId: ProductId,
  errorCode: ReadErrorCode
): ProductsFeatureState {
  const previous = state.readById[productId];

  // Lỗi quyền/404 trong demo làm dữ liệu cached không còn hiển thị.
  const next =
    errorCode === 'not_found' || errorCode === 'forbidden'
      ? productsAdapter.removeOne(productId, state)
      : state;

  return {
    ...next,
    readById: {
      ...next.readById,
      [productId]: {
        status: 'error',
        requestId: null,
        errorCode,
        lastSucceededAtMs: previous?.lastSucceededAtMs ?? null
      }
    }
  };
}

function hasValidProductShape(product: Product): boolean {
  return VALID_ID.test(product.id) &&
    typeof product.name === 'string' &&
    product.name.length > 0 &&
    Number.isSafeInteger(product.priceVnd) &&
    product.priceVnd >= 0 &&
    Number.isSafeInteger(product.stock) &&
    product.stock >= 0 &&
    Number.isSafeInteger(product.revision) &&
    product.revision >= 0;
}
```

**Vì sao giữ `lastSucceededAtMs` sau lỗi?** Nó giúp UI phân biệt data cũ có dấu thời gian với một request chưa từng thành công. Sau 403/404, entity đã bị xóa theo policy, timestamp cũ chỉ mang nghĩa lịch sử request; **không** cho phép UI dùng timestamp ấy để tự hiển thị data private.

**Giới hạn validation:** TypeScript `Product` không phải kiểm tra runtime JSON. Trong production, adapter API cần parse `unknown` trước khi phát action. Guard của reducer là lớp phòng thủ bổ sung; không dùng nó để thay toàn bộ input validation ở network boundary.

## 8. Reducer hoàn chỉnh: lifecycle chỉ thay đổi ID liên quan

```ts
// products.reducer.ts — tiếp nối helper mục 7
export const productsReducer = createReducer(
  initialProductsState,

  on(
    SessionActions.changed,
    (_state, { scopeKey, generation }): ProductsFeatureState =>
      productsAdapter.removeAll({
        ...initialProductsState,
        scopeKey,
        generation
      })
  ),

  on(
    ProductPageActions.loadRequested,
    (
      state,
      { productId, requestId, scopeKey, generation }
    ): ProductsFeatureState => {
      if (
        !VALID_ID.test(productId) ||
        requestId.length === 0 ||
        scopeKey !== state.scopeKey ||
        generation !== state.generation ||
        state.scopeKey === null
      ) {
        return state;
      }

      const previous = state.readById[productId];

      return {
        ...state,
        // Cố ý GIỮ entity cached khi refresh.
        readById: {
          ...state.readById,
          [productId]: {
            status: 'loading',
            requestId,
            errorCode: null,
            lastSucceededAtMs:
              previous?.lastSucceededAtMs ?? null
          }
        }
      };
    }
  ),

  on(
    ProductApiActions.loadSucceeded,
    (
      state,
      {
        productId,
        requestId,
        scopeKey,
        generation,
        product,
        succeededAtMs
      }
    ): ProductsFeatureState => {
      if (!isCurrentRequest(state, {
        productId,
        requestId,
        scopeKey,
        generation
      })) {
        return state;
      }

      if (
        product.id !== productId ||
        !hasValidProductShape(product) ||
        !Number.isSafeInteger(succeededAtMs) ||
        succeededAtMs < 0
      ) {
        return errorForId(state, productId, 'invalid_response');
      }

      const old = state.entities[productId];

      // Chỉ dùng guard này khi backend cam kết revision
      // đơn điệu và so sánh được cho cùng product.
      if (old && product.revision < old.revision) {
        return errorForId(state, productId, 'stale_response');
      }

      const next = productsAdapter.upsertOne(product, state);

      return {
        ...next,
        readById: {
          ...next.readById,
          [productId]: {
            status: 'success',
            requestId: null,
            errorCode: null,
            lastSucceededAtMs: succeededAtMs
          }
        }
      };
    }
  ),

  on(
    ProductApiActions.loadFailed,
    (
      state,
      {
        productId,
        requestId,
        scopeKey,
        generation,
        errorCode
      }
    ): ProductsFeatureState => {
      if (!isCurrentRequest(state, {
        productId,
        requestId,
        scopeKey,
        generation
      })) {
        return state;
      }

      return errorForId(state, productId, errorCode);
    }
  )
);
```

### 8.1. Vì sao `loadRequested` không xóa P-101?

Một lần **refresh** khác lần tải đầu. Khi P-101 đang refresh:

```text
entities[P-101]   = bản cũ revision 5
readById[P-101]   = {status:'loading',requestId:'R2',lastSucceededAtMs:...}
selector           = có product + isRefreshing=true
```

Nếu response mới thành công, adapter thay entity bằng snapshot mới và metadata thành success. Nếu mạng lỗi 503, metadata error nhưng entity cũ vẫn còn để UI hiển thị dưới nhãn **“Dữ liệu cũ; cập nhật thất bại”**. Không hiển thị nó như giá/tồn kho chắc chắn còn đúng.

### 8.2. 404/403 được xử lý khác mạng lỗi

Demo chọn:

- `network`, `server`: giữ cached entity, báo refresh thất bại.
- `not_found`: removeOne entity; màn hình thông báo không tìm thấy.
- `forbidden`: removeOne entity để không tiếp tục hiển thị dữ liệu đã bị từ chối quyền.
- `invalid_response`, `stale_response`: giữ cached entity nhưng báo lỗi, tránh ghi dữ liệu sai/lùi revision.

404 không mặc định có nghĩa “sản phẩm đã xóa vĩnh viễn”; một số backend trả 404 để che sự tồn tại khi user không có quyền. Phải thống nhất UX/policy với backend và **không suy quyền từ status client**.

### 8.3. Vì sao chỉ dùng `upsertOne` sau khi kiểm tra ID?

Nếu action `Load Succeeded(P-101,A,{id:'P-202',...})` bị chấp nhận, adapter có thể cập nhật nhầm P-202. Guard `product.id===productId` và validate response giúp buộc dữ kiện đúng endpoint/ID. Với multi-source events, cần thêm revision và scope guard như code.

### 8.4. Vì sao `removeAll` khi session đổi?

Root NgRx Store có thể tồn tại qua logout/login cùng SPA runtime. Reset cả `entities` và `readById` bảo đảm không để error metadata/cached product của user A hiển thị khi user B mở cùng ID. Adapter `removeAll` xử lý collection; truyền state có `readById:{}` để reset metadata khác cùng lúc.

**Điểm cần nhớ:** reducer reset **không tự hủy GET** đã chạy trong Effect. Bài sẽ thực hiện cả hai ở phần Effect và kiểm thử cả outcome muộn.

## 9. Selector: ghép entity và metadata theo đúng ID

`createFeature` cung cấp selector cho state feature; adapter `getSelectors` cung cấp `selectIds`, `selectEntities`, `selectAll`, `selectTotal`. Ta tạo một selector factory cho mỗi ID cần hiển thị.

```ts
// products.selectors.ts
import { createFeature, createSelector } from '@ngrx/store';
import { ProductDetailVm } from './products.models';
import { productsReducer } from './products.reducer';
import { productsAdapter } from './products.adapter';

export const productsFeature = createFeature({
  name: 'products',
  reducer: productsReducer
});

export const {
  selectIds: selectProductIds,
  selectEntities: selectProductEntities,
  selectAll: selectAllProducts,
  selectTotal: selectProductTotal
} = productsAdapter.getSelectors(
  productsFeature.selectProductsState
);

export const selectProductDetailVm = (id: string) =>
  createSelector(
    productsFeature.selectProductsState,
    (state): ProductDetailVm => {
      const signedOut = state.scopeKey === null;
      const meta = state.readById[id];
      const product = signedOut ? null : (state.entities[id] ?? null);

      const status = signedOut
        ? 'signedOut' as const
        : meta?.status ?? 'idle' as const;

      const errorCode = signedOut
        ? null
        : meta?.errorCode ?? null;

      const isInitialLoading =
        status === 'loading' && product === null;

      const isRefreshing =
        status === 'loading' && product !== null;

      const showStaleWarning =
        status === 'error' &&
        product !== null &&
        (
          errorCode === 'network' ||
          errorCode === 'server' ||
          errorCode === 'invalid_response' ||
          errorCode === 'stale_response'
        );

      return {
        id,
        product,
        status,
        errorCode,
        isInitialLoading,
        isRefreshing,
        showStaleWarning,
        showNotFound:
          status === 'error' && errorCode === 'not_found',
        canRetry:
          !signedOut &&
          status !== 'loading' &&
          errorCode !== 'forbidden',
        lastSucceededAtMs:
          signedOut ? null : meta?.lastSucceededAtMs ?? null
      };
    }
  );
```

### 9.1. Một ID không có metadata là `idle`

Nếu `entities[id]` có data từ collection nhưng `readById[id]` chưa có entry, VM có thể chứa product và `status='idle'`: product là **cached/hydrated data**, còn detail read chưa được xác nhận thành công. UI có thể hiển thị snippet với nhãn phù hợp và cho user yêu cầu GET detail.

### 9.2. Đổi status P-101 có làm P-202 mất data không?

Reducer chỉ thay `readById['P-101']`; `entities['P-202']` vẫn được giữ. Vì `selectProductDetailVm('P-202')` ở code dùng **toàn bộ feature state** làm một input, projector cho P-202 **có thể chạy lại** mỗi lần P-101 đổi. Điều đó không làm mất data, nhưng có thể tạo object VM mới không cần thiết.

Để tối ưu màn hình nhiều thẻ, tạo selector nhỏ theo ID:

```ts
export const selectProductRecord = (id: string) =>
  createSelector(
    productsFeature.selectEntities,
    entities => entities[id] ?? null
  );

export const selectProductReadMeta = (id: string) =>
  createSelector(
    productsFeature.selectReadById,
    readById => readById[id] ?? null
  );
```

**Nhưng lưu ý:** khi `readById` map được copy bất biến mỗi lần cập nhật ID khác, `selectProductReadMeta('P-202')` vẫn phải chạy projector vì input dictionary reference đổi; projector có thể trả **cùng ReadMeta object P-202**, giúp selector VM downstream bớt chạy nếu cấu trúc từ các selector nhỏ. Muốn tối ưu thực sự, viết composition từ **product record**, **read meta của ID**, **scope/generation**, thay vì chọn whole feature state.

### 9.3. Selector factory phải có owner

`selectProductDetailVm(id)` tạo một memoized selector instance. Đừng gọi factory từ template mỗi change detection hoặc lưu một `Map` vô hạn cho mọi ID từng truy cập. Trong trang detail, tạo khi ID ổn định; khi route `:id` đổi, dùng nguồn param reactive và `switchMap` sang `store.select(selectProductDetailVm(id))`. Với màn hình bảng lớn, pass row VM từ parent hoặc kiểm soát cache factory theo vòng đời/giới hạn.

### 9.4. Memoization không phải HTTP cache

`createSelector` ghi nhớ output của projector theo input reference; nó **không có TTL**, không phát request, không tự xóa dữ liệu private, không kiểm tra authorization. Cần tách:

- Entity cache trong Store: dữ liệu `entities[id]`.
- Per-entity request metadata: `readById[id]`.
- Selector memoization: tránh tính lại VM không cần thiết.
- HTTP caching: policy riêng theo query, scope, freshness, invalidation.

## 10. API adapter: chuẩn hóa lỗi và validate product runtime

`HttpClient.get<Product>(...)` là khai báo TypeScript, **không phải runtime schema validation**. Trong ví dụ, parse JSON `unknown` trước khi phát outcome action.

```ts
// products.api.ts
import { Injectable, inject } from '@angular/core';
import {
  HttpClient,
  HttpErrorResponse
} from '@angular/common/http';
import { map, Observable } from 'rxjs';
import {
  Product,
  ReadErrorCode
} from './products.models';

export function parseProduct(
  raw: unknown,
  expectedId: string
): Product {
  if (raw === null || typeof raw !== 'object') {
    throw new Error('invalid_response');
  }

  const r = raw as Record<string, unknown>;

  if (
    r['id'] !== expectedId ||
    typeof r['name'] !== 'string' ||
    r['name'].length === 0 ||
    typeof r['priceVnd'] !== 'number' ||
    !Number.isSafeInteger(r['priceVnd']) ||
    r['priceVnd'] < 0 ||
    typeof r['stock'] !== 'number' ||
    !Number.isSafeInteger(r['stock']) ||
    r['stock'] < 0 ||
    typeof r['revision'] !== 'number' ||
    !Number.isSafeInteger(r['revision']) ||
    r['revision'] < 0
  ) {
    throw new Error('invalid_response');
  }

  return {
    id: expectedId,
    name: r['name'],
    priceVnd: r['priceVnd'],
    stock: r['stock'],
    revision: r['revision']
  };
}

@Injectable({ providedIn: 'root' })
export class ProductsApi {
  private readonly http = inject(HttpClient);

  getById(productId: string): Observable<Product> {
    return this.http.get<unknown>(
      '/api/products/' + encodeURIComponent(productId)
    ).pipe(
      map(raw => parseProduct(raw, productId))
    );
  }
}

export function classifyProductError(
  error: unknown
): ReadErrorCode {
  if (
    error instanceof Error &&
    error.message === 'invalid_response'
  ) {
    return 'invalid_response';
  }

  if (error instanceof HttpErrorResponse) {
    if (error.status === 0) return 'network';
    if (error.status === 404) return 'not_found';
    if (error.status === 403) return 'forbidden';
    return 'server';
  }

  return 'server';
}
```

### 10.1. Không đưa raw `HttpErrorResponse` vào Store

HTTP error có thể chứa URL, headers hoặc body với chi tiết kỹ thuật/riêng tư. Action nên mang **mã lỗi an toàn** và correlation metadata; UI dùng selector để hiển thị thông báo tương ứng. Log chi tiết, nếu được phép, phải theo chính sách bảo mật/telemetry riêng.

### 10.2. 404 và 403 có thể là policy của backend

Server có thể trả 404 cho tài nguyên bị xóa hoặc để che một tài nguyên mà caller không có quyền; 403 có thể lộ rằng resource tồn tại nếu endpoint có chính sách khác. Client không tự quyết định quyền dựa vào ID trong URL. `errorCode` ở reducer chỉ phục vụ state/view, backend mới là nguồn quyết định authorization.

### 10.3. Đừng lưu dữ liệu sai contract rồi đợi selector chữa

Nếu JSON chỉ có `{id:'P-101',name:'...'}`, adapter `upsertOne` với type cast có thể đưa entity thiếu giá/stock vào Store. Validator nên từ chối hoặc dùng model `ProductSummary` khác và adapter phù hợp. Không nhồi một partial response vào model đầy đủ chỉ để tránh lỗi TypeScript.

## 11. Effect: nhiều ID tải đồng thời nhưng không hủy nhầm

Một lỗi thường gặp là đặt `switchMap` trực tiếp sau `ofType(Load Requested)` cho toàn bộ collection:

```ts
// PHẢN VÍ DỤ khi P-101 và P-202 cần GET đồng thời:
actions$.pipe(
  ofType(ProductPageActions.loadRequested),
  switchMap(action => api.getById(action.productId))
);
```

Action P-202 tới sau sẽ làm `switchMap` **unsubscribe GET P-101**, dù P-101 và P-202 là hai entity độc lập. `exhaustMap` toàn cục cũng không phù hợp vì có thể bỏ request P-202 đang chờ mở; `concatMap` toàn cục ép P-202 đợi P-101 hoàn tất, dù hai request không phụ thuộc nhau.

**Chính sách của bài:** các ID khác nhau tải đồng thời; với **cùng ID**, request mới thay request cũ; đổi session hủy tất cả request private; reducer vẫn guard kết quả theo ID, request, scope và generation.

### 11.1. Clock injectable: timestamp không tạo trong reducer

```ts
// products.clock.ts
import { Injectable } from '@angular/core';

@Injectable({ providedIn: 'root' })
export class ProductsClock {
  nowMs(): number {
    return Date.now();
  }
}
```

Effect gọi `clock.nowMs()` sau khi GET thành công, truyền timestamp qua action. Trong test dùng fake clock. Không đưa `Date.now()` vào reducer/selector vì cần tính xác định và hiểu rõ khi nào freshness được kiểm tra.

### 11.2. Effect có latest-only theo từng ID

```ts
// products.effects.ts
import { Injectable, inject } from '@angular/core';
import { Actions, createEffect, ofType } from '@ngrx/effects';
import { concatLatestFrom } from '@ngrx/operators';
import { Store } from '@ngrx/store';
import {
  EMPTY,
  catchError,
  filter,
  map,
  mergeMap,
  of,
  takeUntil
} from 'rxjs';
import {
  ProductApiActions,
  ProductPageActions,
  SessionActions
} from './products.actions';
import {
  ProductsApi,
  classifyProductError
} from './products.api';
import { productsFeature } from './products.selectors';
import { ProductsClock } from './products.clock';

@Injectable()
export class ProductsEffects {
  private readonly actions$ = inject(Actions);
  private readonly store = inject(Store);
  private readonly api = inject(ProductsApi);
  private readonly clock = inject(ProductsClock);

  readonly loadOne$ = createEffect(() =>
    this.actions$.pipe(
      ofType(ProductPageActions.loadRequested),

      // Effect đọc action sau khi reducer đã cập nhật Store.
      concatLatestFrom(() =>
        this.store.select(productsFeature.selectProductsState)
      ),

      // Merge cho phép P-101 và P-202 chạy đồng thời.
      mergeMap(([action, feature]) => {
        const meta = feature.readById[action.productId];

        // Bỏ request không thuộc scope hiện hành hoặc
        // đã bị reducer từ chối.
        if (
          feature.scopeKey !== action.scopeKey ||
          feature.generation !== action.generation ||
          meta?.status !== 'loading' ||
          meta.requestId !== action.requestId
        ) {
          return EMPTY;
        }

        const cancelCurrent$ = this.actions$.pipe(
          ofType(
            ProductPageActions.loadRequested,
            SessionActions.changed
          ),
          filter(next => {
            if (next.type === SessionActions.changed.type) {
              return true;
            }

            // Chỉ request MỚI cho CÙNG ID trong CÙNG scope
            // mới hủy inner hiện hành; ID khác không hủy.
            return (
              next.productId === action.productId &&
              next.scopeKey === action.scopeKey &&
              next.generation === action.generation &&
              next.requestId !== action.requestId
            );
          })
        );

        return this.api.getById(action.productId).pipe(
          map(product =>
            ProductApiActions.loadSucceeded({
              productId: action.productId,
              requestId: action.requestId,
              scopeKey: action.scopeKey,
              generation: action.generation,
              product,
              succeededAtMs: this.clock.nowMs()
            })
          ),
          catchError(error =>
            of(ProductApiActions.loadFailed({
              productId: action.productId,
              requestId: action.requestId,
              scopeKey: action.scopeKey,
              generation: action.generation,
              errorCode: classifyProductError(error)
            }))
          ),
          takeUntil(cancelCurrent$)
        );
      })
    )
  );
}
```

### 11.3. Vai trò của `concatLatestFrom`

NgRx Effects nhận action từ `Actions` sau khi reducer xử lý. Khi `Load Requested(P-101,A)` tới, reducer đã ghi `readById['P-101'].requestId='A'`. `concatLatestFrom` đọc state Store đồng bộ để xác nhận đây là request còn hợp lệ. Nếu action sai scope bị reducer bỏ, Effect **không được tự gọi HTTP** theo scope giả từ payload.

`Store.select(...)` phát giá trị hiện hành khi subscribe, nên phù hợp với `concatLatestFrom`. Không dùng `concatLatestFrom(() => http.get(...))` để “đợi” HTTP: nguồn cold chưa emit có thể khiến action không tạo tuple. I/O phải nằm trong flattening operator.

### 11.4. Vì sao `mergeMap` cộng `takeUntil`?

`mergeMap` không tự hủy khi action ID khác tới. Mỗi inner có notifier `cancelCurrent$`, chỉ nhận **load mới của chính ID đó** hoặc `Session Changed`. `catchError` ở inner giữ outer Effect stream hoạt động sau lỗi HTTP. Nếu action success cũ lọt từ Effect khác, reducer vẫn so `requestId` trước khi ghi.

Nếu user mở hàng nghìn ID, `mergeMap` mặc định có thể tạo quá nhiều HTTP đồng thời. Production cần quota/throttling, policy queue/eviction theo ID và timeout; không áp một global `switchMap` để “giải quyết” vấn đề vì sẽ làm rơi những ID độc lập.

### 11.5. Hủy request khi component destroy phải theo owner

Nếu hai component cùng dùng P-101 ở Store shared, việc một component rời trang **không nhất thiết nên hủy GET** mà component kia còn cần. Các lựa chọn: cho phép GET hoàn tất và cache kết quả; dùng query manager/refCount; hoặc dispatch `Cancel Requested` mang request/owner ID khi không còn consumer. Với cancel action, reducer cũng phải rời `loading` về trạng thái thích hợp; chỉ unsubscribe HTTP mà để metadata loading vô hạn là sai.

Mẫu core này chủ động cancel khi **load cùng ID mới** hoặc **session đổi**, không cancel chỉ vì một view bị destroy. Đây là một lifecycle policy của shared feature.

### 11.6. `groupBy` có phải lời giải tốt hơn?

`groupBy(action => action.productId)` rồi `switchMap` trên mỗi group cũng biểu diễn latest-only theo ID. Nhưng group có thể tồn tại theo toàn bộ Actions stream và giữ nhiều key lịch sử; nếu ID không giới hạn, cần `durationSelector`/cleanup. Mẫu `mergeMap + takeUntil` làm điều kiện hủy theo ID hiện rõ và không giữ một group sống dài hạn cho mọi ID từng gặp.

## 12. Angular: render trạng thái của từng entity

### 12.1. Providers

```ts
// app.config.ts
import { ApplicationConfig } from '@angular/core';
import { provideHttpClient } from '@angular/common/http';
import { provideState, provideStore } from '@ngrx/store';
import { provideEffects } from '@ngrx/effects';
import { productsFeature } from './products.selectors';
import { ProductsEffects } from './products.effects';

export const appConfig: ApplicationConfig = {
  providers: [
    provideHttpClient(),
    provideStore(),
    provideState(productsFeature),
    provideEffects(ProductsEffects)
  ]
};
```

Feature đăng ký ở root có thể tồn tại qua navigation và nhiều lần logout/login trong cùng SPA runtime. `Session Changed` phải reset private entities và readById, còn Effect phải cancel GET. Route-scoped provider có lifecycle riêng theo Router version/config và không tự thay thế auth cleanup.

### 12.2. Request ID generator của một runtime

```ts
// products-request-ids.ts
import { Injectable } from '@angular/core';

@Injectable({ providedIn: 'root' })
export class ProductsRequestIds {
  private current = 0;

  next(): string {
    return 'product-read-' + (++this.current);
  }
}
```

ID trên chỉ được đảm bảo khác nhau **trong một app runtime**, không phải idempotency key toàn cầu hay chứng cứ quyền truy cập. Ứng dụng nhiều tab/thiết bị hoặc có backend command cần một contract ID tương ứng; test có thể mock generator. Không tạo số ngẫu nhiên trong reducer.

### 12.3. Hai card dùng hai selector riêng

```ts
// products-board.component.ts
import {
  ChangeDetectionStrategy,
  Component,
  inject
} from '@angular/core';
import { AsyncPipe } from '@angular/common';
import { Store } from '@ngrx/store';
import { ProductPageActions } from './products.actions';
import {
  selectProductDetailVm,
  productsFeature
} from './products.selectors';
import { ProductsRequestIds } from './products-request-ids';

@Component({
  selector: 'app-products-board',
  standalone: true,
  imports: [AsyncPipe],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <h1>Hai sản phẩm độc lập</h1>

    @if (a$ | async; as a) {
      <section aria-label="P-101">
        <h2>P-101</h2>
        @if (a.isInitialLoading) {
          <p>Đang tải P-101 lần đầu...</p>
        }
        @if (a.product) {
          <p>{{ a.product.name }} — {{ a.product.priceVnd }} VND</p>
        }
        @if (a.isRefreshing) {
          <p>Đang cập nhật P-101...</p>
        }
        @if (a.showStaleWarning) {
          <p role="status">Bản cũ còn hiển thị, làm mới thất bại.</p>
        }
        @if (a.showNotFound) {
          <p role="status">Không tìm thấy P-101.</p>
        }
        @if (a.status === 'error' && !a.showStaleWarning &&
             !a.showNotFound) {
          <p role="alert">Không tải được P-101.</p>
        }
        <button
          [disabled]="!a.canRetry"
          (click)="load('P-101')"
        >Tải lại P-101</button>
      </section>
    }

    @if (b$ | async; as b) {
      <section aria-label="P-202">
        <h2>P-202</h2>
        @if (b.isInitialLoading) {
          <p>Đang tải P-202 lần đầu...</p>
        }
        @if (b.product) {
          <p>{{ b.product.name }} — {{ b.product.priceVnd }} VND</p>
        }
        @if (b.isRefreshing) {
          <p>Đang cập nhật P-202...</p>
        }
        @if (b.showStaleWarning) {
          <p role="status">P-202 đang hiển thị data cũ.</p>
        }
        @if (b.showNotFound) {
          <p role="status">P-202 không tồn tại.</p>
        }
        <button
          [disabled]="!b.canRetry"
          (click)="load('P-202')"
        >Tải lại P-202</button>
      </section>
    }
  `
})
export class ProductsBoardComponent {
  private readonly store = inject(Store);
  private readonly ids = inject(ProductsRequestIds);

  // Một selector factory instance theo ID; không tạo ở template.
  readonly a$ = this.store.select(selectProductDetailVm('P-101'));
  readonly b$ = this.store.select(selectProductDetailVm('P-202'));

  readonly session = this.store.selectSignal(
    productsFeature.selectProductsState
  );

  load(productId: string): void {
    const { scopeKey, generation } = this.session();
    if (!scopeKey) return;

    this.store.dispatch(ProductPageActions.loadRequested({
      productId,
      requestId: this.ids.next(),
      scopeKey,
      generation
    }));
  }
}
```

`AsyncPipe` tự quản lý subscription của view. `Store.selectSignal` đọc snapshot state hiện hành cho handler; nó không phải bản sao writable. Nếu muốn hai thẻ tự tải lúc mở, một coordinator dispatch `Load Requested` cho từng ID theo scope, không đặt Angular `effect()` đọc **toàn feature state** rồi dispatch lại mỗi khi `readById` thay đổi gây vòng lặp.

### 12.4. Route `:id` đổi mà component được reuse

`ActivatedRoute.snapshot.paramMap` chỉ là ảnh chụp; component có thể được reuse khi URL param đổi. Đọc `paramMap` reactive và chọn selector factory theo ID mới:

```ts
// Trong component đã inject ActivatedRoute và Store.
readonly productId$ = this.route.paramMap.pipe(
  map(params => params.get('id')),
  filter((id): id is string => id !== null && id.length > 0),
  distinctUntilChanged()
);

readonly vm$ = this.productId$.pipe(
  switchMap(id =>
    this.store.select(selectProductDetailVm(id))
  )
);
```

Đoạn này cần import `map`, `filter`, `distinctUntilChanged`, `switchMap` từ RxJS. `switchMap` ở đây chỉ chuyển **subscription của selector view**, không tự hủy GET được sở hữu bởi Store shared. Một source điều phối route ID và auth scope sẽ dispatch load theo chính sách, không tạo hai nguồn sự thật cho Product.

## 13. Refresh, retry và TTL không đồng nghĩa

`readById[id].lastSucceededAtMs` là timestamp của lần GET thành công cuối, không phải một đồng hồ tự kích hoạt refresh. Để chọn fetch hay dùng cache, đo tuổi ở coordinator/Effect bằng một clock injectable.

### 13.1. Hàm thuần kiểm tra freshness

```ts
// products-freshness.ts
import { ReadMeta } from './products.models';

export function shouldRequestProduct(
  meta: ReadMeta | null | undefined,
  nowMs: number,
  ttlMs: number,
  forceRefresh = false
): boolean {
  if (meta?.status === 'loading' && !forceRefresh) {
    return false;
  }

  if (forceRefresh) return true;

  if (
    meta?.status === 'success' &&
    meta.lastSucceededAtMs !== null &&
    Number.isFinite(nowMs) &&
    nowMs >= meta.lastSucceededAtMs &&
    nowMs - meta.lastSucceededAtMs < ttlMs
  ) {
    return false;
  }

  return true;
}
```

Gọi từ coordinator:

```ts
const shouldFetch = shouldRequestProduct(
  feature.readById[productId],
  clock.nowMs(),
  60_000, // 60 giây
  false
);

if (shouldFetch) {
  store.dispatch(ProductPageActions.loadRequested({
    productId,
    requestId: ids.next(),
    scopeKey,
    generation
  }));
}
```

Với `forceRefresh`, user có thể thử lại ngay dù TTL chưa hết. Nếu `status='error'`, một policy cache-first đơn giản sẽ thử lại; ứng dụng có thể thêm backoff, rate limiting, negative caching cho 404 và quyền riêng cho retry.

### 13.2. Cần phân biệt sáu trạng thái nhìn thấy

| Entity cached? | `readById[id]` | Gợi ý UI |
| --- | --- | --- |
| Không | Không có | Chưa yêu cầu detail / idle |
| Không | loading | Spinner tải lần đầu |
| Có | loading | Hiện dữ liệu cũ + nhãn “đang cập nhật” |
| Có | success | Hiện dữ liệu, kèm freshness policy |
| Có | error network/503 | Hiện data cached **có cảnh báo stale**, cho retry |
| Không | error not_found/forbidden | Không hiển thị entity; thông báo phù hợp, không gợi ý quyền sai |

Nếu product đã có trong `entities` do API list nhưng `readById` chưa có entry, detail vẫn có thể `idle` — không nên suy “đã đọc detail đầy đủ” trừ khi contract dữ liệu nói rõ.

### 13.3. Lỗi 503 và 404 phải có policy khác nhau

Một request refresh P-202 lỗi 503 không chứng minh P-202 đã biến mất: có thể giữ snapshot kèm cảnh báo. HTTP 404 có thể nghĩa là đã xóa hoặc che quyền, nên policy demo xóa cached entity; HTTP 403 không được tiếp tục để dữ liệu private hiển thị. Không coi mã lỗi frontend là authorization: backend mới là authority.

## 14. Response đúng request chưa chắc mới hơn dữ liệu server

### 14.1. Cùng ID: A đến muộn sau C

```text
T0  Load Requested(P-101,A)       -> loading(A)
T1  Load Requested(P-101,C)       -> loading(C), cancel A
T2  Load Succeeded(P-101,A)       -> reducer bỏ do requestId khác
T3  Load Succeeded(P-101,C)       -> chấp nhận
```

Request ID đảm bảo **latest intent trong client**, không có nghĩa server thực sự có phiên bản mới nhất.

### 14.2. So server revision cần hợp đồng rõ

Giả sử mutation đã ghi P-202 revision 5 nhưng HTTP GET đang chạy trả revision 4. Nếu backend cam kết revision số nguyên **tăng đơn điệu và so sánh được cho cùng entity**, reducer ở mục 8 trả metadata `stale_response` và giữ P-202 revision 5. Không so thứ tự chuỗi ETag opaque bằng phép `>`, không suy revision chỉ từ timestamp/HTTP arrival time. Có thể cần `If-None-Match` hoặc conditional request theo backend contract.

### 14.3. Server replica và invalidation

Một request gửi **sau** có thể gặp replica lag hoặc cache CDN cũ. `requestId` chỉ cho biết request nào được ưu tiên trong UI, không chứng minh dữ liệu backend fresh. Với giá/tồn kho quan trọng, cần TTL, revalidation, revision/ETag, invalidation sau mutation và xác minh authoritative lúc thực hiện giao dịch.

## 15. Trạng thái read không thay thế trạng thái save/delete

Một entity đã GET thành công có thể **đang PATCH** cùng lúc. Đừng dùng chung `readById[id].status` để biểu diễn cả network GET và mutation, vì lỗi PATCH có thể làm một GET success bị “đánh dấu lỗi” sai.

### 15.1. Metadata ghi theo ID, tách hoàn toàn read

```ts
export type WriteErrorCode =
  | 'network' | 'forbidden' | 'conflict' | 'server';

export interface WriteMeta {
  readonly status: 'saving' | 'error';
  readonly commandId: string | null;
  readonly errorCode: WriteErrorCode | null;
}

// Mở rộng khi feature thực sự có mutation:
export interface EditableProductsState extends ProductsFeatureState {
  readonly writeById: Readonly<Record<ProductId, WriteMeta>>;
}
```

Ví dụ cùng P-202:

```json
{
  "readById": {
    "P-202": {
      "status": "success",
      "requestId": null,
      "errorCode": null,
      "lastSucceededAtMs": 1700000000000
    }
  },
  "writeById": {
    "P-202": {
      "status": "saving",
      "commandId": "SAVE-9",
      "errorCode": null
    }
  }
}
```

GET thành công nhưng save vẫn pending là hoàn toàn hợp lý. Khi mutation thất bại, có thể giữ Product hiện có và hiển thị lỗi của **write**, không tự coi GET detail là lỗi.

### 15.2. Optimistic update cần rollback và version

Nếu cập nhật Product trước khi backend phản hồi, phải lưu command ID và snapshot/diff đủ rollback; khi conflict 409/412 không được giả local data authoritative; các write cho cùng entity cần queue/concurrency policy. `concatMap` có thể giữ thứ tự command, `exhaustMap` bỏ click khi đang bận; không mặc định dùng `switchMap` cho PATCH/POST rồi tin unsubscribe client làm server rollback. Backend cần idempotency, authorization và receipt/revision.

Khi server trả partial changes, `productsAdapter.updateOne({id,changes},state)` là contract phù hợp; `upsertOne` không tự hiểu partial update như `Update<T>`. Nếu server trả snapshot đầy đủ, `upsertOne`/`setOne` có thể dùng sau validation.

### 15.3. Xóa entity cần dọn readById của đúng ID

```ts
// Minh họa nhánh reducer sau Delete Succeeded('P-101').
const afterEntity = productsAdapter.removeOne('P-101', state);
const { ['P-101']: _oldRead, ...remainingReadById } =
  afterEntity.readById;

return {
  ...afterEntity,
  readById: remainingReadById
};
```

Nếu thêm `writeById`, dọn metadata tương ứng theo policy. Cần guard version/command để một delete cũ không xóa entity được tạo lại. Không xóa toàn bộ map vì một product vừa bị xóa.

## 16. Giới hạn memory, auth scope và SSR

Một SPA chạy lâu có thể gặp hàng nghìn ID; nếu mỗi ID chỉ lỗi một lần mà giữ `readById` vĩnh viễn, Store và DevTools history phình to. Cần chính sách lưu trữ:

| Chính sách | Đối tượng | Cần tránh |
| --- | --- | --- |
| Reset toàn bộ sau logout/đổi tenant/generation | Private entities + read metadata | Response session cũ ghi ngược |
| Evict các entry đã quá TTL và không active | Error/idle/read metadata ít dùng | Xóa meta của request pending rồi để HTTP chạy |
| LRU/size limit | Nhiều entity ID | Evict dữ liệu view khác đang sử dụng |
| Negative cache TTL | 404/permission failures | Giữ 404 quá lâu khi entity mới xuất hiện |
| Invalidate khi mutation | Entity và freshness | UI dùng giá/tồn kho cũ với nhãn fresh |
| Tách summary/detail contract | API list và detail | Summary overwrite detail đầy đủ |
| Request-scoped SSR cache | Dữ liệu render server | Singleton module-level leak giữa user |

`productsAdapter.removeOne(id,state)` chỉ xóa entity, **không tự xóa `readById[id]`**. Ngược lại, xóa metadata không tự hủy HTTP hoặc xóa entity. Cần action và owner rõ cho eviction/cleanup.

Khi `Session Changed(null,generation4)`, reducer reset `ids/entities/readById`, Effect `takeUntil` dừng mọi GET active, còn cache/interceptor ở layer khác phải invalidate response private. Khi user B login, không tái dùng data user A chỉ vì ID giống. Backend luôn xác thực và phân quyền. Với SSR, không tạo global mutable cache riêng tư dùng chung mọi HTTP request; scope theo request và không truy cập `window/history` ở server nếu không có guard.

## 17. Unit test reducer: lỗi P-101 không làm P-202 lỗi

Reducer thuần nhận `state + action` và trả state mới; không cần Angular TestBed hoặc HTTP để kiểm tra việc **chỉ cập nhật status đúng ID**.

### 17.1. Fixture và các action chung

```ts
// products.reducer.spec.ts
import {
  ProductApiActions,
  ProductPageActions,
  SessionActions
} from './products.actions';
import { productsReducer } from './products.reducer';
import { initialProductsState } from './products.adapter';

const A_SCOPE = 'ACCOUNT-A/TENANT-1';

const P101 = {
  id: 'P-101',
  name: 'Angular Signals',
  priceVnd: 150_000,
  stock: 8,
  revision: 5
};

const P202 = {
  id: 'P-202',
  name: 'Sách RxJS',
  priceVnd: 230_000,
  stock: 5,
  revision: 4
};

const scopeA = SessionActions.changed({
  scopeKey: A_SCOPE,
  generation: 3
});

const req101A = ProductPageActions.loadRequested({
  productId: 'P-101',
  requestId: 'A',
  scopeKey: A_SCOPE,
  generation: 3
});

const req202B = ProductPageActions.loadRequested({
  productId: 'P-202',
  requestId: 'B',
  scopeKey: A_SCOPE,
  generation: 3
});

function startScopeA() {
  return productsReducer(initialProductsState, scopeA);
}
```

### 17.2. Hai entity có status loading độc lập

```ts
it('P-101 và P-202 có requestId khác nhau', () => {
  const s1 = productsReducer(startScopeA(), req101A);
  const s2 = productsReducer(s1, req202B);

  expect(s2.readById['P-101'].status).toBe('loading');
  expect(s2.readById['P-101'].requestId).toBe('A');
  expect(s2.readById['P-202'].status).toBe('loading');
  expect(s2.readById['P-202'].requestId).toBe('B');
});

it('P-202 success không tắt loading của P-101', () => {
  const both = productsReducer(
    productsReducer(startScopeA(), req101A),
    req202B
  );

  const next = productsReducer(
    both,
    ProductApiActions.loadSucceeded({
      productId: 'P-202',
      requestId: 'B',
      scopeKey: A_SCOPE,
      generation: 3,
      product: P202,
      succeededAtMs: 1_700_000_000_000
    })
  );

  expect(next.readById['P-202'].status).toBe('success');
  expect(next.entities['P-202']).toEqual(P202);
  expect(next.readById['P-101'].status).toBe('loading');
});
```

### 17.3. HTTP 503 của P-101 không làm P-202 thất bại

```ts
it('P-101 error, P-202 vẫn success', () => {
  let state = productsReducer(startScopeA(), req101A);
  state = productsReducer(state, req202B);
  state = productsReducer(
    state,
    ProductApiActions.loadSucceeded({
      productId: 'P-202',
      requestId: 'B',
      scopeKey: A_SCOPE,
      generation: 3,
      product: P202,
      succeededAtMs: 1_700_000_000_000
    })
  );

  const failed = productsReducer(
    state,
    ProductApiActions.loadFailed({
      productId: 'P-101',
      requestId: 'A',
      scopeKey: A_SCOPE,
      generation: 3,
      errorCode: 'server'
    })
  );

  expect(failed.readById['P-101']).toMatchObject({
    status: 'error',
    errorCode: 'server',
    requestId: null
  });
  expect(failed.readById['P-202'].status).toBe('success');
  expect(failed.entities['P-202']).toEqual(P202);
  expect(failed.entities['P-101']).toBeUndefined();
});
```

Đây là test tối thiểu chứng minh **failure theo một ID**, không phải trạng thái lỗi chung cho mọi thẻ.

### 17.4. Refresh 503 giữ data cũ; 404 xóa riêng entity

```ts
it('503 giữ cached P-202, 404 xóa cached P-202', () => {
  const ready = productsReducer(
    productsReducer(startScopeA(), req202B),
    ProductApiActions.loadSucceeded({
      productId: 'P-202',
      requestId: 'B',
      scopeKey: A_SCOPE,
      generation: 3,
      product: P202,
      succeededAtMs: 1_700_000_000_000
    })
  );

  const refreshing = productsReducer(
    ready,
    ProductPageActions.loadRequested({
      productId: 'P-202',
      requestId: 'R2',
      scopeKey: A_SCOPE,
      generation: 3
    })
  );

  expect(refreshing.entities['P-202']).toEqual(P202);
  expect(refreshing.readById['P-202'].status).toBe('loading');

  const serverFailed = productsReducer(
    refreshing,
    ProductApiActions.loadFailed({
      productId: 'P-202',
      requestId: 'R2',
      scopeKey: A_SCOPE,
      generation: 3,
      errorCode: 'server'
    })
  );

  expect(serverFailed.entities['P-202']).toEqual(P202);
  expect(serverFailed.readById['P-202'].status).toBe('error');
  expect(serverFailed.readById['P-202'].lastSucceededAtMs)
    .toBe(1_700_000_000_000);

  const retry = productsReducer(
    serverFailed,
    ProductPageActions.loadRequested({
      productId: 'P-202',
      requestId: 'R3',
      scopeKey: A_SCOPE,
      generation: 3
    })
  );

  const notFound = productsReducer(
    retry,
    ProductApiActions.loadFailed({
      productId: 'P-202',
      requestId: 'R3',
      scopeKey: A_SCOPE,
      generation: 3,
      errorCode: 'not_found'
    })
  );

  expect(notFound.entities['P-202']).toBeUndefined();
  expect(notFound.readById['P-202'].errorCode).toBe('not_found');
});
```

### 17.5. Yêu cầu C cùng ID thay A, outcome A muộn bị bỏ

```ts
it('chỉ success request C của P-101 được chấp nhận', () => {
  const pendingA = productsReducer(startScopeA(), req101A);
  const pendingC = productsReducer(
    pendingA,
    ProductPageActions.loadRequested({
      productId: 'P-101',
      requestId: 'C',
      scopeKey: A_SCOPE,
      generation: 3
    })
  );

  const lateA = productsReducer(
    pendingC,
    ProductApiActions.loadSucceeded({
      productId: 'P-101',
      requestId: 'A',
      scopeKey: A_SCOPE,
      generation: 3,
      product: P101,
      succeededAtMs: 1_700_000_000_000
    })
  );

  expect(lateA).toBe(pendingC);
  expect(lateA.readById['P-101'].requestId).toBe('C');

  const successC = productsReducer(
    lateA,
    ProductApiActions.loadSucceeded({
      productId: 'P-101',
      requestId: 'C',
      scopeKey: A_SCOPE,
      generation: 3,
      product: P101,
      succeededAtMs: 1_700_000_001_000
    })
  );

  expect(successC.entities['P-101']).toEqual(P101);
  expect(successC.readById['P-101'].status).toBe('success');
});
```

### 17.6. Logout/login từ A sang B chặn outcome cũ

```ts
it('clear private collection và readById khi đổi session', () => {
  const pendingA = productsReducer(startScopeA(), req101A);

  const signedOut = productsReducer(
    pendingA,
    SessionActions.changed({
      scopeKey: null,
      generation: 4
    })
  );

  const signedInB = productsReducer(
    signedOut,
    SessionActions.changed({
      scopeKey: 'ACCOUNT-B/TENANT-1',
      generation: 5
    })
  );

  const lateA = productsReducer(
    signedInB,
    ProductApiActions.loadSucceeded({
      productId: 'P-101',
      requestId: 'A',
      scopeKey: A_SCOPE,
      generation: 3,
      product: P101,
      succeededAtMs: 1_700_000_002_000
    })
  );

  expect(lateA).toBe(signedInB);
  expect(lateA.ids).toEqual([]);
  expect(lateA.readById).toEqual({});
  expect(lateA.scopeKey).toBe('ACCOUNT-B/TENANT-1');
  expect(lateA.generation).toBe(5);
});
```

Cùng ID không phải cùng quyền. Unit reducer xác minh bỏ action của scope cũ; test Effect bên dưới xác minh HTTP client còn được hủy.

## 18. Unit test selector: spinner, refresh và stale warning

### 18.1. Lần GET đầu chưa có Product

```ts
// products.selectors.spec.ts
import { selectProductDetailVm } from './products.selectors';

it('chưa có data + đang tải = initial loading', () => {
  const state = productsReducer(startScopeA(), req101A);
  const vm = selectProductDetailVm('P-101').projector(state);

  expect(vm.status).toBe('loading');
  expect(vm.isInitialLoading).toBeTrue();
  expect(vm.isRefreshing).toBeFalse();
  expect(vm.product).toBeNull();
});
```

### 18.2. Refresh cho một Product đã có

```ts
it('có Product + đang tải = refreshing', () => {
  const loaded = productsReducer(
    productsReducer(startScopeA(), req202B),
    ProductApiActions.loadSucceeded({
      productId: 'P-202',
      requestId: 'B',
      scopeKey: A_SCOPE,
      generation: 3,
      product: P202,
      succeededAtMs: 1_700_000_000_000
    })
  );

  const refreshing = productsReducer(
    loaded,
    ProductPageActions.loadRequested({
      productId: 'P-202',
      requestId: 'R',
      scopeKey: A_SCOPE,
      generation: 3
    })
  );
  const vm = selectProductDetailVm('P-202')
    .projector(refreshing);

  expect(vm.product).toEqual(P202);
  expect(vm.isInitialLoading).toBeFalse();
  expect(vm.isRefreshing).toBeTrue();
});
```

### 18.3. Lỗi mạng với cached Product

```ts
it('lỗi mạng sau refresh tạo stale warning', () => {
  const loaded = productsReducer(
    productsReducer(startScopeA(), req202B),
    ProductApiActions.loadSucceeded({
      productId: 'P-202',
      requestId: 'B',
      scopeKey: A_SCOPE,
      generation: 3,
      product: P202,
      succeededAtMs: 1_700_000_000_000
    })
  );

  const request = productsReducer(
    loaded,
    ProductPageActions.loadRequested({
      productId: 'P-202',
      requestId: 'R',
      scopeKey: A_SCOPE,
      generation: 3
    })
  );
  const failed = productsReducer(
    request,
    ProductApiActions.loadFailed({
      productId: 'P-202',
      requestId: 'R',
      scopeKey: A_SCOPE,
      generation: 3,
      errorCode: 'network'
    })
  );
  const vm = selectProductDetailVm('P-202').projector(failed);

  expect(vm.status).toBe('error');
  expect(vm.product).toEqual(P202);
  expect(vm.showStaleWarning).toBeTrue();
});
```

### 18.4. Projector test không kiểm tra Store registration

`selectProductDetailVm(id).projector(state)` kiểm tra phép tính VM theo input, nhưng không chứng minh feature `products` được đăng ký đúng key. Store integration test nên dùng `provideStore({ products: productsReducer })`, dispatch action vào Store rồi đọc `store.selectSignal(selectProductDetailVm('P-101'))`. Đừng dùng MockStore override toàn bộ VM khi mục tiêu thực sự là kiểm tra reducer/selector composition.

## 19. Effect + HttpTestingController: concurrency và cancellation đúng ID

### 19.1. Setup có Store thật và fake Actions

`provideMockActions` cung cấp Observable action cho Effect, **không tự dispatch action vào Store**. Vì Effect ở mục 11 dùng `concatLatestFrom` để đọc state đã qua reducer, helper `send` bên dưới cố ý dispatch vào Store **trước** khi phát vào fake Actions. Đây là một kỹ thuật unit test mô phỏng thứ tự runtime NgRx.

```ts
// products.effects.spec.ts
import { TestBed } from '@angular/core/testing';
import { provideHttpClient } from '@angular/common/http';
import {
  HttpTestingController,
  provideHttpClientTesting
} from '@angular/common/http/testing';
import { Action, provideStore, Store } from '@ngrx/store';
import { provideMockActions } from '@ngrx/effects/testing';
import { Subject } from 'rxjs';

import { ProductsApi } from './products.api';
import { ProductsClock } from './products.clock';
import { ProductsEffects } from './products.effects';
import { productsReducer } from './products.reducer';
import {
  ProductApiActions,
  ProductPageActions,
  SessionActions
} from './products.actions';

describe('ProductsEffects', () => {
  let actions$: Subject<Action>;
  let store: Store;
  let effects: ProductsEffects;
  let http: HttpTestingController;

  beforeEach(() => {
    actions$ = new Subject<Action>();

    TestBed.configureTestingModule({
      providers: [
        provideStore({ products: productsReducer }),
        ProductsApi,
        ProductsEffects,
        { provide: ProductsClock, useValue: {
          nowMs: () => 1_700_000_000_000
        }},
        provideMockActions(() => actions$),
        provideHttpClient(),
        provideHttpClientTesting()
      ]
    });

    store = TestBed.inject(Store);
    effects = TestBed.inject(ProductsEffects);
    http = TestBed.inject(HttpTestingController);
  });

  function send(action: Action): void {
    store.dispatch(action);
    actions$.next(action);
  }

  function initialize(): void {
    send(SessionActions.changed({
      scopeKey: 'ACCOUNT-A/TENANT-1',
      generation: 3
    }));
  }

  afterEach(() => {
    http.verify({ ignoreCancelled: true });
  });

  // Các tests tiếp theo dùng cùng describe/fixture.
});
```

**Giới hạn đoạn trích:** Các test `it` tiếp theo nằm trong cùng `describe` và sử dụng các constants `P101`, `P202`, `req101A`, `req202B`, `A_SCOPE` ở mục 17 (import từ fixture chung nếu tách file). Không đăng ký `provideEffects(ProductsEffects)` **đồng thời** tự subscribe `effects.loadOne$` trong cùng unit test, vì khi đó request có thể bị tạo hai lần.

### 19.2. Hai ID chạy đồng thời, response có thể đảo thứ tự

```ts
it('P-202 thành công trước khi P-101 trả 503', () => {
  const emitted: Action[] = [];
  const sub = effects.loadOne$.subscribe(a => emitted.push(a));

  initialize();
  send(req101A);
  send(req202B);

  const request101 = http.expectOne('/api/products/P-101');
  const request202 = http.expectOne('/api/products/P-202');

  // Nếu lỡ dùng switchMap toàn cục, A đã bị cancel bởi B.
  expect(request101.cancelled).toBeFalse();
  expect(request202.cancelled).toBeFalse();

  request202.flush(P202);
  request101.flush(
    { message: 'Unavailable' },
    { status: 503, statusText: 'Service Unavailable' }
  );

  expect(emitted.map(a => a.type)).toEqual([
    ProductApiActions.loadSucceeded.type,
    ProductApiActions.loadFailed.type
  ]);
  expect(emitted[0]).toEqual(
    ProductApiActions.loadSucceeded({
      productId: 'P-202',
      requestId: 'B',
      scopeKey: A_SCOPE,
      generation: 3,
      product: P202,
      succeededAtMs: 1_700_000_000_000
    })
  );

  sub.unsubscribe();
});
```

Test chỉ quan sát **action output** của Effect; nó không tự dispatch output trở lại Store. Reducer unit tests đã xác minh state khi outcome được dispatch. Một integration test có thể đăng ký Effects thật và xác minh toàn đường dispatch → reducer → effect → reducer.

### 19.3. Cùng P-101 request C hủy A, không hủy P-202

```ts
it('C cùng P-101 hủy A; P-202 vẫn chạy', () => {
  const emitted: Action[] = [];
  const sub = effects.loadOne$.subscribe(a => emitted.push(a));

  initialize();
  send(req101A);
  send(req202B);

  const reqA = http.expectOne('/api/products/P-101');
  const reqB = http.expectOne('/api/products/P-202');

  send(ProductPageActions.loadRequested({
    productId: 'P-101',
    requestId: 'C',
    scopeKey: A_SCOPE,
    generation: 3
  }));

  expect(reqA.cancelled).toBeTrue();
  expect(reqB.cancelled).toBeFalse();

  const reqC = http.expectOne('/api/products/P-101');
  reqC.flush(P101);
  reqB.flush(P202);

  expect(emitted.length).toBe(2);
  expect(emitted[0].type)
    .toBe(ProductApiActions.loadSucceeded.type);
  expect(emitted[1].type)
    .toBe(ProductApiActions.loadSucceeded.type);

  sub.unsubscribe();
});
```

### 19.4. Logout phải hủy mọi GET của scope cũ

```ts
it('Session Changed hủy hai GET active', () => {
  const sub = effects.loadOne$.subscribe();

  initialize();
  send(req101A);
  send(req202B);

  const reqA = http.expectOne('/api/products/P-101');
  const reqB = http.expectOne('/api/products/P-202');

  send(SessionActions.changed({
    scopeKey: null,
    generation: 4
  }));

  expect(reqA.cancelled).toBeTrue();
  expect(reqB.cancelled).toBeTrue();

  sub.unsubscribe();
});
```

### 19.5. API trả ID sai phải phát failure

```ts
it('GET P-101 nhận body P-202 phải bị từ chối', () => {
  const emitted: Action[] = [];
  const sub = effects.loadOne$.subscribe(a => emitted.push(a));

  initialize();
  send(req101A);

  http.expectOne('/api/products/P-101').flush(P202);

  expect(emitted).toEqual([
    ProductApiActions.loadFailed({
      productId: 'P-101',
      requestId: 'A',
      scopeKey: A_SCOPE,
      generation: 3,
      errorCode: 'invalid_response'
    })
  ]);

  sub.unsubscribe();
});
```

### 19.6. Ngoại lệ API không được làm chết outer Effect

Thêm một test phát GET P-101 lỗi 503, rồi `send(req202B)` và `flush(P202)`. Cần thấy failure của P-101 **và** success của P-202. Nếu `catchError` nằm ngoài `mergeMap` và complete outer stream, request sau không còn được xử lý như mong muốn.

### 19.7. Client cancellation không đồng nghĩa server rollback

`TestRequest.cancelled` ở `HttpTestingController` xác nhận client đã unsubscribe HTTP trong test. Nó **không chứng minh server dừng xử lý**. Với GET đọc, hủy giúp không dùng response cũ và giải phóng tài nguyên; với POST/PATCH phải có transaction/idempotency/receipt tại backend.

## 20. Bài thực hành: ba entity, lỗi cục bộ và đổi phiên

Hãy áp dụng `ProductsFeatureState` ở mục 3–8 cho một màn hình Angular hiển thị **ba thẻ sản phẩm**. Có thể viết pure reducer tests và fake HTTP; không cần truy cập backend thật.

### 20.1. Bộ dữ kiện

User A thuộc tenant T1, `generation=3`. Các bản ghi:

| ID | Tên | Giá (VND) | Stock | Revision |
| --- | --- | ---: | ---: | ---: |
| P-101 | Angular Signals | 150.000 | 8 | 5 |
| P-202 | Sách RxJS | 230.000 | 5 | 4 |
| P-303 | NgRx Entity | 180.000 | 2 | 7 |

**Quy tắc bài:** khác ID chạy đồng thời, request mới cùng ID ưu tiên request cũ; HTTP 503 giữ data cached và báo stale, 404/403 xóa entity; logout clear state và cancel GET; revision cùng product do backend cam kết tăng đơn điệu; TTL cache-first ví dụ **60 giây** theo metadata thành công của chính entity đó.

### 20.2. Timeline

| Mốc | Sự kiện |
| --- | --- |
| T0 | Session A/T1 generation3; `readById={}`, `ids=[]` |
| T1 | Load Requested(P-101,A) và Load Requested(P-202,B) |
| T2 | HTTP B trả P-202 rev4, stock5, giá230.000 |
| T3 | HTTP A trả 503 |
| T4 | Retry P-101 bằng Load Requested(P-101,C), C còn pending |
| T5 | Force refresh P-101 bằng Load Requested(P-101,D), GET C bị hủy |
| T6 | Nguồn khác phát success(P-101,C,rev5) muộn |
| T7 | HTTP D trả P-101 rev5, stock8, giá150.000 |
| T8 | Refresh P-202 bằng E, HTTP E trả 503 |
| T9 | Refresh P-202 bằng F, HTTP F trả 404 |
| T10 | GET P-303 bằng G, trả P-303 rev7 |
| T11 | Session Changed(null,generation4), rồi login B/T1 generation5 |
| T12 | Action outcome P-303/G thuộc A/generation3 tới muộn |

### 20.3. Yêu cầu

1. T1, `readById` chứa những key/status/requestId nào? Có cần đặt một boolean `loading` chung không?
2. T2–T3, P-202 success có bị ảnh hưởng bởi lỗi của P-101 không? Vì sao?
3. T4–T6, request ID nào còn hợp lệ cho P-101? C có được ghi data sau D không?
4. T7, adapter giữ bao nhiêu entity P-101? Vì sao không duplicate ID?
5. T8, P-202 có cached Product không? Giao diện cần thể hiện dữ liệu ấy như thế nào?
6. T9, điều gì xảy ra với `entities['P-202']` và `readById['P-202']`?
7. T10, status success của P-101 có còn được giữ không?
8. T11–T12, vì sao cùng ID P-303 cũng không được nhận outcome của user A vào session B?
9. Nếu 3 × 150.000 VND, tổng tiền đơn giá minh họa là bao nhiêu? Vì sao đây không phải giá đặt hàng cuối?
10. Viết action creators và reducer guard `productId/requestId/scopeKey/generation`.
11. Viết selector factory cho P-202 phân biệt initial load, refresh và stale warning.
12. Viết Effect cho phép hai ID load đồng thời nhưng cancel GET cũ **cùng ID**.
13. Test `switchMap` toàn cục sai bằng `HttpTestingController.expectOne` và `TestRequest.cancelled`.
14. Test TTL 60 giây: T0, T0+20s, T0+60s, forceRefresh.
15. Nếu API list trả summary không đầy đủ, có nên dùng `upsertOne(summary as Product)`?
16. Một PATCH P-101 có nên dùng chung metadata GET `readById` hay có `writeById` riêng?

### 20.4. Đáp án để tự đối chiếu

| Mốc | Kết quả kỳ vọng |
| --- | --- |
| T0 | Entity collection và read metadata rỗng, session A generation3 |
| T1 | P-101 loading(A), P-202 loading(B); hai GET độc lập |
| T2 | P-202 success với rev4, P-101 vẫn loading |
| T3 | P-101 error(server), không có cached product; P-202 vẫn success |
| T4 | P-101 loading(C), không đổi P-202 |
| T5 | P-101 loading(D); inner C bị unsubscribe |
| T6 | Success(C) bị reducer bỏ vì D mới là active request |
| T7 | P-101 success(D), một entry entity theo ID, P-202 vẫn success |
| T8 | P-202 error(server), giữ cached Product rev4 + stale warning |
| T9 | P-202 error(not_found), entity P-202 bị remove theo demo |
| T10 | P-303 success; P-101 success giữ nguyên |
| T11 | Session đổi → ids/entities/readById được xóa; GET cũ phải cancel |
| T12 | Outcome A/gen3 bị bỏ do scope/generation và thiếu active request |

**Kiểm tra phép tính:** 3 × 150.000 = **450.000 VND**. Đây chỉ là đơn giá ước tính cho ba sản phẩm; chưa có phí, thuế, giảm giá, xác nhận tồn kho hoặc receipt từ backend. Giá cuối của một giao dịch phải được server xác minh.

**TTL 60 giây:** tại `T0+20s` metadata `success` còn trong TTL nếu `lastSucceededAtMs=T0`; tại `T0+60s` đã hết TTL và có thể gọi GET mới; `forceRefresh` có thể gọi GET ngay. TTL của P-101 không được suy từ timestamp của P-202.

**Chọn operator:** `mergeMap` cho GET các ID độc lập, `takeUntil` theo ID và session, reducer guard correlation. Không dùng `switchMap` global vì request P-202 sẽ hủy P-101; không dùng `exhaustMap` global vì có thể bỏ P-202.

## 21. Những sai lầm thường gặp

### 21.1. Một `loading` chung cho mọi entity

Nó không biểu diễn được P-101 loading khi P-202 đã success. **Sửa:** `readById[productId]`, và status collection riêng nếu có load list.

### 21.2. Đưa `isLoading` vào mỗi Product domain

Trạng thái network không phải field nghiệp vụ của Product và có thể bị overwrite bởi API snapshot. **Sửa:** metadata request riêng với owner/lifecycle rõ.

### 21.3. Một success xóa toàn bộ `readById`

Tải P-101 xong không được xóa trạng thái P-202. **Sửa:** copy map và chỉ thay key của action hiện hành.

### 21.4. `switchMap` global cho nhiều ID

P-202 hủy P-101 vô tình. **Sửa:** concurrency theo ID hoặc query owner; `mergeMap` + hủy theo ID trong ví dụ.

### 21.5. `mergeMap` không có requestId guard

Hai GET cùng P-101 có thể trả đảo thứ tự. **Sửa:** requestId metadata và so current request ở reducer, cộng cancellation phù hợp.

### 21.6. Chỉ guard ID, bỏ session scope

User A logout, user B login có thể cùng mở P-101 nhưng không được dùng data A. **Sửa:** reset Store/cache, cancel, guard scope/generation và backend authz.

### 21.7. Mọi lỗi đều xóa cached data

HTTP 503 tạm thời không chứng minh product đã biến mất. **Sửa:** giữ stale data với cảnh báo khi policy cho phép; 404/403 xử lý khác.

### 21.8. Mọi lỗi đều giữ cached data

403/404 có thể nghĩa là không còn được quyền hiển thị. **Sửa:** loại dữ liệu cached theo contract server; không coi UI guard là an ninh.

### 21.9. Gọi `Date.now()` trong selector để tự tính TTL

Selector không tự phát khi đồng hồ chạy, và projector có side effect thời gian. **Sửa:** clock ngoài selector/reducer và cơ chế check/revalidate theo event.

### 21.10. `upsertOne` một partial object cast thành Product

Có thể làm mất field của detail. **Sửa:** `updateOne({id,changes})` hoặc phân biệt summary/detail models.

### 21.11. Xóa entity nhưng quên read metadata

`removeOne` không tự biết metadata request. **Sửa:** dọn đúng `readById[id]` hoặc giữ tombstone có TTL nếu policy yêu cầu.

### 21.12. Component A destroy tự cancel request shared của component B

Nếu hai view dùng chung dữ liệu, cancellation phải theo owner/refCount, không chỉ theo component lifecycle. **Sửa:** hợp đồng subscription và cache rõ ràng.

### 21.13. Lưu mãi mọi error ID trong root Store

Map tăng vô hạn dù entity đã bị evict. **Sửa:** eviction/TTL/LRU, giới hạn số entry và reset theo session.

### 21.14. Tưởng request ID lớn hơn nghĩa là server data mới hơn

Request mới có thể gặp replica/cache cũ. **Sửa:** revision/ETag server authoritative, policy revalidation và guard phiên bản.

### 21.15. Bật lại spinner bằng Angular `effect()` đọc toàn Store

Nếu effect đọc `readById` rồi dispatch load vô điều kiện, nó có thể tự kích hoạt vòng. **Sửa:** dispatch theo user/route intent có điều kiện, không nhân bản writable source.

### 21.16. Nhầm GET cancellation với POST rollback

Client unsubscribe không hủy một mutation đã commit. **Sửa:** operator mutation và idempotency/reconciliation backend đúng nghiệp vụ.

## 22. Checklist và tài liệu chính thức

Trước khi merge một feature Entity lưu trạng thái request theo từng ID, hãy hỏi:

- **Data:** `ids/entities` và `readById` có thuộc đúng owner, đúng auth scope?
- **Granularity:** trạng thái list, detail GET và save/delete đã tách?
- **Missing:** thiếu entity khác 404, thiếu read metadata nghĩa idle?
- **Loading:** VM phân biệt initial loading và refresh cached?
- **Errors:** 503/network khác 404/403/invalid response?
- **Actions:** outcome có đúng `productId/requestId/scopeKey/generation`?
- **Reducer:** chỉ thay key liên quan, bất biến, bỏ stale action?
- **Revision:** có so server revision/ETag khi backend cam kết thứ tự?
- **Adapter:** `upsertOne` cho snapshot đầy đủ, `updateOne` cho partial changes?
- **Selectors:** factory theo ID có owner, không tạo lại trong template?
- **Effects:** khác ID chạy song song, cùng ID cancel đúng request?
- **Lifecycle:** component destroy khác ownership của shared request?
- **Error handling:** `catchError` nằm trong HTTP inner để outer stream còn sống?
- **Freshness:** `lastSucceededAtMs` được truyền qua action, clock/TTL đặt ngoài reducer?
- **Mutation:** có invalidate/revalidate entity và tách `writeById`?
- **Scope:** logout/tenant switch clear entities, read meta, cache private và cancel GET?
- **Memory:** error/read metadata cũ có eviction và giới hạn collection?
- **SSR:** state/cache private không dùng chung process giữa users?
- **Tests:** độc lập nhiều ID, response đảo thứ tự, 503 giữ cached, 404 xóa, logout/cancel, DTO sai ID?
- **Security:** API xác minh quyền; action scope không tự là bằng chứng authz?

### Tài liệu NgRx/Angular

- [NgRx Entity — Giới thiệu](https://ngrx.io/guide/entity).
- [NgRx Entity — EntityState interface](https://ngrx.io/guide/entity/interfaces).
- [NgRx Entity — Adapter methods và selectors](https://ngrx.io/guide/entity/adapter).
- [NgRx Store — Reducers](https://ngrx.io/guide/store/reducers).
- [NgRx Store — Selectors](https://ngrx.io/guide/store/selectors).
- [NgRx Store — Feature creators](https://ngrx.io/guide/store/feature-creators).
- [NgRx Effects — Concurrency và error handling](https://ngrx.io/guide/effects).
- [NgRx Effects — Testing](https://ngrx.io/guide/effects/testing).
- [NgRx — Store testing](https://ngrx.io/guide/store/testing).
- [Angular — HTTP requests](https://angular.dev/guide/http/making-requests).
- [Angular — HTTP testing](https://angular.dev/guide/http/testing).
- [Angular — RxJS interop](https://angular.dev/ecosystem/rxjs-interop).

**Ghi nhớ:** `@ngrx/entity` quản lý **dữ liệu chuẩn hóa**, còn network lifecycle của từng bản ghi cần **metadata keyed theo ID**. Với `readById[productId]` chứa `status/requestId/errorCode/lastSucceededAtMs`, P-101 có thể loading, P-202 success và P-303 error mà không ảnh hưởng nhau. Effect phải cho phép **đồng thời khác ID, latest-only cùng ID**; reducer bảo vệ ID/request/scope/generation và xử lý 503 khác 404/403. Selector ghép entity + metadata thành view model, Angular render qua `AsyncPipe`/`Store.selectSignal`. Dữ liệu cached vẫn cần TTL/invalidation và backend authorization; khi đổi phiên phải reset private state và hủy request cũ.
