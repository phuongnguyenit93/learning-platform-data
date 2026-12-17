# Đánh giá nhu cầu truy vết, chia sẻ và khả năng debug trước khi chọn store

Một màn hình Angular có bộ lọc danh sách, một form đang chỉnh sửa và dữ liệu được tải từ HTTP. Có nên dùng `signal` trong component, tạo một service quản lý state, đưa state lên NgRx Store, hay dùng SignalStore? Câu trả lời **không nằm ở việc ứng dụng có bao nhiêu dòng code**, cũng không đơn giản là “dự án lớn thì phải dùng store”.

Một lựa chọn kiến trúc tốt bắt đầu bằng ba câu hỏi:

1. **Chia sẻ:** Ai cần đọc và ghi trạng thái này, ở những thời điểm nào và trong vòng đời nào?
2. **Truy vết:** Khi giá trị thay đổi, có cần biết **sự kiện nào, ai, khi nào, cho thực thể nào, theo request nào** đã làm nó thay đổi?
3. **Debug:** Khi UI hiển thị sai, có thể **tái hiện thứ tự chuyển đổi trạng thái**, cô lập tác động bất đồng bộ và kiểm thử kết quả một cách quyết định không?

Bài thuộc chương **Thiết kế trạng thái** của module `ANGULAR_REACTIVE_PROGRAMMING`, tập trung tổ chức trạng thái và luồng sự kiện Angular bằng **Signals, RxJS và NgRx**; kết hợp dữ liệu đồng bộ và bất đồng bộ, quản lý subscription, hủy yêu cầu cũ và kiểm thử các chuyển đổi trạng thái. Chủ đề này xây dựng **khung đánh giá trước khi chọn store**, không giả định mọi state đều cần một kho lưu trữ tập trung.

**Kết quả mong đợi:** sau bài này, bạn có thể lập bảng ownership/lifetime của state, nhận diện yêu cầu observability và audit, chọn giữa local Signals, injectable service, NgRx Store/SignalStore và lớp cache dữ liệu server, đồng thời giải thích được lý do lựa chọn qua ví dụ, test và tiêu chí thay đổi kiến trúc.

## 1. Bối cảnh thực tế: một trang có nhiều loại trạng thái

Giả sử ứng dụng quản lý đơn hàng có các phần:

- Danh sách đơn, có ô tìm kiếm và bộ lọc ngày.
- Panel chi tiết đơn được mở khi người dùng chọn một hàng.
- Form ghi chú chưa lưu.
- Nút “Xác nhận đơn” gọi API, có thể mất vài giây.
- Thanh điều hướng ở trang khác hiển thị số đơn chờ xử lý.
- Nhóm hỗ trợ cần điều tra vì sao một đơn chuyển từ “chờ” sang “đã xác nhận”.

Thoạt nhìn, tất cả đều là state. Nhưng nhu cầu của chúng khác nhau:

| Dữ liệu | Ai sở hữu? | Ai cần đọc? | Cần sống bao lâu? | Có cần lịch sử? |
|---|---|---|---|---|
| Chuỗi trong ô tìm kiếm | Component danh sách | Chính component, các component con | Khi trang còn hoạt động | Thường không |
| Panel chi tiết mở/đóng | Component/feature | Panel và nút mở | Khi feature còn hoạt động | Thường không |
| Ghi chú đang sửa chưa lưu | Form/component | Form, guard rời trang | Đến khi lưu/hủy; có thể cần giữ khi đổi tab | Chỉ nếu yêu cầu khôi phục |
| ID đơn được chọn | Feature/router | Danh sách, panel, có thể sidebar | Có thể qua nhiều route | Có thể cần ghi nguồn lựa chọn |
| Bản ghi đơn từ server | Backend là nguồn có thẩm quyền | Nhiều view | Theo cache/invalidation | Lịch sử nghiệp vụ thuộc backend |
| Request xác nhận đơn đang chạy | Service/Effect điều phối command | Nút, banner, màn hình khác khi cần | Theo vòng đời command | Cần request ID khi điều tra |
| Tổng số đơn chờ | Dẫn xuất từ query/server | Navigation badge | Theo freshness policy | Thường chỉ cần giá trị hiện tại |
| Ai xác nhận đơn và lúc nào | Backend/audit system | Hỗ trợ, kiểm toán | Theo chính sách lưu trữ | **Có, phải bền vững** |

Nếu đưa tất cả vào một global store, ta có thể tạo state thừa và nhiều đường đồng bộ. Nếu giữ tất cả trong từng component, panel và header có thể dùng hai kết quả khác nhau hoặc mất state khi chuyển trang.

**Điểm bắt đầu không phải `Store`; điểm bắt đầu là phân loại và xác định chủ sở hữu từng mẩu dữ liệu.**

## 2. “Store” nghĩa là gì và không có nghĩa là gì?

Trong thực hành Angular, từ *store* thường chỉ một mô hình **sở hữu state + API đọc/ghi + quy tắc cập nhật**. Không phải lúc nào nó cũng là NgRx Store toàn cục.

Có thể gặp các cấp:

1. **Local `signal`** trong component: state nguồn gần UI; `computed` tạo state dẫn xuất.
2. **Injectable state service/facade**: state và hành vi được encapsulate, có phạm vi qua Angular DI (`component`, `route`, `root`).
3. **NgRx SignalStore** hoặc một store cục bộ theo feature: API state/derived/methods được đóng gói, có thể cung cấp theo phạm vi phù hợp.
4. **NgRx Store + Actions + Reducers + Selectors + Effects**: một mô hình trạng thái theo action, cập nhật bất biến và luồng side effects có cấu trúc.
5. **Server/query cache**: lớp giữ dữ liệu trả về từ backend với key, freshness, stale time, invalidation, deduplication nếu được thiết kế.

**Không được nhầm store với cơ sở dữ liệu**:

- Một giá trị trong NgRx Store không tự tồn tại sau reload, sang tab khác hoặc trên máy khác.
- NgRx DevTools không tự tạo một bản ghi kiểm toán bất biến trên backend.
- Một `BehaviorSubject` có giá trị gần nhất không tự giải quyết quyền sở hữu, race condition hay cache invalidation.
- Một `shareReplay(1)` không tự biến HTTP response thành domain state có lịch sử và command.
- Một `computed` có cache không phải cache theo mọi ID đã từng truy vấn.

“Có store” không bảo đảm debug tốt. **Đường chuyển đổi và dữ liệu quan sát được mới quyết định điều đó.**

## 3. Trước tiên phân loại state theo bản chất và nguồn có thẩm quyền

Có năm nhóm thường gặp.

### 3.1. UI state thuần cục bộ

Ví dụ `isMenuOpen`, `activeTab`, `draftSearchText`, `hoveredRowId`.

```ts
import { computed, signal } from '@angular/core';

const expanded = signal(false);
const searchText = signal('');

const searchLabel = computed(() => {
  const q = searchText().trim();
  return q === '' ? 'Tất cả sản phẩm' : 'Tìm: ' + q;
});

function togglePanel(): void {
  expanded.update(value => !value);
}
```

Nếu chỉ một component/subtree quan tâm và state không phải sống qua destroy, local Signals có chi phí thấp, dễ hiểu và đủ test.

### 3.2. State dẫn xuất

Ví dụ tổng tiền, cờ có thể submit, số hàng được lọc:

```ts
const quantity = signal(2);
const unitPrice = signal(100);

const total = computed(() => quantity() * unitPrice());
```

Không lưu thêm `total` writable rồi tạo `effect` đồng bộ nó với `quantity`/`unitPrice` khi công thức thuần là đủ. State dẫn xuất cần có **một nguồn dữ liệu đầu vào có thẩm quyền**.

### 3.3. Server state

Ví dụ entity `Order`, danh sách sản phẩm và số tồn kho do API trả về. Backend thường là nguồn có thẩm quyền; phía client chỉ giữ **snapshot/cache**.

Các câu hỏi bắt buộc:

- Cache theo key nào: `orderId`, `tenantId`, locale, filter, page?
- Khi nào kết quả cũ hết hạn? Mutation nào cần invalidation?
- Khi logout/chuyển tenant, dữ liệu cũ bị dọn thế nào?
- Hai view đọc cùng entity có cần chia sẻ request và kết quả không?

Đưa dữ liệu server vào NgRx Store có thể phù hợp, nhưng không tự đem lại freshness hay cache policy. Tương tự, một service `shareReplay` có thể chia sẻ một request, nhưng muốn cache theo từng ID vẫn phải có chính sách khóa và invalidation rõ ràng.

### 3.4. Operation state

Ví dụ `saving`, `loadingList`, `deleteById`, `uploadByFileId`. Thông tin này thuộc **một hành động cụ thể**, không phải thuộc tính cố hữu của entity.

```ts
type OperationState =
  | { kind: 'idle' }
  | { kind: 'pending'; requestId: string }
  | { kind: 'success'; requestId: string }
  | { kind: 'error'; requestId: string; message: string };
```

Hai thao tác độc lập không nên dùng chung một boolean `isLoading`. Khi nhiều request cùng loại có thể chồng lấn, cần `requestId`/generation hoặc policy RxJS như `switchMap`, `exhaustMap`, `concatMap`.

### 3.5. Event và command

Một lần click “Thanh toán”, “Xác nhận đơn”, “Thêm vào giỏ” là một **sự kiện/ý định**. State chỉ lưu giá trị hiện tại; nó không bảo đảm ghi lại mọi lần click.

Nếu phải thực hiện **mọi lệnh**, đừng dùng `computed` hoặc `toObservable(signal)` làm hàng đợi command. Sử dụng event stream/typed action với concurrency phù hợp; nếu lệnh là nghiệp vụ quan trọng, backend cần idempotency và cơ chế ghi nhận riêng.

## 4. Trục thứ nhất: nhu cầu chia sẻ trạng thái

Hãy hỏi **ai đọc, ai ghi và ai cần cùng một bản state**.

### 4.1. Bốn mức chia sẻ

| Phạm vi | Consumer | Phương án thường phù hợp | Ví dụ |
|---|---|---|---|
| Một component | Template và event handlers | Local `signal/computed` | Đóng/mở accordion |
| Một subtree | Parent, child, dialog thuộc feature | Service cung cấp tại component/route | Bộ lọc và panel chi tiết |
| Nhiều feature/route | Nhiều màn hình khác vòng đời | Service cấp cao hoặc store chia sẻ | ID đơn đang chọn, quy trình nhiều bước |
| Nhiều tab/thiết bị/người dùng | Bên ngoài một Angular injector | Backend, persistent storage, sync protocol | Giỏ hàng xuyên thiết bị |

**Global store chỉ giải quyết chia sẻ trong một vòng đời ứng dụng client.** Nếu cần đồng bộ giữa tab, cần thêm `BroadcastChannel`/storage events hoặc backend tùy chính sách. Nếu cần đồng bộ giữa người dùng, một store phía client **không** thay thế server.

### 4.2. Chia sẻ *đọc* khác chia sẻ *ghi*

Hai component cùng hiển thị tổng đơn chờ có thể dùng cùng một **query/cache** mà không cần cả hai dispatch action thay đổi state. Ngược lại, hai màn hình cùng sửa **một bản nháp có quy tắc xung đột** sẽ cần một owner điều phối cập nhật hoặc một model transaction rõ ràng.

Hãy phân loại:

- **Chỉ đọc cùng dữ liệu:** cần chia sẻ snapshot/cache hoặc selector.
- **Cùng chỉnh một nguồn:** cần ownership, API ghi và quy tắc xung đột.
- **Cùng quan sát tiến trình:** cần operation state với request/job ID.
- **Cùng tái hiện lịch sử:** cần event log/tracing; store chỉ là một phần.

### 4.3. Vòng đời quan trọng hơn số lượng component

Một service `providedIn: 'root'` sống rất lâu; một service ở `providers: [FeatureState]` của component thường được dọn theo component.

```ts
import {
  ChangeDetectionStrategy, Component, inject
} from '@angular/core';
import { ProductSearchState } from './product-search.state';

@Component({
  selector: 'app-product-search-page',
  standalone: true,
  providers: [ProductSearchState],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <!-- State này thuộc một instance của trang. -->
    <p>Trang tìm kiếm có state độc lập.</p>
  `
})
export class ProductSearchPageComponent {
  readonly search = inject(ProductSearchState);
}
```

Chuyển state lên root chỉ vì hai component con cùng cần đọc nó thường là **nâng cấp phạm vi quá mức**. Một component-scoped service có thể chia sẻ cho cả subtree và vẫn dọn state khi trang rời đi.

### 4.4. Ghi rõ vòng đời trong bảng thiết kế

```text
State: searchQuery
Owner: ProductSearchPage
Readers: SearchInput, SearchResults
Writers: SearchInput
Lifetime: cho đến khi rời trang; không cần phục hồi
Source of truth: local Signal
Need action history: không
Decision: component/feature state; chưa cần global Store
```

Cấu trúc một đoạn thiết kế như vậy rẻ hơn nhiều so với sửa kiến trúc sau khi dữ liệu bắt đầu trôi qua năm service khác nhau.

## 5. Trục thứ hai: “truy vết” thực sự có ba nghĩa

Khi stakeholder nói “cần truy vết”, phải hỏi họ muốn **kiểu bằng chứng nào**. Ba nhu cầu thường bị gộp:

### 5.1. Debug trace trong quá trình phát triển

Muốn biết:

- Action nào xảy ra trước?
- State trước/sau action là gì?
- Một UI event có dispatch hai lần không?
- Effect tạo ra request nào?

NgRx Actions/Reducers và DevTools có thể giúp quan sát luồng **state transition trong client**. Nhưng log đó không nhất thiết được lưu bền vững hay được phép gửi ra ngoài môi trường dev.

### 5.2. Operational tracing/observability

Muốn theo dõi một hành động qua frontend và backend:

```text
Click "Xác nhận đơn"
   |
UI command {orderId, requestId}
   |
Effect/service gửi HTTP
   |   correlationId / trace context
Backend nhận yêu cầu
   |
Domain service/DB
   |
Response / error code
   |
UI action success/failed
```

Ở đây cần **correlation ID, timestamp, operation name, entity ID, request status**, và tracing/logging phù hợp. Store actions có thể chứa metadata liên kết, nhưng **trace còn phải được truyền tới ranh giới backend** nếu cần đối chiếu.

### 5.3. Business audit trail

Muốn trả lời:

- Ai xác nhận đơn hàng?
- Giá trị trước/sau là gì?
- Quyền của người thực hiện lúc đó?
- Giao dịch đã commit trên server chưa?
- Có thể kiểm toán sau khi client đóng hoặc xóa log không?

Đây là yêu cầu **backend/persistent audit**. Client Store/DevTools **không phải nguồn bằng chứng có thẩm quyền**: người dùng có thể sửa state trong trình duyệt; một action được dispatch không chứng minh backend đã thực hiện lệnh.

| Mức truy vết | Dữ liệu cần có | Nơi thích hợp |
|---|---|---|
| Debug tạm thời | Action, state diff, selector output | DevTools/test logs |
| Điều tra lỗi production | Request ID, trace ID, duration, error kind | Telemetry frontend + backend |
| Audit nghiệp vụ | Actor, entity, intent, kết quả commit, thời điểm, version | Backend/audit storage có kiểm soát |

**Kết luận quan trọng:** yêu cầu “audit” là lý do để thiết kế **hợp đồng sự kiện nghiệp vụ và backend logging**, không tự động là lý do để đưa mọi UI state vào NgRx Store.

## 6. Trục thứ ba: khả năng debug và tái hiện lỗi

Một app dễ debug khi có thể trả lời **điều gì đã xảy ra** và **vì sao state hiện tại đúng/sai**, không chỉ in một object lớn lên console.

### 6.1. Những câu hỏi cần tái hiện

Ví dụ lỗi: “Bấm chọn đơn B nhưng vẫn hiện đơn A”.

Cần kiểm:

1. Input `selectedId` đã đổi A → B chưa?
2. Request A còn chạy khi B bắt đầu không?
3. HTTP adapter có hủy A/đánh dấu A lỗi thời không?
4. Reducer/facade có kiểm `requestId` khi A trả muộn không?
5. Component có đang đọc selector đúng ID không?
6. Có cache chia sẻ giữ nhầm response A dưới key B không?

Nếu mỗi event được định danh và state transitions thuần, lỗi có thể kiểm bằng sequence test. Nếu mọi callback tự mutate một object singleton, khó biết ai đã ghi state sau cùng.

### 6.2. Debug không bắt buộc phải có NgRx

Một local service có API `search(query)`, một union state `idle/loading/ready/error` và unit test điều khiển response A/B vẫn **rất dễ debug**.

```ts
type SearchState =
  | { kind: 'idle' }
  | { kind: 'loading'; query: string }
  | { kind: 'ready'; query: string; items: readonly Product[] }
  | { kind: 'error'; query: string; message: string };
```

Union state rõ ràng loại bỏ những tổ hợp không có ý nghĩa như `isLoading=true` đồng thời `isError=true` mà không có policy. Cách xây dựng **kiểu trạng thái đúng** thường có lợi ích lớn hơn việc thêm thư viện store.

### 6.3. Khi action log thực sự có giá trị

Action log hữu ích nếu:

- Nhiều feature có thể thay đổi cùng entity.
- Một chuyển đổi state thường do nhiều command liên tiếp.
- Cần đọc lại hành trình nghiệp vụ trong phiên để tái hiện UI.
- Team cần một ngôn ngữ chung: `orderSelected`, `saveRequested`, `saveSucceeded`, `saveFailed`.
- Lỗi đến từ tương tác giữa các Effects/selector có nhiều consumer.

Nhưng nếu chỉ một modal có `isOpen`, việc tạo ba actions và reducer chỉ để toggle boolean có thể tăng chi phí đọc code mà không tăng khả năng điều tra đáng kể.

### 6.4. Time travel có giới hạn

NgRx DevTools có thể ghi lại actions và snapshots trong phạm vi cấu hình, hỗ trợ xem diễn tiến reducer state. Tuy nhiên:

- Replay state **không** phải replay mạng, database, timer hay mọi side effect một cách an toàn.
- Không giả định HTTP POST cũ sẽ được hoàn tác nếu chọn state trước trong DevTools.
- Timestamp, random ID và input ngoài hệ thống có thể tạo kết quả khác nếu không được đưa vào action/metadata.
- Bật log state đầy đủ ở production có thể lộ thông tin cá nhân và tiêu tốn bộ nhớ.

Chỉ dùng time travel như **công cụ debug client state**, không làm cơ chế rollback nghiệp vụ.

## 7. Bản đồ lựa chọn: Signal, service, SignalStore, NgRx Store, cache

| Phương án | Điểm mạnh | Chi phí/giới hạn | Phù hợp nhất |
|---|---|---|---|
| `signal` + `computed` trong component | Tối thiểu, type-safe, gần template, OnPush dễ theo dõi | Chia sẻ dài hạn bất tiện; cần tổ chức side effects | UI state cục bộ |
| Injectable state service bằng Signals/RxJS | Có owner qua DI, tái sử dụng trong subtree, API rõ, test được | Phải tự thiết kế events, state transitions, tracing | Một feature, form, danh sách |
| NgRx SignalStore | Gom state/derived/methods theo feature, có cấu trúc, tương thích Signals | Không tự là audit log; cần kiến trúc cho side effects/trace | Feature state vừa và lớn, thiên về Signals |
| NgRx Store + Actions/Reducers/Effects | Chuyển đổi theo action, dễ quan sát luồng, selector chia sẻ, test reducer/Effects | Boilerplate/learning curve, nhiều layer, có thể quá mức | State nhiều writer/cross-feature, trace action quan trọng |
| RxJS service/`shareReplay` | Thích hợp stream và chia sẻ kết quả Observable | Cache key/freshness/invalidation không tự có; subscription ownership cần rõ | Luồng dữ liệu/HTTP cụ thể |
| Server/query cache | Thường xử lý key, fetching, stale/invalidation theo thiết kế | Không thay thế form state/command audit; cần config | Server state có nhiều consumer |

**Không biến bảng thành xếp hạng “mạnh/yếu”.** Công cụ nào cũng có thể bị dùng sai khi ownership, concurrency và dữ liệu có thẩm quyền không rõ.

### 7.1. `SignalStore` có phải NgRx Store action-based không?

Không nên gọi mọi công cụ NgRx là cùng một mô hình. NgRx SignalStore tập trung quản lý state bằng Signals, computed/methods và các feature theo API phiên bản được dùng; **không mặc nhiên tạo ra global action log như NgRx Store với Reducers/Actions**.

Nếu yêu cầu trung tâm là lịch sử action để debug liên feature, cần kiểm **khả năng observability cụ thể** của giải pháp và plugin/tooling dự án sử dụng, không kết luận chỉ vì tên có chữ “Store”.

### 7.2. `BehaviorSubject` không phải giải pháp chia sẻ vô hạn

`BehaviorSubject` giữ giá trị hiện tại và phát giá trị đó khi subscribe. Nó hữu ích nhưng nếu mọi component giữ tham chiếu đến writable subject, ai cũng có thể gọi `next` và khó biết owner.

Nên encapsulate:

```ts
import { BehaviorSubject } from 'rxjs';

class ExampleState {
  private readonly subject = new BehaviorSubject<number>(0);
  readonly count$ = this.subject.asObservable();

  increment(): void {
    this.subject.next(this.subject.value + 1);
  }
}
```

Tương tự, với Signals nên expose `asReadonly()` và chỉ công khai methods có nghĩa. **Readonly Signal không làm object lồng sâu bất biến**; mọi cập nhật array/object vẫn nên dùng immutable updates.

## 8. Khung quyết định thực dụng trước khi chọn store

Thay vì tranh luận “team A thích Signals, team B thích NgRx”, điền phiếu đánh giá cho **từng nhóm state**, không chỉ cho cả ứng dụng.

### 8.1. Năm chiều đánh giá

Chấm `0` (thấp), `1` (trung bình), `2` (cao):

| Chiều | 0 — Thấp | 1 — Trung bình | 2 — Cao |
|---|---|---|---|
| **Chia sẻ** | Một component | Một subtree/feature | Nhiều feature, nhiều owner cần đồng bộ |
| **Vòng đời** | Đến khi component destroy | Qua dialog/route trong feature | Xuyên nhiều route/session trong ứng dụng |
| **Truy vết client** | Chỉ cần giá trị hiện tại | Cần log một số thao tác | Cần chuỗi action có nguồn/timestamp/request ID |
| **Độ phức tạp async** | Một request độc lập | Retry/hủy một vài request | Nhiều job/ID, race và quy tắc concurrency |
| **Tái hiện/debug** | Unit test trực tiếp | Test flow trong feature | Cần quan sát nhiều writer/Effects phối hợp |

Tổng điểm **chỉ là heuristic để thảo luận**, không phải chuẩn bắt buộc:

- **0–3:** thử local Signal hoặc component-scoped service.
- **4–6:** ưu tiên feature facade/SignalStore có ownership rõ, cân nhắc Store khi action trace thật sự tạo lợi ích.
- **7–10:** đánh giá nghiêm túc mô hình NgRx Store/Effects và observability tập trung.

**Ngoại lệ bắt buộc:** bất kể điểm, yêu cầu audit pháp lý, persistence xuyên thiết bị hoặc bảo mật phải được giải quyết ở backend/lớp thích hợp. Điểm cao **không tự chứng minh** cần NgRx; điểm thấp **không cấm** dùng một Store đã có trong ứng dụng khi reuse phù hợp.

### 8.2. Ví dụ chấm điểm

| State | Share | Lifetime | Trace | Async | Debug | Tổng | Hướng thử trước |
|---|---:|---:|---:|---:|---:|---:|---|
| `isDialogOpen` | 0 | 0 | 0 | 0 | 0 | 0 | Local Signal |
| Bộ lọc + kết quả trong một trang | 1 | 0 | 0 | 1 | 1 | 3 | Component-scoped facade |
| ID đơn chọn qua ba route | 2 | 2 | 1 | 1 | 1 | 7 | Shared owner/Store hoặc URL có thẩm quyền |
| Workflow nhiều bước, ba nguồn sửa | 2 | 2 | 2 | 2 | 2 | 10 | Action-based Store/Effects + tracing |
| Audit ai xác nhận đơn | 2 | 2 | 2 | 2 | 2 | 10 | **Backend audit bắt buộc**, Store chỉ phụ trợ UI |

Ở hàng “ID đơn qua ba route”, còn một phương án thường bị bỏ sót: **đưa ID vào URL** làm nguồn có thẩm quyền cho navigation, rồi component đọc `ActivatedRoute.paramMap`. Khi route đã chứa đúng state, không cần sao chép một `selectedId` writable vào Store chỉ để giữ đồng bộ với URL.

### 8.3. Cây quyết định nhanh

```mermaid
flowchart TD
  A["Đây là loại state gì?"] --> B{"Có nguồn có thẩm quyền trên server?"}
  B -->|Có| C["Thiết kế fetch/cache/invalidation theo key"]
  B -->|Không| D{"Có cần sống ngoài component?"}
  C --> E{"Nhiều consumer và mutations?"}
  E -->|Ít| F["Data service + local UI state"]
  E -->|Nhiều| G["Query/cache layer hoặc NgRx entities"]
  D -->|Không| H["Local signal + computed"]
  D -->|Có| I{"Một feature hay nhiều feature?"}
  I -->|Một feature| J["Component/route-scoped facade hoặc SignalStore"]
  I -->|Nhiều feature| K{"Cần action history đa nguồn để debug?"}
  K -->|Không| L["Shared service/SignalStore có owner rõ"]
  K -->|Có| M["NgRx Store + Actions/Effects/Selectors"]
  M --> N["Thêm request tracing; audit thuộc backend"]
```

Đây là cây hướng dẫn **cách đặt câu hỏi**, không tự động quyết định công nghệ khi yêu cầu nghiệp vụ chưa rõ.

## 9. Ví dụ 1: local Signals và RxJS đủ cho một trang tìm kiếm

Một trang tìm sản phẩm có:

- Input query do component sở hữu.
- GET `/api/products?q=...`.
- Query mới làm yêu cầu cũ mất hiệu lực.
- Error/loading/ready hiển thị theo query.
- Không có component ngoài trang cần giữ lịch sử tìm kiếm.

**Quyết định:** chưa cần NgRx Store. Một component-scoped service có state Signal và pipeline RxJS là đủ, đồng thời cho phép test concurrency.

### 9.1. Một state machine theo đúng đầu vào

```ts
interface Product {
  id: string;
  name: string;
}

type SearchState =
  | { kind: 'idle' }
  | { kind: 'loading'; query: string }
  | { kind: 'ready'; query: string; items: readonly Product[] }
  | { kind: 'error'; query: string; message: string };
```

Không ghi riêng `isLoading` và `items` mà không có quan hệ: union state khiến UI dễ phân biệt dữ liệu nào thuộc query nào.

### 9.2. Facade cục bộ có ownership rõ

```ts
// product-search.state.ts
import { HttpClient } from '@angular/common/http';
import {
  DestroyRef, Injectable, computed, inject, signal
} from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import {
  Subject, catchError, map, of, startWith,
  switchMap, timer
} from 'rxjs';

interface Product {
  id: string;
  name: string;
}

type SearchState =
  | { kind: 'idle' }
  | { kind: 'loading'; query: string }
  | { kind: 'ready'; query: string; items: readonly Product[] }
  | { kind: 'error'; query: string; message: string };

@Injectable()
export class ProductSearchState {
  private readonly http = inject(HttpClient);
  private readonly destroyRef = inject(DestroyRef);

  private readonly queries$ = new Subject<string>();
  private readonly internalState = signal<SearchState>({ kind: 'idle' });

  readonly state = this.internalState.asReadonly();
  readonly query = signal('');
  readonly count = computed(() => {
    const s = this.state();
    return s.kind === 'ready' ? s.items.length : 0;
  });

  constructor() {
    this.queries$.pipe(
      startWith(''),
      map(q => q.trim()),
      switchMap(q => {
        if (q === '') {
          return of({ kind: 'idle' } as const);
        }

        // Khi query mới đến, switchMap hủy cả timer/request cũ ngay.
        return timer(250).pipe(
          switchMap(() =>
            this.http.get<Product[]>('/api/products', {
              params: { q }
            })
          ),
          map(items => ({
            kind: 'ready' as const,
            query: q,
            items
          })),
          catchError(() =>
            of({
              kind: 'error' as const,
              query: q,
              message: 'Không thể tìm sản phẩm'
            })
          ),
          startWith({ kind: 'loading' as const, query: q })
        );
      }),
      takeUntilDestroyed(this.destroyRef)
    ).subscribe(next => this.internalState.set(next));
  }

  search(text: string): void {
    this.query.set(text);
    this.queries$.next(text);
  }

  retry(): void {
    this.queries$.next(this.query());
  }
}
```

Những quyết định nhìn được từ code:

- `ProductSearchState` không có `providedIn: 'root'`; owner sẽ cấp nó theo component.
- `state.asReadonly()` chỉ cho consumer đọc; state chuyển qua methods và pipeline của service.
- Query mới ngay lập tức làm `switchMap` hủy inner cũ, kể cả khi đang đợi timer.
- `catchError` ở inner để error một GET không giết chuỗi query mới.
- Query rỗng tạo `idle` và **không gọi HTTP**, đồng thời hủy request của query trước.
- Có `retry()` vì người dùng có thể muốn thử lại **cùng query**; tránh thiết kế `distinctUntilChanged` khiến nút Retry âm thầm không làm gì.
- `takeUntilDestroyed` dọn toàn bộ subscription theo scope của service.
- Không có action log toàn cục; muốn debug, ta có thể test các chuyển đổi state bằng request giả.

### 9.3. Component OnPush dùng facade

```ts
import {
  ChangeDetectionStrategy, Component, inject
} from '@angular/core';
import { ProductSearchState } from './product-search.state';

@Component({
  selector: 'app-product-search',
  standalone: true,
  providers: [ProductSearchState],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <label for="q">Tìm sản phẩm</label>
    <input id="q"
           [value]="search.query()"
           (input)="onInput($event)" />

    <button type="button" (click)="search.retry()">
      Tìm lại
    </button>

    @if (search.state(); as vm) {
      @switch (vm.kind) {
        @case ('idle') {
          <p>Nhập tên sản phẩm để tìm kiếm.</p>
        }
        @case ('loading') {
          <p role="status">Đang tìm {{ vm.query }}...</p>
        }
        @case ('ready') {
          <p>Tìm thấy {{ vm.items.length }} sản phẩm.</p>
          <ul>
            @for (item of vm.items; track item.id) {
              <li>{{ item.name }}</li>
            }
          </ul>
        }
        @case ('error') {
          <p role="alert">{{ vm.message }}</p>
        }
      }
    }
  `
})
export class ProductSearchComponent {
  readonly search = inject(ProductSearchState);

  onInput(event: Event): void {
    const element = event.target as HTMLInputElement;
    this.search.search(element.value);
  }
}
```

Ứng dụng cần cấu hình `provideHttpClient()` ở injector cha. Khi một trang tìm kiếm bị destroy, service local cũng không cần sống tiếp. Nếu chuyển sang route khác và quay lại, state bị khởi tạo lại **theo đúng yêu cầu hiện tại**.

Nếu UX muốn lưu query khi quay lại, có thể đưa query lên URL (query params) hoặc owner route cao hơn **mà không vội đưa toàn bộ kết quả HTTP vào global Store**.

## 10. Ví dụ 2: chia sẻ qua một feature mà chưa cần store toàn cục

Giả sử `ProductFilterComponent` và `ProductListComponent` nằm cùng subtree, cả hai cần bộ lọc hiện tại. Thay vì truyền Input/Output qua ba lớp component, ta cấp một service tại feature parent:

```ts
import {
  Component, computed, Injectable, inject, signal
} from '@angular/core';

@Injectable()
export class ProductFilterState {
  private readonly filterSource = signal({
    category: 'all',
    onlyAvailable: false
  });

  readonly filter = this.filterSource.asReadonly();
  readonly activeCount = computed(() => {
    const f = this.filter();
    return Number(f.category !== 'all') + Number(f.onlyAvailable);
  });

  chooseCategory(category: string): void {
    this.filterSource.update(previous => ({
      ...previous,
      category
    }));
  }

  toggleAvailable(): void {
    this.filterSource.update(previous => ({
      ...previous,
      onlyAvailable: !previous.onlyAvailable
    }));
  }
}

@Component({
  selector: 'app-products-feature',
  standalone: true,
  providers: [ProductFilterState],
  template: `
    <app-product-filter />
    <app-product-list />
  `
})
export class ProductsFeatureComponent {}
```

*Giả định* `app-product-filter` và `app-product-list` là các standalone components được import hợp lệ ở feature parent. Cả hai child inject `ProductFilterState` qua cùng element injector cha. Không cần đưa `category` và `onlyAvailable` lên root nếu chỉ subtree này dùng chúng.

**Khi nào nên nâng scope?** Khi filter phải tồn tại qua nhiều route trong một feature, có thể cung cấp ở route/parent shell. Khi URL là nơi chia sẻ link, cân nhắc serializing filter thành query params; URL rõ ràng hơn một Store ẩn cho deep link.

### 10.1. DI scope là quyết định dữ liệu, không phải chi tiết trang trí

`@Injectable({ providedIn: 'root' })` và `@Component({ providers: [FeatureState] })` tạo vòng đời khác nhau.

Đừng đặt service lên root chỉ để “inject dễ ở mọi nơi”: một singleton giữ state từ user/tenant cũ có thể gây leak dữ liệu nếu không reset đúng thời điểm. Ngược lại, một service chỉ cung cấp trong từng hàng của `@for` có thể tạo quá nhiều instance, khiến các hàng không chia sẻ dữ liệu như dự định.

## 11. Ví dụ 3: khi NgRx Store action-based đáng giá

Xét một workflow chọn và xem đơn hàng:

- Màn hình danh sách và panel chi tiết cùng đọc `selectedOrderId`.
- Một route khác có thể thay đổi selection.
- Có nhiều nguồn phát event chọn đơn; nhóm cần đọc lịch sử transitions trong DevTools.
- Khi ID mới đến, kết quả load của ID cũ không được ghi đè.
- Cần request ID để liên hệ action phát đi với response và log backend.

**Quyết định hợp lý:** đánh giá NgRx Store + Actions/Reducers/Selectors/Effects, trong khi form field local vẫn giữ ở component.

### 11.1. Action diễn đạt *điều gì xảy ra*, không chỉ “set biến”

```ts
// orders.actions.ts
import { createAction, props } from '@ngrx/store';

export interface Order {
  id: string;
  status: 'pending' | 'confirmed';
}

export const orderSelected = createAction(
  '[Orders UI] Order Selected',
  props<{ orderId: string | null; requestId: string }>()
);

export const orderLoaded = createAction(
  '[Orders API] Order Loaded',
  props<{ orderId: string; requestId: string; order: Order }>()
);

export const orderLoadFailed = createAction(
  '[Orders API] Order Load Failed',
  props<{ orderId: string; requestId: string; message: string }>()
);
```

Tên action thể hiện **ý định/kết quả**. `requestId` liên kết lượt chọn đơn với response; nó phải được tạo một cách nhất quán ở nơi phát request và chỉ dùng để tương quan, không dùng làm dữ liệu hiển thị nhạy cảm.

Không cần đưa toàn bộ HTTP response/raw exception hoặc JWT vào action để “debug đầy đủ”. Action càng được log nhiều, càng cần chính sách **redaction, access control và data minimization**.

### 11.2. Reducer thuần, chỉ chấp nhận response hiện hành

```ts
// orders.reducer.ts
import { createReducer, on } from '@ngrx/store';
import {
  Order, orderSelected, orderLoaded, orderLoadFailed
} from './orders.actions';

type LoadPhase =
  | { kind: 'idle' }
  | { kind: 'loading'; requestId: string }
  | { kind: 'ready'; requestId: string }
  | { kind: 'error'; requestId: string; message: string };

export interface OrderDetailState {
  selectedId: string | null;
  order: Order | null;
  load: LoadPhase;
}

export const initialOrderState: OrderDetailState = {
  selectedId: null,
  order: null,
  load: { kind: 'idle' }
};

export const orderDetailReducer = createReducer(
  initialOrderState,

  on(orderSelected, (state, { orderId, requestId }) => ({
    ...state,
    selectedId: orderId,
    order: null,
    load: orderId === null
      ? ({ kind: 'idle' } as const)
      : ({ kind: 'loading' as const, requestId })
  })),

  on(orderLoaded, (state, { orderId, requestId, order }) => {
    if (state.selectedId !== orderId ||
        state.load.kind !== 'loading' ||
        state.load.requestId !== requestId) {
      return state; // Kết quả lỗi thời, không ghi state mới.
    }

    return {
      ...state,
      order,
      load: { kind: 'ready' as const, requestId }
    };
  }),

  on(orderLoadFailed, (state, { orderId, requestId, message }) => {
    if (state.selectedId !== orderId ||
        state.load.kind !== 'loading' ||
        state.load.requestId !== requestId) {
      return state;
    }

    return {
      ...state,
      load: { kind: 'error' as const, requestId, message }
    };
  })
);
```

Reducer không gọi HTTP, không mutate `state.order` và không lấy `Date.now()`. Nó có thể **unit test như hàm thuần**. Nếu response cũ A đến khi B đã được chọn, reducer từ chối cập nhật dựa trên `orderId` và `requestId`.

### 11.3. Effect điều phối bất đồng bộ

```ts
// orders.effects.ts
import { HttpClient } from '@angular/common/http';
import { Injectable, inject } from '@angular/core';
import { Actions, createEffect, ofType } from '@ngrx/effects';
import {
  EMPTY, catchError, map, of, switchMap
} from 'rxjs';
import {
  Order, orderSelected, orderLoaded, orderLoadFailed
} from './orders.actions';

@Injectable()
export class OrdersEffects {
  private readonly actions$ = inject(Actions);
  private readonly http = inject(HttpClient);

  readonly loadSelected$ = createEffect(() =>
    this.actions$.pipe(
      ofType(orderSelected),
      switchMap(({ orderId, requestId }) => {
        if (orderId === null) {
          return EMPTY; // Đồng thời hủy inner load cũ.
        }

        return this.http.get<Order>(
          '/api/orders/' + encodeURIComponent(orderId)
        ).pipe(
          map(order => orderLoaded({
            orderId, requestId, order
          })),
          catchError(() => of(orderLoadFailed({
            orderId,
            requestId,
            message: 'Không tải được đơn hàng'
          })))
        );
      })
    )
  );
}
```

Ở đây `switchMap` áp dụng cho **một selection hiện hành**: khi chọn ID mới, kết quả HTTP cũ không được tiếp tục phát tới Effect. Reducer vẫn kiểm request ID để bảo vệ trước các đường update khác hoặc action đến muộn ngoài HTTP này.

**Không dùng `switchMap` toàn cục nếu nghiệp vụ cho phép tải nhiều ID đồng thời**, vì nó có thể hủy cả yêu cầu ID khác. Trong trường hợp đó, cần state/keyed requests và policy concurrency theo ID, ví dụ `mergeMap` với request ID guard hoặc group theo entity.

### 11.4. Selector đọc state, không sửa state

```ts
// orders.selectors.ts
import {
  createFeatureSelector, createSelector
} from '@ngrx/store';
import { OrderDetailState } from './orders.reducer';

export const selectOrderDetailState =
  createFeatureSelector<OrderDetailState>('orderDetail');

export const selectCurrentOrder = createSelector(
  selectOrderDetailState,
  state => state.order
);

export const selectOrderLoad = createSelector(
  selectOrderDetailState,
  state => state.load
);
```

Khi đăng ký Store, feature key phải đúng `'orderDetail'`. Một component có thể dùng `store.selectSignal(selectCurrentOrder)` và `store.selectSignal(selectOrderLoad)` để render với OnPush:

```ts
import {
  ChangeDetectionStrategy, Component, inject
} from '@angular/core';
import { Store } from '@ngrx/store';
import {
  selectCurrentOrder, selectOrderLoad
} from './orders.selectors';

@Component({
  selector: 'app-current-order',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    @if (load(); as state) {
      @switch (state.kind) {
        @case ('idle') { <p>Chọn một đơn hàng.</p> }
        @case ('loading') { <p role="status">Đang tải...</p> }
        @case ('error') { <p role="alert">{{ state.message }}</p> }
        @case ('ready') {
          @if (order(); as item) {
            <p>Đơn {{ item.id }}: {{ item.status }}</p>
          }
        }
      }
    }
  `
})
export class CurrentOrderComponent {
  private readonly store = inject(Store);

  readonly order = this.store.selectSignal(selectCurrentOrder);
  readonly load = this.store.selectSignal(selectOrderLoad);
}
```

Ứng dụng cần cấu hình tương ứng, ví dụ `provideStore({ orderDetail: orderDetailReducer })`, `provideEffects(OrdersEffects)` và `provideHttpClient()` ở injector phù hợp. Nếu toàn ứng dụng đã có root Store, cung cấp feature state bằng cơ chế feature registration tương ứng thay vì tạo một root Store thứ hai.

### 11.5. Tại sao ví dụ này có ích cho debug?

Khi order B hiển thị sai, có thể kiểm chuỗi:

```text
[Orders UI] Order Selected {orderId:'A', requestId:'r1'}
[Orders UI] Order Selected {orderId:'B', requestId:'r2'}
[Orders API] Order Loaded {orderId:'A', requestId:'r1'}  <- cũ
[Orders API] Order Loaded {orderId:'B', requestId:'r2'}  <- hiện hành
```

Reducer chỉ cho `r2` cập nhật khi selection hiện tại là B. Actions có tên rõ và metadata giúp điều tra. Nhưng **action log là quan sát client**, không phải chứng cứ đơn hàng đã được backend xác nhận.

## 12. Khi nào không nên chuyển tất cả lên NgRx?

Ngay cả ở một ứng dụng dùng NgRx, nhiều state nên ở cục bộ.

### 12.1. Bản nháp biểu mẫu

Một form chỉnh sửa đơn có `FormControl`, touched/dirty/validation. Nếu không có yêu cầu lưu nháp xuyên route, giữ chúng trong component sẽ đơn giản hơn.

Khi người dùng bấm “Lưu”:

```text
FormControl values (local)
      |
validate
      |
saveRequested({orderId, payload, requestId})
      |
Effect / HTTP
      |
saveSucceeded / saveFailed
      |
NgRx entity cập nhật / operation state
```

Không cần dispatch mỗi lần `keydown` hoặc `touched` chỉ vì project đã dùng Store. Khi thật sự cần lưu bản nháp nhiều bước, có thể nâng owner lên feature-level service/SignalStore hoặc Store, nhưng cần quy định **khi nào patch lại form** để không đè dữ liệu chưa lưu.

### 12.2. Spinner theo từng nút

Nếu spinner chỉ thuộc một nút trong một component, local Signal thường đủ. Nếu spinner phản ánh **một job dài hạn vượt qua route** và nhiều màn hình cần cùng theo dõi, owner nên nằm ở service/Store hoặc backend job tracker.

### 12.3. Dữ liệu đã có nguồn khác

URL có thể là nguồn có thẩm quyền cho filter/ID đang xem; Router chịu trách nhiệm navigation. Backend là nguồn có thẩm quyền cho tồn kho. Nếu Store chỉ sao chép các giá trị này mà không có chính sách sync, sẽ tạo **hai nguồn sự thật**:

```text
URL /orders/12         Store.selectedId = '13'       => Mâu thuẫn
Backend stock = 4      Store.stock = 5               => Cache cũ
Form input 'An'        Store.formDraft.name = 'Bình' => Ghi đè bất ngờ
```

Mỗi bản sao state có thêm nghĩa vụ: **ai cập nhật, khi nào, thông qua event nào và làm sao xử lý xung đột**.

## 13. Phân biệt debug trace và request lifecycle

Một mô hình action đẹp nhưng chọn sai concurrency vẫn có bug.

### 13.1. Ba yêu cầu thường gặp

| Bài toán | Policy hay dùng | Chú ý |
|---|---|---|
| Tìm kiếm/chọn ID chỉ cần giá trị mới nhất | `switchMap` | Hủy subscription cũ; không đảm bảo rollback backend |
| Không muốn gửi submit trùng khi đang xử lý | `exhaustMap`/guard | Bỏ trigger mới; phải thiết kế idempotency cho command |
| Mọi lệnh phải được thực thi theo thứ tự | `concatMap` | Queue có thể tăng, cần xử lý failure |
| Nhiều ID độc lập xử lý song song | `mergeMap` hoặc concurrency theo key | Cần keyed loading/error và request ID |

Không áp dụng một `exhaustMap` toàn cục cho mọi delete nếu P01 và P02 được phép xóa độc lập: lúc P01 đang chạy, P02 có thể bị bỏ.

### 13.2. “Cancel” có nhiều tầng nghĩa

1. **Ngừng quan sát:** RxJS unsubscribe; consumer không nhận emission nữa.
2. **Dừng vận chuyển nếu hỗ trợ:** HTTP client có thể abort request.
3. **Hủy công việc backend:** phải có hợp đồng riêng của server; không suy ra từ client unsubscribe.
4. **Người dùng quyết định hủy lệnh:** business event cần được ghi nhận theo policy.

Một action `loadCancelled` có thể hữu ích cho UI progress, nhưng không tự chứng minh server đã dừng mutation. Với thanh toán/đặt đơn, cần idempotency key, workflow và xử lý trạng thái commit phù hợp thay vì hủy tùy tiện.

### 13.3. Request ID cho state, correlation ID cho trace

Có thể dùng một định danh để liên hệ các pha, nhưng cần hiểu phạm vi:

- **`requestId`**: phân biệt A/B trong state update; reducer từ chối kết quả lỗi thời.
- **`correlationId`**: nối các log/trace frontend–backend cho cùng một tương tác.
- **`entityId`**: xác định thực thể bị tác động.
- **`navigationId`**: mã lượt điều hướng Angular Router; không tự là requestId HTTP.

Đừng so sánh trực tiếp hai namespace ID khác nhau. Nếu cần liên hệ, ghi quan hệ vào metadata được thiết kế rõ:

```ts
interface OperationContext {
  requestId: string;
  correlationId: string;
  entityId: string;
  startedAtIso: string; // Cấp ở boundary, không lấy Date.now trong reducer.
}
```

Khi log, chỉ ghi dữ liệu cần thiết. Không nhúng access token, password, email đầy đủ, nội dung form nhạy cảm hoặc toàn bộ response vào DevTools/telemetry theo thói quen.

## 14. Debuggability tốt còn cần code dễ kiểm thử

Trước khi chọn Store, hãy thử trả lời:

- Có thể xây một state machine thuần, tránh các tổ hợp state không hợp lệ không?
- Có thể điều khiển response A/B bằng `Subject` hoặc `HttpTestingController` mà không dùng timer thật không?
- Có thể test reducer/facade **không cần render DOM** không?
- Có thể test component OnPush bằng Signals hoặc selector fake không?
- Có thể quan sát việc unsubscribe/teardown đúng owner không?
- Có thể mô phỏng một lỗi HTTP rồi retry mà outer event stream còn sống không?

Nếu câu trả lời là có với local state service, việc thêm global Store **chỉ để unit test** có thể không cần thiết.

### 14.1. Một phân ranh giới dễ test

```text
UI event
  |
State service / facade  <-- UNIT TEST state transitions
  |
ProductGateway contract <-- FAKE Observable có điều khiển
  |
HttpProductGateway      <-- HTTP TEST URL/method/body
  |
Backend                 <-- INTEGRATION / CONTRACT TEST

OnPush component        <-- DOM TEST với fake state
NgRx reducer            <-- PURE UNIT TEST
NgRx Effects            <-- TEST với actions$ và fake gateway
```

Có thể dùng `InjectionToken<ProductGateway>` để thay data-access dependency khi test; action Store không phải cách duy nhất tạo seam dễ thay.

### 14.2. Trạng thái theo union dễ test hơn ba boolean

```ts
type LoadState<T> =
  | { kind: 'idle' }
  | { kind: 'loading'; requestId: string }
  | { kind: 'ready'; requestId: string; data: T }
  | { kind: 'error'; requestId: string; message: string };
```

Với union:

- Không thể vừa `idle` vừa `ready` trong cùng một state.
- Khi `ready`, TypeScript biết có `data`.
- Mỗi transition có thể được assert rõ.
- Trace log có thể ghi `old.kind -> new.kind` và request ID mà không cần serialize toàn bộ payload.

Đây là lợi ích **mô hình dữ liệu**, không phụ thuộc chọn NgRx hay local service.

## 15. Quy ước observability trước khi mở rộng state

Nếu dự án cần debug nhiều thao tác, thống nhất một **schema event/log** nhỏ thay vì log tùy hứng.

```ts
type SafeUiTrace = {
  name:
    | 'product.search.started'
    | 'product.search.succeeded'
    | 'product.search.failed';
  requestId: string;
  entityType: 'product';
  queryLength: number;   // Không log nguyên từ khóa nếu nhạy cảm.
  durationMs?: number;
  errorKind?: 'network' | 'permission' | 'server' | 'unknown';
};
```

Một `TraceSink` có thể được inject vào service/Effect:

```ts
import { InjectionToken } from '@angular/core';

export interface TraceSink {
  record(event: SafeUiTrace): void;
}

export const TRACE_SINK =
  new InjectionToken<TraceSink>('TRACE_SINK');
```

Test cung cấp fake sink, assert request A đã bắt đầu, B đã thay A và response cũ không được commit. Production adapter có thể đưa event vào telemetry được cấu hình theo chính sách tổ chức.

### 15.1. Không log trong reducer để “dễ debug”

Reducer nên thuần:

```ts
// Tránh đặt network/logging side effect trực tiếp trong reducer.
on(orderLoaded, (state, action) => {
  // Chỉ tạo state mới, không gọi telemetry.send(...).
  return nextState;
});
```

Ghi telemetry tại boundary event/service/Effect phù hợp. Tác vụ observability nên có chính sách sample/redact và khả năng tắt khi cần; không nên làm reducer không còn deterministic.

### 15.2. Những dữ liệu không nên có trong action/state log

- Token, secret, password.
- Payload PII không cần thiết cho debug.
- Raw exception/stack trace có thông tin riêng tư.
- Số thẻ, dữ liệu thanh toán, nội dung người dùng nhạy cảm.
- Toàn bộ response của API chỉ để biết request thành công hay thất bại.

Nếu cần trace, thường đủ `operationName + entityId + requestId + outcome + error category`. Audit đầy đủ và được phép lưu phải đi qua backend với chính sách truy cập/retention riêng.

## 16. Đưa state vào URL, cache, service hay Store?

Một thói quen hữu ích là chọn **nguồn có thẩm quyền tự nhiên** trước khi chọn thư viện.

### 16.1. URL là state có thể bookmark

Nếu người dùng gửi đường dẫn `/products?category=keyboard&page=2`, filter và page ở URL giúp deep link, refresh và back/forward hoạt động. Component đọc `queryParamMap` và tạo query từ đó. Không cần cả URL lẫn Store giữ hai phiên bản filter writable rồi đồng bộ hai chiều tùy ý.

### 16.2. Server cache khác operation state

Một query cache có thể giữ `products['category=keyboard&page=2']` với thời hạn, dữ liệu cũ và refresh policy. Nhưng nút “Xóa P01” còn cần `deleteById['P01']` để biết thao tác nào đang chờ và lỗi thuộc hàng nào. Không dùng cùng một boolean toàn cục cho mọi request.

### 16.3. NgRx Store không phải mặc định cho cache HTTP

Khi cần entities dùng lại xuyên feature, NgRx entity state có thể hiệu quả. Tuy nhiên, nếu nhu cầu chính là stale time, refetch theo focus, request deduplication và invalidation theo query key, hãy đánh giá một **query/data layer** có chính sách đó. Store tự xây cũng được, nhưng phải dự trù công sức thực hiện/kiểm thử toàn bộ các chính sách.

### 16.4. Persistence không tự đến khi chọn Store

LocalStorage và IndexedDB có thể giữ dữ liệu qua refresh theo policy, nhưng không thay thế server authority và không nên lưu dữ liệu nhạy cảm thiếu mã hóa/quản lý vòng đời. Sync nhiều tab/thiết bị đòi giao thức khác. “Muốn giữ giỏ hàng sau reload” **không tự động** có nghĩa “dùng NgRx”.

## 17. Ba tình huống quyết định công nghệ

### Tình huống A — Dialog chọn nhãn

**Yêu cầu:** có một dialog chọn nhãn. Khi đóng dialog, lựa chọn được trả cho parent; rời trang thì không cần giữ.

Đánh giá:

- Chia sẻ: chỉ dialog/parent.
- Truy vết: không cần lịch sử từng click.
- Debug: test phương thức `select` và output value là đủ.
- Vòng đời: ngắn.
- Async: không có.

**Chọn:** local Signal hoặc form control. Nếu cần parent và child đọc cùng state, có thể truyền input/output hoặc service theo component. NgRx actions cho từng thao tác chọn nhãn thường quá mức.

### Tình huống B — Dashboard đơn hàng nhiều tab trong cùng feature

**Yêu cầu:** tab danh sách, tab thống kê và panel chi tiết cùng dùng filter; các tab tồn tại khi chuyển qua lại; GET có thể chạy song song.

Đánh giá:

- Chia sẻ: trong một feature.
- Truy vết: cần biết filter nào tạo request, chưa cần hành trình toàn ứng dụng.
- Debug: race request, stale data, keyed cache.
- Vòng đời: tới khi feature route bị hủy.

**Chọn:** route-scoped facade/SignalStore; state filter có owner, HTTP/query layer theo key, request ID hoặc RxJS policy rõ. Chỉ nâng lên global Store nếu có thêm consumer xuyên feature và action history thực sự tạo lợi ích.

### Tình huống C — Xác nhận đơn qua nhiều màn hình

**Yêu cầu:** đơn có thể được mở ở danh sách, chi tiết và màn hình xử lý; nhiều action có thể yêu cầu xác nhận; team cần xem chuỗi action khi lỗi production; backend phải biết ai xác nhận.

Đánh giá:

- Chia sẻ: xuyên feature.
- Truy vết client: cao, nhiều nguồn dispatch.
- Debug: action sequence + request correlation.
- Async: nhiều command, timeout và kết quả đến muộn.
- Audit: backend phải ghi commit.

**Chọn:** đánh giá NgRx Store/Effects hoặc một feature store có event trace đủ mạnh; định nghĩa action/metadata/reducer invariants. **Song song**, thiết kế audit trên backend. DevTools client là hỗ trợ điều tra, không thay audit.

### Tình huống D — Danh sách đã tải ở nhiều nơi

**Yêu cầu:** một API sản phẩm được ba màn hình đọc; dữ liệu cần cache 30 giây và làm mới khi cập nhật sản phẩm.

Đánh giá:

- Vấn đề chính: freshness/invalidation, không phải lịch sử click.
- Chia sẻ: chỉ đọc dữ liệu.
- Debug: cần biết cache hit/miss, response/error.

**Chọn:** data/query cache có key và invalidation. NgRx entities có thể là lựa chọn nếu đã là nguồn server state của ứng dụng, nhưng phải thiết kế refresh policy. Một global action store không tự có TTL 30 giây.

## 18. Kiểm thử local state mà không cần Store

Với `ProductSearchState` ở phần 9, dùng `HttpTestingController` và thời gian ảo để kiểm “mới nhất thắng”. Do có `timer(250)`, trong test dưới đây dùng `fakeAsync/tick` để điều khiển thời gian.

```ts
import { TestBed, fakeAsync, tick } from '@angular/core/testing';
import { provideHttpClient } from '@angular/common/http';
import {
  HttpTestingController, provideHttpClientTesting
} from '@angular/common/http/testing';
import { ProductSearchState } from './product-search.state';

describe('ProductSearchState', () => {
  beforeEach(() => {
    TestBed.configureTestingModule({
      providers: [
        provideHttpClient(),
        provideHttpClientTesting(),
        ProductSearchState
      ]
    });
  });

  it('query mới hủy GET cũ và chỉ ghi kết quả mới', fakeAsync(() => {
    const state = TestBed.inject(ProductSearchState);
    const httpMock = TestBed.inject(HttpTestingController);

    state.search('old');
    tick(250);
    const first = httpMock.expectOne(request =>
      request.url === '/api/products' &&
      request.params.get('q') === 'old'
    );

    state.search('new');
    expect(first.cancelled).toBeTrue();
    expect(state.state()).toEqual({
      kind: 'loading',
      query: 'new'
    });

    tick(250);
    const second = httpMock.expectOne(request =>
      request.params.get('q') === 'new'
    );

    second.flush([{ id: 'P02', name: 'Mới' }]);

    expect(state.state()).toEqual({
      kind: 'ready',
      query: 'new',
      items: [{ id: 'P02', name: 'Mới' }]
    });

    httpMock.verify({ ignoreCancelled: true });
  }));
});
```

Test không cần NgRx hay state log toàn cục để phát hiện stale response. Nó chứng minh **đúng quy tắc concurrency**, vì request cũ đã bị hủy phía HTTP client.

### 18.1. Test query rỗng không gọi HTTP

```ts
it('query rỗng về idle và không gọi API', fakeAsync(() => {
  const state = TestBed.inject(ProductSearchState);
  const httpMock = TestBed.inject(HttpTestingController);

  state.search('   ');
  tick(300);

  expect(state.state()).toEqual({ kind: 'idle' });
  httpMock.expectNone(req => req.url === '/api/products');

  httpMock.verify();
}));
```

### 18.2. Test lỗi không giết luồng retry

```ts
it('lỗi GET rồi retry vẫn tải lại cùng query', fakeAsync(() => {
  const state = TestBed.inject(ProductSearchState);
  const httpMock = TestBed.inject(HttpTestingController);

  state.search('angular');
  tick(250);
  httpMock.expectOne('/api/products?q=angular').flush(
    { message: 'Unavailable' },
    { status: 503, statusText: 'Service Unavailable' }
  );

  expect(state.state().kind).toBe('error');

  state.retry();
  tick(250);

  const retry = httpMock.expectOne('/api/products?q=angular');
  retry.flush([{ id: 'P03', name: 'Angular book' }]);

  expect(state.state().kind).toBe('ready');
  httpMock.verify();
}));
```

`catchError` nằm trong inner request nên lần thử lại còn hoạt động. Đây là một **tính chất hệ thống cần test**, không phụ thuộc có Store hay không.

## 19. Kiểm thử reducer và action trace với NgRx

### 19.1. Reducer không nhận response cũ

```ts
import {
  orderSelected, orderLoaded
} from './orders.actions';
import {
  initialOrderState, orderDetailReducer
} from './orders.reducer';

it('response A không ghi đè lựa chọn B', () => {
  let state = orderDetailReducer(
    initialOrderState,
    orderSelected({ orderId: 'A', requestId: 'r1' })
  );

  state = orderDetailReducer(
    state,
    orderSelected({ orderId: 'B', requestId: 'r2' })
  );

  // A đến muộn sau khi B đã được chọn.
  state = orderDetailReducer(
    state,
    orderLoaded({
      orderId: 'A',
      requestId: 'r1',
      order: { id: 'A', status: 'confirmed' }
    })
  );

  expect(state.selectedId).toBe('B');
  expect(state.order).toBeNull();
  expect(state.load).toEqual({
    kind: 'loading',
    requestId: 'r2'
  });
});
```

Đây là test **thuần và quyết định**: không cần TestBed, HTTP, fake timer hay DevTools. Action log có thể bổ trợ điều tra, nhưng reducer guard mới là thứ **ngăn lỗi xảy ra**.

### 19.2. Test Effect không đồng nghĩa test reducer

Khi test Effect, cấp `Actions` giả và gateway/HTTP fake; assert action `orderLoaded/orderLoadFailed` đúng `requestId`. Khi test reducer, chỉ truyền actions như hàm thuần. Khi test component, có thể cấp `MockStore`/selector values để kiểm DOM OnPush.

Đừng chỉ thấy DevTools hiện action `orderLoaded` rồi kết luận UI đã render đúng: selector, identity, signal notification và template vẫn phải được kiểm.

### 19.3. Khi nào thêm integration test?

Khi bug xuất hiện ở ranh giới:

- Router thay `selectedOrderId` nhưng Store chưa cập nhật đúng.
- Effect/HTTP đã dispatch result, reducer chặn nhầm request ID.
- Store đúng nhưng component OnPush hiển thị snapshot cũ.
- Cache đã invalidated nhưng query layer không refetch.

Một test unit cho từng phần và một vài integration tests ở **đúng ranh giới** thường hiệu quả hơn một E2E khổng lồ chỉ kiểm màn hình cuối.

## 20. Quy trình chuyển từ local state lên store mà không viết lại toàn bộ

Khi nhu cầu thay đổi, ưu tiên migration **theo feature và theo ownership**.

### Bước 1 — Ghi lại những state đang có

Lập bảng `state / owner / readers / writers / lifecycle / source of truth / async jobs`. Xác định các bản sao trùng tên, cờ loading dùng chung và state hoàn toàn dẫn xuất.

### Bước 2 — Đặt API thao tác có ý nghĩa

Thay vì component tự làm `service.subject.next(...)` hoặc `service.state.set(...)` ở mọi nơi, tạo methods:

```ts
selectOrder(orderId: string): void;
refreshOrder(): void;
confirmOrder(orderId: string): void;
clearSelection(): void;
```

Đây là điểm có thể chuyển sang dispatch actions sau này mà **template và component không cần biết mọi chi tiết Store**.

### Bước 3 — Tách side effects khỏi phép dẫn xuất

HTTP, retry, timer, router navigation không nằm trong `computed` hoặc reducer. Đặt chúng ở service/Effect có owner. Giữ phép biến đổi state thuần để test dễ.

### Bước 4 — Đưa phần có nhu cầu chia sẻ thực sự lên trước

Ví dụ chuyển `selectedOrderId` và `orderLoad` sang một shared feature store, nhưng giữ `isDialogOpen` và draft input ở component. Không di dời toàn bộ UI state chỉ vì “đã chọn NgRx”.

### Bước 5 — Giữ một source of truth trong giai đoạn chuyển đổi

Không để cả local facade và NgRx Store cùng có quyền ghi một `selectedId` mà không có hướng dữ liệu. Chọn một bên authoritative, bên còn lại chỉ **select/derive** hoặc theo một adapter một chiều.

### Bước 6 — Thêm observability và test trước khi mở rộng

Đặt tên action nhất quán, correlation metadata an toàn, test request A/B và error/retry. Nếu việc chuyển lên Store không giúp giải quyết nhu cầu chia sẻ/debug đã liệt kê, xem lại quyết định thay vì tiếp tục triển khai theo quán tính.

### Bước 7 — Kiểm toán lại khi requirement đổi

Một local state dùng tốt hôm nay vẫn có thể cần sống qua nhiều route trong quý sau. Kiến trúc tốt là kiến trúc **đổi được ranh giới với chi phí có kiểm soát**, không phải đoán trước mọi nhu cầu rồi xây global state từ đầu.

## 21. Những bẫy thường gặp khi chọn store

| Bẫy | Vì sao sai | Cách tránh |
|---|---|---|
| “Dự án lớn phải có NgRx cho mọi biến” | Không phân biệt UI state cục bộ và shared domain state | Đánh giá từng state/feature |
| Đưa `isOpen` của modal vào global Store | Nhiều boilerplate, lifetime bị nâng quá mức | Local Signal hoặc component-scoped service |
| Dùng một BehaviorSubject public cho nhiều writer | Không rõ ai có quyền `next` | Private source + read-only API + methods |
| Coi action log là business audit | Client log không bền, có thể sửa, không chứng minh commit | Backend audit với actor/outcome |
| Bật DevTools log toàn bộ dữ liệu production | Có thể lộ PII và tăng overhead | Dev-only, redact, giới hạn log |
| Cho Store giữ bản sao URL không đồng bộ | Back/forward/redirect làm lệch selected ID | Chọn URL hoặc Router-Store contract rõ |
| Coi `shareReplay(1)` là entity cache theo mọi ID | Không có key, TTL, invalidation tự động | Query cache policy hoặc Store keyed |
| Dùng `computed` để phát command | Lazy/coalescing, không ghi mọi event | Event stream/action |
| Dùng `effect` để chép state giữa hai writable sources | Vòng cập nhật, source of truth mơ hồ | Derived computed hoặc một chiều rõ |
| Dùng `switchMap` cho POST quan trọng | Client unsubscribe không chắc rollback backend | Policy command, idempotency, server status |
| Dùng `exhaustMap` toàn cục cho nhiều entity ID | Bỏ command của ID khác | Concurrency theo key |
| Một `isLoading` cho GET, POST, DELETE | Request hoàn tất sớm tắt trạng thái request khác | Operation state riêng |
| Reducer ghi `Date.now()`/gọi HTTP | Không còn thuần, replay/test khó đoán | Timestamp tại boundary, HTTP trong Effects |
| Stale response được commit vì không có request ID | B cập nhật trước, A trả sau ghi đè | `switchMap` và/hoặc guard generation |
| Đưa server entities vào Store nhưng không invalidation | Có cache cũ lâu vô hạn | Chính sách freshness/mutation rõ |
| Giữ service `root` dù state theo user/tenant | State cũ có thể tồn tại sau đổi quyền | Reset theo auth/tenant hoặc scope phù hợp |
| Test chỉ assert giá trị cuối | Bỏ sót race, cancellation, lỗi riêng | Test chuyển trạng thái và thứ tự |
| Chọn công nghệ chỉ vì team quen | Không trả lời yêu cầu chia sẻ/trace/debug | Decision record với tiêu chí và trade-offs |

## 22. Bài tập tự thực hành

### Bài A — Chọn mức state cho một màn hình nhỏ

Một trang báo cáo có:

- `activeTab` dùng duy nhất trong trang.
- `sortOrder` phải được bookmark bằng URL.
- `reportData` lấy từ API theo ngày và loại báo cáo.
- Nút `export` thực hiện tác vụ phía server, có thể tiếp tục sau khi rời trang.

Hãy đề xuất **owner** cho bốn loại state, không mặc định dùng một global Store cho tất cả.

<details>
<summary>Đáp án bài A</summary>

- `activeTab`: local Signal trong component nếu không cần giữ khi rời trang.
- `sortOrder`: URL/query params là nguồn có thẩm quyền cho deep link; component có thể dẫn xuất state từ Router.
- `reportData`: server/query cache hoặc feature data service có key gồm ngày, loại báo cáo, sort nếu sort ảnh hưởng response; quy tắc stale/invalidation rõ.
- `export`: job/backend hoặc service/Store có owner sống lâu hơn component nếu cần theo dõi sau khi rời trang; job ID và trạng thái server mới là nguồn có thẩm quyền. Nếu cần audit ai export, backend ghi log theo policy.

Một global Store có thể hỗ trợ một phần shared state, nhưng không thay URL, cache policy hoặc job tracker backend.

</details>

### Bài B — Truy vết nào cần backend?

Nhóm hỗ trợ nói: “Cần chứng minh ai đã xác nhận đơn #124, lúc nào và việc đó có được commit không.” Một lập trình viên đề xuất bật NgRx DevTools và lưu action `confirmRequested`.

Hãy chỉ ra ít nhất ba điểm thiếu, rồi thiết kế sơ bộ dữ liệu cần ghi.

<details>
<summary>Đáp án bài B</summary>

Action `confirmRequested` chỉ cho biết **client phát ý định**. Nó không chứng minh người thực hiện đã được xác thực, backend đã chấp nhận hoặc giao dịch đã commit. Log DevTools không bền và có thể bị người dùng sửa/mất; nó không thay thế audit theo chính sách.

Backend cần ghi tối thiểu thông tin được phép lưu như `actorId`, `orderId`, operation, thời điểm server, kết quả commit, version trước/sau hoặc domain event ID, cùng correlation/request ID để nối trace. Quyền đọc và thời hạn lưu audit phải được định nghĩa. Client có thể gửi correlation ID và nhận response có domain event ID, nhưng server vẫn là nguồn bằng chứng.

</details>

### Bài C — Debug request A/B không phụ thuộc chọn Store

Một component chọn đơn A rồi B rất nhanh. Request B trả trước, A trả sau. UI cuối cùng hiển thị A.

1. Lỗi có thể nằm ở đâu?
2. Có cần chuyển sang NgRx mới sửa được không?
3. Nếu đã dùng NgRx, reducer phải kiểm gì?
4. Test nào chứng minh đã sửa đúng?

<details>
<summary>Đáp án bài C</summary>

1. Có thể pipeline dùng `mergeMap` hoặc subscribe độc lập mà không hủy/guard response cũ; cũng có thể query cache đặt sai key hoặc reducer không kiểm request ID.
2. **Không bắt buộc.** Local RxJS `switchMap` cho “selection mới nhất thắng”, hoặc request generation guard, đủ giải quyết trong nhiều trường hợp.
3. Reducer cần kiểm `selectedId`, `requestId` hiện hành (hoặc version) trước khi chấp nhận `orderLoaded`.
4. Test cố tình cho A pending, kích hoạt B, hoàn tất B trước rồi A sau; assert state/DOM cuối là B, request A đã unsubscribe nếu dùng `switchMap`, và action A muộn không ghi đè state nếu reducer guard.

</details>

### Bài D — Chấm điểm và đưa ra quyết định có điều kiện

Một workflow duyệt yêu cầu tồn tại trên ba route, có hai team cùng phát actions, một số request có thể hoàn tất sai thứ tự, và nhóm sản phẩm muốn DevTools theo dõi vì sao trạng thái `approved` xuất hiện.

1. Chấm sơ bộ năm chiều theo bảng ở phần 8.
2. Công cụ nào đáng cân nhắc?
3. State nào vẫn nên giữ local?
4. Những yêu cầu nào **không** thể chỉ nhờ store giải quyết?

<details>
<summary>Đáp án bài D</summary>

Một đánh giá hợp lý: chia sẻ `2`, vòng đời `2`, truy vết client `2`, async `2`, debug `2` → tổng **10/10** theo heuristic. NgRx Store + Actions/Effects/Selectors đáng cân nhắc để chuẩn hóa action, reducer bất biến, request ID và debug sequence. Một feature SignalStore cũng có thể phù hợp nếu observability theo công cụ/plugin dự án đáp ứng thực chất yêu cầu.

Các state như `isHelpTooltipOpen`, focus và touched/dirty của một form riêng vẫn có thể local. Store không tự cung cấp **backend audit**, persistence xuyên tab/thiết bị, kiểm soát quyền, hủy transaction trên server hay cache freshness; phải có hợp đồng cho từng yêu cầu đó. Điểm 10/10 là **gợi ý thảo luận**, không phải luật bắt buộc chọn NgRx.

</details>

## 23. Checklist ra quyết định trước khi chọn store

**Phân loại và ownership**

- [ ] Đã liệt kê state **UI cục bộ / dẫn xuất / server / operation / event**?
- [ ] Mỗi state có **một nguồn có thẩm quyền** rõ ràng?
- [ ] Giá trị có thể `computed` từ nguồn hiện hữu đã tránh lưu bản sao writable?
- [ ] URL có phù hợp làm nguồn state cho filter/ID có deep link không?
- [ ] Đã xác định readers, writers và component/route/root lifetime?

**Chia sẻ và cache**

- [ ] Có thực sự nhiều component/route **cùng cần một bản state**?
- [ ] Nếu chỉ cùng đọc HTTP response, đã đánh giá query/cache layer thay vì toàn bộ global Store?
- [ ] Dữ liệu server có key, freshness, invalidation và cleanup theo user/tenant?
- [ ] State có cần tồn tại sau reload/qua tab/thiết bị không? Nếu có, có cơ chế ngoài client Store?
- [ ] Khi component destroy, subscription/job nào phải tiếp tục và ai sở hữu chúng?

**Truy vết và debug**

- [ ] “Truy vết” nghĩa là dev action log, operational tracing hay backend audit?
- [ ] Cần những metadata nào: requestId, correlationId, entityId, actor, outcome?
- [ ] Có tránh log token/PII/payload nhạy cảm vào actions/DevTools?
- [ ] Nếu cần backend audit, đã thiết kế record kết quả commit và quyền truy cập?
- [ ] Có thể tái hiện bug bằng chuỗi events với fake HTTP, không cần thời gian thật?
- [ ] Actions/reducers thật sự làm việc debug dễ hơn hay chỉ thêm boilerplate?

**Đúng hành vi async**

- [ ] Đã chọn `switchMap/exhaustMap/concatMap/mergeMap` theo từng loại command?
- [ ] Response cũ có bị hủy subscription hoặc bị request ID guard từ chối?
- [ ] `loading/error` có phạm vi operation/key, không dùng một boolean cho mọi tác vụ?
- [ ] Có phân biệt client unsubscribe với backend đã hủy nghiệp vụ?
- [ ] HTTP/Effects và reducers/computed có phân ranh giới side effects rõ?

**Kiểm thử và thay đổi kiến trúc**

- [ ] Reducer/state transitions được test thuần khi có thể?
- [ ] Data-access dependency có thể thay bằng fake và `HttpTestingController`?
- [ ] Component OnPush nhận state qua Signal/AsyncPipe/selector rõ ràng?
- [ ] Nếu nâng state lên Store, đã giữ một owner và tránh sync hai chiều tùy ý?
- [ ] Có ghi **lý do, trade-off và điều kiện xem lại quyết định** cho feature này?

**Ghi nhớ:** lựa chọn store phải là **kết quả của yêu cầu**, không phải sở thích mặc định. **Local Signals** tốt khi state gần UI và sống ngắn; **injectable facade/SignalStore** phù hợp với feature state có nhiều consumer nhưng owner rõ; **NgRx Store + Actions/Effects** đáng giá khi nhiều nguồn thay đổi state, cần history action và quy tắc cập nhật dễ kiểm tra; **query cache** phù hợp khi vấn đề chính là server data freshness. Và quan trọng nhất: **client action log không phải backend audit**. Thiết kế đúng vòng đời, source of truth, request identity và khả năng kiểm thử sẽ giúp state dễ debug dù chọn công cụ nào.

---

### Tài liệu tham khảo

- [Angular — Signals](https://angular.dev/guide/signals): `signal`, `computed` và cập nhật state phản ứng.
- [Angular — Dependency injection](https://angular.dev/guide/di): scope provider và vòng đời dịch vụ.
- [Angular — RxJS interop](https://angular.dev/ecosystem/rxjs-interop): `toSignal`, `toObservable` và `takeUntilDestroyed`.
- [Angular — HTTP client](https://angular.dev/guide/http): request Observable, error handling và hủy subscription.
- [NgRx — Store](https://ngrx.io/guide/store): Actions, Reducers, Selectors và Store.
- [NgRx — Effects](https://ngrx.io/guide/effects): điều phối side effects từ actions.
- [NgRx — SignalStore](https://ngrx.io/guide/signals/signal-store): quản lý state theo Signals trong NgRx.
- [NgRx — Store DevTools](https://ngrx.io/guide/store-devtools): quan sát actions/state khi debug.
- [RxJS — Operators](https://rxjs.dev/guide/operators): `switchMap`, `exhaustMap`, `concatMap` và `mergeMap`.
