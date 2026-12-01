# Quản lý connection pool, TLS và quyền tài khoản cơ sở dữ liệu

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích cách Backstage DatabaseService dùng Knex để cấp kết nối riêng cho từng plugin.
2. Cấu hình pool với min, max, idle timeout và acquire timeout.
3. Tính ngân sách kết nối khi Backstage chạy nhiều replica và nhiều backend plugin.
4. Thiết lập PostgreSQL TLS với CA certificate và xác minh danh tính máy chủ.
5. Phân biệt mã hóa TLS, xác minh certificate và xác thực tài khoản database.
6. Thiết kế database role theo nguyên tắc least privilege.
7. Phân biệt quyền tạo database, quyền migration schema và quyền truy vấn runtime.
8. Cấu hình kết nối dùng chung hoặc credential riêng theo từng plugin.
9. Theo dõi pool saturation, lỗi kết nối, migration và chứng chỉ hết hạn.
10. Kiểm thử kết nối an toàn trong môi trường staging trước khi triển khai.

> **Ngữ cảnh DEVOPS_BACKSTAGE:** Developer portal tích hợp Software Catalog, metadata ownership, Software Templates và TechDocs thành trải nghiệm tự phục vụ; backend còn kết nối CI/CD, cloud và các hệ thống DevOps. Những plugin này có thể ghi dữ liệu Catalog, trạng thái pipeline, metadata release và lịch sử tác vụ vào database. Connection pool được sizing hợp lý, TLS được xác minh và tài khoản database có quyền giới hạn giúp portal duy trì ổn định khi số service và người dùng tăng.

## 1. Database trong kiến trúc backend Backstage

Backstage cung cấp coreServices.database để backend plugin nhận Knex client đã được cấu hình trong app-config.yaml. Plugin lấy client qua database.getClient() và dùng Knex để truy vấn hoặc chạy migration.

Một số đặc điểm quan trọng:

- Database service được scope theo plugin.
- Mỗi plugin gọi getClient() có pool Knex riêng.
- Cấu hình chung nằm dưới backend.database.
- Có thể ghi đè client, connection hoặc pool cho một plugin tại backend.database.plugin.<pluginId>.
- Nếu không cấu hình database, một số setup dùng SQLite in-memory; dữ liệu sẽ mất khi backend restart.
- Database service không tự thiết kế schema hay migration cho plugin; plugin phải có chiến lược migration phù hợp.

Ví dụ một plugin lấy client:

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
        database: coreServices.database,
        logger: coreServices.logger,
      },

      async init({ database, logger }) {
        const client = await database.getClient();

        logger.info('Deployment database client is ready');

        // Dùng client để truy vấn hoặc chạy migration.
      },
    });
  },
});
```

Không tạo một Knex client mới cho từng HTTP request. Hãy dùng database service được inject để các request trong cùng plugin chia sẻ pool do Backstage quản lý.

## 2. Connection pool hoạt động như thế nào?

Mở một TCP/TLS connection tới PostgreSQL có chi phí: DNS lookup, TCP handshake, TLS handshake, xác thực và thiết lập session. Nếu mỗi request tạo rồi đóng connection riêng, backend phải lặp lại các bước này liên tục.

Connection pool giữ một tập connection để nhiều thao tác database có thể mượn và trả lại.

```mermaid
flowchart TD
    REQ[HTTP request hoặc scheduled task] --> KNEX[Knex query]
    KNEX --> POOL[Pool của plugin]
    POOL -->|connection rảnh| DB[(PostgreSQL)]
    POOL -->|chưa có connection| WAIT[Chờ acquire]
    WAIT -->|được cấp connection| DB
    DB --> DONE[Query hoàn tất]
    DONE --> RETURN[Trả connection về pool]
    RETURN --> POOL
```

Một pool thường có các giới hạn:

| Thuộc tính | Ý nghĩa |
| --- | --- |
| min | Số connection tối thiểu cần giữ |
| max | Số connection tối đa pool có thể mở |
| idleTimeoutMillis | Thời gian connection rảnh được giữ trước khi đóng |
| acquireTimeoutMillis | Thời gian tối đa chờ mượn connection trước khi báo lỗi |
| createTimeoutMillis | Thời gian tối đa tạo connection mới nếu cấu hình driver/pool hỗ trợ |

min và max được tính cho từng pool. Vì Backstage có pool riêng theo plugin, không được hiểu max: 5 là toàn bộ backend chỉ dùng tối đa năm connection.

### 2.1. Pool min và max

- min: 0 cho phép pool đóng tất cả connection rảnh khi hết nhu cầu.
- min lớn hơn 0 giữ lại một số connection ngay cả khi idle timeout đã hết.
- max giới hạn số connection đồng thời mà pool của plugin được phép mở.
- Khi số request database đồng thời vượt số connection rảnh, request mới phải chờ.
- Nếu thời gian chờ vượt acquireTimeoutMillis, Knex báo lỗi acquire timeout.

Tài liệu Backstage hiện hành cho biết PostgreSQL và MySQL có pool minimum mặc định bằng 0; idle connection có thể được đóng sau timeout. Từ Backstage 1.56, keepalive định kỳ theo plugin cũng mặc định tắt. Hãy kiểm tra release thực tế của portal trước khi dựa vào giá trị mặc định.

### 2.2. Cấu hình pool chung

Ví dụ cấu hình pool giới hạn tối đa năm connection cho mỗi plugin:

```yaml
backend:
  database:
    client: pg
    connection:
      host: ${POSTGRES_HOST}
      port: 5432
      user: ${POSTGRES_USER}
      password: ${POSTGRES_PASSWORD}
    knexConfig:
      pool:
        min: 0
        max: 5
        acquireTimeoutMillis: 30000
        idleTimeoutMillis: 30000
    keepalive: false
```

Các con số trên chỉ là điểm bắt đầu để minh họa. Hãy đo tải, latency, số truy vấn đồng thời và giới hạn của database trước khi chọn giá trị production.

### 2.3. Ghi đè pool cho từng plugin

Nếu Catalog có nhiều truy vấn hơn một plugin báo cáo nhỏ, có thể cấp pool khác nhau:

```yaml
backend:
  database:
    client: pg
    connection:
      host: ${POSTGRES_HOST}
      port: 5432
      user: ${POSTGRES_USER}
      password: ${POSTGRES_PASSWORD}
    knexConfig:
      pool:
        min: 0
        max: 5
        acquireTimeoutMillis: 30000
        idleTimeoutMillis: 30000
    plugin:
      catalog:
        knexConfig:
          pool:
            min: 0
            max: 10
            acquireTimeoutMillis: 30000
            idleTimeoutMillis: 30000
      search:
        knexConfig:
          pool:
            min: 0
            max: 3
            acquireTimeoutMillis: 30000
            idleTimeoutMillis: 30000
```

catalog và search là cấu hình theo plugin ID. Cần kiểm tra merge behavior của Backstage release đang triển khai; phần cấu hình plugin có cùng client type thường kế thừa cấu hình nền và ghi đè các giá trị được chỉ định.

### 2.4. Tính ngân sách connection

Với nhiều replica, tổng số connection có thể tăng nhanh. Có thể ước lượng giới hạn trên:

```text
C_peak = R × Σ(P_i × M_i) + C_admin + C_migration + C_other

R       = số backend replicas
P_i     = số plugin có pool được khởi tạo trên mỗi replica
M_i     = pool.max của plugin i
C_admin = kết nối quản trị/giám sát
C_migration = kết nối chạy migration/deployment
C_other = kết nối từ dịch vụ khác
```

Ví dụ:

- 3 backend replicas.
- 8 plugin có pool hoạt động trên mỗi replica.
- Mỗi pool có max: 5.

Giới hạn lý thuyết từ Backstage là 3 × 8 × 5 = 120 connection, chưa tính migration, admin và hệ thống khác. Đây là upper bound; không có nghĩa tất cả pool luôn mở đủ connection.

Khi sizing:

1. Xác định max_connections của PostgreSQL.
2. Dành chỗ cho các dịch vụ khác, operator, backup và migration.
3. Ước lượng số replica lớn nhất trong lúc rolling deployment hoặc autoscaling.
4. Tính pool tối đa theo từng plugin, không chỉ pool mặc định.
5. Theo dõi connection thực tế và điều chỉnh.
6. Tránh đặt min cao trên nhiều plugin và nhiều replica vì số connection idle sẽ nhân lên.

Đừng giải quyết pool saturation bằng cách tăng max_connections ngay lập tức. Trước tiên xác định request nào giữ connection lâu, có transaction chưa commit, truy vấn chậm hoặc tác vụ nền chạy đồng thời quá nhiều.

### 2.5. Idle timeout và keepalive

idleTimeoutMillis cho phép pool đóng connection rảnh. Giá trị quá thấp có thể làm backend liên tục tạo lại connection; quá cao có thể giữ nhiều connection idle lâu hơn cần thiết.

backend.database.keepalive: true bật lại truy vấn SELECT 1 định kỳ cho từng plugin theo hành vi Backstage cung cấp. Chỉ bật khi database proxy, firewall hoặc network policy đóng connection idle sớm và đã xác nhận keepalive giải quyết đúng vấn đề. Keepalive không thay thế TCP keepalive, timeout hoặc health check ở hạ tầng.

## 3. TLS giữa Backstage và PostgreSQL

TLS mã hóa dữ liệu truyền qua mạng giữa backend và database. Điều này bảo vệ password, query và dữ liệu trả về khỏi bị đọc trên đường truyền.

Cần phân biệt ba việc:

1. **Mã hóa:** dữ liệu được truyền qua kết nối TLS.
2. **Xác minh server:** client kiểm tra certificate có chuỗi tin cậy và tên máy chủ phù hợp.
3. **Xác thực client:** database xác minh user/password, IAM token hoặc client certificate.

Chỉ bật TLS mà không xác minh certificate có thể vẫn để client kết nối tới server giả mạo. Production nên xác minh certificate chain và hostname theo chính sách của database provider.

### 3.1. PostgreSQL server cần certificate

PostgreSQL cần được cấu hình hỗ trợ TLS ở phía server. Server có certificate và private key; client cần tin cậy CA đã ký certificate đó.

Nếu muốn bắt buộc client kết nối bằng TLS, quản trị viên PostgreSQL cần cấu hình hostssl/quy tắc tương ứng trong pg_hba.conf và chính sách SSL của server. Không chỉ dựa vào việc client có ssl option.

Private key của server phải được bảo vệ bằng quyền file phù hợp. PostgreSQL trên Unix yêu cầu key không cho group/world truy cập, thường là mode 0600 hoặc cách bố trí quyền tương đương được tài liệu PostgreSQL hỗ trợ.

### 3.2. Cấu hình Backstage xác minh CA

Backstage dùng PostgreSQL client pg. Có thể cấu hình CA certificate trong connection.ssl.ca; file CA có thể được mount vào container và tham chiếu bằng $file.

```yaml
backend:
  database:
    client: pg
    connection:
      host: ${POSTGRES_HOST}
      port: 5432
      user: ${POSTGRES_USER}
      password: ${POSTGRES_PASSWORD}
      ssl:
        ca:
          $file: /etc/backstage/certs/postgres-ca.pem
```

Trong ví dụ:

- postgres-ca.pem là CA certificate hoặc bundle mà database provider yêu cầu.
- Đường dẫn phải tồn tại trong container/pod chạy backend.
- File nên được mount read-only và cập nhật theo quy trình rotate certificate.
- Certificate của server phải khớp hostname mà backend dùng để kết nối.
- Không commit password hoặc private key vào repository.

Với Amazon RDS, Backstage hướng dẫn dùng RDS certificate bundle ở ssl.ca. Cloud database khác có thể cung cấp CA bundle hoặc yêu cầu cấu hình riêng; hãy theo hướng dẫn của provider.

### 3.3. Vì sao không nên tắt xác minh certificate?

Một số ví dụ cấu hình có thể dùng:

```yaml
ssl:
  rejectUnauthorized: false
```

Cách này làm client không từ chối certificate không được xác minh. Nó có thể giúp kết nối tạm thời với môi trường thử nghiệm, nhưng làm yếu khả năng phát hiện server giả mạo và tấn công man-in-the-middle.

Không dùng rejectUnauthorized: false làm cấu hình production mặc định. Hãy cài đúng CA bundle, sửa hostname hoặc certificate chain thay vì bỏ qua kiểm tra.

### 3.4. Mutual TLS

Một số môi trường yêu cầu client certificate ngoài server certificate. Khi đó:

- PostgreSQL server cần CA tin cậy client certificate.
- pg_hba.conf cần quy tắc hostssl và client certificate verification phù hợp, chẳng hạn clientcert=verify-ca hoặc verify-full.
- Backend cần có client certificate và private key tương ứng.
- Client key phải được bảo vệ như secret.
- Cấu hình chính xác phụ thuộc vào phiên bản pg, PostgreSQL và database provider.

Mutual TLS không thay thế database role. Certificate chứng minh danh tính client ở tầng TLS; PostgreSQL vẫn áp dụng quyền của database role được xác định cho session.

### 3.5. Kiểm tra TLS và xoay certificate

Trước khi production:

1. Kết nối từ chính container/pod của Backstage tới database.
2. Xác nhận TLS đang được sử dụng.
3. Xác nhận certificate chain được tin cậy.
4. Xác nhận hostname/SAN phù hợp.
5. Thử certificate sai hoặc CA không tin cậy và bảo đảm kết nối bị từ chối.
6. Diễn tập thay CA/certificate trong staging.
7. Cập nhật CA bundle trước khi certificate cũ hết hạn.
8. Theo dõi lỗi handshake và thời điểm certificate expiry.

## 4. Database roles và nguyên tắc least privilege

Không nên dùng tài khoản quản trị PostgreSQL như postgres cho backend production. Backend chỉ cần truy cập database/schema phục vụ các plugin được cài.

Một role của PostgreSQL có thể được cấp quyền ở nhiều lớp:

| Lớp | Quyền ví dụ | Dùng cho |
| --- | --- | --- |
| Cluster | SUPERUSER, CREATEDB, CREATEROLE | Quản trị server/role; backend runtime thường không cần |
| Database | CONNECT, CREATE, TEMPORARY | Kết nối hoặc tạo schema/object ở database |
| Schema | USAGE, CREATE | Truy cập hoặc tạo object trong schema |
| Table | SELECT, INSERT, UPDATE, DELETE | Đọc và thay đổi dữ liệu |
| Sequence | USAGE, SELECT, UPDATE | Dùng sequence/identity khi insert và đọc ID |
| Function | EXECUTE | Gọi function được cấp quyền |

### 4.1. Tách tài khoản provision, migration và runtime

Có thể chia trách nhiệm thành ba loại:

| Vai trò | Nhiệm vụ | Quyền cần có |
| --- | --- | --- |
| Provisioner/DBA | Tạo database, role, schema, backup policy | Quyền quản trị cần thiết trong giai đoạn provisioning |
| Migration identity | Tạo/sửa bảng, index, sequence và schema | DDL trong database/schema của plugin |
| Runtime identity | Chạy query khi backend phục vụ request | DML cần thiết và CONNECT/USAGE |

Đây là mô hình quyền mục tiêu. Việc tách migration identity chỉ khả thi khi quy trình triển khai chạy migration bằng identity riêng. Nếu plugin tự chạy client.migrate.latest() trong init, tài khoản được plugin dùng lúc startup cần quyền DDL cho migration đó.

Với Backstage core plugins, hãy kiểm tra migration lifecycle của từng plugin và phiên bản. Không giả định có thể chuyển mọi migration sang một job riêng mà không thay đổi cấu hình hoặc quy trình khởi động.

### 4.2. Database riêng cho từng plugin

Backstage DatabaseManager mặc định tổ chức logical database theo plugin, thường có tên dạng backstage_plugin_<pluginId>. Cách này giúp giảm xung đột tên bảng và phân tách dữ liệu.

Ví dụ DBA tạo database và role riêng cho Catalog:

```sql
-- Chạy bằng tài khoản DBA/provisioner.
CREATE ROLE backstage_catalog LOGIN PASSWORD 'replace-with-secret';

CREATE DATABASE backstage_plugin_catalog
  OWNER backstage_catalog;
```

Tài khoản backstage_catalog có thể quản lý object bên trong database của nó theo quyền sở hữu, nhưng không cần được cấp SUPERUSER, CREATEROLE hoặc CREATEDB ở cấp cluster.

Nếu DBA đã tạo database trước và role ứng dụng không có quyền tạo database, cần bảo đảm database tồn tại trước khi Backstage khởi động. Tài liệu Backstage lưu ý DatabaseManager có thể cần quyền đọc pg_database để kiểm tra database có tồn tại:

```sql
GRANT SELECT ON pg_database TO backstage_catalog;
```

Chỉ cấp quyền đọc catalog này khi cấu hình/phiên bản DatabaseManager của bạn cần kiểm tra sự tồn tại database. Không cấp quyền rộng hơn chỉ để tránh lỗi provisioning.

### 4.3. Cấu hình credential riêng cho plugin

Backstage hỗ trợ cấu hình kết nối riêng theo plugin ID:

```yaml
backend:
  database:
    client: pg
    connection:
      host: ${POSTGRES_HOST}
      port: 5432
      user: ${POSTGRES_DEFAULT_USER}
      password: ${POSTGRES_DEFAULT_PASSWORD}
      ssl:
        ca:
          $file: /etc/backstage/certs/postgres-ca.pem

    plugin:
      catalog:
        connection:
          database: backstage_plugin_catalog
          user: ${CATALOG_DB_USER}
          password: ${CATALOG_DB_PASSWORD}

      search:
        connection:
          database: backstage_plugin_search
          user: ${SEARCH_DB_USER}
          password: ${SEARCH_DB_PASSWORD}
```

Các ví dụ trên minh họa cấu hình riêng khi các plugin dùng cùng client pg. Kiểm tra cách merge connection config của Backstage release đang triển khai. Nếu plugin chọn client type khác base client, cấu hình của plugin có thể được dùng nguyên khối thay vì kế thừa base connection.

Tách role theo plugin giúp một credential bị lộ không mặc nhiên truy cập được dữ liệu của mọi plugin. Tuy vậy, role phải có đúng quyền đối với database đã provision và migration strategy.

### 4.4. Một database dùng nhiều schema

Nếu hạ tầng chỉ cấp một database, Backstage có thể dùng pluginDivisionMode: schema để phân chia schema theo plugin:

```yaml
backend:
  database:
    client: pg
    connection:
      host: ${POSTGRES_HOST}
      port: 5432
      database: backstage
      user: ${POSTGRES_USER}
      password: ${POSTGRES_PASSWORD}
      ssl:
        ca:
          $file: /etc/backstage/certs/postgres-ca.pem
    pluginDivisionMode: schema
    schemaPrefix: backstage_
```

Tên schema có thể được tạo từ prefix và plugin ID, ví dụ backstage_catalog. Kiểm tra giới hạn tên identifier của PostgreSQL và quy tắc đặt tên trong Backstage.

Lưu ý: bật schemaPrefix trên một deployment đã tồn tại có thể khiến Backstage tạo và sử dụng schema mới; cấu hình này không tự chuyển dữ liệu từ schema cũ. Cần có kế hoạch migrate dữ liệu trước khi thay đổi trên production.

Khi dùng chung database, nên cấp cho mỗi role quyền trên schema tương ứng. Tránh cấp CREATE trên schema public cho tất cả role. PostgreSQL cảnh báo rằng người có CREATE trên schema nằm trong search_path có thể tạo object ảnh hưởng cách truy vấn của role khác.

### 4.5. Quyền DML và sequence cho runtime

Nếu migration được chạy bằng identity riêng, runtime role có thể chỉ cần:

- CONNECT vào database.
- USAGE trên schema.
- SELECT, INSERT, UPDATE, DELETE trên các bảng cần thiết.
- Quyền sequence cần thiết cho thao tác insert và đọc ID.

Các GRANT bên dưới giả định schema catalog_data thuộc sở hữu của backstage_catalog_migrator và migration thực sự tạo object bằng role đó. Nếu object được tạo bởi role khác, phải điều chỉnh FOR ROLE trong default privileges cho đúng owner; PostgreSQL không áp dụng default privileges của một role cho object do role khác tạo.

Ví dụ minh họa cho schema catalog_data:

```sql
GRANT CONNECT ON DATABASE backstage TO backstage_catalog_runtime;

GRANT USAGE ON SCHEMA catalog_data TO backstage_catalog_runtime;

GRANT SELECT, INSERT, UPDATE, DELETE
  ON ALL TABLES IN SCHEMA catalog_data
  TO backstage_catalog_runtime;

GRANT USAGE, SELECT, UPDATE
  ON ALL SEQUENCES IN SCHEMA catalog_data
  TO backstage_catalog_runtime;
```

Quyền trên object hiện có không tự động áp dụng cho object được tạo sau này. Có thể cấu hình default privileges cho role tạo bảng:

```sql
ALTER DEFAULT PRIVILEGES
  FOR ROLE backstage_catalog_migrator
  IN SCHEMA catalog_data
  GRANT SELECT, INSERT, UPDATE, DELETE ON TABLES
  TO backstage_catalog_runtime;

ALTER DEFAULT PRIVILEGES
  FOR ROLE backstage_catalog_migrator
  IN SCHEMA catalog_data
  GRANT USAGE, SELECT, UPDATE ON SEQUENCES
  TO backstage_catalog_runtime;
```

Tên database, schema và role phải thay theo môi trường. Các câu lệnh trên là ví dụ PostgreSQL; hãy thử trong database staging và xác nhận migration/runtime thực sự dùng đúng role trước khi áp dụng. Nếu dùng schema mode, DBA cần bảo đảm role migration sở hữu schema của plugin và runtime role chỉ được USAGE cùng quyền DML cần thiết.

## 5. Migration và quyền DDL

Knex hỗ trợ migration, nhưng plugin phải chọn cách chạy migration. Ví dụ trong plugin init:

```ts
const client = await database.getClient();

if (!database.migrations?.skip) {
  await client.migrate.latest({
    directory: migrationsDir,
  });
}
```

Nếu migration chạy trong quá trình khởi động, tài khoản kết nối phải tạo/sửa các bảng, index và sequence liên quan trong schema của plugin. Cấp quyền DDL có phạm vi đúng database/schema; không cần cấp quyền quản trị cluster.

Một số cách tổ chức:

1. **Migration lúc startup:** đơn giản cho plugin nhỏ; runtime identity cần quyền DDL ở schema đó.
2. **Migration trong deployment pipeline:** migration identity chạy trước khi rollout backend; runtime identity có thể chỉ có DML.
3. **Migration có kiểm soát:** yêu cầu approval cho thay đổi schema rủi ro, có backup và kế hoạch rollback.

Không chạy migration đồng thời từ nhiều job độc lập nếu không có cơ chế lock/coordination. Knex migrations có bảng trạng thái migration; hãy kiểm tra lock và hành vi retry khi rollout nhiều replica.

### 5.1. Kiểm tra quyền theo thao tác

| Thao tác | Quyền cần xem xét |
| --- | --- |
| Kết nối database | CONNECT |
| Tìm schema | USAGE |
| Tạo bảng/index | CREATE trên schema và quyền owner phù hợp |
| Đọc bảng | SELECT |
| Ghi bản ghi | INSERT |
| Sửa bản ghi | UPDATE |
| Xóa bản ghi | DELETE |
| Dùng sequence | USAGE/SELECT/UPDATE theo thao tác |
| Chạy migration | DDL trong phạm vi schema/database cần thiết |

Nếu gặp permission denied for schema, kiểm tra USAGE và CREATE trên schema. Nếu gặp lỗi trên table/sequence, kiểm tra privilege của object cụ thể và default privileges cho object mới.

## 6. Bảo vệ credential và cấu hình kết nối

Database password, IAM token, CA bundle và client private key đều cần được quản lý như thông tin nhạy cảm.

Nguyên tắc:

- Dùng secret manager hoặc cơ chế inject secret của nền tảng triển khai.
- Dùng biến môi trường/config secret thay vì ghi password trực tiếp vào file tracked.
- Không in connection string, password hoặc token vào log.
- Không đưa database credential vào frontend config.
- Hạn chế quyền đọc secret trong namespace/container.
- Rotate credential theo lịch và có quy trình cập nhật đồng bộ.
- Khi rotate password, có thể dùng giai đoạn chuyển tiếp hoặc credential overlap nếu database/provider hỗ trợ.
- Dùng IAM database authentication hoặc workload identity nếu provider và Backstage version hỗ trợ.
- CA certificate không phải private key, nhưng vẫn cần quản lý version và thời hạn.

Backstage hỗ trợ một số phương thức xác thực PostgreSQL trên cloud như Azure Entra, Google Cloud IAM và AWS RDS IAM. Các phương thức này cần cấu hình riêng theo provider; ví dụ RDS IAM yêu cầu role DB phù hợp, quyền rds-db:connect cho workload identity và TLS.

## 7. Scheduled tasks và áp lực lên connection pool

Trong DEVOPS_BACKSTAGE, plugin có thể chạy scheduled task để đồng bộ Catalog, cập nhật trạng thái deployment, làm mới cache hoặc thu thập release metadata.

Các tác vụ nền dùng chung pool với request của plugin nếu chúng gọi cùng DatabaseService. Vì vậy:

- Giới hạn concurrency của tác vụ nền.
- Tránh giữ transaction trong lúc gọi API bên ngoài.
- Không giữ connection trong thời gian chờ network.
- Đọc/ghi theo batch có kích thước phù hợp.
- Commit transaction sớm và trả connection ngay khi hoàn tất.
- Tránh chạy đồng thời nhiều lần cùng một job trên nhiều replica nếu job không được thiết kế cho distributed execution.
- Đưa tác vụ dài hoặc nặng sang queue/worker riêng khi cần.

Một tác vụ đồng bộ chậm có thể giữ connection lâu và làm HTTP request chờ pool. Khi điều tra acquire timeout, cần xem cả traffic HTTP và scheduler.

## 8. Quan sát và chẩn đoán

### 8.1. Theo dõi ở PostgreSQL

Có thể dùng pg_stat_activity để xem connection, trạng thái và thời gian chạy:

```sql
SELECT
  usename,
  datname,
  state,
  count(*) AS connections
FROM pg_stat_activity
GROUP BY usename, datname, state
ORDER BY connections DESC;
```

Kiểm tra các session chạy lâu:

```sql
SELECT
  pid,
  usename,
  datname,
  state,
  wait_event_type,
  wait_event,
  now() - query_start AS query_age,
  left(query, 160) AS query_sample
FROM pg_stat_activity
WHERE state <> 'idle'
ORDER BY query_start;
```

Không chia sẻ query sample nếu có thể chứa dữ liệu nhạy cảm. Giới hạn quyền truy cập dashboard và log database.

### 8.2. Theo dõi phía Backstage

Theo dõi:

- Số connection hiện tại so với max_connections.
- Connection theo database role và plugin database.
- Pool acquire timeout và số request chờ.
- Query latency và transaction duration.
- Số connection idle và idle-in-transaction.
- Lỗi TLS handshake và xác minh certificate.
- Lỗi authentication hoặc permission.
- Migration duration, lock và startup failures.
- Tác vụ nền có thời gian chạy tăng bất thường.

Nếu có instrumentation cho Knex pool, theo dõi số connection đang dùng, rảnh, đang chờ acquire và đang tạo mới. Tên metric cụ thể phụ thuộc instrumentation của ứng dụng; không giả định mọi Backstage installation đã xuất sẵn các metric này.

### 8.3. Bảng lỗi thường gặp

| Lỗi/triệu chứng | Nguyên nhân thường gặp | Hướng xử lý |
| --- | --- | --- |
| Knex timeout acquiring a connection | Pool hết connection, query/transaction giữ connection lâu | Kiểm tra concurrency, query chậm, transaction và pool budget |
| too many clients already | Tổng connection từ nhiều replica/plugin vượt giới hạn DB | Tính lại tổng pool max, giảm replica/pool hoặc điều chỉnh DB sau khi đánh giá |
| password authentication failed | Secret sai, role bị khóa hoặc password đã rotate | Kiểm tra secret injection, role và thời điểm rotation |
| no pg_hba.conf entry | Client host/TLS/auth method không khớp rule server | Kiểm tra network source, hostssl và authentication rule |
| certificate verify failed | CA sai/hết hạn hoặc hostname không khớp | Cập nhật CA bundle và xác minh hostname/SAN |
| permission denied for database | Thiếu CONNECT hoặc database chưa được provision | Cấp quyền đúng database và xác nhận database tồn tại |
| permission denied for schema | Thiếu USAGE/CREATE | Cấp quyền đúng schema theo migration/runtime role |
| permission denied for table | Thiếu privilege DML hoặc default privileges | Kiểm tra GRANT trên bảng/sequence hiện có và mới |
| relation does not exist | Migration chưa chạy hoặc search_path/schema sai | Kiểm tra migration table, schema và cấu hình plugin division |
| Migration lock bị giữ | Migration trước thất bại hoặc chạy đồng thời | Kiểm tra migration state, xử lý lock theo quy trình an toàn |

Không xóa migration lock hoặc bảng migration một cách tùy tiện. Trước tiên xác định process nào giữ lock, migration nào đã chạy và schema có ở trạng thái một phần hay không.

## 9. Quy trình triển khai an toàn

Một quy trình có thể áp dụng cho plugin database của DEVOPS_BACKSTAGE:

1. Xác định database, plugin ID, schema và loại dữ liệu cần lưu.
2. Ước lượng pool budget theo số plugin và số replica tối đa.
3. DBA provision database/role/schema trước nếu backend runtime không có quyền tạo chúng.
4. Cấu hình connection riêng cho plugin nếu cần tách credential.
5. Thiết lập TLS với CA bundle và xác minh hostname.
6. Cấp quyền CONNECT, schema, table và sequence theo nhu cầu.
7. Quyết định migration chạy lúc startup hay qua deployment pipeline.
8. Kiểm tra secret injection và certificate mount trong container.
9. Chạy test kết nối, migration và truy vấn CRUD trong staging.
10. Kiểm tra role runtime không thể tạo database hoặc quản trị role.
11. Diễn tập rotate password/CA và xác nhận backend phục hồi.
12. Triển khai canary hoặc một replica trước, theo dõi pool và database metrics.
13. Mở rộng rollout khi connection, latency và error rate ổn định.

### 9.1. Checklist trước production

- [ ] PostgreSQL database đã được provision theo plugin hoặc schema strategy.
- [ ] Pool max được tính theo số replica và plugin.
- [ ] Pool min không giữ nhiều connection idle không cần thiết.
- [ ] Acquire timeout và idle timeout phù hợp với latency thực tế.
- [ ] TLS bật và CA/hostname verification thành công.
- [ ] Không dùng rejectUnauthorized: false làm cấu hình production.
- [ ] Runtime role không phải superuser và không có CREATEDB/CREATEROLE nếu không cần.
- [ ] Migration identity có đúng quyền DDL trong phạm vi được giao.
- [ ] Runtime role chỉ có quyền DML cần thiết nếu migration chạy riêng.
- [ ] Quyền schema/table/sequence và default privileges đã được kiểm tra.
- [ ] Credential và CA bundle được inject an toàn.
- [ ] Có kế hoạch backup, restore, migration và rollback.
- [ ] Có dashboard/alert cho connection saturation, query latency và certificate expiry.

## 10. Bài thực hành: cấu hình PostgreSQL cho Catalog và Search

**Bối cảnh:** DEVOPS_BACKSTAGE chạy ba backend replicas. Catalog có lưu lượng đọc/ghi cao; Search có tải nhỏ hơn. Cả hai dùng PostgreSQL managed database và kết nối qua TLS.

**Nhiệm vụ:**

1. Xác định giới hạn connection của PostgreSQL và phần ngân sách dành cho Backstage.
2. Tính pool max theo số replica và plugin.
3. Cấu hình pool chung với min: 0, max phù hợp và timeout.
4. Ghi đè pool cho Catalog và Search theo tải dự kiến.
5. Provision database riêng hoặc schema riêng cho từng plugin.
6. Tạo role riêng cho Catalog và Search.
7. Không cấp superuser, CREATEDB hoặc CREATEROLE cho backend runtime.
8. Cài CA bundle vào container và cấu hình connection.ssl.ca.
9. Xác nhận kết nối bị từ chối khi dùng CA sai.
10. Chạy migration bằng identity có quyền DDL phù hợp.
11. Kiểm tra runtime role chỉ thực hiện các thao tác được cấp.
12. Chạy thử request HTTP đồng thời với scheduled task để quan sát pool.
13. Dùng pg_stat_activity để so sánh connection thực tế với ước lượng.
14. Ghi lại phương án rotate password, CA và khôi phục khi DB unavailable.

Mẫu ghi chép:

```markdown
# Backstage Database Operations Review

## Topology
- Backstage replicas:
- Plugin IDs:
- PostgreSQL max_connections:
- Other connection consumers:

## Pool budget
- Plugin:
- Pool min:
- Pool max:
- Acquire timeout:
- Idle timeout:
- Estimated peak connections:

## TLS
- TLS required by server:
- CA bundle:
- Hostname verification:
- Client certificate required:
- Certificate rotation plan:

## Database roles
- Provisioner:
- Migration identity:
- Runtime identity:
- Database/schema:
- CONNECT/USAGE/CREATE:
- Table privileges:
- Sequence privileges:
- Cluster-level privileges:

## Validation
- Connection test:
- TLS invalid-CA test:
- Migration test:
- Runtime permission test:
- Concurrent request/task test:
- pg_stat_activity observation:

## Operations
- Backup/restore:
- Secret rotation:
- Certificate expiry alert:
- Pool saturation alert:
- Rollback owner:
```

### Tiêu chí tự đánh giá

- Giải thích được vì sao mỗi plugin có pool riêng.
- Tính được connection budget cho nhiều replica.
- Chọn min/max và timeout dựa trên tải, không sao chép máy móc.
- Cấu hình CA và xác minh server certificate.
- Phân biệt TLS với database authentication.
- Tách quyền provision, migration và runtime.
- Biết khi nào DatabaseManager cần database đã được provision sẵn.
- Kiểm tra đúng quyền database, schema, table và sequence.
- Theo dõi được pool saturation và scheduled-task pressure.
- Có kế hoạch backup, rotation, rollout và rollback.

## 11. Kết nối với các năng lực DEVOPS_BACKSTAGE

Quản lý pool, TLS và quyền database là nền tảng vận hành cho các năng lực developer portal:

- **Software Catalog:** lưu entity, ownership, relation và trạng thái ingestion; pool phải chịu được các đợt đồng bộ lớn.
- **Software Templates:** backend actions có thể tạo metadata hoặc lưu trạng thái tác vụ.
- **TechDocs:** metadata và trạng thái build/publish có thể được plugin lưu trữ.
- **Search:** indexing và query có thể tạo tải database khác với Catalog.
- **Identity và Permission:** dữ liệu user, group, credential mapping cần được bảo vệ bằng role và schema scope phù hợp.
- **CI/CD và cloud integration:** scheduled task và plugin tích hợp cần giới hạn transaction, pool và quyền database.
- **Platform operations:** TLS, backup, migration, observability và rotation giúp portal vận hành bền vững.

Mỗi plugin cần có ngân sách connection và phạm vi dữ liệu rõ ràng. Database role chỉ nên có quyền cần thiết cho database/schema mà plugin sở hữu; TLS phải xác minh được server; migration phải có quy trình và identity phù hợp.

## Tài liệu tham khảo

Tài liệu chính thức:

- [Backstage Database Service](https://backstage.io/docs/backend-system/core-services/database/): DatabaseService, Knex client, pool theo plugin, min pool và keepalive.
- [Backstage Database Configuration](https://backstage.io/docs/getting-started/config/database/): cấu hình PostgreSQL, environment variables, TLS CA bundle và cloud IAM authentication.
- [Configuring Plugin Databases](https://backstage.io/docs/tutorials/configuring-plugin-databases/): database riêng theo plugin, connection riêng, database provisioning và privilege check.
- [Switching Backstage from SQLite to PostgreSQL](https://backstage.io/docs/tutorials/switching-sqlite-postgres/): pool settings và plugin division mode.
- [Knex Guide](https://knexjs.org/guide/): pool, connection options và PostgreSQL driver configuration.
- [PostgreSQL Secure TCP/IP Connections with SSL](https://www.postgresql.org/docs/current/ssl-tcp.html): TLS server, certificate, client certificate và cấu hình bảo mật.
- [PostgreSQL Privileges](https://www.postgresql.org/docs/current/ddl-priv.html): quyền database object, GRANT và REVOKE.
- [PostgreSQL Schemas and Privileges](https://www.postgresql.org/docs/current/ddl-schemas.html): schema USAGE/CREATE, search_path và bảo vệ schema public.
