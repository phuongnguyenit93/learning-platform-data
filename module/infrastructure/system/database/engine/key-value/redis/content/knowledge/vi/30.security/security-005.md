# TLS cho máy khách, nhân bản và lưu lượng cụm

## 1. Bài toán: Redis có nhiều đường truyền cần bảo vệ

Redis được sử dụng làm cache, session store, counter, queue/Stream, bảng xếp hạng và kho dữ liệu khóa–giá trị truy cập nhanh. Một ứng dụng Java có thể dùng **Lettuce** hoặc **Jedis** kết nối vào Redis standalone, Sentinel hoặc Cluster. Khi Redis chứa session, dữ liệu người dùng hay khóa nghiệp vụ, một gói tin bị đọc trộm trên mạng nội bộ có thể làm lộ cả tên key, value, lệnh AUTH và nội dung lệnh.

**Transport Layer Security (TLS)** bổ sung mã hóa, kiểm tra tính toàn vẹn đường truyền và xác thực danh tính peer bằng chứng chỉ X.509. Nhưng Redis không chỉ có một kết nối TCP:

1. **Client → Redis:** Java, redis-cli, job, health checker và công cụ giám sát gửi RESP commands.
2. **Replica → primary:** các node trao đổi dữ liệu replication, bao gồm snapshot/stream thay đổi.
3. **Redis Cluster node ↔ node:** cluster bus trao đổi gossip, trạng thái node, thông tin failover và phối hợp cụm.
4. **Sentinel ↔ Redis/Sentinel:** trong topology dùng Sentinel, các kết nối quản trị/phát hiện primary cũng cần tính đến TLS.

~~~mermaid
flowchart LR
    J["Java Lettuce/Jedis"] -->|"TLS client-to-server"| P["Redis primary"]
    CLI["redis-cli / metrics exporter"] -->|"TLS client-to-server"| P
    R["Redis replica"] -->|"TLS replication"| P
    subgraph CL["Redis Cluster"]
        A["Primary A"] <-->|"TLS cluster bus"| B["Primary B"]
        B <-->|"TLS cluster bus"| C["Primary C"]
    end
    P -.->|"Môi trường có thể dùng Cluster"| A
~~~

Nếu chỉ bật TLS cho client, đường replication hoặc cluster bus vẫn có thể truyền dữ liệu không được bảo vệ nếu chưa cấu hình đúng. Ngược lại, chỉ bật TLS cho cluster bus không có nghĩa mọi ứng dụng Java đang dùng cổng Redis plaintext được bảo vệ.

### Mục tiêu học tập

Sau bài này, bạn có thể:

- Phân biệt **TLS một chiều** (client kiểm tra server) và **mutual TLS/mTLS** (hai bên trình chứng chỉ), cũng như sự khác biệt với **Redis ACL**.
- Hiểu ý nghĩa **port**, **tls-port**, **tls-cert-file**, **tls-key-file**, **tls-ca-cert-file**, **tls-auth-clients**, **tls-replication** và **tls-cluster**.
- Thiết kế cấu hình mã hóa cho **Java client**, replica, Redis Cluster và Sentinel phù hợp phiên bản.
- Kiểm tra chứng chỉ **CA chain, SAN, validity, private key, truststore**, không dùng bỏ xác minh chứng chỉ để che lỗi cấu hình.
- Thực hành redis-cli, OpenSSL và ví dụ Java Lettuce trong lab cô lập.
- Phân tích lỗi handshake, mismatch plaintext/TLS, lỗi chứng chỉ, cluster redirect, replication lag và CPU/latency do TLS.
- Lập quy trình **thay đổi cấu hình, gia hạn chứng chỉ, rollback, quan sát và kiểm thử failover**.

## 2. TLS bảo vệ điều gì và không bảo vệ điều gì?

### 2.1. Ba tính chất chính

| Tính chất | TLS hỗ trợ như thế nào? | Giới hạn |
| --- | --- | --- |
| **Confidentiality** | Mã hóa byte trao đổi giữa hai đầu TLS | Không mã hóa dữ liệu khi đã được Redis giải mã trong RAM hoặc ghi RDB/AOF |
| **Integrity** | Phát hiện dữ liệu truyền bị sửa trái phép trong phiên TLS | Không ngăn chính ứng dụng hợp lệ gửi lệnh sai hoặc DEL nhầm |
| **Authentication** | Client xác thực server; mTLS còn xác thực client bằng certificate | Quyền đọc/ghi key cần Redis ACL và kiểm soát nghiệp vụ |

TLS không thay thế firewall, Kubernetes NetworkPolicy, IAM/ACL, backup, secret management hay bản vá Redis. Nó là **một lớp** trong mô hình bảo vệ nhiều lớp.

### 2.2. Phân biệt server-auth TLS và mTLS

**Server-auth TLS**:

~~~text
Client ---- ClientHello ----> Redis
Client <--- server cert ---- Redis
Client kiểm tra CA, SAN/hostname, thời hạn
Client <==== encrypted traffic ====> Redis
~~~

Client biết nó đang nói chuyện với endpoint Redis có chứng chỉ đáng tin; Redis không bắt buộc client trình chứng chỉ riêng. Quyền gửi lệnh vẫn có thể cần **AUTH/ACL**.

**mTLS (mutual TLS)**:

~~~text
Client ---- ClientHello ----> Redis
Client <--- server cert ---- Redis
Client ---- client cert ----> Redis
Hai phía kiểm tra chain/peer theo chính sách
Client <==== encrypted traffic ====> Redis
~~~

Redis Open Source với TLS có hành vi mặc định thường là **yêu cầu client certificate hợp lệ** theo CA được cấu hình; trong Redis, có thể thấy cấu hình **tls-auth-clients yes** (được bật theo mặc định khi hỗ trợ). Điều này khiến một Java client chỉ cài CA mà **không có client certificate** có thể bị handshake failure.

**tls-auth-clients no** cho phép kết nối TLS mà không yêu cầu client certificate. Nó **không tắt mã hóa TLS**, nhưng giảm yêu cầu xác thực ở tầng TLS. Chỉ dùng khi mô hình có ACL/auth/network policy phù hợp; không sao chép vào production chỉ vì client Java chưa cấu hình keystore.

### 2.3. Chứng chỉ không đồng nhất với quyền Redis ACL

Hãy tách:

- **TLS trust:** Client xác thực server có certificate được CA tin tưởng và khớp tên đích; Redis có thể yêu cầu client certificate.
- **Redis ACL:** Redis phân quyền các lệnh/nhóm lệnh, key patterns và channel patterns theo từng user.
- **Application authorization:** API Java xác định user nào được đọc giỏ hàng/tenant nào; dù Redis ACL cho phép một key prefix, application vẫn phải kiểm tra logic nghiệp vụ.

Một client có chứng chỉ hợp lệ không đương nhiên được phép **CONFIG SET**, **FLUSHALL** hoặc đọc mọi key. Một Redis user có password đúng không có nghĩa byte AUTH trên kết nối plaintext được mã hóa.

### 2.4. TLS bảo vệ đến đâu phụ thuộc điểm kết thúc

Nếu sử dụng proxy/load balancer/sidecar:

~~~text
Java ---TLS---> Proxy ---plaintext---> Redis
~~~

Thì **chỉ đoạn Java → Proxy được mã hóa**. Trừ khi đường Proxy → Redis được bảo vệ bằng TLS riêng, không thể công bố “TLS end-to-end tới Redis”.

Mô hình khác:

~~~text
Java ---TLS---> Proxy ---TLS---> Redis
~~~

Đoạn giữa có mã hóa, nhưng TLS được kết thúc và tạo lại ở proxy. Cần kiểm tra chứng chỉ/trust riêng cho hai chặng, nơi plaintext có thể xuất hiện và ai được phép truy cập proxy.

### 2.5. Redis TLS được hỗ trợ từ phiên bản nào?

**Redis Open Source hỗ trợ TLS từ Redis 6.0** khi binary được build với khả năng TLS. Ở bản Redis cũ hoặc một image Redis tối giản được build không có TLS, tham số TLS có thể không hoạt động. Cần kiểm tra binary/server đang triển khai, không suy ra chỉ từ việc dùng redis-cli có tùy chọn --tls.

Ví dụ khi tự build Redis Open Source theo quy trình chính thức:

~~~bash
# Chỉ minh họa cho môi trường BUILD riêng có OpenSSL development libraries.
make BUILD_TLS=yes
~~~

Không chạy lại quá trình build trực tiếp trên máy production để “bật TLS” khi chưa có kế hoạch nâng cấp/triển khai image mới.

## 3. Các kênh TLS và cấu hình Redis tương ứng

### 3.1. Bảng ánh xạ quan trọng

| Luồng | Nơi bật TLS chính | Ý nghĩa |
| --- | --- | --- |
| Java/redis-cli → Redis | **tls-port**, certificate/CA; client dùng **rediss://** hoặc **--tls** | Mã hóa phiên RESP giữa client và endpoint |
| Redis replica → primary | **tls-replication yes** phía replica cùng endpoint TLS của primary | Replica khởi tạo kết nối TLS tới primary |
| Redis Cluster node ↔ node | **tls-cluster yes** trên các node | Bảo vệ cluster bus và giao tiếp node-to-node tương ứng |
| Sentinel ↔ Redis/Sentinel | TLS listener/certificates và **tls-replication** theo ngữ nghĩa Sentinel | Mã hóa giao tiếp Sentinel phù hợp topology |
| Dashboard/sidecar/proxy → Redis | Cấu hình TLS **của chính client/proxy** | Không được bỏ quên exporter, health checks và cron |

**Bật tls-port không tự kéo theo tls-replication yes hoặc tls-cluster yes.** Một dịch vụ có thể phục vụ client qua TLS nhưng replica vẫn cố kết nối plaintext và thất bại khi primary chỉ có TLS.

### 3.2. TLS listener và cổng plaintext là hai thiết lập khác nhau

Redis cho phép listener plaintext và TLS tồn tại song song trên **hai cổng khác nhau**:

~~~conf
# Ví dụ giai đoạn migration nội bộ, không phải cấu hình đích khuyến nghị.
port 6379
tls-port 6380
~~~

Nếu muốn một endpoint Redis **chỉ nhận TLS**, cấu hình:

~~~conf
port 0
tls-port 6379
~~~

**port 0 tắt Redis plaintext listener**, không phải tắt Redis server. **tls-port 6379** là cổng TLS trong ví dụ; Redis CLI kết nối phải kèm --tls. Không cấu hình cả hai cùng một port hoặc kỳ vọng một listener tự phát hiện plaintext/TLS trong mọi trường hợp.

### 3.3. Các đường dẫn chứng chỉ và CA

~~~conf
tls-cert-file /etc/redis/tls/node.crt
tls-key-file /etc/redis/tls/node.key
tls-ca-cert-file /etc/redis/tls/ca-chain.crt
~~~

| Cấu hình | Nội dung |
| --- | --- |
| **tls-cert-file** | Certificate/chain X.509 Redis trình cho peer |
| **tls-key-file** | Private key tương ứng với certificate |
| **tls-ca-cert-file** | CA bundle dùng để kiểm tra peer certificates theo vai trò |
| **tls-ca-cert-dir** | Thư mục CA certificates nếu sử dụng |
| **tls-auth-clients** | Có bắt client TLS trình certificate hợp lệ hay không |
| **tls-replication** | Replica/Sentinel tạo kết nối TLS ra ngoài theo ngữ nghĩa config |
| **tls-cluster** | TLS cho cluster bus và các kết nối cross-node cần thiết |

**Private key không được commit vào Git, dán vào tài liệu hoặc gửi lên log.** File config có thể chứa đường dẫn tới secret, còn secret thực tế phải được cấp bằng cơ chế quản trị secrets phù hợp, permission tối thiểu và chính sách rotation.

### 3.4. Cấu hình endpoint client TLS-only tối thiểu

~~~conf
# Ví dụ REDIS STANDALONE, các file dưới đây phải tồn tại và hợp lệ.
bind 127.0.0.1
protected-mode yes
port 0
tls-port 6379
tls-cert-file /etc/redis/tls/server.crt
tls-key-file /etc/redis/tls/server.key
tls-ca-cert-file /etc/redis/tls/ca.crt
tls-auth-clients yes
~~~

Với **tls-auth-clients yes**, mọi client (bao gồm redis-cli và Java) phải có certificate/key thích hợp được Redis tin tưởng. Nếu chọn xác thực ACL bằng username/password cùng mTLS, hai cơ chế hoạt động ở các tầng khác nhau.

Không coi ví dụ **bind 127.0.0.1** là cấu hình cluster hay production đa máy. Khi triển khai thực tế, Redis phải bind/announce địa chỉ có thể truy cập từ những client/node được phép, và firewall phải giới hạn nguồn truy cập.

## 4. PKI cho Redis: CA, SAN, chứng chỉ và vòng đời secret

### 4.1. Cần những certificate gì?

Trong mô hình production, thường có:

1. **CA hoặc CA bundle** mà client và server tin cậy.
2. **Server certificate + private key** cho từng Redis endpoint, với DNS/IP tương ứng trong **Subject Alternative Name (SAN)**.
3. **Client certificate + private key** cho Java/redis-cli khi mTLS bật.
4. Certificate đủ điều kiện xác thực **node-to-node** khi replica hoặc Cluster cần vừa đóng vai client TLS vừa đóng vai server TLS.

Tùy PKI, một certificate server có thể được cấp các **Extended Key Usage (EKU)** như serverAuth; node đồng thời là TLS client có thể cần clientAuth thích hợp. Phải kiểm tra chính sách của CA và Redis/OpenSSL thực tế; không tái sử dụng bừa certificate chỉ có serverAuth cho mọi vai trò nếu xác minh EKU của peer yêu cầu clientAuth.

### 4.2. SAN và tên endpoint

Ứng dụng Java kết nối:

~~~text
rediss://redis-primary.internal.example:6379
~~~

Certificate Redis phải phù hợp tên **redis-primary.internal.example** theo quy tắc hostname verification của client. Nếu chỉ có SAN=DNS:localhost mà client truy cập qua IP **10.10.1.17**, việc kiểm tra hostname có thể thất bại dù certificate được CA ký đúng.

| Kết nối | Tên cần cân nhắc trong SAN |
| --- | --- |
| Một node lab localhost | DNS:localhost, IP:127.0.0.1 |
| Redis nội bộ qua DNS riêng | DNS theo endpoint mà Java thực sự dùng |
| Redis Cluster | Tên/IP **mọi node** do CLUSTER SHARDS/SLOTS và redirect quảng bá |
| Container/Kubernetes | DNS/Service/Pod identity tương ứng với endpoint và chính sách routing |

Không giải quyết lỗi hostname bằng cách tắt **verifyPeer** trên Java production. Hãy sửa SAN, hostname kết nối hoặc đường dẫn tin cậy.

### 4.3. CA chain và private key

Client chỉ tin server khi chain có thể xác minh đến trust anchor mà client cho phép. Nếu CA nội bộ không nằm trong **Java truststore**, kết nối có thể báo **PKIX path building failed**, dù redis-cli trên máy khác hoạt động vì dùng CA bundle riêng.

Nguyên tắc:

- Dùng **CA dành riêng cho môi trường/cluster** khi có thể để hạn chế phạm vi tin cậy.
- Không dùng chung private key của một node làm **key của tất cả node** trừ khi có lý do chính sách được chấp thuận; ưu tiên certificate/key riêng để có khả năng thu hồi/rotation độc lập.
- Private key được mount read-only khi phù hợp, chỉ user Redis/ứng dụng đọc được.
- Không đóng gói private key vào container image công khai hoặc source control.
- Thử xác nhận **chain**, SAN, EKU, key match, thời hạn trước rollout.

### 4.4. TLS không thay thế ACL

Ví dụ Java application dùng user Redis ACL **app-reader** với quyền GET ở prefix được phép. TLS bảo vệ byte trên mạng; ACL quyết định lệnh/key nào user đó có thể truy cập.

Mô hình cần:

~~~text
Mạng/firewall -> TLS peer verification -> Redis AUTH/ACL -> business authorization
~~~

Không tạo user Redis mặc định với quyền quản trị toàn phần cho mọi application chỉ vì endpoint có TLS. Xác thực kênh giao tiếp và phân quyền command là **hai quyết định bảo mật độc lập**.

## 5. Máy khách: redis-cli, Java và các dịch vụ phụ trợ

### 5.1. redis-cli phải nói TLS với TLS listener

Với Redis TLS-only tại localhost:6379 và mTLS bật:

~~~bash
redis-cli -h localhost -p 6379 \
  --tls \
  --cacert /etc/redis/client-ca/ca.crt \
  --cert /etc/redis/client-ca/java-client.crt \
  --key /etc/redis/client-ca/java-client.key \
  PING
~~~

Kỳ vọng nhận **PONG** khi server đang hoạt động, certificate hợp lệ, network/ACL cho phép và version redis-cli hỗ trợ TLS. Nếu Redis yêu cầu ACL, cần thêm cơ chế authentication phù hợp; không hardcode password production trực tiếp vào lệnh shell lưu trong history.

Nếu server không yêu cầu client certificate, cli có thể chỉ cần **--tls --cacert ...**, nhưng phải hiểu **tls-auth-clients no** là lựa chọn cấu hình có chủ đích, không phải bắt buộc để TLS hoạt động.

### 5.2. Các cách kết nối sai thường gặp

| Cách gọi | Endpoint | Kết quả thường gặp |
| --- | --- | --- |
| redis-cli không **--tls** | TLS-only | Lỗi handshake, connection reset hoặc timeout |
| redis-cli **--tls** | Plaintext-only | Handshake failure hoặc lỗi protocol |
| redis-cli **--tls**, thiếu CA thích hợp | Server cert từ CA nội bộ | Verification failure |
| redis-cli **--tls**, SAN sai | Kết nối qua IP/DNS không nằm trong cert | Hostname/peer verification failure |
| redis-cli **--tls**, CA đúng nhưng không có client cert | Server yêu cầu mTLS | TLS alert bad certificate/handshake failure |
| TLS handshake thành công, ACL user sai | Redis AUTH/ACL từ chối | NOAUTH/WRONGPASS/NOPERM tùy trường hợp |

**Lỗi TLS và lỗi ACL xảy ra ở các tầng khác nhau**. Không sửa một lỗi **certificate verify failed** bằng cách thay Redis password, cũng không sửa **NOPERM** bằng cách bỏ kiểm tra certificate.

### 5.3. Redis CLI Cluster mode cần --tls và -c

Redis Cluster client phải có khả năng đi theo redirect:

~~~bash
redis-cli -c -h redis-node-a.internal -p 6379 \
  --tls \
  --cacert /etc/redis/tls/ca.crt \
  --cert /etc/redis/tls/client.crt \
  --key /etc/redis/tls/client.key \
  GET 'cart:{user42}:items'
~~~

Lệnh GET có thể được route sang một Redis node khác. **Certificate của node đích và địa chỉ được CLUSTER SHARDS/SLOTS hoặc MOVED quảng bá cũng phải hợp lệ**. Bài lab chỉ có một endpoint TLS hoạt động chưa chứng minh toàn Cluster đã triển khai TLS đúng.

### 5.4. Exporter/health checker cũng là Redis clients

Một danh sách hay bị bỏ sót trong migration:

- Ứng dụng Java chính, worker, scheduled job, notification service.
- **redis-cli** từ CI/CD, maintenance scripts.
- Exporter Prometheus, agent giám sát, APM probes.
- Backup/restore tools tương tác qua Redis commands.
- Redis Sentinel clients hoặc service discovery.
- Các sidecar, queue consumers và integration test.

Chỉ cần **một cron job** còn kết nối plaintext vào port cũ có thể âm thầm mất khả năng kiểm tra key hoặc kích hoạt cảnh báo sai sau khi port plaintext bị tắt.

### 5.5. Hợp đồng kết nối Java

Một kết nối Redis an toàn nên có các thông tin rõ ràng:

~~~text
host              = redis.internal.example
port              = 6379, là TLS listener thực tế
tls               = enabled
trusted CAs       = CA bundle/truststore phù hợp
hostname verify   = enabled
client certificate= present nếu mTLS bắt buộc
Redis ACL user    = user của workload, quyền tối thiểu
timeouts          = connect/read/command, không chờ vô hạn
~~~

Nên quản lý chúng qua cấu hình vận hành/secrets, không embed vào code. Không chụp ảnh hay đưa password/private key vào hướng dẫn nội bộ công khai.

## 6. Replication: bảo vệ kết nối từ replica tới primary

### 6.1. Đường dữ liệu replication là một kết nối client theo hướng đi

Replica là **TLS client** khi nó kết nối tới primary. Redis primary lắng nghe trên **tls-port**; phía replica phải biết dùng TLS cho kết nối outgoing bằng **tls-replication yes**.

~~~mermaid
sequenceDiagram
    participant R as Redis replica
    participant P as Redis primary
    R->>P: TCP connect tới tls-port
    R->>P: TLS ClientHello
    P-->>R: Server certificate
    R->>R: Verify CA / policy
    R-->>P: Client certificate nếu primary yêu cầu mTLS
    P-->>R: TLS handshake established
    R->>P: REPLCONF / PSYNC qua TLS
    P-->>R: Snapshot / replication stream được mã hóa
~~~

**tls-replication yes trên replica là điều kiện then chốt**. Nếu primary đặt **port 0** và chỉ lắng nghe TLS, nhưng replica vẫn cố nói RESP plaintext với cổng TLS, replication link sẽ không hình thành.

### 6.2. Cấu hình primary và replica minh họa

Primary:

~~~conf
# Primary được truy cập từ mạng chỉ định, certificate/key là của node này.
port 0
tls-port 6379
tls-cert-file /etc/redis/tls/primary.crt
tls-key-file /etc/redis/tls/primary.key
tls-ca-cert-file /etc/redis/tls/ca.crt
tls-auth-clients yes
appendonly yes
~~~

Replica:

~~~conf
port 0
tls-port 6379
tls-cert-file /etc/redis/tls/replica.crt
tls-key-file /etc/redis/tls/replica.key
tls-ca-cert-file /etc/redis/tls/ca.crt
tls-auth-clients yes
tls-replication yes
replicaof redis-primary.internal.example 6379
appendonly yes
~~~

Đây là **mẫu topology**, không phải file redis.conf sẵn dùng trên mọi hạ tầng. Cần khai báo **bind**, authentication/ACL, volume, protected-mode, announce addresses và firewall phù hợp. Các certificate phải tin nhau theo PKI; replica có thể cần credential/ACL riêng cho replication tùy cấu hình auth, và đường dẫn private key phải đúng permission.

### 6.3. Bật tls-replication trên những node có khả năng đổi role

Trong Sentinel hoặc Cluster, replica hôm nay có thể trở thành primary ngày mai, còn primary cũ có thể trở thành replica sau phục hồi. Cấu hình TLS chỉ trên replica hiện tại mà không được quản lý nhất quán giữa các node có thể tạo lỗi **sau failover**, dù hệ thống chạy ổn định trước đó.

Kế hoạch triển khai cần bảo đảm:

- Mỗi node có certificate/key/CA phù hợp với vai trò server và client.
- Mỗi node dự kiến trở thành replica có khả năng khởi tạo **TLS replication**.
- Endpoint TLS mà **replicaof** hoặc cơ chế failover tạo ra có thể kết nối, SAN/trust phù hợp.
- ACL/replication authentication không bị bỏ quên.
- Khi failover, **replica mới** và **primary mới** tiếp tục phục vụ TLS đúng đường.

### 6.4. Quan sát replication sau khi bật TLS

~~~bash
redis-cli --tls --cacert /etc/redis/tls/ca.crt \
  --cert /etc/redis/tls/operator.crt \
  --key /etc/redis/tls/operator.key \
  -h redis-primary.internal.example -p 6379 INFO replication
~~~

Trên replica (dùng endpoint/chứng chỉ thích hợp) cũng cần kiểm tra:

~~~text
role:slave
master_link_status:up
master_sync_in_progress:0
~~~

Tên role/field có thể phụ thuộc phiên bản; **master_link_status:up** là một tín hiệu cần thiết, không phải bằng chứng đầy đủ rằng data mới nhất đã được **AOF fsync**. TLS xác nhận đường truyền, replication offset/lag xác nhận tiến độ sao chép, persistence xác nhận lưu bền: ba loại evidence khác nhau.

### 6.5. TLS và full resynchronization

Khi replica mới nối vào hoặc không thể partial resync, Redis có thể cần truyền **snapshot RDB và replication stream**. Nếu dùng TLS, các byte trên đường kết nối replica/primary được bảo vệ trong phiên TLS, nhưng:

- TLS không mã hóa file RDB/AOF lưu trên disk.
- TLS không giảm nhu cầu network bandwidth cho full sync.
- TLS thêm chi phí CPU cho mã hóa/giải mã.
- Replica còn có thể lag do disk, memory, network hoặc xử lý snapshot, không chỉ handshake.

Một đường replication TLS bị ngắt có thể tự nối lại tùy topology; cần đo **reconnect count, sync duration và lag** thay vì chỉ xem redis-cli PING.

### 6.6. WAIT/WAITAOF không thay thế TLS

**WAIT** chờ replica xác nhận đã nhận replication offset theo semantics lệnh. **WAITAOF** (Redis 7.2+ và cấu hình phù hợp) có thể chờ AOF fsync local/replica. Cả hai **không mã hóa** byte trên mạng.

Một replication link plaintext vẫn plaintext dù ứng dụng dùng WAIT/WAITAOF; một replication link TLS vẫn có thể bất đồng bộ và có nguy cơ mất cập nhật sau failover.

## 7. Redis Cluster: TLS cho cluster bus và kết nối giữa node

### 7.1. Cluster có một giao thức nội bộ riêng

Redis Cluster dùng **client-facing RESP port** để xử lý các lệnh GET/SET và **cluster bus** để trao đổi gossip, status và phối hợp failover. Cluster bus không chỉ mang dữ liệu ứng dụng; nó ảnh hưởng tính đúng đắn của topology và chủ sở hữu 16.384 hash slots.

Trong cấu hình truyền thống, bus port thường là **client port + 10000**, hoặc có thể đặt cụ thể bằng thiết lập cluster bus. Không suy ra trong mọi topology/NAT bus port thực tế luôn bằng tls-port+10000; hãy kiểm tra **CLUSTER NODES/SHARDS và tham số announce** của Redis đang chạy.

### 7.2. TLS cho Cluster dùng tls-cluster yes

~~~conf
# Mẫu cho Redis Cluster node có TLS ở endpoint client.
cluster-enabled yes
cluster-config-file nodes.conf
cluster-node-timeout 5000
port 0
tls-port 6379
tls-cert-file /etc/redis/tls/node.crt
tls-key-file /etc/redis/tls/node.key
tls-ca-cert-file /etc/redis/tls/ca.crt
tls-auth-clients yes
tls-replication yes
tls-cluster yes
~~~

**tls-cluster yes** yêu cầu Redis bảo vệ các kết nối cluster bus và giao tiếp liên node tương ứng bằng TLS; cấu hình đồng bộ trên **mọi node** trong một cụm là thiết yếu. **tls-replication yes** vẫn cần cho các đường replica → primary, không thể bỏ qua chỉ vì đã bật tls-cluster.

Không tự chạy một cấu hình Cluster như trên trên production: cần certificate cho từng node, địa chỉ/bind/announce đúng, network firewall cho client và bus port, slot assignment và backup/runbook.

### 7.3. Vì sao cluster bus cần bảo vệ?

Cluster bus ảnh hưởng quá trình nhận biết node và failover. Trong các triển khai/bản Redis có cluster bus không xác thực, một host không đáng tin có thể gửi traffic giao thức cụm gây nguy cơ nghiêm trọng. Tài liệu Redis gần đây làm rõ **tls-cluster** là cơ chế xác thực các peer cluster bus; một số bản mới có **cluster-bus-port-protected-mode** để từ chối khởi động Cluster nếu bus không được bảo vệ, trừ khi quản trị viên chủ động chấp nhận cấu hình bus không xác thực.

**Chi tiết mặc định và tên tham số thay đổi theo nhánh/phiên bản Redis.** Không áp đặt rằng mọi Redis 6/7/8 đều có cùng guard mới; kiểm tra release notes và cấu hình tương ứng khi nâng cấp.

Không đề xuất **cluster-bus-port-protected-mode no** như một cách khắc phục mặc định khi Cluster không khởi động: đó là chấp nhận giảm bảo vệ bus. Với production, ưu tiên bật **tls-cluster yes** và sửa chứng chỉ/CA/network.

### 7.4. Mỗi node phải tin và xác thực peer cluster

Một node vừa là TLS server khi nhận kết nối, vừa là TLS client khi kết nối node khác. Kế hoạch PKI cần giải quyết:

- Certificate/CA hợp lệ ở cả hai chiều; EKU phù hợp khi node đóng cả vai client/server.
- **Node ID** và địa chỉ DNS/IP dùng trong thực tế, không chỉ hostname kiểm thử.
- CA bundle chứa những CA cần thiết trong giai đoạn rotation, tránh cluster bị chia cắt.
- Firewall cho cluster bus nhưng **không mở bus ra Internet**.
- Endpoint quảng bá từ CLUSTER NODES/SHARDS phù hợp vùng mạng, proxy/NAT và TLS clients.

Trong một số phiên bản/cấu hình node-to-node, việc xác minh **hostname riêng của peer** có thể khác chính sách client Java. Không được suy rằng chỉ vì chain được CA ký thì **SAN của đúng node** đã được kiểm tra; đánh giá cơ chế peer verification theo version và chọn CA riêng cho Cluster nếu cần.

### 7.5. Cluster-aware client phải kiểm tra TLS trên mọi node

~~~mermaid
sequenceDiagram
    participant J as Java Cluster client
    participant A as Redis A / TLS
    participant B as Redis B / TLS
    J->>A: TLS handshake + GET key
    A-->>J: MOVED slot B
    J->>B: TLS handshake tới B
    B-->>J: Xác minh cert B và xử lý GET
~~~

Nếu A có certificate hợp lệ nhưng B không có SAN đúng hoặc B chỉ lắng nghe plaintext, Java có thể kết nối seed thành công rồi thất bại khi gặp **MOVED** đến B. Đừng kết luận Redis Cluster mất key khi thực tế là lỗi peer verification ở node đích.

### 7.6. Tác động lên resharding và failover

Trong lúc resharding, Redis client có thể nhận **MOVED/ASK** và mở kết nối TLS tới node mới. Trong failover, replica được promote có thể bắt đầu phục vụ client như primary. Vì vậy:

1. Trước migration, kiểm tra TLS trên **tất cả** primary/replica.
2. Sau migration, thử routing tới mọi slot owner, không chỉ một key.
3. Khi failover, kiểm tra connection recovery, certificate của primary mới, replication TLS của node đổi role.
4. Không retry thao tác không idempotent một cách mù quáng khi mất phản hồi do TLS reconnect.

TLS giúp bảo vệ traffic và xác thực peer, **không cung cấp transaction nguyên tử xuyên nhiều primary hoặc bảo đảm mọi ghi đã ACK tồn tại sau failover**.

### 7.7. Redis Cluster và quản trị key/slot

Các lệnh quan sát:

~~~bash
redis-cli --tls --cacert /etc/redis/tls/ca.crt \
  --cert /etc/redis/tls/operator.crt \
  --key /etc/redis/tls/operator.key \
  -h redis-node-a.internal -p 6379 CLUSTER INFO

redis-cli --tls --cacert /etc/redis/tls/ca.crt \
  --cert /etc/redis/tls/operator.crt \
  --key /etc/redis/tls/operator.key \
  -h redis-node-a.internal -p 6379 CLUSTER SHARDS
~~~

Đối với Redis Cluster nhiều node, **CLUSTER INFO** từ một node chỉ là góc nhìn tại thời điểm đó. Khi có lỗi TLS/cluster bus, đối chiếu log và trạng thái từ nhiều node, network reachability, certificate validity và slot coverage.

## 8. Sentinel và proxy: những kênh dễ bị bỏ sót

### 8.1. Sentinel có hành vi TLS riêng

Redis Sentinel sử dụng cơ chế networking của Redis, nhưng **tls-replication** còn liên quan việc Sentinel kết nối tới Redis primary và những Sentinel khác. Tài liệu chính thức mô tả rằng khi Sentinel dùng TLS, cấu hình **tls-replication** quyết định các kết nối Sentinel ra ngoài sử dụng TLS và cách listener Sentinel được cấu hình tương ứng.

Nếu chuyển Redis primary/replica sang TLS-only mà không cập nhật Sentinel:

- Sentinel có thể không kết nối tới Redis primary.
- Monitoring/automatic failover bị suy giảm hoặc không hoạt động.
- Java Sentinel client nhận endpoint mới nhưng kết nối bằng plaintext/CA sai.

Hãy chạy một **failover drill Sentinel** trong staging với đúng TLS/ACL/bind/port/certificates, không chỉ kiểm tra một PING.

### 8.2. Service discovery và advertised endpoints

Java có thể lấy master address từ Sentinel hoặc từ Cluster topology. Nếu endpoint mới dùng IP/DNS không có trong server certificate SAN, TLS hostname verification sẽ thất bại. Cần thiết kế trước:

~~~text
discovery endpoint -> địa chỉ Redis thực -> SAN tương ứng -> client trust
~~~

Một cấu hình certificate đúng với **redis-service.internal** chưa chắc đúng khi Sentinel trả **redis-node-b.internal** hoặc một IP pod khác.

### 8.3. Proxy/load balancer: biết vị trí termination

Các lựa chọn:

| Mô hình | Ưu điểm | Rủi ro |
| --- | --- | --- |
| Java TLS trực tiếp Redis | Ít chặng, rõ peer | Java cần reachability và trust cho mọi node |
| TLS tới proxy, TLS tới Redis | Có thể tập trung routing và bảo vệ mỗi chặng | Quản lý hai bộ session/certificate/trust |
| TLS tới proxy, plaintext tới Redis | Đơn giản hơn downstream | Đoạn sau proxy không được TLS bảo vệ |
| mTLS service mesh | Có cơ chế identity/rotation tập trung nếu triển khai đúng | Phải hiểu liệu Redis và cluster bus thực sự được mã hóa hay chỉ app port |

Với Cluster, **proxy không hiểu Redis Cluster protocol** có thể làm MOVED/ASK trỏ tới địa chỉ Redis mà client không thể truy cập. Không đặt một TCP load balancer bất kỳ phía trước sáu node rồi mặc định Redis Cluster trở thành một endpoint duy nhất với transaction/route đúng.

### 8.4. TLS và firewall phải đi cùng nhau

TLS không biện minh việc mở cổng Redis/cluster bus ra toàn Internet. Cần:

- Giới hạn nguồn IP/subnet/VPC/security group/NetworkPolicy.
- Chỉ cho phép cổng cần thiết giữa application, node và hệ giám sát.
- Không để endpoint mặc định với ACL rộng và password mẫu.
- Audit thay đổi firewall/allowlist và giám sát kết nối không mong muốn.
- Đảm bảo secret/certificates không bị công bố qua logs, diagnostic bundles hoặc container image.

## 9. Thực hành TLS-only và mTLS bằng Redis standalone cô lập

### 9.1. Phạm vi an toàn

Lab này **chỉ dành cho máy thử nghiệm** có Redis Server và redis-cli được build với TLS, OpenSSL và shell kiểu Bash/Linux/WSL. Không cần internet, không dùng certificate production và không sửa cặp file Redis module nào ngoài tài liệu đang được viết.

Chúng ta sẽ tạo **CA ngắn hạn**, một certificate server có **SAN=localhost**, một certificate client, chạy Redis TLS-only tại **127.0.0.1:6387** và kiểm tra mTLS bằng redis-cli.

**Giới hạn quan trọng:** private key trong lab được tạo không mã hóa để Redis/redis-cli đọc không tương tác. Nó phải nằm trong thư mục test chỉ user hiện tại truy cập, **không** được đưa vào repository, container image, backup công khai hoặc tái sử dụng cho production. Mọi triển khai thật cần PKI và secret management của tổ chức.

### 9.2. Tạo thư mục riêng, không chạm Redis đang chạy

~~~bash
# Bash/Linux/WSL, chạy trên máy lab, không chạy trên production.
umask 077
LAB="$(mktemp -d /tmp/redis-security-005.XXXXXX)"
echo "Thư mục lab: $LAB"
cd "$LAB" || exit 1
~~~

Ghi nhớ giá trị đường dẫn **LAB** được in ra để dùng với terminal thứ hai khi cần. Không xóa một thư mục bất kỳ trùng tên nếu không xác minh quyền sở hữu và dữ liệu bên trong.

### 9.3. Tạo CA ngắn hạn

~~~bash
openssl genpkey -algorithm RSA \
  -pkeyopt rsa_keygen_bits:3072 \
  -out ca.key

openssl req -x509 -new -sha256 \
  -key ca.key \
  -days 2 \
  -subj "/CN=redis-security-005-lab-ca" \
  -out ca.crt
~~~

Trong PKI thật, **CA private key không nên nằm cùng máy ứng dụng/Redis**. Ở đây đặt trong thư mục tạm chỉ để học quy trình, với quyền hạn hạn chế do umask. Không sao chép **ca.key** sang Redis node hoặc Java client production.

### 9.4. Tạo certificate server có SAN phù hợp

~~~bash
openssl genpkey -algorithm RSA \
  -pkeyopt rsa_keygen_bits:2048 \
  -out server.key

openssl req -new \
  -key server.key \
  -subj "/CN=localhost" \
  -out server.csr

printf 'subjectAltName=DNS:localhost,IP:127.0.0.1\nextendedKeyUsage=serverAuth\nkeyUsage=digitalSignature,keyEncipherment\n' \
  > server.ext

openssl x509 -req -sha256 -days 2 \
  -in server.csr \
  -CA ca.crt -CAkey ca.key -CAcreateserial \
  -extfile server.ext \
  -out server.crt
~~~

Vì redis-cli sẽ kết nối tới **localhost**, SAN DNS:localhost cho phép kiểm tra danh tính server. SAN IP:127.0.0.1 hỗ trợ trường hợp dùng IP ở nơi client xử lý hostname verification theo IP. **CN một mình không nên được dùng thay SAN** trong PKI hiện đại.

### 9.5. Tạo certificate client cho mTLS

~~~bash
openssl genpkey -algorithm RSA \
  -pkeyopt rsa_keygen_bits:2048 \
  -out client.key

openssl req -new \
  -key client.key \
  -subj "/CN=redis-security-005-lab-client" \
  -out client.csr

printf 'extendedKeyUsage=clientAuth\nkeyUsage=digitalSignature\n' \
  > client.ext

openssl x509 -req -sha256 -days 2 \
  -in client.csr \
  -CA ca.crt -CAkey ca.key -CAcreateserial \
  -extfile client.ext \
  -out client.crt
~~~

Certificate client đã được CA lab ký và chứa EKU clientAuth. Redis sẽ kiểm tra cert đó khi **tls-auth-clients yes**. Một certificate client hợp lệ **không tự cho phép** lệnh CONFIG/FLUSHALL nếu ACL tương ứng bị hạn chế.

### 9.6. Kiểm tra certificate trước khi chạy Redis

~~~bash
openssl verify -CAfile ca.crt server.crt
openssl verify -CAfile ca.crt client.crt

openssl x509 -in server.crt -noout -subject -issuer -dates
openssl x509 -in server.crt -noout -text

openssl x509 -in client.crt -noout -subject -issuer -dates
~~~

Trong output server, tìm **X509v3 Subject Alternative Name** chứa localhost và 127.0.0.1; kiểm tra thời hạn chỉ có hai ngày và CA trùng với lab. **openssl verify** xác minh chain, không thay cho bước xác minh hostname đúng như Java/redis-cli khi kết nối.

### 9.7. Chạy Redis TLS-only trong lab

Trước khi mở port 6387, xác nhận **không có dịch vụ khác đang sử dụng port**. Trong terminal đã export LAB:

~~~bash
# Chỉ chạy trên Redis lab đã kiểm tra port 6387 trống.
redis-server \
  --bind 127.0.0.1 \
  --protected-mode yes \
  --port 0 \
  --tls-port 6387 \
  --tls-cert-file "$LAB/server.crt" \
  --tls-key-file "$LAB/server.key" \
  --tls-ca-cert-file "$LAB/ca.crt" \
  --tls-auth-clients yes \
  --save "" \
  --appendonly no \
  --dir "$LAB" \
  --pidfile "$LAB/redis.pid" \
  --logfile "$LAB/redis.log" \
  --daemonize yes
~~~

**port 0** vô hiệu Redis plaintext listener, **tls-port 6387** mở TLS. Vì bind localhost, endpoint không phục vụ từ host khác theo cấu hình lab. Snapshot/AOF được tắt để dữ liệu test không lưu bền, **không** áp dụng mẫu đó cho state nghiệp vụ.

Nếu Redis không khởi động, kiểm tra phiên bản có TLS, quyền đọc key/cert, port conflict và log **redis.log trong đúng thư mục lab**; không bật port plaintext để lách handshake một cách mù quáng.

### 9.8. Kiểm tra redis-cli có client certificate

~~~bash
redis-cli -h localhost -p 6387 \
  --tls \
  --cacert "$LAB/ca.crt" \
  --cert "$LAB/client.crt" \
  --key "$LAB/client.key" \
  PING

redis-cli -h localhost -p 6387 \
  --tls --cacert "$LAB/ca.crt" \
  --cert "$LAB/client.crt" --key "$LAB/client.key" \
  SET lab:security:005:sample encrypted

redis-cli -h localhost -p 6387 \
  --tls --cacert "$LAB/ca.crt" \
  --cert "$LAB/client.crt" --key "$LAB/client.key" \
  GET lab:security:005:sample
~~~

Kỳ vọng lần lượt **PONG**, **OK** và **encrypted**. Lưu ý đây là **String value được truyền qua TLS**, không phải Redis lưu value đã mã hóa bên trong RAM; GET sẽ trả plaintext cho client đã được phép truy cập.

### 9.9. Kiểm tra trường hợp thiếu client certificate

~~~bash
# Cố ý THIẾU --cert/--key để quan sát yêu cầu mTLS của lab.
redis-cli -h localhost -p 6387 \
  --tls --cacert "$LAB/ca.crt" PING
~~~

Với **tls-auth-clients yes**, handshake thường bị từ chối vì client không trình cert, trước cả khi Redis xử lý PING. Đây là kết quả mong đợi của test **negative path**. Không dùng **--insecure** hay **tls-auth-clients no** để “chữa lỗi” mà không hiểu chính sách xác thực.

Nếu trường hợp thiếu cert vẫn hoạt động, kiểm tra bạn đang kết nối đúng server/port/config và log TLS. Đừng mặc định mọi managed Redis có chính sách mTLS giống Redis Open Source tự quản trị.

### 9.10. Dùng OpenSSL quan sát handshake và verify server

~~~bash
openssl s_client \
  -connect localhost:6387 \
  -servername localhost \
  -verify_hostname localhost \
  -CAfile "$LAB/ca.crt" \
  -cert "$LAB/client.crt" \
  -key "$LAB/client.key"
~~~

Quan sát certificate chain, TLS version, cipher suite và **Verify return code**; thoát bằng đóng phiên. **s_client kết nối TLS không đồng nghĩa đã gửi Redis AUTH hoặc đã đọc dữ liệu Redis thành công**.

Trong production, lấy thông tin peer/certificate bằng cơ chế giám sát hoặc công cụ được phép. Không chạy nhiều vòng handshake synthetic quá dày làm cạn connection slot.

### 9.11. Dừng và dọn lab đúng phạm vi

~~~bash
redis-cli -h localhost -p 6387 \
  --tls --cacert "$LAB/ca.crt" \
  --cert "$LAB/client.crt" --key "$LAB/client.key" \
  SHUTDOWN NOSAVE
~~~

Đợi tiến trình Redis lab đã thoát; chỉ khi chắc chắn **LAB** là đường dẫn vừa được mktemp tạo và không có dữ liệu cần giữ mới tự xóa thư mục này bằng công cụ quản lý file của bạn.

**Không** dùng FLUSHALL/FLUSHDB, không xóa certificate/volume của Redis production và không dùng lại CA test hai ngày này làm CA tin cậy trong môi trường thật.

## 10. Kiểm tra kết nối TLS cho replication và Cluster mà không tạo cảm giác an toàn giả

### 10.1. Vì sao chỉ một PING không đủ?

Kết quả PONG từ client chứng minh một đường Java/redis-cli → Redis listener đang hoạt động. Nó **không** chứng minh:

- Replica đang dùng TLS ra primary.
- Cluster bus đã dùng TLS.
- Sentinel có TLS.
- Mọi node sau failover có cert và trust hợp lệ.
- Không còn listener plaintext.

Vì vậy, nên thiết kế test theo **ma trận đường truyền**.

### 10.2. Ma trận kiểm thử luồng

| Luồng | Test dương tính | Test âm tính/giới hạn |
| --- | --- | --- |
| Java → primary | GET/SET qua TLS + peer verify + ACL | Sai CA/SAN hoặc thiếu client cert phải fail |
| redis-cli → primary | --tls + cacert (+ cert/key) trả PONG | Plaintext tới TLS-only không hoạt động |
| Replica → primary | **master_link_status:up**, replication offset tiến lên khi ghi | Không bật tls-replication hoặc trust sai làm link fail |
| Cluster bus A ↔ B | Cluster hội tụ, slot coverage và cluster_state ổn định với tls-cluster yes | Một node trust sai không thể tham gia đúng |
| Cluster client redirect | Key thuộc node B vẫn đọc được qua TLS sau MOVED/ASK | Cert B sai SAN gây handshake fail |
| Sentinel → primary | Sentinel thấy node/mode, failover drill được phép | Thiếu tls-replication làm detection/failover lỗi |
| Exporter/backup job → Redis | Metric/job chạy với TLS/ACL đúng | Job plaintext cũ không thể kết nối |

Không kích hoạt lỗi thật trên production để kiểm chứng các trường hợp âm tính; thực hiện ở staging và dùng certificates test.

### 10.3. Cấu hình replication lab hai node — sơ đồ, không cần chạy trên production

~~~text
Primary TLS listener   : localhost:6387
Replica TLS listener   : localhost:6388
Replica outgoing       : tls-replication yes
Replica target         : localhost:6387
Certificates           : CA riêng của lab
Security policy        : mTLS + Redis ACL phù hợp
~~~

Một replica cần **certificate và key riêng** đủ điều kiện trình khi nó làm TLS client. Trong lab một máy, SAN localhost có thể dùng cho các peer kết nối qua localhost; trong production phải có certificate tương ứng tên thực tế của từng node.

Để quan sát replica đã kết nối:

~~~bash
redis-cli --tls --cacert /path/ca.crt \
  --cert /path/operator.crt --key /path/operator.key \
  -h replica.internal -p 6379 INFO replication
~~~

**master_link_status:up** và offset/lag đi đúng chiều là evidence cho replication; dùng **tcpdump/Wireshark chỉ trong phạm vi được phép** nếu cần xác minh bytes trên wire. Không ghi capture chứa payload nhạy cảm ra nơi thiếu kiểm soát, nhất là khi có giai đoạn còn plaintext.

### 10.4. Chứng minh Cluster bus đang dùng TLS cần cả cấu hình và quan sát

Một Cluster đang **cluster_state:ok** có thể sử dụng cluster bus plaintext trong một số phiên bản/cấu hình. Do đó muốn chứng minh bảo vệ bus:

1. Kiểm tra Redis version/build TLS.
2. Xác minh **tls-cluster yes** trên mọi node theo phương pháp quản trị được phép.
3. Kiểm tra certificate/CA và các node đã thực sự có TLS connectivity.
4. Kiểm tra log/telemetry lúc node join và failover/reshard trong staging.
5. Xác minh không có đường cluster bus plaintext được vô tình cho phép.

Không dùng việc GET/SET thành công qua TLS để khẳng định bus nội bộ đã bảo mật; client port và bus port là hai transport khác nhau.

## 11. Java Lettuce: rediss://, truststore, mTLS và Redis Cluster

### 11.1. Bật TLS không đồng nghĩa đã cấu hình trust đúng

Lettuce là Java client hỗ trợ Redis standalone, Sentinel, Cluster, pipelining và asynchronous API. Với Redis TLS, một RedisURI thường được tạo bằng:

~~~java
RedisURI uri = RedisURI.Builder.redis("redis.internal.example", 6379)
        .withSsl(true)
        .withVerifyPeer(true)
        .build();
~~~

Hoặc dùng URI scheme:

~~~text
rediss://redis.internal.example:6379
~~~

**rediss://** biểu thị Redis over TLS; **redis://** là kết nối plaintext thông thường. Nhưng chỉ thêm chữ **s** không bảo đảm thành công nếu client chưa tin CA nội bộ, hostname không nằm trong SAN hoặc server yêu cầu mTLS mà Java chưa có client certificate/key.

### 11.2. Java demo mTLS sử dụng PEM và Lettuce SslOptions

Với Lettuce hiện đại có **SslOptions.Builder.trustManager(...)** và **keyManager(...)**, có thể chỉ định CA và client certificate/key PEM:

~~~java
import io.lettuce.core.ClientOptions;
import io.lettuce.core.RedisClient;
import io.lettuce.core.RedisURI;
import io.lettuce.core.SslOptions;
import io.lettuce.core.api.StatefulRedisConnection;
import io.lettuce.core.api.sync.RedisCommands;

import java.io.File;
import java.time.Duration;

public final class RedisTlsLettuceDemo {
    private RedisTlsLettuceDemo() {}

    public static void main(String[] args) {
        // Đặt đường dẫn tới đúng thư mục lab do mktemp tạo.
        String lab = System.getenv("REDIS_TLS_LAB_DIR");
        if (lab == null || lab.isBlank()) {
            throw new IllegalArgumentException(
                    "REDIS_TLS_LAB_DIR is required");
        }

        RedisURI uri = RedisURI.Builder
                .redis("localhost", 6387)
                .withSsl(true)
                .withVerifyPeer(true)
                .withTimeout(Duration.ofSeconds(5))
                .build();

        SslOptions sslOptions = SslOptions.builder()
                .jdkSslProvider()
                .trustManager(new File(lab, "ca.crt"))
                .keyManager(
                        new File(lab, "client.crt"),
                        new File(lab, "client.key"),
                        null)
                .build();

        RedisClient client = RedisClient.create(uri);
        client.setOptions(ClientOptions.builder()
                .sslOptions(sslOptions)
                .build());

        try (StatefulRedisConnection<String, String> connection =
                     client.connect()) {
            RedisCommands<String, String> commands = connection.sync();
            System.out.println(commands.ping());
            commands.set("lab:security:005:java", "tls-ok");
            System.out.println(commands.get("lab:security:005:java"));
        } finally {
            client.shutdown();
        }
    }
}
~~~

Ví dụ này chỉ dành cho **Redis standalone TLS lab ở mục 9** với certificate từ lab, dùng **Lettuce 6.x/7.x có các API được nêu**. Tệp client.key do **openssl genpkey** tạo thường ở dạng PKCS#8 PEM phù hợp với **keyManager** theo Javadoc; nếu PKI tổ chức dùng định dạng khác/khóa được mã hóa, cần chuyển hoặc cấu hình đúng.

Để chạy trong môi trường build Java riêng, đặt **REDIS_TLS_LAB_DIR** bằng thư mục vừa tạo, giữ cert/key/trust được bảo vệ. Không log key material hoặc gắn private key vào JAR. Không chạy Gradle hoặc chỉnh dependency của module bài học này.

### 11.3. Khi dùng Java keystore/truststore PKCS12

Trong production, nhiều tổ chức cấp cert/key trong dạng PEM nhưng Java platform dùng **PKCS12/JKS**. Một đường khác là:

~~~text
Redis server certificate -> Java truststore
Java client certificate + private key -> Java keystore
~~~

Chuyển định dạng trong môi trường được cấp phép:

~~~bash
# Chỉ minh họa: tạo keystore PKCS12 client.
# OpenSSL sẽ yêu cầu mật khẩu bảo vệ file output.
openssl pkcs12 -export \
  -in /secure/client.crt \
  -inkey /secure/client.key \
  -out /secure/client-identity.p12 \
  -name redis-client
~~~

Truststore có thể được tạo bằng **keytool -importcert** và tham chiếu trong SslOptions hoặc JVM trust settings theo chính sách tổ chức. Không hardcode password truststore/keystore vào code hoặc commit chúng vào source control. Đặt secret qua credential provider/secret store và xoay vòng theo quy trình.

**Không trộn truststore với keystore:** truststore chứa CA đáng tin để **kiểm tra peer**, keystore thường chứa identity private key/certificate của client để **trình lên server**.

### 11.4. Một ví dụ cấu hình SslOptions với keystore/truststore

~~~java
SslOptions options = SslOptions.builder()
        .jdkSslProvider()
        .keyStoreType("PKCS12")
        .keystore(
                new File("/secure/redis-client.p12"),
                secretProvider.clientStorePassword())
        .truststore(
                new File("/secure/redis-truststore.p12"),
                secretProvider.trustStorePassword())
        .build();
~~~

Đoạn trên là **mẫu cấu hình**, trong đó **secretProvider** là đối tượng ứng dụng tự định nghĩa và hai phương thức trả mật khẩu theo overload API của phiên bản Lettuce. Không sao chép thành một lớp Java độc lập rồi kỳ vọng compile nếu chưa tạo secret provider và kiểm tra constructor/overloads phiên bản đang dùng.

Khi cần ví dụ độc lập có thể biên dịch, dùng ví dụ **PEM trustManager/keyManager** ở mục 11.2. Tránh sử dụng **.withVerifyPeer(false)** để vượt qua lỗi PKIX/hostname; đó là bỏ một lớp kiểm tra danh tính server.

### 11.5. ACL credentials trong Lettuce

Nếu Redis có ACL user riêng:

~~~java
// Lấy từ Secret Manager; không hardcode password production.
char[] password = redisCredentialProvider.getPassword();

RedisURI uri = RedisURI.Builder
        .redis("redis.internal.example", 6379)
        .withSsl(true)
        .withVerifyPeer(true)
        .withAuthentication("app-user", password)
        .build();
~~~

**redisCredentialProvider** là API giả định của hệ thống, không phải class Lettuce sẵn có. Ví dụ chỉ minh họa vị trí tích hợp, cần đối chiếu overload và lifecycle secret trong phiên bản cụ thể. Trên server TLS, AUTH/ACL command được bảo vệ trên đường truyền TLS; Redis vẫn kiểm tra quyền command/key sau khi connection đã established.

### 11.6. Cluster-aware Java client với TLS

Redis Cluster phải dùng **RedisClusterClient** để định tuyến theo slot:

~~~java
import io.lettuce.core.RedisURI;
import io.lettuce.core.cluster.RedisClusterClient;
import io.lettuce.core.cluster.api.StatefulRedisClusterConnection;

RedisURI seed = RedisURI.Builder
        .redis("redis-node-a.internal.example", 6379)
        .withSsl(true)
        .withVerifyPeer(true)
        .build();

RedisClusterClient clusterClient = RedisClusterClient.create(seed);
try (StatefulRedisClusterConnection<String, String> conn =
             clusterClient.connect()) {
    System.out.println(conn.sync().get("lab:security:{user42}:key"));
} finally {
    clusterClient.shutdown();
}
~~~

Trong code production, cấu hình **SslOptions/CA/mTLS/ACL** của cluster client trước khi connect, như nguyên tắc của standalone. Mỗi node trong topology có thể được kết nối sau redirect, do đó server certificate của **mọi node** phải tương thích hostnames/IPs được quảng bá.

Mẫu chỉ minh họa cách tạo RedisClusterClient với TLS; không giả định ví dụ seed chưa có SslOptions riêng sẽ kết nối thành công với **CA nội bộ/mTLS**. Sử dụng cách cấu hình tương ứng với ví dụ 11.2 cho Cluster trước khi gọi connect.

### 11.7. Topology refresh và reconnect khi certificate thay đổi

Một kết nối TLS đang mở có thể tiếp tục tồn tại sau khi file certificate được thay trên disk tùy cơ chế reload/connection lifecycle. Đừng mặc định tất cả Java connections được cập nhật tức thì.

Trong quá trình rotation cần kiểm tra:

- Certificate mới được Redis/proxy nạp theo phương pháp phiên bản hỗ trợ.
- Java TLS trust material được cập nhật và **new connections** dùng phiên bản mới.
- Node mới được Client Cluster discovery vẫn có certificate phù hợp.
- Connection pool/reconnect/backoff không tạo storm khi certificate cũ hết hạn.
- Client không vô hiệu hóa hostname verification khi topology đổi IP.

Đặc biệt, failure handshake khi reconnect có thể ảnh hưởng availability dù connection đã established trước đó vẫn bình thường.

### 11.8. Spring Data Redis / Spring Boot

Nếu dự án dùng Spring Boot, các version gần đây có thuộc tính cấu hình SSL tương ứng như:

~~~properties
# Mẫu ý tưởng cho Spring Boot có hỗ trợ cấu hình SSL Redis tương ứng.
spring.data.redis.host=redis.internal.example
spring.data.redis.port=6379
spring.data.redis.ssl.enabled=true
~~~

**Tên thuộc tính và cấu hình truststore/keystore/SSL bundles tùy phiên bản Spring Boot.** Không coi ba dòng này đủ để mTLS kết nối thành công trên mọi stack; cần cấu hình CA/trust, client identity, ACL, topology Cluster/Sentinel và thử hostname verification.

Ưu tiên dùng cơ chế SSL bundle/secrets của version framework đã triển khai thay vì thêm flags JVM global tắt certificate validation.

## 12. Chuyển đổi từ plaintext sang TLS: kế hoạch rollout và rollback

### 12.1. Không đổi một dòng config rồi coi migration hoàn tất

Giả sử ứng dụng đang dùng Redis plaintext tại port 6379, có primary, một replica, hai ứng dụng Java và exporter. Nếu ngay lập tức cấu hình:

~~~conf
port 0
tls-port 6379
~~~

những client vẫn dùng **redis://** hoặc redis-cli không --tls sẽ bị lỗi. Nếu replica chưa có **tls-replication yes**, replication có thể mất link. Nếu Cluster chưa có **tls-cluster yes**, bus có thể không được bảo vệ hoặc cụm có thể không hình thành đúng tùy version.

Migration là thay đổi **cấu hình trên nhiều thành phần**, không chỉ Redis listener.

### 12.2. Trình tự tham khảo cho standalone

1. **Inventory:** xác định mọi Java client, worker, exporter, backup job, admin CLI và secrets.
2. **PKI:** tạo CA/certificates, SAN đúng endpoint, kiểm tra thời hạn/quyền file.
3. **Staging:** triển khai TLS-only, chạy positive và negative TLS tests với ACL.
4. **Capacity:** benchmark overhead handshake, CPU, throughput, p95/p99 và connection pool.
5. **Production dual-listener có kiểm soát nếu cần:** mở cổng TLS mới bên cạnh plaintext cũ trên mạng giới hạn, không để plaintext mới công khai.
6. **Đổi client:** cấu hình rediss/CA/mTLS, canary một số instance, quan sát lỗi.
7. **Xác nhận tất cả client đã chuyển:** đo connection traffic tại listener plaintext cũ và inventory.
8. **Tắt plaintext:** chuyển **port 0** sau khi đường TLS chứng minh sẵn sàng; kiểm tra lại.
9. **Runbook/rotation:** lưu tài liệu, cảnh báo cert expiry và kiểm thử reconnect.

Không bắt buộc dùng dual-listener ở mọi môi trường. Nếu chính sách yêu cầu không có plaintext ngay từ đầu, chọn **blue/green endpoint**, maintenance window hoặc proxy migration bảo vệ từng đoạn theo mô hình rủi ro.

### 12.3. Rollout thêm replication

Khi có replica:

~~~text
Preflight replica cert/trust/ACL
    -> Primary có TLS listener sẵn
    -> Replica bật tls-replication yes (đúng endpoint)
    -> Verify master_link_status:up
    -> Test writes và replication lag
    -> Tắt plaintext listener nếu không còn cần
~~~

Nếu chuyển cả primary và replica trong cùng một đợt, phải tránh thời điểm **replica dùng TLS nhưng primary chỉ plaintext**, hoặc ngược lại. Có thể dùng hai listener tạm thời hoặc luân chuyển endpoint theo runbook. Sau failover, cần xác nhận role mới vẫn tương thích TLS.

### 12.4. Rollout cho Cluster

Redis Cluster có thêm **cluster bus và nhiều endpoint**:

~~~mermaid
flowchart TD
    A["Inventory 3 primary + replicas + clients"] --> B["CA/cert riêng từng node"]
    B --> C["Test TLS cluster bus / replica / client trên staging"]
    C --> D["Kiểm tra network/announce/SAN trên mọi node"]
    D --> E["Rollout theo runbook tương thích version"]
    E --> F["Client Cluster TLS, topology refresh, canary"]
    F --> G["Kiểm tra 16.384 slot, failover/reshard"]
    G --> H["Loại bỏ đường plaintext có kiểm soát"]
~~~

Đừng tạo tình trạng nửa cụm dùng bus TLS, nửa còn plaintext rồi kỳ vọng gossip/failover tự khắc phục. Với Cluster, chính sách tương thích protocol giữa các node trong migration phụ thuộc version; lập **một quy trình được kiểm chứng trên staging cùng topology**.

### 12.5. Rollback phải có điều kiện và giới hạn bảo mật

Rollback không đơn thuần là “bật lại plaintext”. Cần xác định:

- Tình trạng dữ liệu/replication trước và sau thay đổi.
- Có thể rollback app về version client TLS cũ mà vẫn giữ kết nối được không?
- Cert/CA mới đang được các node khác dùng chưa?
- Việc mở lại cổng plaintext có vi phạm chính sách bảo mật không?
- Khi phục hồi network, application có retry write không idempotent gây duplicate?

Nếu security policy đã cấm plaintext, rollback có thể là **khôi phục certificate/trust đúng** thay vì mở listener không mã hóa. Trước khi sửa một vấn đề liên quan TLS, bảo vệ khả năng truy cập an toàn và nhật ký điều tra thay vì vô hiệu hóa lớp xác thực.

### 12.6. Điều kiện để chấp nhận go-live

| Điều kiện | Evidence |
| --- | --- |
| Java clients đi qua TLS | Phân tích kết nối, positive test, metrics |
| Hostname verification bật | Negative test SAN/CA sai bị từ chối |
| mTLS hoạt động nếu yêu cầu | Client không cert bị từ chối; cert hợp lệ vào được |
| Redis ACL hoạt động | User chỉ có quyền đủ để phục vụ |
| Replica TLS hoạt động | Link up, offset tiến, lag nằm trong ngưỡng |
| Cluster bus TLS hoạt động | tls-cluster đúng mọi node, coverage/failover staging PASS |
| Sentinel/health checker TLS | Các service phụ thuộc hoạt động sau đổi endpoint |
| Port plaintext đóng | Kiểm tra listener/firewall/traffic còn lại |
| Hiệu năng không vượt SLO | Throughput, p95/p99, CPU/handshake, error budget |
| Cert rotation có quy trình | Gia hạn/thử nối lại có kiểm soát |
| Có kế hoạch rollback | Runbook ghi rõ điều kiện kích hoạt và người phê duyệt |

## 13. Gia hạn và thay đổi chứng chỉ: tránh gián đoạn không chủ đích

### 13.1. Certificate expiry là một dependency vận hành

Một hệ Redis có thể đang hoạt động bình thường nhiều tháng rồi đồng loạt mất kết nối khi certificate server/client hoặc intermediate CA hết hạn. Thời hạn cert được kiểm tra **lúc TLS handshake**; một số phiên tồn tại từ trước có thể chưa bị cắt ngay, nhưng khi reconnect/failover/rolling restart, handshake có thể thất bại.

Hãy thiết kế cảnh báo **trước khi hết hạn** với khoảng thời gian đủ để:

- Cấp certificate mới và kiểm tra SAN/EKU/chain.
- Phân phối certificate/trust an toàn tới toàn node và Java clients.
- Thử kết nối mới, reconnect và failover.
- Thu hồi/loại bỏ trust của certificate cũ theo chính sách.
- Xử lý các hệ thống lâu không restart hoặc exporter bị bỏ quên.

### 13.2. Kiểm tra validity và issuer bằng OpenSSL

~~~bash
openssl x509 -in /secure/redis/server.crt \
  -noout -subject -issuer -dates

openssl x509 -in /secure/redis/server.crt \
  -noout -ext subjectAltName

openssl verify \
  -CAfile /secure/redis/ca-chain.crt \
  /secure/redis/server.crt
~~~

Các lệnh đọc certificate **không** cần private key. Vì vậy hệ giám sát expiry nên đọc certificate hoặc metadata công khai, **không thu thập private key** để chỉ kiểm tra ngày hết hạn.

### 13.3. CA rotation thường cần giai đoạn tin cả cũ và mới

Một chiến lược hai giai đoạn:

~~~text
T0: Redis/clients tin CA_OLD
T1: Phân phối trust bundle chứa CA_OLD + CA_NEW
T2: Xác nhận mọi peer đều có thể tin CA_NEW
T3: Thay node/client certificate sang certificate do CA_NEW ký
T4: Kiểm tra reconnect, replication, cluster bus, failover
T5: Loại CA_OLD khi không còn peer phụ thuộc
~~~

Nếu thay mọi node sang CA_NEW **trước** khi client/truststore biết CA_NEW, dịch vụ có thể gián đoạn. Nếu bỏ CA_OLD quá sớm trong Redis Cluster, node chưa được rotate có thể không tham gia bus/replication.

Một CA dùng chung cho mọi service có phạm vi ảnh hưởng lớn khi bị lộ. Cân nhắc CA/trust boundary riêng cho Redis clusters và quản lý rotation theo failure domains.

### 13.4. Key rotation và certificate reload

Không giả định Redis, proxy, Java client hoặc Lettuce phiên bản bất kỳ **tự đọc lại mọi file certificate khi file bị thay**. Những khả năng reload/reconfigure tại runtime phụ thuộc version và lớp termination.

Runbook cần quy định:

1. Mỗi thành phần nạp certificate mới **bằng cơ chế nào**: reload TLS config được hỗ trợ, rolling restart hay reconnect.
2. Thứ tự giữa CA bundle, server cert, client cert và replication/Cluster nodes.
3. Test handshake mới đến từng node, không chỉ dùng connection đang tồn tại.
4. Cách kiểm tra key/cert match, SAN, EKU và error logs.
5. Rollback certificate nếu có lỗi mà không mở plaintext bất hợp lý.

Với Cluster, mỗi rolling restart làm thay đổi trạng thái node/replication; phải bảo đảm quorum/failover capacity và thời gian phục hồi trong các giới hạn hoạt động.

### 13.5. Kiểm soát secret và audit

| Loại dữ liệu | Được phép lưu ở đâu? | Điều cần tránh |
| --- | --- | --- |
| CA public certificate | Truststore, config management theo phân quyền | Nhầm CA kiểm thử thành trusted production CA |
| Server certificate public | Node TLS config/cert chain | SAN không đúng advertised endpoint |
| Server private key | Secret store/volume với quyền tối thiểu | Commit Git, log, copy cho mọi node |
| Client private key | Secret store của workload/cert manager | Đóng gói vào JAR/container image |
| Redis ACL password | Secret manager/credential provider | Lộ trong URI logs, stacktrace hoặc shell history |
| Certificate rotation log | Audit log giới hạn truy cập | Lưu plaintext private keys trong log |

Một certificate hợp lệ nhưng private key bị lộ vẫn cần thu hồi/rotation; TLS không cứu được trước việc attacker nắm được identity key của một peer hợp lệ.

## 14. Hiệu năng: TLS có chi phí nhưng cần đo đúng nguyên nhân

### 14.1. Chi phí theo từng giai đoạn

TLS tạo thêm các bước và công việc:

~~~text
TCP connect
    -> TLS handshake: certificate/key exchange, validation
    -> Redis AUTH/ACL (nếu dùng)
    -> Redis commands over encrypted records
    -> Redis processing + replication/persistence
~~~

Chi phí gồm:

- **Handshake CPU/RTT** cho kết nối mới/reconnect.
- **Mã hóa/giải mã và integrity check** cho byte trao đổi.
- **Certificate verification** (chain/SAN/EKU) lúc thiết lập phiên.
- Buffering và kích thước TLS records có thể ảnh hưởng traffic pattern.
- TLS trên **replication** và **cluster bus** cũng thêm CPU/network overhead, không chỉ client traffic.

Đánh đổi phụ thuộc TLS version, cipher, OpenSSL/JDK provider, CPU hỗ trợ phần cứng, payload size, throughput, pipeline, connection reuse và môi trường triển khai.

### 14.2. Redis I/O threading và TLS có khác biệt theo version

Trong các bản Redis cũ, I/O threading với TLS có những giới hạn implementation. Tài liệu Redis Open Source mới cho biết từ **Redis 8.0** đã có hỗ trợ I/O threading với TLS. Do đó, không sao chép nhận định cũ **“TLS không bao giờ hỗ trợ I/O threads”** làm đặc tính bất biến của Redis.

Khi benchmark cần ghi rõ:

~~~text
Redis server version/build + TLS library
CPU và khả năng crypto acceleration
TLS protocol/cipher
I/O threads config
Connection count / churn rate
Command distribution (GET/SET/HGET/XADD...)
Payload sizes / pipelining
Persistence + replication + Cluster topology
~~~

Đừng so sánh Redis TLS 8.x chạy trên CPU mới với Redis plaintext 6.x trên VM cũ rồi quy chênh lệch ops/s hoàn toàn cho TLS.

### 14.3. Kết nối tái sử dụng giúp giảm handshake churn

Với Java/Lettuce, thường tái sử dụng **RedisClient** và các connections đã được thiết kế để multiplex theo semantics client, không tạo RedisClient/TLS socket mới cho mỗi HTTP request.

~~~text
Sai hướng:
HTTP request -> tạo RedisClient -> TLS handshake -> GET -> đóng

Hướng tốt hơn:
Service lifecycle -> tạo RedisClient/RedisClusterClient
                 -> mở kết nối/keep alive phù hợp
HTTP requests    -> dùng connection có sẵn theo chính sách
~~~

Tái sử dụng kết nối giúp tránh nhiều handshake, nhưng không được dùng chung một connection đang ở trạng thái **MULTI/EXEC, blocking commands hoặc subscription** giữa các request không liên quan mà không có isolation.

### 14.4. Đo latency đúng tầng

| Metric | Vì sao cần |
| --- | --- |
| TCP connect p95/p99 | Biết network/connection establishment chậm |
| TLS handshake p95/p99 | Phân biệt handshake với command latency |
| Certificate verification failures | Lỗi CA/SAN/expiry thường không hiện trong SLOWLOG |
| Redis command p50/p95/p99 | Đánh giá latency application thấy sau kết nối |
| Connection pool wait/inflight | Nhiều reconnect có thể làm pool cạn |
| Redis CPU / system CPU | Crypto overhead và công việc Redis |
| Network bytes/s | TLS record overhead và replication traffic |
| Replica lag/full sync | TLS replication có đủ throughput? |
| Cluster MOVED/ASK, reconnects | Topology change tạo thêm handshake không? |
| AOF/RDB/fsync latency | Đừng nhầm disk bottleneck với TLS |

Redis **SLOWLOG** chủ yếu phản ánh thời gian xử lý command phía Redis, **không tính toàn bộ TLS handshake, network RTT hoặc pool wait**. Nếu Java thấy 300 ms nhưng SLOWLOG không có slow command, cần xem connection/cert verification, network, queue và retries.

### 14.5. Benchmark hai lần với cùng workload

Một thử nghiệm minh bạch:

1. Dùng hai instance lab cùng version/config/dataset, một TLS, một plaintext **chỉ trong mạng thử nghiệm được kiểm soát**.
2. Cùng số connections, command mix, payload, pipelining và thời lượng đo.
3. Đo cold connection và warm connection riêng.
4. Chạy có/không mTLS, nhưng **không đưa cấu hình bỏ xác thực vào production**.
5. Test thêm replication và Cluster topology nếu hệ thật sử dụng chúng.
6. Quan sát throughput, p95/p99, CPU, memory, SSL handshake error, replication lag.
7. Tăng load từ từ để tìm ngưỡng bão hòa; không chạy benchmark phá hủy trên node dữ liệu thật.

Không công bố một “TLS làm Redis chậm đúng X%” chung cho mọi trường hợp. Tỷ lệ này phụ thuộc rất mạnh vào kích thước value và cách client tái sử dụng connections.

### 14.6. Không hạ bảo mật để lấy vài phần trăm throughput theo phỏng đoán

Khi latency tăng sau bật TLS:

- Xác minh đúng **connection pooling/reuse** trước.
- Phân tích handshake hay encrypt/decrypt chiếm CPU.
- Kiểm tra buffer/replica full sync, network MTU và GC JVM.
- Dùng TLS versions/ciphers được tổ chức phê duyệt, cân nhắc phần cứng crypto.
- Đánh giá khả năng scale-out, batching/pipeline, nâng cấp Redis version.

Không coi **tắt hostname verification**, **tls-auth-clients no** hoặc **mở lại port plaintext** là tối ưu performance mặc định.

## 15. Chẩn đoán lỗi TLS, replication và Cluster

### 15.1. Bảng lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Kiểm tra/hướng xử lý |
| --- | --- | --- |
| **unknown configuration directive tls-port** | Redis server binary/version không có TLS support | INFO server/build, image/tag, build flags |
| **SSL routines: wrong version number** | Plaintext client vào TLS port hoặc TLS client vào plaintext | Kiểm tra port và redis:// vs rediss:// |
| **connection reset / EOF lúc handshake** | Server đóng kết nối do TLS mismatch, mTLS thiếu cert hoặc proxy lỗi | Redis logs, openssl s_client, client TLS settings |
| **unable to get local issuer certificate** | CA/trust chain không đầy đủ | Kiểm tra CA bundle, intermediate chain |
| **PKIX path building failed** trong Java | JVM không tin CA server | SslOptions/truststore đúng và chain đủ |
| **No subject alternative names** hoặc hostname mismatch | Certificate SAN không khớp tên Java kết nối | Cấp lại cert hoặc sửa endpoint DNS |
| **certificate has expired** | Server/client/intermediate cert hết hạn | Kiểm tra dates, rotate đúng thứ tự |
| **bad certificate / certificate required** | mTLS yêu cầu client cert hoặc cert không hợp lệ | Kiểm tra tls-auth-clients, client cert/key/EKU |
| **key values mismatch / cannot load private key** | Cert/key không cùng cặp, key format/permission sai | Kiểm tra key pair, file permissions, OpenSSL |
| TLS thành công nhưng **NOAUTH/WRONGPASS** | ACL auth chưa hợp lệ | Xác nhận username/password/credential provider |
| TLS thành công nhưng **NOPERM** | ACL thiếu quyền lệnh/key | Sửa policy quyền tối thiểu, không tắt TLS |
| **master_link_status:down** sau bật TLS | Replica thiếu tls-replication hoặc trust/ACL sai | Kiểm tra replica config và logs hai đầu |
| Cluster nodes không join/gossip | tls-cluster không đồng nhất, trust peer lỗi, bus firewall | Kiểm tra bus port, PKI node-to-node, config |
| Redis CLI seed PING được nhưng GET khác slot lỗi | Node đích không reach được hoặc cert SAN sai | Kiểm tra CLUSTER SHARDS/SLOTS, MOVED/ASK |
| Sau failover Java không kết nối primary mới | Client topology/ACL/TLS identity của node mới sai | Warm-up/refresh topology, kiểm tra SAN/trust |
| Sentinel không thấy primary | Sentinel chưa dùng đúng TLS/ACL | Kiểm tra tls-replication, listener và failover drill |
| p99 tăng mạnh, SLOWLOG không có lệnh chậm | TLS handshake/churn, pool wait hoặc network | Đo handshake, reconnect, GC, connection reuse |
| TLS port được mở nhưng plaintext vẫn hoạt động | **port** chưa bằng 0 hoặc proxy còn endpoint plaintext | Kiểm tra listeners và network policies |

### 15.2. Quy trình điều tra theo lớp

~~~mermaid
flowchart TD
    A["Java/redis-cli kết nối lỗi"] --> B{"TCP tới đúng host/port?"}
    B -- "Không" --> C["DNS, firewall, listener, advertised port"]
    B -- "Có" --> D{"TLS handshake thành công?"}
    D -- "Không" --> E["TLS mode, CA, SAN, EKU, client cert, expiry"]
    D -- "Có" --> F{"AUTH/ACL hợp lệ?"}
    F -- "Không" --> G["User/secret/key/channel permissions"]
    F -- "Có" --> H{"Route/topology đúng?"}
    H -- "Không" --> I["MOVED/ASK, Cluster/Sentinel, cert từng node"]
    H -- "Có" --> J["Latency/replication/persistence, nghiệp vụ"]
~~~

Thứ tự này giúp không chữa lỗi tầng trên bằng cách vô hiệu hóa bảo vệ tầng dưới. **TLS handshake thành công** không thay nghĩa của Redis AUTH/ACL; **AUTH thành công** không bảo đảm route đúng key slot.

### 15.3. Quan sát TLS mà không làm lộ secret

Các tín hiệu nên có:

- Redis log về TLS handshake failure **theo node** và theo thời điểm.
- JVM/Lettuce exception class và **nguyên nhân**, nhưng không log Redis password/cert private key.
- Certificate expiry theo từng node/issuer/SAN.
- Connection attempts, active connections, reconnects, handshake time.
- INFO replication, CLUSTER INFO/SHARDS, failover count, replica lag.
- TCP/TLS errors từ proxy/service mesh nếu có.
- Số client còn dùng plaintext listener trong giai đoạn migration.

Không lưu raw RESP commands chứa token/session vào log debug nếu không có chính sách bảo vệ dữ liệu. Một lệnh GET qua TLS vẫn có thể lộ dữ liệu trong **application logs** nếu log value không kiểm soát.

### 15.4. Chẩn đoán CA/SAN bằng hai công cụ

~~~bash
# Certificate file: chỉ kiểm tra public metadata.
openssl x509 -in /secure/server.crt \
  -noout -subject -issuer -dates -ext subjectAltName

# Endpoint TLS: chỉ chạy trên endpoint thuộc quyền quản trị.
openssl s_client -connect redis.internal.example:6379 \
  -servername redis.internal.example \
  -verify_hostname redis.internal.example \
  -CAfile /secure/ca-chain.crt \
  -verify_return_error
~~~

Nếu server yêu cầu mTLS, thêm client **-cert và -key** hợp lệ. Nếu openssl s_client có verify error, **không** giải quyết bằng cách bỏ **-verify_return_error** và tuyên bố kết nối an toàn.

Với Redis Cluster, phải lặp kiểm tra trên các node tương ứng với tất cả địa chỉ mà client thực sự dùng, không chỉ seed node.

### 15.5. Không mặc định GET nil là key vắng mặt khi có lỗi TLS

Một số service có code:

~~~java
try {
    return redis.get(key);
} catch (Exception error) {
    return null; // Sai khi null nghĩa là "không có dữ liệu"!
}
~~~

Nếu lỗi thật là TLS handshake failure hoặc MOVED redirect không xử lý được, code trên biến **sự cố kết nối** thành **cache miss** hoặc “user không tồn tại”. Điều này có thể gây sai ở authorization, quota, tồn kho và idempotency.

Hãy phân biệt kết quả Redis thật sự **nil** với các trạng thái **UNAVAILABLE/TLS_ERROR/AUTH_ERROR/TIMEOUT**. Với cache-aside có nguồn dữ liệu khác, fallback phải dựa trên hợp đồng rõ ràng, có rate limit/circuit breaker để tránh stampede khi Redis mất kết nối hàng loạt.

## 16. Checklist kiến trúc, những nhầm lẫn cần tránh và bài tập thiết kế

### 16.1. Checklist bảo mật trước khi vận hành

| Câu hỏi | Bằng chứng cần có |
| --- | --- |
| Redis server binary có TLS không? | Redis version/build, startup logs, config hợp lệ |
| Mọi endpoint client đã TLS chưa? | tls-port, cấu hình rediss, quan sát kết nối |
| Plaintext listener đã tắt khi cần chưa? | **port 0**, network/firewall/proxy test |
| Redis có đúng server certificate không? | Issuer, CA chain, SAN, thời hạn, EKU |
| Client có verify CA/hostname không? | Negative test CA/SAN sai bị reject |
| mTLS được yêu cầu ở đâu? | **tls-auth-clients**, test thiếu client cert |
| Java cert/key phù hợp chưa? | PEM PKCS#8 hoặc keystore, permissions, SslOptions |
| Secret có an toàn không? | Không commit/log; rotate qua Secret Manager |
| Redis ACL có quyền tối thiểu không? | Lệnh/key/channel permissions theo workload |
| Replica dùng TLS chưa? | **tls-replication yes**, master link up |
| Role change/failover có tiếp tục TLS? | Staging drill, cert/trust ở node mới |
| Cluster bus dùng TLS chưa? | **tls-cluster yes** trên mọi node, bus test |
| Cluster advertised addresses hợp SAN? | CLUSTER SHARDS/NODES + TLS connect tới mọi node |
| Sentinel đã được nâng cấp chưa? | Kết nối primary/Sentinel và failover drill |
| Exporter, backup job, admin CLI còn plaintext? | Inventory và test từng client |
| Có deadline/timing cho certificate rotation? | Alert expiry, runbook/rollback |
| TLS benchmark đạt SLO không? | p95/p99, CPU, handshake/reconnect, replica lag |
| Không còn endpoint plaintext vô tình? | Scanner/port inventory trong phạm vi được phép |
| Persistence/backup đủ theo RPO/RTO? | BGSAVE/AOF, restore test riêng, không nhầm TLS |
| Đã phân biệt lỗi TLS với ACL và app? | Error taxonomy, logs/alerts, negative tests |

### 16.2. Những nhận định sai phổ biến

| Nhận định sai | Cách hiểu đúng |
| --- | --- |
| “Redis chỉ có một đường truyền TCP.” | Còn replication, cluster bus, Sentinel và tooling. |
| “Bật tls-port là mọi đường đều TLS.” | Replica cần **tls-replication**, Cluster cần **tls-cluster**. |
| “TLS có nghĩa mọi dữ liệu ở Redis đã mã hóa at rest.” | TLS bảo vệ **in transit**, không tự mã hóa RDB/AOF/RAM. |
| “Redis trả PONG qua TLS thì replica cũng TLS.” | PONG chỉ kiểm chứng đúng connection được gọi. |
| “mTLS và Redis ACL là cùng một việc.” | mTLS xác thực peer ở TLS; ACL phân quyền Redis commands/keys. |
| “Bật tls-auth-clients no tắt TLS.” | Nó bỏ yêu cầu client cert, TLS encryption vẫn có nếu TLS listener. |
| “Client có password đúng không cần TLS.” | AUTH trên plaintext có thể bị nghe lén; password không thay mã hóa. |
| “Chứng chỉ được CA ký thì tên server chắc đúng.” | Còn phải kiểm tra **SAN/hostname**. |
| “Dùng rediss:// là khỏi cần truststore/CA.” | Với CA nội bộ Java vẫn cần trust đúng. |
| “verifyPeer=false chỉ là tối ưu tốc độ.” | Nó làm mất lớp xác minh danh tính server, nguy cơ MITM. |
| “Java TLS tới proxy bảo vệ cả backend.” | Nếu proxy→Redis plaintext thì chặng đó vẫn plaintext. |
| “tls-cluster yes cũng thay tls-replication yes.” | Hai tham số phục vụ hai luồng khác nhau. |
| “Cluster bus luôn được bảo vệ nếu firewall mở đúng.” | Firewall hạn chế nguồn, TLS/peer-auth bảo vệ traffic/identity. |
| “Một node Cluster có cert đúng thì mọi node đúng.” | Redirect có thể đến node có CA/SAN sai. |
| “Một Redis Cluster endpoint được test thì toàn bộ slot an toàn.” | Cần test tất cả owners/replicas và failover/reshard. |
| “Nâng cấp TLS không làm latency tăng.” | Handshake và crypto có chi phí cần đo. |
| “SLOWLOG trống nghĩa là TLS latency không tồn tại.” | TLS/network/pool wait không được phản ánh đầy đủ trong SLOWLOG. |
| “Đổi file cert sẽ cập nhật tất cả kết nối ngay.” | Reload/reconnect tùy implementation và phiên bản. |
| “Mất TLS thì GET có thể trả null như cache miss.” | Lỗi kết nối khác với Redis trả nil. |
| “WAIT/WAITAOF làm replication được mã hóa.” | Chúng xác nhận tiến độ/độ bền, không mã hóa dữ liệu trên mạng. |
| “Bật TLS là giải quyết xóa nhầm hoặc mất điện.” | Cần backup, persistence, idempotency và DR riêng. |

### 16.3. Bài tập tình huống: chuyển cụm Redis của hệ thương mại điện tử

Một nền tảng Java có:

~~~text
Redis Cluster:       3 primary + 3 replica
Client:              Java Lettuce, redis-cli, metrics exporter
Mạng hiện tại:       application->Redis dùng plaintext
Replication:         đang bất đồng bộ, chưa kiểm tra TLS
Cluster bus:         dùng network nội bộ nhưng chưa kiểm tra mã hóa
Key chứa:            giỏ hàng, session, cache sản phẩm
TLS policy mới:      mã hóa tất cả kết nối, mTLS cho node-to-node
SLO:                 p99 GET < 10 ms; failover tối đa 30 giây (mục tiêu)
~~~

Hãy lập một thiết kế nêu:

1. Các **luồng traffic** phải mã hóa và tham số Redis tương ứng.
2. Danh sách certificate/server identity và SAN cho từng node, CA được tin.
3. Cách cấp client identity cho Java và redis-cli, kiểm soát **ACL** riêng.
4. Kế hoạch migration với dual-listener hoặc blue/green, bảo đảm không bỏ sót exporter.
5. Thứ tự cấu hình **tls-replication** và **tls-cluster**, cách thử cluster bus trước production.
6. Cách Java Cluster client quản lý **rediss, certificate verification, topology refresh và MOVED/ASK**.
7. Kịch bản failover của primary A và việc replica A1 trở thành primary mới.
8. Phương án khi certificate của node B hết hạn trong lúc reshard, không fallback thành plaintext.
9. Bộ metric xác nhận **security** và **performance SLO**.
10. Kế hoạch rotation CA/cert với rollback không làm mở lại endpoint plaintext ngoài phạm vi cho phép.

**Tiêu chí hoàn thành:** sau thay đổi, những clients không tin CA hoặc không có identity theo chính sách phải bị từ chối; ứng dụng hợp lệ dùng TLS tới mọi node; replication/cluster bus và failover vẫn hoạt động; không có plaintext listener ngoài phạm vi được chấp thuận; p99/CPU/reconnect đáp ứng ngân sách đã được đo.

### 16.4. Bài tập điều tra lỗi

Giả sử Java báo:

~~~text
Redis seed node A: PING OK qua TLS
GET user:42:session: SSLHandshakeException
Redis Cluster MOVED tới node B
Node B certificate SAN chỉ có localhost
Java đang kết nối node B qua redis-node-b.internal
~~~

Hãy trả lời:

- Vì sao PING seed A không chứng minh toàn Cluster an toàn?
- Tại sao lỗi xảy ra sau MOVED chứ không xảy ra lúc kết nối đầu tiên?
- Sửa **SAN** hay tắt **verifyPeer**? Vì sao?
- Kiểm tra CLUSTER SHARDS/SLOTS và announce endpoints như thế nào?
- Sau khi cấp certificate mới cho B, cần kiểm tra reconnect/CA rotation/ACL gì?

**Hướng giải hợp lý:** xử lý **SAN/identity trên node B** và cấu hình endpoint, giữ peer verification; thử kết nối TLS tới từng node mà app có thể đến, kiểm tra cả replica sau failover. Không ép lỗi TLS thành cache miss.

## 17. Câu hỏi tự kiểm tra, gợi ý trả lời và tài liệu tham khảo

### 17.1. Câu hỏi tự kiểm tra

1. Redis Open Source bắt đầu hỗ trợ TLS từ phiên bản nào và có điều kiện build gì?
2. **port 0** khác **tls-port 6379** ra sao?
3. Ba loại đường truyền quan trọng nhất cần mã hóa trong Redis standalone có replica và Redis Cluster là gì?
4. Vì sao chỉ bật tls-port không bảo đảm replication link đã được mã hóa?
5. Tham số nào khiến replica chủ động kết nối TLS tới primary?
6. Tham số nào bật TLS cho Redis Cluster bus?
7. TLS và Redis ACL giải quyết những bài toán khác nhau ra sao?
8. **mTLS** khác **TLS server-auth** ở điểm nào?
9. **tls-auth-clients no** có biến TLS listener thành plaintext không?
10. Trong Java, **redis://** và **rediss://** khác gì?
11. Vì sao Java cần CA/truststore khi Redis dùng CA nội bộ?
12. Vì sao certificate hợp lệ về issuer nhưng vẫn có thể bị Java từ chối?
13. Khi Java theo MOVED từ Redis node A đến B, vì sao cert B cần đúng SAN?
14. Redis TLS có tự mã hóa RDB và AOF trên disk không?
15. Một replica trả master_link_status:up có chứng minh dữ liệu đã fsync trên replica không?
16. Để test mTLS, kịch bản âm tính nào nên được thực hiện trên lab?
17. Vì sao không dùng **--insecure/verifyPeer=false** làm giải pháp production?
18. Trong TLS rotation, vì sao đôi khi cần tin **CA cũ và CA mới** đồng thời?
19. Vì sao Redis Cluster có thể lỗi khi tls-cluster được triển khai không nhất quán?
20. Khi tăng handshake failures nhưng SLOWLOG trống, nên đo những gì?
21. Vì sao Redis Cluster có thể kết nối seed được nhưng không đọc được key ở slot khác?
22. Một Java connection dùng TLS tới proxy, sau đó proxy dùng plaintext tới Redis: có được gọi là mã hóa end-to-end không?
23. Vì sao không đổi certificate mà không thử reconnect?
24. Một application dùng ACL password và mTLS còn cần firewall không?
25. Vì sao TLS, replication, persistence và backup không thể dùng thay thế lẫn nhau?

### 17.2. Gợi ý trả lời ngắn

1. **Redis 6.0**, binary Redis Open Source cần được build có TLS support như **BUILD_TLS=yes**.
2. **port 0** tắt plaintext listener; **tls-port 6379** mở TLS listener ở port 6379.
3. Client traffic, replication links và Cluster node-to-node bus.
4. Replica phải được cấu hình tạo kết nối TLS và đúng port/CA/identity.
5. **tls-replication yes**.
6. **tls-cluster yes**.
7. TLS bảo vệ đường truyền/peer; ACL quyết định quyền lệnh và key/channel.
8. mTLS yêu cầu hai phía trình/xác minh certificate theo chính sách, server-auth chỉ yêu cầu client xác minh server.
9. Không; vẫn là TLS listener, chỉ không bắt buộc client certificate.
10. **redis://** thường plaintext, **rediss://** kích hoạt TLS.
11. Java truststore mặc định có thể không chứa CA nội bộ.
12. SAN hostname/IP không khớp, cert hết hạn, EKU sai hoặc chain không đầy đủ.
13. Java mở TLS connection mới tới B, xác minh đúng identity của B.
14. Không; TLS là in-transit security, mã hóa at-rest cần cơ chế riêng.
15. Không; đó là chỉ báo link replication, fsync là ngữ nghĩa khác.
16. Client thiếu certificate hoặc dùng CA/SAN sai phải bị handshake từ chối.
17. Vì bỏ xác minh server, tạo nguy cơ kết nối nhầm/giả mạo peer.
18. Các node/clients chưa đổi cert đồng thời, cần giai đoạn chồng lấp trust.
19. Các peer Cluster có thể không handshake/gossip, ảnh hưởng slot/failover.
20. TLS handshake latency, connect/reconnect, pool wait, CPU, cert verify failures, network.
21. Redirect tới node khác có cert/port/firewall không hợp lệ hoặc client thiếu Cluster routing.
22. Không, chặng proxy→Redis là plaintext nếu không mã hóa riêng.
23. Phiên đang sống có thể chưa dùng cert mới; handshake mới có thể fail.
24. Có; network isolation là lớp bảo vệ bổ sung.
25. TLS bảo vệ transit; replication sao chép state; persistence ghi disk; backup giữ bản phục hồi độc lập.

### 17.3. Tài liệu tham khảo chính thức

Những trang dưới đây nên được đọc theo **đúng phiên bản Redis/Java client đang triển khai**:

- [Redis TLS — client, replica, Cluster bus và tham số cấu hình](https://redis.io/docs/latest/operate/oss_and_stack/management/security/encryption/)
- [Redis security — ACL, network security và TLS](https://redis.io/docs/latest/management/security/)
- [Redis TLS implementation / server-to-server / cluster bus security](https://github.com/redis/redis/blob/unstable/TLS.md)
- [Redis connection URLs — redis:// và rediss://](https://redis.io/docs/latest/develop/clients/connection-urls/)
- [Redis Lettuce — kết nối TLS/Cluster](https://redis.io/docs/latest/develop/clients/lettuce/connect/)
- [Lettuce SslOptions — certificate, keystore, truststore](https://redis.github.io/lettuce/advanced-usage/client-options/)
- [Redis Jedis — kết nối TLS và chứng chỉ Java](https://redis.io/docs/latest/develop/clients/jedis/connect/)

### 17.4. Tóm tắt quyết định kiến trúc

| Mục tiêu | Hướng giải quyết |
| --- | --- |
| Bảo vệ RESP commands của Java client | TLS listener **tls-port**, rediss, CA/hostname verify |
| Bảo vệ việc replica lấy dữ liệu từ primary | **tls-replication yes**, chứng chỉ/trust phù hợp |
| Bảo vệ gossip/failover Redis Cluster | **tls-cluster yes** và PKI node-to-node |
| Chỉ cho phép clients có certificate | **tls-auth-clients yes**, client identity và CA |
| Chỉ cho phép user Redis chạy một số lệnh | **ACL**, không chỉ dựa vào mTLS |
| Bảo vệ dữ liệu trên disk | Cơ chế at-rest encryption/RDB/AOF/backup riêng |
| Không gián đoạn khi cert hết hạn | Expiry alerts, rotation, overlapping CA trust, reconnect test |
| Giảm overhead TLS | Connection reuse, benchmark, capacity tuning; không tắt verify |
| Phục hồi sau lỗi node/xóa nhầm | Replication, persistence, backup/DR và idempotency phù hợp |

**Kết luận:** Để bảo vệ Redis toàn diện trên đường truyền, cần xem **TLS cho máy khách, TLS cho replication và TLS cho Redis Cluster bus là ba phạm vi cấu hình riêng**. Client dùng rediss hoặc --tls với CA/SAN được xác minh; replica cần tls-replication; các node Cluster cần tls-cluster. **mTLS giúp xác thực peer nhưng không thay Redis ACL**, và TLS không thay mã hóa dữ liệu at-rest, backup hay tính bền qua failover. Trước production, hãy thử cả kết nối hợp lệ và kết nối bị từ chối, kiểm tra tất cả node/redirect, đo handshake và p99, thử rotation/failover rồi mới đóng các listener plaintext theo runbook được phê duyệt.
