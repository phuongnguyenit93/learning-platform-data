# Điều chỉnh header chuyển tiếp, đường dẫn ngữ cảnh và chuyển hướng

## 1. Mục tiêu và bối cảnh

Sonatype Nexus Repository thường được đặt sau reverse proxy hoặc load balancer để cung cấp hostname HTTPS ổn định, áp dụng TLS, kiểm soát truy cập mạng và định tuyến tới Nexus upstream. Client truy cập URL công khai; reverse proxy chuyển request tới Nexus trong mạng nội bộ.

Cấu hình sai có thể tạo ra các lỗi khó nhận biết:
- Trang đăng nhập hiển thị nhưng sau login chuyển hướng sang hostname nội bộ.
- URL trong UI, REST response hoặc link tải thiếu context path.
- Nexus redirect sang HTTP dù client truy cập HTTPS.
- UI hoạt động nhưng Maven, npm hoặc Docker client gặp 404/401.
- Static asset/API bị mất prefix do proxy rewrite path.
- Client gửi header giả mạo làm sai thông tin host, scheme hoặc IP.
- Upload/download artifact lớn lỗi do proxy buffering hoặc timeout.

Bài này tập trung vào ba phần cần phối hợp: **forwarded headers**, **context path** và **redirect/base URL** khi Nexus chạy sau reverse proxy. Cần kiểm tra URL của UI, REST API và package clients.

**Phạm vi:** Ví dụ minh họa Nexus Repository 3 sau reverse proxy. Header được tin cậy, cấu hình Base URL/context path và behavior redirect phụ thuộc Nexus version/edition, servlet container và proxy. Ví dụ Nginx chỉ là mẫu khái niệm; đối chiếu tài liệu đúng phiên bản và thử trên staging trước production.

## 2. Kiến trúc và luồng request

Ví dụ hostname công khai là repo.acme.example, reverse proxy lắng nghe HTTPS và chuyển tiếp tới Nexus upstream trong mạng riêng.

```mermaid
flowchart LR
    C["Browser / Maven / npm / Docker client"] -->|"HTTPS repo.acme.example"| P["Reverse proxy / Load balancer"]
    P -->|"HTTP or HTTPS internal hop"| N["Nexus Repository"]
    N -->|"Response / redirect"| P
    P -->|"HTTPS public response"| C
```

Client chỉ biết URL công khai. Nexus cần nhận đúng thông tin request gốc hoặc được cấu hình Base URL/context path chính xác để tạo link và redirect có thể truy cập từ client.

Ví dụ public URL là https://repo.acme.example/nexus/, còn upstream là http://nexus-internal:8081/nexus/. Hai URL khác scheme, host và port nhưng giữ cùng context path. Nếu proxy bỏ prefix /nexus trong khi Nexus vẫn phục vụ path đó, request có thể 404. Nếu Nexus phục vụ root nhưng proxy giữ prefix mà không rewrite đúng, đường dẫn cũng sai.

| Thành phần | Ví dụ | Ý nghĩa |
| --- | --- | --- |
| Public origin | https://repo.acme.example | Scheme, hostname và port client nhìn thấy |
| Public path prefix | /nexus | Context path công khai nếu có |
| Upstream origin | http://nexus-internal:8081 | Địa chỉ proxy kết nối tới Nexus |
| Upstream context path | /nexus hoặc / | Path Nexus thực sự phục vụ |

Không giả định public path và upstream path luôn giống nhau. Quyết định rõ proxy giữ nguyên prefix hay rewrite prefix, sau đó cấu hình Nexus theo cách được version hỗ trợ.

## 3. Forwarded headers dùng để làm gì?

Khi TLS kết thúc ở reverse proxy, request từ proxy tới Nexus có thể dùng HTTP nội bộ. Nếu Nexus chỉ nhìn request upstream, nó có thể nghĩ client truy cập bằng HTTP, host nội bộ và port nội bộ. Proxy có thể chuyển tiếp thông tin request gốc qua header.

| Header | Thông tin thường biểu diễn | Lưu ý |
| --- | --- | --- |
| Host | Host/port trong request tới upstream | Proxy có thể giữ Host gốc hoặc đặt host upstream |
| X-Forwarded-Host | Host công khai ban đầu | Chỉ tin từ proxy đáng tin |
| X-Forwarded-Proto | Scheme gốc, thường là https | Proxy phải ghi đè theo kết nối client thực tế |
| X-Forwarded-Port | Port công khai, thường 443 | Tránh port nội bộ xuất hiện trong redirect |
| X-Forwarded-For | Chuỗi địa chỉ client/proxy | Parse theo danh sách proxy tin cậy |
| X-Forwarded-Prefix | Prefix path công khai trong một số hệ thống | Không mặc định Nexus tự hỗ trợ hoặc sử dụng header này |

Một số nền tảng dùng RFC 7239 Forwarded. Chỉ cấu hình loại header mà Nexus version/proxy integration hỗ trợ. Header có mặt trên request không chứng minh Nexus thực sự đọc hoặc tin nó.

### 3.1. Proxy phải ghi đè header từ client

Client bên ngoài có thể gửi sẵn X-Forwarded-Host, X-Forwarded-Proto hoặc X-Forwarded-For. Nếu proxy chuyển nguyên các giá trị này, attacker có thể tác động URL redirect, log nguồn hoặc quyết định dựa trên host/scheme.

Tại trust boundary:
- Proxy biên phải xóa hoặc ghi đè forwarded headers do client gửi.
- Nếu có nhiều proxy, xác định rõ proxy nào được tin và header nào được append.
- Không để client kết nối trực tiếp upstream Nexus để tự đặt header.
- Firewall/network policy chỉ cho phép proxy được quản lý gọi upstream.
- Kiểm tra redirect và access log với header giả mạo trong staging.

Không tin mọi giá trị trong X-Forwarded-For mặc định. Header có thể chứa nhiều hop; xác định IP client theo danh sách proxy tin cậy và cách proxy append/overwrite.

## 4. Context path trong Nexus

Context path là phần path đứng giữa origin và endpoint ứng dụng. Ví dụ:

```text
https://repo.acme.example/nexus/
                          ^^^^^^
                          context path
```

Nexus Repository có thể được cấu hình phục vụ ở root hoặc dưới context path tùy version/cách triển khai. Tên property, file cấu hình và thời điểm áp dụng phải theo tài liệu Nexus tương ứng; không tự thêm property từ hướng dẫn của bản cũ.

### 4.1. Hai mô hình phổ biến

**Mô hình A — Nexus phục vụ cùng prefix**

Public: https://repo.acme.example/nexus/

Upstream: http://nexus-internal:8081/nexus/

Proxy chuyển tiếp path /nexus/... giữ nguyên. Nexus được cấu hình phục vụ tại context path /nexus.

**Mô hình B — Proxy rewrite prefix**

Public: https://repo.acme.example/nexus/

Upstream: http://nexus-internal:8081/

Proxy loại bỏ /nexus trước khi gửi request tới Nexus root. Response redirect và link trong body vẫn phải được điều chỉnh hoặc Nexus phải được cấu hình Base URL/cơ chế tương ứng để tạo URL công khai đúng. Không giả định rewrite request path một chiều là đủ.

Mô hình giữ nguyên prefix thường dễ suy luận hơn, nhưng lựa chọn cuối phụ thuộc topology và tài liệu Nexus version.

### 4.2. Tránh prefix kép hoặc mất prefix

Các lỗi thường gặp:
- Proxy thêm /nexus trong khi client URL đã có prefix hai lần.
- Proxy strip /nexus nhưng Nexus vẫn mong context path /nexus.
- Nexus redirect về / làm mất prefix.
- Static assets tải từ /static/... thay vì /nexus/static/...
- API endpoint UI gọi đúng nhưng pipeline dùng base URL khác.

Kiểm tra path có slash cuối và không có slash cuối. Reverse proxy cần xử lý redirect từ /nexus sang /nexus/ nhất quán và tránh redirect loop.

## 5. Base URL và forwarded headers ảnh hưởng redirect

Khi Nexus tạo redirect, absolute URL hoặc link trong UI/response metadata, nó cần biết URL mà client có thể truy cập. Thông tin này có thể đến từ request/forwarded headers và cấu hình Base URL theo phiên bản.

Nếu Nexus nhìn request nội bộ http://nexus-internal:8081 nhưng client dùng https://repo.acme.example, redirect có thể trỏ sai scheme, hostname, port hoặc context path.

### 5.1. Bảng URL chuẩn

| Thuộc tính | Giá trị public kỳ vọng |
| --- | --- |
| Scheme | https |
| Host | repo.acme.example |
| Port | 443 hoặc ẩn theo URL chuẩn |
| Context path | /nexus hoặc / |
| Canonical URL | https://repo.acme.example/nexus/ |

Nếu Nexus version có cấu hình Base URL/Force Base URL hoặc tương đương, dùng theo tài liệu để cố định canonical public URL khi phù hợp. Không nhập hostname/port nội bộ. Khi thay DNS/domain/context path, cập nhật và test các link tích hợp.

### 5.2. Kiểm tra redirect response

HTTP response có thể chứa header Location. Khi kiểm tra, quan sát:
- Status code (301/302/303/307/308 tùy luồng).
- Location là relative hay absolute.
- Scheme/host/port có đúng public origin.
- Context path có chính xác.
- Redirect có tạo vòng lặp không.
- Client có gửi credential tới host/path tiếp theo đúng cách không.

Không tự động sửa mọi Location bằng regex chung ở proxy. Redirect có thể chứa path/API semantics riêng; dùng cơ chế proxy/Nexus được tài liệu hỗ trợ và test từng luồng.

## 6. TLS termination và kết nối nội bộ

| Mô hình | Luồng | Điều cần kiểm soát |
| --- | --- | --- |
| TLS termination tại proxy | Client HTTPS → proxy; proxy HTTP → Nexus | Mạng nội bộ tin cậy, forwarded proto đúng, upstream không public |
| TLS end-to-end/re-encryption | Client HTTPS → proxy; proxy HTTPS → Nexus | Certificate upstream, hostname/SNI, trust chain và renewal |

TLS termination tại proxy giảm công việc TLS ở upstream nhưng request nội bộ có thể đi clear-text. Chỉ dùng khi segment nội bộ được bảo vệ phù hợp và policy cho phép. Với môi trường yêu cầu mã hóa end-to-end, bật TLS tới upstream theo hỗ trợ của Nexus và proxy.

Trong cả hai mô hình:
- Public endpoint dùng HTTPS và certificate hợp lệ.
- Nexus upstream không mở trực tiếp ra Internet.
- Proxy xác thực certificate upstream nếu dùng HTTPS; không tắt verify.
- Đồng bộ thời gian hệ thống để log và certificate validation chính xác.
- Quy trình gia hạn certificate kiểm tra cả public và upstream.

Forwarded proto https chỉ mô tả scheme client; nó không tự mã hóa hop nội bộ.

## 7. Ví dụ reverse proxy Nginx

Ví dụ minh họa public /nexus/ được giữ nguyên tới upstream Nexus cũng phục vụ /nexus/. Đây không phải cấu hình mặc định cho mọi instance; thay host/port/context path và kiểm tra hướng dẫn đúng Nexus version.

```nginx
server {
    listen 443 ssl;
    server_name repo.acme.example;

    ssl_certificate     /etc/nginx/tls/repo-fullchain.pem;
    ssl_certificate_key /etc/nginx/tls/repo-private-key.pem;

    location = /nexus {
        return 301 https://repo.acme.example/nexus/;
    }

    location /nexus/ {
        proxy_pass http://nexus-internal:8081;

        proxy_set_header Host              $host;
        proxy_set_header X-Forwarded-Host  $host;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_set_header X-Forwarded-Port  $server_port;
        proxy_set_header X-Forwarded-For   $proxy_add_x_forwarded_for;

        proxy_http_version 1.1;
        proxy_read_timeout 300s;
        proxy_send_timeout 300s;
    }
}
```

Trong ví dụ, proxy_pass không có URI suffix để giữ request URI theo semantics Nginx cho cấu hình này. Phải xác nhận context path Nexus upstream đang phục vụ. Nếu cần strip prefix, cách viết proxy_pass và rewrite sẽ khác; không copy nguyên block này.

### 7.1. Các điểm cần review

- server_name là hostname public chuẩn.
- TLS certificate khớp hostname và có chain đầy đủ.
- Proxy ghi đè forwarded headers.
- Không đặt X-Forwarded-Prefix nếu chưa xác minh Nexus version sử dụng nó.
- proxy_read_timeout/proxy_send_timeout phù hợp artifact lớn và policy.
- Upload buffering, request body size và streaming cần đánh giá theo format/client.
- Upstream port không public.
- Access/error logs không ghi credential.

Nếu reverse proxy nằm sau load balancer khác, $scheme, $host và $server_port tại Nginx có thể phản ánh hop trước chứ không phải client. Xác định trust chain và cấu hình thông tin proto/host từ load balancer tin cậy; không lấy mọi header vô điều kiện.

## 8. Cấu hình context path phía Nexus

Nexus cần biết context path mà nó phục vụ. Property/file chính xác tùy version và packaging; kiểm tra tài liệu cài đặt/networking đúng bản. Một số triển khai Nexus 3 dùng cấu hình context path trong nexus.properties, nhưng không áp dụng tên property hoặc thao tác restart từ tài liệu cũ nếu phiên bản đích khác.

Quy trình an toàn:
1. Ghi Nexus version và cách cài (archive, container, orchestration).
2. Xác định context path hiện tại từ cấu hình/tài liệu đúng version.
3. Quyết định root hay prefix và proxy giữ hay rewrite prefix.
4. Sao lưu cấu hình theo quy trình quản trị.
5. Thay đổi trên staging.
6. Restart/redeploy khi tài liệu yêu cầu.
7. Test UI, REST API, artifact URL và client protocol.
8. Chỉ áp production qua change window.

Không sửa file runtime hoặc environment variable dựa trên tên property suy đoán. Trong container, kiểm tra mount/config injection để tránh sửa file tạm rồi mất khi redeploy.

## 9. Docker/OCI và package clients có yêu cầu riêng

URL UI hoạt động không chứng minh mọi client hoạt động. Maven, npm, NuGet, PyPI, Docker/OCI và Raw có endpoint/protocol riêng.

| Client | Điều cần kiểm tra |
| --- | --- |
| Browser/UI | Login, static assets, navigation và redirect |
| REST API | Base path, authentication, pagination và absolute links |
| Maven | Repository URL, metadata/POM/JAR download và redirect |
| npm | Registry URL, scope mapping, tarball URL trong metadata |
| NuGet | Service index và resource URLs trong response |
| PyPI/pip | Simple index path và artifact links |
| Docker/OCI | Registry host/port, Bearer challenge, token realm và upload path |
| Raw/curl | Repository path, redirect, GET/PUT và checksum |

Với Docker Registry, endpoint/port và Bearer token realm có thể có cấu hình riêng. UI dưới context path không có nghĩa Docker connector tự hoạt động dưới cùng path. Xác minh Docker connector/reverse proxy theo hướng dẫn Nexus Docker format; không ép mọi protocol vào một URL path nếu sản phẩm không hỗ trợ.

### 9.1. Redirect trong package metadata

npm, NuGet và PyPI metadata có thể chứa URL resource/tarball/package download. Nếu Nexus/proxy công bố URL nội bộ hoặc scheme HTTP, client có thể lỗi dù index/service index ban đầu tải được. Kiểm URL trong metadata và log đã redaction.

## 10. Bảo vệ proxy trust boundary

Forwarded headers ảnh hưởng link, redirect và đôi khi audit/logic security. Cần:
- Chỉ proxy trong allowlist network được kết nối upstream.
- Proxy biên ghi đè forwarded headers từ client.
- Nexus không tin forwarded header từ nguồn tùy ý.
- Upstream port không public.
- Validate Host; không cho arbitrary Host tạo absolute link sai.
- Không log Authorization, Cookie hoặc token.
- Audit thay đổi cấu hình proxy và Nexus.

Nếu có CDN/WAF/load balancer nhiều tầng, lập sơ đồ hop và chính sách append/overwrite. Không xác định IP bằng cách chọn phần tử đầu/cuối chuỗi một cách phỏng đoán.

## 11. Kiểm thử redirect và path

### 11.1. Kiểm tra response headers

```bash
curl --head --include \
  https://repo.acme.example/nexus/
```

Theo dõi Location, Server, Content-Length và header phù hợp; không đưa Cookie hoặc Authorization vào báo cáo. HEAD có thể khác GET tùy endpoint.

Để xem redirect đầu tiên, không tự theo redirect:

```bash
curl --silent --show-error --dump-header - --output /dev/null \
  https://repo.acme.example/nexus
```

Dùng --location riêng khi muốn theo chuỗi redirect; ghi nhận từng hop để phát hiện loop hoặc host thay đổi.

### 11.2. Kiểm thử prefix

Kiểm:
- /nexus và /nexus/
- Trang UI và static assets
- REST API endpoint được version công bố
- URL download artifact của repository test
- Resource/tarball URL do package metadata trả về

Nếu context path là root, test tương ứng cho / và endpoint không prefix. Status 200 của trang login không đủ; kiểm nội dung static, authenticated API và artifact bytes.

### 11.3. Kiểm thử forwarded header spoofing

Trong staging, gửi request có forwarded headers giả mạo từ client. Reverse proxy phải ghi đè để Nexus vẫn tạo redirect đúng hostname/scheme public, không phản ánh host giả. Xác minh access log cũng không nhận diện nhầm IP do header không tin cậy.

## 12. Chẩn đoán lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Hướng kiểm tra |
| --- | --- | --- |
| Login xong redirect HTTP | Forwarded proto/Base URL sai | Proto proxy, canonical Base URL và Location |
| Redirect tới hostname nội bộ | Host/X-Forwarded-Host hoặc Base URL sai | Proxy headers, host validation, app config |
| Redirect mất /nexus | Context path không đồng bộ | Nexus context path, proxy rewrite, Base URL |
| URL thành /nexus/nexus/... | Prefix được thêm hai lần | proxy_pass URI, rewrite và context path |
| Redirect loop slash/no slash | Quy tắc proxy/app mâu thuẫn | /nexus vs /nexus/, Location từng hop |
| UI thiếu CSS/JS | Static asset path bị strip/rewrite | Browser network, prefix và base URL |
| REST API 404 sau proxy | API path bị rewrite/sai prefix | API context path, proxy logs và version |
| Maven/npm metadata có nhưng artifact 404 | Resource URL sai | URL trong POM/packument/service index |
| Docker login 401 dù UI login được | Bearer challenge/connector khác | Registry endpoint, realm, service/scope |
| Upload lớn timeout/413 | Proxy body limit/buffering/timeout | Request size, buffering, timeout, storage |
| TLS hostname mismatch | Certificate không khớp public host | SAN, chain, SNI và DNS |
| IP client sai trong audit | X-Forwarded-For chain sai | Trust proxy list, append/overwrite |
| Host giả xuất hiện trong Location | Proxy không overwrite header | Spoof test, host allowlist, proxy config |
| Chỉ một node redirect sai | Proxy/backend config không đồng nhất | Load balancer target, config drift, node logs |

Runbook:
1. Ghi public URL, method, status và Location sau redaction.
2. Ghi Nexus version, context path và proxy/load balancer chain.
3. Xác định request có tới đúng upstream không.
4. So sánh public origin/path với upstream origin/path.
5. Kiểm Host, X-Forwarded-Host, Proto, Port và For tại trust boundary.
6. Xác nhận proxy ghi đè header do client gửi.
7. Kiểm Base URL/context path theo Nexus version.
8. Kiểm từng redirect hop, static asset/API/package URL.
9. Test protocol riêng bằng Maven/npm/NuGet/Docker/Raw client.
10. Thay đổi trên staging, chạy test matrix rồi rollout.
11. Giữ request ID/log đã redaction và cập nhật runbook.

Không khắc phục bằng cách tin arbitrary host, trust mọi forwarded headers hoặc tắt TLS validation.

## 13. Thay đổi cấu hình và triển khai an toàn

Trước khi đổi proxy/context path:
- Xác định owner Nexus, DNS, load balancer, WAF và certificate.
- Ghi URL/path hiện tại và mọi integration client.
- Lưu cấu hình proxy/Nexus đã redaction và backup theo quy trình.
- Chuẩn bị test identity và artifact test.
- Chọn maintenance window nếu cần restart hoặc đổi DNS.
- Có rollback config đã thử và người quyết định rollback.

Sau thay đổi, kiểm UI, login/logout, REST API, package managers, Docker/OCI nếu dùng, Raw download/upload, redirect, TLS và log. Nếu có nhiều proxy node, bảo đảm cùng config/version và reload theo đúng thứ tự.

Khi đổi domain/context path, cập nhật pipeline config, webhook callback URLs, client settings, firewall allowlist, certificate SAN, monitoring probes và tài liệu vận hành. Tránh duy trì hai canonical URL lâu hơn cần thiết nếu gây cache hoặc token scope khác nhau.

## 14. Tình huống thực hành

**Tình huống A.** User vào https://repo.acme.example/nexus/, login thành công nhưng bị chuyển tới http://nexus-internal:8081.

**Đáp án:** Nexus đang thấy origin upstream hoặc Base URL sai. Kiểm forwarded host/proto/port, proxy overwrite và cấu hình Base URL được hỗ trợ. Xác minh Location sau sửa.

**Tình huống B.** UI tải được nhưng CSS/JS trả 404.

**Đáp án:** Public prefix và upstream context path không đồng bộ. Kiểm browser network, proxy path rewrite, Nexus context path và link asset. Test /nexus và /nexus/.

**Tình huống C.** Redirect thành /nexus/nexus/.

**Đáp án:** Prefix bị thêm cả ở proxy và ứng dụng. Chọn một mô hình path rõ, xác nhận upstream path và điều chỉnh rewrite/Base URL trong staging.

**Tình huống D.** Client gửi X-Forwarded-Proto=https nhưng request tới proxy thực tế là HTTP.

**Đáp án:** Proxy biên phải ghi đè header theo kết nối thực tế. Không tin giá trị client tự gửi; kiểm spoofing và log sau proxy.

**Tình huống E.** Maven tải POM từ Nexus nhưng JAR URL trong response dùng hostname nội bộ.

**Đáp án:** Xem resource URL và redirect response; kiểm public Base URL, forwarded host/scheme và proxy rewrite. Kiểm hash/source trước khi kết luận lỗi storage.

**Tình huống F.** Docker login hỏng sau khi đặt Nexus dưới /nexus.

**Đáp án:** Docker connector/registry challenge có routing riêng. Kiểm endpoint/port, realm/service/scope và hướng dẫn Docker reverse proxy của Nexus version; không giả định UI context path áp dụng cho registry.

**Tình huống G.** Access log ghi IP do attacker gửi trong header.

**Đáp án:** Proxy chưa thiết lập trust boundary. Xóa/ghi đè forwarded chain từ client, giới hạn upstream và chỉ tin proxy được quản lý.

## 15. Checklist nghiệm thu

- [ ] Nexus version/edition và topology proxy đã được ghi nhận.
- [ ] Public origin, path prefix và upstream path được mô tả rõ.
- [ ] Context path Nexus khớp cách proxy giữ hoặc rewrite path.
- [ ] Base URL/canonical URL đúng public HTTPS host nếu version dùng cấu hình này.
- [ ] Host, X-Forwarded-Host, Proto, Port và For được xử lý theo trust policy.
- [ ] Proxy biên ghi đè header giả mạo từ client.
- [ ] Nexus upstream chỉ truy cập qua network/proxy được phép.
- [ ] TLS certificate, SAN, chain và renewal được quản lý.
- [ ] Redirect Location đúng scheme/host/port/path, không loop hoặc prefix kép.
- [ ] UI/static assets và REST API hoạt động dưới context path.
- [ ] Maven/npm/NuGet/PyPI/Docker/Raw được test theo protocol sử dụng.
- [ ] Docker connector/Bearer challenge được kiểm tra riêng nếu có.
- [ ] Upload/download lớn, timeout và body-size limit được test.
- [ ] Log không ghi credential và nhận diện client IP theo proxy trust.
- [ ] Có staging test, rollback plan, owner và monitoring sau triển khai.

## 16. Kết luận

Khi Nexus chạy sau reverse proxy, URL client nhìn thấy có thể khác request Nexus nhận ở upstream. Forwarded headers cung cấp thông tin host, scheme, port và client IP; context path xác định prefix ứng dụng; Base URL và redirect quyết định link/Location Nexus trả về. Ba lớp này phải thống nhất với cách proxy giữ hoặc rewrite đường dẫn.

Chỉ tin forwarded headers từ proxy được kiểm soát, ghi đè giá trị client gửi, giữ TLS và hostname hợp lệ, đồng thời kiểm thử từng protocol của repository. Một trang UI trả 200 chưa đủ chứng minh cấu hình đúng: hãy xác minh redirect, static assets, REST API, package download/upload và Docker challenge nếu có. Với cấu hình theo đúng version, staging matrix và rollback plan, Nexus có thể được công bố ổn định qua reverse proxy mà không lộ hostname nội bộ hoặc làm sai URL artifact.

