# Phối hợp lịch tác vụ khi backend có nhiều replica

## Mục tiêu bài học

Sau bài học này, bạn có thể:

- Giải thích vì sao mỗi backend replica không nên tự chạy một bản sao của cùng một tác vụ dùng chung.
- Phân biệt Scheduler Service của Backstage với cron trong từng process và Kubernetes CronJob.
- Chọn `scope: global` hoặc `scope: local` theo phạm vi công việc.
- Cấu hình task ID, frequency, initialDelay và timeout phù hợp khi scale backend.
- Hiểu cách các replica phối hợp thông qua tài nguyên dùng chung, đặc biệt là database.
- Thiết kế tác vụ idempotent để xử lý retry, timeout, crash và deploy rolling.
- Theo dõi, trigger, cancel và kiểm thử scheduled task.
- Áp dụng các nguyên tắc này cho Catalog sync, Search indexing và Runbooks plugin của DEVOPS_BACKSTAGE.

## 1. Vấn đề khi backend chạy nhiều replica

Khi DEVOPS_BACKSTAGE chỉ có một backend process, một đoạn code chạy định kỳ có thể hoạt động như mong đợi. Ví dụ, plugin Runbooks tải index tài liệu mỗi 15 phút; plugin Catalog đồng bộ entity; Search rebuild index; một tác vụ khác gửi thông báo hoặc dọn dữ liệu cũ.

Khi triển khai backend với nhiều replica sau load balancer, mỗi replica đều chạy cùng code. Nếu mỗi process tự dùng `setInterval` hoặc một cron timer cục bộ, cùng một tác vụ có thể chạy đồng thời trên tất cả replica.

Giả sử triển khai ba replica:

```mermaid
flowchart TD
    LB[Load balancer] --> A[Backend replica 1]
    LB --> B[Backend replica 2]
    LB --> C[Backend replica 3]
    A --> T1[Local timer: sync runbooks]
    B --> T2[Local timer: sync runbooks]
    C --> T3[Local timer: sync runbooks]
    T1 --> R[Shared repository / Catalog API]
    T2 --> R
    T3 --> R
```

Nếu mỗi replica chạy một lần mỗi 15 phút, hệ thống có thể tạo ba lượt đồng bộ thay vì một. Hậu quả tùy loại công việc:

- Gọi API GitHub/GitLab nhiều lần, tiêu tốn rate limit.
- Cùng ghi vào database hoặc search index, gây tranh chấp và tải tăng.
- Gửi cùng một email hoặc notification nhiều lần.
- Cùng tạo resource hoặc trigger deployment, dẫn đến side effect trùng lặp.
- Các lượt xử lý cạnh tranh có thể ghi đè kết quả mới bằng kết quả cũ.

Tăng số replica nhằm tăng khả năng phục vụ request và chịu lỗi. Nó không có nghĩa mọi batch job phải tăng số lần chạy theo replica count.

## 2. Scheduler Service phối hợp công việc như thế nào?

Backstage cung cấp Scheduler Service cho các tác vụ chạy theo lịch và cần phối hợp giữa nhiều instance của backend plugin. Scheduler được scope theo plugin và hỗ trợ điều phối việc thực thi giữa các worker.

Trong một triển khai ngang, các replica Backstage chia sẻ database bên ngoài. Backend plugins dùng database chung để chia sẻ trạng thái và phối hợp công việc. Scheduler dùng cơ chế điều phối của nền tảng để chọn worker thực hiện task theo scope đã cấu hình.

```mermaid
flowchart TD
    A[Backend replica 1] --> S[Scheduler Service]
    B[Backend replica 2] --> S
    C[Backend replica 3] --> S
    S <--> DB[(Shared database)]
    S --> W[Worker được chọn trên một replica]
    W --> JOB[Task function]
    JOB --> EXT[Shared resource / external API]
```

Sơ đồ biểu diễn ý tưởng phối hợp. Mỗi replica có scheduler worker riêng, nhưng task global được điều phối để chỉ một worker thực hiện tại một thời điểm trong điều kiện hoạt động bình thường. Worker có thể thay đổi giữa các lần chạy; không có yêu cầu một pod cố định luôn giữ vai trò leader.

### 2.1. Điều kiện hạ tầng khi scale ngang

Với mô hình nhiều replica giống nhau, cần bảo đảm:

- Tất cả replica kết nối tới cùng database bên ngoài hoặc database cluster dùng chung.
- Database có độ sẵn sàng và connection capacity phù hợp với số replica.
- Các replica chạy cùng cấu hình scheduler và cùng phiên bản ứng dụng trong giới hạn của quy trình rolling deployment.
- Mọi replica có quyền truy cập cùng nguồn dữ liệu, secret và dịch vụ mà task cần.
- Cache/search service bên ngoài được dùng chung nếu plugin cần trạng thái nhất quán.

Không dùng SQLite hoặc database file riêng trong từng container cho một triển khai cần phối hợp task giữa nhiều replica. Mỗi replica sẽ có state riêng và không thể phối hợp qua cùng một database.

### 2.2. Scheduler không phải leader election cho cả ứng dụng

Scheduler điều phối từng task theo ID và scope. Nó không bầu một leader duy nhất cho toàn bộ Backstage deployment để mọi plugin phải chạy trên node đó.

Với task global, worker có thể là replica 1 ở lần chạy này và replica 3 ở lần tiếp theo. Với task local, mỗi replica có thể chạy một lượt riêng. Vì vậy, hãy chọn scope cho từng công việc thay vì xây dựng giả định về một pod leader cố định.

## 3. Chọn scope: global hay local

Trường `scope` điều khiển phạm vi concurrency control/locking của một task.

| Scope | Cách chạy | Phù hợp với |
| --- | --- | --- |
| `global` | Scheduler cố gắng bảo đảm chỉ một worker trên toàn cluster chạy task tại một thời điểm theo cadence. Đây là mặc định. | Đồng bộ Catalog, refresh Runbooks vào database chung, gọi API ngoài có side effect, dọn dữ liệu dùng chung. Search indexing chỉ dùng global khi index được chia sẻ giữa các replica. |
| `local` | Mỗi worker chạy task theo cadence của riêng nó; không phối hợp giữa các host, nhưng tránh overlap trong cùng worker. | Làm mới cache trong bộ nhớ của từng replica, kiểm tra trạng thái cục bộ hoặc công việc cần thực hiện riêng trên từng node. |

### 3.1. Dùng global cho công việc dùng chung

Ví dụ Runbooks plugin đọc repository và ghi kết quả vào một bảng chung. Nếu cả ba replica cùng đồng bộ, chúng sẽ tải và ghi lặp cùng dữ liệu. Đặt scope global để chỉ một worker thực hiện một lượt:

```ts
await scheduler.scheduleTask({
  id: 'sync-runbook-index',
  frequency: { minutes: 15 },
  timeout: { minutes: 5 },
  initialDelay: { seconds: 30 },
  scope: 'global',
  fn: async () => {
    await syncRunbookIndex();
  },
});
```

Mặc dù global là mặc định, khai báo tường minh giúp reviewer hiểu rằng công việc được thiết kế để chạy một lần trên toàn deployment.

### 3.2. Dùng local khi mỗi replica cần làm việc riêng

Ví dụ mỗi replica duy trì cache trong bộ nhớ riêng và cần làm mới cache đó. Nếu chỉ một replica chạy task global, hai replica còn lại có thể không cập nhật cache local của chúng. Khi đó, scope local là phù hợp:

```ts
await scheduler.scheduleTask({
  id: 'refresh-local-service-cache',
  frequency: { minutes: 5 },
  timeout: { minutes: 1 },
  scope: 'local',
  fn: async () => {
    await refreshThisReplicaCache();
  },
});
```

Task ID vẫn phải ổn định và duy nhất trong plugin. Cần hiểu rằng với ba replica, task local có thể tạo ba lượt gọi tới nguồn dữ liệu trong mỗi chu kỳ.

### 3.3. Không chọn scope theo số replica

Không có quy tắc kiểu “ít replica thì local, nhiều replica thì global”. Scope phụ thuộc ý nghĩa của công việc:

- Một lần trên tài nguyên dùng chung: global.
- Một lần trên mỗi process/host vì state nằm trong bộ nhớ riêng: local.
- Nếu task xử lý queue mà nhiều worker phải chia nhau từng item, hãy dùng queue/consumer pattern có cơ chế claim message; không dùng một task global duy nhất để giả lập hệ thống worker phân tán.

## 4. Đăng ký scheduled task trong backend plugin

### 4.1. Inject Scheduler Service

Trong New Backend System, khai báo core service trong dependency của plugin:

```ts
import {
  coreServices,
  createBackendPlugin,
} from '@backstage/backend-plugin-api';

export const runbooksPlugin = createBackendPlugin({
  pluginId: 'runbooks',
  register(env) {
    env.registerInit({
      deps: {
        scheduler: coreServices.scheduler,
        logger: coreServices.logger,
      },
      async init({ scheduler, logger }) {
        logger.info('Runbooks scheduler initialized');
      },
    });
  },
});
```

Scheduler Service được cung cấp bởi backend framework. Không tạo một timer riêng trong mỗi request handler hoặc tự mở kết nối database để triển khai distributed lock khi Scheduler Service đã đáp ứng yêu cầu.

### 4.2. scheduleTask: đăng ký và thực thi trong một lời gọi

Phương thức `scheduleTask` nhận schedule definition, task ID và hàm `fn`:

```ts
await scheduler.scheduleTask({
  id: 'sync-runbook-index',
  frequency: { minutes: 15 },
  timeout: { minutes: 5 },
  initialDelay: { seconds: 30 },
  scope: 'global',
  fn: async () => {
    await syncRunbookIndex();
  },
});
```

Task ID phải duy nhất trong phạm vi plugin. Mọi replica của cùng plugin cần đăng ký cùng một ID và schedule tương thích để scheduler nhận diện cùng một công việc.

### 4.3. createScheduledTaskRunner: tách lịch khỏi phần thực thi

Khi một API khác nhận schedule runner, dùng `createScheduledTaskRunner` để tạo runner rồi truyền cho thành phần đó. Ví dụ Search IndexBuilder nhận runner cho mỗi collator:

```ts
const runbooksSchedule = scheduler.createScheduledTaskRunner({
  frequency: { minutes: 15 },
  timeout: { minutes: 5 },
  initialDelay: { seconds: 30 },
  scope: 'global',
});

indexBuilder.addCollator({
  schedule: runbooksSchedule,
  factory: runbooksCollatorFactory,
});
```

Runner được tạo ở trạng thái dormant và được thành phần nhận nó khởi chạy khi cần. Cách này tách việc định nghĩa lịch ở lớp ngoài khỏi logic thực thi của lớp trong.

### 4.4. Các thành phần của schedule definition

| Thuộc tính | Ý nghĩa | Lưu ý |
| --- | --- | --- |
| `id` | Định danh task trong plugin. | Ổn định và duy nhất trong plugin. |
| `frequency` | Khoảng chạy hoặc cron expression. | Scheduler cố gắng tuân thủ cadence; đây là best effort. |
| `timeout` | Thời gian tối đa cho một invocation trước khi được xem là timed out và có thể được worker khác nhận. | Phải lớn hơn thời gian chạy bình thường có biên an toàn. |
| `initialDelay` | Độ trễ trước lần chạy đầu trên từng worker. | Không phải cơ chế pause toàn cluster. |
| `scope` | Phạm vi điều phối concurrency. | Global hoặc local. |
| `fn` | Hàm thực hiện task. | Có thể nhận AbortSignal để dừng công việc khi bị cancel/shutdown. |

### 4.5. Các kiểu frequency

Scheduler hỗ trợ:

- Duration như `{ minutes: 15 }` hoặc `{ hours: 1 }`.
- Cron expression qua `{ cron: '0 */15 * * * *' }`.
- Chạy thủ công qua `{ trigger: 'manual' }`.

Cron expression có thể có trường giây tùy định dạng được hỗ trợ. Không giả định scheduler là bộ định thời chính xác đến từng giây; tải database, thời gian task và trạng thái worker có thể làm invocation trễ.

## 5. Timeout, cadence và xử lý khi worker gặp sự cố

### 5.1. Frequency là best effort

Frequency biểu thị tần suất mong muốn, không phải cam kết thời điểm thực thi chính xác. Nếu một task chạy lâu hơn frequency và timeout chưa bị vượt, invocation tiếp theo có thể bị trì hoãn tới khi lượt trước kết thúc.

Ví dụ task có frequency 5 phút nhưng thực tế chạy 8 phút. Scheduler không cần tạo một lượt chạy chồng lên lượt trước chỉ vì mốc 5 phút đã đến. Task sẽ tiếp tục theo cadence khi lượt hiện tại hoàn tất và worker có thể nhận lượt kế tiếp.

Vì vậy:

- Đo thời gian chạy thực tế trước khi chọn frequency.
- Chọn timeout đủ lớn cho các lần chạy bình thường, kể cả lúc nguồn chậm.
- Không đặt frequency thấp hơn nhiều so với thời gian chạy mà không có lý do.
- Nếu task cần xử lý khối lượng lớn, chia batch và checkpoint thay vì kéo dài một invocation vô hạn.

### 5.2. Timeout không phải rollback

Timeout xác định thời gian tối đa mà một invocation được phép giữ trạng thái chạy trước khi scheduler xem nó là timed out và giải phóng để một worker khác có thể nhận task. Nó không thể hoàn tác email đã gửi, API call đã hoàn tất hoặc transaction đã commit.

Nếu worker cũ bị treo hoặc mất kết nối nhưng một request bên ngoài vẫn đang xử lý, lượt mới có thể lặp lại một phần công việc. Không xây dựng logic dựa trên giả định rằng task global luôn có đúng một lần thực thi trong mọi tình huống.

### 5.3. Hỗ trợ AbortSignal

Hàm task có thể nhận AbortSignal. Khi scheduler hủy task hoặc backend shutdown, task nên dừng công việc và trả về càng sớm càng tốt:

```ts
await scheduler.scheduleTask({
  id: 'sync-runbook-index',
  frequency: { minutes: 15 },
  timeout: { minutes: 5 },
  scope: 'global',
  fn: async signal => {
    await syncRunbookIndex({ signal });
  },
});
```

Truyền signal xuống HTTP request, stream hoặc vòng lặp xử lý:

```ts
async function syncRunbookIndex(options: { signal: AbortSignal }) {
  const response = await fetch(
    'https://github.com/acme/platform-runbooks/archive/refs/heads/main.zip',
    { signal: options.signal },
  );

  if (!response.ok) {
    throw new Error('Unable to download runbook repository');
  }

  await processRunbookArchive(response, options.signal);
}
```

Nếu một thư viện không hỗ trợ AbortSignal, cần đặt timeout riêng hoặc kiểm tra signal giữa các bước. Việc scheduler phát tín hiệu không tự động dừng một hàm đồng bộ hoặc một thư viện bỏ qua signal.

### 5.4. initialDelay là theo từng worker

initialDelay hữu ích để mỗi replica có thời gian ổn định sau khi khởi động trước khi bắt đầu các batch job nặng. Tuy nhiên, đây là độ trễ của từng worker.

Ví dụ replica 1 vừa deploy và đang chờ initialDelay, trong khi replica 2 đã chạy lâu và vẫn có thể nhận task global. Vì vậy, initialDelay không phải nút pause task trên toàn cluster trong lúc rollout.

Nếu cần tạm dừng một công việc toàn hệ thống, dùng cơ chế vận hành có chủ đích như tắt task qua cấu hình feature flag được tất cả replica đọc giống nhau, hoặc dừng task theo API scheduler và xác minh trạng thái. Không dựa vào initialDelay để làm việc đó.

## 6. Thiết kế task an toàn khi chạy lại

Scheduler phối hợp worker, nhưng plugin vẫn phải xử lý được trường hợp task chạy lại. Đây là yêu cầu quan trọng khi có timeout, crash, deploy hoặc lỗi kết nối.

### 6.1. Idempotency

Một thao tác idempotent có thể được thực hiện nhiều lần mà kết quả cuối vẫn như nhau. Ví dụ:

- Dùng upsert theo ID ổn định thay vì insert một bản ghi mới mỗi lần.
- Đặt unique constraint cho khóa nghiệp vụ.
- Lưu checkpoint để biết đã xử lý tới cursor nào.
- Gửi idempotency key khi API ngoài hỗ trợ.
- Chỉ cập nhật state khi version nguồn mới hơn version đang lưu.

Ví dụ đồng bộ runbook dùng upsert:

```ts
for (const runbook of runbooks) {
  await database('runbooks')
    .insert({
      source_id: runbook.id,
      title: runbook.title,
      source_revision: runbook.revision,
    })
    .onConflict('source_id')
    .merge({
      title: runbook.title,
      source_revision: runbook.revision,
    });
}
```

Ví dụ minh họa nguyên tắc; API database cụ thể phụ thuộc database client của plugin. Cột source_id cần có unique constraint để nhiều lần đồng bộ không tạo duplicate row.

### 6.2. Side effect bên ngoài

Với thao tác như gửi email, tạo incident hoặc trigger deployment, upsert trong database không đủ để ngăn lặp side effect. Có thể:

- Tạo idempotency key ổn định từ business operation ID.
- Ghi một outbox record với unique key trong cùng transaction với state thay đổi.
- Một worker riêng gửi outbox record và đánh dấu delivered sau khi provider xác nhận.
- Nếu provider hỗ trợ idempotency key, truyền cùng key cho mọi lần retry của cùng thao tác.

Không tạo key ngẫu nhiên mới cho mỗi lần retry, vì như vậy provider sẽ xem mỗi request là một thao tác khác.

### 6.3. Checkpoint và batch

Với tác vụ xử lý nhiều entity hoặc file:

1. Chia dữ liệu thành batch có giới hạn.
2. Xử lý batch.
3. Commit kết quả và checkpoint sau khi batch hoàn tất.
4. Khi chạy lại, bắt đầu từ checkpoint đã commit.
5. Dùng khóa ổn định để xử lý an toàn nếu một batch bị lặp.

Không giữ một database transaction mở trong suốt thời gian gọi nhiều API mạng. Thay vào đó, dùng transaction ngắn cho mỗi batch và ghi lại trạng thái tiến độ.

### 6.4. Chọn timeout có cơ sở

Đo p50/p95/p99 runtime trong điều kiện tải thực tế. Chọn timeout lớn hơn thời gian chạy bình thường ở percentile cao, có thêm biên cho biến động của API và database. Nếu timeout quá ngắn, worker khác có thể nhận task trong khi thao tác cũ chưa dừng; nếu quá dài, failover sau khi worker chết sẽ chậm.

Timeout không thay thế timeout của HTTP client hoặc database query. Đặt giới hạn cho từng I/O để task có thể kết thúc trước scheduler timeout.

## 7. Triển khai nhiều replica trên Kubernetes

### 7.1. Chia sẻ database giữa các replica

Một Deployment có thể tăng replica count:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: backstage-backend
spec:
  replicas: 3
  selector:
    matchLabels:
      app: backstage-backend
  template:
    metadata:
      labels:
        app: backstage-backend
    spec:
      containers:
        - name: backend
          image: registry.acme.example.com/backstage:stable
          env:
            - name: POSTGRES_HOST
              valueFrom:
                secretKeyRef:
                  name: backstage-database
                  key: host
```

Manifest chỉ minh họa số replica và cách lấy cấu hình database từ Secret; phần container config còn lại phụ thuộc cách build/deploy Backstage của tổ chức. Cả ba replica phải dùng cùng database endpoint và logical database.

### 7.2. Không chạy cron timer thủ công trong mỗi pod

Nếu mỗi pod tự khởi tạo cron timer riêng, tăng replica count từ 2 lên 5 sẽ tăng số lượt chạy theo hệ số tương ứng. Với task dùng chung, dùng Scheduler Service scope global.

Kubernetes CronJob vẫn có thể phù hợp nếu công việc là một workload độc lập với Backstage, cần container riêng, tài nguyên riêng hoặc lịch vận hành do Kubernetes quản lý. Trong trường hợp đó, cấu hình concurrency policy và idempotency ở workload; không đồng thời đăng ký cùng một công việc trong Backstage Scheduler.

### 7.3. Rolling deployment

Trong rolling deployment, replica cũ và mới có thể cùng tồn tại một khoảng thời gian. Để scheduler phối hợp ổn định:

- Giữ task ID không đổi giữa các phiên bản nếu đây là cùng một công việc.
- Giữ schedule và ý nghĩa task tương thích trong thời gian rollout.
- Không để phiên bản cũ và mới hiểu cùng một task ID theo hai cách không tương thích.
- Khi thay đổi schema dữ liệu, dùng migration tương thích ngược/tiến trong giai đoạn chuyển tiếp.
- Bảo đảm task có thể tiếp tục hoặc chạy lại sau khi một pod bị terminate.

Nếu cần thay đổi lớn contract của task, lên kế hoạch chuyển tiếp rõ ràng: có thể tạo task ID mới, dừng task cũ sau khi đã xác minh không còn worker thực thi, rồi mới xóa logic cũ.

### 7.4. Khi tách backend thành nhiều deployment

Một kiến trúc nâng cao có thể chạy Catalog, Scaffolder và các plugin khác trên những backend service riêng. Khi đó, routing ingress và internal traffic phải chọn đúng backend theo plugin ID; Discovery Service cần được cấu hình phù hợp. Đây là mô hình tách backend, khác với việc chạy nhiều replica giống hệt nhau phía sau một load balancer.

Không cấu hình nhiều deployment độc lập cùng đăng ký cùng task ID và cùng truy cập một logical scheduler namespace nếu chúng không được thiết kế để cùng tham gia một cluster. Hãy xác định rõ deployment nào sở hữu plugin/task đó.

### 7.5. Lưu ý riêng với Backstage Search và Lunr in-memory

Không phải mọi search engine đều chia sẻ index giữa các backend replica. Lunr mặc định giữ index trong bộ nhớ của từng process. Nếu có ba Search backend replica, mỗi replica có thể phục vụ query từ index riêng của nó.

Trong trường hợp đó, dùng một task global để chỉ rebuild index trên một replica có thể khiến hai replica còn lại giữ index cũ hoặc chưa có dữ liệu mới. Tài liệu Backstage Search khuyến nghị dùng non-distributed SchedulerServiceTaskRunner cho Lunr khi có nhiều Search backend node, hoặc cấu hình một search storage không phân tán như SQLite theo mô hình triển khai phù hợp.

Nếu Search dùng một engine/index được chia sẻ như Elasticsearch, OpenSearch hoặc storage dùng chung phù hợp, task rebuild có thể được điều phối global để tránh nhiều node cùng rebuild một index. Luôn xác định vị trí lưu index trước khi chọn scope:

| Search storage | Scheduler phù hợp |
| --- | --- |
| Lunr in-memory, mỗi process có index riêng | Mỗi node cần refresh index local; dùng non-distributed runner theo hướng dẫn Search. |
| Search index dùng chung giữa các replica | Global để tránh nhiều replica cùng rebuild index chung. |
| Search backend triển khai riêng, chỉ có một replica | Scheduler theo topology của Search backend đó. |

Đây là ví dụ cho thấy scope phụ thuộc cả nơi lưu state của plugin, không chỉ số replica của toàn Backstage.

## 8. Quan sát, trigger và cancel task

### 8.1. Liệt kê trạng thái task

Scheduler cung cấp REST API trên base URL của từng plugin:

```http
GET /api/runbooks/.backstage/scheduler/v1/tasks
```

Response gồm danh sách task được plugin đăng ký và trạng thái hiện tại. Các field thường dùng:

| Field | Ý nghĩa |
| --- | --- |
| `taskId` | ID duy nhất trong plugin. |
| `pluginId` | Plugin sở hữu task. |
| `scope` | `global` hoặc `local`. |
| `settings.cadence` | Frequency đã serialize, ví dụ ISO duration, cron hoặc manual. |
| `settings.timeoutAfterDuration` | Timeout đã cấu hình. |
| `taskState.status` | Trạng thái task, thường là running hoặc idle. |
| `taskState.startsAt` | Thời điểm dự kiến chạy tiếp khi task idle và có lịch. |
| `taskState.lastRunEndedAt` | Thời điểm lần chạy gần nhất kết thúc. |
| `taskState.lastRunError` | Lỗi của lần chạy gần nhất nếu có. |
| `workerState.status` | Trạng thái worker: initial-wait, running hoặc idle. |

Ví dụ response rút gọn:

```json
{
  "tasks": [
    {
      "taskId": "sync-runbook-index",
      "pluginId": "runbooks",
      "scope": "global",
      "taskState": {
        "status": "idle",
        "startsAt": "2026-11-30T10:15:00.000Z",
        "lastRunEndedAt": "2026-11-30T10:00:02.000Z"
      },
      "workerState": {
        "status": "idle"
      }
    }
  ]
}
```

Response thực tế còn có settings và có thể có lastRunError. Không dùng giá trị minh họa này để kết luận task đang chạy trên replica cụ thể nào; endpoint cung cấp trạng thái task/worker của scheduler, không phải danh sách pod sở hữu task.

Nếu gọi SchedulerService.getScheduledTasks trong code, kết quả chỉ gồm các task đã được khởi tạo trong scheduler instance hiện tại. Khi cần quan sát trạng thái của deployment nhiều replica, dùng endpoint Scheduler REST API và đối chiếu log của các backend node.

### 8.2. Trigger task thủ công

Muốn yêu cầu task chạy ngay, gửi POST:

```bash
curl -X POST \
  "https://backstage.acme.example.com/api/runbooks/.backstage/scheduler/v1/tasks/sync-runbook-index/trigger"
```

Phản hồi:

- `200 OK`: yêu cầu trigger thành công.
- `404 Not Found`: plugin không đăng ký task ID đó.
- `409 Conflict`: task đang chạy.

Worker có thể nhận yêu cầu sau một độ trễ ngắn khi phát hiện task đến hạn. Trigger thủ công không bỏ qua scope; task global vẫn được điều phối giữa các replica.

### 8.3. Cancel task đang chạy

Có thể cancel qua REST API:

```bash
curl -X POST \
  "https://backstage.acme.example.com/api/runbooks/.backstage/scheduler/v1/tasks/sync-runbook-index/cancel"
```

Hoặc dùng Scheduler Service:

```ts
await scheduler.cancelTask('sync-runbook-index');
```

Cancel không nhất thiết dừng hàm đồng bộ ngay tại thời điểm nhận request. Worker cần thời gian nhận tín hiệu; task implementation phải xử lý AbortSignal và dừng các thao tác có thể hủy. Nếu task không hỗ trợ signal, việc cancel có thể không dừng được I/O đang chạy.

Cancel trả `409 Conflict` nếu task không ở trạng thái running và `404 Not Found` nếu task ID không tồn tại.

### 8.4. Log và cảnh báo vận hành

Mỗi task nên ghi log có cấu trúc với:

- task ID và plugin ID.
- thời điểm bắt đầu/kết thúc và duration.
- số record đọc, tạo, cập nhật, bỏ qua và thất bại.
- cursor/checkpoint hoặc source revision nếu cần truy vết.
- error code và nguồn lỗi mà không để lộ secret.

Đặt cảnh báo khi task không hoàn tất trong nhiều chu kỳ, lastRunError liên tục xuất hiện, thời gian chạy tăng bất thường hoặc task bị timeout. Không chỉ theo dõi trạng thái pod; một backend replica healthy không đồng nghĩa batch task đã thành công.

## 9. Kiểm thử scheduler trong backend plugin

### 9.1. Dùng mockServices.scheduler

Package `@backstage/backend-test-utils` cung cấp `mockServices.scheduler`. Mock scheduler được dùng mặc định trong `startTestBackend` và có thể chạy ngay task đã đăng ký nếu task không dùng manual trigger hoặc initialDelay.

Ví dụ kiểm thử:

```ts
import {
  mockServices,
  startTestBackend,
} from '@backstage/backend-test-utils';

it('triggers the runbook synchronization task', async () => {
  const scheduler = mockServices.scheduler();

  await startTestBackend({
    features: [
      scheduler.factory(),
      runbooksPlugin,
    ],
  });

  await scheduler.triggerTask('sync-runbook-index');

  expect(runbookRepository.upsert).toHaveBeenCalled();
});
```

Ví dụ giả định test đã inject mock cho runbookRepository. Với task không nên tự chạy khi khởi tạo test, dùng manual frequency hoặc initialDelay rồi gọi triggerTask rõ ràng.

### 9.2. Kiểm thử các trường hợp phân tán

Test đơn vị với mock scheduler không mô phỏng đầy đủ database coordination giữa nhiều process. Cần bổ sung integration test hoặc staging test với các tình huống:

- Khởi chạy ít nhất hai backend replica dùng cùng database.
- Đăng ký cùng task ID với scope global và xác minh chỉ một invocation hoạt động tại một thời điểm.
- Đăng ký task local và xác minh mỗi replica có thể chạy lượt riêng.
- Dừng replica đang chạy task và quan sát worker khác tiếp tục ở lượt kế tiếp.
- Cố ý kéo dài task qua timeout và xác minh logic không tạo duplicate side effect.
- Trigger thủ công khi task đang chạy và kiểm tra phản hồi conflict.
- Rolling deploy trong khi task đang chạy.

Không nên chỉ dựa vào log của một pod để xác minh global coordination. Cần quan sát cả các replica và trạng thái shared database/scheduler API.

### 9.3. Kiểm tra task có idempotent không

Chạy cùng một task hai lần với cùng dữ liệu đầu vào. Kết quả mong đợi:

- Không tạo bản ghi trùng.
- Không gửi hai thông báo cho cùng business operation.
- Không ghi đè dữ liệu mới bằng dữ liệu cũ.
- Checkpoint không bị lùi.
- Lần chạy thứ hai có thể hoàn tất mà không làm hỏng state.

## 10. Troubleshooting

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| Mỗi replica đều chạy task | Task dùng scope local hoặc dùng setInterval/cron cục bộ. | Dùng Scheduler Service với scope global cho công việc dùng chung. |
| Task không chạy trên bất kỳ replica nào | Plugin chưa đăng ký task hoặc scheduler service chưa được inject. | Kiểm tra plugin init, coreServices.scheduler và log khởi động. |
| Task chạy nhiều lần sau deploy | Task ID hoặc cấu hình khác nhau giữa các phiên bản đang cùng chạy. | Giữ task ID ổn định và triển khai schedule tương thích trong rollout. |
| Task global không chạy đều theo frequency | Task trước chạy lâu, timeout chưa tới hoặc worker đang bận. | Đo runtime, tăng timeout hợp lý hoặc chia batch. |
| Task thường xuyên timeout | Timeout quá ngắn, API/database chậm hoặc batch quá lớn. | Đo p95/p99, đặt I/O timeout và chia batch. |
| Task bị lặp side effect sau crash | Logic không idempotent hoặc không có idempotency key. | Dùng upsert, unique key, outbox hoặc idempotency key của provider. |
| Task local không cập nhật cache trên tất cả pod | Scope global chỉ chọn một worker. | Chuyển sang local nếu cache thực sự nằm riêng trong từng replica. |
| Task global bị xử lý trên pod khác sau rollout | Worker được chọn thay đổi theo thời gian. | Thiết kế task độc lập với danh tính pod; không phụ thuộc local file/cache. |
| Không thấy task trong scheduler REST API | Plugin chưa đăng ký task hoặc đang truy vấn sai plugin base URL. | Gọi endpoint của đúng plugin và kiểm tra task ID. |
| Trigger trả 404 | Task ID chưa được đăng ký trong plugin. | Kiểm tra ID chính xác và plugin đã khởi tạo. |
| Trigger trả 409 | Task đang chạy. | Kiểm tra task state; không gửi trigger lặp liên tục. |
| Cancel gửi thành công nhưng tác vụ vẫn chạy | Task không xử lý AbortSignal hoặc thư viện I/O không hỗ trợ hủy. | Truyền signal xuống fetch/stream và kiểm tra signal giữa các bước. |
| Replica không phối hợp trạng thái | Mỗi replica dùng database riêng hoặc cấu hình database không đồng nhất. | Dùng cùng database bên ngoài và xác minh connection string/secret. |
| Database connection pool quá tải | Số replica tăng nhưng pool/DB capacity không tăng tương ứng. | Tính tổng connection của mọi replica và điều chỉnh pool/database. |
| Task cũ và mới ghi đè nhau | Rolling deploy thay đổi logic/schema không tương thích. | Dùng migration tương thích, giữ task contract ổn định và lập kế hoạch chuyển task ID. |
| initialDelay không ngăn task chạy trên cluster | initialDelay áp dụng riêng từng worker. | Dùng cơ chế pause/feature flag có hiệu lực toàn cluster nếu cần dừng toàn cục. |

## 11. Bài thực hành: đồng bộ Runbooks khi có ba backend replica

### Đề bài

DEVOPS_BACKSTAGE chạy ba backend replica. Plugin Runbooks đọc index từ Git repository mỗi 15 phút và ghi metadata vào database dùng chung. Hãy cấu hình một task global để tránh ba replica cùng đồng bộ, đồng thời bảo đảm task có thể chạy lại an toàn sau sự cố.

### Bước 1. Xác định phạm vi công việc

- Dữ liệu kết quả nằm trong database dùng chung.
- Mỗi chu kỳ chỉ cần một lượt đồng bộ.
- Task ID là sync-runbook-index.
- Dùng scope global.

### Bước 2. Đăng ký task

- Inject coreServices.scheduler.
- Gọi scheduleTask trong plugin init.
- Cấu hình frequency 15 phút.
- Đặt timeout 5 phút sau khi đã đo runtime.
- Đặt initialDelay ngắn để replica mới có thời gian ổn định.

### Bước 3. Làm cho task idempotent

- Dùng runbook source ID làm unique key.
- Upsert thay vì insert không kiểm soát.
- Lưu source revision hoặc ETag.
- Chỉ cập nhật checkpoint sau khi batch hoàn tất.
- Không gửi notification trùng khi task được chạy lại.

### Bước 4. Triển khai ba replica

- Dùng cùng image/version trong một rollout.
- Cấp cùng database endpoint qua secret.
- Đăng ký cùng task ID và schedule trên cả ba replica.
- Quan sát scheduler task state và log của cả ba pod.

### Bước 5. Kiểm tra failover

- Chờ một lượt đồng bộ bắt đầu.
- Dừng replica đang thực hiện task.
- Quan sát worker khác nhận task ở lượt phù hợp.
- Kiểm tra dữ liệu không bị trùng hoặc hỏng.
- Thực hiện trigger thủ công và kiểm tra conflict khi task đang chạy.

### Bước 6. So sánh scope local

Tạo một task thử nghiệm refresh cache trong bộ nhớ và đặt scope local. Quan sát mỗi replica thực hiện một lượt. Giải thích vì sao task cache này cần local trong khi task đồng bộ database cần global.

### Tiêu chí hoàn thành

- [ ] Ba replica dùng chung database.
- [ ] Task sync-runbook-index được đăng ký trên mỗi replica với cùng ID.
- [ ] Scope global được khai báo rõ ràng.
- [ ] Một lượt đồng bộ không tạo ba side effect trùng nhau.
- [ ] Timeout dựa trên runtime đo được.
- [ ] Task xử lý AbortSignal và I/O timeout.
- [ ] Dữ liệu có unique key/upsert hoặc cơ chế idempotency tương đương.
- [ ] Scheduler REST API hiển thị task state và lastRunError.
- [ ] Có thể trigger/cancel task và hiểu các phản hồi 200/404/409.
- [ ] Task local được dùng cho công việc thật sự cần chạy trên mỗi replica.

### Câu hỏi tự kiểm tra

**1. Vì sao setInterval trong mỗi backend replica gây vấn đề?**

Vì mỗi process tạo timer riêng, nên số lần chạy tăng theo số replica và có thể tạo side effect trùng lặp.

**2. Scope global có ý nghĩa gì?**

Scheduler cố gắng điều phối để chỉ một worker trên toàn cluster chạy task tại một thời điểm theo cadence. Đây là scope mặc định.

**3. Scope local phù hợp khi nào?**

Khi mỗi replica cần thực hiện công việc riêng, chẳng hạn làm mới cache chỉ tồn tại trong bộ nhớ của replica đó.

**4. Vì sao các replica phải chia sẻ database?**

Backend plugins phối hợp trạng thái và công việc thông qua tài nguyên bên ngoài dùng chung, đặc biệt là database. Database riêng cho từng pod làm mất khả năng phối hợp.

**5. initialDelay có pause task trên toàn cluster không?**

Không. Đây là delay theo từng worker; worker khác đã chạy lâu vẫn có thể nhận task global.

**6. Timeout có bảo đảm task cũ đã dừng không?**

Không thể giả định mọi I/O hoặc side effect đã dừng/rollback. Timeout giải phóng task để worker khác có thể nhận; task phải có I/O timeout, cancellation và idempotency.

**7. Vì sao global không đồng nghĩa exactly-once?**

Worker có thể chết sau khi side effect đã xảy ra nhưng trước khi ghi nhận hoàn tất. Lượt sau có thể lặp lại công việc; cần idempotency key, upsert hoặc outbox.

**8. Scheduler có cố định một pod làm leader không?**

Không. Worker có thể thay đổi giữa các lần chạy. Plugin không nên phụ thuộc vào danh tính một replica cụ thể.

**9. createScheduledTaskRunner khác scheduleTask thế nào?**

scheduleTask vừa đăng ký schedule vừa gắn hàm thực thi. createScheduledTaskRunner tạo runner dormant để truyền cho thành phần khác quản lý việc khởi chạy, như Search IndexBuilder.

**10. Có thể kiểm tra trạng thái scheduled task ở đâu?**

Qua GET /api/<pluginId>/.backstage/scheduler/v1/tasks hoặc SchedulerService.getScheduledTasks trong phạm vi scheduler instance.

## Tài liệu tham khảo

- [Backstage — Scheduler Service](https://backstage.io/docs/backend-system/core-services/scheduler/): đăng ký task, scope, trạng thái, trigger/cancel và testing.
- [Backstage — SchedulerServiceTaskScheduleDefinition](https://backstage.io/api/stable/interfaces/_backstage_backend-plugin-api.index.SchedulerServiceTaskScheduleDefinition.html): frequency, initialDelay, scope và timeout.
- [Backstage — SchedulerService API](https://backstage.io/api/stable/interfaces/_backstage_backend-plugin-api.index.SchedulerService.html): scheduleTask, createScheduledTaskRunner, triggerTask, cancelTask và getScheduledTasks.
- [Backstage — Scaling Deployments](https://backstage.io/docs/deployment/scaling/): triển khai nhiều replica, chia sẻ database và phối hợp backend plugins.
- [Backstage — Backend Services](https://backstage.io/docs/backend-system/architecture/services/): core services và dependency injection.
- [Backstage — Search Getting Started](https://backstage.io/docs/features/search/getting-started/): sử dụng SchedulerServiceTaskRunner với Search collators và lưu ý về Lunr in-memory khi có nhiều backend node.
- [Backstage — Scheduler Task Invocation Definition](https://backstage.io/api/stable/interfaces/_backstage_backend-plugin-api.index.SchedulerServiceTaskInvocationDefinition.html): task ID và AbortSignal.

## Kết luận

Khi Backstage chạy nhiều backend replica, Scheduler Service giúp phối hợp scheduled task thay vì để mỗi process tự tạo cron timer. Scope global phù hợp với công việc trên tài nguyên dùng chung; scope local phù hợp với công việc cần thực hiện trên từng replica. Mọi replica cần chia sẻ database và đăng ký task ID/schedule tương thích. Với Search, phải xét nơi lưu index: Lunr in-memory cần refresh riêng trên từng node, trong khi index dùng chung có thể được rebuild bằng task global. Vì timeout, crash và rolling deployment vẫn có thể khiến công việc được chạy lại, task cần idempotent, có checkpoint, I/O timeout và xử lý AbortSignal. Với DEVOPS_BACKSTAGE, cách thiết kế này giúp Catalog sync, Search indexing và Runbooks refresh phù hợp với topology triển khai.
