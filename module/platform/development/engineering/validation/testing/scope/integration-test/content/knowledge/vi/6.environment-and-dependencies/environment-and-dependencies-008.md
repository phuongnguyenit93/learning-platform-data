# Quản lý proxy, DNS, TLS và kết nối nội bộ giữa container

## 1. Vì sao kết nối của môi trường test cần được thiết kế?

Một bộ integration test có thể chạy ổn trên máy cá nhân nhưng liên tục thất bại trên CI với `UnknownHostException`, `Connection refused`, `SSLHandshakeException` hoặc timeout. Những lỗi này không nhất thiết nằm trong logic nghiệp vụ: ứng dụng có thể đang gọi sai địa chỉ mạng, đi qua proxy không mong muốn, tin cậy sai chứng chỉ TLS hoặc khởi chạy trước khi dependency sẵn sàng.

Trong module **VALIDATION_TESTING_SCOPE_INTEGRATION_TEST**, mục tiêu là học thiết kế kiểm thử tích hợp để xác minh tương tác thật giữa **API, service, database, messaging và phụ thuộc bên ngoài**. Ta thực hành với **JUnit 5**, **Spring TestContext**, **Testcontainers**, fixture, transaction và cô lập dữ liệu, hướng đến bộ test ổn định trong CI. Bài thuộc chương **Môi trường và dependency** này tập trung vào phần kết nối: **proxy, DNS, TLS và đường mạng giữa các container**.

Sau bài học, bạn có thể:

- Xác định được địa chỉ đúng khi chương trình test chạy trên host, trong container hoặc khi container gọi ngược về một stub trên host.
- Phân biệt **container port**, **mapped host port**, **network alias** và **địa chỉ broker quảng bá cho client**.
- Cấu hình proxy và bypass cho các dependency nội bộ mà không bỏ qua chính sách mạng của môi trường.
- Kiểm tra TLS trust chain, hostname verification và mTLS trong test bằng cấu hình có thể tái hiện.
- Dùng Testcontainers, Spring TestContext và JUnit để kiểm chứng HTTP/DNS thật, thay vì che mọi vấn đề bằng mock.
- Xây dựng quy trình chẩn đoán và ma trận thử nghiệm để giảm lỗi ngẫu nhiên trong CI.

**Quy tắc cốt lõi:** trước khi viết một URL, hãy trả lời câu hỏi **“Client thực sự chạy ở đâu, và DNS/port này được nhìn từ nơi đó như thế nào?”**.

## 2. Bản đồ mạng của một bài kiểm thử tích hợp

Giả sử có ứng dụng Order, PostgreSQL, Kafka và Inventory API. Trong test, PostgreSQL/Kafka/Inventory có thể chạy bằng Testcontainers; JVM chứa JUnit và ứng dụng Spring Boot có thể chạy trực tiếp trên host hoặc trong một container khác. Hai cách tổ chức này **không dùng chung một bộ hostname**.

```mermaid
flowchart TB
    subgraph Host["Máy chạy JUnit / CI runner"]
        JT["JUnit + Spring Boot JVM"]
        PT["Mapped ports ngẫu nhiên"]
    end
    subgraph Net["Docker network: integration-net"]
        APP["App container (nếu có)"]
        DB[("postgres:5432")]
        K["Kafka broker"]
        INV["inventory:8080"]
    end
    JT -->|"localhost / Docker host + mapped port"| PT
    PT --> DB
    PT --> K
    PT --> INV
    APP -->|"postgres:5432"| DB
    APP -->|"inventory:8080"| INV
    APP -->|"Kafka internal listener"| K
```

| Client thực thi ở đâu? | Đích cần gọi | Cách lấy địa chỉ phù hợp | Vì sao? |
| --- | --- | --- | --- |
| JUnit/Spring JVM trên host | PostgreSQL Testcontainer | `postgres.getJdbcUrl()` | Testcontainers trả hostname và **mapped host port** cho JVM |
| JVM trên host | HTTP container Inventory | `http://` + `inventory.getHost()` + `:` + `inventory.getMappedPort(8080)` | Port container được publish ra host với port thay đổi |
| App trong container cùng Docker network | PostgreSQL container | `jdbc:postgresql://postgres:5432/orders` | Container dùng **network alias** và **container port** |
| App trong container cùng Docker network | Inventory container | `http://inventory:8080` | DNS nội bộ Docker phân giải alias trong cùng network |
| Container gọi HTTP stub đang chạy trên host | WireMock trên host | `http://host.testcontainers.internal:<port>` sau khi expose host port | `localhost` trong container là chính container đó |
| JVM trên host | Kafka Testcontainer | Bootstrap từ `kafka.getBootstrapServers()` | Cần địa chỉ broker được quảng bá đúng cho host client |
| App container | Kafka container | Listener nội bộ được cấu hình và quảng bá đúng | Kafka trả metadata chứa địa chỉ broker, không chỉ dùng bootstrap lần đầu |

Ví dụ `postgres`, `inventory`, `orders` trong bảng là những alias/database minh họa, không phải hostname mặc định của mọi Testcontainer. Với mỗi dependency, cần nhìn vào cách tạo network, alias, exposed port và đặc tính client.

### 2.1. Hai ý nghĩa hoàn toàn khác của localhost

`localhost` hoặc `127.0.0.1` biểu thị **loopback của nơi chương trình đang chạy**:

- Spring Boot chạy trong JVM trên host: `localhost` trỏ về host.
- Spring Boot chạy bên trong container `orders-app`: `localhost` trỏ về **chính** `orders-app`, không phải container PostgreSQL hoặc Inventory.
- Một container phụ trợ dùng `localhost:8080` sẽ kết nối với chính nó; để gọi `inventory`, cần hostname/alias `inventory` và port nội bộ của Inventory.

Không dùng địa chỉ IP cụ thể của container từ `docker inspect` làm cấu hình lâu dài. IP có thể đổi khi container được tạo lại, và có thể không truy cập được từ môi trường dùng Docker remote.

### 2.2. Container port và mapped host port

Giả sử HTTP container lắng nghe cổng `8080` và Testcontainers ánh xạ ra cổng `32781` trên Docker host:

```text
Từ JVM trên host:       http://<docker-host>:32781
Từ container cùng mạng: http://inventory:8080
```

Giá trị `32781` chỉ là ví dụ. Luôn dùng API `getMappedPort(8080)` **sau khi container khởi động**; `getHost()` cung cấp địa chỉ host phù hợp với Docker runtime mà Testcontainers đang dùng. Không tự giả định Docker host luôn là `localhost` trên CI.

## 3. Chọn topology ổn định trước khi viết code

Ba cách bố trí phổ biến:

| Kiểu test | Ứng dụng chạy ở đâu? | Dependency ở đâu? | Khi nào nên dùng? |
| --- | --- | --- | --- |
| Spring test trên host | JVM của JUnit | Testcontainers, HTTP stub | Test persistence, API/service, Kafka client từ JVM |
| Toàn bộ ứng dụng trong container | Container cùng Docker network | Các container khác | Kiểm chứng cấu hình container, DNS nội bộ, TLS và đường runtime giống môi trường triển khai |
| Kết hợp container và host stub | App trong container | Một số dependency trong container, một HTTP stub trên host | Test client container gọi server giả lập, fault injection hoặc debugging |

Ưu tiên topology **đơn giản nhất vẫn kiểm chứng được ranh giới cần học**. Nếu mục tiêu là mapping SQL, một JVM + PostgreSQL Testcontainers thường đủ; nếu muốn kiểm tra DNS service name hoặc cấu hình proxy của app container thì phải cho **client chạy trong container**.

Cần viết rõ topology trong mô tả lớp test hoặc fixture hạ tầng. Một bài test tên `ContainerToContainerDnsIT` phải thực sự phát request **từ một container**; gọi HTTP từ JUnit trên host không chứng minh hostname `inventory` phân giải được bên trong Docker network.

## 4. Docker network, alias và service discovery

Các container dùng cùng một **user-defined Docker network** có thể truy cập nhau qua alias được đăng ký trong mạng đó. Với Testcontainers Java, ta có thể tạo `Network`, gắn các container bằng `withNetwork(network)` và định danh bằng `withNetworkAliases("inventory")`.

### 4.1. Test JUnit chứng minh container thực gọi được container khác

Ví dụ sau dùng WireMock làm server Inventory và Alpine làm client kiểm tra DNS/HTTP. Những image/tag là ví dụ cần được quản lý phiên bản theo build của dự án; imports JUnit, AssertJ và Testcontainers được lược bỏ:

```java
@Test
void givenSharedDockerNetwork_whenCallingInventoryAlias_thenHttpSucceeds()
        throws Exception {
    try (Network network = Network.newNetwork();
         GenericContainer<?> inventory =
             new GenericContainer<>(
                 DockerImageName.parse("wiremock/wiremock:3.10.0")
             )
                 .withNetwork(network)
                 .withNetworkAliases("inventory")
                 .withExposedPorts(8080)
                 .waitingFor(
                     Wait.forHttp("/__admin/mappings")
                         .forPort(8080)
                         .forStatusCode(200)
                 );
         GenericContainer<?> probe =
             new GenericContainer<>(
                 DockerImageName.parse("alpine:3.20")
             )
                 .withNetwork(network)
                 .withCommand("sh", "-c", "sleep 3600")) {

        inventory.start();
        probe.start();

        var response = probe.execInContainer(
            "wget", "-q", "-O", "-",
            "http://inventory:8080/__admin/mappings"
        );

        assertThat(response.getExitCode()).isZero();
        assertThat(response.getStdout()).contains("mappings");
    }
}
```

Kết quả PASS chứng minh: container client có thể phân giải `inventory`, thiết lập kết nối TCP tới port `8080` và lấy HTTP response từ một container khác **cùng network**. Test không tự chứng minh HTTPS, proxy hoặc application Order đã cấu hình đúng. Hai phần đó cần các test khác.

`try-with-resources` dừng client và server trước khi đóng network. Trong suite lớn, có thể tạo fixture dùng chung network/container theo vòng đời class thay vì khởi động lại cho mỗi method; khi đó phải cô lập dữ liệu, stub state và tránh để các test song song tranh tài nguyên.

### 4.2. JVM trên host gọi cùng container như thế nào?

Một khi `inventory.start()` thành công, HTTP client trong host JVM dùng:

```java
String baseUrl = "http://" + inventory.getHost()
    + ":" + inventory.getMappedPort(8080);

String mappingsUrl = baseUrl + "/__admin/mappings";
// Gọi bằng RestClient, HttpClient hoặc client có sẵn trong test.
```

Địa chỉ trên có ý nghĩa **từ host JVM**. Không copy nguyên `baseUrl` này vào cấu hình của application container rồi mặc định nó sẽ hoạt động; container app cần một endpoint reachable từ network của chính nó.

### 4.3. Tên service của Docker Compose

Khi dùng Compose với các service `order-app`, `postgres`, `inventory` trên cùng network do Compose tạo, service thường được phân giải qua tên service. Ví dụ minh họa:

```yaml
services:
  postgres:
    image: postgres:16-alpine
    environment:
      POSTGRES_DB: orders
      POSTGRES_USER: integration
      POSTGRES_PASSWORD: integration-only
  inventory:
    image: wiremock/wiremock:3.10.0
  order-app:
    image: orders-app:integration-test
    environment:
      SPRING_DATASOURCE_URL: jdbc:postgresql://postgres:5432/orders
      INVENTORY_BASE_URL: http://inventory:8080
```

Đây là ví dụ topology, giả định đã xây image `orders-app:integration-test`. Trong triển khai thực tế cần bổ sung healthcheck/readiness, credentials phù hợp môi trường test và cấu hình app. **Thứ tự container được tạo không tự chứng minh dependency đã nhận kết nối.** Cần wait strategy/healthcheck đúng dịch vụ và retry khi khởi động trong giới hạn hợp lý.

### 4.4. Từ container gọi dịch vụ trên host

Nếu HTTP stub chạy trong JUnit JVM, còn app chạy trong container, cách được Testcontainers hỗ trợ là:

```java
// WireMockServer stub đã start và đang listen trên một port.
int stubPort = inventoryStub.port();

// Gọi trước khi khởi động container cần dùng địa chỉ host.
Testcontainers.exposeHostPorts(stubPort);

String containerSideUrl =
    "http://host.testcontainers.internal:" + stubPort;

// Truyền containerSideUrl vào cấu hình Inventory client của app container.
```

`host.testcontainers.internal` là đường đi do Testcontainers cung cấp khi expose cổng host cho container; không đồng nhất với `host.docker.internal` vốn tùy môi trường Docker và hệ điều hành. Nếu app chạy trực tiếp trên host, chỉ cần dùng `inventoryStub.baseUrl()`; không cần đường container → host.

## 5. DNS nội bộ: phát hiện lỗi tại đúng nơi xảy ra

**DNS là thuộc tính của phía client và network namespace.** Host OS có thể không biết hostname `inventory`, trong khi container cùng mạng phân giải được. Ngược lại, container có thể không phân giải được tên của dịch vụ nội bộ doanh nghiệp vì chính sách DNS hoặc proxy.

Các lỗi phổ biến:

| Triệu chứng | Nguyên nhân khả dĩ | Kiểm tra đầu tiên |
| --- | --- | --- |
| `UnknownHostException: inventory` trong JVM trên host | Alias `inventory` chỉ thuộc Docker network | Xác nhận app chạy host hay container, dùng mapped host address |
| Container không phân giải `inventory` | Không cùng network, alias sai, container đích chưa tham gia mạng | Kiểm tra network membership và alias |
| Container phân giải được nhưng TCP từ chối | Sai port nội bộ hoặc process chưa listen | Kiểm tra `container port`, bind address, readiness |
| Container phân giải tên khác localhost nhưng timeout | Network path, firewall, proxy, service không trả | Kiểm tra đường từ chính container client |
| Host truy cập được HTTPS nhưng container báo DNS lỗi | Resolver/config khác giữa host và Docker | Chạy DNS probe trong cùng network với app |

### 5.1. Thử DNS và HTTP từ một container chẩn đoán

Các lệnh sau là ví dụ cho một **container công cụ** đã cùng network với app, không yêu cầu image production tự cài sẵn `curl`/`nslookup`:

```sh
nslookup inventory
nslookup postgres
wget -S -O - http://inventory:8080/__admin/mappings
```

Nếu một image không chứa những công cụ đó, dùng một container debug nhỏ cùng network; không sửa image production chỉ để đáp ứng lệnh chẩn đoán. Quan sát cả DNS lookup và kết quả kết nối TCP/HTTP vì `nslookup` thành công **không chứng minh** port hoặc service đã sẵn sàng.

### 5.2. Alias, localhost và tên dùng trong TLS

Nếu URL nội bộ là `https://inventory:8443`, chứng chỉ server cần có tên DNS `inventory` trong **Subject Alternative Name (SAN)** hoặc một tên khác đúng với hostname thực tế đang dùng. DNS phân giải thành công nhưng hostname không khớp SAN vẫn khiến TLS handshake thất bại. Không thay thế việc cấp đúng chứng chỉ bằng cách tắt hostname verification.

### 5.3. DNS cache và dịch vụ được tạo lại

Container hoặc service có thể được tạo lại và nhận IP khác. Client phải kết nối qua hostname/alias ổn định; DNS cache và connection pool cần có hành vi hợp lý khi endpoint đổi. Khi debug lỗi “lúc được lúc không”, kiểm tra cả connection pool giữ socket cũ, thời gian cache DNS của runtime/client và readiness sau restart, thay vì hardcode IP mới để chữa tạm.

## 6. Quản lý proxy: ai đang dùng proxy và khi nào?

Trong môi trường doanh nghiệp, proxy thường dùng cho lưu lượng outbound. Nhưng các phụ thuộc của integration test có thể ở trong Docker network hoặc host; nếu cấu hình proxy thiếu bypass, request `http://inventory:8080` có thể bị gửi ra proxy ngoài, nơi không biết hostname nội bộ `inventory`.

Phải phân biệt **ba lớp cấu hình khác nhau**:

1. **Docker daemon/engine hoặc container runtime:** có thể dùng proxy để tải image, registry và các yêu cầu của daemon. Điều này tách biệt với proxy của application.
2. **Container process:** biến môi trường `HTTP_PROXY`, `HTTPS_PROXY`, `NO_PROXY` (hoặc dạng chữ thường) có thể ảnh hưởng các công cụ/client **có hỗ trợ**.
3. **Java HTTP client trong ứng dụng:** không được giả định mọi client JDK, Apache HttpClient, OkHttp, Reactor Netty hay RestClient đều tự đọc `NO_PROXY`. Phải kiểm tra cách cấu hình proxy thực tế của thư viện và request factory.

Ví dụ biến môi trường của một **container cần đi proxy ra internet**, đồng thời gọi dependency trong mạng test trực tiếp:

```yaml
environment:
  HTTP_PROXY: http://proxy.example.test:3128
  HTTPS_PROXY: http://proxy.example.test:3128
  NO_PROXY: localhost,127.0.0.1,postgres,inventory,host.testcontainers.internal
```

Hostname proxy trên chỉ là ví dụ. Các thư viện có thể khác nhau về việc hỗ trợ wildcard, CIDR, chữ hoa/chữ thường hoặc cách đọc `NO_PROXY`; phải xác nhận trên client thật. Không lưu credential của proxy vào repository hoặc log test. Nếu không cần proxy cho môi trường integration test, nên tạo một môi trường mạng cô lập và cấu hình app không phụ thuộc proxy không cần thiết.

### 6.1. Proxy bypass của Java không giống NO_PROXY

Một số HTTP client dựa trên Java system properties như:

```text
-Dhttp.proxyHost=proxy.example.test
-Dhttp.proxyPort=3128
-Dhttps.proxyHost=proxy.example.test
-Dhttps.proxyPort=3128
-Dhttp.nonProxyHosts=localhost|127.*|postgres|inventory
```

Đây là **cấu hình có điều kiện theo Java client**; `http.nonProxyHosts` có cú pháp dùng dấu `|` và không phải tất cả thư viện HTTP đều tôn trọng system property. Với Reactor Netty hoặc HTTP client dùng `ProxySelector` riêng, cần cấu hình theo API tương ứng. Đừng chỉ set `NO_PROXY` rồi tuyên bố ứng dụng chắc chắn bypass proxy.

Thêm một bài kiểm thử: đặt một HTTP proxy stub có request journal, gọi `inventory` và kiểm tra **request thực đi thẳng tới Inventory**, không xuất hiện tại proxy. Nếu app bắt buộc đi proxy cho một domain bên ngoài, có bài test riêng xác minh proxy nhận request đó. Hai đường đi phải được cấu hình và kiểm chứng độc lập.

### 6.2. Tình huống proxy trả lỗi

| Tình huống | Điều cần phân biệt |
| --- | --- |
| HTTP 407 Proxy Authentication Required | Lỗi xác thực với proxy, không phải Inventory trả 407 |
| HTTP 502/504 từ proxy | Lỗi trên tuyến proxy hoặc upstream; cần biết response do ai tạo |
| Proxy không phân giải `inventory` | Request nội bộ bị gửi sai tuyến, dù DNS Docker hoạt động |
| Proxy TLS inspection | Chứng chỉ do proxy ký có thể khác CA của server gốc; cần trust policy riêng |
| Proxy từ chối CONNECT | Không thể thiết lập tunnel HTTPS; không phải HTTP 503 của Inventory |

Log/trace cần chỉ ra URL đích, có sử dụng proxy hay không, proxy endpoint (đã ẩn thông tin nhạy cảm), HTTP status và exception class. Không đưa username/password, `Proxy-Authorization` hoặc access token vào báo cáo CI.

## 7. TLS: mã hóa, tin cậy và tên máy chủ

Khi gọi `https://inventory:8443`, client không chỉ kiểm tra rằng socket kết nối được. TLS có nhiều bước:

1. DNS phân giải `inventory` đến endpoint.
2. TCP kết nối được với port.
3. Server cung cấp certificate chain; client xác thực chain đến **CA được tin cậy**.
4. Client kiểm tra **hostname trong URL** khớp SAN của chứng chỉ server.
5. Client và server thỏa thuận protocol/cipher phù hợp.
6. Với **mutual TLS (mTLS)**, server còn yêu cầu client chứng minh danh tính bằng client certificate.
7. Chỉ sau handshake hợp lệ mới thực hiện HTTP request.

Mỗi bước cần được nhận diện riêng khi viết integration test: `SSLHandshakeException` do thiếu CA khác với lỗi hostname mismatch, và cả hai đều khác HTTP 401/403 sau khi TLS handshake thành công.

### 7.1. Test CA, truststore và keystore

Trong môi trường test, có thể tạo một **test Certificate Authority (CA)**, cấp server certificate với SAN `inventory`, rồi đặt CA vào truststore của client. Khi cần mTLS, client còn dùng keystore chứa client certificate và private key được cấp bởi test CA mà server chấp nhận.

Phân biệt rõ:

| Thành phần | Dùng để làm gì? | Phía sử dụng |
| --- | --- | --- |
| Server certificate + private key | Chứng minh danh tính server; bật HTTPS | Container Inventory |
| CA certificate / truststore | Xác minh certificate chain phía server | Ứng dụng gọi Inventory |
| Client certificate + private key | Chứng minh danh tính client khi mTLS | Ứng dụng gọi Inventory |
| Server truststore cho client CA | Xác minh client certificate khi mTLS | Container Inventory |

Ví dụ thuộc nhóm JVM/system properties khi HTTP client sử dụng JSSE mặc định:

```text
-Djavax.net.ssl.trustStore=/app/certs/it-truststore.p12
-Djavax.net.ssl.trustStoreType=PKCS12
-Djavax.net.ssl.trustStorePassword=<test-secret>
```

`<test-secret>` chỉ là placeholder. Không đưa secret thực vào mã, log, tài liệu lưu trong repo. Với các client tự cấu hình SSL context, cần inject trust material qua client configuration thay vì giả định mọi thư viện dùng truststore mặc định của JVM. Nếu cần mTLS, còn phải cấu hình client keystore/key password đúng với thư viện đang dùng.

### 7.2. Hostname verification trong Docker network

Giả sử chứng chỉ chỉ có SAN `localhost`. App container gọi `https://inventory:8443`: DNS hoạt động nhưng TLS vẫn fail vì hostname là `inventory`. Hướng xử lý phù hợp:

- Cấp test certificate chứa SAN `DNS:inventory` cho đường container → container.
- Nếu host JVM dùng mapped endpoint với hostname khác (ví dụ Docker host hoặc `localhost`), chứng chỉ cũng phải hợp lệ cho hostname đó, hoặc chạy một endpoint/certificate dành riêng cho đường host → container.
- Sử dụng hostname thực tế trong URL; không thay URL thành IP để né DNS vì certificate SAN có thể không chứa IP đó.

**Không dùng** `trustAll`, `InsecureTrustManagerFactory`, `HostnameVerifier` trả về `true`, hoặc vô hiệu hóa TLS verification chỉ để test xanh. Những cách này che đúng vấn đề mà bài học muốn kiểm chứng.

### 7.3. Ma trận TLS cần thử

| Ca | Điều kiện | Kỳ vọng |
| --- | --- | --- |
| `TLS01` | CA được tin cậy, SAN đúng | Handshake và HTTP thành công |
| `TLS02` | CA không nằm trong truststore | Client từ chối certificate chain |
| `TLS03` | Chứng chỉ thiếu SAN của hostname | Client từ chối do hostname mismatch |
| `TLS04` | Chứng chỉ hết hạn/chưa hợp lệ | Client từ chối; thời gian test kiểm soát được |
| `TLS05` | Server yêu cầu mTLS, client không có cert | Handshake không thành công theo cấu hình server |
| `TLS06` | Server yêu cầu mTLS, client có cert hợp lệ | Handshake và request được chấp nhận |
| `TLS07` | Chứng chỉ client từ CA không được server tin | Server từ chối client |

Không phải bài nào cũng cần đủ bảy ca. Nếu hệ thống dùng HTTPS một chiều, tập trung vào `TLS01`–`TLS03`; chỉ thêm mTLS tests khi đó là hợp đồng thật. Dùng fixture chứng chỉ có thời hạn được quản lý hoặc phát hành certificate test theo cách có thể tái hiện để tránh một ngày CI đột nhiên đỏ vì cert hết hạn.

### 7.4. Khác biệt giữa TLS, HTTP authentication và authorization

TLS handshake thành công chứng minh kết nối mã hóa được và danh tính endpoint hợp lệ theo trust policy; nó **không tự chứng minh** bearer token, API key hoặc quyền nghiệp vụ đúng. Ngược lại, HTTP 401/403 có thể là kết quả sau một phiên TLS hoàn toàn hợp lệ. Đặt tên test theo boundary tương ứng: `rejectsUntrustedServerCertificate` khác `returns401ForMissingToken`.

## 8. Kafka và những protocol không chỉ dùng một URL

Với Kafka, kết nối thành công tới **bootstrap server** chưa đủ. Kafka client có thể nhận broker metadata, sau đó mở kết nối tới địa chỉ được broker **advertise**. Nếu bootstrap địa chỉ được map ra host nhưng metadata quảng bá `kafka:9092` chỉ phân giải được trong Docker network, client chạy trên host có thể thất bại **sau lần bootstrap đầu tiên**.

Quy tắc:

- Với producer/consumer Spring chạy trong JVM trên host: dùng `kafka.getBootstrapServers()` do Testcontainers cung cấp cho container/bản Kafka được hỗ trợ.
- Với ứng dụng chạy trong container khác: cần một **listener nội bộ** được advertise bằng hostname/port truy cập được từ container app; không tự copy host bootstrap URL vào container.
- Với broker nhiều listener, map các listener đúng đối tượng client (host vs internal). API tạo listener và image Kafka có thể thay đổi theo phiên bản Testcontainers/broker; cần áp dụng cấu hình tương thích thư viện đang dùng.
- Kiểm tra producer **gửi/ACK** và consumer **nhận/xử lý** bằng broker thật; đừng chỉ assert kết nối TCP tới bootstrap thành công.

Ví dụ mô tả hai phía:

```text
JVM/JUnit trên host:
    spring.kafka.bootstrap-servers = <kafka.getBootstrapServers()>

Ứng dụng trong Docker network:
    spring.kafka.bootstrap-servers = <internal advertised listener>
```

Tương tự, những protocol khác có thể trả thêm endpoint sau lần kết nối ban đầu hoặc cần TLS SNI đúng. Vì thế khi test proxy/DNS, cần theo dõi **toàn bộ các kết nối mà client phát sinh**, không chỉ socket đầu tiên.

## 9. Spring TestContext: gắn endpoint vào cấu hình đúng thời điểm

Với Spring Boot chạy trong JVM test, `@DynamicPropertySource` cho phép đăng ký URL và credential của Testcontainers sau khi container được tạo:

```java
@Testcontainers
@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT
)
class OrderIntegrationIT {

    @Container
    static final PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine");

    @Container
    static final GenericContainer<?> inventory =
        new GenericContainer<>(
            DockerImageName.parse("wiremock/wiremock:3.10.0")
        )
            .withExposedPorts(8080)
            .waitingFor(
                Wait.forHttp("/__admin/mappings")
                    .forPort(8080)
                    .forStatusCode(200)
            );

    @DynamicPropertySource
    static void register(DynamicPropertyRegistry registry) {
        registry.add(
            "spring.datasource.url", postgres::getJdbcUrl
        );
        registry.add(
            "spring.datasource.username", postgres::getUsername
        );
        registry.add(
            "spring.datasource.password", postgres::getPassword
        );
        registry.add(
            "inventory.base-url",
            () -> "http://" + inventory.getHost()
                + ":" + inventory.getMappedPort(8080)
        );
    }
}
```

Đoạn mã minh họa phụ thuộc Spring Boot, JUnit Jupiter, Spring TestContext, Testcontainers PostgreSQL và GenericContainer. Ứng dụng cần có property thực sự được bind vào Inventory HTTP client; nếu property `inventory.base-url` không được sử dụng thì test có thể vô tình gọi URL mặc định khác.

Nếu phiên bản Spring Boot hỗ trợ `@ServiceConnection` cho loại container cần thiết, có thể dùng cơ chế kết nối tự động đó để giảm boilerplate. Tuy nhiên `inventory.base-url` là property tùy ứng dụng, vẫn cần truyền endpoint chính xác. Chọn một quy ước nhất quán để tránh cấu hình cũ âm thầm ghi đè cấu hình mới.

### 9.1. Cẩn thận với Spring context cache

Spring TestContext cache các context có cấu hình tương đương. Nếu nhiều class dùng chung context nhưng `@DynamicPropertySource` cấp **endpoint mới** cho từng lớp, có thể xảy ra trường hợp context vẫn giữ bean đã khởi tạo với URL container của lớp trước. Khi hạ tầng khác nhau giữa các class:

- Dùng fixture có vòng đời chung phù hợp với vòng đời context, hoặc làm cho cấu hình context khác nhau một cách rõ ràng.
- Dùng `@DirtiesContext` khi context thật sự không thể tái sử dụng an toàn; hiểu rằng cách này tăng thời gian chạy.
- Không thay đổi global Java system properties/proxy/truststore giữa các test chạy song song mà không cô lập context hoặc JVM.
- Không giữ URL của container đã dừng trong singleton bean còn sống.

**Tính cô lập không chỉ là dữ liệu database:** endpoint động, DNS, SSL context, proxy selector và connection pool cũng là trạng thái có thể rò qua các ca test.

## 10. Readiness không đồng nghĩa container đã start

`container.start()` bảo đảm mức sẵn sàng theo wait strategy của Testcontainers. Nhưng một process có thể đã mở port mà vẫn chưa sẵn sàng để xử lý nghiệp vụ: PostgreSQL đang áp migration, Kafka chưa có topic, HTTP service chưa tải dữ liệu, hoặc consumer chưa subscribe.

Nên xác định ba mốc riêng:

1. **Container running:** process/container đã khởi động.
2. **Dependency ready:** cổng/service trả health/readiness đáp ứng tiêu chí đã chọn.
3. **Workflow ready:** ứng dụng đã load schema, kết nối broker, subscribe topic hoặc chuẩn bị dữ liệu cần thiết.

Ví dụ chờ HTTP health endpoint trong Testcontainers:

```java
GenericContainer<?> inventory =
    new GenericContainer<>(
        DockerImageName.parse("wiremock/wiremock:3.10.0")
    )
        .withExposedPorts(8080)
        .waitingFor(
            Wait.forHttp("/__admin/mappings")
                .forPort(8080)
                .forStatusCode(200)
        );
```

Với ứng dụng thật, thay bằng readiness endpoint/hành vi có ý nghĩa. Không thay tất cả readiness check bằng `Thread.sleep(5000)`: độ trễ CI thay đổi theo CPU, image cache, disk và mạng. Với Kafka, việc broker sẵn sàng không tự chứng minh consumer đã join group; phải quan sát consumer readiness hoặc điều kiện subscribe/assignment trước khi publish event dễ bị bỏ lỡ.

Đối với database, tốt nhất dùng chính migration production (Flyway/Liquibase) trên PostgreSQL container. Đừng xem `SELECT 1` là đủ để kết luận schema đã được nâng cấp.

## 11. Thiết kế kịch bản kiểm thử proxy, DNS, TLS và kết nối nội bộ

Xây dựng ma trận theo **điểm gây lỗi**, **client chạy ở đâu** và **hành vi mong đợi**. Mỗi ca chỉ thay đổi một điều kiện chính để có thể chẩn đoán.

| Mã | Điểm kiểm tra | Thiết lập | Bằng chứng PASS |
| --- | --- | --- | --- |
| `NET01` | Host JVM → container | HTTP stub exposed port ngẫu nhiên | Gọi qua `getHost()/getMappedPort()` thành công |
| `NET02` | Container → container | Cùng network, alias `inventory` | DNS và HTTP tới `inventory:8080` thành công |
| `NET03` | Container → host | Stub trên host, `exposeHostPorts()` | Gọi `host.testcontainers.internal` thành công |
| `NET04` | Sai network/alias | Client không được nối chung network | Từ chối kết nối/không phân giải theo failure policy, không gọi nhầm endpoint |
| `NET05` | Dependency chưa ready | Service chưa mở readiness | Test chờ có giới hạn, không thất bại do race ngẫu nhiên |
| `DNS01` | Alias đúng/sai | Hostname được đăng ký hoặc cố ý sai | Phân biệt DNS fail và TCP fail |
| `PROXY01` | Bypass nội bộ | App có proxy cấu hình, gọi `inventory` | Stub nhận request trực tiếp, proxy journal không nhận |
| `PROXY02` | Lưu lượng cần proxy | Gọi endpoint thử nghiệm ngoài mạng nội bộ | Proxy nhận request theo chính sách |
| `PROXY03` | Proxy không có auth | Proxy trả 407 | Ứng dụng phân loại lỗi proxy, không gán lỗi cho Inventory |
| `TLS01` | HTTPS hợp lệ | Test CA được tin, SAN đúng | TLS handshake + HTTP thành công |
| `TLS02` | CA không tin cậy | Dùng truststore không có test CA | Handshake thất bại, không bỏ qua verification |
| `TLS03` | Hostname sai | URL là alias không có trong SAN | Hostname verification từ chối |
| `TLS04` | mTLS | Client cert thiếu/sai/hợp lệ | Server chấp nhận đúng client cert, từ chối cert không hợp lệ |
| `KAFKA01` | Broker metadata | Host hoặc container app dùng đúng listener | Publish + consume thành công sau bootstrap |
| `FAULT01` | Lỗi mạng giữa các container | Proxy/fault injection cắt kết nối | Retry/timeout và trạng thái DB theo hợp đồng |

**Phân biệt infrastructure test với business integration test:** `NET02` chứng minh đường mạng hoạt động; `FAULT01` cần chứng minh ứng dụng xử lý đúng khi đường mạng hỏng. Cả hai đều có ích nhưng không thay thế nhau.

### Mẫu Given–When–Then cho kịch bản proxy bypass

- **Given:** Order application container, Inventory container và một HTTP proxy test được cấu hình; client có quy tắc bypass `inventory`.
- **When:** ứng dụng gọi `POST http://inventory:8080/reservations` bằng HTTP client thật.
- **Then:** Inventory stub có request đúng path/body/idempotency key; proxy request journal không có request tương ứng; trạng thái đơn thay đổi theo response và được lưu trong PostgreSQL test.

### Mẫu Given–When–Then cho TLS hostname mismatch

- **Given:** HTTPS server có certificate được ký bởi test CA đáng tin nhưng SAN chỉ chứa `inventory.example.test`, trong khi client gọi `https://inventory:8443`.
- **When:** client thực thiết lập HTTPS connection.
- **Then:** request bị từ chối do hostname verification trước tầng HTTP; test ghi nhận loại lỗi TLS dự kiến và không ghi trạng thái thành công trong database.

Tránh assert nguyên văn exception message vì cách đặt tên lỗi khác nhau giữa JDK, HTTP client và hệ điều hành. Ưu tiên exception class/cause chain hoặc category lỗi do ứng dụng chuẩn hóa.

## 12. Mô phỏng lỗi kết nối đúng tầng

Các lỗi mạng khác nhau đòi hỏi cách tạo khác nhau:

| Muốn kiểm tra | Cách mô phỏng phù hợp | Không nên nhầm với |
| --- | --- | --- |
| HTTP 503 | WireMock trả response 503 | Connection refused hoặc DNS failure |
| Chậm phản hồi | HTTP stub `withFixedDelay` | TCP connect timeout |
| Kết nối TCP bị reset | Toxiproxy/fault proxy hoặc server cố ý cắt socket | HTTP 502 hợp lệ |
| DNS không tìm thấy | Alias/domain không tồn tại trong resolver đã kiểm soát | HTTP 404 từ service |
| TLS handshake fail | Test certificate/truststore/SAN sai có chủ đích | 401/403 sau TLS |
| Container không sẵn sàng | Readiness endpoint chưa PASS | Container chưa được tạo |

Một proxy như **Toxiproxy** có thể đặt giữa app container và Inventory để gây latency, mất kết nối hoặc cắt đường truyền. Với network nội bộ, app phải trỏ vào **proxy endpoint** (alias và port proxy), còn proxy forward tới Inventory. Nếu app vẫn gọi trực tiếp `inventory:8080`, fault injection không có tác dụng.

```mermaid
flowchart LR
    A["Order app container"] -->|"http://inventory-proxy:8666"| PX["Fault proxy"]
    PX -->|"http://inventory:8080"| I["Inventory HTTP stub"]
    A -->|"ghi trạng thái"| DB[("PostgreSQL")]
```

Đảm bảo mọi lần thử của một ca đều đi qua cùng tuyến mạng được kiểm soát. Nếu hệ thống có retry, cần idempotency key ổn định và kiểm chứng side effect; network timeout có thể xảy ra **sau khi** server đã xử lý request.

## 13. DNS, proxy và TLS trong CI

Để bộ test có tính tái hiện, pipeline cần quản lý môi trường rõ ràng:

| Hạng mục | Quy tắc CI |
| --- | --- |
| Docker runtime | Runner cấp quyền dùng Docker-compatible runtime cho Testcontainers; kiểm tra quyền và network policy |
| Image | Pin version hoặc digest thích hợp; tránh tag `latest` thay đổi ngoài ý muốn |
| Ports | Dùng exposed/mapped port động, không hardcode cổng host |
| Network | Tạo network riêng hoặc dùng scope đúng suite; alias ngắn, ổn định |
| Credentials | Dùng secret/credential của CI khi thực sự cần, không commit vào test fixture |
| Proxy | Ghi rõ daemon proxy và application proxy; bypass nội bộ được test |
| DNS | Kiểm tra phân giải từ container client, không chỉ từ runner |
| TLS | Test CA/truststore phù hợp, SAN chính xác; quản lý vòng đời chứng chỉ |
| Spring context | Không tái dùng endpoint đã dừng hoặc SSL/proxy state từ lớp khác |
| Container health | Wait strategy/readiness có điều kiện; timeout được quan sát |
| Test data | Dùng ID riêng, topic/group và cleanup có kiểm soát |
| Artifacts | Lưu log, report, trace và trạng thái quan trọng khi thất bại |

### 13.1. Remote Docker, Docker Desktop và runner Linux

Trên máy cá nhân, `inventory.getHost()` có thể trả về `localhost`. Nhưng với remote Docker daemon hoặc CI chạy trong container, host/IP và khả năng truy cập mapped port có thể khác. **Đừng viết assertion đòi hostname bằng `localhost`**; hãy kiểm tra khả năng gọi endpoint do Testcontainers cung cấp.

Nếu JUnit runner cũng chạy trong container, cần hiểu đường đến Docker daemon và đường về mapped port của sibling containers là **hai tuyến khác nhau**. Việc mount Docker socket hoặc thiết lập `DOCKER_HOST` cho phép điều khiển daemon chưa đủ để bảo đảm runner truy cập được mọi published port. Cấu hình mạng phải phù hợp nền tảng chạy.

### 13.2. Khi suite chạy song song

- Đặt tên network/alias theo scope phù hợp và để Testcontainers quản lý vòng đời; tránh alias tranh chấp trong cùng mạng.
- Dùng business key `it-<UUID>` riêng cho dữ liệu từng ca; không xóa bảng chung khi test khác đang chạy.
- Với Kafka, dùng topic/consumer group độc lập khi cần; không để test cũ tiêu thụ message của test mới.
- Nếu dùng cùng WireMock/proxy, reset scenario, request journal và fault state theo test; tránh một ca bật latency kéo dài sang ca khác.
- Không thay đổi `javax.net.ssl.*` hoặc proxy system properties của **cả JVM** trong những test song song nếu chúng yêu cầu cấu hình khác nhau. Thay bằng client instance có SSL/proxy context riêng, hoặc chạy suite/JVM tách biệt.
- Khi dừng container, đảm bảo không còn background worker gọi endpoint đã mất; có quy trình cleanup/teardown đúng thứ tự.

### 13.3. Quan sát đủ để biết lỗi ở bước nào

Một lỗi DNS hoặc TLS không thể sửa bằng cách tăng Awaitility timeout. Log cần trả lời được:

1. Ứng dụng/client chạy trong JVM host, runner container hay app container?
2. URL effective là gì, và port được chọn từ đâu?
3. Request có đi qua proxy không? Nếu có, proxy nào?
4. DNS trả gì, TCP kết nối được chưa?
5. TLS có xác minh CA và hostname thành công không?
6. HTTP status/body là gì (đã loại bỏ thông tin nhạy cảm)?
7. Sau lỗi, transaction hoặc message processing đã ghi trạng thái gì?

Với các bước bất đồng bộ, liên kết `orderId`, `eventId` và correlation ID từ API → outbox → Kafka → HTTP. Khi test timeout, kèm snapshot trạng thái DB và request journal; đừng chỉ hiện `ConditionTimeoutException`.

## 14. Quy trình chẩn đoán một lỗi kết nối trong integration test

Dùng một thứ tự kiểm tra từ thấp lên cao để tránh sửa nhầm tầng:

```mermaid
flowchart TD
    A["Xác định client đang chạy ở đâu"] --> B["Kiểm tra URL / hostname / port"]
    B --> C{"DNS phân giải được?"}
    C -->|Không| D["Kiểm tra network, alias, resolver"]
    C -->|Có| E{"TCP kết nối được?"}
    E -->|Không| F["Kiểm tra port, bind, readiness, proxy/firewall"]
    E -->|Có| G{"Có dùng TLS?"}
    G -->|Có| H["Kiểm tra CA, SAN, SNI, mTLS"]
    G -->|Không| I["Kiểm tra HTTP và business contract"]
    H --> I
    I --> J["Đối chiếu trạng thái DB / message / retry"]
```

### Tình huống A: laptop chạy được, CI báo UnknownHostException

Ứng dụng test trên CI đang chạy trong JVM host, nhưng dùng URL `http://inventory:8080` vốn chỉ có DNS alias trong Docker network.

**Cách giải quyết:** dùng `inventory.getHost()` và `getMappedPort(8080)` cho JVM trên host. Nếu ứng dụng chủ đích chạy trong container, phải gắn cùng network và dùng alias `inventory`.

### Tình huống B: container gọi localhost:5432 bị từ chối

Trong app container, `localhost` là app container. PostgreSQL nằm trong container khác.

**Cách giải quyết:** đặt hai container trong network chung, cấu hình `jdbc:postgresql://postgres:5432/orders` và kiểm chứng PostgreSQL lắng nghe/sẵn sàng. Nếu JUnit JVM trên host cần query DB thì dùng mapped port riêng của nó.

### Tình huống C: DNS và TCP đúng nhưng TLS báo PKIX path building failed

Ứng dụng đã kết nối tới server nhưng không xây dựng được chuỗi tin cậy từ certificate chain tới một CA hợp lệ.

**Cách giải quyết:** kiểm tra server trình bày đúng certificate chain, truststore mà HTTP client thực sự sử dụng, CA và thời hạn chứng chỉ. Không tắt verification để test xanh. Nếu gặp **hostname mismatch**, cần xử lý SAN/hostname; thêm CA không sửa được tên máy chủ sai.

### Tình huống D: proxy trả 502 khi gọi hostname nội bộ

Client đang chuyển request tới corporate proxy vì `NO_PROXY` hoặc Java proxy bypass không có hiệu lực; proxy ngoài không truy cập được hostname Docker `inventory`.

**Cách giải quyết:** kiểm tra HTTP client thật có tôn trọng bypass, cấu hình đúng `inventory`/service names, sau đó dùng proxy journal và Inventory stub journal chứng minh request đi đúng đường.

### Tình huống E: Kafka bootstrap được nhưng consumer không nhận event

Client có thể kết nối bootstrap port, nhưng metadata broker quảng bá địa chỉ không truy cập được hoặc consumer chưa subscribe. Có thể cũng do topic/group/offset không đúng.

**Cách giải quyết:** đọc broker/client metadata/log, kiểm tra listener được advertise, topic và consumer assignment. Dùng producer/consumer Testcontainers chạy thật và chờ điều kiện kết quả qua Awaitility; không coi TCP connect thành công là end-to-end Kafka PASS.

## 15. Thiết kế test từ kết nối đến nghiệp vụ

Một bộ test tích hợp có thể phát triển theo các lớp để chi phí thấp và dễ chẩn đoán:

| Lớp test | Mục tiêu | Assertion có ý nghĩa |
| --- | --- | --- |
| **Network smoke** | Container có thể phân giải alias/kết nối socket | DNS lookup + request HTTP thành công |
| **HTTP adapter IT** | Spring HTTP client dùng đúng proxy/TLS/base URL | Request tới stub, TLS thành công/thất bại đúng loại |
| **Persistence IT** | PostgreSQL Testcontainers, schema và transaction | Ghi/đọc đúng dữ liệu sau flush/commit phù hợp |
| **Messaging IT** | Kafka listener/producer với listener đúng topology | Event được publish, consume và có tác động đúng |
| **Failure IT** | Proxy, DNS, TLS hoặc network bị gây lỗi có kiểm soát | Lỗi được phân loại, retry/idempotency và trạng thái đúng |
| **Full-flow IT** | API → DB/outbox → Kafka → HTTP → DB | Trạng thái nghiệp vụ cuối cùng đúng qua nhiều ranh giới |

Ví dụ: với đơn hàng cần gọi Inventory, test network smoke có thể xanh nhưng luồng nghiệp vụ vẫn lỗi do JSON không đúng contract, timeout policy hoặc transaction. Vì thế **test đường mạng là điều kiện cần, không đủ** để khẳng định integration flow đúng.

### Tình huống transaction và network timeout

Nếu app gọi Inventory trong một transaction PostgreSQL đang mở, HTTP timeout có thể giữ connection/lock lâu. Một test cần kiểm tra:

- Thời gian chờ và giới hạn retry của HTTP client.
- Trạng thái đơn, outbox và retry metadata được commit/rollback đúng sau lỗi.
- Không phát sinh giữ hàng hai lần khi kết nối bị ngắt sau khi provider thực hiện thành công.
- Những test HTTP/server/Kafka chạy ở thread khác với JUnit không được mặc định rollback bằng `@Transactional` trên test method.

Khi không biết provider đã hoàn thành chưa, dùng **idempotency key cố định** hoặc cơ chế đối soát theo contract. Không biến lỗi timeout thành kết luận “request chưa tới server”.

## 16. Bài thực hành và tiêu chí hoàn thành

### Bài thực hành

Thiết kế một bộ kiểm thử cho Order gọi Inventory HTTPS và PostgreSQL bằng Testcontainers:

1. Khởi động PostgreSQL và Inventory HTTP stub trong môi trường cô lập; tạo một test JVM-host → mapped port và một test container → container alias `inventory`.
2. Thêm một HTTP stub chạy trên host, dùng `Testcontainers.exposeHostPorts()` để app container gọi tới `host.testcontainers.internal`.
3. Thiết lập proxy test: một endpoint nội bộ phải bypass proxy, một endpoint chủ đích phải qua proxy. Xác minh request journal của cả hai phía.
4. Cấp certificate test hợp lệ cho hostname `inventory`; kiểm tra HTTPS thành công, rồi thử CA không tin cậy và hostname mismatch. Không tắt TLS verification.
5. Thêm test Kafka Testcontainers: JVM trên host dùng `getBootstrapServers()`; nếu thêm app container, bảo đảm listener nội bộ quảng bá đúng địa chỉ của nó.
6. Dùng JUnit/Awaitility kiểm tra trạng thái nghiệp vụ sau commit khi Inventory bị cắt kết nối, đồng thời giữ idempotency key không đổi trong retry.
7. Chạy lại suite trong CI với dynamic ports, ID riêng và log chẩn đoán, đối chiếu lỗi xảy ra tại DNS, TCP, TLS, HTTP hay business contract.

### Câu hỏi tự kiểm tra

1. Vì sao URL `http://inventory:8080` có thể dùng được trong app container nhưng không phân giải được trong JUnit JVM trên host?
2. Khác biệt giữa `container.getMappedPort(8080)` và `8080` trong Docker network là gì?
3. Vì sao `NO_PROXY=inventory` chưa chắc khiến mọi Java HTTP client bypass proxy?
4. Khi TLS báo certificate chain không được tin cậy, sửa truststore khác gì sửa certificate SAN?
5. Vì sao Kafka producer có thể bootstrap thành công nhưng fail lúc publish?
6. Khi CI dùng remote Docker host, vì sao không nên hardcode `localhost` cho mapped port?
7. Khi WireMock trả `503`, bạn có đang test connection refused hoặc DNS failure không? Vì sao?
8. Nếu JUnit method có `@Transactional`, vì sao request HTTP/consumer thread vẫn có thể commit dữ liệu không được test rollback?

### Checklist đánh giá

- [ ] Mọi URL được viết theo **vị trí chạy thực tế của client**.
- [ ] Container cùng network dùng alias/container port; JVM host dùng địa chỉ/mapped port do Testcontainers cung cấp.
- [ ] Không hardcode container IP hoặc host port do Docker cấp động.
- [ ] Đường container → host dùng cơ chế có hỗ trợ, được thiết lập trước khi container cần dùng start.
- [ ] DNS được kiểm tra từ đúng container/network, không chỉ từ runner.
- [ ] Proxy của Docker daemon, container process và Java HTTP client được phân biệt rõ.
- [ ] Có thử bypass cho dịch vụ nội bộ và đường proxy cho endpoint cần đi proxy.
- [ ] TLS certificate chain, SAN/hostname và mTLS được kiểm tra mà không tắt xác minh.
- [ ] Với Kafka, metadata/advertised listener phù hợp vị trí host/container của client.
- [ ] Có wait strategy/readiness phù hợp; không dùng sleep cố định thay cho kiểm tra sẵn sàng.
- [ ] Fixture, network, stub, proxy và SSL client state có vòng đời cô lập trên CI.
- [ ] Khi lỗi, log cho biết nó xuất hiện ở tầng DNS, TCP, proxy, TLS, HTTP hay logic nghiệp vụ.
- [ ] Assertions nghiệp vụ kiểm tra dữ liệu đã commit, retry/idempotency và kết quả cuối sau nhiều thành phần.

## 17. Tổng kết

Quản lý proxy, DNS, TLS và kết nối nội bộ là nền tảng của kiểm thử tích hợp đáng tin: **cùng một dependency nhưng địa chỉ đúng thay đổi theo nơi client chạy**. Testcontainers cung cấp container, network alias, mapped port và vòng đời tài nguyên; Spring TestContext giúp gắn endpoint động vào bean; JUnit/Awaitility giúp xác minh kết quả. Hãy kiểm tra từng tầng kết nối trước khi quy lỗi cho nghiệp vụ, giữ proxy/TLS được cấu hình và xác minh đúng, rồi tiếp tục với các assertion transaction, messaging và trạng thái cuối cùng. Cách làm này biến những lỗi môi trường khó tái hiện thành bài kiểm thử có chủ đích, có thể lặp lại và có thể chẩn đoán trên CI.
