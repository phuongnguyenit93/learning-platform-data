# Thiết kế optimistic update cùng rollback hoặc reconcile

Người dùng nhấn nút **Yêu thích** trên một sản phẩm. Nếu giao diện phải chờ API trả thành công mới đổi biểu tượng, thao tác có thể có cảm giác chậm. Một lựa chọn là cập nhật giao diện **ngay khi người dùng phát ý định**, rồi gửi yêu cầu lên server. Nhưng điều gì xảy ra nếu API trả HTTP 409, mạng đứt ngay sau khi server đã lưu, hay phản hồi cũ đến khi user đã thực hiện thao tác mới?

Đây là bài toán **nhất quán dữ liệu**. *Optimistic update* cho phép client hiển thị kết quả dự đoán trước khi có xác nhận. Đổi lại, client phải theo dõi **tác vụ còn chờ**, biết khi nào **commit giá trị canonical của server**, khi nào **rollback có điều kiện**, và khi nào **reconcile (đối soát lại) với nguồn có thẩm quyền**. Chỉ gọi `patchState` hoặc `adapter.updateOne` trong một click handler chưa đủ để được xem là một thiết kế optimistic hoàn chỉnh.

Bài thuộc chương **Nhất quán dữ liệu** trong module `ANGULAR_REACTIVE_PROGRAMMING`. Module tổ chức trạng thái và luồng sự kiện trong Angular với **Signals, RxJS và NgRx**, kết hợp dữ liệu đồng bộ/bất đồng bộ, kiểm soát đăng ký, hủy yêu cầu cũ và kiểm thử chuyển đổi trạng thái. Nội dung tập trung vào **“Thiết kế optimistic update cùng rollback hoặc reconcile”**: một ví dụ NgRx Store end-to-end, các ranh giới trách nhiệm và các trường hợp cạnh tranh thường làm dữ liệu bị sai.

Sau bài học, bạn có thể:

- Phân biệt **optimistic**, **pessimistic**, **rollback** và **reconcile**; nhận ra nơi mỗi chiến lược phù hợp.
- Mô hình một mutation bằng `operationId`, snapshot trước khi sửa, `version` server và trạng thái pending.
- Cập nhật entity **bất biến** ở reducer, phát HTTP từ Effect, nhận success/failure bằng typed actions.
- Tránh rollback nhầm khi kết quả lỗi thời, bản ghi đã bị xóa, server version đã đổi hoặc user chuyển phiên.
- Phối hợp tải lại dữ liệu canonical khi HTTP 409 hoặc trạng thái commit không xác định.
- Chọn `mergeMap`, `concatMap`, `switchMap`, `exhaustMap` theo command và phạm vi entity.
- Giữ read model qua selectors/`store.selectSignal` trong Angular OnPush.
- Kiểm thử bằng Jasmine, `TestBed` và `HttpTestingController`, kể cả race, duplicate click và session reset.

## 1. Thế nào là optimistic update?

Có hai cách xử lý khi user nhấn “Yêu thích P01”.

**Pessimistic** — chờ server rồi mới đổi state:

```text
User click
    |
Send PUT /products/P01/favorite
    |
    +---- HTTP 2xx ----> Store cập nhật -> UI đổi biểu tượng
    |
    +---- HTTP lỗi ----> Store không đổi -> UI thông báo lỗi
```

**Optimistic** — đổi state ngay trước khi server trả:

```text
User click
    |
Store cập nhật giả định -> UI đổi biểu tượng ngay
    |
Send PUT /products/P01/favorite
    |
    +---- HTTP 2xx ----> Reconcile với bản canonical server trả
    |
    +---- HTTP lỗi ----> Rollback có điều kiện / refetch để reconcile
```

Optimistic không có nghĩa client “đã lưu thành công”. Trong lúc pending, UI đang hiển thị **dữ liệu dự đoán**. Cần thể hiện trạng thái chờ và xử lý trường hợp dự đoán không thành hiện thực.

### 1.1. Bốn khái niệm không được gộp làm một

| Khái niệm | Thời điểm | Hành vi |
|---|---|---|
| **Optimistic apply** | Ngay khi chấp nhận ý định | Tính state dự đoán, ghi lại điều kiện để hoàn tác |
| **Confirm/commit** | Server trả thành công hợp lệ | Dùng dữ liệu canonical, xóa pending |
| **Rollback** | Mutation thất bại và có thể khôi phục an toàn | Đảo phần state do chính operation đó sửa |
| **Reconcile** | Có xung đột, không biết server đã commit chưa hoặc dữ liệu canonical khác dự đoán | Đọc lại/đối chiếu theo version và hợp nhất hợp đồng |

**Rollback** đưa client về trạng thái đã biết trước operation; điều đó **không luôn là trạng thái server hiện tại**. Nếu một người dùng khác vừa cập nhật bản ghi, rollback về snapshot cũ chỉ là một bước phục hồi tạm thời. **Reconcile** lấy dữ liệu có thẩm quyền để giải quyết tình trạng chưa chắc chắn.

### 1.2. Khi nào nên chọn optimistic?

Hợp lý khi:

- Thao tác có thể hoàn tác và dữ liệu bị ảnh hưởng nhỏ, ví dụ yêu thích, đánh dấu đã đọc hoặc điều chỉnh thứ tự UI.
- Độ trễ mạng đáng kể so với kỳ vọng UX.
- Có chính sách lỗi rõ: rollback, retry có kiểm soát, hoặc đối soát lại.
- Backend hỗ trợ định danh request/idempotency hoặc version để xử lý race nếu cần.

Cẩn thận hoặc ưu tiên pessimistic khi:

- Thanh toán, chuyển tiền, phát hành hóa đơn, phê duyệt có hiệu lực pháp lý.
- Hành động khó đảo ngược hoặc cần xác nhận server trước khi tuyên bố hoàn tất.
- Quy tắc quyền, quota, tồn kho hoặc tính hợp lệ nằm ở server.
- Không có cách biết trạng thái commit sau lỗi mạng và không có API tra cứu.

Có thể hiển thị phản hồi **“Đang xử lý”** ngay cho tác vụ nhạy cảm mà không đổi business state sang “đã thành công”.

## 2. Một mutation là một giao dịch ứng dụng, không chỉ một action

Mỗi optimistic operation có ba loại dữ liệu:

1. **Ý định:** muốn thay đổi bản ghi nào, thành giá trị gì.
2. **Dấu vết:** mã `operationId` và trạng thái trước thay đổi, để ghép response đúng lượt.
3. **Kết quả:** server trả bản canonical, từ chối, hoặc client không thể biết đã commit hay chưa.

```mermaid
flowchart TD
  A["User click favorite"] --> B["Optimistic request action"]
  B --> C["Reducer: apply + pending snapshot"]
  C --> D["Selector / selectSignal -> UI"]
  B --> E["Effect: HTTP mutation"]
  E --> F{"Kết quả?"}
  F -->|Success| G["Success action + canonical product"]
  F -->|Failure xác định| H["Failure action"]
  F -->|Conflict / mạng bất định| I["Failure + needsReconcile"]
  G --> J["Reducer: kiểm operationId, commit canonical"]
  H --> K["Reducer: rollback có guard"]
  I --> K
  K --> L["GET canonical theo reconciliationId"]
  L --> M["Reducer: kiểm ID/version/session rồi reconcile"]
  J --> D
  M --> D
```

**Invariant chính:** một response chỉ được sửa state khi vẫn thuộc operation hoặc reconciliation **đang có hiệu lực**. Bất cứ response nào không khớp phải bị bỏ qua, dù nó có status 200.

### 2.1. Ba nguồn dữ liệu khác nhau

- **Server canonical:** điều backend thực sự ghi và cho phép đọc.
- **Client committed snapshot:** bản gần nhất đã được xác nhận trong cache/Store.
- **Optimistic projection:** snapshot client được biến đổi bởi những operation chưa được xác nhận.

Một state thiết kế tốt phải phân biệt chúng ít nhất bằng **pending operation metadata**, ngay cả khi UI chỉ hiển thị một `product` hiện hành.

### 2.2. “Đã gửi yêu cầu” khác “đã được server commit”

`HttpClient` unsubscribe hoặc browser timeout không chứng minh server chưa xử lý. Với mutation, backend có thể đã commit rồi response bị thất lạc. Vì vậy:

> **Lỗi mạng hoặc timeout thường là “kết quả chưa rõ”, không phải bằng chứng chắc chắn mutation thất bại.**

Khi outcome không chắc, rollback để UI tạm ổn có thể hợp lý nhưng **phải đánh dấu cần reconcile**, hoặc giữ pending/unknown cho tới khi tra cứu lại, tùy mức độ rủi ro nghiệp vụ.

## 3. Bài toán xuyên suốt: optimistic “Yêu thích” sản phẩm

Giả sử API quản lý:

```ts
// products.model.ts
export interface Product {
  id: string;
  name: string;
  isFavorite: boolean;
  favoriteCount: number;
  version: number;
}
```

Ví dụ ban đầu:

```ts
const p01: Product = {
  id: 'P01',
  name: 'Bàn phím',
  isFavorite: false,
  favoriteCount: 12,
  version: 7
};
```

User nhấn “Yêu thích”:

- UI lập tức hiển thị `isFavorite=true` và `favoriteCount=13`.
- Client gửi **giá trị đích** `isFavorite=true` cùng `expectedVersion=7`.
- Server có thể trả bản canonical `{..., isFavorite:true, favoriteCount:14, version:8}` do có lượt yêu thích khác.
- Client phải hiển thị **14**, không ép giữ **13** chỉ vì đã cộng 1 trước đó.
- Nếu server trả 409, có thể một người dùng khác đã sửa bản ghi: rollback snapshot P01/v7 **không đủ**; cần GET mới để reconcile.
- Nếu user đổi session/tenant trước khi response tới, không được đưa P01 của session cũ vào Store mới.

### 3.1. Giới hạn có chủ đích của ví dụ chính

Để dễ suy luận và bảo đảm rollback an toàn, chính sách ban đầu:

- **Tối đa một operation yêu thích đang chờ cho mỗi sản phẩm**.
- Những sản phẩm **khác ID** có thể được cập nhật đồng thời.
- Trong lúc một sản phẩm đang pending hoặc đang reconcile, nút của **chính ID đó bị vô hiệu hóa**.
- Không tự upsert một bản ghi từ response cũ nếu entity đã bị loại khỏi phiên.
- Server cung cấp `version` tăng hoặc không giảm theo bản ghi, và nhận `expectedVersion` để phát hiện xung đột. Đây là **hợp đồng giả định của bài**, không phải API tự động có trong NgRx.
- Trước khi cho phép mutation, collection đã được nạp từ nguồn đáng tin của **phiên hiện tại**.

Nếu yêu cầu cho phép nhiều click liên tiếp cùng ID trước khi request đầu hoàn tất, phải dùng mô hình **operation log/rebase/queue theo key** ở phần sau; không thể áp dụng snapshot rollback đơn giản mà vẫn luôn đúng.

## 4. Model state nguồn và metadata nhất quán

Ta dùng `@ngrx/entity` để giữ `ids/entities`; metadata pending và reconcile nằm trong cùng feature state.

```ts
// products.state.ts
import { EntityState, createEntityAdapter } from '@ngrx/entity';
import { Product } from './products.model';

export interface PendingFavorite {
  operationId: string;
  before: Product;
  desired: boolean;
  expectedVersion: number;
}

export type FailureReason =
  | 'validation'
  | 'conflict'
  | 'network'
  | 'server'
  | 'not-found'
  | 'invalid-response';

export interface ProductsState extends EntityState<Product> {
  initialized: boolean;
  pendingById: Record<string, PendingFavorite>;
  reconcilingById: Record<string, string>;
  errorsById: Record<string, string>;
  needsReconcileById: Record<string, boolean>;
}

export const productsAdapter = createEntityAdapter<Product>({
  selectId: product => product.id,
  sortComparer: false
});

export const initialProductsState: ProductsState =
  productsAdapter.getInitialState({
    initialized: false,
    pendingById: {},
    reconcilingById: {},
    errorsById: {},
    needsReconcileById: {}
  });
```

**Giải thích từng field:**

- `pendingById[id]` giữ một operation đang chờ và snapshot `before`.
- `reconcilingById[id]` giữ một GET reconcile đang hoạt động, có mã riêng.
- `errorsById[id]` chứa message **an toàn cho UI**, không lưu raw HTTP body.
- `needsReconcileById[id]` cho biết client chưa thể tin snapshot đang hiển thị là canonical.
- `initialized` biểu thị dữ liệu boot ban đầu đã được đưa vào collection; không lẫn với việc một GET refresh tùy ý hoàn tất.
- `Product.version` do server quyết định, dùng để so snapshot; client **không tự tăng** version khi optimistic apply.

### 4.1. Tại sao cần cả operation ID và server version?

| Trường | Định danh điều gì? | Giải quyết vấn đề gì? |
|---|---|---|
| `operationId` | Một ý định ở client | Phản hồi HTTP nào thuộc thao tác hiện hành? |
| `reconciliationId` | Một lần GET đối soát | GET nào còn quyền cập nhật state? |
| `product.id` | Entity nghiệp vụ | Thao tác tác động tới bản ghi nào? |
| `product.version` | Thứ tự phiên bản do server cấp | Snapshot nào mới/cũ khi nhiều nguồn cùng cập nhật? |
| `tenantId` hoặc session generation (nếu có) | Ngữ cảnh quyền/caching | Response của phiên nào được chấp nhận? |

**Mã operation không thay thế version server**: client có thể đánh số r1/r2, nhưng không biết bản ghi trên server đã bị một client khác sửa ở giữa.

### 4.2. Snapshot trước mutation chỉ là dữ liệu phục hồi cục bộ

`before` là snapshot có các field mà client cần để rollback. Ở ví dụ `Product` phẳng, lưu `Product` đầy đủ để diễn giải. Với object lớn hoặc dữ liệu nhạy cảm, chỉ lưu **những trường bị optimistic operation tác động** và thông tin version/owner tối thiểu, không log snapshot vào DevTools/telemetry bừa bãi.

Nếu `Product` chứa nested objects có thể bị mutate bởi nơi khác, cần copy/normalize ở input boundary. Một spread một tầng không phải deep clone.

## 5. Định nghĩa typed Actions theo các bước của operation

```ts
// products.actions.ts
import { createAction, props } from '@ngrx/store';
import { Product } from './products.model';
import { FailureReason } from './products.state';

export const productsBootstrapped = createAction(
  '[Products API] Initial Snapshot Loaded',
  props<{ products: readonly Product[] }>()
);

export const favoriteToggleRequested = createAction(
  '[Products Page] Favorite Toggle Requested',
  props<{ id: string; operationId: string }>()
);

export const favoriteSaveSucceeded = createAction(
  '[Products API] Favorite Save Succeeded',
  props<{ id: string; operationId: string; product: Product }>()
);

export const favoriteSaveFailed = createAction(
  '[Products API] Favorite Save Failed',
  props<{
    id: string;
    operationId: string;
    reason: FailureReason;
    message: string;
  }>()
);

export const productReconcileRequested = createAction(
  '[Products Consistency] Reconcile Requested',
  props<{ id: string; reconciliationId: string }>()
);

export const productReconcileSucceeded = createAction(
  '[Products API] Reconcile Succeeded',
  props<{
    id: string;
    reconciliationId: string;
    product: Product;
  }>()
);

export const productReconcileNotFound = createAction(
  '[Products API] Reconcile Not Found',
  props<{ id: string; reconciliationId: string }>()
);

export const productReconcileFailed = createAction(
  '[Products API] Reconcile Failed',
  props<{
    id: string;
    reconciliationId: string;
    message: string;
  }>()
);

export const productsSessionEnded = createAction(
  '[Session] Products Session Ended'
);
```

**Tên và payload cố ý tách rõ:**

- `favoriteToggleRequested` là **ý định**, chưa phải thành công.
- `favoriteSaveSucceeded` mang **sản phẩm canonical** do server trả, không chỉ `true`.
- `favoriteSaveFailed` không đồng nghĩa chắc chắn server chưa commit; `reason` cung cấp cơ sở để chọn rollback/reconcile.
- `productReconcileRequested` yêu cầu **GET canonical riêng**, không gửi lại mutation.
- `productsSessionEnded` đặt ranh giới phiên: result muộn không được sống qua đó.

### 5.1. Ai tạo operationId?

Bên phát intent (component/facade) tạo ID **trước khi dispatch**, không tạo random trong reducer. Có thể inject một service cấp ID cho app instance:

```ts
// operation-id.service.ts
import { Injectable } from '@angular/core';

@Injectable({ providedIn: 'root' })
export class OperationIdService {
  private nextValue = 0;

  next(): string {
    this.nextValue += 1;
    return 'op-' + this.nextValue;
  }

  nextReconcile(): string {
    this.nextValue += 1;
    return 'reconcile-' + this.nextValue;
  }
}
```

Generator đếm đơn giản này chỉ minh họa **tính duy nhất trong vòng đời một root app**. Nếu ID phải duy nhất qua tabs, reload, retry sau crash hoặc dùng làm idempotency key backend, cần UUID/correlation ID có domain uniqueness phù hợp. **ID không phải secret hoặc credential.**

## 6. Reducer: optimistic apply và guard chống action trùng

Một helper sao chép record trước khi xóa key:

```ts
// products.reducer.ts
function withoutKey<T>(
  record: Record<string, T>,
  key: string
): Record<string, T> {
  const next = { ...record };
  delete next[key];
  return next;
}
```

Ta thiết kế một **feature reducer** có invariant: nếu ID không tồn tại, chưa bootstrap, đã có pending hoặc đang reconcile thì **không chấp nhận** mutation mới.

```ts
// products.reducer.ts
import { createFeature, createReducer, on } from '@ngrx/store';
import {
  initialProductsState, productsAdapter, ProductsState
} from './products.state';
import {
  favoriteToggleRequested, favoriteSaveSucceeded,
  favoriteSaveFailed, productsBootstrapped,
  productReconcileRequested, productReconcileSucceeded,
  productReconcileNotFound, productReconcileFailed,
  productsSessionEnded
} from './products.actions';

function withoutKey<T>(
  record: Record<string, T>,
  key: string
): Record<string, T> {
  const next = { ...record };
  delete next[key];
  return next;
}

export const productsFeature = createFeature({
  name: 'products',
  reducer: createReducer(
    initialProductsState,

    // Chỉ bootstrapping một lần trong ví dụ. Không dùng action này
    // cho GET refresh tùy ý hoặc snapshot có thể đến muộn.
    on(productsBootstrapped, (state, { products }) =>
      state.initialized
        ? state
        : productsAdapter.setAll(products, {
            ...state,
            initialized: true
          })
    ),

    on(favoriteToggleRequested, (state, { id, operationId }) => {
      const current = state.entities[id];

      if (!state.initialized ||
          current === undefined ||
          state.pendingById[id] !== undefined ||
          state.reconcilingById[id] !== undefined ||
          state.needsReconcileById[id] === true) {
        return state;
      }

      // Snapshot cũ: chỉ dùng để phục hồi khi response còn hợp lệ.
      const before = { ...current };
      const desired = !current.isFavorite;

      const optimisticCount = Math.max(
        0,
        current.favoriteCount + (desired ? 1 : -1)
      );

      return productsAdapter.updateOne(
        {
          id,
          changes: {
            isFavorite: desired,
            favoriteCount: optimisticCount
          }
        },
        {
          ...state,
          pendingById: {
            ...state.pendingById,
            [id]: {
              operationId, before, desired,
              expectedVersion: current.version
            }
          },
          errorsById: withoutKey(state.errorsById, id)
        }
      );
    }),

    on(favoriteSaveSucceeded, (state, { id, operationId, product }) => {
      const pending = state.pendingById[id];
      if (pending?.operationId !== operationId) return state;

      const base = {
        ...state,
        pendingById: withoutKey(state.pendingById, id),
        errorsById: withoutKey(state.errorsById, id)
      };
      const current = state.entities[id];

      // Không hồi sinh record bị nguồn khác xóa và không hạ
      // version đã được cập nhật khi PUT còn chờ.
      if (product.id !== id || current === undefined ||
          product.version < pending.expectedVersion ||
          product.version < current.version) {
        return {
          ...base,
          needsReconcileById: {
            ...state.needsReconcileById,
            [id]: true
          },
          errorsById: {
            ...base.errorsById,
            [id]: 'Phản hồi không hợp lệ. Cần đối soát lại.'
          }
        };
      }

      return productsAdapter.setOne(product, {
        ...base,
        needsReconcileById:
          withoutKey(state.needsReconcileById, id)
      });
    }),

    on(favoriteSaveFailed, (state, action) => {
      const { id, operationId, reason, message } = action;
      const pending = state.pendingById[id];

      if (pending?.operationId !== operationId) return state;

      const current = state.entities[id];
      // Validation 400/422 được API xác nhận là chưa commit.
      // Các lỗi khác có thể cần tra cứu trạng thái server.
      const ambiguous = reason !== 'validation';

      const base: ProductsState = {
        ...state,
        pendingById: withoutKey(state.pendingById, id),
        errorsById: { ...state.errorsById, [id]: message },
        needsReconcileById: ambiguous
          ? { ...state.needsReconcileById, [id]: true }
          : state.needsReconcileById
      };

      // Chỉ rollback khi entity vẫn tồn tại và version
      // không bị một nguồn canonical khác thay đổi.
      if (!current ||
          current.version !== pending.expectedVersion) {
        return {
          ...base,
          needsReconcileById: {
            ...base.needsReconcileById,
            [id]: true
          }
        };
      }

      // Chỉ phục hồi hai field mà operation này đã đổi.
      // Không ghi đè name hoặc metadata mới từ nguồn khác.
      return productsAdapter.updateOne(
        {
          id,
          changes: {
            isFavorite: pending.before.isFavorite,
            favoriteCount: pending.before.favoriteCount
          }
        },
        base
      );
    }),

    on(productReconcileRequested,
      (state, { id, reconciliationId }) => {
        if (!state.initialized ||
            state.pendingById[id] !== undefined) return state;

        return {
          ...state,
          reconcilingById: {
            ...state.reconcilingById,
            [id]: reconciliationId
          }
        };
      }
    ),

    on(productReconcileSucceeded,
      (state, { id, reconciliationId, product }) => {
        if (state.reconcilingById[id] !== reconciliationId ||
            state.pendingById[id] !== undefined) {
          return state;
        }

        const base = {
          ...state,
          reconcilingById: withoutKey(
            state.reconcilingById, id
          )
        };
        const current = state.entities[id];

        // Tránh áp snapshot cũ hơn version đã có trong state.
        if (product.id !== id ||
            (current !== undefined &&
              product.version < current.version)) {
          return {
            ...base,
            needsReconcileById: {
              ...state.needsReconcileById,
              [id]: true
            },
            errorsById: {
              ...state.errorsById,
              [id]: 'Snapshot đối soát cũ hoặc sai ID.'
            }
          };
        }

        return productsAdapter.setOne(product, {
          ...base,
          needsReconcileById:
            withoutKey(state.needsReconcileById, id),
          errorsById: withoutKey(state.errorsById, id)
        });
      }
    ),

    on(productReconcileNotFound,
      (state, { id, reconciliationId }) => {
        if (state.reconcilingById[id] !== reconciliationId ||
            state.pendingById[id] !== undefined) {
          return state;
        }

        return productsAdapter.removeOne(id, {
          ...state,
          reconcilingById:
            withoutKey(state.reconcilingById, id),
          needsReconcileById:
            withoutKey(state.needsReconcileById, id),
          errorsById: {
            ...state.errorsById,
            [id]: 'Sản phẩm không còn tồn tại.'
          }
        });
      }
    ),

    on(productReconcileFailed,
      (state, { id, reconciliationId, message }) => {
        if (state.reconcilingById[id] !== reconciliationId) {
          return state;
        }

        return {
          ...state,
          reconcilingById:
            withoutKey(state.reconcilingById, id),
          needsReconcileById: {
            ...state.needsReconcileById, [id]: true
          },
          errorsById: {
            ...state.errorsById, [id]: message
          }
        };
      }
    ),

    on(productsSessionEnded, () => initialProductsState)
  )
});
```

Đây là **một thiết kế mẫu có policy cụ thể**, không phải reducer tổng quát cho mọi optimistic mutation. Mọi nhánh đều có lý do kiểm tra key, version và pending status.

### 6.1. Điều gì xảy ra khi user click hai lần rất nhanh?

Giả sử click 1 dispatch `favoriteToggleRequested(P01,op1)`:

- Reducer đổi `isFavorite` thành `true`, count từ 12 thành 13.
- `pendingById.P01.operationId='op1'`.

Click 2 dispatch `favoriteToggleRequested(P01,op2)` trước khi HTTP xong:

- Reducer thấy `pendingById.P01` và **trả state cũ**.
- Không đảo lại optimistic value, không tạo `op2` trong Store.

Nhưng **Effect vẫn thấy action op2**, bởi action stream không biết reducer đã trả state cũ. Vì thế Effect phải **kiểm pending operation sau khi action được reduce** trước khi gọi HTTP. Đây là ranh giới quan trọng, sẽ được triển khai ở phần 9.

### 6.2. Tại sao snapshot không được restore nguyên cả entity?

Giả sử trước operation, P01 có `name='Bàn phím'`. Một luồng khác cập nhật tên thành `'Bàn phím cơ'` trong lúc pending, nhưng không đổi favorite.

Nếu rollback dùng:

```ts
productsAdapter.setOne(pending.before, state);
```

thì tên mới bị ghi đè thành tên cũ. Trong ví dụ, rollback **chỉ sửa `isFavorite` và `favoriteCount`** — chính xác hai field mà operation đã optimistic update.

Với operation sửa nhiều field hoặc nested object, cần lưu **inverse patch** cho đúng các đường dẫn thay đổi, hoặc dùng version-based rebase. Không tự mặc định snapshot nguyên entity là cách rollback an toàn.

### 6.3. Giới hạn của version guard

Reducer kiểm `current.version === pending.expectedVersion` trước rollback. Điều này đúng khi:

- Phiên bản canonical không được sửa trong lúc operation pending, trừ khi một nguồn dữ liệu hợp lệ cập nhật version.
- Các nguồn nhận event không bí mật mutate entity object cũ.
- Không có hai optimistic operations cùng ID cùng lúc.

Nếu server event thay đổi dữ liệu mà giữ nguyên `version` (contract backend không nhất quán), guard không phát hiện. **Sửa hợp đồng version/event ordering** thay vì tin vào so sánh không có nghĩa.

## 7. Success: reconcile với dữ liệu canonical, không cố giữ phép đoán

Giao diện dự đoán P01:

```ts
{
  id: 'P01',
  name: 'Bàn phím',
  isFavorite: true,
  favoriteCount: 13,
  version: 7 // Vẫn là version cũ cho tới khi server xác nhận.
}
```

Server trả:

```ts
{
  id: 'P01',
  name: 'Bàn phím',
  isFavorite: true,
  favoriteCount: 15,
  version: 8
}
```

Khi action `favoriteSaveSucceeded({id:'P01',operationId:'op1',product})` khớp pending, reducer còn kiểm entity vẫn tồn tại và version response không thấp hơn version hiện hành, sau đó dùng `setOne` để áp **full snapshot** từ server và xóa pending. Kết quả hiển thị count **15**, không phải 13.

**Vì sao dùng `setOne` thay `updateOne` ở đây?** API ví dụ trả **Product đầy đủ có thẩm quyền**. `setOne` biểu thị thay record canonical. Nếu server chỉ trả `{isFavorite:true}`, không ép `as Product` để upsert/set và làm mất các field còn lại; khi đó cần contract PATCH một phần với version và xử lý tương ứng, hoặc GET full record.

### 7.1. Mã operation khớp nhưng ID server sai?

Không commit. Reducer đã có guard `product.id === id`, record vẫn tồn tại và version không bị hạ, nếu vi phạm thì đánh dấu reconcile. Tại data boundary, nên **validate DTO** trước khi phát success action, vì TypeScript `HttpClient.get<Product>` không kiểm schema runtime.

### 7.2. Server có thể trả kết quả khác optimistic value

Ví dụ policy server tự hủy favorite vì tài khoản bị hạn chế. Nếu server trả 2xx kèm record canonical `isFavorite=false`, reducer hiển thị `false`. Client không nên cưỡng ép `desired=true` sau khi server có thẩm quyền trả khác. Nếu API xem trường hợp này là lỗi nghiệp vụ, nên biểu diễn thành domain error rõ, không chỉ dựa vào HTTP status.

## 8. Failure: rollback có guard và đánh dấu reconcile khi bất định

Một failure có ít nhất ba nhóm:

| Tình huống | Kết luận có thể rút ra | Xử lý gợi ý |
|---|---|---|
| Validation từ chối chắc chắn trước commit | Thao tác không được chấp nhận | Rollback an toàn, hiển thị lỗi |
| HTTP 409 optimistic concurrency | Client dựa trên version cũ | Rollback dự đoán **và** refetch canonical |
| Network/timeout sau khi gửi | Không chắc server đã commit hay chưa | Đánh dấu unknown, reconcile/tra cứu |
| HTTP 500 | Backend có thể thất bại trước hoặc sau commit tùy contract | Không giả định đã rollback backend; reconcile nếu bất định |
| HTTP 404 | Entity có thể đã xóa hoặc quyền bị che bằng 404 | Theo API contract, reconcile hoặc hiện not-found |
| Response chứa sai entity/schema | Không thể dùng làm xác nhận | Bỏ qua, đánh dấu lỗi protocol và reconcile |

Trong reducer mẫu, `favoriteSaveFailed`:

1. Kiểm `operationId`. Nếu op đã bị thay thế hoặc session reset, **bỏ qua**.
2. Loại pending.
3. Xét entity còn tồn tại và version có còn giống snapshot trước không.
4. Nếu có, phục hồi **chỉ hai field được sửa optimistic**.
5. Nếu conflict/network/server/invalid-response, gắn `needsReconcileById[id]=true`.
6. Nếu không thể rollback an toàn (entity không có hoặc version đổi), **không khôi phục snapshot cũ** mà đánh dấu reconcile.

### 8.1. “Rollback thành công” không có nghĩa trạng thái đã chắc chắn đúng

`isFavorite=false` sau rollback P01/v7 có thể khác server P01/v8. Trong UI nên coi `needsReconcile=true` là trạng thái cần kiểm lại: hạn chế thao tác tiếp theo, hiển thị cảnh báo nhẹ hoặc tự trigger GET canonical.

**Không tuyên bố đã lưu thành công chỉ vì spinner biến mất.** Spinner chỉ nói một pipeline client kết thúc; server authority phải được xác định riêng.

### 8.2. Tại sao chặn click trong lúc reconcile?

Nếu user được click thêm khi GET canonical còn pending, snapshot mới có thể ghi đè operation vừa bắt đầu. Ví dụ mẫu từ chối `favoriteToggleRequested` khi `reconcilingById[id]` tồn tại. Chính sách này dễ hiểu và an toàn cho thao tác đơn giản; ứng dụng cần tương tác tốc độ cao có thể dùng queue/rebase nâng cao ở phần 16.

## 9. Effect nhận action, kiểm pending rồi mới gọi HTTP

NgRx Effects được cấp một stream actions. Một action có thể được dispatch nhưng **reducer không chấp nhận** vì có pending. Không được gửi HTTP mù quáng cho mọi `favoriteToggleRequested`.

### 9.1. Gateway khai báo yêu cầu có idempotency/version contract

```ts
// favorites.api.ts
import { HttpClient } from '@angular/common/http';
import { Injectable, inject } from '@angular/core';
import { Observable } from 'rxjs';
import { Product } from './products.model';

@Injectable({ providedIn: 'root' })
export class FavoritesApi {
  private readonly http = inject(HttpClient);

  setFavorite(
    id: string,
    desired: boolean,
    expectedVersion: number,
    operationId: string
  ): Observable<Product> {
    return this.http.put<Product>(
      '/api/products/' + encodeURIComponent(id) + '/favorite',
      {
        isFavorite: desired,
        expectedVersion
      },
      {
        headers: {
          'Idempotency-Key': operationId
        }
      }
    );
  }

  getById(id: string): Observable<Product> {
    return this.http.get<Product>(
      '/api/products/' + encodeURIComponent(id)
    );
  }
}
```

**Hợp đồng API là giả định minh họa:** backend phải thực sự nhận `expectedVersion`, kiểm conflict và hỗ trợ `Idempotency-Key` nếu muốn chống duplicate commit. Chỉ gửi một header không tự khiến server xử lý idempotent; cần định nghĩa scope key (tenant/user/operation), TTL và response replay ở backend.

`PUT` với **giá trị đích** `isFavorite=true` thường dễ làm idempotent hơn endpoint `POST /toggle` có nghĩa “đảo trạng thái một lần”. Tuy nhiên tính idempotent theo HTTP semantics không thay thế **version check** khi có nhiều writers.

### 9.2. Phân loại lỗi trước khi phát action

```ts
// favorites-error.ts
import { HttpErrorResponse } from '@angular/common/http';
import { FailureReason } from './products.state';

export function classifyFavoriteError(
  error: unknown
): FailureReason {
  if (!(error instanceof HttpErrorResponse)) {
    return 'invalid-response';
  }

  if (error.status === 409 || error.status === 412) {
    return 'conflict';
  }
  if (error.status === 0) return 'network';
  if (error.status === 400 || error.status === 422) {
    return 'validation';
  }
  if (error.status === 404) return 'not-found';
  return 'server';
}
```

Lỗi được phân loại để **reducer/UI quyết định**, không đưa raw error body, token hoặc response headers nhạy cảm vào action. HTTP status 412 thường gắn với `If-Match`/precondition trong API có hỗ trợ; code minh họa dùng version ở body, nên backend có thể trả 409 thay vì 412.

### 9.3. Effect mutation dùng `mergeMap` giữa các ID

```ts
// favorites.effects.ts
import { Injectable, inject } from '@angular/core';
import { Actions, createEffect, ofType } from '@ngrx/effects';
import { Store } from '@ngrx/store';
import {
  EMPTY, catchError, map, mergeMap, of, takeUntil
} from 'rxjs';
import { FavoritesApi } from './favorites.api';
import { classifyFavoriteError } from './favorites-error';
import { productsFeature } from './products.reducer';
import {
  favoriteToggleRequested, favoriteSaveSucceeded,
  favoriteSaveFailed, productReconcileRequested,
  productReconcileSucceeded, productReconcileNotFound,
  productReconcileFailed, productsSessionEnded
} from './products.actions';

@Injectable()
export class FavoritesEffects {
  private readonly actions$ = inject(Actions);
  private readonly store = inject(Store);
  private readonly api = inject(FavoritesApi);

  // Tạo một Signal cố định, không tạo selector mới mỗi action.
  private readonly featureState =
    this.store.selectSignal(productsFeature.selectProductsState);

  readonly save$ = createEffect(() =>
    this.actions$.pipe(
      ofType(favoriteToggleRequested),

      // Có thể chạy song song cho các ID khác nhau.
      mergeMap(({ id, operationId }) => {
        // Effects nhận action sau khi reducer xử lý.
        // Nếu reducer từ chối op2 vì op1 đang pending,
        // op2 sẽ không khớp và KHÔNG phát HTTP.
        const pending = this.featureState().pendingById[id];
        if (pending?.operationId !== operationId) return EMPTY;

        return this.api.setFavorite(
          id,
          pending.desired,
          pending.expectedVersion,
          operationId
        ).pipe(
          map(product => favoriteSaveSucceeded({
            id, operationId, product
          })),
          catchError((error: unknown) =>
            of(favoriteSaveFailed({
              id, operationId,
              reason: classifyFavoriteError(error),
              message: 'Không xác nhận được thay đổi yêu thích.'
            }))
          )
        );
      })
    )
  );

  readonly reconcile$ = createEffect(() =>
    this.actions$.pipe(
      ofType(productReconcileRequested),
      mergeMap(({ id, reconciliationId }) => {
        // Chỉ GET nếu reducer đã chấp nhận lượt reconcile.
        if (this.featureState().reconcilingById[id] !==
            reconciliationId) {
          return EMPTY;
        }

        return this.api.getById(id).pipe(
          map(product => productReconcileSucceeded({
            id, reconciliationId, product
          })),
          catchError((error: unknown) => {
            // 404 chỉ được coi là entity không tồn tại khi
            // API contract thật sự có ý nghĩa đó.
            if (classifyFavoriteError(error) === 'not-found') {
              return of(productReconcileNotFound({
                id, reconciliationId
              }));
            }

            return of(productReconcileFailed({
              id, reconciliationId,
              message: 'Chưa thể đồng bộ lại sản phẩm.'
            }));
          }),

          // Hủy GET read-only khi phiên sản phẩm kết thúc.
          takeUntil(this.actions$.pipe(
            ofType(productsSessionEnded)
          ))
        );
      })
    )
  );
}
```

**Giải thích quyết định concurrency:**

- `mergeMap` cho phép P01 và P02 **cùng lưu**. Reducer chặn **hai op trên cùng P01** trong phạm vi feature.
- Effect đọc `pendingById[id]` sau reducer để bỏ action đã bị từ chối, không gửi HTTP thừa.
- `catchError` nằm trong inner HTTP, nên một lỗi không làm chết toàn bộ Effect.
- `favoriteSaveSucceeded` mang dữ liệu canonical; reducer mới có quyền commit sau khi kiểm operationId.
- `reconcile$` lấy bản ghi hiện hành, có `reconciliationId` để bỏ GET cũ.
- `takeUntil(productsSessionEnded)` chỉ hủy **GET reconciliation**, không nằm ngoài entire Effect stream; lần đăng nhập mới vẫn có thể dùng Effect.
- Đối với **PUT mutation**, ví dụ không khẳng định unsubscribe khi logout sẽ rollback server. State reset đã làm reducer bỏ result muộn; backend phải bảo vệ auth/session và idempotency.

### 9.4. Vì sao không dùng `switchMap` toàn cục cho save?

Timeline:

```text
t0: P01 -> PUT P01 pending
t1: P02 -> PUT P02
```

Nếu dùng `switchMap` chung, action P02 **unsubscribe** PUT P01 dù chúng là hai sản phẩm độc lập. Server P01 có thể đã commit, trong khi client không nhận result để clear pending. Đây là lỗi concurrency.

`mergeMap` hợp lý với **ID độc lập** và reducer single-flight mỗi ID. Nếu nghiệp vụ bắt buộc thứ tự lệnh toàn hệ thống, `concatMap` có thể phù hợp nhưng gây queue; nếu chỉ chấp nhận một lệnh bất kể ID, `exhaustMap` có thể phù hợp nhưng sẽ bỏ P02. Luôn chọn toán tử theo **ý nghĩa command**.

### 9.5. Một lưu ý về errors ngoài HTTP

Nếu `FavoritesApi.setFavorite(...)` ném exception **đồng bộ** trước khi trả Observable (ví dụ bug trong mapper), `catchError` được đặt bên trong `.pipe` không bắt exception xảy ra **trước khi có inner Observable**. Nên để gateway giữ contract trả Observable, validate đầu vào có kiểm soát và test cả lỗi mapping. Trong production, có thể dùng `defer` để đưa bước có thể throw vào Observable nếu cần, rồi phân loại lỗi đúng.

## 10. Đăng ký Store, feature reducer và Effects

```ts
// app.config.ts
import { ApplicationConfig } from '@angular/core';
import { provideHttpClient } from '@angular/common/http';
import { provideStore, provideState } from '@ngrx/store';
import { provideEffects } from '@ngrx/effects';
import { productsFeature } from './products.reducer';
import { FavoritesEffects } from './favorites.effects';

export const appConfig: ApplicationConfig = {
  providers: [
    provideHttpClient(),
    provideStore(),
    provideState(productsFeature),
    provideEffects(FavoritesEffects)
  ]
};
```

Nếu ứng dụng đã có root Store, không gọi `provideStore()` lần hai trong route chỉ để thêm feature. Dùng `provideState(productsFeature)`/`provideEffects(FavoritesEffects)` tại injector phù hợp. Đảm bảo Effects không bắt đầu nghe mutation trước khi feature state có owner/initialization contract rõ.

**Chú ý lazy route:** provider ở route không bảo đảm bị destroy ngay lúc user rời URL; Router có thể cache environment injector. Vì thế session reset, request guard và data ownership phải được thiết kế **tường minh**, không dựa hoàn toàn vào lifecycle provider.

## 11. Selectors và Angular Signals: optimistic state là read model

Adapter cung cấp các selector cơ bản; component cần cả entity và metadata pending.

```ts
// products.selectors.ts
import { createSelector } from '@ngrx/store';
import { productsAdapter } from './products.state';
import { productsFeature } from './products.reducer';

export const {
  selectAll, selectEntities, selectIds, selectTotal
} = productsAdapter.getSelectors(
  productsFeature.selectProductsState
);

export const selectProductCards = createSelector(
  selectAll,
  productsFeature.selectPendingById,
  productsFeature.selectReconcilingById,
  productsFeature.selectNeedsReconcileById,
  productsFeature.selectErrorsById,
  (products, pending, reconciling, needsReconcile, errors) =>
    products.map(product => ({
      ...product,
      saving: pending[product.id] !== undefined,
      reconciling: reconciling[product.id] !== undefined,
      needsReconcile: needsReconcile[product.id] === true,
      error: errors[product.id] ?? null
    }))
);
```

Đây là selector **thuần**: chỉ đọc các inputs, tạo read model; không dispatch action hoặc gọi HTTP. Kết quả có cả giá trị optimistic và trạng thái pending, giúp UI không nhầm “đã hiển thị” với “đã được server xác nhận”.

### 11.1. Component OnPush dispatch intent

```ts
// products-page.component.ts
import {
  ChangeDetectionStrategy, Component, inject
} from '@angular/core';
import { Store } from '@ngrx/store';
import { OperationIdService } from './operation-id.service';
import {
  favoriteToggleRequested, productReconcileRequested
} from './products.actions';
import { selectProductCards } from './products.selectors';

@Component({
  selector: 'app-products-page',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <ul>
      @for (product of cards(); track product.id) {
        <li>
          <strong>{{ product.name }}</strong>
          <span>{{ product.favoriteCount }} lượt thích</span>

          <button type="button"
                  [disabled]="product.saving ||
                              product.reconciling ||
                              product.needsReconcile"
                  (click)="toggle(product.id)">
            {{ product.isFavorite ? 'Bỏ yêu thích' : 'Yêu thích' }}
          </button>

          @if (product.saving) {
            <span role="status">Đang xác nhận...</span>
          }
          @if (product.reconciling) {
            <span role="status">Đang đồng bộ...</span>
          }
          @if (product.needsReconcile && !product.reconciling) {
            <button type="button"
                    (click)="reconcile(product.id)">
              Kiểm tra lại dữ liệu
            </button>
          }
          @if (product.error; as error) {
            <span role="alert">{{ error }}</span>
          }
        </li>
      }
    </ul>
  `
})
export class ProductsPageComponent {
  private readonly store = inject(Store);
  private readonly ids = inject(OperationIdService);

  readonly cards = this.store.selectSignal(selectProductCards);

  toggle(id: string): void {
    this.store.dispatch(favoriteToggleRequested({
      id,
      operationId: this.ids.next()
    }));
  }

  reconcile(id: string): void {
    this.store.dispatch(productReconcileRequested({
      id,
      reconciliationId: this.ids.nextReconcile()
    }));
  }
}
```

- Template chỉ **đọc** Signal từ Store. Không có `product.isFavorite = true` trong component.
- Nút disabled tăng khả năng hiểu trạng thái, nhưng **không phải guard duy nhất**: action có thể đến từ service, keyboard automation hay component khác. Reducer vẫn bảo vệ single-flight.
- Nếu cần accessibility, nên mô tả optimistic pending và announce failure bằng trạng thái/ARIA phù hợp.
- `role="status"`/`role="alert"` giúp người dùng nhận phản hồi, không thay logic commit.

### 11.2. UI không nên giấu trạng thái pending

Nếu nút đổi màu ngay mà không có dấu hiệu “đang xác nhận”, người dùng có thể hiểu server đã lưu. Thiết kế UX có thể nhẹ, nhưng phải có feedback rõ khi failure và đường hồi phục để tránh trạng thái yên lặng sai lệch.

## 12. Reconciliation: GET không phải là gửi lại PUT

Giả sử HTTP PUT P01 timeout. Có hai khả năng:

1. Server chưa lưu.
2. Server đã lưu và response thất lạc.

Retry PUT với **cùng idempotency key** có thể an toàn **nếu backend thực sự hỗ trợ** idempotency; gửi lặp một lệnh “toggle” không có key có thể đảo trạng thái lần nữa.

Một hướng dễ giải thích là:

```text
favoriteSaveFailed(P01, op1, network)
       |
rollback có guard + needsReconcile[P01] = true
       |
productReconcileRequested(P01, rec1)
       |
GET /api/products/P01
       |
server snapshot canonical, version mới
       |
productReconcileSucceeded(P01, rec1, product)
       |
Reducer kiểm rec1 vẫn hiện hành
       |
setOne(product), clear needsReconcile
```

### 12.1. Reconcile nhận record đầy đủ

`productReconcileSucceeded` chỉ commit khi:

- `reconcilingById[id]===reconciliationId`.
- Không có mutation mới pending của cùng ID.
- Response ID trùng ID yêu cầu.
- Response version **không thấp hơn** version hiện có.
- Ngữ cảnh session/tenant vẫn hợp lệ (ví dụ kết thúc phiên đã reset toàn bộ pending/reconciling).

Nếu thiếu một điều kiện, không tự nhận snapshot là canonical. Trong hệ thống eventual consistency, GET từ replica có thể trả version cũ; cần read-your-writes consistency hoặc retry đối soát theo backoff có giới hạn.

### 12.2. 404 nghĩa gì?

Trong ví dụ, `productReconcileNotFound` xóa entity khỏi collection sau GET 404 **khi API cam kết 404 có nghĩa bản ghi không còn tồn tại trong scope đang được quyền đọc**.

Nếu backend chủ ý trả 404 cả khi **không có quyền**, hoặc dùng cache/replica chậm, việc xóa entity như kết luận chắc chắn có thể không phù hợp. Khi đó biểu diễn `unavailable/permission/unknown` và chọn chính sách refetch/auth phù hợp thay vì `removeOne` trực tiếp.

### 12.3. Reconcile phải được trigger có owner

Ví dụ UI cung cấp nút `Kiểm tra lại dữ liệu`. Trong ứng dụng hoàn chỉnh, một coordinator/Effect có thể tự dispatch `productReconcileRequested` sau failure loại `network/conflict`. Nhưng **đừng tạo vòng retry GET vô hạn** nếu server tiếp tục 503; cần backoff, giới hạn retry và UI error state.

## 13. Một yêu cầu cần thiết: GET danh sách cũ không được phá optimistic state

Một lỗi khá phổ biến:

```text
t0 GET /products bắt đầu; server snapshot P01 favorite=false
t1 User favorite P01 -> optimistic true (op1)
t2 PUT thành công; server canonical favorite=true, version=8
t3 GET t0 trả về snapshot cũ version=7
t4 Reducer gọi adapter.setAll(snapshot cũ)
   -> Favorite lại về false dù save đã thành công
```

**Nguyên nhân:** lifecycle của GET list **độc lập** với PUT. Chỉ dùng `switchMap` trong Effect tải danh sách không bảo vệ bản ghi khỏi một action success của GET được tạo trước mutation.

### 13.1. Ba chính sách thay thế

1. **Guard generation:** mutation mới làm vô hiệu hóa request snapshot đang chờ; reducer từ chối GET list success của generation cũ.
2. **Version-aware merge:** với mỗi entity server trả, chỉ áp snapshot nếu version không thấp hơn record hiện có; giữ optimistic pending fields theo policy.
3. **Query cache theo key:** phân biệt tenant/filter/page, invalidation đúng phạm vi; re-fetch khi mutation kết thúc.

Đối với demo một list hiện hành, **guard generation** dễ nhất. Nhưng nếu GET mới bắt đầu **trong lúc** optimistic operation pending, không tự `setAll` lên collection; phải đợi mutation settle rồi reconcile hoặc merge có bảo vệ per ID.

### 13.2. Ví dụ guard GET generation

```ts
// Biến thể mở rộng state: thêm pendingListRequestId vào ProductsState.
interface ListRequestMetadata {
  pendingListRequestId: string | null;
}

// Actions minh họa tương ứng:
// listRequested({ requestId })
// listSucceeded({ requestId, products })

on(listRequested, (state, { requestId }) => ({
  ...state,
  pendingListRequestId: requestId
})),

on(listSucceeded, (state, { requestId, products }) => {
  if (state.pendingListRequestId !== requestId) {
    return state;
  }

  // Không thay snapshot toàn bộ khi có optimistic operation
  // hoặc reconcile đang diễn ra.
  if (Object.keys(state.pendingById).length > 0 ||
      Object.keys(state.reconcilingById).length > 0) {
    return {
      ...state,
      pendingListRequestId: null
      // Có thể set 'refreshNeeded' để tải lại sau settle.
    };
  }

  return productsAdapter.setAll(products, {
    ...state,
    pendingListRequestId: null
  });
})
```

**Đoạn trên là phần mở rộng có chủ đích, không chèn vào reducer ở phần 6 nguyên xi** vì phải khai báo field `pendingListRequestId` trong `ProductsState` và actions list. Khi optimistic request được chấp nhận, nó còn cần invalidate `pendingListRequestId` hiện hành; hoặc cần version guard trên từng entity sau mutation success. Nếu chỉ thêm điều kiện `pending.length===0`, vẫn có thể mắc race ở `t3` khi pending đã clear nhưng GET cũ chưa trả.

### 13.3. Hoàn thiện luồng invalidation

Để áp dụng cách 1:

- Mỗi list GET có `requestId`.
- Khi **bắt đầu mutation optimistic**, reducer đặt list request hiện hành về `null` hoặc tăng `listGeneration`.
- Khi success/failure/reconcile kết thúc, một coordinator có thể dispatch list refresh mới với ID mới.
- `listSucceeded` chỉ commit khi ID khớp **và** không xung đột với pending mutation.
- Nếu response của list chỉ chứa một page, không dùng `setAll` của cả catalog chung mà không có query/page ownership rõ.

**Quan trọng:** tên `listSucceeded` không có quyền ưu tiên cao hơn `favoriteSaveSucceeded`. Reducer phải quyết định **event nào được phép ghi lên state ở thời điểm hiện tại**, không dựa vào thứ tự HTTP tình cờ.

## 14. Rollback có điều kiện khi bản ghi đã đổi giữa chừng

Giả sử P01 trước optimistic op có:

```ts
{ id: 'P01', name: 'Bàn phím', isFavorite: false,
  favoriteCount: 12, version: 7 }
```

User favorite -> UI true/13. Sau đó một WebSocket event hợp lệ cập nhật tên P01 thành “Bàn phím cơ” và version 8. HTTP save op1 trả lỗi.

**Rollback nguyên object** sẽ làm mất tên mới. **Rollback hai field nhưng không kiểm version** cũng có thể vô tình đảo một thay đổi favorite do writer khác. Reducer mẫu chọn:

```ts
if (current.version !== pending.expectedVersion) {
  // Bản ghi đã đổi canonical trong lúc operation chờ.
  // Không đảo bằng snapshot cũ; yêu cầu reconcile.
  return markNeedsReconcile(state, id);
}
```

Đây là ví dụ của **conditional rollback**: chỉ đảo khi ta có cơ sở tin các field vẫn ở trạng thái optimistic do **chính operation** tạo ra.

### 14.1. Điều kiện mạnh hơn khi domain có nhiều writers

Một số hệ thống cần lưu:

- `baseVersion` và `serverMutationId`.
- `fieldRevision`/ETag theo domain.
- Danh sách optimistic operations trên mỗi entity.
- Chính sách conflict resolution ở backend.
- Idempotency key, expectedVersion và query canonical sau lỗi.

Một client-side timestamp `Date.now()` không đủ để quyết định server event nào “mới” hơn khi đồng hồ các máy không đồng bộ. Dùng **revision token từ backend** hoặc một thứ tự sự kiện được server đảm bảo.

### 14.2. Lưu bản inverse patch, không chỉ full snapshot

Nếu command chỉ cập nhật favorite:

```ts
interface FavoriteInversePatch {
  id: string;
  operationId: string;
  beforeIsFavorite: boolean;
  beforeCount: number;
  baseVersion: number;
}
```

Đây có thể là metadata nhỏ hơn snapshot `Product`. Khi rollback, chỉ ghi `isFavorite` và `favoriteCount` nếu operation và version vẫn phù hợp. Cần mở rộng nếu command sửa nested arrays hoặc một tập field khác.

## 15. Khi user click liên tục: single-flight, queue, coalesce hay rebase?

Bài demo chọn **single-flight mỗi ID**. Trong thực tế có bốn policy:

| Policy | Hành vi click cùng ID trong lúc chờ | Khi phù hợp |
|---|---|---|
| **Single-flight** | Chặn thao tác thứ hai cho tới khi settle | Yêu thích, toggle nhỏ, UX chấp nhận nút disabled |
| **Queue** | Giữ mọi command, gửi tuần tự | Thay đổi cần giữ thứ tự và mọi command có ý nghĩa |
| **Coalesce latest desired** | Ghi nhận ý định đích mới nhất, gửi lại khi operation trước settle | Toggle nhanh; chỉ trạng thái cuối quan trọng |
| **Optimistic rebase** | Cho nhiều pending operations cùng tồn tại, tính view từ base + ordered patches | Editor/collaboration phức tạp |

### 15.1. Vì sao snapshot rollback đơn giản không đủ cho hai operations?

Timeline:

```text
S0: false / 12
op1 optimistic: true / 13
op2 optimistic: false / 12
op1 server fail
op2 server success
```

Nếu rollback op1 về `false/12` sau khi op2 đã áp, bạn đã **khôi phục một snapshot trung gian** mà không xét operation mới. Nếu success op2 trả sau đó thì có thể tạm ổn, nhưng nếu thứ tự lỗi/ACK khác, UI dễ sai.

Giải pháp không phải chỉ thêm `takeUntil`; cần **operation log/replay hoặc coalescing policy**.

### 15.2. Mô hình rebase khái niệm

```text
serverBase(version=7, false, 12)
pendingOperations:
  - op1: set true
  - op2: set false
optimisticView = reduce(serverBase, pendingOperations)

ACK(op1) -> cập nhật serverBase theo canonical op1
            bỏ op1 khỏi pending
            replay op2 lên base mới

FAIL(op1) -> bỏ op1 khỏi pending
             replay op2 lên base còn hiệu lực
             có thể phải reconcile serverBase
```

Cần thứ tự operation, version/correlation, conflict và rollback policy. Không triển khai log này chỉ để sửa một lỗi double click nếu UX có thể hợp lý với single-flight; chi phí thiết kế/kiểm thử cao hơn nhiều.

### 15.3. `concatMap` toàn cục cũng không đủ nếu các nguồn dữ liệu khác ghi vào Store

`concatMap` xếp hàng những HTTP mà **một Effect** quản lý. Nó không ngăn WebSocket, GET cache hoặc service khác dispatch action song song. Invariant cuối cùng phải được kiểm **trong reducer/data owner**, không chỉ phụ thuộc vào một RxJS operator.

## 16. Optimistic create với temporary ID

Yêu thích dùng entity đã có ID. Với **tạo mới**, backend có thể là bên cấp ID. Optimistic UI cần một temporary ID:

```ts
interface Task {
  id: string;
  title: string;
  version: number;
}

interface PendingCreate {
  operationId: string;
  temporaryId: string;
}
```

Workflow:

```text
User tạo "Việc A"
     |
Client tạo temp:op-123 -> addOne({id:'temp:op-123',title:'Việc A'})
     |
POST /tasks với Idempotency-Key op-123
     |
     +-- Success: {id:'T789',title:'Việc A',version:1}
     |      |
     |    removeOne(temp) + addOne(canonical)
     |      |
     |    cập nhật selectedId/route/refs nếu trỏ temp
     |
     +-- Failure chắc chắn: removeOne(temp) có guard opId
     |
     +-- Timeout/unknown: giữ pending unknown hoặc reconcile
            theo operationId (không tạo POST vô hạn)
```

**Hai lưu ý bắt buộc:**

1. Đổi ID không chỉ là sửa `entity.id`: phải cập nhật mọi reference, selection, cache key và route đang trỏ tới temporary ID trong **một transition nhất quán**.
2. Nếu response success đến sau khi user đã xóa draft/temp hoặc chuyển tenant, không tự thêm entity vào phiên mới. Cần operation/session guard.

### 16.1. Không upsert một entity partial vào collection

Nếu server mới trả `{id:'T789'}` nhưng entity type bắt buộc `title/version`, đừng ép kiểu `as Task` để `upsertOne`. Hoặc API phải trả entity canonical đầy đủ, hoặc client dùng mapping/GET bổ sung với policy rõ.

### 16.2. Có thể xóa một temp item trước khi POST hoàn tất?

Có, nhưng phải xác định nghiệp vụ:

- Cancel chỉ **local UI** có thể không cancel POST đã tới server.
- Nếu server đã tạo, cần DELETE với ID canonical sau đó hoặc workflow “undo” riêng.
- Nếu backend hỗ trợ idempotent create và status lookup theo operationId, có thể reconcile an toàn sau timeout.

Nút “Undo” có thể là một **compensating command**, không phải rollback transaction backend thật.

## 17. Optimistic delete và tombstone

Với xóa entity, muốn UI bỏ dòng ngay:

```text
deleteRequested(P01, op1)
    |
Store removeOne(P01), lưu snapshot + vị trí/thứ tự
    |
HTTP DELETE P01
    |
Success -> bỏ pending
Failure chắc chắn -> restore snapshot có guard
Unknown -> reconcile/tra cứu lại
```

Một lỗi tinh vi: user xóa P01 tạm thời, GET mới trả một snapshot không còn P01, rồi DELETE thất bại. Nếu rollback vô điều kiện `addOne(oldP01)`, client có thể **hồi sinh bản ghi đã bị xóa ở server**.

### 17.1. Chọn tombstone thay vì xóa khỏi dictionary ngay

Với hệ thống cần tránh resurrection, lưu:

```ts
type PendingDelete = {
  id: string;
  operationId: string;
  before: Task;
};

type DeleteViewState = {
  tasks: readonly Task[];
  pendingDeleteIds: readonly string[];
};
```

Read model lọc những ID trong `pendingDeleteIds` để item **biến mất khỏi UI** mà entity canonical vẫn được giữ trong Store cho tới khi server xác nhận. Nếu failure, xóa tombstone để UI hiện lại; nếu success, thực sự `removeOne`. Nhưng vẫn cần version/session guards khi dữ liệu bên ngoài thay đổi.

### 17.2. Undo không tự đảo ngược backend DELETE

Nếu delete đã commit, muốn phục hồi phải có **restore endpoint/compensating operation** mà backend cho phép. Không nhận một click “Undo” là bằng chứng dữ liệu đã xuất hiện lại ở server chỉ vì reducer `addOne` local.

## 18. Server version, ETag và idempotency là hợp đồng ngoài NgRx

NgRx không tự triển khai optimistic concurrency control cho backend. Thiết kế hiệu quả thường phối hợp:

### 18.1. Expected version / If-Match

Ví dụ:

```http
PUT /api/products/P01/favorite
Content-Type: application/json
Idempotency-Key: op-123

{"isFavorite":true,"expectedVersion":7}
```

Server chỉ chấp nhận khi bản ghi vẫn ở version 7; nếu đã lên version 8, trả conflict (ví dụ 409). Trong API dùng ETag có thể dùng header `If-Match` và HTTP 412. Hai cách cần contract rõ; không tự kết hợp bừa khi backend chỉ hiểu một trong hai.

### 18.2. Idempotency key

Một operation có key ổn định qua **các lần retry của cùng operation**. Nếu sau timeout client gửi lại command với **key mới**, backend có thể thực hiện thêm một lần nếu endpoint không idempotent.

Backend cần quyết định:

- Scope key: user/tenant + loại operation.
- Thời gian giữ kết quả của key.
- Key trùng mà body khác sẽ bị từ chối hay xử lý ra sao.
- Response lưu/replay cho lần retry.
- Mối quan hệ giữa key và transaction commit.

**Header đơn thuần không đảm bảo idempotency.** Nhiều HTTP client gửi header nhưng server bỏ qua; phải test contract thật.

### 18.3. Version không phải timestamp client

`version` có thể là số tăng, revision opaque hoặc ETag. Client nên coi nó là giá trị do backend định nghĩa. Nếu backend có nhiều replica eventual consistency, GET ngay sau PUT có thể trả bản cũ; cần cơ chế read-your-writes, sticky read, server watermark hoặc retry đối soát có giới hạn.

### 18.4. Authorization vẫn do server quyết định

Client có thể vô hiệu hóa nút khi chưa được quyền, nhưng attacker có thể gửi HTTP trực tiếp. Optimistic update không được dùng làm chứng cứ quyền; server cần kiểm quyền, tenant, resource ownership và invariant nghiệp vụ ở thời điểm commit.

## 19. Xử lý logout/đổi tenant và phản hồi tới muộn

State phải có **ranh giới phiên**. Reducer mẫu nhận `productsSessionEnded` và trở về `initialProductsState`:

```ts
on(productsSessionEnded, () => initialProductsState)
```

Khi result op1 tới sau logout:

```ts
const pending = state.pendingById[id];
if (pending?.operationId !== operationId) return state;
```

Vì pending đã rỗng, result không được commit. Một GET reconcile cũ cũng bị chặn vì `reconcilingById[id]` đã rỗng.

### 19.1. Không đủ nếu operationId bị dùng lại qua session

Nếu một root service reset counter về 1 khi đổi account trong **cùng app instance**, response cũ `(P01,op1)` có thể trùng operation mới `(P01,op1)` trong phiên kế tiếp. Cần ID duy nhất đủ scope, hoặc đưa `sessionGeneration/tenantId` vào action/pending guard.

### 19.2. Effect có nên hủy request mutation khi logout?

Có thể unsubscribe để tiết kiệm tài nguyên, nhưng **không kết luận server đã ngừng** xử lý PUT/POST/DELETE. Nếu side effect đã tới backend, cần tra cứu kết quả theo operation ID hoặc để backend thực thi policy xác thực/idempotency. Reducer phải bỏ mọi result không thuộc phiên còn hiệu lực.

### 19.3. Không cache chung ID giữa tenant

Nếu tenant A và B đều có `P01`, key dictionary `P01` không đủ để phân vùng cache dùng chung. Cần reset khi đổi tenant, hoặc dùng key composite có encoding an toàn, và bảo đảm mọi request/result luôn mang đúng tenant/session context.

### 19.4. Cả snapshot khởi tạo cũng phải có session guard

Trong reducer mẫu, `productsBootstrapped` chỉ là action **khởi tạo một lần, đến từ data owner đã xác thực phiên**. Nó không được dùng trực tiếp để nhận mọi kết quả GET. Nếu request khởi tạo của tenant A có thể trả **sau** `productsSessionEnded`, state mới đã có `initialized=false` nên bản reducer tối giản vẫn có thể nạp dữ liệu cũ khi action bootstrap bị phát lại. **Không được coi reset `pendingById` là bảo vệ cho tất cả các action khởi tạo.**

Với ứng dụng có login/logout hoặc chuyển tenant mà không reload, mở rộng model và action bằng một token phiên:

```ts
// Phương án mở rộng (không phải đoạn paste nguyên xi vào reducer mẫu):
interface SessionScopedProductsState extends ProductsState {
  activeSessionId: string | null;
}

// productsSessionStarted({ sessionId }) đặt owner phiên hiện tại.
// productsBootstrapped({ sessionId, products }) mang cùng sessionId.
on(productsSessionStarted, (_state, { sessionId }) => ({
  ...initialProductsState,
  activeSessionId: sessionId
})),

on(productsBootstrapped, (state, { sessionId, products }) =>
  state.activeSessionId !== sessionId || state.initialized
    ? state
    : productsAdapter.setAll(products, {
        ...state, initialized: true
      })
)
```

Khi áp dụng biến thể này, phải **đổi kiểu state và payload action đồng bộ**, đồng thời đưa session token vào hoặc kiểm tại boundary của **mọi mutation và reconciliation** có thể tới muộn. `sessionId` phải đủ duy nhất trong phạm vi những requests có thể còn đang chạy. Một test quan trọng: bắt đầu GET tenant A → logout → bắt đầu phiên B → GET A trả → reducer **không** nạp entity A. Ngay cả khi client guard đúng, backend vẫn phải kiểm quyền và tenant cho mọi request.

## 20. Unit test reducer: optimistic apply, success và rollback

Reducer thuần có thể kiểm trực tiếp, không cần HTTP.

### 20.1. Fixture và helper seed

```ts
// products.reducer.spec.ts
import { productsFeature } from './products.reducer';
import { initialProductsState, productsAdapter } from './products.state';
import { Product } from './products.model';
import {
  productsBootstrapped,
  favoriteToggleRequested,
  favoriteSaveSucceeded,
  favoriteSaveFailed,
  productReconcileRequested,
  productReconcileSucceeded,
  productsSessionEnded
} from './products.actions';

const reducer = productsFeature.reducer;

const p01: Product = {
  id: 'P01',
  name: 'Bàn phím',
  isFavorite: false,
  favoriteCount: 12,
  version: 7
};

const p02: Product = {
  id: 'P02',
  name: 'Chuột',
  isFavorite: false,
  favoriteCount: 3,
  version: 2
};

function seeded() {
  return reducer(
    initialProductsState,
    productsBootstrapped({ products: [p01, p02] })
  );
}
```

### 20.2. Optimistic apply xảy ra ngay, nhưng pending vẫn tồn tại

```ts
it('click favorite cập nhật ngay và lưu operation snapshot', () => {
  const before = seeded();
  const after = reducer(
    before,
    favoriteToggleRequested({
      id: 'P01', operationId: 'op1'
    })
  );

  expect(before.entities['P01']?.isFavorite).toBeFalse();
  expect(before.entities['P01']?.favoriteCount).toBe(12);

  expect(after.entities['P01']?.isFavorite).toBeTrue();
  expect(after.entities['P01']?.favoriteCount).toBe(13);
  expect(after.entities['P01']?.version).toBe(7);

  expect(after.pendingById['P01']?.operationId).toBe('op1');
  expect(after.pendingById['P01']?.before).toEqual(p01);
  expect(after.entities['P01']).not.toBe(before.entities['P01']);
});
```

**Hai assertion về `before` rất quan trọng**: nếu reducer mutate entity cũ thì output có thể trông đúng nhưng source đã bị sửa, làm selectors/time-travel sai.

### 20.3. Success thay optimistic count bằng canonical count

```ts
it('success hợp lệ commit snapshot server', () => {
  const optimistic = reducer(
    seeded(),
    favoriteToggleRequested({
      id: 'P01', operationId: 'op1'
    })
  );

  const canonical: Product = {
    ...p01,
    isFavorite: true,
    favoriteCount: 15,
    version: 8
  };

  const confirmed = reducer(
    optimistic,
    favoriteSaveSucceeded({
      id: 'P01',
      operationId: 'op1',
      product: canonical
    })
  );

  expect(confirmed.entities['P01']).toEqual(canonical);
  expect(confirmed.pendingById['P01']).toBeUndefined();
  expect(confirmed.needsReconcileById['P01']).toBeUndefined();
});
```

Khi server trả `favoriteCount=15`, đừng cố lấy lại 13 vì optimistic phép cộng là **ước tính**.

### 20.4. Failure rollback chỉ những field đã đổi

```ts
it('lỗi xác định rollback favorite, giữ field khác', () => {
  const optimistic = reducer(
    seeded(),
    favoriteToggleRequested({
      id: 'P01', operationId: 'op1'
    })
  );

  // Giả lập một field khác được cập nhật bất biến trong Store,
  // vẫn cùng version canonical theo giới hạn ví dụ.
  const renamed = productsAdapter.updateOne(
    { id: 'P01', changes: { name: 'Bàn phím cơ' } },
    optimistic
  );

  const failed = reducer(
    renamed,
    favoriteSaveFailed({
      id: 'P01',
      operationId: 'op1',
      reason: 'validation',
      message: 'Không thể lưu.'
    })
  );

  expect(failed.entities['P01']?.isFavorite).toBeFalse();
  expect(failed.entities['P01']?.favoriteCount).toBe(12);
  expect(failed.entities['P01']?.name).toBe('Bàn phím cơ');
  expect(failed.pendingById['P01']).toBeUndefined();
});
```

Trường hợp `not-found` ở đây minh họa lỗi không được phân loại là unknown trong reducer demo; tùy API, 404 có thể vẫn yêu cầu reconcile để biết entity đã bị xóa, vì vậy production cần policy riêng.

### 20.5. Lỗi đến muộn không rollback operation mới

```ts
it('late failure của op1 không chạm op2', () => {
  const started = reducer(
    seeded(),
    favoriteToggleRequested({
      id: 'P01', operationId: 'op1'
    })
  );

  const afterFail1 = reducer(
    started,
    favoriteSaveFailed({
      id: 'P01', operationId: 'op1',
      reason: 'validation', message: 'Thất bại'
    })
  );

  const started2 = reducer(
    afterFail1,
    favoriteToggleRequested({
      id: 'P01', operationId: 'op2'
    })
  );

  const late = reducer(
    started2,
    favoriteSaveFailed({
      id: 'P01', operationId: 'op1',
      reason: 'server', message: 'Lỗi muộn'
    })
  );

  expect(late).toBe(started2);
  expect(late.pendingById['P01']?.operationId).toBe('op2');
  expect(late.entities['P01']?.isFavorite).toBeTrue();
});
```

**Lưu ý:** với `conflict`, `not-found`, `network`, `server` hoặc `invalid-response`, reducer đánh dấu `needsReconcile` và chặn thao tác mới tới khi đối soát. Test dùng `reason:'validation'` để mô phỏng API đã xác nhận **không commit**, nhằm kiểm riêng cơ chế correlation. Nếu 400/422 từ một backend không cam kết chưa commit, cũng phải coi đó là kết quả bất định thay vì mặc định an toàn.

### 20.6. Version đổi giữa chừng thì không rollback snapshot cũ

```ts
it('version khác base -> giữ state và đánh dấu reconcile', () => {
  const started = reducer(
    seeded(),
    favoriteToggleRequested({
      id: 'P01', operationId: 'op1'
    })
  );

  const changed = productsAdapter.updateOne(
    {
      id: 'P01',
      changes: {
        version: 8,
        isFavorite: true,
        favoriteCount: 17
      }
    },
    started
  );

  const failed = reducer(
    changed,
    favoriteSaveFailed({
      id: 'P01', operationId: 'op1',
      reason: 'conflict', message: 'Dữ liệu đã đổi'
    })
  );

  expect(failed.entities['P01']?.version).toBe(8);
  expect(failed.entities['P01']?.favoriteCount).toBe(17);
  expect(failed.needsReconcileById['P01']).toBeTrue();
});
```

Với version 8 mới có thẩm quyền, khôi phục count 12 từ version 7 sẽ sai.

## 21. Kiểm thử reconcile: chỉ GET hiện hành được commit

### 21.1. Reconcile thành công và bỏ phiên bản cũ

```ts
it('reconcile áp canonical mới, xóa cảnh báo', () => {
  const started = reducer(
    seeded(),
    favoriteToggleRequested({
      id: 'P01', operationId: 'op1'
    })
  );

  const failed = reducer(
    started,
    favoriteSaveFailed({
      id: 'P01', operationId: 'op1',
      reason: 'conflict',
      message: 'Xung đột version'
    })
  );

  const reconciling = reducer(
    failed,
    productReconcileRequested({
      id: 'P01', reconciliationId: 'rec1'
    })
  );

  const canonical: Product = {
    ...p01,
    isFavorite: true,
    favoriteCount: 20,
    version: 9
  };

  const done = reducer(
    reconciling,
    productReconcileSucceeded({
      id: 'P01', reconciliationId: 'rec1',
      product: canonical
    })
  );

  expect(done.entities['P01']).toEqual(canonical);
  expect(done.needsReconcileById['P01']).toBeUndefined();
  expect(done.reconcilingById['P01']).toBeUndefined();
  expect(done.errorsById['P01']).toBeUndefined();
});
```

### 21.2. Response rec1 tới sau rec2 phải bị bỏ

```ts
it('GET reconcile cũ không ghi đè request mới', () => {
  const first = reducer(
    seeded(),
    productReconcileRequested({
      id: 'P01', reconciliationId: 'rec1'
    })
  );

  const second = reducer(
    first,
    productReconcileRequested({
      id: 'P01', reconciliationId: 'rec2'
    })
  );

  const late = reducer(
    second,
    productReconcileSucceeded({
      id: 'P01', reconciliationId: 'rec1',
      product: {
        ...p01, isFavorite: true,
        favoriteCount: 99, version: 8
      }
    })
  );

  expect(late).toBe(second);
  expect(late.entities['P01']?.favoriteCount).toBe(12);
  expect(late.reconcilingById['P01']).toBe('rec2');
});
```

### 21.3. Logout khiến result tới muộn vô hiệu

```ts
it('sau sessionEnded mọi success cũ bị bỏ qua', () => {
  const started = reducer(
    seeded(),
    favoriteToggleRequested({
      id: 'P01', operationId: 'op1'
    })
  );

  const loggedOut = reducer(started, productsSessionEnded());

  const late = reducer(
    loggedOut,
    favoriteSaveSucceeded({
      id: 'P01',
      operationId: 'op1',
      product: { ...p01, version: 8, isFavorite: true }
    })
  );

  expect(late).toBe(loggedOut);
  expect(late.ids).toEqual([]);
  expect(late.pendingById['P01']).toBeUndefined();
});
```

Nếu hệ thống còn giữ Effects root qua session, reducer guard ngăn result cũ ghi state. Test thêm **định danh phiên/tenant** nếu operation IDs có thể trùng hoặc cache đang chia sẻ giữa nhiều chủ thể.

## 22. HTTP integration test: từ intent tới canonical state

Reducer unit tests không phát hiện sai HTTP URL/method, sai headers, thiếu Effect provider hoặc Effect gọi API cho action đã bị reducer từ chối. Dùng TestBed với NgRx Store thật và HTTP testing backend giả.

### 22.1. Cấu hình tích hợp

```ts
// favorites.effects.spec.ts
import { TestBed } from '@angular/core/testing';
import { provideHttpClient } from '@angular/common/http';
import {
  HttpTestingController, provideHttpClientTesting
} from '@angular/common/http/testing';
import { Store, provideStore, provideState } from '@ngrx/store';
import { provideEffects } from '@ngrx/effects';
import { productsFeature } from './products.reducer';
import { FavoritesEffects } from './favorites.effects';
import {
  productsBootstrapped, favoriteToggleRequested,
  productReconcileRequested
} from './products.actions';
import { Product } from './products.model';

const p01: Product = {
  id: 'P01', name: 'Bàn phím',
  isFavorite: false, favoriteCount: 12, version: 7
};

const p02: Product = {
  id: 'P02', name: 'Chuột',
  isFavorite: false, favoriteCount: 3, version: 2
};

describe('Favorites optimistic integration', () => {
  beforeEach(() => {
    TestBed.configureTestingModule({
      providers: [
        provideStore(),
        provideState(productsFeature),
        provideEffects(FavoritesEffects),
        provideHttpClient(),
        provideHttpClientTesting()
      ]
    });

    TestBed.inject(Store).dispatch(
      productsBootstrapped({ products: [p01, p02] })
    );
  });

  afterEach(() => {
    TestBed.inject(HttpTestingController).verify({
      ignoreCancelled: true
    });
  });

  // Các test dưới nằm trong describe này.
});
```

`provideHttpClientTesting()` đứng **sau** `provideHttpClient()`. Không có request thật ra ngoài; NgRx Effects được đăng ký để hành vi action→Effect→HTTP→reducer được kiểm.

### 22.2. Khi click, UI optimistic trước khi HTTP flush

```ts
it('optimistic trước response rồi commit canonical', () => {
  const store = TestBed.inject(Store);
  const http = TestBed.inject(HttpTestingController);

  store.dispatch(favoriteToggleRequested({
    id: 'P01', operationId: 'op1'
  }));

  const optimistic = store.selectSignal(
    productsFeature.selectEntities
  )()['P01'];

  expect(optimistic?.isFavorite).toBeTrue();
  expect(optimistic?.favoriteCount).toBe(13);

  const req = http.expectOne(
    '/api/products/P01/favorite'
  );
  expect(req.request.method).toBe('PUT');
  expect(req.request.body).toEqual({
    isFavorite: true,
    expectedVersion: 7
  });
  expect(req.request.headers.get('Idempotency-Key'))
    .toBe('op1');

  req.flush({
    ...p01,
    isFavorite: true,
    favoriteCount: 15,
    version: 8
  });

  const canonical = store.selectSignal(
    productsFeature.selectEntities
  )()['P01'];

  expect(canonical?.favoriteCount).toBe(15);
  expect(canonical?.version).toBe(8);
  expect(store.selectSignal(
    productsFeature.selectPendingById
  )()['P01']).toBeUndefined();
});
```

### 22.3. Duplicate click không phát PUT thứ hai

```ts
it('cùng ID chỉ chấp nhận một pending operation', () => {
  const store = TestBed.inject(Store);
  const http = TestBed.inject(HttpTestingController);

  store.dispatch(favoriteToggleRequested({
    id: 'P01', operationId: 'op1'
  }));
  const req1 = http.expectOne(
    '/api/products/P01/favorite'
  );

  store.dispatch(favoriteToggleRequested({
    id: 'P01', operationId: 'op2'
  }));

  http.expectNone(
    request =>
      request.url === '/api/products/P01/favorite' &&
      request.headers.get('Idempotency-Key') === 'op2'
  );

  expect(store.selectSignal(
    productsFeature.selectPendingById
  )()['P01']?.operationId).toBe('op1');

  req1.flush({
    ...p01, isFavorite: true,
    favoriteCount: 13, version: 8
  });
});
```

Điểm kiểm đáng giá nhất: **reducer từ chối op2 chưa đủ**. Effect cũng phải không gọi HTTP cho op2. Test này bắt đúng lỗi wiring ở phần 9.

### 22.4. Conflict rollback rồi reconcile canonical

```ts
it('HTTP 409 rollback local và GET reconcile', () => {
  const store = TestBed.inject(Store);
  const http = TestBed.inject(HttpTestingController);

  store.dispatch(favoriteToggleRequested({
    id: 'P01', operationId: 'op1'
  }));

  http.expectOne('/api/products/P01/favorite').flush(
    { code: 'VERSION_CONFLICT' },
    { status: 409, statusText: 'Conflict' }
  );

  const afterFailure = store.selectSignal(
    productsFeature.selectProductsState
  )();

  expect(afterFailure.entities['P01']?.isFavorite).toBeFalse();
  expect(afterFailure.needsReconcileById['P01']).toBeTrue();
  expect(afterFailure.pendingById['P01']).toBeUndefined();

  store.dispatch(productReconcileRequested({
    id: 'P01', reconciliationId: 'rec1'
  }));

  const req = http.expectOne('/api/products/P01');
  expect(req.request.method).toBe('GET');
  req.flush({
    ...p01,
    isFavorite: true,
    favoriteCount: 18,
    version: 9
  });

  const state = store.selectSignal(
    productsFeature.selectProductsState
  )();

  expect(state.entities['P01']?.favoriteCount).toBe(18);
  expect(state.needsReconcileById['P01']).toBeUndefined();
});
```

**Không cần tự bịa server state**: test cho phép response GET canonical khác hẳn optimistic dự đoán.

### 22.5. Hai ID khác nhau không được hủy nhau

```ts
it('P01 và P02 có thể lưu đồng thời', () => {
  const store = TestBed.inject(Store);
  const http = TestBed.inject(HttpTestingController);

  store.dispatch(favoriteToggleRequested({
    id: 'P01', operationId: 'op1'
  }));
  const a = http.expectOne('/api/products/P01/favorite');

  store.dispatch(favoriteToggleRequested({
    id: 'P02', operationId: 'op2'
  }));
  const b = http.expectOne('/api/products/P02/favorite');

  expect(a.cancelled).toBeFalse();
  expect(b.cancelled).toBeFalse();

  b.flush({
    ...p02, isFavorite: true,
    favoriteCount: 4, version: 3
  });
  a.flush({
    ...p01, isFavorite: true,
    favoriteCount: 13, version: 8
  });

  const entities = store.selectSignal(
    productsFeature.selectEntities
  )();

  expect(entities['P01']?.isFavorite).toBeTrue();
  expect(entities['P02']?.isFavorite).toBeTrue();
});
```

Test này phân biệt `mergeMap` cho các ID độc lập với `switchMap` toàn cục, vốn có thể hủy A khi B bắt đầu.

### 22.6. Những điều test HTTP giả không chứng minh

- Backend thật có hỗ trợ idempotency hay không.
- API có thực thi optimistic concurrency/version check hay không.
- Khi client hủy, transaction server đã rollback hay chưa.
- GET từ server sau PUT có bảo đảm read-your-writes consistency hay không.
- Authorization và tenant isolation thực sự đúng.

Những điều này cần **integration/contract tests với backend thật** hoặc environment kiểm được các điều kiện đó.

## 23. Các lỗi thường gặp và cách chẩn đoán

| Mẫu sai | Rủi ro | Cách xử lý |
|---|---|---|
| UI đổi ngay nhưng không lưu operation metadata | Không biết hoàn tác tác vụ nào | Pending theo `operationId`/entity |
| Rollback full entity snapshot | Ghi đè field mới từ nguồn khác | Inverse patch cho field đã sửa + version guard |
| Rollback response lỗi thời | Hủy thao tác mới hợp lệ | Chỉ nhận failure nếu ID operation đang pending khớp |
| Xem mọi lỗi mạng là server chưa commit | Retry tạo duplicate; dữ liệu lệch | Đánh dấu unknown, reconcile/idempotent retry |
| Cứ retry PUT bằng ID mới | Backend có thể thực hiện hai lần | Giữ idempotency key của cùng operation |
| Chỉ gửi `Idempotency-Key` mà backend bỏ qua | Cảm giác an toàn giả | Test backend contract |
| Dùng `POST /toggle` không idempotent | Retry đảo trạng thái lần nữa | Gửi desired state, version/idempotency |
| `switchMap` toàn cục cho nhiều sản phẩm | P02 hủy subscription P01 | `mergeMap`/grouped policy |
| `mergeMap` cho nhiều op cùng một ID mà thiếu gate | Response đảo thứ tự | Single-flight, queue hoặc rebase |
| Reducer bỏ action trùng nhưng Effect vẫn PUT | Server nhận command không được UI thể hiện | Effect xác minh pending đã được reducer chấp nhận |
| Success không mang canonical data | Client giữ count/version tự đoán | Server trả full record hoặc GET reconcile |
| Upsert response partial như full entity | Entity thiếu field, dữ liệu hỏng | Validate DTO và chọn update/set đúng |
| GET list cũ `setAll` sau save | Xóa kết quả mutation mới | Generation/version guard, cache per query |
| Chỉ guard requestId list mà không guard pending mutation | GET mới trong pending vẫn đè optimistic fields | Invalidate hoặc merge version-aware |
| 409 rollback rồi cho user thao tác ngay | UI còn snapshot stale | Đánh dấu cần reconcile trước lệnh tiếp |
| GET reconcile cũ ghi đè GET mới | Stale canonical view | `reconciliationId` và version guard |
| 404 từ API không đồng nghĩa mất entity nhưng vẫn remove | Xóa dữ liệu sai/che permission | Kiểm contract 404 của backend |
| Optimistic delete thất bại rồi `addOne` mù | Hồi sinh bản ghi đã xóa | Tombstone/version/restore guarded |
| Optimistic create không migrate temporary ID | Route/selection trỏ ID không tồn tại | Transition temp→canonical có cập nhật references |
| Dữ liệu tenant A xuất hiện khi B login | Pending/cache không reset hoặc ID trùng | Session/tenant guard + backend auth |
| Mutation raw object trong component | Selectors stale/immutable violation | Dispatch action, reducer/entity adapter |
| `catchError` ngoài outer Effect | Effect ngừng nghe lệnh mới | Catch inner HTTP |
| Error được biểu diễn thành data empty | UI nghĩ không có dữ liệu | Error state riêng |
| Không hiển thị pending | User tưởng đã lưu server | Badge/text/disabled/progress phù hợp |
| Test chỉ đường success | Bỏ sót failure/stale/concurrency | State machine/race tests |
| Test `cancelled=true` và kết luận server rollback | Sai tầng xác nhận | Backend contract/status lookup |

### 23.1. Debug một lỗi “đã thích rồi nhưng bỗng mất”

```text
Icon yêu thích biến mất sau khi đã hiện?
                     |
User action có operationId riêng?
                     |
Reducer pending có đúng ID và trước/sau?
                     |
Effect PUT có thực sự chạy một lần?
                     |
Server trả canonical nào/version bao nhiêu?
                     |
Có GET list cũ chạy setAll sau success?
                     |
Có rollback của operation khác đến muộn?
                     |
Có WebSocket/cache event thiếu version guard?
                     |
Store bị reset do route/session/tenant?
                     |
Selector/Signal hiển thị state nào?
```

Đừng chỉ thêm `detectChanges()` hay ép UI tô biểu tượng true trong component. Xác định **transition nào** thực sự ghi lại entity rồi sửa ranh giới nhất quán tại reducer/data owner.

## 24. Bài tập thực hành

### Bài A — Thiết kế optimistic toggle và rollback có guard

Một sản phẩm ban đầu:

```ts
{
  id: 'P01', name: 'Bàn phím',
  isFavorite: false, favoriteCount: 5, version: 3
}
```

User click favorite với `op1`. HTTP PUT trả 409 do server đã lên version 4.

Hãy nêu state ngay sau click, sau action failure và hành động tiếp theo. Có nên gửi lại `POST /toggle` ngay với operationId mới không?

<details>
<summary>Đáp án bài A</summary>

Sau click, UI dự đoán `isFavorite=true`, `favoriteCount=6` nhưng **version vẫn là 3**, đồng thời có `pendingById['P01']={operationId:'op1',before,...}`.

Khi nhận HTTP 409 của đúng op1, reducer có thể **rollback hai field** về false/5 nếu local version vẫn là 3; xóa pending, báo conflict và đặt `needsReconcileById['P01']=true`. Nếu một event canonical đã đưa version lên 4 trước đó, **không rollback về snapshot version 3**, mà chuyển sang reconcile.

Tiếp theo GET bản canonical với `reconciliationId` mới hoặc xử lý workflow conflict theo UX. Không gửi lại `POST /toggle` mù quáng: endpoint đảo trạng thái có thể gây thao tác ngược và không bảo đảm idempotency. Nếu cho user retry, dùng API `set desired` với version mới và idempotency contract.

</details>

### Bài B — Chọn RxJS operator và giới hạn số pending

Hai sản phẩm P01 và P02 được yêu thích gần như cùng lúc. Sau đó user click P01 lần thứ hai khi PUT đầu chưa xong.

1. Với policy một pending mỗi ID, có nên dùng `switchMap` toàn cục không?
2. Reducer cần guard gì?
3. Effect cần guard gì dù reducer đã guard?
4. Viết một test bắt lỗi duplicate PUT.

<details>
<summary>Đáp án bài B</summary>

1. **Không.** `switchMap` toàn cục sẽ unsubscribe PUT P01 khi action P02 đến, dù hai sản phẩm độc lập. Có thể dùng `mergeMap` giữa các ID và single-flight trong reducer.
2. Reducer trả state cũ nếu `pendingById[id]` tồn tại hoặc entity đang reconcile; chỉ một operation được ghi vào Store cho ID đó.
3. Effects vẫn nhìn thấy action trùng. Nó phải kiểm `pendingById[id]?.operationId === action.operationId` **sau khi reducer xử lý**, rồi mới gọi HTTP. Nếu không, op2 có thể gửi PUT dù reducer không áp optimistic state.
4. Test:

```ts
store.dispatch(favoriteToggleRequested({
  id: 'P01', operationId: 'op1'
}));
const first = http.expectOne('/api/products/P01/favorite');

store.dispatch(favoriteToggleRequested({
  id: 'P01', operationId: 'op2'
}));
http.expectNone(req =>
  req.url === '/api/products/P01/favorite' &&
  req.headers.get('Idempotency-Key') === 'op2'
);

first.flush({
  id: 'P01', name: 'Bàn phím',
  isFavorite: true, favoriteCount: 6, version: 4
});
```

Test chạy trong TestBed đã đăng ký Store + feature reducer + FavoritesEffects + HttpTestingController như phần 22.

</details>

### Bài C — Reconcile sau timeout không biết server commit

Client P01/version 7 gửi `PUT isFavorite=true` với `Idempotency-Key: op1`. Kết nối bị ngắt trước khi nhận response. Sau đó GET P01 có thể trả một trong ba dữ liệu:

- A: `false/version=7`.
- B: `true/version=8`.
- C: `false/version=9` do writer khác đã chỉnh.

Hãy giải thích UI nên hiểu ba phản hồi ra sao; có được kết luận timeout nghĩa server không commit không? Khi nào retry PUT là an toàn?

<details>
<summary>Đáp án bài C</summary>

Timeout **không** chứng minh server chưa commit.

- A: GET hiện tại cho thấy chưa có thay đổi được ghi theo snapshot quan sát. Nếu API có read-after-write consistency, có thể coi outcome vẫn false; nếu replica eventual consistency, cần tiếp tục đợi/tra cứu theo version hoặc operation status.
- B: Server canonical xác nhận favorite=true, version 8; client nhận và clear pending/needsReconcile.
- C: Version 9 cao hơn base 7, có writer khác hoặc một chuỗi update đã diễn ra. Client phải nhận canonical version 9; không ép `true` vì dự đoán ban đầu.

Retry PUT cùng desired/expectedVersion và **cùng idempotency key** chỉ an toàn theo contract backend đã triển khai idempotency. Nếu server không hỗ trợ, cần tra cứu status operation hoặc reconcile thay vì tự gửi lại vô hạn.

</details>

### Bài D — Phát hiện GET cũ và optimistic delete hồi sinh dữ liệu

Timeline:

```text
t0 GET /products snapshot S1 bắt đầu
t1 User optimistic delete P02 (op1), P02 biến mất khỏi UI
t2 DELETE P02 đã được server commit
t3 GET S1 trả về, vẫn chứa P02
t4 Một response "DELETE failed" cũ của op0 tới
```

1. Vì sao `setAll(S1)` ở t3 sai?
2. Vì sao rollback bằng `addOne(snapshot P02)` ở t4 sai?
3. Thiết kế ít nhất ba guard/metadata để giữ nhất quán.
4. Nêu các test cần có.

<details>
<summary>Đáp án bài D</summary>

1. S1 được tạo **trước DELETE**, nên không còn là snapshot có thẩm quyền ở t3. `setAll(S1)` sẽ đưa P02 trở lại. Cần list request generation/version guard hoặc merge theo version/tombstone để bỏ data stale.
2. op0 **khác** operation hiện hành op1 và không còn quyền sửa P02. Rollback mù quáng sẽ hồi sinh P02 dù DELETE op1 đã commit. Phải kiểm operationId, context và version, không restore khi không khớp.
3. Cần ít nhất: `operationId` của delete, snapshot/tombstone theo P02, `listRequestId/listGeneration` và/hoặc server version; với nhiều tenant cần session/tenant key. Nếu dùng temporary hidden entity thay vì remove ngay, clear tombstone chỉ khi operation có quyền.
4. Test: optimistic remove khỏi view; HTTP success commit delete; GET list S1 cũ không hồi sinh P02; failure op0 bị bỏ; failure op1 ở tình huống rollback hợp lệ sẽ restore đúng state và thứ tự; logout reset và phản hồi muộn bị bỏ; 409/unknown đi vào reconcile thay vì báo chắc chắn.

</details>

## 25. Checklist thiết kế optimistic update và reconcile

**State và operation identity**

- [ ] Biết rõ entity nào là server canonical và field nào chỉ là UI draft?
- [ ] Mỗi mutation có `operationId` đủ duy nhất theo scope?
- [ ] Pending operation lưu `before`/inverse patch và desired value?
- [ ] Có phân biệt `operationId` với `serverVersion/ETag`?
- [ ] Có single-flight/queue/rebase policy khi cùng entity bị thao tác liên tiếp?
- [ ] Có tính tenant/session và quyền truy cập trong key/guard?
- [ ] Có dấu hiệu “đang xác nhận” hoặc “đang đối soát” cho user?

**Optimistic apply và rollback**

- [ ] Reducer áp optimistic state bất biến, không mutate object/array cũ?
- [ ] Action bị reducer từ chối có bị Effect bỏ qua trước HTTP?
- [ ] Failure chỉ rollback khi **operationId** còn khớp?
- [ ] Khi field canonical/version đã đổi, có tránh restore snapshot cũ?
- [ ] Rollback chỉ sửa đúng field của operation, không thay nguyên entity vô cớ?
- [ ] Entity đã bị xóa/đổi tenant có bị hồi sinh bởi rollback không?
- [ ] Failure không được che thành success hoặc dữ liệu rỗng giả?

**Commit và reconciliation**

- [ ] Success trả canonical record hoặc dữ liệu đủ để reconcile?
- [ ] Có validate response ID và version trước commit?
- [ ] Conflict 409/412 có đường refetch hoặc xử lý merge policy?
- [ ] Timeout/network unknown có bị hiểu sai thành “server chưa lưu” không?
- [ ] GET reconcile có `reconciliationId` để bỏ response cũ?
- [ ] GET từ replica có thể stale không? Có read-your-writes/retry policy?
- [ ] 404 có ý nghĩa rõ theo backend contract trước khi remove entity?
- [ ] GET list cũ có thể `setAll` đè mutation đã thành công không?
- [ ] Có invalidate/cancel/rebase list snapshot khi operation bắt đầu và settle?

**HTTP/Effect/backend**

- [ ] Chọn `mergeMap` cho các ID độc lập hoặc concurrency khác theo nghiệp vụ?
- [ ] Không dùng `switchMap` toàn cục gây unsubscribe mutation của ID khác?
- [ ] `catchError` ở inner HTTP để Effect tiếp tục nhận action?
- [ ] HTTP gateway không nested subscribe và có API contract rõ?
- [ ] Server có kiểm expectedVersion/`If-Match` nếu dùng optimistic concurrency?
- [ ] Idempotency key được backend triển khai thật và tái sử dụng khi retry cùng operation?
- [ ] Không nhầm HTTP abort phía client với rollback transaction server?
- [ ] Backend vẫn kiểm authorization/tenant/quota/transaction?

**Lifecycle và quan sát**

- [ ] Khi logout/đổi tenant, pending/caches được reset/invalidate?
- [ ] Responses cũ có bị reducer từ chối sau session reset?
- [ ] Action bootstrap/refetch cũ có mang session/tenant generation để tránh nạp dữ liệu phiên trước sau reset?
- [ ] Route injector/Effect lifecycle được hiểu rõ, không phụ thuộc navigation tình cờ?
- [ ] Không giữ raw HTTP errors/PII trong actions hoặc logs?
- [ ] Có telemetry theo operationId đã redact, phân biệt requested/confirmed/unknown?
- [ ] UI có cơ chế retry/reconcile thủ công khi auto refresh thất bại?

**Kiểm thử**

- [ ] Unit test optimistic apply ngay khi intent tới?
- [ ] Test state trước không bị mutate?
- [ ] Test success canonical có count/version khác optimistic projection?
- [ ] Test failure rollback đúng field và giữ metadata khác?
- [ ] Test duplicate click không tạo HTTP thứ hai?
- [ ] Test action cũ không rollback operation mới?
- [ ] Test version thay đổi thì không restore snapshot cũ?
- [ ] Test 409/network → needsReconcile → GET canonical?
- [ ] Test GET reconcile cũ không ghi đè GET mới?
- [ ] Test P01/P02 concurrent nhưng không hủy nhau?
- [ ] Test late success sau logout/tenant switch không được commit?
- [ ] Test stale list GET và optimistic delete không hồi sinh entity?
- [ ] Có backend contract test cho idempotency, version và quyền truy cập?

**Ghi nhớ:** optimistic update là **một giao thức nhất quán nhỏ**, không phải “set UI trước, sửa sau”. Phải theo dõi operation đang chờ, commit **snapshot server có thẩm quyền**, rollback **có điều kiện** và reconcile khi không thể khẳng định kết quả. NgRx Reducer bảo vệ invariant ở nơi ghi state; NgRx Effect và RxJS điều phối I/O và concurrency; Angular Signals/Selectors chỉ chiếu read model tới UI. **Request ID giải quyết phản hồi thuộc lượt nào; server version giải quyết dữ liệu nào mới hơn; idempotency giải quyết retry có làm lặp tác vụ hay không.** Không một cơ chế nào thay thế hoàn toàn hai cơ chế còn lại.

---

### Tài liệu tham khảo

- [NgRx — Store](https://ngrx.io/guide/store): Actions, reducers, selectors và state transitions.
- [NgRx — Effects](https://ngrx.io/guide/effects): workflow side effects, `ofType`, RxJS và xử lý errors.
- [NgRx — Entity Adapter](https://ngrx.io/guide/entity/adapter): `createEntityAdapter`, `updateOne`, `setOne` và collection updates.
- [NgRx Data — EntityChangeTracker](https://ngrx.io/guide/data/entity-change-tracker): change tracking và khả năng undo của optimistic saves trong **NgRx Data**; không tự có trong mọi reducer dùng `@ngrx/store`.
- [NgRx Data — Save entities](https://ngrx.io/guide/data/save-entities): phân biệt optimistic/pessimistic save trong `@ngrx/data`.
- [Angular — HttpClient](https://angular.dev/guide/http): HTTP Observables và cancel subscription ở client.
- [Angular — Testing HTTP](https://angular.dev/guide/http/testing): `HttpTestingController`, `provideHttpClientTesting`.
- [Angular — Signals](https://angular.dev/guide/signals): Signals và OnPush.
- [RxJS — Higher-order mapping](https://rxjs.dev/guide/operators): `mergeMap`, `switchMap`, `concatMap`, `catchError` và `takeUntil`.
