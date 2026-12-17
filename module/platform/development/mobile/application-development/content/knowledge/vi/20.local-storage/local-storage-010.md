# Thiết lập chính sách cache, dọn dẹp và giới hạn dung lượng

## Mục tiêu, phạm vi và tình huống thực tế

Ứng dụng **Kiểm Kê Nhanh** có cả phiên bản Android và iOS. Nhân viên có thể quét mã hàng, xem ảnh thumbnail, mở chi tiết phiếu, chụp ảnh bằng chứng, nhập số lượng khi mất mạng và đồng bộ về máy chủ khi có kết nối. Sau vài tuần sử dụng, nhóm phát hiện dung lượng của ứng dụng tăng rất nhanh: ảnh thu nhỏ được tải lại nhiều lần, file tạm xuất PDF không được xóa và một số tài khoản vẫn nhìn thấy ảnh cache từ người dùng đã đăng xuất.

Giải pháp không phải **“xóa mọi file cũ”**. Một số dữ liệu **có thể tạo lại**, nhưng ảnh gốc người dùng vừa chụp, phiếu đã lưu ngoại tuyến và hàng đợi outbox chưa gửi là dữ liệu nghiệp vụ **không được xóa**. Một chính sách cache tốt phải quy định rõ **được lưu gì, bao lâu, tối đa bao nhiêu, khi nào dọn, dọn theo thứ tự nào, và có quyền xóa dữ liệu nào**.

Bài thuộc chương **Lưu trữ cục bộ** của module **MOBILE_APPLICATION_DEVELOPMENT**. Phạm vi chung là thiết kế, kiểm thử và phát hành ứng dụng Android/iOS với SDK gốc, vòng đời, quyền truy cập, lưu trữ ngoại tuyến, tác vụ nền và quyết định dùng giải pháp đa nền tảng. Trọng tâm bài này là **thiết lập chính sách cache, dọn dẹp và giới hạn dung lượng**: không chỉ gọi API lưu/xóa, mà còn xây invariant, ngân sách dung lượng, cơ chế eviction, recovery và phép thử.

Sau bài học, bạn có thể:

- Phân biệt cache trong RAM, cache trên đĩa, HTTP cache, dữ liệu offline đã lưu và dữ liệu chỉ mang tính tạm thời.
- Thiết kế **cache admission**, **freshness/TTL**, **LRU**, **size quota**, **high/low watermark**, ưu tiên và ngoại lệ không được evict.
- Sử dụng cache APIs phổ biến: Android `LruCache`, `cacheDir`, OkHttp `Cache`; iOS `NSCache`, `Caches` directory và `URLCache`.
- Giải thích `Cache-Control`, `ETag`, `If-None-Match`, `304 Not Modified` và ranh giới áp dụng cho dữ liệu đã xác thực.
- Thiết kế cleanup an toàn khi app bị kill, dọn song song với tải file, chỉ còn ít dung lượng hoặc user đổi account.
- Đo hit/miss, memory/disk usage, eviction, cache stampede, băng thông và thời gian tái tạo.
- Đảm bảo cache bị xóa không làm mất phiếu, bản nháp, ảnh gốc chưa upload, token hay outbox; đồng thời không làm lộ dữ liệu tài khoản cũ.
- Viết ma trận kiểm thử và giải bài toán tính quota với những con số nhất quán.

## 1. Cache là một **hợp đồng dữ liệu có thể mất**

**Cache** lưu một bản sao hoặc kết quả trung gian để phục vụ thao tác nhanh hơn, giảm băng thông hoặc CPU. Theo hợp đồng đúng, dữ liệu trong cache **có thể bị loại bỏ** và ứng dụng vẫn phải có cách tải lại, tính lại hoặc hiển thị fallback hợp lý.

```text
Phiếu kiểm kê do nhân viên vừa bấm Lưu
    -> database bền vững (source of truth)
    -> KHÔNG phải cache, dù có thể đồng bộ với server sau

Ảnh gốc nhân viên vừa chụp và chưa upload
    -> tệp bền vững + metadata trong database
    -> KHÔNG phải cache

Thumbnail 160 x 160 tạo từ ảnh gốc
    -> cache (có thể resize lại)

HTTP response GET có Cache-Control cho phép lưu
    -> HTTP cache theo semantics của response

Refresh token OAuth/OIDC
    -> secure storage theo chính sách phiên
    -> KHÔNG phải cache có thể evict để tiết kiệm dung lượng
```

### 1.1. Cache miss là trạng thái bình thường, không phải lỗi

Khi cache không có dữ liệu, chương trình không được crash hoặc mặc định hiển thị “Không tìm thấy phiếu”. **Cache miss** chỉ nói rằng **lớp tăng tốc không có bản dùng được**.

Ví dụ một thumbnail:

1. Tìm trong memory cache.
2. Nếu miss, tìm trong disk cache và kiểm tra tính hợp lệ.
3. Nếu vẫn miss, đọc **ảnh gốc** và tạo thumbnail, hoặc gọi HTTP nếu ảnh gốc hợp pháp nằm ở server.
4. Ghi cache mới **nếu policy cho phép** rồi hiển thị kết quả.
5. Nếu nguồn không thể tiếp cận vì offline, dùng placeholder và thông điệp phù hợp; **không tự xóa ảnh gốc**.

### 1.2. Cache khác dữ liệu offline có giá trị độc lập

| Dữ liệu | Có thể xóa để dọn dung lượng? | Nguồn khôi phục | Trạng thái UI khi thiếu |
|---|---|---|---|
| Bitmap thumbnail đang hiển thị | Có | Ảnh gốc hoặc tải lại | Placeholder trong lúc dựng lại |
| Cached GET response của tài nguyên public | Có, theo policy | API khi có mạng | Loading/offline-stale khi được phép |
| Derived PDF preview có thể tạo lại | Có | Cơ sở dữ liệu và thuật toán xuất | Xuất lại |
| Phiếu đang ở trạng thái `PendingSync` | **Không** | Chưa chắc server có | Giữ dữ liệu và trạng thái chờ |
| Ảnh bằng chứng mới chụp, chưa upload | **Không** | Không có bản khác | Báo lỗi lưu nếu chưa persist |
| Outbox operation với idempotency key | **Không** | Không thể suy ra chắc chắn từ UI | Giữ thao tác chờ gửi |
| Refresh token | **Không dùng thuật toán cache để xóa** | Chỉ IdP/session policy | Luồng đăng nhập lại khi cần |

**Quy tắc an toàn số 1:** một cleanup job không được duyệt cả thư mục app và xóa file theo tuổi nếu trong đó có cả cache lẫn dữ liệu bền vững. Phải phân vùng **root directory, ownership và metadata** từ trước.

## 2. Năm nhóm cache thường có trong một ứng dụng di động

| Nhóm | Ví dụ | API/không gian | Đặc trưng |
|---|---|---|---|
| **Memory object cache** | Bitmap, kết quả layout/resize | Android `LruCache`; iOS `NSCache` | Rất nhanh, mất khi process chết; chịu áp lực RAM |
| **Disk content cache** | Thumbnail nén, ảnh tải lại được, file preview | Android `cacheDir`; iOS `Caches` | Có thể sống qua app restart nhưng OS/app được quyền dọn |
| **HTTP cache** | GET response với cache directives | OkHttp `Cache`; Foundation `URLCache` | Tuân theo semantics HTTP, freshness/validation |
| **Derived-data cache** | Thống kê đếm, ảnh đã xử lý, tìm kiếm index tạm | RAM, disk hoặc DB cache table | Phụ thuộc dữ liệu nguồn/revision |
| **Network/service-managed cache** | CDN/edge cache, server-side cache | Backend/CDN | Không phải dung lượng app; vẫn ảnh hưởng phiên bản dữ liệu và bảo mật |

Một ứng dụng có thể dùng **đa tầng**:

```mermaid
flowchart TD
    UI["UI cần thumbnail"] --> RAM{"Memory cache hit?"}
    RAM -->|"Có"| READY["Hiển thị thumbnail"]
    RAM -->|"Không"| DISK{"Disk cache hit + valid?"}
    DISK -->|"Có"| DECODE["Đọc/giải mã, vào RAM"]
    DISK -->|"Không"| SOURCE{"Nguồn ảnh hợp lệ?"}
    SOURCE -->|"Ảnh gốc local"| RESIZE["Resize và encode"]
    SOURCE -->|"Ảnh trên server"| NET["HTTP request phù hợp policy"]
    SOURCE -->|"Không có"| FALLBACK["Placeholder / offline message"]
    RESIZE --> ADMIT["Cache admission + quota"]
    NET --> ADMIT
    ADMIT --> DECODE
    DECODE --> READY
```

**Cache layer không nên quyết định người dùng được phép xem ảnh nào**. Trước khi phục vụ dữ liệu protected, UI/repository/session owner phải xác nhận đúng account/tenant và quyền xem theo offline policy; API backend vẫn là nơi có thẩm quyền với dữ liệu server.

### 2.1. Memory cache: tối ưu tốc độ nhưng không bền vững

Memory cache phù hợp cho dữ liệu nhỏ hoặc object tốn chi phí tái tạo như bitmap. Các điều kiện:

- Giới hạn theo **byte cost** thay vì chỉ đếm số đối tượng.
- Không giữ reference tới `Activity`, `ViewController` hoặc `View` trong entry lâu dài.
- Cho phép eviction bất cứ lúc nào.
- Khi hệ thống báo thiếu RAM, có thể giảm bộ nhớ cache theo chính sách.
- Nếu cùng object được giữ ở UI và cache, phải tính chi phí thực; một cache “24 MiB” không phải tổng RAM tuyệt đối của toàn app.

### 2.2. Disk cache: nhanh hơn tải lại nhưng phải có quota riêng

Disk cache phù hợp thumbnail nén, file media có thể tải lại hoặc nội dung tạo lại được. Nó cần:

- Một **root cache riêng**, không trộn vào thư mục ảnh gốc hoặc database nghiệp vụ.
- Format entry và version để có thể invalidate sau khi nâng cấp.
- Metadata như `sizeBytes`, `createdAt`, `lastAccessAt`, `expiresAt`, `accountScope`, `sourceVersion`.
- Cách tính dung lượng có kiểm chứng, bao gồm file chưa vào manifest, file tạm đang ghi và manifest bị hỏng.
- Cách cleanup an toàn nếu process chết giữa chừng.

### 2.3. HTTP cache: tuân theo server, không tự coi mọi GET là cacheable

HTTP response có thể có `Cache-Control`, `ETag`, `Vary`, `Age` và các header khác quyết định lưu, tái sử dụng hoặc xác nhận bản cũ. Chính sách phải tuân theo **semantics HTTP caching**, không dùng một TTL toàn app để override `no-store` và lưu dữ liệu protected trái quyền.

### 2.4. Derived cache trong database

Đôi khi cache là một bảng riêng trong database để dễ tìm theo key, ngày hết hạn và account scope. Nhưng một **bảng cache** vẫn phải có tên/policy để phân biệt với **bảng nguồn chân lý**. Không tạo một cron xóa mọi row `updatedAt < 30 days` khi row đó có thể là phiếu nghiệp vụ offline chưa sync.

### 2.5. Cache của SDK/thư viện và app tự quản

Thư viện tải ảnh, HTTP client hoặc map SDK có thể có **cache nội bộ**. Trước khi tạo thêm một disk cache lớn, phải biết các cache sẵn có đang dùng bao nhiêu dung lượng, có cùng nội dung trùng lặp không và chính sách dọn của chúng. Một quota do app tự khai báo cho thư mục `thumbnails/` **không tự giới hạn** cache nội bộ của OkHttp hoặc thư viện ảnh.

## 3. Tạo **cache policy** cho từng nhóm dữ liệu

Không có một thời gian lưu hoặc giới hạn MB phù hợp cho mọi đối tượng. Một policy nên định nghĩa đủ:

```text
CachePolicy:
    namespace             # thumbnail, preview, http-public, ...
    keySchemeVersion      # thay đổi cách tạo key thì invalidate đúng
    ownerScope            # global-public hoặc account/tenant/user
    eligibleData          # cache được lưu những gì
    admitCondition        # có nhận entry vào cache?
    maxEntryBytes
    totalQuotaBytes
    highWatermarkBytes    # bắt đầu trim
    lowWatermarkBytes     # dừng trim
    freshTTL
    stalePolicy           # có được hiện stale khi offline?
    evictionOrder         # expired -> LRU, hoặc quy tắc khác
    activeReadWritePolicy # không xóa file đang được đọc/ghi
    integrityCheck        # length, hash/revision nếu cần
    retentionPrivacy      # logout, account switch, server no-store
    recoveryPolicy        # rebuild index, orphan cleanup, crash
    metrics               # hit/miss, bytes, evicted, fetch latency
```

### 3.1. Policy mẫu của Kiểm Kê Nhanh

| Cache namespace | Nội dung | Freshness mẫu | Ngân sách mẫu | Eviction |
|---|---|---|---|---|
| `thumbs-v2` | Thumbnail đã nén, có ảnh gốc hoặc server source | 7 ngày hoặc đổi source revision | 96 MiB disk | Expired → LRU |
| `photo-preview-v1` | Preview lớn nhưng dựng lại được | 24 giờ | 32 MiB disk | Expired → LRU |
| `http-cache-v1` | HTTP responses **được server cho phép** | Theo response directives | 32 MiB disk | Do HTTP cache implementation quản lý |
| `thumbs-memory` | Bitmap đã decode | Không gắn bảo đảm disk TTL | 24 MiB RAM | Memory-pressure/LRU-like |
| `report-temp` | PDF preview tạo lại được | Đến khi hoàn tất/24 giờ | 24 MiB disk | Cleanup theo job + quota |

**Tất cả số liệu chỉ là giả định để học và phải được đo trên thiết bị đích.** Ngân sách này chưa gồm database, ảnh gốc, OS overhead, logs và thư viện khác. Đừng sao chép các số MB vào production mà không tính tổng dung lượng thực tế.

### 3.2. Cache admission: không phải file nào cũng đáng lưu

Trước khi ghi cache:

1. Dữ liệu có thật sự **tái tạo/tải lại được**?
2. Server và privacy policy có cho phép lưu không?
3. Entry có vượt `maxEntryBytes` không?
4. Key có bao gồm đủ **account, resource ID, biến thể kích cỡ, revision**?
5. File/source có đủ kích thước và integrity để xem là hoàn chỉnh?
6. Cache đã đủ chỗ không, và có thể dọn entry khác mà không đụng dữ liệu protected?
7. Có nên **bypass cache** để tránh file dùng một lần làm tràn toàn bộ cache?

Nếu một PDF preview 60 MiB xuất hiện trong namespace có quota 24 MiB, **bypass cache hoặc dùng workflow streaming/tệp tạm** phù hợp; không tự xóa mọi thumbnail để “cố cất một PDF”.

### 3.3. Cache key phải đầy đủ và không rò thông tin nhạy cảm

Một key chỉ dùng `formID` có thể sai khi cùng formID được tái sử dụng giữa tenants hoặc cần các kích thước khác nhau.

```text
Good logical cache key:
    namespace = thumbnails-v2
    accountScope = tenant-08:user-42
    resourceID = image-7b1
    size = 160x160
    transform = centerCrop
    revision = etag-r18

Bad key:
    image-7b1
```

Key logic có thể được **băm** thành tên file nội bộ để tránh path traversal và giảm lộ dữ liệu trong filesystem metadata. Không lấy `access_token`, `refresh_token` hoặc nguyên URL chứa secret làm filename. Một hash **không tự tạo quyền truy cập**; dữ liệu protected phải được cách ly theo account/tenant và security policy.

### 3.4. Freshness policy không đồng nghĩa quyền xem

Một entry chưa hết TTL vẫn có thể không được phép dùng nếu:

- Người dùng đã logout hoặc đổi account.
- Dữ liệu thuộc tenant khác.
- Server mới thu hồi quyền hoặc phát phiên bản khác và policy yêu cầu revalidation.
- Response có `Cache-Control: no-store`.
- Cache đã hỏng hoặc source revision không còn khớp.

**Tính tươi (freshness) là điều kiện về dữ liệu, không phải giấy phép bảo mật.**

## 4. TTL, expiration và stale-while-revalidate

**TTL (time to live)** mô tả khoảng thời gian một cache entry được xem là đủ mới theo chính sách. TTL khác retention: entry hết TTL có thể **vẫn còn trên disk nhưng không được dùng như bản fresh**; cleanup quyết định khi nào xóa bytes thật.

### 4.1. Fresh, stale, invalid và missing

```mermaid
stateDiagram-v2
    [*] --> Missing
    Missing --> Writing: Fetch hoặc derive source
    Writing --> Fresh: Commit entry thành công
    Writing --> Missing: I/O error/cancel, cleanup temp
    Fresh --> Stale: TTL hết hoặc revalidate cần thiết
    Fresh --> Invalid: Source revision/account scope thay đổi
    Stale --> Fresh: Revalidation 304/200 theo policy
    Stale --> Missing: Evicted
    Invalid --> Missing: Invalidate/xóa an toàn
    Fresh --> Missing: Evicted do quota
```

Một entry có thể `Fresh` về thời gian nhưng phải trở thành `Invalid` nếu source content thay đổi. Không dùng `expiresAt` như cơ chế bảo vệ duy nhất.

### 4.2. “Stale” được hiện khi nào?

| Trường hợp | Có thể hiển thị dữ liệu cũ? | Cần làm |
|---|---|---|
| Thumbnail public, nguồn tạm mất mạng | Thường có thể theo policy | Gắn trạng thái cũ nếu có ý nghĩa |
| Danh sách tồn kho cached, offline | Có thể nếu nghiệp vụ cho phép | Hiển thị “Cập nhật lần cuối” và không giả current |
| Giá/khuyến mãi cần tính đúng theo thời gian thực | Phụ thuộc nghiệp vụ | Có thể phải ẩn hành động giao dịch |
| Dữ liệu nhạy cảm sau logout | **Không** | Chặn quyền đọc, clear/isolate cache |
| Refresh token hết hạn | **Không xử lý như stale cache** | Session re-auth theo policy |
| Backend gửi `no-store` | Không tự lưu để hiển thị stale | Tôn trọng HTTP/security policy |

Với HTTP, `stale-while-revalidate` và `stale-if-error` là những directive có semantics cụ thể theo giao thức khi được hỗ trợ; **không tự áp dụng vô hạn** cho mọi response. Với **app-level cache** riêng, nếu cho phép stale, phải ghi rõ tuổi tối đa và hạn chế hành động nghiệp vụ khi dữ liệu không còn được xác nhận.

### 4.3. Đồng hồ và thời điểm hết hạn

Trên thiết bị, user có thể đổi giờ hoặc đồng hồ hệ thống được đồng bộ lại. Nếu dùng thời điểm `Date`/`System.currentTimeMillis()` để persist `expiresAt`, phải chấp nhận và xử lý clock skew; không biến TTL thành cơ chế an ninh.

- **In-memory TTL** có thể đo bằng monotonic time để tránh nhảy giờ trong một process.
- **Disk TTL** cần timestamp bền vững hoặc revision và recovery policy khi đồng hồ bị chỉnh.
- **HTTP freshness** dùng semantics `Date`, `Age`, `max-age` và metadata của HTTP cache, không tự dùng `responseReceivedAt + 7 days` cho tất cả API.
- Nếu timestamp metadata vô lý hoặc hỏng, ưu tiên **cache miss/revalidate**, không âm thầm giữ entry vô hạn.

## 5. Giới hạn dung lượng: quota, watermark và ưu tiên

Một quota phải có **đơn vị rõ ràng**:

- `KiB = 1024 bytes`.
- `MiB = 1024 KiB = 1.048.576 bytes`.
- `MB = 1.000.000 bytes`.

Không ghi “100 MB” trong yêu cầu nhưng code tính `100 * 1024 * 1024` mà không làm rõ đơn vị. Cũng đừng tính tổng disk cache từ `NSData.length` của bitmap đã decode mà quên bytes file thực.

### 5.1. Hard limit, soft limit và watermark

| Tham số | Mục đích | Ví dụ |
|---|---|---|
| `maxEntryBytes` | Không đưa một object quá lớn vào cache | 6 MiB |
| `quotaBytes` | Ngân sách tổng cho namespace | 128 MiB |
| `highWatermarkBytes` | Bắt đầu dọn khi sử dụng vượt mức này | 115 MiB |
| `lowWatermarkBytes` | Mục tiêu dừng dọn để tránh dọn liên tục | 90 MiB |
| `freeDiskReserveBytes` | Không chiếm hết dung lượng còn trống của máy | Theo thiết bị/chính sách |

Trong thực tế `quota` của app-level disk cache có thể là **soft limit** trong lúc file mới đang được ghi. Nếu cần bảo đảm không vượt ngưỡng tuyệt đối, phải có **admission/reservation trước khi ghi**, đồng bộ nhiều writers và tính cả file tạm/metadata. **Một cleanup job chạy sau khi ghi không bảo đảm hard limit tức thì.**

### 5.2. Ví dụ tính dung lượng có kiểm chứng

Giả sử disk cache có các nhóm **đều có thể tái tạo**:

| Nhóm | Số file | Kích thước trung bình | Tổng |
|---|---:|---:|---:|
| Thumbnail | 1.000 | 96 KiB | 96.000 KiB = **93,75 MiB** |
| Preview ảnh | 200 | 128 KiB | 25.600 KiB = **25 MiB** |
| PDF preview tạm | 8 | 4 MiB | **32 MiB** |
| **Tổng** | | | **150,75 MiB** |

Cho một namespace tổng hợp có **quota 128 MiB**, high watermark **115 MiB**, low watermark **90 MiB**, hiện tại **150,75 MiB**:

```text
Bytes to evict để về low watermark:
    150,75 - 90 = 60,75 MiB

Không phải chỉ:
    150,75 - 128 = 22,75 MiB

Lý do: high/low watermark giúp tránh việc
vừa evict vài MiB xong lại lập tức phải evict.
```

Đây là **bài toán giả định**, không mô tả quota của hệ điều hành. Nếu có một số file không được phép xóa do đang đọc/ghi, phải **bỏ qua chúng**, dọn phần eligible khác hoặc từ chối admission; không cưỡng ép xóa file đang dùng chỉ để chạm đúng low watermark.

### 5.3. Bao nhiêu ngân sách là phù hợp?

Phụ thuộc:

- Thiết bị RAM/storage thấp hay cao, free space thực tế.
- Số nội dung cần xem khi offline.
- Dung lượng trung bình của thumbnail/preview và chi phí tạo lại.
- Băng thông, dữ liệu di động, thời gian request, pin và tình hình mạng.
- Chính sách quyền riêng tư và dữ liệu có được cache hay không.
- Có bao nhiêu SDK cùng giữ cache trong một app.

**Không tự suy từ RAM tổng của máy ra quota disk**: cache RAM, cache file và database dùng các tài nguyên khác nhau. Có thể đặt budget theo thiết bị và điều chỉnh qua telemetry đã được làm sạch thông tin nhạy cảm, nhưng cần giới hạn trên và không ảnh hưởng dữ liệu nghiệp vụ.

### 5.4. Vì sao cần high–low watermark?

Nếu cứ khi vượt quota 1 KiB thì dọn 1 KiB, app có thể lặp chu kỳ **ghi → dọn → ghi → dọn**, gây I/O, pin và mất hit rate. Dọn từ high xuống low tạo **khoảng đệm** trước khi lần dọn tiếp theo cần chạy.

Quy tắc minh họa:

```text
if usedBytes <= highWatermark:
    chỉ xóa expired theo lịch nhẹ hoặc khi cần privacy
else:
    xóa expired trước (trừ entry đang hoạt động)
    tiếp theo xóa LRU eligible
    dừng khi usedBytes <= lowWatermark
```

Không xóa `pinned` entry được đánh dấu **chỉ để giữ tốc độ** vô hạn; việc `pinned` phải là ngoại lệ có thời hạn và có quota riêng. Nếu thực sự không thể xóa dữ liệu, hãy **chuyển nó sang persistence store** thay vì ngụy trang dưới tên cache.

## 6. Chọn thuật toán eviction theo chi phí thực

**Eviction** là quyết định loại một entry khỏi cache khi hết hạn, đổi phiên bản, vi phạm policy hoặc cần giải phóng dung lượng.

### 6.1. Những thuật toán thường gặp

| Thuật toán | Nguyên lý | Thích hợp | Rủi ro |
|---|---|---|---|
| **LRU** (Least Recently Used) | Xóa item ít được truy cập gần đây | Thumbnail, ảnh xem lại | Scan một lần nhiều item có thể đẩy item thực sự hữu ích ra |
| **LFU** (Least Frequently Used) | Ưu tiên giữ item hay được dùng | Cache có “hot set” ổn định | Tốn metadata, item từng hot có thể bị giữ quá lâu |
| **FIFO** | Xóa item vào cache sớm nhất | Cache đơn giản, chi phí cập nhật access thấp | Không phản ánh mức sử dụng thật |
| **TTL-first** | Xóa item đã hết hạn trước | HTTP-derived app cache, dữ liệu có giới hạn freshness | Chỉ TTL không kiểm soát được quota trước khi hết hạn |
| **Size-aware** | Cân bằng chi phí file lớn với lợi ích truy cập | Cache có ảnh/PDF nhiều kích cỡ | Có thể evict file đắt để tạo lại nếu chỉ xét kích thước |
| **Priority + LRU** | Ưu tiên nhóm dữ liệu, rồi chọn LRU | Cache gồm nhiều loại | “Priority cao” không được vô hạn |

Không có eviction algorithm tối ưu cho mọi workload. Chọn bằng số liệu **hit rate**, bytes đọc/ghi, độ trễ tái tạo và thời gian người dùng thực sự cần tài nguyên, không chỉ số entry.

### 6.2. LRU theo bytes khác LRU theo số mục

Giả sử cache 6 MiB có:

```text
A = 4 MiB, vừa dùng hôm qua
B = 1 MiB, dùng hôm kia
C = 1 MiB, dùng tuần trước
New D = 3 MiB
```

Nếu đưa D vào cache, usage = **9 MiB**. Để về 6 MiB, cần xóa ít nhất **3 MiB**; evict C và B (2 MiB) vẫn chưa đủ, phải cân nhắc A hoặc **không admit D**. Với workload này, lưu D có thể khiến cache mất ba ảnh đã từng hữu ích. Một chính sách `maxEntryBytes` hoặc admission score ngăn việc một object to chiếm toàn bộ cache.

### 6.3. TTL-first nhưng không xóa dữ liệu đang dùng

Một thứ tự hợp lý cho disk cache tự quản:

1. **Invalidate** entries vi phạm account scope, key schema hoặc nguồn đã thay đổi.
2. Xóa **file .partial** bị bỏ dở sau khoảng grace period an toàn.
3. Xóa **expired entries** không còn reader/writer hoạt động.
4. Nếu usage vẫn cao, xóa **LRU eligible** cho đến low watermark.
5. Nếu vẫn không đủ, **từ chối ghi cache mới** thay vì xóa dữ liệu nghiệp vụ hoặc file đang dùng.

**Không xóa file đang đọc/ghi**: trên một số OS việc unlink vẫn cho phép file descriptor cũ tiếp tục đọc, nhưng tài nguyên có thể mất khỏi path và metadata đổi trong lúc UI hoặc worker khác đang dùng. Cần ownership, lease/reference count hoặc phối hợp bằng một cache coordinator, không dựa vào may mắn của filesystem.

### 6.4. Cache stampede và request đồng thời

Nếu 15 ô danh sách cùng miss một thumbnail, không nên khởi động 15 HTTP requests giống hệt nhau. Có thể dùng **single-flight/in-flight request deduplication** để cùng chờ một fetch:

```text
Request A for key K: cache miss -> start fetch(K)
Request B for key K: cache miss -> join inFlight(K)
Request C for key K: cache miss -> join inFlight(K)

Fetch(K) returns:
    verify response and account scope
    safely write one cache entry
    deliver result to A/B/C as allowed
```

Trong thiết kế này, **một caller cancel** không nhất thiết được hủy fetch chung khi các caller khác vẫn cần. Định nghĩa số subscribers/owner, cleanup khi tất cả rời đi và đừng tạo unstructured tasks không có giới hạn. Một entry kết quả thuộc account A **không được** gộp request của account B chỉ vì URL path giống nhau.

## 7. Android: memory cache bằng LruCache

Android có `android.util.LruCache<K, V>`, phù hợp để giữ số lượng object có giới hạn trong RAM. Cần override `sizeOf()` để cost theo **KB/bytes** thay vì mặc định đếm mỗi object là 1.

### 7.1. Ví dụ thumbnail bitmap

```kotlin
import android.graphics.Bitmap
import android.util.LruCache

class BitmapThumbnailCache(maxKilobytes: Int) {
    init {
        require(maxKilobytes > 0)
    }

    private val cache = object : LruCache<String, Bitmap>(
        maxKilobytes
    ) {
        override fun sizeOf(key: String, value: Bitmap): Int {
            // LruCache limit được tính bằng KiB.
            return maxOf(1, (value.byteCount + 1023) / 1024)
        }
    }

    fun find(key: String): Bitmap? = cache.get(key)

    fun insert(key: String, bitmap: Bitmap) {
        cache.put(key, bitmap)
    }

    fun clearAll() {
        cache.evictAll()
    }

    fun trimTo(maxKilobytes: Int) {
        cache.trimToSize(maxKilobytes.coerceAtLeast(0))
    }

    fun currentKilobytes(): Int = cache.size()
}
```

**Lưu ý:**

- `Bitmap.byteCount` là kích thước bitmap theo dữ liệu pixel, **không phải kích thước JPEG/PNG nén trên disk**.
- Một bitmap có thể có chi phí bộ nhớ khác nhau tùy `Bitmap.Config`, allocation và cách image loader xử lý.
- Mẫu không xử lý metadata account/permission: caller phải xây **key theo account + image ID + transform + revision** và clear/isolate khi logout.
- Bitmap là dữ liệu tái tạo được: **không** cất bản ảnh gốc chưa upload chỉ trong `LruCache`.
- `maxKilobytes` là ngân sách cache, không phải giới hạn RAM toàn ứng dụng.

### 7.2. Xử lý memory pressure

Android có callback liên quan quản lý bộ nhớ; app có thể yêu cầu cache tự thu nhỏ tùy mức áp lực và loại asset:

```kotlin
import android.content.ComponentCallbacks2

fun respondToMemoryPressure(
    cache: BitmapThumbnailCache,
    level: Int,
    originalBudgetKiB: Int
) {
    if (level >= ComponentCallbacks2.TRIM_MEMORY_RUNNING_LOW) {
        cache.trimTo(originalBudgetKiB / 2)
    }
    if (level >= ComponentCallbacks2.TRIM_MEMORY_RUNNING_CRITICAL) {
        cache.clearAll()
    }
}
```

Ví dụ nhằm diễn đạt **chính sách giảm cache**, không phải một listener hoàn chỉnh; nơi đăng ký callback và hằng số nên đối chiếu tài liệu Android theo API level/target SDK. Trên những Android phiên bản mới, mức tín hiệu memory pressure và API callback có thay đổi theo platform. Không giả định callback nào **luôn** được gọi trước process death. Cache mất khi process bị kill là chuyện bình thường; app phải dựng lại màn hình từ dữ liệu gốc/repository.

### 7.3. Tránh giữ Activity trong entry

Anti-pattern:

```kotlin
// KHÔNG nên: cache giữ tham chiếu tới View/Activity.
data class BadEntry(
    val activity: android.app.Activity,
    val bitmap: Bitmap
)
```

Nếu cache có owner dài hơn Activity, entry có thể giữ Activity đã bị hủy. Hãy cache **value/data có thể tái tạo** và giữ owner ở Application/repository scope hợp lý, không giữ View, Context của màn hình hoặc listener UI không cần thiết.

## 8. Android: disk cache bằng cacheDir và metadata

`context.cacheDir` chứa dữ liệu cache riêng của ứng dụng. Không cần xin quyền đọc bộ nhớ toàn thiết bị để quản lý các file của chính app trong internal cache directory. Nhưng **hệ thống có thể xóa chúng** khi cần; app cũng phải thực hiện quota/cleanup của mình, không mặc định OS sẽ dọn đúng dung lượng đã yêu cầu.

### 8.1. Tổ chức thư mục an toàn

```text
context.cacheDir/
    thumbnails-v3/
        9cb1bd26-...-5ba3.bin
        7a8f2c14-...-75ce.bin
        .staging/
    previews-v1/
        ...
    http-client-v2/
        ... (để OkHttp quản lý)

context.filesDir/
    attachments-original/
        photo-2084.jpg   <-- KHÔNG thuộc cleanup cache
```

Tách root cho từng namespace giúp không đụng nhầm file bền vững. **Không thao tác xóa recursive với đường dẫn tạo từ input bên ngoài**; root phải là đường dẫn app sở hữu, đã được resolve và kiểm chứng.

### 8.2. Metadata catalog

Mỗi file disk cache nên có metadata:

```kotlin
data class DiskCacheRecord(
    val key: String,
    val fileName: String,
    val sizeBytes: Long,
    val expiresAtEpochMillis: Long,
    val lastAccessAtEpochMillis: Long,
    val inUse: Boolean
)
```

Trong sản phẩm, metadata có thể nằm trong một **cache-only database table** hoặc manifest được bảo vệ trước ghi dở. Cần tránh một object `inUse` chỉ trong RAM trở thành khóa cứng sau process death; có thể dùng lease timeout, active reader count trong coordinator hoặc quy trình startup reconciliation. **Catalog có thể mất**: app phải rebuild/bỏ cache và tải lại được.

### 8.3. Thuật toán dọn theo expired rồi LRU

Ví dụ sau thể hiện một **disk cache pruner có đơn vị byte rõ ràng**. Nó chỉ được chạy trên **cache root chuyên biệt** và một catalog mà tất cả writers/readers cùng tuân thủ quyền sở hữu.

```kotlin
import java.io.File
import java.util.UUID
import kotlinx.coroutines.sync.Mutex
import kotlinx.coroutines.sync.withLock

interface DiskCacheCatalog {
    suspend fun allRecords(): List<DiskCacheRecord>
    suspend fun removeRecord(key: String)
}

data class TrimReport(
    val evictedEntries: Int,
    val estimatedRemainingBytes: Long
)

class DiskCachePruner(
    private val root: File,
    private val catalog: DiskCacheCatalog,
    private val highWatermarkBytes: Long,
    private val lowWatermarkBytes: Long
) {
    init {
        require(lowWatermarkBytes >= 0)
        require(highWatermarkBytes > lowWatermarkBytes)
    }

    private val mutex = Mutex()

    suspend fun trim(nowEpochMillis: Long): TrimReport =
        mutex.withLock {
            val entries = catalog.allRecords()
            var remaining = entries.sumOf {
                it.sizeBytes.coerceAtLeast(0L)
            }
            val pressured = remaining > highWatermarkBytes

            val candidates = entries
                .filter { !it.inUse && it.sizeBytes >= 0 }
                .sortedWith(
                    compareBy<DiskCacheRecord> {
                        it.expiresAtEpochMillis > nowEpochMillis
                    }.thenBy { it.lastAccessAtEpochMillis }
                )

            var deletedCount = 0
            for (entry in candidates) {
                val expired =
                    entry.expiresAtEpochMillis <= nowEpochMillis
                val overTarget =
                    pressured && remaining > lowWatermarkBytes

                if (!expired && !overTarget) break

                val file = safeFile(entry.fileName) ?: continue
                if (file.exists() && !file.delete()) {
                    // Không xóa catalog khi xóa file thất bại.
                    continue
                }
                // Nếu file đã bị OS dọn, bỏ metadata stale.
                catalog.removeRecord(entry.key)
                remaining = (remaining - entry.sizeBytes)
                    .coerceAtLeast(0L)
                deletedCount++
            }
            TrimReport(deletedCount, remaining)
        }

    private fun safeFile(fileName: String): File? {
        if (!fileName.endsWith(".bin")) return null
        val id = fileName.removeSuffix(".bin")
        val uuid = runCatching {
            UUID.fromString(id)
        }.getOrNull() ?: return null
        if (uuid.toString() + ".bin" != fileName) return null

        val canonicalRoot = root.canonicalFile
        val target = File(canonicalRoot, fileName).canonicalFile
        return if (target.parentFile == canonicalRoot) {
            target
        } else {
            null
        }
    }
}
```

**Giới hạn nghiêm ngặt của ví dụ:**

1. `Mutex` này chỉ bảo vệ **các lần gọi `trim()` trên cùng instance**. Writer/reader cũng phải dùng **cùng cache coordinator hoặc leases**, nếu không file có thể bị xóa đúng lúc đang dùng.
2. `inUse` trong catalog chỉ phản ánh một snapshot. Multi-process hoặc các writers ngoài coordinator cần file lock/transaction/lease policy khác.
3. `sizeBytes` là **ước tính từ catalog**; phải xử lý metadata sai, file phát sinh không được ghi catalog, symlink và size overflow trong một tiến trình reconciliation riêng.
4. File được xóa trước metadata; crash giữa hai bước có thể để lại **metadata trỏ file không tồn tại**, nên đọc lại phải xử lý cache miss và startup job dọn catalog.
5. Entry đang đọc, đang download hoặc đang được upload/giải mã **không được xóa** khi trimmer chạy. File có tên không hợp lệ phải được đưa vào đường xử lý quarantine/recovery, không tự xóa ngoài root.
6. Trình tự xóa nhiều entries không phải filesystem/database transaction. Một lần dọn có thể dừng sớm do permission/disk errors; tính lại usage từ disk khi cần.
7. `DiskCacheCatalog` là interface giả định, cần implementation dùng Room/SQLite hoặc manifest có transaction và test tương ứng.
8. Đoạn code không trực tiếp thực thi **hard admission limit** trước khi ghi; nếu cần ràng buộc tuyệt đối, phải reserve bytes và phối hợp tất cả writers.

### 8.4. Ghi cache entry qua staging và atomic replace

Không để UI đọc file mới ghi được 40% rồi coi là thumbnail hợp lệ. Một pipeline ghi:

```text
1. Kiểm tra data là cacheable và đủ account/namespace scope.
2. Reserve ngân sách nếu policy yêu cầu.
3. Tạo tên nội bộ UUID, ghi file tạm trong .staging.
4. Stream bytes, giới hạn maxEntryBytes trong lúc ghi.
5. Verify length/content/hash/revision nếu contract yêu cầu.
6. Flush/close file tạm; đặt vào cùng filesystem với đích.
7. Đổi tên/move file theo semantics atomic được hỗ trợ.
8. Commit metadata READY và size trong cache catalog.
9. Trả result; release reservation/lease.

Nếu bị cancel/crash:
    file .staging quá cũ -> dọn có grace period
    file READY thiếu metadata -> orphan cleanup/rebuild
    metadata có nhưng file mất -> cache miss + catalog repair
```

**Đặt tên UUID/hash được kiểm soát** và validate source. Không dùng `URL.path` hoặc tên người dùng gửi làm file name; tránh traversal, symlinks và ghi đè file ngoài root. Atomic rename cũng **không đồng nghĩa** một transaction atomically cập nhật cả metadata DB.

### 8.5. Khi nào dọn?

| Trigger | Nên làm gì |
|---|---|
| App khởi động | Reconcile nhẹ các file quá hạn, file tạm mồ côi; không scan hàng triệu file trên main thread |
| Sau cache write | Kiểm tra quota; schedule trim có debounce |
| Khi storage free space thấp | Tăng ưu tiên dọn cache eligible; giảm admission |
| Theo lịch bảo trì | Xóa expired, orphan files, tổng hợp metrics |
| Người dùng bấm “Xóa bộ nhớ đệm” | Xóa **cache namespaces** được cho phép; giữ data bền vững |
| Logout/đổi account | Purge hoặc cô lập cache protected của account cũ theo policy |
| Nâng cấp cache key/file format | Invalidate version cũ theo đường phục hồi |
| Nhiều downloads cùng lúc | Throttle/lease/reserve; không dọn file đang ghi |

Tác vụ dọn có thể chạy theo app lifecycle hoặc scheduler phù hợp, nhưng **không có bảo đảm sẽ được gọi trước khi OS kill process**. Thiết kế cache phải luôn chịu được startup lần sau trong trạng thái không hoàn chỉnh.

## 9. Android: HTTP cache bằng OkHttp

OkHttp có `Cache` cho các response phù hợp semantics HTTP. Kích thước được cấu hình theo **byte**, cache root nên tách khỏi thumbnail app cache.

```kotlin
import android.content.Context
import java.io.File
import okhttp3.Cache
import okhttp3.OkHttpClient

fun createHttpClient(context: Context): OkHttpClient {
    val cacheRoot = File(
        context.applicationContext.cacheDir,
        "http-cache-v2"
    )
    val cache = Cache(cacheRoot, 32L * 1024 * 1024)
    return OkHttpClient.Builder()
        .cache(cache)
        .build()
}
```

**Quan trọng:**

- Dùng một HTTP client/cache owner phù hợp với application scope; **không mở hai `Cache` instances độc lập cùng thư mục**.
- Kích thước trên là ngân sách **HTTP cache riêng**, không giới hạn `thumbnails-v3` hay database.
- Tôn trọng `Cache-Control: no-store` và auth/security policy từ server.
- Không viết một interceptor “mọi request offline được `max-stale=30 days`” cho tài nguyên nhạy cảm mà không có phê duyệt nghiệp vụ.
- Khi logout, thiết kế **purge/isolation** cho responses có account-specific data. Ví dụ `cache.evictAll()` ở owner thích hợp có thể xóa toàn bộ HTTP cache đang quản lý; cần phối hợp các request đang chạy và lỗi I/O.
- Nếu server không cho lưu hoặc chỉ có POST responses không cacheable, một `Cache` được cấu hình **không tự tạo offline-first**.

### 9.1. HTTP response 304 không chứa bản dữ liệu mới

Ví dụ:

```http
HTTP/1.1 200 OK
Cache-Control: private, max-age=60
ETag: "inventory-r27"
Content-Type: application/json

{"items":[]}
```

Khi cần xác nhận bản cache:

```http
GET /v1/forms HTTP/1.1
Host: api.example.com
If-None-Match: "inventory-r27"
```

Server có thể trả:

```http
HTTP/1.1 304 Not Modified
ETag: "inventory-r27"
```

`304` có thể giúp HTTP cache **revalidate** bản cũ; bản representation phải tồn tại và hợp lệ. Với OkHttp, để client triển khai HTTP cache/conditional requests chuẩn, ưu tiên chính sách giao thức và API stack thay vì tự parse `304` rồi `JSONDecoder` trên body rỗng. Nếu cache miss nhưng vẫn gửi conditional request do lỗi app-level metadata, phải fetch lại **không điều kiện** theo chính sách.

### 9.2. Retrofit không tự thay semantics HTTP cache

Retrofit thường dùng OkHttp dưới tầng network. Dù endpoint khai báo `suspend fun listForms(): Response<T>`, cách response được cache phụ thuộc headers/policy của HTTP client và server. **Room database không tự được cập nhật** chỉ vì OkHttp cache hit; repository phải giải mã/mapping và lưu snapshot cục bộ nếu sản phẩm cần offline database.

## 10. iOS: NSCache cho RAM và URLCache cho HTTP

### 10.1. NSCache không phải nơi giữ bản duy nhất

`NSCache` thích hợp giữ object đã tính/giải mã với khả năng bị evict khi app hoặc hệ thống cần tài nguyên. Chi phí phần tử có thể được truyền qua `cost`; tổng chi phí chỉ là **gợi ý**, không phải bảo đảm cứng về RAM.

```swift
import Foundation

final class EncodedThumbnailMemoryCache {
    private let storage = NSCache<NSString, NSData>()

    init(limitBytes: Int = 16 * 1024 * 1024) {
        precondition(limitBytes > 0)
        storage.totalCostLimit = limitBytes
    }

    func read(key: String) -> Data? {
        guard let data = storage.object(
            forKey: key as NSString
        ) else { return nil }
        return data as Data
    }

    func insert(_ data: Data, key: String) {
        storage.setObject(
            data as NSData,
            forKey: key as NSString,
            cost: data.count
        )
    }

    func remove(key: String) {
        storage.removeObject(forKey: key as NSString)
    }

    func clearAll() {
        storage.removeAllObjects()
    }
}
```

Ví dụ cache **bytes nén** (JPEG/PNG), không phải bitmap đã decode. Nếu cache `UIImage` hoặc `CGImage`, chi phí RAM cần tính **pixel buffer/decode allocation** thay vì `data.count`. **Không có guarantee hit** ngay cả khi vừa insert; code sử dụng phải xử lý `nil`.

### 10.2. URLCache và URLSessionConfiguration

```swift
import Foundation

struct InventoryHTTPClientFactory {
    static func create() -> (URLSession, URLCache) {
        let cache = URLCache(
            memoryCapacity: 8 * 1024 * 1024,
            diskCapacity: 32 * 1024 * 1024,
            diskPath: "inventory-http-cache-v2"
        )

        let configuration = URLSessionConfiguration.default
        configuration.urlCache = cache
        configuration.requestCachePolicy = .useProtocolCachePolicy

        let session = URLSession(configuration: configuration)
        return (session, cache)
    }
}
```

Điều này tạo HTTP cache có owner rõ cho `URLSession` đó. Cần:

- Tôn trọng policy từ server, không tự cache response nhạy cảm chỉ vì client có `URLCache`.
- Dùng session/cache đủ lâu để tái sử dụng kết nối và dữ liệu, **không tạo một session mỗi lần SwiftUI `body` chạy**.
- Khi logout/đổi account, **kiểm soát cache namespace và dữ liệu protected**; `removeAllCachedResponses()` có thể xóa responses của chính cache owner, nhưng phải phối hợp với session/request đang hoạt động và các cache khác của app.
- Đừng nhầm `URLCache` với hệ thống upload/background download hoặc local database.
- `diskCapacity` và cách evict do Foundation quản lý; **không thao tác xóa từng file nội bộ của URLCache bằng FileManager**.

Nếu API dùng OIDC/OAuth hoặc bearer token, phải xem response headers và chính sách account isolation trước khi dùng cache trong session chung. Với một app yêu cầu bảo vệ cao, có thể chọn không disk-cache protected API responses, hoặc xây app-level encrypted offline store theo policy riêng; **HTTP cache không phải secure storage**.

### 10.3. Caches directory và file preview tự quản

```swift
import Foundation

enum ThumbnailDirectoryError: Error {
    case cachesDirectoryUnavailable
}

func thumbnailDiskCacheRoot() throws -> URL {
    guard let caches = FileManager.default.urls(
        for: .cachesDirectory,
        in: .userDomainMask
    ).first else {
        throw ThumbnailDirectoryError.cachesDirectoryUnavailable
    }

    let root = caches.appendingPathComponent(
        "thumbnail-cache-v3",
        isDirectory: true
    )
    try FileManager.default.createDirectory(
        at: root,
        withIntermediateDirectories: true
    )
    return root
}
```

`Caches` là nơi phù hợp với **tệp có thể tái tạo**. File người dùng vừa chụp và chưa upload nên được giữ ở vị trí bền vững như Application Support/Documents tùy mục đích, không chỉ trong `Caches`. Không hard-code container path: iOS có thể thay root URL sau reinstall/restore hoặc thay môi trường.

### 10.4. Swift: tách thuật toán chọn entry cần dọn khỏi I/O

Một hàm thuần có thể **lập kế hoạch** eviction và dễ test. Sau khi plan, cache coordinator mới thực hiện xóa bytes/file/metadata có kiểm tra race.

```swift
import Foundation

struct EvictionCandidate {
    let key: String
    let byteCount: Int64
    let lastAccessAt: Date
    let expiresAt: Date
    let isInUse: Bool
}

struct EvictionPlan {
    let keysToRemove: [String]
    let estimatedRemainingBytes: Int64
}

func planDiskCacheEviction(
    entries: [EvictionCandidate],
    now: Date,
    highWatermark: Int64,
    lowWatermark: Int64
) -> EvictionPlan {
    precondition(lowWatermark >= 0)
    precondition(highWatermark > lowWatermark)
    precondition(entries.allSatisfy { $0.byteCount >= 0 })

    var remaining = entries.reduce(Int64(0)) {
        $0 + $1.byteCount
    }
    let pressured = remaining > highWatermark

    let eligible = entries.filter { !$0.isInUse }.sorted {
        let leftExpired = $0.expiresAt <= now
        let rightExpired = $1.expiresAt <= now
        if leftExpired != rightExpired { return leftExpired }
        return $0.lastAccessAt < $1.lastAccessAt
    }

    var toRemove: [String] = []
    for entry in eligible {
        let expired = entry.expiresAt <= now
        let needSpace = pressured && remaining > lowWatermark
        guard expired || needSpace else { break }

        toRemove.append(entry.key)
        remaining -= entry.byteCount
    }
    return EvictionPlan(
        keysToRemove: toRemove,
        estimatedRemainingBytes: remaining
    )
}
```

**Điều kiện của ví dụ:** một catalog đã xác minh kích thước entries, không có overflow cộng `Int64` và snapshot có owner. Hàm **không thực hiện FileManager.delete** và không bảo đảm các entry còn eligible lúc thực thi; coordinator phải **revalidate** key, account, current leases, file path và manifest trước khi xóa. Trong production, cùng một cache entry có thể đổi `lastAccessAt` giữa planning và deletion; dùng lock/actor/transaction phù hợp để tránh xóa sai.

### 10.5. Swift: kiểm thử thuật toán bằng dữ liệu cố định

```swift
import XCTest
import Foundation

final class CacheEvictionPlannerTests: XCTestCase {
    func testEvictsExpiredThenOldestUntilLowWatermark() {
        let now = Date(timeIntervalSince1970: 2_000_000_000)
        let hour: TimeInterval = 3_600

        let entries = [
            EvictionCandidate(
                key: "A",
                byteCount: 40,
                lastAccessAt: now.addingTimeInterval(-3 * hour),
                expiresAt: now.addingTimeInterval(-hour),
                isInUse: false
            ),
            EvictionCandidate(
                key: "B",
                byteCount: 40,
                lastAccessAt: now.addingTimeInterval(-2 * hour),
                expiresAt: now.addingTimeInterval(hour),
                isInUse: false
            ),
            EvictionCandidate(
                key: "C",
                byteCount: 40,
                lastAccessAt: now.addingTimeInterval(-hour),
                expiresAt: now.addingTimeInterval(hour),
                isInUse: false
            )
        ]

        let plan = planDiskCacheEviction(
            entries: entries,
            now: now,
            highWatermark: 100,
            lowWatermark: 70
        )

        // Tổng 120 -> expired A (80) -> LRU B (40 <= 70).
        XCTAssertEqual(plan.keysToRemove, ["A", "B"])
        XCTAssertEqual(plan.estimatedRemainingBytes, 40)
    }
}
```

Đây là test **đơn vị byte giả định** để kiểm tra thứ tự, không phải quota MiB thực. Vì các entries có cost 40, sau xóa A còn 80 > low 70 nên phải xóa B: remaining **40**. Bộ test cần mở rộng cho expiration khi **không chịu áp lực**, file đang dùng, entry quá lớn, metadata hỏng và nhiều writers.

## 11. HTTP caching: hiểu rõ Cache-Control và ETag

Để cấu hình cache phù hợp, cần hiểu **HTTP caching semantics** (ví dụ RFC 9111) và policy của backend. Một app nên kiểm tra headers thực từ server bằng HTTP stub/integration tests, không tự giả định mỗi `GET` được cache trong 7 ngày.

### 11.1. Các chỉ thị quan trọng

| Directive/header | Ý nghĩa liên quan | Sai lầm thường gặp |
|---|---|---|
| `Cache-Control: no-store` | Cache không được lưu response theo quy tắc giao thức | Override để giữ protected JSON vô thời hạn |
| `Cache-Control: no-cache` | Có thể lưu trong nhiều trường hợp, nhưng phải **revalidate trước khi reuse** | Hiểu nhầm nghĩa “tuyệt đối không lưu” |
| `Cache-Control: private` | Chỉ cho **private cache**, không phải shared cache thông thường | Coi private là dữ liệu được mã hóa |
| `Cache-Control: public` | Có thể cache ở shared cache nếu những điều kiện khác cho phép | Coi public là miễn kiểm tra bảo mật app |
| `max-age=N` | Freshness lifetime tính theo giây trong semantics HTTP | Coi như retention bắt buộc qua ngày/tuần |
| `s-maxage=N` | Directive freshness cho shared cache | Áp dụng nó tùy tiện cho private cache điện thoại |
| `must-revalidate` | Khi stale, không reuse nếu chưa xác minh thành công theo quy tắc | Tự phục vụ stale offline vô hạn |
| `ETag` | Validator/version của representation | Coi ETag là auth token |
| `Last-Modified` | Thời điểm sửa dùng cho conditional request | Dùng clock client để giải quyết mọi conflict |
| `Vary` | Những request header ảnh hưởng representation | Cache một bản cho mọi ngôn ngữ/encoding/account |
| `Age` | Thời gian response đã nằm trong cache/proxy | Tự cộng TTL không tính tuổi trước khi tới device |

**`private` không đồng nghĩa encrypted**: nó liên quan khả năng lưu trong cache dùng chung. Nếu tài nguyên nhạy cảm cần không lưu trong HTTP cache, server có thể dùng `no-store` theo threat model; nếu app cần offline database, đó là kiến trúc storage riêng có phân quyền/encryption/retention rõ.

### 11.2. Những tình huống điển hình

```http
HTTP/1.1 200 OK
Cache-Control: public, max-age=3600
ETag: "catalog-34"
Content-Type: application/json

{"categories":["A","B","C"]}
```

Nếu response hợp lệ và không có chính sách khác ngăn cản, HTTP cache có thể dùng dữ liệu trong freshness window.

```http
HTTP/1.1 200 OK
Cache-Control: no-store
Content-Type: application/json

{"private_data":"redacted"}
```

Với `no-store`, **không tự ghi response này vào disk HTTP cache** bằng một custom interceptor. Không dựa vào tên endpoint `/me` để suy ra policy; kiểm tra server headers và product privacy requirements.

### 11.3. 304 và revalidation

```mermaid
sequenceDiagram
    participant UI as Màn hình
    participant C as HTTP Cache
    participant S as Backend
    UI->>C: Cần danh mục
    alt Entry fresh
        C-->>UI: Cached representation
    else Entry stale có ETag
        C->>S: GET + If-None-Match
        alt 304 Not Modified
            S-->>C: 304 + response headers
            C->>C: Revalidate cached representation
            C-->>UI: Cached body hợp lệ
        else 200 representation mới
            S-->>C: 200 + body mới
            C->>C: Update cache theo policy
            C-->>UI: New body
        end
    else Cache miss / storage wiped
        C->>S: GET không điều kiện
        S-->>C: 200 / error
        C-->>UI: Result theo status
    end
```

`304 Not Modified` **không có JSON body mới**. Một HTTP cache implementation chuẩn có thể phối hợp cached response với metadata của 304; app-level cache tự viết cần cùng semantics. Nếu không còn cached representation thì **không thể decode 304 thành danh sách rỗng**: recover bằng request đầy đủ hoặc lỗi offline phù hợp.

### 11.4. Vary và các biến thể representation

Ví dụ API trả nội dung theo `Accept-Language` hoặc `Accept-Encoding`. Nếu cache key chỉ là path, app có thể dùng bản tiếng Anh cho màn tiếng Việt. Dùng HTTP cache chuẩn để tôn trọng `Vary`; với app-level cache, key phải bao gồm những dimensions thực sự ảnh hưởng payload, **không chỉ URL**.

Với authorization, cần kiểm tra semantics shared/private cache và credential scope. Không dùng một cache dùng chung cho hai tài khoản nếu backend trả nội dung khác nhau theo bearer token.

### 11.5. Khi nào app-level cache cần cấu hình khác HTTP cache?

Một API phiếu có thể trả **`Cache-Control: no-store`**, nhưng sản phẩm lại cho phép **offline-first database** lưu dữ liệu theo một hợp đồng riêng với mã hóa/retention/account scope. Đây là **hai cơ chế có trách nhiệm khác nhau**:

- HTTP cache tuân thủ headers và HTTP semantics.
- App persistence lưu những dữ liệu **theo quyết định nghiệp vụ và chính sách bảo mật được phép**, không gọi đó là một cách lách `no-store`.
- Cần thống nhất contract với backend và privacy team nếu phải lưu dữ liệu được server đánh dấu không được cache.

Không tự giả định `no-store` **tuyệt đối cấm mọi loại dữ liệu ứng dụng phải lưu để hoạt động**, nhưng cũng không lấy tên “database” làm lý do bỏ qua ý định bảo mật của server.

## 12. Phân vùng cache theo người dùng, tài khoản và môi trường

Cache của tài nguyên protected có thể là **nguồn rò dữ liệu** khi app đổi account, tenant hoặc staging/production.

### 12.1. Cache key và namespace phải tách biệt

```text
namespace:
    app_environment = production
    issuer = https://login.example.com
    tenantID = company-123
    accountSubject = user-456
    resource = photo-2084
    representation = thumb-160x160-v3
    sourceRevision = etag-18
```

Tùy thiết kế, cache của dữ liệu public không cần account. Nhưng với data protected, key phải gắn danh tính/tenant phù hợp để tránh **account A dùng lại bytes của B**. Đừng đặt email/refresh token thô vào tên file; dùng opaque ID/hash và bảo vệ metadata/log.

### 12.2. Logout và đổi tài khoản

Khi logout:

1. Vô hiệu phiên/token cũ trong session manager.
2. Hủy/gắn generation cho in-flight requests; không cho response A về muộn ghi cache dưới account B.
3. Xóa hoặc cô lập memory cache protected của A.
4. Xóa/khóa disk cache protected A theo policy và account namespace.
5. Làm sạch các response có thể liên quan trong HTTP cache owner.
6. Không xóa nhầm database/outbox/ảnh gốc của A nếu chúng là dữ liệu đã commit và retention policy cần giữ; thay vào đó hạn chế quyền đọc và sync.

**Không dùng `cache.evictAll()` để thực hiện “xóa dữ liệu tài khoản” hoàn chỉnh**: app có thể có DB, files, keychain/keystore, backups và server data khác.

### 12.3. Cảnh báo với signed URLs

URL tải ảnh có chữ ký/token trong query có thể đã hết hạn hoặc chứa thông tin nhạy cảm. Không:

- Ghi toàn bộ URL vào log hoặc tên file.
- Dùng URL signed quá hạn để cho phép truy cập ngoài policy.
- Copy cache protected sang tài khoản khác vì cùng `resourceID`.
- Tự gửi signed URL tới host ngoài allowlist chỉ vì cache miss.

Nếu cần lưu ảnh theo source ID, hãy xác thực owner và dùng một **cache key nội bộ** không lộ query token; stale policy phải tôn trọng khả năng thu hồi quyền và thời gian sống của signed URL.

## 13. Dọn cache an toàn khi app bị đóng hoặc gặp sự cố

Với disk cache tự quản, một workflow thường gồm **ghi file** và **ghi metadata**. Dù mỗi bước có thao tác atomic riêng, app vẫn có thể bị kill giữa hai bước. Cache không được biến sự cố đó thành dữ liệu người dùng hỏng hoặc dẫn tới xóa nhầm ngoài phạm vi.

### 13.1. Các trạng thái file trung gian

```text
MISSING
  -> DOWNLOADING vào .partial
  -> VERIFYING
  -> READY (file + metadata hợp lệ)
  -> STALE / EXPIRED
  -> EVICTED

Giữa bất kỳ bước nào app có thể bị dừng:
  - .partial còn lại: dọn sau grace period
  - READY file nhưng metadata thiếu: orphan/rebuild
  - metadata READY nhưng file thiếu: cache miss/repair
  - file có size/hash sai: invalid, fetch lại
```

### 13.2. Việc cleanup cần idempotent

**Idempotent cleanup** nghĩa có thể chạy lại mà không làm thay đổi dữ liệu ngoài ý định. Ví dụ:

- Xóa một file cache đã không còn tồn tại được xem là đã cleanup xong.
- Không xóa metadata của file chưa xóa được do lỗi I/O, trừ khi policy đánh dấu trạng thái recovery phù hợp.
- Xóa catalog entry có file missing không được xóa bản ghi nghiệp vụ gốc.
- Nếu app bị kill sau khi xóa file nhưng trước khi xóa metadata, lần sau thấy file missing và sửa catalog.
- Không dựa vào một biến `cleanupCompleted = true` chỉ ở RAM.

Nếu cleanup thất bại giữa chừng, **không cần xóa toàn bộ cache namespace** chỉ để “về trạng thái sạch”; có thể đánh dấu lỗi và dọn lại trong một lần chạy sau.

### 13.3. Cấu trúc cơ chế dọn

```mermaid
flowchart TD
    TRIGGER["Trigger: quota / startup / user / low disk"] --> OWNER["Cache coordinator"]
    OWNER --> REFRESH["Đọc snapshot metadata và kiểm tra phiên bản"]
    REFRESH --> SAFE{"Đúng namespace + file hợp lệ?"}
    SAFE -->|"Không"| QUARANTINE["Bỏ qua/quarantine và báo diagnostic"]
    SAFE -->|"Có"| ACTIVE{"Đang đọc/ghi hoặc pinned?"}
    ACTIVE -->|"Có"| SKIP["Bỏ qua hoặc chờ lease hết hạn"]
    ACTIVE -->|"Không"| SELECT["Expired trước, LRU tiếp theo"]
    SELECT --> DELETE["Xóa file an toàn trong cache root"]
    DELETE --> RESULT{"Xóa thành công/file đã mất?"}
    RESULT -->|"Có"| INDEX["Cập nhật catalog, thống kê bytes"]
    RESULT -->|"Không"| RETRY["Giữ metadata, thử lại có giới hạn"]
    INDEX --> CHECK{"Đạt low watermark hoặc không còn candidate?"}
    CHECK -->|"Chưa"| SELECT
    CHECK -->|"Rồi"| DONE["Hoàn thành / log số liệu tổng hợp"]
```

### 13.4. Bảo vệ khỏi path traversal và symlink

Một entry cache có tên file lấy thẳng từ server hoặc input người dùng có thể chứa:

```text
../../Documents/important.pdf
..\..\files\inventory.db
some-link-to-outside-cache
```

**Không nối những chuỗi này vào root rồi xóa.** Tên file phải do app sinh và validate bằng allowlist/UUID; khi resolve, canonical path/real path phải nằm **bên trong root** và không được theo symlink ra ngoài. Directory dùng cho cleanup phải có ownership rõ và không nằm trong một thư mục parent chứa tài liệu người dùng.

Trên iOS, có thể dùng `URL.resolvingSymlinksInPath()` và kiểm tra parent/containment; trên Android dùng canonical path và kiểm tra đường dẫn con đã chuẩn hóa. Một so sánh chuỗi `startsWith("/cache")` đơn thuần có thể nhầm `/cache-other` hoặc chuỗi path chưa canonical. **Nếu không chứng minh được tệp thuộc cache root, bỏ qua**, không thử xóa mạnh hơn.

### 13.5. Không chạy recursive delete từ path không tin cậy

Những thao tác như `File(root, serverPath).deleteRecursively()` hoặc `FileManager.removeItem(at: urlFromDeepLink)` đặc biệt rủi ro. Hãy:

1. Xác định root cache do app tạo ra và được phép quản lý.
2. Chỉ xóa các **filenames sinh nội bộ** đã validate.
3. Không follow symlink ra ngoài.
4. Khi clear cả namespace, kiểm tra root tuyệt đối nằm trong **cache directory** của app.
5. Nếu có shared container/App Group, kiểm tra quyền sở hữu giữa app/extension.
6. Đảm bảo request dọn **không thể tự mở rộng** từ một giá trị user/server.

### 13.6. Background và main thread

Disk scan, hash verification, file deletion hàng nghìn entries và DB cleanup có thể gây I/O lớn. Không thực hiện trong `View.body`, `@Composable`, `Activity.onCreate` hoặc một callback UI synchronous dài.

- Android: dùng repository/background dispatcher và, khi có nhu cầu bảo trì được lập lịch, **WorkManager** với constraints/chính sách phù hợp.
- iOS: dùng async service/actor hoặc background task APIs đúng loại công việc và giới hạn của hệ thống.
- Nếu hệ điều hành chỉ cho phép tác vụ trong thời gian ngắn, cleanup nên chạy **theo batch**, có checkpoint và có thể tiếp tục ở lần sau.
- Dùng ưu tiên thấp khi thích hợp, tránh cạnh tranh I/O với thao tác người dùng đang lưu phiếu.

**Không WorkManager hay BGTaskScheduler nào bảo đảm cleanup chạy đúng mỗi 10 phút hoặc luôn được gọi trước khi app bị force-stop/force-quit.** Cache vẫn phải đáp ứng quota/repair khi app đang chạy bình thường và chịu được việc job bị hủy.

## 14. Đồng bộ và cạnh tranh: dọn không được xóa file đang dùng

Một app có thể có nhiều task cùng lúc:

```text
Task A: tải ảnh K -> .staging/K.partial
Task B: UI đang đọc K từ disk cache
Task C: quota manager muốn xóa entry cũ
Task D: user logout -> purge cache protected
```

Nếu không đồng bộ, C có thể xóa file B đang đọc; A có thể ghi hoàn tất sau logout rồi publish cache của tài khoản cũ vào namespace mới.

### 14.1. Những primitive phối hợp cần cân nhắc

| Phạm vi | Giải pháp có thể dùng | Giới hạn |
|---|---|---|
| Một object trong một process | Mutex/actor/serial executor | Không bảo vệ process/extension khác |
| Nhiều readers của một entry | Reference count / lease | Cần release khi cancel/crash |
| Nhiều writers cùng cache key | Single-flight + one writer | Chống duplicate fetch, cần quy tắc khi caller hủy |
| Nhiều processes/app extension | File lock/DB transaction hoặc service owner | Không dựa vào `Mutex` cục bộ |
| DB metadata + file | Staging + recoverable state machine | Không phải atomic transaction xuyên storage |
| Account switch | Session generation + cache namespace | Không chỉ đổi biến `currentAccount` ở UI |

### 14.2. Lease và trạng thái `inUse`

Một lease có thể mang `entryID`, `ownerID`, `acquiredAt`, `expiresAt` và generation. Đừng để boolean `inUse = true` tồn tại vĩnh viễn sau process death làm cache không thể dọn; cần timeout/recovery.

Tuy nhiên, **lease timeout không tự cho phép xóa file** nếu task đọc vẫn còn hoạt động nhưng quá chậm. Nếu có yêu cầu an toàn mạnh, giữ open file handle/coordination phù hợp và chỉ thu hồi khi chắc chắn không còn reader hoặc writer theo thiết kế.

### 14.3. Cancel tải ảnh khi view đóng

Khi view đổi ID hoặc rời màn:

- UI có thể hủy **view-scoped task**, tránh giải mã/tải thêm nếu không còn cần.
- Nếu nhiều screens cùng chờ một fetch, hủy một subscriber không nhất thiết hủy shared fetch.
- Nếu đã lưu xong file cache nhưng UI không còn, cache có thể giữ entry theo policy **nếu account còn hợp lệ**.
- Nếu user logout, response cũ không được ghi cache thuộc session mới; kiểm tra **request/session generation trước publish**.
- Nếu đây là ảnh người dùng vừa chụp và chưa lưu bền vững, **không được coi việc hủy thumbnail task là lý do xóa ảnh gốc**.

### 14.4. App có hai cửa sổ

iPad multi-scene hoặc Android multiwindow có thể mở cùng một phiếu ở hai pane. Cache file có thể được dùng chung nếu policy cho phép, nhưng ownership của việc hiển thị và cancellation là **theo view/scene**. Đừng để một pane clear memory cache làm mất dữ liệu nghiệp vụ pane kia; cache miss chỉ làm tốn thời gian dựng lại.

Khi hai scenes thuộc hai account profiles khác nhau, cần namespace rõ và không dùng một global `cacheKey=formID` duy nhất.

## 15. Ổ đĩa gần đầy: ưu tiên an toàn dữ liệu nghiệp vụ

**Quota nội bộ không thể bảo đảm thiết bị còn đủ dung lượng.** Một app có thể có cache 10 MiB nhưng người dùng vừa quay video chiếm gần hết bộ nhớ; thao tác ghi local DB hoặc chụp ảnh vẫn có thể thất bại.

### 15.1. Android: đo free space với StatFs

```kotlin
import android.content.Context
import android.os.StatFs

fun cacheVolumeAvailableBytes(context: Context): Long {
    val stats = StatFs(context.cacheDir.absolutePath)
    return stats.availableBytes
}
```

Đây là phép đo **tại một thời điểm** của filesystem chứa cache. Các tiến trình khác có thể ghi ngay sau đó. Giá trị này **không phải đặt chỗ đảm bảo** và không chứng minh một thao tác ghi sau sẽ thành công. Với thiết bị/API có chính sách quản lý dung lượng phức tạp, đối chiếu StorageManager/OS documentation theo yêu cầu.

### 15.2. iOS: dung lượng trống có thể dùng

```swift
import Foundation

func availableCapacityForImportantUsage(
    at url: URL
) throws -> Int64? {
    let values = try url.resourceValues(
        forKeys: [.volumeAvailableCapacityForImportantUsageKey]
    )
    return values.volumeAvailableCapacityForImportantUsage
}
```

Trên các phiên bản iOS hỗ trợ, resource value phản ánh dung lượng hệ thống ước lượng là khả dụng cho loại usage đó; **không phải reservation**. Chọn cách đo phù hợp loại I/O và deployment target. Không dùng phép đo này để thay kiểm tra `Data.write`/database commit/OS error thực.

### 15.3. Chính sách low-storage

```text
When available space low:
    1. Stop admitting large cache entries.
    2. Evict expired and LRU eligible cache.
    3. Purge abandoned temp exports and partial downloads.
    4. Reduce thumbnail size/prefetch concurrency.
    5. Retry essential local commit if policy/user permits.
    6. If essential write still fails: show StorageError.

NEVER:
    delete unsynced forms
    delete original photos not backed up
    remove outbox operations
    remove credentials merely to free KB
    report SavedLocally without a successful commit
```

Hành động dọn cache cần có **thứ tự và giới hạn**. Đừng tạo một vòng tự dọn vô tận khi hệ thống thiếu dung lượng nghiêm trọng; nếu không thể dọn đủ, báo rõ và hướng dẫn user giải phóng dung lượng qua UI phù hợp.

### 15.4. Tránh tràn ổ đĩa do file tạm

Một download 500 MiB có thể sinh ra file tạm trước khi thành file hoàn chỉnh. Nếu chỉ tính entries READY trong cache catalog, quota có thể bị vượt rất xa vì `.partial` không được tính.

Một thiết kế chặt cần:

- **Reservation** trước khi bắt đầu hoặc cắt download khi vượt `maxEntryBytes`.
- Tính cả **staging bytes**, HTTP cache và temp exports nếu chung budget.
- Giới hạn concurrent downloads/decoders.
- Dọn file tạm quá hạn sau crash, nhưng **không xóa tệp đang ghi**.
- Nếu không biết `Content-Length` hoặc server gửi sai, đếm bytes thực khi stream.
- Kiểm tra file sau khi ghi, không cho incomplete entry hiện trạng thái READY.

### 15.5. Cache không phải giải pháp thay bộ nhớ ngoại tuyến

Khi mất mạng, một ảnh cached có thể tiếp tục hiển thị theo policy, nhưng **bản nháp, phiếu và operation ID** phải nằm ở persistence store. User không nên mất công việc chỉ vì app dọn dung lượng để download ảnh mới. Với offline asset được sản phẩm **cam kết luôn sẵn có**, hãy thiết kế nó thành dữ liệu bền vững với retention/backup riêng hoặc một offline package có yêu cầu quản lý rõ, **đừng gọi nó là cache tự do dọn**.

## 16. Backup, restore và xóa theo yêu cầu

Cache thường **không cần backup** vì có thể tải/tạo lại, nhưng chuyện này khác hoàn toàn với ảnh gốc chưa upload, database nghiệp vụ hoặc Keychain/Keystore.

### 16.1. Android

- App cache trong `cacheDir` là dữ liệu có thể bị OS dọn; không dựa vào Auto Backup để lưu nó.
- Với database và tệp nghiệp vụ, kiểm tra backup rules/data extraction policy thực của app và phiên bản Android.
- Ciphertext được backup mà không có Keystore key trên máy mới có thể không giải mã được.
- Không tự mở rộng backup include để giữ cache nếu điều đó gây tốn dung lượng/vi phạm privacy.
- Khi user xóa dữ liệu app hoặc uninstall, app phải có đường khởi tạo lại cache index, không yêu cầu cache cũ phải tồn tại.

### 16.2. iOS

- `Caches` là nơi lưu file có thể tái tạo; thông thường không phải nội dung dành cho backup.
- `Application Support`/`Documents` dành cho loại dữ liệu bền vững theo chức năng, có backup-exclusion policy riêng.
- Keychain có khả năng truy cập/migration khác files trong sandbox, không coi cache purge là logout.
- Nếu restore database chứa metadata hình ảnh nhưng disk cache đã mất, UI phải tạo lại thumbnail từ **nguồn hợp lệ**.

### 16.3. Người dùng chọn “Xóa bộ nhớ đệm”

Định nghĩa chính xác phạm vi:

```text
ĐƯỢC XÓA:
    thumbnail memory cache
    thumbnail disk cache
    temporary previews
    HTTP cache entries do owner quản lý khi policy cho phép
    abandoned .partial cache files

KHÔNG ĐƯỢC XÓA:
    inventory database
    unsynced form drafts
    outbox operations
    original photos chưa upload
    exported user documents
    Keychain / Keystore credentials
```

Nút **“Xóa cache”** có thể mang lại cảm giác dung lượng giảm, nhưng nếu app đang hiển thị các ảnh sẽ tải lại ngay, số bytes dùng có thể tăng trở lại. UX nên giải thích rằng một số nội dung có thể tải/tạo lại và sẽ tiêu tốn dữ liệu di động nếu chưa có Wi‑Fi.

### 16.4. Xóa dữ liệu người dùng khác xóa cache

Một yêu cầu “Xóa tài khoản/dữ liệu của tôi” cần phạm vi rộng hơn:

- Bản ghi DB, ảnh/file, outbox, caches và credentials trên máy.
- Dữ liệu trên server, bản sao backup và retention policy có liên quan.
- Các thao tác pending có thể **tái tạo** dữ liệu đã được xóa nếu không vô hiệu hóa đúng.
- Phân biệt xóa dữ liệu protected của một account với xóa shared public cache.

Không báo “đã xóa toàn bộ dữ liệu” chỉ vì `NSCache.removeAllObjects()` hoặc `Cache.evictAll()` được gọi thành công.

## 17. Hiệu năng và observability: đo điều gì để điều chỉnh chính sách?

Một quota quá nhỏ có thể khiến cache **miss thường xuyên**, tải cùng ảnh nhiều lần, tiêu tốn băng thông và pin. Một quota quá lớn lại chiếm ổ đĩa và kéo dài startup cleanup. Cần **đo và điều chỉnh dựa trên hành vi**, không chỉ đếm số file.

### 17.1. Các chỉ số quan trọng

| Chỉ số | Cách hiểu | Giá trị cần so sánh |
|---|---|---|
| `freshHits` | Lần đọc đúng entry fresh | Hit rate |
| `staleServed` | Lần dùng dữ liệu stale theo policy | UX offline và revalidation |
| `misses` | Không có entry dùng được | Chi phí fetch/tái tạo |
| `revalidations304` | Server xác nhận body cũ còn hợp lệ | Băng thông tiết kiệm |
| `bytesOnDisk` | Bytes thực + staging overhead | Quota/watermark |
| `bytesEvicted` | Bytes dọn theo policy | Hiệu quả cleanup |
| `evictionReason` | expired, quota, logout, corrupt | Phân biệt nguyên nhân |
| `rebuildLatency` | Thời gian tạo lại thumbnail/cache | UX sau cache miss |
| `cacheWriteFailure` | Disk full, permission, integrity | Độ ổn định |
| `fetchDedupRatio` | Số fetch trùng được gộp | Giảm băng thông |

### 17.2. Công thức hit rate

```text
Fresh hit rate =
    freshHits / (freshHits + misses + staleServed)

Byte hit rate =
    bytesReturnedFromUsableCache / totalRequestedBytes
```

Cần **định nghĩa mẫu số** theo cách ứng dụng đo, nhất là khi phân loại stale/revalidated hit; một HTTP cache có thể báo `304` revalidation nhưng vẫn trả body từ cache. Đừng trộn metrics giữa các thư viện/namespace rồi so như thể chúng cùng semantics.

### 17.3. Ví dụ so sánh policy

Giả sử trong một khoảng đo **100 yêu cầu thumbnail**:

- 70 lần hit fresh.
- 10 lần stale được phép phục vụ.
- 20 lần miss cần dựng lại.

Theo định nghĩa trong bài, **fresh hit rate = 70 / 100 = 70%**. Nếu 10 lần stale được tính là cache-served responses, **cache-served rate = 80 / 100 = 80%**, nhưng đây là **chỉ số khác**, không nên báo lẫn lộn.

Không suy ra chỉ từ hit rate rằng policy tốt: nếu 20 misses là ảnh 6 MiB trên mạng di động, chi phí có thể rất lớn; ngược lại cache nhiều bản ảnh 1 KiB ít dùng có thể tăng hit rate nhưng không cải thiện trải nghiệm đáng kể.

### 17.4. Logging và quyền riêng tư

Chỉ log dữ liệu thống kê cần thiết:

```text
namespace = thumbnails-v3
event = eviction
reason = quota
entry_cost_bytes = 131072
elapsed_ms = 12
cache_generation = 3
```

Không đưa bearer token, signed URL, tên file tài liệu người dùng, ảnh gốc, dữ liệu phiếu, email hoặc ID cá nhân không cần thiết vào telemetry. Nếu cần correlate một cache event với request, dùng **opaque correlation ID** có retention policy.

### 17.5. Công cụ quan sát

- **Android:** Android Studio Profiler, Memory Profiler, Network Inspector và logging có kiểm soát; theo dõi `cacheDir`/OkHttp cache usage qua metrics do app cung cấp.
- **iOS:** Instruments (Allocations, Memory/Leaks, File Activity/Network khi phù hợp), metrics riêng của cache coordinator và kiểm thử trên thiết bị thật.
- **Backend/CDN:** theo dõi `Cache-Control`, `ETag`, response bytes, API latency và tỉ lệ `304`; không giả định chỉ số hit của CDN tương đương cache hit trên điện thoại.

Thử nghiệm với **thiết bị bộ nhớ thấp, storage gần đầy, mạng chậm, 4G/5G và Wi‑Fi**, không chỉ simulator có ổ đĩa rộng và kết nối rất nhanh.

## 18. Những lỗi kiến trúc và anti-pattern nên tránh

| Cách làm sai | Vì sao sai | Hướng khắc phục |
|---|---|---|
| Cất ảnh gốc chưa upload vào `cacheDir` | OS/app có thể dọn bản duy nhất | File bền vững + metadata DB |
| Dùng `NSCache` làm nơi giữ nháp | Mất khi memory pressure/process death | DB hoặc autosave bền vững |
| Dùng `UserDefaults`/`DataStore` cho danh sách thumbnail hàng GB | I/O và format không phù hợp | Cache chuyên biệt có quota |
| Xóa mọi file cũ trong app sandbox | Có thể xóa DB, outbox, ảnh gốc | Chỉ dọn cache root đã xác minh |
| Cleanup dựa trên user-provided path | Path traversal hoặc symlink có thể xóa file khác | App-generated filenames + canonical containment |
| Xóa tệp đang download | File incomplete, race và request lặp | Lease/coordinator, staging |
| Dùng `Cache-Control: no-cache` như `no-store` | Hiểu sai HTTP caching | Revalidate trước reuse |
| Ignore `no-store` vì “offline” | Vi phạm ý định bảo mật của server | Tách HTTP cache khỏi offline store có contract |
| Coi `304` là body rỗng thành công | Xóa dữ liệu đang có | Reuse validated cached body hoặc fetch lại |
| Trộn cache tài khoản A/B | Rò dữ liệu protected | Account/tenant-scoped namespace |
| Ghi signed URL vào tên file | Lộ token/query và khó revoke | Opaque cache key |
| Dùng một URL key cho mọi kích thước ảnh | Thumbnail/preview bị lẫn | Key gồm transform, size, source revision |
| Không tính file .partial vào ngân sách | Disk usage vượt quota | Reservation/stream cap và cleanup |
| Xóa một vài byte ngay khi vượt quota | Thrashing I/O | High/low watermark |
| Không có `maxEntryBytes` | File lớn đẩy hết cache nhỏ | Admission limit/bypass |
| Dùng số lượng file làm quota | File 2 KiB và file 500 MiB bị xem như nhau | Byte cost và manifest |
| Tin `totalCostLimit` của NSCache là hard limit tuyệt đối | Memory cache có eviction/overhead khác | Theo dõi RAM và hỗ trợ miss |
| Tạo OkHttp `Cache` mới ở mỗi ViewModel | Nhiều owners tranh thư mục/cache state | Một owner phù hợp |
| Xóa trực tiếp file nội bộ do URLCache/OkHttp quản lý | Làm hỏng index/manifest của thư viện | Dùng cache API/owner |
| Không kiểm tra source revision | Dùng ảnh cũ sau khi dữ liệu thay đổi | Invalidate theo ETag/version |
| Dùng TTL cho phép xem dữ liệu sau logout | Freshness không phải authorization | Session/account gate |
| Giữ file stale vô hạn khi offline | Hiển thị dữ liệu quá cũ/hết quyền | Max stale policy rõ |
| Gộp cache miss với lỗi database | UI hiện “trống” khi DB hỏng | Typed CacheMiss/StorageError |
| Chạy disk scan trên main thread | UI giật, pin/I/O tăng | Background batch và throttle |
| Gắn cleanup vào `deinit`/`onDestroy` duy nhất | Callback không chắc chạy trước process death | Startup reconciliation/idempotent cleanup |
| Xóa cache để “dọn” mà đụng secure store | Logout không chủ đích/mất phiên | Tách CacheStore và CredentialStore |
| Coi `cache.evictAll` là xóa toàn bộ dữ liệu tài khoản | DB/file/outbox/backups vẫn còn | Data inventory và deletion policy |
| Retry fetch trùng cho cùng thumbnail | Cache stampede và tăng băng thông | Single-flight per key/account |
| Coi WorkManager/BGTaskScheduler luôn chạy đúng giờ | OS áp scheduling constraints | Cache robust, cleanup có thể bị bỏ qua |
| Tin quota 128 MiB là tổng dung lượng app | Thư viện khác vẫn có disk cache | Đo tổng usage theo namespaces |

## 19. Ma trận kiểm thử chính sách cache

Các kiểm thử cần có **unit** cho thuật toán; **integration** với filesystem/HTTP/DB thật hoặc fake; **device tests** cho OS, memory pressure, permission, process death và đăng xuất.

### 19.1. Nhóm lựa chọn dữ liệu và TTL

| Mã | Tình huống | Kết quả đúng |
|---|---|---|
| CACHE-01 | Ảnh gốc user vừa chụp, chưa upload | Không được đưa làm bản duy nhất trong cache |
| CACHE-02 | Thumbnail được resize từ file gốc | Có thể đưa vào memory/disk cache |
| CACHE-03 | Phiếu `PendingSync` sau local commit | Không bị cleanup cache xóa |
| CACHE-04 | Refresh token còn hạn | Không thuộc danh sách entry có thể evict |
| CACHE-05 | Cache key thiếu account scope | Phát hiện policy violation, không serve nhầm |
| CACHE-06 | Entry đã hết TTL nhưng đang còn trong disk | Không được coi là fresh |
| CACHE-07 | Source revision thay đổi khi TTL chưa hết | Invalidate/rebuild đúng |
| CACHE-08 | Cache miss lúc không có mạng | Placeholder/offline state, không trả `NotFound` giả |

### 19.2. Nhóm quota, thứ tự eviction và admission

| Mã | Tình huống | Kết quả đúng |
|---|---|---|
| CACHE-09 | Used bytes dưới high, một entry expired | Dọn expired theo policy |
| CACHE-10 | Used bytes vừa vượt high | Trim đến low hoặc hết eligible entries |
| CACHE-11 | Entry lớn hơn `maxEntryBytes` | Bypass/reject admission, không xóa sạch cache |
| CACHE-12 | Tất cả entries còn lại đang in-use | Không xóa cưỡng bức; từ chối ghi nếu cần |
| CACHE-13 | Có nhiều entries cùng `lastAccessAt` | Thứ tự ổn định/tie-break rõ hoặc chấp nhận bất kỳ tương đương |
| CACHE-14 | Ghi file .partial làm usage tăng | Quota/admission tính staging hoặc reserve |
| CACHE-15 | Cache vượt quota khi job bị OS hoãn | Lần tới vẫn dọn được, không làm hỏng dữ liệu |
| CACHE-16 | Size metadata nhỏ hơn file thực | Reconcile lại size thay vì tin số sai mãi |
| CACHE-17 | Cache thư viện khác cũng dùng dung lượng | Đo budget tổng, không coi namespace này là toàn app |
| CACHE-18 | Files quá nhỏ nhưng số entry rất nhiều | Giới hạn count/metadata overhead hoặc benchmark |

### 19.3. Nhóm HTTP cache và quyền truy cập

| Mã | Tình huống | Kết quả đúng |
|---|---|---|
| CACHE-19 | GET có `Cache-Control: max-age=60` | Dùng fresh response theo HTTP policy |
| CACHE-20 | Server trả `no-store` | Không tự cất response trong HTTP cache |
| CACHE-21 | Server trả `no-cache` | Revalidate trước reuse; không nhầm no-store |
| CACHE-22 | Cached ETag, server trả `304` | Dùng body cache đã xác minh |
| CACHE-23 | Server trả `304` nhưng cache đã mất | Fetch/recover; không decode empty JSON |
| CACHE-24 | `Vary: Accept-Language` | Không lẫn bản nội dung theo ngôn ngữ |
| CACHE-25 | Account A logout rồi B login | Không serve cached protected response A cho B |
| CACHE-26 | Signed URL chứa credential trong query | Không log/raw-file-name token |
| CACHE-27 | Redirect/API host thay đổi | Không tự forward auth hoặc share cache ngoài allowlist |
| CACHE-28 | Resource protected bị thu hồi quyền | Không chỉ dựa vào TTL để cấp quyền |

### 19.4. Nhóm Android/iOS và file operations

| Mã | Tình huống | Kết quả đúng |
|---|---|---|
| CACHE-29 | Android LruCache vượt byte budget | Evict entry theo sizeOf đã định nghĩa |
| CACHE-30 | Android bị memory pressure | Cache có thể bị thu nhỏ, UI rebuild khi miss |
| CACHE-31 | Hai OkHttp Cache owners dùng cùng directory | Integration phát hiện/sửa cấu hình ownership |
| CACHE-32 | Android `cacheDir` bị dọn ngoài app | App đọc lại như cache miss, không crash |
| CACHE-33 | iOS NSCache tự evict object | UI có đường load lại |
| CACHE-34 | iOS URLCache có response không lưu được | Không giả định offline vẫn có representation |
| CACHE-35 | iOS Caches directory thay đổi container URL | Lấy root mới qua FileManager, không hard-code |
| CACHE-36 | Cache entry có filename chứa `../` | Bỏ qua/từ chối, không xóa ngoài root |
| CACHE-37 | Cache entry là symlink trỏ ra Documents | Không follow/xóa target ngoài root |
| CACHE-38 | File đang mở đọc khi cleanup chạy | Lease/coordinator ngăn xóa race |

### 19.5. Nhóm phục hồi, hiệu năng và vòng đời

| Mã | Tình huống | Kết quả đúng |
|---|---|---|
| CACHE-39 | App kill khi tải file còn 40% | Startup dọn .partial quá hạn, không serve incomplete |
| CACHE-40 | Xóa file xong nhưng crash trước xóa metadata | Lần sau metadata được repair |
| CACHE-41 | File READY không có metadata | Rebuild/quarantine/dọn orphan theo policy |
| CACHE-42 | Metadata READY nhưng file không có | Cache miss và repair |
| CACHE-43 | Disk full khi ghi cache | Bypass/fallback an toàn, không làm hỏng DB |
| CACHE-44 | Disk full khi user lưu phiếu | Ưu tiên dọn cache nhưng không báo `SavedLocally` trước DB commit |
| CACHE-45 | User bấm “Xóa bộ nhớ đệm” | Ảnh gốc, phiếu và outbox vẫn nguyên |
| CACHE-46 | 15 requests cùng tải thumbnail K | Có deduplication/chặn bão request theo policy |
| CACHE-47 | Một subscriber cancel shared fetch | Không hủy người dùng khác ngoài chính sách |
| CACHE-48 | iPad hai scenes cùng đọc một file cache | Không xóa file đang dùng, không lẫn identity |
| CACHE-49 | Android Activity recreation giữa request | Không tạo double writes hoặc POST do cache miss |
| CACHE-50 | User logout khi fetch A sắp hoàn tất | Response cũ không vào cache/session B |
| CACHE-51 | Restore backup thiếu disk cache | Cache được tái tạo, nghiệp vụ vẫn còn |
| CACHE-52 | App upgrade đổi key scheme v2 → v3 | Vô hiệu cache cũ an toàn, không chạm persistent files |
| CACHE-53 | Thiết bị còn 20 MiB và download 100 MiB | Admission từ chối/giới hạn stream; không giả định đủ chỗ |
| CACHE-54 | Cache telemetry phát tán signed URL | Kiểm thử privacy chặn trước release |
| CACHE-55 | Cleanup bị scheduler bỏ qua một tuần | Quota/reconciliation vẫn phục hồi khi app hoạt động |
| CACHE-56 | Unit test quota dùng MB thay MiB | Kiểm tra chính xác bytes và đơn vị |

### 19.6. Unit test Android: trim expired entry không cần network

Với `DiskCachePruner` và `DiskCacheCatalog` ở mục 8, có thể test bằng một thư mục tạm và catalog giả:

```kotlin
import java.io.File
import java.util.UUID
import kotlinx.coroutines.test.runTest
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Rule
import org.junit.Test
import org.junit.rules.TemporaryFolder

class InMemoryCacheCatalog(
    initial: List<DiskCacheRecord>
) : DiskCacheCatalog {
    private val records = initial.associateBy { it.key }.toMutableMap()

    override suspend fun allRecords(): List<DiskCacheRecord> =
        records.values.toList()

    override suspend fun removeRecord(key: String) {
        records.remove(key)
    }
}

class DiskCachePrunerTests {
    @get:Rule val temp = TemporaryFolder()

    @Test
    fun expiredEntryIsDeletedEvenBelowHighWatermark() = runTest {
        val root = temp.newFolder("cache")
        val file = File(root, UUID.randomUUID().toString() + ".bin")
        file.writeBytes(ByteArray(10))

        val catalog = InMemoryCacheCatalog(
            listOf(
                DiskCacheRecord(
                    key = "thumbnail-1",
                    fileName = file.name,
                    sizeBytes = 10,
                    expiresAtEpochMillis = 100,
                    lastAccessAtEpochMillis = 50,
                    inUse = false
                )
            )
        )

        val pruner = DiskCachePruner(
            root = root,
            catalog = catalog,
            highWatermarkBytes = 100,
            lowWatermarkBytes = 50
        )
        val report = pruner.trim(nowEpochMillis = 200)

        assertEquals(1, report.evictedEntries)
        assertEquals(0, report.estimatedRemainingBytes)
        assertFalse(file.exists())
        assertEquals(0, catalog.allRecords().size)
    }
}
```

Ví dụ này cần JUnit, `kotlinx-coroutines-test` và Kotlin/JVM test target có quyền tạo file tạm. Nó kiểm tra **một quy tắc** trong thuật toán, không chứng minh file lock/multi-process, symlink safety hoặc disk full. Khi làm integration test Android/iOS, bổ sung fault injection **file.delete() thất bại**, crash giữa file/catalog, file đang có lease, concurrent writers và đúng cache root.

### 19.7. Test snapshot không thay kiểm tra storage

UI screenshot có thể cho thấy một thumbnail đang hiển thị, nhưng không chứng minh cache có quota hay không xóa ảnh gốc. Cần đo **file bytes, catalog state, DB rows, outbound HTTP counts** và kết quả sau restart. Một phép đo `cacheSize=100 MiB` vào một thời điểm cũng không chứng minh không có `.partial` đang chiếm thêm 500 MiB; kiểm tra staging và external library caches.

## 20. Bài thực hành: thiết kế hệ cache 128 MiB cho Kiểm Kê Nhanh

### 20.1. Dữ kiện cố định

Nhóm xây một disk cache tổng hợp dành cho những dữ liệu **đều được phép tái tạo**:

- **1.000 thumbnail**, trung bình **96 KiB**/file, tạo từ ảnh gốc đã được lưu bền vững.
- **200 ảnh preview**, trung bình **128 KiB**/file, có thể tạo lại.
- **8 PDF preview**, mỗi file **4 MiB**, có thể xuất lại từ database.
- Cache quota **128 MiB**; bắt đầu trim khi usage vượt **115 MiB**; mục tiêu về **90 MiB**.
- File cache lớn hơn **6 MiB** không được admit.
- Một bộ **5 trong 8 PDF preview** đã hết TTL; các entries khác vẫn fresh theo thời gian.
- Các file trong ví dụ không có lease/in-use và đều có thể xóa khi cần.
- Tính bằng `1 MiB = 1024 KiB`; không có overhead khác trong bài tính cơ bản.
- **Ảnh gốc**, phiếu đã commit và outbox nằm **ngoài cache root**, không được tính trong quota hoặc evict.
- Ứng dụng có hai tài khoản A/B, một số ảnh thuộc phạm vi được bảo vệ theo account.
- Hệ điều hành có thể dọn cache bất kỳ lúc nào; app có thể bị kill giữa quá trình dọn/ghi.

### 20.2. Câu hỏi

1. Tính tổng dung lượng **thumbnail, preview và PDF** bằng MiB.
2. Tính usage hiện tại so với quota và hai watermarks.
3. Tính tối thiểu phải evict bao nhiêu MiB để về low watermark.
4. Nếu xóa **5 PDF expired** trước, usage còn bao nhiêu MiB và cần dọn thêm bao nhiêu?
5. Nêu nguyên tắc chọn những file còn lại theo **LRU**, giữ sự khác biệt giữa expired và fresh.
6. Một file preview mới **10 MiB** xuất hiện: có admit không, tại sao?
7. Nếu có 3 file đang được UI đọc, phải thay đổi thuật toán dọn thế nào?
8. Nếu xóa file thành công rồi process chết trước khi xóa catalog record, lần sau app nhận diện và xử lý gì?
9. Khi user B đăng nhập sau A, policy cache protected phải làm gì với key/entry của A?
10. Thiết kế hai namespace riêng cho **thumbnails** và **HTTP cache**, giải thích vì sao không được xóa trực tiếp thư mục nội bộ của OkHttp/URLCache.
11. Đề xuất cách **reserve** ngân sách trước khi download một file không biết `Content-Length`.
12. Mô tả API `clearCache()` được phép xóa gì và tuyệt đối không được xóa gì.
13. Đề xuất **3 unit tests, 3 integration tests và 6 device/UI tests**; bao phủ TTL/LRU/quota, HTTP 304, low disk, account switch, partial files và process death.

### 20.3. Bài nâng cao: file có kích thước không đồng đều

Trong cùng cache giả định, các file có kích thước không đồng đều dù số trung bình như trên. Nếu trimmer tính `remaining` từ metadata sai, có thể tin đã về 90 MiB trong khi disk usage còn 110 MiB. Hãy đề xuất:

- Cách kiểm tra bytes thực bằng file metadata/filesystem.
- Cách xử lý file có `sizeBytes < 0` hoặc byte count vượt giới hạn kiểu số.
- Cách phát hiện file mồ côi, symlink, path traversal và file đang ghi.
- Cách chọn low watermark khi cache có nhiều file lớn khiến không thể chạm đúng 90 MiB.
- Cách tính usage **của toàn app**, không chỉ namespace do bạn tự quản.

### 20.4. Gợi ý tự đối chiếu và phép tính

**Câu 1:**

```text
Thumbnails:
    1000 x 96 KiB = 96000 KiB
    96000 / 1024 = 93,75 MiB

Ảnh previews:
    200 x 128 KiB = 25600 KiB
    25600 / 1024 = 25 MiB

PDF previews:
    8 x 4 MiB = 32 MiB

TOTAL = 93,75 + 25 + 32 = 150,75 MiB
```

**Câu 2–4:**

```text
Quota 128 MiB:
    hiện tại vượt quota = 150,75 - 128 = 22,75 MiB

High watermark 115 MiB:
    hiện tại vượt high = 150,75 - 115 = 35,75 MiB

Low watermark 90 MiB:
    cần thu hồi để về low = 150,75 - 90 = 60,75 MiB

Xóa 5 PDF expired:
    5 x 4 MiB = 20 MiB
    usage còn = 150,75 - 20 = 130,75 MiB
    cần thu hồi tiếp = 130,75 - 90 = 40,75 MiB
```

**Câu 5:** sau expired, sắp các entries **eligible** theo `lastAccessAt` tăng dần, xóa lần lượt đến khi còn không quá 90 MiB; không xóa các file đang dùng. Việc xóa có thể khiến usage thấp hơn 90 MiB vì kích thước file rời rạc, **không cần tạo một file giả để tăng đúng lên ngưỡng**.

Ví dụ **một phương án cộng bytes đúng** nếu thứ tự LRU thực sự tương ứng:

```text
3 PDF còn lại:    3 x 4 MiB    = 12 MiB
200 previews:     200 x 128 KiB = 25 MiB
40 thumbnails:    40 x 96 KiB   = 3,75 MiB
                                  --------
Tổng dọn thêm                   = 40,75 MiB
```

Đây chỉ là **một tập hợp file có tổng dung lượng khớp**, **không tự là thứ tự LRU đúng** vì đề bài chưa cung cấp `lastAccessAt` của mỗi entry. Thuật toán phải chọn theo metadata thật, không chọn để phép tính đẹp.

**Câu 6:** preview 10 MiB lớn hơn `maxEntryBytes = 6 MiB` nên **không admit**, có thể stream để hiển thị/tạo file tạm theo policy, nhưng không đẩy các entry khác ra chỉ để cất file đó.

**Câu 7:** dùng lease/active reader count hoặc cache coordinator để tránh xóa file in-use; nếu không còn đủ eligible bytes, dừng trim và từ chối admission mới thay vì cưỡng ép xóa.

**Câu 8:** lần sau thấy catalog nói READY nhưng file không tồn tại; coi là **cache miss**, xóa/sửa metadata stale, tải/tạo lại khi cần. Không xóa DB phiếu hoặc ảnh gốc.

**Câu 9:** key cần account/tenant scope, in-flight fetch của A không publish dưới B, purge hoặc cô lập protected cache của A theo policy. `isFresh=true` không cho phép bỏ qua logout/authorization.

**Câu 10:** thumbnails do app quản lý theo manifest/canonical filenames; HTTP cache do URLCache/OkHttp quản lý theo thư viện, nên sử dụng API của owner cho clear/reconfigure.

**Câu 11–12:** giới hạn `maxEntryBytes` khi streaming, reserve hoặc count bytes thật, xóa `.partial` khi thất bại, verify trước READY. `clearCache()` chỉ xóa dữ liệu tái tạo được; không chạm phiếu, outbox, ảnh gốc hay credential.

**Câu 13:** unit test thuật toán TTL/LRU/hysteresis; integration test fake HTTP `304`/cache miss, fault-injection I/O và race; device/UI tests cho cache eviction, memory pressure, offline, logout/account switch, app kill và low storage. Test phải quan sát **DB còn phiếu và outbox**, không chỉ UI đổi thumbnail thành placeholder.

## 21. Vận hành, rollout và khắc phục sự cố

Thiết lập cache policy không chỉ là một lần viết code. Sau phát hành, số lượng ảnh, phiên bản API, phân bố thiết bị và hành vi người dùng có thể thay đổi. Cần có cơ chế điều chỉnh **không làm mất dữ liệu nguồn**.

### 21.1. Checklist triển khai theo từng bước

```text
1. Data inventory:
   - liệt kê nguồn chân lý, cacheable data, secrets, outbox

2. Policy:
   - namespace, key version, account scope
   - maxEntryBytes, quota, high/low watermark, TTL
   - stale/expiration/permission rules

3. Implementation:
   - cache coordinator + single-flight
   - safe staging + catalog + eviction
   - bounded work, cancellation và lifecycle

4. Recovery:
   - missing file, orphan file, invalid manifest, disk full
   - startup reconciliation có giới hạn

5. Security:
   - account isolation, logout, no-store, key redaction
   - approved backup/retention scope

6. Tests:
   - units, integration, OS/device, fault injection
   - bytes thật, file handles, outbox/data source unaffected

7. Release:
   - đo hit/miss, bytes evicted, latency và lỗi
   - tune theo thiết bị và privacy policy
```

### 21.2. Thay đổi chính sách qua bản cập nhật

Giả sử ứng dụng chuyển cache `thumbnails-v2` sang `thumbnails-v3` vì đổi thuật toán crop. Có hai cách:

- **Versioned namespace:** tạo `v3`, phục vụ cache miss bằng cách xây từ nguồn hợp lệ; dọn `v2` dần theo batch.
- **Key schema version:** thay thành phần version của key; entries cũ tự không còn hit, cleanup chúng theo chính sách.

Không viết migration cache phức tạp bằng migration database nghiệp vụ nếu **cache có thể tái tạo**; thường invalidation/rebuild đơn giản và an toàn hơn. Nhưng nếu asset đã được quảng cáo là **offline package bắt buộc**, nó không còn giống cache thông thường và cần kế hoạch migration/persistence riêng.

### 21.3. Khi tỷ lệ miss tăng đột biến

Điều tra theo thứ tự:

1. **Có đổi cache key/version** mà không mong muốn?
2. TTL có bị đặt quá ngắn, hoặc đồng hồ thiết bị sai?
3. Có tạo một instance cache mới mỗi lần screen khởi tạo?
4. High/low watermark có quá sát nhau gây eviction liên tục?
5. Một nhóm file lớn có đẩy hot thumbnails ra khỏi cache?
6. Cache có bị clear liên tục do logout/auth refresh sai chính sách?
7. OS có dọn disk cache do thiết bị thiếu dung lượng?
8. HTTP server có đổi `Cache-Control`, `ETag` hoặc `Vary`?
9. Có cache stampede do nhiều composables/cells request cùng key?
10. Có invalidation đúng mà dữ liệu source đổi nhanh hơn trước?

Đừng sửa bằng cách tăng quota lên vô hạn. Một cache quá lớn có thể tăng disk pressure, tốn dữ liệu backup không cần thiết hoặc rò data nếu policy phân vùng chưa đúng.

### 21.4. Khi dung lượng app vẫn tăng dù cache có quota

Kiểm tra **tổng dung lượng**, không chỉ thư mục tự quản:

```text
App usage =
    business database + journals/WAL
    original attachments and exports
    custom thumbnail/preview caches
    OkHttp/URLCache/image-library caches
    temporary partial downloads
    logs/crash artifacts
    other app-owned files
```

Tệp journal/WAL của SQLite có thể tạm sử dụng thêm dung lượng theo engine/configuration; **không xóa trực tiếp file WAL** để “dọn cache”. Với thư viện có disk cache riêng, dùng APIs chính thức để quản lý nếu được hỗ trợ. Một entry bị xóa khỏi catalog nhưng vẫn còn file trên disk làm usage thực không giảm; cần reconciliation.

### 21.5. Khi người dùng nói “đã xóa cache mà vẫn thấy ảnh”

Có thể:

- UI đang giữ bitmap trong memory dù disk cache đã xóa.
- Ảnh vừa được tạo lại từ file gốc.
- Network fetch đã hoàn tất và ghi cache mới.
- Một SDK khác có cache riêng.
- Ảnh thực ra nằm trong thư mục persistent vì do user lưu, **không thuộc cache**.

UX nên giải thích đúng: **“Xóa bộ nhớ đệm sẽ không xóa ảnh và phiếu đã lưu.”** Đừng cố xóa persistent originals chỉ để làm số cache hiển thị bằng 0.

### 21.6. Khi xóa cache gây mất hình khi offline

Nếu sản phẩm cam kết **ảnh vẫn xem được offline**, hãy phân loại lại:

1. Ảnh có phải bản gốc đã tải và được **cam kết** giữ?
2. Người dùng có chủ động chọn “Tải để sử dụng ngoại tuyến” không?
3. Có yêu cầu backup/retention và storage quota riêng cho offline package?
4. Có thể hiển thị placeholder hay phải khóa action khi ảnh vắng mặt?

Một cách thiết kế là tách:

```text
PersistentOfflineAssets:
    các ảnh/tài liệu đã được user chọn giữ offline
    quota/quy tắc gỡ riêng, UX có cảnh báo

CacheAssets:
    thumbnail/preview có thể tái tạo, TTL/LRU
    được phép tự động evict
```

**Đừng “pin” vô hạn file trong cache** chỉ để né yêu cầu durability. Hãy thay đổi loại lưu trữ và giao diện quản lý tài nguyên offline.

## 22. Checklist cuối bài

Trước khi phát hành cơ chế cache, hãy kiểm tra các yêu cầu sau:

1. **Đã phân loại dữ liệu?** Phiếu, ảnh gốc, outbox, credential không bị xem là cache.
2. **Nguồn khôi phục rõ?** Biết cách tải/tạo lại mỗi entry được phép evict.
3. **Các cache được tách root?** Memory, thumbnails, previews, HTTP cache, temp exports có owners phù hợp.
4. **Có chính sách theo namespace?** TTL, key, account scope, `maxEntryBytes`, quota và eviction.
5. **Đơn vị chính xác?** MiB/KiB/bytes không bị dùng lẫn; tránh overflow phép cộng size.
6. **Có high/low watermark?** Tránh thrash khi usage dao động quanh quota.
7. **Có admission policy?** File quá lớn được bypass, staging không vượt giới hạn tùy tiện.
8. **Có tính cả file .partial?** Cleanup không bỏ quên downloads còn dang dở.
9. **Eviction đúng thứ tự?** Invalid/expired trước rồi LRU eligible.
10. **Có lease/coordination?** Không xóa file đang đọc hoặc đang ghi.
11. **Cleanup chỉ đụng cache root?** Tên file nội bộ, canonical path và symlink checks.
12. **Có recovery sau crash?** Metadata thiếu file, orphan, partial và stale catalog được xử lý như cache miss.
13. **Không chạy I/O nặng trên UI?** Batch/dispatcher/actor và scheduler phù hợp.
14. **Memory cache có thể mất?** UI rebuild khi NSCache/LruCache evict.
15. **HTTP directives được tôn trọng?** `no-store`, `no-cache`, `private`, `Vary`, `ETag`, `304`.
16. **Không dùng TTL làm phân quyền?** Tài khoản, tenant và logout vẫn được kiểm soát.
17. **Xóa cache không xóa credential?** Session manager và secure storage có policy riêng.
18. **Xóa cache không xóa dữ liệu offline?** Form + outbox và ảnh gốc vẫn còn qua restart.
19. **Có quy tắc khi low disk?** Ưu tiên dọn cache, không báo SavedLocally trước DB commit.
20. **Có giới hạn concurrent fetch?** Single-flight và cancellation theo subscribers.
21. **Không xóa file nội bộ của thư viện?** Dùng API OkHttp/URLCache hoặc owner phù hợp.
22. **Backup/restore đã xét?** Disk cache có thể mất, persistent data vẫn recover được.
23. **Metrics đủ và riêng tư?** Hit/miss/bytes/rebuild latency, không log signed URLs/token.
24. **Đã test trên thiết bị yếu?** Cache eviction, memory pressure, disk full, process death, offline.
25. **Đã test đa cửa sổ và đổi tài khoản?** Không lẫn cache hoặc dữ liệu A/B.
26. **Có kế hoạch thay đổi policy?** Versioned key/namespace, gradual cleanup và đo sau rollout.

**Điểm cần nhớ:** Cache là một **lớp tăng tốc có thể mất**, không phải nơi cất bản duy nhất của dữ liệu người dùng. Thiết lập chính sách tốt phải trả lời **cache được phép giữ gì, trong bao lâu, tối đa bao nhiêu bytes và theo account nào**; thuật toán dọn phải kiểm soát **expired → LRU, high/low watermark, active leases, file paths và crash recovery**. Trên Android có thể phối hợp `LruCache`, OkHttp `Cache` và `cacheDir`; trên iOS là `NSCache`, `URLCache` và `Caches` directory. Dù dùng cơ chế nào, **dọn cache chỉ được làm giảm chi phí tái tạo**, không làm mất phiếu, ảnh gốc, outbox, credentials hoặc quyền riêng tư của người dùng.





