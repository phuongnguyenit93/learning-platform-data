# Cấu hình tần suất, timeout, initial delay và phạm vi chạy

## Mục tiêu học tập

Sau bài học thuộc chương **Lưu trữ và lịch tác vụ** của **DEVOPS_BACKSTAGE**, bạn có thể:

1. Giải thích vai trò của Scheduler Service trong backend Backstage và cách nó điều phối tác vụ định kỳ qua nhiều backend instance.
2. Chọn frequency phù hợp bằng duration, cron hoặc manual trigger.
3. Thiết lập timeout dựa trên thời gian thực thi và cách phục hồi khi task bị treo.
4. Dùng initialDelay để giãn tải khi backend khởi động và hiểu giới hạn per-worker của nó.
5. Chọn scope global hoặc local theo loại tài nguyên mà task truy cập.
6. Đọc cấu hình lịch từ app-config.yaml và đăng ký task qua coreServices.scheduler.
7. Phân biệt scheduleTask với createScheduledTaskRunner trong plugin và module.
8. Hiểu quan hệ giữa Scheduler Service, database persistence và trạng thái task.
9. Theo dõi task qua Scheduler REST API, trigger, cancel và test bằng mockServices.scheduler.
10. Thiết kế task có tính idempotent, xử lý lỗi, cancellation và checkpoint an toàn.

## 1. Vì sao backend cần Scheduler Service?

Backstage thường phải chạy công việc nền mà không chờ người dùng mở một trang:

- Đồng bộ User và Group từ HR Directory.
- Quét repository và cập nhật Software Catalog.
- Thu thập tài nguyên cloud từ AWS, Azure hoặc GCP.
- Đọc tài liệu TechDocs và xây dựng Search index.
- Tổng hợp metrics, chi phí hoặc báo cáo vận hành.
- Dọn dữ liệu cache đã hết hạn.
- Gửi thông báo hoặc thực hiện tác vụ bảo trì theo lịch.

Nếu mỗi plugin tự dùng setInterval hoặc cron process riêng, khi Backstage chạy nhiều replica, mỗi replica có thể cùng thực hiện một tác vụ. Một lần đồng bộ Catalog có thể bị chạy lặp, một báo cáo có thể được tạo nhiều lần hoặc API nguồn bị gọi quá mức.

Scheduler Service cung cấp cơ chế đăng ký và điều phối task theo plugin. Nó hỗ trợ lịch định kỳ, giới hạn thời gian, độ trễ khởi động và phạm vi phối hợp giữa các worker.

~~~mermaid
flowchart TD
    PLUGIN["Backend plugin / module"] --> SCHED["Scheduler Service"]
    CONFIG["app-config.yaml<br/>frequency / timeout / initialDelay / scope"] --> SCHED
    SCHED --> STATE["Task state và coordination"]
    STATE --> W1["Backend worker A"]
    STATE --> W2["Backend worker B"]
    STATE --> W3["Backend worker C"]
    W1 --> TASK["Task function"]
    W2 --> TASK
    W3 --> TASK
    TASK --> SOURCE["API / Catalog / Search / Storage"]
    TASK --> DB["Database và checkpoint của plugin"]
~~~

Task được đăng ký trong backend plugin. Scheduler chọn worker thực hiện theo cadence và scope. Task function làm công việc thực tế như gọi API, xử lý dữ liệu hoặc cập nhật database.

Scheduler điều khiển thời điểm và trạng thái chạy. Logic nghiệp vụ, dữ liệu cần lưu, checkpoint và cách xử lý lỗi vẫn thuộc trách nhiệm của plugin.

## 2. Cấu trúc lịch tác vụ

Backstage định nghĩa SchedulerServiceTaskScheduleDefinition với bốn trường chính:

| Trường | Bắt buộc | Ý nghĩa |
| --- | --- | --- |
| frequency | Có | Khi nào task được gọi tiếp theo |
| timeout | Có | Thời gian tối đa trước khi invocation được coi là timeout và được phép retry |
| initialDelay | Không | Khoảng chờ trước lần chạy đầu tiên của mỗi worker |
| scope | Không | Phạm vi phối hợp chạy giữa các backend worker |

Ví dụ một lịch chạy đồng bộ tổ chức mỗi 30 phút:

~~~ts
const schedule = {
  frequency: { minutes: 30 },
  timeout: { minutes: 8 },
  initialDelay: { seconds: 45 },
  scope: 'global' as const,
};
~~~

Các giá trị trên là ví dụ để bắt đầu. Hãy điều chỉnh theo thời gian chạy thực tế, giới hạn API nguồn, số lượng dữ liệu và số replica backend.

## 3. Cấu hình frequency

frequency xác định cadence mà Scheduler dùng để lên lịch invocation tiếp theo. Trường này hỗ trợ duration, cron expression và manual trigger.

### 3.1. Dùng duration

Dùng duration khi task cần chạy lặp theo một khoảng thời gian:

~~~ts
const schedule = {
  frequency: { minutes: 30 },
  timeout: { minutes: 5 },
};
~~~

Một số dạng thường dùng:

| Cấu hình | Ý nghĩa |
| --- | --- |
| { seconds: 30 } | Mỗi 30 giây |
| { minutes: 5 } | Mỗi 5 phút |
| { minutes: 30 } | Mỗi 30 phút |
| { hours: 2 } | Mỗi 2 giờ |
| { days: 1 } | Mỗi ngày |

Duration object dễ đọc và phù hợp với cấu hình TypeScript. Trong app-config, các plugin cũng có thể hỗ trợ human duration hoặc ISO duration string thông qua schedule parser.

### 3.2. Dùng cron expression

Cron phù hợp khi task phải chạy vào thời điểm cụ thể trong lịch:

~~~yaml
schedule:
  frequency:
    cron: "0 2 * * *"
  timeout:
    minutes: 20
  scope: global
~~~

Ví dụ trên biểu diễn lịch chạy lúc 02:00 mỗi ngày theo cron expression năm trường. Scheduler API cũng mô tả dạng cron có thể có trường giây tùy định dạng được hỗ trợ.

Một số ví dụ cron:

| Expression | Ý nghĩa |
| --- | --- |
| 0 * * * * | Đầu mỗi giờ |
| 0 2 * * * | 02:00 mỗi ngày |
| 30 1 * * 1 | 01:30 mỗi thứ Hai |
| 0 0 1 * * | 00:00 ngày đầu mỗi tháng |

Khi dùng cron, kiểm tra timezone của môi trường backend và xác minh thời điểm chạy thực tế ở staging. Không giả định cron luôn chạy theo múi giờ của người dùng đang mở portal.

### 3.3. Dùng manual trigger

Có thể đăng ký task nhưng không tự chạy theo lịch:

~~~yaml
schedule:
  frequency:
    trigger: manual
  timeout:
    minutes: 15
  scope: global
~~~

Manual trigger hữu ích cho:

- Đồng bộ dữ liệu theo yêu cầu của operator.
- Tác vụ migration cần người vận hành chủ động kích hoạt.
- Rebuild index khi có thay đổi lớn.
- Công việc hỗ trợ hoặc xử lý sự cố.

Task vẫn cần được đăng ký và có task ID. Nó chỉ chạy khi được kích hoạt bằng SchedulerService.triggerTask hoặc REST API trigger.

### 3.4. Frequency không phải đồng hồ thời gian thực

Scheduler cố gắng tránh các invocation chồng lấn và thực hiện theo cadence đã khai báo, nhưng thời điểm chạy là best-effort.

Nếu task mất 12 phút nhưng frequency là 10 phút và timeout chưa bị vượt quá, lần chạy tiếp theo có thể phải đợi lần hiện tại hoàn tất. Vì vậy, không nên thiết kế nghiệp vụ phụ thuộc vào việc task bắt đầu chính xác từng giây.

Nếu task cần chạy gần thời gian thực theo event, hãy cân nhắc event bus hoặc message queue. Scheduler phù hợp hơn với polling, reconciliation, indexing và batch work.

## 4. Cấu hình timeout

timeout là thời gian tối đa cho một invocation trước khi Scheduler coi invocation đó đã timeout và giải phóng nó để một invocation mới có thể được thực hiện, có thể trên worker khác.

Ví dụ:

~~~ts
const schedule = {
  frequency: { minutes: 30 },
  timeout: { minutes: 8 },
};
~~~

### 4.1. Chọn timeout dựa trên thời gian thực thi

Không nên chọn timeout chỉ dựa trên thời gian chạy trung bình. Hãy đo thời gian chạy ở các tình huống dữ liệu lớn và API chậm.

Một cách thực tế:

1. Đo thời gian chạy ở staging với dữ liệu gần production.
2. Thu thập p50, p95 và p99 duration.
3. Đặt timeout cao hơn thời gian bình thường ở p95/p99 với một khoảng dự phòng.
4. Đặt giới hạn riêng cho từng request tới API bên ngoài.
5. Theo dõi timeout và điều chỉnh sau khi có số liệu thực tế.

Ví dụ, một lần đồng bộ thường mất 2 phút, p99 mất 5 phút. Timeout 8 phút có thể là điểm bắt đầu hợp lý. Nếu nguồn dữ liệu tăng gấp nhiều lần, phải đo lại.

### 4.2. Timeout không phải cơ chế giết mọi thao tác đang chạy

Khi invocation vượt timeout, Scheduler giải phóng task để một lần chạy khác có thể được nhận. Điều đó không bảo đảm mọi promise, request HTTP hoặc thao tác database trong tiến trình cũ đã tự dừng.

Vì vậy:

- Đặt timeout riêng cho HTTP request và database query.
- Dùng AbortSignal khi task được yêu cầu hủy hoặc worker cần dừng.
- Kiểm tra signal ở các điểm xử lý dài.
- Thiết kế thao tác ghi có tính idempotent.
- Dùng khóa hoặc unique constraint nếu hai invocation có thể cùng cập nhật một tài nguyên.
- Tránh tạo side effect không thể lặp an toàn.

Nếu invocation cũ vẫn tiếp tục sau khi Scheduler giải phóng timeout, một invocation mới có thể bắt đầu ở worker khác. Task cần chịu được tình huống đó.

### 4.3. Timeout và retry

Task thất bại hoặc bị timeout có thể được Scheduler thử lại theo trạng thái và cadence. Không giả định retry luôn diễn ra ngay lập tức hoặc cùng một worker.

Task function nên:

- Ghi log lỗi có task ID và correlation ID.
- Ném lỗi khi công việc chưa hoàn tất để trạng thái lỗi được ghi nhận.
- Không đánh dấu thành công nếu mới xử lý được một phần.
- Dùng checkpoint để tiếp tục từ vị trí an toàn nếu tác vụ dài.
- Tránh nhân đôi dữ liệu hoặc thông báo khi chạy lại.

Không catch lỗi rồi chỉ log và return nếu hệ thống cần nhận biết invocation đã thất bại. Nếu lỗi đã được xử lý và task thực sự hoàn tất theo chính sách, hãy ghi nhận rõ kết quả đó.

## 5. Cấu hình initialDelay

initialDelay là thời gian một worker chờ trước lần invocation đầu tiên sau khi worker khởi động.

Ví dụ:

~~~yaml
schedule:
  frequency:
    minutes: 30
  timeout:
    minutes: 8
  initialDelay:
    seconds: 45
  scope: global
~~~

Initial delay hữu ích khi backend vừa khởi động và cần thời gian để:

- Thiết lập kết nối database.
- Khởi tạo cache hoặc client.
- Hoàn tất quá trình warm-up.
- Phân tán các batch job nặng để tránh tất cả cùng bắt đầu.
- Đợi các dependency nội bộ sẵn sàng.

### 5.1. Initial delay là per-worker

Đây là điểm cần hiểu đúng: initialDelay áp dụng cho từng worker, không phải khoảng tạm dừng toàn cục của cả cluster.

Giả sử Backstage có ba backend replica:

- Worker A đã chạy ổn định từ trước.
- Worker B vừa deploy và đang trong initial delay.
- Worker C cũng vừa deploy và đang trong initial delay.

Nếu task dùng scope global, worker A vẫn có thể thực hiện task trong lúc B và C đang chờ. Initial delay không ngăn các worker khác tiếp tục xử lý.

Nếu cần tạm dừng toàn bộ task trong thời gian bảo trì, hãy dùng cơ chế disable/maintenance riêng hoặc thay đổi lịch có kiểm soát. Không dùng initialDelay như một global pause switch.

### 5.2. Khi nào không cần initialDelay?

Nếu task nhẹ, không phụ thuộc vào warm-up và không tạo tải đáng kể khi backend khởi động, có thể bỏ qua initialDelay. Khi không khai báo, lần chạy đầu sẽ diễn ra sớm nhất theo cadence.

Không đặt initialDelay quá dài chỉ để che giấu lỗi khởi tạo dependency. Nếu API hoặc database chưa sẵn sàng, hãy xử lý retry và readiness đúng cách.

## 6. Chọn scope: global hay local

scope quyết định phạm vi concurrency control giữa các worker.

| Scope | Hành vi |
| --- | --- |
| **global** (mặc định) | Scheduler phối hợp giữa các backend host để chỉ một worker chạy task tại một thời điểm theo cadence. |
| **local** | Mỗi backend host chạy task theo cadence riêng. Không có phối hợp khóa giữa các host. |

### 6.1. scope global

Khi scope là global hoặc không khai báo scope:

- Scheduler cố gắng bảo đảm chỉ một worker host thực hiện task tại một thời điểm.
- Tăng số replica backend không làm tăng số lần chạy task theo cadence.
- Worker được chọn có thể thay đổi giữa các lần chạy.
- Phù hợp với tác vụ truy cập tài nguyên dùng chung.

Ví dụ:

- Đồng bộ Catalog từ GitHub.
- Import User/Group từ HR.
- Rebuild Search index.
- Tạo báo cáo tổng hợp cho toàn tổ chức.
- Dọn dữ liệu dùng chung trong database.

~~~ts
await scheduler.scheduleTask({
  id: 'refresh-software-catalog',
  frequency: { minutes: 30 },
  timeout: { minutes: 10 },
  scope: 'global',
  fn: async () => {
    await refreshCatalogFromSources();
  },
});
~~~

### 6.2. scope local

Khi scope là local:

- Mỗi backend host thực hiện task theo cadence của riêng nó.
- Không có concurrency control giữa các host.
- Scheduler tránh các invocation chồng lấn trong cùng worker.
- Khi có nhiều replica, tổng số invocation có thể tăng theo số host.

Ví dụ, với ba backend replica và frequency 10 phút, task local có thể chạy trên cả ba host trong mỗi chu kỳ. Nếu task ghi cùng một bản ghi dùng chung, có thể phát sinh cập nhật lặp hoặc xung đột.

Local phù hợp với công việc thực sự thuộc về từng instance, ví dụ:

- Làm mới cache trong bộ nhớ của từng host.
- Kiểm tra trạng thái local process.
- Dọn temporary file chỉ tồn tại trên ổ đĩa của host đó.
- Công việc cần chạy riêng trên mỗi worker.

~~~ts
await scheduler.scheduleTask({
  id: 'refresh-local-cache',
  frequency: { minutes: 5 },
  timeout: { minutes: 2 },
  scope: 'local',
  fn: async () => {
    await refreshThisWorkerCache();
  },
});
~~~

### 6.3. So sánh global và local

| Tiêu chí | global | local |
| --- | --- | --- |
| Phối hợp giữa host | Có | Không |
| Số worker chạy theo cadence | Một worker tại một thời điểm | Mỗi host |
| Chống overlap giữa host | Có | Không |
| Chống overlap trong cùng host | Có | Có |
| Tác vụ cập nhật tài nguyên dùng chung | Phù hợp | Cần idempotency/locking riêng |
| Cache chỉ thuộc một host | Thường không cần | Phù hợp |
| Tác động khi scale replica | Không tăng số lần chạy tổng thể theo cadence | Số lần chạy tăng theo số host |

### 6.4. Không nhầm task scope với service scope

Backstage còn có khái niệm scope của backend service:

- Plugin-scoped service: mỗi plugin có instance service riêng.
- Root-scoped service: service instance được chia sẻ ở cấp backend.

Đây là phạm vi dependency injection. Nó khác với task scope:

- Scheduler task scope là global/local và quyết định cách phối hợp worker.
- Backend service scope là plugin/root và quyết định service instance được tạo, chia sẻ như thế nào.

Ví dụ, coreServices.scheduler là service mà plugin phụ thuộc vào; task được đăng ký qua service đó vẫn có thể dùng scope global hoặc local.

## 7. Lưu cấu hình lịch trong app-config.yaml

Plugin thường đọc schedule từ app-config để mỗi môi trường có thể dùng cadence khác nhau.

Ví dụ cấu hình plugin đồng bộ tổ chức:

~~~yaml
orgSync:
  schedule:
    frequency:
      minutes: 30
    timeout:
      minutes: 8
    initialDelay:
      seconds: 45
    scope: global
~~~

Production có thể đồng bộ mỗi 30 phút, còn staging chạy mỗi 60 phút:

~~~yaml
orgSync:
  schedule:
    frequency:
      minutes: 30
    timeout:
      minutes: 8
    initialDelay:
      seconds: 45
    scope: global
~~~

~~~yaml
# app-config.staging.yaml
orgSync:
  schedule:
    frequency:
      hours: 1
    timeout:
      minutes: 8
    initialDelay:
      seconds: 60
    scope: global
~~~

Các file cấu hình được merge theo thứ tự tải của Backstage. Kiểm tra lệnh start/deployment đang nạp app-config.yaml và app-config.staging.yaml như dự định.

### 7.1. Đọc schedule bằng config parser

Backstage cung cấp readSchedulerServiceTaskScheduleDefinitionFromConfig để chuyển Config object thành schedule definition.

~~~ts
import {
  readSchedulerServiceTaskScheduleDefinitionFromConfig,
} from '@backstage/backend-plugin-api';

const schedule = readSchedulerServiceTaskScheduleDefinitionFromConfig(
  config.getConfig('orgSync.schedule'),
);
~~~

Dùng parser của Backstage để xử lý các kiểu duration, cron và scope theo contract của Scheduler Service. Tránh tự parse duration string bằng logic riêng.

### 7.2. Đặt giá trị mặc định

Có thể cho phép operator bỏ qua schedule và dùng default:

~~~ts
import {
  readSchedulerServiceTaskScheduleDefinitionFromConfig,
} from '@backstage/backend-plugin-api';

const DEFAULT_SCHEDULE = {
  frequency: { minutes: 30 },
  timeout: { minutes: 8 },
  initialDelay: { seconds: 45 },
  scope: 'global' as const,
};

const schedule = config.has('orgSync.schedule')
  ? readSchedulerServiceTaskScheduleDefinitionFromConfig(
      config.getConfig('orgSync.schedule'),
    )
  : DEFAULT_SCHEDULE;
~~~

Giữ default gần với đặc điểm của nguồn dữ liệu. Một job đồng bộ repository lớn có thể cần timeout dài hơn một job dọn cache.

### 7.3. Khai báo config schema

Package plugin có thể khai báo config.d.ts để mô tả các key mà plugin hỗ trợ. Schema giúp operator biết:

- frequency là duration, cron hay manual.
- timeout có bắt buộc không.
- initialDelay có thể bỏ qua không.
- scope chỉ nhận global hoặc local.
- Config nào thuộc plugin nào.

Sau khi thêm config schema, chạy lệnh sau trong Backstage workspace để tạo tài liệu cấu hình của ứng dụng:

~~~bash
yarn backstage-cli config:docs
~~~

Kiểm tra output để chắc chắn key mới được phát hiện và không trùng với config của plugin khác.

## 8. Đăng ký task bằng SchedulerService

Backend system mới cung cấp Scheduler Service qua coreServices.scheduler.

Ví dụ plugin đăng ký task:

~~~ts
import {
  coreServices,
  createBackendPlugin,
  readSchedulerServiceTaskScheduleDefinitionFromConfig,
} from '@backstage/backend-plugin-api';

export const orgSyncPlugin = createBackendPlugin({
  pluginId: 'org-sync',
  register(env) {
    env.registerInit({
      deps: {
        config: coreServices.rootConfig,
        logger: coreServices.logger,
        scheduler: coreServices.scheduler,
      },
      async init({ config, logger, scheduler }) {
        const schedule = config.has('orgSync.schedule')
          ? readSchedulerServiceTaskScheduleDefinitionFromConfig(
              config.getConfig('orgSync.schedule'),
            )
          : {
              frequency: { minutes: 30 },
              timeout: { minutes: 8 },
              initialDelay: { seconds: 45 },
              scope: 'global' as const,
            };

        await scheduler.scheduleTask({
          ...schedule,
          id: 'refresh-directory',
          fn: async signal => {
            logger.info('Starting organization directory refresh');
            await refreshDirectory({ signal });
            logger.info('Organization directory refresh completed');
          },
        });
      },
    });
  },
});
~~~

Task ID phải duy nhất trong phạm vi plugin. Nếu một plugin có nhiều tác vụ, hãy đặt ID mô tả rõ mục đích, ví dụ refresh-directory, cleanup-expired-records hoặc rebuild-report.

### 8.1. Truyền AbortSignal vào công việc

Scheduler task function có thể nhận AbortSignal. Khi signal được kích hoạt, task nên dừng công việc càng sớm càng tốt.

Ví dụ với fetch:

~~~ts
async function refreshDirectory(options: {
  signal: AbortSignal;
}) {
  const response = await fetch(
    'https://directory.example.internal/api/users',
    { signal: options.signal },
  );

  if (!response.ok) {
    throw new Error(
      'Directory API returned HTTP ' + response.status,
    );
  }

  const users = await response.json();
  await saveUsers(users);
}
~~~

Signal hỗ trợ task phản hồi yêu cầu cancellation hoặc quá trình dừng worker. Ngoài ra, vẫn nên đặt timeout ở HTTP client, database query và các dependency bên ngoài. Đừng phụ thuộc duy nhất vào timeout của Scheduler để dừng mọi thao tác.

### 8.2. Khi nào dùng createScheduledTaskRunner?

Một số plugin không trực tiếp đăng ký task function. Plugin tạo SchedulerServiceTaskRunner rồi truyền runner cho component bên trong.

Ví dụ:

~~~ts
const taskRunner = scheduler.createScheduledTaskRunner(schedule);

await taskRunner.run({
  id: 'refresh-directory',
  fn: async () => {
    await refreshDirectory();
  },
});
~~~

createScheduledTaskRunner tạo một recurring runner đang ở trạng thái dormant. Component bên trong gọi run để gắn task ID và function thực thi.

Mẫu này phù hợp với:

- Catalog Entity Provider.
- Search Collator.
- Thành phần nhận schedule từ module bên ngoài.
- Provider có nhiều instance, mỗi instance cần lịch riêng.

Nếu plugin có một task đơn giản, scheduler.scheduleTask thường dễ đọc hơn vì nó nhận cả schedule và function trong cùng một lời gọi.

## 9. Scheduler và database persistence

Scheduler không chỉ là timer chạy trong RAM. Để phối hợp task trên nhiều backend host, Scheduler Service cần lưu và điều phối trạng thái task.

Backend Scheduler Service tạo các bảng có prefix backstage_backend_tasks__ trong logical database của hệ thống. Các bảng này thuộc hạ tầng scheduler; không tự ý chỉnh sửa trực tiếp schema hoặc xóa record bằng SQL nếu chưa hiểu tác động.

### 9.1. Dùng database bền vững trong production

Nếu không cấu hình backend.database, Backstage có thể dùng SQLite in-memory cho từng plugin. Dữ liệu trong database này mất khi service restart.

Điều đó phù hợp với local development nhưng không phải lựa chọn cho môi trường production nhiều replica cần chia sẻ trạng thái task.

Trong production:

- Cấu hình database bền vững cho backend.
- Các backend replica cần truy cập cùng hệ thống database phù hợp với kiến trúc triển khai.
- Kiểm tra kết nối và quyền tạo/đọc/cập nhật bảng scheduler.
- Theo dõi database latency và connection pool.
- Backup theo chính sách database chung.
- Không sửa bảng scheduler trực tiếp để thay đổi frequency hoặc scope; dùng app-config và Scheduler API.

### 9.2. Scheduler state khác business state

Scheduler quản lý trạng thái chạy và lịch của task. Nó không tự động lưu mọi dữ liệu nghiệp vụ mà task xử lý.

Ví dụ task đồng bộ 500.000 record có thể cần lưu:

- Cursor hoặc page đang xử lý.
- Timestamp lần đồng bộ thành công.
- ID event cuối cùng đã xử lý.
- Checkpoint theo batch.
- Idempotency key.
- Kết quả hoặc lỗi của từng batch.

Các thông tin đó thuộc database hoặc storage của plugin. Nếu task restart giữa chừng, plugin có thể tiếp tục từ checkpoint mà không xử lý lại toàn bộ dữ liệu.

### 9.3. Không lưu dữ liệu lớn vào scheduler settings

Schedule settings chỉ mô tả cách chạy, chẳng hạn cadence, initial delay và timeout. Không đưa payload lớn, danh sách hàng nghìn ID hoặc thông tin nhạy cảm vào schedule config.

Hãy lưu payload/checkpoint trong database của plugin hoặc hệ thống nguồn. Schedule giữ vai trò điều khiển thời gian thực thi.

## 10. Trigger và cancel task

Scheduler Service cung cấp API để xem và điều khiển task đã đăng ký.

### 10.1. Xem danh sách task

REST endpoint:

~~~http
GET /api/<pluginId>/.backstage/scheduler/v1/tasks
~~~

Ví dụ với Catalog:

~~~http
GET /api/catalog/.backstage/scheduler/v1/tasks
~~~

Response có thể chứa:

| Field | Ý nghĩa |
| --- | --- |
| taskId | ID của task trong plugin |
| pluginId | Plugin đăng ký task |
| scope | global hoặc local |
| settings | Cadence, initial delay, timeout và version của settings |
| taskState | Trạng thái task, lần chạy trước và thời điểm chạy tiếp theo |
| workerState | Trạng thái worker đang quản lý task |

Các trạng thái thường gặp:

- taskState.status: idle hoặc running.
- workerState.status: initial-wait, running hoặc idle.
- lastRunError: lỗi của lần chạy trước nếu có.
- lastRunEndedAt: thời điểm lần chạy trước kết thúc.
- startsAt: thời điểm task dự kiến chạy tiếp khi đang idle.
- timesOutAt: thời điểm invocation hiện tại được coi là timeout.

### 10.2. Trigger task ngay lập tức

Có thể gọi SchedulerService.triggerTask:

~~~ts
await scheduler.triggerTask('refresh-directory');
~~~

Hoặc dùng REST endpoint:

~~~http
POST /api/<pluginId>/.backstage/scheduler/v1/tasks/<taskId>/trigger
~~~

Ví dụ:

~~~http
POST /api/org-sync/.backstage/scheduler/v1/tasks/refresh-directory/trigger
~~~

Scheduler sẽ đưa task vào hàng đợi chạy sớm thay vì chờ cadence tiếp theo. Worker có thể mất một khoảng ngắn để nhận task. Nếu task không tồn tại, endpoint trả 404; nếu task đang chạy, endpoint có thể trả 409 Conflict.

### 10.3. Cancel task đang chạy

SchedulerService có phương thức cancelTask:

~~~ts
await scheduler.cancelTask('refresh-directory');
~~~

REST endpoint:

~~~http
POST /api/<pluginId>/.backstage/scheduler/v1/tasks/<taskId>/cancel
~~~

Task cần tôn trọng AbortSignal để dừng công việc. Hãy đảm bảo các request, loop và bước xử lý dài có thể phản hồi cancellation.

Cancel chỉ áp dụng với task đang chạy. Nếu task không tồn tại hoặc không ở trạng thái running, Scheduler có thể trả NotFoundError hoặc ConflictError.

### 10.4. Bảo vệ Scheduler REST API

REST API có thể kích hoạt hoặc hủy công việc backend. Không mở endpoint này cho người dùng không có quyền vận hành.

- Dùng xác thực backend phù hợp.
- Giới hạn quyền trigger/cancel theo vai trò vận hành.
- Không đặt endpoint trigger trong giao diện công khai nếu chưa có permission policy.
- Ghi audit log cho các thao tác manual trigger/cancel.
- Không truyền secret hoặc payload nhạy cảm trong URL.

## 11. Kiểm thử lịch tác vụ

Backstage cung cấp mockServices.scheduler từ package @backstage/backend-test-utils.

Mock scheduler thường chạy task ngay khi được đăng ký, trừ task dùng manual trigger hoặc có initialDelay. Vì vậy, test cần xác định rõ hành vi mong muốn.

### 11.1. Trigger task trong test

~~~ts
import {
  mockServices,
  startTestBackend,
} from '@backstage/backend-test-utils';

describe('scheduled organization sync', () => {
  it('runs when manually triggered', async () => {
    const scheduler = mockServices.scheduler();

    const { server } = await startTestBackend({
      features: [scheduler.factory()],
    });

    await scheduler.triggerTask('refresh-directory');

    // Kiểm tra dữ liệu hoặc trạng thái được cập nhật.
    // Ví dụ: gọi API test hoặc kiểm tra repository mock.
  });
});
~~~

Đây là khung minh họa. Trong test thực tế, cần đăng ký plugin chứa task vào test backend và inject scheduler mock vào plugin.

### 11.2. Các trường hợp cần test

| Trường hợp | Kết quả mong đợi |
| --- | --- |
| Task được đăng ký | Task xuất hiện trong danh sách scheduler |
| Frequency là duration | Task có cadence đúng |
| Frequency là cron | Task được parse và lên lịch theo expression |
| Manual trigger | Task không tự chạy theo cadence |
| Initial delay | Worker chờ trước invocation đầu |
| Scope global | Test xác minh một invocation theo coordinator |
| Scope local | Test xác minh hành vi per-worker nếu test môi trường nhiều instance |
| Task hoàn tất | taskState chuyển về idle |
| Task ném lỗi | lastRunError được ghi nhận |
| Task vượt timeout | Scheduler cho phép invocation mới theo timeout policy |
| Task bị cancel | Task phản hồi AbortSignal và dừng an toàn |
| Task restart | Checkpoint giúp xử lý tiếp mà không nhân đôi side effect |

### 11.3. Tránh dùng sleep trong unit test

Không nên đợi 30 phút hoặc dùng setTimeout dài để kiểm thử cadence. Dùng mock scheduler và triggerTask để kiểm soát thời điểm chạy.

Với integration test cần kiểm tra cron parser hoặc distributed locking, tách thành test riêng có môi trường và database phù hợp.

## 12. Chọn lịch theo loại công việc

Bảng dưới đây là điểm bắt đầu để thảo luận, không phải mặc định áp dụng cho mọi hệ thống:

| Tác vụ | Frequency gợi ý | Timeout gợi ý | Scope gợi ý |
| --- | --- | --- | --- |
| Đồng bộ HR User/Group | 30–60 phút | 5–10 phút | global |
| GitHub repository discovery | 30–60 phút | 5–15 phút | global |
| Catalog ingestion lớn | 15–60 phút | Theo thời gian xử lý thực tế | global |
| Search index rebuild | 1–6 giờ | 15–45 phút | global |
| Báo cáo chi phí hàng ngày | Cron mỗi ngày | 10–30 phút | global |
| Dọn cache trong bộ nhớ | 5–15 phút | 1–3 phút | local |
| Kiểm tra temporary file của host | 10–30 phút | 1–5 phút | local |
| Migration hoặc rebuild thủ công | manual | Theo khối lượng | global |

### 12.1. Tính tần suất theo freshness

Nếu dữ liệu nguồn thay đổi mỗi giờ và developer cần thấy cập nhật trong vòng 30 phút, frequency 15–20 phút có thể là điểm bắt đầu. Nhưng cần tính cả thời gian xử lý, độ trễ API và thời điểm task thực sự được worker nhận.

Đừng đặt frequency quá ngắn nếu nguồn có rate limit hoặc task tiêu thụ nhiều tài nguyên.

### 12.2. Tránh đồng loạt chạy task nặng

Nếu có nhiều plugin đều chạy mỗi 00 phút, chúng có thể tạo đỉnh tải database và API nguồn.

Dùng initialDelay để giãn lần chạy đầu, chọn cron khác phút hoặc phân bố frequency khác nhau. Theo dõi tải tổng thể của backend thay vì chỉ tối ưu một plugin.

### 12.3. Khi task cần lâu hơn frequency

Nếu một task cần 25 phút để hoàn tất nhưng frequency là 10 phút, Scheduler không tạo một invocation mới chồng lên invocation hiện tại khi lần chạy trước vẫn còn trong thời hạn. Lần chạy tiếp theo sẽ bị trễ. Nếu timeout là 15 phút, task có thể bị giải phóng sau 15 phút và invocation mới có thể được worker khác nhận.

Hãy xem xét tăng timeout, giảm khối lượng mỗi batch, chia task thành các bước hoặc dùng queue/incremental processing nếu công việc quá dài.

## 13. Các lỗi thiết kế thường gặp

### 13.1. Dùng scope local cho dữ liệu dùng chung

Khi có bốn replica, một task local có thể chạy bốn lần theo cadence. Nếu task gửi thông báo, tạo invoice hoặc cập nhật dữ liệu chung, người dùng có thể nhận kết quả trùng.

Dùng global cho công việc chung hoặc bổ sung idempotency key/locking nghiệp vụ nếu có lý do bắt buộc phải chạy per-host.

### 13.2. Đặt timeout thấp hơn thời gian bình thường

Task liên tục timeout có thể được giải phóng và retry khi invocation cũ chưa dừng hoàn toàn. Điều này tăng tải và có thể tạo side effect lặp.

Đo thời gian thực tế và chọn timeout có khoảng dự phòng.

### 13.3. Dùng initialDelay như global pause

Initial delay chỉ áp dụng cho worker đang khởi động. Các worker khác có thể vẫn chạy task.

Dùng maintenance flag hoặc cơ chế quản trị task nếu cần tạm dừng toàn bộ hệ thống.

### 13.4. Bỏ qua lỗi rồi trả success

Nếu task catch lỗi và return bình thường, scheduler có thể xem invocation đã hoàn tất dù dữ liệu chưa được đồng bộ.

Chỉ bắt lỗi khi có thể xử lý hoàn chỉnh. Nếu cần retry, hãy để lỗi được ghi nhận hoặc triển khai retry có giới hạn với trạng thái rõ ràng.

### 13.5. Task không idempotent

Một task có thể chạy lại sau timeout, restart hoặc manual trigger. Nếu mỗi lần chạy đều tạo một bản ghi mới mà không kiểm tra ID nghiệp vụ, dữ liệu sẽ bị trùng.

Dùng stable ID, upsert, unique constraint, event ID hoặc idempotency key để cùng một công việc có thể được chạy lại an toàn.

### 13.6. Dựa vào in-memory state

Biến trong RAM mất khi worker restart và không được chia sẻ giữa các replica. Không lưu cursor, checkpoint hoặc trạng thái nghiệp vụ quan trọng chỉ trong biến toàn cục.

Dùng database hoặc storage bền vững của plugin nếu cần tiếp tục công việc sau restart.

## 14. Monitoring và troubleshooting

### 14.1. Chỉ số cần theo dõi

- Task duration và p95/p99 runtime.
- Last successful run.
- LastRunError và số lần thất bại liên tiếp.
- Số task đang running hoặc idle.
- Thời điểm task dự kiến chạy tiếp.
- Số lần timeout/cancel.
- Database latency và lỗi kết nối.
- API rate limit của nguồn dữ liệu.
- Độ trễ giữa thời điểm dữ liệu nguồn thay đổi và thời điểm Backstage cập nhật.

Một task có frequency 10 phút nhưng lần chạy thành công cuối cùng từ 5 giờ trước là tín hiệu vận hành cần điều tra.

### 14.2. Bảng troubleshooting

| Triệu chứng | Nguyên nhân thường gặp | Cách xử lý |
| --- | --- | --- |
| Task không chạy | Plugin chưa đăng ký task hoặc module chưa được load | Kiểm tra backend startup log và task list |
| Task chạy ngay khi khởi động | Không khai báo initialDelay | Thêm initialDelay nếu cần giãn tải |
| Task chạy nhiều lần trên nhiều host | scope local | Đổi sang global nếu tác vụ dùng chung |
| Task chạy chậm hơn frequency | Runtime dài hoặc timeout chưa hết | Đo duration, tăng timeout hoặc chia batch |
| Task bị timeout liên tục | Timeout thấp hoặc dependency chậm | Đo API/DB latency và đặt timeout hợp lý |
| Task chạy lặp side effect | Task không idempotent hoặc scope local | Thêm idempotency/unique key hoặc dùng global |
| Task không chạy sau khi restart | Database state/connection lỗi hoặc config không được nạp | Kiểm tra backend.database và scheduler logs |
| Manual trigger trả 404 | Task ID sai hoặc plugin chưa đăng ký task | Kiểm tra task list và plugin ID |
| Manual trigger trả 409 | Task đang chạy | Chờ hoàn tất hoặc kiểm tra trạng thái trước khi trigger |
| Cancel không dừng ngay | Worker chưa nhận cancel hoặc function bỏ qua signal | Xử lý AbortSignal trong task |
| Task state không nhất quán | Database coordination có vấn đề hoặc invocation treo | Kiểm tra DB, timeout và worker liveness |
| Task không chạy theo cron dự kiến | Cron expression hoặc timezone sai | Kiểm tra expression và môi trường runtime |
| Task bị mất checkpoint | Chỉ lưu tiến độ trong memory | Lưu checkpoint trong database của plugin |
| Tất cả task nặng chạy cùng lúc | Cadence trùng nhau | Phân tán cron/frequency và initialDelay |

### 14.3. Kiểm tra trạng thái bằng REST API

Bắt đầu với endpoint task list:

~~~http
GET /api/catalog/.backstage/scheduler/v1/tasks
~~~

Tìm task ID, plugin ID, scope, settings, taskState và workerState. Kiểm tra lastRunError, startsAt và timesOutAt để xác định task đang chờ, đang chạy hay đã thất bại.

Nếu task cần chạy thử, dùng trigger endpoint sau khi xác nhận task chưa chạy. Không trigger liên tục vì endpoint có thể trả Conflict khi invocation đang hoạt động.

### 14.4. Kiểm tra database

Nếu nhiều task cùng gặp lỗi điều phối:

- Xác minh database backend đang truy cập được.
- Kiểm tra connection pool và timeout.
- Kiểm tra quyền tạo/đọc/cập nhật bảng scheduler.
- Kiểm tra các backend replica có dùng cùng database logic hay không.
- Kiểm tra database failover và network latency.
- Không sửa trực tiếp bảng scheduler để ép trạng thái task.

Nếu đang dùng SQLite in-memory, task state có thể mất sau restart và không phù hợp với cụm backend nhiều replica cần phối hợp bền vững.

## 15. Bài tập thực hành cho DEVOPS_BACKSTAGE

Platform Engineering cần đồng bộ danh sách User/Group từ HR Directory mỗi 30 phút. Tác vụ chạy trong ba backend replica và cập nhật dữ liệu Catalog dùng chung.

Hãy cấu hình và kiểm thử task:

1. Tạo backend plugin hoặc module có dependency coreServices.scheduler.
2. Đăng ký task ID refresh-directory.
3. Đọc schedule từ orgSync.schedule trong app-config.yaml.
4. Cấu hình frequency 30 phút, timeout 8 phút và initialDelay 45 giây.
5. Đặt scope global để chỉ một worker thực hiện mỗi chu kỳ.
6. Truyền AbortSignal vào HTTP request của HR Directory.
7. Lưu checkpoint nếu API phải đọc nhiều trang.
8. Dùng upsert hoặc stable ID để task có thể chạy lại an toàn.
9. Dùng mockServices.scheduler để trigger task trong test.
10. Xác minh task xuất hiện trong GET /api/org-sync/.backstage/scheduler/v1/tasks.
11. Trigger thủ công một lần và kiểm tra kết quả.
12. Thử API trả 500 và xác minh lỗi được ghi nhận.
13. Thử timeout và kiểm tra task không tạo dữ liệu trùng khi chạy lại.
14. Đổi scope thành local trong môi trường test nhiều replica và quan sát số invocation.
15. Khôi phục scope global và xác minh chỉ một worker chạy theo cadence.
16. Kiểm tra database bền vững và trạng thái task sau khi restart backend.

**Gợi ý đối chiếu:**

- frequency là cadence best-effort, không phải thời gian thực.
- timeout giải phóng invocation sau giới hạn, không thay thế timeout của API/database.
- initialDelay áp dụng riêng cho worker.
- global phối hợp giữa các host; local chạy trên từng host.
- scope mặc định là global.
- Task ID duy nhất trong phạm vi plugin.
- Scheduler REST API dùng để xem, trigger và cancel task.
- Task phải tôn trọng AbortSignal và idempotency.
- Checkpoint nghiệp vụ thuộc database của plugin, không nằm trong schedule settings.
- Production nhiều replica cần database bền vững và dùng chung theo kiến trúc triển khai.

## 16. Checklist production

- [ ] Task có mục đích và owner rõ ràng.
- [ ] Task ID duy nhất trong plugin.
- [ ] Frequency phù hợp với freshness và tải nguồn.
- [ ] Cron expression được kiểm tra với timezone triển khai.
- [ ] Timeout cao hơn runtime bình thường và có khoảng dự phòng.
- [ ] Timeout của HTTP/database được cấu hình riêng.
- [ ] Task có thể dừng khi nhận AbortSignal.
- [ ] Task idempotent hoặc có cơ chế chống side effect trùng.
- [ ] InitialDelay dùng để giãn tải theo từng worker.
- [ ] Scope global/local được chọn theo tài nguyên task truy cập.
- [ ] Không nhầm task scope với backend service scope.
- [ ] Schedule được đọc qua parser của Backstage.
- [ ] Config schema được khai báo và tài liệu hóa.
- [ ] Database production bền vững và phù hợp với số replica.
- [ ] Checkpoint và business state được lưu trong plugin storage.
- [ ] Manual trigger/cancel được giới hạn quyền.
- [ ] Có test bằng mockServices.scheduler.
- [ ] Có monitoring lastRunError, duration và last successful run.
- [ ] Có alert khi task thất bại liên tiếp hoặc stale.
- [ ] Có kế hoạch xử lý khi nguồn dữ liệu hoặc database ngừng hoạt động.

## 17. Ghi nhớ

- Scheduler Service điều phối task nền cho backend plugin.
- frequency hỗ trợ duration, cron và manual trigger.
- frequency là best-effort; task chạy lâu có thể làm lần tiếp theo bị trễ.
- timeout xác định khi invocation được coi là timeout và được phép retry.
- Timeout không thay thế timeout riêng của API hoặc database.
- initialDelay là độ trễ per-worker, không phải global pause.
- scope global phối hợp task giữa các backend host và là mặc định.
- scope local chạy task trên mỗi host, không phối hợp khóa giữa các host.
- Task ID duy nhất trong phạm vi plugin.
- scheduleTask phù hợp với task trực tiếp; createScheduledTaskRunner phù hợp khi truyền lịch vào provider/collator.
- Scheduler lưu trạng thái điều phối; plugin phải tự lưu checkpoint và dữ liệu nghiệp vụ.
- Dùng database bền vững khi chạy production nhiều replica.
- Dùng mockServices.scheduler, REST API và monitoring để kiểm thử, vận hành.
- Task cần idempotent, xử lý lỗi và phản hồi cancellation.

## Tài liệu tham khảo

1. [Backstage — Scheduler Service](https://backstage.io/docs/backend-system/core-services/scheduler/) — scheduleTask, REST API, task state, trigger, cancel và testing.
2. [Backstage — SchedulerServiceTaskScheduleDefinition API](https://backstage.io/api/stable/interfaces/_backstage_backend-plugin-api.index.SchedulerServiceTaskScheduleDefinition.html) — frequency, timeout, initialDelay và scope.
3. [Backstage — SchedulerService API](https://backstage.io/api/stable/interfaces/_backstage_backend-plugin-api.index.SchedulerService.html) — scheduleTask, createScheduledTaskRunner, triggerTask và cancelTask.
4. [Backstage — SchedulerServiceTaskInvocationDefinition API](https://backstage.io/api/next/interfaces/_backstage_backend-plugin-api.index.SchedulerServiceTaskInvocationDefinition.html) — task ID, function và AbortSignal.
5. [Backstage — SchedulerServiceTaskFunction API](https://backstage.io/api/next/types/_backstage_backend-plugin-api.index.SchedulerServiceTaskFunction.html) — xử lý AbortSignal trong task function.
6. [Backstage — Backend Services](https://backstage.io/docs/backend-system/architecture/services/) — coreServices, service dependency injection và plugin/root service scope.
7. [Backstage — Building Backend Plugins and Modules](https://backstage.io/docs/backend-system/building-plugins-and-modules/) — đăng ký Scheduler Service trong backend plugin và module.
8. [Backstage — Database Service](https://backstage.io/docs/backend-system/core-services/database/) — database persistence, in-memory SQLite và cấu hình connection pool.
9. [Backstage — Writing Configuration Files](https://backstage.io/docs/conf/writing/) — app-config, environment overrides và config merge.
10. [Backstage — Integrating Search into a Plugin](https://backstage.io/docs/plugins/integrating-search-into-plugins/) — dùng createScheduledTaskRunner để lên lịch Search collator.
11. [Backstage — Custom Entity Providers](https://backstage.io/docs/features/software-catalog/external-integrations/entity-providers/) — dùng scheduler cho Catalog Entity Provider.
12. [Backstage — Getting Started with Search](https://backstage.io/docs/features/search/getting-started/) — ví dụ frequency, timeout và initialDelay cho Search indexing.
