# Loại trừ yêu cầu có đăng nhập, cookie hoặc Authorization

Nginx proxy cache có thể lưu response từ backend để phục vụ những request sau nhanh hơn và giảm tải cho ứng dụng. Nhưng cache dùng chung giữa nhiều người dùng tạo ra một ranh giới bảo mật quan trọng: response chỉ được chia sẻ khi nội dung thực sự công khai và giống nhau đối với mọi request có cùng cache key.

Request có thông tin đăng nhập thường mang cookie phiên hoặc header `Authorization`. Backend có thể dùng các thông tin này để trả dữ liệu riêng của từng tài khoản, chẳng hạn hồ sơ, đơn hàng, quyền truy cập hoặc cấu hình cá nhân. Nếu Nginx lấy response đã cache của người dùng A để trả cho người dùng B, dữ liệu có thể bị lộ. Nếu Nginx lưu response riêng của A dưới cache key không phân biệt danh tính, một request không đăng nhập hoặc tài khoản khác có thể nhận nhầm nội dung đó.

Bài học thuộc chương **Bộ nhớ đệm** của module **NETWORK_PROXY_NGINX**. Trọng tâm là thiết lập quy tắc loại trừ request có đăng nhập, cookie hoặc Authorization khỏi cache dùng chung, đồng thời bảo đảm response riêng tư không bị lưu sau khi proxy tới backend.

Sau bài học, bạn có thể:

- Giải thích vì sao proxy cache dùng chung có thể làm lộ dữ liệu giữa các phiên người dùng.
- Phân biệt `proxy_cache_bypass` và `proxy_no_cache`, đồng thời biết khi nào phải dùng cả hai.
- Dùng `map` để tạo điều kiện bỏ qua cache khi request có Authorization hoặc cookie.
- Ngăn lưu response có `Set-Cookie` và tôn trọng `Cache-Control` từ backend.
- Thiết kế location công khai và location riêng tư với cache policy khác nhau.
- Kiểm thử bằng curl để xác minh response của người dùng khác nhau không bị dùng chung.
- Quan sát `$upstream_cache_status` và log để phát hiện cache hit sai phạm vi.

## 1. Ranh giới bảo mật của proxy cache

### 1.1. Cache key không tự đại diện cho danh tính người dùng

Nginx xác định một cache entry bằng cache key. Cache key mặc định của proxy cache thường dựa trên scheme, proxy host và request URI. Ví dụ, hai request sau có thể có cùng URL:

~~~http
GET /api/profile HTTP/1.1
Host: app.example.test
Authorization: Bearer token-user-A
~~~

~~~http
GET /api/profile HTTP/1.1
Host: app.example.test
Authorization: Bearer token-user-B
~~~

Nếu cache key không chứa thông tin phân biệt danh tính, cả hai request có thể ánh xạ tới cùng một cache key. Nếu response của A được lưu và request của B được phép đọc entry đó, B có nguy cơ nhận response của A.

Cookie có thể tạo cùng vấn đề:

~~~http
GET /account/orders HTTP/1.1
Cookie: sessionid=session-A
~~~

~~~http
GET /account/orders HTTP/1.1
Cookie: sessionid=session-B
~~~

URL giống nhau nhưng backend trả dữ liệu khác nhau dựa trên session. Không thể coi các response này là một nội dung công khai dùng chung.

### 1.2. Ví dụ luồng rò rỉ dữ liệu

~~~mermaid
sequenceDiagram
    participant A as User A
    participant N as Nginx cache
    participant B as Backend
    participant C as User B
    A->>N: GET /profile + session A
    N->>B: Cache MISS, chuyển request A
    B-->>N: Profile A
    N->>N: Lưu response dưới key /profile
    N-->>A: Profile A
    C->>N: GET /profile + session B
    N->>N: Cache HIT cùng key /profile
    N-->>C: Profile A (sai người nhận)
~~~

Đây là lỗi phân tách dữ liệu giữa các phiên. Hậu quả có thể gồm lộ thông tin cá nhân, dữ liệu giao dịch hoặc nội dung nội bộ. Một response sai cache còn có thể gây sai quyền nếu frontend dựa vào dữ liệu response để quyết định hiển thị chức năng.

### 1.3. Nguyên tắc mặc định

Đối với cache dùng chung:

- Request có Authorization: không đọc cache và không lưu response.
- Request có cookie phiên/đăng nhập: không đọc cache và không lưu response.
- Response thiết lập cookie phiên: không lưu vào shared cache.
- Backend trả Cache-Control private/no-store/no-cache: tôn trọng chính sách đó.
- Endpoint chứa dữ liệu cá nhân: ưu tiên tắt proxy cache hoàn toàn.
- Chỉ cache response công khai khi có hợp đồng rõ ràng rằng nội dung không phụ thuộc danh tính hay trạng thái người dùng.

Không dùng cache key như một cơ chế authorization. Cache key chỉ định danh entry; nó không xác thực user và không thay thế quyền truy cập ở backend.

## 2. Phân biệt proxy_cache_bypass và proxy_no_cache

Hai directive có mục đích khác nhau và thường cần đi cùng nhau khi request cần được loại trừ.

### 2.1. proxy_cache_bypass: không đọc cache

`proxy_cache_bypass` quyết định Nginx có được lấy response từ cache để trả cho request hiện tại hay không. Nếu một điều kiện bypass có giá trị khác rỗng và khác `0`, Nginx bỏ qua cache lookup và gửi request tới upstream.

Ví dụ:

~~~nginx
proxy_cache_bypass $http_authorization;
~~~

Nếu request có header Authorization, Nginx không trả cache hit cho request đó. Tuy nhiên, directive này tự nó không cấm response nhận từ upstream được lưu vào cache.

### 2.2. proxy_no_cache: không lưu response

`proxy_no_cache` quyết định response từ upstream có được ghi vào cache hay không. Nếu một điều kiện có giá trị khác rỗng và khác `0`, response hiện tại không được lưu.

Ví dụ:

~~~nginx
proxy_no_cache $http_authorization;
~~~

Nếu request có Authorization, Nginx vẫn có thể chuyển request tới backend, nhưng response sẽ không được lưu trong cache.

### 2.3. Vì sao phải dùng cả hai?

Chỉ dùng `proxy_cache_bypass` có thể tạo tình huống nguy hiểm:

1. Request A có Authorization nên bỏ qua cache lookup.
2. Nginx chuyển request tới backend và nhận response riêng của A.
3. Không có `proxy_no_cache` nên response đó vẫn có thể được lưu dưới cache key chung.
4. Request B không có Authorization có thể đọc entry vừa lưu nếu cùng key.

Chỉ dùng `proxy_no_cache` cũng chưa đủ:

1. Cache đã có response cũ dưới key của URL.
2. Request A có Authorization nhưng không bypass lookup.
3. Nginx có thể trả response cache hit trước khi proxy tới backend.
4. Điều kiện không lưu response mới không ngăn cache hit cũ.

Vì vậy, với request có thông tin đăng nhập, thường phải cấu hình cả hai:

~~~nginx
proxy_cache_bypass $http_authorization;
proxy_no_cache     $http_authorization;
~~~

Một điều kiện để bỏ qua lookup và một điều kiện để ngăn lưu response. Đây là điểm cốt lõi của bài học.

## 3. Nhận diện Authorization và cookie bằng map

Directive `map` được khai báo trong context `http`. Map tạo biến mới dựa trên giá trị đầu vào và có thể dùng trong các server/location bên dưới.

### 3.1. Bỏ qua cache khi có Authorization

~~~nginx
http {
    map $http_authorization $skip_cache_auth {
        default 1;
        ""      0;
    }

    # Các cấu hình http khác...
}
~~~

- Không có Authorization: biến `$skip_cache_auth` nhận `0`.
- Có Authorization: biến nhận `1`.

Dùng biến này cho cả bypass và no-cache:

~~~nginx
proxy_cache_bypass $skip_cache_auth;
proxy_no_cache     $skip_cache_auth;
~~~

Map trả về giá trị tường minh `0` hoặc `1` nên dễ đọc và tránh nhầm lẫn khi kiểm tra điều kiện.

### 3.2. Bỏ qua cache khi có bất kỳ cookie nào

Cách an toàn và đơn giản nhất cho một location cache công khai là bỏ qua cache nếu request có Cookie:

~~~nginx
http {
    map $http_cookie $skip_cache_cookie {
        default 1;
        ""      0;
    }
}
~~~

Khi browser gửi bất kỳ cookie nào, request sẽ bypass cache và response cũng không được lưu nếu dùng biến này trong `proxy_no_cache`. Cách này có thể làm giảm cache hit cho cookie phân tích hoặc tùy chọn giao diện, nhưng tránh phải đoán cookie nào có ý nghĩa xác thực.

Áp dụng:

~~~nginx
proxy_cache_bypass $skip_cache_cookie;
proxy_no_cache     $skip_cache_cookie;
~~~

### 3.3. Chỉ loại trừ cookie phiên đã biết

Nếu hệ thống có hợp đồng rõ ràng và đã kiểm kê các cookie, có thể chỉ bypass khi cookie phiên xuất hiện. Ví dụ cookie tên `sessionid`:

~~~nginx
http {
    map $cookie_sessionid $skip_cache_session {
        default 1;
        ""      0;
    }
}
~~~

Cách này chỉ an toàn khi các cookie khác chắc chắn không làm thay đổi response được cache. Nếu ứng dụng còn dùng `auth_token`, `refresh_token` hoặc cookie phiên khác, phải bổ sung chúng hoặc dùng chính sách bỏ qua mọi Cookie.

Không mặc định cho rằng cookie có tên không quen thuộc là cookie vô hại. Backend có thể sử dụng cookie để chọn tenant, locale, entitlement hoặc nội dung cá nhân hóa.

### 3.4. Kết hợp nhiều điều kiện

Các biến có thể được đưa trực tiếp thành nhiều tham số:

~~~nginx
proxy_cache_bypass $skip_cache_auth $skip_cache_cookie;
proxy_no_cache     $skip_cache_auth $skip_cache_cookie;
~~~

Chỉ cần một điều kiện bật, request bỏ qua cache lookup và response không được lưu. Có thể bổ sung điều kiện theo header khác nếu ứng dụng có thêm cơ chế xác thực.

Lưu ý `map` phải đặt trong `http`, không đặt trực tiếp trong `server` hoặc `location`. Biến map được đánh giá khi sử dụng; không cần tạo một map riêng cho từng location nếu nhiều location dùng cùng policy.
## 4. Ngăn lưu response có Set-Cookie

### 4.1. Set-Cookie thường biểu thị trạng thái riêng

Backend có thể gửi `Set-Cookie` để tạo hoặc cập nhật session:

~~~http
HTTP/1.1 200 OK
Set-Cookie: sessionid=abc123; Path=/; HttpOnly; Secure; SameSite=Lax
Content-Type: application/json
~~~

Response như vậy thường gắn với quá trình đăng nhập, gia hạn session hoặc trạng thái riêng của client. Không nên lưu nó trong shared cache để phục vụ người dùng khác.

Nginx mặc định xử lý header `Set-Cookie` của upstream như một header ngăn response được cache. Có thể bổ sung điều kiện tường minh trong `proxy_no_cache` để policy dễ nhìn thấy:

~~~nginx
proxy_no_cache $upstream_http_set_cookie;
~~~

`$upstream_http_set_cookie` là biến chứa giá trị header Set-Cookie nhận từ upstream. Khi upstream gửi cookie, response đó không được lưu.

### 4.2. Không vô hiệu hóa cơ chế bảo vệ của response header

Nginx mặc định xem xét các header như `Cache-Control`, `Expires`, `Set-Cookie`, `Vary` và `X-Accel-Expires` khi quyết định cache response. Backend có thể trả:

~~~http
Cache-Control: private
~~~

hoặc:

~~~http
Cache-Control: no-store
~~~

hoặc:

~~~http
Cache-Control: no-cache
~~~

Các chỉ thị này mang ý nghĩa khác nhau nhưng đều cần được tôn trọng theo cache policy của ứng dụng. Không thêm cấu hình như:

~~~nginx
# Không dùng để ép lưu response riêng tư:
proxy_ignore_headers Cache-Control Set-Cookie;
~~~

Việc bỏ qua các header này có thể khiến response mà backend đánh dấu riêng tư hoặc không được lưu lại bị ghi vào shared cache. Chỉ dùng `proxy_ignore_headers` khi đã phân tích đầy đủ semantics và có lý do kỹ thuật rõ ràng.

### 4.3. Set-Cookie không thay thế request bypass

`Set-Cookie` chỉ xuất hiện trong response từ upstream. Nó có thể ngăn lưu response hiện tại, nhưng không thể ngăn Nginx trả một cache hit đã tồn tại trước khi request tới backend.

Vì vậy:
- Dùng request header/cookie để quyết định bypass lookup.
- Dùng cùng điều kiện để ngăn lưu response của request có danh tính.
- Dùng `$upstream_http_set_cookie` như một lớp bảo vệ bổ sung cho response.
- Tắt cache ở endpoint login/logout/session nếu endpoint có semantics xác thực.
## 5. Chọn phạm vi cookie cần bypass

### 5.1. Bỏ qua mọi cookie là lựa chọn an toàn mặc định

Map dùng `$http_cookie` loại trừ mọi request có Cookie. Đây là lựa chọn phù hợp khi chưa có danh sách đầy đủ cookie và chưa chứng minh được cookie nào không ảnh hưởng nội dung response.

Ví dụ cookie phân tích, lựa chọn ngôn ngữ hoặc theme có thể chỉ thay đổi giao diện. Nhưng backend cũng có thể dùng cookie để xác định tenant, quyền truy cập, experiment cohort hoặc trạng thái đăng nhập. Nếu không có hợp đồng rõ ràng, không tự suy đoán rằng cookie đó an toàn để chia sẻ.

### 5.2. Chỉ bỏ qua cookie xác thực khi đã kiểm kê

Nếu cần giữ cache hit cho request mang cookie không nhạy cảm, có thể tạo map chỉ nhận diện cookie phiên cụ thể. Ví dụ:

~~~nginx
map $http_cookie $skip_cache_session {
    default 0;
    ~*(^|;\s*)(sessionid|auth_token|refresh_token)= 1;
}
~~~

Trong ví dụ, request có một trong các cookie tên `sessionid`, `auth_token` hoặc `refresh_token` sẽ bypass cache. Hãy thay tên bằng cookie thật mà ứng dụng dùng.

Cách này có rủi ro nếu bỏ sót cookie khác có thể làm thay đổi response. Cookie name trong giao thức có tính phân biệt chữ hoa/chữ thường; regex `~*` ở ví dụ không phân biệt hoa/thường, do đó có thể nhận diện rộng hơn tên cookie chuẩn. Nếu cần so khớp chính xác, dùng regex phân biệt hoa/thường hoặc map theo biến `$cookie_<name>` riêng cho từng cookie đã biết.

Không dùng regex nhận diện một vài cookie làm bằng chứng rằng mọi cookie còn lại đều công khai. Hãy kiểm thử backend với từng loại cookie và từng nhóm user trước khi giảm phạm vi bypass.

### 5.3. Các dạng xác thực khác

Authorization và Cookie không phải toàn bộ cơ chế nhận diện user. Ứng dụng có thể dùng:
- Header API key riêng như `X-API-Key`.
- Header tenant hoặc identity do gateway trước đó thêm.
- Client certificate/mTLS.
- Token trong query string (cần tránh thiết kế này vì token có thể lọt vào URL, log và history).
- Session được xác định qua hostname hoặc đường dẫn riêng.

Nếu một trong các tín hiệu đó làm response khác nhau theo danh tính, cần loại trừ request tương ứng khỏi shared cache hoặc tắt cache ở location. Ví dụ với API key:

~~~nginx
map $http_x_api_key $skip_cache_api_key {
    default 1;
    ""      0;
}

proxy_cache_bypass $skip_cache_api_key;
proxy_no_cache     $skip_cache_api_key;
~~~

Nếu Nginx xác thực client certificate, cần policy riêng cho location phụ thuộc danh tính certificate; không mặc định cache chung chỉ vì request không có Authorization hoặc Cookie.

## 6. Cache-Control, Vary và response riêng tư

### 6.1. Header Cache-Control từ backend

Backend nên đánh dấu response chứa dữ liệu riêng tư:

~~~http
Cache-Control: private, no-store
~~~

- `private`: response dành cho cache riêng của một user, không dành cho shared cache.
- `no-store`: không lưu response trong cache.
- `no-cache`: có thể lưu nhưng phải revalidate trước khi dùng lại; không có nghĩa “không được lưu”.
- `public`: cho phép shared cache lưu trong những điều kiện phù hợp, nhưng không tự chứng minh response thực sự giống nhau cho mọi user.

Với dữ liệu nhạy cảm, `private, no-store` thường là lựa chọn rõ ràng. Nginx proxy cache mặc định xử lý Cache-Control từ upstream; không bỏ qua các header đó để ép cache.

### 6.2. Vary không phải ranh giới authorization

Header `Vary` cho cache biết response phụ thuộc vào request header nào, ví dụ `Accept-Encoding`. Backend có thể trả `Vary: Cookie` hoặc `Vary: Authorization`, nhưng không nên dựa vào Vary như lớp bảo vệ duy nhất cho dữ liệu đăng nhập.

Vary có thể làm tăng số lượng cache variant, khó kiểm soát purge và không thay thế việc loại trừ credential khỏi shared cache. Không cấu hình `proxy_ignore_headers Vary` cho response có thể phụ thuộc header. Hãy dùng bypass/no-cache hoặc tắt cache cho endpoint riêng tư.

### 6.3. Không tự thêm Cache-Control public cho response có danh tính

Tránh áp dụng header ép cache chung như:

~~~nginx
# Không đặt tùy tiện cho endpoint có dữ liệu riêng tư:
add_header Cache-Control "public, max-age=300";
~~~

Header này có thể khiến browser, CDN hoặc intermediary cache khác hiểu response được phép chia sẻ. Cache policy phải dựa trên semantics của dữ liệu và phải nhất quán giữa Nginx, backend và CDN.

### 6.4. Authorization có thể không phải header duy nhất

Map `$http_authorization` nhận diện header Authorization. Nếu backend còn tin một header nội bộ như `X-Authenticated-User`, hãy xác định header đó được tạo bởi gateway đáng tin cậy hay do client có thể giả mạo. Nếu header ảnh hưởng nội dung, nó cũng phải được đưa vào cache policy. Trước khi proxy, gateway nên xóa header identity do client tự gửi rồi thiết lập giá trị đã xác thực.

## 7. Tổ chức location công khai và riêng tư

Một thiết kế dễ kiểm tra là tách URL công khai và URL riêng tư:

~~~nginx
server {
    # Nội dung catalog công khai có thể cache với điều kiện loại trừ.
    location ^~ /public/catalog/ {
        proxy_pass http://public_api;

        proxy_cache public_cache;
        proxy_cache_bypass $skip_cache_auth $skip_cache_cookie;
        proxy_no_cache
            $skip_cache_auth
            $skip_cache_cookie
            $upstream_http_set_cookie;
    }

    # Profile, orders, settings và session luôn đi tới backend.
    location ^~ /private/ {
        proxy_cache off;
        proxy_pass http://private_api;
        proxy_set_header Authorization $http_authorization;
        proxy_set_header Cookie $http_cookie;
    }

    # Endpoint thay đổi trạng thái xác thực luôn không cache.
    location = /login {
        proxy_cache off;
        proxy_pass http://auth_api;
    }

    location = /logout {
        proxy_cache off;
        proxy_pass http://auth_api;
    }

    location ^~ /auth/ {
        proxy_cache off;
        proxy_pass http://auth_api;
    }
}
~~~

Đây là snippet minh họa các location trong một server đã khai báo upstream tương ứng. Trong cấu hình thật, không cần thiết lập lại header Authorization/Cookie nếu proxy module đang chuyển tiếp chúng theo mặc định; chỉ khai báo tường minh khi chính sách header của hệ thống yêu cầu. Không xóa credential trước khi backend cần xác thực.

### 7.1. Public endpoint phải thực sự công khai

Một URL có chữ `/public/` không tự biến response thành dữ liệu công khai. Backend phải bảo đảm response không thay đổi theo user, session, tenant, quyền hoặc cookie. Nếu một query parameter hoặc header làm thay đổi dữ liệu, cần đưa nó vào cache key khi semantics được thiết kế cho cache, hoặc bypass cache nếu nó mang danh tính.

### 7.2. Không bật cache ở cấp server một cách vô thức

Nếu cấu hình cache được đặt ở context rộng, hãy rà soát mọi location con và endpoint xác thực. Nên bật `proxy_cache` tại các location có hợp đồng dữ liệu công khai cụ thể. Với endpoint riêng tư, `proxy_cache off` giúp thể hiện rõ policy và tránh kế thừa cấu hình cache ngoài ý muốn.

### 7.3. Không dùng cache key để thay thế quyền truy cập

Thêm `$http_authorization` hoặc `$cookie_sessionid` vào cache key không phải phương án mặc định để cache dữ liệu riêng tư. Token/cookie có thể xuất hiện trong cache diagnostics, tạo rất nhiều entry, kéo dài vòng đời dữ liệu cá nhân và làm việc purge khó hơn. Với dữ liệu theo user, ưu tiên không dùng shared cache; nếu có yêu cầu cache riêng, cần thiết kế private cache riêng theo danh tính, vòng đời và cơ chế bảo vệ cụ thể.
## 8. Cấu hình mẫu cho cache nội dung công khai

Ví dụ sau dành cho endpoint công khai có thể chia sẻ giữa mọi người dùng. Request có Authorization hoặc bất kỳ Cookie nào sẽ bỏ qua cache lookup; response của chúng không được lưu. Response có Set-Cookie cũng không được lưu.

~~~nginx
http {
    proxy_cache_path /var/cache/nginx/public
        levels=1:2
        keys_zone=public_cache:100m
        max_size=2g
        inactive=30m
        use_temp_path=off;

    map $http_authorization $skip_cache_auth {
        default 1;
        ""      0;
    }

    # Chính sách an toàn: có bất kỳ Cookie nào thì không dùng shared cache.
    map $http_cookie $skip_cache_cookie {
        default 1;
        ""      0;
    }

    upstream public_api {
        server 10.60.0.21:8080;
        server 10.60.0.22:8080;
    }

    server {
        listen 443 ssl;
        http2 on;
        server_name api.example.test;

        ssl_certificate     /etc/nginx/tls/api.fullchain.pem;
        ssl_certificate_key /etc/nginx/tls/api.key;

        location /public/catalog/ {
            proxy_pass http://public_api;

            proxy_cache public_cache;
            proxy_cache_key "$scheme|$host|$request_uri";
            proxy_cache_methods GET HEAD;
            proxy_cache_valid 200 10m;
            proxy_cache_lock on;

            proxy_cache_bypass $skip_cache_auth $skip_cache_cookie;
            proxy_no_cache
                $skip_cache_auth
                $skip_cache_cookie
                $upstream_http_set_cookie;

            add_header X-Cache-Status $upstream_cache_status always;
        }

        location ^~ /account/ {
            proxy_cache off;
            proxy_pass http://public_api;
        }

        location ^~ /auth/ {
            proxy_cache off;
            proxy_pass http://public_api;
        }
    }
}
~~~

Các IP, domain và đường dẫn certificate chỉ là giá trị minh họa. Cấu hình `proxy_cache_path` và `map` nằm trong `http`; `proxy_cache` cùng bypass/no-cache được đặt trong location phục vụ nội dung công khai.

### 8.1. Vì sao cache key có host?

~~~nginx
proxy_cache_key "$scheme|$host|$request_uri";
~~~

Cache key bao gồm scheme, host và URI. Điều này giúp tránh hai virtual host dùng cùng cache zone và cùng URI nhưng có nội dung công khai khác nhau bị dùng chung entry.

Cache key này không chứa Authorization hoặc session cookie vì chính sách yêu cầu request mang danh tính phải bypass và không lưu. Không thêm token thô vào cache key để “sửa” lỗi phân tách phiên: token là bí mật, có thể tạo lượng cache entry rất lớn, khó purge và làm lộ credential qua công cụ quan sát hoặc tên file/cache diagnostics.

### 8.2. Vì sao endpoint đăng nhập tắt cache hoàn toàn?

Các endpoint đăng nhập, đăng xuất, refresh token, session và dữ liệu tài khoản thường có semantics riêng. Chúng có thể thay đổi trạng thái xác thực hoặc trả dữ liệu khác nhau theo user. Dùng `proxy_cache off` tại location riêng giúp policy rõ ràng và tránh phụ thuộc vào việc mọi request đều gửi đúng header/cookie.

Nếu endpoint đăng nhập nằm dưới prefix khác, tạo location phù hợp với route thực tế. Kiểm tra exact path như `/login` và `/logout` nếu chúng không nằm trong `/auth/`.

### 8.3. Phạm vi của hai điều kiện loại trừ

Trong ví dụ:
- Request không có Authorization và không có Cookie có thể tra cache.
- Request có Authorization hoặc Cookie đi thẳng tới upstream.
- Response của request có Authorization hoặc Cookie không được lưu.
- Response có Set-Cookie không được lưu.
- Endpoint đăng nhập và dữ liệu tài khoản không dùng cache dù request không có credential.

Các directive này áp dụng tại location. Nếu có location con, regex location hoặc internal redirect, kiểm tra xem cache policy nào thực sự có hiệu lực cho request cuối cùng.
## 9. Kiểm thử để chứng minh không rò dữ liệu

Kiểm thử cache riêng tư cần dùng ít nhất hai danh tính độc lập và một request không đăng nhập. Chỉ kiểm tra response status là chưa đủ; phải so sánh body và trạng thái cache.

### 9.1. Tạo cache hit cho nội dung công khai

Gửi cùng request công khai hai lần:

~~~bash
curl -i https://api.example.test/public/catalog/item-1
curl -i https://api.example.test/public/catalog/item-1
~~~

Kỳ vọng:
- Lần đầu thường là `MISS`.
- Lần sau có thể là `HIT` nếu response được phép cache và chưa hết hạn.
- Body hai lần giống nhau vì endpoint được xác định là công khai.
- Header `X-Cache-Status` chỉ nên bật trong môi trường kiểm thử hoặc được giới hạn theo chính sách vận hành.

Nếu response từ backend có `Cache-Control: private`, `no-store`, `no-cache` hoặc `Set-Cookie`, kết quả có thể không trở thành HIT; đó là hành vi cần thiết theo chính sách response.

### 9.2. Gửi request có Authorization

~~~bash
curl -i \
  -H "Authorization: Bearer token-user-A" \
  https://api.example.test/public/catalog/item-1
~~~

Kỳ vọng: request bypass cache lookup và được chuyển tới backend. Với map đã cấu hình, `$skip_cache_auth` bằng `1` nên cache status thường thể hiện `BYPASS`.

Gửi request với danh tính khác:

~~~bash
curl -i \
  -H "Authorization: Bearer token-user-B" \
  https://api.example.test/public/catalog/item-1
~~~

Kỳ vọng: request B cũng bypass. Nếu backend trả nội dung cá nhân hóa, body của B phải đúng với B và không trùng nhầm response A do cache.

### 9.3. Gửi request có cookie phiên

~~~bash
curl -i \
  -H "Cookie: sessionid=session-A" \
  https://api.example.test/public/catalog/item-1

curl -i \
  -H "Cookie: sessionid=session-B" \
  https://api.example.test/public/catalog/item-1
~~~

Với chính sách bỏ qua mọi Cookie, cả hai request đều bypass cache. Không yêu cầu cookie phải có tên cụ thể mới bị loại trừ.

### 9.4. Kiểm tra response có Set-Cookie

Dùng endpoint test được backend cấu hình để phát Set-Cookie:

~~~bash
curl -i https://api.example.test/public/catalog/session-check
~~~

Kỳ vọng response có `Set-Cookie` không được lưu vào shared cache. Gọi lại request và kiểm tra cache status/body; không được nhận lại session cookie của request trước do cache hit.

### 9.5. Kiểm tra endpoint riêng tư

~~~bash
curl -i \
  -H "Authorization: Bearer token-user-A" \
  https://api.example.test/private/profile
~~~

Kỳ vọng: endpoint private luôn tới backend và không dùng cache. Kiểm tra response của hai user, bao gồm profile, quyền và dữ liệu cá nhân. Không dựa vào việc request có gửi credential hay không để quyết định bật cache cho endpoint này.

### 9.6. Ma trận kiểm thử

| Request | Bypass lookup | Lưu response | Kết quả mong đợi |
|---|---:|---:|---|
| GET công khai, không cookie/auth | Không | Có thể | MISS lần đầu, HIT sau đó |
| GET có Authorization | Có | Không | Backend trả response đúng danh tính |
| GET có Cookie phiên | Có | Không | Backend trả response đúng session |
| GET có cookie bất kỳ với map an toàn | Có | Không | Không chia sẻ cache |
| Response upstream có Set-Cookie | Phụ thuộc request | Không | Không lưu session cookie |
| Backend trả Cache-Control private/no-store | Phụ thuộc request | Không | Tôn trọng header backend |
| Endpoint `/private/` | Không dùng cache | Không | Luôn gọi backend |
| Endpoint login/logout | Không dùng cache | Không | Không lưu trạng thái xác thực |

Đừng chỉ xác nhận `BYPASS`. Hãy xác nhận body đúng user, không có cache hit và request kế tiếp không nhận nội dung vừa được trả cho user trước.
## 10. Logging và quan sát mà không lộ credential

Có thể ghi cache status và cờ bypass mà không ghi token/cookie:

~~~nginx
log_format cache_audit
    'time=$time_iso8601 host=$host request="$request" '
    'status=$status cache=$upstream_cache_status '
    'skip_auth=$skip_cache_auth '
    'skip_cookie=$skip_cache_cookie '
    'upstream=$upstream_addr '
    'request_time=$request_time';

access_log /var/log/nginx/cache-audit.log cache_audit;
~~~

Các trường hữu ích:
- `$upstream_cache_status`: trạng thái cache như MISS, HIT, BYPASS, EXPIRED, STALE, UPDATING hoặc REVALIDATED.
- `$skip_cache_auth`: request có Authorization theo map hay không.
- `$skip_cache_cookie`: request có Cookie theo map hay không.
- `$upstream_addr`: backend nhận request.
- `$status` và `$request_time`: HTTP status và thời gian xử lý.

Không ghi `$http_authorization`, `$http_cookie`, token, session ID hoặc toàn bộ request headers vào access log. Không đưa credential vào cache key, metric label hoặc trace attribute. Nếu cần correlation, dùng request ID ngẫu nhiên không mang thông tin xác thực.

`X-Cache-Status` hữu ích trong lab nhưng có thể tiết lộ trạng thái cache nội bộ. Trong production, cân nhắc bỏ response header này hoặc chỉ hiển thị cho mạng vận hành đáng tin cậy.

## 11. Chẩn đoán lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| Request có Authorization vẫn nhận HIT | Bypass condition không nằm ở location được chọn hoặc map sai | `nginx -T`, log cờ skip và cache status |
| Request A tạo response, B nhận body A | Thiếu bypass lookup hoặc cache key dùng chung cho response cá nhân hóa | Kiểm tra cả `proxy_cache_bypass` và `proxy_no_cache` |
| Request có credential bypass nhưng response vẫn xuất hiện trong cache sau đó | Có bypass nhưng thiếu no-cache condition | Kiểm tra `proxy_no_cache` và điều kiện map |
| Request không credential nhận dữ liệu cũ của user | Entry cá nhân đã được lưu dưới key chung | Purge/clear cache theo quy trình và rà soát cache policy |
| Response có Set-Cookie bị cache | Đã bỏ qua xử lý Set-Cookie hoặc thiếu guard bổ sung | Kiểm tra `proxy_ignore_headers` và `$upstream_http_set_cookie` |
| Backend trả private/no-store nhưng Nginx vẫn cache | Header bị ignore hoặc policy override | Kiểm tra `proxy_ignore_headers`, config include và upstream response |
| Cookie phân tích cũng làm giảm cache hit | Map loại trừ mọi Cookie | Xác định cookie có thực sự vô hại trước khi cho phép cache |
| API key không bị bypass | Chưa map header API key | Thêm điều kiện cho header xác thực thực tế |
| Endpoint login bị cache khi không có cookie | Endpoint không nằm trong location private/auth | Thêm exact/prefix location với `proxy_cache off` |
| Cache status không như kỳ vọng | Cache key, method, TTL, response header hoặc location khác đang áp dụng | `nginx -T`, response headers, cache log |

Nếu phát hiện cache đã từng trả dữ liệu sai user, cần xử lý cả cache entry hiện có và các tầng cache khác như CDN, browser hoặc reverse proxy tiếp theo. Sửa cấu hình mới không tự xóa dữ liệu đã lưu từ trước; purge theo quy trình đã kiểm soát, rồi kiểm thử lại bằng các danh tính độc lập.
## 12. Checklist triển khai

Trước khi bật shared cache:

1. Endpoint có thực sự công khai và response có giống nhau cho mọi user không?
2. Có request Authorization không? Đã map và bypass lookup chưa?
3. Có cookie phiên hoặc cookie ảnh hưởng response không? Chính sách loại trừ có bao phủ đủ không?
4. Đã dùng cả `proxy_cache_bypass` và `proxy_no_cache` chưa?
5. Response có Set-Cookie được ngăn lưu không?
6. Backend có trả Cache-Control private/no-store/no-cache đúng semantics không?
7. Có vô tình dùng `proxy_ignore_headers` để bỏ qua header bảo vệ không?
8. Login, logout, refresh token, session và profile có cache off không?
9. API key, mTLS, tenant header hoặc auth mechanism khác có ảnh hưởng response không?
10. Cache key có tách host và URI phù hợp không?
11. Có ghi token/cookie vào log, trace, metric hoặc cache key không?
12. Đã test user A, user B và anonymous trên cùng URL chưa?
13. Đã kiểm tra cache status và body, không chỉ HTTP status chưa?
14. Đã xem xét CDN/browser cache phía trước hoặc sau Nginx chưa?
15. Có quy trình purge cache entry cũ nếu phát hiện rò rỉ không?

## 13. Bài tập thực hành và tự kiểm tra

1. Vì sao hai request cùng URL nhưng khác Authorization có thể nhận cùng cache entry?
2. Giải thích sự khác nhau giữa `proxy_cache_bypass` và `proxy_no_cache`.
3. Mô tả tình huống chỉ dùng bypass nhưng response của user A vẫn bị lưu vào cache.
4. Mô tả tình huống chỉ dùng no-cache nhưng request user B vẫn nhận cache hit cũ.
5. Viết map để request có Authorization nhận giá trị bypass là 1.
6. Viết map để bất kỳ Cookie nào cũng bị loại trừ khỏi shared cache.
7. Khi nào có thể chỉ loại trừ cookie session đã biết? Rủi ro khi bỏ sót cookie là gì?
8. Vì sao `Set-Cookie` từ upstream cần ngăn response được lưu?
9. Phân biệt `Cache-Control: private`, `no-store` và `no-cache`.
10. Vì sao `Vary: Cookie` không nên là lớp bảo vệ authorization duy nhất?
11. Vì sao không nên thêm token thô vào `proxy_cache_key`?
12. Viết cấu hình location công khai dùng cache nhưng bypass/no-cache khi có credential.
13. Viết location private/login/logout dùng `proxy_cache off`.
14. Một API dùng `X-API-Key` thay Authorization. Cần bổ sung map nào?
15. Một service dùng mTLS để nhận diện client. Vì sao request không có cookie vẫn có thể là dữ liệu riêng tư?
16. User A đăng nhập, gọi `/profile`, sau đó user B gọi cùng URL. Thiết kế test để chứng minh body không bị dùng chung.
17. Request có cookie phân tích nhưng không có session. Vì sao chính sách bypass mọi cookie vẫn có thể hợp lý?
18. Backend trả `Cache-Control: private, no-store` nhưng Nginx cache response. Những directive nào cần kiểm tra?
19. Vì sao không nên cấu hình `proxy_ignore_headers Cache-Control Set-Cookie` một cách tùy tiện?
20. Đọc access log có `$upstream_cache_status` và các cờ skip. Làm thế nào xác định request có credential đã bypass?
21. Sau khi sửa cấu hình, vì sao vẫn cần purge cache entry cũ?
22. Nếu CDN phía trước Nginx cache response riêng tư, cấu hình Nginx đúng đã đủ bảo vệ chưa?
23. Một location public có regex location khác xử lý URL. Làm thế nào xác định cache policy thực sự được áp dụng?
24. Thiết kế ma trận test gồm anonymous, hai session, hai bearer token, Set-Cookie, private/no-store và cache hit.
25. Giải thích vì sao dữ liệu theo user thường nên đi qua location không dùng shared cache.

Khi hoàn tất lab, lưu lại **request URL**, **danh tính thử nghiệm (A/B/anonymous)**, **cờ bypass**, **cache status**, **HTTP status**, **Cache-Control**, **Set-Cookie** và **body nhận được**. Không lưu token hoặc session ID thật vào báo cáo. Mục tiêu là chứng minh request mang danh tính luôn được xử lý theo policy riêng và không thể nhận response của người dùng khác từ shared cache.
