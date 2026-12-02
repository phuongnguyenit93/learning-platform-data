# Reverse proxy, forwarded headers và nguồn proxy tin cậy

Khi Keycloak chạy sau reverse proxy, kết nối mà Keycloak nhìn thấy thường khác với kết nối của người dùng: địa chỉ nguồn có thể là proxy, TLS có thể đã kết thúc ở phía trước và cổng nội bộ có thể khác cổng công khai. Forwarded headers giúp chuyển lại thông tin đó, nhưng chỉ an toàn khi Keycloak biết nguồn nào được phép khai báo nó.

Trong chương **Bảo vệ sản xuất**, bài này trình bày cách thiết kế ranh giới tin cậy giữa người dùng, proxy và Keycloak. Mục tiêu là tạo URL đúng, kiểm tra origin đúng, ghi nhận địa chỉ client có ý nghĩa và ngăn client giả mạo thông tin proxy. Nội dung áp dụng cho triển khai Keycloak nói chung, không phụ thuộc vào Java hay Spring.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

- Phân biệt TLS termination, re-encrypt và TLS passthrough.
- Giải thích ý nghĩa của `Forwarded` và `X-Forwarded-*`.
- Chọn `proxy-headers`, hostname công khai và nguồn proxy tin cậy phù hợp.
- Cấu hình proxy ghi đè header do người dùng gửi.
- Phân tích chuỗi có nhiều proxy, NAT hoặc ingress thay đổi địa chỉ nguồn.
- Kiểm chứng URL, origin, IP client và khả năng ngăn truy cập trực tiếp vào backend.

Các tùy chọn trong bài theo mô hình cấu hình Keycloak hiện hành. Khi áp dụng, cần đối chiếu đúng phiên bản đang vận hành. Không ghép tùy chọn từ hướng dẫn cũ với mô hình hostname mới mà chưa kiểm tra tài liệu và `start --help` tương ứng.

## 2. Thông tin nào bị thay đổi khi đi qua proxy?

Xét một hệ thống công khai tại `https://sso.example.net`:

```text
Client 198.51.100.24
    │ HTTPS, host sso.example.net, cổng 443
    ▼
Reverse proxy 10.20.0.10
    │ HTTP hoặc HTTPS trên mạng backend
    ▼
Keycloak 10.20.0.21
```

Keycloak nhận kết nối từ `10.20.0.10`. Nếu proxy chuyển sang HTTP, Keycloak cũng thấy kết nối HTTP dù người dùng thực sự truy cập HTTPS. Nếu Host hoặc prefix bị đổi, URL nhìn từ backend có thể khác URL công khai.

Thông tin này ảnh hưởng đến:

| Thông tin | Hành vi có thể bị ảnh hưởng |
|---|---|
| Scheme `http` hoặc `https` | URL trả về, kiểm tra origin, hành vi liên quan kết nối an toàn |
| Hostname và port | Discovery, issuer, endpoint, liên kết và redirect do máy chủ tạo |
| Prefix đường dẫn | Tài nguyên tĩnh, đường dẫn console, endpoint OIDC/SAML |
| IP client | Audit, điều tra, chính sách hoặc giới hạn dựa trên địa chỉ |
| Nguồn kết nối trực tiếp | Quyết định có chấp nhận các header đại diện hay không |

Việc trang đăng nhập hiển thị được chỉ chứng minh một phần nhỏ của tích hợp. Discovery có thể vẫn quảng bá URL nội bộ; thao tác console có thể lỗi origin; event đăng nhập có thể ghi tất cả người dùng thành một IP của ingress.

## 3. Chọn mô hình TLS trước khi chọn header

| Mô hình | Client → proxy | Proxy → Keycloak | Proxy sửa được HTTP header? |
|---|---|---|---|
| Edge termination | HTTPS | HTTP | Có |
| Re-encrypt | HTTPS | HTTPS riêng đến backend | Có |
| TLS passthrough | TLS được chuyển xuyên qua proxy | Cùng luồng TLS đến Keycloak | Không |

Trong re-encrypt, proxy kết thúc phiên TLS phía client rồi tạo phiên TLS khác đến Keycloak. Với passthrough, TLS kết thúc ở Keycloak nên proxy TCP không thể chèn HTTP header vào bên trong. Keycloak hướng dẫn không bật `proxy-headers` cho TLS passthrough; có thể dùng PROXY protocol khi cần truyền thông tin kết nối và hai phía cùng hỗ trợ. [Keycloak — TLS termination modes](https://www.keycloak.org/server/reverseproxy#_tls_termination_modes).

### Edge termination

Khi backend dùng HTTP, cần bật HTTP có chủ đích, ví dụ `http-enabled=true`, và bảo vệ đoạn mạng này. Chỉ coi nó là mạng nội bộ chưa đủ để chứng minh nội dung không bị nghe lén hoặc sửa đổi. Cần đánh giá khả năng truy cập của workload khác, node khác và thiết bị trên đường truyền.

### Re-encrypt

TLS phía backend phải được proxy xác minh bằng CA tin cậy và tên máy chủ phù hợp. Một kết nối có mã hóa nhưng proxy bỏ qua xác minh certificate chưa cung cấp đầy đủ bảo đảm về đích kết nối.

Certificate công khai ở proxy và certificate backend có thể khác nhau. URL public vẫn là `https://sso.example.net`, trong khi certificate backend có thể mang tên nội bộ được proxy xác minh.

### TLS passthrough

Không bật xử lý forwarded headers chỉ để cố lấy IP client trong chế độ này. Header có sẵn bên trong request có thể do chính client gửi. PROXY protocol truyền metadata ở mức kết nối, không phải `Forwarded` HTTP header, và không tự xác thực nội dung metadata. Listener nhận PROXY protocol phải được giới hạn đến nguồn được phép.

## 4. Hai họ header và cách chọn

### `Forwarded`

`Forwarded` được chuẩn hóa trong RFC 7239. Một giá trị minh họa:

```http
Forwarded: for=198.51.100.24;proto=https;host=sso.example.net
```

Các tham số có thể mô tả địa chỉ client, giao thức và host ban đầu. Header cũng hỗ trợ biểu diễn nhiều phần tử trong chuỗi proxy. Dữ liệu này có thể bị sửa hoặc giả mạo nếu không có ranh giới tin cậy phù hợp. [RFC 7239 — Forwarded HTTP Extension](https://www.rfc-editor.org/rfc/rfc7239.html).

### `X-Forwarded-*`

Các proxy cũng thường sử dụng một nhóm header riêng:

```http
X-Forwarded-For: 198.51.100.24
X-Forwarded-Proto: https
X-Forwarded-Host: sso.example.net
X-Forwarded-Port: 443
```

| Header | Ý nghĩa thường dùng |
|---|---|
| `X-Forwarded-For` | Thông tin địa chỉ client hoặc chuỗi địa chỉ |
| `X-Forwarded-Proto` | Scheme phía người dùng |
| `X-Forwarded-Host` | Hostname công khai, có thể kèm port theo cấu hình proxy |
| `X-Forwarded-Port` | Cổng công khai |
| `X-Forwarded-Prefix` | Prefix công khai khi mô hình rewrite cần nó và được hỗ trợ |

Ở Keycloak, chọn `proxy-headers=forwarded` hoặc `proxy-headers=xforwarded` theo họ header mà proxy thực sự cấp. Với `xforwarded`, `X-Forwarded-Port` có ưu tiên hơn port trong `X-Forwarded-Host`; các giá trị mâu thuẫn có thể tạo hành vi sai. [Keycloak — Reverse proxy headers](https://www.keycloak.org/server/reverseproxy).

Không bật theo tên sản phẩm một cách máy móc. Cần biết chính sách cụ thể của load balancer/ingress đang chạy: nó đặt header nào, ghi đè hay nối thêm, xử lý nhiều giá trị ra sao và có giữ header client gửi hay không.

## 5. Ba điều kiện để tin thông tin proxy

Một thiết kế cần đồng thời đáp ứng ba điều kiện:

1. **Nguồn kết nối được phép:** Keycloak chỉ chấp nhận metadata proxy từ nguồn đã quản trị.
2. **Metadata được xây dựng đúng:** proxy không chuyển nguyên lời khai của client thành dữ liệu đáng tin.
3. **Backend được bảo vệ:** người dùng và workload ngoài phạm vi không đi vòng qua proxy để gọi Keycloak trực tiếp.

Ví dụ request bên ngoài có thể chứa:

```http
X-Forwarded-For: 127.0.0.1
X-Forwarded-Proto: http
X-Forwarded-Host: attacker.example.invalid
```

Nếu proxy giữ nguyên các giá trị đó rồi Keycloak tin mọi nguồn, client có thể làm sai địa chỉ được ghi nhận hoặc ngữ cảnh URL. Đây là lỗi ranh giới tin cậy dù request đã đi qua HTTPS.

### Nguồn proxy tin cậy

Keycloak có tùy chọn `proxy-trusted-addresses`. Khi xử lý proxy headers được bật, tùy chọn này giới hạn địa chỉ nguồn được chấp nhận; nếu không cấu hình giới hạn, mặc định có thể tin proxy headers từ mọi nguồn. Danh sách cần là các địa chỉ proxy thực sự kết nối đến Keycloak. [Keycloak — Trusted proxies](https://www.keycloak.org/server/reverseproxy#_trusted_proxies).

Ví dụ:

```text
proxy-headers=xforwarded
proxy-trusted-addresses=10.20.0.10/32
```

IP trong danh sách là IP peer của proxy, không phải IP người dùng ghi trong `X-Forwarded-For`. Không thêm mạng của toàn bộ người dùng vào danh sách để “nhận được IP thật”. Cũng không thay bằng `0.0.0.0/0` chỉ vì địa chỉ nguồn đang chưa rõ.

Trong container, Kubernetes hoặc mạng có NAT, peer có thể là địa chỉ ingress Pod, node, sidecar hay thiết bị SNAT. Phải quan sát đường truyền thực tế và chính sách mạng, không chỉ lấy địa chỉ public của load balancer để điền vào cấu hình.

### Quyền truy cập mạng

Danh sách proxy tin cậy không thay firewall, security group hay NetworkPolicy. Nếu người dùng vẫn gọi trực tiếp backend, họ có thể vượt những kiểm soát chỉ được áp dụng tại proxy, như kiểm tra host, chặn admin path hoặc giới hạn lưu lượng.

Giới hạn đến đúng nguồn, đúng cổng và đúng đường truy cập. Một CIDR rất rộng của cluster có thể cho nhiều workload không liên quan quyền trở thành nguồn header đáng tin.

## 6. Hostname công khai và forwarded headers giải quyết hai việc khác nhau

Với một địa chỉ public ổn định, cấu hình hostname đầy đủ giúp cố định URL công khai:

```text
hostname=https://sso.example.net
```

Ngay cả khi hostname đã là URL đầy đủ, proxy headers vẫn có thể cần cho việc xác định origin của request. Cấu hình hostname không tự xác thực IP client và không tự tạo ranh giới mạng. [Keycloak — Fixed URLs and reverse proxy](https://www.keycloak.org/server/hostname#_using_a_reverse_proxy).

Nếu chỉ cấu hình tên host, các phần khác như scheme hoặc port có thể được phân giải từ request và proxy headers. Nếu cho phép URL hoàn toàn động, dữ liệu host cần được bảo đảm đúng ở mọi lớp phía trước; nếu không có thể xuất hiện Host header injection.

Một cấu hình public ổn định thường cần sự nhất quán giữa:

- Hostname public đã cấu hình ở Keycloak.
- Virtual host được proxy chấp nhận.
- Certificate phía client.
- Các header scheme, host, port được proxy cấp.
- Issuer và endpoint mà ứng dụng sử dụng.
- Cấu hình frontend URL của realm nếu đang dùng.

Không tắt hostname validation hoặc origin checks như cách sửa nhanh lỗi triển khai. Trước hết cần tìm xem thông tin nào đang sai và lớp nào đã tạo ra thông tin đó.

## 7. Ví dụ một proxy duy nhất với TLS re-encrypt

Giả sử:

| Thành phần | Giá trị minh họa |
|---|---|
| URL public | `https://sso.example.net` |
| Proxy kết nối đến backend từ | `10.20.0.10` |
| Backend Keycloak | `10.20.0.21:8443` |
| Tên được xác minh trên certificate backend | `keycloak.internal.example.net` |
| Họ header | `X-Forwarded-*` |
| Context path ở hai phía | `/` |

Ví dụ này giả định client kết nối trực tiếp đến NGINX, chưa có CDN hoặc load balancer HTTP phía trước. Những giá trị IP và đường dẫn phải thay theo môi trường.

### Phía Keycloak

```bash
bin/kc.sh start \
  --hostname=https://sso.example.net \
  --https-certificate-file=/run/keycloak-tls/server.crt \
  --https-certificate-key-file=/run/keycloak-tls/server.key \
  --proxy-headers=xforwarded \
  --proxy-trusted-addresses=10.20.0.10/32
```

Các tùy chọn database, build tối ưu hóa, secret và vận hành khác được cấu hình riêng. Firewall chỉ cho proxy được duyệt kết nối tới cổng backend; không mở cổng này công khai.

### Phía NGINX

```nginx
upstream keycloak_backend {
    server 10.20.0.21:8443;
}

server {
    listen 443 ssl;
    server_name sso.example.net;

    ssl_certificate     /etc/nginx/tls/public-fullchain.pem;
    ssl_certificate_key /etc/nginx/tls/public-key.pem;

    # Chặn Host ngoài hostname của ví dụ.
    if ($host != "sso.example.net") {
        return 400;
    }

    location / {
        proxy_pass https://keycloak_backend;

        proxy_ssl_server_name on;
        proxy_ssl_name keycloak.internal.example.net;
        proxy_ssl_verify on;
        proxy_ssl_trusted_certificate /etc/nginx/ca/backend-ca.pem;

        proxy_set_header Host              sso.example.net;
        proxy_set_header X-Forwarded-Host  sso.example.net;
        proxy_set_header X-Forwarded-Proto https;
        proxy_set_header X-Forwarded-Port  443;
        proxy_set_header X-Forwarded-For   $remote_addr;

        # Không chuyển tiếp họ header khác hoặc prefix từ client.
        proxy_set_header Forwarded "";
        proxy_set_header X-Forwarded-Prefix "";
        proxy_set_header X-Real-IP "";
    }
}
```

NGINX cho phép ghi lại header gửi tới upstream bằng `proxy_set_header`; giá trị rỗng loại header đó khỏi request gửi đi. Cấu hình `proxy_ssl_verify` và CA tin cậy dùng để xác minh upstream TLS. [NGINX — HTTP proxy module](https://nginx.org/en/docs/http/ngx_http_proxy_module.html).

Trong topology một proxy này, `$remote_addr` được dùng để tạo một giá trị client IP từ kết nối mà NGINX nhận. Không dùng `$http_x_forwarded_for` làm nguồn tin vì đó có thể là dữ liệu client cung cấp.

Mẫu dùng `location /` để minh họa việc chuyển tiếp và chuẩn hóa header. Trước production cần thêm chính sách đường dẫn public/admin theo nhu cầu, quản lý TLS, giới hạn tài nguyên và quan sát. Mẫu không tự cung cấp toàn bộ các kiểm soát đó.

### Nếu dùng edge termination

Cơ chế ghi đè header vẫn cần tương tự, nhưng upstream là HTTP và Keycloak cần `http-enabled=true`. Bỏ phần xác minh TLS backend chỉ khi kiến trúc thực sự chọn đoạn backend HTTP và đã đánh giá bảo vệ đường truyền. Không đổi `X-Forwarded-Proto` thành `http` chỉ vì hop cuối dùng HTTP: trong ví dụ, giao thức phía người dùng vẫn là HTTPS.

## 8. Chuỗi nhiều proxy cần một hợp đồng rõ ràng

Một topology khác có thể là:

```text
Client → CDN/WAF → load balancer → ingress → Keycloak
```

Ở đây, `$remote_addr` của ingress có thể là load balancer. Dùng nguyên mẫu một proxy sẽ ghi nhận IP của hop đó thay vì IP người dùng. Nhưng giữ nguyên chuỗi do client gửi cũng tạo khả năng giả mạo.

Đội vận hành cần thống nhất:

| Lớp | Trách nhiệm |
|---|---|
| Biên nhận traffic ngoài | Loại hoặc ghi đè metadata không đáng tin do client gửi |
| Proxy trung gian | Chỉ nhận traffic hoặc metadata từ lớp trước được phép |
| Proxy cuối | Chuẩn hóa họ header mà Keycloak dùng theo hợp đồng đã chọn |
| Keycloak | Chỉ tin nguồn proxy được phép và xử lý đúng họ header |
| Mạng backend | Ngăn traffic đi tắt và ngăn workload khác giả làm proxy |

Có thể lựa chọn một địa chỉ client đã xác định theo quy tắc tin cậy, hoặc giữ chuỗi đã được chuẩn hóa nếu toàn bộ thành phần xử lý hỗ trợ và được kiểm chứng. Không có quy tắc “luôn lấy địa chỉ đầu tiên” áp dụng an toàn cho mọi chuỗi header.

Với NGINX, module real IP có các tùy chọn như `set_real_ip_from`, `real_ip_header` và `real_ip_recursive` để xác định nguồn được phép cung cấp địa chỉ thay thế. Khi bật cơ chế này, ý nghĩa `$remote_addr` có thể được thay đổi; cần kiểm tra cấu hình và giữ khả năng quan sát peer ban đầu. [NGINX — Real IP module](https://nginx.org/en/docs/http/ngx_http_realip_module.html).

Giới hạn nguồn tại Keycloak không tự chứng minh chuỗi `X-Forwarded-For` đã được làm sạch ở CDN. Mỗi hop phải giữ đúng hợp đồng của mình. Khi thêm một proxy hoặc thay đổi SNAT, cần chạy lại các phép thử giả mạo từ biên.

## 9. Prefix đường dẫn phải khớp với cách rewrite

Giả sử public URL đổi thành `https://sso.example.net/auth`. Có hai mô hình phổ biến:

### Proxy bỏ prefix trước khi gửi backend

```text
Public:  /auth/realms/learning/...
Backend:      /realms/learning/...
```

Keycloak vẫn phục vụ ở root, nhưng URL công khai cần có `/auth`. Có thể cấu hình hostname đầy đủ có prefix theo hướng dẫn của phiên bản, đồng thời bật proxy headers phù hợp và thực hiện rewrite nhất quán ở proxy.

### Proxy và backend cùng dùng prefix

```text
Public:  /auth/realms/learning/...
Backend: /auth/realms/learning/...
```

Keycloak phục vụ với `http-relative-path=/auth`; proxy giữ nguyên URI tương ứng. Không đồng thời bỏ prefix như mô hình trước.

Cần kiểm tra discovery, tài nguyên tĩnh, login callback, account console, admin console nếu có và các đường discovery chuẩn liên quan. Quy tắc `proxy_pass` có hoặc không có phần URI có thể làm thay đổi rewrite ở NGINX, vì vậy không chỉ đổi một biến hostname rồi giả định mọi đường dẫn đã khớp. [Keycloak — Different context paths](https://www.keycloak.org/server/reverseproxy#_different_context_path_on_reverse_proxy).

Nếu dùng `X-Forwarded-Prefix`, proxy phải cấp giá trị có chủ đích theo mô hình được hỗ trợ. Không chuyển tiếp giá trị prefix tùy ý từ client. Tránh trộn cả prefix cấu hình tĩnh và rewrite động mà không có hợp đồng rõ ràng.

## 10. Phân tách truy cập công khai, quản trị và management

### Hostname admin không phải một firewall

Cấu hình `hostname-admin` giúp Keycloak tạo URL cho địa chỉ quản trị riêng. Việc đặt tên admin riêng không tự ngăn Admin REST API hoặc đường quản trị được truy cập qua endpoint khác. Cần áp dụng quy tắc tại proxy và mạng cho bề mặt quản trị theo kiến trúc đã chọn. [Keycloak — Administration hostname](https://www.keycloak.org/server/hostname).

Nếu public proxy chỉ phục vụ đăng nhập và các giao thức cho người dùng, hãy chỉ mở những đường cần thiết đã kiểm chứng. Không chặn quá rộng rồi làm hỏng tài nguyên đăng nhập, account console hoặc endpoint hợp lệ. Danh sách public path phải được rà lại khi nâng cấp hoặc bật chức năng mới.

### Management interface

Health và metrics có thể được phục vụ trên management interface riêng, mặc định là cổng `9000` khi tính năng tương ứng bật. Không chuyển toàn bộ cổng management ra public chỉ để load balancer kiểm tra sức khỏe. Cấu hình probe và mạng giám sát truy cập theo phạm vi cần thiết. [Keycloak — Management Interface](https://www.keycloak.org/server/management-interface).

Admin Console và management interface là hai bề mặt khác nhau. Giấu health endpoint không tự giới hạn quyền quản trị; tạo hostname admin cũng không tự bảo vệ metrics.

## 11. Forwarded header không phải cơ chế xác thực người dùng

IP client sau phân giải vẫn không phải danh tính người dùng. NAT, VPN, mạng di động và proxy của tổ chức có thể khiến nhiều người dùng cùng một IP hoặc một người dùng thay IP.

Không dùng một header như `X-Forwarded-User` tùy ý để thay xác thực OIDC/SAML nếu chưa có thiết kế tích hợp danh tính riêng. Bật `proxy-headers` chủ yếu thiết lập ngữ cảnh request và thông tin kết nối, không biến các header khác thành claim được xác minh.

Tương tự, chuyển certificate client qua một HTTP header là tích hợp đặc biệt. Cần proxy xác minh certificate đúng và Keycloak chỉ nhận dữ liệu từ nguồn tin cậy. Người dùng không được tự đưa một chuỗi certificate vào header rồi được xem là đã vượt qua mTLS.

## 12. Kiểm chứng trước khi đưa vào production

Thực hiện kiểm tra trong môi trường thử nghiệm hoặc một đường kiểm tra được quản trị. Dùng đúng hostname và certificate, không bỏ xác minh TLS để che lỗi cấu hình.

### 12.1. Kiểm tra discovery và URL

```bash
curl --fail --silent --show-error \
  'https://sso.example.net/realms/learning/.well-known/openid-configuration' \
  | jq '{issuer, authorization_endpoint, token_endpoint, jwks_uri}'
```

Kết quả cần dùng hostname, scheme, port và prefix public theo thiết kế. Kiểm tra cả `Location` trong redirect và URL tải tài nguyên qua trình duyệt. Không được xuất hiện `10.20.0.21`, hostname backend hoặc `http://` ngoài chủ đích.

### 12.2. Gửi header giả qua public proxy

```bash
curl --silent --show-error --dump-header - --output /dev/null \
  -H 'X-Forwarded-For: 127.0.0.1' \
  -H 'X-Forwarded-Proto: http' \
  -H 'X-Forwarded-Host: attacker.example.invalid' \
  -H 'X-Forwarded-Port: 81' \
  -H 'Forwarded: for=127.0.0.1;proto=http;host=attacker.example.invalid' \
  'https://sso.example.net/realms/learning/.well-known/openid-configuration'
```

Request giả không được làm thay đổi URL đáng tin hoặc địa chỉ được ghi nhận theo chính sách. Kiểm tra log/event có kiểm soát và dữ liệu Keycloak thực sự sử dụng. Chỉ nhìn HTTP status thành công chưa chứng minh chống giả mạo đã đúng.

Thử cả header lặp, giá trị nhiều phần tử và `X-Forwarded-Prefix` giả theo khả năng của công cụ kiểm thử. Proxy phải từ chối dữ liệu không hợp lệ hoặc chuẩn hóa theo chính sách đã định, không để client quyết định ngữ cảnh tin cậy.

### 12.3. Gọi backend từ nguồn không được phép

Từ một nguồn ngoài danh sách quản trị, xác nhận không kết nối được tới cổng backend. Nếu có đường nội bộ cần truy cập, xác định đó có phải một đường được thiết kế, có cấp header hay không và có thể vượt kiểm soát biên không.

Khi kiểm tra riêng việc bỏ qua header từ peer không tin cậy, thực hiện ở môi trường thử có kiểm soát. Không mở backend production ra Internet chỉ để chạy thử.

### 12.4. Kiểm tra các luồng thực tế

- Đăng nhập OIDC, đổi code và đăng xuất theo các luồng đang dùng.
- Đăng nhập qua identity provider bên ngoài nếu có.
- SAML với URL và callback theo cấu hình thực tế.
- Account Console và chức năng cần origin/cookie.
- Đường admin riêng, cùng việc chặn đường không được công khai.
- Health/metrics từ hệ thống giám sát và việc không truy cập được từ public.

Cuối cùng, kiểm tra lại khi có nhiều instance để chắc rằng cùng chính sách được áp dụng trên mọi node và mọi đường đi qua load balancer.

## 13. Chẩn đoán những lỗi thường gặp

| Hiện tượng | Giả thuyết cần kiểm tra | Hành động điều tra |
|---|---|---|
| Redirect về HTTP hoặc cổng nội bộ | Scheme/port được cấp sai hoặc URL còn động | So hostname cấu hình, header đến backend và response |
| `403` ở thao tác console | Origin không khớp ngữ cảnh public | Kiểm tra proxy-headers, host, scheme và port |
| IP trong event đều là ingress | Chưa chuyển hoặc chưa phân giải đúng client IP | Xác định peer, chuỗi proxy và hợp đồng header |
| Client tự đổi được IP được ghi nhận | Proxy nối thêm dữ liệu không tin hoặc trust quá rộng | Kiểm tra từ biên, giới hạn nguồn và cách ghi đè |
| Sai đường tải CSS/JavaScript | Prefix bị bỏ hoặc thêm hai lần | So URI public, rewrite và relative path |
| Chỉ một số request sai URL | Cấu hình proxy/node khác nhau hoặc nhiều đường vào | Gắn request ID và so từng đường truyền |
| Backend TLS thất bại | Sai CA, SAN, SNI hoặc certificate hết hạn | Kiểm tra xác minh upstream thay vì tắt verify |
| Probe lỗi sau đổi TLS | Probe dùng sai port/scheme/path của management | Kiểm tra cấu hình management và nguồn probe |

Khi thu thập bằng chứng, tránh log bearer token, authorization code, cookie phiên hoặc toàn bộ query string nhạy cảm. Request ID, peer address, metadata đã chuẩn hóa và mã lỗi thường hữu ích hơn một bản dump request đầy đủ.

## 14. Những quyết định cần ghi lại

Một tài liệu triển khai cần mô tả rõ:

- TLS kết thúc ở đâu và backend có xác minh certificate như thế nào.
- Hostname, port và prefix public của từng đường người dùng/quản trị.
- Proxy cuối kết nối từ IP/CIDR nào, kể cả khi có SNAT hoặc sidecar.
- Họ header được dùng và lớp nào có quyền tạo từng giá trị.
- Cách loại metadata client gửi và xử lý chuỗi nhiều proxy.
- Chính sách chặn backend trực tiếp, admin path và management interface.
- Các phép thử chống giả mạo và kết quả mong đợi.
- Những thay đổi hạ tầng nào bắt buộc kiểm chứng lại cấu hình.

Reverse proxy an toàn cần sự nhất quán giữa metadata HTTP, cấu hình hostname và quyền truy cập mạng. Khi các lớp cùng tuân theo một hợp đồng được kiểm chứng, Keycloak có đủ thông tin để xử lý request đúng mà không phải tin lời khai tùy ý từ client.
