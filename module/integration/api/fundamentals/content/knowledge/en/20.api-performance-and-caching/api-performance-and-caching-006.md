# Phân biệt cache tại client, proxy, CDN và dịch vụ

## 1. Vì sao phải biết dữ liệu được cache ở đâu?

Trong mô-đun **INTEGRATION_API_FUNDAMENTALS**, API được xem như **hợp đồng giao tiếp giữa các hệ thống**, từ request–response, dữ liệu trao đổi và HTTP đến lỗi, bảo mật, độ tin cậy, hiệu năng và khả năng tương thích. Một response `GET` có thể đi qua nhiều thành phần trước khi đến ứng dụng gọi API. Mỗi thành phần lại có thể lưu bản sao dữ liệu và trả bản sao ấy ở request tiếp theo.

Giả sử trình duyệt gọi:

~~~http
GET /v1/products/BOOK-42 HTTP/1.1
Host: api.example.com
Accept: application/json
~~~

Response có thể được trả từ:

- **Cache tại client**: bộ nhớ/disk của trình duyệt hoặc ứng dụng di động.
- **Cache tại proxy**: một HTTP proxy trung gian, có thể là forward proxy của mạng tổ chức hoặc reverse proxy/API gateway do bên cung cấp vận hành.
- **Cache tại CDN**: máy chủ biên ở một điểm hiện diện gần người dùng.
- **Cache tại dịch vụ**: bộ nhớ tiến trình, Redis hoặc một tầng cache truy vấn phía sau API.
- **Origin/data store**: dịch vụ nghiệp vụ và cơ sở dữ liệu khi các cache không có kết quả sử dụng được.

~~~mermaid
flowchart LR
    U["Ứng dụng / trình duyệt"] --> C["Client cache"]
    C --> P["Proxy trung gian<br/>nếu có"]
    P --> E["CDN edge cache"]
    E --> R["Reverse proxy / Gateway"]
    R --> S["API Service<br/>L1/L2 cache"]
    S --> D["Database / nguồn có thẩm quyền"]
~~~

Đây là **sơ đồ khái niệm**, không phải tuyến đường bắt buộc của mọi request. Một triển khai có thể không có forward proxy, dùng CDN như reverse proxy, hoặc có nhiều tầng cache nội bộ. Trên một cache hit, request có thể **không đi đến những tầng phía sau**.

Hai lần gọi cùng URI có thể nhận dữ liệu khác nhau nếu:

- Cache trình duyệt đã hết hạn nhưng CDN còn bản cũ.
- CDN đã được purge nhưng client vẫn giữ response còn fresh.
- Reverse proxy cache theo `Accept-Language` nhưng service cache chỉ theo ID.
- Hai region CDN có bản sao được cập nhật ở thời điểm khác nhau.
- Service đã invalidate Redis nhưng một replica vẫn còn bản in-memory stale.

**Nguyên tắc cốt lõi:** Không thể đánh giá “API có cache” như một cấu hình duy nhất. Phải biết **cache nằm ở đâu, ai quản lý, khóa tra cứu gồm gì, được phép chia sẻ cho ai, bao lâu thì hết hiệu lực và cách thay đổi dữ liệu lan đến từng tầng**.

### Mục tiêu bài học

Sau bài học, người học có thể:

1. Phân biệt vai trò và ranh giới tin cậy của **client cache, forward/reverse proxy, CDN cache và service cache**.
2. Giải thích **cache hit, miss, freshness, revalidation, staleness, invalidation** và cache key.
3. Dùng đúng các HTTP headers như `Cache-Control`, `ETag`, `Last-Modified`, `Vary` và `Age`.
4. Thiết kế cache cho **dữ liệu công khai**, **dữ liệu cá nhân**, **dữ liệu đa tenant** và **dữ liệu có thay đổi thường xuyên**.
5. Phân biệt **HTTP cache** với **application cache** nằm sâu trong service, kể cả khi cả hai dùng Redis.
6. Chọn chiến lược TTL, purge, cache-busting, revalidation và chống cache stampede.
7. Viết hợp đồng API và test để tránh **lộ dữ liệu, trả dữ liệu sai biến thể hoặc làm client hiểu nhầm độ mới**.

## 2. Sáu khái niệm nền tảng trước khi so sánh các tầng

| Khái niệm | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Cache entry** | Bản lưu của response hoặc giá trị tính toán | Representation JSON của `BOOK-42` |
| **Cache key** | Định danh dùng để tìm entry | Method + URI + các yếu tố biến thể đã định |
| **Cache hit** | Tầng cache tìm được entry phù hợp và có thể sử dụng theo policy | CDN trả sản phẩm mà không gọi origin |
| **Cache miss** | Không có entry phù hợp, hoặc entry không thể dùng và phải lấy/xác minh lại | CDN gọi reverse proxy/origin |
| **Freshness** | Entry còn được phép dùng mà không revalidate theo quy tắc cache | `max-age=60` và tuổi đáp ứng nhỏ hơn 60 giây |
| **Invalidation** | Cơ chế làm entry không còn được dùng như bản hợp lệ | Purge CDN sau đổi giá, xóa key Redis |

### 2.1. “Cache hit” không đồng nghĩa “dữ liệu chắc chắn mới nhất”

Một entry có thể **fresh theo HTTP policy**, nhưng dữ liệu tại origin đã thay đổi 2 giây trước. Cache vẫn có thể trả bản cũ nếu người thiết kế đã cho phép dùng trong `max-age`.

Ngược lại, một entry đã **stale** không nhất thiết vô dụng: cache có thể **revalidate** qua ETag/Last-Modified hoặc dùng một chính sách cho phép phục vụ stale có giới hạn.

**Độ mới được chấp nhận là quyết định hợp đồng.** Không được suy từ “cache hit” rằng trạng thái đã đồng bộ tức thời.

### 2.2. Cacheability khác freshness

Một response **có thể lưu** nhưng **phải revalidate trước khi sử dụng lại**:

~~~http
Cache-Control: private, no-cache
ETag: "profile-v8"
~~~

Ở đây `no-cache` **không có nghĩa “cấm lưu”**. Nó yêu cầu cache không sử dụng bản đã lưu để đáp ứng request tiếp theo nếu chưa revalidate thành công với origin, theo quy tắc áp dụng.

Nếu cần **không lưu response** trong các HTTP cache tuân thủ directive, dùng:

~~~http
Cache-Control: no-store
~~~

Phải phân biệt **lưu**, **sử dụng lại khi còn fresh** và **sử dụng lại sau revalidation**.

### 2.3. Cache correctness là điều kiện trước performance

Cache tăng hiệu năng khi trả đúng representation cho đúng caller. Một response trả nhanh nhưng:

- sai tenant,
- sai currency,
- sai scope,
- sai trạng thái tài nguyên quan trọng,
- hoặc đã bị thu hồi quyền truy cập

thì đó là **lỗi hợp đồng/bảo mật**, không phải tối ưu thành công.

### 2.4. Các cache có thể có những “đơn vị được lưu” khác nhau

HTTP cache thường lưu **response representation cùng metadata HTTP**.

Service cache có thể lưu:

- Một entity từ database.
- Kết quả query.
- Một cấu hình nghiệp vụ đã giải mã.
- Dữ liệu tổng hợp giữa nhiều hệ thống.
- Một authorization decision có thời hạn rất ngắn theo policy.

Vì vậy không thể mặc định `Cache-Control: max-age=60` ở HTTP response cũng tự động đặt TTL 60 giây cho object trong Redis.

## 3. Bảng so sánh bốn vị trí cache chính

| Tiêu chí | **Client** | **Proxy** | **CDN** | **Dịch vụ** |
| --- | --- | --- | --- | --- |
| Vị trí | Trên thiết bị hoặc runtime của caller | Trung gian mạng gần caller hoặc origin | Hệ thống máy chủ biên phân tán | Bên trong hoặc cạnh service xử lý nghiệp vụ |
| Đối tượng phục vụ | Một client/profile/ứng dụng theo ranh giới lưu trữ | Nhiều caller hoặc dịch vụ, tùy cấu hình | Nhiều người dùng ở một hoặc nhiều điểm hiện diện | Những request được service xử lý |
| Loại dữ liệu | HTTP response; ứng dụng có thể cache object | HTTP response | Thường HTTP responses/objects/tệp | Object, query, kết quả tính toán và đôi khi HTTP response |
| Cơ chế chuẩn | HTTP caching và chính sách ứng dụng | HTTP cache nếu proxy triển khai cache | HTTP caching + quy tắc vendor/CDN | Thường logic ứng dụng, TTL và invalidation tự viết |
| Ai quản lý? | Người dùng, browser hoặc app developer | Đơn vị vận hành proxy | Chủ sở hữu cấu hình CDN và nhà cung cấp | Nhóm phát triển/vận hành service |
| Độ phân tán | Theo thiết bị/profile/app instance | Theo proxy cluster | Theo POP/region/shield | Theo process/node/Redis cluster |
| Bảo mật chính | Không lộ giữa user/profile trong app | Không chia sẻ dữ liệu riêng tư sai | Không lộ data theo cookie/tenant/authorization | Cache key và quyền theo tenant/principal, invalidation |
| Invalidation | Expire, revalidate, client-side clear | Purge hoặc expire ở proxy | Purge/tag/versioned URL; propagation có thể trễ | Delete/update key, version/event, TTL |
| Thường tiết kiệm | Network round trip của caller | Calls từ proxy đến upstream | Traffic xuyên vùng/đến origin | Truy vấn DB, computation và downstream calls |

**CDN không phải một loại cache hoàn toàn tách biệt về nguyên lý HTTP:** phần lớn hoạt động như hệ thống **reverse proxy cache phân tán**. Việc tách CDN thành một cột riêng có ích vì CDN có **edge POP, purge toàn mạng, shield và chính sách đặc thù của nhà cung cấp**.

## 4. Cache tại client: gần người dùng nhất, nhưng không do origin kiểm soát tuyệt đối

### 4.1. Browser HTTP cache

Trình duyệt có thể lưu một response GET trong memory/disk cache theo HTTP semantics và các chính sách riêng. Nếu entry còn fresh, lần gọi sau có thể được phục vụ mà **không phát request mới qua network**.

~~~mermaid
sequenceDiagram
    participant U as Browser App
    participant C as Browser HTTP Cache
    participant N as Network / Origin
    U->>C: GET /products/BOOK-42
    C->>N: Cache miss -> GET
    N-->>C: 200 + Cache-Control:max-age=60
    C-->>U: JSON BOOK-42
    U->>C: GET cùng representation sau 10 giây
    C-->>U: Fresh cache hit, không cần network
~~~

Ví dụ này giả định browser được phép lưu response và không có điều kiện buộc revalidate. Các chi tiết thực tế còn phụ thuộc headers, partitioning, chế độ request, navigation và browser behavior.

### 4.2. Private cache không đồng nghĩa dữ liệu đã được mã hóa

`Cache-Control: private` cho phép **private cache** lưu và sử dụng response theo các quy tắc còn lại, đồng thời ngăn **shared cache** lưu response đó.

Nó **không tự mã hóa dữ liệu trên thiết bị**, không đặt mật khẩu cho bản sao và không bảo đảm dữ liệu được xóa khi người dùng đăng xuất.

Với tài liệu cá nhân nhạy cảm, có thể cần:

~~~http
Cache-Control: no-store
~~~

và thêm biện pháp ở tầng ứng dụng: không lưu object vào local storage, IndexedDB, file hoặc memory cache quá thời hạn cần thiết.

### 4.3. HTTP cache khác application-side cache

Một app di động có thể đồng thời có:

1. **HTTP response cache** của networking library.
2. **In-memory state cache** trong data-fetching/query library.
3. **Offline database** do ứng dụng tự quản.
4. **Service worker Cache API** trong web app.

Các tầng 2–4 **không nhất thiết tuân theo `Cache-Control` tự động**. Ví dụ một HTTP response có `no-store` nhưng code vẫn lưu body vào IndexedDB là hành vi của ứng dụng, không phải một hit HTTP cache; cần audit riêng.

### 4.4. Điểm mạnh và giới hạn

Ưu điểm:

- Giảm round trip và độ trễ cảm nhận, có thể hỗ trợ trải nghiệm offline nếu ứng dụng chủ động thiết kế.
- Tiết kiệm dữ liệu mạng và năng lượng thiết bị.
- Có thể giữ trạng thái UI mượt hơn khi chuyển trang.

Giới hạn:

- Không thể **purge trực tiếp mọi browser cache** chỉ bằng xóa Redis hoặc purge CDN.
- Dữ liệu có thể vẫn fresh trong client dù origin đã thay đổi.
- Trên thiết bị dùng chung, app phải kiểm soát **logout, đổi tài khoản, multi-profile và dữ liệu riêng tư**.
- Cache state của SPA có thể tiếp tục giữ dữ liệu dù HTTP cache đã bị vô hiệu.

**Khi cần dữ liệu thật mới**, client phải áp dụng flow revalidation/refresh phù hợp và thiết kế API cho phép xác định trạng thái có thẩm quyền, thay vì coi cache ở thiết bị là nguồn sự thật.

## 5. Proxy cache: hiểu forward proxy khác reverse proxy

Từ “proxy” mô tả một thành phần **đứng giữa caller và server**; không phải mọi proxy đều cache.

### 5.1. Forward proxy: đại diện phía caller

Một forward proxy thường được đặt ở mạng của tổ chức hoặc môi trường egress, phục vụ nhiều client ra internet:

~~~text
Client A ----\
              Forward Proxy ---- Internet ---- Origin API
Client B ----/
~~~

Nếu có cấu hình HTTP cache phù hợp, proxy có thể dùng chung bản response được phép chia sẻ giữa các client. Tuy nhiên:

- Trên **HTTPS thông thường**, nếu proxy chỉ tạo đường hầm TLS, nó **không nhìn thấy plaintext HTTP response để cache representation**.
- Nếu một tổ chức cố tình dùng TLS interception, đó là một **ranh giới tin cậy và chính sách bảo mật riêng**, không phải đặc tính mặc định của mọi proxy.
- Cache dữ liệu riêng tư hoặc response có authorization cần tuân thủ quy tắc shared cache; không thể chỉ vì chung mạng mà được phép chia sẻ.

### 5.2. Reverse proxy: đại diện phía origin

Reverse proxy nằm phía trước API server:

~~~text
Client A ----\
              Reverse Proxy / Gateway ---- API Service
Client B ----/
~~~

Reverse proxy có thể làm:

- TLS termination.
- Routing, load balancing.
- Authentication hoặc giới hạn tốc độ.
- Header rewriting.
- **HTTP response caching nếu cấu hình**.

Không nên mặc định **API gateway có cache** chỉ vì nó là reverse proxy. Một gateway có thể chỉ forward request và trả response.

### 5.3. Ranh giới tin cậy của proxy

Nếu reverse proxy chấm dứt TLS và nhìn thấy header `Authorization`, nó phải:

- Không tự chia sẻ response cá nhân như nội dung công khai.
- Kiểm tra cache key và các yếu tố ảnh hưởng representation.
- Không để cache hit **bỏ qua authorization bắt buộc** nếu representation phụ thuộc quyền.
- Xử lý `Vary`, `Cache-Control` và rule custom một cách nhất quán.
- Không ghi token hoặc cookie thô vào log cache.

Nếu một reverse proxy dùng cache key chỉ có URI nhưng origin trả body khác theo tenant, **cache key đó không đủ**.

### 5.4. Proxy cache thường ở đâu trong chuỗi?

Một hệ thống có thể có:

~~~text
Browser -> CDN -> Gateway/Reverse Proxy -> API Service
~~~

CDN và reverse proxy có thể **cùng cache một URL**, nhưng TTL và trạng thái entry khác nhau. Purge một tầng **không tự purge** tầng còn lại.

## 6. CDN cache: reverse proxy phân tán gần người dùng

**Content Delivery Network (CDN)** thường đưa các POP (Points of Presence) đến gần người dùng để giảm độ trễ và giảm tải về origin.

~~~mermaid
flowchart TD
    A["Người dùng Hà Nội"] --> B["CDN POP gần Hà Nội"]
    C["Người dùng Singapore"] --> D["CDN POP gần Singapore"]
    B --> E["CDN shield / regional cache<br/>nếu cấu hình"]
    D --> E
    E --> F["Origin Reverse Proxy"]
    F --> G["API Service"]
~~~

Không nhất thiết mọi CDN có lớp shield hoặc tất cả request đi chung một đường. Phân phối request, vùng, tiered caching và purge phụ thuộc cấu hình cụ thể.

### 6.1. CDN phù hợp nhất với loại nội dung nào?

- Ảnh, CSS, JavaScript và tệp tĩnh có URL versioned.
- Catalog sản phẩm công khai, nội dung xuất bản, dữ liệu ít thay đổi.
- Response API **có thể chia sẻ công khai** khi cache key và freshness đã được kiểm chứng.
- Một số loại nội dung theo vùng hoặc ngôn ngữ nếu biến thể được định nghĩa đúng.

CDN không mặc nhiên phù hợp với:

- Số dư tài khoản cá nhân.
- Phiên đăng nhập, token, dữ liệu sức khỏe/tài chính nhạy cảm.
- Response khác nhau theo quyền của từng user hoặc tenant nhưng cache key chưa tách đúng.
- Kết quả nghiệp vụ yêu cầu read-after-write consistency nghiêm ngặt.

### 6.2. Một POP hit không có nghĩa mọi POP đều đồng bộ

Giả sử SKU `BOOK-42` đổi giá:

~~~text
Origin:         price = 120000
CDN POP A:      price = 100000  (entry còn fresh)
CDN POP B:      price = 120000  (vừa miss/fetch)
Client browser: price = 100000  (cache riêng)
~~~

Các bản sao ở CDN edge và browser có thể **khác nhau trong cùng một thời điểm**. Ngay cả khi nhà vận hành purge CDN, yêu cầu purge có thể **lan truyền không đồng thời** đến mọi edge; client cache cũng có chính sách riêng.

### 6.3. CDN cache key và biến thể

Một CDN có thể cấu hình cache key theo:

~~~text
scheme + host + path + normalized query + selected headers
~~~

Những thành phần thực tế phụ thuộc provider và rules. Không được:

- Bỏ query parameter ảnh hưởng dữ liệu như `currency=VND` hoặc `region=VN`.
- Gộp các host/tenant khác nhau nếu representation không được phép chia sẻ.
- Dùng cookie hoặc Authorization sai cách trong key.
- Cho caller quyết định cache key nội bộ bằng header chưa được kiểm soát.

**CDN có thể hỗ trợ cache theo cookie/header, nhưng tùy biến thể quá nhiều sẽ phá cache hit rate và tăng rủi ro sai phân vùng.** Cần ưu tiên public representation ổn định, rõ scope.

### 6.4. TTL tại CDN có thể khác TTL tại browser

Ví dụ:

~~~http
Cache-Control: public, max-age=30, s-maxage=300
ETag: "catalog-book-42-v8"
~~~

Theo HTTP caching semantics, `max-age=30` định hướng freshness cho cache nói chung, còn `s-maxage=300` áp dụng cho **shared cache**, thay thế `max-age` tại tầng đó. Trong ví dụ, browser có thể dùng bản fresh trong 30 giây; CDN shared cache có thể dùng trong 300 giây nếu các điều kiện khác cũng cho phép.

Nhưng không thể suy rằng **mọi CDN chắc chắn lưu đúng 300 giây**: cấu hình edge, cache key, response status, cookie, chính sách origin và giới hạn provider còn quyết định có lưu hay không.

## 7. Service cache: tối ưu dữ liệu và tính toán bên trong API

**Service cache** nằm trong quyền kiểm soát của ứng dụng nghiệp vụ, thường không phải một HTTP cache độc lập. Nó lưu **giá trị đã tính toán, entity, query result hoặc data transfer object** để giảm lượt truy cập database/downstream.

~~~mermaid
flowchart TD
    A["API Handler"] --> B{"In-process L1 hit?"}
    B -- "Có" --> C["Dùng cached object"]
    B -- "Không" --> D{"Redis L2 hit?"}
    D -- "Có" --> E["Điền L1 và dùng object"]
    D -- "Không" --> F["Query database / downstream"]
    F --> G["Cache theo policy"]
    G --> C
    E --> C
    C --> H["Áp dụng authz/representation logic"]
    H --> I["HTTP response"]
~~~

Sơ đồ chỉ minh họa cách phối hợp L1/L2. Vị trí **authorization** phải dựa vào ngữ nghĩa và dữ liệu lưu: nhiều hệ thống phải **xác thực/phân quyền trước cả khi lookup vào cache** hoặc cache key theo quyền. Không mặc định bước authz sau cache là an toàn.

### 7.1. L1 in-process

Cache trong process hoặc memory của một service instance:

- Nhanh, không có network hop.
- Mỗi instance có thể giữ giá trị khác nhau.
- Mất khi restart/deploy.
- Invalidation toàn cluster cần broadcast/version/TTL.
- Có thể gây **stale data sau update ở instance khác**.

Ví dụ: một bảng mã tỉnh/thành ít thay đổi hoặc dữ liệu cấu hình đã được phân vùng theo môi trường.

### 7.2. L2 phân tán

Cache như Redis/Memcached dùng chung bởi nhiều service instances:

- Giảm duplicate database fetch giữa các instance.
- Có TTL và các cấu trúc atomic phù hợp, tùy backend.
- Bản thân cache trở thành dependency có latency, outage và resource limits.
- Cần thiết kế key, serializer, version, quota và eviction.
- Nếu một node/region sử dụng cache khác, consistency vẫn là vấn đề.

**Một shared Redis không tự giải quyết tenant isolation**: key `product:BOOK-42` có thể thiếu tenant/locale/visibility; cache key phải bám vào ngữ nghĩa dữ liệu, không chỉ dùng tên Redis.

### 7.3. Dữ liệu ứng dụng khác HTTP response

Ví dụ origin dùng Redis:

~~~text
Redis key:
  catalog:tenant-81:product:BOOK-42:locale-vi:version-v8

Cached value:
  { sku: "BOOK-42", title: "...", basePrice: 120000 }

Redis TTL: 120 seconds
~~~

API sau đó tạo HTTP response:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: public, max-age=20, s-maxage=60

{"sku":"BOOK-42","title":"...","price":120000}
~~~

TTL 120 giây **ở Redis** và HTTP freshness 20/60 giây **là hai chính sách khác nhau**. Chúng có thể được phối hợp theo freshness requirement, nhưng **HTTP header không tự xoá Redis key**.

### 7.4. Cache kết quả thô hay response cuối?

Có hai lựa chọn quan trọng:

| Cache cái gì? | Ưu điểm | Rủi ro |
| --- | --- | --- |
| Entity/query thô | Tái sử dụng qua nhiều endpoint, thêm bước authz/format | Có thể giữ entity stale; phải kiểm soát query/filter |
| Representation cuối của một API | Trả nhanh, giảm serialize/computation | Dễ lẫn user/tenant/locale, khó đổi schema/headers |

Nếu representation chứa trường chỉ dành cho admin, cache response cuối theo URL chung mà **không phân quyền theo caller** có thể gây lộ dữ liệu. Caching entity thô rồi **tính authorized projection theo caller** thường an toàn hơn, nhưng vẫn phải thiết kế field-level security đúng.

## 8. “Ai được dùng chung entry?” là câu hỏi bảo mật đầu tiên

### 8.1. Shared cache khác private cache

Theo HTTP caching:

- **Private cache** dành cho một user/client context theo ranh giới do cache thực thi.
- **Shared cache** có thể phục vụ nhiều người dùng/caller.

CDN, forward proxy và shared reverse proxy thuộc nhóm **shared** nếu được cấu hình cache. Browser cache thông thường là **private** trong ranh giới profile/site partition do browser xác định.

Một in-process service cache có thể dùng chung cho nhiều request và tenant dù nằm bên trong một process; **“service cache” không tự có nghĩa private**.

### 8.2. Không bao giờ cache response cá nhân như dữ liệu public

Sai:

~~~http
GET /v1/me/profile HTTP/1.1
Authorization: Bearer <redacted>

HTTP/1.1 200 OK
Cache-Control: public, max-age=600
Content-Type: application/json

{"userId":"USER-81","email":"private@example.com"}
~~~

Nếu shared cache lưu và trả representation này cho caller khác vì key/scope sai, đó là **lỗi lộ dữ liệu**.

Hướng an toàn hơn cho thông tin cá nhân nhạy cảm:

~~~http
HTTP/1.1 200 OK
Cache-Control: no-store
Content-Type: application/json

{"userId":"USER-81","email":"private@example.com"}
~~~

`no-store` hướng tới HTTP caches tuân thủ chuẩn, nhưng server vẫn cần kiểm soát **application logs, tracing, browser app state, local storage và backup**. Nó không tự ngăn mọi bản sao do code tự viết.

### 8.3. `private` không có nghĩa “không cache”

~~~http
Cache-Control: private, max-age=60
~~~

Điều này cho phép **private caches** sử dụng representation trong cửa sổ được xác định, không cho shared caches lưu theo semantics tương ứng. Chỉ nên dùng khi app thực sự chấp nhận một bản sao được lưu ở thiết bị và có cơ chế logout/account-switch phù hợp.

### 8.4. Response có Authorization và shared cache

Theo HTTP caching, shared cache có hạn chế đặc biệt khi request mang `Authorization`. Nó không được dùng lại response cho request đó trừ khi các directive cho phép theo quy tắc tiêu chuẩn (ví dụ `public`, `s-maxage` hoặc `must-revalidate` trong bối cảnh được định nghĩa).

**Đừng lấy việc thêm `public` để “bật CDN cache” cho endpoint có dữ liệu riêng tư.** Chỉ phát `public` nếu representation thực sự có thể chia sẻ cho mọi caller được áp dụng cache key và policy tương ứng.

### 8.5. `Set-Cookie` không phải lá chắn cache tự động

Một response mang `Set-Cookie` **không mặc nhiên bị mọi HTTP cache cấm lưu**. Muốn ngăn shared caching cho dữ liệu cá nhân phải dùng policy rõ ràng, không chỉ trông chờ sự hiện diện của cookie.

~~~http
HTTP/1.1 200 OK
Set-Cookie: session=...; HttpOnly; Secure
Cache-Control: no-store
~~~

Trong ví dụ, `session=...` chỉ là ký hiệu minh họa, không nên chép cookie thật vào logs hoặc tài liệu.

## 9. Cache key: cùng URL chưa chắc là cùng representation

### 9.1. Khóa HTTP cache dựa trên điều gì?

Một HTTP cache thường phân biệt **request method** và **target URI**, cùng những yếu tố **secondary cache key** liên quan đến `Vary`. Khi có custom rules, CDN/proxy có thể normalize query, selected headers hoặc thêm partition.

Ví dụ:

~~~http
GET /v1/catalog?category=books&currency=VND HTTP/1.1
Host: api.example.com
Accept-Language: vi-VN
~~~

so với:

~~~http
GET /v1/catalog?category=books&currency=USD HTTP/1.1
Host: api.example.com
Accept-Language: en-US
~~~

Không được trả cùng một giá/đơn vị tiền tệ chỉ vì đường dẫn `/v1/catalog` giống nhau.

### 9.2. `Vary` mô tả response thay đổi theo request headers

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: public, max-age=60
Vary: Accept-Language

{"title":"Sách lập trình"}
~~~

Theo HTTP, `Vary: Accept-Language` cho biết cache phải xem giá trị header đó khi chọn representation được lưu. Request tiếng Anh không nên bị trả nhầm body tiếng Việt được cache cho `vi-VN`.

Lưu ý: `Vary` xử lý **request headers**, không thay thế việc giữ đúng **query parameters** trong URI. Nếu `currency` nằm ở query, cache key phải giữ tham số ấy theo quy tắc URI/normalization đã định.

### 9.3. Không dùng `Vary: Authorization` như thuốc chữa mọi lỗi

Phân tách response theo Authorization có thể tạo lượng biến thể lớn, lộ rủi ro quản trị, và không thay thế quy tắc shared caching hoặc resource authorization.

Với dữ liệu riêng tư, thường nên **không cho CDN/shared cache lưu** thay vì cố lưu mỗi bearer token thành một biến thể công khai. Nếu có chủ đích cache per-user tại một edge tin cậy, phải có cơ chế identity binding, permission/version-aware invalidation và kiểm thử chặt.

### 9.4. Header, query, tenant và người dùng

| Yếu tố | Có thể ảnh hưởng representation? | Cách giải quyết |
| --- | --- | --- |
| `Host` / scheme | Có | Không trộn origin/virtual host khác nhau |
| `category`, `currency` query | Có | Không bỏ khỏi cache key nếu đổi dữ liệu |
| `Accept-Language` | Có | Dùng `Vary` khi response tùy ngôn ngữ |
| `Accept-Encoding` | Có | Cache xử lý representation/encoding theo rules phù hợp |
| Tenant ID | Rất có thể | Bind tenant từ nguồn tin cậy; không dùng client input chưa kiểm tra |
| Caller role/scope | Có thể | Đừng shared-cache projection phụ thuộc quyền nếu không partition chính xác |
| Feature flag / experiment | Có thể | Vary/explicit version hoặc không shared-cache nếu khó quản lý |
| `Authorization` / session | Rất có thể | Ưu tiên `private`/`no-store` cho response cá nhân |
| API version | Có | Phiên bản/schema phải không bị trộn entry |

### 9.5. Canonicalization sai tạo cache poisoning

Giả sử origin phân biệt:

~~~text
/v1/catalog?currency=VND
/v1/catalog?currency=USD
~~~

nhưng CDN cache key cố tình **bỏ toàn bộ query**. Request đầu dùng USD có thể nạp entry chung, request sau dùng VND nhận giá USD.

Tệ hơn, nếu origin dùng header tenant hoặc authorization context để chọn body nhưng CDN bỏ yếu tố đó khỏi key, một caller có thể khiến **response riêng** bị dùng cho caller khác.

Không nên thay đổi normalization, query inclusion hoặc vary policy chỉ để tăng hit rate nếu chưa chứng minh rằng các request bị gộp **thật sự có cùng representation được phép chia sẻ**.

## 10. HTTP `Cache-Control`: những directive dễ nhầm

| Directive | Ý nghĩa quan trọng | Sai lầm thường gặp |
| --- | --- | --- |
| `no-store` | HTTP cache không được lưu request/response theo ràng buộc tương ứng | Nghĩ nó tự xóa mọi bản sao trong Redis/local DB |
| `no-cache` | Có thể lưu nhưng phải revalidate trước khi dùng lại | Hiểu là “không lưu” |
| `private` | Dành cho private cache, không cho shared cache lưu | Nghĩ là mã hóa/không có cache |
| `public` | Cho phép shared caching ở những trường hợp phù hợp | Dùng cho profile cá nhân để tăng hit rate |
| `max-age=N` | Freshness lifetime tính bằng giây cho cache theo semantics | Nghĩ server sẽ invalidate mọi nơi sau N giây |
| `s-maxage=N` | Freshness lifetime cho shared caches, ưu tiên hơn `max-age` tại shared cache | Nghĩ browser bắt buộc dùng giá trị này |
| `must-revalidate` | Khi stale, cache phải revalidate theo quy tắc trước khi dùng lại | Nghĩ dữ liệu tự động refresh ngay khi origin thay đổi |
| `immutable` | Khi còn fresh, representation dự kiến không đổi; hạn chế revalidation không cần thiết | Dùng cho URL nội dung có thể đổi |
| `stale-while-revalidate=N` | Cho phép dùng bản stale trong cửa sổ N giây trong khi revalidate, khi cache hỗ trợ | Tin mọi browser/CDN áp dụng giống nhau |
| `stale-if-error=N` | Cho phép dùng bản stale trong cửa sổ N giây khi có lỗi trong phạm vi được định nghĩa | Cho phép stale cho dữ liệu giao dịch cần tuyệt đối mới |

`stale-while-revalidate` và `stale-if-error` là các mở rộng đã được đặc tả trong hệ sinh thái HTTP caching, nhưng **hành vi hỗ trợ và tương tác với các directive khác cần kiểm tra trên từng cache implementation**.

### 10.1. Ví dụ nội dung public, chấp nhận stale có giới hạn

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: public, max-age=30, s-maxage=120, stale-while-revalidate=30
ETag: "catalog-v18"
Vary: Accept-Language

{"category":"books","items":[{"sku":"BOOK-42"}]}
~~~

Hợp đồng có thể cho phép browser xem fresh trong 30 giây và shared cache xem fresh trong 120 giây; một cache hỗ trợ mở rộng có thể sử dụng stale trong điều kiện revalidation phù hợp trong tối đa cửa sổ đã công bố.

Không suy ra rằng **mọi request luôn có dữ liệu tối đa 120 giây tuổi**: thời gian di chuyển, `Age`, các tầng khác, custom rules, lỗi và revalidation có thể tác động. Nếu cần giới hạn staleness toàn tuyến, phải tính và kiểm thử **cả chuỗi**.

### 10.2. Ví dụ dữ liệu tài khoản nhạy cảm

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{"accountId":"ACC-81","availableBalanceMinor":125000}
~~~

Ở đây ưu tiên **không để HTTP caches lưu response**. Service vẫn cần kiểm tra cache nội bộ nếu có, nhưng không được để Redis trả số dư cũ ngoài consistency requirement của nghiệp vụ.

### 10.3. `Expires` và `Age`

Một response cũ có thể dùng `Expires` để biểu thị mốc thời gian hết fresh. Khi có `Cache-Control: max-age` áp dụng, directive tương ứng có ưu tiên theo semantics HTTP; không được cộng dồn hai thời hạn như thể có hai cửa sổ độc lập.

`Age` trong HTTP response phản ánh **ước lượng tuổi response** qua cache chain theo cơ chế tiêu chuẩn. Ví dụ:

~~~http
HTTP/1.1 200 OK
Cache-Control: public, max-age=120
Age: 45
~~~

Cache receiver có thể hiểu response đã có tuổi khoảng 45 giây; không phải “được tươi mới thêm 120 giây từ lúc mình vừa nhận”.

**Không được tự reset `Age` thành 0 tại mỗi proxy cache hop** để làm dữ liệu cũ trông như mới. Khi nhiều lớp proxy/CDN tham gia, xử lý `Age` và freshness phải tuân thủ ngữ nghĩa HTTP.
## 11. Revalidation: dùng ETag thay vì tải lại toàn bộ representation

**Revalidation** là cách HTTP cache kiểm tra với origin liệu bản lưu vẫn phù hợp để sử dụng hay không. Nó khác với **cache miss hoàn toàn**: cache có thể đã giữ body cũ cùng metadata/validator.

### 11.1. ETag là validator của representation

Origin có thể trả:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: public, max-age=30
ETag: "product-BOOK-42-v8"

{"sku":"BOOK-42","title":"API Fundamentals","priceMinor":120000}
~~~

Sau khi response hết fresh, cache có thể gửi conditional request:

~~~http
GET /v1/products/BOOK-42 HTTP/1.1
Host: api.example.com
If-None-Match: "product-BOOK-42-v8"
~~~

Nếu representation hiện tại vẫn khớp validator theo quy tắc conditional request:

~~~http
HTTP/1.1 304 Not Modified
Cache-Control: public, max-age=30
ETag: "product-BOOK-42-v8"
~~~

**304 không có response body** cho representation. Cache dùng metadata nhận được để cập nhật entry phù hợp, rồi có thể cung cấp bản body đã lưu cho caller. Cần phân biệt:

- Client gửi conditional GET trực tiếp có thể **nhận 304**.
- Một proxy cache revalidate upstream rồi trả cho caller **200 kèm body đã cache**, tùy request và triển khai.

Không được diễn giải 304 là một JSON response mới chứa nội dung sản phẩm.

### 11.2. Strong và weak ETag

Ví dụ strong validator:

~~~http
ETag: "product-v8-bytes-a1"
~~~

Ví dụ weak validator:

~~~http
ETag: W/"product-v8"
~~~

Weak ETag biểu thị khả năng tương đương về ngữ nghĩa cho một số mục đích caching, không có cùng bảo đảm byte-for-byte như strong validator. Với `If-None-Match` của GET, HTTP dùng **weak comparison**; với `If-Match` trong optimistic concurrency, yêu cầu so sánh **strong** theo semantics tương ứng.

**Đừng dùng một weak ETag vào `If-Match` rồi mong nó luôn bảo vệ cập nhật đồng thời.** Cache validation và concurrency precondition là các use case khác nhau, dù cùng dùng ETag.

### 11.3. Last-Modified và If-Modified-Since

Khi không có ETag, API có thể cung cấp:

~~~http
HTTP/1.1 200 OK
Last-Modified: Fri, 27 Nov 2026 08:00:00 GMT
Cache-Control: public, max-age=30
~~~

Client/cache có thể gửi:

~~~http
If-Modified-Since: Fri, 27 Nov 2026 08:00:00 GMT
~~~

Timestamp có độ phân giải và rủi ro clock/đồng thời hạn chế hơn ETag trong một số trường hợp. Khi có `If-None-Match`, nó có ưu tiên theo quy tắc conditional request đối với `If-Modified-Since`.

### 11.4. 304 giảm băng thông, không xóa chi phí upstream

Nếu CDN phải gọi origin để nhận 304, response nhỏ hơn 200 có body nhưng vẫn tốn:

- Một network round trip.
- Một lượt xử lý HTTP ở server.
- Có thể là database read/lookup nếu validator phải tính từ dữ liệu.

Vì vậy nên phân biệt **fresh cache hit không cần upstream** với **successful revalidation 304 có upstream call**. Cả hai có lợi, nhưng nguồn tiết kiệm khác nhau.

## 12. Cache key theo bản thể representation và biến thể dữ liệu

Một cache entry chỉ được dùng khi request mới yêu cầu **cùng representation đã được phép lưu**.

### 12.1. Ví dụ catalog hai ngôn ngữ

~~~http
GET /v1/catalog/BOOK-42 HTTP/1.1
Accept-Language: vi-VN

HTTP/1.1 200 OK
Cache-Control: public, max-age=120
Vary: Accept-Language

{"sku":"BOOK-42","title":"Sách nền tảng API"}
~~~

Response cho tiếng Anh:

~~~http
GET /v1/catalog/BOOK-42 HTTP/1.1
Accept-Language: en-US

HTTP/1.1 200 OK
Cache-Control: public, max-age=120
Vary: Accept-Language

{"sku":"BOOK-42","title":"API Fundamentals Book"}
~~~

Một HTTP cache tuân thủ `Vary` không được dùng entry tiếng Việt để đáp ứng request có giá trị `Accept-Language` không phù hợp.

### 12.2. Ngôn ngữ có thể được chọn theo query hoặc path

Thiết kế khác:

~~~http
GET /v1/catalog/BOOK-42?locale=vi-VN HTTP/1.1
~~~

Khi locale nằm trong URI, đó là một phần của target URI/cache key; không bắt buộc dùng `Vary: Accept-Language` nếu response thật sự không phụ thuộc header ấy.

**Giảm biến thể không cần thiết** giúp hit rate tốt và đơn giản hơn. Có thể chuẩn hóa locale thành một tập rõ ràng thay vì vary trên mọi chuỗi do browser gửi. Tuy nhiên, normalization phải giữ đúng nghĩa nghiệp vụ.

### 12.3. Currency và giá có thể là dữ liệu nhạy cảm với ngữ cảnh

`currency=VND` và `currency=USD` không chỉ khác biểu diễn số. Giá có thể phụ thuộc:

- Chính sách khu vực.
- Thuế và phí.
- Trạng thái khách hàng.
- Loại hợp đồng hoặc chiết khấu riêng.
- Thời điểm báo giá.

Nếu giá sau chiết khấu phụ thuộc tài khoản, đừng gửi một response cá nhân vào cache public chỉ vì sản phẩm SKU là công khai. Có thể tách:

- **Catalog public** có mô tả và giá niêm yết chung, cache qua CDN.
- **Personalized quote** theo caller/tenant, không shared-cache nếu không có cơ chế an toàn được kiểm chứng.

### 12.4. API version và schema

Nếu `/v1/products/BOOK-42` và `/v2/products/BOOK-42` có representation khác nhau, cache key không được gộp chỉ theo SKU.

Ngay cả cùng endpoint, thay đổi response theo `Accept` hoặc feature flag cũng cần chính sách biến thể tương ứng. Việc thêm field nhạy cảm vào representation public đang được cache có thể ảnh hưởng privacy nếu vẫn dùng cache policy cũ.

## 13. Phối hợp TTL qua nhiều tầng: “TTL ở origin” không phải tuổi dữ liệu cuối cùng

Giả sử một dữ liệu sản phẩm được cache ở các tầng:

~~~text
Database (nguồn thật)
    |
    v
Service Redis: TTL 5 phút
    |
    v
CDN: s-maxage=2 phút
    |
    v
Browser: max-age=30 giây
~~~

Nếu tất cả tầng **chỉ dựa TTL**, không có invalidation và một Redis entry đã gần hết hạn được dùng để tạo response HTTP mới, CDN có thể bắt đầu tính freshness từ response **mới được server tạo** dù dữ liệu cơ sở bên trong đã được cache từ nhiều phút trước.

### 13.1. Timeline minh họa

~~~text
T+00:00  Redis nhận product price = 100000, TTL 5 phút
T+00:01  Database cập nhật price = 120000
T+04:59  Redis vẫn trả giá 100000
T+04:59  Origin tạo response HTTP mới từ Redis
T+04:59  CDN cache response ấy thêm tối đa 2 phút
T+06:59  CDN có thể vẫn trả giá 100000 trong cửa sổ cho phép
~~~

Nếu browser nhận response stale từ CDN gần lúc CDN hết freshness, browser có thể giữ thêm freshness riêng theo HTTP metadata hợp lệ. Cần phân tích chính xác **Age và thời điểm tạo response**, nhưng kết luận kiến trúc vẫn là:

**TTL service cache và freshness HTTP ở CDN/client không tự hợp thành một giới hạn đơn giản nếu origin đóng gói lại dữ liệu cũ như response mới.**

### 13.2. Cách giảm “tích tuổi dữ liệu”

- Chọn policy end-to-end từ **maximum acceptable data age**, không đặt TTL độc lập vô căn cứ.
- Invalidate service cache khi update nếu consistency cần nhanh hơn TTL.
- Gắn **data version/updatedAt** đáng tin vào bản ghi đã lưu.
- Có cơ chế không phát freshness HTTP dài hơn mức chấp nhận khi dữ liệu nguồn đã cũ.
- Dùng ETag/version gắn với representation thực tế, không chỉ timestamp lúc HTTP response được sinh.
- Với dữ liệu giá/stock có tính quyết định nghiệp vụ, **đọc lại authoritative source khi thực hiện giao dịch** dù catalog có thể cache.

Ví dụ **dữ liệu hiển thị catalog** có thể chấp nhận sai lệch ngắn, còn giá giao dịch phải được xác nhận ở bước thanh toán theo điều kiện hợp đồng.

### 13.3. Đừng nhầm `Age` của HTTP response với tuổi của object Redis

HTTP `Age` phản ánh tuổi response theo cơ chế HTTP caching. Nó không tự biết:

~~~text
Redis object được load từ DB cách đây 4 phút.
~~~

Nếu origin vừa phát sinh một HTTP 200 mới từ Redis cũ, HTTP cache phía ngoài có thể thấy response mới. Muốn giới hạn **age của dữ liệu nghiệp vụ**, ứng dụng phải quản lý thông tin ấy riêng.

## 14. Cache invalidation: thay dữ liệu tại origin chưa làm mất mọi bản sao

### 14.1. Cập nhật dữ liệu và nhiều lớp cache

Giả sử người quản trị sửa mô tả sản phẩm:

~~~http
PATCH /v1/products/BOOK-42 HTTP/1.1
Host: api.example.com
Authorization: Bearer <admin-token-redacted>
Content-Type: application/merge-patch+json

{"title":"Sách API bản mới"}
~~~

Sau khi database commit, những nơi có thể còn bản cũ:

1. Cache L1 của nhiều service instances.
2. Redis L2.
3. Reverse proxy cache.
4. CDN edge ở nhiều POP.
5. Browser/app cache của người dùng.

**Một `PATCH 200 OK` không tự đảm bảo mọi cache đã nhận dữ liệu mới ngay lập tức.**

### 14.2. Vô hiệu hóa đúng tầng

| Cache | Cách invalidation thường thấy | Điểm cần kiểm tra |
| --- | --- | --- |
| Client HTTP | Expire/revalidate, URL version, refresh chủ động | Không purge từ server theo kiểu điều khiển trực tiếp tất cả thiết bị |
| Client application state | Invalidate query key, clear khi logout/account switch | HTTP headers không tự sửa state cache của framework |
| Proxy | Purge/invalidate theo URI/key, TTL | Có thể nhiều reverse proxy instances |
| CDN | Purge URL/tag/prefix, versioned URL, TTL | Propagation và shield tier; không chắc instant |
| Service L1 | Local evict, pub/sub, version check, TTL | Replica có thể bỏ lỡ event invalidation |
| Service L2 | Delete/update key, TTL, generation key | Race giữa fill và invalidation |

### 14.3. HTTP cache có quy tắc riêng cho unsafe methods

HTTP caches có những quy tắc vô hiệu hóa một số stored responses khi nhận non-error response đối với **unsafe request method** liên quan đến target URI và các URI phù hợp khác theo semantics. Nhưng:

- Không phải mọi cache nhìn thấy request `PATCH`/`PUT` ấy; nhiều update đi qua kênh admin khác.
- Không mặc định nó biết những URL liên quan như `/products?category=books` hoặc `/home/featured`.
- Không bao gồm cache object trong Redis do ứng dụng tự quản.
- Không tự purge mọi CDN POP nếu update không đi qua cùng cache/proxy hoặc purge mechanism.

Vì vậy cần **domain invalidation plan** cho các representation phụ thuộc dữ liệu, không trông chờ HTTP tự giải quyết mọi quan hệ.

### 14.4. Invalidate theo dependency graph

Khi `BOOK-42` đổi:

~~~text
Product entity BOOK-42
  |
  +--> /v1/products/BOOK-42
  +--> /v1/catalog?category=books
  +--> /v1/search?q=api
  +--> /v1/home/featured
  +--> recommendation summary / cached count
~~~

Xóa duy nhất key `product:BOOK-42` có thể **chưa đủ** nếu những response tổng hợp vẫn có bản cũ. Có thể dùng:

- **Purge by tag/surrogate key** nếu cache hỗ trợ và quy trình gắn tag đúng.
- **Versioned generation** cho tập dữ liệu (catalog version).
- **TTL ngắn** cho những query khó invalidation chính xác.
- **Event-driven invalidation** cho các services phụ thuộc.
- **Materialized view refresh** và version kiểm chứng.

Không nên dùng invalidation theo wildcard quá rộng mà không hiểu tác động tải lên origin.

## 15. URL versioned cho tài nguyên tĩnh và purge cho dữ liệu động

### 15.1. Static assets: đổi URL khi đổi nội dung

Ví dụ:

~~~text
/assets/app.2c6f8b.js
/assets/app.a91d03.js
~~~

Nếu filename chứa content hash và nội dung tại URL đó không đổi, có thể dùng:

~~~http
Cache-Control: public, max-age=31536000, immutable
~~~

TTL một năm là **ví dụ thường dùng cho asset fingerprinted**, không nên áp dụng cho endpoint có nội dung thay đổi tại cùng URI.

Khi deploy bản mới, HTML/manifest trỏ tới URL mới; cache cũ có thể tiếp tục tồn tại nhưng không bị yêu cầu cho bản asset mới.

### 15.2. Dynamic API cần phân biệt cache freshness và tính đúng của giao dịch

Ví dụ catalog public:

~~~http
GET /v1/catalog/BOOK-42
Cache-Control: public, max-age=30, s-maxage=120
~~~

Chính sách này có thể phù hợp cho **hiển thị dữ liệu tham khảo**. Nhưng endpoint xác nhận giao dịch phải:

- Kiểm tra lại giá/stock/hạn mức theo nguồn có thẩm quyền.
- Không tin tuyệt đối số hiển thị đã cache.
- Xử lý conflict nếu thông tin thay đổi.
- Không xem purge CDN như một transaction barrier.

### 15.3. Purge CDN không thu hồi response đã tải về client

Nếu browser đã lưu `/v1/catalog/BOOK-42` với `max-age=30`, việc purge CDN ở giây thứ 5 **không buộc browser lập tức phát request mới**. Browser có thể tiếp tục dùng entry local còn fresh.

Nếu sản phẩm yêu cầu thay đổi được thấy ngay, nên cân nhắc:

- TTL client ngắn hơn.
- Revalidation bắt buộc khi mở một workflow quan trọng.
- Signal refresh ở ứng dụng.
- Versioned resource/config reference hoặc subscription.

Không tuyên bố “purge thành công nghĩa tất cả người dùng đã thấy giá mới”.

## 16. Cache-aside, read-through, write-through và write-behind ở tầng dịch vụ

Các mẫu này áp dụng chủ yếu cho **application cache**, không đồng nghĩa HTTP caching directives.

### 16.1. Cache-aside (lazy loading)

~~~text
GET entity:
    value = cache.get(key)
    if value exists:
        return value
    value = database.read(id)
    cache.set(key, value, ttl)
    return value

UPDATE entity:
    database.update(entity)
    cache.invalidate(key)
~~~

Ưu điểm: đơn giản, chỉ cache item được đọc. Rủi ro: race giữa **read miss**, **database update** và **cache fill**; cùng với nguy cơ stale khi evict event bị mất.

### 16.2. Read-through

~~~text
Service reads key
    -> caching layer tự load từ nguồn khi miss
~~~

Cache layer chịu trách nhiệm fill, TTL và một phần consistency policy. Điều này giảm code trong application nhưng không tự loại bỏ tenant key hoặc invalidation errors.

### 16.3. Write-through

~~~text
Write operation
    -> cập nhật durable source và cache theo một quy trình xác định
~~~

Có thể giảm stale trong điều kiện bình thường, nhưng **cập nhật DB và Redis không mặc nhiên là một transaction nguyên tử**. Cần thiết kế fail cases, ordering và version. “Write-through” là tên pattern, không phải bằng chứng hai nơi luôn đồng bộ tuyệt đối.

### 16.4. Write-behind / write-back

~~~text
Write operation
    -> cache nhận thay đổi
    -> durable source được ghi sau
~~~

Có thể tăng throughput cho workload phù hợp, nhưng có nguy cơ:

- Mất dữ liệu nếu cache chưa durable mà crash.
- Khó xử lý thứ tự writes.
- Đọc dữ liệu chưa được commit ở source.
- Vi phạm durability của nghiệp vụ quan trọng.

Với thanh toán hoặc thay đổi quyền, **không nên dùng write-behind tùy tiện** như thể response 200 đã đồng nghĩa database durable commit.

### 16.5. Chọn pattern theo nguồn có thẩm quyền

| Workload | Pattern thường cân nhắc | Điều kiện quan trọng |
| --- | --- | --- |
| Product catalog | Cache-aside/read-through + invalidation | Chấp nhận stale giới hạn |
| Feature flags ít đổi | L1 + version/TTL | Cẩn trọng policy thay đổi quyền bảo mật |
| Aggregate dashboard | Materialized/cache tính toán | Cần hiển thị thời điểm số liệu |
| Session/access control | Cấu trúc chuyên biệt + thời hạn/revocation | Không giữ quyền cũ ngoài policy |
| Payment/balance | Nguồn có thẩm quyền và transaction | Không dùng stale cache để quyết định charge |

## 17. Race conditions khi invalidate service cache

### 17.1. Race giữa reader và writer

Cache-aside có thể gặp tình huống:

~~~mermaid
sequenceDiagram
    participant R as Reader
    participant C as Redis Cache
    participant D as Database
    participant W as Writer
    R->>C: GET product (miss)
    R->>D: SELECT product (giá cũ)
    W->>D: UPDATE product (giá mới) + COMMIT
    W->>C: DEL product cache key
    R->>C: SET product (giá cũ vừa đọc)
    Note over C: Bản cũ được nạp lại sau invalidation
~~~

Nếu không có version/điều phối, entry cũ có thể tồn tại đến TTL dù writer đã **delete key sau commit**.

### 17.2. Những cách giảm race

- Gắn **resource version** và chỉ cache/serve dữ liệu đáp ứng version policy.
- Dùng key theo generation/version để writer làm thế hệ cũ không còn được tham chiếu.
- Sắp xếp thứ tự cập nhật và invalidation theo event có sequence.
- Dùng update-in-cache có kiểm soát version/CAS khi phù hợp.
- TTL hữu hạn như một giới hạn phục hồi nếu event bị mất.
- Với dữ liệu cần consistency mạnh, **đọc authoritative source** hoặc dùng transaction/coherent cache architecture.

Không có một “double delete” với khoảng sleep cố định nào chứng minh chặn mọi race trong mọi hệ thống. Phải kiểm thử theo đặc tính lưu trữ và yêu cầu nghiệp vụ.

### 17.3. Cache update và event-driven invalidation

Khi service cập nhật database rồi publish event `ProductUpdated`, các consumers có thể xóa entry của mình. Nếu event được publish **sau commit** nhưng process crash trước publish, invalidation bị mất. Có thể dùng **transactional outbox** cho event bền vững, publisher retry và consumer idempotent.

Ngay cả khi event delivery đáng tin, **propagation có độ trễ**. Mô hình này thường đáp ứng eventual consistency, không tự tạo strong consistency trên toàn bộ cache layers.

## 18. Cache stampede, thundering herd và hot key

### 18.1. Cache stampede là gì?

Nếu 10.000 requests cùng cần một product catalog entry vừa hết TTL:

~~~text
T+0: cache key BOOK-42 expires
T+1: 10.000 requests miss cùng key
T+2: 10.000 queries chạy vào database
~~~

Tầng cache đã định để giảm tải nhưng **đúng thời điểm hết hạn lại gây đột biến**.

### 18.2. Chiến lược chống stampede

| Cơ chế | Tác dụng | Lưu ý |
| --- | --- | --- |
| **Request coalescing/single-flight** | Một worker load, các request khác chờ cùng kết quả | Cần bound wait và xử lý loader crash |
| **TTL jitter** | Làm các key hết hạn rải đều | Không tự xử lý một **hot key duy nhất** |
| **Stale-while-revalidate** | Dùng bản cũ trong một cửa sổ và refresh nền | Chỉ dùng nơi stale được phép |
| **Background pre-warm** | Load dữ liệu trước khi TTL hết | Không load thừa mọi key lạnh |
| **Semaphore/bulkhead** | Giới hạn DB load do cache miss | Requests dư cần queue/fail fast phù hợp |
| **Negative caching** | Giảm truy vấn lặp cho giá trị không tồn tại | TTL phải ngắn/phù hợp, tránh che resource mới |
| **Tiered cache/shield** | Giảm nhiều edge cùng về origin | Độ mới và invalidate thêm phức tạp |

### 18.3. Phân biệt stale-while-revalidate HTTP và SWR ứng dụng

Một CDN có thể tôn trọng `stale-while-revalidate` nếu hỗ trợ và policy cho phép. Một service cache có thể tự viết logic:

~~~text
if entry.fresh:
    return entry.value

if entry.staleWithinAllowedWindow:
    triggerOneBackgroundRefresh()
    return entry.value

return awaitLoadFreshValueWithinDeadline()
~~~

Đây là **mẫu ứng dụng**, không tự đồng bộ với HTTP headers. Phải bảo đảm giới hạn số refresh và không dùng stale với dữ liệu bắt buộc mới.

### 18.4. Negative caching không phải lúc nào cũng an toàn

Một API trả 404 vì tài nguyên không tồn tại hôm nay; vài giây sau resource có thể được tạo. Nếu service cache `NOT_FOUND` quá lâu, client tiếp tục nhìn 404.

Hơn nữa, 404 có thể là **cách giấu việc caller không có quyền xem tài nguyên**. Không cache một kết luận 404 toàn cục nếu kết quả thực chất phụ thuộc danh tính, tenant hoặc policy.

## 19. Dữ liệu quyền và multi-tenant: sai cache key là lỗi bảo mật

### 19.1. Tình huống BOLA qua cache

Giả sử endpoint:

~~~http
GET /v1/projects/PRJ-81/billing HTTP/1.1
Authorization: Bearer <redacted>
~~~

Ở tenant A, response có số tiền. Nếu Redis cache key chỉ là:

~~~text
billing:PRJ-81
~~~

mà `PRJ-81` không bảo đảm duy nhất toàn hệ thống hoặc dữ liệu hiển thị khác theo quyền, request tenant B có thể nhận sai response nếu application lookup trước authorization hoặc lưu projection đã gắn quyền của A.

Một cache key có thể cần:

~~~text
billing:tenant-A:project-PRJ-81:permission-view-v3
~~~

Đây chỉ là **minh họa nguyên tắc**, không phải chuỗi khóa chuẩn. Việc đưa permission vào key đòi chiến lược invalidation khi role/policy đổi; vì vậy với dữ liệu nhạy cảm, giải pháp đơn giản và an toàn có thể là **không cache final personalized response ở shared tầng**.

### 19.2. Kiểm tra authz ở đâu?

Một luồng an toàn có thể là:

~~~text
1. Xác thực caller
2. Xác định tenant và resource theo nguồn tin cậy
3. Kiểm tra quyền thực hiện GET
4. Lookup cached underlying entity theo key đúng scope
5. Chỉ project những fields caller được phép xem
6. Trả HTTP response với private/no-store policy phù hợp
~~~

Không được coi việc cache chứa object hợp lệ là bằng chứng caller có quyền đọc object đó.

### 19.3. Revocation và stale permission

Nếu user bị thu hồi quyền vào 10:00 nhưng service cache authorization decision 10 phút, user có thể tiếp tục được cấp quyền cho đến khi cache hết hạn **nếu hệ thống không invalidate/quản lý phiên bản**.

Cần thiết kế revocation latency theo rủi ro:

- Permission cache TTL ngắn, hoặc invalidation có xác nhận.
- Resource/role policy version check.
- Denylist/session revoke khi cần.
- Audit và giám sát quyền đã thay đổi.
- Fail policy khi nguồn kiểm tra quyền không sẵn sàng.

Đừng áp dụng cùng TTL như catalog công khai cho kết quả phân quyền quan trọng.

### 19.4. Cache poisoning và cache deception

Lỗi có thể xảy ra khi hệ thống nhầm lẫn về **URL/path, query, header, nội dung public/private hoặc quy tắc canonicalization** giữa proxy/CDN và origin. Cần:

- Quy tắc route/cache key đồng nhất.
- Chỉ cache response đã phân loại rõ.
- Không gộp kết quả theo host/tenant chưa xác thực.
- Kiểm tra `Vary` và các custom header có ảnh hưởng dữ liệu.
- Test response không chứa `Set-Cookie`/token cá nhân khi cho shared-cache.
- Chặn input không hợp lệ, giới hạn các biến thể do caller điều khiển.

Không nên dùng “cache tất cả status 200” như mặc định cho API có dữ liệu phân quyền.

## 20. Phân biệt freshness, consistency và cache hit trong giao dịch

### 20.1. Dữ liệu hiển thị và quyết định nghiệp vụ

Ví dụ:

- Catalog trả `stockAvailable=4` được cache 30 giây.
- Client đặt hàng sau 20 giây.
- Trong thời gian đó người khác mua hết hàng.

Checkout **không được tin stockAvailable=4 là một lock**. Nó phải kiểm tra và giữ hàng qua operation có consistency/concurrency policy phù hợp.

~~~mermaid
flowchart TD
    A["GET catalog qua CDN/cache"] --> B["Hiển thị giá và hàng tham khảo"]
    B --> C["POST checkout operation"]
    C --> D["Xác thực + kiểm tra phiên bản/quy tắc"]
    D --> E["Đặt reservation từ nguồn có thẩm quyền"]
    E --> F["Kết quả nghiệp vụ"]
~~~

### 20.2. Read-your-writes với các tầng cache

User sửa profile rồi ngay lập tức GET profile:

~~~text
PATCH /v1/profile -> 200 OK, DB committed
GET   /v1/profile -> body cũ từ cache
~~~

Nếu contract hứa **read-your-writes**, tình huống này là lỗi cần giải quyết. Có thể:

- Đối với dữ liệu riêng tư, không shared-cache GET profile.
- Invalidate client state và service cache khi update.
- Trả resource version/ETag mới; GET có điều kiện/version-aware.
- Dùng read path tương thích consistency requirement.
- Nếu không có strong guarantee, **công bố độ trễ hội tụ** thay vì ngầm hứa cập nhật tức thì.

### 20.3. ETag cho caching khác If-Match cho cập nhật đồng thời

| Header | Thường dùng trong | Mục đích |
| --- | --- | --- |
| `If-None-Match` | GET/HEAD có điều kiện | Revalidate cache; nhận 304 khi representation chưa đổi |
| `If-Match` | PUT/PATCH/DELETE có điều kiện | Tránh ghi đè resource khi validator không còn khớp |
| `ETag` | Response | Cung cấp validator gắn với representation |

Khi một PATCH dùng `If-Match` thất bại 412, đó **không phải một cache miss thông thường**. Nó báo precondition cập nhật không thỏa.

### 20.4. Không dùng CDN cache làm “nguồn sự thật”

Một CDN/cache không được tin tuyệt đối cho những hành động:

- Trừ tiền.
- Xác minh quyền cập nhật tài nguyên.
- Cấp/quản lý secret.
- Quyết định số dư.
- Đóng hoặc hoàn tất giao dịch có bất biến quan trọng.

Cache có thể phục vụ **dữ liệu tham khảo**, nhưng operation ghi phải áp dụng validation và authorization từ nguồn đáng tin trong ranh giới nhất quán phù hợp.
## 21. Quan sát cache: response được trả từ tầng nào?

Khi client báo “dữ liệu cũ”, câu hỏi đầu tiên không phải “Redis có lỗi không?” mà là **“response này được phục vụ từ tầng nào, với entry nào và tại sao nó được xem là hợp lệ?”**

### 21.1. Những tín hiệu HTTP hữu ích

~~~http
HTTP/1.1 200 OK
Cache-Control: public, max-age=30, s-maxage=120
ETag: "product-v18"
Age: 37
Cache-Status: "edge"; hit; ttl=83
Content-Type: application/json

{"sku":"BOOK-42","priceMinor":120000}
~~~

`Cache-Status` là một HTTP response field được chuẩn hóa để báo thông tin về các cache tham gia; ví dụ trên **minh họa** cache tên `edge` có hit và remaining TTL. Không phải CDN/proxy nào cũng bật hoặc hỗ trợ field này, và metadata có thể được giản lược vì lý do bảo mật.

Nhiều CDN dùng header triển khai riêng như:

~~~http
X-Cache: HIT
~~~

`X-Cache` **không có một ngữ nghĩa tiêu chuẩn chung** giữa mọi nhà cung cấp. Cần tra tài liệu hệ thống đang dùng, không xây API business contract dựa cứng vào chuỗi này.

### 21.2. Các trạng thái cần tách

| Trạng thái vận hành | Câu hỏi | Dấu hiệu cần tìm |
| --- | --- | --- |
| **Fresh hit** | Cache trả ngay không gọi upstream? | Cache-status hit, Age, giảm origin requests |
| **Revalidated hit** | Cache đã giữ body nhưng xác minh lại? | Conditional GET/304 trên upstream |
| **Miss/fill** | Entry chưa có nên phải tải từ origin? | Origin request, cache fill latency |
| **Bypass** | Có rule khiến cache không lưu/không dùng? | no-store, auth rules, query/cookie policy |
| **Stale served** | Vì sao được phép trả bản cũ? | stale-while-revalidate/stale-if-error hoặc rule custom |
| **Eviction** | Entry biến mất vì memory/capacity? | Cache capacity, eviction counters |
| **Purged/invalidated** | Có lệnh xóa entry theo chủ đích? | Purge audit, invalidation event |

Không nhầm một origin HTTP 200 được trả sau CDN miss với HTTP 200 được CDN phục vụ từ cache: cùng mã status nhưng **đường đi và tải hệ thống khác nhau**.

### 21.3. Các metrics cần có theo từng tầng

- Client: tỷ lệ request không cần network, số revalidation, độ trễ cảm nhận.
- CDN/proxy: hit ratio, byte hit ratio, origin offload, cache fill rate, 304 rate.
- Service: L1/L2 hit ratio, DB query reduction, cache lookup latency.
- Cache correctness: stale served rate, tuổi dữ liệu nghiệp vụ, số lần purge/invalidation.
- Reliability: stampede rate, load coalescing, Redis errors, origin saturation, timeout.
- Security: cache policy violations, blocked attempts truy cập chéo tenant, không log secret.

**Hit ratio cao không tự đồng nghĩa hiệu năng tốt.** Cache có thể hit 99% request nhỏ nhưng miss 1% request cực nặng làm backend quá tải. Cần phân tích **byte offload, origin load, p95/p99 latency và chi phí fill**.

### 21.4. Đừng dùng key thô làm metric label

Các key chứa user ID, tenant ID, query text, token hoặc ID tài nguyên có thể gây **cardinality bùng nổ** và lộ thông tin. Dùng nhãn tổng quát như cache layer, endpoint group, outcome, policy và tenant class; dữ liệu chi tiết để trong traces/logs được phân quyền và có retention.

## 22. Tính lợi ích hiệu năng: số hit không phải toàn bộ bức tranh

Một ví dụ đơn giản:

~~~text
80% requests: cache hit 10 ms
20% requests: cache miss 200 ms

Average latency (minh họa):
  0.8 * 10 + 0.2 * 200 = 48 ms
~~~

Nếu không cache và mọi request đều tốn 200 ms, trung bình có thể giảm đáng kể. Nhưng:

- Đây là **weighted average giả định**, không phải dự đoán p95/p99.
- Misses có thể đến theo cụm khi nhiều key cùng hết TTL.
- Cache lookup cũng có cost và có thể lỗi.
- Nội dung stale có thể làm tăng lỗi nghiệp vụ hoặc traffic sửa chữa.
- Một CDN hit làm giảm network đến origin; một Redis hit **vẫn phải gọi API origin** và chỉ tiết kiệm DB/computation.

### 22.1. Lợi ích khác nhau theo vị trí

| Tầng cache hit | Thành phần thường được bỏ qua | Lợi ích tiêu biểu |
| --- | --- | --- |
| **Client HTTP** | Network, CDN/proxy/origin | Latency rất thấp; tiết kiệm dữ liệu người dùng |
| **Forward proxy** | Network từ proxy tới origin | Giảm traffic từ tổ chức/cụm caller |
| **CDN edge** | Đường về origin, gateway, API service và DB | Giảm latency địa lý và origin load |
| **Reverse proxy** | API handler/service và DB | Giảm service request processing |
| **Service L1** | Redis/network + database/downstream trong một số flow | Giảm latency nội bộ rất mạnh |
| **Service L2** | Database/downstream/query expensive | Giảm tải nguồn có thẩm quyền |

Không phải cache hit ở L1 giúp client bỏ network round trip đến API. Nó chỉ giảm thời gian xử lý **bên trong service**.

### 22.2. Cách chọn chỉ tiêu phù hợp

Khi tối ưu CDN:

- Đo origin request count/byte offload.
- Đo latency theo vùng và POP.
- Đo purge propagation và stale served.

Khi tối ưu service:

- Đo DB QPS, query latency và CPU.
- Đo Redis hit/miss, memory, eviction và network.
- Đo inconsistency sau write.

Khi tối ưu client:

- Đo time-to-data và offline experience.
- Đo lần GET không cần network và revalidation.
- Kiểm tra logout/account switch không để lộ dữ liệu.

## 23. Case study: thiết kế cache cho một nền tảng bán hàng

### 23.1. Bốn endpoint có tính chất khác nhau

Giả sử hệ thống có:

| Endpoint | Dữ liệu | Độ nhạy | Độ mới cần thiết |
| --- | --- | --- | --- |
| `GET /v1/products/BOOK-42` | Catalog mô tả công khai | Thấp | Có thể chấp nhận chậm vài chục giây |
| `GET /v1/products/BOOK-42/availability` | Tồn kho hiển thị | Trung bình | Cần tương đối mới, không phải nguồn quyết định cuối |
| `GET /v1/me/orders` | Đơn hàng cá nhân | Cao | Phải phân quyền; cập nhật nhanh |
| `POST /v1/checkout-operations` | Lệnh tạo nghiệp vụ | Cao | Không phục vụ như GET cache; cần idempotency và consistency |

**Không dùng chung một policy** chỉ vì tất cả đều đi qua cùng API gateway/CDN.

### 23.2. Catalog public

Request:

~~~http
GET /v1/products/BOOK-42?locale=vi-VN HTTP/1.1
Host: api.example.com
Accept: application/json
~~~

Response:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: public, max-age=30, s-maxage=120
ETag: "product-BOOK-42-v18"

{
  "sku":"BOOK-42",
  "locale":"vi-VN",
  "title":"Sách nền tảng API",
  "listPriceMinor":120000,
  "currency":"VND"
}
~~~

Chiến lược:

1. Client HTTP cache có thể giữ fresh tối đa 30 giây.
2. CDN cache shared có thể giữ fresh theo `s-maxage=120` nếu các điều kiện caching khác cho phép.
3. Reverse proxy có thể cache bổ sung, nhưng cần tránh TTL chồng chéo thiếu kiểm soát.
4. Product Service Redis cache entity/catalog version, có invalidation theo update.
5. Khi đổi catalog, publish event và purge representation liên quan theo quy trình.
6. Consumer được hướng dẫn catalog price là **tham khảo**, checkout sẽ validate giá chính thức.

### 23.3. Availability cần cẩn trọng

Ví dụ:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: public, max-age=5, s-maxage=10

{"sku":"BOOK-42","displayAvailability":"limited"}
~~~

Các TTL **5/10 giây chỉ là ví dụ**, chưa phải khuyến nghị áp dụng cho sản phẩm thật. Quan trọng hơn:

- Không công bố `displayAvailability` là reservation.
- Khi tạo order, Inventory API phải kiểm tra và giữ hàng theo consistency requirement.
- Nếu user vừa thêm giỏ hàng hoặc thanh toán, UI có thể dùng kết quả operation thay vì chờ catalog cache đổi.

### 23.4. Đơn hàng cá nhân

~~~http
GET /v1/me/orders HTTP/1.1
Host: api.example.com
Authorization: Bearer <redacted>

HTTP/1.1 200 OK
Cache-Control: no-store
Content-Type: application/json

{"items":[{"id":"ORD-81","status":"paid"}]}
~~~

Hướng thiết kế:

- CDN/gateway không shared-cache nội dung này.
- AuthN/AuthZ phải xác định user và tenant trước khi trả.
- Không đưa token hoặc body đầy đủ vào logs.
- Nếu app có in-memory state cache, phải clear/partition theo user và refresh sau mutation.
- Nếu service dùng Redis, key cần scope đúng và consistency policy tương ứng.

### 23.5. Checkout không dùng response cache để chống tạo trùng

~~~http
POST /v1/checkout-operations HTTP/1.1
Host: api.example.com
Authorization: Bearer <redacted>
Content-Type: application/json
Idempotency-Key: checkout-ORD-81-01

{"orderId":"ORD-81"}
~~~

**Idempotency-Key không phải một CDN cache key cho POST.** Server phải quản lý operation record và business effect, không dựa vào HTTP response cache để bảo đảm không charge trùng.

Nếu request timeout sau commit, client phải tra cứu operation hoặc retry **cùng ý định** theo hợp đồng. **Cache hit** và **idempotency** là hai cơ chế khác nhau.

### 23.6. Khi quản trị viên cập nhật catalog

~~~mermaid
sequenceDiagram
    participant A as Admin
    participant O as Product API
    participant D as DB
    participant R as Redis
    participant E as CDN
    participant C as Browser
    A->>O: PATCH product
    O->>D: Commit v19
    D-->>O: Success
    O->>R: Invalidate/version old entry
    O->>E: Purge product + dependent URLs
    O-->>A: Updated resource v19
    Note over E,C: Purge/TTL không nhất thiết đồng thời ở mọi tầng
    C->>C: Browser có thể còn entry fresh v18
    C->>E: Revalidation/refresh khi policy yêu cầu
    E-->>C: Representation v19 khi đã sẵn sàng
~~~

Trong triển khai production, invalidation thường cần cơ chế **outbox/event/retry**, chứ không nhất thiết là các lời gọi đồng bộ trong cùng HTTP PATCH. Nếu cập nhật thành công nhưng purge thất bại, hệ thống cần giám sát và có **recovery path**.

## 24. Một quy trình chẩn đoán “response bị cũ”

Khi khách hàng báo “tôi vừa cập nhật nhưng GET trả giá trị cũ”, đừng xóa toàn bộ cache ngay. Hãy lần theo đường đi:

### 24.1. Câu hỏi điều tra

1. Response được gửi từ **client HTTP cache**, client state cache, CDN, proxy hay origin?
2. Request có thực sự đến gateway/origin không?
3. Header `Cache-Control`, `Age`, `ETag`, `Vary` và cache diagnostics là gì?
4. Tầng nào lưu entry theo key nào? Query/header/tenant có bị bỏ khỏi key không?
5. Origin dùng Redis hay database? Dữ liệu **tại nguồn có thẩm quyền** đã đổi chưa?
6. Các cache có đúng TTL và invalidation event không?
7. Có **replica lag**, delayed outbox hoặc multi-region propagation không?
8. Client có stale state trong application cache dù HTTP đã fetch mới không?
9. Đây là stale **được phép theo hợp đồng** hay breach của read-after-write guarantee?
10. Có nguy cơ **cross-user/cross-tenant leakage** không? Nếu có, ưu tiên bảo mật trước tối ưu.

### 24.2. Một đường điều tra minh họa

~~~text
Browser GET -> trả giá cũ, không có network request
    => kiểm tra client cache/app state, TTL và logout/refresh

Browser GET -> CDN HIT, Age cao
    => kiểm tra CDN key, freshness, purge propagation

CDN MISS -> Origin 200 nhưng body cũ
    => kiểm tra reverse proxy/service L1/Redis/replica

Origin bypass cache -> DB vẫn cũ
    => kiểm tra transaction/update source và consistency
~~~

Không sử dụng cách “thêm query ngẫu nhiên vào mọi request để né CDN” như giải pháp lâu dài: nó có thể làm mất cache hit ratio, gây bùng nổ origin traffic và che lỗi key/invalidation. Cache-busting có chủ đích phù hợp với **versioned assets** hoặc flow debug/test, không thay thế hợp đồng đúng.

### 24.3. Khi cần buộc kiểm tra nguồn

Client có thể gửi:

~~~http
GET /v1/products/BOOK-42 HTTP/1.1
Cache-Control: no-cache
~~~

Theo HTTP, request directive `no-cache` yêu cầu cache không dùng stored response để đáp ứng request nếu chưa validate thành công với origin. Nhưng:

- Cách một API client/app state cache xử lý request directive có thể khác.
- Nó không tự bypass Redis của service.
- Nó không buộc service đọc leader database nếu backend vẫn dùng read replica.
- Không phải authorization hoặc concurrency mechanism.

Khi kiểm thử, cần có endpoint/diagnostic đáng tin để xác nhận **authoritative state**, không chỉ xem HTTP body.

## 25. Hợp đồng API phải công bố cache behavior ở mức nào?

Một tài liệu API tốt nên nêu:

| Quy tắc | Ví dụ câu trả lời |
| --- | --- |
| Response nào có thể cache | Public catalog GET, không cache profile GET |
| Cache scope | Shared public, private hoặc no-store |
| Freshness | Browser 30 giây, shared cache 120 giây nếu hỗ trợ |
| Revalidation | ETag, If-None-Match, 304 |
| Variants | Query locale/currency, header Accept-Language nếu sử dụng |
| Invalidation | Purge/event/version on product update; có thể có propagation lag |
| Consistency | Catalog là dữ liệu tham khảo, checkout đọc authoritative state |
| Error caching | Có/không cache 404/5xx, TTL và scope như thế nào |
| Access control | Không shared-cache các response theo user/tenant |
| Privacy | no-store cho response chứa PII/secret |
| Monitoring | Header chẩn đoán nếu có, không buộc phụ thuộc vendor |

Không nên hứa “GET luôn trả dữ liệu mới nhất” khi chủ ý thiết kế CDN với `s-maxage=300` và không có cơ chế bảo đảm read-after-write.

### 25.1. OpenAPI có thể tài liệu hóa response headers

Ví dụ rút gọn:

~~~yaml
paths:
  /v1/products/{sku}:
    get:
      summary: Read public product catalog entry
      parameters:
        - name: sku
          in: path
          required: true
          schema: {type: string}
      responses:
        '200':
          description: >
            Public catalog response. May be served from HTTP caches.
            Prices shown here are not a guaranteed checkout quote.
          headers:
            Cache-Control:
              description: HTTP cache policy for this response
              schema: {type: string}
            ETag:
              description: Validator for conditional requests
              schema: {type: string}
            Vary:
              description: Headers affecting representation selection
              schema: {type: string}
          content:
            application/json:
              schema:
                type: object
                properties:
                  sku: {type: string}
                  title: {type: string}
                  listPriceMinor: {type: integer}
        '304':
          description: Representation not modified for conditional GET
~~~

Đây là **mẫu OpenAPI rút gọn**; chưa gồm error responses, security và schema validation đầy đủ. Cần ghi rõ cache policy là **cam kết origin trả headers và nghĩa của representation**, không tự đảm bảo mọi proxy/CDN lưu response.

### 25.2. Khi thay đổi cache policy có cần version không?

Không phải mọi thay đổi TTL đều cần API version mới, nhưng nó có thể ảnh hưởng hành vi consumer:

- Tăng TTL của giá có thể làm dữ liệu cũ lâu hơn dự kiến.
- Đổi `private` sang `public` có thể gây rủi ro bảo mật nghiêm trọng.
- Bỏ `Vary` có thể trộn các response khác ngôn ngữ.
- Đổi ETag semantics ảnh hưởng conditional GET và cập nhật dùng `If-Match`.
- Thêm personalized fields vào endpoint trước đây public có thể làm policy cũ không còn an toàn.

Đánh giá thay đổi dựa trên **semantics, privacy, consistency và backward compatibility**, không chỉ việc schema JSON vẫn parse được.

## 26. Bảng kiểm thử cho từng tầng cache

| Trường hợp | Điều cần xác minh |
| --- | --- |
| Browser GET lần đầu, lần sau trong max-age | Client hit đúng entry, không gọi network khi phù hợp |
| Đổi account trong cùng app session | Không trả data cá nhân của account cũ |
| Browser có `no-store` response | HTTP cache không giữ lại response theo policy |
| App state cache sau logout | Dữ liệu riêng tư được clear/partition độc lập với HTTP cache |
| Forward proxy trên HTTPS tunnel | Không giả định proxy xem được response để cache |
| Reverse proxy không bật cache | Không mặc định có hit chỉ vì đứng trước origin |
| CDN ở hai POP | Hiểu propagation lag và không hứa cập nhật đồng thời |
| CDN nhận `s-maxage` khác `max-age` | Shared/private freshness hoạt động theo đúng quy tắc |
| Cache `Vary: Accept-Language` | Không trả body tiếng Việt cho request en-US |
| Query `currency=VND` và `currency=USD` | Không gộp entry khác ý nghĩa |
| Request mang Authorization | Không dùng response riêng từ shared cache trái policy |
| Response có `Set-Cookie` | Không coi cookie là cơ chế chặn cache thay cho policy |
| Response `private` | Chỉ private cache được phép lưu theo semantics |
| Response `no-cache` | Có thể lưu nhưng phải revalidate trước khi reuse |
| ETag còn khớp | Conditional GET nhận 304 đúng, không gửi body |
| ETag đã đổi | Trả 200 representation mới và validator mới |
| Weak ETag và If-Match | Không dùng weak validator để pass strong comparison |
| `Age` khi qua nhiều shared caches | Không reset tuổi không hợp lệ để kéo dài freshness |
| CDN purge xong, browser vẫn fresh | Phản ánh đúng giới hạn purge từ xa |
| Redis L2 hit, CDN miss | Origin vẫn gọi service, DB có thể không bị truy vấn |
| Service L1 ở nhiều replica | Invalidation hoặc TTL xử lý stale có kiểm soát |
| Race giữa reader cache fill và writer evict | Không để stale vượt freshness/consistency contract |
| 10.000 request cùng miss hot key | Có coalescing/bulkhead, DB không bị stampede quá mức |
| Redis tạm lỗi | Fallback/degraded mode không làm sai authz hoặc overload DB |
| 404 negative cache | Không che tài nguyên mới quá lâu, không chia sẻ 404 phụ thuộc quyền |
| User bị revoke quyền | Cached authorization không cho truy cập quá thời hạn policy |
| Catalog dữ liệu cũ nhưng checkout mới | Checkout xác minh giá/stock từ nguồn nghiệp vụ phù hợp |
| Thay schema API version | Cache key không trộn v1/v2 |
| CDN error caching | 5xx/404 chỉ được cache khi policy cho phép và có TTL phù hợp |
| Cache-Status và X-Cache | Chẩn đoán đúng nhưng không phụ thuộc vendor-specific metadata |
| Cache key chứa tenant | Không truy xuất dữ liệu tenant khác khi ID trùng |

### 26.1. Kiểm thử rò rỉ dữ liệu xuyên tenant

~~~text
Given tenant A and tenant B
and a resource identifier which may be similar across tenants

When tenant A requests a protected response
and the shared cache has a stored entry
and tenant B requests the same endpoint path

Then:
    tenant B is authorized independently
    tenant B never receives tenant A private response
    cache policy prevents unsafe shared storage/reuse
    request logs do not contain raw access tokens
~~~

Đây là pseudocode tiêu chí, dùng **test tokens và dữ liệu giả**. Không kiểm thử bằng cách cố truy xuất dữ liệu thật của tenant khác.

### 26.2. Kiểm thử tính nhất quán sau cập nhật

~~~text
Given product BOOK-42 with version v18
and CDN + Redis + browser caches populated

When an authorized update commits version v19

Then:
    authoritative database shows v19
    invalidation events/purge operations are emitted correctly
    each cache behaves within its documented freshness bounds
    client refresh flow obtains v19 when required
    checkout does not trust stale v18 data for final decision
~~~

Nếu contract chỉ hứa eventual consistency, test cần xác nhận **giới hạn hội tụ và khả năng phát hiện lỗi**, không đòi mọi cache tức thời nhất quán nếu kiến trúc không hứa điều đó.

## 27. Những sai lầm phổ biến

| Sai lầm | Hậu quả | Hướng cải thiện |
| --- | --- | --- |
| “Có cache là CDN” | Bỏ qua browser, proxy, Redis và cache state ứng dụng | Lập bản đồ các tầng thực tế |
| “Proxy mặc định cache HTTPS” | Hiểu sai TLS tunnel và cấu hình proxy | Kiểm tra proxy role/TLS boundary |
| “CDN là cache khác hoàn toàn reverse proxy” | Không hiểu shared HTTP caching semantics | Xem CDN như reverse proxy phân tán với khả năng riêng |
| “Redis cache cũng tự tuân theo Cache-Control” | TTL service và HTTP không nhất quán | Thiết kế hai policy tường minh |
| “no-cache có nghĩa không lưu” | Gửi header sai yêu cầu bảo mật | Dùng no-store khi phải ngăn lưu |
| “private nghĩa là mã hóa” | Dữ liệu nhạy cảm vẫn nằm trong client cache | Dùng no-store và app storage policy khi cần |
| “Có Set-Cookie nên CDN không cache” | Có thể lưu/serve response sai | Cache-Control và shared cache rules đúng |
| “Hit cao nghĩa dữ liệu đúng” | Sai giá, sai tenant, stale permission | Kiểm tra correctness, freshness, authorization |
| Bỏ query ảnh hưởng representation | Giá hoặc ngôn ngữ bị trộn | Cache key giữ đúng query/variants |
| Bỏ Vary khi response theo header | Trả sai ngôn ngữ/encoding | Khai báo và triển khai Vary |
| Shared-cache profile JSON theo URL | Lộ thông tin cá nhân | no-store hoặc kiểm soát private an toàn |
| Purge CDN rồi nghĩ browser đã cập nhật | Client tiếp tục dùng fresh entry | TTL client/refresh/revalidation phù hợp |
| Invalidate Redis rồi nghĩ L1 của mọi replica đã xóa | Một số instance stale | Cluster invalidation/versioning/TTL |
| TTL mỗi tầng thiết lập độc lập | Tuổi dữ liệu thực tế cao hơn tưởng tượng | Tính freshness toàn tuyến |
| Cache-aside delete key mà không xử lý race | Stale value được fill lại | Version/CAS/generation/verification |
| Hết TTL hot key đồng thời | Cache stampede, DB overload | Coalescing, jitter, stale window, bulkhead |
| Cache 404 phụ thuộc quyền như public | Che/tố lộ tài nguyên sai | Kiểm soát scope và negative caching |
| Dùng giá catalog cache làm quyết định payment | Giao dịch sai khi giá đổi | Authoritative validation tại checkout |
| Cho rằng 304 không có cost | Vẫn phát network call tới origin | Phân biệt fresh hit với revalidation |
| Dùng `X-Cache` làm business response contract | Vendor đổi header làm client hỏng | Chỉ dùng diagnostics, không làm nguồn nghiệp vụ |

## 28. Bài tập tự kiểm tra

### Bài 1 — Cache nào gần người dùng nhất?

Browser GET sản phẩm lần đầu có network request, lần hai vẫn hiện JSON nhưng không có request mới trong network capture. Tầng cache nào nhiều khả năng phục vụ?

**Gợi ý:** Browser/client cache hoặc app state cache. Cần kiểm tra devtools và framework; không mặc định request đã đi tới CDN.

### Bài 2 — CDN hay reverse proxy?

Một CDN phục vụ nội dung từ POP toàn cầu. Nó có liên quan gì tới reverse proxy cache?

**Gợi ý:** CDN thường hoạt động như hệ thống reverse proxy cache phân tán; khác biệt vận hành là POP, routing, shield, purge và policy nhà cung cấp.

### Bài 3 — Forward proxy và HTTPS

Forward proxy chỉ tạo TLS tunnel từ client tới origin. Proxy có thấy plaintext JSON để lưu như HTTP response cache không?

**Gợi ý:** Không, trừ khi có cơ chế TLS interception/termination được thiết kế riêng. Không mặc định HTTPS tunnel proxy có response plaintext.

### Bài 4 — `no-cache` và `no-store`

Endpoint profile có PII, yêu cầu không lưu HTTP response. Nên dùng `no-cache` hay `no-store`?

**Gợi ý:** `no-store` khi cần ngăn HTTP caches lưu. `no-cache` cho phép lưu nhưng yêu cầu revalidate trước khi reuse.

### Bài 5 — `private`

Response có `Cache-Control: private, max-age=60`. CDN shared cache có được lưu theo semantics thông thường không?

**Gợi ý:** Không; directive private hướng response tới private cache. Browser có thể lưu, nếu các điều kiện khác cho phép.

### Bài 6 — Ngôn ngữ

API trả tiếng Việt khi `Accept-Language: vi-VN` và tiếng Anh khi `en-US`, nhưng không có `Vary`. Điều gì có thể sai?

**Gợi ý:** Cache có thể dùng response của một ngôn ngữ cho request ngôn ngữ khác. Cần `Vary: Accept-Language` hoặc chuyển biến thể sang URI và cấu hình cache key phù hợp.

### Bài 7 — TTL hai tầng

Redis giữ catalog 5 phút, CDN giữ response mới phát 2 phút. Redis trả dữ liệu cũ ngay trước khi TTL hết. Có thể người dùng tiếp tục thấy dữ liệu cũ sau phút thứ 5 không?

**Gợi ý:** Có. CDN có thể vừa nhận response HTTP mới nhưng nội dung lấy từ object Redis đã gần 5 phút tuổi. Cần thiết kế độ mới toàn tuyến.

### Bài 8 — Cache purge

Vừa purge CDN, nhưng browser vẫn trả entry fresh trong 30 giây. Purge thất bại không?

**Gợi ý:** Không nhất thiết. Browser là cache độc lập, purge CDN không trực tiếp xóa browser entry.

### Bài 9 — ETag/304

Browser gửi `If-None-Match` và origin trả 304. Có phải origin đang trả JSON body mới không?

**Gợi ý:** Không. 304 không mang representation body; cache sử dụng body đã lưu và cập nhật metadata phù hợp.

### Bài 10 — Weak ETag

Một client dùng `If-Match: W/"v8"` để cập nhật tài nguyên. Có nên coi đây là một strong compare bảo vệ lost update không?

**Gợi ý:** Không. `If-Match` dùng strong comparison; weak validator không có cùng ngữ nghĩa.

### Bài 11 — Cache stampede

10.000 requests cùng miss một hot key và mỗi request tự gọi DB. Biện pháp đầu tiên nào hợp lý?

**Gợi ý:** Request coalescing/single-flight, bound concurrency và TTL/invalidation policy; stale-while-revalidate chỉ khi dữ liệu được phép stale.

### Bài 12 — Quyền bị thu hồi

Admin thu hồi quyền của USER-81 nhưng Redis cache decision `allow` thêm 10 phút. Có thể có lỗi gì?

**Gợi ý:** User tiếp tục truy cập trái policy trong cửa sổ đó. Cần revocation-aware cache hoặc TTL/consistency phù hợp với quyền.

### Bài 13 — Data cache và payment

Catalog cache nói còn 2 sản phẩm, nhưng khi checkout database đã hết. Nên ưu tiên nguồn nào?

**Gợi ý:** Checkout phải kiểm tra/giữ hàng ở nguồn có thẩm quyền theo business invariant, không dựa vào catalog cache.

### Bài 14 — Tăng hit ratio bằng cách bỏ currency

CDN được cấu hình bỏ `currency` query khỏi key để tăng hit rate. Tại sao nguy hiểm?

**Gợi ý:** Request VND và USD không có cùng representation; gộp entry gây trả sai giá. Correctness quan trọng hơn hit ratio.

### Bài 15 — Set-Cookie

Một response có `Set-Cookie` nhưng thiếu `Cache-Control`. Có thể khẳng định mọi shared cache sẽ tự tránh lưu không?

**Gợi ý:** Không. Cần policy explicit và xác minh behavior của shared cache đang triển khai.

### Bài 16 — Một API, hai cache hits

CDN báo MISS nhưng Redis báo HIT. Có mâu thuẫn không?

**Gợi ý:** Không. CDN vẫn phải gọi origin, còn Product Service lấy entity từ Redis thay vì DB. Mỗi tầng có cache key và hit/miss riêng.

## 29. Checklist thiết kế và vận hành cache cho API

- [ ] Đã vẽ **đường đi thực tế của request**, gồm client, proxy, CDN, gateway, service cache và data store.
- [ ] Phân biệt **forward proxy**, **reverse proxy** và **CDN**; không mặc định mọi proxy đều cache.
- [ ] Biết cache nào thuộc **private** và cache nào là **shared**, ai quản lý và ai được dùng entry.
- [ ] Mỗi endpoint có phân loại **public, personalized, sensitive và transactional**.
- [ ] Dữ liệu riêng tư/secret có `no-store` hoặc một policy phù hợp, không nhầm `private` với mã hóa.
- [ ] Không dùng `public` cho representation phụ thuộc user/tenant nếu không được phép chia sẻ.
- [ ] HTTP `Cache-Control`, `Vary`, `ETag`, `Age` và `Last-Modified` được phát/kiểm tra theo semantics.
- [ ] Hiểu `no-cache` có thể lưu nhưng phải revalidate, còn `no-store` cấm lưu trong phạm vi HTTP caches.
- [ ] Cache key giữ **scheme/host/path/query/header variants** có ý nghĩa nghiệp vụ.
- [ ] Không gộp tenant/user/scope/API version hoặc currency/locale khi representation khác nhau.
- [ ] Application cache tại client và service cache được quản lý **riêng** với HTTP cache.
- [ ] TTL tại browser, proxy, CDN và Redis được thiết kế **theo độ cũ dữ liệu tối đa chấp nhận được**.
- [ ] Không suy tuổi dữ liệu Redis chỉ từ HTTP `Age` của response mới phát.
- [ ] Có quy tắc **purge/invalidation** cho cả direct resource và dependent collection/search entries.
- [ ] Hiểu rằng purge CDN không trực tiếp xóa browser HTTP cache hoặc SPA state cache.
- [ ] Có **versioned asset URLs** cho static assets bất biến; không lạm dụng `immutable` với dữ liệu động.
- [ ] Service cache có key/TTL/serializer/version và policy tránh **stale fill race**.
- [ ] Cache stampede có cơ chế **single-flight/concurrency caps**, retry/fallback phù hợp.
- [ ] Negative caching và error caching có TTL/scope chặt, không làm lộ tài nguyên thuộc tenant khác.
- [ ] Quyền truy cập vẫn được kiểm tra đúng khi cache hit; cached authorization được quản lý theo revocation policy.
- [ ] Dữ liệu catalog cache **không được dùng thay** kiểm tra nghiệp vụ khi checkout/payment.
- [ ] API contract mô tả **freshness, variants, invalidation, consistency và cách revalidate**.
- [ ] Metrics/trace phân biệt hit/miss/bypass/revalidation/stale ở **từng tầng**, không chỉ một hit ratio tổng.
- [ ] Đã đo origin offload, backend QPS, end-to-end latency p95/p99, eviction, stampede và invalidation lag.
- [ ] Đã kiểm thử **multi-tenant leakage, query/Vary mismatch, logout, region POP, 304, purge, concurrent update và stale policy**.

---

**Ghi nhớ:** Cache **tại client** giúp giảm network và tăng tốc trải nghiệm riêng của người dùng; **proxy cache** giảm lời gọi tới upstream trong một mạng hoặc trước origin; **CDN** là lớp reverse proxy cache phân tán gần người dùng; còn **service cache** giảm truy vấn database và chi phí tính toán trong ứng dụng. Các tầng có **khóa, phạm vi chia sẻ, TTL, cơ chế invalidation và ranh giới bảo mật khác nhau**. `Cache-Control`, `ETag`, `Vary` và `Age` giúp điều khiển HTTP caching, nhưng **không tự điều khiển cache object trong Redis hay state cache của SPA**. Một thiết kế API đáng tin cậy phải bảo đảm **đúng dữ liệu cho đúng caller, đúng độ mới đã cam kết, không rò rỉ thông tin, và có cách xác minh trạng thái có thẩm quyền khi thực hiện nghiệp vụ** — rồi mới tối ưu hit ratio và latency.
