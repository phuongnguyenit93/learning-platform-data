# Tổ chức cơ sở dữ liệu hoặc schema theo plugin

## 1. Mục tiêu và bối cảnh

Backstage có nhiều backend plugin cùng lưu dữ liệu: Catalog lưu entity và quan hệ, Auth lưu thông tin phục vụ xác thực, Scaffolder lưu task, còn plugin nội bộ có thể lưu release history, approval hoặc metadata vận hành. Nếu tất cả plugin tự tạo bảng trong cùng một vùng dữ liệu mà không có quy ước, tên bảng có thể xung đột, quyền truy cập khó giới hạn và migration của plugin này có thể ảnh hưởng plugin khác.

Backend System cung cấp `coreServices.database` để mỗi plugin nhận một Knex client gắn với cấu hình database của chính plugin đó. Database manager có thể phân vùng dữ liệu theo hai cách chính:

- **Database-per-plugin:** mỗi plugin dùng một logical database riêng. Đây là chế độ mặc định.
- **Schema-per-plugin:** nhiều plugin dùng chung một PostgreSQL database nhưng mỗi plugin có schema riêng.

Hai cách này tạo ranh giới lưu trữ theo plugin, giúp quản lý tên bảng, migration, connection và quyền vận hành rõ ràng hơn. Bài học thuộc chương **Lưu trữ và lịch tác vụ** của module DEVOPS_BACKSTAGE, tập trung vào việc chọn và cấu hình cách phân vùng dữ liệu.

Sau bài học, bạn có thể:

1. Phân biệt database, schema và table trong mô hình lưu trữ của Backstage.
2. Giải thích cách `DatabaseService` cung cấp Knex client riêng theo plugin.
3. Chọn giữa database-per-plugin và schema-per-plugin theo giới hạn hạ tầng.
4. Cấu hình database mặc định và override cho từng plugin.
5. Quản lý migration độc lập theo package/plugin.
6. Kiểm soát connection pool, quyền database và quy trình chuyển đổi an toàn.

## 2. Các lớp lưu trữ cần phân biệt

### 2.1. Database server, database, schema và table

Trong PostgreSQL, các khái niệm có quan hệ phân cấp:

| Thành phần | Vai trò | Ví dụ |
| --- | --- | --- |
| Server/cluster | Dịch vụ PostgreSQL quản lý kết nối và database | `postgres-prod.internal` |
| Database | Đơn vị chứa schema, table và các object khác | `backstage` |
| Schema | Namespace nhóm các object trong một database | `catalog`, `auth`, `scaffolder` |
| Table | Lưu các hàng dữ liệu theo cấu trúc | `entities`, `tasks`, `release_record` |

Database-per-plugin tạo các database logic khác nhau trên một server/cluster PostgreSQL dùng chung. Nó không bắt buộc mỗi plugin phải có một máy chủ database riêng.

Schema-per-plugin giữ một database và tạo namespace riêng cho từng plugin. Ví dụ schema `backstage_catalog` và `backstage_auth` có thể cùng nằm trong database `backstage`.

### 2.2. Vì sao phải phân vùng theo plugin?

Phân vùng dữ liệu mang lại một số lợi ích:

- **Tránh xung đột tên:** hai plugin có thể cùng dùng tên bảng `settings` mà không va chạm.
- **Quản lý migration độc lập:** plugin có thể tiến hóa schema mà không phải phối hợp migration của mọi plugin khác.
- **Giới hạn quyền:** DBA có thể cấp quyền theo database hoặc schema cho role tương ứng.
- **Cấu hình riêng:** mỗi plugin có thể dùng connection, database name hoặc pool settings riêng.
- **Vận hành dễ theo dõi:** biết dữ liệu thuộc plugin nào khi backup, kiểm tra dung lượng và điều tra sự cố.

Phân vùng database/schema là ranh giới lưu trữ và vận hành. Nó không thay thế authorization trong API, không tự động mã hóa dữ liệu và không bảo đảm mọi plugin đều không thể truy cập dữ liệu plugin khác nếu database role vẫn có quyền rộng.

### 2.3. Database service trong Backend System

`coreServices.database` là core service có scope theo plugin. Plugin khai báo dependency này trong `env.registerInit`, sau đó gọi `database.getClient()` để nhận Knex client.

```mermaid
flowchart TD
    B["Backstage backend instance"]
    B --> DM["Database manager"]
    DM --> C["backend.database config"]
    DM --> P1["DatabaseService: catalog"]
    DM --> P2["DatabaseService: auth"]
    DM --> P3["DatabaseService: release-insights"]
    P1 --> D1["Logical DB hoặc schema catalog"]
    P2 --> D2["Logical DB hoặc schema auth"]
    P3 --> D3["Logical DB hoặc schema release-insights"]
```

Plugin nhận client theo `pluginId` của nó. Trong chế độ database-per-plugin, client kết nối logical database được tạo/chọn cho plugin. Trong chế độ schema-per-plugin, client được cấu hình để thao tác trong schema tương ứng.

## 3. Database-per-plugin và schema-per-plugin

### 3.1. Database-per-plugin — chế độ mặc định

Mặc định, Backstage tạo database logic theo tên `backstage_plugin_<pluginId>`. Ví dụ:

| Plugin ID | Database logic mặc định |
| --- | --- |
| `catalog` | `backstage_plugin_catalog` |
| `auth` | `backstage_plugin_auth` |
| `scaffolder` | `backstage_plugin_scaffolder` |

Các database có thể nằm trên cùng PostgreSQL server. Database manager hỗ trợ prefix tùy chỉnh và connection override theo plugin.

Ưu điểm:

- Ranh giới database rõ ràng.
- Có thể cấp database credential/quyền riêng.
- Plugin có thể dùng database riêng hoặc connection string riêng.
- DBA dễ backup/restore từng database nếu hạ tầng hỗ trợ.

Đổi lại, database-per-plugin có thể không phù hợp khi tổ chức chỉ được cấp một database, không có quyền tạo database mới hoặc giới hạn số database của managed service.

### 3.2. Schema-per-plugin — dùng chung một PostgreSQL database

Nếu chỉ có thể dùng một PostgreSQL database, có thể đặt:

```yaml
backend:
  database:
    client: pg
    connection:
      host: ${POSTGRES_HOST}
      port: ${POSTGRES_PORT}
      user: ${POSTGRES_USER}
      password: ${POSTGRES_PASSWORD}
      database: backstage
    pluginDivisionMode: schema
```

Trong chế độ này, Backstage tạo schema riêng cho từng plugin trong database `backstage`. Ví dụ plugin `catalog` và `auth` có schema độc lập. `pluginDivisionMode` mặc định là `database`; giá trị `schema` chuyển cách phân vùng sang PostgreSQL schemas.

Có thể thêm `schemaPrefix` để tránh đụng tên với schema đã có:

```yaml
backend:
  database:
    client: pg
    connection:
      host: ${POSTGRES_HOST}
      port: ${POSTGRES_PORT}
      user: ${POSTGRES_USER}
      password: ${POSTGRES_PASSWORD}
      database: backstage
    pluginDivisionMode: schema
    schemaPrefix: backstage_
```

Với prefix trên, schema có thể mang tên `backstage_catalog`, `backstage_auth` và `backstage_scaffolder`. Tên schema sau khi ghép prefix không được vượt quá giới hạn 63 byte của PostgreSQL. Cần kiểm tra độ dài thực tế của plugin ID và prefix khi đặt naming convention.

### 3.3. So sánh hai chế độ

| Tiêu chí | Database-per-plugin | Schema-per-plugin |
| --- | --- | --- |
| Phạm vi | Database logic riêng | Schema riêng trong cùng database |
| PostgreSQL database | Nhiều database | Một database |
| Tách quyền | Có thể cấp role/credential theo database | Có thể cấp quyền theo schema |
| Giới hạn hạ tầng | Cần tạo/quản lý nhiều database | Phù hợp khi chỉ được cấp một database |
| Backup/restore | Có thể thao tác từng database | Thường cần xử lý theo database; backup schema phụ thuộc công cụ |
| Đặt tên | `backstage_plugin_<pluginId>` mặc định | Schema theo plugin, có thể thêm prefix |
| Cô lập | Ranh giới database | Ranh giới namespace trong database |

Không có lựa chọn nào tự động phù hợp cho mọi hệ thống. Chọn dựa trên quyền DBA, chính sách managed database, yêu cầu backup/restore, mức cô lập và số lượng plugin.

## 4. Sử dụng DatabaseService trong backend plugin

### 4.1. Khai báo dependency và lấy Knex client

Plugin truy cập database qua `coreServices.database`, không tự đọc connection string hoặc tự tạo pool riêng:

Package backend cần có database driver tương ứng với cấu hình, ví dụ `pg` cho PostgreSQL hoặc `better-sqlite3` cho SQLite. Nếu plugin dùng Knex migration API/CLI, khai báo `knex` trong dependencies của package backend plugin.

```ts
import {
  coreServices,
  createBackendPlugin,
  resolvePackagePath,
} from '@backstage/backend-plugin-api';

export const releaseInsightsPlugin = createBackendPlugin({
  pluginId: 'release-insights',

  register(env) {
    env.registerInit({
      deps: {
        database: coreServices.database,
        logger: coreServices.logger,
      },
      async init({ database, logger }) {
        const knex = await database.getClient();

        if (!database.migrations?.skip) {
          const migrationsDir = resolvePackagePath(
            '@internal/plugin-release-insights-backend',
            'migrations',
          );

          await knex.migrate.latest({
            directory: migrationsDir,
          });
        }

        logger.info('Release Insights database is ready');
      },
    });
  },
});
```

`getClient()` trả về Knex client đã được cấu hình cho plugin hiện tại. `resolvePackagePath()` tìm thư mục migration bên trong package backend, tránh phụ thuộc vào current working directory của process.

`database.migrations?.skip` cho phép bỏ qua migration khi môi trường kết nối chỉ có quyền đọc. Chỉ bật skip khi migration được chạy bởi một quy trình khác đã được quản lý; nếu không, plugin có thể khởi động với schema cũ hoặc thiếu bảng.

### 4.2. Đưa client vào lớp repository/model

Nên truyền Knex client vào lớp persistence thay vì để route handler tự tạo connection:

```ts
import type { Knex } from 'knex';

export class ReleaseRepository {
  constructor(private readonly db: Knex) {}

  async listByService(serviceName: string) {
    return this.db('release_record')
      .where({ service_name: serviceName })
      .orderBy('created_at', 'desc');
  }

  async add(input: {
    id: string;
    serviceName: string;
    version: string;
  }) {
    await this.db('release_record').insert({
      id: input.id,
      service_name: input.serviceName,
      version: input.version,
    });
  }
}
```

Không hard-code schema name vào query như `catalog.release_record` hoặc `backstage_catalog.release_record`. Database service đã cung cấp client theo phân vùng plugin; plugin chỉ cần thao tác với tên bảng trong schema của nó. Điều này giúp cùng một code chạy được ở cả database-per-plugin và schema-per-plugin.

### 4.3. Không dùng một pool tự tạo cho từng request

Gọi `database.getClient()` trong quá trình khởi tạo plugin và tái sử dụng client/pool. Không tạo Knex instance mới cho mỗi HTTP request vì sẽ làm tăng số connection, khó quản lý lifecycle và bỏ qua cấu hình pool của Backstage.

Nếu plugin có repository/service riêng, truyền client vào constructor của chúng. Không export client database cho frontend hoặc plugin khác.

## 5. Tổ chức migration theo plugin

### 5.1. Mỗi plugin sở hữu migration của mình

Migration thuộc package backend của plugin. Ví dụ:

```text
plugins/
  release-insights-backend/
    src/
      plugin.ts
      database/
        ReleaseRepository.ts
    migrations/
      001_init_release_record.js
      002_add_release_source.js
```

Không đặt migration của nhiều plugin vào một thư mục dùng chung. Mỗi plugin quản lý phiên bản schema của vùng dữ liệu nó sở hữu.

### 5.2. Tạo bảng bằng Knex migration

Ví dụ migration tạo bảng `release_record`:

```js
exports.up = async function up(knex) {
  await knex.schema.createTable('release_record', table => {
    table.uuid('id').primary();
    table.string('service_name', 255).notNullable();
    table.string('version', 100).notNullable();
    table.timestamp('created_at').notNullable().defaultTo(knex.fn.now());

    table.unique(
      ['service_name', 'version'],
      'release_record_service_version_unique',
    );
    table.index(['service_name', 'created_at']);
  });
};

exports.down = async function down(knex) {
  await knex.schema.dropTable('release_record');
};
```

`up` áp dụng thay đổi; `down` hoàn tác migration tương ứng. Migration nên có thể rollback khi điều đó an toàn và có ý nghĩa. Với thay đổi dữ liệu không thể đảo ngược, hãy ghi rõ kế hoạch backup/restore hoặc migration bù trừ.

### 5.3. Chạy migration khi plugin khởi động

Backstage Database Service không tự thiết kế schema nghiệp vụ cho plugin. Plugin chịu trách nhiệm chạy migration. Mẫu ở mục 4.1 dùng:

```ts
const migrationsDir = resolvePackagePath(
  '@internal/plugin-release-insights-backend',
  'migrations',
);

if (!database.migrations?.skip) {
  await knex.migrate.latest({
    directory: migrationsDir,
  });
}
```

Knex lưu trạng thái migration đã chạy để không áp dụng lại cùng migration. Khi triển khai nhiều replicas, phải bảo đảm migration được điều phối an toàn. Có thể chạy migration trong startup nếu quy trình và database lock được kiểm soát, hoặc tách thành migration job chạy một lần trước khi rollout ứng dụng. Không để nhiều quy trình migration độc lập cùng thay đổi schema mà không có coordination.

Trong workspace Yarn, có thể thêm dependency theo package tương ứng:

```bash
yarn workspace @internal/plugin-release-insights-backend add knex
yarn --cwd packages/backend add pg
```

Chỉ cài driver mà deployment thực sự sử dụng; nếu có plugin dùng nhiều client type thì cài đủ các driver cần thiết.

### 5.4. Migration tương thích với rolling deployment

Khi nhiều phiên bản backend cùng chạy trong một đợt rollout, migration nên theo hướng expand/contract:

1. **Expand:** thêm cột/bảng/index mới theo cách code cũ vẫn chạy được.
2. **Deploy code:** đưa code mới vào sử dụng trường mới, có thể đọc cả dữ liệu cũ và mới trong giai đoạn chuyển tiếp.
3. **Backfill:** chuyển đổi dữ liệu cũ theo batch có thể retry.
4. **Verify:** xác nhận không còn code/record phụ thuộc cấu trúc cũ.
5. **Contract:** xóa cột/bảng cũ trong một release sau.

Tránh deploy code yêu cầu cột mới trước khi migration thêm cột đó. Cũng tránh xóa cột cũ trong cùng release mà replica phiên bản trước vẫn đang truy cập.

## 6. Cấu hình chung và override theo plugin

### 6.1. Cấu hình PostgreSQL mặc định

Các plugin dùng cùng client type và connection mặc định có thể kế thừa cấu hình gốc:

```yaml
backend:
  database:
    client: pg
    connection:
      host: ${POSTGRES_HOST}
      port: ${POSTGRES_PORT}
      user: ${POSTGRES_USER}
      password: ${POSTGRES_PASSWORD}
      database: backstage
```

Cấu hình connection nên lấy từ secret/environment của môi trường triển khai. Không commit password thật vào repository hoặc đưa credential vào log.

Nếu không khai báo `backend.database`, Database Service mặc định cấp SQLite 3 in-memory riêng cho từng plugin. Cách này tiện cho thử nghiệm nhưng dữ liệu mất khi backend restart; không dùng cho dữ liệu cần lưu bền vững.

### 6.2. Override database/connection cho một plugin

Có thể đặt cấu hình tại `backend.database.plugin.<pluginId>`. Ví dụ plugin `auth` dùng database và credential riêng:

```yaml
backend:
  database:
    client: pg
    connection:
      host: ${POSTGRES_HOST}
      port: ${POSTGRES_PORT}
      user: ${POSTGRES_USER}
      password: ${POSTGRES_PASSWORD}
      database: backstage
    plugin:
      auth:
        connection:
          host: ${AUTH_DB_HOST}
          port: ${AUTH_DB_PORT}
          user: ${AUTH_DB_USER}
          password: ${AUTH_DB_PASSWORD}
          database: backstage_auth
```

Override hữu ích khi plugin có database server, database name hoặc credential riêng. Nếu plugin override `client` bằng loại driver khác với client gốc, connection config của plugin được dùng như cấu hình riêng; không giả định nó tự kế thừa mọi thuộc tính của base connection.

Khi client type của plugin giống client mặc định hoặc không được đặt, cấu hình plugin được mở rộng từ cấu hình gốc. Khi plugin đổi sang client type khác, cấu hình connection của plugin được dùng nguyên trạng; hãy khai báo đầy đủ các thuộc tính cần thiết cho driver đó.

### 6.3. Một plugin dùng SQLite, plugin khác dùng PostgreSQL

Backstage cho phép plugin override cả client type:

```yaml
backend:
  database:
    client: pg
    connection:
      host: ${POSTGRES_HOST}
      port: ${POSTGRES_PORT}
      user: ${POSTGRES_USER}
      password: ${POSTGRES_PASSWORD}
      database: backstage
    plugin:
      local-cache:
        client: better-sqlite3
        connection: ':memory:'
```

Đây chỉ là ví dụ cho cache/tác vụ tạm thời không cần persistence. Không dùng in-memory SQLite cho dữ liệu cần tồn tại qua lần restart hoặc cần chia sẻ giữa nhiều backend replicas.

### 6.4. Đổi prefix database hoặc schema

Với database-per-plugin, có thể đổi prefix tên database do Backstage tạo:

```yaml
backend:
  database:
    client: pg
    connection:
      host: ${POSTGRES_HOST}
      user: ${POSTGRES_USER}
      password: ${POSTGRES_PASSWORD}
      database: postgres
    prefix: company_backstage_
```

Với schema-per-plugin, dùng `schemaPrefix`:

```yaml
backend:
  database:
    client: pg
    connection:
      host: ${POSTGRES_HOST}
      user: ${POSTGRES_USER}
      password: ${POSTGRES_PASSWORD}
      database: backstage
    pluginDivisionMode: schema
    schemaPrefix: company_
```

Hai cấu hình `prefix` và `schemaPrefix` phục vụ hai chế độ phân vùng khác nhau. Không dùng chúng thay thế cho nhau.

## 7. Connection pool và giới hạn tài nguyên

### 7.1. Pool được quản lý theo plugin

Mỗi plugin gọi `getClient()` nhận một Knex connection pool. Có thể cấu hình pool toàn cục:

```yaml
backend:
  database:
    client: pg
    connection:
      host: ${POSTGRES_HOST}
      port: ${POSTGRES_PORT}
      user: ${POSTGRES_USER}
      password: ${POSTGRES_PASSWORD}
      database: backstage
    knexConfig:
      pool:
        min: 0
        max: 5
        idleTimeoutMillis: 30000
```

Hoặc override pool cho plugin cụ thể:

```yaml
backend:
  database:
    client: pg
    connection:
      host: ${POSTGRES_HOST}
      user: ${POSTGRES_USER}
      password: ${POSTGRES_PASSWORD}
      database: backstage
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
```

Giới hạn connection phải tính trên toàn bộ backend deployment. Nếu có `R` replicas và `P` plugin mỗi plugin có pool tối đa `M`, tổng số connection lý thuyết có thể tăng gần tới `R × P × M`, cộng thêm connection cho job, migration và công cụ vận hành. Đây là ước lượng giới hạn trên; pool chỉ mở connection khi cần.

### 7.2. Idle pool và keepalive

Với PostgreSQL/MySQL, pool mặc định có thể đóng connection idle sau idle timeout và mở lại khi cần. Database service không mặc định gửi query định kỳ để giữ tất cả pool sống.

`backend.database.keepalive: true` bật periodic `SELECT 1` theo từng plugin nếu môi trường database/proxy cần connection được giữ hoạt động. Mặc định là `false`. Chỉ bật khi có lý do vận hành rõ ràng, vì nó làm tăng hoạt động nền trên database.

### 7.3. Lập ngân sách connection

Khi chọn `pool.max`:

1. Xác định số backend replicas tối đa trong autoscaling.
2. Liệt kê plugin thực sự gọi `getClient()`.
3. Xác định pool tối đa của từng plugin.
4. Dành phần connection cho migration, admin và các ứng dụng khác dùng chung database server.
5. Kiểm tra giới hạn connection của PostgreSQL/managed service.
6. Load test với số plugin và replicas gần production.

Không đặt `max` cao cho mọi plugin theo một giá trị chung nếu chỉ một vài plugin có workload database nặng.

## 8. Quyền truy cập và bảo mật dữ liệu

### 8.1. Quyền tạo database/schema

Database manager có thể thử tạo database nếu database chưa tồn tại và credential có quyền phù hợp. Nếu credential theo plugin không có quyền tạo database, DBA hoặc infrastructure-as-code phải tạo trước database đó.

Với PostgreSQL, tài khoản quản lý còn có thể cần quyền đọc danh sách database để kiểm tra sự tồn tại. Nếu database được cấu hình bằng credential riêng của plugin và credential đó không có quyền tạo database, DBA phải provision database trước. Quyền cụ thể phụ thuộc cách cấu hình và phiên bản PostgreSQL; hãy cấp tối thiểu theo nhu cầu thay vì dùng superuser cho runtime.

Trong schema-per-plugin, DBA cần tạo/cấp quyền trên database dùng chung và schema tương ứng. Plugin runtime chỉ nên có quyền cần thiết trên schema của mình.

### 8.2. Least privilege

- Tách role migration/DDL khỏi role runtime nếu mô hình vận hành yêu cầu.
- Chỉ cấp `USAGE` và quyền thao tác trên schema/table cần thiết.
- Không cấp quyền đọc/ghi toàn bộ schema của plugin khác cho mọi plugin.
- Giữ credential trong secret manager hoặc cơ chế secret của nền tảng.
- Bật TLS khi kết nối qua mạng và xác minh certificate theo policy của tổ chức.
- Không log connection string hoặc password.

### 8.3. Database/schema isolation không thay thế authorization

Plugin-scoped database client giúp Backstage tổ chức và phân vùng lưu trữ. Nhưng nếu runtime role có quyền truy cập tất cả database/schema, hoặc plugin tự mở một connection tùy ý, ranh giới đó không còn là kiểm soát bảo mật mạnh.

Với dữ liệu nhạy cảm:

- Enforce authorization ở backend API.
- Cấp database role đúng phạm vi.
- Cân nhắc row-level security nếu nhiều tenant cùng nằm trong một plugin schema.
- Kiểm soát migration role và runtime role.
- Audit truy cập dữ liệu theo yêu cầu compliance.

Không dùng schema-per-plugin để thay thế mô hình multi-tenant. Plugin vẫn cần lọc theo tenant/user và enforce policy trong truy vấn nghiệp vụ.

## 9. Chuyển đổi giữa database và schema mode

### 9.1. Đổi mode không tự chuyển dữ liệu

Đây là điểm vận hành quan trọng: thay `pluginDivisionMode` từ `database` sang `schema` chỉ làm Database Manager kết nối tới vùng dữ liệu theo cấu hình mới. Nó không tự di chuyển bảng hoặc dữ liệu từ database cũ sang schema mới.

Tương tự, bật `schemaPrefix` trên deployment đã có dữ liệu sẽ tạo schema có prefix mới. Dữ liệu ở schema cũ không tự được copy sang schema mới; plugin có thể bắt đầu đọc vùng schema mới trống trong khi dữ liệu cũ vẫn nằm ở nơi trước đó.

### 9.2. Quy trình cutover đề xuất

Trước khi đổi chế độ:

1. Lập inventory plugin, database/schema hiện tại, kích thước dữ liệu và migration version.
2. Chụp backup có thể restore và kiểm tra restore trên môi trường thử nghiệm.
3. Tạo database/schema đích và cấp quyền trước khi deploy.
4. Chọn công cụ chuyển dữ liệu phù hợp: `pg_dump`/`pg_restore`, logical copy hoặc quy trình ETL có kiểm tra.
5. Giữ nguyên tên bảng, sequence, index, constraint và migration metadata cần thiết.
6. Chạy thử plugin trên dữ liệu đích và so sánh số lượng/độ toàn vẹn bản ghi.
7. Lên maintenance window hoặc dùng chiến lược đồng bộ phù hợp để tránh ghi lệch trong thời gian cutover.
8. Deploy cấu hình mới, kiểm tra startup/migration và đọc thử dữ liệu.
9. Chỉ xóa vùng dữ liệu cũ sau khi đã xác nhận ứng dụng ổn định và backup đáp ứng retention.

Không xóa database/schema cũ ngay sau khi thay config. Giữ đường rollback cho tới khi xác nhận dữ liệu mới đầy đủ và ứng dụng đang đọc/ghi đúng vùng.

### 9.3. Chuyển từ SQLite sang PostgreSQL

Đổi `client` và `connection` từ SQLite sang `pg` không tự chuyển dữ liệu. Cần xuất/nhập dữ liệu hoặc chạy quy trình migration riêng, đồng thời kiểm tra khác biệt dialect:

- Kiểu dữ liệu UUID, timestamp và boolean.
- Cú pháp index/constraint.
- Transaction và locking.
- Collation/case sensitivity.
- Raw SQL hoặc function chỉ có ở một dialect.

Test migration trên bản sao dữ liệu gần production trước khi cutover.

## 10. Kiểm thử và troubleshooting

### 10.1. Kiểm thử phân vùng

| Trường hợp | Kết quả mong đợi |
| --- | --- |
| Hai plugin cùng tạo bảng tên `settings` | Không xung đột vì nằm ở vùng dữ liệu riêng |
| Plugin `catalog` chạy migration | Chỉ schema/database của Catalog thay đổi |
| Plugin dùng schema mode | Query không cần hard-code tên schema |
| Plugin có connection override | Kết nối tới đúng database/host/credential |
| In-memory SQLite restart | Dữ liệu mất, đúng với mục đích test/tạm thời |
| Runtime role thiếu quyền DDL | Startup migration fail rõ ràng hoặc migration job xử lý riêng |
| Migration được chạy lại | Knex không áp dụng lại migration đã ghi nhận |
| Nhiều backend replicas khởi động cùng lúc | Migration được điều phối/lock an toàn |

### 10.2. Troubleshooting

| Hiện tượng | Nguyên nhân có thể | Hướng xử lý |
| --- | --- | --- |
| Dữ liệu biến mất sau restart | Đang dùng in-memory SQLite | Dùng persistent database cho dữ liệu cần lưu |
| Plugin kết nối nhầm database | Sai `pluginId` trong override hoặc config merge | Kiểm tra `backend.database.plugin.<pluginId>` |
| Bảng plugin không xuất hiện | Migration chưa chạy hoặc `migrations.skip` đang bật | Kiểm tra log migration và migration directory |
| `permission denied to create database` | Credential runtime không có quyền tạo database | DBA tạo trước database hoặc cấp quyền tối thiểu cần thiết |
| Schema mới trống sau khi bật prefix | Prefix tạo schema mới, dữ liệu cũ không được di chuyển | Copy dữ liệu và xác minh trước cutover |
| Hai plugin va chạm bảng | Tự dùng chung connection/schema hoặc hard-code tên schema | Dùng `coreServices.database` và không bỏ qua phân vùng |
| `relation does not exist` | Query chạy trước migration hoặc sai search path/schema | Kiểm tra migration, client và mode |
| Pool cạn connection | `max` quá cao hoặc request giữ connection lâu | Tính lại ngân sách pool, đóng transaction/cursor đúng cách |
| PostgreSQL từ chối kết nối | Sai host/port/credential/TLS hoặc firewall | Kiểm tra secret, network policy và SSL |
| Migration chạy đồng thời bị lock | Nhiều replica cùng startup hoặc job migration trùng | Điều phối migration một lần, kiểm tra Knex lock và rollout |
| Plugin không đọc được schema khác | Quyền DB/schema không cho phép | Cấp đúng quyền nếu có use case hợp lệ; tránh cấp rộng mặc định |

### 10.3. Checklist trước production

- Database client và driver đã được cài trong backend package.
- `backend.database` dùng PostgreSQL hoặc database persistent phù hợp.
- Mỗi plugin có vùng dữ liệu và migration ownership rõ ràng.
- Chọn `pluginDivisionMode` phù hợp với giới hạn hạ tầng.
- `prefix`/`schemaPrefix` được chốt trước khi có dữ liệu production.
- Database/schema và role đã được provision.
- Connection pool được tính theo số replicas và plugin.
- Migration được test, có backup và có kế hoạch rollback.
- Runtime không dùng quyền superuser hoặc credential DDL quá rộng.
- Có monitoring cho connection count, pool wait, migration failure và storage growth.

## 11. Quy trình mẫu cho DEVOPS_BACKSTAGE

Giả sử module có các plugin `catalog`, `scaffolder`, `auth` và plugin nội bộ `release-insights`:

1. Chọn PostgreSQL làm database backend cho production.
2. Nếu DBA cấp nhiều database, giữ `pluginDivisionMode: database` mặc định và dùng tên `backstage_plugin_<pluginId>`.
3. Nếu DBA chỉ cấp một database `backstage`, cấu hình `pluginDivisionMode: schema` và đặt `schemaPrefix` trước lần khởi tạo đầu tiên.
4. Mỗi plugin khai báo `coreServices.database` và gọi `getClient()` trong init.
5. Mỗi package backend sở hữu thư mục `migrations` riêng.
6. Plugin chạy migration bằng Knex trước khi mở API cần bảng dữ liệu.
7. DBA provision role/schema và quyền tối thiểu cho runtime/migration.
8. Connection pool được giới hạn theo workload từng plugin.
9. Pipeline backup và test restore định kỳ; mọi thay đổi phân vùng phải có cutover plan.

Với cách tổ chức này, Catalog, Scaffolder, Auth và Release Insights có thể cùng dùng một PostgreSQL server mà vẫn giữ vùng dữ liệu và lịch sử migration độc lập.

## 12. Bài tập thực hành

Một Backstage instance đang chạy Catalog, Scaffolder và plugin nội bộ `release-insights`. DBA chỉ cấp một PostgreSQL database tên `backstage`. Hiện tại plugin `release-insights` đang dùng in-memory SQLite nên release history mất sau mỗi lần restart.

Hãy thực hiện:

1. Giải thích vì sao dữ liệu hiện tại bị mất và vì sao cần chuyển sang persistent storage.
2. Cấu hình PostgreSQL với `pluginDivisionMode: schema` và `schemaPrefix`.
3. Mô tả schema mà mỗi plugin sẽ sử dụng.
4. Viết plugin init lấy `coreServices.database` và gọi `getClient()`.
5. Viết migration tạo bảng `release_record` với primary key, unique constraint và index.
6. Giải thích cách `resolvePackagePath` tìm migration directory.
7. Thiết kế quyền runtime và migration role.
8. Tính connection budget nếu có 3 replicas, 4 plugin dùng database và mỗi pool có `max: 5`.
9. Viết kế hoạch backup, copy dữ liệu và cutover nếu hệ thống đã có dữ liệu trong schema cũ.
10. Đề xuất test xác nhận các plugin không ghi đè bảng của nhau.

**Tiêu chí hoàn thành:** hiểu đúng database-per-plugin và schema-per-plugin; cấu hình PostgreSQL đúng; plugin lấy Knex client qua DatabaseService; migration do plugin sở hữu; connection pool và quyền được giới hạn; dữ liệu được backup/cutover có kiểm chứng.

## Tài liệu tham khảo chính thức

- [Backstage – Database Service](https://backstage.io/docs/backend-system/core-services/database/)
- [Backstage – Configuring Plugin Databases](https://backstage.io/docs/tutorials/configuring-plugin-databases/)
- [Backstage – Switching Backstage from SQLite to PostgreSQL](https://backstage.io/docs/tutorials/switching-sqlite-postgres/)
- [Backstage – Backend Services](https://backstage.io/docs/backend-system/architecture/services/)
- [Backstage – Persisting your TODOs](https://backstage.io/docs/golden-path/plugins/backend/persistence/)
- [Knex – Migrations](https://knexjs.org/guide/migrations.html)
- [PostgreSQL – Schemas](https://www.postgresql.org/docs/current/ddl-schemas.html)
