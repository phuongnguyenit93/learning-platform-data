# Quản lý migration dữ liệu cùng phiên bản ứng dụng

## 1. Mục tiêu bài học

Trong module **DEVOPS_BACKSTAGE**, Backstage kết hợp **Software Catalog**, metadata sở hữu, **Software Templates** và **TechDocs** thành trải nghiệm tự phục vụ cho lập trình viên. Các backend plugin lưu cấu hình, trạng thái tác vụ, lịch sử triển khai và metadata tích hợp trong database. Khi schema thay đổi, đội Platform phải triển khai migration cùng phiên bản ứng dụng sao cho dữ liệu được bảo toàn và các backend instance đang chạy vẫn tương thích trong suốt quá trình nâng cấp.

Migration dữ liệu là một phần của release. Một phiên bản ứng dụng mới có thể cần thêm bảng, cột, index, constraint hoặc chuyển đổi dữ liệu cũ. Nếu migration chạy sai thời điểm, chạy lặp, không tương thích với code cũ hoặc không có kế hoạch phục hồi, portal có thể ngừng hoạt động dù image ứng dụng đã build thành công.

Sau bài học, người học có thể:

1. Hiểu vai trò của Database Service và Knex trong Backstage backend plugin.
2. Phân biệt phiên bản ứng dụng với phiên bản schema/database migration.
3. Tạo và chạy migration bằng Knex.
4. Đóng gói migration files cùng backend plugin.
5. Lập kế hoạch tương thích schema khi rolling deployment.
6. Dùng chiến lược expand–migrate–contract để tránh downtime.
7. Chọn thời điểm chạy migration: plugin startup hay migration job riêng.
8. Quản lý migration lock, transaction, backfill và rollback.
9. Kiểm thử nâng cấp từ schema cũ và xác minh dữ liệu sau migration.

## 2. Vì sao phải quản lý migration cùng phiên bản ứng dụng?

Ứng dụng và database có vòng đời khác nhau:

- **Phiên bản ứng dụng** xác định code, dependency, API và cách plugin đọc/ghi dữ liệu.
- **Phiên bản schema** xác định cấu trúc bảng, cột, index, constraint và kiểu dữ liệu hiện có.
- **Migration history** ghi nhận những thay đổi schema nào đã được áp dụng vào database.

Ba thứ này liên quan chặt chẽ nhưng không phải một. Deploy image mới không tự động làm schema thay đổi; ngược lại, chạy migration không có nghĩa tất cả backend instance đã chuyển sang code mới.

Ví dụ, Release Insights hiện lưu tên môi trường trong cột `environment_name`. Phiên bản mới muốn dùng cột `environment`:

1. Code cũ chỉ đọc/ghi `environment_name`.
2. Migration thêm cột `environment`.
3. Code mới bắt đầu ghi cả hai cột và đọc dữ liệu theo quy tắc tương thích.
4. Dữ liệu cũ được backfill sang cột mới.
5. Sau khi toàn bộ instance cũ đã được gỡ bỏ, code chuyển sang chỉ dùng cột mới.
6. Một migration sau đó mới xóa cột cũ.

Nếu xóa cột cũ ngay khi deploy code mới, instance cũ đang chạy trong rolling update có thể gặp lỗi SQL. Vì vậy, schema phải tương thích với tất cả phiên bản ứng dụng có thể cùng tồn tại trong thời gian rollout và rollback.

## 3. Database Service trong Backstage

Backend system cung cấp `coreServices.database` để plugin truy cập database thông qua Knex. Database Service có các đặc điểm:

- Cấp một Knex client theo scope của plugin.
- Giúp mỗi plugin có logical database riêng để giảm xung đột dữ liệu.
- Xử lý kết nối theo cấu hình `backend.database`.
- Có thể tạo logical database theo quy tắc của backend operator.
- Không tự quản lý schema migration cho plugin.

Nếu không cấu hình `backend.database`, plugin có thể nhận một SQLite 3 database chạy trong memory. Dữ liệu trong database này mất khi service restart. Cơ chế này hữu ích cho local development và test; production cần cấu hình database bền vững.

### 3.1. Cấu hình database production

Ví dụ dùng PostgreSQL:

~~~yaml
backend:
  database:
    client: pg
    connection:
      host: ${POSTGRES_HOST}
      port: ${POSTGRES_PORT}
      user: ${POSTGRES_USER}
      password: ${POSTGRES_PASSWORD}
      database: backstage
~~~

Các giá trị kết nối được đưa vào qua environment/secret manager của môi trường triển khai. Không commit password hoặc connection string chứa secret vào repository.

PostgreSQL là lựa chọn production phổ biến trong Backstage. SQLite in-memory phù hợp cho local test. Nếu dùng database engine khác, phải kiểm thử migration trên đúng engine đó vì cú pháp DDL, transaction, index và locking có thể khác nhau.

### 3.2. Database isolation theo plugin

Database Service cấp database client trong ngữ cảnh plugin. Vì vậy:

- Plugin không nên đọc trực tiếp bảng nội bộ của plugin khác.
- Không dựa vào tên bảng của plugin khác như một API.
- Mỗi plugin tự sở hữu migration history và schema của mình.
- Module chạy trong logical database của plugin đích cần đặt tên bảng và migration bookkeeping riêng để tránh va chạm.

Nếu một module Catalog bổ sung bảng vào logical database của Catalog, hãy dùng prefix riêng cho bảng và migration state table. Không dùng chung tên migration table mặc định với plugin đích nếu cả hai có bộ migration độc lập.

## 4. Migration là trách nhiệm của plugin

Backstage Database Service cung cấp Knex client, nhưng framework không tự định nghĩa hoặc chạy migration schema cho mọi plugin. Plugin phải:

1. Lưu migration files trong package.
2. Lấy Knex client qua `database.getClient()`.
3. Xác định thư mục migration trong package.
4. Gọi `knex.migrate.latest()` hoặc công cụ migration đã chọn.
5. Chỉ khởi tạo logic phụ thuộc schema sau khi migration cần thiết đã hoàn tất.

Knex là lựa chọn phổ biến của các plugin Backstage. Có thể dùng công cụ khác nếu có lý do kỹ thuật rõ ràng, nhưng cần bảo đảm migration history, locking, transaction, đóng gói và kiểm soát release tương đương.

## 5. Tạo migration với Knex

### 5.1. Cấu trúc package

Ví dụ package backend:

~~~text
plugins/release-history-backend/
├── package.json
├── migrations/
│   ├── 20261101090000_create_release_history.js
│   └── 20261115120000_add_environment_and_status.js
└── src/
    ├── plugin.ts
    ├── index.ts
    └── service/
        └── ReleaseHistoryStore.ts
~~~

Mỗi migration là một thay đổi nhỏ, có thứ tự và tên duy nhất. Thường dùng timestamp cùng mô tả ngắn để dễ sắp xếp và tra cứu.

### 5.2. Tạo file migration

Trong workspace Backstage:

~~~sh
yarn workspace @internal/plugin-release-history-backend add knex
yarn workspace @internal/plugin-release-history-backend knex migrate:make create_release_history --migrations-directory ./migrations
~~~

Lệnh đầu thêm Knex vào package cần dùng API/types hoặc CLI. Lệnh thứ hai tạo migration file mới trong thư mục migrations. Có thể tạo file thủ công nếu team có generator riêng, nhưng vẫn cần giữ quy ước đặt tên và định dạng mà Knex nhận diện.

### 5.3. Viết migration up/down

Migration đầu tiên tạo bảng lịch sử release:

~~~js
// migrations/20261101090000_create_release_history.js
exports.up = async function up(knex) {
  await knex.schema.createTable('release_history', table => {
    table.uuid('id').primary();
    table.string('component', 255).notNullable();
    table.string('version', 128).notNullable();
    table.string('environment_name', 64).notNullable();
    table.timestamp('created_at').notNullable().defaultTo(knex.fn.now());
    table.index(
      ['component', 'environment_name'],
      'release_history_component_environment_idx',
    );
  });
};

exports.down = async function down(knex) {
  await knex.schema.dropTableIfExists('release_history');
};
~~~

`up` áp dụng thay đổi schema; `down` hoàn tác migration tương ứng. Nên viết `down` có thể đảo ngược với migration `up` trong môi trường development/test. Tuy nhiên, không được mặc định rằng mọi migration production đều có thể rollback an toàn sau khi ứng dụng đã ghi dữ liệu theo schema mới.

Migration thứ hai mở rộng schema bằng cột môi trường mới và trạng thái:

~~~js
// migrations/20261115120000_add_environment_and_status.js
exports.up = async function up(knex) {
  await knex.schema.alterTable('release_history', table => {
    table.string('environment', 64).nullable();
    table.string('status', 32).nullable();
  });
};

exports.down = async function down(knex) {
  await knex.schema.alterTable('release_history', table => {
    table.dropColumn('environment');
    table.dropColumn('status');
  });
};
~~~

Đặt cột mới nullable ở giai đoạn expand giúp code cũ tiếp tục insert mà không cần biết cột mới. Chỉ thêm NOT NULL sau khi dữ liệu đã được backfill và mọi writer đã cung cấp giá trị.

### 5.4. Không sửa migration đã phát hành

Khi migration đã chạy trên bất kỳ môi trường dùng chung nào:

- Không đổi nội dung file migration cũ.
- Không đổi tên file đã được ghi nhận trong migration history.
- Không xóa file cũ khỏi package.
- Tạo migration mới để sửa schema tiếp theo.

Knex lưu migration đã chạy trong bảng lịch sử, thường là `knex_migrations`. Bảng này giúp công cụ biết file nào đã hoàn tất và batch nào đã được áp dụng. Nếu sửa file cũ sau khi production đã chạy, các môi trường có thể có cùng migration name nhưng schema khác nhau.

## 6. Gắn migration vào backend plugin

Plugin lấy database service, resolve thư mục migration từ package và chạy migration:

~~~ts
import {
  coreServices,
  createBackendPlugin,
  resolvePackagePath,
} from '@backstage/backend-plugin-api';

export const releaseHistoryPlugin = createBackendPlugin({
  pluginId: 'release-history',
  register(env) {
    env.registerInit({
      deps: {
        database: coreServices.database,
        logger: coreServices.logger,
        httpRouter: coreServices.httpRouter,
      },
      async init({ database, logger, httpRouter }) {
        const knex = await database.getClient();
        const migrationsDir = resolvePackagePath(
          '@internal/plugin-release-history-backend',
          'migrations',
        );

        if (!database.migrations?.skip) {
          logger.info('Running Release History database migrations');
          await knex.migrate.latest({
            directory: migrationsDir,
          });
        }

        const store = new ReleaseHistoryStore(knex);
        httpRouter.use(await createRouter({ store, logger }));
      },
    });
  },
});
~~~

Thứ tự rất quan trọng: plugin chạy migration cần thiết trước khi tạo service hoặc đăng ký route có thể truy vấn schema mới. Nếu migration thất bại, init cần thất bại để backend không báo plugin đã sẵn sàng trong khi database chưa đúng cấu trúc.

### 6.1. Đóng gói thư mục migrations

Khi package được publish hoặc đóng vào backend image, migration files phải có trong artifact. Trong `package.json`:

~~~json
{
  "files": [
    "dist",
    "migrations"
  ]
}
~~~

Nếu thiếu thư mục `migrations` trong package artifact, local development có thể chạy được nhưng production image không tìm thấy file để thực thi. Hãy kiểm tra nội dung package tarball hoặc container image trong CI.

### 6.2. Bỏ qua migration khi database read-only

Database Service có thuộc tính `database.migrations?.skip`. Plugin có thể tôn trọng thuộc tính này khi migration được quản lý bởi quy trình triển khai riêng hoặc database connection chỉ có quyền đọc.

Không bật skip để che giấu migration lỗi. Nếu plugin cần schema version mới mà migration chưa chạy, ứng dụng có thể khởi động nhưng lỗi ở request đầu tiên. Pipeline phải xác minh migration đã hoàn tất trước khi deploy code phụ thuộc vào schema mới.

## 7. Knex migration history, transaction và lock

Knex dùng migration history để theo dõi migration đã áp dụng và migration còn chờ. Một số thao tác thường dùng:

| API/CLI | Công dụng |
| --- | --- |
| `knex.migrate.latest()` | Chạy tất cả migration chưa được áp dụng |
| `knex.migrate.list()` | Liệt kê migration đã chạy và đang chờ |
| `knex.migrate.currentVersion()` | Đọc migration version hiện tại |
| `knex.migrate.rollback()` | Hoàn tác batch migration gần nhất |
| `knex.migrate.up()` | Chạy migration tiếp theo hoặc migration chỉ định |
| `knex.migrate.down()` | Hoàn tác migration cuối hoặc migration chỉ định |

Knex chạy từng migration trong transaction theo mặc định nếu database/DDL hỗ trợ. Transaction giúp migration thất bại không để lại một phần thay đổi trong nhiều trường hợp. Một số DDL hoặc thao tác index đặc thù không chạy được trong transaction; chỉ tắt transaction cho migration đó khi đã kiểm tra giới hạn của database engine.

### 7.1. Migration lock

Knex sử dụng lock table để tránh nhiều process chạy cùng một batch migration đồng thời. Process lấy lock trước khi chạy migration; process khác phải chờ lock được giải phóng.

Lock giúp giảm nguy cơ hai replica cùng áp dụng một migration. Tuy vậy, lock không thay thế quy trình release có kiểm soát:

- Migration dài có thể khiến các replica khác chờ trong startup.
- Nếu process crash khi giữ lock, migration có thể bị chặn cho tới khi lock được xử lý.
- DDL có thể giữ lock trên bảng nghiệp vụ và ảnh hưởng request đang chạy.
- Một migration có thể chạy thành công nhưng code cũ không tương thích với schema mới.

Nếu đã xác minh không còn migration process đang chạy nhưng Knex báo migration lock bị kẹt, có thể dùng `knex migrate:unlock` theo quy trình vận hành của Knex. Không xóa lock table thủ công hoặc unlock khi migration vẫn đang chạy.

## 8. Phiên bản ứng dụng và schema compatibility

Không nên gắn một migration duy nhất với một phiên bản app rồi giả định rollback app sẽ tự rollback schema. Cần xác định tập schema mà mỗi phiên bản code có thể đọc/ghi.

Ví dụ:

| Giai đoạn | App version | Schema version | Hành vi |
| --- | --- | --- | --- |
| Ban đầu | v1 | S1 | Chỉ dùng `environment_name` |
| Expand | v1 | S2 | Schema có cả `environment_name` và `environment`; code v1 vẫn hoạt động |
| Dual-write | v2 | S2 | Code v2 ghi cả hai cột, đọc fallback tương thích |
| Switch read | v3 | S2 | Code v3 đọc `environment`; có thể tiếp tục ghi cả hai trong thời gian rollback |
| Contract | v4 | S3 | Schema bỏ cột cũ sau khi không còn app cũ |

Trong rolling deployment, v1 và v2 có thể cùng chạy trong một khoảng thời gian. Vì vậy S2 phải tương thích với cả hai. Chỉ khi v1/v2 không còn instance và hết thời gian rollback mới nên loại bỏ cấu trúc cũ.

### 8.1. Expand–migrate–contract

Chiến lược này chia thay đổi không tương thích thành các release nhỏ:

~~~mermaid
flowchart LR
  A["S1: legacy column"] --> B["Expand S2<br/>add nullable new column"]
  B --> C["App v2<br/>dual read/write"]
  C --> D["Backfill old rows"]
  D --> E["App v3<br/>read new column"]
  E --> F["Wait for old app versions<br/>and rollback window to end"]
  F --> G["Contract S3<br/>drop legacy column"]
~~~

**Expand:** thêm bảng/cột/index mới theo cách code cũ vẫn chạy được. Tránh xóa hoặc rename trực tiếp đối tượng mà code cũ đang dùng.

**Migrate:** triển khai code hỗ trợ cả schema cũ và mới; dual-write nếu cần; backfill dữ liệu cũ theo batch; xác minh số lượng và tính đúng đắn.

**Contract:** sau khi mọi instance cũ đã được gỡ bỏ và không còn cần rollback về code cũ, mới xóa cột/bảng/index cũ.

### 8.2. Vì sao không rename hoặc drop ngay?

Giả sử app v1 truy vấn `environment_name`. Nếu migration rename cột thành `environment` trước khi mọi instance v1 dừng, request từ instance cũ sẽ lỗi. Nếu deploy app v2 trước migration, code mới truy vấn cột chưa tồn tại và cũng lỗi.

Expand–contract tạo một giai đoạn schema chứa cả hai cấu trúc, cho phép code cũ và code mới cùng hoạt động trong lúc rollout.

## 9. Backfill dữ liệu lớn

Migration schema và data backfill có đặc điểm vận hành khác nhau:

- **Schema migration:** thêm cột, bảng, index hoặc constraint; thường cần hoàn tất trước khi code mới dùng cấu trúc.
- **Data backfill:** đọc và chuyển đổi nhiều bản ghi hiện có; có thể mất nhiều phút/giờ và gây tải lên database.

Với bảng nhỏ, backfill có thể nằm trong migration nếu transaction và thời gian chạy được kiểm soát. Với bảng lớn, nên tách thành job có thể chạy lại:

1. Chia dữ liệu thành batch theo primary key hoặc cursor ổn định.
2. Mỗi batch xử lý số lượng giới hạn.
3. Ghi checkpoint hoặc watermark để biết đã tới đâu.
4. Thiết kế thao tác idempotent để chạy lại không làm sai dữ liệu.
5. Giới hạn tốc độ để không cạnh tranh connection với request production.
6. Ghi progress, số bản ghi thành công và số lỗi.
7. Có thể pause/resume và retry những bản ghi lỗi.

Không chạy một câu lệnh update toàn bảng trong startup của mọi backend replica nếu nó có thể khóa bảng lâu hoặc làm readiness timeout. Tác vụ backfill lớn nên được vận hành như một job có lịch, có giám sát và có quyền database phù hợp.

### 9.1. Ví dụ backfill theo batch

Ví dụ minh họa cách xử lý theo dải ID:

~~~ts
import type { Knex } from 'knex';

async function backfillEnvironment(knex: Knex) {
  const batchSize = 500;
  let lastId: string | undefined;

  while (true) {
    const query = knex('release_history').select('id', 'environment_name');
    if (lastId) {
      query.where('id', '>', lastId);
    }
    const rows = await query.orderBy('id').limit(batchSize);

    if (rows.length === 0) {
      break;
    }

    await knex.transaction(async trx => {
      for (const row of rows) {
        await trx('release_history')
          .where({ id: row.id })
          .whereNull('environment')
          .update({ environment: row.environment_name });
      }
    });

    lastId = rows[rows.length - 1].id;
  }
}
~~~

Đây là khung minh họa, cần điều chỉnh theo kiểu primary key, thứ tự sort và mức tải của database thực tế. Điều kiện `whereNull('environment')` giúp chạy lại không ghi đè dữ liệu đã được chuyển đổi hoặc cập nhật bởi code mới.

Nếu bảng có ID không tuần tự hoặc dữ liệu được thêm trong khi backfill, cần xác định snapshot/cutoff hoặc dùng watermark và một lượt reconciliation cuối để không bỏ sót bản ghi mới.

## 10. Chọn thời điểm chạy migration

Có hai mô hình triển khai phổ biến.

### 10.1. Migration trong plugin startup

Plugin gọi `knex.migrate.latest()` trong `init`. Ưu điểm:

- Đơn giản, không cần bước triển khai riêng.
- Plugin không đăng ký route trước khi schema sẵn sàng.
- Knex lock bảo vệ các process cùng chạy migration.
- Phù hợp plugin nhỏ, migration nhanh và tương thích ngược.

Hạn chế:

- Nhiều replica có thể cùng chờ lock.
- Startup/readiness có thể bị kéo dài bởi migration.
- App runtime cần quyền DDL trên database.
- Khó kiểm soát riêng thời gian chạy migration và rollout ứng dụng.

### 10.2. Migration job riêng trong pipeline

Pipeline chạy một job duy nhất dùng cùng release artifact để áp dụng migration trước khi cập nhật backend replicas.

Ưu điểm:

- Chủ động chọn thời điểm và giới hạn concurrency.
- Có log, approval, timeout và kết quả riêng.
- Có thể dùng database credential chỉ có quyền DDL cho migration job.
- Backend runtime có thể chỉ cần quyền đọc/ghi dữ liệu sau khi schema sẵn sàng.
- Phù hợp schema lớn, nhiều replica hoặc cần release có kiểm soát.

Hạn chế là pipeline phải bảo đảm migration job hoàn tất trước khi deploy code cần schema mới. Cần xử lý rõ khi job thất bại và không tiếp tục rollout app.

### 10.3. Khuyến nghị lựa chọn

| Tình huống | Mô hình phù hợp |
| --- | --- |
| Local development, plugin nhỏ | Migration trong startup |
| Một backend replica, migration nhanh | Startup migration có thể phù hợp |
| Nhiều replica production | Migration job riêng thường dễ kiểm soát hơn |
| Backfill lớn hoặc DDL lâu | Job chuyên biệt, có checkpoint/monitoring |
| Database read-only với app runtime | Migration job riêng và `migrations.skip` nếu plugin hỗ trợ |
| Thay đổi phá vỡ tương thích | Expand–contract hoặc maintenance window có kế hoạch |

Dù chọn mô hình nào, chỉ nên có một quy trình release chịu trách nhiệm xác nhận schema đã đạt version cần thiết trước khi bật code mới.

## 11. Đồng bộ migration với release pipeline

Một release production nên có thứ tự rõ ràng:

1. **Build:** build frontend/backend artifact và đóng gói migration files.
2. **Validate:** chạy lint, test, kiểm tra migration list và compatibility.
3. **Backup:** xác nhận backup/snapshot database gần nhất và khả năng restore.
4. **Preflight:** kiểm tra kết nối, quyền database, dung lượng, lock và thời gian dự kiến.
5. **Migrate:** chạy migration job hoặc cho plugin startup chạy migration theo policy.
6. **Verify schema:** kiểm tra migration history, bảng/cột/index và số lượng dữ liệu cần thiết.
7. **Deploy app:** rollout backend trước hoặc cùng frontend theo compatibility contract.
8. **Canary:** kiểm tra API, log, error rate, query và dữ liệu mới.
9. **Complete:** mở rộng rollout và cập nhật release record.

### 11.1. Release manifest

Nên lưu cùng release:

| Trường | Ví dụ |
| --- | --- |
| Application version | `devops-backstage-2026.11.30.2` |
| Plugin package version | `@internal/plugin-release-history-backend@1.4.0` |
| Database engine | PostgreSQL |
| Required schema | `release-history: 20261115120000` |
| Migration artifact | SHA hoặc image digest chứa migration files |
| Migration mode | startup hoặc dedicated job |
| Compatibility | App v1.4 tương thích schema S2/S3 |
| Rollback target | App v1.3 tương thích schema S2 |
| Verification | migration list + smoke test |

Schema version có thể được xác định từ migration ledger của Knex; release manifest giúp biết phiên bản ứng dụng nào yêu cầu migration nào và phiên bản nào còn tương thích.

### 11.2. Kiểm soát rollout khi migration thất bại

Nếu migration job thất bại:

- Không tiếp tục deploy app version phụ thuộc schema mới.
- Giữ app version hiện tại nếu schema vẫn tương thích.
- Thu thập migration name, error, transaction status và lock state.
- Xác minh migration đã rollback transaction hay để lại thay đổi một phần.
- Sửa lỗi bằng migration mới hoặc forward-fix theo tình trạng database.
- Chỉ chạy lại khi đã xác nhận trạng thái schema và lock.

Không xóa migration ledger row để ép chạy lại nếu chưa hiểu thay đổi đã được áp dụng tới đâu. Cần đối chiếu schema thực tế với migration history trước khi can thiệp.

## 12. Rollback ứng dụng và rollback database

Rollback app và rollback schema là hai quyết định khác nhau:

| Tình huống | Hướng xử lý |
| --- | --- |
| App mới lỗi, schema vẫn backward-compatible | Rollback app, giữ schema mở rộng |
| Migration thêm nullable column/table | Thường có thể giữ schema mới khi rollback app |
| Migration đã backfill dữ liệu | Giữ dữ liệu mới; không xóa ngược nếu app cũ không bị ảnh hưởng |
| Migration drop/rename cột cũ | Không thể rollback app cũ an toàn nếu schema không còn cột đó |
| Migration chuyển đổi dữ liệu mất thông tin | Cần backup/restore hoặc forward-fix; `down` có thể không khôi phục được dữ liệu |

Trong production, ưu tiên **roll forward** khi migration đã thay đổi dữ liệu hoặc đã có app mới ghi dữ liệu. Migration `down` hữu ích trong development/test và cho một số thay đổi schema đảo ngược đơn giản, nhưng không thay thế backup.

Trước release có DDL nguy hiểm:

- Backup/snapshot và thử restore.
- Đánh giá lock duration, table size và index build.
- Kiểm tra migration trên bản sao dữ liệu gần production.
- Xác định app versions tương thích trước/sau migration.
- Chuẩn bị forward-fix nếu không thể rollback an toàn.

Không chạy `rollback --all` trên production như cách khắc phục mặc định. Lệnh đó có thể xóa cấu trúc cần thiết hoặc làm mất dữ liệu.

## 13. Kiểm thử migration

Mỗi thay đổi schema cần được kiểm tra từ cả database mới và database đã có dữ liệu:

| Kiểm thử | Mục tiêu |
| --- | --- |
| Fresh install | Toàn bộ migration chạy từ database trống |
| Upgrade path | Database từ release cũ nâng cấp tới schema mới |
| Migration history | Knex nhận đúng migration đã chạy và còn pending |
| Data integrity | Số lượng, quan hệ và giá trị sau migration đúng |
| Idempotent backfill | Chạy lại job không làm hỏng dữ liệu |
| Rollback dev/test | `down` đưa schema về trạng thái mong đợi |
| Compatibility | Code cũ hoạt động với schema expand |
| Multi-replica | Nhiều process không chạy đồng thời cùng batch ngoài ý muốn |
| Database dialect | Migration chạy trên engine production |
| Performance | Thời gian và lock duration chấp nhận được |

### 13.1. Dùng Knex để kiểm tra migration

Một số lệnh hữu ích:

~~~sh
knex migrate:list
knex migrate:latest
knex migrate:rollback
~~~

Chỉ chạy rollback trong database test/development hoặc môi trường đã có kế hoạch rõ. Trong production, migration job nên ghi lại tên migration đã chạy, batch, thời gian bắt đầu/kết thúc và kết quả.

### 13.2. Test với backend test utilities

Backstage có `@backstage/backend-test-utils` và `TestDatabases` để kiểm thử plugin với database test. Có thể:

- Khởi tạo plugin bằng test backend harness.
- Dùng SQLite cho test nhanh.
- Chạy thêm PostgreSQL Testcontainer nếu PostgreSQL là production engine.
- Kiểm tra migration từ trạng thái trống.
- Tạo schema version cũ rồi áp dụng migration mới.
- Xác minh query/service vẫn hoạt động sau migration.

SQLite và PostgreSQL có khác biệt về DDL, locking, type và index. Test SQLite không đủ để chứng minh migration PostgreSQL production sẽ an toàn.

## 14. Tối ưu migration cho database production

Một số thay đổi cần cân nhắc theo kích thước bảng và engine:

- Thêm nullable column thường dễ triển khai hơn thêm NOT NULL ngay lập tức.
- Backfill theo batch thay vì cập nhật hàng triệu row trong một transaction dài.
- Tạo index trên bảng lớn cần đánh giá lock; PostgreSQL có `CREATE INDEX CONCURRENTLY` nhưng thao tác này không chạy trong transaction mặc định.
- Khi một migration phải chạy ngoài transaction, khai báo rõ cấu hình transaction cho migration đó và test riêng.
- Tránh thay đổi kiểu dữ liệu hoặc constraint trong cùng release với nhiều thay đổi code khó rollback.
- Dùng timeout phù hợp cho lock và statement; theo dõi replication lag nếu database có replica.
- Chạy migration khi tải thấp nếu DDL có thể ảnh hưởng latency.

Ví dụ Knex migration cần tắt transaction cho một thao tác PostgreSQL đặc thù:

~~~js
exports.up = async function up(knex) {
  await knex.raw(
    'CREATE INDEX CONCURRENTLY release_history_created_at_idx ON release_history (created_at)',
  );
};

exports.down = async function down(knex) {
  await knex.raw(
    'DROP INDEX CONCURRENTLY IF EXISTS release_history_created_at_idx',
  );
};

exports.config = { transaction: false };
~~~

Đây là ví dụ riêng cho PostgreSQL. Không copy nguyên câu lệnh sang SQLite/MySQL. Trước khi dùng, kiểm tra phiên bản PostgreSQL, quyền, khả năng chạy đồng thời và cách Knex xử lý transaction trong môi trường của bạn.

## 15. Troubleshooting

| Triệu chứng | Nguyên nhân có thể | Hướng xử lý |
| --- | --- | --- |
| Plugin không tìm thấy migration directory | Migration files không nằm trong package artifact hoặc resolve path sai | Kiểm tra `resolvePackagePath` và `package.json` files |
| App báo thiếu table/column sau deploy | Migration chưa chạy hoặc bị skip | Kiểm tra `database.migrations?.skip` và Knex migration history |
| Nhiều replica chờ startup | Các instance cùng chạy `migrate.latest()` hoặc migration dài | Xem lock; cân nhắc migration job riêng |
| Migration báo already locked | Process trước crash hoặc lock chưa được giải phóng | Xác minh không có migration đang chạy rồi mới unlock |
| Migration chạy local nhưng fail production | Khác database engine, quyền hoặc DDL behavior | Test trên cùng engine và quyền tương tự production |
| App cũ lỗi sau migration | Schema thay đổi không backward-compatible | Roll forward schema compatible hoặc rollback app chỉ khi schema cho phép |
| Migration history khác schema thật | File migration bị sửa/xóa hoặc can thiệp ledger | Đối chiếu schema và ledger, lập kế hoạch repair có kiểm soát |
| Backfill chạy quá lâu | Batch lớn, thiếu index hoặc lock contention | Giảm batch, thêm checkpoint, đo query plan và chạy job riêng |
| Data mới bị ghi đè khi backfill | Backfill không idempotent hoặc không có điều kiện | Dùng điều kiện cập nhật, cutoff và reconciliation |
| Rollback làm mất dữ liệu | `down` drop bảng/cột sau khi app đã ghi dữ liệu mới | Ưu tiên forward-fix/restore; không rollback tự động |
| Package phát hành thiếu migration files | `files` whitelist chỉ gồm `dist` | Thêm `migrations` vào package files và kiểm tra artifact |

### Quy trình chẩn đoán

1. Ghi nhận application version, plugin package version và database engine.
2. Kiểm tra backend log để tìm migration name và lỗi đầu tiên.
3. Đọc Knex migration list/history.
4. Kiểm tra schema thực tế trong database.
5. Xác minh lock table và process migration đang chạy.
6. Đối chiếu migration artifact trong image/package.
7. Xác định app versions đang chạy có tương thích với schema hiện tại không.
8. Chọn forward-fix, rollback app hoặc restore theo dữ liệu thực tế.
9. Chỉ tiếp tục rollout khi migration và smoke test đã đạt.

## 16. Bài tập thực hành

**Tình huống:** Plugin `release-history` của DEVOPS_BACKSTAGE lưu lịch sử release trong PostgreSQL. Phiên bản v1 dùng cột `environment_name`. Phiên bản v2 muốn đổi sang `environment` và bổ sung `status`. Portal chạy ba backend replicas và dùng rolling deployment.

**Yêu cầu:**

1. Cấu hình Database Service cho PostgreSQL.
2. Tạo migration ban đầu để tạo bảng `release_history`.
3. Tạo migration expand thêm cột `environment` nullable và `status` nullable.
4. Cập nhật code v2 để đọc fallback và dual-write hai cột môi trường.
5. Viết backfill job theo batch, có checkpoint và điều kiện idempotent.
6. Kiểm thử v1 với schema expand S2.
7. Kiểm thử v2 với cả dữ liệu cũ và dữ liệu mới.
8. Triển khai migration job trước khi rolling deploy v2.
9. Xác minh Knex migration history và data integrity sau backfill.
10. Chuyển code sang chỉ đọc cột mới trong release kế tiếp.
11. Chỉ tạo contract migration drop cột cũ sau khi v1 không còn instance và rollback window đã kết thúc.
12. Thử rollback app v2 về v1 khi schema vẫn còn cả hai cột.
13. Kiểm thử migration trên PostgreSQL Testcontainer.
14. Viết runbook xử lý migration lock và migration failure.

**Tiêu chí hoàn thành:** Không có thời điểm nào app v1 chạy trên schema đã xóa cột cũ; dữ liệu cũ được backfill đầy đủ; migration job chỉ chạy một lần theo release; code và schema có compatibility matrix; rollback app không cần rollback schema trong giai đoạn expand.

## 17. Checklist trước production

- [ ] Database Service được cấu hình cho database bền vững.
- [ ] Không dùng SQLite in-memory làm database production.
- [ ] Plugin sở hữu schema và migration của riêng mình.
- [ ] Migration file có tên duy nhất, có thứ tự và không sửa sau khi phát hành.
- [ ] `up` và `down` được kiểm tra trong môi trường test.
- [ ] Migration files được đóng gói trong package artifact.
- [ ] Plugin dùng `resolvePackagePath` để tìm migration directory.
- [ ] `database.migrations?.skip` chỉ bật khi migration được quản lý ở nơi khác.
- [ ] Schema migration hoàn tất trước khi code mới phụ thuộc schema được rollout.
- [ ] App versions đang cùng chạy tương thích với schema hiện tại.
- [ ] Thay đổi breaking dùng expand–migrate–contract.
- [ ] Backfill lớn có batch, checkpoint, retry và monitoring.
- [ ] Migration lock/transaction và timeout được hiểu rõ.
- [ ] DDL trên bảng lớn được kiểm tra lock duration.
- [ ] Backup/snapshot và restore procedure đã được xác minh.
- [ ] Rollback app và rollback database có kế hoạch riêng.
- [ ] Có migration job riêng khi production cần kiểm soát rollout.
- [ ] CI kiểm tra fresh install, upgrade path và production database dialect.
- [ ] Release manifest ghi app version, plugin version và required schema.
- [ ] Có runbook migration failure, stale lock và forward-fix.

## 18. Ghi nhớ

Backstage Database Service cung cấp Knex client theo scope plugin, nhưng plugin chịu trách nhiệm quản lý schema migration. Knex migration history ghi nhận thay đổi đã chạy; migration lock giúp tránh nhiều process áp dụng cùng batch đồng thời. Phiên bản ứng dụng và phiên bản schema phải được quản lý như hai trục riêng: mỗi release cần biết code tương thích với schema nào. Khi rolling deployment, dùng **expand–migrate–contract** để code cũ và mới cùng chạy được trong giai đoạn chuyển đổi; backfill dữ liệu lớn theo batch và có thể chạy lại; chỉ contract sau khi instance cũ và rollback window đã kết thúc. Với DEVOPS_BACKSTAGE, đồng bộ migration artifact, release manifest, backup, verification và rollout gate giúp nâng cấp plugin mà không làm gián đoạn developer portal hoặc mất dữ liệu.

## Tài liệu tham khảo

- [Backstage — Database Service](https://backstage.io/docs/backend-system/core-services/database/)
- [Backstage — Persisting your TODOs](https://backstage.io/docs/golden-path/plugins/backend/persistence/)
- [Backstage — Database Configuration](https://backstage.io/docs/getting-started/config/database/)
- [Backstage — Deploying to Production](https://backstage.io/docs/next/golden-path/deployment/)
- [Knex — Migrations](https://knexjs.org/guide/migrations)
- [Knex — Migration API and Transactions](https://knexjs.org/guide/migrations.html)
