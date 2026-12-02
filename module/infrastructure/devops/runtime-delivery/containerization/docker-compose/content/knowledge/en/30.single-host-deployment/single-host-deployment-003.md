# Thiết lập reverse proxy, TLS và điểm truy cập quản trị phù hợp

## Mục tiêu bài học

Sau bài học này, bạn có thể:

- Giải thích chức năng reverse proxy trong một stack Docker Compose chạy trên **một Docker host**: tiếp nhận HTTP(S), định tuyến theo hostname/path, TLS termination và chuyển request tới backend.
- Phân biệt địa chỉ IP/cổng **được Docker publish trên host** với **port listener trong container** và **DNS service trên mạng Compose**.
- Thiết kế nguyên tắc **chỉ reverse proxy được public**, còn ứng dụng, database, cache và điểm quản trị chỉ có network access phù hợp.
- Thiết lập HTTPS tự động bằng Caddy, hiểu yêu cầu DNS, ACME, port 80/443, storage chứng chỉ và gia hạn, phân biệt chứng chỉ local CA với chứng chỉ public.
- Tách data plane và management plane: khi nào dùng host loopback, SSH tunnel, VPN, SSO/MFA, mTLS và tại sao không publish Docker socket/Caddy admin API.
- Tạo stack thực hành Caddy + Nginx site + admin UI tĩnh có ba file override rõ mục đích: thử HTTPS local, mở admin loopback có chủ đích và triển khai public trên một host khi đủ điều kiện.
- Kiểm chứng cấu hình bằng `docker compose config`, `ps`, `port`, `logs`, `exec`, `curl`, Caddy validation; biết cách xử lý 502, lỗi DNS, redirect, trust chain và certificate renewal.
- Quản lý phiên bản image, restart policy, Compose networks, backups, healthcheck, secrets, firewall, cập nhật và rollback để giảm rủi ro khi host đơn lẻ gặp lỗi.

Bài thuộc chương **Triển khai trên một host** của module **DEVOPS_DOCKER_COMPOSE**. Module tập trung vào Docker Compose để khai báo/vận hành ứng dụng nhiều container với service, network, volume, biến môi trường và healthcheck; dựng stack dev hoặc integration test tái tạo được, kiểm soát phụ thuộc, secrets, dữ liệu bền vững và sự cố lúc chạy. Bài này đặt các kỹ năng đó vào tình huống đưa một ứng dụng web lên một host nhưng **không mở nhầm cổng quản trị hoặc dữ liệu**.

**Nguyên tắc xuyên suốt:** HTTPS bảo vệ kết nối tới proxy, **không** tự xác thực người quản trị, không mã hóa đoạn proxy → backend nếu dùng HTTP và không ngăn truy cập vào các host ports khác đã bị publish. Hãy tách quyền và đường đi của người dùng cuối khỏi đường quản trị.

## 1. Bố cục single-host: ai đi qua đâu?

Một triển khai điển hình gồm:

```text
                    Client / Internet
                           |
                 DNS app.example.com
                           |
                  TCP 443 (và 80)
                           |
                    Firewall / NAT
                           |
┌──────────────────────── DOCKER HOST ───────────────────────────┐
│                                                               │
│      Docker host published ports (public variant only)        │
│                  80/tcp, 443/tcp                              │
│                         |                                     │
│                         v                                     │
│                +-------------------+                          │
│                | Caddy : proxy     |                          │
│                | TLS + routing     |                          │
│                +-------------------+                          │
│                         |  app_net                             │
│                         v                                     │
│                +-------------------+                          │
│                | Nginx : site      |                          │
│                | HTTP internal :80 |                          │
│                +-------------------+                          │
│                                                               │
│                +-------------------+                          │
│                | admin_ui          | <-- chỉ qua ops_net       │
│                +-------------------+                          │
│                         ^                                     │
│                         | tùy chọn: host 127.0.0.1:18081     │
└─────────────────────────+─────────────────────────────────────┘
                          ^
                SSH tunnel/VPN có xác thực
                          |
                    Operator laptop
```

### 1.1. Ba vùng truy cập

| Vùng | Chức năng | Ví dụ | Đường truy cập mong muốn |
| --- | --- | --- | --- |
| **Public/data plane** | Phục vụ request của người dùng. | `https://app.example.com` | Chỉ HTTP→HTTPS và HTTPS qua reverse proxy, firewall được cấu hình. |
| **Application backend** | Xử lý nghiệp vụ và truy cập dữ liệu. | `site:80`, `db:5432` | Docker service DNS trên network phù hợp; không tự publish host ports. |
| **Management/control plane** | SSH, admin UI, metrics, cấu hình proxy, backup, debug. | Admin dashboard, Docker socket, Caddy admin API. | Truy cập hạn chế, danh tính/authorization mạnh, audit. |

Cách phân chia network giúp giảm bề mặt tiếp xúc nhưng **không phải boundary tuyệt đối**: host administrators, containers cùng network hoặc network policy đặc biệt vẫn có thể kết nối. Ngoài network còn phải thiết lập authentication, file permissions, secret handling và host firewall.

### 1.2. Reverse proxy khác forward proxy và khác API gateway

Reverse proxy tiếp nhận request thay backend:

```text
Client -> https://app.example.com -> Caddy -> http://site:80
Client -> https://api.example.com -> Caddy -> http://api:8080
```

Nó có thể route theo domain/path, hỗ trợ WebSocket và cân bằng giữa upstreams phù hợp. Tuy nhiên reverse proxy cơ bản **không tự thay** authentication của API, WAF, rate limiting, data backup hoặc scheduler đa host.

Một API gateway có thể bổ sung chính sách API, quotas, OAuth, transformation và telemetry; không nên coi mọi tính năng này đều có chỉ vì đã dùng reverse proxy.

### 1.3. Single-host có giới hạn rõ ràng

Docker Compose vận hành services trên một Docker Engine ở phạm vi bài; nó không tự cung cấp HA/failover qua nhiều máy. Nếu host hoặc disk hỏng, proxy và backend có thể ngừng đồng thời. Các thành phần bên ngoài như DNS, router, CGNAT, cloud firewall, domain registrar, ACME CA và backup storage vẫn phải được quản trị riêng.

## 2. Phân biệt host ports, container ports và DNS trong Compose

### 2.1. Một request đi qua bốn địa chỉ khác nhau

Ví dụ mô hình rút gọn:

```yaml
services:
  proxy:
    image: caddy:2-alpine
    ports:
      - "443:443"
    networks: [app_net]

  site:
    image: nginx:stable-alpine
    networks: [app_net]

networks:
  app_net:
```

Cấu hình này **chưa đầy đủ để phục vụ ứng dụng** vì thiếu Caddyfile, nhưng thể hiện sự khác biệt:

- `app.example.com` là hostname public, DNS phải trỏ tới host có proxy.
- `HOST_PUBLIC_IP:443` là cổng máy host mà Docker publish.
- `proxy:443` là listener TLS **bên trong Caddy container**.
- `site:80` là địa chỉ backend thông qua Docker service DNS trên `app_net`; Caddy chuyển tiếp request ở layer HTTP.

Nếu backend không khai báo `ports`, proxy vẫn kết nối được `site:80` khi hai container cùng network và backend lắng nghe trên interface container phù hợp.

### 2.2. Không publish mọi service

Trên một host, chỉ proxy nên publish các cổng cần cho traffic bên ngoài:

```yaml
services:
  proxy:
    ports:
      - "80:80"
      - "443:443"

  site:
    # Không khai báo ports cho backend.

  db:
    # Không khai báo ports cho PostgreSQL.
```

Đoạn YAML là **mẫu minh họa**, không phải Compose file runnable vì chưa đủ trường image/config. Backend và database giao tiếp qua DNS service names, ví dụ `site:80`, `db:5432`. `expose` hoặc Dockerfile `EXPOSE` chỉ mô tả cổng nội bộ, **không** là firewall giữa containers; trên cùng Docker network, service có thể kết nối cổng mà peer đang lắng nghe kể cả không khai báo expose.

### 2.3. Hai loại `0.0.0.0` khác nhau

Một Node/Python server nghe `0.0.0.0:8080` **trong container** để proxy container khác có thể kết nối qua Docker network. Nhưng Compose:

```yaml
ports:
  - "0.0.0.0:8080:8080"
```

sẽ yêu cầu publish port trên **mọi interface IPv4 host** theo cấu hình thông thường. Đừng hoán đổi hai ngữ cảnh. `127.0.0.1` trong container là loopback của riêng container, không phải loopback Docker host hoặc container proxy.

Với public reverse proxy, publish host port 80/443 là có chủ ý. Với database/admin/debugger, đừng dùng host-wide published ports để “sửa nhanh” lỗi kết nối.

### 2.4. Networks không cần trùng với host interfaces

Docker Compose network tên `app_net` cho phép proxy/backend trao đổi theo DNS nội bộ; nó không tự tạo DNS public hay mở port host. Tách `ops_net` cho admin UI chỉ có tác dụng nếu **proxy không được nối với ops_net** và admin không có route public. Các nguồn khác trên host có thể vẫn có quyền tùy Docker runtime/security policy.

Tham khảo: [Docker Compose Networking](https://docs.docker.com/compose/how-tos/networking/) và [Docker port publishing](https://docs.docker.com/engine/network/port-publishing/).

## 3. TLS và Caddy Automatic HTTPS

### 3.1. TLS termination bảo vệ đoạn nào?

Mô hình phổ biến:

```text
Browser --- HTTPS/TLS ---> Caddy --- HTTP ---> site:80
```

Caddy xử lý handshake, chứng chỉ, private key và HTTPS redirect. Đoạn từ Caddy tới backend là HTTP trên Docker network, không phải TLS end-to-end. Nếu yêu cầu tuân thủ bắt buộc mã hóa ở mọi hop, proxy phải dùng HTTPS tới backend và **xác minh** chain/hostname; không dùng `tls_insecure_skip_verify` để bỏ qua lỗi chứng chỉ.

### 3.2. Cấp chứng chỉ public qua ACME cần điều kiện

Khi Caddyfile có một hostname như:

```caddyfile
app.example.com {
    reverse_proxy site:80
}
```

Caddy có thể tự cấp/gia hạn chứng chỉ public thông qua ACME khi điều kiện phù hợp:

1. Bạn **sở hữu/kiểm soát domain** và records DNS `A`/`AAAA` trỏ đúng địa chỉ IPv4/IPv6 có thể truy cập từ internet. Đừng để AAAA sai khi IPv6 chưa được cấu hình.
2. Cổng 80/tcp và/hoặc 443/tcp có đường vào đúng host/proxy theo loại challenge được dùng; triển khai thông thường mở cả 80, 443 cho redirect và ACME HTTP-01/TLS-ALPN-01.
3. Router/NAT/security group/firewall/ISP không chặn đường đi; không bị CGNAT hoặc cơ chế upstream khác khiến challenge không đến đúng proxy.
4. Caddy có thể bind 80/443 và liên hệ được CA qua mạng.
5. `/data` trong Caddy container **writable và persistent**, không bị xóa ở mỗi lần deploy; lưu ACME account/certificates/private keys.
6. Clock, DNS, rate limits và server policy không gây lỗi. Nếu dùng DNS-01/wildcard, cần plugin DNS provider tương ứng, credential và chính sách khác; Caddy image mặc định không có mọi provider module.

Lệnh `curl https://app.example.com` chỉ thành công khi ngoài TLS còn có đúng backend và DNS. Việc chứng chỉ đã được cấp không đồng nghĩa service site đã healthy.

Nguồn: [Caddy Automatic HTTPS](https://caddyserver.com/docs/automatic-https).

### 3.3. Local HTTPS dùng CA riêng, không phải chứng chỉ public

Với `localhost`, Caddy có thể cấp chứng chỉ từ CA nội bộ do nó quản lý. Máy host **không tự tin cậy** CA của Caddy bên trong container.

Trong lab, phép kiểm tra:

```bash
curl --resolve localhost:8443:127.0.0.1 \
  --insecure https://localhost:8443/
```

chỉ dùng `--insecure`/`-k` để **xem kết nối HTTPS local hoạt động** khi host chưa trust local CA. Tùy chọn này **tắt xác minh TLS**, không được đưa vào production API client, readiness test thật hoặc pipeline chứng minh chứng chỉ public hợp lệ.

Muốn kiểm tra an toàn ở local, phải trust CA root qua kênh đáng tin cậy theo chính sách. Không public Caddy local CA private key; backup/private key phải được bảo vệ như secret nhạy cảm.

### 3.4. Chứng chỉ không tự cấp quyền admin

`https://admin.example.com` có chứng chỉ hợp lệ vẫn là một endpoint công khai **nếu không có access control**. TLS xác minh server và bảo vệ traffic, **không** tự xác minh quyền nghiệp vụ của người sử dụng. Admin thực cần SSO/OIDC + MFA, mTLS hoặc VPN/ZTNA/bastion tùy độ nhạy cảm, thêm phân quyền và audit.

### 3.5. HTTP/3, HSTS và HTTPS upstream

- TCP 443 đủ cho HTTPS HTTP/1.1/HTTP/2 thông thường. HTTP/3 cần UDP 443 theo cấu hình/phân phối hỗ trợ và host firewall.
- HSTS có thể khiến trình duyệt buộc HTTPS ngay cả sau rollback; chỉ bật sau khi xác minh toàn bộ domain/subdomains có HTTPS ổn định.
- HTTPS từ Caddy tới backend cần trust chain và đúng TLS SNI/hostname; không nên bỏ kiểm chứng certificate.
- Khi nằm sau CDN/LB, phải xác định TLS kết thúc ở đâu, proxy nào đáng tin và các forwarding headers được xử lý ra sao.

Tham khảo: [Caddy reverse_proxy](https://caddyserver.com/docs/caddyfile/directives/reverse_proxy) và [Caddy Caddyfile options](https://caddyserver.com/docs/caddyfile/options).

## 4. Điểm truy cập quản trị: không chung route public

### 4.1. Những endpoint nhạy cảm không nên public

| Endpoint | Ví dụ | Rủi ro |
| --- | --- | --- |
| **Caddy admin API** | Mặc định `localhost:2019` **trong Caddy container**. | Có thể đọc/đổi cấu hình proxy. |
| **Docker socket/API** | `/var/run/docker.sock` hoặc daemon TCP. | Điều khiển containers/host, có quyền rất cao. |
| **App admin/dashboard** | Trang quản trị đơn hàng, job queue, monitoring UI. | Lộ dữ liệu nội bộ/thao tác quản trị. |
| **DB/cache** | `db:5432`, `redis:6379`. | Đọc/ghi dữ liệu, tác động availability. |
| **Debug protocols** | Node inspector 9229, debugpy 5678, JDWP 5005. | Có thể cho phép thực thi mã trong process. |
| **Metrics** | `/metrics`, admin health endpoints. | Lộ metadata, topology, đôi khi credential. |

Bật TLS cho website không bù được việc public một admin port không có authentication.

### 4.2. Quản trị Caddy API ở bên trong container

Caddy dùng API quản trị mặc định tại `localhost:2019`, là **loopback của Caddy container**. Không publish port 2019 ra host/LAN/internet và không mở Docker socket cho container proxy chỉ để cấu hình.

Trong mẫu bài lab, Caddyfile có:

```caddyfile
{
    admin off
}
```

`admin off` tắt hoàn toàn Caddy admin API. Điều này hạn chế một điểm quản trị nhạy cảm; đổi lại **không thể hot-reload qua API**. Khi đổi config, kiểm tra cú pháp và recreate proxy từ Compose. Nếu môi trường thật cần reload live, có thể để API chỉ trên loopback trong container và dùng công cụ nội bộ có quyền; vẫn không được publish công khai.

Nguồn: [Caddy API](https://caddyserver.com/docs/api).

### 4.3. Mô hình lựa chọn admin access

| Phương án | Dùng khi | Yêu cầu thêm |
| --- | --- | --- |
| Không publish admin ports | CLI, backup/deploy/ops tasks không cần UI. | SSH/Docker credentials least privilege, audit. |
| Host `127.0.0.1:18081` + SSH local forward | Một operator cần mở admin UI từ laptop. | SSH key/MFA phù hợp, ứng dụng admin có auth, đóng tunnel khi xong. |
| VPN/ZTNA + SSO/MFA | Nhiều người quản trị thường xuyên. | Private network, identity policy, TLS/PKI, ACL/audit. |
| Public admin route | Trường hợp đặc biệt có phê duyệt kiến trúc. | Authentication mạnh, authorization, proxy policy, rate limit, monitoring và threat model; tránh khi không cần. |

Lab chỉ có **trang HTML admin giả lập, không có login**, vì vậy chỉ mở qua host loopback trên máy dev tin cậy. Không suy từ bài lab rằng host loopback tự đủ an toàn cho admin production.

### 4.4. Giới hạn thực của loopback host binding

```yaml
ports:
  - "127.0.0.1:18081:80"
```

Thông thường chỉ publish trên IPv4 host loopback, nhưng:

- Local process trên **Docker host** vẫn có thể kết nối.
- Containers cùng Docker network với admin vẫn có thể truy cập admin port nội bộ.
- Remote Docker context: loopback thuộc **daemon host**, không thuộc laptop chạy CLI.
- Docker Engine **trước 28.0.0** có caveat về một số trường hợp host cùng L2 segment có thể tới ports published trên localhost; cần cập nhật Engine và kiểm tra firewall/network.
- Direct routing, host networking, proxies hoặc môi trường VM có thể làm ranh giới khác mong đợi.

Cần xác thực ứng dụng, phân quyền Docker host và mạng quản trị, không dùng `127.0.0.1` như một lớp bảo mật duy nhất.

Nguồn: [Docker port publishing and mapping](https://docs.docker.com/engine/network/port-publishing/).

### 4.5. SSH tunnel để mở admin UI trên remote server

Giả sử Docker daemon chạy trên server B và admin UI đã được host B publish **chỉ** ở `127.0.0.1:18081`. Từ laptop A, operator được cấp phép có thể chạy:

```bash
ssh -N \
  -L 127.0.0.1:18081:127.0.0.1:18081 \
  operator@remote-docker-host
```

Sau đó browser trên **laptop A** vào `http://127.0.0.1:18081/`.

Ở đây:

- Listener `127.0.0.1:18081` bên trái `-L` nằm ở **laptop**.
- Đích `127.0.0.1:18081` sau đó được SSH server **trên host B** kết nối.
- SSH local forwarding phải được chính sách server cho phép, dùng tài khoản/key có quyền thích hợp.
- Tunnel mã hóa đoạn A→B, nhưng admin thật vẫn cần authentication/authorization/audit.
- Đóng tunnel sau khi hoàn tất; không đổi admin mapping thành `18081:80` để mở ra mọi interface.

## 5. Tách file Compose theo phạm vi truy cập

Để tránh `docker compose up` vô tình publish cổng public hoặc admin, ta không đặt `ports` trong file base. Thay vào đó, định nghĩa một service proxy duy nhất và chọn host mappings bằng override tường minh.

```text
single-host-edge-lab/
├── compose.yaml                  # base: không publish host port
├── compose.local.yaml            # HTTPS local, host 127.0.0.1:8443
├── compose.admin-local.yaml      # admin giả lập, host 127.0.0.1:18081
├── compose.public.yaml           # mẫu public, host TCP 80/443
├── caddy/
│   └── Caddyfile
├── site/
│   └── index.html
└── admin/
    └── index.html
```

| Chế độ | Bộ file sử dụng | Phạm vi host port |
| --- | --- | --- |
| Base | `-f compose.yaml` | Không publish port nào. |
| HTTPS local | `-f compose.yaml -f compose.local.yaml` | Chỉ `127.0.0.1:8443:443`. |
| Local và admin tạm thời | Thêm `-f compose.admin-local.yaml` | Thêm `127.0.0.1:18081:80`. |
| Public (chỉ khi được duyệt) | `-f compose.yaml -f compose.public.yaml` | Host TCP 80 và 443; **không** mở admin. |

**Quan trọng về merge:** `ports` là một sequence có quy tắc uniqueness, không đơn giản là file sau thay toàn bộ file trước. Nếu ghép cả local override và public override, các cổng có host IP/host port khác nhau **có thể cùng tồn tại**; đừng giả định public file sẽ xóa local mapping. Luôn kiểm tra output `docker compose ... config` với **chính xác bộ file dùng khi chạy**.

Không đặt các mapping nhạy cảm vào `compose.override.yaml` tự nạp theo quy ước, vì người khác có thể vô tình bật chúng chỉ bằng `docker compose up`. `profiles` bật/tắt cả service, **không** bật/tắt riêng field `ports` của cùng service; với cổng cho một proxy, `-f` rõ hơn.

Nguồn: [Docker Compose merge](https://docs.docker.com/compose/how-tos/multiple-compose-files/merge/) và [Profiles](https://docs.docker.com/compose/how-tos/profiles/).

## 6. Lab: Caddy HTTPS local, Nginx backend và admin UI tách mạng

### 6.1. Điều kiện

- Docker Engine/Desktop với Linux containers và Compose plugin đang hoạt động.
- Có thể pull `caddy:2-alpine` và `nginx:stable-alpine`.
- Hai host ports `8443`, `18081` còn trống; Docker context là môi trường dev/lab đáng tin cậy.
- Không cần DNS public, SSH server, mật khẩu, chứng chỉ public hoặc cloud firewall trong phần local.
- Tạo đầy đủ thư mục/tệp trước khi chạy vì bind mounts dùng `create_host_path: false`.

Lab dùng dữ liệu HTML **giả**, không có bất kỳ admin action hay credential thật. Nó không phải mẫu admin production hoàn chỉnh.

### 6.2. File `compose.yaml`

```yaml
name: single-host-edge-lab

services:
  proxy:
    image: caddy:2-alpine
    environment:
      SITE_ADDRESS: ${SITE_ADDRESS:-localhost}
    volumes:
      - type: bind
        source: ./caddy
        target: /etc/caddy
        read_only: true
        bind:
          create_host_path: false
      - caddy_data:/data
      - caddy_config:/config
    depends_on:
      - site
    networks:
      - app_net
    restart: unless-stopped

  site:
    image: nginx:stable-alpine
    volumes:
      - type: bind
        source: ./site
        target: /usr/share/nginx/html
        read_only: true
        bind:
          create_host_path: false
    networks:
      - app_net
    restart: unless-stopped

  admin_ui:
    image: nginx:stable-alpine
    volumes:
      - type: bind
        source: ./admin
        target: /usr/share/nginx/html
        read_only: true
        bind:
          create_host_path: false
    networks:
      - ops_net
    restart: unless-stopped

networks:
  app_net:
  ops_net:

volumes:
  caddy_data:
  caddy_config:
```

**Giải thích thiết kế:**

1. File base không có `ports`, nên chạy riêng base không tạo cửa vào từ host thông qua Docker publishing.
2. Caddy và Nginx site cùng mạng `app_net`, cho phép Caddy gọi `site:80`.
3. `admin_ui` chỉ thuộc mạng `ops_net`, proxy không thể gọi nó qua Compose DNS trên `app_net` trong cấu hình lab.
4. `SITE_ADDRESS` là biến môi trường cho Caddy, Compose nội suy default `localhost`. Đây là hostname phục vụ site, **không** phải secret.
5. `caddy_data` là volume chứng chỉ/ACME data; `caddy_config` giữ config/autosave state của image. Không xóa khi update production.
6. Directory `./caddy` được mount read-only cả thư mục vào `/etc/caddy` thay vì gắn single-file Caddyfile: giảm bẫy editor thay inode khi lưu file rồi container không thấy thay đổi.
7. `restart: unless-stopped` giúp restart containers khi daemon restart hoặc process bất thường theo policy, nhưng **không** cấp HA cho host và không chứng minh app healthy.
8. `depends_on` chỉ điều phối startup ở mức service start, không đảm bảo Nginx đã ready khi Caddy bắt đầu; 502 thoáng qua khi mới start vẫn có thể xảy ra.

### 6.3. File `caddy/Caddyfile`

```caddyfile
{
    admin off
}

{$SITE_ADDRESS} {
    encode zstd gzip
    reverse_proxy site:80

    log {
        output stdout
        format console
    }
}
```

- `{$SITE_ADDRESS}` là cú pháp thay biến môi trường của **Caddyfile**. Caddy đọc `SITE_ADDRESS=localhost` trong local mode, hoặc domain thật trong public mode.
- Caddy automatic HTTPS sẽ tạo local cert cho hostname `localhost`; không yêu cầu domain public.
- `reverse_proxy site:80` gọi Nginx bằng Docker service DNS.
- `encode` bật nén theo negotiation với client; `log` ghi access logs vào stdout để `docker compose logs` đọc.
- `admin off` tắt Caddy admin API port 2019, đồng nghĩa đổi Caddyfile cần validate rồi recreate proxy thay vì reload bằng API.
- Tránh log `Authorization`, cookies, request body và dữ liệu riêng khi không có chính sách.

### 6.4. Hai file HTML tĩnh

`site/index.html`:

```html
<!doctype html>
<html lang="vi">
  <head><meta charset="utf-8"><title>Public lab</title></head>
  <body>
    <h1>PUBLIC_SITE_OK</h1>
    <p>Nginx is reached through Caddy reverse proxy.</p>
  </body>
</html>
```

`admin/index.html`:

```html
<!doctype html>
<html lang="vi">
  <head><meta charset="utf-8"><title>Admin lab</title></head>
  <body>
    <h1>LOCAL_ADMIN_LAB_ONLY</h1>
    <p>Static fake admin page. No credentials or private data.</p>
  </body>
</html>
```

Trang admin này **không có auth**, chỉ để minh họa boundary ở local. Với admin thật, yêu cầu SSO/MFA, authorization, kiểm soát mạng và audit; không đưa nó lên public chỉ vì đã có reverse proxy.

### 6.5. File `compose.local.yaml`

```yaml
services:
  proxy:
    ports:
      - "127.0.0.1:8443:443"
```

`8443` là host port, `443` là container port. Khi kết nối `https://localhost:8443`, Caddy vẫn phục vụ TLS trên `443` trong container. Không cần publish port 80 trong local lab; nếu Caddy tạo HTTP redirect trên container port 80, nó không tự khiến host `8080` khả dụng.

### 6.6. File `compose.admin-local.yaml`

```yaml
services:
  admin_ui:
    ports:
      - "127.0.0.1:18081:80"
```

Không tự nạp file này trong local mode. Chỉ khi operator cần xem trang quản trị giả và host an toàn mới ghép explicit. Không dùng trên shared runner hoặc host public có dữ liệu thật.

### 6.7. File `compose.public.yaml` (mẫu triển khai, không chạy mặc định)

```yaml
services:
  proxy:
    ports:
      - "80:80"
      - "443:443"
      # Nếu muốn HTTP/3 và firewall hỗ trợ:
      # - "443:443/udp"
```

Các mapping `80:80`, `443:443` **chủ ý publish trên mọi interface host theo cấu hình thông thường**, chỉ dùng sau khi có domain, firewall, NAT và quyền triển khai. **Không** ghép cùng `compose.local.yaml` khi muốn chuyển sang public; hai file có thể làm ports cùng xuất hiện.

### 6.8. Bước 1 — Kiểm tra merged config

Trong thư mục lab:

```bash
docker context show
docker compose version

docker compose \
  -f compose.yaml \
  -f compose.local.yaml \
  config --quiet

docker compose \
  -f compose.yaml \
  -f compose.local.yaml \
  config
```

Xác nhận:

- `proxy.ports` đúng một mapping `127.0.0.1:8443:443`.
- `site.ports` và `admin_ui.ports` không được publish trong local mode.
- `SITE_ADDRESS` là `localhost`.
- `proxy` và `site` có mạng `app_net`, admin chỉ ở `ops_net`.
- Volume `caddy_data` và `caddy_config` có mặt, bind source directories tồn tại và read-only.

`config --quiet` **không thử kết nối thật**. Nếu merged config có cổng public/admin ngoài ý định, dừng trước `up` và kiểm tra bộ file `-f`, `COMPOSE_FILE`, biến môi trường.

### 6.9. Bước 2 — Chạy Caddy và site

```bash
docker compose \
  -f compose.yaml \
  -f compose.local.yaml \
  up -d

docker compose \
  -f compose.yaml \
  -f compose.local.yaml \
  ps

docker compose \
  -f compose.yaml \
  -f compose.local.yaml \
  logs --tail=80 proxy
```

Kỳ vọng ba containers chạy và proxy publish `127.0.0.1:8443`. `admin_ui` không có host port. Caddy có thể tạo local CA/cert trên named volume. `up -d` báo start thành công **chưa đủ** để kết luận TLS site đã sẵn sàng, cần thử HTTPS.

### 6.10. Bước 3 — Validate Caddyfile và thử HTTPS

Trong proxy container đang chạy:

```bash
docker compose \
  -f compose.yaml \
  -f compose.local.yaml \
  exec -T proxy \
  caddy validate --config /etc/caddy/Caddyfile --adapter caddyfile
```

Lệnh không yêu cầu public Caddy admin API. Vì `admin off`, sau sửa config muốn áp dụng thay đổi cần recreate proxy. Validate chỉ kiểm tra cấu hình, không bảo đảm upstream đã healthy.

Kiểm tra từ host **trong local lab**:

```bash
curl --fail --silent --show-error \
  --resolve localhost:8443:127.0.0.1 \
  --insecure \
  https://localhost:8443/
```

Kỳ vọng HTML có:

```text
PUBLIC_SITE_OK
```

PowerShell:

```powershell
curl.exe --fail --silent --show-error --resolve localhost:8443:127.0.0.1 --insecure https://localhost:8443/
```

**Chỉ dùng `--insecure` vì CA local chưa được trust.** Nếu site ở production có chứng chỉ public, client phải verify TLS bình thường; không dùng `-k` để làm phép kiểm tra “xanh” giả.

### 6.11. Bước 4 — Xác minh admin không được publish

```bash
docker compose -f compose.yaml -f compose.local.yaml ps
docker compose -f compose.yaml -f compose.local.yaml config
```

Kỳ vọng `admin_ui` không có mapping `18081:80`. Lệnh `curl --max-time 2 http://127.0.0.1:18081/` thường bị refused **nếu không có process khác chiếm port**, nhưng vẫn phải kiểm tra `ps`/`config` để khẳng định project không publish admin. Một TCP test đơn lẻ không chứng minh đó là admin service hay process khác.

### 6.12. Bước 5 — Chủ động bật admin loopback

```bash
docker compose \
  -f compose.yaml \
  -f compose.local.yaml \
  -f compose.admin-local.yaml \
  config --quiet

docker compose \
  -f compose.yaml \
  -f compose.local.yaml \
  -f compose.admin-local.yaml \
  up -d

docker compose \
  -f compose.yaml \
  -f compose.local.yaml \
  -f compose.admin-local.yaml \
  ps
```

`admin_ui` giờ được publish `127.0.0.1:18081:80`. Kiểm tra từ đúng host:

```bash
curl --fail --silent --show-error http://127.0.0.1:18081/
```

Kỳ vọng HTML chứa `LOCAL_ADMIN_LAB_ONLY`.

Nếu daemon chạy trên server B từ xa, port này thuộc loopback **host B**, không phải laptop của operator. Dùng SSH tunnel như mục 4.5, không mở mọi interface để “truy cập cho tiện”.

### 6.13. Bước 6 — Tắt admin port sau phiên thực hành

Với lab, cách rõ ràng là:

```bash
docker compose \
  -f compose.yaml \
  -f compose.local.yaml \
  -f compose.admin-local.yaml \
  down

docker compose \
  -f compose.yaml \
  -f compose.local.yaml \
  up -d

docker compose \
  -f compose.yaml \
  -f compose.local.yaml \
  ps
```

Lúc này admin port không còn được publish bởi project. Với production, `down` gây downtime nên phải chọn giải pháp rollout/recreate đúng service hoặc đường truy cập quản trị khác. **Chỉ đóng browser/SSH tunnel không làm port mapping tự mất**.

### 6.14. Bước 7 — Kiểm tra chứng chỉ qua recreate

Với named volumes được giữ:

```bash
docker compose \
  -f compose.yaml \
  -f compose.local.yaml \
  up -d --force-recreate proxy

docker compose \
  -f compose.yaml \
  -f compose.local.yaml \
  logs --tail=60 proxy
```

Caddy có thể tái sử dụng CA/cert material đã lưu trên `caddy_data` khi cùng project/volume/context. Nếu mất volume, local CA mới có thể làm client đang trust CA cũ không còn trust; với public CA có thể phát sinh cấp lại và rate limits.

**Không chạy `down -v` trong triển khai có cert hoặc dữ liệu cần giữ.**

### 6.15. Bước 8 — Dọn lab mà không vô ý xóa chứng chỉ

```bash
docker compose -f compose.yaml -f compose.local.yaml down
```

`down` mặc định giữ named volumes `caddy_data` và `caddy_config`. Chỉ khi project là **lab hoàn toàn disposable** và đã xác minh Docker context/project:

```bash
# CẢNH BÁO: xóa named volumes/cert của chính lab.
docker compose -f compose.yaml -f compose.local.yaml down -v
```

Không dùng `docker volume prune` hoặc `docker system prune --volumes` trên daemon có nhiều project để dọn một lab. Trong production phải backup cert storage và các volumes ứng dụng theo policy.

## 7. Chuyển sang domain public: điều kiện trước khi mở 80/443

Phần lab local không yêu cầu domain hoặc public certificate. Để triển khai ứng dụng cho người dùng ngoài Internet, **phải có quyền quản lý Docker host, DNS, NAT/firewall và domain thật**. Không sử dụng bộ file public như một thử nghiệm vô hại trên máy shared.

### 7.1. Bảng kiểm trước khi đổi sang `compose.public.yaml`

| Thành phần | Điều phải xác minh |
| --- | --- |
| Domain | Có quyền kiểm soát domain; hostname site public là domain thật, không phải placeholder. |
| DNS | `A` trỏ đúng IPv4 public; `AAAA` chỉ có nếu IPv6 thực sự tới host/proxy. |
| Networking | Port 80/tcp, 443/tcp được route qua cloud firewall/router/NAT tới Docker host; không bị CGNAT hoặc ISP chặn theo loại ACME challenge. |
| Host ports | Không có Apache/Nginx/Compose project khác chiếm 80/443. |
| Caddyfile | `{$SITE_ADDRESS}` đã nhận hostname public mong muốn; không cấu hình `http://` site address ngoài ý định. |
| Certificate storage | Volume `caddy_data` được mount writable và bền vững; có backup/restore phù hợp. |
| Backend | `site` đang chạy và nghe port 80 trên interface container; Caddy có network path tới `site:80`. |
| Admin | `admin_ui` không có host port hoặc route public; Docker socket, Caddy admin API, database và debugger không public. |
| Secrets | Không đưa passwords/tokens/private keys vào YAML, logs, image layer hoặc các file HTML. |
| Rollback | Có image/release trước, backup dữ liệu và thời điểm chuyển đổi được phê duyệt. |

### 7.2. Đặt biến tên miền thật

Trong base Compose có:

```yaml
environment:
  SITE_ADDRESS: ${SITE_ADDRESS:-localhost}
```

Bộ file public dùng **cùng Caddyfile** nhưng cần cấp hostname thực. Trên Bash:

```bash
# Đây là hostname ví dụ, phải thay bằng domain bạn sở hữu.
export SITE_ADDRESS="app.ten-mien-that-cua-ban.tld"

docker compose \
  -f compose.yaml \
  -f compose.public.yaml \
  config --quiet

docker compose \
  -f compose.yaml \
  -f compose.public.yaml \
  config
```

Trên PowerShell:

```powershell
$env:SITE_ADDRESS = "app.ten-mien-that-cua-ban.tld"
docker compose -f compose.yaml -f compose.public.yaml config --quiet
```

**Không chạy ACME public với placeholder.** `app.ten-mien-that-cua-ban.tld` ở trên chỉ biểu diễn vị trí cần thay bằng DNS name được cấp phép.

Có thể dùng `--env-file` để cấp các biến triển khai phi nhạy cảm, nhưng `.env` không phải vault cho secret. Caddyfile `{$SITE_ADDRESS}` đọc environment của **Caddy process**, còn `${SITE_ADDRESS:-localhost}` được **Docker Compose** nội suy trước khi tạo container. Hai cú pháp xử lý ở hai thời điểm khác nhau.

### 7.3. Rà soát merged ports trước khi công bố

`compose.public.yaml` chứa:

```yaml
services:
  proxy:
    ports:
      - "80:80"
      - "443:443"
```

Chỉ chạy file set:

```bash
docker compose -f compose.yaml -f compose.public.yaml config
```

Đầu ra phải thể hiện **chỉ proxy** có published ports 80/443; `site` và `admin_ui` không có host mapping. **Không** ghép `compose.admin-local.yaml` hoặc `compose.local.yaml` vào một deployment public ngoài kế hoạch.

Nếu muốn HTTP/3, xem nhu cầu publish `443:443/udp` và mở firewall UDP; TCP 443 vẫn phục vụ HTTPS HTTP/1.1/HTTP/2. Chỉ mở những giao thức thực sự cần.

### 7.4. Trình tự triển khai có điều kiện

Một runbook single-host:

```text
Review image versions và Docker context
      ↓
Xác nhận DNS A/AAAA, firewall/NAT, port ownership
      ↓
Review Caddyfile, SITE_ADDRESS và merged config
      ↓
Backup volume ứng dụng và certificate storage
      ↓
Pull/build images đã được phê duyệt
      ↓
Compose up -d với bộ file public tường minh
      ↓
Kiểm tra proxy logs, TLS, redirect, HTTP backend
      ↓
Theo dõi host, errors, cert renewal và admin exposure
      ↓
Lưu release manifest, sẵn sàng rollback
```

Ví dụ câu lệnh **chỉ chạy trên host/domain được phép**:

```bash
docker compose -f compose.yaml -f compose.public.yaml config --quiet

docker compose -f compose.yaml -f compose.public.yaml pull

docker compose -f compose.yaml -f compose.public.yaml up -d

docker compose -f compose.yaml -f compose.public.yaml ps

docker compose -f compose.yaml -f compose.public.yaml \
  logs --tail=100 proxy
```

`up -d` không bảo đảm backend ready hoặc không có downtime; khi image/config thay đổi, Compose có thể recreate container. Không coi thao tác này là deployment zero-downtime trên một host.

### 7.5. Kiểm tra TLS công khai mà không tắt xác minh

Trên máy có CA trust store tin cậy:

```bash
curl --fail --silent --show-error --head \
  https://app.ten-mien-that-cua-ban.tld/

curl --head http://app.ten-mien-that-cua-ban.tld/
```

Sau khi thay placeholder, HTTPS phải xác minh được certificate chain và hostname. HTTP thường redirect tới HTTPS khi Caddy Automatic HTTPS hoạt động và 80/tcp tới đúng proxy. Nếu Caddy không redirect, cần xem site address, cài đặt redirect, port 80 và CDN/LB ở trước.

Công cụ bổ sung khi host có OpenSSL:

```bash
openssl s_client \
  -connect app.ten-mien-that-cua-ban.tld:443 \
  -servername app.ten-mien-that-cua-ban.tld \
  -verify_return_error
```

`-servername` cung cấp TLS SNI. Đừng dùng `curl -k` để tuyên bố triển khai production thành công; nó che các lỗi về hostname, trust và chain.

### 7.6. Khi nằm sau CDN hoặc load balancer

```text
Browser -- TLS --> CDN/LB -- TLS hoặc HTTP --> Caddy -- HTTP --> site
```

Cần làm rõ:

1. TLS termination ở từng hop; có bắt buộc encryption từ CDN/LB tới origin không?
2. Ai giữ `X-Forwarded-For` và `X-Forwarded-Proto`; proxy nào đáng tin?
3. ACME challenge có được CDN/NAT đưa đúng vào Caddy không hay cần DNS-01?
4. Host firewall có giới hạn origin ingress theo đúng dải IP được phê duyệt không?
5. Ứng dụng xử lý external URL/scheme/cookies/redirect dựa trên header nào?

Caddy mặc định thiết lập/augment các header `X-Forwarded-For`, `X-Forwarded-Proto`, `X-Forwarded-Host` và mặc định không tin giá trị nhạy cảm từ incoming request để tránh spoof. Nếu Caddy ở sau một proxy thực sự tin cậy, khai báo `trusted_proxies` theo **CIDRs chính xác** của proxy đó; đừng tin mọi địa chỉ private range chỉ vì Docker dùng bridge IP.

Nguồn: [Caddy reverse_proxy headers](https://caddyserver.com/docs/caddyfile/directives/reverse_proxy).

## 8. Kiểm tra từ DNS tới backend: TLS pass chưa chắc ứng dụng healthy

### 8.1. Một số lớp lỗi khác nhau

```text
1. DNS hostname -> IP public có đúng?
2. Host firewall/router/NAT có mở TCP 443/80?
3. Docker mapping -> Caddy container đúng?
4. Caddy có cert và handshake TLS hợp lệ?
5. Caddyfile có đúng hostname/route/path?
6. Caddy có resolve DNS service site qua app_net?
7. Site process lắng nghe đúng interface/port?
8. Ứng dụng/database/volume/secret đã sẵn?
9. Response có đúng nội dung, status và quyền truy cập?
```

**TLS 200 không giống backend 200**. Một Caddy có certificate hợp lệ vẫn có thể trả 502 khi Nginx hoặc API chưa ready. Ngược lại, backend có thể khỏe nhưng client fail do DNS/TLS/firewall.

### 8.2. Đọc đúng logs và giới hạn dữ liệu nhạy cảm

```bash
docker compose -f compose.yaml -f compose.local.yaml ps

docker compose -f compose.yaml -f compose.local.yaml \
  logs --tail=100 proxy

docker compose -f compose.yaml -f compose.local.yaml \
  logs --tail=100 site
```

Proxy logs giúp phân loại ACME/TLS, hostname/route và upstream failures. Backend logs giúp tìm lỗi startup, disk, auth và ứng dụng.

Trong production, dùng đúng `-f compose.public.yaml`. Không bật debug logging chi tiết vô hạn; access logs có thể chứa URL/query string/IP/cookie metadata. Áp dụng retention, redaction, quyền truy cập và rotation theo policy.

### 8.3. `depends_on` và readiness

Trong base Compose, `proxy.depends_on: [site]` chỉ bảo đảm site container được start trước proxy trong các trường hợp khởi động Compose tương ứng, **không chứng minh** Nginx/ứng dụng đã sẵn sàng. 502 thoáng qua ở startup có thể do đó.

Nếu dự án thật cần chờ readiness, bổ sung `healthcheck` kiểm tra endpoint phù hợp, sau đó dùng:

```yaml
services:
  proxy:
    depends_on:
      site:
        condition: service_healthy
```

Đây là **mẫu phụ thuộc healthcheck**, chỉ chạy khi `site` đã có healthcheck thực sự hợp lệ với image và endpoint. Không dùng `sleep 30` thay readiness. `service_healthy` lúc khởi động cũng **không tự tạo HA hoặc runtime retry** nếu site mất kết nối sau đó.

### 8.4. Những metrics nên theo dõi trên một host

| Nhóm | Chỉ số cần theo dõi |
| --- | --- |
| Người dùng | HTTPS availability, error rate 4xx/5xx, P95/P99 latency. |
| Proxy | Upstream dial errors, TLS handshake failures, ACME renewals/cert expiry. |
| Backend | Health state, throughput, DB/cache connectivity, application errors. |
| Host | CPU/memory/OOM, disk free/inodes, network saturation, daemon uptime. |
| Storage | Caddy `/data`, app/db named volumes, logs và backups. |
| Security | Firewall changes, admin port mappings, auth failures, certificate/key access. |
| Deploy | Image tags/digests, config commit, timestamps và kết quả rollback test. |

`docker compose logs` hỗ trợ điều tra nhưng không thay monitoring/alerting dài hạn. Trên một host, nên có **kiểm tra từ bên ngoài host** để phát hiện khi cả proxy và exporter trên host cùng ngừng.

## 9. Bảo vệ secrets, Docker socket và certificate storage

### 9.1. Reverse proxy tĩnh không cần Docker socket

Lab dùng `reverse_proxy site:80` thông qua DNS service. Không mount Docker socket chỉ để Caddy “thấy containers”:

```yaml
# KHÔNG nên dùng chỉ cho proxy route tĩnh:
volumes:
  - /var/run/docker.sock:/var/run/docker.sock
```

Docker socket/API thường có quyền điều khiển containers và host rất lớn. Nếu cần dynamic discovery, đánh giá threat model, quyền API cụ thể và công cụ proxy socket đã được review, không áp dụng hướng dẫn ngắn trên internet một cách mặc định.

### 9.2. Secret file và biến `*_FILE` không phổ quát

Ví dụ khái niệm:

```yaml
services:
  api:
    image: example/api:1.0
    secrets:
      - db_password
    environment:
      DB_PASSWORD_FILE: /run/secrets/db_password

secrets:
  db_password:
    file: ./secrets/db-password.txt
```

`example/api:1.0` là image giả định. Compose cấp file secret, nhưng **chỉ khi code API hiểu `DB_PASSWORD_FILE`** thì nó mới đọc nội dung. Không hardcode token vào YAML/Caddyfile hoặc Dockerfile `ARG/ENV`. Với môi trường production, cần bảo vệ secret manager, host files, CI permissions và logs.

### 9.3. `/data` của Caddy chứa thông tin nhạy cảm

Trong lab:

```yaml
volumes:
  - caddy_data:/data
  - caddy_config:/config
```

`/data` có thể chứa ACME account, private keys, local CA và certs. Nó cần:

- Persistent named volume, đúng Docker project/context.
- Quyền đọc/ghi phù hợp với process Caddy, không gắn cho service không tin cậy.
- Backup/restore được mã hóa và có kiểm tra quyền/khả năng restore.
- Không xóa khi recreate hoặc dùng `down -v` để “restart”.
- Theo dõi disk free, access control, renewal failures và thay đổi CA trust nếu mất dữ liệu.

`/config` có thể chứa state/autosave theo image; không mặc định an toàn để công bố.

### 9.4. Checklist giảm bề mặt tấn công

- Chỉ proxy public 80/443, không public DB/cache/admin/debugger/Docker API.
- Proxy/backend cùng `app_net`, management đi qua `ops_net` riêng và không route public.
- Không dùng `privileged: true`, `network_mode: host` hoặc Docker socket nếu không có yêu cầu chính đáng.
- Bind mount Caddyfile/HTML read-only, named volume cert writable có backup.
- Pin image version/digest, cập nhật các CVE và kiểm soát source image/registry.
- Không đặt passwords trong Compose YAML, Caddyfile hoặc logs.
- Admin thật cần authorization, SSO/MFA, network access policy và audit.
- Host firewall/NAT, Docker Engine/Compose updates và kiểm tra public port mapping là bước bắt buộc.

**TLS cho website không tự chặn một cổng database hoặc debugger đã bị publish sai.**

## 10. Thay đổi cấu hình, rollback và downtime

### 10.1. Tag image trong lab khác release đã pin

Tag `caddy:2-alpine` và `nginx:stable-alpine` thuận tiện học tập nhưng có thể thay đổi qua những lần pull. Production nên pin version/digest đã kiểm thử, ghi commit của Compose/Caddyfile và lưu manifest triển khai.

### 10.2. Khi `admin off`, reload cấu hình thế nào?

`admin off` tắt API và vì thế `caddy reload` qua admin endpoint không còn hoạt động. Quy trình:

1. Review Caddyfile mới.
2. Validate bằng Caddy CLI/container trước khi áp dụng.
3. Backup config/certificate state theo policy.
4. Recreate proxy container từ Compose để áp dụng.
5. Kiểm tra DNS/HTTPS, host ports, backend readiness, logs.
6. Nếu lỗi, rollback Caddyfile/image đã biết tốt **mà không xóa volume chứng chỉ**.

Trong lab:

```bash
docker compose -f compose.yaml -f compose.local.yaml \
  exec -T proxy \
  caddy validate --config /etc/caddy/Caddyfile --adapter caddyfile

docker compose -f compose.yaml -f compose.local.yaml \
  up -d --force-recreate proxy
```

Recreate proxy trên **một host** có thể tạo ngắt kết nối/downtime. Không hứa zero downtime nếu kiến trúc không có active redundancy hoặc chiến lược reload/rollout phù hợp.

### 10.3. Backend rollout và dữ liệu

Khi backend image/config đổi, `up -d` có thể recreate backend. Proxy sẽ 502 nếu không có upstream healthy trong lúc đó. Dùng healthchecks, graceful shutdown, retry/timeouts có giới hạn, phiên bản backward-compatible và kế hoạch bảo trì.

Database migration/seed cần job và rollback riêng. Không rollback một schema phá tương thích chỉ bằng cách đưa image backend về version cũ. Không scale PostgreSQL/Redis stateful như service stateless rồi mount chung một data directory.

### 10.4. Không dùng `down -v` làm rollback

| Thành phần đổi | Cách khôi phục có kiểm soát | Điều cần giữ |
| --- | --- | --- |
| Caddyfile | Phục hồi version trước, validate và recreate/reload an toàn. | Cổng host, DNS, cert volumes và admin policy. |
| Caddy image | Deploy lại digest/version đã thử. | Tương thích storage, private keys, Caddyfile syntax. |
| Backend image | Deploy version cũ/phiên bản fix. | DB schema/data, volumes, session compatibility. |
| DNS/firewall | Phục hồi record/policy có audit. | Không mở admin/cổng nhạy cảm ngoài ý định. |
| TLS data | Restore backup nhất quán nếu mất volume. | CA trust, certificate private keys, ACME account. |

`docker compose down -v` có thể xóa cả certificate volume và app data, **không phải một công cụ rollback**.

## 11. Bảng lỗi thường gặp và trình tự điều tra

| Triệu chứng | Nguyên nhân thường gặp | Kiểm tra |
| --- | --- | --- |
| `127.0.0.1:8443` refused trong lab | Proxy chưa start, sai `-f`, host port bị chiếm, sai context. | `config`, `ps`, `logs proxy` và `port proxy 443`. |
| Caddy trả 502 | Nginx site chưa ready, sai `site:80`, proxy/backend khác network. | Logs proxy/site, Compose networks, listener backend. |
| Proxy log `no such host` | Service name sai hoặc không cùng Docker network. | `config --services`, `networks` trong merged model. |
| Proxy log `connection refused` tới backend | Backend chưa nghe hoặc chỉ bind `127.0.0.1` trong container. | App logs/readiness và container listener. |
| Local HTTPS báo cert không tin | Caddy dùng CA nội bộ, host chưa trust. | Lab dùng `curl -k` giới hạn hoặc trust CA đúng policy. |
| Public ACME không cấp cert | DNS A/AAAA sai, firewall/NAT/CGNAT, CA rate limit, storage lỗi. | Public DNS, reachability 80/443, Caddy logs. |
| Production chỉ vào được qua `curl -k` | Certificate chain/hostname/trust sai bị `-k` che. | Bỏ `-k`, kiểm tra cert/SNI và CA trust. |
| HTTP không redirect HTTPS | Port 80 không vào proxy hoặc site address là HTTP-only. | Host port 80, Caddyfile, logs, CDN config. |
| Redirect loop | CDN/LB/app hiểu sai external scheme và `X-Forwarded-Proto`. | Kiểm tra TLS từng hop và trusted proxy headers. |
| Host 80/443 bị chiếm | Apache/Nginx hoặc project khác. | `docker ps` daemon-wide, host listener/port owner. |
| Caddyfile sửa nhưng app không đổi | `admin off`, Caddy chưa recreate hoặc editor single-file bind. | Validate và recreate; dùng directory bind. |
| Caddy lỗi ghi cert | `/data` read-only, sai UID/GID, disk/inode/quota đầy. | `inspect .Mounts`, volume ownership, logs, disk free. |
| Cert bị đổi mỗi lần deploy | Project/volume khác hoặc `down -v` xóa cert data. | Project/context, `docker compose volumes` và backup. |
| Admin mở trên internet | Sai `ports`, override/public route hoặc network/firewall. | Dừng exposure, thu hồi credential khi cần, kiểm tra merged config. |
| Laptop remote không tới port admin | Host loopback ở remote daemon, không phải laptop. | SSH tunnel/VPN, host port và quyền. |
| Client IP trong log sai | CDN/LB trước Caddy, forwarding headers/trust chưa đúng. | CIDRs tin cậy, xử lý `X-Forwarded-For`. |
| `up -d` pass nhưng website fail | Startup không chứng minh readiness/app health. | Healthcheck, HTTP tests, app logs. |
| Page 404 | Sai hostname/path hoặc static directory bind sai. | Caddy routes, `/usr/share/nginx/html` và mount source. |
| HTTP/3 không dùng được | UDP 443 bị chặn/không publish, client không hỗ trợ. | Firewall UDP, Compose ports, HTTPS TCP còn hoạt động. |
| Host mất mạng/disk đầy | Single point of failure, log/backup/volume lớn. | Monitoring từ bên ngoài host, disk/free, service restart. |

## 12. Tình huống thực tế: suy luận theo ranh giới truy cập

### 12.1. Case A — HTTPS hoạt động, nhưng người dùng nhận 502

**Bối cảnh:** Domain có cert hợp lệ, Caddy trả 502 khi truy cập trang.

**Dấu hiệu:** TLS handshake thành công, nhưng Caddy logs có upstream connection error tới `site:80`.

**Không nên làm:** Xóa cert volume, đổi `SITE_ADDRESS` hoặc thêm `ports: ["8080:8080"]` cho backend để “bật lên”.

**Cách điều tra:** `docker compose ps`, logs backend, config networks và process listener. Kiểm tra service có thật sự nghe port 80/8080 trên interface container hay không, và Caddyfile dùng đúng service DNS. Chờ backend healthy và thử lại. Nếu app phụ thuộc DB/schema, kiểm tra các dependencies ở tầng ứng dụng.

**Bài học:** HTTPS/TLS và HTTP proxy-to-backend là **hai chặng**, phải chẩn đoán riêng.

### 12.2. Case B — Vô tình mở admin bằng một override

**Bối cảnh:** File base không có `ports` cho `admin_ui`, nhưng developer ghép `compose.admin-local.yaml` và `compose.public.yaml` cùng nhau trên host Internet.

**Dấu hiệu:** Merged `config` có `18081:80` hoặc `127.0.0.1:18081:80`; operator tưởng chỉ cổng 80/443 public.

**Hành động:** Kiểm tra `config` và `ps` với **đúng bộ file**; loại admin override khỏi public deployment, áp dụng lại cấu hình và xác minh port không còn được publish. Nếu đã lộ thực tế, điều tra access logs và thu hồi credential/session theo policy.

**Bài học:** File override không phải cơ chế security boundary; phải review **effective config** trước và sau `up`.

### 12.3. Case C — Laptop không truy cập được admin loopback trên server

**Bối cảnh:** Docker Engine đặt ở remote server, admin được bind `127.0.0.1:18081`, operator trên laptop gọi `curl http://127.0.0.1:18081` và bị refused.

**Phân tích:** Đó là localhost của laptop, **không phải** remote server. Đừng đổi Compose thành `18081:80` để mở hết interfaces.

**Giải pháp:** SSH tunnel với quyền được cấp hoặc VPN/ZTNA, sau đó dùng laptop loopback port được forward. Cần application authentication cho admin thật dù SSH tunnel an toàn.

### 12.4. Case D — Caddy luôn tạo cert local mới sau deploy

**Bối cảnh:** Sau mỗi rollout, browser từng trust CA local lại báo không tin cậy. Compose `down -v` đã được thêm vào cleanup script.

**Phân tích:** `down -v` có thể xóa `caddy_data` và local CA/private key material; lần chạy sau Caddy tạo CA/cert mới. Public domain cũng có thể xin lại cert và gặp CA rate limits.

**Giải pháp:** Bỏ thao tác xóa volume khỏi rollout, kiểm tra Docker context/project name, restore `/data` từ backup nếu thích hợp và bảo vệ private keys. Chỉ xóa CA của **lab disposable** khi đã chấp nhận mất trust state.

### 12.5. Case E — Có DNS A đúng nhưng HTTPS public không tới host

**Bối cảnh:** `A` record trỏ đúng IPv4, nhưng một số clients hoặc CA không kết nối được.

**Khả năng:** `AAAA` record trỏ IPv6 cũ; router không forward 443, host firewall chặn, cloud security group khác, CGNAT hoặc CDN không chuyển request tới Caddy.

**Giải pháp:** Kiểm tra DNS từ bên ngoài và đường đi ở từng lớp, xác minh đúng IP/protocol, tránh tự tắt TLS verification hoặc đổi app port khi lỗi thực ở network.

### 12.6. Case F — Backend có URL/redirect trỏ về HTTP

**Bối cảnh:** Browser truy cập HTTPS qua Caddy, nhưng app backend tạo redirect tới `http://app.example.com/login`, sinh loop hoặc cookie `Secure` hoạt động sai.

**Khả năng:** App không hiểu external scheme do TLS terminated tại Caddy; không đọc hoặc không tin `X-Forwarded-Proto` từ proxy được kiểm soát. Nếu Caddy sau CDN/LB, có thể còn thêm một proxy hop.

**Giải pháp:** Đặt external/base URL đúng HTTPS trong app, cấu hình trust proxy headers theo **đúng framework và trusted hops**, không tự tin header `X-Forwarded-Proto` do client gửi. Kiểm tra cookie flags, redirects, CORS/CSRF theo policy.

### 12.7. Case G — Gắn chung cả proxy và admin vào một network

**Bối cảnh:** Để “sửa DNS admin”, operator nối `proxy` với `ops_net` rồi thêm route Caddy tới `admin_ui:80`.

**Rủi ro:** Từ lúc đó, Caddy có đường tới admin; một routing rule sai hoặc cấu hình host matcher rộng có thể làm admin xuất hiện ở cửa public.

**Giải pháp:** Xác định use case trước: nếu cần admin internal, dùng SSH/VPN/SSO; đừng nối/route admin vào public proxy chỉ để tiện. Khi buộc phải đi qua reverse proxy, cần kiến trúc zero-trust/authn/authz riêng được review và kiểm thử từ bên ngoài.

## 13. Bài tập tự đánh giá

### Câu 1 — Đường đi của một request

Caddy có host mapping `443:443` và Caddyfile `reverse_proxy site:80`. Vì sao `site` không cần `ports: ["80:80"]`?

**Đáp án:** Client gọi Docker host TCP 443; Docker chuyển tới Caddy container 443; Caddy kết nối `site:80` qua Docker network và DNS service. `ports` chỉ cần khi muốn publish service ra **host**. Không có `ports` không ngăn containers cùng network truy cập nội bộ.

### Câu 2 — Sai `localhost`

Caddyfile dùng `reverse_proxy localhost:80`, Nginx nằm ở container `site` khác.

**Đáp án:** `localhost` trong Caddy trỏ tới chính Caddy container, không phải Nginx. Dùng `site:80` và đảm bảo hai containers chung `app_net`.

### Câu 3 — TLS termination có mã hóa tới backend không?

Browser kết nối HTTPS → Caddy; Caddy dùng `reverse_proxy site:80`.

**Đáp án:** Đoạn browser→Caddy được TLS mã hóa, Caddy→site dùng HTTP trên Docker network. Nếu yêu cầu mã hóa mọi hop, cấu hình HTTPS tới upstream và kiểm tra certificate/trust chain; không bật `tls_insecure_skip_verify` như lối tắt.

### Câu 4 — Tại sao `curl -k` chạy nhưng production chưa đúng?

`curl -k https://app.example.com` trả 200, còn browser báo certificate invalid.

**Đáp án:** `-k` bỏ qua certificate validation nên **không chứng minh** public CA/hostname/chain đúng. Cần kiểm tra DNS, SNI, cert SAN/chain, expiry và tin cậy CA; bỏ `-k` khi nghiệm thu production.

### Câu 5 — Chứng chỉ local Caddy có tin cậy public không?

Caddyfile chỉ có `localhost { ... }`, `curl -k` qua `8443` thành công.

**Đáp án:** Caddy có thể tạo cert từ CA nội bộ; host/browser khác không tự tin CA đó. Đây là lab local, không phải public ACME cert. Muốn trust local cần cấp CA root đúng quy trình; không dùng local CA private key làm file công khai.

### Câu 6 — Có nên public admin dashboard nếu đã có HTTPS?

`admin.example.com` có chứng chỉ hợp lệ, nhưng trang quản trị không có login.

**Đáp án:** Không. TLS chỉ bảo vệ kênh truyền, không xác thực quyền quản trị. Giữ admin trong private network, dùng SSO/MFA/authorization và VPN/ZTNA/SSH theo mức rủi ro.

### Câu 7 — Caddy admin API nên publish port nào?

`localhost:2019` là mặc định Caddy admin API. Có cần `ports: ["2019:2019"]` để dùng proxy trong Docker không?

**Đáp án:** Không. Caddy reverse proxy tĩnh chỉ cần service DNS và Caddyfile; Caddy admin API có quyền cấu hình cao nên không publish. Trong lab dùng `admin off` và recreate sau thay config.

### Câu 8 — Vì sao `127.0.0.1:18081:80` không dùng thay cho MFA?

**Đáp án:** Process khác trên host vẫn có thể truy cập, và đường đi còn phụ thuộc Docker Engine/backend/network. Loopback giảm exposure từ bên ngoài, **không thay authentication/authorization** và audit của admin thật.

### Câu 9 — Remote Docker Engine

Một developer chạy Docker CLI trên laptop nhưng daemon ở server. `ports: ["127.0.0.1:18081:80"]` sẽ mở port ở đâu?

**Đáp án:** Ở **server chạy Docker daemon**, không phải laptop. Dùng SSH local forwarding/VPN có kiểm soát để truy cập, không đổi thành `0.0.0.0` tùy tiện.

### Câu 10 — Các file override có “ghi đè” `ports` không?

`compose.local.yaml` publish `127.0.0.1:8443:443`, `compose.public.yaml` publish `443:443`. Khi ghép cả hai, mapping local có chắc bị xóa không?

**Đáp án:** Không. `ports` được merge theo quy tắc uniqueness; hai mappings có thể cùng tồn tại hoặc tạo xung đột. Dùng **một** mode tường minh và kiểm tra output `config` trước khi `up`.

### Câu 11 — Mất CA sau `down -v`

Sau cleanup `down -v`, cert local mới khiến browser cảnh báo lại.

**Đáp án:** `down -v` có thể xóa Caddy `/data` named volume, làm CA/cert material mất. Với production chỉ dùng `down`/recreate theo quy trình và backup volumes; không xóa cert storage để “sửa TLS”.

### Câu 12 — Caddy 502 có phải certificate lỗi?

Browser kết nối `https://...` được TLS nhưng HTTP status là 502.

**Đáp án:** TLS handshake đã xong; 502 thường do reverse proxy không kết nối được upstream hoặc backend không khỏe. Xem Caddy logs, Docker network, `site:80`, process listener, readiness; không bắt đầu bằng xóa cert.

### Câu 13 — Thiếu IPv6

DNS `A` trỏ đúng host nhưng `AAAA` trỏ IP cũ.

**Đáp án:** IPv6 clients/CA có thể tới endpoint sai. Sửa/loại record AAAA không hợp lệ hoặc cấu hình IPv6 đầy đủ; kiểm tra DNS từ ngoài và firewall.

### Câu 14 — Admin và proxy chung network

Một operator nối `proxy` vào `ops_net` và thêm route `/admin/*` không có auth.

**Đáp án:** Proxy giờ có đường tới management service; nếu route public, người dùng ngoài có thể tới admin. Tách mạng/route và áp dụng identity policy; không coi URL khó đoán là bảo vệ.

### Câu 15 — Bật `restart: unless-stopped` có HA không?

Docker restart proxy container khi process crash. Có thể nói hệ thống đã có high availability?

**Đáp án:** Không. Cùng một Docker host, disk, network và Docker daemon vẫn là single points of failure. Cần backup, monitoring từ ngoài, disaster recovery, và nhiều hosts/load balancing nếu yêu cầu HA thực.

### Câu 16 — CDN gửi forwarded headers

Ứng dụng nhận `X-Forwarded-For` sai hoặc bị spoof qua CDN/LB đứng trước Caddy.

**Đáp án:** Xác định danh sách CIDRs proxy **thực sự đáng tin**, cấu hình `trusted_proxies` và xử lý headers qua mọi hop, đồng thời ngăn CDN cho client quyết định header không kiểm soát. Không tin toàn bộ private networks một cách mặc định.

### Câu 17 — Admin UI local có cần route trên Caddy không?

Trong lab, admin UI nằm ở `ops_net`, Caddy chỉ có `app_net`. Muốn operator truy cập tạm thời, có bắt buộc thêm Caddy route `admin_ui:80` không?

**Đáp án:** Không. Sử dụng `compose.admin-local.yaml` để publish riêng `127.0.0.1:18081` trên host (trong lab), hoặc SSH tunnel khi remote. Không trộn management traffic vào public proxy chỉ để tiện.

### Câu 18 — File source config đã sửa nhưng Caddy không đổi

Caddyfile được mount read-only, `admin off`. Developer sửa file trên host nhưng request vẫn đi theo route cũ.

**Đáp án:** Caddy đang chạy với config đã load; `admin off` làm hot reload qua admin API không còn. Validate file mới rồi recreate proxy bằng `up -d --force-recreate proxy` theo lịch có thể chấp nhận downtime. Đừng gỡ named volume cert.

## 14. Checklist trước khi triển khai hoặc mở điểm quản trị

| Câu hỏi | Tiêu chí đạt |
| --- | --- |
| **Docker context và project đúng?** | Xác định host/daemon thực, name, bộ `-f` và effective config. |
| **Public ports tối thiểu?** | Chỉ reverse proxy có TCP 80/443 khi đủ điều kiện; backend/DB/cache/admin không public. |
| **DNS chính xác?** | Domain thực, A/AAAA, NAT và firewall được kiểm tra từ bên ngoài. |
| **Caddyfile hợp lệ?** | Hostname/site address, route `site:80`, không admin route và `admin off`/API private. |
| **TLS đúng?** | Chứng chỉ tin cậy và hostname hợp lệ, redirect chính xác; không dựa vào `curl -k`. |
| **Cert storage bền vững?** | `/data` writable, named volume persistent, backup/private key protected. |
| **Backend có ready?** | Healthcheck và request thật pass, không chỉ `up -d` exit 0. |
| **Network tách biệt?** | Proxy/site chung `app_net`, admin riêng `ops_net`, không network/route chéo trái phép. |
| **Admin có xác thực?** | App auth/authorization, MFA/SSO/mTLS hoặc VPN/ZTNA/bastion theo policy. |
| **Remote access đúng?** | Host loopback ở daemon host; SSH tunnel/VPN được cấp quyền, không mở all interfaces. |
| **Secrets được quản lý?** | Không nằm trong YAML/Caddyfile/logs/image; file permissions/secret manager rõ. |
| **Images có version?** | Pin release/digest, nguồn registry và rollback artifact được kiểm soát. |
| **Logs và giám sát?** | Proxy/backend/host metrics, TLS renewal alert, external availability check. |
| **Backup và DR?** | Có backup cert/DB/app volumes, thử restore, biết RPO/RTO thực tế. |
| **Thay đổi có thể rollback?** | Đã kiểm tra route/TLS, có lịch, owner và plan khi downtime. |

### 14.1. Kết luận thực hành

Sau khi hoàn thành lab, bạn nên tự kiểm chứng được:

```text
Base:
  Không có published host ports

Local:
  https://localhost:8443/ -> Caddy TLS -> Nginx site
  admin_ui KHÔNG có host port

Local + admin override:
  http://127.0.0.1:18081/ -> admin UI giả lập
  Caddy vẫn không route vào admin

Public (chỉ sau phê duyệt):
  https://<DOMAIN_THAT>/ -> Caddy cert public -> site:80
  admin_ui không public, không có Caddy admin API host port
```

Nếu bất kỳ điều kiện nào sai, điều tra bằng **Docker context → merged Compose config → ports/networks → proxy logs/TLS → backend logs/readiness** trước khi mở thêm host ports hoặc xóa volume. Reverse proxy có TLS tốt không cứu được một đường quản trị bị mở ngoài ý muốn.

## 15. Tài liệu tham khảo

- [Caddy — Automatic HTTPS](https://caddyserver.com/docs/automatic-https) — local/internal CA, public ACME certificates, HTTP redirects, DNS và cổng.
- [Caddy — Reverse proxy quick-start](https://caddyserver.com/docs/quick-starts/reverse-proxy) — cú pháp Caddyfile và HTTPS front end.
- [Caddy — reverse_proxy directive](https://caddyserver.com/docs/caddyfile/directives/reverse_proxy) — upstreams, HTTPS transport, forwarding headers/trusted proxies và routing.
- [Caddy — Caddyfile global options](https://caddyserver.com/docs/caddyfile/options) — `admin off`, `trusted_proxies`, TLS/HTTP options.
- [Caddy — Administration API](https://caddyserver.com/docs/api) — API quản trị mặc định localhost:2019 và phạm vi quyền.
- [Docker Official Image — Caddy](https://hub.docker.com/_/caddy) — image, volume `/data`/`/config` và Caddyfile.
- [Docker Docs — Compose services](https://docs.docker.com/reference/compose-file/services/) — `ports`, `depends_on`, `restart`, `secrets`, `read_only`.
- [Docker Docs — Compose networks](https://docs.docker.com/reference/compose-file/networks/) — top-level networks và isolation.
- [Docker Docs — Networking in Compose](https://docs.docker.com/compose/how-tos/networking/) — service DNS và internal container ports.
- [Docker Docs — Port publishing](https://docs.docker.com/engine/network/port-publishing/) — host bind IP, port exposure và caveat localhost Engine trước 28.0.0.
- [Docker Docs — Merge Compose files](https://docs.docker.com/compose/how-tos/multiple-compose-files/merge/) — override và rủi ro merge `ports`.
- [Docker Docs — Compose profiles](https://docs.docker.com/compose/how-tos/profiles/) — profile điều khiển services, không điều khiển từng field.
- [Docker Docs — Compose volumes](https://docs.docker.com/reference/compose-file/volumes/) — named volumes, dữ liệu bền vững, external volumes.
- [Docker Docs — Use secrets in Compose](https://docs.docker.com/compose/how-tos/use-secrets/) — cấp secrets cho container thay vì nhúng YAML.
- [Docker Docs — Control startup order](https://docs.docker.com/compose/how-tos/startup-order/) — service_started/healthy, giới hạn của depends_on.
- [Docker Docs — docker compose config](https://docs.docker.com/reference/cli/docker/compose/config/) — kiểm tra merged model và nội suy.
- [Docker Docs — docker compose ps](https://docs.docker.com/reference/cli/docker/compose/ps/) — trạng thái containers/host port mappings.
- [Docker Docs — docker compose port](https://docs.docker.com/reference/cli/docker/compose/port/) — kiểm tra host published port.
- [Docker Docs — docker compose down](https://docs.docker.com/reference/cli/docker/compose/down/) — ý nghĩa `down` và tác động xóa volume của `-v`.
- [Docker Docs — Protect the Docker daemon socket](https://docs.docker.com/engine/security/protect-access/) — bảo vệ Docker API/socket trước truy cập trái phép.
- [Let's Encrypt — Challenge types](https://letsencrypt.org/docs/challenge-types/) — HTTP-01, DNS-01, TLS-ALPN-01 và điều kiện cấp chứng chỉ.
