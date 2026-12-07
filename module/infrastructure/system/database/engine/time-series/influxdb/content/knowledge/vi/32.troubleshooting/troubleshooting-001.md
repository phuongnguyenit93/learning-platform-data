# Không kết nối được: URL, cổng, TLS, proxy và trạng thái dịch vụ

> **Chương:** Xử lý sự cố  
> **Học phần:** DATABASE_ENGINE_TIME_SERIES_INFLUXDB  
> **Phạm vi:** Chẩn đoán lỗi kết nối từ ứng dụng, Telegraf, CLI, dashboard hoặc reverse proxy tới InfluxDB. Bài đi theo từng lớp: URL và DNS, bind address và port, Docker/Kubernetes/network, HTTP API path, TLS/certificate, proxy và trạng thái process. Ví dụ phân biệt InfluxDB 1.x, 2.x, 3 Core và 3 Enterprise.

## 1. Phân loại lỗi trước khi thay cấu hình

Thông báo “cannot connect” chưa đủ để kết luận InfluxDB đã dừng. Một request phải đi qua nhiều lớp:

~~~text
Client / Telegraf / CLI
        |
        v
URL + DNS + proxy environment
        |
        v
Network route + firewall + security group
        |
        v
Host port / Docker publish / Kubernetes Service
        |
        v
InfluxDB bind address + HTTP listener
        |
        v
TLS handshake + certificate validation
        |
        v
HTTP route + API version + authentication
        |
        v
InfluxDB process health + storage dependencies
~~~

Hãy xác định request hỏng ở lớp nào trước khi đổi port, tắt TLS hoặc restart server. Một lỗi DNS, port mapping, certificate, API path và token đều có biểu hiện “không kết nối được” ở phía ứng dụng nhưng cách sửa hoàn toàn khác nhau.

Phân biệt ba tình huống:

- **Không mở được TCP connection:** thường là sai host/port, không có listener, bind sai interface, firewall hoặc service chưa chạy.
- **TCP mở nhưng HTTP/TLS thất bại:** thường là sai scheme, TLS handshake, certificate, proxy hoặc HTTP route.
- **HTTP trả response nhưng ứng dụng vẫn báo lỗi:** thường là API path/method, authentication/authorization, request parameters hoặc trạng thái health.

Không coi mọi mã HTTP khác 200 là mất kết nối. Ví dụ `204 No Content` là response thành công phổ biến của endpoint ping và write; `401` chứng minh request đã tới HTTP server nhưng xác thực thất bại.

## 2. Xác định sản phẩm và version trước khi kiểm tra URL

InfluxDB có nhiều thế hệ, khác port, API route, cách xác thực và endpoint health. Không copy URL từ một ứng dụng đang chạy phiên bản khác.

| Sản phẩm | HTTP port mặc định | Endpoint kiểm tra nhanh | Xác thực thường dùng |
| --- | ---: | --- | --- |
| InfluxDB OSS 1.x | 8086 | `GET /ping`, `GET /health` (nếu bản hỗ trợ) | Tắt mặc định; nếu bật thì username/password |
| InfluxDB OSS 2.x | 8086 | `GET /ping`, `GET /health`, `GET /ready` | `Authorization: Token ...` |
| InfluxDB 3 Core | 8181 | `GET /ping`, `GET /health`, `GET /api/v1/health` | `Authorization: Bearer ...` cho endpoint được bảo vệ |
| InfluxDB 3 Enterprise | 8181 | `GET /ping`, `GET /health`, `GET /api/v1/health` | Bearer token; health cần quyền hệ thống phù hợp hoặc admin |

Đối với InfluxDB 1.x/2.x, port mặc định là 8086. InfluxDB 3 Core và Enterprise mặc định bind HTTP API trên `0.0.0.0:8181`. Port thực tế có thể khác nếu cấu hình đã override.

### 2.1. Nhận diện version bằng GET /ping

Trên host chạy server:

~~~bash
# InfluxDB 1.x or 2.x
curl -i --connect-timeout 3 http://127.0.0.1:8086/ping

# InfluxDB 3 Core or Enterprise
curl -i --connect-timeout 3 http://127.0.0.1:8181/ping
~~~

Đọc response headers:

- `X-Influxdb-Version: 1.x...` cùng `X-Influxdb-Build: OSS`: InfluxDB OSS 1.x.
- `X-Influxdb-Version: 2.x...` cùng `X-Influxdb-Build: OSS`: InfluxDB OSS 2.x.
- `X-Influxdb-Version: 3.x...` và `X-Influxdb-Build: Core`: InfluxDB 3 Core.
- `X-Influxdb-Version: 3.x...` và `X-Influxdb-Build: Enterprise`: InfluxDB 3 Enterprise.

InfluxDB 1.x và 2.x thường trả `204 No Content` từ ping. InfluxDB 3 trả thông tin version trong headers và JSON body. Với InfluxDB 3, dùng **GET**, không dùng `curl -I`/HEAD: HEAD `/ping` trả `404 Not Found`.

`/ping` là cách nhận diện nhanh, không phải bằng chứng mọi API route, token hoặc storage đều hoạt động. Sau khi biết version, kiểm tra health và thử đúng API path của workload.

### 2.2. URL phải có đủ scheme, host và port

Ví dụ:

~~~text
http://localhost:8086
https://influx.example.internal:8086
http://influxdb3:8181
https://metrics.example.com
~~~

Kiểm tra từng thành phần:

- Scheme `http://` hay `https://` phải khớp listener thực tế.
- Host phải phân giải tới đúng server, service hoặc load balancer.
- Port phải là port client nhìn thấy, không nhất thiết giống port container.
- Path API phải đúng thế hệ và không bị proxy rewrite.
- Không thêm dấu `/` hoặc base path tùy ý nếu client/plugin đã tự nối endpoint.

Trong cấu hình Telegraf, client library hoặc ứng dụng, trường URL thường là base URL; plugin tự nối path `/write`, `/api/v2/write` hoặc route tương ứng. Nếu điền sẵn cả endpoint vào một trường chỉ nhận base URL, ứng dụng có thể tạo URL lặp path.

## 3. Kiểm tra API path theo thế hệ InfluxDB

Kết nối TCP thành công nhưng gọi nhầm API path vẫn tạo lỗi. Bảng dưới đây là các route phổ biến cho HTTP API; không phải mọi route tương thích đều có cùng tính năng ở mọi bản.

| Nhu cầu | InfluxDB 1.x | InfluxDB 2.x | InfluxDB 3 Core/Enterprise |
| --- | --- | --- | --- |
| Ping/version | `/ping` | `/ping` | `/ping` |
| Health | `/health` ở các bản hỗ trợ | `/health`, `/ready` | `/health`, `/api/v1/health` |
| Write line protocol | `POST /write?db=...` | `POST /api/v2/write?org=...&bucket=...` | `POST /api/v3/write_lp?db=...`; có route tương thích `/write` và `/api/v2/write` |
| Query | `GET/POST /query` (InfluxQL) | `POST /api/v2/query` (Flux); `/query` cho InfluxQL tương thích v1 | `GET/POST /api/v3/query_sql`, `/api/v3/query_influxql`; có `/query` tương thích v1 |
| UI | UI theo bản cài | UI tại root server | API tại root; Explorer tích hợp tùy edition/version/mode |

### 3.1. Ví dụ nhận diện lỗi API path

Nếu server 2.x nhận request tới `/api/v3/write_lp`, route có thể không tồn tại. Nếu server 3.x nhận request tới `/api/v2/write`, route tương thích có thể dùng được, nhưng request vẫn phải có đúng query parameters và auth scheme. HTTP `404` có thể là path sai hoặc route không có trong edition/version đó; không giải quyết bằng cách đổi firewall.

InfluxDB 3 Core/Enterprise dùng `/api/v3/write_lp` cho workload mới; `/write` và `/api/v2/write` dành cho workload tương thích v1/v2. Chọn endpoint theo client/plugin thay vì chỉ dựa vào việc server có thể nhận route cũ.

### 3.2. Smoke test không ghi dữ liệu

Thử ping trước:

~~~bash
curl -i --connect-timeout 3 --max-time 10 \
  http://127.0.0.1:8181/ping
~~~

Sau đó thử health với token phù hợp:

~~~bash
curl -i --connect-timeout 3 --max-time 10 \
  http://127.0.0.1:8181/health \
  --header "Authorization: Bearer $INFLUX_TOKEN"
~~~

Không dùng write endpoint để kiểm tra kết nối nếu chưa xác định database/bucket, token và dữ liệu thử. Ping không làm thay đổi dữ liệu.

## 4. Chẩn đoán DNS và network route

### 4.1. Kiểm tra DNS

Trên Linux:

~~~bash
getent hosts influx.example.internal
nslookup influx.example.internal
dig +short influx.example.internal
~~~

Trên Windows PowerShell:

~~~powershell
Resolve-DnsName influx.example.internal
~~~

Nếu DNS trả IP không đúng, kiểm tra record, search domain, split-horizon DNS, VPN và cache resolver. Nếu hostname nội bộ chỉ phân giải khi kết nối VPN, client chạy ngoài VPN sẽ không truy cập được dù InfluxDB vẫn khỏe.

### 4.2. Kiểm tra TCP port

Trên Linux:

~~~bash
nc -vz influx.example.internal 8086
nc -vz influx3.example.internal 8181
~~~

Trên Windows:

~~~powershell
Test-NetConnection influx.example.internal -Port 8086
Test-NetConnection influx3.example.internal -Port 8181
~~~

`TcpTestSucceeded: True` hoặc kết quả `succeeded` chỉ chứng minh TCP handshake tới endpoint. Nó không xác nhận TLS, HTTP route, token hay database đã sẵn sàng.

### 4.3. Kiểm tra route và firewall

Nếu localhost kết nối được nhưng client từ máy khác timeout, kiểm tra:

1. Host firewall trên server.
2. Cloud security group/network ACL.
3. VPN route và subnet route.
4. Kubernetes NetworkPolicy.
5. Firewall giữa proxy/load balancer và InfluxDB.
6. Port publish của Docker hoặc port mapping của Kubernetes Service.

Không mở cổng InfluxDB ra Internet chỉ để thử. Dùng mạng quản trị hoặc loopback port-forward; chỉ mở cho source CIDR cần thiết sau khi xác nhận TLS và authentication.

## 5. Kiểm tra listener và bind address

### 5.1. Listener trên Linux

~~~bash
sudo ss -lntp | grep -E ':(8086|8181)\b'
sudo lsof -nP -iTCP:8086 -sTCP:LISTEN
sudo lsof -nP -iTCP:8181 -sTCP:LISTEN
~~~

Diễn giải:

- `127.0.0.1:8086` chỉ nhận kết nối loopback. Client ở máy khác hoặc container khác không thể kết nối trực tiếp tới listener đó.
- `0.0.0.0:8086` lắng nghe trên mọi IPv4 interface; firewall vẫn có thể chặn.
- `:::8086` thường là IPv6 wildcard; khả năng nhận IPv4 phụ thuộc OS/socket setting.
- Không có listener: service chưa chạy, start thất bại, HTTP endpoint bị disable hoặc port đã cấu hình khác.

### 5.2. InfluxDB 1.x

HTTP bind address nằm trong section `[http]`, key `bind-address`; default là `:8086`. Environment variable tương ứng là `INFLUXDB_HTTP_BIND_ADDRESS`.

~~~toml
[http]
  bind-address = ":8086"
  enabled = true
~~~

Nếu bind `127.0.0.1:8086`, chỉ client cùng host truy cập được. Nếu muốn client từ network khác kết nối, bind vào interface phù hợp hoặc wildcard, rồi giới hạn nguồn bằng firewall.

### 5.3. InfluxDB 2.x

Default `http-bind-address` là `:8086`. Có thể override bằng CLI:

~~~bash
influxd --http-bind-address=:8086
~~~

Environment variable là `INFLUXD_HTTP_BIND_ADDRESS`. Nếu đổi port, cập nhật cả client URL, container mapping, Service, probe và proxy upstream.

### 5.4. InfluxDB 3 Core và Enterprise

Default `--http-bind` là `0.0.0.0:8181`; environment variable là `INFLUXDB3_HTTP_BIND_ADDR`. Ví dụ bind loopback trên host:

~~~bash
influxdb3 serve \
  --node-id=node0 \
  --http-bind=127.0.0.1:8181
~~~

Với Docker, server thường phải bind `0.0.0.0:8181` bên trong container; giới hạn host exposure bằng port publishing:

~~~bash
docker run -d \
  --name influxdb3 \
  --publish 127.0.0.1:8181:8181 \
  influxdb:3.12.3-core
~~~

Trong ví dụ, `127.0.0.1:8181` là host port chỉ truy cập từ host; `8181` phía sau là container port. Docker image khai báo port nhưng không tự publish ra host. Nếu client ở máy khác cần truy cập, phải cấu hình publish/firewall/proxy có chủ đích sau khi đã tạo admin token.

## 6. Docker và Kubernetes: port trong container khác port bên ngoài

### 6.1. Docker port mapping

Kiểm tra:

~~~bash
docker ps --format "table {{.Names}}\t{{.Ports}}"
docker port influxdb3
docker inspect influxdb3 --format '{{json .NetworkSettings.Ports}}'
docker logs --tail 100 influxdb3
~~~

Các trường hợp hay gặp:

| Cấu hình | Hành vi |
| --- | --- |
| Không có `-p`/`--publish` | Host không có port mapping; container khác cùng Docker network vẫn có thể truy cập container port |
| `127.0.0.1:8181:8181` | Chỉ host loopback truy cập được |
| `8181:8181` | Host port 8181 publish trên các interface theo cấu hình Docker |
| `8282:8181` | Client từ host dùng port 8282; trong container vẫn là 8181 |

Không đổi `--http-bind` trong container chỉ để đổi host port. Thường chỉ cần đổi port bên trái của mapping và cập nhật client URL.

Nếu client cũng ở Docker network, dùng DNS/service name của container và **container port**, ví dụ `http://influxdb3:8181`; không dùng host `localhost`, vì localhost trong container là chính container client.

### 6.2. Kubernetes Service và EndpointSlice

Kiểm tra pod, service và endpoint:

~~~bash
kubectl get pods -o wide
kubectl get svc
kubectl get endpoints
kubectl get endpointslices
kubectl describe svc influxdb
kubectl describe pod influxdb-0
~~~

Đối chiếu ba port:

- `containerPort`: cổng process nghe trong container; khai báo này tự nó không mở port.
- `Service.port`: cổng client gọi qua Service.
- `Service.targetPort`: cổng Service forward vào container.

Ví dụ Service cho InfluxDB 3:

~~~yaml
apiVersion: v1
kind: Service
metadata:
  name: influxdb3
spec:
  selector:
    app: influxdb3
  ports:
    - name: http
      port: 8181
      targetPort: 8181
      protocol: TCP
~~~

Nếu Service không có EndpointSlice/endpoint phù hợp, kiểm tra selector label, pod readiness và port name/number. Nếu endpoint có nhưng timeout, kiểm tra NetworkPolicy, CNI, node firewall và route.

Test trực tiếp qua port-forward để tách lỗi Service/Ingress khỏi lỗi process:

~~~bash
kubectl port-forward svc/influxdb3 18181:8181
~~~

Ở terminal khác:

~~~bash
curl -i http://127.0.0.1:18181/ping
~~~

Nếu port-forward hoạt động nhưng URL Ingress không hoạt động, điều tra ingress controller, TLS termination, host rule và path rewrite.

## 7. TLS: phân biệt sai scheme, handshake và certificate

### 7.1. Sai HTTP/HTTPS

Nếu server yêu cầu HTTPS nhưng client gọi `http://`, server có thể đóng connection hoặc trả lỗi protocol. Nếu server chỉ phục vụ HTTP mà client gọi `https://`, TLS handshake sẽ thất bại trước khi có HTTP response.

Thử từng scheme theo cấu hình đã biết:

~~~bash
curl -v --connect-timeout 3 http://influx.example.internal:8086/ping
curl -v --connect-timeout 3 https://influx.example.internal:8086/ping
~~~

Không bật cả hai giao thức một cách ngẫu nhiên. Xác nhận cấu hình server hoặc proxy đang terminate TLS ở đâu.

### 7.2. Kiểm tra certificate, SNI và hostname

~~~bash
openssl s_client \
  -connect influx.example.internal:8181 \
  -servername influx.example.internal \
  -showcerts \
  -verify_return_error
~~~

Kiểm tra:

- Certificate chưa hết hạn và đã được gia hạn.
- SAN chứa hostname client dùng; không chỉ dựa vào Common Name cũ.
- Certificate chain có intermediate CA đầy đủ.
- Client trust store có CA ký certificate.
- SNI đúng hostname; kết nối bằng IP có thể khiến proxy/server trả certificate khác.
- Certificate và private key khớp nhau, process có quyền đọc.
- Đồng hồ client/server không lệch lớn gây lỗi validity period.

Nếu dùng CA nội bộ:

~~~bash
curl --cacert /etc/ssl/certs/internal-ca.pem \
  -i https://influx.example.internal:8181/ping
~~~

`curl -k`/`--insecure` chỉ dùng trong một phép thử cô lập để phân biệt lỗi trust chain với lỗi route. Không để tùy chọn này trong Telegraf, SDK, production job hoặc hướng dẫn vận hành thường lệ; nó tắt xác minh danh tính server.

### 7.3. Cấu hình TLS theo thế hệ

| Phiên bản | Cấu hình server thường dùng |
| --- | --- |
| InfluxDB 1.x | `[http] https-enabled = true`, `https-certificate`, `https-private-key` |
| InfluxDB 2.x | `--tls-cert` và `--tls-key`; environment variables `INFLUXD_TLS_CERT`, `INFLUXD_TLS_KEY` |
| InfluxDB 3 Core/Enterprise | `--tls-cert` và `--tls-key`; environment variables `INFLUXDB3_TLS_CERT`, `INFLUXDB3_TLS_KEY` |

InfluxDB 1.x ví dụ:

~~~toml
[http]
  https-enabled = true
  https-certificate = "/etc/ssl/influxdb.crt"
  https-private-key = "/etc/ssl/influxdb.key"
~~~

InfluxDB 2.x hoặc 3.x ví dụ:

~~~bash
# InfluxDB 2.x
influxd \
  --tls-cert=/etc/ssl/influxdb.crt \
  --tls-key=/etc/ssl/influxdb.key

# InfluxDB 3 Core/Enterprise
influxdb3 serve \
  --tls-cert=/etc/ssl/influxdb.crt \
  --tls-key=/etc/ssl/influxdb.key
~~~

Sau khi thay cert/key, restart service theo quy trình của phiên bản và kiểm tra log load certificate. Đừng nhầm TLS giữa client và server với TLS giữa các node Enterprise hoặc TLS từ InfluxDB tới object store; chúng là các kết nối riêng.

### 7.4. Lỗi thường gặp khi TLS

| Thông báo | Nguyên nhân có thể | Hướng xử lý |
| --- | --- | --- |
| `certificate signed by unknown authority` | Client không trust CA | Cài CA chain hoặc chỉ định `--cacert` |
| `certificate is valid for ..., not ...` | Hostname không khớp SAN | Dùng hostname đúng hoặc cấp lại cert |
| `certificate has expired` | Cert hết hạn hoặc clock sai | Gia hạn cert, kiểm tra NTP |
| `wrong version number` | Gọi HTTPS tới HTTP listener hoặc proxy sai protocol | Xác nhận scheme và upstream protocol |
| `remote error: tls: handshake failure` | Cipher/protocol/client cert/SNI không tương thích | Kiểm tra TLS version, SNI, mTLS và server log |
| `permission denied` khi load key | Process không đọc được private key | Sửa owner/mode/secret mount cho service user |

Không khắc phục lỗi certificate bằng cách vô hiệu hóa TLS verification lâu dài.

## 8. Reverse proxy, ingress và proxy môi trường

### 8.1. Xác định nơi terminate TLS

Một request có thể đi theo một trong hai mô hình:

~~~text
Client --HTTPS--> Nginx/Ingress --HTTP--> InfluxDB

Client --HTTPS--> Nginx/Ingress --HTTPS--> InfluxDB
~~~

Trong mô hình đầu, certificate công khai nằm ở proxy; InfluxDB có thể chỉ nghe HTTP trong mạng riêng. Trong mô hình thứ hai, proxy cũng phải trust certificate của upstream InfluxDB và cấu hình SNI/CA phù hợp.

Tránh terminate TLS ở nhiều tầng mà không xác định rõ scheme của từng hop. Nếu proxy forward HTTP nhưng upstream chỉ nghe HTTPS, proxy thường ghi `502 Bad Gateway` và log có lỗi protocol.

### 8.2. Nginx reverse proxy ví dụ

Ví dụ dùng hostname riêng và giữ nguyên path API:

~~~nginx
upstream influxdb_backend {
    server 127.0.0.1:8181;
    keepalive 16;
}

server {
    listen 443 ssl;
    server_name influx.example.internal;

    ssl_certificate     /etc/nginx/tls/influx.crt;
    ssl_certificate_key /etc/nginx/tls/influx.key;

    client_max_body_size 10m;

    location / {
        proxy_pass http://influxdb_backend;
        proxy_http_version 1.1;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_connect_timeout 5s;
        proxy_read_timeout 300s;
        proxy_send_timeout 300s;
    }
}
~~~

Đây là cấu hình minh họa cho InfluxDB 3 HTTP API nghe HTTP trên loopback. Điều chỉnh upstream, TLS, request size và timeout theo server version, workload và chính sách bảo mật. InfluxDB 3 có `--max-http-request-size` mặc định 10mb trong tài liệu cấu hình hiện hành; giới hạn proxy nên tương thích với giới hạn server và batch size của client.

Các điểm cần kiểm tra:

- `proxy_pass` không vô tình thêm/bỏ path prefix.
- Host header và scheme được forward đúng.
- Proxy không bỏ `Authorization` header.
- Body write không vượt `client_max_body_size` hoặc request-size limit của InfluxDB.
- `proxy_read_timeout` đủ cho query dài/streaming; timeout quá thấp có thể cắt response trong khi server vẫn chạy.
- Proxy upstream trỏ đúng HTTP hay HTTPS và đúng port.
- Access/error logs ghi nhận status từ client và lỗi kết nối upstream.

Ưu tiên hostname riêng với API ở root path. Nếu đặt InfluxDB dưới URL prefix như `/influx/`, phải xác minh mọi client, UI và API path hỗ trợ prefix đó; rewrite sai dễ tạo `404` dù upstream khỏe.

### 8.3. Proxy variables phía client

Các biến `HTTP_PROXY`, `HTTPS_PROXY` và `NO_PROXY` có thể khiến request đi qua proxy ngoài dự kiến. Kiểm tra:

~~~bash
env | grep -iE '^(http|https|no)_proxy='
~~~

Nếu gọi service nội bộ, đưa hostname/IP/domain suffix phù hợp vào `NO_PROXY` theo chuẩn runtime. Ví dụ:

~~~bash
export NO_PROXY="localhost,127.0.0.1,.svc,.cluster.local,influxdb"
~~~

Tên biến có thể phân biệt chữ hoa/chữ thường tùy runtime. Không đưa token vào URL proxy hoặc command line có thể bị ghi lại.

### 8.4. Phân biệt lỗi proxy

| HTTP response | Dấu hiệu thường gặp |
| --- | --- |
| 301/302 | Redirect scheme, hostname hoặc path; kiểm tra `Location` |
| 400 | Proxy/server từ chối request syntax, header hoặc body |
| 401/403 | Token bị thiếu, sai hoặc bị proxy loại bỏ; cũng có thể là quyền endpoint |
| 404 | Path rewrite sai hoặc upstream không có route |
| 413 | Request body vượt giới hạn proxy hoặc server |
| 502 | Proxy không mở được kết nối upstream, upstream reset hoặc protocol mismatch |
| 503 | Upstream chưa có healthy endpoint hoặc service đang unavailable |
| 504 | Proxy timeout khi chờ upstream |

Xem cả access log và error log của proxy. Nếu proxy trả 502 nhưng `curl` từ proxy host tới upstream cũng thất bại, xử lý network/listener ở upstream trước.

## 9. Trạng thái service và process

### 9.1. systemd trên Linux

~~~bash
sudo systemctl status influxdb
sudo journalctl -u influxdb -n 200 --no-pager
sudo systemctl status influxdb3-core
sudo journalctl -u influxdb3-core -n 200 --no-pager
~~~

Tên unit tùy package/edition. Chỉ dùng tên unit thực tế trên host. Kiểm tra:

- Process có đang active/running không?
- Có restart loop, exit code hoặc lỗi parse config không?
- Cổng có bind thành công hay báo address already in use?
- Certificate/key có đọc được không?
- Data directory, WAL hoặc object store có lỗi permission/network không?
- Token/config có được load như mong đợi không?

Không restart liên tục khi chưa đọc log. Restart loop có thể làm mất bằng chứng lỗi ban đầu hoặc kéo dài recovery.

### 9.2. Docker

~~~bash
docker ps -a
docker inspect influxdb3 --format '{{.State.Status}} {{.State.ExitCode}} {{.State.Error}}'
docker logs --since 15m --tail 200 influxdb3
docker port influxdb3
~~~

`Exited` hoặc `Restarting` là tình trạng process/container, không phải lỗi DNS. Xem exit code, log startup, volume permissions, env vars và port mapping trước khi recreate.

### 9.3. Kubernetes

~~~bash
kubectl get pods -o wide
kubectl describe pod influxdb-0
kubectl logs influxdb-0 --all-containers --tail=200
kubectl logs influxdb-0 --previous --tail=200
kubectl get events --sort-by=.lastTimestamp
~~~

Kiểm tra `CrashLoopBackOff`, `ImagePullBackOff`, `Pending`, failed mount, readiness/liveness probe và OOMKilled. Nếu container restart do probe timeout, xem probe path/port và startup time; không tăng timeout một cách mù quáng nếu process thực sự lỗi.

### 9.4. Readiness khác với TCP liveness

TCP port mở chỉ chứng minh listener nhận kết nối. Readiness/health còn phản ánh server đã sẵn sàng xử lý request. Chọn probe theo phiên bản:

| Phiên bản | Liveness/version check | Health/readiness |
| --- | --- | --- |
| 1.x | `GET /ping` | `GET /health` nếu bản hỗ trợ |
| 2.x | `GET /ping` | `GET /health`, `GET /ready` |
| 3 Core/Enterprise | `GET /ping` | `GET /health` hoặc `/api/v1/health` |

Với InfluxDB 3 Core/Enterprise, health endpoint yêu cầu authentication theo cấu hình mặc định hiện hành. Enterprise health yêu cầu token có quyền `system:health:read` hoặc admin; token chỉ có quyền đọc database có thể nhận `403`. Không coi `401`/`403` từ health là server đã chết.

Không dùng HEAD `/ping` cho InfluxDB 3; dùng GET. Với InfluxDB 3 Cloud, `/health` không được hỗ trợ; dùng `/ping` theo tài liệu Cloud.

## 10. Đọc mã HTTP và thông báo lỗi

| Kết quả | Diễn giải | Việc cần làm tiếp |
| --- | --- | --- |
| DNS lookup failed | Không phân giải hostname | Kiểm tra DNS, VPN, resolver và hostname |
| Connection refused | Host reachable nhưng không có listener tại port đó hoặc port bị reject | Kiểm tra process, bind address, port mapping |
| Connection timed out | Không nhận được TCP response | Kiểm tra firewall, route, SG, NetworkPolicy và endpoint |
| TLS handshake error | TCP có thể đã mở nhưng TLS không thương lượng được | Kiểm tra scheme, cert/key, SNI, protocol và proxy hop |
| HTTP 200 | Request được xử lý; vẫn cần xem body nếu là health/query | Xác nhận đúng endpoint và kết quả |
| HTTP 204 | Thành công không có response body, thường gặp ở ping/write | Không chờ JSON body |
| HTTP 301/302 | Redirect | Kiểm tra `Location`, HTTPS redirect và proxy prefix |
| HTTP 400 | Request sai cú pháp/tham số/body | Kiểm tra endpoint, query params, content type và payload |
| HTTP 401 | Thiếu hoặc sai credential | Kiểm tra auth scheme, token, Basic Auth và header forwarding |
| HTTP 403 | Đã xác thực nhưng không đủ quyền hoặc endpoint yêu cầu scope riêng | Kiểm tra permission/token scope |
| HTTP 404 | Path, resource hoặc route không tồn tại | Kiểm tra API version, method, database/bucket và proxy rewrite |
| HTTP 405 | HTTP method không được route hỗ trợ | Kiểm tra GET/POST/HEAD theo endpoint |
| HTTP 413 | Request body quá lớn | Giảm batch hoặc tăng giới hạn proxy/server có kiểm soát |
| HTTP 429 | Rate/quota hoặc admission limit | Kiểm tra giới hạn, retry/backoff và tải |
| HTTP 500/503 | Lỗi nội bộ hoặc dịch vụ chưa sẵn sàng | Đọc server log và dependency health |
| HTTP 502/504 | Proxy không kết nối được hoặc chờ upstream quá lâu | Test upstream trực tiếp từ proxy host |

### 10.1. Phân biệt 401 và 403

- **401 Unauthorized:** token/password không được cung cấp, sai, hết hiệu lực hoặc auth scheme không đúng.
- **403 Forbidden:** credential được nhận nhưng không có quyền thực hiện hành động hoặc đọc health resource.

Không đổi token thành admin ngay khi gặp 403. Xác định endpoint, action và quyền tối thiểu cần thiết. InfluxDB 1.x có thể dùng Basic Auth khi `auth-enabled = true`; v2 dùng `Authorization: Token`; v3 dùng `Authorization: Bearer`.

### 10.2. Tránh HEAD thay cho GET

Một số load balancer, probe và công cụ kiểm tra mặc định gửi HEAD. InfluxDB 3 `/ping` yêu cầu GET; HEAD trả 404. Nếu log cho thấy HEAD `/ping` thất bại nhưng GET `/ping` thành công, sửa method của probe thay vì đổi route.

## 11. Quy trình chẩn đoán từ ngoài vào trong

Thực hiện theo thứ tự để thu hẹp phạm vi:

1. **Ghi URL thực tế:** scheme, hostname, port, path, query parameters và nơi cấu hình URL (Telegraf, SDK, dashboard, proxy).
2. **Xác định product/version:** dùng `GET /ping` và headers; ghi nhận port/API/auth scheme.
3. **Test ngay trên server:** `curl` vào loopback và đúng port. Nếu thất bại, kiểm tra service/log/listener.
4. **Test TCP từ client:** DNS lookup và `nc`/`Test-NetConnection`. Nếu localhost được nhưng client không được, kiểm tra route/firewall/bind.
5. **Test từ container hoặc pod client:** dùng service DNS và container/service port; không dùng localhost sai namespace.
6. **Test qua proxy:** so sánh request trực tiếp upstream với request qua public hostname. Kiểm tra status, `Location`, access/error log.
7. **Test TLS:** kiểm tra certificate chain, SAN, expiry, SNI và CA trust. Dùng `--cacert`; chỉ dùng `-k` để chẩn đoán tạm thời.
8. **Test HTTP route:** gọi ping/health trước, sau đó đúng API path và method của version.
9. **Test auth:** kiểm tra scheme và quyền của token. Tránh ghi token vào log hoặc URL.
10. **Đọc trạng thái process:** systemd, Docker hoặc Kubernetes logs; kiểm tra restart loop, OOM, config parse và storage dependency.
11. **Sửa một nguyên nhân mỗi lần:** ghi lại thay đổi và kiểm tra lại từ client tới endpoint.
12. **Xác nhận phục hồi:** ping, health/readiness, query thử có quyền đọc và write thử có kiểm soát nếu được phép.

## 12. Các ví dụ kiểm tra đầu-cuối

### 12.1. InfluxDB 1.x OSS trên host

~~~bash
# Confirm listener and product
sudo ss -lntp | grep ':8086'
curl -i http://127.0.0.1:8086/ping

# Check health where supported
curl -i http://127.0.0.1:8086/health

# Check v1 query route (replace database name)
curl -G 'http://127.0.0.1:8086/query' \
  --data-urlencode 'db=telemetry' \
  --data-urlencode 'q=SHOW MEASUREMENTS'
~~~

Nếu auth được bật, cung cấp credential qua cơ chế an toàn của client. Tránh truyền password trong query string vì URL có thể xuất hiện trong access log, shell history hoặc telemetry.

### 12.2. InfluxDB 2.x OSS

~~~bash
curl -i http://127.0.0.1:8086/ping
curl -i http://127.0.0.1:8086/health
curl -i http://127.0.0.1:8086/ready
~~~

Test một write chỉ khi đã xác định đúng org, bucket và token:

~~~bash
curl --request POST \
  "http://127.0.0.1:8086/api/v2/write?org=$INFLUX_ORG&bucket=$INFLUX_BUCKET&precision=s" \
  --header "Authorization: Token $INFLUX_TOKEN" \
  --header "Content-Type: text/plain; charset=utf-8" \
  --data-binary 'connectivity_probe,source=runbook value=1'
~~~

Response `204 No Content` là write thành công. Nếu nhận 401, kiểm tra token; nếu 404, kiểm tra bucket/resource và route; nếu 400, đọc error body và kiểm tra line protocol/parameters.

### 12.3. InfluxDB 3 Core hoặc Enterprise

~~~bash
# Version detection: use GET, not HEAD
curl -i http://127.0.0.1:8181/ping

# Health requires a token with the appropriate system permission
curl -i http://127.0.0.1:8181/health \
  --header "Authorization: Bearer $INFLUX_TOKEN"
~~~

Test v3 write endpoint:

~~~bash
curl --request POST \
  "http://127.0.0.1:8181/api/v3/write_lp?db=telemetry&precision=auto" \
  --header "Authorization: Bearer $INFLUX_TOKEN" \
  --header "Content-Type: text/plain; charset=utf-8" \
  --data-binary 'connectivity_probe,source=runbook value=1'
~~~

Nếu ứng dụng cũ dùng v1/v2 API, kiểm tra route tương thích tương ứng và bảo đảm request vẫn dùng đúng auth, database/bucket và precision.

### 12.4. Kiểm tra TLS endpoint

~~~bash
openssl s_client \
  -connect influx.example.internal:8181 \
  -servername influx.example.internal \
  -verify_return_error \
  -CAfile /etc/ssl/certs/internal-ca.pem

curl --cacert /etc/ssl/certs/internal-ca.pem \
  -i https://influx.example.internal:8181/ping
~~~

Nếu openssl verify thất bại, xử lý chain/SAN/expiry trước khi kiểm tra token. Nếu TLS thành công nhưng HTTP 401/403, chuyển sang xác minh authentication/authorization.

## 13. Những sai lầm làm sự cố kéo dài

- Đổi cổng server nhưng quên cập nhật Docker publish, Service targetPort, proxy upstream và client URL.
- Dùng `localhost` từ một container/pod để gọi server nằm ở container/pod khác.
- Cho rằng `EXPOSE` trong Docker image tương đương `--publish`.
- Dùng `http://` với TLS listener hoặc `https://` với HTTP listener.
- Dùng `HEAD /ping` cho InfluxDB 3.
- Gọi API v2 của InfluxDB 2 vào InfluxDB 1.x mà không có compatibility layer, hoặc gọi nhầm route v3.
- Dùng token v2 với scheme `Bearer` hoặc token v3 với scheme `Token`.
- Bỏ `Authorization` header khi cấu hình proxy.
- Dùng certificate chỉ có CN nhưng SAN không chứa hostname client gọi.
- Tắt certificate verification bằng `-k` trong production.
- Rewrite path prefix khiến `/api/v2/write` hoặc `/api/v3/write_lp` thành route khác.
- Restart server trước khi kiểm tra log, port listener, storage/object-store error và probe.
- Dùng health endpoint có auth nhưng không cấp token phù hợp cho probe rồi kết luận process chết.
- Mở port công khai trước khi tạo token/admin credential cho InfluxDB 3.

## 14. Bài lab: khoanh vùng lỗi kết nối

Lab dùng InfluxDB 3 Core trong Docker trên máy thử nghiệm. Không thay đổi firewall production hoặc tắt TLS của hệ thống đang vận hành.

### Bước 1 — Khởi động server

Chạy InfluxDB 3 Core với HTTP port 8181, tạo admin token và giữ container port mapping ở loopback.

### Bước 2 — Xác nhận version và ping

~~~bash
curl -i http://127.0.0.1:8181/ping
~~~

Ghi response code, `x-influxdb-version` và `x-influxdb-build`.

### Bước 3 — Mô phỏng sai port

Gọi `127.0.0.1:8086` rồi so sánh với `127.0.0.1:8181`. Ghi nhận khác biệt giữa connection refused và HTTP response.

### Bước 4 — Mô phỏng port không publish

Tạo container lab không có `--publish`; kiểm tra từ host và từ container cùng Docker network. Ghi lại vì sao service có thể hoạt động nội bộ nhưng không có host port.

### Bước 5 — Mô phỏng sai API method/path

Gọi HEAD `/ping`, sau đó GET `/ping`. So sánh response và giải thích tại sao probe phải dùng GET cho InfluxDB 3.

### Bước 6 — Mô phỏng authentication

Gọi `/health` không có token, token sai và token có quyền health. Ghi response code; không lưu token thật trong báo cáo.

### Bước 7 — Kiểm tra TLS

Trong môi trường lab, đặt reverse proxy terminate TLS với certificate test. Kiểm tra bằng openssl/curl với CA file; thử hostname không khớp để quan sát lỗi SAN.

### Bước 8 — Kiểm tra proxy

Gọi trực tiếp upstream rồi gọi qua proxy. Kiểm tra Host, X-Forwarded-Proto, Authorization, status code và access/error logs.

### Bước 9 — Kiểm tra trạng thái process

Dừng container và quan sát ping/TCP fail; start lại rồi kiểm tra log và ping. Không dùng kill -9.

### Bước 10 — Báo cáo

Lập bảng triệu chứng, lớp gây lỗi, bằng chứng, cách khắc phục và kết quả sau khi sửa. Phải phân biệt rõ lỗi DNS, TCP, TLS, HTTP route, auth và process health.

## 15. Checklist xử lý sự cố production

- [ ] Ghi lại URL đầy đủ và nơi cấu hình URL.
- [ ] Xác định chính xác InfluxDB product/version qua GET `/ping`.
- [ ] Dùng đúng default/custom port: 8086 cho v1/v2, 8181 cho v3 nếu chưa override.
- [ ] Kiểm tra DNS, route, VPN, firewall, security group và NetworkPolicy.
- [ ] Xác nhận listener bind đúng interface và port.
- [ ] Xác nhận Docker port publish hoặc Kubernetes Service/EndpointSlice/targetPort.
- [ ] Dùng đúng API path, HTTP method và auth scheme theo version.
- [ ] Kiểm tra TLS scheme, SAN, CA chain, expiry, SNI, certificate/key permissions.
- [ ] Xác định nơi terminate TLS và protocol giữa proxy với upstream.
- [ ] Kiểm tra proxy path rewrite, Host, X-Forwarded-Proto, Authorization và body/timeouts.
- [ ] Kiểm tra HTTP_PROXY/HTTPS_PROXY/NO_PROXY của client.
- [ ] Đọc systemd/Docker/Kubernetes logs và trạng thái process.
- [ ] Phân biệt liveness, readiness và health endpoint có authentication.
- [ ] Không dùng HEAD `/ping` cho InfluxDB 3.
- [ ] Không để `curl -k`, `without-auth` hoặc credential trong URL thành cấu hình production.
- [ ] Sau khi sửa, xác minh ping, health, query và write thử theo quyền được cấp.

## 16. Tài liệu chính thức để kiểm chứng

1. [Identify your InfluxDB version](https://docs.influxdata.com/platform/identify-version/): default ports và nhận diện qua GET /ping response headers.
2. [InfluxDB 1 OSS — HTTP API](https://docs.influxdata.com/influxdb/v1/api/): route query/write, authentication và system information.
3. [InfluxDB 1 OSS — Configure InfluxDB](https://docs.influxdata.com/influxdb/v1/administration/config/): HTTP bind address và HTTPS settings.
4. [InfluxDB 1 OSS — Enable HTTPS](https://docs.influxdata.com/influxdb/v1/administration/https_setup/): certificate, private key và kiểm tra HTTPS.
5. [InfluxDB 2 OSS — Install](https://docs.influxdata.com/influxdb/v2/install/): default HTTP bind address :8086.
6. [InfluxDB 2 OSS — System information endpoints](https://docs.influxdata.com/influxdb/v2/api/system-information-endpoints/): ping, health và ready.
7. [InfluxDB 2 OSS — Enable TLS](https://docs.influxdata.com/influxdb/v2/admin/security/enable-tls/): TLS certificate/key và kiểm tra handshake.
8. [InfluxDB 2 OSS — Quick start API](https://docs.influxdata.com/influxdb/v2/api/quick-start/): health, v2 write và Flux query endpoint.
9. [InfluxDB 3 Core — Set up InfluxDB](https://docs.influxdata.com/influxdb3/core/get-started/setup/): HTTP bind 0.0.0.0:8181 và Docker port publishing.
10. [InfluxDB 3 Core — Configuration options](https://docs.influxdata.com/influxdb3/core/reference/config-options/): http-bind, tls-cert, tls-key và request size.
11. [InfluxDB 3 Core — Server information](https://docs.influxdata.com/influxdb3/core/api/server-information/): health, ping, authentication và response status.
12. [InfluxDB 3 Core — Write data](https://docs.influxdata.com/influxdb3/core/api/write-data/): v1/v2/v3 write endpoint compatibility.
13. [InfluxDB 3 Enterprise — Server information](https://docs.influxdata.com/influxdb3/enterprise/api/server-information/): health permissions và ping.
14. [InfluxDB 3 Enterprise — Configuration options](https://docs.influxdata.com/influxdb3/enterprise/reference/config-options/): HTTP bind và TLS options.

**Ghi nhớ:** Đi từ ngoài vào trong: URL/DNS, TCP/port, bind và mapping, TLS, proxy, HTTP route/auth, rồi mới tới health của process. Xác định version bằng GET /ping, dùng đúng cổng và API path, kiểm tra certificate bằng CA/SAN/SNI, và so sánh truy cập trực tiếp với truy cập qua proxy. Một HTTP 401/403/404 vẫn là bằng chứng đã tới được một HTTP server; hãy đọc đúng ý nghĩa của response thay vì mặc định restart InfluxDB.
