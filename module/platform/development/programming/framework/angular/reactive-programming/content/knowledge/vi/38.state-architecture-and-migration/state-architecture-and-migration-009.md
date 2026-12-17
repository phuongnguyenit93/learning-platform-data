# Tránh vừa di trú công nghệ vừa thay đổi nghiệp vụ khó đối chiếu

Một nhóm Angular đang chuyển một feature tìm kiếm và quản lý nhiệm vụ từ **NgRx Store + Effects + RxJS** sang **Signals + NgRx SignalStore**. Nhân dịp đó, nhóm muốn giảm debounce từ 300 ms xuống 150 ms, thay cách chọn mặc định, đổi thông báo lỗi, và tự động lưu form. Bản pull request cuối cùng chạy được, nhưng người kiểm thử phát hiện yêu cầu cũ đôi lúc ghi đè yêu cầu mới, kết quả trống hiển thị khác trước, và một thao tác lưu bị gửi hai lần. Vấn đề là **không thể nhanh chóng xác định lỗi đến từ thay đổi công nghệ hay thay đổi quy tắc nghiệp vụ**.

Bài **“Tránh vừa di trú công nghệ vừa thay đổi nghiệp vụ khó đối chiếu”** thuộc chương **Di trú và kiến trúc** của mô-đun **ANGULAR_REACTIVE_PROGRAMMING**. Nội dung gắn với việc tổ chức trạng thái và luồng sự kiện Angular bằng **Signals, RxJS và NgRx**, kết hợp xử lý đồng bộ/bất đồng bộ, quản lý đăng ký, hủy yêu cầu cũ và kiểm thử chuyển đổi trạng thái. Mục tiêu của bài không phải chọn một công nghệ “thắng” công nghệ kia, mà là **di trú một cách có thể đối chiếu, khoanh vùng, đo lường và hoàn tác**, đặc biệt khi source of truth và concurrency semantics thay đổi.

**Nguyên tắc cốt lõi:**

> **Chuyển cách thực hiện trước, giữ nguyên hành vi quan sát được; chỉ thay đổi hành vi nghiệp vụ trong một bước riêng, với hợp đồng và phép thử riêng.**

Điều đó không có nghĩa phải giữ mã cũ vô thời hạn hoặc cấm mọi cải thiện trong lúc migration. Nó có nghĩa **mỗi thay đổi phải được gắn nhãn, có đầu vào/đầu ra mong đợi và có cách chứng minh cụ thể**. Thay đổi nào không thể tách về mặt triển khai phải được ghi thành một ngoại lệ rõ ràng với bằng chứng tương đương hoặc bằng chứng chấp nhận chủ động việc khác biệt.

Sau bài học, bạn có thể:

- Phân biệt **di trú cơ chế** (mechanism migration), **refactor cấu trúc** và **đổi hợp đồng nghiệp vụ**.
- Xác định *behavioral baseline* và các bất biến trước khi thay NgRx/RxJS bằng Signals/SignalStore.
- Xây **characterization tests**, bảng chuyển trạng thái và bộ dữ liệu đầu vào cố định để đối chiếu hai bản.
- Giữ nguyên ngữ nghĩa **debounce, cancellation, ordering, error, loading, optimistic update và session scope** trong migration.
- Thiết kế **branch by abstraction** và adapter giúp cắt chuyển provider mà không tạo hai nguồn sự thật.
- So sánh **shadow reads** an toàn; biết vì sao không nên bật dual writes vào backend thật.
- Chọn thứ tự di trú từng lát (vertical slice), feature flag, quan sát, rollback và kế hoạch xóa legacy.
- Kiểm tra quyền/tenant/session khi đổi scope store, không đánh đồng việc code compile với dữ liệu đúng.
- Tách thay đổi nghiệp vụ như “đổi thời gian chờ” hay “đổi quy tắc chọn mặc định” thành change set có tiêu chí chấp nhận riêng.

## 1. Ba loại thay đổi khác nhau, ba cách chứng minh khác nhau

| Loại thay đổi | Ví dụ trong Angular | Mục tiêu | Cách kiểm tra |
|---|---|---|---|
| **Di trú cơ chế** | Thay đọc `store.select(selector) | async` bằng Signal `store.selectSignal(selector)()` hoặc computed | Cùng trạng thái quan sát được, cùng quyền cập nhật | Differential/characterization tests |
| **Refactor cấu trúc** | Tách `Effect` thành service xử lý I/O nhưng giữ actions/reducer | Không đổi hành vi, cải thiện boundaries | Unit + integration regression tests |
| **Đổi nghiệp vụ** | “Gõ một ký tự cũng tìm kiếm”, “tự chọn task tiếp theo”, “autosave ngay” | Hành vi khác có chủ đích | Specification mới + acceptance tests + product sign-off |
| **Đổi hợp đồng backend** | API trả `version`/`ETag`, thay validation | Thay giao thức, có thể ảnh hưởng consumers | Contract/integration tests + rollout tương thích |
| **Đổi vận hành** | Giảm concurrency từ 8 xuống 3 do quota | Khác hiệu năng/timing, có thể tác động UX | Load/latency/queue-policy tests |

Một pull request có thể chứa vài loại, nhưng nên **tách thành các đợt triển khai và phép thử độc lập**. Nếu “vừa di trú công nghệ vừa thay đổi nghiệp vụ”, khi test đỏ ta mất tín hiệu nguyên nhân.

### 1.1. Những thay đổi tưởng như kỹ thuật nhưng thực chất có ý nghĩa nghiệp vụ

- `mergeMap` → `switchMap`: có thể **loại kết quả của lệnh cũ**; với GET latest-only là hợp lý, với PATCH cần xử lý mọi intent có thể làm mất lệnh.
- `concatMap` → `mergeMap`: có thể **đảo thứ tự ghi**.
- `BehaviorSubject` → `signal`: có thể thay đổi lúc có giá trị ban đầu, equality và subscription lifetime.
- `shareReplay({refCount:false})` → `toSignal`: thay đổi thời điểm subscribe/cache/cleanup.
- `FormControl.valueChanges` → `computed`: thay đổi dirty/pristine, validation timing và ý nghĩa draft.
- `providers:[Store]` trên component → `providedIn:'root'`: thay đổi **ai chia sẻ state** và khi nào xóa dữ liệu.
- `error ⇒ []` → `error ⇒ status='error'`: có thể là **sửa lỗi nghiệp vụ**, nhưng rõ ràng là hành vi khác.
- “Dùng Signals không cần subscription” có thể che việc HTTP/Observable trong service vẫn cần cleanup theo DI owner.

Đặt tên một commit là “chore: migrate to Signals” **không biến** mọi khác biệt hành vi ở trên thành chi tiết kỹ thuật.

### 1.2. Phân loại theo quyết định của người dùng, không theo công cụ

Nếu trước đây bấm “Lưu” phải đợi server xác nhận rồi mới hiển thị “Đã lưu”, nhưng sau di trú UI hiển thị “Đã lưu” ngay lúc gọi `patchState`, đây là thay đổi **hợp đồng xác nhận giao dịch**, không phải chỉ đổi từ Redux-like state sang Signals.

Nếu trước đây chọn B trong danh sách, refresh dữ liệu cùng ID B vẫn giữ selection; sau di trú SignalStore luôn reset về A, đó là **regression hành vi** mặc dù code dùng `computed` rất gọn.

## 2. Vì sao trộn hai mục tiêu làm mất khả năng đối chiếu?

Xét hai thay đổi trong cùng PR:

~~~text
Trước:
  input "angular" -> debounce 300 ms
  HTTP GET A -> switchMap hủy request cũ
  lỗi -> trạng thái error với nút retry

Sau:
  SignalStore rxMethod
  debounce 150 ms
  chuyển sang mergeMap
  lỗi -> kết quả rỗng
~~~

Khi người dùng thấy response cũ ghi lên UI, những khả năng sau đều có vẻ hợp lý:

1. `rxMethod` được nối vào Signal sai, làm nhiều subscriptions.
2. Thay `switchMap` bằng `mergeMap` gây race.
3. Biến đổi `debounceTime` khiến request được tạo ở thời điểm khác.
4. Cách cập nhật state bỏ qua request identity.
5. Error bị chuyển thành empty, nên test không phát hiện trường hợp timeout.
6. Provider store được nâng lên root nên response của route cũ vẫn còn.

Một lần chạy end-to-end chỉ cho biết **hành vi sau khác kỳ vọng**; vì quá nhiều biến thay đổi, nó không dễ cho biết “thay đổi nào gây lỗi”. Tách thay đổi giúp ta dùng phương pháp *single-variable reasoning*:

~~~text
S0: Legacy Behavior B0; Technology T0.

S1: Migration only.
    Behavior B0; Technology T1.
    Acceptance: B(S1) ≈ B(S0) trên tập tình huống đã định nghĩa.

S2: Business change C1.
    Behavior B1; Technology T1.
    Acceptance: B(S2) đáp ứng specification mới cho C1.

S3: Business change C2.
    Behavior B2; Technology T1.
    Acceptance: B(S3) đáp ứng specification mới cho C2.
~~~

Ký hiệu \(\approx\) là **tương đương theo hợp đồng quan sát được**, không nhất thiết là bằng nhau từng property nội bộ hoặc từng lần gọi helper. Ví dụ state implementation có thể chuyển từ `ids/entities` sang readonly map, nhưng người dùng vẫn thấy cùng danh sách, quyền tương tác và kết quả cuối.

### 2.1. Chi phí nợ kỹ thuật phát sinh khi trộn mục tiêu

- **Không có baseline:** không biết behavior cũ đúng/sai thế nào.
- **Test viết theo code mới:** test vô tình hợp thức hóa bug.
- **Rollback mơ hồ:** lùi migration cũng lùi yêu cầu nghiệp vụ tốt; team ngại rollback.
- **Reviewer quá tải:** phải đồng thời hiểu operator, DI, NgRx và chính sách UX mới.
- **Telemetry khó đọc:** vừa đổi event tracking names vừa đổi tính năng nên không so trước/sau.
- **Support khó phân loại:** user báo “sau nâng cấp bị khác” nhưng không rõ là intended change hay regression.

Cách giảm rủi ro là **định nghĩa rõ đường biên “giữ nguyên gì” và “có chủ đích thay gì” trước khi viết mã**.

## 3. Behavioral baseline: phải giữ những điều nào?

Bản di trú chỉ được coi là tương đương khi những *observable outcomes* được công bố vẫn đúng. Một baseline nên gồm nhiều chiều, không chỉ snapshot state tại cuối test.

| Khía cạnh | Hợp đồng cần ghi lại | Ví dụ đo |
|---|---|---|
| Trigger | Sự kiện nào tạo command/API call | Một query sau debounce |
| Input normalization | Trim/case/locale/default | `' A '` thành `'A'` hay giữ nguyên |
| Timing | Debounce, loading lúc nào, timeout | 300 ms không có input mới |
| Concurrency | switch/concat/merge/exhaust | GET cũ bị cancel khi query mới hợp lệ |
| Ordering | Thứ tự mutation/đáp ứng | PATCH B không mở trước PATCH A complete |
| Data identity | ID/version/tenant/source | B cùng ID vẫn là cùng entity |
| Selection | Giữ, fallback, null | B còn tồn tại → giữ B |
| Error semantics | error vs empty vs stale data | 503 không được hiển thị như 0 kết quả |
| Loading | Initial load vs refresh | Không xóa selection mỗi khi refresh cùng scope |
| Persistence | Khi nào “saved” | Chỉ khi server xác nhận, trừ khi optimistic explicit |
| Lifecycle | Ai sở hữu subscription/cache | Destroy component hủy request còn pending |
| Auth/session | Logout, đổi tenant/epoch | Không cho user A data xuất hiện trong B |
| Accessibility | Nút disable/focus/aria | Submit pending không double-click |
| External contract | Payload/API/version/status | Header If-Match và idempotency key |
| Performance budget | Tải/backend/latency | Không mở 100 GET do 100 keypress |

### 3.1. Phân biệt “hành vi cũ đúng” và “bug cũ đang tồn tại”

Có những bug hiện hữu không nên trở thành spec vĩnh viễn. Cách xử lý an toàn:

1. **Ghi nhận sự thật:** characterization test cho thấy legacy đang làm gì, kể cả không tốt.
2. **Phân loại:** intended behavior, known bug, undefined behavior, non-determinism.
3. **Chọn quyết định:** migration giữ tạm behavior cũ để dễ so sánh, hoặc sửa bug bằng **change riêng có acceptance criteria**.
4. **Lưu vết:** ghi rõ waiver nếu bug nguy hiểm (ví dụ rò dữ liệu user) không được phép giữ lại trong quá trình triển khai.

Đối với lỗi bảo mật/riêng tư, không duy trì hành vi không an toàn chỉ để “parity”. Hãy chặn phát hành nếu cần và tách bản vá an toàn có test riêng **trước** hoặc **đồng thời dưới một điều kiện ngoại lệ đã công bố**, thay vì âm thầm thay đổi.

### 3.2. “Tương đương” phải nói rõ mức quan sát

Hai code paths có thể tạo request ở các frame khác nhau nhưng cùng kết quả cuối. Nếu UI contract chỉ quan tâm kết quả và policy cancellation, một khoảng chênh lệch rất nhỏ có thể được chấp nhận. Nếu sản phẩm đã cam kết debounce 300 ms để bảo vệ quota, thì thay timing 150 ms **không phải tương đương**.

Đừng so object reference của NgRx entity cũ với object mới của SignalStore: **compare theo projection/domain**, không compare toàn bộ implementation state.

## 4. Phác họa contract trước khi đụng code migration

Ví dụ feature tìm kiếm nhiệm vụ. Để bài có bộ dữ kiện nhất quán, ta định nghĩa contract mẫu rõ ràng:

**Input:** keyword do người dùng nhập, một tenant/session hiện hành, gateway đọc danh sách tasks.

**Baseline B0:** trong **một scope đang hoạt động**:

1. Trim hai đầu keyword nhưng **không tự lowercase**.
2. Sau **300 ms** không có thay đổi, xử lý giá trị normalized mới; bỏ giá trị normalized giống lần gần nhất.
3. Keyword ngắn dưới 2 ký tự → trạng thái `idle`, danh sách rỗng, **không gọi GET**.
4. Keyword hợp lệ → trạng thái `loading` tại lúc bắt đầu request; gọi một GET với query đã normalize.
5. Query mới được xử lý → ngừng nhận inner GET cũ (**latest-only**).
6. HTTP thành công → `ready` với danh sách được trả; empty list là `ready[]`, không phải `error`.
7. HTTP thất bại → `error` với thông điệp chung; không giữ kết quả query cũ ở vùng chính.
8. Đổi tenant/logout → invalidate dữ liệu private **ngay**, đóng/cancel nguồn của phiên cũ; không chờ 300 ms.
9. Nhiều HTTP kết quả khác ID/scope không được commit vào state mới.
10. User action “Lưu” **không liên quan** đến read search; migration search không được thay mutation semantics.

~~~text
Keyboard valueChanges within one tenant:
  " a "  → 300ms → "a"       → idle, không HTTP
  " ang "→ 300ms → "ang"     → loading → ready/error
  "ang"  → same normalized  → không HTTP mới
  "angular"→ 300ms           → cancel GET ang → loading → ready

Tenant/session changed:
  invalidate old UI immediately
  cancel request old scope
  establish new owner/session
  keyword mới được xử lý theo baseline B0
~~~

**Đây là contract học tập của bài**, không phải “Angular mặc định search như thế”. Khi ứng dụng thật có baseline khác, phải dùng dữ kiện thực tế của ứng dụng chứ không ép theo ví dụ.

### 4.1. Trạng thái domain dùng để đối chiếu

~~~typescript
export interface Task {
  readonly id: string;
  readonly title: string;
  readonly version: number;
}

export type SearchViewState =
  | {
      readonly status: 'idle';
      readonly query: string;
      readonly items: readonly Task[];
    }
  | {
      readonly status: 'loading';
      readonly query: string;
      readonly items: readonly Task[];
    }
  | {
      readonly status: 'ready';
      readonly query: string;
      readonly items: readonly Task[];
    }
  | {
      readonly status: 'error';
      readonly query: string;
      readonly items: readonly Task[];
      readonly message: string;
    };

export const initialSearchState: SearchViewState = {
  status: 'idle',
  query: '',
  items: [],
};
~~~

Khi so sánh legacy vs new, chỉ so projection `SearchViewState` và các hành vi quan trọng (requests, cancellation, timing, error). Không phụ thuộc chi tiết state machine của một library.

### 4.2. Bảng chuyển trạng thái có mốc rõ

| Current | Event | Next | Điều phải giữ |
|---|---|---|---|
| idle | Nhập query một ký tự, chờ debounce | idle | Không GET |
| idle/ready/error | Nhập query hợp lệ, debounce kết thúc | loading | GET đúng normalized keyword |
| loading | GET cùng request thành công | ready | items đúng request hiện hành |
| loading | GET lỗi | error | Không biến lỗi thành ready[] |
| loading | Query mới xử lý | loading mới | Ngắt subscribe GET cũ |
| ready | Query giống normalized lần trước | ready | Không GET trùng |
| mọi trạng thái | Logout/đổi tenant | idle ở scope mới | Không hiển thị dữ liệu scope cũ |
| mọi trạng thái | Component owner destroy | Không còn owner | Dọn active inner/subscription |

### 4.3. Chọn trục baseline độc lập để test

Đừng gộp mọi thứ thành một test khổng lồ có 20 events. Tạo các ca riêng:
- normalize + minimum length,
- debounce + distinct,
- GET latest-only + stale result,
- ready-empty vs error,
- auth scope change,
- component/provider destroy,
- mutation unaffected.

Sau đó mới bổ sung một **scenario E2E** xuyên nhiều bước để xác nhận wiring.

## 5. Phân tích vùng tác động: từ UI đến server

Một migration có thể thay các điểm sau:

~~~mermaid
flowchart LR
  U["UI input / form"] --> C["Commands & normalized inputs"]
  C --> E["RxJS pipeline / Effect / rxMethod"]
  E --> G["Gateway / HttpClient"]
  G --> S["Backend + domain rules"]
  S --> E
  E --> R["State owner / reducer / SignalStore"]
  R --> P["Selectors / computed projection"]
  P --> U

  A["Auth / tenant / session"] --> C
  A --> E
  A --> R
~~~

Ở mỗi mũi tên có một hợp đồng. Thay cách lưu state nhưng giữ nguyên gateway nên vẫn phải xác nhận: GET đã được phát lúc nào, được cancel ra sao, và response nào được nhận vào state. Thay gateway/backend ngay cùng lần migration store làm mất một điểm đối chiếu quan trọng.

### 5.1. Phân chia trách nhiệm cụ thể

| Boundary | Trách nhiệm | Điểm kiểm thử |
|---|---|---|
| UI/form | Ý định của người dùng, validation hiển thị | Component test |
| Commands | Normalize, validate intent, assign scope | Unit/contract test |
| Async executor | Debounce, switch/concat/merge/exhaust, cancel | Marble + HTTP tests |
| API gateway | Request/response shape, errors, auth headers | HttpTestingController + contract test |
| State owner | Ghi một nguồn sự thật, commit transitions | Reducer/SignalStore tests |
| Derived projection | Danh sách/selection/view state | Selector/computed parity |
| Auth boundary | Login/logout/epoch/tenant isolation | Multi-session tests |
| Backend | Permissions, transactions, versions | API integration tests |

### 5.2. Chốt “không đổi” tại một boundary duy nhất

Một bước migration tốt có thể chỉ là:

> “Thay adapter đọc data từ Observable selector thành Signal cho component, nhưng giữ nguyên Store reducer/Effects, HTTP gateway và các actions.”

Một bước khác:

> “Chuyển owner từ NgRx feature reducer sang SignalStore, nhưng tiếp tục dùng cùng một pure search transformation và gateway; chỉ thay cách commit state.”

Những câu này tạo ra phép đối chiếu rõ ràng. Câu “viết lại toàn bộ màn hình cho hiện đại” thì không.

## 6. Bắt đầu bằng adapter thay vì viết lại logic nghiệp vụ

Để so sánh hai công nghệ, hãy giữ phần domain contract ở một nơi độc lập với framework:

~~~typescript
// search-contract.ts
import { Observable } from 'rxjs';
import {
  SearchViewState,
  Task,
} from './search.model';

export interface SearchQuery {
  readonly tenantId: string;
  readonly sessionEpoch: number;
  readonly keyword: string;
}

export abstract class TaskSearchGateway {
  abstract search(
    tenantId: string,
    normalizedKeyword: string,
  ): Observable<readonly Task[]>;
}

export interface SearchPort {
  readonly state: () => SearchViewState;

  setKeyword(keyword: string): void;
  switchScope(
    tenantId: string,
    sessionEpoch: number
  ): void;
  destroy(): void;
}
~~~

Đây là **interface ứng dụng thiết kế**, không phải API sẵn có của Angular/NgRx. Lợi ích của port: UI có thể phụ thuộc vào **hợp đồng** (đọc view state + gửi intent) thay vì biết implementation đang ở NgRx Store hay SignalStore. Một feature flag có thể quyết định **một owner** thực thi port đó.

### 6.1. Tách pure domain helpers

~~~typescript
export function normalizeKeyword(raw: string): string {
  return raw.trim();
}

export function canSearch(query: string): boolean {
  return query.length >= 2;
}

export function toReadyState(
  query: string,
  items: readonly Task[],
): SearchViewState {
  return {
    status: 'ready',
    query,
    items,
  };
}
~~~

Các hàm này có thể dùng chung trong hai implementations trong **giai đoạn migration**, để chắc chắn nghiệp vụ normalize/validation không vô tình đổi. Khi muốn đổi yêu cầu “ít nhất 2 ký tự” thành “ít nhất 1”, hãy mở một change riêng cho `canSearch`, cập nhật test contract và thông tin cho product.

### 6.2. Đừng chia sẻ sai phần cần được đối chiếu

Nếu cả old và new cùng gọi một hàm có bug, differential test có thể cho kết quả “bằng nhau” dù cả hai sai. Vì vậy cần **hai lớp kiểm chứng**:

1. **Characterization parity:** old/new có giống nhau theo baseline không?
2. **Acceptance oracle độc lập:** kết quả có đúng hợp đồng nghiệp vụ do product/backend xác nhận không?

Không dùng “old === new” như định nghĩa duy nhất của chất lượng.

## 7. Giữ cùng một RxJS policy khi đổi state owner

Để tránh di trú NgRx **và** sửa concurrency cùng lúc, hãy tách logic tìm kiếm thành một phép biến đổi nhận scopes, keyword events và gateway, trả `Observable<SearchViewState>`. Nó có I/O qua gateway nhưng **không tự ghi NgRx Store hay SignalStore**. Các adapters có thể dùng lại trong giai đoạn chuyển đổi.

### 7.1. Pipeline B0 với xử lý scope tức thời

~~~typescript
// search-stream.ts
import {
  Observable,
  concat,
  of,
  switchMap,
  map,
  debounceTime,
  distinctUntilChanged,
  catchError,
  startWith,
} from 'rxjs';

import {
  SearchViewState,
  initialSearchState,
} from './search.model';

import {
  TaskSearchGateway,
  normalizeKeyword,
  canSearch,
  toReadyState,
} from './search-contract';

export interface SearchScope {
  readonly tenantId: string;
  readonly sessionEpoch: number;
}

export function createSearchState$(
  scopes$: Observable<SearchScope>,
  keywords$: Observable<string>,
  api: TaskSearchGateway,
): Observable<SearchViewState> {
  return scopes$.pipe(
    // Scope là outer: mỗi lần đổi scope hủy toàn bộ
    // pipeline keywords và HTTP thuộc scope cũ.
    switchMap((scope) =>
      keywords$.pipe(
        map(normalizeKeyword),
        debounceTime(300),
        distinctUntilChanged(),

        switchMap((query): Observable<SearchViewState> => {
          if (!canSearch(query)) {
            return of({
              status: 'idle',
              query,
              items: [],
            });
          }

          const loading: SearchViewState = {
            status: 'loading',
            query,
            items: [],
          };

          return concat(
            of(loading),
            api.search(scope.tenantId, query).pipe(
              map((items) => toReadyState(query, items)),
              catchError(() =>
                of<SearchViewState>({
                  status: 'error',
                  query,
                  items: [],
                  message: 'Không thể tải kết quả.',
                })
              )
            )
          );
        }),

        // Mỗi scope mới reset view NGAY,
        // không chờ 300 ms debounce của keyword.
        startWith(initialSearchState)
      )
    )
  );
}
~~~

*Phạm vi ví dụ:* `scopes$` phát scope hợp lệ lúc khởi tạo và mỗi lần đổi; logout phải **invalidate scope ngay** qua sentinel/teardown auth owner, không chờ query. Một outer `switchMap` đang hoạt động unsubscribe nguồn của scope cũ. Backend vẫn phải xác thực quyền trên từng request, không tin `tenantId` do client gửi.

### 7.2. Tại sao scope switch phải nằm ngoài debounce?

Nếu thay bằng `combineLatest([scope$, keyword$]).pipe(debounceTime(300), ...)`, một lần đổi tenant cũng có thể bị trì hoãn 300 ms. Trong ví dụ, source scopes là outer:

~~~text
Scope A: loading GET "ang".
t=100ms: đổi sang scope B
  - unsubscribe GET thuộc A;
  - emit idle cho B ngay;
  - chưa chờ keyword qua debounce.
t>100ms: keywords mới xử lý trong scope B.
~~~

Nếu ứng dụng cũ chủ đích giữ query rồi tìm kiếm lại ngay trên scope mới, phải ghi đúng baseline đó và cho phép một phép biến đổi riêng. Không thể coi cách trên là “mặc định Angular”.

### 7.3. Phần nào chưa thuộc hợp đồng của pipeline mẫu?

- Auth headers, schema validation và backend rights thuộc gateway/backend.
- Loading xảy ra **khi request bắt đầu sau debounce**, không phải ngay lúc raw input đổi.
- Không tự thêm retry, timeout, optimistic cache hoặc pagination nếu legacy không có.
- Gateway trả `Observable`; với Promise callback ngoài RxJS, cần generation/session guard.
- Scope thay sang cùng tenant nhưng `sessionEpoch` khác vẫn phải emit sự kiện mới.
- Error hiện là một trạng thái riêng, không đồng nhất với kết quả tìm kiếm trống.

## 8. Legacy adapter: vẫn để NgRx reducer làm nguồn sự thật

Bước extraction đầu tiên có thể **không thay cách component dispatch actions hoặc đọc selectors**. Chỉ trích xuất phép biến đổi sang helper có thể test. Các snippets dưới đây minh họa một feature đơn giản; nếu dự án có nhiều action types, giữ nguyên public action contract thật thay vì đổi tên chỉ cho gọn.

### 8.1. Actions và reducer

~~~typescript
// search.actions.ts
import {
  createActionGroup,
  emptyProps,
  props,
} from '@ngrx/store';

import { SearchScope } from './search-stream';
import { SearchViewState } from './search.model';

export const SearchActions = createActionGroup({
  source: 'Task Search',
  events: {
    'Keyword Changed': props<{ raw: string }>(),
    'Scope Changed': props<{ scope: SearchScope }>(),
    'View Updated': props<{ view: SearchViewState }>(),
    'Owner Closed': emptyProps(),
  },
});
~~~

~~~typescript
// search.reducer.ts
import { createReducer, on } from '@ngrx/store';
import { SearchActions } from './search.actions';
import {
  SearchViewState,
  initialSearchState,
} from './search.model';

export const searchReducer = createReducer(
  initialSearchState,
  on(SearchActions.viewUpdated, (_previous, { view }) => view),
  on(SearchActions.ownerClosed, () => initialSearchState)
);
~~~

Reducer là **writer duy nhất** của NgRx feature state. Store mới **chưa** được bật đồng thời; component vẫn đọc từ NgRx selectors. Khi owner đóng, ngoài reset reducer còn phải ngăn Effect và callbacks cũ dispatch vào scope mới (teardown/generation guard).

### 8.2. Effect chuyển state stream thành actions

~~~typescript
// search.effects.ts
import { Injectable, inject } from '@angular/core';
import { Actions, createEffect, ofType } from '@ngrx/effects';
import { map, startWith } from 'rxjs';

import { SearchActions } from './search.actions';
import {
  createSearchState$,
  SearchScope,
} from './search-stream';
import { TaskSearchGateway } from './search-contract';

// Token/service do auth owner thật cung cấp.
export abstract class SearchSessionSource {
  abstract readonly initialScope: SearchScope;
}

@Injectable()
export class SearchEffects {
  private readonly actions$ = inject(Actions);
  private readonly api = inject(TaskSearchGateway);
  private readonly session = inject(SearchSessionSource);

  private readonly scopes$ = this.actions$.pipe(
    ofType(SearchActions.scopeChanged),
    map(({ scope }) => scope),
    startWith(this.session.initialScope)
  );

  private readonly keywords$ = this.actions$.pipe(
    ofType(SearchActions.keywordChanged),
    map(({ raw }) => raw)
  );

  readonly view$ = createEffect(() =>
    createSearchState$(
      this.scopes$,
      this.keywords$,
      this.api,
    ).pipe(
      map((view) => SearchActions.viewUpdated({ view }))
    )
  );
}
~~~

**Cảnh báo lifecycle:** đoạn mẫu chưa nối `ownerClosed` vào cleanup của root Effect; trong ứng dụng thật, auth logout cần scope invalidation/teardown hoặc epoch guard, không chỉ reset reducer. Nếu Scope chưa sẵn sàng, phải xử lý auth initialization trước khi `initialScope` được cung cấp. Bản đầy đủ cần kiểm thử điểm này.

### 8.3. Ba commits đầu nên có nghĩa riêng

~~~text
Commit M1 — Extract helper:
  NgRx Store/Effects/actions/HttpClient giữ nguyên.
  B0 debounce/switchMap/error contract được test.
  UI và provider chưa đổi.

Commit M2 — Add new adapter behind SearchPort:
  SignalStore có thể triển khai cùng B0.
  So old/new theo fixture và trace, không ghi song song.

Commit M3 — Cut over one owner:
  Flag chọn duy nhất legacy hoặc new writer.
  B0 vẫn giữ, có metrics và rollback.
  Không thêm UX/business rule trong commit này.
~~~

Nếu legacy actions là API của features khác, **giữ names/payloads và deprecation path**. Một lúc đổi event contracts + state technology + UX rule sẽ khiến consumers không còn điểm chung để đối chiếu.

## 9. SignalStore adapter: chuyển state commit, không đổi nghiệp vụ

Sau khi pipeline B0 có tests, ta chuyển nơi lưu view state từ reducer sang SignalStore. Quan trọng là **không tự ý thay pipeline RxJS bằng operator mới** chỉ để thể hiện “di trú hoàn toàn sang Signals”.

### 9.1. Một SignalStore chỉ ghi một nguồn view state

~~~typescript
// search-signal.store.ts
import { inject } from '@angular/core';
import {
  Observable,
  Subscription,
} from 'rxjs';
import {
  signalStore,
  withState,
  withMethods,
  withHooks,
  patchState,
} from '@ngrx/signals';

import {
  SearchViewState,
  initialSearchState,
} from './search.model';
import {
  SearchScope,
  createSearchState$,
} from './search-stream';
import { TaskSearchGateway } from './search-contract';

export const SearchSignalStore = signalStore(
  withState<{ view: SearchViewState }>({
    view: initialSearchState,
  }),

  withMethods((store, gateway = inject(TaskSearchGateway)) => {
    let active: Subscription | null = null;
    let disposed = false;

    return {
      connect(
        scopes$: Observable<SearchScope>,
        keywords$: Observable<string>,
      ): void {
        if (disposed) return;

        active?.unsubscribe();
        active = createSearchState$(
          scopes$,
          keywords$,
          gateway
        ).subscribe((view) => {
          if (!disposed) {
            patchState(store, { view });
          }
        });
      },

      disconnect(): void {
        active?.unsubscribe();
        active = null;
        patchState(store, { view: initialSearchState });
      },

      release(): void {
        if (disposed) return;
        disposed = true;
        active?.unsubscribe();
        active = null;
      },
    };
  }),

  withHooks({
    onDestroy(store) {
      store.release();
    },
  })
);
~~~

Một `view` là source of truth của adapter mới. Không tạo thêm một `this.results = signal(...)` ở component rồi đồng bộ hai writables bằng `effect`. Dùng `computed` để suy dữ liệu trình bày từ `store.view()`.

### 9.2. Provider scope và vòng đời

~~~typescript
// task-search.component.ts
import {
  Component,
  DestroyRef,
  inject,
} from '@angular/core';
import {
  BehaviorSubject,
  Subject,
} from 'rxjs';

import { SearchSignalStore } from './search-signal.store';
import { SearchScope } from './search-stream';

@Component({
  standalone: true,
  selector: 'app-task-search',
  providers: [SearchSignalStore],
  template: `
    <input
      type="search"
      aria-label="Tìm nhiệm vụ"
      (input)="setRawKeyword($any($event.target).value)"
    />

    @if (store.view().status === 'loading') {
      <p data-testid="loading">Đang tải...</p>
    }
    @if (store.view().status === 'error') {
      <p data-testid="error">Không thể tải kết quả.</p>
    }
    @if (store.view().status === 'ready') {
      @for (task of store.view().items; track task.id) {
        <p>{{ task.title }}</p>
      }
    }
  `,
})
export class TaskSearchComponent {
  readonly store = inject(SearchSignalStore);
  private readonly destroyRef = inject(DestroyRef);

  private readonly scope$ = new BehaviorSubject<SearchScope>({
    tenantId: 'verified-tenant',
    sessionEpoch: 1,
  });
  private readonly keyword$ = new Subject<string>();

  constructor() {
    this.store.connect(
      this.scope$.asObservable(),
      this.keyword$.asObservable()
    );

    this.destroyRef.onDestroy(() => {
      this.keyword$.complete();
      this.scope$.complete();
    });
  }

  setRawKeyword(raw: string): void {
    this.keyword$.next(raw);
  }

  changeScope(scope: SearchScope): void {
    this.scope$.next(scope);
  }
}
~~~

`verified-tenant` chỉ là ví dụ dữ liệu; production phải lấy scope từ auth/route coordinator đã xác minh, không lấy `tenantId` raw input. Store được provide ở component nên `withHooks.onDestroy` dọn active stream khi component thật sự bị hủy. **Route reuse không luôn destroy component**; `changeScope` phải được gọi với scope mới đúng thời điểm.

### 9.3. Một UI event không có hai writers

~~~text
UI event -> SearchPort (một implementation active)
              |
              +-- flag legacy -> NgRx actions/reducer
              |
              +-- flag new    -> SignalStore

Không dispatch actions rồi đồng thời gọi SignalStore.load().
Không để hai pipelines cùng gửi backend mutations.
~~~

Một “shadow” chỉ được dùng để tính toán/so sánh không side effect, không phải **hai luồng ghi dữ liệu cạnh tranh**. Xem mục 14 để hiểu cách đối chiếu an toàn.

## 10. Characterization tests: ghi lại behavior trước khi bật store mới

Bài test characterization trả lời: **legacy đang làm gì trên một tập inputs có kiểm soát?** Nó nên được chạy/ghi lại **trước khi đổi provider hoặc thay operator**. Một test được viết sau khi migration hoàn tất rất dễ vô tình khẳng định hành vi mới thay vì phát hiện regression so với B0.

### 10.1. Test domain helpers đơn giản

~~~typescript
// search-contract.spec.ts
import {
  canSearch,
  normalizeKeyword,
} from './search-contract';

describe('Search behavior B0', () => {
  it('trim nhưng không tự lowercase', () => {
    expect(normalizeKeyword('  Angular  ')).toBe('Angular');
    expect(normalizeKeyword('  A b  ')).toBe('A b');
  });

  it('ít hơn hai ký tự thì không tìm kiếm', () => {
    expect(canSearch('')).toBeFalse();
    expect(canSearch('a')).toBeFalse();
    expect(canSearch('ab')).toBeTrue();
  });
});
~~~

Test trên chưa đủ vì **concurrency, loading và HTTP errors** là phần lớn rủi ro migration. Với chúng, cần test pipeline/Effect bằng virtual time và kiểm tra subscriptions.

### 10.2. Golden case có dữ kiện đầu vào cố định

~~~json
{
  "case": "B0_search_normalization_and_debounce",
  "scope": {
    "tenantId": "tenant-A",
    "sessionEpoch": 10
  },
  "rawInputs": [
    { "timeMs": 0, "value": " an " },
    { "timeMs": 100, "value": " ang " },
    { "timeMs": 200, "value": " angular " }
  ],
  "debounceMs": 300,
  "expectedRequest": {
    "atMs": 500,
    "query": "angular"
  },
  "response": {
    "atMs": 550,
    "items": [
      { "id": "42", "title": "Angular Task", "version": 7 }
    ]
  },
  "expectedFinalStatus": "ready"
}
~~~

Vì input cuối lúc 200 ms và không có input mới, `debounceTime(300)` phát lúc khoảng **500 ms**; HTTP response giả định đến sau **50 ms**, nên final `ready` ở khoảng **550 ms**. Đó là dữ liệu *tự tạo cho bài học*, không phải số liệu production.

### 10.3. Không đưa private production snapshots vào test repo

Golden fixtures có thể dùng ID giả và nội dung được tổng hợp; không dùng token, email thật, thông tin hợp đồng, địa chỉ hoặc dữ liệu khách hàng để “so sánh chi tiết hơn”. Không snapshot toàn bộ NgRx root store gồm thông tin private chỉ để di trú một panel.

## 11. Test RxJS time và cancellation bằng virtual clock

`TestScheduler.run` tạo clock ảo cho `debounceTime(300)` và fake HTTP. Dưới run mode, `1 frame ≈ 1 ms` theo quy ước thời gian của TestScheduler. Hãy ghi rõ mốc và không dùng `setTimeout` thật.

### 11.1. Một burst chỉ mở một GET sau debounce

~~~typescript
// search-stream.spec.ts
import { TestScheduler } from 'rxjs/testing';
import { createSearchState$ } from './search-stream';
import {
  SearchViewState,
} from './search.model';
import {
  TaskSearchGateway,
} from './search-contract';

it('B0: một burst chỉ tìm angular lúc 500 ms', () => {
  const scheduler = new TestScheduler((actual, expected) => {
    expect(actual).toEqual(expected);
  });

  scheduler.run(({ cold, flush }) => {
    const scopes$ = cold('s', {
      s: { tenantId: 'tenant-A', sessionEpoch: 10 },
    });

    // a@0, b@100, c@200.
    const keywords$ = cold('a 99ms b 99ms c', {
      a: ' an ',
      b: ' ang ',
      c: ' angular ',
    });

    const calls: Array<{ query: string; at: number }> = [];

    const gateway: TaskSearchGateway = {
      search(_tenant, query) {
        calls.push({ query, at: scheduler.frame });

        return cold('50ms r|', {
          r: [
            { id: '42', title: 'Angular Task', version: 7 },
          ],
        });
      },
    };

    const seen: SearchViewState[] = [];

    createSearchState$(scopes$, keywords$, gateway)
      .subscribe((view) => seen.push(view));

    flush();

    expect(calls).toEqual([
      { query: 'angular', at: 500 },
    ]);

    expect(seen[seen.length - 1]).toEqual({
      status: 'ready',
      query: 'angular',
      items: [
        { id: '42', title: 'Angular Task', version: 7 },
      ],
    });
  });
});
~~~

Dòng `cold('a 99ms b 99ms c')` dùng time progression. Nếu muốn chuyển timing 300→150 ms sau migration, test này phải được **đổi trong PR nghiệp vụ riêng**, kèm lý do/quota. Trong PR đổi store, nếu test phải sửa từ 500 xuống 350 ms mới xanh, đó là bằng chứng behavior đã đổi.

### 11.2. Test hủy GET cũ khi query mới được xử lý

Chọn input cách nhau đủ lâu để request A **đã bắt đầu** trước khi B qua debounce:

~~~text
t=0:      raw "an"
t=300:    query "an" qua debounce -> GET A active
t=400:    raw "angular"
t=700:    query "angular" qua debounce -> unsubscribe GET A, mở GET B
t=750:    GET B trả -> ready "angular"
t=900:    A lẽ ra trả, nhưng đã bị unsubscribe @700
~~~

Một test đủ mạnh cần **hai assertion độc lập**:

1. Sau t=750, view `ready` có query `angular`.
2. Subscription của GET A kết thúc tại t=700 (không phải tự complete @900).

Nếu test chỉ assert kết quả cuối, một implementation `mergeMap` sai có thể vẫn “vô tình xanh” tùy thứ tự response. Có thể dùng `expectSubscriptions(requestA$.subscriptions)` trong TestScheduler hoặc `TestRequest.cancelled` của `HttpTestingController`.

### 11.3. Test lỗi không biến thành ready-empty

~~~typescript
it('503 được coi là error, không phải ready []', () => {
  const scheduler = new TestScheduler((actual, expected) => {
    expect(actual).toEqual(expected);
  });

  scheduler.run(({ cold, flush }) => {
    const scopes$ = cold('s', {
      s: { tenantId: 'tenant-A', sessionEpoch: 10 },
    });
    const keywords$ = cold('a', {
      a: 'angular',
    });

    const gateway: TaskSearchGateway = {
      search: () =>
        cold('10ms #', undefined, new Error('503')),
    };

    const seen: SearchViewState[] = [];

    createSearchState$(scopes$, keywords$, gateway)
      .subscribe((view) => seen.push(view));

    flush();

    expect(seen[seen.length - 1]).toEqual({
      status: 'error',
      query: 'angular',
      items: [],
      message: 'Không thể tải kết quả.',
    });
  });
});
~~~

`ready:[]` nghĩa là server **tìm kiếm thành công và không có kết quả**; `error` nghĩa là thất bại, có thể cần retry. Nếu migration đổi hai trạng thái này, đó là thay đổi nghiệp vụ/UX cần test riêng.

### 11.4. Lưu ý TestScheduler và native Promise

`TestScheduler.run` điều khiển schedulers của RxJS trong phạm vi được hỗ trợ; nó không mặc định biến mọi Promise bên ngoài thành tác vụ ảo cùng cơ chế với `cold/hot`. Nếu gateway dùng SDK Promise không abort được, test với deferred Promise và generation guard (mục 19), hoặc cô lập phần Observable conversion để kiểm thử riêng.

## 12. Kiểm thử component và HTTP trước/sau migration

Một API có thể được gọi giống nhau từ NgRx Effect hoặc SignalStore, nhưng cách inject provider và dọn subscription khác nhau. Test cần kiểm tra **cùng behavior ở boundary HttpClient**.

### 12.1. Test fake gateway tránh gắn vào implementation

~~~typescript
import {
  Observable,
  Subject,
} from 'rxjs';

class FakeSearchGateway extends TaskSearchGateway {
  readonly calls: Array<{
    tenantId: string;
    query: string;
  }> = [];

  private readonly responses = new Map<
    string,
    Subject<readonly Task[]>
  >();

  search(
    tenantId: string,
    normalizedKeyword: string
  ): Observable<readonly Task[]> {
    this.calls.push({
      tenantId,
      query: normalizedKeyword,
    });

    const response = new Subject<readonly Task[]>();
    this.responses.set(normalizedKeyword, response);
    return response.asObservable();
  }

  succeed(query: string, items: readonly Task[]): void {
    const response = this.responses.get(query);
    if (!response) throw new Error('Query chưa được mở.');
    response.next(items);
    response.complete();
  }
}
~~~

*Giới hạn của fake:* Map keyed chỉ theo query nên dùng cho **một request mỗi query** trong từng test. Khi kiểm thử nhiều requests cùng query hoặc multi-tenant, dùng `requestId`/scope trong fake để phân biệt từng lượt, không ghi đè entry Map rồi suy sai.

### 12.2. Test SignalStore đúng injector

~~~typescript
import { TestBed } from '@angular/core/testing';
import {
  BehaviorSubject,
  Subject,
} from 'rxjs';
import {
  SearchSignalStore,
} from './search-signal.store';

it('component-scoped SignalStore dọn subscription khi destroy', () => {
  const gateway = new FakeSearchGateway();

  TestBed.configureTestingModule({
    providers: [
      { provide: TaskSearchGateway, useValue: gateway },
      SearchSignalStore,
    ],
  });

  const store = TestBed.inject(SearchSignalStore);
  const scopes$ = new BehaviorSubject({
    tenantId: 'tenant-A',
    sessionEpoch: 10,
  });
  const keywords$ = new Subject<string>();

  store.connect(scopes$, keywords$);

  // Đây là test TESTBED-PROVIDED store, chưa phải test component.
  // Các test component cần lấy từ fixture element injector.

  store.disconnect();
  expect(store.view().status).toBe('idle');
});
~~~

Khi provider được đặt trên `@Component({providers:[SearchSignalStore]})`, lấy store từ `fixture.componentInstance.store` hoặc `fixture.debugElement.injector.get(SearchSignalStore)`, không mặc định lấy bằng `TestBed.inject`. Để xác nhận **fixture.destroy** thực sự dọn inner HTTP, cần test thành phần đang pending (mục 12.3), không suy từ `store.disconnect()` thủ công.

### 12.3. HttpTestingController: hủy request cũ và đúng DI owner

~~~typescript
// Ý tưởng integration (dùng fakeAsync/tick cho debounce):
import {
  fakeAsync,
  tick,
  TestBed,
} from '@angular/core/testing';
import {
  provideHttpClient,
} from '@angular/common/http';
import {
  HttpTestingController,
  provideHttpClientTesting,
} from '@angular/common/http/testing';

it('GET an bị cancel khi angular đã qua debounce', fakeAsync(() => {
  TestBed.configureTestingModule({
    imports: [TaskSearchComponent],
    providers: [
      provideHttpClient(),
      provideHttpClientTesting(),
      HttpTaskSearchGateway, // Adapter HttpClient do ứng dụng cung cấp.
      {
        provide: TaskSearchGateway,
        useExisting: HttpTaskSearchGateway,
      },
    ],
  });

  const fixture = TestBed.createComponent(TaskSearchComponent);
  const http = TestBed.inject(HttpTestingController);
  const component = fixture.componentInstance;

  component.setRawKeyword('an');
  tick(300);

  const old = http.expectOne((request) =>
    request.url === '/api/tasks/search'
    && request.params.get('q') === 'an'
  );

  component.setRawKeyword('angular');
  tick(300);

  expect(old.cancelled).toBeTrue();

  const current = http.expectOne((request) =>
    request.url === '/api/tasks/search'
    && request.params.get('q') === 'angular'
  );

  current.flush([
    { id: '42', title: 'Angular Task', version: 7 },
  ]);

  expect(component.store.view().status).toBe('ready');
  expect(component.store.view().query).toBe('angular');

  fixture.destroy();
  http.verify({ ignoreCancelled: true });
}));
~~~

`HttpTaskSearchGateway` là **adapter ứng dụng phải định nghĩa** để triển khai `TaskSearchGateway.search` bằng `HttpClient.get`. Endpoint trong snippet là ví dụ. Test không nên được dán vào dự án mà chưa có adapter tương ứng; xem mục 12.4 để có class mẫu.

### 12.4. Adapter HttpClient cho test trên

~~~typescript
// http-task-search.gateway.ts
import { Injectable, inject } from '@angular/core';
import { HttpClient } from '@angular/common/http';
import { Observable } from 'rxjs';

@Injectable()
export class HttpTaskSearchGateway
  extends TaskSearchGateway {

  private readonly http = inject(HttpClient);

  search(
    tenantId: string,
    normalizedKeyword: string,
  ): Observable<readonly Task[]> {
    return this.http.get<readonly Task[]>(
      '/api/tasks/search',
      {
        params: { q: normalizedKeyword },
        headers: {
          'X-Tenant-Context': tenantId,
        },
      }
    );
  }
}
~~~

**Cảnh báo bảo mật:** header `X-Tenant-Context` chỉ minh họa truyền context, **không phải bằng chứng quyền**. Backend phải suy quyền từ token/session đã xác minh, kiểm tra tenant membership và mọi request. `HttpClient.get<T>` là generic TypeScript, **không tự validate JSON**. Nếu response chứa dữ liệu private, gateway cần validate payload và không chia sẻ cache xuyên session.

### 12.5. Hai test khác nhau cần tồn tại

- **Unit pipeline:** `TestScheduler` chứng minh debounce/switchMap/error semantics.
- **Angular integration:** `HttpTestingController` + `fixture.destroy()` chứng minh actual DI owner và HttpClient cancellation.

Một loại test không thay loại còn lại. Test state đúng chưa chứng minh subscription đã dọn; test HTTP cancellation đúng chưa chứng minh UI fallback/copy/errors đúng.

## 13. Tạo phép đối chiếu theo domain, không so internal implementation

Khi old dùng `EntityState<Task>` và new dùng Signals từ array/map, diff trực tiếp hai object state sẽ nhiễu bởi metadata, memoization và reference identity.

### 13.1. Projection chung cho phép so

~~~typescript
export interface SearchComparable {
  readonly status: SearchViewState['status'];
  readonly query: string;
  readonly items: readonly {
    id: string;
    title: string;
    version: number;
  }[];
  readonly hasError: boolean;
}

export function toComparable(
  state: SearchViewState,
): SearchComparable {
  return {
    status: state.status,
    query: state.query,
    // Giữ thứ tự nếu UI contract yêu cầu thứ tự.
    items: state.items.map(({ id, title, version }) => ({
      id,
      title,
      version,
    })),
    hasError: state.status === 'error',
  };
}
~~~

Nếu legacy dùng ID order từ backend và new tự sort theo title, **đừng sort cả hai trong comparator** để làm diff biến mất; order là hành vi quan sát được. Chỉ bỏ những metadata **không nằm trong contract** như reference object, cache hash hoặc object freeze implementation detail.

### 13.2. Comparator không bỏ qua thông báo lỗi nếu đó là business contract

Ví dụ trên chỉ so `hasError`, không so `message`. Nếu UX/tuân thủ yêu cầu một thông báo cụ thể, hãy thêm `errorCode/messageKey` vào comparable. Ngược lại, khi lỗi từ runtime được localization khác nhau nhưng domain outcome giống nhau, có thể chuẩn hóa về một error category. **Mọi field bị loại khỏi comparator phải có lý do**.

### 13.3. So traces theo checkpoints ổn định

~~~text
Checkpoints của B0:
  T0: scope A vừa active -> idle.
  T1: keyword hợp lệ đi qua debounce -> loading.
  T2: GET trả -> ready(items).
  T3: keyword B đi qua debounce -> loading B.
  T4: GET A trả muộn -> không tạo commit.
  T5: GET B trả -> ready B.
  T6: logout -> idle và không còn private items.
~~~

Compare outcome tại các **checkpoint domain** và cả side effects quan trọng (GET count, cancellations). Không buộc RxJS Observable emissions và Signal/computed reads phải có **chung một scheduler frame** nếu UI contract chỉ đòi cùng trạng thái sau stabilization; nhưng nếu latency là SLO hoặc request trigger đúng 300 ms, thời gian vẫn phải được assert.

## 14. Shadow compare: đối chiếu an toàn, không song ghi

*Shadow mode* nghĩa là tính/quan sát một bản triển khai khác mà chưa trao quyền điều khiển sản phẩm cho bản đó. Nhưng **shadow không đồng nghĩa chạy hai pipelines đầy đủ cùng side effects**.

| Cách đối chiếu | Làm gì? | Mức rủi ro |
|---|---|---|
| **Pure replay** | Hai state transitions nhận cùng trace inputs/responses giả | Thấp; không gọi network/mutation |
| **Read-only projection** | Legacy nhận response thật; new chỉ tính view từ snapshot đã được validate | Thấp nếu logging và dữ liệu được bảo vệ |
| **Duplicate GET shadow** | Cả hai gọi GET độc lập | Tăng tải, quota, latency; phản hồi có thể khác vì thời điểm |
| **Dual writes vào server** | Cả hai gửi PATCH/POST/DELETE | **Không an toàn mặc định** |
| **Hai state writers trên cùng UI** | Reducer và SignalStore đều cập nhật view được render | Source-of-truth ambiguity, race, flicker |

Ưu tiên pure replay/read-only projection khi muốn chứng minh di trú công nghệ mà chưa thay nghiệp vụ. Nếu có nhu cầu duplicate GET, phải có quota, privacy review và cách tránh rate limit. **Không bật hai luồng mutations thật để kiểm tra parity**.

### 14.1. So projection từ snapshot đã nhận

~~~typescript
interface SearchSnapshot {
  readonly status: 'idle' | 'loading' | 'ready' | 'error';
  readonly query: string;
  readonly tasks: readonly Task[];
}

function legacyProjection(input: SearchSnapshot): SearchComparable {
  return {
    status: input.status,
    query: input.query,
    items: input.tasks.map(({ id, title, version }) => ({
      id, title, version,
    })),
    hasError: input.status === 'error',
  };
}

function candidateProjection(input: SearchSnapshot): SearchComparable {
  // Một phép chiếu thuần để đọc so sánh:
  // KHÔNG dispatch action, gọi API hoặc patchState.
  const items = input.tasks.map((task) => ({
    id: task.id,
    title: task.title,
    version: task.version,
  }));

  return {
    status: input.status,
    query: input.query,
    items,
    hasError: input.status === 'error',
  };
}

function compareProjection(snapshot: SearchSnapshot) {
  const before = legacyProjection(snapshot);
  const after = candidateProjection(snapshot);

  return { before, after, equal:
    JSON.stringify(before) === JSON.stringify(after) };
}
~~~

Code minh họa **chỉ kiểm tra projection**, vì hai hàm gần giống nên dễ PASS. Nó **không** chứng minh cancellation, HTTP ordering, version conflict hoặc DI lifetime. Để kiểm chứng đầy đủ, replay các events và so side effects cùng state transitions.

### 14.2. Replay event trace thay vì chỉ so state cuối

~~~typescript
type SearchTraceEvent =
  | { kind: 'scopeChanged'; tenantId: string; epoch: number }
  | { kind: 'queryReady'; query: string; requestId: number }
  | { kind: 'requestStarted'; requestId: number }
  | {
      kind: 'requestSucceeded';
      requestId: number;
      tasks: readonly Task[];
    }
  | { kind: 'requestFailed'; requestId: number; code: string }
  | { kind: 'ownerDestroyed' };

const trace: readonly SearchTraceEvent[] = [
  { kind: 'scopeChanged', tenantId: 'tenant-A', epoch: 10 },
  { kind: 'queryReady', query: 'ang', requestId: 1 },
  { kind: 'requestStarted', requestId: 1 },
  { kind: 'queryReady', query: 'angular', requestId: 2 },
  { kind: 'requestStarted', requestId: 2 },
  {
    kind: 'requestSucceeded',
    requestId: 2,
    tasks: [{ id: '42', title: 'Angular Task', version: 7 }],
  },
  {
    kind: 'requestSucceeded',
    requestId: 1,
    tasks: [{ id: 'old', title: 'Cũ', version: 1 }],
  },
  { kind: 'ownerDestroyed' },
];
~~~

Expected: request 1 không thể ghi đè request 2; ownerDestroyed chặn callback mới. Có thể chạy một state reducer legacy và một reducer candidate trên trace này, hoặc đưa fake responses vào các adapters tương ứng **trong tests riêng**. Không cần gửi hai HTTP requests thật.

### 14.3. Comparator có giới hạn công khai

`JSON.stringify` không phải phép tương đương tổng quát cho Date/Map/undefined/NaN, key order hoặc object prototypes. Với state phức tạp, dùng deep equality có normalization được chứng minh, và **giữ các field có ý nghĩa domain**: thứ tự item nếu UI cần, status code, version, quyền thao tác và error category. Không sort danh sách hoặc xóa error code khỏi comparable chỉ để làm diff xanh.

### 14.4. Shadow telemetry phải bảo vệ dữ liệu

- Đếm mismatches theo trạng thái/feature/phiên ẩn danh.
- Dùng correlation ID không mang raw keyword, email hoặc token.
- Không log đầy đủ payload người dùng khi đối chiếu.
- Đặt sample rate, retention và kill switch.
- Nếu mismatch liên quan auth/session, xử lý như release blocker, không chờ đủ ngưỡng phần trăm.

## 15. Branch by abstraction: một SearchPort, một active writer

Thay vì để component biết đang dùng NgRx hay SignalStore, dùng `SearchPort` được khai báo ở mục 6 và một InjectionToken chọn adapter theo flag.

### 15.1. DI factory chọn đúng một nhánh

~~~typescript
// search-port.provider.ts
import {
  InjectionToken,
  inject,
  Provider,
} from '@angular/core';
import { SearchPort } from './search-contract';

export const SEARCH_PORT =
  new InjectionToken<SearchPort>('SEARCH_PORT');

// Các class adapters và flags là code của ứng dụng.
export function provideSelectedSearchPort(): Provider[] {
  return [
    LegacySearchPort,
    SignalSearchPort,
    SearchSignalStore,
    {
      provide: SEARCH_PORT,
      useFactory: (): SearchPort => {
        const flags = inject(SearchMigrationFlags);

        // Chỉ inject một nhánh lúc tạo owner.
        return flags.useSignals
          ? inject(SignalSearchPort)
          : inject(LegacySearchPort);
      },
    },
  ];
}
~~~

Liệt kê provider token không nhất thiết khởi tạo instance nếu chưa ai inject, do Angular DI giải quyết lười. Cần test các effects được provide ở root **không tự chạy thêm work** ngoài port, nhất là khi legacy Effect vẫn lắng nghe global actions.

### 15.2. Adapter cũ giữ lệnh dispatch và selector

~~~typescript
import { Injectable, inject } from '@angular/core';
import { Store } from '@ngrx/store';

@Injectable()
export class LegacySearchPort implements SearchPort {
  private readonly store = inject(Store);
  private readonly read = this.store.selectSignal(
    selectSearchView
  );

  readonly state = (): SearchViewState => this.read();

  setKeyword(raw: string): void {
    this.store.dispatch(SearchActions.keywordChanged({ raw }));
  }

  switchScope(tenantId: string, sessionEpoch: number): void {
    this.store.dispatch(SearchActions.scopeChanged({
      scope: { tenantId, sessionEpoch },
    }));
  }

  destroy(): void {
    this.store.dispatch(SearchActions.ownerClosed());
  }
}
~~~

`selectSearchView` là selector do feature cũ định nghĩa, không phải API sẵn có. Nếu nhiều màn hình chia sẻ same NgRx feature state, action `ownerClosed` toàn cục có thể reset cả consumer khác. Phải dùng feature-instance key/owner identity hoặc scope khác; đây là lý do không thể “copy port adapter” bất chấp thiết kế ownership thật.

### 15.3. Adapter mới gọi SignalStore nhưng giữ hợp đồng

~~~typescript
import {
  Injectable,
  inject,
} from '@angular/core';
import {
  BehaviorSubject,
  Subject,
} from 'rxjs';

@Injectable()
export class SignalSearchPort implements SearchPort {
  private readonly store = inject(SearchSignalStore);
  private readonly session = inject(SearchSessionSource);

  private readonly scopes$ = new BehaviorSubject<SearchScope>(
    this.session.initialScope
  );
  private readonly keywords$ = new Subject<string>();

  readonly state = (): SearchViewState => this.store.view();

  constructor() {
    this.store.connect(
      this.scopes$.asObservable(),
      this.keywords$.asObservable()
    );
  }

  setKeyword(raw: string): void {
    this.keywords$.next(raw);
  }

  switchScope(
    tenantId: string,
    sessionEpoch: number
  ): void {
    this.scopes$.next({ tenantId, sessionEpoch });
  }

  destroy(): void {
    this.store.disconnect();
    this.keywords$.complete();
    this.scopes$.complete();
  }
}
~~~

Ở code mẫu, caller của port phải bảo đảm **destroy khi owner thực sự kết thúc**, hoặc adapter implement lifecycle với `DestroyRef`. Khi chuyển route param mà component vẫn sống, không dựa vào onDestroy mà gọi `switchScope`. Đoạn trên chưa chặn gọi `setKeyword` sau `destroy`; adapter production cần guard idempotent nếu các callbacks có thể về muộn.

### 15.4. Component chỉ dùng port, không import cả hai stores

~~~typescript
@Component({
  standalone: true,
  selector: 'app-search-shell',
  providers: [...provideSelectedSearchPort()],
  template: `
    <input
      aria-label="Tìm nhiệm vụ"
      (input)="port.setKeyword($any($event.target).value)"
    />

    @if (port.state().status === 'loading') {
      <p>Đang tải...</p>
    }

    @for (task of port.state().items; track task.id) {
      <p>{{ task.title }}</p>
    }
  `,
})
export class SearchShellComponent {
  readonly port = inject(SEARCH_PORT);
}
~~~

UI production cần đầy đủ error/empty handling để bảo toàn B0; code chỉ minh họa wiring chung. Lợi ích: có thể đổi **implementation được inject** mà component không phải viết hai bộ UI logic.

### 15.5. Flag nên cố định trong vòng đời owner

`useFactory` chọn adapter khi injector tạo token lần đầu. Đổi flag giữa lúc component đang sống **không tự biến port cũ thành port mới**. Nếu bắt buộc runtime-switch:
1. Drain/abort pending work theo contract.
2. Snapshot state được phép giữ, không copy stale/private caches.
3. Destroy owner/executor cũ.
4. Tạo owner mới với flag mới.
5. Chứng minh tại mọi thời điểm **một writer** được commit.
6. Test thao tác chuyển nhánh khi network đang pending.

Đơn giản hơn, nhiều dự án **chỉ chọn branch khi navigation hoặc session mới bắt đầu**; các phiên đang chạy giữ nguyên branch cho đến khi kết thúc.

## 16. Vì sao không dual-write server hay state trong migration client?

~~~typescript
// ANTI-PATTERN: hai writers cùng gửi lệnh.
saveClicks$.subscribe((command) => {
  legacyStore.dispatch(saveTask({ command }));
  signalStore.saveTask(command);
});
~~~

Có thể dẫn tới duplicate PATCH/POST, hai thứ tự commit khác nhau, 409/412 conflict, audit logs duplicate, hoặc callback của phiên trước lọt sang phiên sau. Một kết quả parity “cả hai trả OK” không chứng minh transaction đúng; backend có thể đã bị ghi **hai lần**.

~~~typescript
// Đúng về hợp đồng: một command writer.
saveClicks$.subscribe((command) => {
  activeCommandPort.saveTask(command);
});

// Shadow dùng confirmed snapshots, không có quyền mutation.
confirmedSnapshots$.subscribe((snapshot) => {
  compareReadOnlyProjections(snapshot);
});
~~~

`activeCommandPort` và `compareReadOnlyProjections` là abstractions minh họa, không phải APIs có sẵn. Với migration **database** thực sự có thể cần dual writes được điều phối qua outbox/idempotency/reconciliation; đó là **dự án dữ liệu riêng** có transaction protocol, không áp dụng ngầm cho migration NgRx → SignalStore ở client.

### 16.1. Một cache mới có thể là writer ngầm

Nếu legacy NgRx và new SignalStore mỗi bên có cache writable và mỗi bên tự tạo GET, thì dù UI chỉ render một bên, chúng vẫn có thể:
- Nhân tải API;
- Lưu dữ liệu khác scope;
- Replay stale results;
- Ghi analytics khác nhau;
- Tạo hai policies error/cache khó so.

Để shadow an toàn, **new projection phải được cấp input đã được xác thực, không tự gọi gateway** khi không được phép.

## 17. Feature flag, canary và điều kiện bật từng bước

Một migration không cần “sáng thứ Hai đổi toàn bộ người dùng”. Hãy định nghĩa các **gates có thể xác minh** trước khi tăng phạm vi:

~~~text
G0: B0 baseline và các trạng thái biên được ghi nhận.
G1: Helper/adapter mới có unit tests, chưa chạy production.
G2: Pure replay/shadow projection trên synthetic traces.
G3: Internal canary, một writer mới ở một scope nhỏ.
G4: Canary có telemetry lỗi, latency, request rate.
G5: Rollout tăng dần khi parity/invariants và SLO đạt.
G6: 100% owners mới dùng SignalStore, quan sát ổn định.
G7: Dọn legacy branch khi rollback window đóng.
~~~

### 17.1. Mỗi gate cần tiêu chí pass/fail khác nhau

| Gate | Bằng chứng | Điều kiện pass |
|---|---|---|
| G0 | Characterization tests và contract B0 | Timings/cancel/errors/fallback được định nghĩa |
| G1 | Unit + component TestBed | Không regression chưa được chấp nhận |
| G2 | Replay traces | Không mismatch ở các invariants bắt buộc |
| G3 | Scope/HTTP tests | Không double writes/không session data leak |
| G4 | Canary metrics | 429/5xx, latency, request rate trong budget |
| G5 | Business outcome | Cùng results/interaction với sample đa dạng |
| G6 | Rollback drill | Có thể trả về legacy mà không để double writer |
| G7 | Dependency search | Không còn consumers phụ thuộc legacy path |

**Không dùng một ngưỡng “mismatch dưới 1%” cho mọi lỗi.** Rò dữ liệu private, mất lệnh Save hoặc duplicate payment là release blocker ngay cả khi rất hiếm. Ngưỡng cho timing/UX cần dựa trên SLO thực tế, không tự bịa.

### 17.2. Đơn vị rollout nên ổn định theo owner

Một flag random lại mỗi render có thể làm user đang nhập form **đổi store giữa chừng**, mất draft và nhân request. Với migration cơ chế, nên cố định variant theo **session, tenant hoặc feature owner** tùy dữ liệu. Mỗi owner mới được tạo lấy một variant và giữ đến khi scope kết thúc; rollout tiếp diễn bằng **owners mới**, không buộc mọi component đang active hot-swap.

### 17.3. So business metrics tách khỏi technical migration metrics

Nếu cùng lúc bật một UX change mới (ví dụ autocomplete nhanh hơn) cho canary, traffic và tỷ lệ thao tác có thể khác. Chênh lệch này là ảnh hưởng **nghiệp vụ mới**, không chứng minh SignalStore nhanh/chậm hơn NgRx. Giữ hai feature flags có thời điểm và cohort rõ ràng, hoặc chạy thử nghiệm riêng.

## 18. Rollback là phép thử kiến trúc, không phải nút “quay về code cũ”

Một rollback tốt phải khả thi khi một request cũ còn pending hoặc state mới đã tồn tại.

### 18.1. Trường hợp chỉ có GET

~~~text
Owner N: đang dùng SignalStore và có GET A pending.
Flag trung tâm được tắt cho NEW owners.

Đúng:
  Owner N đang hoạt động vẫn có lifecycle rõ.
  Khi kết thúc/điều hướng:
    cancel/unsubscribe GET A;
    destroy owner N;
    owner mới dùng legacy NgRx adapter;
    không hai active writers.

Không nên:
  Ngay lập tức dispatch lại toàn bộ keyword events vào
  legacy trong khi owner N vẫn có thể commit response.
~~~

### 18.2. Trường hợp có PATCH/POST pending

~~~text
t0: Người dùng Save revision 7 -> PATCH request 123.
t1: Network timeout, kết quả backend chưa xác định.
t2: Operator phát hành rollback flag.

Cần xác minh:
  Request 123 đã commit hay chưa?
  Có idempotency key / operation status không?
  Có thể làm read-after-write/reconcile version không?
  Draft nào của user chưa confirmed?
  Legacy client có hiểu version/schema mới không?
~~~

Không thể an toàn “rollback bằng cách gửi lại” nếu backend có thể đã commit. **Client unsubscribe không phải rollback server**. Nếu kỹ thuật di trú kéo theo thay đổi API contract không tương thích, nên tách rollout schema/backward compatibility **trước** migration client.

### 18.3. Checklist cho một rollback drill

- Đã lưu được scope/session owner và biến thể flag?
- Có thể dừng nhánh mới phát thêm commands?
- GET pendings có bị cancel khi owner destroy?
- Mutation pendings có operation status/reconcile không?
- Có double event processing trong thời gian hai branches cùng tồn tại?
- Legacy branch có đọc được schema/backend hiện tại?
- Unsaved drafts có được bảo vệ hoặc user được báo rõ?
- Session A data có bị đưa vào B sau rollback không?
- Metrics/alerts xác nhận new worker đã ngừng chưa?
- Có tiêu chí rõ khi nào rollback không còn an toàn và cần fix-forward?

## 19. Không vô tình đổi chính sách RxJS khi chuyển sang Signals

Signals không thay thế mọi RxJS semantics. **Signals** diễn tả một giá trị hiện hành và computed dependencies; **RxJS** vẫn cần thiết cho streams, thời gian và asynchronous concurrency. Migration làm thay cả ba thứ thường gây regression.

### 19.1. Bảng “đổi cơ chế” và “đổi nghiệp vụ” ở operator layer

| Trước | Sau | Có giữ hành vi không? |
|---|---|---|
| `switchMap(GET)` | `rxMethod(...switchMap(GET))` | Có thể giữ, nếu cùng source/timing/cleanup |
| `debounceTime(300)` | `debounceTime(300)` | Thường giữ, nếu input normalization giống |
| `switchMap(GET)` | `mergeMap(GET)` | **Không**; stale result có thể commit |
| `concatMap(PATCH)` | `switchMap(PATCH)` | **Không**; lệnh cũ có thể bị unsubscribe |
| `concatMap(PATCH)` | `mergeMap(PATCH, 2)` | **Không**; mất thứ tự |
| `shareReplay(1)` root | `toSignal` component | Có thể đổi cache/subscription lifetime |
| `Subject` event bus | `WritableSignal` snapshot | Không đồng nghĩa mất/giữ từng event |
| `startWith(initial)` | Signal init value | Cần test lại giá trị ban đầu và emission timing |
| `retry({count:2})` | retry vô hạn | **Không**; có thể tăng tải và chặn queue |
| `catchError` inside inner | catchError outer | **Không**; có thể ngừng nhận outer events |

Nếu có lý do chính đáng để chuyển `mergeMap` sang `switchMap` nhằm sửa stale GET, hãy ghi thành **business/correctness change riêng** và thêm test cho hai semantics. Không để migration PR “vô tình sửa” bug mà không ghi nhận hợp đồng.

### 19.2. Bẫy đọc Signal và Observable

~~~typescript
// Observable selector cũ:
store.select(selectVisibleTasks).subscribe((tasks) => {
  render(tasks);
});

// Signal selector mới:
const tasks = store.selectSignal(selectVisibleTasks);
const current = tasks();
~~~

Một Signal chỉ cung cấp **giá trị đang được tính/giữ** khi đọc; nó không tự biểu diễn mọi event mà Observable đã phát, đặc biệt các event đồng bộ liên tiếp có thể được batching/coalesced ở rendering. Nếu business workflow dựa vào “mỗi click là một command”, **không biến mọi click thành `signal.set(true)` rồi đợi effect bắt đủ số clicks**. Dùng event/command stream hoặc method xử lý intent.

### 19.3. Bẫy so deep equality

`computed` thường có cache và equality của Signals liên quan so sánh giá trị. Khi di trú từ selectors Observable, có thể thay:
- Khi nào recompute;
- Khi nào render OnPush được mark dirty;
- Object reference nào thay;
- Có phát lại cùng value không.

Nếu UI contract yêu cầu chỉ **derived value**, compare giá trị tại checkpoints. Nếu consumer cần **mọi event** (audit/notification), giữ event stream với contract event delivery. Không dùng equality test của state để thay test event count.

## 20. NgRx action/reducer/effects: di trú theo trách nhiệm, không theo file

Một plan dễ sai là “xóa thư mục effects, tạo SignalStore rồi sửa tất cả component”. Thay vào đó, khoanh từng **responsibility**:

~~~text
Legacy NgRx feature:
  Actions:         user intents, async results
  Reducer:         canonical client state writer
  Selectors:       derived views
  Effects:         HTTP/cancellation/ordering
  Entity adapter:  IDs/entities, immutable updates
  Providers:       owner/lifecycle

Target SignalStore:
  Methods/rxMethod: commands và async policies
  patchState:      một state writer
  withComputed:    derived views
  withHooks:       provider lifetime
  Gateway:         giữ API contract
~~~

### 20.1. Phép chuyển tương ứng theo trách nhiệm

| Legacy | Target | Test cần giữ |
|---|---|---|
| `dispatch(searchChanged)` | `port.setKeyword`/`rxMethod` input | Mỗi intent được nhận đúng một lần |
| `Effect switchMap` | `rxMethod switchMap` | Cancel GET cũ đúng mốc |
| `Reducer on(success)` | `patchState` | Không commit stale scope/request |
| `Selector` | `computed` hoặc public Signal | Derived value/ordering/fallback |
| `EntityAdapter.updateOne` | Immutable map/update entity | Không ghi mất entities khác |
| Feature `providers` | SignalStore provider | Đúng instance count/lifetime |
| Logout action | reset/invalidate method + auth coordinator | Không replay data private |
| Router navigation effect | route param stream + command | Đúng scope, không rely destroy |
| Optimistic actions | Overlay/pending operation IDs | Rollback và version semantics giữ nguyên |

### 20.2. Không đổi source-of-truth ngay giữa một command

Nếu reducer cũ đang giữ canonical state và SignalStore mới giữ một bản sao để đọc, chỉ có **một writer** phải quyết định kết quả command. Chuyển quyền ghi nên theo **feature/owner boundary** sau khi không còn pending transactions, không theo một điểm bất kỳ giữa `saveStarted` và `saveSucceeded`.

### 20.3. Một thành công ở TypeScript không chứng minh semantic parity

Các APIs có thể type-check nhưng:
- HTTP B bắt đầu trước A complete;
- Selector computed đọc stale object;
- Provider bị nâng root làm state dính qua route;
- Error được coi là empty;
- Autosave gửi lệnh khi form chưa valid;
- Logout quên dọn cache;
- POST bị unsubscribe và UI báo “không lưu” dù server đã commit.

Mỗi khác biệt cần một acceptance/characterization test gắn với domain contract.

## 21. Reactive Forms và selection: hai vùng dễ bị đổi nghiệp vụ khi migrate

### 21.1. Form draft không tự trở thành server state

Một form người dùng đang sửa có **quyền sở hữu draft**, còn API response là canonical server state. Khi chuyển từ NgRx selector sang Signals, đừng tự biến mỗi lần form `valueChanges` thành `patchState({task})` rồi đánh dấu “saved” nếu trước đây yêu cầu người dùng bấm Save.

~~~text
B0:
  Server confirmed Task B v7.
  User nhập title mới trong FormControl.
  UI hiển thị draft, nút Save enabled.
  Click Save -> PATCH with expectedVersion=7.
  Server confirms v8 -> cập nhật canonical state.

Migration-only:
  FormControl vẫn là draft.
  Request/ack/error/dirty semantics giữ nguyên.
  Chỉ đổi nơi lưu confirmed cache.

Business change riêng:
  Autosave theo debounce và conflict policy,
  cần spec và tests mới.
~~~

### 21.2. Selection giữ theo ID, không theo object reference

~~~typescript
const items = signal<readonly Task[]>([]);
const selectedId = linkedSignal<
  readonly Task[],
  string | null
>({
  source: items,
  computation: (current, previous) => {
    const previousId = previous?.value ?? null;

    return previousId !== null
      && current.some((item) => item.id === previousId)
      ? previousId
      : current[0]?.id ?? null;
  },
});

const selectedItem = computed(() =>
  items().find((item) => item.id === selectedId()) ?? null
);
~~~

Nếu B còn tồn tại sau refresh, vẫn giữ B; nếu B bị xóa, fallback item đầu theo policy ở đây; nếu object B được thay mới cùng ID, `selectedItem` đọc object hiện hành. **Nhưng phải đối chiếu legacy fallback trước**: nếu trước đây xóa B khiến selection null, đổi thành chọn A là **business change**, không phải tất yếu của `linkedSignal`.

### 21.3. Unit tests cho lựa chọn khi đổi object

~~~typescript
selectedId.set('B');
items.set([
  { id: 'A', title: 'A' , version: 1 },
  { id: 'B', title: 'B mới', version: 8 },
]);

expect(selectedId()).toBe('B');
expect(selectedItem()?.title).toBe('B mới');

items.set([
  { id: 'A', title: 'A', version: 1 },
]);

// Theo fallback được công bố trong ví dụ.
expect(selectedId()).toBe('A');
~~~

Không dùng hai writable signals `selectedId` và `selectedTaskObject` được đồng bộ bởi effects nếu `selectedTaskObject` có thể là computed từ current list. Điều đó tạo hai state writers và làm migration khó đối chiếu hơn.

## 22. Chú ý nhất quán dữ liệu, mutation và optimistic state

Một trong những thay đổi dễ bị ẩn dưới nhãn “migration” là đổi khi nào UI xem dữ liệu đã confirmed:

~~~text
Confirmed state:
  task 42 version 7, done=false.

User toggles done=true.

Legacy:
  pendingSave=true,
  confirmed vẫn version 7,
  success trả version 8 -> commit.

New migration sai:
  patchState(done=true) ngay,
  UI báo saved,
  HTTP lỗi hoặc trả 409 -> không rollback.
~~~

Nếu ứng dụng muốn optimistic update, phải thiết kế **cách biểu diễn pending overlay**, operation ID và rollback/reconcile, thay vì lẫn với confirmed cache.

### 22.1. Model hai lớp dữ liệu rõ ràng

~~~typescript
interface ConfirmedTask {
  readonly id: string;
  readonly version: number;
  readonly done: boolean;
}

interface PendingTaskChange {
  readonly operationId: string;
  readonly taskId: string;
  readonly expectedVersion: number;
  readonly desiredDone: boolean;
}

interface TaskWriteState {
  readonly confirmed: Record<string, ConfirmedTask>;
  readonly pending: Record<string, PendingTaskChange>;
}

function visibleDone(
  state: TaskWriteState,
  id: string,
): boolean | null {
  const task = state.confirmed[id];
  if (!task) return null;

  const overlay = state.pending[id];
  return overlay?.desiredDone ?? task.done;
}
~~~

Nếu legacy **không optimistic**, migration-only đừng thêm overlay. Nếu legacy đã optimistic, giữ cách render/rollback/confirm theo contract trước; chỉ sau đó mới tối ưu representation. Đừng thay đổi domain policy chỉ để API mới `patchState` dễ dùng.

### 22.2. Unsubscribe không hủy server mutation

`switchMap`/`takeUntilDestroyed` có thể unsubscribe một client PATCH request. Nhưng server có thể đã nhận và commit. Với writes, cần backend CAS/version/If-Match, idempotency key nếu retry, operation status khi kết quả chưa chắc, và reconciliation sau timeout. Một migration chỉ đổi client library không thể làm những đảm bảo đó biến mất.

### 22.3. Action order và version phải giữ

Nếu A1 sửa title rồi A2 sửa done của **cùng task**, baseline dùng `concatMap`, target không được đổi sang `mergeMap(...,2)` trừ khi business chấp nhận concurrent writes và backend xử lý được. Ngay cả khi serialize, A2 cần dùng **confirmed version từ A1** nếu A1 tăng version; một tab khác vẫn có thể tranh chấp, nên server phải compare-and-swap.

## 23. Provider scope và session isolation: di trú có thể “đổi chủ” dữ liệu

Một thay đổi dễ bị bỏ qua là **cùng token store nhưng được provide ở injector khác**. Legacy NgRx thường có state ở root/feature, còn SignalStore có thể được provide ở component, parent, route hoặc root. Điều này ảnh hưởng trực tiếp đến sharing, cache, subscription lifetime và logout.

~~~text
Legacy feature Store
  └── Workspace
       ├── SearchPanel A
       └── SearchPanel B
       (shared filter nếu cùng feature state)

Target 1: store provide trong từng Panel
  Panel A => SignalStore A
  Panel B => SignalStore B
  (independent filters)

Target 2: store provide tại Workspace parent
  Workspace SignalStore
    ├── Panel A
    └── Panel B
  (shared filter, cleanup theo parent)

Target 3: root-provided SignalStore
  Một instance có thể sống qua route/logout
  (cần explicit reset cho dữ liệu private).
~~~

Không có đáp án mặc định “SignalStore phải local”; đúng phạm vi là **phạm vi owner mà domain yêu cầu**, và nó phải được test bằng hai hoặc nhiều consumers.

### 23.1. Test instance identity thực sự của component provider

~~~typescript
const a = TestBed.createComponent(TaskSearchComponent);
const b = TestBed.createComponent(TaskSearchComponent);

const storeA = a.componentInstance.store;
const storeB = b.componentInstance.store;

expect(storeA).not.toBe(storeB);

expect(
  a.debugElement.injector.get(SearchSignalStore)
).toBe(storeA);

expect(
  b.debugElement.injector.get(SearchSignalStore)
).toBe(storeB);
~~~

Khi store chỉ provide tại component, `TestBed.inject(SearchSignalStore)` lấy từ injector test root **không phải** cách lấy local instance. Nếu nhu cầu cũ là hai children **dùng chung filter**, test phải ngược lại: `child1.store === child2.store === parent.store`.

### 23.2. Scope key cần tenant, user và phiên khi dữ liệu nhạy cảm

~~~typescript
interface AuthScope {
  readonly userId: string;
  readonly tenantId: string;
  readonly sessionEpoch: number;
}

function sameAuthScope(a: AuthScope, b: AuthScope) {
  return a.userId === b.userId
    && a.tenantId === b.tenantId
    && a.sessionEpoch === b.sessionEpoch;
}
~~~

Một response thuộc user A@epoch10 không được commit vào user B@epoch11, ngay cả khi cả hai có taskId=42. `sessionEpoch` giúp phân biệt lần login/logout **ở client**; nó không thay backend authorization. Với root store, `onDestroy` thường không chạy khi logout, phải explicit reset/cancel private stream.

### 23.3. Route reuse không đồng nghĩa provider destroy

Khi `/tasks/A` → `/tasks/B`, Angular Router có thể reuse component. Khi đó `withHooks.onInit` hoặc `ngrxOnStoreInit` không tự chạy lại. Ngay cả khi source là Signal route param, phải có command/stream theo param mới để đổi nguồn và hủy request A đúng ngữ nghĩa. Test phải bao gồm **cùng component instance, param đổi**; test chỉ có `fixture.destroy()` không bao phủ điều đó.

## 24. Tách API/schema migration khỏi UI state migration

Giả sử backend muốn đổi response cũ sang mới:

~~~json
{
  "legacy": {
    "id": "42",
    "title": "Task",
    "completed": false
  },
  "new": {
    "taskId": "42",
    "name": "Task",
    "status": "open",
    "version": 8
  }
}
~~~

Nếu cùng lúc đổi API fields và NgRx→SignalStore, item biến mất có thể do mapping DTO, selector projection, ngữ nghĩa cache, error handling hoặc quyền truy cập. Đặt một **compatibility adapter tại gateway** để cả hai client stores cùng nhận một canonical domain shape.

~~~typescript
interface CanonicalTask {
  readonly id: string;
  readonly title: string;
  readonly done: boolean;
  readonly version: number | null;
}

interface LegacyTaskDto {
  readonly id: string;
  readonly title: string;
  readonly completed: boolean;
}

interface NewTaskDto {
  readonly taskId: string;
  readonly name: string;
  readonly status: 'open' | 'done';
  readonly version: number;
}

function fromLegacyDto(dto: LegacyTaskDto): CanonicalTask {
  return {
    id: dto.id,
    title: dto.title,
    done: dto.completed,
    version: null,
  };
}

function fromNewDto(dto: NewTaskDto): CanonicalTask {
  return {
    id: dto.taskId,
    title: dto.name,
    done: dto.status === 'done',
    version: dto.version,
  };
}
~~~

`version:null` của legacy DTO **không được tự biến thành version 0** nếu backend không cung cấp version. Nếu mutations yêu cầu expectedVersion, cần backend protocol riêng, không suy từ mapper.

### 24.1. Hai đợt có điểm rollback rõ

~~~text
API stage:
  - Backend có compatibility schema/adapter.
  - Legacy NgRx vẫn hoạt động.
  - Contract tests cho cả hai DTO versions.

UI state stage:
  - NgRx -> SignalStore, gateway trả CanonicalTask.
  - Không đổi body/query/error policy.
  - Test old/new behavior và rollback branch.

API deprecation:
  - Chỉ khi mọi consumers đã chuyển và rollback window đóng.
~~~

`HttpClient.get<NewTaskDto>()` chỉ cung cấp kiểu TypeScript, **không runtime validate JSON**. Validate schema/tenant/unknown enum trước commit. Không cho code mới tự chuyển `status:'deleted'` thành `done:false` khi domain chưa định nghĩa.

## 25. Ma trận kiểm thử theo tầng để không mất điểm đối chiếu

| Tầng | Tập input | Assertion bảo vệ |
|---|---|---|
| Pure domain | Keyword, Task DTO | Normalize/minLength/mapping |
| NgRx reducer | Action sequence | State transition B0 |
| SignalStore | Command sequence | `view()` cùng B0 |
| RxJS marble | Cold/hot/virtual time | Debounce, switch, unsubscribe |
| HttpTestingController | GET/PATCH requests | Request count, params, cancellation |
| Angular component | Click, input, DOM | Loading/ready/error/empty/selection |
| Provider/DI | Hai fixtures, parent-child | Store identity, lifetime/teardown |
| Auth/session | Logout A → login B | Không replay private data |
| Backend contract | Version, permission, DTO | 409/412, auth, atomic writes |
| Shadow replay | Event traces | Domain outcomes tương đương |
| Canary telemetry | Traffic có đo | p95, error, request rate, parity |
| Product acceptance | Specification B1 | Chỉ nhận thay đổi nghiệp vụ có chủ đích |

### 25.1. Cái gì được phép đổi trong test harness?

Cách lấy instance có thể đổi từ `TestBed.inject(Store)` sang `fixture.debugElement.injector.get(SearchSignalStore)`. Một số tests implementation-specific reducer action có thể được thay bằng command tests ở state owner mới. **Nhưng expected outcomes theo B0 không được thay** chỉ vì library mới khác.

### 25.2. Test có thể “xanh giả” như thế nào?

- Test chỉ assert final result, không assert GET A bị cancel.
- Test chỉ assert `view()`, không test DOM render và disabled state.
- Test chỉ kiểm tra SignalStore được provide, không kiểm tra root cache còn data user trước.
- Test chỉ spy `SignalSearchPort.saveTask`, không thấy root legacy Effect vẫn gửi PATCH.
- Test so normalized projection nhưng đã bỏ field error hoặc order có nghĩa domain.
- Test chỉ dùng successful GET, không có 503, 409, timeout, response đảo thứ tự.

Cần vài **negative mutation checks**: cố ý thay `switchMap` bằng `mergeMap`, tăng/giảm debounce, bỏ scope guard hoặc bật hai writers — ít nhất một test phải FAIL cho từng regression quan trọng.

## 26. Bài thực hành: di trú search không được đổi B0

Một team có legacy NgRx search và muốn chuyển SignalStore. **Không có đề xuất UX mới nào được phê duyệt trong bước migration.** Baseline B0 được chốt theo mục 4. Các ca bên dưới có dữ kiện độc lập; không cộng dồn timeline và tài nguyên giữa các ca.

### 26.1. Phần A — Phân loại các thay đổi được đề xuất

| Mã | Đề xuất |
|---|---|
| P1 | Thay đọc NgRx selector bằng Signal projection cùng view |
| P2 | Trích Effect logic sang helper nhưng giữ 300 ms và switchMap |
| P3 | Giảm debounce từ 300 xuống 150 ms |
| P4 | Chuyển state owner sang SignalStore, giữ B0 |
| P5 | Đổi switchMap(GET) thành mergeMap(GET) |
| P6 | Đổi HTTP error thành ready-empty |
| P7 | Đổi selection fallback từ null thành chọn item đầu |
| P8 | Dùng gateway compatibility mapper để giữ canonical DTO |
| P9 | Từ Save thủ công thành autosave form |
| P10 | Thay backend DTO version và endpoint |

Hãy phân loại P1–P10 thành **migration mechanism, refactor/compatibility, business change hoặc API change**. Những mục nào phải tách riêng khỏi PR migration-only? Nếu một mục ảnh hưởng hai nhóm, nêu cả hai tác động.

### 26.2. Phần B — Timeline của GET và đổi tenant

Giả định **`debounceTime(300)`**, query được trim, min length 2, source HTTP dạng Observable tôn trọng unsubscribe, không retry. Scope ban đầu `tenant-A@epoch10`.

| Thời điểm | Sự kiện |
|---:|---|
| 0 ms | User nhập `an` |
| 300 ms | Debounce `an` kết thúc, GET A được tạo |
| 400 ms | User nhập raw `angular` |
| 700 ms | Debounce `angular` kết thúc |
| 800 ms | GET B thành công: `[{id:'42',title:'Task B',version:8}]` |
| 850 ms | Scope đổi thành `tenant-B@epoch11` |
| 900 ms | GET A *lẽ ra* trả nếu chưa bị hủy; user ở B nhập `an` |
| 1200 ms | Debounce `an` của tenant B kết thúc |
| 1300 ms | GET tenant B thành công: `[{id:'55',title:'Task Beta',version:1}]` |
| 1500 ms | User logout |

Trả lời:
1. GET A bắt đầu lúc nào? Nó bị unsubscribe lúc nào?
2. GET A @900 có được ghi vào view mới không?
3. GET B bắt đầu lúc nào, status và query ở t=800 là gì?
4. Khi đổi tenant @850, view phải ra sao? Có giữ private item A không?
5. Lúc nào GET `tenant-B/an` bắt đầu và final view @1300 là gì?
6. Logout @1500 có được chờ 300 ms không?
7. Nếu API trả Promise không cancel được, cần kiểm tra những identity nào trước commit?

### 26.3. Phần C — Pending mutation trong lúc bật flag

Task server version 7. User Save PATCH A1 với expectedVersion=7; client bị timeout nhưng chưa xác minh backend đã commit hay chưa. Team muốn tắt legacy, bật SignalStore và **gửi lại A1 ngay**.

Trả lời:
1. Vì sao timeout không chứng minh server chưa commit?
2. Có an toàn gửi lại A1 không?
3. Cần operation status, idempotency key, confirmed version hoặc reconcile thế nào?
4. Khi nào nên cut over để một writer duy nhất?
5. Autosave nên là một phần của migration-only hay business stage khác?

### 26.4. Phần D — Shadow mode sai

Một PR dispatch `saveTask` vào legacy Effect **và** gọi SignalStore `saveTask`, cả hai gửi PATCH. UI chỉ render SignalStore; tác giả nói “legacy là shadow”.

Trả lời: tại sao đây là dual-write, rủi ro gì, và cách thay bằng pure replay/read-only projection là gì? Backend idempotency có giải quyết hoàn toàn việc gấp đôi request/audit không?

### 26.5. Phần E — Provider ownership

Legacy shared filter cho hai children dưới Workspace parent. New SignalStore được provide **trên từng child**, vì “component-local tốt hơn”. Trả lời:
1. Shared filter còn không?
2. Viết identity assertions nào?
3. Nếu muốn dọn khi Workspace đóng, store nên provide ở đâu?
4. Nếu nâng root, có rủi ro logout/route nào?
5. Router reuse component nhưng route param đổi có làm `onInit` chạy lại không?

### 26.6. Phần F — Lập migration plan có gates

Lập một kế hoạch 5–7 bước gồm B0 characterization, extraction/compatibility, adapter mới, shadow pure, một writer cutover, canary/telemetry và rollback/decommission. Với từng bước ghi **evidence cụ thể** chứng minh pass/fail; không dùng câu “QA xong thì triển khai” mà không nói QA đo gì.

**Tiêu chí hoàn thành:** người học phải phân biệt hợp đồng domain, state owner, asynchronous semantics, DI lifetime, rollback và ý định thay nghiệp vụ. Một kế hoạch “đổi toàn bộ sang Signals rồi chạy E2E” chưa đạt.

## 27. Đáp án tự đối chiếu bài thực hành

### 27.1. Phần A — Phân loại 10 đề xuất

| Mã | Phân loại | Có đưa vào migration-only? | Lý do |
|---|---|---|---|
| P1 | Migration cơ chế đọc state | **Có**, nếu giữ projection/lifecycle | Có thể là `selectSignal` đọc cùng NgRx state, không đổi source of truth |
| P2 | Refactor kỹ thuật/extraction | **Có** nếu characterization tests chứng minh B0 | Cùng normalize/debounce/switchMap/errors |
| P3 | Đổi behavior timing/quota/UX | **Không** | 150 ms tạo requests sớm hơn và có thể nhiều hơn |
| P4 | Migration state owner | **Có**, là một stage riêng | Phải kiểm tra state writer, DI, cleanup và parity |
| P5 | Đổi concurrency semantics | **Không** | `mergeMap` không hủy GET cũ, có thể stale result |
| P6 | Đổi error semantics | **Không** | Không thể coi lỗi API là tìm thấy 0 items |
| P7 | Đổi selection business policy | **Không** | Người dùng có thể chọn sai item khi mục cũ mất |
| P8 | Compatibility/refactor gateway | **Có**, tốt nhất tách trước | Đưa cả old/new về canonical shape |
| P9 | Business workflow mới | **Không** | Autosave thay command acceptance/dirty/error/ack |
| P10 | Backend/API schema change | **Không trong cùng cutover**, trừ ngoại lệ có kiểm soát | Contract/version/consumer rollout riêng |

P1/P2/P8 **không mặc định an toàn** nếu người triển khai vô tình đổi provider, cache hoặc API mapping. Mỗi mục cần tests tương ứng. P4 là trọng tâm migration nhưng **không cần phải đi kèm** P3/P5/P6/P7/P9/P10 để tính là hoàn thành.

### 27.2. Phần B — Timeline chính xác

| Mốc | Source/request | Expected observable behavior |
|---:|---|---|
| 0 | Raw `an` | Chưa gọi HTTP |
| 300 | Query A qua debounce | GET `tenant-A/an` active; view loading query `an` |
| 400 | Raw `angular` | GET A còn active đến khi new query qua debounce |
| 700 | Query B qua debounce | Unsubscribe A; GET `tenant-A/angular` mở; view loading query `angular` |
| 800 | B success | `ready`, query `angular`, item 42 version 8 |
| 850 | Scope B@epoch11 | Immediate invalidation, view idle/items[]; không giữ private item 42 |
| 900 | Raw `an` ở tenant B; A “lẽ ra” trả | A đã canceled nên không emit vào subscriber; raw B bắt đầu debounce |
| 1200 | Query `an` của tenant B qua debounce | GET `tenant-B/an` active; loading |
| 1300 | GET tenant B success | `ready`, query `an`, item 55 version 1 |
| 1500 | Logout | Clear/invalidate state và active work ngay; không đợi debounce |

**Caveat thời gian:** t=850 scope change được owner thông báo trực tiếp (ngoài keyword debounce). t=900 raw input phải phát **vào stream đã nối cho scope B**; nếu component giữ keyword input cũ nhưng không phát lại theo scope, policy cần được xác định riêng.

Với Promise không hỗ trợ cancellation, bảo vệ callback bằng **request generation + tenantId + userId/sessionEpoch + owner still alive** trước mỗi commit. Kiểm tra `task.id` hoặc `tenantId` từ payload một mình không đủ; backend vẫn phải authorize request.

### 27.3. Phần C — Timeout của PATCH không phải rollback

Timeout xảy ra ở client; server có thể đã commit và mất response. Gửi lại A1 từ new branch có thể tạo mutation kép. Kế hoạch an toàn hơn:
1. Giữ operationId/idempotency key xuyên retries nếu backend hỗ trợ.
2. Query trạng thái operation hoặc đọc confirmed task/version từ backend.
3. Nếu server đã nâng version từ 7 lên 8, cập nhật canonical state và đánh dấu confirmed.
4. Nếu chưa commit, retry theo policy có idempotency, không tự tạo ID hoàn toàn mới cho cùng intent.
5. Chỉ chuyển writer khi command đang pending đã drain/reconcile hoặc có protocol handoff.
6. Thực hiện autosave trong một **business change stage riêng** với test validation/debounce/conflict/UX.

Không có backend operation-status/idempotency contract thì không được hứa “resume exactly once” chỉ bằng RxJS client operator.

### 27.4. Phần D — “Legacy chỉ chạy nền” vẫn là dual-write

Khi legacy Effect và SignalStore cùng gửi PATCH, **cả hai đều có side effect thật** bất kể UI render nhánh nào. Có thể tạo double charge/duplicate audit, conflict 409/412, callback cũ cập nhật sai scope, tăng tải hoặc ghi hai phiên bản ngược thứ tự.

Shadow an toàn:

~~~text
User command
   |
   v
ACTIVE command port (chỉ MỘT)
   |
   v
Backend -> confirmed response
   |
   +--> active state owner -> UI
   |
   +--> immutable/canonical snapshot -> pure shadow projection
                                             |
                                             v
                                       parity metrics
                                    (không PATCH/POST/DELETE)
~~~

Backend idempotency là **một lớp bảo vệ** nhưng không thay yêu cầu chọn một writer và không bảo đảm mọi side effects (metrics, cache invalidation, audit routing) hoàn toàn giống nhau nếu gọi hai lần.

Nếu đưa mutable object tham chiếu chung vào shadow projector, một nhánh có thể mutate object và làm phép so sai. Dùng immutable data/copy ở boundary và test để tránh mutation của inputs; không cần deep-copy mọi thứ khi đã có cơ chế bất biến đáng tin.

### 27.5. Phần E — Provider phù hợp với state cần chia sẻ

Nếu mỗi child tự provide SignalStore, **hai child sẽ không chia sẻ cùng instance** như parent NgRx filter trước đó. Test phải fail nếu:
- `childA.store !== childB.store` nhưng baseline yêu cầu shared.
- Hủy child A làm mất filter mà child B vẫn cần.
- Route reuse khiến scope A vẫn sống trong B.

Khi filter thuộc Workspace, đặt provider trên **Workspace parent** và cho children inject từ parent; parent destroy mới dọn store. Nếu đưa root, filter có thể tiếp tục tồn tại qua workspace/logout và cache private bị giữ nếu không explicit reset. Route param đổi không mặc định gọi `onInit` lại; phải cập nhật context bằng command/input stream.

### 27.6. Phần F — Plan mẫu bảy bước có phép kiểm chứng

| Stage | Thực hiện | Gate PASS | Điểm rollback |
|---|---|---|---|
| 1 | Ghi baseline B0, fixtures, golden traces | Các case normalize/timing/error/cancel/scope được duyệt | Legacy còn nguyên |
| 2 | Extract domain helpers và gateway compatibility | Legacy tests vẫn xanh; HTTP shape không đổi | Revert extraction độc lập |
| 3 | Viết SignalStore adapter sau cùng SearchPort | State/DI/HTTP tests chứng minh B0 | Flag vẫn để legacy |
| 4 | Pure shadow replay/projection | Không mismatch ở contract-critical cases | Tắt instrumentation |
| 5 | Cutover một owner ở canary | Một request trên một command; không dual writer; cleanup đúng | Recreate owner legacy ở session/navigation mới |
| 6 | Đo request rate/latency/errors và tăng dần rollout | SLO/parity đạt và không auth leak/duplicate writes | Kill switch cho owners mới; drain owners cũ |
| 7 | Ngừng legacy sau cửa sổ ổn định | Consumer inventory không còn phụ thuộc, rollback window đóng | Sau đây cần fix-forward hoặc migration rollback plan riêng |

Điều quan trọng nhất là **stage 2 và 3 không sửa baseline**, còn UX change như P3/P7/P9 được đặt **sau stage 6/7 hoặc trong feature flag khác có acceptance riêng**.

## 28. Những lỗi thường gặp khi di trú state architecture

| Triệu chứng | Nguyên nhân khả dĩ | Cách sửa và kiểm thử |
|---|---|---|
| “Migrate to Signals” làm request tăng gấp đôi | NgRx Effect cũ và rxMethod mới cùng hoạt động | Một active port; assert request count |
| Tìm kiếm trả dữ liệu cũ | Đổi `switchMap` sang `mergeMap` | Test HTTP cancel + stale response |
| UI mượt hơn nhưng quota API bị vượt | Đổi debounce mà không công bố | Giữ B0 trong migration, đo quota trước business stage |
| Save được báo thành công quá sớm | Thay confirmed bằng optimistic state | Tách pending/confirmed, ACK/rollback tests |
| Error trông như “không có kết quả” | Catch 503 thành `[]` | Test error khác ready-empty |
| Child A và B mất shared filter | Provider bị chuyển xuống từng child | DI identity tests tại parent |
| Route B nhận dữ liệu A | Reuse owner, không đổi scope/cancel | Route param + request identity tests |
| Logout vẫn còn cache A | Root store còn sống | Explicit reset/invalidate by session |
| Form dirty mất khi refresh | Đồng nhất draft với canonical response | Reactive Forms draft owner tách biệt |
| Selection B biến thành A sau refresh | Dùng `computed(firstItem)` thay chính sách giữ ID | Test giữ B khi cùng ID còn |
| Một action Save tạo hai PATCH | Dual-write nhằm shadow | Pure read-only shadow projection |
| State compare xanh dù UX sai | Comparator bỏ field order/error | Công bố comparator/contract coverage |
| Test phải sửa expected khắp nơi | B0 chưa được chốt trước migration | Quay lại characterization/acceptance baseline |
| Rollback gây thêm lệnh ghi | Replay pending mutation mà không reconcile | Idempotency/operation status |
| Legacy không đọc được API mới | Đổi schema và state owner cùng lúc | Compatibility gateway/protocol stages |
| TestBench root và component store khác nhau | `TestBed.inject` lấy sai injector | Lấy từ fixture element injector |
| NgRx entity version giảm sau refresh | Không guard version/request | Reducer/SignalStore commit guards |
| Cache lâu hơn trước | `shareReplay`/root provider đổi lifetime | Test subscription + auth reset |
| Test flaky với debounce | Dùng `setTimeout` thật | Virtual scheduler/fakeAsync/HTTP testing |
| Shadow làm backend chậm | Duplicate GET không kiểm soát | Pure replay; quota nếu phải duplicate |
| Cắt flag giữa form draft | Không có handoff/writer owner | Pin variant theo owner/session |
| Business change “đi kèm miễn phí” | Không có change taxonomy | PR/stage riêng, spec và test riêng |
| Deprecated code xóa quá sớm | Chưa đóng rollback window | Có inventory, telemetry, rollback drill |
| Mọi test unit xanh nhưng production lỗi | Không test provider/HTTP/session/backend | Bổ sung test pyramid và canary |
| Deep equality sai | So references hoặc normalize quá tay | Domain projection + invariant tests |
| Cache của user B có entity A vì trùng ID | Scope key thiếu tenant/sessionEpoch | Partition/clear by verified auth scope |

### 28.1. Cách điều tra một mismatch có hệ thống

1. Xác nhận mismatch xảy ra ở **input**, **operator timing**, **gateway request**, **commit**, **derived projection** hay **DOM**.
2. Xác định **old/new có cùng scope và cùng request ID** không.
3. Kiểm tra một writer hay hai writers có thể dispatch cùng action.
4. So raw HTTP request count/params, không chỉ final view.
5. Kiểm tra state từ đúng DI owner, không inject nhầm root.
6. So API canonical DTO thay vì raw payload khác phiên bản.
7. Kiểm tra error/empty/loading/selection để tránh comparison normalize quá tay.
8. Kiểm tra consumer destroy và root/logout/route reuse.
9. Chạy lại fixture/case ở virtual clock hoặc fake HTTP có kiểm soát.
10. Nếu đây là business change được duyệt, cập nhật **spec của change đó**, không sửa parity oracle để che drift.

## 29. Checklist review và bàn giao migration

- [ ] Đã phân biệt migration mechanism, refactor và business change chưa?
- [ ] Có một trang contract B0 được product/engineering cùng hiểu?
- [ ] Các old bugs đã được ghi nhận, không ngầm coi chúng là yêu cầu mới?
- [ ] Lỗi bảo mật/riêng tư có ngoại lệ xử lý riêng, không duy trì để đủ parity?
- [ ] Đã ghi debounce, distinct, error, loading, selection, save ACK và session behavior?
- [ ] Có xác định old/new cùng source of truth ở từng giai đoạn?
- [ ] Có kiểm tra mỗi command chỉ có một writer có side effect?
- [ ] Có tách domain helpers khỏi State/Effect code để dễ kiểm thử?
- [ ] Có giữ API gateway/back-end contract ở bước đổi state owner?
- [ ] Nếu API schema đổi, đã có compatibility adapter và rollback window?
- [ ] Có characterization tests chạy **trước** việc chuyển sang code mới?
- [ ] Có golden input events/expected outputs và data fixtures không nhạy cảm?
- [ ] Có test normalization/minLength trước khi đổi component?
- [ ] Có TestScheduler tests cho debounce và thời điểm GET được mở?
- [ ] Có test `switchMap` hủy request cũ đúng lúc?
- [ ] Có test HTTP response đảo thứ tự không ghi state cũ?
- [ ] Có test 503 thành error chứ không ready-empty?
- [ ] Có test NgRx reducer writer và SignalStore patchState parity?
- [ ] Có test Observable→Signal differences ở initial/loading/error states?
- [ ] Có test component DOM/loading/empty/error/selection?
- [ ] Có test Reactive Forms draft không bị reset do server refresh?
- [ ] Có test same-ID new object giữ selection đúng policy?
- [ ] Có test optimistic/pending/confirmed nếu legacy có policy đó?
- [ ] Có test cùng-entity PATCH ordering/version/409/412?
- [ ] Có phân biệt client unsubscribe với server rollback?
- [ ] Có test hai component instances độc lập/chia sẻ đúng DI scope?
- [ ] Có biết root store không tự destroy khi logout?
- [ ] Có test A logout B login không replay private cache?
- [ ] Có generation/request/sessionEpoch guard trước commit khi nguồn không cancel được?
- [ ] Có test route param đổi nhưng component vẫn sống?
- [ ] Có tránh shadow duplicate POST/PATCH/DELETE?
- [ ] Shadow có thuần đọc/tái phát synthetic traces, không mở API thừa?
- [ ] Comparator chỉ bỏ metadata không thuộc business contract?
- [ ] Parity telemetry có bảo vệ PII, sampling và kill switch?
- [ ] Feature flag pin theo owner/session để không đổi giữa chừng?
- [ ] Canary có tiêu chí pass và release blockers rõ?
- [ ] Có đo request rate, latency, errors, cancellation và duplicate writes?
- [ ] Có rollback drill khi GET/PATCH đang pending?
- [ ] Legacy branch còn đọc được API schema khi rollback?
- [ ] Có owner/team kiểm soát stage gates và sign-off?
- [ ] Có plan deprecate old adapters sau rollback window?
- [ ] UX/business change mới được đặt ở stage/PR riêng, có acceptance riêng?
- [ ] Các tests B0 vẫn fail nếu cố ý đổi timing/operator/fallback bất hợp lệ?

**Kết luận:** Di trú state architecture trong Angular thành công không được đo bằng số lượng `Observable` đã thay bằng `Signal` hay số file NgRx reducer đã xóa. Nó được đo bằng việc **hành vi B0 có thể đối chiếu và chứng minh**, source-of-truth và side effects chỉ có một owner, request cũ được quản lý đúng, dữ liệu riêng tư không vượt scope, và bản mới có thể rollback theo kế hoạch. Khi những bằng chứng đó đã vững, việc cải tiến UX hoặc thay luật nghiệp vụ có thể bắt đầu như **một thay đổi độc lập**, với spec/test/metric riêng.

## 30. Tài liệu tham khảo

- [Angular — Signals](https://angular.dev/guide/signals)
- [Angular — linkedSignal](https://angular.dev/guide/signals/linked-signal)
- [Angular — RxJS interop](https://angular.dev/ecosystem/rxjs-interop)
- [Angular — Reactive Forms](https://angular.dev/guide/forms/reactive-forms)
- [Angular — Dependency injection](https://angular.dev/guide/di)
- [Angular — Hierarchical dependency injection](https://angular.dev/guide/di/hierarchical-dependency-injection)
- [Angular — Component lifecycle](https://angular.dev/guide/components/lifecycle)
- [Angular — TestBed](https://angular.dev/api/core/testing/TestBed)
- [Angular — Testing HTTP requests](https://angular.dev/guide/http/testing)
- [Angular — takeUntilDestroyed](https://angular.dev/api/core/rxjs-interop/takeUntilDestroyed)
- [Angular — DestroyRef](https://angular.dev/api/core/DestroyRef)
- [Angular — Router testing](https://angular.dev/guide/routing/testing)
- [NgRx — Store](https://ngrx.io/guide/store)
- [NgRx — Reducers](https://ngrx.io/guide/store/reducers)
- [NgRx — Selectors](https://ngrx.io/guide/store/selectors)
- [NgRx — Effects](https://ngrx.io/guide/effects)
- [NgRx — Entity](https://ngrx.io/guide/entity)
- [NgRx — Store testing](https://ngrx.io/guide/store/testing)
- [NgRx — SignalStore](https://ngrx.io/guide/signals/signal-store)
- [NgRx — SignalStore RxJS integration](https://ngrx.io/guide/signals/rxjs-integration)
- [NgRx — ComponentStore](https://ngrx.io/guide/component-store)
- [RxJS — switchMap](https://rxjs.dev/api/operators/switchMap)
- [RxJS — concatMap](https://rxjs.dev/api/operators/concatMap)
- [RxJS — mergeMap](https://rxjs.dev/api/operators/mergeMap)
- [RxJS — exhaustMap](https://rxjs.dev/api/operators/exhaustMap)
- [RxJS — debounceTime](https://rxjs.dev/api/operators/debounceTime)
- [RxJS — distinctUntilChanged](https://rxjs.dev/api/operators/distinctUntilChanged)
- [RxJS — catchError](https://rxjs.dev/api/operators/catchError)
- [RxJS — TestScheduler](https://rxjs.dev/api/testing/TestScheduler)
- [RxJS — Marble testing](https://rxjs.dev/guide/testing/marble-testing)
- [MDN — HTTP 409 Conflict](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Status/409)
- [MDN — ETag](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/ETag)
- [MDN — If-Match](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/If-Match)
- [MDN — AbortController](https://developer.mozilla.org/en-US/docs/Web/API/AbortController)










