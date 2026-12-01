# Theo dõi health endpoint và các phụ thuộc quan trọng

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Phân biệt liveness, readiness và startup probe.
- Xác định health endpoint có sẵn trong Backstage backend mới.
- Cấu hình Kubernetes probes cho Backstage.
- Phân loại dependency theo mức độ quan trọng đối với khả năng phục vụ request.
- Thiết kế health check cho PostgreSQL, cache, identity provider, SCM và dịch vụ CI/CD.
- Tùy biến Root Health Service khi cần đánh giá dependency riêng.
- Tránh biến health check thành nguồn tạo tải hoặc gây restart dây chuyền.
- Theo dõi metrics, traces và structured logs bằng OpenTelemetry.
- Thiết lập alert và runbook để xử lý lỗi dependency.

## 1. Vì sao cần theo dõi health endpoint?

Backstage là developer portal kết nối nhiều hệ thống: Software Catalog, PostgreSQL, identity provider, Git provider, CI/CD, container registry, object storage và các plugin nội bộ. Một instance có thể vẫn chạy process Node.js nhưng một số chức năng đã không thể phục vụ người dùng.

Ví dụ:

- Backend process còn sống nhưng không kết nối được PostgreSQL.
- Catalog vẫn nhận request nhưng ingestion queue bị backlog.
- Trang entity mở được nhưng không tải được TechDocs từ object storage.
- Plugin CI/CD trả lỗi vì API token hết hạn.
- Sign-in mới thất bại do identity provider không phản hồi.
- Một dependency chậm khiến connection pool cạn và các request khác bị timeout.

Health endpoint giúp orchestrator biết instance có thể nhận traffic hay cần được khởi động lại. Monitoring bổ sung thông tin về dependency, latency, lỗi và backlog để người vận hành tìm nguyên nhân.

Trong **DEVOPS_BACKSTAGE**, cần theo dõi đồng thời sức khỏe của portal và các tích hợp DevOps. Một endpoint trả HTTP 200 không có nghĩa tất cả chức năng của developer portal đều hoạt động tốt.

## 2. Phân biệt liveness, readiness và startup

Ba loại probe có mục đích khác nhau:

| Probe | Câu hỏi | Khi thất bại |
| --- | --- | --- |
| Liveness | Process còn hoạt động và không bị kẹt nghiêm trọng? | Orchestrator có thể restart container |
| Readiness | Instance hiện có thể nhận request mới? | Orchestrator ngừng gửi traffic tới instance |
| Startup | Ứng dụng đã hoàn tất khởi động chưa? | Orchestrator tiếp tục chờ; chưa áp dụng liveness/readiness |

### 2.1. Liveness

Liveness phản ánh khả năng sống của process. Endpoint nên kiểm tra những điều kiện cục bộ, nhanh và ổn định như:

- HTTP server còn phản hồi.
- Event loop không bị treo đến mức không xử lý được request.
- Backend chưa rơi vào trạng thái shutdown.

Không nên để liveness phụ thuộc trực tiếp vào PostgreSQL, Git provider hoặc CI/CD API. Nếu PostgreSQL tạm thời mất kết nối, restart tất cả Backstage replicas thường không giải quyết được nguyên nhân; ngược lại, restart liên tục có thể làm hệ thống phục hồi chậm hơn.

### 2.2. Readiness

Readiness cho biết instance có thể nhận traffic hay không. Có thể xét các dependency thực sự cần để phục vụ những request cốt lõi.

Ví dụ:

- PostgreSQL là dependency bắt buộc đối với backend cần đọc/ghi dữ liệu.
- Identity provider có thể cần cho luồng đăng nhập mới, nhưng không nhất thiết phải làm toàn bộ portal ngừng nhận request nếu session hiện tại vẫn hoạt động.
- Git provider có thể ảnh hưởng Catalog refresh hoặc đọc source, nhưng không nhất thiết làm trang Catalog đã có dữ liệu ngừng phục vụ.
- CI/CD API có thể làm plugin deployment suy giảm, nhưng các plugin Catalog và TechDocs vẫn hoạt động.

Vì vậy, cần xác định rõ dependency nào thực sự làm instance không thể phục vụ request cốt lõi. Nếu một tích hợp chỉ ảnh hưởng một plugin, nên hiển thị trạng thái degraded của plugin đó thay vì đánh dấu toàn bộ backend không ready.

### 2.3. Startup

Startup probe cho phép ứng dụng có thời gian khởi động dài mà không bị liveness probe restart quá sớm. Khi startup probe chưa thành công, Kubernetes chưa chạy readiness và liveness probe cho container đó.

Với Backstage, có thể dùng endpoint liveness làm startup probe vì mục đích là chờ HTTP backend bắt đầu hoạt động. Sau khi startup thành công, readiness mới quyết định instance có thể nhận traffic.

## 3. Health endpoint có sẵn trong Backstage

Với New Backend System từ Backstage v1.29.0, Root Health Service cung cấp hai endpoint tại root HTTP router:

| Endpoint | Mục đích |
| --- | --- |
| `/.backstage/health/v1/readiness` | Kiểm tra backend đã sẵn sàng phục vụ traffic |
| `/.backstage/health/v1/liveness` | Kiểm tra backend process còn hoạt động |

Ví dụ gọi endpoint:

~~~bash
curl -i http://localhost:7007/.backstage/health/v1/readiness
curl -i http://localhost:7007/.backstage/health/v1/liveness
~~~

Root Health Service trả về HTTP status và JSON payload theo implementation đang dùng. Mặc định, root HTTP router expose các route này. Có thể thay implementation bằng cách cung cấp service factory cho `coreServices.rootHealth`. [Root Health Service](https://backstage.io/docs/backend-system/core-services/root-health/)

**Không giả định rằng endpoint mặc định tự động kiểm tra mọi hệ thống bên ngoài.** Nó phản ánh trạng thái backend services theo implementation của Root Health Service. Nếu tổ chức cần kiểm tra một dependency riêng như database hoặc cache, hãy cấu hình health service phù hợp hoặc tạo endpoint dependency health riêng.

### 3.1. Phân biệt phiên bản backend

| Backend | Cách health check |
| --- | --- |
| New Backend từ v1.29.0 | Dùng Root Health Service với readiness/liveness endpoints |
| New Backend trước v1.29.0 | Có thể cần tự đăng ký route health check |
| Legacy Backend | Có thể có route `/healthcheck` hoặc route do ứng dụng tự tạo |

Không copy endpoint của legacy backend sang ứng dụng mới mà không kiểm tra phiên bản và backend system. [Observability — Health Checks](https://backstage.io/docs/plugins/observability/)

## 4. Cấu hình Kubernetes probes

Ví dụ deployment cho Backstage New Backend:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: backstage
spec:
  replicas: 3
  selector:
    matchLabels:
      app: backstage
  template:
    metadata:
      labels:
        app: backstage
    spec:
      containers:
        - name: backstage
          image: registry.example.internal/platform/backstage:1.0.0
          ports:
            - name: http
              containerPort: 7007
          startupProbe:
            httpGet:
              path: /.backstage/health/v1/liveness
              port: http
            periodSeconds: 10
            timeoutSeconds: 2
            failureThreshold: 30
          readinessProbe:
            httpGet:
              path: /.backstage/health/v1/readiness
              port: http
            periodSeconds: 10
            timeoutSeconds: 2
            failureThreshold: 3
          livenessProbe:
            httpGet:
              path: /.backstage/health/v1/liveness
              port: http
            periodSeconds: 20
            timeoutSeconds: 2
            failureThreshold: 3
~~~

Các giá trị trong ví dụ chỉ là điểm khởi đầu. Hãy đo startup duration và latency thực tế của Backstage trước khi chọn timeout, period và failure threshold.

### 4.1. Hiểu các tham số probe

| Tham số | Ý nghĩa |
| --- | --- |
| `periodSeconds` | Khoảng cách giữa các lần probe |
| `timeoutSeconds` | Thời gian tối đa chờ một lần probe |
| `failureThreshold` | Số lần lỗi liên tiếp trước khi probe bị coi là thất bại |
| `successThreshold` | Số lần thành công liên tiếp cần có để phục hồi readiness |
| `initialDelaySeconds` | Thời gian chờ trước lần probe đầu tiên nếu không dùng startup probe |

Startup probe nên có ngưỡng đủ lớn để bao phủ thời gian khởi động bình thường và các biến động có thể dự đoán. Nếu quá ngắn, container có thể bị restart trước khi backend hoàn tất khởi tạo plugin hoặc database connection.

### 4.2. Readiness và liveness không nên dùng cùng logic

Một dependency bị lỗi có thể làm readiness fail nhưng không nên làm liveness fail. Ví dụ, PostgreSQL tạm thời không phản hồi:

- Readiness có thể chuyển sang unhealthy nếu instance không thể phục vụ các request quan trọng.
- Liveness vẫn healthy vì process còn hoạt động và có thể phục hồi khi database trở lại.
- Monitoring phát cảnh báo database connection failure và latency.

Nếu cả readiness và liveness cùng kiểm tra PostgreSQL, Kubernetes có thể restart tất cả replicas trong lúc database đang gặp sự cố, tạo ra restart storm.

## 5. Phân loại các dependency quan trọng

Không phải mọi tích hợp đều có cùng mức độ quan trọng. Hãy lập dependency inventory theo chức năng:

| Dependency | Chức năng bị ảnh hưởng | Vai trò đối với readiness |
| --- | --- | --- |
| PostgreSQL | Catalog, plugin state, auth/session hoặc dữ liệu backend | Thường là critical nếu backend không thể phục vụ khi database mất |
| Cache | Tăng tốc request, cache hoặc coordination tùy plugin | Critical chỉ khi plugin không có fallback an toàn |
| Identity provider | Đăng nhập và làm mới identity | Thường theo dõi riêng; cân nhắc tác động đến session hiện có |
| Git provider / SCM | Catalog ingestion, đọc source, TechDocs source | Thường degraded theo chức năng tích hợp |
| CI/CD API | Build status, deployment action | Degraded cho plugin CI/CD |
| Object storage | TechDocs, file hoặc artifact | Degraded cho chức năng cần storage |
| Search engine | Search experience | Degraded cho search; Catalog có thể vẫn hoạt động |
| Metrics/trace collector | Xuất telemetry | Thường không làm readiness fail; tránh mất telemetry khiến portal ngừng phục vụ |

### 5.1. Tạo dependency inventory

Với mỗi dependency, ghi lại:

- Tên dịch vụ và owner.
- Plugin hoặc chức năng Backstage sử dụng.
- Protocol, host và port.
- Cơ chế xác thực.
- Timeout và retry policy.
- Mức độ critical.
- Fallback khi dependency lỗi.
- Metric cần theo dõi.
- Runbook xử lý.

Ví dụ:

| Dependency | Criticality | Timeout mục tiêu | Fallback |
| --- | --- | --- | --- |
| PostgreSQL primary | Critical | 500–1000 ms cho health query | Không nhận request ghi; readiness fail nếu không thể phục vụ |
| SCM API | Feature-critical | 1–3 s theo API call | Dùng dữ liệu Catalog hiện có, báo ingestion stale |
| CI/CD API | Feature-critical | 2–5 s theo API call | Hiển thị trạng thái gần nhất và cảnh báo stale |
| TechDocs object storage | Feature-critical | 1–3 s theo request | Trả lỗi riêng cho TechDocs |
| OTLP collector | Observability | Bounded async export | Buffer/drop theo cấu hình; không block request chính |

Các con số là ví dụ để thiết kế SLO; cần điều chỉnh theo latency, network và SLA của từng hệ thống.

## 6. Kiểm tra dependency có giới hạn

Health check cần nhanh, có timeout và tránh tạo tải lớn lên dependency.

### 6.1. PostgreSQL

Một database check thường dùng truy vấn nhẹ như `SELECT 1` qua connection pool hiện có. Không chạy migration, full table scan hoặc truy vấn nghiệp vụ nặng trong health endpoint.

Khi đánh giá PostgreSQL, theo dõi thêm:

- Khả năng acquire connection từ pool.
- Query latency.
- Active/idle connections.
- Connection acquisition timeout.
- Database availability và failover state.
- Transaction errors và lock waits.

Một health query thành công không chứng minh database còn đủ dung lượng, replica đã đồng bộ hoặc mọi query nghiệp vụ đều hoạt động tốt. Cần metrics và alert chuyên biệt cho các tình trạng đó.

### 6.2. Cache

Nếu cache chỉ là lớp tăng tốc, mất cache có thể làm latency tăng nhưng không nhất thiết khiến toàn bộ portal unavailable. Nếu plugin dùng cache cho coordination hoặc trạng thái bắt buộc, hãy xác định rõ mức độ ảnh hưởng và fallback trước khi đưa vào readiness.

Tránh flush cache hoặc chạy lệnh tốn kém trong probe. Dùng lệnh ping nhẹ hoặc kiểm tra client state theo khả năng của hệ thống cache.

### 6.3. SCM và CI/CD APIs

Không gọi Git provider hoặc CI/CD API liên tục mỗi lần Kubernetes probe chạy. Việc đó có thể tạo hàng chục request mỗi phút từ nhiều replicas, tiêu hao rate limit và làm tăng áp lực lên upstream khi hệ thống đang gặp sự cố.

Thay vào đó:

- Dùng periodic health monitor với chu kỳ hợp lý.
- Cache kết quả gần nhất và timestamp.
- Theo dõi latency, timeout và HTTP error rate của request nghiệp vụ.
- Hiển thị trạng thái riêng của plugin.
- Giữ dữ liệu gần nhất nếu sản phẩm cho phép stale read.

### 6.4. Identity provider

Kiểm tra khả năng đăng nhập mới hoặc token exchange là một synthetic check riêng, có tài khoản test và quyền tối thiểu. Không thực hiện OAuth login đầy đủ trong mỗi readiness probe.

Theo dõi token refresh failures, discovery endpoint availability và authentication error rate. Không ghi token hoặc credential vào log.

## 7. Tùy biến Root Health Service

New Backend cho phép thay implementation của Root Health Service thông qua service factory. Interface cung cấp hai phương thức:

- `getLiveness()` trả HTTP status và payload cho liveness.
- `getReadiness()` trả HTTP status và payload cho readiness.

Ví dụ skeleton:

~~~ts
import {
  coreServices,
  createServiceFactory,
  type RootHealthService,
} from '@backstage/backend-plugin-api';
import { createBackend } from '@backstage/backend-defaults';

class PortalRootHealthService implements RootHealthService {
  async getLiveness() {
    return {
      status: 200,
      payload: { status: 'ok' },
    };
  }

  async getReadiness() {
    const checks = await checkCriticalDependencies();
    const ready = checks.every(check => check.status === 'ok');

    return {
      status: ready ? 200 : 503,
      payload: {
        status: ready ? 'ok' : 'not_ready',
        checks,
      },
    };
  }
}

const backend = createBackend();

backend.add(
  createServiceFactory({
    service: coreServices.rootHealth,
    deps: {},
    async factory() {
      return new PortalRootHealthService();
    },
  }),
);
~~~

`checkCriticalDependencies` là adapter do ứng dụng triển khai, không phải API có sẵn của Backstage. Hãy cung cấp cho nó các client/health checker được quản lý bởi ứng dụng, đặt timeout và giới hạn số dependency được kiểm tra. Không tạo connection mới hoặc gọi nhiều API bên ngoài không giới hạn trong mỗi probe.

### 7.1. Giới hạn thời gian probe

Mỗi checker nên có timeout độc lập. Ví dụ pseudocode:

~~~ts
type CheckResult = {
  name: string;
  status: 'ok' | 'error';
  durationMs: number;
};

async function runCheck(
  name: string,
  check: (signal: AbortSignal) => Promise<void>,
): Promise<CheckResult> {
  const startedAt = Date.now();
  const controller = new AbortController();
  let timeout: NodeJS.Timeout | undefined;
  const timeoutPromise = new Promise<never>((_resolve, reject) => {
    timeout = setTimeout(() => {
      controller.abort();
      reject(new Error('Dependency check timed out'));
    }, 800);
  });

  try {
    await Promise.race([check(controller.signal), timeoutPromise]);
    return {
      name,
      status: 'ok',
      durationMs: Date.now() - startedAt,
    };
  } catch {
    return {
      name,
      status: 'error',
      durationMs: Date.now() - startedAt,
    };
  } finally {
    if (timeout) {
      clearTimeout(timeout);
    }
  }
}
~~~

Checker phải tôn trọng AbortSignal hoặc tự cấu hình timeout ở driver/API client. AbortController không tự hủy một thư viện không hỗ trợ cancellation. Nếu checker không thể bị hủy, cần giới hạn concurrency và dùng circuit breaker/cache để tránh các lời gọi bị treo tích lũy.

### 7.2. Cấu trúc payload có ích

Payload readiness nên cho operator biết dependency nào đang lỗi mà không tiết lộ secret:

~~~json
{
  "status": "not_ready",
  "checks": [
    {
      "name": "postgres",
      "status": "ok",
      "durationMs": 12
    },
    {
      "name": "catalog-storage",
      "status": "error",
      "durationMs": 801
    }
  ]
}
~~~

Không trả hostname nội bộ, connection string, token, stack trace hoặc thông tin hạ tầng nhạy cảm ra health endpoint công khai. Có thể giữ chi tiết trong structured logs và metrics có kiểm soát truy cập.

## 8. Custom endpoint cho dependency health

Nếu không muốn thay toàn bộ Root Health Service, có thể tạo một endpoint riêng cho trạng thái dependency. Dùng root HTTP router để đăng ký route ở root:

~~~ts
import {
  coreServices,
  createBackendPlugin,
} from '@backstage/backend-plugin-api';

export const dependencyHealthPlugin = createBackendPlugin({
  pluginId: 'dependency-health',
  register(env) {
    env.registerInit({
      deps: {
        rootHttpRouter: coreServices.rootHttpRouter,
      },
      async init({ rootHttpRouter }) {
        rootHttpRouter.use('/health/dependencies', async (_req, res) => {
          try {
            const checks = await checkCriticalDependencies();
            const healthy = checks.every(check => check.status === 'ok');

            res.status(healthy ? 200 : 503).json({
              status: healthy ? 'ok' : 'degraded',
              checks,
            });
          } catch {
            res.status(503).json({ status: 'error' });
          }
        });
      },
    });
  },
});
~~~

Đây là skeleton; hàm kiểm tra dependency cần được triển khai và inject phù hợp. Nếu dùng endpoint cho Kubernetes readiness, phải bảo đảm plugin được đăng ký trước khi probe bắt đầu và đường dẫn không xung đột với route khác.

Health endpoint cần được bảo vệ theo kiến trúc mạng. Nếu cho phép unauthenticated để Kubernetes hoặc load balancer gọi, chỉ trả dữ liệu tối thiểu và giới hạn truy cập bằng network policy, security group hoặc ingress rule. Root Health mặc định không nên trở thành endpoint công khai hiển thị thông tin chi tiết.

## 9. Cấu hình header nhận diện health endpoint

Root HTTP router hỗ trợ thêm response headers cho health check thông qua cấu hình:

~~~yaml
backend:
  health:
    headers:
      service-name: backstage-production
      x-envoy-upstream-healthchecked-cluster: backstage
~~~

Header định danh hữu ích trong môi trường có nhiều service, reverse proxy hoặc Envoy. Nó giúp xác nhận probe đang chạm đúng service mong muốn thay vì nhầm route hoặc upstream khác. [Root Health Service — Custom Headers](https://backstage.io/docs/backend-system/core-services/root-health/)

## 10. Theo dõi metrics, traces và logs

Health endpoint cho biết trạng thái tại thời điểm probe. Để chẩn đoán nguyên nhân, cần kết hợp ba tín hiệu:

| Signal | Trả lời câu hỏi |
| --- | --- |
| Metrics | Hệ thống đang chậm hoặc lỗi ở mức nào? |
| Traces | Request đi qua những plugin và dependency nào? |
| Logs | Sự kiện hoặc lỗi cụ thể đã xảy ra là gì? |

Backstage hỗ trợ OpenTelemetry trên backend. Có thể export metrics tới Prometheus và traces qua OTLP tới Jaeger hoặc collector tương thích. [Setup OpenTelemetry](https://backstage.io/docs/tutorials/setup-opentelemetry/)

### 10.1. Cài OpenTelemetry packages

Ví dụ cài dependencies trong backend package:

~~~bash
yarn --cwd packages/backend add \
  @opentelemetry/api \
  @opentelemetry/sdk-node \
  @opentelemetry/auto-instrumentations-node \
  @opentelemetry/exporter-prometheus \
  @opentelemetry/exporter-trace-otlp-http
~~~

### 10.2. Khởi tạo SDK trước khi import backend

Tạo `packages/backend/src/instrumentation.js`:

~~~js
const { isMainThread } = require('node:worker_threads');

if (isMainThread) {
  const { NodeSDK } = require('@opentelemetry/sdk-node');
  const {
    getNodeAutoInstrumentations,
  } = require('@opentelemetry/auto-instrumentations-node');
  const {
    PrometheusExporter,
  } = require('@opentelemetry/exporter-prometheus');
  const {
    OTLPTraceExporter,
  } = require('@opentelemetry/exporter-trace-otlp-http');

  const prometheusExporter = new PrometheusExporter({
    host: '0.0.0.0',
  });

  const traceExporter = new OTLPTraceExporter({
    url: 'http://otel-collector:4318/v1/traces',
  });

  const sdk = new NodeSDK({
    metricReaders: [prometheusExporter],
    traceExporter,
    instrumentations: [getNodeAutoInstrumentations()],
  });

  sdk.start();
}
~~~

Nạp instrumentation trước khi backend import các thư viện cần instrument. Ví dụ trong `packages/backend/package.json`:

~~~json
{
  "scripts": {
    "start": "backstage-cli package start --require ./src/instrumentation.js"
  }
}
~~~

Prometheus exporter mặc định chỉ listen trên localhost; ví dụ dùng `0.0.0.0` để Prometheus ở container/host khác scrape được. Nếu bật trên mọi network interface, cần giới hạn truy cập bằng Kubernetes Service, NetworkPolicy hoặc firewall. Không expose metrics endpoint ra Internet. [Setup OpenTelemetry](https://backstage.io/docs/tutorials/setup-opentelemetry/)

## 11. Chọn metrics cần theo dõi

Các plugin Backstage phát ra metrics cho hoạt động và hiệu năng. Tên metric cụ thể có thể thay đổi theo plugin và phiên bản.

Ví dụ được tài liệu monitoring Backstage nêu:

| Metric | Ý nghĩa | Dấu hiệu cần theo dõi |
| --- | --- | --- |
| `catalog_entities_count` | Tổng số entity trong Catalog | Sụt giảm bất thường hoặc tăng ngoài dự kiến |
| `catalog.processed.entities.count` | Số entity đã xử lý | Ingestion không tiến triển |
| `catalog.processing.duration` | Thời gian xử lý entity | Thời gian xử lý tăng |
| `scaffolder.task.count` | Số Scaffolder tasks | Lượng task tăng hoặc thất bại |
| `scaffolder.task.duration` | Thời gian chạy task | Task chậm hoặc backlog |

Ngoài metric của Backstage, nên theo dõi:

- HTTP request rate, error rate và latency theo route/plugin.
- PostgreSQL connection pool usage, query latency và connection errors.
- Cache hit ratio, timeout và connection count.
- Outbound request latency/error rate tới SCM, CI/CD và identity provider.
- Catalog processing backlog và stale entities.
- Scaffolder task queue depth và failure rate.
- Event loop lag, CPU, memory, heap và garbage collection.
- OTLP exporter queue/drop và collector availability.

Tránh label cardinality quá cao như user ID, entity ref hoặc raw URL trên metric. Dùng trace/log để lưu chi tiết theo request; metric chỉ nên dùng label có tập giá trị giới hạn.

## 12. Dùng traces để tìm dependency chậm

Một request mở trang entity có thể gọi:

1. Catalog API để lấy entity.
2. Plugin CI/CD để lấy build status.
3. Plugin Kubernetes để lấy deployment state.
4. TechDocs backend để lấy metadata tài liệu.

Trace giúp thấy thời gian ở từng span, xác định dependency nào làm request chậm hoặc lỗi. Khi instrument:

- Propagate trace context qua HTTP calls khi upstream hỗ trợ.
- Gắn plugin name và operation name.
- Record exception và status của span.
- Không đưa token, password hoặc dữ liệu nhạy cảm vào span attributes.
- Dùng sampling phù hợp để tránh tăng chi phí và dung lượng telemetry.

Tracing Service của Backstage hiện được đánh dấu alpha trong Backend System; kiểm tra version và API stability trước khi dùng cho plugin production. Có thể dùng OpenTelemetry auto-instrumentation và API chuẩn khi chưa cần service abstraction mới. [Tracing Service](https://backstage.io/docs/backend-system/core-services/tracing/)

## 13. Structured logs và correlation

Backend mới cung cấp logger service theo plugin và root logger. Log nên có context đủ để tìm request liên quan:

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
        const taskLogger = logger.child({
          component: 'deployment-refresh',
          entityRef: 'component:default/orders-api',
        });

        taskLogger.info('Refreshing deployment status');
      },
    });
  },
});
~~~

Đây là ví dụ về structured logging; không log access token, connection string hoặc toàn bộ request body. Hãy dùng trace ID hoặc request ID để liên kết log với distributed trace nếu instrumentation cung cấp context tương ứng.

Backstage backend mặc định phát structured JSON logs ra stdout. Các field như service, plugin, level và message giúp hệ thống log aggregation phân loại theo plugin. [Monitoring your deployment](https://backstage.io/docs/golden-path/deployment/monitoring/)

## 14. Thiết kế alert theo triệu chứng

Không tạo alert chỉ vì một probe đơn lẻ thất bại. Dùng cửa sổ thời gian, số lần liên tiếp và tín hiệu bổ sung để giảm cảnh báo giả.

| Triệu chứng | Signal | Hành động |
| --- | --- | --- |
| Tất cả replicas NotReady | Readiness và dependency metrics | Kiểm tra PostgreSQL, startup và network |
| Container restart liên tục | Liveness failure, restart count | Kiểm tra event loop, OOM và crash logs |
| Catalog cập nhật chậm | Processing duration/backlog | Kiểm tra SCM, database và scheduler |
| Scaffolder task tăng thời gian | Task duration và queue | Kiểm tra worker, SCM API và task steps |
| Plugin CI/CD degraded | Outbound API errors | Kiểm tra token, rate limit và upstream status |
| TechDocs không tải | Object storage latency/error | Kiểm tra credentials, bucket và network |
| Login thất bại tăng | Auth error rate | Kiểm tra identity provider và token refresh |
| Backend latency tăng | HTTP p95/p99 và traces | Tìm plugin hoặc dependency span chậm |

### 14.1. Gợi ý SLO

Đặt SLO theo trải nghiệm người dùng thay vì chỉ theo trạng thái process:

- Tỷ lệ request thành công của Catalog API.
- p95/p99 latency cho trang entity.
- Tỷ lệ Scaffolder task hoàn tất trong thời gian mục tiêu.
- Tỷ lệ TechDocs page load thành công.
- Thời gian Catalog xử lý một thay đổi SCM.
- Tỷ lệ login thành công.

Mỗi SLO cần service owner, measurement window, error budget và runbook. Đừng dùng một SLO duy nhất cho mọi plugin nếu dependency và mức độ quan trọng khác nhau.

## 15. Troubleshooting health và dependency

| Triệu chứng | Nguyên nhân thường gặp | Cách kiểm tra |
| --- | --- | --- |
| Readiness trả 503 | Backend service hoặc critical dependency chưa sẵn sàng | Xem payload health và logs |
| Liveness trả 503 | Process/backend lifecycle lỗi hoặc custom liveness check quá chặt | Kiểm tra crash, event loop và shutdown |
| Readiness fail khi SCM down | SCM bị đưa vào global readiness dù chỉ ảnh hưởng một plugin | Xem lại criticality và tách plugin health |
| Container restart khi PostgreSQL down | Liveness đang phụ thuộc database | Chuyển database check sang readiness/monitoring |
| Probe timeout | Timeout thấp hoặc health check làm truy vấn nặng | Đo probe latency, giảm query cost và đặt timeout |
| Tất cả replicas probe fail cùng lúc | Dependency dùng chung hoặc network outage | Kiểm tra dependency central và network |
| Catalog stale nhưng readiness healthy | Readiness không kiểm tra ingestion freshness | Theo dõi Catalog processing metrics và last-success timestamp |
| Metrics không xuất hiện | SDK khởi tạo quá muộn hoặc exporter sai endpoint | Kiểm tra instrumentation preload và exporter logs |
| Prometheus không scrape được | Exporter chỉ listen localhost hoặc network bị chặn | Kiểm tra bind address, port và NetworkPolicy |
| Trace thiếu span outbound | Context không được propagate hoặc client chưa instrument | Kiểm tra HTTP instrumentation và propagator |
| Health endpoint lộ thông tin nội bộ | Payload trả host, stack hoặc config nhạy cảm | Rút gọn payload và giới hạn network access |

## 16. Checklist production

Trước khi triển khai Backstage:

- [ ] Xác định backend system và phiên bản health endpoints.
- [ ] Dùng readiness và liveness đúng mục đích.
- [ ] Có startup probe nếu thời gian khởi động dài.
- [ ] Liveness không phụ thuộc external services.
- [ ] Readiness chỉ kiểm tra dependency thực sự critical.
- [ ] Dependency checks có timeout và concurrency limit.
- [ ] Không tạo connection hoặc request tốn kém mỗi lần probe.
- [ ] Có dashboard metrics cho Catalog, Scaffolder và backend runtime.
- [ ] Có traces để phân tích request chậm qua nhiều plugin.
- [ ] Structured logs có plugin/component context và không chứa secrets.
- [ ] Metrics endpoint không public.
- [ ] Health payload không lộ thông tin nội bộ.
- [ ] Có alert, owner và runbook cho dependency quan trọng.
- [ ] Đã diễn tập database outage, SCM outage và identity provider outage.

## 17. Quy trình triển khai tham khảo

1. **Kiểm tra backend version:** xác định New Backend hay Legacy Backend và endpoint tương ứng.
2. **Thiết lập probes:** cấu hình startup, readiness và liveness trong Kubernetes.
3. **Lập dependency inventory:** liệt kê database, cache, identity, SCM, CI/CD, storage và search.
4. **Phân loại criticality:** xác định dependency nào ảnh hưởng toàn instance và dependency nào chỉ ảnh hưởng một plugin.
5. **Thiết kế checks:** dùng query/API nhẹ, timeout, cache và concurrency limit.
6. **Tùy biến health service:** chỉ override Root Health Service khi cần logic bổ sung.
7. **Bật telemetry:** cấu hình OpenTelemetry SDK, metrics exporter và trace exporter.
8. **Chuẩn hóa logs:** thêm plugin/component context và correlation IDs.
9. **Tạo dashboard:** theo dõi health, dependency latency, errors, backlog và resource usage.
10. **Thiết lập alert:** gắn owner, threshold, SLO và runbook.
11. **Diễn tập sự cố:** thử mất database, cache, SCM, CI/CD và object storage.

## 18. Bài tập thực hành

### Bài tập A — Cấu hình health probes

Backstage New Backend chạy trên Kubernetes với 3 replicas.

Yêu cầu:

1. Cấu hình startup probe dùng liveness endpoint.
2. Cấu hình readiness và liveness endpoint riêng.
3. Giải thích khi nào Kubernetes restart container và khi nào chỉ ngừng gửi traffic.
4. Chọn failure threshold dựa trên startup time thực tế.

### Bài tập B — Phân loại dependency

Portal sử dụng PostgreSQL, Redis, GitHub, Jenkins, Keycloak và S3-compatible storage.

Yêu cầu:

1. Phân loại dependency critical và feature-critical.
2. Xác định dependency nào được đưa vào global readiness.
3. Đề xuất fallback khi GitHub hoặc Jenkins không phản hồi.
4. Xác định metrics và alert cho từng dependency.

### Bài tập C — Tùy biến readiness

Ứng dụng cần kiểm tra PostgreSQL và cache trước khi nhận traffic.

Yêu cầu:

1. Triển khai Root Health Service custom hoặc dependency health endpoint.
2. Giới hạn timeout cho mỗi checker.
3. Trả HTTP 503 khi dependency critical không sẵn sàng.
4. Không để lỗi SCM làm liveness fail.

### Bài tập D — Bật OpenTelemetry

Backstage backend chưa xuất metrics hoặc traces.

Yêu cầu:

1. Cài OpenTelemetry Node SDK và exporters.
2. Nạp instrumentation trước backend startup.
3. Export metrics tới Prometheus và traces tới OTLP collector.
4. Bảo vệ metrics endpoint bằng network policy.
5. Kiểm tra metric Catalog và Scaffolder.

### Bài tập E — Diễn tập sự cố dependency

Giả lập PostgreSQL outage và CI/CD API outage.

Yêu cầu:

1. Quan sát readiness, liveness và restart count.
2. Xác nhận PostgreSQL outage không gây restart storm.
3. Xác nhận CI/CD outage chỉ làm chức năng CI/CD degraded nếu các chức năng cốt lõi còn hoạt động.
4. Dùng metrics, traces và logs để xác định nguyên nhân.
5. Viết runbook phục hồi và tiêu chí đóng incident.

## 19. Ghi nhớ

Health endpoint và dependency monitoring có hai nhiệm vụ khác nhau. Liveness xác nhận process còn hoạt động; readiness xác nhận instance có thể nhận traffic; startup probe dành thời gian cho ứng dụng khởi động. Backstage New Backend từ v1.29 cung cấp Root Health Service với readiness và liveness endpoints.

Hãy phân loại dependency theo ảnh hưởng thực tế. Chỉ đưa dependency bắt buộc vào global readiness; theo dõi các tích hợp còn lại bằng plugin health, metrics, traces và logs. Probe cần nhanh, có timeout và không tạo tải lớn. Kết hợp health checks với OpenTelemetry, alert và runbook để phát hiện sớm sự cố mà không gây restart dây chuyền.

## Tài liệu chính thức để đối chiếu

- [Backstage Root Health Service](https://backstage.io/docs/backend-system/core-services/root-health/)
- [Backstage Monitoring your deployment](https://backstage.io/docs/golden-path/deployment/monitoring/)
- [Backstage Setup OpenTelemetry](https://backstage.io/docs/tutorials/setup-opentelemetry/)
- [Backstage Observability — Health Checks](https://backstage.io/docs/plugins/observability/)
- [Backstage Root HTTP Router](https://backstage.io/docs/backend-system/core-services/root-http-router/)
- [Backstage Metrics Service](https://backstage.io/docs/backend-system/core-services/metrics/)
- [Backstage Tracing Service](https://backstage.io/docs/backend-system/core-services/tracing/)
- [Kubernetes Liveness, Readiness and Startup Probes](https://kubernetes.io/docs/concepts/configuration/liveness-readiness-startup-probes/)
