# Reverse proxy, tiền tố đường dẫn ngoài và base_path mà Jaeger nhận

Jaeger v2 thường được đặt phía sau reverse proxy hoặc Kubernetes Ingress để dùng chung domain với các ứng dụng nội bộ. Ví dụ người dùng truy cập giao diện tại https://observe.example.com/jaeger/, trong khi proxy chuyển request đến service Jaeger ở mạng nội bộ. Để giao diện hoạt động đầy đủ, cần thống nhất ba yếu tố: tiền tố đường dẫn mà người dùng nhìn thấy, đường dẫn thực tế được proxy gửi đến Jaeger và base path mà ứng dụng dùng khi tạo link, redirect hoặc URL tài nguyên.

Sai lệch giữa các yếu tố này thường tạo ra lỗi như trang HTML mở được nhưng CSS/JavaScript trả 404, API request đi nhầm về root domain, deep link mất tiền tố hoặc redirect sang địa chỉ nội bộ. Cấu hình reverse proxy vì vậy không chỉ là chuyển tiếp HTTP đến đúng host/port; còn phải xác định Jaeger nhận path nào và giao diện tạo URL theo base path nào.

## 1. Reverse proxy trong kiến trúc Jaeger v2

Reverse proxy nhận request từ trình duyệt, áp dụng TLS, routing, rewrite và các chính sách truy cập rồi chuyển request đến Jaeger Query/UI. Jaeger v2 có thể được triển khai cùng các receiver và storage component trong một tiến trình hoặc tách thành các service tùy cấu hình. Proxy thường chỉ cần chuyển tiếp HTTP endpoint phục vụ Query/UI; OTLP ingest endpoint và gRPC endpoint có thể được expose riêng theo nhu cầu.

Luồng truy cập khái quát:

~~~text
Trình duyệt
    |
    | https://observe.example.com/jaeger/
    v
Reverse proxy / Ingress
    |
    | rewrite hoặc giữ nguyên path
    v
Jaeger Query / UI service
    |
    +---- Query API
    |
    +---- Trace storage
~~~

Ví dụ, người dùng gửi request đến đường dẫn ngoài /jaeger/api/.... Proxy có thể bỏ /jaeger trước khi chuyển tiếp, khiến Jaeger nhận /api/...; hoặc giữ nguyên toàn bộ đường dẫn, khiến Jaeger nhận /jaeger/api/.... Hai cách đều có thể hợp lệ nếu cấu hình base path và URL được tạo bởi UI phù hợp.

Không nên giả định cổng HTTP, endpoint path hoặc flag base path giống nhau ở mọi bản dựng Jaeger v2. Hãy xác minh listener và tính năng của đúng distribution đang chạy, sau đó mới viết rule cho proxy.

## 2. Phân biệt external prefix, upstream path và base_path

Các thuật ngữ thường bị dùng lẫn nhau nhưng mô tả các vị trí khác nhau:

| Khái niệm | Ý nghĩa | Ví dụ |
|---|---|---|
| External URL | URL trình duyệt truy cập | https://observe.example.com/jaeger/ |
| External prefix | Tiền tố path xuất hiện ở URL công khai | /jaeger |
| Upstream path | Path mà reverse proxy gửi đến Jaeger | / hoặc /jaeger/ |
| Rewrite/strip prefix | Thao tác thay đổi path trước khi forward | /jaeger/api/search thành /api/search |
| base_path | Prefix mà ứng dụng dùng hoặc mong đợi khi phục vụ URL | /jaeger nếu bản dựng hỗ trợ cấu hình này |
| Forwarded prefix header | Header proxy gửi để thông báo prefix bên ngoài | X-Forwarded-Prefix: /jaeger |

External prefix thuộc không gian URL công khai. Upstream path là request target thực tế mà Jaeger nhận. base_path là cấu hình hoặc ngữ cảnh ứng dụng dùng để hiểu mình được publish dưới prefix nào. Forwarded prefix header chỉ là thông tin proxy truyền đi; ứng dụng phải hỗ trợ và tin cậy header đó thì nó mới có tác dụng.

Đặc biệt, X-Forwarded-Prefix không tự động khiến mọi ứng dụng tạo link đúng. Nếu Jaeger UI hoặc Query server của phiên bản đang dùng không đọc header này, proxy cần rewrite path theo cách phù hợp hoặc dùng cấu hình base path được hỗ trợ.

## 3. Hai chiến lược chuyển tiếp path

Có hai chiến lược chính khi publish Jaeger dưới prefix /jaeger.

**Chiến lược A – proxy bỏ prefix trước khi forward**

Trình duyệt gửi /jaeger/..., proxy bỏ phần /jaeger và Jaeger nhận path như khi chạy ở root, ví dụ / hoặc /api/....

Ưu điểm là upstream không cần biết prefix ngoài nếu UI có thể hoạt động ở root và proxy xử lý mapping đầy đủ. Nhược điểm là các URL tuyệt đối do ứng dụng tạo ra có thể trỏ về / thay vì /jaeger/; khi đó tài nguyên hoặc API request từ trình duyệt vẫn có thể thoát khỏi prefix.

**Chiến lược B – giữ nguyên prefix khi forward**

Proxy gửi /jaeger/... nguyên vẹn đến Jaeger. Cách này chỉ phù hợp khi Jaeger Query/UI được cấu hình hoặc được thiết kế để phục vụ dưới base path tương ứng. Nếu Jaeger chỉ đăng ký route từ root, request có prefix có thể trả 404.

| Tiêu chí | Strip prefix | Preserve prefix |
|---|---|---|
| Path Jaeger nhận | Không còn external prefix | Có external prefix |
| Yêu cầu base path trong ứng dụng | Có thể không cần nếu proxy và UI xử lý đúng | Cần ứng dụng hỗ trợ prefix tương ứng |
| Cấu hình proxy | Rewrite path | Forward path nguyên vẹn |
| Rủi ro thường gặp | Asset/API URL được sinh từ root | Jaeger không nhận route có prefix |
| Cần kiểm tra | Redirect, asset URL, API URL | Route registration và base path |

Chọn một chiến lược nhất quán. Không nên strip prefix ở một số route nhưng giữ prefix ở các route khác nếu không có thiết kế rõ ràng, vì UI có thể tải được trang chính nhưng các request tiếp theo lại đi sang path khác.

## 4. Cấu hình Nginx khi strip prefix

Ví dụ sau publish Jaeger tại /jaeger/ và bỏ prefix trước khi chuyển request đến upstream. Thay hostname và port bằng listener HTTP thực tế của deployment:

~~~nginx
server {
    listen 443 ssl;
    server_name observe.example.com;

    location = /jaeger {
        return 308 /jaeger/;
    }

    location ^~ /jaeger/ {
        proxy_pass http://jaeger-query:16686/;

        proxy_http_version 1.1;
        proxy_set_header Host $host;
        proxy_set_header X-Forwarded-Host $host;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Prefix /jaeger;
    }
}
~~~

Trong Nginx, proxy_pass có phần URI / ở cuối trong location này; URI đó khiến phần path khớp với location /jaeger/ được thay bằng /. Ví dụ:

| Request ngoài | Path upstream |
|---|---|
| /jaeger/ | / |
| /jaeger/api/... | /api/... |
| /jaeger/static/... | /static/... |

Port 16686 chỉ là giá trị minh họa thường gặp trong một số Jaeger deployment; phải thay bằng port HTTP mà Jaeger v2 Query/UI thực sự lắng nghe. Cũng cần xác minh UI của phiên bản đang dùng có thể hoạt động dưới prefix được proxy map hay cần base path/URL public được cấu hình thêm.

Nếu UI trả về asset URL dạng /static/... hoặc API URL dạng /api/..., trình duyệt sẽ gọi root của domain thay vì /jaeger/.... Khi đó chỉ strip prefix ở proxy chưa đủ. Cần cấu hình public/base path được Jaeger hỗ trợ hoặc chọn cách publish khác; không nên sửa HTML bằng response substitution tùy tiện vì các URL có thể xuất hiện trong JavaScript, redirect và API response.

## 5. Cấu hình Nginx khi giữ nguyên prefix

Nếu Jaeger v2 deployment có hỗ trợ base path /jaeger, có thể giữ nguyên prefix khi forward:

~~~nginx
server {
    listen 443 ssl;
    server_name observe.example.com;

    location = /jaeger {
        return 308 /jaeger/;
    }

    location ^~ /jaeger/ {
        proxy_pass http://jaeger-query:16686;

        proxy_http_version 1.1;
        proxy_set_header Host $host;
        proxy_set_header X-Forwarded-Host $host;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Prefix /jaeger;
    }
}
~~~

Ở ví dụ này, proxy_pass không có URI thay thế ở cuối nên Nginx chuyển tiếp path có prefix. Jaeger sẽ nhận /jaeger/.... Điều này chỉ hoạt động nếu route/query UI biết base path tương ứng. Cấu hình base path phải theo đúng flag hoặc schema của release Jaeger v2 đang chạy; không tự thêm một key base_path vào YAML nếu component không hỗ trợ.

Khi ứng dụng có base path riêng, cần bảo đảm giá trị cấu hình khớp với prefix công khai. Nếu cấu hình ứng dụng là /jaeger nhưng proxy lại strip prefix, request path và URL sinh ra có thể bị lặp hoặc thiếu prefix. Hãy xác minh bằng access log ở cả proxy và Jaeger.

## 6. Base path ảnh hưởng đến những URL nào?

Một giao diện web không chỉ có URL trang chủ. Sau khi tải HTML, trình duyệt thường tiếp tục gọi nhiều tài nguyên và API:

- CSS và JavaScript bundles.
- Favicon, font và image.
- Query API để tìm trace, tải trace và lấy metadata.
- Redirect sau đăng nhập hoặc đăng xuất.
- Deep link mở trace cụ thể.
- URL callback nếu có auth proxy hoặc identity provider.
- Link chia sẻ do UI tạo ra.

Nếu trang được mở tại /jaeger/ nhưng JavaScript gọi /api/..., trình duyệt sẽ request https://observe.example.com/api/.... Request này không đi qua location /jaeger/ và có thể nhận 404 hoặc bị route sang ứng dụng khác.

Khi kiểm tra base path, hãy mở Developer Tools của trình duyệt và xem tab Network. Kiểm tra request đầu tiên, asset, API call, redirect và URL cuối cùng sau khi đăng nhập. Một trang HTML trả 200 không đủ chứng minh cấu hình prefix đã đúng.

## 7. Forwarded headers và URL bên ngoài

Khi TLS kết thúc tại reverse proxy, kết nối từ proxy đến Jaeger có thể dùng HTTP nội bộ. Nếu Jaeger cần biết URL công khai là HTTPS, proxy nên truyền thông tin scheme và host bên ngoài qua các header được ứng dụng hỗ trợ.

Các header thường gặp:

| Header | Mục đích |
|---|---|
| Host | Host header được gửi đến upstream |
| X-Forwarded-Host | Host công khai ban đầu |
| X-Forwarded-Proto | Scheme công khai, thường là https |
| X-Forwarded-For | Chuỗi địa chỉ client/proxy |
| X-Forwarded-Prefix | Prefix path công khai nếu proxy sử dụng |

Không phải ứng dụng nào cũng đọc tất cả các header này. Cần kiểm tra tài liệu của Jaeger v2 và middleware/query server trong bản dựng đang chạy để biết header nào được tin cậy.

Chỉ tin forwarded headers từ reverse proxy nằm trong trust boundary. Proxy biên nên ghi đè các header do client tự gửi thay vì chuyển nguyên giá trị không đáng tin cậy. Nếu Jaeger tin X-Forwarded-Proto từ một client bất kỳ, client có thể làm sai scheme hoặc host được dùng trong redirect/logging.

## 8. Redirect, trailing slash và deep link

Nên chọn một URL canonical, ví dụ /jaeger/, và chuyển /jaeger sang URL có dấu slash cuối bằng redirect 308 hoặc 301. Việc nhất quán dấu slash giúp proxy áp dụng rewrite rule rõ ràng và tránh một số URL tương đối được giải quyết khác nhau.

Deep link là URL mở trực tiếp một trace, không đi qua trang chủ trước. Hãy thử:

- Mở trang chủ /jaeger/.
- Refresh trình duyệt khi đang ở một trang con.
- Mở trực tiếp một trace URL đã copy.
- Mở URL trong tab mới hoặc cửa sổ riêng.
- Dùng nút Back/Forward.
- Kiểm tra redirect sau khi xác thực.

Nếu chỉ trang chủ hoạt động còn refresh trang con trả 404, proxy hoặc frontend route fallback có thể chưa được cấu hình đúng. Nếu redirect đưa người dùng về root domain hoặc host nội bộ, hãy kiểm tra forwarded host/proto và base URL được ứng dụng sử dụng.

## 9. Cookie và tích hợp xác thực

Nếu Jaeger UI nằm sau OAuth2 proxy, SSO gateway hoặc một lớp xác thực khác, cookie có thể cần Path phù hợp với prefix công khai. Ví dụ cookie có Path=/ sẽ được gửi rộng hơn phạm vi /jaeger; cookie có Path=/jaeger chỉ được trình duyệt gửi trong path đó và các path con.

Các thuộc tính cần xem xét:

- Path: phải phù hợp với external prefix.
- Secure: cần bật khi truy cập qua HTTPS.
- HttpOnly: hạn chế JavaScript đọc cookie xác thực.
- SameSite: cần tương thích với luồng đăng nhập và callback.
- Domain: tránh đặt phạm vi cookie rộng hơn nhu cầu.

Callback URL của identity provider cũng phải dùng URL công khai, ví dụ https://observe.example.com/jaeger/..., nếu đó là URL được đăng ký. Nếu proxy chuyển tiếp callback đến một path khác, xác thực có thể lặp redirect hoặc trả 404.

Không nên giải quyết lỗi đăng nhập bằng cách tắt CSRF, bỏ xác minh TLS hoặc dùng cookie domain quá rộng. Hãy xác định chính xác request và response nào sai path, host, scheme hoặc cookie scope.

## 10. Reverse proxy trong Kubernetes Ingress

Trong Kubernetes, Ingress Controller hoặc Gateway thường thực hiện TLS termination và path routing đến Service Jaeger. Cần xác định controller đang dùng vì annotation và cú pháp rewrite khác nhau giữa NGINX Ingress, Traefik và Gateway API implementation.

Các điểm cần cấu hình:

1. Host rule trỏ đến domain quan sát.
2. Path prefix /jaeger hoặc /jaeger/.
3. Path rewrite strip prefix hay preserve prefix.
4. Upstream Service và port HTTP chính xác của Jaeger Query/UI.
5. Forwarded headers và trusted proxy behavior.
6. TLS certificate và redirect HTTP sang HTTPS.
7. Read timeout phù hợp với query có thể kéo dài.
8. Request size và connection limits phù hợp.
9. Health check dùng path thực sự được Jaeger hỗ trợ.

Với NGINX Ingress, rewrite thường được điều khiển bằng annotation của controller; với Traefik, có thể dùng middleware StripPrefix hoặc cấu hình tương đương. Không sao chép annotation của một controller sang controller khác vì chúng có thể bị bỏ qua hoặc mang semantics khác.

Nếu dùng Gateway API, kiểm tra PathPrefix match và URLRewrite filter có được controller hỗ trợ không. Hãy xác nhận path sau rewrite bằng access log hoặc một backend test endpoint trong môi trường staging.

## 11. Tách Query/UI khỏi OTLP ingest

Reverse proxy public cho Jaeger UI không nhất thiết phải expose receiver OTLP. OTLP thường được ứng dụng và Collector nội bộ sử dụng; chỉ expose ra ngoài khi có nhu cầu rõ ràng và đã có authentication, TLS, network policy cùng rate limiting phù hợp.

Nên xem xét tách routing:

| Endpoint class | Caller | Chính sách thường dùng |
|---|---|---|
| Query/UI HTTP | Người vận hành, dashboard hoặc client truy vấn | SSO/auth proxy, TLS, access control |
| OTLP gRPC/HTTP receiver | Ứng dụng và Collector | Internal network, mTLS hoặc auth, quota |
| Internal admin/health | Platform monitoring | Chỉ nội bộ hoặc giới hạn theo network policy |

Không route toàn bộ path của Jaeger qua một rule rộng nếu điều đó vô tình public các endpoint nội bộ. Chỉ expose những listener và route cần thiết. Nếu gRPC endpoint được proxy qua HTTP/2, xác minh controller hỗ trợ gRPC upstream và timeout phù hợp; không dùng cấu hình HTTP thông thường mà chưa kiểm tra protocol.

## 12. Bảo mật và chuẩn hóa path

Path rewrite cần được cấu hình rõ ràng để tránh path confusion giữa proxy và upstream. Các tình huống cần xem xét:

- Double slash như /jaeger//api.
- Dot segments như /jaeger/../admin.
- Encoded slash hoặc encoded dot segments.
- Prefix gần giống nhau như /jaeger và /jaeger-old.
- Request không có trailing slash.
- Header X-Forwarded-Prefix do client tự chèn.
- Proxy và upstream chuẩn hóa URL theo quy tắc khác nhau.

Dùng prefix cố định, rule match rõ ràng và chỉ cho phép các path cần thiết. Proxy biên nên loại bỏ hoặc ghi đè forwarded headers từ client. Không dựa vào prefix header để thay thế authorization; path routing không phải cơ chế phân quyền.

## 13. Chẩn đoán lỗi khi Jaeger chạy dưới path prefix

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| Trang chủ trả 200 nhưng CSS/JS 404 | Asset URL được tạo từ root thay vì prefix | Xem Network tab và HTML asset URL |
| UI tải nhưng query API trả 404 | API URL thiếu prefix hoặc proxy rewrite sai | Kiểm tra request path ở browser và upstream access log |
| Upstream trả 404 cho mọi request | Proxy giữ prefix trong khi Jaeger chỉ phục vụ root | Kiểm tra path thực tế Jaeger nhận |
| Redirect về HTTP hoặc host nội bộ | Forwarded proto/host không đúng hoặc không được tin cậy | Kiểm tra Location header và forwarded headers |
| Trang chủ hoạt động nhưng deep link lỗi | Route fallback hoặc base path không đúng | Mở trực tiếp URL trace và refresh trang con |
| /jaeger lỗi nhưng /jaeger/ chạy | Chưa chuẩn hóa trailing slash | Thêm redirect canonical |
| Đăng nhập lặp lại | Cookie Path/Domain hoặc callback URL sai | Kiểm tra Set-Cookie và redirect chain |
| Một ứng dụng khác nhận request Jaeger | Prefix rule không đủ cụ thể hoặc rewrite sai | Kiểm tra rule precedence và location match |
| UI truy cập được nhưng OTLP không nhận | Query/UI route và receiver route khác nhau | Kiểm tra listener, protocol và Service port riêng |
| GRPC query lỗi sau proxy | HTTP/2 hoặc gRPC upstream chưa được cấu hình đúng | Kiểm tra ALPN, protocol, timeout và controller |

## 14. Quy trình kiểm thử end-to-end

Thực hiện kiểm thử sau mỗi thay đổi proxy, Ingress hoặc base path:

1. Gửi request đến URL công khai và xác nhận status/redirect.
2. Kiểm tra path mà proxy forward đến upstream qua access log.
3. Xác nhận Jaeger nhận đúng path theo chiến lược strip hoặc preserve.
4. Mở trang UI và kiểm tra CSS, JavaScript, font, favicon tải thành công.
5. Thực hiện một truy vấn trace để xác nhận API request dùng đúng prefix.
6. Refresh trang con và mở deep link trong tab mới.
7. Kiểm tra redirect sau xác thực và cookie Path/Secure.
8. Nếu có gRPC qua proxy, xác minh HTTP/2 và một RPC thực tế.
9. Kiểm tra OTLP ingest nội bộ vẫn đến đúng receiver sau khi thay đổi routing.
10. Thử path sai hoặc prefix gần giống để bảo đảm không route nhầm service.

Một số lệnh kiểm tra HTTP cơ bản:

~~~bash
curl -I https://observe.example.com/jaeger/
curl -v https://observe.example.com/jaeger/
~~~

Để kiểm tra API, dùng một path query hợp lệ của đúng Jaeger v2 release thay cho endpoint placeholder. So sánh kết quả qua public proxy với request trực tiếp đến upstream trong mạng nội bộ. Không dùng endpoint giả định hoặc port mẫu làm bằng chứng cấu hình đúng.

## 15. Thực hành tốt

- Ghi rõ external prefix, upstream path và base path trong tài liệu triển khai.
- Chọn strip hoặc preserve prefix nhất quán cho tất cả UI/API/static routes.
- Chỉ cấu hình base path bằng flag/schema được Jaeger v2 distribution hỗ trợ.
- Không giả định X-Forwarded-Prefix tự động được Jaeger xử lý.
- Gửi đúng Host, X-Forwarded-Host và X-Forwarded-Proto; chỉ tin header từ proxy đáng tin cậy.
- Kiểm tra asset URL, API URL, redirect, deep link và trailing slash.
- Đặt cookie Path, Secure, HttpOnly và SameSite phù hợp nếu có auth proxy.
- Phân biệt route Query/UI với OTLP ingest và endpoint nội bộ.
- Xác minh Ingress annotation theo controller thực tế.
- Dùng TLS, access control, rate limiting và network policy phù hợp.
- Theo dõi access log cả ở proxy và Jaeger để thấy path trước/sau rewrite.
- Kiểm thử sau mỗi thay đổi bằng browser Network tab và request trực tiếp đến upstream.

## 16. Tóm tắt

Khi publish Jaeger v2 dưới một reverse proxy path như /jaeger/, cần đồng bộ external prefix, upstream path và base path mà Jaeger sử dụng. Proxy có thể strip prefix để Jaeger nhận request từ root, hoặc preserve prefix nếu ứng dụng hỗ trợ base path tương ứng. Forwarded headers giúp truyền thông tin host, scheme và prefix nhưng chỉ có tác dụng khi Jaeger tin cậy và xử lý chúng theo cấu hình của phiên bản đang chạy.

Lỗi thường xuất hiện ở asset URL, API path, redirect, deep link hoặc cookie dù trang chủ trả 200. Hãy kiểm tra request thực tế trong trình duyệt, access log của proxy và path mà upstream nhận; đồng thời tách routing Query/UI khỏi OTLP ingest. Không áp dụng một flag base path hoặc annotation Ingress theo suy đoán: xác minh schema, listener và khả năng của Jaeger v2 distribution rồi kiểm thử end-to-end trước khi triển khai production.
