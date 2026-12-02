# Lựa chọn PostgreSQL cho triển khai production theo hướng dẫn hỗ trợ

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Giải thích vì sao PostgreSQL là lựa chọn cơ sở dữ liệu được Backstage ưu tiên cho production.
- Phân biệt PostgreSQL production với SQLite in-memory dùng trong phát triển và kiểm thử.
- Cài PostgreSQL driver và cấu hình backend.database.
- Quản lý database riêng theo plugin bằng Database Manager.
- Override connection, database name và pool settings cho từng plugin.
- Bảo vệ credentials, TLS và kết nối tới managed PostgreSQL.
- Hiểu trách nhiệm migration thuộc về từng backend plugin.
- Dùng DatabaseService và Knex để truy vấn dữ liệu an toàn.
- Tính toán connection pool theo số replica và số plugin.
- Chuẩn bị backup, restore, monitoring và kiểm tra trước khi phát hành.

## 1. Vì sao chọn PostgreSQL cho Backstage production?

Backstage lưu dữ liệu vận hành của nhiều backend plugin như Catalog, Auth, Scaffolder, Search và các plugin do tổ chức phát triển. Dữ liệu cần tồn tại qua các lần restart, hỗ trợ nhiều backend instance và có thể được backup, phục hồi khi xảy ra sự cố.

Tài liệu kiến trúc Backstage nêu hai database được kiểm thử chủ yếu:

| Database | Vai trò phù hợp |
| --- | --- |
| **PostgreSQL** | Database được ưu tiên cho production |
| **SQLite** | Chủ yếu dùng làm database in-memory cho mock, phát triển và kiểm thử |

Các biến thể MySQL được báo cáo là có thể hoạt động thông qua Knex, nhưng chưa được kiểm thử đầy đủ như PostgreSQL. Vì vậy, khi triển khai Backstage production theo hướng dẫn hỗ trợ chính thức, nên chọn PostgreSQL. [Architecture Overview](https://backstage.io/docs/next/overview/architecture-overview/)

SQLite in-memory mất dữ liệu khi process khởi động lại. Nó hữu ích để chạy nhanh một Backstage app cục bộ, nhưng không phù hợp làm kho dữ liệu bền vững cho production. [Database](https://backstage.io/docs/getting-started/config/database/)

## 2. Kiến trúc database trong Backstage

Backstage cung cấp DatabaseService cho backend plugin thông qua core service coreServices.database. Service trả về một Knex client đã được cấu hình theo app-config.yaml.

Database Manager tạo logical database riêng cho từng plugin. Theo mặc định, tên database có dạng:

**backstage_plugin_ + pluginId**

Ví dụ:

| Plugin ID | Database mặc định |
| --- | --- |
| auth | backstage_plugin_auth |
| catalog | backstage_plugin_catalog |
| scaffolder | backstage_plugin_scaffolder |
| search | backstage_plugin_search |
| deployment | backstage_plugin_deployment |

Các database này có thể nằm trên cùng một PostgreSQL server hoặc cluster. Việc tách logical database giúp plugin quản lý schema và migration độc lập, tránh xung đột tên bảng và giảm sự phụ thuộc trực tiếp giữa các plugin. [Configuring Plugin Databases](https://backstage.io/docs/tutorials/configuring-plugin-databases/)

~~~mermaid
flowchart TD
    APP[Backstage Backend]
    APP --> DM[Database Manager]
    DM --> AUTH[Auth Database]
    DM --> CAT[Catalog Database]
    DM --> SCAF[Scaffolder Database]
    DM --> SEARCH[Search Database]
    DM --> CUSTOM[Custom Plugin Database]
    AUTH --> PG[(PostgreSQL)]
    CAT --> PG
    SCAF --> PG
    SEARCH --> PG
    CUSTOM --> PG
~~~

Tách database theo plugin không có nghĩa mỗi plugin bắt buộc phải có một PostgreSQL server riêng. Một PostgreSQL instance có thể phục vụ nhiều plugin databases. Hạ tầng, quyền truy cập và khả năng mở rộng có thể được quản lý tập trung.

## 3. Cài PostgreSQL driver

Backend package cần PostgreSQL driver pg:

~~~bash
yarn --cwd packages/backend add pg
~~~

Chỉ cần cài driver cho loại database thực sự được dùng. Nếu toàn bộ plugin dùng PostgreSQL thì pg là driver cần thiết. Không cần cài better-sqlite3 cho production trừ khi một plugin cụ thể được cấu hình dùng SQLite. [Configuring Plugin Databases](https://backstage.io/docs/tutorials/configuring-plugin-databases/)

Sau khi cài, kiểm tra dependency đã được lưu trong packages/backend/package.json và lockfile được cập nhật trong cùng thay đổi triển khai.

## 4. Cấu hình PostgreSQL cơ bản

Backstage đọc cấu hình database từ backend.database trong app-config.yaml hoặc file cấu hình tương ứng của môi trường.

Ví dụ cấu hình chung:

~~~yaml
backend:
  database:
    client: pg
    connection:
      host: ${POSTGRES_HOST}
      port: ${POSTGRES_PORT}
      user: ${POSTGRES_USER}
      password: ${POSTGRES_PASSWORD}
~~~

Các biến môi trường có ý nghĩa:

| Biến | Ý nghĩa |
| --- | --- |
| POSTGRES_HOST | DNS hoặc địa chỉ của PostgreSQL endpoint |
| POSTGRES_PORT | Cổng PostgreSQL, thường là 5432 |
| POSTGRES_USER | Database user mà Backstage sử dụng |
| POSTGRES_PASSWORD | Mật khẩu database user |

Ví dụ này dùng chung một PostgreSQL endpoint. Database Manager sẽ tạo database theo từng plugin nếu quyền và môi trường cho phép. Không bắt buộc khai báo một database name chung vì tên logical database được quản lý theo plugin. [Database](https://backstage.io/docs/getting-started/config/database/)

Không commit mật khẩu thật vào Git. Hãy inject environment variables từ secret manager, Kubernetes Secret, hệ thống quản lý secrets của CI/CD hoặc cơ chế secret injection mà nền tảng triển khai đang sử dụng.

## 5. Database riêng cho từng plugin

Database Manager sử dụng cấu hình gốc làm mặc định cho các plugin. Có thể override database name hoặc connection tại backend.database.plugin, với khóa con là plugin ID.

### 5.1. Đổi database name cho một plugin

Ví dụ dùng tên database do đội vận hành cấp cho plugin Auth:

~~~yaml
backend:
  database:
    client: pg
    connection:
      host: ${POSTGRES_HOST}
      port: ${POSTGRES_PORT}
      user: ${POSTGRES_USER}
      password: ${POSTGRES_PASSWORD}
    plugin:
      auth:
        connection:
          database: backstage_auth_prod
~~~

Trong ví dụ này, Auth dùng database backstage_auth_prod; các plugin khác tiếp tục dùng tên mặc định theo prefix.

### 5.2. Đổi prefix database

Khi nhiều Backstage deployment dùng chung một PostgreSQL instance hoặc cluster, có thể đổi prefix để tách namespace:

~~~yaml
backend:
  database:
    client: pg
    connection:
      host: ${POSTGRES_HOST}
      port: ${POSTGRES_PORT}
      user: ${POSTGRES_USER}
      password: ${POSTGRES_PASSWORD}
    prefix: portal_prod_
~~~

Với prefix này, Catalog có thể dùng portal_prod_catalog, Auth dùng portal_prod_auth. Chọn prefix ổn định và gắn với môi trường hoặc deployment để tránh hai Backstage instance vô tình trỏ tới cùng database.

### 5.3. Connection riêng theo plugin

Có thể cấu hình từng plugin dùng database, user hoặc credential riêng:

~~~yaml
backend:
  database:
    client: pg
    connection: postgresql://base_user:${BASE_DB_PASSWORD}@postgres.internal:5432
    plugin:
      auth:
        connection: postgresql://auth_user:${AUTH_DB_PASSWORD}@postgres.internal:5432/backstage_auth
      catalog:
        connection: postgresql://catalog_user:${CATALOG_DB_PASSWORD}@postgres.internal:5432/backstage_catalog
~~~

Đây là lựa chọn hữu ích khi hạ tầng được tạo bằng Terraform, CloudFormation hoặc một nền tảng managed database và mỗi plugin được cấp database credentials khác nhau. Nếu dùng URI, cần URL-encode mật khẩu có ký tự đặc biệt như @, :, / hoặc #; cấu hình connection dạng object thường dễ quản lý hơn.

Khi một plugin có cấu hình client khác với client gốc, connection config của plugin được sử dụng nguyên vẹn thay vì kế thừa cấu hình PostgreSQL gốc. Nếu client không thay đổi, cấu hình riêng có thể được mở rộng từ cấu hình chung theo quy tắc của Database Manager.

### 5.4. Dùng PostgreSQL cho hầu hết plugin, SQLite cho một plugin đặc biệt

Backstage cho phép override client ở cấp plugin. Ví dụ dưới đây minh họa khả năng cấu hình; với production, chỉ dùng SQLite nếu plugin đó thực sự không cần dữ liệu bền vững:

~~~yaml
backend:
  database:
    client: pg
    connection:
      host: ${POSTGRES_HOST}
      port: ${POSTGRES_PORT}
      user: ${POSTGRES_USER}
      password: ${POSTGRES_PASSWORD}
    plugin:
      local-demo:
        client: better-sqlite3
        connection: ':memory:'
~~~

Không dùng cấu hình in-memory cho dữ liệu cần tồn tại sau restart. [Configuring Plugin Databases](https://backstage.io/docs/tutorials/configuring-plugin-databases/)

## 6. Quản lý database khi tài khoản không có quyền CREATE DATABASE

Trong môi trường production, database administrator có thể tạo database bằng Terraform hoặc quy trình provisioning riêng. Tài khoản runtime của Backstage thường được giới hạn quyền, không có quyền tạo database mới.

Khi credential trong cấu hình từng plugin không có quyền tạo database, cần:

1. Tạo trước database cho từng plugin.
2. Đảm bảo database name khớp với backend.database.plugin, khóa plugin ID và trường connection.database.
3. Cấp quyền connect và quyền thao tác schema cần thiết cho database user.
4. Cấp quyền đọc metadata database để Database Manager có thể kiểm tra database tồn tại nếu cấu hình yêu cầu.
5. Xác nhận Backstage không phải tạo database mới lúc khởi động.

Theo hướng dẫn Backstage, nếu dùng credentials theo plugin vì tài khoản gốc không có quyền tạo database, database phải tồn tại trước khi service khởi động. Database service sẽ sử dụng database đã có, không tự tạo database đó bằng credential thiếu quyền. Với PostgreSQL, tài liệu hướng dẫn nêu quyền đọc catalog pg_database có thể cần thiết trong một số cấu hình kiểm tra tồn tại:

~~~sql
GRANT SELECT ON pg_database TO backstage_runtime;
~~~

Chỉ cấp quyền cần thiết cho role vận hành và xác nhận lại theo chính sách bảo mật PostgreSQL của tổ chức. [Configuring Plugin Databases](https://backstage.io/docs/tutorials/configuring-plugin-databases/)

## 7. Bảo vệ kết nối và credentials

Database production chứa dữ liệu Catalog, identity, trạng thái tác vụ và dữ liệu plugin. Kết nối cần được mã hóa và credential phải được quản lý như secret.

### 7.1. TLS và xác minh chứng chỉ

Khi PostgreSQL nằm ngoài host hoặc cluster chạy Backstage, bật TLS và xác minh chứng chỉ server. Với dịch vụ managed PostgreSQL, dùng CA bundle chính thức của nhà cung cấp.

Ví dụ cấu hình SSL của node-postgres:

~~~yaml
backend:
  database:
    client: pg
    connection:
      host: ${POSTGRES_HOST}
      port: ${POSTGRES_PORT}
      user: ${POSTGRES_USER}
      password: ${POSTGRES_PASSWORD}
      ssl:
        rejectUnauthorized: true
        ca:
          $file: /etc/backstage/certs/postgres-ca.pem
~~~

Đường dẫn CA phải tồn tại bên trong container hoặc runtime Backstage. Không đặt rejectUnauthorized: false như một cách xử lý nhanh lỗi chứng chỉ production, vì khi đó client không xác minh danh tính server.

### 7.2. Tách runtime credentials khỏi provisioning credentials

Database Manager có thể cần quyền tạo database khi bootstrap. Runtime plugin chỉ cần quyền sử dụng database và schema của chính nó. Nếu hạ tầng yêu cầu least privilege:

- Dùng tài khoản provisioning để tạo database và role.
- Dùng tài khoản runtime với quyền connect và quyền DDL/DML cần thiết trong database tương ứng.
- Cấu hình connection riêng theo plugin khi cần credential tách biệt.
- Không dùng PostgreSQL superuser cho Backstage runtime.

Migrations có thể cần quyền tạo bảng, index và thay đổi schema. Hãy quyết định rõ migration sẽ chạy bằng runtime role hay một migration role riêng trong pipeline.

### 7.3. Managed PostgreSQL và IAM authentication

Tài liệu cấu hình Backstage có hướng dẫn kết nối PostgreSQL managed service bằng các loại connection đặc thù. Những lựa chọn này có thể giúp tránh mật khẩu tĩnh:

| Nền tảng | Cơ chế cấu hình |
| --- | --- |
| AWS RDS | type rds, region, IAM authentication và SSL CA bundle |
| Google Cloud SQL | type cloudsql với instance connection name và Cloud IAM |
| Azure Database for PostgreSQL | type azure với token credential và cơ chế renewal |

Ví dụ AWS RDS IAM:

~~~yaml
backend:
  database:
    client: pg
    connection:
      type: rds
      region: ap-southeast-1
      ssl:
        ca:
          $file: /etc/backstage/certs/rds-ca-bundle.pem
      host: ${POSTGRES_HOST}
      port: ${POSTGRES_PORT}
      user: ${POSTGRES_USER}
~~~

Với IAM authentication, PostgreSQL user cần được cấu hình role rds_iam tương ứng trên RDS. Kết nối phải dùng TLS và CA bundle để xác minh server. Không thêm password tĩnh vào cấu hình nếu connector đang cấp token ngắn hạn.

Các thuộc tính type và token credential phụ thuộc connector và phiên bản Backstage đang dùng. Đối chiếu hướng dẫn của provider trước khi áp dụng cho môi trường thực tế. [Database: AWS, Google Cloud và Azure](https://backstage.io/docs/getting-started/config/database/)

## 8. Connection pool và giới hạn kết nối

Mỗi plugin gọi database.getClient() sẽ nhận một Knex connection pool riêng. Khi Backstage có nhiều plugin và nhiều backend replicas, tổng số kết nối có thể tăng nhanh.

Có thể cấu hình pool mặc định cho các plugin:

~~~yaml
backend:
  database:
    client: pg
    connection:
      host: ${POSTGRES_HOST}
      port: ${POSTGRES_PORT}
      user: ${POSTGRES_USER}
      password: ${POSTGRES_PASSWORD}
    knexConfig:
      pool:
        min: 0
        max: 5
        idleTimeoutMillis: 30000
~~~

Backstage Database Service cho phép cấu hình Knex pool tại backend.database.knexConfig, và override theo plugin tại backend.database.plugin, với khóa con là plugin ID và trường knexConfig. Ví dụ trên giới hạn tối đa 5 connections cho mỗi pool của plugin theo cấu hình chung.

### 8.1. Ước tính tổng kết nối

Khi sizing PostgreSQL, ước tính tổng kết nối theo công thức:

\[
Connections_{max} \approx Replicas \times
\sum_{plugin=1}^{n} PoolMax_{plugin}
\]

Ví dụ Backstage chạy 3 replicas, có 8 plugin hoạt động và mỗi plugin có pool max 5:

\[
3 \times 8 \times 5 = 120
\]

Con số này là mức trần lý thuyết nếu mọi pool cùng đạt max. Cần cộng thêm kết nối từ migration jobs, monitoring, admin tools và các dịch vụ khác dùng chung PostgreSQL.

Không tăng pool.max chỉ để xử lý lỗi timeout. Trước tiên cần kiểm tra query chậm, connection leak, thời gian giữ transaction và giới hạn max_connections của PostgreSQL.

### 8.2. Idle connections và keepalive

PostgreSQL và MySQL pools mặc định có min: 0 theo khuyến nghị của Knex. Database Service không gửi truy vấn định kỳ để giữ các pool idle hoạt động; Knex có thể đóng kết nối idle sau timeout và mở lại khi cần.

Nếu môi trường database hoặc network yêu cầu giữ kết nối hoạt động, có thể bật:

~~~yaml
backend:
  database:
    keepalive: true
~~~

keepalive mặc định là false. Chỉ bật khi có lý do vận hành cụ thể, vì giữ kết nối idle làm tăng số session tồn tại trên PostgreSQL. [Database Service](https://github.com/backstage/backstage/blob/master/docs/backend-system/core-services/database.md)

### 8.3. Override pool cho plugin nặng

Một plugin đọc nhiều dữ liệu có thể cần pool khác với các plugin còn lại:

~~~yaml
backend:
  database:
    client: pg
    connection:
      host: ${POSTGRES_HOST}
      port: ${POSTGRES_PORT}
      user: ${POSTGRES_USER}
      password: ${POSTGRES_PASSWORD}
    knexConfig:
      pool:
        min: 0
        max: 5
    plugin:
      catalog:
        knexConfig:
          pool:
            min: 0
            max: 10
            idleTimeoutMillis: 30000
~~~

Khi tăng pool cho Catalog, hãy tính lại tổng kết nối của toàn bộ backend replicas. Mỗi plugin có pool riêng, nên không thể xem max là giới hạn chung cho toàn bộ Backstage instance.

## 9. Dùng DatabaseService trong backend plugin

Plugin không nên tự tạo connection bằng pg cho một database riêng nếu nhu cầu có thể được đáp ứng bằng core DatabaseService. Dùng service giúp operator quản lý connection, client và plugin database tập trung.

Khai báo dependency:

~~~ts
import {
  coreServices,
  createBackendPlugin,
} from '@backstage/backend-plugin-api';

export const deploymentPlugin = createBackendPlugin({
  pluginId: 'deployment',
  register(env) {
    env.registerInit({
      deps: {
        database: coreServices.database,
      },
      async init({ database }) {
        const client = await database.getClient();
        // Truyền client cho model/repository của plugin.
      },
    });
  },
});
~~~

getClient() trả về Knex client đã được cấu hình cho plugin. Tên database và pool được Database Manager chọn dựa trên pluginId cùng cấu hình runtime. [Database Service](https://github.com/backstage/backstage/blob/master/docs/backend-system/core-services/database.md)

### 9.1. Tách model khỏi HTTP route

Không nên viết SQL trực tiếp trong route handler. Tạo model hoặc repository để gom query và transaction:

~~~ts
import type { Knex } from 'knex';

export class DeploymentStore {
  constructor(private readonly db: Knex) {}

  async getByEntityRef(entityRef: string) {
    return this.db('deployment_snapshots')
      .where({ entity_ref: entityRef })
      .first();
  }
}
~~~

Route chỉ gọi model và chuyển kết quả thành HTTP response. Cách này giúp test query độc lập, tái sử dụng logic và dễ thay đổi schema hơn.

### 9.2. Dùng transaction cho thay đổi nhiều bảng

Nếu một nghiệp vụ cập nhật nhiều bảng, dùng transaction để bảo đảm các thay đổi thành công hoặc rollback cùng nhau:

~~~ts
await client.transaction(async trx => {
  await trx('deployment_snapshots')
    .where({ entity_ref: entityRef })
    .update({ status: 'healthy' });

  await trx('deployment_events').insert({
    entity_ref: entityRef,
    event_type: 'status-updated',
  });
});
~~~

Không giữ transaction mở trong khi chờ API bên ngoài hoặc thao tác chậm. Transaction dài giữ connection và lock lâu, làm giảm throughput và có thể gây deadlock.

## 10. Quản lý schema migrations

Backstage Database Service cung cấp Knex client, nhưng không tự quản lý migration schema cho plugin. Plugin chịu trách nhiệm định nghĩa và chạy migrations theo cách của mình. Các plugin tích hợp sẵn trong Backstage thường dùng Knex migrations. [Backend Plugins](https://backstage.io/docs/plugins/backend-plugin/)

### 10.1. Tổ chức thư mục migrations

Ví dụ:

~~~text
plugins/deployment-backend/
├── migrations/
│   ├── 20260101000000_init_deployment_snapshots.ts
│   └── 20260102000000_add_deployment_events.ts
└── src/
    ├── database/
    │   └── DeploymentStore.ts
    └── plugin.ts
~~~

Tên migration nên có timestamp hoặc thứ tự ổn định. Không sửa migration đã chạy trên production; tạo migration mới để thay đổi schema tiếp theo.

### 10.2. Chạy migrations lúc plugin khởi tạo

Ví dụ theo Database Service hiện hành:

~~~ts
import {
  coreServices,
  createBackendPlugin,
  resolvePackagePath,
} from '@backstage/backend-plugin-api';

export const deploymentPlugin = createBackendPlugin({
  pluginId: 'deployment',
  register(env) {
    env.registerInit({
      deps: {
        database: coreServices.database,
        logger: coreServices.logger,
      },
      async init({ database, logger }) {
        const client = await database.getClient();
        const migrationsDir = resolvePackagePath(
          '@internal/plugin-deployment-backend',
          'migrations',
        );

        if (!database.migrations?.skip) {
          await client.migrate.latest({
            directory: migrationsDir,
          });
        }

        logger.info('Deployment database is ready');
      },
    });
  },
});
~~~

database.migrations?.skip cho phép bỏ qua migration trong tình huống đặc biệt, chẳng hạn plugin chỉ kết nối database read-only. Không dùng tùy chọn này nếu schema cần được tạo hoặc nâng cấp trong quá trình triển khai.

### 10.3. Thay đổi schema theo hướng tương thích

Với hệ thống chạy nhiều backend replicas, một phiên bản mới có thể được triển khai trong khi instance cũ vẫn đang phục vụ request. Vì vậy, migration nên theo hướng expand-and-contract:

1. Thêm cột hoặc bảng mới mà code cũ vẫn hoạt động.
2. Deploy code mới có thể đọc/ghi cấu trúc mới.
3. Backfill dữ liệu theo batch nếu cần.
4. Chuyển hoàn toàn traffic sang code mới.
5. Xóa cột hoặc cấu trúc cũ trong một migration sau.

Tránh đổi tên hoặc xóa cột mà code đang chạy vẫn cần. Kiểm thử migration trên bản sao dữ liệu có kích thước gần production trước khi phát hành.

### 10.4. Migration và quyền database

Runtime role phải có đủ quyền cho migration nếu migration chạy lúc plugin startup. Nếu tổ chức dùng migration job riêng:

- Chạy migration bằng role được cấp quyền DDL.
- Runtime role chỉ giữ quyền DML cần thiết sau khi schema đã sẵn sàng.
- Đảm bảo migration job hoàn thành trước khi rollout code phụ thuộc schema mới.
- Không cho nhiều pipeline độc lập chạy migration không kiểm soát cùng lúc.

Knex có migration bookkeeping và lock để quản lý tiến trình migration, nhưng quy trình release vẫn cần bảo đảm thứ tự và khả năng rollback phù hợp.

## 11. Backup, restore và tính sẵn sàng

PostgreSQL production cần được vận hành như một dịch vụ dữ liệu quan trọng của Backstage.

### 11.1. Backup và point-in-time recovery

Chọn chiến lược backup theo RPO/RTO của tổ chức:

- Automated backup theo lịch.
- Point-in-time recovery nếu managed PostgreSQL hỗ trợ.
- Backup trước các migration lớn hoặc thay đổi schema rủi ro cao.
- Lưu backup ở vị trí tách biệt với database primary.
- Mã hóa backup và giới hạn người có quyền restore.

Backup chỉ có giá trị khi đã kiểm tra khả năng restore. Thực hiện diễn tập restore vào môi trường riêng và xác nhận Backstage có thể khởi động, plugin migrations không lỗi và dữ liệu quan trọng có thể đọc được.

### 11.2. High availability và failover

Với production cần uptime cao, dùng managed PostgreSQL HA hoặc cụm PostgreSQL có failover được kiểm thử. Backstage cần kết nối qua endpoint phù hợp với primary/writer khi plugin thực hiện ghi dữ liệu.

Sau failover, kiểm tra:

- Connection pool có phục hồi khi connection cũ bị đóng không.
- Backend có retry hợp lý cho lỗi kết nối tạm thời không.
- Transaction đang chạy có được xử lý lỗi an toàn không.
- Health/readiness có phản ánh tình trạng database không.
- Có cảnh báo khi connection exhaustion hoặc replication lag tăng không.

Không retry vô hạn các thao tác ghi nếu không biết thao tác trước đó đã commit hay chưa. Với thao tác có thể được gửi lại, thiết kế idempotency key hoặc kiểm tra trạng thái trước khi lặp.

### 11.3. Monitoring

Theo dõi tối thiểu:

| Chỉ số | Dấu hiệu cần quan sát |
| --- | --- |
| Active connections | Tiến gần giới hạn max_connections |
| Idle connections | Pool giữ nhiều connection không hoạt động |
| Connection wait/acquire time | Request chờ connection lâu |
| Query latency | Query chậm hoặc tăng đột biến |
| Lock waits/deadlocks | Transaction tranh chấp tài nguyên |
| Disk usage | Dung lượng database tăng nhanh |
| CPU, memory, IOPS | Database bị quá tải |
| Backup age/restore status | Backup không chạy hoặc chưa được kiểm tra |
| Replication lag | Replica chậm hơn primary |

Kết hợp database metrics với log backend plugin để biết plugin nào tạo nhiều query hoặc giữ connection lâu.

## 12. Lỗi thường gặp và cách xử lý

| Triệu chứng | Nguyên nhân thường gặp | Hướng xử lý |
| --- | --- | --- |
| ECONNREFUSED | Host/port sai, PostgreSQL chưa chạy hoặc network policy chặn | Kiểm tra endpoint, firewall, DNS và trạng thái database |
| password authentication failed | Sai username/password hoặc secret chưa được inject | Kiểm tra secret reference và database role |
| database does not exist | Database plugin chưa được tạo hoặc tên cấu hình sai | Kiểm tra prefix và cấu hình connection.database dưới backend.database.plugin theo plugin ID |
| permission denied to create database | Runtime credential không có quyền tạo database | Provision database trước và cấp quyền phù hợp |
| TLS certificate error | CA bundle sai hoặc chứng chỉ không được tin cậy | Cập nhật CA bundle và xác minh hostname |
| too many connections | Tổng pool của nhiều plugin/replica vượt giới hạn | Tính lại connection budget và giảm pool max |
| Query timeout | Query chậm, lock hoặc pool cạn | Xem query plan, lock và connection wait |
| Migration table/column missing | Migration chưa chạy hoặc chạy sai database | Kiểm tra migration directory và database plugin |
| Migration permission denied | Runtime role thiếu quyền DDL | Cấp quyền migration role hoặc chạy migration job |
| Data mất sau restart | Đang dùng SQLite in-memory | Chuyển sang PostgreSQL persistent storage |
| Plugin ghi nhầm database | Sai pluginId hoặc override connection | Kiểm tra plugin ID và cấu hình per-plugin |
| Pool không phục hồi sau failover | Connection cũ bị đóng hoặc retry không phù hợp | Kiểm tra pool, timeout và behavior của driver |

## 13. Checklist chọn PostgreSQL cho production

Trước khi đưa Backstage vào production, xác nhận:

- [ ] PostgreSQL version được nền tảng database hỗ trợ và có kế hoạch nâng cấp.
- [ ] Driver pg đã được cài trong backend package.
- [ ] backend.database.client đặt thành pg.
- [ ] Host, port và credentials lấy từ secret injection.
- [ ] TLS xác minh chứng chỉ server.
- [ ] Logical database cho plugin đã được provision hoặc Database Manager có quyền tạo.
- [ ] Database prefix không xung đột với deployment khác.
- [ ] Plugin-specific overrides khớp đúng pluginId.
- [ ] Runtime database role không phải superuser.
- [ ] Connection pool được sizing theo số replicas và plugin.
- [ ] Migrations có quy trình chạy, giám sát và rollback.
- [ ] Backup, restore và point-in-time recovery đã được thử.
- [ ] Monitoring cảnh báo connection exhaustion, query latency và disk usage.
- [ ] Failover đã được kiểm tra trong môi trường staging.

## 14. Quy trình triển khai tham khảo

1. **Provision PostgreSQL:** tạo instance hoặc managed cluster, database roles và network access.
2. **Chọn authentication:** password secret hoặc IAM-based authentication theo nhà cung cấp.
3. **Cài driver:** thêm pg vào backend package.
4. **Cấu hình Backstage:** khai báo backend.database.client là pg và connection.
5. **Tách database theo plugin:** dùng prefix mặc định hoặc cấu hình database riêng.
6. **Thiết lập quyền:** phân biệt provisioning role, migration role và runtime role.
7. **Cấu hình pool:** đặt max và idle timeout theo connection budget.
8. **Chạy staging:** xác nhận database được tạo, plugin khởi động và migrations hoàn tất.
9. **Kiểm thử phục hồi:** restart backend, failover database và restore backup.
10. **Phát hành production:** theo dõi metrics, log và migration status trong rollout.

## 15. Bài tập thực hành

### Bài tập A — Cấu hình PostgreSQL cho Backstage

Một Backstage app đang dùng SQLite in-memory. Bạn cần chuyển sang PostgreSQL.

Yêu cầu:

1. Cài pg trong backend package.
2. Viết backend.database với host, port, user và password từ environment variables.
3. Giải thích vì sao SQLite in-memory không phù hợp production.
4. Mô tả cách xác minh dữ liệu tồn tại sau khi restart backend.

### Bài tập B — Tách database theo plugin

Tổ chức có database names được cấp trước cho Auth, Catalog và Scaffolder.

Yêu cầu:

1. Cấu hình base PostgreSQL connection.
2. Override database name trong backend.database.plugin.
3. Đề xuất prefix cho hai môi trường staging và production.
4. Xác định quyền cần có khi database đã được provision sẵn.

### Bài tập C — Giới hạn connection pool

Backstage chạy 4 replicas và có 7 plugin sử dụng database. Mỗi plugin được cấu hình pool max bằng 6.

Yêu cầu:

1. Tính tổng kết nối tối đa lý thuyết.
2. Đề xuất cách giảm pool cho plugin ít tải.
3. Giải thích vai trò của idleTimeoutMillis.
4. Xác định các metrics cần theo dõi để tránh connection exhaustion.

### Bài tập D — Quản lý migration

Plugin Deployment cần thêm bảng deployment_events trong khi phiên bản cũ vẫn đang phục vụ request.

Yêu cầu:

1. Tạo migration thêm bảng mà không làm code cũ lỗi.
2. Mô tả quy trình expand-and-contract.
3. Xác định quyền database role cần cho migration.
4. Đề xuất cách triển khai migration trong môi trường nhiều replicas.

### Bài tập E — Thiết kế PostgreSQL production

Bạn cần triển khai Backstage trên Kubernetes với managed PostgreSQL.

Yêu cầu:

1. Chọn password-based hoặc IAM-based authentication.
2. Thiết kế TLS và CA bundle.
3. Xác định cách backup, restore và failover.
4. Tính connection budget theo số replicas và plugin.
5. Viết checklist kiểm tra trước khi phát hành production.

## 16. Ghi nhớ

PostgreSQL là database được Backstage ưu tiên cho production; SQLite in-memory phù hợp hơn với phát triển và kiểm thử. Cấu hình backend.database cung cấp connection mặc định, còn backend.database.plugin với khóa con là plugin ID cho phép tách database, credentials và pool theo plugin.

Backstage cung cấp DatabaseService và Knex client để plugin truy cập persistence theo cách thống nhất. Plugin vẫn chịu trách nhiệm schema migrations. Production cần quản lý secrets, TLS, database roles, connection pools, backup, restore, failover và monitoring như một phần của vận hành developer portal.

## Tài liệu chính thức để đối chiếu

- [Database — PostgreSQL setup](https://backstage.io/docs/getting-started/config/database/)
- [Configuring Plugin Databases](https://backstage.io/docs/tutorials/configuring-plugin-databases/)
- [Database Service](https://github.com/backstage/backstage/blob/master/docs/backend-system/core-services/database.md)
- [Backend Plugins — Making Use of a Database](https://backstage.io/docs/plugins/backend-plugin/)
- [Architecture Overview — Databases](https://backstage.io/docs/next/overview/architecture-overview/)
- [Knex Documentation](https://knexjs.org/guide/)
