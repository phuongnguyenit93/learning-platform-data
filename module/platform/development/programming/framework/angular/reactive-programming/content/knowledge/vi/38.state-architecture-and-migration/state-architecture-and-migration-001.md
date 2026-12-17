# Khảo sát luồng dữ liệu hiện có trước khi thay đổi công nghệ

Thay đổi một ứng dụng Angular từ các `subscribe()` thủ công sang `AsyncPipe`, từ RxJS sang Signals, hoặc từ service cục bộ sang NgRx có thể làm code ngắn hơn. Nhưng nếu chưa hiểu **dữ liệu đi từ đâu, ai được phép cập nhật và consumer nào phụ thuộc vào nó**, cuộc di trú có thể tạo HTTP trùng, mất xử lý lỗi, hủy sai request hoặc hiển thị trạng thái cũ.

Trong module **ANGULAR_REACTIVE_PROGRAMMING**, chúng ta tổ chức trạng thái và luồng sự kiện bằng **Signals, RxJS và NgRx**, kết hợp dữ liệu đồng bộ/bất đồng bộ, quản lý đăng ký, hủy yêu cầu cũ và kiểm thử chuyển đổi trạng thái. Bài thuộc chương **Di trú và kiến trúc**, tập trung vào công việc phải hoàn tất **trước khi chọn hoặc thay thế công nghệ**: khảo sát và ghi nhận thực tế vận hành của một luồng dữ liệu.

Một cuộc khảo sát thành công phải trả lời được: **đầu vào nào tạo thay đổi, trạng thái nào là nguồn sự thật, dữ liệu đi qua những bước nào, request có thể bị hủy ra sao, và điều gì bắt buộc phải giữ đúng sau di trú?**

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Lập bản đồ một luồng dữ liệu Angular từ **event → chuyển đổi → side effect → state → consumer**.
2. Xác định **source of truth**, trạng thái suy ra, nơi đang ghi dữ liệu và các bản sao có thể lệch nhau.
3. Kiểm kê `Observable` cold/hot, `signal`, `computed`, store NgRx, `AsyncPipe`, `toSignal`, subscription thủ công và phạm vi DI.
4. Phát hiện HTTP trùng, race condition, stale response, loading sai, error stream bị chết và subscription không được dọn.
5. Định nghĩa **baseline hành vi** và viết characterization tests trước khi sửa kiến trúc.
6. Lập ma trận phụ thuộc, rủi ro và tiêu chí chọn đích di trú mà không làm mất hợp đồng hành vi hiện có.

## 1. Vì sao phải khảo sát trước khi di trú?

Hãy tưởng tượng màn hình danh sách sản phẩm có bộ lọc, phân trang và nút làm mới. Người dùng gõ nhanh hai từ khóa, chuyển sang trang khác rồi quay lại. Trong code, trạng thái có thể đang nằm đồng thời ở:

- `FormControl` lưu giá trị người dùng nhập.
- URL query params lưu bộ lọc để chia sẻ đường dẫn.
- `BehaviorSubject` của service lưu bộ lọc hiện hành.
- `Observable` HTTP phát dữ liệu từ backend.
- `signal` trong component lưu response gần nhất.
- NgRx store lưu entity và trạng thái loading.
- Một bộ nhớ đệm `shareReplay` phục vụ consumer đến sau.

Có thể tất cả đều cần thiết, cũng có thể vài nơi chỉ là bản sao. Nếu chỉ nhìn một component rồi chuyển `BehaviorSubject` thành `signal`, bạn chưa trả lời được **bản nào mới là dữ liệu chuẩn** và **ai có quyền phát thay đổi**.

Ví dụ triệu chứng sau di trú:

| Triệu chứng | Nguyên nhân có thể đã có từ trước hoặc mới xuất hiện |
| --- | --- |
| Hai widget hiển thị dữ liệu khác nhau | Có nhiều nguồn sự thật, một widget không nhận cập nhật |
| Gõ từ khóa mới nhưng kết quả cũ xuất hiện sau | Request cũ ghi state sau request mới; thiếu quy tắc cạnh tranh |
| Spinner tắt khi HTTP mới còn chờ | Teardown/finalize request cũ ghi vào loading chung |
| Chuyển route rồi HTTP vẫn chạy | Subscription hoặc shared source sống quá vòng đời |
| Hai GET giống nhau | Nhiều consumer subscribe nguồn cold hoặc tạo pipeline riêng |
| F5 làm mất filter | Filter chỉ nằm trong memory, không được đồng bộ với URL |
| Refresh hiển thị kết quả cache cũ | Không có quy tắc invalidation hoặc TTL phù hợp |
| Lỗi HTTP xảy ra một lần rồi không tìm tiếp được | `catchError` đặt sai vị trí làm outer stream kết thúc |

Khảo sát giúp phân biệt ba nhóm việc: **hành vi đang đúng và phải giữ**, **lỗi hiện có cần ghi nhận**, và **điều mới muốn cải thiện**. Không nên ngầm biến việc đổi công nghệ thành một đợt thay đổi nghiệp vụ chưa được thống nhất.

## 2. Chọn một luồng nghiệp vụ làm ranh giới khảo sát

Đơn vị khảo sát hữu ích nhất thường là **một hành trình người dùng có đầu vào và kết quả quan sát được**, không phải cả thư mục hoặc toàn bộ ứng dụng.

Ví dụ: *Người dùng tìm kiếm sản phẩm*.

**Điều kiện ban đầu:** Trang danh sách được mở, từ khóa rỗng, chưa có kết quả hoặc đang hiển thị dữ liệu mặc định theo thiết kế.

**Các hành động cần truy vết:**

1. Mở trang trực tiếp bằng URL chứa từ khóa.
2. Gõ từ khóa `an`.
3. Đổi nhanh thành `angular` trước khi HTTP cũ trả về.
4. Đợi request hiện hành thành công.
5. Thử trường hợp HTTP thất bại và tìm lại.
6. Chuyển khỏi trang rồi quay lại.
7. Mở cùng dữ liệu ở hai vùng UI hoặc hai component.

**Các điểm quan sát:** input, URL, loading/error, danh sách hiển thị, số request, request bị hủy, dữ liệu trong store và các subscription còn sống.

Với luồng có cập nhật dữ liệu, bổ sung thao tác tạo/sửa/xóa và kiểm tra cache/selector được cập nhật. Với WebSocket hoặc polling, bổ sung mất kết nối, kết nối lại, component bị hủy và giới hạn dữ liệu được giữ.

### Đầu ra tối thiểu của khảo sát

Một hồ sơ luồng dữ liệu nên có:

- **Sơ đồ luồng** và ranh giới giữa UI, service, API, store.
- **Bảng trạng thái** nêu nguồn sự thật, người ghi và người đọc.
- **Ma trận sự kiện → chuyển đổi trạng thái**.
- **Danh sách side effect** như HTTP, timer, navigation, local storage.
- **Danh sách subscription và vòng đời**.
- **Bằng chứng thực tế**: log, Network trace, test, quan sát UI.
- **Các bất biến** phải giữ sau migration cùng vấn đề chưa xác minh.

## 3. Vẽ bản đồ luồng dữ liệu, không chỉ sơ đồ class

Bước đầu tiên là vẽ đường đi **từ thao tác đến kết quả**, kể cả nhánh lỗi và hủy.

```mermaid
flowchart LR
    UI["Người dùng nhập / chuyển trang"] --> F["FormControl hoặc signal"]
    URL["URL query params"] --> F
    F --> OP["debounce / distinct / switchMap"]
    OP --> H["HttpClient: GET /api/products"]
    H --> ST["State: loading / data / error"]
    ST --> VIEW["Template / derived signals / selectors"]
    ST --> CACHE["Cache hoặc store (nếu có)"]
    VIEW --> UI
    OP -.-> CAN["Hủy subscription cũ"]
    H -.-> ERR["Lỗi HTTP"]
    ERR --> ST
```

Đây là **sơ đồ giả định để bắt đầu hỏi**, chưa phải kết luận ứng dụng thực tế đang làm đúng các bước đó. Trong khi khảo sát, hãy thay từng khối bằng **vị trí code và đường gọi được xác nhận**.

Đối với mỗi cạnh, ghi lại:

| Câu hỏi | Ví dụ câu trả lời cần thu thập |
| --- | --- |
| Ai phát event? | `searchControl.valueChanges`, route param, action `searchRequested` |
| Giá trị có được chuyển đổi? | `trim`, `debounceTime(250)`, `distinctUntilChanged` |
| Cạnh có đồng bộ không? | Signal/computed đồng bộ khi đọc; HTTP bất đồng bộ |
| Có lọc hoặc bỏ sự kiện? | `filter`, `distinctUntilChanged`, `exhaustMap` |
| Có side effect? | `HttpClient.get`, `router.navigate`, ghi storage |
| Có thể hủy được không? | `switchMap`, `takeUntilDestroyed`, `AsyncPipe` |
| Ai nhận kết quả? | NgRx reducer, Signal, template hoặc hai consumer khác nhau |
| Thất bại đi đâu? | State `error`, toast, log, global handler |
| Giá trị cũ còn được giữ? | `shareReplay(1)`, entity store, cache theo query |

Khảo sát bằng class diagram thuần không trả lời được khi nào Observable chạy hoặc cách request bị hủy. Hãy ưu tiên **dòng thời gian và quyền sở hữu trạng thái**.

## 4. Xác định source of truth và bản sao suy ra

Một giá trị xuất hiện tại nhiều nơi không đồng nghĩa có nhiều nguồn sự thật. Vấn đề là **nơi nào có quyền quyết định giá trị hiện hành**.

Ví dụ một màn hình sản phẩm:

| Dữ liệu | Source of truth cần xác minh | Có thể là dữ liệu suy ra | Ai được phép ghi? |
| --- | --- | --- | --- |
| Từ khóa để chia sẻ link | URL query param hoặc form theo thiết kế | Chuỗi hiển thị trong header | Router/user event |
| Danh sách sản phẩm từ server | Backend, entity cache/store phía client | Danh sách lọc, số lượng | HTTP success/reducer |
| Trang đang chọn | URL query param hoặc state page | Label "Trang 2/10" | Navigation/event |
| Tổng giá trị giỏ hàng | Dòng sản phẩm và số lượng | `computed(total)`/selector | Reducer hoặc hàm cập nhật giỏ |
| Loading tìm kiếm | Request **hiện hành** | `isLoading` từ union state | Luồng request được chấp nhận |
| Trạng thái mở/đóng dialog | Component hoặc feature scope | CSS class | Component event |
| Quyền truy cập | Backend và session được xác thực | `canEdit` selector/computed | Luồng auth/session |

Đừng chọn URL làm nguồn sự thật cho mọi input theo thói quen: với ô nhập nháp, việc ghi URL khi người dùng chưa xác nhận có thể không đúng UX. Điều cần xác định là **hợp đồng hiện có** và đích mong muốn.

### Dấu hiệu có nhiều bản sao dễ lệch nhau

```ts
// Minh hoa anti-pattern, khong phai code mau de sao chep.
const filterControl = new FormControl('', { nonNullable: true });
const filterSubject = new BehaviorSubject('');
const filter = signal('');
// Router van co queryParamMap('q').

// Neu 4 noi duoc ghi doc lap, thu tu cap nhat co the lech nhau.
```

Các câu hỏi cần đặt ra:

1. Khi nhấn Back trên trình duyệt, thành phần nào đổi đầu tiên?
2. Khi input đổi, nơi nào cập nhật route?
3. Có nơi nào tự đặt giá trị lên `filterSubject.next` mà không đi qua form?
4. Một thay đổi có thể vòng ngược thành sự kiện thứ hai không?
5. Nếu hai nguồn lệch nhau, đâu là giá trị được ưu tiên và vì sao?

Một khi xác định được nguồn sự thật, hãy đánh dấu những bản sao chỉ nên là **derived/read-only**, tránh thiết kế lại bằng cách duy trì thêm một bản state cùng quyền ghi.

## 5. Kiểm kê công nghệ **đang có**, kèm vòng đời

Đối với mỗi nguồn, ghi **loại**, **nơi tạo**, **consumer**, **vòng đời** và **cách hủy**. Đây là phần rất dễ bị bỏ qua khi đổi RxJS sang Signal.

| Cơ chế | Nơi thường gặp | Câu hỏi khảo sát |
| --- | --- | --- |
| `HttpClient.get` | Service API | Observable cold? Có nhiều `subscribe` sinh HTTP trùng? |
| `FormControl.valueChanges` | Reactive forms | Ai subscribe? Có unsubscribe theo component? |
| `Subject` / `BehaviorSubject` | Service/feature store | Có ai gọi `next`? Có được cung cấp readonly view? |
| `ReplaySubject` / `shareReplay` | Cache/shared stream | Buffer bao nhiêu? `refCount`? Có stale data? |
| `signal` / `computed` | Component/service | Ai gọi `set/update`? Có mutate object tại chỗ không? |
| `effect` | Component/service | Side effect gì? Có ghi Signal gây vòng lặp không? |
| `toSignal` / `toObservable` | Interop | Conversion tạo một lần hay nhiều lần? Injection context ở đâu? |
| `AsyncPipe` | Template | Có nhiều pipe cùng đọc cold HTTP? |
| `store.select` / selectors | NgRx | Selector chỉ đọc state hay có side effect ẩn? |
| NgRx effects | NgRx | Mỗi action gọi API? Chọn `switchMap/mergeMap/exhaustMap` vì sao? |
| `subscribe` thủ công | Component/service | Ai sở hữu Subscription và hủy khi nào? |
| Router streams | Navigation | Query param, route id và component reuse ảnh hưởng ra sao? |

### Cold, hot và shared stream

`HttpClient` Observable thường là **cold**: mỗi subscription có thể kích hoạt một request mới. Một `Subject` là **hot**: nó phát cho các subscriber hiện tại, không tự gọi HTTP. `shareReplay` có thể chia sẻ subscription và lưu emission gần nhất, nhưng chỉ nếu các consumer dùng **cùng Observable instance**.

Ví dụ cần ghi nhận:

```ts
// Hai subscriber vao nguon cold: co the la 2 GET.
const products$ = api.list();
const a = products$.subscribe();
const b = products$.subscribe();

// Mot instance shareReplay co the chia se 1 GET.
const shared$ = api.list().pipe(
  shareReplay({ bufferSize: 1, refCount: true }),
);
const c = shared$.subscribe();
const d = shared$.subscribe();

// Doan code minh hoa: unsub cac subscription khi ket thuc.
a.unsubscribe();
b.unsubscribe();
c.unsubscribe();
d.unsubscribe();
```

Khi khảo sát, hãy xác định service đang được cung cấp ở `providedIn: 'root'` hay ở `providers` của nhiều component. **Mỗi service instance có thể giữ một cache riêng**; cùng tên field không bảo đảm dùng chung instance.

`toSignal` subscribe Observable ngay khi tạo. Tạo hai `toSignal(api.list())` riêng biệt có thể tạo hai request. Nhưng đọc nhiều lần cùng một Signal **không** tạo thêm HTTP. Đây là thông tin cần đo trước khi gom các consumer lại.

## 6. Dò đường đi bất đồng bộ: thứ tự, cạnh tranh và hủy

Bản đồ luồng phải có **chiều thời gian**. Hai request cùng trả dữ liệu đúng kiểu vẫn có thể cho kết quả sai nếu hoàn tất không theo thứ tự tạo.

Giả sử người dùng tìm kiếm A rồi B:

```mermaid
sequenceDiagram
    participant U as Người dùng
    participant Q as Query stream
    participant H as HttpClient
    participant S as UI state

    U->>Q: q = "an"
    Q->>H: Request A
    S->>S: loading A
    U->>Q: q = "angular"
    Note over Q,H: Cần xác minh thời điểm hủy A
    Q-->>H: unsubscribe A (nếu switchMap đã nhận B)
    Q->>H: Request B
    S->>S: loading B
    H-->>Q: B thành công
    Q->>S: success B
```

**Không tự giả định thời điểm hủy A.** Nếu pipeline có `debounceTime` **trước** `switchMap`, B chưa được chuyển tới `switchMap` trong thời gian debounce; A có thể vẫn chạy cho tới khi B được phát ra. Nếu thời gian chờ nằm **trong nhánh được switchMap tạo ra**, A có thể bị unsubscribe ngay khi input mới tới. Khác biệt này có thể là một phần hợp đồng UX và phải được ghi lại.

Các toán tử cạnh tranh cần nhận diện:

| Toán tử | Khi input/action mới tới | Câu hỏi trước khi đổi |
| --- | --- | --- |
| `switchMap` | Unsubscribe inner cũ, giữ inner mới | Có yêu cầu latest wins không? Thời điểm hủy? |
| `mergeMap` | Nhiều inner chạy đồng thời | Có cần xử lý mọi sự kiện? Giới hạn concurrency? |
| `concatMap` | Xếp hàng, xử lý lần lượt | Có yêu cầu giữ thứ tự thao tác không? |
| `exhaustMap` | Bỏ qua event mới khi inner đang chạy | Người dùng có chấp nhận bỏ lượt bấm mới không? |

Cần kiểm tra cả **loading và error**. `finalize` chạy lúc complete, error **và unsubscribe**; nếu finalize của A đặt `loading = false` sau khi B bật loading, UI có thể tắt spinner sai. Khi khảo sát, ghi rõ cờ loading thuộc **request mới nhất**, **mỗi request**, hay **tổng số request đang hoạt động**.

## 7. Side effect ẩn: HTTP, route, storage, WebSocket và cache

Một luồng có thể có nhiều side effect hơn vị trí `subscribe` lộ rõ.

Ví dụ:

- Một `effect` đọc Signal và tự gọi `subscribe` để tải HTTP.
- Một setter/setter của component gọi `router.navigate`, làm route thay đổi và kích hoạt lại cùng setter.
- Hai nơi dispatch NgRx action `load` khi vào trang.
- Interceptor tự retry request khi gặp lỗi.
- Service có `timer` polling nhưng không dừng khi không còn consumer.
- Một `shareReplay` giữ dữ liệu sau khi HTTP complete; consumer mới chỉ nhận cache, không tạo HTTP mới.
- Component cập nhật dữ liệu nhưng bỏ qua invalidation cache/entity store.

Cần viết **bảng side effect**:

| Nguồn kích hoạt | Side effect | Điều kiện | Ai dọn/hủy? | Phương án khi lỗi |
| --- | --- | --- | --- | --- |
| Query đổi | GET tìm kiếm | Query hợp lệ, qua debounce | `switchMap`/lifecycle | Error state, vẫn tìm tiếp |
| Bấm lưu | POST/PUT | Form hợp lệ | Theo thao tác nghiệp vụ | Hiển thị lỗi, không mất dữ liệu nhập |
| Route param đổi | Tải chi tiết | ID khác | Hủy request ID cũ nếu latest wins | Not found/error |
| App đăng nhập | Tải profile | Có session hợp lệ | Khi logout/đổi session | Xóa dữ liệu nhạy cảm khỏi client |
| Kết nối realtime | WebSocket | Feature đang cần dữ liệu | Khi không còn consumer hoặc logout | Reconnect có kiểm soát |

Bản đồ này giúp thấy **trách nhiệm** phải được giữ sau khi chuyển code. Chẳng hạn chuyển từ NgRx effect sang Signal service nhưng quên retry/error notification thì chức năng đã đổi dù template vẫn render.

### SSR và hydration là một ranh giới riêng khi có

Nếu ứng dụng dùng server-side rendering, hãy khảo sát các request thực hiện ở server và các request sau khi browser hydrate. Hai HTTP có thể không bắt nguồn từ hai `AsyncPipe` trong browser; thiếu chuyển dữ liệu server → client hoặc chính sách cache cũng có thể gây tải lại. Đừng tự kết luận từ một ảnh Network duy nhất; đánh dấu rõ môi trường chạy trước khi tối ưu.

## 8. Đo hiện trạng: bằng chứng trước cảm nhận

Một bản khảo sát cần có **baseline có thể tái hiện**, ví dụ:

- Khi mở trang lần đầu, có mấy request `GET /api/products`?
- Hai consumer xuất hiện cùng lúc có làm tăng số HTTP không?
- Gõ A rồi B, request nào còn pending, request nào bị hủy?
- Một lỗi HTTP có làm luồng tìm kiếm ngừng nhận input tiếp theo không?
- Sau khi rời component, còn subscription/polling/WebSocket nào tồn tại?
- Bao lâu loading hiển thị từ lúc có query tới lúc có kết quả?
- Back/Forward trên trình duyệt có khôi phục bộ lọc đúng không?
- Cache đang được giữ bao lâu, theo khóa nào, ai invalidates?

Bảng baseline có thể dùng cấu trúc sau. **Các số dưới đây chỉ là ví dụ giả định**, không phải kết quả đo của một dự án cụ thể.

| Kịch bản | Quan sát giả định trước đổi | Hành vi mong muốn cần xác nhận |
| --- | --- | --- |
| Mở màn hình 1 lần | 1 GET danh sách | Không tăng ngoài nhu cầu |
| Hai widget cùng đọc danh sách | 2 GET giống nhau | Có cần chia sẻ thành 1 GET? |
| Gõ A rồi B nhanh | A canceled, B thành công | Chỉ hiển thị dữ liệu của B |
| Request B đang chờ | Spinner đôi khi tắt | Spinner phải phản ánh B |
| HTTP lỗi 503 rồi gõ tiếp | Không tải tiếp được | Lượt tìm sau vẫn hoạt động |
| Thoát khỏi trang | Timer vẫn chạy | Dừng khi không có consumer nếu đó là hợp đồng |

Đừng tự động đánh dấu tất cả số quan sát là bug; ví dụ hai request có thể thuộc **hai phiên xác thực hoặc hai loại dữ liệu khác nhau**. Cần cùng method, URL, query, body, identity và thời điểm trước khi gọi là "trùng".

### Network và Angular DevTools

Một quy trình thực dụng:

1. Cố định thao tác, dữ liệu đầu vào, môi trường và thời điểm khởi tạo màn hình.
2. Trong Network, xem method, URL, query, status, timing, initiator và trạng thái canceled; phân biệt `OPTIONS` preflight với `GET` thật.
3. Dùng Angular DevTools/Profiler để xem cây component, change detection và nơi tái tạo UI khi vấn đề liên quan render.
4. Đặt dấu mốc thời gian ở nơi phát event, nơi subscribe HTTP và nơi ghi state.
5. So sánh log từ browser với request/trace ID ở backend nếu cần phân biệt unsubscribe của client với xử lý server.
6. Ghi lại bằng chứng trước khi thay code.

Không cần bật log mọi payload. Đặc biệt, tránh ghi token, email, thông tin cá nhân hoặc toàn bộ request body vào log chẩn đoán.

### Instrumentation tạm thời ở ranh giới subscription

`defer` giúp biết khi nào nguồn HTTP **thực sự được subscribe**, thay vì chỉ khi phương thức tạo Observable được gọi.

```ts
import { defer, finalize } from 'rxjs';

function loadProductsForSurvey() {
  return defer(() => {
    console.count('[survey] HTTP subscription started');

    return http.get<Product[]>('/api/products').pipe(
      finalize(() => {
        console.count('[survey] HTTP subscription ended');
      }),
    );
  });
}
```

Trong ví dụ này, `http` là `HttpClient` đã được inject và `Product` là kiểu dữ liệu sản phẩm. Log nằm **trước mọi `shareReplay`** cần khảo sát để đếm subscription upstream; nếu log sau multicast, một response phát cho hai consumer có thể bị hiểu nhầm thành hai HTTP.

`finalize` chạy cả khi hủy. Nó không khẳng định request đã thành công, và unsubscribe ở client không bảo đảm server đã dừng công việc.

## 9. Xác định hợp đồng trạng thái, không chỉ tên biến

Một biến `loading: boolean` thường chưa đủ để hiểu hành vi. Với tìm kiếm, hãy mô tả trạng thái bằng các giai đoạn:

```ts
interface Product {
  id: number;
  name: string;
}

type SearchState =
  | { kind: 'idle'; query: string; items: Product[] }
  | { kind: 'loading'; query: string; items: Product[] }
  | { kind: 'success'; query: string; items: Product[] }
  | {
      kind: 'error';
      query: string;
      items: Product[];
      message: string;
    };
```

Đây là **một cách ghi hợp đồng trong tài liệu khảo sát**, chưa có nghĩa phải chuyển toàn bộ code sang union state ngay. Quan trọng là ghi được các chuyển đổi dự kiến:

| Trạng thái hiện tại | Event | Trạng thái dự kiến | Điều cần xác nhận |
| --- | --- | --- | --- |
| `idle` | Query hợp lệ A | `loading(A)` | Có debounce? Có giữ dữ liệu cũ? |
| `loading(A)` | Query mới B | `loading(B)` | A bị hủy ngay hay sau debounce? |
| `loading(B)` | Thành công B | `success(B)` | Chỉ hiển thị items B |
| `loading(B)` | Lỗi B | `error(B)` | Có thể tìm tiếp? |
| Bất kỳ | Query rỗng | `idle` | Có xóa kết quả hay giữ danh sách mặc định? |
| Bất kỳ | Component destroy | Không còn cập nhật view | Ai unsubscribe? |

Khi khảo sát, không nên điền bừa một hành vi chưa được xác thực như "query rỗng luôn xóa kết quả". Nếu UX hiện tại chưa được mô tả rõ, đánh dấu **CẦN XÁC MINH** và đưa ra test/trao đổi cụ thể.

## 10. Characterization tests: khóa hành vi trước khi sửa kiến trúc

*Characterization test* mô tả **hành vi hệ thống tại thời điểm khảo sát**. Nó tạo một đường chuẩn để kiểm tra việc di trú có giữ đúng kết quả không. Phân biệt:

- **Hợp đồng mong muốn:** ví dụ kết quả của B phải thắng A, spinner phải theo B.
- **Lỗi hiện có:** ví dụ spinner tắt sai khi `finalize A` chạy.
- **Phạm vi chưa biết:** ví dụ route có cần đồng bộ với bộ lọc hay không.

Test mô tả bug có thể tạm ghi đúng **hành vi quan sát sai** để tái hiện nguyên nhân, nhưng sau khi sửa phải có test hồi quy khẳng định **hành vi đúng**, tránh biến bug thành yêu cầu của sản phẩm.

### Ví dụ luồng tìm kiếm RxJS cần khảo sát

Service tối giản dưới đây tạo một stream nhận query, debounce 200 ms, hủy request cũ khi query mới đã đi qua debounce, rồi phát danh sách. Nó đại diện cho **một luồng giả định** để lập test, không phải kết luận về codebase cụ thể.

```ts
// surveyed-search.service.ts
import { HttpClient, HttpParams } from '@angular/common/http';
import { inject, Injectable } from '@angular/core';
import {
  debounceTime,
  distinctUntilChanged,
  shareReplay,
  Subject,
  switchMap,
} from 'rxjs';

export interface Product {
  id: number;
  name: string;
}

@Injectable()
export class SurveyedSearchService {
  private readonly http = inject(HttpClient);
  private readonly queries = new Subject<string>();

  readonly results$ = this.queries.pipe(
    debounceTime(200),
    distinctUntilChanged(),
    switchMap(query =>
      this.http.get<Product[]>('/api/products/search', {
        params: new HttpParams().set('q', query),
      }),
    ),
    shareReplay({ bufferSize: 1, refCount: true }),
  );

  search(query: string): void {
    this.queries.next(query);
  }
}
```

Ở đây:

- `queries` là nguồn hot phát sự kiện.
- `HttpClient.get` là nguồn cold được subscribe bởi `switchMap`.
- `shareReplay` được đặt **sau `switchMap`** để hai subscriber của `results$` dùng chung pipeline trong cùng service instance.
- Nếu cả hai subscriber unsubscribe khi còn HTTP, `refCount` có thể unsubscribe nguồn; lần subscribe mới có thể khởi tạo pipeline mới.
- Luồng này **chưa biểu diễn loading/error**; các hành vi đó phải được khảo sát và bổ sung vào hợp đồng nếu UI cần.

### Test đếm request và hủy A khi B thay thế

```ts
// surveyed-search.service.spec.ts
import { provideHttpClient } from '@angular/common/http';
import {
  HttpTestingController,
  provideHttpClientTesting,
} from '@angular/common/http/testing';
import { TestBed, fakeAsync, tick } from '@angular/core/testing';
import { SurveyedSearchService } from './surveyed-search.service';

describe('SurveyedSearchService - behavior baseline', () => {
  let service: SurveyedSearchService;
  let httpMock: HttpTestingController;

  beforeEach(() => {
    TestBed.configureTestingModule({
      providers: [
        provideHttpClient(),
        provideHttpClientTesting(),
        SurveyedSearchService,
      ],
    });

    service = TestBed.inject(SurveyedSearchService);
    httpMock = TestBed.inject(HttpTestingController);
  });

  afterEach(() => {
    httpMock.verify();
  });

  it('hai subscribers cung instance chia se 1 HTTP', fakeAsync(() => {
    const seenA: number[] = [];
    const seenB: number[] = [];
    const subA = service.results$.subscribe(items =>
      seenA.push(items.length),
    );
    const subB = service.results$.subscribe(items =>
      seenB.push(items.length),
    );

    service.search('angular');
    tick(200);

    // expectOne se fail neu co 0 hoac nhieu hon 1 request.
    const req = httpMock.expectOne(request =>
      request.url === '/api/products/search' &&
      request.params.get('q') === 'angular',
    );
    expect(req.request.method).toBe('GET');

    req.flush([{ id: 1, name: 'Angular' }]);

    expect(seenA).toEqual([1]);
    expect(seenB).toEqual([1]);

    subA.unsubscribe();
    subB.unsubscribe();
  }));

  it('unsubscribe A khi B di qua debounce', fakeAsync(() => {
    const displayed: string[] = [];
    const sub = service.results$.subscribe(items =>
      displayed.push(items.map(item => item.name).join(', ')),
    );

    service.search('an');
    tick(200);
    const reqA = httpMock.expectOne(request =>
      request.url === '/api/products/search' &&
      request.params.get('q') === 'an',
    );
    expect(reqA.cancelled).toBeFalse();

    service.search('angular');
    // Dang debounce: A co the van pending.
    tick(199);
    expect(reqA.cancelled).toBeFalse();

    tick(1);
    const reqB = httpMock.expectOne(request =>
      request.url === '/api/products/search' &&
      request.params.get('q') === 'angular',
    );
    expect(reqA.cancelled).toBeTrue();

    reqB.flush([{ id: 2, name: 'Signals' }]);

    expect(displayed).toEqual(['Signals']);
    sub.unsubscribe();
  }));
});
```

Điểm quan trọng không phải tên service hay công nghệ test; đó là **assertions được đặt ở ranh giới hành vi**: số HTTP, thời điểm cancellation, dữ liệu cuối và subscription đã được dọn. `HttpTestingController` giúp tránh lệ thuộc network ngoài; `fakeAsync/tick` kiểm soát debounce.

Test trên ghi nhận việc A tiếp tục pending trong 199 ms kể từ khi B được đưa vào pipeline. Đó là **hành vi của cách đặt `debounceTime` trước `switchMap` trong ví dụ**. Nếu yêu cầu nghiệp vụ là "hủy ngay khi input B xuất hiện", test cần được cập nhật theo hợp đồng mới và đánh dấu đây là một **thay đổi hành vi có chủ đích**.

## 11. Ghi ranh giới trách nhiệm trước khi chọn Signal, RxJS hay NgRx

Sau khi đã xác định nguồn và các consumer, hãy phân loại trách nhiệm; lúc này mới có cơ sở cân nhắc công nghệ đích.

| Nhiệm vụ | Tính chất | Điều cần khảo sát trước khi chọn cách triển khai |
| --- | --- | --- |
| Giá trị điều khiển UI cục bộ | Đồng bộ, cập nhật theo tương tác | Có cần chia sẻ giữa component/route không? |
| Derived state | Hàm thuần từ state khác | Có đang bị lưu trùng và cập nhật thủ công? |
| HTTP tìm kiếm | Bất đồng bộ, có hủy/cạnh tranh | Yêu cầu latest wins, retry, error, debounce? |
| Dữ liệu entity dùng toàn feature | Được chia sẻ, có cập nhật và cache | Nơi ghi, invalidation, consistency, lifecycle? |
| Quy trình nhiều action/event | Có thứ tự, side effect, debug | Ai dispatch, ai sở hữu state machine? |
| Event realtime | Stream dài hạn | Multicast, replay, giới hạn buffer, cleanup? |

**Signals** phù hợp để biểu diễn trạng thái đồng bộ và derived state rõ ràng trong Angular; **RxJS** mạnh ở luồng bất đồng bộ, điều phối sự kiện và cancellation; **NgRx** hữu ích khi cần tổ chức quy tắc cập nhật trạng thái dùng chung, action/effect/selector và khả năng quan sát biến đổi trạng thái. Chúng có thể bổ trợ nhau; không nhất thiết chọn **một công nghệ độc quyền** cho cả luồng.

Một hướng tổ chức thường gặp sau khi khảo sát là:

```mermaid
flowchart LR
    E["UI event / route"] --> X["RxJS: timing, cancel, retry"]
    X --> H["HTTP / WebSocket"]
    H --> S["Feature state (Signal hoặc NgRx)"]
    S --> D["computed / selector"]
    D --> V["Angular template"]
```

Sơ đồ chỉ là **một phương án kiến trúc**, không phải câu trả lời áp đặt cho mọi module. Nếu một component nhỏ chỉ hiển thị trạng thái local, đưa mọi event vào global store có thể tăng độ phức tạp. Nếu một feature có nhiều nơi ghi và các chuyển đổi nghiệp vụ phức tạp, chỉ thêm vài Signal rời rạc có thể khiến việc kiểm soát quyền ghi khó hơn.

## 12. Ma trận rủi ro khi chuyển công nghệ

Ghi rủi ro thành **điều kiện test được**, tránh cụm từ chung như "có thể gây bug".

| Thay đổi dự kiến | Rủi ro cụ thể | Test/bằng chứng cần trước khi đổi |
| --- | --- | --- |
| `subscribe` thủ công → `AsyncPipe` | Hai pipe subscribe vào cùng HTTP cold tạo hai request | Đếm `HttpTestingController.expectOne` với hai consumer |
| HTTP Observable → nhiều `toSignal` | Mỗi conversion subscribe riêng, tạo HTTP trùng | Đếm số subscribe/GET |
| `BehaviorSubject` → `signal` | Mất behavior về initial value hoặc replay | Consumer đến sau nhận gì? |
| NgRx selector → `computed` | Suy ra state khác do nguồn sự thật/immutable update sai | Snapshot trước/sau, giá trị computed |
| NgRx effect → service RxJS | Sai hủy request hoặc mất action error | Test A bị B thay thế và lỗi rồi thử lại |
| Store global → local feature | Mất dữ liệu khi route/component hủy | Test navigation, reload, reopen |
| `shareReplay` → cache Signal | Dữ liệu stale, không refresh/invalidate | Test cache hit, mutation và logout |
| State Boolean → union state | UI loading/error thay đổi thời điểm | Test chuỗi idle → loading → success/error |
| Gộp nhiều luồng | Ngầm thay đổi thứ tự side effect | Test event ordering và concurrent requests |

Nguyên tắc là **rủi ro càng cao, test hành vi càng cụ thể**. Khi thiếu test ở điểm quan trọng, đừng bắt đầu bằng một thay đổi lớn xuyên qua mọi màn hình; hãy cô lập một luồng có thể quan sát độc lập.

## 13. Quy trình khảo sát có thể lặp lại cho từng feature

Một quy trình thực hiện với mỗi luồng dữ liệu:

1. **Định nghĩa use case và ranh giới**: ai thao tác, đầu vào nào, kết quả UI/backend nào quan trọng.
2. **Xác định mọi nguồn dữ liệu**: input, URL, service, Subject, Signal, store, server response.
3. **Vẽ đồ thị phụ thuộc**: event, operators, side effect, nơi ghi state, consumer; đánh dấu các chỗ rẽ nhánh.
4. **Đếm subscription và vòng đời**: cold/hot, multicasting, DI scope, unsubscribe/destroy.
5. **Thử cạnh tranh và lỗi**: A/B đổi nhanh, error, retry, logout, rời route, mở lại.
6. **Ghi baseline có bằng chứng**: Network/trace/DOM/log và ma trận trạng thái; phân biệt sự thật với giả định.
7. **Thêm characterization tests** cho hợp đồng được xác nhận; tách test ghi nhận bug khỏi test mong muốn.
8. **Chọn phạm vi di trú nhỏ** và tiêu chí tương đương; nêu rõ khác biệt hành vi nào được phép.
9. **So sánh trước/sau** bằng chính kịch bản và test đã ghi; không dùng việc compile thành công thay thế kiểm tra hành vi.

### Mẫu phiếu khảo sát

Điền vào tài liệu của feature, có thể bắt đầu bằng cấu trúc:

```md
# Khảo sát luồng: Tìm kiếm sản phẩm

- Phạm vi: input tìm kiếm -> HTTP -> danh sách sản phẩm.
- Entry point: searchControl.valueChanges và URL query q.
- Source of truth: [CẦN XÁC MINH]
- Transform: trim -> debounce 200 ms -> distinct -> switchMap.
- Side effect: GET /api/products/search?q=...
- Consumer: ProductListComponent, ProductCounterComponent.
- Loading/error: [vị trí cập nhật, người sở hữu].
- Subscription: [số lượng, phạm vi DI, destroy].
- Cache: [có/không, khóa, TTL, invalidation].
- Race/cancel: [A/B, thời điểm hủy, kết quả mong muốn].
- Baseline: [Network trace, test, số request].
- Hợp đồng phải giữ: [các bất biến đã xác minh].
- Lỗi hiện tại: [bug cụ thể + test tái hiện].
- Điểm chưa rõ: [người xác nhận/điều kiện xác minh].
- Phạm vi di trú dự kiến: [một đường dữ liệu].
```

**Không nên suy đoán** những mục chưa kiểm chứng. Ghi `CẦN XÁC MINH` cùng người/nguồn xác minh thích hợp tốt hơn ghi sai một quy tắc nghiệp vụ.

## 14. Bài tập thực hành: đọc một luồng trước khi viết lại

Giả sử một feature Angular hiện tại có code như sau (ví dụ độc lập):

```ts
import { Component, inject } from '@angular/core';
import { HttpClient, HttpParams } from '@angular/common/http';
import { FormControl } from '@angular/forms';
import {
  BehaviorSubject,
  debounceTime,
  distinctUntilChanged,
  switchMap,
} from 'rxjs';

interface Product {
  id: number;
  name: string;
}

@Component({
  selector: 'app-catalog',
  standalone: true,
  template: '',
})
export class CatalogComponent {
  private readonly http = inject(HttpClient);

  readonly filter = new FormControl('', { nonNullable: true });
  readonly items = new BehaviorSubject<Product[]>([]);

  readonly results$ = this.filter.valueChanges.pipe(
    debounceTime(250),
    distinctUntilChanged(),
    switchMap(query =>
      this.http.get<Product[]>('/api/products', {
        params: new HttpParams().set('q', query),
      }),
    ),
  );

  // Gia su co hai consumer o template hoac component con
  // doc results$ bang hai AsyncPipe rieng.
}
```

**Yêu cầu:**

1. Xác định nguồn event, các operator, side effect và nguồn dữ liệu server.
2. Hai `AsyncPipe` cùng đọc `results$` có thể tạo bao nhiêu HTTP cho một query hợp lệ? Vì sao?
3. Nếu A đang chờ, người dùng gõ B nhưng chưa qua `debounceTime(250)`, A có bị hủy ngay không?
4. `items` là source of truth hay bản sao không được cập nhật? Bạn cần khảo sát thêm điều gì?
5. Nếu muốn chuyển `results$` sang Signal và tạo cả một Signal cho danh sách, một Signal cho số lượng bằng hai lần `toSignal(results$)`, rủi ro là gì?
6. Viết hai characterization tests cần có **trước khi đổi code**; đề xuất tiêu chí để so sánh sau migration.

### Tự đối chiếu

**Câu 1:** Event đến từ `filter.valueChanges`. `debounceTime` chờ 250 ms, `distinctUntilChanged` bỏ query trùng liên tiếp, `switchMap` tạo `HttpClient.get` và hủy inner trước khi thay mới. Server là nguồn dữ liệu sản phẩm; `results$` là luồng response, chưa chứng minh có entity store ở nơi khác.

**Câu 2:** Có thể có **hai HTTP** cho mỗi query sau debounce: `results$` chưa multicast và mỗi `AsyncPipe` subscribe riêng; mỗi subscription xây một chuỗi HTTP cold. Nếu các subscription được tạo ở thời điểm khác nhau, thời điểm debounce có thể khác nhưng về nguyên tắc chúng vẫn độc lập.

**Câu 3:** **Chưa chắc bị hủy ngay.** Khi B chưa qua `debounceTime`, `switchMap` ở phía sau chưa nhận B, nên A có thể tiếp tục. Sau 250 ms không có input mới và B được phát xuống, `switchMap` mới unsubscribe A.

**Câu 4:** `items` chưa được cập nhật trong ví dụ; nó có thể là state dư thừa hoặc được cập nhật ở nơi khác chưa thấy. Cần tìm mọi nơi gọi `items.next`, mọi consumer, và lý do tồn tại. Không tự xóa chỉ vì một đoạn code không dùng nó.

**Câu 5:** Hai `toSignal(results$)` tạo hai subscription vào pipeline cold và có thể tạo HTTP trùng. Cách khảo sát là đếm request; cách thiết kế có thể là tạo **một** Signal kết quả rồi dùng `computed` cho số lượng, hoặc chia sẻ pipeline phù hợp trước conversion.

**Câu 6:** Có thể viết (a) test hai consumer và số request thực tế; (b) test A/B với fake time để kiểm tra thời điểm hủy và dữ liệu được hiển thị. Sau migration, xác nhận tiêu chí đã được thống nhất, chẳng hạn một query chỉ sinh một HTTP nếu sharing là yêu cầu mới, và kết quả A không ghi đè B. **Phân biệt** test hiện trạng (có thể chứng minh 2 HTTP) với test mục tiêu (1 HTTP) để không che khuất thay đổi hành vi.

## 15. Tiêu chí kết thúc khảo sát

Trước khi thay implementation, cần có câu trả lời rõ cho các điểm sau:

- [ ] Biết entry point, source of truth, state suy ra và mọi nơi có quyền ghi.
- [ ] Có sơ đồ event → operators → side effect → state → consumer.
- [ ] Đã kiểm kê cold/hot stream, số subscription, DI scope, nơi unsubscribe và kết thúc lifecycle.
- [ ] Biết chính sách cạnh tranh, debounce, request cancellation, loading, error và retry.
- [ ] Đã xác minh cache, replay, refresh, invalidation và giới hạn bộ nhớ nếu có.
- [ ] Có baseline thực tế cho số HTTP, render, trạng thái UI và navigation.
- [ ] Đã có characterization tests cho các bất biến quan trọng và kịch bản lỗi.
- [ ] Những điều chưa rõ được ghi riêng, không bị trình bày thành sự thật.
- [ ] Mục tiêu di trú được mô tả bằng **hành vi kiểm chứng được** thay vì chỉ tên công nghệ.
- [ ] Phạm vi migration đầu tiên đủ nhỏ để so sánh trước/sau và rollback khi cần.

## Ghi nhớ

- **Khảo sát luồng dữ liệu là khảo sát hành vi và quyền sở hữu state**, không chỉ liệt kê file hoặc đổi tên API.
- **Một luồng phản ứng có chiều thời gian**: cần quan sát thứ tự event, subscribe, unsubscribe, response và thay đổi UI.
- **Signals, RxJS và NgRx bổ sung cho nhau**; lựa chọn công nghệ nên theo bản chất state, concurrency và nhu cầu chia sẻ thực tế.
- **Bằng chứng và test trước khi di trú** cho phép phân biệt lỗi sẵn có với lỗi do thay đổi công nghệ.
- Tài liệu khảo sát tốt trả lời được: **đầu vào nào tạo thay đổi, nơi nào giữ sự thật, consumer nào bị tác động và hành vi nào không được thay đổi**.

**Tài liệu tham khảo:**

- [Angular — Signals](https://angular.dev/guide/signals)
- [Angular — RxJS interop with Angular Signals](https://angular.dev/ecosystem/rxjs-interop)
- [Angular — Making HTTP requests](https://angular.dev/guide/http/making-requests)
- [Angular — Testing HTTP requests](https://angular.dev/guide/http/testing)
- [Angular — Component lifecycle](https://angular.dev/guide/components/lifecycle)
- [RxJS — switchMap](https://rxjs.dev/api/operators/switchMap)
- [RxJS — shareReplay](https://rxjs.dev/api/operators/shareReplay)
- [NgRx — Store](https://ngrx.io/guide/store)
- [NgRx — Effects](https://ngrx.io/guide/effects)

