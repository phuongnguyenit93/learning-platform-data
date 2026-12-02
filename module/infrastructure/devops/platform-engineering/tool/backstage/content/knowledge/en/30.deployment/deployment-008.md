# Chạy nhiều replica với đánh giá scheduler, task và phiên đăng nhập

> **Chương: Triển khai.** Trong **DEVOPS_BACKSTAGE**, tăng số replica giúp portal chịu tải tốt hơn và tiếp tục phục vụ khi một pod restart hoặc gặp lỗi. Nhiều tiến trình backend chỉ hoạt động như một hệ thống thống nhất khi chúng chia sẻ đúng trạng thái, database, scheduler coordination, task storage và cấu hình authentication. Bài này thiết kế một triển khai Backstage nhiều replica, giải thích scheduler chạy trên nhiều node, Scaffolder task recovery, tính nhất quán của phiên đăng nhập và các phép thử failover cần có trước khi đưa hệ thống vào production.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt horizontal scaling với việc tách backend thành nhiều service.
2. Thiết kế nhiều replica Backstage sau một load balancer.
3. Xác định trạng thái nào được giữ trong process và trạng thái nào phải được chia sẻ.
4. Cấu hình các replica dùng chung PostgreSQL và các dịch vụ lưu trữ cần thiết.
5. Ước lượng tổng connection pool khi tăng replica.
6. Chọn scope global hoặc local cho Scheduler Service.
7. Đặt cadence, timeout và tính idempotent cho scheduled task.
8. Hiểu cách Scaffolder workers chia sẻ task queue và khôi phục task.
9. Cấu hình workspace provider khi task cần tồn tại qua lần restart.
10. Giữ Backstage JWT signing keys và auth configuration nhất quán giữa replica.
11. Phân biệt browser OAuth refresh cookie với offline session của CLI/MCP.
12. Cấu hình load balancer, readiness/liveness probes và rolling update.
13. Theo dõi backlog, task duration, scheduler state và database pool.
14. Diễn tập pod failure, rolling deployment và session refresh qua nhiều replica.

## 2. Mô hình triển khai nhiều replica

Backstage được thiết kế để backend chạy như một ứng dụng stateless với database PostgreSQL bên ngoài. Cách scale ngang thông dụng nhất là chạy nhiều bản sao giống nhau sau load balancer. Các backend plugins phối hợp qua database dùng chung để lưu trạng thái và phân phối công việc.

```mermaid
flowchart TD
  USER["Developer browser / API client"] --> LB["Ingress / Load balancer"]
  LB --> P1["Backstage replica A"]
  LB --> P2["Backstage replica B"]
  LB --> P3["Backstage replica C"]
  P1 --> DB[("Shared PostgreSQL")]
  P2 --> DB
  P3 --> DB
  P1 --> CACHE[("Shared cache / search, when used")]
  P2 --> CACHE
  P3 --> CACHE
  P1 --> OBJ[("External workspace / artifact storage")]
  P2 --> OBJ
  P3 --> OBJ
  P1 --> SCM["SCM / CI / Cloud providers"]
  P2 --> SCM
  P3 --> SCM
```

Mỗi replica chạy cùng image, plugin set và cấu hình runtime. Load balancer phân phối HTTP requests tới một replica đang sẵn sàng. Database dùng chung là nơi phối hợp state giữa các instance; các cache, search service và object storage được dùng chung khi plugin hoặc feature yêu cầu.

Ví dụ, Kubernetes Deployment có ba replica:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: backstage
spec:
  replicas: 3
  selector:
    matchLabels:
      app: backstage
  template:
    metadata:
      labels:
        app: backstage
    spec:
      containers:
        - name: backstage
          image: registry.example.com/devops-backstage:1.0.0
          ports:
            - name: backend
              containerPort: 7007
```

Ba replica ở đây là ba process backend độc lập. Một request có thể tới replica A, request kế tiếp tới B. Vì vậy, không được phụ thuộc vào biến trong RAM của một process để giữ dữ liệu mà request khác hoặc replica khác cần sử dụng.

## 3. Horizontal scaling hay tách backend thành nhiều deployment?

Có hai chiến lược chính:

| Chiến lược | Mô tả | Khi nên dùng |
|---|---|---|
| Horizontal scaling | Nhiều replica giống hệt nhau, cùng cài các backend plugins | Lựa chọn đầu tiên cho phần lớn hệ thống |
| Backend splitting | Nhiều backend deployment, mỗi deployment chạy một nhóm plugins | Khi workload hoặc yêu cầu isolation khác nhau rõ rệt |

### 3.1 Horizontal scaling

Ví dụ ba replica đều chạy Catalog, Scaffolder, TechDocs, Auth, Search và các plugin nội bộ. Load balancer gửi request đến bất kỳ replica nào. Database dùng chung để các plugin phối hợp.

Ưu điểm:

- Mô hình triển khai đơn giản.
- Tăng hoặc giảm replica theo tải.
- Một pod hỏng không làm toàn bộ portal ngừng hoạt động.
- Không phải thiết kế routing riêng cho từng plugin.

Đây là lựa chọn nên thử trước khi chia backend thành nhiều service.

### 3.2 Backend splitting

Khi Catalog ingestion chiếm nhiều CPU và database I/O, có thể tách Catalog và Scaffolder thành hai backend deployment. Đây là kiến trúc nâng cao, cần backend packages riêng, routing ingress theo plugin ID, routing nội bộ giữa backend và custom DiscoveryService để tìm đúng backend URL. Cần xác định rõ database, cache, credentials và trust boundary của từng deployment.

Không chia backend chỉ để tăng replica. Chỉ tách khi có số liệu tải, yêu cầu bảo mật hoặc ownership đủ rõ để biện minh cho độ phức tạp routing và vận hành.

Bài này giả định các replica nằm trong cùng một deployment/region và dùng chung external resources. Backstage không cung cấp sẵn một mô hình multi-region replication tổng quát; nếu cần active-active nhiều region, phải thiết kế và kiểm thử riêng cho từng plugin, database và consistency requirement.

## 4. Phân loại trạng thái trước khi scale

Hãy lập danh sách mọi dữ liệu mà một request, task hoặc scheduled job cần dùng.

| Trạng thái | Ví dụ | Nơi lưu phù hợp |
|---|---|---|
| Request-local | Biến tạm trong HTTP handler | RAM của process trong thời gian request |
| Cache có thể tái tạo | Catalog lookup cache, kết quả truy vấn provider | Shared cache nếu cần chia sẻ giữa replica; có thể tái tạo |
| Dữ liệu nghiệp vụ | Deployment operation, metadata, cấu hình người dùng | Database bền vững |
| Scheduler state | Task registration, lịch chạy, worker state | Scheduler backend store dùng chung |
| Scaffolder task state | Task parameters, events, outputs, status | Scaffolder database |
| Scaffolder workspace | File source được tạo trong lúc chạy template | Workspace provider nếu cần tồn tại qua restart |
| Authentication keys | Backstage token signing key | Secret/key store được cấp đồng nhất cho replica |
| Provider session | OAuth refresh cookie hoặc session state tùy provider | Cookie của client và cơ chế session mà provider hỗ trợ |
| File/artifact | Workspace snapshot, TechDocs artifact | Object storage hoặc storage provider dùng chung |

### 4.1 Những lỗi thường gặp khi scale

- Dùng SQLite in-memory trong production: mỗi process có database riêng và dữ liệu mất khi restart.
- Lưu task queue trong array hoặc Map của process.
- Dùng timer cục bộ trong mọi replica để chạy cùng một tác vụ cập nhật dữ liệu.
- Lưu session hoặc refresh state trong RAM của một pod rồi mong request tiếp theo luôn tới pod đó.
- Ghi workspace vào filesystem tạm của container nhưng kỳ vọng task tiếp tục sau khi pod bị thay thế.
- Sinh signing key ngẫu nhiên riêng cho mỗi replica.

Mỗi replica có thể giữ cache hoặc state tạm riêng nếu dữ liệu có thể tái tạo và logic không yêu cầu các replica nhìn thấy cùng giá trị. Mọi trạng thái cần tồn tại qua request, restart hoặc chuyển worker phải được đặt ở một nơi bền vững và có thể truy cập từ các replica liên quan.

## 5. Database dùng chung và connection pool

Backstage Database Service cung cấp Knex client cho từng plugin. Mỗi plugin có logical database riêng để tránh xung đột bảng và có thể quản lý migration độc lập. Trong production, PostgreSQL là lựa chọn được Backstage khuyến nghị và kiểm thử chủ yếu.

Ví dụ cấu hình:

```yaml
backend:
  database:
    client: pg
    connection:
      host: ${DB_HOST}
      port: ${DB_PORT}
      user: ${DB_USER}
      password: ${DB_PASSWORD}
      database: backstage
    knexConfig:
      pool:
        min: 0
        max: 5
        idleTimeoutMillis: 30000
```

Tất cả replica phải nhận cùng thông tin kết nối tới database service dùng chung. Credentials nên được inject từ secret manager hoặc runtime secret store.

### 5.1 Ước lượng tổng số kết nối

Mỗi plugin gọi database.getClient() sẽ có Knex connection pool riêng. Vì vậy, tổng số kết nối tiềm năng tăng theo cả số replica và số plugin sử dụng database.

Công thức ước lượng đơn giản:

\[
C_{\max} \approx R \times \sum_{p=1}^{N} P_{p,\max} + C_{\text{other}}
\]

Trong đó:

- \(R\): số Backstage replicas.
- \(P_{p,\max}\): pool max của plugin \(p\).
- \(C_{\text{other}}\): kết nối dành cho migration, operator, monitoring và ứng dụng khác.

Ví dụ có ba replica, năm plugin mỗi plugin có pool max bằng năm:

\[
3 \times 5 \times 5 = 75
\]

Đây là mức trần lý thuyết nếu mọi pool đều dùng hết. Hãy đối chiếu với giới hạn connection của PostgreSQL, các workload khác và connection headroom cho sự cố.

Có thể giảm pool theo plugin:

```yaml
backend:
  database:
    knexConfig:
      pool:
        min: 0
        max: 5
    plugin:
      catalog:
        knexConfig:
          pool:
            max: 8
      scaffolder:
        knexConfig:
          pool:
            max: 4
```

Các giá trị chỉ là ví dụ. Hãy đo query latency, pool saturation và số kết nối thực tế trước khi đặt giới hạn production.

### 5.2 Không dùng database in-memory cho nhiều replica

Nếu không cấu hình backend.database, Backstage có thể dùng SQLite in-memory đơn giản cho plugin. Dữ liệu sẽ mất khi service restart. Khi chạy nhiều replica, mỗi process có database riêng, dẫn tới task, Catalog state hoặc dữ liệu plugin không nhất quán.

### 5.3 Migration và rolling deployment

Database schema được quản lý theo từng plugin. Framework không tự quyết định toàn bộ migration cho custom plugin; plugin thường dùng Knex migration hoặc cơ chế riêng.

Khi triển khai phiên bản mới:

1. Kiểm tra migration của tất cả plugins trong release.
2. Xác định schema mới có tương thích với code cũ đang chạy trong rolling update không.
3. Với thay đổi breaking, chia migration thành bước mở rộng và bước loại bỏ cột/API cũ.
4. Theo dõi migration logs và database locks.
5. Không để nhiều phiên bản ứng dụng không tương thích cùng ghi một schema trong thời gian dài.

Cần có backup và quy trình restore đã được diễn tập. Snapshot database chỉ có ích khi có thể khôi phục trong thời gian chấp nhận được.

## 6. Scheduler trên nhiều replica

Scheduler Service được thiết kế để phân phối scheduled tasks giữa các backend instances. Mỗi plugin đăng ký task thông qua coreServices.scheduler. Khi nhiều replica cùng chạy, trường scope quyết định cách phối hợp thực thi.

### 6.1 Dùng global scope cho công việc dùng chung

Ví dụ plugin đăng ký Catalog refresh:

```ts
import {
  coreServices,
  createBackendPlugin,
} from '@backstage/backend-plugin-api';

export const deploymentPlugin = createBackendPlugin({
  pluginId: 'deployment',
  register(env) {
    env.registerInit({
      deps: {
        scheduler: coreServices.scheduler,
        logger: coreServices.logger,
      },
      async init({ scheduler, logger }) {
        await scheduler.scheduleTask({
          id: 'deployment-status-refresh',
          frequency: { minutes: 5 },
          timeout: { minutes: 3 },
          scope: 'global',
          fn: async () => {
            logger.info('Refreshing deployment status');
            await refreshDeploymentStatus();
          },
        });
      },
    });
  },
});
```

Mọi replica đăng ký cùng task ID và cùng định nghĩa lịch. Với global, Scheduler cố gắng bảo đảm chỉ một worker machine chạy task tại một thời điểm theo cadence. Khi số worker tăng, tần suất tác vụ không tăng theo số replica; việc thực thi được phân phối giữa các node.

Đây là lựa chọn phù hợp cho Catalog ingestion hoặc refresh từ một nguồn chung, đồng bộ deployment status vào database chung, cleanup dữ liệu dùng chung và polling một provider có giới hạn rate.

### 6.2 Khi nào dùng local scope?

Local không có concurrency control giữa các host. Mỗi replica chạy task theo cadence riêng; runtime chỉ ngăn hai lần chạy chồng lấn trên cùng một host.

| Scope | Hành vi với 3 replica | Use case |
|---|---|---|
| global | Một replica chạy tại một thời điểm | Đồng bộ Catalog, refresh trạng thái dùng chung |
| local | Cả ba replica đều chạy task | Warm cache cục bộ, kiểm tra tài nguyên riêng của từng process |

Không dùng local cho task gửi notification toàn hệ thống, tạo tài nguyên cloud hoặc cập nhật một record chung nếu chưa có idempotency hoặc cơ chế chống trùng khác.

### 6.3 Timeout, cadence và idempotency

- Frequency xác định lịch chạy.
- Timeout xác định thời gian tối đa một lần chạy trước khi được coi là timeout và có thể được giải phóng để worker khác thử lại.
- Initial delay có thể giúp backend ổn định sau startup trước khi bắt đầu tìm task.
- Task ID phải ổn định và duy nhất trong plugin.

Nếu timeout ngắn hơn thời gian chạy thực tế, một worker khác có thể được phép nhận task trong khi lần chạy cũ chưa hoàn tất. Hãy chọn timeout có khoảng dự phòng và làm tác vụ idempotent.

Ví dụ, thay vì mỗi lần refresh đều tạo một deployment record mới, hãy upsert theo entityRef và environment hoặc lưu operation ID để nhận diện lần thực thi.

### 6.4 Quan sát Scheduler

Scheduler cung cấp endpoint để xem trạng thái task của plugin:

```bash
curl https://backstage.example.com/api/catalog/.backstage/scheduler/v1/tasks
```

Các trường đáng chú ý:

| Trường | Ý nghĩa |
|---|---|
| taskId | ID duy nhất của task trong plugin |
| scope | global hoặc local |
| taskState.status | running hoặc idle |
| taskState.startedAt | Thời điểm lần chạy hiện tại bắt đầu |
| taskState.timesOutAt | Thời điểm task bị coi là timeout |
| taskState.lastRunError | Lỗi của lần chạy gần nhất |
| taskState.startsAt | Thời điểm dự kiến chạy tiếp |
| workerState.status | initial-wait, running hoặc idle |

Có thể trigger task chạy ngay bằng endpoint theo mẫu /api/{pluginId}/.backstage/scheduler/v1/tasks/{taskId}/trigger. Thay các placeholder bằng plugin ID và task ID thực tế; URL-encode task ID khi cần. Hãy bảo vệ các endpoint quản trị này theo authentication và network policy phù hợp.

## 7. Scaffolder task khi chạy nhiều replica

Scaffolder xử lý mỗi lần chạy template như một task có ID riêng. Task state, events, parameters và outputs cần được lưu bền vững để người dùng có thể theo dõi và worker khác có thể tiếp tục khi một replica gặp sự cố.

Khi scale Scaffolder:

- Các replica cần dùng cùng database của Scaffolder.
- Worker ở các replica có thể cùng tham gia xử lý hàng đợi task.
- Không giữ trạng thái task duy nhất trong RAM của process.
- Điều chỉnh số task chạy đồng thời theo CPU, memory, database và rate limit của SCM/cloud provider.
- Theo dõi task queue age và task duration để nhận biết thiếu worker capacity.

### 7.1 Bật task recovery

Cấu hình hiện hành:

```yaml
scaffolder:
  taskRecovery:
    enabled: true
    staleTimeout: { seconds: 60 }
```

Khi recovery được bật:

- Task đang processing nhưng heartbeat đã stale có thể được đưa về open.
- Task tiếp tục từ step chưa hoàn tất.
- Các step đã hoàn thành được bỏ qua.
- Step outputs được khôi phục cho các bước tiếp theo.
- Secrets được giữ cho đến khi task đạt trạng thái kết thúc completed hoặc failed.

Stale timeout quá thấp có thể khiến một task chạy lâu bị nhận nhầm là stale. Chọn giá trị dựa trên heartbeat behavior và thời gian thực tế của worker, rồi kiểm thử khi pod bị kill hoặc mất kết nối database.

### 7.2 Action phải idempotent

Task recovery không bảo đảm một action chỉ chạy đúng một lần. Ví dụ action gọi Git provider thành công nhưng process bị kill trước khi step completion được ghi bền vững. Khi task được khôi phục, action có thể chạy lại.

Với custom action có side effect:

- Dùng idempotency key theo task ID và step ID.
- Kiểm tra tài nguyên đã tồn tại trước khi tạo.
- Dùng upsert hoặc operation ID để tránh duplicate.
- Ghi checkpoint nếu action thực hiện nhiều bước dài.
- Phân biệt retry an toàn với retry cần xác nhận thủ công.

Không giả định task recovery cung cấp exactly-once execution cho các hệ thống bên ngoài.

### 7.3 Workspace không tự được persist

Task recovery không tự lưu filesystem workspace. Nếu task cần các file được tạo ở step trước, phải cấu hình workspace provider riêng.

Ví dụ dùng GCS:

```yaml
scaffolder:
  taskRecovery:
    enabled: true
    staleTimeout: { seconds: 60 }
    workspaceProvider: gcpBucket
    gcsBucket:
      name: backstage-scaffolder-workspaces
```

Cần cài và đăng ký module workspace provider tương ứng trong backend:

```ts
backend.add(
  import('@backstage/plugin-scaffolder-backend-module-gcp'),
);
```

Database workspace provider có giới hạn 50 MB và tài liệu Backstage không khuyến nghị cho production. Với production, dùng external storage provider phù hợp với nền tảng cloud và workload identity của tổ chức.

Nếu task không cần giữ workspace qua restart, không bật serialization một cách máy móc. Nếu task cần file, phải test restart ở giữa workflow để xác nhận file được khôi phục.

### 7.4 Năng lực worker và backpressure

Tăng số replica thường tăng tổng năng lực xử lý task, nhưng cũng tăng tải lên PostgreSQL task store, SCM API và provider rate limits, CPU/memory do template generation, object storage khi upload/download workspace và các API deployment/cloud mà action gọi.

Hãy giới hạn concurrency theo năng lực từng pod và provider. Nếu Scaffolder task backlog tăng, kiểm tra task duration, worker errors, database connection pool và rate limit trước khi chỉ tăng replica.

## 8. Giữ phiên đăng nhập nhất quán giữa các replica

Có hai phần cần phân biệt:

1. Backstage user token được phát hành sau sign-in.
2. OAuth provider session/refresh token dùng để xin token mới từ GitHub, Google hoặc identity provider khác.

Các phần này có vòng đời và cơ chế lưu khác nhau.

### 8.1 Backstage JWT signing keys

Backstage auth backend mặc định tự tạo và quản lý signing keys cho token. Các key mặc định có lifetime ngắn và không tồn tại sau khi instance restart.

Nếu mỗi replica tự sinh key riêng, token do replica A ký có thể không được replica B xác minh nếu B không có public key tương ứng. Khi pod restart, key mới cũng có thể khiến token cũ không còn được xác minh.

Với nhiều replica, cấu hình một key store ổn định và cấp cùng key set cho các instance liên quan:

```yaml
auth:
  keyStore:
    provider: static
    static:
      keys:
        - keyId: primary
          publicKeyFile: /var/run/backstage-auth/public.key
          privateKeyFile: /var/run/backstage-auth/private.key
          algorithm: ES256
```

- Tất cả replica có cùng public key set để xác minh token.
- Private key chỉ được cấp cho auth backend instances có nhiệm vụ ký token.
- Mount key từ secret manager hoặc secret volume, không commit private key vào Git.
- Key ID phải ổn định và không trùng với key khác.
- Dùng cùng cấu hình token issuer giữa các replica trong một auth deployment.

Tài liệu Backstage yêu cầu private key ở định dạng PKCS#8 và public key ở định dạng SPKI. Có thể dùng OpenSSL để tạo cặp ES256:

```bash
openssl ecparam -name prime256v1 -genkey -out private.ec.key
openssl pkcs8 -topk8 -inform PEM -outform PEM -nocrypt -in private.ec.key -out private.key
openssl ec -inform PEM -outform PEM -pubout -in private.key -out public.key
```

Đây là ví dụ tạo key cho môi trường kiểm soát. Trong production, tạo và quản lý key theo quy trình secrets/key management của tổ chức.

### 8.2 Xoay signing key

Khi xoay key, các verifier cần biết public key mới trước khi token được ký bằng key đó.

Một quy trình an toàn:

1. Phân phối public key mới đến tất cả replica/verifier trong key list, nhưng vẫn giữ key cũ là key ký hiện tại.
2. Xác minh các replica đều đọc được key mới.
3. Đưa key mới lên đầu danh sách để bắt đầu ký token mới.
4. Giữ public key cũ trong danh sách trong thời gian token cũ còn hiệu lực.
5. Sau khi hết thời hạn token và không còn consumer cần key cũ, loại key cũ khỏi key set.

Đừng xoay key bằng cách tạo một cặp mới riêng cho từng pod.

### 8.3 OAuth refresh cookie và auth provider configuration

Trong OAuth flow mặc định, auth backend có thể lưu refresh token của provider trong HTTP-only cookie được giới hạn theo provider. Browser gửi cookie khi gọi endpoint refresh tương ứng.

Vì load balancer có thể đưa request refresh tới replica bất kỳ, các replica của auth backend cần cùng:

- auth.environment.
- Provider ID và provider configuration.
- Client ID, client secret và callback URL.
- Public origin/base URL được cấu hình cho provider.
- Signing key set của Backstage token.
- Các session secrets mà provider yêu cầu.

Một số provider dùng auth.session.secret để ký hoặc mã hóa cookie session. Nếu provider đang dùng yêu cầu cấu hình này, phải cấp cùng secret cho các replica tham gia xử lý flow.

Ví dụ:

```yaml
auth:
  environment: production
  session:
    secret: ${AUTH_SESSION_SECRET}
  providers:
    auth0:
      production:
        clientId: ${AUTH_AUTH0_CLIENT_ID}
        clientSecret: ${AUTH_AUTH0_CLIENT_SECRET}
        domain: ${AUTH_AUTH0_DOMAIN}
```

Không phải mọi provider đều dùng Express session middleware hoặc auth.session.secret. Đọc tài liệu của provider cụ thể và xác định liệu nó có cần session store dùng chung hay affinity khi thực hiện callback. Một secret ký cookie không tự biến một in-memory session store thành shared storage.

### 8.4 Sticky session có cần thiết không?

Với backend stateless, JWT signing key nhất quán và trạng thái cần thiết đã nằm trong shared services, load balancer thường có thể phân phối request giữa các replica mà không cần sticky session.

Session affinity chỉ nên được thêm khi một thành phần cụ thể thực sự giữ state cục bộ và tài liệu/provider implementation yêu cầu. Nó không sửa được các vấn đề sau:

- Mỗi pod có signing key khác nhau.
- Scaffolder task state nằm trong RAM.
- Scheduler không phối hợp qua shared store.
- Workspace chỉ tồn tại trên filesystem của một pod.
- Auth configuration không đồng nhất.

Nếu custom auth provider dùng server-side session, hãy kiểm tra session store, cookie signing secret và callback flow khi request bị chuyển sang pod khác.

### 8.5 Offline sessions là một feature riêng

Backstage có tính năng offline access cho các client như Backstage CLI và MCP clients. Khi client yêu cầu offline_access và feature được bật, refresh token thuộc một offline session được lưu trong auth backend database.

Feature này tắt theo mặc định:

```yaml
auth:
  experimentalRefreshToken:
    enabled: true
    tokenLifetime: 30 days
    maxRotationLifetime: 1 year
    maxTokensPerUser: 20
```

Khi bật, mọi auth backend replica cần dùng chung auth database để đọc và cập nhật session state. Revocation ngăn client xin token mới; các access token đã phát hành vẫn còn hiệu lực đến khi hết hạn.

Không nhầm offline session của CLI/MCP với cookie refresh token của OAuth provider trong browser. Chúng là hai cơ chế khác nhau.

## 9. Load balancer, ingress và health probes

Load balancer cần phân phối traffic tới các pod đang sẵn sàng. Không đưa pod mới khởi động hoặc đang shutdown vào pool nhận request.

Backstage cung cấp hai health endpoints:

- /.backstage/health/v1/readiness: backend đã sẵn sàng phục vụ traffic.
- /.backstage/health/v1/liveness: process backend còn sống.

Ví dụ Kubernetes probes:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: backstage
spec:
  replicas: 3
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
  selector:
    matchLabels:
      app: backstage
  template:
    metadata:
      labels:
        app: backstage
    spec:
      terminationGracePeriodSeconds: 45
      containers:
        - name: backstage
          image: registry.example.com/devops-backstage:1.0.0
          ports:
            - name: backend
              containerPort: 7007
          readinessProbe:
            httpGet:
              path: /.backstage/health/v1/readiness
              port: backend
            periodSeconds: 10
            failureThreshold: 3
          livenessProbe:
            httpGet:
              path: /.backstage/health/v1/liveness
              port: backend
            periodSeconds: 20
            failureThreshold: 3
          resources:
            requests:
              cpu: 500m
              memory: 1Gi
            limits:
              cpu: "2"
              memory: 2Gi
```

Thông số CPU, memory, timeout và termination grace ở đây chỉ là ví dụ. Đo mức tiêu thụ thật của Catalog processing, Scaffolder actions và các plugin đang cài trước khi chọn production limits.

Service nội bộ có thể phân phối tới các pod có label app: backstage:

```yaml
apiVersion: v1
kind: Service
metadata:
  name: backstage
spec:
  selector:
    app: backstage
  ports:
    - name: http
      port: 80
      targetPort: backend
```

### 9.1 Rolling update

Với rolling update:

- Readiness probe phải chỉ báo healthy khi backend thực sự sẵn sàng.
- Pod cũ cần đủ thời gian hoàn tất request đang xử lý hoặc shutdown theo lifecycle.
- Task dài phải có recovery hoặc cơ chế xử lý interruption.
- Schema database phải tương thích với code cũ và mới trong thời gian rollout.
- Tất cả pod phải nhận cùng config và key material trước khi traffic chuyển sang chúng.

Không dùng liveness probe để restart pod chỉ vì database tạm thời chậm nếu điều đó làm cả cụm đồng loạt restart. Readiness và liveness phục vụ hai mục đích khác nhau.

### 9.2 Pod disruption budget

Có thể dùng PodDisruptionBudget để giới hạn số pod bị gián đoạn cùng lúc:

```yaml
apiVersion: policy/v1
kind: PodDisruptionBudget
metadata:
  name: backstage
spec:
  minAvailable: 2
  selector:
    matchLabels:
      app: backstage
```

PDB hỗ trợ các voluntary disruptions như node drain. Nó không thay thế khả năng chịu lỗi của database hoặc availability zone.

## 10. Đồng nhất cấu hình giữa các replica

Một deployment có thể có nhiều pod nhưng phải đại diện cho cùng một phiên bản backend và cùng cấu hình logic.

| Thành phần | Yêu cầu |
|---|---|
| Container image | Cùng build/version trong một rollout |
| Plugin set | Cùng plugin IDs và module registrations |
| Static config | Cùng provider URLs, feature flags và backend settings |
| Database | Cùng PostgreSQL cluster/logical plugin databases |
| Scheduler | Cùng task IDs, frequency, timeout và scope |
| Scaffolder | Cùng action registry, task recovery và workspace provider |
| Auth | Cùng provider IDs, auth.environment, key set và session secrets cần thiết |
| External storage | Cùng bucket/container và quyền truy cập tương ứng |

Không dùng hostname pod hoặc replica index làm một phần của scheduler task ID. Nếu mỗi pod đăng ký task ID khác nhau, framework sẽ coi đó là các task riêng biệt.

Nếu có nhu cầu chạy một nhóm plugin ở backend khác, hãy chuyển sang mô hình backend splitting và cấu hình routing rõ ràng. Đừng để một số replica vô tình thiếu plugin hoặc dùng version khác với các replica còn lại.

## 11. Scale và giám sát theo workload

Tăng replica chỉ hữu ích khi bottleneck nằm ở năng lực xử lý backend. Hãy theo dõi các tín hiệu:

| Tín hiệu | Ý nghĩa có thể có | Hành động |
|---|---|---|
| API latency tăng | Backend CPU, database hoặc provider chậm | Phân tích trace và query latency |
| Catalog processing backlog | Ingestion không theo kịp nguồn | Kiểm tra provider, scheduler và database |
| Scaffolder queue age tăng | Thiếu worker hoặc action chạy lâu | Kiểm tra task duration, worker errors và provider rate limits |
| PostgreSQL connections gần giới hạn | Tổng pool của nhiều replica quá lớn | Giảm pool hoặc tăng DB capacity |
| Scheduler task thường timeout | Timeout quá ngắn hoặc task bị nghẽn | Kiểm tra runtime, timeout và provider |
| Pod restart liên tục | Lỗi startup, memory limit hoặc liveness quá nhạy | Đọc logs, events và probe results |
| Login mất sau restart | Signing keys hoặc provider session config không ổn định | Kiểm tra key store và auth provider |

Backstage cung cấp các metric như:

- catalog.processed.entities.count.
- catalog.processing.duration.
- scaffolder.task.count.
- scaffolder.task.duration.

Tên metric có thể thay đổi theo plugin và version. Hãy theo dõi cả metrics, structured logs, traces và PostgreSQL connection/pool metrics.

## 12. Kiểm thử tính nhất quán giữa các replica

Một test chỉ gửi request nhiều lần qua load balancer chưa đủ. Cần chủ động chứng minh state được chia sẻ và failover hoạt động.

### 12.1 Kiểm tra database và Catalog

1. Đăng ký hoặc cập nhật một entity qua replica A.
2. Đọc entity đó qua replica B.
3. Restart replica A.
4. Đọc lại entity qua replica C.
5. Xác minh kết quả giống nhau và không có bản ghi trùng.

### 12.2 Kiểm tra scheduler

1. Chạy ba replica.
2. Đăng ký một scheduled task global.
3. Quan sát log có replica ID hoặc instance ID.
4. Chờ nhiều chu kỳ và xác minh một lần chạy cho mỗi cadence.
5. Chuyển task sang local trong test riêng.
6. Xác minh mỗi replica đều thực thi task local.
7. Kill replica đang chạy task global và quan sát worker khác tiếp nhận sau timeout/recovery phù hợp.

### 12.3 Kiểm tra Scaffolder recovery

1. Chạy template có ít nhất ba steps.
2. Cho step đầu tạo một resource bên ngoài bằng idempotency key.
3. Dừng pod đang xử lý task sau khi step đầu hoàn tất.
4. Đợi heartbeat stale theo cấu hình.
5. Quan sát task được khôi phục ở replica còn lại.
6. Xác minh step đã hoàn thành không gây duplicate side effect.
7. Nếu workflow cần file, xác minh workspace được khôi phục từ workspace provider.
8. Kiểm tra task logs, outputs và trạng thái cuối cùng.

### 12.4 Kiểm tra phiên đăng nhập

1. Đăng nhập qua auth provider.
2. Gửi request để token được phát hành qua replica A.
3. Gửi request tiếp theo tới replica B.
4. Thực hiện refresh token qua replica C.
5. Restart một auth replica.
6. Thực hiện refresh lại và xác minh user không bị sign out ngoài dự kiến.
7. Kiểm tra token được xác minh bởi các backend plugins.
8. Thử key rotation với cả token cũ và token mới.

Nếu có custom auth provider dùng server-side session, kiểm tra callback và refresh khi hai request đi qua hai pod khác nhau.

## 13. Quy trình triển khai một phiên bản mới

Một quy trình rollout có kiểm soát:

1. Build một container image cố định và gắn version.
2. Kiểm tra app config, plugin registrations và secret references.
3. Chuẩn bị database migration tương thích với rollout.
4. Phân phối auth key set và session secrets cần thiết tới các replica.
5. Deploy một replica canary hoặc nhóm nhỏ.
6. Kiểm tra readiness, database connection, scheduler registration và Scaffolder queue.
7. Kiểm tra sign-in, refresh và API request.
8. Mở rộng rollout tới các replica còn lại.
9. Theo dõi error rate, latency, task failures và database connections.
10. Giữ khả năng rollback image; chỉ rollback code nếu schema mới vẫn tương thích.

Với thay đổi signing keys, thực hiện quy trình key rotation riêng. Với thay đổi plugin schema, không rollback code mới về code cũ nếu migration đã loại bỏ dữ liệu hoặc cột mà code cũ cần.

## 14. Troubleshooting khi chạy nhiều replica

| Hiện tượng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Token hợp lệ ở pod A nhưng bị từ chối ở pod B | Signing keys không đồng nhất | Dùng key store chung và kiểm tra public key set |
| User bị sign out sau restart | Key tự sinh thay đổi hoặc provider session state mất | Cấu hình static key store và kiểm tra session provider |
| OAuth callback lỗi ngẫu nhiên | Provider session/config khác nhau giữa pod hoặc custom session store không chia sẻ | Đồng nhất config; kiểm tra provider-specific session requirements |
| Scaffolder task đứng ở processing | Worker chết, stale timeout hoặc database không sẵn sàng | Bật task recovery và theo dõi heartbeat |
| Task chạy lại và tạo tài nguyên trùng | Action không idempotent | Thêm idempotency key/checkpoint |
| Task resume nhưng thiếu file | Workspace chưa được persist | Cài và cấu hình workspace provider |
| Scheduled job chạy nhiều lần | Đặt scope local hoặc đăng ký task ID khác nhau | Dùng global và task ID ổn định |
| Scheduled job không chạy | Task timeout, worker lỗi hoặc task không được đăng ký | Kiểm tra scheduler endpoint và logs |
| Database connection exhausted | Tổng pool vượt giới hạn PostgreSQL | Tính pool theo số replica và plugin |
| Pod mới không nhận traffic | Readiness chưa healthy | Kiểm tra startup, database và health endpoint |
| Rolling update làm lỗi task | Pod shutdown trước khi task kết thúc hoặc task không recovery | Graceful shutdown, idempotency và recovery |
| Mỗi replica thấy Catalog khác nhau | Database không dùng chung hoặc plugin config khác nhau | Xác minh DB endpoint, schema và image |
| Một pod xử lý quá nhiều task | Concurrency hoặc workload không cân bằng | Điều chỉnh capacity, replica và giới hạn provider |

## 15. Bài thực hành: chạy DEVOPS_BACKSTAGE với ba replica

### Bối cảnh

Portal nội bộ có Catalog, Scaffolder, TechDocs, Auth và plugin deployment. Mục tiêu là chạy ba replica trên Kubernetes, chịu được một pod restart, chỉ chạy một Catalog refresh toàn cục mỗi chu kỳ, phục hồi Scaffolder task và giữ phiên đăng nhập khi request đi qua replica khác.

### Phần A — Chuẩn bị state dùng chung

1. Tạo PostgreSQL production bên ngoài Backstage Deployment.
2. Cấu hình mọi replica dùng cùng database host và credentials.
3. Tính connection budget theo số replica và plugin pools.
4. Tạo bucket dùng chung cho Scaffolder workspace nếu template cần file qua restart.
5. Chuẩn bị secret manager entries cho database, auth provider và signing keys.

### Phần B — Cấu hình scheduler

1. Đăng ký Catalog refresh bằng coreServices.scheduler.
2. Dùng task ID ổn định.
3. Đặt scope global.
4. Chọn frequency và timeout theo thời gian chạy thực tế.
5. Quan sát scheduler tasks endpoint.
6. Xác minh không có duplicate run khi ba replica cùng hoạt động.

### Phần C — Cấu hình Scaffolder

1. Bật scaffolder.taskRecovery.enabled.
2. Chọn staleTimeout.
3. Cài workspace provider external nếu template cần file sau restart.
4. Thiết kế action idempotent.
5. Giới hạn concurrency theo CPU, database và SCM rate limits.
6. Kill một pod trong khi task đang chạy và xác minh task tiếp tục.

### Phần D — Cấu hình authentication

1. Tạo một signing key pair theo quy trình quản lý key.
2. Cấu hình static auth.keyStore cho các auth replicas.
3. Cấp cùng provider configuration cho mọi replica.
4. Nếu provider yêu cầu auth.session.secret, cấp cùng secret.
5. Kiểm tra callback và refresh qua các pod khác nhau.
6. Kiểm thử key rotation với token còn hiệu lực.

### Phần E — Cấu hình Kubernetes

1. Tạo Deployment với replicas: 3.
2. Tạo Service phân phối traffic tới pod ready.
3. Thêm readiness và liveness probes.
4. Cấu hình rolling update.
5. Thêm resource requests/limits.
6. Thêm PDB để hỗ trợ node maintenance.
7. Kiểm tra logs, metrics và database pool sau rollout.

### Phần F — Diễn tập failover

1. Đăng nhập và lưu trạng thái kiểm thử.
2. Gửi request qua nhiều replica.
3. Dừng một pod.
4. Xác minh load balancer không gửi request mới tới pod đó.
5. Xác minh Catalog và task state vẫn đọc được.
6. Xác minh scheduler task tiếp tục được thực thi.
7. Xác minh Scaffolder task được phục hồi nếu đang chạy.
8. Xác minh phiên đăng nhập vẫn refresh được.
9. Khôi phục pod và kiểm tra nó gia nhập pool sau readiness.

### Tiêu chí hoàn thành

- Ba replica chạy cùng image và cấu hình.
- Mọi replica dùng chung PostgreSQL.
- Database connection pool nằm trong giới hạn.
- Scheduler global chỉ chạy một invocation tại một thời điểm.
- Local task được hiểu rõ là chạy trên từng replica.
- Scaffolder task recovery hoạt động sau pod restart.
- Workspace được persist nếu workflow phụ thuộc vào file.
- Custom actions an toàn khi được retry.
- Auth JWT signing keys nhất quán giữa các replica.
- Provider session configuration nhất quán.
- Load balancer chỉ gửi traffic tới pod ready.
- Rolling update và pod failure không làm mất dữ liệu đã persist.
- Có dashboard và cảnh báo cho Catalog, Scaffolder, Scheduler, database và auth.

### Câu hỏi tự kiểm tra

1. Vì sao Backstage nhiều replica cần database dùng chung?
2. Vì sao SQLite in-memory không phù hợp cho production nhiều replica?
3. Khác nhau giữa Scheduler scope global và local là gì?
4. Vì sao task ID phải giống nhau giữa các replica?
5. Timeout scheduler quá ngắn có thể tạo ra vấn đề gì?
6. Scaffolder task recovery khôi phục những trạng thái nào?
7. Vì sao custom action phải idempotent?
8. Vì sao workspace provider là cấu hình riêng?
9. Vì sao mỗi replica cần cùng Backstage JWT signing key set?
10. Browser OAuth refresh cookie khác offline session của CLI/MCP thế nào?
11. Khi nào auth.session.secret phải giống nhau giữa các pod?
12. Vì sao sticky sessions không sửa được signing key không nhất quán?
13. Readiness probe khác liveness probe ra sao?
14. Làm thế nào ước lượng tổng PostgreSQL connections khi tăng replica?
15. Khi nào nên tách Catalog và Scaffolder thành backend deployments riêng?

## 16. Tài liệu tham khảo

- [Backstage — Scaling your deployment](https://backstage.io/docs/golden-path/deployment/scaling/)
- [Backstage — Scaling Backstage Deployments](https://backstage.io/docs/deployment/scaling/)
- [Backstage — Deploying with Kubernetes](https://backstage.io/docs/deployment/k8s/)
- [Backstage — Database Service](https://backstage.io/docs/backend-system/core-services/database/)
- [Backstage — Scheduler Service](https://backstage.io/docs/backend-system/core-services/scheduler/)
- [Backstage — Software Template Configuration and Task Recovery](https://backstage.io/docs/features/software-templates/configuration/)
- [Backstage — Authentication in Backstage and token issuers](https://backstage.io/docs/auth/)
- [Backstage — Auth0 provider and session configuration](https://backstage.io/docs/auth/auth0/provider/)
- [Backstage — OAuth and OpenID Connect](https://backstage.io/docs/auth/oauth/)
- [Backstage — Offline Access](https://backstage.io/docs/auth/offline-access/)
- [Backstage — Troubleshooting Auth](https://backstage.io/docs/auth/troubleshooting/)
- [Backstage — Monitoring your deployment](https://backstage.io/docs/golden-path/deployment/monitoring/)
- [Backstage — Threat Model](https://backstage.io/docs/overview/threat-model/)

> **Lưu ý phiên bản:** Scheduler APIs, Scaffolder task recovery/workspace providers, auth key store và health endpoints có thể thay đổi theo release. Đối chiếu package version và cấu hình provider đang triển khai. Các ví dụ Kubernetes trong bài là baseline để thiết kế, không thay thế việc đo tải, kiểm thử database failover, xác nhận session store của provider và diễn tập khôi phục. Bài này tập trung vào thiết kế vận hành nhiều replica; chưa thực hiện vòng Content QA chuyên môn.

