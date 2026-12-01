# Kết nối môi trường phát triển với dịch vụ phụ trợ cần thiết

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân loại những **dịch vụ phụ trợ (supporting services)** mà một ứng dụng cần để lập trình và kiểm thử: cơ sở dữ liệu, cache, queue/stream, object storage, hệ thống danh tính, API nội bộ và observability.
2. Thiết kế **hợp đồng phụ thuộc và service binding** cho mỗi project type, làm rõ endpoint, credential, quyền, schema, phiên bản, health, dữ liệu thử nghiệm và vòng đời.
3. Lựa chọn hợp lý giữa **container cục bộ**, **mock/emulator**, **sandbox được quản lý**, **dịch vụ chia sẻ** và **môi trường ephemeral** theo mức độ trung thực, chi phí và rủi ro.
4. Kết nối ứng dụng chạy trên host, trong Dev Container hoặc remote workspace với dịch vụ phụ trợ qua cơ chế khám phá địa chỉ, DNS, port forwarding, TLS và quyền mạng phù hợp.
5. Tạo một ví dụ dùng **Docker Compose, biến môi trường và migration/fixture**, đồng thời thiết kế workflow self-service để cấp sandbox và thu hồi tài nguyên an toàn.
6. Vận hành các kết nối bằng **readiness, retry/backoff, dữ liệu cô lập, quan sát, xử lý sự cố, guardrail và KPI Developer Experience** trong Internal Developer Platform (IDP).

## 1. Kết nối phụ thuộc là phần thiết yếu của môi trường lập trình

Giả sử developer mới được giao sửa chức năng đặt hàng trong **checkout-api**. Repository đã có source, runtime được chuẩn hóa và lệnh build đã hoạt động. Nhưng khi chạy test tích hợp, ứng dụng báo không kết nối được PostgreSQL; khi thử tạo đơn thì không tìm thấy Redis; khi gửi sự kiện thì thiếu message broker; khi đăng nhập thì cần identity provider. Một môi trường chỉ có compiler và source **chưa đủ để thực hiện tác vụ phát triển thực tế**.

Các khó khăn thường gặp:

- README ghi `localhost:5432`, trong khi API chạy trong container và `localhost` của container không phải host.
- Một database dùng chung bị nhóm khác reset schema, làm test của developer bất ngờ thất bại.
- Developer sao chép chuỗi kết nối production vào `.env` vì không có sandbox để dùng.
- Container đã chạy nhưng database chưa sẵn sàng, khiến ứng dụng bị lỗi ngay lúc khởi động.
- Object storage mock không mô phỏng được policy/behavior quan trọng của managed cloud service.
- Worker gửi được message vào queue nhưng không biết consumer nhận trùng hoặc message bị chuyển vào dead-letter queue.
- Remote workspace có đủ CPU/RAM nhưng không được phép kết nối tới DNS/region của database thử nghiệm.

Vì vậy, **development environment** nên được hiểu là **toolchain + source + cấu hình có phiên bản + các phụ thuộc có thể sử dụng và kiểm chứng**. Một dự án không nhất thiết cần bản sao production; nó cần các phụ thuộc đủ trung thực cho mục tiêu test, có thể cấp nhanh, bảo vệ dữ liệu và dọn dẹp rõ ràng.

Chủ đề này nằm trong chương **Môi trường lập trình** của mô-đun **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**. Theo định hướng mô-đun, Internal Developer Platform là **sản phẩm nội bộ** giúp lập trình viên tự tạo service, cấp tài nguyên và triển khai qua golden path, kết hợp **service catalog, template, self-service API, chính sách bảo vệ, vận hành nền tảng và đo Developer Experience**. Khả năng kết nối phụ thuộc biến nút “Create development environment” thành một trải nghiệm **thực sự chạy và kiểm thử được** thay vì chỉ tạo một container hoặc VM.

## 2. Phân biệt các loại phụ thuộc và mức độ cần thiết

| Loại phụ thuộc | Ví dụ | Nhiệm vụ phát triển cần nó | Rủi ro khi kết nối sai |
|---|---|---|---|
| **Database quan hệ** | PostgreSQL, MySQL | Migration, transaction, query, test dữ liệu | Sai schema, dùng nhầm DB chung/prod, xóa dữ liệu |
| **NoSQL hoặc search** | Document DB, search index | Index, query, mapping, consistency | Khác biệt analyzer/index, dữ liệu cũ |
| **Cache/session** | Redis | TTL, cache invalidation, rate limit, session | Key collision, eviction, dữ liệu stale |
| **Message queue/stream** | RabbitMQ, Kafka, cloud queue | Async jobs, retry, event consumer, ordering | Message trùng, topic/queue chung, DLQ không theo dõi |
| **Object/file storage** | S3-compatible storage, blob store | Upload/download, pre-signed URL, metadata | Lộ object, quyền sai, dữ liệu thật lọt vào sandbox |
| **Identity/authentication** | OIDC provider, JWT test issuer | Login, role, token verification | Bypass auth, token production, cấu hình redirect sai |
| **API nội bộ/đối tác** | Pricing API, payment gateway sandbox | Contract, error handling, circuit breaker | Gọi endpoint thật, thay đổi state ngoài ý muốn |
| **Observability** | Collector, logging/tracing backend | Debug, trace, kiểm tra correlation | PII/secret bị ghi log, telemetry trộn tenant |
| **Feature/config service** | Feature flag, config registry | Hành vi theo flag, test rollout | Sai environment hoặc default |
| **Provisioning/IAM** | Secret broker, sandbox cloud resources | Cấp account, quyền thử nghiệm | Quota, tài nguyên mồ côi, đặc quyền quá rộng |

### 2.1. Phân loại theo quan hệ với ứng dụng

Một API có thể **cần PostgreSQL** để chạy chức năng chính, **cần Redis** chỉ khi test cache, và **cần payment gateway sandbox** khi thực hiện end-to-end test. Không nên buộc mọi developer khởi tạo tất cả phụ thuộc chỉ để sửa một unit test.

Có thể phân tầng:

- **Required for boot:** thiếu dependency thì ứng dụng không thể khởi động ở chế độ đã công bố.
- **Required for functional smoke:** thiếu dependency thì một tác vụ người dùng cơ bản không hoàn thành.
- **Required for integration tests:** cần cho một tập test có quy định riêng.
- **Optional/local substitute:** có thể thay bằng mock hoặc fake cho vòng lặp code nhanh.
- **External-only:** dịch vụ chỉ tồn tại ở sandbox được quản lý vì chi phí, quyền, license hoặc hạn chế dữ liệu.

Hợp đồng cần chỉ rõ **tập phụ thuộc theo từng chế độ chạy** như `unit`, `local-dev`, `integration`, `e2e`, không gom chung vào một danh sách khổng lồ.

### 2.2. Không đồng nhất Component, Resource và instance

Trong service catalog kiểu Backstage, một `Component` có thể khai báo phụ thuộc vào một `Resource` logic, chẳng hạn `resource:default/orders-db`. Tuy nhiên:

- Resource logic không phải mật khẩu, hostname hay một database instance cụ thể.
- Một Component có thể được nối tới PostgreSQL local, sandbox per-user và managed PostgreSQL staging theo **environment binding** khác nhau.
- Một resource có thể được provision nhiều instance có identity, TTL và quota riêng.
- Một dependency được khai báo không tự tạo endpoint hoặc chứng minh kết nối hiện đang hoạt động.

**Service catalog mô tả phụ thuộc/ownership; provisioning và discovery cấp instance/binding; ứng dụng tiêu thụ thông tin kết nối**. Cần giữ các ranh giới này khi thiết kế IDP.

## 3. Mô hình kết nối: từ yêu cầu phụ thuộc tới một binding có thể sử dụng

~~~mermaid
flowchart LR
    Dev["Developer / Dev Container / Remote IDE"] --> Portal["IDP Portal / Template"]
    Portal --> Policy["Identity + Policy + Quota"]
    Policy --> Broker["Sandbox Provisioner / Binding API"]
    Broker --> DB["Database sandbox"]
    Broker --> Cache["Cache service"]
    Broker --> Queue["Queue / Stream namespace"]
    Broker --> Store["Object storage sandbox"]
    Broker --> Secret["Credential broker"]
    Broker --> Binding["Binding metadata + DNS + Lease"]
    Binding --> App["Application / Test runner"]
    App --> DB
    App --> Cache
    App --> Queue
    App --> Store
~~~

Sơ đồ mô tả **kiến trúc tham khảo**, không phải mọi môi trường đều phải dùng một broker trung tâm. Với local Compose, broker có thể chỉ là scripts và cấu hình container. Với remote workspace hoặc managed service, control plane thực sự cần xử lý IAM, network, TTL, quota và audit.

### 3.1. Các thành phần của service binding

Một **service binding** là bộ thông tin và khả năng cho phép một workload dev/test sử dụng đúng instance dịch vụ phụ trợ. Tối thiểu nên có:

| Trường | Ví dụ khái niệm | Ý nghĩa |
|---|---|---|
| **Consumer identity** | Workspace ID hoặc workload identity | Ai đang yêu cầu và sử dụng |
| **Dependency kind** | postgres, redis, queue, object-storage | Loại dịch vụ cần |
| **Resource ID** | sandbox-db-273 | Instance đã được provision và quản lý |
| **Scope** | user/team, project, dev environment | Tránh cross-tenant |
| **Endpoint** | Host/port hoặc service DNS nội bộ | Định tuyến tới instance đúng |
| **Protocol/TLS** | PostgreSQL TLS, HTTPS, AMQPS nếu yêu cầu | Cách thiết lập kết nối an toàn |
| **Credential reference** | Secret lease / workload identity | Không phải plaintext password lưu trong catalog |
| **Schema/namespace** | database, schema, queue, bucket prefix | Tách dữ liệu kiểm thử |
| **Version/capability** | PostgreSQL 16, tính năng extension cần có | Tương thích test contract |
| **Lifecycle** | READY, STALE, REVOKED, DELETING | Binding còn dùng được hay không |
| **Lease/expiry** | Thời điểm hết hạn hoặc policy TTL | Thu hồi/cleanup |
| **Owner/provenance** | Team, operation ID, nguồn provisioning | Audit và hỗ trợ xử lý lỗi |

Trong nhiều hệ thống, endpoint và credential phải được **lấy động**; không nên hardcode một IP hoặc token trong code. Một binding không chỉ là URL: nó là **định danh, quyền sử dụng, khả năng truy cập mạng, trạng thái, vòng đời và nguồn chịu trách nhiệm**.

### 3.2. Phân biệt endpoint, secret và quyền

- **Endpoint:** nơi kết nối, có thể công bố cho developer trong phạm vi được phép.
- **Credential:** thông tin xác thực, có thể là password ngắn hạn, token hoặc identity của workload; không ghi vào logs.
- **Authorization:** quyền đọc/ghi dữ liệu, queue, bucket hoặc role; có thể khác dù cùng kết nối một endpoint.
- **Network access:** có đường đi từ môi trường dev tới endpoint; chưa chắc được cấp khi có credential.
- **Service readiness:** server thực sự nhận được request theo protocol; không được suy từ việc container đã chạy.

Một lỗi `connection refused` khác với `authentication failed`, `permission denied`, `certificate verify failed` hoặc `wrong schema`. Doctor và thông báo lỗi của IDP phải phân biệt để người dùng sửa đúng nơi.

## 4. Kiểm kê phụ thuộc theo project type và nhiệm vụ

Trước khi tích hợp, platform team nên cùng service owner lập **dependency inventory**.

### 4.1. Ví dụ checkout-api

| Dependency | Chế độ cần | Hình thức trong local | Hình thức trong remote | Bên duy trì |
|---|---|---|---|---|
| PostgreSQL | Local API + integration | Compose DB và migration | Database sandbox per-workspace | Service owner + DB platform |
| Redis | Cache-related tests | Compose Redis, namespace riêng | Cache namespace/sandbox có TTL | Service owner + platform |
| Message broker | Async integration | Queue local container hoặc fake | Broker sandbox, queue per-user | Messaging platform |
| Pricing API | API contract/integration | Stub/mock server có version | Sandbox endpoint hoặc contract test | Pricing API owner |
| Identity issuer | Auth tests | Fake OIDC/JWT issuer cho unit tests | Test IdP tenant/realm cô lập | Identity platform |
| Object storage | Upload tests | Emulator/object-store local | Bucket/prefix dev theo policy | Storage platform |
| Observability | Debug/local trace | Logs/collector local nếu cần | Collector dev có tenant và quota | SRE/observability |

**Bảng là một ví dụ thiết kế**, không tuyên bố checkout-api thật sự cần mọi dịch vụ ở mọi project. Một yêu cầu “sửa phần tính giá” có thể chỉ cần Pricing API mock và unit tests; một yêu cầu migration đơn hàng cần PostgreSQL và có thể cần queue.

### 4.2. Phân loại các mức độ trung thực

Tổ chức thường có những lựa chọn:

1. **Pure fake/stub:** kiểm soát câu trả lời và lỗi, chạy trong process; nhanh nhưng dễ bỏ sót khác biệt behavior.
2. **Mock/contract server:** mô phỏng HTTP/gRPC theo schema; giúp test consumer contract, không mô phỏng toàn bộ backend.
3. **Emulator:** mô phỏng API của cloud-managed service ở mức hỗ trợ; có thể thiếu chính sách, timeout hoặc consistency.
4. **Local real engine:** PostgreSQL/Redis/RabbitMQ chạy thực trong container với data dev.
5. **Ephemeral managed sandbox:** dùng managed engine thực, cấp tạm, có quota/TTL và quyền hạn chế.
6. **Shared integration/staging:** nhiều team sử dụng cùng environment; gần thực tế hơn ở một số phần nhưng khó cô lập.

Không có phương án nào tốt cho mọi test. **Unit tests** nên nhanh và không cần network khi có thể; **integration/contract tests** dùng service đủ trung thực; **E2E tests** dùng topology phù hợp để xác minh hành vi xuyên hệ thống.

### 4.3. Các tiêu chí lựa chọn

| Tiêu chí | Câu hỏi |
|---|---|
| **Behavior fidelity** | Test có cần đúng transaction, ordering, TTL, IAM hoặc failure semantics không? |
| **Setup latency** | Môi trường sẵn sàng trong bao lâu để developer bắt đầu sửa code? |
| **Isolation** | Hai developer có thể chạy cùng bộ test mà không giẫm dữ liệu không? |
| **Cost** | Engine/license/compute/storage và egress tốn bao nhiêu? |
| **Security** | Dataset, secrets, region và network có cho phép local không? |
| **Reliability** | Registry/sandbox/host outage có chặn cả team không? |
| **Offline support** | Developer có cần chạy thử khi mất mạng không? |
| **Observability** | Có thể xem logs, metrics, traces của dependency theo tenant không? |
| **Lifecycle** | Ai xóa resource sau khi workspace/PR hết thời gian sống? |

**Một dịch vụ thật không mặc định là lựa chọn tốt nhất cho unit tests.** Nếu phải chờ tạo cloud database mười phút để chạy kiểm thử nhỏ, nền tảng nên cung cấp fake/ephemeral local cho vòng lặp nhanh và giữ managed sandbox cho bài test cần độ trung thực cao.

## 5. Quy tắc địa chỉ: localhost không có cùng nghĩa ở mọi nơi

Kết nối sai địa chỉ là một trong những vấn đề phổ biến nhất khi chuyển từ máy host sang Dev Container hoặc remote workspace.

### 5.1. Bốn topology điển hình

| Ứng dụng chạy ở đâu | Database chạy ở đâu | Địa chỉ ứng dụng nên dùng |
|---|---|---|
| Process trên host laptop | PostgreSQL container có publish port tới loopback host | `127.0.0.1:<host-port>` |
| Container app trong cùng Compose network | Service `postgres` trong Compose | `postgres:5432` qua DNS nội bộ |
| Remote workspace Pod/VM | Database sandbox cùng network/region | DNS nội bộ được provisioning cấp, kèm TLS và IAM nếu cần |
| Local host hoặc Dev Container | Managed sandbox qua private endpoint | DNS/port do binding cấp và kết nối mạng được cho phép |

Đây là **ví dụ topology**, cần xác minh trong môi trường triển khai thật. `localhost` luôn quy chiếu tới namespace mạng nơi process đang chạy. Nó **không tự động có nghĩa “máy laptop của developer”** khi process nằm trong container hoặc remote workspace.

### 5.2. DNS, port mapping và port forwarding

- **Container-to-container** trên cùng Compose network: truy cập service name như `postgres`; thông thường không cần publish port để app container kết nối.
- **Host-to-container:** publish port chỉ tới `127.0.0.1` khi chỉ host cần truy cập, tránh phơi database ra toàn bộ mạng.
- **Remote IDE port forwarding:** đường tunnel thường đi qua gateway hoặc client; port URL và quyền truy cập phải được cấp theo identity, mặc định private.
- **Remote-to-managed sandbox:** dùng DNS/private network của vùng được phép; không tạo public endpoint chỉ vì kết nối khó.
- **Kubernetes:** service DNS có scope namespace/cluster; từ laptop không tự resolve như khi chạy trong cluster.

**Port forwarding không tương đương authorization.** Nếu cổng API/DB được forward, vẫn cần kiểm tra người được xem, token thời hạn ngắn và chính sách lưu lượng; đặc biệt cẩn thận với dữ liệu nhạy cảm.

### 5.3. Mạng đi được nhưng ứng dụng vẫn không hoạt động

Một kiểm tra TCP thành công chỉ chứng minh có thể thiết lập kết nối tới cổng, chưa xác minh:

1. Dịch vụ thực sự xử lý protocol mong muốn.
2. TLS/certificate và hostname verification hợp lệ.
3. Credential được chấp nhận.
4. User/role có quyền trên database/schema/queue.
5. Schema, migration, topic/bucket cần thiết tồn tại.
6. Test data đúng và dependency đủ mới/không stale.

Vì vậy `doctor` nên tách **DNS → TCP → TLS → AuthN → AuthZ → Capability → Data readiness** thay vì trả một dấu “Database reachable”.

## 6. Ví dụ phát triển local: PostgreSQL, Redis và message broker

Một mẫu cho dự án API có thể dùng **Docker Compose** để cấp các dịch vụ cần cho integration tests. Bản dưới đây là ví dụ **development-only**, không phải triển khai production.

### 6.1. Compose mẫu

~~~yaml
# compose.dev.yaml - ví dụ sandbox cục bộ
services:
  postgres:
    image: postgres:16.6
    environment:
      POSTGRES_DB: checkout_local
      POSTGRES_USER: checkout_dev
      POSTGRES_PASSWORD: local-example-only
    ports:
      - "127.0.0.1:55432:5432"
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U checkout_dev -d checkout_local"]
      interval: 5s
      timeout: 3s
      retries: 15
    volumes:
      - pg_dev_data:/var/lib/postgresql/data

  redis:
    image: redis:7.4
    ports:
      - "127.0.0.1:56379:6379"
    healthcheck:
      test: ["CMD", "redis-cli", "ping"]
      interval: 5s
      timeout: 3s
      retries: 10

  broker:
    image: rabbitmq:3.13-management
    environment:
      RABBITMQ_DEFAULT_USER: checkout_dev
      RABBITMQ_DEFAULT_PASS: local-example-only
    ports:
      - "127.0.0.1:55672:5672"
      - "127.0.0.1:55673:15672"
    healthcheck:
      test: ["CMD", "rabbitmq-diagnostics", "-q", "ping"]
      interval: 5s
      timeout: 3s
      retries: 20

volumes:
  pg_dev_data:
~~~

**Cần xác minh** image tag, policy registry, kiến trúc máy và các bản vá trước khi dùng trong dự án thật. Các credential `local-example-only` chỉ dùng cho **sandbox cá nhân trên máy phát triển**, không phù hợp với staging, production hoặc môi trường dùng chung. Không đưa dữ liệu thật hoặc bí mật nội bộ vào những container này.

Ví dụ publish cả giao diện quản trị broker lên loopback local để developer có thể quan sát; khi không cần, bỏ publish port `15672`. Redis trong ví dụ không cấu hình xác thực, vì vậy **chỉ nên dùng trong sandbox local được cô lập** và không được expose ra mạng; với remote/shared environment phải dùng network policy và cơ chế auth phù hợp.

### 6.2. Khởi động, kiểm tra và dừng

~~~bash
# Chạy từ thư mục repository có compose.dev.yaml
docker compose -f compose.dev.yaml up -d
docker compose -f compose.dev.yaml ps

# Xem logs phục vụ chẩn đoán (kiểm tra không chứa secret)
docker compose -f compose.dev.yaml logs --tail=50 postgres

# Khi kết thúc vòng làm việc
docker compose -f compose.dev.yaml down
~~~

Lệnh `down` thường không xóa named volume; `pg_dev_data` có thể vẫn giữ dữ liệu/schema từ phiên trước. Nếu muốn test từ trạng thái sạch, tạo lệnh **reset development-only** có xác nhận rõ nó xóa gì. Không dùng cờ xóa volume bừa bãi để “sửa lỗi môi trường” khi chưa biết volume có dữ liệu quan trọng không.

### 6.3. Cấu hình ứng dụng chạy trực tiếp trên laptop

Một file `.env.example` có thể chỉ khai báo biến và các giá trị local không nhạy cảm:

~~~dotenv
APP_PORT=3000
DATABASE_HOST=127.0.0.1
DATABASE_PORT=55432
DATABASE_NAME=checkout_local
DATABASE_USER=checkout_dev
DATABASE_PASSWORD=SET_LOCAL_ONLY
REDIS_HOST=127.0.0.1
REDIS_PORT=56379
BROKER_HOST=127.0.0.1
BROKER_PORT=55672
BROKER_USERNAME=checkout_dev
BROKER_PASSWORD=SET_LOCAL_ONLY
LOG_LEVEL=debug
~~~

Các biến này minh họa **hợp đồng cấu hình**. App thực tế phải có code đọc, kiểm tra kiểu dữ liệu và tạo client kết nối, chứ Compose không tự gắn config vào mọi ứng dụng. Không commit `.env` chứa secret thật. File `.env.example` chỉ nêu những key bắt buộc và cách cấp giá trị development an toàn.

### 6.4. Nếu ứng dụng chạy trong container khác thì sao?

Trong cùng Compose network, ứng dụng thường dùng:

~~~text
DATABASE_HOST=postgres
DATABASE_PORT=5432
REDIS_HOST=redis
REDIS_PORT=6379
BROKER_HOST=broker
BROKER_PORT=5672
~~~

Địa chỉ `127.0.0.1:55432` từ ví dụ host **không dùng được theo cùng nghĩa** bên trong app container. Một Dev Container có thể kết nối tới các service Compose qua service name nếu nó nằm trong network phù hợp; nếu chạy ngoài network, cần cấu hình mạng/địa chỉ riêng.

Không nên copy `host.docker.internal` như một giải pháp phổ quát cho mọi OS, Docker engine hoặc remote workspace. Đây là cơ chế có hỗ trợ tùy môi trường, phải kiểm tra đường triển khai được công bố.

### 6.5. Compose healthcheck và hạn chế

Healthcheck `pg_isready` có thể xác nhận server PostgreSQL chấp nhận kết nối, **chưa khẳng định schema đã chạy migration và account ứng dụng có quyền query đúng**. Redis `PING` không kiểm tra TTL/key prefix hoặc chính sách namespace. Broker `ping` không chứng minh exchange, binding và consumer đã được khai báo.

Để đạt READY cho project, cần thêm **application-level checks**: kết nối bằng credential thật của sandbox, kiểm tra migration version, chạy query vô hại, kiểm tra queue/bucket cần thiết và dùng fixture kiểm thử.

## 7. Kết nối ứng dụng qua cấu hình và kiểm tra hợp đồng

Một ứng dụng nên có **một lớp cấu hình rõ ràng**, không để mỗi module tự ghép hostname hoặc đọc secret theo cách khác nhau. Với project TypeScript, ví dụ pseudocode:

~~~typescript
// Minh họa: lớp cấu hình cần được kiểm tra trước khi khởi tạo clients.
// Không phải ứng dụng có thể chạy độc lập nếu thiếu package/framework.
type DevBindingConfig = {
  dbHost: string;
  dbPort: number;
  dbName: string;
  dbUser: string;
  dbPassword: string;
  redisHost: string;
  redisPort: number;
  brokerHost: string;
  brokerPort: number;
};

function requiredEnv(name: string): string {
  const value = process.env[name];
  if (!value) throw new Error("Missing required configuration: " + name);
  return value;
}

function parsePort(name: string): number {
  const value = Number(requiredEnv(name));
  if (!Number.isInteger(value) || value < 1 || value > 65535) {
    throw new Error("Invalid port configuration: " + name);
  }
  return value;
}

function loadConfig(): DevBindingConfig {
  return {
    dbHost: requiredEnv("DATABASE_HOST"),
    dbPort: parsePort("DATABASE_PORT"),
    dbName: requiredEnv("DATABASE_NAME"),
    dbUser: requiredEnv("DATABASE_USER"),
    dbPassword: requiredEnv("DATABASE_PASSWORD"),
    redisHost: requiredEnv("REDIS_HOST"),
    redisPort: parsePort("REDIS_PORT"),
    brokerHost: requiredEnv("BROKER_HOST"),
    brokerPort: parsePort("BROKER_PORT")
  };
}
~~~

Điều quan trọng:

- Fail sớm với thông báo **tên biến sai hoặc thiếu**, không in giá trị secret.
- Phân biệt cấu hình local, remote và CI qua **binding được inject**; code ứng dụng không hardcode environment.
- Dùng client libraries với **timeout, connection pooling, TLS, retry phù hợp** và đóng kết nối khi shutdown.
- Không chuyển secret thành URL rồi ghi nguyên URL vào logs hoặc exception.
- Với deployment production, sử dụng credential/workload identity và chính sách khác, không tự tái sử dụng các biến local-only.

### 7.1. Connection string cần được xử lý như dữ liệu nhạy cảm

Một `DATABASE_URL` có thể chứa username và password trong chuỗi, rất dễ bị log khi ứng dụng ném lỗi. Hệ thống debug nên in **host đã được phép hiển thị, database name/schema, protocol, trạng thái kết nối và error code** sau khi đã redact credential; không ghi toàn bộ secret-bearing URL.

Khi có TLS, cần xác minh certificate chain/hostname theo chính sách. Không nên khắc phục lỗi bằng cách tắt kiểm tra certificate một cách mặc định, đặc biệt với sandbox cloud hoặc remote workspace.

### 7.2. Một contract môi trường cho nhiều topology

| Nội dung ứng dụng cần | Local host | App trong Compose | Remote workspace |
|---|---|---|---|
| Database endpoint | `127.0.0.1:55432` | `postgres:5432` | DNS nội bộ do binding cấp |
| Queue endpoint | `127.0.0.1:55672` | `broker:5672` | Queue sandbox/namespace cụ thể |
| Credential | Local-only | Local-only | Credential ngắn hạn từ broker |
| TLS | Tùy sandbox local cô lập | Tùy topology thử nghiệm | Theo policy của remote/managed service |
| Data ownership | Developer local | Compose project volume | Workspace/team sandbox ID |
| Cleanup | Script local có xác nhận | Compose/volume policy | Self-service operation/TTL |

Các ví dụ endpoint chỉ áp dụng **cho cấu hình minh họa ở mục trước**; tuyệt đối không coi chúng là địa chỉ sẵn có trong một hệ thống bất kỳ. Contract thực tế phải lấy từ profile và response provisioning.

## 8. Cấp phụ thuộc bằng self-service API thay vì gửi thông tin thủ công

Khi phụ thuộc không thể chạy local hoặc cần một managed engine có quyền riêng, IDP có thể cung cấp **dịch vụ cấp sandbox**.

### 8.1. Hành trình đề xuất

1. Developer mở Component trong service catalog hoặc tạo project qua template.
2. IDP đọc **dependency requirements**, project type, owner, profile và data classification.
3. Developer chọn `postgres-dev`, `queue-dev` hoặc `object-storage-dev`, scope per-user/per-workspace/team, thời hạn và resource class.
4. Backend kiểm tra **identity, quyền, policy, quota và region**; không tin metadata từ client một cách mặc định.
5. Provisioning workflow tạo resource theo IaC/operator/API của provider, cấp principal/role hạn chế.
6. Network policy và DNS/binding được tạo; secret broker phát credential theo thời hạn hoặc cho workload identity.
7. Workflow kiểm tra connectivity, authentication, schema/quyền và trả trạng thái READY cùng thông tin binding được phép công bố.
8. Developer chạy setup/migration/fixtures và test; resource có TTL, audit, chi phí và cleanup rõ.

Một nút “Create database” trong portal không được tự cấp quyền production rộng cho người dùng. Phần cấp tài nguyên và quyền nằm ở **backend có policy**, không ở browser hay metadata catalog.

### 8.2. HTTP API minh họa yêu cầu sandbox

Đây là **API giả định do tổ chức tự thiết kế**, không phải endpoint chuẩn của Backstage hoặc nhà cung cấp cloud:

~~~http
POST /platform/v1/development-bindings
Authorization: Bearer <short-lived-user-token>
Idempotency-Key: create-checkout-postgres-dev-unique
Content-Type: application/json

{
  "consumer": {
    "catalogRef": "component:default/checkout-api",
    "workspaceId": "workspace-174"
  },
  "dependency": {
    "kind": "postgresql",
    "profile": "postgres-dev-small",
    "majorVersionPolicy": "organization-approved"
  },
  "scope": "per-workspace",
  "region": "approved-dev-region-a",
  "requestedTtlHours": 24,
  "purpose": "integration-testing"
}
~~~

**Yêu cầu trả về `202 Accepted`** có thể chỉ báo thao tác đã được chấp nhận, chưa chứng minh database sẵn sàng:

~~~json
{
  "operationId": "sandbox-op-402",
  "bindingId": "binding-checkout-postgres-174",
  "state": "PROVISIONING",
  "statusUrl": "/platform/v1/development-bindings/binding-checkout-postgres-174"
}
~~~

Backend phải dùng `Idempotency-Key` cùng identity/parameters để xử lý request retry, tránh tạo nhiều resource ngoài ý muốn khi mạng bị gián đoạn. Cần **operation ID, checkpoint, kết quả từng bước và cơ chế reconcile**; chỉ ghi SUCCESS sau khi binding đạt điều kiện acceptance được công bố.

### 8.3. Mô hình binding khi đã sẵn sàng

~~~json
{
  "bindingId": "binding-checkout-postgres-174",
  "consumerRef": "component:default/checkout-api",
  "workspaceId": "workspace-174",
  "resourceId": "sandbox-db-273",
  "kind": "postgresql",
  "state": "READY",
  "network": {
    "endpoint": "checkout-db.dev.internal.example",
    "port": 5432,
    "tlsRequired": true
  },
  "dataScope": {
    "databaseName": "checkout_ws174",
    "tenant": "workspace-174"
  },
  "credential": {
    "delivery": "workload-identity-or-secret-broker",
    "secretRef": "secret-broker-reference-only"
  },
  "expiresAt": "2026-12-02T08:00:00Z",
  "lastValidatedAt": "2026-12-01T08:03:00Z",
  "source": "platform-dev-sandbox-provisioner"
}
~~~

Đây là **hợp đồng JSON minh họa**; `secretRef` chỉ là tham chiếu tượng trưng, không phải secret dùng được. Dữ liệu trả về phải được lọc theo quyền của caller. `READY` có thể có hạn độ mới: nếu connector không còn xác minh được endpoint, portal phải hiển thị trạng thái stale/unknown thay vì bảo đảm kết nối đang hoạt động.

### 8.4. Điểm cần chính xác về quyền

- `catalogRef` nói service logic nào cần phụ thuộc, **không cấp quyền**.
- `workspaceId` xác định consumer và lifecycle, không tự chứng minh user được vào resource.
- `resourceId` dùng để theo dõi/quản trị, khác với hostname có thể đổi.
- `secretRef` trỏ tới cơ chế giao credential có ACL, không truyền credential dạng plaintext trong catalog.
- `expiresAt` là hạn thuê hoặc thời điểm cần quyết định gia hạn; không đồng nghĩa xóa dữ liệu tức thời khi có legal hold/retention.
- `state: READY` có thể chỉ chứng minh provision/binding, còn **schema readiness cho application** cần migration hoặc kiểm tra riêng.

## 9. Các mô hình cô lập dữ liệu và tài nguyên

Một sai lầm thường thấy là dùng **một database, một bucket và một queue chung** cho mọi developer mà không có ranh giới dữ liệu.

| Mô hình | Ưu điểm | Hạn chế | Khi nào phù hợp |
|---|---|---|---|
| **Per-developer instance** | Cô lập rõ, dễ reset | Chi phí, nhiều instance, khởi tạo | DB nhỏ, test cần thay schema |
| **Per-workspace instance** | Lifecycle gắn workspace, cleanup dễ theo ID | Không linh hoạt khi đổi workspace; dữ liệu cần giữ riêng | Remote development |
| **Shared engine, per-user database/schema** | Tiết kiệm compute, có ranh giới logic | IAM, quota, backup, noisy neighbor | DB engine quản lý chung và test không phá cấp engine |
| **Shared broker, per-user queue/vhost/topic prefix** | Tiết kiệm tài nguyên | Không cô lập hoàn toàn capacity/metadata | Messaging sandbox có policy rõ |
| **Shared object store, per-tenant bucket/prefix** | Dễ quản trị và audit | Policy prefix/bucket dễ cấu hình sai | Dữ liệu synthetic, IAM riêng |
| **Fully shared staging resource** | Hữu ích khi thử tích hợp nhiều service | Dễ nhiễm dữ liệu, không ổn định, tranh chấp | E2E có lịch/tenant được kiểm soát |

Không nên coi **schema name/prefix** là cơ chế bảo mật đủ nếu database user hoặc object storage IAM vẫn có quyền truy cập toàn bộ dữ liệu. Isolation phải xét **quyền thật, network, quota và behavior** của engine.

### 9.1. Tránh collision trên cache và queue

Với cache chia sẻ, nếu chỉ dùng key `session:123`, hai developer hoặc hai môi trường có thể ghi đè nhau. Có thể dùng key prefix theo scope:

~~~text
dev:workspace-174:checkout-api:session:123
dev:workspace-175:checkout-api:session:123
~~~

Nhưng key prefix là **quy ước tổ chức**, không phải ranh giới security độc lập. Cần TLS/auth, ACL và quota phù hợp. Với queue, dùng tên/vhost/topic được provision và ghi rõ lifecycle để consumer không nhận message của developer khác.

### 9.2. Managed sandbox và dữ liệu

- Dùng **synthetic fixtures** hoặc dữ liệu đã được cho phép, không sao chép dữ liệu khách hàng thực về workspace.
- Ghi rõ retention của sandbox và snapshot/backup; một database test có thể có dữ liệu cần giữ cho debugging nhưng không phải mọi instance được backup.
- Với data residency, cấp resource trong vùng được phê duyệt, kiểm tra replica, backup và egress.
- Khi xóa, đối chiếu volume, secret, IAM role, bucket, queue và network endpoint theo resource ID; không xóa tài nguyên chỉ bằng tên prefix mơ hồ.
- Khi cần database persistent dài hơn workspace, tách **ownership/TTL** của database khỏi workspace và công bố hệ quả của việc giữ dữ liệu.

## 10. Migrations, fixtures và chuẩn bị trạng thái cho test

**Một database container Healthy chưa chứng minh môi trường checkout-api sẵn sàng**: có thể schema cũ, migration chưa chạy, role không có quyền hoặc fixture thiếu.

### 10.1. Một thứ tự khởi tạo có kiểm chứng

~~~text
1. Xác minh binding/resource ID và quyền network
2. Chờ database sẵn sàng theo protocol
3. Kiểm tra credential và quyền tối thiểu
4. Kiểm tra schema/version hiện tại
5. Áp migrations có lịch sử và cơ chế lock
6. Tạo/seed synthetic fixture theo version
7. Khởi tạo cache keys/topic/exchange/bucket test nếu cần
8. Chạy application-level smoke tests
9. Chỉ báo môi trường READY cho mục tiêu integration
~~~

Các bước phải có **lệnh và owner rõ ràng**, ví dụ `dev db migrate`, `dev fixtures seed`, `dev doctor`. Đây là CLI đề xuất cho IDP; không phải lệnh mặc định của Docker Compose hay mọi project.

### 10.2. Schema drift và trạng thái có từ lần chạy trước

Hai môi trường cùng PostgreSQL version vẫn có thể khác schema nếu một database có migration thiếu hoặc chứa state cũ. Kiểm soát qua:

- Migration được version-control, có migration history table và kiểm tra version.
- Môi trường test từ empty database hoặc schema cô lập được tạo lại theo policy.
- Fixture có định danh ổn định, không phụ thuộc dữ liệu thật hoặc dữ liệu ngẫu nhiên không thể tái hiện.
- Có lệnh reset **scope dev-only** rõ dữ liệu bị xóa, yêu cầu xác nhận nếu mất state.
- CI tạo database mới hoặc namespace test riêng, dọn sau test.
- Cảnh báo khi database version/extension không tương thích với ứng dụng.

**Không tự chạy migration production từ một lệnh setup local.** Nếu developer cần thử migration trên managed sandbox, dùng principal và database ID được xác minh riêng; đối với môi trường chung, schema changes phải đi qua quy trình phù hợp.

### 10.3. Fixtures và tính nhất quán

Một fixture tốt nên:

1. Có source version, dữ liệu tổng hợp và mục đích test rõ.
2. Không chứa PII hoặc secret.
3. Tạo cùng trạng thái logic từ database rỗng khi chạy ở cùng revision.
4. Có thể seed idempotent hoặc reset theo quy trình có kiểm soát.
5. Có trường hợp edge cases mà unit tests cần: bản ghi hết hạn, giao dịch lỗi, khóa thiếu, retries.
6. Không dùng thời gian hiện hành hoặc random không kiểm soát làm giả định quan trọng; khi cần thì inject clock hoặc ghi seed.

Ví dụ pseudocode:

~~~text
Given: sandbox-db-273 được provision và rỗng
When:
  apply migration set checkout@commit-abc123
  seed fixture version checkout-fixture-v4
  run checkout integration tests
Then:
  schema_version hợp lệ
  test orders có ID cố định và trạng thái expected
  không gọi payment API thật
  cleanup chỉ tác động sandbox-db-273
~~~

## 11. Retry, readiness và hành vi khi dependency gặp lỗi

### 11.1. Lỗi đến từ nhiều tầng

Một chuỗi kết nối thất bại có thể do:

| Tầng | Tín hiệu | Cách kiểm tra |
|---|---|---|
| **DNS** | Không resolve được hostname | Kiểm tra scope mạng và DNS của app |
| **Routing/firewall** | Timeout hoặc không có route | Network policy, private network, VPN |
| **Port/process** | Connection refused | Port đúng, process/healthcheck |
| **TLS** | Certificate/hostname verification fail | CA chain, server name, TLS policy |
| **Authentication** | Credential invalid/expired | Secret broker, principal, rotation |
| **Authorization** | Permission denied | DB role, queue ACL, bucket IAM |
| **Schema/capability** | Table/topic/bucket không tồn tại | Migration, initializer, environment |
| **Data/business behavior** | Query sai, message format mismatch | Fixture, contract test, logs/traces |
| **Resource pressure** | Rate limited/too many connections | Pool limits, quotas, capacity |

Các lỗi này cần **hướng khắc phục khác nhau**. “Tắt TLS để kiểm tra”, “xin token admin production” hoặc “mở public DB” không phải cách sửa hợp lý cho một sandbox có thiết kế bảo mật.

### 11.2. Startup order không đủ

Một thuộc tính như Compose `depends_on` giúp điều phối startup, đặc biệt khi kết hợp health conditions, nhưng **không bảo đảm dịch vụ luôn sẵn sàng trong suốt thời gian test**. Database có thể restart, broker có thể mất kết nối, credential có thể hết hạn.

Ứng dụng cần thiết kế:

- **Connection timeout** và error messages rõ.
- **Retry có giới hạn** cho lỗi tạm thời, theo backoff + jitter.
- **Không retry vô điều kiện** các lỗi validation/authz hoặc thao tác có side effect không idempotent.
- **Circuit breaker/bulkhead** cho đường gọi ngoại vi nếu phù hợp kiến trúc.
- **Health/readiness** phân biệt app đang chạy và app có thể xử lý một tác vụ đã định nghĩa.
- **Graceful shutdown** để đóng connection pool, flush tác vụ và tránh làm hỏng dữ liệu test.

### 11.3. Pseudocode retry có backoff

~~~python
import random
import time

def connect_with_retry(connect_once, max_attempts=5):
    for attempt in range(1, max_attempts + 1):
        try:
            return connect_once()
        except TransientConnectionError:
            if attempt == max_attempts:
                raise
            # Thời gian minh họa; cần điều chỉnh theo profile/test.
            backoff = min(2 ** (attempt - 1), 8)
            jitter = random.uniform(0, 0.25)
            time.sleep(backoff + jitter)
~~~

Pseudocode giả định `TransientConnectionError` và `connect_once` do ứng dụng cung cấp, **không phải đoạn có thể chạy độc lập**. Cần phân loại rõ lỗi tạm thời; không retry lỗi quyền, sai schema hay query nguy hiểm. Với một test có deadline, nên giới hạn tổng thời gian chờ, không tạo vòng lặp làm treo CI.

### 11.4. Đọciness và liveness của môi trường

- **Liveness:** process có còn hoạt động hay không; không nên phụ thuộc quá nhiều vào external services để tránh restart liên tục khi DB bị lỗi.
- **Readiness:** app đủ điều kiện nhận request/test theo mục tiêu; có thể cần kết nối một số dependency bắt buộc.
- **Dependency readiness:** DB/broker/cache chấp nhận thao tác phù hợp.
- **Environment readiness:** source, toolchain, dependencies, network, credentials, schema và fixture đủ để hoàn thành workflow development đã hứa.

Một môi trường có `postgres: healthy` nhưng `migration missing` vẫn không thể báo **integration-ready**.

## 12. Queue, stream và object storage cần test đúng ngữ nghĩa

### 12.1. Message broker không chỉ là host và port

Những thuộc tính quan trọng khi test consumer:

- Exchange/topic/queue name, vhost/namespace và quyền publish/consume.
- Delivery semantics: at-most-once, at-least-once hoặc cơ chế do provider định nghĩa.
- Consumer group, partition/ordering nếu dùng stream.
- Ack, retry, visibility timeout, dead-letter queue và poison message.
- Message schema/version, correlation ID, TTL và retention.
- Kiểm thử **idempotent consumer** khi nhận message trùng; tránh gửi email/thanh toán thật.

Trong nhiều hệ thống, **giao message thành công vào broker không đồng nghĩa consumer đã xử lý thành công**. Developer cần logs/metrics hoặc một test harness để quan sát message end-to-end.

### 12.2. Ví dụ tên queue theo workspace

~~~text
Environment: dev
Workspace ID: workspace-174
Component: checkout-api

Queue name: dev.workspace-174.checkout-events
DLQ name:   dev.workspace-174.checkout-events.dlq
~~~

Đây là **quy ước minh họa**; một số broker có giới hạn độ dài/ký tự hoặc namespace riêng. Hệ thống cấp queue cần ghi lại resource ID và quyền, không dựa vào quy tắc tên như biện pháp bảo mật duy nhất.

### 12.3. Object storage local và managed

Một số bài test upload có thể dùng object-store emulator hoặc fake. Nhưng các hành vi sau có thể khác hệ thống quản lý thật:

- Chính sách IAM/bucket/prefix và encryption.
- Pre-signed URL, CORS, expiry và clock skew.
- Multipart upload, versioning, lifecycle/retention.
- Event notification, replication và regional consistency.
- Error codes, throttling và quota.

Vì vậy có thể test **logic xử lý object** ở local, rồi chạy một tập **contract/integration tests** trên managed sandbox đúng engine và quyền. Không kiểm thử bằng bucket production nếu không có lý do được phê duyệt và biện pháp bảo vệ cần thiết.

### 12.4. Dùng API mock sao cho không tạo cảm giác tương thích giả

Với payment/pricing API:

1. Định nghĩa contract từ OpenAPI/AsyncAPI/protobuf hoặc schema được quản lý.
2. Mock những response và error paths quan trọng: timeout, 4xx/5xx, retry, idempotency.
3. Test consumer contract và kiểm tra tính tương thích với provider.
4. Trong sandbox, dùng credentials môi trường thử nghiệm để xác minh behavior thật theo policy.
5. Không tự gửi giao dịch hoặc thông báo khách hàng thật từ local/remote workspace.

Một mock trả `200 OK` cho mọi request có thể khiến developer tin integration đúng trong khi hợp đồng thực đã thay đổi.

## 13. Kết nối identity provider và cấu hình xác thực an toàn

Auth là một loại phụ thuộc đặc biệt: **hành vi sai có thể khiến test đi qua nhưng production không an toàn**.

### 13.1. Ba chế độ kiểm thử

| Chế độ | Hình thức | Dùng để kiểm chứng |
|---|---|---|
| **Unit auth tests** | Fake principal/JWT verifier hoặc dependency injection được cô lập | Logic quyền trong process, không cần network |
| **Integration auth** | Test OIDC issuer/realm có JWKS và claims đã xác định | Token validation, issuer/audience, role mapping |
| **E2E sandbox** | IdP test tenant với user/group giả định | Redirect/login flow, session, SSO policy trong phạm vi thử nghiệm |

Không dùng “disable auth khi chạy dev” như lộ trình duy nhất, vì nó bỏ qua các điều kiện quan trọng như audience, scope, expiry và role mapping. Có thể cho phép mock xác thực trong unit test nhưng cần kiểm tra **fail-closed** ở môi trường thực thi có network theo chính sách.

### 13.2. Những dữ liệu có thể cấu hình

~~~yaml
# Chỉ là cấu hình minh họa cho test OIDC, không phải schema chuẩn.
authTestProfile:
  mode: test-issuer
  expectedIssuer: https://auth-test.example.org/realms/checkout
  expectedAudience: checkout-api-dev
  requiredScopes:
    - checkout:read
    - checkout:write
  tokenValidation:
    verifySignature: true
    verifyExpiry: true
    verifyAudience: true
  principals:
    - fixtureUser: buyer-example
      permissions: [checkout:read]
    - fixtureUser: checkout-developer
      permissions: [checkout:read, checkout:write]
~~~

Đây **không phải một cấu hình tự hoạt động trong mọi OIDC library**. Cần tích hợp issuer/JWKS test thật, kiểm thử claims và quyền. Token/secret không lưu trong đoạn YAML này. Khi sử dụng remote workspace, test issuer chỉ được truy cập qua network và ACL phù hợp với tenant dữ liệu test.

### 13.3. Phân biệt ba nhóm quyền

- **Quyền của developer:** được tạo workspace, xem repo, cấp sandbox.
- **Quyền của app chạy trong workspace:** được query database/queue hoặc gọi API sandbox dưới principal phù hợp.
- **Quyền production:** độc lập, do CI/CD/GitOps/IAM kiểm tra theo policy; không được ngầm cấp vì developer có quyền làm việc trên source.

Nguyên tắc này cũng áp dụng cho Git, registry, observability và feature flag service.

## 14. Observability giúp developer nhìn thấy phụ thuộc nào đang gặp lỗi

Không nên yêu cầu developer chỉ nhìn vào log ứng dụng rồi đoán database, queue hay API nào bị lỗi. **Phụ thuộc phát triển** cũng cần quan sát tối thiểu, nhưng không cần sao chép toàn bộ hệ thống production.

### 14.1. Tín hiệu cho mỗi dependency

| Tín hiệu | Ví dụ | Câu hỏi trả lời |
|---|---|---|
| **Connectivity** | DNS lookup, TCP connect, TLS handshake | Có thể đến endpoint không? |
| **Authentication/authorization** | Kết quả kết nối/query với principal dev | Credential/permission có dùng được? |
| **Readiness** | DB query, queue declare, object HEAD/LIST theo quyền | Dịch vụ có đủ cho bài test? |
| **Latency/errors** | Thời gian query, timeout, retry, HTTP status | Dependency chậm hay app xử lý sai? |
| **Resource pressure** | Connection pool, memory, quota, disk | Có bị nghẽn vì giới hạn sandbox không? |
| **Lifecycle** | Lease expiry, restart, pending delete | Resource còn tồn tại và hợp lệ không? |
| **Data version** | Schema revision, fixture version, topic schema | Dữ liệu thử nghiệm có đúng không? |
| **Trace correlation** | Trace ID, service/workspace ID được phép | Request đi qua những thành phần nào? |

Khi hiển thị logs/traces, phải áp **redaction và data classification**. Token, database password, signed URL, dữ liệu cá nhân và request body chứa dữ liệu nhạy cảm không nên được ghi chỉ để debug.

### 14.2. Quy ước correlation

Với một request chạy trong workspace `workspace-174`, có thể gắn metadata phù hợp vào telemetry:

~~~text
environment       = dev
component_ref     = component:default/checkout-api
workspace_id      = workspace-174
sandbox_binding   = binding-checkout-postgres-174
trace_id          = <generated-trace-id>
schema_revision   = checkout-migration-014
~~~

Không dùng raw access token hoặc email cá nhân làm correlation key. Các field này cần được phân quyền, kiểm soát cardinality và retention; giá trị `workspace_id` có thể đủ để trace trong hệ thống được cho phép mà không cần đưa tên developer vào log.

### 14.3. Định nghĩa health đủ hẹp

Một bảng trong portal có thể hiển thị:

| Dependency | Connectivity | Capability check | Freshness | Hành động |
|---|---|---|---|---|
| PostgreSQL sandbox | PASS | Schema cần migration | 2 phút trước | Chạy migration dev |
| Redis local | PASS | Cache PING thành công | 30 giây trước | Xem Redis logs |
| Broker sandbox | PASS | Consumer queue chưa có | 1 phút trước | Initialize broker topology |
| Pricing API mock | PASS | Contract version cũ | 5 phút trước | Cập nhật mock contract |
| OIDC test issuer | UNKNOWN | Không kiểm tra được JWT | Dữ liệu cũ | Kiểm tra IdP/gateway |

**Các dữ liệu trên chỉ minh họa**, không phải trạng thái runtime thực tế. Một dấu PASS có timestamp không bảo đảm service sẽ tiếp tục khỏe; một connector không thể kiểm tra phải hiện **Unknown/Stale**, không được tự gán healthy hoặc unhealthy nếu không có chứng cứ.

## 15. Kết nối qua local, Dev Container, remote workspace và CI

### 15.1. Cùng một ứng dụng, nhiều môi trường mạng

Một project phải phân biệt:

| Execution mode | Cơ chế cấp phụ thuộc | Phương thức kết nối | Ai chịu trách nhiệm cleanup |
|---|---|---|---|
| **Local host** | Compose hoặc emulator | Loopback host hoặc DNS sandbox | Developer + script local |
| **Local Dev Container** | Compose cùng network hoặc sandbox | Service DNS, network routing, credential dev | Dev Container/Compose scripts |
| **Remote workspace** | Sandbox provisioner, managed engine hoặc sidecars | Private network/DNS, identity theo workspace | Workspace platform + resource owner |
| **CI unit test** | Mock/fake trong process | In-process, không cần external service | Test runner |
| **CI integration test** | Ephemeral DB/queue/container | Isolated CI network, secret test scope | CI job cuối cùng/garbage collector |
| **PR preview** | Ephemeral services theo PR | Endpoint có authentication và TTL | Preview environment controller |
| **Shared staging** | Dịch vụ quản lý có quy trình | IAM/network và service discovery theo staging | SRE/platform owner |

**Không dùng lại tài khoản production trong CI hoặc local chỉ vì cùng source code.** Environment parity cần tập trung vào behavior, phiên bản và contract, trong khi quyền và dữ liệu phải được tách theo môi trường.

### 15.2. Phụ thuộc của local không thể tự truy cập từ remote

Một PostgreSQL đang chạy ở `127.0.0.1:55432` trên laptop **không xuất hiện** dưới cùng địa chỉ trong remote workspace. Nếu cần debug cùng trạng thái:

- Xuất dữ liệu tổng hợp được phép hoặc tạo fixture tương đương trên remote sandbox.
- Dùng provisioning API cấp database trong region đúng policy.
- Không mở database local ra Internet qua tunnel công khai thiếu kiểm soát.
- Nếu tổ chức hỗ trợ tunnel được quản trị, xác minh identity, TLS, scope, expiration và dữ liệu được phép truyền.

Ngược lại, một sandbox chỉ có private DNS trong cluster remote có thể không truy cập được từ máy local. IDP phải công bố những **topology được hỗ trợ**, không hứa rằng binding nào cũng hoạt động từ mọi nơi.

### 15.3. CI không nên phụ thuộc dữ liệu sandbox cá nhân

Một pipeline ổn định cần:

1. Dùng source revision, toolchain/profile và dependency lock đã định nghĩa.
2. Tạo dependency resources **cô lập theo job hoặc test run** khi có thể.
3. Chạy migration/fixtures và test suite từ trạng thái xác định.
4. Giới hạn network và credential theo scope test.
5. Dọn resource sau thành công và thất bại, có reconciliation nếu cleanup không hoàn tất.
6. Lưu test artifacts cần thiết với retention và quyền phù hợp, không giữ secret/data test dài hạn vô ích.

Nếu CI phải dùng shared integration service, cần tenant/namespace và kiểm tra collision; không dựa vào dữ liệu của developer khác để bảo đảm test xanh.

## 16. Vòng đời sandbox, TTL, quota và xử lý xóa

Một sandbox có thể được cấp nhanh nhưng tạo ra **nợ tài nguyên** nếu không có owner, hạn sử dụng và cleanup.

### 16.1. Mô hình vòng đời đề xuất

~~~mermaid
stateDiagram-v2
    [*] --> Requested
    Requested --> Validating
    Validating --> Rejected: Thiếu quyền/policy/quota
    Validating --> Provisioning: Đủ điều kiện
    Provisioning --> Configuring: Instance đã cấp
    Configuring --> Verifying: Network/credential/binding
    Verifying --> Ready: Capability checks đạt
    Verifying --> NeedsAction: Thiếu schema/fixture
    NeedsAction --> Verifying: Developer hoặc workflow sửa
    Ready --> Expiring: Sắp hết lease
    Expiring --> Ready: Gia hạn theo policy
    Ready --> Deleting: Hết hạn hoặc yêu cầu thu hồi
    Expiring --> Deleting: Không được gia hạn
    Deleting --> Deleted: Cleanup xác minh
    Provisioning --> Failed: Hạ tầng lỗi
    Failed --> Provisioning: Retry có kiểm soát
    Deleted --> [*]
    Rejected --> [*]
~~~

Sơ đồ là **state machine tham khảo của IDP**, không phải enum mặc định của Backstage, Docker Compose hay cloud provider. Có thể cần thêm `WAITING_FOR_CAPACITY`, `DEGRADED`, `AUTH_FAILED`, `DELETE_FAILED`, `RETAINED_BY_POLICY` tùy hệ thống.

### 16.2. Các trạng thái phải có ý nghĩa

- **PROVISIONING:** yêu cầu được chấp thuận nhưng instance hoặc binding chưa thể dùng.
- **CONFIGURING:** đang cài network, quyền, schema hoặc credential.
- **READY:** đáp ứng **capability checks được định nghĩa**, có thể có tầng app-ready riêng.
- **NEEDS_ACTION:** có vấn đề developer có thể sửa như migration chưa áp hoặc quota đã dùng hết.
- **DEGRADED/STALE:** nguồn mất kết nối hoặc dữ liệu trạng thái quá hạn.
- **EXPIRING:** gần hết lease, có hành động gia hạn/di chuyển dữ liệu nếu được phép.
- **DELETING:** tác vụ cleanup đang diễn ra, chưa tuyên bố xóa hoàn tất.
- **DELETED:** resource được thu hồi theo chính sách và phần retention hợp lệ được ghi nhận.

Không trả `READY` ngay khi API cloud báo “resource created” nếu DNS, quyền và schema chưa kiểm tra. Tương tự, không trả `DELETED` khi còn volume, network policy hoặc credential chưa được xử lý theo workflow.

### 16.3. TTL và workspace lifecycle không hoàn toàn trùng nhau

Một database sandbox có thể cần giữ qua nhiều lần rebuild workspace. Ngược lại, một database test từ CI chỉ sống trong vài phút. Phải xác định:

- **Binding scope:** per-job, per-workspace, per-user, per-team hay per-project.
- **Lease:** giờ/ngày, ai có quyền gia hạn, giới hạn tối đa.
- **Retention:** dữ liệu nào cần giữ vì policy, đâu là cache hoặc fixture có thể tái tạo.
- **Quyền xử lý khi delete:** ai có thể thu hồi và có cần xác nhận hay không.
- **Chi phí và quota:** sử dụng/không sử dụng có tính phí như thế nào.
- **Tương quan owner:** khi workspace bị xóa, resource nào được giữ và resource nào cần dọn.

**Xóa workspace không đồng nghĩa tự xóa database** trừ khi hợp đồng lifecycle nêu rõ. **Xóa binding trong catalog không nhất thiết deprovision instance**; việc dọn tài nguyên thật thuộc hệ thống provisioning có thẩm quyền.

### 16.4. Cleanup và reconciliation

Một runbook cleanup an toàn:

1. Tra cứu binding ID → resource ID → external provider ID → owner/scope.
2. Kiểm tra TTL, lease, retention và có yêu cầu legal hold hoặc bảo toàn dữ liệu không.
3. Xác minh không có workspace/CI job khác còn được phép dùng resource.
4. Thu hồi credential và network access theo kế hoạch.
5. Xóa/retain dữ liệu theo policy, có audit.
6. Deprovision instance và những resource phụ thuộc đúng identity.
7. Kiểm tra provider thực tế không còn tài nguyên mồ côi ngoài phạm vi giữ hợp lệ.
8. Cập nhật trạng thái operation, cost attribution và alert nếu cleanup chưa hoàn tất.

Không xóa tài nguyên chỉ vì hostname có tiền tố `dev-`: tên có thể va chạm và không chứng minh ownership. Dùng resource ID và provider ID được xác minh.

## 17. Các guardrail bắt buộc khi kết nối phụ thuộc

| Rủi ro | Guardrail |
|---|---|
| Dev dùng nhầm production endpoint | Environment classification, deny-by-default, allowlist resource theo profile |
| Credential hardcode trong repo | Secret scanner, broker, short-lived token, rotate/revoke |
| Sandbox có quyền admin không cần thiết | IAM/database role tối thiểu, phân biệt test read/write và provisioning admin |
| DB/queue expose ra mạng | Private by default, port bind loopback, network policy, TLS theo context |
| Dữ liệu cá nhân chảy vào local | Synthetic fixture, data policy, vùng cho phép, kiểm tra export |
| Một developer truy cập dữ liệu người khác | Per-tenant identity, ACL, namespace và kiểm thử isolation |
| Image phụ thuộc không đáng tin | Approved registry, version/digest, provenance, vulnerability review |
| API sandbox thực hiện giao dịch thật | Tài khoản test, giới hạn chức năng, contract test và outbound policy |
| Resource không được dọn sau TTL | Lease, owner tag, reconciliation, cost alert, cleanup verified |
| Token xuất hiện trong error log | Redaction, logging policy, permission và retention |
| Retry khiến tạo trùng resource | Idempotency key, operation checkpoint và unique resource mapping |
| Control plane bị workspace thực thi code không đáng tin truy cập | Tách identity, network, sandbox permissions và admission control |

### 17.1. Một nguyên tắc bảo mật quan trọng

**Đọc được thông tin trong service catalog không đồng nghĩa có quyền truy cập dependency.** Catalog có thể hiển thị `orders-db` là một Resource logic, nhưng quyền kết nối tới instance PostgreSQL development, xem dữ liệu, thao tác schema hay quản trị production phải được xác thực tại **hệ thống có thẩm quyền**.

Ngoài ra, **một local container không được coi là biên bảo mật mạnh** nếu người dùng có quyền host cao và volume chứa dữ liệu nhạy cảm; một remote workspace không được coi là an toàn mặc nhiên nếu dùng privileged container, host socket hoặc token admin chung.

### 17.2. Network policy cần phục vụ cả bảo mật và UX

Policy quá hẹp khiến developer không tải được dependencies, không kết nối broker và tìm cách mở quyền rộng. Policy hiệu quả nên có:

- Tập endpoint được hỗ trợ theo project/profile.
- Lý do từ chối rõ, mã lỗi và đường yêu cầu quyền.
- Tùy chọn DNS/CA/proxy được quản trị, docs hướng dẫn kiểm tra.
- Logging metadata cần thiết, không thu bí mật.
- Cơ chế exception có owner, scope và thời hạn, không cần bypass mọi kiểm soát.
- Kiểm thử hợp đồng network khi tạo workspace/sandbox, tránh fail chỉ khi chạy test cuối cùng.

## 18. Runbook chẩn đoán các vấn đề thường gặp

### 18.1. API trong container không kết nối được PostgreSQL local

**Triệu chứng:** `ECONNREFUSED 127.0.0.1:5432` hoặc application timeout.

**Kiểm tra:**

1. App chạy trên host hay trong Compose/Dev Container?
2. Database thực sự publish port nào ra host? Ví dụ là `55432`, không phải `5432`.
3. Nếu app trong cùng Compose network, thử service DNS `postgres:5432`.
4. Kiểm tra Compose `ps`, healthcheck, process log và schema readiness.
5. Không tắt firewall toàn máy hoặc expose DB công khai để giải quyết lỗi topology.

**Nguyên nhân điển hình:** dùng nhầm `localhost` và port giữa hai network namespace.

### 18.2. DNS resolve được nhưng authentication failed

**Triệu chứng:** PostgreSQL báo sai user/password hoặc database role không hợp lệ.

**Kiểm tra:**

1. Binding trỏ đúng resource ID và environment không?
2. Principal và secret lease còn hiệu lực không?
3. Config application có đang lấy biến cũ/cache connection string không?
4. Nếu Compose có named volume từ lần cũ, cần xem giá trị user/password được khởi tạo ở thời điểm tạo DB. Đổi biến environment ở Compose có thể **không tự sửa credential trong database đã tồn tại**.
5. Nếu remote sandbox, refresh credential theo broker và quyền được cấp; không lấy admin password từ người khác.

**Không làm:** in plaintext connection string vào ticket.

### 18.3. PostgreSQL Healthy nhưng integration tests vẫn lỗi

**Triệu chứng:** `relation does not exist`, thiếu bảng hoặc data test không đúng.

**Kiểm tra:**

1. Migration history và schema version tại resource thực tế.
2. DB name/schema của client test và role có quyền.
3. Fixture version, dữ liệu chưa reset và test ordering.
4. Nếu dùng shared database, team khác có vừa thay đổi schema không?
5. Chạy migration/fixture theo workflow dev đã được phép, không tự sửa shared/production schema.

### 18.4. Queue nhận message nhưng consumer không xử lý

**Triệu chứng:** publisher báo success, worker không tạo kết quả.

**Kiểm tra:**

1. Queue/exchange/topic/vhost có đúng tên/scope không?
2. Routing key/binding/consumer group đúng không?
3. Consumer có quyền đọc và đã subscribe chưa?
4. Message có bị đưa vào DLQ, hết TTL hoặc retry nhiều lần không?
5. Payload schema có tương thích không, có correlation ID trong logs/traces không?
6. Test idempotent behavior khi message được giao lại; tránh gọi payment thật.

### 18.5. Remote workspace không đến được managed sandbox

**Triệu chứng:** local sandbox connectivity bình thường, remote timeout hoặc TLS error.

**Kiểm tra:**

1. Region/VPC/network/namespace nào đang dùng?
2. Private DNS có được cấu hình cho workspace không?
3. IAM/workload identity và network policy cho đúng consumer scope chưa?
4. TLS hostname/CA có khớp không?
5. Secret broker có cấp đúng lease và môi trường không?
6. Nếu dữ liệu bắt buộc ở region nhất định, không chuyển sang public endpoint/region khác để né policy.

### 18.6. Resource hết TTL nhưng vẫn tính phí

**Triệu chứng:** IDP báo binding deleted, nhà cung cấp vẫn hiển thị database/bucket/volume.

**Kiểm tra:**

1. Operation ID, binding ID, provider resource ID.
2. Tài nguyên nào thuộc retention hợp lệ, tài nguyên nào bị orphan.
3. Cleanup có lỗi IAM, retry hoặc phụ thuộc resource nào đang chặn?
4. Có principal/secret/network rule chưa revoke không?
5. Reconcile với inventory nguồn, thực thi cleanup có dry-run và xác minh kết quả; không xóa theo tên tương tự.

## 19. Đo hiệu quả kết nối dịch vụ phụ trợ

**Các chỉ số kỹ thuật và chỉ số Developer Experience cần đi cùng nhau.** Một API cấp database có tỷ lệ thành công cao nhưng developer vẫn phải chờ migration thủ công hoặc không có quyền mạng thì chưa phải sản phẩm self-service tốt.

| Chỉ số | Định nghĩa gợi ý | Giá trị |
|---|---|---|
| **Dependency-ready time** | Từ yêu cầu tới khi dịch vụ + binding + capability checks sẵn sàng | Mất bao lâu để bắt đầu làm việc |
| **First integration test time** | Từ mở repo tới integration test đầu tiên thành công | Trải nghiệm toàn hành trình |
| **Provisioning success rate** | Yêu cầu hợp lệ đạt trạng thái provisioned theo hợp đồng / tổng yêu cầu hợp lệ | Độ tin cậy control plane |
| **Binding readiness rate** | Binding có DNS/TLS/auth/capability đạt / binding đã provision trong phạm vi | Tránh chỉ đếm tạo instance |
| **Sandbox setup ticket rate** | Ticket về phụ thuộc / developer hoặc số setup hợp lệ | Mức cần hỗ trợ thủ công |
| **Dependency-related test failure** | Test lỗi do dependency setup/drift / tổng test thất bại được phân loại | Phân biệt lỗi môi trường và code |
| **Data isolation incidents** | Sự cố collision/leak giữa sandbox/team theo kỳ | An toàn và tính độc lập |
| **Credential failure rate** | Lỗi cấp/gia hạn quyền không chủ đích / số lần thao tác tương ứng | Chất lượng IAM/secret broker |
| **Resource cleanup completion** | Resource hết hạn được xử lý đúng policy / tổng resource phải cleanup | Bền vững vòng đời |
| **Orphaned resource count/cost** | Tài nguyên không còn owner/lease nhưng vẫn tồn tại, chi phí tương ứng | Kiểm soát chi phí |
| **Dev sandbox utilization** | Compute/storage/connection usage so với quota cấp | Sizing và resource efficiency |
| **Developer task completion** | Tác vụ “clone → start deps → migrate → test → sửa lỗi” hoàn thành / tổng tác vụ thử | Giá trị thực với người dùng |

### 19.1. Ví dụ minh họa

Trong pilot giả định có **60 yêu cầu cấp PostgreSQL sandbox hợp lệ**:

- **54** yêu cầu tạo instance thành công.
- Trong số 54 đó, **48** đạt capability checks về network, auth, schema và có thể dùng cho integration test đúng hạn.
- **6** instance đã được tạo nhưng còn thiếu quyền hoặc migration.
- **6** yêu cầu bị lỗi provisioning.

~~~text
Provisioning success = 54 / 60 × 100% = 90%
Binding ready for intended test = 48 / 60 × 100% = 80%
Created but not test-ready = 6 / 60 × 100% = 10%
Provisioning failure = 6 / 60 × 100% = 10%
~~~

Nếu chỉ đo **resource created**, platform team sẽ báo 90% thành công trong khi **chỉ 80% có thể chạy test được**. Mẫu số và điều kiện READY phải được công bố trước, tách những yêu cầu bị từ chối đúng policy khỏi lỗi hệ thống để không bóp méo số liệu.

### 19.2. Cắt lát KPI theo ngữ cảnh

Phân nhóm theo:

- **Project type:** frontend, Java backend, Python data, worker.
- **Execution mode:** host, Dev Container, remote workspace, CI.
- **Dependency type:** DB, cache, queue, object storage, auth, external API.
- **Profile/image revision:** tìm lỗi xuất hiện sau update.
- **Region/OS/architecture:** xác định network hoặc image incompatibility.
- **Sandbox scope:** per-user, per-workspace, shared.
- **Lần tạo mới và lần dùng lại:** cold start khác warm start.

Đo theo P50/P95 và **tác vụ thật**. Một hệ thống có median setup ngắn nhưng P95 rất cao vì registry outage hoặc policy approval không rõ vẫn tạo nhiều ma sát cho developer.

## 20. Lộ trình triển khai trong Internal Developer Platform

Một kế hoạch giảm rủi ro:

1. **Khảo sát hành trình developer:** những project type nào gặp lỗi “thiếu database/queue”, phải xin quyền ở đâu, bao nhiêu lần setup?
2. **Xây dependency contract:** kind, profile, required/optional, version, source of truth, scope, readiness, TTL, owner.
3. **Chuẩn một local path:** Compose/test containers/mock với scripts, migrations/fixtures, doctor và hướng dẫn network đúng topology.
4. **Tích hợp service catalog:** mô tả Resource/Component dependencies, link tới tài liệu, owner và đường vào provisioning; không lưu secret trong entity.
5. **Tạo sandbox self-service tối thiểu:** bắt đầu với PostgreSQL hoặc queue có nhu cầu cao, API bất đồng bộ, IAM, quota, private DNS, audit.
6. **Chuẩn binding injection:** ứng dụng đọc cấu hình qua env/secret reference/workload identity, không hardcode host/prod secret.
7. **Chạy thử local, remote và CI:** xác minh DNS, TLS, auth, schema, fixtures, failure paths và cleanup.
8. **Bổ sung guardrail:** resource classification, data residency, allowlist registry/network, expiry, secret rotation, role tối thiểu.
9. **Đặt observability và runbook:** nguyên nhân lỗi theo tầng, capability checks, timeouts, source timestamps và người hỗ trợ.
10. **Đo giá trị rồi mở rộng:** first integration test time, binding readiness, support tickets, orphan cost; thêm object storage/IdP/stream khi có nhu cầu thực.

### 20.1. Định nghĩa MVP có ích

Một MVP không nhất thiết cấp được tất cả database, stream, cloud account và identity tenant. Có thể bắt đầu với:

- Một project type `node-api` hoặc `java-api`.
- Một **PostgreSQL local sandbox** dễ tái tạo và một **managed sandbox** khi local không phù hợp.
- Một contract biến môi trường/secret rõ, migration + fixture và doctor.
- Một self-service API/portal có tạo, xem trạng thái, gia hạn và xóa, cùng quota và audit.
- Một bài kiểm tra “developer mới có thể chạy integration test” và dashboard đo thời gian thực hiện.

Nếu các năng lực này đáng tin và an toàn, mở rộng sang cache, queue, object storage và test IdP sẽ dễ hơn việc tạo hàng chục nút “Provision” nhưng không có cơ chế cleanup hoặc support.

## 21. Bài tập tình huống: kết nối phụ thuộc cho checkout-api

**Bối cảnh:** công ty có 100 developer trong nhóm Commerce và Platform. Một checkout API viết bằng Node.js/TypeScript cần:

- PostgreSQL cho orders và migrations.
- Redis cho cache TTL.
- RabbitMQ hoặc broker tương đương cho sự kiện tạo đơn.
- Pricing API phục vụ tính giá.
- OIDC test issuer cho đăng nhập.
- Object storage cho file đính kèm.

Một nửa developer dùng local Dev Container; số còn lại dùng remote workspace Linux. CI chạy test trên Linux runner, còn dữ liệu khách hàng thật không được phép ra khỏi production. Workspace có TTL, sandbox managed có quota và cleanup riêng.

### Yêu cầu

1. **Dependency inventory:** phân loại sáu phụ thuộc theo loại, độ trung thực cần cho unit/integration/E2E và owner phụ trách.
2. **Topology:** vẽ đường kết nối từ app chạy trên host, từ app container cùng Compose network và từ remote workspace tới PostgreSQL. Giải thích `localhost` ở ba vị trí.
3. **Compose:** xây ví dụ cấp PostgreSQL, Redis và broker local, có healthcheck, port bind phù hợp và credential chỉ cho local.
4. **Binding contract:** nêu các trường của binding PostgreSQL managed: consumer ID, resource ID, endpoint, scope, credential reference, TTL, region, trạng thái.
5. **Security:** chỉ ra cách tránh dùng production database/payment token, quản lý credentials và cô lập developer data.
6. **Migrations/fixtures:** định nghĩa các bước để một database rỗng trở thành test-ready, và cách reset không xóa nhầm dữ liệu ngoài sandbox.
7. **Queue semantics:** viết test gửi cùng một message hai lần và nêu yêu cầu idempotent consumer.
8. **Identity:** nêu sự khác nhau giữa unit fake principal và E2E OIDC sandbox; những validation nào không được bỏ qua?
9. **Failure diagnosis:** nếu app container kết nối được Redis nhưng PostgreSQL lỗi `relation does not exist`, điều gì đã đạt và điều gì chưa?
10. **Resource lifecycle:** thiết kế create/extend/delete và xử lý một database bị orphan sau khi workspace đã bị xóa.
11. **KPI:** chọn tối thiểu ba chỉ số DX, ba chỉ số reliability/security và một chỉ số cost; định nghĩa mẫu số.

### Gợi ý lời giải

Các unit tests nên dùng fake/mock để chạy nhanh; integration tests dùng PostgreSQL và broker cô lập; E2E cần sandbox có contract với API và test issuer khi được cấp quyền. App host kết nối qua port được publish tới loopback; app container dùng service DNS; remote dùng DNS/private binding từ provisioner. Credential lấy theo identity và chỉ cho dev.

Database `pg_isready` đạt không có nghĩa migrations/fixtures đã sẵn sàng; cần kiểm tra schema version và khả năng query bằng application role. Consumer queue phải xử lý idempotent theo message ID hoặc business key đã thiết kế. Sandbox có resource ID, lease, quota và cleanup, không tự xóa database có retention chỉ vì workspace hết hạn. Đo time-to-first-integration-test, binding readiness, support tickets, credential failures, orphan cost và task completion.

### Tiêu chí đánh giá

| Khía cạnh | Bài làm đạt khi |
|---|---|
| **Đúng topology** | Không nhầm địa chỉ host với container/remote, nêu rõ DNS/port |
| **Đúng ngữ nghĩa** | Phân biệt service declared, instance, binding và readiness |
| **Đủ test context** | Có migration, fixtures và test level phù hợp |
| **An toàn** | Không dùng production secret/data, policy cấp quyền và network được kiểm tra |
| **Có thể vận hành** | Retry, TTL, quota, cleanup, audit và runbook cụ thể |
| **Có giá trị cho developer** | Từ mở repo tới integration test thành công mà ít thao tác thủ công |

## 22. Câu hỏi tự kiểm tra

1. Vì sao môi trường đã cài đầy đủ compiler/runtime vẫn có thể chưa đủ để phát triển checkout-api?
2. Phân biệt dependency logic trong service catalog, sandbox resource instance và service binding.
3. Database là “required for boot” khác “required for integration tests” thế nào?
4. Tại sao không nên dùng managed sandbox cho mọi unit test?
5. Địa chỉ `localhost` có nghĩa gì khi ứng dụng chạy trong container?
6. Tại sao DB `postgres:5432` có thể hoạt động trong Compose network nhưng không truy cập được từ host?
7. Một TCP connection thành công chứng minh và không chứng minh điều gì?
8. Vì sao `pg_isready` không chứng minh schema và fixture của ứng dụng đã đầy đủ?
9. Connection string chứa password có được ghi vào debug log không?
10. Các trường tối thiểu nào cần có ở một service binding từ xa?
11. Vì sao xem được Resource `orders-db` trên catalog không tự cấp quyền đọc database?
12. TTL của sandbox và TTL của remote workspace có luôn giống nhau không?
13. Khi xóa workspace, cần kiểm tra những gì để không bỏ sót hoặc xóa nhầm các resource phụ trợ?
14. Khi nào dùng fake OIDC principal, khi nào cần issuer thật trong test sandbox?
15. Vì sao publish thành công message không đồng nghĩa consumer xử lý thành công?
16. Redis key prefix đã đủ cô lập dữ liệu giữa hai tenant chưa? Vì sao?
17. Local Compose healthcheck và application-level smoke test khác nhau ở đâu?
18. Nếu DNS đúng nhưng TLS certificate không khớp, tại sao không nên tắt xác minh TLS mặc định?
19. Một backend tạo database thành công 100% nhưng binding readiness chỉ 75% cho thấy điều gì?
20. Những dấu hiệu nào giúp phân biệt lỗi dependency với bug logic ứng dụng?
21. Khi sandbox có dữ liệu từ lần test trước, làm sao tạo lại trạng thái kiểm thử có thể tin cậy?
22. Cách tích hợp dependency provisioning vào golden path mà không biến portal thành công cụ có quyền production quá rộng là gì?

## Kết luận

**Kết nối môi trường phát triển với dịch vụ phụ trợ cần thiết** là khả năng cung cấp không chỉ source và toolchain mà còn **database, cache, queue, storage, identity và API sandbox** đủ đúng để developer hoàn thành công việc. Thiết kế tốt cần phân biệt dependency logic, resource instance và binding; chọn đúng mức mô phỏng; khai báo network/endpoint; cấp quyền theo identity; chuẩn bị schema/fixtures; kiểm tra readiness thực sự và quản lý vòng đời tài nguyên có quota/TTL/audit.

Trong **Internal Developer Platform**, những năng lực đó gắn chặt với **service catalog, template, self-service API, golden path, guardrail và hoạt động vận hành nền tảng**. Trải nghiệm thành công không phải “đã tạo database” mà là **developer có thể mở dự án, kết nối đúng phụ thuộc, chạy kiểm thử, phát hiện và sửa lỗi an toàn**, đồng thời hệ thống biết ai sở hữu, dữ liệu nằm ở đâu, resource nào còn cần thiết và khi nào phải thu hồi.
