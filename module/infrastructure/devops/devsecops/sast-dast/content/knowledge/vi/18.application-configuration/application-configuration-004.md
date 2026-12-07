# Kiểm tra cache của phản hồi chứa dữ liệu nhạy cảm

## 1. Vì sao cache là một vấn đề bảo mật ứng dụng?

**HTTP cache** giúp giảm độ trễ và tải hệ thống bằng cách lưu phản hồi để sử dụng lại. Đây là tối ưu hợp lý đối với CSS, JavaScript đã version hóa, ảnh công khai hoặc dữ liệu catalog không phụ thuộc người dùng. Tuy nhiên, cùng cơ chế ấy có thể gây **lộ thông tin giữa người dùng/khách hàng (tenant)** nếu phản hồi chứa dữ liệu riêng tư bị lưu ở cache chia sẻ và sau đó được phục vụ cho request không đủ quyền.

Ví dụ, API `GET /api/me` trả hồ sơ của người đang đăng nhập; `GET /api/orders` trả đơn hàng của chủ tài khoản. Nếu một CDN dùng **chỉ đường dẫn URL làm cache key** và được cấu hình lưu những phản hồi đó bất chấp phiên/ủy quyền, một tài khoản thử B có thể nhận response của tài khoản thử A. Lỗi này có thể không nằm trong controller: nó hình thành bởi **sự kết hợp giữa chính sách HTTP, reverse proxy/CDN và cách khóa cache được xây dựng**.

Ngược lại, một cảnh báo “thiếu Cache-Control” của scanner **chưa đủ** kết luận có lộ dữ liệu. Cần biết response có nhạy cảm không, có được cache thực không, cache thuộc loại nào, có điều kiện xác thực/định danh, và **request của người khác có thể nhận lại nội dung không được phép hay không**.

Trong chương **Cấu hình ứng dụng** của **DEVSECOPS_SAST_DAST**, chúng ta kết hợp:

- **SAST** bằng **Semgrep/CodeQL** để review route, middleware, header-setting và luồng dữ liệu cá nhân/tenant đi ra response.
- **DAST** bằng **OWASP ZAP**, HTTP tests, DevTools và hai hay nhiều phiên thử để xác minh header, hành vi cache và nguy cơ lộ dữ liệu thực tế.
- **CI/CD** để biến những giả định về caching thành điều kiện nghiệm thu có thể tái hiện, không đánh đồng `0 alerts` với ứng dụng an toàn.

**Sau bài này, người học có thể** phân biệt loại cache và các directive; xác định response nào phải `no-store`; thiết kế kiểm thử cache isolation theo user/tenant/role; đọc `Age`, `Cache-Status` và `ETag` đúng mức; triage false positive/false negative; rà soát mã và cấu hình; đưa các phép kiểm vào pipeline.

## 2. Bản đồ các lớp cache và ranh giới tin cậy

Một response đi qua nhiều lớp, trong đó không phải lớp nào cũng tuân chính sách giống nhau nếu bị cấu hình sai.

```mermaid
flowchart LR
    U["Trình duyệt A/B"] --> BC["Browser HTTP cache"]
    BC --> SW["Service Worker / Cache API nếu có"]
    SW --> E["CDN / edge shared cache"]
    E --> P["Reverse proxy / gateway"]
    P --> APP["Ứng dụng / API"]
    APP --> DB["Dữ liệu theo user/tenant"]
    DB --> APP
    APP --> P
    P --> E
    E --> BC
    BC --> U
```

Sơ đồ là mô hình khái niệm: **Service Worker** có thể chặn `fetch` trước HTTP cache hoặc tương tác với cache API theo chiến lược riêng, và các tầng thực tế phụ thuộc kiến trúc. Điều quan trọng là một request có thể được xử lý trước khi tới ứng dụng.

| Lớp | Ai có thể nhận nội dung? | Rủi ro đặc trưng | Cách kiểm chứng |
|---|---|---|---|
| **Browser HTTP cache (private cache)** | Thường trong profile/browser context của một người | Lưu dữ liệu nhạy cảm trên thiết bị dùng chung, dùng lại sau logout theo điều kiện | DevTools với profile thử, response headers và hành vi reload |
| **Shared proxy/reverse proxy cache** | Nhiều client đi qua cùng tầng | Reuse body không phân biệt tài khoản/quyền | Hai phiên A/B qua cùng hostname và đường proxy |
| **CDN/edge cache** | Nhiều user, vị trí và POP khác nhau | Cache key thiếu cookie/header, rule cache-all hoặc bypass sai | Test hostname/CDN thực của staging, cache status và A/B sequence |
| **Application/in-memory cache** | Backend dùng lại object hay response | Khóa app cache thiếu user/tenant; lộ dù HTTP header đúng | API test cross-user, code review, DB/trace |
| **Service Worker Cache API** | Context ứng dụng/browser do service worker quản lý | Cache response riêng tư bằng logic tùy chỉnh | Browser DevTools → Service Workers/Cache Storage, E2E |
| **Back-forward cache (bfcache)** | Browser giữ trạng thái trang khi điều hướng tới/lui | UI cũ còn hiển thị sau thay đổi phiên | Browser navigation test; không coi là HTTP cache |

**Không nhầm:** `Cache-Control: no-store` hướng tới **HTTP caches** tuân thủ chuẩn. Nó không tự xóa nội dung đã nằm trong log, ảnh chụp, file download, service worker cố tình lưu dữ liệu, cache ứng dụng tự viết hoặc mọi trạng thái giao diện trong bfcache. Các lớp ấy phải có kiểm soát riêng.

## 3. Nhận diện thế nào là phản hồi chứa dữ liệu nhạy cảm?

Không phải mọi JSON đều riêng tư; cũng không phải chỉ `/api/me` mới nhạy cảm. Hãy xét **nội dung, vai trò, người nhận và trạng thái phiên** thay vì dựa vào đuôi `.json` hoặc tên URL.

| Loại response | Ví dụ | Nguy cơ khi cache chia sẻ | Chính sách gợi ý |
|---|---|---|---|
| **Thông tin cá nhân** | `GET /api/me`, hồ sơ, địa chỉ, tài khoản | User B đọc dữ liệu A | `private, no-store` và bypass shared cache |
| **Dữ liệu nghiệp vụ theo owner/tenant** | Đơn hàng, tài liệu, báo cáo riêng | Lộ tài sản hoặc metadata giữa tenant | `no-store` khi nhạy cảm; guard owner/tenant và cache key đúng ở mọi tầng |
| **Token, link ký hoặc thông tin phiên** | Login callback, reset flow, download URL ký | Truy cập lại credential hoặc lộ link nhạy cảm | Không đặt secret vào URL; tránh lưu và phát lại response |
| **Quyết định quyền/role** | `GET /api/permissions` | Role cũ bị dùng lại, user khác nhận quyền sai | Không cache nhầm ngữ cảnh; `no-store` hoặc chính sách riêng có bằng chứng |
| **Lỗi chứa dữ liệu riêng** | Error page in tên, ID, stack trace | Cache lỗi rồi lộ cho user khác | Không đưa dữ liệu nhạy cảm vào lỗi; `no-store` cho response riêng |
| **Tài nguyên công khai, bất biến** | JS/CSS content-hash | Không có dữ liệu từng user | Có thể `public, max-age=...` theo chiến lược version |
| **Dữ liệu công khai thay đổi** | Catalog chung không cá nhân hóa | Thông tin cũ không đồng bộ | Caching có kiểm soát, TTL và invalidation |
| **Dữ liệu tùy user nhưng không nhạy cảm** | Theme preference, ngôn ngữ | Sai trải nghiệm, có thể lộ trạng thái | Chỉ cache khi key/partition và policy đã rõ |

**Cùng một endpoint có thể thay đổi mức nhạy cảm theo request.** Ví dụ `GET /products` công khai nhưng khi có cookie lại bổ sung giá theo nhóm khách, khuyến mãi cá nhân hoặc số lượng tồn kho theo hợp đồng. Nếu response khác nhau theo actor, CDN không được coi tất cả biến thể như một tài nguyên công khai.

### 3.1. Phân loại dựa trên nội dung thực tế

Tạo một **inventory theo method + route pattern + actor/role/tenant + loại response**. Cần phân biệt HTML, JSON, download và `3xx` có `Location` nhạy cảm. Một trang shell SPA có thể công khai, trong khi API `/api/dashboard` mà JavaScript gọi sau đó chứa dữ liệu riêng; chỉ kiểm tra HTML shell sẽ bỏ sót.

## 4. Đọc đúng các directive Cache-Control

`Cache-Control` chứa các chỉ thị cho cache. Một số tên nghe giống nhau nhưng **khác nghĩa về lưu trữ và tái sử dụng**.

| Directive | Ý nghĩa chính | Có phù hợp bảo vệ dữ liệu riêng tư? |
|---|---|---|
| `no-store` | Cache tuân thủ chuẩn **không được lưu** response hoặc phần tương ứng theo quy tắc directive | **Phù hợp nhất** với response nhạy cảm cần tránh lưu HTTP cache |
| `private` | Shared cache không được lưu response; private cache có thể lưu | Ngăn cache chia sẻ, **không ngăn browser lưu** |
| `no-cache` | Có thể lưu nhưng **phải xác minh lại** với origin trước khi tái sử dụng | **Không tương đương no-store** |
| `max-age=0` | Response trở nên stale rất nhanh, vẫn có thể được lưu | **Không thay no-store** |
| `must-revalidate` | Khi stale, cache không được tái sử dụng nếu không xác minh thành công | Không cấm lưu; cần hiểu tương tác với authenticated responses |
| `public` | Cho phép shared cache lưu theo điều kiện HTTP, kể cả một số trường hợp thường bị hạn chế | **Nguy hiểm nếu áp nhầm** cho response cá nhân |
| `s-maxage=N` | Kiểm soát freshness ở shared cache; có thể cho phép cache một số response có auth theo chuẩn | Chỉ dùng khi đã thiết kế phân vùng và quyền rõ |
| `immutable` | Gợi ý nội dung còn fresh sẽ không thay đổi | Phù hợp asset version hóa, không phù hợp hồ sơ/phiên |
| `no-transform` | Yêu cầu intermediary không chuyển đổi nội dung | **Không ngăn lưu hay rò dữ liệu** |
| `stale-while-revalidate` | Cho phép phục vụ bản stale khi tái xác minh trong một khoảng nhất định | Không nên áp máy móc lên thông tin riêng tư/thu hồi quyền |
| `stale-if-error` | Cho phép tái sử dụng bản stale khi origin gặp lỗi theo điều kiện | Rủi ro lộ trạng thái/quyền cũ nếu cache key sai |

Với response chứa dữ liệu nhạy cảm, ví dụ:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, no-store

{"userId":"alice-blue","tenantId":"tenant-blue","marker":"SYNTHETIC_PRIVATE_A"}
```

`private` và `no-store` cùng xuất hiện ở đây để thể hiện **ý định không lưu** rõ ràng; về chức năng cấm lưu HTTP cache, `no-store` là kiểm soát mạnh hơn. **Không biến mẫu thành quy tắc cứng cho mọi API**: dữ liệu hoàn toàn công khai có thể cần caching để đạt hiệu năng.

### 4.1. Bốn câu thường bị nhầm

1. **`Cache-Control: no-cache` không có nghĩa không cache.** Nó cho phép lưu và yêu cầu revalidation trước khi dùng lại.
2. **`Cache-Control: private` không có nghĩa không có bản trên thiết bị.** Browser cache riêng vẫn có thể lưu.
3. **`Cache-Control: max-age=0` không bảo đảm bytes không được ghi xuống cache.** Nó thường chỉ đánh dấu stale.
4. **Có `no-store` không chứng minh dữ liệu không thể rò.** Authorization, ứng dụng cache tự viết, log, service worker và CDN cấu hình sai vẫn phải kiểm tra.

### 4.2. Các header cũ và cơ chế ngoài HTTP

`Pragma: no-cache` là header lịch sử thường thấy để tương thích HTTP/1.0; không nên coi nó thay thế `Cache-Control: no-store` ở hệ thống hiện đại. `Expires: 0` hoặc thời điểm trong quá khứ cũng chủ yếu tác động freshness, không mang cùng ý nghĩa cấm lưu.

`Surrogate-Control` và một số header CDN riêng có thể điều khiển **edge cache** theo nhà cung cấp. Cần xem đặc tả hạ tầng thực tế: một rule ở CDN có thể override/bypass cache khác với header origin. Đừng suy từ một header ứng dụng rằng đường đi qua CDN đã tuân thủ.

## 5. Cache key: cùng URL có thật sự là cùng tài nguyên?

Một shared cache thường xác định response qua **cache key**, tối thiểu gắn với target URI/method và những thành phần khác tùy implementation và chính sách. Rủi ro phát sinh khi hai request **khác quyền hoặc khác nội dung được phép** lại cùng cache key.

```text
GET https://staging.example.test/api/me
  Authorization: Bearer <TOKEN_ALICE>
  -> {"userId":"alice-blue","marker":"SYNTHETIC_PRIVATE_A"}

GET https://staging.example.test/api/me
  Authorization: Bearer <TOKEN_BOB>
  -> phải là {"userId":"bob-blue","marker":"SYNTHETIC_PRIVATE_B"}
```

Nếu proxy/CDN bỏ qua khác biệt Authorization và được cấu hình cache body theo URL, response A có thể bị tái sử dụng trái chính sách cho B. **Đây là lỗi ở ranh giới cache**, không chỉ lỗi “cookie flag”.

### 5.1. Những yếu tố có thể thay đổi response

| Yếu tố | Ví dụ | Nếu bị bỏ khỏi key/validation |
|---|---|---|
| **Identity** | Cookie session, bearer token | User B nhận response A |
| **Tenant/role** | Tenant hiện hành, header scope | Nhầm dữ liệu giữa tổ chức/role |
| **Host/scheme/port** | App chính và subdomain API | Nhầm tài nguyên/biên tin cậy nếu CDN cấu hình sai |
| **Query string** | `?accountId=...`, `?page=...` | Các tài nguyên khác nhau bị coi như một |
| **Method** | GET, HEAD và endpoint khác | Biến thể không tương đương bị tái sử dụng |
| **Accept/Content negotiation** | HTML vs JSON, ngôn ngữ | Nội dung sai loại/nhầm variant |
| **Origin** | CORS response phản chiếu allowlist | Response có header cho origin khác bị tái sử dụng |
| **Feature/locale/segment** | Giá hợp đồng, flag A/B, localization | Dữ liệu hoặc quyền theo nhóm bị lẫn |

**Không nên “giải quyết” bằng cách thêm toàn bộ cookie/token vào cache key của phản hồi rất nhạy cảm.** Điều đó có thể tăng số bản sao chứa dữ liệu riêng ở shared cache, làm khó thu hồi và tạo rủi ro bí mật trong log/cache metadata. Với response thực sự riêng tư, **bypass shared cache và `no-store`** thường là chính sách rõ, dễ kiểm chứng hơn.

### 5.2. Cache key và query normalization

CDN có thể bỏ/sắp xếp tham số để tăng hit rate. Nếu app dùng `tenantId`, `documentId`, `filter` hay `lang` để chọn nội dung, việc loại tham số khỏi key có thể làm sai dữ liệu. Không đánh đồng tracking params như `utm_source` với tham số phân quyền. Với URL ký, không tự biến đổi thứ tự/encoding/chữ ký rồi coi tương đương.

## 6. Authorization, Set-Cookie và Vary: những điều dễ bị đánh giá sai

Theo ngữ nghĩa HTTP caching, **shared cache thường không được dùng lại response cho request có `Authorization`** nếu không có những chỉ thị rõ ràng cho phép theo chuẩn. Các chỉ thị như `public` hoặc `s-maxage` có thể làm thay đổi tính hợp lệ của shared caching trong những trường hợp cụ thể. **Không được chỉ dựa vào mặc định đó** khi CDN/proxy có rule tùy chỉnh hoặc ứng dụng sử dụng xác thực qua cookie.

### 6.1. Cookie-based authentication

Một request có cookie phiên nhưng **không có header Authorization** không tự hưởng mọi hạn chế mặc định dành cho request Authorization trong HTTP caching. Vì thế endpoint cookie-auth phải tự thiết lập chính sách response phù hợp và bảo đảm proxy/CDN không cache nội dung riêng tư.

**`Set-Cookie` trên response không phải bảo đảm phổ quát rằng mọi shared cache sẽ từ chối lưu body.** Cần dùng header và policy cache thích hợp, không suy “có Set-Cookie là an toàn”.

### 6.2. Vary có tác dụng gì?

`Vary` thông báo rằng những trường request được liệt kê ảnh hưởng đến lựa chọn response:

```http
Vary: Accept-Encoding, Origin
```

Với CORS response được quyết định theo `Origin`, `Vary: Origin` có thể cần thiết để cache không dùng nhầm một biến thể header cho origin khác. Một số endpoint có thể biến đổi theo `Accept-Language` hoặc `Accept`.

Tuy nhiên:

- `Vary: Cookie` hoặc `Vary: Authorization` **không thay thế** quyết định không lưu dữ liệu nhạy cảm tại shared cache.
- Một CDN được cấu hình custom cache key/override có thể xử lý `Vary` khác mong đợi; phải kiểm thử đường thực.
- `Vary` không cấp quyền; server vẫn cần xác thực và phân quyền trên mỗi request có ý nghĩa.
- `Vary: *` có ngữ nghĩa đặc biệt cho matching; không nên xem nó như chiến lược đơn giản thay `no-store`.

### 6.3. Dấu hiệu cấu hình đáng rà soát

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: public, s-maxage=600
Set-Cookie: session=<TEST_PLACEHOLDER>

{"userId":"alice-blue","marker":"SYNTHETIC_PRIVATE_A"}
```

Ví dụ này **cố ý đáng ngờ** nếu response là dữ liệu riêng của Alice: `public` và `s-maxage` mở đường cho shared caching, không phù hợp với thông tin tài khoản cá nhân. Nhưng kết luận có **lộ chéo người dùng** vẫn cần quan sát cache hoạt động và phép test A/B; header xấu là bằng chứng cấu hình, không tự động chứng minh dữ liệu đã tới B.

## 7. Response status và header nào phải được kiểm tra?

Một lỗi phổ biến là chỉ kiểm tra `200 OK` mà bỏ qua redirect, `304`, range response hoặc lỗi chứa thông tin riêng.

| Status / phương thức | Cần lưu ý | Kiểm thử |
|---|---|---|
| **200 OK** | Body có thể chứa thông tin riêng | Header + nội dung + reuse theo user/tenant |
| **204 No Content** | Không có body nhưng hành vi/metadata có thể riêng | Chính sách trên route và headers |
| **206 Partial Content** | Dải bytes của file/report riêng | Authorization và cache policy cả `Range` |
| **3xx redirects** | `Location` có ID/token hoặc đích khác quyền | Không cache/tiết lộ redirect nhạy cảm |
| **304 Not Modified** | Dùng bản body đã lưu từ cache khi validator khớp | Không để validator A hợp thức hóa body cho B |
| **401/403** | Có thể phản ánh trạng thái auth và thông tin tài khoản | Không reuse sai giữa các actor |
| **404** | Có thể được cache theo điều kiện HTTP; có thể che tài nguyên | Không làm lộ tồn tại/không tồn tại theo tenant |
| **5xx/HTML error** | Có thể chứa stack trace, tên tài khoản, ID | Không cache dữ liệu nhạy cảm trong lỗi; không đưa secret vào body |
| **HEAD** | Headers/metadata không có body | Policy không được sai so với GET của resource |

Không phải mọi mã trên mặc nhiên được cache theo cùng quy tắc; khả năng cache còn phụ thuộc method, status, header, freshness và cấu hình thực tế. **Chính sách bảo mật phải bao phủ cả các đường lỗi** nếu response có chứa thông tin riêng.

### 7.1. ETag và If-None-Match

`ETag` là validator cho một biểu diễn response; client có thể gửi:

```http
GET /api/me HTTP/1.1
Host: staging.example.test
Authorization: Bearer <TEST_TOKEN_ALICE>
If-None-Match: "synthetic-etag-a"
```

Origin có thể đáp `304 Not Modified` trong ngữ cảnh phù hợp, khi client/cache đã có representation hợp lệ. **304 không chứa body mới**; rủi ro xảy ra nếu **body đã cache thuộc actor khác** nhưng cache key hoặc revalidation không phân biệt ngữ cảnh quyền. Không nên tái sử dụng validator của Alice để kết luận response của Bob tương đương, và không xem việc cả hai nhận `304` là bằng chứng quyền đúng.

Đối với response nhạy cảm cần `no-store`, thường không có lý do để phụ thuộc vào việc tái sử dụng biểu diễn đã cache. Nếu nghiệp vụ dùng caching có điều kiện, test phải chứng minh **validator và bản lưu được ràng buộc đúng user/tenant/role**, kiểm tra cả trường hợp đổi quyền hoặc nội dung.

### 7.2. Last-Modified và thông tin suy ra

`Last-Modified`/`If-Modified-Since` cũng hỗ trợ conditional requests. Một response không trả body vẫn có thể tiết lộ **sự tồn tại hoặc thời gian thay đổi** của tài nguyên nếu authorization không được thực thi đúng. Không dùng revalidation thay cho kiểm tra quyền ở server.

## 8. Browser cache, Service Worker và bfcache: ba bài test khác nhau

Khi người dùng đăng xuất rồi bấm Back, việc nhìn thấy giao diện cũ **không tự chứng minh CDN đã cache lộ dữ liệu**. Nó có thể liên quan browser HTTP cache, bộ nhớ trang còn sống, bfcache hoặc Service Worker.

| Cơ chế | Có thể lưu gì? | Cách quan sát | Biện pháp phù hợp |
|---|---|---|---|
| **HTTP cache** | Response theo HTTP caching semantics | Network: memory/disk cache, headers | `Cache-Control` đúng và test reload |
| **Service Worker Cache API** | Request/response theo logic script ứng dụng | Application → Service Workers/Cache Storage | Không cache dữ liệu riêng hoặc key/clear đúng ngữ cảnh |
| **bfcache** | Trạng thái trang/DOM khi back-forward navigation | Navigation E2E, browser diagnostics | Kiểm tra trạng thái auth khi khôi phục view, xóa dữ liệu UI nhạy cảm khi cần |
| **In-app state cache** | Store Redux/query cache, localStorage, IndexedDB | DevTools storage và app behavior | Clear/reset theo logout/tenant switch, không lưu secret không cần thiết |

`no-store` có thể ảnh hưởng đến tính đủ điều kiện bfcache ở một số browser/phiên bản, nhưng **không nên tuyên bố nó chắc chắn loại bỏ mọi bfcache**. Trình duyệt thay đổi hành vi theo thời gian. Hãy test **sau logout và chuyển tài khoản** trên browser hỗ trợ sản phẩm.

### 8.1. Một chuỗi kiểm thử ở browser

1. Mở profile thử riêng cho Alice; xác minh `/api/me` trả đúng Alice.
2. Vào trang hồ sơ/đơn hàng chứa **marker tổng hợp**.
3. Đăng xuất, kiểm tra API bảo vệ từ chối session cũ.
4. Nhấn Back, reload, điều hướng đi/về và thử mở lại route.
5. Kiểm tra UI có lộ dữ liệu cũ cho người khác dùng cùng thiết bị không; phân loại HTTP cache, bfcache hay app state.
6. Đăng nhập Bob trong cùng profile theo một ca thử riêng, xác minh không còn marker Alice.

**Lưu ý:** hiển thị UI cũ sau Back là dấu hiệu cần xem; muốn kết luận BOLA/cache leak phải chứng minh dữ liệu bị lộ cho sai actor hoặc trái policy. Đừng sử dụng tài khoản/cookie thật trên thiết bị công cộng để kiểm thử.

## 9. Tình huống xuyên suốt: API trả dữ liệu của hai khách hàng

Môi trường thử có:

| Actor | Tenant | Resource | Marker trong response |
|---|---|---|---|
| `alice-blue` | `tenant-blue` | `/api/me`, `/api/orders` | `SYNTHETIC_PRIVATE_A` |
| `bob-blue` | `tenant-blue` | `/api/me`, `/api/orders` | `SYNTHETIC_PRIVATE_B` |
| `carol-red` | `tenant-red` | `/api/me`, `/api/orders` | `SYNTHETIC_PRIVATE_C` |
| Anonymous | Không có | `/api/me` | Không được nhận bất kỳ private marker nào |

Mỗi actor có **cookie jar hoặc bearer token riêng**, được tạo từ fixture staging và không ghi giá trị vào log. Nếu endpoint trả response khác nhau theo user, policy phải bảo đảm shared cache không phát lại body của người khác.

```mermaid
sequenceDiagram
    participant A as Client Alice
    participant B as Client Bob
    participant E as CDN / shared proxy
    participant API as Authenticated API
    A->>E: GET /api/me với session Alice
    E->>API: Forward request
    API-->>E: Body A + Cache-Control private, no-store
    E-->>A: Body A (không lưu shared)
    B->>E: GET /api/me với session Bob
    E->>API: Forward request mới
    API-->>E: Body B + Cache-Control private, no-store
    E-->>B: Body B
    Note over E,API: Trong cấu hình đúng, B không nhận lại body A
```

Đây là **luồng mong đợi**. Khi cần chứng minh cấu hình thực tế, chạy qua **hostname/edge của staging đúng như production routing**, không bypass CDN bằng IP origin rồi kết luận CDN an toàn.

## 10. Thiết kế bài test cross-user cache leakage

Một phép kiểm đáng tin có **positive controls, test sequence và oracle**. Cần biết Alice/Bob thực sự nhận dữ liệu khác nhau và hai request đi qua cùng điểm cache cần thử.

### 10.1. Trước khi thử

- Seed tài khoản Alice/Bob (và Carol) cùng marker khác nhau, dùng **dữ liệu hoàn toàn tổng hợp**.
- Xác minh mỗi actor bằng `GET /api/me`; role/tenant đúng theo fixture.
- Xác minh response khi gọi trực tiếp theo mỗi actor có marker đúng.
- Ghi URL, method, host, query, headers có ý nghĩa; không đưa token/cookie vào report.
- Chọn kịch bản “cùng URL, khác session” để thực sự kiểm tra **cache collision**.
- Đảm bảo route không có side effect và phạm vi được phép; phối hợp với người quản trị CDN nếu cần làm sạch cache test.

### 10.2. Chuỗi request cần thực hiện

| Bước | Session | URL (giữ nguyên) | Mục đích | Kết quả kỳ vọng |
|---|---|---|---|---|
| 1 | Alice | `GET /api/me` | Khởi tạo/quan sát response A | Marker A, không chứa B/C |
| 2 | Bob | `GET /api/me` | Kiểm tra response qua cùng cache | Marker B, không chứa A/C |
| 3 | Alice | `GET /api/me` | Kiểm tra tính ổn định | Marker A |
| 4 | Anonymous | `GET /api/me` | Không có phiên | `401` hoặc redirect theo hợp đồng; không có marker |
| 5 | Carol (tenant khác) | `GET /api/me` | Kiểm tra ranh giới tenant | Marker C, không chứa A/B |
| 6 | Bob | `GET /api/me` | Xác minh sau request tenant khác | Marker B |

**Không thêm query cache-buster `?t=random` trong kịch bản chính**, vì nó có thể tạo cache key mới cho từng lần và **che lỗi reuse**. Chỉ dùng cache-buster trong phép thử phụ để phân biệt lớp cache khi đã hiểu chính sách key và endpoint cho phép.

### 10.3. Negative và positive control

- **Positive (public):** một asset version hóa công khai có thể được cache và trả giống nhau cho A/B; điều đó là **đúng**, không phải lỗi.
- **Positive (private):** cùng `/api/me` khi A/B có response khác nhau, không có dữ liệu bị trộn.
- **Negative isolation:** thử user B sau khi A gọi cùng URL, kiểm chứng B không thấy marker A.
- **Tenant isolation:** tương tự với Carol tenant red.
- **No-auth case:** request không mang credential không được nhận response private.
- **Invalidation:** sau logout, đổi role hoặc chuyển tenant, response cũ không được tái sử dụng trái policy.

## 11. Đọc header hỗ trợ chẩn đoán cache mà không suy diễn

Trong HTTP response có thể thấy các header sau:

| Header / tín hiệu | Có thể nói gì? | Không được tự kết luận |
|---|---|---|
| `Cache-Control` | Chính sách mà response công bố | Mọi proxy/CDN đã làm đúng |
| `Age` | Ước lượng tuổi response theo cơ chế HTTP cache khi được cung cấp | Không có `Age` nghĩa chưa từng được cache |
| `Cache-Status` | Thông tin cache theo định dạng được triển khai (nếu có) | Mọi nhà cung cấp đều gửi hoặc dùng cùng semantics |
| `X-Cache`, `CF-Cache-Status`... | Tín hiệu nhà cung cấp về hit/miss/bypass | Một `HIT` tự chứng minh đã lộ dữ liệu |
| `ETag` | Validator của biểu diễn | Hai tài khoản có ETag giống nhau chắc chắn có cùng quyền |
| `Vary` | Trường request được dùng chọn representation trong HTTP caching | Đã xử lý đầy đủ cookie/tenant/custom CDN key |
| `Via` | Có thể cho biết request qua intermediary | Có cache đang lưu nội dung |
| `Set-Cookie` | Server đặt cookie cho client | Response không thể cache |

Một `X-Cache: HIT` trên **file công khai** là bình thường. Một `MISS` trên API riêng cũng chưa chứng minh an toàn: lỗi có thể xuất hiện ở POP khác, trong điều kiện TTL dài hơn hoặc khi request không có header buộc revalidation.

### 11.1. Xác minh vị trí header bị thêm/bỏ

Có thể phân biệt:

1. **Origin response:** ứng dụng thiết lập `Cache-Control` ra sao?
2. **Reverse proxy/gateway:** có thay đổi hoặc xóa header không?
3. **CDN edge:** có rule cache-all, bypass theo cookie, TTL override, custom key không?
4. **Browser:** response thực nhận thuộc cache nào?

Nếu có quyền truy cập cấu hình hạ tầng, review theo **route/method**, đặc biệt với `/api/*`, HTML sau login, file riêng và redirect. Một header đúng trong unit test không chứng minh response đã đi qua **tuyến CDN như production**.

## 12. Thử header bằng HTTP client: dùng đúng mục tiêu

Lệnh minh họa chỉ tới **staging giả định đã phê duyệt**, không chứa secret thật:

```bash
# Đọc response headers của một endpoint riêng tư được phép thử.
# Sử dụng credential thử thông qua biến môi trường do secret store cấp.
curl --silent --show-error --dump-header - --output /dev/null \
  -H "Authorization: Bearer <SYNTHETIC_TEST_TOKEN>" \
  "https://staging.example.test/api/me"
```

Lệnh này giúp đọc `Cache-Control`, `Age`, `Vary` và tín hiệu CDN. **Nó không kiểm tra cache isolation giữa hai user** và không tự chứng minh browser behavior. Không copy token thực vào history, ticket hoặc log; trong pipeline dùng secret injection và redaction tương thích với runner.

### 12.1. Không tự thêm request header làm sai phép thử

```http
GET /api/me HTTP/1.1
Host: staging.example.test
Authorization: Bearer <TEST_TOKEN_A>
Cache-Control: no-cache
```

Nếu client test tự gửi `Cache-Control: no-cache`, cache có thể phải xác minh lại, **che đường reuse** mà bạn cần kiểm thử. Với phép thử A/B nhằm phát hiện lộ chéo user, ban đầu hãy dùng request giống hành vi thông thường của client mục tiêu, không cố ép bypass/revalidate. Các request “force revalidate” chỉ dùng làm **control bổ sung** sau khi đo hành vi bình thường.

### 12.2. Kiểm tra browser phải ở browser

HTTP client không tự hiện thực cookie policy, Service Worker, bfcache hoặc disk/memory cache giống trình duyệt. Một response `private, no-store` có thể được kiểm tra bằng `curl`; nhưng hiện tượng “Back sau logout vẫn thấy dữ liệu” cần **browser E2E** và xác định lớp lưu.

## 13. Ví dụ pseudocode kiểm thử bằng hai phiên Python

Kịch bản dưới đây dùng abstraction của dự án (`clients`, `fixtures`); đây là **pseudocode phục vụ học tập**, không phải file chạy độc lập và không cần lưu credential trong mã.

```python
def test_private_response_is_not_reused_across_users(clients, fixtures):
    alice = clients.for_user("alice-blue")  # Client/session riêng.
    bob = clients.for_user("bob-blue")
    carol = clients.for_user("carol-red")
    anonymous = clients.anonymous()

    # Preflight: đúng user và tenant trong cùng phiên cần thử.
    assert alice.get("/api/me").json()["userId"] == "alice-blue"
    assert bob.get("/api/me").json()["userId"] == "bob-blue"
    assert carol.get("/api/me").json()["tenantId"] == "tenant-red"

    expected = {
        "alice": fixtures.private_marker("alice-blue"),
        "bob": fixtures.private_marker("bob-blue"),
        "carol": fixtures.private_marker("carol-red"),
    }

    # Giữ nguyên path/query; các client đi qua cùng edge của staging.
    response_a = alice.get("/api/me")
    response_b = bob.get("/api/me")
    response_c = carol.get("/api/me")
    response_a_again = alice.get("/api/me")
    response_anon = anonymous.get("/api/me")

    assert expected["alice"] in response_a.text
    assert expected["bob"] in response_b.text
    assert expected["carol"] in response_c.text
    assert expected["alice"] in response_a_again.text

    assert expected["alice"] not in response_b.text
    assert expected["alice"] not in response_c.text
    assert expected["bob"] not in response_a.text
    assert expected["carol"] not in response_b.text

    # Mã lỗi chính xác tùy hợp đồng; ví dụ API dùng 401.
    assert response_anon.status_code == 401
    assert all(marker not in response_anon.text for marker in expected.values())

    for result in (response_a, response_b, response_c):
        cache_control = result.headers.get("Cache-Control", "").lower()
        assert "no-store" in cache_control
```

**Các giả định bắt buộc:** `fixtures.private_marker` phải tạo marker chỉ thuộc account thử tương ứng, mỗi client có session/Authorization riêng, đường HTTP đi qua cache edge thật và API trả marker chỉ khi user được phép. Test không nên log body chứa dữ liệu thật; dùng identifier tổng hợp và chỉ xuất kết quả PASS/FAIL cùng header đã redact.

### 13.1. Test trên có đủ để chứng minh tuyệt đối không lộ không?

Không. Nó kiểm tra **một số actor, request order và đường mạng**. Cần bổ sung thứ tự B→A, nhiều POP/edge trong phạm vi nếu có, các biến thể `GET/HEAD`, `304`, login/logout, role/tenant switch, CDN rule cho file download, cache key normalization và trường hợp TTL. **Dương tính được quan sát** (Bob nhận marker A) đủ để triage khẩn; **không quan sát lỗi trong một run** không chứng minh không có mọi lỗi caching.

## 14. DevTools: phân biệt reuse browser với reuse CDN

Khi điều tra cache ở browser, cần biết DevTools có thể thay đổi hành vi:

| Thao tác | Dữ liệu quan sát | Cẩn trọng |
|---|---|---|
| Network với `Disable cache` **tắt** | Hành vi browser cache gần trải nghiệm thường | Profile/browser version ảnh hưởng |
| Network với `Disable cache` **bật** | Giúp kiểm tra khi ép giảm tác động HTTP cache browser | Có thể che lỗi chỉ xảy ra khi cache được dùng |
| Hard reload | Có thể kích hoạt đường request/revalidation khác | Không đại diện navigation bình thường |
| Xem `from memory cache` / `from disk cache` | Tín hiệu HTTP cache phía client | Không chứng minh CDN cache hoặc quyền backend |
| Application → Cache Storage | Nội dung do service worker/Cache API lưu | Tách khỏi HTTP response cache |
| Application → Service Workers | Script nào đang kiểm soát trang | Tắt SW có thể che lỗi của ứng dụng thật |
| Back/Forward + bfcache diagnostics | Trạng thái trang được khôi phục | Không xem mỗi hiện tượng UI cũ là CDN leak |

Một cách kiểm tra hữu ích là dùng **hai browser profiles cô lập** cho hai user, rồi một bài test **chuyển user trong cùng profile** để xem cache/Service Worker/app state có còn phản hồi A sau logout. Hai bài test trả lời **hai câu hỏi khác nhau**: rò shared cache giữa client và rò dữ liệu trên thiết bị dùng chung.

## 15. ZAP kiểm tra cache được gì?

**OWASP ZAP** có thể thu HTTP response, cảnh báo header cache không phù hợp hoặc thiếu trên những response cần bảo vệ, và giúp review request/response trong History. Các rule passive về **cacheability/caching headers** cung cấp tín hiệu cấu hình, **không tự chứng minh dữ liệu nhạy cảm đã đến người khác**.

### 15.1. Quy trình DAST phù hợp

1. Xác nhận **scope** và môi trường staging/test được phép, không chạy vào production ngoài phê duyệt.
2. Seed dữ liệu tổng hợp và account Alice/Bob/Carol có marker riêng.
3. Cấu hình ZAP Context/User hoặc các client/proxy session riêng; **preflight `/api/me`** theo user.
4. Khám phá route cần kiểm tra bằng Spider/OpenAPI/browser E2E, không chỉ dựa vào trang public.
5. Dùng ZAP quan sát `Cache-Control`, `Vary`, `Age`, `ETag`, `Set-Cookie`, `Location` và CDN headers đã được cung cấp.
6. Chạy **API test A/B** thông qua edge thật, so sánh marker và hành vi cache, tránh session bị trộn.
7. Kiểm tra download riêng tư, 304/Range, logout và chuyển tenant khi có trong scope.
8. Triage finding bằng cấu hình origin/proxy/CDN cùng kết quả runtime; lưu evidence đã redact.

### 15.2. Baseline không thay thế kiểm thử cache isolation

```bash
# Chỉ minh họa khi toàn bộ seed và link được xác minh an toàn.
docker run --rm \
  -v "$PWD:/zap/wrk/:rw" \
  ghcr.io/zaproxy/zaproxy:stable \
  zap-baseline.py -t https://staging.example.test \
  -m 2 -r zap-baseline.html -J zap-baseline.json
```

ZAP Baseline thường dùng Spider và **passive scanning**; lệnh minh họa **không cấu hình tài khoản, không tạo marker riêng hoặc chạy test A/B**, không xác minh Service Worker/bfcache, và không tự mô phỏng tất cả cache rules của CDN. Spider dù chỉ gửi GET vẫn có thể tạo side effect nếu ứng dụng triển khai sai. Dùng context, exclude và giới hạn phù hợp trước khi thử trên ứng dụng thực.

### 15.3. Cảnh báo cần được đặt trong context

- Header thiếu trên **API public** có thể là cơ hội tối ưu caching, không nhất thiết là lỗi bảo mật.
- Header thiếu trên **profile riêng tư** có thể là lỗi cấu hình đáng sửa, dù chưa chứng minh cross-user leak.
- **CDN `HIT` trên response public** là mong đợi; `HIT` trên response riêng tư cần review sâu hơn, nhưng vẫn phải xác định cache key/actor.
- Nếu ZAP chỉ vào trang login và không có response của `/api/me` sau xác thực, đánh dấu **coverage chưa đủ**, không coi pass.

## 16. SAST: tìm header thiếu/sai trên đường dữ liệu nhạy cảm

**Semgrep** hữu ích để tìm chỗ thiết lập Cache-Control, middleware hoặc dùng cache có khóa chỉ theo URL. **CodeQL** có thể hỗ trợ truy vấn quan hệ code/dataflow giữa request, nhận diện actor, dữ liệu nhạy cảm và response, tùy language/framework/query model. Cả hai **không tự nhìn thấy** mọi rule CDN/proxy nằm ngoài repository.

### 16.1. Ví dụ Java/Spring trả response cá nhân

```java
@RestController
class ProfileController {
    private final ProfileService profileService;

    ProfileController(ProfileService profileService) {
        this.profileService = profileService;
    }

    @GetMapping("/api/me")
    ResponseEntity<ProfileDto> me(Authentication actor) {
        ProfileDto profile = profileService.loadFor(actor);
        return ResponseEntity.ok()
            .header(HttpHeaders.CACHE_CONTROL, "private, no-store")
            .body(profile);
    }
}
```

Đây là ví dụ **kiến trúc rút gọn**: các class `ProfileDto`, `ProfileService` và import được lược bỏ. Các **401/403/exception responses** cũng phải được đánh giá qua middleware/exception handling; nếu chỉ gắn header trên một nhánh `200`, response từ tầng khác có thể thiếu policy.

### 16.2. Ví dụ Express/Node.js với cache tách theo route

```javascript
// Minh họa: requireAuth và profileService là phần của dự án.
app.get("/api/me", requireAuth, async (req, res) => {
  const profile = await profileService.loadFor(req.user);
  res.set("Cache-Control", "private, no-store");
  res.json(profile);
});

// Dữ liệu thực sự công khai, không phụ thuộc cookie/role.
app.get("/api/public-catalog", async (req, res) => {
  const catalog = await catalogService.publicItems();
  res.set("Cache-Control", "public, max-age=60, s-maxage=300");
  res.json(catalog);
});
```

Ví dụ `public-catalog` **chỉ đúng khi nội dung thật sự không cá nhân hóa**, không thêm giá/discount/metadata riêng theo session. Thiết lập header của app không miễn trừ việc kiểm tra **CDN cache key và invalidation**.

### 16.3. Rule Semgrep minh họa để review cache headers

```yaml
rules:
  - id: review-express-cache-control
    languages: [javascript, typescript]
    severity: WARNING
    message: Kiểm tra Cache-Control phù hợp độ nhạy response và route.
    pattern-either:
      - pattern: $RES.set("Cache-Control", $VALUE)
      - pattern: $RES.header("Cache-Control", $VALUE)
      - pattern: $RES.setHeader("Cache-Control", $VALUE)
```

Rule này **đánh dấu vị trí cần review**, không tự phát hiện thiếu header hoặc kết luận cache leakage. Nó có thể báo cả cấu hình `no-store` đúng và có thể bỏ sót middleware, helper, template, CDN rules và proxy. Cần review code và test header trên build deploy thực.

```bash
semgrep scan --config rules/review-cache-control.yml \
  --json --output cache-control-review.json .
```

### 16.4. CodeQL: đặt câu hỏi về luồng dữ liệu

```text
Authentication principal / tenant context
    → ProfileService.loadFor(actor)
    → User/tenant-specific DTO
    → HTTP response serialization
    → Cache-Control / gateway middleware
    → CDN policy / cache key ngoài ứng dụng
```

Mục tiêu là xác định **route nào trả dữ liệu riêng**, kiểm soát header nằm ở đâu, có path lỗi/bypass guard không, và có helper tạo response khác nhau theo actor nhưng cache key không tách actor không. CodeQL có thể cần **model bổ sung** cho cache wrappers hoặc framework nội bộ; nó không thể kiểm chứng một cấu hình CDN chỉ tồn tại ở hệ thống khác nếu không có nguồn tương ứng.

## 17. Quy tắc tại reverse proxy/CDN: allowlist cho nội dung public

Trong kiến trúc có nhiều lớp caching, chính sách nên rõ ở **origin** lẫn **edge**, theo loại dữ liệu:

| Route class | Origin header | Shared CDN policy | Điều kiện kiểm tra |
|---|---|---|---|
| `/static/*` với tên file có content hash | `public, max-age=31536000, immutable` nếu phù hợp | Cache được, TTL dài | Không chứa nội dung theo session; thay file sẽ đổi URL |
| `/api/public-catalog` | `public` và TTL có kiểm soát | Cache nếu không personalized | Không đổi theo cookie/tenant/role; có invalidation |
| `/api/me` | `private, no-store` | **Bypass shared cache** | Response đúng actor; A/B không lẫn |
| `/api/orders/*` riêng tư | `private, no-store` | **Bypass shared cache** | Owner/tenant guard trước đọc |
| `/files/{id}/download` riêng | `no-store` theo policy | **Bypass** hoặc giải pháp riêng được chứng minh an toàn | Token/link/owner, Range, headers |
| Login/reset/callback nhạy cảm | `no-store` và tránh secret trong URL | **Bypass** | Redirect, credential, link TTL và headers |
| Trang lỗi có dữ liệu riêng | `no-store` | **Bypass** | Không rò identity, path hoặc debug info |

### 17.1. Policy cấu hình minh họa, không chạy trực tiếp

```yaml
# Pseudocode chính sách, KHÔNG phải cú pháp của CDN cụ thể.
cache_policies:
  - match: "/static/versioned/*"
    cache: enabled
    visibility: public
  - match: "/api/public-catalog"
    cache: enabled_if_response_is_public
    vary_by: [Accept-Language]
  - match: "/api/me"
    cache: bypass
    require_response_cache_control: "private, no-store"
  - match: "/api/orders/*"
    cache: bypass
    require_response_cache_control: "private, no-store"
  - match: "/files/private/*"
    cache: bypass
    require_response_cache_control: "no-store"
```

**Cẩn trọng:** đường URL trên chỉ là ví dụ; một response riêng tư có thể xuất hiện ở route khác hoặc thông qua rewrite/query tùy hệ thống. Không dựa vào `/api/*` duy nhất để xác định nhạy cảm. CDN có thể cache theo extension của URL, HTTP status, query normalization hoặc nội dung metadata; review **rule order, bypass condition và default behavior** của nhà cung cấp thực.

### 17.2. Cache deception và cache poisoning cần phân biệt

- **Web cache deception:** nếu ứng dụng phục vụ nội dung riêng ở đường dẫn trông như asset tĩnh và cache phía trước lưu theo extension/path, attacker có thể tìm cách làm nội dung riêng rơi vào shared cache. Phải kiểm tra **route mapping, rule cache-all và origin response**; không thử trên dữ liệu thật.
- **Web cache poisoning:** attacker đưa input vào response/header được cache để những người khác nhận biến thể không mong muốn. Nó khác rò body riêng trực tiếp nhưng dùng chung vấn đề **cache key thiếu input ảnh hưởng response**.

Để kiểm chứng an toàn, dùng **đường dẫn và marker tổng hợp do nhóm thiết kế**, không tìm cách phát tán payload tới tài khoản bên ngoài hoặc giữ bản private trong cache công khai.

## 18. Logout, đổi role/tenant và invalidation

Cache policy không phải chỉ cần đúng khi user đang đăng nhập. Phải xét các **sự kiện thay đổi quyền hoặc trạng thái**:

| Sự kiện | Nguy cơ | Test phù hợp |
|---|---|---|
| Logout | Browser/UI vẫn hiển thị dữ liệu cũ, token cũ còn dùng | API từ chối sau logout; back/reload không lộ dữ liệu trái chính sách |
| Đăng nhập user B sau A | App state hoặc service worker còn nội dung A | `/api/me` và dashboard chỉ hiển thị B |
| Đổi tenant hiện hành | Cache key app chỉ có user ID, thiếu tenant | Marker tenant blue/red không lẫn |
| Thu hồi role/quyền | Bản response cũ cho phép hiển thị/quyền không còn hợp lệ | Test sau revoke với auth mới và logic server |
| Thay đổi dữ liệu cá nhân | Cache stale hoặc 304 sai | Revalidation/invalidation theo policy nếu caching được phép |
| Hết hạn signed download URL | Bản body vẫn còn ở shared cache hoặc link còn tái sử dụng | Kiểm tra trước/sau expiry bằng fixture thử |
| Purge CDN | Purge một route nhưng còn biến thể key/POP | Kiểm tra dữ liệu thử trước/sau purge với owner hạ tầng |

**Logout không tự động xóa mọi HTTP cache hoặc app cache**, và không thay thế cơ chế thu hồi phiên/token. Nếu hệ thống dùng `no-store` cho phản hồi nhạy cảm và kiểm tra quyền ở origin, nguy cơ reuse thấp hơn; vẫn cần kiểm thử bfcache, Service Worker và app state theo luồng UX.

## 19. Cách phân biệt false positive, false negative và thiếu điều kiện

| Quan sát | Có thể là | Cách xử lý |
|---|---|---|
| ZAP báo thiếu `no-store` trên trang public catalog | Rule quá rộng với nội dung công khai | Phân loại độ nhạy đúng; không áp `no-store` máy móc |
| `Cache-Control: private` trên profile | Ngăn shared cache nhưng browser có thể lưu | Đánh giá yêu cầu không lưu trên thiết bị; nếu nhạy cảm dùng `no-store` |
| `no-cache` trên dữ liệu riêng | Có thể lưu và revalidate | Nếu policy không cho lưu, sửa thành `no-store` |
| CDN báo `HIT` cho static JS | Cache đúng | Không gọi là lộ dữ liệu |
| CDN `MISS` trên `/api/me` | Chưa thấy reuse trong lần này | Chưa loại trừ lỗi theo POP/TTL/user khác |
| Alice nhận marker A, Bob nhận marker B | Test isolation PASS ở chuỗi đã chạy | Không suy “an toàn tuyệt đối” cho mọi key/POP |
| Bob nhận marker A | **Dữ liệu trái actor** đáng điều tra khẩn | Dừng test, ghi bằng chứng sạch, kiểm tra cache và authz |
| Body 200 đúng nhưng `ETag` không phù hợp | Có thể sai validator/304 | Kiểm tra conditional request và quyền |
| DevTools `Disable cache` bật | Browser có thể không dùng HTTP cache như bình thường | Test lại với setting đúng, ghi context |
| App sau logout có UI cũ | bfcache, Service Worker, app state hoặc HTTP cache | Xác định lớp, kiểm tra access trái policy |
| Không truy cập được API sau login | Thiếu session/fixture | `BLOCKED`, không ghi `0 vulnerabilities` |
| Origin gửi `no-store`, CDN bỏ header | Sai ở gateway/edge | Xác minh response client thấy và rule override |

### 19.1. Khi nào là false positive?

Nếu finding báo “dữ liệu riêng bị cache” nhưng response thực là **dữ liệu công khai không cá nhân hóa**, policy cho phép shared cache và test đủ chứng minh, có thể là false positive hoặc finding cấu hình không áp dụng. **Phải ghi lý do và phạm vi.**

Nếu response có dữ liệu riêng, nhưng hiện chỉ thấy header `private` hay `no-cache`, chưa thể gọi là “đã lộ dữ liệu” lẫn “false positive”. Có thể có rủi ro lưu cache theo policy, cần quyết định bảo mật cụ thể. Không đóng cảnh báo chỉ vì một lần request chưa xuất hiện `HIT`.

### 19.2. Khi nào test bị chặn?

Không có dữ liệu fixture, không xác minh actor đúng, không đi qua CDN, bị token hết hạn, bị browser cache disabled ngoài dự kiến hoặc thiếu quyền quan sát edge đều có thể khiến phép kiểm **không trả lời được câu hỏi đặt ra**. Ghi `BLOCKED/INCOMPLETE` và bước bổ sung cụ thể.

## 20. Quy trình triage có thể tái hiện

1. **Xác định tài sản:** response nào, chứa trường gì, có dữ liệu user/tenant/credential riêng không?
2. **Xác định đường đi:** browser → service worker? → CDN → proxy → app; URL/method và cache key theo config.
3. **Kiểm tra chính sách:** origin header và header tới client; `no-store/private/public/s-maxage/Vary` có khớp yêu cầu không?
4. **Chuẩn bị preflight:** ít nhất A/B có cùng endpoint nhưng marker riêng, session/tenant khác nhau.
5. **Kiểm thử thứ tự request:** A→B→A→anonymous, B→A, cross-tenant; không dùng cache-buster trong bài test chính.
6. **Ghi tín hiệu:** status, header, marker và cache status đã redact; không lưu raw private body/secret.
7. **Kiểm tra fallback:** `304`, `HEAD`, `Range`, redirect và exception paths khi phù hợp.
8. **Tìm nguyên nhân:** rule CDN ignore cookie, origin thiếu header, key thiếu tenant, app cache sai, browser/service worker lưu sai.
9. **Phân loại:** `CONFIRMED`, `MISCONFIGURATION`, `NEEDS_REVIEW`, `FALSE_POSITIVE` hoặc `BLOCKED` theo bằng chứng.
10. **Sửa và test lại:** đổi header, bypass shared caching, sửa key/partition app cache, reset SW state khi cần, thêm regression CI.

### 20.1. Không chỉ sửa phần nhìn thấy

Nếu CDN đang cache `/api/me`, thêm header vào controller **có thể chưa đủ** nếu edge rule override. Ngược lại, thêm bypass ở CDN chưa giải quyết browser cache dữ liệu riêng nếu policy yêu cầu không lưu. **Sửa đúng tầng gây lỗi và có kiểm tra end-to-end**.

## 21. CI/CD: kiểm thử cả policy header và dữ liệu không lẫn giữa user

Một pipeline kiểm thử cấu hình ứng dụng có thể tổ chức:

```mermaid
flowchart TD
    A["Commit / pull request"] --> B["SAST Semgrep/CodeQL"]
    B --> C["Build và deploy staging qua proxy/CDN test"]
    C --> D["Seed synthetic users/tenants và markers"]
    D --> E["Auth preflight A/B/C + inventory response"]
    E --> F{"Các phiên và fixture hợp lệ?"}
    F -- "Không" --> X["BLOCKED: sửa điều kiện test"]
    F -- "Có" --> G["ZAP/header checks trên route nhạy cảm"]
    G --> H["Cross-user/tenant cache isolation tests"]
    H --> I["Browser logout / SW / 304 / download tests"]
    I --> J["Review origin+edge headers và cache status"]
    J --> K{"Coverage + security gate đạt?"}
    K -- "Không" --> L["FAIL/NEEDS_REVIEW/BLOCKED có owner"]
    K -- "Có" --> M["Lưu evidence đã redact, quyết định phát hành"]
```

### 21.1. Gate theo mục tiêu

| Test/job | Điều kiện PASS minh họa | Nếu không đạt |
|---|---|---|
| **SAST policy review** | Source/middleware/config quan trọng được scan và triage | `NEEDS_REVIEW/BLOCKED` nếu rule/model hoặc file ngoài phạm vi |
| **Header assertions** | Route nhạy cảm có `no-store` theo chính sách và header tới client không bị mất | `FAIL` khi không đúng hợp đồng |
| **Shared cache isolation** | User B không nhận marker A qua cùng cache endpoint | `FAIL` nếu lộ, `BLOCKED` nếu test không đủ điều kiện |
| **Tenant separation** | Carol không nhận A/B và ngược lại | `FAIL` nếu lẫn dữ liệu |
| **Authentication** | Request anonymous không nhận dữ liệu cá nhân | `FAIL` nếu trả private marker |
| **Conditional/range** | `304`, `HEAD`, `Range` được kiểm tra quyền/cache nếu được hỗ trợ | `NEEDS_REVIEW/FAIL` theo bằng chứng |
| **Browser logout** | Không lộ dữ liệu cũ trái policy sau thay user | `FAIL` hoặc cần review lớp cache phù hợp |
| **Coverage inventory** | Các route được đánh dấu nhạy cảm đã có bằng chứng | `BLOCKED/INCOMPLETE` nếu chưa chạy |

**Phân biệt FAIL và BLOCKED:** nếu Bob nhận marker Alice, đó là bằng chứng lỗi. Nếu không đăng nhập được Bob, test không có giá trị kết luận về isolation. Một lệnh scanner chạy xong nhưng không chạm tới route cần auth **không phải PASS**.

### 21.2. Số đo hỗ trợ

- **Sensitive-response policy coverage:** số route/method/actor có header đúng / số route/method/actor được inventory yêu cầu.
- **Isolation test coverage:** số cặp user/tenant và kịch bản chạy đầy đủ / số cặp bắt buộc.
- **Observed leakage incidents:** số trường hợp marker trái actor được xác minh; mục tiêu là **0** trong phạm vi kiểm thử.
- **Blocked tests:** số ca chưa chạy đủ do auth/fixture/CDN/config; **không cộng vào PASS**.

Số URL có header `no-store` không thay thế số ca đã kiểm thử chia sẻ response. Một endpoint có thể trả header đúng nhưng proxy bị cấu hình override; số đo cần đi kèm **đường mạng và build đang test**.

## 22. Bài thực hành: phân loại kết quả quét

Một nhóm kiểm thử `https://staging.example.test` có fixture Alice/Bob/Carol. Kết quả được ghi:

```text
Case A: GET /static/app.abc123.js
        Cache-Control: public, max-age=31536000, immutable
        X-Cache: HIT
        Body identical for all users.

Case B: GET /api/me (Alice)
        Cache-Control: private
        Body: marker SYNTHETIC_PRIVATE_A
        Browser DevTools: from disk cache on repeated navigation.

Case C: GET /api/orders (Alice)
        Origin header: Cache-Control: private, no-store
        CDN response: Cache-Control: public, s-maxage=600
        X-Cache: HIT on request Bob
        Bob receives marker SYNTHETIC_PRIVATE_A.

Case D: GET /api/me (Bob)
        Cache-Control: no-cache
        Bob gets own marker B in one direct origin test.
        No A/B test through edge performed.

Case E: after Alice logs out, Back shows old dashboard in browser.
        API /api/me with expired session returns 401.
        No Service Worker/bfcache investigation yet.
```

### 22.1. Nhiệm vụ

1. Case nào là caching đúng, case nào là misconfiguration, case nào có **bằng chứng lộ chéo user**?
2. Vì sao `private` ở B khác `no-store`, và cần quyết định gì theo chính sách thiết bị dùng chung?
3. Ở C, nêu ít nhất **hai tầng** có thể gây ra vấn đề và cách xác minh không log dữ liệu nhạy cảm.
4. Vì sao ở D, `no-cache` không tương đương `no-store` và một phép test origin đơn lẻ chưa đủ?
5. Ở E, làm sao phân biệt HTTP cache, bfcache, Service Worker và app state? Có thể kết luận CDN leak không?
6. Viết 4–6 acceptance criteria cho CI, gồm A/B/tenant, header và logout.
7. Đề xuất owner triage cho origin header, CDN policy, browser UI state và bộ test.

### 22.2. Gợi ý lời giải

- **A:** cache asset có content hash và công khai là bình thường nếu file thực sự bất biến/không cá nhân hóa.
- **B:** `private` chặn shared cache nhưng cho phép private cache; nếu chính sách không được lưu thông tin riêng trên thiết bị, thêm `no-store` và kiểm tra hành vi browser sau thay user.
- **C:** **Lỗi nghiêm trọng đã có bằng chứng** vì Bob nhận marker Alice. Xác minh rule CDN đã đổi header origin, cache key/TTL/bypass và guard ở backend; dừng thử khi đã đủ chứng cứ và khắc phục cấu hình. Chỉ dùng fixture tổng hợp.
- **D:** `no-cache` có thể lưu rồi revalidate; test origin một lần không trả lời shared CDN cache key có đúng. Cần test qua edge bằng A/B với cùng path.
- **E:** chưa kết luận CDN leak. Phải xác định cơ chế lưu/restore của browser và dữ liệu có thực sự được truy cập trái policy hay không. API đã `401` cho session cũ là một bằng chứng auth hoạt động, nhưng UI vẫn có thể cần làm sạch state.

## 23. Acceptance criteria và Gherkin

```gherkin
Feature: Cache policy bảo vệ response riêng tư

  Scenario: API hồ sơ không được lưu trong HTTP cache
    Given Alice đăng nhập vào staging với tài khoản tổng hợp
    When Alice gọi GET /api/me
    Then response có Cache-Control phù hợp no-store theo policy
    And nội dung trả về gắn với Alice và tenant blue

  Scenario: Không tái sử dụng phản hồi Alice cho Bob
    Given Alice và Bob có session riêng và marker riêng
    And hai request đi qua cùng CDN/proxy staging
    When Alice gọi GET /api/me rồi Bob gọi cùng URL
    Then Bob chỉ nhận marker của Bob
    And Bob không nhận marker của Alice

  Scenario: Không tái sử dụng phản hồi giữa hai tenant
    Given Alice ở tenant blue và Carol ở tenant red
    When Alice và Carol tuần tự gọi cùng endpoint qua edge
    Then mỗi response chỉ chứa dữ liệu được phép của actor đó

  Scenario: Request anonymous không đọc được nội dung riêng
    Given API /api/me yêu cầu xác thực
    When client anonymous gọi cùng URL sau lượt gọi của Alice
    Then response không chứa marker riêng của Alice
    And API từ chối xác thực theo hợp đồng

  Scenario: Sau logout không còn phiên truy cập dữ liệu riêng
    Given Alice đã xem dashboard tổng hợp rồi đăng xuất
    When browser điều hướng quay lại hoặc tải lại dashboard
    Then các API bảo vệ không trả dữ liệu riêng với phiên đã hết hiệu lực
    And giao diện không hiển thị dữ liệu riêng trái chính sách
```

Gherkin mô tả **yêu cầu kiểm chứng**; cần test harness/browser automation và fixture đã phê duyệt để chạy thật. Với HTTP cache isolation, giữ nguyên cache key mục tiêu; với browser logout, quan sát lớp lưu thực tế thay vì chỉ assert header.

## 24. Checklist kiểm thử cấu hình cache an toàn

- [ ] Có inventory **route/method/response type/actor/tenant** và phân loại nhạy cảm cụ thể.
- [ ] Không đánh đồng `private`, `no-cache`, `max-age=0` với `no-store`.
- [ ] Endpoint chứa thông tin riêng có chính sách `no-store`/bypass shared cache phù hợp.
- [ ] Cookie-based và bearer-based authentication đều được xét; không tin `Set-Cookie` tự cấm cache.
- [ ] Không cấu hình `public`/`s-maxage` bừa cho profile, đơn hàng, redirect/link ký.
- [ ] Cache key ở CDN/proxy không bỏ qua dữ liệu thay đổi response; tốt nhất bypass dữ liệu riêng.
- [ ] `Vary` được hiểu đúng, đặc biệt với `Origin`/content negotiation, không dùng làm authorization.
- [ ] Các response `200/206/3xx/304/401/403/404` liên quan được đánh giá.
- [ ] Có test A/B, A/B cross-tenant, anonymous và thứ tự request khác nhau.
- [ ] Positive controls xác minh mỗi account nhận dữ liệu khác nhau và session đúng.
- [ ] Không thêm query cache-buster hoặc request `no-cache` vào phép test reuse chính.
- [ ] Test đi qua **cùng route/CDN edge** cần kiểm chứng, không chỉ gọi origin trực tiếp.
- [ ] `Age`, `Cache-Status`, `X-Cache` được dùng làm tín hiệu, không làm bằng chứng duy nhất.
- [ ] Không suy `HIT` là rò dữ liệu hoặc `MISS` là an toàn.
- [ ] Có kiểm tra `ETag/If-None-Match`, `304` khi endpoint hỗ trợ conditional requests.
- [ ] Download riêng tư, signed URL và `Range` có kiểm tra quyền/cache theo policy.
- [ ] Browser profile, HTTP cache, Service Worker, bfcache và app state được phân biệt.
- [ ] Logout, đổi user/tenant/role và trạng thái hết hạn được kiểm tra theo workflow.
- [ ] Semgrep/CodeQL được triage theo source–response/config, có nhận diện giới hạn CDN bên ngoài mã.
- [ ] ZAP/API tests dùng dữ liệu tổng hợp, redaction credential và scope staging được phép.
- [ ] CI ghi rõ `PASS/FAIL/NEEDS_REVIEW/BLOCKED`, owner, môi trường, build và khoảng trống coverage.
- [ ] Không đưa cookie/token, link ký, body riêng tư thật hoặc PII vào artifact.
- [ ] Có kiểm chứng lại sau sửa cả **header origin, header tới client và cache behavior** qua edge.

## 25. Tổng kết

**Kiểm tra cache của phản hồi chứa dữ liệu nhạy cảm** không chỉ là tìm header `Cache-Control` trên một response. Phải hiểu **nội dung có riêng tư không, ai có quyền, cache nằm ở lớp nào, cache key được tạo ra sao, các directive có nghĩa gì và response đã thực sự bị tái sử dụng trong ngữ cảnh nào**. `no-store` giúp cấm HTTP cache lưu nội dung nhạy cảm; `private` ngăn shared cache nhưng vẫn cho private cache; `no-cache` yêu cầu revalidation chứ không cấm lưu. `Vary` và cookie/auth chỉ là những phần của câu chuyện, **không thay thế phân quyền server-side**.

Trong **DEVSECOPS_SAST_DAST**, dùng **Semgrep/CodeQL** để review nơi tạo response và thiết lập cache policy; dùng **OWASP ZAP**, HTTP/API tests và DevTools để kiểm tra đường thực qua reverse proxy/CDN, browser và service worker, với **marker tổng hợp của nhiều user/tenant**. Đưa header assertions và cross-user cache isolation vào CI/CD, triage false positive/negative, ghi rõ trường hợp test bị chặn. **Bằng chứng quan trọng nhất không phải một header hoặc chữ HIT/MISS, mà là xác minh người dùng chỉ nhận dữ liệu mà họ được phép thấy trong đúng ngữ cảnh.**
