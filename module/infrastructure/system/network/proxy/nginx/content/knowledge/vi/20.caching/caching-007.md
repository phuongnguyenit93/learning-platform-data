# Phân biệt proxy_cache_bypass với proxy_no_cache

## 1. Vì sao cần phân biệt hai directive?

Nginx reverse proxy có thể lưu response từ upstream vào cache để phục vụ những request sau nhanh hơn và giảm tải backend. Nhưng có những request không nên đọc dữ liệu đã cache, chẳng hạn request yêu cầu nội dung mới nhất hoặc request mang thông tin xác thực. Cũng có những response không được phép lưu lại, chẳng hạn dữ liệu cá nhân hoặc nội dung phụ thuộc session.

Nginx cung cấp hai directive có tên gần giống nhau:

- `proxy_cache_bypass` quyết định **có bỏ qua việc đọc/lấy response từ cache cho request hiện tại hay không**.
- `proxy_no_cache` quyết định **có ngăn response nhận từ upstream được ghi vào cache hay không**.

Một directive kiểm soát đường đọc cache; directive còn lại kiểm soát đường ghi cache. Chúng giải quyết hai thời điểm khác nhau trong vòng đời request/response.

```mermaid
flowchart TD
    R["Request đến Nginx"]
    B{"proxy_cache_bypass<br/>có điều kiện đúng?"}
    H["Đọc cache theo cache key"]
    HIT{"Cache HIT?"}
    U["Gửi request tới upstream"]
    N{"proxy_no_cache<br/>có điều kiện đúng?"}
    S["Kiểm tra các quy tắc cache khác<br/>và lưu response nếu được phép"]
    D["Trả response cho client"]
    R --> B
    B -->|Có| U
    B -->|Không| H
    H --> HIT
    HIT -->|Có| D
    HIT -->|Không / MISS| U
    U --> N
    N -->|Có| D
    N -->|Không| S
    S --> D
```

Bài thuộc chương **Bộ nhớ đệm** của module **NETWORK_PROXY_NGINX**. Module thực hành Nginx làm web server và reverse proxy với virtual host, `location`, `upstream`, cân bằng tải và TLS/HTTPS; mở rộng sang cache, WebSocket, gRPC, kiểm soát truy cập, giới hạn lưu lượng, logging và chẩn đoán lỗi trước các backend.

**Mục tiêu học tập:**

- Giải thích đúng khác biệt giữa cache lookup/read và cache storage/write.
- Dự đoán hành vi của request khi chỉ bật một trong hai directive hoặc bật cả hai.
- Viết điều kiện bằng biến Nginx và `map` để bypass cache có kiểm soát.
- Tránh lưu response cá nhân hoặc response có credential vào shared cache.
- Kiểm tra kết quả bằng `$upstream_cache_status` và các request lặp lại.
- Chẩn đoán các trường hợp cache HIT, MISS, BYPASS và dữ liệu cũ.

## 2. Vị trí của hai directive trong vòng đời cache

Một request đi qua reverse proxy cache thường có các bước:

1. Nginx nhận request và tính cache key.
2. Nginx đánh giá điều kiện `proxy_cache_bypass`.
3. Nếu không bypass, Nginx tra cache key để tìm response có thể sử dụng.
4. Nếu có cache HIT hợp lệ, Nginx trả response từ cache.
5. Nếu bị bypass hoặc cache MISS/expired, Nginx gửi request tới upstream.
6. Khi nhận response, Nginx đánh giá điều kiện `proxy_no_cache`.
7. Nếu không bị cấm lưu và response vượt qua các quy tắc cache khác, Nginx ghi response vào cache.
8. Nginx trả response cho client.

`proxy_cache_bypass` được đánh giá trước khi sử dụng response trong cache. `proxy_no_cache` được đánh giá khi quyết định có lưu response nhận được hay không. Vì vậy `no_cache` không thể buộc Nginx đi tới upstream nếu request đã được phục vụ bằng cache HIT.

### Hai câu hỏi cần tự hỏi

- **Có được đọc dữ liệu đang cache không?** Nếu không, dùng `proxy_cache_bypass`.
- **Có được lưu response vừa lấy từ upstream không?** Nếu không, dùng `proxy_no_cache`.

Đừng chọn directive chỉ dựa vào tên có chữ “cache”. Hãy xác định hành vi cần ngăn là đọc hay ghi.

## 3. Bảng so sánh hành vi

Giả sử location đã bật `proxy_cache` và các điều kiện của hai directive được đánh giá độc lập:

| `proxy_cache_bypass` | `proxy_no_cache` | Hành vi |
| --- | --- | --- |
| Không kích hoạt | Không kích hoạt | Nginx có thể đọc cache; nếu cần lấy upstream, response có thể được lưu nếu đủ điều kiện |
| Kích hoạt | Không kích hoạt | Bỏ qua cache lookup, lấy response từ upstream; response vẫn có thể được lưu |
| Không kích hoạt | Kích hoạt | Nginx vẫn có thể trả cache HIT; nếu phải lấy upstream, response mới không được lưu |
| Kích hoạt | Kích hoạt | Bỏ qua cache lookup và không lưu response lấy từ upstream |

Đây là điểm cốt lõi của bài:

**`proxy_cache_bypass` không đồng nghĩa với `proxy_no_cache`.** Nếu chỉ bypass, response từ upstream vẫn có thể cập nhật/populate cache. Nếu chỉ no-cache, Nginx vẫn có thể trả response đã có trong cache.

### Ví dụ theo từng trường hợp

**Chỉ bypass:** một request có header yêu cầu bỏ qua cache. Nginx đi tới upstream để lấy response mới. Nếu không có điều kiện `proxy_no_cache` và response đủ điều kiện cache, response mới vẫn có thể được lưu. Request sau đó có thể nhận response vừa lưu.

**Chỉ no-cache:** một request có điều kiện cấm lưu response. Nếu cache key đã có response hợp lệ, Nginx vẫn có thể trả response đó mà không gọi upstream. Nếu cache MISS và phải gọi upstream, response mới sẽ không được ghi vào cache.

**Dùng cả hai:** request đi tới upstream và response của request đó không được lưu. Đây thường là lựa chọn phù hợp cho request mang session/cookie/Authorization hoặc yêu cầu không dùng shared cache.

## 4. Điều kiện của directive được đánh giá thế nào?

Cả `proxy_cache_bypass` và `proxy_no_cache` nhận một hoặc nhiều tham số. Các tham số có thể là chuỗi hoặc biến Nginx.

Nếu **ít nhất một** tham số không rỗng và khác chuỗi `0`, điều kiện được xem là đúng:

- `""`: không kích hoạt.
- `0`: không kích hoạt.
- `1`: kích hoạt.
- `no-cache`: kích hoạt.
- Một biến rỗng: không kích hoạt.
- Một biến có giá trị khác rỗng và khác `0`: kích hoạt.

Ví dụ:

```nginx
proxy_cache_bypass $http_cache_control;
proxy_no_cache $http_cache_control;
```

Nếu request có header `Cache-Control` không rỗng, cả hai điều kiện sẽ kích hoạt. Cách viết này khá rộng: nó bypass với mọi giá trị Cache-Control, kể cả một directive có thể không cần bypass. Trong thực tế, nên dùng `map` để chỉ kích hoạt với những directive mà chính sách cache của hệ thống quan tâm.

### Phân biệt giá trị biến với biểu thức điều kiện

Hai directive không nhận cú pháp `if (...)`. Thông thường ta tạo biến Boolean bằng `map` ở `http` context rồi truyền biến đó vào directive.

Ví dụ:

```nginx
map $http_cache_control $skip_cache {
    default 0;
    ~*no-cache 1;
}
```

Trong location:

```nginx
proxy_cache_bypass $skip_cache;
proxy_no_cache $skip_cache;
```

`map` trả `0` khi không khớp và `1` khi khớp. Cách này giúp điều kiện dễ đọc, tái sử dụng và tránh dùng `if` chỉ để điều khiển cache.

## 5. proxy_cache_bypass: không lấy response từ cache

Directive `proxy_cache_bypass` chỉ định những điều kiện khiến Nginx không lấy response từ cache cho request hiện tại.

Cú pháp:

```nginx
proxy_cache_bypass string ...;
```

Directive này có thể được khai báo trong `http`, `server` hoặc `location`.

Ví dụ bypass khi client gửi header tùy chỉnh:

```nginx
location /catalog/ {
    proxy_cache catalog_cache;
    proxy_cache_bypass $http_x_skip_cache;

    proxy_pass http://catalog_backend;
}
```

Request:

```bash
curl -i http://example.test/catalog/items
curl -i -H "X-Skip-Cache: 1" http://example.test/catalog/items
```

Request thứ hai có `$http_x_skip_cache` bằng `1` nên không sử dụng cache. Nginx lấy response từ upstream.

**Nhưng response lấy từ upstream vẫn có thể được lưu.** Nếu không muốn response của request bypass trở thành cache entry, cần thêm `proxy_no_cache` với điều kiện tương ứng.

### Bypass không xóa cache entry

`proxy_cache_bypass` không phải lệnh purge/invalidate cache. Nó không xóa file cache và không làm mất cache entry đã tồn tại. Nó chỉ khiến request hiện tại không lấy response từ cache.

Ví dụ:

1. Cache đang chứa phiên bản A.
2. Một request bypass đi tới upstream và nhận phiên bản B.
3. Nếu response B được phép cache, nó có thể được lưu theo key đó.
4. Nếu response B không được lưu, cache cũ A vẫn có thể còn đó.
5. Request tiếp theo không bypass có thể lại nhận A nếu entry cũ vẫn hợp lệ.

Nếu mục tiêu là xóa hoặc làm mất hiệu lực một cache key, cần cơ chế purge/invalidation phù hợp với phiên bản/edition/module hoặc chiến lược cache key/versioning của hệ thống. Không dùng `proxy_cache_bypass` với kỳ vọng nó xóa dữ liệu cũ.

## 6. proxy_no_cache: không lưu response vào cache

Directive `proxy_no_cache` chỉ định điều kiện khiến Nginx không lưu response nhận được từ upstream vào cache.

Cú pháp:

```nginx
proxy_no_cache string ...;
```

Directive này cũng có thể khai báo trong `http`, `server` hoặc `location`.

Ví dụ cấm lưu response khi upstream đánh dấu response là riêng tư:

```nginx
location /profile/ {
    proxy_cache app_cache;
    proxy_no_cache $upstream_http_x_private;

    proxy_pass http://app_backend;
}
```

Nếu upstream trả `X-Private: 1`, biến `$upstream_http_x_private` có giá trị khác rỗng/0 nên Nginx không lưu response này.

Tuy nhiên, điều kiện này chỉ được biết sau khi Nginx đã gọi upstream. Nếu cache đã có response hợp lệ cho key đó và request không bypass, Nginx có thể trả cache HIT mà không gọi upstream để nhìn thấy `X-Private`. Do đó, không thể dùng riêng header response để bảo vệ một URL đã có shared cache entry nếu request cần được loại khỏi cache ngay từ đầu.

### Không lưu khác với không đọc

`proxy_no_cache` không ngăn Nginx đọc cache. Nó cũng không tự xóa cache entry cũ. Nếu cần bảo vệ dữ liệu theo người dùng, hãy quyết định bypass dựa trên thuộc tính request có thể kiểm tra trước khi cache lookup, rồi đồng thời cấm lưu response của request đó.

## 7. Khi nào nên dùng riêng, khi nào nên dùng cả hai?

| Tình huống | Bypass | No-cache | Lý do |
| --- | --- | --- | --- |
| Client yêu cầu refresh từ origin, nhưng response mới vẫn được phép làm cache | Có | Không | Đọc origin, sau đó có thể lưu phiên bản mới |
| Request có session cookie hoặc Authorization | Có | Có | Không đọc shared cache và không lưu response gắn với danh tính |
| Response upstream được đánh dấu riêng tư sau khi gọi origin, còn request không thể có cache HIT từ trước | Không nhất thiết | Có | Ngăn lưu response sau khi nhận |
| Endpoint cá nhân luôn cần lấy dữ liệu theo user | Có | Có | Bảo vệ cả cache lookup và cache storage |
| Nội dung public bình thường, có thể cache | Không | Không | Dùng cache theo TTL và cache policy thông thường |
| Một request cần bỏ qua cache nhưng vẫn muốn cập nhật entry public | Có | Không | Chỉ dùng khi response thực sự public và việc ghi cache đã được cân nhắc |

### Quy tắc an toàn cho nội dung cá nhân

Nếu response phụ thuộc vào cookie, session, token hoặc danh tính người dùng, đừng đưa response đó vào shared cache chung. Cách phổ biến:

```nginx
proxy_cache_bypass $http_authorization $cookie_session;
proxy_no_cache     $http_authorization $cookie_session;
```

Cấu hình này dùng giá trị của Authorization header và cookie có tên `session` để kích hoạt cả hai điều kiện. Nếu ứng dụng dùng tên cookie khác, thay biến `$cookie_session` tương ứng. Nó giả định mọi request có Authorization/session đều phải đi tới origin và không được lưu vào shared cache.

Tại application, nên gửi `Cache-Control: private` hoặc `Cache-Control: no-store` cho response cá nhân tùy yêu cầu. Nginx mặc định tôn trọng các chỉ thị cache trong response như `private`, `no-cache`, `no-store`, cũng như một số header điều khiển cache khác. Các directive bypass/no-cache là lớp policy bổ sung ở reverse proxy; chúng không thay thế cache semantics đúng từ origin.

## 8. Kết hợp map để xử lý request cache-control và credential

Một cấu hình thực tế có thể nhận biết:

- Client gửi `Cache-Control: no-cache`, `no-store` hoặc `max-age=0`.
- Client cũ gửi `Pragma: no-cache`.
- Request mang `Authorization`.
- Request có session cookie.

Đặt các `map` trong `http` context:

```nginx
map $http_cache_control $skip_cache_control {
    default 0;
    ~*no-cache 1;
    ~*no-store 1;
    ~*max-age=0 1;
}

map $http_pragma $skip_cache_pragma {
    default 0;
    ~*no-cache 1;
}

map $http_authorization $skip_cache_authorization {
    default 1;
    ""      0;
}

map $cookie_session $skip_cache_session {
    default 1;
    ""      0;
}
```

Sau đó, trong location đã bật cache:

```nginx
location /content/ {
    proxy_cache public_cache;

    proxy_cache_bypass
        $skip_cache_control
        $skip_cache_pragma
        $skip_cache_authorization
        $skip_cache_session;

    proxy_no_cache
        $skip_cache_control
        $skip_cache_pragma
        $skip_cache_authorization
        $skip_cache_session;

    proxy_pass http://content_backend;
}
```

Nginx đánh giá các tham số của mỗi directive. Chỉ cần một biến có giá trị `1` thì điều kiện tương ứng kích hoạt.

### Vì sao dùng map thay vì viết trực tiếp header?

Nếu viết:

```nginx
proxy_cache_bypass $http_cache_control;
proxy_no_cache $http_cache_control;
```

mọi request có bất kỳ Cache-Control header nào cũng bypass và không lưu, kể cả `max-age=600` hoặc directive không cần bỏ cache theo policy. `map` chỉ đánh dấu những giá trị cụ thể mà hệ thống muốn xử lý.

Regex trong ví dụ là minh họa chính sách đơn giản; ứng dụng có thể cần parser Cache-Control đầy đủ nếu xử lý nhiều directive, quoted value hoặc quy tắc phức tạp. Không xem regex đơn giản là một bộ phân tích hoàn chỉnh RFC.

### Cẩn trọng với cookie

`$cookie_session` là biến Nginx tương ứng cookie có tên `session`. Nếu ứng dụng dùng `sid`, `session_id` hoặc cookie xác thực khác, phải thay bằng đúng tên. Đừng bypass cache dựa trên mọi cookie một cách máy móc nếu site có cookie phân tích/tuỳ chọn không làm response cá nhân; hãy chọn credential cookie thực sự và kiểm thử các route.

Với nội dung cá nhân, bảo vệ cache ở cả hai chiều quan trọng hơn việc tối ưu một vài cache HIT.

## 9. Cache zone, cache key và nơi đặt directive

Hai directive bypass/no-cache chỉ có tác dụng trong luồng proxy cache đã được cấu hình. Cần khai báo cache zone bằng `proxy_cache_path` ở `http` context và bật zone đó trong `location` bằng `proxy_cache`.

```nginx
http {
    proxy_cache_path /var/cache/nginx/public
        levels=1:2
        keys_zone=public_cache:10m
        max_size=1g
        inactive=60m
        use_temp_path=off;

    server {
        listen 8080;
        location /public/ {
            proxy_cache public_cache;
            proxy_cache_valid 200 10m;
            proxy_pass http://content_backend;
        }
    }
}
```

- `proxy_cache_path` khai báo vùng lưu cache trên đĩa và vùng metadata dùng chung trong bộ nhớ.
- `keys_zone=public_cache:10m` đặt tên zone và dung lượng metadata.
- `max_size=1g` giới hạn kích thước cache trên đĩa; cache manager có thể xóa entry ít được dùng để đưa kích thước về giới hạn.
- `inactive=60m` loại bỏ entry không được truy cập trong khoảng thời gian đó, bất kể entry còn fresh theo TTL hay không.
- `proxy_cache public_cache` bật cache zone cho location.
- `proxy_cache_valid 200 10m` đặt TTL 10 phút cho response status 200 nếu response header/cache policy không chỉ định cách xử lý khác.

Thư mục cache phải tồn tại hoặc được Nginx có quyền tạo theo cấu hình/package; user chạy worker phải có quyền đọc/ghi phù hợp. Kiểm tra owner/permission trước khi reload.

### Cache key quyết định response nào được xem là cùng một đối tượng

Mặc định Nginx dùng cache key tương đương:

```nginx
proxy_cache_key $scheme$proxy_host$request_uri;
```

Cache key thường gồm scheme, tên upstream proxy host và URI đầy đủ gồm query string. Hai request có cùng key có thể dùng chung cache entry.

**Cookie và Authorization không tự động trở thành một phần của cache key mặc định.** Nếu response phụ thuộc vào user nhưng cache key không phân biệt user, có nguy cơ trả dữ liệu của người này cho người khác nếu response bị lưu vào shared cache.

Không giải quyết vấn đề này bằng cách thêm mọi cookie hoặc token vào cache key một cách tùy tiện. Token có thể làm tăng số lượng cache entry, lưu dấu vết thông tin nhạy cảm trong metadata/key và tạo khó khăn vận hành. Với response cá nhân, thường nên bypass cache và cấm lưu bằng hai directive, đồng thời để origin gửi Cache-Control phù hợp.

## 10. Các quy tắc cache khác vẫn được áp dụng

`proxy_no_cache` không phải điều kiện duy nhất quyết định response có được lưu hay không. Nginx còn xem xét các header điều khiển cache từ upstream và các directive liên quan.

Theo mặc định, Nginx không cache response có những điều kiện như:

- Response chứa `Set-Cookie`.
- `Vary: *`.
- `Cache-Control: private`.
- `Cache-Control: no-cache`.
- `Cache-Control: no-store`.
- `X-Accel-Expires`, `Expires` hoặc `Cache-Control` xác định thời hạn/khả năng cache theo semantics của chúng.

Một số header có thể được bỏ qua bằng `proxy_ignore_headers`. Đây là thao tác thay đổi cách Nginx tôn trọng cache policy của upstream; không nên thêm `proxy_ignore_headers Cache-Control Set-Cookie Vary;` chỉ để tăng HIT ratio. Bỏ qua các header này có thể khiến dữ liệu riêng tư hoặc dữ liệu không được phép cache bị lưu lại.

### `proxy_cache_bypass` không thay thế Cache-Control của origin

Origin nên tự mô tả khả năng cache của response:

- Nội dung public có thể cache: dùng TTL phù hợp, ví dụ `Cache-Control: public, max-age=60` nếu đúng với ứng dụng.
- Nội dung cá nhân/private: dùng `Cache-Control: private` hoặc `no-store` theo yêu cầu.
- Nội dung phải kiểm tra lại trước khi dùng: dùng `no-cache` hoặc validator phù hợp như ETag/Last-Modified.

Nginx có thể bổ sung policy bằng `proxy_cache_bypass` và `proxy_no_cache`, nhưng ứng dụng vẫn phải phát header phản ánh đúng bản chất dữ liệu.

### Phân biệt HTTP no-cache, no-store và directive proxy_no_cache

Tên gọi khá giống nhau nhưng không cùng một khái niệm:

| Thành phần | Ý nghĩa |
| --- | --- |
| Request `Cache-Control: no-cache` | Client yêu cầu cache không dùng response cũ nếu chưa kiểm tra lại với origin |
| Request `Cache-Control: no-store` | Client yêu cầu cache không lưu request/response theo semantics HTTP caching |
| Response `Cache-Control: private` | Response dành cho cache riêng của một user, không dành cho shared cache |
| Response `Cache-Control: no-store` | Cache không được lưu response |
| Nginx `proxy_no_cache` | Điều kiện cấu hình để Nginx không lưu response upstream vào proxy cache |
| Nginx `proxy_cache_bypass` | Điều kiện cấu hình để Nginx không lấy response từ proxy cache |

HTTP `no-cache` không có nghĩa “không được lưu trong mọi trường hợp”; nó thường yêu cầu revalidation trước khi reuse. Ngược lại, `no-store` yêu cầu không lưu. Directive Nginx `proxy_no_cache` là điều kiện trong cấu hình Nginx, không phải cách viết khác của HTTP Cache-Control.

## 11. Quan sát cache bằng biến `$upstream_cache_status`

Để biết Nginx trả response từ cache hay gọi upstream, có thể thêm header chẩn đoán:

```nginx
add_header X-Cache-Status $upstream_cache_status always;
```

Các giá trị thường gặp:

| Giá trị | Ý nghĩa |
| --- | --- |
| `MISS` | Không tìm thấy cache entry phù hợp; Nginx phải lấy upstream |
| `HIT` | Response được phục vụ từ cache |
| `BYPASS` | Request bị bỏ qua cache do điều kiện bypass |
| `EXPIRED` | Cache entry đã hết hạn; Nginx lấy response mới từ upstream |
| `STALE` | Nginx dùng response cũ theo cấu hình stale phù hợp |
| `UPDATING` | Response cũ được trả trong lúc một request khác cập nhật cache |
| `REVALIDATED` | Entry được xác nhận lại với upstream và tiếp tục sử dụng |

Không phải mọi request đều trả một giá trị giống nhau; status phụ thuộc trạng thái cache và các directive đang bật. Header chẩn đoán hữu ích trong lab nhưng có thể tiết lộ trạng thái nội bộ của cache. Trong production, chỉ expose cho môi trường/đối tượng cần quan sát hoặc loại bỏ sau khi xác minh.

`X-Cache-Status` không phải header bắt buộc của HTTP caching. Đây là header do cấu hình Nginx thêm để hỗ trợ chẩn đoán.

## 12. Lab: kiểm chứng khác biệt bằng cache hit và origin counter

Lab dùng một origin Node.js trả số thứ tự request để thấy khi nào Nginx gọi upstream. Một cache key duy nhất được dùng cho request anonymous và request có credential để chứng minh vì sao phải bypass **và** không lưu response cá nhân.

> Lab cố ý làm origin trả response có thể cache để quan sát tác dụng của hai directive. Không dùng cách phát response public như vậy cho dữ liệu cá nhân trong production. Ứng dụng thực tế cần gửi Cache-Control `private`/`no-store` cho dữ liệu nhạy cảm.

### Bước 1 — tạo origin server

Tạo file `origin.js`:

```javascript
const http = require("node:http");

let requestCount = 0;

http.createServer((req, res) => {
  requestCount += 1;

  const cookie = req.headers.cookie || "";
  const hasSession = /(?:^|;\s*)session=/.test(cookie);
  const viewer = req.headers.authorization
    ? "authenticated-user"
    : hasSession
      ? "session-user"
      : "anonymous";

  res.writeHead(200, {
    "Content-Type": "text/plain; charset=utf-8",
    "X-Origin-Request": String(requestCount)
  });

  res.end(
    "origin-request=" + requestCount + "\n" +
    "viewer=" + viewer + "\n" +
    "path=" + req.url + "\n"
  );
}).listen(9200, "127.0.0.1", () => {
  console.log("Cache lab origin listening on 127.0.0.1:9200");
});
```

Origin không log hoặc trả lại giá trị cookie/token. Nó chỉ phản ánh nhóm viewer để người học thấy response được tạo theo request nào.

Chạy:

```bash
node origin.js
```

### Bước 2 — chuẩn bị cache directory

Ví dụ trên Linux:

```bash
sudo mkdir -p /var/cache/nginx/cache-lab
sudo chown -R www-data:www-data /var/cache/nginx/cache-lab
```

User worker Nginx có thể khác `www-data` tùy bản phân phối. Kiểm tra directive `user` và quyền thư mục trước khi dùng. Nếu Nginx chạy trong container, dùng volume/path phù hợp với container.

### Bước 3 — cấu hình Nginx

Đặt các khối `map` và `proxy_cache_path` trong `http` context. Thêm server vào file site được include:

```nginx
http {
    proxy_cache_path /var/cache/nginx/cache-lab
        keys_zone=cache_lab:10m
        max_size=100m
        inactive=10m
        use_temp_path=off;

    map $http_cache_control $skip_cache_control {
        default 0;
        ~*no-cache 1;
        ~*no-store 1;
        ~*max-age=0 1;
    }

    map $http_pragma $skip_cache_pragma {
        default 0;
        ~*no-cache 1;
    }

    map $http_authorization $skip_cache_authorization {
        default 1;
        "" 0;
    }

    map $cookie_session $skip_cache_session {
        default 1;
        "" 0;
    }

    upstream cache_lab_origin {
        server 127.0.0.1:9200;
    }

    server {
        listen 127.0.0.1:8088;
        server_name localhost;

        location / {
            proxy_pass http://cache_lab_origin;

            proxy_cache cache_lab;
            proxy_cache_key "$scheme$proxy_host$request_uri";
            proxy_cache_valid 200 30s;

            proxy_cache_bypass
                $skip_cache_control
                $skip_cache_pragma
                $skip_cache_authorization
                $skip_cache_session;

            proxy_no_cache
                $skip_cache_control
                $skip_cache_pragma
                $skip_cache_authorization
                $skip_cache_session;

            add_header X-Cache-Status $upstream_cache_status always;
        }
    }
}
```

Nếu file cấu hình chính đã có `http {}`, không tạo khối `http` thứ hai; chỉ thêm các directive đúng context vào khối hiện tại. Không include `mime.types` hoặc tạo upstream trùng tên nếu đã tồn tại trong lab khác. Listener `127.0.0.1:8088` chỉ dành cho máy local.

### Bước 4 — kiểm tra cấu hình và reload

```bash
sudo nginx -t
sudo nginx -T
sudo systemctl reload nginx
```

Chỉ reload khi `nginx -t` thành công. Đảm bảo origin Node.js đang nghe port 9200 và Nginx có thể kết nối tới địa chỉ đó.

### Bước 5 — kiểm tra MISS và HIT

Gửi request anonymous hai lần:

```bash
curl -i http://127.0.0.1:8088/demo
curl -i http://127.0.0.1:8088/demo
```

Kết quả mong đợi:

- Request đầu có `X-Cache-Status: MISS`, body có `origin-request=1`.
- Request thứ hai có `X-Cache-Status: HIT`, body vẫn có `origin-request=1`.
- Origin terminal chỉ tăng counter một lần cho hai request này.

### Bước 6 — kiểm tra bypass và no-cache cùng hoạt động

Gửi request yêu cầu bỏ qua cache:

```bash
curl -i -H "Cache-Control: no-cache" http://127.0.0.1:8088/demo
curl -i http://127.0.0.1:8088/demo
```

Kết quả mong đợi:

- Request có `Cache-Control: no-cache` trả `X-Cache-Status: BYPASS` và origin counter tăng.
- Request anonymous tiếp theo vẫn có thể trả `HIT` với nội dung cache cũ (`origin-request=1`), vì response của request bypass không được lưu và cache entry cũ chưa bị purge.

Điểm quan sát này chứng minh `proxy_cache_bypass` không xóa cache entry cũ, còn `proxy_no_cache` ngăn response mới của request đó ghi đè cache.

### Bước 7 — kiểm tra credential không đọc và không ghi shared cache

Gửi request có session cookie:

```bash
curl -i -H "Cookie: session=alice" http://127.0.0.1:8088/demo
curl -i http://127.0.0.1:8088/demo
```

Request có session phải là `BYPASS` và body cho biết `viewer=session-user`. Request anonymous kế tiếp vẫn nhận cache HIT cũ, không nhận response session-user.

Thử tương tự với Authorization:

```bash
curl -i -H "Authorization: Bearer lab-token" http://127.0.0.1:8088/demo
```

Request có Authorization phải bypass cache và response không được lưu. Token chỉ là chuỗi giả dùng trong lab; không dùng token thật trong terminal history hoặc tài liệu.

### Bước 8 — kiểm tra điều kiện Pragma và no-store

```bash
curl -i -H "Pragma: no-cache" http://127.0.0.1:8088/demo
curl -i -H "Cache-Control: no-store" http://127.0.0.1:8088/demo
curl -i -H "Cache-Control: max-age=0" http://127.0.0.1:8088/demo
```

Mỗi request phải kích hoạt map tương ứng, có trạng thái BYPASS và response không được ghi vào cache do cả hai directive cùng dùng điều kiện.

### Bước 9 — thử riêng `proxy_cache_bypass`

Trong môi trường lab, tạm bỏ khối `proxy_no_cache` khỏi location, giữ nguyên `proxy_cache_bypass`, rồi kiểm tra cấu hình và reload. Làm mới cache bằng cách chờ TTL hết hoặc dùng cache directory riêng cho lần thử:

```bash
curl -i http://127.0.0.1:8088/bypass-only
curl -i -H "Cache-Control: no-cache" http://127.0.0.1:8088/bypass-only
curl -i http://127.0.0.1:8088/bypass-only
```

Request thứ hai phải đi tới origin. Vì không có `proxy_no_cache`, response origin mới có thể được lưu; request thứ ba có thể HIT nội dung mới. Khôi phục `proxy_no_cache` sau phép thử.

### Bước 10 — thử riêng `proxy_no_cache`

Giữ `proxy_no_cache` nhưng tạm bỏ khối `proxy_cache_bypass`, kiểm tra cấu hình và reload. Tạo cache HIT trước rồi gửi request có Cache-Control:

```bash
curl -i http://127.0.0.1:8088/no-cache-only
curl -i -H "Cache-Control: no-cache" http://127.0.0.1:8088/no-cache-only
```

Request thứ hai vẫn có thể HIT cache cũ và origin counter không tăng, vì `proxy_no_cache` không ngăn đọc cache. Nếu cache MISS và request phải gọi origin, response mới sẽ không được lưu. Khôi phục cả hai directive sau phép thử.

**Kết thúc lab:** dừng origin Node.js, bỏ site thử nghiệm nếu không còn dùng, xóa cache directory sau khi Nginx ngừng sử dụng nó và chạy `nginx -t` sau khi hoàn nguyên. Không để endpoint lab public trên máy production.

## 13. Chẩn đoán lỗi khi bypass hoặc no-cache không hoạt động như mong đợi

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra và xử lý |
| --- | --- | --- |
| Request có header nhưng vẫn trả HIT | `proxy_cache_bypass` chưa được khai báo, map không match hoặc directive nằm sai location | Kiểm tra `nginx -T`, map output và request có đi qua location đó không |
| Request bypass gọi origin nhưng response vẫn xuất hiện trong cache | Chỉ cấu hình `proxy_cache_bypass`, chưa có `proxy_no_cache` tương ứng | Ghép cùng điều kiện vào `proxy_no_cache` nếu response không được lưu |
| Request có `proxy_no_cache` vẫn trả dữ liệu cũ | `proxy_no_cache` chỉ chặn ghi, không chặn cache lookup | Thêm `proxy_cache_bypass` cho request cần đi tới origin |
| Response cá nhân bị trả nhầm giữa user | Shared cache key không phân biệt user và response cá nhân đã được lưu | Bypass theo credential/session và đồng thời không lưu response; đặt Cache-Control private/no-store ở origin |
| Cache luôn MISS | Response không đủ điều kiện cache, status không có TTL, key thay đổi hoặc cache directory/zone lỗi | Kiểm tra cache status, `proxy_cache_valid`, response headers, cache key và error log |
| Request `Cache-Control: no-cache` vẫn HIT | Nginx không tự biến mọi request Cache-Control thành điều kiện bypass | Map request header sang biến và dùng `proxy_cache_bypass` theo policy |
| Response có Set-Cookie vẫn được cache | Header bị bỏ qua bằng `proxy_ignore_headers` hoặc cấu hình cache không đúng | Bỏ ignore không cần thiết; kiểm tra upstream response và policy cache |
| Bypass request không làm mất entry cũ | Bypass không phải purge/invalidation | Dùng cơ chế purge/versioned key phù hợp hoặc chờ TTL/inactive policy |
| `X-Cache-Status` không xuất hiện | Header chưa thêm ở response path, bị ẩn hoặc kế thừa `add_header` thay đổi | Kiểm tra response thực tế và các location khai báo `add_header` riêng |
| Map không nhận ra cookie session | Cookie thực tế có tên khác hoặc không được gửi tới endpoint | Kiểm tra tên cookie và dùng đúng biến `$cookie_<name>` |

### Trình tự khoanh vùng

1. Xác nhận location thực sự có `proxy_cache` và dùng đúng cache zone.
2. Kiểm tra cache key và `$upstream_cache_status`.
3. Xác nhận điều kiện bypass được đánh giá trước cache lookup.
4. Xác nhận điều kiện no-cache được đánh giá trên response nhận từ upstream.
5. Kiểm tra header request, cookie và map output; lưu ý biến rỗng hoặc giá trị `0` không kích hoạt directive.
6. Kiểm tra `Cache-Control`, `Set-Cookie`, `Vary` và các `proxy_ignore_headers` ở response path.
7. Chạy `nginx -t`, reload rồi lặp lại cùng một request để so sánh kết quả.

Đừng kết luận chỉ từ body response. Hãy so sánh cả `X-Cache-Status`, `X-Origin-Request`, log origin và cache key để biết Nginx đã đọc cache, gọi upstream hay ghi response mới.

## 14. Bài tập tự kiểm tra và đáp án gợi ý

**Bài 1.** `proxy_cache_bypass` và `proxy_no_cache` khác nhau ở bước nào của vòng đời cache?

*Gợi ý:* Bypass kiểm soát việc đọc/lấy response từ cache; no-cache kiểm soát việc lưu response nhận từ upstream.

**Bài 2.** Một request kích hoạt bypass nhưng không kích hoạt no-cache. Nginx có thể làm gì với response lấy từ origin?

*Gợi ý:* Vẫn có thể lưu response nếu response và cache policy cho phép.

**Bài 3.** Một request kích hoạt no-cache nhưng không bypass. Nếu cache đã có entry HIT, Nginx có thể trả entry đó không?

*Gợi ý:* Có. No-cache không ngăn cache lookup; nó chỉ chặn lưu response nếu phải gọi upstream.

**Bài 4.** Vì sao request mang session cookie thường cần cả hai directive?

*Gợi ý:* Bypass để không đọc response của user khác từ shared cache; no-cache để response cá nhân không bị ghi vào shared cache.

**Bài 5.** Điều kiện directive nhận giá trị `0` thì có kích hoạt không?

*Gợi ý:* Không. Điều kiện kích hoạt khi ít nhất một tham số không rỗng và khác chuỗi `0`.

**Bài 6.** `proxy_cache_bypass` có xóa cache entry cũ không?

*Gợi ý:* Không. Nó chỉ bỏ qua việc đọc cache cho request hiện tại; purge/invalidation là cơ chế riêng.

**Bài 7.** Upstream trả `X-Private: 1`, Nginx dùng `proxy_no_cache $upstream_http_x_private`. Vì sao vẫn cần bypass theo request trong một số trường hợp?

*Gợi ý:* Header response chỉ có sau khi gọi upstream. Cache HIT có thể được trả trước khi Nginx nhận được header đó.

**Bài 8.** Tại sao cache key mặc định không đủ an toàn cho response cá nhân phụ thuộc cookie?

*Gợi ý:* Cookie không tự động là một phần của cache key mặc định; nhiều user có thể dùng chung một key nếu URL giống nhau.

**Bài 9.** Request gửi `Cache-Control: no-cache` nhưng vẫn nhận HIT. Cần kiểm tra gì?

*Gợi ý:* Xác nhận map/header condition và `proxy_cache_bypass`; không giả định Nginx tự bypass mọi request chỉ vì có Cache-Control.

**Bài 10.** Vì sao không nên bỏ qua `Cache-Control`, `Set-Cookie` và `Vary` bằng `proxy_ignore_headers` chỉ để tăng cache hit ratio?

*Gợi ý:* Có thể khiến response private, response mang cookie hoặc response không dùng chung được bị cache, tạo rò rỉ dữ liệu hoặc sai representation.

**Bài 11.** Khi nào chỉ dùng `proxy_no_cache` là đủ?

*Gợi ý:* Khi request vẫn được phép đọc cache và ta chỉ cần ngăn response vừa lấy từ upstream được lưu. Phải chắc rằng cache HIT trước đó không thể trả dữ liệu sai.

**Bài 12.** Lab cho thấy request bypass nhận `origin-request=2`, nhưng request anonymous tiếp theo lại nhận `origin-request=1`. Giải thích.

*Gợi ý:* Request bypass gọi origin nhưng no-cache ngăn lưu response mới; cache entry cũ chưa bị purge nên request anonymous tiếp theo vẫn HIT entry cũ.

## 15. Checklist triển khai và kết luận

- [ ] Xác nhận location đã bật đúng `proxy_cache` và tham chiếu đúng cache zone.
- [ ] Xác định rõ request nào được đọc cache và response nào được lưu.
- [ ] Dùng `proxy_cache_bypass` cho request không được phép dùng cache entry hiện có.
- [ ] Dùng `proxy_no_cache` cho response lấy từ upstream không được phép ghi vào cache.
- [ ] Ghép cả hai điều kiện cho request có Authorization, session cookie hoặc dữ liệu cá nhân.
- [ ] Đặt Cache-Control đúng ở origin: `public` cho nội dung chia sẻ được; `private`/`no-store` cho dữ liệu cá nhân theo yêu cầu.
- [ ] Kiểm tra cache key; không giả định cookie hoặc Authorization đã được đưa vào key mặc định.
- [ ] Dùng `map` trong `http` context để xây điều kiện rõ ràng; kiểm tra biến rỗng và giá trị `0`.
- [ ] Không dùng `proxy_ignore_headers` để bỏ qua cache policy của upstream nếu chưa đánh giá đầy đủ tác động.
- [ ] Không nhầm bypass với purge/invalidation; xác định riêng cách xóa hoặc version cache entry.
- [ ] Quan sát `$upstream_cache_status`, log origin và response header khi kiểm thử.
- [ ] Kiểm tra cache directory, worker permissions, TTL và giới hạn kích thước.
- [ ] Chạy `nginx -t` trước reload; thử cả request bình thường, bypass, credential và cache HIT.

**Kết luận:** `proxy_cache_bypass` kiểm soát việc Nginx có được lấy response từ cache cho request hiện tại hay không; `proxy_no_cache` kiểm soát việc response nhận từ upstream có được lưu vào cache hay không. Chỉ bypass vẫn có thể ghi response mới; chỉ no-cache vẫn có thể trả cache HIT đã tồn tại. Khi request mang credential hoặc response phụ thuộc người dùng, thường cần cả hai directive để chặn cả đường đọc và đường ghi, đồng thời origin phải phát Cache-Control phản ánh đúng dữ liệu. Bypass không xóa entry cũ, còn cache key mặc định không tự phân biệt session/cookie. Hãy kiểm chứng chính sách bằng cache status và request lặp lại trước khi triển khai.

### Tài liệu tham khảo chính thức

- [NGINX — ngx_http_proxy_module: `proxy_cache_bypass`](https://nginx.org/en/docs/http/ngx_http_proxy_module.html#proxy_cache_bypass): điều kiện bỏ qua cache lookup.
- [NGINX — ngx_http_proxy_module: `proxy_no_cache`](https://nginx.org/en/docs/http/ngx_http_proxy_module.html#proxy_no_cache): điều kiện không lưu response vào cache.
- [NGINX — ngx_http_proxy_module: `proxy_cache_path`](https://nginx.org/en/docs/http/ngx_http_proxy_module.html#proxy_cache_path): cache zone, metadata, kích thước và inactive time.
- [NGINX — ngx_http_proxy_module: `proxy_cache_key`](https://nginx.org/en/docs/http/ngx_http_proxy_module.html#proxy_cache_key): cách xác định cache key.
- [NGINX — ngx_http_proxy_module: `proxy_ignore_headers`](https://nginx.org/en/docs/http/ngx_http_proxy_module.html#proxy_ignore_headers): các response header điều khiển proxy cache.
- [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111.html): semantics của `Cache-Control`, shared cache, `private`, `no-cache` và `no-store`.
