# Kết hợp selector và tạo view model cho màn hình

Một trang danh mục sản phẩm Angular hiển thị **danh sách sản phẩm**, **bộ lọc từ khóa**, **kiểu sắp xếp**, **phân trang** và **số lượng đang có trong giỏ hàng**. Dữ liệu cho màn hình này không nằm trong một object duy nhất:

- Feature `catalog` giữ các sản phẩm đã được backend trả về và trạng thái tải.
- Feature `cart` giữ số lượng sản phẩm đã chọn.
- Feature `catalogUi` giữ từ khóa, thứ tự sắp xếp và trang hiện hành.
- Feature `session` cho biết phạm vi tài khoản/tenant đang hoạt động và quyền mua hàng.

Template cần một **view model** (VM) với những thông tin như `rows`, `totalResults`, `currentPage`, `isLoading`, `showEmpty`, `canAdd` và tiền tạm tính của các dòng đang hiển thị. Nếu component tự subscribe bốn nhánh Store rồi đồng bộ chúng bằng các writable Signal khác nhau, những trạng thái trung gian có thể không nhất quán. Nếu reducer lưu cả `products`, `filteredProducts`, `sortedProducts`, `resultCount` và `rows`, chỉ cần một action cập nhật giỏ hàng mà bỏ sót một field là view đã sai.

**Giải pháp:** dùng các **selector thuần và có khả năng memoization** để kết hợp các slice nguồn; chỉ giữ những giá trị thật sự sở hữu trong Store, còn những gì tính được thì đặt ở selector. Component dùng `Store.selectSignal` hoặc `store.select(... ) | async` để nhận **một VM nhất quán**, rồi dispatch action khi người dùng thao tác.

Bài thuộc chương **Selector** của module **ANGULAR_REACTIVE_PROGRAMMING**, nơi tổ chức trạng thái và luồng sự kiện trong Angular bằng **Signals, RxJS và NgRx**, kết hợp dữ liệu đồng bộ/bất đồng bộ, kiểm soát đăng ký, hủy request cũ và kiểm thử các chuyển đổi trạng thái. Nội dung này đi sâu vào **kết hợp selector và tạo view model cho màn hình**, không chỉ dừng ở cách chọn một field từ Store.

> **Phiên bản và phạm vi:** ví dụ minh họa dùng API NgRx Store hiện đại gồm `createFeature`, `createSelector`, `createReducer`, `provideStore` và `Store.selectSignal` cùng Angular standalone component. Tên API trong dự án thực tế phải đối chiếu với phiên bản `@ngrx/*`/`@angular/*` đang dùng. Tên sản phẩm, giá, kho và mã tài khoản trong bài là **dữ kiện học tập giả lập**; mọi quyết định giao dịch cuối cùng vẫn phải được xác minh tại backend.

## 1. Mục tiêu học tập

Hoàn thành bài này, bạn có thể:

1. Phân biệt **feature state nguồn**, **selector dẫn xuất**, **screen view model** và **state tương tác cục bộ**.
2. Dùng `createFeature` để tạo các selector gốc và `createSelector` để kết hợp nhiều selector con.
3. Thiết kế đồ thị selector có tầng: source → filter/sort → pagination → cart join → screen VM.
4. Tránh lưu `resultCount`, `showEmpty`, `canAdd` và `lineTotal` dưới dạng state writable dư thừa.
5. Hiểu memoization dựa vào **giá trị/tham chiếu của đầu vào selector**, không coi nó là HTTP cache.
6. Tạo một VM có trạng thái `idle/loading/success/error/signedOut` và bảo vệ dữ liệu khi đổi user/tenant.
7. Kết hợp entity của catalog với quantity ở cart mà không mutate dữ liệu nguồn.
8. Xử lý phân trang có bộ lọc, xác định rõ cách hành xử khi trang yêu cầu vượt tổng số trang.
9. Dùng `Store.selectSignal`, `store.select`/`AsyncPipe` và `@for (...; track ...)` ở template.
10. Phân biệt selector factory theo ID với selector có props đã lỗi thời; kiểm soát lifecycle của các factory.
11. Tách luồng đọc đồng bộ của selector khỏi HTTP/Effect và luồng Router.
12. Viết unit test cho projector, Store integration test, test referential equality, test scope và bài tập tính VM.

## 2. Chọn đúng chủ sở hữu cho từng dữ liệu

### 2.1. Source state không giống view model

| Thông tin | Nguồn thật | Nên ở đâu? |
| --- | --- | --- |
| `Product.id/title/priceVnd/stock` | Backend trả về | `catalog.entities`, `catalog.ids` |
| Trạng thái GET và lỗi | Action outcome của Effect | `catalog.status`, `catalog.errorCode` |
| Số lượng từng sản phẩm user đang chọn | Ý định giỏ hàng | `cart.quantities`, scoped theo phiên |
| Từ khóa, kiểu sắp xếp, trang | Ý định xem | `catalogUi` trong demo; **URL** nếu cần bookmark |
| Phiên user/tenant và quyền mua | Auth context đáng tin | `session`, không đọc query param để giả quyền |
| Danh sách đã lọc/sắp xếp | Tính từ catalog + criteria | Selector thuần |
| Một trang của danh sách | Tính từ filtered list + page | Selector thuần |
| Cột “Đã chọn”, “Có thể thêm” | Tính từ product + cart + quyền | Selector kết hợp |
| `resultCount`, `showEmpty`, `isLoading` | Tính từ state gốc | Selector VM |
| Spinner thuần cục bộ, hover, focus | Component instance | Local Signal/DOM, không cần Store global |
| HTTP request đang chạy | RxJS/NgRx Effect | Effect/service, không nằm trong selector |

**Bất biến kiến trúc:** một giá trị có thể tính chắc chắn từ state khác thì thường **không cần trở thành writable state độc lập**. Ví dụ `cart.quantities['P1']=2` và `catalog.entities['P1'].priceVnd=150000` đủ để tính 300.000 VND tạm tính cho dòng P1. Reducer không cần ghi thêm `lineTotalVnd`.

### 2.2. Tại sao không để component tự ghép bốn subscription?

```ts
// PHẢN VÍ DỤ: các bản sao writable dễ bị lệch thời điểm.
this.store.select(selectProducts).subscribe(products => {
  this.products.set(products);
});

this.store.select(selectCartQuantities).subscribe(quantities => {
  this.cart.set(quantities);
});

this.store.select(selectCatalogQuery).subscribe(query => {
  this.query.set(query);
});

// Một effect khác còn tự sửa filteredRows theo ba nguồn trên...
```

Vấn đề không chỉ là phải unsubscribe. Ba writable signal và một giá trị derived được ghi thủ công tạo **nhiều nguồn sự thật**. Các cập nhật gần nhau có thể khiến bảng dùng quantity mới nhưng giá/scope cũ. Một `createSelector` nhận các input selectors từ **Store state snapshot sau reducer** giúp tính projection từ các nguồn nhất quán tại một lần chọn.

Nếu thông tin đã ở Store và chỉ cần render, đọc trực tiếp **selector VM**; chỉ dùng Signal local cho những giá trị thật sự thuộc UI instance.

## 3. Đồ thị selector cho một màn hình

Ta chọn màn hình danh mục có phân trang **trên client**: server trả **toàn bộ bốn sản phẩm của phạm vi demo**. Điều này quan trọng: không thể sort/filter toàn bộ dataset trên client nếu API thực chỉ trả **một trang** từ hàng nghìn sản phẩm.

```mermaid
flowchart TD
  CD["catalog: entities/ids/status/scope"] --> CP["selectScopedProducts"]
  SS["session: scope/canPurchase"] --> CP
  CT["cart: quantities/scope"] --> CQ["selectScopedCartQuantities"]
  SS --> CQ
  UI["catalogUi: query/sort/page/pageSize"] --> CR["selectCriteria"]
  CP --> FS["selectFilteredSortedProducts"]
  CR --> FS
  FS --> PG["selectPageSlice"]
  CR --> PG
  PG --> ROW["selectProductRows"]
  CQ --> ROW
  SS --> ROW
  ROW --> VM["selectCatalogPageVm"]
  PG --> VM
  CR --> VM
  CD --> VM
  SS --> VM
  VM --> VIEW["Store.selectSignal → template"]
```

Hãy đọc sơ đồ theo **đầu vào nhỏ trước, đầu ra lớn sau**:

1. `selectScopedProducts` chọn danh sách sản phẩm được phép hiển thị **trong scope hiện hành**.
2. `selectFilteredSortedProducts` áp dụng từ khóa và thứ tự.
3. `selectPageSlice` tạo một trang và metadata tổng số kết quả.
4. `selectProductRows` bổ sung số lượng giỏ hàng, trạng thái hết hàng và quyền thêm.
5. `selectCatalogPageVm` ghép dữ liệu, trạng thái tải và flags thành **hợp đồng duy nhất cho template**.

Không có chiều ngược từ selector về Store. Selector **không dispatch action, không gọi HTTP, không sửa entities**, không sinh mã ngẫu nhiên.

## 4. Dữ kiện ví dụ và kết quả kỳ vọng

Giả sử user A thuộc tenant T1, scope hợp lệ của phiên này là chuỗi opaque `SCOPE-A-1`. Dữ liệu backend đã tải thành công gồm:

| ID | Tên | Giá (VND) | Tồn kho |
| --- | --- | ---: | ---: |
| P1 | Angular Nâng cao | 150.000 | 5 |
| P2 | RxJS Thực hành | 120.000 | 0 |
| P3 | Signals Trong Angular | 200.000 | 3 |
| P4 | NgRx Store | 180.000 | 2 |

Giỏ hàng local trong cùng scope:

| ID | Số lượng đã chọn |
| --- | ---: |
| P1 | 2 |
| P3 | 1 |

Bộ lọc ban đầu: từ khóa rỗng, sort giá tăng dần, `pageSize=2` và `page=1`. Khi đó kết quả toàn bộ sau sort là **P2, P1, P4, P3**; màn hình trang 1 hiển thị **P2, P1**, `totalResults=4` và `totalPages=2`.

Nếu người dùng lọc `query='angular'`, sort vẫn giá tăng dần:

- P1 và P3 có chữ “Angular” trong tên, nên danh sách là **P1, P3**.
- P1 có `inCartQuantity=2`, `lineTotalVnd=2×150.000=300.000`, còn stock=5 nên có thể thêm.
- P3 có `inCartQuantity=1`, `lineTotalVnd=1×200.000=200.000`, còn stock=3 nên có thể thêm.
- **Tạm tính của các dòng trên trang này**: 300.000 + 200.000 = **500.000 VND**.
- Nếu query chuyển thành `rxjs`, chỉ P2 khớp; P2 có stock=0 nên `canAdd=false`.
- Nếu user B đăng nhập trong cùng SPA runtime, selector không được trả lại dữ liệu có scope A chỉ vì bộ lọc vẫn giống.

> **Chú ý về tiền:** `visibleSelectedSubtotalVnd` ở bài này chỉ cộng **các dòng trên trang đang hiển thị**. Nó **không phải tổng giỏ hàng hoàn chỉnh** nếu giỏ có sản phẩm ở trang khác, dữ liệu chưa được tải hoặc giá có thể đổi. Checkout phải dùng API/quote và dữ liệu đầy đủ theo backend.

## 5. Model TypeScript: bốn slice nguồn, không nhân bản derived fields

```ts
// catalog.models.ts
export interface Product {
  readonly id: string;
  readonly title: string;
  readonly priceVnd: number;
  readonly stock: number;
}

export type LoadStatus = 'idle' | 'loading' | 'success' | 'error';
export type CatalogErrorCode = 'network' | 'permission' | 'invalid_response';

export interface CatalogState {
  readonly ids: readonly string[];
  readonly entities: Readonly<Record<string, Product>>;
  readonly status: LoadStatus;
  readonly errorCode: CatalogErrorCode | null;
  readonly scopeKey: string | null;
  readonly activeRequestId: string | null;
}

export interface CartState {
  readonly quantities: Readonly<Record<string, number>>;
  readonly scopeKey: string | null;
}

export type CatalogSort = 'priceAsc' | 'priceDesc' | 'titleAsc';

export interface CatalogUiState {
  readonly query: string;
  readonly sort: CatalogSort;
  readonly page: number;
  readonly pageSize: number;
}

export interface SessionState {
  readonly scopeKey: string | null;
  readonly canPurchase: boolean;
}

export const initialCatalogState: CatalogState = {
  ids: [],
  entities: {},
  status: 'idle',
  errorCode: null,
  scopeKey: null,
  activeRequestId: null
};

export const initialCartState: CartState = {
  quantities: {},
  scopeKey: null
};

export const initialCatalogUiState: CatalogUiState = {
  query: '',
  sort: 'priceAsc',
  page: 1,
  pageSize: 2
};

export const initialSessionState: SessionState = {
  scopeKey: null,
  canPurchase: false
};
```

**Vì sao dùng cả `ids` và `entities`?** Mảng ID giữ tập/thứ tự gốc của backend; dictionary cho phép tra sản phẩm theo ID. Điều này thuận tiện để minh họa selector join. Với nhiều entity, NgRx Entity adapter có thể tạo sẵn cấu trúc và selectors tương ứng (mục 16).

**Vì sao `scopeKey` ở cả catalog và cart?** Chỉ có session hiện hành là chưa đủ để xác định một entry cũ có còn thuộc người hiện tại hay không. Source slice cần biết **dữ liệu nó đang nắm thuộc scope nào**, để selector từ chối ghép sai khi thay phiên.

`scopeKey` ở đây là ID phiên/tenant giả lập đã được **auth layer xác nhận**, không phải token hoặc secret. UI không được tự dựng scope từ query param để “lấy quyền”. Backend vẫn là nơi thực thi authz.

## 6. Action và reducer: nguồn dữ liệu được cập nhật thế nào?

Đây là phần chuẩn bị đủ để ví dụ selector tự chứa. Trọng tâm bài vẫn là **đọc/ghép state**, nhưng cần thấy reducer thay đổi source gì và **không lưu view model**.

### 6.1. Action có ngữ nghĩa rõ

```ts
// catalog.actions.ts
import {
  createActionGroup,
  props
} from '@ngrx/store';
import {
  CatalogErrorCode,
  CatalogSort,
  Product
} from './catalog.models';

// Event này phải do auth/session coordinator đáng tin phát.
export const SessionActions = createActionGroup({
  source: 'Session',
  events: {
    'Changed': props<{
      scopeKey: string | null;
      canPurchase: boolean;
    }>()
  }
});

export const CatalogApiActions = createActionGroup({
  source: 'Catalog API',
  events: {
    'Load Started': props<{
      scopeKey: string;
      requestId: string;
    }>(),
    'Load Succeeded': props<{
      scopeKey: string;
      requestId: string;
      products: readonly Product[];
    }>(),
    'Load Failed': props<{
      scopeKey: string;
      requestId: string;
      errorCode: CatalogErrorCode;
    }>()
  }
});

export const CatalogUiActions = createActionGroup({
  source: 'Catalog Page',
  events: {
    'Filters Changed': props<{
      query: string;
      sort: CatalogSort;
    }>(),
    'Page Changed': props<{
      page: number;
    }>()
  }
});

export const CartActions = createActionGroup({
  source: 'Cart Page',
  events: {
    'Quantity Set': props<{
      scopeKey: string;
      productId: string;
      quantity: number;
    }>()
  }
});
```

`Load Started`/`Load Succeeded`/`Load Failed` mang `scopeKey` và `requestId` để reducer chặn kết quả cũ; `Session Changed` xóa dữ liệu private của phiên trước. Trong ứng dụng thực, các action API outcome nên do adapter/Effect đã validate dữ liệu đầu vào phát; reducer vẫn kiểm tra invariants quan trọng.

### 6.2. Reducer catalog: kết quả API là state nguồn

```ts
// catalog.reducer.ts
import { createReducer, on } from '@ngrx/store';
import {
  CatalogApiActions,
  SessionActions
} from './catalog.actions';
import {
  CatalogState,
  Product,
  initialCatalogState
} from './catalog.models';

export const catalogReducer = createReducer(
  initialCatalogState,

  on(SessionActions.changed, (_state, { scopeKey }): CatalogState => ({
    ...initialCatalogState,
    scopeKey
  })),

  on(
    CatalogApiActions.loadStarted,
    (state, { scopeKey, requestId }): CatalogState => {
      if (!scopeKey || scopeKey !== state.scopeKey) return state;

      return {
        ...state,
        ids: [],
        entities: {},
        status: 'loading',
        errorCode: null,
        activeRequestId: requestId
      };
    }
  ),

  on(
    CatalogApiActions.loadSucceeded,
    (state, { scopeKey, requestId, products }): CatalogState => {
      if (
        state.scopeKey !== scopeKey ||
        state.activeRequestId !== requestId ||
        state.status !== 'loading'
      ) {
        return state;
      }

      const ids: string[] = [];
      const entities: Record<string, Product> = {};

      for (const product of products) {
        // Dữ kiện cần được validate ở API adapter/Effect trước.
        // Pattern demo tránh key prototype không hợp lệ.
        if (!/^[A-Za-z0-9][A-Za-z0-9_-]{0,63}$/.test(product.id)) {
          continue;
        }

        if (!Object.prototype.hasOwnProperty.call(entities, product.id)) {
          ids.push(product.id);
        }

        entities[product.id] = product;
      }

      return {
        ...state,
        ids,
        entities,
        status: 'success',
        errorCode: null,
        activeRequestId: null
      };
    }
  ),

  on(
    CatalogApiActions.loadFailed,
    (state, { scopeKey, requestId, errorCode }): CatalogState => {
      if (
        state.scopeKey !== scopeKey ||
        state.activeRequestId !== requestId ||
        state.status !== 'loading'
      ) {
        return state;
      }

      return {
        ...state,
        status: 'error',
        errorCode,
        activeRequestId: null
      };
    }
  )
);
```

Mỗi action của reducer trả state mới bất biến; `catalog.entities` chỉ chứa **facts từ backend**, không chứa `filteredRows` hay `resultCount`. Đối với sản phẩm thật, API adapter cần validate ID, price, stock, số nguyên, quyền và giới hạn trước khi dispatch. Guard dựa trên request ID/scope không tự thay thế việc backend bảo vệ endpoint.

### 6.3. Reducer giỏ hàng và tiêu chí hiển thị

```ts
// cart-and-ui.reducers.ts
import { createReducer, on } from '@ngrx/store';
import {
  CartActions,
  CatalogUiActions,
  SessionActions
} from './catalog.actions';
import {
  CartState,
  CatalogUiState,
  SessionState,
  initialCartState,
  initialCatalogUiState,
  initialSessionState
} from './catalog.models';

export const cartReducer = createReducer(
  initialCartState,

  on(SessionActions.changed, (_state, { scopeKey }): CartState => ({
    quantities: {},
    scopeKey
  })),

  on(
    CartActions.quantitySet,
    (state, { scopeKey, productId, quantity }): CartState => {
      if (
        !scopeKey ||
        state.scopeKey !== scopeKey ||
        !Number.isSafeInteger(quantity) ||
        quantity < 0 ||
        quantity > 99
      ) {
        return state;
      }

      if ((state.quantities[productId] ?? 0) === quantity) {
        return state;
      }

      if (quantity === 0) {
        const { [productId]: _removed, ...remaining } = state.quantities;

        return { ...state, quantities: remaining };
      }

      return {
        ...state,
        quantities: {
          ...state.quantities,
          [productId]: quantity
        }
      };
    }
  )
);

export const catalogUiReducer = createReducer(
  initialCatalogUiState,

  on(SessionActions.changed, (): CatalogUiState =>
    initialCatalogUiState
  ),

  on(
    CatalogUiActions.filtersChanged,
    (state, { query, sort }): CatalogUiState => {
      const normalized = query.trim().slice(0, 80);

      if (
        normalized === state.query &&
        sort === state.sort &&
        state.page === 1
      ) {
        return state;
      }

      return { ...state, query: normalized, sort, page: 1 };
    }
  ),

  on(
    CatalogUiActions.pageChanged,
    (state, { page }): CatalogUiState =>
      Number.isSafeInteger(page) && page >= 1 && page !== state.page
        ? { ...state, page }
        : state
  )
);

export const sessionReducer = createReducer(
  initialSessionState,

  on(
    SessionActions.changed,
    (_state, { scopeKey, canPurchase }): SessionState => ({
      scopeKey,
      canPurchase: scopeKey !== null && canPurchase
    })
  )
);
```

Giới hạn 99 ở cart chỉ là guard nội bộ chống input số lớn bất thường; **nó không kiểm tra tồn kho** vì cart reducer không sở hữu catalog. UI sẽ dẫn xuất `canAdd` từ join catalog + cart, còn thao tác đặt hàng thực phải được backend kiểm tra.

**Không gộp dữ liệu dẫn xuất vào reducer:** việc thay `query` hay `page` chỉ cập nhật `catalogUi`; catalog và cart không cần bị viết lại để “đồng bộ danh sách đã lọc”.

## 7. `createFeature`: selector nguồn làm nền tảng

NgRx `createFeature` đăng ký một **feature name** và reducer, đồng thời tạo selector cho các field của state. Các feature tên khác nhau có thể có field trùng tên như `scopeKey` mà vẫn chọn đúng slice.

```ts
// catalog.features.ts
import { createFeature } from '@ngrx/store';
import { catalogReducer } from './catalog.reducer';
import {
  cartReducer,
  catalogUiReducer,
  sessionReducer
} from './cart-and-ui.reducers';

export const catalogFeature = createFeature({
  name: 'catalog',
  reducer: catalogReducer
});

export const cartFeature = createFeature({
  name: 'cart',
  reducer: cartReducer
});

export const catalogUiFeature = createFeature({
  name: 'catalogUi',
  reducer: catalogUiReducer
});

export const sessionFeature = createFeature({
  name: 'session',
  reducer: sessionReducer
});
```

Trong các phiên bản NgRx tương thích với `createFeature`, những selector gốc cần dùng gồm:

| Feature | Selector | Giá trị |
| --- | --- | --- |
| `catalogFeature` | `selectCatalogState` | Toàn slice catalog |
| `catalogFeature` | `selectIds`, `selectEntities` | Mảng ID và dictionary sản phẩm |
| `catalogFeature` | `selectStatus`, `selectErrorCode` | Trạng thái GET và lỗi |
| `cartFeature` | `selectCartState`, `selectQuantities` | State cart hoặc map quantity |
| `catalogUiFeature` | `selectQuery`, `selectSort`, `selectPage`, `selectPageSize` | Tiêu chí UI |
| `sessionFeature` | `selectScopeKey`, `selectCanPurchase` | Scope và quyền mua |

Tên selector sinh ra theo tên property, có quy tắc camel-case; hãy kiểm tra type autocomplete khi dùng NgRx phiên bản dự án. Không nhầm `catalogFeature.selectCatalogState` với `catalogFeature.selectEntities`: đầu vào càng rộng, projector downstream càng dễ chạy lại khi field không liên quan đổi.

### 7.1. Đăng ký tương ứng với feature name

```ts
// app.config.ts
import { ApplicationConfig } from '@angular/core';
import { provideStore, provideState } from '@ngrx/store';
import {
  catalogFeature,
  cartFeature,
  catalogUiFeature,
  sessionFeature
} from './catalog.features';

export const appConfig: ApplicationConfig = {
  providers: [
    provideStore(),
    provideState(catalogFeature),
    provideState(cartFeature),
    provideState(catalogUiFeature),
    provideState(sessionFeature)
  ]
};
```

Đây là phần **Store state**. Muốn Effect gọi HTTP, đăng ký thêm `provideEffects`, `provideHttpClient` và service/route tương ứng. Không vừa đăng ký một feature ở root vừa đăng ký trùng ở route mà chưa hiểu lifecycle.

### 7.2. Tại sao không đọc state bằng string trong mọi component?

```ts
// PHẢN VÍ DỤ: component biết cấu trúc sâu của global state.
store.select(state =>
  state.catalog.entities['P1']?.priceVnd
);
```

Đoạn này phụ thuộc trực tiếp shape root và dễ lặp logic ở nhiều màn hình. Một selector được đặt tên rõ, dựa trên feature selectors, giúp tái sử dụng, test, đổi cấu trúc và memoization có chủ đích.

## 8. Selector 1: chọn sản phẩm và giỏ hàng đúng session

Một selector không chỉ “lấy field”; nó có thể bảo vệ **sự nhất quán giữa các slice**. Catalog và cart đều lưu scope của dữ liệu mà chúng đang giữ. Session chứa scope hiện hành.

```ts
// catalog.selectors.ts — phần 1
import { createSelector } from '@ngrx/store';
import {
  catalogFeature,
  cartFeature,
  catalogUiFeature,
  sessionFeature
} from './catalog.features';
import { Product } from './catalog.models';

const EMPTY_PRODUCTS: readonly Product[] = Object.freeze([]);
const EMPTY_QUANTITIES: Readonly<Record<string, number>> =
  Object.freeze({});

export const selectScopedProducts = createSelector(
  catalogFeature.selectCatalogState,
  sessionFeature.selectScopeKey,
  (catalog, scopeKey): readonly Product[] => {
    if (
      scopeKey === null ||
      catalog.scopeKey !== scopeKey
    ) {
      return EMPTY_PRODUCTS;
    }

    return catalog.ids.flatMap(id => {
      const product = catalog.entities[id];
      return product ? [product] : [];
    });
  }
);

export const selectScopedQuantities = createSelector(
  cartFeature.selectCartState,
  sessionFeature.selectScopeKey,
  (cart, scopeKey): Readonly<Record<string, number>> =>
    scopeKey !== null && cart.scopeKey === scopeKey
      ? cart.quantities
      : EMPTY_QUANTITIES
);
```

**Điều đáng chú ý:**

- Sản phẩm scope A **không** được ghép vào giỏ scope B.
- Selector trả giá trị empty ổn định khi scope không khớp, thay vì tạo `[]`/`{}` mới vô cớ ở mỗi lần projector chạy.
- `catalog.ids` định nghĩa thứ tự nguồn; `entities` cung cấp lookup O(1) trung bình theo ID.
- `selectScopedProducts` không sửa bất kỳ object Product nào và không làm HTTP.
- **Đây chỉ là guard hiển thị.** Store/cache vẫn phải reset/invalidate ở auth boundary; backend vẫn phải xác thực quyền. Không được coi filter ở selector là ranh giới bảo mật.

### 8.1. Vì sao selector không tự gọi `store.select`?

`createSelector` được xây từ **các selector con**. Nó nhận giá trị đã chọn vào projector:

```ts
const selectExample = createSelector(
  catalogFeature.selectStatus,
  sessionFeature.selectCanPurchase,
  (status, canPurchase) =>
    status === 'success' && canPurchase
);
```

Projector chỉ phụ thuộc `status` và `canPurchase`. Không `inject(Store)` hay `store.select(...).subscribe(...)` ở bên trong selector. Làm thế sẽ trộn read projection với subscription lifecycle và dễ tạo dependency ngầm.

## 9. Selector 2: tổ hợp query + sort một cách thuần

Một screen VM tốt thường có **selector con nhỏ có tên nghĩa rõ**. Ta tạo criteria, sau đó lọc và sort trên tập sản phẩm đã đúng scope.

```ts
// catalog.selectors.ts — phần 2
import { createSelector } from '@ngrx/store';
import { CatalogSort, Product } from './catalog.models';

export interface CatalogCriteria {
  readonly query: string;
  readonly sort: CatalogSort;
  readonly page: number;
  readonly pageSize: number;
}

export const selectCatalogCriteria = createSelector(
  catalogUiFeature.selectQuery,
  catalogUiFeature.selectSort,
  catalogUiFeature.selectPage,
  catalogUiFeature.selectPageSize,
  (query, sort, page, pageSize): CatalogCriteria => ({
    query,
    sort,
    page,
    pageSize
  })
);

export const selectFilteredSortedProducts = createSelector(
  selectScopedProducts,
  catalogUiFeature.selectQuery,
  catalogUiFeature.selectSort,
  (
    products,
    query,
    sort
  ): readonly Product[] => {
    const needle = query.trim().toLocaleLowerCase('vi');

    const filtered = needle
      ? products.filter(product =>
          product.title.toLocaleLowerCase('vi').includes(needle)
        )
      : [...products];

    return filtered.sort((a, b) => {
      if (sort === 'titleAsc') {
        return a.title.localeCompare(b.title, 'vi') ||
          a.id.localeCompare(b.id);
      }

      const sign = sort === 'priceDesc' ? -1 : 1;
      const byPrice = sign * (a.priceVnd - b.priceVnd);

      return byPrice || a.id.localeCompare(b.id);
    });
  }
);
```

### 9.1. Vì sao copy array trước khi sort?

`Array.prototype.sort` **mutate array**. Nếu gọi `products.sort(...)` trên mảng từ Store, bạn có thể vô tình sửa source state của selector khác, phá memoization và runtime immutability. Ở đây `filter` tạo array mới; khi không lọc cũng dùng `[...products]` trước khi sort.

### 9.2. Thứ tự khi giá bằng nhau

Để output ổn định, comparator dùng `id` làm tie-breaker khi hai sản phẩm có cùng giá. Với sort theo tiếng Việt `localeCompare('vi')`, chính sách collation/ICU của môi trường có thể thay đổi. Nếu cần deterministic replay cho quyết định **nghiệp vụ quan trọng**, không dựa vào UI collation của browser như nguồn chân lý; backend cần quy tắc versioned.

### 9.3. Tìm kiếm dấu tiếng Việt

`toLocaleLowerCase('vi')` xử lý case, **không tự loại bỏ dấu**. Ví dụ `'nang cao'` chưa chắc khớp `'Nâng cao'`. Nếu sản phẩm yêu cầu tìm không dấu, hãy xác định thuật toán normalize Unicode có test riêng và dùng cùng quy tắc trên server/client; không dựa vào một phép so sánh tình cờ.

### 9.4. Khi server mới là nơi phải lọc/sắp xếp

Nếu backend trả **chỉ trang 3 của 10.000 sản phẩm**, selector này chỉ lọc và sort được **những item trang 3 đã tải**, không thể tự biết totalResults toàn bộ. Lúc đó criteria nên đi vào request key của Effect, backend cung cấp `items/total/page`; selector VM chỉ tổ chức **metadata response hiện hành** với cart/session, không thay thế server pagination bằng client `slice`.

## 10. Selector 3: phân trang và dữ liệu dẫn xuất

Ở ví dụ nhỏ này, client có tất cả sản phẩm. Ta lấy trang bằng `slice` và **không ghi lại `pageItems` vào Store**.

```ts
// catalog.selectors.ts — phần 3
export interface CatalogPageSlice {
  readonly items: readonly Product[];
  readonly totalResults: number;
  readonly page: number;
  readonly totalPages: number;
  readonly pageSize: number;
}

export const selectPageSlice = createSelector(
  selectFilteredSortedProducts,
  catalogUiFeature.selectPage,
  catalogUiFeature.selectPageSize,
  (sorted, requestedPage, requestedSize): CatalogPageSlice => {
    const pageSize = Math.max(1, requestedSize);
    const totalResults = sorted.length;
    const totalPages = Math.max(
      1,
      Math.ceil(totalResults / pageSize)
    );

    const page = Math.min(
      totalPages,
      Math.max(1, requestedPage)
    );

    const start = (page - 1) * pageSize;

    return {
      items: sorted.slice(start, start + pageSize),
      totalResults,
      page,
      totalPages,
      pageSize
    };
  }
);
```

### 10.1. Vì sao `totalPages=1` khi không có kết quả?

Đây là quy ước UI minh họa: một màn hình empty có “trang hiển thị số 1” nhưng không có item. Một sản phẩm khác có thể quy ước `totalPages=0`. **Quan trọng là contract nhất quán**, test trường hợp 0 kết quả và không render nút Next không hợp lệ.

### 10.2. Requested page khác effective page

Giả sử user đang yêu cầu trang 4 nhưng đổi filter chỉ còn 2 item, `pageSize=2`. Selector tính `page=1` là **effective page** cho view, trong khi `catalogUi.page` vẫn có thể là 4.

Điều này không tạo side effect và không ghi ngược Store. Ở ví dụ, action `Filters Changed` tự đặt `page=1` để hạn chế trường hợp ấy. Nếu data từ backend đổi làm page vượt range, coordinator có thể dispatch một action chuẩn hóa trang hoặc sửa URL **có chủ đích**. **Selector không được tự dispatch** khi thấy trang không hợp lệ.

### 10.3. Cẩn thận với cấp phát array

`sorted.slice(...)` tạo array mới khi **projector chạy**, nhưng `createSelector` ghi nhớ output khi input của nó không đổi. Vì thế nhiều action không liên quan tới danh sách, trang hoặc page size **không bắt buộc tạo lại** page items. Nếu input selector bị viết sai và cứ trả một array mới, memoization ở tầng sau sẽ kém hiệu quả.

## 11. Selector 4: join sản phẩm với cart và quyền mua

Một Product chỉ biết `stock` và `priceVnd`; quantity nằm ở feature cart. Không nên copy quantity vào từng Product trong reducer catalog. Ta tạo **row VM** cho màn hình.

```ts
// catalog.selectors.ts — phần 4
export interface CatalogRowVm {
  readonly id: string;
  readonly title: string;
  readonly priceVnd: number;
  readonly stock: number;
  readonly inCartQuantity: number;
  readonly lineTotalVnd: number;
  readonly isOutOfStock: boolean;
  readonly canAdd: boolean;
}

export const selectProductRows = createSelector(
  selectPageSlice,
  selectScopedQuantities,
  sessionFeature.selectCanPurchase,
  (
    page,
    quantities,
    canPurchase
  ): readonly CatalogRowVm[] =>
    page.items.map(product => {
      const inCartQuantity = quantities[product.id] ?? 0;

      return {
        id: product.id,
        title: product.title,
        priceVnd: product.priceVnd,
        stock: product.stock,
        inCartQuantity,
        lineTotalVnd: inCartQuantity * product.priceVnd,
        isOutOfStock: product.stock === 0,
        canAdd: canPurchase && inCartQuantity < product.stock
      };
    })
);
```

Bảng sản phẩm bây giờ có thể render trực tiếp `row.inCartQuantity` và `row.canAdd` mà không cần template truy cập nhiều Store slices. **Dữ liệu nguồn vẫn chỉ có một nơi giữ**: quantity ở cart, giá/stock ở catalog, quyền ở session.

### 11.1. Vì sao không trả object Product rồi sửa thêm field?

```ts
// PHẢN VÍ DỤ: mutate entity từ Store.
for (const product of selectedProducts) {
  (product as Product & { inCartQuantity: number })
    .inCartQuantity = quantities[product.id] ?? 0;
}
```

Đây là mutation của object nguồn. Các selector khác có thể nhìn thấy thuộc tính ngoài ý muốn; runtime checks/readonly không phải lúc nào cũng chặn được cast. Mẫu `map(product => ({...}))` trả object VM mới, **không sửa Product**.

### 11.2. Cột “Có thể thêm” chưa phải kiểm tra mua hàng cuối

`canAdd` chỉ là gợi ý UX từ stock đã tải và quantity local. Tồn kho có thể đổi trước khi backend nhận request; một user khác có thể mua hết hàng. Với mutation giỏ hàng/đặt hàng thực, **server phải xác nhận** số lượng, giá, quyền và revision theo hợp đồng.

### 11.3. Không tính sai tổng giỏ từ một trang

Nếu có 4 sản phẩm toàn bộ nhưng màn hình đang hiển thị 2, `lineTotalVnd` của hai dòng đang nhìn thấy **không đại diện cả giỏ**. Một selector tổng giỏ thực phải dựa trên **toàn bộ cart lines và nguồn giá chính thức hoặc quote server**. Ở bài này ta chỉ tính `visibleSelectedSubtotalVnd` và đặt tên rõ hạn chế đó.

## 12. Selector 5: hợp đồng view model cho toàn màn hình

VM cuối cùng kết hợp **criteria, phân trang, rows, trạng thái tải và session**. Component không cần tự ghép `isLoading` bằng một Signal riêng hoặc đoán empty từ độ dài array trong lúc còn loading.

```ts
// catalog.selectors.ts — phần 5
export type CatalogScreenStatus =
  | 'signedOut'
  | 'idle'
  | 'loading'
  | 'success'
  | 'error';

export interface CatalogPageVm {
  readonly criteria: CatalogCriteria;
  readonly scopeKey: string | null;
  readonly status: CatalogScreenStatus;
  readonly errorCode: CatalogErrorCode | null;
  readonly rows: readonly CatalogRowVm[];
  readonly totalResults: number;
  readonly page: number;
  readonly totalPages: number;
  readonly isLoading: boolean;
  readonly showEmpty: boolean;
  readonly showError: boolean;
  readonly visibleSelectedSubtotalVnd: number;
}

const EMPTY_ROWS: readonly CatalogRowVm[] = Object.freeze([]);

export const selectCatalogPageVm = createSelector(
  selectCatalogCriteria,
  selectPageSlice,
  selectProductRows,
  catalogFeature.selectStatus,
  catalogFeature.selectErrorCode,
  catalogFeature.selectScopeKey,
  sessionFeature.selectScopeKey,
  (
    criteria,
    pageSlice,
    rows,
    loadStatus,
    errorCode,
    catalogScopeKey,
    sessionScopeKey
  ): CatalogPageVm => {
    const validScope =
      sessionScopeKey !== null &&
      catalogScopeKey === sessionScopeKey;

    const status: CatalogScreenStatus =
      sessionScopeKey === null
        ? 'signedOut'
        : validScope
          ? loadStatus
          : 'idle';

    const showResults = status === 'success';
    const visibleRows = showResults ? rows : EMPTY_ROWS;

    return {
      criteria,
      scopeKey: sessionScopeKey,
      status,
      errorCode: status === 'error' ? errorCode : null,
      rows: visibleRows,
      totalResults: showResults ? pageSlice.totalResults : 0,
      page: pageSlice.page,
      totalPages: showResults ? pageSlice.totalPages : 1,
      isLoading: status === 'loading',
      showEmpty:
        status === 'success' &&
        pageSlice.totalResults === 0,
      showError: status === 'error',
      visibleSelectedSubtotalVnd: visibleRows.reduce(
        (sum, row) => sum + row.lineTotalVnd,
        0
      )
    };
  }
);
```

### 12.1. Điểm mạnh của một screen VM

| Câu hỏi của template | Thuộc tính VM |
| --- | --- |
| Có đang đăng nhập không? | `status==='signedOut'` |
| GET đang chạy? | `isLoading` |
| Server trả về mảng rỗng thành công? | `showEmpty` |
| Không tải được dữ liệu? | `showError`, `errorCode` |
| Trang đang hiển thị? | `page`, `totalPages` |
| Mỗi dòng có thể thêm vào giỏ? | `row.canAdd` |
| Cần hiển thị subtotal nào? | `visibleSelectedSubtotalVnd`, có tên giới hạn rõ |

Đây là **hợp đồng giữa Store và màn hình**, chứ không phải mô hình nghiệp vụ cần được ghi vào database. Một màn hình khác có thể tạo VM khác trên cùng những source selectors để không lôi UI-specific flags vào state global.

### 12.2. Vì sao có cả `status` và các flag?

`status` là nguồn biểu đạt đầy đủ, còn `isLoading`/`showEmpty`/`showError` là các **alias dẫn xuất tiện cho template**. Chúng được tính trong selector, không lưu riêng thành Store fields, nên không tạo inconsistency giữa reducer updates.

### 12.3. Đừng kết luận `products.length===0` luôn là “Không tìm thấy”

Một mảng rỗng có thể xuất hiện trong `idle`, `loading`, `error`, `signedOut` hoặc `success`. Chỉ khi **`status==='success'` và `totalResults===0`** mới hiển thị empty-state tìm kiếm. Những trạng thái khác cần thông báo khác nhau.

### 12.4. Tại sao không trả data của scope cũ trong lúc scope mới chưa tải?

`validScope` kiểm tra `catalog.scopeKey` khớp `session.scopeKey`. Nếu session đổi nhưng reducer/catalog chưa kịp reset theo thứ tự kỳ vọng, selector vẫn có một lớp guard hiển thị. Tuy vậy, dữ liệu riêng tư **phải được xóa khỏi Store/cache** theo chính sách logout; selector không phải ranh giới bảo mật thực sự.

## 13. Angular component: đọc VM bằng `Store.selectSignal`

Component không cần biết có bốn feature Store bên dưới. Nó chỉ đọc một Signal VM và dispatch **ý định người dùng**.

```ts
// catalog-page.component.ts
import {
  ChangeDetectionStrategy,
  Component,
  inject
} from '@angular/core';
import { Store } from '@ngrx/store';
import {
  CartActions,
  CatalogUiActions
} from './catalog.actions';
import { CatalogSort } from './catalog.models';
import {
  CatalogRowVm,
  selectCatalogPageVm
} from './catalog.selectors';

@Component({
  selector: 'app-catalog-page',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <h1>Danh mục sản phẩm</h1>

    @if (vm(); as model) {
      <label>
        Từ khóa
        <input #queryInput [value]="model.criteria.query" />
      </label>
      <button (click)="setQuery(queryInput.value)">Tìm</button>

      <button (click)="setSort('priceAsc')">Giá tăng</button>
      <button (click)="setSort('priceDesc')">Giá giảm</button>
      <button (click)="setSort('titleAsc')">Tên A-Z</button>

      @if (model.status === 'signedOut') {
        <p>Đăng nhập để xem danh mục của phiên này.</p>
      } @else if (model.isLoading) {
        <p>Đang tải sản phẩm...</p>
      } @else if (model.showError) {
        <p role="alert">Không thể tải danh mục.</p>
      } @else if (model.status === 'idle') {
        <p>Chưa tải danh mục.</p>
      } @else if (model.showEmpty) {
        <p>Không có sản phẩm phù hợp.</p>
      } @else if (model.status === 'success') {
        <p>
          {{ model.totalResults }} kết quả;
          trang {{ model.page }}/{{ model.totalPages }}
        </p>

        <ul>
          @for (row of model.rows; track row.id) {
            <li>
              <strong>{{ row.title }}</strong>
              — {{ row.priceVnd }} VND
              — Đã chọn {{ row.inCartQuantity }}
              <button
                [disabled]="!row.canAdd"
                (click)="addOne(row)"
              >
                Thêm
              </button>
            </li>
          }
        </ul>

        <p>
          Tạm tính các dòng hiện trên trang:
          {{ model.visibleSelectedSubtotalVnd }} VND
        </p>

        <button
          [disabled]="model.page <= 1"
          (click)="setPage(model.page - 1)"
        >Trang trước</button>

        <button
          [disabled]="model.page >= model.totalPages"
          (click)="setPage(model.page + 1)"
        >Trang sau</button>
      }
    }
  `
})
export class CatalogPageComponent {
  private readonly store = inject(Store);

  readonly vm = this.store.selectSignal(selectCatalogPageVm);

  setQuery(query: string): void {
    this.store.dispatch(
      CatalogUiActions.filtersChanged({
        query,
        sort: this.vm().criteria.sort
      })
    );
  }

  setSort(sort: CatalogSort): void {
    this.store.dispatch(
      CatalogUiActions.filtersChanged({
        query: this.vm().criteria.query,
        sort
      })
    );
  }

  setPage(page: number): void {
    if (
      page < 1 ||
      page > this.vm().totalPages ||
      !Number.isSafeInteger(page)
    ) {
      return;
    }

    this.store.dispatch(CatalogUiActions.pageChanged({ page }));
  }

  addOne(row: CatalogRowVm): void {
    const model = this.vm();

    if (!model.scopeKey || !row.canAdd) return;

    this.store.dispatch(
      CartActions.quantitySet({
        scopeKey: model.scopeKey,
        productId: row.id,
        quantity: row.inCartQuantity + 1
      })
    );
  }
}
```

**Quan trọng:** component chỉ phát action. Nó **không** gọi `vm.set(...)`, không tự lấy bốn selector rồi ghép bằng `combineLatest` trong mỗi handler, và không coi `row.canAdd` là bằng chứng backend đã bán được hàng.

### 13.1. `selectSignal` có thay thế NgRx Store không?

Không. `Store.selectSignal(selectCatalogPageVm)` trả một Angular Signal **đọc projection của Store**. Source state vẫn được thay bởi reducer khi action dispatch. Component có thể dùng VM trong `computed` cục bộ khác nếu đó thật sự là phần trình bày riêng của component, nhưng tránh tạo writable copy của `rows`/`status`.

### 13.2. Alternative: Observable + `AsyncPipe`

```ts
// Trong component standalone đã import AsyncPipe:
readonly vm$ = this.store.select(selectCatalogPageVm);
```

```html
@if (vm$ | async; as model) {
  <p>{{ model.totalResults }} kết quả</p>
}
```

`AsyncPipe` subscribe/unsubscribe theo vòng đời view, đánh dấu thay đổi cho Angular. Đây vẫn là cách hợp lệ nếu codebase dùng RxJS làm giao diện đọc. Đừng thêm một `subscribe` thủ công chỉ để copy `vm$` vào `signal()`.

### 13.3. Vì sao dùng `@for (...; track row.id)`?

Khi VM tính ra một array mới sau khi cart thay đổi, `@for` với key `row.id` giúp Angular nhận diện từng dòng để tái sử dụng DOM theo ID, thay vì dựa trên identity của row object. Tuy nhiên `track` **không ngăn projector chạy** hoặc đảm bảo mọi child component bỏ qua update. Tối ưu selector memoization và presentation rendering là **hai tầng khác nhau**.

## 14. Giữ selector thuần, HTTP và Router ở đúng ranh giới

### 14.1. Selector không phải Effect

```ts
// PHẢN VÍ DỤ: selector tạo HTTP và trả Observable.
const selectBadVm = createSelector(
  catalogFeature.selectStatus,
  status => status === 'loading'
    ? http.get('/api/products')
    : []
);
```

Mỗi lần projector chạy có thể tạo Observable mới, khiến việc subscribe/teardown bị phụ thuộc vào consumer. Selector phải là phép tính **đồng bộ và không có side effect**; HTTP thuộc Effect/service có owner.

### 14.2. Effect gửi dữ kiện đã tải vào state nguồn

Một Effect GET latest-only có thể điều phối request theo `Load Started` và `Session Changed`, rồi phát outcome có correlation ID:

```ts
// catalog.effects.ts — ví dụ nguyên lý
import { Injectable, inject } from '@angular/core';
import { Actions, createEffect, ofType } from '@ngrx/effects';
import {
  EMPTY,
  catchError,
  map,
  of,
  switchMap
} from 'rxjs';
import {
  CatalogApiActions,
  SessionActions
} from './catalog.actions';
import { CatalogApi } from './catalog.api';

@Injectable()
export class CatalogEffects {
  private readonly actions$ = inject(Actions);
  private readonly api = inject(CatalogApi);

  readonly load$ = createEffect(() =>
    this.actions$.pipe(
      ofType(
        CatalogApiActions.loadStarted,
        SessionActions.changed
      ),
      switchMap(action => {
        if (action.type === SessionActions.changed.type) {
          // Hủy GET của scope cũ, không phát outcome ở nhánh này.
          return EMPTY;
        }

        const { scopeKey, requestId } = action;

        return this.api.loadAll().pipe(
          map(products =>
            CatalogApiActions.loadSucceeded({
              scopeKey,
              requestId,
              products
            })
          ),
          catchError(() =>
            of(CatalogApiActions.loadFailed({
              scopeKey,
              requestId,
              errorCode: 'network'
            }))
          )
        );
      })
    )
  );
}
```

Ví dụ giả định `CatalogApi.loadAll()` trả `Observable<readonly Product[]>` đã được validate ở adapter, và API dùng authentication của request context — **không** tin `scopeKey` từ action như thông tin phân quyền gửi lên server. Ở ứng dụng thật có thể phân loại 403, response sai schema và network để trả `errorCode` phù hợp.

**Nếu chỉ reset Store khi logout nhưng không để Effect nhận `Session Changed`**, GET cũ có thể vẫn active. Reducer guard ID/scope chặn ghi state, nhưng hủy subscription phù hợp giúp tiết kiệm tài nguyên. `switchMap` phù hợp với GET latest-only; với mutation POST/PUT cần chọn `concatMap`, `mergeMap` hoặc `exhaustMap` theo hợp đồng nghiệp vụ, không giả định client abort làm rollback server.

### 14.3. Query trong URL hay trong Store?

Trong demo, `catalogUi.query/sort/page` nằm ở Store để minh họa selector composition. Nếu màn hình phải hỗ trợ **deep link, bookmark, Back/Forward**, URL thường là nguồn chuẩn cho filter/sort/page. Khi đó:

- Router `queryParamMap` (hoặc NgRx Router Store) cung cấp criteria đã parse và validate.
- Có thể tạo selector kết hợp route criteria với catalog/cart/session thay cho `catalogUi`.
- Không đồng thời để Router → Store → Router qua các effect không có guard, tạo vòng hoặc state cạnh tranh.
- Cache GET cần key theo criteria và auth scope; **selector memoization không thay HTTP cache**.

### 14.4. Derived VM và data cache không giống nhau

`createSelector` thường nhớ kết quả projector gần nhất dựa vào input references. Nó không tự lưu nhiều response theo query, không đặt TTL, không invalidate theo mutation, không bảo vệ cross-user cache và không có network revalidation. Cache backend response phải được thiết kế riêng ở service/Effect/Store với key, scope, freshness và invalidation.

## 15. Memoization, tham chiếu và chi phí tính toán

### 15.1. `createSelector` nhớ gì?

Về khái niệm, mỗi selector có:

```text
Input selectors -> [arg1, arg2, ...] -> projector -> result
                                  ^
                          so sánh với input trước
```

Khi **các input selector trả cùng giá trị/tham chiếu**, projector mặc định thường không cần chạy lại và selector trả lại result đã ghi nhớ. Với object/array, so sánh thường là **tham chiếu**, không phải deep equality.

Không nên phát biểu “một action bất kỳ luôn tính lại mọi selector”: điều đó không đúng nếu reducer không thay đổi slice input và selectors được cấu trúc tốt.

### 15.2. Ví dụ khi thay cart

```text
State A:
  catalog.entities = ref P
  catalog.ids      = ref I
  catalogUi.query  = "angular"
  catalogUi.sort   = "priceAsc"
  cart.quantities  = ref C1

Action Quantity Set(P1, 3):
  catalog/entities/ids/criteria không đổi tham chiếu
  cart.quantities  = ref C2

Kỳ vọng:
  selectFilteredSortedProducts: trả result cũ (memoized)
  selectPageSlice:             trả result cũ
  selectProductRows:           tính lại vì quantities đổi
  selectCatalogPageVm:         tính lại vì rows đổi
```

Đây là điểm mạnh của **selector nhỏ và có đầu vào hẹp**: thay quantity không bắt buộc filter + sort lại cả danh sách. Nếu thay vì `catalogUiFeature.selectQuery` bạn đưa cả object root state vào input của sort selector, các action không liên quan dễ làm projector chạy lại.

### 15.3. Tham chiếu bất biến là điều kiện quan trọng

```ts
// PHẢN VÍ DỤ: mutation phá hợp đồng với selector memoization.
state.catalog.entities['P1'].priceVnd = 90_000;

// Projector có thể không chạy lại vì entities giữ cùng reference.
```

Reducer phải tạo object/array mới khi dữ liệu thay đổi; khi cập nhật entity, copy dictionary và entity cần đổi. Đừng mutate kết quả `selectFilteredSortedProducts` ngay trong component.

### 15.4. Một VM lớn có làm cả màn hình render lại không?

Nếu số lượng P1 đổi, `selectProductRows` trong demo tạo lại VM rows của **trang hiện tại** và `selectCatalogPageVm` tạo VM mới. Điều này đơn giản và thường đủ tốt với vài chục dòng. Với bảng hàng nghìn dòng, chi phí khác:

- `Array.map` tất cả visible rows có thể quá đắt nếu một số lượng đổi.
- Tái tạo object VM cho dòng không đổi có thể kích hoạt inputs của child component.
- `@for track row.id` giữ DOM identity, nhưng không thay thế selector tối ưu.
- Virtual scrolling, server paging và memoized row selector theo ID có thể giúp.

**Đừng tối ưu sớm:** đo profiler, số lượt projector, số dòng hiện trên màn hình và change detection thực tế trước khi thêm hàng trăm selector động.

### 15.5. Không tạo selector factory mỗi lần template được kiểm tra

```ts
// PHẢN VÍ DỤ:
get rowSelector() {
  return selectProductById(this.productId);
}
// Getter tạo selector mới mỗi lần gọi, mất memoization riêng.
```

Thay bằng selector được tạo **một lần theo ID ổn định**, hoặc cấu trúc parent VM rồi truyền row vào child. Với ID có thể đổi, tạo lại ở owner có kiểm soát và quản lý cache nếu có nhiều ID.

## 16. Selector factory, NgRx Entity và nhiều màn hình

### 16.1. Selector theo ID: factory thay vì “selector with props”

Các phiên bản NgRx hiện đại khuyến khích **selector factory** thay cho API selector props cũ đã deprecated. Một selector factory tạo selector riêng với ID được capture rõ ràng:

```ts
// product.selectors.ts
import { createSelector } from '@ngrx/store';
import { Product } from './catalog.models';

export const selectProductById = (id: string) =>
  createSelector(
    catalogFeature.selectEntities,
    (entities): Product | null => entities[id] ?? null
  );
```

Sử dụng:

```ts
// Trong component/detail owner có ID ổn định:
readonly product = this.store.selectSignal(
  selectProductById('P1')
);
```

Với source có dữ liệu private, **không dùng thẳng selector trên** nếu nó bỏ qua auth scope. Mẫu an toàn hơn là tạo factory từ `selectScopedProducts` hoặc kiểm tra `catalog.scopeKey` so với `session.scopeKey` trong selector:

```ts
export const selectScopedProductById = (id: string) =>
  createSelector(
    catalogFeature.selectEntities,
    catalogFeature.selectScopeKey,
    sessionFeature.selectScopeKey,
    (entities, dataScope, currentScope): Product | null =>
      currentScope !== null && dataScope === currentScope
        ? entities[id] ?? null
        : null
  );
```

Một component có thể tạo một selector lúc khởi tạo/nhận input ID; nếu ID đổi theo route, cần nguồn reactive theo ID, không giữ factory của ID cũ vĩnh viễn. Không gọi `selectScopedProductById(id)` trong template trên từng row mỗi lần change detection.

### 16.2. Factory cache có thể làm rò memory

Nếu ứng dụng giữ một `Map<id, MemoizedSelector>` ở root cho **mọi ID từng xem**, cache có thể tăng vô hạn. Chỉ cache factory nếu có **nhu cầu đo được**, đặt giới hạn/eviction theo scope, hoặc để component giữ selector của riêng ID trong vòng đời của nó. NgRx không tự biến factory của mỗi ID thành một cache bền vững có TTL.

### 16.3. NgRx Entity có thể giảm code quản lý dictionary

Với collection lớn, `@ngrx/entity` hỗ trợ chuẩn hóa `ids/entities`, update immutable và các selector như `selectAll`/`selectEntities`. Có thể kết hợp với `createFeature`/`extraSelectors` trong các phiên bản hỗ trợ.

```ts
// Phác thảo thay thế cho catalog state thủ công:
import {
  createEntityAdapter,
  EntityState
} from '@ngrx/entity';

interface ProductsEntityState extends EntityState<Product> {
  status: LoadStatus;
  scopeKey: string | null;
}

const adapter = createEntityAdapter<Product>({
  selectId: product => product.id
});

const initialState: ProductsEntityState =
  adapter.getInitialState({
    status: 'idle',
    scopeKey: null
  });

// Reducer sẽ dùng adapter.setAll(products, state) khi API thành công.
// Selector có thể dùng adapter.getSelectors(selectProductsState).
```

**Đây là phương án thay thế**, không phải code chèn vào cùng reducer thủ công ở mục 6. NgRx Entity chuẩn hóa và cập nhật entities; **nó không tự áp dụng filter/sort của mọi màn hình, auth scope, HTTP TTL hay view model**. Selector composition vẫn là bước cần thiết.

### 16.4. Hai màn hình có thể dùng chung source, khác VM

Catalog grid cần thumbnail, badge tồn kho và `canAdd`; trang detail cần mô tả, tình trạng kho và nhận xét; giỏ hàng cần quote/line total từ backend. Hãy tái sử dụng selector nguồn (`selectScopedProducts`, `selectScopedQuantities`, `selectScopedProductById`) nhưng tạo **screen VM khác nhau** cho từng trang, thay vì ép một object `UniversalVm` có hàng chục field không dùng.

## 17. Kiểm thử selector thuần: projector và dữ kiện đầy đủ

Selector là phép tính đồng bộ, nên nhiều test **không cần Angular TestBed** hoặc HTTP. Ta kiểm tra từng tầng, dùng dữ kiện minh họa ở mục 4.

### 17.1. Fixture có kiểu và kết quả mong đợi

```ts
// catalog.selectors.spec.ts
import { Product } from './catalog.models';
import {
  selectFilteredSortedProducts,
  selectPageSlice,
  selectProductRows
} from './catalog.selectors';

const PRODUCTS: readonly Product[] = [
  { id: 'P1', title: 'Angular Nâng cao', priceVnd: 150_000, stock: 5 },
  { id: 'P2', title: 'RxJS Thực hành', priceVnd: 120_000, stock: 0 },
  { id: 'P3', title: 'Signals Trong Angular', priceVnd: 200_000, stock: 3 },
  { id: 'P4', title: 'NgRx Store', priceVnd: 180_000, stock: 2 }
];

it('lọc Angular và sort giá tăng dần', () => {
  const sorted = selectFilteredSortedProducts.projector(
    PRODUCTS,
    'angular',
    'priceAsc'
  );

  expect(sorted.map(product => product.id))
    .toEqual(['P1', 'P3']);

  expect(PRODUCTS.map(product => product.id))
    .toEqual(['P1', 'P2', 'P3', 'P4']);
});

it('không có query: sort giá toàn bộ, phân trang 2 item', () => {
  const sorted = selectFilteredSortedProducts.projector(
    PRODUCTS,
    '',
    'priceAsc'
  );

  const page = selectPageSlice.projector(sorted, 1, 2);

  expect(sorted.map(product => product.id))
    .toEqual(['P2', 'P1', 'P4', 'P3']);
  expect(page.items.map(product => product.id))
    .toEqual(['P2', 'P1']);
  expect(page.totalResults).toBe(4);
  expect(page.totalPages).toBe(2);
  expect(page.page).toBe(1);
});
```

### 17.2. Join cart và quyền mua

```ts
it('tạo row VM từ products + cart + quyền mua', () => {
  const sorted = selectFilteredSortedProducts.projector(
    PRODUCTS,
    'angular',
    'priceAsc'
  );
  const page = selectPageSlice.projector(sorted, 1, 2);

  const rows = selectProductRows.projector(
    page,
    { P1: 2, P3: 1 },
    true
  );

  expect(rows.map(row => row.id)).toEqual(['P1', 'P3']);
  expect(rows[0].inCartQuantity).toBe(2);
  expect(rows[0].lineTotalVnd).toBe(300_000);
  expect(rows[0].canAdd).toBeTrue();

  expect(rows[1].inCartQuantity).toBe(1);
  expect(rows[1].lineTotalVnd).toBe(200_000);
  expect(rows[1].canAdd).toBeTrue();
});

it('hết hàng hoặc thiếu quyền thì không thể thêm', () => {
  const allSorted = selectFilteredSortedProducts.projector(
    PRODUCTS,
    '',
    'priceAsc'
  );
  const page = selectPageSlice.projector(allSorted, 1, 2);

  const rows = selectProductRows.projector(page, {}, true);
  expect(rows[0].id).toBe('P2');
  expect(rows[0].isOutOfStock).toBeTrue();
  expect(rows[0].canAdd).toBeFalse();

  const withoutPermission = selectProductRows.projector(
    page,
    {},
    false
  );
  expect(withoutPermission.every(row => !row.canAdd)).toBeTrue();
});
```

### 17.3. Empty không giống loading

```ts
import { selectCatalogPageVm } from './catalog.selectors';

it('chỉ thành công rỗng mới showEmpty', () => {
  const criteria = {
    query: 'khong-co',
    sort: 'priceAsc' as const,
    page: 1,
    pageSize: 2
  };

  const emptyPage = {
    items: [],
    totalResults: 0,
    page: 1,
    totalPages: 1,
    pageSize: 2
  };

  const successVm = selectCatalogPageVm.projector(
    criteria,
    emptyPage,
    [],
    'success',
    null,
    'SCOPE-A-1',
    'SCOPE-A-1'
  );

  const loadingVm = selectCatalogPageVm.projector(
    criteria,
    emptyPage,
    [],
    'loading',
    null,
    'SCOPE-A-1',
    'SCOPE-A-1'
  );

  expect(successVm.showEmpty).toBeTrue();
  expect(successVm.isLoading).toBeFalse();
  expect(loadingVm.showEmpty).toBeFalse();
  expect(loadingVm.isLoading).toBeTrue();
});
```

Với test projector, bạn đưa vào **đầu ra của input selectors** theo đúng thứ tự. Nó chứng minh công thức nhưng **không tự chứng minh wiring feature key**. Vì vậy cần test Store integration ở mục tiếp theo.

## 18. TestBed với Store thật: xác nhận kết hợp bốn feature

Test này tạo reducer Store thật nhưng không cần Effect hoặc HTTP. Các action được dispatch để chứng minh **wiring và selector composition**, không cần mock từng selector.

### 18.1. Đăng ký reducers và lấy Signal VM

```ts
import { TestBed } from '@angular/core/testing';
import { provideStore, Store } from '@ngrx/store';
import {
  CatalogApiActions,
  CatalogUiActions,
  CartActions,
  SessionActions
} from './catalog.actions';
import { catalogReducer } from './catalog.reducer';
import {
  cartReducer,
  catalogUiReducer,
  sessionReducer
} from './cart-and-ui.reducers';
import { selectCatalogPageVm } from './catalog.selectors';

describe('Catalog selector integration', () => {
  let store: Store;

  beforeEach(() => {
    TestBed.configureTestingModule({
      providers: [
        provideStore({
          catalog: catalogReducer,
          cart: cartReducer,
          catalogUi: catalogUiReducer,
          session: sessionReducer
        })
      ]
    });

    store = TestBed.inject(Store);
  });

  it('ghép bốn nguồn thành đúng VM màn hình', () => {
    store.dispatch(SessionActions.changed({
      scopeKey: 'SCOPE-A-1',
      canPurchase: true
    }));

    store.dispatch(CatalogApiActions.loadStarted({
      scopeKey: 'SCOPE-A-1',
      requestId: 'REQ-1'
    }));

    store.dispatch(CatalogApiActions.loadSucceeded({
      scopeKey: 'SCOPE-A-1',
      requestId: 'REQ-1',
      products: PRODUCTS
    }));

    store.dispatch(CartActions.quantitySet({
      scopeKey: 'SCOPE-A-1',
      productId: 'P1',
      quantity: 2
    }));
    store.dispatch(CartActions.quantitySet({
      scopeKey: 'SCOPE-A-1',
      productId: 'P3',
      quantity: 1
    }));

    store.dispatch(CatalogUiActions.filtersChanged({
      query: 'Angular',
      sort: 'priceAsc'
    }));

    const vm = store.selectSignal(selectCatalogPageVm);

    expect(vm().status).toBe('success');
    expect(vm().rows.map(row => row.id)).toEqual(['P1', 'P3']);
    expect(vm().totalResults).toBe(2);
    expect(vm().page).toBe(1);
    expect(vm().totalPages).toBe(1);
    expect(vm().visibleSelectedSubtotalVnd).toBe(500_000);
    expect(vm().showEmpty).toBeFalse();
  });
});
```

### 18.2. Test đổi scope và request đến muộn

```ts
it('đổi session không hiển thị sản phẩm/cart user cũ', () => {
  store.dispatch(SessionActions.changed({
    scopeKey: 'SCOPE-A-1',
    canPurchase: true
  }));
  store.dispatch(CatalogApiActions.loadStarted({
    scopeKey: 'SCOPE-A-1',
    requestId: 'A'
  }));

  store.dispatch(SessionActions.changed({
    scopeKey: 'SCOPE-B-1',
    canPurchase: false
  }));

  store.dispatch(CatalogApiActions.loadSucceeded({
    scopeKey: 'SCOPE-A-1',
    requestId: 'A',
    products: PRODUCTS
  }));

  const vm = store.selectSignal(selectCatalogPageVm);

  expect(vm().status).toBe('idle');
  expect(vm().rows).toEqual([]);
  expect(vm().totalResults).toBe(0);
});
```

Trong code thật, logout cũng phải **invalidate response cache và cancel HTTP/WebSocket** scope cũ. Test selector chỉ chứng minh presentation không nhận dữ liệu cũ; một reducer guard/scope reset và server authz vẫn bắt buộc.

### 18.3. Test identity: một cart action không sort lại products

```ts
import {
  selectFilteredSortedProducts,
  selectProductRows
} from './catalog.selectors';

it('cart thay đổi giữ reference danh sách đã sort', () => {
  // Setup session + loaded catalog như test trước.
  store.dispatch(SessionActions.changed({
    scopeKey: 'SCOPE-A-1',
    canPurchase: true
  }));
  store.dispatch(CatalogApiActions.loadStarted({
    scopeKey: 'SCOPE-A-1',
    requestId: 'R'
  }));
  store.dispatch(CatalogApiActions.loadSucceeded({
    scopeKey: 'SCOPE-A-1',
    requestId: 'R',
    products: PRODUCTS
  }));

  let sortedBefore: readonly Product[] = [];
  let rowsBefore: readonly CatalogRowVm[] = [];

  const subSorted = store.select(
    selectFilteredSortedProducts
  ).subscribe(value => sortedBefore = value);

  const subRows = store.select(
    selectProductRows
  ).subscribe(value => rowsBefore = value);

  const referenceSorted = sortedBefore;
  const referenceRows = rowsBefore;

  store.dispatch(CartActions.quantitySet({
    scopeKey: 'SCOPE-A-1',
    productId: 'P1',
    quantity: 2
  }));

  expect(sortedBefore).toBe(referenceSorted);
  expect(rowsBefore).not.toBe(referenceRows);

  subSorted.unsubscribe();
  subRows.unsubscribe();
});
```

Test này kiểm tra một **kỳ vọng memoization cụ thể** theo graph selector đã dựng. Nó không đảm bảo số lần Angular render; kiểm tra DOM/performance cần test và profiler khác. Việc selector trả same reference được hỗ trợ bởi reducer bất biến và input selector hẹp, không phải phép màu tự đoán “action nào liên quan”.

### 18.4. Nếu chỉ muốn test component, dùng MockStore đúng phạm vi

`provideMockStore` của `@ngrx/store/testing` cho phép cung cấp giá trị selector giả khi test UI không cần kiểm tra reducer. Nhưng nếu test mục tiêu là **VM kết hợp bốn source**, override thẳng `selectCatalogPageVm` chỉ chứng minh template, **không** kiểm tra composition. Khi ấy phải có một test projector/Store integration khác. Dùng đúng loại test cho đúng câu hỏi.

## 19. Các trường hợp khó và phản ví dụ

### 19.1. View model viết ngay trong reducer

```ts
// PHẢN VÍ DỤ: state giữ cả data và representation.
return {
  ...state,
  products,
  filteredProducts: products.filter(...),
  sortedProducts: products.sort(...),
  totalResults: products.length
};
```

Khi query/cart/permission đổi, reducer nào sẽ cập nhật tất cả field? `sort` còn mutate input nếu không copy. Đặt filter/sort/count ở selector, giữ reducer chỉ cập nhật source.

### 19.2. Một selector quá lớn nhận toàn root state

```ts
// PHẢN VÍ DỤ:
createSelector(
  (state: AppState) => state,
  state => buildHugeVm(state)
);
```

Bất kỳ feature nào trả root state object mới đều có thể làm `buildHugeVm` chạy lại. Tách selector con nhỏ và chỉ lấy các field mà phép tính thực sự cần.

### 19.3. Dùng `combineLatest` để ghép bốn selector cùng Store

```ts
// Có thể hoạt động, nhưng chưa hẳn là lựa chọn tốt nhất:
combineLatest([
  store.select(selectProducts),
  store.select(selectCart),
  store.select(selectCriteria),
  store.select(selectSession)
]).pipe(map(buildVm));
```

Nếu cả bốn nguồn đều là **projection của cùng NgRx Store snapshot**, `createSelector` thường rõ hơn: memoization có cấu trúc, projector có thể unit test và API cho toàn màn hình có một tên. `combineLatest` vẫn hữu ích khi ghép **Store với stream ngoài** (WebSocket, form input, timer), nhưng khi đó cần xét emission timing, lifecycle và consistency giữa các nguồn độc lập.

### 19.4. Selector tự dispatch hoặc gọi HTTP

Selector phải thuần. Nếu input đổi dẫn tới request mới, đó là action/Effect/service logic ở ranh giới có owner, không phải `createSelector(..., () => http.get(...))` hay `store.dispatch(...)` trong projector.

### 19.5. Trả object/array mới từ input selector mỗi lần được gọi

```ts
// PHẢN VÍ DỤ: input selector tự cấp phát array mới.
const selectBadProducts = (state: AppState) =>
  state.catalog.ids.map(id => state.catalog.entities[id]);

const selectVm = createSelector(selectBadProducts, products => ({
  count: products.length
}));
```

Khi Store state thay đổi nhưng catalog không đổi, `selectBadProducts` vẫn tạo một array mới, khiến projector downstream dễ phải chạy lại. Đưa phép `map` vào một `createSelector` memoized trên `ids/entities` hoặc dùng `createFeature` input selectors phù hợp.

### 19.6. Selector mutate dữ liệu nguồn

```ts
// PHẢN VÍ DỤ:
createSelector(selectProducts, products => {
  products.sort(compareByPrice);
  return products;
});
```

Dùng copy `[...products].sort(...)`; không viết vào entity/array Store trong projector.

### 19.7. Dùng `shareReplay` để “memoize selector”

NgRx `createSelector` đã có memoization của phép dẫn xuất. `shareReplay` là operator RxJS cho **Observable multicasting/replay**, không thay thế selector memoization hoặc cache dữ liệu backend. Không bọc mọi `store.select` trong `shareReplay(1)` chỉ vì nghĩ selector không nhớ output.

### 19.8. Một VM từ dữ liệu scope A, criteria scope B

Nếu user/tenant đổi nhưng cache/Store chưa reset, selector ghép sai có thể lộ dữ liệu. Nên có auth scope ở source, selectors guard, clear cache/Store và cancel request khi đổi phiên. **Đừng chỉ ẩn UI rồi tưởng dữ liệu private đã được xóa**.

### 19.9. `showEmpty` khi đang loading

Nếu chỉ kiểm tra `rows.length===0`, spinner chưa tải đã bị thay bằng “Không có sản phẩm”. VM cần status chuẩn và chỉ `showEmpty` khi GET success với danh sách rỗng.

### 19.10. Tổng tiền từ rows trang hiện tại

Nếu user có P1 ở trang 1 và P3 ở trang 2, cộng trang 1 chỉ được partial subtotal. Đặt tên `visibleSelectedSubtotalVnd` trong demo để không giả là cart total. Dữ liệu giá/tồn kho thật có thể cần quote server, không kết luận checkout amount từ selector UI.

### 19.11. Selector factory ở trong template

`selectProductById(id)` tạo selector mới mỗi lần gọi. Đặt trong class owner và giữ instance, hoặc pass row VM từ parent. Với danh sách rất lớn, đo hiệu năng và giới hạn bộ nhớ của selector cache.

### 19.12. Feature selector chưa được provide

`createFeature` không tự đăng ký state vào DI. Nếu thiếu `provideState(feature)` hoặc feature key không khớp, selector có thể nhận state không như dự kiến. Test Store wiring và cấu hình route/root đúng scope.

### 19.13. Dùng memoization như biện pháp authorization

Memoization chỉ tối ưu projector. Nó không kiểm tra quyền, không xoá response từ root cache, không chống XSS và không bảo vệ server. Security boundary thuộc auth/session coordinator, cache policy và backend.

### 19.14. Lấy dữ liệu đang hiển thị làm sự thật nghiệp vụ

VM có thể chứa quote cũ hoặc giá dự tính. Khi user nhấn “Đặt hàng”, backend phải tính lại giá/tồn kho, xử lý concurrency/idempotency và trả receipt; selector chỉ phục vụ render/chọn thao tác hợp lý cho UX.

## 20. Bài thực hành: dựng VM từ bốn feature và giải thích memoization

Giả sử dữ liệu ở mục 4 đã được load thành công cho scope `SCOPE-A-1`, `canPurchase=true`. Màn hình dùng client-side pagination `pageSize=2`.

### 20.1. Chuỗi tình huống

| Mốc | Thay đổi |
| --- | --- |
| T0 | Query rỗng, sort `priceAsc`, page=1; cart P1=2, P3=1 |
| T1 | User lọc `query='Angular'`; reducer đặt page=1 |
| T2 | User thay quantity P1 từ 2 → 3 |
| T3 | User lọc `query='rxjs'` |
| T4 | Backend trả phiên bản mới: stock P2 vẫn 0, giá P3 thành 210.000 VND |
| T5 | User chọn `query='khong-co'`, data GET vẫn success |
| T6 | User A logout; scope chuyển null |
| T7 | User B login với scope `SCOPE-B-1`, nhưng chưa load catalog của B |
| T8 | Một API response `Load Succeeded` của request thuộc A tới muộn |

### 20.2. Câu hỏi

1. Vẽ đồ thị selector từ `catalog/cart/catalogUi/session` đến `CatalogPageVm`, đánh dấu đoạn nào lọc/sort, phân trang và join.
2. T0 có thứ tự đầy đủ sau sort là gì? Trang 1 hiển thị hai sản phẩm nào, `totalPages` và `totalResults` là bao nhiêu?
3. T1 hiển thị dòng nào? Tạm tính **các dòng trên trang** bằng bao nhiêu? Có được gọi đó là full cart total không?
4. T2 selector nào nên tính lại, selector nào có thể trả cùng reference nếu chỉ quantity thay đổi?
5. T3 có bao nhiêu kết quả? Tại sao P2 không thể được thêm vào giỏ?
6. T4 ảnh hưởng đến những selector nào nếu giá P3 đổi? Điều gì sẽ xảy ra nếu reducer **mutate trực tiếp** `entities.P3.priceVnd`?
7. T5 nên hiển thị empty-state hay loading/error? Vì sao?
8. T6–T8 trạng thái UI nên là gì? Vì sao chỉ filter theo query không đủ ngăn lộ dữ liệu scope A?
9. Viết `createSelector` trả `showEmpty` từ status và totalResults, không lưu boolean vào reducer.
10. Viết test `selectProductRows.projector(...)` với P1, P3, quantity và canPurchase.
11. Viết Store integration test để xác nhận thay cart không làm sort lại danh sách, nhưng VM row thay đổi.
12. Nếu backend chuyển sang server-side pagination, phải thay đổi contract của selector nào? Dữ liệu `totalResults` sẽ đến từ đâu?
13. Khi nào nên dùng `selectSignal` và khi nào `AsyncPipe`? Vì sao không cần subscribe thủ công để copy VM?
14. Nếu nhiều component dùng factory `selectProductById('P3')`, làm thế nào tránh tạo factory vô hạn?
15. Nếu query cần bookmark và Back/Forward, nguồn chuẩn của nó nên là Store UI hay Router URL?

### 20.3. Tự đối chiếu

| Mốc | Kết quả VM đúng |
| --- | --- |
| T0 | Sort **P2, P1, P4, P3**; trang 1 **P2, P1**; `totalResults=4`, `totalPages=2` |
| T1 | Filter Angular → **P1, P3**; `totalResults=2`, `totalPages=1`; visible subtotal **500.000 VND** |
| T2 | P1 tăng 3 → line P1=450.000, P3=200.000 → visible subtotal **650.000 VND** |
| T3 | Filter RxJS → **P2**; stock=0 nên `canAdd=false`; visible subtotal=0 |
| T4 | Giá P3 mới là 210.000 nhưng query RxJS vẫn chỉ có P2; VM rows P2 không hiển thị giá P3 |
| T5 | GET success, filter không khớp → `showEmpty=true`; không hiển thị lỗi/tải |
| T6 | Scope null → `status='signedOut'`, rows rỗng, reset private state/cache |
| T7 | Scope B chưa có catalog → `status='idle'`, rows rỗng |
| T8 | Action A có scope/requestId cũ phải bị reducer bỏ; nếu in-flight cache/Effect còn A phải cancel/guard |

**Giải thích memoization:** ở T2, sản phẩm/query/sort/page không đổi, nên `selectFilteredSortedProducts` và `selectPageSlice` có thể trả reference cũ. `selectProductRows` nhận `cart.quantities` mới nên tính lại rows; VM cuối tính lại subtotal. Ở T4, catalog entities đổi bất biến nên selector lọc/sort có thể cần projector lại. Đừng khẳng định “mọi selector đều phải chạy lại” hoặc “chỉ một row trong mọi trường hợp sẽ đổi identity” nếu chưa phân tích graph.

**Đổi sang server pagination:** response API phải cung cấp `items`, `totalResults`, `page`/`pageSize` theo contract; không lấy `totalResults=items.length` rồi suy toàn bộ kết quả. Selector kết hợp trang trả về với cart/session, nhưng không client-sort cả dataset chưa tải.

**URL/Store:** nếu query/page/sort cần chia sẻ và phục hồi khi Back, Router URL là source canonical, Store/selector có thể đọc representation của criteria nhưng không tạo hai writable nguồn. Nếu chỉ là filter cục bộ tạm thời của một view, một Signal local cũng có thể đủ.

## 21. Checklist code review và tài liệu

Trước khi merge một màn hình dùng NgRx selectors:

- Dữ liệu nào là **nguồn state**, dữ liệu nào là **derived VM**?
- Có đang lưu những field `count/showEmpty/rows/total` trong reducer dù có thể tính chắc chắn từ state khác không?
- `createFeature` có được đăng ký đúng key/scope bằng `provideState` hoặc reducer map tương ứng?
- Selector input có đủ hẹp, tránh nhận cả root state khi chỉ cần hai field?
- Projector có thuần, đồng bộ, không gọi HTTP/dispatch/Date.now/random không?
- Các mảng được sort có được copy trước, không mutate object từ Store?
- Cách join cart + catalog có phân biệt scope user/tenant và dữ liệu đến muộn không?
- `status` có phân biệt success rỗng với idle/loading/error/signedOut?
- `page` và `pageSize` có được validate, có policy khi yêu cầu trang vượt giới hạn?
- Client-side sort/filter/pagination có thực sự được phép vì **đã tải toàn bộ tập dữ liệu** không?
- Mỗi row VM có key ổn định cho `@for track` không?
- Tổng tiền hiển thị có ghi rõ là visible subtotal/estimate, không nhầm quote chính thức?
- Memoization đã được hiểu theo input reference, không đồng nhất với HTTP cache hoặc Angular DOM tracking?
- Có dùng selector factory thay cho deprecated props và giữ factory theo owner, không tạo mới trong template?
- Với bảng lớn, đã đo render cost/projector count, cân nhắc paging/virtual scrolling trước khi tối ưu phức tạp?
- Component đọc `selectSignal`/`AsyncPipe` thay vì subscribe rồi nhân bản writable state?
- Nếu criteria là bookmarkable, Router URL đã là source canonical chưa?
- Auth/logout có reset Store/cache, cancel in-flight request và guard scope/epoch, không chỉ ẩn UI?
- Test có bao phủ projector, composition, empty/loading, memoization, Store wiring, stale response và session switch?
- Đã xem phiên bản NgRx/Angular được cài, đặc biệt `createFeature`/`selectSignal` và feature provider lifetime chưa?

### Tài liệu tham khảo

- [NgRx — Store: tổng quan state/action/reducer/selector](https://ngrx.io/guide/store).
- [NgRx — Selectors và memoization](https://ngrx.io/guide/store/selectors).
- [NgRx — createFeature](https://ngrx.io/guide/store/feature-creators).
- [NgRx — createSelector API](https://ngrx.io/api/store/createSelector).
- [NgRx — MemoizedSelector API](https://ngrx.io/api/store/MemoizedSelector).
- [NgRx — Entity Adapter kết hợp feature creator](https://ngrx.io/guide/entity/recipes/entity-adapter-with-feature-creator).
- [NgRx — Testing Store/selectors](https://ngrx.io/guide/store/testing).
- [NgRx — Signals và local state](https://ngrx.io/guide/signals).
- [Angular — Signals](https://angular.dev/guide/signals).
- [Angular — RxJS interop](https://angular.dev/ecosystem/rxjs-interop).

**Ghi nhớ:** selector giúp **kết hợp nhiều nguồn state thành một hợp đồng view model thuần**. Hãy xây các tầng nhỏ có tên: source selectors → scope guard → filter/sort → page → join cart → screen VM; chỉ reducer sửa state nguồn, còn selector tạo `resultCount`, `rows`, `canAdd` và UI flags. `createSelector` tận dụng memoization khi input ổn định, nhưng không thay HTTP cache hay kiểm soát quyền. Component đọc VM qua `Store.selectSignal`/`AsyncPipe` và dispatch event; kiểm thử projector, Store wiring, reference stability và ranh giới phiên để màn hình đúng dữ liệu, đúng trạng thái và hiệu quả.
