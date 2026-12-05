# Secret trong môi trường Spring Boot: bảo vệ cấu hình OAuth 2.0 opaque token

## 1. Tình huống: Resource Server cần secret để xác minh opaque access token

Một hệ thống có **Authorization Server (AS)** tại `auth.example.test` và **Resource Server (RS)** viết bằng **Spring Boot + Spring Security** tại `orders-api.example.test`. Client nhận **opaque access token** từ AS rồi gọi:

```http
GET /api/orders/42 HTTP/1.1
Host: orders-api.example.test
Authorization: Bearer otk_example_T1
Accept: application/json
```

RS không thể tự đọc các claims từ chuỗi opaque. Nó thường gọi **token introspection (RFC 7662)** để biết token đang hoạt động, dành cho audience nào, có scope gì và khi nào hết hạn. Endpoint introspection thường yêu cầu RS **xác thực chính nó** bằng một credential được AS cấp riêng.

Một cấu hình hấp dẫn nhưng nguy hiểm:

```yaml
# KHÔNG dùng trong production, secret chỉ là giá trị giả để minh họa lỗi.
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: https://auth.example.test/oauth2/introspect
          client-id: orders-api
          client-secret: my-introspection-secret-in-repository
```

Nếu giá trị thật được commit vào Git, chụp màn hình, đưa vào log khởi động hoặc chia sẻ qua CI, **ai có bản sao có thể thử giả danh introspection caller** trong phạm vi quyền AS đã cấp. Việc secret nằm trong `application.yml`, `application-prod.yml` hay `@Value` **không làm nó an toàn** nếu những nơi đó được sao chép và công bố.

Bài **“Secret trong môi trường”** thuộc chương **Spring Boot configuration** của module **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN**. Mục tiêu là triển khai **quản lý secret theo môi trường** để Resource Server xác minh opaque token, phân biệt secret với access token và JWT key, đồng thời bảo vệ **scope, audience, expiration, revocation, caching và khả năng chịu lỗi** của hệ OAuth 2.0.

> **Nguyên tắc:** Secret phải được cấp cho **đúng workload, đúng mục đích, đúng thời gian cần thiết**, không được xuất hiện trong source code, build artifact, log hay kênh trao đổi không bảo vệ. Nhưng **chỉ giấu client secret không làm RS tự kiểm đúng token**; xác minh issuer/audience/scope/quyền vẫn bắt buộc.

## 2. Secret nào đang nói đến? Đừng đánh đồng mọi credential

| Credential hoặc dữ liệu | Bên cần dùng | Mục đích | Có phải secret? |
| --- | --- | --- | --- |
| **RS introspection client secret** | Spring RS, AS | Xác thực RS/caller khi hỏi `/introspect` | **Có** |
| **OAuth confidential Client secret** | Backend Client, AS | Xác thực Client tại token endpoint | **Có**, nhưng thường **khác** secret của RS |
| **Opaque access token thô** | Client, RS, AS | Mang quyền truy cập API | **Có**; bearer credential |
| **Refresh token** | Client, AS | Xin access token mới | **Có**; không đưa tới RS |
| **`client_id`** | AS, Client hoặc RS | Nhận diện ứng dụng/caller | Thông thường **không phải credential bí mật**, vẫn cần quản trị dữ liệu |
| **Introspection endpoint URI** | RS | Xác định AS đáng tin | Thường **không phải secret** nhưng là **cấu hình trust** |
| **JWT signing private key** | AS hoặc signing service | Ký token JWT nếu triển khai | **Có**, mức ảnh hưởng rất cao |
| **JWT verification public key** | RS | Kiểm chữ ký JWT | **Không phải secret**, nhưng phải xác thực nguồn |
| **Opaque token lookup HMAC key** | AS | Tính digest tra token state | **Có**; không cấp đại trà cho RS |
| **DPoP private key** | Client giữ khóa | Ký proof sở hữu khóa | **Có**; không đưa vào application.yml của RS |
| **mTLS client private key** | Workload đóng vai TLS Client | Chứng minh danh tính ở handshake | **Có**; cần keystore/HSM/secret manager |
| **Tenant ID, scope, audience** | AS, RS | Chính sách nhận diện/ủy quyền | Thường không phải secret, nhưng có thể là metadata nhạy cảm |

Trường hợp phổ biến nhất của bài là **Spring Resource Server cấu hình `spring.security.oauth2.resourceserver.opaquetoken.client-secret`**. Giá trị này là credential RS dùng với AS, **không phải mật khẩu người dùng và không phải access token gửi cho orders-api**.

Nếu ứng dụng đồng thời là **OAuth Client** gọi một API khác, nó có thể còn một **Client secret khác** dưới nhóm cấu hình `spring.security.oauth2.client.registration.*`. Phải tách theo **vai trò, issuer, environment và quyền truy cập**, không tái dùng một credential cho nhiều luồng chỉ để ít biến môi trường.

## 3. Đường đi của secret trong mô hình Spring Boot Resource Server

```mermaid
flowchart LR
    O[Security/Platform operator] -->|Cấp credential| S[Secret manager hoặc orchestrator]
    S -->|Runtime injection có kiểm soát| R[Spring Boot Resource Server]
    C[OAuth Client] -->|Bearer opaque access token| R
    R -->|HTTPS introspection + credential của RS| A[Authorization Server]
    A -->|active, scope, audience, exp...| R
    R -->|Business authorization| B[API/Database]
    R -. Redacted metrics only .-> L[Audit / monitoring]
    A -. Independent audit .-> L
```

Có **hai credential khác nhau trên hai kết nối**:

```text
Client -> Resource Server:
  Authorization: Bearer <opaque_access_token>

Resource Server -> Authorization Server:
  RS dùng credential introspection đã đăng ký,
  ví dụ OAuth client_secret_basic trên HTTPS

Không gửi introspection client secret tới Client,
không dùng Bearer access token như RS client secret.
```

RS dùng secret để **được phép hỏi AS về token**, nhưng AS response vẫn chỉ là dữ liệu xác minh **token cụ thể**. Việc RS đã được AS xác thực không có nghĩa mọi `active:true` đều có quyền mọi API.

## 4. Vì sao đặt secret trong repository hoặc image là sai?

Một secret được hardcode ở:

- `application.yml`, `application-prod.yml` hoặc `bootstrap.yml` đã commit;
- Java/Kotlin source như `private static final String SECRET = "...";`;
- Dockerfile `ENV RS_SECRET=...` hoặc `ARG` dùng trong build;
- CI script được lưu trong repo và log pipeline;
- Helm values/public chart hoặc Kubernetes manifest chứa giá trị thật;
- file test fixture được xuất bản cùng artifact;

có thể bị lộ qua Git history, fork, artifact cache, container image layers, dependency scan/logs hoặc người không có quyền vận hành production.

**Xóa một dòng ở commit mới không xóa credential khỏi Git history hay image đã phát hành.** Nếu secret thật từng commit, cần **xem như có khả năng đã lộ**, xoay/revoke theo phạm vi, kiểm nơi phát tán và dọn nguồn rò. Rewrite history hoặc xóa log chỉ là phần cleanup, **không thay thế credential rotation**.

## 5. Environment configuration của Spring Boot là gì?

Spring Boot đưa cấu hình từ nhiều nguồn vào **Spring `Environment`** và cơ chế property binding. Nguồn có thể gồm:

- `application.properties` hoặc `application.yml`;
- file cấu hình theo profile, chẳng hạn `application-prod.yml`;
- OS environment variables;
- Java system properties;
- command-line arguments;
- imported config trees / nguồn cấu hình bên ngoài;
- test-specific properties.

**Thứ tự ưu tiên có quy tắc** và chịu ảnh hưởng loại nguồn, profile, import cũng như phiên bản Spring Boot. Đừng đưa ra một thứ tự tuyệt đối tự chế cho mọi trường hợp; khi có nhiều nguồn trùng key, hãy **kiểm property-source precedence của phiên bản Boot đang chạy** và test môi trường thật.

### `@Value` và `@ConfigurationProperties` không phải secret vault

`@Value("${...}")` và `@ConfigurationProperties` chỉ giúp **bind cấu hình** vào code. Chúng **không tự mã hóa, không tự xoay khóa, không ngăn log và không thay thế secret manager**.

**Environment variables** là kênh *injection*, không phải kho secret an toàn tuyệt đối. Quy trình phải kiểm cả **nơi lưu trước khi injection, quyền xem runtime, cách reload và chỗ credential bị copy**.

## 6. Cấu hình Spring Boot đúng hướng với placeholder

Ví dụ `application.yml` không chứa secret thật:

```yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: ${RS_INTROSPECTION_URI}
          client-id: ${RS_INTROSPECTION_CLIENT_ID}
          client-secret: ${RS_INTROSPECTION_CLIENT_SECRET}
```

Đây là các **Spring property placeholders**. Workload runtime phải được cấp đủ ba giá trị theo policy; **không commit giá trị thật** vào repository để “mặc định cho dễ chạy”.

Ví dụ biến được cấp từ một hệ thống orchestration:

```text
RS_INTROSPECTION_URI=https://auth.example.test/oauth2/introspect
RS_INTROSPECTION_CLIENT_ID=orders-api
RS_INTROSPECTION_CLIENT_SECRET=<provided-by-secret-manager>
```

Trong phần minh họa, chuỗi `<provided-by-secret-manager>` chỉ là placeholder mô tả, **không phải credential có thật**. Việc thực thi phải dùng giá trị được cấp qua kênh đã phê duyệt, không tự phát sinh một secret đoán được.

### Vì sao đặt cả URI/Client ID trong environment?

URI và `client-id` thường không phải secret, nhưng tách chúng theo environment giúp:

- `dev` không vô tình gửi token tới AS production;
- `staging` dùng Client registration đúng môi trường;
- các RS ở từng tenant/realm có trust configuration khác nhau;
- việc thay AS endpoint có lịch sử thay đổi/approval.

**Không lấy introspection URI từ request/token chưa xác minh.** Nếu attacker tự chỉ định URI, RS có thể gửi access token và credential RS tới endpoint không đáng tin, gây rò bí mật hoặc SSRF.

## 7. Biến môi trường và relaxed binding: hai cách đặt tên

Spring Boot có cơ chế **relaxed binding** để ánh xạ tên cấu hình canonical sang biến môi trường. Tuy nhiên, quy tắc biến đổi **dấu chấm, dấu gạch ngang, chữ hoa và chỉ số danh sách** cần tuân theo tài liệu của phiên bản Boot; đừng tùy ý thêm gạch dưới rồi giả định luôn khớp.

Cách đơn giản và dễ kiểm thử cho ví dụ trên là dùng **placeholder tùy đặt tên**:

```yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          client-secret: ${RS_INTROSPECTION_CLIENT_SECRET}
```

`RS_INTROSPECTION_CLIENT_SECRET` là tên environment variable do nhóm triển khai quy định, không cần suy ra từ canonical Spring property name.

Nếu muốn **override property trực tiếp** bằng biến môi trường theo relaxed binding, với canonical property:

```text
spring.security.oauth2.resourceserver.opaquetoken.client-secret
```

quy tắc cho environment variables thường là **đổi dấu chấm thành `_`, xóa dấu `-`, viết hoa**, tương ứng:

```text
SPRING_SECURITY_OAUTH2_RESOURCESERVER_OPAQUETOKEN_CLIENTSECRET
```

Điểm thực tế: `CLIENTSECRET` trong tên canonical mapping **không giống** tên `RS_INTROSPECTION_CLIENT_SECRET` mà ta đặt ở placeholder. Hai chiến lược khác nhau, nên **chọn một hợp đồng cấu hình rõ và test giá trị đã bind**. Không đặt nhiều tên tương tự khiến một environment lấy nhầm secret cũ.

## 8. Local development: test secret, không chia sẻ production credential

Trong development:

1. Dùng **AS local/test realm** và RS introspection registration riêng.
2. Secret test có scope/authorization tối thiểu, không cho phép query token production.
3. Cấp qua **IDE run configuration, secret store của máy hoặc môi trường shell được kiểm soát**, không commit.
4. Nếu dùng file cục bộ chứa secret, bảo đảm nó **không được track, sao lưu/chia sẻ bừa và có quyền file phù hợp**.
5. Tắt verbose logging HTTP body/headers chứa token.

Ví dụ biến mô tả trong run configuration:

```text
RS_INTROSPECTION_URI=https://auth-dev.example.test/oauth2/introspect
RS_INTROSPECTION_CLIENT_ID=orders-api-dev
RS_INTROSPECTION_CLIENT_SECRET=<injected-dev-only-secret>
```

**Spring Boot không tự động đọc một file `.env` theo mọi cách framework khác thực hiện.** Một file `.env` chỉ có ý nghĩa nếu shell, IDE, Docker Compose, plugin hoặc cơ chế import mà dự án dùng **thực sự nạp file**. Đừng viết hướng dẫn “chỉ tạo .env rồi Spring Boot tự nhận” nếu chưa kiểm tra quá trình nạp.

### Không để ví dụ thành credential thật

Các đoạn code/doc nên dùng `<redacted>`, `<test-only>` hoặc giá trị giả không có quyền. **Không chụp màn hình Environment/Actuator khi đang hiển thị secret**, dù là môi trường staging nếu staging có đường tới dịch vụ thật.

## 9. Đưa secret qua command line có rủi ro gì?

Ví dụ không nên dùng ở production:

```text
java -jar orders-api.jar --spring.security.oauth2.resourceserver.opaquetoken.client-secret=<real-secret>
```

Giá trị trên có thể xuất hiện trong:

- **Process arguments** qua công cụ quản trị máy chủ/container;
- shell history hoặc terminal recording;
- CI job log, crash dump và ticket hỗ trợ;
- audit/snapshot của orchestrator.

Ngay cả khi ứng dụng xử lý secret đúng, **cách cấp secret** đã tạo đường rò. Thông thường nên dùng **secret manager injection hoặc volume được bảo vệ** thay vì đặt giá trị thật trong command line.

Biến môi trường cũng **không miễn nhiễm**: người có quyền phù hợp trên host/pod có thể đọc environment của tiến trình, một số công cụ debug có thể dump nó, và khi tạo pod bằng khai báo literal, giá trị có thể bị ghi vào control-plane history.

**Kết luận:** Không có “một biến môi trường là bất khả xâm phạm”. Hãy xác định **attacker capability**, quyền của operator và nơi secret được giữ trước/sau khi truyền tới process.

## 10. Docker: tránh build-time secret và image layer

Một Dockerfile không nên nhúng credential RS:

```dockerfile
# Minh họa sai - KHÔNG DÙNG:
FROM eclipse-temurin:17-jre
ENV RS_INTROSPECTION_CLIENT_SECRET=my-hardcoded-secret
COPY build/libs/orders-api.jar /app/orders-api.jar
ENTRYPOINT ["java", "-jar", "/app/orders-api.jar"]
```

Ngay cả `ARG` được dùng trong build có thể bị lộ qua layers, build cache hoặc build provenance tùy cách xây image. **Không coi build argument là secret vault**.

Một cấu hình tốt hơn tách **image bất biến** khỏi **runtime secret injection**:

```dockerfile
FROM eclipse-temurin:17-jre
WORKDIR /app
COPY build/libs/orders-api.jar /app/orders-api.jar
USER 10001
ENTRYPOINT ["java", "-jar", "/app/orders-api.jar"]
```

Image trên chưa tự cấp secret. Khi triển khai, Docker/orchestrator cung cấp secret theo chính sách. Chạy non-root giúp thu hẹp một số quyền nhưng **không thay thế** bảo vệ secret volume, mạng hoặc quyền truy cập của container runtime.

Nếu Docker Compose dùng `environment` hoặc `env_file`:

- File có secret phải nằm ngoài source/artifact được chia sẻ và có ACL phù hợp.
- Kiểm `docker inspect`, runtime logs và quyền truy cập của người quản trị host.
- Cân nhắc **file-backed secret** khi công cụ orchestration hỗ trợ.
- Không copy secret vào image trong bước build cho mục đích runtime.

## 11. Kubernetes Secret: dùng đúng nhưng hiểu giới hạn

Kubernetes có đối tượng **`Secret`** để tách dữ liệu nhạy cảm khỏi config ứng dụng, nhưng **`data` ở manifest là Base64 encoding, không phải mã hóa bảo mật theo nghĩa cryptographic**. Bảo vệ thực tế còn phụ thuộc **etcd encryption at rest, RBAC, audit, network/control plane và quyền pod/node**.

Ví dụ **Deployment** tham chiếu một Secret **đã được tạo và bảo vệ bởi quy trình riêng**:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-api
spec:
  replicas: 2
  selector:
    matchLabels:
      app: orders-api
  template:
    metadata:
      labels:
        app: orders-api
    spec:
      containers:
        - name: orders-api
          image: registry.example.test/orders-api:release-id
          env:
            - name: RS_INTROSPECTION_URI
              value: https://auth.example.test/oauth2/introspect
            - name: RS_INTROSPECTION_CLIENT_ID
              value: orders-api
            - name: RS_INTROSPECTION_CLIENT_SECRET
              valueFrom:
                secretKeyRef:
                  name: orders-rs-introspection
                  key: client-secret
```

Ở ví dụ này, giá trị thật **không xuất hiện trong Deployment YAML**. Nhưng các thành phần có quyền **read Secret**, quyền **exec vào container**, quyền đọc environment của process hoặc quyền host/node cao vẫn có khả năng tiếp cận.

### Các kiểm soát nên xem xét

- **RBAC**: không cấp `get/list/watch secrets` toàn namespace cho account không cần.
- **ServiceAccount** riêng cho workload, tránh quyền cluster-wide.
- **Encryption at rest** cho Kubernetes Secret nếu hạ tầng hỗ trợ/cấu hình đúng.
- **Audit** việc đọc/sửa Secret và quyền tạo pod/exec/ephemeral containers.
- **Network policy và TLS** bảo vệ đường tới AS, tránh egress tùy tiện.
- **Secret lifecycle**: tạo từ hệ thống quản lý, cấp phát, rotate, thu hồi và kiểm version.
- **Không log `kubectl get secret -o yaml`** hoặc paste kết quả vào issue.

**Kubernetes Secret không tự động làm credential được AS chấp nhận hoặc revoke đúng**. AS phải đăng ký introspection caller và quản lý quyền của Client tương ứng.

## 12. Kubernetes mounted Secret và Spring Boot configtree

Không muốn giữ credential trong environment variables? Có thể mount secret thành **file** và cấu hình Spring Boot đọc file bằng cơ chế **config tree**.

Ví dụ volume mount:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-api
spec:
  replicas: 2
  selector:
    matchLabels:
      app: orders-api
  template:
    metadata:
      labels:
        app: orders-api
    spec:
      containers:
        - name: orders-api
          image: registry.example.test/orders-api:release-id
          volumeMounts:
            - name: rs-secrets
              mountPath: /run/secrets/orders-rs
              readOnly: true
      volumes:
        - name: rs-secrets
          secret:
            secretName: orders-rs-introspection
            items:
              - key: client-secret
                path: client-secret
```

Một cách rõ ràng là ứng dụng sử dụng Spring Config Data import:

```yaml
spring:
  config:
    import: "configtree:/run/secrets/orders-rs/"
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: ${RS_INTROSPECTION_URI}
          client-id: ${RS_INTROSPECTION_CLIENT_ID}
          client-secret: ${client-secret}
```

Với cấu trúc file trên, khóa `client-secret` được import từ **tên file** trong config tree. Một secret file nên có **đúng nội dung credential**; lưu ý việc người tạo Secret thêm newline cuối, encoding hoặc khoảng trắng có thể làm credential bị sai nếu bên cấp/nhận không thống nhất.

**Đây là lựa chọn cấu hình**, không phải quy định bắt buộc. Đặt tên file `client-secret` quá chung có thể gây xung đột với property khác; trong môi trường phức tạp, nên dùng **đường dẫn/thư mục và tên property có namespace rõ**, cùng contract test.

### Thay đổi volume chưa đồng nghĩa Spring tự reload

Kubernetes có thể cập nhật projected Secret volume sau khi Secret đổi, nhưng **environment variables của process không tự thay đổi** và **Spring Boot property đã bind/introspector đã khởi tạo cũng không mặc nhiên reload theo file mới**. Với mounted Secret phải thiết kế **application reload, bean reinitialization hoặc rollout/restart** an toàn. Không khẳng định chỉ cần Secret object đổi là HTTP introspection ngay lập tức dùng giá trị mới.

Nếu mount qua `subPath`, còn phải chú ý hạn chế cập nhật mounted Secret theo cơ chế Kubernetes. Kiểm chứng hành vi của đúng bản Kubernetes/CSI driver trong staging.

## 13. Secret manager bên ngoài: Vault, cloud secret store, CSI

Khi hệ thống lớn, việc chỉ lưu secret trong manifest hoặc file thủ công rất khó quản trị. Các lựa chọn kiến trúc gồm:

| Kiểu cấp secret | Ưu điểm | Điều cần quản trị |
| --- | --- | --- |
| **Runtime environment injection** | Tương thích cao, dễ cấu hình Spring | Process/env disclosure, restart/rotation, operator access |
| **Mounted secret volume** | Giảm nhu cầu đưa secret vào env, dễ phân quyền file | File permissions, cập nhật/reload, pod/node access |
| **Kubernetes Secret + controller** | Tích hợp orchestration, có RBAC | Encryption at rest, quyền đọc Secret, sync lag |
| **External Secrets/CSI integration** | Kết nối secret manager và pod | IAM workload, mount lifecycle, retry/rotation |
| **Spring Config Data integration** | Có thể nhập config từ nguồn ngoài phù hợp | Boot version, client auth, thứ tự load và reload |
| **Ứng dụng gọi secret manager SDK** | Chủ động cache/refresh theo policy | Bootstrap identity, latency, availability, leak vào logs |

Không có giải pháp duy nhất. Khi chọn cần xét **quyền tác vụ, time-to-rotate, blast radius, audit, multi-region, khả năng phục hồi khi secret store outage** và khả năng tránh leak sang ứng dụng.

### Bootstrap credential: vòng lặp cần giải quyết

Để lấy secret từ Vault/cloud secret manager, workload cũng cần **chứng minh danh tính**. Nên ưu tiên **workload identity/IAM role/service account identity** do platform cung cấp và cấp quyền tối thiểu. **Đừng giải bài toán lưu secret bằng cách hardcode một “master Vault token” trong application.yml**.

Khóa, token hoặc role dùng bootstrap secret manager cũng cần TTL, rotation và audit phù hợp. Nguồn cấp secret không tự trở thành đáng tin chỉ vì có tên “vault”.

## 14. Spring Boot đọc secret ở thời điểm nào?

Khi khởi động, Spring Boot tạo **Environment**, đọc/import configuration, bind properties rồi tạo các bean. Resource Server auto-configuration hoặc bean introspector được khởi tạo với những giá trị đã có.

```mermaid
sequenceDiagram
    autonumber
    participant P as Platform / Secret manager
    participant S as Spring Boot startup
    participant B as OpaqueTokenIntrospector
    participant A as Authorization Server
    P-->>S: RS introspection credential qua runtime injection
    S->>S: Resolve properties và validate required settings
    S->>B: Construct Resource Server introspector
    B->>A: POST /introspect + credential RS
    A-->>B: Token metadata hoặc lỗi credential
    Note over S,B: Secret rotation sau startup cần reload/rollout theo thiết kế
```

Hậu quả:

- Nếu cấu hình yêu cầu secret nhưng không có, **nên fail startup** với thông báo lỗi được redact.
- Nếu secret sai, ứng dụng có thể startup nhưng **lỗi khi introspect** tùy implementation; cần readiness/contract test bảo đảm phát hiện.
- Nếu secret thay đổi sau startup, **không bảo đảm bean tự thay credential**.
- Secret trong `@Value`/`@ConfigurationProperties` thường là **chuỗi trong memory**; không thể coi JVM memory là nơi bí mật bất khả xâm phạm khi process bị chiếm.

**Không in resolved Spring Environment để “xác nhận secret đã load”**. Có thể kiểm **có/không, cấu hình version, trạng thái kết nối đã xác thực** mà không xuất secret.

## 15. Kiểm cấu hình bắt buộc và fail startup an toàn

Một cách để giảm lỗi thiếu cấu hình là yêu cầu **placeholder không có default secret**:

```yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: ${RS_INTROSPECTION_URI}
          client-id: ${RS_INTROSPECTION_CLIENT_ID}
          client-secret: ${RS_INTROSPECTION_CLIENT_SECRET}
```

Không dùng dạng:

```yaml
# KHÔNG NÊN: tự mở cửa dùng secret đoán được khi biến thiếu.
client-secret: ${RS_INTROSPECTION_CLIENT_SECRET:password123}
```

Nếu Spring vẫn chạy với `password123` trong môi trường bị cấu hình sai, bí mật mặc định trở thành đường tấn công và gây khó điều tra.

Để kiểm business configuration tùy biến, có thể dùng `@ConfigurationProperties` và Bean Validation.

```java
import jakarta.validation.constraints.NotBlank;
import org.springframework.boot.context.properties.ConfigurationProperties;
import org.springframework.validation.annotation.Validated;

@Validated
@ConfigurationProperties(prefix = "app.rs.introspection")
public record RsIntrospectionSettings(
    @NotBlank String issuer,
    @NotBlank String audience,
    @NotBlank String credentialRef) {
}
```

Đoạn record trên minh họa cách **validate metadata cấu hình**, không lưu secret trong `credentialRef`: đây có thể là reference tới secret manager. Để binder/validation thực sự chạy, cần **đăng ký `@ConfigurationPropertiesScan` hoặc `@EnableConfigurationProperties`**, dependency validation phù hợp và cấu hình tương ứng. **Đừng hiểu annotation tự kích hoạt khi chưa có Boot binding**.

Với actual secret, một validation check an toàn nên bảo đảm **giá trị có mặt và đủ điều kiện**, nhưng không ghi chính chuỗi đó trong exception, validation error, metrics hay log.

## 16. Secret phải được quản lý theo environment và tenant

| Environment | Credential hợp lệ | Điều cần ngăn |
| --- | --- | --- |
| **Local dev** | Test-only AS/RS credential | Dev dùng nhầm production AS hoặc token thật |
| **CI test** | Credential synthetic/ngắn hạn từ test AS | CI log/test report chứa production secret |
| **Staging** | RS registration và secret riêng staging | Truy vấn token production hoặc copy prod secret |
| **Production** | Secret riêng workload, issuer, audience | Một secret dùng được từ tất cả app/region/tenant |
| **Disaster recovery** | Quyền/credential theo kế hoạch DR | Replica không được kiểm quyền hoặc secret quá cũ |

Nếu cùng một `client-secret` được tái dùng cho nhiều RS, khi một RS bị chiếm, attacker có thể được cấp khả năng introspection cho nhiều resource mà AS không phân biệt được. **Tạo credential riêng cho mỗi workload/RS hoặc từng trust domain khi có thể**; AS hạn chế mỗi caller chỉ được xem metadata token cần thiết.

**Secret per environment không đồng nghĩa issuer per environment** nếu chưa kiểm runtime endpoints và trust config. Cần **contract tests** xác minh từng deployment đang hỏi đúng AS và không trộn client registration.

## 17. Quyền của introspection caller tại Authorization Server

Việc giấu secret khỏi Git **không giúp đủ** nếu RS credential có quyền tra metadata của **mọi token của mọi tenant**.

AS cần kiểm:

1. Caller được **xác thực** bằng credential/hình thức đã đăng ký.
2. Caller có quyền sử dụng `/introspect`.
3. Caller được phép thấy token metadata **dành cho resource/audience của mình**.
4. Response chỉ chứa **fields cần thiết** cho RS, tránh profile PII không liên quan.
5. Token không hợp lệ/không được công bố theo policy có thể trả `{"active":false}`.
6. Có rate limit, audit và phát hiện introspection enumeration.

Ví dụ response:

```json
{
  "active": true,
  "iss": "https://auth.example.test",
  "aud": ["https://orders-api.example.test"],
  "scope": "orders.read",
  "sub": "orders-sub-42",
  "exp": 1893456000
}
```

**RFC 7662 bắt buộc trường `active` trong response thành công; `iss`, `aud`, `scope`, `sub`, `exp` là tùy chọn theo chuẩn**, nhưng có thể được yêu cầu riêng bởi hợp đồng AS–RS. Tài liệu cấu hình secret phải đi kèm policy **caller authorization và metadata disclosure**, không dừng ở “client secret đủ dài”.

## 18. Secret manager, AS và RS là các trust boundary riêng biệt

Một credential tồn tại trong secret manager không có nghĩa nó an toàn nếu:

- AS chưa giới hạn quyền của introspection caller;
- Spring RS có debug filter ghi credential;
- người có quyền exec vào pod đọc runtime env;
- log collector gửi request body `token=...` và Basic Authorization tới vendor;
- secret bị chia sẻ qua nhiều workload/tenant không cần thiết;
- AS bị compromise nên trả metadata giả ngay cả khi RS xác thực đúng.

Đánh giá cần phân biệt:

**Confidentiality của secret:** kẻ lạ có lấy được secret không?

**Authentication của caller:** AS có biết RS đang gọi không?

**Integrity của token validation:** AS có thật sự trả metadata đúng token state không?

**Authorization tại RS:** request có đủ quyền trên route và bản ghi không?

**Availability và consistency:** khi AS/secret store lỗi hoặc revoke, RS xử lý ra sao?

Không có một cấu hình Spring nào tự bao trùm cả năm vấn đề này.

## 19. Cách gửi introspection credential an toàn qua HTTPS

Ví dụ introspection request:

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <rs-introspection-credential>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

token=otk_example_T1&token_type_hint=access_token
```

**Lưu ý**:

- `Authorization: Basic` ở đây chứa credential của **RS**, **khác** `Authorization: Bearer T1` ở đường Client→RS.
- Secret nên chỉ được dùng trên **TLS đã kiểm chứng certificate/hostname**; tránh HTTP plain text.
- Với OAuth **`client_secret_basic`**, Client ID và secret được form-encoded trước khi tạo Basic credential theo RFC 6749; thư viện framework đáng tin nên thực hiện phần này, không tự nối chuỗi tùy tiện.
- AS có thể dùng **private_key_jwt, mTLS hoặc cơ chế xác thực caller khác** theo triển khai; properties `client-id`/`client-secret` là một profile cấu hình, **không mặc định hỗ trợ tất cả cơ chế thay thế**.
- Tránh đưa credential vào URL/query và logging `Authorization`/form body.

**Bảo vệ TLS giữa RS và AS** không thay thế audience/issuer/scope checks. Secret cho phép RS truy vấn metadata; token có `active:true` vẫn có thể không được phép truy cập `orders-api` nếu nó dành cho một audience khác.

## 20. Cơ chế secret rotation: thay credential mà không hạ bảo mật

**Rotation** là việc thay credential đang dùng bằng credential mới và ngừng tin credential cũ theo một kế hoạch có kiểm soát. Với RS introspection client secret, quá trình liên quan **ít nhất ba phía**:

1. **AS** chấp nhận credential mới cho introspection caller `orders-api`.
2. **Secret manager/orchestrator** phân phối credential mới tới các Spring RS instance.
3. **RS** thực sự sử dụng credential mới khi gọi AS; sau đó AS mới vô hiệu hóa credential cũ.

```mermaid
sequenceDiagram
    autonumber
    participant O as Operator / Change control
    participant A as Authorization Server
    participant S as Secret manager
    participant R as Spring Resource Server cluster
    O->>A: Tạo credential v2 cho RS
    A-->>O: Credential v2 sẵn sàng
    O->>S: Lưu/activate secret version v2
    S-->>R: Inject v2 qua rollout/reload có kiểm soát
    R->>A: Introspect bằng v2
    A-->>R: Thành công theo quyền RS
    R-->>O: Telemetry readiness/coverage đã kiểm chứng
    O->>A: Disable credential v1 sau khi an toàn
    A-->>O: v1 không còn được chấp nhận
```

**Quan trọng:** Không phải AS nào cũng hỗ trợ **hai `client_secret` đồng thời cho một Client registration**. Nếu AS không hỗ trợ overlap, có thể cần đăng ký **caller identity mới**, triển khai theo chiến lược riêng hoặc chấp nhận một khoảng gián đoạn đã lên kế hoạch. **Không coi overlap là tính năng OAuth bắt buộc**.

Với profile cho phép overlap, trình tự thường an toàn hơn:

```text
t0: RS đang dùng secret v1, AS chấp nhận v1.
t1: AS bổ sung v2, có thời gian overlap giới hạn.
t2: Secret manager cập nhật v2.
t3: Rolling restart/reload các RS để thực sự dùng v2.
t4: Xác minh mọi instance/vùng gọi introspection bằng v2.
t5: AS vô hiệu hóa v1; cảnh báo nếu còn caller thử v1.
t6: Xóa bản sao v1 khỏi nơi không cần, đóng change.
```

**Không xóa v1 trước khi RS được xác minh đang dùng v2**, trừ khi đang xử lý sự cố lộ credential và ưu tiên containment. Ngược lại, **không để v1 tồn tại vô thời hạn** chỉ vì muốn tránh mọi downtime.

## 21. Rotation không mặc nhiên thu hồi access token và refresh token

Đây là một trong những nhầm lẫn nguy hiểm nhất:

| Thao tác | Tác động trực tiếp | Không tự động bảo đảm |
| --- | --- | --- |
| Rotate **RS introspection client secret** | RS phải đổi credential khi gọi `/introspect` | Access token đã phát tự bị revoke |
| Rotate **OAuth Client secret** | Confidential Client đổi credential ở token endpoint | Access/refresh token cũ của Client tự mất hiệu lực |
| Revoke **access token** | Token không còn active khi trạng thái được thực thi | RS cache positive lập tức hết hạn |
| Revoke **refresh token/grant** | Ngăn refresh tiếp theo theo policy AS | Mọi access token cũ tự lập tức bị chặn nếu không có chính sách lan truyền |
| Rotate **JWT signing key** | Verifier cần trust key mới và ngừng tin key cũ theo kế hoạch | Mọi JWT ký bằng key cũ tự biến mất |
| Rotate **opaque token lookup HMAC key** | AS thay cách tra token digest | Tự re-hash được digest cũ nếu không còn raw token |
| Rotate **DPoP key / mTLS cert** | Binding proof thay đổi | Token gắn khóa/chứng chỉ cũ tự đổi binding sang khóa mới |

RS introspection credential chỉ chứng minh **ai đang hỏi trạng thái token**. Token `T1` và grant `G1` vẫn có **lifecycle riêng**. Khi incident có bằng chứng Client/AS/token state bị chiếm, có thể cần **rotation đồng thời revocation/reissue**, nhưng phải quyết định theo **phạm vi sự cố**, không vì “đã đổi secret” mà tuyên bố token đã an toàn.

## 22. Khi AS từ chối secret mới: đừng fallback sang mở cửa API

Sau rotation, có thể xảy ra lỗi:

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <new-rs-credential>
Content-Type: application/x-www-form-urlencoded

token=otk_example_T1
```

AS từ chối introspection caller vì secret mới chưa được activate/đã nhập sai. Đây là **lỗi xác thực caller RS→AS**, không phải bằng chứng rằng **T1 của người dùng** đã hết hạn.

Phân biệt:

| Kết quả từ AS | Diễn giải | Hành vi RS |
| --- | --- | --- |
| HTTP 200, `{"active":true}` | AS có trả metadata hợp lệ về token theo context | Tiếp tục issuer/audience/scope/authorization |
| HTTP 200, `{"active":false}` | Token không được coi active trong context | Không cho request vào business API |
| HTTP 401/403 từ `/introspect` cho credential RS | RS không được xác thực/cho phép gọi endpoint | **Fail closed**, sửa credential/policy |
| HTTP 5xx/timeout | Không xác minh được | **Fail closed**, xử lý availability |
| TLS certificate error | Không xác minh được peer AS | Không bypass TLS trust |
| JSON thiếu các trường contract yêu cầu | Không đủ bằng chứng xác minh | Từ chối theo policy, cảnh báo |

**Không viết logic** “introspection 401 thì cứ cho user đi tiếp vì user chắc đang đăng nhập”. Cũng không tự chuyển từ HTTPS sang HTTP hoặc sang endpoint chưa được phê duyệt chỉ vì secret mới không hoạt động.

Trong Spring Security, cơ chế mặc định map exception sang HTTP response phụ thuộc phiên bản và custom handlers. Nếu muốn phản hồi lỗi **503** cho verification outage/caller auth misconfiguration thay vì generic 401, cần thiết kế adapter/exception handling và **test end-to-end**, không khẳng định framework tự làm.

## 23. Secret rotation theo rolling deployment

Khi có nhiều Spring instances:

```text
orders-api-pod-1   -> v1
orders-api-pod-2   -> v1
orders-api-pod-3   -> v1

Activate v2 at AS; overlap window starts.
Rollout:
orders-api-pod-1   -> v2
orders-api-pod-2   -> v1
orders-api-pod-3   -> v1

After convergence:
orders-api-pod-1   -> v2
orders-api-pod-2   -> v2
orders-api-pod-3   -> v2

Confirm real AS introspection authentication succeeds with v2.
Disable v1 at AS.
```

Những điều cần kiểm:

- **Readiness** của mỗi pod không chỉ là JVM đang chạy; phải có chiến lược phát hiện **credential không hợp lệ** mà không gây quá tải AS.
- **Không log secret version bằng cách in toàn bộ secret**; dùng version reference hoặc metadata do deployment gán.
- **Old pod** không được nằm ngoài rolling update lâu hơn overlap window cho phép.
- **Một region bị mất kết nối** có thể chưa cập nhật v2; phải có phương án fail closed.
- **Rollback application** không được tự quay về dùng v1 đã vô hiệu hóa; rollback image và secret version phải được điều phối riêng.
- Nếu dùng **mTLS/client assertion** thay vì shared secret, thời hạn certificate/key rotation có hành vi khác; không đồng nhất.

### Readiness probe có nên introspect một token thật?

Thông thường **không dùng raw production user token làm health probe**. Nếu thiết kế cần kiểm thực tế credential, dùng **synthetic test credential/token** có quyền thấp, hạn chế tần suất và audit, hoặc cơ chế kiểm caller authentication được AS cung cấp. Không để health check đột biến tạo hàng triệu introspection requests.

## 24. Cấu hình TLS và trust cho introspection

Secret mạnh vẫn vô nghĩa nếu RS gửi nó tới endpoint bị giả mạo. Bắt buộc xét:

- **HTTPS**, kiểm hostname và certificate chain của AS.
- Trust store/CA phù hợp, có quy trình xoay CA/certificate.
- DNS, proxy và outbound egress được giới hạn đúng AS/trust domain.
- Không vô hiệu hóa certificate validation để chữa lỗi staging.
- Khi cần **mTLS**, private key/cert của RS là secret khác có vòng đời riêng; phải bảo vệ keystore.
- TLS termination ở gateway/proxy phải có ranh giới tin cậy rõ, không bỏ kiểm nội bộ tùy tiện.

Ví dụ anti-pattern cần loại:

```java
// ĐÂY KHÔNG PHẢI mã an toàn. Không dùng trust-all SSLContext
// hoặc hostnameVerifier luôn true để "sửa" lỗi AS cert.
// Một thay đổi như vậy có thể làm credential RS bị gửi
// tới peer giả mạo nếu đường mạng bị tấn công.
```

Nếu AS thay endpoint/certificate, hãy cập nhật **trust/certificate chain** được phê duyệt, không tắt xác minh TLS. Endpoint trust được cấu hình độc lập với bất kỳ `iss` nào do một token chưa xác minh cung cấp.

## 25. Spring Security: secret tạo quyền introspect, không cấp quyền cho API

Hãy tách hai bước:

```mermaid
flowchart TD
    C[Client presents opaque bearer token] --> R[Spring Resource Server]
    R --> I[Call AS introspection using RS credential]
    I --> A{AS authenticates RS?}
    A -- No --> E[Verification unavailable: deny]
    A -- Yes --> T{Token active and metadata valid?}
    T -- No --> X[Invalid token: deny]
    T -- Yes --> S{Issuer, audience, scope, expiry match?}
    S -- No --> N[Authorization failure: deny]
    S -- Yes --> O{Business object and tenant rights?}
    O -- No --> D[Access denied]
    O -- Yes --> P[Allow API operation]
```

**Điều kiện chính xác** cần hiểu:

1. RS giữ **introspection credential** để AS phân quyền cho một câu hỏi token.
2. AS trả `active:true` và metadata **theo chính sách caller**.
3. Spring tạo authenticated principal/authorities qua opaque-token integration.
4. RS kiểm **issuer, audience, expiration và scope** theo contract; một số validator cần viết thêm.
5. Tầng nghiệp vụ kiểm **owner/tenant/object-level authorization**, không tin một token đủ scope là quyền xem mọi dữ liệu.

**Không cho AS credential vào Client-side HTML/JavaScript**. Nếu một ứng dụng browser cần backend làm introspection, hãy để backend BFF/RS giữ credential. Browser chỉ dùng những credential mà kiến trúc công khai cho phép, không có khả năng giữ một `client_secret` chung an toàn.

## 26. Spring Security Resource Server cấu hình opaque token

Với **Spring Boot 3.x / Spring Security 6.x (Servlet MVC)**, mẫu cấu hình tham khảo:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.annotation.web.configurers.AbstractHttpConfigurer;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
public class ApiSecurityConfig {
  @Bean
  SecurityFilterChain apiSecurity(HttpSecurity http) throws Exception {
    return http
        .securityMatcher("/api/**")
        // Chỉ cho API stateless thật sự dựa vào Bearer header,
        // không áp dụng bừa cho cookie-based BFF.
        .csrf(AbstractHttpConfigurer::disable)
        .sessionManagement(session ->
            session.sessionCreationPolicy(SessionCreationPolicy.STATELESS))
        .authorizeHttpRequests(auth -> auth
            .requestMatchers(HttpMethod.GET, "/api/orders/**")
                .hasAuthority("SCOPE_orders.read")
            .anyRequest().denyAll())
        .oauth2ResourceServer(oauth2 ->
            oauth2.opaqueToken(Customizer.withDefaults()))
        .build();
  }
}
```

Tích hợp Resource Server cần dependency phù hợp, chẳng hạn **`spring-boot-starter-oauth2-resource-server`** và Spring Security modules được BOM của phiên bản quản lý.

**Giới hạn của ví dụ**:

- Chỉ bảo vệ `/api/**` bởi chain này; các route khác cần **chain/deny policy khác**. Không giả định không có chain là mọi request tự bị từ chối.
- `.opaqueToken(...)` giúp xác thực qua introspection theo cấu hình nhưng **không đảm bảo sẵn** issuer/audience/domain policy tùy ứng dụng.
- `csrf().disable()` không thích hợp nếu route sử dụng **browser session cookie** làm credential tự gửi.
- `hasAuthority("SCOPE_orders.read")` là quyền **route**, không phải quyền trên từng đơn hàng.
- DPoP/mTLS-bound token đòi **sender-proof verification** ngoài khả năng chỉ bật Bearer opaque introspection thông thường.

Trong những phiên bản Spring Security khác, DSL và class có thể thay đổi; cần đối chiếu **tài liệu của version thực chạy**. Các ranh giới credential và quyền vẫn giống nhau.

## 27. Spring Boot Actuator: đừng biến endpoint chẩn đoán thành lỗ rò

Những endpoint như **`/actuator/env`** hoặc **`/actuator/configprops`** có thể làm lộ **property names, sources, bean config và trong một số cấu hình giá trị**.

Spring Boot có cơ chế **sanitization/masking** và các tùy chọn kiểm soát khả năng hiển thị giá trị; hành vi **khác nhau tùy phiên bản và cấu hình**. Không nên dựa vào “Boot tự mask mọi thứ” như hàng rào duy nhất.

Một hướng cấu hình bảo thủ để xem xét:

```yaml
management:
  endpoints:
    web:
      exposure:
        include: health,info
  endpoint:
    env:
      show-values: never
    configprops:
      show-values: never
```

**Cấu hình trên chỉ minh họa một policy của Boot 3.x**, phải kiểm compatibility trên phiên bản thật. `include: health,info` giới hạn endpoint actuator được expose qua web của cấu hình này; **không tự chứng minh mọi actuator endpoint đều không truy cập được qua đường khác**, và các hệ khác vẫn có thể dump Environment.

Kiểm bổ sung:

- Spring Actuator security policy, network/ingress và management port.
- `/actuator/heapdump`, `/actuator/threaddump` hoặc support dump nếu được bật: có thể chứa dữ liệu memory/process nhạy cảm.
- `logging.level` không để mã HTTP client ghi Basic Authorization/introspection body.
- `@ConfigurationProperties` và `toString()` không in secret.
- Error handlers không trả exception message chứa resolved property.

**Giữ debug endpoint khó truy cập** là biện pháp bổ sung, không thay cho **không đưa raw secret vào log/dump** khi không cần.

## 28. Environment variables trong crash dump, diagnostic và process memory

Kể cả khi source code không có secret, runtime có thể làm lộ:

| Nơi | Đường rò | Giảm thiểu |
| --- | --- | --- |
| **Process environment** | Người có quyền trên node/pod/process đọc biến | Workload isolation, RBAC, không truyền secret ra job khác |
| **Heap dump** | Chuỗi credential còn trong memory | Giới hạn dump/retention/truy cập, không upload public |
| **Thread dump/stack trace** | Context hoặc logging code chèn secret | Redaction, không log raw parameters |
| **HTTP diagnostics** | Dump Basic Authorization hoặc form `token=...` | HTTP client logging allowlist |
| **CI/CD** | Dump build env hoặc command arguments | Mask secrets, restrict logs, không echo |
| **Support ticket** | Paste cấu hình đã resolve | Chia sẻ config shape/credential reference thay value |
| **APM** | Capture headers, env, response metadata | Vendor config, sampling và field policy |
| **Backup/snapshot** | Secret volume hoặc metadata lâu tồn tại | Encrypt, access, lifecycle, restore controls |

Một container chạy non-root không ngăn một người có quyền **Kubernetes admin/node root** truy cập tất cả thông tin. Mỗi threat model phải nói rõ **ai đang được tin** và vì sao.

### Đừng bật debug để “kiểm từng ký tự secret”

Nếu secret không khớp, hãy so **secret version/reference, sự kiện rotation, thời điểm rollout, mã lỗi AS caller authentication**. Không in giá trị thật rồi paste vào chat để đối chiếu.

## 29. Threat model: nếu một loại secret bị lộ thì sao?

| Tài sản lộ | Attacker có thể thử gì? | Hành động ưu tiên |
| --- | --- | --- |
| **RS introspection client secret** | Giả caller RS nếu còn có đường truy cập AS và không có ràng buộc khác | Disable/rotate credential; audit metadata queries, giới hạn caller |
| **Confidential OAuth Client secret** | Giả Client ở token endpoint với grant mà AS cho phép | Rotate secret, kiểm grant/token issuance, giới hạn Client policy |
| **Bearer access token** | Dùng token tới đúng audience khi còn active | Revoke token/grant theo risk, chặn log leak, xem API access |
| **Refresh token** | Xin access token mới nếu không bị binding/rotation chặn | Revoke refresh family/grant, kiểm reuse/successors |
| **JWT signing private key** | Tạo JWT chữ ký hợp lệ cho key bị lộ | Key distrust/rotation ở AS và RS; đánh giá token còn hạn |
| **Opaque token lookup HMAC key** | Giảm bảo vệ digest lookup/token metadata theo phạm vi lộ | Đánh giá database/access, key version và khả năng reissue |
| **DPoP private key** | Ký proof cho token tương ứng nếu attacker có token | Revoke token bound với key, rotate key, kiểm Client compromise |
| **mTLS private key** | Chứng minh danh tính TLS Client nếu các điều kiện khác cho phép | Revoke/rotate cert/credential, đánh giá issuance/binding |

Không phải RS introspection secret lộ là attacker **tự cấp được mọi access token**. Quyền thông thường của credential này là **hỏi introspection**, do AS phân quyền. Nếu AS cấu hình sai cho cùng credential quyền issuance/admin, blast radius mới rộng hơn.

Không phải bearer token bị lộ có thể dùng **sau khi hết hạn hoặc đúng mọi audience**. Impact phụ thuộc **active state, scope, audience, sender binding, TTL và quyền nghiệp vụ**.

## 30. Quy trình ứng cứu khi introspection credential bị lộ

Một runbook mẫu:

### 30.1. Xác nhận và giới hạn

1. Xác định **credential ID/version, workload/RS, issuer, môi trường, khoảng thời gian và nơi có thể lộ**.
2. Thu thập bằng chứng từ **audit của AS, secret manager, Kubernetes/IAM, gateway và RS**, không sao chép secret vào ticket.
3. Kiểm AS introspection caller có thể xem **audience/metadata nào**, có thể introspect token bất kỳ hay không.
4. Nếu có bằng chứng đang bị khai thác, **disable credential cũ ngay theo quy trình emergency**; chấp nhận lỗi introspection tạm thời thay vì tiếp tục cấp quyền trái phép.

### 30.2. Khôi phục credential và môi trường

5. Xóa quyền truy cập attacker, sửa nguồn rò (log, CI, image, RBAC, shell history, support flow).
6. Cấp secret v2 từ AS trong control plane sạch; lưu vào secret manager.
7. Rollout/reload Spring RS an toàn; kiểm authentication với AS theo quyền RS.
8. Vô hiệu hóa secret v1, xác nhận AS từ chối v1.
9. Rà lại các introspection requests bất thường và metadata exposure; xem xét thông báo khi có nghĩa vụ.
10. Xóa/cô lập bản sao secret lộ, cập nhật runbook và kiểm soát phòng ngừa.

**Không chỉ đổi biến môi trường rồi đóng incident**. Nếu credential bị lộ qua log collector, tất cả bản sao log, access policy và retention cần được đánh giá. Nếu có dấu hiệu **AS runtime/issuer cũng bị chiếm**, phạm vi sự cố vượt quá riêng introspection credential; phải xử lý **nguồn tin token**.

## 31. Phân biệt privacy metadata với secret

`client_id`, `sub`, `iss`, `scope`, `aud` và `exp` thường **không phải secret xác thực caller theo nghĩa cryptographic**, nhưng vẫn có thể chứa **định danh trực tiếp/gián tiếp hoặc dữ liệu hành vi**. Khi RS introspection trả `sub`, log/trace có thể liên kết hoạt động người dùng.

Vì vậy:

- Không đưa **raw bearer/refresh token** vào bất kỳ log mặc định nào.
- Hạn chế log **full introspection response**; chỉ giữ decision/reason code và metadata cần điều tra.
- Dùng **token fingerprint HMAC** với khóa telemetry riêng nếu cần tương quan request.
- Hạn chế độ ổn định/phạm vi của fingerprint khi không cần liên kết nhiều RS.
- Đặt **retention/ACL** cho subject/Client/tenant metadata.
- Nếu có DPoP/mTLS, không dump DPoP proof JWT, certificate private key hoặc full TLS session.

**Secret redaction** và **privacy data minimization** là hai lớp kiểm soát liên quan nhưng không đồng nhất. Một field không phải secret vẫn có thể cần hạn chế công bố theo quyền riêng tư.

## 32. Test cấu hình thiếu secret mà không in giá trị thật

Một bộ test nên bao gồm **test configuration loading** và **test network introspection contract**.

Đối với Spring Boot, có thể dùng **`ApplicationContextRunner`** hoặc `@SpringBootTest` với properties test để bảo đảm app **không startup** khi thiếu required credential. Cần lưu ý auto-configuration khác nhau theo Boot version.

Ví dụ test ở mức hợp đồng:

```text
Given: deployment không có RS_INTROSPECTION_CLIENT_SECRET
When: start Spring Boot Resource Server
Then:
  cấu hình bắt buộc không được lấy từ một default secret yếu
  readiness không chuyển healthy cho service cần introspection
  logs không chứa secret hoặc raw access token

Given: secret đã inject sai
When: RS gọi test AS introspection
Then:
  AS từ chối caller (401/403 theo implementation)
  RS không cấp quyền API
  telemetry phân loại "introspection caller authentication error"
  không trả raw secret trong error
```

**Mức test khác nhau**: Kiểm startup chỉ chứng minh property được load/bind; **chưa chứng minh AS chấp nhận secret**. Muốn kiểm full flow cần integration test với **test AS** hoặc mock HTTP endpoint có phản hồi mô phỏng đúng contract.

### Không dùng real production secret làm test fixture

CI cần dữ liệu test synthetic, có thời gian sống ngắn, được cấp qua CI secret store nếu phải truy cập AS môi trường test. Không commit `application-test.yml` với credential thật, và không echo toàn bộ resolved environment khi test fail.

## 33. Integration test: Spring Resource Server và AS introspection

```mermaid
sequenceDiagram
    autonumber
    participant T as Test client
    participant R as Spring RS under test
    participant A as Stub AS introspection
    T->>R: GET /api/orders/42 + Bearer test-T1
    R->>A: Basic credential RS + token=test-T1
    A->>A: Validate test caller credential
    A-->>R: active=true, scope, aud, iss, exp
    R-->>T: 200 nếu object policy cho phép
    T->>R: GET /api/orders/42 + invalid token
    R->>A: Introspection
    A-->>R: active=false
    R-->>T: 401 nếu profile phù hợp
```

Ma trận test quan trọng:

| Test | Input/AS response | Kỳ vọng |
| --- | --- | --- |
| Secret RS đúng, token active | `active:true`, scope/aud/iss/exp hợp lệ | Authentication thành công, còn kiểm object |
| Secret RS sai | AS từ chối caller | Không cấp quyền, cảnh báo credential |
| Secret thiếu | App fail required config hoặc readiness fail | Không fallback bằng default secret |
| Token inactive | HTTP 200 `active:false` | Không tạo authenticated principal |
| Wrong issuer | `iss` không thuộc expected issuer | RS từ chối theo policy |
| Wrong audience | Token của billing được hỏi ở orders | RS không cấp quyền |
| Thiếu `aud`/`exp` theo contract | Metadata thiếu | Fail closed |
| Thiếu `orders.read` | Scope hẹp hơn route đòi | 403 khi đã authenticated |
| Sai ownership/tenant | Scope đúng, object của user khác | 403/404 theo policy |
| AS timeout/5xx | Không có trạng thái tin cậy | Không cấp quyền, phân loại availability |
| Secret rotate v1→v2 | AS cho phép theo transition policy | RS chuyển sang v2, v1 bị disable |
| Pod vẫn dùng v1 | Đã disable v1 tại AS | Được phát hiện, không fallback |
| Cached `active:true` sau revoke | Cache positive chưa hết TTL | Đo thời gian stale và SLO |
| Secret mount đổi nhưng bean cũ chưa reload | Pod giữ credential trước rotation | Test phát hiện, yêu cầu rollout/reload |
| Actuator/env access trái quyền | HTTP request không được phép | Không thấy secret/values |
| APM/debug instrumentation | Requests chứa credential test | Không có raw secret/token trong export |
| DPoP token nhưng thiếu proof | Binding metadata `cnf` có | RS từ chối, không chấp nhận Bearer-only |

**Spring Security test helpers** như `opaqueToken()` của MockMvc có thể tạo authenticated principal giả lập và **bỏ qua network introspection**, nên không chứng minh secret được inject đúng hoặc AS đã nhận credential. Phải có **integration test dùng HTTP Bearer test token đi qua introspector thật**.

## 34. Metrics vận hành: phát hiện credential lỗi mà không log secret

| Metric/event gợi ý | Mục đích |
| --- | --- |
| `introspection_caller_auth_failed_total` | RS secret/identity không hợp lệ |
| `introspection_timeout_total` | AS hoặc network không phản hồi |
| `introspection_http_5xx_total` | AS lỗi xử lý |
| `introspection_token_inactive_total` | Token không active, tách lỗi RS credential |
| `introspection_cache_hit_ratio` | Mức giảm tải AS |
| `introspection_latency_ms` | p50/p95/p99 của call AS |
| `secret_version_rollout_coverage` | Pod/vùng đã dùng phiên bản mới theo metadata |
| `secret_rotation_old_credential_attempts_total` | Phát hiện còn caller dùng v1 |
| `revocation_commit_to_enforced_ms` | Đo thực tế RS ngừng chấp nhận token |
| `secret_exposure_incident_total` | Theo dõi sự cố config/log leak |

Tên metric chỉ là **ví dụ ứng dụng**, không phải Spring Actuator/Micrometer built-in bắt buộc. Không dùng **giá trị secret, raw token hoặc subject ID** làm metric label. Thay vào đó dùng issuer/RS reference, region, status code hoặc **secret version identifier không nhạy cảm** khi được phép.

### Sự cố xác thực caller không phải token revoked

Nếu `introspection_caller_auth_failed_total` tăng sau deployment nhưng `introspection_token_inactive_total` không đổi, có thể là secret manager sync/rotation issue. Đây là tín hiệu khác với token theft/revoke. **Phân loại đúng giúp ứng cứu nhanh và tránh “logout toàn bộ user” sai lý do**.

## 35. Secret store outage và khả năng chịu lỗi

Một hệ có AS và secret manager là hai phụ thuộc khác nhau:

| Sự cố | Nếu secret đã load và còn hợp lệ | Nếu pod mới cần secret |
| --- | --- | --- |
| Secret manager tạm outage | Pod đang chạy có thể tiếp tục introspect nếu runtime credential còn hợp lệ | Pod mới có thể fail startup/secret mount |
| AS introspection outage | Pod giữ secret vẫn không có token state mới | Không được cấp quyền khi thiếu xác minh |
| Secret bị revoke tại AS | Pod có secret cũ nhưng AS sẽ từ chối | Phải nhận v2/rollout theo policy |
| Environment variable bị thay trên orchestrator | Process cũ thường không tự nhận | Process mới có thể nhận biến mới |
| Mounted secret file được cập nhật | File có thể đổi nhưng introspector đang giữ string cũ | Cần reload/recreate client/bean đã được thiết kế |
| AS replica lag | Có thể nhận metadata token cũ | TTL/consistency và revoke SLO phải kiểm |

**Fail closed** khi chưa có bằng chứng token hợp lệ: không tạo authentication principal giả, không chấp nhận mọi token nếu không có secret, không tắt TLS verify và không dùng stale introspection cache vô hạn.

Tuy nhiên, cũng không cần **restart mọi pod mỗi lần secret manager API chậm** nếu credential đã được load và còn hợp lệ. Thiết kế availability cần dựa trên **đời sống credential, nơi cache, đường reload và error classification thực tế**.

### Startup fail vs runtime fail

- **Fail startup** khi không có cấu hình bắt buộc hoặc credential bootstrap tối thiểu.
- **Fail request** có kiểm soát khi introspection không thể xác minh.
- **Alert** khi caller authentication vào AS bắt đầu thất bại.
- **Không tự coi AS credential lỗi là người dùng nhập sai mật khẩu**.

Nếu yêu cầu độ sẵn sàng cao, đánh giá **dual secret overlap nếu AS hỗ trợ, readiness, circuit breaker, bounded retries, synthetic probes và rollout sequencing**; không đánh đổi bằng allow-all.

## 36. Case study: Spring Boot orders-api rotate secret qua Kubernetes

Một hệ thống giả định:

- `orders-api` chạy **Spring Boot 3.x / Spring Security 6.x**, 3 pod ở hai vùng.
- AS `auth.example.test` cấp opaque access token.
- RS gọi `/oauth2/introspect` bằng credential riêng `orders-api`.
- Property `client-secret: ${RS_INTROSPECTION_CLIENT_SECRET}` được inject từ Kubernetes Secret.
- Cache introspection dương tối đa 5 giây theo policy; scope route `orders.read`.
- API phải kiểm `iss`, `aud`, `exp` và quyền trên đơn hàng.

### Trước rotation

Đội kiểm tra:

1. AS có hỗ trợ **v1 và v2 đồng thời** cho cùng caller hay cần client registration khác?
2. Mọi pod dùng secret từ `secretKeyRef` hay có pod hardcode trong old config?
3. Spring app có **hot reload credential** không? Nếu không, cần rolling restart.
4. Các RS pods có thật sự dùng credential cùng **secret version** không?
5. Quá trình rollout có đủ `readiness` và không quá tải AS không?

### Thực hiện rotation

Khi AS hỗ trợ overlap:

```text
AS: create v2 and allow v1+v2 temporarily
Secret manager: publish v2
Kubernetes: Secret reference resolves to v2 for new pods
Deployment: rolling restart orders-api
Telemetry: verify every active pod authenticates with v2
AS: disable v1
Operator: verify v1 is rejected and close rotation
```

**Không log secret v2**. Đội chỉ theo dõi credential/version reference và kết quả request. Nếu pod dùng v1 bị mất kết nối trong lúc rollout, nó có thể thất bại khi gọi AS sau khi v1 bị disable; đó là lý do phải có **coverage check**.

### Trong thời gian AS không sẵn sàng

Nếu AS timeout và cache đã hết TTL, RS không cấp quyền dù credential v2 đúng. Nó có thể phản hồi lỗi dịch vụ; **không tái sử dụng token metadata stale** chỉ vì đang xoay secret.

### Nếu phát hiện v1 đã lộ

Không chờ hết overlap window chỉ để giữ availability. Kích hoạt runbook containment: **disable v1 sớm theo mức rủi ro, cô lập nguồn rò, phát v2 trong môi trường sạch**, kiểm các introspection requests trái phép và privacy metadata có thể đã lộ. Với trường hợp attacker chỉ có credential introspection, **không mặc định họ có quyền phát token**, nhưng phải xem AS caller policy thực tế.

## 37. Checklist production trước khi triển khai

| Kiểm tra | PASS khi nào? |
| --- | --- |
| Không có secret thật trong source/Git | Secret scanning/history review, test artifacts kiểm tra |
| Không có secret trong image/build layer | Image inspection/pipeline policy |
| Không có default credential yếu | Thiếu biến bắt buộc fail startup |
| Cấu hình Boot tham chiếu env/secret đúng | Contract test các property resolved mà không in value |
| AS introspection URI được pin theo trust config | Không nhận URL từ client input |
| TLS/certificate verification được bật | Integration test HTTPS thật trong môi trường test |
| RS introspection caller có credential riêng | Không dùng chung Client/web/mobile secret |
| AS giới hạn quyền caller | Caller không xem token ngoài audience/tenant |
| Kubernetes Secret có RBAC/at-rest policy | Không cấp list/watch secrets bừa, control plane audit |
| Secret manager bootstrap dùng workload identity | Không hardcode master token |
| Mounted file permissions phù hợp | Workload có quyền cần thiết, không world-readable |
| Credential rotation có owner/runbook | Có v1→v2 transition theo khả năng AS |
| Spring RS thực sự reload/rollout khi secret đổi | Test ở nhiều instance/vùng |
| AS từ chối old secret sau rotate | Negative integration test |
| Wrong secret không gây allow-all | Fail closed và phân loại lỗi |
| Spring Resource Server có scope/route policy | `SCOPE_*` theo actual grant |
| RS kiểm issuer/audience/exp theo contract | Không dừng ở `active:true` |
| RS kiểm object/tenant authorization | Token scope đúng chưa đủ |
| DPoP/mTLS profile nếu có được kiểm đúng | Không fallback sang Bearer |
| Cache TTL/issuer/RS/tenant đúng | Không giữ stale positive vô hạn |
| Revoke propagation được đo | SLO kiểm ở mọi RS instance |
| Actuator/env/configprops không lộ values | Truy cập trái quyền bị chặn, redaction test |
| Gateway/APM/SIEM không ghi credential | Kiểm trace/log thực tế |
| CI/test không dùng prod secret | Synthetic test issuer/Client registration |
| Backup và support flow có retention | Không sao chép secret vào ticket |
| Incident response thực hành được | Có khả năng disable v1 và cấp lại v2 |

Checklist phải có **bằng chứng kiểm chứng**, không chỉ đánh dấu bằng nhận định “Spring framework đã xử lý hộ”.

## 38. Những sai lầm thường gặp

1. **“Đặt secret trong `application-prod.yml` là an toàn vì file chỉ load ở production.”** Sai nếu file nằm trong Git/artifact.
2. **“Env var là nơi lưu bí mật không thể bị đọc.”** Sai: process/operator/debug có thể đọc theo quyền.
3. **“Docker `ARG` không xuất hiện trong image cache/history.”** Không được giả định; tránh build-time secret.
4. **“Kubernetes Secret Base64 là encryption.”** Sai: encoding không tự bảo vệ dữ liệu.
5. **“Đổi Kubernetes Secret object là Spring bean tự reload ngay.”** Không mặc định, đặc biệt env injection.
6. **“Secret mount qua `subPath` luôn cập nhật theo Secret mới.”** Không nên giả định; cần kiểm hành vi mount.
7. **“Cần copy secret thật vào log để biết đã load đúng.”** Sai: dùng version/reference và kết quả xác thực.
8. **“`@Value` tự mã hóa secret.”** Không; chỉ bind config.
9. **“`client-id` và `client-secret` của RS chính là credential mobile Client.”** Không: hai vai trò khác nhau.
10. **“Bật Spring `opaqueToken()` thì issuer/audience tự được kiểm mọi trường hợp.”** Không: cần hợp đồng và validator.
11. **“AS trả `active:true` thì mặc nhiên có quyền mọi order.”** Sai: còn scope, tenant, owner.
12. **“Introspection 401 là token user bị revoke.”** Không: có thể RS caller credential sai.
13. **“Khi AS lỗi, tạm bật allow-all để giữ uptime.”** Sai: fail closed.
14. **“Rotation RS secret tự revoke access token.”** Không mặc định.
15. **“Mọi AS hỗ trợ hai client secrets đồng thời.”** Không có bảo đảm chung.
16. **“Rotate xong thì old pod tự dùng new secret.”** Không nếu process/bean giữ giá trị cũ.
17. **“Rollback image có thể quay về old secret đã disable.”** Không nên; rollback application và credential là hai phần khác.
18. **“Spring Actuator chắc chắn mask mọi secret ở mọi cấu hình.”** Không được xem là hàng rào duy nhất.
19. **“Chỉ cần tắt log controller là không lộ token.”** Proxy, HTTP client, APM và SIEM còn là bề mặt.
20. **“Nếu introspection credential bị lộ, attacker chắc chắn có quyền ký JWT.”** Không; phụ thuộc quyền caller tại AS.
21. **“Đã cất secret trong Vault thì không cần IAM cho service account.”** Sai: bootstrap identity cũng cần bảo vệ.
22. **“Staging dùng prod secret tiện hơn và không tăng rủi ro.”** Sai: mở rộng blast radius.
23. **“Secret manager outage đồng nghĩa mọi pod đang chạy lập tức mất credential.”** Không nhất thiết; tùy injection/cache/expiry.
24. **“Có DPoP/mTLS thì mọi credential có thể log.”** Không: sender-binding không cho phép công bố secret/token.
25. **“CORS ngăn service khác gửi request với bearer token.”** Sai: CORS là cơ chế browser, không thay auth.
26. **“Một test dùng MockMvc `opaqueToken()` chứng minh RS secret đã hoạt động.”** Sai: post-processor có thể bỏ qua introspection thật.

## 39. Câu hỏi tự kiểm tra

1. Secret nào Spring Resource Server cần khi gọi token introspection, và secret đó khác Bearer access token như thế nào?
2. `client_id` có phải secret giống `client_secret` không? Vì sao vẫn cần giới hạn metadata?
3. Vì sao không hardcode introspection client secret trong `application-prod.yml`?
4. Một environment variable giải quyết được điều gì và không giải quyết được điều gì?
5. Kể tên ba nơi có thể rò secret dù nó không nằm trong Git.
6. Spring property placeholder `${RS_INTROSPECTION_CLIENT_SECRET}` hoạt động ở giai đoạn nào?
7. Phân biệt một placeholder env var tùy tên với biến môi trường dùng relaxed binding trực tiếp.
8. Vì sao một file `.env` không đương nhiên được Spring Boot đọc?
9. Kubernetes Secret cần những kiểm soát RBAC và encryption nào?
10. Vì sao Base64 trong Secret YAML không phải encryption?
11. Secret qua `secretKeyRef` có tự thay giá trị trong process khi object Secret đổi không?
12. Spring `configtree:` đọc secret mounted file khác gì environment injection?
13. Một mounted Secret volume đổi nội dung có bảo đảm `OpaqueTokenIntrospector` đổi credential không?
14. Vì sao `@Value` và `@ConfigurationProperties` không thay thế secret manager?
15. Khi Vault không sẵn sàng, trạng thái của pod đang chạy và pod mới có thể khác nhau ra sao?
16. Tại sao không nên đưa client secret vào Java command-line arguments?
17. Trong rotation v1→v2, AS, secret manager và RS phải đồng bộ việc gì?
18. Nếu AS không hỗ trợ hai client secrets cùng lúc, những lựa chọn vận hành nào có thể được cân nhắc?
19. Vì sao old pod có thể làm rotation thất bại dù Kubernetes Secret đã đổi?
20. Một credential bị lộ có nên tiếp tục giữ overlap tới hết giờ bảo trì không? Điều gì quyết định?
21. Rotate RS introspection secret có tự revoke access token và refresh token không?
22. HTTP 401 từ introspection endpoint khác HTTP 200 `{"active":false}` thế nào?
23. Vì sao không được dùng HTTP không xác thực chỉ để tránh lỗi TLS của AS?
24. Khi token `active:true` nhưng `aud` sai, RS cần quyết định gì?
25. Vì sao `scope` đủ không thay thế tenant/object-level authorization?
26. Nếu Spring route dùng cookie session thay Bearer header, quyết định `csrf().disable()` phải thay đổi ra sao?
27. Những Actuator endpoints và công cụ diagnostic nào phải được đánh giá nguy cơ lộ secret?
28. Vì sao phải test log/trace của APM, gateway và HTTP introspection client?
29. Kế hoạch kiểm thử nào chứng minh secret mới thực sự được AS chấp nhận?
30. Vì sao MockMvc `opaqueToken()` không đủ chứng minh RS gọi AS bằng credential thật?
31. Cache introspection cần TTL, key context và fail-closed thế nào?
32. Nếu RS cache dương 5 giây, điều đó ảnh hưởng revocation như thế nào?
33. Đâu là khác biệt giữa lỗi user token invalid và RS caller credential invalid?
34. Một HMAC lookup key của opaque token nên nằm phía AS hay RS, và vì sao?
35. Tại sao không dùng cùng secret cho local, staging và production?
36. Trong sự cố AS compromise, việc rotate RS credential có đủ để khôi phục trust của introspection không?
37. Hãy xây checklist emergency rotation có owner, log audit và rollout hai vùng.
38. Những metrics nào giúp phát hiện v1 còn được pod sử dụng nhưng không làm lộ secret?

## 40. Bài tập ứng dụng

Thiết kế một ứng dụng **Spring Boot orders-api** chạy trên Kubernetes, dùng **opaque access token** với các yêu cầu:

- AS chỉ cho `orders-api` introspect token có audience `orders-api`.
- Không có secret thật trong source, image, Docker build history hoặc CI log.
- Credential được cấp từ hệ thống quản lý secret qua Kubernetes, không dùng prod credential ở staging.
- API `GET /api/orders/{id}` cần scope `orders.read` và object ownership.
- RS kiểm `active`, issuer, audience, expiration và các điều kiện sender-binding nếu có.
- Cache introspection dương TTL tối đa **5 giây giả định**, có ngân sách thu hồi phù hợp.
- Có ít nhất ba pod, rolling secret rotation mà không fallback insecure.
- Khi AS từ chối RS secret mới hoặc timeout, API **fail closed**.

Hãy nộp những đầu ra sau:

1. Sơ đồ **secret source → orchestration → Spring Boot → AS**.
2. Một `application.yml` chứa **placeholders**, không có credential thật.
3. Một Kubernetes Deployment dùng `secretKeyRef` hoặc mounted secret + configtree.
4. IAM/RBAC matrix cho platform operator, pod service account và AS introspection caller.
5. Kế hoạch rotation v1→v2, nêu rõ **AS có hỗ trợ overlap hay không**.
6. Test matrix cho **missing/wrong secret, 200 active:false, AS timeout, wrong audience/scope, revoke và old pod**.
7. Logging/Actuator/APM controls để không lộ raw token hoặc secret.
8. Runbook ứng cứu khi v1 bị lộ: containment, reissue, kiểm audit và ngăn tái phát.

Tiêu chí đánh giá: Không chỉ đạt “ứng dụng chạy được” mà phải chứng minh **secret được cấp đúng quyền, RS xác minh token và API authorization đúng, token stale/revoked không được dùng quá giới hạn, và mọi lỗi dependency không biến thành bypass**.

**Ghi nhớ:** Trong **Spring Boot Resource Server dùng opaque OAuth 2.0 access token**, **`client-secret` của introspection caller** là credential của **RS→AS**, khác với **Bearer access token Client→RS** và các khóa/grant khác. Không hardcode trong `application.yml`, Git, Docker image hoặc logs; dùng **runtime environment placeholders, mounted secret/configtree hoặc secret manager** với **IAM/RBAC, TLS, rotation và audit**. Environment variables và Kubernetes Secret chỉ là **một phần đường cấp secret**, không tự bảo đảm bí mật hay reload. Khi thay secret, cần đồng bộ **AS, secret manager và mọi Spring instance**, kiểm thực tế trước khi disable credential cũ (hoặc containment khẩn cấp nếu đã lộ). **Đổi secret không tự revoke token**; RS vẫn phải kiểm **`active`, issuer, audience, scope, expiration, sender-binding và object authorization**, giới hạn **cache TTL/revocation lag**, và **fail closed** khi không thể introspect. Thiết kế an toàn là bảo vệ **giá trị secret, quyền sử dụng secret và toàn bộ quyết định cấp quyền từ token**.
