# Mutual TLS và xác thực client bằng chứng chỉ trong RabbitMQ

Một service gửi sự kiện đơn hàng qua RabbitMQ có thể kết nối bằng `amqp://` với username/password. Cách này dễ triển khai nhưng yêu cầu quản lý mật khẩu, kiểm soát kênh truyền và bảo vệ thông tin xác thực. **Mutual TLS (mTLS)** cung cấp một lớp bảo vệ khác: **client xác minh chứng chỉ của RabbitMQ server, đồng thời server yêu cầu và xác minh chứng chỉ của client**. Khi kết hợp thêm **SASL EXTERNAL** và plugin xác thực bằng chứng chỉ của RabbitMQ, ứng dụng còn có thể **đăng nhập bằng danh tính X.509** thay vì gửi mật khẩu trong phiên AMQP.

Bài thuộc chương **Bảo mật** của module RabbitMQ. Các ví dụ sử dụng kết nối **AMQP 0-9-1**, RabbitMQ 4.x, Java Client và Spring Boot/Spring AMQP. Mục tiêu là bảo vệ kết nối publisher/consumer, nhưng các khái niệm cũng hữu ích khi thiết kế cluster, policy và vận hành hạ tầng nhắn tin an toàn. Ví dụ tạo chứng chỉ chỉ dành cho **môi trường lab cô lập**; production phải dùng PKI và secret management được tổ chức phê duyệt.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

- Phân biệt TLS một chiều, **mTLS ở tầng transport**, **SASL EXTERNAL** và **RabbitMQ authorization**.
- Hiểu vai trò CA, certificate chain, private key, SAN, EKU, keystore và truststore.
- Cấu hình RabbitMQ TLS listener để xác minh **và bắt buộc** client certificate.
- Bật `rabbitmq_auth_mechanism_ssl`, ánh xạ chứng chỉ sang RabbitMQ username và cấp quyền vhost tối thiểu.
- Kết nối từ Java RabbitMQ Client với `SSLContext`, `DefaultSaslConfig.EXTERNAL` và hostname verification.
- Cấu hình ứng dụng Spring Boot AMQP 0-9-1 dùng keystore/truststore và cơ chế SASL EXTERNAL.
- Thực hành các ca thành công, không có chứng chỉ, CA sai, SAN sai, user không tồn tại và quyền vhost bị từ chối.
- Lập quy trình rotation, audit, giám sát hết hạn chứng chỉ và xử lý lỗi an toàn.

## 2. Ba tầng bảo mật không được đánh đồng

**TLS** mã hóa dữ liệu trên đường truyền và giúp các bên chứng minh danh tính mật mã của họ. **SASL** là bước xác thực danh tính ở giao thức AMQP 0-9-1. **Authorization** quyết định user sau khi xác thực có được truy cập vhost, publish exchange hoặc consume queue hay không.

| Cơ chế | Câu hỏi trả lời | Ví dụ cấu hình | Nếu thiếu |
| --- | --- | --- | --- |
| TLS mã hóa | Dữ liệu có được mã hóa khi truyền không? | `listeners.ssl.default=5671` | Có thể lộ traffic khi dùng TCP thuần |
| Server certificate validation | Client có đang nói chuyện với đúng RabbitMQ server không? | CA truststore + hostname verification | Có rủi ro kết nối nhầm server/MITM |
| Client certificate verification (mTLS) | Server có xác minh danh tính chứng chỉ client không? | `verify_peer` + `fail_if_no_peer_cert=true` | Client thiếu cert vẫn có thể vào bước tiếp theo |
| SASL EXTERNAL + cert mapping | Client được nhận diện thành **RabbitMQ user nào**? | Plugin `rabbitmq_auth_mechanism_ssl`, `ssl_cert_login_from` | TLS thành công nhưng AMQP login bằng cert không hoạt động |
| Vhost/resource authorization | User được thao tác vào đâu? | `rabbitmqctl set_permissions` | Auth thành công nhưng bị từ chối truy cập hoặc thao tác |

### 2.1. Sơ đồ luồng kết nối

```mermaid
sequenceDiagram
    participant C as Orders Java Client
    participant B as RabbitMQ TLS Listener
    participant A as AMQP Auth / ACL
    C->>B: TLS ClientHello
    B-->>C: Server certificate + chain
    Note over C: Kiểm CA, hạn dùng,<br/>SAN khớp hostname
    B->>C: Yêu cầu client certificate
    C-->>B: Client certificate + proof of private key
    Note over B: Kiểm chain CA, EKU,<br/>validity, revocation policy
    B-->>C: TLS handshake thành công
    C->>A: AMQP connection.start-ok<br/>mechanism=EXTERNAL
    A->>A: Đọc CN/SAN/DN từ client cert<br/>map đến RabbitMQ user
    A->>A: Kiểm user & vhost permissions
    A-->>C: AMQP connection.open-ok
    C->>B: Mở channel, publish/consume qua TLS
```

**Quan trọng:** TLS handshake thành công **không chứng minh** client đã được xác thực là một RabbitMQ user, và đăng nhập thành công **không chứng minh** user có quyền trên tất cả queue/exchange. Mỗi bước có chính sách và log riêng.

### 2.2. TLS một chiều khác mTLS như thế nào?

- **Server-auth TLS:** Client kiểm tra server certificate. Server có thể **không yêu cầu** client certificate; client thường xác thực AMQP bằng `PLAIN`/`AMQPLAIN` trên kênh TLS được mã hóa.
- **mTLS:** Server yêu cầu client certificate và kiểm tra CA/chuỗi chứng chỉ, còn client kiểm tra server certificate và hostname.
- **mTLS + EXTERNAL:** Ngoài hai phía xác minh chứng chỉ ở tầng TLS, RabbitMQ plugin ánh xạ thông tin từ client certificate sang user cho bước AMQP authentication.

Một ứng dụng có thể dùng **mTLS + username/password**, nhưng như vậy client certificate chỉ làm một lớp xác minh TLS; **không tự động thay thế password**. Muốn xác thực bằng certificate, phải cấu hình server và client cùng dùng `EXTERNAL`.

## 3. Các thành phần PKI cần hiểu

| Thành phần | Ví dụ | Vai trò |
| --- | --- | --- |
| Root CA | `ca.crt` + private key CA được bảo vệ | Gốc tin cậy ký server/client certificate |
| Intermediate CA | CA trung gian (tùy hệ thống) | Ký leaf certificate; chain phải đầy đủ |
| Server certificate | `server.crt` | Xác thực RabbitMQ server; SAN phải khớp tên DNS client dùng |
| Server private key | `server.key` | Chỉ ở broker/secret store; không phát cho client |
| Client certificate | `orders-client.crt` | Xác thực mTLS cho orders-service |
| Client private key | `orders-client.key` | Chỉ ở orders-service/secret store; chứng minh sở hữu cert |
| Broker CA bundle | `ca.crt` | RabbitMQ dùng để kiểm tra client certificate chain |
| Java truststore | `truststore.p12` | Client dùng để kiểm tra server certificate chain |
| Java keystore | `client.p12` | Chứa client certificate + private key để trình với RabbitMQ |

### 3.1. Common Name, SAN và Extended Key Usage

**SAN — Subject Alternative Name** là nơi định danh DNS/IP của server hiện đại. Nếu client kết nối đến `rabbitmq.lab.internal`, server certificate phải chứa SAN `DNS:rabbitmq.lab.internal`; chỉ có `CN=localhost` **không đủ** cho hostname verification của đa số TLS client hiện đại.

**EKU — Extended Key Usage** phân biệt chứng chỉ dùng để làm gì:

- Server certificate: EKU `serverAuth`.
- Client certificate: EKU `clientAuth`.

Certificate cũng cần `Key Usage`, `Basic Constraints`, thời hạn hợp lệ, chain CA và thuật toán/kích thước khóa được hạ tầng hỗ trợ. Không nên tái sử dụng cùng một leaf certificate có cả `serverAuth` và `clientAuth` khi không có nhu cầu PKI đặc biệt.

### 3.2. Chứng chỉ không phải là private key

Server/client certificate chứa **public key** và thông tin đã được CA ký; nó có thể được phân phối theo nhu cầu xác minh. **Private key** phải được giữ kín, không đưa lên Git, Docker image công khai, log, HTTP endpoint hoặc gửi qua chat. Nếu lộ client private key, kẻ khác có thể mạo danh service đó cho đến khi chứng chỉ bị thu hồi hoặc hết hạn và kết nối liên quan được xử lý.

**Chú ý:** Chỉ trust một CA không có nghĩa bất kỳ certificate do CA đó ký đều được quyền truy cập mọi vhost. Sau TLS verification còn phải có **username mapping và RabbitMQ permissions**. Khi nhiều service chung CA, cần chính sách cấp phát certificate/identity nghiêm ngặt và cân nhắc CA riêng, trust-store whitelist hoặc các cơ chế xác thực/authorization khác phù hợp.

## 4. Cấu hình RabbitMQ TLS listener bắt buộc client certificate

Đây là cấu hình `rabbitmq.conf` minh họa cho một **broker lab**. Các đường dẫn là file **PEM tồn tại trên máy/volume của RabbitMQ node**, không phải trên máy client.

```ini
# AMQP over TLS (mặc định thường dùng port 5671).
listeners.ssl.default = 5671

# Chỉ cho phép client AMQP kết nối qua TLS trong lab này.
# Cẩn trọng nếu hệ thống hiện còn client AMQP TCP port 5672.
listeners.tcp = none

# CA tin cậy để xác minh client certificate.
ssl_options.cacertfile = /etc/rabbitmq/tls/ca.crt

# Danh tính và private key của RabbitMQ server.
ssl_options.certfile = /etc/rabbitmq/tls/server.crt
ssl_options.keyfile = /etc/rabbitmq/tls/server.key

# Kiểm tra chứng chỉ phía client và TỪ CHỐI client không gửi cert.
ssl_options.verify = verify_peer
ssl_options.fail_if_no_peer_cert = true

# Chỉ TLS versions phù hợp policy hạ tầng; ví dụ TLS 1.2/1.3.
# Chọn syntax/tập cipher dựa trên RabbitMQ + Erlang/OTP đang chạy.
```

**Hai dòng quyết định mTLS phía server:**

1. `ssl_options.verify=verify_peer` bật peer certificate verification theo CA bundle/các giới hạn trust.
2. `ssl_options.fail_if_no_peer_cert=true` buộc TLS client phải trình chứng chỉ; nếu để `false`, client không có certificate có thể vẫn bắt tay TLS thành công.

Nếu đặt `listeners.tcp=none` trên broker đang có client dùng port 5672, các client đó sẽ mất đường kết nối sau khi áp dụng cấu hình. Trong production cần **kế hoạch migration, triển khai mTLS có giai đoạn và rollback** chứ không tắt listener cũ tùy tiện.

### 4.1. Xác minh broker thật sự lắng nghe TLS

```bash
# Trên máy/Pod RabbitMQ:
rabbitmq-diagnostics listeners

# Hoặc:
rabbitmq-diagnostics status
```

Tìm listener giao thức `amqp/ssl` ở port `5671`. Thay đổi file `rabbitmq.conf` cần được broker tải lại qua quy trình triển khai/restart phù hợp. Đừng suy luận \"đã bật TLS\" chỉ vì một file config được sửa; kiểm tra **effective configuration, listener và broker logs**.

### 4.2. Tránh nhầm TLS cho ứng dụng với TLS khác

| Đường kết nối | Ví dụ | Cấu hình độc lập |
| --- | --- | --- |
| Java Client ↔ AMQP listener | `amqps://rabbitmq.lab.internal:5671` | `listeners.ssl.*` và `ssl_options.*` |
| HTTP Management UI/API | `https://...:15671` | `management.ssl.*`, không tự bật chỉ vì AMQP dùng TLS |
| RabbitMQ node ↔ node | Erlang distribution | Cấu hình inter-node TLS riêng |
| MQTT/STOMP/Streams | Plugins/protocols tương ứng | TLS listener theo protocol đó |

Bảo vệ AMQP listener không tự động mã hóa HTTP Management API hoặc inter-node traffic. Nếu có proxy/load balancer terminate TLS, phải xác định **proxy hay RabbitMQ** thực sự xác minh client cert; một mTLS handshake với proxy **không tự biến thành** chứng chỉ TLS peer tại RabbitMQ node phía sau.

## 5. Xác thực AMQP bằng X.509: bật plugin và SASL EXTERNAL

**Đây là bước khác với bật mTLS listener.** RabbitMQ có plugin `rabbitmq_auth_mechanism_ssl` để ánh xạ client certificate thành RabbitMQ user khi AMQP client chọn cơ chế `EXTERNAL`.

Trên node RabbitMQ trong môi trường lab:

```bash
rabbitmq-plugins enable rabbitmq_auth_mechanism_ssl
rabbitmq-plugins list --enabled
```

Sau đó bổ sung vào `rabbitmq.conf`:

```ini
# Chỉ nhận AMQP authentication bằng certificate cho lab EXTERNAL.
auth_mechanisms.1 = EXTERNAL

# Lấy username từ Subject CN của client certificate.
ssl_cert_login_from = common_name
```

Một client certificate có `Subject: CN=orders_client` sẽ được ánh xạ thành RabbitMQ username `orders_client` nếu client sử dụng `EXTERNAL`. **RabbitMQ user tương ứng phải tồn tại** trong backend xác thực/authorization được cấu hình và phải có quyền trên vhost.

Nếu muốn hỗ trợ **chuyển đổi có giai đoạn**, có thể cho phép thêm `PLAIN` trên TLS listener:

```ini
auth_mechanisms.1 = EXTERNAL
auth_mechanisms.2 = PLAIN
```

**Cảnh báo:** Khi giữ `PLAIN`, client có thể vẫn đăng nhập bằng password nếu cơ chế và user cho phép. Tổ chức yêu cầu **certificate-only authentication** nên hạn chế cơ chế này trên listener/vhost phù hợp hoặc xóa mật khẩu của user chỉ dùng certificate và kiểm thử rằng password không thể dùng làm đường vòng. `ssl_options.fail_if_no_peer_cert=true` vẫn bắt buộc client trình chứng chỉ ở tầng TLS dù chọn `PLAIN`.

### 5.1. User identity lấy từ certificate field nào?

```ini
# Lựa chọn đơn giản cho lab:
ssl_cert_login_from = common_name
```

| Giá trị | Username được rút ra từ | Lưu ý |
| --- | --- | --- |
| `distinguished_name` | **Toàn bộ Subject DN**; đây là mặc định của RabbitMQ | Phải tạo user khớp chính xác chuỗi DN |
| `common_name` | Subject CN | Dễ đọc; CA phải bảo đảm CN không bị mạo danh/trùng tên |
| `subject_alternative_name` | Một mục SAN, ví dụ DNS hoặc email | Cần cấu hình thêm `ssl_cert_login_san_type` và `ssl_cert_login_san_index` |

Ví dụ server dùng `ssl_cert_login_from=common_name` mà client cert có `CN=payments_client` thì RabbitMQ tìm user `payments_client`, **không** tự dùng `orders_client` chỉ vì ứng dụng có trường `username=orders_client` trong cấu hình Java. Với `EXTERNAL`, username/password do client nhập thông thường **không phải nguồn xác thực**.

Trong production, SAN-based service identity thường quản trị rõ hơn so với CN chung chung, nhưng phải chọn format/kiểu SAN phù hợp với PKI và phiên bản RabbitMQ. Không sửa mapping từ CN sang DN/SAN khi các certificate và account cũ chưa được migration.

### 5.2. Tạo user được xác thực bằng chứng chỉ và cấp quyền

Lab dùng internal backend; lệnh quản trị phải chạy từ account có quyền:

```bash
rabbitmqctl add_vhost tls_lab

# Chỉ chạy một lần khi user chưa tồn tại; ví dụ mật khẩu tạm.
# Không dùng password thật trong shell history/CI logs.
rabbitmqctl add_user orders_client 'LAB_TEMP_PASSWORD_CHANGE_ME'

# Để account này không đăng nhập qua PLAIN với password:
rabbitmqctl clear_password orders_client

# Quyền rộng CHỈ dành cho vhost lab cách ly.
rabbitmqctl set_permissions -p tls_lab orders_client '.*' '.*' '.*'

rabbitmqctl list_users
rabbitmqctl list_permissions -p tls_lab
```

Mật khẩu bị xóa không ngăn `EXTERNAL`, vì danh tính được xác minh dựa trên certificate và backend user. Trong production, cấp **least privilege**:

- Publisher chỉ có quyền `write` trên exchange cần publish.
- Consumer có `read` trên queue cần đọc.
- Quyền `configure` chỉ dành cho service thực sự cần tạo/sửa topology.
- Tách user và certificate cho mỗi service, giới hạn vhost và phân quyền rõ ràng.

**Không tạo user `guest` cho mTLS** và không cấp tag `administrator` cho producer/consumer ứng dụng. Nếu tổ chức dùng LDAP/OAuth/backend khác, phải kiểm tra cơ chế mapping và quyền trong backend đó, không mặc định `rabbitmqctl add_user` áp dụng cho mọi backend.

## 6. Tạo bộ chứng chỉ cho lab bằng OpenSSL

Ở môi trường production, chứng chỉ nên do **PKI nội bộ/CA được phê duyệt** cấp với quy trình kiểm tra danh tính, vòng đời và rotation. Ví dụ dưới đây tự tạo **CA và private key không mã hóa chỉ để học trên máy lab cô lập**. Tuyệt đối không tái sử dụng CA/private key này cho production.

### 6.1. Tạo CA thử nghiệm

```bash
# Chạy trong một thư mục lab mới, quyền truy cập chỉ dành cho người học.
# KHÔNG chạy trong repository hoặc thư mục public/shared.
umask 077

openssl req -x509 -newkey rsa:3072 -sha256 -days 30 -nodes \
  -keyout ca.key -out ca.crt \
  -subj "/CN=RabbitMQ Lab CA" \
  -addext "basicConstraints=critical,CA:TRUE" \
  -addext "keyUsage=critical,keyCertSign,cRLSign"
```

Ở lab, `ca.key` là khóa ký chứng chỉ. **Không copy `ca.key` vào RabbitMQ node hoặc client.** Chỉ phân phối `ca.crt` tới bên cần tin CA; giữ khóa CA ở nơi được bảo vệ. Trong production, một root CA thường offline hoặc được bảo vệ bằng HSM/secret manager phù hợp.

### 6.2. Tạo server certificate có SAN và EKU `serverAuth`

```bash
openssl req -new -newkey rsa:3072 -nodes \
  -keyout server.key -out server.csr \
  -subj "/CN=localhost"

cat > server.ext <<'EOF'
basicConstraints=critical,CA:FALSE
keyUsage=critical,digitalSignature,keyEncipherment
extendedKeyUsage=serverAuth
subjectAltName=DNS:localhost,DNS:rabbitmq.lab.internal
EOF

openssl x509 -req -in server.csr -CA ca.crt -CAkey ca.key \
  -CAcreateserial -out server.crt -days 30 -sha256 \
  -extfile server.ext
```

Ví dụ client sẽ kết nối đến hostname `localhost`, nên server certificate có `DNS:localhost`. Nếu ứng dụng thật dùng `rmq.prod.example.com`, certificate phải có tên đó trong SAN, và client phải dùng đúng tên DNS để hostname verification thành công. **Đừng đổi sang IP hoặc tắt hostname verification để chữa lỗi SAN**.

### 6.3. Tạo client certificate có `CN=orders_client`

```bash
openssl req -new -newkey rsa:3072 -nodes \
  -keyout orders-client.key -out orders-client.csr \
  -subj "/CN=orders_client"

cat > client.ext <<'EOF'
basicConstraints=critical,CA:FALSE
keyUsage=critical,digitalSignature,keyEncipherment
extendedKeyUsage=clientAuth
EOF

openssl x509 -req -in orders-client.csr -CA ca.crt -CAkey ca.key \
  -CAcreateserial -out orders-client.crt -days 30 -sha256 \
  -extfile client.ext

# Thu hẹp quyền private keys trong lab Linux/macOS.
chmod 600 ca.key server.key orders-client.key
```

Ở phần 5, `ssl_cert_login_from=common_name` nên client certificate phải mang `CN=orders_client` để map sang RabbitMQ user cùng tên. Đừng nhầm client certificate với server certificate: hai chứng chỉ có **EKU khác nhau**. Certificate client không cần SAN trùng với server DNS để đăng nhập; hostname verification của client áp dụng cho **server certificate**.

### 6.4. Kiểm tra nội dung và thời hạn chứng chỉ

```bash
openssl x509 -in server.crt -noout -subject -issuer -dates
openssl x509 -in orders-client.crt -noout -subject -issuer -dates

# Kiểm tra chi tiết SAN/EKU/KU của cả hai chứng chỉ:
openssl x509 -in server.crt -noout -text
openssl x509 -in orders-client.crt -noout -text

# Kiểm chuỗi tin cậy và mục đích:
openssl verify -CAfile ca.crt -purpose sslserver server.crt
openssl verify -CAfile ca.crt -purpose sslclient orders-client.crt
```

Trước khi đưa chứng chỉ vào service, kiểm tra cả `Subject Alternative Name`, `Extended Key Usage`, `notBefore/notAfter` và issuer/CA chain. Với chứng chỉ lab, server SAN cần có `DNS:localhost` và client certificate cần có `CN=orders_client`.

### 6.5. Đặt certificate ở phía RabbitMQ

Broker cần các file theo `rabbitmq.conf` của phần 4:

```text
/etc/rabbitmq/tls/
  ca.crt          # CA public certificate để verify client
  server.crt      # Server leaf certificate (có thể kèm chain cần thiết)
  server.key      # Server PRIVATE KEY, quyền đọc hạn chế
```

Nếu RabbitMQ chạy trong container/Kubernetes, mount chúng bằng secret/volume có quyền đọc phù hợp. Kiểm tra **user chạy RabbitMQ** có thể đọc file và các thư mục cha. Không copy khóa CA vào broker. Khi đổi certificate path hoặc listener configuration, cần triển khai/restart theo quy trình đang áp dụng và xác nhận listener hoạt động.

## 7. Chuyển client certificate/CA sang Java KeyStore

RabbitMQ server đọc PEM trực tiếp, còn Java TLS API thường dùng **PKCS#12 keystore** và **truststore**. Chúng có trách nhiệm khác nhau:

| File | Chứa gì | Bên sử dụng |
| --- | --- | --- |
| `orders-client.p12` | Private key + client certificate/chain | Java client `KeyManagerFactory` |
| `rabbit-truststore.p12` | CA certificate tin cậy để verify broker | Java client `TrustManagerFactory` |
| `server.crt`/`server.key` | Server identity | RabbitMQ Erlang/OTP TLS stack |

### 7.1. Tạo PKCS#12 client keystore

```bash
# OpenSSL hỏi mật khẩu bảo vệ file .p12 khi export.
openssl pkcs12 -export \
  -inkey orders-client.key \
  -in orders-client.crt \
  -certfile ca.crt \
  -name "orders-client" \
  -out orders-client.p12
```

Không dùng password ví dụ hard-code trong `application.yml`, Java source hoặc Docker image. Với Spring Boot, đưa keystore password qua biến môi trường/secret store. Nếu file PKCS#12 dùng mật khẩu private key riêng, Java `KeyManagerFactory.init` phải dùng đúng key password tương ứng.

### 7.2. Tạo truststore chứa CA certificate

```bash
# keytool sẽ hỏi password truststore và xác nhận CA.
keytool -importcert \
  -alias rabbitmq-lab-ca \
  -file ca.crt \
  -keystore rabbit-truststore.p12 \
  -storetype PKCS12

# Chỉ kiểm danh sách certificate public (không in private key).
keytool -list -keystore rabbit-truststore.p12 -storetype PKCS12
```

Một truststore chứa **CA công khai**, không phải client private key. Không nhập nhầm client private key vào truststore. Trong production có thể sử dụng **Spring SSL bundles**, JKS/PKCS12 hoặc runtime-managed trust roots, nhưng phải bảo đảm truststore/keystore đúng certificate và đúng vòng đời.

### 7.3. Phân biệt keystore và truststore khi debug

- Sai `orders-client.p12`: client có thể không trình được chứng chỉ, hoặc trình sai `CN`/EKU.
- Sai `rabbit-truststore.p12`: client không tin server certificate; TLS handshake thất bại.
- Broker thiếu đúng CA trong `ssl_options.cacertfile`: server không tin client certificate; TLS handshake thất bại.
- Trust CA đúng nhưng SAN sai: client vẫn **phải từ chối server** do hostname không khớp.
- TLS thành công nhưng account `orders_client` không tồn tại hoặc không có quyền: **AMQP authentication/authorization thất bại**, không nhất thiết là TLS.

## 8. Java RabbitMQ Client: TLS + hostname verification + EXTERNAL

Đoạn sau sử dụng dependency `com.rabbitmq:amqp-client` (phiên bản ổn định tương thích JDK ứng dụng). Ví dụ đọc đường dẫn và mật khẩu từ **biến môi trường thử nghiệm** thay vì hard-code:

```text
RABBITMQ_HOST=localhost
RABBITMQ_PORT=5671
RABBITMQ_VHOST=tls_lab
RABBITMQ_CLIENT_P12=/secrets/orders-client.p12
RABBITMQ_TRUST_P12=/secrets/rabbit-truststore.p12
RABBITMQ_CLIENT_P12_PASSWORD=<secret injected>
RABBITMQ_TRUST_P12_PASSWORD=<secret injected>
```

**`MtlsExternalClient.java`**

```java
package example.rabbitmq.security;

import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import com.rabbitmq.client.DefaultSaslConfig;

import javax.net.ssl.KeyManagerFactory;
import javax.net.ssl.SSLContext;
import javax.net.ssl.TrustManagerFactory;
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.security.KeyStore;
import java.util.Arrays;

public final class MtlsExternalClient {

    private static String required(String name) {
        String value = System.getenv(name);
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException("Missing env: " + name);
        }
        return value;
    }

    private static SSLContext buildSslContext() throws Exception {
        char[] keyPassword = required(
                "RABBITMQ_CLIENT_P12_PASSWORD").toCharArray();
        char[] trustPassword = required(
                "RABBITMQ_TRUST_P12_PASSWORD").toCharArray();

        try {
            KeyStore keys = KeyStore.getInstance("PKCS12");
            try (InputStream in = Files.newInputStream(
                    Path.of(required("RABBITMQ_CLIENT_P12")))) {
                keys.load(in, keyPassword);
            }

            KeyManagerFactory kmf =
                    KeyManagerFactory.getInstance(
                            KeyManagerFactory.getDefaultAlgorithm());
            kmf.init(keys, keyPassword);

            KeyStore trusted = KeyStore.getInstance("PKCS12");
            try (InputStream in = Files.newInputStream(
                    Path.of(required("RABBITMQ_TRUST_P12")))) {
                trusted.load(in, trustPassword);
            }

            TrustManagerFactory tmf =
                    TrustManagerFactory.getInstance(
                            TrustManagerFactory.getDefaultAlgorithm());
            tmf.init(trusted);

            // Cho phép runtime chọn TLS 1.2/1.3 phù hợp policy JDK.
            SSLContext ssl = SSLContext.getInstance("TLS");
            ssl.init(kmf.getKeyManagers(), tmf.getTrustManagers(), null);
            return ssl;
        } finally {
            Arrays.fill(keyPassword, '\0');
            Arrays.fill(trustPassword, '\0');
        }
    }

    public static void main(String[] args) throws Exception {
        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost(required("RABBITMQ_HOST"));
        factory.setPort(Integer.parseInt(
                System.getenv().getOrDefault("RABBITMQ_PORT", "5671")));
        factory.setVirtualHost(
                System.getenv().getOrDefault("RABBITMQ_VHOST", "tls_lab"));

        factory.useSslProtocol(buildSslContext());
        factory.enableHostnameVerification();

        // Đây mới là bước yêu cầu SASL EXTERNAL thay vì PLAIN.
        factory.setSaslConfig(DefaultSaslConfig.EXTERNAL);

        // Đoạn lab không yêu cầu recovery tự động.
        factory.setAutomaticRecoveryEnabled(false);

        try (Connection connection =
                     factory.newConnection("orders-mtls-lab");
             Channel channel = connection.createChannel()) {
            System.out.println(
                    "TLS + EXTERNAL login succeeded: " + connection.isOpen());
            // Tại đây chỉ thao tác exchange/queue đã được cấp quyền.
        }
    }
}
```

**Giải thích bốn điểm không được bỏ qua:**

1. `KeyManagerFactory` cung cấp **client private key và certificate** để trình khi server yêu cầu.
2. `TrustManagerFactory` cung cấp **CA được client tin cậy** để xác minh server chain.
3. `factory.enableHostnameVerification()` buộc hostname phải khớp SAN; không chỉ kiểm CA rồi chấp nhận mọi tên máy.
4. `factory.setSaslConfig(DefaultSaslConfig.EXTERNAL)` yêu cầu **AMQP certificate-based authentication**. Nếu thiếu, Java Client có thể cố dùng `PLAIN` và kết nối thất bại trên broker chỉ bật EXTERNAL.

Ví dụ cố ý **không gọi** `setUsername`/`setPassword`, bởi broker chỉ bật `EXTERNAL` trong bài lab. Trên một số cấu hình, username/password được cung cấp vẫn bị bỏ qua khi EXTERNAL; không nên dùng chúng như căn cứ đánh giá user đã đăng nhập.

**Không sử dụng** `useSslProtocol()` không có truststore kiểm tra phù hợp rồi kết luận đã an toàn, không cài `TrustManager` luôn trả `true`, không dùng tùy chọn bỏ xác minh hostname để chữa lỗi certificate. Những cấu hình bỏ kiểm tra server giúp kẻ tấn công mạng mạo danh RabbitMQ.

### 8.1. Vì sao connection có thể lỗi dù TLS handshake thành công?

Sau TLS handshake, RabbitMQ mới kiểm user được rút từ certificate, quyền vhost `tls_lab` và cơ chế EXTERNAL. Một cert hợp lệ có `CN=unknown_client` nhưng không tồn tại user đó **có thể qua bước TLS** rồi bị từ chối ở **AMQP login**. Java Client sẽ báo exception khi `newConnection()` và RabbitMQ logs có nguyên nhân authentication. Không mặc định mọi `SSLHandshakeException` đều liên quan username, cũng không mặc định mọi auth error đều là lỗi CA.

## 9. Spring Boot: kết nối RabbitMQ mTLS qua Spring AMQP

Khi ứng dụng dùng `spring-boot-starter-amqp`, hai phần cấu hình cần phối hợp:

1. `spring.rabbitmq.ssl.*` để cung cấp **client keystore, server truststore, TLS và hostname verification** cho connection factory.
2. Một bean `ConnectionFactoryCustomizer` để chọn **SASL EXTERNAL** trên RabbitMQ Java Client bên dưới `CachingConnectionFactory`.

### 9.1. Cấu hình `application.yml`

Ví dụ cho Spring Boot 3.5/4.x, dùng `AMQP 0-9-1` (không phải `spring.amqp.*` của AMQP 1.0):

```yaml
spring:
  rabbitmq:
    host: localhost
    port: 5671
    virtual-host: tls_lab
    ssl:
      enabled: true
      # Không chứa PKCS#12 private key trong source/JAR công khai.
      key-store: file:/run/secrets/rabbitmq/orders-client.p12
      key-store-type: PKCS12
      # key-store-password: đưa qua biến môi trường/secret store
      trust-store: file:/run/secrets/rabbitmq/rabbit-truststore.p12
      trust-store-type: PKCS12
      # trust-store-password: đưa qua biến môi trường/secret store
      validate-server-certificate: true
      verify-hostname: true
```

Các biến môi trường theo quy tắc Spring Boot relaxed binding:

```text
SPRING_RABBITMQ_SSL_KEY_STORE_PASSWORD=<value provided by secret store>
SPRING_RABBITMQ_SSL_TRUST_STORE_PASSWORD=<value provided by secret store>
```

Ứng dụng phải đọc được các file ở đường dẫn bên trong container/JVM. Nếu local lab dùng file `orders-client.p12` trong thư mục người dùng, thay đường dẫn phù hợp **ở profile lab**, không sửa production profile để trỏ đến một nơi không tồn tại.

Trong Spring Boot, `spring.rabbitmq.addresses` nếu dùng dạng `amqps://...` có thể tự bật TLS, nhưng **không tự chọn EXTERNAL**, không tự cấp chứng chỉ, và `amqps` chỉ là transport TLS. `spring.rabbitmq.username`/`password` không phải căn cứ xác thực với cơ chế EXTERNAL; không để password production trong config chỉ vì property tồn tại.

### 9.2. Bean bắt buộc cho SASL EXTERNAL

**Spring Boot 3.5.x**:

```java
package example.rabbitmq.security;

import com.rabbitmq.client.DefaultSaslConfig;
import org.springframework.boot.autoconfigure.amqp.ConnectionFactoryCustomizer;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class ExternalAuthConfiguration {

    @Bean
    ConnectionFactoryCustomizer rabbitMqExternalAuthCustomizer() {
        return javaClientFactory ->
                javaClientFactory.setSaslConfig(DefaultSaslConfig.EXTERNAL);
    }
}
```

**Spring Boot 4.x:** `ConnectionFactoryCustomizer` thuộc package `org.springframework.boot.amqp.autoconfigure.ConnectionFactoryCustomizer`. Logic bean vẫn tương tự; cần thay import dựa trên phiên bản BOM. Cả hai đều customizer cho `com.rabbitmq.client.ConnectionFactory`, không phải một implementation xác thực tùy ý của Spring Security.

Nếu sử dụng factory tự khởi tạo thay vì Spring Boot auto-configuration, phải áp dụng SASL EXTERNAL cho **native client connection factory thực sự được listener/publisher sử dụng**. Một customizer bean không có tác dụng với một factory riêng không được Boot quản lý.

### 9.3. Khi chạy Spring Boot trên nhiều replica

Mỗi replica cần truy cập an toàn tới client keystore và truststore; có thể cấp **certificate riêng cho từng workload/instance** hoặc cho cùng service identity tùy chính sách PKI. Certificate identity nào được RabbitMQ ánh xạ thành username thì quyền được cấp theo username đó. Đừng chỉ tạo một private key rồi sao chép vĩnh viễn cho mọi service vì dễ mất khả năng thu hồi một bên khi sự cố.

Với Kubernetes/secret rotation:

- Mount key/trust material từ secret được quản lý, hạn chế quyền truy cập.
- Không đưa file `*.p12`/`*.key` vào container image hoặc ConfigMap công khai.
- Thay secret file **không đồng nghĩa** connection đang mở tự tải lại khóa mới. Cần cơ chế reload SSLContext, tạo lại connection factory hoặc rolling restart ứng dụng tùy framework.
- Có `readiness`/`startup` kiểm tra kết nối mTLS thực, không chỉ kiểm file tồn tại.
- Dùng backoff khi nhiều replica reconnect sau rotation; theo dõi connection churn và quota broker.

## 10. OpenSSL: kiểm tra mTLS handshake riêng khỏi AMQP login

Trước khi debug Spring/Java, dùng OpenSSL để cô lập lỗi TLS. Giả sử RabbitMQ lab chạy trên `localhost:5671` và server certificate có SAN `DNS:localhost`.

### 10.1. Handshake hợp lệ với client certificate

```bash
openssl s_client \
  -connect localhost:5671 \
  -servername localhost \
  -CAfile ca.crt \
  -cert orders-client.crt \
  -key orders-client.key \
  -verify_hostname localhost \
  -verify_return_error
```

Kiểm tra certificate chain, phiên bản TLS, cipher và kết quả xác minh hostname; đích mong đợi là `Verify return code: 0 (ok)` trong điều kiện chain/hostname đúng. Lệnh `s_client` là **TLS client**, **không phải AMQP 0-9-1 client**; sau handshake thành công nó không gửi SASL EXTERNAL AMQP nên RabbitMQ có thể đóng kết nối do không nhận frame AMQP. **Đó chưa phải bằng chứng AMQP certificate login thất bại.**

### 10.2. Test không trình client certificate

```bash
openssl s_client \
  -connect localhost:5671 \
  -servername localhost \
  -CAfile ca.crt \
  -verify_hostname localhost \
  -verify_return_error
```

Với `ssl_options.fail_if_no_peer_cert=true`, server phải từ chối client **không có chứng chỉ** trong quá trình TLS handshake/đọc tiếp phiên TLS. Tùy TLS 1.2/1.3 và cách `s_client` chờ dữ liệu, lỗi `certificate required`/handshake failure có thể xuất hiện sau một bước đọc/ghi; cần xem **broker log**. Không coi việc TCP port mở là handshake mTLS đã thành công.

### 10.3. Test hostname sai

```bash
openssl s_client \
  -connect localhost:5671 \
  -servername wrong.example.test \
  -CAfile ca.crt \
  -cert orders-client.crt \
  -key orders-client.key \
  -verify_hostname wrong.example.test \
  -verify_return_error
```

Do server cert không có SAN `DNS:wrong.example.test`, xác minh hostname phải thất bại. **Không sửa bằng cách tắt `-verify_hostname` hoặc `factory.enableHostnameVerification()`**; hãy cấp certificate với SAN đúng hoặc kết nối qua tên DNS thật.

### 10.4. Test CA không tin cậy

Thay `-CAfile ca.crt` bằng một CA thử nghiệm **không phải issuer** của server certificate. TLS client phải từ chối server chain. Đối xứng ở phía broker, client certificate do một CA không nằm trong `ssl_options.cacertfile` phải bị server từ chối nếu `verify_peer` và `fail_if_no_peer_cert` bật.

**Đừng sử dụng `-verify 0`/`-no_check_time` hoặc một `TrustManager` luôn chấp nhận mọi certificate để chữa lỗi**. Các biện pháp bỏ xác minh làm bài lab không còn chứng minh được mTLS.

## 11. Kiểm chứng AMQP authentication và authorization bằng Java

Sau khi OpenSSL test TLS thành công, chạy `MtlsExternalClient` ở phần 8:

- Nếu **TLS và EXTERNAL login thành công**, connection mở được.
- Nếu certificate được CA tin nhưng `CN=orders_client` **không có** RabbitMQ user tương ứng, TLS có thể thành công nhưng AMQP login bị từ chối.
- Nếu user tồn tại nhưng **không có quyền** vào `tls_lab`, bước `connection.open` thất bại do authorization.
- Nếu user vào được vhost nhưng thiếu quyền khai báo queue/exchange, connection có thể mở; thao tác AMQP cụ thể sẽ bị từ chối/đóng channel.

### 11.1. Kiểm tra RabbitMQ xác thực bằng EXTERNAL thật

Trong một cửa sổ terminal admin khác, khi connection Java còn đang mở:

```bash
rabbitmqctl list_connections \
  name user vhost auth_mechanism ssl ssl_protocol peer_cert_subject
```

Các cột cần thấy:

| Cột | Ví dụ kỳ vọng | Ý nghĩa |
| --- | --- | --- |
| `user` | `orders_client` | RabbitMQ user được ánh xạ |
| `vhost` | `tls_lab` | Vhost được phép truy cập |
| `auth_mechanism` | `EXTERNAL` | **Không phải PLAIN** |
| `ssl` | `true` | Transport đang dùng TLS |
| `ssl_protocol` | `tlsv1.2` hoặc `tlsv1.3` | Phiên bản TLS đã thương lượng |
| `peer_cert_subject` | Subject chứa `CN=orders_client` | Chứng chỉ client được trình |

`peer_cert_subject` là metadata có ích khi debug, nhưng không nên in đầy đủ Subject DN vào log công khai nếu nó chứa thông tin riêng tư. Tùy phiên bản broker/CLI, kiểm tra tên các cột có sẵn với `rabbitmqctl list_connections --help`.

**Không chỉ kiểm `ssl=true` rồi kết luận đang dùng certificate authentication.** Một connection TLS có thể đang dùng `PLAIN`. Đồng thời, `auth_mechanism=EXTERNAL` và `ssl=true` không cấp quyền publish/consume tự động; RabbitMQ authorization vẫn áp dụng.

### 11.2. Test permissions sau khi xác thực

Trong lab, tạo queue/exchange riêng và kiểm tra ba quyền:

```bash
# Thu hẹp quyền lab để minh họa:
# configure: chỉ tài nguyên có prefix orders.
# write: chỉ exchange orders.events
# read: chỉ queue orders.inbox
rabbitmqctl set_permissions -p tls_lab orders_client \
  '^orders\..*' '^orders\.events$' '^orders\.inbox$'
```

Ví dụ này giả định topology có exchange `orders.events`, queue `orders.inbox`, binding cần thiết, và user chỉ được phép thao tác các tài nguyên đó theo quy tắc của RabbitMQ. Đừng cho ứng dụng declare một exchange tên khác rồi kết luận lỗi mTLS nếu thực chất bị chặn bởi `configure`. Khi kiểm thử consumer, khởi tạo topology bằng admin riêng nếu user ứng dụng không có quyền configure.

## 12. Ma trận kiểm thử bảo mật mTLS

Một test thành công không đủ. Các test **âm tính** xác nhận những client không hợp lệ thực sự bị từ chối.

| # | Đầu vào | TLS handshake | AMQP authentication/authorization | Kỳ vọng |
| --- | --- | --- | --- | --- |
| 1 | Đúng CA, client cert `CN=orders_client`, SAN server đúng | Pass | EXTERNAL + vhost permission pass | Connection hoạt động |
| 2 | Không có client certificate | **Fail** (server yêu cầu cert) | Không đến bước này | Không có AMQP connection |
| 3 | Client cert do CA khác ký | **Fail** ở broker | Không đến bước này | Không có AMQP connection |
| 4 | Java truststore không tin server CA | **Fail** ở client | Không đến bước này | Không có AMQP connection |
| 5 | Server cert SAN không khớp host | **Fail** ở client | Không đến bước này | Không được tắt hostname verification |
| 6 | Client cert hết hạn hoặc chưa có hiệu lực | **Fail** khi xác minh | Không đến bước này | Từ chối và báo cáo expiry |
| 7 | Client cert đúng CA nhưng `CN=unknown_client` | Pass | **Fail** vì không có user | Không cho mở AMQP connection |
| 8 | Client cert `CN=orders_client`, user không có quyền `tls_lab` | Pass | Auth pass, vhost authz fail | Không cho truy cập vhost |
| 9 | User có vhost nhưng thiếu quyền queue/exchange | Pass | Auth pass, operation authz fail | Chặn thao tác tài nguyên |
| 10 | Client cung cấp cert nhưng vẫn chọn PLAIN; broker chỉ bật EXTERNAL | Pass | **Fail** do cơ chế không được chấp nhận | Không có AMQP connection |
| 11 | Client chỉ dùng `amqp://:5672` khi broker `listeners.tcp=none` | Không có listener TCP | Không có AMQP connection | Từ chối kết nối |
| 12 | Client private key và certificate không khớp | **Fail** ở TLS/client setup | Không đến bước này | Không hoạt động |

**Mục tiêu test:** Quan sát **đúng tầng từ chối**. Không phải mọi case sai đều bắt buộc tạo cùng `SSLHandshakeException`; lỗi account/permissions thường xuất hiện sau TLS handshake thành công.

### 12.1. Kịch bản test trong CI hoặc môi trường staging

1. Dùng RabbitMQ test với TLS listener và plugin cấu hình giống production; tạo CA/cert test có quyền truy cập hạn chế.
2. Test **positive** Java Client EXTERNAL thành công và `list_connections` cho thấy `auth_mechanism=EXTERNAL`.
3. Test **negative** không cert, sai CA, sai SAN, expired cert (dùng fixture riêng), user không tồn tại và permission thiếu.
4. Kiểm tra issuer, Subject/SAN/EKU/expiry của cert trong test; không chỉ kiểm một TLS connection mở.
5. Test password fallback có bị vô tình bật ngoài kế hoạch không, nhất là khi `PLAIN` cùng được cấu hình.
6. Test rotation: phát hành cert mới, thay secret, tạo **connection mới** và xác nhận user/permissions còn đúng.
7. Đối chiếu broker logs/metrics và dọn certificate/vhost lab sau kiểm thử.

**Lưu ý Testcontainers:** Có thể sử dụng RabbitMQ image trong CI, mount cert từ cơ chế secret/fixture test và bật plugin. Không cần mở port 5671 ra Internet; map cổng chỉ vào localhost hoặc mạng test cô lập. Những đoạn `openssl` ở trên là lệnh chuẩn bị fixture, không phải lệnh được ứng dụng tự chạy khi xử lý message.

## 13. Vận hành vòng đời chứng chỉ: cấp mới, rotation và thu hồi

Chứng chỉ có ngày bắt đầu/hết hạn, private key có thể bị lộ, CA có thể bị thay đổi. Hệ thống mTLS cần một quy trình vận hành **liên tục** thay vì chỉ cấu hình một lần.

### 13.1. Rotation server certificate

Với chứng chỉ RabbitMQ server sắp hết hạn:

1. Cấp server certificate mới có **SAN đầy đủ** cho hostname mà client đang dùng, EKU `serverAuth` và chain CA được client tin.
2. Kiểm tra file certificate/private key mới **khớp nhau**, đúng chain và chưa hết hạn; xác minh quyền file cho user chạy RabbitMQ.
3. Nếu đổi CA, **triển khai trust mới trên client trước** khi server chuyển sang CA mới (giai đoạn tin đồng thời CA cũ/mới theo chính sách).
4. Thay file server cert/key bằng thao tác atomic/secret rollout được hỗ trợ, tránh trạng thái file một nửa.
5. Xóa SSL PEM cache của RabbitMQ node theo tài liệu phiên bản đang chạy hoặc rolling restart có kiểm soát, rồi kiểm tra kết nối mới.
6. Chỉ loại bỏ CA cũ khỏi client truststore sau khi mọi RabbitMQ node đã dùng chain mới và client đã sẵn sàng.

RabbitMQ tài liệu TLS có phương án làm mới file server certificate/key rồi làm sạch PEM cache:

```bash
# Chạy với quyền quản trị trên RabbitMQ node mục tiêu.
# Điều chỉnh target node theo thực tế.
rabbitmqctl eval 'ssl:clear_pem_cache().'

# Kiểm tra sau khi cert thay đổi:
rabbitmq-diagnostics listeners
```

`ssl:clear_pem_cache()` không có nghĩa mọi client connection cũ đã bắt tay lại với certificate mới. **TLS certificate được dùng khi handshake hoặc resume**; connection đang mở có thể tiếp tục giữ trạng thái phiên cũ. Nếu yêu cầu ngắt quyền ngay, cần kế hoạch đóng/reconnect các connection bị ảnh hưởng và kiểm chứng bằng logs/metrics.

### 13.2. Rotation client certificate

Với cert của `orders-service`:

1. Cấp client certificate mới có `clientAuth`, identity mapping (CN/SAN/DN) đúng và secret riêng.
2. Bảo đảm RabbitMQ CA/trust policy đã tin issuer mới nếu đổi CA.
3. Cập nhật PKCS#12/secret mount trên service; không in private key trong logs.
4. **Tạo lại TLS connection** hoặc rolling restart từng replica; không dựa vào việc thay file `*.p12` để connection đang mở tự tải lại.
5. Kiểm tra `list_connections user auth_mechanism ssl peer_cert_subject` sau rotation; quan sát tỷ lệ lỗi reconnect.
6. Thu hồi/loại bỏ certificate cũ khỏi chính sách trust khi các replica mới đã ổn định, xử lý connection cũ nếu cần ngắt quyền.

Nếu client identity trong certificate **không đổi**, RabbitMQ có thể dùng cùng username/permissions, nhưng vẫn cần theo dõi serial number/fingerprint để biết connection đã dùng cert mới. Nếu đổi identity, phải chuẩn bị user mới và quyền vhost trước khi rollout; không cấp thêm quyền quá rộng chỉ để chữa lỗi đăng nhập.

### 13.3. Revocation không tự động chỉ vì chứng chỉ đã được CA ký

Việc server tin **CA** không tự động đồng nghĩa server kiểm tra online mỗi client certificate có bị thu hồi hay không. Hành vi CRL/OCSP hoặc allowlist phụ thuộc TLS stack, plugin và cấu hình PKI thực tế. Phải định nghĩa rõ:

- Certificate dùng thời hạn ngắn hay dài?
- Có **CRL/OCSP** hoặc whitelist/denylist certificate theo từng leaf không?
- Khi khóa bị lộ, thời gian tối đa cho phép một certificate cũ tiếp tục kết nối là bao lâu?
- Có cần chặn **connection đang mở** ngay, ngoài việc ngăn connection mới?
- Ai được quyền cấp/thu hồi cert và audit theo identity nào?

RabbitMQ có plugin `rabbitmq_trust_store` để quản lý **whitelist leaf certificates** theo danh sách file hoặc HTTPS provider trong những thiết kế thích hợp. Plugin này khác với `rabbitmq_auth_mechanism_ssl`: một cái kiểm tra cert có trong danh sách được tin, một cái ánh xạ chứng chỉ thành RabbitMQ user. Không bắt buộc dùng trust-store plugin cho mọi mô hình CA-based mTLS.

### 13.4. TLS session reuse và hiệu lực thay đổi trust

Với trust-store whitelist theo certificate, RabbitMQ documentation cảnh báo **TLS session caching** có thể bỏ qua việc tra lại whitelist khi phiên được resume. Nếu yêu cầu xóa một cert khỏi whitelist có hiệu lực ngay với kết nối **mới/resumed**, cân nhắc:

```ini
# Chỉ thêm khi yêu cầu và benchmark bảo mật/hiệu năng phù hợp.
ssl_options.reuse_sessions = false
```

Cần xem thêm phiên TLS đang mở, session ticket/session cache và khả năng reload của phiên bản Erlang/OTP đang chạy. Không suy luận thay một file whitelist/CRL sẽ tự ngắt tất cả connection hiện tại. Tắt session reuse có chi phí handshake và CPU, cần đo theo lưu lượng thực.

## 14. Chẩn đoán lỗi mTLS và EXTERNAL theo tầng

| Triệu chứng | Tầng lỗi thường gặp | Nguyên nhân có thể | Cách kiểm tra và sửa |
| --- | --- | --- | --- |
| `Connection refused` tới 5671 | Network/listener | Không có TLS listener, firewall hoặc sai port | `rabbitmq-diagnostics listeners`; DNS, TCP route |
| `bad certificate` hoặc `unknown ca` ở broker | TLS client verification | Client cert do CA không được broker tin | `ssl_options.cacertfile`, chain, issuer |
| `certificate required` / handshake failure | TLS mTLS | Client không trình cert, `fail_if_no_peer_cert=true` | Java keystore, key managers, log broker |
| `PKIX path building failed` | Java TLS trust | Java truststore không có đúng CA server | Kiểm tra truststore, issuer và chain |
| `No subject alternative names matching...` | Java hostname verification | Client kết nối host khác SAN | Cấp lại server cert hoặc dùng hostname đúng |
| `certificate_expired` hoặc `not yet valid` | TLS validation | Certificate hết hạn/chưa hiệu lực, đồng hồ lệch | Xem `notBefore/notAfter`, NTP, rotation |
| `bad certificate usage` | TLS EKU/KU | Server cert không có `serverAuth` hoặc client cert thiếu `clientAuth` | `openssl x509 -text` |
| TLS handshake OK nhưng `newConnection()` thất bại | AMQP authentication | Client dùng PLAIN trong khi broker chỉ EXTERNAL, plugin chưa bật | Kiểm tra `auth_mechanisms` và `setSaslConfig(EXTERNAL)` |
| TLS OK, EXTERNAL vẫn báo user unknown | Identity mapping | `ssl_cert_login_from` không khớp CN/SAN/DN/user backend | In Subject an toàn, đối chiếu RabbitMQ user |
| Auth OK nhưng `access to vhost refused` | Authorization | User thiếu quyền vhost | `list_permissions -p ...` |
| Connection OK, publish/queue declare lỗi | Resource authorization | Thiếu `write`/`configure`/`read` | Regex permissions, resource name và broker log |
| Cert thay file nhưng client vẫn dùng cert cũ | Rotation/cache | Connection chưa được tạo lại hoặc context giữ key cũ | Rolling reconnect, pem cache, client secret reload |
| OpenSSL thành công nhưng Spring Boot lỗi | Client-specific | Keystore type/password/path, EXTERNAL bean, dependency version | So sánh TLS settings, Spring logs và factory thực tế |
| TLS qua proxy nhưng RabbitMQ không thấy client cert | Topology | TLS kết thúc tại proxy, backend plain TCP | Thiết kế TLS passthrough hoặc cơ chế auth phía backend phù hợp |

### 14.1. Thứ tự điều tra có hệ thống

1. **Host/port/protocol:** DNS và TCP đến `5671`? Có TLS listener? Client có vô tình nối `amqp://:5672` không?
2. **Broker cert:** Server certificate còn hạn, SAN đúng, chain đúng, client có trust CA không?
3. **Client cert:** Broker có yêu cầu cert, client có thực sự gửi cert/key và EKU `clientAuth` không?
4. **SASL:** Plugin đã bật? Broker đang quảng bá `EXTERNAL`? Java/Spring Client đã chọn EXTERNAL chưa?
5. **Mapping:** `ssl_cert_login_from` lấy CN/SAN/DN nào? RabbitMQ user có tồn tại không?
6. **Permissions:** User có quyền vhost và tài nguyên cụ thể không?
7. **Version/rotation:** JDK TLS providers, Erlang/OTP, session cache và file keystore mới đã được load chưa?

Không ghi private key, keystore password hoặc toàn bộ dữ liệu khách hàng vào log để debug. Nếu cần `javax.net.debug=ssl,handshake` trong JVM test, bật **ngắn hạn**, kiểm soát truy cập log và loại bỏ sau khi chẩn đoán vì TLS debug có thể lộ nhiều metadata nội bộ.

### 14.2. Những lệnh quan sát hữu ích

```bash
# RabbitMQ server:
rabbitmq-diagnostics listeners
rabbitmq-diagnostics --silent tls_versions
rabbitmqctl list_connections name user vhost auth_mechanism ssl ssl_protocol

# Trên hệ thống có certificate/truststore:
openssl x509 -in server.crt -noout -subject -issuer -dates
openssl x509 -in orders-client.crt -noout -subject -issuer -dates
keytool -list -keystore rabbit-truststore.p12 -storetype PKCS12
```

Nếu hạ tầng có nhiều RabbitMQ nodes sau load balancer, test từng node khi cần; một node có cert hoặc plugin sai có thể làm kết nối lỗi **ngẫu nhiên theo route** dù phần lớn client hoạt động.

## 15. Bảo vệ vận hành: mTLS không phải lớp bảo mật duy nhất

### 15.1. Những giả định cần tránh

**Sai:** \"Đã bật TLS port 5671, tức là mọi client bắt buộc có certificate.\" Thực tế cần `verify_peer` và `fail_if_no_peer_cert=true` để yêu cầu client cert; chỉ bật TLS listener có thể vẫn là server-auth TLS.

**Sai:** \"Client có certificate hợp lệ tức là tự động đăng nhập RabbitMQ.\" Cần plugin cert auth, SASL EXTERNAL, mapping user và backend.

**Sai:** \"Client đăng nhập thành công nghĩa là publish exchange nào cũng được.\" RabbitMQ còn permissions trên vhost và các tài nguyên, cùng topic permissions nếu áp dụng.

**Sai:** \"Chỉ cần CA tin cậy thì không cần hostname verification.\" CA certificate có thể ký nhiều host; client phải kiểm đúng **hostname/SAN** để tránh kết nối nhầm server.

**Sai:** \"Private key nằm trong PKCS#12 nên có thể commit vào Git.\" PKCS#12 được đặt password không tự biến file chứa private key thành public artifact; file và password phải được bảo vệ.

**Sai:** \"mTLS mã hóa cả dữ liệu RabbitMQ lưu trên ổ cứng.\" TLS bảo vệ **traffic trên đường truyền**, không tự mã hóa message at rest trong queue, log, backup hoặc DLQ.

**Sai:** \"mTLS cho AMQP tự bảo vệ Management UI, inter-node, Stream.\" Mỗi protocol/đường kết nối cần TLS và auth riêng.

### 15.2. Danh mục kiểm soát khi triển khai production

| Mục | Kiểm soát cần có |
| --- | --- |
| Cấp chứng chỉ | PKI được quản trị, identity service được duyệt, EKU/KU/SAN hợp lệ |
| Bảo vệ private keys | Secret store, file permissions, không đưa vào logs/images/repos |
| Kênh mạng | TLS-only ở nơi cần thiết, network segmentation, firewall, load balancer thiết kế rõ |
| Trust | Server/client CA đúng, hostname verification, chain và time validation |
| AMQP authentication | EXTERNAL bật đúng, password fallback có chủ đích, không dùng guest |
| User/ACL | Least privilege theo service/vhost/exchange/queue, tách admin và ứng dụng |
| Revocation | Xác định thời hạn cert, CRL/OCSP/allowlist nếu dùng, thời gian ngắt kết nối cũ |
| Rotation | Song song trust CA cũ/mới khi chuyển đổi, kiểm tra connection mới, có rollback |
| Giám sát | Cert expiry, TLS handshake error rate, authentication failures, connection churn |
| Kiểm thử | Tối thiểu các ca âm tính ở phần 12, định kỳ diễn tập rotation |

### 15.3. TLS cipher và phiên bản

Không ép một cipher suite hoặc TLS version mà client/JDK/Erlang/OTP chưa hỗ trợ. Trong hạ tầng mới, ưu tiên TLS 1.3 và TLS 1.2 theo chính sách an toàn hiện hành, bỏ TLS 1.0/1.1 nếu không có yêu cầu tương thích được phê duyệt. Nếu phải giới hạn cipher/version ở `ssl_options`, đối chiếu chính xác cấu hình RabbitMQ + Erlang/OTP và kiểm thử với Java runtimes đang dùng.

Đừng hard-code `TLSv1.2` vào Java Client chỉ để sửa một lỗi certificate. `SSLContext.getInstance("TLS")` để runtime dùng các phiên bản được hỗ trợ phù hợp policy; hạn chế phiên bản cụ thể khi tổ chức có yêu cầu kiểm soát và kiểm thử tương thích.

## 16. Bài thực hành tổng hợp

**Chuẩn bị:** Một RabbitMQ lab cô lập có quyền admin, Java 17+ và RabbitMQ Java Client, OpenSSL/keytool, quyền cấu hình certificate và một service Spring Boot `spring-boot-starter-amqp` (tùy chọn). Không sử dụng CA hoặc key production trong lab.

### Lab A — Dựng mTLS và EXTERNAL từ đầu

1. Tạo CA, server/client certificate đúng EKU và SAN theo phần 6.
2. Mount `ca.crt`/`server.crt`/`server.key` cho broker; cấu hình `verify_peer` và `fail_if_no_peer_cert=true`.
3. Bật plugin `rabbitmq_auth_mechanism_ssl`, `auth_mechanisms.1=EXTERNAL` và `ssl_cert_login_from=common_name`.
4. Tạo user `orders_client`, gỡ password và cấp quyền vhost `tls_lab`.
5. Kiểm tra `rabbitmq-diagnostics listeners` có TLS port 5671.
6. Dùng `openssl s_client` có client cert để kiểm tra TLS handshake/hostname.
7. Tạo PKCS#12, chạy `MtlsExternalClient` và xác minh từ broker: `user=orders_client`, `auth_mechanism=EXTERNAL`, `ssl=true`.

### Lab B — Test không có client certificate

1. Chạy `openssl s_client` **không có** `-cert`/`-key`.
2. Quan sát lỗi TLS/broker logs. Nếu client vẫn kết nối được và vào AMQP, kiểm tra `ssl_options.fail_if_no_peer_cert` và listener thực tế đang sử dụng.
3. Không \"chữa lỗi\" bằng cách tắt yêu cầu client certificate; mục tiêu lab là chứng minh bắt buộc mTLS.

### Lab C — Test certificate hợp lệ nhưng sai user

1. Dùng cùng CA lab để cấp client certificate khác với `CN=unknown_client` (EKU `clientAuth`).
2. Nạp certificate mới vào PKCS#12 khác, chạy Java Client SASL EXTERNAL.
3. Xác nhận TLS có thể thành công nhưng AMQP authentication bị từ chối vì user không tồn tại.
4. Tạo user tương ứng **trong lab** và cấp quyền vhost thử nghiệm, chạy lại để thấy chuyển từ lỗi auth sang thành công.

### Lab D — Test vhost và tài nguyên không đủ quyền

1. Đảm bảo user `orders_client` tồn tại và certificate đúng.
2. Rút quyền của user đối với `tls_lab` rồi chạy client. Quan sát access refused ở bước mở vhost.
3. Cấp lại quyền vhost nhưng thu hẹp `write` hoặc `read`, thử publish/consume tài nguyên không được cấp quyền.
4. Ghi lại sự khác nhau giữa lỗi authentication, vhost authorization và resource authorization.

### Lab E — Test CA/SAN sai và rotation

1. Dùng truststore của CA **khác** để kết nối đến server lab; Java phải từ chối server.
2. Dùng hostname không nằm trong SAN; hostname verification phải thất bại.
3. Cấp client certificate mới còn hạn với cùng identity, thay file PKCS#12 trên ứng dụng.
4. Tạo connection mới; chứng minh broker nhìn thấy cert/client identity mới, không giả định connection cũ tự cập nhật.
5. Lập kế hoạch thu hồi certificate cũ, ngắt connection cần xử lý và phục hồi nếu gặp lỗi.

**Tiêu chí đạt:** Người học có thể chứng minh một connection **mã hóa TLS**, **đã xác minh certificate hai chiều**, **đăng nhập SASL EXTERNAL bằng X.509 identity** và **chỉ có quyền truy cập đúng vhost/tài nguyên**. Những trường hợp thiếu cert, CA/SAN sai hoặc user/permissions sai phải bị từ chối ở đúng tầng.

## 17. Câu hỏi tự kiểm tra

1. TLS một chiều và mTLS khác nhau ở bước xác minh certificate nào?
2. Vì sao `ssl_options.verify=verify_peer` thường cần đi cùng `fail_if_no_peer_cert=true` khi bắt buộc client cert?
3. Kết nối TLS thành công có chứng minh AMQP đã xác thực client bằng certificate không?
4. Plugin nào ánh xạ client certificate thành RabbitMQ user?
5. Vì sao Java Client phải gọi `setSaslConfig(DefaultSaslConfig.EXTERNAL)` nếu broker yêu cầu login bằng cert?
6. `ssl_cert_login_from=common_name` khác `distinguished_name` và `subject_alternative_name` ra sao?
7. Một cert `CN=orders_client` nhưng RabbitMQ không có user đó: TLS và AMQP sẽ xảy ra điều gì?
8. Vì sao cert đúng CA nhưng server SAN khác hostname vẫn phải bị từ chối?
9. EKU `serverAuth` và `clientAuth` được dùng cho bên nào?
10. Java `KeyManagerFactory` và `TrustManagerFactory` có trách nhiệm khác nhau thế nào?
11. Khi dùng Spring Boot, vì sao chỉ đặt `spring.rabbitmq.ssl.enabled=true` chưa đủ để dùng SASL EXTERNAL?
12. Trong `list_connections`, phải quan sát những cột nào để xác nhận user đã đăng nhập bằng EXTERNAL?
13. Vì sao user được auth thành công vẫn có thể không publish được exchange?
14. `openssl s_client` hoàn tất handshake có chứng minh `@RabbitListener` sẽ connect thành công không?
15. Vì sao không được tắt hostname verification hoặc dùng trust-all `TrustManager` khi gặp lỗi CA?
16. Sau khi thay file `client.p12`, connection đang chạy có tự đổi private key không?
17. Tại sao xóa chứng chỉ khỏi whitelist chưa chắc ngắt ngay TLS connection đã mở?
18. mTLS có tự mã hóa message at rest, Management UI hoặc inter-node traffic không?

## Tài liệu tham khảo

- [RabbitMQ — TLS Support](https://www.rabbitmq.com/docs/ssl): TLS listener, peer verification, certificate chain, EKU, Java Client, certificate-based authentication và rotation.
- [RabbitMQ — Authentication and Access Control](https://www.rabbitmq.com/docs/access-control): cơ chế SASL EXTERNAL, backend user, quyền vhost/exchange/queue.
- [RabbitMQ — Credentials and Passwords](https://www.rabbitmq.com/docs/passwords): passwordless user và xác thực client bằng x.509.
- [RabbitMQ — Troubleshooting TLS-enabled Connections](https://www.rabbitmq.com/docs/troubleshooting-ssl): listeners, file permissions, PEM format, OpenSSL và TLS alerts.
- [RabbitMQ — Plugins](https://www.rabbitmq.com/docs/plugins): `rabbitmq_auth_mechanism_ssl` và các plugin liên quan.
- [RabbitMQ — rabbitmqctl Manual](https://www.rabbitmq.com/docs/man/rabbitmqctl.8): user management, permissions và `list_connections` TLS/auth fields.
- [RabbitMQ Java Client — ConnectionFactory API](https://rabbitmq.github.io/rabbitmq-java-client/api/current/com/rabbitmq/client/ConnectionFactory.html): cấu hình `SSLContext`, hostname verification và `SaslConfig`.
- [Spring Boot — AMQP 0-9-1](https://docs.spring.io/spring-boot/reference/messaging/amqp.html): `spring.rabbitmq.*` và `ConnectionFactoryCustomizer`.
- [Spring Boot — Common Application Properties](https://docs.spring.io/spring-boot/appendix/application-properties/): `spring.rabbitmq.ssl.*`, key-store/trust-store và verify-hostname.
- [Spring AMQP — Connections and Resource Management](https://docs.spring.io/spring-amqp/reference/amqp/connections.html): TLS keystore/truststore và connection factory.
- [OpenSSL — s_client](https://docs.openssl.org/3.0/man1/openssl-s_client/): kiểm chứng TLS peer certificate chain và hostname.

**Ghi nhớ:** Muốn RabbitMQ thực sự dùng **mutual TLS và certificate-based login**, phải hoàn thành **ba lớp độc lập**: (1) hai bên xác minh certificate khi TLS handshake, (2) client chọn **SASL EXTERNAL** và broker ánh xạ chứng chỉ thành RabbitMQ user, (3) user có **quyền đúng vhost và tài nguyên**. Chứng chỉ, private key và trust phải được bảo vệ, giám sát hết hạn và có kế hoạch rotation/revocation; mTLS không thay thế authorization hoặc các cơ chế bảo vệ message khác.
