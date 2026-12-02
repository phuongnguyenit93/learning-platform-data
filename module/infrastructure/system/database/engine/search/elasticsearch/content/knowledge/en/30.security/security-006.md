# Giới hạn mạng, proxy và bảo vệ endpoint quản trị

Bảo vệ Elasticsearch bắt đầu từ việc giới hạn ai có thể mở kết nối tới node, sau đó kiểm soát họ được gọi REST API nào. HTTP interface phục vụ REST API cho ứng dụng và công cụ vận hành; transport interface dùng giao tiếp nhị phân giữa các node trong cluster. Hai interface này có mục đích, giao thức và nhóm client khác nhau. Chỉ mở đúng đường mạng cần thiết, mã hóa kết nối, xác thực caller và cấp quyền tối thiểu cho từng vai trò.

Bài học thuộc chương **Bảo mật** của module **DATABASE_ENGINE_SEARCH_ELASTICSEARCH**. Nội dung hướng dẫn phân tách mạng HTTP/transport, cấu hình bind và publish address, firewall/security group, TLS cho client và node-to-node, đặt reverse proxy/load balancer/ingress, tránh client sniffing đi vòng proxy, giới hạn quyền trên REST API quản trị và kiểm tra truy cập từ các vùng mạng khác nhau.

Elasticsearch không có một cổng REST riêng chỉ dành cho quản trị. API tìm kiếm, index, cluster settings, node information, security, snapshot và các API quản trị khác cùng đi qua HTTP interface. Vì vậy, phải phối hợp network policy, proxy routing và role-based access control (RBAC). Proxy có thể giảm bề mặt tiếp xúc, nhưng quyền Elasticsearch vẫn là lớp quyết định caller có được phép thực hiện thao tác hay không.

## 1. Mục tiêu và threat model

Một cluster có thể bị lộ qua nhiều đường:

- HTTP port được mở ra Internet hoặc mạng người dùng không tin cậy.
- Transport port được mở rộng hơn phạm vi node cần giao tiếp.
- Reverse proxy chuyển tiếp mọi REST API cho ứng dụng mà không phân quyền.
- Client có thể bỏ qua proxy bằng cách truy cập trực tiếp địa chỉ node.
- Node quảng bá publish address nội bộ hoặc không thể truy cập được từ client.
- TLS bị tắt, certificate không được xác minh hoặc credential bị gửi qua kết nối không mã hóa.
- Ứng dụng dùng tài khoản `elastic` hoặc role có quyền quản trị cluster.
- Endpoint quản trị được bảo vệ bằng URL allowlist nhưng không có RBAC ở Elasticsearch.
- Load balancer retry write request không an toàn hoặc cache response có dữ liệu nhạy cảm.

Mô hình bảo vệ cần trả lời bốn câu hỏi:

1. **Ai được kết nối?** Firewall, security group, private network, VPN, ingress và IP filtering.
2. **Kết nối tới interface nào?** HTTP REST hay transport nội bộ.
3. **Kết nối có được xác thực và mã hóa không?** TLS, mTLS, username/password, API key hoặc identity provider.
4. **Caller được làm gì sau khi kết nối?** Cluster privileges, index privileges và quyền trên từng data stream/index.

Không xem việc “không có URL công khai” là đủ an toàn. Một dịch vụ chỉ truy cập được trong private network vẫn cần authentication, TLS và quyền tối thiểu vì nhiều workload nội bộ có thể bị xâm nhập.

## 2. Kiến trúc mạng cần hướng tới

Một mô hình self-managed phổ biến có ba vùng:

~~~mermaid
flowchart TB
    subgraph TRUSTED_CLIENTS["Client networks"]
      APP["Application services"]
      KIB["Kibana / operators"]
      ING["Ingest agents"]
    end
    subgraph EDGE["Edge / access zone"]
      LB["Firewall + reverse proxy / load balancer"]
      VPN["VPN / bastion for administrators"]
    end
    subgraph ES_HTTP["Elasticsearch HTTP subnet"]
      ES1["Node 1 HTTP :9200"]
      ES2["Node 2 HTTP :9200"]
    end
    subgraph ES_TRANSPORT["Elasticsearch transport subnet"]
      T1["Node 1 transport :9300"]
      T2["Node 2 transport :9300"]
    end
    APP --> LB
    KIB --> LB
    ING --> LB
    VPN --> LB
    LB --> ES1
    LB --> ES2
    ES1 <--> T1
    ES2 <--> T2
    T1 <--> T2
~~~

Các nguyên tắc:

- Ứng dụng và công cụ truy cập REST API qua HTTP interface, thường thông qua private endpoint hoặc reverse proxy.
- Chỉ các Elasticsearch nodes và hệ thống remote-cluster đã được cấu hình mới cần đường tới transport interface.
- Admin truy cập từ VPN/bastion hoặc mạng quản trị riêng.
- Không route Internet trực tiếp tới Elasticsearch nodes.
- Nếu ứng dụng được phép truy cập trực tiếp HTTP node trong private network, vẫn áp dụng TLS, authentication và RBAC.
- Không dùng một network rule rộng cho cả HTTP và transport chỉ vì chúng cùng nằm trên một máy.

Có thể đặt reverse proxy ở edge zone và một internal load balancer phía trước các HTTP nodes. Với cluster nhỏ, proxy có thể chuyển tiếp trực tiếp tới các node; với cluster lớn, cân nhắc health checks, connection reuse và phân phối tải.

## 3. Phân biệt HTTP interface và transport interface

Mỗi Elasticsearch node có hai interface mạng chính:

| Interface | Giao thức | Cổng mặc định thường gặp | Dùng cho |
| --- | --- | ---: | --- |
| HTTP | HTTP/HTTPS | 9200 | REST API từ application, Kibana, Logstash, Elastic Agent và công cụ vận hành |
| Transport | TCP với giao thức nhị phân Elasticsearch | 9300 | Giao tiếp giữa nodes trong cluster |
| Remote cluster client | Theo cấu hình connection mode | Có thể dùng 9443 ở chế độ tương ứng | Kết nối remote cluster khi tính năng được cấu hình |

HTTP interface và transport interface không thể thay thế cho nhau. Reverse proxy HTTP không phải proxy transport protocol. Không chuyển tiếp cổng 9300 qua một HTTP reverse proxy thông thường.

Các cổng mặc định là điểm khởi đầu, không phải lý do để mở firewall rộng. Elasticsearch có thể dùng port range theo cấu hình; trong production nên ghi rõ port và nguồn được phép truy cập. Với master-eligible nodes, cấu hình transport.port thành một port đơn nhất theo hướng dẫn triển khai.

### 3.1. Luồng mạng nên cho phép

| Nguồn | Đích | Cổng | Chính sách |
| --- | --- | ---: | --- |
| Application subnet | Reverse proxy/API endpoint | 443/TCP | Allow theo nguồn ứng dụng |
| Kibana/ingest subnet | HTTP endpoint | 443 hoặc 9200/TCP | Chỉ allow nguồn cần thiết |
| Reverse proxy | Elasticsearch HTTP nodes | 9200/TCP | Allow trong private subnet |
| Elasticsearch node | Elasticsearch node | 9300/TCP | Allow giữa các node thuộc cluster |
| Admin VPN/bastion | Admin proxy hoặc HTTP endpoint | 443/9200/TCP | Allow cho nhóm quản trị |
| Internet không tin cậy | Elasticsearch nodes | 9200/9300/TCP | Deny |
| Application subnet | Elasticsearch transport | 9300/TCP | Deny nếu ứng dụng không dùng transport protocol |

Nếu dùng remote clusters, chỉ mở đường mạng theo connection mode đã chọn và các publish addresses thực tế. Không mở transport hoặc remote-cluster port cho toàn bộ client subnet.

### 3.2. Vì sao không mở transport port cho ứng dụng?

Transport interface dùng giao thức nội bộ và có quyền năng nhạy cảm trong kiến trúc cluster. Kết nối transport có thể tham gia giao tiếp shard, cluster coordination và các thao tác nội bộ. Một thực thể không tin cậy có khả năng kết nối hoặc can thiệp transport traffic có thể gây ảnh hưởng nghiêm trọng đến dữ liệu và cluster.

Các ứng dụng hiện đại nên sử dụng Elasticsearch REST API qua HTTP(S). Chỉ mở transport cho các node và use case cluster-to-cluster đã được thiết kế.

## 4. Bind address và publish address

Hai khái niệm này giải quyết hai câu hỏi khác nhau:

- **Bind address**: node lắng nghe kết nối trên địa chỉ mạng nào.
- **Publish address**: node quảng bá địa chỉ mà client hoặc node khác sẽ dùng để kết nối.

Một node có thể bind vào địa chỉ wildcard nhưng publish một địa chỉ cụ thể. Cũng có thể bind và publish các địa chỉ khác nhau khi host có nhiều network interfaces.

### 4.1. Các setting phổ biến

| Setting | Vai trò |
| --- | --- |
| `network.host` | Cấu hình địa chỉ cho cả HTTP và transport trong trường hợp đơn giản |
| `http.host` | Cấu hình địa chỉ HTTP độc lập |
| `transport.host` | Cấu hình địa chỉ transport độc lập |
| `http.bind_host` | Địa chỉ node lắng nghe HTTP |
| `http.publish_host` | Địa chỉ HTTP node quảng bá |
| `transport.bind_host` | Địa chỉ node lắng nghe transport |
| `transport.publish_host` | Địa chỉ transport node quảng bá |
| `http.port` | Port HTTP |
| `transport.port` | Port transport |

`network.host` là cách cấu hình gọn khi cả hai interface có thể dùng cùng một địa chỉ. Nếu HTTP và transport nằm ở các subnet khác nhau, dùng setting riêng cho từng interface.

### 4.2. Ví dụ node có hai network interfaces

Ví dụ node có HTTP IP `10.20.10.11` và transport IP `10.20.20.11`:

~~~yaml
# elasticsearch.yml - example for one node
http.host: 10.20.10.11
http.port: 9200

transport.host: 10.20.20.11
transport.port: 9300
~~~

Trong cấu hình này:

- Reverse proxy hoặc client được allow truy cập HTTP subnet tới `10.20.10.11:9200`.
- Các Elasticsearch nodes được allow truy cập transport subnet tới `10.20.20.11:9300`.
- Firewall vẫn phải giới hạn nguồn; bind vào private IP không thay thế firewall.
- Các publish addresses phải resolve và reachable từ đúng nhóm client/node sẽ sử dụng chúng.

### 4.3. Tránh bind wildcard thiếu kiểm soát

`0.0.0.0` nghĩa là lắng nghe trên tất cả IPv4 interfaces. Nó không tự bật authentication hoặc TLS và có thể làm dịch vụ xuất hiện trên nhiều mạng hơn dự kiến.

Security auto-configuration của Elasticsearch có thể thêm `http.host: 0.0.0.0` vào `elasticsearch.yml`. Vì vậy, hãy kiểm tra cấu hình hiệu lực và firewall thực tế; đừng giả định rằng mặc định luôn chỉ bind localhost sau khi cài đặt.

Nếu cần bind wildcard trong container hoặc Kubernetes, phải kiểm soát exposure bằng Service, NetworkPolicy, security group, ingress và TLS. Không dùng wildcard như một biện pháp thay thế cho thiết kế mạng.

### 4.4. Publish address và client sniffing

Một số Elasticsearch clients có thể sniff cluster để lấy danh sách node và kết nối trực tiếp tới publish addresses. Điều này hữu ích khi client được phép truy cập các node trực tiếp, nhưng có thể phá vỡ kiến trúc proxy/load balancer.

Nếu client chỉ được phép đi qua reverse proxy, publish address do Elasticsearch trả về có thể khiến client bỏ qua proxy và kết nối trực tiếp tới node. Trong trường hợp này:

- Dùng endpoint proxy/load balancer ổn định.
- Tắt sniffing trong client.
- Không quảng bá địa chỉ node nội bộ cho client bên ngoài.
- Kiểm tra client configuration sau khi đổi endpoint.

## 5. Firewall, security group và network policy

Network ACL nên được định nghĩa theo nguồn, đích, port, giao thức và mục đích. Dùng subnet hoặc security group cụ thể thay vì dải IP rộng.

### 5.1. Quy tắc phân vùng

- HTTP subnet chỉ nhận traffic từ proxy, Kibana, ingest services hoặc application được phê duyệt.
- Transport subnet chỉ nhận traffic từ các node thuộc cluster và remote cluster connection cần thiết.
- Admin subnet chỉ nhận traffic từ VPN/bastion.
- Management plane của cloud/Kubernetes được kiểm soát riêng.
- Egress từ Elasticsearch nodes cũng cần được xem xét, nhất là khi có remote repositories, monitoring, remote clusters hoặc external services.

### 5.2. Host firewall và cloud firewall

Có thể dùng host firewall, cloud security group, VPC firewall, Kubernetes NetworkPolicy hoặc kết hợp nhiều lớp. Một rule ở host không thể bù cho security group mở rộng; ngược lại, một security group chặt cũng không bảo vệ traffic lateral bên trong subnet nếu host network quá rộng.

Ví dụ logic firewall:

~~~text
ALLOW app-subnet -> proxy-subnet TCP/443
ALLOW proxy-subnet -> elasticsearch-http-subnet TCP/9200
ALLOW elasticsearch-node-subnet -> elasticsearch-node-subnet TCP/9300
ALLOW admin-vpn-subnet -> admin-proxy TCP/443
DENY  untrusted-networks -> elasticsearch-subnets TCP/9200,9300
DENY  app-subnet -> elasticsearch-transport-subnet TCP/9300
~~~

Đây là policy minh họa; cần chuyển thành security group/firewall rules phù hợp nền tảng. Với node có nhiều NIC, kiểm tra cả IPv4 và IPv6. Một firewall chỉ chặn IPv4 vẫn có thể để lộ dịch vụ qua IPv6.

### 5.3. Network policy trong Kubernetes

Với Kubernetes/ECK:

- Dùng ClusterIP service để giữ HTTP endpoint trong cluster khi không cần public access.
- Chỉ expose qua Ingress/LoadBalancer khi có yêu cầu cụ thể.
- Dùng NetworkPolicy giới hạn pod nào được gọi Elasticsearch HTTP service.
- Giới hạn transport traffic giữa các Elasticsearch pods.
- Không cho mọi namespace kết nối tới port 9200 hoặc 9300.
- Giữ TLS do ECK quản lý và dùng CA/certificate phù hợp khi client kết nối.

Ingress chỉ xử lý HTTP(S). Không dùng Ingress HTTP thông thường để chuyển tiếp transport protocol.

## 6. TLS cho HTTP và transport

Network isolation giới hạn nguồn kết nối; TLS bảo vệ dữ liệu trên đường truyền và xác thực endpoint. Elasticsearch có hai lớp TLS tương ứng với hai interface.

### 6.1. HTTP TLS

HTTP TLS bảo vệ REST API giữa Elasticsearch và clients. Dữ liệu cần bảo vệ gồm:

- Username/password, API keys và bearer tokens.
- Search query có thể chứa dữ liệu nhạy cảm.
- Response chứa document hoặc aggregation.
- Các thao tác quản trị và thay đổi cấu hình.

Trong production, sử dụng HTTPS cho kết nối từ client tới proxy và từ proxy tới Elasticsearch. Nếu proxy kết thúc TLS ở edge, nên mã hóa lại upstream thay vì chuyển tiếp HTTP cleartext qua mạng không tin cậy.

Client cần trust CA phát hành certificate và xác minh hostname trong Subject Alternative Name (SAN). Không tắt certificate verification chỉ để bỏ qua lỗi kết nối.

### 6.2. Transport TLS và mutual TLS

Transport TLS bảo vệ node-to-node communication. Với cluster nhiều node, mutual TLS (mTLS) xác thực cả hai đầu: mỗi node phải trình certificate được CA tin cậy ký. Đây là lớp bảo vệ quan trọng để chỉ node hợp lệ mới tham gia transport connections.

Trong cấu hình bảo mật tự động của Elasticsearch, transport TLS và certificate có thể được thiết lập tự động. Với cấu hình thủ công, phải bảo đảm mọi node dùng trust chain, certificate và verification mode tương thích. Không tắt transport TLS để khắc phục lỗi join cluster.

### 6.3. Các setting TLS cần biết

| Setting | Mục đích |
| --- | --- |
| `xpack.security.enabled` | Bật security features |
| `xpack.security.http.ssl.enabled` | Bật TLS cho HTTP interface |
| `xpack.security.http.ssl.keystore.path` hoặc certificate/key settings | Certificate phía server HTTP |
| `xpack.security.transport.ssl.enabled` | Bật TLS cho transport interface |
| `xpack.security.transport.ssl.client_authentication` | Chính sách xác thực certificate client |
| `xpack.security.transport.ssl.truststore.path` hoặc CA settings | CA dùng để xác thực certificate peer |

Tên setting và cách cung cấp certificate có thể thay đổi theo cách cài đặt và version. Dùng tài liệu security settings đúng phiên bản. Không sao chép một cấu hình TLS mẫu vào cluster đang chạy mà chưa xác minh CA, SAN, file permission và rolling restart plan.

### 6.4. Xác minh TLS

Kiểm tra HTTP certificate từ máy client:

~~~bash
openssl s_client -connect search.internal.example:443 \
  -servername search.internal.example \
  -CAfile company-root-ca.pem
~~~

Kiểm tra HTTP request bằng CA:

~~~bash
curl --cacert company-root-ca.pem \
  -H "Authorization: ApiKey <encoded-api-key>" \
  https://search.internal.example/
~~~

Không dùng `-k` hoặc `--insecure` trong production test; chúng bỏ qua certificate validation và có thể che giấu lỗi cấu hình TLS.

## 7. Vai trò của reverse proxy và load balancer

Reverse proxy cung cấp một endpoint ổn định cho HTTP clients và có thể áp dụng các chính sách ở edge:

- TLS termination hoặc TLS passthrough.
- IP allowlist, rate limiting và request size limits.
- Routing tới một nhóm Elasticsearch HTTP nodes.
- Access logging và correlation ID.
- Tách endpoint ứng dụng khỏi endpoint quản trị.
- Health checks và connection management.

Proxy không hiểu đầy đủ quyền nghiệp vụ của mọi Elasticsearch API. Authentication và authorization vẫn phải được Elasticsearch thực thi. Nếu proxy chỉ dựa trên đường dẫn URL để cho phép hoặc chặn API, một cấu hình route thiếu sót có thể làm lộ endpoint mới hoặc endpoint ít được biết tới.

### 7.1. Proxy chỉ chuyển tiếp HTTP interface

Một reverse proxy HTTP thông thường chuyển tiếp HTTP/HTTPS tới port HTTP của Elasticsearch, thường là 9200. Nó không thay thế transport protocol và không được dùng để đưa ứng dụng tới port 9300.

Với remote cluster, Elasticsearch có các connection modes riêng như sniff hoặc proxy mode. Proxy mode của remote cluster là một cấu hình kết nối cluster-to-cluster; không đồng nghĩa với việc đặt Nginx trước REST API.

### 7.2. Những request proxy phải bảo toàn

Khi cấu hình proxy, kiểm tra:

- HTTP methods cần dùng: GET, POST, PUT, DELETE, HEAD.
- URI, path, query parameters và URL encoding.
- Authorization, Content-Type, Accept và các header cần thiết.
- Request body, đặc biệt Bulk API dùng NDJSON.
- Response status và body nguyên vẹn.
- Keep-alive và connection reuse.
- Timeout phù hợp với query/reporting nhưng vẫn có giới hạn.
- Kích thước request body tương thích với giới hạn Elasticsearch và proxy.

Không cache response search mặc định ở reverse proxy nếu chưa thiết kế cache key, authorization boundary, freshness và invalidation. Cache dùng chung có thể làm rò rỉ kết quả giữa các user/tenant nếu key không bao gồm đúng ngữ cảnh quyền.

### 7.3. Không retry write tùy tiện ở proxy

Nếu proxy tự động retry một request ghi sau timeout, request đầu tiên có thể đã được Elasticsearch thực hiện nhưng response bị mất trên đường về. Retry lần hai có thể tạo duplicate hoặc ghi đè tùy API và ID.

Chỉ retry tự động khi semantics idempotent đã được xác định. Với event ingestion, dùng ID ổn định và create semantics nếu phù hợp; với update, dùng optimistic concurrency hoặc logic retry của ứng dụng.

### 7.4. TLS termination và re-encryption

Mô hình được khuyến nghị:

~~~text
Client -- HTTPS --> Reverse proxy -- HTTPS --> Elasticsearch HTTP
~~~

Proxy cần trust CA của Elasticsearch backend và xác minh certificate hostname. TLS ở edge chỉ bảo vệ chặng client-to-proxy; nếu upstream chạy HTTP, traffic từ proxy tới Elasticsearch vẫn có thể bị đọc hoặc sửa bởi thực thể có quyền truy cập mạng đó.

## 8. Ví dụ reverse proxy Nginx

Ví dụ dưới đây minh họa một endpoint nội bộ chuyển tiếp tới một HTTP node Elasticsearch. Đây là skeleton để giải thích các thành phần; cần điều chỉnh hostname, certificate, timeout, request size và health-check theo môi trường.

~~~nginx
server {
    listen 443 ssl;
    server_name search.internal.example;

    ssl_certificate     /etc/nginx/tls/search-proxy.crt;
    ssl_certificate_key /etc/nginx/tls/search-proxy.key;

    location / {
        proxy_pass https://es01.internal.example:9200;
        proxy_http_version 1.1;

        proxy_set_header Host $host;
        proxy_set_header Authorization $http_authorization;
        proxy_set_header X-Forwarded-For $remote_addr;
        proxy_set_header X-Forwarded-Proto https;

        proxy_ssl_server_name on;
        proxy_ssl_name es01.internal.example;
        proxy_ssl_verify on;
        proxy_ssl_trusted_certificate /etc/nginx/tls/elasticsearch-http-ca.crt;

        proxy_connect_timeout 5s;
        proxy_send_timeout 60s;
        proxy_read_timeout 60s;

        client_max_body_size 100m;
        proxy_request_buffering off;
    }
}
~~~

Giải thích:

- listen 443 ssl: client chỉ truy cập endpoint HTTPS.
- proxy_pass: chuyển tiếp tới HTTP interface của Elasticsearch.
- Authorization: giữ header xác thực để Elasticsearch xác thực user/API key.
- X-Forwarded-For và X-Forwarded-Proto: cung cấp thông tin đường đi cho log/ứng dụng phía sau. Ví dụ dùng $remote_addr để ghi đè header client gửi ở trusted edge; nếu có proxy upstream, chỉ tin các proxy IP đã khai báo và cấu hình real-IP chain rõ ràng.
- proxy_ssl_verify on: xác minh certificate backend.
- proxy_ssl_name: hostname dùng khi xác minh certificate/SNI phải khớp SAN của backend.
- proxy_read_timeout: cần đủ cho query được phép chạy lâu nhưng phải có giới hạn.
- client_max_body_size: đặt theo bulk payload được phép; không nâng tùy tiện.
- proxy_request_buffering off: có thể hữu ích cho request body lớn/streaming; kiểm thử behavior và khả năng retry của proxy.

Nếu dùng upstream pool hoặc internal load balancer, certificate backend phải xác thực được theo hostname/SAN mà proxy dùng. Không bỏ proxy_ssl_verify chỉ vì backend dùng CA nội bộ; cài CA nội bộ vào trust store của proxy.
## 9. Client sniffing có thể đi vòng proxy

Sniffing cho phép một client hỏi Elasticsearch về các node trong cluster rồi gửi request trực tiếp tới những node được khám phá. Khi kiến trúc yêu cầu mọi request đi qua load balancer/reverse proxy, sniffing có thể làm client bỏ qua endpoint đó.

Ví dụ:

~~~text
Application
    |
    v
search.internal.example:443 (proxy)
    |
    v
Elasticsearch HTTP node
    |
    +-- response advertises es01.private:9200
    +-- response advertises es02.private:9200

Sniffing client may connect directly to es01/es02.
~~~

Khi dùng HTTP proxy/load balancer:

- Tắt sniffing trong client.
- Chỉ cấu hình endpoint proxy làm địa chỉ kết nối.
- Đảm bảo proxy có thể route tới tất cả backend cần thiết.
- Không expose node publish addresses tới client không được phép truy cập trực tiếp.
- Kiểm tra lại client sau khi thay đổi topology hoặc DNS.

Nếu muốn dùng sniffing, phải thiết kế network sao cho client có thể truy cập tất cả HTTP publish addresses được quảng bá, đồng thời vẫn áp dụng firewall và TLS cho từng node. Không bật sniffing chỉ vì muốn client tự động “tìm node khỏe”.

## 10. Bảo vệ endpoint quản trị

Elasticsearch REST APIs cùng chia sẻ HTTP interface. Không có cổng riêng tự động dành cho các endpoint quản trị như cluster settings, node information, security, snapshots hoặc task management.

Vì vậy, bảo vệ endpoint quản trị theo hai lớp:

1. **Network/edge**: chỉ mạng quản trị, VPN hoặc bastion được tiếp cận endpoint quản trị.
2. **Elasticsearch RBAC**: chỉ role có cluster/index privileges phù hợp mới thực hiện được thao tác.

Ví dụ nhóm endpoint nhạy cảm:

| API path | Tác động | Nhóm quyền cần kiểm soát |
| --- | --- | --- |
| `/_cluster/settings` | Đọc/cập nhật cluster settings | Cluster monitoring/management |
| `/_cluster/reroute` | Thay đổi shard allocation | Cluster management |
| `/_nodes/*` | Đọc thông tin node, stats, hot threads | Cluster monitoring |
| `/_security/*` | Quản lý user, role, API key và security | Security administration |
| `/_snapshot/*` | Quản lý repository/snapshot | Snapshot/cluster administration |
| `/_tasks/*` | Xem/hủy tasks | Task monitoring/cancel privilege |
| `/_ilm/*`, `/_slm/*` | Quản lý lifecycle policies | Lifecycle/snapshot management |
| `/_cat/*` | Thông tin vận hành dạng bảng | Cluster/index monitoring |

Bảng chỉ là nhóm ví dụ. Quyền thực tế được xác định theo API privilege requirements của version Elasticsearch đang dùng. Không dựa vào danh sách path này để kết luận một user có thể gọi API nào.

### 10.1. Không chỉ chặn endpoint bằng URL

Proxy có thể chặn một số path quản trị trên virtual host dành cho ứng dụng, nhưng đây chỉ là lớp bổ sung. Không nên dựa vào URL denylist làm cơ chế authorization duy nhất vì:

- API mới có thể được thêm ở version sau.
- Có nhiều alias hoặc biến thể path.
- Query API có thể thực hiện tác động quản trị qua các endpoint khác.
- Một route allowlist quá chặt có thể vô tình làm hỏng Kibana hoặc integration.
- Client có thể truy cập thẳng HTTP node nếu firewall không chặn.

Dùng RBAC ở Elasticsearch để bảo vệ hành động thực tế. Tách endpoint quản trị và endpoint ứng dụng ở proxy giúp giảm exposure nhưng không thay thế quyền ở cluster.

### 10.2. Tách admin endpoint và application endpoint

Có thể tạo hai virtual hosts:

| Endpoint | Nguồn được phép | Mục đích |
| --- | --- | --- |
| `search-api.internal.example:443` | Application subnets | Search/index theo quyền service |
| `search-admin.internal.example:443` | VPN/bastion | Kibana Dev Tools và REST APIs quản trị |

Cả hai endpoint có thể route tới cùng Elasticsearch HTTP interface, nhưng áp dụng firewall, proxy policy và identity riêng. User ứng dụng vẫn không có cluster privileges quản trị; admin vẫn cần tài khoản riêng có quyền tương ứng.

## 11. Role-based access control cho REST APIs

Elasticsearch Security phân quyền ở nhiều phạm vi:

- Cluster privileges: thao tác cluster như monitoring, settings, reroute, snapshot hoặc security.
- Index/data stream privileges: đọc, ghi, tạo document, quản lý mapping hoặc index.
- Application privileges: quyền do ứng dụng tích hợp tự định nghĩa.
- Run-as: cho phép impersonation khi được cấu hình và cấp quyền.

Không cấp `all` hoặc `manage` chỉ để một ứng dụng có thể search. `manage` có nhiều quyền quản trị index/cluster; `manage_security` dành cho các thao tác security như quản lý users và roles. `all` là quyền rất rộng.

### 11.1. Role chỉ đọc catalog

~~~http
PUT /_security/role/catalog_search_reader
Content-Type: application/json

{
  "cluster": [],
  "indices": [
    {
      "names": [
        "catalog-products-*"
      ],
      "privileges": [
        "read"
      ]
    }
  ]
}
~~~

Role chỉ cho phép đọc dữ liệu trên nhóm index được chỉ định. Nếu ứng dụng cần xem mapping/settings metadata, đánh giá có cần `view_index_metadata` hay không; không thêm chỉ vì một request tiện ích bị lỗi.

### 11.2. Role ingest chỉ tạo document

~~~http
PUT /_security/role/logs_ingest_writer
Content-Type: application/json

{
  "cluster": [],
  "indices": [
    {
      "names": [
        "logs-app-*"
      ],
      "privileges": [
        "create_doc",
        "auto_configure"
      ]
    }
  ]
}
~~~

`create_doc` giới hạn việc ghi ở semantics tạo document mới, không cấp quyền overwrite như privilege `index` hoặc `write`. `auto_configure` cho phép Elasticsearch tự tạo index/data stream hoặc tự cập nhật mapping khi thao tác index/bulk nhắm tới target chưa tồn tại hoặc có field mới, trong phạm vi tên được cấp. Quyền này không đồng nghĩa với quyền gọi mọi API quản trị để tạo index/data stream tường minh. Nếu index/template đã được tạo trước và mapping cố định, hãy kiểm tra xem producer có thật sự cần `auto_configure` không.

### 11.3. Role giám sát read-only

Một người vận hành chỉ xem health và stats có thể cần cluster privilege `monitor`, không cần `manage`:

~~~http
PUT /_security/role/cluster_observer
Content-Type: application/json

{
  "cluster": [
    "monitor"
  ],
  "indices": []
}
~~~

Nếu họ cần đọc dữ liệu index, cấp thêm index privilege `read` cho đúng pattern. Tách monitoring khỏi quyền thay đổi cluster để giảm ảnh hưởng khi credential bị lộ.

### 11.4. Kiểm tra quyền hiện tại

~~~http
POST /_security/user/_has_privileges
Content-Type: application/json

{
  "cluster": [
    "monitor",
    "manage",
    "manage_security"
  ],
  "index": [
    {
      "names": [
        "catalog-products-*"
      ],
      "privileges": [
        "read",
        "write",
        "delete"
      ]
    }
  ]
}
~~~

API trả boolean cho từng privilege. Dùng nó để kiểm tra role thực tế của user đang xác thực. Không kiểm tra bằng cách thử gọi endpoint phá hoại trên production.

## 12. API key cho ứng dụng và service account

Ứng dụng backend thường nên dùng API key hoặc service account token thay cho tài khoản quản trị dùng chung. API key có thể được cấp quyền giới hạn và thời hạn cụ thể.

### 12.1. Tạo API key giới hạn quyền

User tạo key cần privilege phù hợp, thường là `manage_own_api_key` hoặc `manage_api_key`. Ví dụ tạo key chỉ đọc catalog:

~~~http
POST /_security/api_key
Content-Type: application/json

{
  "name": "catalog-search-service",
  "expiration": "30d",
  "role_descriptors": {
    "catalog_search": {
      "cluster": [],
      "indices": [
        {
          "names": [
            "catalog-products-*"
          ],
          "privileges": [
            "read"
          ]
        }
      ]
    }
  }
}
~~~

API key role descriptors giới hạn quyền của key theo role đã khai báo, đồng thời quyền hiệu lực còn bị giới hạn bởi quyền của user tạo key. API key không thể tự nâng quyền vượt quá caller.

Response trả secret key. Chỉ hiển thị/lưu secret trong secret manager ngay khi tạo; không commit vào source code, file cấu hình chung hoặc log.

### 12.2. Dùng API key qua HTTPS

~~~http
GET /catalog-products-*/_search
Authorization: ApiKey <encoded-api-key>
~~~

Giá trị `encoded-api-key` được tạo theo format do Elasticsearch trả về hoặc theo hướng dẫn API key authentication. Không gửi API key qua HTTP cleartext; bản thân API key không thay thế TLS.

### 12.3. Rotation và thu hồi

- Tạo key mới trước khi thu hồi key cũ.
- Cập nhật secret manager và rollout ứng dụng.
- Xác nhận request mới dùng key mới.
- Invalidate key cũ.
- Theo dõi authentication failures sau rotation.
- Đặt expiration và lịch rà soát key không còn dùng.

API key mặc định có thể không tự hết hạn nếu không đặt expiration. Đừng để key quản trị hoặc key service tồn tại vô thời hạn mà không có chủ sở hữu và quy trình rotation.

## 13. Bảo vệ credential và header tại proxy

Proxy cần chuyển tiếp header xác thực tới Elasticsearch nhưng không ghi secret vào access log.

- Không log `Authorization`, `Cookie` hoặc API key headers.
- Không đưa API key vào query string.
- Không gửi credential qua URL hoặc redirect không tin cậy.
- Không chia sẻ một key cho nhiều ứng dụng không liên quan.
- Tách key theo service, environment và privilege scope.
- Dùng secret manager và giới hạn quyền đọc secret.
- Không đưa `X-Forwarded-For` thành danh tính xác thực; header này chỉ đáng tin khi được proxy tin cậy tạo/ghi đè và network ngăn client giả mạo.
- Giới hạn request rate và body size theo client, đồng thời tránh làm hỏng bulk ingestion hợp lệ.

Nếu dùng proxy chain nhiều tầng, phải xác định proxy nào được tin cậy để ghi nhận client IP. Không tin mọi giá trị `X-Forwarded-For` do client gửi trực tiếp.

## 14. Bảo vệ Kibana và công cụ quản trị

Kibana là một web endpoint riêng, thường chạy ở port 5601. Bảo vệ Kibana cũng quan trọng vì người dùng có thể mở Dev Tools và gọi Elasticsearch APIs theo quyền của họ.

- Chỉ expose Kibana qua HTTPS.
- Dùng SSO/realm và role mapping theo nhóm người dùng.
- Giới hạn truy cập Kibana qua VPN, private ingress hoặc IP allowlist nếu phù hợp.
- Không dùng user quản trị cluster cho mọi người vận hành.
- Tách quyền xem dashboard khỏi quyền dùng Dev Tools và quản trị stack.
- Giữ quyền của Kibana service account đúng theo phiên bản và deployment.
- Không chặn các Elasticsearch APIs mà Kibana cần ở reverse proxy nếu không kiểm tra workflow thực tế.

Không nhầm việc ẩn Dev Tools khỏi UI với việc thu hồi quyền REST API. User có thể gọi API bằng curl hoặc client riêng nếu network và Elasticsearch privileges vẫn cho phép.

## 15. Các deployment patterns

Trách nhiệm cấu hình network khác nhau theo cách triển khai:

| Deployment | Cách giới hạn truy cập |
| --- | --- |
| Self-managed VM/bare metal | Host firewall, VPC security group, private subnets, reverse proxy, TLS và RBAC |
| Docker Compose | Private container network, publish port có chọn lọc, không map transport port ra host nếu không cần |
| Kubernetes/ECK | ClusterIP service, NetworkPolicy, ingress/load balancer, TLS do ECK quản lý |
| Elastic Cloud Hosted | IP filtering, private connectivity và cấu hình endpoint theo cloud provider |
| Elastic Cloud Serverless | Network security policies, IP filtering và private connectivity theo tính năng được hỗ trợ |

Không áp dụng cấu hình self-managed `network.host` hoặc firewall trực tiếp cho deployment mà Elastic quản lý hạ tầng. Với Cloud, dùng network security controls và private connectivity được cung cấp trong deployment/project.

### 15.1. Docker

Không publish port transport ra host nếu chỉ chạy một node development. Với multi-node cluster, các container cần giao tiếp qua private Docker network; không mở transport port ra Internet.

Ví dụ Compose có thể chỉ bind HTTP vào loopback trên host:

~~~yaml
services:
  elasticsearch:
    ports:
      - "127.0.0.1:9200:9200"
    # Keep transport port inside the Docker network.
~~~

Đây chỉ là ví dụ network exposure; production vẫn cần security features, TLS, credential và persistent storage phù hợp. Không dùng `127.0.0.1` nếu client hợp lệ nằm ở host hoặc network khác và cần truy cập qua proxy.

### 15.2. Kubernetes/ECK

Với ECK, HTTP service thường có TLS và service endpoint nội bộ. Hãy:

- Dùng service nội bộ thay vì expose trực tiếp pod IP.
- Chỉ tạo Ingress/LoadBalancer khi cần truy cập ngoài cluster.
- Cấu hình TLS certificate SAN khớp hostname ingress.
- Dùng NetworkPolicy để giới hạn namespace/pod sources.
- Cho phép transport giữa Elasticsearch pods theo policy của cluster.
- Kiểm tra readiness/liveness và rolling upgrade behavior sau khi thay đổi policy.

### 15.3. Elastic Cloud Hosted và Serverless

Elastic Cloud có thể cung cấp IP filtering và private connectivity. Chọn network control theo cloud provider và deployment type; tính năng hỗ trợ có thể khác giữa Hosted và Serverless. Đọc trạng thái feature hiện hành trước khi thiết kế firewall hoặc private link.
## 16. CORS không phải cơ chế bảo vệ Elasticsearch

CORS chỉ là chính sách trình duyệt quyết định JavaScript từ origin nào được phép đọc response. Nó không ngăn curl, backend service hoặc client khác gọi REST API. CORS cũng không thay thế authentication, TLS, firewall hay RBAC.

Nếu browser cần tìm kiếm, kiến trúc thường an toàn hơn khi browser gọi application backend; backend xác thực user và dùng Elasticsearch credential riêng. Chỉ bật CORS trên Elasticsearch khi có use case direct browser access đã được đánh giá, và giới hạn origin cụ thể. Tránh wildcard origin kết hợp credentials.

## 17. Quan sát và audit truy cập

Bảo vệ mạng cần được kiểm chứng liên tục. Theo dõi:

- Connection attempts bị firewall/security group từ chối.
- Authentication failures và API key failures.
- HTTP 401/403 và 429.
- Request đến endpoint quản trị từ application subnet.
- TLS certificate expiry và handshake failures.
- Elasticsearch node join/leave và transport connection errors.
- Proxy access logs với Authorization đã được redact.
- Thay đổi role, user, API key và cluster settings.
- Những lần invalidate/rotate credential.

Audit logging của Elasticsearch có thể ghi nhận security-relevant events theo license/deployment và cấu hình. Với self-managed, kiểm tra audit settings hiện hành; với Elastic Cloud, kiểm tra loại audit trail được cung cấp. Không giả định mọi deployment có cùng khả năng audit.

### 17.1. Correlation ID

Gắn request ID an toàn qua gateway/proxy và log ứng dụng để điều tra. Tránh ghi raw query hoặc document source có dữ liệu nhạy cảm vào access logs. Dùng log redaction và retention phù hợp.

### 17.2. Alert gợi ý

- Một nguồn lạ thử truy cập port 9200 hoặc 9300.
- Application key gọi cluster/security management APIs.
- Nhiều lần 401/403 trong thời gian ngắn.
- API key sắp hết hạn hoặc hết hạn bất ngờ.
- Transport TLS handshake hoặc certificate errors.
- Proxy phát hiện request tới admin path từ app listener.
- Elasticsearch HTTP endpoint đột nhiên reachable từ subnet không nằm trong allowlist.

## 18. Kiểm tra cấu hình và kết nối

Thực hiện kiểm tra từ từng network zone, không chỉ từ máy Elasticsearch.

### 18.1. Kiểm tra port đang listen

Trên Linux:

~~~bash
ss -lntp | grep -E ':(9200|9300)\\b'
~~~

Xác nhận HTTP và transport chỉ listen trên các interface dự kiến. Trên Windows có thể dùng `Get-NetTCPConnection` hoặc `netstat -ano`.

### 18.2. Kiểm tra endpoint từ client hợp lệ

~~~bash
curl --cacert company-root-ca.pem \
  -H "Authorization: ApiKey <encoded-api-key>" \
  https://search.internal.example/
~~~

Kết quả thành công chứng minh đường HTTP/TLS và credential hoạt động; không chứng minh role chỉ có đúng quyền cần thiết. Kiểm tra thêm privilege và negative cases.

### 18.3. Kiểm tra node publish addresses

~~~http
GET /_nodes/http,transport
~~~

Response của Nodes Info API chứa các trường HTTP và transport publish address. Đối chiếu địa chỉ quảng bá với network routing thực tế. Nếu clients dùng proxy và không sniff, HTTP publish address không nhất thiết phải reachable từ application subnet; transport publish address vẫn phải reachable từ các nodes trong cluster.

### 18.4. Kiểm tra identity và privilege

~~~http
GET /_security/_authenticate
~~~

~~~http
POST /_security/user/_has_privileges
Content-Type: application/json

{
  "cluster": [
    "monitor",
    "manage_security"
  ],
  "index": [
    {
      "names": [
        "catalog-products-*"
      ],
      "privileges": [
        "read",
        "write"
      ]
    }
  ]
}
~~~

Chạy bằng credential của ứng dụng để xác nhận identity và quyền hiệu lực. Kết quả privilege nên khớp đúng vai trò đã thiết kế.

### 18.5. Kiểm tra negative access

Từ application credential, thử các API chỉ đọc/quản trị không được cấp quyền, ví dụ:

~~~http
PUT /_cluster/settings
Content-Type: application/json

{
  "persistent": {
    "cluster.routing.allocation.enable": "none"
  }
}
~~~

Request phải bị từ chối vì thiếu privilege. Không thực hiện ví dụ thay đổi setting này trên production; mục đích là hiểu rằng test quyền quản trị nên dùng môi trường lab hoặc API kiểm tra privilege.

## 19. Lab: tách mạng ứng dụng, quản trị và transport

Lab mô phỏng self-managed cluster hai node có reverse proxy. Dùng địa chỉ private ví dụ; thay bằng IP/subnet của môi trường lab.

### Bước 1. Vẽ network flow

Ghi lại:

- App subnet: `10.10.10.0/24`.
- Admin VPN subnet: `10.10.20.0/24`.
- Proxy subnet: `10.10.30.0/24`.
- Elasticsearch HTTP subnet: `10.10.40.0/24`.
- Elasticsearch transport subnet: `10.10.50.0/24`.

Xác định nguồn nào cần kết nối tới từng cổng trước khi tạo firewall rule.

### Bước 2. Cấu hình HTTP và transport riêng

Trên node 1:

~~~yaml
http.host: 10.10.40.11
http.port: 9200
transport.host: 10.10.50.11
transport.port: 9300
~~~

Trên node 2:

~~~yaml
http.host: 10.10.40.12
http.port: 9200
transport.host: 10.10.50.12
transport.port: 9300
~~~

Đảm bảo discovery/cluster formation sử dụng transport addresses phù hợp và các node có thể xác minh TLS certificate của nhau. Các setting network này là static; lên kế hoạch restart/rolling restart theo cấu hình cluster.

### Bước 3. Tạo firewall rules

- App subnet chỉ tới proxy 443.
- Admin VPN chỉ tới admin proxy 443.
- Proxy tới HTTP subnet port 9200.
- Node 1 và node 2 tới nhau trên transport 9300.
- App subnet không tới transport subnet.
- Internet không tới Elasticsearch HTTP/transport.

Kiểm tra IPv4 và IPv6, cả inbound lẫn outbound.

### Bước 4. Bật và xác minh TLS

Xác nhận HTTP clients dùng HTTPS và tin CA của proxy/backend. Xác nhận transport TLS/mTLS hoạt động giữa hai node. Không tắt verify để vượt qua lỗi certificate; sửa SAN, CA chain hoặc hostname.

### Bước 5. Đặt reverse proxy

Tạo endpoint `search-api.internal.example` cho ứng dụng và endpoint `search-admin.internal.example` chỉ dành cho VPN/bastion. Cấu hình proxy re-encrypt upstream và chuyển tiếp Authorization header. Không cache search response và không tự retry write.

### Bước 6. Tắt sniffing trên application client

Cấu hình client chỉ dùng `https://search-api.internal.example`. Tắt sniffing nếu đang sử dụng HTTP load balancer/proxy. Kiểm tra log kết nối để xác nhận app không kết nối trực tiếp node HTTP addresses.

### Bước 7. Tạo role và API key cho app

Tạo `catalog_search_reader` chỉ có `read` trên `catalog-products-*`; tạo API key với expiration và role descriptor tương ứng. Lưu secret trong secret manager, không ghi vào repo.

### Bước 8. Kiểm tra quyền quản trị bị từ chối

Dùng app API key gọi `/_cluster/settings`, `/_security/user` và `/_snapshot`. Các thao tác quản trị phải bị từ chối bởi RBAC. Từ app subnet, thử kết nối transport 9300 và xác nhận firewall chặn.

### Bước 9. Kiểm tra admin path

Từ VPN/bastion, dùng tài khoản admin riêng gọi API monitoring hoặc security được cấp. Từ application subnet, endpoint admin proxy phải không reachable hoặc từ chối theo network policy. Kiểm tra Kibana vẫn hoạt động với quyền người dùng dự kiến.

### Bước 10. Lưu bằng chứng và kiểm tra lại

Ghi lại:

- Firewall/security group rules.
- HTTP/transport bind và publish addresses.
- TLS certificate issuer, SAN và expiry.
- Proxy upstream, timeout, body size và access policy.
- Role descriptor và API key expiry.
- Kết quả positive/negative connection tests.
- Client sniffing configuration.
- Các alert và log redaction đã bật.

Không đánh dấu lab hoàn tất chỉ vì endpoint trả HTTP 200; phải kiểm tra cả đường bị chặn và privilege bị từ chối.

## 20. Lỗi thường gặp và cách xử lý

| Triệu chứng | Nguyên nhân thường gặp | Cách xử lý |
| --- | --- | --- |
| Node không start sau khi đổi `network.host` | Binding vào địa chỉ không tồn tại hoặc bootstrap checks chưa đạt | Kiểm tra interface, log và production settings |
| Node không join cluster | Transport port bị firewall chặn hoặc TLS trust sai | Kiểm tra transport route, certificate và publish address |
| Client không kết nối qua proxy | Proxy không reach HTTP backend hoặc TLS SAN không khớp | Kiểm tra DNS, port, CA, SNI và backend health |
| Client bypass load balancer | Sniffing bật và client kết nối publish addresses | Tắt sniffing hoặc thiết kế network cho direct node access |
| Proxy trả 413 | Body vượt `client_max_body_size` hoặc giới hạn upstream | Điều chỉnh bulk batch/body size theo giới hạn an toàn |
| Proxy trả 502/504 | Backend unreachable, TLS handshake hoặc timeout | Kiểm tra upstream health, certificate và timeout |
| Bulk request lỗi qua proxy | Proxy thay đổi/chặn NDJSON body hoặc request size | Bảo toàn body, Content-Type và giới hạn batch |
| App gọi được `/_cluster/settings` | Role app có cluster privilege quá rộng | Thu hồi role/key, tạo lại quyền tối thiểu và audit |
| API key hoạt động qua HTTP | TLS chưa bật hoặc client đang bypass endpoint HTTPS | Bật TLS và chặn HTTP cleartext |
| Kibana lỗi sau khi chặn admin APIs | Proxy denylist chặn API Kibana cần | Kiểm tra audit/log và thiết kế admin proxy riêng |
| Một node HTTP không reachable từ client | HTTP publish/bind address hoặc firewall không đúng | Kiểm tra `/_nodes/http,transport` và network path |
| Transport port bị lộ ra app subnet | Firewall rule quá rộng | Thu hẹp source/destination tới node subnet |
| Certificate hết hạn | Không có cảnh báo/rotation | Theo dõi expiry và thay certificate theo rolling plan |
| X-Forwarded-For bị giả mạo | Proxy tin header client tự gửi | Xóa/ghi đè header tại trusted edge và giới hạn proxy sources |

## 21. Checklist production

- [ ] Elasticsearch security được bật trên mọi node.
- [ ] HTTP REST và transport interface được phân tách theo mục đích.
- [ ] Chỉ proxy/app/Kibana/ingest sources cần thiết được tới HTTP port.
- [ ] Transport port chỉ mở giữa các cluster nodes/remote endpoints được phê duyệt.
- [ ] Không có Elasticsearch node nào exposed trực tiếp ra Internet.
- [ ] Bind address là interface dự kiến; không dùng wildcard thiếu kiểm soát.
- [ ] Publish addresses reachable từ đúng clients/nodes.
- [ ] HTTP TLS bật và client xác minh certificate.
- [ ] Transport TLS/mTLS được cấu hình cho multi-node cluster.
- [ ] Proxy re-encrypt upstream hoặc có network encryption phù hợp.
- [ ] Proxy không log Authorization/API key và không cache response nhạy cảm.
- [ ] Proxy giữ nguyên methods, path, body và NDJSON.
- [ ] Proxy timeout/body-size/rate limit phù hợp workload.
- [ ] Client sniffing được tắt khi dùng proxy/load balancer.
- [ ] Admin endpoint chỉ reachable từ VPN/bastion hoặc management network.
- [ ] RBAC bảo vệ cluster/security/snapshot/lifecycle APIs.
- [ ] Application roles chỉ có quyền trên index/data stream cần thiết.
- [ ] API key có expiration, owner, rotation và revocation process.
- [ ] Không dùng `elastic` superuser trong ứng dụng.
- [ ] Kibana được bảo vệ riêng và role mapping được kiểm tra.
- [ ] CORS không bị dùng nhầm như cơ chế authentication.
- [ ] Có log redaction, audit và alert cho truy cập bất thường.
- [ ] Negative tests chứng minh app không thể gọi admin APIs hoặc transport port.
- [ ] Có kiểm tra lại sau mỗi lần đổi proxy, firewall, certificate hoặc Elasticsearch version.

## 22. Bài tập tự kiểm tra

1. HTTP interface và transport interface khác nhau ở giao thức và mục đích nào?
2. Vì sao không mở port 9300 cho application subnet?
3. Phân biệt bind address và publish address.
4. `network.host`, `http.host` và `transport.host` nên được chọn thế nào khi node có hai NIC?
5. Vì sao `0.0.0.0` không phải cấu hình firewall hoặc authentication?
6. Security auto-configuration có thể ảnh hưởng HTTP bind address ra sao?
7. Reverse proxy HTTP có thể chuyển tiếp transport protocol không?
8. Vì sao TLS nên được bật cả giữa client-proxy và proxy-Elasticsearch?
9. Transport mTLS bảo vệ điều gì?
10. Vì sao client sniffing có thể bypass load balancer?
11. Proxy cần bảo toàn những header và request body nào khi chuyển tiếp Bulk API?
12. Vì sao không nên tự động retry write ở proxy?
13. Elasticsearch có cổng riêng cho admin APIs không?
14. Phân biệt `monitor`, `manage`, `manage_security` và `all`.
15. Khi nào dùng `create_doc` thay cho `write` hoặc `index`?
16. API key role descriptor giới hạn quyền như thế nào?
17. Vì sao API key phải được dùng qua TLS và có expiration?
18. Proxy path denylist có thể thay thế RBAC không? Vì sao?
19. CORS bảo vệ điều gì và không bảo vệ điều gì?
20. Thiết kế network policy cho cluster hai node, application subnet, admin VPN và reverse proxy.

## 23. Tổng kết

Bảo vệ Elasticsearch cần nhiều lớp cùng hoạt động. HTTP interface phục vụ REST clients; transport interface phục vụ giao tiếp nội bộ và remote-cluster theo cấu hình. Firewall và network policy chỉ mở đúng nguồn/đích/port; bind address giới hạn nơi node lắng nghe, còn publish address quyết định địa chỉ node quảng bá. TLS bảo vệ dữ liệu trên đường truyền, transport mTLS xác thực các node trong cluster.

Reverse proxy/load balancer cung cấp endpoint ổn định và lớp kiểm soát ở edge. Khi dùng proxy, phải bảo toàn HTTP request, xác minh TLS upstream, tránh cache dữ liệu nhạy cảm, không retry write tùy tiện và tắt client sniffing nếu sniffing làm client đi vòng proxy. Proxy không thay thế RBAC: các REST APIs quản trị vẫn nằm trên HTTP interface và cần cluster privileges riêng.

Tạo role/API key theo từng service, giới hạn index patterns và privilege, đặt expiration và rotation. Tách application endpoint khỏi admin endpoint, chỉ cho admin truy cập qua VPN/bastion và kiểm tra bằng cả positive lẫn negative tests. Cuối cùng, theo dõi certificate, authentication failures, endpoint access và thay đổi quyền để network boundary tiếp tục đúng khi cluster, ứng dụng và hạ tầng thay đổi.

### Tài liệu tham khảo

- [Elasticsearch – Networking settings](https://www.elastic.co/docs/reference/elasticsearch/configuration-reference/networking-settings)
- [Elasticsearch – Security settings](https://www.elastic.co/docs/reference/elasticsearch/configuration-reference/security-settings)
- [Elasticsearch – Secure cluster communications](https://www.elastic.co/docs/deploy-manage/security/secure-cluster-communications)
- [Elasticsearch – Secure your cluster, deployment, or project](https://www.elastic.co/docs/deploy-manage/security/secure-your-cluster-deployment)
- [Elasticsearch – Required ports and installation networking](https://www.elastic.co/docs/deploy-manage/deploy/self-managed/installing-elasticsearch)
- [Elasticsearch – Privileges](https://www.elastic.co/docs/reference/elasticsearch/security-privileges)
- [Elasticsearch – API keys](https://www.elastic.co/docs/deploy-manage/api-keys/elasticsearch-api-keys)
- [Elasticsearch – Create API key API](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-security-create-api-key)
- [Elasticsearch – Check user privileges API](https://www.elastic.co/docs/api/elasticsearch/operation/operation-security-has-privileges)
- [Elasticsearch Python client – Sniffing for new nodes](https://www.elastic.co/docs/reference/elasticsearch/clients/python/configuration)
- [Elasticsearch – Remote cluster connection modes](https://www.elastic.co/docs/deploy-manage/remote-clusters/connection-modes)
- [Elasticsearch – ECK access to Elasticsearch](https://www.elastic.co/docs/deploy-manage/deploy/cloud-on-k8s/accessing-services)