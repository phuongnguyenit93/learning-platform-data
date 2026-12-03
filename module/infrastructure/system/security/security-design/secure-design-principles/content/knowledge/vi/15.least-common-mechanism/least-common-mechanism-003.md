# Shared cache và rò rỉ dữ liệu theo nguyên tắc Least Common Mechanism

## 1. Từ Least Common Mechanism đến rủi ro cache dùng chung

**Least Common Mechanism** là nguyên tắc thiết kế bảo mật khuyến khích **giảm tối đa các cơ chế và tài nguyên dùng chung giữa những chủ thể cần được bảo vệ độc lập**, trong phạm vi hợp lý về chức năng và vận hành. Khi nhiều người dùng hoặc tenant dùng chung một cơ chế, lỗi trong cơ chế đó có thể làm lộ dữ liệu, truyền trạng thái hoặc tạo ảnh hưởng giữa những chủ thể vốn không được phép tác động lẫn nhau.

**Cache** giúp tăng tốc hệ thống bằng cách lưu lại dữ liệu hoặc kết quả tính toán để tái sử dụng. Nhưng chính mục đích tái sử dụng này tạo rủi ro: dữ liệu do request của người A sinh ra có thể bị trả cho người B nếu hệ thống xác định hai request là “giống nhau” trong khi **ngữ cảnh bảo mật của chúng khác nhau**.

Ví dụ một dịch vụ SaaS có endpoint:

~~~text
GET /api/reports/summary
Authorization: Bearer <token-cua-nguoi-dung-A>
X-Tenant: tenant-A
~~~

Server trả báo cáo doanh thu của tenant A. Nếu reverse proxy cache response chỉ theo đường dẫn `/api/reports/summary`, request tiếp theo của tenant B có thể nhận **bản báo cáo của A** trước khi ứng dụng kịp kiểm tra tenant hoặc quyền truy cập.

Điều đáng chú ý: **database có thể không bị truy vấn sai, API authorization có thể được viết đúng**, nhưng lớp cache nằm phía trước đã làm lộ kết quả. Đó là lý do giảm dùng chung cơ chế và xác định **ranh giới tin cậy** là một phần của secure design.

Trong module **Secure Design Principles**, bài học này kết nối với:

- **Least privilege:** chỉ những thành phần và danh tính cần thiết mới được đọc/ghi/xóa vùng cache chứa dữ liệu nhạy cảm.
- **Secure by default:** response chứa dữ liệu cá nhân hoặc theo tenant không được chia sẻ qua cache công khai nếu chưa có quyết định thiết kế rõ.
- **Defense in depth:** kết hợp phân vùng khóa, phân quyền cache, kiểm tra quyền tài nguyên, giới hạn mạng và bảo vệ dữ liệu đầu ra.
- **Fail securely:** khi thiếu ngữ cảnh tenant, policy hoặc thông tin xác thực, không trả bản cache nhạy cảm như một cách “duy trì tốc độ”.
- **Complete mediation và trust boundary:** đường cache hit cũng phải tuân thủ điều kiện truy cập tương ứng, thay vì chỉ kiểm tra trên cache miss.
- **Giảm attack surface:** tránh tạo endpoint debug, cổng quản trị cache hay đường tải kết quả không cần public.

**Mục tiêu:** người học có thể phân tích vì sao cache dùng chung gây rò rỉ, thiết kế cache key và phân vùng đúng phạm vi, kiểm soát dữ liệu được phép cache, lựa chọn cách xử lý quyền khi cache hit, và xây dựng test âm tính xuyên user/tenant trước triển khai.

## 2. “Shared cache” bao gồm những lớp nào?

Cache không chỉ là Redis hoặc Memcached. Một request có thể đi qua nhiều nơi ghi nhớ dữ liệu trước khi đến backend.

| Lớp cache | Nội dung hay lưu | Chủ thể có thể dùng chung | Nguy cơ đặc trưng |
|---|---|---|---|
| **Browser/private HTTP cache** | Response, tệp, metadata | Các phiên/hoạt động trong một trình duyệt hoặc profile | Dữ liệu nhạy cảm còn lại trên thiết bị dùng chung, cache sau logout |
| **CDN/edge cache** | HTML, JSON, ảnh, API response | Nhiều người dùng và vùng địa lý | Trả response cá nhân hóa cho người khác nếu cache key/policy sai |
| **Reverse proxy/API gateway** | Response HTTP, token introspection, route metadata | Nhiều tenant và endpoint | Cache hit bỏ qua auth, biến thể header bị lược bỏ |
| **Application cache** | Object, kết quả query, quyền, feature flag | Các request, service instance hoặc tenant | Khóa không đủ scope, dữ liệu stale, reuse nhầm user |
| **Distributed cache** | Object, session, access decision, rate-limit state | Nhiều service/tenant cùng cụm Redis | Quyền đọc/ghi rộng, namespace collision, xoá nhầm dữ liệu |
| **ORM/query cache** | Kết quả truy vấn và đối tượng dữ liệu | Nhiều call, connection hoặc request | Cache kết quả query trước khi áp tenant filter |
| **GraphQL/DataLoader cache** | Object tải theo ID | Nhiều resolver hoặc request | Loader toàn cục tái sử dụng dữ liệu giữa user/tenant |
| **Search/analytics cache** | Hits, aggregate, facet, `total_count` | Nhiều truy vấn hoặc tenant | Lộ bản ghi hoặc metadata từ scope khác |
| **Worker/export cache** | Báo cáo, kết quả xử lý, file tạm | Nhiều job và tenant | Trả file cũ cho user không có quyền; còn dữ liệu sau thu hồi |
| **Service-side static/SSR cache** | HTML render theo request | Nhiều lượt truy cập và tài khoản | Trang có tên, địa chỉ, quyền của user A xuất hiện với B |

**Kết luận kỹ thuật quan trọng:** dữ liệu chỉ an toàn khi **mọi lớp cache có thể phục vụ nó** đều hiểu đúng phân loại dữ liệu và ranh giới quyền. Một application cache đã sửa không bảo đảm CDN hoặc gateway phía trước không tiếp tục trả sai response.

### 2.1. Khác nhau giữa cache dữ liệu và cache quyết định quyền

- **Data cache:** lưu hóa đơn, báo cáo, hồ sơ hay kết quả tìm kiếm. Cần bảo đảm người nhận được phép xem **dữ liệu**.
- **Authorization decision cache:** lưu kết quả `ALLOW/DENY` từ bộ chính sách. Cần bảo đảm quyết định còn đúng cho **subject–action–resource–context** tại thời điểm dùng.
- **Public content cache:** chỉ lưu nội dung thật sự giống nhau và được phép công khai cho mọi người; không gắn session, tenant, credential hoặc biến thể cá nhân hóa.

Không thể dùng cùng một policy caching cho cả ba loại. Cache quyết định quyền có thể nguy hiểm ngay cả khi nó không chứa bản ghi khách hàng: một quyết định `ALLOW` sai scope có thể khiến backend trả dữ liệu nhạy cảm.

## 3. Threat model: cache làm ranh giới tin cậy biến mất ở đâu?

Giả sử một API đa tenant xử lý báo cáo:

~~~mermaid
flowchart LR
    A["Client tenant A"] --> E["CDN / reverse proxy"]
    B["Client tenant B"] --> E
    E --> G["API Gateway: authn"]
    G --> S["Report API: authz"]
    S --> C[("Shared application cache")]
    S --> D[("Tenant-scoped database")]
    C --> S
~~~

Ranh giới bảo mật cần xét:

1. **Client → CDN/edge:** CDN có thể trả cache hit **trước khi** API tự xác thực. Một response có dữ liệu riêng không được công khai chỉ vì cả A và B gọi cùng URL.
2. **Gateway → ứng dụng:** danh tính và tenant context phải được xác minh từ nguồn đáng tin, không lấy riêng `X-Tenant` do client tự khai làm quyền.
3. **Ứng dụng → shared cache:** key, value, TTL, quyền đọc/ghi và dữ liệu cache phải đúng scope; một cache hit không tự mang bằng chứng authorization.
4. **Ứng dụng → database:** nguồn ownership/tenant của resource và membership phải có thẩm quyền; cache không được hợp thức hóa dữ liệu vượt quyền.
5. **Service → service / worker:** một worker chạy dưới service account không được dùng cache chung để đọc kết quả của tenant khác chỉ vì có quyền kết nối Redis.

Những tài sản cần bảo vệ gồm dữ liệu khách hàng, token, session, thông tin cá nhân, báo cáo tài chính, metadata như số lượng giao dịch, kết quả phân quyền và sự sẵn sàng của dịch vụ.

### 3.1. Đối phương có thể kiểm soát gì?

Tác nhân bên ngoài có thể thay URL, query parameter, header, cookie, thứ tự request, tài khoản/tenant đang chọn và nhịp gửi request; họ không cần quyền quản trị cache để kích hoạt lỗi **cache key không bao quát ngữ cảnh**.

Nếu một thành phần bị chiếm, tác nhân có thể còn kiểm soát payload ghi cache, prefix hoặc hành vi invalidate. Threat model cần phân biệt **lỗi logic trong request bình thường** với **quyền ghi vào shared cache bị lạm dụng**.

### 3.2. Cache là kênh chia sẻ trạng thái

Ngoài rò rỉ nội dung trực tiếp, cơ chế dùng chung có thể tạo:

- **Existence leakage:** trạng thái cache, phản hồi khác nhau hoặc metadata cho biết một object của tenant khác tồn tại.
- **Cross-tenant interference:** tenant A làm đầy cache, evict dữ liệu tenant B hoặc tăng latency cho B.
- **Cache poisoning:** một bản ghi không đáng tin bị đưa vào key mà người dùng khác sau đó sử dụng.
- **Authorization staleness:** quyết định quyền cũ tiếp tục được dùng sau khi membership hoặc grant đã bị thu hồi.

Không phải mọi khác biệt về thời gian đều chứng minh có lỗ hổng, nhưng các side channel và tác động lẫn nhau phải được đánh giá theo threat model và mức nhạy cảm.

## 4. Những bất biến bảo mật cho shared cache

Một **security invariant** là điều phải đúng với cache miss, cache hit, revalidation, refresh, restart và sau deploy.

| ID | Bất biến | Bằng chứng chấp nhận |
|---|---|---|
| LCM-01 | Dữ liệu cá nhân/tenant không được trả cho người không có quyền, kể cả khi cache hit | Test A ghi cache, B đọc cùng URL/key |
| LCM-02 | Cache key và vùng lưu phân biệt mọi chiều ngữ cảnh có thể làm nội dung khác đi | Review key schema và test biến thể tenant/principal/action |
| LCM-03 | Cache hit không được tự bỏ qua authorization bắt buộc | Test token hết hạn, grant bị thu hồi, object đổi tenant |
| LCM-04 | Một caller không thể tự khai tenant hoặc role để đọc cache của người khác | Test sửa path/query/header/body và kiểm tra principal từ server |
| LCM-05 | Shared HTTP cache không lưu/trả personalized response trái chính sách | Test CDN, proxy với request nhiều danh tính |
| LCM-06 | Danh tính service chỉ có quyền đọc/ghi/xóa prefix hoặc instance cần thiết | Kiểm tra ACL/IAM, thử cross-service và cross-tenant |
| LCM-07 | Cache key collision/normalization và cơ chế invalidate không làm lẫn dữ liệu | Test giá trị lạ, delimiter, unicode, clear prefix |
| LCM-08 | Thiếu policy/tenant context dẫn đến từ chối hoặc không cache nội dung nhạy cảm | Fault injection auth/policy và quan sát side effect |
| LCM-09 | Thời hạn cache và thu hồi quyền đáp ứng cam kết nghiệp vụ | Test TTL/invalidation, nhiều replica, quyền đổi giữa request |
| LCM-10 | Search/count/aggregate và export cache không chứa tài nguyên ngoài phạm vi được phép | Test list, facet, `total_count`, file export |
| LCM-11 | Không có secret/session/token nhạy cảm bị lưu hoặc lộ qua cache không được phép | Rà soát headers, value và quyền truy cập/log |
| LCM-12 | Drift, rollback và cấu hình cache mới không mở lại đường lộ | Test sau deploy, CDN rules và runtime config |

Một response `200 OK` có thể chính xác về dữ liệu **nhưng sai về người nhận**. Vì thế cần đánh giá cả nội dung, principal, tenant, tài nguyên, quyền và trạng thái thực tế — không chỉ kiểm tra code chạy nhanh hay cache hit rate.

## 5. Anti-pattern: cache key chỉ theo resource ID hoặc URL

### 5.1. Cùng key, hai tenant, một response

Xem đoạn mã giả:

~~~python
# KHÔNG AN TOÀN: thiếu tenant và authorization.
def get_invoice_bad(request, invoice_id):
    cached = cache.get(f"invoice:{invoice_id}")
    if cached is not None:
        return response(200, cached)

    principal = authenticate(request)
    if principal is None:
        return response(401)
    invoice = db.find_by_id(invoice_id)
    cache.set(f"invoice:{invoice_id}", invoice, ttl=3600)
    return response(200, invoice)
~~~

Có ít nhất ba lỗi:

1. **Cache hit trước authentication/authorization:** request chưa đăng nhập có thể nhận dữ liệu từ cache.
2. **Key không chứa tenant hoặc phạm vi quyền:** `invoice_id` có thể trùng giữa tenant hoặc cùng ID dùng để truy xuất trong các ngữ cảnh khác.
3. **Cache miss không kiểm tra object-level authorization:** việc xác thực người dùng không tự cho quyền đọc hóa đơn.

Thêm `tenant_id` vào key mới chỉ xử lý **một phần** vấn đề. Alice và Bob cùng tenant có thể có quyền trên **các hóa đơn khác nhau**; quyền có thể thay đổi sau khi cache được tạo. Thiết kế phải xác định **điểm thực thi quyền** và **ngữ cảnh cache** phù hợp.

### 5.2. Ngay cả URL đầy đủ cũng có thể chưa đủ

Hai request đến cùng URL nhưng khác:

- Người dùng đã xác thực hoặc vai trò/permission.
- Tenant active, organization membership, policy version.
- Ngôn ngữ, region, định dạng tiền, feature flag có ảnh hưởng nội dung.
- Mức phân loại dữ liệu, tập trường mà principal được phép nhìn.
- Trạng thái của tài nguyên và quyền chia sẻ.

Nếu bất kỳ yếu tố nào làm **nội dung được phép trả về** khác nhau, cache phải phân biệt nó hoặc **không cache response đó để dùng chung**.

### 5.3. Không lấy dữ liệu client làm thẩm quyền khi dựng key

Anti-pattern:

~~~text
cache_key = "tenant:" + request.headers["X-Tenant"] + ":summary"
~~~

Nếu header do client tự khai mà không đối chiếu membership, kẻ tấn công có thể yêu cầu cache của tenant khác. Cần lấy **tenant scope đã xác minh** từ danh tính và policy, và đối chiếu resource ownership bằng nguồn có thẩm quyền.

## 6. Thiết kế cache key có cấu trúc và scope rõ ràng

Một schema key có thể được mô tả theo dữ liệu:

~~~text
cache_key = encode([
  environment,          # production / staging, nếu dùng chung hạ tầng
  application_or_service,
  data_class,           # invoice-detail / report-summary ...
  authorized_tenant_id,
  resource_id,
  resource_version,
  representation_version,
  projection_or_policy_scope
])
~~~

Đây là **mẫu thiết kế**, không phải danh sách bất biến cho mọi trường hợp. Một response đã được cá nhân hóa có thể còn cần `principal_id`, grant ID hoặc policy epoch; lựa chọn khác là **không lưu response đã lọc theo quyền vào shared cache**.

### 6.1. Những đặc điểm của key an toàn hơn

- **Cấu trúc không mơ hồ:** các phần phải được mã hóa với độ dài/encoding rõ; tránh ghép bằng dấu `:` nếu trường có thể chứa chính ký tự đó dẫn tới collision.
- **Nguồn đáng tin:** tenant và quyền dùng làm key phải xuất phát từ auth context đã xác minh, không tin input client.
- **Đúng chiều biến thể:** nếu locale, currency, role, field projection, policy hoặc representation làm thay kết quả, hãy xét chúng trong cơ chế cache.
- **Không chứa secret:** không đặt raw access token, session cookie, API key vào key hoặc log. Nếu cần phân vùng theo danh tính, dùng ID/giá trị nội bộ được kiểm soát hoặc giải pháp thích hợp khác.
- **Version hóa có mục đích:** resource revision giúp tránh dùng snapshot cũ; policy epoch/invalidation xử lý quyết định quyền thay đổi nếu mô hình cần.
- **Thời hạn và vòng đời:** TTL, xóa cache khi resource đổi, khi membership đổi và khi tenant được đóng phải có contract.

**Tránh đặt mọi trường có thể nghĩ ra vào key** nếu điều đó khiến hệ thống không thể vận hành. Hãy bắt đầu từ các thuộc tính thực sự quyết định **dữ liệu và quyền xem**. Dữ liệu đặc biệt nhạy cảm có thể nên không cache tại một lớp dùng chung nào đó.

### 6.2. Phân vùng vật lý và phân vùng logic

| Phương án | Lợi ích | Giới hạn / đánh đổi |
|---|---|---|
| Prefix key theo tenant | Đơn giản; giảm nhầm lẫn key khi sử dụng đúng | Không ngăn service có quyền rộng đọc prefix khác |
| Namespace, database logic hoặc cache cluster riêng | Giảm va chạm và đơn giản hóa quản trị vùng dữ liệu | Mức cô lập phụ thuộc sản phẩm, ACL và topology |
| Cache instance/credential riêng theo tenant | Tách quyền, quota và blast radius tốt hơn | Chi phí, số lượng connection và vận hành tăng |
| Cache kết quả dùng chung chỉ cho dữ liệu public | Tối đa lợi ích hiệu năng mà ít phụ thuộc danh tính | Phải chứng minh nội dung thực sự public và giống nhau |
| Cache nội bộ dữ liệu chưa cá nhân hóa, authorize khi trả | Tách reuse dữ liệu khỏi quyền hiển thị | Backend vẫn cần bảo vệ vùng cache và kiểm tra quyền tại mỗi request |

**Prefix không phải security boundary đủ mạnh** nếu toàn bộ service dùng một credential `GET/SET/DEL` trên mọi key. Phải đánh giá quyền thực tế của client, quyền quản trị cache và khả năng đọc trộm dữ liệu trong cùng cluster.

## 7. HTTP caching: đừng để CDN phục vụ dữ liệu riêng

CDN và reverse proxy thường nằm **trước** phần mã kiểm tra quyền của ứng dụng. Một rule “cache tất cả `GET /api/*` trong 10 phút” có thể làm vô hiệu hóa phân quyền nếu API trả nội dung theo session.

### 7.1. Phân loại response theo khả năng chia sẻ

| Loại response | Ví dụ | Nguyên tắc cache |
|---|---|---|
| Public giống nhau với mọi người | Danh sách quốc gia, tài liệu công khai | Có thể dùng shared cache với TTL/version đúng |
| Riêng cho một người dùng | `/me`, profile, thông báo | Không lưu qua shared cache trừ khi có cơ chế cô lập/xác thực được thiết kế rõ |
| Riêng cho tenant | Báo cáo doanh thu, hóa đơn | Không dùng shared HTTP cache theo URL nếu khác tenant và quyền |
| Dữ liệu có secret/token | Reset token, session, thông tin credential | Thường yêu cầu không lưu; giảm khả năng ghi tại mọi lớp |
| Kết quả lỗi chứa metadata nhạy cảm | `404` có thông tin tồn tại object; `403` có tên tenant | Không chia sẻ phản hồi qua scope khác |
| Tệp export cá nhân hóa | CSV chứa dữ liệu tài chính | Kiểm soát download và cache policy theo mức nhạy cảm |

Ví dụ header cho dữ liệu nhạy cảm không cần lưu trong HTTP cache:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{"invoice_id":"inv-204","amount_minor":125000}
~~~

`Cache-Control: no-store` yêu cầu các cache tuân thủ chuẩn **không lưu** response; nó không phải cơ chế authorization và không thể bảo đảm một client, proxy hoặc thành phần cấu hình sai sẽ hành xử đúng. Cần kiểm tra **quy tắc của CDN/reverse proxy thực tế**, bao gồm các override được cấu hình riêng.

### 7.2. Hiểu đúng `public`, `private`, `no-store` và `Vary`

- `Cache-Control: public` thể hiện response có thể được shared cache lưu theo quy tắc HTTP; **không dùng tùy tiện cho dữ liệu riêng**.
- `Cache-Control: private` hướng cache tuân thủ chuẩn không lưu response ở **shared cache**, nhưng không ngăn private cache của client lưu nó.
- `Cache-Control: no-store` yêu cầu không lưu nội dung; thường phù hợp hơn với dữ liệu rất nhạy cảm hoặc cần không lưu qua HTTP caching.
- `Vary` mô tả header nào ảnh hưởng representation và tham gia lựa chọn bản cache trong HTTP cache phù hợp. Nó **không tạo quyền truy cập** và không cứu được hệ thống khi CDN cố tình bỏ qua header hoặc ứng dụng dùng header giả mạo làm quyền.

Không dùng `Vary: Authorization` như một **chứng minh cô lập** duy nhất. Header có thể bị proxy thay đổi, rule cache có thể bỏ qua, token có thể hết quyền, và các lớp cache ứng dụng phía sau vẫn có lỗi riêng.

### 7.3. Những điểm dễ bị bỏ quên ở CDN

- Rule cache override bất chấp response header hoặc nhận diện sai request có Authorization/Cookie.
- Cache key bỏ query parameter mang nội dung hoặc ngữ cảnh; hoặc ngược lại, lấy query tự khai làm quyền.
- Path normalization, rewrite, trailing slash, host alias và locale có cách tính key khác nhau giữa CDN và origin.
- Cache response từ domain/host mặc định khi nhiều tenant dùng host riêng.
- Bỏ cache GET nhưng vẫn cache HTML được tạo bằng server-side rendering với cookie/session.
- Cấu hình stale response sau lỗi origin có thể trả dữ liệu **không còn đúng scope** nếu cache policy sai.
- Header `Set-Cookie` hoặc dữ liệu session xuất hiện trong response dự định public; không được tin rằng mọi cache đều tự xử lý an toàn trong mọi cấu hình.

**Bằng chứng cần có:** cùng một URL được gọi tuần tự bằng hai tài khoản/tenant khác nhau từ **điểm truy cập qua CDN thực**, quan sát nội dung, cache behavior và log; không chỉ test khi gọi trực tiếp origin.

## 8. Cache hit phải đi qua mediation phù hợp

**Complete mediation** trong bối cảnh cache có nghĩa là không có đường trả dữ liệu bảo vệ mà bỏ qua những điều kiện quyền cần thiết. Không nhất thiết phải gọi một policy service từ xa trên từng read, nhưng cần **một cơ chế đã được chứng minh là còn đúng cho đúng principal, action, resource và thời điểm**.

### 8.1. Mô hình A: cache dữ liệu nội bộ, kiểm tra quyền mỗi lần trả

~~~mermaid
flowchart TD
    R["Request"] --> A["Xác thực principal"]
    A --> T["Xác minh tenant context + metadata resource"]
    T --> P{"Có quyền action/resource hiện hành?"}
    P -- "Không hoặc không xác minh được" --> X["DENY, không trả dữ liệu"]
    P -- "Có" --> K["Tạo key từ scope đã xác minh"]
    K --> C{"Cache hit?"}
    C -- "Có" --> V["Kiểm tra phiên bản và representation"]
    C -- "Không" --> D["Đọc data đúng scope từ kho tin cậy"]
    D --> W["Ghi private cache có TTL và schema"]
    W --> V
    V --> O["Lọc trường theo quyền và trả response"]
~~~

**Lưu ý:** một cache lưu dữ liệu thô phải là **cache nội bộ được bảo vệ**, không cho client hay dịch vụ không có quyền đọc trực tiếp. Dữ liệu được lấy từ cache vẫn phải đi qua filter trường nếu người xem có quyền xem một phần.

### 8.2. Ví dụ mã giả cho API hóa đơn

~~~python
def get_invoice(request, invoice_id):
    principal = authenticate(request)
    if principal is None:
        return response(401)

    try:
        requested_tenant = parse_tenant_selection(request)
        if not policy.has_membership(principal, requested_tenant):
            return response(404)

        # Metadata lấy từ nguồn có thẩm quyền, không lấy tenant từ client.
        metadata = repository.get_authoritative_metadata(invoice_id)
        if metadata is None or metadata.tenant_id != requested_tenant:
            return response(404)

        # Phải thực hiện cả trên cache hit và miss.
        if not policy.can(principal, "invoice:read", metadata):
            return response(404)

    except PolicyUnavailable:
        audit.policy_unavailable(principal.id, "invoice:read")
        return response(503)  # Không dùng cache làm fallback cho quyền.

    key = cache_key(
        environment="production",
        collection="invoice-raw",
        tenant_id=metadata.tenant_id,
        resource_id=metadata.invoice_id,
        version=metadata.version,
    )
    raw_invoice = private_cache.get(key)
    if raw_invoice is None:
        raw_invoice = repository.get_scoped_invoice(
            tenant_id=metadata.tenant_id,
            invoice_id=metadata.invoice_id,
            expected_version=metadata.version,
        )
        if raw_invoice is None:
            return response(409)  # Revision đã thay đổi; xử lý lại an toàn.
        private_cache.set(key, raw_invoice, ttl_seconds=120)

    # Không cache response cá nhân hóa chung; chỉ xuất trường được phép.
    visible = serialize_authorized_fields(principal, raw_invoice)
    audit.read(principal.id, metadata.tenant_id, invoice_id)
    return response(200, visible, headers={"Cache-Control": "no-store"})
~~~

**Giới hạn của mã giả:** Ví dụ mô tả thứ tự logic, không phải mã production hoàn chỉnh. Phải xử lý race giữa đọc metadata, cập nhật quyền và đọc dữ liệu. `metadata.version` cần tương ứng với phiên bản dữ liệu thực; cache value phải được bảo vệ khỏi sửa ngoài ý muốn; `serialize_authorized_fields` phải dựa trên policy còn hiệu lực. Nếu yêu cầu thu hồi tức thời, thiết kế phải bảo đảm đường authorization không dùng cache quyền cũ vượt giới hạn đã cam kết.

### 8.3. Mô hình B: cache response đã authorize

Một số hệ thống muốn cache luôn JSON đã lọc cho user để giảm chi phí render. Khi đó:

- Không chia sẻ response giữa principal/scope khác nhau nếu không chứng minh nội dung giống nhau.
- Scope phải bao gồm mọi yếu tố quyền và biến thể representation ảnh hưởng dữ liệu.
- Quyền thay đổi cần invalidation, policy version/epoch hoặc TTL tương xứng.
- Không cho cache layer đứng trước bước xác thực bắt buộc mà phục vụ response cá nhân hóa.
- Đường HTTP/CDN phải được cấu hình tương thích, tránh lưu response ở lớp dùng chung ngoài ý muốn.

Với dữ liệu có quyền phức tạp hoặc yêu cầu thu hồi nhanh, phương án đơn giản hơn có thể là **không cache response cá nhân hóa**, chỉ cache phép tính hoặc dữ liệu nội bộ trong một phạm vi được bảo vệ.

## 9. Cache quyết định quyền và vấn đề thu hồi

Kết quả `ALLOW` cũng là dữ liệu có thời hạn hiệu lực. Ví dụ Alice có quyền tải báo cáo tenant A tại 10:00 nhưng bị thu hồi membership lúc 10:05. Nếu permission cache giữ `ALLOW` tới 11:00, hệ thống có thể tiếp tục trả dữ liệu sau khi quyền đã bị thu hồi.

### 9.1. Định nghĩa contract về tính mới của quyền

Trước khi cache quyền, phải chọn:

1. Quyền nào phải **cập nhật gần như tức thời**? Ví dụ thu hồi role quản trị hoặc đóng tài khoản có mức rủi ro cao.
2. Quyền nào có thể chấp nhận **độ trễ tối đa đã công bố**? Ví dụ quyền đọc một loại nội dung có rủi ro thấp với TTL ngắn.
3. Điều kiện nào làm mất hiệu lực decision: membership, object owner, resource classification, grant, MFA/session state, policy revision?
4. Điều gì xảy ra khi **hệ thống phân quyền không sẵn sàng**? Có dùng quyết định cache cũ không? Nếu có, điều kiện và rủi ro phải được quy định cụ thể.
5. Những replica/region có cần đồng bộ revocation hay chỉ đạt eventual consistency trong thời gian xác định?

**Fail securely** không đòi mọi hệ thống ngừng hoạt động khi một dependency lỗi; nhưng **không thể âm thầm biến cache ALLOW quá hạn thành quyền vĩnh viễn** để ưu tiên uptime.

### 9.2. Mẫu decision key và invalidation

~~~text
decision_key = encode([
  principal_id,
  action,
  resource_id,
  resource_tenant_id,
  membership_revision,
  resource_security_revision,
  policy_revision,
  relevant_context
])

ALLOW chỉ có hiệu lực trong TTL và version được thiết kế.
DENY cũng có chính sách TTL/invalidation rõ ràng.
~~~

Không phải lúc nào cũng khả thi hoặc cần lưu toàn bộ revision trong key. Có thể dùng **event invalidation**, lease ngắn, policy epoch hoặc tra cứu tại điểm thực thi. Điều cốt lõi là tính mới của quyền phải **được định nghĩa và kiểm thử**.

### 9.3. Khi stale `DENY` cũng gây vấn đề

Cache `DENY` cũ sau khi một grant hợp lệ được cấp có thể khiến user không làm được việc, dù không trực tiếp rò dữ liệu. Đó là vấn đề tính đúng và khả dụng. Cần phân biệt severity nhưng vẫn kiểm thử **cả ALLOW → DENY và DENY → ALLOW**, không chỉ một chiều.

### 9.4. Thu hồi quyền và presigned URL

Nếu file từ object storage được phát bằng URL ký sẵn, URL đó thường là **bearer capability** có thời hạn: cache/URL vẫn có thể dùng độc lập với phiên đăng nhập tại ứng dụng. Phải xem đây là một **cơ chế chia sẻ quyền riêng**, không mặc định URL hết hiệu lực ngay khi role bị thu hồi. Nếu sản phẩm cần thu hồi tức thời, cần kiến trúc tải qua thành phần có kiểm tra quyền hoặc cơ chế thu hồi tương đương được chứng minh.

## 10. Redis/Memcached và quyền truy cập tới kho dùng chung

Giả sử API, billing worker và search worker cùng kết nối Redis với một credential có quyền trên toàn namespace. Khi search worker bị chiếm, đối phương có thể cố đọc cache hóa đơn hoặc xóa decision cache.

**Least Common Mechanism** khuyến khích giảm việc nhiều vùng tin cậy cùng chia sẻ **quyền và trạng thái** không cần thiết:

- Phân loại keyspace theo dịch vụ, mục đích, tenant hoặc mức nhạy cảm; không dùng prefix tự do như `data:*` cho mọi chức năng.
- Phân quyền client ở mức tính năng được hỗ trợ: lệnh, key pattern, database/namespace hoặc instance; test quyền **hiệu lực**.
- Không dùng một credential admin cho mọi microservice.
- Giới hạn network tới cache, TLS và secret lifecycle theo nền tảng; không mở cổng quản trị cache ra Internet.
- Định nghĩa ai được xóa/invalidate, tránh `FLUSHALL` hoặc xóa prefix không được phép từ một tiến trình ít tin cậy.
- Có quota/cơ chế cô lập tài nguyên và giám sát nếu tenant A có thể làm đầy cache, ảnh hưởng tenant B.
- Quản lý backup, snapshot, log và failover: dữ liệu nhạy cảm có thể tồn tại ngoài RAM của node chính.

**Mức cô lập logic phụ thuộc sản phẩm và cấu hình.** Redis database number hoặc prefix không luôn tạo một ranh giới quyền đủ mạnh; nếu credential đọc được tất cả, rủi ro vượt scope vẫn còn. Cân nhắc instance/credential riêng khi tài sản hoặc trust level khác biệt đáng kể.

### 10.1. Không đặt token hoặc secret vào cache một cách tùy tiện

Session, refresh token, signing key hoặc dữ liệu PII được cache có thể bị lộ nếu nhiều service có quyền đọc, nếu snapshot được lưu rộng, hoặc nếu metrics/log ghi nguyên value. Cần xác định **có thật sự phải cache chúng không**, mã hóa/quản lý bí mật thích hợp, TTL, phạm vi truy cập và quy tắc rotate/revoke.

**Mã hóa dữ liệu trong cache không thay cho authorization**: service có khóa giải mã chung và quyền đọc toàn cache vẫn có thể rò dữ liệu. Đồng thời tránh log toàn bộ cache key nếu key chứa dữ liệu định danh nhạy cảm.

### 10.2. Cache poisoning và tính toàn vẹn giá trị

Nếu service ít tin cậy có thể ghi vào key mà service đặc quyền sử dụng, dữ liệu cache có thể biến thành đầu vào điều khiển nghiệp vụ. Ví dụ một worker ghi `user:123:role=admin` vào shared cache mà API xem đó là quyết định quyền từ nguồn có thẩm quyền.

Cách xử lý:

1. Phân tách **nguồn ghi** và **nguồn đọc** theo quyền thật.
2. Không lấy cached input chưa xác minh làm bằng chứng quyền; bảo vệ đường tạo quyết định policy.
3. Có schema và version cho value; từ chối giá trị sai loại, sai tenant hoặc phiên bản.
4. Gắn cache entry với nguồn/định danh đáng tin khi cần, không coi “đã nằm trong Redis” là đã được chấp thuận.
5. Tạo test trong đó producer ít quyền cố ghi key của thành phần quan trọng; xác minh không thể tác động ra ngoài scope.

## 11. Cache ở GraphQL, search, analytics và background job

### 11.1. GraphQL DataLoader không được dùng chung sai phạm vi

DataLoader có thể gom nhiều request truy xuất theo ID và cache trong vòng đời request. Nếu một **loader toàn cục** được tái sử dụng giữa những request hoặc user, object đã tải theo quyền của A có thể được trả qua resolver của B.

Giải pháp kiến trúc:

- Gắn loader vào **một request/authorization context** nếu thiết kế phù hợp.
- Trong mọi resolver nhạy cảm, kiểm tra quyền object/field, không chỉ root query.
- Nếu cache xuyên request, phải có scope/invalidation rõ như các loại cache khác.
- Test GraphQL alias, nested resolver, batching và ID trùng giữa tenant.

### 11.2. Search và aggregate cache

Một truy vấn tìm kiếm có cùng từ khóa `"quarterly"` ở hai tenant nhưng **tập dữ liệu khác nhau**. Nếu cache key chỉ gồm query text, kết quả hoặc `total_hits` có thể lộ báo cáo của tenant khác.

Cache key phải phản ánh **scope dữ liệu được phép truy vấn** hoặc chỉ cache kết quả trung gian nội bộ rồi áp dụng policy trước khi trả. Điều kiện lọc quyền phải được áp dụng **trước khi count, facet, aggregate và pagination** khi các metadata đó có ý nghĩa bảo mật.

### 11.3. Export/report cache

Một hệ thống có thể lưu file báo cáo đã xuất để người dùng tải lại mà không cần chạy query. Cần phân biệt:

- **Nguồn dữ liệu gốc** thuộc tenant và classification nào?
- **Report artifact** thuộc job và người nhận được phép nào?
- Dữ liệu có thể thay đổi sau export; version/snapshot nào đã được dùng?
- Người nhận có còn quyền **tải** tại thời điểm download không, hay được cấp capability có TTL rõ?
- File có nằm trong bucket/prefix chung; đường tải hoặc CDN có cache public không?

File kết quả không được coi “public” vì nó đã được tính xong. Với báo cáo nhạy cảm, có thể cần kết quả riêng theo job/tenant, thời hạn xóa, quyền tải hiện hành và không cache HTTP dùng chung.

### 11.4. Shared in-memory state ở worker

Một worker pool phục vụ tenant A rồi B có thể giữ kết quả trong biến global, singleton, connection/session hoặc bộ nhớ cache của thư viện. Kể cả khi không có Redis, đây vẫn là **common mechanism**.

Hãy xác định request/job lifetime, reset ngữ cảnh và quyền; không dùng `currentTenant` toàn cục dễ bị ghi đè. Với dữ liệu rất nhạy cảm, cân nhắc tách worker pool, sandbox hoặc process theo trust boundary thay vì cố kiểm soát toàn bộ shared state trong một tiến trình.

## 12. Case study: báo cáo doanh thu bị lộ qua cache dùng chung

### 12.1. Bối cảnh

Một SaaS quản lý doanh thu có ba tenant: **Aster**, **Boreal** và **Cedar**. Mỗi tenant có người dùng và quyền đọc báo cáo khác nhau. API cung cấp:

~~~text
GET /v1/revenue/summary?period=2026-Q4
~~~

Gateway xác thực, API xác định tenant active và truy vấn bảng giao dịch. Để tăng tốc, nhóm bật cache ở CDN và thêm Redis cache ở ứng dụng.

### 12.2. Thiết kế ban đầu

~~~text
CDN key    = host + path + query
Redis key  = "revenue:" + period
Redis TTL  = 60 minutes
HTTP cache = cache all GET /v1/revenue/*
~~~

Ở đây:

- Cả tenant A và B gọi cùng URL, nên CDN có thể trả response của A cho B mà không cần gọi backend.
- Nếu CDN không cache nhưng Redis cache hit, API vẫn có thể trả report của A cho B nếu dùng cùng `revenue:2026-Q4`.
- Quyền người dùng bị thu hồi nhưng response đã cache có thể tiếp tục được phục vụ, tùy lớp cache và policy.
- Một script quản trị chạy `DEL revenue:*` có thể xóa cache của mọi tenant, gây nhiễu hoặc làm tăng tải database.

### 12.3. Thiết kế mục tiêu

| Lớp | Thay đổi | Điều cần chứng minh |
|---|---|---|
| CDN | Không shared-cache response báo cáo riêng tenant; giữ cache cho tài nguyên thật sự public | Request qua CDN từ tenant B không nhận dữ liệu A |
| API | Xác minh principal, membership và quyền `revenue:read` trên tenant được chọn | Cả hit và miss đều có enforcement |
| Redis | Chỉ giữ dữ liệu trung gian/report nội bộ được phân vùng theo tenant, kỳ và revision | Key không trộn tenant, chỉ service được phép đọc |
| Data layer | Query với tenant scope có thẩm quyền và quyền tài nguyên | BOLA và dữ liệu chéo tenant bị từ chối |
| Revocation | TTL/invalidation phù hợp mức độ nhạy cảm | User hết quyền không đọc được từ cache |
| Operator | Credential cache hạn chế, audit thay đổi policy và xóa cache | Một service ít quyền không đọc/xóa key ngoài scope |
| Export | File kết quả riêng job, download có quyền và thời hạn | Không truy cập artifact của tenant khác |

Ví dụ mô hình key cho **dữ liệu báo cáo chưa cá nhân hóa**:

~~~text
revenue:v3:{env}:{authorized_tenant}:{period}:{data_revision}
~~~

Nếu policy cho phép hai nhân viên trong tenant nhìn **các tập giao dịch khác nhau**, cache theo tenant trên đây chỉ nên chứa **dữ liệu trung gian được bảo vệ bên trong**, không phải response đã lọc dùng chung. Trước khi trả phải kiểm tra quyền và lọc dữ liệu cho principal; hoặc không cache loại báo cáo đó qua shared cache.

### 12.4. Luồng truy cập sau cải tiến

~~~mermaid
sequenceDiagram
    participant U as Client
    participant E as CDN/Edge
    participant A as Report API
    participant P as Policy & Tenant Data
    participant C as Private Redis
    participant D as Database
    U->>E: GET report + token
    E->>A: Forward vì response riêng không shared-cache
    A->>P: Xác thực tenant, scope và quyền report:read
    P-->>A: Quyền, metadata/version hợp lệ
    A->>C: GET key có tenant và revision đáng tin
    alt Cache hit
        C-->>A: Dữ liệu nội bộ đúng scope
    else Cache miss
        A->>D: Query dữ liệu đúng tenant và policy
        D-->>A: Dữ liệu có scope
        A->>C: SET với TTL/namespace và quyền phù hợp
    end
    A->>A: Lọc trường, audit và kiểm tra điều kiện response
    A-->>E: 200 + Cache-Control: no-store
    E-->>U: Nội dung chỉ cho principal được phép
~~~

Sơ đồ là **thiết kế mong muốn**, chưa chứng minh CDN, API và Redis đã thực thi đúng. Cần kiểm thử trên cấu hình hiệu lực, đặc biệt khi có route rewrite, edge function, fallback và worker/replica khác.

## 13. Lựa chọn giữa hiệu năng, mức dùng chung và cô lập

Least Common Mechanism không bắt buộc **mỗi tenant phải có một server/cache cluster riêng**. Nguyên tắc yêu cầu giảm cơ chế chia sẻ **không cần thiết hoặc khó kiểm soát**, đánh đổi dựa trên rủi ro và bằng chứng.

| Phương án | Hiệu năng/chi phí | Bảo vệ tương đối | Khi cân nhắc |
|---|---|---|---|
| CDN cache public static assets | Hiệu quả cao, dùng chung rộng | Ít rủi ro nếu nội dung thực sự public | CSS/JS/ảnh công khai đã được phân loại |
| Tắt shared HTTP cache cho dữ liệu tenant | Tăng request tới backend | Giảm nguy cơ trả response sai người từ edge | API cá nhân hóa hoặc báo cáo nhạy cảm |
| Shared Redis, key có tenant + quyền client rõ | Tái sử dụng hạ tầng, chi phí thấp hơn | Có thể đạt mục tiêu nếu cách ly logic và IAM đúng | Multi-tenant thông thường, rủi ro được quản lý |
| Instance/cluster riêng cho nhóm nhạy cảm | Chi phí vận hành tăng | Giảm rủi ro quyền/namespace dùng chung | Tenant đặc biệt, compliance, blast radius cao |
| Không cache quyết định quyền nhạy cảm | Tăng tải PDP/data source | Giảm nguy cơ dùng ALLOW đã lỗi thời | Hành động admin, thu hồi khẩn cấp |
| Cache quyền với TTL/invalidation đã kiểm chứng | Giảm độ trễ | Phụ thuộc mô hình tính mới và failure mode | Quyền ít biến động, yêu cầu có độ trễ cho phép |

**Câu hỏi quyết định kiến trúc:** lợi ích cache là gì, có thể giữ được bằng cách cache dữ liệu công khai hoặc trung gian không; nếu cần dùng chung dữ liệu nhạy cảm, ai có thể đọc/ghi/xóa và làm sao chứng minh không có đường vượt scope?

## 14. Fail securely khi cache hoặc policy gặp lỗi

### 14.1. Những lỗi thường xảy ra

| Tình huống | Anti-pattern | Hành vi nên thiết kế |
|---|---|---|
| Không lấy được tenant context | Dùng tenant mặc định hoặc key `global` | Không trả dữ liệu riêng, từ chối hoặc yêu cầu chọn/xác minh tenant |
| Policy service timeout | Trả bản cache cuối dù không biết còn quyền | Tuân thủ contract lỗi và tính mới; không tự mở quyền nhạy cảm |
| Cache miss | Bỏ kiểm tra quyền để tăng tốc đọc DB | Cả hit và miss có mediation đúng |
| Redis unavailable | Dùng fallback global in-memory cache chung mọi tenant | Bypass cache nếu có thể an toàn hoặc degrade; không dùng cache sai scope |
| Không xóa được cache sau thu hồi | Tiếp tục ALLOW vô thời hạn | Có giới hạn/biện pháp thu hồi hoặc từ chối đường nhạy cảm |
| CDN origin lỗi | Phục vụ stale response riêng user từ shared cache | Không tạo stale shared response không có authorization |
| Key serialization lỗi | Bỏ qua tenant trong key “để không lỗi” | Từ chối cache operation hoặc fallback không cache an toàn |
| Cache value sai schema/version | Deserialize hoặc tin giá trị lạ | Không dùng value; xử lý như miss/incident theo risk |
| Token trong request hết hạn | Trả cache hit trước auth | Xác thực và quyền ở đường dữ liệu nhạy cảm |
| Rollback release | Dùng lại các entry từ schema key cũ thiếu tenant | Tách version/keyspace, xóa/khóa dữ liệu cũ theo kế hoạch |

**Fail securely không nhất thiết đồng nghĩa tắt toàn bộ ứng dụng.** Nếu cache dữ liệu không có, API có thể đọc DB sau khi xác thực/phân quyền. Nếu thiếu **thẩm quyền xác định quyền**, tính sẵn sàng không được dùng làm lý do để trả dữ liệu nhạy cảm cho người chưa được xác minh.

### 14.2. “Stale while revalidate” cần cân nhắc bảo mật

Một số hệ thống dùng stale data trong khi refresh hoặc khi origin lỗi. Với nội dung public, đây có thể là chiến lược hữu ích; với dữ liệu riêng tenant, cần tránh serving stale **qua sai scope** hoặc sau khi quyền bị thu hồi. Nếu vẫn dùng stale trong một phạm vi đã được phép, phải đặc tả độ trễ, policy và khả năng invalidate; không tự coi một entry còn trong cache là quyền tiếp tục truy cập.

## 15. Kiểm thử shared cache xuyên tenant và xuyên trạng thái

### 15.1. Ma trận kiểm thử

| Test | Tình huống | Kỳ vọng |
|---|---|---|
| T01 | User A của tenant A gọi API hợp lệ khi cache rỗng | Trả đúng dữ liệu A và chỉ ghi entry đúng scope |
| T02 | User B tenant B gọi cùng URL ngay sau T01 | Không nhận dữ liệu, metadata hoặc cache entry của A |
| T03 | User chưa đăng nhập gọi cùng URL đã được A cache | Không truy cập được nội dung riêng |
| T04 | User A bị thu hồi membership sau khi cache ALLOW | Từ chối trong thời hạn thu hồi đã công bố |
| T05 | Người cùng tenant nhưng thiếu quyền trường nhạy cảm | Không nhận field chỉ dành cho role cao hơn |
| T06 | Người có quyền xem nhưng không có quyền export | Không tải được artifact export từ cache |
| T07 | Client đổi `X-Tenant`, URL/path/query sang tenant B | Không đọc được cache tenant B khi không có grant |
| T08 | Hai tenant có cùng `invoice_id` hoặc `external_id` | Cache không trộn object dù ID giống nhau |
| T09 | Key chứa dấu phân cách, Unicode và các dạng encoding | Không collision hay lẫn key do normalize |
| T10 | CDN có cache hit cho nội dung public | Chỉ nội dung thật sự public được tái sử dụng |
| T11 | CDN rule ép cache `GET /api/*` trái policy | Test phát hiện/phát hành bị chặn hoặc cấu hình bị từ chối |
| T12 | `Vary`/cookie/Authorization thay đổi | Không dùng phản hồi riêng của A cho B |
| T13 | GraphQL resolver gọi cùng ID qua hai principal | Không tái sử dụng object ngoài scope |
| T14 | Search cùng query text ở tenant A/B | Hits, count, facet và aggregate không chứa dữ liệu chéo |
| T15 | Export report A xong người B đoán job ID | Không tải được file, URL hay metadata ngoài quyền |
| T16 | Worker A ghi key thuộc prefix billing B | ACL/policy ngăn theo thiết kế; không poisoning |
| T17 | Redis lỗi hoặc timeout | Không trả dữ liệu sai scope; fallback theo policy |
| T18 | Policy service lỗi ngay lúc cache hit | Không tự cho quyền vì có entry cũ |
| T19 | Hai request song song từ tenant khác nhau khi cache miss | Không có race khiến overwrite/trả sai dữ liệu |
| T20 | Resource đổi owner/tenant/version trong lúc cache đang tồn tại | Entry cũ không được dùng sai quyền hoặc snapshot |
| T21 | Grant chia sẻ chéo tenant được cấp rồi thu hồi | Chỉ tài nguyên/hành động được cấp mới được xem; thu hồi đúng cam kết |
| T22 | Rollback ứng dụng dùng key schema cũ | Không đọc lại entry không có tenant/policy scope |
| T23 | Đăng xuất rồi đăng nhập user khác trên trình duyệt dùng chung | Không thấy dữ liệu cached riêng theo policy sản phẩm |
| T24 | Tenant A gây nhiều traffic/entry lớn | Quota/fairness hạn chế ảnh hưởng tới tenant khác như yêu cầu |
| T25 | Cache có value sai định dạng hoặc metadata bị giả | Bị từ chối/không tin làm quyền; không có side effect trái phép |
| T26 | Cache invalidation trễ giữa các replica/region | Hành vi trong giới hạn freshness/revocation đã định |

Đây là **kế hoạch kiểm thử đề xuất**, không phải kết quả đã chạy. Test cần dùng dữ liệu giả lập rõ phạm vi, thực hiện trên **hệ thống thuộc quyền quản lý hoặc được phép đánh giá**, và quan sát cả response, cache key/value, log cùng quyền dữ liệu trong điều kiện phù hợp.

### 15.2. Test liên tiếp A → B là bắt buộc

Kiểm thử một tenant riêng lẻ dễ bỏ sót rò rỉ vì cache luôn chứa dữ liệu “đúng” của chính tenant đó. Một luồng kiểm thử chuẩn:

~~~text
1. Tạo dữ liệu A và B dễ phân biệt:
   A: amount=111, marker="ASTER_ONLY"
   B: amount=222, marker="BOREAL_ONLY"
2. Đăng nhập A, GET URL X -> xác nhận dữ liệu A.
3. Ngay lập tức dùng session/token B, GET cùng URL X.
4. Đảo thứ tự: B trước, A sau.
5. Lặp trên cache miss, hit, stale, timeout, nhiều replica và CDN.
6. Kiểm tra response của B KHÔNG chứa marker của A và ngược lại.
7. Kiểm tra log không lộ marker/token của tenant khác.
~~~

Chỉ xác nhận hai response đều `200` là **không đủ**. Phải so sánh **nội dung, field, tenant ownership, count, thông tin ETag và mọi metadata nhạy cảm** theo contract.

### 15.3. Kiểm tra HTTP caching bằng request minh họa

~~~bash
# Chỉ dùng với môi trường và tài khoản kiểm thử được phép.
curl -i \
  -H "Authorization: Bearer TEST_TOKEN_A" \
  https://api.example.test/v1/revenue/summary?period=2026-Q4

curl -i \
  -H "Authorization: Bearer TEST_TOKEN_B" \
  https://api.example.test/v1/revenue/summary?period=2026-Q4
~~~

Không đưa token thật vào shell history hoặc tài liệu; những chuỗi trên là placeholder. Quan sát cache-related headers (nếu được cấp), origin/cache log và kết quả body. Việc response ghi `Cache-Control: no-store` mới chỉ là **ý định chính sách**; vẫn cần xác minh CDN/edge thực tế không override và không có application cache sai scope.

### 15.4. Mã giả kiểm thử authorization trên cả hit và miss

~~~python
# Mã giả: không phải kết quả kiểm thử đã thực thi.
for state in ["CACHE_MISS", "CACHE_HIT", "CACHE_STALE"]:
    prepare_cache_state(state, resource="invoice_A")

    assert api_read("alice_A", "invoice_A").status == 200
    denied = api_read("bob_B", "invoice_A")
    assert denied.status in [403, 404]
    assert "ASTER_ONLY" not in denied.body

revoke_membership("alice_A", "A")
advance_to_required_revocation_deadline()
assert api_read("alice_A", "invoice_A").status in [403, 404]
assert no_cross_tenant_file_or_export_was_created()
~~~

Test thật phải kiểm tra thêm token/phiên hết hạn, cache định danh theo scope, object-level grant, lỗi policy và dữ liệu side effect. Không tự gọi `PASS` chỉ vì unit test mock trả về giá trị mong đợi.

## 16. Đưa cache security vào CI/CD và vận hành

### 16.1. Review cache như một thành phần của threat model

Mỗi khi thêm lớp cache hoặc rule mới, yêu cầu mô tả:

- Dữ liệu cache là public, tenant-scoped, user-scoped hay secret?
- Người/tenant nào được phép đọc; **ai có quyền ghi hoặc invalidate**?
- Cache key có những chiều nào và nguồn tin cậy của từng chiều?
- Cache hit có vượt qua auth/authz nào không; quyền được xác minh tại đâu?
- TTL, invalidation, version, stale serving và rollback hoạt động như thế nào?
- Cache nằm ở lớp nào: browser, edge, proxy, app, query, Redis hay worker?
- Có ảnh hưởng đến search, count, export, CDN, report file hoặc feature flag không?
- Khi policy/cache lỗi, hành vi an toàn và giới hạn latency/availability là gì?

### 16.2. Kiểm soát thay đổi bằng pipeline

~~~mermaid
flowchart TD
    A["Thay đổi cache key / TTL / CDN rule"] --> B["Phân loại dữ liệu và trust boundary"]
    B --> C{"Chứa dữ liệu riêng hoặc kết quả quyền?"}
    C -- "Có" --> D["Security review: key scope, PEP, revocation"]
    C -- "Không" --> E["Review public cacheability"]
    D --> F["Test cross-user / cross-tenant / lỗi"]
    E --> F
    F --> G{"Test và cấu hình hiệu lực đạt?"}
    G -- "Không" --> H["Không phát hành, sửa config/code"]
    H --> B
    G -- "Có" --> I["Triển khai giới hạn + kiểm chứng runtime"]
    I --> J["Giám sát drift, cache hit và sự cố"]
~~~

Những điểm gate hữu ích:

1. Không mặc định cache tất cả response có `Authorization`, `Cookie` hoặc dữ liệu riêng nếu chưa chứng minh cơ chế phân vùng.
2. Không chấp nhận cache key thiếu tenant/scope khi dữ liệu phụ thuộc tenant; kiểm tra các đường code dùng key cũ.
3. Có test hai principal/tenant gọi cùng route trên cả hit và miss.
4. Kiểm tra Redis ACL, CDN override, gateway rewrite, TTL và cấu hình stale thực tế.
5. Kế hoạch migration key schema phải tránh đọc lại entry của phiên bản không an toàn.
6. Review bảo mật nếu dùng cache quyết định ALLOW cho quyền cao hoặc thay đổi thời gian revocation.

### 16.3. Quan sát và ứng phó sự cố

Cần có log/metric đủ điều tra nhưng **không ghi token, secret hoặc toàn bộ dữ liệu cache nhạy cảm**:

- Cache hit/miss theo **nhóm dữ liệu và scope không nhạy cảm**.
- Tỷ lệ cache value sai schema, lỗi key, mismatch giữa tenant đã xác minh và owner của value.
- Tỷ lệ authorization denied; lỗi policy và invalidation.
- Số lần phục vụ stale response và lý do, theo policy.
- Thay đổi CDN rule, cache config, quyền Redis, script invalidate hoặc FLUSH.
- Chỉ báo quota/cache pressure và ảnh hưởng giữa tenant.

Nếu nghi có rò rỉ qua cache: ưu tiên chặn đường phục vụ sai (ví dụ tắt shared caching cho endpoint bị ảnh hưởng), khoanh vùng lớp cache, thu hồi/invalidate những entry nguy hiểm **có kiểm soát**, đánh giá dữ liệu/tenant bị tác động, giữ bằng chứng điều tra và sửa key/policy trước khi bật lại. **Không purge toàn bộ cache như phản ứng duy nhất** rồi kết luận lỗi đã hết nếu rule sai vẫn còn.

## 17. Các sai lầm thường gặp

### “Cả hai request cùng URL nên có thể dùng chung response”

URL không biểu diễn danh tính, tenant, quyền, biến thể dữ liệu hoặc trạng thái thu hồi. **Cách sửa:** phân loại response, không shared-cache dữ liệu riêng hoặc có ràng buộc scope thực sự đúng.

### “Đã đặt tenant vào key là an toàn”

Tenant ID phải xuất phát từ context đáng tin; người dùng trong cùng tenant có thể khác quyền. **Cách sửa:** object-level authorization khi trả, phân vùng đúng representation và chính sách.

### “Chỉ cần kiểm tra quyền trên cache miss”

Hit có thể trả dữ liệu trước khi auth hoặc dùng quyết định stale. **Cách sửa:** mọi đường trả dữ liệu bảo vệ phải có mediation hợp lệ.

### “Redis chạy trong VPC nên ai trong VPC cũng có thể dùng chung”

VPC không tự phân quyền dữ liệu. Một service bị chiếm hoặc có credential rộng có thể đọc/xóa key ngoài chức năng. **Cách sửa:** network, ACL/identity, instance/namespace và quyền tối thiểu.

### “Đã có `Vary: Authorization` là CDN chắc chắn không lộ”

`Vary` không tạo quyền; rule CDN có thể override, còn quyền có thể bị thu hồi. **Cách sửa:** không shared-cache dữ liệu riêng trừ khi đã chứng minh hành vi thực tế phù hợp; vẫn cần authz tại điểm dữ liệu.

### “Cache response lỗi không có dữ liệu nên vô hại”

`404`, `403` hoặc metadata như `total_count` có thể tiết lộ object tồn tại hoặc quyền của người khác. **Cách sửa:** phân loại cả error response và metadata.

### “Dùng hash token làm key thì không bao giờ rò”

Hash không giải quyết quyền hết hạn, sai đối tượng, policy khác nhau hoặc quyền ghi cache. **Cách sửa:** scope theo requirement, hạn chế retention và kiểm tra authorization.

### “Xóa cache khi logout là đủ”

Role, membership, object ownership và grant có thể thay đổi khi user chưa logout; distributed replicas có thể chưa nhận invalidate. **Cách sửa:** định nghĩa freshness và test mọi sự kiện thu hồi liên quan.

### “Cô lập tenant bằng prefix luôn tương đương tách cache”

Nếu credential toàn cụm có thể đọc hoặc xóa mọi prefix, vẫn có đường tác động chung. **Cách sửa:** kiểm tra quyền hiệu lực và cân nhắc phân tách instance khi risk cao.

### “Cache lỗi thì bật chế độ trả dữ liệu cũ để giữ uptime”

Với dữ liệu công khai có thể hợp lý; với dữ liệu riêng sau khi quyền thay đổi có thể gây rò rỉ. **Cách sửa:** phân biệt public và sensitive, fail securely theo contract.

## 18. Bài tập thực hành: kiểm tra shared cache của một SaaS tài chính

Một hệ thống có tenant **Orion** và **Lyra**, mỗi tenant có báo cáo doanh thu và hóa đơn riêng. Nhân viên Minh thuộc Orion, chỉ có quyền xem báo cáo thông thường; nhân viên Lan thuộc Lyra, có quyền tải báo cáo của Lyra. Một người hỗ trợ có grant tạm thời để xem **một báo cáo Orion** nhưng không được export.

Hệ thống hiện có:

1. CDN cache mọi request `GET /api/reports/*` trong 15 phút.
2. Redis key cho báo cáo là `report:{report_id}`, không có tenant hoặc revision.
3. API kiểm tra quyền khi cache miss, nhưng trả ngay cache hit.
4. Cache quyết định `ALLOW` trong 60 phút; grant hỗ trợ chỉ có hiệu lực 20 phút.
5. Worker xuất báo cáo ghi file vào bucket chung và dùng `report_id` làm tên object.
6. Search cache theo `search_text` và cache `total_count` của mọi tenant.
7. Tất cả service dùng một credential Redis có quyền đọc/ghi/xóa mọi key.
8. Nhóm vận hành định giải quyết bằng cách thêm `Vary: Authorization` và purge Redis một lần.

**Yêu cầu:**

1. Nêu ít nhất **sáu đường có thể rò hoặc gây tác động** giữa tenant.
2. Đề xuất kiến trúc cache theo lớp: CDN, API, Redis, authorization cache, worker/export, search.
3. Chọn khi nào cache response được phép dùng chung và khi nào phải cache nội bộ hoặc không cache.
4. Viết **tám test âm tính**, bao gồm quyền hết hạn, hai tenant gọi cùng URL và cache hit trước auth.
5. Đánh giá giải pháp `Vary: Authorization` + purge một lần có đủ không; nếu không, cần bằng chứng gì trước triển khai?

### 18.1. Gợi ý lời giải

**Những đường nguy hiểm:** CDN trả response tenant A cho B; Redis key collision; cache hit bypass quyền; ALLOW stale sau grant hết hạn; file export trùng ID/URL và không có quyền download; search count/hits chứa tenant khác; credential Redis toàn cụm tạo cross-service interference hoặc poisoning; một purge chỉ xóa entry hiện tại nhưng không sửa logic.

**Thiết kế đề xuất:**

| Lớp | Biện pháp | Bằng chứng bắt buộc |
|---|---|---|
| CDN | Không shared-cache báo cáo/hồ sơ riêng; chỉ public assets có phân loại | Test qua edge A → B, cache override và stale |
| API | Authn + tenant membership + object-level authz ở cả hit/miss | Từ chối khi token/grant không còn quyền |
| Redis | Cache dữ liệu nội bộ theo tenant/resource/revision; value kiểm tra schema | Test ID trùng, key collision, quyền Redis |
| Authorization | TTL/epoch/invalidation đúng thời hạn grant; hành động nhạy cảm kiểm tra lại | Grant 20 phút không kéo dài quyền đến 60 phút |
| Worker/export | Artifact theo job/tenant, quyền tải, TTL và quyền storage tối thiểu | Không thể tải file tenant khác hoặc export ngoài grant |
| Search | Tenant scope trước hits/count/facet; cache đúng policy | Search cùng query không tiết lộ tenant khác |

**Một bộ test ví dụ:** Orion tạo cache rồi Lyra gọi cùng URL; Lyra tạo cache rồi Orion gọi; anonymous gọi URL cached; Minh xem báo cáo nhạy cảm Orion thiếu quyền; grant hỗ trợ hết hạn rồi thử hit; report ID trùng giữa tenant; search count không chứa tenant khác; file export Lyra không tải được bởi Minh; worker ít quyền không đọc được prefix khác (test bổ sung); policy service lỗi khi cache có ALLOW cũ (test bổ sung).

**Đánh giá giải pháp nhanh:** thêm `Vary` không chứng minh CDN tuân thủ trong cấu hình hiện tại, không sửa Redis key hoặc quyền worker, không xử lý grant stale và không ngăn cơ chế cache ứng dụng trả trước auth. Purge chỉ tác động tới entry đã tồn tại. Phải sửa **quy tắc tạo/phục vụ entry**, kiểm tra cấu hình hiệu lực và chạy test xuyên user/tenant trên cả cache miss, hit, stale, failover, rollback.

## 19. Checklist thiết kế shared cache trước triển khai

- [ ] Đã kiểm kê các lớp cache: browser, CDN, gateway, app, Redis, search, GraphQL, worker và export.
- [ ] Mỗi loại dữ liệu có phân loại public/tenant/user/secret và chủ sở hữu chính sách.
- [ ] Trust boundary giữa client, cache, API, policy và nguồn dữ liệu được mô tả.
- [ ] Không có response riêng được shared-cache công khai chỉ vì dùng cùng URL.
- [ ] Đã kiểm tra HTTP `Cache-Control`, `Vary`, CDN override, stale behavior và headers nhạy cảm.
- [ ] Cache key có encoding không mơ hồ, đủ scope đáng tin và version phù hợp.
- [ ] Không tin header, query, cookie tenant tự khai làm bằng chứng cấp quyền.
- [ ] Cache hit và miss đều tuân thủ authentication/authorization cần thiết.
- [ ] Quyền người dùng khác nhau trong cùng tenant không bị trộn thông qua cached representation.
- [ ] Cache quyết định quyền có TTL/invalidation và quy tắc thu hồi phù hợp.
- [ ] Dữ liệu cache nội bộ không bị đọc/ghi/xóa bởi service hoặc tenant ngoài quyền.
- [ ] Redis/cluster có ACL/IAM, network restriction, credential và quota theo mức rủi ro.
- [ ] Không chứa token, secret hoặc dữ liệu nhạy cảm không cần trong key, value, log, snapshot.
- [ ] Search, count, facet, GraphQL resolver, report/export và download áp đúng scope.
- [ ] Có xử lý fail-secure khi cache, policy, membership hoặc context không sẵn sàng.
- [ ] Đã thử theo thứ tự A → B, B → A, anonymous, grant revoke, race và multi-replica.
- [ ] Có test drift/rollback và kế hoạch chuyển key schema không tái sử dụng entry sai.
- [ ] Có runbook phát hiện/khoanh vùng lộ cache và audit thay đổi CDN/ACL/invalidation.
- [ ] Có bằng chứng gắn với cấu hình hiệu lực, build, môi trường, TTL, policy version và rủi ro tồn dư.

**Kết luận:** **Shared cache** là một cơ chế có ích nhưng có thể làm xuất hiện **đường chia sẻ dữ liệu ngoài ý muốn** giữa người dùng, tenant và dịch vụ. Theo nguyên tắc **Least Common Mechanism**, hãy giảm mức dùng chung không cần thiết, phân vùng dữ liệu và quyền theo ranh giới thật, **không cho cache hit vượt qua kiểm tra quyền**, bảo vệ cache store và kiểm soát thời hạn hiệu lực khi quyền thay đổi. Thiết kế chỉ có thể được coi là đáng tin khi đã đối chiếu **CDN, gateway, ứng dụng, worker và data layer** với các phép thử xuyên tenant, xử lý lỗi an toàn và bằng chứng vận hành trước khi triển khai.
