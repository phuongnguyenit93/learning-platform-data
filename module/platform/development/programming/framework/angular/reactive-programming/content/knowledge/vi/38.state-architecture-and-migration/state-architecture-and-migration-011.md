# Ghi lại quyết định cùng tiêu chí để tiếp tục đơn giản hóa kiến trúc

> **Chương:** Di trú và kiến trúc  
> **Module:** `ANGULAR_REACTIVE_PROGRAMMING` — Tổ chức trạng thái và luồng sự kiện trong Angular với Signals, RxJS và NgRx. Kết hợp dữ liệu đồng bộ và bất đồng bộ, kiểm soát đăng ký, hủy yêu cầu cũ và kiểm thử các chuyển đổi trạng thái.

Một ứng dụng Angular thường phát triển theo từng nhu cầu ngắn hạn: ban đầu component dùng `signal()`, sau đó service dùng `BehaviorSubject`, một trang khác bổ sung `shareReplay` để tránh HTTP trùng, và cuối cùng team đưa cùng tập dữ liệu vào NgRx Store. Tất cả lựa chọn riêng lẻ có thể từng hợp lý. Nhưng sau nhiều lần nâng cấp, **ba nơi cùng giữ bản sao có thể ghi được của một dữ liệu**, các luồng đồng bộ hai chiều và vài bộ chọn hành vi khác nhau có thể làm kiến trúc vừa khó hiểu vừa khó thay đổi.

Đơn giản hóa không có nghĩa là “chuyển tất cả sang Signals”, “xóa hết NgRx” hay “giảm càng nhiều file càng tốt”. Quyết định cần dựa trên **hợp đồng dữ liệu, phạm vi sở hữu, mức độ phối hợp bất đồng bộ, rủi ro, bằng chứng và khả năng đảo ngược**. Đặc biệt, một cuộc di trú dễ bị dang dở nếu team chỉ ghi “đã tạo facade mới” mà không ghi **khi nào được xóa adapter cũ, kiểm thử nào phải còn xanh và số đo nào chứng minh kiến trúc mới không làm tệ đi**.

Bài học này hướng dẫn viết **Architecture Decision Record (ADR)** và **decision log sống** để mỗi bước đơn giản hóa đều có câu trả lời rõ: *vì sao chọn, điều gì không chọn, dựa trên dữ kiện nào, điều kiện tiếp tục hoặc dừng, ai chịu trách nhiệm kiểm chứng, và khi nào phải xem xét lại*. Ví dụ xuyên suốt là một tính năng quản lý công việc có Angular Signals, RxJS và NgRx; mọi số liệu minh họa đều được khai báo là **giả định học tập**, không phải số liệu của một dự án thực.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt một **quyết định kiến trúc** với một ghi chú triển khai hoặc bản tóm tắt cuộc họp.
2. Chỉ ra vì sao ít file/ít dòng code **không đủ** để kết luận kiến trúc đơn giản hơn.
3. Ghi lại chủ sở hữu dữ liệu, source of truth, derived state và ranh giới async của feature.
4. Viết ADR ngắn nhưng có đủ bối cảnh, mục tiêu, lựa chọn, lý do, ràng buộc và hệ quả.
5. Đưa vào ADR **tiêu chí tiếp tục đơn giản hóa**: evidence, thresholds, guardrails, expiration/review triggers.
6. Đánh giá Signals service, RxJS facade, NgRx Store/SignalStore và cache dữ liệu server bằng **cùng tập tiêu chí**, không theo công cụ đang thịnh hành.
7. Thiết kế seam/facade để thay implementation mà không nhân đôi state owner.
8. Định nghĩa thử nghiệm, rollout, rollback, giám sát và điều kiện xóa hẳn lớp chuyển tiếp.
9. Kiểm soát request cũ, tenant/auth scope, revision, lifecycle và test compatibility khi chuyển kiến trúc.
10. Sử dụng bảng quyết định, số đo trước/sau và 10 bài tập có đáp án để đề xuất bước giản lược tiếp theo.

## 1. Vì sao phải ghi lại quyết định?

### 1.1. “Code đang chạy” không cho biết lý do ban đầu

Nhìn một file `work-items.facade.ts` không trả lời được:

- Nó là **owner chính** hay chỉ là adapter tạm trong giai đoạn migration?
- Vì sao nó có một `BehaviorSubject` bên cạnh NgRx EntityState?
- Có phải `switchMap` được dùng vì một màn hình chỉ cho phép **một selection hiện hành**, hay chỉ vì tác giả nhớ tên operator đó?
- Khi nào có thể xóa hai nơi cập nhật state cũ?
- Rủi ro tenant switching và HTTP response về muộn đã được test chưa?

Một ADR ghi lại **bối cảnh tại thời điểm quyết định**. Khi bối cảnh đổi, người sau biết điều gì còn đúng và điều gì cần xem lại. ADR không thay mã nguồn hay bài kiểm thử; nó bổ sung **rationale và điều kiện thay đổi** mà code thường không thể tự giải thích.

### 1.2. Không chỉ ghi “đã chọn gì”

Một ghi chú kém:

> “Chuyển trang công việc sang Signals vì đơn giản hơn NgRx.”

Thiếu phạm vi, sự phức tạp cần loại bỏ, lựa chọn thay thế, business invariants, điều kiện rollback và bằng chứng. Người sau có thể hiểu nhầm rằng **mọi state của toàn ứng dụng** nên được chuyển sang Signals.

Một quyết định có ích phải cụ thể hơn:

> “Chuyển **filter/sort/expandedRow của một màn hình** sang Signals do đó là state thuần UI, không cần chia sẻ qua route. **Giữ canonical danh sách entity và revision trong NgRx** vì nhiều trang cùng đọc và push/polling cùng cập nhật. Sau hai đợt đo và integration tests, xóa RxJS subject mirror. Nếu phát hiện cross-route cache inconsistency hoặc regression ngoài ngưỡng, dừng rollout và xem lại.”

Đây mới là lựa chọn có **phạm vi, mục tiêu và khả năng kiểm chứng**.

### 1.3. Một ADR không phải thỏa thuận vĩnh viễn

Các trạng thái thường hữu ích:

~~~text
PROPOSED → ACCEPTED → IMPLEMENTING → VERIFIED
     │         │             │
     │         └── SUPERSEDED
     └── REJECTED

VERIFIED → REVIEW_DUE → SUPERSEDED (nếu bối cảnh thay đổi)
~~~

Tên trạng thái là **quy ước của team**, không phải API Angular. Khi một quyết định cũ bị thay thế, **không xóa lịch sử** hoặc chỉnh sửa để giả như ngày xưa team đã biết kết quả hôm nay; đánh dấu `SUPERSEDED_BY` và viết ADR mới ghi bằng chứng cập nhật.

## 2. “Kiến trúc đơn giản hơn” nghĩa là gì?

### 2.1. Đo khả năng suy luận, không chỉ kích thước

Một hệ thống ít dòng code hơn có thể khó hiểu hơn nếu:

- Dữ liệu được cập nhật ngầm qua `effect()` hai chiều.
- Một `shareReplay` cache không có invalidation và scope.
- Mọi action chạy chung một `switchMap` dù có nhiều màn hình độc lập.
- Root service giữ subscription sau khi component đã destroy.
- Data race chỉ được “giải quyết” bằng một `setTimeout`.

Ngược lại, thêm một `WorkItemsPort` nhỏ và một bộ kiểm thử contract có thể làm code nhiều dòng hơn một chút nhưng **giảm chi phí thay đổi dài hạn** vì UI không còn phụ thuộc trực tiếp store internals.

### 2.2. Sáu chiều nên quan sát

| Chiều | Câu hỏi | Dấu hiệu tích cực |
| --- | --- | --- |
| **Ownership** | Một fact có bao nhiêu nơi có quyền ghi? | Một authoritative owner theo scope |
| **Dataflow** | Có thể lần theo intent → load → result → view không? | Ít đường ghi ngầm, không mirror vòng |
| **Concurrency** | Request cũ bị loại theo tiêu chí nào? | Latest/FIFO/parallel/drop policy rõ |
| **Lifecycle** | Ai hủy subscriptions, timers và cache? | Owner và teardown xác định được |
| **Change cost** | Thêm một trạng thái lỗi/field đụng bao nhiêu nơi? | Ít adapter/sync logic phải sửa |
| **Operations** | Rủi ro người dùng, hiệu năng, lỗi production? | Không regression ngoài guardrails |

Không tổng hợp thành một “điểm đơn giản” bí ẩn rồi tuyên bố quyết định khách quan. Nếu dùng scorecard có trọng số, phải công khai cách chấm và giữ **ràng buộc bắt buộc** riêng.

### 2.3. Đơn giản hóa không được phá bất biến nghiệp vụ

Ba điều kiện không được thương lượng trong ví dụ:

1. Product/work item của tenant T1 **không** được xuất hiện trong context T2.
2. Response có revision thấp hơn **không** ghi đè snapshot authoritative mới hơn.
3. Lệnh ghi đã gửi lên server **không** được coi là rollback chỉ vì client unsubscribe.

Nếu xóa một store layer mà vi phạm ba bất biến ấy, dù xóa được 500 dòng code, đó **không phải** thành công kiến trúc.

### 2.4. Chọn phạm vi nhỏ có thể đảo ngược

Một quyết định tốt thường giới hạn vào một **bounded context** hoặc một feature route cụ thể. Ví dụ:

~~~text
In scope:
  Filter, sort, expanded rows, selection UI trong Work Items page.
  Một adapter đọc authoritative entity state.
  Hủy GET details cũ khi selection thay đổi.

Out of scope:
  Thay toàn bộ NgRx Store.
  Đổi backend API/authorization.
  Đổi semantics của write commands.
  Tự tạo một caching framework toàn ứng dụng.
~~~

Giới hạn rõ giúp migration có thể hoàn thành và đánh giá được; “rewrite state architecture toàn bộ” thường là mục tiêu quá rộng để đo trong một đợt.

## 3. Bối cảnh minh họa: tính năng Work Items

**Dữ kiện dưới đây chỉ dùng làm tình huống học tập**, không mô tả một ứng dụng cụ thể. Một feature `Work Items` cho phép user:

- Xem danh sách công việc đang mở theo tenant.
- Mở chi tiết một item, chọn P41/P42 liên tiếp.
- Lọc theo status, sort theo thời gian, mở/đóng hàng chi tiết.
- Nhận bản cập nhật từ WebSocket/polling bên cạnh HTTP GET thủ công.
- Gửi một lệnh đổi status; lệnh này có thể có hiệu lực trên server trước khi client nhận response.

### 3.1. Model thống nhất

~~~ts
export interface WorkItem {
  id: string;
  tenantId: string;
  title: string;
  status: 'open' | 'doing' | 'done';
  revision: number; // Server-issued, monotonic per entity.
  updatedAtIso: string;
}

export type LoadStatus =
  | 'idle'
  | 'loading'
  | 'ready'
  | 'error';

export interface WorkItemsVm {
  tenantId: string | null;
  status: LoadStatus;
  visibleItems: readonly WorkItem[];
  selectedItem: WorkItem | null;
  errorMessage: string | null;
}

export interface WorkItemsUiState {
  filter: 'all' | 'open' | 'doing' | 'done';
  sort: 'updated-desc' | 'title-asc';
  expandedIds: ReadonlySet<string>;
}
~~~

Hãy tách hai nhóm fact:

- **Server-authoritative:** WorkItem entity, tenant, revision, trạng thái đã được server xác nhận.
- **UI-authoritative:** Filter, sort, expanded rows, tab đang nhìn; có thể tồn tại chỉ trong component/route.

`selectedItem` trong ViewModel là dữ liệu **dẫn xuất từ selection ID và entity map hiện hành**, không nên là một object mutable copy được ghi ở nhiều nơi.

### 3.2. Hiện trạng giả định trước khi tinh giản

~~~mermaid
flowchart LR
  HTTP["HTTP GET"] --> F["Feature RxJS facade"]
  PUSH["Push / polling"] --> STORE["NgRx Entity Store"]
  F --> SUBJ["BehaviorSubject cache"]
  F --> STORE
  STORE --> F
  SUBJ --> CMP["WorkItemsComponent"]
  STORE --> CMP
  CMP --> SIG["Local Signals copies"]
  SIG --> CMP
~~~

Các đường ghi hai chiều **đáng nghi**: facade vừa đọc Store vừa giữ một bản cache có thể ghi, component copy entity sang Signal riêng, và push/polling lại cập nhật Store. Một object có thể có ba phiên bản ở ba nơi với revision và lifetime khác nhau.

### 3.3. Vấn đề cụ thể cần ghi vào ADR

| Quan sát | Vì sao đáng lo | Giả thuyết cần kiểm |
| --- | --- | --- |
| Component giữ `selectedItem = signal<WorkItem>` | Có thể stale sau push | Derived selected item từ store entity + ID sẽ giảm mismatch |
| Service giữ `BehaviorSubject<Record<ID,Item>>` | State mirror không có owner rõ | Có thể bỏ nếu Store là canonical source |
| Một `shareReplay` cache theo request URL | Cache không key tenant/version | Có thể rò context nếu dùng lại sau logout |
| Root Effect dùng global `switchMap` | Hai panes có thể hủy lẫn nhau | Cần per-pane request policy |
| Route có nested subscribe | GET cũ vẫn có thể trả sau GET mới | Flatten + cancellation + correlation |
| Filter/sort nằm trong global Store | Mỗi thao tác nhỏ tạo global coupling | Có thể chuyển sang local Signals nếu không cần share |

Không chuyển ngay tất cả công cụ chỉ vì bảng vấn đề dài; mỗi ô là **giả thuyết** cần kiểm và gắn với một owner/ADR.

## 4. Bản đồ ownership trước khi ra quyết định

### 4.1. Bảng fact–owner–lifetime

| Fact | Owner đề xuất | Lifetime | Read by | Write source |
| --- | --- | --- | --- | --- |
| Active tenant/session | Auth/session boundary | Session | Store, APIs, guards | Auth events |
| WorkItem entities + revision | Feature state (NgRx ở giai đoạn này) | Scope tenant | List, details, widgets | Validated server results |
| Active detail request ID | Feature/view coordinator | Per pane/route | Effects, reducer, UI | Admitted load intent |
| Filter/sort | Component Signals | Component/route | ViewModel computed | User controls |
| Expanded row IDs | Component Signals | Component/route | Template | User interaction |
| Polling cursor | Feature sync owner | Per tenant/source | Polling Effect | Validated poll batch |
| HTTP inflight subscription | RxJS pipeline | Per request | None directly | Flattening operator |
| Write operation outcome | Backend authoritative + client projection | Operation ID | Command status | Backend ack/reconcile |
| Derived visibleItems | `computed`/selector | Derived snapshot | Template | No independent write |

Điểm cần tránh là viết một fact vào cả NgRx entity state **và** một writable Signal rồi thêm effect đồng bộ hai chiều. Có thể có cache phục vụ performance, nhưng phải **khai báo nó là read-only projection** với invalidation, key và owner rõ ràng.

### 4.2. Source of truth không đồng nghĩa “mọi state nằm một Store”

Thành công không phải là nhồi filter, hover, dialog, network cursor, API retry state và domain entity vào một global Store. Thành công là mỗi fact có **một nguồn được phép quyết định giá trị đúng**; các projections còn lại có thể tồn tại nhưng không tạo thêm authority.

### 4.3. Khi một fact thực sự cần nhiều bản sao

Một danh sách WorkItem có thể được giữ đồng thời trong:

- Server database (authoritative).
- NgRx client cache (validated snapshot).
- NgRx selector memoization (derived, không ghi độc lập).
- Component computed ViewModel (derived).

Đó **không** là bốn owners nếu ba lớp phía client không có quyền tự phát minh phiên bản authoritative. ADR cần nêu **semantics của snapshot**, không chỉ đếm số objects trong heap.

### 4.4. Một phương pháp tìm ownership thực tế

Với mỗi fact, trả lời:

1. Ai là người/luồng **đầu tiên tạo** fact?
2. Ai có thể **sửa** fact và theo quy tắc nào?
3. Ai có thể **phủ quyết** bản cập nhật (auth, revision, tombstone)?
4. Ai **xóa** fact khi user logout/scope chuyển?
5. Những nơi khác chỉ **đọc/dẫn xuất** hay cũng có quyền ghi?
6. Khi có hai kết quả khác nhau, rule nào quyết định cái nào đúng?

Nếu câu 6 không có đáp án, chưa nên chọn thư viện state mới; cần chốt **data ownership/invariant** trước.

## 5. Bản đồ quyết định: không gộp mọi thay đổi vào một ADR

### 5.1. Quyết định có hệ quả khác nhau cần ranh giới khác nhau

Thay đổi “filter local Signal” có rủi ro tương đối thấp; thay đổi “chủ sở hữu EntityState canonical” hoặc “thay protocol idempotency” ảnh hưởng nhiều nơi. Nếu gom hết thành một ADR, rất khó đánh dấu phần nào đã xác minh, phần nào còn thử nghiệm.

Trong ví dụ Work Items, có thể phân tách thành:

| Mã minh họa | Quyết định | Phụ thuộc | Kết quả chờ |
| --- | --- | --- | --- |
| ADR-WI-01 | Local hóa filter/sort/expanded state | Không | Không còn global UI-only updates |
| ADR-WI-02 | NgRx EntityState là client snapshot owner duy nhất | Quy tắc tenant/revision rõ | Xóa facade BehaviorSubject mirror |
| ADR-WI-03 | HTTP details latest-wins theo từng pane | Request identity và lifetime | Hủy old GET, không nhầm panes |
| ADR-WI-04 | Xóa URL-based shareReplay cache không scope | Có owner canonical | Không còn cache rò tenant |
| ADR-WI-05 | Chọn write/reconciliation protocol | Backend contract | Không coi client cancel là rollback |

Đây chỉ là mã tình huống trong bài, **không phải file ADR thật trong repo**. Khi triển khai, team có thể lưu ADR vào repository hoặc công cụ tài liệu chung theo quy trình tổ chức.

### 5.2. Một ADR cần trả lời một câu hỏi quyết định

Ví dụ ADR-WI-02:

> “Có nên bỏ `BehaviorSubject` cache có thể ghi trong facade và để NgRx EntityState làm nguồn dữ liệu client duy nhất cho các WorkItems của tenant hiện hành không?”

**Không** phải:

> “Làm lại kiến trúc reactive toàn ứng dụng.”

Câu hỏi hẹp dẫn đến test criteria và deletion scope cụ thể. Những quyết định khác có thể tham chiếu ADR-WI-02 nhưng vẫn giữ điều kiện chấp nhận riêng.

### 5.3. Dependency giữa các ADR không phải trình tự cứng bất biến

Nếu ADR-WI-02 chưa xử lý invalidation khi đổi tenant, không nên xóa cache/guard đang tạm bảo vệ tenant boundary mà chưa có thiết kế thay thế. Nếu ADR-WI-01 độc lập, có thể thực hiện trước để giảm coupling. Sơ đồ:

~~~mermaid
flowchart TD
  A["Ghi ownership & invariants"] --> B["Localize UI-only state"]
  A --> C["Canonical client entity owner"]
  C --> D["Eliminate facade mirror"]
  C --> E["Replace unscoped cache"]
  A --> F["Per-pane request admission"]
  F --> G["Cancellation / stale tests"]
  D --> H["Delete migration adapters"]
  E --> H
  G --> H
~~~

Không dùng một feature flag để “bật tất cả” khi từng nhánh chưa có bằng chứng độc lập.

## 6. Một ADR tốt cần những trường nào?

### 6.1. Metadata ít nhưng đủ để tra cứu

| Trường | Mục đích |
| --- | --- |
| **ID và tiêu đề** | Nhận diện quyết định, không trùng với tên PR |
| **Status** | Proposed/Accepted/Implementing/Verified/Superseded |
| **Owner** | Người/nhóm chịu trách nhiệm quyết định và bằng chứng |
| **Date + Review date/trigger** | Biết kiến thức có thể hết hạn khi nào |
| **Scope / Out of scope** | Ngăn suy diễn cho toàn ứng dụng |
| **Context / constraints** | Vì sao hiện trạng gây vấn đề |
| **Options considered** | Ghi ít nhất lựa chọn giữ nguyên và các thay thế khả thi |
| **Decision / rationale** | Điều đã chọn và tiêu chí ưu tiên |
| **Consequences** | Lợi ích, chi phí, rủi ro/chấp nhận đánh đổi |
| **Acceptance/stop/rollback criteria** | Điều kiện tiếp tục, chặn hoặc đảo |
| **Evidence links** | Test, dashboard, trace, PR, design review đã kiểm |
| **Sunset/deletion criteria** | Khi nào lớp cũ được xóa thật |

Không cần tạo một mẫu 40 trường nếu mọi trường chỉ được điền “N/A”. Mẫu phải đủ ngắn để người thực hiện **chịu điền trước khi thay đổi**, nhưng đủ cụ thể để reviewer thấy các lời hứa chưa có bằng chứng.

### 6.2. Phân biệt Decision, Assumption, Evidence

Ba loại câu thường bị trộn:

**Decision:** “Dùng NgRx EntityState làm canonical snapshot cho tenant đang hoạt động.”

**Assumption:** “Các trang khác không cần bản sao có thể ghi độc lập của entity map.”

**Evidence:** “Đã kiểm tra các consumer trong phạm vi feature, và các integration tests xác minh rehydrate cùng selector sau navigation.”

Assumption phải **có cách kiểm chứng hoặc trigger xem lại**; không trình bày giả định như dữ kiện đã được đo.

### 6.3. Cách ghi điều không chọn

Không viết “RxJS xấu, NgRx tốt”. Viết:

> “Không chọn `BehaviorSubject` tự quản lý làm authoritative entity cache trong feature này vì hiện có nhiều producers (HTTP/push/poll), cần revision/tombstone policy và nhiều trang cùng đọc. Một local service đơn giản hơn vẫn phù hợp cho UI-only state hoặc feature độc lập không chia sẻ.”

Đánh giá công cụ theo **bài toán và phạm vi**, tránh biến ADR thành tranh luận thẩm mỹ.

### 6.4. Ghi cả tác động tiêu cực

Ví dụ một quyết định giữ NgRx entity owner có thể:

- Tăng boilerplate actions/reducers/selectors so với một service cục bộ.
- Cần test source admission khi HTTP/push/polling cùng sửa Store.
- Tạo coupling giữa feature routes nếu scoping sai.

Những chi phí này vẫn chấp nhận được nếu lợi ích kiểm soát concurrency và shared projections lớn hơn. ADR không phải tài liệu “biện hộ cho lựa chọn” bằng cách che hết nhược điểm.

## 7. ADR minh họa hoàn chỉnh: loại bỏ mirror cache

Nội dung sau là **ví dụ ADR trong bài học**. Số liệu, ngày và IDs là giả định minh họa, không phải quyết định đã được team thực tế phê duyệt.

~~~md
# ADR-WI-02: Một canonical WorkItem client state per tenant

Status: PROPOSED
Owner: Feature Work Items team
Recorded: YYYY-MM-DD
Review trigger: cuối giai đoạn pilot hoặc khi auth/cache policy đổi
Supersedes: none
Related: ADR-WI-01, ADR-WI-03, ADR-WI-04

## Question
Có thể xóa writable BehaviorSubject entity cache trong WorkItemsFacade
và giữ NgRx EntityState làm canonical client snapshot mà không tăng
stale-response errors, cross-tenant exposure hay HTTP duplication?

## Scope
- WorkItems list/details trong tenant đang hoạt động.
- Dữ liệu server-authoritative và revision admission.
- Adapter read-only cho các consumer cũ trong migration.

## Out of scope
- Filter/sort/expanded rows của UI.
- Backend write idempotency protocol.
- Global auth session state.

## Invariants (hard guardrails)
1. Không hiển thị entity tenant T1 trong context tenant T2.
2. Result có revision thấp không ghi đè revision cao.
3. Old GET response không ghi đè current detail request.
4. Các write outcomes chưa được server xác nhận phải được giữ
   ở trạng thái unconfirmed/reconcile, không báo commit giả.

## Options
A. Giữ cả NgRx và BehaviorSubject mirror (no migration).
B. NgRx giữ entity canonical; facade là adapter read-only (selected).
C. Bỏ NgRx và chuyển toàn bộ entity cache sang Signals service.
D. Dùng riêng server-state cache theo tenant key cho GET;
   global store chỉ giữ UI/cross-feature metadata.

## Decision
Chọn B trong scope Work Items. Mỗi validated server event chỉ được
admit qua một reducer/feature owner; facade cũ chỉ project
read-only ViewModel, không ghi entity state.
Filter/sort/expanded state giữ local Signals.

## Why
Có nhiều routes và nhiều producers cùng đọc/cập nhật WorkItems.
NgRx đã giữ revision-aware entity map; mirror có thể ghi tạo thêm
đường đồng bộ và rủi ro stale. Đổi sang C hoặc D lúc này tăng
diện tích di trú mà chưa có lợi ích đo được.

## Risks / Costs
- Tăng phụ thuộc của adapter vào selectors của NgRx.
- Nếu reducer/scoping sai, mọi consumer chịu ảnh hưởng chung.
- Các component cũ còn dùng Subject facade cần migration.
- Có nguy cơ hiệu năng selector đổi nếu state update quá rộng.

## Test acceptance
- Pure reducer tests: reject wrong scope, stale revision, deleted item.
- Effect tests: accepted request admission trước switchMap.
- Component tests: identical visibleItems/sort/filter behaviors.
- HTTP integration: old GET canceled on newer selection.
- Teardown: no orphaned subscriptions after route leave.

## Operational acceptance (illustrative thresholds)
- Không có confirmed cross-tenant exposures trong pilot;
  một confirmed event => STOP and rollback/quarantine.
- Stale view incident rate <= 2 per 10,000 eligible sessions
  trong pilot có >= 40,000 eligible sessions; so với baseline.
- p95 detail ready <= 300ms ở cohort và máy đo cố định.
- Không thêm API GET duplicate theo cùng intent.
- Alerts có owner, runbook và route rollback đã thử.

## Deletion gate
- 100% in-scope consumers chỉ đọc port/selector mới.
- Không còn code path gọi facadeSubject.next(entity).
- Shadow comparison (nếu có) đã dừng, telemetry không còn phụ thuộc
  legacy cache.
- Xóa Subject mirror, sync effects, URL-only cache và providers cũ.
- Integration/regression tests chạy lại sau deletion.

## Rollback
- Toggle feature strategy ở seam (không đồng bộ hai writers).
- Khôi phục adapter cũ theo scoped snapshot nếu còn an toàn.
- Purge cross-tenant cache và re-fetch authoritative data.
- Không replay unconfirmed writes một cách mù quáng.

## Evidence
- Inventory of writers and readers: link pending
- Reducer/Effect test report: link pending
- Pilot dashboard: link pending
- Migration/deletion PR: link pending

## Follow-up
- Pilot owner: assigned before ACCEPTED.
- Measure baseline and pilot cohorts under same definitions.
- Review this ADR after pilot; new ADR if scope expands.
~~~

### 7.1. Những gì chưa đủ để chuyển từ PROPOSED sang VERIFIED

Trong ADR ví dụ, các evidence links vẫn ghi `pending`. Vì vậy **không** được tuyên bố Verified chỉ vì file Markdown có đủ mục. Cần:

1. Artifact đo baseline và cohort definitions.
2. Mã kiểm thử thực sự chạy, không chỉ test plan.
3. Chủ sở hữu vận hành, cảnh báo và rollback được thử.
4. PR xóa legacy state mirror, không chỉ PR thêm một lớp adapter mới.
5. Review kết quả và ghi rõ ngoại lệ chưa giải quyết.

### 7.2. “Không có bug trong pilot” không chứng minh an toàn tuyệt đối

Một pilot có 40.000 sessions không thấy cross-tenant exposure **không chứng minh xác suất bằng 0**. Hard guardrail vẫn cần tests theo scope/authorization và backend verification; một confirmed event là điều kiện dừng. Với dữ liệu bảo mật, không nên chỉ dựa vào một tỉ lệ incident thấp để bỏ qua nguy cơ nghiêm trọng.

### 7.3. Decision status và rollout status khác nhau

ADR có thể **ACCEPTED** về mặt định hướng nhưng migration mới hoàn tất 20%. Một feature flag có thể **on** cho 5% users mà ADR chưa **VERIFIED**. Cần theo dõi cả:

~~~text
Decision status: ACCEPTED
Implementation: 60% consumers migrated
Rollout: 10% eligible sessions
Deletion: not allowed yet
Evidence: partial
~~~

Gộp tất cả thành một trạng thái “done” gây mất khả năng kiểm soát nợ chuyển tiếp.

## 8. So sánh lựa chọn trước khi chọn một kiến trúc

### 8.1. Ma trận có ràng buộc thực tế

| Tiêu chí | Giữ mirror cũ | NgRx entity + Signals UI | Signals service canonical | Server-state cache chuyên dụng |
| --- | --- | --- | --- | --- |
| Shared entity nhiều routes | Có nhưng đồng bộ phức tạp | Có sẵn qua selectors | Cần DI owner/scope rõ | Có nếu key/invalidation đúng |
| Revision/push/poll admission | Nhiều writers dễ lệch | Reducer tập trung | Tự xây admission logic | Phụ thuộc công cụ và adapters |
| Local filter/sort | Có thể bị global hóa | Signals đơn giản | Signals đơn giản | Signals đơn giản |
| Test trace actions/reducers | Phân tán | NgRx DevTools/action timeline | Cần log/trace riêng | Query-state observability |
| Cost di trú từ hiện trạng | Thấp ngay, cao dài hạn | Trung bình, xóa mirror | Cao nếu toàn bộ consumers phụ thuộc NgRx | Cao nếu server-state policy đổi |
| Risk tenant scope | Hiện có mirror không scope | Phải bảo vệ feature state | Phải thiết kế service providers | Phải key/cache isolate tenant |
| Khả năng rollback | Giữ nguyên | Adapter seam hỗ trợ | Cần bridge chuyển data | Cần adapter/cache migration |

Bảng không nói Signals kém hoặc NgRx luôn tốt. **Nếu feature chỉ là local wizard không chia sẻ entity**, lựa chọn Signals service có thể đơn giản nhất. Với GET read-only được quản lý bởi server-state library đáp ứng key/invalidation, giải pháp cache chuyên dụng có thể giảm custom code đáng kể. Quyết định phụ thuộc dataflow và constraints thực tế.

### 8.2. Hard constraints phải đánh giá trước scoring

Không chọn một phương án chỉ vì tổng điểm cao nếu nó:

- Không cô lập tenant/session dữ liệu nhạy cảm.
- Không thể ngăn stale response làm mất server revision.
- Không xử lý unknown write outcome khi API timeout.
- Không có đường rollback khi rollout có sự cố.
- Yêu cầu browser/runtime không được hệ thống đang hỗ trợ cung cấp.

**Scorecard** có thể hỗ trợ tranh luận, nhưng hard constraints là **pass/fail gate**.

### 8.3. Lựa chọn “không thay” cũng phải được đánh giá

Đôi khi code đang ổn định, 1 owner và không có duplicate state; viết facade mới chỉ để theo một pattern chung có thể tăng complexity. ADR nên cho phép **ACCEPTED: no change** cùng trigger xem lại, không ép mọi quyết định phải sinh migration PR.

### 8.4. Quy tắc “đủ đơn giản” để dừng

Một kiến trúc đã đạt:

1. Một authoritative owner cho mỗi fact.
2. Một pipeline rõ cho mỗi async intent policy.
3. Scope/auth/revision guard và teardown rõ.
4. Tests chứng minh contract và measurement không xấu đi.
5. Không còn lớp migration tạm không cần thiết.

thì **dừng đơn giản hóa** dù còn dùng cả NgRx lẫn Signals và RxJS. Việc tiếp tục loại bỏ công cụ chỉ để đạt một stack thuần nhất có thể làm mất ưu điểm phù hợp của từng công cụ.

## 9. Đo baseline: biến cảm giác “phức tạp” thành quan sát được

### 9.1. Chốt định nghĩa số đo trước khi thay code

Nếu sau khi migration mới định nghĩa metric, team có thể vô tình chọn cách đếm thiên vị phương án mới. Một ADR nên ghi **trước khi triển khai**:

| Metric | Cách đếm | Nguồn bằng chứng | Giới hạn |
| --- | --- | --- | --- |
| Writable owners per fact | Số nơi có quyền quyết định giá trị canonical | Inventory writes/dataflow | Cần review thủ công, không chỉ grep |
| Distinct write paths | Các đường event/API đưa dữ liệu vào owner | Trace diagram + code review | Không đếm một method helper thành nhiều business paths |
| Duplicate GET per intent | Số requests không cần thiết cho cùng intent/scope | Instrumented request IDs | Retry hợp lệ không mặc nhiên là duplicate |
| Stale-view incidents/10k sessions | Confirmed stale render / eligible sessions × 10k | Telemetry có privacy review | Phải cùng cohort và định nghĩa |
| Cross-scope exposure | Confirmed wrong-tenant display | Security alert + tests | Bất kỳ confirmed event đều nghiêm trọng |
| p95 details ready | Thời gian từ intent được nhận đến ViewModel ready | Performance trace | So thiết bị/network cohorts như nhau |
| Manual unsubscribe count | Subscriptions phải quản lifecycle bằng tay | Code inventory | Nhiều manual subscriptions không tự động là bug |
| Migration-only code paths | Adapters, flags, mirrors chỉ phục vụ chuyển đổi | Explicit deletion inventory | Nợ chuyển tiếp được định danh |
| CI flakiness / test runtime | Test retry/failure instability và thời gian chạy | CI job history | Cần loại trừ infra incidents |

Không đưa dữ liệu người dùng nhạy cảm vào logs để lấy metric. Với tenant/request IDs, ưu tiên identifiers được hash/redact hoặc pseudonymous telemetry theo policy.

### 9.2. Baseline ví dụ với số liệu giả định

Giả sử team đã khảo sát một feature trước migration:

| Metric | Baseline minh họa | Mục tiêu/tiêu chí |
| --- | ---: | --- |
| Authoritative entity writers | 3 | 1 per tenant scope |
| Mirror synchronization paths | 5 | 0 sau deletion |
| Selected item copies có thể ghi | 2 | 0, chỉ derived |
| Duplicate GET trên 1.000 mở details | 82 | Không vượt 15 sau pilot |
| Stale-view cases confirmed | 35/50.000 sessions | ≤ 2/10.000 sessions |
| p95 details ready | 280 ms | ≤ 300 ms |
| Migration-only adapters | 0 lúc baseline | Trở về 0 khi kết thúc |

Các con số chỉ là **bài tập tính tiêu chí**, không đại diện một dịch vụ thật. “3 writers → 1” phải dựa trên kiểm tra quyền ghi và test, không dựa vào việc xóa hai tên biến khỏi file.

### 9.3. Tính incident rate đúng mẫu số

Trong baseline giả định, có 35 stale-view incidents trong 50.000 eligible sessions:

\[
\text{Rate}_{before} = \frac{35}{50\,000}\times 10\,000=7\text{ incidents/10k sessions}
\]

Trong pilot giả định, có 6 incidents trên 40.000 eligible sessions:

\[
\text{Rate}_{after} = \frac{6}{40\,000}\times 10\,000=1.5\text{ incidents/10k sessions}
\]

Tỉ lệ giảm tương đối:

\[
\frac{7-1.5}{7}\times100\%\approx78.6\%
\]

Theo **ngưỡng ví dụ** ≤ 2 incidents/10k với ít nhất 40.000 eligible sessions, pilot **đạt ngưỡng số học**. Nhưng số sự cố nhỏ, cách phát hiện có thể thay đổi, và không thể từ đó tự tuyên bố khác biệt có ý nghĩa thống kê hay không còn bug. Một review đúng còn xét thời gian, cohort, confidence intervals, logs, báo cáo của người dùng và các hard guardrails bảo mật.

### 9.4. So sánh cùng phân khúc người dùng

Một migration thử trên desktop mạng nhanh nhưng baseline gồm mobile mạng chậm có thể làm p95 “cải thiện” giả. Nên báo:

~~~text
Cohort: eligible sessions có Work Items Details intent
Scope: tenant đã vượt qua auth check
Device: desktop/mobile phân riêng
Network: 4G/Wi-Fi theo phân khúc nếu đo được đáng tin
Window: baseline 14 ngày, pilot 14 ngày (giả định)
Version: build/feature flag được ghi
Exclusions: bot/test sessions, maintenance incident đã mô tả
Metric definition: intent accepted -> ready ViewModel
~~~

Metric “time to first response” không tự tương đương “time to ready UI”; đừng đổi định nghĩa giữa trước/sau.

### 9.5. Không “tối ưu” bằng cách xóa telemetry

Nếu lỗi stale không còn được ghi vì đoạn logger đã bị xóa khi bỏ facade, incident rate có thể về 0 mà hệ thống không cải thiện. ADR phải ghi **telemetry coverage không giảm** hoặc có đối chứng instrumentation độc lập trong pilot.

## 10. Tiêu chí tiếp tục, dừng và quay lại

### 10.1. Ba mức quyết định

| Mức | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Hard guardrail** | Vi phạm là STOP/rollback hoặc quarantine | Cross-tenant exposure, stale revision accepted, permission bypass |
| **Acceptance target** | Dùng để chấp nhận một bước pilot/cleanup | Incident ≤2/10k, duplicate GET ≤15/1k |
| **Diagnostic metric** | Giải thích nguyên nhân; không tự quyết định | Số selector recomputations, bundle bytes, số classes |

Nếu p95 details ready tăng từ 280 lên 290 ms nhưng vẫn trong budget 300 ms, có thể chấp nhận vì state ownership đã rõ hơn. Nếu p95 tăng 280 lên 390 ms, cần điều tra/rollback theo ngưỡng; “giảm 400 dòng code” không đủ để bỏ qua user experience.

### 10.2. Một bộ gate có thể tự động và kiểm thủ công

~~~text
Gate G0 — Design:
  Ownership map reviewed.
  Tenant/auth/revision invariants documented.
  Rollback owner and procedure named.

Gate G1 — Unit:
  Pure mapping/computed tests green.
  Reducer rejects wrong scope/stale revision.
  No duplicate writable owner in feature boundary.

Gate G2 — Integration:
  HTTP old request canceled on new selection.
  NgRx adapter and Signals component agree on ViewModel.
  Error+retry and logout/scope-change traces green.

Gate G3 — Pilot:
  Hard guardrails not violated.
  Explicit cohort/window/min sample achieved.
  Latency and duplicate requests within budgets.
  Observability/alerts remain operational.

Gate G4 — Delete:
  No runtime consumer of old mirror.
  Feature flags/adapters marked for removal and deleted.
  No dual-write paths or stale subscribers remain.
  Regression suite re-run after actual deletion.
~~~

**Mỗi gate phải có evidence**. Một checklist được đánh dấu bằng tay mà không có test/traces/owner chỉ là ý định, chưa đủ lý do chuyển trạng thái Verified.

### 10.3. Stop conditions phải cụ thể

Ví dụ:

- Confirmed entity của tenant cũ xuất hiện ở tenant mới → **STOP ngay, quarantine/purge cache, rollback an toàn**.
- Reducer chấp nhận revision thấp hơn → **STOP**, sửa invariant trước pilot.
- p95 ready > 300 ms qua một evaluation window được định nghĩa → **HOLD/ROLLBACK tùy mức ảnh hưởng**, không quyết định từ một request lẻ.
- Duplicate GET tăng quá ngưỡng và gây tải backend → **HOLD**, kiểm subscription/cache ownership.
- Không biết owner của một command `unconfirmed` sau timeout → **HOLD** migration write path.

Mức độ rollback cần có runbook; với lỗi security, không chỉ bật feature flag về legacy nếu legacy cũng không cô lập tenant.

### 10.4. Review triggers không chỉ là ngày cố định

Một ADR cần được xem lại nếu:

1. Feature chuyển từ một màn hình sang nhiều panes độc lập.
2. Server API đổi revision/ETag semantics.
3. Có nhu cầu SSR/hydration hoặc offline synchronization mới.
4. NgRx/Angular/RxJS major upgrade làm thay đổi integration/lifecycle.
5. Tỉ lệ stale view hoặc duplicate requests vượt ngưỡng.
6. Thêm WebSocket producer hoặc đổi tenant/logout policy.
7. Một migration-only adapter còn tồn tại sau deadline.

“Review after 90 days” có ích, nhưng **trigger từ rủi ro thực tế** thường quan trọng hơn thời gian.

### 10.5. Điều kiện nào cho phép chọn một phương án đơn giản hơn tiếp theo?

Ví dụ giữ NgRx EntityStore hôm nay **không** cấm mai sau chuyển sang Signals service. Nhưng chỉ nên xem lại khi:

~~~text
Current:
  Một feature độc lập, không còn cross-route sharing.
  Không còn push/polling cập nhật song song.
  Không cần action history/time-travel của workflow.
  Tenant scoping có owner mới rõ và được kiểm thử.
  Signal service prototype vượt cùng acceptance gates.

Decision:
  Mở ADR mới để so NgRx vs Signals service với evidence mới.
  Không tự xóa NgRx chỉ vì công cụ khác phổ biến hơn.
~~~

## 11. Bằng chứng có thể kiểm chứng và truy vết

### 11.1. Traceability từ invariant tới test và metric

| Invariant/goal | Unit test | Integration test | Operational signal |
| --- | --- | --- | --- |
| Không rò tenant | Reducer rejects wrong scope | Logout/relogin + old HTTP | Cross-scope alert (redacted) |
| Không stale revision | Pure merge reducer test | Push rev9 trước GET rev7 | Stale overwrite counter |
| Latest detail wins | RxJS subscription test | HttpTestingController canceled | Wrong-detail report rate |
| Không lặp HTTP vô ý | Request admission/selector tests | GET count per intent | Duplicate request ratio |
| Filter/sort không global coupling | Computed tests | Route UI persistence test | Không nhất thiết cần production metric |
| Không mất write outcome | Command-state reducer test | Timeout/reconcile test | Unconfirmed operations aging |
| Không orphan subscriptions | Teardown test | Destroy fixture + pending HTTP | Memory/leak or active connection trend |

**Không cần** mọi invariant đều có ba loại evidence nếu không hợp lý; điều quan trọng là không dùng một UI snapshot test để “chứng minh” backend authorization hoặc write idempotency.

### 11.2. Evidence link phải có phiên bản

Một ADR ghi:

~~~text
Evidence:
  reducer-scope.spec.ts @ commit abcdef0
  feature-integration run #123 (Angular version X)
  pilot dashboard query definition v2
  deletion PR #456 merged
~~~

Các IDs là minh họa định dạng, không phải những artifact có thật. Khi code thay đổi lớn, một link tới test report cũ không tự chứng minh behavior của build mới. Cần ghi commit/build/cohort/time window được xác nhận.

### 11.3. Evidence nào chỉ là giả định?

> “Team nghĩ migration giúp performance.”

Đây là **hypothesis**. Nếu p95 chưa đo, ADR phải nói “not measured”, không ghi “performance improved”.

> “Không tìm thấy `BehaviorSubject.next` khi tìm text.”

Đây là **inventory evidence chưa đầy đủ**: có thể có dynamic writes, method wrappers, RxJS Subjects ngoài đường tìm kiếm. Cần code review ownership map và integration tests.

### 11.4. Tránh tập trung mọi bằng chứng vào một người

ADR owner chịu trách nhiệm tập hợp, nhưng reviewer cho security/operations/UX có thể khác nhau:

~~~text
Design owner: feature architect
Implementation owner: feature team
Security reviewer: auth/cache boundary
Operations reviewer: alert/rollback runbook
QA owner: contract and regression evidence
Decision approver: theo governance của team
~~~

Không tạo vai trò mới nếu tổ chức chưa có; hãy ghi **vai trò thực sự tồn tại** thay cho nhãn trong mẫu.

## 12. Quyết định có thể đảo ngược: tạo seam trước khi thay owner

### 12.1. Phân biệt reversible và khó đảo

| Thay đổi | Khả năng đảo | Điều kiện |
| --- | --- | --- |
| Localize filter/sort từ global Store | Cao | Không có consumer dùng state qua route |
| Đổi component từ Store trực tiếp sang port | Cao | Adapter contract giữ nguyên |
| Xóa BehaviorSubject mirror khi có canonical Store | Trung bình | Biết legacy consumers/rollback |
| Chuyển authoritative entity owner sang cách khác | Khó hơn | Cache migration, concurrent producers |
| Thay backend idempotency/cursor protocol | Khó | Server contract/version coordination |
| Xóa stored data và auth policy | Rủi ro rất cao | Migration/backups/security review |

ADR nên chọn **bước đảo ngược được trước**, rồi chỉ thực hiện thay đổi khó đảo khi có evidence.

### 12.2. Port/facade dùng làm seam, không phải source of truth mới

Giới thiệu một `WorkItemsPort` để component không cần biết implementation:

~~~ts
import { Injectable, Signal } from '@angular/core';

@Injectable()
export abstract class WorkItemsPort {
  abstract readonly vm: Signal<WorkItemsVm>;

  abstract activateTenant(tenantId: string): void;
  abstract selectItem(id: string): void;
  abstract reload(): void;
}
~~~

Port này là **consumer contract**: đọc ViewModel hiện hành và phát intents. Nó không expose `Subject.next` hay writable entity map; không phải một Store thứ hai.

### 12.3. Không che scope trong một global static instance

Port instance có thể được provide ở feature route hoặc root; cả hai đều có trade-off. Nếu scope tenant có thể đổi trong khi root service còn sống, `activateTenant` và teardown phải đảm bảo state cũ không được xem là current. Nếu provide per route, cần nêu rõ mỗi route đọc cache shared nào và có duplicate fetch không.

### 12.4. Quy tắc migration tại seam

Khi chuyển implementation:

~~~text
Before:
  Component -> legacy facade mutable cache -> NgRx + HTTP

During:
  Component -> WorkItemsPort -> chosen adapter -> canonical state
  Legacy read-only facade adapter chỉ tồn tại cho unmigrated consumers.

After:
  Component -> WorkItemsPort -> canonical owner + RxJS commands
  Legacy mirror/sync/adapter removed.
~~~

**Tránh:** cả legacy facade và new port đều có writable entity map, được sync hai chiều bằng effects. Đó là **dual ownership** được dời chỗ, không phải simplification.

## 13. Ví dụ adapter: NgRx làm canonical, port chỉ chuyển đổi

### 13.1. Actions mô tả ý định theo scope

~~~ts
import { createAction, props } from '@ngrx/store';

export const tenantActivated = createAction(
  '[Work Items] Tenant Activated',
  props<{ tenantId: string }>()
);

export const workItemSelected = createAction(
  '[Work Items] Item Selected',
  props<{ itemId: string }>()
);

export const workItemsReloadRequested = createAction(
  '[Work Items] Reload Requested'
);

export const workItemsLoadStarted = createAction(
  '[Work Items API] Load Started',
  props<{ tenantId: string; requestId: string }>()
);

export const workItemsLoadSucceeded = createAction(
  '[Work Items API] Load Succeeded',
  props<{
    tenantId: string;
    requestId: string;
    items: readonly WorkItem[];
  }>()
);

export const workItemsLoadFailed = createAction(
  '[Work Items API] Load Failed',
  props<{
    tenantId: string;
    requestId: string;
    message: string;
  }>()
);
~~~

Đây là schema mẫu phục vụ luận điểm ownership. `requestId` phải được tạo duy nhất trong scope phù hợp và truyền xuyên suốt request; ở phần Effects, admission policy cần đảm bảo chỉ request hiện hành có quyền cập nhật state. ID từ client **không** thay backend authorization.

### 13.2. State duy nhất có quyền nhận canonical entity

~~~ts
import {
  createFeatureSelector,
  createSelector
} from '@ngrx/store';

export interface WorkItemsState {
  tenantId: string | null;
  entities: Readonly<Record<string, WorkItem>>;
  selectedId: string | null;
  activeRequestId: string | null;
  loading: boolean;
  error: string | null;
}

export const initialWorkItemsState: WorkItemsState = {
  tenantId: null,
  entities: {},
  selectedId: null,
  activeRequestId: null,
  loading: false,
  error: null
};

export const selectWorkItemsState =
  createFeatureSelector<WorkItemsState>('workItems');

export const selectWorkItemsVm = createSelector(
  selectWorkItemsState,
  (state): WorkItemsVm => {
    const visibleItems = Object.values(state.entities)
      .filter(item => item.tenantId === state.tenantId);

    return {
      tenantId: state.tenantId,
      status: state.loading
        ? 'loading'
        : state.error
          ? 'error'
          : state.tenantId
            ? 'ready'
            : 'idle',
      // Danh sách đã được giới hạn theo scope; filter/sort UI
      // được thực hiện trong component ở mục 14.
      visibleItems,
      selectedItem:
        state.selectedId
          ? (state.entities[state.selectedId] ?? null)
          : null,
      errorMessage: state.error
    };
  }
);
~~~

Khi loading do refresh, trạng thái `loading` có thể đồng thời giữ cached items; template cần một UI policy rõ. Production có thể dùng union `ready/refreshing/error-with-cache` thay vì ép mọi trường hợp vào boolean tổng. Quan trọng nhất: `visibleItems` và `selectedItem` **được dẫn xuất**, không có `BehaviorSubject` writable thứ hai.

### 13.3. Reducer chặn sai scope và revision cũ

~~~ts
import { createReducer, on } from '@ngrx/store';

export const workItemsReducer = createReducer(
  initialWorkItemsState,

  on(tenantActivated, (state, { tenantId }): WorkItemsState => {
    if (state.tenantId === tenantId) return state;
    // Reset cache của scope cũ, không giữ data nhạy cảm.
    return { ...initialWorkItemsState, tenantId };
  }),

  on(workItemSelected, (state, { itemId }): WorkItemsState =>
    state.tenantId
      ? { ...state, selectedId: itemId }
      : state
  ),

  on(workItemsLoadStarted, (
    state, { tenantId, requestId }
  ): WorkItemsState =>
    state.tenantId !== tenantId
      ? state
      : {
          ...state,
          activeRequestId: requestId,
          loading: true,
          error: null
        }
  ),

  on(workItemsLoadSucceeded, (
    state, { tenantId, requestId, items }
  ): WorkItemsState => {
    if (tenantId !== state.tenantId ||
        requestId !== state.activeRequestId) {
      return state;
    }
    const entities = { ...state.entities };
    for (const incoming of items) {
      if (incoming.tenantId !== tenantId) continue;
      const previous = entities[incoming.id];
      if (!previous || incoming.revision > previous.revision) {
        entities[incoming.id] = incoming;
      }
    }
    return {
      ...state,
      entities,
      activeRequestId: null,
      loading: false,
      error: null
    };
  }),

  on(workItemsLoadFailed, (
    state, { tenantId, requestId, message }
  ): WorkItemsState =>
    state.tenantId !== tenantId ||
    state.activeRequestId !== requestId
      ? state
      : {
          ...state,
          activeRequestId: null,
          loading: false,
          error: message
        }
  )
);
~~~

Đây là **reducer minh họa**, không phải giải pháp đồng bộ danh sách sản xuất đầy đủ: một full snapshot có thể cần delete/tombstone semantics, push/polling cùng cập nhật phải có causal/revision policy riêng. Guard cho thấy **cách ghi invariant tại một nơi**, phù hợp với ADR đề xuất bỏ mirror. Với cùng revision nhưng payload khác cần protocol conflict handling, không tự “đến sau thắng”.

### 13.4. Port adapter ánh xạ đúng consumer contract

~~~ts
import { Injectable, inject } from '@angular/core';
import { Store } from '@ngrx/store';

@Injectable()
export class NgRxWorkItemsAdapter extends WorkItemsPort {
  private readonly store = inject(Store);
  readonly vm = this.store.selectSignal(selectWorkItemsVm);

  activateTenant(tenantId: string): void {
    this.store.dispatch(tenantActivated({ tenantId }));
  }

  selectItem(id: string): void {
    this.store.dispatch(workItemSelected({ itemId: id }));
  }

  reload(): void {
    this.store.dispatch(workItemsReloadRequested());
  }
}
~~~

Component chỉ phụ thuộc `WorkItemsPort`, không cần biết selector identity hoặc action type. Adapter **không** tạo writable local entity cache, không subscribe `store.select` rồi mirror vào một Signal; nó chỉ expose read-only `Signal<WorkItemsVm>` lấy từ NgRx.

Đăng ký tại feature route hoặc phù hợp scope:

~~~ts
providers: [{
  provide: WorkItemsPort,
  useClass: NgRxWorkItemsAdapter
}]
~~~

**Không** đăng ký đồng thời hai providers cho cùng `WorkItemsPort` rồi mong Angular tự dùng cả hai; DI quyết định một implementation. Nếu cần feature flag để chọn adapter, tạo factory tại composition root và quản lifecycle/cache khi đổi implementation.

### 13.5. Test adapter contract thay vì test implementation nội bộ UI

~~~ts
import { TestBed } from '@angular/core/testing';
import {
  MockStore,
  provideMockStore
} from '@ngrx/store/testing';

it('port adapter expose VM và dispatch đúng intent', () => {
  TestBed.configureTestingModule({
    providers: [
      NgRxWorkItemsAdapter,
      provideMockStore({
        selectors: [{
          selector: selectWorkItemsVm,
          value: {
            tenantId: 'T2',
            status: 'ready',
            visibleItems: [],
            selectedItem: null,
            errorMessage: null
          } as WorkItemsVm
        }]
      })
    ]
  });

  const store = TestBed.inject(MockStore);
  const adapter = TestBed.inject(NgRxWorkItemsAdapter);
  const dispatch = spyOn(store, 'dispatch');

  expect(adapter.vm().tenantId).toBe('T2');
  adapter.selectItem('W42');
  adapter.reload();
  expect(dispatch.calls.allArgs()).toEqual([
    [workItemSelected({ itemId: 'W42' })],
    [workItemsReloadRequested()]
  ]);
});
~~~

Test dùng spy kiểu **Jasmine**. Jest/Vitest có API tương ứng. MockStore không chạy reducer/Effects, nên test **chỉ chứng minh adapter contract**; reducer, Effect và HTTP cần tests riêng.

## 14. Local Signals dành cho state chỉ thuộc UI

### 14.1. Dẫn xuất filter/sort từ canonical view mà không mirror data

~~~ts
import {
  ChangeDetectionStrategy,
  Component,
  computed,
  inject,
  signal
} from '@angular/core';

@Component({
  standalone: true,
  selector: 'app-work-items',
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <button type="button" (click)="setFilter('all')">
      Tất cả
    </button>
    <button type="button" (click)="setFilter('open')">
      Đang mở
    </button>
    <button type="button" (click)="toggleSort()">
      Đổi sắp xếp
    </button>
    <ul>
      @for (item of filteredItems(); track item.id) {
        <li>
          <button type="button" (click)="select(item.id)">
            {{ item.title }}
          </button>
        </li>
      }
    </ul>
  `
})
export class WorkItemsComponent {
  private readonly port = inject(WorkItemsPort);
  readonly vm = this.port.vm;

  readonly filter = signal<WorkItemsUiState['filter']>('all');
  readonly sort = signal<WorkItemsUiState['sort']>('updated-desc');
  readonly expandedIds = signal<ReadonlySet<string>>(new Set());

  readonly filteredItems = computed(() => {
    const filter = this.filter();
    const sort = this.sort();
    const items = this.vm().visibleItems.filter(item =>
      filter === 'all' || item.status === filter
    );

    // Không sort trực tiếp array do Store/selector cung cấp.
    return [...items].sort((a, b) =>
      sort === 'title-asc'
        ? a.title.localeCompare(b.title)
        : b.updatedAtIso.localeCompare(a.updatedAtIso)
    );
  });

  setFilter(value: WorkItemsUiState['filter']): void {
    this.filter.set(value);
  }

  toggleSort(): void {
    this.sort.update(value =>
      value === 'title-asc' ? 'updated-desc' : 'title-asc'
    );
  }

  toggleExpanded(id: string): void {
    this.expandedIds.update(previous => {
      const next = new Set(previous);
      if (next.has(id)) next.delete(id);
      else next.add(id);
      return next;
    });
  }

  select(id: string): void {
    this.port.selectItem(id);
  }
}
~~~

`WorkItemsComponent` có UI state local nhưng **không** có `signal<Record<string,WorkItem>>` writable. `filteredItems` là `computed`, tự invalidated khi filter/sort hoặc canonical VM đổi; không cần `effect()` đồng bộ hai copies.

Với `updatedAtIso`, ví dụ giả định timestamp chuẩn UTC ISO có định dạng thống nhất; nếu dữ liệu có offset/múi giờ khác, hãy parse/normalize trước khi sort. Với tập dữ liệu lớn, có thể cần memoization, server pagination hoặc virtualization; local Signals không tự giải quyết performance.

### 14.2. Test filter/sort như pure projection

~~~ts
// Fragment trong một ComponentFixture với port fake có setVm():
fake.setVm({
  tenantId: 'T2',
  status: 'ready',
  visibleItems: [
    {
      id: 'W42',
      tenantId: 'T2',
      title: 'Viết hướng dẫn',
      status: 'open',
      revision: 3,
      updatedAtIso: '2026-05-02T10:00:00Z'
    },
    {
      id: 'W41',
      tenantId: 'T2',
      title: 'Kiểm thử API',
      status: 'done',
      revision: 5,
      updatedAtIso: '2026-05-03T10:00:00Z'
    }
  ],
  selectedItem: null,
  errorMessage: null
});

fixture.componentInstance.setFilter('open');
fixture.detectChanges();
expect(fixture.componentInstance.filteredItems().map(x => x.id))
  .toEqual(['W42']);
~~~

Đoạn là **test fragment**, không phải full spec; fake có `setVm` theo port contract đã được test định nghĩa. Test không cần MockStore vì mục tiêu là UI projection. Để kiểm adapter thật, dùng một test riêng với MockStore/NgRx.

### 14.3. Một điều kiện phải xem lại lựa chọn này

Nếu ngày mai filter/sort phải chia sẻ giữa list route và dashboard, lưu trong URL query params có thể phù hợp hơn local-only Signal; hoặc cần feature view state owner. ADR phải được review theo **yêu cầu mới**, không giữ local Signals bằng mọi giá.

## 15. Tránh dual-write: chiến lược di trú không nhân đôi authority

### 15.1. Anti-pattern: mirror hai chiều bằng effects

~~~ts
// Không dùng:
effect(() => legacyCache.set(ngrxVm().visibleItems));
effect(() => store.dispatch(setItems({
  items: legacyCache()
})));
~~~

Đây là vòng phản hồi và dual ownership, dễ gây write amplification, redundant renders/HTTP, mất thứ tự revision, dependency loop hoặc equality hacks để “chặn vòng”. Nó còn khiến test A/B khó xác định implementation nào đang quyết định truth.

### 15.2. Read-only bridge an toàn hơn dual-write

~~~ts
// Bridge chỉ project, không có .next() hoặc quyền ghi entity.
const legacyCompatibleVm$ = store.select(selectWorkItemsVm).pipe(
  map(vm => ({
    items: vm.visibleItems,
    loading: vm.status === 'loading'
  }))
);
~~~

`legacyCompatibleVm$` có thể tồn tại tạm cho consumer cũ. Nó phải được định nghĩa là **derived read-only output**, có owner/expiry/deletion ticket. Khi toàn bộ consumers chuyển sang `WorkItemsPort`, xóa bridge, không để nó thành API legacy vĩnh viễn.

### 15.3. Nếu bắt buộc shadow compare hai implementations

Trong pilot đôi khi cần chạy **hai bộ tính toán read-only** trên cùng input để so khác biệt:

~~~ts
interface ShadowComparison {
  scopeId: string;
  revision: number;
  sameVisibleIds: boolean;
  sameStatus: boolean;
}
~~~

Một comparator có thể quan sát output của implementation cũ và mới, nhưng chỉ **một implementation được publish ra UI hoặc write canonical state**. Không cho shadow path gọi real POST/PUT hoặc dispatch business actions. Shadow telemetry phải redacted, có giới hạn sample, lifetime và deletion criteria.

### 15.4. Diff phải kiểm tra semantics chứ không chỉ object identity

Hai ViewModels có object references khác nhau nhưng cùng nội dung có thể tương đương. Ngược lại, hai arrays cùng IDs nhưng khác revision hoặc tenant là **khác semantics quan trọng**. Comparisons nên kiểm:

~~~text
tenantId
sorted visible IDs (khi thứ tự là UX contract)
selectedId/selectedItem identity
revision/status của entities liên quan
error/loading state theo request hiện hành
~~~

Không stringify toàn bộ object lớn và log lên server; dữ liệu nhạy cảm có thể bị rò qua shadow logging.

### 15.5. Vì sao một “compatibility layer” có deadline quan trọng?

Nếu chưa có ngày/điều kiện xóa, compat layer thường thành abstraction vĩnh viễn. ADR nên ghi:

~~~text
Bridge owner: Feature Work Items
Allowed consumers: danh sách ID cụ thể tại lúc pilot
No new consumers after acceptance
Removal gate: 0 runtime references, 0 dual writers,
  all critical traces green, pilot guardrails green
Removal ticket: liên kết tới PR/issue (khi thực tế có)
Revisit: cuối cohort/đợt release
~~~

Deadline không cần quá cứng nếu có rủi ro chưa giải quyết, nhưng quyết định giữ bridge lâu hơn phải có **lý do và review mới**, không im lặng bỏ quên.

## 16. Một pipeline async giúp ADR có thể kiểm chứng

Đơn giản hóa state không thể hoàn thành nếu HTTP còn chạy bằng nested subscribe và ghi trực tiếp vào nhiều copies. Cần một owner phát intents, một cơ chế nhận kết quả và reducer/port có guard.

### 16.1. NgRx Effect minh họa đường Reload

~~~ts
import { HttpClient } from '@angular/common/http';
import { Injectable, inject } from '@angular/core';
import { Actions, createEffect, ofType } from '@ngrx/effects';
import { concatLatestFrom } from '@ngrx/operators';
import { Store } from '@ngrx/store';
import {
  catchError, concat, filter, map, of,
  switchMap, takeUntil
} from 'rxjs';

@Injectable({ providedIn: 'root' })
export class WorkItemsApi {
  private readonly http = inject(HttpClient);

  listForTenant(tenantId: string) {
    return this.http.get<readonly WorkItem[]>(
      '/api/tenants/' +
      encodeURIComponent(tenantId) +
      '/work-items'
    );
  }
}

@Injectable({ providedIn: 'root' })
export class WorkItemsRequestIds {
  private sequence = 0;

  next(): string {
    this.sequence += 1;
    return 'WI-' + this.sequence;
  }
}

@Injectable()
export class WorkItemsEffects {
  private readonly actions$ = inject(Actions);
  private readonly store = inject(Store);
  private readonly api = inject(WorkItemsApi);
  private readonly ids = inject(WorkItemsRequestIds);

  readonly reload$ = createEffect(() =>
    this.actions$.pipe(
      ofType(workItemsReloadRequested),
      concatLatestFrom(() => this.store.select(selectWorkItemsState)),
      filter(([, state]) => state.tenantId !== null),
      switchMap(([, state]) => {
        const tenantId = state.tenantId!;
        const requestId = this.ids.next();

        return concat(
          of(workItemsLoadStarted({ tenantId, requestId })),
          this.api.listForTenant(tenantId).pipe(
            // Stop waiting for T1 when auth scope switches to T2.
            takeUntil(this.actions$.pipe(
              ofType(tenantActivated),
              filter(action => action.tenantId !== tenantId)
            )),
            map(items => workItemsLoadSucceeded({
              tenantId, requestId, items
            })),
            catchError(() => of(workItemsLoadFailed({
              tenantId,
              requestId,
              message: 'Không thể tải danh sách.'
            })))
          )
        );
      })
    )
  );
}
~~~

**Giới hạn của ví dụ:** `switchMap` dành cho một danh sách active. Với nhiều panes/queries độc lập cần coordinator per key. `WorkItemsRequestIds` chỉ minh họa correlation trong một runtime; production có thể cần IDs globally unique/session-scoped. `HttpClient.get<T>` chỉ áp type, chưa validate JSON; schema/scope/revision phải được kiểm tại boundary. `tenantActivated(T2)` dừng inner T1, reducer vẫn cần guard stale event từ push/polling. `LoadStarted` được emit trước result, reducer phải ghi `activeRequestId` để xác nhận result.

### 16.2. Không đặt `catchError` ngoài toàn bộ Effects stream

~~~ts
// Anti-pattern: một HTTP error có thể làm outer stream complete.
this.actions$.pipe(
  ofType(workItemsReloadRequested),
  switchMap(() => this.api.listForTenant('T2')),
  catchError(() => of(workItemsLoadFailed({
    tenantId: 'T2',
    requestId: 'x',
    message: 'Lỗi'
  })))
);
~~~

Ở mẫu đúng, `catchError` nằm trong **inner request** để một lỗi HTTP không làm whole actions stream chết. ADR ghi chính sách phục hồi và test phải thử **Reload lỗi rồi Reload thành công**.

### 16.3. Hủy GET không phải thất bại nghiệp vụ

Khi `switchMap` unsubscribe GET T1 để bắt đầu T2, không cần phát `LoadFailed(T1)` chỉ vì cancel. HTTP error thật, cancellation do intent mới và scope revoked là ba sự kiện khác nhau. Với write command chưa có ack, có thể cần `unconfirmed` và server reconciliation.

### 16.4. Tiêu chí tiếp tục giản lược sau khi có owner rõ

1. Xóa HTTP call trong component nếu trùng canonical Effect.
2. Xóa legacy `BehaviorSubject` mirror chỉ khi không còn consumer write.
3. Giữ filter/sort local Signals vì không ảnh hưởng server truth.
4. Không thêm Signal effect khác copy result từ service về Store.
5. Kiểm P41→P42, T1→T2, GET rev7 về sau push rev9 trước khi xác nhận gate.

## 17. Migration theo các lát cắt dọc

### 17.1. Vì sao “big bang rewrite” khó xác minh?

Nếu một PR vừa thay state owner, routing, HTTP retry, auth scope, template và backend API, khi bug xuất hiện khó biết thay đổi nào gây ra. Mỗi lát cắt nên giữ **một behavior contract** có thể kiểm và rollback.

| Giai đoạn | Mục tiêu | Không làm | Bằng chứng chuyển tiếp |
| --- | --- | --- | --- |
| M0 — Inventory | Map readers/writers/invariants | Không sửa state | Owner map + baseline tests |
| M1 — Consumer seam | UI đọc port ổn định | Không tạo writable mirror mới | Port contract tests |
| M2 — UI-only localize | Filter/sort/expanded chuyển Signals | Không đổi entity owner | DOM/computed tests |
| M3 — Canonicalize | Validated events vào một NgRx owner | Không dual-write cũ/mới | Reducer/Effect/HTTP traces |
| M4 — Pilot | Strategy mới cho cohort nhỏ | Không drop observability | Rates/latency/guardrails |
| M5 — Delete | Xóa mirror, sync effects, dead providers | Không giữ adapter “phòng hờ” | No references + regression |
| M6 — Verify/record | ADR Verified hoặc Superseded | Không tự đóng pending risks | Evidence links + owner review |

### 17.2. Giữ behavior contract khi thay internals

~~~text
Input: activateTenant / selectItem / reload
Output: same WorkItemsVm semantics
Error: same user-visible policy
Scope: no cross-tenant data
Cancellation: latest item request contract
~~~

Sau khi consumer contract ổn, mới đổi owner hoặc xóa mirror. Nếu chủ ý đổi UX loading/error, ghi một decision/test acceptance riêng.

### 17.3. Mỗi giai đoạn chỉ một authoritative writer

~~~mermaid
flowchart LR
  INPUT["HTTP / push / poll"] --> VALIDATE["Schema, scope, revision admission"]
  VALIDATE --> OWNER["One canonical entity owner"]
  OWNER --> SELECT["Selectors / computed"]
  SELECT --> PORT["Read-only WorkItemsPort VM"]
  PORT --> UI["Angular UI"]
  UI --> INTENT["Intents"]
  INTENT --> EFFECT["RxJS / NgRx coordination"]
  EFFECT --> INPUT
~~~

Đây là cycle **theo business events** (user intent → server → accepted state), không phải vòng mirror effect `A.set(B())` và `B.set(A())`. Mỗi cạnh cần owner và event semantics rõ.

### 17.4. Migration theo tenant/route có thể tạo hai runtime strategies

Nếu một số users chạy legacy implementation và số khác chạy mới, cần:

- Hai implementations **không cùng ghi canonical state trong một session** nếu semantics khác nhau.
- Gán strategy nhất quán; đổi strategy phải reset/rehydrate theo scope.
- Cohort routing không làm lẫn users qua navigation.
- Telemetry có build/strategy/cohort tags.
- Flag deletion chỉ xảy ra sau rollback window được review.

### 17.5. Feature flag không phải rollback nếu code cũ đã bị xóa

Rollback chỉ hoạt động nếu legacy implementation còn tương thích, có dữ liệu cần thiết và **không vi phạm security guardrail**. Khi code đã xóa, rollback có thể phải dùng deploy rollback tương thích backend schema. ADR phải nêu **điểm không còn rollback nhanh** và điều kiện trước khi bước qua.

## 18. Rollout, rollback và shadow mode không được nhân đôi writes

### 18.1. Rollout theo bằng chứng

Một staged pilot giả định:

~~~text
Stage 0: internal test accounts, contract/regression suite.
Stage 1: small eligible cohort, enhanced instrumentation.
Stage 2: wider cohort khi gate G3 xanh.
Stage 3: all eligible users; quan sát ít nhất một release window.
Stage 4: delete legacy adapters/flag after safe rollback window.
~~~

Tỉ lệ phần trăm phải được team chọn theo traffic/risk; không có quy tắc “5% rồi 50%” mặc định an toàn. Tính năng xử lý dữ liệu nhạy cảm có thể cần dedicated staging và security review trước pilot.

### 18.2. Rollback không được hồi sinh dữ liệu tenant cũ

Khi điều kiện dừng xuất hiện:

1. Dừng nhận new intents theo strategy lỗi.
2. Gắn state hiện hành với scope/session và clear cache không còn đáng tin.
3. Chuyển adapter hoặc deploy an toàn theo runbook.
4. Re-fetch canonical data nếu cần.
5. Đối soát write operations `unconfirmed` với backend, không replay mù.
6. Ghi incident/evidence vào ADR; không gắn nhãn Verified.

Rollback làm app hiển thị lại cached T1 trong T2 là **rollback không an toàn**, dù feature flag đã tắt.

### 18.3. Shadow mode chỉ so output, không gọi server writes

~~~ts
interface ShadowDiff {
  strategyA: 'legacy';
  strategyB: 'canonical';
  tenantKeyHash: string; // Không log raw tenant ID nếu policy cấm.
  sameVisibleIds: boolean;
  sameSelection: boolean;
  sameLoadStatus: boolean;
}
~~~

Nếu shadow adapter cũng gọi GET, traffic có thể tăng; nếu shadow adapter gọi POST thì có thể tạo side effects trùng. ADR cần kiểm **chi phí shadow mode**, sampling/concurrency cap và deletion criteria.

### 18.4. Kill switch đặt ở composition root

Một kill switch cho UI strategy khác với kill switch chặn HTTP reload hoặc disable write commands. Nên chọn tại feature/composition boundary và ghi rõ:

~~~text
Toggle scope: feature route, session-sticky
Allowed switch: route activation / safe reinitialization
State on switch: clear/re-fetch by tenant
Never dual-subscribe to two implementations with write effects
Operator: release owner/on-call runbook
Rollback: hard guardrail violation or sustained budget breach
~~~

Không rải feature flag vào hàng chục components rồi để chúng chọn strategies khác nhau trong cùng session.

## 19. Sau rollback, ADR phải ghi điều đã học

### 19.1. Không sửa lịch sử để làm pilot “có vẻ thành công”

Một ví dụ decision log sau thử nghiệm lỗi:

~~~text
Trial observation (illustrative):
  Shadow comparison found cross-scope cache-key collision.
  Rollout stopped; impact not confirmed without investigation.
  Corrective action: tenant scope in cache key; purge on auth change.
  Status: IMPLEMENTING, not VERIFIED.

Next review:
  Repeat auth scope tests and staged pilot.
~~~

Đây chỉ là format minh họa, không phải sự kiện có thật. Phải ghi rõ điều **đã xác minh**, điều chưa biết, mitigation và người chịu trách nhiệm.

### 19.2. Decision log tránh chuyển stack theo trào lưu

Không có log, team có thể lặp:

~~~text
NgRx -> service vì ít boilerplate
service -> NgRx vì cần action trace
NgRx -> SignalStore vì API mới
SignalStore -> service vì muốn prototype nhanh
~~~

Mỗi lần chuyển có thể hợp lý nếu business requirements đổi, nhưng nếu không lưu reason/measure/review trigger, team dễ tích lũy migration debt mà ownership vẫn không rõ.

### 19.3. Hành động sau một quyết định bị phủ định

Nếu pilot mới chứng minh lựa chọn A không phù hợp:

1. Ghi evidence khiến giả định cũ sai.
2. Chuyển ADR sang `SUPERSEDED`/`REJECTED` theo quy ước.
3. Dẫn tới ADR mới với options được cập nhật.
4. Đóng/xóa code thử nghiệm không còn an toàn.
5. Không để cả hai implementations chạy song song mãi để “tránh quyết định”.

### 19.4. Hướng đi sau rollback đôi khi là đơn giản hơn, không phải phức tạp hơn

Ví dụ, nếu Cache X không cô lập tenant, giải pháp có thể là **xóa cache X** và dùng Store canonical đã có, chứ không nhất thiết xây một Cache Y còn nhiều knobs hơn. “Sửa bug” cũng là cơ hội giảm số owner và số con đường invalidation.

## 20. Test strategy: từ ADR invariant tới kiểm thử có thể lặp lại

### 20.1. Tách độ tin cậy theo cấp test

| Trách nhiệm | Test boundary | Điều chứng minh | Điều không chứng minh |
| --- | --- | --- | --- |
| Filter/sort derived | Signals/computed unit | Local UI projection đúng | Backend/scope auth |
| `WorkItemsPort` consumer | Component + typed fake | Template và intents đúng contract | NgRx actions/reducer |
| Port adapter | MockStore + spy dispatch | Mapping selector/command đúng | Reducer/Effect chạy thật |
| Revision/scope admission | Pure reducer tests | Stale event bị từ chối | HTTP client hủy |
| Request ordering/cancel | RxJS TestScheduler | Inner subscriptions đúng lifetime | Backend rolled back |
| NgRx Effect orchestration | MockActions/MockStore/fake API | Action→API→result đúng | Real Store wiring |
| Feature integration | Real Store/Effects + HttpTestingController | Action/reducer/HTTP/UI đúng | Server response thật |
| Production observability | Cohort dashboard/alerts | Budget, incidents theo định nghĩa | Zero bugs tuyệt đối |
| Backend contract/security | Server integration/security tests | Idempotency/authorization | Angular template render |

Một quyết định đơn giản hóa tốt **không phải** có nhiều test nhất, mà có test trực tiếp chứng minh những ràng buộc **nó đang thay đổi**. Khi xóa mirror, cần đặc biệt test rằng external updates từ push/polling vẫn tới mọi consumer.

### 20.2. Test reducer loại wrong-tenant response

~~~ts
import { workItemsReducer } from './work-items.reducer';

it('không nhận response của T1 sau khi chuyển sang T2', () => {
  let state = workItemsReducer(
    initialWorkItemsState,
    tenantActivated({ tenantId: 'T1' })
  );

  state = workItemsReducer(state, workItemsLoadStarted({
    tenantId: 'T1',
    requestId: 'R1'
  }));

  state = workItemsReducer(
    state,
    tenantActivated({ tenantId: 'T2' })
  );

  const afterStale = workItemsReducer(
    state,
    workItemsLoadSucceeded({
      tenantId: 'T1',
      requestId: 'R1',
      items: [{
        id: 'W42',
        tenantId: 'T1',
        title: 'Dữ liệu T1',
        status: 'open',
        revision: 7,
        updatedAtIso: '2026-05-01T00:00:00Z'
      }]
    })
  );

  expect(afterStale).toBe(state);
  expect(afterStale.tenantId).toBe('T2');
  expect(Object.keys(afterStale.entities)).toEqual([]);
});
~~~

Không có TestBed ở đây, vì reducer là một pure state transition. Kết quả state bằng reference cũ khi action bị từ chối là một optimization thường có ích, nhưng assertion business quan trọng là **không rò entity T1**.

### 20.3. Test revision không đi lùi

~~~ts
it('không overwrite W42 revision 9 bằng revision 7', () => {
  const newer: WorkItem = {
    id: 'W42',
    tenantId: 'T2',
    title: 'Mới',
    status: 'done',
    revision: 9,
    updatedAtIso: '2026-05-03T10:00:00Z'
  };
  const older: WorkItem = {
    ...newer,
    title: 'Cũ',
    status: 'open',
    revision: 7
  };

  const current: WorkItemsState = {
    tenantId: 'T2',
    entities: { W42: newer },
    selectedId: 'W42',
    activeRequestId: 'R2',
    loading: true,
    error: null
  };

  const after = workItemsReducer(
    current,
    workItemsLoadSucceeded({
      tenantId: 'T2',
      requestId: 'R2',
      items: [older]
    })
  );

  expect(after.entities['W42']).toEqual(newer);
  expect(after.loading).toBeFalse();
  expect(after.activeRequestId).toBeNull();
});
~~~

Một GET có response hợp lệ nhưng cũ vẫn được dùng để kết thúc trạng thái `loading` của request hiện hành; **entity canonical** không bị hạ revision. Với full snapshots/pagination/tombstones, còn cần rule để tránh giữ những entities server đã xóa.

### 20.4. Integration test GET cũ bị hủy khi Reload mới xuất hiện

~~~ts
import { provideHttpClient } from '@angular/common/http';
import {
  HttpTestingController,
  provideHttpClientTesting
} from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import { provideEffects } from '@ngrx/effects';
import { provideStore, Store } from '@ngrx/store';

it('reload lần sau hủy GET cũ và cập nhật một Store', () => {
  TestBed.configureTestingModule({
    providers: [
      provideHttpClient(),
      provideHttpClientTesting(),
      provideStore({ workItems: workItemsReducer }),
      provideEffects(WorkItemsEffects)
    ]
  });

  const store = TestBed.inject(Store);
  const http = TestBed.inject(HttpTestingController);

  store.dispatch(tenantActivated({ tenantId: 'T2' }));
  store.dispatch(workItemsReloadRequested());
  const oldGet = http.expectOne(
    '/api/tenants/T2/work-items'
  );

  store.dispatch(workItemsReloadRequested());
  const newGet = http.expectOne(
    '/api/tenants/T2/work-items'
  );
  expect(oldGet.cancelled).toBeTrue();

  newGet.flush([{
    id: 'W42',
    tenantId: 'T2',
    title: 'Mới',
    status: 'open',
    revision: 9,
    updatedAtIso: '2026-05-03T10:00:00Z'
  }]);

  const vm = store.selectSignal(selectWorkItemsVm)();
  expect(vm.tenantId).toBe('T2');
  expect(vm.visibleItems.map(x => x.id)).toEqual(['W42']);
  http.verify({ ignoreCancelled: true });
});
~~~

Test dùng **real NgRx Store/reducer/Effects** và Angular HTTP test backend. `oldGet.cancelled` đo đúng cancellation client; `http.verify({ignoreCancelled:true})` bỏ qua canceled requests đã matched. Test không tự chứng minh backend server dừng xử lý HTTP; nếu cần, phải có contract khác.

### 20.5. Test error recovery sau lỗi HTTP

~~~ts
// Dùng lại test setup real Store/Effects/HTTP ở trên.
store.dispatch(tenantActivated({ tenantId: 'T2' }));
store.dispatch(workItemsReloadRequested());

http.expectOne('/api/tenants/T2/work-items').flush(
  { error: 'Unavailable' },
  { status: 503, statusText: 'Service Unavailable' }
);
expect(store.selectSignal(selectWorkItemsVm)().status).toBe('error');

store.dispatch(workItemsReloadRequested());
http.expectOne('/api/tenants/T2/work-items').flush([]);
expect(store.selectSignal(selectWorkItemsVm)().status).toBe('ready');
http.verify();
~~~

Đây là **test fragment** có sẵn `store/http` từ setup. Nó kiểm một lỗi inner GET không làm whole NgRx Effect stream chết; không dùng một MockStore selector override success để tuyên bố reducer/Effect đã recover.

### 20.6. Một vấn đề cần nhận diện: tenantActivated cùng tenant

Trong reducer ví dụ, `tenantActivated(T2)` lần nữa không reset Store. Effect `takeUntil` chỉ hủy GET T2 khi action mang tenant **khác T2**, phù hợp với policy không hủy bởi duplicate activation. Nếu product yêu cầu refresh khi re-auth cùng tenant nhưng khác user/session, `tenantId` không đủ làm scope key; ADR phải đổi sang **authSessionId/scopeEpoch** và tests tương ứng.

### 20.7. Test deletion thực sự

Trước khi xóa mirror, một kiểm thử hiện tại có thể vẫn dùng compatibility facade và pass. Sau khi xóa:

- Không còn dependency injection provider cho cache mirror.
- Không còn path `.next(entityMap)` ngoài canonical owner.
- Không còn RxJS subscription sync hai chiều.
- Component/route tests vẫn render khi push/polling update Store.
- Build/test suite không tham chiếu dead types hoặc selectors.
- Feature flag/telemetry không còn nhánh legacy.

**Không chấp nhận `Verified` chỉ vì test passing trước khi legacy code bị xóa**. Deletion là một bước functional riêng, cần kiểm lại.

## 21. Nơi đặt observability và diagnostics

### 21.1. Ghi event semantics, không ghi object dump

Một event telemetry tối thiểu:

~~~ts
interface WorkItemsTelemetry {
  kind:
    | 'request-start'
    | 'request-cancel'
    | 'request-success'
    | 'request-error'
    | 'stale-result-rejected'
    | 'scope-change';
  strategy: 'legacy' | 'canonical';
  scopeKeyHash: string;
  requestKeyHash?: string;
  buildId: string;
  elapsedMs?: number;
}
~~~

Không gửi raw WorkItem title, full URL chứa user IDs, tenant secrets hoặc access token vào diagnostics. Quy định retention, access và sampling theo privacy/security policy.

### 21.2. Đừng tăng thêm một data owner bằng telemetry

Telemetry nhận **sự kiện quan sát**, không được ghi ngược EntityState để “sửa” giá trị sau khi phát hiện bug. Một metrics service không nên là một cache thứ hai có quyền quyết định WorkItem đúng/sai.

### 21.3. Trace correlation quan trọng khi xóa sync layers

Một event chain:

~~~text
TenantActivated T2
ReloadRequested
LoadStarted request R2
HTTP GET accepted
WorkItemsLoadSucceeded R2
Reducer accepted rev9
WorkItemsVm ready
UI rendered
~~~

Khi có `stale-result-rejected`, log lý do redacted:

~~~text
reason: wrong-scope | wrong-request | stale-revision |
        tombstoned | invalid-payload
~~~

Như vậy reviewer có thể biết **reducer bảo vệ đúng** hay data cũ đang thường xuyên bị producer gửi tới, mà không cần giữ hai caches để so sánh mãi.

### 21.4. NgRx DevTools không thay observability production

Action timeline giúp debug development, nhưng production metrics cần privacy control, sampling, performance budget và alerts. Nếu chuyển sang Signals service, có thể cần diagnostics riêng tương đương; nếu vẫn giữ NgRx, không mặc định DevTools tự cung cấp cross-tenant security audit.

### 21.5. Thiết lập SLO và quyết định với dữ kiện bị thiếu

Nếu pilot không đủ eligible sessions hoặc mất telemetry:

~~~text
Decision: INCONCLUSIVE
Action: extend/evaluate instrumentation, not mark VERIFIED
Security: hard guardrails remain in force
Deletion: blocked until evidence adequate
~~~

Không diễn giải “không có lỗi được báo” thành “không có lỗi xảy ra” khi visibility thấp.

## 22. Scorecard hỗ trợ quyết định, không thay thế judgment

### 22.1. Thứ tự đánh giá đúng

Một quyết định kiến trúc có thể dùng scoring để giảm cảm tính khi so nhiều options, nhưng phải theo thứ tự:

1. **Loại phương án không đạt hard guardrails** (scope/auth/revision/write safety).
2. **Công bố tiêu chí và trọng số** trước khi gán điểm.
3. **Gán điểm với evidence và uncertainty**, không chấm “cảm thấy sạch”.
4. **Thử một lát cắt nhỏ** và cập nhật điểm bằng kết quả thật.
5. **Lưu rationale/decision**, không chỉ tổng điểm.

### 22.2. Bảng điểm giả định

Giả sử các options ở mục 8 đều đạt hard guardrails ở design level; chấm thang 1–5, điểm cao tốt hơn:

| Tiêu chí | Trọng số | A: Giữ mirror | B: NgRx canonical + Signals UI | C: Signals service canonical | D: Server-state cache |
| --- | ---: | ---: | ---: | ---: | ---: |
| Ownership clarity | 30% | 1 | 5 | 3 | 4 |
| Async coordination | 25% | 2 | 5 | 3 | 4 |
| Migration/rollback cost | 15% | 5 | 4 | 2 | 2 |
| Testability | 15% | 2 | 4 | 3 | 3 |
| Operational observability | 15% | 2 | 4 | 3 | 4 |

Tính theo:

\[
S=0.30O+0.25C+0.15M+0.15T+0.15R
\]

Kết quả từ các điểm giả định:

| Option | Cách tính | Điểm |
| --- | --- | ---: |
| A | 0.30×1 + 0.25×2 + 0.15×5 + 0.15×2 + 0.15×2 | 2.15 |
| B | 0.30×5 + 0.25×5 + 0.15×4 + 0.15×4 + 0.15×4 | 4.55 |
| C | 0.30×3 + 0.25×3 + 0.15×2 + 0.15×3 + 0.15×3 | 2.85 |
| D | 0.30×4 + 0.25×4 + 0.15×2 + 0.15×3 + 0.15×4 | 3.55 |

Trong giả định này **B xếp đầu**, nhưng chỉ là input cho thảo luận, **không phải kết quả benchmark**. Nếu tenant isolation của B không đạt, B bị loại dù điểm 4.55. Nếu feature không còn nhiều routes/push producers, scores Ownership/Coordination của C có thể đổi, khiến quyết định khác hợp lý.

### 22.3. Đừng dùng weighted scoring để che security failure

Sai:

> “B có điểm 4.55/5, nên chấp nhận 1 lỗi cross-tenant.”

Đúng:

> “Một confirmed cross-tenant exposure vi phạm hard guardrail. Dừng rollout, điều tra, khắc phục và xác minh lại; scoring không có quyền miễn trừ.”

### 22.4. Ghi uncertainty của các điểm

Có thể đánh dấu:

~~~text
Ownership clarity: high confidence — completed inventory
Async coordination: medium — unit traces pass, pilot pending
Migration cost: low confidence — unknown legacy consumers
Testability: medium — regression suite baseline measured
Observability: low — dashboard not yet instrumented
~~~

Không dùng “4/5” với độ chính xác giả khi chưa biết số consumer còn phụ thuộc legacy facade. Ngưỡng, ownership, score và risk phải được review cùng nhau.

### 22.5. Khi nào điểm số không cần thiết?

Nếu chỉ có hai options và một option rõ ràng vi phạm requirement, một bảng 20 metric là quá mức. ADR ngắn với:

~~~text
Problem → Options → Decision → Risks → Evidence → Review trigger
~~~

đã đủ. Mục tiêu của documentation là **giảm chi phí ra quyết định lần sau**, không tăng thủ tục vô ích.

## 23. Ba ca thực tế giả định: chọn cách giản lược khác nhau

### 23.1. Case A — Modal filter UI độc lập, không cần NgRx

**Giả định:** Một modal chỉ lọc 200 WorkItems đã có trong input `readonly WorkItem[]`. Filter và sort không tồn tại ngoài modal, không có HTTP/push, không phải URL state.

**Phương án đơn giản:** dùng `signal` cho filter/sort và `computed` cho visible list; không tạo NgRx feature slice, không cần RxJS Subject để giữ filter. ADR có thể ngắn:

~~~text
Decision: local Signals, computed projection
Scope: one modal component
Guardrail: never mutate input collection
Acceptance: same filter/sort semantics, rerender tests
Review trigger: need deep-link/sharing across routes
~~~

**Tiêu chí dừng:** không còn duplicated writable filter state, tests xanh, không phát sinh global dependency. Không cần tìm cách đưa RxJS/NgRx vào chỉ để “đồng nhất” toàn bộ ứng dụng.

### 23.2. Case B — Cross-route entities từ HTTP/push/polling

**Giả định:** WorkItems được list/detail/dashboard dùng đồng thời; server push rev10 có thể đến trước GET rev8; tenant switch xảy ra giữa chừng.

**Phương án hợp lý theo bối cảnh hiện có:** giữ canonical NgRx EntityState và các guards; chuyển UI-only fields sang Signals; xóa `BehaviorSubject` mirror. ADR phải mạnh về reducer admission, scope/auth, version, tombstones và integration tests.

~~~text
Decision: one canonical NgRx owner per tenant scope
Async policy: per request/pane identity, validated server results
Guardrails: wrong-scope reject, revision monotonic
Acceptance: reduced mirrored writers, request cancellation,
            no measured UX regression
Deletion: old mirror and dual-sync subscriptions removed
~~~

Đây là trường hợp **dùng phối hợp** NgRx, RxJS, Signals nhưng vẫn đơn giản hơn hiện trạng nhiều owners.

### 23.3. Case C — Server query cache là thứ team đang tự xây lại

**Giả định:** Một feature chỉ có GET read-only theo filter và cursor; không có shared client mutation/reducer business transitions. Team đang tự viết HTTP cache, TTL, stale/revalidate, cancellation và query-key isolation.

**Lựa chọn đáng đánh giá:** dùng một công cụ server-state/query cache có Angular integration đáng tin và đáp ứng tenant-scoped query keys, invalidation, SSR/hydration, cancellation semantics. Lúc đó một phần custom NgRx/Signals service có thể được loại bỏ.

**Nhưng** lựa chọn này chỉ hợp lệ nếu thư viện đang dùng đáp ứng yêu cầu phiên bản/license, privacy, invalidation và operability. ADR phải ghi công cụ cụ thể sau khi đã kiểm chứng, không hứa “thư viện query nào cũng giải quyết được”.

~~~text
Decision question: build own cache vs supported query-cache library
Proof: behavior parity, tenant-scoped keys, SSR compatibility,
       cache invalidation and cancellation tests
Trade-off: new dependency and operational model
Review trigger: write workflows / offline semantics added
~~~

### 23.4. Bài học chung từ ba ca

| Case | Nơi complexity thật nằm | Công cụ phục vụ | Điều cần xóa |
| --- | --- | --- | --- |
| A | Local derived UI | Signals/computed | Subject/Store state dư |
| B | Shared authoritative entities và async producers | NgRx + RxJS + local Signals | Writable mirrors/dual-sync |
| C | Server-state caching/invalidation | Query/cache tool nếu đạt requirements | Cache framework tự quản không cần |

Một “architecture standard” chỉ quy định **một công cụ cho mọi state** dễ khiến case A/B/C đều phải chịu complexity không cần thiết. ADR nên ghi **tiêu chí chọn công cụ**, không áp khẩu hiệu.

### 23.5. Những điều nên được quyết định **trước** việc đổi thư viện

1. Fact nào server-authoritative, fact nào user/UI-authoritative?
2. Cần global share qua routes hay local scope?
3. Concurrency policy với mỗi business intent?
4. Cần giữ mọi event hay chỉ latest snapshot?
5. Khi route/logout/tenant switch, cancellation và cache invalidation ra sao?
6. Cần optimistic writes/offline/SSR/telemetry đến mức nào?
7. Đường rollback và chi phí xóa old owner là gì?

Nếu chưa trả lời, so sánh syntax Signals/NgRx thường dẫn đến quyết định sai trọng tâm.

## 24. Bài tập thực hành

Mỗi bài dưới đây là **một tình huống độc lập**, không cộng dồn số liệu giữa các bài. Khi một số đo được gọi là “giả định”, đó là dữ kiện bài tập, không phải báo cáo về một codebase thật. Tách **đề bài** khỏi đáp án ở mục 25 và thử tự giải trước.

### 24.1. Bài A — Tìm owners và derived state

Một màn hình Work Items có:

~~~text
1. NgRx EntityState lưu WorkItem(id, tenantId, revision).
2. WorkItemsFacade BehaviorSubject giữ thêm cùng entities.
3. Component signal<WorkItem|null> giữ selected item copy.
4. Component signal<Filter> giữ filter.
5. computed visibleItems đọc canonical items và filter.
6. HTTP GET, WebSocket push và polling cùng phát server results.
~~~

**Yêu cầu:**

1. Có bao nhiêu nơi **có quyền ghi độc lập** vào cùng entity/selected copy?
2. Fact nào nên có authoritative owner và fact nào là local/derived?
3. Phương án đơn giản hóa ít rủi ro nhất là gì?
4. Cần ít nhất ba integration/unit tests nào trước khi xóa mirror?
5. Nếu trong lúc chuyển một bridge chỉ đọc còn tồn tại, đó có phải owner thứ hai không?

### 24.2. Bài B — Viết một ADR ngắn nhưng có điều kiện xóa

Team đã đồng ý đưa filter/sort của một route khỏi global NgRx và dùng component Signals. Filter/sort **không** được share qua route, không phải query parameters, và không lưu trên server. Có 6 components đọc global filter selector, sau đợt đầu đã chuyển 4 components.

**Yêu cầu:** viết ADR 8–12 dòng có Question, Scope, Decision, Options, Rationale, Guardrail, Acceptance, Deletion gate, Review trigger. Có được xóa global filter slice ngay bây giờ không? Vì sao?

### 24.3. Bài C — Chấm scorecard, không nhầm hard constraints

Theo bảng ở mục 22, dùng trọng số:

~~~text
Ownership: 30%
Coordination: 25%
Migration cost: 15%
Testability: 15%
Observability: 15%
~~~

Điểm:

~~~text
A = [1, 2, 5, 2, 2]
B = [5, 5, 4, 4, 4]
C = [3, 3, 2, 3, 3]
D = [4, 4, 2, 3, 4]
~~~

**Yêu cầu:** tính điểm A, B, C, D; xếp hạng. Giả sử pilot của B phát hiện một confirmed tenant exposure, trong khi D đã được security review chấp nhận và đạt các guardrails; còn được chọn B không? Nếu thiếu bằng chứng về chi phí migration của D, nên ghi như thế nào?

### 24.4. Bài D — Rate đạt, performance không đạt

Hai giai đoạn giả định **cùng định nghĩa metric và cohort**:

| Giai đoạn | Confirmed stale views | Eligible sessions | p95 details ready |
| --- | ---: | ---: | ---: |
| Baseline | 24 | 30.000 | 265 ms |
| Pilot | 9 | 45.000 | 312 ms |

Acceptance rules: stale-view rate ≤ 2/10.000 sessions; cần ≥ 40.000 pilot sessions; p95 ≤ 300 ms; không có hard-guardrail violations.

**Yêu cầu:** tính stale-view rate trước/sau và mức giảm tương đối. Pilot đạt điều kiện rate và sample không? Có được đánh dấu Verified không? Cần điều tra gì trước khi tiếp tục rollout?

### 24.5. Bài E — Một sự cố nghiêm trọng dù metric tổng đẹp

Giả định pilot có 100.000 eligible sessions và stale-view rate chỉ 0,3/10.000. Tuy nhiên, một trace đã **xác nhận** item thuộc tenant T1 được hiển thị cho user trong T2 sau logout/login, do legacy cache key chỉ chứa URL.

**Yêu cầu:** có được chấp nhận pilot nhờ rate thấp không? Stop/rollback có thứ tự hành động nào? Vì sao chỉ đổi sang old feature strategy mà không purge cache có thể vẫn sai? Evidence nào cần đưa vào ADR?

### 24.6. Bài F — Port và double-write

Code sau được đề xuất để migrage:

~~~ts
// Anti-pattern đề bài:
effect(() => legacyStore.set(newStoreItems()));
effect(() => newStoreItems.set(legacyStore()));
~~~

**Yêu cầu:** chỉ ra rủi ro, phân biệt port read-only với writable mirror, viết một interface nhỏ để component chỉ đọc ViewModel và phát `reload/select` intents. Nếu implementation được chọn là NgRx, port adapter có cần giữ `BehaviorSubject<WorkItem[]>` có thể ghi không?

### 24.7. Bài G — Chưa thể xóa compatibility bridge

Một bridge read-only phục vụ 5 consumers legacy. Sau hai PR đã chuyển được 3 consumers sang port mới. Một test UI đã pass, nhưng chưa có HttpTestingController test hủy old GET và chưa chạy scope-switch regression. Team muốn xóa bridge và gắn ADR là Verified.

**Yêu cầu:** có được xóa ngay không? Liệt kê các gate chưa đạt, evidence cần có, và sequence công việc tối thiểu để vừa hoàn tất migration vừa tránh nợ chuyển tiếp.

### 24.8. Bài H — Revision và request ID không thể bỏ khi đơn giản hóa

Trạng thái current trong T2:

~~~text
Entity W42: revision 9, status done.
Active detail request: R2 for W42.
Scope: T2.
~~~

Các events lần lượt:

~~~text
E1: GET result R1 / T2 / W42 revision 10.
E2: GET result R2 / T2 / W42 revision 7.
E3: Push event T1 / W42 revision 12.
E4: Push event T2 / W42 revision 11.
~~~

**Yêu cầu:** giả sử reducer chỉ nhận GET result đúng current request, chỉ nhận push từ current scope và chỉ tăng revision: từng event có được nhận không? State cuối W42 revision bao nhiêu? Nếu bỏ request ID để “giảm boilerplate”, rủi ro nào xuất hiện?

### 24.9. Bài I — Timeout POST không có nghĩa rollback

User gửi lệnh “Duyệt yêu cầu” có operationId `OP-51` và expectedRevision=8. Backend có thể đã commit revision 9, nhưng client timeout trước khi nhận acknowledgement. Component vừa bị destroy.

**Yêu cầu:** có thể dùng `switchMap` và `unsubscribe` để bảo đảm server chưa commit không? Nên ghi trạng thái nào? Tối thiểu cần backend contract/API gì để đối soát, chống duplicate retry và tôn trọng revision? Owner của workflow này nên là component hay service/server bền hơn?

### 24.10. Bài J — Viết tiêu chí “khi nào dừng đơn giản hóa”

Một feature đã có:

~~~text
- Một canonical entity owner per tenant.
- Một current-request policy cho GET details.
- Local UI filter/sort chỉ dùng Signals.
- Không có BehaviorSubject mirror hoặc sync hai chiều.
- Reducer chặn wrong-scope/stale-revision.
- Tests unit/integration, pilot metrics trong budget.
- Không còn compatibility adapters/flags.
~~~

Nhưng team muốn xóa NgRx hoàn toàn để code “thuần Signals”. Không có yêu cầu business mới và không có bằng chứng performance hiện tại kém.

**Yêu cầu:** nên chấp nhận dự án migration mới ngay không? Viết tiêu chí đủ cụ thể để **dừng** và các review triggers để sau này có thể xem lại. Nếu yêu cầu mới là offline edits trong nhiều tabs, điều nào phải được bổ sung trước khi thay architecture?

## 25. Lời giải và tự đối chiếu

### 25.1. Đáp án bài A — Ba bản có thể ghi chưa chắc ba fact khác nhau

1. **Entity canonical** bị giữ bởi NgRx EntityState và một writable `BehaviorSubject` trong facade — ít nhất **hai nơi có thể quyết định cùng một entity snapshot**. Selected item copy trong component là một **bản thứ ba** có thể bị ghi độc lập của một WorkItem, dù scope của nó chỉ là một selected entity. Tính số owner theo **fact/authority**, không chỉ đếm structures.
2. Entity/revision/tenant thuộc server-authoritative snapshot với một client owner; filter thuộc UI-local Signal; selected item nên là projection từ selection ID + canonical entities; `visibleItems` là derived `computed`/selector.
3. Giữ NgRx EntityState là owner tạm phù hợp nếu nhiều producers/routes đang dùng nó; biến facade thành read-only adapter và bỏ writable mirror; dùng Signals cho UI-only state. Không cần rewrite toàn bộ NgRx sang Signals ngay.
4. Tests: (i) reducer reject wrong scope; (ii) revision rev9 không bị GET rev7 overwrite; (iii) UI nhận push/update qua canonical selector sau xóa mirror; (iv) HTTP stale GET bị canceled theo request identity; (v) logout/tenant switch clear data.
5. Bridge **read-only** chỉ project Store values không là owner thứ hai vì không tự ghi entity canonical. Nhưng bridge vẫn là **migration debt** có owner/deletion gate.

**Tiêu chí kiểm chứng:** không còn legacy `subject.next(entities)` có quyền ghi; mọi accepted server event có một admission path; các consumers thấy cùng selected item/revision.

### 25.2. Đáp án bài B — ADR ngắn và chưa xóa slice

Mẫu ngắn:

~~~text
ID: ADR-LOCAL-FILTER (illustrative); Status: IMPLEMENTING.
Question: Filter/sort của route có cần global Store không?
Scope: route Work Items và sáu consumer hiện có.
Options: giữ NgRx, component Signals, URL query params.
Decision: component Signals, không URL vì không có deep-link contract.
Rationale: state chỉ phục vụ UI cục bộ; tránh global coupling.
Guardrail: không thay đổi filter/sort behavior; không mutate entities.
Acceptance: port UI contract tests và 6/6 consumer chuyển đúng.
Deletion: 0 references tới global selectors/actions/reducer fields.
Review: nếu filter phải share qua routes hoặc hỗ trợ deep links.
Evidence: tests + deletion PR pending.
~~~

**Chưa được xóa global filter slice**: mới 4/6 consumers chuyển, còn **2** consumers dùng state cũ. Nếu xóa lúc này, hai consumers có thể fail runtime hoặc mất filter behavior. Tiếp tục migrate 2 consumers, verify tests, xóa slice/actions/selectors/providers dư, chạy suite sau deletion rồi mới đánh dấu Verified.

### 25.3. Đáp án bài C — Scores và hard gate

Tính:

~~~text
A = 0.30*1 + 0.25*2 + 0.15*5 + 0.15*2 + 0.15*2
  = 2.15
B = 0.30*5 + 0.25*5 + 0.15*4 + 0.15*4 + 0.15*4
  = 4.55
C = 0.30*3 + 0.25*3 + 0.15*2 + 0.15*3 + 0.15*3
  = 2.85
D = 0.30*4 + 0.25*4 + 0.15*2 + 0.15*3 + 0.15*4
  = 3.55

Rank by illustrative score: B > D > C > A.
~~~

Nhưng **B bị loại khỏi rollout** khi có confirmed tenant exposure vì vi phạm hard guardrail. Không được chọn B chỉ nhờ 4.55. Trong bối cảnh bài, D đã qua security review và guardrails, nên **D là ứng viên tiếp theo để đánh giá** chứ không tự động được triển khai: cần xem cả evidence còn thiếu và feasibility.

Chi phí migration của D chưa chắc chắn thì ADR ghi “low confidence / not measured; cần inventory consumers, prototype & rollback estimate”, không cố biến score 2 thành sự thật đã xác minh.

### 25.4. Đáp án bài D — Stale giảm 75% nhưng chưa Verified

Baseline:

\[
\frac{24}{30\,000}\times 10\,000=8
\]

Pilot:

\[
\frac{9}{45\,000}\times 10\,000=2
\]

Tỉ lệ giảm tương đối:

\[
\frac{8-2}{8}\times100\%=75\%
\]

**Rate đạt** ngưỡng ≤2/10k và **sample đạt** ≥40.000 sessions (45.000). Tuy nhiên, **p95=312 ms vượt 300 ms**, nên pilot **chưa đạt toàn bộ acceptance criteria**. Không được gắn Verified hoặc xóa rollback path.

Cần phân tích:

- p95 tăng ở mọi devices hay chỉ một cohort?
- Có duplicate HTTP GET, selector recomputation hoặc hydration delay không?
- Baseline/pilot measurement window và điều kiện network có so sánh được không?
- Có cache warm/cold hoặc logging overhead khác nhau không?
- Đây là lỗi kéo dài hay một incident ngắn đã được documented/excluded theo policy trước?

Sau khắc phục, chạy lại evaluation window theo ngưỡng đã thống nhất, không tự nâng budget từ 300 lên 320 chỉ để test xanh.

### 25.5. Đáp án bài E — Security guardrail luôn có quyền chặn

Không được chấp nhận pilot. Một confirmed display item T1 trong T2 là **vi phạm hard guardrail**, bất kể stale rate 0,3/10k.

Hành động:

1. **STOP/quarantine** rollout path nghi vấn, kích hoạt incident/security procedure.
2. Ngăn consumer dùng cache chưa scope; clear/purge cache theo tenant/session.
3. Nếu revert, kiểm legacy path **cũng có tenant isolation**; không mặc nhiên bật lại code cũ an toàn.
4. Điều tra cache keys, logout/login invalidation, HTTP response guards và API auth.
5. Bổ sung test R1/T1 pending → login T2 → old response không render.
6. Xác minh backend authorization; sửa key theo scope + revision semantics.
7. Cập nhật ADR bằng trace/commit/build/cohort, impact đã xác minh và unknowns.
8. Chạy lại security/unit/integration/pilot trước khi mở rộng.

**Không chỉ tắt feature flag**: nếu cache chung không có tenant key, legacy UI vẫn có thể đọc dữ liệu T1. Rollback an toàn cần purge và re-fetch authoritative data.

### 25.6. Đáp án bài F — Port làm rõ contract, không tạo mirror mới

Hai effects đồng bộ:

~~~ts
effect(() => legacyStore.set(newStoreItems()));
effect(() => newStoreItems.set(legacyStore()));
~~~

đều có thể tạo vòng phản hồi, write amplification, timing-dependent updates và khó biết owner quyết định snapshot đúng khi hai nguồn khác revision. Giảm mã ghi một bên nhưng để cả hai writable vẫn là **nợ ownership**.

Một port hẹp:

~~~ts
import { Injectable, Signal } from '@angular/core';

@Injectable()
export abstract class WorkItemsConsumerPort {
  abstract readonly vm: Signal<WorkItemsVm>;
  abstract reload(): void;
  abstract select(itemId: string): void;
}
~~~

Adapter NgRx:

~~~ts
@Injectable()
export class WorkItemsStorePort
  extends WorkItemsConsumerPort {

  private readonly store = inject(Store);
  readonly vm = this.store.selectSignal(selectWorkItemsVm);

  reload(): void {
    this.store.dispatch(workItemsReloadRequested());
  }

  select(itemId: string): void {
    this.store.dispatch(workItemSelected({ itemId }));
  }
}
~~~

Adapter **không cần** giữ một `BehaviorSubject<WorkItem[]>` có thể ghi: nó expose một `Signal<WorkItemsVm>` read-only derived từ Store. Component dùng port, test component fake port; test adapter mapping riêng. Legacy bridge nếu còn tồn tại chỉ project và có deletion gate.

### 25.7. Đáp án bài G — 2 consumers và hai loại test chưa đạt

**Chưa** thể xóa bridge hoặc đánh dấu Verified:

1. Mới 3/5 consumers chuyển, còn **2 legacy consumers**.
2. Chưa có HTTP cancellation test cho GET cũ khi selection đổi.
3. Chưa có scope-switch regression T1→T2 với pending response.
4. Chưa biết code legacy sync/subscriptions đã thực sự hết references chưa.
5. Chưa chạy regression **sau khi xóa**, vốn là một gate riêng.

Sequence tối thiểu:

~~~text
Inventory 5 consumers -> migrate remaining 2
-> adapter/port contract tests
-> unit tests scope/revision invariants
-> HTTP old-GET cancellation and tenant-switch integration
-> pilot evidence within guardrails
-> remove bridge + sync code/providers/flag
-> run full relevant regression after deletion
-> attach evidence and mark ADR VERIFIED after review
~~~

Nếu tạm thời không thể migrate hai consumers, ADR giữ `IMPLEMENTING`, đặt owner/deadline/revisit. Không xóa file rồi để production cần một method không còn được provide.

### 25.8. Đáp án bài H — Revision cuối bằng 11

Giả định bài nêu reducer kiểm both current request ID với GET và tenant scope với mọi result:

| Event | Nhận? | Lý do | Revision W42 |
| --- | --- | --- | ---: |
| Current | — | T2, W42 rev9, R2 | 9 |
| E1 GET R1/T2/rev10 | **Không** | GET requestId sai (R1 ≠ R2) | 9 |
| E2 GET R2/T2/rev7 | **Không overwrite** | Request đúng nhưng revision 7 thấp hơn 9; có thể kết thúc loading của R2 | 9 |
| E3 Push T1/rev12 | **Không** | Tenant scope sai (T1 ≠ T2) | 9 |
| E4 Push T2/rev11 | **Có** | Đúng scope, revision 11 cao hơn 9 | 11 |

State cuối W42 **revision 11**. Nếu bỏ request ID, GET R1/rev10 có thể bị chấp nhận dù user đã bắt đầu request R2, gây UI mismatch hoặc side effects gắn nhầm loading/correlation. Revision guard **không thay** request guard; server có thể trả dữ liệu mới hơn cho một context request **không còn hợp lệ**.

### 25.9. Đáp án bài I — Unknown write outcome không thuộc component-only lifecycle

Không thể dùng `switchMap`/unsubscribe để khẳng định POST chưa commit. HTTP timeout có thể xảy ra **sau** khi backend xử lý xong. Kết quả nên là:

~~~text
operationId: OP-51
expectedRevision: 8
clientOutcome: UNCONFIRMED
lastKnownServerRevision: 8
needsReconciliation: true
~~~

Backend contract tối thiểu:

- **Idempotency key/operation ID**: cùng `OP-51` không tạo duplicate commit.
- **Conditional write** với expectedRevision/ETag: chống lost update.
- **Operation status lookup/acknowledgement**: tra accepted/rejected/committed outcome.
- **Authorization và scope**: tenant/user không được truy cập operation khác quyền.
- **Retry policy có kiểm soát**: retry cùng operation ID, không tự tạo ID mới cho một intent chưa biết outcome.

Workflow nên thuộc service/feature/server owner có lifetime phù hợp; một component destroy không được làm hệ thống kết luận transaction rollback. Nếu cần durability khi browser đóng, backend operation tracking/persistent queue là trách nhiệm ngoài component.

### 25.10. Đáp án bài J — Biết khi nào không nên tiếp tục thay stack

**Chưa có lý do đủ mạnh để mở migration xóa NgRx** chỉ vì muốn thuần Signals. Feature đã có một owner, dataflow, concurrency và auth guards rõ; tests/pilot đạt và legacy debt bằng 0. Một rewrite mới có chi phí và rủi ro mà chưa có business outcome.

Tiêu chí dừng có thể viết:

~~~text
STOP further simplification when:
  each authoritative fact has one owner;
  no duplicate writable mirrors/sync loops;
  cancellation/admission policies are explicit;
  tenant and revision hard guardrails pass;
  UI performance and error metrics meet budgets;
  migration-only adapters/flags removed;
  tests and documentation are sufficient for change.

Do not change state library solely for syntax/tool uniformity.
~~~

Review khi thêm multi-pane/global sharing, offline edits, SSR/hydration, new producers, major framework upgrade hoặc metrics vượt ngưỡng.

Nếu xuất hiện **offline edits trên nhiều tabs**, trước khi chọn NgRx hay Signals cần thiết kế:

- Operation IDs và durable local queue; write conflicts/expected revisions.
- Multi-tab coordination (ví dụ broadcast channel/leader policy theo browser support).
- Online/offline reconciliation, retry/idempotency và duplicate suppression.
- Auth scope/session invalidation và encrypted/sensitive persistence policy nếu có.
- UX states `pending/unconfirmed/conflicted/committed`.
- Tests đảo thứ tự, cùng entity edit từ hai tabs và server conflict response.

Sau khi business/invariants rõ mới so lại công cụ bằng ADR mới. Đây là **review trigger chính đáng**, không phải bằng chứng Signals hay NgRx tự động giải quyết offline synchronization.

## 26. Checklist review và mẫu quyết định ngắn

### 26.1. Mục tiêu và ownership

| Câu hỏi | Dấu hiệu đã đạt |
| --- | --- |
| **Mục tiêu được viết thành một câu hỏi quyết định?** | Đủ hẹp để đo/rollback |
| **In scope và out of scope rõ?** | Không rewrite lan sang feature không liên quan |
| **Source of truth từng fact được chỉ định?** | Không dual writable owner |
| **UI-only state khác server-authoritative state?** | Signals/computed phù hợp local |
| **Có danh sách writers và readers?** | Có owner của mọi incoming event |
| **Derived ViewModel có bị ghi độc lập?** | Chỉ selector/computed; không mirror |
| **Request/scope/revision semantics rõ?** | Có admission và merge policy |
| **Decision khác assumption/evidence?** | Có cách kiểm các giả định quan trọng |

### 26.2. Lựa chọn và đánh đổi

| Câu hỏi | Dấu hiệu đã đạt |
| --- | --- |
| **Có lựa chọn không thay đổi không?** | “No migration” được đánh giá công bằng |
| **Signals/RxJS/NgRx được so theo yêu cầu?** | Không theo độ phổ biến |
| **Options bị loại có rationale?** | Không viết “xấu”, mà nói constraint |
| **Hard guardrails được tách khỏi scoring?** | Vi phạm là STOP |
| **Các điểm chưa biết được ghi?** | `not measured/low confidence` |
| **Có consequences tiêu cực?** | Cost/maintenance/perf/risk được nêu |
| **Bước đầu có đảo ngược được?** | Adapter/feature seam và rollback |
| **Có review triggers không?** | Time, new features, auth/SSR/upgrade |

### 26.3. Bằng chứng và ngưỡng

| Câu hỏi | Dấu hiệu đã đạt |
| --- | --- |
| **Baseline đo trước thay đổi?** | Cùng định nghĩa metric/cohort |
| **Metric có mẫu số và đơn vị?** | Events/10k sessions, ms, requests/intent |
| **Có minimum sample/window?** | Không chốt từ vài sessions |
| **Guardrails security và write safety?** | Không miễn trừ bằng score |
| **Các unit/contract/integration tests đủ?** | Scope/revision/cancel/error recovery |
| **Operational telemetry còn sống?** | Không “giảm bugs” bằng cách xóa logger |
| **Evidence link có build/commit?** | Không dựa vào test report cũ |
| **Decision status khác rollout status?** | Implementation/progress được theo dõi riêng |

### 26.4. Migration và deletion

| Câu hỏi | Dấu hiệu đã đạt |
| --- | --- |
| **Seam/port có đúng consumer contract?** | Không expose writable data dư |
| **Có dual writes không?** | Không sync hai stores hai chiều |
| **Shadow mode chỉ read-only?** | Không duplicate server writes |
| **Có per-tenant strategy isolation?** | Không lẫn contexts |
| **Rollback có purge/re-fetch?** | Không hồi sinh stale sensitive data |
| **Bridge legacy có owner và deadline?** | Không để lại lớp trung gian vĩnh viễn |
| **0 consumer còn dùng bridge?** | Được xác minh trước deletion |
| **Tests chạy lại sau deletion?** | Không Verified chỉ vì thêm adapter |
| **ADR ghi superseded/review history?** | Không xóa rationale cũ |

### 26.5. Mẫu quyết định dùng trong một pull request

~~~text
Decision ID: ADR-...
Status: PROPOSED / ACCEPTED / IMPLEMENTING / VERIFIED / SUPERSEDED
Owner / reviewers:
Question:
In scope / out of scope:
Current owners + known duplicate writes:
Required invariants:
Options (including keep-current):
Selected option + why:
Rejected options + trade-offs:
Consumer contract / migration seam:
Test plan:
Baseline metrics + definitions:
Acceptance targets + minimum sample:
Hard STOP conditions:
Rollout stages + cohort strategy:
Rollback plan + safe state handling:
Deletion gate + owner/date:
Evidence links (commit, build, dashboard, PR):
Review trigger:
Open assumptions/unknowns:
~~~

Không phải PR nào cũng cần một ADR mới: sửa đổi implementation nhỏ không thay ranh giới ownership/cancellation/contract có thể chỉ cần test và PR description. Nếu quyết định ảnh hưởng nhiều teams, có rủi ro dữ liệu hoặc tạo một migration seam lâu dài, ADR rất đáng giá.

### 26.6. “Definition of done” cho việc đơn giản hóa

Đừng dừng ở:

~~~text
New facade added.
Tests green for happy path.
Legacy feature flag remains forever.
~~~

Definition of done nên là:

~~~text
Correct owner and boundaries documented.
Behavior contract unchanged or intentionally revised.
Required guardrails and tests pass.
Pilot met predefined metrics (or recorded justified exception).
Rollback period handled safely.
Old mirrors, duplicate subscriptions and dead providers removed.
No unresolved migrations silently kept.
ADR status/evidence/review trigger up to date.
~~~

### 26.7. Bốn câu hỏi chốt trước khi tuyên bố “đơn giản hơn”

1. **Ít ai có quyền ghi một fact hơn chưa?** Nếu vẫn còn hai writable caches, chưa thực sự bỏ được complexity.
2. **Race/error/cancellation rõ hơn chưa?** Nếu chỉ đổi `subscribe` thành `effect` mà còn old requests, chưa đạt.
3. **Có evidence trước/sau và guardrails không?** Nếu không, chỉ mới là một giả thuyết.
4. **Đã xóa code tạm thật chưa?** Nếu port mới được thêm nhưng mirror cũ vẫn còn, migration chưa hoàn tất.

**Kết luận:** Ghi lại quyết định kiến trúc là cách biến khẩu hiệu “đơn giản hóa Angular state” thành một chuỗi **quyết định có phạm vi, lý do, bằng chứng và trách nhiệm**. Signals, RxJS và NgRx đều có vị trí phù hợp: Signals cho local UI/derived state, RxJS cho async coordination/cancellation và NgRx hoặc một owner khác cho shared authoritative state khi bài toán đòi hỏi. Không chọn công cụ trước khi xác định ownership, scope, revision, request identity và write outcome. ADR cần ghi cả phương án không chọn, điều chưa biết, hard guardrails, target metrics, cách rollback và **điều kiện xóa lớp chuyển tiếp**. Một migration chỉ có thêm adapter mà chưa xóa mirror cũ có thể làm kiến trúc phức tạp hơn; một pilot có score cao nhưng vi phạm tenant isolation phải dừng; một feature đã không còn nợ chuyển tiếp và đáp ứng mọi tiêu chí nên **dừng thay stack** cho tới khi nhu cầu thật đổi. Kiến trúc đơn giản hơn là kiến trúc mà người tiếp theo có thể giải thích **ai sở hữu dữ liệu, chuyện gì xảy ra khi events cạnh tranh, vì sao lựa chọn này đúng, và bằng chứng nào cho phép thay đổi nó**.











