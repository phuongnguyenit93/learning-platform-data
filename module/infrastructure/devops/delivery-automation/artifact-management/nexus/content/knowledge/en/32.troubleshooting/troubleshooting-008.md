# Xử lý lỗi chứng chỉ, chuyển hướng và xác thực qua reverse proxy

Sonatype Nexus Repository thường được đặt sau reverse proxy để cung cấp một hostname HTTPS ổn định cho giao diện quản trị, Maven, npm, Docker và các pipeline CI/CD. Reverse proxy có thể kết thúc TLS, chuyển tiếp request đến Nexus, chuẩn hóa hostname/port và tích hợp với hệ thống xác thực tập trung. Khi cấu hình không đồng nhất, client có thể gặp lỗi chứng chỉ, bị chuyển hướng về HTTP hoặc port nội bộ, lặp vòng đăng nhập, nhận `401 Unauthorized`/`403 Forbidden`, hoặc upload artifact bị timeout.

Các lỗi này thường liên quan đến một trong ba đường đi cần tách biệt: TLS từ client đến reverse proxy, request/response giữa reverse proxy và Nexus, và TLS outbound từ Nexus đến remote repository hoặc identity provider. Một chứng chỉ hợp lệ ở reverse proxy không có nghĩa Nexus đã tin chứng chỉ của upstream; một request vào được Nexus cũng không có nghĩa Nexus biết URL công khai mà client đang sử dụng.

Sau bài học, người học có thể:

- Phân biệt TLS termination, TLS re-encryption và HTTPS trực tiếp trên Nexus.
- Kiểm tra certificate chain, hostname/SAN, SNI và trust store theo đúng hướng kết nối.
- Cấu hình forwarded headers, hostname, port và context path để tránh redirect sai hoặc redirect loop.
- Chẩn đoán lỗi xác thực khi reverse proxy chuyển tiếp Basic/Bearer token, cookie hoặc danh tính SSO.
- Bảo vệ Remote User Token (RUT) khỏi header giả mạo và kiểm soát đường truy cập trực tiếp backend.
- Xử lý các vấn đề đặc thù với npm scoped package, Docker registry, upload lớn và phiên bản Nexus.

## 1. Sơ đồ request và các lớp TLS

Một triển khai phổ biến có reverse proxy nhận HTTPS trên cổng 443 và chuyển tiếp request đến Nexus trên cổng HTTP 8081 trong mạng nội bộ.

```mermaid
flowchart LR
  C[Developer / CI/CD client]
  RP[Reverse proxy\nTLS certificate + routing + auth]
  N[Nexus Repository\nHTTP 8081 hoặc HTTPS backend]
  U[Remote repositories\nHTTPS]
  IDP[Identity Provider / LDAP / SSO]
  C -->|HTTPS :443| RP
  RP -->|HTTP nội bộ hoặc HTTPS| N
  N -->|HTTPS outbound| U
  RP -. xác thực người dùng .-> IDP
  N -. LDAP / OIDC / SAML tùy cấu hình .-> IDP
```

| Đường kết nối | Chứng chỉ được kiểm tra ở đâu? | Cấu hình cần xem |
|---|---|---|
| Client → reverse proxy | Browser, Maven/JVM, npm/Node.js, Docker daemon hoặc hệ điều hành client kiểm tra chứng chỉ public endpoint | Certificate/key trên proxy, full chain, SAN, SNI, DNS và trust store của client |
| Reverse proxy → Nexus | Proxy kiểm tra chứng chỉ backend nếu dùng HTTPS; nếu dùng HTTP thì TLS không bảo vệ đoạn mạng này | Backend protocol/port, trust CA của proxy, firewall và phạm vi mạng |
| Nexus → remote repository | JVM/runtime của Nexus kiểm tra chứng chỉ remote hoặc TLS-intercepting proxy | Settings → SSL Certificates, outbound HTTP/HTTPS proxy, DNS và certificate chain |
| Reverse proxy/Nexus → identity provider | Thành phần thực hiện kết nối HTTPS kiểm tra chứng chỉ của IdP | Trust store của thành phần đó, redirect URI, DNS và cấu hình SSO |

Không nên gọi chung tất cả các lỗi này là “lỗi SSL của Nexus”. Trước khi thay đổi certificate, hãy xác định client nào báo lỗi, hostname nào đang được kiểm tra và kết nối nào thất bại.

## 2. Chọn cách triển khai HTTPS

### 2.1. TLS termination tại reverse proxy

Trong mô hình TLS termination, reverse proxy nhận HTTPS từ client, giải mã request rồi chuyển tiếp đến Nexus. Nexus có thể lắng nghe HTTP trên cổng nội bộ mặc định 8081. Response từ Nexus quay lại proxy qua HTTP nội bộ, sau đó proxy mã hóa lại thành HTTPS cho client.

Sonatype khuyến nghị cách đặt reverse proxy trước Nexus trong nhiều triển khai self-hosted. Proxy có thể quản lý chứng chỉ, cung cấp cổng chuẩn 443, bảo vệ Nexus khỏi truy cập trực tiếp và phân phối request trong cấu hình HA. Cách này cũng giúp cập nhật chứng chỉ ở một điểm thay vì cài keystore cho từng instance Nexus.

Nếu proxy và Nexus cùng máy hoặc cùng mạng riêng được kiểm soát chặt, HTTP nội bộ có thể được chấp nhận theo mô hình threat model của tổ chức. Nếu traffic đi qua mạng không tin cậy, segment dùng chung hoặc data center khác, hãy cân nhắc TLS re-encryption từ proxy đến Nexus. Dù chọn cách nào, firewall cần giới hạn cổng backend để chỉ reverse proxy hoặc load balancer được phép kết nối.

### 2.2. TLS re-encryption

Với TLS re-encryption, client kết nối HTTPS đến reverse proxy; proxy tiếp tục tạo một kết nối HTTPS riêng đến Nexus. Hai kết nối có thể dùng certificate khác nhau. Proxy cần tin CA cấp chứng chỉ backend và phải xác minh hostname backend theo đúng cấu hình. Nếu proxy tắt xác minh certificate hoặc hostname để “cho hết lỗi”, kết nối có thể mất khả năng xác thực máy chủ ở chặng nội bộ.

### 2.3. HTTPS trực tiếp trên Nexus

Nexus cũng có thể phục vụ HTTPS trực tiếp qua Jetty bằng keystore và HTTPS connector. Đây là cấu hình khác với TLS termination tại reverse proxy. Sonatype lưu ý từ Nexus Repository 3.81.0, sản phẩm chuyển từ Jetty 9 sang Jetty 12; những triển khai có tùy chỉnh Jetty hoặc phục vụ HTTPS trực tiếp cần đối chiếu hướng dẫn nâng cấp đúng phiên bản. Với hệ thống production đã có reverse proxy chuẩn, hãy giữ cấu hình certificate ở lớp proxy nếu đó là kiến trúc đã được chọn và hỗ trợ.

## 3. Cấu hình reverse proxy cho hostname HTTPS

Trước khi cấu hình, thống nhất một URL công khai, ví dụ `https://repo.example.com`. DNS phải trỏ đến reverse proxy/load balancer. Nexus có thể tiếp tục lắng nghe ở `http://127.0.0.1:8081` hoặc địa chỉ backend chỉ được phép truy cập từ proxy.

### 3.1. Ví dụ NGINX ở root path

Ví dụ dưới đây minh họa TLS termination ở NGINX và chuyển tiếp đến Nexus tại cổng 8081. Thay hostname, đường dẫn certificate và địa chỉ backend theo môi trường.

```nginx
server {
    listen 80;
    server_name repo.example.com;
    return 301 https://$host$request_uri;
}

server {
    listen 443 ssl;
    server_name repo.example.com;

    ssl_certificate     /etc/nginx/tls/repo-fullchain.pem;
    ssl_certificate_key /etc/nginx/tls/repo.key;

    # Artifact có thể lớn; điều chỉnh theo giới hạn upload của tổ chức.
    client_max_body_size 1g;
    proxy_read_timeout 300s;
    proxy_send_timeout 300s;
    proxy_request_buffering off;
    proxy_buffering off;

    location / {
        proxy_pass http://127.0.0.1:8081;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Host $host;
        proxy_set_header X-Forwarded-Proto https;
        proxy_set_header X-Forwarded-Port 443;
    }
}
```

Các điểm cần hiểu:

- `Host` giữ hostname client dùng để truy cập.
- `X-Forwarded-Host`, `X-Forwarded-Proto` và `X-Forwarded-Port` mô tả URL bên ngoài mà reverse proxy nhận request.
- `X-Forwarded-For` giúp backend ghi nhận chuỗi địa chỉ client qua proxy; chỉ tin các hop thuộc proxy tin cậy.
- `client_max_body_size`, `proxy_read_timeout` và `proxy_send_timeout` cần phù hợp với artifact lớn và thời gian upload/download.
- `proxy_request_buffering off` và `proxy_buffering off` có thể hữu ích cho luồng truyền file lớn; hãy kiểm tra tác động tài nguyên và yêu cầu vận hành trước khi áp dụng rộng.

Không nhận nguyên trạng `X-Forwarded-*` do client bên ngoài tự gửi. Reverse proxy ở ranh giới tin cậy phải ghi đè hoặc chuẩn hóa các header này theo kết nối thực tế; nếu không, client có thể giả mạo hostname, scheme hoặc IP được backend ghi nhận.

### 3.2. Ví dụ Apache HTTP Server

Ví dụ cơ bản cho TLS termination ở Apache:

```apache
ProxyRequests Off
ProxyPreserveHost On

<VirtualHost *:443>
    ServerName repo.example.com

    SSLEngine on
    SSLCertificateFile /etc/pki/tls/certs/repo-fullchain.pem
    SSLCertificateKeyFile /etc/pki/tls/private/repo.key

    AllowEncodedSlashes NoDecode
    ProxyTimeout 300

    ProxyPass / http://127.0.0.1:8081/ nocanon
    ProxyPassReverse / http://127.0.0.1:8081/

    RequestHeader set X-Forwarded-Proto "https"
    RequestHeader set X-Forwarded-Port "443"
</VirtualHost>
```

`AllowEncodedSlashes NoDecode` và tùy chọn `nocanon` đặc biệt quan trọng với npm scoped packages, vì URL package scope có thể chứa slash được encode. Nếu Apache từ chối hoặc decode sai encoded slash, request npm có thể lỗi 400/404 dù package tồn tại.

Đây là cấu hình mẫu, không phải file production hoàn chỉnh. Cần bật module Apache tương ứng, cấu hình access/error log, giới hạn kết nối, TLS policy, proxy header, health check và firewall theo môi trường. Không bật `ProxyRequests On` vì cấu hình này có thể biến Apache thành forward proxy ngoài ý muốn.

### 3.3. Kiểm tra forwarded headers trong Nexus

Khi Nexus chạy phía sau reverse proxy, **HTTP Forwarded Headers capability phải được bật** để Nexus sử dụng thông tin origin do proxy chuyển tiếp. Nếu capability bị tắt, Nexus có thể xây dựng URL dựa trên kết nối backend HTTP/port nội bộ thay vì URL HTTPS công khai.

Kiểm tra trong giao diện quản trị theo phiên bản đang sử dụng. Nếu vừa thay đổi forwarded headers, hãy kiểm tra lại `Location` trong response redirect, link được tạo ra và URL mà client nhận được. Không khắc phục bằng cách sửa mọi URL trong client nếu nguồn sai nằm ở thông tin origin mà proxy gửi.

## 4. Xử lý lỗi chứng chỉ TLS

### 4.1. Chứng chỉ ở reverse proxy không hợp lệ

Các lỗi phổ biến ở phía client gồm:

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| `NET::ERR_CERT_AUTHORITY_INVALID` hoặc `unable to get local issuer certificate` | Client không tin CA gốc/trung gian hoặc proxy chỉ gửi leaf certificate | Kiểm tra full chain, CA trust trên client và certificate chain mà server gửi |
| Hostname mismatch | SAN không chứa hostname client dùng; truy cập bằng IP hoặc alias khác | Kiểm tra SAN và DNS; dùng đúng hostname được chứng chỉ cấp |
| Certificate expired / not yet valid | Chứng chỉ hết hạn hoặc đồng hồ máy sai | Kiểm tra `Not Before`, `Not After`, NTP và lịch gia hạn |
| Chọn nhầm certificate khi có nhiều hostname | SNI, virtual host hoặc default certificate cấu hình sai | Kiểm tra `server_name`, SNI và certificate được trả cho từng hostname |
| Client này tin chứng chỉ, client khác không tin | Trust store khác nhau giữa OS, JVM, Node.js, Docker daemon hoặc container | Kiểm tra trust store của chính tiến trình đang tải artifact |

Certificate công khai cần có Subject Alternative Name (SAN) khớp hostname. Reverse proxy nên gửi đầy đủ intermediate certificate theo chain mà client cần. Không dùng thao tác tắt xác minh TLS như `curl -k`, `NODE_TLS_REJECT_UNAUTHORIZED=0` hoặc Maven trust-all làm giải pháp production. Có thể dùng tùy chọn bỏ kiểm tra trong một lần chẩn đoán có kiểm soát để xác định lỗi nằm ở trust chain, nhưng phải khôi phục xác minh sau đó.

Kiểm tra certificate mà server thực sự trình bày:

```bash
openssl s_client \
  -connect repo.example.com:443 \
  -servername repo.example.com \
  -showcerts </dev/null
```

Đọc issuer, subject, thời hạn và chuỗi certificate. Tham số `-servername` gửi SNI; thiếu SNI có thể khiến server trả certificate mặc định của virtual host khác.

### 4.2. Nexus không tin chứng chỉ của remote HTTPS repository

Đây là lỗi outbound TLS. Ví dụ proxy repository truy cập `https://packages.example.net` nhưng upstream dùng certificate do CA nội bộ cấp. Certificate ở reverse proxy của Nexus không liên quan đến trust decision này: chính JVM/runtime của Nexus cần tin CA cấp chứng chỉ upstream.

Trong Nexus Repository, vào **Settings → SSL Certificates** và dùng chức năng thêm certificate bằng cách tải certificate từ server hoặc cung cấp PEM. Kiểm tra kỹ Subject, Issuer và certificate chain trước khi thêm. Người thực hiện cần privilege phù hợp để quản lý trust store. Sau đó thử lại request qua proxy repository và kiểm tra log outbound.

Nếu tổ chức dùng TLS-intercepting proxy, Nexus có thể nhìn thấy certificate do CA của proxy tạo ra thay vì certificate gốc của remote. Khi đó cần cấu hình outbound HTTP/HTTPS proxy tại **Settings → HTTP** và tin CA của proxy trong Nexus trust store. Thêm leaf certificate tạm thời có thể khiến sự cố tái diễn khi certificate được xoay vòng; nên tin CA nội bộ phù hợp theo chính sách bảo mật.

### 4.3. Ảnh hưởng khi nâng cấp Nexus

Từ Nexus Repository 3.87.0, sản phẩm sử dụng bundled Java 21 runtime và trust store mặc định từ Java cũ không được tự động tái sử dụng. Nếu môi trường từng thêm CA vào Java trust store để truy cập remote repository, LDAP hoặc SAML, cần bảo đảm các CA đó được cấu hình lại cho runtime mới. Tương tự, từ 3.81.0, thay đổi Jetty 12 có thể ảnh hưởng triển khai HTTPS trực tiếp hoặc cấu hình Jetty tùy chỉnh. Trước khi nâng cấp, lập danh sách certificate và kiểm tra cả inbound lẫn outbound TLS trong staging.

## 5. Xử lý redirect sai và redirect loop

Một reverse proxy nhận HTTPS nhưng chuyển tiếp HTTP đến Nexus. Nếu Nexus không nhận được thông tin rằng request gốc là HTTPS, ứng dụng có thể tạo redirect sang URL HTTP hoặc hostname/port nội bộ. Proxy lại redirect HTTP về HTTPS, tạo vòng lặp:

```mermaid
sequenceDiagram
  participant C as Client
  participant P as Reverse proxy
  participant N as Nexus
  C->>P: HTTPS GET /repository/maven-public
  P->>N: HTTP GET (scheme gốc không được truyền đúng)
  N-->>P: 302 Location: http://repo.example.com/...
  P-->>C: Redirect về HTTP
  C->>P: HTTP GET
  P-->>C: 301 Redirect về HTTPS
  Note over C,N: Client lặp lại chu trình
```

Kiểm tra response header `Location` và trả lời các câu hỏi:

1. Scheme trong `Location` là `https` hay `http`?
2. Hostname có đúng `repo.example.com` hay lộ `localhost`, hostname backend hoặc IP nội bộ?
3. Port có phải 443 hay bị lộ 8081/8443 hoặc port backend khác?
4. Path có bị lặp `/nexus/nexus`, mất `/nexus` hoặc mất phần `/repository/...` không?
5. HTTP Forwarded Headers capability trong Nexus có đang bật không?
6. Reverse proxy có ghi đè `Host`, `X-Forwarded-Host`, `X-Forwarded-Proto` và `X-Forwarded-Port` theo URL công khai không?

### 5.1. Phân biệt Base URL và context path

Hai cấu hình thường bị nhầm:

- **Base URL capability** xác định địa chỉ Nexus dùng để tạo absolute URL trong email notification. Đây không phải cơ chế tổng quát để sửa mọi redirect hoặc thay thế forwarded headers.
- **Application context path** là đường dẫn sau hostname. Mặc định Nexus chạy ở root `/`. Nếu muốn public URL là `https://repo.example.com/nexus/`, đặt `nexus-context-path=/nexus` trong `$data-dir/etc/nexus.properties` và cấu hình reverse proxy chuyển tiếp cùng path `/nexus` đến backend.

Nếu reverse proxy expose Nexus dưới một context path khác, không chỉ rewrite path tại proxy mà quên cấu hình context path của Nexus. Hai bên phải thống nhất cùng đường dẫn. Với SSO, Sonatype cũng yêu cầu context path ở reverse proxy và Nexus phải tương ứng để các host header được chấp nhận trong luồng đăng nhập.

### 5.2. Kiểm tra HTTP và HTTPS redirect

Chỉ nên thực hiện HTTP→HTTPS redirect ở edge reverse proxy hoặc load balancer. Backend Nexus có thể chỉ lắng nghe HTTP nội bộ. Đừng cấu hình thêm một redirect HTTPS ở backend mà không bảo đảm forwarded scheme được nhận diện; nếu không, proxy và backend có thể liên tục chuyển hướng qua lại.

Nếu dùng nhiều lớp proxy (ví dụ CDN → load balancer → NGINX → Nexus), xác định lớp nào kết thúc TLS và lớp nào chịu trách nhiệm tạo forwarded headers. Không để mỗi lớp nối thêm một giá trị sai hoặc tin header do client gửi. Chuẩn hóa header ở ranh giới tin cậy, rồi bảo toàn giá trị qua các hop nội bộ.

## 6. Xử lý lỗi xác thực qua reverse proxy

### 6.1. Nexus tự xác thực người dùng

Đây là mô hình phổ biến: reverse proxy chỉ chuyển tiếp request; Nexus xử lý xác thực bằng local user, LDAP, SAML, OIDC, user token hoặc realm được cấu hình. Proxy cần giữ nguyên method, path, query string, request body và các header xác thực cần thiết.

Khi gặp `401 Unauthorized`, kiểm tra:

- Header `Authorization` có được chuyển đến Nexus không; proxy có xóa hoặc thay đổi Basic/Bearer token không.
- Response `WWW-Authenticate` có đến được client không để client biết cách xác thực.
- Cookie `Set-Cookie` từ Nexus có được chuyển về browser không; domain, path, Secure và SameSite có phù hợp URL công khai không.
- Header `Host` và forwarded headers có nhất quán với endpoint công khai không.
- Client có dùng đúng credential/token cho repository URL không; Maven, npm và Docker có thể lưu credential riêng.
- Realm xác thực trong Nexus có được bật và thứ tự realm có phù hợp không.

Không nên bật Basic Authentication ở reverse proxy một cách vô tình nếu Nexus cũng cần thực hiện challenge. Hai lớp xác thực có thể tạo hai lần challenge hoặc khiến client gửi credential đến sai endpoint. Nếu kiến trúc chủ đích dùng proxy auth, cần xác định rõ thành phần chịu trách nhiệm xác thực và danh tính mà Nexus nhận được.

### 6.2. Remote User Token (RUT) qua HTTP header

Remote User Token Authentication cho phép hệ thống xác thực bên ngoài xác định người dùng rồi gửi username đến Nexus qua HTTP header. Một ví dụ thường dùng là reverse proxy xác thực client certificate hoặc phiên SSO, sau đó gửi header như `X-SSO-USER`.

Để bật RUT Auth theo hướng dẫn Sonatype:

1. Đăng nhập Nexus bằng tài khoản quản trị.
2. Vào **Settings → Capabilities**, tạo capability **Rut Auth**.
3. Đặt HTTP Header name trùng với header mà reverse proxy sẽ gửi, ví dụ `X-SSO-USER`.
4. Vào **Settings → Security → Realms**, bảo đảm Rut Auth Realm nằm trong danh sách Active và ở vị trí phù hợp (thường đặt lên đầu theo hướng dẫn).
5. Xác nhận user tương ứng tồn tại trong cấu hình nội bộ hoặc LDAP và có role/privilege đúng.

Header RUT chỉ cung cấp danh tính. Nó không tự cấp quyền repository; quyền vẫn đến từ user/role được Nexus tìm thấy. Vì vậy, một username hợp lệ có thể đăng nhập thành công nhưng vẫn nhận 403 nếu thiếu privilege.

**Rủi ro bảo mật quan trọng:** nếu Nexus có thể được truy cập trực tiếp từ mạng ngoài proxy, client có thể tự gửi `X-SSO-USER: admin` và giả mạo danh tính. Reverse proxy phải xóa header định danh do client cung cấp, xác thực người dùng thực sự rồi tự chèn header từ kết quả xác thực. Firewall/security group phải chỉ cho proxy tin cậy truy cập backend Nexus. Nếu dùng TLS giữa proxy và Nexus, xác thực certificate backend và giới hạn quyền truy cập càng rõ ràng.

Không bật RUT Auth chỉ vì muốn chuyển tiếp một header tùy ý. Chỉ dùng mô hình này khi reverse proxy hoặc hệ thống xác thực là trust authority được quản trị, có audit log, quy trình thu hồi danh tính và bảo vệ đường truyền backend.

### 6.3. SSO và redirect về Identity Provider

Với SAML/OIDC hoặc SSO, redirect URI phải khớp scheme, hostname, port và context path công khai. Lỗi thường gặp là IdP gửi callback đến `http://nexus-internal:8081/...`, callback path thiếu `/nexus`, hoặc redirect URI đăng ký ở IdP khác với URL thực tế mà browser dùng.

Kiểm tra các yếu tố sau:

- External URL mà browser truy cập và redirect URI đăng ký tại IdP phải khớp tuyệt đối.
- Proxy và Nexus dùng cùng context path; forwarded host/scheme không bị thay đổi giữa các hop.
- Cookie có `Secure` khi chạy HTTPS và có path/domain đúng.
- Certificate của IdP được runtime Nexus tin cậy khi Nexus gọi endpoint HTTPS của IdP.
- Đồng hồ Nexus, proxy và IdP đồng bộ để token/assertion không bị xem là hết hạn hoặc chưa có hiệu lực.
- Role mapping/LDAP group được cấu hình riêng; xác thực thành công không đồng nghĩa đã có quyền đọc/ghi repository.

## 7. Các lỗi riêng của Maven, npm và Docker

### 7.1. Maven

Maven thường báo lỗi như `PKIX path building failed`, `SSLHandshakeException`, `Received fatal alert: certificate_unknown`, `401` hoặc `403`.

- Nếu Maven báo PKIX khi kết nối URL public Nexus, kiểm tra trust store của JVM chạy Maven/Gradle và certificate chain mà reverse proxy gửi.
- Nếu Nexus proxy repository báo SSL handshake failure với upstream, kiểm tra trust store của Nexus tại Settings → SSL Certificates. Trust store của Maven client không sửa được outbound TLS của Nexus.
- Nếu Maven nhận 302/301 liên tục, xem `Location`, `X-Forwarded-Proto`, host và context path.
- Nếu Maven nhận 401, xác minh `settings.xml` đang gắn server credentials với đúng repository/mirror ID; proxy không được làm mất `Authorization` hoặc `WWW-Authenticate`.

Ví dụ kiểm tra endpoint từ môi trường build:

```bash
curl -v https://repo.example.com/repository/maven-public/
mvn -X -U dependency:get \
  -Dartifact=org.example:sample:1.2.3 \
  -DremoteRepositories=https://repo.example.com/repository/maven-public/
```

`mvn -X` có thể in nhiều thông tin cấu hình; hãy rà soát log trước khi chia sẻ để loại bỏ token, password và URL nội bộ nhạy cảm.

### 7.2. npm

Với npm, lỗi `UNABLE_TO_VERIFY_LEAF_SIGNATURE`, `SELF_SIGNED_CERT_IN_CHAIN`, 401 hoặc 404 có thể xuất phát từ trust store Node.js, proxy path hoặc encoded slash. Kiểm tra registry trong `.npmrc`, scope package, certificate chain và URL metadata/tarball thực tế.

Khi dùng Apache, npm scoped package cần cho phép encoded slash đi qua mà không decode sớm. Sonatype đưa ra ví dụ `AllowEncodedSlashes NoDecode` và `ProxyPass ... nocanon`. Kiểm tra request path có giữ `%2F` đúng cách qua proxy. Không thay đổi `strict-ssl=false` làm giải pháp production; hãy cài CA nội bộ vào trust store phù hợp của Node.js/client.

### 7.3. Docker Registry

Docker cần hostname registry, TLS certificate và đường dẫn repository nhất quán. Kiểm tra Docker daemon (không chỉ shell user) có tin CA hay không; nếu Docker chạy trong VM hoặc build runner riêng, trust store của host/container có thể khác máy quản trị.

Nexus hỗ trợ các chiến lược định tuyến Docker qua reverse proxy như port mapping và host/subdomain mapping. Path-based routing được bổ sung từ Nexus Repository 3.83.0. Khi chọn chiến lược, giữ nguyên quy tắc hostname/port/path giữa `docker login`, `docker pull` và `docker push`. Nếu dùng nhiều hostname con, certificate wildcard hoặc SAN phải bao phủ các hostname thực tế.

Với lỗi `docker login` redirect sai port, kiểm tra `X-Forwarded-Host` có bị lặp port hoặc chứa port backend không. Sonatype đã sửa một vấn đề redirect xác thực Docker qua reverse proxy có port trong `X-Forwarded-Host` ở dòng phát hành 3.83.0; nếu đang dùng bản cũ và gặp đúng triệu chứng, đối chiếu release notes và kế hoạch nâng cấp.

## 8. Bảng chẩn đoán nhanh

| Triệu chứng | Kiểm tra ưu tiên | Hướng khắc phục |
|---|---|---|
| Browser báo certificate invalid | SAN, issuer chain, expiry, SNI, DNS và trust store client | Cài đúng full chain ở proxy; cấp certificate khớp hostname; cập nhật CA trust ở client |
| `curl` vào public URL được nhưng Maven/Docker lỗi TLS | Trust store của JVM/Node/Docker daemon và proxy certificate chain | Cài CA vào trust store của đúng runtime; kiểm tra proxy không chỉ hoạt động trên laptop |
| Nexus proxy repository lỗi SSL khi tải upstream | Nexus Settings → SSL Certificates, outbound proxy và log JVM | Tin CA remote hoặc CA TLS-intercepting proxy trong Nexus trust store |
| Redirect sang `http://` hoặc port 8081 | `Location`, `X-Forwarded-Proto`, Host/Port và HTTP Forwarded Headers capability | Ghi forwarded headers đúng; bật capability; chỉ redirect HTTP→HTTPS ở edge |
| Redirect loop giữa HTTP và HTTPS | TLS termination và scheme mà backend nhìn thấy | Chuẩn hóa `X-Forwarded-Proto=https`; bỏ redirect trùng ở backend/proxy |
| URL bị lộ hostname nội bộ hoặc sai context path | Host header, context path và Base URL capability | Giữ hostname công khai; đồng bộ `/nexus` nếu dùng custom context path; dùng Base URL cho email URL đúng mục đích |
| Browser liên tục quay về trang đăng nhập | Cookie, `Set-Cookie`, `Location`, `Authorization`, SSO callback | Chuyển tiếp cookie/header đúng; kiểm tra HTTPS, domain/path và redirect URI |
| RUT Auth nhận nhầm user hoặc bị giả mạo | Header client gửi, header proxy chèn, đường truy cập trực tiếp backend | Xóa header đầu vào, chỉ chèn sau xác thực; khóa backend khỏi client ngoài proxy |
| 401 nhưng user đã đăng nhập qua IdP | RUT Auth Realm, user mapping và `Authorization`/header | Xác minh realm, username và role mapping; tách authentication khỏi authorization |
| npm scoped package 400/404 qua Apache | Encoded slash và URL normalization | Dùng `AllowEncodedSlashes NoDecode` và `nocanon`; kiểm tra path được giữ nguyên |
| Docker login redirect sai port | `X-Forwarded-Host`, host/port mapping và phiên bản Nexus | Gửi đúng external host/port; kiểm tra lỗi theo phiên bản và routing strategy |
| Upload lớn bị 413/408/504 | Body size limit, proxy timeout, buffering, idle timeout và upstream health | Điều chỉnh giới hạn/timeout theo kích thước artifact và thời gian truyền thực tế |
| Proxy trả 502/503 | Proxy upstream address/port, Nexus process, firewall và health check | Kiểm tra trực tiếp backend từ proxy, log và trạng thái Nexus; sửa target/port hoặc khôi phục service |

## 9. Quy trình điều tra theo từng lớp

Khi nhận ticket “Nexus lỗi SSL/redirect/login”, thu thập URL đầy đủ, thời điểm, client/tool và request path. Không yêu cầu người dùng gửi password hoặc token. Sau đó đi theo thứ tự:

1. **Kiểm tra DNS và kết nối:** xác nhận hostname resolve đến proxy đúng; cổng 443 mở; kiểm tra backend 8081 chỉ truy cập từ mạng được phép.
2. **Kiểm tra certificate public:** dùng browser hoặc `openssl s_client` với SNI; xác nhận SAN, issuer chain, expiry và certificate thực tế được trả.
3. **Kiểm tra response HTTP:** gọi endpoint status và một repository URL; ghi lại status code, `Location`, `WWW-Authenticate`, `Set-Cookie` và các header liên quan.
4. **Kiểm tra proxy → Nexus:** từ host proxy gọi trực tiếp backend; xác nhận scheme, port, path và response. Đọc access/error log của proxy cùng log request Nexus theo timestamp.
5. **Kiểm tra forwarded headers:** xác nhận Host, X-Forwarded-Host, X-Forwarded-Proto, X-Forwarded-Port và HTTP Forwarded Headers capability.
6. **Kiểm tra xác thực:** xác định Nexus tự xác thực hay proxy xác thực; kiểm tra header/cookie được chuyển tiếp, RUT Auth Realm, user mapping và role.
7. **Kiểm tra outbound TLS riêng:** nếu chỉ proxy repository remote bị lỗi, xác minh Nexus trust store và outbound HTTP/HTTPS proxy.
8. **Kiểm tra format và phiên bản:** với npm/Docker, kiểm tra path routing; đối chiếu release notes nếu lỗi xuất hiện sau upgrade.
9. **Kiểm thử lại qua endpoint công khai:** chạy download và upload mẫu bằng đúng client production, sau đó xác minh artifact và checksum.

### 9.1. Các lệnh kiểm tra hữu ích

```bash
# Xem certificate chain mà public endpoint trả về
openssl s_client -connect repo.example.com:443 \
  -servername repo.example.com -showcerts </dev/null

# Xem status và response headers của endpoint public
curl -sS -D - -o /dev/null \
  https://repo.example.com/service/rest/v1/status

# Kiểm tra backend trực tiếp từ host reverse proxy
curl -sS -D - -o /dev/null \
  http://127.0.0.1:8081/service/rest/v1/status

# Kiểm tra một repository URL qua endpoint public
curl -sS -D - -o /dev/null \
  https://repo.example.com/repository/maven-public/
```

Nếu endpoint trả redirect, đọc `Location` thay vì tự động theo redirect ngay từ đầu. Khi cần kiểm tra toàn bộ chuỗi, dùng `curl -v -L` sau khi đã xác nhận từng hop. Không chia sẻ output có Authorization header, cookie hoặc URL chứa credential.

## 10. Checklist trước khi đưa vào production

- Chỉ công bố hostname HTTPS; HTTP được redirect tại edge theo chính sách đã thống nhất.
- Certificate có SAN phù hợp, chain đầy đủ, thời hạn được giám sát và quy trình gia hạn được thử nghiệm.
- TLS inbound và outbound được cấu hình riêng; CA nội bộ được thêm vào đúng trust store của đúng thành phần.
- Nexus backend không bị public trực tiếp; firewall chỉ cho proxy/load balancer tin cậy truy cập.
- Forwarded headers được proxy ghi đè/chuẩn hóa; HTTP Forwarded Headers capability trong Nexus được bật.
- Hostname, scheme, port và context path nhất quán giữa client, proxy, Nexus và IdP.
- Proxy chuyển tiếp method, body, Authorization, WWW-Authenticate và cookie theo thiết kế xác thực.
- Nếu dùng RUT Auth, header định danh do client gửi bị xóa và chỉ được proxy chèn sau khi xác thực; quyền backend bị giới hạn.
- Timeout và body-size limit đủ cho Maven package, npm tarball và Docker layer lớn.
- npm encoded slash và Docker routing được kiểm tra bằng client thật.
- Test browser login, Maven resolve/deploy, npm install/publish, Docker login/pull/push và REST API qua cùng endpoint public.
- Có cảnh báo certificate sắp hết hạn, lỗi TLS handshake, 401/403 tăng đột biến, redirect bất thường và 502/503.
- Sau nâng cấp Nexus, kiểm tra lại trust store, Jetty/HTTPS tùy chỉnh và hành vi reverse proxy theo release notes.

## 11. Nguyên tắc cần ghi nhớ

Reverse proxy là ranh giới quan trọng giữa client và Nexus. Certificate public phải khớp hostname mà client dùng; forwarded headers phải phản ánh đúng URL bên ngoài; backend cần được giới hạn truy cập; và xác thực phải có một nguồn danh tính rõ ràng. TLS termination giải quyết kết nối client đến proxy, còn chứng chỉ của remote repository phải được Nexus tin cậy độc lập. Khi có redirect loop, hãy đọc `Location` và forwarded headers. Khi có 401/403, xác định thành phần xác thực, header/cookie được chuyển tiếp và quyền của user. Khi chỉ một định dạng lỗi, kiểm tra path encoding và routing của định dạng đó trước khi thay đổi toàn bộ proxy.

## Tài liệu tham khảo

- [Sonatype - Run Behind a Reverse Proxy](https://help.sonatype.com/en/run-behind-a-reverse-proxy.html): TLS termination, forwarded headers, hostname, context path và ví dụ Apache/NGINX.
- [Sonatype - Configuring SSL](https://help.sonatype.com/en/configuring-ssl.html): inbound HTTPS, reverse proxy và trust certificate outbound.
- [Sonatype - Base URL Capability](https://help.sonatype.com/en/base-url-capability.html): mục đích và cấu hình Base URL.
- [Sonatype - Configuring the Runtime Environment](https://help.sonatype.com/en/configuring-the-runtime-environment.html): application port và `nexus-context-path`.
- [Sonatype - Authentication via Remote User Token](https://help.sonatype.com/en/authentication-via-remote-user-token.html): RUT Auth, HTTP header, realm và ánh xạ quyền.
- [Sonatype - Authentication](https://help.sonatype.com/en/authentication.html): local authentication, external realms và user tokens.
- [Sonatype - Docker Reverse Proxy Strategies](https://help.sonatype.com/en/docker-repository-reverse-proxy-strategies.html): Docker port/host mapping và cấu hình header.
- [Sonatype - Docker Registry](https://help.sonatype.com/en/docker-registry.html): path-based routing, port connector và routing method.
- [Sonatype - HTTP Request and Proxy Settings](https://help.sonatype.com/en/http-request-and-proxy-settings.html): outbound HTTP/HTTPS proxy và timeout.
- [Sonatype - Nexus Repository Upgrade Paths](https://help.sonatype.com/en/nexus-repository-upgrade-paths.html): thay đổi Jetty 12 và Java 21 trust store theo mốc phiên bản.
- [Sonatype - Nexus Repository 3.83.0–3.83.3 Release Notes](https://help.sonatype.com/en/sonatype-nexus-repository-3-83-0-release-notes.html): sửa lỗi Docker login redirect qua reverse proxy có port trong `X-Forwarded-Host`.
