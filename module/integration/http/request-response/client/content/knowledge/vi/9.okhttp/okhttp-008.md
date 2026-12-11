# CookieJar, cache, redirect và hành vi phục hồi kết nối

## 1. Vì sao một HTTP client cần quản lý trạng thái và các lần gọi tiếp theo?

Trong chương **OkHttp** của module **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT**, một lời gọi HTTP không chỉ có URI, method, header và body. Client có thể nhận `Set-Cookie` rồi gửi cookie trong request tiếp theo, trả response từ cache mà không đi mạng, tự theo một `Location` khi server redirect hoặc thử một kết nối/địa chỉ IP khác khi socket cũ hỏng. Các hành vi này cải thiện tốc độ và độ tin cậy, nhưng cũng làm thay đổi những gì thật sự xảy ra trên đường truyền.

Ví dụ một ứng dụng tích hợp cổng tài liệu thực hiện `GET /documents/catalog`:

1. Server trả `200 OK`, `Cache-Control: private, max-age=60` và `Set-Cookie: SESSION=...`.
2. Một phút tiếp theo, client có thể lấy danh mục từ disk cache nếu cấu hình và cache policy cho phép; response đó **không cần một request mạng mới**.
3. Khi truy cập đường dẫn đã chuyển, client có thể theo redirect rồi chỉ trả cho ứng dụng status cuối.
4. Sau thời gian nhàn rỗi, client có thể dùng connection pool và gặp socket đã bị peer đóng; OkHttp có thể thử lại trên connection khác trong điều kiện cho phép.
5. Nếu cùng client phục vụ nhiều tài khoản mà dùng chung cookie jar hoặc cache nhạy cảm, dữ liệu phiên có thể lẫn giữa các tài khoản.

Các hành vi trên thuộc các trách nhiệm khác nhau:

| Thành phần | Quản lý | Trạng thái được giữ ở đâu? | Vấn đề cần cảnh giác |
| --- | --- | --- | --- |
| `CookieJar` | Cookie nhận từ response và gửi trong request sau | Bộ nhớ hoặc kho cookie do ứng dụng cung cấp | Rò rỉ phiên giữa user/tenant; cookie hết hạn |
| HTTP `Cache` | Bản response có thể lưu và dùng lại | Disk cache tùy cấu hình | Dữ liệu cũ, dữ liệu nhạy cảm, tài nguyên lưu trữ |
| Redirect policy | Request follow-up tới URL mới | Bên trong một `Call` | Đổi method, đổi origin/scheme, header nhạy cảm |
| Connection recovery | Phục hồi một số lỗi kết nối | Connection pool, route selection, retry nội bộ | Gửi nhiều attempt, tác dụng phụ nghiệp vụ không chắc chắn |
| `ResponseBody` | Dữ liệu phản hồi dạng stream | Socket/buffer tương ứng | Không đóng body khiến connection khó reuse |

**Mục tiêu của bài:** hiểu các hành vi mặc định, cấu hình chính xác trong OkHttp, đo được request mạng thực tế và quyết định khi nào cần tắt hoặc giới hạn cơ chế tự động để phù hợp hợp đồng tích hợp.

## 2. Một Call có thể có nhiều network exchange

Với OkHttp, ứng dụng tạo `Request` rồi gọi `client.newCall(request)`. Một `Call` đại diện **một thao tác logic** ở phía caller, nhưng nội bộ có thể diễn ra nhiều exchange do redirect, xác thực, cache validation hoặc recovery.

~~~mermaid
flowchart TD
    A["Application: OkHttpClient.newCall(request)"] --> B["Application interceptors"]
    B --> C{"Cache có response hợp lệ?"}
    C -- "Fresh / cache-only" --> D["Response từ cache"]
    C -- "Không hoặc cần revalidate" --> E["Network exchange"]
    E --> F["Chọn route, DNS, connection pool, TLS"]
    F --> G["Gửi request / nhận response"]
    G --> H{"Redirect, auth challenge, recoverable failure?"}
    H -- "Follow-up được phép" --> E
    H -- "Không" --> I["Response cuối hoặc IOException"]
    D --> J["Application nhận kết quả"]
    I --> J
    J --> K["Đọc và đóng ResponseBody"]
~~~

Các interceptor ở cấp ứng dụng nhìn một thao tác tổng, còn network interceptor có thể nhìn từng exchange đi mạng. Với response hoàn toàn từ cache, network interceptor có thể không được gọi. Với redirect, network interceptor có thể được gọi nhiều lần trong cùng một `Call`.

### 2.1. Mặc định quan trọng

Đối với các dòng OkHttp thông dụng trên JVM (đối chiếu version thực tế đang dùng):

- `cookieJar` mặc định là `CookieJar.NO_COOKIES`: không tự duy trì cookie session.
- **Response cache không tự bật:** phải cung cấp `Cache` cho builder.
- `followRedirects(true)` là mặc định; OkHttp có thể theo các redirect hợp lệ.
- `followSslRedirects(true)` là mặc định; cho phép follow-up đổi scheme giữa HTTP và HTTPS khi redirect policy cho phép.
- `retryOnConnectionFailure(true)` là mặc định; có thể tự phục hồi một số sự cố kết nối.
- `OkHttpClient` nên được **dùng chung** để tái sử dụng connection pool, dispatcher, cấu hình và cache.

Những giá trị mặc định không có nghĩa mọi request đều có cookie, đều cache được, luôn redirect thành công hoặc luôn retry được. Hành vi còn tùy response, phương thức, request body, policy và loại lỗi thực tế.

## 3. CookieJar: nhận Set-Cookie và chọn Cookie cho request sau

HTTP cookie là dữ liệu trạng thái mà server gắn vào response bằng `Set-Cookie`. Ở những request sau, client có thể gửi lại thông tin tương ứng trong header `Cookie` khi cookie còn hiệu lực và phù hợp URL đích.

~~~http
HTTP/1.1 200 OK
Set-Cookie: SESSION=sess_abc; Path=/; Secure; HttpOnly; SameSite=Lax
Cache-Control: no-store

{"loggedIn":true}
~~~

Một request kế tiếp tới URL phù hợp có thể chứa:

~~~http
GET /account HTTP/1.1
Host: api.example.com
Cookie: SESSION=sess_abc
~~~

Đây là minh họa cách trao đổi; server phải quản lý session và authorization thực sự. Cookie không phải bằng chứng ứng dụng đã được phân quyền. OkHttp không tự quản lý đăng nhập chỉ vì nhận header `Set-Cookie`.

### 3.1. Giao diện CookieJar

Interface `okhttp3.CookieJar` có hai phương thức cốt lõi:

~~~java
void saveFromResponse(HttpUrl url, List<Cookie> cookies);
List<Cookie> loadForRequest(HttpUrl url);
~~~

- `saveFromResponse(...)` nhận những cookie mà OkHttp đã parse từ response.
- `loadForRequest(...)` trả các cookie client muốn đính kèm vào request URL.
- Một implementer phải xét thời hạn, tên, domain, path, `Secure` và quy tắc thay thế cookie.
- Vì client có thể chạy nhiều call cùng lúc, kho cookie cần **thread-safe**.
- Jar là trách nhiệm lưu trữ của ứng dụng; OkHttp không mặc định cung cấp persistent storage cho mọi nền tảng JVM.

Nếu API chỉ dùng bearer token, không cần cookie session, cấu hình an toàn và đơn giản thường là:

~~~java
OkHttpClient client = new OkHttpClient.Builder()
        .cookieJar(CookieJar.NO_COOKIES)
        .build();
~~~

Với client chia sẻ giữa nhiều user, một cookie jar toàn cục duy nhất có thể làm cookie của user A được gửi trong request của user B. Hãy giới hạn jar theo **một phiên/ngữ cảnh xác thực**, hoặc không sử dụng cookie session cho server-to-server integration.

### 3.2. Thuộc tính cookie và cách chọn

| Thuộc tính | Vai trò | Cần nhớ khi tích hợp |
| --- | --- | --- |
| `Domain` hoặc host-only | Quy định hostname nhận cookie | Cookie domain không có nghĩa “mọi host internet đều nhận” |
| `Path` | Giới hạn các đường dẫn được match | Không phải ranh giới bảo mật thay thế authorization |
| `Secure` | Chỉ gửi qua kết nối bảo mật phù hợp | Không gửi cookie `Secure` qua HTTP thuần |
| `HttpOnly` | Ngăn truy cập từ JavaScript trong trình duyệt | Không làm Java server client “không thể đọc cookie” |
| `Expires` / `Max-Age` | Thời điểm hết hạn hoặc vô hiệu hóa | Jar phải loại cookie hết hạn; đồng hồ hệ thống có ảnh hưởng |
| `SameSite` | Quy tắc browser về cross-site cookie | **Không giả định OkHttp thực thi chính sách trình duyệt/CSRF** |
| `name`/`value` | Tên và giá trị được gửi trong header | Giá trị có thể là session secret; tránh log |

Vì OkHttp là HTTP client chứ không phải trình duyệt, việc có `SameSite=Lax` không tự biến OkHttp thành cơ chế bảo vệ CSRF tương đương browser. Nếu ứng dụng đại diện người dùng thực hiện hành động nhạy cảm, cần có kiểm soát auth/CSRF ở thiết kế API.

### 3.3. Cookie session và cookie persistent

- **Session cookie** thường không có hạn lưu vĩnh viễn được server chỉ định. Jar trong bộ nhớ sẽ mất khi tiến trình kết thúc.
- **Persistent cookie** có thời hạn lưu định nghĩa bởi server; nếu ứng dụng muốn khôi phục sau khi restart phải triển khai storage tương ứng.
- Khi logout, cần xóa cookie phiên của user cùng các dữ liệu/credential liên quan. Chỉ xóa cookie ở client **không hủy server-side session** nếu server chưa xử lý logout/revoke.
- Persist cookie vào đĩa phải xét quyền truy cập, mã hóa khi cần, thời gian lưu tối đa và khả năng xóa.

Không đặt một `CookieJar` lưu chung trên server cho hàng nghìn người dùng nếu kho đó không gắn session/tenant rõ ràng.

## 4. Ví dụ CookieJar in-memory có đồng bộ hóa

Ví dụ Java sau phù hợp với **một ngữ cảnh đăng nhập duy nhất**. Nó giữ cookie trong bộ nhớ, loại cookie hết hạn, thay thế cookie trùng tên/domain/path và chỉ trả cookie match URL. Để vận hành multi-user, tạo jar tách biệt cho từng session hoặc đổi mô hình xác thực.

~~~java
import java.util.ArrayList;
import java.util.Iterator;
import java.util.List;
import okhttp3.Cookie;
import okhttp3.CookieJar;
import okhttp3.HttpUrl;

public final class SessionCookieJar implements CookieJar {
    private final List<Cookie> stored = new ArrayList<>();

    @Override
    public synchronized void saveFromResponse(
            HttpUrl url, List<Cookie> newCookies) {
        long now = System.currentTimeMillis();
        removeExpired(now);

        for (Cookie incoming : newCookies) {
            // Cookie mới thay thế cookie cũ cùng identity.
            stored.removeIf(old ->
                    old.name().equals(incoming.name())
                    && old.domain().equals(incoming.domain())
                    && old.path().equals(incoming.path()));

            // Cookie với Max-Age=0 được dùng để xóa bản cũ.
            if (incoming.expiresAt() > now) {
                stored.add(incoming);
            }
        }
    }

    @Override
    public synchronized List<Cookie> loadForRequest(HttpUrl url) {
        long now = System.currentTimeMillis();
        removeExpired(now);
        List<Cookie> matching = new ArrayList<>();
        for (Cookie cookie : stored) {
            if (cookie.matches(url)) {
                matching.add(cookie);
            }
        }
        return matching;
    }

    public synchronized void clearSession() {
        stored.clear();
    }

    private void removeExpired(long now) {
        Iterator<Cookie> it = stored.iterator();
        while (it.hasNext()) {
            if (it.next().expiresAt() <= now) {
                it.remove();
            }
        }
    }
}
~~~

Dùng jar này với OkHttp:

~~~java
SessionCookieJar jar = new SessionCookieJar();

OkHttpClient client = new OkHttpClient.Builder()
        .cookieJar(jar)
        .build();

// ... đăng nhập, gọi các endpoint cùng session ...

jar.clearSession(); // Xóa cookie local khi logout.
~~~

Những điểm cần phân biệt:

1. `cookie.matches(url)` xem xét host, path, scheme và tính thích hợp của cookie theo triển khai OkHttp.
2. `synchronized` tránh dữ liệu cookie bị sửa đồng thời khi các request/redirect đang chạy.
3. Xóa cookie trùng key trước khi thêm giá trị mới giúp server cập nhật hoặc xóa cookie.
4. Ví dụ không persist cookie; restart sẽ mất phiên local.
5. Ví dụ không đảm bảo bảo mật multi-tenant, không thay server-side logout và không quản lý chính sách giới hạn số cookie/giá trị. Production cần bổ sung giới hạn dung lượng, kiểm toán và nơi lưu an toàn.

**Đặc biệt với redirect:** khi request được chuyển tới host khác, chính sách chọn cookie của jar vẫn phải dựa trên URL đích. Đừng tự viết interceptor lấy toàn bộ cookie đã lưu rồi gắn cho mọi request; cách đó phá ranh giới domain/path và có thể làm lộ phiên.

## 5. HTTP cache của OkHttp: tùy chọn và do header kiểm soát

OkHttp hỗ trợ **HTTP response disk cache**. Cache này là bản lưu của response đủ điều kiện theo HTTP semantics, không phải connection pool và không phải cookie store.

Ví dụ cấu hình một cache riêng trong thư mục do ứng dụng sở hữu:

~~~java
import java.io.File;
import java.util.concurrent.TimeUnit;
import okhttp3.Cache;
import okhttp3.CookieJar;
import okhttp3.OkHttpClient;

File cacheDir = new File("runtime/http-response-cache");
Cache diskCache = new Cache(cacheDir, 20L * 1024 * 1024);

OkHttpClient client = new OkHttpClient.Builder()
        .cache(diskCache)
        .cookieJar(CookieJar.NO_COOKIES)
        .connectTimeout(3, TimeUnit.SECONDS)
        .readTimeout(8, TimeUnit.SECONDS)
        .callTimeout(15, TimeUnit.SECONDS)
        .build();
~~~

`20L * 1024 * 1024` chỉ là ngân sách 20 MiB minh họa. Trên Android thường dùng một thư mục nằm trong bộ nhớ cache của ứng dụng; trên server phải cân nhắc filesystem, permissions, quota, số tiến trình và cleanup.

**Ownership quan trọng:**

- Một thư mục cache không nên được nhiều `Cache` instance độc lập hoặc nhiều tiến trình cùng ghi đồng thời.
- Nên tạo `OkHttpClient` và `Cache` theo vòng đời ứng dụng, thay vì mỗi request tạo client/cache mới.
- Khi shutdown, để các call dùng cache kết thúc rồi đóng cache bằng owner của nó. Không đóng cache khi một client còn đang đọc/ghi.
- `cache.evictAll()` dùng để loại toàn bộ entry theo quyền quản lý của ứng dụng; đây là hành động trên **cả cache**, không chỉ một user.

Không đưa phản hồi chứa dữ liệu nhạy cảm vào cache dùng chung giữa các user nếu chưa có chiến lược cách ly và invalidation rõ ràng.

### 5.1. Cache-Control ảnh hưởng việc dùng lại response

| Header / chỉ thị | Tác động điển hình | Lưu ý |
| --- | --- | --- |
| `Cache-Control: max-age=60` | Response có thể fresh trong 60 giây theo quy tắc HTTP | Còn phụ thuộc status, request/response và các directive khác |
| `Cache-Control: no-store` | Không được lưu response theo chỉ thị | Thích hợp cho dữ liệu không muốn lưu disk cache |
| `Cache-Control: no-cache` | Có thể lưu nhưng phải xác nhận với server trước khi tái sử dụng | **Không đồng nghĩa no-store** |
| `Cache-Control: private` | Không cho shared HTTP cache dùng lại theo cách shared | Cache cục bộ của một ứng dụng vẫn cần phân tách user |
| `Cache-Control: must-revalidate` | Response stale cần revalidate theo quy tắc cache | Không được tự phục vụ stale tùy tiện |
| `ETag` | Validator cho conditional request | Dùng với `If-None-Match` khi phù hợp |
| `Last-Modified` | Validator theo thời điểm | Có thể dùng `If-Modified-Since` |
| `Vary` | Chỉ ra các request header cần khớp để reuse response | Ví dụ `Accept-Language` hoặc representation khác nhau |

Chỉ có `Cache` không khiến mọi response được lưu. OkHttp áp dụng quy tắc HTTP cacheability, ví dụ phương thức, status, cache headers, độ tươi và validators. Với thao tác POST thay đổi trạng thái, đừng kỳ vọng response được cache để thay cho kiểm soát nghiệp vụ.

### 5.2. Fresh cache hit và conditional revalidation

Giả sử lần đầu gọi một tài nguyên:

~~~http
GET /catalog HTTP/1.1
Host: api.example.com
Accept: application/json
~~~

Server trả:

~~~http
HTTP/1.1 200 OK
Cache-Control: private, max-age=60
ETag: "catalog-v7"
Content-Type: application/json

{"version":7}
~~~

- **Trong khoảng fresh:** nếu đủ điều kiện, OkHttp có thể trả response từ cache mà không gọi mạng.
- **Sau khi stale:** nếu có `ETag` phù hợp, client có thể gửi `If-None-Match: "catalog-v7"`.
- **Khi server trả `304 Not Modified`:** OkHttp có thể kết hợp metadata mới với cached representation và trả **response sử dụng body đã lưu** cho caller.
- **Khi server trả `200` với phiên bản mới:** cache được cập nhật theo điều kiện của response mới.

Response tổng hợp từ cache và mạng có thể có `response.code() == 200`, đồng thời `response.cacheResponse() != null` và `response.networkResponse() != null`. Response mạng lồng bên trong có thể là `304`; không nên dựa riêng vào status cuối để đếm request mạng.

### 5.3. Quan sát nguồn dữ liệu được trả về

~~~java
import java.io.IOException;
import okhttp3.OkHttpClient;
import okhttp3.Request;
import okhttp3.Response;

static void readCatalog(OkHttpClient client) throws IOException {
    Request request = new Request.Builder()
            .url("https://api.example.com/catalog")
            .header("Accept", "application/json")
            .get()
            .build();

    try (Response response = client.newCall(request).execute()) {
        boolean fromCache = response.cacheResponse() != null;
        boolean usedNetwork = response.networkResponse() != null;

        System.out.println("status=" + response.code());
        System.out.println("cache=" + fromCache);
        System.out.println("network=" + usedNetwork);

        // Chỉ đọc body nếu kích thước/kiểu dữ liệu đáp ứng hợp đồng.
        if (response.isSuccessful() && response.body() != null) {
            String body = response.body().string();
            // Validate dữ liệu ở adapter thay vì log toàn bộ body.
        }
    }
}
~~~

Diễn giải hai cờ:

| cacheResponse | networkResponse | Cách hiểu thường gặp |
| --- | --- | --- |
| null | có | Phản hồi lấy từ network |
| có | null | Trả response đã lưu từ cache |
| có | có | Có cả bản cache và mạng, thường gặp khi conditional validation |
| null | null | Trường hợp đặc biệt như cache-only miss; kiểm tra response và code |

Không đọc body của đối tượng lồng qua `cacheResponse()` hoặc `networkResponse()`: các đối tượng đó phục vụ metadata nguồn; body gốc không còn được dùng như response body chính. Luôn đọc và đóng **response ngoài cùng**.

## 6. Cache-only, offline và nguy cơ dữ liệu cũ

OkHttp có thể phục vụ dữ liệu từ disk cache khi caller yêu cầu chỉ sử dụng cache. Điều này hữu ích với thông tin tham khảo offline, nhưng không phù hợp cho mọi dữ liệu.

Ví dụ Java tạo request cache-only và chấp nhận một mức stale theo hợp đồng:

~~~java
import java.util.concurrent.TimeUnit;
import okhttp3.CacheControl;
import okhttp3.Request;

CacheControl offlinePolicy = new CacheControl.Builder()
        .onlyIfCached()
        .maxStale(1, TimeUnit.HOURS)
        .build();

Request offlineRequest = new Request.Builder()
        .url("https://api.example.com/catalog")
        .cacheControl(offlinePolicy)
        .build();
~~~

- `only-if-cached` yêu cầu dùng cache, không truy cập mạng.
- `max-stale` cho phép sử dụng dữ liệu đã stale trong ngưỡng cho phép, nếu các quy tắc khác không cấm.
- Nếu không có entry phù hợp, OkHttp có thể trả status **`504 Unsatisfiable Request (only-if-cached)` do client tạo**, không nhất thiết do gateway ngoài trả về.
- `no-store` và các ràng buộc cache khác vẫn phải được tôn trọng; chính sách offline không phải quyền bỏ qua mọi chỉ thị bảo mật.

**Không dùng cached balance, quyền truy cập, tồn kho chính xác hoặc quyết định thanh toán như sự thật hiện tại** nếu nghiệp vụ không cho phép stale data. Với giao dịch thay đổi trạng thái, hãy lấy xác nhận từ server theo hợp đồng.

### 6.1. Cache và dữ liệu nhạy cảm nhiều người dùng

`Cache-Control: private` có nghĩa một shared HTTP cache không nên phục vụ response đó cho nhiều người dùng; tuy nhiên một ứng dụng server có nhiều phiên có thể sử dụng cùng một disk cache của OkHttp. Đừng coi từ `private` là cơ chế phân quyền tự động giữa các account nội bộ ứng dụng.

Chính sách thực tế:

1. Với dữ liệu nhạy cảm gắn tài khoản, ưu tiên `Cache-Control: no-store` từ server và từ client khi phù hợp hợp đồng.
2. Nếu thực sự cần cache dữ liệu có phân quyền, phải cách ly cache theo user/tenant hoặc có cơ chế tách identity và invalidation được kiểm chứng.
3. Khi logout hay chuyển account, xóa session cookie và các entry cache liên quan. `cache.evictAll()` xóa **toàn bộ cache**, nên chỉ owner phù hợp mới gọi nó.
4. Kiểm tra header `Vary`, token-based personalization, redirect và request headers trong test đa phiên; không suy luận rằng URL khác nhau luôn đủ cách ly.

HTTP response cache không thay thế database/cache nghiệp vụ có khóa phân quyền và quy tắc cập nhật rõ.

## 7. Redirect: một Call có thể đổi URL và method

Redirect là phản hồi HTTP yêu cầu client truy cập tài nguyên tại URL khác, thường qua header `Location`. Khi bật `followRedirects(true)`, OkHttp có thể tự tạo một request follow-up và trả cho ứng dụng **response cuối cùng**, khiến ứng dụng không nhìn thấy status `301/302/307/308` ban đầu nếu không kiểm tra lịch sử.

Ví dụ:

~~~http
HTTP/1.1 302 Found
Location: https://api.example.com/v2/orders/17
~~~

Nếu follow redirect, caller có thể nhận `200 OK` của URL đích, dù network đã trao đổi hai response. Vì vậy khi đo latency, số attempt hay chính sách xác thực, phải tính đến chuỗi follow-up bên trong một `Call`.

### 7.1. Các mã redirect và method

| Status | Ý nghĩa thường gặp | Ảnh hưởng tới method/body |
| --- | --- | --- |
| `301 Moved Permanently` | Tài nguyên được chuyển lâu dài | Một số client có thể đổi POST thành GET theo hành vi tương thích; test với contract |
| `302 Found` | Tạm chuyển URL | POST có thể được chuyển sang GET trong những điều kiện/phiên bản nhất định |
| `303 See Other` | Lấy tài nguyên kết quả bằng request khác | Follow-up thường dùng GET, ngoại trừ một số trường hợp như HEAD |
| `307 Temporary Redirect` | Chuyển tạm nhưng giữ semantics method | Method và body cần được bảo toàn khi có thể phát lại |
| `308 Permanent Redirect` | Chuyển lâu dài và giữ semantics method | Method và body cần được bảo toàn khi có thể phát lại |

Không giả định một redirect sau POST sẽ luôn gửi lại body giống hệt: method và body phụ thuộc status, phiên bản OkHttp, kiểu request body và việc nó **có phát lại được hay không**. Với `RequestBody` chỉ đọc được một lần, redirect cần gửi lại body có thể bị từ chối hoặc không thể follow. Với API giao dịch, tốt hơn nên gọi URL chuẩn đã được đối tác công bố để tránh follow-up khó đoán.

### 7.2. Kiểm soát redirect trong client

~~~java
OkHttpClient strictClient = new OkHttpClient.Builder()
        .followRedirects(false)
        .followSslRedirects(false)
        .build();
~~~

- `followRedirects(false)` trả status redirect cho caller, để adapter tự kiểm tra `Location` và quyết định.
- `followSslRedirects(false)` từ chối các redirect đổi scheme giữa HTTP và HTTPS; nó ảnh hưởng **cả hai chiều**, không chỉ HTTPS xuống HTTP. Tùy ứng dụng cần chặn riêng downgrade, hãy kiểm tra scheme/host đích ở tầng ứng dụng.
- Nếu `followRedirects(true)` nhưng cần cấm redirect ra host ngoài allowlist, nên kiểm soát endpoint/Location hoặc sử dụng một interceptor/chính sách kiểm tra thực tế đã được test; không dựa duy nhất vào mặc định.

**Rủi ro:** redirect từ `https://internal.example` tới `http://attacker.example` có thể làm lộ thông tin nếu client hoặc custom interceptor phát tán secret. Với endpoint nhận URL từ bên ngoài, còn có rủi ro SSRF nếu cho phép client tự đi theo Location đến mạng nội bộ hay metadata service.

### 7.3. Authorization, cookie và redirect cross-origin

OkHttp có logic riêng để tránh tự chuyển tiếp một số thông tin xác thực khi URL chuyển origin (host, port hoặc scheme khác). Tuy nhiên, interceptor do ứng dụng viết có thể tự gắn `Authorization` cho mỗi request mà không kiểm tra đích; điều đó có thể làm hỏng cơ chế bảo vệ.

Chính sách an toàn:

- Gắn credential theo **origin/endpoint được phép**, không gắn cho mọi request bất kể hostname.
- Với cookie, để `CookieJar` chọn cookie theo URL đích; không sao chép raw `Cookie` header sang host khác.
- Không cho HTTPS downgrade khi request có secret.
- Nếu cần redirect cross-domain có authorization riêng, chỉ làm theo contract rõ ràng và test host allowlist.
- Log route template và trạng thái redirect; tránh ghi URL đầy đủ có query/token.

### 7.4. Xem lịch sử redirect/follow-up

`Response.priorResponse()` cung cấp response trước đó trong chuỗi redirect hoặc authentication follow-up. Có thể đếm các mã status mà không đọc lại body của response cũ:

~~~java
try (Response response = client.newCall(request).execute()) {
    int followUps = 0;
    for (Response previous = response.priorResponse();
            previous != null;
            previous = previous.priorResponse()) {
        followUps++;
        System.out.println("priorStatus=" + previous.code());
    }
    System.out.println("finalStatus=" + response.code());
    System.out.println("followUps=" + followUps);
}
~~~

`request` và `client` ở đây là các biến đã được tạo trước đó. Response trước trong chain là metadata đã được OkHttp xử lý; không truy cập/đọc lại body của nó. `priorResponse()` không chỉ dành cho redirect; nó có thể phản ánh challenge xác thực/follow-up khác, nên không đặt tên metric `redirectCount` chỉ dựa trên số node mà chưa xét status.

## 8. Phục hồi kết nối: retryOnConnectionFailure không phải retry nghiệp vụ

OkHttp có thể tự xử lý một số lỗi connectivity khi `retryOnConnectionFailure(true)`:

- Host có nhiều địa chỉ IP; nếu địa chỉ đầu không mở được kết nối, thử địa chỉ khác.
- Một socket trong connection pool đã cũ và bị peer đóng, khiến request gặp lỗi.
- Proxy được cấu hình có nhiều lựa chọn và một route không dùng được.
- Một số failure có thể phục hồi trong pipeline theo kiểm tra của OkHttp.

Bật tùy chọn này **không** có nghĩa OkHttp tự tạo chính sách retry mọi `500`, `429` hay mọi timeout theo ý nghĩa nghiệp vụ. Một số HTTP follow-up đặc biệt (chẳng hạn `408`/`503` trong điều kiện cụ thể) có thể được xử lý theo phiên bản và policy; cần kiểm chứng version đang chạy thay vì khẳng định “không bao giờ tự gửi lại”.

### 8.1. Phân biệt recovery, redirect và retry do ứng dụng

| Loại | Điều kiện kích hoạt | Có thể tạo thêm network request? | Người quyết định |
| --- | --- | --- | --- |
| **Connection recovery** | Lỗi kết nối được OkHttp coi có thể phục hồi | Có | `retryOnConnectionFailure` và logic nội bộ |
| **Redirect follow-up** | Response 3xx có Location được phép | Có | `followRedirects`/`followSslRedirects` và quy tắc method |
| **Authentication follow-up** | HTTP 401/407 và authenticator hỗ trợ | Có | `Authenticator` và hợp đồng auth |
| **Conditional cache revalidation** | Cache stale và có validator | Có | HTTP cache policy + server |
| **Application retry** | Lỗi mạng hoặc HTTP status theo logic ứng dụng | Có | Retry policy, deadline, idempotency của ứng dụng |

Một `Call` có thể có nhiều attempt ở cấp transport nhưng chỉ một response cuối đến caller. Vì vậy dashboard chỉ đếm `client.newCall(...)` có thể đánh giá thiếu số request thật đến upstream. Dùng `EventListener`/network interceptor, metric retry và correlation ID để quan sát đúng.

### 8.2. Request body quyết định khả năng phát lại

Để resend sau connection failure hoặc redirect, client phải có nguồn byte body phù hợp. Body tạo từ `String` hoặc `byte[]` thường có thể ghi lại. Một stream đọc một lần từ thiết bị hoặc nguồn động có thể không phát lại được.

OkHttp có khái niệm request body **one-shot** (ví dụ API `RequestBody.isOneShot()` ở các phiên bản hỗ trợ). Khi body không replay được, cơ chế follow-up/recovery có thể từ chối gửi lại sau khi body đã bị tiêu thụ.

**Có thể phát lại body không đồng nghĩa retry an toàn về nghiệp vụ.** Ví dụ hai lần POST cùng JSON tạo hai giao dịch nếu server không có idempotency. Cần tách điều kiện kỹ thuật “body repeatable” và điều kiện nghiệp vụ “side effect repeatable”.

### 8.3. Ví dụ cấu hình có chủ đích

~~~java
import java.util.concurrent.TimeUnit;
import okhttp3.OkHttpClient;

OkHttpClient integrationClient = new OkHttpClient.Builder()
        .retryOnConnectionFailure(true)
        .followRedirects(false)
        .followSslRedirects(false)
        .connectTimeout(3, TimeUnit.SECONDS)
        .readTimeout(8, TimeUnit.SECONDS)
        .writeTimeout(8, TimeUnit.SECONDS)
        .callTimeout(15, TimeUnit.SECONDS)
        .build();
~~~

Cấu hình trên **minh họa** một adapter không cho tự động redirect, vẫn cho phép OkHttp phục hồi connection trong các trường hợp được xem là recoverable. Với endpoint có POST nhạy cảm hoặc cần toàn quyền kiểm soát số lần gửi, cân nhắc `retryOnConnectionFailure(false)` và đưa quyết định retry lên tầng ứng dụng.

Không bật/tắt một cách máy móc theo HTTP method: một `GET` có thể bị server thiết kế sai tạo side effect, còn một `POST` có idempotency key có thể được phép retry. Hợp đồng API là cơ sở cuối cùng.

## 9. Timeout, hủy Call và trạng thái từ xa chưa chắc chắn

| Cấu hình/điều khiển | Mục đích | Không bảo đảm |
| --- | --- | --- |
| `connectTimeout` | Giới hạn thiết lập connection mới | Không giới hạn toàn bộ body/response |
| `readTimeout` | Giới hạn thời gian chờ trong các thao tác đọc | Không phải tổng deadline của nhiều request |
| `writeTimeout` | Giới hạn các thao tác gửi dữ liệu | Không xác nhận server chưa nhận body khi timeout |
| `callTimeout` | Giới hạn tổng vòng đời một Call gồm các follow-up hợp lệ | Không rollback side effect đã xảy ra |
| `Call.cancel()` | Yêu cầu hủy lời gọi và giải phóng tài nguyên đang hoạt động | Không xác minh server chưa xử lý |

Một call gửi `POST /payments` có thể hoàn tất ghi request body, rồi timeout trước khi client nhận response. Kết quả phía server là **UNKNOWN** cho đến khi có bằng chứng khác. Việc tự phục hồi connection hay ứng dụng retry sau timeout có thể làm tăng số request gửi đến service; do đó:

1. Với thao tác có side effect, dùng `Idempotency-Key` khi server hỗ trợ hoặc mã yêu cầu/giao dịch để đối soát.
2. Giữ cùng idempotency key cho cùng thao tác logic theo contract; không tạo key mới sau mỗi attempt.
3. Không dựa vào exception message để kết luận byte nào đã đến server.
4. Giới hạn số attempt, backoff có jitter và tổng deadline.
5. Nếu response đã có status `429/503`, đọc `Retry-After` theo contract; không retry mù mọi lỗi HTTP.
6. Nếu body chỉ phát được một lần, không tự tạo một request mới mà không có nguồn byte ổn định.

Khi hủy call bất đồng bộ, callback có thể nhận `IOException` hoặc một kết quả hủy phù hợp thư viện. Không dùng hủy client như cơ chế đối soát nghiệp vụ.

## 10. Đóng ResponseBody để giữ connection pool khỏe mạnh

Dù cookie, cache và retry được cấu hình đúng, bỏ quên response body vẫn có thể khiến connection bị giữ lâu hoặc bị bỏ thay vì reuse.

~~~java
import okhttp3.OkHttpClient;
import okhttp3.Request;
import okhttp3.Response;

Request request = new Request.Builder()
        .url("https://api.example.com/health")
        .build();

try (Response response = client.newCall(request).execute()) {
    int status = response.code();
    // Đọc body theo hợp đồng, có giới hạn kích thước nếu cần.
    System.out.println(status);
}
~~~

`client` ở đoạn trên là client dùng chung đã được tạo ở ứng dụng. `Response` hỗ trợ `close()`; `try-with-resources` đóng response body kể cả khi xử lý gặp lỗi. Nếu dùng `response.body().string()`, body được tiêu thụ một lần; không đọc lại lần hai rồi mong có cùng dữ liệu.

Các trường hợp cần dọn kỹ:

- Response lỗi `401/422/500`: vẫn đóng body, dù không parse JSON.
- Redirect bị tắt: ứng dụng nhận response `3xx` và phải đóng body sau khi xử lý `Location`.
- Cache hit: vẫn đóng response theo hợp đồng API, dù không có request mạng tương ứng.
- Streaming download: đọc tới EOF hoặc đóng sớm theo ngân sách an toàn.
- Callback bất đồng bộ: callback sở hữu response sau khi nhận và phải đóng, ngay cả khi caller không còn quan tâm kết quả.

Không tạo `new OkHttpClient()` sau mỗi call để “sửa lỗi connection stale”. Việc dùng chung client giúp tận dụng dispatcher, pool và cache; stale connection là trường hợp cần xử lý bằng lifecycle/recovery, không phải lý do phá reuse.

## 11. Quan sát CookieJar, cache, redirect và recovery

### 11.1. Vì sao log final HTTP status là chưa đủ?

Một status cuối `200` có thể đến từ:

1. Một network request thành công.
2. Một cache hit hoàn toàn offline.
3. Một conditional GET nhận `304` rồi ghép cached body.
4. Một request ban đầu bị redirect, sau đó URL mới trả `200`.
5. Một lỗi trên IP/connection đầu, rồi OkHttp thử route khác thành công.

Các trường hợp có cùng status nhưng khác số lần đi mạng, latency, mức mới của dữ liệu và tác động hạ tầng. Để điều tra, cần các chỉ số được tách biệt.

| Nhóm | Metric/log nên có | Giữ an toàn |
| --- | --- | --- |
| CookieJar | Số cookie được chọn, việc có cookie/session hay không | Không ghi value hoặc Set-Cookie |
| Cache | Cache hit, network hit, conditional validation, size/hit count nếu có | Không ghi response body/PII |
| Redirect | Số follow-up, nhóm status 3xx, scheme/host có đổi không | Không ghi Location đầy đủ có token |
| Recovery | Route/connection attempts, lỗi DNS/connect/TLS, recovered calls | Không biến toàn bộ exception message thành metric label |
| Request | Dependency, method, route template, total latency, call ID | Không ghi raw URL có query |
| Business | Completed, pending, rejected, unknown | Không đồng nhất HTTP 2xx với nghiệp vụ hoàn tất |

Khi dùng `EventListener` hoặc network interceptor, cần nhớ:

- **Application interceptor** được gọi theo một logical call và có thể nhìn response tổng hợp từ cache.
- **Network interceptor** nhìn các exchange thực tế, có thể không được gọi với cache-only hit và có thể được gọi nhiều lần nếu có follow-up.
- **EventListener** cho phép quan sát các giai đoạn như DNS, connect, connection acquired/released, response headers và failure với mức chi tiết tùy API/version.
- Một interceptor đọc/ghi body để log có thể tiêu thụ stream, tăng bộ nhớ và lộ dữ liệu. Chỉ log metadata đã lọc; tuyệt đối không log token, cookie value hay nội dung hồ sơ.

### 11.2. Structured event minh họa

~~~json
{
  "dependency": "catalog-provider",
  "operation": "fetchCatalog",
  "method": "GET",
  "routeTemplate": "/catalog",
  "finalHttpStatus": 200,
  "cacheUsed": true,
  "networkUsed": true,
  "followUps": 0,
  "recoveryAttempts": 0,
  "elapsedMillis": 85,
  "businessOutcome": "completed"
}
~~~

Đây là số liệu minh họa cho conditional cache revalidation. Không thể suy diễn chính xác số recovery attempts chỉ từ `priorResponse()` hoặc `cacheResponse()`; muốn đo phải instrument tầng mạng/transport đúng nơi.

## 12. Kiểm thử với MockWebServer và mạng bất thường

Kiểm thử từng hành vi độc lập, sau đó kết hợp các tình huống. `MockWebServer` có thể tạo `Set-Cookie`, cache headers, redirect, delayed response, lỗi socket và ghi lại request thực sự.

Lưu ý phiên bản: với dòng OkHttp 4.x, test thường import `okhttp3.mockwebserver.MockWebServer` và `MockResponse`; với OkHttp 5, module/API MockWebServer có thay đổi (ví dụ package `mockwebserver3`). Chọn import/dependency theo đúng version của dự án.

### 12.1. Ma trận CookieJar

| Tình huống | Kỳ vọng |
| --- | --- |
| Không cấu hình jar | Request sau không tự gửi cookie nhận được trước đó |
| Server trả cookie có Path/domain phù hợp | Jar chọn cookie cho URL match |
| URL khác domain/path | Không gửi cookie sai scope |
| Cookie `Secure` gọi qua HTTP | Không gửi theo quy tắc match |
| Cookie hết hạn hoặc Max-Age=0 | Bỏ cookie cũ, không gửi lại |
| Hai request đồng thời cập nhật cookie | Jar không lỗi concurrent modification |
| Hai user dùng cùng shared jar sai thiết kế | Test nhận diện rủi ro trộn phiên; sửa bằng session isolation |
| Logout | Jar được clear và server-side session được revoke theo flow |

### 12.2. Ma trận cache

| Tình huống | Kỳ vọng |
| --- | --- |
| Không cấu hình Cache | Hai GET độc lập đều có thể cần network |
| Response `max-age=60` đủ điều kiện | GET thứ hai trong thời gian fresh lấy cache |
| Response `no-store` | Không lưu theo chính sách HTTP |
| Response stale có `ETag` | Gửi `If-None-Match`, xử lý `304` đúng |
| Response có `Vary: Accept-Language` | Thay đổi ngôn ngữ làm cache không match |
| `only-if-cached` khi cache miss | Không gửi mạng; trả kết quả 504 đặc thù cache-only |
| `only-if-cached` với stale bị cấm | Không tự bỏ qua chính sách `no-store`/`must-revalidate` |
| User A và user B cùng URL | Không để dữ liệu cá nhân của A hiển thị cho B |
| Cache được đóng sau shutdown | Không rò rỉ file handles và journal tài nguyên |

### 12.3. Ma trận redirect

| Tình huống | Kỳ vọng |
| --- | --- |
| `302` cùng host khi follow bật | Nhận response đích, lịch sử follow-up truy vết được |
| `303` sau POST | Kiểm tra method follow-up theo HTTP semantics |
| `307/308` với body có thể replay | Method/body được giữ khi follow được phép |
| `307/308` với body one-shot | Không giả định có thể replay; verify thất bại/follow-up theo implementation |
| Redirect cross-host | Authorization không bị custom code phát tán sang host mới |
| Redirect HTTPS sang HTTP | Bị chặn theo policy bảo mật |
| Redirect loop | Call chấm dứt theo giới hạn follow-up, không treo vô hạn |
| Redirect sang private IP/metadata endpoint | Kiểm tra ranh giới allowlist/SSRF theo thiết kế |

### 12.4. Ma trận connection recovery

| Tình huống | Cách tạo trong test | Kỳ vọng |
| --- | --- | --- |
| DNS có nhiều địa chỉ, một địa chỉ hỏng | Resolver/test network có kiểm soát | Client có thể thử route khác theo policy |
| Socket đã idle và bị server đóng | Server đóng connection trước request kế | Recovery có điều kiện; quan sát số exchange |
| Proxy không kết nối được | Fake proxy/route selector | Lỗi được phân loại; không loop vô hạn |
| Timeout khi đọc response | Server giữ kết nối và trì hoãn body | Call timeout/read timeout hoạt động và kết quả không chắc chắn được ghi |
| POST body đã gửi xong nhưng response mất | Server ghi side effect rồi cắt socket | Không tạo hai side effects nhờ idempotency/đối soát |
| Request body one-shot | Publisher/body chỉ phát một lần | Không resend dữ liệu khi không thể replay |
| HTTP 503 liên tục | Server trả 503 và Retry-After | Không có retry nghiệp vụ vô hạn; áp dụng deadline/số attempt |

**Cách kiểm thử có giá trị:** assert số `RecordedRequest` mà server đã nhận, method, path, header và body (với dữ liệu test), thay vì chỉ assert `finalStatus=200`. Đặc biệt với redirect/cached response/recovery, một logical call không đồng nghĩa một network attempt.

## 13. Thiết kế adapter tích hợp dịch vụ

Một adapter production nên tách ba loại quyết định:

~~~mermaid
flowchart TD
    A["Caller yêu cầu thao tác"] --> B["Chọn client theo identity, policy, endpoint"]
    B --> C["Cấu hình CookieJar/Cache/Redirect/Recovery"]
    C --> D["Gửi Call trong deadline"]
    D --> E{"Response hay IOException?"}
    E -- "Response" --> F["Xác định nguồn cache/network, status, URL cuối"]
    E -- "Exception" --> G["Phân loại DNS/connect/TLS/timeout/I/O"]
    F --> H["Validate JSON/HTTP/domain contract"]
    G --> I["Đối soát khi side effect chưa xác định"]
    H --> J["Completed / Pending / Rejected / Contract error"]
    I --> K["Retry có giới hạn nếu an toàn"]
    K --> D
    J --> L["Trả kết quả có cấu trúc"]
~~~

Gợi ý cấu trúc:

- **Một client dùng chung cho một bộ cấu hình tương thích:** DNS/proxy/TLS, connection pool, dispatcher, timeouts, cookie jar và cache được quản lý ở lifecycle. Nếu identity khác nhau, policy cookie/cache phải được tách.
- **Repository/adapter theo endpoint:** quyết định URL, method, authorization, response contract, trạng thái nghiệp vụ và lỗi HTTP.
- **Retry orchestration:** xét method, body replayability, idempotency, `Retry-After`, backoff, số lần tối đa và deadline tổng. Không ẩn retry vô hạn trong interceptor tự viết.
- **Telemetry:** log logical operation ở tầng ứng dụng; log các network exchanges ở tầng transport, có correlation ID được bảo vệ.
- **Shutdown:** ngừng tạo Call mới, hủy các Call không còn cần, đóng response body, giải phóng disk cache và tài nguyên executor/connection pool do ứng dụng sở hữu.

Đừng tạo một interceptor “tổng hợp” tự thêm cookie/authorization, cache mọi response và retry mọi exception; các quyết định này có ranh giới bảo mật và ý nghĩa khác nhau.

## 14. Tình huống tổng hợp: ứng dụng quản lý hợp đồng

Một hệ thống quản lý hợp đồng sử dụng OkHttp cho các endpoint:

- `POST /login` trả session cookie dùng riêng cho người đăng nhập.
- `GET /catalog` trả `ETag` và `Cache-Control: max-age=120`.
- `GET /documents/{id}` đôi khi trả `302` sang một storage URL.
- `POST /documents/import` tạo tác vụ import và có thể timeout sau khi server đã nhận file.

Các bước thực hành:

1. Tạo `CookieJar` thread-safe cho một session, test domain/path/expiry và clear khi logout.
2. Tạo một disk `Cache` với ngân sách dung lượng rõ, test cache hit, stale conditional `304` và offline cache miss.
3. Xác định chính sách redirect: URL storage được allowlist, không gửi credential sang host khác, kiểm tra scheme và status `302/307`.
4. Bật/tắt `retryOnConnectionFailure` trong các test socket stale và nhiều IP, ghi nhận số network attempts.
5. Đặt `callTimeout` và thiết kế idempotency/operation ID cho POST import; giả lập server lưu xong rồi ngắt kết nối trước response.
6. Dùng try-with-resources đóng mọi `Response`; kiểm tra pool không bị giữ lease sau error/redirect.
7. Thiết kế metric tách cache, network exchanges, redirect follow-up, transport failures và business outcome.
8. Chạy test hai phiên cùng endpoint và xác minh không rò cookie hoặc response có dữ liệu cá nhân.

**Tiêu chí đạt:** client tái sử dụng connection hiệu quả, chọn cookie đúng phạm vi, tuân thủ cache policy, follow redirect an toàn và phục hồi sự cố có giới hạn; ứng dụng vẫn phân biệt lỗi mạng, HTTP, trạng thái nghiệp vụ và kết quả chưa xác định.

## 15. Checklist vận hành và những điểm dễ sai

| Sai lầm | Tác động | Cách khắc phục |
| --- | --- | --- |
| Một CookieJar toàn cục cho nhiều user | Trộn phiên, gửi sai session cookie | Tách theo session/tenant hoặc dùng `NO_COOKIES` |
| Coi `HttpOnly`/`SameSite` là kiểm soát auth của Java client | Nhầm mô hình bảo mật browser và API | Xác thực/CSRF/authorization theo contract |
| Không có `Cache` nhưng kỳ vọng GET offline | Mỗi lần vẫn cần network | Cấu hình disk cache và kiểm tra cache headers |
| Dùng `no-cache` với ý nghĩa “không lưu” | Response có thể vẫn được lưu và revalidate | Dùng `no-store` khi yêu cầu không lưu |
| Cache tài liệu riêng của nhiều user vào một kho chung | Rủi ro lộ dữ liệu giữa phiên | Tránh cache dữ liệu nhạy cảm hoặc cách ly/invalidate |
| Thấy status `200` và cho rằng đã gọi mạng | Có thể là cache hit hoặc redirect | Xem `cacheResponse`/`networkResponse`, EventListener |
| Tin redirect sẽ giữ nguyên POST body | Có thể đổi method hoặc không replay body | Test từng status và body type |
| Interceptor gắn Authorization cho mọi URL | Có thể gửi secret qua redirect cross-host | Ràng buộc credential vào origin allowlist |
| Cho HTTPS chuyển xuống HTTP | Nguy cơ lộ dữ liệu khi transport yếu đi | Kiểm soát scheme/redirect policy |
| Coi `retryOnConnectionFailure` là retry nghiệp vụ | Dễ gửi trùng hoặc thiếu backoff | Chính sách riêng theo idempotency và deadline |
| Không đóng ResponseBody | Tốn connection, pool cạn | `try-with-resources` và bounded reads |
| Chỉ dùng readTimeout cho request lớn | Không có deadline tổng | Phối hợp connect/write/read/call timeout |
| Log `Set-Cookie` hoặc raw URL | Rò secret/PII | Log metadata có allowlist, route template |
| Không đếm network attempts | Không thấy retry và redirect ẩn | Network interceptor/EventListener và mock server |

## 16. Tài liệu đối chiếu

- [OkHttp — kho mã nguồn và tài liệu chính thức](https://github.com/square/okhttp): API, hướng dẫn cấu hình và ghi chú phiên bản.
- [OkHttp — tài liệu về cache](https://github.com/square/okhttp/blob/master/docs/features/caching.md): HTTP cache, conditional request và các chỉ thị cache.
- [OkHttp — tài liệu về calls](https://github.com/square/okhttp/blob/master/docs/features/calls.md): request, follow-up, connection recovery và lifecycle.
- [OkHttp — tài liệu về interceptors](https://github.com/square/okhttp/blob/master/docs/features/interceptors.md): phân biệt application/network interceptor.
- [HTTP Caching — RFC 9111](https://www.rfc-editor.org/rfc/rfc9111): các quy tắc chính thức về freshness, validation và cacheability.
- [HTTP Semantics — RFC 9110](https://www.rfc-editor.org/rfc/rfc9110): các status redirect, cache và semantics của HTTP.
- [HTTP State Management — RFC 6265](https://www.rfc-editor.org/rfc/rfc6265): Cookie, Set-Cookie, domain/path và thời hạn.

## 17. Ghi nhớ

1. **CookieJar** là một kho trạng thái phiên do ứng dụng chủ động cung cấp; mặc định OkHttp không lưu cookie. Tách theo identity và tránh log cookie value.
2. **HTTP Cache** là tùy chọn lưu response trên đĩa; tuân thủ cache headers, `ETag`, `Vary` và các giới hạn bảo mật. Cache hit không nhất thiết có network request.
3. **Redirect** có thể tạo request follow-up, đổi URL/method và thay đổi header. Hãy kiểm soát cross-origin, scheme và khả năng replay body.
4. **retryOnConnectionFailure** giúp phục hồi một số lỗi route/socket, không thay thế retry policy nghiệp vụ. Một call có thể gồm nhiều network exchanges.
5. **Timeout/cancel** không bảo đảm server chưa xử lý request. Với thao tác có side effect, cần idempotency hoặc đối soát trước khi retry.
6. **ResponseBody phải được đóng** trên mọi nhánh; chỉ khi release tài nguyên đúng cách client mới tận dụng được connection pool ổn định.
7. **Quan sát đúng tầng:** phân biệt logical call, cache hit, conditional revalidation, redirect follow-up, connection recovery và kết quả nghiệp vụ.

Hiểu rõ các cơ chế tự động của OkHttp giúp ứng dụng tích hợp dịch vụ cân bằng hiệu năng, tính đúng đắn và bảo mật, đồng thời chẩn đoán được những tình huống mạng bất thường mà chỉ nhìn mã HTTP cuối cùng sẽ dễ bỏ sót.

