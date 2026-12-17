# Đồng bộ dữ liệu đọc với cache và chính sách làm mới

## 1. Tại sao ứng dụng offline-first phải thiết kế đường đọc dữ liệu?

Người dùng không luôn có mạng ổn định. Trên Android/iOS, kết nối có thể chập chờn khi di chuyển, máy chuyển Wi-Fi sang 4G/5G, app vào nền hoặc thiết bị cần tiết kiệm pin. Một màn hình chỉ gọi API rồi hiển thị JSON có thể trở nên trống mỗi khi mất mạng. Ngược lại, nếu chỉ đọc cache vô thời hạn, ứng dụng sẽ hiển thị đơn đã bị hủy, quyền truy cập đã thay đổi hoặc thông tin quá cũ.

Bài **“Đồng bộ dữ liệu đọc với cache và chính sách làm mới”** thuộc chương **Thiết kế ngoại tuyến**, module **MOBILE_APPLICATION_DEVELOPMENT**. Mục tiêu là thiết kế, kiểm thử và phát hành ứng dụng di động Android/iOS bằng SDK gốc, có vòng đời, quyền truy cập, lưu trữ offline, tác vụ nền và cân nhắc giải pháp đa nền tảng. Trong phạm vi này, **đồng bộ dữ liệu đọc** là lấy và duy trì bản sao hợp lệ từ server để màn hình đọc được khi offline; nó **khác** với outbox gửi thao tác ghi lên server.

### 1.1. Tình huống xuyên suốt

Ứng dụng giao nhận giả định **Delivery** có nhân viên **A** được phép xem đơn **73** và **74** trong tổ chức `org-1`; nhân viên **B** có quyền đối với đơn **91** nhưng không có quyền đọc đơn 73. Trên thiết bị A:

- **T0:** App có bản sao local đơn 73, tiêu đề “Chờ giao”, được xác minh khi online ở `10:00:00Z`.
- **T1:** Mất mạng ở `10:02:00Z`; A vẫn cần mở đơn 73 để đối chiếu địa chỉ, nhưng UI phải cho biết dữ liệu có thể đã cũ.
- **T2:** Mạng quay lại ở `10:04:00Z`, backend đã cập nhật đơn 73 thành “Đã giao” với revision mới.
- **T3:** Một request tải lại cũ hoàn tất sau request mới; không được ghi đè revision mới bằng bản cũ.
- **Nhánh độc lập:** Backend thu hồi quyền xem đơn 74 hoặc xóa bản ghi; client phải ngừng hiển thị theo chính sách khi nhận được thông tin xác thực, không coi “không có trong một trang” là bằng chứng xóa.
- **Nhánh độc lập:** A chuyển sang B; cache của A không thể xuất hiện ở màn của B.

Các mốc trên là **dữ kiện học tập giả định**. Không có yêu cầu tự đồng bộ dữ liệu của A dưới credential B hoặc hứa hệ điều hành sẽ chạy refresh đúng vào T2.

### 1.2. Kết quả học tập

Sau bài, người học có thể:

1. Phân biệt **cache đọc**, **nguồn sự thật local**, **thẩm quyền server**, **bản nháp ghi offline** và **quyền truy cập**.
2. Chọn giữa cache-first, network-first, stale-while-revalidate, network-only và offline-only theo màn hình.
3. Định nghĩa freshness bằng TTL, validator/revision, kết quả refresh và chính sách invalidation.
4. Dùng `ETag`/`If-None-Match`/`304`, cursor, delta sync và transaction để cập nhật cache không mất dữ liệu.
5. Biểu diễn dữ liệu cũ, trạng thái đang làm mới, lỗi mạng, empty và unauthorized trong UI.
6. Triển khai mẫu Kotlin/Room/Flow và Swift repository, phối hợp WorkManager/BGTaskScheduler ở phạm vi chúng thực sự hỗ trợ.
7. Kiểm thử race, quyền A/B, phân trang, dữ liệu bị xóa, process death, thay đổi thời gian và network failure.

## 2. Bốn khái niệm: bản sao, nguồn hiển thị, nguồn thẩm quyền và dữ liệu đang ghi

| Khái niệm | Vai trò | Ví dụ Delivery |
| --- | --- | --- |
| **Remote authoritative source** | Server quyết định dữ liệu đã được commit và quyền truy cập | Đơn 73 đã “Đã giao”, A có quyền đọc hay không |
| **Local cache/read model** | Bản sao được lưu để UI đọc ngay cả khi offline | Bảng Room/SQLite các đơn A đã tải |
| **Local source of truth (SSOT) cho UI** | Một nơi nhất quán UI quan sát (thường database) | `Flow<List<OrderEntity>>` từ Room |
| **Pending local write/outbox** | Thay đổi do user tạo, chưa được server xác nhận | Biên bản giao hàng đang Pending upload |
| **In-memory cache** | Tăng tốc truy xuất trong RAM | Ảnh/đơn vừa hiển thị, sẽ mất khi process chết |
| **HTTP cache** | Cơ chế cache response theo HTTP semantics | Response có Cache-Control/ETag nếu client/server hỗ trợ |

**Local SSOT cho UI không đồng nghĩa local là thẩm quyền nghiệp vụ tuyệt đối.** Room quyết định màn hình hiện thấy gì; server vẫn quyết định trạng thái chính thức và authorization. Nếu đơn 73 có status server `DELIVERED`, cache có thể còn `PENDING` khi offline: UI phải công bố mức độ mới/cũ thay vì coi đó là thông tin real-time.

### 2.1. Một luồng đọc có thể quan sát

~~~mermaid
flowchart LR
    VIEW["Compose / SwiftUI"] --> VM["ViewModel / Observable model"]
    VM --> REPO["Repository"]
    REPO --> DB[("Room / SQLite / Core Data")]
    DB -->|Observe changes| REPO
    REPO --> API["HTTP API"]
    API --> SERVER["Backend + authorization"]
    API -->|Validate response| TX["DB transaction + metadata"]
    TX --> DB
    VM --> POLICY["Freshness + refresh policy"]
    POLICY --> REPO
~~~

Thành phần UI **quan sát DB** và phát yêu cầu làm mới theo chính sách. Response network đi vào một đường kiểm tra/commit rồi DB phát giá trị mới cho người quan sát. Với cách này, UI không cần giữ **hai danh sách đơn riêng biệt** — một từ HTTP và một từ database — rồi tự hòa giải lẫn lộn.

**Ngoại lệ hợp lý:** dữ liệu quá nhạy không được lưu offline, luồng thanh toán/OTP cần xác nhận trực tuyến, hoặc API yêu cầu nhất quán mạnh tại thời điểm thao tác. Khi đó chọn network-only hoặc read-only cache có hạn dùng nghiêm ngặt.

## 3. “Offline-first” không có nghĩa “luôn dùng cache”

Các chiến lược đọc phổ biến:

| Policy | Thứ tự đọc | Khi phù hợp | Rủi ro/điều kiện |
| --- | --- | --- | --- |
| **Cache-first** | Đọc cache; khi đủ mới có thể bỏ network | Danh mục hiếm đổi, preference cho hiển thị | Không tự cập nhật nếu cache stale |
| **Network-first** | Thử remote; lỗi phù hợp thì dùng cache | Dữ liệu cần mới khi có mạng, vẫn hỗ trợ fallback | Màn có thể chờ mạng lâu, cần timeout |
| **Stale-while-revalidate (SWR)** | Hiển thị cache ngay, đồng thời làm mới nền | Feed đơn hàng, danh mục, tin đã xem | Cần nhãn stale, refresh state và race guard |
| **Network-only** | Chỉ dùng kết quả có xác minh server | Xác thực quyền nhạy, giá hoặc số dư phải mới | Offline không có dữ liệu hoặc chức năng |
| **Cache-only/offline-only** | Không gọi network trong lần đọc đó | Màn lịch sử tải về hoặc user chọn offline mode | Phải hiển thị tuổi cache và giới hạn |
| **Refresh-on-demand** | Người dùng kéo để làm mới | Danh sách có thể tự kiểm soát cập nhật | Không thay cơ chế invalidation khi hệ thống cần |

**Không chọn một chính sách cho toàn app theo khẩu hiệu.** Danh sách đơn có thể SWR; xem mã OTP cần network; ảnh của tài liệu đã xác minh có thể cache-first; quyền truy cập tài khoản có thể phải tái xác thực trước khi hiển thị dữ liệu nhạy.

### 3.1. Các điểm trigger refresh

- App cold start sau khi đã mở đúng account/tenant.
- Screen active hoặc user quay lại màn.
- Người dùng pull-to-refresh.
- Cache đã quá TTL, hoặc server/push báo resource đã đổi.
- Kết nối trở lại trong điều kiện policy cho phép.
- Worker/background task do hệ điều hành lập lịch khi app có quyền.
- Sau mutation đã được server xác nhận, cần invalidation/read-after-write phù hợp.

Đừng bắt đầu refresh từ mỗi lần Compose recomposition hoặc SwiftUI `body` được tính lại. Trigger là **event nghiệp vụ/lifecycle** với coalescing, không phải số lần UI render.

## 4. Thiết kế trạng thái đọc: Content không đối lập Refreshing

Một state đơn giản `Loading/Success/Error` thường không đủ, vì **dữ liệu đang hiển thị** và **trạng thái refresh** là hai trục độc lập:

| Trục nội dung | Trục refresh | Hiển thị đúng |
| --- | --- | --- |
| Không cache | Chưa bắt đầu | Empty initial / skeleton có mục đích |
| Không cache | Đang tải | Full-screen loading |
| Không cache | Lỗi mạng | Error + Retry, không báo “không có đơn” |
| Có cache fresh | Idle | Content |
| Có cache stale | Đang tải | Content cũ + nhãn “Đang cập nhật” |
| Có cache stale | Lỗi | Content cũ + cảnh báo/Retry nếu được phép |
| Có cache fresh | Refresh thất bại | Content + thông tin refresh thất bại, không xóa content |
| Cache có danh sách rỗng **đã xác minh** | Idle | Empty hợp lệ |
| Cache rỗng nhưng chưa tải thành công | Idle/offline | “Chưa có dữ liệu offline”, **không** “Không có đơn” |
| Quyền bị thu hồi | Any | Ẩn dữ liệu bị hạn chế theo chính sách; dẫn reauth/Denied |

**Empty, Error và Unavailable là ba điều khác nhau**. Một GET thất bại do DNS không phải bằng chứng server không có đơn; cache rỗng vì chưa sync không phải danh sách đơn chính thức rỗng.

### 4.1. Mô hình trạng thái gợi ý

~~~kotlin
data class CachedPage<T>(
    val items: List<T>,
    val lastValidatedAtMillis: Long?,
    val hasCompleteSnapshot: Boolean,
    val stale: Boolean
)

sealed interface RefreshStatus {
    data object Idle : RefreshStatus
    data object Refreshing : RefreshStatus
    data class WaitingForNetwork(val reason: String) : RefreshStatus
    data class Failed(val retryable: Boolean) : RefreshStatus
    data object NeedsAuthentication : RefreshStatus
}
~~~

Mã là **model minh họa**. `hasCompleteSnapshot` chỉ true nếu server/client đã thực sự biết snapshot đầy đủ trong scope đang xem; không tự bật khi một trang phân trang trả danh sách rỗng. `lastValidatedAtMillis` phải có ngữ nghĩa rõ: mốc **lần xác thực thành công** chứ không phải “lần UI mới được vẽ”.

## 5. Freshness: TTL, time-to-live và tuổi dữ liệu

Một chính sách có thể định nghĩa dữ liệu **fresh** khi đã có xác thực thành công đủ gần:

\[
\mathrm{fresh} = \mathrm{lastValidatedAt}\neq\mathrm{null}
\land (\mathrm{now}-\mathrm{lastValidatedAt}) < \mathrm{TTL}.
\]

Ví dụ minh họa: **TTL danh sách đơn = 180 giây**. Cache được xác thực lần cuối ở **10:00:00Z**:

| Mốc giả định | Tuổi cache | Kết quả theo TTL |
| --- | ---: | --- |
| 10:02:00Z | 120 giây | Fresh nếu không có invalidation |
| 10:02:59Z | 179 giây | Fresh |
| 10:03:00Z | 180 giây | Stale theo quy tắc “tuổi ≥ TTL” |
| 10:04:00Z | 240 giây | Stale, nên thử refresh khi đủ điều kiện |

**TTL là chính sách sản phẩm, không phải đảm bảo dữ liệu đúng trong 180 giây.** Server có thể cập nhật đơn ngay sau lúc cache được validate; cache vẫn “fresh theo policy” nhưng thực tế đã cũ. Muốn giảm độ trễ cập nhật, cần invalidation, push/delta hoặc TTL ngắn hơn theo độ quan trọng dữ liệu.

### 5.1. Wall clock có thể nhảy

`System.currentTimeMillis()`/`Date()` có thể đổi do NTP, người dùng chỉnh giờ hoặc timezone logic nếu ứng dụng dùng sai format. Khi lưu mốc xuyên process restart, cần timestamp UTC hoặc mốc server có semantic rõ; **elapsed/monotonic clock phù hợp cho khoảng chờ trong một phiên chạy**, nhưng không phải timestamp UTC bền vững qua reboot.

- Nếu `now < lastValidatedAt`, đừng kết luận cache “sẽ fresh thêm 7 giờ”: coi là **clock anomaly**, chọn conservative refresh khi được phép.
- Cache có metadata server `Date`/revision có thể giúp đánh giá sai lệch, nhưng response server cũng cần độ tin cậy.
- Offline lâu, clock thay đổi → hiển thị “Lần đồng bộ gần nhất: …” dựa vào một nguồn thời gian rõ và xử lý bất thường.
- TTL không thay quyền truy cập. Dữ liệu có yêu cầu reauthorization có thể bị ẩn bất kể tuổi cache.

### 5.2. TTL theo loại tài nguyên

| Tài nguyên | Chính sách ví dụ, không phải chuẩn | Lý do |
| --- | --- | --- |
| Danh mục tỉnh/thành | TTL dài và revision/ETag | Ít thay đổi |
| Danh sách đơn đang giao | TTL ngắn, refresh khi resume | Tính thời sự quan trọng |
| Ảnh bản đồ tải về | Cache versioned, checksum | File lớn, có offline usage |
| Quyền xem chi tiết khách hàng | Revalidate theo policy, có thể network-only | Quyền có thể bị thu hồi |
| OTP/payment state | Không dùng stale cache làm kết luận | Đòi hỏi server-authoritative |
| Trạng thái upload outbox | Nguồn riêng của write pipeline | Không thay bằng TTL của read cache |

**Không tự đặt giá trị TTL tuyệt đối cho mọi màn**; cần yêu cầu sản phẩm, độ mới chấp nhận được, khả năng mạng, chi phí pin, dung lượng dữ liệu và hậu quả của stale data.

## 6. Chiến lược stale-while-revalidate (SWR) có điều kiện

Một đường đọc SWR gợi ý:

1. Xác minh ngữ cảnh account/tenant và chính sách xem dữ liệu local.
2. Mở luồng quan sát Room/SQLite/Core Data; hiển thị cache hợp lệ ngay.
3. Đọc metadata `lastValidatedAt, revision, ETag, hasCompleteSnapshot`.
4. Nếu cache stale, invalidated hoặc user pull-to-refresh: yêu cầu refresh **một lần có kiểm soát**.
5. Gửi request với token của đúng account và validator nếu server hỗ trợ.
6. Chỉ sau khi HTTP response được kiểm tra, commit dữ liệu và metadata **cùng transaction** khi có thể.
7. DB phát thay đổi; màn hình quan sát và cập nhật.
8. Nếu lỗi tạm thời, giữ cache hợp lệ theo policy và hiện thông báo stale; lỗi authorization phải đi theo nhánh riêng.

~~~mermaid
sequenceDiagram
    participant UI
    participant Repo as ReadRepository
    participant DB as Local DB
    participant API as HTTP Server
    UI->>Repo: observeOrders(scope A)
    Repo->>DB: Observe orders where account=A
    DB-->>UI: cached order 73 (Pending), stale metadata
    UI->>Repo: refreshIfNeeded(scope A)
    Repo->>API: GET orders, If-None-Match, bearer A
    Note over UI: Hiện cache + "Đang cập nhật"
    API-->>Repo: 200 snapshot with new revision
    Repo->>DB: Transaction upsert + metadata
    DB-->>UI: order 73 (Delivered) + validated time
~~~

### 6.1. Một nhầm lẫn về “ngay lập tức”

Đọc cache ngay không có nghĩa UI không cần state loading: query DB đầu tiên có thể cần I/O hoặc migration. Có thể dùng “Đang mở dữ liệu đã lưu…” cho cold start; sau khi DB phát kết quả, mới biết có cache hay không. Đồng thời, network refresh nên có timeout/backoff, không đợi vô hạn khiến người dùng không thể thao tác.

### 6.2. Network-first với fallback hợp lý

Nếu policy đòi dữ liệu mới khi online, app có thể đợi network một khoảng hữu hạn rồi fallback cache khi lỗi tạm. Nhưng **không** fallback cho 401/403/permission revocation thành “B vẫn được thấy nội dung A” hoặc dữ liệu đã hết điều kiện xem. Mỗi lỗi cần phân loại, không dùng `catch(Exception) { return cache }` cho mọi tình huống.

## 7. HTTP cache khác database cache, ETag khác “đã cập nhật DB”

HTTP cung cấp validators như **`ETag`** và conditional request **`If-None-Match`**. Khi server thấy representation chưa đổi, nó có thể trả **`304 Not Modified`** để client dùng lại representation đã lưu mà không tải lại body.

~~~http
GET /api/orders?tenant=org-1 HTTP/1.1
Host: api.example.invalid
Authorization: Bearer <token-of-account-A>
If-None-Match: "orders-org1-A-rev7"
~~~

Response minh họa:

~~~http
HTTP/1.1 304 Not Modified
ETag: "orders-org1-A-rev7"
Date: Tue, 15 Dec 2026 03:00:00 GMT
Cache-Control: private, max-age=180
~~~

**Điều kiện xử lý 304 trong repository dùng Room:**

- Có **snapshot local tương ứng** với cùng account/tenant, query, filters, pagination, representation/ETag.
- Dữ liệu local còn đủ và không bị clear/corrupt/migration làm mất.
- Response 304 đến từ request đã được authorize đúng scope.
- Chỉ cập nhật **thời điểm xác thực**/metadata hợp lệ, **không tự tạo list rỗng** khi 304 không có body.
- Nếu không có cache tương ứng nhưng nhận 304, đừng hiển thị “không có đơn”: gửi lại request không validator hoặc xử lý recovery phù hợp.

### 7.1. 304 không phải status thành công có body JSON

Trong Retrofit/OkHttp, logic phải phân biệt 200/304, không gọi decoder list JSON cho 304. Nhiều HTTP client có tầng cache tự kết hợp 304 thành response logic; một repository có DB riêng cần nắm semantics của **tầng đang sử dụng**. Không cộng dồn “HTTP cache response” và “Room snapshot” như cùng nguồn sự thật mà không thiết kế.

### 7.2. Cache-Control và dữ liệu riêng tư

Server có thể phát `Cache-Control: private`, `no-store`, `no-cache`, `max-age` theo ý nghĩa HTTP. **`no-cache` không đồng nghĩa tuyệt đối không lưu**: nó yêu cầu revalidation trước khi tái sử dụng trong HTTP cache; `no-store` mới hướng tới không lưu trong cache. Quy tắc local DB/offline có thể chịu policy ứng dụng và pháp lý riêng, nhưng **không được bỏ qua yêu cầu server/contract về dữ liệu nhạy**.

Nếu API response cá nhân hóa theo bearer token, cache key phải scope theo **principal/tenant/query**; không tái sử dụng ETag hay response A cho B chỉ vì URL cùng chuỗi. Không log raw Authorization header hoặc token trong cache key.

## 8. Last-Modified, version và đồng hồ server

`Last-Modified`/`If-Modified-Since` là validator khác, thường kém chính xác hơn `ETag` khi nhiều cập nhật xảy ra nhanh hoặc server không có timestamp đáng tin. Một **strong ETag** phản ánh representation ở tầng HTTP, **không tự là business revision** mà mọi endpoint chia sẻ.

| Metadata | Dùng để làm gì | Không nên suy ra |
| --- | --- | --- |
| `ETag` | Conditional request cho một representation | Version đơn hàng toàn hệ thống |
| `Last-Modified` | Revalidate theo thời gian server báo | Đồng hồ server/client tuyệt đối đồng bộ |
| `serverRevision` | Thứ tự/delta sync theo API contract | Luôn có nếu backend không thiết kế |
| `lastValidatedAt` | Client vừa xác thực snapshot khi nào | Server chắc chắn không đổi sau đó |
| `lastRefreshAttemptAt` | Khi nào app thử refresh | Không phải mốc fresh nếu thất bại |
| `contentHash` | Kiểm tra byte content trong hợp đồng nhất định | Có thể thay thế server authorization |

**Đừng cập nhật `lastValidatedAt` sau timeout hoặc response 500**. Chỉ sau 200 được validate/commit hoặc 304 khớp cache (hay response hợp lệ khác theo contract) mới ghi mốc thành công. Nếu chỉ ghi “lastAttemptAt=now” rồi dùng nó làm TTL, một cache lỗi có thể trông “fresh mãi”.

## 9. Cache key phải chứa toàn bộ ngữ cảnh tạo ra nội dung

Hai request có cùng đường dẫn `GET /orders` không nhất thiết cùng kết quả. Kết quả có thể phụ thuộc:

- Account/principal hoặc tenant/workspace.
- Quyền và vai trò hiện tại.
- Bộ lọc `status=pending`, tìm kiếm, sort, locale, page size.
- Backend environment (dev/staging/prod).
- Representation version hoặc API contract.
- Content encoding hoặc tham số variant có ảnh hưởng nội dung.

Một metadata record nên được key theo **scope + query fingerprint** (ví dụ canonical query key), không chỉ `"orders"` toàn cục. Ngay cả khi account A/B có ETag cùng dạng, không chia sẻ `If-None-Match` nếu server không cam kết representation tương đương.

### 9.1. Cache poisoning do nhầm key

Giả sử cache `orders:pending` được A tải trong tenant 1. B đăng nhập và UI đọc cùng key:

- Nếu Room query không có account, B có thể nhìn thấy đơn 73 dù API backend sẽ từ chối.
- Nếu ETag của A được gửi với token B, server có thể trả 304 theo representation không khớp local scope nếu contract sai; client phải chống thêm.
- Nếu ảnh có URL `/avatars/current` nhưng response khác theo token, image loader cache key theo URL đơn thuần có thể rò ảnh của A sang B.

Giải pháp: storage/cache/HTTP validation và UI **cùng sử dụng scope bất biến**, không lấy account active toàn cục tại thời điểm callback bất định. Server **vẫn enforce authorization** cho từng request/resource.

## 10. Android Room: lưu dữ liệu và metadata của snapshot

Một schema tối thiểu để biểu diễn đơn và metadata sync theo account/collection có thể trông như sau:

~~~kotlin
import androidx.room.Entity

@Entity(
    tableName = "cached_orders",
    primaryKeys = ["accountKey", "orderId"]
)
data class CachedOrderEntity(
    val accountKey: String,
    val orderId: String,
    val title: String,
    val status: String,
    val serverRevision: Long,
    val isDeleted: Boolean = false
)

@Entity(
    tableName = "read_sync_metadata",
    primaryKeys = ["accountKey", "queryKey"]
)
data class ReadSyncMetadataEntity(
    val accountKey: String,
    val queryKey: String,
    val etag: String?,
    val lastValidatedAtEpochMs: Long?,
    val hasCompleteSnapshot: Boolean,
    val generation: Long
)
~~~

**Vì sao hai bảng?**

- `cached_orders` có dữ liệu của từng entity; primary key ghép để tránh trùng orderId giữa account.
- `read_sync_metadata` ghi mốc freshness của **một query/snapshot cụ thể**. Đây là metadata cache, không phải timestamp của một order bất kỳ.
- `generation` giúp loại bỏ refresh response đến muộn theo policy repo; không nhất thiết là `serverRevision`.
- `isDeleted` minh họa tombstone; cần quyết định khi nào giữ/xóa tombstone theo contract delta.
- Với một danh sách được filter/phân trang, **nhiều query có thể cùng tham chiếu entity**: không xóa row toàn cục chỉ vì nó không còn trong một query response. Có thể cần bảng **membership/query index** riêng để biểu diễn thành viên snapshot. Ví dụ trên chưa đủ để vận hành mọi query filter và paging.

### 10.1. DAO có scope rõ ràng

~~~kotlin
import androidx.room.Dao
import androidx.room.Query
import kotlinx.coroutines.flow.Flow

@Dao
interface CachedOrderDao {
    @Query(
        "SELECT * FROM cached_orders " +
        "WHERE accountKey = :accountKey AND isDeleted = 0 " +
        "ORDER BY orderId"
    )
    fun observeOrders(
        accountKey: String
    ): Flow<List<CachedOrderEntity>>

    @Query(
        "SELECT * FROM read_sync_metadata " +
        "WHERE accountKey = :accountKey AND queryKey = :queryKey LIMIT 1"
    )
    suspend fun syncMeta(
        accountKey: String,
        queryKey: String
    ): ReadSyncMetadataEntity?
}
~~~

Mẫu DAO này quan sát toàn bộ đơn của account, **không biểu diễn filter/pagination**. Nếu API tải `GET /orders?status=pending`, không tự dùng DAO này để kết luận kết quả chính xác của filter đó; cần query filter và metadata tương ứng. Luôn include account/tenant trong mọi JOIN và file mapping.

### 10.2. Transaction cập nhật dữ liệu + validator

Với một **full unfiltered snapshot** cho account A, transaction có thể upsert rows và metadata cùng lúc. Với delta, phải apply changes/tombstones và cursor theo một transaction. **Không** cập nhật ETag/nextCursor trước khi nội dung được ghi thành công:

~~~text
BEGIN TRANSACTION
  1. Check same account + request generation expected
  2. Validate response and allowed revision order
  3. Apply upserts/deletions/membership changes
  4. Update ETag/cursor/lastValidatedAt/hasCompleteSnapshot
COMMIT

Nếu lỗi giữa bước 3 và 4 -> ROLLBACK toàn bộ.
~~~

Nếu DB và file lớn nằm ở các kho khác nhau, không có atomic DB+filesystem transaction sẵn. Dùng staged file, checksum, manifest/reference và cleanup/idempotent recovery; bài học read sync không được coi File.rename là thay cho DB transaction.

## 11. HTTP API 200/304 và Kotlin client: phân nhánh rõ

Ví dụ interface Retrofit minh họa:

~~~kotlin
import retrofit2.Response
import retrofit2.http.GET
import retrofit2.http.Header
import retrofit2.http.Query

data class OrderDto(
    val id: String,
    val title: String,
    val status: String,
    val revision: Long
)

data class OrdersSnapshotDto(
    val revision: Long,
    val items: List<OrderDto>
)

interface OrdersService {
    @GET("orders")
    suspend fun loadOrders(
        @Header("If-None-Match") etag: String?,
        @Query("tenant") tenant: String
    ): Response<OrdersSnapshotDto>
}
~~~

**Đây là interface học tập, chưa đủ production**: header Authorization cần đi qua token provider bound đúng account, HTTPS, cancellation, timeout, error parsing và server permission. Đặc biệt, trường `tenant` do client truyền **không** tự chứng minh user có quyền trong tenant; backend phải đối chiếu principal.

### 11.1. Xử lý response theo ngữ nghĩa

~~~kotlin
sealed interface ReadResponse {
    data class Updated(
        val etag: String?,
        val payload: OrdersSnapshotDto
    ) : ReadResponse

    data class Unchanged(
        val etag: String?
    ) : ReadResponse

    data class Rejected(
        val code: Int
    ) : ReadResponse
}

fun interpretResponse(
    response: Response<OrdersSnapshotDto>
): ReadResponse {
    return when (response.code()) {
        200 -> {
            val body = response.body()
                ?: return ReadResponse.Rejected(200)
            ReadResponse.Updated(
                etag = response.headers()["ETag"],
                payload = body
            )
        }
        304 -> ReadResponse.Unchanged(
            etag = response.headers()["ETag"]
        )
        else -> ReadResponse.Rejected(response.code())
    }
}
~~~

Ví dụ phân biệt 200 và 304, **không tự coi mọi 2xx là snapshot hợp lệ**. Nếu endpoint dùng `206`, `204` hoặc paginated schema khác, cần contract riêng. Một 304 **chỉ được xử lý là Unchanged khi có snapshot local tương ứng**; hàm trên cố ý chưa có DB và không thể tự xác minh điều kiện đó. Network exceptions cũng xảy ra **trước** khi tạo Response; repository cần phân loại chúng riêng.

### 11.2. Tránh tự tạo “một HTTP cache thứ hai”

Nếu OkHttp có cache disk và API response dùng ETag, cần hiểu response được tự xử lý tại tầng HTTP thế nào. Khi đồng thời dùng Room làm SSOT và metadata ETag riêng, **một validator chỉ có ý nghĩa với representation đúng**. Có thể chọn không dùng HTTP disk cache cho API danh sách vì Room đã đáp ứng offline; nếu dùng cả hai, phải có chiến lược rõ cho invalidation/logout/304/privacy.

## 12. Chính sách khi response đến sai thứ tự hoặc trùng nhau

Hai refresh có thể chồng:

- R1 bắt đầu trước, server trả revision `7` nhưng mạng chậm.
- R2 bắt đầu sau, server trả revision `8`, DB đã commit.
- R1 về cuối. Nếu app ghi đè vô điều kiện, màn đang hiển thị bản cũ revision 7 và metadata trở thành sai.

Cần **tránh commit dữ liệu cũ**, không chỉ tránh render:

1. Có thể **single-flight** refresh theo account/query, để hai caller chờ cùng một request.
2. Nếu vẫn cho nhiều request cạnh tranh, mỗi request có `generation`/sequence và kiểm tra tại DB transaction.
3. Dữ liệu server có `revision` monotonic theo contract, so revision để chỉ áp dụng mới hơn; **không giả định mọi server hỗ trợ revision monotonic**.
4. Không dựa vào local `System.currentTimeMillis()` của hai HTTP request để chọn bản mới: request về sau không nhất thiết chứa dữ liệu mới hơn.
5. Nếu R1 bị hủy, HTTP có thể vẫn trả callback; DB commit guard vẫn cần.

### 12.1. Mẫu generation guard

~~~kotlin
data class RefreshTicket(
    val accountKey: String,
    val queryKey: String,
    val generation: Long
)

fun shouldCommit(
    ticket: RefreshTicket,
    activeAccountKey: String,
    expectedQueryKey: String,
    latestGeneration: Long
): Boolean =
    ticket.accountKey == activeAccountKey &&
    ticket.queryKey == expectedQueryKey &&
    ticket.generation == latestGeneration
~~~

**Giới hạn:** dùng `activeAccountKey` như điều kiện commit ở repository có thể **không phù hợp** khi ứng dụng cố ý cho phép cache của account không active được refresh nền bằng token của chính account đó. Trong worker background, thay bằng **owner/session binding + generation của đúng query**, không yêu cầu account active. Hàm trên phù hợp cho **UI-scoped refresh**; phải chọn guard tùy lớp.

### 12.2. Single-flight không thay quyền truy cập

Một `Mutex` theo account/query giúp giảm hai refresh đồng thời, nhưng nếu quyền bị revoke hoặc user logout khi request đang chạy, response không được tiếp tục commit nội dung trái policy. Cần kiểm tra session generation/authorization ở điểm commit và xóa/ẩn dữ liệu theo quyền khi nhận 401/403 hoặc tín hiệu revoke có thẩm quyền.

## 13. Đọc và làm mới là hai luồng độc lập

Repo lý tưởng có hai API:

~~~kotlin
interface OrderReadRepository {
    fun observeOrders(
        scope: AccountScope
    ): kotlinx.coroutines.flow.Flow<List<CachedOrderEntity>>

    suspend fun refreshIfNeeded(
        scope: AccountScope,
        force: Boolean = false
    ): RefreshOutcome
}
~~~

Trong đó `observeOrders` chỉ đọc DB và phát thay đổi; `refreshIfNeeded` nhận policy/clock/network và cập nhật DB. **Đừng lén gọi mạng mỗi khi Flow có subscriber mới**, vì Compose lifecycle restart có thể khiến network request bùng nổ. Nếu muốn tự refresh khi observe, phải implement coalescing/debounce/lifecycle rõ ràng.

### 13.1. Những outcome hữu ích cho test/UX

~~~kotlin
sealed interface RefreshOutcome {
    data object SkippedFresh : RefreshOutcome
    data object Updated : RefreshOutcome
    data object ValidatedUnchanged : RefreshOutcome
    data object WaitingForNetwork : RefreshOutcome
    data object NeedsAuthentication : RefreshOutcome
    data class Failed(val retryable: Boolean) : RefreshOutcome
}
~~~

**SkippedFresh** nghĩa là theo **chính sách TTL hiện tại** không cần network; không có nghĩa server chắc chắn không đổi. **ValidatedUnchanged** đòi 304 khớp snapshot hoặc contract tương đương. **WaitingForNetwork** không nên bị map thành empty list.

### 13.2. Những dependency phải inject

- `Clock` hoặc time provider cho freshness.
- Network/connectivity observer như **hint** chứ không phải kiểm tra thành công tuyệt đối.
- HTTP client trả response có status/headers/body.
- DAO/repository theo account và query.
- Session/token provider, generation/authorization policy.
- Dispatcher/scheduler để test debounce/refresh timing.
- Cache eviction/size budget policy nếu có.

Worker background và UI đều có thể gọi `refreshIfNeeded`; thiết kế coordinator giúp chia sẻ concurrency semantics mà không giữ trực tiếp Activity/ViewController trong repository.

## 14. Full snapshot, delta sync và quy tắc xóa dữ liệu

Một server có thể cho hai kiểu cập nhật:

1. **Full snapshot:** response chứa **toàn bộ** tập kết quả thuộc một scope/query có phiên bản xác định.
2. **Delta/incremental sync:** response chỉ chứa entity đã tạo, sửa hoặc xóa kể từ cursor/revision trước.

Hai kiểu này **không cùng quy tắc xóa**. Khi nhận full snapshot hợp lệ và đầy đủ cho một collection không filter, app có thể xác định entity nào không còn trong tập server (trong điều kiện server contract nói việc vắng mặt = đã xóa hoặc ra khỏi phạm vi). Khi nhận delta chỉ gồm hai entity thay đổi, **mọi entity không xuất hiện trong delta vẫn có thể còn hợp lệ**.

| Response | Được upsert? | Được xóa item không xuất hiện? | Metadata sau xử lý |
| --- | --- | --- | --- |
| Full snapshot **đã nhận đủ, cùng scope** | Có | Chỉ nếu contract xác nhận đó là tập đầy đủ và semantics vắng mặt rõ | Mốc validated/ETag/snapshot revision |
| Full snapshot **mới nhận một trang** | Có | **Không** xóa tất cả item ngoài trang | Cursor + progress snapshot tạm |
| Delta `changed=[73]` | Có | **Không** xóa 74 chỉ vì không nằm trong delta | Delta cursor sau khi commit |
| Delta `deleted=[74]` | Có thể | **Có**, theo tombstone/delete event và quyền/retention | Delta cursor sau tombstone |
| HTTP `304` | Không cần body | **Không** | Chỉ cập nhật validation metadata hợp lệ |
| HTTP `401/403` | Không coi là dataset rỗng | Xử lý quyền/ẩn/xóa theo policy | Không làm lastValidated giả |
| HTTP `500`/timeout | Không | Không | Giữ cache/metadata; ghi lastAttempt riêng nếu cần |

### 14.1. Tombstone là tín hiệu xóa có chủ đích

Tombstone có thể là record như `{id: "74", deleted: true, revision: 22}` hoặc một danh sách `deletedIds` trong delta. Nó giúp client biết **đã xóa** dù entity không còn xuất hiện trong các trang dữ liệu thông thường. Nhưng tombstone không thể giữ vô hạn một cách vô điều kiện: server phải định nghĩa retention và invalidation cursor. Nếu client offline quá lâu và cursor đã hết hiệu lực, app cần làm lại **full snapshot** theo contract.

**Đừng coi mọi lỗi 404 là “xóa cả collection”.** Một 404 chi tiết resource có thể là xóa thật, thay đổi quyền hoặc URL sai; xử lý tùy endpoint và hợp đồng bảo mật.

### 14.2. Full snapshot cần dấu mốc nhất quán

Một lỗi tinh vi: client tải trang 1 ở revision 7, server thay đổi danh sách, rồi tải trang 2 ở revision 8. Ghép chúng có thể vừa thiếu vừa trùng item. Backend tốt nên cung cấp **snapshot token/consistent cursor**, hoặc pagination dựa trên thứ tự ổn định với một revision, và cơ chế restart nếu snapshot hết hạn. Không tự khẳng định offset pagination luôn nhất quán khi danh sách đang thay đổi.

## 15. Phân trang, bộ lọc và membership: cache một query không là toàn database

Giả sử UI chỉ tải `GET /orders?status=PENDING&pageSize=20`. Nếu response có 20 item, repository **không được xóa tất cả order khác** trong DB, vì chúng có thể thuộc trang tiếp theo hoặc thuộc filter `DELIVERED`.

Một thiết kế có thể lưu hai loại record:

~~~text
cached_orders(
  accountKey, orderId, status, title, serverRevision
)

query_memberships(
  accountKey, queryKey, orderId, position, snapshotGeneration
)

read_sync_metadata(
  accountKey, queryKey, etag, nextCursor,
  snapshotId, lastValidatedAt, isComplete
)
~~~

`queryKey` cần bao gồm account/tenant/environment, filter, search, sort và những tham số làm đổi representation. Một entity có thể tham gia nhiều query memberships, còn dữ liệu entity chỉ lưu một lần theo account. Khi refresh full query, thay **membership của query đó** sau khi tải đủ snapshot; không xóa entity dùng bởi query khác chỉ vì nó vắng mặt trong một trang.

### 15.1. Cursor phải có phạm vi

- Cursor là **opaque token do server cấp**, không tự phân tích số/offset nếu contract không cho.
- Cursor của query “pending” không được tái sử dụng cho “delivered”.
- Nếu cursor hết hạn/không hợp lệ, bỏ partial snapshot và refresh theo quy tắc backend; đừng ghép trang từ hai revision.
- **Checkpoint pagination phải atomic** với dữ liệu/membership đã apply, không ghi nextCursor trước khi transaction thành công.
- Nếu người dùng thay filter trong lúc tải trang 2, response của filter cũ chỉ được commit vào đúng scope/query; UI mới không lấy list filter cũ.

### 15.2. Cache completeness là một thuộc tính riêng

Dù DB có 50 orders, app có thể mới tải trang đầu của query 1. Nó cần hiển thị “Đang tải thêm” hoặc “Một phần dữ liệu offline” thay vì thông báo “Đã có toàn bộ đơn”. Một số UX cho phép tìm trong **đơn đã tải về** khi offline; phải ghi rõ điều đó, không gọi danh sách local là toàn bộ kết quả từ server.

## 16. Cài đặt chính sách freshness thành logic có thể kiểm thử

Tách giờ và TTL khỏi ViewModel/Activity để test ranh giới dễ dàng:

~~~kotlin
data class ReadCacheMeta(
    val hasCompleteSnapshot: Boolean,
    val lastValidatedAtEpochMs: Long?,
    val invalidated: Boolean
)

fun needsRefresh(
    meta: ReadCacheMeta?,
    nowEpochMs: Long,
    ttlMillis: Long,
    force: Boolean = false
): Boolean {
    if (force) return true
    if (meta == null || meta.invalidated) return true
    if (!meta.hasCompleteSnapshot) return true

    val last = meta.lastValidatedAtEpochMs ?: return true
    val elapsed = nowEpochMs - last

    // Tránh coi dữ liệu "trong tương lai" do chỉnh đồng hồ
    // là fresh vô hạn. TTL không phải authorization.
    return ttlMillis <= 0L ||
        elapsed < 0L ||
        elapsed >= ttlMillis
}
~~~

Với TTL 180.000 ms và mốc validated 10:00, ở 10:02:59 kết quả `false`, 10:03:00 là `true`. `force=true` cho pull-to-refresh vượt qua TTL nhưng **vẫn có thể gửi conditional ETag**; force không đồng nghĩa tự xóa cache trước khi có dữ liệu mới.

**Giới hạn của ví dụ:** nó dùng epoch millis được inject và không tự xử lý overflow/sai lệch đồng hồ rất lớn hay server-side invalidation. Production có thể dùng `Clock`/time source riêng, ràng buộc giá trị hợp lệ và policy thời gian cho từng loại resource.

### 16.1. “Refresh có cần không?” khác “Có được refresh không?”

Ngay cả khi `needsRefresh == true`, app vẫn cần xem:

- User đang offline hoặc OS không cho network.
- Policy chỉ tải khi unmetered.
- Account hiện có session hợp lệ và quyền đối với collection.
- Đang có refresh in-flight cùng query; nên coalesce.
- Backoff/circuit breaker đang chặn sau 429/5xx.
- Dữ liệu nhạy có bị cấm persist khi offline hay không.

**Không cho một hàm TTL quyết định thay token provider, WorkManager hoặc backend authorization.**

## 17. Kotlin repository refresh: điều khiển trạng thái và commit an toàn

Một repository thực tế thường có các tầng: đọc metadata, xác minh policy, gọi API, diễn giải 200/304/error, commit transaction, phát trạng thái refresh. Mã khung sau minh họa **luồng điều khiển**, không thể chạy độc lập nếu chưa cung cấp implementation của các interface.

~~~kotlin
data class ReadScope(
    val accountKey: String,
    val tenantKey: String,
    val queryKey: String,
    val sessionGeneration: Long
)

interface ReadCacheGateway {
    suspend fun metadata(scope: ReadScope): ReadCacheMeta
    suspend fun validator(scope: ReadScope): String?
    suspend fun hasMatchingSnapshot(scope: ReadScope): Boolean
    suspend fun validateUnchanged(
        scope: ReadScope,
        etag: String?,
        validatedAtEpochMs: Long
    )
    suspend fun applyFullSnapshot(
        scope: ReadScope,
        response: OrdersSnapshotDto,
        etag: String?,
        validatedAtEpochMs: Long
    )
    suspend fun sessionStillValid(scope: ReadScope): Boolean
}

interface ScopedOrdersNetwork {
    suspend fun fetch(
        scope: ReadScope,
        ifNoneMatch: String?
    ): ReadResponse
}

class OrdersRefreshCoordinator(
    private val cache: ReadCacheGateway,
    private val network: ScopedOrdersNetwork,
    private val nowEpochMs: () -> Long
) {
    suspend fun refresh(
        scope: ReadScope,
        force: Boolean = false
    ): RefreshOutcome {
        if (!cache.sessionStillValid(scope)) {
            return RefreshOutcome.NeedsAuthentication
        }

        val meta = cache.metadata(scope)
        if (!needsRefresh(
                meta, nowEpochMs(), ttlMillis = 180_000L,
                force = force
            )
        ) return RefreshOutcome.SkippedFresh

        // Production: single-flight/mutex per account+query,
        // recheck freshness *inside* lock and after await.
        val etag = if (cache.hasMatchingSnapshot(scope))
            cache.validator(scope) else null

        val response = try {
            network.fetch(scope, etag)
        } catch (cancel: kotlinx.coroutines.CancellationException) {
            throw cancel
        } catch (e: java.io.IOException) {
            return RefreshOutcome.WaitingForNetwork
        }

        // sessionGeneration và ownership phải được kiểm tra
        // một lần nữa *trong DB transaction* cùng commit.
        if (!cache.sessionStillValid(scope)) {
            return RefreshOutcome.NeedsAuthentication
        }

        return when (response) {
            is ReadResponse.Updated -> {
                cache.applyFullSnapshot(
                    scope, response.payload, response.etag,
                    nowEpochMs()
                )
                RefreshOutcome.Updated
            }
            is ReadResponse.Unchanged -> {
                if (!cache.hasMatchingSnapshot(scope)) {
                    // Retry không validator trong caller/coordinator,
                    // không coi 304 là empty/success giả.
                    RefreshOutcome.Failed(retryable = true)
                } else {
                    cache.validateUnchanged(
                        scope, response.etag, nowEpochMs()
                    )
                    RefreshOutcome.ValidatedUnchanged
                }
            }
            is ReadResponse.Rejected -> when (response.code) {
                401, 403 -> RefreshOutcome.NeedsAuthentication
                408, 429, in 500..599 ->
                    RefreshOutcome.Failed(retryable = true)
                else -> RefreshOutcome.Failed(retryable = false)
            }
        }
    }
}
~~~

**Các điểm bắt buộc khi biến mã khung thành production:**

- `applyFullSnapshot` chỉ được phép xóa/đổi membership nếu response thực sự là **full snapshot** theo contract; DTO của ví dụ cố ý đơn giản.
- Khóa **single-flight** per account/query hoặc generation guard cần được implement, không phải chỉ ghi comment. Check session trong transaction phải là **hành vi atomic**, không chỉ `sessionStillValid` một lần trước response.
- Khi `403` có nghĩa quyền bị thu hồi, chỉ trả `NeedsAuthentication` chưa đủ: cần phát state Denied, ẩn/xóa dữ liệu local bị cấm theo policy và xử lý entitlement. 401 có thể là token expired cần refresh riêng.
- Network exception khác `IOException` (timeout/cancellation/SDK-specific) phải phân loại phù hợp, tránh nuốt cancellation.
- Nếu metadata/DB commit lỗi, không báo Updated/ValidatedUnchanged, không cập nhật freshness clock sai. Đưa error tới state owner.
- `etag` không được cache chung A/B; `nowEpochMs()` chỉ được ghi sau commit thành công.
- Chính sách TTL 180 s **chỉ cho bài tập**, không là khuyến nghị mặc định cho mọi ứng dụng.

### 17.1. Lưu trạng thái refresh ở đâu?

Có thể lưu `lastValidatedAt`, `etag`, cursor ở DB bền vững. Trạng thái `Refreshing` và thông báo lỗi tạm thời thường có thể ở state owner/in-memory; nếu app process chết khi đang refresh, lúc khởi động lại **không nên mãi hiển thị Refreshing**. Nếu cần recovery job, scheduler/repository có trạng thái riêng, không coi `isLoading` của ViewModel là transaction bền vững.

## 18. Android Compose: UI hiển thị cache stale mà không che content

Một màn đúng có thể render cache ngay, đồng thời có badge hoặc dòng “Cập nhật lúc…” và tùy chọn retry. Mã Compose sau chỉ minh họa **tổ hợp state đã được ViewModel cung cấp**, không thực hiện network khi render:

~~~kotlin
import androidx.compose.foundation.layout.Column
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable

data class OrdersReadUi(
    val titles: List<String>,
    val hasCompleteSnapshot: Boolean,
    val isStale: Boolean,
    val isRefreshing: Boolean,
    val refreshFailed: Boolean
)

@Composable
fun OrdersReadContent(state: OrdersReadUi) {
    Column {
        if (!state.hasCompleteSnapshot &&
            state.titles.isEmpty() &&
            state.isRefreshing
        ) {
            CircularProgressIndicator()
            Text("Đang tải danh sách lần đầu…")
            return@Column
        }

        if (state.titles.isEmpty()) {
            Text(
                if (state.hasCompleteSnapshot)
                    "Không có đơn hàng."
                else
                    "Chưa có dữ liệu đã tải về."
            )
        } else {
            state.titles.forEach { Text(it) }
        }

        if (state.isStale) {
            Text("Dữ liệu đã lưu có thể chưa cập nhật.")
        }
        if (state.isRefreshing) {
            Text("Đang làm mới danh sách…")
        }
        if (state.refreshFailed) {
            Text("Không thể cập nhật. Đang giữ dữ liệu đã lưu.")
        }
    }
}
~~~

Ví dụ không tự kiểm tra permission, user account hoặc policy dữ liệu nhạy: **chỉ truyền vào content đã được phép hiển thị**. Với `isStale` và cache bị cấm khi quyền thu hồi, không chỉ thêm nhãn stale: phải **ẩn dữ liệu** theo quyền.

### 18.1. Flow và lifecycle

Room Flow có thể phát danh sách mới sau transaction. ViewModel kết hợp `ordersFlow`, `metadataFlow` và `refreshState` để tạo `OrdersReadUi`; Compose dùng lifecycle-aware collection thay vì một coroutine network khởi tạo trong mỗi recomposition. Khi navigation Back/Forward, không tự gửi N refresh song song chỉ vì collector được subscribe lại.

Một design tốt phân biệt:

- **Pull-to-refresh**: user mong một lần kiểm tra mới, override TTL.
- **Resume screen**: chạy `refreshIfNeeded` theo TTL.
- **Background refresh**: scheduler xử lý khi có điều kiện, không cần UI.
- **DB observer**: chỉ phản ánh local state, không kích hoạt network lặp vô tận.

## 19. iOS: repository với URLSession, cache database và Swift concurrency

Trên iOS, `UserDefaults` phù hợp cho cấu hình nhỏ như TTL policy do app quyết định, **không** phù hợp để persist toàn bộ danh sách đơn. Dùng SQLite/Core Data/SwiftData hoặc storage phù hợp để giữ read model; với SwiftUI, state owner quan sát dữ liệu local và một use case làm mới chạy bất đồng bộ.

Mã Swift dưới đây minh họa **conditional GET với cache port**, để logic test bằng fake. Nó không phải một HTTP client production đầy đủ:

~~~swift
import Foundation

struct RemoteOrder: Codable, Sendable {
    let id: String
    let title: String
    let revision: Int
}

struct RemoteOrderSnapshot: Codable, Sendable {
    let items: [RemoteOrder]
}

struct ReadContext: Sendable {
    let accountKey: String
    let tenantKey: String
    let generation: UInt64
}

protocol OrdersReadCache: Sendable {
    func etag(for scope: ReadContext) async throws -> String?
    func hasMatchingSnapshot(for scope: ReadContext) async throws -> Bool

    // Các hàm implement phải transaction và check generation.
    func applySnapshot(
        _ snapshot: RemoteOrderSnapshot,
        etag: String?,
        for scope: ReadContext
    ) async throws

    func validateUnchanged(
        etag: String?,
        for scope: ReadContext
    ) async throws
}

actor OrdersReadRefresher {
    private let cache: any OrdersReadCache
    private let session: URLSession

    init(
        cache: any OrdersReadCache,
        session: URLSession
    ) {
        self.cache = cache
        self.session = session
    }

    func refresh(
        scope: ReadContext,
        url: URL,
        bearerToken: String
    ) async throws {
        var request = URLRequest(url: url)
        request.setValue(
            "Bearer " + bearerToken,
            forHTTPHeaderField: "Authorization"
        )

        if try await cache.hasMatchingSnapshot(for: scope),
           let etag = try await cache.etag(for: scope) {
            request.setValue(
                etag,
                forHTTPHeaderField: "If-None-Match"
            )
        }

        let (data, response) = try await session.data(
            for: request
        )

        guard let http = response as? HTTPURLResponse else {
            throw URLError(.badServerResponse)
        }

        switch http.statusCode {
        case 304:
            guard try await cache.hasMatchingSnapshot(
                for: scope
            ) else {
                throw URLError(.cannotParseResponse)
            }
            try await cache.validateUnchanged(
                etag: http.value(
                    forHTTPHeaderField: "ETag"
                ),
                for: scope
            )

        case 200:
            let snapshot = try JSONDecoder().decode(
                RemoteOrderSnapshot.self,
                from: data
            )
            try await cache.applySnapshot(
                snapshot,
                etag: http.value(
                    forHTTPHeaderField: "ETag"
                ),
                for: scope
            )

        default:
            throw URLError(.badServerResponse)
        }
    }
}
~~~

**Giới hạn an toàn quan trọng:**

- `bearerToken` là parameter minh họa; trong production, token phải được lấy từ **session provider gắn với account**, không chuyển raw token qua UI/navigation hoặc log. Backend kiểm tra tenant/resource authorization.
- Nếu `URLSessionConfiguration` bật HTTP disk cache, client có thể phục vụ response cache/thực hiện conditional request nội bộ; phải biết tầng nào sở hữu `ETag` và tránh double cache sai semantics.
- `OrdersReadCache` cần recheck **session generation/account scope trong transaction ngay trước commit**, không chỉ ở đầu request. Actor `OrdersReadRefresher` **không tự ngăn** các actor/task khác ghi cache theo revision cũ.
- Đối với `304` không có matching cache, nên fallback GET không validator theo policy; ví dụ ném lỗi để caller xử lý.
- Với `401`/`403` phải có state reauth/permission denial, không chỉ coi là network error. `URLSession` có thể ném cancellation/transport errors trước khi nhận HTTP response.
- Không ép cache làm full snapshot nếu endpoint phân trang/delta; DTO trên mô phỏng response đầy đủ, không phải API thật của Delivery.
- Đọc danh sách từ Core Data/SQLite sau commit và phát UI state qua `@MainActor`/Observable model. Không giữ một copy JSON network khác làm nguồn hiển thị khi local repository đã là SSOT.

### 19.1. SwiftUI và actor isolation

View model được cô lập `@MainActor` có thể quan sát read model và phát trạng thái refresh. Một `Task` do View sở hữu nên bị hủy khi View không còn cần kết quả UI; **cache refresh theo nhiệm vụ nền** không nên phụ thuộc duy nhất vào vòng đời SwiftUI View. Khi đổi A → B → A, dùng account + epoch/request ID để tránh response A cũ hiển thị sai màn, tương tự Android.

## 20. Android/iOS background refresh: tiện ích, không phải đồng hồ bảo đảm

Đồng bộ dữ liệu đọc khi app nền hữu ích để chuẩn bị sẵn dữ liệu, nhưng OS có quyền trì hoãn, dừng hoặc bỏ qua job. **Không hứa “mỗi 5 phút sẽ refresh một lần”** nếu chỉ dựa vào WorkManager hay BGTaskScheduler.

| Trường hợp | Android | iOS | Cách thiết kế |
| --- | --- | --- | --- |
| Refresh khi người dùng mở màn | ViewModel/repository + coroutine | ViewModel/Task + URLSession | TTL/coalescing, UI stale state |
| Periodic refresh được phép hoãn | WorkManager periodic work | BGAppRefreshTask/BackgroundTasks khi được hỗ trợ | Treat as best-effort, không real-time |
| Công việc dài có mạng | WorkManager/OS mechanism phù hợp | BackgroundTasks hoặc URLSession theo loại | Constraints, quota, expiration |
| Mạng trở lại | Connectivity callback chỉ là hint | Network path monitor chỉ là hint | Retry khi request thực sự thành công |
| User pull-to-refresh | Foreground request | Foreground URLSession | Force revalidate, không bỏ qua quyền |

**Nguyên tắc:** dữ liệu local là nơi UI đọc, còn background scheduler chỉ là **một nguồn phát event refresh**, không là nguồn sự thật của dữ liệu.

### 20.1. WorkManager

- Với dữ liệu chỉ được làm mới qua mạng không tính phí, `NetworkType.UNMETERED` là **network constraint theo OS**, không là tuyên bố chắc chắn thiết bị có Wi-Fi.
- PeriodicWorkRequest có **giới hạn chu kỳ tối thiểu, flex, quota và chính sách hệ điều hành**; không chạy chính xác mốc giờ.
- Unique work giúp hạn chế enqueue trùng, nhưng repo vẫn cần single-flight/idempotent apply.
- Worker phải mang account/query owner rõ; không lấy token của account active khác khi đang chạy.
- Khi quota hoặc mạng không cho phép, UI vẫn hiển thị cached data đúng policy, với mốc validation cuối.
- Nếu user logout, hủy job là best-effort; kiểm tra session trong repository trước commit vẫn bắt buộc.

### 20.2. iOS BGTaskScheduler

`BGAppRefreshTask` có thể được OS cấp cơ hội thực thi khi điều kiện phù hợp; **earliestBeginDate không phải giờ hẹn bảo đảm**. Handler phải tôn trọng expiration, cancel network nếu cần và giữ DB nhất quán. Background URLSession phù hợp cho transfer HTTP đặc thù, không biến việc đồng bộ các query thành lịch chính xác. Keychain access class và Data Protection có thể khiến DB/token chưa sẵn sàng khi thiết bị khóa; xử lý retry/re-auth hợp lệ, không lấy credential B cho A.

### 20.3. Chống refresh storm

Nếu app có 10 màn quan sát cùng collection và mạng vừa trở lại, không nên gửi 10 request `GET /orders` cùng ETag. Repository có thể:

- **Single-flight** refresh theo account/query.
- Debounce các trigger giống nhau trong cửa sổ nhỏ.
- Tôn trọng `Retry-After`, backoff/jitter sau 429/5xx.
- Giới hạn số refresh đồng thời và băng thông trên cellular.
- Ghi metric số request thực tế và lượng byte tiết kiệm nhờ 304.

## 21. Phân quyền và quyền riêng tư khi cache offline

Một rủi ro nghiêm trọng là suy luận “đã tải được hôm qua ⇒ hôm nay luôn được xem”. Quyền có thể thay đổi khi user nghỉ việc, đơn được chuyển nhân viên, thiết bị bị mất hoặc account bị revoke.

### 21.1. Phân loại dữ liệu theo mức cho phép offline

| Loại dữ liệu | Chính sách gợi ý | Trạng thái khi chưa thể revalidate |
| --- | --- | --- |
| Danh mục công khai | Có thể cache rộng theo version | Hiển thị stale nếu không có rủi ro |
| Danh sách việc của nhân viên | Cache account-scoped, TTL và nhãn stale | Hiển thị theo policy offline đã cấp và mốc xác thực |
| Địa chỉ/số điện thoại khách | Hạn lưu/hiển thị nghiêm hơn | Có thể ẩn sau reauth nếu policy yêu cầu |
| Quyền truy cập/role | Server-authoritative, có offline entitlement nếu thiết kế | Không tự cấp quyền dựa trên local Boolean |
| Số dư/thanh toán/OTP | Thường cần kiểm tra trực tuyến | Không dùng stale value làm quyết định cuối |
| Tệp đã tải về | Kiểm tra quyền và expiration, mã hóa khi phù hợp | Chặn nếu quyền đã mất hoặc không thể xác minh theo policy |

**Không có một quy tắc pháp lý chung rằng mọi dữ liệu được phép cache offline.** Quyết định dựa trên sản phẩm, hợp đồng, sự đồng ý, thời hạn lưu và chính sách bảo mật. Nếu server trả 403 do quyền bị thu hồi, repository cần **ẩn/xóa hoặc quarantine** dữ liệu thuộc quyền đó phù hợp yêu cầu, không hiện cache rồi gắn banner “Không cập nhật được”.

### 21.2. Account và tenant phải gắn vào mọi tầng

- Room/SQLite/Core Data key và query có account/tenant.
- File/image/HTTP cache có owner hoặc không cache dữ liệu nhạy.
- Background job chứa opaque account key/query key, không chứa raw access token.
- `ETag`/cursor/lastValidatedAt không dùng chung giữa A và B.
- Logout/remove account cleanup đúng scope; backup/restore có reauth và key invalidation policy.
- Deep link tới đơn 73 khi B active phải chọn/reauth A và authorize trên server, không coi cache A là quyền của B.
- Push/invalidation message chỉ kích hoạt revalidation; **không là bằng chứng token hiện tại có quyền** nếu chưa xác thực message/server.

## 22. Giới hạn cache: dung lượng, eviction, schema và migration

Offline-first tạo thêm chi phí: disk, network, kiểm thử migration, bảo mật và thời gian refresh. Cần chính sách giới hạn:

| Tài nguyên | Hướng quản lý |
| --- | --- |
| Dung lượng read cache | Tổng quota theo account/loại dữ liệu, eviction có chủ đích |
| Ảnh và binary lớn | File riêng, checksum, staged writes, cache LRU/version |
| Schema Room/Core Data | Migration, backfill accountKey, transaction, test các bản app cũ |
| TTL metadata | Lưu hợp lệ, không dùng như quyền vĩnh viễn |
| Cursor/ETag cũ | Reset khi query/backend version/schema thay đổi |
| Logout/remove | Xóa đúng account và file ảnh, không xóa dữ liệu B |
| Backup/restore | Nếu token không restore, dữ liệu nhạy không tự hiển thị |
| Offline rất lâu | Rủi ro delta cursor expired → full resync |
| Disk full | Không cập nhật metadata “đã validate” nếu DB write chưa hoàn tất |
| Eviction | Xóa cả data và metadata phụ thuộc để 304 không trỏ cache rỗng |

**Không bao giờ xóa local outbox chưa đồng bộ theo một chính sách LRU của read cache**. Read cache thường có thể tái tải; pending write có thể là dữ liệu duy nhất mà user đã tạo và cần retention/backup riêng.

### 22.1. Migration làm mất cache nhưng giữ ETag: bug âm thầm

Nếu migration xóa `cached_orders` nhưng giữ `ETag="rev7"`, lần sau GET có thể nhận 304, repository không có body để dựng lại. Phải **invalidation đồng thời** data+metadata khi schema hoặc query semantics đổi. Tương tự, nếu server đổi API version/filter hoặc account/tenant, bỏ validator không còn tương ứng.

## 23. Quan sát chất lượng: đo dữ liệu đúng, không chỉ tốc độ

Các metric hữu ích (không chứa token/PII):

| Metric | Ý nghĩa | Bẫy cần tránh |
| --- | --- | --- |
| Cache hit ratio | Bao nhiêu lần UI đọc được local content | Hit không chứng minh dữ liệu đủ mới |
| Stale-display duration | Màn hiển thị dữ liệu đã quá TTL bao lâu | Cần đo theo đúng clock/policy |
| Refresh success/304/error rate | Chất lượng revalidation và byte tiết kiệm | 304 không luôn có snapshot local |
| Bytes downloaded per refresh | Chi phí mạng | Không log nội dung response |
| Time to first cached content | UX khi mở app offline | Cache chưa authorized không được hiện |
| Time to validated content | Độ trễ nhận dữ liệu mới có xác minh | Nhanh hơn không luôn đúng nếu bỏ kiểm tra |
| Duplicate refresh count | Hiệu quả single-flight | Cần scope theo query/account |
| Cursor reset/full resync count | Sự ổn định incremental sync | Không coi reset là lỗi nếu hết hạn đúng |
| Cross-account exposure tests | Khả năng ngăn cache mix | Không dùng account thật trong fixture |
| UI stale warning visibility | User có hiểu dữ liệu cũ không | Không chỉ đổi màu mà thiếu text |

Trong analytics, không gửi customer address, order IDs, raw token, cache key chứa PII hoặc ETag nhạy cảm. Có thể ghi dạng tổng hợp/hashed opaque keys theo privacy policy, bảo đảm không thể dùng hash tĩnh để tái nhận diện ngoài ý muốn.

## 24. Chiến lược kiểm thử: unit, DB, HTTP và thiết bị

### 24.1. Unit test chính sách

Các hàm thuần nên được test với **fake clock**:

- TTL = 180.000 ms: 179.999 ms fresh, 180.000 ms stale.
- Không có `lastValidatedAt` → stale ngay cả khi item list rỗng.
- `lastValidatedAt > now` → clock anomaly, refresh cẩn trọng.
- `force=true` → revalidate, không xóa cached content.
- `invalidated=true` → refresh dù tuổi chưa vượt TTL.
- Last refresh **thất bại** không đẩy `lastValidatedAt` lên hiện tại.
- `hasCompleteSnapshot=false` không hiển thị empty như kết quả chính thức.
- R1 rev7 về sau R2 rev8 → không overwrite rev8.
- 304 có cache đúng scope → cập nhật validated time; 304 không cache → retry không validator.
- 401/403 → không fallback dữ liệu trái policy.
- Account A/B và query filter khác nhau → validator/cache keys khác nhau.

### 24.2. JUnit ví dụ cho TTL và trạng thái bất thường

~~~kotlin
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

class FreshnessPolicyTest {
    private val base = 1_000_000L
    private val ttl = 180_000L

    @Test
    fun exactExpiryBoundaryIsStale() {
        val meta = ReadCacheMeta(
            hasCompleteSnapshot = true,
            lastValidatedAtEpochMs = base,
            invalidated = false
        )

        assertFalse(needsRefresh(
            meta, base + 179_999L, ttl
        ))
        assertTrue(needsRefresh(
            meta, base + 180_000L, ttl
        ))
    }

    @Test
    fun missingOrPartialCacheIsNotFresh() {
        assertTrue(needsRefresh(null, base, ttl))
        assertTrue(needsRefresh(
            ReadCacheMeta(false, base, false),
            base + 100L, ttl
        ))
    }

    @Test
    fun clockJumpBackwardTriggersConservativeRefresh() {
        val meta = ReadCacheMeta(true, base + 5_000, false)
        assertTrue(needsRefresh(meta, base, ttl))
    }

    @Test
    fun manualRefreshOverridesFreshTtl() {
        val meta = ReadCacheMeta(true, base, false)
        assertTrue(needsRefresh(
            meta, base + 1_000, ttl, force = true
        ))
    }
}
~~~

Test trên kiểm chứng logic chính sách, **chưa chứng minh Room transaction/authorization/mạng/OS đúng**.

### 24.3. Mock HTTP integration

Dùng MockWebServer hoặc server giả có thể điều khiển callback/headers:

1. `200` trả snapshot + ETag rev7, DB commit rồi observer emit.
2. GET gửi đúng `If-None-Match`; `304` làm mới validated time **không xóa rows**.
3. `304` khi DB bị clear: phải GET lại không validator.
4. Response thiếu body hoặc JSON sai: không commit metadata mới.
5. `401` token expired vs `403` quyền bị thu hồi: state riêng theo contract.
6. `429 Retry-After` và `503`: retry có backoff, không request storm.
7. R1/R2 về sai thứ tự: revision/generation guard hoạt động.
8. Cursor hết hạn: full resync đúng, không gộp page revision khác.
9. Delta xóa đơn 74: tombstone xử lý đúng, không xóa đơn 73.
10. Lỗi mạng khi có cache stale: giữ content theo policy và thông báo rõ.
11. ETag khác theo account/filter/locale: không gửi validator sai scope.
12. Server trả full snapshot rỗng đã xác minh: UI mới hiển thị empty chính thức.

### 24.4. Database/lifecycle/device

- Room/Core Data migration mất metadata hay dữ liệu: 304 recovery đúng.
- Kill process giữa upsert và metadata update: transaction rollback hoặc commit nhất quán.
- UI observer nhận state qua nhiều màn, không duplicate request sau recomposition.
- Android WorkManager job khi OS trì hoãn, token expired hoặc account logout.
- iOS BGTaskScheduler expiration/cancellation, thiết bị khóa, background fetch không đúng giờ.
- A → B → A với response A cũ, image cache và file avatar nhạy.
- Offline lâu, bật/tắt airplane mode, chuyển Wi-Fi/di động, đồng hồ hệ thống đổi.
- Accessibility: TalkBack/VoiceOver công bố “có thể chưa cập nhật”, Retry, Empty và Denied bằng text.
- Device backup/restore: key storage chưa khôi phục nhưng cache cũ còn thì vẫn phải reauth theo policy.

Không dùng `Thread.sleep(5000)` như cơ chế chứng minh asynchronous refresh đã hoàn tất. Dùng fake clock, barrier/test scheduler, idle condition và DB observation; OS scheduler thật cần device test riêng.

## 25. Ma trận 32 tình huống kiểm thử đồng bộ dữ liệu đọc

Những ca dưới đây **độc lập**, trừ khi có mô tả chuỗi bước. Fixture giả định `A/org-1` và `B/org-1` trên cùng app, TTL **180 giây**, đơn 73/74/91.

| ID | Điều kiện/tác động | Kỳ vọng có thể kiểm tra |
| --- | --- | --- |
| RD-01 | Có cache A fresh 120 giây | Đọc nhanh, không tự refresh nếu không invalidated |
| RD-02 | Cache tuổi 179 giây | Fresh theo TTL 180s |
| RD-03 | Cache tuổi đúng 180 giây | Stale, được lên lịch revalidate |
| RD-04 | T0 có cache, T1 offline | Hiển thị stale/fresh theo policy, không xóa đơn |
| RD-05 | T2 mạng lại, server revision mới | Commit DB, UI đổi trạng thái đơn 73 |
| RD-06 | Không cache và offline | “Chưa có dữ liệu offline”, không “Không có đơn” |
| RD-07 | Full snapshot server xác minh empty | Empty hợp lệ sau commit |
| RD-08 | Pull-to-refresh khi TTL còn fresh | Gọi revalidate một lần có kiểm soát |
| RD-09 | GET với ETag đúng trả 304 | Giữ rows, cập nhật mốc validated |
| RD-10 | 304 nhưng cache bị xóa | Không tạo empty; fetch không validator |
| RD-11 | 200 có invalid JSON | DB/ETag không bị cập nhật một nửa |
| RD-12 | 503/timeout với cache hợp lệ | Giữ content, báo lỗi cập nhật |
| RD-13 | Backend trả 401 | Refresh auth/reauth theo policy, không giả Empty |
| RD-14 | Backend trả 403 revoke đơn 74 | Ẩn/quarantine dữ liệu bị thu hồi theo policy |
| RD-15 | R2 revision 8 commit trước R1 revision 7 | Không ghi đè revision 8 |
| RD-16 | Two refresh triggers cùng query | Coalescing/single-flight, tránh request trùng |
| RD-17 | Delta chỉ đổi đơn 73 | Không xóa đơn 74 vì vắng trong delta |
| RD-18 | Delta có tombstone đơn 74 | Ẩn/xóa 74 đúng contract |
| RD-19 | Pagination mới tải trang 1 | Không coi page 1 là toàn bộ snapshot |
| RD-20 | Trang 1 rev7, trang 2 rev8 | Không ghép hai snapshot không tương thích |
| RD-21 | Cursor expired do offline dài | Reset, full resync theo server contract |
| RD-22 | Thay filter pending → delivered | Cursor/ETag/membership scoped theo query mới |
| RD-23 | A và B cùng URL `/orders` | Cache và ETag không dùng chung account |
| RD-24 | Switch A → B khi request A đang chạy | UI B không nhận response/cache A |
| RD-25 | Switch A → B → A nhanh | Request generation cũ không ghi đè bản mới |
| RD-26 | Account A logout, background job A còn | Không dùng token B/không commit trái policy |
| RD-27 | Đồng hồ client nhảy lùi | Refresh cẩn trọng, không cache fresh vô hạn |
| RD-28 | DB migration xóa orders, giữ ETag rev7 | Test bắt lỗi; invalidation ETag đồng thời |
| RD-29 | DB không đủ dung lượng khi apply snapshot | Transaction rollback, validatedAt không tiến |
| RD-30 | Android WorkManager bị quota/network constraint | UI dựa cache, không hứa chạy ngay |
| RD-31 | iOS BGTask bị expiration/OS trì hoãn | Không mark refresh success nếu chưa commit |
| RD-32 | TalkBack/VoiceOver + Reduced Motion | Mô tả stale/refresh/denied bằng text, không chỉ animation |

**Evidence QA tối thiểu:** account/tenant/query, cache metadata trước/sau, HTTP code/ETag/revision, số request, DB rows, UI state, thời điểm fake clock, policy bảo mật và kết quả sau restart. Không ghi token thật, địa chỉ khách hoặc danh sách đơn nhạy vào log test.

## 26. Bài thực hành: chính sách cache danh sách đơn Delivery

### 26.1. Dữ kiện chung (giả định)

Ứng dụng **Delivery** hỗ trợ Android Kotlin/Room/WorkManager và iOS SwiftUI/SQLite hoặc Core Data. Backend cung cấp API danh sách đơn, conditional ETag và (ở nhánh khác) delta cursor. **TTL danh sách đơn = 180 giây** và chính sách của bài tập là **SWR cho danh sách đơn được phép xem offline**, **network-only khi cần tái xác minh quyền nhạy**.

- **A** thuộc `org-1` và được phép xem đơn **73**, **74**. **B** thuộc `org-1` nhưng chỉ có quyền đơn **91**, không có quyền đơn 73/74.
- Ở **T0 = 10:00:00Z**, cache của A đã được xác thực, ETag **`"orders-A-rev7"`**, revision server giả định **7**, gồm đơn 73 = **PENDING** và đơn 74 = **PENDING**.
- Ở **T1 = 10:02:00Z**, thiết bị mất mạng. A mở danh sách đơn.
- **TTL hết hạn ở 10:03:00Z** theo quy tắc tuổi ≥180 giây là stale.
- Ở **T2 = 10:04:00Z**, mạng quay lại, backend có revision **8**, đơn 73 thành **DELIVERED**. Client nhận HTTP `200` + ETag **`"orders-A-rev8"`** và commit thành công.
- Ở **T3 = 10:04:10Z**, request R1 (lấy revision 7, bắt đầu trước R2) mới trả kết quả. R1 không được ghi đè revision 8.
- **Nhánh A (độc lập):** server trả `304` với ETag đang phù hợp và cache full có sẵn.
- **Nhánh B (độc lập):** DB bị clear nhưng ETag còn, server trả 304.
- **Nhánh C (độc lập):** backend phát delta tombstone xóa đơn 74.
- **Nhánh D (độc lập):** server thu hồi quyền đơn 74 và trả 403 theo API contract; nội dung phải ẩn theo policy.
- **Nhánh E (độc lập):** A chuyển sang B khi request A còn chạy; B không được nhìn thấy A, kể cả cache hoặc ảnh.
- Mọi dữ kiện là **mô hình học tập**, không yêu cầu các nhánh độc lập xảy ra đồng thời.

### 26.2. Nhiệm vụ người học

1. Vẽ luồng UI → local DB → repository → HTTP → transaction → DB observer. Chỉ ra **nguồn hiển thị** và **nguồn thẩm quyền**.
2. Chọn SWR/network-only/cache-only cho danh sách đơn, chi tiết nhạy và một tài liệu đã tải. Giải thích hậu quả của stale.
3. Định nghĩa `ReadCacheMeta` và viết `needsRefresh`, test 179.999 ms và 180.000 ms, force/clock anomaly.
4. Tại T1, tính tuổi cache và mô tả UI. Sau 10:03 nhưng chưa có mạng, người dùng còn xem gì, có nhãn gì?
5. Tại T2, nêu thứ tự kiểm tra HTTP response, scope/permission/revision rồi transaction/upsert/metadata/observer.
6. Tại T3, thiết kế guard để R1 revision 7 **không** overwrite dữ liệu revision 8 đã commit.
7. Với nhánh A, xử lý 304 thế nào nếu matching snapshot có mặt? Timestamp nào được cập nhật?
8. Với nhánh B, lý giải vì sao 304 không có body và cần retry không validator thay vì báo empty.
9. Với nhánh C, phân biệt tombstone xóa 74 với một delta chỉ chứa thay đổi của 73.
10. Với nhánh D, giải thích sự khác nhau giữa 403 và offline timeout; chính sách ẩn/quarantine phù hợp.
11. Thiết kế account/query key cho A và B, các filter pending/delivered và pagination cursor; không trộn ETag.
12. Viết Kotlin Room DAO/scoped repository và Swift cache actor/DB adapter. Chứng minh UI chỉ quan sát local SSOT.
13. Thiết kế refresh on resume/pull-to-refresh và background scheduler Android/iOS; không tuyên bố periodic job chạy đúng giờ.
14. Chọn **ít nhất 16 ca RD-01…RD-32**, chia unit, HTTP, DB transaction, UI/device, authorization; lập bảng expected state và evidence.

### 26.3. Tự đối chiếu số liệu và hành vi

| Tình huống | Kết quả mong đợi |
| --- | --- |
| T0 | A có snapshot revision 7, `lastValidatedAt=10:00:00Z` |
| T1 10:02 | Tuổi cache **120 giây**, vẫn fresh theo TTL 180s nếu không invalidation |
| 10:03 | Tuổi **180 giây**, stale, cần thử revalidation khi đủ điều kiện |
| T2 10:04 | Cache nhận revision **8**, đơn 73 = **DELIVERED**, ETag rev8 |
| T3 10:04:10 | R1 rev7 bị chặn; DB/ETag vẫn ở revision 8 |
| Nhánh A 304 | Giữ dữ liệu, cập nhật validated timestamp nếu matching cache |
| Nhánh B 304 không cache | Không tạo danh sách empty; refetch không validator |
| Nhánh C delta tombstone 74 | Xóa/ẩn 74 theo contract và cập nhật cursor atomically |
| Nhánh D 403 | Không coi như timeout, xử lý deny và local exposure policy |
| Nhánh E account B | Không hiển thị đơn/cache/token/ảnh của A |
| Offline không có cache | “Chưa có dữ liệu offline”, không “Không có đơn hàng” |
| Background refresh | Best effort theo OS; không là nguồn sự thật UI |

**Một bài làm chưa đạt** nếu tăng `lastValidatedAt` khi lỗi mạng, gọi 304 là empty, xóa mọi order không có trong delta, chỉ dựa vào `cancel()` để chống response cũ hoặc lưu ETag chung cho A/B.

## 27. Sai lầm thường gặp và cách sửa

| Sai lầm | Hậu quả | Cách sửa |
| --- | --- | --- |
| “Có cache tức là luôn đúng” | Màn hiển thị trạng thái/quyền cũ | TTL + revalidation + authorization |
| Đọc HTTP rồi render, sau đó DB phát bản khác | UI nhấp nháy hai nguồn sự thật | UI quan sát local SSOT |
| Lỗi network → trả danh sách rỗng | User tưởng không có đơn | Giữ cache phù hợp, state Error/Stale |
| Không có cache → Empty chính thức | Nói sai dữ kiện | Phân biệt chưa sync và empty đã validate |
| Cache tuổi mới nhưng quyền đã revoke | Rò dữ liệu nhạy | Permission policy, reauth/deny |
| Ghi lastAttempt thành lastValidated | Cache lỗi vẫn fresh giả | Timestamp riêng, chỉ commit success |
| 304 → parse JSON body | Parse error hoặc xóa cache | Reuse matching snapshot và validate time |
| 304 nhưng DB đã mất | Empty giả, mất dữ liệu | GET lại không validator |
| Dùng chung ETag account A/B | Cross-account cache pollution | Key theo account/tenant/query |
| Xóa mọi row vắng trong delta | Mất dữ liệu còn hợp lệ | Chỉ xóa khi tombstone/contract |
| Full replace sau khi mới tải page 1 | Mất items ở trang khác | Snapshot completeness/membership |
| Cursor dùng lại sau đổi filter | Trộn response | Cursor scoped theo query |
| Kết quả rev7 về sau rev8 vẫn commit | Rollback data | Generation/revision guard trong transaction |
| Refresh khi mỗi recomposition | Network storm/pin hao | Event trigger + coalescing |
| “Mỗi 5 phút WorkManager sẽ chạy” | Sai quota/OS behavior | Best-effort, on-demand + local cache |
| Dùng wall clock không phòng nhảy lùi | Cache fresh sai | Detect anomaly/monotonic duration |
| Lưu outbox write chung LRU read cache | Mất thao tác user chưa gửi | Read cache và write outbox tách biệt |
| Cho cache nhạy xuất hiện trước reauth | Rò dữ liệu sau restore/logout | Privacy shell + account scope/policy |
| Tất cả HTTP lỗi đều fallback cache | 401/403 bị che | Phân loại auth/permission/network |
| Ghi DB data và ETag ở hai transaction | Partial commit, 304 sai | Atomic apply + metadata |

## 28. Checklist nghiệm thu và tài liệu tham khảo

### 28.1. Checklist cho repository và chính sách

- [ ] Mỗi màn được gán một read policy rõ: cache-first, network-first, SWR, network-only hoặc cache-only.
- [ ] Local DB/read model là nguồn hiển thị nhất quán; server còn là nguồn thẩm quyền về dữ liệu và quyền.
- [ ] UI phân biệt chưa tải/empty có xác minh/refreshing/stale/error/denied, không xóa content tùy tiện.
- [ ] TTL và lastValidatedAt có semantic rõ, có fake clock và xử lý đồng hồ nhảy.
- [ ] Trigger refresh theo event/lifecycle; không gọi mạng khi mỗi lần render.
- [ ] HTTP `ETag`/`If-None-Match`/`304` chỉ áp dụng khi có matching local representation.
- [ ] Dữ liệu và ETag/cursor/lastValidatedAt được commit atomic theo scope.
- [ ] Full snapshot, partial page, delta và tombstone có quy tắc xóa khác nhau.
- [ ] Query key bao gồm account/tenant/filter/sort/locale/environment khi ảnh hưởng response.
- [ ] Pagination có snapshot/cursor consistency và recovery khi token hết hạn.
- [ ] Có single-flight/generation/revision guard chống response đến sai thứ tự.
- [ ] Lỗi 401/403/permission revoked không bị che như lỗi offline thông thường.
- [ ] Dữ liệu nhạy có policy cho phép lưu và hiển thị offline; token không ở cache thường.
- [ ] WorkManager/BGTaskScheduler được dùng như best-effort refresh, không là đồng hồ chính xác.
- [ ] Read cache eviction không xóa write outbox; restore/migration invalidation metadata đúng.
- [ ] Có unit, DB transaction, Mock HTTP, device/lifecycle, authorization và accessibility tests.
- [ ] Có telemetry về freshness/error/request count mà không đưa PII/secret vào logs.
- [ ] Với KMP/Flutter/React Native, shared policy được kiểm chứng cùng adapter Room/Core Data/HTTP/native background lifecycle.

### 28.2. Câu hỏi tự kiểm tra

1. Local SSOT khác server authoritative source ở điểm nào?
2. Vì sao “có cache” không đồng nghĩa “được phép hiển thị”?
3. Cache-first khác SWR ở hành vi mạng và UX ra sao?
4. TTL 180 giây: tại mốc đúng 180 giây, cache còn fresh theo công thức của bài không?
5. `304` có body danh sách JSON mới để parse không?
6. Nếu DB bị clear nhưng ETag vẫn còn, xử lý 304 thế nào?
7. Vì sao delta không có đơn 74 **không** tự có nghĩa đơn 74 bị xóa?
8. Vì sao page 1 không là full snapshot để replace toàn bảng?
9. Hai request R1 rev7 và R2 rev8 về ngược thứ tự, DB nên giữ revision nào?
10. Vì sao không dùng token B/ETag B cho refresh cache A?
11. Nếu WorkManager không chạy trong 30 phút, UI offline-first nên làm gì?
12. Khi server trả 403 vì quyền xem đơn bị thu hồi, có được hiển thị cache rồi chỉ ghi “Refresh thất bại” không?

**Đáp án định hướng:** (1) local là nguồn hiển thị, server là nguồn xác nhận/quyền; (2) authorization/retention khác freshness; (3) SWR hiển thị cache rồi revalidate; (4) không, đã stale; (5) không; (6) GET lại không validator; (7) delta chỉ chứa thay đổi, xóa cần tombstone/contract; (8) chỉ có một phần dữ liệu; (9) rev8; (10) ranh giới principal/tenant; (11) hiển thị cache theo policy và trigger refresh khi được phép, không hứa đúng giờ; (12) không, phải xử lý denial.

### 28.3. Tài liệu nền tảng

- Android — [Offline-first data layer](https://developer.android.com/topic/architecture/data-layer/offline-first): local data source, sync, read/write strategies và consistency.
- Android — [Data layer](https://developer.android.com/topic/architecture/data-layer): repository và phân định data sources.
- Android — [Room](https://developer.android.com/training/data-storage/room): entity, DAO, Flow, database migration/transaction.
- Android — [Paging 3](https://developer.android.com/topic/libraries/architecture/paging/v3-overview): phân trang và cập nhật dữ liệu local/network theo thiết kế.
- Android — [RemoteMediator](https://developer.android.com/topic/libraries/architecture/paging/v3-network-db): phối hợp Paging, Room và network; remote keys cần scoped query.
- Android — [WorkManager](https://developer.android.com/develop/background-work/background-tasks/persistent): durable/background best-effort work, constraints và retry.
- Apple — [URLSession](https://developer.apple.com/documentation/foundation/urlsession): HTTP requests và conditional response handling.
- Apple — [Core Data](https://developer.apple.com/documentation/coredata): persisted read model, background context và merging.
- Apple — [Background Tasks](https://developer.apple.com/documentation/backgroundtasks): điều phối refresh theo chính sách OS, không bảo đảm giờ chạy.
- HTTP — [RFC 9110](https://www.rfc-editor.org/rfc/rfc9110): request/response semantics, validators, ETag, 304 và điều kiện.
- HTTP — [RFC 9111](https://www.rfc-editor.org/rfc/rfc9111): cache controls và freshness của HTTP caching.

**Kết luận:** thiết kế offline-first cho **đường đọc dữ liệu** không phải “luôn đưa cache lên màn hình” hay “cứ có mạng là tải lại”. Nó đòi hỏi **nguồn hiển thị nhất quán, chính sách độ mới có thể giải thích, conditional revalidation, cập nhật snapshot/delta có transaction, xử lý xóa và quyền truy cập, và cơ chế chống kết quả bất đồng bộ cũ ghi đè kết quả mới**. Khi những hợp đồng này được kiểm thử, Android/iOS có thể hiển thị dữ liệu hữu ích khi mất mạng mà vẫn trung thực về giới hạn độ mới và không đánh đổi an toàn dữ liệu người dùng.

