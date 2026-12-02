# Quản lý lỗi, timeout, log và dữ liệu phản hồi

## 1. Mục tiêu vận hành của backend plugin

Backend plugin là ranh giới giữa frontend Backstage, các dịch vụ nội bộ và hệ thống bên ngoài. Một request có thể đi qua HTTP router, permission check, Catalog lookup, database query rồi gọi tiếp Git provider, Argo CD hoặc CI service. Chỉ một dependency chậm hoặc trả dữ liệu sai cũng có thể khiến request thất bại.

Một backend plugin đáng tin cậy cần xử lý nhất quán bốn việc:

- **Lỗi:** phân loại nguyên nhân, trả HTTP status phù hợp và giữ nguyên ngữ cảnh khi lỗi đi qua nhiều lớp.
- **Timeout:** giới hạn thời gian chờ ở từng tầng để request không chiếm tài nguyên vô hạn.
- **Log:** ghi đủ thông tin để truy vết nhưng không làm lộ token, secret hoặc dữ liệu nhạy cảm.
- **Response:** trả cấu trúc dữ liệu ổn định, dễ hiểu và không tiết lộ chi tiết nội bộ.

Trong module **DEVOPS_BACKSTAGE**, các ví dụ dùng backend plugin deployment để lấy trạng thái Argo CD của Component. Cùng nguyên tắc có thể áp dụng cho API Catalog, TechDocs, CI/CD, Kubernetes và các plugin nội bộ.

## 2. Luồng request và các điểm có thể phát sinh lỗi

Một request đi qua nhiều tầng; cần ghi nhận lỗi ở tầng phát sinh và chuyển tiếp có kiểm soát:

~~~mermaid
flowchart TD
    A[HTTP request] --> B[Backstage HTTP Router]
    B --> C[Authentication]
    C --> D[Input validation]
    D --> E[Permission / ownership check]
    E --> F[Plugin service]
    F --> G[Database / cache]
    F --> H[External API]
    G --> I[Response DTO]
    H --> I
    I --> J[HTTP response]
    B -. errors .-> X[Error middleware]
    C -. errors .-> X
    D -. errors .-> X
    E -. errors .-> X
    F -. errors .-> X
    G -. errors .-> X
    H -. errors .-> X
~~~

| Tầng | Ví dụ lỗi | Cách xử lý |
| --- | --- | --- |
| HTTP router | Route không tồn tại, request quá lớn | HTTP middleware và status chuẩn |
| Authentication | Thiếu token, token không hợp lệ | Từ chối request trước business logic |
| Validation | Entity reference sai định dạng | InputError hoặc lỗi request tương ứng |
| Authorization | User không có quyền xem deployment | NotAllowedError |
| Domain service | Application không tồn tại | NotFoundError |
| Database/cache | Connection timeout, constraint conflict | Retry có giới hạn hoặc lỗi dependency |
| External API | 401, 429, 5xx, network timeout | Map lỗi upstream thành lỗi plugin an toàn |
| Serialization | Response không đúng schema | Không trả payload sai; log và trả lỗi server |

Không nên để mỗi route tự chọn status và response body theo cách riêng. Hãy thống nhất error contract ở tầng plugin và để HTTP layer chuyển lỗi thành response theo quy ước của Backstage.

## 3. Phân loại lỗi theo bản chất

Phân loại đúng giúp chọn cách phản hồi và biết có nên thử lại hay không:

| Nhóm | Ví dụ | Có thể retry? |
| --- | --- | --- |
| Input/client error | Thiếu entityRef, query sai định dạng | Không; client phải sửa request |
| Authentication | Token hết hạn hoặc không được gửi | Không; cần xác thực lại |
| Authorization | User không có quyền | Không; cần thay đổi quyền |
| Resource state | Resource không tồn tại hoặc trạng thái xung đột | Thường không; cần xử lý nghiệp vụ |
| Dependency transient | Network reset, DNS tạm lỗi, upstream 503 | Có thể; retry có giới hạn |
| Rate limit | Upstream trả 429 | Có thể sau thời gian chờ theo Retry-After |
| Timeout | Upstream không phản hồi trong deadline | Có thể với request idempotent |
| Programming/configuration | Sai mapping, thiếu config, schema mismatch | Không; cần sửa code/config |

Không retry mọi exception. Retry lỗi input, permission hoặc thao tác ghi không idempotent có thể làm tăng tải hoặc tạo dữ liệu trùng.

## 4. Dùng các error type chuẩn của Backstage

Package @backstage/errors cung cấp các loại lỗi dùng chung giữa frontend và backend:

| Error type | Khi sử dụng |
| --- | --- |
| InputError | Input không hợp lệ hoặc không thể xử lý |
| AuthenticationError | Thiếu hoặc sai thông tin xác thực |
| NotAllowedError | Caller đã xác thực nhưng không được phép thực hiện |
| NotFoundError | Resource được yêu cầu không tồn tại |
| ConflictError | Hành động xung đột với trạng thái hiện tại |
| NotModifiedError | Resource không thay đổi so với version trước |
| NotImplementedError | Tính năng chưa được hỗ trợ |
| ServiceUnavailableError | Service chưa sẵn sàng hoặc dependency không thể phục vụ |
| ForwardedError | Bổ sung ngữ cảnh nhưng giữ nguyên loại lỗi gốc |
| ResponseError | Biểu diễn response HTTP thất bại từ service khác |

Ví dụ:

~~~ts
import {
  InputError,
  NotFoundError,
} from '@backstage/errors';

function validateEntityRef(entityRef: string) {
  if (!entityRef.startsWith('component:')) {
    throw new InputError('entityRef phải là một Component reference');
  }
}

async function getDeployment(entityRef: string) {
  const deployment = await deploymentStore.get(entityRef);
  if (!deployment) {
    throw new NotFoundError('Không tìm thấy deployment cho Component');
  }
  return deployment;
}
~~~

Chọn error type theo ý nghĩa nghiệp vụ. Không dùng NotFoundError để che lỗi database hoặc InputError cho mọi lỗi upstream.

## 5. Giữ nguyên nguyên nhân khi bổ sung ngữ cảnh

Khi một service gọi nhiều lớp, thông báo gốc đôi khi thiếu ngữ cảnh. ForwardedError cho phép thêm thông tin nhưng vẫn nhận diện được error type ở cause:

~~~ts
import {
  ForwardedError,
  NotFoundError,
} from '@backstage/errors';

async function loadDeployment(entityRef: string) {
  try {
    return await deploymentProvider.get(entityRef);
  } catch (error) {
    if (NotFoundError.is(error)) {
      throw new ForwardedError(
        'Không tải được deployment của ' + entityRef,
        error,
      );
    }
    throw error;
  }
}
~~~

Không bọc mọi lỗi thành Error mới mà bỏ mất cause. Nếu tầng trên cần phân biệt NotFoundError, NotAllowedError hoặc lỗi upstream thì giữ lại nguyên nhân để xử lý đúng.

## 6. Nhận diện lỗi có kiểu khi bắt unknown

Trong TypeScript, catch nên được xem là unknown. Không giả định mọi giá trị bắt được đều có message hoặc stack.

~~~ts
import {
  AuthenticationError,
  NotAllowedError,
  NotFoundError,
  isError,
  toError,
} from '@backstage/errors';

function classifyError(value: unknown): string {
  if (AuthenticationError.is(value)) return 'authentication';
  if (NotAllowedError.is(value)) return 'authorization';
  if (NotFoundError.is(value)) return 'not-found';
  if (isError(value)) return 'unexpected';
  return 'unknown';
}

function safeErrorMessage(value: unknown): string {
  const error = toError(value);
  return error.message;
}
~~~

Các static guard như NotFoundError.is(value) dựa trên name và cấu trúc error, nên vẫn hoạt động khi lỗi đi qua serialization hoặc có nhiều bản sao package. Đây là lựa chọn tốt hơn so sánh constructor bằng instanceof giữa nhiều package copies.

## 7. Chuẩn hóa HTTP status và response error

Các error type mô tả lỗi ứng dụng; HTTP layer quyết định status code và định dạng response. Với API plugin, có thể dùng bảng sau làm quy ước:

| HTTP status | Ý nghĩa | Error type/tình huống |
| --- | --- | --- |
| 400 | Request không hợp lệ | InputError |
| 401 | Chưa xác thực hoặc credential không hợp lệ | AuthenticationError / auth middleware |
| 403 | Không được phép | NotAllowedError / permission policy |
| 404 | Resource không tồn tại | NotFoundError |
| 409 | Xung đột trạng thái | ConflictError |
| 304 | Không có thay đổi | NotModifiedError trong luồng conditional request |
| 501 | Tính năng chưa hỗ trợ | NotImplementedError |
| 503 | Plugin/dependency chưa thể phục vụ | ServiceUnavailableError |
| 500 | Lỗi không dự kiến trong plugin | Unexpected exception |

Đây là bảng hướng dẫn thiết kế contract; hãy xác minh status thực tế qua HTTP router/error middleware và test của Backstage version đang chạy. Với timeout gateway, nếu API contract cần 504 Gateway Timeout, hãy ánh xạ rõ tại HTTP boundary hoặc gateway layer; ServiceUnavailableError thường biểu thị service không sẵn sàng và không nên mặc định coi nó là 504.

Không trả 200 OK kèm { success: false } cho lỗi request. Status code cần phản ánh kết quả để frontend, proxy, monitoring và client có thể xử lý đúng.

## 8. Tạo route có validation và error propagation

Trong New Backend System, plugin đăng ký route qua coreServices.httpRouter. Route mặc định yêu cầu Backstage authentication; chỉ mở unauthenticated cho endpoint thực sự công khai và không chứa dữ liệu nhạy cảm.

~~~ts
import {
  coreServices,
  createBackendPlugin,
} from '@backstage/backend-plugin-api';
import { InputError } from '@backstage/errors';
import { Router } from 'express';

export const deploymentPlugin = createBackendPlugin({
  pluginId: 'deployment',
  register(env) {
    env.registerInit({
      deps: {
        http: coreServices.httpRouter,
        logger: coreServices.logger,
      },
      async init({ http, logger }) {
        const router = Router();

        router.get('/status', async (req, res, next) => {
          try {
            const entityRef = req.query.entityRef;
            if (typeof entityRef !== 'string' || entityRef.length === 0) {
              throw new InputError('Thiếu query parameter entityRef');
            }

            const result = await deploymentService.getStatus(entityRef);
            res.status(200).json({ data: result });
          } catch (error) {
            logger.warn('Deployment status request failed');
            next(error);
          }
        });

        http.use(router);
      },
    });
  },
});
~~~

Đây là skeleton minh họa; deploymentService cần được inject qua dependency hoặc tạo từ factory phù hợp thay vì dùng biến global. next(error) chuyển lỗi sang error middleware của HTTP stack. Không tự gửi raw error.message về client trong catch.

Nếu framework/router của phiên bản đang dùng hỗ trợ promise-aware route handlers, lỗi async có thể được chuyển tiếp tự động. Dùng try/catch và next(error) như trên là cách tường minh để route Express không làm rơi rejected Promise.

## 9. Xử lý lỗi upstream HTTP

Khi backend plugin gọi một dịch vụ ngoài, không nên trả nguyên response upstream cho frontend. Dùng ResponseError.fromResponse để giữ thông tin response và cause trong backend:

~~~ts
import {
  NotFoundError,
  ResponseError,
  ServiceUnavailableError,
} from '@backstage/errors';

async function fetchApplicationStatus(url: string, token: string) {
  let response: Response;

  try {
    response = await fetch(url, {
      headers: {
        Authorization: 'Bearer ' + token,
        Accept: 'application/json',
      },
    });
  } catch (cause) {
    throw new ServiceUnavailableError(
      'Không thể kết nối deployment provider',
      cause,
    );
  }

  if (!response.ok) {
    const upstreamError = await ResponseError.fromResponse(response);

    if (upstreamError.statusCode === 404) {
      throw new NotFoundError(
        'Không tìm thấy Application được yêu cầu',
        upstreamError,
      );
    }

    throw new ServiceUnavailableError(
      'Deployment provider không thể xử lý yêu cầu',
      upstreamError,
    );
  }

  return (await response.json()) as unknown;
}
~~~

Chỉ map upstream 404 thành NotFoundError khi 404 thật sự có nghĩa Application không tồn tại trong domain của plugin. Nếu upstream 404 vì sai route/config, đó là lỗi tích hợp và cần được xử lý như lỗi server. Upstream 401/403 có thể là credential của backend bị cấu hình sai; đừng biến nó thành 401/403 của user Backstage nếu user đã xác thực hợp lệ.

ResponseError.fromResponse đọc và tiêu thụ response body. Nếu cần đọc body riêng, hãy clone response trước hoặc dùng ResponseError làm nguồn thông tin lỗi.

## 10. Không làm lộ lỗi nội bộ qua response

Các thông tin sau không nên xuất hiện trong response gửi browser:

- Stack trace và đường dẫn filesystem.
- SQL query, connection string, hostname nội bộ.
- Authorization header, cookie, API key hoặc access token.
- Raw response body từ upstream có thể chứa dữ liệu nhạy cảm.
- Chi tiết cấu hình, tên secret hoặc biến môi trường.
- Payload request chứa thông tin cá nhân hoặc dữ liệu nghiệp vụ không cần thiết.

Client cần một thông báo có thể hành động, ví dụ “Deployment provider tạm thời không phản hồi” cùng request ID để hỗ trợ điều tra. Log nội bộ có thể giữ cause và stack theo policy truy cập log.

Backstage serializeError(error) mặc định không đưa stack trace vào bản serialized; nếu bật includeStack: true, chỉ làm trong kênh debug được kiểm soát. Bỏ stack không tự động loại secret khỏi message hoặc các field khác, vì vậy vẫn phải kiểm tra nội dung lỗi trước khi trả về client.

## 11. Thiết kế response DTO ổn định

Response nên biểu diễn dữ liệu nghiệp vụ đã chuẩn hóa, không trả nguyên object SDK hoặc object nội bộ của upstream.

Ví dụ response cho deployment:

~~~json
{
  "data": {
    "entityRef": "component:default/payments-api",
    "application": "payments-api-production",
    "syncStatus": "Synced",
    "healthStatus": "Healthy",
    "revision": "abc123"
  },
  "meta": {
    "requestId": "8e2d8b12-72d9-4b62-9d25-9d0e4e8d9b21",
    "source": "argocd"
  }
}
~~~

Quy ước:

- data chứa dữ liệu nghiệp vụ.
- meta chứa thông tin phục vụ client như request ID, source hoặc pagination.
- Field có kiểu ổn định; không đổi string thành object hoặc null thành missing mà không có versioning.
- Chỉ trả field frontend cần; không trả toàn bộ upstream object.
- Dùng ISO 8601 cho timestamp và quy ước UTC rõ ràng.
- Với danh sách, có cursor/page metadata và giới hạn page size.

Không nhất thiết mọi plugin phải dùng đúng envelope này, nhưng cùng một plugin nên giữ response schema nhất quán giữa các endpoint.

## 12. Chuẩn hóa lỗi trả về

Lỗi nên có thông tin đủ để client xử lý mà không tiết lộ nội bộ. Có thể thống nhất các khái niệm:

| Field | Ý nghĩa |
| --- | --- |
| error | Mã lỗi ổn định cho client, ví dụ DEPLOYMENT_PROVIDER_UNAVAILABLE |
| message | Thông báo an toàn, dành cho người dùng |
| requestId | ID để tìm log tương ứng |
| details | Chi tiết validation không nhạy cảm, nếu cần |

Ví dụ body ở tầng API do plugin tự định nghĩa:

~~~json
{
  "error": "DEPLOYMENT_PROVIDER_UNAVAILABLE",
  "message": "Không thể tải trạng thái triển khai lúc này.",
  "requestId": "8e2d8b12-72d9-4b62-9d25-9d0e4e8d9b21"
}
~~~

Nếu dùng error response convention mặc định của Backstage, giữ đúng schema mà HTTP middleware tạo ra và không tự tạo một format cạnh tranh. Ví dụ trên là hợp đồng minh họa cho API tự quản lý; cần đồng bộ với frontend client và OpenAPI definition.

## 13. Đặt timeout cho outbound HTTP request

Timeout của request tới upstream nên được đặt ở client gọi upstream. Với Node runtime hỗ trợ AbortSignal.timeout, có thể giới hạn thời gian chờ:

~~~ts
import { ServiceUnavailableError } from '@backstage/errors';

async function readDeploymentProvider(url: string) {
  try {
    const response = await fetch(url, {
      signal: AbortSignal.timeout(5_000),
    });

    if (!response.ok) {
      throw new ServiceUnavailableError(
        'Deployment provider trả về lỗi HTTP ' + response.status,
      );
    }

    return await response.json();
  } catch (error) {
    if (
      error instanceof Error &&
      (error.name === 'TimeoutError' || error.name === 'AbortError')
    ) {
      throw new ServiceUnavailableError(
        'Deployment provider vượt quá thời gian chờ',
        error,
      );
    }
    throw error;
  }
}
~~~

Kiểm tra Node.js runtime mà Backstage app hỗ trợ trước khi dùng AbortSignal.timeout. Nếu cần tương thích runtime cũ, tạo AbortController, đặt timer và luôn clear timer trong finally.

Timeout phải phản ánh SLA của upstream và tổng thời gian request. Không đặt 60 giây cho mọi call nếu frontend chỉ chờ 5 giây; cũng không đặt quá thấp khiến request bình thường liên tục bị hủy.

## 14. Phân biệt các loại timeout

Backstage có nhiều tầng timeout với mục đích khác nhau:

| Timeout | Phạm vi | Mục đích |
| --- | --- | --- |
| Client timeout | Browser hoặc caller | Giới hạn thời gian user chờ |
| Upstream timeout | fetch/HTTP client của plugin | Dừng chờ một dependency |
| Database query timeout | Driver/query cụ thể | Giới hạn truy vấn DB |
| Application deadline | Business operation | Giới hạn tổng thời gian xử lý của plugin |
| Node HTTP server timeout | Root HTTP server | Quản lý socket/header/request lifecycle |
| Startup pause timeout | Backend lifecycle | Chờ plugin sẵn sàng sau startup |
| Shutdown delay | Backend lifecycle | Cho phép load balancer drain traffic khi shutdown |

requestTimeout của Node HTTP server là thời gian nhận toàn bộ request từ client; nó không thay thế timeout cho truy vấn Argo CD hoặc database. headersTimeout, keepAliveTimeout và socket timeout cũng có semantics riêng. Hãy đặt deadline ở đúng tầng.

## 15. Cấu hình timeout của Root HTTP Server

Root HTTP Router service cho phép cấu hình các timeout ở cấp Node server:

~~~yaml
backend:
  server:
    headersTimeout: 60000
    requestTimeout: '30s'
    keepAliveTimeout: { seconds: 5 }
    timeout: 'PT30S'
  lifecycle:
    startupRequestPauseTimeout: { seconds: 10 }
    serverShutdownDelay: { seconds: 20 }
~~~

Giá trị trên chỉ là ví dụ để minh họa format. Chọn con số theo reverse proxy, load balancer, request body size và thời gian startup/shutdown của hệ thống. Tránh đặt backend timeout dài hơn toàn bộ timeout chain của ingress/proxy/client vì client có thể đã đóng kết nối trong khi backend vẫn tiếp tục xử lý.

## 16. Xây dựng timeout budget xuyên suốt request

Một request gọi nhiều dependency nên có ngân sách thời gian tổng. Ví dụ tổng deadline nội bộ 8 giây:

| Công đoạn | Ngân sách ví dụ |
| --- | ---: |
| Validation và permission | 300 ms |
| Catalog lookup | 1.5 s |
| Argo CD API | 4 s |
| Mapping/serialization | 500 ms |
| Dự phòng | 1.7 s |

Các timeout của dependency phải nằm trong deadline tổng. Nếu Catalog mất 1.5 giây và Argo CD mất 4 giây, plugin vẫn cần thời gian để xử lý lỗi, ghi log và trả response.

Nếu request có nhiều upstream calls song song, dùng Promise.all chỉ khi các call độc lập; cân nhắc giới hạn concurrency và hủy các call còn lại khi kết quả không còn cần thiết. Không tạo hàng trăm request đồng thời chỉ vì chúng được viết bằng Promise.

## 17. Retry, backoff và idempotency

Retry chỉ có ích khi lỗi có khả năng tạm thời và thao tác an toàn để lặp lại.

| Loại request | Chính sách gợi ý |
| --- | --- |
| GET trạng thái | Có thể retry 1–2 lần cho network/5xx với backoff |
| GET có rate limit | Tôn trọng Retry-After, giới hạn tổng thời gian |
| POST tạo resource | Chỉ retry khi có idempotency key hoặc upstream bảo đảm idempotency |
| PUT cập nhật trạng thái | Kiểm tra semantics và version trước khi retry |
| DELETE | Không retry mù; xác nhận kết quả và trạng thái resource |
| User-triggered deploy/retry | Trả trạng thái operation và dùng idempotency/concurrency control |

Backoff có jitter tránh nhiều instance retry cùng lúc. Không retry 400, 401, 403 hoặc validation errors. Không lồng retry ở nhiều tầng vì có thể nhân số request theo cấp số nhân.

## 18. Xử lý rate limit và bảo vệ backend

HTTP Router service hỗ trợ rate limiting. Ví dụ bật giới hạn chung và ghi đè riêng cho plugin:

~~~yaml
backend:
  rateLimit:
    global: true
    window: 6s
    incomingRequestLimit: 100
    plugin:
      deployment:
        window: 3s
        incomingRequestLimit: 30
~~~

Đây là ví dụ cấu hình; kiểm tra schema của Backstage version đang dùng trước khi áp dụng. Mặc định rate limit được lưu trong memory theo từng backend instance. Nếu chạy nhiều replicas và cần giới hạn chia sẻ, cấu hình store dùng Redis hoặc backend store phù hợp.

Nếu backend chạy sau reverse proxy, chỉ bật backend.trustProxy khi proxy được tin cậy và đã cấu hình đúng. Nếu tin nhầm header forwarded từ client, IP dùng để rate limit có thể bị giả mạo.

Rate limit ở Backstage bảo vệ plugin khỏi request quá dày; upstream cũng có thể có quota riêng. Hai lớp cần được thiết kế đồng bộ để plugin không làm cạn quota Git/Argo CD/CI service.

## 19. Logging bằng Logger Service

Backstage cung cấp coreServices.logger. Logger được gắn với plugin ID để log có ngữ cảnh nguồn phát sinh:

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
        logger.info('Deployment plugin initialized');
        logger.warn('Deployment provider is using fallback mode');
      },
    });
  },
});
~~~

Các mức log thường dùng:

| Level | Dùng cho |
| --- | --- |
| debug | Chi tiết phục vụ điều tra, không bật rộng trong production |
| info | Sự kiện vận hành bình thường như startup hoặc hoàn tất job |
| warn | Tình huống bất thường nhưng plugin vẫn tiếp tục phục vụ |
| error | Thao tác thất bại cần điều tra hoặc có ảnh hưởng người dùng |

Không log một dòng error ở mọi tầng cho cùng một exception. Tầng tạo lỗi nên thêm ngữ cảnh; boundary xử lý request nên ghi một log tổng hợp với request ID và kết quả.

## 20. Structured logging và correlation ID

Log có cấu trúc giúp tìm kiếm theo plugin, entity, request ID, upstream và status. Có thể tạo child logger để gắn metadata cho toàn bộ log của một operation:

~~~ts
import { randomUUID } from 'node:crypto';
import { LoggerService } from '@backstage/backend-plugin-api';

async function handleDeploymentRequest(
  entityRef: string,
  logger: LoggerService,
) {
  const requestId = randomUUID();
  const log = logger.child({
    requestId,
    entityRef,
    operation: 'getDeploymentStatus',
  });

  log.info('Starting deployment lookup');
  try {
    const result = await deploymentService.getStatus(entityRef);
    log.info('Deployment lookup completed');
    return { result, requestId };
  } catch (error) {
    log.error('Deployment lookup failed');
    throw error;
  }
}
~~~

Trong HTTP route, có thể gửi request ID qua response header X-Request-Id để người dùng cung cấp khi báo lỗi. Nếu nhận request ID từ header bên ngoài, validate độ dài và ký tự trước khi dùng; không đưa chuỗi tùy ý của client vào log mà không kiểm tra. Có thể tạo ID mới ở backend và giữ trace ID do tracing system quản lý riêng.

Các field hữu ích gồm requestId, pluginId, route, entityRef, operation, upstream, durationMs, statusCode và errorType. Chỉ thêm user identity khi thật sự cần và theo chính sách bảo vệ dữ liệu của tổ chức.

## 21. Log an toàn và cấu hình log level

Không ghi:

- Authorization, cookie, access token, refresh token hoặc API key.
- Secret/config values và database connection string.
- Toàn bộ request body nếu body có thông tin cá nhân hoặc dữ liệu nghiệp vụ.
- Response upstream không được lọc.
- Query string chứa token hoặc thông tin nhạy cảm.

Có thể cấu hình log level ở root logger:

~~~yaml
backend:
  logger:
    level: info
    meta:
      service: devops-backstage
      environment: sandbox
~~~

Biến môi trường LOG_LEVEL có thể ghi đè level trong config theo tài liệu Root Logger. Dùng debug có thời hạn trong môi trường điều tra; không để log debug vô hạn trong production vì có thể tăng chi phí và lộ dữ liệu.

## 22. Response time, health và observability

Log cho biết sự kiện đã xảy ra; metrics cho biết tần suất và xu hướng; trace cho biết request đi qua những dependency nào. Nên theo dõi ít nhất:

| Tín hiệu | Chỉ số gợi ý |
| --- | --- |
| Availability | Tỷ lệ request thành công, tỷ lệ 5xx |
| Latency | p50, p95, p99 theo route |
| Dependency | Thời gian và lỗi theo upstream |
| Timeout | Số request bị abort theo dependency |
| Rate limit | Số request bị 429 |
| Database | Query latency, pool usage, connection errors |
| Resource | CPU, memory, event-loop lag |
| Queue/background jobs | Queue depth, task duration, retry count |

Đặt alert dựa trên SLO và xu hướng thay vì một log đơn lẻ. Với plugin có job nền, tách metric job khỏi HTTP request để phân biệt người dùng đang chờ với lịch đồng bộ.

Backstage có Metrics Service ở trạng thái alpha trong một số phiên bản; nếu sử dụng, kiểm tra API stability và exporter tương thích. Có thể dùng OpenTelemetry hoặc nền tảng observability hiện có của tổ chức để thu thập metrics/traces. Không tự đặt tên metric có cardinality cao như entityRef làm label nếu có hàng nghìn entity.

## 23. Xử lý lỗi trong background task và scheduled job

Lỗi trong scheduled task không có HTTP caller để trả status. Task cần ghi log, đánh dấu lần chạy thất bại, áp dụng retry có giới hạn và tiếp tục chu kỳ tiếp theo theo chính sách.

Ví dụ:

~~~ts
const task = scheduler.createScheduledTaskRunner({
  frequency: { minutes: 10 },
  timeout: { minutes: 5 },
});

await task.run({
  id: 'refresh-deployment-index',
  fn: async () => {
    try {
      await deploymentIndexer.refresh();
      logger.info('Deployment index refresh completed');
    } catch (error) {
      logger.error('Deployment index refresh failed');
      throw error;
    }
  },
});
~~~

Đây là skeleton minh họa; đăng ký task theo lifecycle và API Scheduler của plugin. timeout của scheduled task giới hạn thời gian task runner chờ thực thi; nó không tự đảm bảo mọi upstream request đã bị abort. Mỗi outbound call vẫn cần deadline riêng.

Task nên idempotent, checkpoint khi xử lý nhiều bản ghi và tránh ghi đè kết quả mới bằng lần chạy cũ. Ghi nhận lần chạy cuối thành công và lỗi cuối cùng để vận hành có thể phát hiện dữ liệu đã stale.

## 24. Kiểm thử lỗi, timeout và response

Dùng startTestBackend để khởi động backend test harness, supertest để gọi HTTP route và mock core services. Dùng MSW để intercept outbound HTTP; registerMswTestHooks giúp reset handler và từ chối request không có mock.

Ví dụ test lỗi upstream:

~~~ts
import { registerMswTestHooks } from '@backstage/backend-test-utils';
import { http, HttpResponse } from 'msw';
import { setupServer } from 'msw/node';

describe('deployment provider errors', () => {
  const worker = setupServer();
  registerMswTestHooks(worker);

  it('maps upstream unavailable to a safe plugin error', async () => {
    worker.use(
      http.get(
        'https://argocd.sandbox.example.test/api/applications/payments',
        () => HttpResponse.json(
          { message: 'upstream internal detail' },
          { status: 503 },
        ),
      ),
    );

    // Gọi service/plugin thật và xác minh error type/status contract.
  });
});
~~~

Ma trận test nên có:

- Input thiếu/sai định dạng → 400, không gọi upstream.
- User chưa xác thực → 401; user không có quyền → 403.
- Resource không tồn tại → 404.
- Trạng thái xung đột → 409.
- Upstream 401/403/404/429/5xx → map đúng theo domain.
- Upstream timeout/network failure → lỗi có thể điều tra, không treo request.
- Response JSON sai schema → không trả payload không hợp lệ.
- Log có request ID và error type nhưng không chứa token.
- Rate limit kích hoạt đúng ở ngưỡng cấu hình.

Với timeout test, dùng fake timers hoặc MSW handler có delay có kiểm soát. Không dùng sleep dài không ổn định. Kiểm tra request đã bị abort và test không còn timer/socket mở sau khi kết thúc.

## 25. Troubleshooting

| Hiện tượng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| Mọi lỗi đều trả 500 | Lỗi domain bị bọc thành Error hoặc middleware không nhận diện | Dùng error type chuẩn, giữ cause, test status thực tế |
| Client nhận raw stack trace | Error response hoặc custom middleware lộ stack | Dùng response an toàn, kiểm tra serializeError và production config |
| Request treo khi upstream down | Không có outbound timeout hoặc cancellation | Dùng AbortSignal/HTTP client timeout |
| Retry làm upstream quá tải | Retry không giới hạn hoặc lồng nhiều tầng | Giới hạn attempts, backoff+jitter và deadline tổng |
| Request bị timeout ở ingress trước backend | Timeout chain không đồng bộ | So sánh client, ingress, root server và upstream budgets |
| Log không nối được frontend/backend | Thiếu request ID hoặc mỗi tầng tạo ID mới | Propagate correlation ID đã validate |
| Log có token hoặc payload | Ghi nguyên headers/body/error object | Redact và log field allowlist |
| Không biết lỗi từ dependency nào | Log không có upstream/operation field | Thêm structured metadata |
| 401 từ upstream dù Backstage user đăng nhập | Service credential của plugin sai/hết hạn | Kiểm tra secret và upstream service account |
| 403 bị trả nhầm cho user | Plugin chuyển nguyên status upstream | Phân biệt lỗi credential backend với quyền user |
| Rate limit không nhất quán giữa replicas | Store mặc định chỉ ở memory từng instance | Dùng shared store và trust proxy đúng |
| Job nền chạy quá lâu | Task timeout không hủy HTTP/DB call | Thêm cancellation/deadline cho từng dependency |
| Response schema thay đổi ngoài dự kiến | Trả raw upstream object | Dùng DTO, runtime validation và contract tests |

Thứ tự điều tra nên là **HTTP status/response → request ID → plugin log → dependency log → timeout budget → auth/permission → upstream response → database/query**. Ghi lại thời điểm, route, request ID và môi trường để tái hiện.

## 26. Bài thực hành

Xây dựng và vận hành backend plugin deployment cho DEVOPS_BACKSTAGE:

1. Tạo route GET /api/deployment/status và validate entityRef.
2. Dùng InputError, NotFoundError, NotAllowedError và ServiceUnavailableError đúng ngữ nghĩa.
3. Gọi Argo CD test endpoint với outbound timeout 5 giây.
4. Dùng ResponseError.fromResponse để đọc lỗi upstream và map lỗi theo domain.
5. Chuẩn hóa response DTO với data và meta.requestId.
6. Tạo request ID, gắn vào child logger và response header.
7. Thử upstream 404, 401, 429, 503 và timeout.
8. Cấu hình rate limit riêng cho plugin deployment.
9. Kiểm tra log không chứa token hoặc Authorization header.
10. Viết backend test bằng startTestBackend/supertest và mock upstream bằng MSW.
11. Kiểm tra status code, response schema, cancellation và error propagation.
12. Đo latency p95 với dataset giả lập và xác định dependency chậm.
13. Thử restart backend khi có request đang chạy và xác nhận shutdown/drain theo cấu hình.
14. Ghi lại runbook xử lý lỗi và tiêu chí alert.

Bảng ghi nhận:

| Hạng mục | Kết quả cần xác nhận | Ghi nhận |
| --- | --- | --- |
| Error taxonomy | Lỗi input/authz/not-found/dependency được phân loại đúng | ... |
| HTTP mapping | Status code khớp error contract | ... |
| Upstream handling | Response lỗi không lộ raw payload | ... |
| Timeout | Outbound request bị hủy đúng deadline | ... |
| Retry | Chỉ retry request an toàn, có giới hạn | ... |
| Logging | Có request ID, plugin ID, operation và duration | ... |
| Redaction | Không log credential hoặc dữ liệu nhạy cảm | ... |
| Rate limiting | Ngưỡng theo plugin hoạt động đúng | ... |
| Response DTO | Schema ổn định và đã validate | ... |
| Tests | Unit, integration, MSW và timeout tests pass | ... |

## 27. Checklist production

- [ ] Route validate path/query/body trước khi gọi database hoặc upstream.
- [ ] Authentication và authorization được thực thi ở backend.
- [ ] Domain errors dùng các error types chuẩn của @backstage/errors.
- [ ] Unexpected errors giữ cause và được chuyển tới error middleware.
- [ ] HTTP status phản ánh đúng lỗi; không trả 200 cho lỗi nghiệp vụ.
- [ ] Error response không chứa stack trace, secret, SQL hoặc raw upstream body.
- [ ] Outbound HTTP có timeout và hỗ trợ cancellation.
- [ ] Database/query và background task có deadline phù hợp.
- [ ] Tổng timeout budget nhỏ hơn hoặc tương thích với client/ingress budget.
- [ ] Retry có giới hạn, backoff+jitter và chỉ áp dụng cho thao tác an toàn.
- [ ] Rate limit được cấu hình theo mức tải; multi-instance dùng shared store khi cần.
- [ ] backend.trustProxy chỉ bật khi request đi qua proxy tin cậy.
- [ ] Logger Service được dùng với level phù hợp và metadata có cấu trúc.
- [ ] Request/correlation ID nối được log giữa frontend, backend và upstream.
- [ ] Log không chứa token, cookie, Authorization header hoặc payload nhạy cảm.
- [ ] Metrics theo dõi latency, error rate, timeout, dependency và rate limit.
- [ ] Response DTO có schema ổn định, pagination và timestamp rõ ràng.
- [ ] Scheduled task có retry, checkpoint, timeout và trạng thái lần chạy.
- [ ] Tests bao phủ error mapping, timeout, cancellation, rate limit và response contract.
- [ ] Có runbook, alert owner và quy trình xử lý dependency outage.

Người học hoàn thành chủ đề **Plugin backend — Quản lý lỗi, timeout, log và dữ liệu phản hồi** khi có thể phân loại lỗi theo domain, chuyển lỗi thành HTTP response an toàn, đặt timeout đúng tầng, kiểm soát retry/rate limit, ghi log có cấu trúc và thiết kế response DTO ổn định. Đây là nền tảng để **DEVOPS_BACKSTAGE** vận hành backend plugins có khả năng chẩn đoán, chống lỗi dây chuyền và bảo vệ thông tin khi tích hợp Catalog, Argo CD, CI/CD cùng các hệ thống nội bộ.

## Tài liệu tham khảo

- [Backstage — Error Handling](https://backstage.io/docs/common-libraries/errors/)
- [Backstage — HTTP Router Service](https://backstage.io/docs/backend-system/core-services/http-router/)
- [Backstage — Root HTTP Router Service](https://backstage.io/docs/backend-system/core-services/root-http-router/)
- [Backstage — Logger Service](https://backstage.io/docs/backend-system/core-services/logger/)
- [Backstage — Root Logger Service](https://backstage.io/docs/backend-system/core-services/root-logger/)
- [Backstage — HTTP Auth Service](https://backstage.io/docs/backend-system/core-services/http-auth/)
- [Backstage — Testing Backend Plugins and Modules](https://backstage.io/docs/backend-system/building-plugins-and-modules/testing/)
- [Backstage — New Backend System](https://backstage.io/docs/plugins/new-backend-system/)
- [Node.js — HTTP Server API](https://nodejs.org/api/http.html)
- [MDN — AbortSignal.timeout()](https://developer.mozilla.org/en-US/docs/Web/API/AbortSignal/timeout_static)
