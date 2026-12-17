# Xử lý thực thể bị xóa nhưng vẫn được màn hình tham chiếu

> **Chương:** Entity state  
> **Module:** `ANGULAR_REACTIVE_PROGRAMMING` — Tổ chức trạng thái và luồng sự kiện trong Angular với Signals, RxJS và NgRx. Kết hợp dữ liệu đồng bộ và bất đồng bộ, kiểm soát đăng ký, hủy yêu cầu cũ và kiểm thử các chuyển đổi trạng thái.

Một trang Angular đang hiển thị chi tiết sản phẩm `P42`. Ngay lúc đó, người dùng khác xóa `P42` trên server; hoặc chính người dùng nhấn nút Xóa. NgRx EntityAdapter loại thực thể ra khỏi `entities`, nhưng route vẫn là `/products/P42`, component vẫn giữ `selectedProductId='P42'` hoặc một HTTP GET cũ trả về dữ liệu của P42.

Nếu UI mặc nhiên tin rằng “đã có ID thì chắc chắn có entity”, nó có thể lỗi runtime khi đọc `product.name`, hiển thị dữ liệu đã bị xóa, hoặc **đưa entity trở lại Store** vì response đến muộn. Đây là nhóm lỗi *dangling reference* (tham chiếu mồ côi) trong entity state.

Bài học này thiết kế một ranh giới rõ: **entity có còn tồn tại và được phép hiển thị không** là một sự thật riêng; **màn hình đang yêu cầu xem ID nào** là một ý định khác. Khi thực thể bị xóa, Store phải chuyển sang một view state xác định, làm sạch hoặc đánh dấu những tham chiếu không còn hợp lệ, và không để sự kiện cũ “hồi sinh” thực thể.

## Mục tiêu học tập

Sau khi học, bạn có thể:

1. Nhận diện dangling references trong entity map, selected ID, route params, form draft, danh sách con và các selector dẫn xuất.
2. Phân biệt **ID được yêu cầu từ URL** với **ID được phép trỏ tới entity đã tồn tại** trong Store.
3. Viết invariant về tính nhất quán giữa `ids`, `entities` và trạng thái màn hình, nhất là `ready ⇒ entity tồn tại`.
4. Sử dụng NgRx EntityAdapter `removeOne`, `upsertOne` và selectors mà không làm hỏng phần state phụ.
5. Thiết kế các trạng thái `loading / ready / missing / forbidden / error` và `deleting / unconfirmed / rejected` cho từng workflow.
6. Xử lý xóa **sau xác nhận server**, xóa **lạc quan (optimistic)**, rollback và tình huống kết quả ghi không xác định.
7. Chống GET cũ, event WebSocket đến muộn, revision lùi và việc entity đã xóa xuất hiện lại nhờ request correlation và tombstone.
8. Render Angular template an toàn với `@if` và `selectSignal`, tách navigation/HTTP khỏi reducer.
9. Giải quyết tham chiếu từ child entities, selection trong danh sách, cache và form đang chỉnh.
10. Kiểm thử bằng pure reducer, selector, Angular TestBed, HttpTestingController và RxJS TestScheduler; tự giải bài thực hành có đáp án.

## 1. Vì sao xóa entity không chỉ là `removeOne`?

Một Store đã chuẩn hóa (normalized) thường trông như:

~~~ts
interface Product {
  id: string;
  name: string;
  priceCents: number;
  revision: number;
}

interface NormalizedProducts {
  ids: readonly string[];
  entities: Readonly<Record<string, Product | undefined>>;
  selectedProductId: string | null;
}
~~~

Ví dụ:

~~~text
ids = ["P41", "P42"]
entities = {
  "P41": { id: "P41", name: "Sách Angular", ... },
  "P42": { id: "P42", name: "Sách RxJS", ... }
}
selectedProductId = "P42"
route = "/products/P42"
~~~

Nếu chỉ xóa P42 khỏi `ids/entities`:

~~~text
ids = ["P41"]
entities = { "P41": ... }
selectedProductId = "P42"  <-- dangling
route = "/products/P42"    <-- route vẫn hợp lệ về cú pháp
~~~

Giá trị ID là một chuỗi hợp lệ, nhưng **entity mà nó tham chiếu không còn**. Khi template truy cập `entities[selectedProductId]!.name`, dấu `!` chỉ tắt cảnh báo compiler chứ không tạo entity ở runtime.

### 1.1. Các nơi tham chiếu có thể còn sót

| Nơi lưu tham chiếu | Ví dụ | Hậu quả nếu không xử lý |
| --- | --- | --- |
| Selection trong feature Store | `selectedProductId='P42'` | Selector trả `undefined`, UI hiển thị sai |
| Route/URL | `/products/P42` | Refresh trang đi vào chi tiết không còn tồn tại |
| Child entity | `cartLine.productId='P42'` | Giá/cart không còn nguồn tham chiếu |
| Form editor | Draft đang sửa P42 | Người dùng tiếp tục submit entity đã xóa |
| Signal/BehaviorSubject local | `activeProductId` | Local state khác Store |
| HTTP GET đang chạy | GET P42 có response muộn | Có thể upsert lại P42 sau delete |
| Cache/selector | List view cũ còn P42 | UI không phản ánh trạng thái xác nhận |
| WebSocket event | `Product Updated P42` từ revision cũ | Entity có thể bị hồi sinh |

Không phải mọi tham chiếu đều phải bị xóa vĩnh viễn. Đường dẫn trong browser vẫn có thể giữ P42 để hiển thị **“Sản phẩm không tồn tại”**; dữ liệu giao dịch lịch sử có thể giữ ID và tên snapshot để kiểm toán. Điều cần tránh là tiếp tục **diễn giải ID như entity đang hoạt động** khi điều đó không còn đúng.

### 1.2. Ba tầng sự thật khác nhau

1. **Route intent:** người dùng yêu cầu mở P42. Một ID từ URL chưa chứng minh P42 tồn tại hay người dùng có quyền xem.
2. **Client entity cache:** NgRx có thể đang chứa P42 ở một phiên bản cụ thể. Cache không tự chứng minh server còn entity hiện tại.
3. **Server authoritative result:** API xác nhận xóa, không tìm thấy, bị từ chối hoặc không thể xác minh; mỗi kết quả có ý nghĩa khác nhau.

Thiết kế tốt giữ được sự khác biệt này thay vì dùng một boolean `exists` và tự suy từ điều kiện `!!entities[id]` trong mọi hoàn cảnh.

## 2. Invariant quan trọng nhất: màn hình ready phải có entity

Định nghĩa một phần state chi tiết:

~~~ts
type DetailsView =
  | { kind: 'idle' }
  | { kind: 'loading'; productId: string; requestId: string }
  | { kind: 'ready'; productId: string }
  | { kind: 'missing'; productId: string; reason: 'deleted' | 'not-found' }
  | { kind: 'forbidden'; productId: string }
  | { kind: 'error'; productId: string; message: string };
~~~

Ràng buộc chính:

~~~text
details.kind === "ready"
  ⇒ entities[details.productId] tồn tại

details.kind === "loading"
  ⇒ requestId không rỗng và productId không rỗng

details.kind === "missing" hoặc "forbidden"
  ⇒ template không đọc product như một object chắc chắn có
~~~

Khác với `selectedProductId` thuần, union trên phân biệt **đang yêu cầu xem ID** và **đã có entity để render**.

### 2.1. Invariant không đồng nghĩa URL phải mất ID

Khi P42 bị xóa trong lúc browser vẫn ở `/products/P42`, có hai policy hợp lý:

- **Giữ route:** chuyển `details` thành `{kind:'missing', productId:'P42', reason:'deleted'}`, hiển thị giải thích và nút quay lại.
- **Điều hướng:** khi nhận confirmed delete, gọi Router để về danh sách và có thể hiển thị toast. Navigation là side effect ở Effect/component, không phải code trong reducer.

Trong bài này, ví dụ chính chọn **giữ route và hiển thị missing**, để người học quan sát rõ trạng thái mồ côi được xử lý thế nào. Sản phẩm thực tế có thể chọn redirect theo UX.

### 2.2. Invariant của entity map

Với entity map chuẩn hóa:

- Mọi ID trong `ids` phải có entity tương ứng trong `entities`.
- Entity được ánh xạ tại key K phải có `entity.id === K`.
- Mọi `Product` phải có ID hợp lệ và revision phù hợp hợp đồng.
- Nếu details ở ready, `entities[details.productId]` phải tồn tại.
- Một xác nhận xóa phiên bản mới hơn không được bị đảo ngược bởi snapshot/event **cũ**.

NgRx EntityAdapter hỗ trợ duy trì `ids/entities` nhất quán khi dùng đúng phương thức cập nhật. Tuy nhiên nó **không tự biết** về route, selection, form draft, deletion operation hoặc tombstone; các invariant cross-field ấy thuộc reducer/feature.

### 2.3. State invariant khác transition invariant

Ngay cả khi P42 đã được xóa hợp lệ, một response GET trễ có thể `upsertOne(P42)` và vẫn tạo map trông **nhất quán về cấu trúc**. Nhưng đó là transition sai vì nó vi phạm sự thật mới hơn **P42 đã bị xóa**.

Do vậy cần:

| Loại | Ví dụ |
| --- | --- |
| State invariant | `ready ⇒ entities[id]` tồn tại |
| Transition invariant | Confirmed deletion phải làm ready→missing nếu đang xem ID đó |
| Correlation invariant | GET result chỉ cập nhật nếu `requestId` còn đúng request đang mở |
| Version invariant | Event revision cũ không được ghi đè event mới |
| Business invariant | Chỉ server ack có bằng chứng mới xác nhận xóa; HTTP timeout không chắc chắn xóa thất bại |

### 2.4. Xác nhận xóa, không tìm thấy và không có quyền là các sự kiện khác nhau

HTTP 404 cho `GET /products/P42` có thể được API định nghĩa là *không tồn tại*, nhưng trong một số hệ thống backend cố ý trả 404 thay vì 403 để che thông tin quyền truy cập. HTTP 403 thể hiện không có quyền, không phải chắc chắn entity đã bị xóa. Một PUT/DELETE timeout sau khi gửi có thể đã commit ở server.

Đừng tự động gộp mọi trường hợp thành `productDeleted`. Nếu API không cung cấp hợp đồng rõ, UI có thể hiện “Không thể truy cập hoặc không tìm thấy” và yêu cầu xác minh trạng thái.

## 3. Chọn cách giữ ID: route requested ID và selected entity

Hai cách thường gặp:

### 3.1. Phương án A — `selectedId` chỉ hợp lệ khi entity tồn tại

~~~ts
interface SelectionState {
  selectedId: string | null;
}

function selectProduct(
  state: SelectionState & NormalizedProducts,
  id: string
): SelectionState {
  if (!state.entities[id]) {
    return { selectedId: null };
  }
  return { selectedId: id };
}
~~~

Nếu chọn cách này, khi xóa entity đang được chọn phải đặt `selectedId=null` **trong cùng transition**. Tuyệt đối không xóa trong reducer A rồi đợi component B dispatch `clearSelection` ở tick khác.

### 3.2. Phương án B — View state giữ requested ID ngay cả khi thiếu entity

~~~ts
type DetailsView =
  | { kind: 'idle' }
  | { kind: 'loading'; productId: string; requestId: string }
  | { kind: 'ready'; productId: string }
  | { kind: 'missing'; productId: string; reason: 'deleted' | 'not-found' }
  | { kind: 'forbidden'; productId: string }
  | { kind: 'error'; productId: string; message: string };
~~~

Ở phương án B, `productId` trong `missing` là **ID mà người dùng muốn xem**, không phải một selected reference đã được giải quyết thành entity. Đó là dữ liệu hữu ích để render thông báo `“Sản phẩm P42 không còn tồn tại”` hoặc cho phép quay về list.

Trong ví dụ hoàn chỉnh, ta dùng **phương án B**. Điều này tránh invariant sai “mọi ID trong state phải tồn tại trong map”. Invariant đúng là **nếu ở `ready` thì entity phải tồn tại**.

### 3.3. Không dùng non-null assertion để che trạng thái không chắc chắn

~~~ts
// Anti-pattern: dấu ! chỉ tắt kiểm tra tĩnh.
const name = state.entities[state.details.productId]!.name;
~~~

Đúng hơn, kiểm tra state trước:

~~~ts
function getReadyProduct(
  state: ProductsState
): Product | null {
  if (state.details.kind !== 'ready') return null;
  return state.entities[state.details.productId] ?? null;
}
~~~

Nếu `ready` mà entity không còn, đó là bug invariant cần phát hiện qua test/diagnostics; template vẫn nên **degrade gracefully** thay vì crash.

## 4. NgRx EntityAdapter: chuẩn hóa entity, không thay thế workflow state

### 4.1. Entity và feature state

~~~ts
// products.models.ts
import { EntityState, createEntityAdapter } from '@ngrx/entity';

export interface Product {
  id: string;
  name: string;
  priceCents: number;
  revision: number;
}

export type DetailsView =
  | { kind: 'idle' }
  | { kind: 'loading'; productId: string; requestId: string }
  | { kind: 'ready'; productId: string }
  | { kind: 'missing'; productId: string; reason: 'deleted' | 'not-found' }
  | { kind: 'forbidden'; productId: string }
  | { kind: 'error'; productId: string; message: string };

export type DeletionState =
  | { kind: 'idle' }
  | { kind: 'deleting'; productId: string; operationId: string }
  | { kind: 'unconfirmed'; productId: string; operationId: string }
  | {
      kind: 'rejected';
      productId: string;
      operationId: string;
      message: string;
    };

export interface ProductsState extends EntityState<Product> {
  details: DetailsView;
  deletion: DeletionState;
  // Tombstone: server revision của lần xóa đã xác nhận.
  // Không phải boolean editable trong từng component.
  tombstones: Readonly<Record<string, number>>;
}

export const productsAdapter = createEntityAdapter<Product>({
  selectId: product => product.id
});

export const initialProductsState: ProductsState =
  productsAdapter.getInitialState({
    details: { kind: 'idle' },
    deletion: { kind: 'idle' },
    tombstones: {}
  });
~~~

`getInitialState(extraState)` tạo cả `ids`/`entities` và các field phụ của feature. `removeOne` hoặc `upsertOne` trả state bất biến, giữ những extra fields nếu được dùng đúng. Nhưng reducer vẫn phải cập nhật `details` khi entity bị xóa.

**Giới hạn có chủ đích:** ví dụ sử dụng **một màn hình chi tiết và một deletion operation tại một thời điểm**. Nếu trang quản trị xóa nhiều sản phẩm song song, cần deletion state theo `productId/operationId` thay vì một field `deletion` chung.

### 4.2. Dùng `getSelectors` để đọc normalized data

~~~ts
import { createFeatureSelector, createSelector } from '@ngrx/store';

export const selectProductsState =
  createFeatureSelector<ProductsState>('products');

const entitySelectors = productsAdapter.getSelectors(
  selectProductsState
);

export const selectAllProducts = entitySelectors.selectAll;
export const selectProductEntities = entitySelectors.selectEntities;
export const selectProductIds = entitySelectors.selectIds;
export const selectTotalProducts = entitySelectors.selectTotal;

export const selectDetailsView = createSelector(
  selectProductsState,
  state => state.details
);
~~~

`selectAll` lấy mảng products, `selectEntities` lấy dictionary, `selectTotal` đếm entities theo adapter. Không cần action `Set Products Count` khi thêm/xóa entity.

### 4.3. EntityAdapter không “tự sửa selected ID”

~~~ts
// Chỉ thao tác này chưa đủ nếu view đang ready với productId P42.
const next = productsAdapter.removeOne('P42', state);
~~~

`next.entities['P42']` trở thành undefined, nhưng `next.details` vẫn có thể là `{kind:'ready',productId:'P42'}`. Reducer phải **thay cả map lẫn view state trong cùng transition**.

## 5. Phân biệt yêu cầu xóa, xác nhận xóa và kết quả chưa rõ

Giả định hệ thống quản trị có hợp đồng backend:

- `GET /api/products/:id` trả Product mang `revision` nguyên không âm.
- `DELETE /api/products/:id` chỉ báo thành công sau khi xóa được commit và trả JSON `{revision: number}`; revision xóa lớn hơn revision entity đã được ghi nhận.
- Mỗi lần cập nhật hoặc xóa **cùng ID** có revision tăng nghiêm ngặt; ID không được tái sử dụng âm thầm sau xóa.
- Server push sự kiện xóa mang `productId` và `revision` đáng tin cậy. Nếu có restore cùng ID, backend phải cung cấp event restore có version/generation rõ.
- Một mã lỗi cụ thể, ví dụ 409, được API định nghĩa là **từ chối trước commit**. Lỗi mạng/timeout không chứng minh server chưa xóa.
- Một màn hình ở ví dụ chỉ có **một deletion operation pending**, không cố xử lý nhiều xóa đồng thời.

Các giả định này **không phải hành vi mặc định của mọi API**. Nếu ứng dụng trả 204 không có revision, hoặc có soft delete, restore và version khác, cần thay thuật toán đối soát/tombstone tương ứng.

### 5.1. Hai workflow độc lập

~~~mermaid
flowchart TD
  A["Route mở P42"] --> B["Details loading(requestId)"]
  B --> C{"GET result"}
  C -->|"200 hợp lệ"| D["Entity upsert + Details ready"]
  C -->|"404"| E["Details missing/not-found"]
  C -->|"403"| F["Details forbidden + purge cache"]
  C -->|"Network error"| G["Details error"]
  D --> H["User nhấn Xóa"]
  H --> I["Deletion deleting(operationId)"]
  I --> J{"DELETE result"}
  J -->|"Confirmed revision mới"| K["removeOne + tombstone + Details missing"]
  J -->|"Từ chối chắc chắn"| L["Deletion rejected, giữ entity"]
  J -->|"Timeout/chưa rõ"| M["Deletion unconfirmed, giữ trạng thái cần đối soát"]
~~~

**Không được** biến click Xóa thành `removeOne` ngay nếu hệ thống chọn xóa sau xác nhận server. Cũng không được biến mọi lỗi HTTP thành `productDeleteRejected`, vì request có thể đã commit trước khi response bị mất.

### 5.2. Các action có ngữ nghĩa

~~~ts
// products.actions.ts
import { createAction, props } from '@ngrx/store';

export const productRouteOpened = createAction(
  '[Product Details Page] Opened',
  props<{ productId: string; requestId: string }>()
);

export const productDetailsClosed = createAction(
  '[Product Details Page] Closed'
);

export const productLoadSucceeded = createAction(
  '[Products API] Detail Load Succeeded',
  props<{ requestId: string; product: Product }>()
);

export const productLoadNotFound = createAction(
  '[Products API] Detail Not Found',
  props<{ productId: string; requestId: string }>()
);

export const productLoadForbidden = createAction(
  '[Products API] Detail Forbidden',
  props<{ productId: string; requestId: string }>()
);

export const productLoadFailed = createAction(
  '[Products API] Detail Load Failed',
  props<{ productId: string; requestId: string; message: string }>()
);

export const productDeleteRequested = createAction(
  '[Product Details Page] Delete Requested',
  props<{ productId: string; operationId: string }>()
);

export const productDeleteSucceeded = createAction(
  '[Products API] Delete Succeeded',
  props<{
    productId: string;
    operationId: string;
    revision: number;
  }>()
);

export const productDeleteRejected = createAction(
  '[Products API] Delete Rejected',
  props<{
    productId: string;
    operationId: string;
    message: string;
  }>()
);

export const productDeleteUnconfirmed = createAction(
  '[Products API] Delete Unconfirmed',
  props<{ productId: string; operationId: string }>()
);

export const productRemovedFromServer = createAction(
  '[Products Stream] Product Removed',
  props<{ productId: string; revision: number }>()
);
~~~

Action cuối là **event từ push/stream**: nếu người dùng khác xóa entity, client phải xử lý ngay mà không cần click Xóa ở màn hình hiện tại. Product Delete Succeeded và Product Removed From Server có **nguồn chứng cứ khác nhau** nhưng có thể tái sử dụng cùng helper chuyển state.

### 5.3. Những dữ liệu phải gắn với operation

| Field | Vì sao cần? |
| --- | --- |
| `productId` | Phân biệt entity A với B |
| `requestId` trên GET | Chỉ nhận response của lần mở chi tiết hiện hành |
| `operationId` trên DELETE | Không nhận nhầm kết quả xóa của thao tác cũ |
| `revision` từ server | Phân biệt dữ liệu cũ/mới khi kết hợp GET và push |
| `tombstone` | Nhớ entity đã bị xóa để một GET cũ không upsert lại |

Hãy dùng ID đủ duy nhất theo **vòng đời owner**; ví dụ bộ đếm component được reset sau mount có thể trùng với request ID trước đó nếu Store còn sống. Trong ứng dụng đa-tab/multi-tenant, thiết kế correlation theo session/context.

## 6. Tombstone và hàm chuyển trạng thái xóa đã xác nhận

**Tombstone** là một bản ghi nhỏ cho biết: “Entity ID này đã có xác nhận xóa ở revision R”. Nó không phải entity hiện hành. Trong ví dụ:

~~~text
entities = { P41: {...}, P42: {... revision: 7} }
tombstones = {}

Server xác nhận xóa P42 ở revision 8

entities = { P41: {...} }
tombstones = { P42: 8 }
details = { kind: "missing", productId: "P42", reason: "deleted" }
~~~

Nếu GET P42 từ trước trả snapshot revision 7, reducer phải từ chối việc đưa P42 trở lại map. Tombstone là một trong các cách ghi nhận **sự kiện xóa có thứ tự**, không phải cache vô hạn không thể loại bỏ trong mọi hệ thống.

### 6.1. Helper kiểm tra dữ liệu có thể tin

~~~ts
function validNonnegativeRevision(value: number): boolean {
  return Number.isSafeInteger(value) && value >= 0;
}

function validProduct(product: unknown): product is Product {
  if (!isRecord(product)) return false;
  return (
    typeof product['id'] === 'string' &&
    product['id'].trim().length > 0 &&
    typeof product['name'] === 'string' &&
    typeof product['priceCents'] === 'number' &&
    Number.isSafeInteger(product['priceCents']) &&
    product['priceCents'] >= 0 &&
    typeof product['revision'] === 'number' &&
    validNonnegativeRevision(product['revision'])
  );
}
~~~

Helper được dùng sau khi đã xác định object thực sự có shape Product. Với raw JSON ở kiểu `unknown`, nên parse kỹ hơn trước khi đọc property (mục 8).

### 6.2. Chuyển DetailsView nếu entity hiện hành bị xóa

~~~ts
function detailsAfterConfirmedRemoval(
  details: DetailsView,
  removedId: string
): DetailsView {
  if (details.kind === 'idle' ||
      details.productId !== removedId) {
    return details;
  }

  // Không làm lộ thông tin tồn tại/xóa với màn hình forbidden.
  if (details.kind === 'forbidden') {
    return details;
  }

  return {
    kind: 'missing',
    productId: removedId,
    reason: 'deleted'
  };
}
~~~

Màn hình hiện là `ready`, `loading` hoặc `error` của chính P42 sẽ chuyển sang `missing` khi server xác nhận P42 đã bị xóa. Nhưng màn hình đang xem P41 **không bị đổi** chỉ vì P42 được xóa ở nơi khác.

### 6.3. Một helper xóa bất biến, cập nhật đồng thời entity, view và tombstone

~~~ts
function applyConfirmedRemoval(
  state: ProductsState,
  productId: string,
  revision: number
): ProductsState {
  if (!productId.trim() || !validNonnegativeRevision(revision)) {
    return state;
  }

  const currentEntityRevision =
    state.entities[productId]?.revision ?? -1;
  const previousDeletionRevision =
    state.tombstones[productId] ?? -1;

  // Server contract: revision phải vượt mọi thông tin
  // hiện hành về cùng entity. Event cũ/trùng bị bỏ.
  if (
    revision <= currentEntityRevision ||
    revision <= previousDeletionRevision
  ) {
    return state;
  }

  const withoutProduct = productsAdapter.removeOne(
    productId,
    state
  );

  return {
    ...withoutProduct,
    details: detailsAfterConfirmedRemoval(
      state.details,
      productId
    ),
    deletion:
      state.deletion.kind !== 'idle' &&
      state.deletion.productId === productId
        ? { kind: 'idle' }
        : state.deletion,
    tombstones: {
      ...state.tombstones,
      [productId]: revision
    }
  };
}
~~~

Ở đây, **cùng một immutable transition**:

1. Xóa P42 bằng `removeOne`.
2. Chuyển màn hình đang xem P42 sang `missing`.
3. Khép deletion operation đang gắn với P42 khi đã có bằng chứng xóa.
4. Ghi revision xóa để chống stale response/upsert.

Không cần component A dispatch `productRemoved` rồi component B tiếp tục dispatch `selectionCleared` và component C dispatch `cacheInvalidated`. Các field liên quan của **cùng aggregate** phải được xử lý nhất quán ở owner.

### 6.4. Vì sao không chỉ so revision khi upsert?

Nếu một tombstone ghi P42 đã bị xóa nhưng GET sau đó trả P42 với revision lớn hơn, có ít nhất hai khả năng:

- API có workflow **restore/recreate** cùng ID.
- Cache/stream sai hoặc backend contract thay đổi.

Ví dụ của bài chọn policy **không hồi sinh ID bị tombstone chỉ từ GET**. Nếu sản phẩm có thể restore, phải có event restore được xác minh, generation ID hoặc contract version rõ và reducer chuyển trạng thái theo event đó. Tự động upsert lại vì revision cao hơn có thể biến lỗi cache thành việc “xóa không thành”.

### 6.5. Tombstone không nên là bảng toàn cục tăng vô hạn

Trong ứng dụng thật, tombstone cần vòng đời:

- Giữ trong vòng đời feature/phiên có những request cũ còn có thể đến.
- Hoặc dùng server snapshot có version, generation/epoch và high-watermark có thể xác minh để xóa tombstones an toàn.
- Clear cache và tombstones theo tenant/auth context khi quyền truy cập thay đổi.
- Không mặc định lưu vĩnh viễn mọi ID đã xóa, đặc biệt nếu ứng dụng có hàng triệu entities.

**Quan trọng:** nếu dọn tombstone quá sớm trong khi một luồng push/GET cũ còn sống, entity có thể được thêm lại. Điều kiện dọn phải dựa trên **protocol và lifetime** chứ không chỉ đặt timer tùy ý.

## 7. Reducer hoàn chỉnh: mọi transition đều giữ được ranh giới tham chiếu

Reducer của feature phải xử lý cả route load, kết quả HTTP và xác nhận xóa từ nhiều nguồn. Nó **không điều hướng, không gọi API và không dispatch action khác**.

~~~ts
// products.reducer.ts
import { createReducer, on } from '@ngrx/store';

export const productsReducer = createReducer(
  initialProductsState,

  on(productRouteOpened, (
    state,
    { productId, requestId }
  ): ProductsState => {
    if (!productId.trim() || !requestId.trim()) return state;

    // Đã biết entity bị xóa: không suy rằng route ID hợp lệ
    // đồng nghĩa entity tồn tại.
    if (state.tombstones[productId] !== undefined) {
      return {
        ...state,
        details: {
          kind: 'missing',
          productId,
          reason: 'deleted'
        }
      };
    }

    return {
      ...state,
      details: { kind: 'loading', productId, requestId }
    };
  }),

  on(productDetailsClosed, (state): ProductsState => ({
    ...state,
    details: { kind: 'idle' }
  })),

  on(productLoadSucceeded, (
    state,
    { requestId, product }
  ): ProductsState => {
    const details = state.details;
    if (details.kind !== 'loading' ||
        details.requestId !== requestId) {
      return state;
    }
    if (!validProduct(product) ||
        details.productId !== product.id) {
      return {
        ...state,
        details: {
          kind: 'error',
          productId: details.productId,
          message: 'Dữ liệu sản phẩm không hợp lệ.'
        }
      };
    }

    // GET đến muộn không được phục hồi entity đã bị xóa.
    if (state.tombstones[product.id] !== undefined) {
      return {
        ...state,
        details: {
          kind: 'missing',
          productId: product.id,
          reason: 'deleted'
        }
      };
    }

    const cached = state.entities[product.id];
    if (cached && cached.revision > product.revision) {
      // Dữ liệu hiện hành mới hơn GET: giữ cached entity.
      return {
        ...state,
        details: { kind: 'ready', productId: product.id }
      };
    }

    return {
      ...productsAdapter.upsertOne(product, state),
      details: { kind: 'ready', productId: product.id }
    };
  }),

  on(productLoadNotFound, (
    state,
    { productId, requestId }
  ): ProductsState => {
    if (state.details.kind !== 'loading' ||
        state.details.productId !== productId ||
        state.details.requestId !== requestId) {
      return state;
    }
    return {
      ...state,
      details: { kind: 'missing', productId, reason: 'not-found' }
    };
  }),

  on(productLoadForbidden, (
    state,
    { productId, requestId }
  ): ProductsState => {
    if (state.details.kind !== 'loading' ||
        state.details.productId !== productId ||
        state.details.requestId !== requestId) {
      return state;
    }

    // Policy: không tiếp tục giữ bản chi tiết cached của
    // entity mà màn hình vừa xác nhận không được truy cập.
    const purged = productsAdapter.removeOne(productId, state);
    return {
      ...purged,
      details: { kind: 'forbidden', productId }
    };
  }),

  on(productLoadFailed, (
    state,
    { productId, requestId, message }
  ): ProductsState => {
    if (state.details.kind !== 'loading' ||
        state.details.productId !== productId ||
        state.details.requestId !== requestId) {
      return state;
    }
    return {
      ...state,
      details: { kind: 'error', productId, message }
    };
  }),

  on(productDeleteRequested, (
    state,
    { productId, operationId }
  ): ProductsState => {
    if (!operationId.trim() ||
        !state.entities[productId] ||
        state.tombstones[productId] !== undefined ||
        state.deletion.kind === 'deleting' ||
        state.deletion.kind === 'unconfirmed') {
      return state;
    }

    return {
      ...state,
      deletion: { kind: 'deleting', productId, operationId }
      // Chưa removeOne: DELETE chưa được server xác nhận.
    };
  }),

  on(productDeleteSucceeded, (
    state,
    { productId, operationId, revision }
  ): ProductsState => {
    if (state.deletion.kind !== 'deleting' ||
        state.deletion.productId !== productId ||
        state.deletion.operationId !== operationId) {
      return state;
    }

    const removed = applyConfirmedRemoval(
      state,
      productId,
      revision
    );
    if (removed !== state) return removed;

    // API nói succeeded nhưng version không nhất quán:
    // không tự xóa hoặc giả định chắc chắn thất bại.
    return {
      ...state,
      deletion: { kind: 'unconfirmed', productId, operationId }
    };
  }),

  on(productDeleteRejected, (
    state,
    { productId, operationId, message }
  ): ProductsState => {
    if (state.deletion.kind !== 'deleting' ||
        state.deletion.productId !== productId ||
        state.deletion.operationId !== operationId) {
      return state;
    }

    return {
      ...state,
      deletion: {
        kind: 'rejected',
        productId,
        operationId,
        message
      }
    };
  }),

  on(productDeleteUnconfirmed, (
    state,
    { productId, operationId }
  ): ProductsState => {
    if (state.deletion.kind !== 'deleting' ||
        state.deletion.productId !== productId ||
        state.deletion.operationId !== operationId) {
      return state;
    }

    return {
      ...state,
      deletion: { kind: 'unconfirmed', productId, operationId }
    };
  }),

  on(productRemovedFromServer, (
    state,
    { productId, revision }
  ): ProductsState =>
    applyConfirmedRemoval(state, productId, revision)
  )
);
~~~

### 7.1. Bốn điểm quan trọng trong reducer

1. `productLoadSucceeded` chỉ được nhận khi `details.kind='loading'`, `requestId` và `productId` khớp. Một HTTP của route cũ không thể sửa màn hình route mới.
2. Nếu đã có tombstone, GET không được `upsertOne`. Route vẫn có thể hiển thị lý do *deleted*.
3. `productDeleteSucceeded` chỉ sửa state nếu operation ID hiện hành khớp và server revision hợp lệ. Không nhận nhầm kết quả của operation cũ.
4. `productRemovedFromServer` dùng chung `applyConfirmedRemoval` nên event xóa bởi người khác cũng làm màn hình ready→missing.

### 7.2. Một nuance: 404 không tự phát `productRemovedFromServer`

Ví dụ reducer `productLoadNotFound` chuyển **view** sang missing/not-found nhưng không tự lập tombstone, vì ở nhiều hệ thống GET 404 có thể là policy phân quyền hoặc lỗi mapping route. Nếu backend bảo đảm 404 là bằng chứng xóa authoritative, feature có thể **evict cached entity** và ghi tombstone qua một API/version contract thích hợp. Không lấy số 404 đơn lẻ làm revision xóa giả.

Do đó một sản phẩm cached vẫn có thể nằm trong entity map sau GET 404 của đúng route, nhưng **details không còn ready** và template không render sản phẩm ấy ở màn chi tiết. Với một ứng dụng đòi nhất quán toàn bộ danh sách, cần chính sách cache invalidation mạnh hơn, dựa trên chứng cứ server.

### 7.3. State phụ `deletion` không nhất thiết luôn nằm trong map entity

Tại sao không chỉ thêm `product.isDeleting`?

- `isDeleting` là trạng thái operation của **client**, không phải thuộc tính authoritative của sản phẩm.
- Khi entity bị xóa, operation có thể cần tiếp tục tồn tại ở `unconfirmed` để đối soát.
- Một client khác có thể xóa entity mà không có `isDeleting` local.
- Một page có nhiều operations cần state theo key riêng, không mutate Product DTO theo UI lifecycle.

Vì vậy giữ entity domain và state của thao tác xóa riêng giúp reducers, tests và selectors rõ nghĩa hơn.

### 7.4. Xóa xác nhận của entity không được phép xóa state của entity khác

Khi user đang xem P41, một WebSocket event xác nhận xóa P42:

~~~ts
productRemovedFromServer({
  productId: 'P42',
  revision: 12
});
~~~

phải remove P42 khỏi entity map và tạo tombstone P42, nhưng `details.ready(P41)` vẫn giữ nguyên. Đây là kiểm tra correlation rất quan trọng trong các trang quản trị có danh sách cập nhật realtime.

## 8. API service và runtime validation ở biên HTTP

TypeScript biết kiểu `Product` ở compile time nhưng dữ liệu HTTP là JSON từ bên ngoài. `http.get<Product>()` **không tự kiểm tra** `id`, `revision` hay `priceCents` ở runtime. Nếu payload thiếu field, reducer có thể nhận object không hợp lệ.

### 8.1. Parser nhỏ cho Product và DeleteAck

~~~ts
function isRecord(
  value: unknown
): value is Record<string, unknown> {
  return typeof value === 'object' &&
    value !== null &&
    !Array.isArray(value);
}

function parseProduct(raw: unknown): Product | null {
  if (!isRecord(raw)) return null;

  const id = raw['id'];
  const name = raw['name'];
  const price = raw['priceCents'];
  const revision = raw['revision'];

  if (typeof id !== 'string' || !id.trim() ||
      typeof name !== 'string' ||
      typeof price !== 'number' ||
      !Number.isSafeInteger(price) ||
      price < 0 ||
      typeof revision !== 'number' ||
      !validNonnegativeRevision(revision)) {
    return null;
  }

  return { id, name, priceCents: price, revision };
}

function parseDeleteRevision(raw: unknown): number | null {
  if (!isRecord(raw) ||
      typeof raw['revision'] !== 'number' ||
      !validNonnegativeRevision(raw['revision'])) {
    return null;
  }
  return raw['revision'];
}
~~~

Parser trên minh họa **đúng những field dùng trong bài**. Hệ thống production có thể dùng runtime schema validation thống nhất với API contract; ngoài shape còn có business rules, version, tenant, quyền và giới hạn độ dài/giá trị.

### 8.2. API adapter chỉ trả Observable

~~~ts
// products.api.ts
import { HttpClient } from '@angular/common/http';
import { Injectable, inject } from '@angular/core';
import { Observable } from 'rxjs';

@Injectable({ providedIn: 'root' })
export class ProductsApi {
  private readonly http = inject(HttpClient);

  getById(productId: string): Observable<unknown> {
    return this.http.get<unknown>(
      '/api/products/' + encodeURIComponent(productId)
    );
  }

  delete(
    productId: string,
    operationId: string
  ): Observable<unknown> {
    return this.http.delete<unknown>(
      '/api/products/' + encodeURIComponent(productId),
      {
        headers: { 'Idempotency-Key': operationId }
      }
    );
  }
}
~~~

Header `Idempotency-Key` là **giả định hợp đồng server**. Gửi header đơn thuần không tạo ra idempotency nếu backend không lưu operation và xử lý request lặp. Với DELETE trả 204 không có JSON, ví dụ `parseDeleteRevision` không dùng trực tiếp được; cần một contract acknowledgement/version khác.

## 9. NgRx Effects: nhận route, hủy GET cũ, điều phối DELETE

### 9.1. Effect GET có hai trigger: mở chi tiết và đóng chi tiết

~~~ts
// products.effects.ts
import { HttpErrorResponse } from '@angular/common/http';
import { Injectable, inject } from '@angular/core';
import { Actions, createEffect, ofType } from '@ngrx/effects';
import { concatLatestFrom } from '@ngrx/operators';
import { Store } from '@ngrx/store';
import {
  catchError,
  EMPTY,
  exhaustMap,
  filter,
  map,
  of,
  switchMap
} from 'rxjs';

@Injectable()
export class ProductsEffects {
  private readonly actions$ = inject(Actions);
  private readonly store = inject(Store);
  private readonly api = inject(ProductsApi);

  readonly loadDetails$ = createEffect(() =>
    this.actions$.pipe(
      ofType(productRouteOpened, productDetailsClosed),
      // Malformed Opened đã bị reducer bỏ qua; đừng cho nó
      // vào switchMap rồi hủy GET hợp lệ đang chạy.
      filter(action =>
        action.type === productDetailsClosed.type ||
        (
          action.productId.trim().length > 0 &&
          action.requestId.trim().length > 0
        )
      ),
      concatLatestFrom(() =>
        this.store.select(selectDetailsView)
      ),
      switchMap(([action, details]) => {
        if (action.type === productDetailsClosed.type) {
          return EMPTY;
        }

        // Reducer đã nhận yêu cầu này chưa?
        // Nếu tombstone khiến view thành missing, không GET.
        if (details.kind !== 'loading' ||
            details.productId !== action.productId ||
            details.requestId !== action.requestId) {
          return EMPTY;
        }

        return this.api.getById(action.productId).pipe(
          map(raw => {
            const product = parseProduct(raw);
            if (!product || product.id !== action.productId) {
              throw new Error('Invalid Product payload or entity ID');
            }
            return productLoadSucceeded({
              product,
              requestId: action.requestId
            });
          }),
          catchError((error: unknown) => {
            if (error instanceof HttpErrorResponse &&
                error.status === 404) {
              return of(productLoadNotFound({
                productId: action.productId,
                requestId: action.requestId
              }));
            }
            if (error instanceof HttpErrorResponse &&
                error.status === 403) {
              return of(productLoadForbidden({
                productId: action.productId,
                requestId: action.requestId
              }));
            }
            return of(productLoadFailed({
              productId: action.productId,
              requestId: action.requestId,
              message: 'Không thể tải chi tiết sản phẩm.'
            }));
          })
        );
      })
    )
  );

  readonly deleteProduct$ = createEffect(() =>
    this.actions$.pipe(
      ofType(productDeleteRequested),
      concatLatestFrom(() =>
        this.store.select(selectDeletionState)
      ),
      filter(([action, deletion]) =>
        deletion.kind === 'deleting' &&
        deletion.productId === action.productId &&
        deletion.operationId === action.operationId
      ),
      // Scope ví dụ: chỉ một deletion operation cho feature này.
      exhaustMap(([action]) =>
        this.api.delete(
          action.productId,
          action.operationId
        ).pipe(
          map(raw => {
            const revision = parseDeleteRevision(raw);
            if (revision === null) {
              throw new Error('Delete ack missing valid revision');
            }
            return productDeleteSucceeded({
              productId: action.productId,
              operationId: action.operationId,
              revision
            });
          }),
          catchError((error: unknown) => {
            if (error instanceof HttpErrorResponse &&
                error.status === 409) {
              // API giả định 409 là từ chối trước commit.
              return of(productDeleteRejected({
                productId: action.productId,
                operationId: action.operationId,
                message: 'Sản phẩm đã thay đổi; cần tải lại.'
              }));
            }
            // Timeout, HTTP không rõ nghĩa, response sai shape:
            // không khẳng định chắc server chưa xóa.
            return of(productDeleteUnconfirmed({
              productId: action.productId,
              operationId: action.operationId
            }));
          })
        )
      )
    )
  );
}
~~~

Selector `selectDeletionState` được khai báo ở mục 10. `concatLatestFrom` lấy state đã qua reducer tương ứng, để Effect **không gửi DELETE** khi reducer đã từ chối operation. `catchError` nằm trong HTTP inner, nên một request lỗi không làm toàn bộ Effect ngừng nhận các lệnh tiếp theo.

### 9.2. Tại sao `productDetailsClosed` phải xuất hiện trong `ofType`?

Nếu Effect chỉ `ofType(productRouteOpened)`, đóng màn hình có thể đặt details về idle nhưng GET cũ **vẫn chạy**. Guard trong reducer ngăn result cũ cập nhật state, song network vẫn chiếm tài nguyên.

Trong ví dụ, `productDetailsClosed` vào cùng `switchMap`: action đóng khiến inner cũ bị unsubscribe và inner mới trả `EMPTY`. Khi route chuyển P42→P41, `productRouteOpened(P41)` cũng thay GET P42.

Ngược lại, một `productRouteOpened` có `productId` hoặc `requestId` rỗng bị reducer từ chối; Effect lọc nó **trước** `switchMap` để không hủy GET hợp lệ đang chạy. Admission policy của reducer và Effect phải nhất quán.

### 9.3. Hủy GET không chứng minh backend xóa hay dừng mọi xử lý

GET thường không tạo side effect, nên latest wins thích hợp. Ngược lại, `switchMap` hủy subscription của DELETE/PUT **không bảo đảm backend rollback** nếu nó đã nhận request. Vì vậy ví dụ xóa dùng `exhaustMap` trong scope một operation và trạng thái `unconfirmed` khi kết quả ghi không rõ.

### 9.4. Effect không phát success khi vừa dispatch DELETE

~~~text
Delete Requested P42/op-1
  → reducer: deletion=deleting, entity P42 vẫn còn
  → Effect: DELETE P42
      ├─ server ACK revision 8
      │   → Delete Succeeded P42/op-1/revision8
      │   → reducer removeOne + details missing + tombstone
      ├─ rejection chắc chắn theo contract
      │   → Delete Rejected, giữ entity và cho user giải quyết
      └─ timeout/kết quả không rõ
          → Delete Unconfirmed, không xóa theo suy đoán
~~~

Quá trình này có thể bị server push xác nhận xóa chen vào. Nếu push báo P42 bị xóa với revision mới hơn trước khi response DELETE về, reducer áp dụng `applyConfirmedRemoval` và đóng deletion pending; response DELETE đến sau bị guard operation bỏ qua. Đây là một race **hợp lệ**, không cần thêm một action xóa lần hai.

### 9.5. Push/WebSocket event cần runtime parser

~~~ts
function parseRemovedEvent(
  raw: unknown
): { productId: string; revision: number } | null {
  if (!isRecord(raw) ||
      typeof raw['productId'] !== 'string' ||
      !raw['productId'].trim() ||
      typeof raw['revision'] !== 'number' ||
      !validNonnegativeRevision(raw['revision'])) {
    return null;
  }
  return {
    productId: raw['productId'],
    revision: raw['revision']
  };
}
~~~

Adapter của stream chỉ dispatch `productRemovedFromServer` sau khi xác minh **message schema, auth context và nguồn event đáng tin**. Event payload hợp lệ về shape vẫn có thể là revision cũ; reducer sẽ từ chối trong `applyConfirmedRemoval`.

### 9.6. Khi socket bị disconnect

Đừng dispatch `productRemovedFromServer` hoặc `productDeleteRejected` chỉ vì WebSocket disconnect. Lỗi kết nối là trạng thái **quan sát không liên tục**, không phải bằng chứng entity đã bị xóa hoặc chưa bị xóa. Khi reconnect, cần đối soát snapshot/revision qua API hoặc replay protocol bảo đảm thứ tự.

## 10. Selectors: không giả định selected ID luôn giải quyết được entity

### 10.1. Selector đọc deletion state

~~~ts
// products.selectors.ts
export const selectDeletionState = createSelector(
  selectProductsState,
  state => state.deletion
);
~~~

### 10.2. Một ViewModel cho màn hình chi tiết

~~~ts
export interface ProductDetailsVm {
  kind: DetailsView['kind'];
  requestedId: string | null;
  product: Product | null;
  message: string | null;
  isDeleting: boolean;
  deletionUnconfirmed: boolean;
  canDelete: boolean;
}

function toProductDetailsVm(state: ProductsState): ProductDetailsVm {
  const view = state.details;

  const requestedId =
    view.kind === 'idle' ? null : view.productId;

  const resolvedProduct =
    view.kind === 'ready'
      ? state.entities[view.productId] ?? null
      : null;

  // Phòng thủ trước một Store bị ghi sai invariant:
  // ready mà không có entity không được render như ready.
  const kind: DetailsView['kind'] =
    view.kind === 'ready' && resolvedProduct === null
      ? 'missing'
      : view.kind;

  const deletion = state.deletion;
  const forThisProduct =
    requestedId !== null &&
    deletion.kind !== 'idle' &&
    deletion.productId === requestedId;

  const isDeleting =
    forThisProduct && deletion.kind === 'deleting';
  const deletionUnconfirmed =
    forThisProduct && deletion.kind === 'unconfirmed';

  let message: string | null = null;
  if (kind === 'missing') {
    message =
      view.kind === 'missing' && view.reason === 'deleted'
        ? 'Sản phẩm đã được xóa.'
        : 'Không tìm thấy sản phẩm này.';
  } else if (kind === 'forbidden') {
    message = 'Bạn không thể truy cập sản phẩm này.';
  } else if (kind === 'error' && view.kind === 'error') {
    message = view.message;
  }

  if (deletionUnconfirmed) {
    message =
      'Chưa xác minh được kết quả xóa. Không gửi lặp yêu cầu.';
  } else if (forThisProduct && deletion.kind === 'rejected') {
    message = deletion.message;
  }

  return {
    kind,
    requestedId,
    product: kind === 'ready' ? resolvedProduct : null,
    message,
    isDeleting,
    deletionUnconfirmed,
    canDelete:
      kind === 'ready' &&
      resolvedProduct !== null &&
      !isDeleting &&
      !deletionUnconfirmed
  };
}

export const selectProductDetailsVm = createSelector(
  selectProductsState,
  toProductDetailsVm
);
~~~

`canDelete` là điều kiện **UI từ trạng thái local của ví dụ**, chưa bao gồm quyền truy cập và xác thực điều kiện nghiệp vụ. Một nút được bật không chứng minh backend sẽ chấp nhận DELETE; API phải kiểm tra authorization và concurrency.

### 10.3. Selector cho một entity theo ID

Nếu một component con chỉ cần đọc entity theo ID:

~~~ts
export const selectProductById = (productId: string) =>
  createSelector(
    selectProductEntities,
    entities => entities[productId] ?? null
  );
~~~

Selector trả `Product | null`. Khi removeOne, nó trả null thay vì crash. Lưu ý factory selector tạo **một selector instance** cho mỗi lần gọi; nếu component tái tạo factory mỗi change-detection cycle có thể gây thừa memoization instances. Tạo ở field initializer hoặc dùng một selector chung theo route state khi phù hợp.

### 10.4. Dữ liệu dẫn xuất không cần action riêng

~~~ts
export const selectActiveProductCount = selectTotalProducts;

export const selectReadyProduct = createSelector(
  selectProductsState,
  state =>
    state.details.kind === 'ready'
      ? state.entities[state.details.productId] ?? null
      : null
);
~~~

Không cần `Product Count Decremented` sau `removeOne`, vì count là hệ quả của entity map. Không cần một action `Ready Product Cleared` sau xác nhận xóa, vì ViewModel của cùng state đã trở thành missing.

### 10.5. Khái niệm “selected” không chỉ có một kiểu

| Biến | Ý nghĩa | Có thể tồn tại khi entity bị xóa? |
| --- | --- | --- |
| `routeProductId` | ID mà URL yêu cầu xem | Có |
| `details.productId` khi missing | ID từng yêu cầu, dùng để giải thích | Có |
| `details.productId` khi ready | Entity phải có trong map | Không được dangling |
| `selectedId` theo phương án A | Entity đang được chọn có thật | Phải clear/đổi |
| `cartLine.productId` | Tham chiếu domain thuộc cart | Cần policy nghiệp vụ |
| `deletedProductId` trong audit | Định danh lịch sử đã xóa | Có, không dùng để dereference như active entity |

Vì vậy câu “xóa entity phải xóa hết mọi ID” là **quá đơn giản và có thể sai**. Phải xác định ý nghĩa tham chiếu trước khi quyết định dọn nó.

## 11. Angular component: render an toàn khi entity biến mất

### 11.1. Component đọc route ID và dispatch intent

~~~ts
// product-details.component.ts
import {
  ChangeDetectionStrategy,
  Component,
  DestroyRef,
  inject
} from '@angular/core';
import { ActivatedRoute, Router } from '@angular/router';
import { Store } from '@ngrx/store';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { distinctUntilChanged, map } from 'rxjs';

@Component({
  selector: 'app-product-details',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    @let view = vm();

    @switch (view.kind) {
      @case ('idle') {
        <p>Chưa chọn sản phẩm.</p>
      }
      @case ('loading') {
        <p role="status">Đang tải chi tiết sản phẩm...</p>
      }
      @case ('ready') {
        @if (view.product; as product) {
          <h1>{{ product.name }}</h1>
          <p>Mã: {{ product.id }}</p>
          <p>Giá (đơn vị cent): {{ product.priceCents }}</p>
          @if (view.message && !view.deletionUnconfirmed) {
            <p role="alert">{{ view.message }}</p>
          }
          <button type="button"
                  [disabled]="!view.canDelete"
                  (click)="deleteCurrent()">
            Xóa sản phẩm
          </button>
        } @else {
          <p role="alert">
            Không thể hiển thị: dữ liệu sản phẩm chưa nhất quán.
          </p>
        }
      }
      @case ('missing') {
        <p role="status">{{ view.message }}</p>
        <button type="button" (click)="goToList()">
          Trở về danh sách
        </button>
      }
      @case ('forbidden') {
        <p role="alert">{{ view.message }}</p>
      }
      @case ('error') {
        <p role="alert">{{ view.message }}</p>
      }
    }

    @if (view.isDeleting) {
      <p role="status">Đang xác nhận xóa trên máy chủ...</p>
    }
    @if (view.deletionUnconfirmed) {
      <p role="alert">{{ view.message }}</p>
    }
  `
})
export class ProductDetailsComponent {
  private readonly route = inject(ActivatedRoute);
  private readonly router = inject(Router);
  private readonly store = inject(Store);
  private readonly destroyRef = inject(DestroyRef);
  private sequence = 0;

  readonly vm = this.store.selectSignal(selectProductDetailsVm);

  constructor() {
    this.route.paramMap.pipe(
      map(params => params.get('id') ?? ''),
      distinctUntilChanged(),
      takeUntilDestroyed(this.destroyRef)
    ).subscribe(productId => {
      if (!productId) {
        this.store.dispatch(productDetailsClosed());
        return;
      }
      this.store.dispatch(productRouteOpened({
        productId,
        requestId: 'details-' + (++this.sequence)
      }));
    });
  }

  deleteCurrent(): void {
    const view = this.vm();
    if (!view.canDelete || !view.product) return;

    this.store.dispatch(productDeleteRequested({
      productId: view.product.id,
      operationId: 'delete-' + (++this.sequence)
    }));
  }

  goToList(): void {
    void this.router.navigate(['/products']);
  }
}
~~~

**Điểm an toàn chính:** Template không dùng `view.product!.name`. Nó kiểm tra `@if(view.product; as product)` ngay trong nhánh ready. Nếu cache bị thay đổi bởi một bug, UI có fallback thay vì dereference undefined.

### 11.2. ID trong ví dụ chỉ phục vụ demo một instance

Bộ đếm `sequence` của component không đủ khi nhiều instances cùng dùng một Store tồn tại lâu, route được mở lại hoặc nhiều tab cùng phát action. Thực tế nên dùng một ID generator phù hợp với session/operation (có thể cung cấp bởi service), phân biệt request ID và idempotency operation ID đúng hợp đồng.

### 11.3. Route lifecycle và action Closed

Với component reuse theo route params, subscription của `paramMap` phát ID mới và action `productRouteOpened` sẽ khiến GET cũ bị `switchMap` hủy. Khi không có ID, component dispatch `productDetailsClosed`.

Nếu ứng dụng cần khi **rời hẳn route** phải clear view và hủy GET, hãy tạo một **route-owner/coordinator** phát action Closed đúng thời điểm và scope. Không phát Close không có correlation từ một component cũ sau khi component mới đã mở entity khác, vì nó có thể reset sai state mới. Một thiết kế nhiều màn hình song song cần `viewSessionId` hoặc route owner riêng để Close chỉ tác động view tương ứng.

Quan trọng: `takeUntilDestroyed` ở Form/route subscription chỉ cleanup luồng đó; một Effect root-scope đã bắt đầu GET/DELETE **không tự hủy chỉ vì component bị destroy**. Cần feature scope hoặc event hủy/đóng đúng ownership khi sản phẩm yêu cầu.

### 11.4. Điều hướng sau khi xóa: hai lựa chọn UX

1. **Giữ route, hiển thị missing:** thích hợp khi muốn giải thích sản phẩm đã bị xóa, hỗ trợ nút quay về hoặc liên kết cũ.
2. **Điều hướng về danh sách:** có thể dùng Effect `dispatch:false` nghe `productDeleteSucceeded`, hoặc component/router coordinator chỉ khi operation hiện hành đã được xác nhận. Phải kiểm tra ID/session hiện tại, tránh một success cũ đưa người dùng rời trang mới.

Reducer không gọi `router.navigate`. Giữ UI state và navigation side effect tách biệt giúp test invariant mà không cần DOM hoặc Router.

## 12. Các race thường gặp sau khi thực thể bị xóa

### 12.1. Timeline A — Xóa P42 khi đang ở màn hình chi tiết P42

~~~text
t0: details=ready(P42), entities có P42/revision7
t1: user click Delete(P42, operationId=D1)
    deletion=deleting(D1), P42 vẫn được giữ trong map
t2: server trả DELETE thành công revision8
    reducer:
      removeOne(P42)
      tombstones[P42]=8
      details=missing(P42,deleted)
      deletion=idle
t3: template hiển thị "Sản phẩm đã được xóa",
    không truy cập entities[P42].name
~~~

**Invariant sau t2:** `details.kind='missing'`, không còn `entities['P42']`, tombstone revision8 tồn tại. URL vẫn có thể là `/products/P42` mà không mâu thuẫn: route chỉ là ID yêu cầu, không phải resolved entity.

### 12.2. Timeline B — GET cũ trả về sau khi xóa

~~~text
t0: route mở P42, requestId=R1, GET P42 đang chờ
t1: WebSocket báo P42 đã xóa/revision8
    reducer tạo tombstone8 và details=missing(P42,deleted)
t2: GET R1 trả P42/revision7
    Effect có thể đã unsubscribe; nếu vẫn có result
    từ adapter khác, reducer kiểm tra:
      details không còn loading(R1) -> từ chối
t3: entities vẫn không có P42
~~~

**Hai cơ chế** bổ sung nhau: subscription cancellation giảm tác vụ thừa, còn reducer guard bảo vệ state khi một action cũ vẫn xuất hiện ngoài ý muốn.

### 12.3. Timeline C — Người dùng đổi từ P42 sang P41

~~~text
t0: ProductRouteOpened(P42,R1), GET P42
t1: ProductRouteOpened(P41,R2), switchMap hủy GET P42
t2: GET P41 trả revision5, details=ready(P41)
t3: ProductLoadSucceeded(P42,R1,...) đến muộn
    reducer không nhận vì requestId và productId sai
~~~

Không thể chỉ kiểm tra `entities[product.id]` rồi upsert. Kết quả HTTP phải thuộc **màn hình, operation và auth context** hiện hành trước khi làm thay đổi view.

### 12.4. Timeline D — Server push xóa đến trước response DELETE

~~~text
t0: DeleteRequested(P42,D1), HTTP DELETE đang chạy
t1: Server push ProductRemoved(P42,revision8)
    applyConfirmedRemoval -> P42 missing + tombstone8
    deletion D1 -> idle vì đã có xác nhận độc lập
t2: HTTP DELETE trả success P42,D1,revision8
    reducer bỏ: active deletion không còn D1
t3: Không xóa hai lần, không đưa entity trở lại
~~~

Event trùng cùng revision được xử lý idempotently ở client: `applyConfirmedRemoval` bỏ revision nhỏ hơn/bằng tombstone. Một vài thông báo trùng không được làm tăng count âm hay đổi route không liên quan.

### 12.5. Timeline E — HTTP DELETE timeout sau khi gửi

~~~text
t0: DeleteRequested(P42,D1)
t1: DELETE được gửi, server có thể đã nhận
t2: client timeout, không thấy ACK
t3: deletion=unconfirmed(P42,D1)
    không tự xóa P42, không cho click Delete tạo D2 tùy tiện
t4: đối soát operation D1 / GET trạng thái authoritative
    nếu server xác nhận xóa revision8 -> applyConfirmedRemoval
    nếu server xác nhận chưa xóa -> reset/rejected theo contract
~~~

Không nên tự retry bằng operation ID mới vì DELETE có thể kích hoạt side effects khác như audit, event hoặc cascade. Ngay cả DELETE HTTP có semantics idempotent theo chuẩn, **toàn bộ workflow server** vẫn cần hợp đồng idempotency/side-effect consistency. Tình trạng `unconfirmed` là thừa nhận chính xác giới hạn hiểu biết của client.

### 12.6. Timeline F — WebSocket event revision cũ

~~~text
State: P42 đã có tombstone=8
Event: Product Removed P42/revision6 -> bỏ
Event: Product Updated P42/revision7 -> không upsert
Event: Product Removed P42/revision8 -> bỏ trùng
Event: Product Removed P42/revision9 -> có thể cập nhật tombstone9
~~~

Trong code chính ta có action xóa từ stream; nếu thêm action update từ stream, nó cũng phải kiểm tra **tombstone và revision**, không được gọi `upsertOne` trực tiếp mà bỏ qua chính sách này. Product ID không được tái sử dụng nếu chưa có explicit restore/generation event.

### 12.7. Bảng state sau từng loại sự kiện

| State trước | Event | State sau hợp lý | Cảnh báo |
| --- | --- | --- | --- |
| ready(P42) | Delete Requested D1 | ready(P42) + deleting(D1) | Chưa remove entity nếu xóa xác nhận |
| ready(P42) | Server Delete Confirmed rev8 | missing(P42), entity removed | Cập nhật tombstone |
| loading(P42,R1) | Server Delete Confirmed rev8 | missing(P42) | Chặn GET R1 cũ |
| missing(P42) | LoadSucceeded R1 | missing(P42) | Không hồi sinh entity |
| ready(P41) | Server Delete P42 | ready(P41) | Đúng correlation |
| deleting(P42,D1) | Delete 409 chắc chắn trước commit | rejected, entity vẫn còn | Có thể xử lý conflict |
| deleting(P42,D1) | Network timeout | unconfirmed, cần đối soát | Không tự xóa hoặc retry mù |
| missing(P42) | Route opened P42 khi có tombstone | missing(P42) | Có thể bỏ GET không cần thiết |
| forbidden(P42) | Product removed P42 | forbidden(P42) | Không lộ thông tin qua UI |

## 13. Tham chiếu chéo: cart, order, category, selection và draft

Xóa một entity trong feature Products có thể khiến **những feature khác** giữ ID không còn tham chiếu được. Không có quy tắc chung “xóa toàn bộ mọi ID”; mỗi quan hệ có ý nghĩa nghiệp vụ riêng.

### 13.1. Giỏ hàng chưa thanh toán

Một CartLine có thể chứa:

~~~ts
interface CartLine {
  productId: string;
  quantity: number;
  productNameSnapshot: string;
  availability: 'available' | 'removed' | 'unknown';
}
~~~

Khi sản phẩm bị xác nhận xóa, ứng dụng có thể:

- Đánh dấu dòng là `removed`, không cho checkout và để người dùng chủ động xóa/thay thế.
- Tự xóa dòng khỏi giỏ **nếu UX/business contract nói rõ** và vẫn có khả năng giải thích.
- Đối soát lại giá/tồn kho/permission khi checkout, vì dữ liệu giỏ có thể stale.

Một dòng giỏ mồ côi **không nên** làm template crash. Selector có thể dùng `productNameSnapshot` để giải thích ngay cả khi `entities[productId]` đã trống.

### 13.2. Đơn hàng lịch sử

Một OrderLine đã thanh toán không nên bị xóa khỏi lịch sử chỉ vì Product hiện hành không còn. Nó có thể lưu:

~~~ts
interface OrderLineSnapshot {
  productId: string;
  productNameAtPurchase: string;
  unitPriceCentsAtPurchase: number;
  quantity: number;
}
~~~

Đây là **snapshot lịch sử có định danh tham chiếu**, không phải bắt buộc dereference sang một Product active. Product bị xóa không được làm mất bằng chứng giao dịch đã xảy ra.

### 13.3. Category đang được chọn

Nếu category P42 (ví dụ domain khác) bị xóa và `selectedCategoryId` trỏ vào nó, reducer có thể:

~~~ts
interface CategorySelectionState {
  selectedCategoryId: string | null;
}

function clearSelectionIfRemoved(
  state: CategorySelectionState,
  removedId: string
): CategorySelectionState {
  if (state.selectedCategoryId !== removedId) return state;
  return { ...state, selectedCategoryId: null };
}
~~~

Nếu cần chọn fallback category, phải xác định rule ổn định và đảm bảo fallback **còn tồn tại, được phép truy cập**. Không tự chọn ID kế tiếp theo vị trí index mảng khi dữ liệu đã lọc/sắp xếp và domain không yêu cầu.

### 13.4. Form draft đang chỉnh entity đã bị xóa

Người dùng có thể đang sửa P42 nhưng chưa lưu. Khi push event báo P42 bị xóa:

- Dừng phát lệnh PUT tự động cho một entity đã biết không còn tồn tại.
- Hiển thị trạng thái conflict/missing, giữ draft theo chính sách sản phẩm để tránh mất nội dung người dùng đã nhập.
- Nếu cho phép “Tạo sản phẩm mới từ bản nháp”, phải là **command tạo mới với ID mới**, không âm thầm PUT vào ID bị xóa.
- Nếu server trả 409/410/not-found, phân loại theo contract, không gộp thành lỗi mạng chung.
- Khi rời màn hình, quyết định retention của draft theo bảo mật và UX, không mặc định lưu vô hạn dữ liệu nhạy cảm.

Một FormGroup trong component thường là owner của draft hiện hành. NgRx EntityState không nhất thiết giữ từng keystroke; Store có thể giữ confirmation/conflict status cần chia sẻ.

### 13.5. Cùng một confirmed deletion có thể ảnh hưởng nhiều reducers

Một event canonical kiểu `Product Removed (productId,revision)` có thể được Products reducer và Cart reducer cùng xử lý. Nhưng **cần bảo đảm event đó đã được xác thực**, không chỉ là một raw API message hoặc result có correlation sai. Nếu Products reducer bỏ event vì operation/revision cũ mà Cart reducer vẫn đánh dấu mất hàng, hai feature sẽ mâu thuẫn.

Cách thiết kế ở hệ thống lớn:

1. Có một source/adapter xác minh event hoặc công bố event domain đã được chấp nhận theo contract.
2. Các reducers xử lý cùng event canonical với guard theo revision/context thích hợp.
3. Những thay đổi cross-feature cần atomicity phía server phải được thực hiện trong transaction/workflow backend, không kỳ vọng một dispatch NgRx thay thế transaction.
4. Test rằng result cũ, event duplicate hoặc sai tenant không được làm một feature cập nhật còn feature khác giữ nguyên.

### 13.6. Xóa hàng loạt không đơn giản là gọi `removeMany`

NgRx EntityAdapter có `removeMany` để xóa nhiều entity trong một immutable update. Tuy nhiên nếu mỗi entity có:

- operation ID riêng;
- server revision riêng;
- trạng thái confirmed/unconfirmed riêng;
- các quan hệ con khác nhau;

thì không nên xóa cả mảng ngay chỉ vì user click “Delete selected”. Chỉ cập nhật từng ID theo **kết quả authoritative tương ứng**; nếu backend bảo đảm all-or-nothing, có thể dùng một event batch-confirmed với danh sách ID/revision đã được xác thực. Các tham chiếu từ route/selection cũng phải được xử lý cùng transition thích hợp.

## 14. Xóa sau xác nhận và xóa lạc quan (optimistic delete)

Hai chiến lược đều có thể hợp lý, nhưng chúng có **ràng buộc khác nhau**.

### 14.1. Xóa sau xác nhận server (pessimistic/confirmed)

Đây là chiến lược của ví dụ:

~~~text
Delete Requested → show "Đang xóa" (entity còn ở cache)
  → Confirmed      → removeOne + tombstone + missing view
  → Rejected       → giữ entity, cho user sửa xung đột
  → Unconfirmed    → giữ context, không tự retry
~~~

Ưu điểm: reducer không phải phục hồi entity khi HTTP từ chối; UI không tuyên bố entity đã mất trước khi có xác nhận. Nhược điểm: cảm giác chậm hơn, cần hiển thị pending rõ ràng.

### 14.2. Xóa lạc quan phải lưu đủ dữ liệu để rollback

Nếu UX muốn sản phẩm biến mất ngay khi user nhấn Xóa, có thể tạm ẩn nó trước khi server xác nhận. Nhưng phải phân biệt **“đang tạm ẩn”** với **“đã xóa thật sự”**:

~~~ts
type OptimisticRemoval =
  | { kind: 'idle' }
  | {
      kind: 'pending';
      productId: string;
      operationId: string;
      before: Product;
      // Có thể cần vị trí, sort key hoặc relation snapshots
      // nếu UX muốn rollback đúng thứ tự/lựa chọn.
    }
  | {
      kind: 'unconfirmed';
      productId: string;
      operationId: string;
      before: Product;
    };
~~~

Một cách triển khai:

1. Kiểm tra Product đang tồn tại và operation hợp lệ.
2. Lưu `before` và identity/revision, thay state presentation thành **pending removal**, tạm ẩn entity.
3. Khi server xác nhận xóa với revision mới hơn, ghi tombstone và kết thúc operation.
4. Nếu server **chắc chắn từ chối trước commit**, rollback snapshot **chỉ khi** chưa có revision/event mới hơn.
5. Nếu timeout/chưa rõ kết quả ghi, giữ state unconfirmed và đối soát; không tùy tiện restore hoặc retry.

### 14.3. Nguy cơ rollback làm hồi sinh dữ liệu đã xóa

~~~text
t0: P42/revision7
t1: optimistic delete D1 → UI ẩn P42, giữ before(P42/rev7)
t2: WebSocket báo server xóa P42/revision8
t3: HTTP D1 trả 409 do conflict/mất thứ tự
t4: rollback mù bằng before(P42/rev7)  <-- SAI!
~~~

Nếu ở t2 đã có bằng chứng authoritative revision8, không được cho rollback t3 upsert P42/revision7. Kiểm tra tombstone/current revision **trước mọi rollback**.

### 14.4. Pseudocode rollback có guard

~~~ts
function mayRollbackOptimisticRemoval(
  operation: Extract<OptimisticRemoval, { kind: 'pending' }>,
  current: ProductsState
): boolean {
  // Chỉ cho phép khi chưa có deletion confirmed.
  const deletedAt = current.tombstones[operation.productId];
  if (deletedAt !== undefined) return false;

  // Không ghi đè entity mới hơn đang ở cache.
  const existing = current.entities[operation.productId];
  if (existing &&
      existing.revision > operation.before.revision) {
    return false;
  }

  // Caller còn phải kiểm tra operationId hiện hành và
  // server đã xác nhận từ chối trước commit.
  return true;
}
~~~

Đây là helper **điều kiện cần, chưa đủ**: nó không tự thực hiện rollback và không thay policy xác thực operation. Với đồng thời nhiều editors hoặc server optimistic concurrency, cần thêm expected revision/generation và một state machine riêng.

### 14.5. Soft delete/archived cũng cần ngữ nghĩa rõ

Nếu API không xóa vật lý mà đánh dấu `deletedAt` hoặc `status:'archived'`:

- Entity có thể vẫn tồn tại trong map nhưng không thuộc `selectActiveProducts`.
- Route chi tiết có thể hiển thị “đã lưu trữ”, khác 404.
- Nếu quyền cho phép restore, có event restore/version riêng.
- Không cần dùng tombstone hard-delete cho mọi trường hợp, nhưng vẫn cần guard tránh update cũ đổi archived→active sai.

Trước khi gọi `removeOne` hãy đọc **hợp đồng domain**: “xóa” có thể nghĩa là archive, hide, revoke access, cascade hay hard delete.

## 15. Không tìm thấy, không được phép và ngữ cảnh bảo mật

### 15.1. 404 không phải lúc nào cũng là “đã bị xóa”

Ví dụ route `/products/P42` trả 404. Các khả năng:

- ID chưa từng tồn tại.
- Entity đã bị xóa.
- API cố ý dùng 404 để che quyền truy cập.
- Sai base URL, routing hoặc tenant.

Nếu không có revision/event xóa được xác minh, ViewModel có thể dùng thông điệp trung tính “Không tìm thấy hoặc không thể truy cập”. Không tự ghi `tombstones['P42']=Date.now()`; timestamp client không thay revision của server.

### 15.2. 403 và cache dữ liệu đã từng được xem

Giả sử user từng có quyền xem P42 nên cache chứa nội dung, sau đó quyền bị thu hồi. Chỉ hiển thị Forbidden ở trang chi tiết mà **vẫn để các selectors khác đọc P42 cached** có thể làm lộ dữ liệu.

Ví dụ reducer chủ động `removeOne` P42 khi một GET được xác nhận 403 là chính sách **giảm hiển thị stale dữ liệu trong client**, nhưng **chưa đủ** cho bảo mật toàn ứng dụng. Một hệ thống nhiều route/tenant cần cache partition và invalidation nhất quán theo auth context; server luôn enforce quyền truy cập trên mỗi request.

### 15.3. Đổi tenant hoặc logout

Nếu Store singleton tồn tại khi user chuyển tài khoản:

- Clear hoặc phân tách entities theo tenant/user/permission scope.
- Invalidate các in-flight requests cũ bằng auth/session identity.
- Không để response GET từ session A được upsert vào Store session B, dù `productId` giống nhau.
- Hủy stream WebSocket cũ và xác thực kết nối mới.
- Đánh giá tombstone theo cùng context; cùng ID ở hai tenants có thể là **hai entities khác nhau**.

Một `requestId` duy nhất **chưa đủ** nếu nó không gắn với auth/tenant scope. Với dữ liệu nhạy cảm, không được dựa riêng vào client guard; backend phải kiểm tra quyền.

### 15.4. Thông báo UI nên mô tả điều đã biết

| Nguồn xác nhận | Điều UI có thể nói | Điều không nên tự kết luận |
| --- | --- | --- |
| Server DELETE ACK hợp lệ | “Sản phẩm đã được xóa.” | “Mọi bản sao/cache của mọi người dùng đã biến mất ngay” |
| GET 404 theo contract rõ | “Không tìm thấy sản phẩm.” | “Chắc chắn bị xóa ở revision X” nếu không có revision |
| GET 403 | “Không thể truy cập sản phẩm.” | “Sản phẩm không tồn tại” |
| DELETE 409 precommit | “Thao tác không được chấp nhận; cần đối soát phiên bản.” | “Entity đã xóa rồi” |
| DELETE network timeout | “Chưa xác minh được kết quả xóa.” | “Xóa thất bại chắc chắn” |
| WebSocket disconnect | “Không cập nhật được trạng thái mới nhất.” | “P42 vẫn còn tồn tại/đã bị xóa” |

### 15.5. Lỗi runtime không nên làm lộ DTO raw

Khi `parseProduct` thất bại, không hiển thị nguyên JSON/token/stack trace nhạy cảm ra template. Có thể ghi metric code/endpoint/correlation label đã redact để hỗ trợ debug, nhưng không log toàn bộ payload chứa dữ liệu khách hàng trong production.

## 16. Signals và RxJS: cùng một owner, không nhiều nguồn ghi

NgRx là một lựa chọn phù hợp khi nhiều route cùng dùng entity cache và cần audit. Với một modal hoặc component nhỏ, một Signals service có thể sở hữu local entity state. Điều **không đổi** là invariant: entity đã xóa không được tiếp tục được render như ready.

### 16.1. Signals service tối giản cho một entity local

~~~ts
import { computed, Injectable, signal } from '@angular/core';

type LocalDetails =
  | { kind: 'idle' }
  | { kind: 'ready'; product: Product }
  | { kind: 'missing'; requestedId: string };

@Injectable()
export class LocalProductOwner {
  private readonly _details = signal<LocalDetails>({
    kind: 'idle'
  });

  readonly details = this._details.asReadonly();
  readonly name = computed(() => {
    const view = this._details();
    return view.kind === 'ready'
      ? view.product.name
      : null;
  });

  show(product: Product): void {
    if (!validProduct(product)) return;
    this._details.set({ kind: 'ready', product });
  }

  confirmedDeleted(productId: string): void {
    const current = this._details();
    if (current.kind === 'ready' &&
        current.product.id === productId) {
      this._details.set({
        kind: 'missing',
        requestedId: productId
      });
    }
  }
}
~~~

Ví dụ local chỉ để minh họa **một state owner và derived Signal**; nó chưa có tombstone, revision, HTTP hoặc concurrency. Đừng dùng service đơn giản này thay cho Store khi cần chia sẻ entity/revision giữa nhiều route.

### 16.2. `selectSignal` đọc Store, không sao chép thêm writable Signal

~~~ts
// Khi Store là nguồn sự thật:
readonly detailsVm = this.store.selectSignal(selectProductDetailsVm);

// Anti-pattern:
// this.cachedProduct = signal(this.detailsVm().product);
// Và tự cập nhật cachedProduct khi action chạy...
~~~

Một Signal writable thứ hai chứa snapshot Product có thể giữ lại P42 sau khi Store đã removeOne. Ưu tiên đọc trực tiếp selector Signal, hoặc dùng `computed` để tạo dữ liệu presentation mà không mutate.

### 16.3. RxJS hủy GET trước; reducer vẫn bảo vệ dữ liệu

~~~ts
const details$ = selectedId$.pipe(
  switchMap(id =>
    id === null
      ? of({ kind: 'idle' as const })
      : api.getById(id).pipe(
          map(raw => ({
            kind: 'loaded' as const,
            productId: id,
            raw
          })),
          catchError(() => of({
            kind: 'error' as const,
            productId: id
          }))
        )
  )
);
~~~

`switchMap` giúp khi ID đổi, subscription GET cũ bị hủy. Nhưng nếu có source khác phát update, hoặc một server push báo xóa, reducer/owner vẫn phải dùng revision/tombstone và correlation để **không chấp nhận dữ liệu lỗi thời**.

### 16.4. `takeUntilDestroyed` và subscription ownership

Ở component, các subscriptions do component sở hữu nên được cleanup qua `takeUntilDestroyed` hoặc `AsyncPipe`/`toSignal` theo injection context. NgRx Effects đã được đăng ký qua providers có lifecycle riêng; không cần component subscribe thủ công Effects.

Hủy subscription client không chứng minh DELETE trên server đã bị hủy. Khi một thao tác ghi có outcome chưa xác định, trạng thái `unconfirmed` và operation ID là cần thiết bất kể sử dụng Signals, RxJS service hay NgRx.

## 17. Unit test: chứng minh xóa không để dangling reference

Unit tests cho reducer/selector phải chứng minh invariant sau **mỗi transition**, không chỉ xem UI cuối cùng. Với hàm thuần, không cần dựng DOM hay HTTP để kiểm tra tính nhất quán entity map.

### 17.1. Dữ liệu test và invariant checker

~~~ts
const P42: Product = {
  id: 'P42',
  name: 'Sách RxJS',
  priceCents: 12000,
  revision: 7
};

const P41: Product = {
  id: 'P41',
  name: 'Sách Angular',
  priceCents: 15000,
  revision: 5
};

function readyWithP42(): ProductsState {
  const seeded = productsAdapter.addOne(
    P42,
    initialProductsState
  );
  return {
    ...seeded,
    details: { kind: 'ready', productId: 'P42' }
  };
}

function productStateInvariantErrors(
  state: ProductsState
): string[] {
  const errors: string[] = [];
  const ids = new Set(state.ids.map(id => String(id)));

  for (const rawId of state.ids) {
    const id = String(rawId);
    const entity = state.entities[id];
    if (!entity || entity.id !== id) {
      errors.push('ids/entities mismatch: ' + id);
    }
  }

  for (const [key, entity] of Object.entries(state.entities)) {
    if (entity && (!ids.has(key) || entity.id !== key)) {
      errors.push('entities/ids mismatch: ' + key);
    }
  }

  if (state.details.kind === 'ready' &&
      !state.entities[state.details.productId]) {
    errors.push('ready points to missing entity');
  }

  for (const [id, revision] of Object.entries(
    state.tombstones
  )) {
    if (state.entities[id]) {
      errors.push('tombstoned entity still active: ' + id);
    }
    if (!validNonnegativeRevision(revision)) {
      errors.push('invalid tombstone revision: ' + id);
    }
  }

  return errors;
}
~~~

Hàm này kiểm tra tập invariant **đã được phát biểu trong bài**, không phải schema validator tổng quát. Không gọi nó trên raw JSON chưa parse.

### 17.2. Xóa đã xác nhận cập nhật cả entity, view và tombstone

~~~ts
describe('productsReducer deletion', () => {
  it('không để ready(P42) sau khi DELETE được xác nhận', () => {
    const before = readyWithP42();
    expect(productStateInvariantErrors(before)).toEqual([]);

    const pending = productsReducer(before,
      productDeleteRequested({
        productId: 'P42',
        operationId: 'D1'
      })
    );

    expect(pending.deletion.kind).toBe('deleting');
    expect(pending.entities['P42']).toEqual(P42);
    expect(pending.details.kind).toBe('ready');

    const confirmed = productsReducer(pending,
      productDeleteSucceeded({
        productId: 'P42',
        operationId: 'D1',
        revision: 8
      })
    );

    expect(confirmed.entities['P42']).toBeUndefined();
    expect(confirmed.ids).not.toContain('P42');
    expect(confirmed.details).toEqual({
      kind: 'missing',
      productId: 'P42',
      reason: 'deleted'
    });
    expect(confirmed.deletion).toEqual({ kind: 'idle' });
    expect(confirmed.tombstones['P42']).toBe(8);
    expect(productStateInvariantErrors(confirmed)).toEqual([]);

    // Reducer không mutate snapshot cũ.
    expect(before.entities['P42']).toEqual(P42);
    expect(before.details.kind).toBe('ready');
  });
});
~~~

Đây là test cốt lõi: **một event xác nhận xóa** tạo state nhất quán, không cần dispatch tiếp một action `Clear Selected Product`.

### 17.3. Server push trong lúc GET đang chờ

~~~ts
it('push xóa trước GET: GET cũ không hồi sinh entity', () => {
  const loading = productsReducer(
    initialProductsState,
    productRouteOpened({
      productId: 'P42',
      requestId: 'R1'
    })
  );

  const deleted = productsReducer(
    loading,
    productRemovedFromServer({
      productId: 'P42',
      revision: 8
    })
  );

  expect(deleted.details.kind).toBe('missing');
  expect(deleted.tombstones['P42']).toBe(8);

  const late = productsReducer(
    deleted,
    productLoadSucceeded({
      requestId: 'R1',
      product: P42
    })
  );

  expect(late).toBe(deleted);
  expect(late.entities['P42']).toBeUndefined();
  expect(productStateInvariantErrors(late)).toEqual([]);
});
~~~

Test giả lập một result action đến muộn **ngoài pipeline Effect đã được hủy**. Nó chứng minh reducer có thể bảo vệ Store ngay cả khi sự kiện cũ xuất hiện.

### 17.4. Route khác không bị thay đổi do entity không liên quan bị xóa

~~~ts
it('xóa P42 không làm màn hình P41 trở thành missing', () => {
  const seeded = productsAdapter.addMany(
    [P41, P42],
    initialProductsState
  );
  const before: ProductsState = {
    ...seeded,
    details: { kind: 'ready', productId: 'P41' }
  };

  const after = productsReducer(
    before,
    productRemovedFromServer({
      productId: 'P42',
      revision: 8
    })
  );

  expect(after.details).toEqual({
    kind: 'ready',
    productId: 'P41'
  });
  expect(after.entities['P41']).toEqual(P41);
  expect(after.entities['P42']).toBeUndefined();
  expect(productStateInvariantErrors(after)).toEqual([]);
});
~~~

### 17.5. Tombstone ngăn route mở lại và result cũ

~~~ts
it('mở lại ID đã tombstone không được tự coi là loading', () => {
  const deleted = applyConfirmedRemoval(
    readyWithP42(),
    'P42',
    8
  );

  const reopened = productsReducer(
    deleted,
    productRouteOpened({
      productId: 'P42',
      requestId: 'R-new'
    })
  );

  expect(reopened.details).toEqual({
    kind: 'missing',
    productId: 'P42',
    reason: 'deleted'
  });

  const stale = productsReducer(
    reopened,
    productLoadSucceeded({
      requestId: 'R-new',
      product: P42
    })
  );

  expect(stale).toBe(reopened);
  expect(stale.entities['P42']).toBeUndefined();
});
~~~

### 17.6. Result delete sai operation ID bị bỏ

~~~ts
it('Delete Succeeded từ operation cũ không xóa entity', () => {
  const before = productsReducer(
    readyWithP42(),
    productDeleteRequested({
      productId: 'P42',
      operationId: 'D2'
    })
  );

  const stale = productsReducer(before,
    productDeleteSucceeded({
      productId: 'P42',
      operationId: 'D1',
      revision: 8
    })
  );

  expect(stale).toBe(before);
  expect(stale.entities['P42']).toBeDefined();
  expect(stale.deletion.kind).toBe('deleting');
});
~~~

Sự kiện result có đúng `productId` nhưng **sai operationId** vẫn không đủ để chấp nhận. Điều này quan trọng khi retry, replay hoặc nhiều người dùng cùng tác động lên một entity.

### 17.7. Revision lùi, trùng và cập nhật mới

~~~ts
it('từ chối confirmed-removal revision cũ', () => {
  const before = readyWithP42(); // entity revision7

  const old = productsReducer(before,
    productRemovedFromServer({
      productId: 'P42',
      revision: 6
    })
  );
  expect(old).toBe(before);

  const confirmed = productsReducer(before,
    productRemovedFromServer({
      productId: 'P42',
      revision: 8
    })
  );
  expect(confirmed.entities['P42']).toBeUndefined();

  const duplicate = productsReducer(confirmed,
    productRemovedFromServer({
      productId: 'P42',
      revision: 8
    })
  );
  expect(duplicate).toBe(confirmed);
  expect(productStateInvariantErrors(confirmed)).toEqual([]);
});
~~~

Không chỉ kiểm tra revision âm/dương; phải so sánh revision với **bằng chứng gần nhất** của entity và tombstone.

### 17.8. Unknown outcome giữ entity và chặn command mới

~~~ts
it('DELETE timeout không được biến thành đã xóa', () => {
  const pending = productsReducer(
    readyWithP42(),
    productDeleteRequested({
      productId: 'P42',
      operationId: 'D1'
    })
  );

  const unknown = productsReducer(pending,
    productDeleteUnconfirmed({
      productId: 'P42',
      operationId: 'D1'
    })
  );

  expect(unknown.deletion.kind).toBe('unconfirmed');
  expect(unknown.entities['P42']).toEqual(P42);
  expect(unknown.tombstones['P42']).toBeUndefined();

  const duplicate = productsReducer(unknown,
    productDeleteRequested({
      productId: 'P42',
      operationId: 'D2'
    })
  );
  expect(duplicate).toBe(unknown);
});
~~~

Đây là client-side policy. Để biết server đã xóa thật hay chưa, cần **API đối soát logical operation D1**; unit test không tự chứng minh trạng thái transaction backend.

### 17.9. Selector phòng thủ trước state bị corrupt

~~~ts
it('ViewModel không dereference product khi ready bị dangling', () => {
  const corrupt: ProductsState = {
    ...initialProductsState,
    details: { kind: 'ready', productId: 'P42' }
  };

  // Đây là state cố ý sai, chỉ dùng để kiểm tra fallback UI.
  expect(productStateInvariantErrors(corrupt))
    .toContain('ready points to missing entity');

  const vm = selectProductDetailsVm.projector(corrupt);
  expect(vm.kind).toBe('missing');
  expect(vm.product).toBeNull();
  expect(vm.canDelete).toBeFalse();
});
~~~

Selector fallback không thay invariant ở reducer. Nó chỉ giúp UI không crash khi một bug hoặc state hydration sai đã khiến Store chứa state không hợp lệ; test/reporter vẫn phải phát hiện nguồn vi phạm.

## 18. NgRx + HttpTestingController: kiểm tra request và race thật ở client

Unit reducer không chứng minh Effect có gửi hoặc hủy HTTP đúng. Tại integration boundary, dùng provider NgRx và Angular HTTP testing để kiểm tra đủ **action → reducer → Effect → HTTP → result action → reducer**.

### 18.1. Setup một Store và Effects cho mỗi test

~~~ts
import { provideHttpClient } from '@angular/common/http';
import {
  HttpTestingController,
  provideHttpClientTesting
} from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import { provideEffects } from '@ngrx/effects';
import { Store, provideStore } from '@ngrx/store';

function setupProductsTest(): {
  store: Store;
  httpMock: HttpTestingController;
} {
  TestBed.configureTestingModule({
    providers: [
      provideHttpClient(),
      provideHttpClientTesting(),
      provideStore({ products: productsReducer }),
      provideEffects(ProductsEffects)
    ]
  });

  return {
    store: TestBed.inject(Store),
    httpMock: TestBed.inject(HttpTestingController)
  };
}

function loadP42(
  store: Store,
  httpMock: HttpTestingController
): void {
  store.dispatch(productRouteOpened({
    productId: 'P42',
    requestId: 'R1'
  }));

  const request = httpMock.expectOne(
    '/api/products/P42'
  );
  expect(request.request.method).toBe('GET');
  request.flush(P42);
}
~~~

Mỗi test có TestBed riêng (test runner teardown theo cấu hình). `provideHttpClientTesting` đứng sau `provideHttpClient` để dùng test backend. API trong bài giả định đường dẫn `/api/products/:id`.

### 18.2. Xóa sau xác nhận: chưa xóa trước khi server ACK

~~~ts
it('chỉ removeOne sau DELETE confirmed revision', () => {
  const { store, httpMock } = setupProductsTest();
  const state = store.selectSignal(selectProductsState);

  loadP42(store, httpMock);
  expect(state().details.kind).toBe('ready');
  expect(state().entities['P42']).toEqual(P42);

  store.dispatch(productDeleteRequested({
    productId: 'P42',
    operationId: 'D1'
  }));

  const request = httpMock.expectOne(
    '/api/products/P42'
  );
  expect(request.request.method).toBe('DELETE');
  expect(request.request.headers.get('Idempotency-Key'))
    .toBe('D1');

  // Trong khi DELETE đang chạy, entity vẫn tồn tại.
  expect(state().entities['P42']).toEqual(P42);
  expect(state().deletion.kind).toBe('deleting');

  request.flush({ revision: 8 });

  const after = state();
  expect(after.entities['P42']).toBeUndefined();
  expect(after.tombstones['P42']).toBe(8);
  expect(after.details).toEqual({
    kind: 'missing',
    productId: 'P42',
    reason: 'deleted'
  });
  expect(after.deletion).toEqual({ kind: 'idle' });
  expect(productStateInvariantErrors(after)).toEqual([]);

  httpMock.verify();
});
~~~

Test xác nhận **một DELETE** và việc entity biến mất chỉ sau HTTP response hợp lệ; không có action `clearSelection` phụ cần dispatch.

### 18.3. Double-delete không tạo hai HTTP

~~~ts
it('operation D2 bị từ chối khi D1 đang deleting', () => {
  const { store, httpMock } = setupProductsTest();
  const state = store.selectSignal(selectProductsState);
  loadP42(store, httpMock);

  store.dispatch(productDeleteRequested({
    productId: 'P42',
    operationId: 'D1'
  }));
  const first = httpMock.expectOne('/api/products/P42');

  store.dispatch(productDeleteRequested({
    productId: 'P42',
    operationId: 'D2'
  }));

  // D2 không tạo thêm request ngoài first đã được expectOne.
  httpMock.expectNone(req =>
    req.method === 'DELETE' &&
    req.url === '/api/products/P42'
  );
  expect(state().deletion.kind).toBe('deleting');

  first.flush({ revision: 8 });
  expect(state().deletion.kind).toBe('idle');
  httpMock.verify();
});
~~~

Đây là kiểm tra **admission ở cả reducer và Effect**. `exhaustMap` đơn độc không đủ nếu reducer đã chuyển sang operation D2 trong khi Effect bỏ D2; ở ví dụ, `concatLatestFrom(selectDeletionState)` và reducer guard phải thống nhất.

### 18.4. DELETE timeout không được removeOne

~~~ts
it('lỗi mạng sau DELETE tạo unconfirmed, không tự xóa', () => {
  const { store, httpMock } = setupProductsTest();
  const state = store.selectSignal(selectProductsState);
  loadP42(store, httpMock);

  store.dispatch(productDeleteRequested({
    productId: 'P42',
    operationId: 'D1'
  }));
  const request = httpMock.expectOne('/api/products/P42');
  request.error(new ProgressEvent('error'));

  const unknown = state();
  expect(unknown.deletion).toEqual({
    kind: 'unconfirmed',
    productId: 'P42',
    operationId: 'D1'
  });
  expect(unknown.entities['P42']).toEqual(P42);
  expect(unknown.tombstones['P42']).toBeUndefined();

  store.dispatch(productDeleteRequested({
    productId: 'P42',
    operationId: 'D2'
  }));
  httpMock.expectNone(req =>
    req.method === 'DELETE' &&
    req.url === '/api/products/P42'
  );
  httpMock.verify();
});
~~~

Test chứng minh **client không tự retry operation mới**, chứ không chứng minh backend đã/không xóa P42. API đối soát phải trả lời câu hỏi đó.

### 18.5. Route đổi làm GET cũ bị hủy

~~~ts
it('mở P41 sau P42 hủy GET P42', () => {
  const { store, httpMock } = setupProductsTest();
  const state = store.selectSignal(selectProductsState);

  store.dispatch(productRouteOpened({
    productId: 'P42',
    requestId: 'R1'
  }));
  const oldRequest = httpMock.expectOne('/api/products/P42');

  store.dispatch(productRouteOpened({
    productId: 'P41',
    requestId: 'R2'
  }));
  const newRequest = httpMock.expectOne('/api/products/P41');

  expect(oldRequest.cancelled).toBeTrue();
  expect(state().details).toEqual({
    kind: 'loading',
    productId: 'P41',
    requestId: 'R2'
  });

  newRequest.flush(P41);
  expect(state().details).toEqual({
    kind: 'ready',
    productId: 'P41'
  });
  expect(state().entities['P42']).toBeUndefined();
  httpMock.verify({ ignoreCancelled: true });
});
~~~

`request.cancelled` xác nhận **subscription client GET P42** đã bị hủy. Nó không thay thế reducer guard với result từ các nguồn khác.

### 18.6. Push xóa trong lúc GET pending: guard đủ ngay cả khi chưa hủy GET

~~~ts
it('confirmed push không cho GET cũ upsert lại P42', () => {
  const { store, httpMock } = setupProductsTest();
  const state = store.selectSignal(selectProductsState);

  store.dispatch(productRouteOpened({
    productId: 'P42',
    requestId: 'R1'
  }));
  const oldGet = httpMock.expectOne('/api/products/P42');

  store.dispatch(productRemovedFromServer({
    productId: 'P42',
    revision: 8
  }));

  expect(state().details.kind).toBe('missing');
  expect(state().tombstones['P42']).toBe(8);

  // Effect mẫu nghe route-open/close, không nghe push,
  // nên GET vẫn có thể hoàn tất. Reducer phải chặn nó.
  expect(oldGet.cancelled).toBeFalse();
  oldGet.flush(P42); // Snapshot revision7, đã lỗi thời.

  expect(state().entities['P42']).toBeUndefined();
  expect(state().details.kind).toBe('missing');
  expect(productStateInvariantErrors(state())).toEqual([]);
  httpMock.verify();
});
~~~

Đây là chỗ cần phân biệt **an toàn state** với **tối ưu network**. Có thể mở rộng Effect để dừng GET khi nhận confirmed deletion đúng ID và revision, nhưng phải tránh hủy nhầm vì một event xóa **cũ hoặc của ID khác**. Dù có cancellation, reducer vẫn cần guard.

### 18.7. Route có tombstone không phát GET mới

~~~ts
it('route vào entity đã xóa không gọi GET theo cache policy', () => {
  const { store, httpMock } = setupProductsTest();
  const state = store.selectSignal(selectProductsState);

  store.dispatch(productRemovedFromServer({
    productId: 'P42',
    revision: 8
  }));
  store.dispatch(productRouteOpened({
    productId: 'P42',
    requestId: 'R-new'
  }));

  expect(state().details).toEqual({
    kind: 'missing',
    productId: 'P42',
    reason: 'deleted'
  });
  httpMock.expectNone('/api/products/P42');
  httpMock.verify();
});
~~~

Nếu sản phẩm hỗ trợ **restore cùng ID** và API cung cấp event restore hợp lệ, policy tombstone phải được thiết kế lại. Không dùng test này để mặc định mọi ID bị xóa không bao giờ xuất hiện trong bất cứ domain nào.

### 18.8. 404 và 403 tạo state khác nhau

~~~ts
it('GET 404 là missing; GET 403 là forbidden', () => {
  const { store, httpMock } = setupProductsTest();
  const details = store.selectSignal(selectDetailsView);

  store.dispatch(productRouteOpened({
    productId: 'Unknown',
    requestId: 'R1'
  }));
  httpMock.expectOne('/api/products/Unknown').flush(
    {},
    { status: 404, statusText: 'Not Found' }
  );
  expect(details()).toEqual({
    kind: 'missing',
    productId: 'Unknown',
    reason: 'not-found'
  });

  store.dispatch(productRouteOpened({
    productId: 'Restricted',
    requestId: 'R2'
  }));
  httpMock.expectOne('/api/products/Restricted').flush(
    {},
    { status: 403, statusText: 'Forbidden' }
  );
  expect(details()).toEqual({
    kind: 'forbidden',
    productId: 'Restricted'
  });

  httpMock.verify();
});
~~~

Không gộp 403 vào “đã bị xóa”; cũng không tự ghi tombstone revision từ một 404 không có metadata.

### 18.9. Action Opened không hợp lệ không được hủy GET hợp lệ

~~~ts
it('malformed route action không cancel request đang chạy', () => {
  const { store, httpMock } = setupProductsTest();
  const state = store.selectSignal(selectProductsState);

  store.dispatch(productRouteOpened({
    productId: 'P42',
    requestId: 'R1'
  }));
  const request = httpMock.expectOne('/api/products/P42');

  // Reducer từ chối; Effect cũng phải filter trước switchMap.
  store.dispatch(productRouteOpened({
    productId: '',
    requestId: ''
  }));

  expect(request.cancelled).toBeFalse();
  expect(state().details).toEqual({
    kind: 'loading',
    productId: 'P42',
    requestId: 'R1'
  });

  request.flush(P42);
  expect(state().details.kind).toBe('ready');
  httpMock.verify();
});
~~~

Đây là test về **admission và cancellation cùng lúc**. Nếu invalid action bị reducer bỏ qua nhưng vẫn đến `switchMap`, request R1 có thể bị unsubscribe và state kẹt ở loading. Việc lọc cùng policy trước flattening operator ngăn lỗi đó.

## 19. Marble test và chọn cấp kiểm thử

### 19.1. `switchMap` hủy GET P42 khi route chuyển P41

~~~ts
import { switchMap } from 'rxjs';
import { TestScheduler } from 'rxjs/testing';

it('route mới hủy GET của route cũ', () => {
  const scheduler = new TestScheduler((actual, expected) => {
    expect(actual).toEqual(expected);
  });

  scheduler.run(({
    hot, cold, expectObservable, expectSubscriptions
  }) => {
    const routeIds$ = hot('-a-b-----|', {
      a: 'P42',
      b: 'P41'
    });

    const getP42$ = cold('----x|', { x: 'old-P42' });
    const getP41$ = cold('--y|', { y: 'new-P41' });

    const results$ = routeIds$.pipe(
      switchMap(id => id === 'P42' ? getP42$ : getP41$)
    );

    expectObservable(results$).toBe('-----y---|', {
      y: 'new-P41'
    });
    expectSubscriptions(getP42$.subscriptions).toBe('-^-!');
    expectSubscriptions(getP41$.subscriptions).toBe('---^--!');
  });
});
~~~

P42 được subscribe ở frame 1; P41 đến ở frame 3 khiến P42 bị unsubscribe trước response dự kiến ở frame 5. P41 phát result ở frame 5. **Subscription history** chứng minh cancellation, không chỉ nhìn state cuối.

### 19.2. Đóng view cũng hủy inner GET

~~~ts
import { EMPTY, switchMap } from 'rxjs';
import { TestScheduler } from 'rxjs/testing';

it('close view hủy GET mà không tạo result giả', () => {
  const scheduler = new TestScheduler((actual, expected) => {
    expect(actual).toEqual(expected);
  });

  scheduler.run(({
    hot, cold, expectObservable, expectSubscriptions
  }) => {
    const events$ = hot('-a-c----|', {
      a: { kind: 'open' as const },
      c: { kind: 'close' as const }
    });
    const get$ = cold('----x|', { x: P42 });

    const results$ = events$.pipe(
      switchMap(event =>
        event.kind === 'close' ? EMPTY : get$
      )
    );

    expectObservable(results$).toBe('--------|');
    expectSubscriptions(get$.subscriptions).toBe('-^-!');
  });
});
~~~

`EMPTY` không phải “đã xóa” hay “không tìm thấy”; nó đơn giản nói **Effect này không phát result cho event close**. Reducer phải xử lý `productDetailsClosed` thành view idle trong cùng action.

### 19.3. Thêm property/model-style test cho transition sequence

~~~ts
it('sau mỗi event accepted, ready không được trỏ vào lỗ trống', () => {
  const sequence = [
    productRouteOpened({
      productId: 'P42',
      requestId: 'R1'
    }),
    productLoadSucceeded({
      requestId: 'R1',
      product: P42
    }),
    productDeleteRequested({
      productId: 'P42',
      operationId: 'D1'
    }),
    productRemovedFromServer({
      productId: 'P42',
      revision: 8
    }),
    productLoadSucceeded({
      requestId: 'R1',
      product: P42
    }),
    productDeleteSucceeded({
      productId: 'P42',
      operationId: 'D1',
      revision: 8
    })
  ];

  let state = initialProductsState;
  for (const action of sequence) {
    state = productsReducer(state, action);
    expect(productStateInvariantErrors(state)).toEqual([]);
  }

  expect(state.details.kind).toBe('missing');
  expect(state.entities['P42']).toBeUndefined();
});
~~~

Đây là một **trace deterministic**, không phải generator property-based hoàn chỉnh. Khi feature có thêm restore/multi-delete/reconnect, có thể sinh nhiều chuỗi event có chủ đích rồi kiểm tra invariant sau **mọi bước**, đặc biệt khi action bị từ chối.

### 19.4. Ma trận cấp test

| Hành vi cần chứng minh | Cấp test phù hợp |
| --- | --- |
| `ready ⇒ entity tồn tại` | Pure reducer/invariant unit |
| `removeOne` cập nhật ids/entities và details | Pure reducer |
| Selector không dereference undefined | Projector unit |
| Result GET sai requestId bị bỏ | Reducer unit |
| Tombstone chặn entity trở lại | Reducer/model trace |
| GET A bị hủy khi route B mở | TestScheduler subscriptions, HttpTestingController |
| DELETE chỉ được gửi nếu reducer nhận | NgRx + HttpTestingController |
| DELETE timeout không tự removeOne | NgRx + HttpTestingController |
| 404/403 render khác nhau | Reducer/HTTP + Angular TestBed |
| Browser URL vẫn là P42 khi missing | Router/Angular integration |
| Thay tenant phải hủy cache/source cũ | Feature/auth integration |
| Server có version, quyền, idempotency | Backend API/transaction integration |
| Cascade/soft delete có đúng contract | Backend domain integration |

### 19.5. Không dùng một loại test để chứng minh trách nhiệm nơi khác

- Test reducer không thể chứng minh HTTP đã bị hủy.
- Test `request.cancelled` không thể chứng minh DELETE đã rollback trên server.
- Test template hiển thị missing không chứng minh entity thật sự đã được evict ở mọi cache.
- Test backend trả 404 không chứng minh một result cũ từ client không upsert lại state.

Các cấp test được thiết kế bổ sung cho nhau, không nên thay thế lẫn nhau bằng ảnh chụp giao diện.

## 20. Anti-pattern khi entity bị xóa nhưng view vẫn tham chiếu

| Dấu hiệu | Vấn đề | Hướng xử lý |
| --- | --- | --- |
| `entities[selectedId]!.name` | Non-null assertion che crash runtime | Selector trả Product/null + template guard |
| `removeOne` mà giữ `details.ready(id)` | Dangling reference | Cập nhật view cùng transition |
| Xóa entity rồi chờ component khác dispatch Clear Selection | State trung gian mâu thuẫn | One reducer/aggregate owner |
| Route ID được coi là bằng chứng entity tồn tại | Deep link có thể stale | Loading/missing/forbidden view states |
| GET 404 luôn biến thành event Deleted | 404 có thể là permission/unknown ID | Phân loại theo API contract |
| DELETE Requested trực tiếp `removeOne` mà UX chọn confirmed delete | Báo xóa trước ACK | Deleting → Succeeded/Rejected/Unconfirmed |
| DELETE network error được coi là chắc chưa xóa | Server có thể đã commit | Unconfirmed + đối soát |
| Retry bằng operation ID mới sau timeout | Có thể double side effect | Idempotency/operation reconciliation |
| GET cũ `upsertOne` sau Delete ACK | Hồi sinh entity | Request ID + tombstone/revision |
| Push event revision cũ vẫn được áp dụng | Lùi state thời gian | Guard high-watermark/version |
| Coi timestamp client là revision server | Đồng hồ/ordering không đáng tin | Revision/generation theo contract |
| Clear tombstone bằng timer tùy ý | GET/replay cũ có thể hồi sinh | Lifecycle/version cleanup có chứng minh |
| ID được tái sử dụng âm thầm | Không phân biệt entity cũ và mới | Generation ID/restore event |
| WebSocket disconnect được coi là deleted | Transport khác domain | Connection state riêng |
| `switchMap` DELETE rồi coi unsubscribe là rollback | Server không chắc dừng | Operation/idempotency/concurrency policy |
| Dùng `exhaustMap` toàn cục cho nhiều entity độc lập | Bỏ lệnh xóa B khi A pending | Scope per entity/operation |
| Optimistic rollback mù `upsertOne(before)` | Hồi sinh entity server đã xóa mới hơn | Guard revision/tombstone/operation |
| Xóa CartLine/OrderLine lịch sử theo `removeOne` Product | Mất chứng cứ giao dịch | Snapshot lịch sử và policy domain |
| Cùng ID trong Store của hai tenants | Rò hoặc trộn dữ liệu | Partition/invalidate cache theo auth |
| 403 nhưng selectors khác còn đọc raw cached product | Nguy cơ lộ dữ liệu | Purge/invalidations có phạm vi |
| Dùng `asReadonly` rồi mutate nested object | Store/Signal không thấy update đúng | Immutable updates và single writer |
| Một writable Signal sao chép EntityState NgRx | Hai nguồn sự thật | `store.selectSignal`/computed read-only |
| Dùng `finalize` của GET/DELETE để phát Succeeded | Finalize chạy cả khi unsubscribe | Event thành công chỉ từ server evidence |
| Reducer gọi Router để redirect sau delete | Mất tính thuần | Effect/component/router coordinator |
| Effect chỉ lắng nghe route open, không có cancel policy | GET còn chạy sau close | Closed/route-exit event hoặc provider lifecycle |
| Component cũ dispatch Closed sau khi view mới mở | Reset nhầm màn mới | View session ID/route owner |
| Event raw từ socket dispatch thẳng vào Store | Payload không được xác thực | Runtime parser + identity/auth checks |
| Store xử lý xóa bằng nhiều setter actions | Cross-field invariant dễ hỏng | Confirmed domain event + one transition |
| Count lưu và decrement thủ công sau removeOne | Count có thể lệch | EntityAdapter selectTotal/selector |
| Chỉ kiểm tra happy-path xóa xong | Bỏ race, timeout, 404, permission | Unit + HTTP + marble + backend tests |

### 20.1. Ba câu hỏi trước khi dùng `removeOne`

1. **Nguồn nào khẳng định entity không còn active?** Backend ACK, server push authoritative, soft-delete field hay chỉ một click?
2. **Ai đang tham chiếu ID ấy và mỗi tham chiếu nghĩa gì?** Route intent, selection active, lịch sử giao dịch, form draft hay cache?
3. **Event nào có thể đến sau?** GET cũ, WebSocket update, DELETE response trùng, restore, tenant switch hoặc optimistic rollback?

Trả lời được ba câu hỏi này quan trọng hơn việc biết tên API của adapter.

## 21. Bài tập thực hành

Mỗi bài dưới đây **độc lập**, trừ các bước được chỉ rõ trong cùng một bài. Các mã P41/P42, revision và operation ID là dữ kiện của **bài đang xét**, không cộng dồn với bài trước. Giả định hợp đồng ví dụ ở mục 5: Product có revision nguyên không âm; confirmed deletion có revision mới hơn; tombstone chặn GET upsert; một ProductsState chỉ có một deletion operation active.

### 21.1. Bài A — Dangling reference cơ bản

Cho state ban đầu:

~~~ts
ids = ['P41', 'P42']
entities = {
  P41: { id: 'P41', name: 'Sách Angular', revision: 5 },
  P42: { id: 'P42', name: 'Sách RxJS', revision: 7 }
}
details = { kind: 'ready', productId: 'P42' }
tombstones = {}
deletion = { kind: 'idle' }
~~~

Sản phẩm P42 được server **xác nhận xóa ở revision 8** thông qua event push. Không có operation DELETE local.

**Yêu cầu:**

1. Tính `ids`, keys của `entities`, `details`, `tombstones` và `deletion` sau event.
2. `selectTotalProducts` là bao nhiêu?
3. Route browser vẫn là `/products/P42`; có bắt buộc chuyển route không?
4. Nêu hai invariant được giữ bằng cùng một transition.
5. Vì sao `entities['P42']!.name` không an toàn?

### 21.2. Bài B — Route đổi, hai GET đảo thứ tự

State ban đầu idle, chưa có tombstone. Timeline:

| Mốc | Event |
| --- | --- |
| t0 | `productRouteOpened(P42,R1)`, GET P42 pending |
| t1 | `productRouteOpened(P41,R2)`, GET P41 bắt đầu |
| t2 | GET P41 trả Product P41/revision5 |
| t3 | Một adapter khác dispatch `productLoadSucceeded(R1,P42/revision7)` |

**Yêu cầu:** GET nào bị unsubscribe khi t1? State details sau t0/t1/t2/t3? Reducer xử lý result t3 thế nào? Vì sao vẫn cần request ID khi đã có `switchMap`?

### 21.3. Bài C — Push xóa đến khi GET chưa hoàn tất

State ban đầu idle. Đầu tiên `productRouteOpened(P42,R1)` tạo GET P42 đang pending. Trước response HTTP, server push sự kiện:

~~~ts
productRemovedFromServer({
  productId: 'P42',
  revision: 8
});
~~~

Sau đó GET cũ trả:

~~~ts
productLoadSucceeded({
  requestId: 'R1',
  product: {
    id: 'P42',
    name: 'Sách RxJS',
    priceCents: 12000,
    revision: 7
  }
});
~~~

**Yêu cầu:**

1. State sau push là gì?
2. Có được `upsertOne` P42 từ GET không?
3. Theo **Effect mẫu mục 9**, push có tự unsubscribe GET đang chạy không?
4. Nếu người dùng mở lại route P42 sau push, có tạo GET mới không?
5. Nếu hệ thống cho restore P42, cần thay hợp đồng nào?

### 21.4. Bài D — Revision và tombstone

State ban đầu `ready(P42)`, Product P42/revision7, chưa tombstone. Các sự kiện **theo thứ tự**:

1. Server push `Product Removed P42/revision6`.
2. Server push `Product Removed P42/revision8`.
3. Server push `Product Removed P42/revision8` lần nữa.
4. Server push `Product Removed P42/revision9`.
5. Result `ProductLoadSucceeded(R-old,P42/revision7)` đến từ một request cũ.

**Yêu cầu:** chấp nhận hay bỏ từng event? Kết quả map/details/tombstone sau bước 5? Vì sao revision 9 có thể cập nhật tombstone mà không hồi sinh entity?

### 21.5. Bài E — DELETE timeout và response trễ

State có P42/revision7, details ready(P42), deletion idle. Timeline:

| Mốc | Event |
| --- | --- |
| t0 | `productDeleteRequested(P42,D1)` |
| t1 | HTTP DELETE D1 đã gửi nhưng client bị network error |
| t2 | User click Delete lần nữa: `productDeleteRequested(P42,D2)` |
| t3 | WebSocket xác nhận `Product Removed P42/revision8` |
| t4 | Response success D1/revision8 từ một đường khác đến muộn |

**Yêu cầu:** `deletion.kind`/entity/details sau mỗi mốc? Có bao nhiêu DELETE mới được phép khởi động từ hai clicks theo policy ví dụ? Có được tự retry bằng D2 ở t2 không? Vì sao server push t3 đủ để hoàn tất màn hình?

### 21.6. Bài F — Optimistic rollback có an toàn?

Một màn hình thử dùng optimistic delete:

~~~text
t0: Product P42/revision7 đang tồn tại
t1: optimistic Delete D1, UI tạm ẩn P42, giữ before(P42/rev7)
t2: WebSocket xác nhận P42 đã bị xóa/revision8
t3: DELETE D1 trả lỗi 409 cũ hoặc đến lệch thứ tự
t4: Code định rollback bằng upsertOne(before)
~~~

**Yêu cầu:** rollback tại t4 có được phép không? Invariant nào sẽ bị phá? Cần lưu những dữ liệu nào khi bắt đầu optimistic delete? Khi nào rollback có thể hợp lệ? Nếu HTTP timeout thay vì rejection chắc chắn, nên làm gì?

### 21.7. Bài G — 404, 403 và permission

Ba trường hợp **độc lập**:

- **G1:** GET P42 trả 404, API chưa cung cấp revision xóa.
- **G2:** GET P42 trả 403; trước đó cache client có P42.
- **G3:** DELETE P42 trả network timeout sau khi request gửi.

**Yêu cầu:** state/messaging phù hợp cho từng trường hợp; có tự tạo tombstone không; có nên giữ P42 cached cho UI khác không; backend còn chịu trách nhiệm gì?

### 21.8. Bài H — Cart và Order khi Product bị xóa

Product P42/revision7 bị server xác nhận xóa revision8. Ứng dụng có:

~~~ts
cartLine = {
  productId: 'P42',
  quantity: 2,
  productNameSnapshot: 'Sách RxJS',
  availability: 'available'
}

orderLine = {
  productId: 'P42',
  productNameAtPurchase: 'Sách RxJS',
  unitPriceCentsAtPurchase: 12000,
  quantity: 1
}
~~~

**Yêu cầu:** cartLine và orderLine nên thay đổi thế nào theo một policy có thể giải thích? Vì sao không đơn giản xóa mọi object có `productId='P42'`? Nếu cart dùng chỉ `productId` để render tên, phải thêm ranh giới an toàn nào?

### 21.9. Bài I — Nhiều entity và auth context

Một admin page có hai panes, đang xem P41 và P42. Người dùng nhấn DELETE cả hai gần như cùng lúc. Yêu cầu nghiệp vụ: hai operations **được phép chạy song song**, nhưng một product không được có hai DELETE in-flight; các products thuộc hai tenants khác nhau có thể trùng mã `P42`.

**Yêu cầu:**

1. Vì sao `DeletionState` đơn trong ví dụ không đủ?
2. `exhaustMap` toàn cục gây lỗi gì?
3. State nên key theo những trường nào?
4. Một event “P42 deleted” phải mang thêm context gì để không xóa nhầm tenant khác?
5. Nêu ba integration tests cần có.

### 21.10. Bài J — Thiết kế bộ kiểm thử

Hãy chọn mức test và assertion chính cho **mỗi** yêu cầu sau:

- Initial EntityState thỏa invariant.
- Confirmed deletion làm `ready(P42) → missing(P42)` và không còn entity.
- Server push P42 trong lúc GET P42 pending rồi GET cũ trở về.
- Route đổi P42→P41 hủy GET P42.
- Result DELETE sai operation ID không xóa entity.
- DELETE timeout chuyển unconfirmed, không tạo DELETE trùng.
- GET 404 và GET 403 không được gộp cùng nghĩa.
- Optimistic rollback không hồi sinh entity đã bị xóa ở revision mới hơn.
- Component template không crash khi entity bất ngờ mất.
- Backend bảo đảm revision/permission/idempotency/cascade.

Phân biệt **pure reducer**, **selector**, **Angular TestBed**, **HttpTestingController**, **TestScheduler** và **backend integration**. Giải thích vì sao chỉ chụp screenshot màn hình missing là chưa đủ.

## 22. Gợi ý đáp án và tự đối chiếu

### 22.1. Đáp án bài A — Xóa P42 khi đang selected

Sau event `Product Removed P42/revision8`:

~~~ts
ids = ['P41']
entities = { P41: /* Product P41/revision5 */ }
details = {
  kind: 'missing',
  productId: 'P42',
  reason: 'deleted'
}
tombstones = { P42: 8 }
deletion = { kind: 'idle' }
~~~

`selectTotalProducts=1`. URL vẫn có thể là `/products/P42`; browser đang giữ **ý định xem ID cũ**, không phải khẳng định entity còn tồn tại. UX có thể chọn hiển thị missing hoặc điều hướng.

Hai invariant: **ready chỉ khi entity tồn tại** và **confirmed deletion không để entity active + tombstone cùng ID**. `entities['P42']!.name` nguy hiểm vì non-null assertion không kiểm tra runtime; sẽ crash khi `entities['P42']===undefined`.

### 22.2. Đáp án bài B — GET theo route

| Mốc | HTTP | Details sau reducer |
| --- | --- | --- |
| t0 | GET P42/R1 bắt đầu | loading P42/R1 |
| t1 | `switchMap` unsubscribe P42; GET P41/R2 bắt đầu | loading P41/R2 |
| t2 | GET P41/R2 thành công | ready P41, entities có P41/rev5 |
| t3 | Result P42/R1 đến muộn từ nguồn khác | Vẫn ready P41, không upsert P42 |

Request ID giúp reducer nhận ra result không thuộc **lần mở hiện hành**, kể cả khi result được dispatch từ cache, replay hoặc adapter khác chứ không đi qua `switchMap` cũ. `switchMap` bảo vệ subscription của một pipeline; reducer guard bảo vệ **state trước mọi result action**.

### 22.3. Đáp án bài C — Push xóa trước GET

Sau push, state:

~~~ts
details = { kind: 'missing', productId: 'P42', reason: 'deleted' }
entities['P42'] = undefined
tombstones['P42'] = 8
~~~

GET R1 trả P42/revision7 **không được upsert** vì view không còn `loading(R1)`, đồng thời tombstone cho biết deletion revision8. Effect mẫu ở mục 9 **không** nghe push trong cancellation pipeline nên GET đang chạy có thể vẫn hoàn tất; đó là lý do test reducer guard bắt buộc.

Khi mở lại route P42, reducer nhìn tombstone và giữ `missing`, Effect admission guard không tạo GET mới. Nếu domain hỗ trợ restore P42, cần **restore event được xác thực**, revision/generation contract và explicit transition gỡ tombstone. Không tự upsert do GET cũ.

### 22.4. Đáp án bài D — Thứ tự revision

| Bước | Xử lý | State sau |
| --- | --- | --- |
| 1. Remove rev6 | Bỏ: revision cũ hơn Product rev7 | ready P42, entity rev7, chưa tombstone |
| 2. Remove rev8 | Chấp nhận | missing P42, entity bị xóa, tombstone8 |
| 3. Remove rev8 lặp | Bỏ: bằng tombstone hiện hành | Không đổi |
| 4. Remove rev9 | Chấp nhận revision mới | missing P42, entity vẫn vắng, tombstone9 |
| 5. Load result R-old/rev7 | Bỏ vì không còn active loading và đã có tombstone | Không đổi |

Revision9 có thể nâng high-watermark deletion mà không tạo entity mới. Trong ví dụ, một event xóa mới hơn **không phải event restore**. Nếu server có epoch/restore, model phải thêm generation hoặc event phù hợp.

### 22.5. Đáp án bài E — DELETE chưa rõ kết quả

| Mốc | `deletion` | Entity P42 | `details` |
| --- | --- | --- | --- |
| t0. D1 requested | deleting(D1) | Còn | ready P42 |
| t1. Network error | unconfirmed(D1) | Còn | ready P42; UI cần cảnh báo |
| t2. D2 requested | Giữ unconfirmed(D1); D2 bị từ chối | Còn | Không đổi |
| t3. Push confirmed rev8 | idle | Đã remove | missing P42/deleted |
| t4. D1 success đến muộn | Bỏ vì không còn active deleting(D1) | Vẫn vắng | missing P42 |

Theo policy có **1 HTTP DELETE** khởi động từ hai lần click: D1. Không tự retry D2 ở t2 vì server có thể đã commit D1. Push t3 là bằng chứng authoritative với revision8, đủ để xóa local entity, chuyển missing và kết thúc operation; response D1 lặp không làm thay đổi state.

### 22.6. Đáp án bài F — Optimistic rollback

Rollback tại t4 **không được phép**. Push t2 đã xác nhận xóa P42/revision8; `upsertOne(before(P42/rev7))` sẽ hồi sinh entity cũ, phá invariant tombstone và thứ tự revision.

Khi bắt đầu optimistic delete, cần giữ **entity snapshot, operation ID, expected/current revision, thông tin lựa chọn/vị trí cần phục hồi và policy quyền**. Rollback có thể hợp lệ khi backend **xác nhận từ chối trước commit**, operation vẫn còn active và **không có server event/revision mới hơn** chứng minh entity đã thay đổi/xóa.

Khi timeout, không khẳng định đã thất bại: giữ `unconfirmed` và đối soát. Optimistic UI có thể tiếp tục ẩn P42 trong lúc chờ, nhưng phải nói rõ “đang xác minh”, không tuyên bố xóa thành công.

### 22.7. Đáp án bài G — 404, 403, timeout

| Trường hợp | UI/state hợp lý | Tombstone / cache policy |
| --- | --- | --- |
| G1. GET 404 | missing/not-found hoặc thông điệp trung tính theo API | Không tự tạo tombstone server revision; nếu authoritative 404, cân nhắc invalidate cache |
| G2. GET 403 | forbidden, không render cached P42 | Purge/partition cached dữ liệu không còn được phép đọc; không suy “đã xóa” |
| G3. DELETE timeout | deletion=unconfirmed với operationId | Không tự removeOne và không retry bằng ID operation khác |

Backend phải kiểm tra quyền/tenant và invariant ghi, trả status theo hợp đồng, cung cấp revision/idempotency hoặc operation status nếu sản phẩm cần đối soát. Client không được dùng 404 như bằng chứng quyền hay DELETE timeout như bằng chứng server chưa commit.

### 22.8. Đáp án bài H — Cart vs Order

Với policy minh họa:

~~~ts
cartLineAfter = {
  productId: 'P42',
  quantity: 2,
  productNameSnapshot: 'Sách RxJS',
  availability: 'removed'
};

orderLineAfter = {
  productId: 'P42',
  productNameAtPurchase: 'Sách RxJS',
  unitPriceCentsAtPurchase: 12000,
  quantity: 1
};
~~~

Giỏ hàng giữ dòng để giải thích, nhưng không cho checkout P42 cho tới khi thay thế/xóa và server xác minh. OrderLine lịch sử vẫn giữ snapshot để bảo toàn giao dịch. Xóa mọi object chứa `productId='P42'` sẽ xóa cả dữ liệu lịch sử cần giữ.

Nếu cart chỉ có `productId` để render, selector phải xử lý `entities[id] === undefined` và hiện placeholder “Sản phẩm không còn khả dụng”, hoặc lưu snapshot tên/giá phù hợp. Không dùng `entities[id]!.name`.

### 22.9. Đáp án bài I — Multi-entity/multi-tenant

1. Một `DeletionState` duy nhất không thể giữ **hai operations active song song**, nên A pending làm B bị từ chối.
2. `exhaustMap` toàn stream bỏ DELETE B khi A pending dù hai entities độc lập.
3. Cần state keyed theo **tenantId + productId**, với active operation ID/version per key, và concurrency limit/guard tương ứng.
4. Event P42 deleted phải gắn với **tenant/auth context/generation và revision** từ nguồn được xác thực; key chỉ `P42` chưa đủ để phân biệt hai tenants.
5. Tests: A/B đồng thời tạo hai HTTP; A/A trùng bị chặn trong cùng key; event xóa P42 của tenant T1 không xóa P42 trong T2. Nên thêm test logout/auth switch hủy các request cũ và purge cache tương ứng.

Mấu chốt: một operator toàn cục không thể tự hiểu entity independence. Thiết kế **state và concurrency cùng scope** mới đúng.

### 22.10. Đáp án bài J — Ma trận kiểm thử

| Điều cần chứng minh | Mức test | Assertion cụ thể |
| --- | --- | --- |
| Initial normalized state | Pure invariant test | `ids=[]`, `entities={}`, details idle, no violations |
| Confirmed remove đang ready | Pure reducer | `removeOne`, details missing, tombstone8, invariant [] |
| Push trước GET | Pure model trace + NgRx/HTTP | Late load không upsert, màn hình không hồi sinh P42 |
| Route P42→P41 | Marble + HttpTestingController | P42 unsub/cancelled, P41 loaded |
| DELETE result sai operation ID | Pure reducer | Trả cùng state reference, P42 vẫn tồn tại |
| DELETE timeout | NgRx/HTTP | unconfirmed(D1), không remove, D2 không tạo HTTP |
| GET 404 vs 403 | NgRx/HTTP + ViewModel TestBed | Missing khác Forbidden, không tự tạo tombstone |
| Optimistic rollback sau confirmed rev8 | Pure transition/model test | Snapshot rev7 không upsert lại |
| Template entity mất giữa renders | Angular component TestBed | Không dereference undefined; fallback missing |
| Backend version/permission/idempotency | Backend integration/contract | Auth đúng, revision tăng, duplicate operation không gây ghi/cascade trùng |

Screenshot cuối chỉ cho thấy UI đang hiển thị một trạng thái. Nó không chứng minh HTTP cũ đã bị unsubscribe, không chứng minh reducer không cho event revision cũ ghi đè, không chứng minh operation D2 chưa được gửi, và không chứng minh backend thực hiện đúng transaction/idempotency. Cần **test theo từng ranh giới có quyền kiểm soát**.

## 23. Checklist review trước khi đưa entity deletion vào production

| Câu hỏi review | Dấu hiệu đạt |
| --- | --- |
| **Entity state chuẩn hóa chưa?** | `ids/entities` quản lý qua EntityAdapter hoặc một owner bất biến |
| **ID trong URL có bị coi là resolved entity không?** | Không; route intent khác entity đang tồn tại |
| **Khi nào view là ready?** | Chỉ khi entity hiện hành tồn tại và có thể hiển thị |
| **Entity biến mất khi ready thì sao?** | Cùng transition chuyển sang missing/fallback rõ ràng |
| **Có non-null assertion trong template/selector không?** | Không dereference mù `entities[id]!` |
| **Có phân biệt loading/missing/forbidden/error không?** | Union state và thông điệp đúng nguồn chứng cứ |
| **404 có thật sự nghĩa đã xóa không?** | Theo API contract; không tự tạo revision |
| **403 có cần purge cache không?** | Có policy invalidation cho dữ liệu không còn được phép truy cập |
| **Xóa là hard delete hay soft/archive?** | Chọn removeOne hoặc trạng thái archived đúng domain |
| **DELETE click có xóa entity ngay không?** | Chỉ nếu đã chọn optimistic strategy có rollback guard |
| **DELETE ACK có revision/version hợp lệ không?** | Kiểm tra trước khi removeOne/tombstone |
| **HTTP timeout được mô hình thế nào?** | Unconfirmed/unknown, không retry vô điều kiện |
| **Có logical operation ID không?** | Kết quả xóa chỉ cập nhật đúng operation đang active |
| **Dùng request ID cho GET chưa?** | Result cũ/sai màn hình không ghi đè |
| **Có tombstone hoặc version high-watermark không?** | Chặn GET/WebSocket event cũ làm hồi sinh entity |
| **GET trả revision mới hơn tombstone thì sao?** | Không tự restore nếu chưa có event/generation contract |
| **Tombstone được dọn khi nào?** | Dựa trên lifecycle/protocol, không timer tùy ý |
| **Server push event đã validate chưa?** | Schema, auth/tenant context, revision |
| **Push deletion lúc GET pending thì sao?** | View chuyển missing; late GET bị reducer từ chối |
| **Effect có hủy GET khi route đổi/đóng không?** | switchMap/close event hoặc provider lifecycle rõ |
| **Một component cũ có thể close view mới không?** | Có route/session guard hoặc owner điều phối đúng |
| **Một deletion event của P42 có làm thay P41 không?** | Chỉ entity/view đúng ID bị ảnh hưởng |
| **Có nhiều deletion operations song song không?** | State/concurrency theo key, không một exhaustMap toàn cục |
| **Có dùng cùng ID ở nhiều tenant không?** | Cache key và events bao gồm tenant/auth scope |
| **Xóa làm hỏng CartLine/OrderLine không?** | Domain policy giữ snapshot, mark unavailable hoặc cascade đúng hợp đồng |
| **Form draft đang chỉnh xử lý ra sao?** | Conflict/missing rõ, không mất nội dung một cách âm thầm |
| **Optimistic rollback có kiểm tra revision không?** | Không upsert snapshot cũ sau newer deletion |
| **Selectors có dẫn xuất count đúng không?** | Dùng EntityAdapter/selectors, không decrement thủ công |
| **Reducer có thuần và immutable không?** | Không HTTP/navigation/toast trong reducer |
| **API adapter có runtime validation không?** | Unknown JSON được parse trước action typed |
| **Root Effect khác component lifetime thế nào?** | Cleanup/cancellation được thiết kế theo owner |
| **Có test cùng state trước/sau khi event bị từ chối không?** | Same reference khi stale/wrong ID |
| **Có test HTTP cancellation không?** | TestScheduler subscriptions/HttpTestingController.cancelled |
| **Có test xóa trước khi GET trả không?** | Late result không hồi sinh entity |
| **Có backend version/idempotency/authorization tests không?** | Contract được enforce tại server |

### 23.1. Mẫu thiết kế ngắn cho pull request

~~~text
Feature: Product Details / Entity State
Owner: NgRx ProductsState (ids/entities + details + deletion + tombstones)
Entity key: productId (production multi-tenant: tenantId + productId)
Route policy: route ID là requested ID, không phải resolved entity
View invariant: details.ready(P) => entities[P] tồn tại
Delete strategy: confirmed delete, không optimistic ở bản đầu
Delete requested: giữ entity, deletion=deleting(operationId)
Delete acknowledged: revision từ server > entity/tombstone revision
Confirmed removal: removeOne + details missing + tombstone atomically
Unknown DELETE: unconfirmed(operationId); không retry mù
GET concurrency: switchMap theo route-open/close
GET result guard: requestId + productId + tombstone
Push event: validated source + revision; dùng cùng removal helper
Permissions: 403 => forbidden + cache invalidation policy
Cross-entity: cart unavailable; historical order snapshots retained
Restore: chưa hỗ trợ; cần explicit restore event + generation contract
Tests: pure invariant/reducer, selector fallback, route/HTTP cancel,
       DELETE count/ACK/unknown, late GET, auth, backend idempotency
Review trigger: thay API revision, soft-delete/restore hoặc multi-tenant scope
~~~

### 23.2. Cách đọc đúng một màn hình “không còn entity”

Khi người dùng mở một liên kết cũ, UI không nhất thiết phải chuyển hướng ngay. Một trải nghiệm tốt có thể:

1. Hiển thị lý do ở mức **được biết chắc chắn**: không tìm thấy, đã xóa theo ACK, hoặc không có quyền.
2. Không render thuộc tính Product bằng non-null assertion.
3. Cung cấp nút về danh sách hoặc mở lại dữ liệu khác.
4. Giữ bản nháp chưa lưu nếu policy cho phép, nhưng không gửi thao tác ghi vào ID đã biết không tồn tại.
5. Không nhầm timeout hay mất WebSocket với deletion thành công.

### 23.3. Bốn câu hỏi ghi nhớ

1. **Reference này mang ý nghĩa gì?** Route intent, selection active, dữ liệu lịch sử hay khóa ngoại nghiệp vụ?
2. **Ai xác nhận entity đã bị xóa?** Request user, server ACK, push đã xác minh hay chỉ một 404?
3. **Event cũ nào còn có thể đến?** GET, WebSocket, retry, rollback hoặc response operation cũ?
4. **Invariant nào phải đúng sau chuyển state?** Không ready khi thiếu entity; không stale resurrection; không ghi đè sai ID/revision; không làm mất dữ liệu lịch sử cần giữ.

**Kết luận:** Xóa một entity trong NgRx không chỉ là gọi `removeOne`. Mọi màn hình, route, selection và quan hệ đang giữ ID ấy cần một **ý nghĩa và chính sách chuyển trạng thái rõ ràng**. Dùng EntityAdapter để duy trì normalized map; dùng `DetailsView` để phân biệt requested ID với entity đã giải quyết; dùng reducer thuần cập nhật **entity + view + tombstone** trong cùng transition khi có xác nhận authoritative. Với công việc bất đồng bộ, `switchMap` giúp hủy GET của route cũ, request/operation IDs giúp chặn result sai bối cảnh, và revision/tombstone chặn GET hoặc push cũ làm thực thể đã xóa xuất hiện trở lại. DELETE timeout phải được đối soát, optimistic rollback phải xét revision, 404/403 phải được phân loại theo contract và dữ liệu lịch sử cần chính sách riêng. Pure tests, marble subscriptions, HttpTestingController và backend contract tests chứng minh **không chỉ thông báo “đã xóa” đúng, mà toàn bộ trạng thái liên quan vẫn nhất quán qua các race và lỗi thực tế**.












