# Xác định source of truth và ranh giới từng feature

Một hệ thống Angular ban đầu chỉ có trang danh sách sản phẩm, sau đó bổ sung giỏ hàng, đặt mua và quản lý phiên. Để giao diện “đỡ phải gọi API”, nhóm phát triển lưu cùng một danh sách sản phẩm trong `BehaviorSubject` của service, một `signal()` trong component và NgRx Store. Sau mỗi HTTP response, code đẩy dữ liệu qua cả ba nơi. Một ngày, người dùng chuyển tài khoản rồi thấy giá, giỏ hàng hoặc quyền của phiên trước; lúc debug, không ai trả lời được **nơi nào được phép quyết định giá trị cuối cùng**.

Đây không phải vấn đề lựa chọn “Signals hay NgRx cái nào tốt hơn”. Đây là vấn đề **source of truth** (nguồn sự thật), **quyền ghi**, **phạm vi tồn tại** và **ranh giới từng feature**.

Bài **“Xác định source of truth và ranh giới từng feature”** thuộc chương **Di trú và kiến trúc** của module `ANGULAR_REACTIVE_PROGRAMMING`. Module học cách tổ chức trạng thái và luồng sự kiện trong Angular với **Signals, RxJS và NgRx**, kết hợp dữ liệu đồng bộ/bất đồng bộ, kiểm soát đăng ký, hủy yêu cầu cũ và kiểm thử các chuyển đổi trạng thái. Vì vậy, chúng ta vừa thiết kế **ai sở hữu state**, vừa thiết kế **async flow, cancellation và kiểm thử tính nhất quán** khi chuyển kiến trúc từng bước.

**Nguyên tắc xuyên suốt:** Với mỗi **sự thật nghiệp vụ** ở một **phạm vi cụ thể**, hãy xác định **nguồn có thẩm quyền**, **điểm ghi hợp lệ**, **bản sao đọc**, **thời hạn hiệu lực** và **giao thức thay đổi**. Một source of truth rõ ràng không có nghĩa mọi state của ứng dụng phải đưa vào **một store duy nhất**.

## 1. Mục tiêu học tập

Sau bài, bạn có thể:

1. Phân biệt **server authority**, **client canonical state**, **read model/cache**, **draft** và **derived state**.
2. Lập bảng ownership cho từng trường dữ liệu, chỉ rõ **ai được ghi, ai chỉ đọc và khi nào dữ liệu hết hiệu lực**.
3. Xác định ranh giới Catalog, Cart, Checkout và Session từ **nghiệp vụ**, thay vì chia folder theo thư viện hay theo từng component.
4. Chọn Signals cục bộ, RxJS, NgRx Store/Effects hoặc SignalStore/ComponentStore theo **scope, lifecycle và nhu cầu trace**, không mặc định một giải pháp cho mọi feature.
5. Thiết kế luồng **intent → I/O → state transition → selectors/signals → UI** với async error/cancel rõ ràng.
6. Tránh hai writable stores cho cùng một fact; chỉ dùng **read-only projection/adapter tạm** trong di trú.
7. Ngăn kết quả bất đồng bộ lỗi thời bằng `requestId`, `tenantId` hoặc phiên bản dữ liệu phù hợp.
8. Thiết kế giao tiếp giữa features qua **public contract, IDs, commands/events và server APIs**, tránh đọc/ghi state riêng của nhau.
9. Lập kế hoạch di trú từng phần, có **invariants, feature flags, parity tests, rollback**.
10. Phân biệt cleanup component, route injector, Store feature và business session, không suy luận “rời URL là xóa toàn bộ state”.

## 2. Source of truth thực sự là gì?

Source of truth là **nơi có quyền quyết định giá trị nào được xem là đúng tại một thời điểm và phạm vi xác định**. Tùy fact, nguồn ấy có thể khác nhau:

- **Giá bán, số lượng tồn, trạng thái thanh toán:** backend/domain service thường có quyền quyết định; client chỉ giữ **snapshot** hoặc draft.
- **Text người dùng đang gõ trong một ô lọc:** local FormControl/Signal của view có quyền quyết định.
- **Giỏ hàng đã được server xác nhận:** backend có thẩm quyền; NgRx Store có thể lưu **snapshot được xác nhận** để render.
- **Bước đang mở của một wizard chưa submit:** feature-scoped state có thể là canonical client state.
- **Danh sách visible products:** kết quả **dẫn xuất** từ products + query, không cần một nguồn ghi mới.
- **Token/identity/permission:** nguồn tin cậy phải là server và hệ thống xác thực; client session chỉ giữ thông tin cần cho UX và **không cấp quyền thay backend**.

**Một fact có thể đi qua nhiều representations nhưng không nên có nhiều chủ thể cùng được phép ghi tùy ý.**

### 2.1. Năm khái niệm cần tách

| Khái niệm | Câu hỏi | Ví dụ |
|---|---|---|
| Authoritative source | Ai có quyền khẳng định fact nghiệp vụ? | Backend đặt hàng quyết định total cuối |
| Client owner | Ai ghi snapshot/draft hiện hành trên client? | NgRx Cart feature reducer |
| Read model | Ai dựng hình dạng thuận tiện cho UI? | `selectCartTotalLabel` hoặc `computed` |
| Transport/cache | Ai chuyển hoặc giữ kết quả để giảm request? | HttpClient, cache theo key |
| Derived value | Có thể tính lại từ state khác không? | `items.length`, số dòng visible |

Ví dụ `cartTotal` trong template có thể là `computed(() => cartLines().reduce(...))`, nhưng nếu backend áp coupon, thuế và giá theo thời điểm thì **total thanh toán hợp lệ cuối** vẫn phải được xác nhận từ server quote. Đừng dùng một derived number trên client làm bằng chứng đã được phép thu tiền.

### 2.2. Source of truth không phải từ đồng nghĩa với global singleton

Đối với `isModalOpen`, owner hợp lý là component. Đối với bộ lọc Catalog chỉ dùng trong route đó, owner có thể là route/page-scoped service. Đối với account identity, owner của **client snapshot** thường có phạm vi app session. Đối với order status, server là authority, còn read model trên client có thể được chia sẻ giữa Order Detail và Notifications.

**Sai lầm:** “Muốn single source of truth thì tất cả state phải vào root NgRx Store.” Điều đó thường làm tăng coupling, giữ state quá lâu, khiến UI-only interactions tạo action log không cần thiết và khó quản lý lifecycle.

## 3. Từ một dữ liệu đến bốn câu hỏi về ownership

Trước khi chọn thư viện, hãy điền cho mỗi fact:

1. **What:** giá trị chính xác là gì, dùng ở đâu, có thay đổi bởi server không?
2. **Who writes:** nguồn/command nào được phép thay nó; consumer nào chỉ đọc?
3. **Where and how long:** tồn tại theo component, route, feature, session hay persisted server?
4. **When invalid:** sự kiện nào khiến snapshot cũ không còn dùng được?

Mẫu inventory:

| Fact | Authoritative source | Client writer | Readers | Scope và invalidation |
|---|---|---|---|---|
| Catalog product name | Catalog API | Catalog reducer/feature state | List, detail, search | Theo tenant/locale; invalidated khi update |
| Product price/availability | Backend pricing/inventory | Server-result adapter ghi snapshot | Catalog, Cart preview | Theo quote/version; không tin client lúc checkout |
| Catalog keyword | User editing | Catalog page FilterState | Search intent, input | Component/route; reset theo UX |
| Visible product rows | Derived from products + filter | **Không có writer** | Catalog template | Recompute khi dependencies đổi |
| Cart lines đã xác nhận | Cart API | Cart feature reducer | Mini cart, Cart page, Checkout | User/session; invalidate trên logout |
| Quantity đang chỉnh | User draft | Row/FormControl hoặc Cart draft owner | Row UI | Chỉ trong edit session; commit bằng command |
| Checkout final payable | Checkout quote API | Checkout feature snapshot | Confirmation form | Theo quote ID/expiry; server revalidate |
| Session identity | Auth backend | Session client owner sau handshake | Guards, API adapter | Login/logout/token change |
| Spinner của nút Save | Command lifecycle | Local operation state hoặc feature owner | Button | Một thao tác; end/error/cancel |

Không được sao chép nguyên bảng cho mọi hệ thống: đây là **tình huống minh họa**, cần đổi theo domain. Điểm quan trọng là mỗi dòng có owner/write path và invalidation rõ ràng.

### 3.1. Dấu hiệu một fact chưa có source of truth

- Hai component đều gọi `setProducts(...)` trên hai writable signals độc lập.
- Service và reducer cùng được phép “sửa giỏ hàng” từ HTTP response.
- Một `effect` nghe Store rồi viết sang Signal, Signal đổi lại dispatch action, tạo vòng đồng bộ.
- Logout đã clear Store nhưng một root cache vẫn trả dữ liệu tenant cũ.
- Một request A tới muộn và ghi đè state B vì action thiếu correlation.
- Có hai nơi tính “total cuối” nhưng áp dụng các quy tắc làm tròn khác nhau.
- Một feature cần import reducer class hoặc private state của feature khác để thay đổi dữ liệu.

**Bước sửa đầu tiên:** chọn một writer hợp lệ cho từng fact và biến những nơi còn lại thành **consumers/derived views**, thay vì viết thêm code đồng bộ hai chiều.

## 4. Ranh giới feature dựa vào nghiệp vụ, không dựa vào folder

Feature boundary là nơi một nhóm use cases, state transitions và hợp đồng công khai có thể được phát triển/kiểm thử tương đối độc lập.

Tình huống Catalog–Cart–Checkout–Session:

```mermaid
flowchart LR
  UI["Angular Pages"] --> Catalog["Catalog feature"]
  UI --> Cart["Cart feature"]
  UI --> Checkout["Checkout feature"]
  UI --> Session["Session feature"]
  Catalog --> CatalogAPI["Catalog API"]
  Cart --> CartAPI["Cart API"]
  Checkout --> CheckoutAPI["Checkout/Quote API"]
  Session --> AuthAPI["Auth API"]
  Cart -. "productId + display snapshot" .-> Catalog
  Checkout -. "cartId/quote command" .-> Cart
  Session -. "session scope / reset event" .-> Catalog
  Session -. "session scope / reset event" .-> Cart
```

Sơ đồ thể hiện **dependency hợp đồng**, không có nghĩa Cart được import private reducer của Catalog hay Checkout có quyền tự sửa Cart Store.

### 4.1. Catalog sở hữu điều gì?

- Catalog products **được tải/cached để hiển thị**, query statuses, pagination/filter model nếu cần chia sẻ.
- Giao tiếp với Catalog API/Repository.
- Các selectors/read models phục vụ consumer.
- Invalidation khi locale/tenant/filter/catalog version đổi.

Không sở hữu **số lượng của giỏ hàng**, **chứng từ thanh toán** hoặc **user token**.

### 4.2. Cart sở hữu điều gì?

- Cart IDs/lines, update quantity commands, optimistic/pending/error state của Cart.
- Snapshot đã được Cart API xác nhận; authority của cart persistent ở backend nếu contract như vậy.
- Operation IDs, version hoặc ETag nếu cần chống conflict.
- Public query như `cartCount`, `cartLineIds`, không bắt consumer nắm shape private của reducer.

Cart không được tự tuyên bố product price của mình là giá cuối checkout, và không nên giữ bản `Product` đầy đủ chỉ vì cần render một tên.

### 4.3. Checkout sở hữu điều gì?

- Checkout form draft, quote ID, quote status, submit pending/error/success.
- Thời hạn quote và anti-double-submit policy.
- Giao tiếp với Checkout API; server xác nhận giá/khả dụng ở thời điểm đặt hàng.

Checkout **đọc cartId/danh sách line IDs** thông qua hợp đồng, nhưng không sửa private cart state. Nếu cần freeze cart/clear cart sau đặt hàng, dùng một **domain outcome event/command**, hoặc xử lý server canonical rồi Cart feature refresh/invalidate.

### 4.4. Session sở hữu điều gì?

- Identity/session snapshot cho UI, trạng thái auth đang kiểm tra, logout/login boundaries.
- App-level sự kiện `sessionChanged`/`loggedOut` cho các feature cần clear cache hoặc invalidate.
- Không tự đảm bảo authorization; server phải kiểm quyền trên mọi API call.

### 4.5. Trường hợp boundary không rõ

Một trang Products Detail có nút “Add to cart”. UI hiển thị products từ Catalog nhưng action “thêm giỏ” thuộc Cart:

```text
ProductsPage receives Product(id=P01)
     |
     +--> Catalog read API: tên/ảnh/availability snapshot
     |
     +--> Cart public command: addItem({productId:'P01', qty:1})
               |
               +--> Cart Effect/Repository -> Cart API
               +--> Cart reducer updates cart snapshot
```

Không tạo một `products[productId].inCartQty` riêng trong Catalog làm writable source thứ hai; nếu cần badge “đã thêm”, derive từ **Cart public selector** và Product ID.

## 5. Public contract giữa features

Trong kiến trúc có boundary, consumer được phép dùng **public API**, không được phụ thuộc vào chi tiết private của reducer/service. Public contract có thể là:

- **Queries/read models:** `cartCount`, `isInCart(productId)`, `currentTenantId`.
- **Commands/intents:** `addCartItem({productId,quantity})`, `refreshCatalog({query})`.
- **Domain events:** `cartConfirmed`, `checkoutSucceeded`, `sessionCleared`.
- **Identifiers và stable DTO types:** `ProductId`, `CartId`, `QuoteId`.
- **Policies được document:** owner, error outcome, stale/cancel/refresh, lifecycle.

### 5.1. Public API không nhất thiết là một facade vĩ đại

Một facade/service nhỏ có thể gom các thao tác đúng feature. Nhưng một `AppStateFacade` chứa `loadProducts`, `saveCart`, `login`, `pay` và `setModalOpen` thường chỉ che sự coupling, không tạo ranh giới thực.

Một contract gọn cho Cart:

```ts
// cart/public/cart-port.ts
import { Signal } from '@angular/core';

export interface CartLine {
  readonly productId: string;
  readonly quantity: number;
}

export interface CartSummary {
  readonly itemCount: number;
  readonly pending: boolean;
}

export interface CartPort {
  readonly summary: Signal<CartSummary>;
  addItem(productId: string, quantity: number): void;
  refresh(): void;
}
```

**Mục đích:** feature khác chỉ biết yêu cầu “thêm item” và đọc summary. Việc Cart bên dưới dùng Signals, NgRx Store, SignalStore hay HTTP thay thế **không buộc Catalog sửa private state**.

### 5.2. Khi nào nên đưa dependency vào public port?

Nếu Cart cần product description, có thể đọc từ **Catalog query port**. Nếu Checkout cần giá cuối, hãy gọi **Checkout quote API** có authority, không ép Cart/Catalog tự tính lại quy tắc backend.

Tránh circular dependencies:

```text
Catalog -> Cart -> Checkout -> Catalog  // warning: coupling vòng
```

Thay bằng **one-way dependencies**, hợp đồng event hoặc một application orchestrator chuyên quản lý use case “Submit Order” mà không làm mất owner của domain facts.

### 5.3. Events không thay thế contract consistency

`checkoutSucceeded` có thể khiến Cart invalidate/refetch snapshot. Nhưng **event arrive** không tự chứng minh server đã clear Cart; kiểm Cart API response/version hoặc fetch canonical state. Với distributed backend, event order/retry phải được xử lý rõ.

## 6. Chia state theo phạm vi tồn tại

Không chỉ hỏi “state có được dùng ở hai component không?”, mà hỏi **bao lâu nó còn đúng**.

| Scope | Ví dụ | Lựa chọn phù hợp | Rủi ro khi đặt quá rộng |
|---|---|---|---|
| Control/component | Input đang gõ, modal open | FormControl, `signal` | Root giữ data cũ của component |
| Page/route | Bộ lọc Catalog, paging draft | Route/component-provided service, SignalStore/ComponentStore | Reset sai khi navigation/reuse |
| Feature shared | Products snapshot, Cart operation state | Feature store/port, NgRx feature | Duplicate features hoặc key collision |
| App session | User/tenant identity, cart snapshot liên màn | Root/session store | Dữ liệu tenant cũ sau logout |
| Persisted backend | Order, inventory, payments | Server/API canonical, client snapshot | Client tự quyết định business rule |
| Derived | Badge count, filtered items, total label | `computed`/selector | Hai writable copies không nhất quán |

### 6.1. Scope của DI khác scope nghiệp vụ

Angular có `ElementInjector` cho component/directive providers và `EnvironmentInjector` cho application/route contexts. Provider ở component thường có instance theo component owner; provider tại root thường sống lâu hơn view. Nhưng **router injection scope không tự đồng nhất với “đang ở URL”**: tùy Router reuse/cleanup, route injector có thể tồn tại sau khi view không còn hiển thị.

Vì vậy:

- Chọn DI scope để xác định **lifetime của instance**.
- Chọn business owner để xác định **khi nào state còn hợp lệ**.
- Thiết kế event reset/invalidate/cancel cho trường hợp lifecycle không trùng nhau.
- Đừng giả định `provideState` ở route sẽ unregister NgRx feature ở mỗi lần user rời trang hoặc tự xóa dữ liệu business.

### 6.2. Một quy tắc thực tế

Dữ liệu không cần chia sẻ thì **bắt đầu ở scope nhỏ nhất có thể**, mở rộng khi có nhu cầu rõ. Một fact cần dùng trong nhiều routes chưa chắc phải về root: có thể expose qua một feature owner có lifetime xuyên các routes đó.

## 7. Phân biệt event, current state và derived state

Ba loại này thường bị lưu chung và tạo double writes:

| Loại | Ví dụ | Cách dùng |
|---|---|---|
| Event/intent | `searchClicked`, `addRequested`, `logout` | Dispatch/emit; không giả làm current snapshot |
| Current state | `selectedTenantId`, `cartLines`, `loading` | Một owner, read-only consumers |
| Derived state | `cartCount`, `visibleProducts`, `isBusy` | Tính bằng selector/computed; không có writer riêng |

Ví dụ:

```ts
import { computed, signal } from '@angular/core';

interface CartLine {
  readonly productId: string;
  readonly quantity: number;
}

const cartLines = signal<readonly CartLine[]>([]);
const cartCount = computed(() =>
  cartLines().reduce((sum, line) => sum + line.quantity, 0)
);
```

`cartCount` là **read model**, không cần một writable signal `cartCount.set(...)` khác. Nếu Cart backend có quy tắc loại bỏ items không còn bán, sau refresh cartLines sẽ phản ánh canonical snapshot; count tự cập nhật.

### 7.1. Một event không phải “bản sao của state”

`searchRequested({query:'A'})` nói rằng người dùng đã yêu cầu thao tác A, không đồng nghĩa results đã là A. Chỉ action success/canonical response mới đưa feature từ loading sang ready. UI có thể hiển thị query A + loading trong lúc chờ, nhưng không phát `searchSucceeded` từ component chỉ để giảm thời gian hiển thị spinner.

### 7.2. Derived không nên có side effects

Không gọi HTTP, dispatch hoặc sửa Signal bên trong `computed`/selector. Derived functions cần thuần, có thể tái tính/memoize/replay mà không kích hoạt lệnh nghiệp vụ mới.

## 8. Dấu hiệu feature boundary đang bị rò rỉ

Một vài mùi kiến trúc xuất hiện khi dự án lớn lên:

```ts
// Catalog biết private Cart reducer shape:
const cartQuantity = this.store.selectSignal(
  (state: AppState) =>
    state.cartInternal.linesByProduct['P01']?.quantity
);

// Checkout tự đổi Cart state của feature khác:
this.store.dispatch(cartInternalStateReplaced({
  lines: []
}));

// Root UI service sở hữu mọi thứ:
this.globalState.setProducts(...);
this.globalState.setCart(...);
this.globalState.setPayment(...);
```

Các đoạn này chỉ là **anti-pattern**. Khi Cart đổi representation (array → entity map, server quote snapshot), Catalog và Checkout sẽ hỏng.

Thay bằng:

```ts
// Public selectors/commands do Cart feature xuất:
readonly cartCount = this.cartPort.summary;

add(): void {
  this.cartPort.addItem('P01', 1);
}
```

Feature public API có thể dùng `Store.selectSignal` bên trong, nhưng consumer không cần biết feature key hay reducer layout.

### 8.1. Ranh giới tốt không xóa mọi dependency

Catalog UI vẫn cần Cart command để hiển thị nút Add. Vấn đề là **hướng dependency** và **mức độ ổn định hợp đồng**, không phải cố làm features không hề giao tiếp.

### 8.2. Tự kiểm bằng câu hỏi thay đổi

“Nếu Cart đổi từ NgRx Store sang SignalStore, Catalog và Checkout cần sửa những file nào?” Nếu câu trả lời là hàng chục components truy cập `state.cartInternal`, boundary quá lỏng. Nếu chỉ adapter của Cart port đổi, boundary tốt hơn.

## 9. Chọn công cụ quản lý state sau khi đã xác định owner

| Nhu cầu | Công cụ có thể phù hợp | Lưu ý |
|---|---|---|
| Input, modal, tab trong component | `signal`, `computed`, FormControl | Tránh root store cho UI-only state |
| Page draft có nhiều thao tác | Component-provided service, SignalStore/ComponentStore | Chọn provider scope có chủ ý |
| HTTP theo ID/query | RxJS `switchMap` + `toSignal` hoặc Store Effect | Source async, cancellation rõ |
| Feature shared across routes | NgRx feature hoặc feature-scoped state service | Có một writer, hợp đồng public |
| Actions cần trace/replay/debug | NgRx Store + Effects | Không chuyển mọi click nhỏ thành action nếu không cần |
| Server business facts | Backend/API | Client giữ snapshot/draft, không tự là authority |
| Derived values | `computed`, NgRx selectors | Không cần writable source |

Không có quy tắc “dùng NgRx mới là kiến trúc tốt”. Một Cart được chia sẻ giữa nhiều màn hình thường đáng có feature owner rõ ràng; một tooltip chỉ thuộc row thì local Signal là hợp lý.

### 9.1. Một feature có thể dùng nhiều cơ chế, không có nhiều writers cho cùng fact

Catalog có thể gồm:

- Local `CatalogFilters` giữ **draft query**.
- NgRx Catalog feature giữ **snapshot kết quả đã tải**.
- `CatalogApi` là adapter nói chuyện với backend authority.
- Selectors, `computed`, `selectSignal` là **read-only projection**.
- RxJS quản lý request/cancellation, không tự là một Store.

Hai facts “text đang gõ” và “query của snapshot đã tải” được phép có owner khác nhau. Ngược lại, hai writable `products` arrays được chỉnh độc lập là dấu hiệu duplicate truth.

## 10. Thiết kế luồng Catalog: từ draft tới canonical snapshot

```mermaid
flowchart TD
  A["User edits query"] --> B["CatalogFilters: local writable Signal"]
  B -->|Nhấn Search| C["catalogLoadRequested(query, tenantId, requestId)"]
  D["SessionScope: tenantId read-only"] --> C
  C --> E["Catalog reducer: loading"]
  C --> F["Catalog Effect: switchMap"]
  F --> G["Catalog API: HttpClient"]
  G --> H["Success/Failed action"]
  H --> E
  E --> I["Catalog Store selector / selectSignal"]
  I --> J["CatalogPage OnPush view"]
  K["Reset / Logout"] --> E
  K --> F
```

Ownership:

- `queryDraft` là current input value từ user → **local FilterState** ghi.
- `query` trong Catalog state là query **đã được gửi/đang hiển thị** → **reducer** ghi.
- `items` là **client snapshot** từ Catalog API → **reducer** ghi.
- `tenantId` là session snapshot → **Session feature** ghi.
- `loading/error` là lifecycle của request → **Catalog reducer** ghi.
- `visibleCount` = `items.length` → derived, **không có writer**.

Nếu UI search-on-type thay vì nút Search, có thể gắn query change với RxJS async flow khác. Vẫn cần phân biệt draft và snapshot, đặc biệt khi nguồn server trả sau nhiều trăm mili giây.

## 11. Local owner bằng Signals: chỉ giữ draft

```ts
// catalog-filters.state.ts
import { Injectable, computed, signal } from '@angular/core';

@Injectable()
export class CatalogFilters {
  private readonly _queryDraft = signal('');
  readonly queryDraft = this._queryDraft.asReadonly();

  readonly normalizedQuery = computed(() =>
    this._queryDraft().trim()
  );

  readonly canSearch = computed(() =>
    this.normalizedQuery().length >= 2
  );

  editQuery(value: string): void {
    this._queryDraft.set(value);
  }

  clear(): void {
    this._queryDraft.set('');
  }
}
```

`_queryDraft` là writer duy nhất. `asReadonly` không cho consumers `set/update` trực tiếp; với objects thì nó **không deep-freeze** nested data. `computed` không gọi HTTP hoặc dispatch action. Class chưa có `providedIn:'root'`, nên chính component/route sẽ quyết định scope.

### 11.1. Test thuần không cần TestBed

```ts
// catalog-filters.state.spec.ts
import { CatalogFilters } from './catalog-filters.state';

it('query draft và derived state là hai vai trò', () => {
  const filters = new CatalogFilters();

  expect(filters.queryDraft()).toBe('');
  expect(filters.canSearch()).toBeFalse();

  filters.editQuery('  ng  ');
  expect(filters.queryDraft()).toBe('  ng  ');
  expect(filters.normalizedQuery()).toBe('ng');
  expect(filters.canSearch()).toBeTrue();

  filters.clear();
  expect(filters.canSearch()).toBeFalse();
});
```

Một module có thể thay local Signals thành SignalStore/ComponentStore khi logic phức tạp hơn, nhưng **không chuyển writer ra root chỉ vì đổi thư viện**.

## 12. Catalog API: adapter của server authority

```ts
// catalog-api.ts
import { Injectable, inject } from '@angular/core';
import { HttpClient } from '@angular/common/http';
import { Observable } from 'rxjs';

export interface Product {
  readonly id: string;
  readonly name: string;
  readonly listedPrice: number;
}

@Injectable({ providedIn: 'root' })
export class CatalogApi {
  private readonly http = inject(HttpClient);

  search(
    tenantId: string,
    query: string
  ): Observable<readonly Product[]> {
    return this.http.get<readonly Product[]>(
      '/api/tenants/' +
      encodeURIComponent(tenantId) +
      '/products',
      { params: { q: query } }
    );
  }
}
```

Một `Product` từ API là **snapshot**. `listedPrice` chỉ là **giá hiển thị**, không phải payable amount được Checkout xác nhận. Backend phải kiểm quyền truy cập của caller đối với `tenantId` trong URL; client truyền ID không cấp quyền.

### 12.1. Adapter được phép làm gì?

- Map/validate DTO và chuẩn hóa lỗi.
- Mở request, quản lý retry/cancellation tại ranh giới phù hợp.
- Có cache nếu contract cho phép và xác định đủ **tenant, query, filter, page, version**.
- Expose Observable/Promise theo hợp đồng, không tự tạo thêm writable Store bản sao.

Adapter không nên tự giữ `BehaviorSubject<Product[]>` writable trong khi NgRx reducer cũng giữ và ghi cùng một mảng, trừ khi một bản được định nghĩa rõ là **read-only projection** với owner duy nhất.

### 12.2. Source of truth và cache invalidation

Cache có thể đúng nếu:

- Key bao gồm scope quyền truy cập, query, pagination/sort/locale khi ảnh hưởng kết quả.
- TTL/refresh/invalidation được quyết định theo nghiệp vụ.
- Logout/đổi tenant xóa hoặc cô lập entries.
- Response muộn được guard theo request/session identity.
- Cache owner không giữ vô hạn dữ liệu lớn.

`shareReplay` giúp chia sẻ Observable trong một phạm vi, nhưng không tự giải quyết **key, TTL, quyền truy cập, invalidation**. Không đo mỗi số GET rồi cho rằng cache đúng.

## 13. NgRx Catalog feature: reducer là writer client duy nhất

Để giữ được action trace và read models dùng xuyên nhiều components, ta đặt **snapshot Catalog** vào một NgRx feature. Component không được mutate trực tiếp items, còn API chỉ trả result.

### 13.1. Typed actions

```ts
// catalog.actions.ts
import { createAction, props } from '@ngrx/store';
import { Product } from './catalog-api';

export const catalogLoadRequested = createAction(
  '[Catalog Page] Load Requested',
  props<{
    tenantId: string;
    query: string;
    requestId: string;
  }>()
);

export const catalogLoadSucceeded = createAction(
  '[Catalog API] Load Succeeded',
  props<{
    tenantId: string;
    query: string;
    requestId: string;
    items: readonly Product[];
  }>()
);

export const catalogLoadFailed = createAction(
  '[Catalog API] Load Failed',
  props<{
    tenantId: string;
    query: string;
    requestId: string;
    message: string;
  }>()
);

export const catalogReset = createAction('[Catalog] Reset');
```

`requestId` được tạo **trước dispatch**, không được tạo bằng random/time trong reducer. `catalogReset` là sự kiện làm snapshot mất hiệu lực, chẳng hạn khi logout/đổi tenant hoặc khi màn hình có chính sách reset.

### 13.2. State machine và guard

```ts
// catalog.feature.ts
import { createFeature, createReducer, on } from '@ngrx/store';
import { Product } from './catalog-api';
import {
  catalogLoadRequested, catalogLoadSucceeded,
  catalogLoadFailed, catalogReset
} from './catalog.actions';

export type CatalogPhase = 'idle' | 'loading' | 'ready' | 'error';

export interface CatalogState {
  readonly phase: CatalogPhase;
  readonly tenantId: string | null;
  readonly query: string;
  readonly activeRequestId: string | null;
  readonly items: readonly Product[];
  readonly message: string | null;
}

export const initialCatalogState: CatalogState = {
  phase: 'idle',
  tenantId: null,
  query: '',
  activeRequestId: null,
  items: [],
  message: null
};

function canCommit(
  state: CatalogState,
  tenantId: string,
  query: string,
  requestId: string
): boolean {
  return state.phase === 'loading' &&
    state.tenantId === tenantId &&
    state.query === query &&
    state.activeRequestId === requestId;
}

export const catalogFeature = createFeature({
  name: 'catalog',
  reducer: createReducer(
    initialCatalogState,

    on(catalogLoadRequested, (
      _state, { tenantId, query, requestId }
    ): CatalogState => ({
      phase: 'loading',
      tenantId,
      query,
      activeRequestId: requestId,
      items: [],
      message: null
    })),

    on(catalogLoadSucceeded, (
      state, { tenantId, query, requestId, items }
    ): CatalogState =>
      canCommit(state, tenantId, query, requestId)
        ? {
            ...state,
            phase: 'ready',
            activeRequestId: null,
            items: [...items],
            message: null
          }
        : state
    ),

    on(catalogLoadFailed, (
      state, { tenantId, query, requestId, message }
    ): CatalogState =>
      canCommit(state, tenantId, query, requestId)
        ? {
            ...state,
            phase: 'error',
            activeRequestId: null,
            items: [],
            message
          }
        : state
    ),

    on(catalogReset, (): CatalogState => ({
      ...initialCatalogState
    }))
  )
});
```

Reducer chỉ nhận action, tính state mới, không gọi HTTP và không sửa `Product` cũ. Với một action stale, `return state` giữ reference hiện hành, không làm selectors recompute vô ích.

### 13.3. Guard cần bảo vệ điều gì?

```text
t0  Tenant A -> Load('chair', request A1)
t1  Logout -> Reset
t2  Tenant B -> Load('chair', request B2)
t3  Outcome(A1) đến muộn

Expected: Store vẫn phản ánh request B2, không nhận items A1.
```

`tenantId + query + requestId` là guard minh họa cho một panel. Nếu app có nhiều tabs, ID bị tái sử dụng qua sessions hoặc nhiều requests song song trên nhiều keys, cần thêm `sessionGeneration` hoặc per-key state. **Guard client không thay thế backend access control.**

### 13.4. Server authority vẫn giữ nguyên

Reducer có quyền quyết định **snapshot nào được render trên client**. Nó không có quyền “tự công bố” số lượng tồn hay giá thanh toán đúng hơn backend. `items` là bản sao đọc có kiểm soát; khi server có thay đổi, feature invalidate/refetch hoặc merge theo version policy.

## 14. Effect: I/O một nơi, cancellation có chính sách

```ts
// catalog.effects.ts
import { Injectable, inject } from '@angular/core';
import { Actions, createEffect, ofType } from '@ngrx/effects';
import {
  catchError, defer, map, of, switchMap, takeUntil
} from 'rxjs';
import {
  catalogLoadRequested, catalogLoadSucceeded,
  catalogLoadFailed, catalogReset
} from './catalog.actions';
import { CatalogApi } from './catalog-api';

@Injectable()
export class CatalogEffects {
  private readonly actions$ = inject(Actions);
  private readonly api = inject(CatalogApi);

  readonly load$ = createEffect(() =>
    this.actions$.pipe(
      ofType(catalogLoadRequested),
      switchMap(({ tenantId, query, requestId }) =>
        defer(() => this.api.search(tenantId, query)).pipe(
          map(items => catalogLoadSucceeded({
            tenantId, query, requestId, items
          })),
          catchError(() => of(catalogLoadFailed({
            tenantId, query, requestId,
            message: 'Không thể tải danh mục.'
          }))),
          takeUntil(this.actions$.pipe(
            ofType(catalogReset)
          ))
        )
      )
    )
  );
}
```

**Đường đi:**

1. `catalogLoadRequested` làm reducer cập nhật loading.
2. Effect tạo HTTP **cold Observable** trong `switchMap`.
3. Request mới đến → unsubscribe request cũ; phù hợp một vùng tìm kiếm **latest wins**.
4. Request trả kết quả → `catalogLoadSucceeded` → reducer guard → ready.
5. Request lỗi → inner `catchError` phát Failed; outer Actions vẫn nhận request mới.
6. `catalogReset` hủy inner hiện hành và reducer đưa state về idle.
7. Response/outcome khác nguồn tới muộn vẫn bị reducer guard từ chối.

### 14.1. Đừng đặt hủy ở outer Actions stream

```ts
// Sai nếu muốn sau Reset vẫn tiếp tục tìm được:
this.actions$.pipe(
  takeUntil(this.actions$.pipe(ofType(catalogReset))),
  // Sau Reset, toàn bộ Effect có thể kết thúc.
);
```

Ở ví dụ đúng, `takeUntil` chỉ ở **inner HTTP**. Test phải có case “Reset → request mới → success” để phát hiện Effect bị kết thúc sai.

### 14.2. Chọn concurrency theo nghiệp vụ

| Trường hợp | Operator có thể phù hợp | Điều phải kiểm |
|---|---|---|
| Một ô Search latest result | `switchMap` | A bị hủy khi B đến |
| Nhiều GET độc lập theo entity | `mergeMap` + per-key guard | B không hủy A không liên quan |
| Lệnh cần xử lý tuần tự | `concatMap` | Queue không mất thứ tự |
| Submit không nhận double-click | `exhaustMap` | UI biết request mới bị bỏ |
| POST ghi tiền/đặt mua | Không suy từ operator | Server idempotency, commit/reconcile |

`unsubscribe` của client không chứng minh server rollback. Khi mutation có thể commit trước khi HTTP bị hủy, cần operation ID, version check, outcome reconciliation theo domain.

## 15. Angular provider scope và component chỉ đọc Store

### 15.1. Root Store, Catalog feature theo route

```ts
// app.config.ts
import { ApplicationConfig } from '@angular/core';
import { provideRouter } from '@angular/router';
import { provideHttpClient } from '@angular/common/http';
import { provideStore } from '@ngrx/store';
import { routes } from './app.routes';

export const appConfig: ApplicationConfig = {
  providers: [
    provideRouter(routes),
    provideHttpClient(),
    provideStore()
  ]
};
```

```ts
// app.routes.ts
import { Routes } from '@angular/router';
import { provideState } from '@ngrx/store';
import { provideEffects } from '@ngrx/effects';
import { catalogFeature } from './catalog/catalog.feature';
import { CatalogEffects } from './catalog/catalog.effects';

export const routes: Routes = [
  {
    path: 'catalog',
    providers: [
      provideState(catalogFeature),
      provideEffects(CatalogEffects)
    ],
    loadComponent: () =>
      import('./catalog/catalog.page')
        .then(m => m.CatalogPage)
  }
];
```

`provideStore()` tạo root Store. `provideState`/`provideEffects` đăng ký feature/effect theo route provider. **Điều này không đồng nghĩa reducer sẽ unregister ngay mỗi khi rời URL**; router có thể giữ route `EnvironmentInjector` tùy reuse/cleanup policy. Khi business state phải reset lúc đổi tenant/rời view, hãy dispatch event clear/cancel có chủ đích.

### 15.2. Session snapshot và ID source

```ts
// session-scope.ts
import { Injectable, signal } from '@angular/core';

@Injectable({ providedIn: 'root' })
export class SessionScope {
  private readonly _tenantId = signal<string | null>(null);
  readonly tenantId = this._tenantId.asReadonly();

  // Chỉ application auth orchestrator được dùng sau handshake.
  applyAuthenticatedSession(tenantId: string): void {
    this._tenantId.set(tenantId);
  }

  clearAfterLogout(): void {
    this._tenantId.set(null);
  }
}

@Injectable({ providedIn: 'root' })
export class RequestIds {
  private sequence = 0;

  next(): string {
    this.sequence += 1;
    return 'catalog-' + this.sequence;
  }
}
```

`SessionScope` chỉ là **client snapshot của identity**. Server vẫn phải xác thực user/tenant. Một counter local được dùng để giải thích correlation; ứng dụng nhiều phiên/tabs có thể cần scope ID rộng hơn hoặc `sessionGeneration`. Không dùng requestId như một token bảo mật.

### 15.3. Catalog component: hai facts, hai owners, không duplicate

```ts
// catalog.page.ts
import {
  ChangeDetectionStrategy, Component, inject
} from '@angular/core';
import { Store } from '@ngrx/store';
import { CatalogFilters } from './catalog-filters.state';
import { catalogFeature } from './catalog.feature';
import { catalogLoadRequested } from './catalog.actions';
import { RequestIds, SessionScope } from '../session-scope';

@Component({
  selector: 'app-catalog',
  standalone: true,
  providers: [CatalogFilters],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <label>
      Từ khóa
      <input [value]="filters.queryDraft()"
             (input)="edit($event)" />
    </label>

    <button (click)="search()"
            [disabled]="!filters.canSearch()">
      Tìm sản phẩm
    </button>

    @if (catalog(); as vm) {
      @switch (vm.phase) {
        @case ('idle') { <p>Chưa tìm kiếm</p> }
        @case ('loading') { <p>Đang tìm {{ vm.query }}</p> }
        @case ('error') {
          <p role="alert">{{ vm.message }}</p>
        }
        @case ('ready') {
          <p>Kết quả cho: {{ vm.query }}</p>
          <ul>
            @for (p of vm.items; track p.id) {
              <li>{{ p.name }}</li>
            }
          </ul>
        }
      }
    }
  `
})
export class CatalogPage {
  private readonly store = inject(Store);
  private readonly session = inject(SessionScope);
  private readonly ids = inject(RequestIds);

  readonly filters = inject(CatalogFilters);
  readonly catalog = this.store.selectSignal(
    catalogFeature.selectCatalogState
  );

  edit(event: Event): void {
    const input = event.target as HTMLInputElement | null;
    this.filters.editQuery(input?.value ?? '');
  }

  search(): void {
    const query = this.filters.normalizedQuery();
    const tenantId = this.session.tenantId();

    if (!tenantId || !this.filters.canSearch()) {
      return;
    }

    this.store.dispatch(catalogLoadRequested({
      tenantId,
      query,
      requestId: this.ids.next()
    }));
  }
}
```

- `CatalogFilters` là owner của **text đang gõ**.
- NgRx reducer là writer cho **snapshot đang/đã tải**.
- `SessionScope` cung cấp client session snapshot.
- `CatalogApi` vận chuyển tới backend có thẩm quyền.
- Component không subscribe HTTP thủ công và không copy `catalog.items` vào writable Signal khác.

### 15.4. Nút Add to Cart dùng public command

```ts
// Trong component đã inject CartPort bằng token/provider hợp lệ:
addToCart(productId: string): void {
  this.cartPort.addItem(productId, 1);
}
```

Cart giữ cart lines; Catalog chỉ gửi product ID. Không sửa `CatalogState` để gắn `inCartQuantity` như một nguồn ghi mới. Nếu cần badge “đã thêm”, derive từ Cart public read model.

## 16. Không phải mọi dữ liệu trùng giá trị đều là duplicate source of truth

Ví dụ:

```text
Catalog: Product(P01).nameCurrent = "Ghế gỗ 2026"
Order: OrderLine(P01).nameAtPurchase = "Ghế gỗ 2025"
```

Hai strings ban đầu có thể giống nhưng là **hai facts khác nhau theo thời điểm**. Order history cần snapshot lịch sử; không nên lấy tên mới nhất từ Catalog rồi tự đổi hóa đơn cũ.

Ngược lại, mini-cart badge và Cart page cùng hiển thị `cartCount` **của cùng giỏ hiện hành** thì không nên giữ hai writable counts. Cả hai đọc một Cart owner hoặc derived selector.

### 16.1. Read-only denormalized snapshot vẫn hợp lệ

Để tránh N+1 calls, Cart có thể giữ tên/ảnh sản phẩm dạng snapshot đọc, với quy định:

- Snapshot không phải dữ liệu canonical của Catalog.
- Có key/scope/version/expiry hoặc invalidation tương thích.
- Chỉ Cart owner cập nhật cache của Cart; consumer khác không tự ghi.
- Không dùng snapshot giá đó thay cho Checkout quote có thẩm quyền.

Single source of truth **không cấm cache**. Nó cấm nhiều **nguồn quyết định giá trị nghiệp vụ** mâu thuẫn mà không có protocol đồng bộ.

### 16.2. Normalize theo access pattern, không phải sở thích

NgRx Entity `ids/entities` hợp lý khi update entity thường xuyên, lookup theo ID và nhiều features cần read models. Nhưng chuyển một array 10 items thành normalized structure chỉ để “chuẩn kiến trúc” có thể làm code phức tạp hơn mà không có lợi ích. Hãy đo số entities, update patterns, cần sharing và invalidation trước.

## 17. Phân biệt ba kiểu nhất quán trước khi di trú

Khi nói “state phải nhất quán”, cần làm rõ nhất quán ở đâu:

| Kiểu nhất quán | Ví dụ | Quyền quyết định |
|---|---|---|
| **UI local** | Query draft và nút Search enabled | Local FilterState |
| **Client read model** | Catalog list phản ánh response hợp lệ mới nhất | NgRx reducer/request guard |
| **Backend domain** | Product availability, final price, Order confirmation | Backend/API có thẩm quyền |

Một UI có thể nhất quán với **snapshot cuối cùng đã tải** mà snapshot ấy vẫn stale so với backend. Khi cần quyết định trả tiền/giữ chỗ, phải yêu cầu backend kiểm tra lại, không chỉ dựa vào giá trị đã cache trong Store.

### 17.1. Eventual consistency trong client không đồng nghĩa data corruption

Ví dụ Cart badge cập nhật sau Cart API xác nhận, còn Catalog chưa refresh. Hai features có thể hiển thị các snapshots ở **thời điểm khác nhau**, nhưng vẫn đúng nếu contract:

- Cart là source-of-truth client cho **cart lines đã xác nhận**.
- Catalog là snapshot đọc của **product listings**.
- Checkout lấy **quote mới** từ server trước commit.
- Một event thay đổi product có thể invalidate Catalog cache, không viết trực tiếp vào private Catalog Store từ Cart.

Bị lỗi khi **cùng một fact** có hai writers không điều phối hoặc UI không nêu rõ đang hiển thị dữ liệu stale.

### 17.2. Khi cần strong consistency

Nếu business yêu cầu số lượng giữ chỗ chính xác tại thời điểm Submit, chỉ có server transaction/version/lock tương ứng mới xác nhận được. NgRx reducer/Signal là công cụ tổ chức client state, **không** cung cấp distributed transaction.

### 17.3. Concurrency được xử lý theo fact

- Search result: **latest query wins**, `switchMap` + `requestId`.
- Cart update: có thể gửi command theo line và server version; một update quan trọng không được tự mất vì click mới.
- Checkout payment: command với idempotency key và trạng thái “outcome unknown” khi network bị ngắt; không tự retry tạo thanh toán kép.
- Session change: invalidate cache/results theo tenant/session generation và hủy công việc không còn quyền commit.

Đừng áp `switchMap` cho mọi command chỉ vì nó hủy request thừa.

## 18. Giao tiếp feature nào cần event, feature nào cần query?

Tình huống Checkout thành công, Cart cần refresh còn Notifications cần cập nhật badge.

### 18.1. Query qua public read contract

Catalog muốn biết user đã có item P01 trong Cart:

```ts
// Consumer chỉ đọc hợp đồng công khai:
const inCart = computed(() =>
  cartPort.hasProduct('P01')()
);
```

Ví dụ giả định `hasProduct(id)` trả `Signal<boolean>` đã được Cart port định nghĩa. Không import `cartFeature.selectCartInternalState` hoặc truy cập `state.cartInternal.entities` từ Catalog.

Nếu không cần derived computation bổ sung, dùng Signal read trực tiếp; không thêm `computed` một cách máy móc.

### 18.2. Command qua public action/method

```ts
addToCart(productId: string): void {
  this.cartPort.addItem(productId, 1);
}
```

Intent này không tự chứng minh Cart đã được lưu. Cart owner đổi trạng thái pending, gọi API, nhận success/error rồi cập nhật snapshot.

### 18.3. Domain outcome event cho workflow liên feature

Sau `checkoutSucceeded({orderId,cartId})`, Cart owner có thể invalidate/refetch cart. Nhưng event là **thông báo outcome**, không tự thay thế backend canonical snapshot.

```text
Checkout sends Submit(cartId, idempotencyKey)
  |
  Checkout API confirms orderId
  |
  Checkout emits checkoutSucceeded(orderId, cartId)
  |
  Cart listens -> invalidates/refetches canonical cart
  |
  Notifications listens -> refreshes unread/orders
```

Không yêu cầu Checkout import Cart private reducer để `setLines([])` rồi coi như backend đã xóa giỏ.

### 18.4. Đừng xây “event bus cho mọi thứ”

Một input trong Catalog không nhất thiết broadcast toàn app. Dùng events/NgRx Actions cho **facts hoặc intents có ý nghĩa chia sẻ**, không biến mọi field setter thành domain event. Số lượng events quá lớn khiến tracing khó hơn và làm mờ boundary.

## 19. Migration anti-pattern: hai hệ thống cùng ghi một fact

Một dự án legacy có:

```ts
// Legacy owner:
class LegacyCatalogService {
  private readonly productsSubject =
    new BehaviorSubject<readonly Product[]>([]);

  readonly products$ = this.productsSubject.asObservable();

  replaceProducts(items: readonly Product[]): void {
    this.productsSubject.next(items);
  }
}
```

Khi di trú, nhóm viết thêm:

```ts
// SAI: hai writers có quyền cập nhật cùng canonical client fact.
const storeProducts = signal<readonly Product[]>([]);

legacy.products$.subscribe(items => storeProducts.set(items));

effect(() => {
  legacy.replaceProducts(storeProducts());
});
```

Vòng `legacy → Signal → legacy` không có rõ writer, có thể gây emission lặp, loops, tốn CPU, và khác biệt khi các updates đến gần nhau.

### 19.1. Ba tiêu chí để xác nhận chỉ còn một writer

1. Một operation **chỉ được gọi một điểm vào** (command/API).
2. Mọi consumers khác chỉ đọc **projection** (Observable/Signal/selector).
3. Có một policy duy nhất cho **error, reset, cache invalidation và concurrency**.

Nếu một phép cập nhật phải chạy `legacy.replaceProducts` **và** `store.dispatch(productsReplaced)` trong cùng handler để “giữ hai nơi đồng bộ”, phải coi đó là giai đoạn migration rủi ro và nhanh chóng xóa dual-write, không xem là kiến trúc đích.

### 19.2. Dual read tạm thời khác dual write

Trong giai đoạn chuyển đổi có thể **đọc hai representations để so sánh** (parity check), nhưng chỉ một representation được phép quyết định UI/command outcome.

```text
Canonical writer -> Snapshot owner -> Old read adapter
                            \----> New read selector
                                   |
                         Parity comparison (read-only)
```

Bản “shadow” để so sánh không được dispatch các mutations ngược vào owner. Chênh lệch cần được log an toàn và phân tích, **không tự sửa cả hai hướng**.

### 19.3. Khi phải tạm đồng bộ vì ràng buộc hệ thống

Nếu legacy code không thể chuyển hết consumer ngay, chọn **một chiều**: owner mới → adapter đọc cũ, hoặc owner cũ → adapter đọc mới. Ghi rõ hạn sử dụng, số consumers còn lại và điều kiện xóa. Đừng để migration adapter trở thành service root tồn tại vĩnh viễn.

## 20. Adapter giúp di trú mà không nhân đôi source of truth

Giả sử **Catalog reducer đã trở thành owner client**. Một component legacy còn dùng Observable có thể đọc từ Store qua adapter:

```ts
// legacy-catalog-read.adapter.ts
import { Injectable, inject } from '@angular/core';
import { Store } from '@ngrx/store';
import { Observable } from 'rxjs';
import { catalogFeature } from './catalog.feature';
import { Product } from './catalog-api';

@Injectable()
export class LegacyCatalogReadAdapter {
  private readonly store = inject(Store);

  readonly products$: Observable<readonly Product[]> =
    this.store.select(catalogFeature.selectItems);
}
```

Legacy consumer được cấp `products$: Observable<readonly Product[]>` như cũ, nhưng **không có `next` hay `replaceProducts`** để sửa Store. Thành phần mới có thể dùng `store.selectSignal(catalogFeature.selectItems)`. Cả hai **đọc cùng một owner**.

### 20.1. Tại sao không return `BehaviorSubject` public?

`BehaviorSubject` vừa là Observable **vừa có `next`**. Expose nguyên Subject cho consumers sẽ cho họ quyền ghi. Expose `Observable` qua `asObservable()` hoặc selector giúp giảm khả năng vi phạm ownership (dù type-level readonly không thay thế runtime immutability).

### 20.2. Khi owner vẫn là legacy service

Ở giai đoạn đầu, **chưa phải** feature Store mới là writer:

```ts
// Adapter read-only từ LegacyService -> Signal.
import { Injectable, inject } from '@angular/core';
import { toSignal } from '@angular/core/rxjs-interop';
import { LegacyCatalogService } from './legacy-catalog.service';

@Injectable()
export class LegacyCatalogReadBridge {
  private readonly legacy = inject(LegacyCatalogService);

  readonly products = toSignal(this.legacy.products$, {
    initialValue: [] as readonly Product[]
  });
}
```

Ở đây legacy service còn là owner; Bridge chỉ là **read projection**. Lưu ý:

- `toSignal` subscribe ngay khi Bridge được tạo; cleanup theo Bridge injector owner.
- Nếu `products$` chắc chắn đồng bộ (BehaviorSubject có current value), có thể cân nhắc `requireSync:true` thay `initialValue`, nhưng test contract trước.
- `[]` fallback có thể làm UI nhầm “chưa tải” với “server trả rỗng”; cần state union nếu UX yêu cầu.
- Bridge không gọi `legacy.replaceProducts` theo Signal và không tự dispatch vào Store.

**Cutover** là lúc chuyển writer từ legacy sang Store **tại một ranh giới có chủ đích**, không phải “cả hai cùng ghi cho chắc”.

### 20.3. Đừng lặp `toSignal`/`toObservable` trong getter

`toSignal` subscribe eager; tạo nó trong template/getter có thể nhân subscriptions. Chuyển đổi một lần ở provider owner thích hợp, expose read-only Signal/Observable cho consumers. Nếu source là Store, thường dùng `store.selectSignal` trực tiếp thay bridge không cần thiết.

## 21. Các giai đoạn migration an toàn

Một **strangler migration** thay dần features/consumer, nhưng mỗi fact có **mốc chuyển quyền ghi rõ ràng**.

| Giai đoạn | Hành động | Invariant giữ nguyên | Cửa rollback |
|---|---|---|---|
| M0. Baseline | Kiểm state inventory, routes, subscribers, mutation paths | Không có tính năng bị đổi | Chưa sửa kiến trúc |
| M1. Đóng hợp đồng | Định nghĩa Catalog/Cart public ports, action/event names, DTOs | Hành vi cũ giữ nguyên | Consumers dùng port cũ |
| M2. Bọc legacy | Legacy vẫn owner, adapters chỉ đọc | Một writer duy nhất | Bỏ adapter mới |
| M3. Thêm Store mới “shadow read” | So sánh read models, không commit mutations | Legacy vẫn authority client | Tắt shadow |
| M4. Cutover theo fact | Chuyển write path vào Store/Effect, gỡ setter legacy | Chỉ **một** write path active | Feature flag/routing được kiểm |
| M5. Chuyển consumers | Old read adapter dựa vào owner mới, UI dùng selectors | UI cùng ngữ nghĩa | Quay về adapter nếu cần |
| M6. Xóa legacy | Gỡ subscriptions/subjects/setters không còn dùng | Không còn duplicated source | Rollback theo kế hoạch release |
| M7. Chuẩn hóa | Tests, tracing, perf, docs, deprecations | Correctness, no leaks, no regressions | Revert riêng một feature |

### 21.1. Cutover theo fact, không bắt buộc theo toàn bộ app

Có thể chuyển **Catalog products snapshot** sang NgRx nhưng vẫn giữ **Checkout form draft** ở Reactive Forms. Không cần “migrating 100% Signals to NgRx” trong một PR. Ngược lại, không chuyển cùng một Cart lines fact sang nửa Store nửa Signal ở runtime mà cả hai vẫn writable.

### 21.2. Data migration khác code migration

Nếu legacy state nằm trong localStorage, IndexedDB hoặc persisted Store, cần xem:

- Schema version và backward-compatible deserialization.
- Tenant/user scoping và thời gian tồn tại dữ liệu.
- Cách xử lý dữ liệu cũ/missing fields/invalid JSON.
- Cơ chế clear trên logout.
- Có được phép khôi phục dữ liệu nhạy cảm từ local cache không.
- Nếu server có authority, local persisted snapshot chỉ nên là cache/draft theo contract.

Không lấy object cũ từ storage rồi mặc định đó là backend truth. Với giá, inventory, quyền, payment, server phải revalidate.

### 21.3. Feature flag phải quyết định **một** write path

Sai:

```ts
if (flag.newStore) {
  store.dispatch(catalogLoadRequested(...));
}
legacy.loadAndReplace(...); // vẫn chạy ở mọi trường hợp!
```

Đúng về cấu trúc:

```ts
if (flag.newCatalogOwner) {
  newCatalogPort.refresh(query);
} else {
  legacyCatalogPort.refresh(query);
}
```

Cả hai ports có cùng public contract nhưng **chỉ một** owner xử lý command trong phiên. Nếu cần shadow read, source shadow không được tự gửi mutation/network trùng lặp có side effects.

### 21.4. Rollback không nên khôi phục dữ liệu client cũ trái quyền

Nếu bật flag cũ sau khi logout/đổi tenant, không được lấy lại persisted snapshot của tenant trước. Rollback code path phải đi cùng session/cache invalidation. Khi di trú order/cart còn pending, cần cơ chế reconcile với server để không phát lại command gây duplicate.

## 22. Định nghĩa migration acceptance bằng hành vi, không bằng số file

Một PR chỉ “đã thay BehaviorSubject bằng Signal” chưa đủ chứng minh tiến độ kiến trúc. Tiêu chí tốt hơn:

- Mỗi fact trong inventory có đúng **một active writer**.
- UI hiện đúng data owner trong cold/warm navigation.
- Search A→B bỏ outcome cũ; HTTP A được cancel theo policy.
- Retry sau lỗi vẫn chạy; Store không kẹt loading.
- Checkout server vẫn quyết định final quote.
- Logout/tenant change invalidate đúng scopes.
- Không tăng HTTP calls/subscriptions ngoài ý muốn.
- Legacy read adapter không expose mutable Subject.
- Consumer không import private reducer shape của feature khác.
- Có test và telemetry để rollback một feature độc lập.

### 22.1. Quan sát thực tế nên đo gì?

| Chỉ số | Vì sao |
|---|---|
| Số active owners/writers cho mỗi fact | Phát hiện dual-write |
| Số GET/query hoặc command | Phát hiện duplicate subscriptions |
| Stale response accepted | Chứng minh request guard |
| Error→retry success rate | Chứng minh outer Effect còn sống |
| Time-to-correct-result p50/p95 | Tránh migration làm UI chậm |
| Active subscriptions sau route leave | Phát hiện lifecycle leak |
| Cache hit theo tenant/key | Ngăn cross-tenant result reuse |
| Legacy consumers còn lại | Theo dõi thời điểm xóa bridge |
| Action timeline từ NgRx DevTools | Debug các transitions |
| Error/report sampling không lộ PII | Quan sát production an toàn |

Không dùng `console.log` raw query, response body, token hoặc thông tin khách hàng chỉ để so sánh cũ/mới. Dùng correlation ID/semantic milestone và dữ liệu đã redacted theo policy.

## 23. Khi nào ranh giới nên đổi?

Không phải sơ đồ feature đầu tiên sẽ đúng mãi. Một boundary cần xem lại nếu:

- Cùng một domain fact bị cập nhật bởi nhiều feature vì ownership không rõ.
- Circular imports trở thành thường xuyên.
- Một thay đổi trong Cart khiến Catalog, Checkout và Notifications phải sửa private selector/reducer.
- Backend đổi transactional boundary (ví dụ pricing/checkout giờ do một service khác quyết định).
- Nhiều feature cần cache canonical entity với các freshness policy mâu thuẫn.
- Route/session lifetime khác với assumptions của provider scope.
- Team ownership thực tế không khớp module boundaries và release cadence.

### 23.1. Đừng hợp nhất features chỉ để khỏi gọi adapter

Nếu Checkout cần Cart count, public Cart query rất rẻ về mặt kiến trúc so với đưa Checkout vào Cart reducer. Boundary giảm coupling **khi thay đổi trong tương lai**, không nhất thiết giảm số dòng code hôm nay.

### 23.2. Đừng chia một state machine xuyên nhiều reducers độc lập

Nếu workflow “reserve → quote → pay” có invariants cần transaction/compensation, đừng đặt mỗi bước ở một writable local signal của trang khác nhau rồi mong effect tự đồng bộ. Có thể cần một **checkout orchestration feature** với một state machine rõ và backend transaction/compensation; các facts canonical vẫn thuộc backend.

### 23.3. Chọn micro-boundary có nghĩa

Không cần mỗi selector một feature hay mỗi component một NgRx slice. Hỏi “Những use cases nào cùng thay đổi vì một lý do nghiệp vụ?” và “Có một writer/invalidation policy tự nhiên không?” trước khi chia module.

## 24. Unit test quyền ghi: reducer phải từ chối outcome lỗi thời

Khi migration đổi data owner, test quan trọng nhất không phải “Store có chứa mảng” mà là **outcome nào được phép thay state**. Unit test reducer không cần Angular TestBed.

### 24.1. Current request được commit, stale request bị bỏ

```ts
// catalog.feature.spec.ts
import {
  catalogFeature, initialCatalogState
} from './catalog.feature';
import {
  catalogLoadRequested, catalogLoadSucceeded,
  catalogLoadFailed, catalogReset
} from './catalog.actions';

it('outcome phải khớp tenant/query/requestId hiện hành', () => {
  const reducer = catalogFeature.reducer;

  const loadingA = reducer(
    initialCatalogState,
    catalogLoadRequested({
      tenantId: 'A', query: 'chair', requestId: 'A1'
    })
  );

  expect(loadingA.phase).toBe('loading');

  const loadingB = reducer(
    loadingA,
    catalogLoadRequested({
      tenantId: 'B', query: 'chair', requestId: 'B2'
    })
  );

  const stale = reducer(
    loadingB,
    catalogLoadSucceeded({
      tenantId: 'A', query: 'chair', requestId: 'A1',
      items: [
        { id: 'OLD', name: 'Tenant A', listedPrice: 1 }
      ]
    })
  );

  expect(stale).toBe(loadingB);
  expect(stale.tenantId).toBe('B');
  expect(stale.items).toEqual([]);

  const ready = reducer(
    stale,
    catalogLoadSucceeded({
      tenantId: 'B', query: 'chair', requestId: 'B2',
      items: [
        { id: 'NEW', name: 'Tenant B', listedPrice: 2 }
      ]
    })
  );

  expect(ready.phase).toBe('ready');
  expect(ready.activeRequestId).toBeNull();
  expect(ready.items.map(p => p.id)).toEqual(['NEW']);

  // Không mutate snapshot cũ.
  expect(loadingB.phase).toBe('loading');
  expect(loadingB.items).toEqual([]);
});
```

### 24.2. Reset khiến outcome cũ không hồi sinh state

```ts
it('Reset vô hiệu hóa success/error thuộc phiên cũ', () => {
  const reducer = catalogFeature.reducer;

  const loading = reducer(
    initialCatalogState,
    catalogLoadRequested({
      tenantId: 'A', query: 'desk', requestId: 'A1'
    })
  );

  const reset = reducer(loading, catalogReset());
  expect(reset).toEqual(initialCatalogState);

  const lateFailure = reducer(
    reset,
    catalogLoadFailed({
      tenantId: 'A', query: 'desk', requestId: 'A1',
      message: 'Lỗi của phiên cũ'
    })
  );

  expect(lateFailure).toBe(reset);
  expect(lateFailure.phase).toBe('idle');
  expect(lateFailure.message).toBeNull();
});
```

**Giới hạn:** Test reducer chỉ chứng minh client Store từ chối action lỗi thời. Nó **không** chứng minh HTTP A đã bị unsubscribe, backend xử lý quyền truy cập hay Checkout giá cuối đúng.

## 25. Integration test: dispatch → Effect → HTTP → state

Ở tầng này, dùng **Store thật**, reducer thật, Effects runtime thật và HttpClient với backend giả. Tránh `MockStore` hoặc `provideMockActions` vì chúng bỏ qua một phần đường đi cần test.

### 25.1. TestBed providers

```ts
// catalog.integration.spec.ts
import { Signal } from '@angular/core';
import { TestBed } from '@angular/core/testing';
import {
  Store, provideStore, provideState
} from '@ngrx/store';
import { provideEffects } from '@ngrx/effects';
import { provideHttpClient } from '@angular/common/http';
import {
  HttpTestingController, provideHttpClientTesting
} from '@angular/common/http/testing';

import {
  CatalogState, catalogFeature
} from './catalog.feature';
import { CatalogEffects } from './catalog.effects';
import {
  catalogLoadRequested, catalogLoadSucceeded,
  catalogReset
} from './catalog.actions';

describe('Catalog owner + HTTP integration', () => {
  let store: Store;
  let http: HttpTestingController;
  let state: Signal<CatalogState>;

  beforeEach(() => {
    TestBed.configureTestingModule({
      providers: [
        provideStore(),
        provideState(catalogFeature),
        provideEffects(CatalogEffects),
        provideHttpClient(),
        provideHttpClientTesting()
      ]
    });

    store = TestBed.inject(Store);
    http = TestBed.inject(HttpTestingController);
    state = store.selectSignal(
      catalogFeature.selectCatalogState
    );
  });

  afterEach(() => {
    http.verify({ ignoreCancelled: true });
  });

  // Các it sau nằm trong describe này.
});
```

`provideHttpClientTesting()` đứng sau `provideHttpClient()`. `provideEffects` đăng ký runtime tự subscribe và dispatch output; **không tự subscribe Effect lần thứ hai** trong integration test.

### 25.2. Loading trước response, ready sau response

```ts
it('một GET đúng tenant/query và state loading→ready', () => {
  const initial = state();
  expect(initial.phase).toBe('idle');

  store.dispatch(catalogLoadRequested({
    tenantId: 'A', query: 'chair', requestId: 'A1'
  }));

  expect(state().phase).toBe('loading');
  expect(state().activeRequestId).toBe('A1');
  expect(state()).not.toBe(initial);

  const req = http.expectOne(r =>
    r.url === '/api/tenants/A/products' &&
    r.params.get('q') === 'chair'
  );
  expect(req.request.method).toBe('GET');

  req.flush([
    { id: 'P01', name: 'Ghế', listedPrice: 100 }
  ]);

  expect(state().phase).toBe('ready');
  expect(state().activeRequestId).toBeNull();
  expect(state().items[0]?.id).toBe('P01');
});
```

Nếu chỉ assert state sau `flush`, bug “không bao giờ có loading” vẫn có thể lọt. Một test integration cần quan sát **trước và sau async boundary**.

### 25.3. A→B hủy request cũ và guard action lỗi thời

```ts
it('Search B thay A: A bị cancel và không commit được', () => {
  store.dispatch(catalogLoadRequested({
    tenantId: 'A', query: 'desk', requestId: 'A1'
  }));

  const reqA = http.expectOne(r =>
    r.url === '/api/tenants/A/products' &&
    r.params.get('q') === 'desk'
  );

  store.dispatch(catalogLoadRequested({
    tenantId: 'A', query: 'chair', requestId: 'A2'
  }));

  expect(reqA.cancelled).toBeTrue();

  store.dispatch(catalogLoadSucceeded({
    tenantId: 'A', query: 'desk', requestId: 'A1',
    items: [
      { id: 'OLD', name: 'Desk', listedPrice: 10 }
    ]
  }));

  expect(state().phase).toBe('loading');
  expect(state().query).toBe('chair');
  expect(state().items).toEqual([]);

  const reqB = http.expectOne(r =>
    r.url === '/api/tenants/A/products' &&
    r.params.get('q') === 'chair'
  );

  reqB.flush([
    { id: 'NEW', name: 'Chair', listedPrice: 20 }
  ]);

  expect(state().phase).toBe('ready');
  expect(state().items.map(p => p.id)).toEqual(['NEW']);
});
```

**Không gọi `reqA.flush` sau khi đã canceled.** Để test stale outcome từ một writer/SDK khác, **dispatch action outcome cũ**; còn `reqA.cancelled` xác nhận unsubscribe phía client. Đó là hai bảo vệ bổ sung.

### 25.4. Logout/Reset rồi tìm lại ở tenant khác

```ts
it('Reset hủy A, B vẫn tìm được và A không hồi sinh', () => {
  store.dispatch(catalogLoadRequested({
    tenantId: 'A', query: 'chair', requestId: 'A1'
  }));

  const reqA = http.expectOne(r =>
    r.url === '/api/tenants/A/products'
  );

  store.dispatch(catalogReset());
  expect(reqA.cancelled).toBeTrue();
  expect(state().phase).toBe('idle');
  expect(state().tenantId).toBeNull();

  store.dispatch(catalogLoadRequested({
    tenantId: 'B', query: 'chair', requestId: 'B2'
  }));

  http.expectOne(r =>
    r.url === '/api/tenants/B/products' &&
    r.params.get('q') === 'chair'
  ).flush([
    { id: 'B01', name: 'B chair', listedPrice: 30 }
  ]);

  expect(state().items[0]?.id).toBe('B01');

  store.dispatch(catalogLoadSucceeded({
    tenantId: 'A', query: 'chair', requestId: 'A1',
    items: [
      { id: 'LEAK', name: 'A secret', listedPrice: 1 }
    ]
  }));

  expect(state().items[0]?.id).toBe('B01');
});
```

**Chú ý quyền truy cập:** Test này chứng minh client không cho state từ tenant A ghi đè tenant B. Nó **không** kiểm backend authorization; backend phải kiểm tenant membership độc lập.

### 25.5. Lỗi rồi Retry cùng query

```ts
it('503 không giết outer Effect: Retry vẫn hoạt động', () => {
  store.dispatch(catalogLoadRequested({
    tenantId: 'A', query: 'desk', requestId: 'A1'
  }));

  http.expectOne(r =>
    r.url === '/api/tenants/A/products'
  ).flush(
    { code: 'UNAVAILABLE' },
    { status: 503, statusText: 'Service Unavailable' }
  );

  expect(state().phase).toBe('error');
  expect(state().message).toBe('Không thể tải danh mục.');

  store.dispatch(catalogLoadRequested({
    tenantId: 'A', query: 'desk', requestId: 'A2'
  }));

  expect(state().phase).toBe('loading');

  http.expectOne(r =>
    r.url === '/api/tenants/A/products' &&
    r.params.get('q') === 'desk'
  ).flush([
    { id: 'P02', name: 'Bàn', listedPrice: 200 }
  ]);

  expect(state().phase).toBe('ready');
  expect(state().items[0]?.id).toBe('P02');
});
```

Nếu `catchError` đặt sai ở outer Effect rồi làm nó complete, request mới A2 sẽ không có GET; test bắt được lỗi. Với một command Retry tường minh, **không dùng `distinctUntilChanged` trên query** để bỏ operation mới chỉ vì payload giống nhau.

## 26. Kiểm thử feature boundary và migration parity

State test chưa đủ để kết luận các consumers đang dùng đúng owner hoặc di trú không đổi hành vi.

### 26.1. Hai CatalogPage instances không dùng chung draft vô ý

Do `CatalogPage` có `providers:[CatalogFilters]`, hai instances phải nhận **hai local draft owners** độc lập, trong khi vẫn có thể đọc **cùng NgRx Catalog state**.

```ts
// Một đoạn trong CatalogPage integration test đã có
// provideStore(), provideState(catalogFeature),
// provideEffects(CatalogEffects), provideHttpClient()...

const first = TestBed.createComponent(CatalogPage);
const second = TestBed.createComponent(CatalogPage);

first.componentInstance.filters.editQuery('chair');

expect(first.componentInstance.filters.queryDraft()).toBe('chair');
expect(second.componentInstance.filters.queryDraft()).toBe('');

first.destroy();
second.destroy();
```

Nếu UX yêu cầu share query draft giữa child routes, provider có thể đặt ở parent route injector. Khi đó test phải phản ánh **policy scope mới**, không mặc định component state phải luôn riêng.

### 26.2. Consumer chỉ biết CartPort, không private Cart reducer

```ts
// catalog-row-actions.spec.ts
import { signal } from '@angular/core';
import {
  CartPort, CartSummary
} from './cart/public/cart-port';

class CatalogRowActions {
  readonly summary: CartPort['summary'];

  constructor(private readonly cart: CartPort) {
    this.summary = cart.summary;
  }

  add(productId: string): void {
    this.cart.addItem(productId, 1);
  }
}

it('Catalog chỉ dùng public command và summary', () => {
  const mutableSummary = signal<CartSummary>({
    itemCount: 0,
    pending: false
  });

  const cart: CartPort = {
    summary: mutableSummary.asReadonly(),
    addItem: jasmine.createSpy('addItem'),
    refresh: jasmine.createSpy('refresh')
  };

  const row = new CatalogRowActions(cart);
  row.add('P01');

  expect(cart.addItem).toHaveBeenCalledOnceWith('P01', 1);

  mutableSummary.set({ itemCount: 1, pending: false });
  expect(row.summary().itemCount).toBe(1);
});
```

Test này **không biết** Cart được viết bằng Signals, NgRx Store hay SignalStore. Đây là lợi ích quan trọng khi thay implementation của một feature. Ở project lớn còn có thể dùng architecture lint/static checks chặn imports vào thư mục `internal`, nhưng test behavior vẫn là chính.

### 26.3. So read models, không so private state shapes

Legacy service có thể giữ array; feature mới dùng `ids/entities` và computed selectors. Parity test phải so **public view contract**:

```ts
interface CatalogView {
  readonly phase: 'idle' | 'loading' | 'ready' | 'error';
  readonly query: string;
  readonly names: readonly string[];
}

function toPublicView(
  phase: CatalogView['phase'],
  query: string,
  items: readonly { name: string }[]
): CatalogView {
  return {
    phase,
    query,
    names: items.map(item => item.name)
  };
}

it('read contract bình đẳng dù representation khác nhau', () => {
  const legacyOutput = toPublicView(
    'ready', 'chair',
    [{ name: 'Ghế A' }, { name: 'Ghế B' }]
  );

  const newOutput = toPublicView(
    'ready', 'chair',
    [{ name: 'Ghế A' }, { name: 'Ghế B' }]
  );

  expect(newOutput).toEqual(legacyOutput);
});
```

Ví dụ này minh họa **khái niệm projection parity**, chưa phải kiểm thử migration thực tế vì hai fixtures được xây tay giống nhau. Trong dự án thật, hãy lấy `legacyOutput` từ **legacy adapter thật** và `newOutput` từ **new selector thật**, sau đó chạy cùng một tập events/HTTP responses bao gồm initial, empty, error, retry, A→B, logout và tenant switch.

**Không viết một test so hai mảng giả giống nhau rồi báo đã hoàn tất migration.** Cần chứng minh cả đường nguồn dữ liệu, quyền ghi, side effects và UI.

### 26.4. Integration test với route/service owner

Nếu yêu cầu feature reset khi rời view, dùng Router test/fixture để chứng minh **action Reset được dispatch hoặc owner thực sự destroy**, không đoán theo URL. NgRx feature route provider registration và **business reset** là hai khái niệm khác. Component `fixture.destroy()` không tự hủy root Effect; root hoặc route injector có thể còn sống.

### 26.5. Một bộ test minimum cho cutover

| Tầng | Test cần có | Nếu fail, kiểm đâu |
|---|---|---|
| Local Signals | Filters độc lập theo owner, derived đúng | Component provider, Signal methods |
| Reducer | Stale response không commit | Guards tenant/query/requestId |
| Effects | A→B cancel, Reset cancel | `switchMap`/`takeUntil` đúng inner |
| HTTP | Đúng URL/query, một request mỗi intent | API adapter và subscriptions |
| Error/Retry | 503→error→retry→ready | Inner `catchError` |
| Session | Logout clear, tenant B không nhận A | Cache key, reset, session generation |
| Public Cart port | Add chỉ đi qua Cart command | Feature dependency boundary |
| Legacy parity | Cùng public output từ events giống nhau | Adapter/cutover |
| Component DOM | OnPush render loading/ready/error | Selector binding, change detection |
| Backend | Auth/quote/idempotency | API domain authority |

## 27. Architecture Decision Record: ghi nhận một boundary

Nếu quyết định sẽ ảnh hưởng nhiều features hoặc đòi migration, ghi **ADR ngắn**. Mục đích là giúp người khác hiểu lý do, không phải tạo thủ tục không cần thiết cho mỗi local Signal.

```text
# ADR: Catalog snapshot ownership

Status:
  Proposed / Accepted / Superseded

Context:
  3 pages đọc Catalog snapshot.
  Search async latest-wins; tenant có thể thay đổi.
  Giá/tồn/Checkout total do backend xác nhận.

Decision:
  Catalog reducer sở hữu client snapshot.
  Catalog Effect/API sở hữu I/O.
  CatalogFilters sở hữu query draft theo component.
  Session feature sở hữu tenant snapshot.
  Expose read selector + public command; không expose reducer private.

Invariants:
  Một active writer cho catalog items.
  Outcome chỉ commit nếu tenant/query/requestId khớp.
  Logout hủy và invalidate dữ liệu thuộc session.
  Cart chỉ dùng productId + public command.
  Checkout final price lấy server quote.

Alternatives:
  Root BehaviorSubject + NgRx cùng ghi => loại.
  Copy Product[] sang mỗi component => loại.
  Cache query key không có tenant => loại.

Migration:
  Legacy owner -> readonly adapter -> cutover writer
  -> old read bridge -> xóa old setter.
  Parity/integration tests; rollback flag; theo dõi PII-safe metrics.

Review triggers:
  Thêm multi-panel concurrency, đổi auth scope,
  server pricing policy, route lifecycle hoặc team ownership.
```

ADR này cũng là **definition of ownership**: mỗi reviewer có thể hỏi “ai có quyền gọi command ghi?” và “đâu là event invalidate?” thay vì tranh luận chọn thư viện theo thói quen.

## 28. Những anti-pattern thường gặp

| Anti-pattern | Triệu chứng | Cách sửa theo source of truth |
|---|---|---|
| Đưa mọi state vào root NgRx | UI drafts sống quá lâu | Scope nhỏ nhất phù hợp |
| Bỏ Store chỉ vì muốn dùng Signals | Cart có nhiều bản khác nhau | Feature owner duy nhất, Signal chỉ read |
| Component và Effect cùng gọi GET | Duplicate requests | Một I/O path và test số GET |
| BehaviorSubject và Store cùng writable | Updates đè nhau, khó debug | One-way adapter, cutover một writer |
| `effect` đồng bộ Store↔Signal hai chiều | Feedback loop/race | Read-only projection, commands một chiều |
| Catalog import Cart private shape | Thay Cart là sửa Catalog | Cart public port/selector |
| Checkout tự tính final price từ Catalog | Giá/tax/stock sai | Backend quote authority |
| Cache key chỉ là query | Trộn tenant/user/page | Cache key + invalidation đúng |
| `shareReplay` không owner | Memory leak, stale response | Lifecycle/refCount/cache policy |
| Global `switchMap` cho nhiều keys độc lập | Request B hủy A không liên quan | Per-key scope hoặc merge with guards |
| `mergeMap` cho một latest-search slot | A đến muộn ghi đè B | Latest-wins + request guard |
| `filter(Boolean)` bỏ query clear | Request cũ không được hủy | Nhánh empty trong switchMap |
| `catchError` đặt outer | Error lần đầu làm Effect dừng | Catch inner |
| Reset UI nhưng không hủy async work | Dữ liệu phiên cũ hồi sinh | Reset + cancellation + guard |
| Rời URL = giả định route injector destroy | Polling/state còn sống | Test lifecycle, explicit reset |
| `asReadonly()` được coi là deep freeze | Consumer vẫn mutate nested object | Immutable data snapshots |
| Feature flag chạy legacy + new write paths | Double requests/side effects | Một command path active |
| “Parity” so hai fixtures tự tạo giống nhau | Test pass giả | Drive actual adapters bằng cùng events |
| Log raw action/query/response | Lộ dữ liệu nhạy cảm | Redact, correlation ID, sampling |
| Event bus toàn app không contract | Bất cứ feature nào cũng ghi gì cũng được | Public events/commands có owner |

Một câu hỏi debug hữu ích là: **“Khi fact này thay đổi, có đúng một đường ghi hợp lệ và các consumer khác chỉ đọc/derive hay không?”** Nếu chưa trả lời được, thêm một layer cache hoặc một subscription mới thường chỉ che vấn đề ownership.

## 29. Bài tập thực hành

Các bài tập là **bốn tình huống độc lập**. Không cộng dồn state, IDs hay dữ liệu từ bài này sang bài khác. Tất cả con số và product IDs là giả định học tập; thay bằng domain thực khi áp dụng vào dự án.

### Bài A — Lập bảng source of truth cho Catalog, Cart, Checkout

Một ứng dụng bán hàng có bốn màn hình:

- Catalog: người dùng gõ query và xem sản phẩm, giá tham khảo, bộ lọc category.
- Mini Cart: hiện số item đã thêm.
- Cart: cho phép sửa số lượng; Cart API trả giỏ hàng đã xác nhận.
- Checkout: khi user bấm Place Order, server trả quote tổng tiền, khuyến mãi và tồn khả dụng.

Người dùng có thể logout và login bằng tài khoản khác mà **không reload app**.

**Yêu cầu:**

1. Với các facts `queryDraft`, `visibleProducts`, `catalogItems`, `cartLines`, `cartCount`, `quantityDraft`, `checkoutQuote` và `tenantId`, xác định authoritative source, client writer và scope.
2. Chỉ ra hai facts **nên là derived**, không cần writer độc lập.
3. Có nên lưu `checkoutQuote.total` bằng cách nhân `Catalog.listedPrice × Cart.quantity` không? Vì sao?
4. Khi logout, những snapshot nào phải clear/invalidate?
5. Đề xuất một public contract giữa Catalog UI và Cart, không import Cart private reducer.

<details>
<summary>Đáp án bài A</summary>

Một bảng ownership hợp lý:

| Fact | Nguồn có thẩm quyền | Writer trên client | Scope |
|---|---|---|---|
| `queryDraft` | User editing | CatalogFilters/FormControl | Page/component |
| `visibleProducts` | Dẫn xuất từ items + filter | **Không có writer** | Computed/selector |
| `catalogItems` | Catalog backend | Catalog reducer ghi snapshot | Feature/tenant/query |
| `cartLines` | Cart backend (nếu persistent) | Cart feature reducer ghi snapshot | User session |
| `cartCount` | Dẫn xuất từ cartLines | **Không có writer** | Cart selector/computed |
| `quantityDraft` | User edit chưa submit | CartRow/FormControl | Row/edit session |
| `checkoutQuote` | Checkout quote API | Checkout feature ghi snapshot | Quote ID/expiry |
| `tenantId` | Auth/session backend | Session feature cập nhật client snapshot | App session |

`visibleProducts` và `cartCount` nên derived. Có thể có derived `isBusy` hoặc `canSubmit` khác nhưng chỉ lưu nếu có một source độc lập không thể suy ra; không tạo writable duplicates cho tiện.

Không tự tính tổng tiền cuối từ giá Catalog, vì backend có thể áp thuế, khuyến mãi, điều kiện kho, thời điểm và quyền của tenant. Client có thể hiển thị **ước tính có nhãn**, nhưng **quote được xác nhận từ Checkout API** mới là fact cho bước Submit theo hợp đồng server.

Logout/đổi tenant: invalidate Catalog snapshot theo tenant, Cart lines, Checkout quote/pending state, query cache và mọi request đang chờ thuộc phiên cũ. Có thể giữ query draft nếu UX muốn, nhưng không được giữ kết quả sản phẩm cũ dưới quyền mới. Tùy chính sách riêng tư, nhiều app cũng clear draft UI.

Public contract ví dụ:

```ts
import { Signal } from '@angular/core';

interface CartSummary {
  readonly itemCount: number;
  readonly pending: boolean;
}

interface CartPort {
  readonly summary: Signal<CartSummary>;
  addItem(productId: string, quantity: number): void;
  refresh(): void;
}
```

Catalog gọi `cartPort.addItem('P01',1)`, đọc `summary()`; không truy cập `state.cartInternal`. Cart tự thực hiện API/Effect và cập nhật owner snapshot.

**Điểm tự đối chiếu:** mỗi dòng có một writer/nguồn authority, invalidation rõ; hai features không cùng sửa một Cart lines fact.

</details>

### Bài B — Di trú không tạo dual-write

Legacy app có:

```ts
class LegacyCatalogService {
  private readonly subject =
    new BehaviorSubject<readonly Product[]>([]);

  readonly products$ = this.subject.asObservable();

  setProducts(value: readonly Product[]): void {
    this.subject.next(value);
  }
}
```

Một PR đang chuyển sang NgRx nhưng handler HTTP vẫn chạy:

```ts
api.search(query).subscribe(items => {
  legacy.setProducts(items);
  store.dispatch(catalogLoadSucceeded({
    tenantId, query, requestId, items
  }));
});
```

Đồng thời một `effect` khác nghe Store và đẩy ngược vào legacy service.

**Yêu cầu:**

1. Chỉ ra ít nhất ba rủi ro cụ thể.
2. Lập migration M0–M4 sao cho **mỗi thời điểm chỉ có một active writer**.
3. Nếu code cũ vẫn cần `products$`, cung cấp adapter sau cutover mà không expose method `next/setProducts`.
4. Viết ít nhất ba tests/metrics cần đạt trước khi xóa LegacyCatalogService.
5. Khi flag chuyển từ new code path về old, cần chú ý điều gì với session/cache?

<details>
<summary>Đáp án bài B</summary>

**Rủi ro:** handler gửi hai writes độc lập với timing khác nhau; một Effect khác đẩy ngược tạo feedback loop; khi response cũ đến muộn, hai stores có thể chấp nhận khác nhau; duplicate HTTP subscriptions và action logs khó hiểu; cleanup/logout có thể chỉ clear một phía.

Một kế hoạch migration:

1. **M0 — Inventory:** liệt kê ai gọi `setProducts`, ai subscribe `products$`, ai dispatch NgRx action, nơi nào tạo HTTP.
2. **M1 — Contract:** định nghĩa public `CatalogReadPort` và `CatalogCommandPort`, cùng error/cancel/reset semantics. Đặt tests cho legacy behavior để có baseline.
3. **M2 — Một chiều:** legacy **vẫn là owner**; component mới đọc từ `LegacyCatalogReadBridge`/`toSignal`, không dispatch thêm outcome vào reducer mới. Nếu chạy shadow read để so sánh, nó không được phát mutation hay request có side effects.
4. **M3 — Cutover feature flag:** chuyển **toàn bộ command path của fact catalogItems** sang NgRx reducer + Effect trong một nhánh, ngừng gọi `legacy.setProducts`. Old consumers lấy dữ liệu từ new read adapter.
5. **M4 — Dọn code:** sau khi parity/integration pass, gỡ sync ngược, gỡ setter legacy, rồi xóa service cũ khi không còn consumer.

Adapter read-only khi Store mới là owner:

```ts
import { Injectable, inject } from '@angular/core';
import { Store } from '@ngrx/store';
import { Observable } from 'rxjs';

@Injectable()
export class LegacyCatalogReadAdapter {
  private readonly store = inject(Store);

  readonly products$: Observable<readonly Product[]> =
    this.store.select(catalogFeature.selectItems);
}
```

**Không** expose `BehaviorSubject` public có `next()`; không copy Store sang một writable `signal()` rồi đồng bộ hai chiều.

Tests/metrics quan trọng:

- Một intent → **đúng một** HTTP GET; không duplicate subscriptions.
- Error → Retry cùng query hoạt động.
- Request A bị hủy khi B tới; reducer không nhận stale response.
- Logout/tenant change xóa cache/snapshot và không cross-tenant.
- Cùng một event sequence, legacy/new public read models giống nhau (empty, ready, error, reset).
- Số legacy writers còn active giảm về **0** sau cutover.

Rollback cần **clear/invalidate state theo session**, không khôi phục cache tenant cũ hay dispatch lại mutation khiến server tạo hai operations. Feature flag chọn **một** active command path; nếu có writes pending, phải reconcile outcome với backend trước khi thử lại.

</details>

### Bài C — Race: A→B, logout, login tenant khác

Giả sử một Catalog panel latest-wins có timeline:

```text
t0  Tenant A: load('chair', 'r1') -> HTTP A pending
t1  Tenant A: load('desk', 'r2')  -> HTTP A canceled
t2  Logout -> clear client session + reset Catalog
t3  Tenant B: load('chair', 'r1') -> ID 'r1' bị dùng lại
t4  Một callback cũ dispatch success(A,'chair','r1')
t5  HTTP của B trả success(B,'chair','r1')
```

**Yêu cầu:**

1. `switchMap` tự xử lý được mọi điều ở t4 không? Vì sao?
2. Nếu reducer **chỉ so requestId**, điều gì có thể sai?
3. Đề xuất state/action identity an toàn hơn.
4. Khi logout, phải bảo đảm cả reset state và cancel side effect thế nào?
5. Viết một test reducer hoặc integration ngăn result tenant A lọt vào B.
6. Nếu hai panels độc lập cùng tải A và B song song, `switchMap` toàn cục còn phù hợp không?

<details>
<summary>Đáp án bài C</summary>

`switchMap` chỉ unsubscribe inner của pipeline mà Effect sở hữu. Nó **không thể ngăn một action cũ** được dispatch từ nơi khác hoặc một SDK callback độc lập. Nếu ID `r1` được tái sử dụng ở tenant B, guard **chỉ so requestId** có thể nhận nhầm success của tenant A.

Identity an toàn hơn:

```ts
interface RequestScope {
  tenantId: string;
  sessionGeneration: string;
  requestId: string;
  query: string;
}
```

Trong reducer, commit chỉ khi `phase==='loading'` và **các trường ownership/identity khớp**. Backend cũng phải kiểm quyền tenant thật, không tin field do client khai báo.

Một test dùng reducer trong bài:

```ts
it('stale tenant A không commit lên B dù query giống', () => {
  const reducer = catalogFeature.reducer;

  const loadingA = reducer(
    initialCatalogState,
    catalogLoadRequested({
      tenantId: 'A', query: 'chair', requestId: 'r1'
    })
  );

  const afterLogout = reducer(loadingA, catalogReset());

  const loadingB = reducer(
    afterLogout,
    catalogLoadRequested({
      tenantId: 'B', query: 'chair', requestId: 'r1'
    })
  );

  const afterLateA = reducer(
    loadingB,
    catalogLoadSucceeded({
      tenantId: 'A', query: 'chair', requestId: 'r1',
      items: [
        { id: 'LEAK', name: 'Tenant A', listedPrice: 1 }
      ]
    })
  );

  expect(afterLateA).toBe(loadingB);
  expect(afterLateA.items).toEqual([]);
  expect(afterLateA.tenantId).toBe('B');
});
```

**Giới hạn:** Ví dụ reducer hiện đã guard tenant/query/requestId, nên tránh nhận nhầm nếu tenant khác. Nhưng nếu app cho cùng tenant logout/login với ID trùng, hoặc một phiên mới có cùng scope fields, cần thêm **sessionGeneration** từ auth lifecycle và ID policy không tái sử dụng khi stale events còn tồn tại.

Khi logout, dispatch `catalogReset` theo một orchestrator rõ: reducer về idle và Effect nhận Reset để hủy inner. Nếu route Effect không còn active, reducer guard vẫn giúp từ chối outcome; root/session cache phải clear theo policy riêng. Test integration còn cần assert `reqA.cancelled===true` khi Reset.

Nếu hai panels có requests **độc lập**, một `switchMap` global có thể hủy nhầm panel A vì B tới. Chọn key-per-panel owner, `groupBy` được quản lý cẩn thận hoặc `mergeMap` + state keyed by panel with guards; test A/B pending và outcomes đảo thứ tự.

**Điểm tự đối chiếu:** cancellation, write authorization và backend authorization là **ba lớp khác nhau**.

</details>

### Bài D — Cart và Checkout: hợp đồng, không chia private reducer

Một Checkout Page đang làm các việc sau:

```ts
// Anti-pattern minh họa:
const price = catalogProduct.listedPrice * cartQty;
checkoutLocalSignal.set({ finalTotal: price });

store.dispatch(cartInternalLinesReplaced({ lines: [] }));

paymentApi.pay({ amount: price });
```

Trong lúc user bấm Pay, server có thể cập nhật giá, coupon đã hết hạn hoặc stock không đủ. Kết nối mạng có thể mất sau khi server đã xử lý payment.

**Yêu cầu:**

1. Nêu facts nào thuộc Catalog, Cart, Checkout và server authority.
2. Đề xuất đường giao tiếp/command thích hợp từ Checkout tới Cart.
3. Phân biệt `previewTotal` và `confirmedPayable`.
4. Thiết kế một state machine tối thiểu cho Checkout.
5. Nếu kết nối mất sau POST Pay, vì sao không dùng `switchMap`/retry mù quáng?
6. Nêu bốn kiểm thử thể hiện boundary và domain correctness.

<details>
<summary>Đáp án bài D</summary>

- Catalog giữ **product listing snapshot** và giá tham khảo.
- Cart giữ **cart lines đã xác nhận** và pending/error updates; server Cart API là authority nếu giỏ persistent.
- Checkout giữ **quote ID/status, form draft, payment operation status**.
- Backend Checkout/Payment quyết định **confirmed payable**, inventory/reservation validity và final order/payment outcome.

Một giao thức phù hợp:

```text
Checkout reads Cart public cartId/summary
  -> Checkout requests quote(cartId, session)
  -> Server validates prices, coupon, availability
  -> Checkout stores quoteId, expiry, confirmedPayable snapshot
  -> User confirms
  -> Submit(quoteId, idempotencyKey)
  -> Server returns orderId/payment status
  -> Checkout emits confirmed outcome
  -> Cart owner invalidates/refetches canonical cart
```

`previewTotal` từ local calculation có thể phục vụ UX và cần ghi rõ là **ước tính**. `confirmedPayable` từ server quote có quyền quyết định tại checkout theo contract expiry/version. Không gửi client-calculated amount rồi giả định backend chấp nhận.

State machine tối thiểu:

```ts
type CheckoutPhase =
  | { kind: 'editing' }
  | { kind: 'quoting'; cartId: string }
  | { kind: 'quoted'; quoteId: string; payable: number }
  | { kind: 'submitting'; operationId: string; quoteId: string }
  | { kind: 'confirmed'; orderId: string }
  | { kind: 'outcomeUnknown'; operationId: string }
  | { kind: 'error'; message: string };
```

Nếu mạng mất sau POST Pay, client không biết server đã commit hay chưa. Không thể suy “unsubscribe = rollback”; retry mù quáng có thể tạo double charge. Dùng **idempotency key**, server operation status query hoặc reconciliation theo domain; chỉ xác nhận thành công khi có outcome đủ tin cậy.

Bốn kiểm thử điển hình:

1. **Quote authority:** giá Catalog đổi không làm Checkout tự tính thành confirmedPayable; chỉ server quote result mới được commit.
2. **Quote expired:** submit bị từ chối hoặc yêu cầu quote mới khi hết hạn/version thay đổi.
3. **Cart port contract:** Checkout không dispatch private Cart reducer; sau confirmed outcome, Cart owner invalidate/refetch.
4. **Ambiguous payment:** network timeout sau submit dẫn tới `outcomeUnknown`; retry dùng idempotency key hoặc query status, không tạo payment mới.

Bổ sung test logout/multi-tenant nếu cart/quote gắn người dùng. Domain logic về tiền đòi hỏi backend contract/integration tests, không thể chứng minh chỉ bằng một NgRx reducer test.

</details>

## 30. Checklist xác định source of truth và feature boundary

**Fact và quyền ghi**

- [ ] Fact có ý nghĩa nghiệp vụ, thời điểm và tenant/user scope rõ?
- [ ] Phân biệt **server authority**, **client snapshot**, **cache**, **draft** và **derived**?
- [ ] Mỗi fact có đúng **một active client writer**?
- [ ] Consumers chỉ dùng public Signal/Observable/selector hoặc command?
- [ ] Derived như `cartCount`/`visibleProducts` có thể tính bằng `computed`/selector thay vì writable copy?
- [ ] Không lấy giá/tồn/permission/payment từ client snapshot làm kết luận final?
- [ ] Có phân biệt requested, pending, ready, empty, error và cancelled?
- [ ] Có xác định event nào làm snapshot mất hiệu lực?

**Feature contract**

- [ ] Feature boundary dựa vào use cases và thay đổi nghiệp vụ, không dựa vào tên thư viện?
- [ ] Catalog không giữ writable private Cart lines; Checkout không sửa Cart reducer?
- [ ] Giao tiếp qua public query/command/event/ID thay vì import internal state shape?
- [ ] Không có circular feature imports khó kiểm?
- [ ] Public port đủ nhỏ để thay NgRx ↔ SignalStore mà consumers không đổi?
- [ ] Dữ liệu lịch sử (nameAtPurchase) không bị nhầm với current product name?
- [ ] Read-only denormalized snapshot có owner/invalidation/version rõ?
- [ ] Không có facade toàn app gom mọi action lẫn UI setter?

**Scope và lifecycle**

- [ ] Component draft ở owner scope nhỏ nhất phù hợp?
- [ ] Biết `ElementInjector` component khác route `EnvironmentInjector`?
- [ ] Không giả định rời URL tự unregister NgRx feature hoặc xóa business state?
- [ ] Có event Reset/Cancel/Invalidate khi logout, tenant switch, route leave nếu policy cần?
- [ ] Root cache không trả snapshot của session cũ?
- [ ] `toSignal` không bị tạo lại trong getter/template?
- [ ] Long-lived polling/HTTP subscriptions có teardown policy đúng owner?

**Signals, RxJS, NgRx**

- [ ] `computed`/selectors thuần, không tự dispatch/gọi API?
- [ ] Reducer thuần, immutable và bỏ stale action bằng identity guard?
- [ ] Effect gọi API và phát typed outcome; không mutate Store trực tiếp?
- [ ] `switchMap/mergeMap/concatMap/exhaustMap` được chọn theo business concurrency?
- [ ] `catchError` ở inner khi outer commands cần tiếp tục sau lỗi?
- [ ] Retry cùng query là operation mới nếu UX cho phép?
- [ ] Cache `shareReplay` có key/owner/invalidation, không được coi như truth?
- [ ] Client unsubscribe không bị hiểu là server rollback?

**Migration và test**

- [ ] Có inventory legacy writers/readers/side effects?
- [ ] Adapter chỉ đọc, không sync Legacy ↔ Store hai chiều?
- [ ] Feature flag chọn đúng một command/write path active?
- [ ] Shadow read không gửi duplicate mutation?
- [ ] Cutover, deprecation, xóa setter và rollback được định nghĩa?
- [ ] Persisted state có schema version, tenant scope và cleanup?
- [ ] Reducer tests kiểm đúng tenant/query/requestId, reset và stale outcome?
- [ ] Store+Effect+HTTP tests kiểm loading trước `flush`, error→retry, A→B cancel?
- [ ] Tests có kiểm local FilterState scope, Cart port và DOM khi cần?
- [ ] Parity tests sử dụng adapters/selectors **thực**, không chỉ hai fixtures tự tạo giống nhau?
- [ ] Backend auth/quote/idempotency được test ở backend boundary?
- [ ] Performance/telemetry không log raw PII/tokens/response bodies?

### 30.1. Bảy câu hỏi trước khi chọn thư viện

1. **Fact này là gì?** Có phải snapshot, draft, event hay derived?
2. **Ai có authority?** Backend, user editing hay một feature owner trên client?
3. **Ai ghi?** Mọi biến đổi đi qua command/reducer/method nào?
4. **Ai đọc?** Public contract nào đủ cho consumers?
5. **Tồn tại bao lâu?** Component, feature, session hay server?
6. **Khi nào invalid/cancel?** Logout, query change, route leave, version change?
7. **Kiểm được không?** Có test một writer, stale race và cross-tenant data?

Chỉ sau các câu hỏi này mới chọn local Signals, RxJS, SignalStore/ComponentStore hoặc NgRx Store/Effects.

## 31. Tóm tắt và tài liệu tham khảo

**Bốn kết luận chính:**

1. **Source of truth nói về quyền quyết định fact, không chỉ vị trí đặt biến.** Server có authority đối với data nghiệp vụ; Store thường giữ snapshot client được chấp nhận để render.
2. **Feature boundary phải có public contract.** Catalog, Cart, Checkout và Session giao tiếp bằng query/command/event/ID, không ghi state private của nhau.
3. **Signals, RxJS, NgRx có thể cùng tồn tại mà không duplicate truth.** Signals giữ local/draft/derived, RxJS xử lý async lifecycle, NgRx quản lý shared state có traceable transitions — chọn theo owner và scope.
4. **Di trú an toàn là một lần chuyển quyền ghi có kiểm chứng.** Adapter chỉ đọc, parity/integration tests, request/session guards, reset/cancel và rollback tốt hơn vòng đồng bộ hai chiều.

### Tài liệu tham khảo chính thức

- [Angular — Signals](https://angular.dev/guide/signals): writable/readonly Signals, `computed` và dependency tracking.
- [Angular — Hierarchical dependency injection](https://angular.dev/guide/di/hierarchical-dependency-injection): `ElementInjector`, `EnvironmentInjector` và provider scope.
- [Angular — RxJS interop with Signals](https://angular.dev/ecosystem/rxjs-interop): `toSignal`, `toObservable` và lifecycle.
- [Angular — Router](https://angular.dev/guide/routing): route providers và lazy navigation.
- [Angular — HTTP](https://angular.dev/guide/http): `HttpClient` và Observable request lifecycle.
- [Angular — Testing HTTP](https://angular.dev/guide/http/testing): `HttpTestingController`, `flush`, `cancelled`.
- [NgRx — Store](https://ngrx.io/guide/store): actions, reducers, selectors và state ownership.
- [NgRx — Feature creators](https://ngrx.io/guide/store/feature-creators): `createFeature` và generated selectors.
- [NgRx — Effects](https://ngrx.io/guide/effects): `provideEffects`, `createEffect` và I/O boundaries.
- [NgRx — SignalStore](https://ngrx.io/guide/signals/signal-store): local/feature Signal-based state và provider scope.
- [NgRx — Entity](https://ngrx.io/guide/entity): normalized entity state.
- [RxJS — Observable](https://rxjs.dev/guide/observable): subscriptions, hot/cold và teardown.
- [RxJS — Operators](https://rxjs.dev/guide/operators): `switchMap`, `catchError`, `takeUntil` và `shareReplay`.

**Lưu ý phiên bản:** Các ví dụ Angular standalone và NgRx `provideState`/`provideEffects` minh họa cách dùng phổ biến hiện nay. Kiểm phiên bản thực tế và router injector lifecycle policy trước khi áp dụng; không suy quyền reset chỉ từ việc đăng ký providers.

Khi source of truth và feature boundary đã rõ, việc chuyển một `BehaviorSubject` sang Signal hay một service sang NgRx không còn là “cất state ở thư viện nào”, mà là **thay implementation của một hợp đồng đã có kiểm thử**. Đó là nền tảng để phát triển ứng dụng Angular reactive mà không đánh đổi tính nhất quán, khả năng debug và an toàn dữ liệu.


