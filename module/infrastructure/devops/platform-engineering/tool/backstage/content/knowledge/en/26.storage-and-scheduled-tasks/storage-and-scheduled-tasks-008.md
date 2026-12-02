# Phân biệt dữ liệu bền vững, cache và dữ liệu có thể tái tạo

> **Học phần:** DEVOPS_BACKSTAGE  
> **Chương:** Lưu trữ và lịch tác vụ  
> **Mục tiêu:** Chọn đúng cách lưu dữ liệu cho backend plugin Backstage bằng cách phân biệt dữ liệu có giá trị nghiệp vụ cần giữ lâu dài, dữ liệu cache có thể bỏ và dữ liệu dẫn xuất có thể dựng lại từ nguồn. Bài học áp dụng cho database theo plugin, Cache Service, Scheduler Service, projection, backup, migration và vận hành nhiều backend replica.

## 1. Vì sao cần phân loại dữ liệu trước khi chọn storage?

Một backend plugin có thể lưu yêu cầu triển khai, trạng thái đồng bộ Catalog, kết quả gọi GitHub, số liệu dashboard, chỉ mục tìm kiếm hoặc bản tổng hợp ownership. Các dữ liệu này có vòng đời và mức độ quan trọng khác nhau.

Nếu lưu tất cả vào database, hệ thống sẽ tốn chi phí backup, migration và dọn dẹp cho cả dữ liệu có thể tạo lại. Nếu lưu mọi thứ vào cache, một lần restart, eviction hoặc hết TTL có thể làm mất yêu cầu triển khai hoặc trạng thái nghiệp vụ. Nếu lưu projection mà không ghi rõ nguồn và cách dựng lại, đội vận hành sẽ không biết dữ liệu nào cần phục hồi sau sự cố.

Trước khi chọn nơi lưu, hãy trả lời ba câu hỏi:

1. **Ai là nguồn có thẩm quyền?** Dữ liệu này là bản ghi gốc của plugin, hay bản sao từ Git, Catalog, CI/CD, IdP hoặc cloud API?
2. **Mất dữ liệu có ảnh hưởng gì?** Có làm mất yêu cầu, phê duyệt, audit hoặc tiến trình nghiệp vụ không?
3. **Có thể dựng lại từ đâu?** Có nguồn gốc, quy trình, phiên bản và checkpoint đủ để tái tạo dữ liệu hay không?

Đây là quyết định về semantics dữ liệu trước khi là quyết định về công nghệ lưu trữ.

## 2. Phân biệt ba khái niệm: bền vững, cache và có thể tái tạo

Ba khái niệm này không hoàn toàn nằm trên cùng một trục:

- **Bền vững (durable):** dữ liệu được giữ qua restart, deploy và sự cố trong giới hạn backup/retention đã thiết kế.
- **Cache:** bản sao phục vụ tăng tốc hoặc giảm tải. Hệ thống phải hoạt động đúng khi cache trống, hết hạn hoặc bị xóa.
- **Có thể tái tạo (rebuildable):** dữ liệu được tính ra từ một hoặc nhiều nguồn khác và có quy trình dựng lại xác định.

Một projection có thể được lưu bền vững trong PostgreSQL nhưng vẫn là dữ liệu có thể tái tạo. Ngược lại, Redis có thể được cấu hình persistence ở tầng hạ tầng nhưng dữ liệu trong Cache Service vẫn mang semantics cache, không tự trở thành nguồn có thẩm quyền.

| Nhóm | Vai trò | Khi mất dữ liệu | Nơi lưu thường phù hợp |
| --- | --- | --- | --- |
| Dữ liệu nghiệp vụ bền vững | Giữ trạng thái gốc, lịch sử và quyết định | Phải phục hồi từ backup hoặc quy trình nghiệp vụ | Database bền vững |
| Cache | Giảm độ trễ và tải upstream | Tải lại từ nguồn, tính lại hoặc trả kết quả không cache | Backstage Cache Service |
| Projection có thể tái tạo | Phục vụ truy vấn nhanh, báo cáo hoặc index | Chạy lại pipeline dựng projection | Database/index/object storage tùy kích thước |
| Artifact có thể tái tạo | Lưu kết quả build/publish để phân phối | Build lại từ source và pipeline | Object storage hoặc artifact store |
| Trạng thái tiến trình cần khôi phục | Theo dõi checkpoint, cursor và lần xử lý | Tiếp tục từ checkpoint bền vững | Database; cache chỉ dùng phụ trợ |

Đừng dùng từ “persistent” để suy ra dữ liệu là nguồn có thẩm quyền. Hãy ghi riêng source of truth, retention, rebuild procedure và owner cho từng loại dữ liệu.

## 3. Cây quyết định chọn nơi lưu

~~~mermaid
flowchart TD
  Data["Dữ liệu cần lưu"]
  Truth{"Có phải bản ghi gốc hoặc trạng thái nghiệp vụ cần giữ?"}
  Rebuild{"Có thể dựng lại đầy đủ từ nguồn có thẩm quyền?"}
  Hot{"Chỉ cần giữ để tăng tốc và có thể bỏ bất kỳ lúc nào?"}
  DB["Database bền vững<br/>backup + migration"]
  Projection["Projection / index / artifact<br/>pipeline rebuild"]
  Cache["Cache<br/>TTL + miss handling"]
  Design["Thiết kế nguồn, checkpoint và quy trình phục hồi"]
  Data --> Truth
  Truth -->|Có| DB
  Truth -->|Không| Rebuild
  Rebuild -->|Có| Projection
  Rebuild -->|Chưa rõ| Design
  Rebuild -->|Không| DB
  Projection --> Hot
  Hot -->|Có| Cache
  Hot -->|Không| Projection
~~~

Diễn giải:

- Nếu mất dữ liệu làm mất yêu cầu, phê duyệt, lịch sử hoặc tiến trình nghiệp vụ, hãy lưu bền vững.
- Nếu dữ liệu chỉ là bản sao dùng để đọc nhanh, hãy dùng cache và có đường xử lý cache miss.
- Nếu dữ liệu được suy ra từ nguồn khác, xác định pipeline rebuild. Nếu cần truy vấn nhanh, có thể lưu projection bền vững.
- Nếu chưa biết nguồn nào có thể khôi phục dữ liệu, chưa nên gọi dữ liệu đó là rebuildable.

## 4. Ví dụ trong developer portal

| Dữ liệu | Phân loại | Lý do |
| --- | --- | --- |
| Yêu cầu deploy do người dùng gửi | Durable source of truth | Phải giữ request, người tạo và trạng thái xử lý |
| Lịch sử phê duyệt production | Durable source of truth | Có giá trị audit và không thể suy ra chính xác từ trạng thái hiện tại |
| Token/secret tích hợp | Secret/configuration management | Không nên lưu trong cache hoặc bảng nghiệp vụ dạng plaintext |
| Kết quả đọc GitHub repository | Cache hoặc snapshot dẫn xuất | Có thể đọc lại từ GitHub; cần giới hạn TTL và theo dõi freshness |
| Danh sách Component phục vụ trang tổng quan | Cache hoặc projection | Có thể truy vấn lại Catalog |
| Chỉ mục tìm kiếm | Projection có thể tái tạo | Có thể dựng từ Catalog, TechDocs và các collator |
| Trang TechDocs đã build | Artifact có thể tái tạo | Có thể build lại từ tài liệu nguồn và cấu hình |
| Báo cáo số deployment theo team | Projection có thể tái tạo | Tính từ deployment records và Catalog ownership |
| Cursor đồng bộ từ CI/CD | Durable checkpoint nếu cần tiếp tục an toàn | Mất cursor có thể khiến xử lý lặp hoặc bỏ sót event |
| Kết quả tính dashboard trong vài phút | Cache | Có thể tính lại khi cache miss |

Một dữ liệu có thể có hai lớp: deployment request là bản ghi gốc; dashboard tổng hợp deployment là projection; số liệu hiển thị gần nhất của dashboard có thể được cache. Mỗi lớp cần key, retention và quy trình phục hồi riêng.

## 5. Dữ liệu bền vững: giữ điều gì và vì sao?

Dữ liệu bền vững là dữ liệu mà plugin phải bảo toàn theo yêu cầu nghiệp vụ. Các ví dụ thường gặp:

- Request do người dùng tạo và thông tin người tạo.
- Quyết định phê duyệt/từ chối và lý do.
- Audit record cho thao tác nhạy cảm.
- Trạng thái workflow không thể suy ra hoàn toàn từ hệ thống ngoài.
- Idempotency key đã xử lý để tránh thực hiện một thao tác hai lần.
- Checkpoint cần thiết để tiếp tục đồng bộ sau restart.
- Cấu hình nghiệp vụ được quản trị trong plugin nếu không có nguồn có thẩm quyền khác.

Với dữ liệu này, cần xác định:

- Khóa chính ổn định.
- Ràng buộc duy nhất và quan hệ giữa bản ghi.
- Trạng thái và chuyển trạng thái hợp lệ.
- Thời điểm tạo/cập nhật và actor thực hiện.
- Retention, backup và restore.
- Migration schema giữa các phiên bản plugin.
- Cách xử lý transaction khi ghi nhiều bảng.

Không ghi một quyết định phê duyệt duy nhất vào cache rồi xem cache như audit log. Cache có thể hết hạn, bị eviction hoặc bị xóa trong quá trình vận hành.

## 6. Dùng Database Service của Backstage

New Backend System cung cấp coreServices.database. Plugin nhận một Knex client thông qua service này. Database được scope theo plugin để các plugin có logical database riêng và tránh xung đột tên bảng.

Ví dụ inject database service:

~~~typescript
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
        await database.getClient();
        logger.info('Deployment database initialized');
      },
    });
  },
});
~~~

Có một chi tiết quan trọng: nếu không cấu hình backend.database, Database Service mặc định có thể cấp SQLite in-memory cho plugin. Nội dung của database này mất khi backend restart. Điều đó phù hợp cho một số môi trường phát triển/test, nhưng không đáp ứng yêu cầu durable production data.

Backstage khuyến nghị PostgreSQL cho production. Mỗi plugin có logical database riêng; các plugin không nên truy cập trực tiếp bảng của nhau. Nếu plugin cần dữ liệu từ plugin khác, dùng API/service contract được công bố.

## 7. Cấu hình database production và database riêng theo plugin

Ví dụ cấu hình PostgreSQL:

~~~yaml
backend:
  database:
    client: pg
    connection:
      host: ${POSTGRES_HOST}
      port: 5432
      user: ${POSTGRES_USER}
      password: ${POSTGRES_PASSWORD}
      database: backstage
    knexConfig:
      pool:
        min: 0
        max: 10
        idleTimeoutMillis: 30000
~~~

Các thông tin kết nối nên lấy từ secret manager hoặc environment. Không commit password vào repository.

Có thể override cấu hình cho một plugin:

~~~yaml
backend:
  database:
    client: pg
    connection:
      host: ${POSTGRES_HOST}
      user: ${POSTGRES_USER}
      password: ${POSTGRES_PASSWORD}
      database: backstage

    plugin:
      deployment:
        connection:
          host: ${DEPLOYMENT_DB_HOST}
          user: ${DEPLOYMENT_DB_USER}
          password: ${DEPLOYMENT_DB_PASSWORD}
          database: deployment
~~~

Cấu hình thực tế cần theo schema của Backstage version và quyền database của môi trường. Nếu nhiều Backstage deployment dùng chung một cluster, cân nhắc database name prefix hoặc cấu hình riêng để tránh đụng tên logical database.

## 8. Migration là một phần của dữ liệu bền vững

Khi plugin có bảng nghiệp vụ, cần quản lý schema bằng migration. Database Service cung cấp Knex client; plugin chịu trách nhiệm chạy migration và quản lý thứ tự tương thích.

Ví dụ:

~~~typescript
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
      },

      async init({ database }) {
        const client = await database.getClient();

        if (!database.migrations?.skip) {
          await client.migrate.latest({
            directory: resolvePackagePath(
              '@internal/plugin-deployment-backend',
              'migrations',
            ),
            tableName: 'deployment__knex_migrations',
          });
        }
      },
    });
  },
});
~~~

Tên migration bookkeeping table nên có prefix của plugin/package để tránh xung đột với bảng migration của thành phần khác dùng chung logical database. Khi một module mở rộng database của plugin khác, càng cần chọn prefix bảng riêng vì module và plugin dùng chung database instance.

Quy tắc migration:

- Viết migration theo hướng tiến hóa, tránh phá vỡ phiên bản backend đang chạy song song.
- Triển khai schema mới trước khi code mới phụ thuộc vào nó.
- Dùng giai đoạn expand/contract khi đổi tên hoặc xóa cột.
- Không chỉnh sửa migration đã chạy ở môi trường production.
- Kiểm tra backup trước migration rủi ro cao.
- Có kế hoạch rollback hoặc forward-fix đã được kiểm thử.
- Không giả định Backstage tự chạy migration cho mọi bảng của plugin.

## 9. Ví dụ lưu deployment request bền vững

Yêu cầu triển khai là dữ liệu nghiệp vụ. Nếu người dùng gửi request rồi backend restart, request vẫn phải tồn tại và có thể tiếp tục xử lý.

Ví dụ migration tạo bảng:

~~~typescript
import type { Knex } from 'knex';

export async function up(knex: Knex): Promise<void> {
  await knex.schema.createTable('deployment_requests', table => {
    table.uuid('id').primary();
    table.string('component_ref', 250).notNullable();
    table.string('environment', 32).notNullable();
    table.string('version', 64).notNullable();
    table.string('status', 32).notNullable();
    table.string('requested_by', 250).notNullable();
    table.timestamp('created_at').notNullable();
    table.timestamp('updated_at').notNullable();
  });
}

export async function down(knex: Knex): Promise<void> {
  await knex.schema.dropTable('deployment_requests');
}
~~~

Ví dụ ghi request:

~~~typescript
import type { Knex } from 'knex';

type CreateDeploymentRequest = {
  id: string;
  componentRef: string;
  environment: 'development' | 'staging' | 'production';
  version: string;
  requestedBy: string;
};

export async function saveDeploymentRequest(
  client: Knex,
  input: CreateDeploymentRequest,
): Promise<void> {
  const now = new Date();

  await client('deployment_requests').insert({
    id: input.id,
    component_ref: input.componentRef,
    environment: input.environment,
    version: input.version,
    status: 'requested',
    requested_by: input.requestedBy,
    created_at: now,
    updated_at: now,
  });
}
~~~

Trong ví dụ production, cần bổ sung transaction, unique/idempotency key, constraint cho status và cơ chế xử lý duplicate request. Request gốc và audit event nên được ghi bền vững trước khi gửi tác vụ tới hệ thống deploy.

Nếu trạng thái deploy cuối cùng do Argo CD, GitHub Actions hoặc Kubernetes quản lý, hệ thống ngoài là nguồn có thẩm quyền cho trạng thái runtime. Bảng Backstage có thể lưu request và snapshot gần nhất; hãy đánh dấu snapshot đó là dữ liệu đồng bộ, không phải trạng thái gốc.

## 10. Cache: bản sao có thời hạn để tăng tốc

Cache giữ dữ liệu có thể bỏ và nạp lại. Ví dụ:

- Kết quả đọc Catalog entity để render dashboard.
- Metadata repository lấy từ GitHub.
- Kết quả truy vấn thống kê tốn kém.
- Token trao đổi ngắn hạn nếu thiết kế cache và bảo mật cho phép.
- Dữ liệu cấu hình đã parse từ nguồn có thẩm quyền.

Một cache entry cần có:

- Key ổn định, chứa đủ định danh và phiên bản dữ liệu.
- TTL phù hợp với mức độ thay đổi của nguồn.
- Cách xử lý cache miss.
- Cách xử lý dữ liệu lỗi thời hoặc upstream unavailable.
- Giới hạn kích thước và cardinality của key.
- Quy tắc tránh lưu secret hoặc payload nhạy cảm không cần thiết.

Nếu cache bị xóa, plugin phải có thể đọc lại nguồn hoặc tính lại giá trị. Nếu không thể làm vậy, dữ liệu đó không phù hợp để chỉ lưu trong cache.

## 11. Dùng Cache Service của Backstage

New Backend System cung cấp coreServices.cache. Cache Service được scope theo plugin; mỗi plugin làm việc trong namespace riêng. get trả undefined khi không có giá trị, còn set hỗ trợ TTL.

Ví dụ cache-aside:

~~~typescript
import {
  coreServices,
  createBackendPlugin,
} from '@backstage/backend-plugin-api';

type RepositorySummary = {
  defaultBranch: string;
  openPullRequests: number;
  fetchedAt: string;
};

export const scmSummaryPlugin = createBackendPlugin({
  pluginId: 'scm-summary',

  register(env) {
    env.registerInit({
      deps: {
        cache: coreServices.cache,
        logger: coreServices.logger,
      },

      async init({ cache, logger }) {
        async function getSummary(
          repository: string,
        ): Promise<RepositorySummary> {
          const key = 'repository-summary:' + repository;
          const cached = await cache.get<RepositorySummary>(key);

          if (cached !== undefined) {
            return cached;
          }

          const summary = await fetchRepositorySummary(repository);

          await cache.set(key, summary, {
            ttl: 60_000,
          });

          logger.debug('Repository summary cache refreshed', {
            repository,
          });

          return summary;
        }

        // Inject getSummary into the plugin service/router here.
        void getSummary;
      },
    });
  },
});
~~~

TTL 60_000 là 60 giây. Chọn TTL theo độ mới cần thiết, rate limit của upstream và chi phí truy vấn. Không dùng một TTL chung cho mọi loại dữ liệu.

Cache Service là nơi lưu bản sao phục vụ tăng tốc. Khi get trả undefined, code phải gọi nguồn và tái tạo entry. Nếu nguồn tạm lỗi, quyết định trả lỗi hay trả stale value phải được thiết kế tường minh; đừng coi stale value là dữ liệu mới.

## 12. Cấu hình cache dùng chung giữa các backend replica

Cache Service mặc định có thể dùng in-memory store. Khi chạy nhiều backend replica, cache trong bộ nhớ của mỗi tiến trình không tự đồng bộ với nhau. Nếu cần cache chia sẻ, cấu hình một store bên ngoài như Redis hoặc Valkey theo khả năng của Backstage version đang dùng.

Ví dụ Redis:

~~~yaml
backend:
  cache:
    store: redis
    connection: ${REDIS_URL}
    redis:
      client:
        namespace: devops-backstage
        keyPrefixSeparator: ':'
~~~

Với Redis/Valkey, namespace có thể giúp phân tách môi trường hoặc instance. Cache Service cũng có thể được cấu hình với Memcache và Infinispan tùy phiên bản và dependency.

Dù cache backend có khả năng persistence ở tầng hạ tầng, ứng dụng vẫn phải xử lý cache miss và eviction. Không dùng Redis cache làm kho duy nhất cho deployment request, approval hoặc audit.

## 13. Cache invalidation và dữ liệu lỗi thời

TTL là cách đơn giản để giới hạn tuổi dữ liệu, nhưng không phải lúc nào cũng đủ. Khi nguồn thay đổi, cache có thể giữ bản cũ cho tới hết TTL.

Một số chiến lược:

| Chiến lược | Khi phù hợp | Đánh đổi |
| --- | --- | --- |
| TTL ngắn | Dữ liệu thay đổi thường xuyên | Tăng request tới nguồn |
| TTL dài | Dữ liệu ít thay đổi, nguồn đắt | Kết quả có thể cũ lâu hơn |
| Versioned key | Dữ liệu có version/ETag rõ ràng | Cần quản lý key cũ |
| Event invalidation | Nguồn phát event đáng tin cậy | Cần xử lý event mất/lặp |
| Stale-while-revalidate | Chấp nhận hiển thị dữ liệu gần nhất trong lúc refresh | Phải hiển thị freshness và xử lý refresh lỗi |
| Cache-aside | Read-heavy, nguồn có thể truy vấn lại | Cần bảo vệ trước cache stampede |

Khi nhiều request đồng thời gặp cache miss cho cùng key, chúng có thể cùng gọi upstream. Dùng single-flight/lock có phạm vi phù hợp hoặc giới hạn concurrency để tránh cache stampede. Nếu backend chạy nhiều replica, lock in-memory chỉ phối hợp trong một process; dùng cơ chế phân tán nếu cần phối hợp toàn cụm.

## 14. Dữ liệu có thể tái tạo: projection, index và artifact

Dữ liệu rebuildable được tính từ nguồn khác. Nó có thể được lưu bền vững để truy vấn nhanh, nhưng cần có quy trình dựng lại và kiểm tra kết quả.

Ví dụ:

- Search index được dựng từ Catalog, TechDocs và các collator.
- Bảng tổng hợp số lượng Component theo owner.
- Bảng snapshot deployment status lấy từ CI/CD hoặc Kubernetes.
- Báo cáo chất lượng metadata được tính từ entity hiện hành.
- TechDocs output được build từ Markdown, mkdocs configuration và pipeline.
- Bản đồ dependency hoặc graph materialized để phục vụ truy vấn nhanh.

Projection nên lưu metadata về nguồn:

- source_system: hệ thống có thẩm quyền.
- source_version hoặc watermark: mốc dữ liệu nguồn đã xử lý.
- generated_at: thời điểm tạo projection.
- schema_version: phiên bản cấu trúc projection.
- build_id: định danh lần dựng.
- last_successful_build_at: lần rebuild thành công gần nhất.

Khi projection sai hoặc mất, operator phải biết cách chạy lại từ nguồn. Không để projection trở thành nguồn dữ liệu duy nhất chỉ vì nó đang được lưu trong PostgreSQL.

## 15. Rebuild projection an toàn, không làm mất bản đang phục vụ

Một cách triển khai an toàn là dựng snapshot mới riêng, kiểm tra xong mới chuyển sang snapshot đang phục vụ:

~~~mermaid
flowchart TD
  Source["Nguồn có thẩm quyền"]
  Fetch["Fetch toàn bộ pages / events"]
  Validate["Validate và chuẩn hóa"]
  Stage["Ghi staging projection"]
  Check{"Snapshot đủ và hợp lệ?"}
  Swap["Swap version / cập nhật active pointer"]
  Keep["Giữ projection đang hoạt động"]
  Monitor["Ghi build metadata và metrics"]

  Source --> Fetch --> Validate --> Stage --> Check
  Check -->|Có| Swap --> Monitor
  Check -->|Không| Keep
~~~

Quy trình gợi ý:

1. Đọc snapshot từ nguồn có thẩm quyền.
2. Theo hết pagination hoặc event checkpoint.
3. Kiểm tra số lượng, schema, uniqueness và timestamp.
4. Ghi vào staging table hoặc namespace version mới.
5. Chạy kiểm tra tổng số, checksum và các invariant nghiệp vụ.
6. Chỉ khi snapshot hợp lệ mới chuyển active pointer hoặc swap bảng trong transaction.
7. Giữ phiên bản cũ trong thời gian rollback nếu dung lượng cho phép.
8. Ghi last_successful_build_at sau khi commit thành công.

Không truncate bảng đang phục vụ trước khi tải xong snapshot. Nếu upstream trả danh sách rỗng do lỗi quyền hoặc timeout, đừng coi đó là snapshot rỗng hợp lệ để thay dữ liệu đang hoạt động.

## 16. Scheduled task dùng để refresh và rebuild

Backstage Scheduler Service cho phép plugin chạy tác vụ theo lịch trên các backend instance. Scheduler là cơ chế điều phối công việc; dữ liệu nghiệp vụ, checkpoint và kết quả rebuild cần được lưu ở storage phù hợp.

Ví dụ đăng ký task refresh projection:

~~~typescript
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
        database: coreServices.database,
        logger: coreServices.logger,
      },

      async init({ scheduler, database, logger }) {
        const client = await database.getClient();

        await scheduler.scheduleTask({
          id: 'refresh-deployment-summary',
          frequency: { minutes: 15 },
          timeout: { minutes: 5 },

          fn: async () => {
            logger.info('Starting deployment summary refresh');

            await rebuildDeploymentSummary(client);

            logger.info('Deployment summary refresh completed');
          },
        });
      },
    });
  },
});
~~~

Trong ví dụ, task gọi service dựng lại projection. Bảng projection là dữ liệu dẫn xuất; deployment request và approval records vẫn được giữ trong các bảng nghiệp vụ riêng.

Không dùng setInterval trong plugin để thay Scheduler Service cho công việc production cần phối hợp nhiều replica. Scheduler được thiết kế cho task phân tán và có thể quan sát trạng thái chạy.

## 17. Phân biệt task local và global khi chạy nhiều replica

Scheduler báo scope của task trong trạng thái tác vụ:

| Scope | Hành vi | Trường hợp sử dụng |
| --- | --- | --- |
| local | Mỗi worker node có thể chạy task; có khả năng overlap | Công việc thật sự riêng theo node hoặc được thiết kế chịu chạy lặp |
| global | Một worker node chạy tại một thời điểm, không chạy đồng thời trên nhiều node | Rebuild một projection dùng chung, đồng bộ toàn bộ inventory |

Khi task cập nhật chung một bảng hoặc gọi API upstream có rate limit, hãy xác định rõ scope. Nếu dùng local, cùng một task có thể chạy trên nhiều replica và tạo cập nhật lặp. Dù dùng global, handler vẫn nên idempotent vì timeout, retry, restart hoặc lỗi mạng có thể khiến cùng một phần công việc được thử lại.

Task timeout không phải transaction rollback cho mọi side effect. Hãy thiết kế commit/checkpoint để một lần chạy dở dang có thể được tiếp tục hoặc chạy lại an toàn.

## 18. Checkpoint và idempotency cho tác vụ dài

Với nguồn lớn, task có thể cần nhiều trang hoặc hàng nghìn event. Không giữ toàn bộ tiến trình trong memory nếu task cần tiếp tục sau restart.

Một bảng checkpoint có thể chứa:

| Field | Mục đích |
| --- | --- |
| job_name | Tên tác vụ ổn định |
| source_cursor | Cursor/page token tiếp theo |
| source_watermark | Mốc event/time đã xử lý |
| run_id | Định danh lần chạy |
| status | running, succeeded, failed |
| started_at | Thời điểm bắt đầu |
| completed_at | Thời điểm hoàn tất |
| last_error | Thông tin lỗi đã làm sạch |

Quy tắc:

- Ghi checkpoint sau khi dữ liệu của page/event đã được commit.
- Upsert theo khóa nguồn ổn định để chạy lại không tạo duplicate.
- Chỉ advance cursor sau khi commit thành công.
- Xử lý event theo at-least-once semantics nếu nguồn có thể gửi lại.
- Có idempotency key cho thao tác tạo resource bên ngoài.
- Phân biệt lần chạy thất bại với snapshot đã được publish.
- Không lưu cursor hoặc trạng thái nghiệp vụ duy nhất trong cache.

Nếu nguồn không hỗ trợ cursor bền vững, cân nhắc watermark theo timestamp cộng unique ID, đồng thời xử lý event đến trễ và event trùng.

## 19. Quan sát freshness và trạng thái rebuild

Một projection chỉ hữu ích khi người vận hành biết nó có mới hay không. Hãy lưu và hiển thị tối thiểu:

- Lần rebuild thành công gần nhất.
- Thời điểm nguồn thay đổi gần nhất nếu upstream cung cấp.
- Projection đang phục vụ có build ID nào.
- Thời gian chạy và số record đọc/ghi.
- Số record bị bỏ qua hoặc lỗi validation.
- Lỗi gần nhất và số lần retry.
- Tuổi của projection so với freshness SLO.

Các metric dưới đây là tên minh họa do tổ chức instrument, không phải metric mặc định của Backstage:

~~~text
projection_last_success_timestamp
projection_build_duration_seconds
projection_build_failures_total
projection_source_records_seen
projection_records_written
projection_source_age_seconds
cache_hit_total
cache_miss_total
cache_load_duration_seconds
~~~

Đặt alert khi projection vượt freshness SLO, rebuild thất bại liên tục, snapshot giảm bất thường hoặc cache miss tăng đột ngột. Cache hit rate thấp có thể báo hiệu TTL quá ngắn, key cardinality cao hoặc invalidation quá thường xuyên.

## 20. Backup, restore và disaster recovery

Backup chỉ có ý nghĩa khi đã xác định dữ liệu nào cần phục hồi và thời gian phục hồi chấp nhận được.

| Loại dữ liệu | Backup? | Phục hồi |
| --- | --- | --- |
| Durable business records | Có | Restore database và kiểm tra tính toàn vẹn |
| Approval/audit history | Có, theo retention policy | Restore và đối chiếu audit |
| Cache | Thường không cần backup | Để cache miss và nạp lại |
| Rebuildable projection | Tùy thời gian rebuild và chi phí | Rebuild từ nguồn; backup snapshot có thể rút ngắn RTO |
| Search index | Thường có thể tái tạo | Reindex từ Catalog/TechDocs/collators |
| Generated artifact | Theo retention và chi phí build | Rebuild hoặc lấy từ artifact store |
| Checkpoint | Có nếu cần tiếp tục an toàn | Restore checkpoint rồi tiếp tục; nếu mất, chạy full reconciliation |

Với database bền vững:

- Chọn RPO/RTO cho từng nhóm dữ liệu.
- Có backup tự động và retention phù hợp.
- Kiểm tra backup có thể restore được, không chỉ kiểm tra job backup báo thành công.
- Kiểm thử phục hồi ở môi trường riêng.
- Kiểm tra migration compatibility sau restore.
- Ghi rõ thứ tự khởi động plugin phụ thuộc dữ liệu.
- Có kế hoạch phục hồi secret/connection config từ secret manager.

Nếu projection có thể dựng lại trong vài phút, backup projection có thể không cần thiết. Nếu rebuild mất nhiều giờ và upstream có rate limit nghiêm ngặt, giữ snapshot backup có thể giảm thời gian phục hồi.

## 21. Retention, xóa dữ liệu và bảo vệ thông tin nhạy cảm

Dữ liệu bền vững không có nghĩa phải giữ mãi. Mỗi bảng cần retention policy theo mục đích và yêu cầu audit.

Ví dụ:

- Deployment request: giữ theo thời hạn audit của tổ chức.
- Audit event: giữ theo policy compliance và quyền truy cập.
- Checkpoint đã hoàn tất: giữ một khoảng thời gian để điều tra, sau đó dọn.
- Cache: TTL ngắn, tự hết hạn.
- Projection: giữ phiên bản active và có thể giữ thêm một số phiên bản trước để rollback.
- Generated artifact: retention theo nhu cầu vận hành và chi phí storage.

Không lưu secret, token hoặc private key trong cache/projection chỉ vì thuận tiện. Không log payload chứa PII hoặc credential khi rebuild thất bại. Khi xóa record nguồn, xác định các projection/cache liên quan cần invalidate hoặc rebuild; nếu không, dữ liệu đã xóa có thể vẫn xuất hiện trên dashboard.

## 22. Các lỗi thiết kế thường gặp

| Triệu chứng | Nguyên nhân | Cách khắc phục |
| --- | --- | --- |
| Mất request sau restart | Lưu state nghiệp vụ trong memory hoặc in-memory SQLite | Chuyển sang database bền vững và kiểm tra backend.database |
| Cache mất sau deploy | Dùng in-memory cache hoặc TTL đã hết | Chấp nhận cache miss và nạp lại; dùng Redis/Valkey nếu cần chia sẻ giữa replica |
| Hai replica trả dữ liệu khác nhau | Mỗi process giữ cache riêng | Dùng shared cache hoặc chấp nhận eventual consistency với TTL |
| Dashboard hiển thị số liệu cũ | Projection không rebuild hoặc không có freshness metadata | Theo dõi last successful build và đặt SLO |
| Bảng projection trống sau job lỗi | Xóa bảng đang phục vụ trước khi fetch xong | Dựng staging snapshot rồi swap khi validation thành công |
| Tác vụ chạy hai lần | Task local trên nhiều replica hoặc retry | Dùng global khi phù hợp và thiết kế idempotent |
| Mất tiến trình sau restart | Cursor/checkpoint chỉ nằm trong memory | Ghi checkpoint bền vững sau từng commit |
| Migration xung đột | Dùng chung migration table name trong logical DB | Đặt table name có prefix package/plugin |
| Dữ liệu plugin bị truy cập trực tiếp từ plugin khác | Vi phạm ranh giới plugin | Dùng HTTP API hoặc service contract được công bố |
| Restore DB xong plugin không chạy | Schema/code version không tương thích | Kiểm thử migration, rollout và restore theo phiên bản |
| Cache stampede | Nhiều request cùng miss một key | Single-flight, concurrency limit hoặc lock phân tán |
| Xóa dữ liệu nhưng dashboard vẫn hiển thị | Cache/projection chưa invalidated hoặc rebuild | Invalidate key và chạy reconciliation |

## 23. Bài thực hành: thiết kế storage cho Deployment Dashboard

### Tình huống

DEVOPS_BACKSTAGE cần một trang tổng quan hiển thị deployment mới nhất theo Component, môi trường và team owner. Người dùng có thể gửi yêu cầu deploy; CI/CD cung cấp trạng thái runtime; dashboard cần tải nhanh nhưng vẫn phục hồi được khi backend restart.

### Bước 1 — Phân loại dữ liệu

| Dữ liệu | Lựa chọn | Nguồn |
| --- | --- | --- |
| Deployment request | Durable table | Người dùng Backstage |
| Approval decision | Durable table/audit | Permission/approval workflow |
| CI/CD run status snapshot | Projection | GitHub Actions/Argo CD |
| Component owner/team map | Projection hoặc cache | Software Catalog |
| Dashboard query result | Cache | Projection + Catalog |
| Rebuild cursor | Durable checkpoint | API CI/CD |
| Dashboard UI artifact | Frontend build artifact | Source repository |

### Bước 2 — Thiết kế bảng

Tạo các bảng riêng:

- deployment_requests: request gốc và người tạo.
- deployment_approvals: quyết định, actor, thời điểm và lý do.
- deployment_status_projection: snapshot từ CI/CD.
- deployment_projection_runs: build ID, source watermark và trạng thái rebuild.
- deployment_sync_checkpoints: cursor/watermark của upstream.

Không gộp approval audit vào projection vì projection có thể bị xóa và dựng lại.

### Bước 3 — Thiết kế cache

- Cache component owner map theo entity ref.
- TTL ngắn cho trạng thái deployment mới nhất.
- Cache key chứa environment và Component ref.
- Cache miss gọi projection/database hoặc Catalog API.
- Khi CI/CD event được xử lý thành công, invalidate key tương ứng hoặc đợi TTL theo freshness SLO.

### Bước 4 — Thiết kế rebuild task

- Scheduler chạy refresh projection theo lịch.
- Task đọc hết pages/events từ CI/CD.
- Mỗi page được validate và upsert theo source run ID.
- Cursor chỉ được advance sau transaction thành công.
- Snapshot được kiểm tra trước khi chuyển active version.
- Task log số record và thời gian xử lý.
- Nếu upstream lỗi, giữ projection active trước đó và đánh dấu stale.

### Bước 5 — Kiểm thử sự cố

| Kịch bản | Kết quả mong đợi |
| --- | --- |
| Backend restart | Deployment request và approval còn nguyên |
| Cache bị xóa | Dashboard nạp lại từ projection/database |
| Redis unavailable | Request nghiệp vụ vẫn dùng durable database; cache fallback theo policy |
| CI/CD API trả 429/5xx | Rebuild thất bại có retry/back-off; projection active không bị xóa |
| Task chạy lại cùng cursor | Upsert idempotent, không tạo duplicate |
| Hai backend replica | Task scope phù hợp; không tạo hai snapshot cạnh tranh |
| Migration mới thất bại | Không đánh dấu schema/version thành công; có phương án phục hồi |
| Projection rebuild thành công | Active version và freshness timestamp được cập nhật |
| Entity owner thay đổi | Projection được cập nhật sau Catalog sync |
| Audit record bị yêu cầu xóa theo policy | Thực hiện quy trình retention/approval có kiểm soát |

### Tiêu chí hoàn thành

- Request và approval là durable records.
- CI/CD status và dashboard summary được đánh dấu là projection.
- Cache có TTL, cache miss path và invalidation strategy.
- Database production không dùng in-memory SQLite.
- Migration có prefix và được kiểm tra.
- Scheduled task có ID ổn định, timeout và cách theo dõi trạng thái.
- Rebuild idempotent và có checkpoint.
- Snapshot mới chỉ được publish sau validation.
- Có backup/restore plan cho durable data.
- Có freshness SLO và alert cho projection stale.

## 24. Checklist trước khi đưa storage vào production

- [ ] Phân loại source of truth, durable state, cache và projection.
- [ ] Mỗi dữ liệu có owner và retention policy.
- [ ] Không lưu state nghiệp vụ duy nhất trong memory/cache.
- [ ] backend.database được cấu hình cho môi trường production.
- [ ] Kiểm tra không dùng in-memory SQLite cho durable records.
- [ ] Dùng coreServices.database và plugin-scoped logical database.
- [ ] Plugin không đọc trực tiếp bảng của plugin khác.
- [ ] Migration có version, prefix và kiểm thử.
- [ ] Backup có retention và restore drill.
- [ ] Cache miss không làm hỏng nghiệp vụ.
- [ ] TTL được chọn theo freshness và tải upstream.
- [ ] Cache key có namespace và cardinality hợp lý.
- [ ] Nhiều replica dùng shared cache nếu cần consistency liên replica.
- [ ] Projection có source, watermark, build ID và schema version.
- [ ] Rebuild không xóa snapshot đang phục vụ trước khi snapshot mới hợp lệ.
- [ ] Checkpoint được commit cùng dữ liệu đã xử lý.
- [ ] Scheduled task có ID ổn định và timeout.
- [ ] Chọn local/global scope theo hành vi nhiều replica.
- [ ] Task handler idempotent và có thể chạy lại.
- [ ] Task xử lý cancellation/timeout theo khả năng của implementation.
- [ ] Có metric freshness, duration, failure và record count.
- [ ] Có kế hoạch invalidation khi nguồn thay đổi hoặc dữ liệu bị xóa.
- [ ] Secret và PII không xuất hiện trong cache key, log hoặc projection không cần thiết.
- [ ] Có bài kiểm thử restart, cache loss, upstream failure và rebuild recovery.

## Tài liệu tham khảo

- [Backstage — Database Service](https://backstage.io/docs/backend-system/core-services/database/): coreServices.database, Knex client, plugin scope và migrations.
- [Backstage — Cache Service](https://backstage.io/docs/next/backend-system/core-services/cache/): cache namespace, memory/Redis/Valkey/Memcache/Infinispan và TTL.
- [Backstage — Scheduler Service](https://backstage.io/docs/backend-system/core-services/scheduler/): scheduled tasks, scope local/global, trạng thái task, trigger/cancel và test.
- [Backstage — Backend Plugins](https://backstage.io/docs/backend-system/architecture/plugins/): plugin isolation, horizontal scalability và database state.
- [Backstage — Configuring Plugin Databases](https://backstage.io/docs/tutorials/configuring-plugin-databases/): database connection theo plugin và cấu hình production.
- [Backstage — Backend Services](https://backstage.io/docs/backend-system/architecture/services/): service scope và kiến trúc core services.
- [Backstage — Building Backend Plugins and Modules](https://backstage.io/docs/next/backend-system/building-plugins-and-modules/): backend plugin, module và truy cập database.

> **Lưu ý phiên bản:** Ví dụ sử dụng New Backend System, coreServices.database, coreServices.cache và coreServices.scheduler. Cache backend và cấu hình database có thể khác theo Backstage release. Đối chiếu schema cấu hình và API package trong lockfile trước khi áp dụng vào portal production.
