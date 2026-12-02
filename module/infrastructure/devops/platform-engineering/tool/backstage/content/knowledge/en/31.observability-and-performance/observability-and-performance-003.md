# Tích hợp metrics hoặc tracing qua cơ chế hỗ trợ của phiên bản

Trong module `DEVOPS_BACKSTAGE`, portal là một ứng dụng phân tán gồm frontend, backend, Catalog, TechDocs, identity provider và nhiều plugin tích hợp với hệ thống bên ngoài. Khi portal chậm hoặc một plugin lỗi, chỉ xem log ứng dụng thường không đủ để xác định request bị chậm ở frontend, Backstage backend, database, Kubernetes API hay dịch vụ CI/CD. Metrics cho biết xu hướng và mức độ ảnh hưởng; tracing cho thấy đường đi của một request qua các thành phần.

Bài học này hướng dẫn lựa chọn cách tích hợp observability phù hợp với phiên bản Backstage đang chạy. Trọng tâm là sử dụng cơ chế telemetry được phiên bản hoặc runtime hỗ trợ, ưu tiên OpenTelemetry cho metrics và distributed tracing, xuất dữ liệu qua OpenTelemetry Collector và kết nối với hệ thống quan sát hiện có. Bài cũng trình bày cách đo các luồng Catalog/TechDocs/plugin, đặt dashboard và alert, kiểm tra hiệu năng, bảo vệ dữ liệu telemetry và xác minh integration sau khi triển khai.

## 1. Kết quả cần đạt

Sau bài học, bạn có thể:

- Phân biệt metrics, traces và logs, hiểu mỗi loại trả lời câu hỏi nào.
- Kiểm tra phiên bản Backstage, Node.js và package để chọn cơ chế telemetry tương thích.
- Phân biệt API/service observability do phiên bản Backstage cung cấp với instrumentation ở runtime.
- Tích hợp OpenTelemetry SDK vào Backstage backend theo cách khởi tạo trước khi tải ứng dụng.
- Xuất metrics và traces qua OTLP tới OpenTelemetry Collector.
- Tạo metric và span tùy chỉnh cho plugin mà không phụ thuộc implementation nội bộ.
- Đo request rate, error rate, latency, Catalog processing, TechDocs và dependency calls.
- Xây dashboard, SLI/SLO và alert có ngưỡng phù hợp.
- Kiểm thử sampling, context propagation, shutdown flush và bảo vệ dữ liệu nhạy cảm.

## 2. Metrics, tracing và logs bổ sung cho nhau

| Loại telemetry | Câu hỏi chính | Ví dụ trong Backstage |
|---|---|---|
| Metrics | Sự cố xảy ra thường xuyên đến mức nào? Xu hướng đang tăng hay giảm? | Request rate, p95 latency, 5xx rate, event loop lag, Catalog refresh failures |
| Traces | Một request cụ thể đã đi qua những thành phần nào và chậm ở đâu? | Browser → Backstage backend → Catalog service → database hoặc Kubernetes API |
| Logs | Điều gì đã xảy ra tại một thời điểm cụ thể? | Plugin timeout, Catalog processing error, permission denial, TechDocs publish failure |

Metrics thích hợp cho dashboard và alert vì có thể tổng hợp theo thời gian. Traces giúp phân rã latency theo từng span. Logs cung cấp chi tiết sự kiện và thông báo lỗi. Khi có thể, liên kết log với `trace_id` và `span_id` để chuyển từ một spike trên dashboard sang request cụ thể.

### 2.1. Các tín hiệu quan trọng của Developer Portal

- **Availability:** tỷ lệ request thành công tới backend và các route quan trọng.
- **Latency:** thời gian xử lý request, p50/p95/p99 và thời gian phụ thuộc bên ngoài.
- **Traffic:** request/second, số session hoặc lượng tác vụ theo plugin.
- **Errors:** HTTP 4xx/5xx, timeout, exception frontend và lỗi background task.
- **Saturation:** CPU, memory, event loop delay, database pool, queue và connection limit.
- **Freshness:** độ trễ Catalog refresh, TechDocs build/publish và đồng bộ dữ liệu từ provider.

Không dùng một chỉ số “portal healthy” duy nhất để thay thế các tín hiệu này. Backend có thể trả 200 nhưng Catalog data đã stale; trang có thể render nhưng một plugin quan trọng liên tục timeout.

## 3. Xác định cơ chế observability được phiên bản hỗ trợ

Backstage được phát hành qua nhiều package và có thay đổi theo thời gian ở backend system, plugin API, frontend system và cấu hình. Không giả định mọi phiên bản đều có cùng một metrics service hoặc tracing API tích hợp sẵn. Trước khi chọn cách làm, xác minh đúng phiên bản của ứng dụng và package.

### 3.1. Kiểm kê phiên bản

Trong repository Backstage, ghi nhận:

- Version của Backstage app, backend và package `@backstage/*` liên quan.
- Node.js version và cách khởi động backend trong container/CI.
- Backend system đang dùng và cách đăng ký plugin.
- Các package observability/OpenTelemetry đã có trong dependency tree.
- Cơ chế logging, health checks, metrics endpoint hoặc tracing hiện tại của tổ chức.
- Runtime hỗ trợ Node preload bằng `--import` hay cơ chế bootstrap tương ứng.

Ví dụ lệnh kiểm tra dependency:

```bash
node --version
yarn --version
yarn why @backstage/backend-defaults
yarn why @backstage/backend-plugin-api
yarn why @opentelemetry/api
yarn why @opentelemetry/sdk-node
```

Nếu workspace dùng npm hoặc pnpm, dùng lệnh tương ứng. Xem `package.json`, lockfile và release notes của đúng version; không nâng một package OpenTelemetry riêng lẻ lên major khác với các package cùng bộ.

### 3.2. Chọn đường tích hợp

| Đường tích hợp | Khi nên dùng | Việc cần xác minh |
|---|---|---|
| Cơ chế telemetry được Backstage distribution/version cung cấp | Tổ chức đang dùng bản Backstage hoặc nền tảng nội bộ có hướng dẫn metrics/tracing chính thức | API/config schema, mức ổn định, exporter và compatibility của đúng release |
| OpenTelemetry SDK tại Node runtime | Backend chạy Node.js và cần instrument HTTP, database hoặc dependency call | Node version, preload order, package compatibility và OTLP endpoint |
| OpenTelemetry API trong plugin nội bộ | Cần metric/span nghiệp vụ cho thao tác của plugin | SDK/provider đã được khởi tạo; API import là public package export |
| Instrumentation tại ingress/service mesh | Cần đo traffic mạng mà không sửa ứng dụng | Khả năng gắn trace context, giới hạn quan sát và thiếu business span |

Nếu phiên bản có cơ chế observability chính thức, ưu tiên cách đó và theo migration guide. Nếu không, có thể instrument Node backend bằng OpenTelemetry runtime. Không tự tạo một `coreServices.metrics`, `coreServices.tracing` hoặc import module private khi package/version không công bố API đó.

### 3.3. Kiểm tra API trước khi dùng

Với mọi package hoặc service API được đề xuất:

1. Kiểm tra package version trong lockfile.
2. Đọc tài liệu/release notes của đúng version.
3. Xác minh API nằm trong package exports công khai.
4. Kiểm tra API stability/deprecation và peer dependencies.
5. Viết một thử nghiệm nhỏ trên staging trước khi đưa vào plugin dùng chung.

Tên config key, backend extension và package exports có thể thay đổi giữa các release. Đừng copy một cấu hình từ Backstage version khác rồi coi là contract ổn định.

## 4. Kiến trúc OpenTelemetry tham khảo

Một kiến trúc phổ biến cho Backstage backend:

```mermaid
flowchart LR
    A[Browser / Frontend] --> B[Ingress / Gateway]
    B --> C[Backstage Backend on Node.js]
    C --> D[Catalog / TechDocs / Plugins]
    C --> E[Database / Git Provider / Kubernetes API]
    C --> F[OpenTelemetry SDK]
    F -->|OTLP metrics + traces| G[OpenTelemetry Collector]
    G --> H[Prometheus / Metrics backend]
    G --> I[Tempo / Jaeger / Trace backend]
    C --> J[Structured Logs]
    J --> K[Log backend]
```

Luồng chính:

1. SDK khởi tạo provider cho metrics và traces trong process Node.
2. Instrumentation thu thập HTTP/database/dependency spans; plugin có thể thêm metric/span nghiệp vụ.
3. SDK export telemetry bằng OTLP.
4. OpenTelemetry Collector nhận, batch, xử lý và chuyển tiếp dữ liệu.
5. Metrics backend lưu time series; tracing backend lưu trace; log backend lưu log có thể liên kết trace.
6. Dashboard và alert dùng metrics; điều tra chi tiết dùng trace và logs.

Collector tạo một ranh giới vận hành hữu ích: ứng dụng chỉ cần biết OTLP endpoint; cấu hình sampling, routing, batching và exporter có thể quản lý tập trung. Không để mỗi plugin tự gửi trực tiếp tới một vendor khác nhau nếu tổ chức đã có telemetry gateway.

## 5. Tích hợp OpenTelemetry vào Backstage backend

Ví dụ dưới đây minh họa Node.js backend dùng OpenTelemetry SDK và OTLP. Đây là cách tích hợp ở runtime, không phải một Backstage core API có sẵn trong mọi phiên bản.

### 5.1. Cài package tương thích

Một bộ package thường dùng:

```bash
yarn --cwd packages/backend add \
  @opentelemetry/api \
  @opentelemetry/sdk-node \
  @opentelemetry/auto-instrumentations-node \
  @opentelemetry/exporter-trace-otlp-http \
  @opentelemetry/exporter-metrics-otlp-http \
  @opentelemetry/sdk-metrics
```

Các package phải dùng version tương thích với nhau và với Node.js runtime. Pin version trong manifest/lockfile, kiểm tra peer dependencies và test trên đúng Node image production. Nếu Backstage distribution đã tích hợp OpenTelemetry, không cài thêm SDK thứ hai trong cùng process; hai provider competing có thể làm metric/span không được export như mong đợi.

### 5.2. Tạo bootstrap file

Tạo file runtime `otel-bootstrap.mjs` trong backend package hoặc đường dẫn được đóng gói vào container:

```javascript
import { NodeSDK } from '@opentelemetry/sdk-node';
import { getNodeAutoInstrumentations } from '@opentelemetry/auto-instrumentations-node';
import { OTLPTraceExporter } from '@opentelemetry/exporter-trace-otlp-http';
import { OTLPMetricExporter } from '@opentelemetry/exporter-metrics-otlp-http';
import { PeriodicExportingMetricReader } from '@opentelemetry/sdk-metrics';

const sdk = new NodeSDK({
  traceExporter: new OTLPTraceExporter(),
  metricReader: new PeriodicExportingMetricReader({
    exporter: new OTLPMetricExporter(),
    exportIntervalMillis: 30000,
  }),
  instrumentations: [
    getNodeAutoInstrumentations({
      '@opentelemetry/instrumentation-fs': {
        enabled: false,
      },
    }),
  ],
});

sdk.start();

const shutdownTelemetry = async () => {
  try {
    await sdk.shutdown();
  } catch (error) {
    process.stderr.write(`OpenTelemetry shutdown failed: ${String(error)}\n`);
  }
};

process.once('SIGTERM', () => void shutdownTelemetry());
process.once('SIGINT', () => void shutdownTelemetry());
```

Đoạn code giả định package versions hỗ trợ các exports đã import. Nếu phiên bản SDK có API khác, dùng tài liệu package và ví dụ tương ứng; không sửa bằng cách import file nội bộ. Có thể bật/tắt từng instrumentation theo nhu cầu để giảm overhead và tránh thu thập dữ liệu không cần thiết.

### 5.3. Khởi tạo instrumentation trước ứng dụng

Auto-instrumentation cần được đăng ký trước khi các thư viện HTTP/database được tải để có thể patch đúng module. Cách ít xâm lấn là dùng Node preload nếu Node version/runtime hỗ trợ:

```bash
export NODE_OPTIONS="--import=/app/otel-bootstrap.mjs"
# Sau đó chạy lệnh start backend hiện có của image/workspace.
```

Trong container production, cấu hình `NODE_OPTIONS` ở deployment environment hoặc entrypoint; đường dẫn phải tồn tại trong image. Xác minh `node --help` của runtime hỗ trợ `--import`. Nếu Backstage launcher của tổ chức có bootstrap hook chính thức, ưu tiên hook được tài liệu hóa. Không đặt telemetry bootstrap sau khi backend đã import plugin modules.

### 5.4. Cấu hình service identity và OTLP endpoint

Ví dụ environment variables:

```bash
OTEL_SERVICE_NAME=backstage-backend
OTEL_RESOURCE_ATTRIBUTES=service.namespace=developer-platform,deployment.environment=production,service.version=1.25.0
OTEL_EXPORTER_OTLP_ENDPOINT=http://otel-collector.observability.svc:4318
OTEL_EXPORTER_OTLP_PROTOCOL=http/protobuf
OTEL_TRACES_SAMPLER=parentbased_traceidratio
OTEL_TRACES_SAMPLER_ARG=0.10
```

Giá trị version chỉ là ví dụ. `OTEL_SERVICE_NAME` nên ổn định giữa các replica của cùng service; `service.version` thay đổi theo release. Không đưa token vào resource attributes. Nếu Collector yêu cầu authentication hoặc TLS, cấu hình header/CA/credential theo môi trường và secret manager; không chuyển OTLP qua mạng không tin cậy dưới dạng plaintext.

Sampling 10% là ví dụ cho traffic bình thường. Chọn tỷ lệ dựa trên throughput, chi phí và yêu cầu điều tra. Head sampling có thể bỏ qua trace lỗi trước khi biết kết quả; nếu cần giữ trace lỗi, cân nhắc tail sampling tại Collector và kiểm thử memory/capacity của collector.

## 6. Cấu hình OpenTelemetry Collector

Collector nhận OTLP, batch dữ liệu và chuyển traces tới trace backend, metrics tới Prometheus exporter. Ví dụ cấu hình khái niệm:

```yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317
      http:
        endpoint: 0.0.0.0:4318

processors:
  batch: {}

exporters:
  prometheus:
    endpoint: 0.0.0.0:9464
  otlp/tempo:
    endpoint: tempo.observability.svc:4317
    tls:
      ca_file: /etc/otel/certs/ca.crt

service:
  pipelines:
    metrics:
      receivers: [otlp]
      processors: [batch]
      exporters: [prometheus]
    traces:
      receivers: [otlp]
      processors: [batch]
      exporters: [otlp/tempo]
```

Endpoint và TLS CA phải khớp trace backend thật. Collector component names và cấu hình có thể thay đổi theo bản phát hành Collector; validate config bằng binary/container đúng version trước khi deploy. Trong production, bổ sung memory limiter, retry/queue phù hợp, health check, resource limits và bảo vệ endpoint receiver khỏi truy cập ngoài phạm vi.

Prometheus có thể scrape endpoint exporter của Collector:

```yaml
scrape_configs:
  - job_name: otel-collector
    static_configs:
      - targets: ['otel-collector.observability.svc:9464']
```

Endpoint scrape chỉ nên được mở trong mạng observability được kiểm soát. Không expose receiver/metrics port ra Internet.

## 7. Tạo metrics tùy chỉnh cho Backstage plugin

Auto-instrumentation đo hoạt động hạ tầng và thư viện phổ biến. Plugin nghiệp vụ vẫn cần metric có ý nghĩa với người vận hành, ví dụ số lần lookup entity hoặc thời gian đồng bộ dữ liệu từ provider.

### 7.1. Counter và histogram

Ví dụ dùng OpenTelemetry API trong backend plugin:

```typescript
import { metrics } from '@opentelemetry/api';
import { performance } from 'node:perf_hooks';

const meter = metrics.getMeter('backstage.plugin.catalog-extension');

const lookupCounter = meter.createCounter('catalog_lookup', {
  description: 'Number of catalog lookups performed by the plugin',
});

const lookupDuration = meter.createHistogram('catalog_lookup_duration_seconds', {
  description: 'Duration of catalog lookup operations',
  unit: 's',
});

export async function lookupEntity(entityRef: string) {
  const startedAt = performance.now();
  let result = 'success';

  try {
    return await catalogClient.getEntityByRef(entityRef);
  } catch (error) {
    result = 'error';
    throw error;
  } finally {
    lookupCounter.add(1, { result });
    lookupDuration.record((performance.now() - startedAt) / 1000, {
      result,
      operation: 'entity_lookup',
    });
  }
}
```

Ví dụ minh họa; `catalogClient` là dependency do plugin cung cấp. Metric API tạo no-op instrument nếu provider chưa được cấu hình, vì vậy phải xác minh SDK/provider đã khởi tạo trước khi đánh giá metric có được export hay không.

### 7.2. Chọn label có cardinality thấp

Nên dùng label như:

- `plugin`: catalog, techdocs, kubernetes.
- `operation`: entity_lookup, docs_render, cluster_query.
- `result`: success, error, timeout.
- `status_class`: 2xx, 4xx, 5xx.

Không dùng `user_id`, email, token, raw URL, request ID hoặc entity name tự do làm metric label. Những giá trị này có thể tạo hàng triệu time series, tăng chi phí và có nguy cơ lộ dữ liệu. Nếu cần định danh request/entity cụ thể, dùng trace/log có kiểm soát và retention phù hợp.

### 7.3. Đặt tên metric ổn định

- Counter thường dùng hậu tố `_total` hoặc naming convention của backend.
- Duration nên đo bằng giây và dùng histogram để tính percentile.
- Tên metric mô tả đơn vị và hành vi; không gắn release number vào tên.
- Document metric, unit, label và owner.
- Không tạo metric mới cho mọi entity hoặc mọi route nếu label có thể dùng giá trị phân loại hữu hạn.

Exporter có thể chuẩn hóa tên metric/label khi chuyển OTLP sang Prometheus. Kiểm tra endpoint `/metrics` thực tế để dùng đúng tên trong dashboard/query.

## 8. Thêm tracing cho plugin và dependency call

Tracing giúp phân rã một thao tác thành các span có parent-child relationship. Auto-instrumentation có thể tạo span cho HTTP client/server và thư viện được hỗ trợ; plugin nên thêm span nghiệp vụ cho các bước không được tự động instrument.

```typescript
import {
  SpanStatusCode,
  trace,
} from '@opentelemetry/api';

const tracer = trace.getTracer('backstage.plugin.catalog-extension');

export async function refreshEntity(entityRef: string) {
  return tracer.startActiveSpan('catalog.refresh_entity', async span => {
    span.setAttribute('catalog.entity.kind', 'Component');
    span.setAttribute('catalog.operation', 'refresh');

    try {
      const entity = await catalogClient.getEntityByRef(entityRef);
      const result = await providerClient.refresh(entity);
      span.setAttribute('catalog.refresh.result', 'success');
      return result;
    } catch (error) {
      span.recordException(error as Error);
      span.setStatus({ code: SpanStatusCode.ERROR });
      throw error;
    } finally {
      span.end();
    }
  });
}
```

Không ghi token, email, nội dung Secret hoặc payload khách hàng vào span attribute. Nếu entityRef có thể tiết lộ thông tin nhạy cảm hoặc tạo cardinality lớn trong trace backend, cân nhắc chỉ ghi kind/operation và dùng trace ID để liên kết điều tra. Đặt span boundary quanh operation có ý nghĩa, tránh tạo span cho từng vòng lặp nhỏ.

### 8.1. Context propagation

W3C Trace Context dùng header `traceparent` và `tracestate` để truyền context giữa các service hỗ trợ chuẩn. Khi Backstage gọi Git provider, Kubernetes API hoặc service nội bộ, xác minh instrumentation có inject/extract context và downstream có giữ header. Một số external provider sẽ không trả trace context; khi đó trace có thể kết thúc ở outbound request span.

Không tự forward toàn bộ header từ browser vào hệ thống bên ngoài. Chỉ truyền header được cho phép qua proxy/gateway và tránh cho client bên ngoài điều khiển sampling/baggage theo cách có thể gây lạm dụng.

### 8.2. Correlate logs với traces

Structured log nên có `trace_id`, `span_id`, `service.name`, plugin/operation và request ID nội bộ nếu policy cho phép. Nếu log framework của Backstage chưa tự inject trace context trong phiên bản đang dùng, thêm correlation qua logger wrapper hoặc instrumentation được hỗ trợ; không patch logger private. Tránh ghi cùng một stack trace vào mọi span/log nếu gây bùng nổ dữ liệu.

## 9. Các metric nên theo dõi trong Backstage

| Khu vực | Metric/tín hiệu | Dùng để phát hiện |
|---|---|---|
| HTTP backend | Request count, duration histogram, 4xx/5xx, in-flight | API chậm hoặc lỗi tăng |
| Node runtime | CPU, RSS/heap, GC pause, event loop delay | Saturation, memory leak hoặc blocking event loop |
| Database | Query duration, pool active/idle/wait, connection errors | Query chậm, pool cạn hoặc DB unavailable |
| Catalog | Entity refresh duration, processing errors, ingestion backlog, stale age | Catalog không cập nhật hoặc processor lỗi |
| TechDocs | Generate/publish duration, failure count, serving 404/5xx | Docs build/publish/serve lỗi |
| Kubernetes plugin | Cluster API latency, timeout, forbidden/error count | RBAC/network/provider issue |
| Git/CI integrations | Provider request latency, rate limit, auth errors | API quota hoặc credential issue |
| Frontend | Page load, route transition, JS exceptions, failed chunks | UX chậm hoặc bundle lỗi |
| Identity | Login failures, session errors, permission denials | Auth/config regression |

Không phải mọi plugin phát sẵn mọi metric trên. Đây là danh mục cần kiểm kê: dùng metric built-in nếu phiên bản/plugin cung cấp, bổ sung instrumentation tùy chỉnh nếu cần và đánh dấu rõ metric nào là custom. Không giả định Catalog/TechDocs có sẵn tên metric giống nhau ở mọi release.

## 10. SLI, SLO và dashboard

Một portal nên đặt SLI theo user journey quan trọng, không chỉ theo process health.

Ví dụ:

| SLI | Định nghĩa | SLO minh họa |
|---|---|---|
| Backend availability | Tỷ lệ request tới API cốt lõi không trả lỗi server | 99,9% theo tháng |
| API latency | p95 latency của request Catalog query quan trọng | Dưới 500 ms trong giờ hoạt động bình thường |
| Catalog freshness | Tỷ lệ entity refresh trong khoảng SLA đã định | 95% entity source tự động refresh trong 30 phút |
| TechDocs availability | Tỷ lệ request đọc docs thành công | 99,9% |
| Login success | Tỷ lệ login hợp lệ hoàn tất | Theo SLO identity của tổ chức |

Các ngưỡng là ví dụ để khởi tạo thảo luận; hãy đo baseline, phân nhóm theo user journey và thống nhất mục tiêu với service owner. Không áp cùng ngưỡng latency cho mọi route vì query Catalog lớn và trang static docs có đặc tính khác nhau.

### 10.1. Dashboard tối thiểu

Dashboard tổng quan có thể gồm:

1. Availability và error rate của backend.
2. Request rate và p50/p95/p99 latency.
3. CPU, memory, event loop lag và restart count.
4. Database pool usage, query latency và connection failures.
5. Catalog refresh/processing backlog và age của entity stale.
6. TechDocs build/publish failures và serving errors.
7. Plugin dependency latency, timeout và rate limit.
8. Frontend JS exceptions, page load và failed asset requests.
9. Trace exemplars hoặc link từ metric tới trace tương ứng.

### 10.2. PromQL ví dụ

Với metric tùy chỉnh từ ví dụ ở phần trước, PromQL có thể tính error ratio:

```promql
sum(rate(catalog_lookup_total{result="error"}[5m]))
/
clamp_min(sum(rate(catalog_lookup_total[5m])), 1)
```

Ước lượng p95 duration từ histogram:

```promql
histogram_quantile(
  0.95,
  sum by (le) (
    rate(catalog_lookup_duration_seconds_bucket[5m])
  )
)
```

Tên metric cuối cùng phụ thuộc exporter và naming normalization. Kiểm tra endpoint Prometheus trước khi dùng query; không giả định `_bucket` hoặc label name nếu exporter đã đổi.

## 11. Alerting và incident triage

Alert nên phản ánh tác động tới developer và có hướng xử lý.

| Alert | Điều kiện ví dụ | Hành động đầu tiên |
|---|---|---|
| Backstage backend error rate high | 5xx ratio vượt ngưỡng trong nhiều cửa sổ liên tiếp | Xem trace lỗi, release gần nhất và dependency status |
| API latency degraded | p95 vượt SLO trong 10 phút | Phân rã span, DB pool và outbound call |
| Catalog refresh stale | Tỷ lệ entity quá hạn vượt threshold | Kiểm tra processor, source provider và scheduler backlog |
| TechDocs publish failures | Nhiều lần publish liên tiếp fail | Kiểm tra CI, publisher identity và storage |
| Event loop lag high | Delay vượt ngưỡng ổn định | Kiểm tra CPU-bound task, GC và synchronous work |
| Collector export failures | Queue/retry/drop tăng | Kiểm tra Collector capacity và downstream backend |

Tránh alert theo một spike ngắn không có ảnh hưởng. Dùng multi-window hoặc thời gian duy trì, phân biệt warning với page-worthy incident và ghi runbook link vào alert.

### 11.1. Quy trình điều tra request chậm

1. Dashboard cho biết route/plugin và thời điểm latency tăng.
2. Chọn exemplar/trace có latency cao.
3. Xác định span chiếm thời gian lớn: backend processing, DB, Git provider hay Kubernetes API.
4. Mở structured logs theo trace ID.
5. So sánh với release/config change và baseline.
6. Chọn hành động: rollback, giảm concurrency, tăng capacity hoặc sửa query/dependency.
7. Xác minh SLI phục hồi và ghi nhận root cause.

## 12. Đo hiệu năng và tìm bottleneck

Metrics và traces giúp định vị bottleneck trước khi tối ưu. Một quy trình thực tế:

### 12.1. Lập baseline

- Ghi version app/plugin, Node image và config.
- Dùng cùng dataset/fixture và số lượng entity gần production.
- Chạy warm-up trước khi đo.
- Đo p50/p95/p99, throughput, error rate, CPU, memory và DB pool.
- Tách thời gian cold start với steady state.
- Lặp lại nhiều lần và ghi môi trường test.

### 12.2. Phân biệt CPU, I/O và dependency bottleneck

| Dấu hiệu | Khả năng | Cách xác minh |
|---|---|---|
| CPU cao, event loop delay cao, span nội bộ dài | CPU-bound hoặc synchronous blocking | CPU profile, flame graph, tìm JSON transform/serialization lớn |
| CPU thấp nhưng request chậm, outbound span dài | I/O hoặc dependency chậm | Kiểm tra Git/Kubernetes/identity API latency và timeout |
| DB pool wait cao, query span dài | Query chậm hoặc pool cạn | Query plan, connection pool và lock wait |
| Heap tăng liên tục, GC pause tăng | Memory leak hoặc cache không giới hạn | Heap snapshot, allocation profile và cache cardinality |
| Chỉ một plugin chậm | Plugin-specific dependency/logic | So sánh span/metric theo plugin và operation |

Không tăng replica ngay khi thấy latency cao. Nếu bottleneck là database hoặc external rate limit, thêm replica có thể tăng tải và làm sự cố nặng hơn.

### 12.3. Kiểm thử tải có kiểm soát

Có thể dùng công cụ load test như k6 hoặc công cụ nội bộ. Chọn endpoint và user flow phù hợp, dùng token test có scope tối thiểu, không chạy test phá hoại trên production. Giới hạn VU/rate, đặt duration, kiểm tra error budget và dừng tự động khi backend/DB chạm hard threshold.

Ví dụ k6 đơn giản cho một API Catalog đã được cấu hình xác thực ở môi trường staging:

```javascript
import http from 'k6/http';
import { check, sleep } from 'k6';

export const options = {
  vus: 5,
  duration: '2m',
  thresholds: {
    http_req_failed: ['rate<0.01'],
    http_req_duration: ['p(95)<800'],
  },
};

export default function () {
  const response = http.get(
    `${__ENV.BACKSTAGE_URL}/api/catalog/entities/by-query?filter=kind=component`,
    {
      headers: {
        Authorization: `Bearer ${__ENV.BACKSTAGE_TEST_TOKEN}`,
      },
    },
  );

  check(response, {
    'catalog query returns 200': res => res.status === 200,
  });
  sleep(1);
}
```

Endpoint/filter có thể khác theo Catalog API version và auth setup. Chỉ dùng token test được cấp riêng; không ghi token vào script, source control hoặc kết quả test. Bắt đầu với tải thấp và tăng dần theo capacity đã phê duyệt.

## 13. Sampling, cardinality và chi phí telemetry

Observability có chi phí CPU, memory, network, storage và vận hành. Tăng telemetry vô hạn có thể làm hệ thống cần quan sát chậm hơn.

### 13.1. Sampling traces

- Head sampling quyết định sớm tại SDK; đơn giản và giảm lưu lượng.
- Parent-based sampling giữ quyết định sampling từ trace cha.
- Tail sampling tại Collector có thể giữ trace theo status/latency nhưng cần buffer và capacity.
- Giữ tỷ lệ cao hơn cho staging hoặc release canary nếu cần điều tra.
- Kiểm tra trace context khi request đi qua proxy/service mesh.

Sampling policy phải nhất quán theo kiến trúc. Nếu service đầu không sample nhưng downstream lại tự tạo trace mới, trace có thể bị đứt. Nếu mọi service sample độc lập, trace graph có thể thiếu span.

### 13.2. Metric cardinality

Mỗi tổ hợp label tạo một time series. Label có giá trị vô hạn như entity ID, user email, request ID hoặc URL đầy đủ sẽ làm cardinality tăng nhanh. Dùng enum/nhóm giá trị hữu hạn; thông tin chi tiết để ở trace/log theo policy.

### 13.3. Retention và data governance

- Metrics thường giữ lâu hơn traces chi tiết; chọn retention theo mục đích.
- Traces có thể chứa URL, headers hoặc exception; scrub dữ liệu nhạy cảm.
- Không capture request/response body mặc định.
- Không đưa access token, cookie, authorization header, password hoặc Secret vào telemetry.
- Giới hạn ai được xem trace/log và audit truy cập theo policy.
- Có retention/deletion policy phù hợp yêu cầu tổ chức và pháp lý.

## 14. Bảo vệ telemetry endpoint và credential

- OTLP receiver chỉ mở trong network nội bộ hoặc qua gateway xác thực.
- Bật TLS/mTLS giữa backend, Collector và exporter khi đi qua trust boundary.
- Dùng workload identity/secret manager cho credential; không commit token vào YAML.
- Giới hạn egress từ Backstage backend tới Collector và dependency cần thiết.
- Bảo vệ Prometheus scrape endpoint khỏi truy cập công khai.
- Phân tách telemetry theo environment/tenant nếu cần isolation.
- Không để frontend browser gửi telemetry trực tiếp tới endpoint nội bộ không xác thực.
- Áp dụng rate limit và payload size limit ở collector/gateway.

Frontend browser telemetry là một đường tích hợp riêng: cần đánh giá consent/privacy, CORS, CSP, sampling, user identifiers và khả năng gửi dữ liệu từ trình duyệt. Không bật browser instrumentation chỉ bằng cách tái sử dụng Node SDK của backend.

## 15. Kiểm thử tích hợp telemetry

### 15.1. Kiểm tra startup

1. Xác nhận Node runtime nhận được preload/bootstrap file.
2. Xác nhận SDK khởi tạo một lần trong mỗi process.
3. Kiểm tra backend vẫn start và health check pass khi Collector tạm thời unavailable theo policy retry.
4. Kiểm tra không có lỗi duplicate provider hoặc instrumentation registration.

### 15.2. Kiểm tra metrics

- Gửi request Catalog thành công và thất bại trong staging.
- Xác nhận counter tăng đúng label.
- Xác nhận histogram có observation và bucket.
- Kiểm tra metric xuất hiện ở Collector/Prometheus.
- Kiểm tra không có label chứa user ID, entity ID hoặc URL tùy ý.

### 15.3. Kiểm tra tracing

- Gọi một route có dependency call.
- Xác nhận server span và outbound span xuất hiện.
- Xác nhận parent-child relationship và trace ID liên tục.
- Tạo một lỗi thử nghiệm để xác nhận span status ERROR và exception được ghi an toàn.
- Kiểm tra trace có thể mở từ dashboard/exemplar hoặc tìm bằng service/operation.

### 15.4. Kiểm tra shutdown và mất kết nối

- Gửi SIGTERM trong staging và xác nhận SDK flush/shutdown trước khi process kết thúc theo grace period.
- Tạm ngắt Collector và quan sát retry/queue/drop behavior.
- Khôi phục Collector và xác nhận export tiếp tục.
- Đảm bảo telemetry failure không làm request nghiệp vụ fail nếu kiến trúc quy định telemetry là best-effort.
- Đặt timeout và giới hạn queue để không làm đầy memory khi downstream telemetry mất kết nối.

## 16. Runbook khi metrics hoặc tracing không xuất hiện

### A. Không có metrics và traces

1. Xác nhận đúng process có `NODE_OPTIONS`/bootstrap.
2. Kiểm tra bootstrap path có tồn tại trong container.
3. Xem log startup để phát hiện import/exporter error.
4. Xác nhận SDK chỉ khởi tạo một lần và provider được đăng ký trước khi app modules load.
5. Kiểm tra OTLP endpoint, protocol, DNS, TLS và network policy.
6. Kiểm tra Collector receiver/pipeline và exporter downstream.

### B. Có traces nhưng không có metrics

1. Kiểm tra `PeriodicExportingMetricReader` và metric exporter.
2. Xác nhận custom metric được record sau khi provider khởi tạo.
3. Kiểm tra Collector metrics pipeline và Prometheus exporter.
4. Kiểm tra scrape target, endpoint `/metrics` và metric name normalization.
5. Xem log exporter để tìm lỗi temporality/aggregation/version mismatch.

### C. Có metrics nhưng trace bị đứt

1. Kiểm tra auto-instrumentation có chạy trước thư viện cần instrument không.
2. Kiểm tra W3C `traceparent` qua proxy và outbound client.
3. Kiểm tra sampling decision và parent-based policy.
4. Xác minh downstream có hỗ trợ trace context không.
5. Bổ sung span tùy chỉnh tại ranh giới plugin nếu dependency không được auto-instrument.

### D. Telemetry làm tăng tải hoặc lộ dữ liệu

1. Giảm sampling hoặc tắt instrumentation không cần thiết.
2. Loại bỏ label cardinality cao và scrub attribute nhạy cảm.
3. Giới hạn batch/queue và kiểm tra Collector capacity.
4. Tắt capture body/header nhạy cảm.
5. Rà soát access policy, retention và audit.
6. Nếu có credential bị lộ, thu hồi/rotate credential và xử lý theo incident procedure.

## 17. Bài thực hành: đo độ trễ Catalog entity lookup

### Bối cảnh

Developer phản ánh trang entity đôi khi tải chậm. Team nghi ngờ plugin Catalog extension gọi backend và database mất nhiều thời gian, nhưng chưa có bằng chứng để phân biệt thời gian xử lý nội bộ với thời gian chờ dependency.

### Bước 1 — Thiết lập môi trường

1. Dùng Backstage staging với cùng plugin/version như production.
2. Cấu hình OpenTelemetry bootstrap và Collector theo hướng dẫn tương thích.
3. Đặt `OTEL_SERVICE_NAME=backstage-backend` và resource attributes cho staging.
4. Xác nhận metrics/traces đến backend quan sát.

### Bước 2 — Thêm metric

1. Tạo counter `catalog_lookup_total` với label `result`.
2. Tạo histogram `catalog_lookup_duration_seconds`.
3. Chỉ dùng label hữu hạn `result` và `operation`.
4. Xác nhận metric tăng khi lookup thành công và khi lookup lỗi.

### Bước 3 — Thêm trace span

1. Tạo span `catalog.refresh_entity` quanh thao tác nghiệp vụ.
2. Để auto-instrumentation tạo HTTP/database span nếu thư viện được hỗ trợ.
3. Ghi status/error và thời gian span.
4. Xác nhận không có token hoặc payload nhạy cảm trong attributes.

### Bước 4 — Tạo baseline

1. Chạy cùng một bộ request với tải thấp.
2. Ghi p50/p95/p99, error ratio, CPU, heap và DB pool.
3. Lưu trace đại diện cho request nhanh và chậm.

### Bước 5 — Tạo bottleneck có kiểm soát

Trong staging, thêm delay giả lập vào dependency mock hoặc dùng service test có latency cao. Không chèn delay vào dependency production. Chạy lại cùng tải và xác nhận histogram tăng, trace chỉ ra outbound span chiếm thời gian.

### Bước 6 — Khôi phục và nghiệm thu

1. Gỡ delay giả lập.
2. Xác nhận metric/trace trở về baseline.
3. Tạo dashboard panel và alert cho latency/error.
4. Viết runbook link từ alert tới trace query và dependency owner.
5. Ghi package versions, sampling policy và dashboard URL vào release notes nội bộ.

### Tiêu chí hoàn thành

| Hạng mục | Bằng chứng |
|---|---|
| Version compatibility | Package/runtime versions và API path được ghi nhận |
| SDK initialization | Bootstrap chạy trước Backstage backend và chỉ một provider active |
| Metrics | Counter/histogram được export và query được |
| Tracing | Trace có server span, plugin span và dependency span phù hợp |
| Correlation | Trace ID có thể liên kết tới structured logs |
| Performance | Baseline và test có delay được phân biệt bằng số liệu |
| Security | Không có token/PII; endpoint được giới hạn và TLS được cấu hình |
| Resilience | Collector unavailable không làm sập luồng nghiệp vụ; shutdown flush được kiểm tra |

## 18. Những sai lầm thường gặp

- **Giả định mọi Backstage version có cùng metrics/tracing service:** API/config có thể khác theo release.
- **Khởi tạo SDK sau khi import backend/plugin:** auto-instrumentation bỏ lỡ module đã load.
- **Cài hai OpenTelemetry SDK/provider:** telemetry trùng hoặc không được export nhất quán.
- **Chỉ instrument HTTP:** thiếu span nghiệp vụ và dependency quan trọng.
- **Dùng entity/user/request ID làm metric label:** cardinality và chi phí tăng đột biến.
- **Ghi token/header/body vào span:** rò rỉ credential và dữ liệu nhạy cảm.
- **Sampling quá thấp mà không có kế hoạch giữ trace lỗi:** khó điều tra sự cố hiếm.
- **Expose OTLP/Prometheus endpoint công khai:** tạo bề mặt tấn công và rò rỉ metadata.
- **Không flush khi shutdown:** mất telemetry cuối cùng lúc rollout/restart.
- **Alert theo process health duy nhất:** bỏ sót Catalog stale hoặc plugin quan trọng bị lỗi.
- **Tăng replica trước khi tìm bottleneck:** có thể làm DB/provider quá tải hơn.
- **Coi dashboard có dữ liệu là đã hoàn tất:** chưa chứng minh metric đúng, trace liên tục hoặc quyền truy cập an toàn.

## 19. Checklist trước khi đưa observability vào production

### Compatibility và bootstrap

- [ ] Backstage, Node.js và OpenTelemetry package versions đã được kiểm tra.
- [ ] Đường tích hợp được hỗ trợ bởi phiên bản hoặc runtime hiện tại.
- [ ] Không giả định service/API private là public contract.
- [ ] SDK/bootstrap chạy trước khi backend/plugin modules được tải.
- [ ] Chỉ có một provider/SDK owner trong process.

### Metrics và tracing

- [ ] Có request rate, error rate, latency và saturation.
- [ ] Có metric nghiệp vụ cho Catalog/TechDocs/plugin quan trọng.
- [ ] Có span cho operation và dependency quan trọng.
- [ ] Context propagation và sampling được kiểm tra.
- [ ] Label cardinality và metric naming được quản lý.
- [ ] Logs có trace correlation khi cơ chế phiên bản hỗ trợ.

### Collector và vận hành

- [ ] OTLP endpoint được bảo vệ bằng network policy và TLS/auth khi cần.
- [ ] Collector có batching, queue/retry, resource limit và health checks.
- [ ] Prometheus/trace backend có retention và capacity phù hợp.
- [ ] Có dashboard, SLI/SLO, alert và runbook.
- [ ] Shutdown flush và Collector outage đã được thử nghiệm.

### Security và privacy

- [ ] Không capture token, cookie, password, Secret hoặc body nhạy cảm.
- [ ] Không dùng PII/high-cardinality identifiers làm metric labels.
- [ ] Access tới dashboard/log/trace có kiểm soát và audit.
- [ ] Browser telemetry có privacy/CORS/CSP review riêng nếu bật.

Metrics và tracing giúp Backstage chuyển từ trạng thái “có vẻ chậm” sang bằng chứng về request, dependency và thành phần gây lỗi. Hãy bắt đầu bằng việc xác minh cơ chế được phiên bản hỗ trợ, khởi tạo instrumentation đúng thứ tự, gửi telemetry qua Collector và bổ sung metric/span nghiệp vụ ở ranh giới plugin. Khi dashboard, trace, logs và SLO cùng phản ánh đúng hành vi người dùng, platform team có thể phát hiện regression sớm, tối ưu đúng bottleneck và triển khai portal an toàn hơn.
