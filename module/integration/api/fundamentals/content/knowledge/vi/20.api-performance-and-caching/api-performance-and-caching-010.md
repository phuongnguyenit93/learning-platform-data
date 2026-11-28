# Cache dữ liệu cá nhân và ranh giới giữa cache dùng chung với cache riêng

## 1. Một response nhanh có thể trở thành sự cố rò rỉ dữ liệu

Một ứng dụng thương mại điện tử cung cấp hai API:

```http
GET /v1/catalog/products?category=books HTTP/1.1
Host: api.example.test
Accept: application/json
```

và:

```http
GET /v1/me/orders?limit=10 HTTP/1.1
Host: api.example.test
Authorization: Bearer <access_token_of_user_17>
Accept: application/json
```

Với catalog công khai, nhiều người nhận cùng một danh sách sản phẩm. Đặt response trong bộ nhớ đệm của CDN để dùng lại có thể giúp giảm độ trễ và tải backend. Nhưng danh sách đơn hàng mang thông tin về **người mua, địa chỉ, giá trị giao dịch và trạng thái riêng của một tài khoản**. Nếu một CDN lưu và phục vụ bản này cho người dùng khác dựa trên một cache key thiếu danh tính, một cải tiến hiệu năng có thể biến thành sự cố bảo mật nghiêm trọng.

Giả sử:

```text
User A gửi GET /v1/me/orders
→ CDN lưu response chứa đơn của A tại cache key "/v1/me/orders"

User B gửi GET /v1/me/orders
→ CDN thấy cùng URI, trả bản đã lưu của A mà không gọi origin

Kết quả: B đọc được dữ liệu của A dù cả hai đăng nhập hợp lệ.
```

Vấn đề **không nằm ở tốc độ của cache**, mà ở **ranh giới chia sẻ dữ liệu và bằng chứng quyền truy cập**. Cache dùng chung phải tuân thủ semantics HTTP và chính sách quyền; cache riêng cũng cần bảo vệ khỏi người dùng tiếp theo trên cùng thiết bị hoặc cùng phiên ứng dụng.

Bài **“Cache dữ liệu cá nhân và ranh giới giữa cache dùng chung với cache riêng”** thuộc chương **Hiệu năng, bộ nhớ đệm và sử dụng tài nguyên** trong module `INTEGRATION_API_FUNDAMENTALS`. Module xây dựng nền tảng thiết kế API như **hợp đồng giao tiếp giữa các hệ thống**, từ request–response, dữ liệu trao đổi và HTTP đến lỗi, phiên bản, khả năng tương thích, bảo mật, độ tin cậy và hiệu năng. Ở đây, header HTTP, cache key, thời hạn lưu, quyền và xử lý đăng xuất đều là một phần của hợp đồng đó.

**Sau bài học**, người học có thể:

1. Phân biệt **private cache**, **shared cache** và các bộ nhớ đệm nội bộ do ứng dụng tự quản lý.
2. Chọn `Cache-Control` phù hợp với dữ liệu công khai, dữ liệu cá nhân ít nhạy cảm và dữ liệu nhạy cảm cao.
3. Giải thích vì sao `Authorization`, cookie, `Set-Cookie`, `Vary`, `ETag` và `304` không tự thay thế phân quyền.
4. Thiết kế cô lập cache theo **tenant, người dùng, ứng dụng, quyền và representation** ở từng tầng.
5. Xử lý logout, thu hồi quyền, chỉnh sửa/xóa dữ liệu, stale cache và URL tải file có chữ ký.
6. Kiểm thử tình huống CDN/cache trả nhầm dữ liệu qua các phiên, tenant, token hoặc thiết bị.

## 2. Cache là bản sao dữ liệu, không phải nguồn có thẩm quyền

Một cache lưu kết quả đã được tạo để có thể tái sử dụng thay vì tính lại hoặc tải lại toàn bộ. Nó có thể tồn tại tại browser, ứng dụng mobile, service worker, proxy, CDN, gateway, API service hay lớp dữ liệu nội bộ.

### Các tầng dễ bị nhầm

| Tầng | Ví dụ | Ai có thể dùng bản sao? | Rủi ro khi có dữ liệu cá nhân |
|---|---|---|---|
| **Browser HTTP cache** | Cache của trình duyệt trên một thiết bị | Thường thuộc một profile/browsing context, nhưng người khác có thể dùng lại profile/thiết bị | Dữ liệu còn trên máy sau khi logout hoặc bị xem bằng quyền máy |
| **Cache của mobile app** | Local database, memory, file cache | Ứng dụng và tài khoản đã dùng thiết bị | Nhầm tài khoản sau switch account, sao lưu dữ liệu nhạy cảm |
| **Service worker / app cache** | Cache Storage hoặc state manager | Logic JavaScript của ứng dụng kiểm soát | Lưu trái `no-store` nếu code tự quản lý không đúng; phân vùng sai user |
| **Forward proxy / corporate proxy** | Proxy trung gian có HTTP cache | Có thể phục vụ nhiều người dùng | Cache key thiếu identity hoặc response bị cho là public |
| **CDN / reverse proxy / API gateway** | Shared HTTP cache gần client | Nhiều khách, tenant, ứng dụng | Lộ PII trên phạm vi lớn với cùng URI/khóa |
| **Application data cache** | Redis/Memcached bên trong backend | Nhiều request, service, instance | Cache hit bỏ qua quyền, key thiếu tenant/user |
| **Database/query cache** | Kết quả truy vấn hoặc materialized read model | Nhiều handler có thể dùng | Kết quả có dữ liệu chéo tenant hoặc sai quyền sau role change |

Một bộ nhớ đệm bên trong server **không tự là private HTTP cache theo định nghĩa giao thức**. Nếu nhiều caller cùng dùng nó, ứng dụng phải tự thiết kế partition, authorization và invalidation; không thể gắn tên “private Redis” rồi bỏ kiểm soát quyền.

### Định nghĩa theo HTTP

Theo RFC 9111:

- **Private cache** là HTTP cache dành riêng cho một user agent/user, ví dụ cache browser của người dùng.
- **Shared cache** lưu response có thể phục vụ nhiều người dùng, ví dụ CDN hoặc proxy dùng chung.

Một CDN có bucket cache được đặt tên “private” vẫn có thể là **shared HTTP cache** nếu cơ sở hạ tầng phục vụ nhiều người dùng. Tên thương mại hay cách đặt tên bucket không làm thay đổi semantics của directive `private`.

## 3. Phân loại dữ liệu trước khi chọn chính sách cache

Không phải mọi response có một user đang đăng nhập đều là dữ liệu cá nhân; ngược lại, một endpoint không yêu cầu đăng nhập cũng có thể trả dữ liệu riêng nếu được thiết kế sai. Cần xét **bản thân representation và phạm vi bên nhận**.

| Nhóm dữ liệu | Ví dụ | Điều kiện chia sẻ | Chính sách thường cân nhắc |
|---|---|---|---|
| **Công khai, đồng nhất** | Danh mục sản phẩm công khai, bài hướng dẫn, metadata public | Ai cũng được nhận cùng dữ liệu theo cùng biến thể | Có thể `public, max-age` và `s-maxage` |
| **Công khai nhưng có biến thể** | Catalog theo ngôn ngữ, tiền tệ hoặc vùng hợp lệ | Có thể chia sẻ giữa các request cùng biến thể | Shared cache với cache key/`Vary` chính xác |
| **Riêng theo tài khoản, ít nhạy cảm** | Giao diện ưu tiên sắp xếp, bộ lọc cá nhân | Chỉ user/account được phép | Private cache có hạn và tái xác thực khi phù hợp |
| **Riêng theo tài khoản, nhạy cảm** | Đơn hàng, địa chỉ, thông tin thanh toán, giấy tờ | Không được chia sẻ cho user khác | `no-store` hoặc chính sách kiểm soát nghiêm ngặt |
| **Riêng theo tenant/tổ chức** | Báo cáo kho, doanh thu, danh sách nhân sự | Phụ thuộc membership, role và object permission | Không shared công khai; kiểm soát partition/quyền |
| **Tài nguyên được cấp quyền bằng link** | File báo cáo qua URL ký | Chỉ người sở hữu capability trong thời hạn/điều kiện | Kiểm soát TTL, cache key, authorization, log và thu hồi |

### Dữ liệu được làm mờ vẫn có thể là dữ liệu cá nhân

Ví dụ:

```json
{
  "customerId": "cust_91",
  "recipientDisplayName": "Nguyễn A.",
  "lastOrderAt": "2026-11-27T08:00:00Z"
}
```

Việc không trả số điện thoại hoặc địa chỉ đầy đủ **không có nghĩa representation đủ an toàn để public cache**. Mã định danh, tên rút gọn, giao dịch và metadata vẫn có thể liên kết tới một người.

**Câu hỏi quyết định không phải “file có chữ password không?”, mà là “hai caller khác nhau có thật sự được nhận cùng bytes và cùng ý nghĩa hay không?”.**

## 4. HTTP response cache được phép dùng lại khi nào?

Không thể lấy nguyên tắc “GET thì cache được” làm đầy đủ. Một shared HTTP cache muốn lưu và sử dụng response cần thỏa **HTTP caching rules**, phương thức/status phù hợp, cache directives, request context, biến thể `Vary` và các ràng buộc khác của RFC 9111.

### Cache hit không đồng nghĩa response được phép chia sẻ

Một shared cache có thể có bản cho:

```text
GET https://api.example.test/v1/me/profile
```

nhưng hai user A/B gửi cùng URI **không có nghĩa** nó được phục vụ chung. `Authorization`, cookie, tenant, ngôn ngữ, quyền, server cache configuration và semantics `Cache-Control` đều ảnh hưởng.

### Các câu hỏi trước khi cho phép reuse

1. Response có **được phép lưu** ở loại cache này không?
2. Cùng URI và method có đủ xác định **cùng representation** không?
3. Những header tạo biến thể theo `Vary` có khớp không?
4. Bản cache còn **fresh** hay cần revalidation?
5. Request hiện tại có điều kiện buộc revalidation không?
6. Caller có còn quyền đối với dữ liệu ở bản cache không?
7. Có quy tắc bảo mật/riêng tư ở tầng ứng dụng nghiêm ngặt hơn HTTP cache không?

Với API có dữ liệu cá nhân, câu 6 không tự được giải quyết chỉ bằng các câu trước.

## 5. Cache-Control: những directive dễ nhầm nhất

| Directive response | Ý nghĩa thiết yếu | Không được suy ra |
|---|---|---|
| `private` | **Shared HTTP cache không được lưu** response; private cache có thể lưu nếu các điều kiện khác cho phép | “Không lưu ở đâu cả” |
| `no-store` | Cache tuân thủ HTTP không được lưu bất kỳ phần nào của request/response theo quy định | Dữ liệu sẽ tự biến mất khỏi mọi app database/log hoặc bản sao cũ |
| `no-cache` | Cache có thể lưu, nhưng phải **xác minh với origin trước khi sử dụng lại** | Cache hoàn toàn bị vô hiệu |
| `public` | Cho phép shared cache lưu trong những hoàn cảnh mà thông thường bị hạn chế, theo HTTP rules | Dữ liệu chứa PII tự trở nên an toàn |
| `max-age=N` | Giới hạn độ tươi (freshness lifetime) theo giây | Quyền truy cập vẫn hợp lệ trong N giây |
| `s-maxage=N` | Freshness lifetime riêng cho **shared cache**, đồng thời có ảnh hưởng đặc biệt với authorized responses | Bản thân TTL tạo phân vùng theo user |
| `must-revalidate` | Khi response stale, cache không được sử dụng lại theo cách bỏ qua revalidation trong trường hợp directive áp dụng | Không ai có thể lưu response hoặc quyền bị thu hồi lập tức |
| `no-transform` | Cấm intermediary thay đổi representation theo directive | Cấm lưu trữ hoặc thay thế authorization |
| `stale-while-revalidate=N` | Cho phép phục vụ stale trong những điều kiện theo extension RFC 5861 | Được phép trả PII cho caller khác hoặc bỏ quyền |
| `stale-if-error=N` | Cho phép phục vụ stale dưới một số lỗi phù hợp | Được phép trả dữ liệu đã thu hồi quyền |

**Không sử dụng `public` để sửa lỗi CDN không cache được một endpoint riêng tư.** Shared-cache optimization không phải lý do vượt qua phân loại dữ liệu.

### 5.1. private không có nghĩa no-store

```http
Cache-Control: private, max-age=60
```

Một private HTTP cache có thể lưu response và sử dụng khi còn fresh trong phạm vi đúng. Nếu người dùng đăng xuất ngay sau khi nhận, bản đã lưu có thể vẫn tồn tại trên thiết bị trong thời gian này; ứng dụng phải tính đến hành vi đó.

### 5.2. no-cache không có nghĩa cấm lưu

```http
Cache-Control: private, no-cache
ETag: "opaque-user-version-v3"
```

Private cache có thể giữ representation, nhưng khi reuse phải revalidate theo semantics. Trong thời gian đó, bản sao vẫn có thể hiện diện trên thiết bị. Với dữ liệu quá nhạy cảm để lưu, **`no-store` phù hợp hơn `no-cache`**.

### 5.3. max-age=0 không đồng nghĩa no-store

`max-age=0` làm response trở nên stale ngay theo quy tắc freshness; nó không cấm việc lưu. Bản stale vẫn có cơ chế xử lý riêng, có thể bị ảnh hưởng bởi directives và chính sách cache. Không dùng `max-age=0` như “xóa mọi bản sao”.

## 6. Mặc định an toàn cho dữ liệu cá nhân nhạy cảm

Giả sử `GET /v1/me/orders` trả đơn hàng, địa chỉ giao nhận và tổng tiền. Một response minh họa:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, no-store
Vary: Accept
X-Content-Type-Options: nosniff

{
  "items": [
    {
      "id": "ord_901",
      "recipientName": "Khách hàng minh họa",
      "deliveryAddress": "Địa chỉ được phép hiển thị cho tài khoản",
      "totalAmountMinor": 250000,
      "currency": "VND"
    }
  ]
}
```

Ở đây:

- `private` làm rõ response không dành cho shared HTTP cache.
- `no-store` còn nghiêm ngặt hơn: cache tuân thủ HTTP không được lưu request/response.
- `Vary: Accept` phản ánh biến thể media type nếu server thật sự có nhiều representation; **không phải cơ chế phân vùng người dùng**.
- API vẫn phải thực thi **authorization trên mỗi request**, kể cả khi cache tầng application có dữ liệu cũ.

Kết hợp `private, no-store` là hợp lệ nhưng `no-store` đã mang ý định không lưu mạnh hơn. Đội triển khai cần thống nhất cấu hình ở gateway và CDN thay vì nghĩ thêm nhiều header là đủ.

### 6.1. Không thể “thu hồi bytes đã được người dùng nhận”

Ngay cả với `no-store`, người dùng hoặc một ứng dụng có thể **tự lưu/ghi chép nội dung đã được phép xem** vào file, ảnh chụp, log hoặc hệ thống khác. Header điều khiển hành vi **HTTP caches tuân thủ chuẩn**, không bảo đảm xóa mọi bản sao ở mọi nơi.

### 6.2. Cache-Control là một điều kiện bảo vệ, không thay mã hóa

Dữ liệu nhạy cảm cần HTTPS, quyền ứng dụng, quản lý storage, log/telemetry, retention và các yêu cầu privacy liên quan. `no-store` không mã hóa response, không bảo vệ token bị lộ và không thay authentication.

## 7. Khi nào private cache được phép lưu một phần dữ liệu cá nhân?

Không phải tất cả dữ liệu riêng đều cần cấm cache ở mọi thiết bị. Ví dụ tùy chọn giao diện ít nhạy cảm, sau khi đánh giá rủi ro, có thể lưu riêng để tăng tốc:

```http
GET /v1/me/ui-preferences HTTP/1.1
Host: api.example.test
Authorization: Bearer <valid_access_token>
Accept: application/json
```

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, max-age=30
ETag: "prefs-version-14"

{
  "defaultWarehouseView": "COMPACT",
  "colorMode": "DARK"
}
```

Điều này chỉ hợp lý khi:

- Nội dung thực sự ít nhạy cảm, cho phép bản sao trong private browser/app cache.
- Chỉ được lưu/dùng trong **context tài khoản được phép**.
- Hợp đồng cho phép **staleness tối đa tương ứng** và không coi response là quyết định phân quyền hiện hành.
- Có xử lý khi chuyển tài khoản, logout, thu hồi hoặc đổi preferences.
- Cache không trở thành shared ở CDN do một rule “cache everything”.

### 7.1. Private cache là riêng theo user agent, không nhất thiết riêng theo login account

Một browser profile có thể được nhiều người sử dụng luân phiên. RFC 9111 `private` nói tới **private cache**, nhưng không thay logic dọn state khi user A logout và user B login trên cùng profile.

Vì vậy, với application-level cache trong browser/mobile, cần tách namespace theo account, tenant và session/authorization context theo chính sách, và có đường làm sạch khi account thay đổi. Khi nội dung nhạy cảm, ưu tiên không lưu hoặc lưu an toàn ở kho phù hợp thiết bị và quy định dữ liệu.

### 7.2. Khi cần luôn revalidate

```http
Cache-Control: private, no-cache
ETag: "prefs-version-14"
```

Cache có thể giữ bản để tiết kiệm bytes nhờ `304`, nhưng trước khi dùng phải liên hệ origin để xác minh. Chính sách này hợp lý khi được phép lưu bản, còn độ mới/quyền thay đổi cần kiểm tra thường xuyên.

**Nếu một thiết bị không còn quyền nhưng đang offline**, không thể trông chờ conditional request có kết nối để thu hồi bản đã lưu. Cần quy định chính sách offline access riêng theo rủi ro.

## 8. Shared cache phù hợp khi mọi caller được phép nhận cùng nội dung

Ví dụ danh mục sản phẩm công khai, không cá nhân hóa theo identity:

```http
GET /v1/public/catalog?locale=vi-VN HTTP/1.1
Host: api.example.test
Accept: application/json
Accept-Language: vi-VN
```

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: public, max-age=60, s-maxage=300
Vary: Accept-Language
ETag: "catalog-vi-v17"

{
  "items": [
    {"sku":"sku_19","displayName":"Hộp đựng A"},
    {"sku":"sku_31","displayName":"Thùng B"}
  ]
}
```

Trong ví dụ này:

- Nội dung chỉ chứa dữ liệu công khai, được phép dùng chung.
- `max-age=60` công bố freshness lifetime thông thường cho cache; `s-maxage=300` áp cho shared cache theo semantics của RFC 9111.
- `Vary: Accept-Language` nói response thay đổi theo request header đó, nếu triển khai thực tế dùng nó. Nếu locale chỉ theo query `locale`, biến thể đã ở URI; cần tránh để hai cơ chế bị dùng mâu thuẫn.
- `ETag` giúp tái xác thực khi stale.
- Thay đổi quyền của một khách **không làm thay đổi nội dung catalog công khai**, nên shared caching có giá trị thật.

**Đừng dùng chung chính sách này cho `/v1/me/orders`** chỉ vì endpoint GET hoặc trả JSON giống catalog.

### 8.1. Dữ liệu tenant-wide có phải public?

Một bảng giá nội bộ hoặc danh sách nhân viên chỉ dành cho tenant A **không phải “public” theo ý nghĩa an toàn chia sẻ giữa mọi tenant**. Muốn caching ở tầng chung cho dữ liệu tenant-restricted, phải có thiết kế quyền và phân vùng đáp ứng đầy đủ giới hạn của shared cache, hoặc giữ response không cache ở shared HTTP layer và tối ưu ở backend có kiểm soát.

## 9. Authorization: access token không phải cache key bảo mật

Khi request có header:

```http
Authorization: Bearer <token>
```

RFC 9111 áp quy tắc đặc biệt: shared cache **không được dùng** một cached response cho request mang `Authorization` trừ khi response chứa directive cho phép reuse trong các điều kiện mà RFC xác định, ví dụ `public`, `s-maxage` hoặc `must-revalidate`.

**Đây là quy tắc kỹ thuật, không phải bằng chứng mọi response có `Authorization` sẽ luôn an toàn:**

- Nếu origin nhầm dữ liệu cá nhân là `public`, nó có thể cho phép shared caching ngoài ý định.
- Nếu CDN bị cấu hình bỏ header/override cache policy, có thể xảy ra rò dữ liệu.
- Nếu dữ liệu dùng cookie thay cho `Authorization`, quy tắc đặc biệt này không thể được áp dụng y nguyên.
- Nếu một API bỏ qua `Authorization` nhưng còn cá nhân hóa theo một header khác, caller có thể nhận sai representation.

### 9.1. Đừng “sửa cache” bằng public

Nguy hiểm:

```http
HTTP/1.1 200 OK
Cache-Control: public, max-age=300
Content-Type: application/json

{"userId":"user_17","orders":[{"id":"ord_901"}]}
```

Một `public` trên response này truyền ý định cache không phù hợp với dữ liệu riêng. **Không dùng `public` để vượt việc shared cache không reuse request đã xác thực.**

### 9.2. Không coi token mới = người dùng mới

Access token có thể được refresh/rotate trong cùng một user session. Nếu application cache key gắn với raw token, nó có thể sinh trùng bản và làm tăng chi phí; nếu key chỉ gắn với endpoint thì có nguy cơ trộn user. Hãy chọn **identity scope và permission scope đã xác minh** theo chính sách backend, không dùng raw bearer token làm quyền hoặc làm dữ liệu log.

### 9.3. Shared edge caching cho dữ liệu được bảo vệ là ngoại lệ khó

Một số kiến trúc có thể xây edge authorization và partition mạnh để chỉ reuse các representation được cấp quyền trong cùng nhóm. Khi đó vẫn phải giải quyết:

- HTTP caching rules được phát ra bởi origin.
- Authentication và authorization trước khi phục vụ mỗi bản.
- Phạm vi tenant/user/role và phiên bản permission.
- Key/TTL/invalidations, key poisoning và log.
- Chứng minh không có đường vòng bỏ kiểm soát trong CDN configuration.

**Đây không phải mặc định nên áp cho dữ liệu cá nhân nhạy cảm.** Một partition per-user trong một CDN dùng chung không cho phép nó phớt lờ response `private` hoặc `no-store`.

## 10. Cookie, Set-Cookie và shared cache: những giả định nguy hiểm

Nhiều ứng dụng web xác thực qua cookie:

```http
GET /v1/me/profile HTTP/1.1
Host: api.example.test
Cookie: session=<session_credential>
```

Một sai lầm thường gặp là “response có `Set-Cookie` thì chắc chắn HTTP không thể cache”. Theo HTTP caching, sự hiện diện của `Set-Cookie` **không tự động cấm** lưu response; cần cache directives và chính sách bảo mật đúng. Tương tự, request có `Cookie` không tự mang đầy đủ quy tắc đặc biệt của header `Authorization`.

### Ví dụ cấu hình có nguy cơ

```http
HTTP/1.1 200 OK
Set-Cookie: session=<new_value>; Secure; HttpOnly; SameSite=Lax
Cache-Control: public, max-age=600
Content-Type: text/html

<html>Trang hồ sơ cá nhân...</html>
```

Đây là **ví dụ về cấu hình không nên dùng cho trang riêng tư**, không phải chỉ dẫn triển khai. Shared cache bị cấu hình không đúng có thể phát tán HTML cá nhân hoặc header thiết lập cookie.

### 10.1. Vary: Cookie không phải phép màu

```http
Vary: Cookie
```

chỉ diễn tả response phụ thuộc request header `Cookie` theo cơ chế chọn biến thể của HTTP cache. Nó **không phải một lệnh kiểm tra quyền**, và còn có những nhược điểm:

- Cookie có thể chứa nhiều giá trị không liên quan, tạo cache key cardinality lớn.
- Session thay đổi khiến cache miss; logout/token expiry khó đồng bộ.
- CDN có thể được cấu hình bỏ hoặc chuẩn hóa cookie sai.
- Bản đã lưu vẫn là dữ liệu nhạy cảm trên hạ tầng dùng chung.
- Permission theo object có thể đổi giữa hai requests dù cookie không đổi.

Nếu response riêng, đặt `private` hoặc `no-store` phù hợp; đừng dùng `Vary: Cookie` làm cơ chế duy nhất ngăn cross-user leak.

### 10.2. Cookie flags bảo vệ việc khác

`Secure`, `HttpOnly` và `SameSite` hỗ trợ an toàn session/cookie theo mục đích tương ứng; **không thay chính sách HTTP cache**. Một cookie được bảo vệ vẫn có thể đi kèm response cá nhân bị cache sai.

## 11. Vary: phân biệt biến thể, không phải phân quyền

`Vary` hướng dẫn cache chọn một response đã lưu theo **giá trị request header** có ảnh hưởng đến representation.

Ví dụ:

```http
Vary: Accept-Language, Accept-Encoding
```

Một shared cache có thể phải phân biệt ngôn ngữ và cách nén khi chọn bản đã lưu.

### Điều Vary không làm

- Không kiểm tra người dùng hiện tại có quyền đọc một order.
- Không buộc origin tái kiểm tra membership tenant.
- Không giải quyết việc client tự đặt `X-Tenant-Id` giả mạo.
- Không bảo vệ response nếu CDN được cấu hình bỏ qua header liên quan.
- Không thay được `Cache-Control: private` / `no-store`.

### 11.1. Vary: Authorization có thể giảm nhầm biến thể, nhưng không đủ

Một số người đề xuất:

```http
Vary: Authorization
```

Điều này có thể làm mỗi giá trị token tạo biến thể riêng **khi cache thực sự tuân thủ semantics**. Tuy nhiên:

- Nó không tự cấp phép shared cache lưu response bị `private`/`no-store` cấm.
- Nó không tái kiểm tra role/permission trước khi phục vụ cached content.
- Token rotate gây thừa bản; cùng token có thể bị lộ, hết hạn hoặc bị thu hồi.
- Vẫn phải xem chính sách đặc biệt với authorized requests của RFC 9111.
- Cấu hình CDN có thể không đưa Authorization vào cache variation như kỳ vọng.

**Đừng dùng `Vary: Authorization` như biện pháp duy nhất bảo vệ PII.**

### 11.2. Query trong URI cũng tạo biến thể

`GET /orders?status=READY` và `GET /orders?status=SHIPPED` có thể tạo hai representations. Cache phải tính đúng query được dùng; không được normalize bỏ `tenantId`, `fields` hoặc `cursor` theo cách khiến hai ý nghĩa khác nhau nhập thành một key.

## 12. Cache key ở application layer: tối thiểu phải có ranh giới tin cậy

Redis hoặc in-process cache thường do ứng dụng tự tạo key. Nếu một cache key chỉ có:

```text
orders:list:READY:limit20
```

thì hai tenant có thể va chạm khi truy vấn cùng filter.

Một thiết kế minh họa:

```text
namespace = {
  dataClass: "user-order-summary",
  authenticatedTenantId: tenant_9,
  authenticatedUserId: user_17,
  authorizationScopeVersion: 12,
  representationVersion: "v3"
}

queryIdentity = {
  status: "READY",
  sort: "createdAt_desc_id_desc",
  cursor: "...",
  limit: 20,
  fields: ["id", "status", "createdAt"]
}

cacheKey = HMAC_or_safe_encode(namespace, queryIdentity)
```

Đây là pseudocode khái niệm. Không có yêu cầu mọi cache key phải dùng HMAC; điều quan trọng là **namespace và dữ liệu có ngữ nghĩa được encode không mơ hồ, không gây lộ thông tin**.

### 12.1. Những trường cần cân nhắc

| Thành phần | Vì sao cần? |
|---|---|
| Tenant ID đã xác minh | Không trả dữ liệu tenant A cho tenant B |
| Subject/user ID khi response cá nhân | Không dùng chung representation giữa user |
| Application/client ID nếu quyền app khác | Không gộp quyền của hai ứng dụng |
| Role/permission version hoặc policy scope | Không dùng kết quả cũ sau khi đổi quyền |
| Endpoint/operation | Không trộn dữ liệu của hai chức năng |
| Filter/sort/cursor/page | Không trộn hai collection queries |
| Projection/fields/include/locale | Không trộn hai hình dạng response |
| Resource version và dữ liệu phụ thuộc | Giúp invalidation khi dữ liệu đổi |
| Purpose/data classification | Tránh coi snapshot nhạy cảm như public content |

**Không phải luôn phải đưa mọi trường vào từng key.** Nếu cache lưu dữ liệu thô độc lập quyền và luôn lọc quyền **sau khi lấy từ cache**, key có thể ở mức tài nguyên, nhưng ranh giới và trình tự authorization phải được chứng minh đúng. Một cache lưu **response đã được lọc theo user** thì key buộc phản ánh scope của user.

### 12.2. Không tin tenant ID trong path làm nguồn duy nhất

`GET /v1/tenants/tenant_9/orders` chỉ nói caller yêu cầu tenant_9; server phải so với danh tính đã xác thực và quyền tenant trước khi truy vấn hoặc cache. Cache key không được xây từ `tenantId` tự khai rồi dùng như bằng chứng user có quyền.

### 12.3. Key không thể thay authorization

Ngay cả key đã đủ tenant/user, một service không được trả dữ liệu cho request chưa xác thực chỉ vì hash khớp. Identity phải được xác lập và quyền phải được thực thi theo policy, kể cả cache hit.

## 13. Cách đi qua cache an toàn trong một API có phân quyền

Một pipeline khái niệm:

```mermaid
flowchart TD
    A[Nhận GET đã xác thực] --> B{Token/session hợp lệ?}
    B -- Không --> X[401 hoặc lỗi xác thực theo tầng]
    B -- Có --> C[Resolve trusted user/app + tenant]
    C --> D[Kiểm tra quyền operation và phạm vi]
    D --> E{Có quyền yêu cầu tài nguyên?}
    E -- Không --> Y[403/404 theo chính sách]
    E -- Có --> F[Tạo cache key từ verified scope + query]
    F --> G{Cache entry hợp lệ và còn dùng được?}
    G -- Có --> H[Kiểm tra quyền object/field khi cần]
    G -- Không --> I[Đọc authoritative source theo chính sách]
    I --> J[Áp authz/object filtering và projection]
    J --> K[Cache bản được phép nếu policy cho phép]
    K --> L[Trả representation đúng scope]
    H --> L
```

Sơ đồ minh họa một cách triển khai phổ biến. Một số hệ thống cần **kiểm tra object authorization trước khi lookup**, một số lưu object chung và lọc sau; thứ tự chi tiết có thể khác nhưng luôn cần chứng minh:

- Không có dữ liệu chéo tenant.
- Cache hit không bỏ qua quyền hiện tại.
- Dữ liệu private không bị phục vụ qua shared HTTP cache trái directives.
- User không có quyền field nhạy cảm không thể lấy nó qua `fields` hoặc `include`.
- Cache invalidation/revocation có độ trễ được biết và phù hợp rủi ro.

**Chỉ bảo vệ cache miss là sai.** Nhiều lỗ hổng xảy ra vì request đầu được kiểm tra quyền, còn lần sau cache hit trả response mà không đánh giá caller.

## 14. HTTP ETag: tái xác thực nội dung khác tái xác thực danh tính

`ETag` là validator của **selected representation**. Nó giúp cache/client hỏi liệu bản hiện có còn khớp không, nhưng **không phải quyền truy cập**.

Một endpoint ít nhạy cảm được phép lưu ở private cache:

```http
GET /v1/me/ui-preferences HTTP/1.1
Host: api.example.test
Authorization: Bearer <valid_access_token>
Accept: application/json
```

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, no-cache
ETag: "prefs-v14"

{"defaultView":"COMPACT"}
```

Lần sau:

```http
GET /v1/me/ui-preferences HTTP/1.1
Host: api.example.test
Authorization: Bearer <valid_access_token>
If-None-Match: "prefs-v14"
```

Nếu **request hiện tại vẫn được phép** và representation chưa đổi, server có thể trả:

```http
HTTP/1.1 304 Not Modified
ETag: "prefs-v14"
Cache-Control: private, no-cache
```

`304` không có response body mới; cache đã giữ bản trước và có thể tái sử dụng theo quy tắc hợp lệ. Điều này giảm bytes, **không tự giảm số HTTP requests**.

### 14.1. Sai lầm nguy hiểm: kiểm tra ETag trước quyền

```text
Sai:
  if If-None-Match khớp cached ETag:
      return 304
  authenticate + authorize

Đúng về mục tiêu:
  authenticate + authorize selected resource/representation
  chọn đúng variant cho user/tenant
  so conditional validators
  trả 304 chỉ khi điều kiện và quyền hợp lệ
```

Nếu user mất quyền sau khi giữ cached copy, trả `304` có thể khiến client tiếp tục dùng lại nội dung cũ mà lẽ ra không còn được xem. Phải đánh giá chính sách quyền trước conditional response, và cân nhắc dữ liệu đã được lưu ở client khi quyền thay đổi.

### 14.2. ETag phải mô tả đúng representation

Cùng URI nhưng user, field projection, ngôn ngữ hoặc scope khác có thể có **representations khác**. Đừng tạo một ETag toàn cục rồi dùng nó như chứng cứ hai nội dung giống nhau nếu nghĩa/scope không giống.

### 14.3. ETag không phải mã bí mật

Validator có thể lộ version, lịch sử cập nhật hoặc tạo yếu tố tracking nếu được thiết kế tùy tiện. Dùng định danh opaque khi phù hợp; không nhúng email, số điện thoại hay internal access token vào ETag.

### 14.4. Khi no-store, 304 thường không mang lợi ích HTTP cache

Nếu client tuân thủ `Cache-Control: no-store` và không giữ representation, nó không có bản HTTP cache để phục hồi từ `304`. ETag vẫn có thể có công dụng khác như `If-Match` cho concurrency, nhưng đừng bật `304` chỉ để “tối ưu PII” trong khi chính sách cấm lưu nó.

## 15. Thu hồi quyền và thay đổi membership: TTL không phải ACL

Một nhân viên `user_17` được phép xem báo cáo `tenant_9` lúc 09:00. Backend lưu kết quả trong Redis 15 phút. Đến 09:03, người này bị chuyển bộ phận và mất quyền. Lúc 09:04, một request đọc báo cáo có thể nhận lại bản cũ từ cache.

Nếu hệ thống coi `TTL còn hạn` là đủ, quyền mới **không được thực thi**.

### Hướng kiểm soát

- Xác thực caller và áp policy hiện hành trước khi phục vụ dữ liệu nhạy cảm.
- Gắn cache entry với `authorizationScopeVersion` hoặc permission revision khi phù hợp.
- Invalidate cache liên quan khi membership/role thay đổi.
- Với dữ liệu rất nhạy cảm, tránh lưu bản có thể bị tái sử dụng không có reauthorization.
- Có TTL ngắn như **biện pháp bổ sung**, không coi TTL thay thế revalidation/thu hồi.
- Thiết kế điều kiện fail closed khi policy source không khả dụng, nhất là với dữ liệu có rủi ro cao.

### 15.1. Snapshot quyền có thể stale

Một cache lưu danh sách quyền `canViewAllOrders=true` và tự kéo dài nhiều giờ có thể nguy hiểm hơn cache dữ liệu. Quyền được thay đổi thường cần propagation/revalidation được thiết kế riêng, phù hợp mức rủi ro.

### 15.2. Người dùng có thể đã giữ bản sao cũ

Khi thu hồi quyền, backend có thể ngăn **những lần truy cập mới**, nhưng không có cơ chế giao thức đơn giản nào xóa mọi bytes người dùng đã tải xuống hợp lệ trước đó. Điều này cần được phản ánh trong phân loại dữ liệu, watermark, policy export và kiểm soát thiết bị nếu có yêu cầu.

## 16. Logout và chuyển tài khoản: cache riêng vẫn có thể lộ thông tin

Một ứng dụng chạy trên cùng tablet cho hai nhân viên ca sáng và ca chiều:

```text
08:00: user_17 đăng nhập → xem /me/orders
12:00: user_17 logout
12:05: user_28 đăng nhập trên cùng browser/profile
12:06: ứng dụng hiện danh sách cache của user_17 trước khi request mới hoàn tất
```

Ngay cả khi API origin có authorization đúng, **state cache ở frontend** có thể vẫn trả dữ liệu sai user.

### 16.1. Các lớp state cần xem

- Browser HTTP cache.
- Framework data cache như client query store/in-memory state.
- Service worker Cache Storage hoặc IndexedDB do app quản lý.
- LocalStorage/sessionStorage hay local database của ứng dụng.
- Trang/UI snapshot khi navigation, bfcache và offline mode theo hành vi nền tảng.
- File download/temp files, bản preview và báo cáo đã mở.
- Dữ liệu của các tab khác trong cùng browser profile.

### 16.2. Hành vi logout nên được công bố

- Hủy hoặc ngăn những request đang chạy của session cũ cập nhật UI session mới.
- Làm sạch/invalidate **application-managed sensitive cache** trong phạm vi tài khoản/tenant.
- Reset UI state và đảm bảo view không hiển thị dữ liệu cũ sau khi session đổi.
- Xóa token/credential theo cơ chế lưu an toàn của ứng dụng.
- Không dùng cùng local cache namespace cho hai user nếu dữ liệu khác nhau.
- Với offline cache, có quy tắc xóa/khóa bản cũ khi logout.
- Đánh giá khả năng restore màn hình từ navigation/browser snapshot trên các nền tảng được hỗ trợ.

`Cache-Control: no-store` giúp HTTP cache tuân thủ tránh lưu response mới, nhưng **không thể tự dọn cache do JavaScript tự viết hoặc các bản dữ liệu đã tồn tại**. Một số hành vi navigation/bfcache còn tùy browser và phiên bản; phải kiểm thử thực tế, không hứa tất cả trình duyệt tự xóa mọi màn hình sau logout.

## 17. Service worker và cache tùy biến: quyền kiểm soát thuộc code ứng dụng

Service worker có thể dùng Cache Storage/IndexedDB để phục vụ dữ liệu khi offline. Đây là một **lớp cache do ứng dụng quản lý**, có thể không tuân thủ mọi hành vi HTTP cache thông thường nếu code tự lưu Response.

Ví dụ rủi ro:

```javascript
// Cố tình minh họa code KHÔNG an toàn cho dữ liệu cá nhân.
const cache = await caches.open("api-data");
const cached = await cache.match("/v1/me/orders");
if (cached) {
  return cached; // Không xét user/tenant/session hiện tại.
}
```

Đoạn trên có thể trả bản của tài khoản trước. Thay đổi tên cache thành `private-cache` không giải quyết vấn đề.

### Các quy tắc cho offline caching cá nhân nếu thật sự cần

1. Chỉ lưu dữ liệu đã được chính sách **cho phép lưu offline**.
2. Dùng namespace gắn tài khoản/tenant và phiên bản format/schema.
3. Bảo vệ dữ liệu ở mức thiết bị, key management/encryption khi cần.
4. Kiểm tra quyền khi đồng bộ; quy định rõ tình huống quyền đổi trong lúc offline.
5. Xóa/invalidate khi logout/account switch và hết retention.
6. Không đưa token hoặc PII vào cache key có thể bị log, không lưu signed download URL dài hạn.
7. Có chính sách giải quyết stale data, conflict và partial synchronization.

Một cache offline không có kết nối **không thể xác minh quyền mới ngay lập tức**. Nếu use case yêu cầu thu hồi tức thì, không nên cung cấp offline access cho dữ liệu đó.

## 18. Lưu cache ở Redis/application server: phải tái kiểm tra quyền

Một backend có thể cache:

```text
GET /v1/tenants/tenant_9/orders?status=READY
→ Redis key: tenant_9:orders:READY
```

Nếu key chỉ theo tenant nhưng nội dung được **lọc theo user/team**, một user khác trong cùng tenant có thể nhận kết quả sai. Cần xác định cache đang lưu **dữ liệu nguồn không phân quyền** hay **representation đã lọc quyền**.

### Mô hình A: cache dữ liệu nguồn, lọc quyền sau

```text
Cache: order entities cơ bản có version và tenant
Request:
  xác thực identity/tenant
  lấy candidate records
  kiểm tra object/field authorization hiện hành
  lọc/projection
  trả đúng dữ liệu
```

Ưu điểm: có thể tái sử dụng dữ liệu nguồn giữa những người được phép, nếu ranh giới backend được kiểm soát. Rủi ro: **không được bỏ qua bước lọc quyền** và không cache dữ liệu ngoài scope một cách vô tình.

### Mô hình B: cache response đã lọc theo user

```text
Cache key:
  tenant_9:user_17:orders:READY:policy-v12

Cached value:
  list/projection mà user_17 được phép xem
```

Ưu điểm: nhanh trên cache hit cho cùng user/scope. Rủi ro: cache cardinality tăng, phải invalidation khi role, assignment, đơn hàng, status hoặc policy đổi.

### Không coi cả hai mô hình tương đương

Nếu dữ liệu nguồn có tính riêng tư cao, việc lưu tất cả bản ghi ở một Redis dùng chung cũng cần **storage access control, encryption, TTL và tách quyền workload**. Không vì lọc quyền sau mà cho mọi service đọc raw PII trong Redis.

### Cần giám sát

- Cache hit theo scope và tỷ lệ cross-scope attempts bị chặn.
- Permission version mismatch và invalidation lag.
- Số bản sao PII, bytes và retention của cache.
- Tần suất stale response và 403 sau quyền thay đổi.
- Key cardinality/eviction và error behavior khi Redis không sẵn sàng.


## 19. Invalidation: dữ liệu đổi và quyền đổi là hai nguyên nhân riêng

Một cache entry đang fresh về nội dung không có nghĩa caller hiện tại vẫn được xem. Cần phân biệt:

| Sự kiện | Vấn đề cần xử lý | Hướng kiểm soát |
|---|---|---|
| User đổi tên hiển thị | Dữ liệu cached không còn đúng | Invalidate/version resource hoặc revalidate |
| Order đổi trạng thái | Summary và detail có thể stale | Event-driven invalidation, TTL và kiểm tra tại operation ghi |
| User rời tenant | Caller không còn được xem bất kỳ resource nào của tenant | Cắt quyền tại API, invalidate theo authorization scope; tránh phục vụ từ client/edge cache cũ |
| Nhân viên bị gỡ khỏi nhóm | Một phần danh sách đơn không còn hợp lệ | Permission revision, kiểm tra object-level auth |
| Chủ sở hữu yêu cầu xóa dữ liệu | Không được tiếp tục phục vụ bản tồn tại ngoài chính sách | Xóa/invalidate các bản sao được quản lý và xử lý theo retention |
| Phát hiện file tải nguy hiểm | Bản đã công bố phải bị thu hồi | Vô hiệu hóa link, cache purge, storage/version policy |
| Schema JSON thay đổi | Một response cũ có thể không còn phù hợp với client mới | Cache namespace/representation version và migration |
| API key bị thu hồi | Credential không còn được chấp nhận | Xác thực request mới, không coi cache key là quyền |

### 19.1. TTL và event invalidation bổ sung cho nhau

TTL ngắn hạn chế thời gian giữ bản stale; invalidation dựa trên event giúp giảm độ trễ cập nhật khi có thay đổi. Nhưng **event có thể đến trễ, mất hoặc bị xử lý lại**, vì vậy không dựa vào invalidation event như **biện pháp phân quyền duy nhất**.

Với dữ liệu nhạy cảm, kiểm tra quyền tại đường phục vụ là lớp bảo vệ bắt buộc. Với catalog công khai, một TTL 5 phút cùng purge CDN khi cập nhật có thể đủ nếu yêu cầu độ mới cho phép.

### 19.2. Invalidation theo tập phụ thuộc

Một order đổi trạng thái có thể ảnh hưởng:

- `GET /v1/orders/{id}`.
- `GET /v1/orders?status=READY` và `status=PACKING`.
- `GET /v1/warehouse-dashboard`.
- `GET /v1/warehouse-metrics`.
- Export/read model được xây từ các order trong kỳ.

Xóa một cache entry chi tiết không tự làm mới mọi aggregate và collection. Cần dependency tracking, version keys, TTL phù hợp hoặc mô hình read riêng có khai báo độ trễ.

### 19.3. Thu hồi truy cập không đồng nghĩa xóa lịch sử nghiệp vụ

Khi user mất quyền, có thể không được tiếp tục tải đơn dù business ledger phải giữ bản ghi theo chính sách. Bảo vệ data access và retention nghiệp vụ là hai quyết định khác nhau.

## 20. Stale cache: stale-while-revalidate và stale-if-error cần được giới hạn

Với dữ liệu công khai, cho phép trả bản stale tạm thời trong lúc revalidate có thể tăng độ tin cậy. Các cơ chế như `stale-while-revalidate` và `stale-if-error` được mô tả tại RFC 5861 và được dùng trong nhiều hệ thống cache.

Ví dụ catalog công khai:

```http
HTTP/1.1 200 OK
Cache-Control: public, max-age=60, stale-while-revalidate=30
Content-Type: application/json
ETag: "catalog-v17"

{"items":[{"sku":"sku_19","name":"Hộp đựng A"}]}
```

Theo khả năng và quy tắc của cache, sau 60 giây cache có thể phục vụ bản stale trong một khoảng được cho phép trong khi kiểm tra bản mới. **Không suy ra mọi HTTP cache bắt buộc hỗ trợ extension này**.

### 20.1. Với PII, stale có thể là quyền đã hết hiệu lực

Giả sử báo cáo nhân sự bị thu hồi ở 09:03, nhưng CDN vẫn có một bản `stale-if-error` và origin đang lỗi lúc 09:05. Nếu CDN trả bản cũ, nó có thể tiếp tục tiết lộ dữ liệu cho caller không được phép.

Đối với nội dung nhạy cảm:

- Không tự gắn `stale-if-error` để tăng availability.
- Không để stale response bypass authorization khi origin/policy service đang lỗi.
- Nếu policy yêu cầu không lưu, dùng `no-store` và kiểm soát cả app cache.
- Khi không thể xác minh quyền, cân nhắc fail closed theo độ nhạy cảm.
- Không dùng stale result như bằng chứng đủ để thực hiện thao tác ghi.

### 20.2. Freshness và correctness là hai trục khác nhau

Một bản cache có thể **fresh theo TTL** nhưng sai nghiệp vụ do dữ liệu đã thay đổi; cũng có thể **stale theo HTTP** nhưng không khác nội dung hiện tại. Cache design phải định nghĩa mức độ mới được chấp nhận cho từng tác vụ, không chỉ nói “cache 300 giây”.

## 21. 401/403/404 và negative caching có thể tiết lộ thông tin

Các response lỗi cũng có thể bị lưu/tái sử dụng tùy status, directives và quy tắc HTTP caching. Đặc biệt, `404 Not Found` là một trong những status có thể **được cache heuristically** trong điều kiện cho phép theo HTTP.

Giả sử:

```text
User A gọi GET /v1/attachments/att_901
→ Server dùng 404 để che rằng A không có quyền

User B (chủ sở hữu) gọi cùng URI sau đó
→ Một shared cache bị cấu hình sai trả lại 404 của A
```

Dù không lộ attachment bytes, cache sai làm người có quyền không truy cập được. Ngược lại, nếu một response `403` chứa metadata nhạy cảm rồi bị cache chung, nó có thể tạo **existence leak** hoặc rò nội dung lỗi.

### Ví dụ lỗi riêng tư

```http
HTTP/1.1 404 Not Found
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.example.test/problems/not-found",
  "title": "Resource not found",
  "status": 404
}
```

`Cache-Control: no-store` ở đây là lựa chọn chủ động để không lưu response phụ thuộc quyền của caller.

### 21.1. Không để cache quyết định 404 thay cho authorization

Cùng một ID có thể “không tồn tại hoặc không được phép tiết lộ” với caller A, nhưng có thật và hợp lệ với caller B. Nếu dùng negative cache ở backend, key/scope và quyền phải phản ánh sự khác biệt đó.

### 21.2. Không cache nhầm lỗi đăng nhập

`401 Unauthorized` thường có `WWW-Authenticate` phù hợp với cơ chế xác thực. Không trả một challenge/cookie hoặc thông tin tài khoản từ user khác bằng cách dùng chung response đã cache. Với lỗi cá nhân, `no-store` thường là lựa chọn thận trọng.

## 22. File cá nhân và URL ký: cache key có thể trở thành đường vòng bảo mật

Một ứng dụng tạo PDF báo cáo cho tenant A. Download API cấp liên kết có chữ ký:

```json
{
  "downloadUrl": "https://downloads.example.test/reports/exp_901.pdf?sig=opaque-example",
  "expiresAt": "2026-11-27T09:15:00Z"
}
```

URL là ví dụ giả lập. Nó có thể đóng vai trò **capability**: bên có URL hợp lệ được phép tải file trong những điều kiện được ký. Vì vậy, URL cần được bảo vệ như credential có phạm vi/hạn sử dụng.

### 22.1. Rủi ro loại query chữ ký khỏi cache key

Nếu một edge cache dùng:

```text
Cache key = scheme + host + path
(bỏ qua query ?sig=...)
```

và **không xác minh chữ ký trên mỗi request trước cache hit**, người biết path có thể nhận bytes từ cache dù không có chữ ký hợp lệ. Một presigned URL “an toàn ở origin” không cứu được một edge cache đang cho phép bypass ở phía trước.

### 22.2. Ranh giới phải công bố và thực thi

- Xác thực và kiểm tra quyền khi **cấp URL ký**.
- Chữ ký cần ràng buộc object/version, method, TTL và điều kiện phù hợp provider.
- Đường kiểm tra chữ ký/ủy quyền không được bị skip khi CDN cache hit.
- Cache rule không được bỏ qua thành phần request mang ý nghĩa phân quyền.
- Không đưa URL ký nguyên vẹn vào log, analytics, email không được bảo vệ hoặc `Referer` không kiểm soát.
- Khi thu hồi quyền hoặc file hết hạn, cần cơ chế hết hiệu lực link/cached response theo chính sách.
- Với PII, cân nhắc response `Cache-Control: private, no-store` và điều khiển CDN bypass.

### 22.3. Signed URL hết hạn khác file hết hạn

Một URL có thể hết hạn sau 5 phút trong khi file còn được phép giữ 24 giờ. Client có thể xin URL mới nếu **vẫn có quyền**. Đừng coi có một cache entry hoặc link cũ là bằng chứng file còn được phép tải.

## 23. Download, Range và cache từng phần

Một report PDF lớn có thể dùng HTTP range để tiếp tục tải:

```http
GET /v1/reports/exp_901/content HTTP/1.1
Host: api.example.test
Authorization: Bearer <access_token>
Range: bytes=100000-
If-Range: "report-v3"
```

Nếu hợp lệ và được hỗ trợ, response có thể là `206 Partial Content` kèm `Content-Range`. Đây là ngữ nghĩa **partial byte representation**, không phải “chỉ trả dữ liệu từng phần theo quyền” hay JSON pagination.

Với file chứa PII:

- Phân quyền trước khi trả **bất kỳ byte range nào**.
- Không để cache fragment từ user A được ghép/đưa cho user B.
- ETag/version phải gắn đúng bytes đã phát hành.
- Cấm phục vụ bản cũ sau khi file bị thu hồi theo policy.
- Áp `Content-Disposition`/`Content-Type` và cache policy phù hợp.
- Nếu endpoint đổi từ full GET sang Range, authorization không được bị kiểm tra khác đi.
- Không cho `HEAD`, thumbnail, preview hoặc redirect bypass quyền của full download.

**Content-Disposition: attachment** hỗ trợ hướng browser tải tệp nhưng không phải cơ chế chống chia sẻ/cache. Một PDF đã lưu vào máy người dùng vẫn cần chính sách quản lý dữ liệu ngoài HTTP nếu tổ chức có yêu cầu.

## 24. Composite, phân trang và cache theo người dùng

Một màn hình tổng hợp nhiều nguồn:

```text
GET /v1/my-dashboard
  ├── Đơn đã đặt
  ├── Đơn đang chờ hỗ trợ
  ├── Khuyến mãi cá nhân
  └── Quyền hiện tại để thao tác
```

Dù chỉ là một HTTP request, response chứa **các phần có độ nhạy cảm và độ mới khác nhau**. Không nên gắn `public, s-maxage=600` lên toàn dashboard chỉ vì khuyến mãi công khai cache tốt.

### 24.1. Tách public fragment và private fragment khi cần

Một thiết kế có thể cung cấp:

```text
GET /v1/public/promotions
GET /v1/me/dashboard
```

Public promotions có thể dùng CDN; dashboard riêng có `private`/`no-store` tùy dữ liệu. Điều này có thể tạo **hai requests thay vì một**, nhưng giúp giảm chi phí public data mà không đưa PII vào shared cache.

Một BFF cũng có thể ghép kết quả ở backend và gửi response cuối với **cache policy nghiêm ngặt nhất phù hợp toàn representation**.

### 24.2. Filter, sort, fields, cursor và page là một phần representation

```text
GET /v1/me/orders?status=READY&fields=id,status&cursor=A
GET /v1/me/orders?status=READY&fields=id,status&cursor=B
GET /v1/me/orders?status=SHIPPED&fields=id,total&cursor=A
```

Ba request có thể trả dữ liệu khác nhau. Cache key ở app layer phải phân biệt filter/projection/cursor, không chỉ key `me-orders`.

### 24.3. Authorization phải áp trước pagination/count

Không được cache một page chứa dữ liệu toàn hệ thống rồi chỉ che một số trường ở frontend. Quyền tenant/object phải được áp dụng trước khi tính `items`, `hasMore` và `totalCount`, nếu không có thể rò dữ liệu qua metadata, trật tự và số lượng bản ghi.

### 24.4. Thao tác ghi cần kiểm tra lại nguồn

Một danh sách đơn cached có thể hiển thị `READY` dù đơn vừa được người khác nhận xử lý. Khi client gửi `POST /orders/{id}/start-packing`, backend có thẩm quyền phải kiểm tra lại trạng thái, phiên bản và quyền. **Cache đọc không phải khóa đồng thời**.

## 25. Cache poisoning, biến thể mơ hồ và những lỗi thiết kế khác

**Cache poisoning** xảy ra khi người tấn công khiến cache giữ một response không đúng đối với những request về sau. Với API cá nhân hóa, lỗi này thường kết hợp thiếu ranh giới identity, URI normalization hoặc request headers.

Các tình huống cần xem:

| Sai sót | Kịch bản | Hậu quả |
|---|---|---|
| Bỏ query quan trọng khỏi key | `?fields=public` và `?fields=private` dùng chung entry | Trả sai field, có thể lộ PII |
| Tin header tenant tự khai | `X-Tenant-Id: tenant_9` không được xác minh | Trả dữ liệu sai tenant |
| Cache response theo URI trước authz | Ai biết URL cũng nhận bản đã lưu | BOLA/cross-user leak |
| Dùng `public` trên dữ liệu có cookie | HTML cá nhân bị shared cache lưu | Rò session/profile |
| Không phân biệt content negotiation | JSON/XML/language variants bị dùng lẫn | Sai representation, có thể hiển thị không an toàn |
| Lưu lỗi 404 phụ thuộc quyền | User hợp lệ thấy cache 404 của người khác | Từ chối dịch vụ và existence confusion |
| Stale quyền admin | Role đổi nhưng cached capability vẫn true | Vượt quyền |
| ETag dùng chung cho hai principals | Trả `304` không kiểm tra quyền | Reuse bản cá nhân cũ |
| CDN skip chữ ký tại cache hit | Cached report được tải không cần URL ký hợp lệ | Lộ file |
| Service worker dùng key `/me` cố định | Account B thấy dữ liệu account A | Rò dữ liệu trên cùng thiết bị |

### Không khắc phục bằng “đưa toàn bộ token vào cache key”

Cách này có thể giảm va chạm nhưng tăng rò credential qua keys/logs, làm bùng nổ cache trên token rotation và vẫn không bảo vệ khi quyền bị thu hồi. **Phân vùng và authorization phải dựa trên danh tính và policy đáng tin, không phải một chuỗi credential được giữ như dữ liệu thường.**

### CORS không phải hàng rào của cache

`Access-Control-Allow-Origin` và `Access-Control-Allow-Credentials` điều khiển khả năng JavaScript trong browser đọc cross-origin responses theo CORS. Chúng **không thay xác thực, authorization hay `Cache-Control`**. Nếu CORS response thay đổi theo `Origin`, phải tính `Vary: Origin` theo semantics; nhưng đúng CORS vẫn không khiến PII an toàn để public cache.

## 26. Thiết kế cấu hình CDN/gateway cần làm rõ đường đi thật

Một số hệ thống có các đường:

```mermaid
flowchart LR
    C[Browser / mobile client] --> D[CDN hoặc Edge]
    D --> G[API Gateway]
    G --> A[API Service]
    A --> R[(Application Cache)]
    A --> DB[(Authoritative Database)]
    D -. Shared HTTP cache .-> D
    C -. Private HTTP/app cache .-> C
```

Cần phân biệt việc **CDN có khả năng cache** và việc **CDN được phép cache endpoint cụ thể**.

### Hợp đồng cấu hình quan trọng

- Route nào **public**, route nào **authenticated/private**?
- CDN có tuân thủ `Cache-Control: private`/`no-store` từ origin không?
- Có rule “cache everything” nào override origin headers không?
- Request có `Authorization` và `Cookie` được xử lý, forward và cache thế nào?
- Cache key có giữ đúng host, path, query và các request headers quan trọng không?
- Edge worker có kiểm tra authorization **trước cache hit** không?
- Khi origin trả `304`, CDN có chọn đúng stored representation variant không?
- TTL, stale behavior, purge và cache tagging được triển khai ra sao?
- Các response `401`/`403`/`404` có bị cache ngoài ý định không?
- Có vùng triển khai mới/đường fallback nào bỏ sót cấu hình bảo vệ không?

**Không giả định tất cả CDN có mặc định giống nhau.** Cấu hình proxy/vendor có thể thay đổi theo sản phẩm, ruleset và đường đi request. Kiểm thử phải đi qua **đúng CDN/gateway của môi trường vận hành**, không chỉ kiểm tra API service trực tiếp.

### 26.1. Kết nối HTTPS và proxy đáng tin

HTTPS bảo vệ một kết nối, nhưng CDN/gateway có thể **giải mã TLS rồi tạo kết nối mới tới origin** theo kiến trúc. Các lớp được trao quyền đó cần bảo vệ logs, cache storage, key và kết nối nội bộ. HTTPS không tự ngăn một shared cache được cấu hình sai phục vụ dữ liệu người khác.

## 27. Ma trận chọn cache policy theo loại tài nguyên

Bảng sau đưa ra **định hướng thiết kế để phân tích rủi ro**, không phải một bộ header bắt buộc cho mọi ứng dụng.

| Tài nguyên | Khả năng shared cache | Private cache | Header minh họa |
|---|---|---|---|
| Catalog công khai, không cá nhân hóa | Có thể | Có thể | `public, max-age=60, s-maxage=300` |
| Tài liệu hướng dẫn công khai, versioned | Có thể | Có thể | `public, max-age=3600` |
| Cấu hình UI riêng ít nhạy cảm | Không | Có thể theo policy | `private, max-age=30` |
| Cấu hình riêng cần revalidation liên tục | Không | Có thể giữ bản có điều kiện | `private, no-cache` |
| Profile người dùng chứa PII | Không | Thường tránh lưu nếu nhạy cảm | `private, no-store` |
| Đơn hàng/địa chỉ/thanh toán | Không | Thường tránh lưu nếu nhạy cảm | `private, no-store` |
| Báo cáo nội bộ chứa PII | Không public shared cache | Chỉ theo chính sách kiểm soát | `no-store` |
| Danh sách nhân viên tenant | Không shared công khai | Hạn chế; tùy sensitivity | `private, no-store` hoặc policy riêng |
| Link tải file ký chứa PII | Không mặc định | Tùy hạn sử dụng, thường tránh lưu | `private, no-store` ở API download |
| Operation status có dữ liệu người dùng | Không shared công khai | Tùy độ nhạy và tốc độ thay đổi | `private, no-cache` hoặc `no-store` |
| 403/404 che tài nguyên riêng | Không | Thường không lưu | `no-store` |

Để quyết định, phải trả lời: **mức độ nhạy cảm**, **ai được phép dùng lại**, **độ mới cần thiết**, **khả năng thu hồi**, **tính chất thiết bị** và **khả năng kiểm chứng cấu hình cache**.

### 27.1. Đừng tự suy ra từ status GET hay Content-Type

Một `GET` trả `application/json` có thể là catalog public hoặc báo cáo y tế/tài chính cá nhân. `Content-Type` và HTTP method không chứa thông tin đủ để quyết định policy riêng tư.

## 28. Mẫu OpenAPI 3.1: công bố response caching theo loại dữ liệu

OpenAPI có thể mô tả **response headers** và giúp client biết chính sách dự kiến, nhưng không thể tự chứng minh CDN, browser và ứng dụng đã tuân thủ.

```yaml
openapi: 3.1.0
info:
  title: Personal Data & Public Catalog API
  version: 1.0.0
paths:
  /v1/public/catalog:
    get:
      summary: Catalog công khai, có thể shared-cache
      responses:
        "200":
          description: Public catalog
          headers:
            Cache-Control:
              description: Public and shared-cache freshness policy
              schema:
                type: string
                example: "public, max-age=60, s-maxage=300"
            ETag:
              description: Validator for the selected representation
              schema:
                type: string
          content:
            application/json:
              schema:
                type: object
                properties:
                  items:
                    type: array
                    items:
                      type: object
  /v1/me/profile:
    get:
      summary: Hồ sơ riêng của người dùng đã xác thực
      security:
        - bearerAuth: []
      responses:
        "200":
          description: Profile chứa thông tin cá nhân
          headers:
            Cache-Control:
              description: Must not be stored by HTTP caches
              schema:
                type: string
                example: "private, no-store"
          content:
            application/json:
              schema:
                type: object
                properties:
                  id:
                    type: string
                  displayName:
                    type: string
        "401":
          description: Authentication required
        "403":
          description: Access denied
  /v1/me/ui-preferences:
    get:
      summary: Tùy chọn riêng được cho phép private cache
      security:
        - bearerAuth: []
      responses:
        "200":
          description: Personal preferences, revalidation required
          headers:
            Cache-Control:
              schema:
                type: string
                example: "private, no-cache"
            ETag:
              schema:
                type: string
        "304":
          description: Not modified for the authorized caller's selected representation
          headers:
            ETag:
              schema:
                type: string
            Cache-Control:
              schema:
                type: string
                example: "private, no-cache"
components:
  securitySchemes:
    bearerAuth:
      type: http
      scheme: bearer
```

Đây là **schema đào tạo rút gọn**; production cần security scheme/permissions chi tiết, schemas đầy đủ, error responses, `Vary`, cache invalidation, field-level auth, 429 và tài liệu theo loại dữ liệu.

### Điều phải viết rõ ngoài OpenAPI

1. Endpoint nào trả representation công khai thật sự.
2. Những response nào phụ thuộc user, tenant, role hoặc cookie.
3. Private cache có được lưu data loại nào, trong bao lâu.
4. Shared cache có phải bypass cho mọi endpoint được xác thực không.
5. Cache key và `Vary` gồm những thành phần ảnh hưởng representation.
6. Thời điểm permission change/logout phải làm gì với cache.
7. Khi có `If-None-Match`, server xác minh quyền ở thứ tự nào.
8. Hành vi khi offline, edge outage, stale cache và dữ liệu bị xóa.
9. Cơ chế kiểm thử và giám sát rò dữ liệu cross-tenant.

## 29. Pseudocode cho cache nội bộ có phân quyền

Một mô hình tham khảo cho handler API:

```text
handleGetOrder(request, orderId):
    principal = authenticate(request)
    if principal is invalid:
        return 401 with Cache-Control: no-store

    resource = locateResourceAuthority(orderId)

    if resource not visible to principal:
        return 403/404 with Cache-Control: no-store

    scope = deriveTrustedScope(
        tenantId = principal.authorizedTenant,
        userId = principal.subject,
        permissionVersion = currentPolicyRevision(principal)
    )

    variant = deriveVariant(request, fields, include, locale, apiVersion)

    cacheKey = encode(
        "order-detail",
        scope,
        orderId,
        variant
    )

    entry = privateApplicationCache.get(cacheKey)

    if entry is valid under current policy and resource version:
        authorizedRepresentation = entry
    else:
        currentData = authoritativeRead(orderId)
        authorizedRepresentation = filterFieldsAndRelations(currentData, principal)
        privateApplicationCache.put(cacheKey, authorizedRepresentation, boundedTTL)

    if current request is an allowed conditional GET:
        compare validator of authorizedRepresentation
        if not modified:
            return 304 with correct Cache-Control/ETag

    return 200 authorizedRepresentation with Cache-Control: no-store
```

**Pseudocode chỉ minh họa ranh giới bảo mật.** Có thể tối ưu việc đọc metadata/resource trước cache nhưng không được bỏ các điều kiện bảo vệ. Nếu `Cache-Control: no-store` được dùng trong response, nó hạn chế **HTTP cache** của client/intermediary; cache nội bộ riêng do ứng dụng quản lý vẫn phải theo security/privacy policy độc lập đã được phê duyệt.

### 29.1. Một cache hit cũng cần có chi phí phân quyền

Không phải cache hit luôn nên bỏ hết DB reads. Với dữ liệu nhạy cảm, có thể cần tra một permission revision/authorization policy nhanh hơn việc tải toàn bộ object. Nếu chi phí này không thể chấp nhận, cần cải tiến mô hình policy/index, **không được đổi sang “cache hit → allow”**.

### 29.2. Không lưu raw Authorization vào key hoặc log

Dùng verified principal và namespace ổn định; không ghi bearer token, cookie hoặc raw signed URL vào Redis key. Key quá dài có thể làm tăng storage và gây rủi ro log/monitoring; cần encode/băm an toàn theo threat model.

## 30. Ma trận kiểm thử HTTP cache, CDN và ứng dụng

Kiểm thử đúng phải đi qua những tầng cache thực sự, với **hai user và hai tenant có dữ liệu khác nhau**. Chỉ xem response có header `private` là chưa đủ để chứng minh CDN đã bypass.

| Tình huống | Kết quả kỳ vọng |
|---|---|
| GET catalog công khai hai lần | Shared cache có thể reuse đúng variant khi còn fresh |
| Catalog đổi `Accept-Language` | Cache chọn đúng bản ngôn ngữ; không trộn variant |
| GET profile có `private, no-store` | Shared HTTP cache không lưu; private HTTP cache tuân thủ cũng không lưu |
| User A GET `/me/orders` rồi user B cùng URI | B chỉ thấy dữ liệu được phép của B, bất kể cache warm |
| Hai user có cùng token scope nhưng khác subject | Không trộn response do cache key thiếu user |
| Hai tenant cùng filter/cursor | Không dùng chung bản query/aggregate |
| Cùng user đổi role hoặc membership | Permission mới được áp theo policy; không phục vụ cached private data trái quyền |
| User bị logout rồi user khác login cùng browser profile | Không hiển thị cached app state của user trước |
| Hai tab đổi tài khoản không đồng bộ | Không cập nhật UI mới bằng response cũ của session trước |
| Service worker offline lưu cache `/me` | Không trả data sai account; từ chối offline nếu policy không cho phép |
| Cookie-authenticated profile + `Set-Cookie` | Không bị CDN lưu/chia sẻ chỉ vì cache rule sai |
| `Vary: Cookie` trên response riêng | Vẫn có `private/no-store`; không coi Vary là quyền |
| `Vary: Authorization` với token refresh | Không lộ, không coi raw token là policy, không cache quá mức |
| `If-None-Match` của user A gửi với token user B | Không trả `304` để tái sử dụng bản A; phải kiểm tra quyền và variant |
| User mất quyền sau lần GET 200 | Conditional GET mới không được trả `304` bỏ qua quyền |
| Dữ liệu `no-store` nhưng SDK lưu vào custom cache | Test application-managed storage và logout policy riêng |
| Response `404` che ID ngoài quyền | Không bị negative-cache sang caller có quyền |
| Response `403` có PII trong lỗi | Không lưu/tiết lộ dữ liệu nhạy cảm |
| CDN bỏ một query quan trọng | Phát hiện va chạm representation và từ chối cấu hình |
| `fields`/`include` có quyền khác nhau | Cache key/projection và field-level auth chính xác |
| URL ký tải report hết hạn nhưng CDN cache còn | Không cho tải trái thời hạn/chữ ký |
| URL ký thiếu/sai chữ ký nhưng path cache hit | Không bypass kiểm tra chữ ký ở edge/origin |
| Tải file theo `Range` | Không reuse fragment trái quyền hoặc sai object version |
| Role service tạm outage | Không phục vụ PII stale bằng cách fail open |
| `stale-if-error` cho catalog công khai | Có thể phục vụ stale trong phạm vi hợp đồng |
| `stale-if-error` cho profile nhạy cảm | Không bật để bỏ qua quyền hoặc retention |
| Purge sau yêu cầu xóa dữ liệu | Các cache do hệ thống quản lý không tiếp tục phục vụ theo policy |
| CDN và origin có Cache-Control khác nhau | Đối chiếu header thực đến client và cấu hình override |
| Shared cache bị warm với tenant A | Tenant B không bao giờ thấy data của A |
| HTTP 304 sau schema/version đổi | Validator không dùng nhầm representation cũ |
| Cache bị đầy hoặc Redis lỗi | API fallback an toàn; không bỏ authentication/authorization |
| Request ẩn trong browser bfcache sau logout | UI thực thi logic xác minh lại session trước khi hiển thị nhạy cảm theo môi trường |
| Token/Set-Cookie/PII trong cache logs | Kiểm tra không có secret/PII trái retention và chính sách |

### 30.1. Kiểm tra các header bằng curl

```bash
# Token test của user A
curl -i --max-time 10 \
  -H 'Authorization: Bearer <test_token_user_A>' \
  -H 'Accept: application/json' \
  'https://api.example.test/v1/me/orders?limit=10'

# Token test của user B, cùng URL
curl -i --max-time 10 \
  -H 'Authorization: Bearer <test_token_user_B>' \
  -H 'Accept: application/json' \
  'https://api.example.test/v1/me/orders?limit=10'
```

Phải so **resource IDs, tenant, field projection, trạng thái cache và dữ liệu thực tế** chứ không chỉ thấy cả hai đều trả `200`. `example.test` chỉ là miền minh họa; không dùng bearer token production trong test ghi log.

### 30.2. Kiểm tra conditional GET

```bash
curl -i --max-time 10 \
  -H 'Authorization: Bearer <test_token_user_A>' \
  -H 'If-None-Match: "prefs-v14"' \
  'https://api.example.test/v1/me/ui-preferences'
```

Sau đó thử cùng ETag với một user khác hoặc sau khi quyền bị thu hồi; kiểm tra server **không lấy validator làm bằng chứng quyền**. Để mô phỏng CDN, cần test cả cache hit ở edge và cache miss ở origin.

### 30.3. Fake clock, fake permission source

Dùng fake clock để đẩy dữ liệu qua mốc `max-age`, `s-maxage`, TTL signed URL và retention; dùng fake policy source để mô phỏng role bị thu hồi, issuer thay đổi hoặc authz service outage. Kết quả phải được kiểm chứng theo mức đảm bảo công bố, không đánh đồng TTL expiration với quyền bị xóa.

## 31. Bài tập tình huống: lộ đơn hàng sau khi bật CDN

Một nhóm triển khai một hệ thống bán lẻ nhiều tenant:

- `GET /v1/public/catalog` trả cùng catalog cho mọi người dùng, ngoại trừ ngôn ngữ.
- `GET /v1/me/orders` trả đơn của user đã đăng nhập; xác thực bằng bearer token hoặc cookie ở hai nhóm client.
- `GET /v1/tenants/{tenantId}/orders` trả danh sách theo membership/team.
- `GET /v1/me/ui-preferences` trả giao diện cá nhân không quá nhạy cảm.
- Một CDN được bật rule “cache GET 5 phút” cho toàn miền `api.example.test`.
- CDN cache key chỉ dùng host + path, bỏ query và không phân biệt `Authorization`/`Cookie`.
- Backend trả `Cache-Control: public, max-age=300` cho mọi GET vì muốn giảm tải.
- Frontend dùng service worker lưu response `/v1/me/orders` vào cache tên `api-data`.
- Một nhân viên user A logout; user B login cùng browser profile và thấy đơn cũ từ app cache.
- Khi user đổi nhóm, Redis vẫn giữ cached order list của nhóm cũ 15 phút.
- Download API trả URL ký cho file báo cáo; CDN bỏ query chứa chữ ký khỏi cache key.
- Một người dùng có ETag của profile cũ gửi conditional GET sau khi mất quyền và server trả `304` trước khi chạy authorization.
- Đội vận hành lập luận rằng chỉ cần `Vary: Authorization` là đủ và muốn giữ `public` trên mọi endpoint.

### Câu hỏi

1. Chỉ ra **ít nhất tám rủi ro** về shared cache, app cache, identity, query key và file download.
2. Phân loại bốn endpoint theo public/private/no-store và giải thích mức nhạy cảm.
3. Thiết kế header `Cache-Control`/`Vary` cho catalog công khai và hồ sơ/đơn hàng cá nhân.
4. Vì sao `public` trên mọi GET là sai khi response chứa PII?
5. Vì sao `Vary: Authorization` không thay authorization hoặc giải quyết cookie-authenticated requests?
6. CDN cần bypass những route nào và cấu hình cache key nào cần sửa trước khi bật lại?
7. Phân biệt private HTTP cache với Service Worker Cache Storage.
8. Khi user logout và user khác login cùng browser, những cache/state nào phải được xử lý?
9. Khi user bị chuyển nhóm, tại sao TTL Redis chưa hết không đủ để trả data cũ?
10. Tại sao signed URL hợp lệ ở origin vẫn có thể bị bypass ở edge nếu query signature không được kiểm?
11. Vì sao `304 Not Modified` phải được quyết định sau authorization?
12. Đề xuất **tối thiểu 12 contract tests**, bao gồm hai user/tenant, đổi quyền, token rotation, CDN hit, negative caching và signed URL.
13. Lập kế hoạch khắc phục sự cố nếu đã có bằng chứng user B thấy dữ liệu của A.

### Gợi ý giải quyết

- **(1)** Các rủi ro gồm public PII, cache key thiếu user/tenant/query, cookie không được phân vùng, service worker không dọn, stale role Redis, 304 bỏ quyền, download signed URL bypass, negative caching và log URL/PII.
- **(2)** Catalog công khai có thể shared-cache; orders/profile nên no-store nếu nhạy cảm; preferences ít nhạy cảm có thể private cache trong phạm vi policy; tenant orders không được shared public.
- **(3)** Catalog có thể dùng `public, max-age=60, s-maxage=300` và `Vary: Accept-Language` nếu representation đổi theo ngôn ngữ. Dữ liệu riêng có thể dùng `private, no-store`; không dùng public.
- **(4)** `public` truyền ý định cho phép shared caching theo RFC, có thể làm rò dữ liệu khi key thiếu phân vùng.
- **(5)** `Vary` chỉ chọn representation theo header và không tái xác minh permission; cookie thuộc cơ chế khác và CDN có thể cấu hình bỏ qua biến thể.
- **(6)** Bypass authenticated/private routes; sửa query/host/header semantics cho public caching; kiểm chứng authz trước cache hit; không phát public data ngoài policy.
- **(7)** Private HTTP cache chịu semantics caching; Service Worker dùng code ứng dụng tự quản lý Cache Storage và namespace.
- **(8)** Invalidate application query cache, service worker/offline entries, state UI, request đang bay và credential; kiểm thử browser navigation/bfcache theo nền tảng.
- **(9)** TTL phản ánh độ mới data, không thay quyền; cần reauthorization/revision và invalidation khi policy đổi.
- **(10)** Edge cache hit không xác minh chữ ký và bỏ query security parameter có thể trả bản đã lưu cho người không có capability hợp lệ.
- **(11)** Vì `304` cho phép dùng cached body; trả trước authorization có thể tái cho phép sử dụng bản đã bị thu hồi.
- **(12)** Test đúng cả HTTP header, origin/CDN hit, hai tenants, cookie/bearer, ETag/304, 404/403, logout, role revoke, signed URL, cache stale và app-level storage.
- **(13)** Ngừng cache các route nhạy cảm, purge và vô hiệu hóa các bản sao/URL liên quan theo khả năng, xác nhận lỗ hổng, điều tra log không sao chép PII tràn lan, khắc phục logic quyền/key và xử lý thông báo theo quy trình sự cố.

**Bài tập mở rộng:** Vẽ sơ đồ đường đi qua browser cache → CDN → gateway → backend Redis. Đối với từng cache, điền: *dữ liệu nào được phép lưu, cache key gồm gì, caller nào có thể hit, điểm nào xác minh quyền, TTL nào áp dụng và sự kiện nào làm invalidation*. Sau đó đưa ra hai thiết kế: **(A)** không cache HTTP với PII; **(B)** cho phép private client cache với UI preferences ít nhạy cảm. So sánh chi phí và rủi ro để giải thích lựa chọn.

## 32. Checklist trước khi phát hành API có cache

- [ ] Đã phân loại từng representation: public, private, nhạy cảm, tenant-wide, signed capability.
- [ ] Biết rõ cache ở browser, app, service worker, CDN, proxy, gateway, Redis và DB.
- [ ] `private`/`no-store`/`no-cache` được dùng đúng semantics của RFC 9111.
- [ ] Không dùng `public`/`s-maxage` vô thức trên response chứa PII.
- [ ] Response có `Authorization` được xử lý theo quy tắc special-case shared cache.
- [ ] Cookie và `Set-Cookie` không bị coi nhầm là lệnh tự cấm cache.
- [ ] `Vary` dùng cho representation variants, không dùng thay authorization.
- [ ] Public cache key phân biệt host/path/query và headers có ảnh hưởng nội dung.
- [ ] Private/application cache key hoặc policy tách đúng tenant, user, app, role và projection.
- [ ] Không đưa raw token, cookie hoặc signed URL nhạy cảm vào key/log.
- [ ] Cache hit vẫn phải chịu kiểm tra quyền và policy phù hợp.
- [ ] Conditional GET/`304` chỉ dùng khi caller còn được phép với representation đúng.
- [ ] ETag không bị dùng chung sai scope hoặc chứa PII nhạy cảm.
- [ ] Thay đổi quyền, membership, role và xóa dữ liệu có kế hoạch invalidation/thu hồi.
- [ ] Không dựa vào TTL duy nhất như một ACL hay bằng chứng quyền hiện tại.
- [ ] Logout/account switch dọn cache do ứng dụng quản lý và chặn response session cũ.
- [ ] Offline caching được phê duyệt theo data classification và có chính sách revoke.
- [ ] `stale-if-error`/`stale-while-revalidate` không bypass quyền với PII.
- [ ] Error 401/403/404 cá nhân có cache policy để tránh cross-user negative caching.
- [ ] Signed URL/Range/download không bị CDN cache hit bỏ kiểm tra capability/authorization.
- [ ] Composite/batch/pagination lọc quyền trước khi lưu hoặc chọn representation.
- [ ] CDN không có rule override origin cache policy trái ý định bảo mật.
- [ ] CORS và cookie flags không bị nhầm với HTTP cache directives.
- [ ] HTTP `no-store` không bị nhầm với việc xóa app database/log hoặc bản sao cũ.
- [ ] Có test end-to-end qua CDN với ít nhất hai user, hai tenant và các phiên khác nhau.
- [ ] Có monitoring cho cache hit, stale ratio, invalidation lag và sự kiện cross-scope.
- [ ] Có quy trình incident response nếu PII đã bị cache/shared sai.

## 33. Ghi nhớ

**Cache dùng chung và cache riêng có ranh giới bảo mật khác nhau.** Một shared HTTP cache như CDN có thể phục vụ nhiều caller; `Cache-Control: private` ngăn shared cache lưu response theo semantics, nhưng không cấm private cache lưu. `Cache-Control: no-store` yêu cầu HTTP cache không lưu; `no-cache` cho phép lưu nhưng đòi revalidation trước reuse. `public` và `s-maxage` là những directive mạnh khi chủ đích cho phép dùng chung, vì vậy không được áp nhầm cho dữ liệu cá nhân.

**Authorization, Cookie, Vary và ETag không phải các cơ chế thay thế phân quyền.** `Vary` phân biệt representation variants; `ETag` và `304` tối ưu việc tái xác thực nội dung; cache key phân vùng các bản ghi. **Quyền hiện tại vẫn phải được kiểm tra**, nhất là khi user đổi tenant, mất vai trò hoặc dùng cùng thiết bị với người khác. Với dữ liệu nhạy cảm, ưu tiên không lưu HTTP cache; nếu cần private/offline caching cho use case phù hợp, phải có namespace, encryption, retention, logout và revocation policy.

**Tối ưu đúng là nhanh hơn mà không mở rộng người được đọc.** Catalog công khai có thể hưởng lợi từ CDN shared cache; order, profile, báo cáo và file cá nhân phải được bảo vệ cả ở browser, service worker, gateway, edge, app cache và storage. Test phải mô phỏng cache hit dưới những danh tính khác nhau, thay quyền, conditional `304`, signed URL expiry và stale data, chứ không chỉ kiểm tra status 200 hay có header Cache-Control.

**Tài liệu tham khảo:**

- [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111): private/shared caches, `Cache-Control`, freshness, `Vary`, authorized requests và reuse.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): GET/HEAD, `ETag`, `If-None-Match`, `304`, `206`, `401`/`403`/`404` và representation.
- [RFC 5861 — HTTP Cache-Control Extensions for Stale Content](https://www.rfc-editor.org/rfc/rfc5861): `stale-while-revalidate`, `stale-if-error`.
- [RFC 6266 — Content-Disposition in HTTP](https://www.rfc-editor.org/rfc/rfc6266): filename và nội dung tải xuống.
- [RFC 9457 — Problem Details for HTTP APIs](https://www.rfc-editor.org/rfc/rfc9457): lỗi có cấu trúc.
- [OpenAPI Specification](https://spec.openapis.org/oas/latest.html): response headers và API contracts.
- [OWASP API Security Top 10](https://owasp.org/API-Security/): Broken Object Level Authorization và các rủi ro quyền/tiêu thụ tài nguyên.
- [OWASP Web Security Testing Guide](https://owasp.org/www-project-web-security-testing-guide/): kiểm thử hành vi bảo mật web, caching và session theo rủi ro.
