# Tổ chức cấu hình theo môi trường và quản lý bằng Git

## 1. Vì sao cấu hình Nginx cần được quản lý như mã nguồn?

Cấu hình Nginx quyết định cách request đi qua hệ thống: virtual host nào nhận request, location nào xử lý URI, upstream nào được chọn, header nào được chuyển tiếp, TLS được kết thúc ở đâu, cache có được dùng không và request lỗi được ghi nhận ra sao. Một thay đổi nhỏ trong cấu hình có thể làm website ngừng truy cập, gửi traffic tới sai backend hoặc làm lộ endpoint nội bộ.

Khi có nhiều môi trường phát triển, staging và production, việc chỉnh sửa trực tiếp file trên từng máy dễ tạo ra khác biệt khó kiểm soát:
- Staging đã sửa timeout nhưng production chưa có thay đổi.
- Một máy production có thêm ACL thủ công mà repository không ghi nhận.
- Hai người cùng chỉnh một virtual host và ghi đè thay đổi của nhau.
- Một bản triển khai mới đưa nhầm hostname hoặc upstream của môi trường khác.
- Không biết phiên bản cấu hình nào đang chạy khi cần rollback.
- Private key, token hoặc mật khẩu bị commit vào Git.

Cách tiếp cận bền vững là xem cấu hình Nginx như mã nguồn: lưu trong Git, review thay đổi, kiểm tra cú pháp và hành vi, phát hành một revision xác định, triển khai có kiểm soát và có khả năng quay lại revision trước.

Bài học này tập trung vào việc **tổ chức cấu hình theo môi trường và quản lý bằng Git** trong module **NETWORK_PROXY_NGINX**. Module thực hành Nginx làm web server và reverse proxy với virtual host, location, upstream, cân bằng tải và TLS/HTTPS; nội dung còn mở rộng sang cache, WebSocket, gRPC, kiểm soát truy cập, giới hạn lưu lượng, logging và chẩn đoán lỗi trước backend.

**Mục tiêu học tập:**

- Thiết kế cấu trúc repository cho cấu hình Nginx dùng chung và theo môi trường.
- Phân biệt cấu hình chung, cấu hình riêng của môi trường và giá trị bí mật.
- Tổ chức virtual host, upstream, snippet và include theo phạm vi rõ ràng.
- Quản lý thay đổi qua branch, pull request, review và tag/release.
- Kiểm tra cấu hình bằng đúng phiên bản Nginx trước khi triển khai.
- Render template an toàn mà không thay nhầm biến Nginx.
- Triển khai release bất biến, reload graceful và kiểm tra sau deploy.
- Rollback nhanh, phát hiện configuration drift và giữ bí mật ngoài Git.

## 2. Nguyên tắc tổ chức cấu hình

### 2.1. Tách phần dùng chung và phần thay đổi theo môi trường

Cấu hình dùng chung nên chứa hành vi ổn định giữa các môi trường:
- Cấu trúc worker/process và event loop.
- Các định dạng log chung.
- Các snippet header bảo mật.
- Quy tắc proxy chuẩn.
- Cấu hình gzip/brotli nếu module và chính sách giống nhau.
- Các quy tắc timeout mặc định.
- Các map dùng chung cho WebSocket hoặc connection handling.

Cấu hình riêng của môi trường thường chứa:
- Domain và `server_name`.
- Địa chỉ upstream hoặc DNS name backend.
- TLS certificate/key path.
- CIDR được phép truy cập admin/health.
- Resolver, proxy timeout hoặc rate limit khác nhau khi có lý do.
- Cache path/size và logging destination.
- Các endpoint tích hợp bên ngoài.

Không tạo ba bản sao hoàn toàn độc lập của cùng một virtual host chỉ vì có ba môi trường. Khi logic giống nhau, dùng một template hoặc snippet chung và truyền vào các giá trị khác nhau. Nếu hành vi thật sự khác, đặt phần khác biệt vào file overlay có tên và phạm vi dễ nhận biết.

### 2.2. Giữ hành vi giữa môi trường nhất quán

Development, staging và production có thể dùng hostname, backend và tài nguyên khác nhau, nhưng nên giữ cùng cấu trúc routing và semantics:
- Cùng URI route và cách xử lý trailing slash.
- Cùng quy tắc chuyển tiếp `Host`, `X-Real-IP` và `X-Forwarded-For`.
- Cùng chính sách chuyển hướng HTTP sang HTTPS nếu topology yêu cầu.
- Cùng cách chọn upstream và xử lý lỗi.
- Cùng quy tắc authentication/authorization.
- Cùng response semantics của health endpoint.

Nếu staging có cấu hình khác production, cần ghi rõ lý do và kiểm tra khác biệt. Một staging không mô phỏng được hành vi production có thể khiến lỗi chỉ xuất hiện sau khi phát hành.

### 2.3. Một nguồn sự thật cho mỗi giá trị

Mỗi giá trị cấu hình nên có một nguồn quản lý rõ:
- Hostname: environment config hoặc deployment inventory.
- Backend endpoint: service discovery hoặc environment overlay.
- Certificate path: secret/certificate manager hoặc mounted secret.
- Rate limit: policy file được review.
- Feature flag: hệ thống cấu hình của ứng dụng hoặc biến được render có kiểm soát.

Tránh khai báo cùng một upstream ở nhiều file hoặc đặt cùng một `server_name` trong các include không liên quan. Giá trị trùng lặp làm cho việc review và điều tra cấu hình thực tế khó hơn.

### 2.4. Cấu hình phải có thể tái tạo

Một release cần tái tạo được từ:
- Commit Git cụ thể.
- Phiên bản Nginx và module tương ứng.
- Bộ giá trị môi trường đã được version hóa.
- Secret/certificate version được tham chiếu.
- Quy trình render và deploy xác định.
- Kết quả kiểm tra trước khi phát hành.

Không nên dựa vào một file đã chỉnh tay trên server mà không biết nó xuất phát từ commit nào.

## 3. Thiết kế cấu trúc repository

### 3.1. Một cấu trúc tham khảo

Repository có thể tổ chức như sau:

~~~text
nginx-config/
├── README.md
├── nginx/
│   ├── nginx.conf
│   ├── conf.d/
│   │   ├── 00-global.conf
│   │   ├── 10-logging.conf
│   │   └── 20-http-defaults.conf
│   ├── snippets/
│   │   ├── proxy-common-headers.conf
│   │   ├── proxy-timeouts.conf
│   │   ├── tls-modern.conf
│   │   └── security-headers.conf
│   ├── sites/
│   │   ├── app.conf
│   │   └── admin.conf
│   └── environments/
│       ├── dev/
│       │   ├── environment.conf
│       │   └── upstreams.conf
│       ├── staging/
│       │   ├── environment.conf
│       │   └── upstreams.conf
│       └── production/
│           ├── environment.conf
│           └── upstreams.conf
├── templates/
│   └── app.conf.template
├── tests/
│   ├── config-contracts.md
│   └── smoke/
└── deploy/
    ├── validate.sh
    └── release.sh
~~~

Đây là cấu trúc gợi ý, không phải cây thư mục bắt buộc của Nginx. Có thể gộp hoặc tách file theo quy mô, miễn là ranh giới giữa common và environment-specific rõ ràng.

### 3.2. Entry point và include

Một file `nginx.conf` có thể include cấu hình chung, virtual host và overlay môi trường:

~~~nginx
worker_processes auto;

events {
    worker_connections 4096;
}

http {
    include       mime.types;
    default_type  application/octet-stream;

    include conf.d/00-global.conf;
    include conf.d/10-logging.conf;
    include conf.d/20-http-defaults.conf;

    include environments/ENVIRONMENT/environment.conf;
    include environments/ENVIRONMENT/upstreams.conf;

    include snippets/*.conf;
    include sites/*.conf;
}
~~~

Trong file thật, `ENVIRONMENT` phải được render thành `dev`, `staging` hoặc `production`, hoặc dùng một entry point riêng cho từng môi trường. Nginx không tự hiểu tên môi trường và không tự chọn thư mục overlay theo một biến shell tùy ý.

Nếu dùng glob như `include sites/*.conf`, hãy đảm bảo mỗi file được include đúng một lần và không tạo server block trùng. Với cấu hình quan trọng, include tường minh có thể giúp reviewer nhìn rõ thứ tự nạp.

### 3.3. Ví dụ overlay theo môi trường

File `environments/staging/upstreams.conf`:

~~~nginx
upstream app_backend {
    zone app_backend 64k;
    server app-staging-01.internal:8080 max_fails=2 fail_timeout=10s;
    server app-staging-02.internal:8080 max_fails=2 fail_timeout=10s;
}
~~~

File `environments/production/upstreams.conf`:

~~~nginx
upstream app_backend {
    zone app_backend 128k;
    server app-prod-01.internal:8080 max_fails=3 fail_timeout=15s;
    server app-prod-02.internal:8080 max_fails=3 fail_timeout=15s;
    server app-prod-03.internal:8080 max_fails=3 fail_timeout=15s;
}
~~~

Tên upstream `app_backend` giống nhau để các virtual host dùng chung cách tham chiếu. Endpoint, số server và zone size khác nhau theo năng lực môi trường. Không đặt địa chỉ production vào file dev/staging chỉ để tiện copy.

### 3.4. Virtual host dùng chung snippet

File `sites/app.conf` có thể chứa server block với hostname/certificate được render hoặc include từ environment:

~~~nginx
server {
    listen 80;
    server_name $APP_HOST_PLACEHOLDER;

    return 301 https://$host$request_uri;
}

server {
    listen 443 ssl;
    http2 on;
    server_name $APP_HOST_PLACEHOLDER;

    ssl_certificate     $TLS_CERT_PATH_PLACEHOLDER;
    ssl_certificate_key $TLS_KEY_PATH_PLACEHOLDER;

    include snippets/tls-modern.conf;
    include snippets/security-headers.conf;

    location / {
        include snippets/proxy-common-headers.conf;
        include snippets/proxy-timeouts.conf;
        proxy_pass http://app_backend;
    }
}
~~~

Các token `$APP_HOST_PLACEHOLDER`, `$TLS_CERT_PATH_PLACEHOLDER` và `$TLS_KEY_PATH_PLACEHOLDER` là placeholder của template. Chúng phải được thay thế trước khi Nginx đọc file. Không commit một file template chưa render làm active config.

Cú pháp bật HTTP/2 có thể khác giữa các phiên bản Nginx. Ví dụ này dùng `http2 on` trên các bản hỗ trợ directive đó; nếu triển khai bản cũ, kiểm tra cú pháp `listen 443 ssl http2` theo phiên bản đang chạy.

### 3.5. Snippet cần có phạm vi rõ ràng

Một snippet nên làm một việc:
- `proxy-common-headers.conf`: chuyển tiếp Host và thông tin client.
- `proxy-timeouts.conf`: timeout kết nối/đọc/ghi.
- `tls-modern.conf`: TLS protocol/cipher/session policy.
- `security-headers.conf`: response headers dùng chung.

Ví dụ `proxy-common-headers.conf`:

~~~nginx
proxy_set_header Host              $host;
proxy_set_header X-Real-IP         $remote_addr;
proxy_set_header X-Forwarded-For   $proxy_add_x_forwarded_for;
proxy_set_header X-Forwarded-Proto $scheme;
~~~

Snippet không nên phụ thuộc ngầm vào biến chỉ có trong một location đặc biệt. Khi include ở nhiều context, kiểm tra directive có hợp lệ trong tất cả context đó không.

### 3.6. Tránh include khó truy vết

Các dấu hiệu cấu trúc cần sửa:
- Nhiều lớp include vòng qua lại.
- Một file có cả global, server và location directives.
- File có tên chung như `misc.conf`, `other.conf`, `new.conf`.
- Hai overlay cùng định nghĩa một upstream.
- Một server block chứa hostname của nhiều môi trường.
- Thứ tự include quyết định policy nhưng không được ghi trong README.

Giữ số lớp include vừa phải. Một reviewer nên lần theo được từ `nginx.conf` tới server block và upstream mà không phải tìm toàn repository.

## 4. Cấu hình theo môi trường mà không làm rò rỉ biến Nginx

### 4.1. Nginx không phải shell template engine

Nginx có directive `env` để giữ một số biến môi trường cho worker process hoặc module cần đọc chúng. Điều đó không có nghĩa có thể viết tùy ý `$UPSTREAM_HOST` trong mọi directive và Nginx sẽ thay bằng environment variable.

Các biến như `$host`, `$scheme`, `$request_uri`, `$remote_addr`, `$proxy_add_x_forwarded_for` là biến runtime của Nginx. Nếu dùng `envsubst` không giới hạn trên file cấu hình, các biến này có thể bị thay thành chuỗi rỗng hoặc giá trị môi trường không liên quan.

Vì vậy cần tách:
- Placeholder template do pipeline quản lý.
- Biến runtime có dấu `$` của Nginx.
- Secret/certificate được mount hoặc lấy từ secret manager.

### 4.2. Render template với allowlist

Ví dụ template có placeholder `$APP_HOST_PLACEHOLDER`, `$UPSTREAM_HOST_PLACEHOLDER`, `$TLS_CERT_PATH_PLACEHOLDER` và `$TLS_KEY_PATH_PLACEHOLDER`:

~~~nginx
upstream app_backend {
    server $UPSTREAM_HOST_PLACEHOLDER:8080;
}

server {
    listen 443 ssl;
    server_name $APP_HOST_PLACEHOLDER;

    ssl_certificate     $TLS_CERT_PATH_PLACEHOLDER;
    ssl_certificate_key $TLS_KEY_PATH_PLACEHOLDER;

    location / {
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_pass http://app_backend;
    }
}
~~~

Trong pipeline, có thể dùng envsubst với danh sách biến được phép thay:

~~~bash
mkdir -p build/sites
envsubst '$APP_HOST_PLACEHOLDER $UPSTREAM_HOST_PLACEHOLDER $TLS_CERT_PATH_PLACEHOLDER $TLS_KEY_PATH_PLACEHOLDER' \
  < templates/app.conf.template \
  > build/sites/app.conf
~~~

Danh sách allowlist giúp giữ nguyên biến Nginx như `$host` và `$remote_addr`. Sau render, kiểm tra file output không còn placeholder chưa thay và không làm mất biến runtime.

### 4.3. Kiểm tra đầu vào trước khi render

Pipeline nên xác thực:
- Hostname đúng định dạng và thuộc domain môi trường.
- Upstream host/port thuộc inventory/service discovery hợp lệ.
- Certificate path và key path nằm trong thư mục mount được phép.
- Giá trị không chứa newline hoặc ký tự có thể làm chèn thêm directive.
- Tất cả biến bắt buộc đã có giá trị.
- Không dùng giá trị dev/staging trong production.

Không đưa input không tin cậy trực tiếp vào template Nginx. Placeholder là một điểm chèn cấu hình; cần validate giá trị trước khi render.

### 4.4. Render phải có thể tái lập

Với cùng commit, cùng bộ biến môi trường và cùng phiên bản renderer, output nên giống nhau. Lưu:
- Commit SHA.
- Environment name.
- Renderer version.
- Hash của rendered config.
- Certificate/secret reference version, không lưu secret value.
- Thời gian render và người/automation thực hiện.

Không cần commit output chứa secret hoặc dữ liệu nhạy cảm vào repository. Có thể lưu artifact đã redacted hoặc checksum trong hệ thống deployment.

## 5. Quản lý khác biệt giữa dev, staging và production

### 5.1. Ví dụ ma trận cấu hình

| Thuộc tính | Dev | Staging | Production |
|---|---|---|---|
| Hostname | `app.dev.example.test` | `app.staging.example.com` | `app.example.com` |
| Upstream | Local/container service | Staging cluster | Production service pool |
| TLS | Dev certificate | Staging certificate | Certificate production |
| Log level | Debug có kiểm soát | Info | Info/warn theo policy |
| Access admin | Developer/VPN | QA/VPN | Bastion/VPN/zero-trust |
| Rate limit | Dễ quan sát, tránh chặn dev | Gần production | Theo SLO/capacity |
| Cache | Có thể tắt hoặc nhỏ | Gần production | Theo tải thực tế |
| Error page | Nội bộ | Staging branding | Public-safe response |

Các giá trị trong bảng là ví dụ. `debug` không nên bật rộng trên production vì có thể tạo log lớn hoặc làm lộ thông tin. Staging nên gần production đủ để kiểm thử, nhưng dùng domain, data và credentials riêng.

### 5.2. Những khác biệt nên hạn chế

Tránh để production có một routing path hoàn toàn khác staging mà không có kiểm thử bổ sung. Nếu production bật cache, TLS termination, WebSocket, gRPC hoặc ACL mà staging không có, lỗi có thể chỉ xuất hiện sau deploy.

Hãy giữ feature/behavior parity cho những phần có thể tái tạo. Nếu cần khác biệt do quy mô hoặc bảo mật, biểu diễn bằng biến/overlay rõ ràng và có test tương ứng.

### 5.3. Không dùng production backend trong dev/staging

Dev/staging cần backend, database, cache và message broker riêng. Kết nối nhầm production có thể:
- Làm dữ liệu test ghi vào dữ liệu thật.
- Gửi notification hoặc webhook thật.
- Tạo tải lên production.
- Bỏ qua kiểm thử migration và tương thích.
- Làm lộ dữ liệu production tới người dùng staging.

Validate hostname và service inventory trong pipeline. Với domain, có thể dùng hậu tố môi trường riêng và kiểm tra không có production hostname trong artifact staging.

### 5.4. Không thay chính sách bảo mật chỉ vì môi trường test

Dùng certificate test hoặc dữ liệu giả là hợp lý, nhưng không nên tắt xác thực, ACL hoặc TLS verification để “cho test chạy”. Nếu có ngoại lệ dev, đặt trong overlay dev, ghi rõ và kiểm tra pipeline không cho artifact đó được phát hành lên production.

## 6. Quản lý cấu hình bằng Git

### 6.1. Repository là nguồn sự thật

Lưu cấu hình trong repository có quyền truy cập giới hạn và lịch sử commit rõ ràng. Một thay đổi nên có:
- Mục đích và ticket/change reference.
- File và môi trường bị ảnh hưởng.
- Before/after hoặc diff dễ review.
- Kiểm tra tự động đã chạy.
- Người review phù hợp.
- Kế hoạch triển khai và rollback khi thay đổi có rủi ro.

Không sửa trực tiếp cấu hình active trên production rồi quên commit. Nếu cần hotfix khẩn cấp, phải đưa thay đổi trở lại repository ngay sau khi ổn định và ghi lại commit/release thực tế.

### 6.2. Branch, pull request và review

Một workflow đơn giản:

~~~text
main
  |
  +-- feature/nginx-rate-limit
  |          |
  |          +-- edit + local validation
  |          +-- pull request
  |          +-- review + CI
  |          +-- merge
  |
  +-- release/nginx-2026-12
             |
             +-- staging deploy
             +-- smoke test
             +-- production approval
             +-- production deploy
~~~

Branch model có thể thay đổi theo tổ chức. Điều quan trọng là mỗi release trỏ tới commit cụ thể và không chỉnh sửa artifact sau khi đã test.

Review nên tập trung:
- Thay đổi `listen`, `server_name`, `location` và thứ tự match.
- `proxy_pass` có làm thay đổi URI semantics không.
- Upstream, DNS resolver và retry policy.
- TLS version/certificate/key path.
- ACL, trusted proxy và forwarded headers.
- Cache key/bypass, rate limit và connection limit.
- Log có chứa dữ liệu nhạy cảm không.
- Include path và scope của directive.

### 6.3. Commit nhỏ và mô tả cụ thể

Ví dụ commit message:
- `nginx: add staging upstream pool`
- `nginx: tighten admin location allowlist`
- `nginx: update TLS certificate reference`
- `nginx: add request timing fields to access log`

Tránh commit message chung như `fix`, `update config` hoặc `changes`. Commit nhỏ giúp rollback một thay đổi mà không phải hoàn nguyên nhiều tính năng không liên quan.

### 6.4. Review diff, không chỉ đọc file cuối

Các thay đổi quan trọng có thể nằm trong một dòng:
- `proxy_pass http://backend;` đổi thành `proxy_pass http://backend/;` có thể thay đổi cách URI được chuyển.
- `location /api/` đổi thành `location ^~ /api/` thay đổi ưu tiên match.
- Thêm `allow` mà thiếu `deny all` có thể làm policy không như mong muốn.
- Thay `X-Forwarded-For` bằng raw client header có thể mở đường spoofing.
- Thay certificate path có thể khiến reload thất bại nếu file không tồn tại hoặc quyền đọc sai.

Reviewer nên xem cả diff và cấu hình đã render cuối cùng, vì template/overlay có thể tạo ra output khác dự kiến.

### 6.5. Tag và artifact release

Khi cấu hình đã được kiểm tra, tạo tag hoặc release gắn với commit SHA. Artifact production phải được dựng từ commit đó, không lấy `latest` hoặc branch đang thay đổi.

Ghi nhận:
- Git commit/tag.
- Nginx binary/version và modules.
- Environment.
- Rendered config hash.
- Secret/certificate version reference.
- Kết quả `nginx -t`.
- Kết quả smoke test.
- Thời gian và trạng thái deploy.

Release immutable giúp truy vết chính xác máy nào đang chạy revision nào.

## 7. Secrets, certificate và quyền truy cập repository

### 7.1. Không commit private key hoặc credential

Repository cấu hình thường cần tham chiếu tới TLS private key, API token, Basic Authentication password file, credential truy cập dịch vụ bên ngoài và secret dùng trong health check hoặc webhook.

Các giá trị này không nên được commit vào Git, kể cả repository private. Lịch sử Git giữ lại nội dung đã commit; xóa file ở commit mới không xóa secret khỏi lịch sử cũ.

Đưa secret vào secret manager, hệ thống quản lý certificate hoặc secret mount của nền tảng triển khai. Repository chỉ lưu path/reference và tên secret version nếu cần.

### 7.2. Certificate và private key trên máy Nginx

Ví dụ cấu hình:

~~~nginx
ssl_certificate     /etc/nginx/secrets/app/fullchain.pem;
ssl_certificate_key /etc/nginx/secrets/app/private.key;
~~~

Đảm bảo:
- File certificate và private key đã được provision trước khi test/reload.
- Master process có quyền đọc private key.
- Thư mục secret không cho user không cần thiết truy cập.
- Private key không nằm trong image hoặc artifact công khai.
- Quy trình rotation giữ certificate/key cũ cho tới khi reload thành công.
- Có kiểm tra expiry và hostname/SAN của certificate.

Có thể lưu đường dẫn certificate trong environment config, nhưng nội dung private key phải đến từ secret/certificate manager. Không ghi private key vào log hoặc output của CI.

### 7.3. File .gitignore và secret scanning

Ví dụ:

~~~gitignore
.env
.env.*
!.env.example
*.key
*.pem
secrets/
rendered/
build/
~~~

Quy tắc ignore phải phù hợp repository. Một số certificate public có thể được version hóa nếu tổ chức cho phép; private key thì không. Đừng dựa riêng vào .gitignore: file đã được track vẫn có thể tiếp tục xuất hiện trong commit.

Bật secret scanning và kiểm tra trước merge. Nếu secret đã bị commit, hãy revoke/rotate secret trước, sau đó mới xử lý lịch sử Git theo quy trình bảo mật. Xóa dòng trong commit mới không làm credential cũ mất hiệu lực.

### 7.4. Phân quyền repository và production deploy

Không phải ai có quyền đọc cấu hình cũng cần quyền deploy production. Tách quyền đọc repository, approve pull request, tạo release/tag, lấy secret production, chạy deployment và truy cập shell trên máy production.

Dùng identity của automation có scope tối thiểu. Không lưu SSH private key, deploy token hoặc cloud credential trong file cấu hình hay biến log được in ra CI.

## 8. Kiểm tra cấu hình trước khi phát hành

### 8.1. Kiểm tra bằng đúng phiên bản Nginx

Cú pháp directive và module có thể khác theo phiên bản hoặc package build. CI nên dùng binary/container image tương ứng với phiên bản production dự kiến.

Ví dụ kiểm tra cấu hình candidate:

~~~bash
nginx -t -c /workspace/build/nginx.conf
~~~

Nếu cấu hình dùng include path tương đối hoặc prefix tùy chỉnh, cung cấp prefix tương ứng bằng -p:

~~~bash
nginx -t -p /workspace/build/ -c nginx.conf
~~~

Với đường dẫn tương đối như `include mime.types;`, prefix phải chứa file được tham chiếu hoặc cấu hình phải dùng đường dẫn tuyệt đối phù hợp với package. `-p` thay đổi cách Nginx phân giải các đường dẫn tương đối; vì vậy candidate cần có đầy đủ file phụ thuộc trong đúng prefix đã chọn.

nginx -t kiểm tra cú pháp và cố mở các file được tham chiếu như certificate/key, log path hoặc include. Nó không chứng minh DNS upstream phân giải được trong production, firewall cho phép kết nối, backend trả đúng response hay mọi route hoạt động.

### 8.2. Kiểm tra cấu hình đầy đủ sau include

Dùng:

~~~bash
nginx -T -c /workspace/build/nginx.conf
~~~

Lệnh này in cấu hình đã nạp, gồm các file include. Nó giúp phát hiện server block trùng hoặc sai hostname, include bị thiếu hoặc được nạp hai lần, directive nằm sai context, upstream/location không giống dự định và overlay môi trường bị đưa nhầm vào artifact.

Output có thể chứa thông tin nhạy cảm hoặc topology nội bộ. Chỉ lưu trong artifact/log được bảo vệ và redacted trước khi chia sẻ.

### 8.3. Kiểm tra tĩnh và hợp đồng cấu hình

Ngoài nginx -t, CI có thể kiểm tra:
- Không còn placeholder template chưa render.
- Production artifact không chứa hostname dev/staging.
- Certificate/key path nằm trong danh sách cho phép.
- Không có server_name trùng ngoài dự kiến.
- Admin/health route có access policy.
- Mọi upstream được tham chiếu đã được định nghĩa.
- Location quan trọng có đúng proxy_pass, timeout và header policy.
- Không có directive debug hoặc test-only trong production.

Các kiểm tra chuỗi hỗ trợ reviewer, không thay thế parser Nginx. Regex đơn giản có thể hiểu sai cú pháp phức tạp; dùng nginx -t cho cú pháp và test hành vi cho routing.

### 8.4. Kiểm tra hành vi bằng smoke test

Sau khi dựng artifact staging, gửi request cho các route quan trọng: HTTP redirect sang HTTPS, đúng virtual host với Host/SNI, static asset, API/upstream, WebSocket Upgrade, gRPC, health endpoint, ACL admin, cache HIT/MISS/BYPASS và rate limit trong/vượt ngưỡng có kiểm soát.

Ví dụ:

~~~bash
curl --resolve app.staging.example.com:443:10.20.0.15 \
  --connect-timeout 2 --max-time 5 -sS -D - \
  https://app.staging.example.com/health/app
~~~

Smoke test cần xác nhận status và nội dung response phù hợp, không chỉ exit code của curl. Với API, dùng dữ liệu test và thao tác an toàn/idempotent.

### 8.5. Ma trận CI đề xuất

| Giai đoạn | Kiểm tra | Mục đích |
|---|---|---|
| Pull request | Diff review, secret scan, placeholder scan | Phát hiện thay đổi rủi ro trước merge |
| Build | Render config theo từng môi trường | Tạo artifact đúng input |
| Syntax | nginx -t trên binary tương thích | Phát hiện cú pháp/context/file lỗi |
| Inspection | nginx -T có kiểm soát | Xác minh include và cấu hình cuối |
| Integration | Smoke test HTTP/TLS/upstream | Xác minh hành vi thực tế |
| Staging | Probe và log/metrics | Kiểm tra gần production |
| Release | Commit SHA, artifact hash, approval | Khóa revision sẽ triển khai |

Nếu có nhiều phiên bản Nginx đang chạy, kiểm tra từng phiên bản tương ứng. Một config test pass với binary mới không đảm bảo binary cũ trên một số node hiểu cùng directive.

## 9. Phát hành cấu hình an toàn

### 9.1. Chuẩn bị release bất biến

Một cách triển khai là tạo thư mục riêng cho mỗi release:

~~~text
/etc/nginx/
├── nginx.conf -> /etc/nginx/releases/COMMIT_SHA/nginx.conf
└── releases/
    ├── 9f3a1c2/
    │   ├── nginx.conf
    │   ├── conf.d/
    │   ├── sites/
    │   └── snippets/
    └── b72d4e8/
        ├── nginx.conf
        ├── conf.d/
        ├── sites/
        └── snippets/
~~~

Tên release có thể là commit SHA hoặc release ID. Không sửa nội dung release đã triển khai; tạo thư mục mới cho revision tiếp theo.

Cấu hình nên dùng include path tuyệt đối tới thư mục release hoặc một quy ước prefix nhất quán đã được kiểm thử. Các path tới certificate, log và runtime files thường nằm ngoài release directory để secret và dữ liệu vận hành được quản lý riêng.

### 9.2. Quy trình deploy

Một trình tự an toàn:

1. Lấy artifact từ commit đã được approve.
2. Render overlay cho đúng environment.
3. Copy vào thư mục release mới.
4. Đặt owner/permission phù hợp.
5. Kiểm tra mọi include, certificate và file phụ thuộc tồn tại.
6. Chạy nginx -t trên candidate config.
7. Chạy smoke test trên staging/canary.
8. Chuyển symlink active sang release mới.
9. Chạy lại nginx -t qua active path.
10. Reload Nginx theo service unit đang dùng.
11. Kiểm tra health endpoint, status, error log và upstream metrics.
12. Ghi commit SHA và release ID vào deployment record.

Không thay file đang chạy từng phần trong lúc Nginx có thể đọc chúng. Release directory bất biến giúp tránh trạng thái nửa cũ nửa mới khi deploy nhiều file.

### 9.3. Chuyển symlink atomic trên Linux

Nếu dùng symlink nginx.conf trỏ tới release, có thể tạo symlink tạm trong cùng filesystem rồi rename:

~~~bash
ln -s /etc/nginx/releases/NEW_RELEASE/nginx.conf /etc/nginx/nginx.conf.next
mv -Tf /etc/nginx/nginx.conf.next /etc/nginx/nginx.conf
~~~

mv -T là tùy chọn của GNU coreutils trên Linux. Symlink tạm và đích cần nằm trên cùng filesystem để rename là atomic. Kiểm tra platform và cách quản lý symlink trước khi dùng trong automation; không thay symlink active bằng một chuỗi thao tác xóa rồi copy file từng phần.

Ví dụ này giả định include trong candidate config trỏ tới đúng release path. Nếu include dùng đường dẫn tương đối, phải kiểm tra prefix của Nginx và test candidate theo cùng quy ước với service đang chạy.

### 9.4. Reload graceful

Sau khi cấu hình mới đã qua kiểm tra, reload Nginx:

~~~bash
nginx -t
systemctl reload nginx
~~~

Reload graceful thường khiến master process đọc cấu hình mới và khởi động worker mới; worker cũ ngừng nhận connection mới và hoàn tất các request/connection đang xử lý theo cơ chế shutdown graceful.

Điều này khác restart cứng. Tuy nhiên, reload không đảm bảo mọi kết nối dài như WebSocket hoặc stream kết thúc ngay; worker cũ có thể tiếp tục tồn tại cho tới khi các connection hoàn tất hoặc hết thời gian graceful shutdown.

Lệnh systemctl reload nginx phụ thuộc ExecReload của unit. Xác minh unit thực tế gọi đúng binary và đúng config path, đặc biệt nếu triển khai bằng -c hoặc prefix tùy chỉnh. Không giả định mọi package/service unit có cùng cách reload.

### 9.5. Canary và rollout theo nhóm

Với nhiều Nginx node:
- Deploy một node canary trước.
- Đưa node đó vào kiểm tra riêng hoặc giới hạn traffic.
- Chạy smoke test và quan sát 4xx/5xx, latency, upstream errors, TLS và log.
- Mở rộng sang một nhóm nhỏ.
- Tiếp tục rollout theo batch.
- Dừng rollout nếu canary hoặc nhóm mới có dấu hiệu suy giảm.

Đừng cập nhật đồng thời mọi node nếu chưa xác minh config mới tương thích với backend, certificate, DNS và traffic thực tế. Một rollout theo batch giúp giới hạn phạm vi ảnh hưởng.

## 10. Rollback và xử lý sự cố triển khai

### 10.1. Giữ lại release trước

Không xóa release đang được dùng gần nhất ngay sau deploy. Giữ ít nhất một số revision đã xác minh để rollback nhanh, đồng thời có retention policy tránh đầy disk.

Deployment record cần biết release hiện tại, release trước đó, commit SHA tương ứng, config hash, thời gian deploy và kết quả health/smoke test.

### 10.2. Rollback bằng cách chuyển lại revision

Nếu release mới gây lỗi, chuyển symlink về release trước, test và reload:

~~~bash
ln -s /etc/nginx/releases/PREVIOUS_RELEASE/nginx.conf /etc/nginx/nginx.conf.rollback
mv -Tf /etc/nginx/nginx.conf.rollback /etc/nginx/nginx.conf

nginx -t
systemctl reload nginx
~~~

Sau rollback:
- Kiểm tra service và listener.
- Gọi lại HTTP/TLS health check.
- Kiểm tra upstream status và error log.
- Xác nhận traffic quay về trạng thái ổn định.
- Ghi nguyên nhân và release bị rollback.

Không xóa release lỗi ngay khi rollback. Giữ artifact và log để điều tra, nhưng bảo đảm chúng không còn là active config.

### 10.3. Khi nginx -t thất bại

Nếu candidate nginx -t thất bại:
- Không chuyển active symlink.
- Đọc lỗi và xác định file/line.
- Kiểm tra include path, directive context, module và file certificate.
- Sửa trong Git, tạo commit/release mới và chạy lại CI.

Nếu nginx -t sau khi chuyển active path thất bại, đừng reload. Chuyển lại symlink về revision trước và xác minh cấu hình cũ vẫn hợp lệ.

### 10.4. Khi reload báo thành công nhưng request lỗi

Reload thành công chỉ cho biết Nginx đã chấp nhận cấu hình và bắt đầu áp dụng. Vẫn cần kiểm tra:
- DNS upstream và kết nối backend.
- TLS certificate/SNI.
- server_name và location match.
- URI semantics của proxy_pass.
- ACL, forwarded headers và trusted proxy.
- Cache/rate limit policy.
- WebSocket/gRPC protocol handling.
- Error log, access log và upstream timing.

Một số lỗi chỉ xuất hiện khi có request thực tế hoặc khi traffic tới một route cụ thể.

### 10.5. Database/schema và backend compatibility

Rollback Nginx config không tự rollback backend release hoặc database migration. Nếu config mới phụ thuộc API/backend schema mới, cần phối hợp thứ tự deploy và compatibility window. Giữ API tương thích ngược trong giai đoạn rollout hoặc có kế hoạch rollback đồng bộ với service owner.

## 11. Phát hiện configuration drift

### 11.1. Drift là gì?

Configuration drift xảy ra khi cấu hình đang chạy khác với cấu hình được Git/deployment system mong đợi. Nguyên nhân có thể là:
- Người vận hành sửa trực tiếp trên server.
- Một automation khác ghi file.
- Hotfix không được commit lại.
- Node bị bỏ qua trong rollout.
- Secret/certificate mount hoặc environment overlay không đồng nhất.
- Một node giữ release cũ sau khi deploy thất bại.

Drift làm cho cùng một request có thể hoạt động khác nhau tùy node được load balancer chọn.

### 11.2. So sánh desired state với active state

Theo dõi:
- Release ID/commit SHA trên mỗi node.
- Hash của file cấu hình đã render.
- Nginx version và build modules.
- Environment overlay version.
- Certificate reference/version.
- Thời gian deploy và kết quả reload.
- Trạng thái symlink active.

Có thể kiểm tra revision qua file metadata do deployment tạo, ví dụ release-info.txt. File metadata không chứa secret và phải được tạo cùng artifact.

### 11.3. Dùng nginx -T để điều tra effective config

nginx -T in cấu hình sau include và có thể giúp so sánh với artifact dự kiến. Nhưng output có thể chứa đường dẫn nội bộ, header nhạy cảm hoặc credential được nhúng sai cách. Chỉ lưu ở nơi có quyền truy cập phù hợp và redacted trước khi gửi ra ngoài.

Hash của file trên disk giúp phát hiện thay đổi byte-level. So sánh nginx -T giúp phát hiện khác biệt trong cấu hình được include. Cả hai không chứng minh mọi trạng thái runtime như DNS result, peer membership hay secret value bên ngoài đều giống nhau.

### 11.4. Drift detection và remediation

Khi phát hiện drift:
1. Xác định node và file/setting khác biệt.
2. So sánh với deployment record và Git commit.
3. Kiểm tra thay đổi có phải hotfix được phê duyệt không.
4. Nếu hợp lệ, đưa thay đổi vào Git và tạo release mới.
5. Nếu không hợp lệ, khôi phục node về artifact đã approve.
6. Chạy nginx -t, reload nếu cần và smoke test.
7. Ghi lại nguyên nhân để tránh tái diễn.

Không tự động ghi đè mọi drift ngay lập tức nếu chưa hiểu nguồn thay đổi. Một hotfix đang xử lý sự cố có thể bị mất nếu automation cưỡng ép desired state mà không có bước phối hợp.

## 12. Quy trình GitOps và vận hành hằng ngày

### 12.1. Workflow từ thay đổi tới production

~~~text
Developer
   |
   v
Git branch + commit
   |
   v
Pull request / review
   |
   v
CI: render + secret scan + nginx -t
   |
   v
Staging deploy
   |
   v
HTTP/TLS/upstream smoke tests
   |
   v
Release tag + immutable artifact
   |
   v
Production canary
   |
   v
Batch rollout + health monitoring
   |
   v
Deployment record + drift check
~~~

GitOps không chỉ có nghĩa là “đặt file trong Git”. Cần có controller/automation đồng bộ desired state, review/approval, kiểm tra drift và quy trình xử lý khi môi trường thực tế khác repository.

### 12.2. README của repository cần trả lời gì?

README nên mô tả:
- Cấu trúc thư mục và entry point.
- Cách chọn environment.
- Cách render template và validate input.
- Phiên bản Nginx/module được hỗ trợ.
- Lệnh chạy nginx -t và smoke test.
- Cách cấp certificate/secret.
- Quy trình pull request, release và deploy.
- Cách rollback.
- Owner và kênh xử lý sự cố.

Người vận hành mới cần có khả năng dựng lại cấu hình staging từ commit và tài liệu, không cần hỏi một người duy nhất về các bước ẩn.

### 12.3. Tần suất rà soát

Rà soát cấu hình:
- Trước và sau thay đổi lớn về backend/topology.
- Khi nâng cấp Nginx hoặc module.
- Khi rotate certificate.
- Khi thêm virtual host, route, cache hoặc rate policy.
- Sau sự cố production/hotfix.
- Theo chu kỳ kiểm tra drift đã định nghĩa.

Đừng chỉ rà soát khi có sự cố. Một cấu hình không còn được dùng nên được loại bỏ qua pull request để tránh tạo nhầm lẫn về server block và upstream đang có hiệu lực.

## 13. Bài lab: phát hành cấu hình staging rồi promotion lên production

### 13.1. Mục tiêu và giả định

Lab mô phỏng một repository quản lý Nginx reverse proxy cho hai môi trường staging và production. Mục tiêu:
- Cùng một cấu trúc virtual host được dùng ở hai môi trường.
- Mỗi môi trường có hostname và upstream riêng.
- Pipeline render cấu hình từ commit cụ thể.
- Candidate config được kiểm tra trước khi active.
- Staging được smoke test trước khi promotion.
- Production deploy theo release directory và có rollback.

Dùng máy Linux hoặc container staging riêng. Các hostname và địa chỉ dưới đây chỉ là ví dụ; thay bằng hạ tầng lab. Không thực hiện lệnh deploy trên production thật khi chưa có change window và người vận hành chịu trách nhiệm.

### 13.2. Chuẩn bị repository

Tạo repository với các thành phần tối thiểu:
- nginx.conf làm entry point.
- sites/app.conf làm virtual host.
- snippets/proxy-common-headers.conf.
- nginx/environments/staging/upstreams.conf.
- nginx/environments/production/upstreams.conf.
- File metadata không chứa secret để ghi environment và release ID.

Khởi tạo Git và commit cấu hình nền:

~~~bash
git init
git add nginx templates tests deploy README.md
git diff --cached --check
git commit -m "nginx: add base reverse proxy configuration"
~~~

Tên thư mục có thể thay đổi theo cấu trúc đã chọn. Đảm bảo mỗi file được include một lần và không có server_name/upstream trùng ngoài dự kiến.

### 13.3. Render cấu hình staging

Chọn hostname staging, upstream staging và certificate staging. Render template bằng allowlist, sau đó xác minh:
- Không còn placeholder.
- Không có hostname production.
- Nginx variables như $host và $remote_addr vẫn còn nguyên.
- Certificate path tồn tại và worker/master có quyền đọc.
- Upstream chỉ trỏ tới backend staging.

Lưu rendered output trong thư mục build ngoài source template. Không commit private key hoặc file output chứa secret.

### 13.4. Validate và test staging

Chạy kiểm tra cú pháp bằng đúng Nginx version:

~~~bash
nginx -t -p /workspace/build/staging/ -c nginx.conf
~~~

Sau đó chạy smoke test với Host/SNI staging, kiểm tra redirect, API route, health endpoint, response headers và upstream timing. Nếu dùng container, mount candidate config vào image cùng version với production để test.

Lưu commit SHA, hash artifact, Nginx version và kết quả kiểm tra. Nếu có lỗi, sửa source trong Git, commit mới và chạy lại pipeline; không sửa trực tiếp output đã render rồi coi đó là release.

### 13.5. Tạo release bất biến

Sau khi staging pass, tạo artifact gắn với commit SHA. Trên node staging, copy artifact vào thư mục release riêng, kiểm tra quyền file và chạy nginx -t qua đường dẫn release.

Nếu dùng symlink, kiểm tra target hiện tại và target mới trước khi đổi. Chuyển symlink trong cùng filesystem bằng thao tác rename atomic, rồi reload graceful.

### 13.6. Promotion lên production

Promotion sử dụng cùng commit đã được staging xác nhận, nhưng render lại với overlay production và secret/certificate production. Không copy artifact staging rồi chỉ đổi hostname bằng thao tác thủ công.

Trước khi deploy:
- Xác minh commit SHA được approve.
- Xác minh production upstream và certificate reference.
- Chạy CI/nginx -t với version production.
- Kiểm tra không có hostname hoặc endpoint staging.
- Có release trước để rollback.

Deploy một node canary, kiểm tra health và traffic, sau đó rollout theo batch. Ghi lại commit, release ID, config hash, thời gian và kết quả.

### 13.7. Mô phỏng rollback

Tạo một thay đổi staging có chủ đích làm smoke test thất bại, ví dụ hostname test sai hoặc upstream test không tồn tại. Không promotion thay đổi này lên production.

Nếu một release đã active gây lỗi:
1. Dừng rollout.
2. Ghi nhận status, log và node bị ảnh hưởng.
3. Chuyển symlink về release trước.
4. Chạy nginx -t.
5. Reload graceful.
6. Smoke test lại.
7. Đối chiếu commit/hash đang chạy với deployment record.

Lab hoàn thành khi có thể chỉ ra commit nào tạo release, staging đã test revision nào, production đang chạy revision nào và cách quay lại revision trước.

## 14. Bài tập thực hành kèm đáp án gợi ý

### Bài 1 — Staging và production lệch routing

Staging dùng /api/ trỏ tới app_backend, production lại có một location riêng trỏ tới legacy_backend mà không có test.

**Gợi ý:** Xác định khác biệt có chủ ý hay drift. Nếu là yêu cầu nghiệp vụ, biểu diễn thành overlay có tên, review và smoke test riêng. Nếu không, đồng bộ routing từ source chung.

### Bài 2 — envsubst làm mất biến Nginx

Sau render, cấu hình không còn $host và $remote_addr.

**Gợi ý:** envsubst đã thay quá rộng. Chỉ định allowlist biến template cần thay; kiểm tra output giữ nguyên biến runtime của Nginx.

### Bài 3 — nginx -t pass nhưng request trả 502

**Gợi ý:** nginx -t kiểm tra cú pháp và file tham chiếu, không kiểm tra backend. Kiểm tra DNS, kết nối upstream, firewall, timeout và error log bằng smoke test từ đúng network path.

### Bài 4 — Secret bị commit

Một private key đã được commit vào repository private rồi xóa ở commit sau.

**Gợi ý:** Xem key là đã lộ. Revoke/rotate certificate/key, kiểm tra quyền truy cập và secret scanning; xử lý lịch sử Git theo quy trình bảo mật. Xóa file mới không làm key cũ mất hiệu lực.

### Bài 5 — Review một thay đổi proxy_pass

Diff đổi proxy_pass http://app_backend; thành proxy_pass http://app_backend/;.

**Gợi ý:** Kiểm tra URI mapping vì dấu slash có thể thay đổi phần URI được chuyển upstream. Thêm test cho path có prefix, query string và trailing slash.

### Bài 6 — Nginx reload thành công nhưng WebSocket bị ngắt

**Gợi ý:** Reload graceful tạo worker mới nhưng worker cũ cần xử lý connection dài. Kiểm tra worker_shutdown_timeout, client reconnect behavior và rollout; không giả định mọi WebSocket sống vô hạn qua reload.

### Bài 7 — Một node chạy release cũ

Load balancer phân phối traffic tới node mới và node cũ, gây hành vi không nhất quán.

**Gợi ý:** Đối chiếu release ID/commit SHA và config hash trên từng node. Dừng rollout, hoàn tất hoặc rollback node lệch, sau đó kiểm tra health và drift.

### Bài 8 — CI test pass nhưng production reload thất bại

**Gợi ý:** So sánh Nginx version/modules, certificate path, permission, include path, prefix và service unit. Test bằng binary/config/runtime dependency tương ứng production.

### Bài 9 — Người vận hành sửa trực tiếp file trên server

Một hotfix đã sửa active config nhưng chưa được commit.

**Gợi ý:** Ghi nhận diff và lý do hotfix, đưa thay đổi vào Git, review và tạo release mới. Kiểm tra các node khác để phát hiện drift.

### Bài 10 — Cần rollback Nginx nhưng backend cũng vừa deploy

**Gợi ý:** Kiểm tra compatibility giữa config cũ và API/backend mới. Rollback Nginx không tự rollback backend hoặc database. Phối hợp release dependency và giữ compatibility window.

## 15. Checklist trước mỗi lần phát hành

- **Source:** Mọi thay đổi có commit SHA và pull request được review?
- **Scope:** Đã xác định file và môi trường bị ảnh hưởng?
- **Parity:** Staging có mô phỏng các hành vi production quan trọng?
- **Template:** Placeholder đã được render bằng allowlist và validate?
- **Secrets:** Không có private key, token hoặc credential trong Git/artifact/log?
- **Version:** CI dùng đúng Nginx version và modules?
- **Syntax:** nginx -t pass với candidate config?
- **Effective config:** nginx -T đã được kiểm tra và lưu an toàn?
- **Routing:** server_name, location, proxy_pass và upstream đúng?
- **TLS:** Certificate/key path, permission, hostname và expiry hợp lệ?
- **Security:** ACL, trusted proxy, headers và admin route đã được review?
- **Observability:** Access/error log, upstream timing và health endpoint hoạt động?
- **Smoke test:** HTTP redirect, HTTPS/SNI, API, WebSocket/gRPC và health route được test theo feature thực tế?
- **Artifact:** Release bất biến có commit ID và hash?
- **Canary:** Có bước deploy node/nhóm nhỏ và tiêu chí dừng rollout?
- **Reload:** Service unit dùng đúng config path và reload graceful?
- **Rollback:** Release trước còn tồn tại, test được và tương thích backend?
- **Drift:** Mỗi node báo đúng release ID/config hash sau deploy?
- **Record:** Deployment record có commit, environment, thời gian, kết quả và owner?

## 16. Tổng kết

1. **Cấu hình Nginx là mã nguồn vận hành.** Lưu trong Git để review, truy vết và tái tạo.
2. **Tách common config và environment overlay.** Giữ routing/security behavior nhất quán, chỉ thay hostname, upstream, certificate và giá trị thực sự khác.
3. **Tổ chức include theo trách nhiệm.** Virtual host, upstream và snippet phải có scope rõ, tránh duplicate và include vòng.
4. **Render template có allowlist.** Nginx runtime variables như $host và $remote_addr phải được giữ nguyên.
5. **Giữ secret ngoài Git.** Repository chỉ chứa reference/path; private key và credential đến từ secret manager hoặc secure mount.
6. **CI phải dùng đúng Nginx version/module.** nginx -t kiểm tra cú pháp, còn smoke test kiểm tra routing/TLS/upstream thực tế.
7. **Phát hành release bất biến.** Mỗi artifact gắn với commit SHA và environment đã render.
8. **Reload graceful và rollout theo batch.** Canary giúp giới hạn phạm vi ảnh hưởng; connection dài cần được tính tới.
9. **Rollback phải kiểm tra dependency.** Nginx config rollback không tự đảo backend release hoặc database migration.
10. **Phát hiện drift liên tục.** So sánh release ID, config hash và effective config trên từng node.

Quản lý cấu hình Nginx bằng Git giúp mọi môi trường có thể tái tạo từ một revision đã review. Khi kết hợp render có kiểm soát, CI đúng phiên bản, release bất biến, reload graceful, canary và rollback, thay đổi virtual host, upstream, TLS, cache hay policy có thể được phát hành theo quy trình có thể kiểm tra và truy vết.

**Tài liệu tham khảo chính thức:**

- [Nginx Beginner's Guide — configuration and reload](https://nginx.org/en/docs/beginners_guide.html)
- [Nginx command-line parameters — -c, -p, -t and -T](https://nginx.org/en/docs/switches.html)
- [Nginx Core module — include, env and worker process directives](https://nginx.org/en/docs/ngx_core_module.html)
- [Nginx SSL module — certificate and private key directives](https://nginx.org/en/docs/http/ngx_http_ssl_module.html)
- [Git documentation — Branching and workflows](https://git-scm.com/book/en/v2/Git-Branching-Branching-Workflows)
- [GNU gettext — envsubst manual](https://www.gnu.org/software/gettext/manual/html_node/envsubst-Invocation.html)
- [Kubernetes — Declarative configuration and GitOps concepts](https://kubernetes.io/docs/concepts/cluster-administration/manage-deployment/)
