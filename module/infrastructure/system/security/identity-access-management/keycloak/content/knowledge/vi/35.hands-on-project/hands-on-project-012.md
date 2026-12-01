# Triển khai sau reverse proxy với TLS và giám sát

Bài thực hành này dựng Keycloak phía sau Nginx, kết thúc TLS tại reverse proxy, sử dụng PostgreSQL và thu thập metrics bằng Prometheus. Bạn sẽ kiểm tra hostname công khai, ranh giới tin cậy của forwarded headers, đường quản trị và các tín hiệu vận hành khi một thành phần gặp lỗi.

Kết quả cần đạt là một đường đăng nhập HTTPS hoạt động với issuer nhất quán và một hệ thống quan sát giúp phân biệt lỗi proxy, lỗi Keycloak, lỗi database và lỗi xác thực. Ví dụ không phụ thuộc Java hay Spring Security.

## 1. Kiến trúc và giới hạn của lab

```mermaid
flowchart LR
    U[Trình duyệt] -->|HTTPS 443| N[Nginx]
    N -->|HTTP nội bộ 8080| K[Keycloak]
    K -->|Kết nối database nội bộ| D[PostgreSQL]
    P[Prometheus] -->|HTTP nội bộ 9000 /metrics| K
    T[Công cụ chẩn đoán nội bộ] -->|9000 /health/ready| K
```

Quy ước:

| Thành phần | Địa chỉ hoặc vai trò |
|---|---|
| Hostname đăng nhập | `sso.lab.example` |
| URL công khai | `https://sso.lab.example` |
| Realm thử nghiệm | `ops-lab` |
| Keycloak HTTP | Chỉ trong mạng container, cổng 8080 |
| Management interface | Chỉ trong mạng giám sát, cổng 9000 |
| Prometheus UI | `http://127.0.0.1:9090` trên máy lab |
| Database | Không publish cổng ra host |

Đây là lab một nút trên máy cá nhân. Nó không cung cấp tính sẵn sàng cao và chưa thay thế thiết kế backup, quản lý khóa hoặc vận hành production. TLS chỉ bảo vệ đoạn từ trình duyệt tới Nginx; đoạn từ proxy tới Keycloak dùng HTTP trong mạng lab. Nếu mạng nội bộ không đáp ứng yêu cầu tin cậy, phải thiết kế TLS cho đoạn đó thay vì gọi đây là mã hóa đầu cuối.

## 2. Những điều phải nhất quán

### 2.1. Hostname và issuer

Keycloak phải biết URL mà người dùng và ứng dụng thực sự sử dụng. Trong bài, issuer của realm là:

```text
https://sso.lab.example/realms/ops-lab
```

Nó không được biến thành `http://keycloak:8080/...`, đổi qua `localhost` hoặc phụ thuộc vào một header Host tùy ý từ người gọi. Ứng dụng kiểm tra issuer chính xác, nên thay đổi hostname không có kế hoạch có thể làm mọi token bị từ chối.

### 2.2. Forwarded headers là dữ liệu có ranh giới tin cậy

Proxy cần thông báo rằng người dùng đã vào bằng HTTPS, dù backend nhận HTTP. Nhưng các header như `X-Forwarded-Proto` và `X-Forwarded-For` cũng có thể do người gọi tự gửi.

Bài dùng ba lớp kiểm soát:

1. Nginx ghi đè các forwarded header liên quan theo cấu hình của chính nó.
2. Keycloak chỉ tin forwarded headers từ địa chỉ proxy được chỉ định.
3. Không publish cổng HTTP và management của Keycloak ra host.

Không dùng `$proxy_add_x_forwarded_for` một cách mặc định trong mô hình chỉ có một proxy nếu bạn chưa xử lý chuỗi header không tin cậy. Trong bài, Nginx thay giá trị bằng địa chỉ nguồn mà nó quan sát được.

### 2.3. Management interface không phải Admin Console

Admin Console và Admin REST API thuộc đường ứng dụng quản trị của Keycloak. Management interface phục vụ các endpoint như health và metrics theo cấu hình của phiên bản. Không giả định mở cổng 9000 sẽ tạo một đường đăng nhập quản trị an toàn.

Không publish management endpoint ra Internet. Thông tin health và metrics cũng có thể tiết lộ trạng thái, cấu trúc và hoạt động hệ thống.

## 3. Chuẩn bị phiên bản, tên miền và thư mục

Cần Docker có Compose, OpenSSL, trình duyệt và công cụ HTTP. Chọn tag phiên bản cụ thể cho từng image, kiểm tra tương thích Keycloak với PostgreSQL và ghi lại các phiên bản đã dùng.

Ví dụ cấu hình dưới giả định phiên bản Keycloak hỗ trợ:

- Hostname theo URL đầy đủ.
- `proxy-headers` và giới hạn `proxy-trusted-addresses`.
- Health và metrics trên management interface cổng 9000.
- Các biến bootstrap admin tương ứng.

Nếu phiên bản đã chọn có cấu hình khác, đối chiếu tài liệu của đúng phiên bản trước khi chạy. Không thay một tùy chọn không được nhận diện bằng cách bỏ ranh giới tin cậy hoặc quay về các biến proxy cũ theo suy đoán.

Cấu trúc dự án:

```text
keycloak-proxy-lab/
  compose.yml
  .env
  proxy/
    nginx.conf
  tls/
    lab-ca.crt
    lab-ca.key
    sso.crt
    sso.key
    sso.csr
    sso.ext
  monitoring/
    prometheus.yml
    alerts.yml
```

Không đưa `.env` và private key vào kho mã. Nếu cần lưu cấu hình mẫu, chỉ lưu tên biến và giá trị giữ chỗ.

Trên máy lab, cấu hình phân giải `sso.lab.example` thành `127.0.0.1`, chẳng hạn bằng tệp hosts theo hệ điều hành. Chỉ thêm dòng có phạm vi lab; không thay DNS hoặc hosts của hệ thống sản xuất.

Subnet Docker trong ví dụ là `172.30.101.0/24`. Kiểm tra nó không xung đột với VPN, mạng công ty hoặc mạng Docker hiện có. Nếu đổi subnet, phải đổi đồng bộ địa chỉ proxy và cấu hình trusted addresses.

## 4. Tạo CA và chứng chỉ thử nghiệm

Bài dùng CA riêng của lab, có thời hạn ngắn. Trong môi trường thật, dùng hệ thống cấp và gia hạn chứng chỉ được tổ chức quản lý.

Tạo thư mục `tls`, rồi dùng OpenSSL. Các lệnh một dòng dưới đây dùng được trong môi trường có OpenSSL tương ứng.

Tạo CA; lệnh yêu cầu passphrase để bảo vệ private key CA:

```text
openssl req -x509 -newkey rsa:3072 -sha256 -days 14 -keyout tls/lab-ca.key -out tls/lab-ca.crt -subj "/CN=Keycloak Lab CA" -addext "basicConstraints=critical,CA:TRUE,pathlen:0" -addext "keyUsage=critical,keyCertSign,cRLSign"
```

Tạo private key và CSR cho proxy:

```text
openssl req -new -newkey rsa:3072 -nodes -keyout tls/sso.key -out tls/sso.csr -subj "/CN=sso.lab.example"
```

Tạo `tls/sso.ext`:

```ini
basicConstraints=critical,CA:FALSE
keyUsage=critical,digitalSignature,keyEncipherment
extendedKeyUsage=serverAuth
subjectAltName=DNS:sso.lab.example
```

Ký chứng chỉ:

```text
openssl x509 -req -in tls/sso.csr -CA tls/lab-ca.crt -CAkey tls/lab-ca.key -CAcreateserial -days 7 -sha256 -extfile tls/sso.ext -out tls/sso.crt
```

Chỉ proxy được đọc `sso.key`. Không mount private key của CA vào container. Thiết lập quyền file hoặc ACL phù hợp trên máy lab; bind mount read-only chỉ ngăn ghi từ container, không thay thế quyền truy cập ở host.

Để trình duyệt kiểm tra HTTPS mà không bỏ qua cảnh báo, thêm CA lab vào kho tin cậy phù hợp với chính sách máy thử nghiệm. Ghi nhận việc thêm và gỡ CA khi kết thúc. Với curl, bài dùng `--cacert`, không dùng tùy chọn bỏ kiểm tra chứng chỉ.

## 5. Cấu hình Nginx

Tạo `proxy/nginx.conf`:

```nginx
events {}

http {
    server_tokens off;

    # Không ghi query string vào access log: callback có thể chứa code.
    log_format lab '$remote_addr [$time_local] '
                   '"$request_method $uri $server_protocol" '
                   '$status $body_bytes_sent $request_time';
    access_log /var/log/nginx/access.log lab;
    error_log /var/log/nginx/error.log warn;

    upstream keycloak_backend {
        server keycloak:8080;
        keepalive 16;
    }

    server {
        listen 80 default_server;
        server_name _;
        return 444;
    }

    server {
        listen 80;
        server_name sso.lab.example;
        return 308 https://sso.lab.example$request_uri;
    }

    server {
        listen 443 ssl default_server;
        server_name _;
        ssl_reject_handshake on;
    }

    server {
        listen 443 ssl;
        server_name sso.lab.example;

        ssl_certificate /etc/nginx/tls/sso.crt;
        ssl_certificate_key /etc/nginx/tls/sso.key;
        ssl_protocols TLSv1.2 TLSv1.3;

        # Thời hạn ngắn cho lab; không tự bật preload/includeSubDomains.
        add_header Strict-Transport-Security "max-age=300" always;

        location = /metrics {
            return 404;
        }
        location ^~ /health {
            return 404;
        }

        location / {
            proxy_pass http://keycloak_backend;
            proxy_http_version 1.1;
            proxy_set_header Connection "";

            proxy_set_header Host sso.lab.example;
            proxy_set_header X-Forwarded-Host sso.lab.example;
            proxy_set_header X-Forwarded-Proto https;
            proxy_set_header X-Forwarded-Port 443;
            proxy_set_header X-Forwarded-For $remote_addr;
            proxy_set_header X-Real-IP $remote_addr;

            # Bài chỉ dùng xforwarded, không dùng prefix hoặc Forwarded.
            proxy_set_header Forwarded "";
            proxy_set_header X-Forwarded-Prefix "";

            proxy_connect_timeout 5s;
            proxy_read_timeout 60s;
        }
    }
}
```

Ví dụ giả định Nginx hỗ trợ `ssl_reject_handshake`. Cấu hình một hostname cố định giúp tránh chuyển hướng đến Host tùy ý. Nếu sau này đặt thêm load balancer trước Nginx, cần thiết kế lại nguồn IP tin cậy và chuỗi proxy; không chỉ đổi sang đọc một header do mọi client có thể tự gửi.

Log format trên loại query khỏi access log, nhưng error log và các lớp quan sát khác vẫn có thể chứa URL hoặc dữ liệu nhạy cảm trong tình huống lỗi. Cần áp dụng lọc, giới hạn quyền, thời gian lưu và kiểm tra nội dung trước khi chia sẻ.

Nginx trong ví dụ phân giải upstream khi nạp cấu hình. Nếu container Keycloak được tạo lại với IP khác, cần reload proxy hoặc triển khai cơ chế phân giải động đã được kiểm thử. Không nhầm lỗi DNS upstream cũ với lỗi hostname issuer của Keycloak.

## 6. Cấu hình Compose

Tạo `.env`, thay toàn bộ giá trị giữ chỗ trước khi chạy:

```dotenv
KEYCLOAK_VERSION=TAG_CU_THE_DA_KIEM_THU
POSTGRES_VERSION=TAG_CU_THE_TUONG_THICH
NGINX_VERSION=TAG_CU_THE_DA_KIEM_THU
PROMETHEUS_VERSION=TAG_CU_THE_DA_KIEM_THU
CURL_VERSION=TAG_CU_THE_DA_KIEM_THU
KEYCLOAK_DB_PASSWORD=MAT_KHAU_DB_NGAU_NHIEN
KEYCLOAK_BOOTSTRAP_PASSWORD=MAT_KHAU_QUAN_TRI_LAB_NGAU_NHIEN
```

Tạo `compose.yml`:

```yaml
services:
  database:
    image: postgres:${POSTGRES_VERSION:?can_dat_phien_ban}
    environment:
      POSTGRES_DB: keycloak
      POSTGRES_USER: keycloak
      POSTGRES_PASSWORD: ${KEYCLOAK_DB_PASSWORD:?can_dat_mat_khau_db}
      PGDATA: /var/lib/postgresql/lab-data
    volumes:
      - database-data:/var/lib/postgresql
    networks:
      - data
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U \"$${POSTGRES_USER}\" -d \"$${POSTGRES_DB}\""]
      interval: 5s
      timeout: 3s
      retries: 20

  keycloak:
    image: quay.io/keycloak/keycloak:${KEYCLOAK_VERSION:?can_dat_phien_ban}
    command: ["start"]
    environment:
      KC_DB: postgres
      KC_DB_URL: jdbc:postgresql://database:5432/keycloak
      KC_DB_USERNAME: keycloak
      KC_DB_PASSWORD: ${KEYCLOAK_DB_PASSWORD:?can_dat_mat_khau_db}
      KC_BOOTSTRAP_ADMIN_USERNAME: lab-admin
      KC_BOOTSTRAP_ADMIN_PASSWORD: ${KEYCLOAK_BOOTSTRAP_PASSWORD:?can_dat_mat_khau_admin}
      KC_HOSTNAME: https://sso.lab.example
      KC_HTTP_ENABLED: "true"
      KC_PROXY_HEADERS: xforwarded
      KC_PROXY_TRUSTED_ADDRESSES: 172.30.101.10
      KC_HEALTH_ENABLED: "true"
      KC_METRICS_ENABLED: "true"
    depends_on:
      database:
        condition: service_healthy
    networks:
      - app
      - data
      - monitoring

  proxy:
    image: nginx:${NGINX_VERSION:?can_dat_phien_ban}
    ports:
      - "127.0.0.1:80:80"
      - "127.0.0.1:443:443"
    volumes:
      - ./proxy/nginx.conf:/etc/nginx/nginx.conf:ro
      - ./tls/sso.crt:/etc/nginx/tls/sso.crt:ro
      - ./tls/sso.key:/etc/nginx/tls/sso.key:ro
    depends_on:
      - keycloak
    networks:
      edge:
      app:
        ipv4_address: 172.30.101.10

  prometheus:
    image: prom/prometheus:${PROMETHEUS_VERSION:?can_dat_phien_ban}
    command:
      - --config.file=/etc/prometheus/prometheus.yml
      - --storage.tsdb.path=/prometheus
    ports:
      - "127.0.0.1:9090:9090"
    volumes:
      - ./monitoring/prometheus.yml:/etc/prometheus/prometheus.yml:ro
      - ./monitoring/alerts.yml:/etc/prometheus/alerts.yml:ro
      - prometheus-data:/prometheus
    networks:
      - monitoring

  diagnostic:
    image: curlimages/curl:${CURL_VERSION:?can_dat_phien_ban}
    profiles: ["tools"]
    entrypoint: ["curl"]
    networks:
      - monitoring

networks:
  edge:
  app:
    internal: true
    ipam:
      config:
        - subnet: 172.30.101.0/24
  data:
    internal: true
  monitoring:
    internal: true

volumes:
  database-data:
  prometheus-data:
```

`PGDATA` được đặt rõ để không phụ thuộc đường dẫn mặc định của từng major image PostgreSQL. Vẫn cần xác nhận quyền volume và cách khởi tạo theo image đã chọn trước khi sử dụng dữ liệu có giá trị.

Keycloak dùng `start` và chưa dùng `--optimized` trong lab. Một số cấu hình như health hoặc metrics có yêu cầu tại bước build của bản phân phối; khi tạo image tối ưu cho production, phải đưa chúng vào đúng bước build và kiểm tra lại kết quả. Không giả định thêm biến runtime sẽ thay đổi được mọi tùy chọn đã cố định trong image.

Mạng Compose là ranh giới kết nối cơ bản, không phải firewall theo từng cổng. Những container cùng một mạng với Keycloak có thể tiếp cận các cổng đang lắng nghe nếu không có kiểm soát bổ sung. Cấu hình trusted addresses giới hạn nguồn header được tin, còn việc hạn chế kết nối từng cổng trong triển khai thật cần chính sách mạng hoặc firewall phù hợp.

Không chạy `docker compose config` rồi chia sẻ nguyên đầu ra, vì các giá trị môi trường có thể đã được nội suy thành secret. Trước khi thu thập bằng chứng, lọc thông tin nhạy cảm.

## 7. Cấu hình Prometheus và cảnh báo

Tạo `monitoring/prometheus.yml`:

```yaml
global:
  scrape_interval: 15s
  evaluation_interval: 15s

rule_files:
  - /etc/prometheus/alerts.yml

scrape_configs:
  - job_name: keycloak
    metrics_path: /metrics
    scrape_timeout: 5s
    static_configs:
      - targets:
          - keycloak:9000
```

Tạo `monitoring/alerts.yml`:

```yaml
groups:
  - name: keycloak-lab
    rules:
      - alert: KeycloakMetricsTargetDown
        expr: up{job="keycloak"} == 0
        for: 1m
        labels:
          severity: warning
        annotations:
          summary: "Prometheus không scrape được Keycloak"
          description: "Kiểm tra tiến trình, DNS, mạng và management endpoint."
```

Cảnh báo này có nghĩa endpoint metrics không scrape được; nó không khẳng định nguyên nhân là Keycloak đã dừng. Nó cũng không chứng minh đăng nhập hoạt động khi `up = 1`.

Trong lab, xem trạng thái cảnh báo tại Prometheus. Cấu hình trên chưa nối Alertmanager hoặc receiver, nên trạng thái firing không tự gửi email hay chat cho người trực.

## 8. Khởi động và kiểm tra HTTPS

Từ thư mục dự án:

```powershell
docker compose up -d
docker compose ps
```

Ở lần khởi động đầu, database và Keycloak cần thời gian khởi tạo. Một phản hồi `502` ngắn lúc upstream chưa sẵn sàng phải được phân biệt với lỗi cấu hình kéo dài.

Kiểm tra cấu hình Nginx:

```powershell
docker compose exec proxy nginx -t
```

Sau khi sửa cấu hình và kiểm tra thành công, reload:

```powershell
docker compose exec proxy nginx -s reload
```

Kiểm tra chứng chỉ bằng CA của lab:

```powershell
curl.exe --cacert .\tls\lab-ca.crt -I https://sso.lab.example/
```

Mở `https://sso.lab.example` trong trình duyệt đã tin CA. Đăng nhập Admin Console bằng tài khoản bootstrap, tạo realm `ops-lab` và một người dùng thử. Những biến bootstrap không phải cơ chế đặt lại mật khẩu cho database đã có quản trị viên.

Tạo client ứng dụng kiểm thử với Authorization Code + PKCE, redirect URI và web origin chính xác. Thực hiện đăng nhập, đổi code, gọi API đại diện và đăng xuất qua hostname HTTPS đã cấu hình. Không dùng việc mở được trang chủ làm bằng chứng luồng OIDC đã hoàn tất.

## 9. Kiểm tra discovery, redirect và forwarded headers

### 9.1. Discovery

```powershell
curl.exe --cacert .\tls\lab-ca.crt https://sso.lab.example/realms/ops-lab/.well-known/openid-configuration
```

Kiểm tra trường `issuer` và các endpoint giao thức đều dùng hostname và scheme dự kiến. Không được có tên container hoặc cổng backend lộ vào URL dùng bởi ứng dụng.

### 9.2. Thử header giả mạo

```powershell
curl.exe --cacert .\tls\lab-ca.crt -H "X-Forwarded-Proto: http" -H "X-Forwarded-Host: attacker.example" -H "X-Forwarded-For: 203.0.113.77" https://sso.lab.example/realms/ops-lab/.well-known/openid-configuration
```

Kết quả vẫn phải có issuer `https://sso.lab.example/realms/ops-lab`. Với một luồng đăng nhập lab có ghi sự kiện phù hợp, đối chiếu địa chỉ nguồn được ghi nhận để chứng minh giá trị giả mạo không được dùng như IP client tin cậy.

Trong Docker trên desktop, địa chỉ nguồn Nginx nhìn thấy có thể là một địa chỉ NAT hoặc gateway, không phải nguyên vẹn IP trình duyệt. Điều cần kiểm chứng là header do người gọi tự khai không làm thay đổi nguồn tin cậy, và kiến trúc thật có phương án truyền IP đúng từ các proxy đã được tin cậy.

### 9.3. Đường không được công khai

```powershell
curl.exe --cacert .\tls\lab-ca.crt -i https://sso.lab.example/metrics
curl.exe --cacert .\tls\lab-ca.crt -i https://sso.lab.example/health/ready
```

Kết quả mong đợi ở proxy là `404`. Kiểm tra thêm Compose không publish cổng 8080, 9000 hoặc database. Điều này không thay thế kiểm tra firewall từ một máy khác khi triển khai lên hạ tầng dùng chung.

Lab bind cổng host về `127.0.0.1`, nên Admin Console chỉ đi qua đường cục bộ. Khi chuyển sang môi trường có người dùng từ xa, cần thiết kế riêng truy cập `/admin`, VPN hoặc ingress quản trị và giới hạn Admin REST API theo yêu cầu, không chỉ đổi bind address thành mọi interface rồi giữ nguyên giả định của lab.

## 10. Kiểm tra health và metrics qua đường nội bộ

Image Keycloak không nhất thiết có sẵn curl hoặc shell đầy đủ. Dùng service diagnostic riêng thay vì cài công cụ vào container đang phục vụ xác thực.

Kiểm tra readiness:

```powershell
docker compose --profile tools run --rm --no-deps diagnostic --fail --silent --show-error http://keycloak:9000/health/ready
```

Kiểm tra metrics:

```powershell
docker compose --profile tools run --rm --no-deps diagnostic --fail --silent --show-error http://keycloak:9000/metrics
```

Các đường dẫn và scheme trên giả định management interface HTTP của cấu hình lab. Nếu bật HTTPS ở management hoặc thay relative path, phải cập nhật probe và scrape config tương ứng.

Phân biệt các tín hiệu:

| Tín hiệu | Nó cho biết điều gì? | Chưa chứng minh điều gì? |
|---|---|---|
| Tiến trình/container đang chạy | Tiến trình chưa kết thúc | Dịch vụ sẵn sàng nhận đăng nhập |
| Liveness | Tiến trình đáp ứng kiểm tra sống theo cấu hình | Database và IdP bên ngoài hoạt động đầy đủ |
| Readiness | Các điều kiện sẵn sàng được health checks hiện tại kiểm tra đạt | Mọi luồng người dùng đều thành công |
| Metrics `up = 1` | Prometheus scrape endpoint thành công | Luồng đăng nhập qua Nginx hoàn tất |
| Discovery HTTPS thành công | Đường TLS và endpoint discovery hoạt động | Credential, MFA, federation hoặc callback của app đúng |
| Kiểm thử OIDC đầu cuối | Một luồng ứng dụng đại diện hoạt động | Tất cả tenant, IdP và client đều hoạt động |

Nếu chỉ dùng liveness để restart, cần tránh biến lỗi phụ thuộc ngắn hạn thành vòng restart hàng loạt. Readiness thường quyết định có đưa nút vào nhận traffic hay không; chính sách cụ thể cần phù hợp môi trường triển khai.

## 11. Quan sát bằng PromQL

Mở `http://127.0.0.1:9090`, xem Targets và chạy:

```promql
up{job="keycloak"}
```

Giá trị mong đợi là `1` khi endpoint metrics được scrape thành công.

Các series do Prometheus tạo giúp kiểm tra chính đường scrape:

```promql
scrape_duration_seconds{job="keycloak"}
```

```promql
scrape_samples_scraped{job="keycloak"}
```

Sau đó xem metrics thật được phiên bản Keycloak xuất ra. Xác nhận tên, nhãn và đơn vị trước khi xây dashboard về HTTP, database pool, bộ nhớ hoặc sự kiện đăng nhập. Không chép một biểu thức có tên metric từ phiên bản khác rồi coi biểu đồ trống là “không có lỗi”.

Ví dụ, chỉ khi đã xác nhận tồn tại histogram `http_server_requests_seconds_bucket` với nhãn phù hợp, mới dùng biểu thức dạng:

```promql
histogram_quantile(
  0.95,
  sum by (le) (
    rate(http_server_requests_seconds_bucket{job="keycloak"}[5m])
  )
)
```

Histogram không tồn tại hoặc không được bật thì biểu thức không đưa ra độ trễ hợp lệ. Cũng cần xét số mẫu và tách route khi muốn diễn giải một luồng đăng nhập cụ thể.

Không thêm username, email, token hoặc ID phiên làm nhãn metric. Những nhãn này có thể lộ dữ liệu cá nhân và tạo số lượng chuỗi thời gian rất lớn. Dùng log sự kiện và cơ chế truy vết có quyền truy cập phù hợp khi cần điều tra theo danh tính.

## 12. Thử lỗi để xác nhận giám sát hoạt động

Mỗi thí nghiệm chỉ thực hiện trên lab, ghi thời điểm, tác động mong đợi và bước phục hồi.

### 12.1. Dừng Keycloak

```powershell
docker compose stop keycloak
```

Quan sát:

- Đường ứng dụng qua Nginx không hoàn tất bình thường, thường trả lỗi upstream.
- Readiness probe nội bộ không lấy được kết quả thành công.
- Sau một hoặc vài chu kỳ scrape, `up{job="keycloak"}` thành `0`.
- Cảnh báo chuyển qua pending rồi firing sau khoảng `for` và lịch đánh giá tương ứng.

Khởi động lại:

```powershell
docker compose start keycloak
```

Chờ readiness đạt, target trở lại `up = 1`, cảnh báo hết điều kiện và kiểm thử lại đăng nhập. Trạng thái container `running` chưa đủ để kết thúc thí nghiệm.

### 12.2. Dừng database

```powershell
docker compose stop database
```

Kiểm tra readiness, log lỗi kết nối và luồng đăng nhập cần dữ liệu. Trong cấu hình có health checks database tương ứng, readiness phải phản ánh tình trạng không sẵn sàng khi phụ thuộc bị mất theo cơ chế và timeout thực tế.

Endpoint discovery hoặc metrics vẫn có thể trả thành công trong một phần sự cố. Đây là lý do cảnh báo scrape không thay thế readiness và kiểm thử nghiệp vụ.

Phục hồi:

```powershell
docker compose start database
```

Theo dõi thời gian khôi phục kết nối, readiness và một lần đăng nhập mới. Không khởi tạo lại volume database để chữa lỗi kết nối tạm thời.

### 12.3. Dừng proxy

```powershell
docker compose stop proxy
```

Trình duyệt không truy cập HTTPS được, trong khi Prometheus có thể vẫn scrape Keycloak bình thường. Điều này chứng minh cần thêm kiểm tra từ góc nhìn người dùng, chẳng hạn một synthetic probe HTTPS được cấu hình tin CA và kiểm tra nội dung mong đợi.

Khởi động lại proxy và kiểm tra TLS, discovery, đăng nhập. Một synthetic probe đặt ngay cạnh các container chỉ kiểm tra đoạn đường của vị trí đó; muốn đánh giá đường Internet hoặc VPN phải đặt probe ở vị trí phù hợp.

## 13. Gia hạn chứng chỉ và kiểm soát thay đổi

Chứng chỉ lab có thời hạn ngắn để việc quản lý hết hạn không bị bỏ quên. Khi thay chứng chỉ:

1. Xác nhận SAN, thời hạn, chuỗi tin cậy và private key tương ứng.
2. Thay file qua quy trình có kiểm soát, giữ quyền truy cập phù hợp.
3. Chạy `nginx -t` trước khi reload.
4. Reload và kiểm tra từ client bằng trust store dự kiến.
5. Kiểm tra một luồng OIDC và cập nhật theo dõi thời hạn.

Gia hạn chứng chỉ không phải lý do để thay hostname hoặc issuer. Nếu đổi hostname thật sự, phải có kế hoạch cập nhật client, redirect URI, trust và các thành phần xác minh token.

Đối với image và cấu hình Keycloak, thực hiện thay đổi theo phiên bản đã kiểm thử. Kiểm tra lại các tùy chọn build, management endpoint, forwarded headers và metrics sau nâng cấp; không dựa vào việc container khởi động được để kết luận hành vi bảo mật giữ nguyên.

## 14. Bằng chứng hoàn thành

| Hạng mục | Bằng chứng cần có |
|---|---|
| TLS | Client kiểm tra thành công bằng CA đúng; không bỏ kiểm tra chứng chỉ |
| Hostname | Issuer và endpoint đều dùng `https://sso.lab.example` |
| Header | Header giả mạo không đổi scheme/host hoặc nguồn tin cậy |
| Network | Không publish HTTP backend, management và database |
| Đăng nhập | Một luồng OIDC thật hoàn tất qua proxy |
| Readiness | Probe nội bộ phản ánh trạng thái sẵn sàng đã kiểm thử |
| Metrics | Prometheus scrape được và biết ý nghĩa của series đang xem |
| Cảnh báo | Thử dừng Keycloak làm cảnh báo chuyển trạng thái đúng |
| Phụ thuộc | Đã quan sát lỗi database và lỗi proxy riêng |
| Bí mật | Không có mật khẩu, private key hoặc token trong báo cáo |

Lưu phiên bản, cấu hình đã lọc bí mật, kết quả thực của từng ca và những khác biệt so với mong đợi. Đây là bộ kiểm chứng của người thực hiện; các bảng trong bài mô tả kết quả cần đạt, không phải xác nhận đã chạy trên hệ thống của bạn.

Kết thúc lab bằng cách dừng môi trường:

```powershell
docker compose down
```

Không tự thêm tùy chọn xóa volume nếu muốn giữ database và metrics để kiểm tra lại. Thu hồi CA lab khỏi kho tin cậy khi không còn sử dụng, bảo quản hoặc xử lý private key theo quyết định của môi trường thử nghiệm.

Một triển khai sau reverse proxy được kiểm chứng bằng đường đăng nhập đúng, nguồn header được tin cậy rõ ràng và tín hiệu vận hành có ý nghĩa. Chỉ có biểu tượng ổ khóa trên trình duyệt hoặc một biểu đồ `up = 1` chưa đủ để mô tả toàn bộ trạng thái hệ thống.