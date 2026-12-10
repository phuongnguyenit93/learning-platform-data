# Đo độ trễ và chi phí tại ranh giới trước khi thêm cơ chế tối ưu

## 1. Tối ưu bắt đầu bằng một phép đo có thể kiểm chứng

Một API xem tiến độ khóa học chậm không có nghĩa database chắc chắn chậm. Thời gian người dùng chờ có thể đến từ xác thực, hàng đợi, use case gọi nhiều port, chờ connection pool, truy vấn SQL, dịch vụ bên ngoài hoặc serialize response. Thêm cache ngay có thể che triệu chứng, tăng độ phức tạp invalidation và tạo dữ liệu cũ mà không giải quyết đúng bottleneck.

Trong Clean Architecture, các **ranh giới** là nơi phù hợp để quan sát chi phí: HTTP adapter, input port/use case, output port, persistence adapter và client gọi dịch vụ ngoài. Có thể đo các ranh giới này mà không đưa thư viện metrics, tracing hay profiler vào entity và chính sách nghiệp vụ.

Một quy trình tốt gồm:

1. Xác định thao tác và trải nghiệm cần cải thiện.
2. Đặt SLO hoặc ngân sách hiệu năng có thể đo.
3. Đo baseline trên workload đại diện.
4. Theo trace để tìm ranh giới gây chậm và profile thành phần nghi vấn.
5. Đo chi phí tài nguyên cho mỗi thao tác thành công.
6. Chỉ chọn tối ưu sau khi có bằng chứng, rồi đo lại trong cùng điều kiện.

### Mục tiêu học tập

Sau bài này, người học có thể:

- Phân biệt latency đầu-cuối với thời gian của từng dependency.
- Dùng p50, p95, p99, throughput và error rate thay vì chỉ nhìn trung bình.
- Đặt instrumentation tại adapter/decorator mà không làm core phụ thuộc công cụ quan sát.
- Đo số truy vấn, lời gọi ngoài, bytes và tài nguyên tiêu thụ trên mỗi thao tác.
- Thiết kế benchmark có baseline, dữ liệu và tải ổn định.
- Quyết định có nên cache hay tối ưu một bottleneck khác dựa trên số liệu.

## 2. Đo điều gì ở mỗi ranh giới?

Ví dụ một request `GET /api/courses/:courseId/progress` đi qua các thành phần:

~~~mermaid
flowchart LR
  Client["Client"] --> HTTP["HTTP adapter"]
  HTTP --> UC["GetProgress use case"]
  UC --> Repo["ProgressReader port"]
  Repo --> SQL["SQL adapter"]
  SQL --> DB[("Database")]
  UC --> Billing["External service port"]
  Billing --> API["External API"]
~~~

Mỗi ranh giới trả lời một câu hỏi khác nhau:

| Ranh giới | Chỉ số nên quan sát | Câu hỏi |
| --- | --- | --- |
| HTTP ingress/egress | Tổng request duration, status, request/response bytes | Người dùng chờ bao lâu? Request lỗi ở đâu? |
| Use case | Duration, outcome, số lần gọi port | Điều phối nghiệp vụ có gọi quá nhiều dependency không? |
| Output port/adapter | Duration, call count, timeout, retry | Dependency nào đang chiếm thời gian? |
| Database | Query duration, rows, lock wait, pool wait, query count | SQL, lock hay thiếu connection gây chậm? |
| Dịch vụ ngoài | Duration, timeout, retry, response bytes | Mạng hoặc provider có phải bottleneck? |
| Serialization | Thời gian và kích thước response | Chuyển object thành JSON có tốn đáng kể không? |

**Không cộng các percentile của từng span để suy ra percentile đầu-cuối.** p95 của request và p95 của database có thể thuộc hai request khác nhau. Dùng trace để xem các span của cùng một request; dùng histogram/percentile để quan sát phân bố ở mỗi loại thao tác.

## 3. Chọn chỉ số và ngân sách trước khi đo

### 3.1. Latency không chỉ là số trung bình

- **p50:** trải nghiệm của request ở giữa phân bố.
- **p95:** 95% request hoàn tất trong khoảng thời gian này hoặc nhanh hơn; hữu ích để quan sát tail latency.
- **p99:** cho thấy nhóm request chậm nhất, thường chịu ảnh hưởng của lock, retry, queue hoặc dependency bất ổn.
- **Throughput:** số request hoặc thao tác thành công mỗi giây.
- **Error rate:** tỷ lệ request thất bại; giảm latency bằng cách timeout sớm không phải cải thiện nếu lỗi tăng.

Ví dụ ngân sách minh họa cho endpoint đọc tiến độ:

| Chỉ số | Mục tiêu thử nghiệm |
| --- | ---: |
| p95 latency | dưới 300 ms |
| p99 latency | dưới 700 ms |
| Error rate | dưới 1% |
| Throughput | 100 request/giây ở tải thử |
| SQL query count | tối đa 3 truy vấn/request |

Đây là **mục tiêu giả định để minh họa**, không phải ngưỡng chung cho mọi hệ thống. SLO thực tế cần dựa trên trải nghiệm người dùng, tải, dependency và cam kết sản phẩm.

### 3.2. Chi phí không chỉ là tiền cloud

Đo các đại lượng có thể giải thích chi phí:

- CPU time và memory allocation/peak memory.
- Số truy vấn database, số rows đọc/ghi, thời gian giữ connection và lock.
- Số lời gọi dịch vụ ngoài, retry và timeout.
- Request/response bytes, egress và số lần serialize/deserialize.
- Số cache read/write, hit/miss và dung lượng cache.
- Thời gian worker xử lý một job và độ dài queue.

Chuẩn hóa theo **một thao tác thành công** giúp so sánh các phiên bản. Ví dụ:

```
DB queries per success = tổng số query / số thao tác thành công
CPU ms per success    = tổng CPU milliseconds / số thao tác thành công
Egress per success    = tổng response bytes / số thao tác thành công
```

Nếu cần quy đổi thành tiền, dùng đơn giá thực tế của hạ tầng và cùng một khoảng đo; không so sánh hóa đơn tháng giữa hai phiên bản có lưu lượng khác nhau mà không chuẩn hóa.

## 4. Đo tại adapter bằng decorator

Core định nghĩa port mà use case cần. Một adapter bọc quanh implementation thật có thể đo thời gian rồi chuyển tiếp kết quả. Nhờ vậy instrumentation nằm ở outer layer và không làm use case import metrics SDK.

### 4.1. Port thuộc application

~~~ts
// src/core/application/ports/progress-reader.ts
export type ProgressSummary = Readonly<{
  courseId: string;
  completedLessons: number;
  totalLessons: number;
}>;

export interface ProgressReader {
  findForLearner(
    courseId: string,
    learnerId: string,
  ): Promise<ProgressSummary | null>;
}
~~~

### 4.2. Adapter đo thời gian

~~~ts
// src/adapters/observability/timed-progress-reader.ts
import { performance } from "node:perf_hooks";
import type {
  ProgressReader,
  ProgressSummary,
} from "../../core/application/ports/progress-reader";

type Outcome = "found" | "not_found" | "error";

export interface MetricsRecorder {
  observe(
    name: string,
    value: number,
    labels: Readonly<Record<string, string>>,
  ): void;
}

export class TimedProgressReader implements ProgressReader {
  constructor(
    private readonly inner: ProgressReader,
    private readonly metrics: MetricsRecorder,
  ) {}

  async findForLearner(
    courseId: string,
    learnerId: string,
  ): Promise<ProgressSummary | null> {
    const startedAt = performance.now();
    let outcome: Outcome = "error";

    try {
      const result = await this.inner.findForLearner(courseId, learnerId);
      outcome = result ? "found" : "not_found";
      return result;
    } finally {
      const elapsedSeconds = (performance.now() - startedAt) / 1000;
      this.metrics.observe(
        "progress_reader_duration_seconds",
        elapsedSeconds,
        { adapter: "sql", outcome },
      );
    }
  }
}
~~~

Decorator dùng đồng hồ monotonic `performance.now()` để đo khoảng thời gian; không dùng đồng hồ lịch như `Date.now()` cho duration vì giờ hệ thống có thể bị điều chỉnh. `finally` ghi metric cả khi lời gọi lỗi, còn exception vẫn được truyền lên caller.

Labels ở ví dụ chỉ gồm giá trị có tập hữu hạn. Không thêm `courseId`, `learnerId`, email hoặc request ID vào metric labels: cardinality cao làm metrics backend tốn bộ nhớ và có thể làm lộ dữ liệu. Dùng trace/log có kiểm soát để điều tra một request cụ thể.

### 4.3. Lắp decorator tại composition root

~~~ts
const sqlReader = new SqlProgressReader(database);
const timedReader = new TimedProgressReader(sqlReader, metrics);
const getProgress = new GetProgress(timedReader);
~~~

Use case chỉ nhận `ProgressReader`. Trong unit test có thể truyền fake trực tiếp; trong production composition root quyết định bọc adapter bằng metrics, tracing hoặc caching decorator.

## 5. Kiểm thử instrumentation

Test cần chứng minh decorator không thay đổi kết quả, ghi thời gian không âm và vẫn truyền exception gốc:

~~~ts
import { describe, expect, it, vi } from "vitest";
import { TimedProgressReader } from
  "../src/adapters/observability/timed-progress-reader";

describe("TimedProgressReader", () => {
  it("ghi duration và giữ nguyên kết quả của adapter", async () => {
    const progress = {
      courseId: "CLEAN-101",
      completedLessons: 7,
      totalLessons: 8,
    };
    const metrics = { observe: vi.fn() };
    const inner = {
      async findForLearner() {
        return progress;
      },
    };
    const reader = new TimedProgressReader(inner, metrics);

    await expect(reader.findForLearner("CLEAN-101", "learner-7"))
      .resolves.toEqual(progress);

    expect(metrics.observe).toHaveBeenCalledWith(
      "progress_reader_duration_seconds",
      expect.any(Number),
      { adapter: "sql", outcome: "found" },
    );
    const duration = metrics.observe.mock.calls[0][1] as number;
    expect(duration).toBeGreaterThanOrEqual(0);
  });

  it("ghi outcome error và truyền tiếp exception gốc", async () => {
    const failure = new Error("database unavailable");
    const metrics = { observe: vi.fn() };
    const inner = {
      async findForLearner() {
        throw failure;
      },
    };
    const reader = new TimedProgressReader(inner, metrics);

    await expect(reader.findForLearner("CLEAN-101", "learner-7"))
      .rejects.toBe(failure);

    expect(metrics.observe).toHaveBeenCalledWith(
      "progress_reader_duration_seconds",
      expect.any(Number),
      { adapter: "sql", outcome: "error" },
    );
  });
});
~~~

Đây là unit test cho decorator, không chứng minh SQL nhanh hay metric backend hoạt động. Cần integration test để xác nhận composition root lắp đúng decorator và telemetry được xuất/thu nhận trong môi trường test.

## 6. Trace để tìm bottleneck, profile để tìm nguyên nhân

Metrics cho biết xu hướng và phân bố; trace cho thấy một request đi qua các dependency nào; profiler cho biết CPU/memory bị tiêu thụ ở hàm hoặc đoạn code nào.

Ví dụ một trace:

| Span | Duration |
| --- | ---: |
| HTTP request | 420 ms |
| Authentication | 8 ms |
| GetProgress use case | 405 ms |
| SQL: load progress | 24 ms |
| SQL: load lesson list | 31 ms |
| External entitlement API | 325 ms |

Ở ví dụ này, SQL không phải bottleneck chính; lời gọi entitlement API chiếm phần lớn thời gian. Cache toàn bộ progress có thể che dữ liệu quyền bị thay đổi hoặc tăng độ phức tạp invalidation. Cần điều tra dependency đó: có thể giảm số lần gọi, đặt timeout phù hợp, dùng bulk API hoặc thay đổi luồng nghiệp vụ. Mọi thay đổi phải giữ nguyên semantics và authorization.

Khi đọc trace:

- So sánh span duration với parent duration; các span song song không cộng tuyến tính.
- Tìm queue wait, connection pool wait và retry, không chỉ thời gian thực thi query.
- Kiểm tra số lần gọi lặp cùng một dependency trong một use case.
- Đối chiếu trace chậm với trace bình thường để tìm khác biệt.
- Không ghi payload nhạy cảm vào span attributes.

Profiler chỉ nên dùng sau khi đã khoanh vùng. CPU profile hữu ích khi xử lý CPU-bound; heap/allocation profile hữu ích khi memory tăng; flame graph giúp thấy hàm nào chiếm nhiều thời gian. Không suy luận từ một profile duy nhất nếu workload chưa đại diện.

## 7. Tạo baseline có thể so sánh

Để phép đo có ý nghĩa, cố định các điều kiện quan trọng:

1. Dùng cùng phiên bản dữ liệu, kích thước dataset và trạng thái cache.
2. Ghi lại cấu hình máy, số instance, database tier và dependency version.
3. Chạy warm-up để loại bỏ ảnh hưởng khởi động/JIT nếu mục tiêu là steady state.
4. Đo cả cold path và warm path nếu người dùng gặp cả hai.
5. Tăng tải có kiểm soát; ghi concurrency, throughput và thời lượng.
6. Chạy lặp lại, so sánh phân bố và ghi nhận biến động giữa các lần.
7. Đếm request thành công, lỗi, timeout và retry để tránh “nhanh hơn” do từ chối sớm.

Không benchmark bằng một request đơn lẻ rồi kết luận. Cũng không so sánh một bản chạy với cache nóng với bản kia chạy cache lạnh.

### 7.1. Ví dụ load test bằng k6

~~~js
// performance/progress-load.js
import http from "k6/http";
import { check } from "k6";

export const options = {
  vus: 20,
  duration: "2m",
  thresholds: {
    http_req_failed: ["rate<0.01"],
    http_req_duration: ["p(95)<300"],
  },
};

export default function () {
  const response = http.get(
    __ENV.BASE_URL + "/api/courses/CLEAN-101/progress",
    {
      headers: {
        Authorization: "Bearer " + __ENV.ACCESS_TOKEN,
      },
    },
  );

  check(response, {
    "progress endpoint returns 200": (res) => res.status === 200,
  });
}
~~~

Chạy trong staging hoặc môi trường tải thử được kiểm soát, với dữ liệu và token test phù hợp. Đặt `BASE_URL` và `ACCESS_TOKEN` qua environment; không commit token. Ví dụ dùng tải cố định 20 virtual users trong hai phút và ngưỡng p95 300 ms để minh họa, cần điều chỉnh theo SLO và năng lực môi trường. Theo dõi đồng thời database, CPU, memory, pool và dependency; kết quả k6 một mình không chỉ ra nguyên nhân.

## 8. Đo chi phí theo một thao tác thành công

Latency thấp chưa chắc chi phí thấp. Ví dụ một endpoint có thể trả nhanh nhờ mở nhiều query song song nhưng tạo tải database lớn; một cache có hit rate cao nhưng giữ dataset lớn gây memory pressure.

Lập bảng cost budget trước và sau tối ưu:

| Đại lượng | Baseline | Sau thay đổi | Ý nghĩa |
| --- | ---: | ---: | --- |
| SQL queries/success | 8 | 3 | Số lần round-trip database |
| External calls/success | 2 | 1 | Chi phí và độ trễ provider |
| Response bytes | 42 KB | 18 KB | Serialization và network egress |
| CPU ms/success | 12 | 9 | Xử lý phía ứng dụng |
| p95 latency | 420 ms | 260 ms | Trải nghiệm tail latency |

Số trong bảng chỉ là ví dụ minh họa. Khi đo thật, ghi rõ khoảng thời gian, tải, số request thành công và cấu hình. Không lấy các số ở hai môi trường khác nhau để kết luận một thay đổi đã tiết kiệm chi phí.

Nếu một request thất bại trước khi gọi database, query count/request có thể giảm giả tạo. Vì vậy hãy báo cáo theo request thành công và theo outcome; theo dõi error rate cùng latency.

## 9. Khi nào số liệu ủng hộ việc thêm cache?

Cache là một lựa chọn khi phép đo cho thấy:

- Cùng một dữ liệu được đọc lặp lại nhiều lần.
- Chi phí tính toán/truy vấn hoặc dependency read đáng kể.
- Dữ liệu có thể chịu được một mức stale/freshness được xác định.
- Có cách invalidation hoặc TTL phù hợp với nghiệp vụ.
- Cache hit đủ cao để bù lookup, serialization, memory và vận hành.

Trước khi triển khai, trả lời:

| Câu hỏi | Điều cần quyết định |
| --- | --- |
| Cache cái gì? | Projection/read model hay kết quả use case; tránh cache object chứa state mutable |
| Key gồm gì? | Resource ID và mọi chiều ảnh hưởng kết quả như tenant, locale, quyền hoặc version |
| Bao lâu được stale? | TTL/freshness budget do nghiệp vụ chấp nhận |
| Khi nào invalidation? | Sau commit, event, versioning hoặc TTL; xử lý event đến trễ |
| Cache miss/stampede? | Giới hạn đồng thời, request coalescing hoặc stale-while-revalidate nếu phù hợp |
| Đo thành công bằng gì? | Hit/miss, latency hit/miss, origin load, stale rate và memory |

Không cache kết quả đã phân quyền chỉ bằng resource ID nếu quyền hoặc tenant có thể khác nhau. Cache key cần bao gồm tenant/security scope hoặc cache dữ liệu thuần rồi kiểm tra quyền ở mỗi request. Cache không được trở thành nguồn quyết định authorization.

Nếu trace cho thấy bottleneck là external call, CPU serialization hoặc lock contention, cache database có thể không giúp. Chọn tối ưu theo bottleneck đã đo.

## 10. Những sai lầm khi đo hiệu năng

| Sai lầm | Vì sao kết luận sai? | Cách sửa |
| --- | --- | --- |
| Chỉ xem average latency | Che tail latency và nhóm request chậm | Theo dõi p50/p95/p99 cùng error rate |
| Đo một request | Không đại diện tải, cache hay concurrency | Benchmark lặp với workload thực |
| Cộng p95 của các span | Percentile không cộng tuyến tính | Dùng trace cùng request và histogram từng boundary |
| Gắn user/resource ID vào metric label | Cardinality cao, rủi ro riêng tư | Label hữu hạn; dùng trace/log có kiểm soát |
| Benchmark hai trạng thái cache khác nhau | So sánh không công bằng | Định nghĩa cold/warm và chạy cùng điều kiện |
| Chỉ đo latency, bỏ query count/bytes | Nhanh hơn nhưng có thể tốn tài nguyên hơn | Chuẩn hóa cost per success |
| Thêm cache trước khi tìm bottleneck | Tăng stale data và invalidation mà không cải thiện | Baseline → trace/profile → chọn thay đổi |
| Bỏ qua error rate | Timeout sớm có thể trông như nhanh hơn | Theo dõi success, failure, retry và latency |

## 11. Quy trình tối ưu có kiểm soát

1. Chọn một user journey hoặc endpoint có vấn đề được xác nhận.
2. Định nghĩa SLO và cost budget.
3. Bổ sung metric/trace tại HTTP, use case và port/adapter liên quan.
4. Thu baseline với tải, dữ liệu và trạng thái cache đã ghi nhận.
5. Dùng trace/profile xác định bottleneck cụ thể.
6. Chọn một thay đổi có giả thuyết rõ; không thay nhiều thứ cùng lúc.
7. Chạy lại benchmark trong cùng điều kiện.
8. So sánh p95/p99, throughput, error rate và cost per success.
9. Giữ thay đổi chỉ khi cải thiện được mục tiêu mà không phá correctness, freshness hoặc isolation.

### Checklist review

- Có SLO/baseline trước khi tối ưu?
- Đo cả latency đầu-cuối và dependency spans?
- Có percentile, throughput và error rate?
- Có đo query/call count, bytes và tài nguyên trên mỗi success?
- Instrumentation nằm ở adapter/decorator thay vì làm core phụ thuộc SDK?
- Labels có cardinality hữu hạn và không chứa dữ liệu nhạy cảm?
- Workload, dataset, warm-up và cache state có thể tái lập?
- Bottleneck được xác định bằng trace/profile?
- Cache có freshness, invalidation, tenant/security scope và hit/miss metrics?
- Sau thay đổi có benchmark lại trong điều kiện tương đương?

## 12. Bài tập vận dụng

**Tình huống A — API p95 là 500 ms:** Trace cho thấy database mất 35 ms, external API mất 390 ms. Bạn sẽ đo gì tiếp theo trước khi đề xuất cache?

**Tình huống B — Cache làm p95 giảm nhưng CPU và memory tăng:** Những chỉ số nào giúp xác định thay đổi có thực sự đáng giữ?

**Tình huống C — p50 tốt nhưng p99 rất cao:** Nêu ba nguyên nhân có thể xảy ra và span/metric cần kiểm tra.

**Gợi ý:** (A) xem số lần gọi, timeout/retry, pool/queue và khả năng bulk/parallel của external API; (B) hit/miss, CPU-ms/success, memory, eviction, origin load và cost per success; (C) connection pool wait, lock contention, retry/GC hoặc queue wait, kiểm tra trace của request chậm.

## 13. Kết luận

Đo hiệu năng tại ranh giới giúp xác định request chậm ở HTTP, use case, database hay dịch vụ ngoài mà không đưa observability vào chính sách nghiệp vụ. Hãy dùng latency percentiles, trace, throughput, error rate và chi phí tài nguyên trên mỗi thao tác thành công; benchmark trong điều kiện có thể tái lập.

**Chỉ thêm cache hoặc cơ chế tối ưu sau khi số liệu chỉ ra bottleneck và lợi ích dự kiến.** Sau thay đổi, đo lại cùng workload và kiểm tra correctness, freshness, tenant isolation cùng chi phí vận hành. Như vậy tối ưu hiệu năng trở thành quyết định kỹ thuật có bằng chứng thay vì suy đoán.
