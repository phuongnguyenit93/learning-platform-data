# Giảm request trùng, nén dữ liệu và lựa chọn cache phù hợp

## 1. Tối ưu mạng là bài toán hiệu năng, chi phí và tính đúng đắn

Trong ứng dụng di động **Sổ tay hiện trường**, người dùng mở màn hình một công việc để xem thông tin, danh sách kiểm tra, ảnh minh họa và lịch sử cập nhật. Một màn hình có thể chứa năm thành phần UI cùng cần thông tin công việc. Nếu mỗi thành phần tự gửi `GET /jobs/JOB-101`, ứng dụng tạo **năm request giống hệt, cùng lúc**, tăng latency, radio wakeups và tải server mà không tạo thêm thông tin. Khi người dùng rời màn rồi quay lại sau vài giây, cùng dữ liệu có thể bị tải lại lần nữa.

Nhưng câu trả lời không phải “cache mọi thứ”. Một response từ tài khoản A có thể chứa ghi chú riêng tư không được hiện trong phiên B. Một bản giá sản phẩm, quyền truy cập hay trạng thái thanh toán có thể hết hiệu lực nhanh. Một lệnh `POST /reports` được gửi lại sau timeout có thể **tạo bản ghi trùng** dù người dùng chỉ bấm Gửi một lần. Ảnh có thể đã là JPEG/HEIC được nén; nén gzip thêm không giúp bao nhiêu, nhưng **giải mã ảnh nguyên độ phân giải** vẫn có thể ngốn hàng chục MiB RAM.

Vì vậy tối ưu phải trả lời đồng thời:

1. **Có thể bớt request nào mà không làm mất thông tin cần thiết?**
2. **Có thể giảm byte nào mà không phá tương thích, chất lượng hoặc bảo mật?**
3. **Dữ liệu nào được phép dùng lại, ở đâu, trong bao lâu và dưới tài khoản nào?**
4. **Làm sao biết tối ưu thật sự tốt hơn và không tạo stale data/duplicate writes?**

Bài thuộc chương **Hiệu năng và tài nguyên** của module **MOBILE_APPLICATION_DEVELOPMENT**. Phạm vi module là **thiết kế, kiểm thử và phát hành ứng dụng Android/iOS**, sử dụng SDK gốc, vòng đời app, quyền truy cập, lưu trữ ngoại tuyến và tác vụ nền; đồng thời cân nhắc lựa chọn công nghệ đa nền tảng. Bài tập trung vào network/data performance trên **Kotlin/Android** và **Swift/iOS**, không coi dung lượng tải về là thước đo duy nhất. `SPECIAL_NOTE` được giao rỗng; số liệu và ID trong bài chỉ là **fixture đào tạo**, không phải benchmark đã chạy.

### 1.1. Kết quả học tập

Sau bài này, bạn có thể:

- Phân biệt **debounce/throttle**, **in-flight request coalescing**, cache hit, HTTP revalidation, local database và backend idempotency.
- Thiết kế **canonical request key**, đúng phạm vi account/tenant/locale/filters/authorization, xử lý đồng thời và cancellation của nhiều callers.
- Ngăn POST/PATCH/DELETE không an toàn bị gửi trùng qua retry, lifecycle và background workers.
- Đọc `Cache-Control`, `ETag`, `Last-Modified`, `Vary`, `Age` và xử lý `304 Not Modified` mà không xóa dữ liệu đã cache.
- Quyết định khi nào dùng memory cache, disk HTTP cache, database offline, file cache hoặc **không cache**.
- Phân biệt **nén phản hồi** (gzip/Brotli…), **nén request body**, **định dạng dữ liệu** (JSON/Protobuf), **ảnh/video** và **giảm độ phân giải trước upload**.
- Cài đặt/mô phỏng kiến trúc caching và request sharing trên Android với OkHttp/Room và iOS với URLSession/URLCache/NSCache.
- Kiểm hit/miss/stale/304/cold start/account switch/process death bằng deterministic test fixtures và đo bytes, latency, RAM, CPU, pin.
- Nhận diện trade-off: nén mạnh quá tốn CPU, cache quá lớn gây pressure, TTL quá dài gây dữ liệu sai, thiếu owner isolation gây rò thông tin.

### 1.2. Một bộ dữ liệu dùng xuyên bài

| Ký hiệu | Ý nghĩa | Ràng buộc |
|---|---|---|
| `A` và `B` | Hai tài khoản thử riêng biệt; tenant có thể khác. | Cache và requests không lẫn dữ liệu A/B. |
| `JOB-101` | Công việc có tiêu đề, trạng thái, checklist revision 7. | UI không được coi revision 7 là hiện hành vô hạn. |
| `GET /jobs/JOB-101` | Read API authenticated. | Có thể coalesce nếu cùng canonical identity. |
| `PHOTO-201` | Ảnh thử JPEG đã nén, kích thước gốc 8 MiB. | Chọn kích thước/quality theo use case, không hủy bản gốc chưa sync. |
| `DRAFT-101` | Nháp chưa đồng bộ của A. | Không nằm duy nhất trong eviction cache. |
| `OP-301` | Logical operation POST tạo báo cáo, idempotency key ổn định. | Retry không được tạo hai records. |
| `t=0…` | Mốc thời gian của clock giả trong các tình huống. | Không là kết quả đo thiết bị. |

Để dễ hiểu, bài giả định backend hỗ trợ HTTP caching đúng contract và mutation idempotency cho `OP-301`. Nếu sản phẩm thật chưa hỗ trợ `ETag` hoặc idempotent POST, **phải làm rõ backend contract**, không tự dùng cache/retry như thể có sẵn.

## 2. Ba lớp tối ưu: số request, số byte và thời gian sử dụng dữ liệu

### 2.1. Không nhầm cùng một GET với cùng một thao tác ghi

| Cơ chế | Giảm gì? | Ví dụ | Sai nếu |
|---|---|---|---|
| **Debounce** | Số request phát ra khi input thay đổi liên tục. | Đợi user dừng gõ tìm kiếm. | Dùng cho nút thanh toán/cần phản hồi tức thì một cách mù quáng. |
| **Throttle** | Tần suất event/call trong khoảng thời gian. | Scroll tracking, refresh gesture. | Bỏ mất event cuối quan trọng mà không xử lý. |
| **In-flight coalescing** | Nhiều callers cùng chờ *một* GET đang chạy. | 5 components cùng đọc `JOB-101`. | Dùng chung kết quả giữa account/quyền/headers khác. |
| **Memory cache** | Repeated read/parse/render trong cùng process. | Job summary, thumbnails. | Giữ dữ liệu nhạy cảm sau logout. |
| **HTTP disk cache** | Chuyển response body lại trong giới hạn HTTP policy. | `Cache-Control` + ETag. | Bỏ qua `no-store` hoặc tenant isolation. |
| **Conditional revalidation** | Giảm response body nếu resource chưa đổi. | `If-None-Match` → 304. | Tưởng 304 có full body, không có bản local để dùng. |
| **Local database offline** | Network dependency khi đọc/sửa dữ liệu đã lưu bền. | Room/Core Data draft + outbox. | Dùng cache dễ bị evict làm source duy nhất. |
| **Backend idempotency** | Số *business mutations* khi request lặp. | 2 POST attempts, 1 report. | Chỉ chống double-click ở client và tin là đủ. |
| **Content compression** | Bytes transfer. | gzip/br JSON response. | Thêm gzip vào JPEG/HEIC vốn đã nén, tốn CPU vô ích. |
| **Image downsampling** | Pixel decode, upload bytes, memory. | 4000px → thumbnail 600px. | Hủy bản gốc nếu cần tái sử dụng/độ nét. |

### 2.2. Bốn thước đo hiệu quả

Một cải tiến chỉ được coi có ích nếu đo được sự thay đổi ở những thước đo phù hợp:

\[
\text{Requests saved} = N_\mathrm{baseline}-N_\mathrm{optimized}
\]
\[
\text{Bytes saved} = B_\mathrm{baseline}-B_\mathrm{optimized}
\]
\[
\text{Transfer reduction} =
 \frac{B_\mathrm{baseline}-B_\mathrm{optimized}}
 {B_\mathrm{baseline}}\times100\%
\]

Latency còn phụ thuộc **RTT, queueing, radio scheduling, TLS, server, CPU parse/decompress và render**, không chỉ bytes. Cache hit có thể nhanh, nhưng trả dữ liệu sai/hết hạn thì không phải thành công.

### 2.3. Tính đúng là điều kiện chặn trước tối ưu

Ví dụ backend thay `JOB-101.status` từ *Open* sang *Closed*. Cache giảm 90% requests nhưng ẩn trạng thái Closed khiến user tiếp tục xử lý một công việc đã khóa → tối ưu **không chấp nhận được**. Cần define:

- **Freshness bound** của từng loại dữ liệu.
- Hành động **phải revalidate hoặc online** trước khi thực thi.
- Cách hiển thị dữ liệu offline **có timestamp/version**.
- Invalidation sau mutation và notification.
- Account/tenant isolation và privacy.

## 3. Vẽ đường đi dữ liệu trước khi sửa code

### 3.1. Một kiến trúc tham chiếu

~~~mermaid
flowchart TD
  VIEW[Compose / SwiftUI] --> VM[ViewModel / State holder]
  VM --> REPO[Repository: data policy + identity]
  REPO --> MEMORY[Memory cache, bounded]
  REPO --> LOCAL[(Room / Core Data / SQLite)]
  REPO --> FLIGHT[In-flight GET coordinator]
  FLIGHT --> HTTP[HTTP client: URLCache / OkHttp Cache]
  HTTP --> SERVER[Authenticated backend]
  REPO --> OUTBOX[(Durable outbox + idempotency key)]
  OUTBOX --> MUTATE[Mutation worker]
  MUTATE --> SERVER
  SERVER --> INVALIDATE[ETag / revision / change notification]
  INVALIDATE --> REPO
~~~

Ở một app **offline-first**, DB nội bộ có thể là *source of truth* cho những màn đã thiết kế như vậy; memory/HTTP cache chỉ hỗ trợ. Cùng một ứng dụng cũng có những màn online-only với server là nguồn sự thật cho permission/entitlement. Không ép một policy lên mọi dữ liệu.

### 3.2. Nguồn tạo request trùng phổ biến

- `onResume`, `onStart` và `LaunchedEffect` cùng trigger refresh.
- Nhiều Composables/screen sections cùng gọi repository riêng.
- Search input phát request cho mỗi ký tự, không debounce.
- Xoay màn hình/đổi navigation tạo view model mới nhưng request cũ chưa xong.
- Pull-to-refresh lặp trong khi request cũ đang chạy.
- HTTP retry + WorkManager retry tạo nhiều attempts ngoài dự kiến.
- Auth refresh logic replay GET đồng thời ở nhiều API clients.
- Infinite scrolling phát cùng cursor/page khi scroll events tới dồn.
- Prefetch và user navigation cùng tải một URL.
- Client/OS background transfer và app-level worker cùng upload ảnh.

### 3.3. Bước đầu: lập request inventory

| API | Trigger | Frequency hiện tại | Cacheability | Owner |
|---|---|---|---|---|
| GET job summary | Screen enter/resume/5 panels | 5 concurrent GET / mở | Có điều kiện, revision rõ | Per-account/tenant |
| GET thumbnails | List scroll/re-render | Có thể lặp | Có thể theo image URL/size | Tùy public/private |
| GET role/permissions | Login/critical action | Ít hơn nhưng quan trọng | TTL cực ngắn hoặc revalidate | Auth session |
| POST report | Tap Submit/retry | Không được duplicate mutation | **Không cache response để thay idempotency** | Authenticated operation |
| Draft autosave | User edits | Local DB writes | Bền, không eviction | Per-account |
| GET static catalog | App resume | Nhiều | Public versioned cache hợp lý | Public |

Đừng tối ưu `GET` mà bỏ qua mỗi lần render lại decode bitmap 4000×3000, hoặc cải thiện gzip mà bỏ tình trạng backend duplicate POST.

## 4. Request identity: thế nào mới là “hai request giống nhau”?

### 4.1. Key không chỉ là URL path

Một `GET /jobs/JOB-101` từ A và B **không giống nhau** nếu quyền truy cập và dữ liệu kết quả phụ thuộc account. Cache key/coalescing identity có thể cần:

~~~text
RequestIdentity:
  method: GET
  schemeHostPath: https://api.example.test/jobs/JOB-101
  canonicalQuery: fields=details&lang=vi&sort=asc
  accountScope: tenant=T1, account=A, sessionPolicy=private
  localeOrFeatureVariant: vi-VN / api-version=2
  representation: Accept=application/json; profile=v2
  authScopeVersion: 17 (if permission/role affects content)
~~~

**Không** đưa raw bearer token làm cache key/log; dùng opaque internal account/tenant scope + auth permission generation. HTTP caches có quy tắc riêng với request headers và `Vary`, nên app-level identity phải tương thích những header ảnh hưởng biểu diễn.

### 4.2. Canonicalize mà không thay semantics

Hai query strings `?sort=asc&lang=vi` và `?lang=vi&sort=asc` thường có nghĩa tương đương nếu backend định nghĩa như vậy. Nhưng repeated keys `tag=a&tag=b` có thể khác `tag=b&tag=a` khi thứ tự có ý nghĩa; **đừng sort hoặc loại duplicate query params mù quáng**. Đồng thời fragment của URL không đi trong HTTP request; signed URL có query signature thì **không tự rewrite**.

### 4.3. Scope của authorization

Nếu role A thay từ Viewer sang Editor, cùng account ID không đảm bảo representation giống nhau. Cần policy invalidation khi quyền/session thay đổi, server-controlled cache headers, revalidation trước hành động quan trọng. Một private response với `Vary: Authorization` không bảo đảm app tự cache dùng chung an toàn giữa user nếu app bỏ qua role/account.

### 4.4. TTL và request identity là hai trục

**Identity** quyết định kết quả có thể chia sẻ giữa callers nào. **Freshness** quyết định kết quả đó được sử dụng lại tới khi nào. Một key đúng nhưng TTL sai vẫn trả dữ liệu cũ; TTL đúng nhưng key thiếu owner vẫn rò dữ liệu.

## 5. Gộp GET đang chạy: single-flight hay in-flight coalescing

### 5.1. Trước và sau

~~~mermaid
sequenceDiagram
    participant P1 as Panel 1
    participant P2 as Panel 2
    participant P3 as Panel 3
    participant CO as Request Coordinator
    participant API as Backend
    par Three panels request same key
        P1->>CO: load(A, JOB-101)
        P2->>CO: load(A, JOB-101)
        P3->>CO: load(A, JOB-101)
    end
    CO->>API: ONE GET /jobs/JOB-101
    API-->>CO: 200 + revision 7
    CO-->>P1: Same validated snapshot
    CO-->>P2: Same validated snapshot
    CO-->>P3: Same validated snapshot
~~~

Không có cache lâu dài trong sơ đồ. Khi GET còn **in-flight**, callers cùng key chờ chung kết quả; sau khi hoàn thành và entry được dọn, lần request tiếp theo có thể gửi mới nếu không có memory/disk cache hợp lệ. **Single-flight không đồng nghĩa cache**.

### 5.2. Bốn điều kiện của coalescing

1. Cùng HTTP method và endpoint semantics; chủ yếu dùng **read-only GET** hoặc thao tác được xác nhận safe.
2. Canonical key có owner/tenant/permissions và representation.
3. In-flight entry được tạo **atomically** trước khi các callers khác truy cập map.
4. Khi thành công, thất bại hoặc cancellation/invalidated, entry phải được dọn đúng task identity; không giữ error vĩnh viễn hoặc dọn nhầm task mới.

### 5.3. Cancellation của một subscriber khác cancellation của shared request

Giả sử Panel 1 đóng trước khi response về nhưng Panel 2 vẫn đang chờ. Nếu Panel 1 gọi `cancel()` lên **shared network task**, Panel 2 bị lỗi dù vẫn cần dữ liệu. Có ba policy thực tế:

| Policy | Hành vi khi một subscriber hủy | Đánh đổi |
|---|---|---|
| Repository-scope shared task | Subscriber ngừng `await`, network tiếp tục. | Có thể tải xong dù không màn nào còn cần. |
| Reference counting | Hủy network khi **tất cả** subscribers hủy. | Quản lý subscription/race phức tạp. |
| Per-screen no sharing | Hủy request riêng. | Đơn giản nhưng nhiều duplicate requests. |

Chọn policy theo data size/battery/latency; với metadata GET nhỏ, repository-scoped coalescing thường hợp lý. Với video/download lớn, reference count hoặc background transfer manager có thể đáng công.

### 5.4. Kết quả trả về vẫn phải đi qua owner/version guard

Single-flight có thể chia sẻ **transport response**, nhưng không có nghĩa tất cả callers vẫn ở cùng UI state khi response về. Mỗi subscriber cần recheck:

~~~text
response.owner == requester.ownerAtStart
activeSession.generation == requester.sessionGeneration
queryOrViewGeneration == requester.uiGeneration
response.revision >= lastConfirmedRevision (when relevant)
~~~

Nếu màn B đã đổi filter, kết quả chung của filter A không được apply vào B dù HTTP request hoàn thành thành công.

## 6. Android Kotlin: coordinator cho GET đồng thời

### 6.1. Thiết kế có Map + Mutex + Deferred

~~~kotlin
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.CoroutineStart
import kotlinx.coroutines.Deferred
import kotlinx.coroutines.async
import kotlinx.coroutines.launch
import kotlinx.coroutines.sync.Mutex
import kotlinx.coroutines.sync.withLock

class InFlightGet<K : Any, V : Any>(
    private val repositoryScope: CoroutineScope
) {
    private val mutex = Mutex()
    private val requests = mutableMapOf<K, Deferred<V>>()

    suspend fun get(
        key: K,
        loader: suspend () -> V
    ): V {
        val shared: Deferred<V> = mutex.withLock {
            requests[key] ?: repositoryScope.async(
                start = CoroutineStart.LAZY
            ) {
                loader()
            }.also { created ->
                requests[key] = created
                created.invokeOnCompletion {
                    repositoryScope.launch {
                        mutex.withLock {
                            if (requests[key] === created) {
                                requests.remove(key)
                            }
                        }
                    }
                }
            }
        }

        // Lazy task is now published, safe for concurrent callers.
        shared.start()
        return shared.await()
    }
}
~~~

Đây là **skeleton Kotlin để thảo luận**, chưa production-complete: `repositoryScope` phải có lifecycle/supervision rõ, cần cleanup khi scope cancel, cap số key in-flight, account invalidation, caller authorization, metrics, cache TTL, memory limits và error mapping. Khi scope đã cancel, completion-cleanup coroutine có thể không chạy; repository phải có cơ chế clear map khi đóng. `Deferred.await()` của một caller bị cancel thường không cancel shared Deferred thuộc repository scope, nhưng quản lý scope/Job thật phải được kiểm.

### 6.2. Key có owner

~~~kotlin
data class GetJobKey(
    val accountId: String,
    val tenantId: String,
    val sessionPermissionEpoch: Long,
    val jobId: String,
    val locale: String,
    val apiVersion: Int
)

suspend fun loadJob(
    key: GetJobKey,
    inFlight: InFlightGet<GetJobKey, JobDetail>,
    api: JobApi
): JobDetail = inFlight.get(key) {
    api.fetchJob(key.jobId, key.locale)
}
~~~

Lời gọi trên giả định `JobApi` đã lấy credentials **phù hợp owner/key**; nếu `api` luôn đọc access token global, logout A/login B giữa lúc request in-flight có thể biến request A thành request B. Trong production, request context/auth snapshot phải tương thích key và backend enforce ACL.

### 6.3. Khi nào **không** dùng coalescing theo URL?

- Hai request cùng URL nhưng khác `Authorization` scope.
- Hai request cần response versions khác nhau (ví dụ `If-Match`/`If-None-Match` và state tại từng caller).
- Hai request khác `Accept-Language`, `Vary` hoặc feature flags.
- Request POST/PUT đang thay đổi dữ liệu; sharing không thay idempotency/retry contract.
- Request chứa streaming body hoặc side effect per-subscriber.
- Một request đã có lỗi auth/logout; không nên chia sẻ kết quả với phiên mới.

### 6.4. Kiểm thử concurrency

Không đủ test hai lệnh gọi **tuần tự**. Dùng `runTest`, fake API có barrier chặn trước response, phát hai callers **đồng thời cùng key** rồi assert:

~~~text
API transport call count = 1
Caller A receives valid result
Caller B receives valid result
Cancel caller A alone -> B still completes (chosen policy)
Fail loader -> next call may start a fresh GET
Change account/permission epoch -> different key and fetch
~~~

Với loader lỗi, entry phải được xóa sau completion; nếu tester gọi lại quá nhanh trước cleanup async chạy, nó có thể thấy failed Deferred cũ. Production cần bảo đảm cleanup ordering khi yêu cầu retry ngay, ví dụ cleanup dưới mutex trước khi cho phép một retry mới.

## 7. Debounce, throttle và distinct: giảm sự kiện từ UI

### 7.1. Ba khái niệm

Giả sử user gõ `a` ở t=0ms, `ab` ở 100ms, `abc` ở 180ms; debounce 300ms.

| Kỹ thuật | Hành vi khái quát |
|---|---|
| Debounce trailing 300ms | Chờ 300ms kể từ event cuối; gọi tìm `abc` khoảng t=480ms nếu không có event khác. |
| Throttle 300ms | Giới hạn tối đa số event trong cửa sổ; leading/trailing policy có thể cho giá trị khác. |
| Distinct until changed | Không phát sự kiện khi query sau normalize giống previous; không giới hạn tốc độ gõ khác nhau. |

**Debounce không thay in-flight coalescing:** hai Composables độc lập vẫn có thể cùng gọi GET sau debounce. **Distinct không thay cache:** cùng query sau quay lại màn vẫn có thể cần fetch/revalidate.

### 7.2. Kotlin Flow search

~~~kotlin
import kotlinx.coroutines.FlowPreview
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.debounce
import kotlinx.coroutines.flow.distinctUntilChanged
import kotlinx.coroutines.flow.map

@OptIn(FlowPreview::class)
fun normalizedSearchQueries(input: Flow<String>): Flow<String> =
    input
        .map { it.trim() }
        .debounce(300L)
        .distinctUntilChanged()
~~~

`300ms` là **lựa chọn minh họa**, không phải khuyến nghị chung cho mọi người dùng. Với accessibility, keyboard IME composing, search suggestions và slow devices, cần đo latency/perceived responsiveness. Sau `Flow` này, sử dụng `flatMapLatest`/`collectLatest` hoặc request identity guard để hủy/bỏ kết quả query cũ; cancellation một GET không bảo đảm server chưa xử lý.

### 7.3. SwiftUI search

Trong SwiftUI, có thể dùng Combine `debounce` hoặc Swift Concurrency `Task` có sleep/cancellation theo query identity. `.task(id: query)` có cơ chế hủy task khi id đổi, nhưng điều này **không đủ** nếu stale callback vẫn cố apply state. Với test, dùng clock/barriers thay vì đo timing bằng `Task.sleep` thực.

### 7.4. Throttle có thể làm mất event cần thiết

Throttle leading dùng cho scroll analytics có thể ổn; throttle “Save Draft” theo cách bỏ mọi edit trong 2 giây có thể khiến mất ký tự cuối khi process chết. Draft autosave nên có **durable change tracking/debounced writes** với lifecycle flush/recovery policy, không coi throttle UI là durability guarantee.

### 7.5. Debounce nhập tìm kiếm ≠ chống double-click thanh toán

Hai lần tap Submit tạo một logical operation hay hai operations cần được quyết định bởi domain/product. Disable UI button khi in-flight giúp UX nhưng không bảo đảm ở backend: network retries, process relaunch và hai thiết bị vẫn có thể gửi mutation nhiều lần. Dùng operation ID/idempotency key/bản ghi giao dịch server.

## 8. Không gửi trùng mutation: idempotency, outbox và commit

### 8.1. Duplicate GET chủ yếu là lãng phí; duplicate POST có thể là sai dữ liệu

~~~mermaid
sequenceDiagram
    participant APP as App A
    participant API as Backend
    APP->>APP: Persist OP-301 + stable key
    APP->>API: POST report key OP-301 (attempt 1)
    API->>API: Commit server record R-101
    API--xAPP: ACK lost after commit
    APP->>APP: Unknown outcome, keep outbox
    APP->>API: Reconcile /operations/OP-301 or retry same key
    API-->>APP: Existing R-101
    APP->>APP: Mark Synced once, owner A
~~~

Không cache response POST như thể cache hit thay idempotency. Với mutations, server cần enforce **at-most-one intended effect** bằng unique constraint/transaction và account-scoped key, payload fingerprint, response replay/reconciliation.

### 8.2. Key phải sống qua app restart

Tạo `OP-301` và idempotency key khi user ra lệnh gửi **một lần**, commit vào Room/Core Data/SQLite/outbox trước khi bắt đầu worker. Retry sau timeout, connection handover, WorkManager hay background URLSession phải reuse key. Cùng key mà payload khác phải bị reject hoặc được thiết kế như operation mới với version precondition, không âm thầm thay.

### 8.3. Chia sẻ GET không đồng nghĩa chia sẻ POST

Không đưa mọi HTTP method vào generic `InFlightGet` ở trên. Hai POST có cùng URL `/reports` nhưng body/owner/key khác nhau phải là những operations khác nhau; gộp nhầm sẽ làm **mất một mutation hợp lệ**. Hai attempts của **cùng logical mutation** cần idempotency ledger, không coalescing đơn thuần của HTTP client.

### 8.4. Ba tầng cùng retry có thể nhân tải

Nếu HTTP interceptor, repository và WorkManager mỗi tầng retry **3 attempts** độc lập, một thao tác có thể phát tới \(3\times3\times3=27\) network attempts nếu không phối hợp. Chọn một **logical retry coordinator** có tổng budget/deadline; tầng transport tự retry kết nối cũng phải được tính vào metrics phù hợp. Khi account logout, worker A không tự dùng token B để tiếp tục OP-301.

### 8.5. Tránh “exactly once” không có contract

Network không cung cấp bảo đảm “message được giao đúng một lần” chung cho mọi POST. Một client có thể timeout sau server commit. Cần backend atomic idempotency/operation status; nếu server chỉ giữ idempotency keys 24 giờ, retry sau 25 giờ cần persistent business key hoặc reconciliation khác, không mặc định vẫn an toàn.

## 9. HTTP cache: Cache-Control, tuổi và quyền lưu dữ liệu

### 9.1. HTTP cache là hợp đồng giữa server và client

HTTP caching chuẩn được mô tả trong **RFC 9111**. App có thể dùng built-in cache của OkHttp/URLSession, nhưng phải hiểu response headers và giới hạn của client library. **Không** chỉ thêm một `Map<URL, Body>` rồi coi đã có HTTP cache đúng.

~~~http
HTTP/1.1 200 OK
Date: Tue, 15 Dec 2026 06:00:00 GMT
Cache-Control: private, max-age=60
ETag: "job-101-rev7"
Content-Type: application/json
Vary: Accept-Language
~~~

Đây là **header giả lập**. `private` cho phép **private cache** trong phạm vi phù hợp, không có nghĩa mọi trường dữ liệu riêng tư đều nên cache. `max-age=60` nghĩa thời gian tươi hữu hiệu 60 giây theo quy tắc HTTP age; không đơn giản là “60 giây kể từ mỗi lần mở màn hình”.

### 9.2. Phân biệt các chỉ thị hay nhầm

| Directive | Ý nghĩa thực hành | Lỗi diễn giải thường gặp |
|---|---|---|
| `no-store` | Cache không được lưu request/response theo semantics chuẩn. | Vẫn ghi token/body vào custom disk cache. |
| `no-cache` | **Có thể lưu** nhưng phải revalidate thành công trước khi reuse. | Hiểu là tuyệt đối không được lưu. |
| `private` | Response dành cho private cache, không cho shared cache. | Nghĩ nó tự mã hóa dữ liệu hoặc tự tách account. |
| `public` | Cho phép shared caching trong điều kiện chuẩn. | Dùng cho personal data thiếu kiểm soát. |
| `max-age=N` | Freshness lifetime tính theo HTTP age. | Reset TTL mỗi lần đọc từ disk. |
| `s-maxage=N` | Freshness cho **shared** cache, không dùng thay private max-age. | Dùng làm TTL ứng dụng cho mọi user. |
| `must-revalidate` | Khi stale, phải tuân quy tắc revalidation, không tự dùng stale tùy tiện. | Cho rằng offline luôn được serve stale. |
| `stale-while-revalidate=N` | Cho phép một cửa sổ stale được serve trong lúc revalidate theo semantics mở rộng. | Dùng cho quyền/payments bất chấp rủi ro. |
| `immutable` | Báo resource không đổi trong freshness lifetime (khi hỗ trợ). | Đặt trên endpoint đổi thường xuyên mà không đổi URL. |

**Quan trọng:** `no-store` ở HTTP layer không tự xóa bản nháp local do user chủ động lưu trong Room/Core Data; đây là **hai cơ chế/lý do lưu trữ khác nhau**. Nhưng với dữ liệu nhạy cảm, product/privacy policy có thể yêu cầu **không persist** ở bất kỳ cache custom nào, kể cả DB. Phải tôn trọng mục đích dữ liệu và chính sách riêng.

### 9.3. Age, Date và khi nào stale

HTTP cache tính **current age** và **freshness lifetime** từ metadata như `Date`, `Age` và lúc lưu; client clock skew/network time cũng ảnh hưởng. Không tự dùng:

~~~kotlin
// Naive: reset freshness from every read (incorrect).
lastViewedAt = System.currentTimeMillis()
freshUntil = lastViewedAt + 60_000L
~~~

Nếu mỗi lần mở màn app lại gia hạn TTL mà chưa hỏi server, dữ liệu có thể sống **vĩnh viễn**. App-level TTL tùy product có thể dùng elapsed monotonic trong cùng boot, nhưng HTTP cache chuẩn nên để library xử lý age/validator hoặc xây đúng RFC.

### 9.4. Cache key và Vary

~~~http
Vary: Accept-Language
~~~

Nghĩa cache phải tính header request tương ứng khi tìm representation. Hai requests `Accept-Language: vi` và `en` không được dùng chung một localized body. `Vary: *` khiến response không thể được reuse như cache hit dựa trên matching `Vary` thông thường. Không bỏ qua `Vary` trong custom cache và không tự xây shared cache cho authenticated content bằng URL đơn thuần.

### 9.5. Kiểm không-cache đối với nhạy cảm

Các response chứa token, temporary signed links, personal medical/financial data hoặc dữ liệu tenant nhạy cảm thường nên có policy `Cache-Control: no-store` hoặc cơ chế private secure storage có hợp đồng riêng, tùy threat model. `Authorization` trong request đặt những điều kiện đặc biệt cho **shared caching**, không phải “private cache tự luôn an toàn”; app phải bảo vệ app-private storage, logout invalidation và cache partition.

## 10. Conditional GET và ETag: trả lời “chưa đổi” thay vì tải lại body

### 10.1. Một phiên làm việc

~~~mermaid
sequenceDiagram
  participant APP as Mobile app
  participant C as HTTP cache
  participant API as Backend
  APP->>C: GET /jobs/JOB-101 (A)
  C->>API: GET without validator
  API-->>C: 200 body revision 7 + ETag "r7"
  C-->>APP: Parsed revision 7
  Note over C: Freshness expires
  APP->>C: GET same key
  C->>API: If-None-Match: "r7"
  API-->>C: 304 Not Modified (no new representation body)
  C-->>APP: Reuse cached revision 7 body with updated metadata
~~~

Nếu HTTP cache xử lý `304` trong client (OkHttp/URLCache), application-level code **có thể nhận một effective cached 200 response** thay vì nhìn thấy 304 trực tiếp. Cách biểu diễn phụ thuộc library và API; test phải biết tầng đang assert.

### 10.2. Headers mẫu

~~~http
GET /jobs/JOB-101 HTTP/1.1
Accept: application/json
If-None-Match: "job-101-r7"
Authorization: Bearer <redacted>

HTTP/1.1 304 Not Modified
ETag: "job-101-r7"
Cache-Control: private, max-age=60
~~~

`304` chỉ có nghĩa **bản đã lưu còn phù hợp cho request/validator này** theo HTTP semantics; nó không cấp quyền truy cập mới cho account khác. Nếu app không có body local hợp lệ, **không thể hiển thị dữ liệu chỉ từ 304**. Backend phải xử lý cache validators cùng authorization/representation rules.

### 10.3. ETag mạnh và yếu

`ETag: "v7"` là strong validator theo semantics; `ETag: W/"v7"` là weak validator. `If-None-Match` trong cache revalidation dùng weak comparison phù hợp; `If-Match` cho optimistic concurrency writes dùng **strong comparison** và có mục đích khác. Không sử dụng weak ETag như token chống lost update cho PATCH nếu server không định nghĩa đúng.

### 10.4. Last-Modified/If-Modified-Since

Khi server không có ETag, `Last-Modified` và `If-Modified-Since` có thể giảm response body. Nhưng timestamp có độ phân giải và clock behavior hạn chế, dễ bỏ qua nhiều edits gần nhau; ETag/revision thường phù hợp hơn cho dữ liệu thay đổi nhanh. Khi cả hai validator xuất hiện, HTTP semantics có độ ưu tiên rõ; nên để client/cache library tuân chuẩn.

### 10.5. 304 không có full body

Một anti-pattern:

~~~kotlin
if (response.code == 304) {
    return parseJob(response.body!!.string()) // wrong: no new body
}
~~~

Đúng ở tầng manual cache: cập nhật metadata, trả cached representation đã validate, hoặc fail/retry unconditional nếu cache body không tồn tại và contract cho phép. Với transparent OkHttp cache, **không** can thiệp thủ công vào 304 nếu library đã xử lý revalidation.

### 10.6. 304 giảm bytes nhưng không giảm request count

Một GET 304 vẫn phải qua network round trip, có DNS/TLS/RTT khi chưa có connection phù hợp và server cost (dù thường ít hơn). Một fresh cache hit có thể không gửi request; một revalidation 304 **vẫn gửi request nhưng ít body**. Metrics phải phân biệt:

~~~text
cache_fresh_hit          -> 0 network requests
cache_stale_revalidated  -> 1 network request, small 304
cache_miss_or_modified   -> 1 network request, full 200 body
inflight_coalesced       -> 1 network request for N subscribers
~~~

## 11. Cache phù hợp theo độ mới, quyền truy cập và giá trị dữ liệu

### 11.1. Chính sách đọc đề xuất

| Loại dữ liệu | Freshness | Cơ chế gợi ý | Khi offline |
|---|---|---|---|
| Icon tĩnh, font versioned | Dài, hash trong URL | Disk/memory cache, immutable. | Dùng local. |
| Catalog công khai ít đổi | Phút/giờ theo product | HTTP cache + ETag/304. | Hiện bản cached kèm tuổi nếu contract cho phép. |
| Job summary authenticated | Ngắn/được quản lý revision | Private cache + local DB scoped account. | Hiện snapshot với “Cập nhật lần cuối…”. |
| Danh sách quyền thao tác | Ngắn, revalidate trước critical action | Memory hoặc no-store theo rủi ro. | Không giả còn quyền nếu policy cần online. |
| Bản nháp chưa sync | Không TTL eviction | Durable DB/file + outbox. | Chỉnh tiếp được. |
| Token/secret/credentials | Không trong response cache thường | Keystore/Keychain policy, server revocation. | Không lộ trong logs/cache. |
| Ảnh thumbnail | LRU memory + disk theo owner/URL/size | Image loader với resize. | Hiển thị từ cache nếu file hợp lệ. |
| Payment/one-time code | Thường no-store, server authoritative | Không dùng stale cache cho quyết định. | Hiển thị rõ cần mạng. |
| Analytics events chưa gửi | Durable queue, retention explicit | Outbox/batched uploads. | Queue an toàn, không cache LRU. |

Thời lượng cụ thể **phụ thuộc sản phẩm và backend**; không dùng một TTL 5 phút cho mọi data class. Dữ liệu có giá trị pháp lý/an toàn hoặc quyền truy cập cần gate nghiêm hơn một icon.

### 11.2. Cache state rõ trong UI

~~~text
NotLoaded
Loading
Fresh(data, fetchedAt, revision)
Stale(data, lastValidatedAt, reason)
Refreshing(data)
Unavailable(error)
AccessDenied
~~~

Không chỉ dùng Boolean `loading` và `success`. Khi offline, UI có thể hiển thị **stale snapshot** nếu policy cho phép nhưng phải báo rõ tuổi/trạng thái; khi server trả 403, không tiếp tục hiển thị riêng tư như “offline cached allowed” chỉ vì cache cũ còn.

### 11.3. Stale-while-revalidate khác optimistic local edit

`stale-while-revalidate` hiển thị bản GET cũ trong lúc network cập nhật. **Optimistic edit** là ghi thay đổi của user vào local state trước server xác nhận. Hai cơ chế cùng có thể xuất hiện nhưng cần phân biệt provenance:

~~~text
serverRevision = 7
staleServerSnapshot = v7
localUnsyncedDraft = v7 + user edits
revalidate returns serverRevision = 8
~~~

Khi v8 tới, không được ghi đè nháp chưa sync bằng v8; cần merge/conflict rule. Cache invalidation đơn thuần không giải quyết merge nghiệp vụ.

### 11.4. Cache được quyền evict thì không là bản duy nhất

Memory LRU, HTTP Cache, `Caches` directory trên iOS/Android có thể bị xóa vì áp lực tài nguyên. **Không đặt duy nhất DRAFT-101/PHOTO-201 chưa sync trong cache có thể evict**. Hãy giữ durable data ở vị trí thích hợp, encrypt/partition theo account và có quota/storage policy rõ.

### 11.5. Cache policy là quyết định về rủi ro

Trong cuộc gọi GET có thể chọn **cache-first**, **network-first**, **stale-while-revalidate**, **cache-only** hay **network-only**, nhưng điều kiện không chỉ là offline/online:

- Cache-first: thích hợp dữ liệu không critical và freshness còn hợp lệ.
- Network-first: ưu tiên mới nhất, fallback dữ liệu stale có nhãn nếu hợp đồng cho phép.
- Stale-while-revalidate: hiển thị snapshot sớm, cập nhật dần; phải tránh nhấp nháy và overwrite local edits.
- Cache-only: hữu ích ảnh thumbnail, offline report đã tải; phải báo miss rõ.
- Network-only: cần cho hành động thanh toán/authorization confirmation hoặc API no-store.

## 12. Cache invalidation và quy tắc không làm rò dữ liệu

### 12.1. Khi nào invalidate?

- User **logout/đổi account/tenant/permission scope**.
- Server mutation thay `JOB-101` hoặc checklist revision.
- Role/entitlement thay đổi; token generation/ACL epoch đổi.
- Backend gửi event/notification đáng tin; vẫn revalidate nếu cần.
- App nâng API schema/serializer version không đọc được cache cũ.
- `Vary`/language/theme/representation thay đổi (khi nội dung thực phụ thuộc).
- Cache entry bị corrupt/checksum sai hoặc file đã bị OS xóa.
- TTL hết và online; chọn revalidate hoặc fallback có nhãn stale.

### 12.2. Hai loại invalidation

**Hard invalidate:** xóa hoặc ngăn reuse ngay, đặc biệt dữ liệu account đã logout/đổi quyền. **Soft stale:** giữ snapshot có thể hiển thị read-only trong lúc revalidate theo product policy, ví dụ catalog công khai. Không dùng soft stale cho dữ liệu bị thu hồi quyền hoặc thông tin có nguy cơ bảo mật cao.

### 12.3. Phạm vi tenant/account/session

Một cache chung có thể dùng key:

~~~text
cacheKey =
  hash(tenantId, accountId, permissionEpoch, resourceId,
       apiSchemaVersion, locale, representation)
~~~

Hash **không tự mã hóa** dữ liệu; nó chỉ làm key ít lộ trực tiếp. Nếu cache chứa body nhạy cảm, cần app-private storage/encryption khi thích hợp, và control cleanup on logout. Không tái dùng disk cache private giữa user A/B chỉ vì URL giống nhau.

### 12.4. Race khi logout giữa response và cache write

~~~text
t0 A requests JOB-101, accountGeneration=7
t1 A logs out, B logs in generation=8; A cache invalidated
t2 A response arrives late
t3 A response attempts to write shared cache
~~~

Nếu t3 không kiểm owner/gen, app có thể **tái đưa dữ liệu A vào cache B sau khi đã xóa A**. Cần guard ngay tại **cache insertion** chứ không chỉ UI apply. Request A có thể được cancel, nhưng cancellation là best effort.

### 12.5. Cache stampede khi cùng hết TTL

Nếu 20 callers cùng thấy entry stale và ai cũng revalidate, cache lại gây **20 HTTP requests**. Phối hợp *stale detection + single-flight revalidation*: với một canonical key, chỉ một GET `If-None-Match` in-flight; các subscribers khác chờ hoặc dùng stale trong giới hạn. Với nhiều thiết bị, backend/CDN còn cần rate limiting/request collapsing và ETag.

### 12.6. Invalidation trên nhiều tiến trình hoặc nhiều thiết bị

Memory map trong một process Android/iOS không tự gửi invalidation sang app extension, widget, separate process hoặc thiết bị thứ hai. Cần DB/change notifications, app group shared storage phù hợp, server invalidation/version và scope security riêng. Đồng bộ caches giữa thiết bị có thể tốn hơn việc revalidate; không thiết kế từ giả định tất cả devices chia chung RAM.

## 13. Nén HTTP: giảm bytes không đồng nghĩa giảm mọi latency

### 13.1. Content-Encoding và Accept-Encoding

Trong HTTP, client có thể quảng bá các cách giải mã mà nó hỗ trợ:

~~~http
GET /jobs/JOB-101 HTTP/1.1
Accept: application/json
Accept-Encoding: gzip, br
~~~

Server chọn encoding được hỗ trợ và trả:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Encoding: gzip
Vary: Accept-Encoding
Content-Length: 59392
~~~

`Content-Encoding` nói **body được mã hóa/nén như thế nào**; `Content-Type` vẫn là **media type của representation** sau giải nén. `Content-Length` khi có là kích thước **representation đã content-coded** trên wire, không phải độ dài JSON sau giải nén. HTTP transfer framing còn có chi phí header/TLS/transport nên đo total network bytes có thể khác.

### 13.2. gzip, Brotli, zstd có trade-off

| Encoding | Ưu điểm thường gặp | Lưu ý |
|---|---|---|
| gzip | Phổ biến, tương thích rộng trên backend/mobile clients. | CPU compress và dictionary kém so với một số codec mới ở dữ liệu nhất định. |
| Brotli (`br`) | Tốt với text/static assets trong nhiều cấu hình. | Mức chất lượng cao tốn CPU; cần negotiation/client support. |
| zstd | Cân bằng tốc độ/ratio tốt trong nhiều workload. | HTTP support/codec availability cần xác minh theo OS/client/server phiên bản. |
| identity | Không content-compress. | Thích hợp payload nhỏ, dữ liệu đã nén hoặc rủi ro side channel. |

**Không tự thêm `Accept-Encoding: br`** nếu client chưa cài decoder/adapter: một số HTTP libraries chỉ auto-decode gzip mặc định; các codecs khác phụ thuộc version hoặc module. Ví dụ OkHttp có transparent gzip theo điều kiện, Brotli cần hỗ trợ tương ứng; URLSession cũng phải được kiểm trong phiên bản deployment thực. Nếu app tự set header, cơ chế transparent decompression của library có thể thay đổi.

### 13.3. Phép tính dùng kích thước giả

Giả sử JSON trước nén là **240 KiB**, gzip thành **58 KiB**:

\[
\text{Reduction}
=\frac{240-58}{240}\times100\%
=75{,}833\ldots\%\approx75{,}8\%.
\]

Một lần tải tiết kiệm **182 KiB** của response body, tương đương **186.368 bytes**. Nếu 10 request độc lập đều có kích thước như vậy, tiết kiệm **1.820 KiB ≈ 1,777 MiB** so với 10 response body chưa nén. Đây là **số liệu fixture**, không có benchmark thực tế; ratio phụ thuộc JSON structure, dictionary, server compression level và content entropy.

### 13.4. Hiệu năng tổng có thể kém dù body nhỏ hơn

Với response nhỏ 200 bytes, chi phí tạo gzip stream/headers/CPU có thể vượt lợi ích bytes. Với CPU yếu, giải nén JSON lớn + parse + allocation có thể làm jank/ANR nếu chạy main thread. Trên đường truyền nhanh, bottleneck có thể ở CPU/render; trên cellular chậm, byte savings đáng giá hơn. Đo **end-to-end latency, CPU time, allocated bytes, energy và body bytes** theo device/network profile.

### 13.5. Không “nén hai lần” vô điều kiện

Nếu HTTP client đã tự giải nén `gzip`, app không được gọi `GZIPInputStream` lần nữa. Một số API trả response body **đã giải mã** và có thể sửa/ẩn `Content-Encoding`/`Content-Length` khi transparent decompress; đo network bytes ở tầng transport thay vì lấy length của chuỗi đã parse rồi gọi đó là wire size.

### 13.6. Compression và bảo mật

Compression có thể để lộ thông tin gián tiếp qua **độ dài ciphertext** khi response kết hợp secret và attacker-controlled reflective input (nhóm tấn công tương tự BREACH). Không chỉ dựa TLS mà khẳng định compression luôn bảo mật cho mọi token/secret. Với response nhạy cảm có input do attacker kiểm soát, đánh giá threat model: không phản chiếu secret cùng input, giới hạn/ngừng compression trong trường hợp cần, giảm dữ liệu tiết lộ. Không ghi payload đã giải nén chứa PII vào logs.

## 14. Nén request body và batch uploads: hai cách giảm chi phí khác nhau

### 14.1. Server có hỗ trợ request compression không?

Client có thể gửi:

~~~http
POST /sync/batch HTTP/1.1
Content-Type: application/json
Content-Encoding: gzip
Idempotency-Key: OP-301

<gzip-compressed JSON bytes>
~~~

Server **phải** hỗ trợ và giải mã `Content-Encoding: gzip` cho request, có giới hạn kích thước sau giải nén; nếu không, có thể trả 415 Unsupported Media Type hoặc lỗi contract khác. Đây không phải mặc định của mọi API. HTTP client cũng **không mặc nhiên gzip request body** chỉ vì server chấp nhận gzip responses.

### 14.2. Nén ở đâu trong pipeline?

~~~text
Domain mutation (validated)
  -> canonical payload + operation fingerprint
  -> serialize (JSON/Protobuf)
  -> optionally content-compress (gzip)
  -> HTTP request with correct encoding headers
  -> server decompress with resource limits
  -> verify/auth/validate/idempotent commit
~~~

Fingerprint cho idempotency phải có semantics được thỏa thuận giữa client/backend, không dựa vào compressed bytes vốn có thể khác khi compression level/dictionary thay đổi. Signed request phải tính chữ ký theo canonical representation được API contract định nghĩa—không tự thay đổi bytes rồi hy vọng server vẫn xác minh được.

### 14.3. Khi nào không nén request body?

- Payload rất nhỏ, overhead header/CPU cao hơn savings.
- Ảnh JPEG/HEIC/WebP, video, PDF nén sẵn hoặc dữ liệu entropy cao.
- Server chưa có decoder/request compression contract.
- Body streaming/chunked mà gzip wrapper phá resumable upload/range semantics.
- Multipart form có phần đã nén; không biết tổng body gain.
- Lớp bảo mật yêu cầu nội dung không được mixed compression theo threat model.

### 14.4. Batch khác gzip

Nếu có **30 telemetry events × 1 KiB**, gửi riêng từng event có 30 HTTP requests/headers/TLS scheduling; gửi 1 batch có thể giảm **request count**. gzip batch có thể thêm **byte savings**, nhưng hai cơ chế độc lập. Batch size phải giới hạn để không OOM, có partial success/retry granularity, event IDs để không duplicate và retention/privacy constraints.

### 14.5. Không batch các thao tác thiếu cùng semantics

Một batch chứa report A và report B trong cùng authenticated request là rủi ro cross-account. Một batch có 20 mutations không nên bị retry toàn bộ như “chưa gửi” khi server đã commit 18 mà ACK mất, trừ khi backend có atomic batch transaction/idempotency từng item được quy định. Cần account scope, per-item outcomes và stable IDs.

## 15. Định dạng dữ liệu: JSON, Protobuf, CBOR không tự là nén

### 15.1. Serialization khác content compression

`JSON` thân thiện debug, dễ tương thích, nhưng lặp field names. `Protocol Buffers`/`CBOR` có thể gọn hơn hoặc decode hiệu quả hơn với schema phù hợp; đây là **serialization format**, không phải phép nén gzip/Brotli. Có thể kết hợp `protobuf + gzip`, nhưng không mặc định có lợi trên mọi payload.

### 15.2. Quyết định theo workload

| Workload | Gợi ý kiểm thử |
|---|---|
| API nhỏ, dễ phát triển, không có issue bandwidth rõ | Giữ JSON; đo trước khi đổi. |
| Nhiều telemetry events lặp field names | So JSON, compact schema, batch, gzip. |
| Metadata GET có text lặp nhiều | Test gzip/br và ETag. |
| Realtime stream cần low latency | Đo encoding CPU, frame size, batching delay. |
| Upload binary/media | Dùng đúng media codec, không stringify base64 vô cớ. |

`Base64` làm tăng kích thước dữ liệu nhị phân xấp xỉ **4/3** trước tính padding/metadata, không phải compression. Với ảnh 8 MiB, base64 raw length xấp xỉ \(4\cdot\lceil 8\,388\,608/3\rceil =11\,184\,812\) ký tự ASCII, trước JSON framing/HTTP compression. Dùng binary upload/multipart/resumable contract khi phù hợp.

### 15.3. Đổi format có chi phí sản phẩm

Chuyển JSON sang Protobuf có thể giảm bytes nhưng cần schema evolution, backward compatibility, code generation, observability, app version rollouts và server support. Nếu khách hàng có nhiều app versions cũ, payload mismatch có thể tệ hơn savings. Cần test contracts và deploy incremental rollout, không “optimize” bằng cách phá client cũ.

### 15.4. Schema tối thiểu cũng là tối ưu

Trước khi thay toàn bộ wire format, hỏi:

- Endpoint có trả 40 fields nhưng màn chỉ cần 6 không?
- Có endpoint summary/field selection hợp đồng rõ không?
- Nhiều collections có cần phân trang/filter thay fetch toàn bộ không?
- Có redundant nested objects/n+1 API calls không?
- Có hidden PII được gửi dù UI không sử dụng không?

**Không tải dữ liệu không cần** thường tiết kiệm hơn đổi codec; nhưng phải giữ API contract và tránh làm quá nhiều request nhỏ thay một request phù hợp.

## 16. Ảnh/video: resize, decode và cache theo kích thước hiển thị

### 16.1. Độ lớn file và RAM không phải một

Một ảnh JPEG trên disk **8 MiB** có thể giải mã thành bitmap `4000 × 3000 × 4 bytes/pixel = 48.000.000 bytes ≈ 45,78 MiB` cho RGBA 8-bit, **chưa tính** overhead decode, copies, GPU textures và cache. Một danh sách 20 ảnh decode full có thể dùng hàng trăm MiB, dù thumbnail chỉ rộng 120dp.

### 16.2. Downsample theo target

Nếu ảnh 4000×3000 px chỉ cần hiển thị 600×450 px, bitmap RGBA giả định là `600×450×4 = 1.080.000 bytes ≈ 1,03 MiB`. Ratio decoded pixels:

\[
\frac{4000\cdot3000}{600\cdot450}
=44{,}44\ldots.
\]

Giảm kích thước bitmap ~**44,4 lần** cho một buffer pixel cùng format; **không có nghĩa file JPEG mới nhỏ hơn đúng 44 lần** vì entropy/quality/metadata. Đo encoded bytes riêng.

### 16.3. Các chiến lược ảnh

- **Thumbnails riêng** cho list, original cho zoom/download khi có nhu cầu.
- **Lazy load + prefetch giới hạn**, hủy task khi view rời màn nhưng không phá shared task cần cho view khác.
- **Memory LRU** cho decoded bitmaps; **disk cache** cho encoded files/derivatives.
- Key chứa **URL/asset ID, variant/size, transformation, content version, owner scope**.
- Dùng image loaders phù hợp: Android Coil/Glide/Picasso tùy stack; iOS AsyncImage/URLCache/NSCache hoặc thư viện tương đương theo yêu cầu.
- Không encode/recompress JPEG liên tục qua mỗi lần save vì suy giảm chất lượng tích lũy.
- Ảnh có EXIF/GPS phải được xử lý privacy/rotation/màu theo product, không vô tình upload metadata vị trí.

### 16.4. Format và tính tương thích

JPEG phù hợp ảnh chụp lossy; PNG phù hợp transparency/ảnh đồ họa một số trường hợp; WebP/AVIF/HEIC có thể tốt hơn tùy decoder, licensing/device OS, hardware acceleration và server pipeline. **Không** chọn một format duy nhất chỉ từ benchmark trên desktop; kiểm thiết bị Android/iOS mục tiêu, encode/decode CPU, hỗ trợ ở OS versions và fallback.

### 16.5. Video/audio

Video/audio cần codec/container/bitrate/resolution hợp lý, hardware decode và adaptive streaming nếu có. `gzip` trên MP4/AAC đã nén thường ít tác dụng. Streaming nên hỗ trợ range requests/resume/thumbnail/poster frames và network data saver; không cache vô hạn video riêng tư trong disk cache không có quota/eviction.

## 17. Android: OkHttp Cache, Room và request reuse

### 17.1. OkHttp Cache cho dữ liệu công khai

OkHttp hỗ trợ HTTP cache theo HTTP headers nếu client được cấu hình một `Cache`, backend gửi cacheable responses và storage path có quyền phù hợp. Ví dụ dưới chỉ dùng endpoint **catalog công khai**:

~~~kotlin
import android.content.Context
import okhttp3.Cache
import okhttp3.OkHttpClient
import okhttp3.Request
import java.io.File

fun makePublicCatalogClient(context: Context): OkHttpClient {
    val directory = File(context.cacheDir, "public_http_cache")
    val cache = Cache(directory, 20L * 1024L * 1024L)

    return OkHttpClient.Builder()
        .cache(cache)
        .build()
}

fun loadCatalog(client: OkHttpClient): String {
    val request = Request.Builder()
        .url("https://api.example.test/catalog")
        .get()
        .build()

    client.newCall(request).execute().use { response ->
        check(response.isSuccessful)
        return response.body?.string()
            ?: error("Expected catalog body")
    }
}
~~~

**Đây là synchronous network skeleton: không chạy `loadCatalog` trên UI thread**. Không tự gọi `response.body.string()` hai lần; body stream được consume một lần. Một `Cache` backing directory không được truy cập đồng thời bởi nhiều độc lập instances/clients không theo contract thư viện; thường quản lý một client/cache lifecycle rõ.

### 17.2. Cẩn thận với authenticated data

Ví dụ dùng public catalog để tránh hiểu nhầm: **một OkHttp disk cache chia sẻ cho A/B không tự trở thành account-partitioned cache chỉ vì request có header Authorization**. HTTP caching chuẩn xử lý các điều kiện `Authorization`, `private`, `Vary` ở tầng tương ứng, nhưng app có thể có **custom interceptors** phá rules hoặc cached representation chứa private data. Với dữ liệu authenticated, cân nhắc:

- Server `Cache-Control: no-store` cho dữ liệu nhạy cảm.
- Repository/Room có khóa account/tenant, permission epoch và security review.
- Một cache instance/partition được quản lý theo auth scope nếu thật sự cần disk HTTP caching.
- Xóa/invalidate account data sau logout, chặn late response tái chèn.
- Test B không bao giờ đọc body A dù URL/path giống.

**Không** dùng `CacheControl.FORCE_CACHE` để ép cache private/no-store và coi là tối ưu. FORCE_CACHE không biến dữ liệu stale thành dữ liệu được phép dùng hoặc hiện hành.

### 17.3. Phân biệt response từ network/cache

Ở OkHttp, `Response.cacheResponse` và `Response.networkResponse` có thể giúp phân tích một request lấy từ cache, network hay revalidation, tùy response chain. Mỗi loại có thể chứa **metadata response riêng**; cần đóng bodies và dùng cách thư viện khuyến nghị, không log full content. Về mặt test:

~~~text
First GET (cold, cacheable):
  API count = 1
  body = catalog rev1

Second GET while fresh:
  API count unchanged
  body = catalog rev1

Third GET when stale, server 304:
  API count = 2
  app receives effective representation rev1

After server rev2 + stale:
  API count = 3
  body = catalog rev2
~~~

Ở tầng network, `304` không mang body mới; adapter/cache có thể kết hợp với cached response. **Không** kiểm `response.code==304` tại application layer như điều kiện duy nhất để xác định revalidation.

### 17.4. Room là nguồn dữ liệu offline, không phải HTTP cache tự động

~~~kotlin
import androidx.room.Dao
import androidx.room.Entity
import androidx.room.Query
import androidx.room.Upsert

@Entity(
    tableName = "jobs",
    primaryKeys = ["accountId", "jobId"]
)
data class JobEntity(
    val accountId: String,
    val jobId: String,
    val revision: Long,
    val title: String,
    val lastValidatedAtEpochMs: Long
)

@Dao
interface JobDao {
    @Query(
        "SELECT * FROM jobs " +
        "WHERE accountId = :accountId AND jobId = :jobId"
    )
    suspend fun find(
        accountId: String,
        jobId: String
    ): JobEntity?

    @Upsert
    suspend fun upsert(row: JobEntity)
}
~~~

`@Upsert` yêu cầu Room version hỗ trợ; demo chưa có DB class/migrations/version guards/encryption. **Không** ghi đè local unsynced edits chỉ vì GET revalidation trả server revision mới. Server snapshot và local user draft có thể cần tách bảng/provenance; dùng transaction + conflict policy.

### 17.5. Repository đọc theo policy

~~~text
loadJob(A, JOB-101):
  read Room snapshot(account=A, jobId=JOB-101)
  if fresh and authorized:
      emit Fresh(snapshot)
  else if stale snapshot is allowed:
      emit Stale(snapshot, lastValidatedAt)
  coalesce one network revalidation
  if valid 200/304:
      commit new validator/revision transactionally
      emit Fresh(updated snapshot)
  if 403 or owner changed:
      do not continue exposing stale private data
~~~

Ví dụ là **state machine/pseudocode**, không phải đoạn code dùng thẳng. Khi network fail, policy quyết định có trả stale hay không; không bật stale fallback ngầm cho mọi endpoint.

### 17.6. Cache có giới hạn dung lượng

`20 MiB` chỉ là fixture; disk cache có eviction và có thể được OS thu hồi khi app cache directory bị dọn. Monitor actual hit ratio, bytes, eviction, disk pressure và account isolation. Nếu điện thoại chỉ còn ít dung lượng, không tiếp tục prefetch file không thiết yếu để làm đầy disk. Không lưu ảnh/video gốc chưa sync trong OkHttp cache.

## 18. Android: cache bitmap và decode đúng kích thước

### 18.1. Memory LruCache minh họa

~~~kotlin
import android.graphics.Bitmap
import android.util.LruCache

class ThumbnailMemoryCache(maxKilobytes: Int = 12 * 1024) {
    private val lru = object : LruCache<String, Bitmap>(
        maxKilobytes
    ) {
        override fun sizeOf(key: String, value: Bitmap): Int =
            maxOf(1, (value.byteCount + 1023) / 1024)
    }

    fun get(key: String): Bitmap? = lru.get(key)

    fun put(key: String, bitmap: Bitmap) {
        lru.put(key, bitmap)
    }

    fun clear() {
        lru.evictAll()
    }
}
~~~

`maxKilobytes=12*1024` nghĩa **12 MiB giả định** dành cho memory cache decoded bitmaps, không phải 12 MiB disk JPEG. Cache key phải chứa owner/asset/version/target size/transform. Mẫu chưa có kiểm overflow `byteCount`, concurrent image decoding ownership và memory pressure callbacks; production thường dùng image loader đã kiểm chứng thay vì tự duy trì LruCache phức tạp.

### 18.2. BitmapFactory downsample khi API phù hợp

~~~kotlin
import android.content.Context
import android.graphics.Bitmap
import android.graphics.BitmapFactory
import android.net.Uri

fun loadPreview(
    context: Context,
    uri: Uri,
    sampleSize: Int
): Bitmap? {
    require(sampleSize >= 1)

    val options = BitmapFactory.Options().apply {
        inSampleSize = sampleSize
        inPreferredConfig = Bitmap.Config.ARGB_8888
    }

    return context.contentResolver.openInputStream(uri)?.use {
        BitmapFactory.decodeStream(it, null, options)
    }
}
~~~

Đây là skeleton dùng **inSampleSize đã tính riêng**. Với yêu cầu 600px từ 4000px, phải tính scale phù hợp và test kích thước/quality; sampleSize có semantics phụ thuộc decoder và thường chọn lũy thừa của 2. `ImageDecoder` (API 28+) và Coil/Glide có cơ chế đặt target size và xử lý EXIF tốt hơn trong nhiều tình huống. `openInputStream` có thể fail khi URI permission hết hạn; catch I/O/security errors ở caller.

### 18.3. Downsampling không có nghĩa image upload đã nhỏ

Nếu UI decode preview nhỏ nhưng upload vẫn lấy file gốc 8 MiB, **network bytes không đổi**. Muốn giảm upload, tạo derivative riêng theo policy user/backend, encode codec/quality được chấp nhận, so size/checksum metadata và giữ bản gốc **nếu app cần**. Không âm thầm làm mất ảnh bằng chứng hiện trường chỉ vì muốn nén.

### 18.4. Tránh lưu trùng cùng ảnh nhiều lần

Nếu image loader đã có memory/disk cache, repository không nên tự tạo cache ảnh thứ hai thiếu quota và invalidation. Hai tầng cache có thể làm decoded bitmap được giữ **hai bản** cùng lúc. Đo peak heap/native memory và cache hit ratio của actual loader.

### 18.5. Kiểm trường hợp device RAM thấp

Tạo danh sách 100 thumbnail fixtures, cuộn nhanh, đổi màn 20 lần rồi đo:

- Peak allocations, Java/native heap, image decode count.
- Số bitmap cache entries và eviction.
- Frame drops/jank, cold vs warm scroll.
- Độ đúng của owner khi account switch.
- App có khôi phục UI sau process death mà không mất draft.

Test này cần device/emulator ngoài unit; code minh họa không phải báo cáo memory profile đã chạy.

## 19. iOS: URLCache, URLSession và phân vùng dữ liệu

### 19.1. URLCache cho HTTP responses

`URLSession` có thể dùng `URLCache` để tuân HTTP caching semantics theo response/request policy và session configuration. Ví dụ **chỉ cho catalog công khai**:

~~~swift
import Foundation

func makePublicCatalogSession() -> URLSession {
    let cache = URLCache(
        memoryCapacity: 4 * 1024 * 1024,
        diskCapacity: 20 * 1024 * 1024,
        diskPath: "public_catalog_cache"
    )

    let config = URLSessionConfiguration.default
    config.urlCache = cache
    config.requestCachePolicy = .useProtocolCachePolicy
    return URLSession(configuration: config)
}

func loadCatalog(using session: URLSession) async throws -> Data {
    let url = URL(string: "https://api.example.test/catalog")!
    let (data, response) = try await session.data(from: url)
    guard let http = response as? HTTPURLResponse,
          (200...299).contains(http.statusCode) else {
        throw URLError(.badServerResponse)
    }
    return data
}
~~~

Các mức **4 MiB memory/20 MiB disk** chỉ là giả lập. URLSession có thể tự giải nén HTTP content encoding được hỗ trợ; **không** tự decompress lần hai. `URLError.badServerResponse` trong skeleton không phân biệt 401/403/429/5xx; production cần typed error mapping, auth coordinator, cancellation và revision validation.

### 19.2. Dùng cache policy theo HTTP

`URLRequest.CachePolicy.useProtocolCachePolicy` cho phép tuân HTTP protocol policy. Các lựa chọn như `reloadIgnoringLocalCacheData`/`returnCacheDataElseLoad`/`returnCacheDataDontLoad` có behavior khác và có thể bỏ qua yêu cầu freshness theo use case. Không bật “cache data even if stale” cho permissions/payment chỉ để app trông nhanh. Khi cần UI offline stale có nhãn, quản lý tại repository theo policy domain.

### 19.3. Ephemeral session

`URLSessionConfiguration.ephemeral` hạn chế lưu persistent cache/cookies/credentials trên disk theo semantics configuration (có thể giữ bộ nhớ tạm trong phiên); phù hợp một số privacy scenarios. Nó **không** thay Keychain policy hoặc xóa dữ liệu app đã copy vào Core Data/FileManager. Nếu muốn HTTP disk cache xuyên app launch, cần phù hợp `default` config, response cacheability và lưu trữ được cho phép.

### 19.4. Dữ liệu account A/B

Đừng dùng cùng `URLCache.shared` và một `Map<String,Data>` chỉ key theo URL cho cả A/B nếu representation chứa dữ liệu riêng. Có thể chọn:

- Chỉ URLCache cho public/static endpoints.
- Private data do repository account-scoped và policy no-store/DB phù hợp quản lý.
- Nếu buộc cache HTTP cho authenticated endpoints, thiết kế **cache/session partition theo account**, invalidation khi logout và test cross-account, không tin một header tự bảo vệ mọi custom cache.

### 19.5. Background URLSession

Background `URLSessionConfiguration.background` phục vụ transfers có scheduling/lifecycle đặc biệt. Không dùng giả định “URLCache sẽ giải quyết mọi resume/retry và file outbox”. Mutation/upload cần durable operation ID, input file, account scope và backend idempotency; background completion có thể đến sau relaunch/logout. Test khi app background, process relaunch, permissions changed và files missing.

## 20. iOS: NSCache, ImageIO và ảnh thumbnail

### 20.1. NSCache cho decoded images

`NSCache` có thể evict entries dưới memory pressure; `totalCostLimit` là hint để giới hạn chi phí, **không phải hard guarantee**. Dùng owner/version/size trong key, không lưu secrets hoặc nháp chưa sync.

~~~swift
import UIKit
import Foundation

final class ThumbnailCache {
    private let storage = NSCache<NSString, UIImage>()

    init() {
        storage.totalCostLimit = 12 * 1024 * 1024
        storage.countLimit = 80
    }

    func get(key: String) -> UIImage? {
        storage.object(forKey: key as NSString)
    }

    func put(image: UIImage, key: String) {
        let cost = image.cgImage.map {
            $0.bytesPerRow * $0.height
        } ?? 1
        storage.setObject(
            image,
            forKey: key as NSString,
            cost: max(1, cost)
        )
    }

    func clear() {
        storage.removeAllObjects()
    }
}
~~~

Với image chỉ có CIImage/vector assets/frames khác nhau, `cgImage` có thể nil; cost estimate không tự tính mọi GPU memory. Production cần overflow handling, metadata/owner key và không tạo hàng loạt `UIImage` full resolution chỉ để lưu vào cache.

### 20.2. Tạo thumbnail bằng ImageIO

~~~swift
import Foundation
import ImageIO
import CoreGraphics

func decodeThumbnail(
    fileURL: URL,
    maxPixelSize: Int
) -> CGImage? {
    guard maxPixelSize > 0 else { return nil }

    let sourceOptions = [
        kCGImageSourceShouldCache: false
    ] as CFDictionary

    guard let source = CGImageSourceCreateWithURL(
        fileURL as CFURL,
        sourceOptions
    ) else { return nil }

    let thumbOptions: [CFString: Any] = [
        kCGImageSourceCreateThumbnailFromImageAlways: true,
        kCGImageSourceCreateThumbnailWithTransform: true,
        kCGImageSourceThumbnailMaxPixelSize: maxPixelSize
    ]
    return CGImageSourceCreateThumbnailAtIndex(
        source, 0, thumbOptions as CFDictionary
    )
}
~~~

Đây là ví dụ để giảm decode peak memory, chưa có error handling cho security-scoped file URLs, iCloud assets, color profile, animated images hoặc output encoding. Không tạo `Data(contentsOf: hugeFile)` chỉ để lấy preview nếu file-backed ImageIO đã đáp ứng. Nếu ảnh nguồn do PhotosPicker cung cấp, tuân giới hạn truy cập đã được người dùng cấp và cleanup.

### 20.3. NSCache vs URLCache vs file storage

| Công cụ | Nội dung phù hợp | Persistence | Eviction |
|---|---|---|---|
| `NSCache` | Decoded bitmap, small derived objects | RAM, không bền | OS/limit có thể xóa. |
| `URLCache` | HTTP response body/metadata có cache policy | Memory/disk tùy config | Bị evict/HTTP policy. |
| `Caches` directory | Derivatives có thể tải/tạo lại | Disk nhưng không đảm bảo tồn tại | OS/user cleanup có thể thu hồi. |
| Application Support/Documents | Draft/outbox/file mà app chịu trách nhiệm giữ | Durable theo sandbox/file protection/backup policy | App quản lý; không coi LRU. |
| Core Data/SQLite | Structured records, revisions, pending mutations | Durable DB | Migration/delete theo app policy. |

### 20.4. iPhone/iPad đa scene

Hai windows có thể cùng tải `JOB-101`. Nếu cùng account/scope và repository coordinator được share phù hợp, coalescing giúp bớt request. Nhưng một scene có thể chọn filter khác; UI request generation phải **per scene/stream**. Khi scene A đóng, không tự cancel shared GET mà scene B còn dùng theo chosen policy.

### 20.5. URLSession response cache không là single-flight mặc định được bảo đảm

Hai `URLSession.dataTask` đồng thời với cùng URL **không nhất thiết chỉ tạo một network request**. HTTP cache thường phục vụ những request tới **sau khi entry đã có**, còn hai misses đồng thời cần app-level request sharing hoặc cơ chế của framework được xác minh. Đừng coi cache hit ratio cao là bằng chứng không có duplicate in-flight misses.

## 21. iOS Swift Concurrency: actor single-flight và reentrancy

### 21.1. Vì sao actor phù hợp?

Một actor quản lý map các `Task` đang chờ có thể đảm bảo entry được tạo trước khi hai callers cùng dùng. Tuy nhiên actor **reenters** sau `await`: khi kết quả về, một waiter cũ có thể dọn entry đúng lúc task mới cho cùng key bắt đầu. Cần **identity guard** khi remove.

### 21.2. Swift skeleton có task identity

~~~swift
import Foundation

struct JobKey: Hashable, Sendable {
    let accountId: String
    let tenantId: String
    let permissionEpoch: Int
    let jobId: String
    let locale: String
}

struct JobResult: Sendable {
    let owner: String
    let revision: Int
    let title: String
}

actor JobRequestPool {
    private typealias Entry = (
        id: UUID,
        task: Task<JobResult, Error>
    )
    private var tasks: [JobKey: Entry] = [:]

    func load(
        key: JobKey,
        fetch: @escaping @Sendable () async throws -> JobResult
    ) async throws -> JobResult {
        let entry: Entry
        if let existing = tasks[key] {
            entry = existing
        } else {
            let new = (
                id: UUID(),
                task: Task { try await fetch() }
            )
            tasks[key] = new
            entry = new
        }

        do {
            let value = try await entry.task.value
            if tasks[key]?.id == entry.id {
                tasks.removeValue(forKey: key)
            }
            try Task.checkCancellation()
            return value
        } catch {
            if tasks[key]?.id == entry.id {
                tasks.removeValue(forKey: key)
            }
            throw error
        }
    }
}
~~~

**Đây là skeleton**, chưa production-complete: actor task ownership/lifetime, logout invalidation, cancellation policy (một caller cancel không tự hủy shared Task), max in-flight keys, backend auth credentials, typed errors, repository cache integration, task retry timing và Swift concurrency isolation theo compiler version đều cần test. `JobResult.owner` phải được kiểm ở tầng subscriber/repository trước cache write/UI apply. Nếu app đóng scene, task pool có thể vẫn giữ network work; quyết định policy rõ.

### 21.3. Test actor reentry

~~~text
1. Caller P1 calls load(key=A/JOB-101); fake fetch suspends.
2. Caller P2 calls load(same key); fake fetch invocation count must stay 1.
3. Release fake response; both P1/P2 see same valid result.
4. Immediately call load(key) again after completed entry cleanup:
   a new call is allowed if no cache fresh entry exists.
5. Logout A then login B; A's delayed result cannot populate B cache.
6. Cancel P1 alone; P2 must still complete under chosen policy.
~~~

Không dùng `Task.sleep(100ms)` để hy vọng hai callers overlap; test transport với barriers/continuations giúp xác nhận thật sự concurrent. Khi yêu cầu one-GET guarantee, test phải đo **transport call count** không chỉ hai callbacks nhận cùng nội dung.

### 21.4. Tránh Task cache không có eviction

Một map giữ completed `Task` mãi mãi sẽ trở thành **unbounded memory cache với lifetime không rõ**, thậm chí giữ references tới body/URLSession state. Pool nên remove after completion; nếu muốn kết quả cached lâu hơn, dùng cache riêng có TTL/cost/owner policy.

## 22. Offline-first: local DB và pending outbox không được hòa lẫn với cache

### 22.1. Dữ liệu quan trọng phải durable

Một ghi chú chưa sync có thể mang công sức 20 phút của người dùng. `NSCache`, `URLCache`, OkHttp Cache hoặc `Caches` dir **không được làm bản duy nhất**; OS có thể thu hồi. Dùng Room/Core Data/SQLite/app-private files với account scope và backup/encryption policy thích hợp, commit trước khi báo “Đã lưu trên thiết bị”.

### 22.2. Giao diện có thể hiện snapshot cũ nhưng không được mất sửa đổi

~~~text
Local:
  DRAFT-101 (base server revision 7)
  unsynced edits = "Đã kiểm tra lại"
  outbox OP-301 pending

Network GET:
  server revision 8, changed by another device

Wrong:
  overwrite entire local draft with server v8 and erase edits

Correct:
  keep durable local edits
  mark conflict / run domain merge policy
  do not mark OP-301 Synced until server acknowledgement
~~~

### 22.3. Background sync và tài nguyên

Android WorkManager/iOS BGTaskScheduler/background URLSession bị ảnh hưởng bởi mạng, pin, OS scheduling. Không tạo hai worker uploads cho cùng outbox item chỉ vì UI resume và network callback cùng tới. Dùng DB claim/status/idempotency key; tránh giữ CPU/network radio đánh thức liên tục khi không có work.

### 22.4. Stale read và online authorization

User có thể xem cached job trong chuyến đi không mạng theo policy, nhưng gửi mutation cần authorization hiện hành. Offline “đã từng có quyền” không có nghĩa server sẽ chấp nhận POST sau reconnect. UI tách **LocalSaved/Queued/Synced/Rejected/Conflict**, không dùng một dấu check xanh chung cho cả.

### 22.5. Cache invalidation không được xóa outbox

Khi server báo revision 8, chỉ invalidate/revalidate **cached GET representation**; không tự xóa outbox `OP-301` vì “cache đã cũ”. Khi user logout, xử lý outbox theo privacy/account policy chứ không để task A sử dụng token B.

## 23. Đo hiệu quả: benchmark tách request, byte, CPU và cache freshness

### 23.1. Có baseline trước khi sửa

Một benchmark cần cố định:

- Build/OS/device class, phiên bản app, debug/release-like và network profile.
- Cold start hay warm start, cache trống hay đã prewarm.
- Account/tenant, số lượng data records, revision/ETag.
- Số concurrent UI subscribers, số lần user mở màn và thời điểm.
- Tốc độ link, RTT, packet loss, server fixture response time.
- Vị trí đo: network HTTP client, domain repository, UI render, DB, backend.
- Điều kiện pin/nhiệt/memory pressure và mức vận hành background.

Không benchmark cache bằng cách so **cold baseline** với **warm optimized** rồi quy toàn bộ chênh lệch cho coalescing. Nên có ít nhất cold-vs-cold, warm-vs-warm và kiểm update/invalidation correctness.

### 23.2. Các metrics khác nhau

| Metric | Định nghĩa mẫu | Không chứng minh điều gì? |
|---|---|---|
| `logicalReadCount` | Số ý định đọc từ UI/repository. | Không bằng network requests. |
| `transportGETCount` | Số GET thực gửi tới HTTP stack/server. | Không đo bytes hay stale correctness. |
| `inflightCoalescedSubscribers` | Callers dùng chung đang in-flight. | Không là cache fresh hits. |
| `freshCacheHits` | Response dùng local còn fresh. | Không là 304 revalidations. |
| `revalidation304Count` | Server trả 304 và cached body hợp lệ. | Không phải zero network. |
| `200NetworkCount` | HTTP 200 có full body. | Còn Content-Encoding khác. |
| `wireBytes` | Số bytes thật qua network theo tầng đo. | Không là decoded JSON length. |
| `decodedBytes` | Bytes sau content decompression. | Không tương đương RAM object graph. |
| `p50/p95Latency` | Phân vị thời gian end-to-end. | Không thay UX/core correctness. |
| `peakMemory` | Max heap/native/device metric. | Không chỉ kích thước disk file. |
| `CPU/energy` | Workload CPU và pin/radio pressure. | Không giảm tuyến tính với bytes. |
| `staleErrorRate` | Số lần UI dùng snapshot sai so contract. | Một cache hit nhanh có thể vẫn sai. |

### 23.3. Hiểu đúng mẫu số cache hit

Giả sử 80 cache lookups gồm **44 fresh hits, 16 stale entries được server 304 xác nhận, 20 full fetches**.

- **Fresh hit rate:** \(44/80=55\%\).
- **Revalidation fraction:** \(16/80=20\%\).
- **Reused body fraction:** \((44+16)/80=75\%\).
- **Network request count:** \(16+20=36\), **không phải 20**.

Nếu product dashboard chỉ ghi “cache hit=75%”, hãy nêu rõ nó đếm **body reuse** hay **zero-network hit**. `304` có network RTT và header bytes; hai metrics phục vụ quyết định khác nhau.

### 23.4. Phép tính requests và bytes

Một màn được mở **12 lần**, mỗi lần có **5 panels** đồng thời GET cùng một job (không có cache hợp lệ giữa các lần mở trong tình huống này).

| Phương án | GET thực gửi | Body size mỗi GET | Tổng body |
|---|---:|---:|---:|
| Không coalesce, không nén | \(12\times5=60\) | 240 KiB | 14.400 KiB = **14,0625 MiB** |
| Coalesce mỗi lần mở, không nén | 12 | 240 KiB | 2.880 KiB = **2,8125 MiB** |
| Coalesce + gzip 58 KiB | 12 | 58 KiB | 696 KiB = **0,6797 MiB** |

So với baseline, phương án cuối tiết kiệm \(14.400-696=13.704\) KiB, tức **95,1667% response body bytes**. Đây là **kịch bản giả lập**; không cộng thêm cache hit rate từ tình huống khác. Nếu cùng 12 lần mở đều nằm trong một freshness window và không có invalidation, số network GET có thể còn **1**, nhưng đó là **giả định khác** phải ghi riêng.

### 23.5. RTT và goodput: mô hình tối giản

Với **240 KiB body**, goodput **256 KiB/s**, RTT fixed **120 ms**, bỏ mọi overhead:

\[
T_{\rm raw} = 0{,}120+\frac{240}{256}
=1{,}0575\ \mathrm{s}.
\]

Body gzip **58 KiB**:

\[
T_{\rm gzip} = 0{,}120+\frac{58}{256}
=0{,}3465625\ \mathrm{s}.
\]

Chênh lý tưởng khoảng **710,94 ms** cho một response, **trước** CPU compression/decompression, server delay, TLS/retransmits và parse/render. Một cache fresh hit có thể tránh round-trip 120ms nhưng vẫn có cost local lookup/parse. Không suy metrics production trực tiếp từ phương trình lý tưởng.

### 23.6. Android và iOS instrumentation

- **Android:** OkHttp `EventListener`/network client instrumentation, backend request counts, Android Studio Network/CPU/Memory profiler, Perfetto, Macrobenchmark khi phù hợp; Kotlin timing ở domain boundaries. Log metadata redacted, không raw payload/token.
- **iOS:** `URLSessionTaskMetrics`/`URLSessionTaskTransactionMetrics` khi API/SDK hỗ trợ, Instruments (Time Profiler/Allocations/Network/Energy), MetricKit diagnostic metrics và backend. Phân biệt network transfer vs local cache, encoded vs decoded bytes nếu công cụ cung cấp.
- **Cả hai:** dùng **test-only correlation ID** và monotonic local intervals, đối soát với server fixture; không ghép các clocks monotonic của hai thiết bị thành một timeline chung.

### 23.7. Kiểm benchmark không phá tính đúng

Đo cả **server record count**, **permission/owner mismatches**, **old revision applied**, **lost local edits**, **cache stale beyond policy**. Một bản tối ưu giảm 95% bytes nhưng cho B xem private report A hoặc làm mất DRAFT-101 là **FAIL** bất kể latency p95 đẹp.

## 24. Tối ưu có thứ tự: chọn cơ chế mang lại lợi ích lớn nhất

### 24.1. Quy trình quyết định

~~~mermaid
flowchart TD
    OBS[Measure request count, bytes, CPU, freshness failures] --> HOT{Duplicate concurrent GETs?}
    HOT -->|Yes| SINGLE[Canonical key + single-flight]
    HOT -->|No| EXTRA{Payload mostly unused?}
    SINGLE --> EXTRA
    EXTRA -->|Yes| SMALL[Trim fields, pagination, thumbnail variants]
    EXTRA -->|No| COMP{Text body large, compression supported?}
    SMALL --> COMP
    COMP -->|Yes| ZIP[Negotiate gzip/br; measure CPU]
    COMP -->|No| STALE{Repeated reads, cacheable?}
    ZIP --> STALE
    STALE -->|Yes| CACHE[HTTP cache/DB policy + invalidation]
    STALE -->|No| MEASURE[Measure again; locate next bottleneck]
    CACHE --> MEASURE
~~~

Mỗi nhánh còn có gate **account/privacy, data freshness, idempotency và capability support**. Flowchart không có nghĩa bắt buộc triển khai theo một thứ tự cố định: nếu profiler cho thấy bitmap decode chiếm 80% CPU, ưu tiên image downsampling dù duplicate GET cũng tồn tại.

### 24.2. Một ví dụ quyết định bằng rủi ro

| Tối ưu đề xuất | Lợi ích dự kiến | Nguy cơ | Điều kiện triển khai |
|---|---|---|---|
| Coalesce 5 GET cùng job | 5 → 1 network call trong cửa sổ overlap. | Key thiếu owner, cancellation sai. | Canonical identity + shared task tests. |
| gzip JSON 240 → 58 KiB | Giảm ~75,8% body. | CPU/side channel/decoder mismatch. | Negotiate, profile, security review. |
| Cache public icon 24h | Giảm repeated GET. | Icon version thay nhưng URL không đổi. | Versioned URL/invalidation. |
| Cache permission list 24h | Có thể ít network. | Cho thao tác user đã mất quyền. | **Không chấp thuận** nếu cần fresh authorization. |
| Downsample 4000×3000 → 600×450 | Giảm decoded pixel buffer ~44,4×. | Mất chi tiết nếu dùng cho evidence gốc. | Derivative preview riêng, giữ original theo policy. |
| Batch 30 events | Ít request/headers. | Partial ack, duplicate, memory. | Per-event IDs/backoff/retention. |

### 24.3. Khi nào không cache dù thấy performance gain?

Không cache/cần revalidate nghiêm ngặt với: OTP, tokens, quyền truy cập critical, prices cần server confirmation, giao dịch chuyển tiền, thông tin có yêu cầu xóa ngay, dữ liệu theo từng tenant khi chưa có isolation. Cũng tránh cache nếu response cực nhỏ, tần suất dùng hiếm, invalidation phức tạp hơn mỗi lần fetch.

### 24.4. Eviction policy theo loại dữ liệu

**LRU** thích hợp nhiều ảnh/thumbnails tái tạo được. **TTL** phù hợp freshness. **Size limit/quota** bảo vệ disk/RAM. **Priority-aware eviction** giữ ảnh đang xem, giảm prefetch nền trước. **No eviction** chỉ đúng cho bản nháp/operation chưa sync thuộc durable storage có quota & cleanup policy khác; khi thiết bị hết chỗ phải hướng dẫn user, không tự xóa.

### 24.5. Đánh giá energy thực tế

Một request nhỏ có thể làm cellular radio thoát trạng thái tiết kiệm, nên giảm request count có thể giảm radio wakeups. Nhưng batching quá lâu làm user chờ, nén quá mạnh chạy CPU nóng và aggressive prefetch tải nhiều hơn lượng user xem. Energy cần đo trên thiết bị thật/cấu hình network phù hợp; đừng tuyên bố “tiết kiệm 60% pin” chỉ từ giảm 60% bytes.

## 25. Ma trận 48 ca kiểm thử request, cache, nén và tài nguyên

Các mã `T01–T48` là **thiết kế kiểm thử**, chưa phải kết quả đã chạy. Mỗi ca có riêng **fixture setup → fault/trigger → expected oracle → cleanup**. Không cộng dồn cache/account/data giữa các ca trừ khi từng ca nêu rõ chuỗi nhiều bước.

### 25.1. T01–T12: request sharing, debounce và mutation

| Mã | Setup / trigger | Expected oracle |
|---|---|---|
| **T01** | 5 panels cùng GET `A/JOB-101`, fake network bị giữ ở barrier. | Transport GET count **1**, cả 5 nhận đúng representation. |
| **T02** | 5 GET cùng URL nhưng 3 của A, 2 của B. | Ít nhất **2 owner-scoped calls**, không share private response giữa A/B. |
| **T03** | 2 GET cùng URL/owner nhưng `Accept-Language: vi` và `en`. | Khác key/representation; không trộn ngôn ngữ. |
| **T04** | Panel 1 cancel khi Panel 2 vẫn chờ shared GET. | Panel 2 hoàn thành theo policy, không bị hủy bởi Panel 1. |
| **T05** | Loader GET trả 503, entry in-flight kết thúc lỗi. | Map được cleanup; retry phù hợp không bị giữ failed Deferred vĩnh viễn. |
| **T06** | 20 keys khác nhau đồng thời, app có max-inflight policy. | Không vượt limit; không deadlock hoặc unbounded map. |
| **T07** | Search `a, ab, abc` ở 0,100,180ms, debounce trailing 300ms. | Một search `abc` đủ điều kiện t≈480ms, fake clock rõ. |
| **T08** | Search query mới về trước query cũ. | Kết quả UI mới giữ nguyên, old response bị discard. |
| **T09** | Infinite-scroll phát cùng page cursor 4 lần. | Một logical page fetch khi cùng query/owner. |
| **T10** | POST `OP-301` commit rồi ACK mất; client retry. | Same idempotency key, server count **1**. |
| **T11** | Double-tap tạo hai requests từ một submit action. | UI/domain xác định one operation; backend không duplicate mutation. |
| **T12** | HTTP + repository + worker đều cấu hình retry. | End-to-end attempt budget không nhân 3×3×3 vô hạn. |

### 25.2. T13–T24: HTTP cache, validators và owner isolation

| Mã | Setup / trigger | Expected oracle |
|---|---|---|
| **T13** | Public catalog first cold GET cacheable. | Server 200, cache entry hợp lệ, body đúng. |
| **T14** | GET lại catalog trước `max-age` hết. | **Zero** network requests tăng thêm (nếu cache client hoạt động). |
| **T15** | Entry stale + ETag, server trả 304. | **Một** conditional GET, dùng cached body hợp lệ. |
| **T16** | Entry stale + ETag, server trả 200 revision mới. | New body/validator thay entry cũ, UI bản mới. |
| **T17** | `Cache-Control: no-cache`. | Có thể store nhưng **phải revalidate** trước reuse. |
| **T18** | `Cache-Control: no-store`. | Không lưu/reuse response trong HTTP cache; custom storage tuân privacy contract. |
| **T19** | `Vary: Accept-Language`, đổi vi→en. | Không dùng cached Vietnamese response cho English request. |
| **T20** | `Vary: *`. | Không reuse theo Vary matching thông thường. |
| **T21** | `304` trả nhưng local cached body bị xóa. | Không parse 304 như body mới; fallback/error hợp đồng đúng. |
| **T22** | Server GET A delayed, A logout/B login, A response về. | Không reinsert A body vào B cache, không render A ở B. |
| **T23** | Account A role/permissionEpoch thay đổi. | Key/invalidation thay, không reuse unauthorized data. |
| **T24** | 20 callers revalidate cùng một stale `JOB-101`. | Single-flight revalidation, không 20 conditional GET. |

### 25.3. T25–T36: compression, image decode và media

| Mã | Setup / trigger | Expected oracle |
|---|---|---|
| **T25** | JSON 240 KiB gzip 58 KiB. | Body reduction ~**75,83%**, đo encoded/decoded riêng. |
| **T26** | Server không hỗ trợ `br`, app chỉ có gzip decoder. | Negotiation chọn encoding được hỗ trợ, không corrupted body. |
| **T27** | Client transparent gzip, app cố giải nén thêm. | Test bắt double-decompression và loại code thừa. |
| **T28** | 200-byte JSON với gzip. | So total bytes + CPU; không ép nén nếu overhead lớn. |
| **T29** | Request `Content-Encoding:gzip` nhưng server chưa hỗ trợ. | Hợp đồng trả lỗi rõ, không coi server tự giải nén. |
| **T30** | Server nhận compressed body 50 KiB giải nén thành payload khổng lồ. | Server giới hạn size/ratio/time, ngăn decompression bomb. |
| **T31** | JPEG `PHOTO-201` đã nén 8 MiB, thêm gzip. | Đo gain nhỏ/CPU; không giả mọi binary nén tốt. |
| **T32** | Decode 4000×3000 pixel RGBA. | Buffer ~48.000.000 bytes, monitor peak RAM. |
| **T33** | Decode thumbnail 600×450 pixel. | Buffer ~1.080.000 bytes, UI đủ chất lượng. |
| **T34** | Thay 100 thumbnails bằng full-resolution decoded bitmaps. | Test phát hiện memory/jank regression. |
| **T35** | Ảnh có EXIF orientation/GPS. | Correct rotation, privacy metadata theo policy. |
| **T36** | Batch 30 events, server ack partial 18. | Đối soát 12 events chưa xác nhận; retry an toàn bằng stable IDs, không gửi trùng 18. |

### 25.4. T37–T48: lifecycle, battery, tài khoản và đo lường

| Mã | Setup / trigger | Expected oracle |
|---|---|---|
| **T37** | Android Activity recreate khi 5 callers chờ. | Không tạo thừa GET do UI lifecycle nếu repository scope phù hợp. |
| **T38** | iOS hai scenes cùng đọc one job cùng owner/scope. | Coalesce khi intentional sharing, riêng UI generations. |
| **T39** | Background/prefetch tải ảnh 20 item nhưng user chỉ xem 3. | Budget data/battery; prefetch không vượt policy. |
| **T40** | OS memory pressure evicts LRU/NSCache. | UI cache miss tải/tạo lại được, draft chưa sync không mất. |
| **T41** | Disk cache bị xóa trong lúc offline. | Không crash; hiển thị missing/placeholder, không nhầm draft durable. |
| **T42** | Account A logout, B login khi refresh GET/thumbnail A còn in-flight. | B không đọc private cache A. |
| **T43** | Cached job rev7, local unsynced edit, server rev8. | Không overwrite edits; conflict policy. |
| **T44** | WorkManager/network callback đồng thời gửi `OP-301`. | One logical operation/one server record, không new key. |
| **T45** | CPU thermal throttling sau khi bật Brotli quality rất cao. | Đo end-to-end; có thể giảm compression level. |
| **T46** | Cold vs warm benchmarks so khác cache state. | Report tách cohorts; không claim speedup giả. |
| **T47** | 80 lookups: 44 fresh,16 revalidated 304,20 misses. | Fresh 55%, body reuse 75%, network GET **36**. |
| **T48** | Feature nhanh hơn nhưng test B đọc dữ liệu A. | **FAIL** bất kể hit ratio/bytes cải thiện. |

### 25.5. Oracle tối thiểu cho mỗi nhóm

- **Request:** count tại HTTP transport và backend, canonical request key, số logical callers.
- **Cache:** fresh/stale/304/miss, headers, owner/tenant/permission epoch, revision và cache body validity.
- **Compression:** raw/encoded/decoded bytes, CPU time, content encoding, decoder compatibility, memory peak.
- **Media:** encoded file size, dimensions, decoded buffer, frame rate, quality/metadata/ownership.
- **Security:** logout invalidation, owner guard trước cache write, ACL của backend.
- **Durability:** DB/outbox vẫn còn sau process death/eviction.

Nếu test không xác minh được fault thật được kích hoạt (ví dụ fake 304 nhưng code đi đường cache-only và không gửi conditional GET), ghi **INCONCLUSIVE** chứ không đánh PASS.

## 26. Bài thực hành: tối ưu màn chi tiết JOB-101 và upload PHOTO-201

### 26.1. Dữ kiện chung

Ứng dụng Android/iOS giả lập có hai tài khoản thử **A và B**. Màn chi tiết công việc `JOB-101` có 5 panels cùng cần `GET /jobs/JOB-101`; kết quả A có checklist revision 7, trong khi kết quả B thuộc permission scope khác. `DRAFT-101` là dữ liệu chưa sync của A; `OP-301` là một mutation POST có idempotency key bền. Để tính toán, sử dụng **1 KiB = 1.024 bytes** và **1 MiB = 1.024 KiB**.

- **JSON raw body:** 240 KiB mỗi GET.
- **gzip body:** 58 KiB mỗi GET; giả định HTTP headers/CPU/transport overhead không tính trong bài tính body savings.
- **12 lần mở màn:** mỗi lần 5 panels cùng GET; mặc định trong ca tính tổng, cache **không fresh giữa các lần mở**, nhưng coalescing trong một lần mở vẫn có thể áp dụng.
- **Cache metadata:** nếu ca đề cập, server hỗ trợ `ETag: "job-r7"`, `Cache-Control: private, max-age=60`, và revalidation `If-None-Match`.
- **Ảnh:** `PHOTO-201` là JPEG encoded **8 MiB**, ảnh 4000×3000 px; thumbnail target 600×450 px, giả định RGBA **4 bytes/pixel** trong phép tính.
- **Mạng mẫu:** goodput 256 KiB/s, RTT cố định 120ms; bỏ TLS/headers/CPU/server latency trừ khi ca yêu cầu thảo luận.
- **Telemetries:** 30 events trong một batch; mỗi event có stable ID, backend có thể ack từng event.
- **In-flight policy:** GET cùng canonical key share một repository-owned request. Một caller cancel không cancel shared task nếu caller khác còn dùng.

**Mỗi ca C1–C20 độc lập.** Reset cache/clock/server/account/requests và không lấy thành công hay dữ liệu của ca trước làm trạng thái ban đầu. Nếu một ca ghi riêng chuỗi nhiều bước, chỉ các bước **trong chính ca ấy** được nối nhau. Đây là **đề đào tạo**, không phải đo thực nghiệm.

### 26.2. Đề bài C1–C20

| Ca | Tình huống độc lập | Câu hỏi |
|---|---|---|
| **C1 — In-flight** | 5 panels A cùng GET một key, fake server giữ response tới khi đủ 5 subscribers. | Số transport GET lý tưởng? Có cần cache body lâu dài không? |
| **C2 — Account isolation** | 3 panels A và 2 panels B cùng gọi URL y hệt, private data. | Coalesce thành mấy group? Có được share body A→B không? |
| **C3 — Cancel** | Hai panels cùng chờ shared GET; Panel 1 rời màn. | Có hủy network không? Panel 2 được gì? |
| **C4 — Debounce** | User gõ `a` t0, `ab` t100ms, `abc` t180ms; debounce trailing 300ms. | Query nào phát và sớm nhất lúc nào? |
| **C5 — 12 màn** | 12 lần mở × 5 GET, không có cache giữa lần mở; chỉ thêm single-flight mỗi lần. | Baseline và optimized GET count? |
| **C6 — Tổng bytes** | C5, baseline body 240 KiB mỗi GET, optimized 12 GET gzip 58 KiB. | Tổng before/after/saved KiB và phần trăm giảm? |
| **C7 — Nén một body** | 240 KiB JSON gzip thành 58 KiB. | Giảm bao nhiêu KiB/bytes/%? |
| **C8 — TTL và 304** | GET lần 1 nhận rev7+ETag; cache stale, server trả 304. | Bao nhiêu GET network trong lần revalidate? Body nào hiển thị? |
| **C9 — no-cache vs no-store** | API X trả `Cache-Control: no-cache`, API Y trả `no-store`. | Endpoint nào được store/reuse sau validation? |
| **C10 — Hit accounting** | 80 lookups: 44 fresh, 16 304 revalidation, 20 misses. | Fresh hit rate, body reuse rate, số network GET? |
| **C11 — Vary language** | Một response `Vary: Accept-Language`, user đổi `vi` sang `en`. | Có thể trả cùng cached body không? |
| **C12 — Late A response** | A logout, B login trước khi GET A hoàn thành, A response về sau khi cache A đã xóa. | Kiểm ở đâu để không reinsert A vào B? |
| **C13 — Permission stale** | Cached permission list cũ cho biết user có thể Approve, server vừa revoke. | Có nên cho Approve offline dựa cache? |
| **C14 — JPEG gzip** | JPEG 8 MiB đã encoded, app định gzip lần nữa. | Có thể kỳ vọng giảm như JSON 75,8% không? Đo gì? |
| **C15 — Bitmap memory** | RGBA 4000×3000 vs 600×450, 4 bytes/pixel. | Bytes, MiB mỗi buffer và ratio? |
| **C16 — Batch partial** | Gửi 30 events, backend xác nhận **18 đã commit**. | Retry toàn bộ 30 hay chỉ phần chưa xác nhận? |
| **C17 — POST lost ACK** | `OP-301` server commit report R-101, ACK mất, client timeout. | Retry với key nào? Server count sau reconciliation? |
| **C18 — Local edits** | Cache server rev7, user sửa `DRAFT-101` offline; GET mới lấy server rev8. | Có overwrite local edits không? |
| **C19 — Base64** | Encode binary 8 MiB bằng base64, chưa tính framing JSON. | Số ký tự base64 theo công thức và tác động? |
| **C20 — Latency model** | Body raw 240 KiB vs gzip 58 KiB, goodput 256 KiB/s và RTT 120ms. | Thời gian lý tưởng mỗi phương án và chênh lệch? |

### 26.3. Bài nộp

1. Lập bảng C1–C20: **request identity, cache scope/policy, number of network attempts, encoded/decoded bytes, data owner, expected UI/server/DB state**.
2. Vẽ luồng **5 panels → in-flight coordinator → 1 GET → cached/validated response** và luồng **server commit → lost ACK → same-key retry**.
3. C5/C6/C7/C10/C15/C19/C20 phải ghi rõ **đơn vị, phép tính, giả định và kết quả**, không dùng chữ “nhanh hơn nhiều” thay số.
4. Với C2/C11/C12/C13, giải thích risk **cross-account/representation/freshness** và trường hợp cấm cache.
5. Với C3/C8/C16/C17/C18, chỉ rõ **tác vụ nào còn tiếp tục**, local cache hay durable store, server evidence và không được mất dữ liệu.
6. Chọn ít nhất 8 ca làm unit/contract tests, nêu ca nào cần HTTP sandbox hoặc thiết bị Android/iOS thật để kiểm decode/CPU/energy.
7. Tạo mock report chỉ có operation IDs giả, size/latency/owner scope/test outcome; **không log auth tokens, GPS, ảnh thật hoặc PII**.

### 26.4. Tiêu chí đánh giá

| Nhóm | Trọng số đề xuất |
|---|---:|
| Request sharing/cancellation và mutation correctness | 25% |
| HTTP freshness/cache owner isolation | 25% |
| Compression/math và memory/media | 25% |
| Offline/account lifecycle và UI states | 15% |
| Reproducible metrics/evidence và privacy | 10% |

Đây là tiêu chí **đào tạo**. Nếu một bài tối ưu giảm request nhưng cho B xem cache A, làm mất DRAFT-101 hoặc tạo duplicate R-101, nên xem là lỗi correctness/security nghiêm trọng dù các phép tính khác đúng.

## 27. Lời giải chi tiết C1–C20 và kiểm tra các phép tính

### 27.1. Bảng đáp án tổng hợp

| Ca | Kết quả / quyết định | Oracle |
|---|---|---|
| **C1** | **1 GET**, 5 subscribers, không cần cache lâu dài. | Fake transport call count 1 khi requests overlap. |
| **C2** | **2 groups theo owner** (A, B), không share private A body sang B. | Owner key và cache write/read guard. |
| **C3** | Panel 1 hủy chờ; shared GET vẫn phục vụ Panel 2. | P2 success; cancel P1 không cancel repository Task. |
| **C4** | Chỉ search **`abc`** ở **t=480ms** nếu không gõ thêm. | Fake clock + call count 1. |
| **C5** | Baseline **60 GET**, coalesced **12 GET**. | Mỗi mở màn có đúng 1 network call. |
| **C6** | Before **14.400 KiB**, after **696 KiB**, saved **13.704 KiB**, giảm **95,1667%**. | Body byte counters, không cộng cache thêm. |
| **C7** | Giảm **182 KiB = 186.368 bytes ≈75,8333%**. | Raw/encoded body sizes. |
| **C8** | **1 conditional GET network** ở lần revalidate; cache body rev7 vẫn dùng sau 304 hợp lệ. | ETag matching + local body tồn tại. |
| **C9** | `no-cache`: có thể lưu, **phải revalidate** trước reuse; `no-store`: không được store theo HTTP caching semantics. | HTTP cache behavior/headers. |
| **C10** | Fresh **55%**, body reuse **75%**, network GET **36**. | 44 zero-network, 16 revalidation, 20 full fetch. |
| **C11** | Không reuse Vietnamese representation cho English request nếu `Vary` phụ thuộc language. | Hai variants/keys. |
| **C12** | Chặn A response ở **cache insertion** và UI, sau B login. | A/gen cũ != B/gen mới. |
| **C13** | Không được cấp Approve dựa quyền cached đã revoke. | Recheck backend authorization; offline UI giới hạn. |
| **C14** | Không thể mặc định JPEG cũng giảm ~75,8% bằng gzip. | Đo bytes thực/CPU/quality, tránh double-compress. |
| **C15** | RGBA full **48.000.000 bytes ≈45,78 MiB**, thumb **1.080.000 bytes ≈1,03 MiB**, ratio **44,44×**. | Pixel dimensions/config, memory profiler. |
| **C16** | Giữ 18 committed; **reconcile 12 chưa được xác nhận**, retry an toàn theo từng stable ID. | Per-event server status/idempotency, không duplicate. |
| **C17** | Retry **cùng key OP-301** hoặc lookup; server record count **1**. | Server committed R-101 + idempotency replay. |
| **C18** | **Không** overwrite local unsynced edits bằng server v8. | Durable draft + conflict/merge policy. |
| **C19** | **11.184.812 base64 characters** cho 8 MiB binary, trước framing. | \(4\lceil n/3\rceil\), ~33% inflation. |
| **C20** | Raw **1,0575s**, gzip **0,3465625s**, chênh **0,7109375s** lý tưởng. | Correct KiB/s and RTT assumptions. |

### 27.2. C1–C3: coalescing chỉ xảy ra khi cùng identity và overlap

~~~text
C1:
  P1..P5 request key=(A, JOB-101, locale=vi, permissionEpoch=7)
  request pool creates ONE task
  fake API request count=1
  five callers await same transport outcome

C2:
  P1..P3 key=(A, JOB-101, ...)
  P4..P5 key=(B, JOB-101, ...)
  two in-flight groups, two backend-authorized reads

C3:
  P1 cancels its waiting coroutine/Task
  shared repository task stays alive for P2
  P2 receives result under chosen policy
~~~

C2 không khẳng định B có quyền với resource A; backend có thể trả **403** cho B. Hai groups là **số request identity khác nhau tối thiểu trong policy**, không bảo đảm mỗi response đều thành công. Trong tất cả cases, nếu logout xảy ra trước apply, response cũ phải được guard.

### 27.3. C4: debounce trailing có một mốc cuối

~~~text
Event "a"   at   0ms -> eligible at 300ms if no newer input
Event "ab"  at 100ms -> resets to 400ms
Event "abc" at 180ms -> resets to 480ms
No more input -> emit "abc" at 480ms (virtual clock)
~~~

User-visible delay còn gồm network/UI render, không phải tất cả kết quả hiện ở t=480ms. Với Kotlin `debounce` và Swift `Task`, test dùng virtual scheduler/barriers thay sleep thật để xác định event đúng.

### 27.4. C5/C6: tránh cộng savings sai

\[
N_\mathrm{baseline}=12\times5=60,\qquad
N_\mathrm{singleflight}=12\times1=12.
\]

\[
B_\mathrm{baseline}
=60\times240=14\,400\ \mathrm{KiB}.
\]
\[
B_\mathrm{optimized}
=12\times58=696\ \mathrm{KiB}.
\]
\[
B_\mathrm{saved}=14\,400-696
=13\,704\ \mathrm{KiB}.
\]
\[
\mathrm{Reduction}
=\frac{13\,704}{14\,400}\times100\%
=\boxed{95{,}1667\%}.
\]

Hai tối ưu là **coalescing 5→1 trong mỗi lần mở** và **gzip 240→58 KiB**. Không cộng thêm “fresh cache hit” nếu đề nói giữa 12 lần mở cache không fresh. Ngay cả khi bytes giảm 95%, elapsed latency thực không nhất thiết giảm cùng tỷ lệ.

### 27.5. C7: body size đơn vị KiB và bytes

\[
240-58=182\ \mathrm{KiB}
=182\times1024
=\boxed{186\,368\ \mathrm{bytes}}.
\]

\[
\frac{182}{240}\times100\%
=\boxed{75{,}8333\%}.
\]

Nếu backend trả JSON rất khác fixture, tỷ lệ sẽ đổi. Wire bytes còn headers/TLS/transport; gzip CPU/decompression và JSON parse có thể ảnh hưởng performance.

### 27.6. C8/C9/C11: HTTP caching không là Map theo URL

**C8:** lần fetch đầu có body rev7/ETag. Khi stale, một GET gửi `If-None-Match`; server trả `304`, HTTP cache dùng lại **body rev7 có sẵn** và cập nhật metadata. Nếu body đã bị xóa, 304 một mình **không chứa representation để render**.

**C9:** `no-cache` không cấm lưu, nhưng cần revalidate trước reuse; `no-store` cấm store theo HTTP cache contract. **C11:** `Vary: Accept-Language` buộc cache phân biệt request headers ảnh hưởng body. Không gửi cached Vietnamese text cho English request.

### 27.7. C10: đếm cache hits một cách không gây hiểu nhầm

\[
\text{Fresh hits}=44/80=55\%.
\]
\[
\text{Body reused}=(44+16)/80=75\%.
\]
\[
\text{Network GET count}=16+20=\boxed{36}.
\]

16 revalidations 304 **tiết kiệm body** nhưng vẫn gửi request. Một dashboard gắn nhãn “75% hit rate” phải giải thích đó là **body reuse rate** chứ không phải 75% không dùng network.

### 27.8. C12/C13: bảo vệ cache không chỉ ở UI

~~~text
Given:
  A request starts with owner A / session generation 7
  A logs out, B logs in generation 8
  A response arrives

Required before cache insert AND before UI apply:
  responseOwner == intendedCachePartitionOwner
  requestSessionGeneration == currentApplicableSession
  currentPermissionScope allows this representation

Expected:
  no A response in B cache or B UI
~~~

Một request hợp lệ lúc bắt đầu có thể không còn hợp lệ để apply khi kết thúc. Với danh sách quyền (C13), backend vẫn quyết định authorization; cache có thể hỗ trợ render cũ có nhãn nếu hợp đồng cho phép, **không** cấp quyền Approve offline từ bản quyền đã revoke.

### 27.9. C14/C15: encoded bytes khác memory

JPEG 8 MiB đã dùng codec nén; gzip thêm có thể giúp ít hoặc không giúp và mất CPU. Muốn preview nhẹ, giảm **decoded dimensions**:

\[
4000\times3000\times4=48\,000\,000\ \text{bytes}.
\]
\[
600\times450\times4=1\,080\,000\ \text{bytes}.
\]
\[
\mathrm{Ratio}=
\frac{48\,000\,000}{1\,080\,000}
=\boxed{44{,}44\times}.
\]

Đổi sang MiB: \(48\,000\,000/1\,048\,576\approx45{,}78\) MiB và \(1\,080\,000/1\,048\,576\approx1{,}03\) MiB. Một thumbnail JPEG encoded trên disk **không chắc** giảm đúng 44,44 lần vì codec/quality/entropy khác. Giữ bản gốc khi app cần cho nghiệp vụ.

### 27.10. C16/C17: partial batch ack và lost response

**C16:** 18 events đã được backend xác nhận commit phải được đánh dấu done; 12 events **chưa được xác nhận** cần query status hoặc retry bằng stable per-event IDs theo contract. Nếu server có thể đã commit một phần trong 12 trước khi phản hồi mất, không được tạo event mới khác ID và coi toàn bộ chưa làm.

**C17:** server đã commit R-101; client timeout nên thấy **UnknownOutcome**, không phải ConfirmedFailure. Reconcile `OP-301` hoặc retry với **cùng idempotency key**; backend count vẫn **1**. Đừng dùng HTTP GET coalescing để giải quyết POST side effects.

### 27.11. C18: cache và local edit có provenance khác

Server rev8 có thể chứa thay đổi từ thiết bị khác. Draft local dựa rev7 đã có user edits chưa sync; không được coi một GET rev8 như lệnh “overwrite local” và xóa công sức user. Giữ local edits bền, ghi server snapshot riêng và chạy conflict resolution. Cache invalidation chỉ thay dữ liệu **có thể tái tạo**, không xóa outbox.

### 27.12. C19: base64 không phải compression

\[
n=8\times1\,048\,576=8\,388\,608\ \text{bytes},
\]
\[
L_\mathrm{base64}=4\left\lceil\frac{n}{3}\right\rceil
=4\times2\,796\,203
=\boxed{11\,184\,812\ \text{characters}}.
\]

Với base64 ASCII, số ký tự cũng là bytes nếu ghi dưới dạng ASCII/UTF-8 không biến đổi; tăng khoảng \(33{,}33\%\) trước JSON framing. HTTP compression có thể giảm một phần overhead của biểu diễn base64 nhưng không có nghĩa base64 trở thành hiệu quả hơn binary upload. Không gắn ảnh gốc vào JSON payload lớn vô cớ.

### 27.13. C20: mô hình RTT + body transfer

\[
T_\mathrm{raw}=0{,}120+\frac{240}{256}
=\boxed{1{,}0575\ \mathrm{s}}.
\]
\[
T_\mathrm{gzip}=0{,}120+\frac{58}{256}
=\boxed{0{,}3465625\ \mathrm{s}}.
\]
\[
\Delta T = 1{,}0575-0{,}3465625
=\boxed{0{,}7109375\ \mathrm{s}}
\approx711\ \mathrm{ms}.
\]

Đây là **ước lượng lý tưởng**: không bao gồm server compression/decompression CPU, TLS, retransmits, radio wakeups, JSON parse và UI render. Nếu client decompression mất thêm 150ms, tiết kiệm end-to-end thực tế nhỏ hơn, phải đo. Goodput là **256 KiB/s**, không phải 256 kbit/s.

### 27.14. Một UX đáp án minh họa

| Data state | Microcopy |
|---|---|
| Cache fresh | Không bắt buộc hiển thị “offline” khi policy xác nhận còn fresh. |
| Server rev stale mà offline | “Đang xem bản đã lưu (cập nhật lần cuối …).” |
| Revalidating | “Đang cập nhật…” mà không khóa toàn bộ màn nếu có snapshot hợp lệ. |
| Local draft chưa sync | “Đã lưu trên thiết bị, chờ đồng bộ.” |
| Backend 403 | “Tài khoản hiện tại không có quyền xem hoặc thực hiện thao tác.” |
| POST timeout outcome unknown | “Chưa xác nhận kết quả; đang kiểm tra lại.” |
| 304 with missing body | “Không có bản lưu để hiển thị; cần tải lại khi có mạng.” |

Không được hiện “Đã đồng bộ” chỉ vì cache hit, hoặc hiện “Bạn còn quyền phê duyệt” chỉ vì permission list cached v1.

## 28. Test harness: đo những tối ưu thực sự đang chạy

### 28.1. Các dependency nên inject

~~~text
NetworkRepository
  -> RequestIdentityFactory(account, tenant, locale, permissionEpoch)
  -> InFlightGetCoordinator
  -> MemoryCache(typed key, cost, eviction)
  -> HttpClient(Cache-Control, ETag, Content-Encoding)
  -> LocalDataStore(account-scoped durable state)
  -> Clock (monotonic + HTTP date policy)
  -> MetricsSink(redacted)

Test doubles:
  ControlledTransport (can hold/release responses)
  FakeClock (can advance without sleep)
  FakeCache (records hit/miss/TTL)
  FakeServerLedger (commit/lost-ACK)
  FakeSession (A/B owner+generation changes)
~~~

Mỗi fake cần mô phỏng **đúng tầng**. Một fake cache trả data không đi qua HTTP client chưa chứng minh `OkHttp Cache`/`URLCache` tuân `Cache-Control`; một fake network timeout chưa chứng minh server đã commit; một fake image object 1MiB chưa chứng minh thiết bị decode/evict thực.

### 28.2. Kotlin test cho một GET in-flight

~~~kotlin
import kotlinx.coroutines.CompletableDeferred
import kotlinx.coroutines.async
import kotlinx.coroutines.test.runCurrent
import kotlinx.coroutines.test.runTest
import kotlin.test.Test
import kotlin.test.assertEquals

class InFlightGetTests {
    @Test
    fun concurrentSubscribersShareOneFetch() = runTest {
        val responseGate = CompletableDeferred<String>()
        val pool = InFlightGet<String, String>(backgroundScope)
        var transportCalls = 0

        suspend fun fakeNetwork(): String {
            transportCalls++
            return responseGate.await()
        }

        val first = backgroundScope.async {
            pool.get("A:JOB-101:vi") { fakeNetwork() }
        }
        val second = backgroundScope.async {
            pool.get("A:JOB-101:vi") { fakeNetwork() }
        }
        runCurrent()
        assertEquals(1, transportCalls)

        responseGate.complete("revision-7")
        runCurrent()
        assertEquals("revision-7", first.await())
        assertEquals("revision-7", second.await())
    }
}
~~~

Code gọi **chính `InFlightGet` ở mục 6**, không tự đếm hai calls trong test rồi tuyên bố đã dedup. Test dùng `kotlinx.coroutines.test`; kiểm version compiler/test library và đảm bảo `backgroundScope` được phép chạy jobs với shared test scheduler. Có thể thêm assertions: hai keys A/B → 2 fetches; cancel one waiter không ảnh hưởng caller khác; loader failure được dọn; logout làm old response không được cached.

### 28.3. Test TTL bằng fake clock

~~~kotlin
data class CacheSnapshot<T>(
    val value: T,
    val expiresAtElapsedMs: Long
)

fun <T> isFresh(
    snapshot: CacheSnapshot<T>?,
    nowElapsedMs: Long
): Boolean =
    snapshot != null &&
    nowElapsedMs < snapshot.expiresAtElapsedMs

val sample = CacheSnapshot("revision7", 60_000L)
check(isFresh(sample, 59_999L))
check(!isFresh(sample, 60_000L))
~~~

Đây là **app-level TTL trong cùng boot**, không là HTTP RFC age implementation. Production phải xử lý restart/wall-clock skew và server Cache-Control/ETag riêng; đơn vị `ElapsedMs` không được lưu sang reboot và coi là đồng hồ cùng gốc.

### 28.4. Swift test request identity

~~~swift
import XCTest

struct CacheKey: Hashable {
    let account: String
    let jobId: String
    let locale: String
    let permissionEpoch: Int
}

final class CacheIdentityTests: XCTestCase {
    func testAccountsDoNotSharePrivateKey() {
        let a = CacheKey(
            account: "A",
            jobId: "JOB-101",
            locale: "vi",
            permissionEpoch: 7
        )
        let b = CacheKey(
            account: "B",
            jobId: "JOB-101",
            locale: "vi",
            permissionEpoch: 8
        )
        XCTAssertNotEqual(a, b)
    }

    func testLocaleChangesRepresentation() {
        let vi = CacheKey(
            account: "A",
            jobId: "JOB-101",
            locale: "vi",
            permissionEpoch: 7
        )
        let en = CacheKey(
            account: "A",
            jobId: "JOB-101",
            locale: "en",
            permissionEpoch: 7
        )
        XCTAssertNotEqual(vi, en)
    }
}
~~~

Các tests trên chỉ xác nhận **key equality**; để chứng minh data không leak cần tích hợp repository/URLSession/NSCache storage, logout invalidation, delayed A response và backend ACL. Nếu app có tenant khác nhưng cùng account string, thêm tenant vào key.

### 28.5. HTTP sandbox contract test 200→304→200

~~~text
Given controlled endpoint:
  GET #1 -> 200; body rev7; ETag "r7"; max-age=60

At fresh age:
  GET #2 through same client -> no transport call increase

After freshness expires:
  GET #3 -> request header If-None-Match: "r7"
          -> server responds 304
          -> repository still gets full cached rev7

After server rev8 and cache stale:
  GET #4 -> If-None-Match: "r7"
          -> server responds 200 body rev8 + ETag "r8"
          -> repository updates correct owner scope
~~~

Chạy với **real OkHttp Cache/URLCache** và một HTTP sandbox để verify framework adapter. Thay wall/HTTP clock bằng proxy/server headers kiểm soát theo thư viện, không chỉ mock repository trả “304”. Nếu test library cache tuân HTTP age khác giả định, chỉnh fixture/headers đúng RFC; không force expiration bằng cách sửa file cache trực tiếp trong lúc client đang dùng.

### 28.6. Compression end-to-end fixture

~~~text
Request:
  Accept-Encoding: gzip (when supported)

Server:
  240 KiB JSON source
  gzip representation of 58 KiB
  Content-Encoding: gzip; Vary: Accept-Encoding

Assert:
  network encoded response body = 58 KiB (fixture)
  decoded JSON body = 240 KiB (fixture)
  parsed job revision and owner match source
  no manual double-decompression
  CPU time, memory allocations and latency recorded separately
~~~

Nếu HTTP library tự decompress, **application code có thể không thấy encoded bytes**; dùng server/wire metrics hoặc network instrumentation để phân biệt. Test gzip invalid/truncated body và **decompression output limit** ở server cho request bodies.

### 28.7. Thử lỗi cache và lifecycle

- Cache directory bị dọn → load fallback không crash.
- Device offline + cache miss → báo không có dữ liệu, không invent fresh state.
- `Cache-Control: no-store` → không có stored entry ở HTTP cache sau request.
- User A logout/B login khi A request in-flight → no cached A body in B partition.
- DRAFT-101 local durable survives LRU eviction/process restart.
- Permission change → old cached permission list không cho action trái policy.
- Server 304 nhưng local body missing → không parse body rỗng như JSON.
- 20 simultaneous revalidations → one conditional GET nếu coordinator đã thiết kế.

### 28.8. Dữ liệu test và cleanup

Chỉ dùng synthetic JSON/ảnh giả. Setup đúng server response/ETag/body/owner trước test; cleanup xóa sandbox rows, invalidate test cache, khôi phục network profile. Không làm đầy disk máy cá nhân để gây cache eviction; dùng isolated test app/container/emulator. **Không** đưa raw traffic/auth credentials vào test report.

## 29. Anti-pattern: “tối ưu” làm rò dữ liệu, tốn tài nguyên hoặc sai số đo

| Anti-pattern | Hậu quả | Cách sửa/kiểm |
|---|---|---|
| Chỉ dùng URL string làm coalescing key. | Share private A/B. | Include owner/tenant/representation/permission epoch. |
| Gộp POST theo URL như GET. | Mất mutation hợp lệ. | Logical operation + server idempotency. |
| Hai panels cùng GET nhưng tạo hai Deferred trước mutex. | Vẫn gửi 2 requests. | Publish task atomically under lock. |
| Một caller cancel cả shared network task. | Callers khác fail. | Repository-owned task hoặc refcount policy. |
| Giữ completed Tasks mãi trong in-flight map. | Memory leak, stale results. | Remove on completion; cache riêng có TTL. |
| Failed task không cleanup. | Retry luôn nhận lỗi cũ. | Cleanup/error transition đúng order. |
| Cùng key nhưng `Accept-Language` khác. | Dữ liệu hiển thị sai ngôn ngữ. | Honor `Vary`/representation identity. |
| Global auth token được đọc lúc gửi request B cho key A. | Cross-account network request. | Capture validated owner/session context; server ACL. |
| Dùng `debounce` cho mọi nút Submit. | Mất user intent hoặc không chống duplicate backend. | Domain mutation identity và idempotency. |
| Throttle autosave khiến không persist edit cuối. | Mất bản nháp. | Durable writes/flush policy. |
| Lầm 304 = zero network. | Báo sai hit rate. | Tách fresh hit/conditional GET/body reuse. |
| Lấy 304 body parse như 200 JSON. | Parse error, loss of cached representation. | Reuse validated cached body. |
| Có 304 nhưng cached body đã bị OS xóa. | UI trống/crash. | Fallback/unconditional reload theo contract. |
| `no-cache` bị hiểu là không được lưu. | Bỏ mất khả năng revalidate hiệu quả. | Store only when allowed, revalidate before reuse. |
| `no-store` bị bỏ qua bởi custom cache. | Lưu dữ liệu server cấm cache. | Privacy/security policy gate. |
| Cache private response trong global Map<URL,Body>. | B xem dữ liệu A. | Per-owner partition + invalidation. |
| Xóa cache A lúc logout nhưng A response đến sau lại ghi vào B. | Rò dữ liệu sau invalidation. | Guard cả **cache write**, không chỉ UI. |
| Tăng TTL mỗi lần user mở màn. | Data stale sống mãi. | Correct creation/fetch age semantics. |
| Tự tạo cache TTL nhưng bỏ `Age`/`Date` HTTP. | Sai freshness qua intermediaries. | Let HTTP cache handle RFC age. |
| Cache permissions/entitlement 24h để giảm GET. | Người đã bị revoke vẫn thao tác. | Critical authorization revalidation. |
| Cache stale được hiển thị như fresh. | UX lừa người dùng. | Stale badge/timestamp khi policy cho phép. |
| Cached GET ghi đè unsynced draft. | Lost local edits. | Separate provenance + conflict handling. |
| DRAFT-101 chỉ nằm trong cache directory. | OS eviction mất công sức user. | Durable DB/file/outbox. |
| Prefetch 100 images user chỉ xem 3. | Tốn data/battery/cache. | Bounded prefetch based on UX. |
| Tạo hai image caches cùng giữ full bitmap. | Memory tăng, OOM. | Dùng one image pipeline, cost metrics. |
| Decode JPEG 8MiB tưởng RAM 8MiB. | Heap/GPU peak quá cao. | Downsample decoded pixels. |
| Nén gzip lên JPEG/HEIC như nén JSON. | CPU tăng, bytes giảm ít. | Media codec/resize theo quality. |
| Nén JPEG lặp qua mỗi lần save. | Giảm chất lượng tích lũy. | Giữ original, tạo derivative một lần. |
| Dùng thumbnail thay original evidence. | Mất chi tiết cần kiểm tra. | Preserve original theo domain policy. |
| Upload EXIF/GPS không kiểm privacy. | Lộ vị trí. | Strip/retain metadata theo explicit policy. |
| Client thêm `Accept-Encoding: br` nhưng không có decoder. | Corrupt/unsupported response. | Negotiate only supported codecs. |
| Gzip thủ công sau khi library đã auto-decompress. | Double-decompression failure. | Hiểu HTTP adapter semantics. |
| Gzip 200-byte JSON với CPU cao. | Overhead lớn hơn savings. | Profile thresholds/ratio. |
| Compressed body được tính là decoded JSON length. | Byte savings đo sai. | Encoded vs decoded vs wire metrics. |
| Không giới hạn decompressed request size. | Resource exhaustion/compression bomb. | Backend output/ratio/time limits. |
| Dùng base64 như compression. | Payload lớn hơn ~33%. | Binary upload/appropriate serialization. |
| Batch 30 events rồi retry toàn bộ sau partial ack. | Duplicated events. | Per-item status/stable IDs. |
| Retry POST với new idempotency key sau lost ACK. | Duplicate report. | Same key/reconciliation. |
| 3 tầng retry không phối hợp. | Up to 27 attempts. | One logical retry budget. |
| Coi `URLCache` tự coalesce mọi simultaneous misses. | Duplicate requests vẫn có. | Explicit in-flight coordinator. |
| Tin `NSCache.totalCostLimit` là hard RAM cap. | Memory pressure/OOM vẫn có thể xảy ra. | Profiler + platform-aware eviction. |
| Đặt URLCache/OkHttp cache quá lớn trên disk gần đầy. | Ảnh hưởng app/file lưu bền. | Quota/memory/disk pressure policy. |
| Benchmark cold baseline vs warm optimized. | False performance gain. | Matched cache/network cohorts. |
| 304 counted as fresh hit. | Cache KPI sai. | Separate network count/body reuse. |
| Giảm bytes suy ra giảm cùng tỷ lệ pin. | Kết luận không có evidence. | Device energy profiling. |
| Chỉ đo avg latency, bỏ p95/jank. | User vẫn thấy slow tails. | p50/p95, frame time, CPU/allocations. |
| Tối ưu mà không test owner/ACL. | Speedup đi kèm data leak. | Security correctness gates. |
| Ghi PASS dù transport chưa thật sự gộp requests. | False confidence. | Barrier + transport call count. |

## 30. Checklist kỹ thuật: request, compression, cache, platform và bảo mật

### 30.1. Trước khi quyết định tối ưu

- [ ] Đã có baseline cùng build/OS/device/network/cache state.
- [ ] Đã đo network GET/POST count theo màn/operation, không chỉ log call site.
- [ ] Đã phân biệt latency server, transfer, parse, image decode và UI render.
- [ ] Đã tìm N+1 requests, multiple UI observers và repeated pages/prefetch.
- [ ] Có product freshness requirement, data classification và account scope.
- [ ] Có owner của các caches, coordinator và retry budgets.
- [ ] Có phép kiểm đúng/sai trước/sau: revision, role, ACL, server record count.
- [ ] Có kế hoạch kiểm cold/warm/offline/background/low-memory.
- [ ] Không đưa debug-only profiling bypass vào release build.

### 30.2. In-flight single-flight

- [ ] Canonical key chứa method/path/query/representation phù hợp.
- [ ] Key bao gồm account/tenant/permission epoch cho private resources.
- [ ] Hai GET cùng key/overlap chỉ tạo một transport request.
- [ ] Hai GET khác account/locale/scope không bị coalesce nhầm.
- [ ] Map entry được publish atomically trước khi task bắt đầu.
- [ ] Completed/failed/canceled tasks được cleanup đúng task identity.
- [ ] Một subscriber cancel không hủy shared task mà caller khác cần theo policy.
- [ ] Có max in-flight keys/concurrency budgets để tránh memory blowup.
- [ ] Response tới muộn không reinsert old owner cache sau logout.
- [ ] Một task hoàn thành không bị giữ như unbounded implicit cache.
- [ ] Có test hai concurrent subscribers dùng barrier, không chỉ gọi tuần tự.
- [ ] Đã đánh giá prefetch và UI navigation dùng chung request đúng scope.

### 30.3. UI events và mutation safety

- [ ] Search có debounce/distinct/trailing policy phù hợp UX.
- [ ] Old query response không overwrite query mới; guard cả success/error.
- [ ] Pagination cùng cursor/filter không gọi nhiều GET vô ích.
- [ ] Throttle autosave không làm mất edit cuối nếu process death.
- [ ] Submit double-tap không tạo logical mutation khác khi user chỉ muốn gửi một lần.
- [ ] POST/PATCH có stable operation ID, payload fingerprint, owner scope.
- [ ] Backend idempotency được enforce atomically, không chỉ client UI button disable.
- [ ] Timeout after server commit được reconcile bằng same key.
- [ ] HTTP/repository/WorkManager retry budgets không nhân tải vô hạn.
- [ ] Account logout không gửi mutation A với token B.

### 30.4. HTTP Cache-Control, validators và stale rules

- [ ] Phân biệt `no-store` với `no-cache` và `private` với encryption.
- [ ] Freshness tuân headers/HTTP age hoặc domain TTL rõ ràng.
- [ ] Không tự gia hạn TTL mỗi lần đọc stale cache.
- [ ] `Vary` được tôn trọng, không mix locales/representations.
- [ ] `ETag`/`If-None-Match` revalidation xử lý 304 đúng.
- [ ] 304 không bị parse body trống như full JSON.
- [ ] Khi body cached missing/corrupt, có fallback đúng.
- [ ] Ghi nhận fresh hit, revalidation 304 và modified 200 riêng.
- [ ] Offline stale UI có timestamp/indicator khi product cho phép.
- [ ] Critical permission/payment action không chỉ dựa cached state.
- [ ] Cache invalidate sau account/tenant/role/permission change.
- [ ] Delayed old owner response không thể chèn lại vào cache mới.
- [ ] Local unsynced draft và cached server snapshot không bị trộn/ghi đè.

### 30.5. Android

- [ ] OkHttp Cache dùng backing directory đúng, có quota và singleton lifecycle.
- [ ] Server headers cacheable được kiểm với MockWebServer/HTTP sandbox.
- [ ] Không force-cache authenticated/no-store responses tùy tiện.
- [ ] Room DB account-scoped, revision/lastValidatedAt và migrations rõ.
- [ ] Coroutine coordinator có Mutex/Deferred cleanup/cancellation tests.
- [ ] Compose recomposition không tự phát duplicate fetches.
- [ ] Image loader downsample theo target view và cache key size/transform.
- [ ] Bitmap memory LRU được cap/evict; không giữ nhiều full-size bitmaps.
- [ ] WorkManager enqueue/claim outbox đúng một logical operation.
- [ ] Process death không xóa durable drafts/upload jobs.
- [ ] Memory profiler/Perfetto dùng đo sau tối ưu trên thiết bị phù hợp.

### 30.6. iOS

- [ ] URLSession/URLCache cấu hình đúng cache policy/disk scope.
- [ ] Private account data không vô ý nằm trong global shared URL-only cache.
- [ ] Cache miss/revalidation 304 được test với controlled server.
- [ ] NSCache cost/count limit và memory pressure eviction được thử.
- [ ] ImageIO/Photos asset thumbnails giữ đúng orientation/metadata policy.
- [ ] Swift actor in-flight map có identity guard khi reenter sau await.
- [ ] One subscriber Task cancellation không phá nhu cầu của subscribers khác.
- [ ] SwiftUI scene/query generations không trộn results khi nhiều windows.
- [ ] Background URLSession input files/idempotency/outbox có durability.
- [ ] Token/Keychain secrets không vào URLCache/disk logs.
- [ ] Instruments/URLSessionTaskMetrics/MetricKit được dùng có chọn lọc, không coi mọi property sẵn ở mọi SDK.

### 30.7. Compression và media

- [ ] Negotiation `Accept-Encoding` và `Content-Encoding` theo client/server support.
- [ ] gzip/br/zstd codec compatibility được kiểm ở OS targets thật.
- [ ] Không double-decompress khi HTTP library đã giải mã.
- [ ] Tách JSON body raw/encoded/wire bytes và CPU parse/decompress.
- [ ] Request compression chỉ bật nếu backend đã có contract.
- [ ] Decompression size/time/ratio limits chống resource exhaustion.
- [ ] Không gzip thêm mọi ảnh/video đã compressed.
- [ ] Không nhầm Protobuf/CBOR hoặc base64 với compression.
- [ ] Image downsampling giữ quality/EXIF/color/privacy semantics.
- [ ] Có derivative thumbnail/preview nếu không muốn upload/giải mã original.
- [ ] Batch partial ACK có per-item stable IDs và reconciliation.
- [ ] Compression side-channel threat model được xét khi phản hồi chứa secrets.

### 30.8. Đo lường, tài nguyên và release

- [ ] Cache hit rate công bố đúng mẫu số, tách 304 khỏi fresh hit.
- [ ] GET count được đối chiếu với actual transport/backend.
- [ ] Encoded body bytes không lấy từ decoded JSON size.
- [ ] p50/p95, jank, peak RAM và CPU/energy đo ngoài breakpoint/debugger.
- [ ] Test cả cold/warm cache và server invalidation/new revision.
- [ ] Test data isolation: A/B, tenant, role changes và permissions revoked.
- [ ] Test offline cache miss + disk eviction + process restart.
- [ ] Test bộ ảnh lớn trên Android/iOS RAM thấp.
- [ ] Không có false “Synced” từ cached GET hoặc local queued record.
- [ ] Có đo regression với build release-like, synthetic fixtures.
- [ ] Logs có retention/ACL, không token/PII/raw image/GPS.
- [ ] Điều kiện fault chưa xác minh là INCONCLUSIVE, không tự đánh PASS.

## 31. Câu hỏi tự kiểm tra và đáp án gợi ý

### 31.1. Câu hỏi

**Câu 1.** Tại sao năm thành phần UI cùng gọi một GET có thể tạo vấn đề hiệu năng dù từng response đúng?

**Câu 2.** In-flight coalescing và cache response sau khi request hoàn thành khác nhau ở điểm nào?

**Câu 3.** Vì sao canonical key cho GET authenticated cần nhiều hơn method + URL?

**Câu 4.** Nếu một subscriber hủy Task trong khi subscriber khác đang chờ shared GET, policy nào hợp lý?

**Câu 5.** Vì sao in-flight map cần xóa entries sau cả success và failure?

**Câu 6.** User gõ t0, t100ms, t180ms, debounce trailing 300ms. Khi nào query cuối được emit?

**Câu 7.** Vì sao throttle autosave có thể nguy hiểm cho dữ liệu chưa sync?

**Câu 8.** Có được dùng generic GET coalescing cho POST tạo report không? Vì sao?

**Câu 9.** Client timeout sau server commit POST nên làm gì?

**Câu 10.** Vì sao nhiều tầng retry độc lập có thể nhân request count?

**Câu 11.** `Cache-Control: no-cache` có cấm lưu dữ liệu không?

**Câu 12.** `Cache-Control: no-store` và `private` khác nhau thế nào?

**Câu 13.** `Vary: Accept-Language` ảnh hưởng cache matching thế nào?

**Câu 14.** `ETag` và `If-None-Match` giúp tiết kiệm gì?

**Câu 15.** HTTP `304 Not Modified` có chứa full JSON body để parse không? Có giảm request count không?

**Câu 16.** `ETag: W/"v7"` có thích hợp làm strong `If-Match` precondition cho PATCH chống lost update không?

**Câu 17.** Vì sao không nên reset TTL mỗi lần user xem một cached response?

**Câu 18.** Fresh hit rate khác body reuse rate khi có nhiều HTTP 304 như thế nào?

**Câu 19.** Cache có thể dùng stale snapshot offline khi nào? Khi nào không nên?

**Câu 20.** Vì sao logout phải chặn cả callback **cache insertion** đến muộn, không chỉ màn UI?

**Câu 21.** `Content-Encoding: gzip` khác `Content-Type: application/json` thế nào?

**Câu 22.** Vì sao tự set `Accept-Encoding: br` có thể khiến HTTP client lỗi?

**Câu 23.** JSON 240 KiB → gzip 58 KiB: giảm bao nhiêu KiB và phần trăm?

**Câu 24.** Nêu rủi ro bảo mật của nén response trộn secret với input do attacker kiểm soát.

**Câu 25.** Vì sao request compression cần server support và output-size limit?

**Câu 26.** Protobuf/CBOR và base64 có phải là compression theo nghĩa gzip không?

**Câu 27.** JPEG 8 MiB có chắc chiếm chỉ 8 MiB RAM khi mở ảnh 4000×3000 không?

**Câu 28.** Downsample bitmap ảnh có tự động giảm upload bytes không?

**Câu 29.** NSCache và URLCache khác bản nháp lưu trong Core Data/Room thế nào?

**Câu 30.** Tại sao URLCache/OkHttp Cache không được tự mặc định bảo đảm hai in-flight misses cùng URL chỉ gửi một network request?

**Câu 31.** Với 12 lần mở × 5 GET raw 240 KiB, rồi coalesce thành 12 GET gzip 58 KiB, tiết kiệm bao nhiêu % body bytes?

**Câu 32.** Một tối ưu giảm request và bytes nhưng khiến account B thấy body riêng tư A. Có đạt không và cách kiểm?

### 31.2. Đáp án và lý do

1. Tạo năm HTTP calls/server work, tăng byte truyền, RTT, radio/CPU, memory allocation; same data có thể dùng một GET chung khi owner/key tương thích.
2. In-flight sharing chỉ coalesce **đang chạy**; cache giữ kết quả/metadata để dùng lại **sau** request, có freshness/eviction.
3. Vì representation phụ thuộc account/tenant/permissions, locale, query, API version, `Vary`; key URL-only có thể leak data A sang B.
4. Theo ví dụ repository-owned shared task, hủy một waiter **không hủy network** mà waiter khác cần. Refcount policy cũng hợp lệ nếu có tests và cancellation semantics rõ.
5. Nếu không cleanup, completed Task giữ memory, lỗi 503 cũ sẽ bị replay mãi, entry stale không bao giờ fetch mới; identity guard tránh dọn task mới.
6. Event cuối ở t180ms → earliest trailing emit **t480ms**, nếu không có event mới.
7. Throttle có thể bỏ edit cuối rồi process chết; autosave phải durable đúng policy và flush/recovery, không chỉ giảm số writes để đẹp metrics.
8. Không theo URL. Hai POST cùng endpoint có thể là hai mutations hợp lệ; cùng logical operation cần stable ID/idempotent backend commit chứ không cache GET response.
9. Giữ `UnknownOutcome`/outbox, query backend operation status hoặc retry **cùng idempotency key** khi contract bảo đảm, không tạo report mới.
10. Nếu ba tầng mỗi tầng tối đa 3 attempts, tổng tệ nhất có thể tới \(3^3=27\); cần end-to-end budget và phối hợp retry.
11. Không. `no-cache` cho phép store nhưng **phải revalidate** thành công trước khi reuse theo semantics.
12. `no-store` cấm caching request/response theo HTTP rules; `private` cho phép private cache nhưng cấm shared cache, không tự encrypt/isolate.
13. Mỗi `Accept-Language` ảnh hưởng representation phải được match theo header; không trả Vietnamese body cho English request từ same URL.
14. Server có thể xác nhận resource chưa đổi bằng `304` và không gửi lại body lớn; vẫn có network round-trip.
15. 304 **không có full body**; cần cached representation hợp lệ. Nó **không** giảm network request count so với một revalidation request.
16. Không theo HTTP strong comparison mặc định; weak ETag phù hợp nhiều read revalidation scenarios, không là strong conditional write validator.
17. Việc liên tục gia hạn theo lần đọc khiến dữ liệu stale không bao giờ hết hạn. Freshness phải dựa trên metadata fetch/validate/HTTP age và policy đúng.
18. Fresh hit là zero-network; body reuse có thể bao gồm fresh hit **và 304**. Ví dụ 44/80=55% fresh, (44+16)/80=75% body reuse.
19. Khi dữ liệu read-only không critical và product cho phép, có nhãn tuổi/revision. Không dùng stale permissions, payments hoặc data đã bị revoke/đổi owner.
20. A callback có thể về sau khi A cache đã xóa rồi **ghi lại body A vào shared B cache**; guard phải ở entry write và UI, kiểm owner/session epoch.
21. `Content-Type` nói JSON representation; `Content-Encoding` cho biết body đã gzip trên wire, phải giải mã trước khi parse JSON.
22. HTTP client có thể không có Brotli decoder hoặc đã tắt transparent compression khi header được set thủ công; cần support negotiation/versions.
23. Tiết kiệm \(240-58=182\) KiB = **186.368 bytes**, khoảng **75,8333%** body bytes.
24. Độ dài ciphertext có thể phụ thuộc mức trùng lặp giữa attacker input và secret trong compressed response, tạo side-channel; cân nhắc không trộn/không nén dữ liệu nhạy cảm theo threat model.
25. Server phải hiểu `Content-Encoding`, giới hạn bytes sau giải nén/CPU/thời gian để tránh decompression bomb; client không được gửi gzip request tùy tiện.
26. Không. Protobuf/CBOR là serialization formats; base64 là encoding nhị phân sang ký tự có **kích thước tăng ~33%** trước framing, không tự nén.
27. Không. Pixel RGBA 4000×3000×4 là **48.000.000 bytes ≈45,78 MiB** chưa tính overhead/copies.
28. Không. Preview downsample chỉ giảm decoded pixels cho UI; upload vẫn 8 MiB nếu gửi original file. Muốn giảm upload cần tạo derivative encoded riêng theo policy.
29. NSCache/URLCache/cache directory có thể evict; Room/Core Data/file durable giữ bản nháp và outbox không thể tự xóa khi OS dọn cache.
30. HTTP caches chủ yếu reuse cached response đã có hoặc revalidate; **hai concurrent cold misses** có thể đều tới server nếu thiếu explicit in-flight coordinator.
31. Before \(60\times240=14.400\) KiB; after \(12\times58=696\) KiB; saved 13.704 KiB → **95,1667%** trong kịch bản không có fresh cache giữa 12 lần mở.
32. **FAIL.** Bảo mật/data correctness là gate trước performance. Test delayed response A, logout/login B, cache insertion guard, UI isolation và backend ACL; không được dùng body A cho B.

## 32. Nguồn tham khảo và giới hạn của nội dung minh họa

### 32.1. HTTP caching, validators và content compression

- [IETF RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111): `Cache-Control`, age/freshness, `Vary`, cache validation, authenticated requests và shared/private cache behavior.
- [IETF RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): representation, `Content-Encoding`, `Accept-Encoding`, `ETag`, `If-None-Match`, `If-Match`, `304` và HTTP method/idempotency semantics.
- [IETF RFC 5861 — HTTP Cache-Control Extensions](https://www.rfc-editor.org/rfc/rfc5861): `stale-while-revalidate`, `stale-if-error` semantics; chỉ dùng khi cache/framework/backend support phù hợp.
- [IETF RFC 8246 — HTTP Immutable Responses](https://www.rfc-editor.org/rfc/rfc8246): `immutable` cache-control extension.
- [IETF RFC 6585 — Additional HTTP Status Codes](https://www.rfc-editor.org/rfc/rfc6585): `429` khi retry/batching gặp rate limiting.
- [IETF RFC 8949 — CBOR](https://www.rfc-editor.org/rfc/rfc8949): một binary serialization format, không tự là gzip compression.
- [Protocol Buffers — Overview](https://protobuf.dev/overview/): schema/serialization và compatibility considerations.

### 32.2. Android, Kotlin và mạng

- [OkHttp — Caching](https://square.github.io/okhttp/features/caching/): transparent HTTP cache, response headers, `Cache` storage và conditional revalidation.
- [OkHttp — Interceptors](https://square.github.io/okhttp/features/interceptors/): request/response processing; tránh interceptor tự ép caching/headers sai.
- [OkHttp — EventListener](https://square.github.io/okhttp/features/events/): đo phases/lifecycle network calls.
- [OkHttp — MockWebServer testing](https://square.github.io/okhttp/features/testing/): HTTP response scripts và request assertions.
- [Android Developers — Offline-first data layer](https://developer.android.com/topic/architecture/data-layer/offline-first): local source of truth, caching, queuing và synchronization.
- [Android Developers — Room](https://developer.android.com/training/data-storage/room): structured local persistence với entities/DAO/transactions.
- [Android Developers — App-specific storage](https://developer.android.com/training/data-storage/app-specific): files, cache directory, OS cleanup/durability distinctions.
- [Android Developers — ImageDecoder](https://developer.android.com/reference/android/graphics/ImageDecoder): decode/target-size cho hình ảnh ở API phù hợp.
- [Android Developers — BitmapFactory.Options](https://developer.android.com/reference/android/graphics/BitmapFactory.Options): `inSampleSize` và decoded bitmap options.
- [Android Developers — Manage app memory](https://developer.android.com/topic/performance/memory/manage-app-memory): cache eviction, memory pressure và process lifecycle.
- [Android Developers — Compose side effects](https://developer.android.com/develop/ui/compose/side-effects): lifecycle của side effects và ngăn request bị lặp do recomposition.
- [Android Developers — WorkManager](https://developer.android.com/topic/libraries/architecture/workmanager): persistent background work, retries/constraints.
- [Kotlin coroutines — Flow](https://kotlinlang.org/docs/flow.html): operators `debounce`, `distinctUntilChanged` và cancellation semantics.
- [Kotlin coroutines — Test](https://kotlinlang.org/api/kotlinx.coroutines/kotlinx-coroutines-test/): `runTest`, virtual time/test scheduler để tái lập concurrency.

### 32.3. Apple, iOS và Swift

- [Apple Developer — URLSession](https://developer.apple.com/documentation/foundation/urlsession): network requests, responses, background transfer lifecycle.
- [Apple Developer — URLSessionConfiguration](https://developer.apple.com/documentation/foundation/urlsessionconfiguration): default/ephemeral/background configuration và cache policy.
- [Apple Developer — URLCache](https://developer.apple.com/documentation/foundation/urlcache): HTTP cache memory/disk, policy và cached response storage.
- [Apple Developer — URLRequest.CachePolicy](https://developer.apple.com/documentation/foundation/urlrequest/cachepolicy): request cache policy variants, khi nào dùng protocol cache.
- [Apple Developer — NSCache](https://developer.apple.com/documentation/foundation/nscache): memory cache, cost/count limits và eviction semantics.
- [Apple Developer — CGImageSourceCreateThumbnailAtIndex](https://developer.apple.com/documentation/imageio/cgimagesourcecreatethumbnailatindex): ImageIO thumbnail decoding, options cho orientation/max pixel size.
- [Apple Developer — URLSessionTaskMetrics](https://developer.apple.com/documentation/foundation/urlsessiontaskmetrics): HTTP network transfer measurements theo session/transactions.
- [Apple Developer — Instruments](https://developer.apple.com/documentation/xcode/instruments): CPU, allocations, leaks, energy và network profiling.
- [Apple Developer — MetricKit](https://developer.apple.com/documentation/metrickit): ứng dụng thu diagnostic/performance metrics phù hợp.
- [Apple Developer — BackgroundTasks](https://developer.apple.com/documentation/backgroundtasks): task scheduling constraints/expiration.
- [Swift.org — Concurrency](https://docs.swift.org/swift-book/documentation/the-swift-programming-language/concurrency/): `Task`, actor reentrancy, structured concurrency và cancellation.
- [Apple Developer — SwiftUI State](https://developer.apple.com/documentation/swiftui/state): UI state ownership/lifecycle, khác durable cache.

### 32.4. Security và privacy

- [OWASP MASVS](https://mas.owasp.org/MASVS/): mobile storage/network/privacy/authentication controls.
- [OWASP MASTG](https://mas.owasp.org/MASTG/): cách kiểm thử mobile storage/cache/network security và rò thông tin.
- [OWASP API Security Top 10](https://owasp.org/API-Security/): authorization/tenant scope, resource limits và rate limiting.
- [Android Developers — Data safety](https://developer.android.com/privacy-and-security): privacy/security guidance cho app.
- [Apple — App Review Guidelines](https://developer.apple.com/app-store/review/guidelines/): privacy, data handling và behavior khi phát hành.

### 32.5. Giới hạn áp dụng cần nêu khi học/code review

1. **Đây là STEP 4 — viết bài Markdown**, không phải kết quả đã biên dịch/kiểm thử Android+iOS. Chưa chạy Kotlin/Swift/OkHttp/URLSession/SQL/MockWebServer hay profile thiết bị thật, cũng chưa qua vòng STEP 6 Content QA.
2. Các con số **240→58 KiB**, **12×5 requests**, **8 MiB ảnh**, **4000×3000 → 600×450**, **256 KiB/s**, **120ms RTT**, TTL **60s**, các IDs `JOB-101`/`OP-301`/`A/B` là **fixtures**; không là mặc định của platform hoặc benchmark đã đo.
3. `RFC 9111` và `RFC 9110` là nguồn semantics, nhưng **client library/version** có thể che 304 phía application, tự decompress gzip, có cache storage behavior khác nhau. Luôn test exact dependency versions/target SDK/toolchain của dự án.
4. `InFlightGet` Kotlin và `JobRequestPool` Swift là **skeleton**: chưa có production security/owner checks đầy đủ, resource caps, scope lifecycle, logout cleanup, cancellation refcount và robust error recovery. Với Swift concurrency strict checking, cần biên dịch và điều chỉnh Sendable/actor isolation của các dependencies.
5. HTTP cache **không** bảo đảm private account isolation chỉ bằng URL, `private`, `Authorization` hoặc hash key. Phải có partition/ACL/invalidation, review server cache headers và test owner switch.
6. `Cache-Control: no-store` cho HTTP không cấp quyền tự lưu private body vào custom DB; use-case persistence, privacy và dữ liệu chưa sync phải do domain/legal/security policy xác định.
7. HTTP response compression chưa chắc giảm energy/latency tổng; body size giảm có thể đi kèm CPU/thermal/memory cost. Nén ảnh/video đã được codec mã hóa thường cần kiểm riêng chứ không bê ratio JSON sang.
8. Media codecs/WebP/AVIF/HEIC và HTTP `br`/`zstd` support phụ thuộc OS, thư viện, backend và deployment targets. Không quảng bá encoding mà client không decode được; phải có fallback.
9. Hợp đồng idempotent POST và per-item batch ACK phải được backend enforce atomically. **Client-side single-flight không thay thế backend uniqueness**, và timeout không chứng minh mutation chưa commit.
10. Performance report phải giải thích **scope và mẫu số**: zero-network cache hit, 304 body reuse, cold/warm cache, compressed wire bytes, decoded bytes, p95 latency, peak memory. Không chọn kết quả có lợi nhất mà bỏ data correctness failures.
11. Cache eviction có thể là OS action, không chỉ app; durable draft/outbox cần storage riêng và recovery. Test process death, disk pressure, account logout, auth revoke và reconnect trước release.
12. Những thông tin không thể xác minh (cache headers thật, network profile, image format hỗ trợ, server transaction state) phải được ghi **chưa kiểm chứng/INCONCLUSIVE** trong test plan, không tự báo PASS.

## 33. Tổng kết: tiết kiệm request, byte và bộ nhớ nhưng giữ đúng dữ liệu

### 33.1. Sáu nguyên tắc mang sang dự án

1. **Giảm request đúng chỗ:** khi nhiều callers đồng thời cần cùng GET, tạo một in-flight task theo canonical key; dùng debounce cho search và giữ mutation ID riêng cho POST.
2. **Cache có ranh giới:** HTTP cache theo `Cache-Control`/`Vary`/ETag/304, memory/disk có quota/eviction, durable local drafts không tự bị xóa khi cache pressure.
3. **Nén đúng representation:** gzip/br có thể giảm JSON body nhưng cần negotiation/CPU/security; JPEG/HEIC/video đã nén, nên đo media codecs/resize thay vì gzip mù.
4. **Ảnh phải giải mã đúng mục đích:** thumbnail nhỏ tránh bitmap hàng chục MiB; upload derivative phải theo policy để không làm mất evidence gốc.
5. **Owner, revision và quyền quan trọng hơn hit ratio:** stale data/403/logout/late response phải được chặn ở cache write, UI và backend; không lẫn A/B hay ghi đè local edits.
6. **Tối ưu phải đo và kiểm thử:** request count, encoded bytes, fresh/304 distinction, p95 latency, CPU/energy, RAM, server record count và dữ liệu đúng đều là acceptance criteria.

### 33.2. Tóm tắt luồng ra quyết định

~~~mermaid
flowchart TD
  INTENT[User intent and owner scope] --> KIND{Read or mutation?}
  KIND -->|Mutation| OUTBOX[Durable operation + stable key]
  OUTBOX --> BACKEND[Server idempotent commit/reconcile]
  KIND -->|Read GET| KEY[Canonical representation and account key]
  KEY --> FRESH{Cached data fresh and permitted?}
  FRESH -->|Yes| HIT[Serve local fresh data]
  FRESH -->|No| SHARE[Single-flight request or conditional revalidate]
  SHARE --> ENCODE[Supported compression + size/CPU budgets]
  ENCODE --> VERIFY[Verify auth, owner, schema and revision]
  VERIFY --> STORE[Store only if cache/persistence policy allows]
  STORE --> UI[Render correct state or labeled stale snapshot]
  HIT --> UI
  BACKEND --> UI
  UI --> METRICS[Measure bytes, calls, p95, memory, security correctness]
~~~

### 33.3. Một phép kiểm cuối mỗi lần tối ưu

~~~text
Did we:
  [ ] reduce actual HTTP calls, not just UI function calls?
  [ ] reduce encoded bytes where compression is supported?
  [ ] measure CPU/decode/memory/energy tradeoffs?
  [ ] honor HTTP freshness, 304, Vary and no-store?
  [ ] prevent stale or cross-account cache insertion?
  [ ] preserve durable drafts/outbox across eviction and restart?
  [ ] prevent duplicate POST mutations despite timeout/retry?
  [ ] test correctness without timing assumptions or real PII?
~~~

**Kết luận:** giảm request trùng, nén dữ liệu và lựa chọn cache phù hợp không phải ba thủ thuật độc lập. Chúng là **một chiến lược quản lý dữ liệu theo chủ sở hữu, phiên bản, độ mới, tài nguyên và vòng đời mạng**. Trên Android, Kotlin coroutines/OkHttp/Room/image loaders và WorkManager cần phối hợp; trên iOS, Swift actors/URLSession/URLCache/NSCache/ImageIO và background tasks cũng phải có cache policy và operation identity rõ ràng. Khi đo cả số GET thật, byte đã nén, thời gian phản hồi, RAM, pin và bất biến bảo mật, nhóm phát triển mới có thể cải thiện trải nghiệm **mà không tạo thao tác ghi trùng, không làm mất bản nháp và không cho dữ liệu của tài khoản này xuất hiện ở tài khoản khác**.
