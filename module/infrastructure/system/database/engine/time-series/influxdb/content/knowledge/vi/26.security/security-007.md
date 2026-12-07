# TLS, chứng chỉ, proxy và giới hạn truy cập mạng

> **Chương:** Bảo mật  
> **Phạm vi:** InfluxDB OSS 1.x, OSS 2.x, InfluxDB 3 Core và các mô hình triển khai qua reverse proxy hoặc dịch vụ Cloud. Bài tập trung vào bảo vệ đường truyền HTTP API và giao diện quản trị: TLS, certificate chain, SAN, trust store, TLS termination, proxy upstream, bind address, firewall, Docker port publishing và xác minh từ phía client. Các cờ cấu hình thay đổi giữa các thế hệ InfluxDB; luôn đối chiếu đúng binary đang chạy.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích TLS bảo vệ dữ liệu trên đường truyền và vai trò xác thực danh tính server.
2. Phân biệt TLS mã hóa đường truyền với authentication, authorization và mã hóa dữ liệu lưu trên đĩa.
3. Chọn certificate CA-signed, internal CA, wildcard hoặc self-signed theo môi trường.
4. Kiểm tra certificate chain, Subject Alternative Name (SAN), hostname, thời hạn và private key.
5. Cấu hình HTTPS trực tiếp trên InfluxDB 1.x, 2.x và 3 Core bằng đúng tham số của từng thế hệ.
6. Thiết kế reverse proxy với TLS termination, upstream HTTP loopback hoặc upstream HTTPS có xác minh certificate.
7. Cấu hình Telegraf và ứng dụng Java tin cậy CA; hiểu khi nào cần client certificate/mTLS.
8. Giới hạn cổng, bind address, subnet và luồng quản trị bằng firewall/security group.
9. Nhận diện rủi ro khi Docker publish port ra mọi interface hoặc khi mở InfluxDB trực tiếp ra Internet.
10. Kiểm tra TLS handshake, phát hiện lỗi SAN/CA/expiry và lập kế hoạch xoay vòng chứng chỉ.
11. Phân biệt TLS do người vận hành quản lý ở OSS với TLS do nhà cung cấp quản lý ở InfluxDB Cloud.

## 2. Vì sao phải bảo vệ đường truyền?

InfluxDB thường nhận metrics và readings từ Telegraf, gateway, ứng dụng Java, agent và dashboard. HTTP API mang dữ liệu đo, truy vấn, metadata, token hoặc thông tin xác thực. Nếu request đi qua mạng không tin cậy bằng HTTP thuần, người có khả năng quan sát đường truyền có thể đọc hoặc thay đổi dữ liệu và lấy thông tin xác thực được gửi trong request.

TLS (Transport Layer Security) giải quyết ba mục tiêu:

- **Confidentiality:** mã hóa dữ liệu trao đổi giữa hai đầu kết nối, ngăn bên trung gian đọc nội dung.
- **Integrity:** phát hiện dữ liệu bị sửa đổi trong quá trình truyền.
- **Server authentication:** khi client xác minh certificate chain và hostname, client có bằng chứng đầu kia đang giữ private key tương ứng với certificate được tin cậy.

Khi yêu cầu client certificate, TLS còn có thể xác thực client ở lớp kết nối; cơ chế này gọi là mutual TLS (mTLS).

TLS không tự giải quyết mọi vấn đề bảo mật:

| Cơ chế | Bảo vệ điều gì? | Không thay thế |
|---|---|---|
| TLS/HTTPS | Dữ liệu giữa client và server/proxy | API token, user authentication |
| Certificate validation | Danh tính server theo CA và hostname | Quyền đọc/ghi bucket |
| mTLS | Danh tính client ở lớp TLS | Authorization theo bucket/database |
| InfluxDB token/user | Xác thực và quyền API | Mã hóa đường truyền |
| Firewall/security group | Máy/subnet nào được mở kết nối | TLS và quyền API |
| Disk encryption | Dữ liệu khi lưu trên thiết bị | TLS trên network |

Một hệ thống an toàn cần kết hợp các lớp này. Bật HTTPS nhưng để API không yêu cầu authentication vẫn có thể cho phép bất kỳ client nào kết nối và gọi API mà server cho phép.

## 3. Xác định điểm kết thúc TLS trong kiến trúc

Trước khi tạo certificate, cần biết TLS kết thúc ở đâu. Có ba mẫu phổ biến:

### 3.1. TLS trực tiếp trên InfluxDB

Client kết nối HTTPS trực tiếp tới InfluxDB. InfluxDB giữ certificate và private key của server, thực hiện TLS handshake và giải mã request.

~~~mermaid
flowchart LR
    A["Telegraf / Java / CLI"] -->|"HTTPS + verify server cert"| B["InfluxDB HTTPS listener"]
    B --> C["Bucket / Database"]
~~~

Mẫu này phù hợp khi số lượng client nhỏ, mạng đơn giản hoặc muốn bỏ bớt một thành phần trung gian. Cần quản lý certificate trên từng InfluxDB node và mở đúng cổng HTTPS cho các subnet được phép.

### 3.2. TLS termination tại reverse proxy

Client kết nối HTTPS tới NGINX, Caddy hoặc load balancer. Proxy giữ certificate phía client; proxy giải mã request rồi chuyển tiếp tới InfluxDB.

~~~mermaid
flowchart LR
    A["Client"] -->|"HTTPS"| B["Reverse proxy :443"]
    B -->|"HTTP over loopback"| C["InfluxDB :8086"]
~~~

Mẫu này phù hợp khi cần một điểm vào thống nhất, IP allowlist, authentication gateway, rate limiting hoặc quản lý certificate tập trung. Nếu proxy và InfluxDB cùng máy, có thể dùng loopback cho upstream HTTP. Nếu upstream đi qua mạng hoặc host khác, không để dữ liệu nhạy cảm chạy bằng HTTP trên một segment không tin cậy.

### 3.3. TLS ở cả hai chặng

Proxy nhận HTTPS từ client và tiếp tục dùng HTTPS tới InfluxDB. Đây là mô hình TLS termination ở edge cộng với TLS riêng trên upstream:

~~~mermaid
flowchart LR
    A["Client"] -->|"TLS session 1"| B["Reverse proxy"]
    B -->|"TLS session 2 + verify backend"| C["InfluxDB HTTPS listener"]
~~~

Hai TLS sessions có certificate và trust relationship riêng. Client xác minh certificate của proxy; proxy phải xác minh certificate của InfluxDB backend. Không tắt xác minh certificate upstream chỉ để bỏ qua lỗi certificate.

### 3.4. TLS termination không phải end-to-end encryption

Khi proxy kết thúc TLS rồi chuyển tiếp HTTP, đoạn proxy → InfluxDB không được mã hóa. Điều đó có thể chấp nhận khi upstream chỉ đi qua loopback trên cùng host, nhưng không nên mặc định an toàn nếu proxy và database ở hai máy hoặc hai subnet khác nhau.

Proxy trở thành một trust boundary: nó có thể đọc request body, authorization header và token sau khi giải mã. Giới hạn quyền truy cập host proxy, bảo vệ log, không ghi Authorization header và không bật debug body logging trong production.

## 4. Chọn certificate phù hợp

### 4.1. Certificate do CA công cộng cấp

Certificate được CA công cộng ký phù hợp với endpoint có hostname được DNS công khai và client dùng trust store phổ biến. Client thường đã có root CA cần thiết; vận hành cần cung cấp đúng leaf certificate và intermediate chain.

Ưu điểm:

- Client không cần cài riêng CA nội bộ.
- Phù hợp cho endpoint HTTPS truy cập từ nhiều mạng.
- Quy trình gia hạn có thể tự động hóa với ACME/Certbot nếu môi trường hỗ trợ.

CA công cộng thường không cấp certificate cho tên host nội bộ hoặc IP private. Không dùng certificate cho hostname A rồi cấu hình client kết nối bằng IP B nếu IP B không nằm trong SAN.

### 4.2. Internal CA cho mạng doanh nghiệp

Internal CA phù hợp với endpoint như `influxdb.prod.internal`. Tổ chức quản lý root CA/intermediate CA và phân phối root/intermediate certificate tới Telegraf, JVM, CLI, proxy và máy quản trị.

Ưu điểm:

- Không cần công khai hostname hoặc endpoint database ra Internet.
- Có thể cấp certificate cho nhiều service nội bộ.
- Tổ chức kiểm soát vòng đời, chính sách cấp phát và thu hồi.

Ràng buộc: mọi client cần tin cậy CA tương ứng. Cài CA đúng vào trust store của hệ điều hành hoặc runtime; chỉ đặt file CA trong thư mục ứng dụng nhưng không cấu hình client sử dụng file đó sẽ không giải quyết lỗi trust.

### 4.3. Wildcard certificate

Wildcard như `*.metrics.example.internal` có thể dùng cho nhiều hostname thuộc cùng một domain level. Nó giảm số certificate cần quản lý, nhưng private key có phạm vi ảnh hưởng rộng hơn. Nếu key bị lộ, nhiều service có thể bị giả mạo.

Chỉ dùng wildcard khi có quy trình lưu trữ key, phân phối, phân quyền và rotation phù hợp. Không dùng wildcard để che giấu việc certificate SAN không khớp hostname thực tế.

### 4.4. Self-signed certificate

Self-signed certificate do chính service hoặc đội vận hành tạo, không có chữ ký của CA được client tin cậy sẵn. Nó hữu ích cho lab hoặc môi trường cô lập, nhưng client phải được cấu hình trust cụ thể.

Không đồng nhất self-signed với việc tắt certificate verification:

- **Có thể xác minh:** cài certificate self-signed làm trust anchor hoặc pin certificate đúng cách; client vẫn kiểm tra hostname và chữ ký.
- **Không xác minh:** đặt `insecure_skip_verify=true`, `curl -k` hoặc `--tls-no-verify`; client chấp nhận certificate mà không xác minh chain/hostname, dễ bị machine-in-the-middle.

Trong production, ưu tiên certificate do internal CA ký và phân phối CA trust. Nếu buộc dùng self-signed, phân phối certificate qua kênh quản trị đáng tin cậy, kiểm soát fingerprint và có kế hoạch thay thế.

## 5. Đọc certificate: SAN, chain, thời hạn và private key

### 5.1. Subject Alternative Name quan trọng hơn việc chỉ nhìn Common Name

Client hiện đại xác minh hostname theo Subject Alternative Name (SAN). Certificate cho `influxdb.prod.internal` phải có DNS SAN tương ứng. Nếu client kết nối bằng địa chỉ IP, certificate cần IP SAN đúng địa chỉ đó.

Ví dụ certificate cần hỗ trợ cả hai cách truy cập:

~~~text
DNS:influxdb.prod.internal
DNS:influxdb
IP:10.20.4.15
~~~

Chỉ đưa `influxdb.prod.internal` vào SAN nếu mọi client đều dùng hostname này. Nếu một Telegraf agent dùng `https://10.20.4.15:8086`, client có thể từ chối certificate vì không có IP SAN.

### 5.2. Certificate chain

Server thường cần gửi leaf/server certificate và các intermediate certificates cần thiết để client xây dựng chain về root CA đã tin cậy. File `fullchain.pem` thường chứa leaf certificate kèm intermediate chain; private key nằm trong file riêng.

Root CA thường được cài trong trust store của client, không nhất thiết phải gửi như một phần của chain server. Không ghép nhầm private key vào file chain công khai hoặc chia sẻ private key cho client.

### 5.3. Thời hạn và key usage

Kiểm tra:

- `Not Before` và `Not After`: certificate đã có hiệu lực và chưa hết hạn.
- SAN: có hostname/IP client sử dụng.
- Extended Key Usage: server certificate có `serverAuth`.
- Key Usage và thuật toán: phù hợp với TLS stack đang chạy.
- Issuer và chain: CA/intermediate có được client tin cậy.

Certificate hết hạn, chưa có hiệu lực, thiếu SAN hoặc thiếu intermediate đều có thể làm TLS handshake thất bại.

### 5.4. Private key

Private key phải khớp với certificate và chỉ process cần thiết được đọc. Với Linux, ví dụ quyền phổ biến là certificate có thể đọc bởi service account, còn private key chỉ cho owner/service account đọc (`0600` hoặc quyền nhóm tối thiểu tương ứng).

Không commit private key vào Git, không đóng gói vào container image, không gửi qua email/chat và không in nội dung key vào log. Dùng secret manager hoặc volume mount được quản lý để cung cấp key lúc chạy.

### 5.5. Kiểm tra thông tin certificate

~~~bash
openssl x509 -in /etc/ssl/influxdb/server.crt -noout \
  -subject -issuer -dates -ext subjectAltName
~~~

Kiểm tra certificate và private key có cùng public key:

~~~bash
openssl x509 -in /etc/ssl/influxdb/server.crt -pubkey -noout \
  | openssl pkey -pubin -outform DER \
  | openssl dgst -sha256

openssl pkey -in /etc/ssl/influxdb/server.key -pubout -outform DER \
  | openssl dgst -sha256
~~~

Hai digest phải trùng nhau. Lệnh kiểm tra public key này dùng được cho các loại private key phổ biến; cách so sánh modulus chỉ phù hợp với RSA.

## 6. TLS version và nguyên tắc cấu hình

TLS 1.0 và TLS 1.1 đã lỗi thời. Với hệ thống mới, đặt minimum TLS là 1.2; nếu toàn bộ client và proxy hỗ trợ, có thể yêu cầu TLS 1.3. Không bật phiên bản cũ chỉ để tương thích với một client chưa được cập nhật mà không có đánh giá rủi ro và kế hoạch thay thế.

| Thành phần | Cấu hình TLS | Mốc phiên bản |
|---|---|---|
| InfluxDB OSS 1.x | `[http]` bật HTTPS/certificate; `[tls]` đặt `min-version` và `max-version` | Docs OSS v1 hiện hành ghi default min `tls1.0`, max `tls1.3`; chủ động đặt min 1.2 hoặc 1.3 |
| InfluxDB OSS 2.x | `--tls-cert`, `--tls-key`, `--tls-min-version` | Docs OSS 2.x liệt kê 1.0/1.1/1.2/1.3; khuyến nghị 1.2 hoặc 1.3; default 1.2 |
| InfluxDB 3 Core | `--tls-cert`, `--tls-key`, `--tls-minimum-version` | Chấp nhận `tls-1.2` hoặc `tls-1.3`; default `tls-1.2` |
| Telegraf v1 | `tls_ca`, `tls_cert`, `tls_key`, `tls_min_version` theo plugin | Default TLS client minimum là TLS 1.2 trong cấu hình chuẩn |
| Reverse proxy | Cấu hình protocol/cipher tại listener edge và upstream riêng | Phải khớp policy của cả client lẫn backend |

Không chọn cipher suite chỉ bằng cách sao chép một danh sách từ bài viết cũ. Kiểm tra phiên bản OpenSSL/Go/runtime, client đang sử dụng và policy bảo mật của tổ chức. Để tránh làm hỏng kết nối, thử thay đổi trên staging trước.

## 7. Cấu hình HTTPS trên InfluxDB OSS 1.x

InfluxDB OSS 1.x dùng file `influxdb.conf` hoặc environment variables. HTTP API mặc định dùng cổng `8086`; HTTPS không tự bật nếu chưa cấu hình.

Ví dụ server chạy sau reverse proxy cùng host:

~~~toml
[http]
  bind-address = "127.0.0.1:8086"
  auth-enabled = true
  https-enabled = true
  https-certificate = "/etc/ssl/influxdb/fullchain.pem"
  https-private-key = "/etc/ssl/influxdb/privkey.pem"
~~~

Ý nghĩa:

- `bind-address`: chỉ lắng nghe trên loopback trong ví dụ proxy cùng host. Nếu client truy cập trực tiếp, chọn private interface phù hợp và firewall giới hạn nguồn.
- `auth-enabled`: bật authentication cho HTTP/HTTPS API. TLS không tự bật authentication.
- `https-enabled`: bật HTTPS listener.
- `https-certificate`: đường dẫn certificate/PEM bundle.
- `https-private-key`: đường dẫn private key riêng nếu không đóng gói cùng certificate.

Nếu dùng file PEM gộp certificate và key, cấu hình theo định dạng mà phiên bản InfluxDB hỗ trợ; giữ quyền đọc key hạn chế. Không đặt `https-insecure-certificate=true` chỉ để bỏ qua kiểm tra permission nếu chưa hiểu rõ hậu quả.

### 7.1. Đặt TLS minimum version cho InfluxDB 1.x

Trong các bản OSS v1 có hỗ trợ global `[tls]` section, có thể giới hạn phiên bản giao thức:

~~~toml
[tls]
  min-version = "tls1.2"
  max-version = "tls1.3"
~~~

Tài liệu cấu hình OSS v1 hiện hành ghi default `min-version` là `tls1.0` và `max-version` là `tls1.3`. Không dựa vào default này cho production; đặt minimum 1.2 hoặc 1.3 sau khi kiểm tra toàn bộ Telegraf, client, proxy và Go TLS runtime của bản InfluxDB đang dùng. Environment variables tương ứng là `INFLUXDB_TLS_MIN_VERSION` và `INFLUXDB_TLS_MAX_VERSION`.

### 7.2. Environment variables tương ứng

Các cấu hình HTTP có thể được truyền qua environment variables, ví dụ:

~~~bash
export INFLUXDB_HTTP_BIND_ADDRESS="127.0.0.1:8086"
export INFLUXDB_HTTP_AUTH_ENABLED="true"
export INFLUXDB_HTTP_HTTPS_ENABLED="true"
export INFLUXDB_HTTP_HTTPS_CERTIFICATE="/etc/ssl/influxdb/fullchain.pem"
export INFLUXDB_HTTP_HTTPS_PRIVATE_KEY="/etc/ssl/influxdb/privkey.pem"
~~~

Environment variable tương ứng có ưu tiên hơn giá trị trong file config. Không để hai nguồn cấu hình khác nhau rồi cho rằng file config đang được áp dụng; kiểm tra service environment và command line flags thực tế.

### 7.3. Xác minh InfluxDB 1.x

Sau khi restart service theo quy trình vận hành, thử:

~~~bash
curl --cacert /etc/ssl/influxdb/internal-ca.pem \
  https://influxdb.prod.internal:8086/ping
~~~

Nếu authentication được bật, các endpoint cần quyền vẫn yêu cầu thông tin xác thực phù hợp. Ping/health endpoint có thể có hành vi riêng tùy cấu hình; kết quả HTTPS thành công chỉ xác minh đường TLS, không chứng minh quyền query/write đã đúng.

### 7.4. Cổng backup/restore của InfluxDB 1.x

InfluxDB OSS 1.x sử dụng cổng `8088` cho remote backup và restore. Không mở cổng này cho toàn bộ mạng ứng dụng hoặc Internet. Nếu cần remote backup, chỉ cho phép host backup chuyên trách hoặc subnet quản trị truy cập theo quy trình đã phê duyệt.

Không suy luận rằng mọi cổng nội bộ của InfluxDB Enterprise giống OSS 1.x. Cluster Enterprise có các luồng node-to-node/meta riêng; firewall phải dựa trên đúng topology và phiên bản Enterprise đang chạy.

## 8. Cấu hình HTTPS trên InfluxDB OSS 2.x

InfluxDB OSS 2.x dùng `influxd` flags, environment variables hoặc config file. HTTP API mặc định thường ở `:8086`. Tài liệu TLS của OSS 2.x hướng dẫn dùng `--tls-cert` và `--tls-key`.

Ví dụ chạy trực tiếp sau reverse proxy cùng host:

~~~bash
influxd \
  --http-bind-address="127.0.0.1:8086" \
  --tls-cert="/etc/ssl/influxdb/server.crt" \
  --tls-key="/etc/ssl/influxdb/server.key" \
  --tls-min-version="1.2"
~~~

`--tls-min-version` có thể đặt `1.2` hoặc `1.3` nếu client hỗ trợ. Nếu triển khai direct HTTPS, client kết nối tới `https://influxdb.prod.internal:8086`; nếu reverse proxy termination ở edge và upstream loopback HTTP, không cần cấu hình TLS listener trên upstream đó, nhưng chỉ bind loopback và không mở cổng upstream ra mạng.

### 8.1. Dùng config file hoặc environment variable

Các option InfluxDB OSS 2.x cũng có dạng environment variable, ví dụ:

~~~bash
export INFLUXD_HTTP_BIND_ADDRESS="127.0.0.1:8086"
export INFLUXD_TLS_CERT="/etc/ssl/influxdb/server.crt"
export INFLUXD_TLS_KEY="/etc/ssl/influxdb/server.key"
export INFLUXD_TLS_MIN_VERSION="1.2"
~~~

Tên option phải khớp với release đang chạy. Dùng `influxd --help` và trang configuration options của đúng phiên bản để xác nhận flag/environment variable, đặc biệt khi service được khởi chạy qua systemd hoặc container.

### 8.2. Xác minh HTTPS và token

~~~bash
curl --cacert /etc/ssl/influxdb/internal-ca.pem \
  https://influxdb.prod.internal:8086/api/v2/ping
~~~

Nếu client không tin cậy CA, cURL sẽ báo lỗi xác minh certificate. Không biến `-k` thành giải pháp production; cài đúng CA hoặc sửa chain/SAN.

### 8.3. Lưu ý token hashing trong OSS 2.9+

InfluxDB OSS 2.9.0 bật token hashing trên đĩa theo mặc định. Khi nâng cấp từ bản cũ, token hiện có được hash trong lần startup và chuỗi token gốc không thể khôi phục từ database file. Trước khi nâng cấp, lưu an toàn các token mà client còn cần và chuẩn bị cập nhật secret ở Telegraf/ứng dụng theo quy trình rotation.

Token hashing bảo vệ token lưu trữ khi database file bị sao chép; nó không thay thế HTTPS, token scope hoặc kiểm soát truy cập mạng.

## 9. Cấu hình TLS trên InfluxDB 3 Core

InfluxDB 3 Core dùng lệnh `influxdb3 serve` và các serve options. TLS được bật khi cung cấp cả certificate và key:

~~~bash
influxdb3 serve \
  --node-id node0 \
  --object-store file \
  --data-dir /var/lib/influxdb3/data \
  --http-bind 127.0.0.1:8181 \
  --tls-cert /etc/ssl/influxdb/server.crt \
  --tls-key /etc/ssl/influxdb/server.key \
  --tls-minimum-version tls-1.2
~~~

Các điểm cần hiểu:

- `--tls-cert`: đường dẫn certificate PEM của server.
- `--tls-key`: đường dẫn private key tương ứng.
- `--tls-minimum-version`: chỉ nhận `tls-1.2` hoặc `tls-1.3`; mặc định là `tls-1.2`.
- `--http-bind`: địa chỉ listener HTTP API; ví dụ dùng loopback khi reverse proxy cùng host.
- `--without-auth`: tắt authentication cho toàn bộ server actions/API; không bật trong production.

Theo tài liệu InfluxDB 3 Core, mặc định `--http-bind` là `0.0.0.0:8181`. Nghĩa là service có thể lắng nghe trên mọi interface nếu không chỉ định địa chỉ bind. Nếu chỉ cần truy cập qua reverse proxy cùng host, đặt loopback như ví dụ; nếu client truy cập trực tiếp, bind vào private interface và dùng firewall allowlist.

### 9.1. Token recovery endpoint

InfluxDB 3 Core có option `--admin-token-recovery-http-bind` để bật HTTP server riêng phục hồi admin token. Endpoint này không yêu cầu authentication và mặc định bind loopback `127.0.0.1:8182` khi được bật.

Chỉ bật khi thật sự mất quyền truy cập admin token, giữ endpoint ở loopback hoặc mạng quản trị cô lập, thực hiện phục hồi rồi tắt option. Không publish cổng recovery ra Internet hoặc subnet ứng dụng.

### 9.2. Tạo admin token trước khi cho phép truy cập từ xa

Khi InfluxDB 3 Core vừa khởi động và chưa có admin token đầu tiên, endpoint `/api/v3/configure/token/admin` chấp nhận request không authentication. Vì listener mặc định bind `0.0.0.0:8181`, bất kỳ ai truy cập được port trong giai đoạn bootstrap đều có thể tạo operator token, giành quyền admin và dùng Processing Engine để chạy code trên host.

Không mở port server ra mạng người dùng trước khi tạo admin token. Chọn một cách bootstrap:

- **Chạy native:** bind `--http-bind 127.0.0.1:8181`, tạo token từ cùng host bằng `influxdb3 create token --admin`, lưu token an toàn, sau đó mới restart với private bind address/HTTPS endpoint cần thiết.
- **Chạy Docker:** giữ listener `0.0.0.0:8181` bên trong container, nhưng publish host port chỉ trên loopback bằng `--publish 127.0.0.1:8181:8181`. Tạo token qua `docker exec` hoặc `docker compose exec`; chỉ thay host mapping để cho phép remote access sau khi đã có admin token.
- **Dùng firewall:** chặn port từ mọi nguồn bên ngoài trong lúc tạo token; chỉ mở CIDR được phép sau khi xác minh authentication.
- **Tự động hóa production:** preconfigure admin token theo cơ chế token file được tài liệu InfluxDB 3 Core hỗ trợ để endpoint bootstrap không có khoảng thời gian mở.

Sau khi token admin đầu tiên được tạo, authorization được yêu cầu cho các request tiếp theo. InfluxDB chỉ hiển thị token khi tạo; lưu vào secret manager và không mong có thể đọc lại từ database.

### 9.3. InfluxDB 3 Explorer

InfluxDB 3 Explorer là giao diện riêng hoặc tích hợp tùy phiên bản Enterprise. Nếu dùng container Explorer độc lập, mặc định Docker publish port không kèm địa chỉ host có thể bind vào mọi interface. Ví dụ an toàn cho local use:

~~~bash
docker run --detach \
  --name influxdb3-explorer \
  --publish 127.0.0.1:8888:8080 \
  influxdata/influxdb3-ui:1.12.0
~~~

Explorer giữ connection details và token được cấu hình trong UI. Bất kỳ ai truy cập được Explorer có thể sử dụng InfluxDB connection với quyền của token đó. Nếu cần remote access, bind Explorer vào loopback và đặt authentication reverse proxy có TLS phía trước; dùng token có quyền tối thiểu.

Với InfluxDB 3 Enterprise có user sign-in, dùng user authentication/RBAC khi có thể. Khi trình duyệt truy cập Explorer qua HTTPS-terminating proxy, bật cookie Secure theo option `--webui-cookie-secure` của release tương ứng để session cookie chỉ được gửi qua HTTPS.

## 10. InfluxDB Cloud và InfluxDB Enterprise

### 10.1. InfluxDB Cloud

Với dịch vụ InfluxDB Cloud, nhà cung cấp quản lý TLS certificate và HTTPS endpoint. Người dùng không cài server certificate vào hạ tầng InfluxDB Cloud. Phía client vẫn phải:

- Dùng HTTPS URL được nhà cung cấp cấp.
- Giữ xác minh certificate chain và hostname bật.
- Bảo vệ token và giới hạn quyền token.
- Kiểm soát outbound egress từ Telegraf/ứng dụng tới endpoint Cloud.
- Không chuyển token qua URL query string hoặc log.

Nếu công ty có outbound proxy hoặc TLS inspection, kiểm tra chính sách CA và hostname với đội network/security. Không vô hiệu hóa certificate verification để vượt qua lỗi do proxy inspection.

### 10.2. InfluxDB Enterprise 1.x

InfluxDB OSS 1.13.1 trở lên hỗ trợ mTLS cho HTTP API, OpenTSDB và subscriber services. InfluxDB Enterprise 1.13.1 còn hỗ trợ mTLS cho giao tiếp data/meta node. Certificate cho HTTP API và certificate cho cluster traffic là hai phạm vi khác nhau; bật HTTPS cho API không đồng nghĩa đã mã hóa mọi traffic nội bộ của cluster.

### 10.3. InfluxDB 3 Enterprise

InfluxDB 3 Enterprise có các tùy chọn TLS server certificate/key và có user authentication/RBAC tùy phiên bản. Kiểm tra đúng release, đặc biệt khi dùng integrated Explorer, OAuth callback URL, cookie Secure và reverse proxy. Không sao chép nguyên flags của OSS 2.x sang v3 Enterprise.

## 11. Cấu hình Telegraf tin cậy InfluxDB HTTPS

Telegraf có các TLS settings chuẩn dùng chung giữa nhiều plugins. Với output InfluxDB v2, cấu hình URL phải dùng `https://` và client cần trust CA ký certificate của server.

Ví dụ:

~~~toml
[[outputs.influxdb_v2]]
  urls = ["https://influxdb.prod.internal:8086"]
  token = "token-from-secret-store"
  organization = "factory-ops"
  bucket = "factory-raw"

  ## Root CA dùng để xác minh server certificate.
  tls_ca = "/etc/telegraf/pki/internal-root-ca.pem"

  ## Chỉ cần hai dòng sau nếu proxy/server yêu cầu client certificate (mTLS).
  # tls_cert = "/etc/telegraf/pki/telegraf-client.crt"
  # tls_key = "/etc/telegraf/pki/telegraf-client.key"

  ## Giữ false để xác minh chain và hostname.
  insecure_skip_verify = false
~~~

Chuỗi `token-from-secret-store` chỉ là giá trị minh họa; đưa token thật vào cấu hình bằng secret store hoặc cơ chế secret injection của nền tảng.

Ý nghĩa:

- `tls_ca`: PEM root CA hoặc CA bundle mà Telegraf dùng để xác minh server.
- `tls_cert` và `tls_key`: client certificate/private key khi server hoặc proxy yêu cầu mTLS.
- `insecure_skip_verify`: bỏ xác minh chain và hostname; giữ false trong production.

Nếu certificate SAN dùng hostname nhưng URL đang dùng IP, sửa URL/DNS hoặc cấp certificate có IP SAN. Một số plugin hỗ trợ `tls_server_name` để gửi SNI/hostname cụ thể; chỉ dùng khi hiểu rõ hostname mà proxy/server cần xác minh và cấu hình đúng plugin.

### 11.1. Telegraf với InfluxDB 1.x

Với output plugin InfluxDB v1, URL cũng phải chuyển sang HTTPS và plugin cần trust CA. Cấu hình TLS của plugin có cùng ý nghĩa: `tls_ca` cho server trust; `tls_cert`/`tls_key` cho client certificate nếu có mTLS. Không trộn tên plugin `outputs.influxdb` với `outputs.influxdb_v2` trong cùng cấu hình nếu không có mục tiêu ghi tới cả hai API.

### 11.2. Không dùng insecure_skip_verify như cấu hình thường trực

Đặt `insecure_skip_verify=true` làm client không xác minh chain và hostname của server. Kẻ trung gian có thể giả mạo endpoint và nhận token/dữ liệu. Trong lab, nếu tạm dùng để xác định lỗi có phải do certificate validation, phải ghi rõ đó là phép thử ngắn hạn; sau khi xác định nguyên nhân, cài CA đúng và bật xác minh trở lại.

## 12. Cấu hình ứng dụng Java và CLI

### 12.1. Java client

Java client kết nối tới URL HTTPS bằng TLS stack của JVM. Nếu certificate được ký bởi public CA có trong JVM trust store, thường không cần cấu hình riêng. Nếu dùng internal CA, cài CA vào trust store của JVM hoặc tạo trust store riêng cho ứng dụng.

Ví dụ khởi chạy JVM với PKCS#12 trust store:

~~~bash
java \
  -Djavax.net.ssl.trustStore=/etc/myapp/pki/influx-truststore.p12 \
  -Djavax.net.ssl.trustStoreType=PKCS12 \
  -jar sensor-ingest.jar
~~~

Mật khẩu trust store lấy từ secret manager hoặc cơ chế bảo mật của runtime; không ghi thẳng vào command line nếu hệ điều hành cho phép người dùng khác xem process arguments.

Trong Java client, URL phải là `https://influxdb.prod.internal:8086`. Nếu certificate chỉ hợp lệ cho hostname nhưng ứng dụng kết nối bằng IP, handshake vẫn thất bại dù đã cài CA.

### 12.2. InfluxDB CLI và cURL

Với InfluxDB 2.x API, xác minh TLS mà không tắt kiểm tra:

~~~bash
curl --cacert /etc/ssl/influxdb/internal-root-ca.pem \
  --verbose \
  https://influxdb.prod.internal:8086/api/v2/ping
~~~

Với InfluxDB 3 CLI, option `--tls-ca` chỉ định custom CA khi dùng self-signed/internal CA. Option `--tls-no-verify` bỏ xác minh và không được dùng trong production:

~~~bash
influxdb3 show databases \
  --host https://influxdb3.prod.internal:8181 \
  --tls-ca /etc/ssl/influxdb/internal-root-ca.pem \
  --token "$INFLUXDB3_AUTH_TOKEN"
~~~

Lệnh trên minh họa client trust; quyền thực tế phụ thuộc token. Tránh in token trong shell history hoặc log CI; ưu tiên environment secret được bảo vệ hoặc secret injection.

## 13. Reverse proxy: thiết kế và các yêu cầu bắt buộc

Reverse proxy có thể cung cấp một public/internal endpoint ổn định, TLS certificate tập trung, IP allowlist, authentication gateway và log truy cập. Tuy nhiên, proxy phải chuyển tiếp đúng HTTP API của InfluxDB.

Các nguyên tắc:

1. Giữ nguyên path API, ví dụ `/api/v2/write`, `/api/v2/query`, `/health` và các endpoint mà client cần. Không rewrite hoặc cắt path tùy tiện.
2. Giữ nguyên HTTP method và query string.
3. Chuyển tiếp Host/forwarded headers phù hợp; không giả mạo client IP header từ nguồn không tin cậy.
4. Tăng request body limit đủ cho write batch thực tế; proxy limit quá nhỏ có thể trả 413 dù InfluxDB cho phép request.
5. Đặt read timeout phù hợp với truy vấn dài hoặc response streaming.
6. Không log Authorization header, token, password hoặc payload nhạy cảm.
7. Giữ authentication của InfluxDB bật ngay cả khi proxy đã có access control, trừ khi có kiến trúc identity gateway được thiết kế và kiểm thử riêng.
8. Chặn truy cập trực tiếp vào upstream InfluxDB từ các mạng không cần thiết; nếu proxy là cổng duy nhất, firewall phải ngăn bypass proxy.

### 13.1. TLS termination với upstream loopback HTTP

Nếu NGINX và InfluxDB chạy cùng host, upstream HTTP có thể dùng loopback:

~~~nginx
upstream influxdb_backend {
    server 127.0.0.1:8086;
    keepalive 16;
}

server {
    listen 443 ssl;
    server_name influxdb.example.internal;

    ssl_certificate     /etc/nginx/pki/fullchain.pem;
    ssl_certificate_key /etc/nginx/pki/privkey.pem;
    ssl_protocols TLSv1.2 TLSv1.3;

    location / {
        proxy_pass http://influxdb_backend;
        proxy_http_version 1.1;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto https;

        client_max_body_size 50m;
        proxy_read_timeout 300s;
    }
}
~~~

Trong ví dụ, InfluxDB phải bind vào `127.0.0.1:8086`; nếu nó vẫn bind `0.0.0.0:8086` thì client có thể bỏ qua proxy bằng cách truy cập trực tiếp host/port nếu firewall cho phép. Điều chỉnh `client_max_body_size` theo batch write thực tế và chính sách request size; `proxy_read_timeout` theo thời gian query được phép.

### 13.2. TLS ở cả edge và upstream

Nếu InfluxDB chạy trên host riêng hoặc upstream đi qua network, dùng HTTPS upstream và xác minh certificate backend:

~~~nginx
upstream influxdb_backend {
    server influxdb01.prod.internal:8086;
    keepalive 16;
}

server {
    listen 443 ssl;
    server_name influxdb.example.internal;

    ssl_certificate     /etc/nginx/pki/fullchain.pem;
    ssl_certificate_key /etc/nginx/pki/privkey.pem;
    ssl_protocols TLSv1.2 TLSv1.3;

    location / {
        proxy_pass https://influxdb_backend;
        proxy_http_version 1.1;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto https;

        proxy_ssl_server_name on;
        proxy_ssl_name influxdb01.prod.internal;
        proxy_ssl_trusted_certificate /etc/nginx/pki/internal-root-ca.pem;
        proxy_ssl_verify on;
        proxy_ssl_verify_depth 3;

        client_max_body_size 50m;
        proxy_read_timeout 300s;
    }
}
~~~

Certificate của InfluxDB backend phải có SAN khớp với `influxdb01.prod.internal`. `proxy_ssl_name` chọn tên dùng để kiểm tra/SNI; `proxy_ssl_trusted_certificate` cung cấp CA tin cậy; `proxy_ssl_verify on` buộc proxy xác minh certificate. Không để `proxy_ssl_verify off` như một cách xử lý lỗi chain hoặc hostname.

Đây là cấu hình khung. Trước production cần kiểm tra phiên bản NGINX, HTTP streaming, write body size, timeout, load balancer health checks, header policy và các endpoint thực sự được client sử dụng.

## 14. Mutual TLS và client certificate

mTLS yêu cầu cả hai phía trình certificate trong TLS handshake:

- Server trình server certificate để client xác minh danh tính InfluxDB/proxy.
- Client trình client certificate để server/proxy xác minh danh tính client.

mTLS hữu ích khi muốn giới hạn chỉ Telegraf agents hoặc workload có certificate do internal CA cấp mới được kết nối tới endpoint. Nó bổ sung một lớp nhận diện thiết bị/service trước khi API token được xử lý.

### 14.1. mTLS tại reverse proxy

Ví dụ NGINX yêu cầu client certificate:

~~~nginx
server {
    listen 443 ssl;
    server_name influxdb.example.internal;

    ssl_certificate     /etc/nginx/pki/fullchain.pem;
    ssl_certificate_key /etc/nginx/pki/privkey.pem;

    ssl_client_certificate /etc/nginx/pki/telegraf-client-ca.pem;
    ssl_verify_client on;
    ssl_verify_depth 2;

    location / {
        proxy_pass http://127.0.0.1:8086;
        proxy_set_header Host $host;
        proxy_set_header X-Forwarded-Proto https;
    }
}
~~~

Proxy chỉ chấp nhận client certificate có chain được CA trong `ssl_client_certificate` tin cậy. Telegraf phải có client certificate và private key tương ứng. Nếu dùng mTLS, quản lý riêng CA cấp server certificate và CA cấp client certificate để tách phạm vi tin cậy khi cần.

### 14.2. mTLS không tự tạo InfluxDB permissions

Client certificate xác minh workload ở lớp TLS. Nó không tự động tạo quyền đọc/ghi database, bucket hoặc organization trong InfluxDB. Nếu API yêu cầu token, client vẫn cần token phù hợp. Không chia sẻ một token admin rộng quyền cho tất cả agents chỉ vì đã bật mTLS.

### 14.3. mTLS trực tiếp trên InfluxDB OSS 1.13.1+

Từ InfluxDB OSS 1.13.1, HTTP service có thể yêu cầu và xác minh client certificate. Ví dụ cấu hình trong `influxdb.conf`:

~~~toml
[http]
  bind-address = "127.0.0.1:8086"
  auth-enabled = true
  https-enabled = true
  https-certificate = "/etc/ssl/influxdb/server-fullchain.pem"
  https-private-key = "/etc/ssl/influxdb/server.key"
  https-client-auth-type = "RequireAndVerifyClientCert"
  https-client-ca = { paths = ["/etc/ssl/influxdb/telegraf-client-ca.pem"], include-system = false }
~~~

`https-client-auth-type` có các chế độ như `NoClientCert`, `RequestClientCert`, `RequireAnyClientCert`, `VerifyClientCertIfGiven` và `RequireAndVerifyClientCert`. Production thường dùng chế độ yêu cầu và xác minh client certificate. `https-client-ca` chỉ định CA pool được phép ký client certificate.

Chỉ áp dụng các option này cho OSS 1.13.1+; không sao chép vào config 1.x cũ hơn nếu release chưa hỗ trợ. InfluxDB OSS 2.x và InfluxDB 3 Core có cấu hình TLS server certificate/key riêng, không có cùng bộ HTTP listener mTLS options trong tài liệu OSS hiện hành. Với hai thế hệ đó, triển khai mTLS ở reverse proxy/load balancer nếu cần bắt buộc client certificate.

### 14.4. InfluxDB Enterprise node-to-node mTLS

Trong Enterprise 1.x, cấu hình meta/data TLS riêng cho từng luồng cluster. Data nodes có các option như `meta-client-certificate`, `meta-root-ca`, `https-client-certificate`, `https-client-auth-type` và `https-client-ca` theo vai trò kết nối. Đọc đúng cấu hình meta/data node của release; không dùng certificate client của Telegraf thay cho certificate cluster node.

Nếu proxy chuyển identity certificate vào HTTP header để backend sử dụng, chỉ tin header đó khi:

- Proxy xóa header cùng tên do client tự gửi trước khi tạo header nội bộ.
- Backend không thể bị truy cập trực tiếp từ mạng client.
- Proxy là nguồn duy nhất được phép gửi request tới backend.
- Có mapping identity → quyền rõ ràng, được kiểm thử và ghi log an toàn.

Không giả định InfluxDB OSS 2.x hoặc InfluxDB 3 Core có cùng tùy chọn bắt buộc client certificate trực tiếp trên HTTP listener như NGINX. Kiểm tra tài liệu đúng release; nếu cần mTLS ở edge, triển khai tại reverse proxy/load balancer. InfluxDB Enterprise 1.x có các tính năng mTLS cho giao tiếp node-to-node riêng.

## 15. Giới hạn truy cập mạng và bind address

TLS bảo vệ nội dung của kết nối được phép; firewall và bind address quyết định ai có thể mở kết nối ngay từ đầu. Không thay firewall bằng certificate và không thay token bằng IP allowlist.

### 15.1. Bind vào interface cần thiết

| Thế hệ | Listener mặc định/thường gặp | Gợi ý khi proxy cùng host |
|---|---|---|
| InfluxDB OSS 1.x | HTTP API `:8086` | `127.0.0.1:8086` |
| InfluxDB OSS 2.x | HTTP API `:8086` | `127.0.0.1:8086` |
| InfluxDB 3 Core | `--http-bind` mặc định `0.0.0.0:8181` | `--http-bind 127.0.0.1:8181` |
| InfluxDB 3 Explorer container | HTTP nội bộ container, thường `8080` | Publish host `127.0.0.1:8888:8080` |

Nếu client ở host khác truy cập trực tiếp, bind vào private IP phù hợp và firewall chỉ cho phép CIDR cần thiết. Bind `0.0.0.0` nghĩa là listener nhận kết nối trên mọi interface; không có nghĩa firewall đã mở cổng, nhưng tăng nguy cơ bị lộ nếu có rule khác cho phép.

### 15.2. Ma trận luồng mạng

| Nguồn | Đích | Cổng/dịch vụ | Chính sách |
|---|---|---|---|
| Telegraf subnet | InfluxDB HTTPS hoặc proxy | `443` hoặc `8086` HTTPS | Chỉ allow các agent subnet cần ghi |
| Ứng dụng Java | InfluxDB HTTPS hoặc proxy | `443` hoặc `8086` HTTPS | Chỉ allow application subnet |
| Admin workstation/VPN | Proxy/UI/API quản trị | `443` | Chỉ allow VPN hoặc mạng quản trị |
| Reverse proxy | InfluxDB upstream | `8086` (v1/v2) hoặc `8181` (v3) | Chỉ allow IP/interface của proxy |
| Backup host | InfluxDB 1.x remote backup/restore | `8088` | Chỉ allow host backup nếu thực sự cần |
| Explorer local | InfluxDB 3 Core | `8181` | Ưu tiên private Docker network hoặc loopback |
| Operator | InfluxDB 3 token recovery | `8182` khi bật | Loopback/mạng quản trị tạm thời, không public |

Các cổng trong bảng là mặc định/phổ biến theo từng sản phẩm, không phải danh sách đầy đủ cho mọi Enterprise cluster. Xác định chính xác API, replication, meta/data, backup, monitoring và object-store flows của topology trước khi viết firewall rules.

### 15.3. Chia subnet theo vai trò

Một triển khai điển hình có thể tách:

- **Ingest subnet:** Telegraf, collectors và gateways chỉ được ghi vào endpoint ingest.
- **Application subnet:** service Java và API consumers chỉ được truy cập endpoint cần thiết.
- **Database subnet:** InfluxDB nodes, không nhận kết nối trực tiếp từ Internet.
- **Management subnet:** bastion, admin workstation, backup host và monitoring.
- **Proxy/DMZ subnet:** reverse proxy/load balancer nhận HTTPS từ client đã được phép.

Chính sách mặc định là deny, sau đó allow đúng nguồn/đích/cổng cần thiết. Không mở toàn bộ database subnet tới mọi subnet nội bộ chỉ vì mạng được gọi là private.

### 15.4. Giới hạn outbound/egress

InfluxDB và các thành phần phụ trợ có thể cần kết nối outbound tới notification endpoints, object storage, identity provider hoặc các URL được cấu hình. Chỉ cho phép hostname/CIDR/port cần thiết. Egress firewall giúp giảm khả năng một cấu hình query/template/notification bị lợi dụng để truy cập các dịch vụ nội bộ không liên quan.

InfluxDB OSS 2.10 trở lên có tùy chọn hardening; private IP validation chặn một số HTTP requests phát sinh từ Flux functions, template fetching và notification endpoints nếu URL phân giải tới IP private. Điều này giảm nguy cơ truy cập nhầm hoặc bị lợi dụng để gọi dịch vụ nội bộ. Nếu hệ thống cần các request hợp lệ tới private IP, đọc kỹ tác động của hardening option và cân nhắc egress firewall để giới hạn host đích thay vì mở outbound tự do.

## 16. Docker, Kubernetes và cloud network

### 16.1. Docker port publishing

Khi publish container port mà không chỉ định host IP, Docker có thể bind port trên mọi interface. Ví dụ:

~~~bash
# Không giới hạn host interface: có thể publish trên mọi interface.
docker run -p 8181:8181 influxdb:3-core influxdb3 serve \
  --node-id node0 --object-store file --data-dir /var/lib/influxdb3/data
~~~

Đây chỉ là ví dụ minh họa việc publish trên mọi interface, không phải lệnh bootstrap an toàn cho production. Với InfluxDB 3 Core, trước khi tạo admin token đầu tiên, endpoint token bootstrap không yêu cầu authentication; không chạy mapping rộng này trên host có thể truy cập từ mạng.

Nếu chỉ cần truy cập từ host:

~~~bash
docker run --name influxdb3-core -p 127.0.0.1:8181:8181 influxdb:3-core influxdb3 serve \
  --node-id node0 --object-store file --data-dir /var/lib/influxdb3/data
~~~

Tạo admin token bằng `docker exec -it influxdb3-core influxdb3 create token --admin` khi container đang chạy. Chỉ sau khi token được tạo và lưu an toàn mới thay host mapping sang interface/CIDR cần truy cập từ xa.

Nếu reverse proxy và InfluxDB ở cùng Docker network, tốt hơn là để proxy truy cập container qua service/container name và không publish database port ra host. Khi bắt buộc publish, bind vào interface cụ thể và xác minh firewall.

### 16.2. Docker Compose minh họa

~~~yaml
services:
  influxdb3:
    image: influxdb:3-core
    command:
      - influxdb3
      - serve
      - --node-id
      - node0
      - --object-store
      - file
      - --data-dir
      - /var/lib/influxdb3/data
      - --http-bind
      - 0.0.0.0:8181
      - --tls-cert
      - /run/secrets/influxdb_cert
      - --tls-key
      - /run/secrets/influxdb_key
    expose:
      - "8181"
    networks:
      - telemetry_private
    secrets:
      - influxdb_cert
      - influxdb_key
    volumes:
      - ./data:/var/lib/influxdb3/data

  proxy:
    image: nginx:stable
    ports:
      - "127.0.0.1:443:443"
    networks:
      - telemetry_private
      - proxy_edge

networks:
  telemetry_private:
    internal: true
  proxy_edge:
    driver: bridge

secrets:
  influxdb_cert:
    file: ./pki/server.crt
  influxdb_key:
    file: ./pki/server.key
~~~

Đây là ví dụ cấu trúc để minh họa network isolation và secret mount, không phải file production hoàn chỉnh. Vì InfluxDB 3 Core trong ví dụ bật TLS, NGINX phải dùng HTTPS upstream theo mẫu mục 13.2, với SAN của backend khớp hostname service và CA backend được trust. Cấu hình NGINX và mount certificate/key của proxy cần bổ sung cho môi trường cụ thể. Ví dụ chỉ publish proxy trên loopback; nếu người dùng từ host khác cần truy cập, bind proxy vào interface cụ thể và giới hạn bằng firewall. Network private giúp proxy nói chuyện với database mà không cần publish database port ra host.

InfluxDB 3 Core Docker image chạy dưới user không phải root. Với bind mount dữ liệu, chuẩn bị thư mục host có quyền ghi cho UID/GID 1500 theo hướng dẫn cài đặt của release đang dùng. Trong ví dụ này, tạo thư mục dữ liệu trước khi khởi chạy và cấp quyền tối thiểu cho container user.

### 16.3. Kubernetes

Trong Kubernetes:

- Dùng ClusterIP cho InfluxDB service nội bộ.
- Chỉ dùng LoadBalancer/Ingress khi có yêu cầu truy cập qua mạng; cấu hình TLS và authentication tại ingress hoặc InfluxDB.
- NetworkPolicy giới hạn pod nào được truy cập InfluxDB port.
- Mount certificate/private key từ Secret; giới hạn RBAC ai có thể đọc Secret.
- Không đặt token hoặc private key trong ConfigMap.
- Nếu TLS termination ở ingress, xác định rõ ingress → pod có dùng TLS hay HTTP và bảo vệ network segment tương ứng.

### 16.4. Cloud security group và private endpoint

Với VM/container trên cloud, dùng security group/firewall rule giới hạn nguồn theo subnet hoặc security group identity. Ưu tiên private endpoint/private network cho database và chỉ đưa reverse proxy/load balancer ra mạng người dùng.

Với InfluxDB Cloud, endpoint HTTPS do nhà cung cấp quản lý; tổ chức vẫn cần kiểm soát outbound policy, secret/token, client trust và access policy. Không tự mở inbound database port nếu dịch vụ Cloud không yêu cầu.

### 16.5. Explorer và token được cấu hình sẵn

Nếu Explorer có một token được cấu hình trước, quyền truy cập vào Explorer có thể tương đương quyền sử dụng token đó. Dùng token least privilege, yêu cầu sign-in nếu sản phẩm hỗ trợ, bind local/private và đặt authentication proxy cho remote access. Không public Explorer chỉ vì API InfluxDB chính đã được bảo vệ.

## 17. Kiểm tra TLS từ phía client và từ mạng thực tế

Không chỉ kiểm tra bằng cách truy cập `localhost` trên chính server. Client production có thể dùng DNS, proxy, route, CA store và firewall khác. Kiểm tra từ ít nhất một host thuộc mỗi nhóm: Telegraf, ứng dụng, admin và proxy.

### 17.1. Xác minh chain và hostname bằng OpenSSL

~~~bash
openssl s_client \
  -connect influxdb.prod.internal:8086 \
  -servername influxdb.prod.internal \
  -CAfile /etc/ssl/influxdb/internal-root-ca.pem \
  -verify_return_error \
  -verify_hostname influxdb.prod.internal \
  </dev/null
~~~

Kết quả xác minh thành công thường hiển thị verify return code 0 (ok). Kiểm tra negotiated TLS version và certificate chain trong output. Nếu dùng proxy, chạy kiểm tra riêng cho endpoint proxy và endpoint upstream từ proxy host.

### 17.2. Xác minh HTTP API qua HTTPS

Với InfluxDB 2.x:

~~~bash
curl --cacert /etc/ssl/influxdb/internal-root-ca.pem \
  --verbose \
  https://influxdb.prod.internal:8086/api/v2/ping
~~~

Nếu đang kiểm tra endpoint proxy:

~~~bash
curl --cacert /etc/ssl/influxdb/internal-root-ca.pem \
  --verbose \
  https://influxdb.example.internal/api/v2/ping
~~~

TLS handshake thành công nhưng HTTP trả 401/403 vẫn có thể chứng minh đường TLS đã hoạt động; tiếp tục kiểm tra token/authorization riêng. Ngược lại, HTTP 200 từ một endpoint không chứng minh client đã xác minh đúng certificate nếu lệnh dùng chế độ bỏ qua verification.

### 17.3. Kiểm tra listener và firewall

Trên Linux, xác minh process đang listen trên interface/port dự kiến:

~~~bash
sudo ss -lntp
~~~

Kiểm tra từ máy client:

~~~powershell
Test-NetConnection influxdb.example.internal -Port 443
Test-NetConnection influxdb.prod.internal -Port 8086
~~~

Kết quả TCP reachability chỉ xác minh đường mạng/cổng mở; nó không xác minh TLS certificate hoặc API authorization. Sau đó chạy OpenSSL/cURL với CA trust và kiểm tra API.

### 17.4. Kiểm tra từ Telegraf thực tế

Sau khi cấu hình `tls_ca`, khởi chạy Telegraf trong staging bằng đúng service account và kiểm tra log của output plugin để xác minh kết nối tới endpoint. Nếu Telegraf chạy dưới service account, xác minh account đó đọc được CA/client key file. Kiểm tra DNS resolution và hostname SAN từ chính container/host Telegraf, không chỉ từ máy admin.

## 18. Xoay vòng và vận hành certificate

Certificate là tài sản có vòng đời. Không chờ đến khi certificate hết hạn mới thay.

### 18.1. Quy trình rotation server certificate

1. Kiểm tra ngày hết hạn, SAN, issuer, chain và thuật toán của certificate hiện tại.
2. Tạo CSR/certificate mới với SAN đúng hostname/IP mà client thực sự dùng.
3. Nếu đổi CA, phân phối CA mới tới trust store của proxy, Telegraf, JVM, CLI và monitoring **trước** khi chuyển server certificate.
4. Đưa certificate chain và private key mới vào secret store/volume mount với permission tối thiểu.
5. Cập nhật cấu hình InfluxDB hoặc reverse proxy theo đúng nơi kết thúc TLS.
6. Thực hiện restart/reload theo yêu cầu của phiên bản/service. Không giả định mọi phiên bản InfluxDB tự reload certificate khi file thay đổi.
   InfluxDB OSS 1.x hỗ trợ reload TLS certificate bằng SIGHUP từ v1.12.3; kiểm tra đúng release và service manager trước khi dùng. NGINX có thể reload sau khi nginx -t thành công.
7. Kiểm tra từ proxy và từng loại client bằng OpenSSL/cURL/Telegraf.
8. Sau khi toàn bộ client đã tin cậy chain mới, thu hồi/xóa certificate và CA cũ theo chính sách.

### 18.2. Rotation client certificate khi dùng mTLS

Phát hành client certificate mới trước khi thu hồi certificate cũ. Nếu proxy trust một client CA, có thể triển khai giai đoạn overlap trust cho CA cũ và mới, cập nhật Telegraf agents, xác minh kết nối rồi thu hẹp trust list. Không chia sẻ cùng một private key client cho toàn bộ fleet nếu có thể cấp identity riêng theo agent/nhóm agent.

### 18.3. Theo dõi expiry và thay đổi

Theo dõi:

- Certificate còn bao nhiêu ngày tới expiry.
- Certificate nào sắp hết hạn trên từng hostname.
- CA/intermediate nào sắp hết hạn.
- Client nào còn dùng CA/certificate cũ.
- Kết quả TLS handshake sau mỗi lần deploy/rotation.

Đặt cảnh báo trước hạn đủ lâu để có thể cấp lại và cập nhật các client ở nhiều mạng. Lưu audit record cho việc cấp phát, thay thế và thu hồi certificate; không lưu private key vào audit log.

## 19. Chẩn đoán lỗi TLS, proxy và mạng

| Triệu chứng | Nguyên nhân thường gặp | Hướng kiểm tra |
|---|---|---|
| `certificate signed by unknown authority` | Client không trust root/intermediate CA | Cài đúng CA bundle vào OS/JVM/Telegraf/proxy |
| `certificate is valid for X, not Y` | URL hostname/IP không khớp SAN | Dùng hostname có trong SAN hoặc cấp certificate có SAN đúng |
| `certificate has expired` | Certificate hết hạn | Cấp certificate mới, kiểm tra clock và quy trình renewal |
| `certificate is not yet valid` | Clock client/server sai hoặc Not Before ở tương lai | Kiểm tra NTP/time sync và thời hạn certificate |
| `bad certificate` trong TLS handshake | Client certificate không được trust hoặc sai EKU/chain | Kiểm tra mTLS CA, client cert và key |
| `no shared cipher` hoặc protocol version alert | TLS min version/cipher không giao nhau | Đối chiếu policy client, proxy và InfluxDB |
| `connection refused` | Service không listen trên IP/port hoặc service chưa chạy | Kiểm tra bind address, process và port |
| TCP timeout | Firewall, route, security group hoặc DNS | Kiểm tra từ host client, proxy và network ACL |
| NGINX `502 Bad Gateway` | Upstream không reachable, sai scheme/port hoặc cert backend lỗi | Kiểm tra proxy_pass, upstream listener, CA và SAN |
| HTTP `413 Request Entity Too Large` | Proxy request body limit quá nhỏ | Điều chỉnh client_max_body_size theo batch size hợp lệ |
| HTTP `504 Gateway Timeout` | Proxy timeout thấp hơn thời gian query/write | Điều chỉnh timeout có giới hạn; kiểm tra query/server latency |
| Hoạt động bằng localhost nhưng lỗi từ máy khác | Bind loopback hoặc firewall chặn remote | Kiểm tra listener IP, firewall và route |
| Container truy cập được nhưng bên ngoài vẫn vào được | Docker publish port trên 0.0.0.0 hoặc firewall rule khác | Kiểm tra port mapping và firewall từ host khác |
| TLS thành công nhưng API trả 401/403 | Token/user hoặc quyền API không đúng | Kiểm tra auth/token scope riêng với TLS |
| Chỉ một Telegraf agent lỗi | CA file permission, DNS/SAN hoặc client clock riêng | Kiểm tra từ đúng host/container và service account đó |

### 19.1. Lỗi SAN khi truy cập bằng IP

Một lỗi phổ biến là certificate chỉ có DNS SAN, trong khi Telegraf hoặc scraper truy cập bằng IP. Ví dụ:

~~~text
URL: https://10.20.4.15:8086
Certificate SAN: DNS:influxdb.prod.internal
~~~

Client không thể suy ra IP đó chính là hostname trong SAN. Sửa URL sang DNS name phù hợp hoặc cấp certificate mới có IP SAN; không bỏ qua verification để che lỗi cấu hình.

### 19.2. Phân biệt lỗi TLS và lỗi HTTP

- TLS handshake lỗi: kiểm tra chain, SAN, key, protocol/cipher, SNI và thời hạn.
- TLS thành công nhưng HTTP 401/403: kiểm tra token, user và authorization.
- HTTP 413: kiểm tra body limit của proxy/server.
- HTTP 429/5xx: kiểm tra rate limit, capacity và backend health.
- HTTP 502/504: kiểm tra upstream connectivity, scheme, timeout và proxy logs.

Không thay đổi đồng thời TLS, token, firewall và proxy settings trong cùng một lần debug. Thay một lớp mỗi lần, giữ log và phép thử có thể lặp lại.

## 20. Bài thực hành: bảo vệ InfluxDB 2.x qua reverse proxy

Mục tiêu: Telegraf và ứng dụng chỉ truy cập endpoint HTTPS ở proxy; InfluxDB OSS 2.x chỉ lắng nghe loopback.

### Bước 1 — Chuẩn bị certificate

Tạo hoặc nhận certificate từ CA phù hợp cho hostname `influxdb.example.internal`. Certificate phải có DNS SAN này; chuẩn bị full chain và private key riêng. Cài root CA vào trust store của máy Telegraf và ứng dụng.

### Bước 2 — Bind InfluxDB vào loopback

Khởi động InfluxDB 2.x với HTTP bind address loopback:

~~~bash
influxd --http-bind-address="127.0.0.1:8086"
~~~

Trong ví dụ này TLS kết thúc ở NGINX. Không publish `8086` ra mạng; firewall cũng phải chặn kết nối từ subnet client tới upstream port.

### Bước 3 — Cấu hình NGINX

Tạo HTTPS virtual host theo mục 13.1, dùng certificate cho `influxdb.example.internal`, proxy tới `127.0.0.1:8086` và đặt request body limit/timeout phù hợp.

Kiểm tra syntax trước khi reload:

~~~bash
sudo nginx -t
sudo systemctl reload nginx
~~~

### Bước 4 — Kiểm tra từ client

~~~bash
curl --cacert /etc/ssl/certs/company-root-ca.pem \
  https://influxdb.example.internal/api/v2/ping
~~~

Xác nhận hostname, chain và TLS handshake thành công. Nếu API yêu cầu token, dùng request có authentication để kiểm tra quyền đọc/ghi.

### Bước 5 — Cấu hình Telegraf

Đặt output URL thành `https://influxdb.example.internal`, cấu hình token có quyền write đúng bucket và `tls_ca` trỏ tới CA bundle. Giữ `insecure_skip_verify=false`. Restart/reload Telegraf theo quy trình và kiểm tra log.

### Bước 6 — Kiểm tra giới hạn mạng

- Từ Telegraf host: truy cập HTTPS proxy port 443 thành công.
- Từ Telegraf host: truy cập trực tiếp `influxdb-host:8086` thất bại.
- Từ admin subnet: truy cập proxy theo allowlist thành công.
- Từ subnet không được phép: proxy/database port không reachable.
- Từ InfluxDB host: listener upstream chỉ bind loopback.

### Bước 7 — Thử rotation trên staging

Thay certificate proxy bằng certificate mới cùng CA, reload NGINX, xác minh client không cần tắt verification. Nếu đổi CA, phân phối CA mới cho client trước khi đổi certificate server.

## 21. Câu hỏi tự đánh giá

1. TLS bảo vệ những thuộc tính nào của kết nối?  
   **Đáp án:** Confidentiality và integrity; khi client xác minh certificate, TLS còn xác thực danh tính server.

2. Vì sao certificate phải có SAN đúng hostname?  
   **Đáp án:** Client hiện đại xác minh hostname/IP theo Subject Alternative Name; certificate không có SAN phù hợp sẽ bị từ chối.

3. TLS termination tại reverse proxy có mã hóa đoạn proxy tới InfluxDB không?  
   **Đáp án:** Không nếu proxy dùng HTTP upstream. Muốn mã hóa chặng đó, dùng HTTPS upstream và xác minh certificate backend.

4. `tls_ca` trong Telegraf dùng làm gì?  
   **Đáp án:** Cung cấp CA bundle để Telegraf xác minh server certificate.

5. Khi nào Telegraf cần `tls_cert` và `tls_key`?  
   **Đáp án:** Khi server/proxy yêu cầu client certificate, ví dụ mTLS.

6. Vì sao `insecure_skip_verify=true` không phù hợp production?  
   **Đáp án:** Client bỏ xác minh chain/hostname, làm mất khả năng xác thực server và dễ bị machine-in-the-middle.

7. Cổng 8088 cần được giới hạn trong trường hợp nào?  
   **Đáp án:** InfluxDB OSS 1.x remote backup/restore; chỉ mở cho host backup hoặc subnet quản trị cần thiết.

8. `--http-bind` mặc định của InfluxDB 3 Core là gì?  
   **Đáp án:** `0.0.0.0:8181`; cần chỉ định interface cụ thể nếu không muốn listener nhận trên mọi interface.

9. mTLS có thay thế InfluxDB token/authorization không?  
   **Đáp án:** Không. mTLS xác thực client ở lớp kết nối; API authorization vẫn quyết định quyền dữ liệu.

10. Vì sao Docker port publishing cần kiểm tra từ host khác?  
    **Đáp án:** Docker có thể thêm firewall/NAT rules riêng và publish port trên mọi interface, ngay cả khi host firewall được cấu hình chặn.

## 22. Checklist trước khi đưa endpoint vào production

- [ ] Đã xác định chính xác InfluxDB version và nơi TLS kết thúc.
- [ ] Đã bật HTTPS cho mọi luồng client đi qua mạng không tin cậy.
- [ ] Certificate có SAN khớp hostname/IP client thực sự sử dụng.
- [ ] Certificate chain đầy đủ và client trust đúng CA.
- [ ] Private key được lưu trong secret store/volume có quyền đọc tối thiểu.
- [ ] TLS minimum version là 1.2 hoặc 1.3 theo compatibility đã kiểm thử.
- [ ] InfluxDB authentication vẫn bật; token/user có quyền tối thiểu.
- [ ] Reverse proxy giữ nguyên API path/method/query string.
- [ ] Nếu upstream đi qua network, proxy xác minh certificate backend qua HTTPS.
- [ ] Không log Authorization header, token hoặc payload nhạy cảm.
- [ ] Body size và timeout của proxy phù hợp batch/query hợp lệ.
- [ ] Database listener bind vào interface cần thiết, không mở mọi interface nếu không cần.
- [ ] Firewall/security group chỉ cho phép nguồn/subnet cần thiết.
- [ ] Port backup/restore và token recovery chỉ mở cho luồng quản trị cần thiết.
- [ ] Docker/Kubernetes port publishing và NetworkPolicy đã được kiểm tra.
- [ ] Telegraf/JVM/CLI trust store có CA cần thiết; verification không bị tắt.
- [ ] Nếu dùng mTLS, client CA, client cert/key và rotation đã được quản lý riêng.
- [ ] Có cảnh báo certificate expiry và lịch rotation.
- [ ] Đã kiểm tra từ host client thật, không chỉ từ localhost.
- [ ] Đã phân biệt lỗi TLS, HTTP authentication, proxy và firewall.

## 23. Tài liệu tham khảo chính thức

1. [Enable TLS encryption — InfluxDB OSS v2](https://docs.influxdata.com/influxdb/v2/admin/security/enable-tls/).
2. [InfluxDB OSS v2 configuration options](https://docs.influxdata.com/influxdb/v2/reference/config-options/).
3. [Enable security and hardening features — InfluxDB OSS v2](https://docs.influxdata.com/influxdb/v2/admin/security/enable-hardening/).
4. [Manage security and authorization — InfluxDB OSS v2](https://docs.influxdata.com/influxdb/v2/admin/security/).
5. [Configure InfluxDB OSS — InfluxDB 1.x](https://docs.influxdata.com/influxdb/v1/administration/config/).
6. [Enable HTTPS with InfluxDB — InfluxDB OSS v1](https://docs.influxdata.com/influxdb/v1/administration/https_setup/).
7. [Manage InfluxDB security — InfluxDB OSS v1](https://docs.influxdata.com/influxdb/v1/administration/security/).
8. [InfluxDB 3 Core configuration options](https://docs.influxdata.com/influxdb3/core/reference/config-options/).
9. [Set up InfluxDB 3 Core and Docker network publishing](https://docs.influxdata.com/influxdb3/core/get-started/setup/).
10. [Network exposure and access control — InfluxDB 3 Explorer](https://docs.influxdata.com/influxdb3/explorer/install/docker/).
11. [Configure TLS for Telegraf plugins](https://docs.influxdata.com/telegraf/v1/configuration/tls/).
12. [Telegraf InfluxDB v2 output plugin](https://docs.influxdata.com/telegraf/v1/output-plugins/influxdb_v2/).
13. [InfluxDB 3 CLI show databases and TLS options](https://docs.influxdata.com/influxdb3/core/reference/cli/influxdb3/show/databases/).
14. [InfluxDB 1.x CLI TLS options](https://docs.influxdata.com/influxdb/v1/tools/shell/).
15. [InfluxDB OSS v1 release notes — mTLS support in v1.13.1](https://docs.influxdata.com/influxdb/v1/about_the_project/releasenotes-changelog/).
16. [InfluxDB Enterprise v1 data node TLS and mTLS configuration](https://docs.influxdata.com/enterprise_influxdb/v1/administration/configure/config-data-nodes/).
17. [NGINX proxy module — upstream TLS verification](https://nginx.org/en/docs/http/ngx_http_proxy_module.html).

**Điểm chốt:** Bảo vệ InfluxDB cần đồng thời xác minh certificate, mã hóa từng chặng mạng, giới hạn interface/port và giữ authentication/authorization. Khi có reverse proxy, hãy xác định rõ TLS termination và upstream scheme; khi dùng Telegraf/Java, cài CA vào trust store và giữ verification bật. Bind database vào private interface, chỉ mở endpoint cần thiết cho đúng subnet và kiểm tra kết nối từ client thực tế sau mỗi lần thay đổi certificate hoặc firewall.
