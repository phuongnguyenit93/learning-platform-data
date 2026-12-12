# Cache-Control cho dữ liệu nhạy cảm

## Mục tiêu

HTTP cache giúp giảm độ trễ và tải cho origin server bằng cách lưu response để dùng lại. Nhưng response chứa hồ sơ cá nhân, thông tin tài khoản, dữ liệu thanh toán, kết quả tìm kiếm riêng tư hoặc nội dung theo quyền của người dùng có thể bị lộ nếu được lưu trong shared cache hoặc được dùng lại sai phiên. Header `Cache-Control` xác định những chỉ thị mà browser cache và shared cache phải áp dụng khi lưu, kiểm tra lại và tái sử dụng response.

Sau bài học này, bạn có thể:

- Phân biệt `no-store`, `private`, `no-cache`, `max-age` và `s-maxage`.
- Chọn policy phù hợp cho response nhạy cảm, response cá nhân và tài nguyên công khai.
- Cấu hình header nhất quán ở ứng dụng, reverse proxy, CDN và gateway.
- Nhận diện vì sao `Vary`, `Set-Cookie` hoặc HTTPS riêng lẻ không đủ để bảo vệ dữ liệu nhạy cảm.
- Kiểm thử cả HTTP cache lẫn service worker, application cache và các tầng lưu trữ khác.

## 1. HTTP cache và nguy cơ lộ dữ liệu

HTTP cache có thể tồn tại ở nhiều nơi:

- **Private cache:** thường là cache trong browser của một người dùng hoặc một client riêng.
- **Shared cache:** cache dùng chung cho nhiều người dùng, chẳng hạn reverse proxy, gateway hoặc CDN.
- **Cache ở hạ tầng trung gian:** có thể do nhà cung cấp CDN, proxy doanh nghiệp hoặc thiết bị mạng quản lý.

Một response được tạo cho người dùng A có thể chứa tên, email, thông tin tài khoản hoặc dữ liệu mà người dùng B không được phép xem. Nếu shared cache lưu response đó và dùng lại cho request của B, dữ liệu có thể vượt qua ranh giới phân quyền của ứng dụng.

Ví dụ luồng rủi ro:

```text
Người dùng A đăng nhập
       |
       v
GET /api/account/profile
       |
       v
Origin trả dữ liệu riêng của A
       |
       v
Shared cache lưu response không đúng policy
       |
       v
Người dùng B gửi request tới cùng cache key
       |
       v
Cache trả lại response của A cho B
```

Đây là lỗi cách ly cache. Authorization tại origin không giúp ích nếu cache trả response đã lưu mà không gọi origin để kiểm tra quyền. Vì vậy, policy cache là một phần của kiểm soát truy cập và bảo vệ dữ liệu.

## 2. Các chỉ thị Cache-Control quan trọng

`Cache-Control` là header mang các directive cho cache. Những directive thường gặp có ý nghĩa khác nhau:

| Directive | Ý nghĩa | Điều cần nhớ |
| --- | --- | --- |
| `no-store` | Cache không được lưu response hoặc request tương ứng | Dùng cho dữ liệu nhạy cảm cần tránh lưu trong HTTP cache |
| `private` | Shared cache không được lưu response; private cache có thể lưu | Không ngăn browser cache lưu dữ liệu trên thiết bị người dùng |
| `no-cache` | Có thể lưu, nhưng phải xác thực lại với origin trước khi dùng lại | Không có nghĩa là không lưu |
| `max-age=N` | Response còn fresh trong N giây đối với cache áp dụng | Không nên dùng TTL dài cho dữ liệu thay đổi theo quyền hoặc phiên |
| `s-maxage=N` | Freshness lifetime dành cho shared cache; ưu tiên hơn `max-age` ở shared cache | Chỉ dùng khi chủ động thiết kế shared caching |
| `must-revalidate` | Khi response đã stale, cache phải xác thực lại trước khi dùng lại | Không cấm lưu response |
| `proxy-revalidate` | Yêu cầu shared cache xác thực lại response stale | Không thay thế `private` hoặc `no-store` |

Hai nhầm lẫn thường gặp:

- `no-cache` không tương đương `no-store`. `no-cache` cho phép lưu nhưng bắt buộc xác thực lại trước khi reuse.
- `max-age=0` không tương đương `no-store`. Response có thể được lưu ở trạng thái stale và sau đó cần revalidation.

Nếu dữ liệu nhạy cảm không nên nằm trong HTTP cache, dùng `no-store`. Nếu response được phép lưu trong browser cache riêng của người dùng nhưng không được chia sẻ qua CDN/proxy, dùng `private` và đặt freshness/revalidation theo nhu cầu. Nếu response có thể lưu nhưng phải hỏi origin mỗi lần reuse, dùng `no-cache` cùng validator phù hợp.

## 3. Chọn policy cho dữ liệu nhạy cảm

### 3.1. `no-store` cho response nhạy cảm

Với dữ liệu nhạy cảm hoặc response có thể thay đổi theo danh tính/quyền, policy thường phù hợp là:

```http
Cache-Control: no-store
```

Có thể dùng `private, no-store` để thể hiện rõ cả hai ý định: không lưu ở bất kỳ HTTP cache nào và không cho shared cache lưu response. Về mặt semantics, `no-store` đã là chỉ thị mạnh hơn cho việc không lưu; thêm `private` có thể giúp người đọc cấu hình hiểu mục đích nhưng không thay thế `no-store`.

Ví dụ các response thường cần `no-store`:

- Hồ sơ tài khoản, thông tin định danh và dữ liệu cá nhân.
- Số dư, giao dịch, hóa đơn hoặc thông tin thanh toán.
- Mã OTP, token, liên kết reset mật khẩu và nội dung xác minh.
- Trang quản trị hoặc response phụ thuộc quyền truy cập cụ thể.
- Kết quả tìm kiếm hoặc báo cáo chứa dữ liệu riêng của người dùng/tenant.
- Response chứa bí mật hoặc thông tin mà việc lưu trên thiết bị dùng chung là không mong muốn.

`no-store` áp dụng cho HTTP caching. Nó không xóa dữ liệu đã lưu trước đó, không ngăn người dùng chụp màn hình, không xóa DOM khỏi bộ nhớ và không tự động kiểm soát localStorage, IndexedDB, service worker Cache API hoặc cache do ứng dụng tự triển khai.

### 3.2. `private` khi cho phép browser cache

Một response cá nhân hóa nhưng không quá nhạy cảm có thể được phép lưu trong private cache của browser, trong khi shared cache không được lưu:

```http
Cache-Control: private, max-age=60
```

Ví dụ có thể là một phần giao diện cá nhân hóa không chứa bí mật và có thể chấp nhận hiển thị trong một khoảng thời gian ngắn. Cần đánh giá thiết bị dùng chung, đăng xuất, chuyển tài khoản và mức độ nhạy cảm trước khi cho phép browser cache.

`private` không có nghĩa là chỉ người dùng đã đăng nhập mới truy cập được. Nó là directive điều khiển cache. Server vẫn phải xác thực và authorization mỗi khi request tới origin.

### 3.3. `no-cache` khi cần revalidation

Nếu response có thể lưu nhưng nội dung phải được xác thực lại trước mỗi lần reuse, có thể dùng:

```http
Cache-Control: private, no-cache
ETag: "profile-version-42"
```

Browser có thể lưu response và gửi conditional request với `If-None-Match`. Origin kiểm tra validator và trả `304 Not Modified` nếu representation vẫn phù hợp. Nếu quyền đã bị thu hồi hoặc dữ liệu thay đổi, origin cần trả response mới hoặc từ chối truy cập.

Với response cá nhân hóa, validator phải được tạo theo đúng representation và phạm vi người dùng. Không dùng ETag chung cho nhiều người nếu response khác nhau theo danh tính hoặc quyền. Cần kiểm tra cả đường `304`, vì cache có thể dùng body đã lưu kết hợp với metadata mới để tạo response cho client.

Nếu không muốn dữ liệu nằm trong cache, chọn `no-store` thay vì dựa vào `no-cache` hoặc `max-age=0`.

## 4. Shared cache, CDN và reverse proxy

### 4.1. Không để shared cache lưu response riêng tư

Shared cache có thể phục vụ nhiều người dùng. Với endpoint có xác thực hoặc dữ liệu theo tenant, hãy mặc định không cache ở CDN/reverse proxy trừ khi đã thiết kế cache key và quyền truy cập rõ ràng.

Ví dụ response API riêng tư:

```http
HTTP/1.1 200 OK
Content-Type: application/json; charset=utf-8
Cache-Control: private, no-store
X-Content-Type-Options: nosniff
```

Đừng chỉ dựa vào cấu hình mặc định của CDN. Hãy rà soát cache rule theo hostname, path, method, status code, cookie, query và header. Một rule “cache mọi GET” có thể vô tình bao gồm endpoint trả dữ liệu riêng.

### 4.2. `s-maxage` chỉ dùng khi muốn shared caching

`s-maxage` đặt freshness lifetime cho shared cache. Ví dụ:

```http
Cache-Control: public, max-age=60, s-maxage=300
```

Đây có thể là policy cho nội dung công khai mà tổ chức chủ động cho CDN lưu. Không dùng `s-maxage` cho response cá nhân hóa hoặc dữ liệu nhạy cảm nếu chưa có thiết kế cách ly cache chặt chẽ. `s-maxage` là directive cho phép shared cache có freshness lifetime riêng, vì vậy nó cần được review như một quyết định phân phối dữ liệu.

### 4.3. `Set-Cookie` không tự bảo đảm response không bị cache

Không giả định rằng response có `Set-Cookie` sẽ tự động không được cache trong mọi cấu hình. Hành vi cache còn phụ thuộc directive, loại cache và cấu hình hạ tầng. Nếu response nhạy cảm, hãy đặt `Cache-Control: no-store` rõ ràng và cấu hình CDN/reverse proxy bypass theo policy.

Tương tự, việc request có `Cookie` hoặc `Authorization` không phải một cơ chế cách ly đầy đủ cho mọi hệ thống. RFC HTTP có quy tắc hạn chế shared cache reuse response cho request mang `Authorization`, nhưng response directive như `public`, `s-maxage` hoặc `must-revalidate` có thể cho phép shared caching trong những điều kiện quy định. Không dựa vào sự hiện diện của header xác thực như biện pháp duy nhất; hãy thiết lập policy response rõ ràng.

## 5. `Vary` không thay thế kiểm soát cache nhạy cảm

`Vary` cho cache biết representation phụ thuộc vào request header nào, ví dụ:

```http
Vary: Accept-Encoding
```

Nếu response thay đổi theo `Accept-Language`, server có thể dùng `Vary: Accept-Language`. Nhưng `Vary: Cookie` hoặc `Vary: Authorization` không phải giải pháp mặc định để bảo vệ response nhạy cảm.

Lý do:

- Cache key có thể chứa nhiều giá trị biến thiên và dễ tạo lỗi cấu hình.
- Cookie có thể chứa nhiều thông tin; việc đưa toàn bộ cookie vào cache key có thể tạo cardinality rất lớn.
- Một CDN có thể có quy tắc riêng bỏ qua hoặc chỉ chọn một số cookie/header trong cache key.
- `Vary` chỉ phân biệt representation theo header; nó không thực hiện authorization.
- Cấu hình cache key có thể bị thay đổi độc lập với code ứng dụng.

Với response nhạy cảm, dùng `no-store`. Với nội dung cá nhân được phép cache trong private cache, dùng `private` và chỉ thêm `Vary` khi representation thực sự phụ thuộc vào header tương ứng. Nếu chủ động shared-cache nội dung theo người dùng, cần một thiết kế riêng được review bảo mật; không suy ra rằng thêm `Vary: Cookie` là đủ.

## 6. Áp dụng header nhất quán cho mọi response

Policy cache cần bao phủ cả response thành công và response lỗi. Các đường dễ bị bỏ sót gồm:

- Trang đăng nhập, đăng xuất và trang xác minh.
- Response `401`, `403`, `404` hoặc `500` có chứa dữ liệu theo phiên.
- API trả dữ liệu cá nhân hoặc báo cáo.
- Redirect có query token hoặc thông tin nhạy cảm.
- Response `304 Not Modified` khi dùng revalidation.
- Response được tạo bởi framework, reverse proxy, CDN hoặc middleware lỗi.

Không chỉ đặt `Cache-Control` ở một controller rồi giả định mọi response đều có header. Có thể dùng middleware hoặc policy tập trung cho nhóm route nhạy cảm, đồng thời kiểm tra header ở response thực tế sau khi qua gateway/CDN.

Ví dụ middleware theo nhóm route:

```javascript
function preventSensitiveCaching(req, res, next) {
  res.setHeader("Cache-Control", "private, no-store");
  next();
}

app.use("/api/account", authenticate, preventSensitiveCaching);
app.use("/api/billing", authenticate, preventSensitiveCaching);
```

Đây là ví dụ minh họa. Trong framework thực tế, bảo đảm middleware chạy cho mọi nhánh response, kể cả exception handler và response được tạo trước khi controller hoàn tất. Không áp dụng cùng policy một cách máy móc cho tài nguyên công khai hoặc file tĩnh có thể cache an toàn.

## 7. Cache sau đăng xuất và chuyển tài khoản

Đăng xuất không tự động xóa mọi bản sao dữ liệu đã lưu trong browser, service worker hoặc ứng dụng. Khi người dùng đăng xuất rồi người khác dùng cùng thiết bị, trang trước đó có thể còn trong lịch sử hoặc trạng thái giao diện.

Với dữ liệu nhạy cảm:

- Dùng `Cache-Control: no-store` cho response phù hợp.
- Khi đăng xuất, xóa state nhạy cảm trong bộ nhớ ứng dụng và các kho client do ứng dụng quản lý.
- Không lưu response riêng tư vào service worker Cache API hoặc cache tùy chỉnh.
- Khi chuyển tài khoản, làm mới dữ liệu dựa trên phiên mới; không tái sử dụng state của tài khoản trước.
- API phải kiểm tra phiên và quyền ở server; không dựa vào việc client đã xóa giao diện.

HTTP cache và back/forward cache (bfcache) là các cơ chế khác nhau. Hành vi bfcache có thể phụ thuộc browser và thay đổi theo thời gian; không dựa vào `no-store` như một bảo đảm duy nhất rằng mọi trạng thái trang sẽ bị xóa khỏi bộ nhớ trình duyệt. Nếu ứng dụng có trang nhạy cảm, kiểm thử luồng Back/Forward và làm sạch state phía client phù hợp.

## 8. Service worker và cache do ứng dụng quản lý

Service worker có thể lưu response vào Cache API theo logic riêng. `Cache-Control` vẫn quan trọng đối với HTTP cache, nhưng service worker có thể chủ động lưu response nếu code gọi `cache.put()` hoặc chiến lược caching cho phép. Do đó:

- Không đưa endpoint nhạy cảm vào precache hoặc runtime cache.
- Kiểm tra URL, method, status và response type trước khi lưu.
- Không lưu response có cookie/Authorization hoặc dữ liệu cá nhân vào cache dùng chung giữa các tài khoản.
- Khi đổi phiên hoặc đăng xuất, xóa cache ứng dụng có chứa dữ liệu theo phiên.
- Có test đảm bảo response `no-store` không bị service worker lưu theo logic tùy chỉnh.

Các lớp lưu trữ khác như localStorage, sessionStorage, IndexedDB, state management và cache trong native app cũng cần policy riêng. Không có HTTP response header nào tự động kiểm soát toàn bộ các kho này.

## 9. TLS, cookie và các header khác không thay thế Cache-Control

Một số cấu hình thường bị nhầm với cache policy:

| Cơ chế | Bảo vệ chính | Không thay thế |
| --- | --- | --- |
| HTTPS/TLS | Bảo vệ dữ liệu trên đường truyền và xác thực máy chủ theo TLS | Không ngăn browser hoặc CDN cache response |
| `HttpOnly` | Hạn chế JavaScript đọc cookie | Không ngăn cache lưu response body |
| `Secure` | Chỉ gửi cookie qua kênh an toàn theo quy tắc cookie | Không điều khiển HTTP cache |
| `SameSite` | Hạn chế gửi cookie trong một số ngữ cảnh cross-site | Không ngăn shared cache lưu nhầm response |
| CORS | Kiểm soát JavaScript cross-origin đọc response | Không phải authorization hoặc cache isolation |
| Authorization | Quyết định người gọi có được truy cập dữ liệu không | Không ngăn cache trả response cũ trước khi origin được gọi |

Các cơ chế này bổ sung cho nhau. Endpoint cần xác thực/authorization đúng, truyền dữ liệu qua TLS và khai báo cache policy phù hợp.

## 10. Ví dụ policy cho các loại response

| Loại response | Policy tham khảo | Lý do |
| --- | --- | --- |
| Hồ sơ tài khoản, dữ liệu thanh toán | `Cache-Control: no-store` | Không muốn HTTP cache lưu dữ liệu nhạy cảm |
| API riêng tư theo phiên | `Cache-Control: private, no-store` | Ngăn shared cache và private cache lưu response |
| Nội dung cá nhân ít nhạy cảm, chấp nhận cache ngắn trong browser | `Cache-Control: private, max-age=60` | Chỉ private cache có thể lưu trong thời gian ngắn |
| Nội dung cần lưu nhưng phải kiểm tra với origin trước khi dùng lại | `Cache-Control: private, no-cache` | Có thể lưu và yêu cầu revalidation |
| Tài nguyên tĩnh có version/hash trong URL | `Cache-Control: public, max-age=31536000, immutable` | Nội dung công khai không đổi theo phiên bản URL |
| Trang công khai có thể cache tại CDN | `Cache-Control: public, max-age=60, s-maxage=300` | Shared cache được phép lưu trong thời hạn đã thiết kế |

Các giá trị thời gian là ví dụ, cần điều chỉnh theo yêu cầu cập nhật và vận hành. Không dùng policy của tài nguyên công khai cho endpoint có dữ liệu cá nhân chỉ vì cả hai đều dùng method `GET`.

## 11. Kiểm thử Cache-Control

Kiểm thử cần xác minh header cuối cùng ở client và hành vi cache thực tế qua mọi tầng:

| Nhóm | Trường hợp | Kết quả mong đợi |
| --- | --- | --- |
| Sensitive response | Request hồ sơ/tài khoản | Có `no-store`; CDN và proxy không lưu |
| Shared cache | Hai người dùng khác nhau gọi cùng endpoint | Không thể nhận response của người còn lại |
| `private` | Response cá nhân được phép cache | Shared cache không lưu; private cache xử lý theo policy |
| `no-cache` | Response được lưu rồi request lại | Cache revalidate trước khi reuse |
| `max-age=0` | Response stale ngay sau khi nhận | Không bị hiểu nhầm là `no-store` |
| `s-maxage` | Response công khai qua CDN | Shared cache áp dụng TTL riêng theo cấu hình |
| `Set-Cookie` | Response có cookie và body nhạy cảm | Vẫn có cache directive rõ ràng; không dựa vào Set-Cookie |
| Error response | `401`, `403`, `404`, `500` | Header không bị mất ở nhánh lỗi |
| Conditional request | `ETag`, `If-None-Match`, `304` | Không trả representation đã lưu cho người sai quyền |
| Logout/account switch | Đăng xuất rồi đăng nhập tài khoản khác | Không tái sử dụng dữ liệu hoặc client cache của phiên trước |
| Service worker | Request nhạy cảm đi qua worker | Không bị lưu trong Cache API tùy chỉnh |
| CDN override | Cache rule theo path/cookie/query | Không có rule hạ cấp hoặc bỏ qua `no-store` |

Khi kiểm thử, dùng hai tài khoản/tenant có dữ liệu khác nhau và xác minh body, status, `Age`, `Via`, header CDN hoặc dấu hiệu cache hit/miss nếu hạ tầng cung cấp. Kiểm tra cả request đầu tiên và request sau khi cache đã có response. Không chỉ đọc header từ origin nếu CDN có thể sửa hoặc ghi đè chúng.

## 12. Danh sách rà soát khi triển khai

- Endpoint có dữ liệu cá nhân/nhạy cảm đã trả `Cache-Control: no-store` chưa?
- Response riêng tư có bị shared cache/CDN lưu hoặc tái sử dụng không?
- Có phân biệt rõ `no-store`, `private`, `no-cache` và `max-age` không?
- Có dùng `s-maxage` chỉ cho nội dung được phép shared-cache không?
- Có tránh dựa vào `Set-Cookie`, `Vary: Cookie`, HTTPS hoặc CORS như biện pháp cache isolation không?
- Header có được giữ nhất quán trên response thành công, lỗi, redirect và `304` không?
- CDN, reverse proxy và gateway có cache rule phù hợp với endpoint nhạy cảm không?
- Service worker và Cache API có tránh lưu response theo phiên không?
- Luồng logout, chuyển tài khoản và Back/Forward có được kiểm thử không?
- Có test với nhiều người dùng/tenant để phát hiện cache leakage không?
- Ứng dụng có tránh ghi dữ liệu nhạy cảm vào localStorage hoặc cache client không cần thiết không?

Cache-Control cho dữ liệu nhạy cảm là một phần của ranh giới bảo vệ dữ liệu giữa các người dùng và các tầng hạ tầng. Dùng `no-store` khi response không được lưu, `private` khi chỉ private cache được phép lưu và `no-cache` khi cần revalidation; đồng thời kiểm soát CDN, service worker và cache ứng dụng để response không bị tái sử dụng sai phạm vi.
