# Thiết kế scheduled task bằng Scheduler Service

## 1. Vai trò của Scheduler Service

Trong module **DEVOPS_BACKSTAGE**, backend plugin có thể cần chạy các công việc định kỳ: đồng bộ dữ liệu từ hệ thống DevOps, làm mới metadata, thu thập deployment status, cập nhật chỉ mục tìm kiếm hoặc kiểm tra tài nguyên đã hết hạn. Những công việc này không nên phụ thuộc vào một HTTP request của người dùng, vì chúng cần chạy theo lịch, tiếp tục hoạt động khi không có người dùng truy cập và phối hợp được khi Backstage chạy nhiều backend instance.

Backstage cung cấp **Scheduler Service** như một core service của backend system. Plugin đăng ký một task với lịch chạy và một hàm thực thi. Scheduler chịu trách nhiệm tìm thời điểm task đến hạn, phối hợp việc chạy trên các backend instance, tránh các lần chạy chồng lấn trong phạm vi được cấu hình và cung cấp trạng thái để vận hành.

Scheduler Service phù hợp với tác vụ nền có lịch lặp lại hoặc cần được kích hoạt thủ công. Nó không phải một hàng đợi tổng quát để lưu từng message/job của người dùng. Nếu nghiệp vụ cần payload riêng cho từng job, tiến độ từng bước, retry policy phức tạp, priority, dead-letter queue hoặc workflow kéo dài nhiều giờ/ngày, hãy cân nhắc queue/workflow engine chuyên dụng và dùng scheduler làm nguồn kích hoạt nếu cần.

## 2. Kiến trúc và vòng đời task

Một scheduled task trong Backstage có bốn phần:

1. **Registration:** backend plugin khai báo task trong quá trình khởi tạo.
2. **Schedule:** định nghĩa chu kỳ hoặc cách kích hoạt, thời gian chờ ban đầu, phạm vi điều phối và timeout.
3. **Invocation:** hàm thực thi công việc nghiệp vụ.
4. **State and coordination:** Scheduler Service theo dõi task, chọn worker thực thi và cung cấp thông tin vận hành.

~~~mermaid
flowchart TD
    P["Backend plugin khởi tạo"] --> S["Inject coreServices.scheduler"]
    S --> R["scheduleTask: id + schedule + fn"]
    R --> DB[("Scheduler storage / database")]
    DB --> W1["Backend instance A"]
    DB --> W2["Backend instance B"]
    DB --> W3["Backend instance C"]
    W1 -->|Global lock / task due| RUN["Một worker thực thi task"]
    W2 -.->|Không giành được lượt| WAIT["Chờ lượt tiếp theo"]
    W3 -.->|Không giành được lượt| WAIT
    RUN --> FN["Task function"]
    FN --> STATE["Cập nhật kết quả và trạng thái"]
    STATE --> DB
~~~

Scheduler Service là core service được cung cấp qua coreServices.scheduler từ package @backstage/backend-plugin-api. Trong backend system mới, service được khởi tạo cùng các core service khác; plugin chỉ cần khai báo dependency và gọi API.

Default Scheduler Service sử dụng Database Service, logger, HTTP router, plugin metadata và lifecycle service. Điều này cho phép task được phối hợp giữa các process, thay vì dựa vào timer nằm trong bộ nhớ của một process duy nhất.

### 2.1. Task registration thuộc về plugin

Task ID phải ổn định và duy nhất trong phạm vi plugin. Khi nhiều backend instance cùng chạy một plugin, các instance đều đăng ký cùng một task ID và cùng định nghĩa lịch. Scheduler dùng scope để phối hợp việc thực thi.

Ví dụ task ID:

- refresh-deployment-inventory
- sync-github-metadata
- rebuild-service-index
- expire-stale-preview-environments

Không tạo task ID mới mỗi lần có HTTP request hoặc mỗi lần một người dùng bấm nút. Registration thường diễn ra một lần trong plugin initialization; người dùng hoặc operator có thể kích hoạt task đã đăng ký qua triggerTask.

### 2.2. Scheduler state khác business state

Scheduler lưu trạng thái điều phối: task đang chạy hay idle, thời điểm chạy tiếp theo, lần chạy gần nhất và lỗi gần nhất. Những thông tin này không thay thế trạng thái nghiệp vụ của plugin.

Ví dụ, Scheduler có thể cho biết task sync-deployments vừa chạy xong, nhưng không tự lưu rằng deployment payment-service đã đồng bộ đến revision nào. Nếu cần checkpoint, cursor, số lượng bản ghi hoặc trạng thái từng entity, plugin phải lưu chúng vào database riêng của nghiệp vụ.

## 3. Khai báo Scheduler Service trong backend plugin

Với backend system mới, dependency được khai báo trong env.registerInit. Ví dụ plugin deployment đăng ký task làm mới inventory mỗi 15 phút:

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
        scheduler: coreServices.scheduler,
        logger: coreServices.logger,
      },
      async init({ scheduler, logger }) {
        await scheduler.scheduleTask({
          id: 'refresh-deployment-inventory',
          frequency: { minutes: 15 },
          initialDelay: { seconds: 30 },
          timeout: { minutes: 10 },
          scope: 'global',
          fn: async signal => {
            logger.info('Starting deployment inventory refresh');
            await refreshDeploymentInventory({ signal, logger });
            logger.info('Deployment inventory refresh completed');
          },
        });
      },
    });
  },
});
~~~

refreshDeploymentInventory là hàm nghiệp vụ của plugin. Hàm này nên nằm ở module riêng để có thể kiểm thử độc lập, tái sử dụng trong API thủ công và chạy bằng scheduler.

Các điểm cần chú ý:

- Import coreServices và createBackendPlugin từ @backstage/backend-plugin-api.
- Khai báo scheduler: coreServices.scheduler trong deps.
- Gọi await scheduler.scheduleTask(...) trong init.
- ID ổn định trong toàn bộ vòng đời của plugin.
- timeout là trường bắt buộc.
- fn phải trả về void hoặc Promise<void> và chỉ kết thúc khi công việc đã hoàn tất hoặc đã xử lý hủy.

Core service được inject theo cơ chế dependency của Backstage. Không tự tạo setInterval, node-cron hoặc một Scheduler instance khác trong plugin khi nhu cầu chỉ là scheduled task thông thường.

## 4. Định nghĩa lịch chạy

SchedulerServiceTaskScheduleDefinition cung cấp bốn thuộc tính chính: frequency, initialDelay, scope và timeout.

### 4.1. Chạy theo khoảng thời gian

frequency có thể là một HumanDuration:

~~~ts
frequency: { seconds: 30 }
frequency: { minutes: 15 }
frequency: { hours: 6 }
frequency: { days: 1 }
~~~

Ví dụ:

~~~ts
await scheduler.scheduleTask({
  id: 'refresh-service-catalog',
  frequency: { hours: 1 },
  timeout: { minutes: 20 },
  fn: async () => {
    await refreshServiceCatalog();
  },
});
~~~

Scheduler cố gắng tuân theo cadence và tránh invocation chồng lấn. Đây là lịch chạy best-effort, không phải bộ định thời gian thực. Nếu một lần chạy kéo dài hơn frequency và chưa vượt timeout, invocation tiếp theo có thể bị dời tới khi lần trước kết thúc.

### 4.2. Chạy theo cron expression

Khi cần lịch theo ngày/giờ, dùng object cron:

~~~ts
await scheduler.scheduleTask({
  id: 'nightly-service-audit',
  frequency: { cron: '0 0 2 * * *' },
  timeout: { minutes: 30 },
  fn: async signal => {
    await runServiceAudit(signal);
  },
});
~~~

Scheduler hỗ trợ crontab-style expression với trường giây tùy chọn:

~~~text
┌────────────── giây (0-60, tùy chọn)
│ ┌──────────── phút (0-59)
│ │ ┌────────── giờ (0-23)
│ │ │ ┌──────── ngày trong tháng (1-31)
│ │ │ │ ┌────── tháng (1-12)
│ │ │ │ │ ┌──── ngày trong tuần (0-6, 0 là Chủ nhật)
│ │ │ │ │ │
* * * * * *
~~~

Ví dụ thường gặp:

| Mục tiêu | Cron expression |
| --- | --- |
| Mỗi phút | 0 * * * * * |
| Mỗi 15 phút | 0 */15 * * * * |
| Mỗi giờ, đầu giờ | 0 0 * * * * |
| Mỗi ngày lúc 02:00 | 0 0 2 * * * |
| Mỗi thứ Hai lúc 08:30 | 0 30 8 * * 1 |

Cron chỉ mô tả thời điểm dự kiến. Hãy kiểm tra múi giờ của môi trường backend và thử expression trong môi trường phát triển trước khi dùng cho lịch nghiệp vụ quan trọng. Không giả định task sẽ bắt đầu chính xác ở giây đã khai báo.

### 4.3. Chỉ chạy khi được kích hoạt thủ công

Đặt frequency thành manual nếu task không có lịch tự động:

~~~ts
await scheduler.scheduleTask({
  id: 'rebuild-deployment-index',
  frequency: { trigger: 'manual' },
  timeout: { minutes: 15 },
  fn: async signal => {
    await rebuildDeploymentIndex(signal);
  },
});
~~~

Task manual vẫn được đăng ký và theo dõi bởi Scheduler Service. Plugin có thể gọi scheduler.triggerTask('rebuild-deployment-index') khi có yêu cầu hợp lệ, hoặc operator gọi endpoint trigger của scheduler.

Manual trigger phù hợp với thao tác quản trị như rebuild index hoặc refresh dữ liệu. Nếu một thao tác cần trả kết quả đồng bộ ngay cho HTTP caller, hãy cân nhắc thực thi nghiệp vụ trực tiếp qua API và chỉ dùng scheduler cho tác vụ nền thực sự.

## 5. Initial delay, timeout và scope

Ba trường này quyết định cách task khởi động và phối hợp trên nhiều backend instance.

### 5.1. initialDelay

initialDelay là khoảng thời gian chờ trước lần invocation đầu tiên của worker:

~~~ts
initialDelay: { seconds: 45 }
~~~

Nó hữu ích khi backend vừa khởi động và các dependency như database, cache hoặc hệ thống ngoài cần thời gian ổn định. Nó cũng giúp dàn tải khi nhiều instance được triển khai gần như cùng lúc.

initialDelay được áp dụng theo từng worker. Với task có scope global, một worker mới có thể đang chờ initial delay trong khi một worker cũ đã ổn định vẫn tiếp tục xử lý task. Vì vậy, initialDelay không phải cơ chế tạm dừng task trên toàn cụm.

### 5.2. timeout

timeout là thời lượng tối đa mà một invocation được phép giữ trạng thái chạy trước khi scheduler coi nó đã timeout và giải phóng lượt cho invocation mới:

~~~ts
timeout: { minutes: 10 }
~~~

Chọn timeout dựa trên thời gian xử lý bình thường, số lượng bản ghi và độ trễ hệ thống ngoài. Timeout quá ngắn làm task bị xem là hết hạn khi công việc vẫn đang diễn ra. Timeout quá dài khiến việc phục hồi sau khi worker chết chậm hơn.

Timeout không thay thế timeout cho HTTP request, database query hoặc từng bước xử lý. Hãy đặt timeout cho dependency và thiết kế task để có thể dừng khi nhận abort signal.

### 5.3. scope global và local

| Scope | Hành vi | Khi nên dùng |
| --- | --- | --- |
| global | Scheduler phối hợp để một backend worker thực thi task tại một thời điểm trên toàn cụm | Đồng bộ dữ liệu dùng chung, ingest Catalog, refresh index chung |
| local | Mỗi backend instance chạy task theo lịch riêng; không điều phối độc quyền giữa các host | Công việc cần chạy trên từng instance hoặc tài nguyên cục bộ |

Mặc định là global.

Ví dụ global:

~~~ts
await scheduler.scheduleTask({
  id: 'sync-shared-devops-inventory',
  frequency: { minutes: 10 },
  timeout: { minutes: 5 },
  scope: 'global',
  fn: async signal => syncSharedInventory(signal),
});
~~~

Nếu Backstage chạy ba backend instance, scheduler sẽ phân phối các lượt chạy giữa các worker thay vì tăng tần suất lên ba lần.

Ví dụ local:

~~~ts
await scheduler.scheduleTask({
  id: 'refresh-local-runtime-cache',
  frequency: { minutes: 5 },
  timeout: { minutes: 2 },
  scope: 'local',
  fn: async signal => refreshRuntimeCache(signal),
});
~~~

Với local, mỗi host có lịch chạy riêng. Scheduler ngăn các lần chạy chồng lấn trong cùng worker, nhưng không ngăn hai host chạy cùng lúc. Không dùng local cho tác vụ có side effect toàn cục nếu không có khóa/idempotency bổ sung.

## 6. Viết task function có thể hủy

Task function có thể nhận AbortSignal. Khi task bị cancel hoặc backend cần dừng công việc, hàm phải kiểm tra signal, truyền nó xuống các request hỗ trợ cancellation và kết thúc sớm.

~~~ts
type RefreshOptions = {
  signal: AbortSignal;
  logger: LoggerService;
};

async function refreshDeploymentInventory({
  signal,
  logger,
}: RefreshOptions): Promise<void> {
  const services = await loadServicesToRefresh();

  for (const service of services) {
    if (signal.aborted) {
      logger.info('Deployment refresh was aborted');
      return;
    }

    const response = await fetch(service.statusUrl, { signal });

    if (!response.ok) {
      throw new Error(
        'Failed to fetch deployment status for ' + service.name,
      );
    }

    const deployment = await response.json();
    await saveDeploymentStatus(service.name, deployment);
  }
}
~~~

Nếu dependency không hỗ trợ AbortSignal, kiểm tra signal.aborted giữa các bước và giữ từng bước đủ ngắn để có thể dừng có kiểm soát. Với batch lớn, chia công việc thành các chunk nhỏ.

### 6.1. Phân biệt hai abort signal

Invocation definition có thuộc tính signal tùy chọn để dừng việc lặp lại của task:

~~~ts
const controller = new AbortController();

await scheduler.scheduleTask({
  id: 'refresh-internal-cache',
  frequency: { minutes: 5 },
  timeout: { minutes: 2 },
  signal: controller.signal,
  fn: async invocationSignal => {
    await refreshCache(invocationSignal);
  },
});

// Khi cần dừng lịch lặp lại:
controller.abort();
~~~

Ở đây:

- signal trong object đăng ký điều khiển việc recurring execution tiếp tục hay dừng.
- invocationSignal là signal được truyền vào hàm cho lần chạy hiện tại để hàm có thể hủy công việc đang làm.

Trong phần lớn plugin, chỉ cần nhận invocationSignal trong fn và để Scheduler Service quản lý vòng đời cùng backend. Dùng signal đăng ký riêng khi plugin có lý do rõ ràng để dừng lịch trước khi backend process kết thúc.

### 6.2. Hủy task không phải force kill

API cancel gửi yêu cầu hủy. Scheduler có thể cần một khoảng ngắn để worker nhận tín hiệu; task implementation phải chủ động phản hồi signal. Một vòng lặp CPU-bound hoặc một request không có timeout và không hỗ trợ abort có thể tiếp tục chạy lâu hơn dự kiến.

Vì vậy:

- Truyền signal xuống fetch/HTTP client nếu hỗ trợ.
- Không chờ một batch khổng lồ mới kiểm tra signal.
- Đặt timeout cho API bên ngoài và database query.
- Dọn tài nguyên trong finally.
- Không bắt lỗi abort rồi tiếp tục xử lý phần còn lại như một lần chạy thành công.

## 7. Idempotency và an toàn khi chạy nhiều instance

Scheduler phối hợp việc cấp lượt chạy, nhưng task vẫn phải được thiết kế để chịu được retry, timeout, restart và thay đổi topology của backend.

Một task có thể bị gián đoạn sau khi đã thực hiện một phần side effect. Ví dụ, task cập nhật 100 deployment records, đã lưu 60 record thì worker bị dừng. Lần chạy tiếp theo có thể đọc lại toàn bộ danh sách.

### 7.1. Thiết kế idempotent

Một thao tác idempotent có thể được thực hiện nhiều lần mà không làm sai kết quả cuối cùng:

- Dùng upsert theo external resource ID thay cho insert mù.
- Dùng unique constraint cho khóa nghiệp vụ.
- Ghi đè trạng thái bằng giá trị mới nhất thay vì cộng dồn ngoài ý muốn.
- Dùng idempotency key cho API tạo tài nguyên.
- Lưu cursor/checkpoint sau khi một chunk được xác nhận.
- Kiểm tra version/revision trước khi ghi đè dữ liệu mới hơn.

Ví dụ:

~~~ts
async function saveDeploymentStatus(
  serviceName: string,
  deployment: DeploymentSnapshot,
): Promise<void> {
  await database('deployment_status')
    .insert({
      service_name: serviceName,
      revision: deployment.revision,
      status: deployment.status,
      updated_at: new Date(),
    })
    .onConflict('service_name')
    .merge({
      revision: deployment.revision,
      status: deployment.status,
      updated_at: new Date(),
    });
}
~~~

Đây là ví dụ với Knex; tên bảng và cột thuộc mô hình dữ liệu của plugin. Cần thêm migration và unique key phù hợp.

### 7.2. Checkpoint cho batch dài

Với công việc có nhiều bản ghi, lưu checkpoint để có thể tiếp tục:

~~~ts
async function syncInventory(signal: AbortSignal): Promise<void> {
  let cursor = await loadSyncCursor();

  while (!signal.aborted) {
    const page = await fetchNextInventoryPage(cursor);
    if (page.items.length === 0) {
      await markSyncCompleted();
      return;
    }

    await persistInventoryPage(page.items);
    cursor = page.nextCursor;
    await saveSyncCursor(cursor);
  }
}
~~~

Chỉ cập nhật cursor sau khi dữ liệu của page đã được lưu thành công. Nếu ghi cursor trước khi lưu dữ liệu, lỗi giữa hai bước có thể làm bỏ sót bản ghi.

### 7.3. Không dựa vào in-memory lock

Một biến boolean như isRunning chỉ điều phối trong một process. Khi backend chạy nhiều instance, mỗi process có một bản sao biến riêng. Dùng scope global cho task dùng chung và database/coordination phù hợp; dùng unique constraint hoặc khóa nghiệp vụ nếu side effect vẫn có thể bị lặp.

Scheduler tránh overlap theo cơ chế của nó, nhưng không biến task thành exactly-once transaction. Thiết kế idempotent vẫn là yêu cầu của ứng dụng.

## 8. Lưu dữ liệu nghiệp vụ bằng Database Service

Scheduler lưu metadata điều phối của task. Plugin cần lưu dữ liệu của mình bằng coreServices.database, không ghi trực tiếp vào các bảng nội bộ mà Scheduler Service quản lý.

Ví dụ plugin nhận Database Service:

~~~ts
env.registerInit({
  deps: {
    scheduler: coreServices.scheduler,
    database: coreServices.database,
    logger: coreServices.logger,
  },
  async init({ scheduler, database, logger }) {
    const client = await database.getClient();

    await scheduler.scheduleTask({
      id: 'sync-deployment-inventory',
      frequency: { minutes: 10 },
      timeout: { minutes: 8 },
      scope: 'global',
      fn: async signal => {
        await syncInventory({ client, signal, logger });
      },
    });
  },
});
~~~

Plugin tự quản lý schema và migration của bảng nghiệp vụ. Database Service tạo logical database theo plugin và cung cấp Knex client. Khi chạy production nhiều instance, cấu hình database phải dùng backend storage bền vững và được chia sẻ theo kiến trúc triển khai để scheduler có thể điều phối nhất quán.

SQLite in-memory phù hợp với local development/test nhưng dữ liệu mất khi process dừng và không phải cấu hình production cho task cần coordination giữa nhiều backend instance. Backstage khuyến nghị dùng cơ sở dữ liệu production phù hợp như PostgreSQL theo hướng dẫn database của dự án.

### 8.1. Phân biệt ba loại dữ liệu

| Dữ liệu | Nơi lưu |
| --- | --- |
| Lịch, trạng thái chạy, worker state | Scheduler Service quản lý |
| Business state: inventory, cursor, revision, audit result | Database của plugin |
| Dữ liệu tạm có thể tái tạo: cache | Cache Service hoặc storage tạm phù hợp |

Không dùng scheduler state làm nơi lưu lịch sử nghiệp vụ. Nếu cần audit trail, hãy ghi bảng riêng với task ID, thời gian bắt đầu/kết thúc, kết quả, số lượng bản ghi và error summary theo chính sách lưu trữ của tổ chức.

## 9. Xử lý lỗi, timeout và retry

Nếu task function reject/throw, Scheduler có thể ghi nhận lỗi gần nhất vào taskState.lastRunError. Lần chạy sau vẫn phụ thuộc lịch và trạng thái điều phối. API hiện tại định nghĩa cadence, timeout và trạng thái task; nó không phải một queue API có đầy đủ retry policy, exponential backoff, priority và dead-letter queue.

### 9.1. Log lỗi và để scheduler nhận biết thất bại

~~~ts
fn: async signal => {
  try {
    await refreshDeploymentInventory({ signal, logger });
  } catch (error) {
    if (signal.aborted) {
      logger.info('Deployment inventory refresh cancelled');
      return;
    }

    logger.error('Deployment inventory refresh failed', {
      error: String(error),
    });

    throw error;
  }
}
~~~

Nếu đã log lỗi rồi nhưng không rethrow, scheduler có thể xem hàm đã hoàn tất bình thường. Chỉ bắt lỗi khi plugin có thể xử lý nó một cách có chủ đích; nếu thất bại phải được thể hiện trong task state thì hãy để lỗi truyền ra ngoài.

### 9.2. Chọn timeout theo công việc

Không đặt timeout bằng đúng thời gian trung bình của task. Hãy tính đến:

- Số lượng resource lớn nhất dự kiến.
- Thời gian chờ API bên ngoài.
- Database latency và connection pool.
- Retry nội bộ cho một request ngắn.
- Thời gian cần thiết để flush checkpoint.

Timeout cần đủ dài cho một lần chạy bình thường nhưng hữu hạn để scheduler có thể phục hồi khi worker chết.

### 9.3. Retry và backoff

Với lỗi transient, plugin có thể retry một số bước nhỏ bên trong task bằng exponential backoff có giới hạn và jitter. Với lỗi kéo dài, hãy để invocation kết thúc thất bại và chờ cadence tiếp theo, hoặc chuyển công việc sang queue có retry policy rõ ràng.

Không retry vô hạn trong cùng invocation vì nó có thể giữ worker và database lock quá lâu. Không retry lỗi cấu hình hoặc permission vĩnh viễn như lỗi 401/403 mà không có thay đổi credential.

### 9.4. Không chạy hai lần khi lần trước đã hết timeout

Nếu task vượt timeout, scheduler có thể giải phóng lượt chạy để một worker khác nhận invocation mới. Worker cũ có thể đang xử lý dependency không phản hồi hoặc chưa kịp dừng. Đây là lý do timeout, abort handling và idempotency phải được thiết kế cùng nhau.

## 10. Trigger và cancel task

Scheduler Service có API lập trình:

| Method | Mục đích |
| --- | --- |
| scheduleTask(task) | Đăng ký task và lịch chạy |
| triggerTask(id) | Kích hoạt task ngay |
| cancelTask(id) | Hủy task đang chạy |
| getScheduledTasks() | Lấy các task đã được đăng ký trong scheduler instance |
| createScheduledTaskRunner(schedule) | Tạo runner có lịch nhưng chưa gắn hàm thực thi cụ thể |

Ví dụ trigger thủ công:

~~~ts
await scheduler.triggerTask('refresh-deployment-inventory');
~~~

Nếu task ID chưa đăng ký, triggerTask trả lỗi NotFound. Nếu task đang chạy, scheduler trả Conflict thay vì khởi chạy một invocation chồng lấn.

Ví dụ cancel:

~~~ts
await scheduler.cancelTask('refresh-deployment-inventory');
~~~

cancelTask chỉ hợp lệ khi task đang chạy. Nếu task không tồn tại sẽ trả NotFound; nếu task không ở trạng thái running sẽ trả Conflict. Hàm task cần xử lý abort signal để dừng công việc đang thực thi.

## 11. Scheduler REST API để vận hành

Scheduler Service cung cấp REST API dưới base URL của từng plugin. API này cho phép operator kiểm tra trạng thái, kích hoạt hoặc cancel task đã đăng ký.

### 11.1. Liệt kê task

~~~http
GET /api/deployment/.backstage/scheduler/v1/tasks
~~~

Response có cấu trúc tương tự:

~~~json
{
  "tasks": [
    {
      "taskId": "refresh-deployment-inventory",
      "pluginId": "deployment",
      "scope": "global",
      "settings": {
        "version": 2,
        "cadence": "PT15M",
        "initialDelayDuration": "PT30S",
        "timeoutAfterDuration": "PT10M"
      },
      "taskState": {
        "status": "idle",
        "startsAt": "2026-11-30T02:15:00.000Z",
        "lastRunEndedAt": "2026-11-30T02:00:05.000Z"
      },
      "workerState": {
        "status": "idle"
      }
    }
  ]
}
~~~

Ví dụ trên minh họa cấu trúc; thời gian và giá trị cadence phụ thuộc cấu hình thật. Các trường thường quan tâm:

| Trường | Ý nghĩa |
| --- | --- |
| taskId | ID duy nhất trong plugin |
| pluginId | Plugin sở hữu task |
| scope | global hoặc local |
| settings.cadence | Khoảng thời gian, cron hoặc manual đã đăng ký |
| settings.initialDelayDuration | Initial delay nếu có |
| settings.timeoutAfterDuration | Timeout của invocation |
| taskState.status | idle hoặc running |
| taskState.startsAt | Thời điểm dự kiến chạy tiếp theo nếu task có lịch tự động |
| taskState.lastRunError | Lỗi của lần chạy gần nhất nếu có |
| taskState.lastRunEndedAt | Thời điểm lần chạy gần nhất kết thúc |
| workerState.status | initial-wait, running hoặc idle |

Khi task đang chạy, taskState có thể chứa startedAt và timesOutAt. Với task manual, startsAt không được thiết lập vì không có lịch tự động kế tiếp.

### 11.2. Trigger qua REST

~~~http
POST /api/deployment/.backstage/scheduler/v1/tasks/refresh-deployment-inventory/trigger
~~~

Request không cần body. Scheduler đưa task vào trạng thái sẵn sàng để worker thực thi; có thể có một độ trễ ngắn trước khi worker nhận việc.

Các response chính:

- 200 OK: trigger được chấp nhận.
- 404 Not Found: task ID chưa được đăng ký trong plugin.
- 409 Conflict: task đang chạy.

### 11.3. Cancel qua REST

~~~http
POST /api/deployment/.backstage/scheduler/v1/tasks/refresh-deployment-inventory/cancel
~~~

Khi task ID có ký tự đặc biệt, encode ID thành một path segment bằng encodeURIComponent trước khi tạo URL. Response chính:

- 200 OK: yêu cầu cancel thành công.
- 404 Not Found: không có task tương ứng.
- 409 Conflict: task không ở trạng thái running.

Các endpoint này là công cụ vận hành. Hãy áp dụng xác thực, phân quyền và giới hạn truy cập phù hợp với backend; không công khai thao tác trigger/cancel cho người dùng không có trách nhiệm vận hành.

## 12. createScheduledTaskRunner cho thành phần cần nhận schedule

Thông thường plugin gọi scheduler.scheduleTask và cung cấp cả lịch lẫn hàm fn. Một số API khác lại muốn nhận một SchedulerServiceTaskRunner để tự quyết định cách gọi task, còn phần bao ngoài quyết định lịch.

Trong trường hợp đó, dùng:

~~~ts
const schedule = scheduler.createScheduledTaskRunner({
  frequency: { minutes: 10 },
  initialDelay: { seconds: 3 },
  timeout: { minutes: 15 },
});
~~~

createScheduledTaskRunner tạo một recurring runner đang dormant. Có thể truyền runner này cho thành phần như Search collator, nơi thành phần đó sẽ cung cấp task invocation khi cần. Cách này tách trách nhiệm:

- Lớp ngoài quyết định cadence, initial delay, scope và timeout.
- Lớp trong quyết định task function và cách thực hiện công việc.

Đây là pattern nâng cao, hữu ích khi tích hợp các API đã thiết kế để nhận scheduler runner. Với scheduled task thông thường của plugin, scheduleTask đơn giản và dễ đọc hơn.

## 13. Kiểm thử scheduled task

Backstage cung cấp mockServices.scheduler trong @backstage/backend-test-utils. Mock scheduler cho phép kiểm thử registration và kích hoạt task mà không phải chờ đồng hồ thật hoặc chạy một backend cluster.

### 13.1. Test task được đăng ký và trigger

~~~ts
import { mockServices, startTestBackend } from '@backstage/backend-test-utils';
import { deploymentPlugin } from './plugin';

describe('deployment scheduled tasks', () => {
  it('triggers the deployment inventory refresh task', async () => {
    const scheduler = mockServices.scheduler();

    const { server } = await startTestBackend({
      features: [
        deploymentPlugin,
        scheduler.factory(),
      ],
    });

    await scheduler.triggerTask('refresh-deployment-inventory');

    // Kiểm tra database hoặc fake API mà task đã cập nhật.
    // server có thể được dùng để gọi API của plugin trong test.
  });
});
~~~

Mock scheduler mặc định trong startTestBackend có thể chạy ngay task được đăng ký khi backend test khởi động, nếu task không dùng manual trigger hoặc initial delay. Điều này giúp test startup behavior nhưng có thể làm test khó điều khiển nếu muốn trigger đúng thời điểm.

### 13.2. Kiểm soát task startup

scheduler.factory nhận các option phục vụ test:

| Option | Ý nghĩa |
| --- | --- |
| skipTaskRunOnStartup | Không tự chạy task ngay khi test backend khởi động |
| includeManualTasksOnStartup | Cho phép xử lý manual task trong startup behavior của mock |
| includeInitialDelayedTasksOnStartup | Cho phép xử lý task có initial delay trong startup behavior của mock |

Ví dụ:

~~~ts
const scheduler = mockServices.scheduler();

const { server } = await startTestBackend({
  features: [
    deploymentPlugin,
    scheduler.factory({
      skipTaskRunOnStartup: true,
    }),
  ],
});

await scheduler.triggerTask('refresh-deployment-inventory');
~~~

### 13.3. Test hàm nghiệp vụ độc lập

Không nên chỉ test rằng scheduler đã gọi function. Phần quan trọng là business logic có thể chạy đúng khi nhận dữ liệu khác nhau, lỗi từ provider hoặc abort signal.

Tách hàm:

~~~ts
export async function refreshDeploymentInventory(
  options: {
    signal: AbortSignal;
    repository: DeploymentRepository;
    provider: DeploymentProvider;
  },
): Promise<void> {
  const services = await options.repository.listServices();

  for (const service of services) {
    if (options.signal.aborted) {
      return;
    }

    const status = await options.provider.getStatus(
      service.externalId,
      { signal: options.signal },
    );

    await options.repository.upsertStatus(service.name, status);
  }
}
~~~

Test hàm nghiệp vụ có thể dùng fake repository/provider:

~~~ts
it('updates each service status', async () => {
  const controller = new AbortController();
  const repository = createFakeDeploymentRepository([
    { name: 'payment-service', externalId: 'payments-prod' },
  ]);
  const provider = createFakeDeploymentProvider({
    'payments-prod': { status: 'healthy', revision: 'abc123' },
  });

  await refreshDeploymentInventory({
    signal: controller.signal,
    repository,
    provider,
  });

  expect(repository.upsertStatus).toHaveBeenCalledWith(
    'payment-service',
    { status: 'healthy', revision: 'abc123' },
  );
});
~~~

Ngoài ra nên test:

- Abort xảy ra giữa hai batch.
- Provider trả lỗi 401/403/429/5xx.
- Database write lỗi.
- Danh sách đầu vào rỗng.
- Một bản ghi lỗi nhưng chính sách cho phép tiếp tục các bản ghi khác.
- Lần chạy lặp lại không tạo duplicate.

## 14. Logging, monitoring và vận hành

Scheduled task không có người dùng đang chờ response, vì vậy log và trạng thái vận hành là cách chính để biết task có hoạt động không.

### 14.1. Log theo từng invocation

Mỗi lần chạy nên ghi các thông tin:

- Task ID.
- Thời điểm bắt đầu và kết thúc.
- Số lượng item đọc/ghi.
- Thời gian xử lý.
- Số lỗi và loại lỗi.
- Kết quả: success, partial hoặc failed.
- Lý do dừng nếu nhận abort signal.

Không ghi API token, authorization header, secret hoặc dữ liệu nhạy cảm vào log. Nếu log tên entity hoặc external resource ID, tuân thủ chính sách dữ liệu của portal.

### 14.2. Theo dõi trạng thái Scheduler

Dùng REST API GET tasks để kiểm tra:

- Task có được đăng ký sau startup không.
- Task đang idle hay running.
- startsAt có được thiết lập như mong đợi không.
- lastRunEndedAt có được cập nhật không.
- lastRunError có xuất hiện liên tục không.
- Worker đang initial-wait, running hay idle.

Một task có status idle không có nghĩa là chưa từng chạy; hãy xem lastRunEndedAt và lastRunError.

### 14.3. Chỉ số nghiệp vụ

Ngoài trạng thái scheduler, plugin nên theo dõi các chỉ số có ý nghĩa:

| Metric/measurement | Ý nghĩa |
| --- | --- |
| Invocation count | Số lần task được chạy |
| Duration | Thời gian mỗi invocation |
| Success/failure count | Số lần thành công/thất bại |
| Items processed | Số entity/resource được xử lý |
| Last successful run | Thời điểm lần chạy thành công gần nhất |
| Backlog/checkpoint age | Độ trễ của dữ liệu chưa được đồng bộ |

Nếu chỉ nhìn lastRunEndedAt, một task có thể chạy liên tục nhưng không đồng bộ được dữ liệu mới. Vì vậy cần theo dõi thêm kết quả nghiệp vụ và độ trễ dữ liệu.

## 15. Lưu ý triển khai nhiều backend instance

Scheduler Service hướng tới task phân tán trên các backend instance. Để hành vi này đáng tin cậy trong production:

1. Các backend instance phải dùng cùng logical database của plugin và cùng cấu hình task.
2. Dùng database bền vững, có backup/monitoring; tránh in-memory SQLite cho môi trường nhiều instance.
3. Đặt task ID và schedule giống nhau ở mọi instance chạy cùng plugin version.
4. Dùng global cho task tác động đến dữ liệu dùng chung.
5. Thiết kế idempotent vì process có thể bị dừng giữa chừng.
6. Chọn timeout đủ cho workload nhưng không quá dài.
7. Hỗ trợ AbortSignal và shutdown có kiểm soát.
8. Giám sát trạng thái từ API và log.

### 15.1. Rolling deployment

Khi triển khai rolling update, backend instance cũ và mới có thể cùng tồn tại trong một khoảng thời gian. Cần giữ task ID ổn định và bảo đảm phiên bản mới tương thích với dữ liệu/checkpoint do phiên bản cũ ghi.

Nếu thay đổi định dạng checkpoint hoặc business table:

- Thực hiện migration theo hướng tương thích trong giai đoạn rolling.
- Không xóa field cũ khi instance cũ vẫn có thể chạy.
- Tránh đổi task ID chỉ để ép task chạy lại khi chưa hiểu trạng thái đang lưu.
- Kiểm tra task state và lỗi sau deployment.

### 15.2. Nhiều plugin và database

Scheduler Service được truy cập như core service nhưng task được đăng ký theo plugin. Mỗi plugin có namespace ID riêng; task ID chỉ cần duy nhất trong phạm vi plugin đó.

Không truy cập bảng scheduler nội bộ bằng Knex và không phụ thuộc tên cột/schema nội bộ. Dùng SchedulerService và REST API công khai để thao tác.

## 16. Những trường hợp không nên dùng Scheduler Service

| Nhu cầu | Giải pháp phù hợp hơn |
| --- | --- |
| Gửi email theo lịch cố định, đồng bộ định kỳ | Scheduler Service |
| Refresh Catalog/TechDocs/Search theo chu kỳ | Scheduler Service |
| Chạy kiểm tra định kỳ cho toàn bộ service | Scheduler Service |
| Một job có payload riêng cho từng user và trạng thái tiến độ | Database + queue/workflow engine |
| Retry theo exponential backoff, dead-letter và priority | Queue/workflow engine |
| Workflow nhiều bước kéo dài, cần resume từng bước | Workflow engine |
| Xử lý một request nhỏ cần trả kết quả ngay | HTTP handler/service trực tiếp |
| Timer cục bộ chỉ phục vụ một test | Fake clock hoặc test scheduler |

Scheduler Service nên điều phối thời điểm chạy công việc lặp lại. Logic nghiệp vụ, persistence và xử lý phân tán vẫn thuộc trách nhiệm của plugin.

## 17. Troubleshooting

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
| --- | --- | --- |
| Task không xuất hiện trong GET tasks | Plugin chưa khởi tạo hoặc scheduleTask chưa được gọi | Kiểm tra startup log và dependency coreServices.scheduler |
| Task không chạy lần đầu | Initial delay, manual frequency hoặc task chưa đến lịch | Kiểm tra settings và taskState.startsAt |
| Task chạy trên mọi instance | Đang dùng scope local | Chuyển sang global nếu tác vụ dùng dữ liệu chung |
| Task không chạy trên instance mới | Worker còn initial delay hoặc task chưa đến cadence | Kiểm tra workerState và initialDelay |
| Task liên tục bị timeout | Timeout quá ngắn hoặc dependency chậm | Đo duration, chia batch và cấu hình timeout phù hợp |
| Task chạy lặp lại dữ liệu | Side effect không idempotent hoặc worker trước chưa dừng | Dùng upsert, unique key, checkpoint và abort handling |
| Task state có lastRunError | Hàm task throw/reject | Đọc log và xử lý lỗi provider/database |
| triggerTask trả NotFound | ID sai hoặc plugin chưa đăng ký task | Kiểm tra task ID và plugin ID |
| triggerTask trả Conflict | Task đang chạy | Kiểm tra trạng thái và tránh trigger liên tục |
| cancelTask trả Conflict | Task không ở trạng thái running | Kiểm tra trạng thái trước khi cancel |
| Cancel không dừng ngay | Task không kiểm tra AbortSignal hoặc dependency không hỗ trợ abort | Truyền signal xuống request và kiểm tra giữa batch |
| Các instance có lịch chạy khác nhau | Cấu hình hoặc version không đồng nhất | So sánh task settings và deployment config |
| Task state mất sau restart | Database đang dùng in-memory hoặc cấu hình persistence sai | Kiểm tra backend database production |
| Test task chạy trước assertion | Mock scheduler chạy task lúc startup | Dùng manual trigger hoặc skipTaskRunOnStartup |

### 17.1. Trình tự điều tra

1. Xác nhận plugin backend đã khởi tạo.
2. Kiểm tra task có xuất hiện trong GET /.backstage/scheduler/v1/tasks.
3. Đọc scope, frequency, initialDelay, timeout và trạng thái worker.
4. Kiểm tra lastRunError và backend log.
5. Kiểm tra network/database/provider mà task sử dụng.
6. Kiểm tra AbortSignal, timeout và thời gian xử lý.
7. Xác minh idempotency/checkpoint khi task chạy lại.
8. Trigger thủ công trong môi trường an toàn để cô lập lỗi.

## 18. Chuyển từ API scheduler cũ

Các dự án Backstage cũ có thể còn dùng TaskScheduler, TaskRunner hoặc TaskScheduleDefinition từ package @backstage/backend-tasks. Package này đã được deprecate và hướng dẫn migration là chuyển sang backend system mới, inject coreServices.scheduler từ @backstage/backend-plugin-api.

| API cũ | API mới |
| --- | --- |
| TaskScheduler | coreServices.scheduler |
| TaskRunner | SchedulerServiceTaskRunner |
| TaskFunction | SchedulerServiceTaskFunction |
| TaskScheduleDefinition | SchedulerServiceTaskScheduleDefinition |
| TaskInvocationDefinition | SchedulerServiceTaskInvocationDefinition |

Không tạo mới plugin dựa trên @backstage/backend-tasks nếu dự án đã dùng new backend system. Khi migration, giữ nguyên business function trước, thay cách đăng ký/lifecycle scheduler, sau đó test lại scope, cadence, timeout và cancellation.

## 19. Quy trình thiết kế scheduled task cho DEVOPS_BACKSTAGE

~~~mermaid
flowchart TD
    A["Xác định công việc nền"] --> B{"Có lịch lặp lại?"}
    B -->|Không| C["Dùng API hoặc queue phù hợp"]
    B -->|Có| D["Chọn frequency hoặc cron"]
    D --> E["Chọn global/local scope"]
    E --> F["Đặt initialDelay và timeout"]
    F --> G["Viết task function có AbortSignal"]
    G --> H["Thiết kế idempotency và checkpoint"]
    H --> I["Đăng ký coreServices.scheduler"]
    I --> J["Test bằng mockServices.scheduler"]
    J --> K["Kiểm tra GET tasks và log"]
    K --> L["Deploy nhiều instance và monitor"]
~~~

Các bước đề xuất:

1. Xác định dữ liệu cần đồng bộ và hệ thống nguồn.
2. Xác định cadence theo SLA nghiệp vụ, không chọn lịch quá dày nếu nguồn có rate limit.
3. Chọn global cho inventory/index dùng chung; chỉ chọn local khi mỗi host cần chạy riêng.
4. Đặt timeout theo workload đo được và thêm initial delay nếu cần dàn tải lúc startup.
5. Tách business function khỏi phần đăng ký scheduler.
6. Thêm AbortSignal, timeout cho dependency và batch processing.
7. Lưu business state/checkpoint bằng Database Service.
8. Thiết kế upsert/idempotency để chạy lại an toàn.
9. Test task bằng mock scheduler và fake provider/database.
10. Triển khai staging, kiểm tra task state, lỗi, duration và dữ liệu thực tế.
11. Triển khai production với database bền vững và monitoring.

## 20. Bài thực hành định hướng

Hãy thiết kế task refresh-deployment-inventory cho DEVOPS_BACKSTAGE:

1. Tạo backend plugin deployment và inject coreServices.scheduler.
2. Đăng ký task chạy mỗi 15 phút với scope global.
3. Đặt initialDelay 30 giây và timeout 10 phút.
4. Task đọc danh sách Component từ repository nghiệp vụ.
5. Với mỗi Component, gọi provider lấy deployment status.
6. Lưu kết quả bằng upsert theo entity ref.
7. Lưu checkpoint sau mỗi batch.
8. Dừng khi AbortSignal được kích hoạt.
9. Log số entity đã đọc, cập nhật và lỗi.
10. Viết test bằng mockServices.scheduler và fake provider.
11. Trigger task thủ công bằng scheduler.triggerTask.
12. Kiểm tra task state qua REST API.
13. Mô phỏng lỗi provider và timeout, xác minh lần chạy sau không tạo dữ liệu trùng.
14. Chạy hai backend instance trong staging và xác minh global không làm tần suất chạy tăng gấp đôi.

**Kết quả mong đợi:** người học có thể đăng ký và vận hành scheduled task trong Backstage backend, lựa chọn cadence/scope/timeout phù hợp, phối hợp nhiều backend instance, xử lý cancellation và retry an toàn, đồng thời lưu checkpoint nghiệp vụ riêng trong DEVOPS_BACKSTAGE.

## Tài liệu tham khảo

- [Backstage – Scheduler Service](https://backstage.io/docs/backend-system/core-services/scheduler/)
- [Backstage – SchedulerService API](https://backstage.io/api/stable/interfaces/_backstage_backend-plugin-api.index.SchedulerService.html)
- [Backstage – Scheduler Task Schedule Definition](https://backstage.io/api/stable/interfaces/_backstage_backend-plugin-api.index.SchedulerServiceTaskScheduleDefinition.html)
- [Backstage – Scheduler Task Invocation Definition](https://backstage.io/api/next/interfaces/_backstage_backend-plugin-api.index.SchedulerServiceTaskInvocationDefinition.html)
- [Backstage – Scheduler Task Function](https://backstage.io/api/next/types/_backstage_backend-plugin-api.index.SchedulerServiceTaskFunction.html)
- [Backstage – Backend Test Utilities](https://backstage.io/api/stable/interfaces/_backstage_backend-test-utils.index.MockServices.html)
- [Backstage – Database Service](https://backstage.io/docs/backend-system/core-services/database/)
- [Backstage – Backend Services](https://backstage.io/docs/backend-system/architecture/services/)
- [Backstage – Backend Plugins](https://backstage.io/docs/backend-system/architecture/plugins/)
- [Backstage – Release v1.30.0: backend-tasks deprecation](https://backstage.io/docs/releases/v1.30.0-changelog/)
