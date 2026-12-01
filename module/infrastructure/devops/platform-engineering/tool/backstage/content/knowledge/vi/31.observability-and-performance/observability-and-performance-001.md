# Thu thập log có cấu trúc theo plugin, request hoặc Scaffolder task

## 1. Mục tiêu và bối cảnh

DEVOPS_BACKSTAGE tập hợp Software Catalog, ownership, Software Templates, TechDocs và các tích hợp DevOps vào một developer portal. Một thao tác đơn giản như mở trang Component có thể đi qua frontend, backend plugin, Catalog API, database và provider bên ngoài. Một workflow tạo service có thể chạy nhiều Scaffolder action, gọi Git provider, đăng ký Catalog entity và tạo tài liệu.

Khi có lỗi, một dòng log như “request failed” thường không đủ để tìm nguyên nhân. Người vận hành cần biết plugin nào phát sinh log, request hoặc task nào liên quan, entity nào đang được xử lý, action nào thất bại, lỗi xảy ra ở bước nào và mất bao lâu.

**Structured logging** là cách ghi log dưới dạng các trường dữ liệu có tên và kiểu rõ ràng, thường được xuất thành JSON. Thay vì nhúng mọi thông tin vào một chuỗi văn bản, mỗi sự kiện có message ngắn cùng metadata như plugin, operation, requestId, taskId, entityRef, durationMs và outcome. Hệ thống log có thể lọc, nhóm, tìm kiếm và tạo cảnh báo dựa trên các trường đó.

Trong bài này, người học sẽ:

1. Hiểu Logger Service và Root Logger Service của Backstage backend system mới.
2. Inject logger theo plugin và tạo child logger có metadata.
3. Ghi log theo request, gắn request ID để nối các bước xử lý HTTP.
4. Ghi log trong custom Scaffolder action theo task ID và step ID.
5. Phân biệt backend process log, Scaffolder task event và audit event.
6. Cấu hình log level, metadata chung, JSON output và redaction.
7. Thiết kế trường log ổn định, bảo vệ secret và tránh dữ liệu nhạy cảm.
8. Đưa log vào hệ thống thu thập tập trung và kiểm tra chất lượng log.

## 2. Structured logging giải quyết vấn đề gì?

Giả sử developer chạy template tạo Component payment-service. Template hoàn tất bước render file, nhưng action publish repository trả lỗi. Nếu log chỉ là chuỗi:

~~~text
Failed to publish repository
~~~

người vận hành phải đoán plugin, task, template, step, entity và thời gian xảy ra lỗi. Một sự kiện có cấu trúc cung cấp thêm ngữ cảnh:

~~~json
{
  "timestamp": "2026-12-01T08:30:12.410Z",
  "level": "error",
  "service": "backstage",
  "plugin": "scaffolder",
  "component": "repository-publish",
  "message": "Repository publishing failed",
  "taskId": "task-7d91a",
  "stepId": "publish-repository",
  "actionId": "publish:github",
  "template": "create-java-service",
  "entityRef": "component:default/payment-service",
  "operation": "repository.publish",
  "outcome": "failure",
  "errorName": "IntegrationError",
  "errorCode": "PROVIDER_RATE_LIMITED"
}
~~~

Đây là JSON minh họa schema log đề xuất, không phải output cố định của Backstage. Tên trường và giá trị phải được thống nhất trong DEVOPS_BACKSTAGE.

### 2.1. Log dạng chuỗi và log có cấu trúc

| Tiêu chí | Log dạng chuỗi | Structured log |
| --- | --- | --- |
| Nội dung | Một câu văn tự do | Message cùng metadata có tên |
| Tìm kiếm | Phải parse chuỗi hoặc tìm từ khóa | Lọc trực tiếp theo field |
| Nhóm theo plugin | Dựa vào nội dung message | Dựa vào plugin |
| Nối request/task | Phải dò chuỗi ID trong message | Lọc theo requestId/taskId |
| Đo thời gian | Khó trích xuất ổn định | Có thể dùng durationMs |
| Tương thích pipeline | Cần parsing tùy biến | Dễ đưa vào log collector và SIEM |

Structured logging không yêu cầu message phải là một câu dài. Message mô tả sự kiện; metadata mô tả đối tượng, ngữ cảnh và kết quả.

### 2.2. Ba phạm vi cần phân biệt

| Phạm vi | Câu hỏi cần trả lời | Khóa thường dùng |
| --- | --- | --- |
| Plugin/process | Plugin nào đang thực hiện công việc gì? | plugin, component, operation |
| HTTP request | Những log nào thuộc cùng một request? | requestId, method, route |
| Scaffolder task | Task và step nào đang chạy hoặc thất bại? | taskId, stepId, actionId, template |

Một log có thể có nhiều phạm vi cùng lúc. Ví dụ log từ action trong plugin Scaffolder có plugin=scaffolder, taskId và stepId. Không cần tạo một logger toàn cục riêng cho từng request hoặc task; hãy tạo child logger từ logger được Backstage cung cấp.

## 3. Kiến trúc logging của Backstage backend

Backend system mới có hai core service liên quan trực tiếp:

- **Root Logger Service:** logger gốc được các root service sử dụng. Đây là nơi cấu hình output, metadata toàn cục, log level, override và redaction.
- **Logger Service:** logger theo plugin, được inject qua coreServices.logger. Logger này đã gắn plugin ID vào log record.

Default plugin logger được tạo từ root logger bằng cách thêm metadata plugin. Vì vậy, log từ plugin Catalog có thể được lọc theo plugin=catalog; log từ plugin Scaffolder có thể được lọc theo plugin=scaffolder.

~~~mermaid
flowchart TD
    ROOT["Root Logger Service"] --> META["Global metadata, level, format, redaction"]
    META --> CAT["Plugin logger: catalog"]
    META --> SCAF["Plugin logger: scaffolder"]
    META --> DEP["Plugin logger: deployment"]
    CAT --> CATC["Child logger: ingestion operation"]
    SCAF --> TASK["Child logger: taskId / stepId"]
    DEP --> REQ["Child logger: requestId / operation"]
    CATC --> OUT["JSON stdout"]
    TASK --> OUT
    REQ --> OUT
    OUT --> COL["Log collector / agent"]
    COL --> STORE["Central log store"]
    STORE --> SEARCH["Search, dashboard, alert"]
~~~

Logger Service mới cung cấp các method:

| Method | Mục đích |
| --- | --- |
| child(meta) | Tạo logger con với metadata bổ sung |
| debug(message, meta?) | Thông tin chi tiết phục vụ điều tra |
| info(message, meta?) | Sự kiện vận hành thông thường |
| warn(message, meta?) | Tình huống bất thường cần theo dõi |
| error(message, meta?) | Lỗi cần điều tra hoặc xử lý |

Logger Service nhận metadata dạng JsonObject hoặc Error theo API. Hãy truyền dữ liệu có cấu trúc ở tham số metadata; không nối object thành chuỗi.

## 4. Inject logger vào backend plugin

Trong backend system mới, khai báo coreServices.logger trong dependencies của plugin:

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
        logger: coreServices.logger,
      },
      async init({ logger }) {
        const log = logger.child({
          component: 'deployment-inventory',
        });

        log.info('Deployment inventory plugin initialized', {
          operation: 'plugin.initialize',
          outcome: 'success',
        });
      },
    });
  },
});
~~~

Ở ví dụ này:

- pluginId là deployment, nên logger đã có metadata plugin.
- component xác định phần chức năng phát log.
- operation mô tả hoạt động nghiệp vụ.
- outcome cho biết kết quả.

Không cần thêm plugin vào mọi lời gọi log vì Backstage đã gắn metadata plugin thông qua plugin-scoped logger.

### 4.1. Tạo child logger theo thành phần

Một plugin có thể có nhiều thành phần:

~~~ts
const catalogSyncLogger = logger.child({
  component: 'catalog-sync',
});

const deploymentLogger = logger.child({
  component: 'deployment-status',
});

catalogSyncLogger.info('Catalog synchronization started', {
  operation: 'catalog.sync',
});

deploymentLogger.info('Deployment status refresh started', {
  operation: 'deployment.refresh',
});
~~~

Child logger giúp các log có cùng metadata mà không phải lặp lại trong từng câu lệnh. Nên dùng component và operation ổn định; không tạo tên component động theo entity hoặc request.

### 4.2. Metadata tại từng sự kiện

Metadata truyền vào từng lần log phù hợp với dữ liệu chỉ xuất hiện tại thời điểm đó:

~~~ts
logger.info('Catalog entity processed', {
  entityRef: 'component:default/payment-service',
  entityKind: 'Component',
  durationMs: 42,
  outcome: 'success',
});
~~~

Không thêm entityRef vào logger cấp plugin nếu logger đó được tái sử dụng cho nhiều entity. Metadata ở child logger tồn tại trong toàn bộ vòng đời logger con; dữ liệu thay đổi theo từng request nên truyền tại sự kiện hoặc tạo child logger ngắn hạn.

## 5. Thiết kế schema log thống nhất

Một schema thống nhất giúp các plugin có thể được tìm kiếm theo cùng một cách. Không cần mọi log có đủ mọi trường; các trường không áp dụng có thể được bỏ qua.

### 5.1. Các trường nền tảng

| Field | Kiểu gợi ý | Ý nghĩa |
| --- | --- | --- |
| timestamp | ISO 8601 | Thời điểm sự kiện |
| level | string | debug, info, warn hoặc error |
| message | string | Mô tả ngắn gọn sự kiện |
| service | string | Tên service Backstage |
| plugin | string | Plugin phát log |
| component | string | Thành phần trong plugin |
| operation | string | Tên hoạt động nghiệp vụ |
| outcome | string | started, success, failure, skipped hoặc cancelled |
| durationMs | number | Thời gian thực hiện |
| requestId | string | ID nối các log của một HTTP request |
| taskId | string | ID của Scaffolder task |
| stepId | string | ID của step trong template |
| entityRef | string | Entity liên quan |
| errorName | string | Loại lỗi |
| errorCode | string | Mã lỗi ổn định |

Root Logger có thể thêm timestamp, service và plugin metadata theo cấu hình/implementation. Khi thiết kế schema, kiểm tra output thật trước để tránh tạo hai field cùng ý nghĩa.

### 5.2. Tên field ổn định

Nên chọn một cách đặt tên và sử dụng nhất quán:

- Dùng requestId ở tất cả plugin thay vì request_id, correlation hoặc req.
- Dùng taskId và stepId cho Scaffolder.
- Dùng entityRef cho Catalog entity reference.
- Dùng durationMs cho thời gian tính bằng millisecond.
- Dùng outcome cho kết quả của một operation.

Không dùng cùng một field cho hai ý nghĩa. Ví dụ status có thể chỉ HTTP status, task status hoặc deployment status; nên dùng httpStatusCode, taskStatus và deploymentStatus để tránh nhập nhằng.

### 5.3. Event name và message

Message nên mô tả sự kiện đã xảy ra:

~~~text
Catalog entity refresh started
Catalog entity refresh completed
Catalog entity refresh failed
Deployment provider request timed out
Scaffolder repository publish completed
~~~

Tránh các message không đủ ngữ cảnh như:

~~~text
Something went wrong
Done
Processing
Error
~~~

Không đưa toàn bộ dữ liệu động vào message. Hãy giữ message ngắn và đặt dữ liệu vào metadata để truy vấn được.

## 6. Thu thập log theo plugin

Log theo plugin giúp trả lời câu hỏi plugin nào gây lỗi hoặc phát sinh nhiều log bất thường. Plugin-scoped logger đã tự gắn plugin ID; developer bổ sung component và operation.

Ví dụ đồng bộ deployment inventory:

~~~ts
import type { LoggerService } from '@backstage/backend-plugin-api';

async function refreshDeploymentInventory(
  logger: LoggerService,
): Promise<void> {
  const log = logger.child({
    component: 'deployment-inventory',
  });
  const startedAt = Date.now();

  log.info('Deployment inventory refresh started', {
    operation: 'deployment.inventory.refresh',
    outcome: 'started',
  });

  try {
    const result = await synchronizeInventory();

    log.info('Deployment inventory refresh completed', {
      operation: 'deployment.inventory.refresh',
      outcome: 'success',
      entityCount: result.entityCount,
      updatedCount: result.updatedCount,
      skippedCount: result.skippedCount,
      durationMs: Date.now() - startedAt,
    });
  } catch (error) {
    log.error('Deployment inventory refresh failed', {
      operation: 'deployment.inventory.refresh',
      outcome: 'failure',
      durationMs: Date.now() - startedAt,
      errorName: error instanceof Error ? error.name : 'UnknownError',
    });
    throw error;
  }
}
~~~

Ví dụ này ghi một sự kiện bắt đầu, một sự kiện kết thúc hoặc thất bại. Nó không ghi một dòng cho từng entity; thay vào đó, log tổng kết số lượng đã xử lý.

### 6.1. Khi nào dùng debug, info, warn và error?

| Level | Ví dụ trong DEVOPS_BACKSTAGE |
| --- | --- |
| debug | Chi tiết pagination khi đọc Catalog hoặc request retry đang được thử |
| info | Bắt đầu/kết thúc một lần đồng bộ, task hoàn tất |
| warn | Provider chậm, dữ liệu thiếu metadata tùy chọn, retry sắp chạm giới hạn |
| error | Đồng bộ thất bại, database không ghi được, provider trả lỗi không thể phục hồi |

Không dùng error cho một kết quả nghiệp vụ hợp lệ như không tìm thấy entity tùy chọn. Không dùng info cho từng vòng lặp nhỏ trong tác vụ lớn vì log volume có thể tăng rất nhanh.

## 7. Thu thập log theo HTTP request

Một request thường đi qua middleware, route handler, service và provider adapter. Nếu mỗi thành phần ghi log mà không có khóa chung, việc nối các log trở nên khó khăn.

**Request ID** là khóa tương quan cho một request HTTP. Có thể sinh ID ở ranh giới backend, trả nó trong response header và thêm nó vào child logger của request.

Request ID không thay thế trace ID. Request ID thường đại diện một request tại một ứng dụng; trace ID có thể nối nhiều service và nhiều span trong một distributed trace.

### 7.1. Tạo request-scoped logger

Ví dụ route trong deployment backend plugin:

~~~ts
import { randomUUID } from 'node:crypto';
import express from 'express';
import type { LoggerService } from '@backstage/backend-plugin-api';

export function createRouter(options: {
  logger: LoggerService;
  getDeploymentStatus: (entityRef: string) => Promise<DeploymentStatus>;
}) {
  const router = express.Router();

  router.get('/entities/:entityRef/deployment', async (req, res, next) => {
    const requestId = randomUUID();
    const startedAt = Date.now();

    res.setHeader('x-request-id', requestId);

    const requestLogger = options.logger.child({
      component: 'deployment-status',
      requestId,
      operation: 'deployment.status.read',
      httpMethod: req.method,
      route: 'GET /entities/:entityRef/deployment',
    });

    const entityRef = req.params.entityRef;

    requestLogger.info('Deployment status request started', {
      entityRef,
      outcome: 'started',
    });

    try {
      const status = await options.getDeploymentStatus(entityRef);

      requestLogger.info('Deployment status request completed', {
        entityRef,
        deploymentStatus: status.status,
        durationMs: Date.now() - startedAt,
        outcome: 'success',
      });

      res.json({ requestId, status });
    } catch (error) {
      requestLogger.error('Deployment status request failed', {
        entityRef,
        durationMs: Date.now() - startedAt,
        outcome: 'failure',
        errorName: error instanceof Error ? error.name : 'UnknownError',
      });

      next(error);
    }
  });

  return router;
}
~~~

LoggerService là type của logger được inject từ coreServices.logger. DeploymentStatus là kiểu dữ liệu nghiệp vụ do plugin định nghĩa.

### 7.2. Vì sao dùng route template?

Trong log, route được ghi là:

~~~text
GET /entities/:entityRef/deployment
~~~

Không nên ghi raw URL đầy đủ làm field route vì URL có thể chứa query string, token sai cách hoặc dữ liệu do người dùng nhập. Dùng route template giúp nhóm các request cùng endpoint và giảm cardinality.

### 7.3. Request ID từ ingress/proxy

Nếu ingress hoặc API gateway đã tạo request ID, có thể giữ ID đó xuyên qua hệ thống khi nguồn được tin cậy. Cần:

- Chỉ tin header từ proxy đã cấu hình và kiểm soát.
- Kiểm tra độ dài và ký tự hợp lệ.
- Không chấp nhận chuỗi tùy ý có newline hoặc dữ liệu không giới hạn.
- Nếu không có ID hợp lệ, sinh ID mới tại backend.
- Trả ID qua response header để người dùng gửi lại khi báo lỗi.

Không dùng trực tiếp header do client không tin cậy gửi lên làm ID tương quan duy nhất mà không xác thực định dạng/nguồn.

### 7.4. Request logging và Root HTTP Router

Backstage Root HTTP Router có middleware logging request đến. Log này hữu ích để biết method, URL, status và request volume. Log nghiệp vụ trong plugin bổ sung thông tin như entityRef, operation và provider.

Không cần tự viết lại toàn bộ HTTP access logger chỉ để thêm một trường. Hãy dùng logger con trong route cho sự kiện nghiệp vụ, đồng thời cấu hình root logger để điều chỉnh mức log request theo plugin/service.

## 8. Thu thập log theo Scaffolder task

Scaffolder task có thể chạy lâu hơn một HTTP request và bao gồm nhiều step. Request tạo task kết thúc ngay sau khi task được xếp lịch; các action tiếp tục chạy ở worker. Vì vậy, request ID và task ID là hai định danh khác nhau.

Trong custom Scaffolder action, context có:

- ctx.logger: LoggerService để ghi log trong action.
- ctx.task.id: ID của task hiện tại.
- ctx.step.id và ctx.step.name: thông tin step nếu có.
- ctx.metadata.name: tên template theo context.
- ctx.user.ref: entity reference của user khởi tạo nếu có.

### 8.1. Tạo logger theo task và step

~~~ts
import { createTemplateAction } from '@backstage/plugin-scaffolder-node';

type ProvisionDeployment = (options: {
  entityRef: string;
  environment: string;
  signal?: AbortSignal;
}) => Promise<{ id: string }>;

export const createDeploymentProvisionAction = (options: {
  provisionDeployment: ProvisionDeployment;
}) =>
  createTemplateAction({
    id: 'acme:deployment:provision',
    description: 'Provision deployment resources for a component',
    schema: {
      input: {
        entityRef: z => z.string(),
        environment: z => z.string(),
      },
      output: {
        deploymentId: z => z.string(),
      },
    },
    async handler(ctx) {
      const taskLogger = ctx.logger.child({
        component: 'deployment-provision',
        taskId: ctx.task.id,
        stepId: ctx.step?.id ?? 'unknown',
        stepName: ctx.step?.name ?? 'unknown',
        actionId: 'acme:deployment:provision',
        templateName: ctx.metadata.name,
      });

      const startedAt = Date.now();
      const { entityRef, environment } = ctx.input;

      taskLogger.info('Deployment provisioning started', {
        entityRef,
        environment,
        outcome: 'started',
      });

      try {
        const deployment = await options.provisionDeployment({
          entityRef,
          environment,
          signal: ctx.signal,
        });

        taskLogger.info('Deployment provisioning completed', {
          entityRef,
          environment,
          deploymentId: deployment.id,
          durationMs: Date.now() - startedAt,
          outcome: 'success',
        });

        ctx.output('deploymentId', deployment.id);
      } catch (error) {
        taskLogger.error('Deployment provisioning failed', {
          entityRef,
          environment,
          durationMs: Date.now() - startedAt,
          outcome: 'failure',
          errorName: error instanceof Error ? error.name : 'UnknownError',
        });
        throw error;
      }
    },
  });
~~~

Schema dùng callback z do createTemplateAction cung cấp; không cần import một biến z riêng cho dạng khai báo này. Hàm provisionDeployment được truyền vào action để có thể thay bằng mock trong unit test.

Child logger kế thừa metadata task/step cho mọi log trong action. Điều này giúp tìm tất cả sự kiện thuộc một task, hoặc lọc một step cụ thể.

### 8.2. Ghi log theo tiến độ

Với action kéo dài, log các mốc có ý nghĩa:

1. Bắt đầu xử lý resource.
2. Đã xác thực input và quyền.
3. Đã gửi yêu cầu tới provider.
4. Provider trả kết quả.
5. Đã lưu output hoặc checkpoint.
6. Hoàn tất hoặc thất bại.

Không ghi log mỗi vài millisecond hoặc mỗi record nếu batch lớn. Dùng log theo batch và tổng kết:

~~~ts
taskLogger.info('Deployment batch processed', {
  batchNumber: 4,
  processedCount: 100,
  failedCount: 2,
  remainingCount: 300,
});
~~~

### 8.3. Retry và task recovery

Nếu Scaffolder task được retry hoặc khôi phục, log có thể xuất hiện nhiều lần cho cùng một task hoặc cùng step. Hãy ghi thêm attempt/checkpoint version nếu code của action có thông tin đó; không giả định taskId đồng nghĩa với một lần thực thi duy nhất.

Với action có side effect, dùng checkpoint/idempotency để tránh tạo resource trùng. Log nên phân biệt “đã yêu cầu tạo” với “provider xác nhận đã tạo”.

## 9. Phân biệt backend log, task event và audit event

Ba loại dữ liệu này phục vụ các mục tiêu khác nhau.

| Loại | Nơi lưu/đường đi | Mục đích |
| --- | --- | --- |
| Backend structured log | Logger Service, stdout JSON, log collector | Chẩn đoán, tìm kiếm và vận hành |
| Scaffolder task event | Task event store và API event stream | Hiển thị tiến độ/log cho người chạy template |
| Audit event | Auditor Service và audit backend | Ghi nhận hành động quan trọng, phục vụ kiểm tra và truy vết |

### 9.1. Backend structured log

Backend log thường có plugin, component, level, message và timestamp. Log được thu thập từ stdout của process, sau đó gửi đến hệ thống tập trung như Elasticsearch, Datadog, Splunk hoặc nền tảng log của Kubernetes.

### 9.2. Scaffolder task event

Scaffolder lưu task event để frontend hiển thị tiến độ. API gồm:

~~~http
GET /api/scaffolder/v2/tasks/{taskId}/events
GET /api/scaffolder/v2/tasks/{taskId}/eventstream
~~~

Events có thể chứa log, completion hoặc cancelled event. Frontend Scaffolder dùng Scaffolder API và hook useTaskEventStream(taskId) để theo dõi log task.

Trong custom action, dùng ctx.logger để ghi thông tin phục vụ quan sát action. Không dùng console.log hoặc tạo log stream riêng không được quản lý bởi Scaffolder.

### 9.3. Audit event

Scaffolder backend phát audit event cho thao tác như:

- Lấy parameter schema.
- Liệt kê action.
- Tạo, liệt kê, đọc task.
- Hủy hoặc retry task.
- Mở event stream hoặc lấy snapshot event.
- Chạy dry-run.
- Bắt đầu/kết thúc thực thi task thật.

Audit event dry-run có metadata isDryLog=true; event execute không phát sinh trong dry-run. Audit log không phải nơi ghi mọi bước debug của action.

### 9.4. Khi nào cần cả ba?

Khi developer tạo payment-service:

- Backend log cho biết request tạo task và provider API đã trả lỗi gì.
- Scaffolder task event cho developer thấy step publish repository thất bại.
- Audit event ghi nhận user đã tạo task từ template nào, khi nào và có retry/cancel hay không.

Không ghi secret vào bất kỳ luồng nào. Task event có thể được hiển thị cho người dùng có quyền đọc task; backend log thường có phạm vi truy cập rộng hơn trong tổ chức.

## 10. Cấu hình Root Logger Service

Root Logger Service cấu hình qua phần backend.logger trong app-config.yaml.

### 10.1. Cấu hình cơ bản

~~~yaml
backend:
  logger:
    level: info
    meta:
      environment: production
      serviceName: devops-backstage
      region: ap-southeast-1
    overrides:
      - matchers:
          plugin: catalog
        level: debug
      - matchers:
          service: rootHttpRouter
          type: incomingRequest
        level: warn
~~~

Ý nghĩa:

- level đặt mức log tối thiểu trên toàn backend.
- meta thêm metadata chung vào mọi log entry.
- overrides thay mức log cho các log phù hợp với matcher.
- LOG_LEVEL environment variable có thể ghi đè cấu hình level.

Ví dụ trên chỉ để minh họa; chỉ bật debug cho plugin Catalog trong khoảng điều tra cần thiết vì lượng log có thể tăng đáng kể.

### 10.2. Các log level

| Level | Ý nghĩa |
| --- | --- |
| debug | Thông tin chi tiết để điều tra |
| info | Hoạt động bình thường |
| warn | Vấn đề có thể ảnh hưởng nhưng chưa làm thao tác thất bại |
| error | Thao tác thất bại hoặc có lỗi cần xử lý |

Nếu level là info, log debug bị loại bỏ. Nếu cần điều tra một plugin cụ thể, dùng overrides để tăng độ chi tiết có giới hạn thay vì bật debug toàn backend.

### 10.3. JSON output và timestamp

Trong production, Backstage mặc định xuất structured JSON logs ra stdout. JSON output có timestamp field. Khi tự override Root Logger hoặc format, cần giữ format.timestamp() cùng format.json() để pipeline tiếp tục có timestamp rõ ràng.

Không parse ngày giờ từ đầu chuỗi message. Hãy dùng field timestamp.

### 10.4. Redaction

Root Logger mặc định có cơ chế redaction cho các giá trị cấu hình nhạy cảm. Cần giữ cơ chế này khi tùy chỉnh logger.

redactAllowlist cho phép một số giá trị không bị redaction. Chỉ thêm giá trị đã xác nhận an toàn; không thêm token, password, private key hoặc secret để “dễ debug”.

Nếu override root logger:

- Dùng implementation tương thích LoggerService.
- Giữ timestamp và JSON format trong production.
- Giữ secret redaction.
- Giữ metadata plugin.
- Kiểm tra output thực tế trước khi triển khai.

## 11. Bảo mật và dữ liệu nhạy cảm trong log

Log là một bản sao dữ liệu được lưu giữ và truy cập qua hệ thống khác. Cần xem log như một bề mặt dữ liệu có kiểm soát.

### 11.1. Không ghi các dữ liệu sau

- Authorization header, bearer token, refresh token.
- Password, private key, client secret và kubeconfig.
- Nội dung secret từ Scaffolder parameters.
- Cookie hoặc session ID.
- Toàn bộ request body nếu chứa thông tin cá nhân hoặc bí mật.
- File source hoặc payload lớn không cần thiết.
- Dữ liệu người dùng nhạy cảm không phục vụ điều tra.

Không ghi toàn bộ ctx.input, ctx.secrets hoặc provider response vào log.

### 11.2. Ghi dữ liệu tối thiểu

Thay vì ghi toàn bộ entity:

~~~ts
logger.info('Catalog entity processed', {
  entityRef: 'component:default/payment-service',
  entityKind: 'Component',
  outcome: 'success',
});
~~~

Không ghi toàn bộ metadata/spec/annotations nếu chỉ cần biết entity ref và loại entity.

### 11.3. Sanitize dữ liệu đầu vào

Giá trị từ user, Catalog descriptor hoặc provider có thể chứa ký tự xuống dòng và nội dung không mong muốn. Structured JSON giảm rủi ro phá vỡ cấu trúc log, nhưng vẫn cần:

- Giới hạn độ dài field.
- Không ghi raw query string.
- Không log nội dung HTML hoặc file không cần thiết.
- Chuẩn hóa mã lỗi.
- Không cho phép user kiểm soát field level, service hoặc plugin.

### 11.4. Error logging

Không phải mọi Error.message đều an toàn để ghi. Provider có thể đưa URL chứa query token hoặc payload vào message. Nên log errorName, errorCode và operation; chỉ ghi message/stack đã được lọc ở mức debug trong môi trường có kiểm soát.

Nếu cần ghi stack trace, dùng cơ chế error reporting có quyền truy cập và retention phù hợp. Không gửi toàn bộ error object chứa request/config nhạy cảm vào log mà chưa đánh giá.

## 12. Correlation ID và Distributed Tracing

Structured log giúp lọc theo ID; tracing giúp hiểu quan hệ cha-con và thời gian giữa các thành phần.

### 12.1. Phân biệt ID

| ID | Phạm vi |
| --- | --- |
| requestId | Một HTTP request tại ranh giới ứng dụng |
| taskId | Một Scaffolder task |
| stepId | Một bước trong template |
| traceId | Một distributed trace có thể đi qua nhiều service |
| spanId | Một operation/span trong trace |
| entityRef | Entity nghiệp vụ liên quan |

Không dùng taskId làm traceId hoặc dùng entityRef làm requestId.

### 12.2. Tracing Service của Backstage

Backstage có Tracing Service dựa trên OpenTelemetry, hiện được đánh dấu alpha và được import từ backend-plugin-api/alpha. Service này tạo span theo plugin, hỗ trợ context propagation và có thể làm giàu span bằng principal khi cung cấp request hoặc credentials.

Tracing Service không tự cấu hình OpenTelemetry SDK/exporter. Ứng dụng cần khởi tạo SDK, exporter và sampler trước khi backend bắt đầu.

Ví dụ tạo span trong plugin:

~~~ts
import { tracingServiceRef } from '@backstage/backend-plugin-api/alpha';

env.registerInit({
  deps: {
    tracing: tracingServiceRef,
  },
  async init({ tracing }) {
    await tracing.startActiveSpan('deployment-refresh', async span => {
      span.setAttribute(
        'deployment.environment',
        'production',
      );
      span.setAttribute(
        'deployment.operation',
        'inventory.refresh',
      );

      await refreshDeploymentInventory();
    });
  },
});
~~~

Ví dụ này cần đặt trong phần init phù hợp của backend plugin. Khi function kết thúc, span được đóng tự động; nếu function throw, tracing service ghi exception và đánh dấu span lỗi.

### 12.3. Context propagation

Khi request đi qua middleware HTTP đã được auto-instrumentation, span nghiệp vụ tạo bên trong thường là child span của HTTP span. Với transport không tự truyền context, plugin có thể dùng tracing.propagation.extract và tracing.context.with để khôi phục trace context từ header.

Không tự tạo trace ID mới ở từng plugin nếu muốn giữ distributed trace. Dùng W3C trace context hoặc cơ chế propagation đã cấu hình.

### 12.4. Log correlation

Nếu log pipeline hỗ trợ correlation với OpenTelemetry, có thể bổ sung traceId và spanId vào log record. Cần lấy chúng từ active context theo integration đã cấu hình; không giả định LoggerService tự thêm các field này trong mọi phiên bản.

Tracing Service hiện alpha, vì vậy kiểm tra API và khả năng tương thích theo release Backstage của workspace trước khi phụ thuộc vào nó trong code dùng lâu dài.

## 13. Log aggregation và truy vấn tập trung

Trong môi trường container, cách phổ biến là để Backstage ghi JSON ra stdout. Runtime/container platform giữ stdout/stderr; log agent hoặc collector thu thập và chuyển tới log store.

~~~mermaid
flowchart LR
    APP["Backstage backend"] --> STDOUT["JSON stdout"]
    STDOUT --> AGENT["Node/container log agent"]
    AGENT --> COLLECTOR["Central collector"]
    COLLECTOR --> STORE["Log storage"]
    STORE --> DASH["Dashboard"]
    STORE --> ALERT["Alert rules"]
    STORE --> SEARCH["Search by request/task/entity"]
~~~

### 13.1. Hệ thống đích

Có thể tích hợp với:

- Elasticsearch/OpenSearch.
- Datadog Logs.
- Splunk.
- Grafana Loki.
- Cloud logging service.
- OpenTelemetry Collector qua pipeline logging phù hợp.

Backstage không bắt buộc dùng một sản phẩm log store cụ thể. Chọn theo nền tảng triển khai và yêu cầu retention, access control, alerting của tổ chức.

### 13.2. Truy vấn theo request

Ví dụ truy vấn logic:

~~~text
plugin = deployment
AND requestId = "req-6f81a"
~~~

### 13.3. Truy vấn theo Scaffolder task

~~~text
plugin = scaffolder
AND taskId = "task-7d91a"
~~~

### 13.4. Truy vấn lỗi của một entity

~~~text
entityRef = "component:default/payment-service"
AND level = "error"
~~~

Đây là cú pháp minh họa; cú pháp thực tế phụ thuộc log store.

### 13.5. Dashboard gợi ý

| Dashboard | Trường và số liệu |
| --- | --- |
| Plugin health | plugin, level, error count, operation |
| HTTP requests | route, httpMethod, httpStatusCode, durationMs |
| Scaffolder | taskId, template, stepId, actionId, outcome |
| Provider integrations | provider, operation, errorCode, durationMs |
| Catalog ingestion | entityKind, outcome, entityCount, durationMs |

Không dùng requestId, taskId hoặc entityRef làm label của Prometheus metric vì số lượng giá trị có thể tăng không giới hạn. Những ID này phù hợp với log và trace; metric nên dùng label có cardinality thấp như plugin, operation, provider và outcome.

## 14. Kiểm thử chất lượng log

Log cũng cần được kiểm thử. Một feature có thể hoạt động nhưng log thiếu taskId, làm lộ secret hoặc không ghi outcome khi thất bại.

### 14.1. Unit test cho custom action

Có thể truyền logger test double vào context và xác minh sự kiện:

~~~ts
import { createMockActionContext } from '@backstage/plugin-scaffolder-node-test-utils';
import { createDeploymentProvisionAction } from './deploymentProvision';

it('logs task and step context when provisioning succeeds', async () => {
  const logger = {
    child: jest.fn().mockReturnThis(),
    info: jest.fn(),
    warn: jest.fn(),
    error: jest.fn(),
    debug: jest.fn(),
  };

  const action = createDeploymentProvisionAction({
    provisionDeployment: jest.fn().mockResolvedValue({
      id: 'deployment-test-001',
    }),
  });
  const context = createMockActionContext({
    input: {
      entityRef: 'component:default/payment-service',
      environment: 'staging',
    },
  });

  await action.handler({
    ...context,
    logger: logger as any,
    task: { id: 'task-test-001' },
    step: { id: 'provision', name: 'Provision deployment' },
    metadata: { name: 'create-payment-service' },
  });

  expect(logger.child).toHaveBeenCalledWith(
    expect.objectContaining({
      taskId: 'task-test-001',
      stepId: 'provision',
    }),
  );
});
~~~

Đây là mẫu kiểm thử minh họa; bổ sung mock cho provisionDeployment và output theo test harness của action thực tế.

### 14.2. Integration test log JSON

Trong môi trường test backend:

1. Inject root logger ghi vào transport test.
2. Gọi một endpoint của plugin.
3. Thu log output.
4. Parse mỗi dòng JSON.
5. Xác minh field plugin, component, requestId, operation và outcome.
6. Xác minh không có token hoặc secret test xuất hiện.

### 14.3. Kiểm thử Scaffolder task log

- Chạy một template fixture.
- Ghi log từ custom action qua ctx.logger.
- Đọc task events hoặc stream event.
- Xác minh log có task ID và step context cần thiết.
- Xác minh completion event được phát khi task kết thúc.
- Kiểm tra quyền đọc task theo policy.

### 14.4. Kiểm tra redaction

Tạo test secret giả như TEST_TOKEN_DO_NOT_LOG và chạy qua code log. Xác minh giá trị không xuất hiện trong output JSON, task events hoặc error message.

## 15. Vận hành log trong production

### 15.1. Kiểm soát volume

- Dùng info cho mốc quan trọng.
- Dùng debug cho chi tiết chỉ bật khi điều tra.
- Không log từng item trong vòng lặp lớn.
- Tổng kết batch bằng count và duration.
- Dùng sampling có chủ đích cho request volume cao.
- Giới hạn log lặp lại khi provider đang lỗi diện rộng.

### 15.2. Retention và access control

Thiết lập retention theo nhu cầu vận hành và quy định dữ liệu. Quyền đọc log có thể rộng hơn quyền truy cập Backstage vì log tập trung chứa thông tin từ nhiều plugin. Hạn chế người có quyền truy cập, audit việc truy cập và phân vùng log nhạy cảm.

### 15.3. Alert theo tín hiệu

Alert nên dựa trên tỷ lệ và xu hướng, không chỉ số lượng tuyệt đối:

- Tỷ lệ error theo plugin tăng bất thường.
- Request p95 vượt ngưỡng.
- Scaffolder task failure tăng liên tục.
- Provider timeout hoặc 429 tăng.
- Catalog ingestion backlog tăng.
- Scheduled task không có lần chạy thành công gần đây.

Kết hợp log với metrics và traces. Log cho biết sự kiện cụ thể; metrics cho thấy xu hướng; trace cho thấy đường đi và thời gian của một operation.

### 15.4. Timestamp và đồng bộ thời gian

Giữ timestamp chuẩn ISO 8601 và đồng bộ đồng hồ trên backend node, container host và hệ thống log. Trong production JSON logs của Backstage có timestamp field; không trích ngày giờ từ message để tạo index.

## 16. Những lỗi thiết kế thường gặp

| Lỗi | Hệ quả | Cách cải thiện |
| --- | --- | --- |
| Chỉ ghi message tự do | Không lọc được theo entity/task/request | Thêm metadata có cấu trúc |
| Không gắn plugin/component | Khó tìm nguồn log | Dùng plugin logger và child component |
| Tạo logger toàn cục cho mọi request | Metadata dễ rò sang request khác | Tạo child logger trong phạm vi request |
| Không ghi taskId/stepId | Khó điều tra template thất bại | Dùng ctx.task.id và ctx.step |
| Log toàn bộ input | Lộ secret và dữ liệu cá nhân | Chọn field cần thiết |
| Dùng error cho mọi tình huống | Alert nhiễu | Phân biệt warn/error |
| Log từng record | Volume lớn và chi phí cao | Log theo batch |
| Dùng ID làm metric label | Cardinality tăng không giới hạn | Đưa ID vào log/trace |
| Tự override root logger thiếu timestamp | Pipeline mất thời gian sự kiện | Giữ timestamp và JSON format |
| Bỏ redaction khi custom logger | Lộ credential | Giữ secret redaction và test |
| Nhầm task event với audit event | Thiếu bằng chứng kiểm toán hoặc log chẩn đoán | Dùng đúng luồng theo mục tiêu |
| Giả định requestId tự nối task | Không tìm được task sau khi request kết thúc | Ghi taskId và liên kết tường minh nếu cần |

## 17. Quy trình triển khai structured logging cho DEVOPS_BACKSTAGE

~~~mermaid
flowchart TD
    A["Chọn plugin/operation trọng yếu"] --> B["Định nghĩa schema field chung"]
    B --> C["Inject coreServices.logger"]
    C --> D["Tạo child logger theo component"]
    D --> E["Gắn requestId hoặc taskId/stepId"]
    E --> F["Ghi outcome và duration"]
    F --> G["Rà soát secret/PII"]
    G --> H["Kiểm thử JSON và redaction"]
    H --> I["Cấu hình root logger"]
    I --> J["Thu stdout vào log collector"]
    J --> K["Tạo truy vấn, dashboard và alert"]
~~~

Các bước thực hiện:

1. Chọn các luồng quan trọng như Catalog ingestion, Scaffolder publish và deployment status.
2. Thống nhất tên field plugin, component, operation, requestId, taskId, entityRef, outcome và durationMs.
3. Inject coreServices.logger trong từng backend plugin.
4. Dùng child logger theo component, request hoặc task.
5. Ghi log bắt đầu, kết thúc và lỗi tại các ranh giới nghiệp vụ.
6. Không ghi raw request body, token hoặc secret.
7. Cấu hình backend.logger level, meta và overrides.
8. Kiểm tra JSON output, timestamp và redaction.
9. Thu stdout qua log agent/collector.
10. Tạo truy vấn theo plugin, requestId, taskId và entityRef.
11. Tạo alert cho error rate, latency và task failure.
12. Review log volume và retention sau khi triển khai.

## 18. Bài thực hành tổng hợp

Hãy bổ sung structured logging cho luồng tạo và triển khai payment-service:

1. Inject coreServices.logger vào deployment backend plugin.
2. Tạo child logger component=deployment-status.
3. Thêm requestId cho endpoint đọc deployment status và trả ID qua response header.
4. Ghi operation, entityRef, outcome và durationMs.
5. Viết custom Scaffolder action acme:deployment:provision.
6. Gắn taskId, stepId, actionId và templateName vào logger con.
7. Ghi mốc bắt đầu, hoàn tất và thất bại của action.
8. Phân biệt log vận hành với task event và audit event.
9. Cấu hình backend.logger với environment metadata và mức log phù hợp.
10. Tạo test xác minh log JSON có các field bắt buộc.
11. Tạo test xác minh token giả không xuất hiện trong log.
12. Thu stdout trong staging và truy vấn theo requestId/taskId.
13. Tạo dashboard cho deployment plugin và Scaffolder.
14. Xác định alert khi tỷ lệ lỗi provider tăng hoặc task thất bại liên tiếp.

**Kết quả mong đợi:** người học có thể thiết kế và triển khai structured logging cho Backstage backend, nối log theo plugin/request/Scaffolder task, tách biệt task event và audit event, bảo vệ dữ liệu nhạy cảm và đưa log vào hệ thống quan sát tập trung của DEVOPS_BACKSTAGE.

## Tài liệu tham khảo

- [Backstage – Logger Service](https://backstage.io/docs/backend-system/core-services/logger/)
- [Backstage – Root Logger Service](https://backstage.io/docs/backend-system/core-services/root-logger/)
- [Backstage – Backend Services](https://backstage.io/docs/backend-system/architecture/services/)
- [Backstage – Observability](https://backstage.io/docs/plugins/observability/)
- [Backstage – Writing Custom Actions](https://backstage.io/docs/features/software-templates/writing-custom-actions/)
- [Backstage – Scaffolder Audit Events](https://backstage.io/docs/features/software-templates/audit-events/)
- [Backstage – useTaskEventStream API](https://backstage.io/api/stable/functions/_backstage_plugin-scaffolder-react.index.useTaskEventStream.html)
- [Backstage – LoggerService API](https://backstage.io/api/stable/interfaces/_backstage_backend-plugin-api.index.LoggerService.html)
- [Backstage – ActionContext API](https://backstage.io/api/next/types/_backstage_plugin-scaffolder-node.index.ActionContext.html)
- [Backstage – Tracing Service](https://backstage.io/docs/backend-system/core-services/tracing/)
- [Backstage – Monitoring your deployment](https://backstage.io/docs/golden-path/deployment/monitoring/)
- [OpenTelemetry – Logs](https://opentelemetry.io/docs/concepts/signals/logs/)
