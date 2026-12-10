# Theo dõi lỗi tích hợp, độ trễ và trạng thái của luồng xử lý bất đồng bộ

## 1. Vì sao workflow bất đồng bộ cần observability?

Trong nền tảng học tập, một yêu cầu đăng ký khóa học có thể được tiếp nhận qua HTTP, lưu Enrollment, ghi event vào outbox, chuyển qua message broker, gọi payment provider rồi cập nhật trạng thái bằng một consumer khác. Request ban đầu có thể trả về trước khi toàn bộ workflow hoàn tất. Khi người học báo “đã thanh toán nhưng chưa thấy khóa học”, một dòng log của HTTP request không đủ để tìm nguyên nhân.

Observability giúp trả lời ba câu hỏi:

- **Điều gì đã xảy ra?** Log có cấu trúc và trace cho biết bước nào chạy, dependency nào lỗi và request/message liên quan.
- **Hệ thống đang hoạt động ra sao?** Metrics cho biết tỷ lệ lỗi, độ trễ, queue age, consumer lag và số workflow bị kẹt.
- **Một workflow cụ thể đang ở trạng thái nào?** Workflow state/read model cho biết đã hoàn tất, đang retry, đang bù trừ hay cần nhân viên xử lý.

Trong Clean Architecture, Domain không phụ thuộc logging SDK, tracing SDK hoặc vendor giám sát. Application sở hữu workflow state và các business identifier cần thiết; adapter/worker instrument lời gọi hạ tầng, phát telemetry và đưa context qua message boundary.

### Kết quả học tập

Sau bài này, người học có thể:

1. Phân biệt log, metric, trace và trạng thái nghiệp vụ của workflow.
2. Truyền correlation, causation và trace context qua message.
3. Đo queue age, processing latency, end-to-end duration và consumer lag.
4. Thiết kế log có cấu trúc mà không làm lộ dữ liệu nhạy cảm.
5. Theo dõi retry, outbox, dead-letter queue và workflow bị kẹt.
6. Đặt alert dựa trên SLO và điều kiện có thể hành động.
7. Kiểm thử telemetry và khả năng truy vết qua các adapter.

## 2. Phân biệt log, metric, trace và workflow state

| Tín hiệu | Trả lời câu hỏi | Dùng để |
| --- | --- | --- |
| Log | Sự kiện chi tiết nào vừa xảy ra? | Điều tra một lỗi hoặc một workflow |
| Metric | Mẫu số liệu tổng thể đang thay đổi thế nào? | Dashboard, SLO và cảnh báo |
| Trace | Một thao tác đi qua những service/span nào? | Tìm dependency chậm hoặc lỗi trong một hành trình |
| Workflow state | Quy trình nghiệp vụ đã đi đến bước nào? | Hiển thị tiến độ, retry, compensation và vận hành |

Không thay thế workflow state bằng log. Log có thể hết hạn hoặc bị lấy mẫu; trạng thái workflow phải được lưu bền vững nếu ứng dụng cần tiếp tục sau restart hoặc trả lời truy vấn tiến độ.

Ví dụ: trace cho thấy consumer gọi payment provider bị timeout; metric cho thấy tỷ lệ timeout tăng; log ghi error code và attempt; workflow state cho biết payment đang UNKNOWN và cần reconciliation. Mỗi tín hiệu giải quyết một phần khác nhau của vấn đề.

## 3. Thiết kế context để nối các bước bất đồng bộ

Một workflow có thể đi qua nhiều process và trace riêng. Hãy phân biệt các định danh:

| Identifier | Phạm vi |
| --- | --- |
| traceId | Một distributed trace; liên kết các span trong một lần thực thi được propagate |
| correlationId | Một hành trình nghiệp vụ cần được tìm xuyên qua nhiều request/message |
| causationId | ID của command/event trực tiếp gây ra message hiện tại |
| workflowId / sagaId | Định danh bản ghi tiến trình bền vững |
| eventId / messageId | Định danh một message để deduplicate |

Các ID này không thay thế nhau. Một workflow kéo dài nhiều giờ có thể tạo nhiều traceId khi worker xử lý các message ở những thời điểm khác nhau, nhưng vẫn giữ correlationId và workflowId ổn định.

Ví dụ envelope:

~~~ts
export type WorkflowMessage<T> = Readonly<{
  messageId: string;
  eventType: string;
  occurredAt: string;
  correlationId: string;
  causationId?: string;
  workflowId: string;
  traceparent?: string;
  data: T;
}>;
~~~

Khi tạo command tiếp theo, giữ correlationId và workflowId, đặt causationId bằng messageId vừa xử lý, tạo messageId mới và truyền trace context theo cơ chế propagation của OpenTelemetry/W3C Trace Context. Nếu một batch xử lý nhiều message độc lập, cân nhắc tạo span riêng hoặc span link thay vì gán tất cả thành một chuỗi parent-child giả.

Không đưa access token, session cookie, thông tin thẻ hoặc dữ liệu cá nhân không cần thiết vào envelope. ID có thể giúp truy vết nhưng vẫn phải tuân thủ phân quyền truy cập log/trace.

## 4. Đo độ trễ đúng vị trí

Một workflow bất đồng bộ có nhiều loại độ trễ:

| Chỉ số | Cách tính | Ý nghĩa |
| --- | --- | --- |
| Queue age | Thời điểm consumer bắt đầu trừ thời điểm message được enqueue | Message đã chờ bao lâu |
| Processing latency | Thời điểm handler kết thúc trừ thời điểm handler bắt đầu | Consumer xử lý mất bao lâu |
| Dependency latency | Thời điểm lời gọi ngoài kết thúc trừ thời điểm bắt đầu | Provider/database/broker chậm ở đâu |
| End-to-end duration | Thời điểm workflow đạt trạng thái đích trừ thời điểm bắt đầu | Người dùng phải chờ bao lâu |
| Consumer lag | Khoảng cách vị trí consumer với vị trí mới nhất của stream/partition | Consumer có theo kịp tốc độ message không |

Đừng dùng một metric tên latency cho tất cả. Queue age cao nhưng processing latency thấp thường gợi ý thiếu worker hoặc backlog; processing latency cao có thể do handler hoặc dependency chậm. End-to-end duration cao có thể do retry/backoff dù từng lần xử lý đều nhanh.

Theo dõi histogram và percentile như p50, p95, p99 thay vì chỉ nhìn average. Average có thể che giấu một nhóm nhỏ workflow bị treo rất lâu. Định nghĩa đơn vị, bucket và khoảng thời gian rõ ràng.

## 5. Log có cấu trúc cho từng bước

Log nên là record có field ổn định, không chỉ là câu text tự do. Ví dụ:

~~~json
{
  "level": "error",
  "event": "workflow.step.failed",
  "workflow_type": "course_registration",
  "workflow_id": "wf-8d21",
  "correlation_id": "corr-51a2",
  "step": "capture_payment",
  "dependency": "payment_provider",
  "attempt": 2,
  "error_code": "PROVIDER_TIMEOUT",
  "duration_ms": 1800
}
~~~

Các field hữu ích:

- workflow type, workflow ID và correlation ID.
- step, dependency, outcome và attempt.
- error code đã chuẩn hóa, duration và timestamp.
- traceId/spanId nếu logger tích hợp tracing context.

Log khi bắt đầu/hoàn tất chỉ ở các mốc có giá trị chẩn đoán. Tránh log toàn bộ payload mỗi lần retry; log quá nhiều vừa tốn chi phí vừa tăng nguy cơ lộ dữ liệu. Không ghi token, password, payment details, email hoặc request body đầy đủ nếu không có lý do và chính sách bảo vệ rõ ràng.

### 5.1. Logger là chi tiết adapter

Application có thể phát ra business event hoặc cập nhật workflow state. Logging SDK và định dạng JSON thuộc adapter. Một worker decorator có thể gắn context và log trước/sau handler mà không đưa logger vào mọi Domain Entity.

~~~ts
export interface StructuredLogger {
  info(event: string, fields: Record<string, unknown>): void;
  error(event: string, fields: Record<string, unknown>): void;
}

type SafeIntegrationCode =
  | "PROVIDER_TIMEOUT"
  | "PROVIDER_UNAVAILABLE"
  | "INVALID_PROVIDER_RESPONSE";

export class IntegrationError extends Error {
  constructor(readonly code: SafeIntegrationCode, message: string) {
    super(message);
  }
}

function toSafeErrorCode(error: unknown): string {
  if (error instanceof IntegrationError) return error.code;
  return "UNEXPECTED_INTEGRATION_ERROR";
}

function safeLog(write: () => void): void {
  try {
    write();
  } catch {
    // Telemetry failure must not replace the workflow result/error.
  }
}

export async function runWorkflowStep<T>(
  logger: StructuredLogger,
  context: {
    workflowId: string;
    correlationId: string;
    workflowType: string;
  },
  step: string,
  action: () => Promise<T>,
): Promise<T> {
  const startedAt = performance.now();
  safeLog(() => logger.info("workflow.step.started", {
    ...context, step,
  }));

  try {
    const result = await action();
    safeLog(() => logger.info("workflow.step.completed", {
      ...context,
      step,
      durationMs: performance.now() - startedAt,
    }));
    return result;
  } catch (error) {
    safeLog(() => logger.error("workflow.step.failed", {
      ...context,
      step,
      durationMs: performance.now() - startedAt,
      errorCode: toSafeErrorCode(error),
    }));
    throw error;
  }
}
~~~

Đây là decorator minh họa ở worker/adapter. toSafeErrorCode ánh xạ lỗi sang mã đã kiểm soát; không log trực tiếp message tùy ý từ provider vì message có thể chứa dữ liệu nhạy cảm. safeLog ngăn lỗi của logger che mất kết quả nghiệp vụ. Dùng đồng hồ monotonic như performance.now() để đo duration, vì đồng hồ hệ thống có thể được chỉnh trong lúc xử lý.

## 6. Trace qua message broker và dependency ngoài

Một distributed trace hữu ích cho thấy quan hệ giữa producer, broker và consumer:

~~~mermaid
sequenceDiagram
  participant API as HTTP Adapter
  participant APP as Application
  participant DB as Database / Outbox
  participant W as Outbox Worker
  participant B as Broker
  participant C as Consumer
  participant P as Payment Provider
  API->>APP: Register request
  APP->>DB: Save state + outbox
  DB-->>APP: Commit
  W->>DB: Claim outbox message
  W->>B: Publish with trace context
  B->>C: Deliver message
  C->>P: Capture payment
  P-->>C: Result / timeout
  C->>DB: Save workflow result
~~~

Producer nên inject trace context vào message headers/envelope; consumer extract context trước khi tạo span xử lý. Với transactional outbox, hãy capture propagation headers trong context của request khi tạo outbox row và lưu chúng cùng row; dispatcher về sau publish chính các headers đã lưu. Nếu dispatcher tự inject context hiện tại, trace sẽ bắt đầu từ worker và mất liên kết với request đã tạo event. Với OpenTelemetry, dùng propagation API thay vì tự nối traceId bằng string. Giữ correlationId riêng cho tìm kiếm nghiệp vụ ngay cả khi trace bị chia thành nhiều trace do thời gian chờ hoặc scheduler.

Ví dụ inject/extract context trong adapter:

~~~ts
import {
  context,
  propagation,
  ROOT_CONTEXT,
  trace,
  SpanStatusCode,
} from "@opentelemetry/api";

const tracer = trace.getTracer("registration-worker");

export function createMessageHeaders(): Record<string, string> {
  const headers: Record<string, string> = {};
  propagation.inject(context.active(), headers);
  return headers;
}

export async function processWithTrace<T>(
  headers: Record<string, string>,
  workflow: { workflowId: string; step: string },
  handler: () => Promise<T>,
): Promise<T> {
  const extracted = propagation.extract(ROOT_CONTEXT, headers);
  return context.with(extracted, () =>
    tracer.startActiveSpan("message.process", async (span) => {
      span.setAttribute("app.workflow.id", workflow.workflowId);
      span.setAttribute("app.workflow.step", workflow.step);
      try {
        return await handler();
      } catch (error) {
        span.recordException(
          error instanceof Error ? error : new Error("Unknown failure"),
        );
        span.setStatus({ code: SpanStatusCode.ERROR });
        throw error;
      } finally {
        span.end();
      }
    }),
  );
}
~~~

Đặt instrumentation trong message adapter/worker. Nếu broker có headers riêng, mapper sẽ chuyển carrier vào/ra headers đó. Với batch processing, cân nhắc span link cho từng message thay vì gán nhiều message độc lập thành một chuỗi parent-child giả.

Span nên có tên và attribute có cardinality hợp lý, ví dụ workflow type, step, dependency và outcome. Workflow ID, message ID có thể là trace/log attribute để điều tra một trường hợp, nhưng không dùng chúng làm metric label vì số lượng giá trị gần như không giới hạn.

## 7. Metrics cho lỗi tích hợp và backlog

Một bộ metric thực dụng có thể gồm:

| Metric | Loại | Unit | Labels gợi ý |
| --- | --- | --- | --- |
| workflow.started | Counter | {count} | workflow_type |
| workflow.completed | Counter | {count} | workflow_type, outcome |
| workflow.step.failures | Counter | {count} | workflow_type, step, dependency, error_class |
| workflow.step.duration | Histogram | ms | workflow_type, step, dependency |
| workflow.duration | Histogram | ms | workflow_type, outcome |
| message.queue.age | Histogram | ms | queue |
| outbox.pending | Gauge | {message} | outbox |
| outbox.oldest.pending.age | Gauge | ms | outbox |
| consumer.dlq.messages | Gauge | {message} | consumer |
| workflow.active | Gauge | {workflow} | workflow_type, status |

Labels phải có tập giá trị hữu hạn. Không thêm workflowId, correlationId, userId, email hoặc messageId làm label; cardinality cao có thể làm hệ thống metrics quá tải và tăng chi phí. Những ID này phù hợp hơn trong log hoặc trace có quyền truy cập kiểm soát.

### 7.1. Đo queue age và processing latency

~~~ts
import { metrics } from "@opentelemetry/api";

const meter = metrics.getMeter("registration-worker");
const queueAge = meter.createHistogram("message.queue.age", {
  unit: "ms",
});
const processingDuration = meter.createHistogram(
  "message.processing.duration",
  { unit: "ms" },
);

export function recordQueueAge(
  histogram: {
    record(value: number, attributes: { queue: string }): void;
  },
  message: { enqueuedAt: number; queue: string },
  nowEpochMs: number,
): void {
  histogram.record(
    Math.max(0, nowEpochMs - message.enqueuedAt),
    { queue: message.queue },
  );
}

export async function consume(
  message: { enqueuedAt: number; queue: string },
  handler: () => Promise<void>,
): Promise<void> {
  recordQueueAge(queueAge, message, Date.now());

  const startedAt = performance.now();
  try {
    await handler();
  } finally {
    processingDuration.record(
      performance.now() - startedAt,
      { queue: message.queue },
    );
  }
}
~~~

Trong code thật, enqueuedAt cần dùng cùng đơn vị timestamp đã thống nhất; đồng hồ giữa các máy có thể lệch nên queue age là số đo gần đúng. Với broker cung cấp metric consumer lag riêng, thu thập metric native đó thay vì suy ra từ timestamp nếu semantics offset/partition quan trọng.

### 7.2. Kiểm thử queue-age metric

~~~ts
import { it, expect, vi } from "vitest";
import { recordQueueAge } from
  "../src/adapters/messaging/workflow-metrics";

it("ghi queue age với label hữu hạn, không dùng message ID", () => {
  const histogram = { record: vi.fn() };
  const message = {
    messageId: "msg-private-1",
    enqueuedAt: 1_000,
    queue: "registration",
  };

  recordQueueAge(histogram, message, 4_500);

  expect(histogram.record).toHaveBeenCalledWith(
    3_500,
    { queue: "registration" },
  );
  expect(JSON.stringify(histogram.record.mock.calls))
    .not.toContain(message.messageId);
});
~~~

Test này kiểm tra phép đo và cardinality của label ở ranh giới instrumentation. Integration test với OpenTelemetry SDK/exporter có thể xác nhận histogram thực sự được export với tên, unit và attributes đã cấu hình.

## 8. Theo dõi workflow bị kẹt, retry và dead-letter

Một workflow có thể không phát sinh exception mới nhưng vẫn không tiến triển. Ví dụ trạng thái COMPENSATING không đổi trong nhiều giờ vì refund provider không trả kết quả. Cần theo dõi tuổi của trạng thái và thời điểm chuyển bước cuối cùng.

Các chỉ số vận hành:

- Số workflow theo status: RUNNING, COMPENSATING, COMPLETED, REQUIRES_ATTENTION.
- Tuổi của workflow đang active và tuổi của bước hiện tại.
- Số retry theo step/dependency và thời điểm retry tiếp theo.
- Outbox pending count và tuổi row pending lâu nhất.
- Consumer lag, queue depth và oldest message age.
- Dead-letter count/age và số lần replay.

Dead-letter queue (DLQ) không phải nơi kết thúc vấn đề. Mỗi message vào DLQ cần có error classification, attempt history, correlation ID, owner và quy trình replay/resolve. Replay phải giữ idempotency semantics; không phát lại một command thanh toán với key mới.

### 8.1. Trạng thái nghiệp vụ là nguồn sự thật

Dashboard có thể hiển thị workflow progress từ bảng/read model bền vững:

~~~ts
export type WorkflowProgress = Readonly<{
  workflowId: string;
  workflowType: "course_registration";
  status:
    | "RUNNING"
    | "COMPENSATING"
    | "COMPLETED"
    | "COMPENSATED"
    | "REQUIRES_ATTENTION";
  currentStep: string;
  attempt: number;
  lastTransitionAt: string;
  nextRetryAt?: string;
  publicMessageCode: string;
}>;
~~~

Metrics cho biết có bao nhiêu workflow bị kẹt; state record cho biết workflow nào và đang ở bước nào. Public API chỉ trả field được phép cho người học; operator view có thể có error code và provider reference chi tiết hơn.

## 9. Thiết kế SLO và cảnh báo có thể hành động

Đặt SLO theo trải nghiệm hoặc cam kết nghiệp vụ, không chỉ theo uptime của từng service. Ví dụ:

- Tỷ lệ workflow đăng ký đạt terminal state trong thời hạn đã cam kết.
- p95 end-to-end duration của bước xác nhận.
- Tỷ lệ payment step lỗi sau khi loại trừ business decline.
- Tuổi lớn nhất của outbox message chưa publish.
- Số workflow ở REQUIRES_ATTENTION vượt ngưỡng vận hành.

Phân biệt lỗi nghiệp vụ dự kiến (ví dụ payment bị từ chối) với lỗi hệ thống (timeout, unavailable, schema invalid). Nếu gộp cả hai vào một failure rate, alert sẽ báo động giả khi người dùng chủ động nhập payment không hợp lệ.

Alert nên có:

1. Điều kiện và cửa sổ thời gian rõ.
2. Mức độ ảnh hưởng và service/workflow liên quan.
3. Dashboard hoặc truy vấn log/trace để điều tra.
4. Hành động tiếp theo và người/nhóm sở hữu.

Ví dụ điều kiện cần cảnh báo: oldest outbox age vượt SLO liên tục; DLQ tăng; tỷ lệ timeout payment tăng bất thường; workflow COMPENSATING quá deadline. Không đặt alert chỉ vì một message vào retry queue nếu retry là hành vi bình thường và còn trong ngân sách.

## 10. Bảo vệ dữ liệu và chi phí telemetry

Observability có thể lưu dữ liệu lâu hơn request gốc. Trước khi ghi một field, hỏi liệu nó có cần để điều tra không và ai được phép xem:

- Không ghi credential, token, cookie, secret hoặc dữ liệu thanh toán.
- Hạn chế PII; ưu tiên ID giả danh hoặc reference có kiểm soát.
- Chuẩn hóa error code; tránh lưu raw provider response.
- Giới hạn retention và quyền truy cập log/trace.
- Sampling trace theo policy; giữ trace lỗi hoặc trace chậm theo cấu hình phù hợp.
- Không dùng high-cardinality labels trong metrics.

Sampling làm giảm chi phí nhưng có thể bỏ qua trace bình thường. Metrics vẫn cần đầy đủ để đo tỷ lệ và SLO; log/trace có thể sampling theo policy. Với workflow lỗi cần điều tra, lưu correlation ID và workflow state để tìm được các bằng chứng còn lại.

## 11. Kiểm thử observability

Không chỉ kiểm tra rằng ứng dụng “có log”. Hãy xác minh các tín hiệu cần thiết xuất hiện đúng lúc, giữ context qua message và không làm lộ dữ liệu.

| Test | Bằng chứng |
| --- | --- |
| Unit test wrapper | Success ghi duration; failure ghi error code rồi vẫn throw lỗi gốc |
| Context propagation test | Correlation/causation/workflow ID được chuyển sang command tiếp theo |
| Instrumentation integration | Consumer tạo span và đánh dấu ERROR khi dependency thất bại |
| Metrics test | Failure tăng counter với label hữu hạn; không dùng ID cá nhân làm label |
| Workflow monitoring test | State quá hạn được phát hiện và chuyển cảnh báo |
| Redaction test | Log/trace không chứa token hoặc PII bị cấm |

### 11.1. Unit test cho log và lỗi

~~~ts
import { it, expect, vi } from "vitest";
import {
  IntegrationError,
  runWorkflowStep,
} from "../src/adapters/observability/workflow-step-logger";

it("ghi error code an toàn và truyền tiếp lỗi gốc", async () => {
  const logger = {
    info: vi.fn(),
    error: vi.fn(),
  };
  const failure = new IntegrationError(
    "PROVIDER_TIMEOUT",
    "provider response contained private data",
  );
  const action = vi.fn().mockRejectedValue(failure);

  await expect(runWorkflowStep(
    logger,
    {
      workflowId: "wf-8d21",
      correlationId: "corr-51a2",
      workflowType: "course_registration",
    },
    "capture_payment",
    action,
  )).rejects.toBe(failure);

  expect(logger.error).toHaveBeenCalledWith(
    "workflow.step.failed",
    expect.objectContaining({
      workflowId: "wf-8d21",
      step: "capture_payment",
      errorCode: "PROVIDER_TIMEOUT",
    }),
  );
  const serialized = JSON.stringify(logger.error.mock.calls);
  expect(serialized).not.toContain("private data");
});
~~~

Test kiểm tra logger không ghi raw message và lỗi gốc vẫn được truyền cho retry/error policy.

### 11.2. Test context propagation

~~~ts
// src/application/create-release-seat-command.ts
type CausalContext = {
  messageId: string;
  correlationId: string;
  workflowId: string;
};

export function createReleaseSeatCommand(
  current: CausalContext,
  nextMessageId: string,
) {
  return {
    messageId: nextMessageId,
    eventType: "ReleaseSeat",
    correlationId: current.correlationId,
    workflowId: current.workflowId,
    causationId: current.messageId,
  };
}
~~~

Test factory:

~~~ts
import { it, expect } from "vitest";
import { createReleaseSeatCommand } from
  "../src/application/create-release-seat-command";

it("giữ correlation và workflow ID khi tạo command tiếp theo", () => {
  const current = {
    messageId: "msg-10",
    correlationId: "corr-51a2",
    workflowId: "wf-8d21",
  };

  const next = createReleaseSeatCommand(current, "msg-11");

  expect(next.correlationId).toBe("corr-51a2");
  expect(next.workflowId).toBe("wf-8d21");
  expect(next.causationId).toBe("msg-10");
  expect(next.messageId).not.toBe("msg-10");
});
~~~

Đây là test cho message factory của Application. Integration test với broker cần xác minh trace context được inject vào header và extract ở consumer; unit test không chứng minh cấu hình propagation thực tế.

## 12. Những sai lầm thường gặp

- **Chỉ log ở HTTP request:** mất dấu workflow sau khi message được enqueue.
- **Dùng correlationId làm traceId:** một hành trình dài có thể gồm nhiều trace.
- **Đưa workflowId vào metric label:** tạo cardinality cao.
- **Chỉ đo handler duration:** không thấy message đã chờ bao lâu.
- **Chỉ nhìn queue depth:** không biết message cũ nhất đã chờ bao lâu.
- **Coi retry/DLQ là trạng thái nghiệp vụ:** không biết workflow đã hoàn tất hay cần bù trừ.
- **Log raw exception/provider payload:** có thể lộ dữ liệu nhạy cảm.
- **Alert mọi lỗi business decline:** gây nhiễu và làm mất tín hiệu sự cố thật.
- **Chỉ lưu log, không lưu workflow state:** không thể tiếp tục hoặc trả tiến độ sau restart.
- **Đưa SDK giám sát vào Domain:** làm chính sách nghiệp vụ phụ thuộc hạ tầng.

## 13. Checklist triển khai

- [ ] Mỗi workflow có workflowId và correlationId ổn định.
- [ ] Message có messageId; causationId được đặt cho quan hệ trực tiếp.
- [ ] Trace context được propagate qua broker theo chuẩn.
- [ ] Log có cấu trúc, error code chuẩn hóa và không chứa secret/PII thừa.
- [ ] Metrics đo failure rate, queue age, processing latency và end-to-end duration.
- [ ] Metric labels có cardinality hữu hạn.
- [ ] Theo dõi outbox pending, consumer lag, retry và DLQ.
- [ ] Workflow state được lưu bền vững và có lastTransitionAt/nextRetryAt.
- [ ] Dashboard phân biệt lỗi nghiệp vụ với lỗi tích hợp.
- [ ] Alert gắn với SLO, có owner và hướng xử lý.
- [ ] Có test cho logging, context propagation, metrics, state age và redaction.
- [ ] Domain không phụ thuộc logging/tracing vendor hoặc SDK.

## 14. Bài tập thực hành

Một workflow đăng ký khóa học gồm HTTP request, outbox worker, payment consumer và Enrollment updater. Khi có sự cố, nhóm chỉ thấy log “request accepted” và không biết payment đã được capture hay chưa.

**Yêu cầu:**

1. Thiết kế envelope mang messageId, correlationId, causationId, workflowId và trace context.
2. Định nghĩa log fields cho từng step start, success, failure và retry.
3. Chọn metrics để phân biệt queue age, processing latency, provider latency và end-to-end duration.
4. Thiết kế dashboard cho workflow state, outbox pending, consumer lag và DLQ.
5. Đề xuất alert khi payment timeout tăng và workflow COMPENSATING quá deadline.
6. Xác định field nhạy cảm cần redact và metric label cần tránh.
7. Viết unit test chứng minh lỗi được log bằng safe error code nhưng vẫn được throw.
8. Viết test bảo đảm correlation/workflow ID được giữ khi phát command tiếp theo.
9. Đề xuất integration test kiểm tra trace context qua broker.

**Gợi ý tự đánh giá:** với một workflowId, người vận hành phải tìm được log/trace liên quan và đọc được trạng thái bền vững hiện tại. Dashboard phải phân biệt backlog, handler chậm, dependency lỗi và workflow không tiến triển. Metric không chứa ID riêng lẻ; log/trace không chứa secret.

## 15. Tổng kết

Theo dõi workflow bất đồng bộ cần kết hợp **log, metric, trace và trạng thái nghiệp vụ bền vững**. CorrelationId và workflowId nối các bước của một hành trình; trace context nối span qua process; metric cho biết xu hướng và SLO; workflow state cho biết quy trình cụ thể đã đến đâu.

Hãy đo riêng queue age, processing latency, dependency latency và end-to-end duration; theo dõi outbox, retry, consumer lag và DLQ; đặt alert có ngưỡng, owner và hành động rõ. Giữ SDK observability ở adapter, bảo vệ dữ liệu nhạy cảm và kiểm thử context propagation/redaction để hệ thống dễ điều tra mà vẫn tuân thủ Dependency Rule của Clean Architecture.
