# Chuẩn bị Docker, image, network và credential trên runner

> **Chương:** CI và báo cáo  
> **Module:** VALIDATION_TESTING_SCOPE_INTEGRATION_TEST  
> **Phạm vi module:** Học thiết kế kiểm thử tích hợp để xác minh tương tác thật giữa API, service, database, messaging và phụ thuộc bên ngoài. Thực hành JUnit, Spring TestContext, Testcontainers, fixture, transaction và cô lập dữ liệu nhằm tạo bộ test ổn định trong CI.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt **CI runner**, **job process**, **Docker CLI**, **Docker Engine/daemon**, **test JVM**, **Testcontainers** và các container do test tạo; chỉ ra chính xác thành phần nào phải kết nối đến thành phần nào.
2. Chọn topology phù hợp giữa **runner chạy trực tiếp trên Linux host**, **job chạy trong container**, **Docker-in-Docker có TLS**, **remote daemon** và runner Kubernetes; hiểu ảnh hưởng đến mapped ports và Testcontainers.
3. Chuẩn bị image PostgreSQL/Kafka/Redis/HTTP stub và các image phụ trợ: **nguồn gốc đáng tin, tag/digest, CPU architecture, quyền pull, cache, rate limit, startup readiness**.
4. Thiết lập network đúng cho **host JVM → mapped container port**, **container → container alias**, **CI job → Docker-in-Docker daemon**, tránh lỗi nhầm localhost, DNS, host override và firewall.
5. Phân loại credentials: **registry pull token**, **Docker daemon TLS**, **service test secrets**, **cloud credentials/OIDC**, **CI platform tokens**; cấp quyền tối thiểu và không để lộ thông tin trong logs/artifacts.
6. Xây preflight và pipeline ví dụ cho **JUnit 5, Spring TestContext, PostgreSQL Testcontainers và Gradle**, có báo cáo JUnit/XML, artifacts và failure diagnostics đúng giới hạn bảo mật.
7. Chẩn đoán lỗi phổ biến như **Cannot connect to Docker daemon**, **No valid Docker environment**, **pull unauthorized/rate limit**, **DNS/connection refused**, **Ryuk unavailable**, **wrong platform**, **TLS handshake** và **container ready chậm**.
8. Thiết kế runner đủ CPU/RAM/disk, cô lập fixture, thu dọn tài nguyên và ngăn pull requests không đáng tin tiếp cận secrets hoặc quyền Docker quá rộng.

## 1. Vì sao local PASS nhưng CI không chạy được một integration test?

Giả sử dự án Spring Boot có một test:

~~~text
ReservationController
    → ReservationService @Transactional
    → PostgreSQL thật từ Testcontainers
    → HTTP quote fake server trên TCP
    → JUnit assert HTTP response + DB state
~~~

Trên laptop, Docker Desktop/Engine đang chạy, image PostgreSQL đã nằm trong cache, port được ánh xạ tự động và IDE có đủ Java. Trên runner mới của CI, những điều đó **không phải mặc định**:

- Docker **CLI** có thể có nhưng **daemon không tồn tại** hoặc user job không được quyền truy cập socket.
- Daemon có thể ở **container khác**; mapped ports của database không nhất thiết xuất hiện ở **localhost của job**.
- Runner không pull được image vì registry cần token, bị giới hạn pull, thiếu DNS/TLS hoặc image không có architecture tương thích.
- Container khởi chạy rồi nhưng PostgreSQL **chưa sẵn sàng nhận SQL**; test đọc cổng quá sớm.
- Credential cho registry bị lộ qua **docker login**, dòng log debug hoặc artifact.
- Job tải dependency thành công nhưng **integrationTest chưa hề được cấu hình/chạy**; pipeline xanh nhưng không có bằng chứng PostgreSQL integration.
- Test đã chạy nhưng thiếu CPU/RAM/disk, timeout tùy hứng, rồi bị gắn nhãn “flaky test”.

**Định nghĩa thành công trong bài này:** pipeline đã thực sự thực thi đúng integration test, kết nối đúng dependency container, kiểm tra business assertions với dữ liệu cô lập, xuất kết quả kiểm thử và dọn hạ tầng phù hợp. Việc job exit code bằng 0 **chưa đủ** nếu không có test nào được chạy.

### 1.1. Phân biệt năm ranh giới

| Ranh giới | Thành phần | Cần xác minh |
|---|---|---|
| **CI control plane → runner** | GitHub Actions/GitLab/Jenkins và agent | Job được lên lịch trên đúng runner, có khả năng tạo containers |
| **Job/Test JVM → Docker API** | Docker socket hoặc DOCKER_HOST/TLS | Testcontainers điều khiển Docker daemon được |
| **Docker daemon → registry** | Pull image PostgreSQL/Kafka/Ryuk | Network, authentication, trusted image, architecture |
| **Test JVM → container service** | Host/mapped port/TLS | Ứng dụng Java kết nối được DB/broker thực |
| **Container → container** | Docker network, alias, internal port | Các dependency container trao đổi được khi cần |

Mỗi ranh giới có loại lỗi khác nhau. **Không sửa JDBC URL để giải quyết lỗi Docker daemon không chạy**; cũng không sửa Docker socket khi vấn đề là ứng dụng Java đang gọi nhầm port database.

### 1.2. Sơ đồ tổng quan

~~~mermaid
flowchart LR
    P[CI pipeline] --> R[Runner / Job process]
    R --> J[JVM: JUnit + Spring TestContext]
    J --> T[Testcontainers Docker client]
    T --> D[Docker Engine / daemon]
    D --> G[OCI registry]
    D --> PG[(PostgreSQL container)]
    D --> K[Kafka container]
    D --> X[Cleanup / resource reaper]
    J -->|mapped host + port| PG
    J -->|bootstrap address| K
    J -->|assert| A[JUnit XML + CI reports]
    G -->|image layers| D
~~~

Testcontainers không “giả lập PostgreSQL trong JVM”; nó điều phối Docker tạo **PostgreSQL thật trong container**. Vì vậy test đúng trên laptop và CI chỉ tương đương nếu **runtime, network, image, migration và dependency behavior** cũng được chuẩn bị tương thích.

## 2. Các topology runner phổ biến và tác động đến Testcontainers

### 2.1. Linux job chạy trực tiếp trên host có Docker Engine

~~~text
Linux runner host
├─ CI job shell
│  └─ java / Gradle / Testcontainers
├─ Docker Engine
│  └─ /var/run/docker.sock
└─ Containers: PostgreSQL, Kafka, Ryuk...
    └─ mapped ports tới host
~~~

Thông thường JVM dùng Docker API qua Unix socket, còn database URL của Testcontainers dùng **host + mapped port** do runtime báo lại. Đây là topology đơn giản để bắt đầu nếu runner và job được kiểm soát.

**Rủi ro quan trọng:** Quyền truy cập Docker socket trên host thường tương đương **quyền quản trị rất mạnh đối với host**, vì container có thể được tạo với mounts/capabilities nguy hiểm. Không cấp socket cho mã pull request không tin cậy hoặc dùng chung runner dài hạn chứa secrets production.

### 2.2. CI job chạy trong container, dùng Docker daemon của host

~~~text
Runner host:
  Docker Engine
  ├─ CI job container (JDK + Gradle + Testcontainers)
  │    └─ mount /var/run/docker.sock
  └─ PostgreSQL container do Testcontainers tạo
~~~

Ở đây JVM nằm trong **job container**, không phải host. Docker daemon chạy ở host; mapped ports có thể được publish lên host nhưng **localhost trong job container** là job container, **không phải host**. Tùy runtime/network, Testcontainers cần cấu hình hostname/host gateway cho mapped ports.

Đừng mặc định việc mount socket tự làm cho một JDBC URL trỏ tới localhost kết nối đúng. **Hãy dùng endpoint trả về từ Testcontainers và xác minh job container thực sự đi tới host đó.**

### 2.3. Docker-in-Docker (DinD)

~~~text
CI job container                     DinD service container
┌──────────────────────────┐         ┌──────────────────────┐
│ JDK/Gradle/JUnit          │  TLS    │ Docker daemon        │
│ Testcontainers ───────────┼────────>│ DOCKER_HOST=docker   │
│                          │         │ PostgreSQL container │
└──────────────────────────┘         └──────────────────────┘
        CI service network                    mapped ports
~~~

Job dùng một Docker daemon ở **service container**, thường truy cập theo DNS alias **docker** và cổng TLS **2376**. Trong cấu hình này, **Testcontainers host override** có thể phải là **docker** để job JVM gọi đúng mapped ports do daemon trong service publish.

DinD có yêu cầu riêng về runner privileges, certificates, storage và network. **Không bật plaintext Docker TCP port 2375 hoặc privileged runner chỉ để cho test qua** trên hạ tầng không được cô lập; chọn runner được tin cậy và TLS/authorization phù hợp.

### 2.4. Remote daemon, rootless Docker và Kubernetes

| Topology | Ưu điểm | Điểm phải kiểm tra |
|---|---|---|
| Host Docker Engine | Setup rõ, Testcontainers được hỗ trợ rộng | Socket permissions, host isolation |
| Job container + host socket | Có thể đóng gói JDK/Gradle nhất quán | Docker host address, quyền root-equivalent |
| DinD TLS | Môi trường container riêng theo job | DinD privileges, TLS certs, docker DNS, mapped ports |
| Remote Docker daemon | Có thể tách build và Docker host | TLS/mTLS, routable mapped ports, firewall, latency |
| Rootless Docker | Hạn chế một số đặc quyền | Socket path, port restrictions, kernel/network support |
| Kubernetes CI job | Scheduling/quotas tốt | Có Docker-compatible runtime thật hay không; network/permissions |

**Kubernetes có containerd không đồng nghĩa có Docker API socket**. Testcontainers Java cần Docker-compatible provider mà phiên bản thư viện và cấu hình hỗ trợ; không nên giả định “có container runtime” là đủ. Với Kubernetes, thường phải chọn runner image/sidecar/remote Docker service đã được vận hành và kiểm thử trước.

### 2.5. Checklist quyết định topology

Trước khi viết CI YAML, trả lời:

1. JVM chạy **trực tiếp trên runner host hay trong job container**?
2. Docker daemon chạy **ở đâu**, qua Unix socket hay TCP/TLS?
3. Registry image pull diễn ra qua network của **daemon nào**?
4. Test JVM dùng hostname nào để đến mapped ports do daemon publish?
5. Các containers liên lạc qua **cùng Docker network** hay cần host-mapped endpoints?
6. Runner có được phép dùng privileged mode hoặc host socket không?
7. Dữ liệu/credentials có bị chia sẻ sang các jobs không tin cậy không?

Nếu không trả lời được, lỗi network trong CI rất khó phân biệt với lỗi Spring Boot hoặc Testcontainers.

## 3. Preflight Docker: kiểm chứng daemon và quyền truy cập trước khi chạy Gradle

### 3.1. Docker CLI chưa đủ

Lệnh **docker --version** chủ yếu chứng minh CLI hiện diện. Nó **không chứng minh daemon đang chạy**, không chứng minh JVM có thể truy cập Docker API, càng không chứng minh container có thể pull image.

Các lệnh preflight minh họa cho Linux runner:

~~~bash
set -eu

java -version
./gradlew --version

docker version
docker info --format 'Server={{.ServerVersion}} OS={{.OSType}} Arch={{.Architecture}}'
docker ps --format '{{.Names}}'
~~~

Nếu Docker info thất bại, chưa nên quy lỗi cho PostgreSQL/JUnit. Kiểm tra **Docker socket / DOCKER_HOST / TLS client cert / daemon health / quyền runner** trước.

**Không** chạy env hoặc docker info ở chế độ dump mọi thiết lập khi runner đang chứa secrets; chỉ in thông tin cần chẩn đoán và được phép công bố.

### 3.2. Cách Testcontainers tìm Docker runtime

Một số nguồn cấu hình thường gặp:

- Docker provider từ môi trường runner (ví dụ Unix socket /var/run/docker.sock trên Linux).
- **DOCKER_HOST** chỉ nơi Docker API được phục vụ, ví dụ tcp://docker:2376 trong DinD có TLS.
- **DOCKER_TLS_VERIFY** và **DOCKER_CERT_PATH** dành cho Docker API TCP/TLS tương ứng.
- **TESTCONTAINERS_HOST_OVERRIDE** nếu host JVM phải gọi mapped ports qua hostname khác mặc định runtime tự phát hiện.

Đây là **các chức năng khác nhau**:

~~~text
DOCKER_HOST                 → Testcontainers điều khiển daemon nào?
DOCKER_TLS_VERIFY/CERT_PATH → Client được xác thực/bảo vệ khi gọi Docker API?
TESTCONTAINERS_HOST_OVERRIDE → JVM gọi mapped service ports ở host nào?
~~~

Không đặt **TESTCONTAINERS_HOST_OVERRIDE** bằng tên database container hoặc bằng localhost theo thói quen. Nó chỉ nên được đặt khi topology cần override và **địa chỉ đó thật sự routable từ JVM**.

### 3.3. Quyền Docker socket trên Linux

Một lỗi quen thuộc:

~~~text
permission denied while trying to connect
to the Docker daemon socket at unix:///var/run/docker.sock
~~~

Đây là lỗi **quyền đối với Docker daemon**, không phải thiếu JDBC credentials. Có thể chọn runner user/group được cấp quyền hợp lệ, rootless socket hoặc service daemon riêng theo job. Nhưng thêm user vào **docker group** có thể tạo rủi ro quyền tương đương root, nên chỉ làm trên runner đáng tin, không dùng làm “fix nhanh” cho mã PR không tin cậy.

### 3.4. Thử tạo container nhỏ một cách có kiểm soát

Sau khi xác nhận daemon, có thể chạy trên runner thử nghiệm:

~~~bash
docker run --rm --pull=missing alpine:3.20 \
    sh -c 'echo container-started'
~~~

Ví dụ này cần image được phép pull từ registry và platform được hỗ trợ. Trong CI bảo mật cao, thay bằng **image đã duyệt trong private registry** và digest cụ thể; lệnh không cần có privileged permissions.

**Kết quả PASS của docker run chỉ là smoke test của Docker runtime**. Nó chưa chứng minh PostgreSQL sẵn sàng hoặc Spring TestContext đã cấu hình đúng.

## 4. Chuẩn bị image: nguồn gốc, phiên bản, kiến trúc và khả năng pull

### 4.1. Lập danh mục image theo vai trò, không chỉ image ứng dụng

Một integration suite thực tế có thể cần:

| Image | Vai trò | Vì sao phải được quản lý |
|---|---|---|
| PostgreSQL | Database thật để kiểm tra JDBC/transaction/constraint | SQL dialect, migration và lifecycle |
| Kafka hoặc broker khác | Publish/consume và event integration | Bootstrap listeners, broker startup, partition semantics |
| Redis | Cache/session/rate-limit integration | ACL, persistence, readiness |
| S3-compatible server | Multipart upload/object storage semantics | Credentials test, buckets và cleanup |
| HTTP test server trong container | Phụ thuộc bên ngoài qua TCP | TLS, service discovery, fault injection |
| Testcontainers helper/resource reaper | Dọn containers/networks sau suite | Quyền Docker API, mạng, image pull |
| Job image | JDK, Gradle wrapper runtime, Docker CLI nếu cần | Java version, CA trust, shell, file permissions |

**Không lẫn job image với service image:** runner có JDK nhưng PostgreSQL container image chưa pull được thì test vẫn thất bại. Trái lại daemon pull được PostgreSQL nhưng job image chỉ có Docker CLI, không có Java, thì Gradle cũng không chạy.

### 4.2. Tag không bảo đảm nội dung bất biến

So sánh:

~~~text
postgres:latest
postgres:16-alpine
postgres@sha256:<digest-da-duoc-phe-duyet>
~~~

- **latest** có thể đổi major version bất ngờ, nguy hiểm cho migration và behavior.
- **Version tag** cho phép dễ đọc, nhưng registry vẫn có thể thay nội dung gắn với một tag.
- **Digest** gắn với content identity; tốt khi cần reproducibility và supply-chain controls.

Digest trong dòng minh họa là placeholder, không phải digest hợp lệ để sao chép chạy ngay. Muốn pin thật, team lấy **digest từ registry đáng tin**, duyệt license/vulnerability/architecture, rồi cập nhật theo quy trình kiểm soát.

Lựa chọn thực dụng cho bài học:

~~~java
new PostgreSQLContainer<>("postgres:16-alpine");
~~~

Đây là một **ví dụ về pin major version**, không phải tuyên bố image đó phù hợp mọi môi trường hoặc là phiên bản mới nhất. CI production nên dùng image/digest đã được duyệt, không cập nhật tag tùy hứng để sửa lỗi.

### 4.3. Multi-architecture và Docker platform

Runner có thể là **linux/amd64** hoặc **linux/arm64**. Image phải có manifest phù hợp. Một image chỉ build cho amd64 có thể:

- Không pull được trên arm64.
- Chạy qua QEMU emulation nếu runtime hỗ trợ, nhưng chậm hoặc khác performance.
- Gây lỗi khó hiểu khi binary bên trong image không hỗ trợ kiến trúc.

Preflight kiểm tra architecture:

~~~bash
docker info --format '{{.OSType}}/{{.Architecture}}'
docker image inspect postgres:16-alpine \
    --format '{{.Os}}/{{.Architecture}}'
~~~

Lệnh inspect yêu cầu image đã có trên daemon. Nếu chưa pull được, phải kiểm tra registry access/manifest. Đừng ép **DOCKER_DEFAULT_PLATFORM=linux/amd64** khắp pipeline chỉ để né lỗi arm64 nếu chưa kiểm chứng emulation và hiệu năng.

### 4.4. Image provenance, scans, SBOM và chính sách cập nhật

Một runner được bảo vệ nên:

1. Chỉ pull từ registry/digest đã được duyệt.
2. Kiểm tra provenance/signature khi tổ chức có chính sách image signing.
3. Scan vulnerabilities và ghi nhận exceptions có thời hạn.
4. Lưu SBOM/build metadata nếu pipeline quản lý supply chain.
5. Cập nhật versions có chủ đích; chạy migration và integration regression suite trước khi rollout.
6. Không đưa image không tin cậy lên runner có secrets hoặc Docker socket quyền cao.

**Một image có tag cụ thể vẫn có thể chứa lỗ hổng**. Pin digest hỗ trợ tính tái lập, không tự làm image trở nên an toàn.

### 4.5. Registry authentication và pull rate limit

Trên runner mới, nhiều jobs cùng pull PostgreSQL/Kafka có thể gặp:

~~~text
toomanyrequests: You have reached your pull rate limit
unauthorized: authentication required
manifest unknown
no matching manifest for linux/arm64
TLS certificate verify failed
~~~

Mỗi lỗi có nguyên nhân khác nhau. **429 rate limit** cần tối ưu pull/cache/registry policy hoặc authenticated pulls; **401 unauthorized** cần quyền registry; **manifest unknown** cần đúng name/tag/digest; **platform mismatch** cần image phù hợp; lỗi TLS cần trust chain đúng.

Nếu dùng private mirror, hãy bảo đảm image mirror **thực sự tương thích** với expected Testcontainers module; không tùy tiện thay image với khác behavior chỉ vì cùng port.

### 4.6. Cache image không đồng nghĩa cache container state

**Image layer cache** giúp tiết kiệm thời gian pull. Nhưng **database container state** không nên được chia sẻ tùy tiện giữa các integration tests vì:

- Fixture có thể còn từ pipeline trước.
- Schema migrations có thể chạy dở.
- Test order ảnh hưởng kết quả.
- Kafka topics/consumer offsets có thể chứa trạng thái cũ.

Ưu tiên container sạch và fixture được seed có chủ đích. Nếu suite muốn reuse containers để tối ưu local development, phải xem rõ cơ chế reuse, cleanup và **không mặc định bật reuse trên shared CI**.

## 5. Network: hiểu chính xác ba ý nghĩa của localhost

### 5.1. Localhost thuộc network namespace của process gọi

Ở Linux host-native job:

~~~text
JVM trên host → localhost:54327 → Docker-published PostgreSQL port
~~~

Trong Docker-in-Docker:

~~~text
Job JVM trong container A
  localhost = chính container A

Docker daemon trong service container B (alias docker)
  mapped PostgreSQL port = cổng được publish trong namespace B

PostgreSQL container C
  localhost = bản thân PostgreSQL container C
~~~

Vì vậy **localhost:5432** trong Java test không tự có nghĩa là PostgreSQL container. **Mọi localhost phải được diễn giải theo vị trí process**.

### 5.2. Dynamic mapped port: không hardcode 5432 trên host

PostgreSQL container thường lắng nghe **5432 bên trong container**. Docker publish sang **một host port động** để tránh đụng độ khi nhiều tests chạy song song.

Ví dụ:

~~~text
PostgreSQL internal port: 5432
Docker published host port: 32791 (chỉ minh họa)
JDBC URL from Testcontainers:
  jdbc:postgresql://<routable-docker-host>:32791/testdb
~~~

Không viết:

~~~java
String jdbcUrl =
    "jdbc:postgresql://localhost:5432/testdb";
~~~

Thay:

~~~java
String jdbcUrl = postgres.getJdbcUrl();
String user = postgres.getUsername();
String password = postgres.getPassword();
~~~

**getJdbcUrl** có thông tin host/mapped port thích hợp theo runtime Testcontainers; việc CI cấu hình sai host vẫn có thể làm endpoint không routable. Đừng giả định chỉ gọi method đó là đủ để bỏ qua network preflight.

### 5.3. Host → container và container → container dùng hai address khác nhau

Một Docker network tùy chỉnh:

~~~java
Network network = Network.newNetwork();

GenericContainer<?> redis = new GenericContainer<>("redis:7-alpine")
    .withNetwork(network)
    .withNetworkAliases("cache")
    .withExposedPorts(6379);
~~~

Khi **container khác cùng Docker network** cần Redis, nó có thể gọi **cache:6379** theo alias. Khi **JVM trên runner/job** cần Redis, dùng:

~~~java
String host = redis.getHost();
int mappedPort = redis.getMappedPort(6379);
~~~

**Không** đưa cache:6379 vào Redis URL của JVM nằm bên ngoài Docker network nếu DNS alias cache chỉ tồn tại trong mạng Docker. **Không** dùng mapped host port khi hai containers đã có internal network alias và kết nối trực tiếp.

### 5.4. Docker-in-Docker host override

Một ví dụ job container nói chuyện với TLS DinD:

~~~text
DOCKER_HOST=tcp://docker:2376
DOCKER_TLS_VERIFY=1
DOCKER_CERT_PATH=/certs/client
TESTCONTAINERS_HOST_OVERRIDE=docker
~~~

Tại topology này, alias **docker** phải resolve từ job container và mapped ports do daemon publish phải có thể truy cập qua địa chỉ đó. Đặt biến **TESTCONTAINERS_HOST_OVERRIDE** chỉ sau khi đã xác minh thực tế bằng network connectivity check.

Tuyệt đối không lấy config DinD và áp sang runner host-native một cách máy móc; ở host-native, **docker** có thể không hề là hostname hợp lệ.

### 5.5. DNS, IP family, proxy, firewall và TLS

Các câu hỏi cần trả lời khi network fail:

- DNS trong **job container** resolve registry và alias docker được không?
- Docker **daemon/container network** resolve và pull image được không? Nó có thể dùng network khác với job.
- Port được publish **trên interface/host nào**? Job có route tới đó không?
- Firewall/security group/k8s network policy có chặn daemon API hay mapped service ports không?
- CI corporate proxy có chặn HTTPS registry hoặc intercept TLS không?
- NO_PROXY đã bao gồm địa chỉ Docker daemon, service aliases hoặc nội bộ cần bypass proxy chưa?
- Host IPv4/IPv6 resolution có phù hợp với listener không?

Không tắt certificate validation để xử lý lỗi CA. Sửa trust store/certificate chain theo quy trình của tổ chức và kiểm tra hostname/TLS.

### 5.6. Test TCP connectivity khác với readiness của service

Mở được TCP port không có nghĩa PostgreSQL sẵn sàng xử lý query; broker cũng có thể mở listener trước khi metadata/cluster sẵn sàng.

Phân biệt:

~~~text
DNS resolves             → host có địa chỉ
TCP connect succeeds     → có listener/network route
TLS handshake succeeds   → trust và protocol phù hợp
Authentication succeeds  → credentials có quyền
SQL SELECT 1 succeeds    → PostgreSQL nhận query
Migration succeeds       → schema đủ cho ứng dụng
Integration assertion    → business behavior chính xác
~~~

**Chạy đến SELECT 1 mới chỉ chứng minh database reachable**. Test còn phải xác nhận schema đã migrate và business invariants.

## 6. Container startup và readiness: tránh Thread.sleep và timeout mù

### 6.1. Phân biệt ba thời điểm trong lifecycle

~~~mermaid
flowchart LR
    P[Image pulled] --> C[Container created]
    C --> S[Process started]
    S --> R[Service ready]
    R --> M[Migrations complete]
    M --> T[Integration test executes]
~~~

Docker Engine báo container **running** khi process chính còn chạy; điều đó không bảo đảm ứng dụng bên trong đã sẵn sàng. Ví dụ PostgreSQL có thể đang khởi tạo data directory, replay WAL hoặc cấu hình authentication.

### 6.2. Dùng readiness semantics của module

PostgreSQLContainer có cơ chế chờ/điều phối đặc thù của Testcontainers. Thông thường:

~~~java
static final PostgreSQLContainer<?> postgres =
    new PostgreSQLContainer<>("postgres:16-alpine")
        .withDatabaseName("integration_db")
        .withUsername("it_user")
        .withPassword("test-only-password");
~~~

Đây là **credentials test-only**, không phải password cho bất kỳ môi trường thật nào. Module JDBC của Testcontainers có nhiệm vụ cung cấp endpoint hợp lệ sau khi container được khởi động đúng, nhưng test vẫn cần migrations sẵn sàng trước khi truy vấn business tables.

### 6.3. Wait strategy cho GenericContainer

Nếu phải sử dụng một image custom không có Testcontainers module chuyên biệt:

~~~java
import java.time.Duration;

import org.testcontainers.containers.GenericContainer;
import org.testcontainers.containers.wait.strategy.Wait;

GenericContainer<?> dependency =
    new GenericContainer<>("registry.example.test/team/stub:1.0")
        .withExposedPorts(8080)
        .waitingFor(
            Wait.forHttp("/health/ready")
                .forPort(8080)
                .forStatusCode(200)
        )
        .withStartupTimeout(Duration.ofSeconds(90));
~~~

Image trong đoạn này là **tên minh họa**, cần thay bằng image đã duyệt. Wait strategy chỉ đáng tin nếu endpoint **/health/ready** thật sự xác nhận mọi dependency cần thiết đã sẵn sàng. Không đánh tráo một endpoint luôn trả 200 thành readiness thật.

Với các protocol không phải HTTP, chọn wait strategy phù hợp (log, listening port, healthcheck hoặc custom application probe), nhưng nên ưu tiên **protocol-level readiness**, không chỉ quan sát port mở.

### 6.4. Startup timeout khác business SLA

| Timeout | Phạm vi | Vì sao khác |
|---|---|---|
| Registry pull timeout | Tải image | Network/rate-limit và image size |
| Container startup timeout | Tạo container và chờ ready | Cold start, disk/CPU |
| Spring context startup timeout | Bean wiring, migrations | Configuration, JDBC, context cache |
| Per-test deadline | Chạy business scenario | Livelock, lock wait, dependency calls |
| CI job timeout | Toàn job | Bảo vệ runner khỏi job treo |
| Cleanup/shutdown timeout | Dừng tasks, containers | Tránh resource leak sang job khác |

Không lấy một **Thread.sleep(5_000)** thay tất cả. Nó gây false failure trên runner chậm và chậm vô nghĩa trên runner nhanh. Dùng **readiness predicate + timeout hữu hạn + diagnostic khi fail**.

### 6.5. Thu container logs khi startup fail

Khi container không ready:

- Xác định **container ID, image name/tag/digest, exit code**.
- Thu **logs có kiểm soát**, không dump nguyên environment vì có thể có secrets.
- Phân biệt lỗi image pull, process crash, authentication, DB init, disk full hay health endpoint sai.
- Giữ timestamps và test correlation ID trong CI artifact nếu chính sách cho phép.

Không tự động in mọi environment variable hoặc Docker inspect toàn bộ container: các trường Env, Mounts, labels đôi khi chứa credentials hoặc đường dẫn nhạy cảm.

### 6.6. Cleanup/reaper (Ryuk) là một phần của runner readiness

Testcontainers thường dùng cơ chế dọn container/network còn sót, trong nhiều cấu hình là **resource reaper/Ryuk**. Trong môi trường có Docker API/socket và network bị hạn chế, helper này có thể không khởi động/kết nối được.

Không coi **TESTCONTAINERS_RYUK_DISABLED=true** là giải pháp chung cho lỗi CI. Tắt cơ chế dọn dẹp khi không có thay thế có thể để lại database containers, networks và volumes qua các lần chạy, làm đầy disk, rò rỉ dữ liệu test và gây flakiness. Nếu môi trường bắt buộc tắt, phải thiết kế **job-scoped cleanup** được giám sát và cô lập runner phù hợp.

### 6.7. Tại sao retry toàn bộ test không phải cách sửa readiness?

Một test lần đầu báo connection refused, lần hai PASS có thể cho thấy:

- Dependency chưa ready.
- Docker mapped port không routable ổn định.
- Spring context cache giữ endpoint cũ.
- CI resource contention.

Thêm retry test toàn bộ mà không sửa nguyên nhân sẽ che lỗi và làm CI tốn tài nguyên. Hãy sửa readiness/lifecycle trước, rồi retry chỉ những operation **idempotent và có policy** nếu business semantics cho phép.

## 7. Java/JUnit: kết nối Testcontainers với Spring TestContext

### 7.1. Thư viện cần thiết

Một dự án dùng Java 21, Spring Boot, Gradle và JUnit Jupiter có thể khai báo các thành phần:

~~~kotlin
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-jdbc")
    runtimeOnly("org.postgresql:postgresql")

    testImplementation("org.springframework.boot:spring-boot-starter-test")
    testImplementation("org.testcontainers:junit-jupiter")
    testImplementation("org.testcontainers:postgresql")
}
~~~

Đây là **ví dụ với quy ước coordinates của một số dòng Testcontainers Java**; tên modules/đường dẫn package và version management có thể thay đổi theo major version được dự án chấp thuận. Chọn version qua BOM/Gradle dependency management tương thích với Spring Boot, không bỏ version trống ở một build không quản lý dependencies rồi kỳ vọng nó tự resolve.

Nếu project dùng Spring Boot BOM, Gradle plugin hoặc version catalog, hãy khai báo dependency theo phương pháp build đã thống nhất. Không chạy tùy ý lệnh nâng mọi dependency lên **latest** giữa một sự cố CI để sửa lỗi Docker networking.

### 7.2. Một integration test tối thiểu có endpoint và SQL thật

Ví dụ sau kiểm chứng Spring context kết nối đúng PostgreSQLContainer qua dynamic properties; giả định migrations đã tạo bảng **inventory_stock**:

~~~java
import java.util.UUID;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

import static org.junit.jupiter.api.Assertions.assertEquals;

@Testcontainers
@SpringBootTest
class PostgreSqlRunnerIT {

    @Container
    static final PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine")
            .withDatabaseName("integration_db")
            .withUsername("it_user")
            .withPassword("test-only-password");

    @DynamicPropertySource
    static void properties(DynamicPropertyRegistry registry) {
        registry.add(
            "spring.datasource.url",
            postgres::getJdbcUrl
        );
        registry.add(
            "spring.datasource.username",
            postgres::getUsername
        );
        registry.add(
            "spring.datasource.password",
            postgres::getPassword
        );
    }

    @Autowired JdbcTemplate jdbc;

    @Test
    void readsAndWritesThroughRealPostgres()
            throws Exception {
        String tenant = "it-" + UUID.randomUUID();
        String sku = "sku-" + UUID.randomUUID();

        jdbc.update(
            """
            INSERT INTO inventory_stock(
                tenant_id, sku, available
            ) VALUES (?, ?, 3)
            """,
            tenant, sku
        );
        try {
            Integer actual = jdbc.queryForObject(
                """
                SELECT available FROM inventory_stock
                WHERE tenant_id = ? AND sku = ?
                """,
                Integer.class, tenant, sku
            );
            assertEquals(3, actual);
        } finally {
            jdbc.update(
                """
                DELETE FROM inventory_stock
                WHERE tenant_id = ? AND sku = ?
                """,
                tenant, sku
            );
        }
    }
}
~~~

Đoạn này cần **Spring Boot application configuration** và migration tương ứng trong project. Nó chỉ xác minh đường đi **Spring JDBC → PostgreSQL thật** và fixture scope. Để kết luận về transaction/idempotency/business API, phải bổ sung tests có HTTP/service và database invariants, không chỉ SELECT thành công.

### 7.3. Dynamic properties thay hardcoded URL

**@DynamicPropertySource** giúp ApplicationContext nhận URL/credentials tương ứng với container đang chạy. Điều này khác hardcode:

~~~properties
spring.datasource.url=jdbc:postgresql://localhost:5432/production
spring.datasource.username=postgres
spring.datasource.password=some-production-secret
~~~

Cấu hình như trên là **anti-pattern nguy hiểm cho integration test**: có thể vô tình kết nối tới DB ngoài phạm vi, hoặc thất bại trên runner DinD. Đặc biệt không commit credentials production vào file properties.

### 7.4. Khi Spring context được cache giữa classes

Ví dụ:

~~~text
Class A starts PostgreSQLContainer A
Spring TestContext creates a DataSource pointing to A
Class A finishes → Testcontainers stops A

Class B reuses a cached Spring ApplicationContext
DataSource vẫn trỏ đến A đã dừng
→ Connection refused
~~~

Đây là lỗi lifecycle/cache, không phải “PostgreSQL đang flaky”. Cần chọn container lifecycle phù hợp với context scope:

- Không reuse context gắn với container đã dừng.
- Nếu shared context qua nhiều classes, thiết kế shared container lifecycle được quản lý và cleanup rõ ràng.
- Nếu dùng **@DirtiesContext**, chỉ dùng để evict context khi cần, không coi nó thay thế DB fixture cleanup.
- Nếu nhiều tests chạy parallel, mỗi test dùng tenant/SKU/testRunId riêng.

### 7.5. Vì sao không bọc mọi test trong @Transactional?

Transaction của JUnit test thread có thể **chưa commit** khi HTTP handler/worker thread cần đọc fixtures. Test-managed rollback không tự rollback transactions đã commit bởi threads khác hoặc side effects Kafka/S3/HTTP.

Một integration test đáng tin nên:

1. Seed fixture đã commit.
2. Gọi API/service đúng Spring bean, tránh tự new class bỏ qua proxy.
3. Đợi operation hoàn tất trong deadline.
4. Đọc lại **authoritative DB state sau commit**.
5. Cleanup dữ liệu **chỉ thuộc test**.

Không dùng TRUNCATE toàn schema trên shared CI database; test khác có thể đang sử dụng.

### 7.6. Kafka container cần bootstrap endpoint riêng

Nếu suite mở rộng sang Kafka, **không** viết bootstrap servers cố định localhost:9092 rồi giả định chạy trên mọi runner. Kafka có advertised listeners/ports cần tương thích với nơi JVM và các containers khác kết nối. Dùng **endpoint do Testcontainers module Kafka cung cấp** và cấu hình Spring qua dynamic properties.

Consumer có thể xử lý bất đồng bộ; assertion cần đợi **eventId/consumer progress/terminal state** thay vì ngủ 500 ms. Việc broker container STARTED không chứng minh application đã consume đúng message.

### 7.7. HTTP stub chạy trong JVM hay container?

Với **MockWebServer** được khởi động trong cùng JVM, TCP server nằm trong network namespace của job JVM. Nếu ứng dụng Spring cũng chạy cùng JVM (MockMvc/SpringBootTest), có thể dùng server URL thực trả về từ MockWebServer. Nhưng nếu app được đóng gói trong **container khác**, **localhost của app container không tới MockWebServer của job JVM**.

Khi đó nên:

- Dùng mock HTTP server **trong Docker network** có alias và internal port, hoặc
- Thiết kế host-gateway mapping phù hợp với runner, hoặc
- Chạy app/JVM cùng namespace được kiểm soát.

Không trộn lẫn URL dành cho JVM với URL dành cho app container. Một bài test endpoint đi qua socket thật phải được định nghĩa rõ **client và server đang ở đâu**.

## 8. Phân loại credential: có ít nhất năm loại khác nhau

### 8.1. Không có “một Docker password” giải quyết mọi thứ

| Credential | Ai sử dụng? | Dùng để làm gì? | Không dùng cho |
|---|---|---|---|
| **Registry pull token** | Job / Docker auth helper / Testcontainers | Pull image từ private registry | Login PostgreSQL, gọi cloud API |
| **Docker daemon TLS client certificate** | Docker CLI/Testcontainers | Xác thực job với remote/DinD Docker API | Registry authentication |
| **PostgreSQL test user/password** | Application JDBC | Login PostgreSQLContainer dành riêng test | Production DB |
| **Cloud workload identity/OIDC** | Job/cloud SDK | Đổi short-lived token lấy quyền cloud sandbox | Quyền Docker Engine |
| **CI platform token** | CI actions/scripts được phê duyệt | Đọc repo, artifact hoặc registry tùy scope | Tất cả tài nguyên mặc định |
| **Service-to-service test token** | HTTP client trong test | Truy cập stub/sandbox được kiểm soát | Auth vào Docker daemon |

Người mới thường gộp các lỗi 401:

~~~text
docker pull → 401 Unauthorized
Testcontainers Docker API → TLS client certificate rejected
PostgreSQL JDBC → password authentication failed
HTTP Quote Service → 401 Unauthorized
~~~

Đây là **bốn ranh giới khác nhau**. Không sửa PostgreSQL password vì Docker registry trả 401.

### 8.2. Pull image từ private registry bằng token scope hẹp

Ví dụ shell cho runner Linux được tin cậy, token được CI truyền theo secret variable:

~~~bash
set -eu
umask 077

# Tách Docker client config của job, không dùng config người dùng chung.
export DOCKER_CONFIG="$(mktemp -d)"
trap 'rm -rf "$DOCKER_CONFIG"' EXIT

printf '%s' "$REGISTRY_PULL_TOKEN" \
  | docker login registry.example.test \
      --username "$REGISTRY_PULL_USER" \
      --password-stdin

docker pull registry.example.test/approved/postgres:16-it
~~~

**Tên registry/image là minh họa.** Không tạo file chứa token bằng echo rồi commit vào repo, không đặt token trực tiếp vào command line argument, không bật shell **set -x** khi đang đăng nhập.

Docker login có thể ghi credential hoặc credential-helper reference vào thư mục **DOCKER_CONFIG**. CI cần bảo đảm thư mục này:

- Được tạo với quyền chỉ job truy cập.
- Không được upload thành artifact/cache.
- Không còn trên runner sau khi kết thúc job.
- Được **Testcontainers JVM** đọc bằng cùng account/DOCKER_CONFIG nếu Testcontainers phải pull image private trực tiếp.

CLI pull thành công mà Testcontainers pull thất bại có thể do JVM chạy dưới **user khác**, DOCKER_CONFIG khác hoặc credential helper không khả dụng. Hãy kiểm tra đúng principal/process, không copy token vào source code.

### 8.3. Registry auth và Docker daemon TLS là hai lớp độc lập

Với remote daemon:

~~~text
Job JVM
  DOCKER_HOST=tcp://docker.example.test:2376
  DOCKER_TLS_VERIFY=1
  DOCKER_CERT_PATH=/run/secrets/docker-client

Docker daemon (mTLS)
  → Pull image từ registry (có auth riêng)
  → Publish PostgreSQL mapped port
~~~

Remote daemon trong ví dụ là endpoint giả định của hạ tầng đã được phê duyệt. **Không mở Docker API ra public Internet**. Chỉ dùng kết nối đã xác thực, có giới hạn mạng và kiểm soát quyền rõ. TLS cert client là tài liệu nhạy cảm, không upload vào logs/artifacts, và nên được phát hành ngắn hạn theo chính sách.

### 8.4. Database test credentials không phải production secret

Với PostgreSQLContainer, có thể dùng username/password **chỉ dành cho DB test**, được tạo khi container khởi động:

~~~java
new PostgreSQLContainer<>("postgres:16-alpine")
    .withUsername("integration_user")
    .withPassword("integration-test-only");
~~~

Tuy giá trị này không phải credential production, vẫn không nên in connection URL có password hoặc log mọi JDBC property. Nếu integration test thật sự gọi một **sandbox database bên ngoài**, dùng credentials short-lived được CI cấp và bảo đảm test không thể ghi sang production.

**Nguyên tắc mạnh:** Để test nghiệp vụ Spring + PostgreSQL, ưu tiên DB test container tự quản lý; không cần đưa production DB password vào runner.

### 8.5. OIDC và credentials cloud ngắn hạn

Khi CI cần quyền truy cập cloud sandbox hoặc private registry trên cloud, ưu tiên **OIDC workload identity/federation** thay cho access key dài hạn:

~~~mermaid
sequenceDiagram
    participant J as CI Job (trusted)
    participant I as CI OIDC Issuer
    participant C as Cloud Identity Provider
    participant R as Sandbox Registry
    J->>I: Request signed OIDC token
    I-->>J: Short-lived identity token
    J->>C: Exchange with bound audience/subject
    C-->>J: Scoped temporary credential
    J->>R: Pull approved image
~~~

Hệ cloud cần trust policy ràng buộc **repository, branch/environment, workflow identity, audience và role permissions**. Không xem việc “job có OIDC token” là đủ nếu trust policy chấp nhận mọi repository hoặc mọi PR.

Nếu provider/CI không hỗ trợ OIDC trong topology hiện tại, dùng **short-lived narrowly scoped secret** với rotation và audit. Không đưa long-lived cloud admin credentials vào một job chỉ cần pull image.

### 8.6. Secret variables không tuyệt đối an toàn

CI masking thường chỉ che các giá trị nhận diện được; biến thể encoded, JSON-escaped, base64, substring hoặc dữ liệu ghép nối có thể lọt qua logs.

Cần:

- Chỉ cấp secrets cho **trusted jobs** có policy.
- Không in environment dump hoặc HTTP Authorization.
- Không upload ~/.docker, ~/.gradle/gradle.properties chứa token, test application secrets hoặc Docker inspect raw.
- Giới hạn file permissions và lifetime.
- Tránh truyền secrets vào build arguments/image layers, nơi chúng có thể lưu trong history.
- Dọn temporary token/cert khi job kết thúc và thay credential nếu bị lộ.
- Dùng test identities tách biệt, có quyền tối thiểu.

Một container chạy trên runner cũng có thể đọc files/mounts được cấp. Vì vậy đừng mount cả home directory hoặc thư mục secrets vào service container chỉ vì test cần một volume.

### 8.7. Fork PR và mã không đáng tin

Pull request từ fork hoặc contribution chưa được duyệt có thể chứa Java test code, Gradle script hoặc Dockerfile do người gửi kiểm soát. Các bước này **thực thi code tùy ý trên runner**.

**Không**:

- Cấp registry/cloud secrets nhạy cảm cho PR chưa đáng tin.
- Cấp Docker host socket quyền cao trên self-hosted runner chứa tài nguyên nội bộ.
- Sử dụng workflow có quyền write rộng để checkout và chạy code PR không đáng tin.
- Cho phép PR tùy ý chọn private image và mount secret volume.

**Có thể**:

- Chạy untrusted tests trên runner ephemeral, bị cô lập, không có production credentials.
- Chỉ pull public/approved images cho PR.
- Chạy job cần secrets sau khi code được duyệt trong trusted branch/workflow riêng.
- Ràng buộc job permissions và identity trust policy.

**Docker socket, DinD privileged service và cache chia sẻ đều phải được coi là bề mặt tấn công**, không chỉ là công cụ giúp test nhanh.

## 9. Thiết kế pipeline CI: các bước và evidence cần thu

### 9.1. Pipeline tối thiểu có các gate tách biệt

~~~mermaid
flowchart TD
    A[Checkout trusted code + Gradle wrapper] --> B[Setup JDK và cache có chính sách]
    B --> C[Docker daemon / DNS / TLS preflight]
    C --> D[Registry auth & approved image pull]
    D --> E[JUnit + Spring TestContext + Testcontainers]
    E --> F[Verify test counts + JUnit XML]
    F --> G[Publish sanitized artifacts]
    G --> H[Cleanup ephemeral resources]
    C -->|Fail| X[Report infrastructure failure]
    D -->|Fail| X
    E -->|Fail| Y[Report test failure + bounded diagnostics]
    F -->|No tests| Z[Mark NOT RUN / fail policy]
~~~

Tách các gate giúp tránh một dòng build failure chung:

~~~text
CI FAIL
~~~

Thành một lỗi rõ nghĩa:

~~~text
INFRA: Docker daemon unavailable
IMAGE: private registry pull denied
BOOT: PostgreSQL startup timeout
APP: Spring context/migration failed
TEST: business invariant violated
REPORT: no integration test results generated
~~~

### 9.2. Một thứ tự chạy hợp lý

1. **Checkout** code/Gradle wrapper từ nguồn tin cậy; không chạy script từ PR trước khi kiểm soát quyền runner.
2. **Setup JDK** đúng version build yêu cầu.
3. **Verify Docker API**, daemon version/platform và quyền job user.
4. **Authenticate/pull** approved images bằng quyền chỉ đọc nếu cần.
5. **Execute tests** với Testcontainers, migration và fixtures riêng.
6. **Validate reports**: số test suites/cases mong đợi lớn hơn 0; không coi skipped/absent là PASS.
7. **Publish bounded diagnostics** khi fail và kết quả JUnit theo retention policy.
8. **Cleanup** test-owned resources; runner ephemeral được hủy sau job là lớp cô lập bổ sung.

Không được ngụy tạo “test pass” từ việc Docker service start thành công. Một startup check khác với business assertions; cả hai cần tồn tại.

### 9.3. Phân biệt các kết quả công bố

| Trạng thái | Định nghĩa | Pipeline nên phản ánh |
|---|---|---|
| **PASS** | Test đã thực thi, assertions đạt | Success |
| **FAIL_TEST** | Assertions hoặc application behavior sai | Failure với JUnit XML |
| **FAIL_INFRA** | Runner/Docker/registry/network không cho test chạy | Failure hoặc infrastructure blocked, không báo test PASS |
| **FAIL_SETUP** | Spring context/migrations không khởi động | Failure và log startup có kiểm soát |
| **NOT_RUN** | Không tìm thấy/chưa cấu hình integration tests | Failure theo release gate; không âm thầm success |
| **SKIPPED_BY_POLICY** | Job chủ ý không chạy theo event/trust policy | Hiển thị rõ lý do, không dùng thay PASS |
| **INCONCLUSIVE** | Timeout sau side effect, chưa reconcile outcome | Không kết luận business success |

Đây là **taxonomy khuyến nghị cho báo cáo**, không phải tên status mặc định của mọi CI provider. Một CI system có thể chỉ hiển thị passed/failed/skipped, nhưng report nội bộ nên giữ nguyên **nguyên nhân**.

## 10. GitHub Actions: Linux hosted runner với PostgreSQL Testcontainers

### 10.1. Điều kiện sử dụng ví dụ

Giả sử:

- Repo có **Gradle wrapper đã được kiểm tra**, Java 21 và Spring Boot application.
- Task **integrationTest** đã được project cấu hình, chứa test gọi PostgreSQLContainer.
- CI chạy trên **Linux hosted runner** có Docker daemon usable.
- Các image test là public/approved, **không cần registry private secrets cho pull request**.
- Migrations đã được cấu hình chạy trong integration test context.

Ví dụ workflow:

~~~yaml
name: integration-tests

on:
  pull_request:
  push:
    branches: [main]

permissions:
  contents: read

jobs:
  integration:
    runs-on: ubuntu-24.04
    timeout-minutes: 30
    steps:
      - name: Checkout
        uses: actions/checkout@v4

      - name: Set up Java
        uses: actions/setup-java@v4
        with:
          distribution: temurin
          java-version: '21'

      - name: Docker preflight
        run: |
          set -eu
          java -version
          docker version
          docker info --format 'Server={{.ServerVersion}} OS={{.OSType}} Arch={{.Architecture}}'

      - name: Execute integration suite
        run: |
          set -eu
          chmod +x ./gradlew
          ./gradlew --no-daemon --console=plain test integrationTest

      - name: Verify integration JUnit reports exist
        if: always()
        run: |
          set -eu
          test -d build/test-results/integrationTest
          find build/test-results/integrationTest \
            -name 'TEST-*.xml' -print | grep -q .

      - name: Archive test reports
        if: always()
        uses: actions/upload-artifact@v4
        with:
          name: integration-test-reports
          path: |
            build/test-results/test/
            build/test-results/integrationTest/
            build/reports/tests/
          if-no-files-found: warn
          retention-days: 7
~~~

**Đây là ví dụ workflow minh họa, không phải file đã được kiểm tra chạy trong repo của bạn.** Action versions/runner images thay đổi theo thời gian; ở môi trường bảo mật cao, tổ chức nên **pin Actions theo commit SHA đã duyệt**, review quyền và cập nhật có kiểm soát. Không xem các tag version ở ví dụ là khuyến cáo “mới nhất” trong mọi thời điểm.

### 10.2. Vì sao không cấu hình TESTCONTAINERS_HOST_OVERRIDE mặc định?

Với JVM chạy trực tiếp trên Linux hosted runner, Docker Engine thường sẵn sàng qua Unix socket và Testcontainers có thể tự chọn host address. Thêm biến **TESTCONTAINERS_HOST_OVERRIDE=docker** khi hostname docker không tồn tại có thể làm kết nối PostgreSQL thất bại.

Chỉ đặt host override cho topology **job container / DinD / remote daemon** thực sự cần và đã được kiểm chứng.

### 10.3. Kiểm tra có file báo cáo chưa đủ để kết luận tests đã chạy

Điều kiện file XML tồn tại là **guard tối thiểu**, không phải chứng nhận mọi expected tests đã chạy. Một report chỉ có **tests=0** hoặc toàn bộ skipped cũng không chứng minh business assertions đã được thực thi.

Cần thêm gate của tổ chức:

- Tổng **integration tests discovered/executed** lớn hơn 0.
- Các test suites bắt buộc được tìm thấy.
- Skipped tests nằm trong allowlist chính sách.
- Không có assertions failures hay uncaught infrastructure errors.
- Report gắn với đúng commit/runner/image versions.

Khi Gradle version hỗ trợ failure on no discovered tests hoặc CI parser có thể đánh giá XML counters, bật policy phù hợp; không chấp nhận một folder báo cáo cũ từ Gradle cache như bằng chứng job hiện tại.

### 10.4. Không cấp secrets cho workflow PR minh họa

Workflow trên **không** login private registry, không dùng production DB và không đòi cloud token. Nếu sau này cần pull private images, thêm **một job/trigger trusted riêng** với token read-only và gate duyệt code. Không gắn cloud admin token vào workflow đang checkout code từ pull request bất kỳ.

### 10.5. Tại sao upload reports luôn chạy?

Khi integration test FAIL, người vận hành cần:

- JUnit XML với test case thất bại.
- HTML test report hoặc logs có kiểm soát.
- Docker/registry/setup failure category.
- Phiên bản image, Java, PostgreSQL và test correlation ID.

**if: always()** giúp archive ngay cả khi test step fail. Nhưng artifact step **không được làm kết quả test thành success**; CI status phải giữ failure và không bỏ qua lỗi bằng cách dùng continue-on-error ở test step mà không có gate khác.

### 10.6. Cảnh báo Gradle task

Nếu project chỉ có **test** task, lệnh:

~~~bash
./gradlew test integrationTest
~~~

sẽ fail vì **integrationTest** chưa được khai báo. Đó là cấu hình build chưa hoàn tất, không phải lỗi Docker. Cần định nghĩa Gradle JVM Test Suite hoặc source set/task tương ứng, hoặc chạy tests đã gắn tag bằng task mà project thực sự sử dụng.

Một hướng cấu hình khái niệm:

~~~kotlin
// build.gradle.kts: minh họa cho project đã chọn
// Gradle JVM Test Suite plugin và versions phù hợp.
testing {
    suites {
        val integrationTest by registering(JvmTestSuite::class) {
            useJUnitJupiter()
            dependencies {
                implementation(project())
            }
        }
    }
}
~~~

Đây là **đoạn khung**; project còn phải khai báo integration-test dependencies và dependency management cho suite, test task ordering, source sets, Java toolchain và Gradle version tương thích. Không sao chép rồi mặc định mọi dự án đã có task và Testcontainers dependency.

## 11. GitLab CI: Docker-in-Docker có TLS và endpoint mapping

### 11.1. Điều kiện hạ tầng quan trọng nhất

Ví dụ sau yêu cầu một **GitLab Runner đã được quản trị viên cấu hình cho DinD service**, trong đó:

- Runner support Docker services và isolated runner per trusted job.
- Docker-in-Docker daemon chạy qua **TLS**, với shared client certificates volume nếu hạ tầng yêu cầu.
- Job image có **JDK 21 + Docker CLI + shell/CA certificates**; dùng image do tổ chức duyệt, không giả sử docker:cli đã có Java.
- DNS alias **docker** được job container resolve.
- Privileged mode nếu runtime cần được giới hạn ở runner đáng tin, không dùng chung với untrusted PR.

### 11.2. Pipeline khung cho trusted runner

~~~yaml
stages:
  - test

integration_test:
  stage: test
  image: registry.example.test/ci/jdk21-dockercli:approved
  tags:
    - trusted-dind
  services:
    - name: docker:27-dind
      alias: docker
  variables:
    DOCKER_HOST: "tcp://docker:2376"
    DOCKER_TLS_CERTDIR: "/certs"
    DOCKER_TLS_VERIFY: "1"
    DOCKER_CERT_PATH: "/certs/client"
    TESTCONTAINERS_HOST_OVERRIDE: "docker"
  before_script:
    - java -version
    - docker version
    - docker info
  script:
    - chmod +x ./gradlew
    - ./gradlew --no-daemon --console=plain test integrationTest
  artifacts:
    when: always
    paths:
      - build/reports/tests/
    reports:
      junit:
        - build/test-results/test/TEST-*.xml
        - build/test-results/integrationTest/TEST-*.xml
    expire_in: 7 days
~~~

Image **registry.example.test/...** là placeholder, không phải image có thể pull ngay. Tags **docker:27-dind** và **approved** chỉ minh họa major version/approval; khi triển khai, pin/kiểm chứng images và job image tương thích với runner. Cấu hình TLS chỉ hoạt động nếu DinD service và job chia sẻ client certificates đúng đường dẫn; tạo biến mà không có certs sẽ không tự làm TLS chạy.

### 11.3. Kiểm tra luồng mạng trong DinD

~~~text
Test JVM (job container)
  → docker:2376 (TLS)       [Docker API]
  → docker:dynamicPort      [mapped PostgreSQL service]

Docker daemon (DinD service)
  → OCI registry           [pull image]
  → PostgreSQL container   [create/start/cleanup]
~~~

**DOCKER_HOST** và **TESTCONTAINERS_HOST_OVERRIDE** có mục đích khác nhau. Nếu **docker version** thành công nhưng JDBC không tới database, kiểm tra override/routability/mapped port, không vội sửa TLS daemon.

### 11.4. Đừng dùng plaintext DinD như mặc định bảo mật

Ví dụ **DOCKER_HOST=tcp://docker:2375** không có TLS có thể xuất hiện trong một số cấu hình phòng lab. Nhưng Docker API có quyền thao tác container/mount, nên plaintext TCP không được dùng vô điều kiện trên shared hoặc không đáng tin network. Hãy dùng **DinD TLS** hoặc topology khác được security team phê duyệt, với runner isolation rõ.

### 11.5. Tại sao image có Docker CLI vẫn không đủ?

**docker:cli** chỉ đáp ứng client Docker; test Spring Boot còn cần Java, Gradle wrapper và các system CA trust cần thiết. Nếu dùng Alpine-based job image để cài JDK lúc job chạy, startup time, package availability và OS compatibility có thể thay đổi. Một **job image đã duyệt** có JDK + Docker CLI + CA bundle giúp CI tái lập tốt hơn.

### 11.6. GitLab runner permissions và PR risk

DinD thường đòi quyền kernel/container đặc biệt tùy runtime. Đừng bật **privileged=true** trên runner có thể nhận arbitrary jobs từ mọi repository. Tạo runner/tag/protected branch policy riêng, giới hạn registry credentials và reset/replace runner sau job theo isolation policy.

## 12. Jenkins hoặc self-hosted runner: đặc quyền, lifecycle và credential binding

### 12.1. Một Jenkinsfile trên trusted Linux agent

~~~groovy
pipeline {
    agent { label 'trusted-linux-docker-jdk21' }
    options {
        timeout(time: 30, unit: 'MINUTES')
    }
    stages {
        stage('Docker preflight') {
            steps {
                sh 'java -version'
                sh 'docker version'
                sh 'docker info --format "{{.ServerVersion}}"'
            }
        }
        stage('Integration tests') {
            steps {
                sh './gradlew --no-daemon test integrationTest'
            }
        }
    }
    post {
        always {
            junit(
                allowEmptyResults: false,
                testResults: 'build/test-results/**/TEST-*.xml'
            )
            archiveArtifacts(
                artifacts: 'build/reports/tests/**/*',
                allowEmptyArchive: true
            )
        }
    }
}
~~~

**Giả định:** agent đã có JDK, Docker daemon và Gradle wrapper chạy được; Jenkins có JUnit/reporting plugins phù hợp. Không chạy đoạn này trên một node shared có secrets nhạy cảm và nhận PR code không tin cậy.

### 12.2. Jenkins credential binding đúng tầng

Khi trusted job cần registry pull:

~~~groovy
withCredentials([
    usernamePassword(
        credentialsId: 'registry-read-only',
        usernameVariable: 'REGISTRY_USER',
        passwordVariable: 'REGISTRY_TOKEN'
    )
]) {
    sh '''
        set +x
        printf '%s' "$REGISTRY_TOKEN" |
          docker login registry.example.test \
            -u "$REGISTRY_USER" --password-stdin
        docker pull registry.example.test/approved/postgres:16-it
    '''
}
~~~

Trong production, nên tạo **DOCKER_CONFIG riêng** và dọn sau job; đối với credential helpers, bảo đảm Testcontainers JVM đọc được auth context phù hợp. Jenkins credentials masking **không thay** cho quyền tối thiểu, runner isolation và không in secrets.

### 12.3. Self-hosted runner cần cleanup mạnh hơn hosted ephemeral

Trên self-hosted runner dài hạn, containers/networks/images từ jobs trước có thể còn lại nếu job bị kill. Cần:

- Giới hạn job concurrency và phạm vi runner.
- Cleanup resources theo labels/job owner, không xóa bừa container của job khác.
- Giám sát disk volumes, stale containers, inode, memory.
- Quy trình rotate credentials/replace host khi nghi ngờ compromise.
- Không reuse data volume của integration PostgreSQL qua nhiều jobs trừ khi test đã thiết kế đặc biệt.

**Không** chạy lệnh Docker prune toàn hệ thống kèm xóa volumes trên một host Docker dùng chung như “cách sửa nhanh”: nó có thể xóa image/volume/container của người khác hoặc phá pipeline đang chạy. Chỉ cleanup tài nguyên thuộc job hoặc sử dụng runner ephemeral.

### 12.4. So sánh trách nhiệm cleanup

| Loại runner | Cleanup chủ yếu | Phòng ngừa lỗi |
|---|---|---|
| Hosted ephemeral | Job/container runtime bị hủy sau chạy | Không làm rò secrets qua artifacts/caches |
| Self-hosted ephemeral | Dọn VM/runner sau mỗi job | Không snapshot image với token còn sót |
| Self-hosted persistent | Testcontainers + job-owned cleanup và monitoring | Không dùng toàn bộ Docker prune trên shared host |
| DinD per job | Dừng DinD service và volumes thuộc job | Không share certs/daemon storage giữa tenants |
| Remote shared daemon | Ownership labels và scoped cleanup được điều phối | Cấm đụng containers của job khác |

Runner ephemeral là lựa chọn tốt để cô lập, nhưng **không thay thế** cấu hình credential scopes và việc giới hạn Docker API access. Một job bị tấn công vẫn có thể truy cập mọi thứ được cấp cho nó trong thời gian chạy.

## 13. Test reports: biến một integration run thành bằng chứng có thể kiểm toán

### 13.1. JUnit XML chứa thông tin gì?

Một bản ghi JUnit test report thường có:

~~~xml
<testsuite name="ReservationIntegrationIT"
           tests="3" failures="1" errors="0" skipped="0">
  <testcase name="replayDoesNotDoubleReserve">
    <failure message="Expected stock=3 but found stock=1">
      Assertion failed after transaction commit
    </failure>
  </testcase>
</testsuite>
~~~

Đây là XML minh họa. Mỗi tool Gradle/JUnit/report plugin có cấu trúc khác nhau; không giả định mọi testsuite XML luôn chứa đúng cùng attributes hoặc failure stack format.

**Evidence cần thiết:** commit SHA, test suite/test case identity, số tests thực thi, trạng thái PASS/FAIL/SKIPPED, thời lượng, lỗi chẩn đoán, Java/PostgreSQL/Testcontainers image versions và test data correlation ID nếu cần.

### 13.2. Hai báo cáo không thể thay cho nhau

| Báo cáo | Trả lời | Không tự chứng minh |
|---|---|---|
| Docker daemon preflight | Docker API reachable không? | JUnit assertions |
| Image pull result | Image tải được không? | PostgreSQL ready |
| Container logs/health | Service process có sẵn sàng không? | Business invariants |
| JUnit XML | Tests nào chạy và passed/failed? | Mọi external side effects ngoài test scope |
| DB readback/assertions | State committed đúng chứ? | Client nhận response trên mạng thật nếu MockMvc |
| Kafka/consumer report | Event đã processed/dedup chưa? | Hoạt động mọi region production |
| Artifact manifest | Report của commit/testRun nào? | Kết quả đúng nếu file cũ bị reuse |

Không công bố “integration OK” chỉ dựa vào container healthcheck. Một Kafka broker ready nhưng consumer thiếu offset/processing có thể làm business flow sai.

### 13.3. Tránh báo cáo giả do skipped tests hoặc task không chạy

Các trường hợp phải nhận diện:

~~~text
BUILD SUCCESSFUL
0 tests executed
~~~

hoặc:

~~~text
All integration tests skipped: Docker not available
Gradle exit code 0
~~~

Nếu release gate bắt buộc integration evidence, cả hai đều phải coi là **NOT RUN/BLOCKED**, không phải PASS. Dùng cơ chế test discovery/config của build tool, XML counters và test suite allowlist để phát hiện.

Đặc biệt: **Testcontainers skip khi Docker không có** không được biến thành “mọi kiểm thử tích hợp đã đạt”, trừ khi chính sách chỉ yêu cầu unit tests cho event hiện tại và báo rõ phạm vi.

### 13.4. Artifact retention, quyền truy cập và redaction

Artifacts có thể chứa:

- SQL query parameters hoặc tenant IDs.
- HTTP request/response bodies.
- JDBC URLs, headers hoặc temporary credentials.
- Application startup logs.
- Full exception stacks với đường dẫn nội bộ.

Trước khi upload:

1. Không ghi Authorization, DB password, registry token, Docker TLS certs.
2. Dùng fake customer data và test-safe identifiers.
3. Giới hạn files/log lines và retention days.
4. Giới hạn ai được tải artifacts.
5. Thực hiện secret scanning/redaction nếu có policy.
6. Không upload home, Docker config, env dump, service account token.

**Chỉ vì một log hữu ích cho debug không có nghĩa được phép đưa nó vào artifact công khai.**

### 13.5. Trạng thái hạ tầng phải tách khỏi assertion failure

Một lỗi:

~~~text
No valid Docker environment could be found
~~~

là **FAIL_INFRA**, không nói gì về transaction/rollback logic. Một lỗi:

~~~text
Expected reservation count=1, actual=2
PostgreSQL connection and migration succeeded
~~~

là **FAIL_TEST** vì invariant bị vi phạm. CI dashboard/report nên hiển thị loại lỗi để người sở hữu tầng tương ứng xử lý, thay vì gắn nhãn “flaky” cho tất cả.

### 13.6. Không che test failure bằng artifact upload success

Nếu test step trả nonzero, một bước upload artifact chạy theo **always** phải giữ pipeline đỏ. Không dùng continue-on-error cho test bắt buộc, không ép exit 0 chỉ để report upload thành công.

Khi muốn tạo báo cáo tổng hợp sau nhiều stages, tách **test execution status** và **report publication status**. Tình huống report storage outage có thể là lỗi báo cáo riêng, không được chỉnh lại kết quả assertion đã có.

### 13.7. Coverage chưa chắc bao trùm integration correctness

Coverage statement/branch cao không chứng minh:

- Transaction đã commit/rollback trên PostgreSQL thật.
- Kafka event không duplicate về mặt business effect.
- HTTP dependency lỗi 429/503 được map đúng.
- Không oversell dưới concurrency.
- Runner thật sự có đủ permission để khởi tạo dependency.

Coverage là tín hiệu bổ sung, không thay thế contract/invariant tests hoặc runner preflight.

## 14. Tài nguyên runner: CPU, RAM, disk, mạng và giới hạn song song

### 14.1. Tính tổng tài nguyên, không chỉ heap của Gradle

Một job với Spring integration tests có thể dùng:

~~~text
Runner memory budget
  ├─ JVM chạy Gradle
  ├─ JVM process/fork chạy JUnit + Spring ApplicationContext
  ├─ Docker Engine hoặc DinD service
  ├─ PostgreSQL container + shared buffers
  ├─ Kafka broker container (nếu có)
  ├─ HTTP stub / Redis / MinIO containers
  ├─ Filesystem cache / page cache
  └─ Log buffers + runner agent
~~~

Nếu JVM được cấp quá nhiều heap nhưng PostgreSQL/Kafka bị cạn RAM, test sẽ fail vì **container bị OOMKilled** hoặc database connection reset. Nếu containers được cấp RAM lớn mà Gradle quá thiếu heap, Spring TestContext khởi động chậm/OutOfMemoryError.

**Không dùng một con số sizing cố định cho mọi module.** Một bộ PostgreSQL-only tests khác rất nhiều với bộ PostgreSQL + Kafka + storage cùng khởi động.

### 14.2. Ước lượng capacity theo peak concurrency

Các biến cần đo:

- **JVM test forks**: Gradle maxParallelForks hoặc test task configuration.
- **JUnit parallel methods/classes**: cùng lúc tạo bao nhiêu PostgreSQLContainer?
- **Concurrent test workers**: mỗi test tự spawn ExecutorService/virtual threads bao nhiêu tasks?
- **Hikari max pool size**: mỗi Spring context có bao nhiêu connections?
- **Containers per test context**: PostgreSQL, Kafka, Redis, stub.
- **Docker daemon memory/storage overhead**.
- **Image pull cold start** và registry download bandwidth.

Ví dụ:

~~~text
2 Gradle test forks
× 3 JUnit classes chạy song song mỗi fork
× 1 PostgreSQL container / class
= có thể tới 6 PostgreSQL containers cùng khởi tạo
~~~

Đây là **ước lượng capacity worst-case**, không phải cấu hình khuyến nghị. Nếu runner chỉ đủ tài nguyên cho hai containers, test có thể chậm hoặc timeout. Thay vì nới bừa deadlines, giảm parallelism, share context/container có kiểm soát hoặc dùng runner lớn hơn.

### 14.3. Database connection pool và max_connections

Giả sử:

~~~text
Spring contexts đồng thời = 4
Hikari maxPoolSize/context = 10
Potential JDBC connections = 40
~~~

Nếu dùng **một shared PostgreSQL instance** với giới hạn thấp, test có thể gặp **too many clients** hoặc pool acquisition timeout. Nếu mỗi context sở hữu PostgreSQL container riêng thì tải dàn trải nhưng tốn RAM/CPU. Cần xác định topology và cấu hình Hikari/PostgreSQL theo thực tế.

Đặc biệt, việc tăng số Java worker threads không đồng nghĩa tăng số JDBC connections. Nếu pool nhỏ, workers chờ connection và test có thể đang kiểm tra **pool saturation**, không còn chỉ kiểm tra concurrency invariant.

### 14.4. Disk và inode thường bị quên

Disk của runner dùng cho:

- Docker image layers và downloaded manifests.
- Container writable layers, PostgreSQL WAL/data.
- Kafka topic segments và consumer logs.
- Gradle dependency cache.
- JUnit HTML/XML/artifacts và application logs.
- Temporary files cho multipart upload.

Khi gần hết disk hoặc inode, lỗi có thể hiện thành:

~~~text
no space left on device
unable to write PostgreSQL WAL
container exit code 1
image extraction failed
~~~

Đừng quy các lỗi này thành transaction logic fail. Theo dõi disk **trước và sau job**, dọn đúng ownership. Với self-hosted runner, cleanup phải tránh làm ảnh hưởng jobs cùng host.

### 14.5. Network bandwidth và registry pull storms

Nhiều jobs đồng thời khởi động Kafka/PostgreSQL images có thể tạo pull storm, chạm rate limit hoặc khiến timeouts tăng. Các lựa chọn:

- Private registry mirror được duyệt.
- Pull-through cache với policies và kiểm tra digest.
- Preload image được quản lý trên ephemeral runner image.
- Chọn image slim nếu không làm thay đổi behavior cần test.
- Giới hạn parallel cold-start jobs.

**Không reuse một database data volume có dữ liệu cũ để tiết kiệm pull time**; image layer reuse và dữ liệu fixture share là hai thứ khác nhau.

### 14.6. OOM, SIGKILL và retry chính xác

Khi container chết do memory pressure:

~~~text
PostgreSQL container OOMKilled
JDBC socket reset
JUnit test reports SQLException
~~~

Root cause là **runner capacity**, không tự kết luận SQL business logic sai. Kiểm tra exit code, OOM flags, dmesg/k8s termination reason khi được phép, resource graphs và number of concurrent containers. Không chỉ retry test đến khi may mắn được scheduling tốt hơn.

### 14.7. Pin Java, Gradle, Docker và Testcontainers theo tổ hợp đã kiểm chứng

Khả năng tương thích cần xét:

- Java version/bytecode của project.
- Gradle Wrapper version và JVM support.
- Spring Boot và Spring Framework version.
- Testcontainers module versions và Docker API compatibility.
- PostgreSQL/Kafka image major versions và driver/protocol.
- Runner OS/architecture và Docker daemon version.

Không “fix” lỗi bằng cách nâng tất cả thành phần lên bản bất kỳ cùng lúc. Khi đổi version, thay từng lớp có kiểm soát, chạy migration/integration tests và ghi versions vào báo cáo.

## 15. Troubleshooting theo tín hiệu: lỗi xảy ra ở tầng nào?

### 15.1. Ma trận triệu chứng → ranh giới → bước kiểm tra

| Triệu chứng | Ranh giới nghi ngờ | Bước kiểm tra đầu tiên |
|---|---|---|
| Cannot connect to Docker daemon | Job → Docker API | Docker info, socket/DOCKER_HOST/TLS |
| No valid Docker environment | Testcontainers provider detection | Docker API reachable từ **cùng JVM/user**? |
| Permission denied docker.sock | Socket authorization | Runner identity, socket permissions, policy |
| Client certificate rejected | Docker API TLS | Cert path, chain, hostname, expiration |
| Registry unauthorized | Daemon/CLI → registry | Pull token scope, registry login, image path |
| Pull rate limit | Daemon → registry | Authentication, mirror/cache, job concurrency |
| Manifest unknown | Image reference | Name/tag/digest/registry |
| No matching manifest for platform | OCI image ↔ CPU arch | Linux amd64/arm64, multi-arch manifests |
| Container exit early | Image process/container runtime | Exit code + bounded logs |
| Resource reaper cannot connect | Ryuk / helper network | Daemon API, helper ports, runner isolation |
| UnknownHostException: docker | Job DNS/CI services | Is DinD alias registered and resolvable? |
| JDBC connection refused | JVM → mapped port | getHost/getMappedPort, override, readiness |
| Password authentication failed | JDBC → PostgreSQL | Test credentials, driver, DB name |
| Relation does not exist | Migration/schema | Flyway/Liquibase ran on right DataSource? |
| Kafka bootstrap works then fails | Advertised listeners | Broker endpoint returned to JVM/container |
| HTTP 503 from fake dependency | Application/downstream test contract | Stub scenario, retry/error mapping |
| Timeouts only in parallel CI | Resources/lifecycle/fixtures | CPU/RAM, pool, fork count, shared state |
| 0 tests executed | Build/test discovery | JUnit engine, task/source set/tags/filters |
| Tests pass but artifact missing | CI reporting stage | Reports path, permissions, archive condition |

**Một dòng lỗi chưa đủ để đoán chắc nguyên nhân.** Bảng này chỉ chọn thứ tự kiểm tra, không thay thế evidence/trace/log từ đúng boundary.

### 15.2. Runbook A — No valid Docker environment

~~~text
Testcontainers initialization:
  Could not find a valid Docker environment
~~~

Thứ tự xử lý:

1. Xác nhận test JVM thực sự chạy trên runner/job image mong đợi.
2. Chạy **docker info** trong cùng job environment và cùng quyền nếu có thể.
3. Kiểm tra **DOCKER_HOST**, socket, TLS certs hoặc rootless socket path.
4. Nếu CLI chạy nhưng Java không, kiểm tra env variables/process user và Testcontainers provider compatibility.
5. Nếu đang ở Kubernetes/sidecar, xác nhận provider Docker API tồn tại, không chỉ containerd.
6. Không tự động skip test và báo PASS.

**Không** chuyển integration suite sang H2 chỉ để tránh cần Docker; khi đó bài test không còn chứng minh PostgreSQL SQL/locking/transaction behavior.

### 15.3. Runbook B — Pull image thất bại

~~~text
Failure: registry.example.test/approved/postgres:16-it
Reason: unauthorized
~~~

Kiểm tra:

1. Image reference có đúng registry/repository/tag không?
2. Token có scope pull/read trên repo đó không? Token còn hạn?
3. Docker client **và JVM Testcontainers** có đọc cùng auth config/credential helper không?
4. Daemon có thể kết nối registry qua DNS/TLS/proxy không?
5. Runner arm64 có cần multi-architecture image không?
6. Không copy registry admin token vào test source hoặc mở quyền toàn registry.

Nếu image đã được preload bằng daemon nhưng Testcontainers vẫn cố pull, kiểm tra **image pull policy** và reference/digest khác nhau. Không ép tắt pull/supply-chain policy vô điều kiện.

### 15.4. Runbook C — Docker version PASS, PostgreSQL refused

~~~text
docker version: OK
postgres container: RUNNING
Application exception: java.net.ConnectException: Connection refused
~~~

Kiểm tra:

1. **JVM đang ở đâu?** Host hay job container?
2. **PostgreSQL internal port** và Docker **mapped host port** có giống điều test cấu hình?
3. Spring nhận URL từ **postgres.getJdbcUrl()** hay từ application.properties cứng?
4. Với DinD, **TESTCONTAINERS_HOST_OVERRIDE=docker** có phù hợp và DNS docker resolvable?
5. Docker network route/mapped port/firewall có cho JVM truy cập?
6. PostgreSQL đã ready và chạy init scripts/migrations xong chưa?
7. Credentials/database name đúng không?

**Không** thay mọi URL bằng localhost:5432: điều đó có thể làm test vô tình kết nối DB khác trên runner, tạo false PASS nguy hiểm.

### 15.5. Runbook D — Container ready nhưng Flyway fail

~~~text
PostgreSQL accepts connections
Flyway migration failed: relation already exists
~~~

Đây là lỗi **schema/migration lifecycle**, không phải Docker daemon. Kiểm tra:

- Test database có thật sự mới/trống không?
- Container có bị reuse với schema cũ hoặc volume persistent không?
- Migrations có thứ tự/chạy đúng schema và user không?
- App/test context có chạy migration hai lần do cấu hình chồng chéo?
- Có test classes chạy song song cùng schema không?

Nếu cần reset DB, reset **test-owned database/namespace**, không drop toàn bộ server/schema chung của suite khác.

### 15.6. Runbook E — Testcontainers helper/Ryuk fail

~~~text
Container reaper not ready / helper connection refused
~~~

Kiểm tra helper image pull, Docker daemon API accessibility, mapped port reachability và policy network/capabilities của runner. Tùy version và môi trường, helper có thể dùng cơ chế khác nhau. Không tắt resource reaper toàn cục nếu chưa có thay thế cleanup đáng tin; một lần CI qua được nhưng để lại containers là lỗi vận hành.

### 15.7. Runbook F — TLS handshake hoặc proxy

~~~text
SSLHandshakeException: PKIX path building failed
~~~

Xác định TLS thất bại ở đâu:

- Docker daemon API mTLS?
- OCI registry HTTPS?
- JDBC PostgreSQL TLS?
- HTTP dependency HTTPS?
- Java truststore vs OS CA store?

Khác vị trí sẽ có giải pháp khác nhau. **Không tắt TLS verification hoặc bỏ hostname verification để “fix” CI.** Dùng CA chain được duyệt, cert rotation/expiry monitoring, proxy/no_proxy phù hợp và kiểm tra Java truststore nếu JVM dùng khác OS trust.

### 15.8. Runbook G — CI timeout nhưng local ổn định

Kiểm tra theo thứ tự:

1. Test có đang **pull image lạnh** quá lâu không?
2. Runner CPU/memory/disk có đủ và containers có OOM không?
3. Gradle/JUnit parallel forks có tăng tổng Hikari connections không?
4. Spring TestContext có cache context trỏ container đã stop không?
5. Test có **Thread.sleep** thay vì readiness/event checkpoint không?
6. Có JDBC row lock hoặc background writer chưa dừng không?
7. Có fixture tenant/SKU bị dùng chung giữa tests không?

Đừng chỉ tăng toàn bộ timeout lên gấp mười rồi gọi vấn đề đã giải quyết. Phân biệt **startup**, **business operation**, **polling eventual state** và **cleanup** deadlines.

## 16. Security hardening: Docker access và secrets là ranh giới tin cậy

### 16.1. Threat model của một integration CI job

Một test Spring Boot có thể thực thi code từ:

- Source code và test code vừa checkout.
- Gradle build scripts/plugins.
- GitHub/GitLab/Jenkins actions/plugins.
- Dockerfile, container entrypoint và dependency images.
- Testcontainers library cùng các images do nó pull.
- Application startup migrations/init scripts.

Nếu job được cấp Docker host socket và registry/cloud token mạnh, **một dependency hoặc pull request độc hại có thể sử dụng những quyền đó**. Vì vậy security review phải đánh giá **job code có đáng tin không**, không chỉ xem Docker daemon có khởi động thành công.

### 16.2. Một nguyên tắc: không gộp trusted và untrusted workload

~~~mermaid
flowchart TD
    PR[Untrusted pull request] --> U[Ephemeral isolated runner]
    U --> PU[Public/approved images only]
    U --> TU[Unit + isolated integration tests]
    M[Reviewed main/protected branch] --> T[Trusted CI runner]
    T --> O[Scoped OIDC/registry pull access]
    T --> TS[Sandbox integration tests]
    TU --> R[Report without secrets]
    TS --> R
~~~

Đây là một **mô hình phân tách quyền**; tổ chức có thể cần các approval gates khác tùy chính sách. Quan trọng là một PR từ fork không được tự ý trở thành một job có quyền cloud admin hoặc Docker daemon của shared host.

### 16.3. Docker socket là đường leo thang quyền

Mount:

~~~text
/var/run/docker.sock:/var/run/docker.sock
~~~

cho job container có nghĩa code trong job có thể gọi Docker API của daemon host. Tùy cấu hình, nó có thể tạo container với bind mounts hoặc quyền mạnh, đọc filesystem host hoặc làm gián đoạn jobs khác. **Không xem đây là chỉ một socket vô hại.**

Cách giảm nguy cơ:

- Dùng **ephemeral runner**, độc lập giữa trust levels.
- Dùng daemon riêng theo job nếu có thể, có network/privilege controls.
- Không chia sẻ runner giữa production deploy jobs và untrusted tests.
- Giới hạn quyền Docker API nếu có proxy/policy hỗ trợ, nhưng không giả định mọi Docker command được sandbox.
- Không chứa production secrets trong host khi chạy untrusted code.

### 16.4. Không vô hiệu hóa TLS để tiện sửa lỗi

Một số mẹo trên internet dùng:

~~~text
DOCKER_TLS_VERIFY=0
insecure-registries=*
curl -k
~~~

Không dùng như “fix chung”. Mỗi thay đổi có thể bỏ xác thực daemon/registry/HTTP server, tạo nguy cơ man-in-the-middle hoặc chiếm quyền điều khiển Docker API. Sửa trust store, CA chain, DNS và policy mạng theo hạ tầng đã kiểm chứng.

### 16.5. Giới hạn network egress của integration runner

Integration test bình thường nên gọi:

- OCI registry đã duyệt để pull images.
- Dependency containers do chính test tạo.
- Internal sandbox endpoints nếu bài test thật sự cần.
- Artifact/reporting endpoints của CI.

Nó **không cần** kết nối tới production database, payment gateway production, Kafka topics production hoặc secret management admin endpoints. Egress policy và sandbox credentials giúp giảm hậu quả khi code/test bị lỗi.

Khi test gửi HTTP tới một địa chỉ thật, cần rõ:

~~~text
URL là localhost/Testcontainers stub hay sandbox được duyệt?
Tenant/user/test data có phải giả và cô lập?
Timeout/retry có thể tạo side effect thật không?
Cleanup/reconciliation có được định nghĩa không?
~~~

### 16.6. Image signing và action provenance

Một registry private chưa chắc image an toàn nếu bất kỳ job nào cũng được push đè tag. Nên kết hợp:

- Immutable image digest hoặc registry tag immutability.
- Chỉ cho phép approved publisher/build provenance.
- Image vulnerability/license scanning và exception expiry.
- CI actions/plugins pin SHA/version được duyệt.
- Review third-party action permissions trước khi cấp secrets.
- Gradle wrapper distribution checksum verification khi tổ chức yêu cầu.

**Pin SHA hỗ trợ xác định mã nào đã chạy, không chứng minh mã đó không có lỗ hổng.** Thêm scanning, review, trust policies và rotation.

### 16.7. Cache poisoning và credential leakage

Các caches có thể hữu ích nhưng cũng có bề mặt tấn công:

- Gradle dependency cache chứa artifacts lấy từ external repositories.
- Docker image cache chứa layers do jobs khác pull.
- CI cache key nếu dùng chung giữa protected/unprotected branches có thể bị lạm dụng.
- Docker config/credential helper state có thể còn trên persistent runner.

Không cache secrets, tokens, client TLS private keys, private container volumes, generated application credentials. Tách cache namespaces theo trust level và kiểm tra artifact integrity khi dùng lại.

### 16.8. Quyền đọc registry là đủ cho image pull

Một Testcontainers job thông thường chỉ cần **registry pull/read**. Nó không cần:

- Push/overwrite images.
- Xóa tags hoặc repositories.
- Tạo service account mới.
- Đổi IAM policy.
- Quản trị Kubernetes cluster.

Nếu CI dùng OIDC/cloud SDK, trust role chỉ nên cho phép đúng repositories và artifact paths trong sandbox. Một token **write registry** chỉ để pull PostgreSQL là scope quá rộng.

### 16.9. Credentials trong environment vẫn có thể lộ

Trong môi trường nhiều process cùng quyền hoặc Docker daemon có inspect access, environment variables có thể được đọc nếu bảo vệ không đủ. Một số công cụ sẽ log toàn bộ Spring Environment khi debug. Vì vậy:

- Dùng short-lived scoped credentials.
- Không để secrets trong Java exception message.
- Không bật actuator env endpoint công khai cho test server.
- Không dùng Spring debug startup logs như nơi in toàn bộ properties.
- Không lưu raw Docker inspect JSON vào artifacts.
- Kiểm tra permissions của temporary files.

Không tự tin rằng CI masking bảo vệ mọi bản sao/biến thể của một secret.

## 17. Reproducibility: tái hiện đúng môi trường khi pipeline đỏ

### 17.1. Phải lưu cấu hình, không lưu secret

Khi failure xảy ra, một runbook cần biết:

~~~text
CI commit SHA / test run ID
Runner OS + architecture
Java runtime version
Gradle wrapper version
Docker daemon version
Testcontainers library version
Image names + approved digests
Network topology: host / socket / DinD / remote
Test JVM location: host vs job container
Whether TESTCONTAINERS_HOST_OVERRIDE was set
Test task name + discovered/executed count
Spring profile, DB migration version (không lộ credentials)
First failed boundary and categorized cause
~~~

Những thông tin này giúp phân biệt:

~~~text
Bug chỉ xảy ra trên image mới
vs
Network topology đã đổi
vs
Một test fixture bị share
vs
Thư viện Testcontainers/driver đổi behavior
~~~

Không đưa **DOCKER_CERT_PATH contents**, REGISTRY_PULL_TOKEN hoặc DB password vào báo cáo để “dễ debug”.

### 17.2. Không dùng floating latest cho cả test dependency và runner image

Một pipeline khó reproduce:

~~~text
Runner: ubuntu-latest
Job image: java:latest
PostgreSQL: postgres:latest
Kafka: latest
Testcontainers dependencies: latest.release
~~~

Các thành phần có thể thay đổi vào ngày khác nhau. Một kết quả PASS hôm nay không chắc có cùng binary hôm sau.

Thiết kế tốt hơn:

- Runner image/version đã kiểm soát hoặc ghi nhận exact revision.
- JDK 21 hoặc version do project toolchain chỉ định.
- Gradle Wrapper committed và checksum policy.
- PostgreSQL/Kafka image major version, lý tưởng có approved digest.
- Testcontainers module/BOM version được lock bằng dependency management.
- Migration SQL có version/history rõ.

Không cần cấm nâng cấp; cần **có chủ đích, có PR review và có kết quả regression**.

### 17.3. Fixture isolation quan trọng ngang image pinning

Hai runs dùng cùng PostgreSQL image nhưng khác state có thể cho hai kết quả khác nhau:

~~~text
Run A:
  tenant=shared, sku=S, stock=3
  leaves 2 reservation rows

Run B:
  tenant=shared, sku=S, expects 0 rows
  fails even if app code unchanged
~~~

Dùng tenant/testRunId/SKU khác nhau, seed state đã commit và cleanup thuộc test. Khi dùng Kafka/Redis/S3, cần topic key prefix/cache namespace/object key prefix riêng.

Không dùng shared production-like persistent database snapshot có dữ liệu khách hàng thật để “có dữ liệu thực tế hơn”. Với nghiệp vụ cần realistic data, tạo **synthetic fixtures** theo schema và constraints, có quyền quản lý rõ.

### 17.4. Context/container lifecycle là nguồn khác biệt bí ẩn

Nếu Spring TestContext cache context gắn với container đã dừng, class sau có thể fail trên CI nhưng pass khi chạy riêng lẻ. Khi reproduce:

1. Chạy cùng tập classes và parallelism như CI.
2. Kiểm tra container start/stop timestamps.
3. Kiểm tra JDBC URL của context trỏ tới endpoint đang sống (không in password).
4. Kiểm tra dynamic property registration và context cache key.
5. Nếu cần thay đổi lifecycle, chọn shared container hoặc context eviction phù hợp.

Không sửa bằng cách bọc mọi test trong **@DirtiesContext** vô điều kiện; tạo context nhiều lần có thể kéo dài CI và không giải quyết fixture data leakage.

### 17.5. Re-run có ý nghĩa khác retry để làm xanh

Khi CI thất bại:

- **Re-run có cùng commit/env/images** giúp xác định lỗi có phụ thuộc scheduling không.
- **Replay test data seed** giúp tái hiện concurrency scenario.
- **Fault-injection** tại ranh giới đã xác định giúp tái hiện lỗi ổn định.

Nhưng job pass ở lần thứ ba **không xóa kết quả fail của hai lần đầu**. Một suite flaky cần được điều tra; báo cáo giữ failure history, không chỉ last-green status.

### 17.6. Bất biến cần kiểm chứng sau khi runner đã sẵn sàng

Sau mọi bước Docker/image/network thành công, integration test thực sự mới bắt đầu. Với bài reservation:

\[
\text{stockBefore} =
\text{stockAfter} + \text{totalCommittedReserved}
\]

Với idempotent replay:

~~~text
same tenant + requestId + payload
  → same reservationId
  → no additional DB row
  → no second decrement
~~~

Với Kafka outbox:

~~~text
one committed reservation
  → one durable event intent
  → eventual consumer projection by eventId
  → duplicate delivery does not double-apply effect
~~~

**Runner đúng chỉ là tiền đề, không phải kết luận nội dung kiểm thử.** Nếu PostgreSQL và Kafka chạy được nhưng assertions về transaction/side effects sai, pipeline phải FAIL.

## 18. Các anti-pattern khi chuẩn bị runner và cách thay thế

### 18.1. Chỉ kiểm tra Docker CLI

~~~bash
docker --version
./gradlew integrationTest
~~~

CLI có thể hiện diện nhưng daemon bị stop/socket denied. Cần **docker version + docker info** và xác minh job user/Testcontainers có thể điều khiển daemon.

### 18.2. Hardcode localhost:5432

~~~properties
spring.datasource.url=jdbc:postgresql://localhost:5432/integration
~~~

Trên DinD hoặc job container, localhost có thể trỏ sai nơi; trên shared runner thậm chí có DB không thuộc test đang mở port đó. Dùng **PostgreSQLContainer.getJdbcUrl()**, dynamic properties và network topology đúng.

### 18.3. Dùng latest cho mọi image

~~~java
new PostgreSQLContainer<>("postgres:latest");
~~~

Một thay đổi major version có thể phá migration hoặc image content thay ngoài ý muốn. Dùng **approved major/tag/digest**, có quy trình update và regression test.

### 18.4. Copy production database password vào CI variables

Integration tests PostgreSQL đa phần nên dùng test DB container credentials. Nếu cần sandbox remote, token chỉ có quyền sandbox và thời hạn ngắn. Không dùng production admin secret khi chỉ cần một database test disposable.

### 18.5. Tắt TLS để qua lỗi chứng chỉ

~~~text
SSLHandshakeException
→ disable verification
→ pipeline xanh
~~~

Đây không phải cách sửa đúng. Phân biệt registry TLS, Docker API TLS, JDBC TLS, HTTP dependency TLS, rồi cấp CA/hostname trust phù hợp.

### 18.6. Chạy untrusted PR trên privileged self-hosted runner

Nếu PR code được execute và có Docker socket/registry token/cloud role mạnh, attacker có thể lợi dụng quyền đó. Tách runner và trust levels, không cấp secrets cho untrusted jobs. Không lấy “job chỉ chạy test” làm lý do bỏ threat model.

### 18.7. Tắt Ryuk/resource cleanup mà không có thay thế

Một job có thể PASS nhưng để lại containers/networks/volumes. Sau nhiều runs, disk đầy, port xung đột hoặc dữ liệu test còn sót. Nếu policy bắt buộc tắt helper, thiết kế cleanup theo job ownership và giám sát resource quota.

### 18.8. Chờ readiness bằng Thread.sleep

~~~java
postgres.start();
Thread.sleep(2000);
runBusinessTest();
~~~

Sleep không chứng minh DB đã ready, lại chờ vô ích trên runner nhanh. Dùng Testcontainers module/wait strategy, startup timeout và migration readiness riêng.

### 18.9. Build xanh khi integration task bị skip

~~~text
Gradle test: BUILD SUCCESSFUL
integrationTest: task not configured / skipped
CI status: green
~~~

Nếu release gate đòi integration suite, phải phát hiện **NO TESTS** và báo NOT RUN/FAIL_SETUP. Không coi thành công biên dịch là kết quả kiểm thử.

### 18.10. Dùng Docker prune phá runner dùng chung

Toàn bộ prune có thể xóa volumes/resources của job khác. Dùng runner ephemeral hoặc cleanup containers theo ownership labels/testRunId. Trên Docker daemon dùng chung, việc xóa toàn cục cần quản trị viên điều phối, không do một test job tự quyết định.

### 18.11. In mọi environment variable để debug

~~~bash
# Anti-pattern: tuyệt đối tránh trong job có secrets.
printenv
~~~

Nó có thể để lộ OIDC token, registry credentials, DB URL, Java system properties. Thay bằng **allowlist thông tin không nhạy cảm**: runner OS/arch, Java version, Docker daemon version, image digest, error category.

### 18.12. Chia sẻ một PostgreSQL database giữa mọi tests

Nếu các test cùng dùng tenant=TEST và SKU=DEFAULT, chạy parallel có thể làm stock hay row count sai. Dùng fixture namespace riêng, cleanup theo foreign-key order và có transaction boundaries rõ. Không reset toàn DB khi test khác đang chạy.

### 18.13. Tin container running là integration PASS

Docker ps cho biết process container còn sống; nó không chứng minh migration, DB transaction, HTTP dependency hoặc Kafka consumer. Test cần **JUnit assertions và readback thật**; báo cáo Docker và báo cáo integration phải tách biệt.

### 18.14. Dùng một credential cho tất cả các tầng

Một registry read token không phải Docker daemon TLS cert; PostgreSQL username không phải Kafka SASL identity; OIDC role không tự làm JDBC query. Đặt tên credentials theo resource, principal, scope và purpose, cấp đúng tầng.

### 18.15. Che mọi lỗi hạ tầng bằng retry vô hạn

Nếu registry unauthorized hoặc Docker socket denied, retry test 20 lần chỉ tốn tài nguyên và có thể tạo logs dài chứa dữ liệu nhạy cảm. Phân biệt lỗi cấu hình không retryable với transient rate limit/network error có backoff và deadline theo policy.

## 19. Case study: lần chạy CI từ đỏ đến bằng chứng đáng tin

### 19.1. Bối cảnh

Ứng dụng có endpoint:

~~~http
POST /v1/reservations
Idempotency-Key: <unique UUID>
Content-Type: application/json

{"sku":"SKU-42","quantity":1}
~~~

Test kỳ vọng:

- HTTP 201 khi còn stock.
- PostgreSQL commit một reservation.
- Không tạo duplicate khi replay cùng key.
- Số stock còn không âm khi requests đồng thời.
- Kafka outbox intent được ghi nếu feature có messaging.

Job chạy trong một GitLab container và dùng DinD service để tạo PostgreSQL.

### 19.2. Failure lần thứ nhất: Docker CLI thấy daemon?

~~~text
docker --version → Docker CLI present
docker info → Cannot connect to Docker daemon
~~~

**Kết luận:** lỗi **job → Docker API**, chưa có bằng chứng gì về PostgreSQL. Điều tra DinD service DNS, TLS cert volume, DOCKER_HOST và runner privilege. Không sửa Spring datasource.

Sau khi sửa đúng topology:

~~~text
docker version → Client + Server versions visible
docker info → Server OS=linux; architecture valid
~~~

### 19.3. Failure lần thứ hai: Pull image private

~~~text
Testcontainers: unable to pull registry image
Reason: unauthorized
~~~

**Kết luận:** lỗi **registry auth/approved image reference**. Dùng token chỉ có quyền pull trên repo cần, DOCKER_CONFIG nhất quán giữa CLI và test JVM; không copy admin password vào source.

Sau khi sửa:

~~~text
Docker image pull: PASS
Container creation: PASS
~~~

### 19.4. Failure lần thứ ba: JDBC connection refused

~~~text
PostgreSQL container: running
JDBC URL: jdbc:postgresql://localhost:32791/integration_db
Job JVM: inside GitLab job container
~~~

**Kết luận:** mapped port không nằm trên **localhost của job**. Với DinD, xác minh **docker** alias + host override routable, lấy JDBC URL động từ Testcontainers. Không đổi port internal 5432 thành số đoán.

Sau khi sửa:

~~~text
PostgreSQL readiness: PASS
Flyway migration: PASS
SELECT 1: PASS
~~~

### 19.5. Lần thứ tư: Business test FAIL dù hạ tầng đã PASS

~~~text
JUnit:
  HTTP 201 returned
  Expected reservation rows=1; actual=2
  Expected stockAfter=4; actual=3
~~~

**Kết luận:** giờ đây có bằng chứng **business regression**, có thể liên quan idempotency/transaction. Không đổ cho Docker; cần sửa application code và test lại. Nếu test trả 201 nhưng database write sai, Docker preflight PASS không bào chữa được.

### 19.6. Sau khi fix: báo cáo cuối cùng

~~~text
Runner/daemon: validated
Image pull: approved and authenticated
Mapped host/port: routable from JVM
PostgreSQL ready and migrated
JUnit integration cases: executed > 0
Reservation happy path: PASS
Idempotent replay: PASS
Out-of-stock rollback: PASS
Concurrency invariant: PASS
JUnit XML/artifact: published without secrets
Cleanup: job-owned resources released
~~~

Chỉ khi có đủ evidence, pipeline mới nên tuyên bố **module integration tests PASS trong phạm vi được chạy**. Nếu Kafka tests không có trong suite này, không ghi “Kafka integration verified” chỉ vì PostgreSQL tests thành công.

### 19.7. Bài học từ case study

Một pipeline đỏ có thể đi qua **nhiều nguyên nhân nối tiếp**; sửa tầng đầu làm lộ lỗi tầng sau. Việc phân lớp:

~~~text
Docker API → Registry/Image → Network → Service readiness
    → Migration/Spring context → Business test → Report
~~~

giúp điều tra có thứ tự và tránh “sửa” bằng cách vô hiệu hóa security, bỏ kiểm thử hoặc tăng timeout vô điều kiện.

## 20. Quy trình chuẩn bị runner từ trắng: một runbook end-to-end

### 20.1. Đầu vào phải được xác định

Trước khi cấu hình CI, thu thập:

~~~text
Pipeline provider: GitHub / GitLab / Jenkins / khác
Job location: host JVM / container JVM
Docker endpoint: Unix socket / TLS DinD / remote daemon
Runner trust level: trusted branch / untrusted PR
Host OS / architecture / resource quota
Approved JDK + Gradle version
Approved PostgreSQL/Kafka/Redis images + registry
Registry pull authentication method
Expected mapped-port host from test JVM
Required migrations and test suites
Expected JUnit report path / release policy
Cleanup and artifact retention owner
~~~

Nếu chưa xác định được job JVM chạy ở đâu, không có cơ sở để chọn TESTCONTAINERS_HOST_OVERRIDE hoặc JDBC URL.

### 20.2. Bước 1 — Kiểm tra runner không chứa quyền thừa

- Runner có thể nhận loại code nào?
- Có production cloud/database secrets không?
- Job cần pull public hay private images?
- Docker socket/privileged mode có được phép không?
- Có runner ephemeral hoặc một daemon cô lập per trusted job không?

**Nếu là untrusted PR**, không tự nâng quyền runner hay cấp private registry secrets chỉ để Docker preflight qua.

### 20.3. Bước 2 — Xác nhận Java và Docker API

~~~bash
set -eu
java -version
./gradlew --version
docker version
docker info --format '{{.ServerVersion}} {{.OSType}} {{.Architecture}}'
~~~

Với DinD, xác minh service hostname/certs trước; với host socket, xác minh runner user permission. Không tiếp tục giai đoạn image pull nếu Docker API chưa hoạt động.

### 20.4. Bước 3 — Pull image được duyệt

1. Xác nhận image reference và digest/platform.
2. Nếu private, cấp token chỉ có quyền pull.
3. Xác nhận CLI/Java có thể truy cập authentication context cần thiết.
4. Kiểm tra registry DNS/TLS/proxy/rate limit.
5. Pull image và log **reference + digest**, không log credential.

Không chạy image không rõ provenance trên một runner giữ secrets.

### 20.5. Bước 4 — Chạy một Testcontainers smoke test thật

Ưu tiên bài JUnit nhỏ ở mục 7:

- PostgreSQLContainer được khởi động từ JVM thật.
- Spring nhận dynamic JDBC URL và test credentials.
- Database đã hoàn tất startup/migration.
- Một SQL INSERT/SELECT/DELETE chạy thành công trên DB đó.

Nếu Docker CLI smoke test PASS nhưng JUnit test fail, chẩn đoán Testcontainers startup/endpoint/Java environment, không tiếp tục giả định Docker đã được kiểm chứng toàn tuyến.

### 20.6. Bước 5 — Chạy API/service integration tests

Đảm bảo:

- Test fixtures có tenant/SKU/requestId riêng.
- Service thật qua Spring proxy/transaction.
- HTTP contract hoặc message contract được kiểm tra theo phạm vi.
- Database readback sau commit, rollback và idempotency.
- Khi async, có deadline và checkpoint tương ứng.
- Không có unexpected exceptions bị nuốt bởi Future/background tasks.

### 20.7. Bước 6 — Kiểm tra report và cleanup

Trước khi đánh dấu thành công:

~~~text
Integration test task actually invoked?  YES
Discovered/executed integration tests?   > 0
Required suites present?                 YES
All required assertions passed?          YES
JUnit XML readable and current?          YES
Artifacts sanitized and retained?        YES
Docker resources cleaned/owned?          YES
Runner secrets scoped and expired?        YES
~~~

Nếu Docker preflight FAIL nhưng báo cáo JUnit rỗng, kết quả là **infrastructure blocked**, không phải test success. Nếu test FAIL nhưng report upload thành công, pipeline vẫn **FAIL**.

### 20.8. Quy trình khi đổi image hoặc CI runner

Khi nâng runner image, Docker daemon, Testcontainers, PostgreSQL hoặc Java:

1. Ghi rõ thành phần/version thay đổi.
2. Chạy preflight trên runner mới.
3. Kiểm tra architecture/registry authentication.
4. Thực hiện smoke test Testcontainers.
5. Chạy schema migration integration.
6. Chạy contract/transaction/concurrency suites.
7. So sánh thời gian startup, resource usage, reports với baseline.
8. Rollback version khi có regression không được giải thích.

Không thay đồng thời mọi version và dùng “chạy lại vài lần thấy xanh” làm bằng chứng khả năng tương thích.

## 21. Bài tập thực hành và tiêu chí đánh giá

### Bài tập A — Docker CLI có nhưng daemon không chạy

Cho log:

~~~text
$ docker --version
Docker version ... (CLI)

$ docker info
Cannot connect to the Docker daemon at unix:///var/run/docker.sock
~~~

**Yêu cầu:**

1. Xác định boundary thất bại (JVM/JDBC hay job→Docker API?).
2. Liệt kê ít nhất ba nguyên nhân: daemon stopped, user/socket permission, DOCKER_HOST sai.
3. Đề xuất preflight không in secrets.
4. Nêu vì sao đổi JDBC URL không giải quyết được vấn đề.
5. Nêu policy nếu job là pull request không đáng tin: có được thêm user vào docker group/self-hosted privileged runner không?

**Tiêu chí đạt:** Không báo PostgreSQL integration PASS, không cấp quyền Docker nguy hiểm cho untrusted code.

### Bài tập B — Localhost trong DinD

Hạ tầng:

~~~text
GitLab job container: JVM + Gradle
GitLab DinD service: alias docker, TLS port 2376
PostgreSQL container internal port: 5432
Published port on DinD: 32791
JDBC URL currently points at localhost:32791
~~~

**Yêu cầu:**

1. Vẽ network namespaces của job, DinD và PostgreSQL.
2. Giải thích tại sao localhost của job không phải localhost của DinD.
3. Cấu hình DOCKER_HOST, TLS và host override phù hợp.
4. Dùng PostgreSQLContainer.getJdbcUrl() thay URL đoán cứng.
5. Đặt hai connectivity checks: Docker API trước, JDBC protocol sau.
6. Nêu trường hợp không nên set TESTCONTAINERS_HOST_OVERRIDE=docker.

**Tiêu chí đạt:** Phân biệt rõ **daemon control endpoint** và **service mapped-port endpoint**.

### Bài tập C — Private registry có quyền pull tối thiểu

Registry chỉ chứa image đã duyệt, không công khai:

~~~text
registry.example.test/approved/postgres:16-it
~~~

**Yêu cầu:**

- Tạo token chỉ có registry **read/pull**.
- Cấp qua CI secret store cho trusted job, không commit vào repo.
- Docker login bằng **--password-stdin**.
- Tạo DOCKER_CONFIG riêng và dọn sau job.
- Bảo đảm Testcontainers JVM truy cập được Docker auth context đúng user.
- Tắt shell xtrace khi thao tác secret.
- Khi job là fork PR, đề xuất nhánh kiểm thử không cần private secrets.

**Tiêu chí đạt:** Không có credentials xuất hiện trong source, process args, JUnit logs hoặc artifacts.

### Bài tập D — Image pinning và runner architecture

Cho hai runners:

~~~text
Runner 1: linux/amd64
Runner 2: linux/arm64
Image A: postgres:latest
Image B: approved digest supporting both platforms
~~~

**Yêu cầu:**

1. Nêu rủi ro của latest và tag mutable.
2. Kiểm tra image manifest/platform và Docker architecture.
3. Giải thích khi nào QEMU emulation làm CI chậm.
4. Thiết kế chính sách approve digest/scan image.
5. Mô tả cách cập nhật PostgreSQL major version mà không phá migration không chủ đích.

**Tiêu chí đạt:** Không pin một digest giả; không coi tag cố định tự bảo đảm image an toàn.

### Bài tập E — Readiness và Spring migrations

Một PostgreSQL container đã **RUNNING**, nhưng JUnit nhận:

~~~text
relation "reservations" does not exist
~~~

**Yêu cầu:**

- Xác nhận DB connection và schema/migration history.
- Phân biệt database readiness với application migration completion.
- Kiểm tra Spring profile, DataSource URL, schema, Flyway/Liquibase enablement.
- Thiết kế test readiness không dựa vào Thread.sleep.
- Kiểm tra fixture đã commit trước khi HTTP/worker threads chạy.

**Tiêu chí đạt:** Chẩn đoán migration/schema thay vì đổ lỗi cho Docker startup một cách mơ hồ.

### Bài tập F — TLS certificate expired

Ba lỗi xuất hiện trong các jobs khác nhau:

~~~text
1. Docker API client certificate rejected
2. Registry HTTPS handshake failed
3. Java RestClient PKIX path building failed
~~~

**Yêu cầu:** Xác định **ba trust boundaries**, CA/cert store nào cần kiểm tra, client/server cert roles và renewal ownership. Nêu vì sao không nên sửa cả ba bằng cách disable TLS verification. Thêm cách bảo vệ file chứng chỉ để không bị upload vào artifacts.

**Tiêu chí đạt:** Không nhầm credential Docker daemon với registry token hoặc HTTP service token.

### Bài tập G — GitHub Actions không phát hiện integration tests

CI:

~~~text
Docker preflight PASS
Gradle BUILD SUCCESSFUL
JUnit report: zero integration test cases
Pipeline green
~~~

**Yêu cầu:**

1. Kiểm tra Gradle integrationTest task có tồn tại/chạy không.
2. Kiểm tra JUnit engine, source sets, filters, tags và test discovery.
3. Tạo gate fail khi required integration suite không có test executed.
4. Upload JUnit XML với **always** ngay cả khi tests fail.
5. Giữ test failure exit status, không dùng continue-on-error để hợp thức hóa kết quả.

**Tiêu chí đạt:** Báo **NOT RUN/FAIL_SETUP**, không gọi một job không chạy test là PASS.

### Bài tập H — Fork PR và secret scope

Một workflow pull_request tự động checkout code từ mọi fork. Người viết muốn thêm **Docker host socket**, **cloud admin token** và **registry push token** để “test đủ môi trường”.

**Yêu cầu:**

- Phân tích threat model của test source, Gradle scripts và Dockerfiles.
- Chỉ ra quyền nào là quá mức.
- Thiết kế untrusted job chạy trên isolated ephemeral runner, không có production secrets.
- Thiết kế trusted branch job với OIDC scoped identity và read-only registry access.
- Nêu rủi ro của shared caches và action/plugin dependencies.

**Tiêu chí đạt:** Không dùng privileged shared runner cho untrusted code, không copy long-lived credentials vào source.

### Bài tập I — Testcontainers/Ryuk và cleanup

Self-hosted runner chạy 100 pipelines/ngày. Sau một tuần Docker disk gần đầy; logs có nhiều failed resource-reaper startups.

**Yêu cầu:**

1. Phân biệt image layers, writable layers, volumes và stale networks.
2. Kiểm tra helper/reaper startup và Docker API/network permissions.
3. Thiết kế cleanup **chỉ tài nguyên thuộc job**, có ownership labels nếu phù hợp.
4. Nêu rủi ro của việc tắt Ryuk không có thay thế.
5. Nêu rủi ro của Docker prune toàn host trong khi jobs khác đang chạy.
6. Đề xuất ephemeral runner hoặc quota/monitoring.

**Tiêu chí đạt:** Không giải quyết disk full bằng cách xóa dữ liệu của job khác.

### Bài tập J — Connection pool và runner capacity

Runner có 4 vCPU, giới hạn RAM, ba JUnit classes chạy song song; mỗi class khởi tạo Kafka + PostgreSQL và Hikari pool size 10.

**Yêu cầu:**

- Lập bảng peak containers, JVM forks và JDBC connections.
- Phân biệt Hikari pool timeout, PostgreSQL max_connections và Docker OOM.
- Giảm test parallelism hoặc tăng capacity có kiểm soát.
- Đo cold pull/startup vs business latency.
- Đảm bảo không thay business assertion thành “ít nhất một request thành công” để che resource errors.

**Tiêu chí đạt:** Sizing dựa trên đo đạc và topology, không chỉ tăng timeout hoặc tạo thêm threads.

### Bài tập K — HTTP stub với app ở network namespace khác

Spring Boot app chạy trong một Docker container; MockWebServer chạy trong **job JVM**. App được cấu hình gọi http://localhost:12345 nhưng connection refused.

**Yêu cầu:**

1. Chỉ rõ localhost của app container là gì.
2. Thiết kế HTTP stub container cùng Docker network alias, hoặc host-gateway routable.
3. Không dùng hostname Docker alias trong client JVM nếu JVM không cùng network.
4. Kiểm tra method, path, query params và body qua TCP boundary.
5. Nêu trường hợp HTTPS/TLS certs cần thiết trong stub.

**Tiêu chí đạt:** Hiểu cả hai hướng **app→stub** và **JVM→container**.

### Bài tập L — Phân loại bốn lỗi nối tiếp

Một pipeline có các sự cố:

~~~text
Run 1: Docker daemon not reachable
Run 2: Image unauthorized
Run 3: JDBC connection refused
Run 4: HTTP 201 but two reservation rows for one requestId
~~~

**Yêu cầu:**

1. Phân loại **FAIL_INFRA/IMAGE/NETWORK/FAIL_TEST**.
2. Gắn bước kiểm tra kế tiếp cho mỗi lỗi.
3. Nêu evidence cần có trước khi báo Spring business invariant bị vi phạm.
4. Thiết kế log/report không chứa secrets.
5. Viết tiêu chí PASS cuối cùng bao gồm test counts, JUnit XML và cleanup.

**Tiêu chí đạt:** Không gọi mọi lần CI đỏ là “flaky Docker”, cũng không gọi docker info PASS là business integration PASS.

## 22. Checklist vận hành Docker, image, network và credential trên CI runner

### 22.1. Runner và ranh giới thực thi

- [ ] Biết **JVM chạy trên host hay trong job container**.
- [ ] Biết Docker daemon chạy trên **host, DinD service hay remote machine**.
- [ ] Biết runner được gán cho **trusted code hay untrusted PR**.
- [ ] Docker API access có thể được test từ **đúng principal của test JVM**.
- [ ] Không coi Docker CLI version là bằng chứng daemon reachable.
- [ ] Docker socket permissions/remote TLS được kiểm tra và quản trị rõ.
- [ ] Docker API không được mở công khai hoặc không xác thực.
- [ ] Không cấp Docker host socket/privileged mode cho untrusted shared runner.
- [ ] Rootless/Kubernetes/remote topology được kiểm chứng với Docker-compatible Testcontainers provider.
- [ ] Có trách nhiệm quản lý runner cleanup và quyền truy cập artifacts/secrets.

### 22.2. Java, Gradle và Testcontainers

- [ ] JDK version đúng toolchain ứng dụng và test code.
- [ ] Gradle wrapper đã có, kiểm tra version/integrity theo policy.
- [ ] JUnit Jupiter engine và Testcontainers modules có dependency management tương thích.
- [ ] Không nâng một loạt versions thành latest chỉ để sửa sự cố CI.
- [ ] Spring TestContext thực sự khởi động được với datasource từ container.
- [ ] PostgreSQLContainer thực sự start và cung cấp JDBC URL đúng.
- [ ] @DynamicPropertySource hoặc cơ chế tương đương đưa đúng URL/user/password vào Spring.
- [ ] Không hardcode production hoặc localhost:5432 khi topology khác.
- [ ] Migrations chạy trên database test trước business assertions.
- [ ] Spring context cache không reuse connection tới container đã dừng.
- [ ] Tests không dựa vào rollback của test thread để xóa side effects từ workers/Kafka/HTTP.
- [ ] Fixture namespace theo tenant/SKU/testRunId riêng và cleanup có ownership.

### 22.3. Image và registry

- [ ] Đã liệt kê **tất cả** images: job, PostgreSQL, Kafka, Redis, HTTP stub, helper/reaper.
- [ ] Image nguồn gốc và repository được duyệt.
- [ ] Tag/major/digest được chọn có chủ đích, không tự do dùng latest.
- [ ] CPU architecture phù hợp manifest của image.
- [ ] Image pull thành công từ daemon thực sử dụng trong job.
- [ ] Registry DNS/TLS/CA/proxy được cấu hình đúng.
- [ ] Token chỉ có quyền pull nếu job không push image.
- [ ] Testcontainers JVM dùng đúng Docker client auth config/credential helper.
- [ ] Pull rate limit được xử lý bằng mirror/cache/auth/concurrency policy phù hợp.
- [ ] Image scan/provenance/updates đáp ứng supply-chain policy.
- [ ] Image cache được tách khỏi container data/fixture reuse.
- [ ] Không ghi image registry secrets vào Dockerfile, logs hoặc artifacts.

### 22.4. Network và dynamic ports

- [ ] Phân biệt localhost của **host, job, DinD và dependency container**.
- [ ] DOCKER_HOST trỏ đúng Docker daemon API endpoint.
- [ ] DOCKER_TLS_VERIFY/DOCKER_CERT_PATH chỉ được cấu hình khi TLS cần và certs hợp lệ.
- [ ] TESTCONTAINERS_HOST_OVERRIDE chỉ được đặt khi thực tế cần, với host routable từ JVM.
- [ ] PostgreSQL JDBC URL dùng dynamic mapped host/port, không đoán port.
- [ ] Container-to-container liên lạc bằng network alias/internal port khi cùng Docker network.
- [ ] JVM ngoài Docker network không tự dùng được container alias.
- [ ] CI service alias docker phân giải được khi dùng DinD.
- [ ] Mapped TCP ports không bị firewall, proxy hoặc network policy chặn.
- [ ] IPv4/IPv6 và DNS responses phù hợp listener và routing.
- [ ] Kafka advertised listeners/boostrap endpoints đúng góc nhìn của JVM/consumer.
- [ ] HTTP stub URL tương thích với vị trí của application process.
- [ ] DNS/TCP/TLS/authentication/readiness được kiểm chứng theo từng tầng.

### 22.5. Readiness, capacity và cleanup

- [ ] Container **running** không bị coi là service **ready**.
- [ ] Có wait strategy/protocol probe phù hợp với PostgreSQL/Kafka/service khác.
- [ ] Có startup timeout hữu hạn, không chỉ Thread.sleep.
- [ ] DB migrations và fixture seed hoàn tất trước khi chạy requests.
- [ ] JVM heap + database/broker containers + Docker daemon nằm trong resource budget.
- [ ] Đã tính số Gradle forks/JUnit parallel tests và concurrent containers.
- [ ] Hikari pool size và PostgreSQL connections phù hợp topology.
- [ ] Runner disk/inode đủ cho image layers, database WAL, Kafka logs và reports.
- [ ] Image pull concurrency và network bandwidth không gây rate-limit storm.
- [ ] Không tắt resource reaper/Ryuk mà thiếu cơ chế cleanup thay thế.
- [ ] Self-hosted runner có cleanup theo owner, không toàn bộ Docker prune bừa bãi.
- [ ] Worker/background consumer đã dừng hoặc đạt checkpoint trước fixture cleanup.
- [ ] Test timeouts phân biệt startup, business SLA, eventual consistency, job và shutdown.

### 22.6. Secrets, trust và supply-chain

- [ ] Registry pull token khác Docker daemon TLS client credentials.
- [ ] Database test user không dùng production password.
- [ ] Cloud sandbox access ưu tiên OIDC/short-lived narrowly scoped credentials.
- [ ] OIDC trust policy ràng buộc repo/branch/audience/workflow phù hợp.
- [ ] Protected/untrusted workflows không chia sẻ secrets hoặc runner đặc quyền.
- [ ] CI actions/plugins/images được review/pin theo policy.
- [ ] Không in raw environment variables, tokens, Authorization hoặc client certificates.
- [ ] Docker config và temporary secret files không được cache/upload.
- [ ] Log/error reports đã redacted và giới hạn retention/visibility.
- [ ] Không disable TLS/certificate verification để qua test.
- [ ] Runner egress không trỏ tới production systems nếu scope chỉ là integration test sandbox.
- [ ] Secrets có owner, rotation plan và cơ chế revoke khi lộ.

### 22.7. Báo cáo và release gate

- [ ] Test task thực sự được cấu hình và gọi; không có task không tồn tại hoặc không chạy.
- [ ] JUnit/XML report có **executed tests > 0** và suites bắt buộc.
- [ ] Không đánh đồng skipped/NOT RUN với PASS.
- [ ] CI phân biệt **FAIL_INFRA**, **FAIL_SETUP**, **FAIL_TEST** và **report publication failure**.
- [ ] Docker preflight PASS không được dùng thay business integration assertions.
- [ ] Test failure exit code được giữ nguyên dù artifact upload success.
- [ ] Artifacts được xuất ngay cả khi fail nhưng không chứa secrets.
- [ ] Report gắn với đúng commit, test run và image/runtime versions.
- [ ] PostgreSQL readback xác minh business transaction sau commit/rollback.
- [ ] API/test outcomes, idempotency và concurrency invariants được kiểm tra đúng module.
- [ ] Kafka/outbox/HTTP/storage được test khi thuộc scope, không tuyên bố vượt quá bằng chứng.
- [ ] Có runbook cho daemon, pull, network, TLS, readiness, resource và migration errors.
- [ ] Pipeline chỉ được đánh dấu hoàn tất sau khi cleanup và report gates đáp ứng policy.

## 23. Tổng kết và nguyên tắc cần ghi nhớ

Một runner đáng tin phải được xây theo thứ tự **quyền → Docker API → image → network → readiness → Spring/Testcontainers → assertion → report → cleanup**:

~~~mermaid
flowchart LR
    A[Trusted runner + least privilege] --> B[Docker API reachable]
    B --> C[Approved image pull]
    C --> D[Network + mapped ports]
    D --> E[Service ready + migration]
    E --> F[JUnit integration assertions]
    F --> G[JUnit XML + evidence]
    G --> H[Owned cleanup]
~~~

Đừng quên bốn quy tắc then chốt:

1. **Docker daemon reachable không đồng nghĩa database reachable.** Docker socket/DOCKER_HOST là đường **điều khiển container**; getHost/getMappedPort/JDBC URL là đường **kết nối dịch vụ thật**. Trong DinD, chúng có thể dùng hai hostname/port khác nhau.
2. **Image pull được không đồng nghĩa image an toàn hoặc phù hợp.** Quản lý registry permissions, provenance, digest/versions, CPU architecture và CA/TLS. Image cache có thể reuse nhưng business fixture phải cô lập.
3. **Credential phải cấp đúng resource và trust level.** Registry pull token, Docker API TLS cert, PostgreSQL test password và cloud OIDC role không thay thế nhau. Docker socket/privileged runner không nên tiếp nhận code không tin cậy có thể đọc secrets.
4. **CI xanh chỉ có giá trị khi tests thật sự chạy và kiểm tra đúng behavior.** Docker preflight, PostgreSQL readiness và JUnit XML là các lớp bằng chứng khác nhau. Nếu integration test không chạy, báo **NOT RUN**, không phải PASS; nếu test fail, artifact upload thành công cũng không được đổi kết quả.

Với **JUnit, Spring TestContext, Testcontainers, PostgreSQL và các dependency HTTP/messaging**, hãy chuẩn bị runner theo topology thật, dùng dynamic endpoints/isolated fixtures và preflight có phân tầng. Khi gặp sự cố, chẩn đoán đúng **Docker API, registry, network, readiness, migration, application hay business assertion** trước khi sửa. Đó là nền tảng để kiểm thử tích hợp ổn định trong CI, có báo cáo kiểm chứng được và không đánh đổi bảo mật lấy một lần pipeline xanh.
