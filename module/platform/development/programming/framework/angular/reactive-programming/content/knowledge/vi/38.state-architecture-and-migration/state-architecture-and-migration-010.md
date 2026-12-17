# Lập quy ước cho naming, ownership, error state và cancellation

Trong một dự án Angular dùng đồng thời **Signals, RxJS và NgRx**, rất nhiều lỗi không bắt nguồn từ việc chọn sai một operator đơn lẻ. Chúng xuất hiện khi hai thành viên dùng hai nghĩa khác nhau cho cùng một cái tên `data`, không ai biết ai được phép ghi `loading`, thông báo HTTP lỗi bị biến thành “danh sách rỗng”, hoặc một `switchMap` hủy đúng GET nhưng kết quả cũ vẫn được producer khác ghi lại vào Store.

Ví dụ màn hình danh mục có thể chứa:

```ts
// Ví dụ cần rà soát, KHÔNG phải kiến trúc khuyến nghị.
data = signal<Product[]>([]);
results$ = this.http.get<Product[]>('/api/products');

effect(() => this.data.set(this.storeRows()));

load(): void {
  this.loading.set(true);
  this.results$.subscribe(rows => {
    this.data.set(rows);
    this.loading.set(false);
  });
}
```

Những câu hỏi code này chưa trả lời được:

- `data` là response mới nhất, dữ liệu cache theo tài khoản, dữ liệu đã lọc hay một bản sao của Store?
- `loading=true` thuộc request nào? GET A về sau GET B sẽ đặt lại `loading=false` của B chứ?
- Ai unsubscribe HTTP khi view đóng, query đổi hoặc người dùng đăng xuất?
- HTTP 404, 403, mạng mất và payload sai schema có cùng một error state không?
- Khi chuyển tenant A → B nhưng truy vấn không đổi, kết quả cache A có được reuse không?
- Khi sửa từ RxJS `BehaviorSubject` sang Signals, có giai đoạn **hai writable sources** ghi đè nhau không?

Một **quy ước kiến trúc** tốt biến các câu hỏi trên thành hợp đồng chung về **tên gọi**, **quyền sở hữu**, **trạng thái lỗi** và **hủy thao tác**. Nó giúp người mới hiểu feature, giúp review phát hiện race trước khi production, đồng thời cho phép di trú từng phần mà không phá các phần ứng dụng còn lại.

Bài nằm trong chương **Di trú và kiến trúc** của module **ANGULAR_REACTIVE_PROGRAMMING**: tổ chức trạng thái và luồng sự kiện trong Angular bằng Signals, RxJS và NgRx; kết hợp dữ liệu đồng bộ/bất đồng bộ, kiểm soát đăng ký, hủy yêu cầu cũ và kiểm thử chuyển đổi trạng thái. Trọng tâm trực tiếp là **lập quy ước cho naming, ownership, error state và cancellation**. Các ví dụ dùng Angular standalone, TypeScript, NgRx Store/Effects và RxJS hiện đại; có phương án nhẹ hơn với Signals/SignalStore để lựa chọn khi phù hợp.

> **Dữ kiện minh họa:** Tên tài khoản, tenant, sản phẩm, số lượng, giá VND, request ID và timeline trong bài đều được tự tạo để học tập, **không phải dữ liệu thực tế của một ứng dụng**. `SPECIAL_NOTE` trống; không có bộ `PRACTICE_CONTEXT` riêng. API cụ thể khác nhau theo phiên bản Angular/NgRx: trước khi đưa code vào dự án thật, đối chiếu phiên bản đã khóa trong dependency lockfile của dự án, đặc biệt các tính năng Router route injector lifecycle và SignalStore.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Viết một **quy ước tên có thể kiểm chứng bằng code review** cho state, UI projection, DTO, actions, methods, Observable, Signal, Effects và API ports.
2. Phân biệt **user intent/command** với **outcome event**, không dùng tên `setLoading` để che mất một giao dịch bất đồng bộ.
3. Chọn **canonical owner** cho từng loại dữ liệu theo lifetime component, route, root, session, user/tenant và server.
4. Nhận diện duplicated writable state giữa component Signal, NgRx Store, SignalStore, Router URL và persisted cache.
5. Thiết kế union `idle/loading/success/error` có metadata request và phân biệt empty success với lỗi.
6. Phân loại lỗi **transport**, **authorization**, **domain/validation**, **invalid response** và lỗi lập trình; quyết định retry hoặc hiển thị dựa trên loại.
7. Phân biệt cancellation của **subscription**, **client HTTP**, **state acceptance** và **server transaction**.
8. Lựa chọn `switchMap`, `concatMap`, `mergeMap`, `exhaustMap` theo ngữ nghĩa read/write thực tế.
9. Thiết kế `requestId`, `viewId`, `scopeKey`, `generation` để chống stale result và cross-account data leak.
10. Viết Actions, reducer, selector và Effect cùng tuân theo quy ước đã đặt, tránh một action không hợp lệ gây cancel request hợp lệ.
11. Kiểm thử reducer transitions, action→Effect→HTTP teardown, selector projection và view lifecycle bằng công cụ đúng.
12. Quy hoạch di trú từ `BehaviorSubject`/nested subscriptions sang Signals, RxJS hoặc NgRx theo hướng **mỗi thời điểm chỉ một writer**.
13. Dùng `toSignal`/`toObservable` như read adapters, không tạo vòng ghi hai chiều hoặc giả rằng mỗi `signal.set` là một event.
14. Phân biệt các trường hợp nên dùng local Signals, SignalStore và global NgRx Store.
15. Viết một ADR/ruleset đủ rõ để nhiều nhóm cùng vận hành feature và phản biện trong pull request.
16. Dự đoán trạng thái cuối theo timeline có logout, view close, request chồng nhau, lỗi API và request từ phiên cũ.
17. Giải bài tập độc lập, tự kiểm bằng bảng đáp án, không cần truy cập mã nguồn dự án khác.

## 2. Tình huống xuyên suốt và dữ kiện

Nhóm đang di trú feature tìm kiếm catalog từ service dùng `BehaviorSubject`/manual subscribe sang kiến trúc Angular reactive rõ ownership hơn. Người dùng nhập query, có thể bật lọc hàng còn kho, xem kết quả và chọn sản phẩm.

| ID | Tên sản phẩm | Đơn giá hiển thị (VND) | Số lượng tồn |
| --- | --- | ---: | ---: |
| P-101 | Angular Signals | 180.000 | 5 |
| P-202 | RxJS Operators | 230.000 | 0 |
| P-303 | NgRx Patterns | 260.000 | 2 |

Quy ước nghiệp vụ của ví dụ:

- Lọc “chỉ còn hàng” tương ứng `stock > 0`. Nếu bật lọc, P-202 bị loại.
- Query `angular` trả P-101, `rxjs` trả P-202, `ngrx` trả P-303 trong dữ kiện giả định.
- Query rỗng khi chưa tìm kiếm là **idle**, không đồng nghĩa success có 0 kết quả.
- HTTP thành công với mảng rỗng là **success + empty**, không phải error.
- GET có ngữ nghĩa **latest query wins** cho một view; không tự áp dụng chính sách này lên POST đặt hàng.
- Chuyển account hoặc tenant phải xóa private result và từ chối outcome thuộc phiên cũ.
- Đơn giá ở search là **snapshot để hiển thị**; không được coi là giá giao dịch authoritative. Hai kết quả từ hai query khác nhau không tự tạo một đơn hàng.

### 2.1. Metadata phiên và view

| Thuộc tính | Giá trị minh họa | Vai trò |
| --- | --- | --- |
| `scopeKey` của user A | `ACCOUNT-A/TENANT-1` | Phân vùng dữ liệu riêng tư |
| `generation` A | `3` | Session epoch tại thời điểm request |
| `viewId` đầu tiên | `VIEW-1` | Owner của kết quả UI |
| `requestId` GET angular | `REQ-1` | Phân biệt request đầu tiên |
| `requestId` GET rxjs | `REQ-2` | Phân biệt request mới |
| Logout A | `scopeKey=null,generation=4` | Reset/cancel |
| Đăng nhập user B | `ACCOUNT-B/TENANT-1,generation=5` | Phiên mới |
| `viewId` tiếp theo | `VIEW-2` | Không được nhận kết quả VIEW-1 |
| `requestId` GET B | `REQ-3` | Request thuộc B/gen5 |

Đây là metadata **correlation trong frontend**, không phải token xác thực hay quyền truy cập. Backend phải độc lập kiểm auth/session/tenant. Không bao giờ cho `scopeKey` tự khai trong request body hoặc NgRx action trở thành chứng cứ phân quyền server.

### 2.2. Timeline mang tính hợp đồng

```text
T0   A/gen3 mở VIEW-1.
T1   Request REQ-1 tìm "angular" đang pending.
T2   Request REQ-2 tìm "rxjs" thay thế REQ-1.
T3   API trả "rxjs" -> [P-202], UI success.
T4   A refresh "ngrx" -> REQ-4 pending.
T5   Logout A -> signed-out gen4; cancel REQ-4, clear private rows.
T6   Một producer ngoài Effect gửi outcome cũ REQ-4/A/gen3.
T7   B/gen5 mở VIEW-2, request REQ-3 "ngrx".
T8   Stale ViewClosed(VIEW-1) phát trong khi REQ-3 pending.
T9   REQ-3 trả [P-303] và được UI B chấp nhận.
```

Yêu cầu: ở T2, GET R1 bị unsubscribed; T5 clear state và client GET R4; T6 **không** được khôi phục dữ liệu A; T8 **không** được cancel GET R3; T9 chỉ hiển thị dữ liệu B/gen5. Test phải chứng minh từng bất biến, không chỉ nhìn UI cuối rồi suy ngược.

## 3. Bản đồ quyết định kiến trúc

```mermaid
flowchart LR
    UI["User intent / Router / Form"] --> CMD["Command event"]
    CMD --> ACTION["NgRx Action hoặc SignalStore method"]
    ACTION --> REDUCER["Canonical state owner"]
    ACTION --> EFFECT["RxJS / NgRx Effect"]
    EFFECT --> API["HttpClient / SDK"]
    API --> OUTCOME["Outcome with request + scope metadata"]
    OUTCOME --> REDUCER
    REDUCER --> PROJ["Selector / computed"]
    PROJ --> VIEW["Angular template / toSignal"]
    AUTH["Auth coordinator"] -->|"SessionChanged"| ACTION
    CANCEL["Cancellation policy"] --> EFFECT
    REDUCER -. "reject stale outcome" .-> OUTCOME
```

Cần tách ba lớp:

1. **Data plane:** nguồn canonical và phép chiếu thuần. Ví dụ `CatalogSearchState` trong Store; `visibleRows` chỉ là selector/computed.
2. **Control plane:** commands, auth/session/view lifecycle, request cancellation, retry và cache invalidation.
3. **I/O boundary:** HTTP, browser storage, SDK, Router, WebSocket; mọi nguồn ngoài đều có adapter/lifecycle owner.

Một lỗi thiết kế rất thường gặp là đặt cả ba vào `effect(() => { ... })`, rồi vừa cập nhật nhiều WritableSignals, vừa subscribe HTTP, vừa navigate và ghi storage. Khi đó naming không còn cho biết một method làm gì, và test rất khó phân biệt ai sở hữu lỗi.

### 3.1. Những câu hỏi bắt buộc trước khi chọn thư viện

- **Thời gian sống của dữ liệu**: một input focus, một component, một route, một session, hay toàn ứng dụng?
- **Số consumers**: một template, nhiều views, hay shared services?
- **Nguồn ghi**: user intent, API, Router, auth coordinator, hay nhiều events?
- **Nhu cầu rollback/replay/debug**: có cần transition log, action tracing, complex multi-source events?
- **Concurrency semantics**: latest-only, ordered, parallel, ignore-while-busy, idempotent mutation?
- **Bảo mật/cache**: dữ liệu private theo user/tenant có phải clear trên logout?
- **Mức độ di trú**: có cần giữ interface `vm$` hoặc `selectSignal` cho consumer cũ?

Không đặt mục tiêu “mọi feature phải dùng NgRx” hay “mọi Observable phải đổi thành Signal”. Chọn abstraction theo hợp đồng, không theo sự mới lạ của API.

## 4. Quy ước naming: tên phải bộc lộ vai trò và owner

### 4.1. Bảng quy ước đặt tên

| Đối tượng | Quy ước | Ví dụ tốt | Tên dễ gây nhầm |
| --- | --- | --- | --- |
| Domain model | Danh từ nghiệp vụ `Product` | `Product` | `Data`, `ItemAny` |
| Transport DTO | Hậu tố `Dto` | `ProductDto` | `Product` cho JSON chưa validate |
| Raw store state | `FeatureState` | `CatalogSearchState` | `data` |
| VM/projection | `FeatureVm` | `CatalogSearchVm` | `stateCopy` |
| Search query | `query` / `normalizedQuery` | `query`, `queryKey` | `text2` |
| Signal field | Tên danh từ/tính chất, không bắt buộc hậu tố | `visibleRows`, `isAvailable` | `visibleRowsSignalCopy` |
| Observable variable | `$` ở cuối | `queryChanges$`, `results$` | `resultsObservable` và `results` trùng vai |
| Private writable source | `_name` hoặc private property | `private readonly _rows` | Hai `rows` writable ở hai tầng |
| Computed | Mô tả giá trị dẫn xuất | `visibleRows`, `totalShownVnd` | `calculateAndStoreRows` |
| Event intent | Quá khứ/event cụ thể | `Search Requested` | `Set Loading True` |
| API outcome | Succeeded/Failed/Cancelled theo contract | `Search Succeeded` | `Data Arrived` |
| Angular Effect class | `FeatureEffects` | `CatalogEffects` | `HelperService` |
| API adapter | `DomainApi` / `Port` | `CatalogApi` | `CommonHttpHelper` |
| Explicit business command | Động từ + object | `search(query)`, `submitOrder(id)` | `process()` |
| Request scope | Tên rõ thứ nguyên | `scopeKey`, `generation` | `user`, `version` |
| Request identity | `requestId` / `viewId` | `REQ-2`, `VIEW-1` | `id` |
| Error state | Loại lỗi có cấu trúc | `SearchFailure`, `error.code` | `errorMessage` làm nguồn duy nhất |
| Cancellation event | Tên ý định/chuyển trạng thái | `Search Cleared`, `View Closed` | `Kill Everything` |

Quy ước `$` dành cho **Observable** mang notifications. Với `signal`/`computed`, dùng accessor `name()` đã bộc lộ reactive read nên **không bắt buộc** thêm hậu tố `Signal` vào mọi field. Trường public API đã dùng `rows$` có thể giữ trong giai đoạn chuyển tiếp, nhưng không tạo `rows$` và `rowsSignal` thành **hai writable owners**.

### 4.2. Đặt tên theo chủ thể phát action

NgRx `createActionGroup` nên nêu **nguồn phát sự kiện**:

- `Catalog Page` phát `Search Requested`, `Search Cleared`.
- `Catalog API` phát `Search Succeeded`, `Search Failed`.
- `Catalog View` phát `Opened`, `Closed`.
- `Auth Coordinator` phát `Session Changed`.

Tên source giúp log/DevTools trả lời: “Ai biết sự kiện đã xảy ra?” Một component không nên tự phát `Search Succeeded` để ép Store có rows khi chưa có API outcome, trừ test cố tình mô phỏng producer cũ.

### 4.3. Tên state là danh từ, không ẩn trạng thái thực thi

Thay:

```ts
// Mơ hồ: data và busy có thể không thuộc cùng request.
interface CatalogState {
  data: unknown[];
  busy: boolean;
  error?: string;
}
```

bằng những loại có nghĩa và ràng buộc:

```ts
interface CatalogSearchVm {
  readonly kind: 'idle' | 'loading' | 'success' | 'error';
  readonly rows: readonly Product[];
  readonly canRetry: boolean;
  readonly message: string | null;
}
```

Đây là **VM giản lược**, còn phần state chuẩn chặt chẽ sẽ dùng **discriminated union** ở mục 8. Không để `message` trở thành nguồn lỗi duy nhất: bản dịch/UX không phải điều kiện logic của retry.

### 4.4. Tên cho “sự kiện đã xảy ra” không phải “lệnh tắt state flag”

```text
Đúng:
  Search Requested(query, stamp)
  Search Succeeded(rows, stamp)
  Search Failed(failure, stamp)
  View Closed(viewId)
  Session Changed(scopeKey, generation)

Khó review:
  Set Loading True
  Put Result Array
  Set Error Null
  Set Busy False
```

Thực thi một intent có thể tác động nhiều field trong **một reducer transition**. Các actions kiểu `SetLoadingTrue`/`SetRows` buộc Effect/component phối hợp nhiều writes rời rạc, tạo state tổ hợp sai.

## 5. Ownership: một quyền ghi cho một dữ kiện

### 5.1. Ownership matrix

| Dữ kiện | Canonical owner | Lifetime | Ai được ghi? | Dẫn xuất/consumer |
| --- | --- | --- | --- | --- |
| Session/account/tenant | Auth coordinator/root auth state | Session | Auth transitions đã xác thực | `canSearch`, `scopeKey` |
| Query đang gõ chưa submit | FormControl/local Signal | Component | UI form commands | Validation/disabled button |
| Query đã commit nếu URL là source | Angular Router | Navigation/history | Navigation command | `queryParamMap` → adapter |
| Query đã commit nếu Store là source | Catalog reducer | View/feature | `Search Requested` | Selector/VM |
| API results private | Catalog state owner | View+session | API accepted outcomes | `visibleRows`, count |
| Loading/error | Cùng request-state owner | Request | Reducer/request state machine | Spinner/error UI |
| Selection còn hợp lệ | Local `linkedSignal` hoặc reducer | View | User selection + source reset | `selectedProduct` |
| Cart shared | Account-scoped Store | Account/session | Cart commands | Total cart, badges |
| HTTP subscription | Effect/service owning GET | Request/view | RxJS operator/teardown | UI outcome |
| Persisted cache | Cache adapter có partition | TTL + auth scope | Cache policy | Revalidate/seed |
| Backend price/stock | Server | Domain transaction | Backend authorized write | Snapshot trong UI |

Mỗi hàng có thể có **nhiều readers**, nhưng chỉ nên có **một canonical write policy**. Một adapter read-only có thể phản chiếu dữ liệu sang format khác; nó không được tự phát sinh một nguồn chỉnh sửa cạnh tranh.

### 5.2. Phạm vi provider quyết định thời gian sống

- **Component provider:** phù hợp draft/filter/selection độc lập cho một component instance. Hủy component thì state/service instance có thể teardown theo `DestroyRef`.
- **Route provider:** phù hợp state dùng chung trong một nhánh route, nhưng **đừng giả route injector tự hủy ngay khi navigate**: Router có thể giữ injectors, và `RouteReuseStrategy` có thể detach component để reattach.
- **Root provider:** phù hợp auth/cart/shared cache hoặc NgRx root feature; không bị hủy khi chỉ đóng một page.
- **Server-owned:** dữ liệu authoritative, quyền truy cập, idempotency và transaction; frontend chỉ giữ snapshot và giao tiếp bằng API.

Nếu dùng root NgRx Store giữ kết quả riêng của view, **view close phải dispatch reset rõ**. Nếu dùng route-provided SignalStore, cần kiểm route reuse/lifecycle đúng version. Logout cần reset **mọi private data owner**, không chỉ xóa DOM.

### 5.3. Không dùng hai WritableSignals để “luôn bằng nhau”

```ts
// Phản ví dụ: hai nguồn ghi cạnh tranh.
readonly storeRows = this.store.selectSignal(selectRows);
readonly rowsCopy = signal<readonly Product[]>([]);

constructor() {
  effect(() => this.rowsCopy.set(this.storeRows()));
}
```

`rowsCopy` không có ý nghĩa mới; nó là bản sao được cập nhật theo scheduling của effect. Dùng `storeRows` trực tiếp hoặc một `computed` projection. Nếu người dùng có draft đang chỉnh sửa, gọi nó là `draftRows` và định nghĩa thời điểm commit/reset, không gọi là `rowsCopy`.

### 5.4. Đọc Signal/Observable là adapter, không chuyển ownership

`toSignal(results$, {initialValue})` tạo **read model** từ Observable; `toObservable(querySignal)` tạo stream của **giá trị trạng thái mới nhất**, có thể coalesce updates. Không tự biến mỗi `signal.set` thành một event được bảo toàn. Các lệnh phải xử lý từng lần (submit order, save draft, analytics per click) cần **command/action stream** hoặc method có hợp đồng riêng.

## 6. Bản quy ước một trang cho team

Một feature Angular reactive mới phải khai báo tối thiểu:

1. **Tên feature và nguồn:** `catalogSearch` giữ kết quả tìm kiếm, không giữ cart hay auth.
2. **Public read API:** `selectCatalogSearchVm`/`vm`, `visibleRows` và `count` là readonly.
3. **Public commands:** `searchRequested`, `searchCleared`, `viewClosed`; auth reset từ coordinator.
4. **State owner:** root Store cho ví dụ này; viewId và generation phân vùng dữ liệu.
5. **Request states:** `idle/loading/success/error`, success empty khác error.
6. **Error taxonomy:** các mã lỗi có type; UI message là projection, không là nguồn logic.
7. **Concurrency policy:** GET search latest-only; mutation command khác có policy riêng.
8. **Cancellation policy:** cancel khi query mới hợp lệ, clear, view close, session change; không cancel do stale lifecycle event.
9. **Stale acceptance:** reducer kiểm requestId+viewId+scopeKey+generation+query.
10. **Testing contract:** pure reducer, selectors, Effects+HTTP, component lifecycle, auth reset và retry.
11. **Migration contract:** một writer tại một thời điểm, có adapter đọc ngược cho consumers cũ, có rollback flag.
12. **Security contract:** backend authz và transaction; không tin action scope để cấp quyền.

Bảng này sẽ được cụ thể hóa bằng code và test trong các phần tiếp theo.

## 7. Quy ước state machine: không để những boolean mâu thuẫn

### 7.1. Phản ví dụ khi mọi cờ đều writable

```ts
interface OldSearchState {
  readonly loading: boolean;
  readonly loaded: boolean;
  readonly errorMessage: string | null;
  readonly rows: readonly Product[];
}
```

Với bốn field không có ràng buộc, code có thể tạo:

- `loading=true` và `loaded=true` dù không có chính sách stale-while-revalidate.
- `errorMessage='Mất mạng'` nhưng `loaded=true`.
- `rows=[]` không biết là **chưa tìm**, **tìm thành công không có kết quả**, **bị lỗi** hay **vừa logout**.
- GET A hoàn tất sau GET B và đặt `loading=false` dù B vẫn pending.

Đừng chỉ thêm một effect để “đồng bộ flags”. Cần một **trạng thái có loại** để các tổ hợp sai không thể tạo dễ dàng.

### 7.2. Union cho một request search

```ts
// catalog-state.ts
export interface Product {
  readonly id: string;
  readonly name: string;
  readonly priceVnd: number;
  readonly stock: number;
}

export type SearchFailure =
  | {
      readonly category: 'transport';
      readonly code: 'offline' | 'timeout' | 'server';
      readonly retryable: boolean;
    }
  | {
      readonly category: 'access';
      readonly code: 'unauthenticated' | 'forbidden';
      readonly retryable: false;
    }
  | {
      readonly category: 'domain';
      readonly code: 'invalid-query';
      readonly retryable: false;
    }
  | {
      readonly category: 'contract';
      readonly code: 'invalid-response';
      readonly retryable: false;
    }
  | {
      readonly category: 'unexpected';
      readonly code: 'unknown';
      readonly retryable: false;
    };

export type SearchState =
  | {
      readonly kind: 'idle';
      readonly query: '';
    }
  | {
      readonly kind: 'loading';
      readonly query: string;
      readonly requestId: string;
    }
  | {
      readonly kind: 'success';
      readonly query: string;
      readonly rows: readonly Product[];
    }
  | {
      readonly kind: 'error';
      readonly query: string;
      readonly failure: SearchFailure;
    };

export interface CatalogState {
  readonly scopeKey: string | null;
  readonly generation: number;
  readonly activeViewId: string | null;
  readonly search: SearchState;
}

export const emptySearch = (): SearchState => ({
  kind: 'idle',
  query: ''
});

export const initialCatalogState: CatalogState = {
  scopeKey: null,
  generation: 0,
  activeViewId: null,
  search: emptySearch()
};

export interface RequestStamp {
  readonly requestId: string;
  readonly viewId: string;
  readonly scopeKey: string;
  readonly generation: number;
  readonly query: string;
}
```

#### Invariant của union

| `kind` | Điều chắc chắn đúng | Điều không nên kết luận |
| --- | --- | --- |
| `idle` | Chưa có search active trong view | User có thể đang đăng xuất; kiểm scope riêng |
| `loading` | Có query và requestId active | Không có nghĩa HTTP luôn chưa gửi xong server-side |
| `success` | API đã trả một tập rows hợp lệ | `rows=[]` không phải lỗi |
| `error` | Có failure thuộc query active gần nhất | Không giữ bí mật/stacktrace trong UI field |

Ở ví dụ này, **kết quả cũ được clear khi bắt đầu request mới**. Nếu sản phẩm muốn giữ rows cũ trong lúc revalidate, dùng một variant `refreshing` rõ nghĩa:

```ts
// Biến thể chính sách khác, KHÔNG trộn vào type ví dụ:
type Refreshing = {
  kind: 'refreshing';
  query: string;
  requestId: string;
  previousRows: readonly Product[];
};
```

Khi đó UI phải phân biệt **“Đang kiểm tra lại, dữ liệu cũ”** với “Kết quả mới”. Không giữ rows cũ ẩn trong state rồi render tùy hứng; ghi rõ cache freshness, UX và auth invalidation.

### 7.3. Cancellation là transition, không mặc định là error

Nếu user nhập query B thay A, A bị cancel và B thành `loading`. Không tạo `Search Failed('cancelled')` của A để UI hiện toast. Nếu user clear query, state sang `idle`; nếu logout, state sang `idle` và `scopeKey=null`; nếu view đóng, `activeViewId=null`.

Chỉ dùng trạng thái `cancelled` riêng khi sản phẩm thực sự muốn hiển thị/ghi nhận kết quả “Người dùng đã hủy thao tác” (ví dụ upload file có nút Cancel). Trong search latest-only, cancellation thường là **lifecycle control**, không phải lỗi phải hiện.

### 7.4. Quá trình di trú nên giữ một type canonical

Nếu code cũ có `loading$`/`rows$`/`error$`, có thể tạm tạo **read-only selectors** tương thích từ một `SearchState` union, nhưng không giữ cả ba BehaviorSubjects được ghi riêng. Cách đó giảm nguy cơ hai thế hệ code tạo tổ hợp state không hợp lệ.

## 8. Quy ước lỗi: taxonomy, retry và thông báo an toàn

### 8.1. Phân loại lỗi theo nơi phát sinh

| Loại | Ví dụ | Chủ sở hữu phát hiện | Hành vi UI | Retry |
| --- | --- | --- | --- | --- |
| Transport offline | HTTP status 0, mất mạng | API adapter | Thông báo kết nối | Có thể, khi online |
| Timeout | Deadline của HTTP/search hết | API/Effect timeout policy | Thử lại | Thường có giới hạn |
| Server 5xx | 503 tạm thời | API adapter | “Dịch vụ tạm bận” | Có thể backoff |
| Auth 401 | Session hết hạn/không được xác thực | Auth/API adapter | Chuyển sang auth flow phù hợp | Không retry GET vô hạn |
| Access 403 | Không có quyền | Backend/API adapter | Thông báo quyền | Không retry tự động |
| Domain 400/422 | Query không hợp lệ | Backend validation | Hiển thị theo input | Sau khi sửa |
| Contract invalid response | JSON thiếu field/kiểu sai | DTO parser | Lỗi dữ liệu | Không retry mù quáng |
| Programming bug | Null deref, invariant crash | Test/monitoring | Fallback an toàn | Không xem như HTTP retry thông thường |

Đừng gửi raw server `message` thẳng ra UI nếu nó có thể chứa PII, dữ liệu nội bộ hoặc thông tin nhạy cảm. Lưu mã lỗi **ổn định**, map sang i18n message tại presentation layer. Logging/telemetry phải scrub sensitive data và theo chính sách dữ liệu.

### 8.2. Adapter nên validate response runtime

`HttpClient.get<Product[]>(url)` chỉ là lời hứa TypeScript về type, **không validate JSON từ network**. Một API boundary có thể dùng schema validator hoặc parser tường minh:

```ts
// catalog-api.ts — parser minh họa
export class InvalidResponseError extends Error {
  constructor() {
    super('invalid-response');
  }
}

export function parseProducts(
  payload: unknown
): readonly Product[] {
  if (!Array.isArray(payload)) {
    throw new InvalidResponseError();
  }

  return payload.map((entry: unknown): Product => {
    if (!entry || typeof entry !== 'object') {
      throw new InvalidResponseError();
    }

    const row = entry as Record<string, unknown>;
    const { id, name, priceVnd, stock } = row;

    if (
      typeof id !== 'string' ||
      id.length === 0 ||
      typeof name !== 'string' ||
      typeof priceVnd !== 'number' ||
      !Number.isSafeInteger(priceVnd) ||
      priceVnd < 0 ||
      typeof stock !== 'number' ||
      !Number.isSafeInteger(stock) ||
      stock < 0
    ) {
      throw new InvalidResponseError();
    }

    return {
      id,
      name,
      priceVnd,
      stock
    };
  });
}
```

Đây là schema tối giản. Production cần kiểm thêm giới hạn độ dài, allowed enum, URL, đơn vị tiền, pagination, các field bắt buộc, cùng contract với backend. Phân biệt **server DTO** (có thể chứa field tùy chọn/legacy) và **domain Product** đã validate; không dùng `as Product[]` để bỏ qua runtime boundary.

### 8.3. Map lỗi từ adapter thành error code

```ts
// catalog-errors.ts
import { HttpErrorResponse } from '@angular/common/http';
import { SearchFailure } from './catalog-state';
import {
  InvalidResponseError
} from '../data/catalog-api';

export function mapSearchFailure(
  error: unknown
): SearchFailure {
  if (error instanceof InvalidResponseError) {
    return {
      category: 'contract',
      code: 'invalid-response',
      retryable: false
    };
  }

  if (error instanceof HttpErrorResponse) {
    if (error.status === 0) {
      return {
        category: 'transport',
        code: 'offline',
        retryable: true
      };
    }

    if (error.status === 401) {
      return {
        category: 'access',
        code: 'unauthenticated',
        retryable: false
      };
    }

    if (error.status === 403) {
      return {
        category: 'access',
        code: 'forbidden',
        retryable: false
      };
    }

    if (error.status === 400 || error.status === 422) {
      return {
        category: 'domain',
        code: 'invalid-query',
        retryable: false
      };
    }

    if (error.status >= 500) {
      return {
        category: 'transport',
        code: 'server',
        retryable: true
      };
    }
  }

  return {
    category: 'unexpected',
    code: 'unknown',
    retryable: false
  };
}
```

Mapping `status=0` thành offline là **giản lược**: trong Angular, status 0 cũng có thể là DNS/CORS/network failure; không suy chắc chắn thiết bị đang offline. Nếu cần “timeout”, phải có timeout policy hoặc nhận code từ adapter; **không** đặt deadline từ một error message string.

Với HTTP 401, `access/unauthenticated` phải được auth coordinator xem xét để refresh credentials hoặc chuyển sang đăng nhập theo chính sách phiên; một request search Effect **không** nên tự quay vòng refresh vô hạn. HTTP 403 nghĩa là đã xác thực nhưng bị từ chối quyền trong contract thông thường. Cả hai cần backend authorization và nên có test riêng; `unexpected/unknown` phải được ghi nhận qua monitoring đã scrub dữ liệu, không âm thầm coi là success empty.

### 8.4. Tránh giấu lỗi lập trình dưới “success empty”

```ts
// Sai: mọi thứ thành [] không phân biệt được lỗi và empty.
catchError(() => of([]));
```

Hậu quả: màn hình “Không tìm thấy sản phẩm” trong lúc server 503, bộ phận vận hành không thấy failure, người dùng không thể retry đúng. Thay bằng `Search Failed` có `failure` và `kind='error'`. Những lỗi lập trình không thuộc kỳ vọng transport cần được ghi nhận, xử lý an toàn và để test/monitoring phát hiện; không đơn giản coi mọi unknown là dữ liệu trống.

## 9. Cancellation: quy ước theo ngữ nghĩa của lệnh

### 9.1. Chọn flattening operator bằng **hợp đồng nghiệp vụ**

| Tình huống | Operator thường phù hợp | Ý nghĩa | Thứ cần test |
| --- | --- | --- | --- |
| Tìm kiếm GET theo query mới nhất | `switchMap` | Hủy subscription của GET trước khi query mới | A bị unsubscribe, chỉ B hiện |
| Lưu tuần tự các commands phụ thuộc thứ tự | `concatMap` | Xếp hàng và thực hiện theo thứ tự | B chỉ bắt đầu sau A hoàn tất |
| Xử lý nhiều tác vụ độc lập được phép song song | `mergeMap` | Chạy đồng thời; completion có thể đảo thứ tự | Kết quả gắn đúng request ID |
| Bỏ double-click khi thao tác đang chạy | `exhaustMap` | Ignored các lệnh mới đến khi inner xong | Không tạo request trùng trong busy window |
| Hủy explicit khi view/auth reset | `takeUntil`/`AbortController`/unsubscribe | Dừng client-side producer khi owner hết hiệu lực | Teardown đúng owner; stale guard vẫn có |

`switchMap` **không** là default an toàn cho mọi POST/PATCH. Ví dụ đặt hàng/ghi tiền có thể đã commit ở server dù client unsubscribe; cần idempotency key và transaction confirmation từ backend.

### 9.2. So sánh timeline operator

Giả sử outer phát A ở frame 0, B ở frame 2. A hoàn tất sau 5 frames kể từ subscribe, B hoàn tất sau 1 frame.

```text
Outer:       A---B
             0   2

switchMap:   A unsub ở 2; B result ở 3.
concatMap:   A result ở 5; B subscribe sau A, result sau đó.
mergeMap:    B result ở 3; A result ở 5.
exhaustMap:  A result ở 5; B bị bỏ vì A đang bận.
```

Từng operator biểu diễn **quyết định sản phẩm**, không chỉ tối ưu hiệu năng. Nếu lệnh “Save Draft” không được bỏ, dùng `exhaustMap` sẽ làm mất những saves giữa lúc busy. Nếu “Search Result” phải latest-only, `mergeMap` có thể khiến response A muộn ghi đè B nếu thiếu guard.

### 9.3. Cần một bảng cancel trigger

| Trigger | Có cancel GET search? | Có xóa state? | Có coi là lỗi? |
| --- | --- | --- | --- |
| Query B **hợp lệ** thay A | Có | Chuyển loading B; clear rows theo policy | Không |
| User bấm “Xóa tìm kiếm” | Có | Sang idle | Không |
| View hiện hành đóng thật | Có | Reset view-scoped state | Không |
| View mới thay view cũ | Có | Reset result cũ | Không |
| Logout/đổi account/tenant | Có | Xóa private rows/cache | Không |
| Action close của **view cũ** | **Không** hủy GET của view mới | **Không** clear view mới | Không |
| Action search có scope/generation sai | **Không** | Không đổi state | Có thể log guard rejection, không user toast |
| GET trả HTTP 503 | Inner complete với failure | Sang error | Có |
| Component destroy nhưng state root dùng chung | Tùy owner/policy; thường phát close | Chỉ reset dữ liệu thuộc view | Không |
| POST đã gửi tới server | Có thể unsubscribe view, **không** coi là rollback | Không suy đã hoàn tác | Xem receipt/server |

### 9.4. Bốn khái niệm hủy khác nhau

1. **Unsubscribe RxJS**: subscriber không nhận emissions mới qua subscription đó.
2. **Client HTTP cancel**: Angular HttpClient có thể abort underlying request khi unsubscribe; test `TestRequest.cancelled` xác minh phía client.
3. **Reject stale outcome**: reducer không ghi kết quả mang metadata không còn active, kể cả producer **khác** vẫn gửi action.
4. **Server cancellation/rollback**: chỉ server/backend protocol có thẩm quyền xác nhận tác vụ dừng, transaction rollback hoặc receipt, không phải một marble test client.

Một kiến trúc đúng thường dùng **cả 1/2 để tiết kiệm tài nguyên** và **3 để bảo đảm đúng state**, còn 4 là contract/backend integration riêng.

### 9.5. Operator timing thuộc RxJS scheduler

`debounceTime(300)` là policy về thời gian **trước khi request bắt đầu**, không đồng nghĩa “hủy ngay khi user gõ lần đầu”. Khi B mới được phát sau debounce, `switchMap` mới unsubscribe A. Nếu UX yêu cầu cắt A ngay lúc gõ B, cần thêm notifier từ raw input hoặc kiểm correlation raw query revision.

Test debounce/retry/backoff nên dùng `TestScheduler.run` với Observable cold/hot, không `sleep(300)`. Angular `fixture.whenStable()` kiểm Angular scheduling, không tự virtual hóa toàn bộ Promise/native timers/HTTP.

## 10. Correlation: request, view, scope, generation và query

### 10.1. Vì sao `requestId` vẫn chưa đủ?

Một request ID do component sinh có thể trùng qua tab/runtime, hoặc cùng tên query có thể có kết quả khác giữa A và B. `RequestStamp` đã được khai báo tại mục 7; dưới đây là **một giá trị minh họa**, không phải khai báo type lần thứ hai:

```ts
const stamp: RequestStamp = {
  requestId: 'REQ-2',
  viewId: 'VIEW-1',
  scopeKey: 'ACCOUNT-A/TENANT-1',
  generation: 3,
  query: 'rxjs'
};
```

Request identity phải được tạo tại command boundary và capture **ngay khi bắt đầu**. Đừng ở `map(success)` lấy `currentUser()` để gắn “owner hiện hành” lên dữ liệu thuộc phiên cũ.

### 10.2. Điều kiện chấp nhận outcome

```text
accepted =
  activeViewId === outcome.viewId
  AND scopeKey !== null
  AND scopeKey === outcome.scopeKey
  AND generation === outcome.generation
  AND search.kind === 'loading'
  AND search.requestId === outcome.requestId
  AND search.query === outcome.query
```

Nhờ đó response REQ-1 sau khi REQ-2 bắt đầu không được ghi; outcome A/gen3 sau logout gen4 hoặc login B/gen5 cũng bị bỏ. Với cùng A login lại gen5, generation vẫn phân biệt được phiên mới/phiên cũ.

### 10.3. Unique ID và source authenticity

- `viewId` unique trong một runtime và không reuse sau khi view đã đóng; một account A/B dùng chung URL không dùng chung view ID.
- `requestId` unique cho từng accepted request; tránh tái dùng ID cũ khi refresh cùng query.
- `generation` do auth coordinator kiểm soát và tăng đơn điệu khi session đổi, không lấy từ form/query param.
- `scopeKey` phản ánh user/tenant đã xác thực, nhưng chỉ là **nhãn client partition**, không phải security authority.
- `query` được chuẩn hóa khi tạo request, outcome dùng lại **chính query đã gửi**.

Nếu ứng dụng hỗ trợ nhiều views catalog song song, một `activeViewId` toàn cục là chưa đủ: chuyển sang `Record<viewId,ViewState>` hoặc state normalized theo owner. Đừng dùng guard một view cho feature cần hai views hoạt động đồng thời.

### 10.4. Auth session thay đổi trong một component còn mounted

Component không tự được tạo lại khi session A→B trong lúc nó vẫn active. Reducer reset owner/view; auth/router coordinator phải phát `View Opened` mới theo policy hoặc mount một component mới. Đừng để Effect cũ tự đọc `scopeKey` mới rồi tiếp tục HTTP đã khởi tạo dưới A.

## 11. Contracts và cấu trúc thư mục minh họa

Đây là **cấu trúc gợi ý**, không phải lệnh tạo thư mục/file trong module hiện tại. Mọi snippet ở các mục sau có thể ghép theo imports cùng tên:

```text
catalog/
  domain/
    catalog-state.ts         # Product, SearchState, SearchFailure
    catalog-errors.ts        # mapSearchFailure
  data/
    catalog-api.ts           # HttpClient + parseProducts
  store/
    catalog.actions.ts       # Page/View/Session/API events
    catalog.reducer.ts       # One canonical writer
    catalog.selectors.ts     # Derived VM and visibleRows
    catalog.effects.ts       # GET, cancellation and retry
  ui/
    catalog-page.component.ts
    catalog-page.component.spec.ts
  tests/
    catalog.reducer.spec.ts
    catalog.integration.spec.ts
  architecture/
    # ADR/contract conventions kept with team docs
```

Quy ước import:

- `domain` không import Angular Router, HTTP hay TestBed.
- `reducer` không gọi HTTP, Date.now, localStorage, navigate.
- `selector` không dispatch Action hoặc subscribe.
- `effect` giao tiếp API và phát **outcome action**, không dùng `tap` tự gọi `store.dispatch` tùy tiện khi đã tạo dispatching Effect.
- `component` chỉ phát intent và đọc VM, không tự tạo bản sao writable của root Store.
- `test` phân biệt pure reducer/selector tests, isolated Effect tests và integration real Store+HTTP.

Các phần tiếp theo sẽ hiện thực hóa cùng một hợp đồng cho state, action, reducer, selector, effect và kiểm thử.

## 12. Actions chuẩn: intent, lifecycle và outcome

### 12.1. Dùng `createActionGroup` theo sự kiện thật

```ts
// catalog.actions.ts
import { createActionGroup, props } from '@ngrx/store';
import {
  Product,
  RequestStamp,
  SearchFailure
} from '../domain/catalog-state';

export interface ViewStamp {
  readonly viewId: string;
  readonly scopeKey: string;
  readonly generation: number;
}

export const SessionActions = createActionGroup({
  source: 'Auth Coordinator',
  events: {
    'Changed': props<{
      scopeKey: string | null;
      generation: number;
    }>()
  }
});

export const CatalogViewActions = createActionGroup({
  source: 'Catalog View',
  events: {
    'Opened': props<ViewStamp>(),
    'Closed': props<ViewStamp>()
  }
});

export const CatalogPageActions = createActionGroup({
  source: 'Catalog Page',
  events: {
    'Search Requested': props<RequestStamp>(),
    'Search Cleared': props<ViewStamp>()
  }
});

export const CatalogApiActions = createActionGroup({
  source: 'Catalog API',
  events: {
    'Search Succeeded': props<
      RequestStamp & {
        rows: readonly Product[];
      }
    >(),
    'Search Failed': props<
      RequestStamp & {
        failure: SearchFailure;
      }
    >()
  }
});
```

Mỗi `Search Requested` mang `RequestStamp` nguyên vẹn. `Search Succeeded/Failed` sao chép lại **metadata request ban đầu**, không đọc current auth ở lúc HTTP callback về. `CatalogViewActions.closed` có cả scope/generation để một view cũ không đóng nhầm view trùng ID thuộc phiên khác.

### 12.2. Action names phải tương ứng transition

| Action | Ý định/sự kiện | Reducer transition mong muốn |
| --- | --- | --- |
| `Session Changed` | Auth coordinator xác nhận phiên mới | Reset private state, thay scope/generation |
| `View Opened` | Một catalog view hợp lệ được active | Đặt active view, search idle |
| `Search Requested` | User/search coordinator commit query | Loading với requestId mới |
| `Search Cleared` | User clear query hiện hành | Idle và cancel GET |
| `Search Succeeded` | API trả dữ liệu hợp lệ | Success nếu request stamp còn active |
| `Search Failed` | API xác nhận lỗi đã phân loại | Error nếu request stamp còn active |
| `View Closed` | Owner view hết hiệu lực | Reset view; giữ auth session |

Một `Search Failed` không được dùng để báo user “đã xóa query”: cancellation không phải failure. Một `Session Changed` có generation cũ phải bị bỏ, không rollback session mới.

### 12.3. Event có thể bị replay: định nghĩa khả năng idempotent

Demo giả định auth coordinator phát `generation` tăng đơn điệu khi đổi phiên và `requestId` không lặp cho **accepted requests**. Nếu product có action replay/offline queue, thiết kế idempotency/duplicate command policy riêng. Một Effect chỉ đọc **state sau reducer** có thể biết current request stamp, nhưng **không tự chứng minh action trùng ID vừa được reducer chấp nhận**; vì vậy ID unique và nguồn phát command đáng tin cậy là một phần hợp đồng.

Với lệnh ghi server, idempotency key phải được backend hỗ trợ; `requestId` frontend chỉ là correlation nếu chưa có server contract.

## 13. Reducer: một writer, guard và transition không mâu thuẫn

### 13.1. Chuẩn hóa query là pure function

Bổ sung vào `catalog-state.ts`:

```ts
export function normalizeQuery(raw: string): string {
  return raw.trim().replace(/\s+/g, ' ')
    .toLocaleLowerCase('vi');
}
```

Ở ví dụ toàn bộ query là ASCII, nên `toLocaleLowerCase('vi')` phù hợp. Với tìm kiếm đa ngôn ngữ, locale folding/Unicode normalization phải được thống nhất với backend/search index; không chỉ dựa vào frontend normalization để đảm bảo hai truy vấn cùng key.

### 13.2. Guard xử lý mọi outcome

```ts
// catalog.reducer.ts
import { createReducer, on } from '@ngrx/store';
import {
  CatalogState,
  RequestStamp,
  SearchState,
  emptySearch,
  initialCatalogState,
  normalizeQuery
} from '../domain/catalog-state';
import {
  CatalogApiActions,
  CatalogPageActions,
  CatalogViewActions,
  SessionActions,
  ViewStamp
} from './catalog.actions';

export function isCurrentView(
  state: CatalogState,
  view: ViewStamp
): boolean {
  return state.scopeKey !== null &&
    state.scopeKey === view.scopeKey &&
    state.generation === view.generation &&
    state.activeViewId === view.viewId;
}

export function isActiveRequest(
  state: CatalogState,
  stamp: RequestStamp
): boolean {
  return isCurrentView(state, stamp) &&
    state.search.kind === 'loading' &&
    state.search.requestId === stamp.requestId &&
    state.search.query === normalizeQuery(stamp.query);
}

export const catalogReducer = createReducer(
  initialCatalogState,

  on(SessionActions.changed, (
    state,
    { scopeKey, generation }
  ): CatalogState => {
    // Auth coordinator phải sinh epoch tăng thật.
    if (generation <= state.generation) return state;

    return {
      scopeKey,
      generation,
      activeViewId: null,
      search: emptySearch()
    };
  }),

  on(CatalogViewActions.opened, (
    state,
    view
  ): CatalogState => {
    if (
      state.scopeKey === null ||
      state.scopeKey !== view.scopeKey ||
      state.generation !== view.generation ||
      view.viewId.length === 0
    ) return state;

    if (state.activeViewId === view.viewId) return state;

    return {
      ...state,
      activeViewId: view.viewId,
      search: emptySearch()
    };
  }),

  on(CatalogViewActions.closed, (
    state,
    view
  ): CatalogState => {
    if (!isCurrentView(state, view)) return state;

    return {
      ...state,
      activeViewId: null,
      search: emptySearch()
    };
  }),

  on(CatalogPageActions.searchCleared, (
    state,
    view
  ): CatalogState => {
    if (!isCurrentView(state, view)) return state;
    if (state.search.kind === 'idle') return state;

    return {
      ...state,
      search: emptySearch()
    };
  }),

  on(CatalogPageActions.searchRequested, (
    state,
    stamp
  ): CatalogState => {
    if (!isCurrentView(state, stamp)) return state;

    const query = normalizeQuery(stamp.query);
    if (
      query.length === 0 ||
      stamp.requestId.length === 0
    ) return state;

    const search: SearchState = {
      kind: 'loading',
      query,
      requestId: stamp.requestId
    };

    return {
      ...state,
      search
    };
  }),

  on(CatalogApiActions.searchSucceeded, (
    state,
    outcome
  ): CatalogState => {
    if (!isActiveRequest(state, outcome)) return state;

    return {
      ...state,
      search: {
        kind: 'success',
        query: normalizeQuery(outcome.query),
        rows: outcome.rows
      }
    };
  }),

  on(CatalogApiActions.searchFailed, (
    state,
    outcome
  ): CatalogState => {
    if (!isActiveRequest(state, outcome)) return state;

    return {
      ...state,
      search: {
        kind: 'error',
        query: normalizeQuery(outcome.query),
        failure: outcome.failure
      }
    };
  })
);
```

### 13.3. Bất biến reducer

1. Sau logout `scopeKey=null`, `activeViewId=null`, `search.kind='idle'`; không còn private rows trong canonical state.
2. `ViewClosed` hợp lệ reset view state nhưng **giữ scope/generation**.
3. `ViewClosed(VIEW-1)` cũ không xóa VIEW-2 đang active.
4. API success/failure phải khớp tất cả stamp fields; stale events trả **chính state cũ**.
5. Loading là một variant có `requestId`; success có `rows` kể cả `[]`; error có `failure`; idle không có `rows`.
6. Reducer không gọi `Date.now()`, API, localStorage hoặc Router. Nếu UI cần timestamp, outcome action phải chứa timestamp do clock adapter/backend đưa, và reducer chỉ chuyển dữ liệu thuần.

### 13.4. Giới hạn của guard theo client metadata

Một actor chạy JavaScript ở client có thể tự dispatch actions có scope giả. Reducer guard bảo vệ **race và consistency**, không cấp quyền. Request thật vẫn được xác thực ở backend. Cùng một product ID có thể được phép xem công khai ở cả hai tài khoản; điều đó không cho phép reuse response private A trong B khi chưa revalidate scope/cache policy.

### 13.5. Nếu dùng `@ngrx/entity`

Với collection normalized, state chứa `ids/entities` từ Entity adapter, còn query/loading/error có thể ở metadata cùng feature. Logout cần `adapter.removeAll` (hoặc reset cả state đúng policy), test **cả ids và entities rỗng**, không chỉ selector `selectAll` đã ẩn rows. Cancellation và stale guard không tự được Entity adapter thực hiện.

## 14. Selector/VM: projection thuần, không lưu duplicate state

### 14.1. `createFeature` và view model

```ts
// catalog.selectors.ts
import {
  createFeature,
  createSelector
} from '@ngrx/store';
import {
  Product,
  SearchFailure
} from '../domain/catalog-state';
import {
  catalogReducer
} from './catalog.reducer';

export const catalogFeature = createFeature({
  name: 'catalog',
  reducer: catalogReducer
});

export interface CatalogSearchVm {
  readonly kind:
    | 'signedOut'
    | 'idle'
    | 'loading'
    | 'success'
    | 'error';
  readonly query: string;
  readonly rows: readonly Product[];
  readonly count: number;
  readonly isEmpty: boolean;
  readonly canSearch: boolean;
  readonly canRetry: boolean;
  readonly failure: SearchFailure | null;
}

export const selectCatalogSearchVm = createSelector(
  catalogFeature.selectCatalogState,
  (state): CatalogSearchVm => {
    const search = state.search;
    const failure = search.kind === 'error'
      ? search.failure
      : null;

    const rows = search.kind === 'success'
      ? search.rows
      : [];

    return {
      kind: state.scopeKey === null
        ? 'signedOut'
        : search.kind,
      query: search.query,
      rows,
      count: rows.length,
      isEmpty: search.kind === 'success' &&
        rows.length === 0,
      canSearch: state.scopeKey !== null &&
        state.activeViewId !== null,
      canRetry: failure?.retryable ?? false,
      failure
    };
  }
);
```

`count` và `isEmpty` là phép chiếu, **không** được lưu thành writable fields rồi Effect đồng bộ với `rows`. Nhờ union, `isEmpty=true` chỉ khi **success + rows=[]**; không nhầm signedOut/idle/error với empty search.

### 14.2. Angular component chỉ đọc Store Signal

```ts
// Fragment trong catalog-page.component.ts:
import { Store } from '@ngrx/store';
import { inject } from '@angular/core';
import {
  selectCatalogSearchVm
} from '../store/catalog.selectors';

private readonly store = inject(Store);

readonly vm = this.store.selectSignal(
  selectCatalogSearchVm
);
```

Không có `effect(() => this.vmCopy.set(this.vm()))`. `selectSignal` cung cấp Signal từ selector; nếu cần `vm$` để tương thích consumer RxJS cũ, `store.select(selectCatalogSearchVm)` là **read adapter** cùng nguồn Store. Không dispatch actions trong selector hay computed.

### 14.3. `linkedSignal` chỉ khi giá trị có quyền ghi riêng

Ví dụ `selectedProductId` vừa được user chọn, vừa phải reset nếu selected item không còn trong `vm().rows`:

```ts
import { linkedSignal } from '@angular/core';
import { Product } from '../domain/catalog-state';

readonly selectedId = linkedSignal<
  readonly Product[],
  string | null
>({
  source: () => this.vm().rows,
  computation: (rows, previous) => {
    const current = previous?.value;

    return current &&
      rows.some(row => row.id === current)
      ? current
      : rows[0]?.id ?? null;
  }
});
```

Đây là local view state có **user override thực**, không phải duplicate copy của Store rows. Nếu selectedId cần chia sẻ toàn app hoặc giữ sau navigation, chọn canonical owner khác và viết reset policy rõ.

## 15. Effect: GET latest-only và cancellation hợp lệ

### 15.1. API adapter

```ts
// catalog-api.ts — cùng file có parseProducts ở mục 8
import { Injectable, inject } from '@angular/core';
import { HttpClient } from '@angular/common/http';
import { Observable, map } from 'rxjs';
import {
  Product
} from '../domain/catalog-state';

@Injectable({ providedIn: 'root' })
export class CatalogApi {
  private readonly http = inject(HttpClient);

  search(query: string): Observable<readonly Product[]> {
    return this.http.get<unknown>(
      '/api/catalog/search',
      { params: { q: query } }
    ).pipe(
      map(parseProducts)
    );
  }
}
```

Các đoạn code `parseProducts` (mục 8) và `CatalogApi` (mục này) được đặt chung file `catalog-api.ts`, nên khi ghép thực tế chỉ dùng **một tập imports** thích hợp. HTTP GET dùng query params đã được normalize; backend vẫn phải validate tham số và kiểm quyền.

### 15.2. Tránh phản ứng với action không được reducer chấp nhận

NgRx Effect thường nhận action **sau khi reducer đã xử lý**, nhưng mọi action dispatch vẫn đi qua stream kể cả khi reducer trả nguyên state cũ. Nếu viết:

```ts
// Phản ví dụ: stale ViewClosed cũng làm switchMap
// chuyển sang EMPTY và hủy GET hiện hành.
actions$.pipe(
  ofType(
    CatalogPageActions.searchRequested,
    CatalogViewActions.closed
  ),
  switchMap(event =>
    event.type === CatalogViewActions.closed.type
      ? EMPTY
      : api.search(event.query)
  )
);
```

một `ViewClosed(VIEW-1)` muộn có thể hủy GET của VIEW-2 dù reducer đã từ chối close. Quy tắc: **lọc accepted search trước `switchMap`**, còn cancellation cho view/session phải **chỉ nhắm owner thực sự bị chấm dứt**.

### 15.3. Effect có kết quả, lỗi và notifier hủy rõ ràng

```ts
// catalog.effects.ts
import { Injectable, inject } from '@angular/core';
import {
  Actions,
  createEffect,
  ofType
} from '@ngrx/effects';
import {
  concatLatestFrom
} from '@ngrx/operators';
import { Store } from '@ngrx/store';
import {
  catchError,
  filter,
  map,
  merge,
  of,
  switchMap,
  takeUntil
} from 'rxjs';
import {
  CatalogApi
} from '../data/catalog-api';
import {
  mapSearchFailure
} from '../domain/catalog-errors';
import {
  RequestStamp,
  normalizeQuery
} from '../domain/catalog-state';
import {
  CatalogApiActions,
  CatalogPageActions,
  CatalogViewActions,
  SessionActions
} from './catalog.actions';
import {
  isActiveRequest
} from './catalog.reducer';
import {
  catalogFeature
} from './catalog.selectors';

@Injectable()
export class CatalogEffects {
  private readonly actions$ = inject(Actions);
  private readonly store = inject(Store);
  private readonly api = inject(CatalogApi);

  readonly search$ = createEffect(() =>
    this.actions$.pipe(
      ofType(CatalogPageActions.searchRequested),

      // Đọc state sau reducer để bỏ invalid commands
      // trước khi switchMap hủy inner hiện hành.
      concatLatestFrom(() =>
        this.store.select(
          catalogFeature.selectCatalogState
        )
      ),
      filter(([action, state]) =>
        isActiveRequest(state, action)
      ),

      switchMap(([action]) => {
        const stamp: RequestStamp = {
          requestId: action.requestId,
          viewId: action.viewId,
          scopeKey: action.scopeKey,
          generation: action.generation,
          query: normalizeQuery(action.query)
        };

        const cancel$ = merge(
          // Clear/close của CHÍNH view, không phải
          // event của một view khác.
          this.actions$.pipe(
            ofType(
              CatalogPageActions.searchCleared,
              CatalogViewActions.closed
            ),
            filter(event =>
              event.viewId === stamp.viewId &&
              event.scopeKey === stamp.scopeKey &&
              event.generation === stamp.generation
            )
          ),

          // Một session generation mới chấm dứt
          // request thuộc generation cũ.
          this.actions$.pipe(
            ofType(SessionActions.changed),
            filter(event =>
              event.generation > stamp.generation
            )
          ),

          // View MỚI được reducer chấp nhận, thay
          // thế view đang sở hữu request này.
          this.actions$.pipe(
            ofType(CatalogViewActions.opened),
            concatLatestFrom(() =>
              this.store.select(
                catalogFeature.selectCatalogState
              )
            ),
            filter(([event, state]) =>
              event.viewId !== stamp.viewId &&
              state.activeViewId === event.viewId &&
              state.scopeKey === event.scopeKey &&
              state.generation === event.generation
            )
          )
        );

        return this.api.search(stamp.query).pipe(
          map(rows =>
            CatalogApiActions.searchSucceeded({
              ...stamp,
              rows
            })
          ),
          catchError(error =>
            of(CatalogApiActions.searchFailed({
              ...stamp,
              failure: mapSearchFailure(error)
            }))
          ),
          takeUntil(cancel$)
        );
      })
    )
  );
}
```

**Hợp đồng của Effect:**

- **Accepted SearchRequested B** → `switchMap` unsubscribe GET A.
- **SearchCleared/Closed** đúng view và session → `takeUntil` cắt client GET.
- **SessionChanged generation mới** → cancel request phiên cũ.
- **ViewOpened của view mới được reducer nhận** → cancel request view cũ.
- **Stale ViewClosed của view cũ** không khớp stamp GET mới → không hủy.
- **Stale SessionChanged generation cũ** không hủy GET thuộc session mới.
- Success/failure mang nguyên metadata stamp khi request bắt đầu.
- `catchError` đặt **trong inner API stream**, nên một HTTP 503 không chấm dứt toàn bộ Effect Actions stream.

Đây là một **phương án minh họa**, không phải framework tự bảo đảm mọi cancellation policy. Trong một hệ thống có thêm `RouteReuseStrategy`, nhiều catalog views đồng thời hoặc command replay, cần mở rộng owner model/cancel triggers và test tương ứng. Dù đã cancel, reducer guard vẫn cần thiết khi có producer khác phát outcome.

### 15.4. Một điều kiện biên của post-reducer state

`isActiveRequest(state,action)` lọc action có stamp sai; tuy nhiên nếu cùng `requestId` bị dispatch hai lần liên tiếp và state vẫn có cùng stamp, check sau reducer **không tự phân biệt duplicate**. Quy ước demo bắt buộc requestId **mới cho mỗi accepted search**, sinh tại command boundary; nếu dự án có queue/replay, bổ sung command dedupe/idempotency logic và test riêng trước khi gửi HTTP.

Tương tự, `Search Cleared` trong demo là **user command đồng bộ của view hiện hành**, chỉ mang view/scope/generation. Nếu kiến trúc cho phép một command clear bị **đưa vào queue rồi phát rất muộn** trong cùng view, stamps ấy chưa đủ để bảo vệ request mới: thêm `expectedRequestId` hoặc `intentSequence`, và yêu cầu reducer lẫn cancel notifier kiểm nó trước khi clear/hủy. Đừng dùng chính sách “mọi clear cũ đều được quyền xóa request hiện hành” khi có nhiều producer bất đồng bộ.

### 15.5. Tại sao không gọi `unsubscribe` và coi xong?

`takeUntil(cancel$)` hủy Observable/HTTP client của pipeline. Nhưng Promise ngoài pipeline, cache callback hoặc Effect khác có thể dispatch `SearchSucceeded` muộn. Reducer chỉ nhận outcome trùng requestId+viewId+scopeKey+generation+query đang loading. Hai lớp **cancellation** và **state acceptance** là bổ sung nhau, không thay thế nhau.

### 15.6. Quy tắc retry

Với GET an toàn để retry, có thể dùng `retry({count:2,delay:(_,index)=>timer(...)} )` **bên trong** HTTP inner trước catchError; phải đặt deadline, backoff, jitter và `Retry-After` policy theo backend. Nhưng không retry 403/validation/invalid-response như lỗi mạng. Khi logout/view close, notifier vẫn phải **unsubscribe toàn bộ chuỗi retry**, không để timer tiếp tục chạy sau khi owner chết.

Với POST mutation, retry tự động không an toàn nếu backend không có idempotency key và receipt contract. Operator và retry policy phải được ghi ở ADR, không được mặc định mọi network error đều retry.

## 16. Angular component: phát command, không tự quản lý HTTP ngầm

### 16.1. Provider registration cho phương án root

```ts
// app.config.ts — root Store demo
import {
  ApplicationConfig
} from '@angular/core';
import {
  provideHttpClient
} from '@angular/common/http';
import {
  provideStore
} from '@ngrx/store';
import {
  provideEffects
} from '@ngrx/effects';
import { catalogReducer } from './store/catalog.reducer';
import { CatalogEffects } from './store/catalog.effects';

export const appConfig: ApplicationConfig = {
  providers: [
    provideHttpClient(),
    provideStore({ catalog: catalogReducer }),
    provideEffects(CatalogEffects)
  ]
};
```

Đây là lựa chọn để minh họa root Store + view-owned results. Nếu dự án đăng ký feature route-level với `provideState`, **không đăng ký lại cùng feature key ở root**; phải xác định hiệu lực registration và route injector cleanup theo version. Root Store không tự reset khi component bị hủy.

### 16.2. Một source tạo IDs tại command boundary

```ts
// catalog-ids.ts
import { Injectable } from '@angular/core';

@Injectable({ providedIn: 'root' })
export class CatalogIds {
  private nextNumber = 0;

  next(prefix: string): string {
    this.nextNumber += 1;
    return prefix + '-' + this.nextNumber;
  }
}
```

Đây là ID **unique trong một app runtime** cho mục đích minh họa. Với cross-tab/idempotency, cần ID strategy thích hợp và server contract. Không sinh ID trong reducer vì reducer phải thuần.

### 16.3. Component minh họa lifecycle và UI

```ts
// catalog-page.component.ts
import {
  ChangeDetectionStrategy,
  Component,
  DestroyRef,
  OnInit,
  inject
} from '@angular/core';
import { Store } from '@ngrx/store';
import {
  CatalogPageActions,
  CatalogViewActions,
  ViewStamp
} from '../store/catalog.actions';
import {
  catalogFeature,
  selectCatalogSearchVm
} from '../store/catalog.selectors';
import {
  normalizeQuery
} from '../domain/catalog-state';
import {
  CatalogIds
} from './catalog-ids';

@Component({
  selector: 'app-catalog-page',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <label for="search-term">Tìm sản phẩm</label>
    <input id="search-term" #term />
    <button type="button"
      [disabled]="!vm().canSearch"
      (click)="search(term.value)"
    >Tìm</button>
    <button type="button"
      [disabled]="!vm().canSearch"
      (click)="clear()"
    >Xóa</button>

    @if (vm().kind === 'signedOut') {
      <p>Đăng nhập để tìm kiếm.</p>
    } @else if (vm().kind === 'loading') {
      <p role="status">Đang tìm {{ vm().query }}</p>
    } @else if (vm().kind === 'error') {
      <p role="alert">Không thể tải kết quả.</p>
      @if (vm().canRetry) {
        <button type="button" (click)="retry()">Thử lại</button>
      }
    } @else if (vm().kind === 'success') {
      @if (vm().isEmpty) {
        <p>Không tìm thấy sản phẩm.</p>
      } @else {
        <p id="count">{{ vm().count }} sản phẩm</p>
        @for (item of vm().rows; track item.id) {
          <p class="product" [attr.data-id]="item.id">
            {{ item.name }}
          </p>
        }
      }
    }
  `
})
export class CatalogPageComponent implements OnInit {
  private readonly store = inject(Store);
  private readonly ids = inject(CatalogIds);
  private readonly destroyRef = inject(DestroyRef);

  readonly viewId = this.ids.next('VIEW');
  readonly state = this.store.selectSignal(
    catalogFeature.selectCatalogState
  );
  readonly vm = this.store.selectSignal(
    selectCatalogSearchVm
  );

  private opened: ViewStamp | null = null;

  constructor() {
    this.destroyRef.onDestroy(() => {
      if (this.opened !== null) {
        this.store.dispatch(CatalogViewActions.closed(
          this.opened
        ));
      }
    });
  }

  ngOnInit(): void {
    const state = this.state();
    if (state.scopeKey === null) return;

    this.opened = {
      viewId: this.viewId,
      scopeKey: state.scopeKey,
      generation: state.generation
    };
    this.store.dispatch(
      CatalogViewActions.opened(this.opened)
    );
  }

  search(rawQuery: string): void {
    const state = this.state();

    if (
      state.scopeKey === null ||
      state.activeViewId !== this.viewId
    ) return;

    const query = normalizeQuery(rawQuery);
    const view = {
      viewId: this.viewId,
      scopeKey: state.scopeKey,
      generation: state.generation
    };

    if (query.length === 0) {
      this.store.dispatch(
        CatalogPageActions.searchCleared(view)
      );
      return;
    }

    this.store.dispatch(
      CatalogPageActions.searchRequested({
        ...view,
        query,
        requestId: this.ids.next('REQ')
      })
    );
  }

  clear(): void {
    const state = this.state();
    if (
      state.scopeKey === null ||
      state.activeViewId !== this.viewId
    ) return;

    this.store.dispatch(
      CatalogPageActions.searchCleared({
        viewId: this.viewId,
        scopeKey: state.scopeKey,
        generation: state.generation
      })
    );
  }

  retry(): void {
    if (!this.vm().canRetry) return;
    this.search(this.vm().query);
  }
}
```

`DestroyRef.onDestroy` phát `ViewClosed` khi component **thực sự** bị destroy. Nếu route bị detach theo custom `RouteReuseStrategy`, component có thể còn sống: cần event deactivate/detach riêng nếu policy muốn clear dữ liệu ngay khi rời màn hình. `ngOnInit` ở demo mở view khi auth đã xác thực; nếu auth login **sau khi component mounted**, coordinator phải mở view hoặc recreate component theo policy.

### 16.4. Chia lifecycle cho root và view

- Root Store/Effects sống dài hơn component, nên `ViewClosed` reset view-scoped search.
- Logout là `Session Changed` từ auth coordinator, không phải trách nhiệm của component hiện hành.
- Component không gọi `http.get(...).subscribe` thủ công; Effect sở hữu request.
- View có thể retry sau lỗi bằng **requestId mới**, không tái sử dụng outcome của request cũ.
- Back/Forward và Router params cần input/committed URL policy riêng; không tạo hai effects đối xứng URL↔Store.

**Lưu ý:** Mẫu code ở trên trình bày các file khác nhau trong một lesson. Khi tích hợp phải giữ một source id, một set imports cho mỗi file, và đảm bảo auth/session/view activation phù hợp Router thực tế.

## 17. Chọn Signals, SignalStore, RxJS hay NgRx bằng ownership

Không có một bảng “NgRx tốt hơn Signals” tuyệt đối. Trong một ứng dụng lớn, chúng phục vụ các loại vấn đề khác nhau.

### 17.1. Bảng tiêu chí lựa chọn

| Bài toán | Lựa chọn đầu tiên cần xem xét | Vì sao |
| --- | --- | --- |
| Toggle/expanded panel, draft trong một component | Local `signal/computed` | Ít boilerplate, owner rõ |
| Selection đổi khi options đổi, vẫn cho user chọn | `linkedSignal`/state machine | Có reset/preserve policy |
| Async query của một page đơn giản | RxJS pipeline + `toSignal`/component service | Operator điều phối HTTP, owner view |
| State theo route có nhiều components con | Route service hoặc SignalStore | Chia sẻ vừa đủ scope |
| State phức tạp có nhiều actions, producers và debug/audit nhu cầu | NgRx Store/Effects | Reducer transitions và selectors tập trung |
| Domain cache normalized, nhiều screens | NgRx Entity/Store hoặc shared cache có policy | Identity, invalidation, selectors |
| Event command mỗi click phải được giữ | Subject/NgRx Action/command method | State Signal không là event ledger |
| HTTP retry/debounce/cancel | RxJS operators | Có semantics scheduler và subscription |
| External imperative SDK/storage/chart | Angular `effect`/port/after-render hook | Side effect ra ngoài reactive graph |

Quy tắc: **không đưa state lên root chỉ vì hai dòng code cùng đọc nó**. Nếu lifetime một view là đủ, local hoặc route-scoped state phù hợp hơn; khi state/private cache phải chia sẻ giữa nhiều views hoặc có nhiều producers, global Store có thể đáng giá.

### 17.2. Một ví dụ local Signals không cần NgRx

```ts
import { computed, signal } from '@angular/core';
import { Product } from '../domain/catalog-state';

export class LocalFilterModel {
  private readonly source =
    signal<readonly Product[]>([]);

  readonly rows = this.source.asReadonly();
  readonly onlyInStock = signal(false);

  readonly visible = computed(() =>
    this.rows().filter(p =>
      !this.onlyInStock() || p.stock > 0
    )
  );

  readonly count = computed(() =>
    this.visible().length
  );

  replaceRows(rows: readonly Product[]): void {
    this.source.set([...rows]);
  }
}
```

Không có `effect(() => count.set(visible().length))`. `count` là dẫn xuất. Nếu rows đã nằm trong root Store, component có thể dùng selector/`selectSignal` và **không** tạo LocalFilterModel với một writable copy như trên.

### 17.3. SignalStore: state, computed, commands tách riêng

```ts
// catalog-filter.signal-store.ts
import { computed } from '@angular/core';
import {
  patchState,
  signalStore,
  withComputed,
  withMethods,
  withState
} from '@ngrx/signals';
import {
  Product,
  normalizeQuery
} from '../domain/catalog-state';

interface FilterState {
  readonly rows: readonly Product[];
  readonly query: string;
  readonly onlyInStock: boolean;
}

export const CatalogFilterStore = signalStore(
  withState<FilterState>({
    rows: [],
    query: '',
    onlyInStock: false
  }),

  withComputed(({ rows, query, onlyInStock }) => ({
    visible: computed(() => {
      const q = normalizeQuery(query());

      return rows().filter(product =>
        product.name.toLocaleLowerCase('vi').includes(q) &&
        (!onlyInStock() || product.stock > 0)
      );
    })
  })),

  withMethods(store => ({
    replaceRows(rows: readonly Product[]): void {
      patchState(store, { rows: [...rows] });
    },

    updateQuery(query: string): void {
      patchState(store, { query });
    },

    setOnlyInStock(enabled: boolean): void {
      patchState(store, { onlyInStock: enabled });
    }
  }))
);
```

Ở đây `rows` vẫn là **canonical rows của local store này**. Khi dùng NgRx global catalog thì không dựng đồng thời một SignalStore riêng cũng cho quyền `replaceRows` với cùng dữ liệu. Nếu cần SignalStore chỉ giữ draft filters, bỏ `rows` writable và đọc từ một read-only adapter có owner NgRx. `rxMethod` có thể thực hiện I/O có cancellation theo pipeline được định nghĩa; không gọi nó chỉ để copy `visible`.

### 17.4. Phải phân biệt lệnh ghi và state được chia sẻ

Một root cart Store có thể giữ số lượng sản phẩm và selected coupons; component local FilterStore giữ bộ lọc hiển thị; HTTP API giữ nguồn authoritative giá khi checkout. Những owners này **khác nghĩa**, nên không phải “nhiều nguồn sự thật” sai. Sai là khi cả ba cùng giữ **một trường rows authoritative** và có quyền set tùy ý.

## 18. RxJS↔Signals interoperability: adapter đọc một chiều

### 18.1. `toSignal` không phải lệnh “sao chép mọi Observable”

```ts
// Đoạn trong injection context của component/service:
import { toSignal } from '@angular/core/rxjs-interop';
import { inject } from '@angular/core';
import { Store } from '@ngrx/store';
import { selectCatalogSearchVm } from '../store/catalog.selectors';

const store = inject(Store);
const vm$ = store.select(selectCatalogSearchVm);

const vm = toSignal(vm$, {
  initialValue: {
    kind: 'signedOut',
    query: '',
    rows: [],
    count: 0,
    isEmpty: false,
    canSearch: false,
    canRetry: false,
    failure: null
  }
});
```

Đoạn này minh họa **read-only adapter** cho consumer Signals. Nếu chỉ cần một Signal từ NgRx, dùng trực tiếp `store.selectSignal(selectCatalogSearchVm)` như mục 14, tránh tạo subscription thừa. `toSignal` subscribe khi được tạo, tự cleanup theo injection context mặc định; đừng gọi nó lặp lại trong template hoặc method mỗi lần render.

### 18.2. `toObservable(signal)` có thể coalesce cập nhật

```ts
// Trong injection context hợp lệ:
import {
  toObservable
} from '@angular/core/rxjs-interop';
import { signal } from '@angular/core';

const queryDraft = signal('');
const queryState$ = toObservable(queryDraft);
```

Nếu user code gọi `queryDraft.set('a');set('an');set('angular')` trong cùng một đợt, stream từ `toObservable` có thể chỉ phát giá trị cuối sau stabilization. Với **state mới nhất** điều này hợp lý; với **mỗi click Save** cần bảo toàn command, không dùng Signal→toObservable làm event log.

### 18.3. Subscription ownership rõ khi bridge SDK

```ts
import {
  DestroyRef,
  inject
} from '@angular/core';
import {
  takeUntilDestroyed
} from '@angular/core/rxjs-interop';
import { Observable } from 'rxjs';

export function attachSdkListener(
  source$: Observable<string>,
  onValue: (value: string) => void
): void {
  // Hàm phải được gọi trong injection context;
  // hoặc nhận DestroyRef từ caller nếu gọi sau đó.
  const destroyRef = inject(DestroyRef);

  source$.pipe(
    takeUntilDestroyed(destroyRef)
  ).subscribe(onValue);
}
```

Nếu phải đăng ký ở một method không còn injection context, truyền `DestroyRef` từ constructor/field injection vào helper. Không dùng một Subject với `next` liên tục chỉ để copy source Signal sang store khác.

### 18.4. Error state phải ở ranh giới phù hợp

`toSignal` trên Observable đã error có thể ném lỗi khi đọc Signal. Nếu muốn **giao diện có error state ổn định**, map HTTP error sang một `SearchState` union **trước** `toSignal` hoặc Store reducer. Đừng để template trực tiếp gánh `HttpErrorResponse` exception như một giá trị business.

## 19. Di trú từ `BehaviorSubject`: inventory trước khi đổi API

### 19.1. Baseline cũ dễ mắc race

```ts
// Legacy code — phản ví dụ, không dùng cho production.
import { Injectable } from '@angular/core';
import { HttpClient } from '@angular/common/http';
import { BehaviorSubject } from 'rxjs';
import { Product } from '../domain/catalog-state';

@Injectable({ providedIn: 'root' })
export class LegacyCatalogService {
  private readonly rowsSubject =
    new BehaviorSubject<readonly Product[]>([]);

  readonly rows$ = this.rowsSubject.asObservable();

  constructor(private readonly http: HttpClient) {}

  load(query: string): void {
    this.http.get<readonly Product[]>(
      '/api/catalog/search',
      { params: { q: query } }
    ).subscribe(rows => {
      this.rowsSubject.next(rows);
    });
  }
}
```

Các vấn đề: `load('angular');load('rxjs')` mở hai requests độc lập, response A muộn có thể ghi đè B; error không được xử lý; không biết request thuộc view/session nào; component destroy không unsubscribe producer; `rows=[]` không phân biệt idle và error.

Chuyển `BehaviorSubject` thành `signal` một cách máy móc không giải quyết những lỗi đó. Phải **sửa hợp đồng owner/error/cancellation trước hoặc cùng migration**.

### 19.2. Bước 0: inventory theo dòng dữ liệu

Với từng feature hãy ghi lại:

| Câu hỏi audit | Cần tìm | Quyết định cần chốt |
| --- | --- | --- |
| Ai phát dữ liệu? | HTTP, Router, Subject, NgRx, SDK | Canonical owner |
| Ai được ghi? | `next`, `set/update`, `patchState`, `dispatch` | Danh sách writers, loại bỏ trùng |
| Lifetime? | Component, route, root, session | Provider placement và cleanup |
| Có query/cancellation? | `switchMap`, nested subscribe, abort | Concurrency contract |
| Error hiện ra sao? | `catchError(()=>of([]))`, global toast | Typed error union |
| Có dữ liệu private? | Cache/localStorage/SSR | Scope key và logout reset |
| Tests nào đang tồn tại? | Unit, E2E, flaky sleep | Golden behavioral contract |
| Consumer cũ dùng API gì? | `rows$`, `getValue()`, async pipe | Read-only compatibility adapter |

Không tự mở rộng đọc những file khác trong **nhiệm vụ viết bài hiện tại**; bảng inventory là hướng dẫn kỹ thuật cho một dự án thực, không phải hành động đang thực hiện với module này.

### 19.3. Hợp đồng di trú: một writer tại mọi thời điểm

```text
Giai đoạn A:
  Legacy BehaviorSubject = canonical writer
  → New UI chỉ đọc qua toSignal(legacy.rows$)

Giai đoạn B (cutover):
  NgRx reducer/Effect = canonical writer
  → Old UI đọc qua read adapter store.select(...)

Không hợp lệ:
  Legacy service.next(rows)
      ↕ effect đồng bộ hai chiều
  NgRx Store.dispatch(ProductsReceived)
      ↕ component rowsSignal.set(...)
```

Bridge chỉ nên **đọc một chiều** trong từng giai đoạn, không tạo vòng `Store→Subject→Store`. Việc chuyển ownership phải là một bước có rollback, không phụ thuộc hai writers cùng “giữ giá trị gần giống nhau”.

### 19.4. Read adapter cho consumer cũ sau cutover

```ts
// catalog-compat.read-adapter.ts
import { Injectable, inject } from '@angular/core';
import { Store } from '@ngrx/store';
import { map } from 'rxjs';
import {
  selectCatalogSearchVm
} from '../store/catalog.selectors';

@Injectable({ providedIn: 'root' })
export class CatalogLegacyReadAdapter {
  private readonly store = inject(Store);

  // Observable READ-ONLY: không có next() công khai.
  readonly rows$ = this.store.select(
    selectCatalogSearchVm
  ).pipe(
    map(vm => vm.rows)
  );

  readonly loading$ = this.store.select(
    selectCatalogSearchVm
  ).pipe(
    map(vm => vm.kind === 'loading')
  );

  readonly failure$ = this.store.select(
    selectCatalogSearchVm
  ).pipe(
    map(vm => vm.failure)
  );
}
```

Đây là adapter cho **readers cũ**, không đặt logic ghi vào `rows$`. Các consumers nên chuyển dần từ ba streams sang `vm$`/`selectSignal` có một request state union, nhưng trong giai đoạn tương thích old template có thể vẫn đọc `rows$`.

### 19.5. Shadow comparison có kiểm soát

Nếu cần giảm rủi ro, có thể so **hai phép projection thuần** trên **cùng một input snapshot** mà không cho hai sides gửi HTTP hoặc ghi private caches. Ví dụ kiểm `legacyFilter(products,query)` và `newSelectVisibleRows.projector(...)` cho output IDs tương đương. Không chạy hai side effects thực rồi so kết quả mạng — vừa tốn request vừa có thể leak PII hoặc gây mutation kép.

Khi dùng telemetry để so rollout, chỉ phát metrics **đã ẩn danh theo privacy policy**, không log raw token/user address/private search payload.

## 20. Lộ trình migration theo lát cắt dọc

### 20.1. Sáu giai đoạn thực thi

| Giai đoạn | Công việc | Tiêu chí hoàn thành | Cách rollback |
| --- | --- | --- | --- |
| 0 — Baseline | Chốt naming/owner/error/cancel và golden tests | Behavior chuẩn có test | Giữ cũ |
| 1 — Domain | DTO parsing, SearchState union, scope/version | Lỗi không biến thành success empty | Gating code mới |
| 2 — Data flow | Effect/command pipeline latest-only + reducer guard | A cancel, stale outcomes bị bỏ | Feature flag |
| 3 — Adapter | Cho readers cũ dùng một nguồn mới | Không có second writer | Chuyển read adapter về legacy |
| 4 — Pilot | Bật trên một route/user cohort được phép | Error/abort/performance ổn; no PII leak | Tắt flag theo version |
| 5 — Remove legacy | Xóa `BehaviorSubject.next` cũ, unused subscriptions | Một writer, owner rõ, tests xanh | Có release rollback plan |

Không nên triển khai migration bằng một flag cho phép **cả legacy và NgRx cùng gửi request/ghi state** rồi “chọn cái đúng hơn” ở UI. Khi rollout, **chọn một implementation làm owner** tại command boundary.

### 20.2. Quy tắc vận hành feature flag

- Flag quyết định **owner pipeline**, không chỉ đổi chỗ render. Nếu bật flag NgRx, legacy producer phải ngừng ghi/subscribe theo policy.
- Flag không dùng làm security boundary; backend authz không phụ thuộc nó.
- Khi flag đổi giữa runtime, cần reset/cancel producer cũ, clear private state hoặc reconcile đúng session.
- Có kế hoạch chuyển schema persisted cache; không load snapshot cũ không có `scopeKey/generation` vào state mới.
- Rollback phải xác định data migration/backward compatibility, không chỉ toggle UI.

### 20.3. Theo dõi chỉ số phản ánh hợp đồng

Các metrics gợi ý:

- Tỷ lệ **HTTP GET bị abort hợp lệ** khi query bị thay; không phải cứ abort cao là tốt.
- Số **stale outcome bị từ chối** theo loại action, không ghi raw PII.
- Số duplicate requests cho cùng **accepted command**.
- Tỷ lệ lỗi `offline/server/forbidden/invalid-response`.
- Tỷ lệ retry thành công, số lần retry vượt ngưỡng, request latency theo query class được an toàn hóa.
- Số route/service subscriptions còn sống sau destroy/deactivate.
- Memory footprint/cache size theo **scope**, không bao giờ reuse private data cross-account.
- Số regressions về URL Back/Forward, state restoration và scroll.

Một metric chỉ hữu ích khi định nghĩa rõ **mẫu số và thời điểm đo**. Ví dụ số “abort” tăng do người dùng gõ nhanh không nhất thiết là regression; điều đáng kiểm là response nào được nhận và dữ liệu nào được phép hiển thị.

### 20.4. Route injector và feature lifetime trong migration

`provideState`/`provideEffects` đặt tại route không bảo đảm tự dỡ registration ngay khi rời route trong mọi Angular versions/Router strategies. Route injector có thể được giữ, custom reuse có thể detach component; cần policy destroy/deactivate và test tương ứng. Angular hiện đại có `withAutoCleanupInjectors()` tùy phiên bản/cấu hình; đừng suy tự động bật. Nếu yêu cầu bảo mật là **logout xóa tất cả private data ngay**, auth reset phải tới canonical owner ngay cả khi route không đang render.

### 20.5. SSR, hydration và đa tab

- SSR phải isolate state và cache theo request/user, không đặt mutable private cache ở singleton process-wide.
- Hydration có thể có snapshot cũ; phải xác minh owner/scope/version trước khi dùng.
- Logout trong một tab không tự dispatch trong tab khác; cần auth coordination qua browser events/server session invalidation nếu sản phẩm yêu cầu.
- NgRx Actions/Signals không phải authorization backend; credentials, access checks và checkout receipts thuộc server.
- DevTools/action logs có thể giữ payload; không đặt access token, password, thông tin riêng tư không cần thiết vào actions.

## 21. Pure tests: chứng minh naming và error/cancellation contract bằng state

Mục tiêu test không phải xác nhận “reducer function đã được gọi N lần”. Cần chứng minh **action nào đổi state nào**, action nào bị từ chối và UI có thể phân biệt success empty với error. Pure reducer/selector tests chạy đồng bộ, không cần TestBed, HttpClient, Promise hoặc sleep.

### 21.1. Fixture tái sử dụng cho reducer tests

```ts
// catalog.reducer.spec.ts
import {
  CatalogState,
  Product,
  RequestStamp,
  initialCatalogState
} from '../domain/catalog-state';
import {
  CatalogApiActions,
  CatalogPageActions,
  CatalogViewActions,
  SessionActions
} from './catalog.actions';
import {
  catalogReducer
} from './catalog.reducer';

const SCOPE_A = 'ACCOUNT-A/TENANT-1';
const SCOPE_B = 'ACCOUNT-B/TENANT-1';

const P_101: Product = {
  id: 'P-101',
  name: 'Angular Signals',
  priceVnd: 180_000,
  stock: 5
};

const P_202: Product = {
  id: 'P-202',
  name: 'RxJS Operators',
  priceVnd: 230_000,
  stock: 0
};

const view1 = {
  viewId: 'VIEW-1',
  scopeKey: SCOPE_A,
  generation: 3
};

const req1: RequestStamp = {
  ...view1,
  requestId: 'REQ-1',
  query: 'angular'
};

const req2: RequestStamp = {
  ...view1,
  requestId: 'REQ-2',
  query: 'rxjs'
};

function sessionA(): CatalogState {
  return catalogReducer(
    initialCatalogState,
    SessionActions.changed({
      scopeKey: SCOPE_A,
      generation: 3
    })
  );
}

function openedView1(): CatalogState {
  return catalogReducer(
    sessionA(),
    CatalogViewActions.opened(view1)
  );
}

function pendingReq1(): CatalogState {
  return catalogReducer(
    openedView1(),
    CatalogPageActions.searchRequested(req1)
  );
}
```

**Chú ý:** Các snippets `it(...)` tiếp theo được đặt **trong cùng test file**, dùng fixtures/hàm ở trên. Không dán nhiều file snippets vào một file rồi để hai định nghĩa `Product`/`RequestStamp` trùng nhau.

### 21.2. Quy ước session reset: xóa tất cả dữ liệu private

```ts
it('logout reset catalog về idle và không giữ rows A', () => {
  const loadedA = catalogReducer(
    pendingReq1(),
    CatalogApiActions.searchSucceeded({
      ...req1,
      rows: [P_101]
    })
  );

  expect(loadedA.search).toEqual({
    kind: 'success',
    query: 'angular',
    rows: [P_101]
  });

  const loggedOut = catalogReducer(
    loadedA,
    SessionActions.changed({
      scopeKey: null,
      generation: 4
    })
  );

  expect(loggedOut).toEqual({
    scopeKey: null,
    generation: 4,
    activeViewId: null,
    search: {
      kind: 'idle',
      query: ''
    }
  });
});
```

Test rõ **raw Store state** không còn rows. Việc template ẩn rows khi signedOut là UI concern, không thay thế reducer reset. Với Entity cache, kiểm thêm `ids=[]` và `entities={}` ở owner của collection.

### 21.3. Response cũ không ghi vào request mới

```ts
it('success REQ-1 muộn không ghi đè loading REQ-2', () => {
  const stateB = catalogReducer(
    pendingReq1(),
    CatalogPageActions.searchRequested(req2)
  );

  expect(stateB.search).toEqual({
    kind: 'loading',
    query: 'rxjs',
    requestId: 'REQ-2'
  });

  const stale = catalogReducer(
    stateB,
    CatalogApiActions.searchSucceeded({
      ...req1,
      rows: [P_101]
    })
  );

  expect(stale).toBe(stateB);

  const accepted = catalogReducer(
    stale,
    CatalogApiActions.searchSucceeded({
      ...req2,
      rows: [P_202]
    })
  );

  expect(accepted.search).toEqual({
    kind: 'success',
    query: 'rxjs',
    rows: [P_202]
  });
});
```

Hai query là **hai kết quả thay thế nhau**, không phải một giỏ hàng chứa P-101 và P-202. `REQ-1` bị chặn bởi requestId và query stamp, không cần chờ HTTP thực.

### 21.4. Failure cũ cũng phải bị chặn

```ts
it('late failure REQ-1 không tạo error trên REQ-2', () => {
  const waitingForB = catalogReducer(
    pendingReq1(),
    CatalogPageActions.searchRequested(req2)
  );

  const staleFailure = catalogReducer(
    waitingForB,
    CatalogApiActions.searchFailed({
      ...req1,
      failure: {
        category: 'transport',
        code: 'server',
        retryable: true
      }
    })
  );

  expect(staleFailure).toBe(waitingForB);
  expect(staleFailure.search.kind).toBe('loading');
});
```

Nếu guard chỉ được thêm vào success mà quên failed, HTTP A lỗi muộn vẫn có thể hiện error dưới query B. Quy ước áp dụng **cho mọi outcome**.

### 21.5. Empty success khác error

```ts
it('empty success không mang failure', () => {
  const emptySuccess = catalogReducer(
    pendingReq1(),
    CatalogApiActions.searchSucceeded({
      ...req1,
      rows: []
    })
  );

  expect(emptySuccess.search).toEqual({
    kind: 'success',
    query: 'angular',
    rows: []
  });
});

it('error có failure code chứ không phải rows=[]', () => {
  const failed = catalogReducer(
    pendingReq1(),
    CatalogApiActions.searchFailed({
      ...req1,
      failure: {
        category: 'access',
        code: 'forbidden',
        retryable: false
      }
    })
  );

  expect(failed.search).toEqual({
    kind: 'error',
    query: 'angular',
    failure: {
      category: 'access',
      code: 'forbidden',
      retryable: false
    }
  });
});
```

Với `success + []`, UI nên hiện “Không có kết quả” theo query. Với `error`, UI dùng message translation và policy retry từ `failure`. Không đặt raw server stack/message vào Store để hiển thị tùy tiện.

### 21.6. Clear hoặc view close giữ session nhưng dừng search

```ts
it('clear đúng view -> idle, session A vẫn còn', () => {
  const pending = pendingReq1();

  const cleared = catalogReducer(
    pending,
    CatalogPageActions.searchCleared(view1)
  );

  expect(cleared.search).toEqual({
    kind: 'idle',
    query: ''
  });
  expect(cleared.scopeKey).toBe(SCOPE_A);
  expect(cleared.generation).toBe(3);
  expect(cleared.activeViewId).toBe('VIEW-1');
});

it('close đúng view -> idle, view=null, auth giữ', () => {
  const closed = catalogReducer(
    pendingReq1(),
    CatalogViewActions.closed(view1)
  );

  expect(closed.search.kind).toBe('idle');
  expect(closed.activeViewId).toBeNull();
  expect(closed.scopeKey).toBe(SCOPE_A);
});
```

`Search Cleared` giữ view mở để user tiếp tục search. `View Closed` đóng owner view nhưng không logout. Hai transition này đều cancel HTTP theo policy, tuy khác state outcome.

### 21.7. Close cũ không xóa view mới

```ts
it('VIEW-1 close muộn không reset VIEW-2', () => {
  const view2 = {
    viewId: 'VIEW-2',
    scopeKey: SCOPE_A,
    generation: 3
  };

  const nextView = catalogReducer(
    openedView1(),
    CatalogViewActions.opened(view2)
  );

  const reqB: RequestStamp = {
    ...view2,
    requestId: 'REQ-3',
    query: 'ngrx'
  };

  const waiting = catalogReducer(
    nextView,
    CatalogPageActions.searchRequested(reqB)
  );

  const staleClosed = catalogReducer(
    waiting,
    CatalogViewActions.closed(view1)
  );

  expect(staleClosed).toBe(waiting);
  expect(staleClosed.activeViewId).toBe('VIEW-2');
  expect(staleClosed.search).toEqual({
    kind: 'loading',
    query: 'ngrx',
    requestId: 'REQ-3'
  });
});
```

Reducer test chỉ chứng minh **state không đổi**, chưa chứng minh Effect không hủy GET B. Full integration ở mục 22 sẽ test mặt còn lại.

### 21.8. Logout rồi login khác user/cùng user đều loại response cũ

```ts
it('outcome A/gen3 không ghi vào B/gen5', () => {
  const loggedOut = catalogReducer(
    pendingReq1(),
    SessionActions.changed({
      scopeKey: null,
      generation: 4
    })
  );

  const signedInB = catalogReducer(
    loggedOut,
    SessionActions.changed({
      scopeKey: SCOPE_B,
      generation: 5
    })
  );

  const view2 = {
    viewId: 'VIEW-2',
    scopeKey: SCOPE_B,
    generation: 5
  };

  const workingB = catalogReducer(
    catalogReducer(
      signedInB,
      CatalogViewActions.opened(view2)
    ),
    CatalogPageActions.searchRequested({
      ...view2,
      requestId: 'REQ-3',
      query: 'ngrx'
    })
  );

  const stale = catalogReducer(
    workingB,
    CatalogApiActions.searchSucceeded({
      ...req1,
      rows: [P_101]
    })
  );

  expect(stale).toBe(workingB);
  expect(stale.search.kind).toBe('loading');
  expect(stale.scopeKey).toBe(SCOPE_B);
  expect(stale.generation).toBe(5);
});
```

Kể cả B có cùng query, response từ session A không được nhận chỉ vì query trùng. Khi A **login lại** dưới gen5, generation cũng khiến outcome gen3 bị loại dù `scopeKey` giống nhau.

### 21.9. Auth event generation cũ không rollback

```ts
it('auth event cũ không rollback session mới', () => {
  const newer = catalogReducer(
    sessionA(),
    SessionActions.changed({
      scopeKey: SCOPE_B,
      generation: 5
    })
  );

  const stale = catalogReducer(
    newer,
    SessionActions.changed({
      scopeKey: SCOPE_A,
      generation: 3
    })
  );

  expect(stale).toBe(newer);
  expect(stale.scopeKey).toBe(SCOPE_B);
});
```

## 22. Store + Effects + HTTP integration: chứng minh client cancellation

Ở tầng này, dùng **Store thật + Effects thật + HttpTestingController**, không `provideMockStore`. Khi dùng MockStore, `dispatch` không tự thực thi reducer thật, nên một test “logout reset” trên state mock có thể cho kết luận sai.

### 22.1. Setup

```ts
// catalog.integration.spec.ts
import { TestBed } from '@angular/core/testing';
import { provideHttpClient } from '@angular/common/http';
import {
  HttpTestingController,
  provideHttpClientTesting
} from '@angular/common/http/testing';
import { Store, provideStore } from '@ngrx/store';
import { provideEffects } from '@ngrx/effects';
import { CatalogEffects } from './catalog.effects';
import { catalogReducer } from './catalog.reducer';
import {
  catalogFeature,
  selectCatalogSearchVm
} from './catalog.selectors';
import {
  CatalogApiActions,
  CatalogPageActions,
  CatalogViewActions,
  SessionActions
} from './catalog.actions';

describe('Catalog Store + Effects + HTTP', () => {
  let store: Store;
  let http: HttpTestingController;

  const A = 'ACCOUNT-A/TENANT-1';
  const B = 'ACCOUNT-B/TENANT-1';

  const v1 = {
    viewId: 'VIEW-1',
    scopeKey: A,
    generation: 3
  };

  const v2 = {
    viewId: 'VIEW-2',
    scopeKey: B,
    generation: 5
  };

  const r1 = {
    ...v1,
    requestId: 'REQ-1',
    query: 'angular'
  };

  const r2 = {
    ...v1,
    requestId: 'REQ-2',
    query: 'rxjs'
  };

  const r3 = {
    ...v2,
    requestId: 'REQ-3',
    query: 'ngrx'
  };

  const P101 = {
    id: 'P-101',
    name: 'Angular Signals',
    priceVnd: 180_000,
    stock: 5
  };

  const P202 = {
    id: 'P-202',
    name: 'RxJS Operators',
    priceVnd: 230_000,
    stock: 0
  };

  const P303 = {
    id: 'P-303',
    name: 'NgRx Patterns',
    priceVnd: 260_000,
    stock: 2
  };

  beforeEach(() => {
    TestBed.configureTestingModule({
      providers: [
        provideHttpClient(),
        provideHttpClientTesting(),
        provideStore({ catalog: catalogReducer }),
        provideEffects(CatalogEffects)
      ]
    });

    store = TestBed.inject(Store);
    http = TestBed.inject(HttpTestingController);
  });

  afterEach(() => {
    http.verify();
  });

  function searchState() {
    return store.selectSignal(
      catalogFeature.selectCatalogState
    )();
  }

  function vm() {
    return store.selectSignal(selectCatalogSearchVm)();
  }

  function loginAAndOpenView1(): void {
    store.dispatch(SessionActions.changed({
      scopeKey: A,
      generation: 3
    }));
    store.dispatch(CatalogViewActions.opened(v1));
  }

  // Khi ghép test file thật, chèn các it(...) ở mục sau
  // TRƯỚC dấu }); kết thúc describe này.
});
```

`provideHttpClient()` phải đứng **trước** `provideHttpClientTesting()`. `http.expectOne(predicate)` truyền **HttpRequest** cho predicate: dùng `req.url`/`req.params`, không viết `req.request.url` trong predicate. `TestRequest` trả ra từ `expectOne` mới có `request`/`cancelled`/`flush`.

### 22.2. Query B hợp lệ hủy GET A

```ts
it('REQ-2 hủy GET REQ-1; kết quả cuối là rxjs', () => {
  loginAAndOpenView1();

  store.dispatch(CatalogPageActions.searchRequested(r1));

  const reqA = http.expectOne(request =>
    request.method === 'GET' &&
    request.url === '/api/catalog/search' &&
    request.params.get('q') === 'angular'
  );

  store.dispatch(CatalogPageActions.searchRequested(r2));

  expect(reqA.cancelled).toBe(true);

  const reqB = http.expectOne(request =>
    request.params.get('q') === 'rxjs'
  );

  reqB.flush([P202]);

  expect(searchState().search).toEqual({
    kind: 'success',
    query: 'rxjs',
    rows: [P202]
  });
  expect(vm().count).toBe(1);

  // Nếu producer KHÁC dispatch outcome A muộn,
  // reducer vẫn phải từ chối.
  const beforeStale = searchState();

  store.dispatch(CatalogApiActions.searchSucceeded({
    ...r1,
    rows: [P101]
  }));

  expect(searchState()).toBe(beforeStale);
});
```

Ở đây `reqA.cancelled===true` chứng minh **HTTP client subscriber đã unsubscribe**, còn manual late action chứng minh **state guard**. Không gọi `reqA.flush` sau khi đã cancel để giả producer khác.

### 22.3. Clear query hủy request nhưng không tạo lỗi

```ts
it('Search Cleared cancel GET và đưa search về idle', () => {
  loginAAndOpenView1();

  store.dispatch(CatalogPageActions.searchRequested(r1));

  const req = http.expectOne(request =>
    request.params.get('q') === 'angular'
  );

  store.dispatch(CatalogPageActions.searchCleared(v1));

  expect(req.cancelled).toBe(true);
  expect(searchState().search).toEqual({
    kind: 'idle',
    query: ''
  });
  expect(vm().kind).toBe('idle');
  expect(vm().isEmpty).toBe(false);
});
```

Đừng phát `Search Failed({code:'cancelled'})` chỉ để tắt spinner. Đây là một **lifecycle transition** sang idle theo contract.

### 22.4. Logout A hủy HTTP và không tái dùng private rows cho B

```ts
it('logout A rồi login B, stale outcome không được ghi', () => {
  loginAAndOpenView1();

  store.dispatch(CatalogPageActions.searchRequested(r1));

  const reqA = http.expectOne(request =>
    request.params.get('q') === 'angular'
  );

  store.dispatch(SessionActions.changed({
    scopeKey: null,
    generation: 4
  }));

  expect(reqA.cancelled).toBe(true);
  expect(searchState().scopeKey).toBeNull();
  expect(searchState().search.kind).toBe('idle');

  store.dispatch(SessionActions.changed({
    scopeKey: B,
    generation: 5
  }));
  store.dispatch(CatalogViewActions.opened(v2));
  store.dispatch(CatalogPageActions.searchRequested(r3));

  const reqB = http.expectOne(request =>
    request.params.get('q') === 'ngrx'
  );

  store.dispatch(CatalogApiActions.searchSucceeded({
    ...r1,
    rows: [P101]
  }));

  expect(vm().kind).toBe('loading');
  expect(vm().rows).toEqual([]);

  reqB.flush([P303]);

  expect(searchState().scopeKey).toBe(B);
  expect(searchState().generation).toBe(5);
  expect(vm().kind).toBe('success');
  expect(vm().rows.map(row => row.id)).toEqual(['P-303']);
});
```

Sau logout A/gen3, B/gen5 không thấy P101 từ A. Backend vẫn chịu trách nhiệm kiểm quyền B; test frontend này chỉ xác minh state consistency và client cancellation.

### 22.5. Stale ViewClosed của V1 không cancel GET B

```ts
it('late close VIEW-1 không hủy request VIEW-2', () => {
  store.dispatch(SessionActions.changed({
    scopeKey: B,
    generation: 5
  }));
  store.dispatch(CatalogViewActions.opened(v2));
  store.dispatch(CatalogPageActions.searchRequested(r3));

  const reqB = http.expectOne(request =>
    request.params.get('q') === 'ngrx'
  );

  // Đến sau khi VIEW-2 đã active.
  store.dispatch(CatalogViewActions.closed(v1));

  expect(reqB.cancelled).toBe(false);
  expect(searchState().activeViewId).toBe('VIEW-2');
  expect(vm().kind).toBe('loading');

  reqB.flush([P303]);

  expect(vm().kind).toBe('success');
  expect(vm().rows.map(row => row.id)).toEqual(['P-303']);
});
```

Reducer đúng nhưng Effect sai vẫn có thể làm test này fail nếu Effect dùng một `switchMap` chung cho **mọi** `ViewClosed`. Vì vậy phải test cả **state acceptance** lẫn **subscription cancellation**.

### 22.6. Command của view cũ không được hủy request mới

```ts
it('Search Requested sai scope không hủy GET hiện hành', () => {
  store.dispatch(SessionActions.changed({
    scopeKey: B,
    generation: 5
  }));
  store.dispatch(CatalogViewActions.opened(v2));
  store.dispatch(CatalogPageActions.searchRequested(r3));

  const current = http.expectOne(request =>
    request.params.get('q') === 'ngrx'
  );

  store.dispatch(CatalogPageActions.searchRequested(r1));

  expect(current.cancelled).toBe(false);
  expect(vm().kind).toBe('loading');

  current.flush([P303]);
  expect(vm().rows.map(row => row.id)).toEqual(['P-303']);
});
```

Nhờ `filter(isActiveRequest)` **trước switchMap**, một action không hợp lệ không làm hủy HTTP B.

### 22.7. Lỗi 503 rồi search mới vẫn chạy

```ts
it('503 là error retryable, GET kế tiếp vẫn hoạt động', () => {
  loginAAndOpenView1();

  store.dispatch(CatalogPageActions.searchRequested(r1));

  http.expectOne(request =>
    request.params.get('q') === 'angular'
  ).flush(
    { detail: 'Unavailable' },
    { status: 503, statusText: 'Service Unavailable' }
  );

  expect(searchState().search).toEqual({
    kind: 'error',
    query: 'angular',
    failure: {
      category: 'transport',
      code: 'server',
      retryable: true
    }
  });
  expect(vm().canRetry).toBe(true);

  store.dispatch(CatalogPageActions.searchRequested(r2));

  http.expectOne(request =>
    request.params.get('q') === 'rxjs'
  ).flush([P202]);

  expect(vm().kind).toBe('success');
  expect(vm().failure).toBeNull();
  expect(vm().count).toBe(1);
});
```

`catchError` trong HTTP inner giữ Effect lắng nghe Actions sau lỗi. Không dùng `catchError(()=>of([]))` vì như vậy sẽ hiển thị success empty sai.

### 22.8. Invalid JSON là contract error, không success empty

```ts
it('schema sai tạo invalid-response error', () => {
  loginAAndOpenView1();

  store.dispatch(CatalogPageActions.searchRequested(r1));

  http.expectOne(request =>
    request.params.get('q') === 'angular'
  ).flush({ unexpected: 'object' });

  expect(searchState().search).toEqual({
    kind: 'error',
    query: 'angular',
    failure: {
      category: 'contract',
      code: 'invalid-response',
      retryable: false
    }
  });
  expect(vm().isEmpty).toBe(false);
});
```

### 22.9. Success rỗng giữ được empty-state đúng

```ts
it('HTTP [] là success empty, không phải error', () => {
  loginAAndOpenView1();

  store.dispatch(CatalogPageActions.searchRequested(r1));

  http.expectOne(request =>
    request.params.get('q') === 'angular'
  ).flush([]);

  expect(vm().kind).toBe('success');
  expect(vm().rows).toEqual([]);
  expect(vm().isEmpty).toBe(true);
  expect(vm().failure).toBeNull();
});
```

### 22.10. Cách giải thích ý nghĩa test

| Bằng chứng | Kết luận có thể rút ra | Kết luận **không** thể rút ra |
| --- | --- | --- |
| `reqA.cancelled=true` | Angular test backend thấy unsubscribe | Server chắc chắn dừng/rollback |
| Late outcome A bị reducer bỏ | Shared state không ghi data A | A không từng chạy ở backend |
| ViewClosed V1 không cancel R3 | Effect không hủy nhầm request view mới | Router luôn destroy view cũ |
| `error.kind` đúng sau 503 | Client phân loại/hiển thị đúng | Backend đã phục hồi |
| Success [] tạo `isEmpty=true` | UI phân biệt empty vs error | Không có sản phẩm nào trong server thật |
| `http.verify()` pass | Không còn unmatched requests trong test | Không có network ở production |

## 23. Kiểm thử component lifecycle và Router

Reducer test chứng minh `ViewClosed` reset state; integration test chứng minh action đó hủy HTTP. Còn một hợp đồng nữa: **component phải thực sự phát ViewClosed khi bị destroy**. Không được giả mọi navigation đều destroy component nếu có `RouteReuseStrategy` detach/reattach.

### 23.1. Tạo component thật, destroy thật

```ts
// catalog-page.component.spec.ts
import { TestBed } from '@angular/core/testing';
import { provideHttpClient } from '@angular/common/http';
import {
  HttpTestingController,
  provideHttpClientTesting
} from '@angular/common/http/testing';
import { Store, provideStore } from '@ngrx/store';
import { provideEffects } from '@ngrx/effects';
import { CatalogPageComponent } from './catalog-page.component';
import { CatalogEffects } from '../store/catalog.effects';
import { catalogReducer } from '../store/catalog.reducer';
import { catalogFeature } from '../store/catalog.selectors';
import { SessionActions } from '../store/catalog.actions';

it('destroy view cancel GET nhưng giữ auth session', async () => {
  TestBed.configureTestingModule({
    providers: [
      provideHttpClient(),
      provideHttpClientTesting(),
      provideStore({ catalog: catalogReducer }),
      provideEffects(CatalogEffects)
    ]
  });

  const store = TestBed.inject(Store);
  const http = TestBed.inject(HttpTestingController);

  store.dispatch(SessionActions.changed({
    scopeKey: 'ACCOUNT-A/TENANT-1',
    generation: 3
  }));

  const fixture = TestBed.createComponent(
    CatalogPageComponent
  );

  fixture.detectChanges(); // ngOnInit -> ViewOpened.
  await fixture.whenStable();

  const state = store.selectSignal(
    catalogFeature.selectCatalogState
  );

  const page = fixture.componentInstance;
  expect(state().activeViewId).toBe(page.viewId);

  page.search('ngrx');

  const pending = http.expectOne(req =>
    req.method === 'GET' &&
    req.url === '/api/catalog/search' &&
    req.params.get('q') === 'ngrx'
  );

  expect(state().search.kind).toBe('loading');

  fixture.destroy();

  expect(pending.cancelled).toBe(true);
  expect(state().activeViewId).toBeNull();
  expect(state().search.kind).toBe('idle');
  expect(state().scopeKey).toBe('ACCOUNT-A/TENANT-1');

  http.verify();
});
```

`fixture.detectChanges()` ở đây được gọi **có chủ đích** để chạy `ngOnInit` lần đầu. Không lặp `detectChanges()` ba lần hoặc `sleep(100)` để đoán effect đã chạy. `fixture.whenStable()` phù hợp khi kiểm Angular template/scheduling; HTTP phải được test backend `flush` hoặc chủ động cancel theo contract.

### 23.2. Test event UI thực sự

```ts
// Khi đã có fixture/catalog HTTP setup phù hợp:
const input = fixture.nativeElement.querySelector(
  '#search-term'
) as HTMLInputElement;

input.value = 'rxjs';

const button = Array.from(
  fixture.nativeElement.querySelectorAll(
    'button'
  ) as NodeListOf<HTMLButtonElement>
).find(node => node.textContent?.includes('Tìm'));

if (!button) throw new Error('Thiếu nút tìm kiếm');

button.click();

http.expectOne(req =>
  req.url === '/api/catalog/search' &&
  req.params.get('q') === 'rxjs'
).flush([{
  id: 'P-202',
  name: 'RxJS Operators',
  priceVnd: 230_000,
  stock: 0
}]);

await fixture.whenStable();

const ids = Array.from(
  fixture.nativeElement.querySelectorAll(
    '.product'
  ) as NodeListOf<HTMLElement>
).map(node => node.getAttribute('data-id'));

expect(ids).toEqual(['P-202']);
```

Đây là **snippet trong test đã có fixture setup**, không phải file `it` standalone. Nó chứng minh button→command→Store→HTTP→DOM. Với FormControl có binding `input`, hãy dispatch sự kiện `input` đúng cách; ở component mẫu, button đọc `#term.value` trực tiếp.

### 23.3. Router lifecycle phải có policy riêng

| Kịch bản | Có thể cần kiểm gì? | Công cụ |
| --- | --- | --- |
| Component bị destroy thật | ViewClosed, unsubscribe, reset view | TestBed fixture |
| Điều hướng khỏi route mặc định | View deactivate, state restoration theo policy | RouterTestingHarness |
| Custom route reuse detach | Component vẫn sống, không chờ ngOnDestroy | Router harness + custom strategy |
| Route EnvironmentInjector cleanup | Effect/provider route lifetime | Test DI/Router config theo version |
| User A logout không đổi route | Private root state/cache reset ngay | Auth+Store integration |
| Back/Forward quay lại catalog | URL committed query vs cache/scroll restored | Router harness/E2E |

Route injector **không được mặc định coi là đã destroy** trên mọi navigation; Angular có `withAutoCleanupInjectors()` khi phiên bản/cấu hình hỗ trợ. Detached handles có thể giữ component và state; nếu policy yêu cầu “rời màn hình là clear”, cần explicit deactivate/detach event, không chỉ `DestroyRef.onDestroy`.

## 24. Ma trận test hợp đồng trước/sau migration

| Điều cần chứng minh | Test tốt nhất | Không được kết luận quá mức |
| --- | --- | --- |
| Tên action/DTO/VM đúng type | TypeScript compile, review | Type đúng không chứng minh server JSON đúng |
| Logout xóa private rows | Pure reducer + real Store | UI ẩn rows chưa đủ |
| Invalid outcome bị từ chối | Pure reducer | Effect đã cancel chưa? |
| B hủy GET A | Store+Effect+HttpTestingController | Backend đã rollback |
| ViewClosed stale không hủy GET B | Full integration | Route luôn destroy view |
| Success empty khác error | Reducer+selector+HTTP test | Không có dữ liệu trên server thật |
| 403, 503, invalid JSON map đúng | Pure mapper + HTTP test | Backend recovery |
| Query debounce 300 ms | TestScheduler.run | Native timers/Promise cũng được virtual hóa |
| Component destroy cleanup | TestBed fixture | Route detach tương đương destroy |
| Route Back/Forward/reuse | RouterTestingHarness/E2E | Root cache đã logout reset |
| Legacy adapter không ghi ngược | Read-only contract tests | Mọi writers cũ đã bị xóa khỏi repo |
| Backend checkout retry/idempotency | API contract/integration | Client unsubscribe = rollback |
| Cache private invalidated | Fake cache port + auth integration | Backend permissions đã được kiểm |
| SSR scope isolation | SSR per-request integration | Local reducer là security boundary |

### 24.1. Những công cụ có giới hạn khác nhau

- `TestScheduler.run` điều khiển RxJS scheduled time, không tự virtual hóa toàn bộ Promise/native timer/Angular render.
- `fixture.whenStable()` chờ Angular stabilization, không tự quyết định response của HTTP giả.
- `HttpTestingController.flush` đưa response qua test backend, không tạo server transaction thật.
- `provideMockStore` phù hợp test view consumer; muốn chứng minh reducer transitions thì dùng reducer thuần hoặc Store thật.
- `provideMockActions` cho isolated Effect test phải được cấp state snapshot **sau reducer** nếu Effect dùng `concatLatestFrom`; đừng tưởng MockActions tự giảm state.
- Không subscribe một Effect trực tiếp trong integration đã có `provideEffects` runner, tránh tạo hai subscriptions và hai requests.
- Với test “không có stale event”, chủ động gửi outcome cũ **sau reset**; ngủ 50 ms không chứng minh nó không thể tới sau đó.

### 24.2. Code review theo invariants, không theo độ dài suite

Một test “search B trả P-202” chưa đủ chứng minh logout an toàn, stale close không hủy B hay error 503 hiển thị đúng. Chia nhỏ theo ownership: pure reducer tests nhanh, integration cho HTTP/Effects coupling, browser/API contract tests cho Router/backend. Dùng số lượng test để quản lý coverage nhưng **tiêu chí đạt là invariant được kiểm chứng**, không phải số assertion tăng.

## 25. Bài thực hành: đặt quy ước và giải quyết timeline

Dùng dữ kiện P-101/P-202/P-303 ở mục 2. Các ca là **bài toán độc lập**; không cộng dữ liệu của các lượt search thay thế nhau thành một giỏ hàng.

### 25.1. Ca A — Naming và ownership

Một feature cũ có `rowsSubject`, `loadingSubject`, `errorSubject`; component có `rowsCopy=signal([])` và effect `rowsCopy.set(rowsFromStore())`. UI form có query đang nhập, còn URL có query đã commit.

1. Đề xuất tên cho `ProductDto`, `Product`, `CatalogState`, `CatalogSearchVm` và một Observable của query changes.
2. Trường nào là **canonical writable**, trường nào phải là derived? `rowsCopy` có quyền set riêng không?
3. Draft query và committed URL query có phải cùng một trường không? Hãy mô tả lúc commit.
4. Khi di trú, để legacy `BehaviorSubject.next` và NgRx reducer cùng ghi có an toàn không?
5. Nếu người dùng chọn một sản phẩm trong danh sách lọc, chọn `computed` hay `linkedSignal` và vì sao?

### 25.2. Ca B — Error-state contract

6. Trước search, state thuộc variant nào?
7. HTTP thành công `[]` là success empty hay error? `isEmpty`?
8. HTTP 503 map vào category/code/retryable nào?
9. HTTP 403 có nên tự retry không? Vì sao?
10. JSON có kiểu sai cho `Product.stock` nên map thế nào?
11. Tại sao `catchError(() => of([]))` có thể che lỗi?
12. User bấm “Xóa tìm kiếm” trong lúc GET pending là cancellation hay HTTP failure?

### 25.3. Ca C — Request và session

| Mốc | Sự kiện |
| --- | --- |
| C0 | A/gen3 mở VIEW-1 |
| C1 | REQ-1 tìm angular pending |
| C2 | REQ-2 tìm rxjs thay REQ-1 |
| C3 | REQ-2 success [P-202] |
| C4 | REQ-4 tìm ngrx pending |
| C5 | Logout A/gen4, view bị clear |
| C6 | Producer ngoài Effect gửi outcome REQ-4/A/gen3 [P-303] |
| C7 | B/gen5 mở VIEW-2, REQ-3 tìm ngrx |
| C8 | Stale ViewClosed(VIEW-1/A/gen3) đến |
| C9 | REQ-3 success [P-303] |

13. C2, request nào phải bị client hủy? Có được cộng giá P-101 và P-202 thành một đơn hàng không?
14. C3, search.kind/query/rows cụ thể?
15. C5, `scopeKey/generation/activeViewId/search` còn gì?
16. C6, tại sao P-303 từ producer cũ không được ghi dù có product ID hợp lệ?
17. C8, GET REQ-3 của B có được hủy bởi close cũ không?
18. C9, owner và kết quả cuối như thế nào?
19. Một outcome A/gen3 có query giống B/gen5 có được reuse không?
20. Việc `reqA.cancelled=true` chứng minh và không chứng minh điều gì?

### 25.4. Ca D — Concurrency cho lệnh ghi

21. Search suggestions latest-only nên xem xét operator nào?
22. Ba lệnh chỉnh sửa phải lưu **theo thứ tự** chọn operator nào?
23. Ba upload độc lập được phép song song chọn operator nào?
24. Double-click submit đang pending, product muốn ignore click thứ hai, chọn operator nào? Backend vẫn cần gì?
25. GET dùng `debounceTime(300)` trước `switchMap`, B mới được user gõ thì GET A bị hủy ngay tại keypress không?
26. POST checkout đã gửi rồi user logout, `unsubscribe` có bảo đảm rollback không?

### 25.5. Ca E — Migration và testing

27. Lập các bước cutover không có hai writable owners đồng thời.
28. Dùng gì để giữ `rows$` cho component cũ sau khi Store thành canonical owner?
29. Chọn test chứng minh (a) reducer reset (b) HTTP cancellation (c) Router reuse.
30. `provideMockStore.dispatch(SessionChanged)` có chạy reducer thật không?
31. Điều kiện nào khiến rollback migration có ý nghĩa hơn cố vá tiếp?
32. Đề xuất một metric giám sát **không chứa raw PII**.
33. Vì sao `scopeKey` trong action không đủ làm authorization backend?

### 25.6. Yêu cầu bài nộp

Bài giải phải có ít nhất một naming convention table, một ownership matrix, error union, cancellation policy table, một test reducer cho stale outcome, một test HTTP cancel, một cutover plan và một ADR tóm tắt. Không cần tạo thêm file trong dự án để giải lý thuyết; bài hiện tại đã cung cấp dữ liệu, imports, action contract và timeline đầy đủ.

## 26. Đáp án có phân tích và trạng thái cuối

### 26.1. Ca A — Naming và ownership

Tên gợi ý: `ProductDto` cho payload chưa validate; `Product` cho domain model đã parse; `CatalogState` chứa session/view/request state; `CatalogSearchVm` là selector projection; `queryChanges$` là Observable input notifications. `queryDraft` của FormControl là source component; `committedQuery` trong URL/Store (chọn **một owner**) là canonical query đã submit; `visibleRows` và `count` là derived values.

`rowsCopy` không có quyền writable riêng nếu nó chỉ sao chép selector. Bỏ effect mirror, đọc `store.selectSignal(selectCatalogSearchVm)` hoặc `toSignal(rows$)` read-only trong giai đoạn di trú. Legacy `BehaviorSubject` và Store mới không được cùng là writer cho collection: muốn rollback thì chuyển ownership ở feature boundary, không cho cả hai chạy đồng thời.

Một selected product ID được user đổi nhưng vẫn phải hợp lệ theo visible choices là use case `linkedSignal` hoặc reducer state machine; một nhãn “Hết hàng” tính thuần từ stock là `computed`.

### 26.2. Ca B — Error state

| Tình huống | State/error đúng | Retry |
| --- | --- | --- |
| Chưa từng search | `{kind:'idle',query:''}` | Không có |
| HTTP 200 và `[]` | `{kind:'success',query:'...',rows:[]}`, isEmpty=true | Không phải error |
| HTTP 503 | `transport/server` | true có giới hạn |
| HTTP 403 | `access/forbidden` | false |
| Product.stock là chuỗi | `contract/invalid-response` | false, cần sửa contract |
| Người dùng clear pending search | `idle` + cancel GET | Không phát failure |

`catchError(()=>of([]))` biến transport failure thành success empty, làm UX hiện “không có sản phẩm” thay vì báo dịch vụ lỗi. Việc phân loại lỗi phải diễn ra ở adapter/Effect; UI message chỉ là translation, không là source of truth.

### 26.3. Ca C — Timeline A/B và cancellation

| Mốc | Canonical owner | Search state sau mốc | Client GET |
| --- | --- | --- | --- |
| C0 | A/T1 gen3, V1 | idle | Không |
| C1 | A/gen3, V1, R1 | loading angular/R1 | R1 pending |
| C2 | A/gen3, V1, R2 | loading rxjs/R2 | R1 unsubscribed, R2 pending |
| C3 | A/gen3, V1 | success rxjs, rows=[P-202] | R2 complete |
| C4 | A/gen3, V1, R4 | loading ngrx/R4 | R4 pending |
| C5 | signedOut gen4, no view | idle, không có private rows | R4 canceled |
| C6 | signedOut gen4 | idle, R4 outcome bị bỏ | Không |
| C7 | B/T1 gen5, V2, R3 | loading ngrx/R3 | R3 pending |
| C8 | B/gen5, V2, R3 | loading ngrx/R3 giữ nguyên | R3 **không** canceled |
| C9 | B/gen5, V2 | success ngrx, rows=[P-303] | R3 complete |

C2 dùng `switchMap` để unsubscribe R1 khi R2 hợp lệ đến. C3 P-202 giá hiển thị 230.000 VND, không cộng với P-101 từ query trước thành bill. C5 logout reset raw state `scopeKey=null,generation=4,activeViewId=null,search=idle`. C6 outcome R4 thuộc A/gen3 dù chứa P-303 có ID hợp lệ cũng phải bị bỏ. C8 close V1 không match viewId/scope/generation của request B/V2 nên không hủy. C9 P-303 là dữ liệu **request B được chấp nhận**, không phải reuse private outcome A.

Một outcome A/gen3 với query `ngrx` giống B/gen5 vẫn không được nhận vì request ID/view ID/scope/epoch khác. `reqA.cancelled=true` chỉ nói client unsubscribed; không chứng minh server đã dừng/rollback POST, và backend vẫn phải authz.

### 26.4. Ca D — Operator theo hành vi

| Tình huống | Operator đầu tiên đáng xem xét | Cảnh báo |
| --- | --- | --- |
| D1 suggestions latest-only | `switchMap` | Query mới sau debounce mới hủy nếu chỉ đặt debounce trước |
| D2 lưu commands theo thứ tự | `concatMap` | Queue có thể dài nếu source không backpressure |
| D3 upload độc lập song song | `mergeMap` | Giới hạn concurrency để tránh quá tải |
| D4 bỏ repeated submit khi pending | `exhaustMap` | Bỏ commands trong busy window — chỉ dùng khi UX đồng ý |
| D5 checkout POST trong logout | Không có operator tự rollback server | Idempotency key, receipt/reconciliation phía backend |

Cần phân biệt **“last request wins”** với **“last write wins”**: thứ nhất là UI read policy, thứ hai liên quan transaction/version phía server, không được suy từ `switchMap`.

### 26.5. Ca E — Migration/test

Lộ trình đúng: chốt golden tests → xác định canonical owner → thêm typed SearchState/error map/stamp → mới chạy pipeline có cancellation → cung cấp read-only adapter cho old consumers → cắt owner bằng flag một chiều → kiểm metrics/rollback → xóa legacy writers. Một adapter `rows$` đọc `store.select(selectCatalogSearchVm).pipe(map(vm=>vm.rows))`; **không** lộ `Subject.next`.

- **Reducer reset:** pure reducer test hoặc real Store integration.
- **HTTP cancellation:** real Store/Effects + `HttpTestingController` (hoặc unit Observable `expectSubscriptions`).
- **Router reuse:** RouterTestingHarness/E2E với strategy thực.
- **MockStore:** `dispatch` không tự chạy reducer thật.
- **Rollback:** khi có cross-account stale result, duplicate mutations, unauthorized/private cache reuse hoặc error mapping regression, không cố “chữa” bằng thêm sleep.
- **Metric không chứa PII:** tỷ lệ stale outcomes bị reject trên tổng accepted requests; số duplicate GET per accepted intent; error category counts đã scrub.
- **Authorization:** `scopeKey` ở frontend chỉ là correlation, không thay token và backend permission checks.

### 26.6. Một lời giải code ngắn cho state/selector

```ts
// Những import/type đầy đủ ở mục 7–16.
const vm = selectCatalogSearchVm.projector({
  scopeKey: 'ACCOUNT-A/TENANT-1',
  generation: 3,
  activeViewId: 'VIEW-1',
  search: {
    kind: 'success',
    query: 'rxjs',
    rows: [{
      id: 'P-202',
      name: 'RxJS Operators',
      priceVnd: 230_000,
      stock: 0
    }]
  }
});

expect(vm.kind).toBe('success');
expect(vm.count).toBe(1);
expect(vm.isEmpty).toBe(false);
expect(vm.failure).toBeNull();
```

Đây là **test projector** minh họa; component test riêng mới chứng minh DOM, Effect test riêng mới chứng minh HTTP cancellation.

## 27. ADR và các anti-pattern để review theo nhóm

### 27.1. Mẫu Architecture Decision Record áp dụng được

```markdown
# ADR: Catalog search reactive contracts

Status: Accepted
Scope: Catalog search view + shared session reset
Owners: Catalog team, Auth team, API team

Context:
- Có BehaviorSubject legacy và nhiều HTTP subscriptions.
- Query A/B có thể trả ngược thứ tự.
- Private data phụ thuộc account/tenant.

Decision:
- Naming: CatalogSearchState, CatalogSearchVm, ProductDto,
  CatalogPageActions.SearchRequested,
  CatalogApiActions.SearchSucceeded/SearchFailed.
- Ownership: root NgRx catalog reducer giữ canonical result;
  component chỉ giữ draft input và view lifecycle.
- Error: idle/loading/success/error union,
  typed failure categories, success [] khác error.
- Cancellation: GET latest-only switchMap; clear/view close/logout
  cancel client request; reducer reject stale outcome với
  requestId, viewId, scopeKey, generation, query.
- Retry: transport 5xx/offline có budget/backoff;
  403/validation/schema error không retry tự động.
- Server: authz + transaction/idempotency độc lập.

Rejected alternatives:
- Effect mirror Store rows vào WritableSignal.
- catchError(() => of([])) cho mọi lỗi.
- Giữ hai writable owners legacy + NgRx trong rollout.
- Dùng switchMap mặc định cho POST.

Consequences:
- Thêm action metadata và tests.
- Giảm stale UI/cross-session leakage.
- Cần cache invalidation và Router reuse lifecycle policy.

Acceptance tests:
- Pure reducer logout + stale success/failure.
- Store+Effects+HTTP A cancel/B success.
- Stale ViewClosed không cancel GET view mới.
- 503/403/invalid JSON mapping, empty success.
- Component DestroyRef cleanup và auth reset.

Rollout:
- Shadow compare projections trên cùng input.
- Pilot feature flag chọn đúng một owner.
- Theo dõi stale reject, duplicate requests, error types.
- Rollback flag nếu private data leak hoặc inconsistency.
```

Dòng `Status: Accepted` chỉ là **giá trị minh họa của mẫu ADR**, không có nghĩa một nhóm thực tế đã chấp nhận quyết định. Trong một dự án thật, lưu ADR cùng owner/review date/version, làm rõ những exceptions có lý do và chỉ cập nhật contract sau khi phối hợp consumers.

### 27.2. Những anti-pattern thường gặp

1. **Tên `data` cho ba nghĩa khác nhau:** không phân biệt DTO, store rows, visible rows. Đổi tên theo vai trò.
2. **Mọi state đều đặt root:** lifecycle dài hơn nhu cầu, tăng nguy cơ giữ private data. Chọn provider scope tối thiểu hợp lý.
3. **Hai writable copies:** `BehaviorSubject.next` và `Store.dispatch` cùng ghi. Chọn một owner trong cutover.
4. **Effect copy derived state:** `effect(()=>count.set(rows().length))`. Thay `computed`/selector.
5. **`loading + errorMessage + rows` writable rời rạc:** có thể mâu thuẫn. Dùng union request state.
6. **`catchError(()=>of([]))` cho mọi lỗi:** không phân biệt 503 với empty success. Map typed failures.
7. **Dùng `switchMap` cho mọi POST:** unsubscribe không rollback server. Chọn operator theo nghiệp vụ.
8. **Dùng `mergeMap` cho latest-only search mà không guard:** A có thể ghi đè B. Dùng switchMap + reducer guard.
9. **Dùng `exhaustMap` cho mọi Save:** bỏ mất lệnh trong busy window. Kiểm thứ tự, queue hoặc coalescing policy.
10. **Không teardown request khi view chết:** subscription giữ resource. Dùng lifecycle owner/cancel notifier.
11. **Chỉ cancel HTTP, không guard state:** producer khác vẫn có thể dispatch stale outcome.
12. **Stale ViewClosed hủy GET hợp lệ:** Effect chuyển inner trước khi lọc owner. Dùng scoped notifier và accepted-action guard.
13. **Chỉ so query để chấp nhận outcome:** query giống giữa accounts. So full stamp và auth generation.
14. **Tái dùng requestId sau retry:** khó xác định outcome. Mỗi accepted retry có ID mới.
15. **Reducer gọi Date.now/HTTP/localStorage:** phá purity/determinism. Đưa dữ liệu vào actions/ports.
16. **Dùng Signals làm ledger mọi clicks:** updates có thể coalesce. Command stream cho event bắt buộc.
17. **Route navigation mặc định destroy injector:** khác theo Router reuse/config. Test lifetime thực.
18. **Persist cache không partition theo account:** data A rò sang B. Invalidate theo scope/session.
19. **Feature flag bật hai producers cùng lúc:** duplicate requests/mutations. Chỉ một owner.
20. **Chỉ test selector ẩn data khi logout:** raw Store/cache có thể còn private rows. Test reducer reset.
21. **MockStore test reducer behavior:** MockStore không chạy reducer thật. Dùng pure reducer/real Store.
22. **Đếm lượt effect/thêm sleep để “ổn định”:** dựa scheduler nội bộ, không chứng minh output. Chờ đúng source và assert behavior.
23. **Client-side scopeKey coi như quyền truy cập:** attacker có thể dispatch action. Backend luôn authz.
24. **Action log chứa token/PII:** DevTools/logging có retention ngoài ý muốn. Tối giản và scrub payloads.

## 28. Checklist triển khai và nguồn tham khảo

### 28.1. Checklist trước khi merge

- **Naming:** Domain `Product` khác raw `ProductDto`? `CatalogSearchVm` khác `CatalogState`?
- **Events:** Actions thể hiện user intent/outcome/lifecycle, không chỉ `SetBusyTrue`?
- **Observable:** Biến stream dùng hậu tố `$` nhất quán? Signals có read API rõ?
- **Ownership:** Mỗi dữ kiện writable có một owner, writer list và lifetime được ghi?
- **Providers:** Đã chọn component/route/root theo lifetime thực? Có xét RouteReuseStrategy?
- **Session:** Auth coordinator là nguồn canonical? Scope/generation chỉ là correlation?
- **Cache:** Private cache có partition/invalidation khi đổi user/tenant?
- **Union:** Idle/loading/success/error loại trừ state tổ hợp sai?
- **Empty:** Success [] khác error/idle/signedOut?
- **Error:** Transport/domain/access/contract tách mã và retry policy?
- **401/403:** Authorization được xử lý theo auth/backend policy, không retry mù?
- **Validation:** DTO được parse/validate runtime, không chỉ ép TypeScript generic?
- **UI:** Message/translation là projection, không lưu raw server error cho user?
- **Commands:** RequestId sinh mới tại accepted intent boundary; có duplicate/idempotency policy?
- **Correlation:** Outcome giữ query/request/view/scope/generation lúc request bắt đầu?
- **Cancellation:** GET latest-only dùng switchMap, clear/logout/close có notifier?
- **Stale events:** ViewClosed cũ không cancel GET của view mới?
- **Reducer:** Success và failure muộn đều bị từ chối, state giữ nguyên?
- **Mutations:** Không coi unsubscribe của POST là rollback; backend có idempotency/receipt?
- **Selectors:** Count/isEmpty/canRetry là computed, không writable mirrors?
- **Signals:** toSignal/toObservable chỉ bridge read model; không tạo vòng write ngầm?
- **RxJS lifecycle:** takeUntilDestroyed/DestroyRef đúng scope, tránh subscribe trùng?
- **Migration:** Một writer trong từng phase; read-only adapters cho legacy consumers?
- **Feature flag:** Đã có cutover/rollback và kiểm cache schema?
- **Tests:** Reducer/selector/HTTP/fixture/Router/backend có test đúng invariant?
- **Metrics:** Không ghi token/PII vào Actions hoặc telemetry; stale rejects/duplicates quan sát được?
- **SSR/multi-tab:** State request-scoped, logout cross-tab có coordinator khi cần?
- **QA:** Không kết luận project build/tests đã pass nếu chưa thực sự chạy?

### 28.2. Tài liệu chính thức: Angular

- [Angular — Signals: computed, equality, lifecycle](https://angular.dev/guide/signals).
- [Angular — Effects và chống state propagation](https://angular.dev/guide/signals/effect).
- [Angular — Linked signals cho dependent writable state](https://angular.dev/guide/signals/linked-signal).
- [Angular — RxJS interop: toSignal/toObservable](https://angular.dev/ecosystem/rxjs-interop).
- [Angular — takeUntilDestroyed](https://angular.dev/api/core/rxjs-interop/takeUntilDestroyed).
- [Angular — HttpClient testing](https://angular.dev/guide/http/testing).
- [Angular — Component testing và fixture.whenStable](https://angular.dev/guide/testing/components-scenarios).
- [Angular — Dependency injection providers](https://angular.dev/guide/di/dependency-injection-providers).
- [Angular — Router reuse/injector cleanup](https://angular.dev/guide/routing/customizing-route-behavior).
- [Angular — RouterTestingHarness](https://angular.dev/api/router/testing/RouterTestingHarness).
- [Angular — Zoneless](https://angular.dev/guide/zoneless).

### 28.3. Tài liệu chính thức: NgRx/RxJS

- [NgRx — Store](https://ngrx.io/guide/store).
- [NgRx — Actions](https://ngrx.io/guide/store/actions).
- [NgRx — Reducers](https://ngrx.io/guide/store/reducers).
- [NgRx — Selectors](https://ngrx.io/guide/store/selectors).
- [NgRx — Store testing](https://ngrx.io/guide/store/testing).
- [NgRx — Effects](https://ngrx.io/guide/effects).
- [NgRx — Effects testing](https://ngrx.io/guide/effects/testing).
- [NgRx — concatLatestFrom](https://ngrx.io/api/operators/concatLatestFrom).
- [NgRx — Entity Adapter](https://ngrx.io/guide/entity/adapter).
- [NgRx — SignalStore](https://ngrx.io/guide/signals/signal-store).
- [NgRx — RxJS integration/rxMethod](https://ngrx.io/guide/signals/rxjs-integration).
- [RxJS — switchMap](https://rxjs.dev/api/operators/switchMap).
- [RxJS — concatMap](https://rxjs.dev/api/operators/concatMap).
- [RxJS — mergeMap](https://rxjs.dev/api/operators/mergeMap).
- [RxJS — exhaustMap](https://rxjs.dev/api/operators/exhaustMap).
- [RxJS — takeUntil](https://rxjs.dev/api/operators/takeUntil).
- [RxJS — Marble testing/TestScheduler](https://rxjs.dev/guide/testing/marble-testing).

### 28.4. Kết luận

**Ghi nhớ:** Một quy ước Angular reactive có giá trị khi mỗi kỹ sư đều trả lời được **“Dữ liệu này tên gì, ai sở hữu và được ghi, lỗi được biểu diễn thế nào, khi nào request bị hủy và outcome nào còn được chấp nhận?”**. Với dữ liệu thuần, giữ một canonical source và tạo `computed`/selectors; với I/O bất đồng bộ, dùng state union và một API/Effect owner; với search latest-only, **unsubscribe GET cũ và guard stale result tại reducer**; với logout, xóa private state/cache theo session; với mutation server, dựa vào idempotency/receipt thay vì tin vào client cancel. Khi di trú từ RxJS/BehaviorSubject sang Signals/NgRx, **chuyển quyền ghi theo từng lát cắt, không vận hành hai writable owners song song**, giữ read adapters cho consumer cũ, và cho mỗi quy ước một acceptance test rõ ràng.
