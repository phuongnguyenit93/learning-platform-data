# Phân biệt plugin database với dữ liệu thuộc plugin khác

## Mục tiêu học tập

Sau bài học thuộc chương **Plugin backend**, bạn có thể:

1. Giải thích vì sao Backstage cấp một logical database riêng cho từng backend plugin.
2. Phân biệt database do plugin sở hữu với database server/cluster mà nhiều plugin cùng sử dụng.
3. Dùng Database Service để lấy Knex client cho dữ liệu thuộc plugin.
4. Cấu hình database mặc định và override connection theo plugin ID.
5. Tạo, chạy và quản lý schema migration của plugin.
6. Xác định khi nào cần gọi API hoặc service của plugin khác thay vì truy vấn trực tiếp bảng của plugin đó.
7. Thiết kế quyền, connection pool, backup, migration và kiểm thử theo ranh giới sở hữu dữ liệu.

Trong mô-đun **DEVOPS_BACKSTAGE**, mỗi backend plugin có thể lưu trạng thái riêng, ví dụ lịch sử release, metadata tích hợp, tác vụ nền hoặc cấu hình của plugin. Backstage cung cấp Database Service để plugin có nơi lưu trữ bền vững. Tuy nhiên, một plugin không nên truy cập trực tiếp các bảng nội bộ của plugin khác chỉ vì chúng cùng nằm trên một PostgreSQL cluster. Ranh giới sở hữu dữ liệu là một phần của kiến trúc plugin và cần được giữ rõ trong code, cấu hình, migration và vận hành.

## 1. Hai khái niệm dễ nhầm: database server và plugin database

Khi nói “mỗi plugin có database riêng”, cần phân biệt ba lớp:

| Lớp | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| Database server/cluster | Hạ tầng database vật lý hoặc dịch vụ được quản trị | PostgreSQL cluster backstage-prod-db |
| Logical database | Database riêng được tạo bên trong server/cluster | backstage_plugin_catalog, backstage_plugin_search |
| Plugin-owned data | Bảng và dữ liệu mà plugin quản lý trong logical database của nó | entities, search_documents, release_records |

Backstage có thể dùng chung một PostgreSQL cluster cho nhiều plugin. Database Manager mặc định tạo logical database bằng cách ghép prefix backstage_plugin_ với plugin ID. Như vậy, catalog và search có database riêng dù cùng kết nối tới một cluster PostgreSQL.

```mermaid
flowchart TB
  PG[("PostgreSQL cluster<br/>backstage-prod-db")]
  subgraph DBs["Logical databases"]
    CAT[("backstage_plugin_catalog<br/>Catalog-owned data")]
    SEARCH[("backstage_plugin_search<br/>Search-owned data")]
    AUTH[("backstage_plugin_auth<br/>Auth-owned data")]
    REL[("backstage_plugin_release<br/>Release plugin data")]
  end
  PG --> CAT
  PG --> SEARCH
  PG --> AUTH
  PG --> REL
  C["Catalog backend"] --> CAT
  S["Search backend"] --> SEARCH
  A["Auth backend"] --> AUTH
  R["Release backend"] --> REL
```

Ranh giới này đem lại một số lợi ích:

- Một plugin có thể thay đổi schema và chạy migration theo vòng đời riêng.
- Tên bảng không xung đột với bảng của plugin khác.
- Có thể cấu hình connection, credentials, pool và loại database khác nhau theo plugin.
- Có thể backup, restore, phân quyền và điều tra sự cố theo phạm vi nhỏ hơn.
- Plugin có thể được triển khai ở backend instance riêng mà không cần chia sẻ bảng nội bộ.

**Database riêng không nhất thiết là máy chủ riêng.** Một cluster có thể chứa nhiều logical database; các database đó vẫn dùng chung CPU, memory, disk, network và giới hạn connection của cluster. Muốn cô lập tài nguyên mạnh hơn, có thể dùng instance/cluster riêng cho một nhóm plugin có tải hoặc yêu cầu bảo mật đặc biệt.

## 2. Plugin database lưu loại dữ liệu nào?

Một plugin nên sở hữu dữ liệu mà nó tạo ra và chịu trách nhiệm về vòng đời. Ví dụ:

| Plugin | Dữ liệu plugin có thể sở hữu | Nguồn dữ liệu khác mà plugin có thể tham chiếu |
| --- | --- | --- |
| Catalog | Trạng thái xử lý entity, quan hệ đã tính toán và metadata phục vụ Catalog | SCM repository, file catalog-info.yaml, hệ thống danh tính |
| Search | Search documents, index metadata và trạng thái indexing | Catalog entities, TechDocs content, tài liệu từ plugin khác |
| Auth | Thông tin và trạng thái phục vụ xác thực theo cấu hình | Identity provider như OIDC/SAML |
| Scaffolder | Task state, log và trạng thái tác vụ tạo project | Git provider, template repository, Catalog |
| TechDocs | Metadata phục vụ TechDocs backend nếu có | Markdown source, SCM, object storage |
| Release plugin tùy chỉnh | Lịch sử release được đồng bộ, mapping deployment và trạng thái tác vụ | CI/CD API, Catalog entity reference |

Không phải mọi dữ liệu mà plugin hiển thị đều thuộc sở hữu của plugin đó. Ví dụ, Release plugin có thể cần Component và owner từ Catalog để hiển thị release theo service. Catalog mới là nơi quản lý entity metadata; Release plugin chỉ cần lưu entity reference và thông tin release do chính nó quản lý.

### Quy tắc xác định chủ sở hữu

Trước khi tạo bảng, hãy trả lời:

1. Hệ thống nào là nguồn dữ liệu chính thức (system of record)?
2. Plugin nào chịu trách nhiệm tạo, cập nhật và xóa dữ liệu?
3. Dữ liệu này có cần lưu bền vững hay chỉ là cache có thể dựng lại?
4. Plugin khác cần dữ liệu nào và có thể lấy qua API/service nào?
5. Nếu schema thay đổi, nhóm nào chịu trách nhiệm migration và tương thích?

Nếu dữ liệu thuộc một plugin khác, plugin hiện tại thường chỉ lưu reference hoặc bản cache có thời hạn. Không sao chép toàn bộ bảng của plugin khác để tiện join, vì bản sao có thể lỗi thời và tạo ra hai nguồn sự thật.

## 3. Database Service và phạm vi dữ liệu của plugin

Trong backend system mới, plugin yêu cầu coreServices.database. Service trả về một Knex client gắn với cấu hình database trong app-config.yaml. Database Service có phạm vi theo plugin; mục đích là cấp cho mỗi plugin một data store riêng và khuyến khích plugin tránh phụ thuộc trực tiếp vào database của plugin khác.

Ví dụ backend plugin:

```ts
import {
  coreServices,
  createBackendPlugin,
} from '@backstage/backend-plugin-api';

export const releasePlugin = createBackendPlugin({
  pluginId: 'release',
  register(env) {
    env.registerInit({
      deps: {
        database: coreServices.database,
        logger: coreServices.logger,
      },
      async init({ database, logger }) {
        const knex = await database.getClient();

        logger.info('Release plugin database is ready');

        // Chuyển knex vào model/repository thuộc sở hữu của Release plugin.
        const releaseStore = new ReleaseStore(knex);
        await releaseStore.initialize();
      },
    });
  },
});

export default releasePlugin;
```

Trong ví dụ:

- pluginId là release và xác định danh tính plugin.
- coreServices.database là dependency do backend system cung cấp.
- database.getClient() trả về Knex client của plugin hiện tại.
- ReleaseStore là lớp repository do Release plugin quản lý.

Không truyền Knex client của Release plugin sang Catalog hoặc Search plugin để đọc/ghi dữ liệu của chúng. Hãy coi client là chi tiết persistence nội bộ của plugin sở hữu nó.

### Không có cấu hình database thì sao?

Nếu không có cấu hình backend.database, Database Service tự cấp SQLite 3 in-memory đơn giản cho plugin. Dữ liệu trong database này mất khi backend restart. Cách này tiện cho phát triển hoặc test không cần dữ liệu bền vững; không phù hợp để lưu trạng thái production.

## 4. Cấu hình database dùng chung PostgreSQL cluster

Đặt cấu hình cơ sở dưới backend.database trong app-config.yaml. Ví dụ:

```yaml
backend:
  database:
    client: pg
    connection:
      host: ${POSTGRES_HOST}
      port: 5432
      user: ${POSTGRES_USER}
      password: ${POSTGRES_PASSWORD}
    prefix: backstage_plugin_
    knexConfig:
      pool:
        min: 0
        max: 5
        idleTimeoutMillis: 30000
```

Với cấu hình này, Database Manager dùng PostgreSQL client mặc định cho các plugin và tạo logical database theo prefix cùng plugin ID, ví dụ:

| Plugin ID | Database mặc định |
| --- | --- |
| catalog | backstage_plugin_catalog |
| search | backstage_plugin_search |
| auth | backstage_plugin_auth |
| release | backstage_plugin_release |

Prefix mặc định của Backstage là backstage_plugin_. Có thể thay bằng prefix riêng khi nhiều Backstage deployment dùng chung một PostgreSQL cluster để tránh trùng tên database.

Không ghi password trực tiếp vào file cấu hình được commit lên Git. Dùng biến môi trường hoặc secret manager của môi trường triển khai. Tên database và credentials trong ví dụ chỉ minh họa.

## 5. Override connection cho từng plugin

Có thể cấu hình riêng client, connection và pool theo plugin ID bên dưới backend.database.plugin, với tên plugin làm khóa cấu hình.

Khóa cấu hình phải khớp với plugin ID thực tế mà backend plugin đăng ký. Nếu client của plugin giống client mặc định hoặc không khai báo riêng, connection của plugin được mở rộng từ cấu hình cơ sở. Nếu plugin chọn client khác loại, cấu hình của plugin được dùng nguyên vẹn và không kế thừa connection của client mặc định.

### Dùng cùng PostgreSQL cluster nhưng đặt tên database cụ thể

```yaml
backend:
  database:
    client: pg
    connection:
      host: ${POSTGRES_HOST}
      port: 5432
      user: ${POSTGRES_USER}
      password: ${POSTGRES_PASSWORD}
    plugin:
      release:
        connection:
          database: platform_release_store
      catalog:
        connection:
          database: platform_catalog_store
```

release và catalog vẫn dùng PostgreSQL, nhưng mỗi plugin có logical database được chỉ định. Cấu hình connection theo plugin hữu ích khi database được tạo sẵn bởi Terraform/CloudFormation hoặc khi tên database được cấp từ hệ thống hạ tầng.

### Dùng client khác cho một plugin

Có thể dùng PostgreSQL cho phần lớn plugin và SQLite in-memory cho một plugin chỉ cần dữ liệu tạm thời:

```yaml
backend:
  database:
    client: pg
    connection: ${POSTGRES_CONNECTION_STRING}
    plugin:
      preview:
        client: better-sqlite3
        connection: ':memory:'
```

Khi client override của plugin khác với client mặc định, cấu hình connection của plugin được dùng nguyên vẹn, không kế thừa connection PostgreSQL mặc định. Chỉ cài driver thực sự được sử dụng trong backend package.

### Cấu hình pool riêng cho plugin

Một plugin có lượng truy cập lớn có thể cần pool khác:

```yaml
backend:
  database:
    knexConfig:
      pool:
        min: 0
        max: 5
        idleTimeoutMillis: 30000
    plugin:
      release:
        knexConfig:
          pool:
            min: 0
            max: 10
            idleTimeoutMillis: 30000
```

Mỗi plugin gọi getClient() nhận một Knex connection pool. PostgreSQL/MySQL pool mặc định min: 0; Database Service không chạy truy vấn định kỳ để giữ kết nối idle. Có thể bật backend.database.keepalive: true nếu môi trường database yêu cầu periodic SELECT 1, nhưng mặc định là false.

Khi tính max, phải tính tổng số connection có thể mở trên tất cả plugin và backend replica. Ví dụ 8 plugin, mỗi plugin pool max 5, chạy 3 backend replicas có thể tạo ra tải connection lớn hơn nhiều so với con số 5 của một pool.

## 6. Schema và migration thuộc trách nhiệm của plugin

Database Manager quản lý kết nối và có thể tạo logical database theo cấu hình. Nó không tự thiết kế hay quản lý schema migration cho plugin. Plugin phải chịu trách nhiệm tạo bảng, nâng cấp schema và duy trì tương thích với phiên bản code của mình. Backstage built-in plugins thường dùng Knex migrations.

Ví dụ cấu trúc package:

```text
plugins/
└── release-backend/
    ├── package.json
    ├── src/
    │   ├── plugin.ts
    │   └── database/
    │       └── ReleaseStore.ts
    └── migrations/
        ├── 001_create_releases.js
        └── 002_add_environment.js
```

### Khởi chạy migration

Plugin có thể gọi knex.migrate.latest() trong quá trình init:

```ts
import {
  coreServices,
  createBackendPlugin,
  resolvePackagePath,
} from '@backstage/backend-plugin-api';

export const releasePlugin = createBackendPlugin({
  pluginId: 'release',
  register(env) {
    env.registerInit({
      deps: {
        database: coreServices.database,
        logger: coreServices.logger,
      },
      async init({ database, logger }) {
        const knex = await database.getClient();
        const migrationsDir = resolvePackagePath(
          '@internal/plugin-release-backend',
          'migrations',
        );

        if (!database.migrations?.skip) {
          logger.info('Running release database migrations');
          await knex.migrate.latest({
            directory: migrationsDir,
          });
        }

        const store = new ReleaseStore(knex);
        await store.initialize();
      },
    });
  },
});
```

database.migrations?.skip cho phép bỏ qua migration, hữu ích khi kết nối tới database chỉ đọc hoặc khi migration được chạy bằng quy trình triển khai riêng. Nếu bỏ qua migration, phải đảm bảo schema đã được tạo đúng trước khi plugin khởi động.

### Ví dụ migration tạo bảng

File migrations/001_create_releases.js:

```js
exports.up = async function up(knex) {
  await knex.schema.createTable('releases', table => {
    table.increments('id').primary();
    table.string('entity_ref').notNullable().index();
    table.string('version').notNullable();
    table.string('environment').notNullable();
    table.string('status').notNullable();
    table.timestamp('created_at').notNullable().defaultTo(knex.fn.now());
  });
};

exports.down = async function down(knex) {
  await knex.schema.dropTableIfExists('releases');
};
```

Bảng releases là dữ liệu Release plugin sở hữu. entity_ref là tham chiếu đến Catalog entity; plugin không cần sao chép toàn bộ catalog_entities hoặc đọc trực tiếp database của Catalog.

### Đóng gói migration files

Nếu plugin được publish thành package, phải bảo đảm thư mục migration được đưa vào package phát hành. Ví dụ:

```json
{
  "files": [
    "dist",
    "migrations"
  ]
}
```

Nếu migrations/ không có trong package đã publish, plugin có thể chạy được ở monorepo nhưng thất bại sau khi cài package vào deployment khác. Kiểm tra tarball/package output trước khi phát hành.

## 7. Dữ liệu thuộc plugin khác: dùng API và contract công khai

Backend plugins được thiết kế hoạt động độc lập. Theo kiến trúc Backstage, plugin giao tiếp với nhau qua network; không gọi trực tiếp code nội bộ hoặc truy vấn database của plugin khác. Điều này cho phép plugin được scale hoặc triển khai ở backend instance riêng.

Ví dụ Release plugin cần owner của Component:

- Release plugin sở hữu releases, deployment_events và mapping release.
- Catalog sở hữu entity, owner, lifecycle và relations.
- Release plugin lưu entity reference như component:billing/invoice-api.
- Khi cần tên hoặc owner mới nhất, Release plugin gọi Catalog API theo contract công khai.

Luồng dữ liệu:

```mermaid
sequenceDiagram
  participant R as Release plugin
  participant DB as Release database
  participant C as Catalog API
  participant UI as Release API consumer
  R->>DB: Đọc release theo entity_ref
  DB-->>R: Release records
  R->>C: Lấy entity theo entity_ref
  C-->>R: Entity metadata và owner
  R->>R: Kết hợp DTO cho API
  R-->>UI: Release + Component summary
```

Không viết query kiểu:

```sql
-- Không nên: phụ thuộc schema nội bộ của Catalog plugin
SELECT name, owner
FROM catalog_entities
WHERE name = 'invoice-api';
```

Tên bảng, kiểu dữ liệu và quy tắc migration của Catalog thuộc về Catalog plugin. Nếu Catalog thay đổi schema, query trực tiếp có thể hỏng dù API công khai vẫn tương thích.

### Những cách chia sẻ dữ liệu phù hợp

| Nhu cầu | Cách tiếp cận |
| --- | --- |
| Lấy entity, owner, relations từ Catalog | Gọi Catalog API/HTTP client công khai |
| Lấy trạng thái task của Scaffolder | Gọi API của Scaffolder backend |
| Tìm tài liệu TechDocs | Dùng API/contract TechDocs hoặc URL tài liệu được công bố |
| Thêm Entity Provider hoặc Processor vào Catalog | Tạo backend module dùng Catalog extension point |
| Thêm Scaffolder action | Tạo module dùng Scaffolder actions extension point |
| Dùng logic chung của nhiều plugin | Thiết kế service/library có contract ổn định; tuân theo ranh giới giao tiếp của backend system |
| Dữ liệu ngoài có thể dựng lại | Lưu cache hoặc bản projection trong database của plugin hiện tại, có quy tắc đồng bộ rõ ràng |

Backend module là trường hợp đặc biệt: module được cài cùng plugin mà nó mở rộng và dùng extension point của plugin đó. Module không phải cách để một plugin tùy ý đọc database của plugin khác.

Module mở rộng một plugin còn nhận các plugin-scoped services theo plugin ID của plugin đích. Điều này cho phép module dùng đúng service context mà plugin đích nhận, nhưng module vẫn nên thao tác qua extension point đã công bố và tuân theo quyền sở hữu schema của plugin đích; không dựa vào bảng nội bộ không có contract.

## 8. Khi nào nên lưu bản sao hoặc cache dữ liệu của plugin khác?

Đôi khi plugin cần dữ liệu ngoài để phục vụ truy vấn nhanh hoặc tránh gọi API lặp lại. Có thể lưu projection/cache trong database riêng, nhưng phải giữ rõ nguồn gốc và chính sách cập nhật.

Ví dụ Release plugin cần hiển thị owner của 20.000 release records:

| Trường | Cách lưu |
| --- | --- |
| entity_ref | Khóa tham chiếu chính đến Catalog |
| release_version | Dữ liệu Release plugin sở hữu |
| deployment_status | Dữ liệu Release plugin sở hữu hoặc đồng bộ từ CI/CD |
| owner_ref_snapshot | Cache/projection từ Catalog, có timestamp đồng bộ |
| owner_display_name | Cache để hiển thị, có thể refresh |

Khi dùng projection:

1. Đánh dấu rõ trường nào là dữ liệu chính thức và trường nào là cache.
2. Lưu source_updated_at hoặc synced_at để đánh giá độ cũ.
3. Có lịch/event refresh và retry khi source API lỗi.
4. Chấp nhận xử lý trường hợp source bị xóa hoặc đổi reference.
5. Không cho phép bản cache ghi ngược vào database của plugin nguồn.
6. Nếu dữ liệu nhạy cảm, kiểm tra permission trước khi lưu và trả lại cho user.

Cache giúp tăng hiệu năng nhưng không tạo ra quyền sở hữu dữ liệu. Plugin nguồn vẫn là nơi quyết định schema và quy tắc nghiệp vụ của dữ liệu chính.

## 9. Quyền database và vận hành production

### Quyền tạo database

Database Manager có thể cố gắng tạo logical database nếu chưa tồn tại. Nếu credentials theo plugin không có quyền tạo database hoặc không được quản trị tên database, phải tạo sẵn bằng hạ tầng như Terraform/CloudFormation trước khi khởi động Backstage. Database Manager cần kiểm tra database tồn tại; PostgreSQL có thể cần quyền đọc danh sách database.

Ví dụ quyền kiểm tra danh sách database trên PostgreSQL theo tài liệu Backstage:

```sql
GRANT SELECT ON pg_database TO backstage_db_manager;
```

Đây là quyền để truy vấn catalog database, không phải lý do để cấp quyền superuser cho tài khoản ứng dụng. Tùy quy trình tạo database, có thể tách role provisioning (tạo database) và role runtime của plugin (connect, read/write schema của chính plugin).

### Least privilege theo plugin

Khuyến nghị:

- Dùng role database riêng cho plugin hoặc nhóm plugin có cùng ranh giới tin cậy.
- Chỉ cấp CONNECT vào logical database được giao.
- Cấp quyền schema/table cần thiết cho runtime.
- Chỉ cấp DDL cho migration process hoặc role chạy migration.
- Tránh dùng một tài khoản superuser cho mọi plugin.
- Không cấp quyền truy cập database của plugin khác nếu không có lý do kiến trúc đã được review.
- Lấy credentials từ secret manager; không commit password vào app-config.yaml.

### Connection pool và tổng connection

Database Service tạo pool riêng cho từng plugin gọi getClient(). Tổng số kết nối có thể ước lượng:

max_connections ≈ sum(plugin_pool_max × backend_replicas) + migration/admin/headroom

Ví dụ: 6 plugin có pool max 5 và 3 backend replicas có thể mở đến 90 kết nối cho các pool đó, chưa tính migration, dashboard, backup và tác vụ quản trị. Hãy đặt pool max theo giới hạn PostgreSQL và tải thực tế, không đặt mỗi plugin độc lập mà quên tổng thể.

### Backup và restore

Database riêng theo plugin giúp chọn phạm vi backup/restore nhỏ hơn, nhưng vẫn cần quy trình:

1. Xác định database nào thuộc plugin nào.
2. Backup nhất quán theo lịch và giữ retention phù hợp.
3. Thử restore định kỳ vào môi trường cô lập.
4. Chạy kiểm tra migration và truy vấn đọc sau restore.
5. Nếu restore một plugin về thời điểm cũ, đánh giá dữ liệu tham chiếu đến Catalog hoặc dịch vụ ngoài có còn nhất quán không.
6. Ghi rõ RPO/RTO và owner vận hành.

## 10. Kiểm thử plugin database

Backstage backend test utilities có thể hỗ trợ test plugin với database test. Với test đơn vị, có thể dùng SQLite in-memory nếu các truy vấn và migration tương thích. Với production dùng PostgreSQL, vẫn nên có integration test chạy trên PostgreSQL vì hành vi SQL, constraint, index và kiểu dữ liệu có thể khác giữa các engine.

Các nhóm test nên có:

- **Migration test:** database trống có thể migrate lên schema mới; migration cũ chạy lại không phá dữ liệu.
- **Repository test:** insert, update, query và delete chỉ tác động bảng của plugin hiện tại.
- **Isolation test:** plugin không truy cập nhầm database/schema của plugin khác.
- **API test:** dữ liệu từ plugin khác được lấy qua API contract và xử lý lỗi/timeout.
- **Permission test:** user không có quyền không đọc được dữ liệu nhạy cảm.
- **Upgrade test:** nâng plugin version không làm mất dữ liệu đã lưu.
- **Pool test:** ứng dụng đóng pool và kết nối được giải phóng đúng khi shutdown.

Không chỉ test câu SQL thành công. Hãy test dữ liệu thiếu, duplicate key, transaction rollback, migration fail và database unavailable.

## 11. Troubleshooting

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
| --- | --- | --- |
| Plugin khởi động nhưng dữ liệu mất sau restart | Đang dùng SQLite in-memory do chưa cấu hình database | Kiểm tra backend.database và client thực tế |
| permission denied to create database | Runtime credentials không có quyền tạo logical database | Tạo database trước bằng IaC và cấu hình backend.database.plugin.release.connection.database |
| database does not exist | Tên database override sai hoặc provisioning chưa chạy | Kiểm tra prefix, pluginId và hạ tầng tạo database |
| Plugin kết nối nhầm database | Sai plugin ID trong config hoặc connection override | So sánh pluginId với backend.database.plugin.release |
| Migration directory không tồn tại | Thư mục migration không được đóng gói hoặc path sai | Kiểm tra resolvePackagePath và package files |
| Migration chạy lại hoặc báo table exists | Migration tracking thiếu, script tạo schema ngoài Knex hoặc nhiều replica chạy startup đồng thời không đúng cách | Kiểm tra migration table, lock và quy trình deploy |
| Một plugin thấy dữ liệu plugin khác | Các plugin được cấu hình trỏ vào cùng database hoặc code dùng connection ngoài | Kiểm tra backend.database.plugin và credentials |
| PostgreSQL hết connection | Pool max nhân với số plugin/replica quá cao | Tính tổng pool, giảm max và theo dõi active/idle connection |
| API plugin khác trả 401/403 | Token hoặc user identity không có quyền | Kiểm tra service authentication, token scope và authorization |
| API plugin khác timeout | Plugin phụ thuộc bị chậm hoặc không reachable | Kiểm tra discovery, network, timeout, retry và circuit breaker |
| Cache dữ liệu ngoài lỗi thời | Không có timestamp hoặc cơ chế đồng bộ/retry | Kiểm tra synced_at, refresh task và source API |
| Restore database làm dữ liệu không nhất quán | Plugin được restore về thời điểm khác với source liên quan | Kiểm tra reference, sync job và quy trình reconciliation |

### Quy trình điều tra nhanh

1. Ghi lại pluginId và tên database thực tế mà plugin đang kết nối.
2. Kiểm tra cấu hình mặc định và override dưới backend.database.plugin.
3. Kiểm tra identity/role và quyền trên database đó.
4. Xem log startup, migration và lỗi Knex.
5. Xác minh bảng bị lỗi có thuộc sở hữu plugin hiện tại không.
6. Nếu dữ liệu thuộc plugin khác, kiểm tra API/service contract và log của plugin nguồn.
7. Sau khi sửa, chạy migration/test và xác nhận không tác động đến database của plugin khác.

## 12. Checklist thiết kế plugin database

- [ ] Đã xác định dữ liệu nào do plugin sở hữu và nguồn nào là system of record.
- [ ] Plugin dùng coreServices.database trong backend system mới.
- [ ] Không truy vấn trực tiếp bảng nội bộ của plugin khác.
- [ ] Dùng API/service công khai hoặc extension point phù hợp để tích hợp.
- [ ] pluginId duy nhất và khớp với cấu hình database override.
- [ ] Production dùng database bền vững, thường là PostgreSQL.
- [ ] Cấu hình connection và credentials được inject từ secret manager.
- [ ] Có logical database riêng hoặc connection riêng cho plugin.
- [ ] Có schema migration versioned và migration files được đóng gói.
- [ ] Có kế hoạch cấp quyền tạo database hoặc provisioning trước khi deploy.
- [ ] Pool max được tính theo tổng plugin và backend replicas.
- [ ] Có backup, restore test, retention và owner vận hành.
- [ ] Cache/projection dữ liệu ngoài có timestamp và cơ chế refresh.
- [ ] Integration test xác nhận isolation, API, permission và migration.

## 13. Bài thực hành

**Bối cảnh:** nhóm Platform xây dựng release-backend để lưu lịch sử release và deployment theo từng Component. Plugin cần đọc owner và tên Component từ Software Catalog. PostgreSQL cluster đã được cấp cho Backstage; nhóm muốn bảo đảm dữ liệu Release không phụ thuộc schema nội bộ của Catalog.

**Yêu cầu:**

1. Tạo backend plugin có pluginId: release.
2. Khai báo dependency coreServices.database và lấy Knex client bằng database.getClient().
3. Cấu hình PostgreSQL logical database riêng cho release.
4. Tạo migration bảng releases gồm entity_ref, version, environment, status, created_at.
5. Chạy migration bằng knex.migrate.latest() và hỗ trợ database.migrations?.skip.
6. Tạo repository ReleaseStore chỉ thao tác dữ liệu Release plugin sở hữu.
7. Lưu entity reference component:billing/invoice-api thay vì sao chép Catalog entity vào bảng Release.
8. Khi cần owner hoặc title, gọi Catalog API theo contract công khai và xử lý lỗi/timeout.
9. Tạo cache/projection tùy chọn với synced_at, không ghi ngược vào Catalog database.
10. Viết test migration, repository, API integration, unauthorized user và database unavailable.
11. Kiểm tra role database của Release không thể truy cập database nội bộ của Catalog.

**Tiêu chí hoàn thành:** Release plugin dùng logical database riêng; migration có thể chạy trên database trống; dữ liệu release truy vấn được theo entity reference; Catalog data được lấy qua API; không có query vào bảng Catalog; credentials và pool được cấu hình an toàn; test chứng minh isolation.

## 14. Câu hỏi tự kiểm tra

1. Logical database riêng theo plugin khác database server riêng như thế nào?
2. Vì sao Backstage mặc định tạo database bằng prefix backstage_plugin_ kết hợp plugin ID?
3. coreServices.database trả về service gì và getClient() trả về gì?
4. Vì sao SQLite in-memory không phù hợp để lưu dữ liệu production?
5. Plugin database manager có tự quản lý schema migration không?
6. backend.database.plugin dùng để cấu hình riêng cho từng plugin như thế nào?
7. Vì sao Release plugin nên lưu entity_ref thay vì đọc trực tiếp catalog_entities?
8. Khi nào backend module được phép dùng extension point của plugin khác?
9. Vì sao phải tính tổng connection pool theo số plugin và backend replicas?
10. Nếu dùng credentials theo plugin và database chưa tồn tại, cần chuẩn bị gì?

**Gợi ý:** logical database là database riêng trong cùng server/cluster; prefix và pluginId tạo tên database; coreServices.database cung cấp Database Service, getClient() trả Knex client; SQLite in-memory mất dữ liệu khi restart; plugin chịu trách nhiệm migration; override cấu hình client/connection/pool; dữ liệu Catalog thuộc Catalog plugin và cần lấy qua API; module mở rộng plugin mục tiêu bằng extension point và cùng backend instance; pool nhân với replicas; cần provisioning database và cấp quyền phù hợp trước khi chạy.

## Tài liệu tham khảo

- [Backstage – Database Service](https://backstage.io/docs/backend-system/core-services/database/) — coreServices.database, Knex client, plugin scope, migrations và connection pools.
- [Backstage – Configuring Plugin Databases](https://backstage.io/docs/tutorials/configuring-plugin-databases/) — tên database mặc định, prefix, connection override và quyền tạo database.
- [Backstage – Architecture Overview](https://backstage.io/docs/overview/architecture-overview/) — logical database riêng theo plugin và lý do cô lập dữ liệu.
- [Backstage – Backend Plugins](https://backstage.io/docs/backend-system/architecture/plugins/) — plugin isolation và giao tiếp qua network.
- [Backstage – Backend Services](https://backstage.io/docs/backend-system/architecture/services/) — service references, dependency injection và service scope.
- [Backstage – Plugin Modules](https://backstage.io/docs/backend-system/architecture/modules/) — module, extension points và ranh giới với plugin đích.
- [Backstage – Backend Plugin Extension Points](https://backstage.io/docs/backend-system/architecture/extension-points/) — thiết kế contract mở rộng plugin.
- [Backstage – Persisting your TODOs](https://backstage.io/docs/golden-path/plugins/backend/persistence/) — ví dụ Knex migration, resolvePackagePath và đóng gói migration files.

Ví dụ trong bài dựa trên Database Service và Database Manager của Backstage hiện hành. Cấu hình, driver, migration và cách provision database có thể khác theo release hoặc hạ tầng; hãy kiểm tra đúng phiên bản Backstage và chính sách database của tổ chức trước khi triển khai.
