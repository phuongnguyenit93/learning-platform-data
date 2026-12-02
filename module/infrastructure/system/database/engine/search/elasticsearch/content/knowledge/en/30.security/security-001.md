# TLS cho HTTP và giao tiếp giữa các node

Trong module **DATABASE_ENGINE_SEARCH_ELASTICSEARCH**, bạn học cách dùng Elasticsearch để lập chỉ mục, tìm kiếm toàn văn và phân tích dữ liệu document, từ mapping, analyzer, Query DSL và relevance scoring đến aggregation, vector search. Bài học thuộc chương **Bảo mật**, tập trung vào TLS cho hai kênh mạng quan trọng: HTTP để ứng dụng truy cập REST API và transport để các node Elasticsearch trao đổi dữ liệu trong cluster.

TLS (Transport Layer Security) mã hóa dữ liệu trên đường truyền, kiểm tra danh tính của đầu bên kia bằng chứng chỉ và giúp phát hiện dữ liệu bị sửa đổi trong quá trình truyền. Với Elasticsearch, cấu hình đúng cả HTTP TLS và transport TLS giúp bảo vệ dữ liệu, thông tin xác thực và quyền tham gia cluster trước các kết nối trái phép.

## 1. TLS bảo vệ điều gì?

Khi client kết nối tới một endpoint HTTPS, hai bên thực hiện TLS handshake. Server gửi certificate; client kiểm tra chuỗi tin cậy, thời hạn và tên máy chủ trong certificate. Hai bên thống nhất thuật toán và khóa phiên để mã hóa dữ liệu trao đổi sau handshake.

TLS đem lại ba thuộc tính chính:

- **Bí mật:** người quan sát đường truyền không đọc được nội dung request, response, token hoặc dữ liệu document.
- **Toàn vẹn:** dữ liệu bị thay đổi trên đường truyền sẽ bị phát hiện.
- **Xác thực danh tính:** client có thể xác minh mình đang kết nối đúng server. Với mutual TLS (mTLS), server cũng yêu cầu và xác minh certificate của client.

TLS không tự cấp quyền đọc hoặc ghi index. Sau khi kết nối TLS thành công, Elasticsearch vẫn cần xác thực người dùng hoặc API key và kiểm tra role/privilege. TLS cũng không mã hóa dữ liệu đã lưu trên disk, không bảo vệ máy chủ đã bị chiếm quyền và không thay thế firewall hay phân đoạn mạng.

### 1.1. TLS một chiều và mutual TLS

Với TLS một chiều thông thường, server trình certificate để client xác minh. Client không cần trình certificate; nó có thể xác thực bằng username/password, API key hoặc cơ chế xác thực khác ở tầng ứng dụng.

Với mTLS, cả hai phía đều trình certificate. Mỗi phía xác minh certificate của phía còn lại theo CA được tin cậy. Elasticsearch sử dụng mTLS ở transport layer để xác thực các node trong cluster. HTTP layer cũng có thể yêu cầu client certificate trong những kiến trúc cần xác thực bằng chứng chỉ, nhưng đây là lựa chọn riêng và phải cấu hình thêm.

~~~mermaid
sequenceDiagram
    participant C as HTTP Client
    participant E as Elasticsearch
    C->>E: ClientHello
    E-->>C: ServerHello + Server Certificate
    C->>C: Kiểm tra CA, thời hạn và SAN
    C->>E: Key exchange / Finished
    E-->>C: Finished
    C->>E: HTTP request trong TLS channel
    E-->>C: HTTP response được mã hóa
~~~

Trong transport mTLS, node nhận kết nối còn yêu cầu node đối diện trình certificate client hợp lệ. Vì vậy, một máy chỉ có thể truy cập được cổng mạng không đồng nghĩa nó có thể tham gia cluster.

## 2. Hai kênh mạng cần bảo vệ

Elasticsearch có hai lớp giao tiếp thường được nhắc đến khi triển khai TLS:

| Kênh | Mục đích | Cổng mặc định thường gặp | Yêu cầu TLS |
|---|---|---:|---|
| HTTP | REST API, Java client, Kibana, Logstash, Beats và ứng dụng khác | 9200 | Khuyến nghị bật HTTPS để bảo vệ client traffic |
| Transport | Giao tiếp nội bộ giữa các node: cluster state, shard, replication và điều phối | 9300 | mTLS cần thiết cho cluster nhiều node chạy production mode |

Các cổng trên là mặc định phổ biến; cấu hình triển khai có thể thay đổi. Hãy dùng địa chỉ và cổng thực tế của cluster.

~~~mermaid
flowchart TB
    subgraph Clients["Ứng dụng và công cụ"]
      A["Java / Spring Data"]
      B["Kibana"]
      C["Logstash / Beats"]
    end
    subgraph Cluster["Elasticsearch cluster"]
      N1["Node 1"]
      N2["Node 2"]
      N3["Node 3"]
      N1 <-->|"Transport mTLS"| N2
      N2 <-->|"Transport mTLS"| N3
      N1 <-->|"Transport mTLS"| N3
    end
    A -->|"HTTPS"| N1
    B -->|"HTTPS"| N2
    C -->|"HTTPS"| N3
~~~

### 2.1. HTTP layer

HTTP layer tiếp nhận các request REST. Nếu chỉ bật xác thực username/password mà vẫn dùng HTTP thuần, thông tin xác thực và dữ liệu có thể bị đọc trên mạng. HTTPS mã hóa toàn bộ nội dung HTTP, bao gồm header Authorization, query và response.

Khi bật HTTP TLS trên Elasticsearch, client phải đổi endpoint từ http sang https và tin cậy CA đã ký certificate của Elasticsearch. Nếu dùng load balancer hoặc reverse proxy, cần xác định TLS kết thúc ở đâu. Nếu proxy kết thúc TLS rồi chuyển tiếp HTTP thuần tới Elasticsearch, đoạn mạng nội bộ đó vẫn phải được bảo vệ bằng mạng riêng hoặc TLS tới backend.

Kibana có hai kết nối độc lập: Kibana gọi Elasticsearch qua HTTP API và trình duyệt gọi Kibana qua HTTP. Cấu hình HTTPS giữa Kibana và Elasticsearch không tự động bật HTTPS cho trình duyệt tới Kibana. Certificate của Kibana HTTP endpoint là một phần cấu hình riêng.

### 2.2. Transport layer

Transport layer dùng cho giao tiếp nội bộ giữa các node Elasticsearch. Nó không phải REST API và không phải kênh để ứng dụng bên ngoài gửi truy vấn. Node trao đổi thông tin cluster, dữ liệu shard và các thông điệp nội bộ qua kênh này.

Với cluster nhiều node chạy production mode, transport TLS là yêu cầu bảo mật cốt lõi. Không được mở cổng transport ra Internet hoặc cho phép các máy không thuộc cluster truy cập tùy ý. Username/password ở HTTP layer không thay thế mTLS ở transport layer.

## 3. Certificate, CA và Subject Alternative Name

Một certificate X.509 thường chứa danh tính chủ thể, public key, thời hạn hiệu lực, thông tin CA ký và các extension như Subject Alternative Name (SAN). Private key tương ứng phải được giữ bí mật.

Các thành phần trong một mô hình PKI:

- **Certificate Authority (CA):** đơn vị ký certificate. Elasticsearch và client tin cậy certificate do CA này phát hành.
- **CA certificate:** phần public của CA, được phân phối tới các bên cần xác minh certificate.
- **Private key của CA:** quyền ký certificate mới. Chỉ hệ thống quản lý PKI được phép giữ khóa này.
- **Node/server certificate:** certificate nhận diện một node hoặc endpoint cụ thể.
- **Private key của node/server:** dùng trong handshake để chứng minh node sở hữu certificate tương ứng.
- **Trust store / certificate authorities:** danh sách CA mà một thành phần tin cậy khi xác minh peer.
- **Key store:** nơi chứa private key cùng certificate của chính thành phần đó, thường ở định dạng PKCS#12 hoặc JKS.

### 3.1. SAN phải khớp với cách client kết nối

Nếu client kết nối bằng tên es-node-1.example.internal, certificate phải có DNS SAN tương ứng. Nếu client kết nối trực tiếp bằng IP, certificate phải có IP SAN khớp. Common Name (CN) không thay thế yêu cầu SAN của các client hiện đại.

Ví dụ một node có thể cần các SAN sau:

~~~text
DNS: es-node-1.example.internal
DNS: es-node-1
IP: 10.20.0.11
~~~

Chỉ thêm những tên và IP thực sự được dùng. Nếu client gọi qua alias load balancer, alias đó cũng phải nằm trong SAN của certificate được trình tại endpoint đó.

### 3.2. verification_mode

Elasticsearch hỗ trợ ba chế độ xác minh certificate ở các TLS client context như transport:

| Giá trị | Kiểm tra | Nhận xét |
|---|---|---|
| **full** | Thời hạn, chuỗi CA tin cậy và hostname/IP khớp SAN | Nên dùng cho triển khai production |
| **certificate** | Certificate hợp lệ và được CA tin cậy ký; không kiểm tra hostname | Dùng khi có lý do rõ ràng, chẳng hạn các node dùng chung certificate |
| **none** | Không xác minh certificate | Làm mất phần lớn lợi ích xác thực của TLS; không dùng trong cấu hình vận hành |

Chọn **full** đồng nghĩa phải chuẩn bị SAN đúng cho từng node. Không nên hạ xuống certificate hoặc none chỉ để bỏ qua lỗi hostname hay CA. Hãy sửa certificate hoặc trust chain để khớp với endpoint.

### 3.3. Chọn CA cho từng mục đích

Với transport layer, nên dùng một CA chuyên dụng cho cluster. Chỉ các node được cấp certificate bởi CA này mới được phép tham gia giao tiếp transport. Không dùng public CA phổ biến cho transport vì mục tiêu ở đây là giới hạn thành viên cluster, không phải công khai danh tính node.

Với HTTP layer, có thể dùng CA nội bộ của tổ chức hoặc CA công khai phù hợp. Nếu client bên ngoài cần truy cập endpoint, certificate phải có SAN đúng và chuỗi tin cậy mà client có thể xác minh.

Không sao chép private key của CA tới mọi node. Node chỉ cần private key và certificate riêng của nó cùng CA certificate để xác minh các node khác. Giữ CA private key trong hệ thống PKI được kiểm soát.

## 4. Kiểm tra cơ chế tự động cấu hình bảo mật

Từ Elasticsearch 8.0, lần khởi động đầu tiên có thể tự động cấu hình bảo mật khi node đáp ứng các điều kiện của security auto configuration. Quy trình này có thể:

- Bật các security features.
- Tạo certificate TLS cho HTTP và transport.
- Ghi cấu hình TLS vào elasticsearch.yml.
- Đặt mật khẩu cho built-in user elastic.
- Tạo enrollment token để kết nối Kibana hoặc node bổ sung.

Quy trình tự động giúp có một điểm khởi đầu an toàn cho cài đặt mới. Tuy nhiên, nó không bật HTTPS cho HTTP endpoint của Kibana; browser-to-Kibana vẫn cần cấu hình riêng.

Nếu cluster đã tồn tại, có cấu hình không tương thích hoặc cần dùng certificate do tổ chức cấp, hãy kiểm tra trạng thái hiện tại và thực hiện cấu hình thủ công theo phiên bản Elasticsearch đang chạy. Không ghi đè certificate hoặc cấu hình hiện có chỉ vì thấy một hướng dẫn auto setup.

## 5. Bật TLS cho giao tiếp giữa các node

Phần này minh họa cluster self-managed với ba node. Ví dụ sử dụng một CA chuyên dụng, certificate riêng cho từng node và hostname verification đầy đủ.

### 5.1. Lập danh sách node và SAN

Giả sử cluster có:

| Node | DNS | IP |
|---|---|---|
| es-node-1 | es-node-1.example.internal | 10.20.0.11 |
| es-node-2 | es-node-2.example.internal | 10.20.0.12 |
| es-node-3 | es-node-3.example.internal | 10.20.0.13 |

Trước khi tạo certificate, xác định các tên mà node thực sự dùng để kết nối. Đảm bảo DNS nội bộ, routing và firewall cho phép các node liên lạc qua transport port.

### 5.2. Tạo CA và certificate cho từng node

Có thể dùng công cụ elasticsearch-certutil đi kèm Elasticsearch. Tạo CA trên một máy quản lý PKI:

~~~bash
bin/elasticsearch-certutil ca --out transport-ca.p12
~~~

Lệnh này tạo PKCS#12 chứa CA certificate và CA private key. Bảo vệ file này như một khóa ký quan trọng; không đưa nó vào thư mục cấu hình của mọi node.

Trích xuất riêng CA certificate dạng PEM để phân phối làm trust anchor:

~~~bash
openssl pkcs12 -in transport-ca.p12 -cacerts -nokeys -out transport-ca.crt
~~~

Lệnh yêu cầu mật khẩu của file PKCS#12. Chỉ phân phối transport-ca.crt tới các node; giữ transport-ca.p12 ở máy PKI để bảo vệ CA private key.

Tạo certificate cho nhiều node:

~~~bash
bin/elasticsearch-certutil cert --ca transport-ca.p12 --multiple --out transport-certs.zip
~~~

Khi công cụ hỏi thông tin từng instance, nhập tên node và các DNS/IP tương ứng trong bảng. Đặt mật khẩu cho keystore node. Gói kết quả chứa certificate và private key riêng cho từng instance.

Nếu tổ chức dùng PKI riêng, có thể tạo CSR bằng công cụ hoặc quy trình PKI của tổ chức, gửi CSR cho CA ký rồi đưa certificate và chain trở lại Elasticsearch. Certificate cuối cùng cần đúng định dạng PEM hoặc PKCS#12 mà cấu hình hỗ trợ.

### 5.3. Cấu hình transport TLS trên từng node

Ví dụ cho node 1 với keystore PKCS#12 riêng và CA certificate ở định dạng PEM:

~~~yaml
cluster.name: orders-production
node.name: es-node-1

xpack.security.transport.ssl:
  enabled: true
  verification_mode: full
  client_authentication: required
  certificate_authorities:
    - certs/transport-ca.crt
  keystore.path: certs/es-node-1.p12
~~~

Node 2 và node 3 dùng cùng cấu hình về CA, verification mode và client authentication, nhưng thay node.name và đường dẫn keystore theo certificate riêng của từng node.

Đặt mật khẩu keystore vào Elasticsearch secure settings:

~~~bash
bin/elasticsearch-keystore add xpack.security.transport.ssl.keystore.secure_password
~~~

Lệnh yêu cầu nhập giá trị tương tác. Nếu dùng truststore PKCS#12 riêng thay cho certificate_authorities, thêm secure setting cho truststore password và cấu hình truststore.path. Không cấu hình đồng thời certificate_authorities và truststore.path trong cùng TLS context.

Một cách cấu hình khác dùng PEM trực tiếp:

~~~yaml
xpack.security.transport.ssl:
  enabled: true
  verification_mode: full
  client_authentication: required
  certificate_authorities:
    - certs/transport-ca.crt
  certificate: certs/es-node-1.crt
  key: certs/es-node-1.key
~~~

Chọn một cách chứa private key và certificate: PEM với key/certificate, hoặc keystore với keystore.path. Không trộn hai cách cho cùng một TLS context.

### 5.4. Vì sao transport cần mTLS?

Khi node 1 kết nối tới node 2:

1. Hai node bắt đầu TLS handshake.
2. Node 2 trình certificate server.
3. Node 1 kiểm tra certificate của node 2: CA, thời hạn và SAN.
4. Node 2 yêu cầu client certificate vì client_authentication là required.
5. Node 1 trình certificate của chính nó.
6. Node 2 kiểm tra certificate node 1 theo CA tin cậy.
7. Khi hai phía xác minh thành công, kết nối transport được mã hóa và xác thực.

Nếu một node không có certificate được CA tin cậy ký, certificate hết hạn hoặc SAN không khớp hostname, handshake có thể thất bại và node không tham gia cluster được.

### 5.5. Lưu ý khi dùng chung certificate

Một số cấu hình đơn giản dùng cùng một certificate/keystore trên mọi node và đặt verification_mode là certificate. Cách này xác minh certificate được tin cậy nhưng không kiểm tra hostname của từng node. Nó cũng biến file certificate dùng chung thành thông tin quyết định quyền tham gia cluster: ai lấy được file có thể giả mạo một node hợp lệ trong phạm vi trust đó.

Với production, ưu tiên certificate riêng cho từng node, SAN chính xác và verification_mode là full. Nếu dùng chung certificate vì giới hạn của môi trường, phải kiểm soát chặt quyền đọc file, quyền truy cập transport network và vòng đời certificate. Cần hiểu rõ hành vi trust trực tiếp của keystore/truststore; certificate được tin cậy trực tiếp có thể không bị từ chối chỉ vì hết hạn như trường hợp xác minh qua CA thông thường.

### 5.6. Khởi động cluster

Transport TLS là thiết lập tĩnh. Khi chuyển một cluster nhiều node đang dùng transport không mã hóa sang transport TLS, các node dùng hai chế độ khác nhau không thể giao tiếp với nhau. Vì vậy cần thực hiện full cluster restart theo quy trình triển khai có kiểm soát:

1. Chuẩn bị certificate, CA và cấu hình cho tất cả node.
2. Xác minh quyền đọc file, đường dẫn, SAN, mật khẩu và cấu hình giống nhau về chính sách.
3. Dừng toàn bộ node theo kế hoạch restart.
4. Bật cấu hình transport TLS trên tất cả node.
5. Khởi động lại cluster và theo dõi log từng node.
6. Xác minh các node gia nhập cluster và cluster health trở lại trạng thái mong muốn.

Đừng bật TLS trên một node rồi để các node còn lại tiếp tục giao tiếp transport plaintext trong một cluster đang hoạt động. Với node mới gia nhập một cluster đã bật TLS, cấp certificate đúng CA và cấu hình TLS trước khi cho node tham gia.

## 6. Bật HTTPS cho Elasticsearch HTTP API

Sau khi transport được bảo vệ, bật HTTP TLS để bảo vệ REST API. Ví dụ dưới đây dùng một PKCS#12 keystore chứa certificate và private key của node.

~~~yaml
xpack.security.http.ssl:
  enabled: true
  keystore.path: certs/http-node-1.p12
~~~

Các setting HTTP TLS là cấu hình tĩnh và cần restart node để có hiệu lực. Với cluster nhiều node, phối hợp lịch restart, load balancer và client để mỗi request đi tới endpoint đang chấp nhận đúng giao thức. Sau khi bật HTTPS, cập nhật toàn bộ REST client dùng endpoint đó sang HTTPS và trust CA tương ứng.

Đặt mật khẩu keystore vào secure settings:

~~~bash
bin/elasticsearch-keystore add xpack.security.http.ssl.keystore.secure_password
~~~

Mỗi node HTTP endpoint cần certificate có SAN khớp tên hoặc IP mà client dùng để kết nối. Có thể dùng công cụ HTTP mode:

~~~bash
bin/elasticsearch-certutil http
~~~

Công cụ hướng dẫn tạo CA hoặc dùng CA có sẵn, tạo certificate cho các node Elasticsearch và cung cấp tệp hướng dẫn đi kèm gói kết quả. Nếu dùng certificate từ PKI tổ chức, hãy bảo đảm certificate chứa đầy đủ SAN, intermediate chain và key usage phù hợp.

Khi HTTP TLS đã bật, REST client phải dùng https. Client cần trust CA certificate đã ký certificate của Elasticsearch. Không cần đưa private key của server cho client.

### 6.1. HTTP TLS và client certificate

HTTP TLS thường dùng xác thực server: Elasticsearch trình certificate, client xác minh CA và SAN. Mặc định HTTP TLS không bắt buộc client trình certificate.

Nếu muốn yêu cầu mTLS trên HTTP endpoint, có thể cấu hình xpack.security.http.ssl.client_authentication với giá trị required và cung cấp CA tin cậy để xác minh client certificate. Khi đó, mọi HTTP client kết nối vào endpoint phải có certificate hợp lệ. Đây là thay đổi ảnh hưởng trực tiếp tới tất cả client; chỉ bật khi đã thiết kế và kiểm thử đầy đủ cách cấp, phân phối, thu hồi và xoay vòng client certificate.

## 7. Cấu hình client tin cậy CA

### 7.1. Kiểm tra bằng curl

Giả sử client có CA certificate ở certs/http-ca.crt:

~~~bash
curl --cacert certs/http-ca.crt \
  -u elastic \
  https://es-node-1.example.internal:9200/
~~~

curl với tùy chọn -u elastic sẽ yêu cầu nhập mật khẩu. Không đưa mật khẩu thật vào lịch sử shell hoặc file script. Certificate server phải có DNS SAN khớp với hostname trong URL.

Không dùng -k hoặc --insecure làm cách sửa lỗi thường trực. Tùy chọn này bỏ qua xác minh certificate, khiến client không còn xác thực chắc chắn endpoint đang kết nối.

### 7.2. Cấu hình Kibana kết nối Elasticsearch

Kibana hoạt động như một HTTP client khi gọi Elasticsearch. Cấu hình cần endpoint HTTPS và CA certificate:

~~~yaml
elasticsearch.hosts:
  - https://es-node-1.example.internal:9200
  - https://es-node-2.example.internal:9200
elasticsearch.ssl.certificateAuthorities:
  - /etc/kibana/certs/http-ca.crt
~~~

Kibana phải tin cậy CA của Elasticsearch. Nếu Elasticsearch dùng CA khác cho monitoring cluster, cấu hình trust tương ứng cho endpoint monitoring.

Để bảo vệ trình duyệt kết nối tới Kibana, cần bật TLS server riêng trong Kibana:

~~~yaml
server.ssl.enabled: true
server.ssl.certificate: /etc/kibana/certs/kibana.crt
server.ssl.key: /etc/kibana/certs/kibana.key
~~~

Certificate Kibana phải có SAN khớp hostname người dùng nhập trên trình duyệt. Browser cũng cần tin cậy CA ký certificate đó.

### 7.3. Java client và Spring

Java client phải kết nối bằng HTTPS và trust CA ký certificate HTTP của Elasticsearch. Nếu CA đã được thêm vào trust store mà JVM sử dụng, ứng dụng có thể sử dụng trust store đó. Nếu dùng trust store riêng cho ứng dụng, tạo nó từ CA certificate:

~~~bash
keytool -importcert \
  -alias elasticsearch-http-ca \
  -file http-ca.crt \
  -keystore es-http-truststore.p12 \
  -storetype PKCS12
~~~

Sau đó cấu hình Java runtime hoặc SSL context của HTTP client để dùng trust store này. Ví dụ JVM có thể nhận đường dẫn trust store qua cấu hình triển khai:

~~~text
-Djavax.net.ssl.trustStore=/etc/myapp/certs/es-http-truststore.p12
-Djavax.net.ssl.trustStoreType=PKCS12
~~~

Mật khẩu trust store phải được cung cấp qua secret manager hoặc cơ chế bảo mật của môi trường chạy. Không commit file chứa mật khẩu hoặc private key vào repository.

Với Spring Data Elasticsearch, cấu hình URI HTTPS và SSL trust trong HTTP client được Spring Boot/Spring Data đang dùng. API cấu hình SSL thay đổi theo phiên bản; hãy đối chiếu tài liệu đúng phiên bản trước khi áp dụng. Không tắt hostname verification để làm cho kết nối hoạt động.

## 8. TLS protocol và cipher suite

TLS protocol và cipher suite được hỗ trợ phụ thuộc vào phiên bản JDK/JVM mà Elasticsearch đang chạy. Chọn chính sách theo tiêu chuẩn bảo mật của tổ chức và ma trận hỗ trợ của JDK.

Các nguyên tắc thực hành:

- Chỉ cho phép phiên bản TLS còn được hỗ trợ và được chính sách bảo mật chấp thuận; thông thường nên dùng TLS 1.2 trở lên, và TLS 1.3 khi môi trường hỗ trợ.
- Loại bỏ SSLv3, TLS 1.0 và TLS 1.1 theo chính sách hiện hành.
- Không sao chép danh sách cipher suite từ một máy khác mà không kiểm tra JDK.
- Tránh cipher suite yếu hoặc đã bị loại khỏi chuẩn nội bộ.
- Nếu bật FIPS mode, kiểm tra thêm giới hạn provider và protocol tương thích.

Không cần tự đặt cipher suite nếu bộ mặc định của JDK/Elasticsearch đã đáp ứng chính sách. Mọi thay đổi protocol/cipher thường là cấu hình tĩnh và cần được kiểm thử trước khi triển khai.

## 9. Bảo vệ private key và secure settings

Certificate có thể công khai để xác minh; private key thì không. Một số nguyên tắc:

- Chỉ tài khoản hệ điều hành chạy Elasticsearch được đọc private key hoặc keystore cần thiết.
- Không đặt private key CA trên node Elasticsearch.
- Dùng quyền file hạn chế, ví dụ owner là tài khoản dịch vụ và group phù hợp.
- Không commit file .key, .p12, password hoặc secret vào Git.
- Đặt password của keystore/truststore trong Elasticsearch keystore bằng elasticsearch-keystore.
- Sao lưu CA private key và thông tin PKI trong hệ thống bảo mật riêng, có kiểm soát truy cập.
- Theo dõi quyền truy cập và lịch sử thay đổi certificate.

Các giá trị secure settings không nên được ghi trực tiếp vào elasticsearch.yml. File cấu hình thông thường có thể được đọc bởi công cụ quản trị hoặc hệ thống triển khai; secure settings được lưu riêng trong Elasticsearch keystore tại node. Bảo vệ file keystore bằng quyền hệ thống và password nếu môi trường yêu cầu.

## 10. Kiểm tra cấu hình sau khi bật TLS

### 10.1. Kiểm tra HTTP endpoint

Gọi REST API bằng HTTPS và CA đúng:

~~~bash
curl --cacert certs/http-ca.crt \
  -u elastic \
  https://es-node-1.example.internal:9200/
~~~

Nếu request thành công và client không báo lỗi xác minh certificate, đường HTTP TLS đã hoạt động cho endpoint đó.

Có thể kiểm tra handshake chi tiết bằng OpenSSL:

~~~bash
openssl s_client \
  -connect es-node-1.example.internal:9200 \
  -servername es-node-1.example.internal \
  -verify_hostname es-node-1.example.internal \
  -CAfile certs/http-ca.crt \
  -verify_return_error
~~~

Kiểm tra SAN, issuer và thời hạn certificate:

~~~bash
openssl x509 -in certs/http-node-1.crt \
  -noout -subject -issuer -dates -ext subjectAltName
~~~

### 10.2. Kiểm tra transport và trạng thái cluster

Sau khi restart, xác minh cluster có đủ node:

~~~http
GET /_cat/nodes?v
GET /_cluster/health
GET /_nodes/transport?filter_path=nodes.*.name,nodes.*.transport_address
~~~

Kiểm tra thời hạn certificate đang được Elasticsearch sử dụng:

~~~http
GET /_ssl/certificates
~~~

API này trả thông tin certificate và thời hạn hiệu lực. Quyền truy cập API phụ thuộc cấu hình bảo mật và phiên bản. Kết hợp kết quả API với log node để xác nhận không có handshake failure hoặc lỗi trust.

### 10.3. Những gì cần xác nhận

| Kiểm tra | Kết quả mong đợi |
|---|---|
| HTTP URL | Client dùng HTTPS, không còn gọi endpoint plaintext ngoài kế hoạch |
| CA chain | Client xác minh được certificate bằng CA tin cậy |
| SAN | DNS/IP trong URL khớp SAN của certificate |
| Transport | Các node xác minh được certificate của nhau |
| Cluster membership | Tất cả node dự kiến đã tham gia cluster |
| Cluster health | Trở lại trạng thái mong muốn sau rollout |
| Certificate expiry | Thời hạn còn đủ dài và có kế hoạch gia hạn |
| Secret storage | Password keystore nằm trong secure settings |
| Network | Transport port chỉ cho phép các node hợp lệ truy cập |

## 11. Gia hạn và xoay vòng certificate

Certificate có thời hạn. Nếu để certificate hết hạn, HTTP client có thể từ chối kết nối và các node có thể không bắt tay TLS được sau khi reconnect hoặc restart. Vì vậy, quản lý certificate là một công việc vận hành định kỳ.

### 11.1. Theo dõi thời hạn

Có thể xem certificate đang được Elasticsearch nạp:

~~~http
GET /_ssl/certificates
~~~

Với PEM file, OpenSSL có thể đọc ngày hết hạn:

~~~bash
openssl x509 -in node.crt -noout -enddate
~~~

Đặt cảnh báo trước thời hạn hết hạn đủ lâu để tạo certificate, phân phối trust và triển khai thay đổi. Đừng đợi tới ngày cuối cùng mới xoay vòng.

### 11.2. Thay certificate nhưng giữ nguyên CA

Nếu CA hiện tại vẫn tin cậy và còn hạn, có thể cấp certificate mới cho node bằng chính CA đó. Với mỗi node:

1. Tạo certificate mới, SAN giữ đúng các DNS/IP client và node sử dụng.
2. Cập nhật file certificate/keystore trên node.
3. Nếu thay đổi cấu hình hoặc password secure setting, lên kế hoạch rolling restart.
4. Nếu chỉ thay nội dung file tại cùng đường dẫn, Elasticsearch có thể tự reload SSL resources; vẫn phải xác minh handshake mới và kết nối mới.
5. Theo dõi cluster, HTTP client, Kibana và log sau khi đổi.

Elasticsearch tự theo dõi các file SSL được cấu hình và có thể reload khi nội dung thay đổi. Tuy nhiên, thay certificate không buộc mọi kết nối đang tồn tại phải handshake lại. Một node có thể vẫn hoạt động nhờ kết nối cũ trong khi kết nối mới sẽ thất bại. Vì vậy, rolling restart có kiểm soát thường an toàn và dễ xác minh hơn.

### 11.3. Thay CA

Thay CA cần lập kế hoạch cho cả node và client. Nếu chuyển thẳng certificate sang CA mới trong khi peer chưa tin CA đó, TLS handshake sẽ thất bại.

Quy trình chuyển CA thường gồm hai giai đoạn:

1. **Mở rộng trust:** phân phối CA mới tới tất cả node và client cần xác minh certificate, đồng thời vẫn giữ CA cũ trong danh sách trust.
2. **Thay certificate:** cấp và triển khai certificate mới được CA mới ký, xác minh mọi kết nối, sau đó mới loại bỏ CA cũ khỏi trust.

Thứ tự triển khai cụ thể phụ thuộc việc thay CA cho transport hay HTTP, cách lưu trust store và khả năng rolling restart của cluster. Với HTTP, cần cập nhật trust cho Kibana, Java client, Logstash, Beats và các tích hợp khác. Với transport, mọi node phải tin CA mới trước khi certificate node được chuyển sang CA mới.

Nếu CA cũ bị lộ private key, đây là sự cố trust chứ không chỉ là gia hạn định kỳ. Cần đánh giá phạm vi ảnh hưởng, thay CA và certificate liên quan, giới hạn kết nối mạng và xử lý theo quy trình incident response của tổ chức.

## 12. Triển khai thay đổi an toàn

TLS ảnh hưởng tới mọi kết nối qua endpoint được bảo vệ. Trước khi triển khai, cần lập danh sách client và node để tránh bỏ sót:

- Elasticsearch nodes và transport connections.
- Java API Client, Spring Data Elasticsearch và ứng dụng REST.
- Kibana, Logstash, Beats, Elastic Agent và monitoring exporters.
- Load balancer, reverse proxy, health check và công cụ quản trị.
- Snapshot/restore tooling hoặc các job tự động gọi REST API.

Một kế hoạch triển khai nên có:

1. Sơ đồ luồng kết nối và danh sách hostname/IP.
2. CA, certificate, SAN, thời hạn và người chịu trách nhiệm gia hạn.
3. Danh sách trust store phải cập nhật.
4. Kế hoạch restart/rolling restart và điều kiện dừng triển khai.
5. Kiểm tra sức khỏe cluster và các client sau từng giai đoạn.
6. Kế hoạch quay lui có kiểm soát, bao gồm certificate cũ còn hiệu lực và trust cần thiết.

Không xóa CA cũ hoặc certificate cũ ngay sau khi chép file mới. Chỉ thu hồi trust cũ sau khi đã xác minh các thành phần liên quan sử dụng certificate mới thành công.

## 13. Chẩn đoán lỗi TLS thường gặp

| Triệu chứng | Nguyên nhân thường gặp | Hướng xử lý |
|---|---|---|
| PKIX path building failed hoặc unable to find valid certification path | Client không có CA phù hợp, thiếu intermediate certificate hoặc trust store sai | Kiểm tra issuer/chain và cập nhật CA đúng vào trust store |
| No subject alternative DNS name matching | Hostname trong URL không nằm trong SAN | Dùng hostname đúng hoặc cấp lại certificate với SAN tương ứng |
| certificate expired | Certificate hết hạn hoặc thời gian hệ thống sai | Kiểm tra clock và ngày hiệu lực; cấp certificate mới |
| bad certificate hoặc unknown ca ở transport | Node không tin CA của peer hoặc certificate không hợp lệ | Kiểm tra CA, chain, keystore và client certificate |
| Received plaintext http traffic on an https channel | Client gửi HTTP tới cổng đã bật HTTPS | Đổi endpoint sang HTTPS và cấu hình trust CA |
| NotSslRecordException hoặc handshake lỗi protocol | Sai cổng, client/server không thống nhất TLS hoặc proxy chuyển tiếp sai | Xác minh endpoint, cổng, TLS termination và cấu hình proxy |
| Node không gia nhập cluster sau khi bật TLS | Certificate/SAN/CA không khớp hoặc node còn cấu hình transport plaintext | So sánh cấu hình từng node, kiểm tra log handshake và bảo đảm mọi node dùng cùng chính sách TLS |
| HTTP client kết nối được một lúc rồi lỗi sau restart | Certificate mới chưa đúng hoặc chỉ các kết nối cũ còn tồn tại | Tạo kết nối mới sau thay đổi, kiểm tra log và xác minh certificate thực tế |

Khi điều tra, không tắt certificate verification để che lỗi. Lấy thông tin từ log Elasticsearch, log client, certificate chain, SAN và thời hạn để xác định chính xác nguyên nhân.

## 14. Phân biệt các lỗi cấu hình phổ biến

**Bật transport TLS nhưng quên HTTP TLS.** Node giao tiếp nội bộ an toàn, nhưng REST client vẫn có thể gửi dữ liệu qua HTTP thuần. Hai kênh cần cấu hình độc lập.

**Bật HTTP TLS nhưng bỏ qua transport TLS.** Client truy cập REST API qua HTTPS, nhưng cluster nhiều node vẫn có thể trao đổi dữ liệu nội bộ không được mã hóa và xác thực bằng certificate. Cần bảo vệ transport.

**Cài CA vào node thay vì cài CA vào client.** Elasticsearch server cần private key và certificate của nó; client cần CA certificate để xác minh server. Đưa private key server hoặc CA cho client là sai mô hình.

**Dùng hostname không có trong SAN.** Certificate có thể được CA tin cậy ký nhưng vẫn không hợp lệ cho hostname client gọi. verification_mode full kiểm tra cả hostname.

**Dùng chung certificate node mà không đánh giá rủi ro.** Một file dùng chung có thể trở thành credential tham gia cluster. Certificate riêng theo node cho phép giới hạn danh tính và thay thế từng node.

**Quên cập nhật trust ở client.** Elasticsearch đã chuyển sang certificate mới nhưng Kibana hoặc ứng dụng vẫn chỉ tin CA cũ. Kết quả là client không thể kết nối.

**Dùng verification_mode none hoặc curl -k trong production.** Những tùy chọn này bỏ qua kiểm tra certificate và mở đường cho giả mạo endpoint.

**Không theo dõi expiry.** Certificate hết hạn có thể làm gián đoạn kết nối khi tạo handshake mới hoặc restart node. Phải có cảnh báo và lịch gia hạn.

## 15. Bài thực hành: bảo vệ cluster ba node

### Mục tiêu

Thiết lập transport mTLS giữa ba node, bật HTTPS cho REST API và xác minh một client chỉ kết nối khi trust đúng CA.

### Chuẩn bị

- Một cluster self-managed ba node với DNS/IP ổn định.
- Quyền quản trị Elasticsearch và quyền triển khai certificate trên từng máy.
- Công cụ elasticsearch-certutil, elasticsearch-keystore, curl và OpenSSL.
- Một CA chuyên dụng cho transport và một CA phù hợp cho HTTP.

### Các bước thực hiện

1. Ghi lại node name, DNS, IP và transport port của ba node.
2. Tạo transport CA và certificate riêng cho từng node, có SAN khớp DNS/IP.
3. Phân phối node keystore và CA certificate công khai tới đúng node; giữ CA private key ở máy PKI.
4. Cấu hình transport TLS với enabled: true, verification_mode: full và client_authentication: required.
5. Đưa password keystore vào Elasticsearch keystore, kiểm tra quyền đọc file.
6. Thực hiện full cluster restart theo kế hoạch.
7. Xác minh ba node đã tham gia cluster, cluster health ổn định và log không còn handshake error.
8. Tạo HTTP certificate cho từng node, bật HTTP TLS và đặt password trong secure settings.
9. Cập nhật client để dùng HTTPS và trust HTTP CA.
10. Dùng curl với CA đúng để gọi REST API; sau đó thử dùng CA sai để xác nhận client từ chối certificate.
11. Kiểm tra ngày hết hạn bằng _ssl/certificates và tạo cảnh báo gia hạn.

### Kết quả mong đợi

- Ba node thiết lập transport connection qua mTLS.
- REST API chỉ được client gọi qua HTTPS theo cấu hình đã triển khai.
- Client tin CA đúng kết nối thành công.
- Client không tin CA hoặc dùng hostname sai nhận lỗi xác minh certificate.
- Password và private key không xuất hiện trong repository hoặc log.

### Thử nghiệm lỗi có kiểm soát

Trong môi trường lab, thử từng tình huống riêng:

- Dùng hostname không có trong SAN.
- Dùng CA không được tin cậy.
- Dùng certificate hết hạn trong môi trường cô lập.
- Gửi HTTP plaintext tới HTTPS endpoint.
- Cấu hình một node dùng CA khác để quan sát lỗi mTLS.

Ghi lại thông báo lỗi và cách khắc phục. Không thực hiện các thử nghiệm làm mất quorum hoặc gây gián đoạn cluster production.

## 16. Checklist trước khi đưa vào vận hành

- [ ] HTTP TLS được bật cho REST endpoint cần bảo vệ.
- [ ] Transport TLS và mTLS được bật cho cluster nhiều node.
- [ ] Transport CA chuyên dụng và certificate riêng cho từng node.
- [ ] SAN chứa đúng DNS/IP được dùng trong kết nối.
- [ ] verification_mode full được giữ cho transport.
- [ ] Client trust CA đúng và dùng HTTPS.
- [ ] Kibana-to-Elasticsearch và browser-to-Kibana được cấu hình riêng.
- [ ] Password keystore được lưu trong Elasticsearch secure settings.
- [ ] Private key có quyền file hạn chế và không nằm trong Git.
- [ ] Transport port chỉ cho phép các node hợp lệ truy cập.
- [ ] Đã kiểm tra handshake, cluster membership và cluster health.
- [ ] Có theo dõi thời hạn certificate và kế hoạch xoay vòng.
- [ ] Có kế hoạch cập nhật trust khi thay CA.

## 17. Tài liệu tham khảo

- [Set up transport TLS](https://www.elastic.co/docs/deploy-manage/security/set-up-basic-security) — tạo CA, cấp certificate node và cấu hình mTLS.
- [Set up HTTPS in Elasticsearch](https://www.elastic.co/docs/deploy-manage/security/set-up-basic-security-plus-https) — bật HTTP TLS và cấu hình Kibana tin cậy CA của Elasticsearch.
- [Security settings in Elasticsearch](https://www.elastic.co/docs/reference/elasticsearch/configuration-reference/security-settings) — danh sách TLS settings cho HTTP và transport, secure settings và verification mode.
- [elasticsearch-certutil](https://www.elastic.co/docs/reference/elasticsearch/command-line-tools/certutil) — tạo CA, certificate, CSR và bundle certificate.
- [Update TLS certificates](https://www.elastic.co/docs/deploy-manage/security/updating-certificates) — gia hạn, thay certificate và reload tài nguyên TLS.
- [TLS encryption for cluster communications](https://www.elastic.co/docs/deploy-manage/security/secure-cluster-communications) — tổng quan các kênh giao tiếp và khác biệt giữa deployment types.

Tên setting và quy trình có thể khác theo phiên bản Elasticsearch hoặc loại triển khai. Khi vận hành, hãy đối chiếu tài liệu đúng phiên bản và mô hình triển khai đang sử dụng.
