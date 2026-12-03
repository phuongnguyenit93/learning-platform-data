# Backpressure — Điều tiết áp lực để bảo vệ tính sẵn sàng

Một nền tảng SaaS nhận bình thường 300 yêu cầu tạo báo cáo mỗi phút. Sau khi một khách hàng chạy tác vụ nhập dữ liệu lớn, lưu lượng tăng lên 3.000 yêu cầu/phút; service tạo báo cáo chỉ hoàn thành được 500 yêu cầu/phút vì phụ thuộc truy vấn cơ sở dữ liệu và bộ nhớ. Thay vì trả lời rằng hệ thống đang quá tải, API vẫn nhận mọi yêu cầu vào hàng đợi không giới hạn. Hàng đợi phình lên, mỗi job chờ lâu hơn, các HTTP client hết thời gian chờ rồi tự động gửi lại, worker tăng số kết nối tới database và cuối cùng các chức năng đăng nhập, thanh toán và kiểm soát quyền cũng chậm theo.

Một lỗi thiết kế availability ở đây không chỉ là “thiếu server”. Hệ thống **cho phép phía tạo tải tiếp tục đẩy công việc nhanh hơn phía xử lý có thể tiêu thụ**, không có cơ chế giới hạn, phản hồi, trì hoãn hoặc từ chối công việc. Đây chính là vấn đề mà **backpressure** giải quyết.

**Backpressure (điều tiết áp lực ngược)** là tập hợp cơ chế truyền tín hiệu từ **thành phần tiêu thụ bị giới hạn năng lực** ngược về **thành phần sản xuất/gửi công việc**, để tốc độ và lượng công việc đang chờ không vượt khỏi những ranh giới có thể kiểm soát. Khi không thể làm chậm producer, hệ thống cần giới hạn nhận vào, xếp hàng có giới hạn, từ chối sớm hoặc giảm tải có chủ đích.

Bài **“Backpressure”** thuộc chương **Availability design** của học phần *Secure Design Principles*. Nội dung kết nối khả năng chịu tải với **đặc quyền tối thiểu, mặc định an toàn, phòng vệ chiều sâu, xử lý lỗi theo hướng bảo vệ hệ thống**, nhận diện ranh giới tin cậy, giảm bề mặt tấn công và đánh giá quyết định kiến trúc trước khi triển khai.

> **Nguyên tắc trung tâm:** khi một dependency hoặc một nhóm tài nguyên đạt giới hạn an toàn, **không tiếp tục nhận công việc không thể hoàn thành trong hợp đồng đã hứa**, và **không đẩy áp lực sang các thành phần khác một cách vô hạn**. Phản hồi quá tải phải rõ, được giới hạn theo tenant/loại công việc và không làm yếu các kiểm soát bảo mật.

## 1. Kết quả học tập

Sau bài này, người học có khả năng:

1. Giải thích producer, consumer, queue, in-flight work, tốc độ nhận và năng lực xử lý trong cơ chế backpressure.
2. Phân biệt **backpressure**, rate limiting, throttling, admission control, load shedding, bounded concurrency, circuit breaker, bulkhead và retry budget.
3. Dùng quan hệ giữa tốc độ đến và tốc độ xử lý cùng Little's Law để nhận diện **hàng đợi không bền vững**.
4. Thiết kế bounded queue, giới hạn in-flight, deadline, chính sách từ chối và khả năng hồi phục.
5. Áp dụng backpressure cho REST, gRPC, streaming, broker, event consumer, worker và database pool.
6. Thiết kế fairness, quota và resource budget theo tenant, workload, độ ưu tiên và chi phí công việc.
7. Bảo vệ chức năng xác thực, phân quyền và thao tác khẩn cấp trước **resource exhaustion**, mà không tạo đường bypass.
8. Phối hợp `429`/`503`, `Retry-After`, exponential backoff, jitter, idempotency và trạng thái bất đồng bộ.
9. Tổ chức observability, capacity testing, fault injection, negative tests và một ADR về backpressure.
10. Nhận diện các giới hạn: backpressure không thay authentication, authorization, khả năng scale hoặc thiết kế dữ liệu đúng.

## 2. Một mô hình trực quan: tốc độ đến lớn hơn tốc độ xử lý

Giả sử API nhận công việc với tốc độ trung bình \(\lambda\) yêu cầu/giây, còn nhóm worker hoàn tất với tốc độ \(\mu\) yêu cầu/giây. Nếu \(\lambda > \mu\) trong một khoảng kéo dài, số công việc chờ có xu hướng tăng.

\[
\frac{dQ}{dt} \approx \lambda(t) - \mu(t)
\]

Trong đó \(Q\) là số công việc chưa được xử lý. Công thức là **mô hình gần đúng về backlog** trong thời gian hệ thống đang bão hòa, chưa xét việc bỏ công việc, retry, biến thiên kích thước job hoặc năng lực phụ thuộc vào trạng thái.

### Ví dụ định lượng

- Tốc độ đến: **100 job/giây**.
- Năng lực xử lý ổn định: **80 job/giây**.
- Chênh lệch: **20 job/giây**.
- Hàng đợi còn trống **1.000 slot**.

Nếu tốc độ giữ nguyên và mỗi job chiếm một slot, hàng đợi có thể đầy sau xấp xỉ:

\[
T \approx \frac{1000}{100-80}=50\text{ giây}
\]

Tăng queue từ 1.000 lên 100.000 slot chỉ **trì hoãn thời điểm cạn tài nguyên**, không làm \(\mu\) tăng. Hơn nữa, job nằm đợi quá lâu có thể hết deadline hoặc trở nên vô nghĩa, khiến hệ thống tiêu tốn tài nguyên cho công việc mà caller không còn cần.

### Minh họa

```mermaid
flowchart LR
    P["Producer: 100 job/s"] --> A{Admission control}
    A -->|Accepted| Q[("Bounded queue ≤ 1.000 jobs")]
    A -->|Full / no budget| R["Reject / defer with explicit signal"]
    Q --> W["Workers: 80 job/s"]
    W --> D[("DB / downstream")]
    R -. Backpressure signal .-> P
```

**Hệ thống an toàn phải có một hành vi xác định khi queue đầy**. Không nên chỉ chờ để bộ nhớ cạn rồi process crash.

## 3. Backpressure khác một hàng đợi lớn như thế nào?

Một hàng đợi có thể hấp thụ burst ngắn. Nhưng nếu producer luôn gửi nhanh hơn consumer, queue không giải quyết vấn đề. Backpressure yêu cầu **mối liên hệ có thể quan sát được giữa năng lực phía dưới và quyết định nhận việc phía trên**.

| Cơ chế | Tác dụng chính | Nếu dùng một mình |
| --- | --- | --- |
| Bounded queue | Giới hạn số job đang đợi | Chưa quyết định khi đầy phải từ chối, chặn hay đẩy tải |
| Backpressure | Điều chỉnh tốc độ/khối lượng công việc dựa trên năng lực còn lại | Cần tín hiệu và cơ chế phản ứng ở mỗi boundary |
| Rate limiting | Giới hạn số yêu cầu theo tốc độ/chính sách | Không bảo đảm mỗi request có cùng chi phí hoặc dependency còn đủ sức |
| Throttling | Làm chậm tác vụ hoặc giảm tốc độ cấp tài nguyên | Có thể chỉ kéo dài độ trễ nếu không có giới hạn tổng |
| Admission control | Quyết định nhận hoặc không nhận **trước** công việc tốn kém | Cần hiểu capacity và ưu tiên workload |
| Load shedding | Chủ động từ chối/bỏ loại công việc ít ưu tiên khi quá tải | Nếu chính sách sai có thể bỏ cả tác vụ quan trọng |
| Concurrency limiting | Giới hạn số thao tác đang hoạt động | Chưa giới hạn backlog nếu waiting queue vô hạn |
| Bulkhead | Cô lập tài nguyên giữa dependency/tenant/class | Không ngăn quá tải bên trong từng khoang |
| Circuit breaker | Tạm ngừng gọi dependency đang thất bại | Không thay quota, deadline hoặc idempotency |
| Retry budget | Giới hạn lưu lượng bổ sung từ retries | Không tự điều phối producer/consumer ổn định |

Các kỹ thuật **bổ trợ nhau**. Một giải pháp thường gồm **giới hạn nhận vào, concurrency có ranh giới, queue hữu hạn, tín hiệu quá tải và retry được điều phối**.

## 4. Backpressure là đường truyền tín hiệu, không chỉ một cấu hình

Để hoạt động, cơ chế backpressure cần ít nhất bốn phần:

1. **Điểm đo sức tải:** queue depth, in-flight count, độ trễ chờ, DB pool utilization, worker saturation, memory/cpu hoặc rate từ downstream.
2. **Điểm quyết định:** admission controller, broker consumer, scheduler hoặc producer throttle.
3. **Tín hiệu có nghĩa:** không cấp thêm credit, pause read, giảm window, trả `429`/`503`, thông báo retry sau, hoặc từ chối job.
4. **Phản ứng của producer:** chờ có giới hạn, giảm tốc, retry với budget/jitter, hoặc hiển thị trạng thái quá tải.

Nếu producer **không tuân thủ tín hiệu**, ví dụ một client độc hại tiếp tục gửi 100.000 request/giây, phía nhận vẫn phải có **rate limit, network controls và load shedding** để tự bảo vệ.

### Ba kiểu tín hiệu

| Kiểu | Ví dụ | Lưu ý |
| --- | --- | --- |
| **Pull / credit-based** | Consumer yêu cầu tối đa N item; producer chỉ gửi theo credit | Credit phải gắn tài nguyên thật và được hoàn khi hoàn tất |
| **Blocking bounded buffer** | Producer chờ khi queue đầy | Chờ phải có deadline/cancel, không chặn vô hạn event loop |
| **Explicit rejection** | HTTP `429`/`503`, queue enqueue rejected | Caller phải hiểu không có job nào được nhận theo contract |

Một thiết kế có thể kết hợp cả ba tùy môi trường.

## 5. Little's Law và độ trễ hàng đợi

Ở một hệ thống **ổn định và trạng thái gần steady-state**, Little's Law liên hệ số công việc trung bình trong hệ thống \(L\), thông lượng hoàn thành trung bình \(\lambda_e\) và thời gian ở trong hệ thống trung bình \(W\):

\[
L=\lambda_e W
\]

Trong đó \(\lambda_e\) là **throughput thực sự đi qua hệ thống** ở steady state; không được áp công thức một cách máy móc với lượng request đến trong lúc backlog tăng vô hạn.

Ví dụ:

- Throughput ổn định: 50 request/giây.
- Thời gian trung bình từ được nhận đến hoàn thành: 2 giây.
- Số yêu cầu trung bình đang trong hệ thống: khoảng 100.

\[
L = 50 \times 2 = 100
\]

### Ba lưu ý quan trọng

1. **Backlog và latency liên quan chặt**: tăng queue length trong khi throughput không đổi thường làm tăng thời gian chờ.
2. **Average không mô tả tail latency**: p95/p99 chờ có thể tăng mạnh trước khi người dùng nhận ra trung bình xấu đi.
3. **Mỗi job có chi phí khác nhau**: một export toàn bộ tenant và một truy vấn metadata không nên cùng tiêu tốn đúng “một đơn vị” admission nếu chênh lệch CPU, RAM, DB I/O lớn.

Không phải cứ thêm queue là đạt độ sẵn sàng cao. **Một queue không bounded có thể biến lỗi quá tải tạm thời thành cạn bộ nhớ kéo dài**.

## 6. Các thành phần cần có trong backpressure policy

Một policy có thể diễn đạt theo bảng:

| Thuộc tính | Ví dụ giá trị minh họa | Câu hỏi thiết kế |
| --- | --- | --- |
| `maxInFlight` | 64 HTTP operations | 64 tác vụ có bảo vệ DB và CPU thực tế không? |
| `maxWaiting` | 128 request | Bao lâu thì request hết deadline khi chờ? |
| `maxQueueDepth` | 1.000 durable jobs | Queue chỉ đếm item hay tính cả trọng lượng? |
| `perTenantConcurrency` | 8 jobs | Có tenant đặc biệt với hợp đồng khác không? |
| `perTenantRetryBudget` | 20 retries/phút | Có ngăn một tenant tạo retry storm không? |
| `admissionDeadlineMs` | 50 ms | Có nên từ chối ngay thay vì chờ? |
| `maxExecutionMs` | Theo loại job | Workload có thể hủy hoặc cần trạng thái bất đồng bộ? |
| `maxPayloadBytes` | Theo endpoint | Có ngăn body lớn bị parse trước admission không? |
| `overloadResponse` | 429 hoặc 503 | Đúng nghĩa lỗi và không hứa job đã nhận? |
| `fallbackMode` | Read-only degraded | Có làm mất authentication/authorization không? |

**Tất cả số trên là giả định để thảo luận**, không phải cấu hình an toàn mặc định. Kích thước queue, limit và deadline phải được chọn từ load test, SLO, dữ liệu workload và năng lực dependency.

## 7. Thiết kế ranh giới “đã chấp nhận” và “chưa chấp nhận”

Đây là ranh giới về **toàn vẹn dữ liệu** rất quan trọng.

Một API nhận tác vụ bất đồng bộ có thể trả:

- `202 Accepted`: **operation đã được chấp nhận theo contract**, có trạng thái bền vững và cơ chế theo dõi.
- `429 Too Many Requests`: caller/tenant vượt giới hạn rate/quota hoặc chính sách sử dụng.
- `503 Service Unavailable`: service không thể phục vụ do overload hoặc dependency không khả dụng.
- `400/401/403/409`: request sai, chưa xác thực, thiếu quyền hoặc xung đột nghiệp vụ — **không được đổi thành 429 để che bỏ lỗi quyền**.

### Nguyên tắc với `202`

Chỉ trả `202` sau khi có **chứng cứ bền vững** rằng operation được nhận, ví dụ job đã commit vào trusted job store hoặc một durable broker có guarantee phù hợp theo hợp đồng.

```text
Client -> API
  authenticate + validate + authorize + admission
  -> commit trusted job/operation
  -> return 202 + operationId

Worker tiếp tục từ durable state
  -> claim + execute + state update
```

### Anti-pattern

```ts
// CỐ TÌNH SAI: trả 202 trước khi lưu.
res.status(202).json({ status: "queued" });
inMemoryQueue.push(job); // Process crash => không còn job.
```

Nếu chưa reserve được capacity hoặc chưa commit operation, **đừng hứa đã nhận job**. Một `202` không có job bền vững có thể khiến client ngừng retry dù công việc đã mất.

### Phân biệt “từ chối” với “trạng thái không rõ”

Khi trả `503` trước khi tạo effect, server có thể khẳng định request **chưa được nhận** nếu architecture bảo đảm đúng. Nhưng nếu timeout xảy ra **sau khi đã enqueue hoặc gọi provider**, kết quả có thể **UNKNOWN**; không được yêu cầu client tạo operation mới mà không có cơ chế idempotency.

## 8. Admission trước công việc đắt tiền

Nếu request bị từ chối vì thiếu quota sau khi đã làm xong truy vấn nặng và upload 2 GB, admission không bảo vệ tài nguyên đủ sớm.

### Thứ tự bảo vệ tham khảo

```text
Network edge:
  connection limits, request/body header limits
    ↓
Cheap structural validation + trusted identity if necessary
    ↓
Authentication / required authorization checks
    ↓
Estimate cost / tenant-workload admission
    ↓
Reserve bounded capacity
    ↓
Expensive parsing, DB query, remote calls, job execution
    ↓
Commit outcome; release reserved capacity
```

Thứ tự cụ thể còn phụ thuộc threat model: một bước xác thực có thể tốn chi phí rất cao (ví dụ gọi policy service). Vì vậy cần **bảo vệ cả chính authentication/authorization dependencies bằng capacity và giới hạn đầu vào**. Không được bỏ authentication chỉ để vào bước admission nhanh hơn.

### Những thao tác phải hạn chế sớm

- Đọc file upload rất lớn vào RAM.
- Parse JSON/XML với depth hoặc size không giới hạn.
- Tính toán biểu thức regex hoặc truy vấn tìm kiếm quá phức tạp.
- Tạo một kết nối DB cho mỗi request trước khi kiểm quota.
- Gọi provider với token mạnh cho một request chắc chắn bị từ chối.
- Enqueue job không xác thực rồi mới kiểm permission trong worker.

**Deny by default và backpressure không mâu thuẫn**: khi hệ thống chưa xác minh quyền cho action nhạy cảm, không chạy action; khi thiếu capacity, không “bỏ qua authorization để tránh backlog”.

## 9. Bounded queue và ranh giới bộ nhớ

Một queue trong memory có giới hạn số item là giải pháp khởi đầu hợp lý cho công việc **có thể mất khi process restart** và không cần durable acceptance. Nhưng một queue dùng cho thanh toán/export hoặc email đã hứa với user cần tính bền vững theo contract.

### Ba lựa chọn

| Kiểu queue | Điểm mạnh | Giới hạn |
| --- | --- | --- |
| In-memory bounded | Độ trễ thấp, đơn giản, dễ giới hạn RAM | Mất state khi restart; limit trên mỗi replica |
| Durable broker | Hỗ trợ backlog, redelivery, tách producer/consumer | Cần retention, quota, worker semantics, duplicate protection |
| DB-backed jobs | Kết hợp với transaction nghiệp vụ, dễ quan sát operation state | Cần indexing, admission, claim/lease và giới hạn DB load |

### Bounded queue vẫn có thể quá tải

Giới hạn **1.000 jobs** không bảo đảm RAM ổn định nếu mỗi job mang một payload 10 MB. Nên giới hạn:

- Số job.
- Tổng byte (hoặc estimated memory cost).
- Thời gian chờ tối đa/TTL.
- Số job theo tenant.
- Số tác vụ đang thực thi.
- Độ dài payload và kích thước kết quả.
- Concurrency theo dependency.
- Tốc độ tạo/đọc trong các lớp liên quan.

**Không lưu full request/customer profile trong queue chỉ để dễ retry**. Payload nên chứa job ID, loại việc và reference đúng scope; dữ liệu nhạy cảm được truy xuất theo quyền ở execution.

## 10. Concurrency limit khác queue limit

Giả sử một worker pool có 16 slot chạy đồng thời và queue cho phép 1.000 pending. Dù pool không chạy hơn 16 job, những job cuối vẫn có thể phải chờ dài quá deadline.

**Concurrency** chủ yếu bảo vệ tài nguyên trong lúc làm việc; **queue length / queue age** bảo vệ thời gian chờ và memory backlog.

### Mô hình worker pool

```mermaid
flowchart TD
    C[HTTP / scheduler producers] --> A{Quota + deadline + admission}
    A -->|Accepted| Q[Bounded waiting queue]
    A -->|Rejected| R[429 / 503 / explicit defer]
    Q --> W[Concurrency semaphore: 16 slots]
    W --> DB[(DB pool)]
    W --> V[External provider]
    DB --> W
    V --> W
    W --> DONE[Commit result and release slot]
```

### Hãy giới hạn đúng nguồn nghẽn

Nếu 16 workers cùng mở **mỗi worker 10 DB connections**, DB vẫn có thể bị quá tải. Concurrency limit phải được chọn theo các resource thực:

- Số DB connections và thời gian giữ connection.
- CPU-bound workers.
- RAM trung bình/p99 mỗi job.
- File descriptors, socket và network bandwidth.
- Provider quota và request rate.
- Độ trễ downstream khi gần bão hòa.

Một giới hạn tổng ở API không thay **limit theo từng dependency và loại công việc**.

## 11. Node.js/TypeScript: semaphore không cho queue vô hạn

Ví dụ minh họa đơn giản cho một process:

```ts
type Permit = { release(): void };

class SaturationError extends Error {
  constructor() {
    super("CAPACITY_EXHAUSTED");
  }
}

class BoundedSemaphore {
  private active = 0;
  private readonly maxActive: number;

  constructor(maxActive: number) {
    if (!Number.isSafeInteger(maxActive) || maxActive < 1) {
      throw new Error("INVALID_CAPACITY");
    }
    this.maxActive = maxActive;
  }

  tryAcquire(): Permit | null {
    if (this.active >= this.maxActive) return null;

    this.active += 1;
    let released = false;
    return {
      release: () => {
        if (released) return;
        released = true;
        this.active -= 1;
      }
    };
  }

  get inFlight(): number {
    return this.active;
  }
}

const dbTaskSlots = new BoundedSemaphore(16);

async function runDbIntensiveOperation<T>(
  task: () => Promise<T>
): Promise<T> {
  const permit = dbTaskSlots.tryAcquire();
  if (!permit) throw new SaturationError();

  try {
    return await task();
  } finally {
    permit.release();
  }
}
```

### Điều ví dụ làm đúng

- Không tạo một danh sách promise chờ vô hạn trong memory.
- Khi hết slot, **từ chối ngay** thay vì xếp hàng âm thầm.
- Dùng `finally` để release permit khi task resolve hoặc throw.
- Release chỉ một lần cho cùng permit.

### Điều ví dụ chưa giải quyết

- Limit chỉ áp trong **một process/replica**, không phải toàn cluster.
- Nếu task không bao giờ hoàn tất, permit không được release: cần deadline/cancel và cơ chế vận hành thích hợp.
- Nếu request timeout nhưng task vẫn chạy, không thể giả định capacity đã được trả lại.
- Chưa có quota per tenant, queue, fairness, durable jobs và distributed coordination.
- Không đảm bảo DB pool/server có cùng limit.
- Không thay authn/authz của operation.

**Không dùng semaphore in-memory như lời bảo đảm khả năng nhận job đã trả `202`**. Một process crash sẽ làm mất job nếu chưa có persistent store.

## 12. HTTP backpressure: 429, 503 và Retry-After

Đối với HTTP, server có thể dùng response rõ ràng để cho client biết không thể xử lý ngay.

### Phân biệt cơ bản

| Trạng thái | Trường hợp minh họa | Ý nghĩa với caller |
| --- | --- | --- |
| `429 Too Many Requests` | Tenant/user vượt quota/rate đã cấu hình | Giảm tốc/đợi hoặc thử lại theo chính sách |
| `503 Service Unavailable` | Dependency/instance/cluster quá tải tạm thời | Không kỳ vọng hệ thống phục vụ ngay; retry có giới hạn |
| `202 Accepted` | Operation đã được ghi nhận bền vững để xử lý sau | Tra `operationId`; không gửi ý định mới |
| `409 Conflict` | Cùng idempotency key nhưng payload khác hoặc business conflict | Không tự retry cùng payload vô hạn |
| `401`/`403` | Không xác thực/không được phép | Không fallback qua đường privileged để retry |
| `413 Content Too Large` | Request body vượt giới hạn | Sửa request, không gửi lại nguyên body |

Không có ánh xạ 429/503 duy nhất cho mọi hệ thống; hãy **ghi rõ contract overload**. Đặc biệt, nếu server đã nhận operation rồi nhưng response mất, client phải dùng idempotency/status lookup chứ không tạo operation mới tùy ý.

### Ví dụ response

```http
HTTP/1.1 429 Too Many Requests
Content-Type: application/problem+json
Retry-After: 5

{
  "type": "about:blank",
  "title": "Too Many Requests",
  "status": 429,
  "detail": "Workload capacity is temporarily unavailable",
  "retryable": true
}
```

`Retry-After: 5` minh họa thời gian **5 giây**; header này cũng có thể biểu diễn một HTTP-date theo chuẩn. Client cần kết hợp với **deadline riêng, retry budget, jitter và idempotency**; không tự chờ vô hạn nếu `Retry-After` vượt thời gian được phép.

### Không lộ thông tin nội bộ khi quá tải

Response quá tải không cần chứa tên khách hàng khác, số request của tenant khác, địa chỉ DB nội bộ, stacktrace hoặc token. Thông tin chi tiết cho SRE nằm ở log/metrics có quyền, không trong body lỗi công khai.

## 13. Client cũng phải hợp tác: bounded retry và jitter

Một thiết kế server chỉ an toàn một phần nếu client gặp `429` rồi retry ngay lập tức theo vòng lặp không giới hạn.

### Chiến lược retry khái niệm

\[
B_k=\min(B_{\max},B_0\,2^k),\quad
D_k\sim \operatorname{Uniform}(0,B_k)
\]

Trong đó \(B_0\) là khoảng backoff ban đầu, \(B_{\max}\) là giới hạn và \(D_k\) là độ trễ có jitter.

Cần:

1. Chỉ retry **lỗi transient** mà operation có hợp đồng an toàn.
2. Có **max attempts** và **overall deadline**.
3. Tôn trọng `Retry-After` khi hợp lệ, không vượt deadline.
4. Có **retry budget** để tổng lưu lượng thêm không áp đảo downstream.
5. Duy trì **idempotency key ổn định** khi mutation có thể đã được thực hiện.
6. Không đổi token sang quyền mạnh hơn do `403`/timeout.
7. Dừng khi cancellation hợp lệ hoặc kết quả nghiệp vụ cuối được xác minh.

### Retry amplification qua nhiều lớp

Nếu client, Gateway, service và SDK đều thử tối đa 3 lần khi downstream lỗi liên tục, trong mô hình lồng nhau số request xuống tận cùng có thể tăng tới:

\[
3^4=81
\]

Idempotency có thể ngăn charge trùng, nhưng **81 requests vẫn chiếm CPU, socket và provider quota**. Cần giao trách nhiệm retry cho lớp thích hợp; có thể tắt retry trùng trong Gateway/SDK theo loại operation.

## 14. Deadlines và cancellation trong backpressure

Một request chờ 30 giây trong queue rồi mới bắt đầu xử lý, dù client có deadline 2 giây, không mang lại giá trị. Nó chỉ lãng phí tài nguyên.

### Quy tắc về deadline

- Tính **budget đầu cuối** từ lúc request được nhận/operation được tạo.
- Dành thời gian cho authentication, authorization, queue wait, execution và response.
- Kiểm tra **remaining deadline** trước khi nhận vào queue và trước khi chạy.
- Với job bất đồng bộ, dùng **expiry và cancellation state riêng**, không đồng nhất với HTTP connection timeout.
- Không cho caller tự đưa một deadline vô hạn làm lý do giữ capacity.
- Đặt giới hạn maximum wait ở mọi bounded blocking queue.

### Cancellation cần phân biệt hai nghĩa

| Hành vi | Có thể khẳng định | Không thể khẳng định |
| --- | --- | --- |
| Client đóng HTTP connection | Caller không còn chờ response | DB/provider đã dừng hoặc rollback |
| Worker nhận cancellation flag | Có yêu cầu dừng theo policy | External side effect đã được hoàn tác |
| Operation chuyển `CANCELLED` sau guard | State machine đã chấp nhận yêu cầu hủy | Mọi file, email, thanh toán trước đó đã biến mất |

**Khi quá tải, không được chủ động kill process đang thực hiện side effect không thể đảo ngược rồi tuyên bố thao tác thất bại**. Cần trạng thái `UNKNOWN`/reconciliation hoặc quy trình hoàn tất bền vững.

## 15. DB connection pool: hàng đợi ẩn

Một ứng dụng có thể có queue API nhỏ nhưng hàng nghìn request lại chờ ở **database connection pool**. Khi pool đầy, các request giữ memory, open HTTP connection hoặc lock, khiến timeout và retry tăng.

### Kiểm soát ở nhiều tầng

- Giới hạn số request in-flight trước khi mượn connection.
- Cấu hình pool size theo số replicas và khả năng DB thật.
- Đặt **connection acquisition timeout**.
- Giữ transaction ngắn và không gọi external provider trong transaction dài khi có thể tránh.
- Giới hạn query cost, page size và result size.
- Có deadline và cancellation/query timeout phù hợp.
- Tách workload interactive khỏi batch/export nặng nếu cần.
- Theo dõi **pool wait time, active/idle connections, timeout, lock wait, DB CPU/I/O**.

### Một bài toán nhân số kết nối

Nếu mỗi replica có pool 40 connection và autoscaling lên 20 replicas:

\[
40\times20=800\text{ connections tối đa từ ứng dụng}
\]

Nếu DB chỉ phục vụ hiệu quả 200 kết nối hoạt động, autoscale API có thể **làm bão hòa database nặng hơn**. Scale frontend không đồng nghĩa tăng \(\mu\) của downstream.

### Bảo vệ authorization dependency

Nếu một API bắt buộc gọi policy DB/PDP nhưng pool đó bị export jobs chiếm hết, hệ thống có thể không xác minh được quyền. Hành vi đúng là **không thực hiện mutation cần PERMIT**, đồng thời dùng bulkhead/capacity reservation để các kiểm soát bảo mật tiếp tục hoạt động.

## 16. Streaming backpressure: pull, push và flow control

Trong hệ thống streaming, producer có thể gửi sự kiện/byte liên tục trước khi consumer xử lý kịp. Nếu receiver đọc toàn bộ stream vào memory, dữ liệu có thể làm cạn RAM.

### Các mô hình

**Pull-based:** Consumer yêu cầu phần tử tiếp theo khi sẵn sàng.

**Credit/window-based:** Receiver cấp số byte/message có thể gửi; producer giảm/tạm dừng khi hết credit.

**Bounded buffer:** Có một buffer giới hạn giữa hai bước; khi đầy, phía sản xuất phải chờ/từ chối theo hợp đồng.

**Drop policy:** Với một số dữ liệu telemetry không quan trọng, có thể bỏ mẫu cũ/mới khi đầy theo policy. **Không áp dụng tùy tiện cho giao dịch, audit bảo mật bắt buộc hoặc message tạo side effect tài chính**.

### Phân biệt các tầng flow control

| Cơ chế | Phạm vi | Không giải quyết |
| --- | --- | --- |
| TCP flow control | Byte trên một connection | Quyền truy cập và chi phí business job |
| HTTP/2 stream/connection flow control | Data frame trên stream/kết nối | Queue job nằm sâu trong backend |
| Reactive Streams `request(n)` | Demand cho số item trong stream theo API contract | Một HTTP gateway bên ngoài đang flood requests |
| Node.js stream backpressure | Buffer/read/write trong một process | Retry storm across replicas hoặc cross-tenant fairness |
| Broker credits/prefetch | Số message in-flight mỗi consumer/channel | Thời gian xử lý side effect ngoài broker |
| Application admission | Business tasks/tenant/dependency | Bảo vệ network trước một traffic flood rất lớn |

**Transport flow control không tự là backpressure nghiệp vụ end-to-end.** Receiver có thể ngừng đọc byte nhưng vẫn giữ hàng triệu job đã được tạo từ các request trước.

## 17. Node.js streams: tôn trọng tín hiệu `write()`

Trong Node.js Writable stream, `write(chunk)` trả `false` khi buffer đạt ngưỡng cần backpressure. Producer nên chờ sự kiện `drain` phù hợp hoặc sử dụng `pipeline`/`pipe` với cơ chế backpressure của runtime.

### Pseudocode

```ts
// Minh họa dạng producer, không phải implementation production hoàn chỉnh.
// Cần error handling, cancellation, timeout và giới hạn tổng byte riêng.
import { once } from "node:events";
import type { Writable } from "node:stream";

async function writeChunks(
  writable: Writable,
  source: AsyncIterable<Buffer>
): Promise<void> {
  for await (const chunk of source) {
    if (!writable.write(chunk)) {
      // Pipeline thực tế phải xử lý error/close/cancellation trong lúc chờ.
      await once(writable, "drain");
    }
  }
  writable.end();
}
```

### Vì sao không tiếp tục `write` khi `false`?

Nếu cứ liên tục ghi dù consumer chậm, dữ liệu sẽ bị tích trong buffer, làm tăng memory/GC và có thể khiến process bị kill. Ví dụ chỉ minh họa tín hiệu; triển khai thật nên ưu tiên `stream.pipeline`/`pipeline` có xử lý lỗi và cancellation chuẩn của runtime.

### Không phát dữ liệu trái quyền khi stream kéo dài

Một stream tải dữ liệu private cần:

- Authorization lúc thiết lập theo contract.
- Giới hạn resource, phạm vi tenant/field và kích thước.
- Deadline/idle timeout phù hợp.
- Chính sách khi permission/revoke đổi trong stream.
- Không resume dữ liệu từ phiên bản resource khác nếu không có kiểm tra version.
- Không biến quá tải thành việc chuyển sang public object hoặc URL dài hạn.

## 18. gRPC và HTTP/2: deadline, status và stream credit

gRPC sử dụng HTTP/2 trên các cấu hình phổ biến và có flow control ở tầng transport. Nhưng luồng RPC có thể là **một business operation tốn kém**, nên cần admission ở application.

### Các điểm cần thiết kế

1. Đặt deadline trên RPC và giảm budget qua downstream.
2. Giới hạn số RPC đồng thời, số message, message size và in-flight task.
3. Bảo đảm server stream không sinh message nhanh hơn consumer có thể nhận.
4. Với server quá tải, trả mã lỗi **có ý nghĩa** như `RESOURCE_EXHAUSTED` hoặc `UNAVAILABLE` theo contract, không dùng `PERMISSION_DENIED` để che quota.
5. Chọn retry policy theo tính idempotent của operation; gRPC retry có thể lặp RPC dưới một số điều kiện.
6. Với client-streaming, xử lý cancellation và partial input: đã ghi effect gì trước khi stream kết thúc?
7. Không coi authenticated channel là quyền thực hiện mọi RPC; kiểm object/tenant/action.

### Streaming một chiều không có nghĩa xử lý tức thời

Receiver có thể nhận byte vào buffer nội bộ trước khi business processing. Nếu worker queue đang đầy, cần **tín hiệu admission application** và trạng thái operation rõ, không chỉ ngừng đọc ở socket.

## 19. Message broker: prefetch, in-flight và consumer lag

Broker giúp decouple producer/consumer nhưng cũng tạo một nguồn backlog. Tốc độ publish cao hơn tổng processing throughput có thể làm queue depth và thời gian chờ tăng dài hạn.

### Các công cụ thường gặp theo loại broker

- **RabbitMQ:** consumer prefetch giới hạn số delivery chưa ack trong phạm vi áp dụng; cần kiểm cấu hình/channel/consumer và ack semantics.
- **Kafka:** điều tiết poll, pause/resume partitions, giới hạn bản ghi/byte mỗi batch, worker concurrency; consumer lag là tín hiệu backlog, không phải bằng chứng queue RAM.
- **SQS:** giới hạn số message in-flight, consumer concurrency, visibility timeout, retry policy và DLQ; dịch vụ có semantics riêng cần đọc tài liệu ứng với hệ thống thực.
- **Streaming engine:** demand/credits, window, checkpoint và watermark theo cơ chế cung cấp.

Không có một knob `prefetch=10` tương đương trên mọi broker. **Giới hạn phải khớp thời gian xử lý và cách ack/commit của công nghệ**.

### Nguy cơ khi consumer prefetch quá nhiều

Một consumer lấy 10.000 messages nhưng chỉ xử lý 10 message đồng thời:

- Nhiều message nằm trong memory phía consumer.
- Message có thể hết visibility/lease trong khi còn chờ nội bộ.
- Các consumer khác thiếu cơ hội lấy việc.
- Retry/redelivery tăng dù số worker thực sự xử lý không đổi.
- Job của tenant nhỏ có thể bị chặn sau một batch rất lớn từ tenant khác.

Giới hạn prefetch/in-flight và thời gian giữ message giúp giảm rủi ro, nhưng vẫn cần **quota phía producer** để broker không bị phình vô hạn.

## 20. Ack, redelivery và side effect: backpressure không được làm mất integrity

Một worker có thể cố “giảm backlog” bằng cách ack toàn bộ message ngay khi nhận. Điều này làm số message chờ giảm nhưng có thể **mất công việc** nếu worker crash sau ack mà chưa thực hiện.

```ts
// CỐ TÌNH SAI: ack để broker queue trông ngắn hơn.
async function handle(message: BrokerMessage) {
  await broker.ack(message);
  await chargePayment(message.payload);
}
```

Ở chiều ngược lại, nếu charge thành công nhưng ack mất, message có thể được giao lại và charge lần thứ hai. Vì vậy cần **idempotency và operation state** bên cạnh ack policy.

### Luồng worker an toàn hơn

```mermaid
sequenceDiagram
    participant B as Broker
    participant W as Worker
    participant J as Job Store
    participant E as External Provider
    B->>W: Deliver jobId J1
    W->>J: Claim J1 atomically + verify scope
    J-->>W: Lease / trusted operation
    W->>E: Execute with stable idempotency key
    E--xW: Timeout after effect may have happened
    W->>J: Record UNKNOWN / reconcile state
    W-->>B: Ack or retry per job contract
    Note over W,J: Không ack thành công giả; không blind duplicate
```

**Một message bị giữ lâu không phải là một operation được cấp quyền vô hạn**. Khi job chờ lâu, policy/grant/resource có thể đổi; worker cần recheck hoặc scoped durable grant theo mô hình đã được phê duyệt.

## 21. Các loại quá tải: không phải tất cả đều giống nhau

| Nguyên nhân | Tín hiệu điển hình | Cơ chế cần cân nhắc |
| --- | --- | --- |
| Burst ngắn | Queue tăng rồi giảm; throughput ổn định | Bounded queue, burst budget |
| Nhu cầu > capacity kéo dài | Queue age và timeout tăng liên tục | Admission reject, capacity planning, quota |
| Dependency chậm | In-flight tăng, pool chờ, tail latency tăng | Dependency bulkhead, deadline, breaker |
| Message rất nặng | Một số job giữ slot lâu, memory tăng | Weighted admission, class queue, size limit |
| Retry storm | Attempts/business operation tăng, 429/503 lặp | Retry budget, jitter, owner retry |
| Một tenant áp đảo | Tenant khác tăng latency/timeout | Per-tenant fairness, weighted quotas |
| Client chậm đọc stream | Buffer memory/GC tăng | Stream flow control, idle deadline |
| Slowloris/connection hoarding | Nhiều connection chờ header/body | Edge connection/header/body limits |
| Unbounded fan-out | Một request tạo nhiều downstream calls | Fan-out caps, aggregate budget |
| Batch lấn interactive | Dashboard chậm khi export nhiều | Priority isolation/bulkhead |
| Control-plane chung quá tải | Authz, admin, health checks chậm | Reserved critical capacity, isolated queues |
| Downstream thực sự lỗi | Failure rate cao, breaker mở | Shed/degrade/stop retry, không fail open |

**Đừng phản ứng chỉ bằng autoscaling mọi thứ**. Nếu điểm nghẽn là DB, external rate limit hoặc lock contention, thêm API workers có thể làm tình hình tệ hơn.

## 22. Backpressure theo tenant: tính công bằng và blast radius

Trong multi-tenant SaaS, một tenant có thể gửi 50.000 export jobs, trong khi tenant khác chỉ cần xem vài hóa đơn. Nếu mọi job chung một FIFO queue và cùng quyền truy cập tài nguyên, tenant đầu có thể chiếm backlog và làm tenant sau chờ rất lâu.

### Ba cấp quota nên xem xét

- **Global capacity:** tổng CPU, memory, worker slots, DB/remote calls.
- **Per-tenant budget:** in-flight, queued jobs, request rate, compute cost hoặc bytes.
- **Per-action/class:** export, payment, login, security audit, bulk import có chính sách riêng.

### Tính chi phí thay vì chỉ đếm request

Một request `GET /health` và một request export hàng triệu bản ghi không cùng cost. Có thể ước lượng `workUnits` bằng tổng hợp:

```text
workUnits =
  baseCost(action)
  + estimatedRows * rowWeight
  + estimatedBytes * ioWeight
  + expectedExternalCalls * dependencyWeight
```

Đây là **mô hình admission sơ bộ**, không phải công thức chuẩn. Giá trị phải được hiệu chỉnh bằng telemetry thật, có giới hạn đầu vào và không cho client tự khai `estimatedCost=0` rồi được tin.

### Fairness

- Round-robin/weighted fair queuing giữa tenant hoặc workload class.
- Per-tenant concurrency limit.
- Minimum reserved capacity cho critical class khi có rủi ro starvation.
- Global cap để bảo vệ resource chung.
- Deadline/priority aging được thiết kế để tránh starvation kéo dài.

**Không mặc định tất cả tenant phải có quota giống hệt**. Hợp đồng dịch vụ và mức tài nguyên có thể khác, nhưng cần đảm bảo một tenant không thể vô tình chiếm toàn bộ tài nguyên bảo mật/điều khiển chung.

## 23. Fair queuing và ưu tiên workload mà không gây starvation

Một queue FIFO toàn cục có ưu điểm đơn giản, nhưng job rất nặng ở đầu queue có thể kéo dài thời gian chờ của các job nhẹ hơn. Trong môi trường nhiều tenant, điều này có thể khiến một khách hàng vô tình làm giảm chất lượng dịch vụ của khách hàng khác.

### Ba chiến lược lập lịch

| Chính sách | Khi hữu ích | Rủi ro |
| --- | --- | --- |
| FIFO chung | Job đồng đều, traffic thấp | Head-of-line blocking, một tenant áp đảo |
| Round-robin theo tenant | Muốn chia cơ hội xử lý tương đối đều | Không phản ánh mức chi phí từng job |
| Weighted fair / deficit scheduling | Có tier dịch vụ và work unit khác nhau | Phức tạp hơn, cần tránh tenant gian lận cost |
| Priority queue | Phân biệt critical và best-effort | Job ưu tiên thấp có thể bị starvation |
| Dedicated queues/worker pools | Cô lập loại workload có rủi ro khác nhau | Tốn tài nguyên; idle capacity có thể bị lãng phí |

Một hệ thống thực tế có thể dùng **pool có dự trữ cho chức năng quan trọng** và một pool best-effort riêng. Không nên để tác vụ export CSV của user chiếm hết worker dùng để xác minh token, ghi audit bảo mật hoặc khôi phục giao dịch.

### Priority inversion và starvation

Khi một luồng có ưu tiên cao cần một resource đang bị job ưu tiên thấp chiếm, hệ thống có thể gặp **priority inversion**. Ví dụ worker kiểm soát truy cập cần connection DB nhưng batch analytics giữ toàn bộ pool.

Cần xét:

- Giới hạn thời gian một job giữ lock/connection.
- Pool riêng hoặc reserved capacity cho critical operations.
- Deadline của job và chính sách chia nhỏ batch.
- Aging/weighting để công việc ưu tiên thấp không chờ vô hạn.
- Cơ chế từ chối job mới khi class đã đầy.
- Điều gì xảy ra khi job ưu tiên cao tự gây lỗi/DoS.

**Ưu tiên cao không đồng nghĩa bỏ authentication, authorization hoặc quota**. Một caller không được tự khai `priority=CRITICAL` trong payload rồi được dùng slot đặc biệt.

## 24. Phân tách data plane và control plane khi quá tải

Nhiều hệ thống dùng cùng một cluster/queue cho:

- Request đọc/ghi nghiệp vụ bình thường.
- Chạy migration hoặc batch analytics.
- Quản lý cấu hình và khôi phục.
- Cấp/thu hồi credential.
- Xác thực, đánh giá policy và ghi audit.
- Health checks, liveness/readiness, control-plane communications.

Nếu mọi tác vụ dùng chung một queue không giới hạn, một flood request có thể làm **mất khả năng điều khiển hoặc phục hồi** đúng lúc sự cố đang xảy ra.

### Thiết kế phân khoang

```mermaid
flowchart TD
    N[Normal user traffic] --> EN[Edge and admission policy]
    EN --> P1[User data plane pool]
    B[Bulk exports] --> EB[Cost-aware admission]
    EB --> P2[Batch pool / queue]
    ADM[Verified control-plane operator] --> EC[Separate privileged admission]
    EC --> P3[Control-plane capacity]
    P1 --> D[(Shared DB with scoped budgets)]
    P2 --> D
    P3 --> C[(Critical control resources)]
```

### Cần bảo vệ đường critical, nhưng không mở đường bypass

- Có quyền truy cập riêng cho admin/control-plane service.
- Dành capacity được giới hạn và giám sát, không phải unlimited.
- Áp MFA/approval/SoD cho thao tác quản trị nhạy cảm khi cần.
- Bảo đảm API user thường không gọi vào privileged queue hoặc chọn workload class.
- Nếu control plane quá tải, **không tự bỏ qua policy hoặc sử dụng default ALLOW**.
- Dành đường vận hành để tắt producer, pause consumer hoặc giảm traffic, nhưng bảo vệ người được phép ra lệnh.

**Khả năng khôi phục cũng là mục tiêu availability.** Một thiết kế chỉ chịu được traffic bình thường nhưng không còn kênh điều khiển khi quá tải rất khó phục hồi an toàn.

## 25. Giới hạn fan-out: một request có thể tạo nhiều công việc

Một request đơn lẻ có thể gọi nhiều dependency:

```text
GET /dashboard
  -> 6 database queries
  -> 10 cache lookups
  -> 4 provider calls
  -> 1 analytics query
  -> 1 audit event
```

Nếu server nhận 200 request/giây, một downstream có thể phải xử lý hàng nghìn calls/giây. **Giới hạn request ở Gateway không tự giới hạn tổng số công việc sâu trong hệ thống**.

### Nguy cơ “fan-out amplification”

Ví dụ một API nhận danh sách 10.000 IDs rồi tạo 10.000 promises đồng thời:

```ts
// CỐ TÌNH KHÔNG AN TOÀN.
const responses = await Promise.all(
  request.documentIds.map(id => remoteService.fetchDocument(id))
);
```

Điều này có thể làm cạn socket/DB/remote quota ngay cả khi API có một request duy nhất.

### Cách thiết kế

1. Giới hạn số IDs/bytes được nhận.
2. Kiểm object/tenant authorization trước khi dùng resource.
3. Ước lượng work units theo số child operations.
4. Đặt **concurrency limit** cho fan-out.
5. Chia batch theo chunk và **kiểm deadline** giữa các chunk.
6. Propagate cancellation và budget xuống các calls phù hợp.
7. Nếu dependency lỗi/đầy, không tiếp tục nhân request hoặc retry vô hạn.
8. Với partial result, xác định rõ contract và trường nào có thể thiếu; không tự suy ALLOW từ dữ liệu chưa xác minh.

### Semaphore theo dependency

```ts
// Pseudocode: giới hạn child calls, không launch tất cả promise một lúc.
async function fetchBatchScoped(
  actor: VerifiedActor,
  ids: readonly string[]
) {
  if (ids.length > 200) throw new InputLimitExceeded();
  await policy.requireBatchRead(actor, ids);

  const results = [];
  for (let i = 0; i < ids.length; i += 10) {
    const group = ids.slice(i, i + 10);
    // Còn cần global per-dependency slots và deadline.
    results.push(...await Promise.all(
      group.map(id => remoteService.fetchScoped(actor, id))
    ));
  }
  return results;
}
```

Mẫu này chỉ giới hạn trong một request. Nhiều requests có thể đồng thời chạy 10 child calls, vì vậy cần **limit ở tầng dependency chung**, không chỉ local batch size.

## 26. Work admission có chi phí: tránh “một request = một slot”

Một request export 5 triệu row có thể tiêu tốn nhiều phút CPU/DB I/O. Một request lấy metadata có thể hoàn thành trong 5 ms. Nếu cả hai tính là “1 job”, quota không phản ánh tài nguyên.

### Cost-based admission

Đối với từng action, có thể áp:

- **Cost estimate**: row count, time range, số file, số objects hoặc bytes tối đa.
- **Minimum/maximum cost per operation**: không cho một request chiếm ngân sách vô hạn.
- **Global work budget**: trần tổng work units đang hoạt động.
- **Per-tenant work budget**: tránh chiếm toàn bộ tài nguyên chung.
- **Actual cost metering**: theo dõi và điều chỉnh khi estimate sai.
- **Cancellation/timeouts**: dừng task khi vượt ranh giới cho phép nếu operation hỗ trợ dừng an toàn.

### Không tin cost do client tự khai

```json
{
  "tenantId": "tenant_B",
  "query": "EXPORT_ALL",
  "estimatedWorkUnits": 1,
  "priority": "CRITICAL"
}
```

Client có thể khai sai tenant, độ ưu tiên và cost. Server phải lấy scope/role từ nguồn đã xác minh, phân tích query, giới hạn tham số và ước lượng cost từ dữ liệu đáng tin.

**Một quota theo user vẫn có thể bị bypass bằng tạo nhiều accounts** nếu hệ thống không kiểm soát identity/account creation phù hợp threat model. Cân nhắc budget theo tenant, workload hoặc upstream identity chứ không chỉ IP.

## 27. Admission bền vững: accepted job không được mất âm thầm

Đối với một tác vụ dài, admission có thể ghi **job record** vào database. Cần bảo đảm rằng quyết định “còn capacity” và hành động “tạo job” được phối hợp nguyên tử khi nhiều API replicas cạnh tranh.

### Schema tham khảo

```sql
-- PostgreSQL minh họa; tên/kiểu dữ liệu điều chỉnh theo domain.
CREATE TABLE tenant_job_budget (
  tenant_id uuid PRIMARY KEY,
  max_pending integer NOT NULL CHECK (max_pending >= 0),
  pending_count integer NOT NULL DEFAULT 0 CHECK (pending_count >= 0)
);

CREATE TABLE export_jobs (
  job_id uuid PRIMARY KEY,
  tenant_id uuid NOT NULL,
  requested_by uuid NOT NULL,
  operation_key text NOT NULL,
  state text NOT NULL CHECK (
    state IN ('PENDING','CLAIMED','RUNNING','COMPLETED',
              'FAILED','CANCELLED')
  ),
  created_at timestamptz NOT NULL DEFAULT now(),
  expires_at timestamptz NOT NULL,
  UNIQUE (tenant_id, operation_key)
);
```

### Pseudocode transaction

```text
BEGIN TRANSACTION

  Authenticate/authorize before entering transaction
  Check request fingerprint and existing operation semantics

  UPDATE tenant_job_budget
  SET pending_count = pending_count + 1
  WHERE tenant_id = trustedTenantId
    AND pending_count < max_pending
  RETURNING pending_count

  If 0 rows:
      ROLLBACK; return OVERLOADED / quota exhausted

  INSERT INTO export_jobs (...) VALUES (...)
      with trusted tenant, actor, idempotency key, scope
      and expiry

  INSERT INTO outbox_events (... jobId ...)
      if broker publication is needed

COMMIT

Return 202 + jobId only after commit
```

Trong production, cần xử lý **duplicate operation trước khi tăng counter** hoặc rollback khi duplicate, không cho retry cùng key chiếm thêm một slot. SQL transaction và unique key có thể thực thi điều này nếu code xử lý conflict đúng.

### Giới hạn của bộ đếm

- Worker crash có thể làm `pending_count` không được giảm.
- Job timeout/cancel/running transition cần định nghĩa lúc nào giải phóng slot.
- Một update counter phải phối hợp với chuyển trạng thái job để tránh decrement hai lần.
- Job được restore/replayed phải reconcile counter và state.
- Database contention trên một hot row tenant có thể trở thành điểm nghẽn.
- Queue depth trên durable broker có thể khác số `PENDING` trong DB khi outbox publish chậm.

**Bộ đếm không phải nguồn chân lý duy nhất nếu không có giao thức cập nhật/đối soát đầy đủ.** Ưu tiên đảm bảo không oversubscribe rồi giám sát/correct counter drift; không tự tăng quota vô hạn khi counter có vẻ lỗi.

## 28. Worker claim và giải phóng capacity an toàn

Sau khi job được accepted, worker phải claim theo điều kiện chứ không chỉ lấy ID rồi thực hiện.

```sql
-- Ví dụ đơn giản; production cần lease owner/expiry, attempt budget.
UPDATE export_jobs
SET state = 'CLAIMED'
WHERE job_id = $1
  AND tenant_id = $2
  AND state = 'PENDING'
  AND expires_at > NOW()
RETURNING job_id, tenant_id, requested_by;
```

Nếu không có row, worker không tự force claim hoặc dùng tenant khác.

### Job lifecycle

```mermaid
stateDiagram-v2
    [*] --> ADMITTED: Durable acceptance
    ADMITTED --> PENDING: Enqueue / ready
    PENDING --> CLAIMED: Atomic claim
    CLAIMED --> RUNNING: Verify scope and start
    RUNNING --> COMPLETED: Commit result
    RUNNING --> FAILED: Verified terminal failure
    RUNNING --> UNKNOWN: External effect outcome unclear
    PENDING --> EXPIRED: Queue deadline passed
    CLAIMED --> RETRYABLE: Lease expires / recover
    RETRYABLE --> PENDING: Bounded retry
    PENDING --> CANCELLED: Authorized cancellation
```

**Đây là sơ đồ khái niệm**, không đồng bộ hoàn toàn với enum SQL minh họa phía trên. Production phải định nghĩa nhất quán enum/transition, lease, quyền, idempotency và retention; không copy hai ví dụ thành migration mà không chỉnh sửa.

### Khi giải phóng slot?

Phải có contract rõ: slot `pending_count` là số **PENDING**, hay **toàn bộ chưa hoàn tất**, hay **work units trong hàng chờ**? Với mỗi lựa chọn, cách increment/decrement và capacity sẽ khác. Một lần decrement **không được xảy ra hai lần** khi nhận duplicate completion hoặc cancellation.

### Backpressure không đồng nghĩa bỏ job đã hứa

Khi worker quá tải, không nên ack và vứt job đã accepted trừ khi hợp đồng cho phép mất event. Nếu không còn thể xử lý, chuyển job sang trạng thái lỗi có giám sát hoặc cơ chế phục hồi; không làm sai lệch response trước đó.

## 29. API TypeScript: authentication, admission và trạng thái rõ

Dưới đây là tổ chức handler tạo export job; các hàm quan trọng được biểu diễn theo hợp đồng, không phải thư viện production đầy đủ.

```ts
type VerifiedActor = Readonly<{
  userId: string;
  tenantId: string;
}>;

type ExportRequest = Readonly<{
  reportId: string;
  idempotencyKey: string;
}>;

type AdmitResult =
  | { kind: "ACCEPTED"; jobId: string }
  | { kind: "ALREADY_ACCEPTED"; jobId: string }
  | { kind: "SATURATED"; retryAfterSeconds: number }
  | { kind: "CONFLICT" };

async function createExport(
  actor: VerifiedActor,
  cmd: ExportRequest
): Promise<AdmitResult> {
  const report = await reports.findWithinTenant({
    reportId: cmd.reportId,
    tenantId: actor.tenantId
  });
  if (!report) throw new ResourceUnavailable();

  await policy.require({
    actor,
    action: "report.export",
    resource: report
  });

  const intent = createImmutableExportIntent(report, actor);
  return durableAdmission.reserveIdempotently({
    tenantId: actor.tenantId,
    actorId: actor.userId,
    action: "report.export",
    key: cmd.idempotencyKey,
    intent,
    estimatedWorkUnits: estimateServerSideCost(report)
  });
}

async function httpHandler(req: Request, res: Response) {
  const actor = await requireVerifiedActor(req);
  const cmd = validateExportRequest(req.body);

  const result = await createExport(actor, cmd);
  switch (result.kind) {
    case "ACCEPTED":
    case "ALREADY_ACCEPTED":
      return res.status(202).json({
        operationId: result.jobId,
        statusUrl: "/exports/" + result.jobId
      });
    case "SATURATED":
      res.setHeader("Retry-After", String(result.retryAfterSeconds));
      return res.status(429).json({ code: "CAPACITY_EXHAUSTED" });
    case "CONFLICT":
      return res.status(409).json({ code: "IDEMPOTENCY_CONFLICT" });
  }
}
```

### Điều kiện quan trọng

- Trả `ALREADY_ACCEPTED` chỉ sau khi kiểm owner/tenant/action/fingerprint, **không dựa vào key đơn thuần**.
- `retryAfterSeconds` phải dựa trên chính sách hợp lệ, không phải bảo đảm chỗ trống đúng giây đó.
- `202` cần job bền vững; worker có thể xử lý sau.
- Endpoint `GET /exports/{jobId}` phải kiểm quyền trên job/output, không coi `jobId` là password.
- Không trả row counts, tenant name hoặc trạng thái nội bộ của người khác khi từ chối.
- Khi PDP không khả dụng, không gọi `reserveIdempotently` như thể request đã được cấp quyền.
- Workload con phải giữ deadline và quota ở thời điểm thực thi.
- Số `workUnits` phải có trần; không để mã tính cost tự gây DoS.

## 30. Backpressure với idempotency và retry-safe mutations

Backpressure thường làm client gặp `429`/`503`, timeout hoặc bị trì hoãn. Nếu request là một mutation, client có thể gửi lại. Vì vậy **admission contract và idempotency phải được thiết kế cùng nhau**.

### Tình huống cần phân biệt

| Trạng thái tại server | Client nhìn thấy | Hành động đúng |
| --- | --- | --- |
| Chưa nhận request; admission từ chối rõ | 429/503 theo contract | Retry có giới hạn khi đủ điều kiện |
| Đã commit job, response mất | Timeout | Tra theo operation/idempotency key; không tạo job mới |
| Đang chạy side effect ngoài | Timeout/503 từ proxy | UNKNOWN/PENDING; đối soát, không blind retry effect |
| Đã hoàn tất, response mất | Timeout | Trả kết quả được phép của operation cũ |
| Cùng key khác action/payload | 409 hoặc lỗi thích hợp | Từ chối, không đổi key tự động |
| Grant bị revoke trong lúc chờ | Có thể vẫn có job bền vững | Recheck/scoped grant tại execution, không mở quyền |

### Một idempotency key không là admission ticket vĩnh viễn

Idempotency key phải có namespace theo tenant/actor/action/resource và fingerprint; nó không cho caller quyền vượt quota, vượt authorization hoặc xem operation của người khác. Khi key hết hạn, phải xử lý replay phù hợp business invariant, nhất là thanh toán/refund.

**Không được biến “quá tải” thành lý do bỏ qua các điều kiện về số tiền, quyền, inventory hoặc provider account.** Capacity và tính toàn vẹn là hai bất biến độc lập.

## 31. Circuit breaker, bulkhead và degradation có kiểm soát

Khi dependency chậm hoặc trả lỗi, request mới có thể bị giữ lâu hơn; điều này làm tăng in-flight count và khiến nhiều dependency khác cũng bão hòa.

### Circuit breaker

```text
CLOSED:
  Calls được thử bình thường trong giới hạn.

OPEN:
  Tạm từ chối/không gọi dependency có lỗi theo policy.

HALF_OPEN:
  Cho số ít probe được kiểm soát để kiểm tra phục hồi.
```

Circuit breaker nên có metric theo dependency/operation; một failure pattern của tenant A không nên vô lý mở breaker cho mọi chức năng nếu có thể cô lập.

### Bulkhead

Dành các pool hoặc semaphores riêng:

- Authentication/PDP.
- Payment provider.
- Read-only product catalog.
- Batch report export.
- Outbound notification.

Nếu notification provider chậm, không để nó tiêu thụ toàn bộ connections của payment/authorization.

### Graceful degradation

Trong một số sản phẩm, có thể giảm chức năng:

- Không nhận export mới, nhưng vẫn cho xem trạng thái job cũ theo quyền.
- Trả dữ liệu public cache khi phù hợp.
- Giảm độ chi tiết dashboard hoặc hoãn analytics.
- Tạm ngừng batch low priority để dành capacity cho critical flows.

**Không được degrade bằng cách bỏ xác thực, bỏ kiểm tenant, trả dữ liệu cache của user khác hoặc dùng credential admin**. Một fallback sai bảo mật có thể tệ hơn trả `503`.

## 32. Tài nguyên bảo mật cũng cần backpressure riêng

Authentication, authorization, KMS/secret access, audit và policy evaluation đều tiêu tốn tài nguyên. Một flood request có thể nhắm vào các dependency đó để khiến **mọi request hợp lệ đều không thể được xác minh quyền**.

### Các lớp nên cân nhắc

- Edge protection: connection/rate/body limits trước khi request tốn kém.
- Authentication rate control cho login/password/OTP, nhưng không tạo username enumeration.
- Bounded concurrency với IdP/PDP/KMS để không tự gây overload.
- Cache quyết định quyền **theo principal/action/resource/tenant/policy version** với TTL và revoke semantics nếu phù hợp.
- Reserved capacity cho thu hồi credential, incident response và quản trị có quyền.
- Queue riêng cho audit quan trọng nếu audit phải bền vững theo contract.
- Không log raw secret/token hoặc giảm audit bằng cách bỏ mọi security event khi quá tải.

### Khi PDP timeout

Nếu thao tác cần `PERMIT` mà PDP trả `INDETERMINATE` hoặc timeout, **không thực hiện**. Có thể trả lỗi tạm thời và retry kiểm quyền có giới hạn, nhưng không dùng `catch { return true }`.

### Khi audit sink quá tải

Có thể dùng asynchronous durable audit với bounded backlog và thiết kế fallback được phê duyệt. Đối với hành động bắt buộc có audit trước khi thực thi, nếu không đảm bảo được bằng chứng theo policy thì cần **từ chối/giới hạn operation**, không âm thầm bỏ log rồi tiếp tục.

Tùy loại audit, yêu cầu availability và pháp lý khác nhau; phải xác định contract cụ thể, không khẳng định mọi hoạt động phải dừng khi log sink lỗi.

## 33. DDoS/abuse: backpressure là một lớp phòng vệ, không phải tất cả

Một attacker có thể cố tình phát lưu lượng mà hệ thống không thể xử lý:

- Rất nhiều HTTP requests với token hợp lệ hoặc giả.
- Hàng nghìn connection giữ header/body chậm.
- JSON/XML hoặc regular expression có chi phí parse bất thường.
- Query với lọc/sort làm DB scan quá rộng.
- Hàng triệu messages vào queue không được kiểm quota.
- Tác vụ tạo fan-out hàng nghìn requests sang provider.
- Retry HTTP/worker tạo self-induced traffic amplification.
- Nhiều identity ảo để né rate limit per account.

### Defense in depth

1. Edge/WAF/DDoS protections, connection limits và network ACL theo mô hình.
2. Authentication và abuse detection không để privileged bypass.
3. Request body/header size và parse limits.
4. Cost-aware admission và tenant/workload quotas.
5. Bounded queues, in-flight semaphores, timeout và deadline.
6. Bulkheads theo dependency/critical class.
7. Retry budget, circuit breaker và graceful degrade.
8. Cô lập IAM/DB/worker để một workload bị chiếm không dùng hết toàn bộ hạ tầng.
9. Telemetry và incident runbook để tạm dừng producer hoặc giới hạn loại job.
10. Capacity planning và load testing cho những mức traffic dự kiến.

### Không chỉ rate limit theo IP

Nhiều người dùng hợp lệ có thể dùng chung NAT/IP, còn attacker có thể có nhiều IP. Rate limiting cần kết hợp network origin, identity, tenant, action, token class và chi phí; **không được tin một header IP do client tự khai** nếu không được proxy đáng tin thiết lập.

## 34. Adaptive backpressure: thresholds, hysteresis và tín hiệu bền vững

Giới hạn tĩnh dễ cấu hình nhưng khó thích ứng khi dependency capacity biến đổi. Hệ thống có thể điều chỉnh admission dựa trên độ trễ, queue age, active slots hoặc lỗi downstream.

### Một ví dụ high/low watermark

```text
Queue capacity = 1.000

Nếu queue depth >= 800:
  tạm giảm/đóng admission cho best-effort jobs.

Khi queue depth <= 400:
  cho phép admission best-effort dần trở lại.

Critical class:
  vẫn có quota và guard riêng, không unlimited.
```

**High/low watermark** tạo hysteresis, tránh liên tục bật/tắt khi queue dao động quanh một ngưỡng.

### Đừng chỉ nhìn CPU

Một service có CPU 30% vẫn có thể quá tải vì:

- Chờ DB lock.
- Chờ connection pool.
- Chờ external API quota.
- I/O latency tăng.
- Consumer lag/queue age cao.
- GC pause và memory pressure.
- Threads/async tasks đang kẹt.

Admission nên dựa trên **điểm nghẽn thực**, không chỉ 1 metric. Khi điều khiển tự động thay đổi quá nhanh, nó có thể tạo dao động hoặc mở hết capacity đúng lúc dependency đang suy yếu.

### Giới hạn của adaptive control

- Không tự học quota bằng cách cho request vi phạm authorization đi qua.
- Không dựa vào metric attacker có thể giả để nâng đặc quyền.
- Có bound tối thiểu/tối đa, rate of change và manual override có kiểm soát.
- Test dưới burst và recovery để tránh flap.
- Tách signal theo dependency/tenant/class, không để một class noisy làm hỏng toàn hệ thống.

## 35. Observability: đo backlog, latency và goodput

Để biết backpressure có hiệu quả hay không, cần đo **khả năng hoàn thành công việc có giá trị**, không chỉ số request nhận.

### Những metric quan trọng

| Metric | Dùng để làm gì? |
| --- | --- |
| Accepted request/job rate | Tốc độ admission thực |
| Completed goodput | Tác vụ hợp lệ được hoàn thành mỗi giây |
| Rejected/shed rate theo reason | Mức độ service nói “không nhận” |
| Queue depth | Số việc đang đợi |
| **Queue age p50/p95/p99** | Job đợi lâu đến đâu, sắp hết TTL không |
| In-flight per dependency | Tài nguyên đang được sử dụng |
| Pool wait time | Hàng đợi ẩn trong DB/HTTP clients |
| Tail latency p95/p99 | Người dùng chịu độ trễ thế nào |
| Expired/cancelled job rate | Công việc được nhận nhưng không còn giá trị |
| Attempts per operation | Có retry amplification không |
| Retry budget utilization | Tỷ lệ lưu lượng bổ sung |
| Per-tenant accepted/denied share | Fairness và noisiest tenant |
| CPU/RAM/FD/network/I/O saturation | Nguồn nghẽn thật |
| Outbox/inbox lag | Tích tụ công việc bất đồng bộ |
| Critical workflow error rate | Có bảo vệ đường quan trọng không |
| Invariant/reconciliation violations | Availability có làm sai integrity không |

### Metric “100% accepted” không nhất thiết là tốt

Nếu API nhận mọi request nhưng 70% hết deadline trong queue hoặc bị bỏ khi process restart, **accepted rate cao chỉ che sự cố**.

**Goodput** là số tác vụ thực sự hoàn thành đúng hợp đồng trong thời gian có ý nghĩa. Khi quá tải, từ chối sớm một số yêu cầu có thể giữ goodput và trải nghiệm của phần còn lại tốt hơn việc giữ tất cả để timeout.

### Giới hạn cardinality và bảo mật log

Metrics theo tenant có thể tạo cardinality cao. Có thể dùng tier/workload class trong dashboard chung, giữ trace ID và tenant reference trong hệ thống audit/log có quyền. Không dùng raw email, token, số điện thoại hay secret làm metric label.

## 36. SLO và quyết định chấp nhận tải

Một thiết kế backpressure cần gắn với **mục tiêu dịch vụ**, chẳng hạn:

- 99% request đọc metadata được phản hồi trong 300 ms khi traffic trong giới hạn thiết kế.
- Không nhận export job mới khi dự báo chờ vượt deadline/TTL.
- Khi vượt tải, tỉ lệ hoàn thành tác vụ critical vẫn đạt mục tiêu riêng.
- Một tenant không được chiếm toàn bộ critical worker slots.
- Không mất job đã trả `202` ngoài những ngoại lệ đã công bố.
- Không xuất dữ liệu trái quyền khi PDP overload.

Các con số là **ví dụ mục tiêu**, phải phù hợp SLO thực tế. Lưu ý đặc biệt: báo cáo latency chỉ trên **requests hoàn thành** có thể che những request bị shed hoặc timeout. Cần đo cả **admission, reject, timeout, completion, latency và goodput**.

### Chọn queue size từ thời gian chờ chấp nhận

Không đặt hàng đợi chỉ vì có RAM. Với một service ổn định, có thể dùng throughput và mục tiêu latency để ước lượng backlog chấp nhận. Nhưng khi service time có đuôi dài, thời gian chờ thực tế phải được đo bằng load test.

Ví dụ giả định:

- Năng lực tiêu thụ 100 job/giây trong điều kiện ổn định.
- Mục tiêu không để job chờ hơn 2 giây.
- Queue chứa 200 job có thể đã gần mức mục tiêu ngay cả khi chưa xét biến thiên thời gian và ưu tiên.

Đây chỉ là **ước lượng ban đầu**. Phân phối chi phí job, concurrency, retries và head-of-line blocking có thể khiến p99 chờ vượt dự kiến.

## 37. Kiểm thử backpressure bằng workload thực tế

Load test phải có ít nhất:

1. **Normal load**: xác minh chức năng và SLO trong phạm vi bình thường.
2. **Short burst**: thử khả năng hấp thụ peak ngắn rồi hồi phục.
3. **Sustained overload**: kéo dài \(\lambda>\mu\) để kiểm queue không vô hạn.
4. **Dependency slowdown**: DB/provider tăng latency dù traffic không tăng.
5. **Partial failure**: một nhóm replica hoặc worker dừng.
6. **Tenant noisy-neighbor**: một tenant flood trong khi tenant khác dùng bình thường.
7. **Mixed workload**: request nhẹ và batch rất nặng trộn nhau.
8. **Retry storm**: client/gateway/SDK/broker cùng retry.
9. **Cancel/expiry**: job hết deadline khi chờ hoặc khi chạy.
10. **Recovery**: tải giảm, queue drain và không tạo wave retry thứ hai.

### Các câu hỏi phải được trả lời

- Queue depth và queue age có trần thực hay không?
- Khi đầy, API trả trạng thái gì và có lời hứa sai không?
- Tỉ lệ goodput/latency của critical class còn đạt mục tiêu không?
- Có bị out-of-memory, file descriptor exhaustion hoặc DB connection starvation không?
- Client tuân theo Retry-After, jitter, deadline không?
- Có side effect bị thực thi lặp hoặc job bị mất khi crash không?
- Policy check có bị bỏ qua trong degraded mode không?
- Một tenant có làm chậm tenant khác vượt ngưỡng chấp nhận không?
- Khi traffic giảm, hệ thống có phục hồi mà không cần restart toàn cluster không?

**Không thực hiện load test gây thanh toán thật hoặc đẩy dữ liệu nhạy cảm ra bên ngoài khi chưa có môi trường/sandbox phù hợp.** Nên cô lập test và fault-inject dependencies.

## 38. Failure injection và chaos scenarios

### Ma trận tình huống

```text
A. Producer tăng lên 10x trong 60 giây.
B. Consumer throughput giảm còn 20%.
C. Database connection pool chạm trần.
D. Provider trả 503 + Retry-After dài.
E. API returns 202 rồi process crash.
F. Worker claim job rồi crash trước effect.
G. Worker gọi provider thành công nhưng response timeout.
H. Queue full trong lúc một tenant flood requests.
I. Một tenant tạo job có cost 100x job trung bình.
J. Circuit breaker open rồi half-open và retry cùng lúc.
K. Policy engine timeout khi admission.
L. Metrics backend lỗi hoặc phát delay bất thường.
M. Client đóng connection khi request còn trong queue.
N. Worker lease expired và message được redeliver.
O. Bulkhead cho critical class bị chiếm bởi low-priority request.
P. Cache/CDN lỗi làm tất cả request tràn sang database.
Q. Một replica restart làm capacity giảm tạm thời.
R. Queues được restore sau outage với backlog lớn.
S. DLQ replay hàng nghìn job cũ sau khi grant hết hạn.
T. Stream client đọc một byte mỗi vài giây.
```

### Khi thử, kiểm ít nhất sáu bất biến

**B1 — Boundedness:** bộ nhớ, số task, số connection và backlog có giới hạn rõ theo contract.

**B2 — Admission truthfulness:** job chưa ghi bền vững không bị trả là accepted; job đã accepted không mất âm thầm.

**B3 — Security enforcement:** không có authz bypass, cross-tenant data leak, privileged fallback hoặc log secret.

**B4 — Integrity:** retries/redelivery không tạo duplicate effects ngoài hợp đồng.

**B5 — Fairness:** một workload class/tenant không chiếm hết resource cần cho những class còn lại.

**B6 — Recovery:** khi áp lực giảm, hệ thống dần trở lại normal state; không còn retry storm hoặc job expired chạy kéo dài.

### Kiểm thử “crash sau commit”

Đây là failure case cần thiết với async admission:

```text
API đã COMMIT job J
  ↓
Network làm mất response 202
  ↓
Client retry cùng idempotency key
  ↓
Server tìm lại J và trả state được phép
  ↓
Không tạo J2 hoặc side effect thứ hai
```

Không nên chỉ test service trả 429 trước commit; chính **trạng thái không rõ ở ranh giới mạng** mới thử được sự nhất quán giữa backpressure và integrity.

## 39. Threat model: backpressure dưới góc nhìn an ninh

Backpressure không chỉ giải quyết performance. Một actor có thể tìm cách **ép hệ thống dùng tài nguyên nhiều hơn khả năng cung cấp**, gây từ chối dịch vụ, tăng latency xác thực hoặc làm sai trạng thái nghiệp vụ.

### Phân tích theo STRIDE kết hợp availability

| Nhóm | Tình huống đe dọa | Biện pháp thiết kế |
| --- | --- | --- |
| **Spoofing** | Attacker mạo tenant hoặc header priority để được nhiều slot | Identity từ nguồn đáng tin; kiểm membership, proxy/header policy |
| **Tampering** | Caller sửa `estimatedCost` hoặc `deadline` để vượt admission | Server-side cost/limit; max deadline; trusted policy |
| **Repudiation** | Không phân biệt accepted job và rejected request | Durable operation ID, audit admission/outcome |
| **Information disclosure** | Overload response/cache lộ queue hoặc dữ liệu tenant khác | Generic errors; scoped status, log minimization |
| **Denial of Service** | Queue không giới hạn, Slowloris, retry storm | Edge/body/connection limits; bounded queue; budgets |
| **Elevation of privilege** | Khi policy timeout, handler bỏ authz để giảm độ trễ | Fail securely, reserved authz capacity, no admin fallback |
| **Integrity abuse** | Client retry POST sau timeout tạo giao dịch hai lần | Idempotency, durable state, reconciliation |
| **Resource starvation** | Một tenant dùng hết DB pool của tenant khác | Per-tenant quotas, bulkheads, fair scheduling |
| **Priority abuse** | User chọn `CRITICAL` trong payload | Priority suy từ principal/action đã cấp, không tự khai |
| **Control-plane exhaustion** | Normal traffic ngăn revoke token hoặc tắt producer | Isolated/reserved privileged control capacity |

### Trust boundaries cần vẽ

```mermaid
flowchart LR
    UA["Untrusted clients / tenant A"] --> EDGE{"Edge: authenticated admission"}
    UB["Untrusted clients / tenant B"] --> EDGE
    EDGE --> API["API / bounded concurrency"]
    API --> Q[("Durable job queue")]
    Q --> WORK["Scoped worker pool"]
    WORK --> DB[("Database")]
    WORK --> EXT["Third-party API"]
    ADMIN["Privileged operators"] --> CONTROL{"Protected control plane"}
    CONTROL --> API
    CONTROL --> Q
    EDGE -. reject/backpressure .-> UA
    EDGE -. reject/backpressure .-> UB
```

Trên sơ đồ, đánh dấu:

- **Ai được phát sinh công việc**, với quota/action nào?
- **Ai quyết định priority và cost**?
- **Điểm nào có quyền tạo, ack, retry, cancel hoặc replay job**?
- **Ai có thể xem trạng thái overload và metadata tenant**?
- **Điểm nào giữ credentials kỹ thuật rộng**?
- **Khi resource cạn**, bảo mật nào có nguy cơ bị bỏ qua?
- **Khi một downstream chậm**, backpressure quay về producer qua những hop nào?

### Kịch bản tấn công khả thi

Một attacker có tài khoản hợp lệ gửi yêu cầu export với nhiều range rất lớn, khiến estimator đánh giá quá thấp. Hàng nghìn export jobs chiếm DB pool; PDP sử dụng cùng DB nên timeout. Nếu API bắt PDP lỗi và mặc định ALLOW để “không làm gián đoạn”, attacker có thể vượt quyền. **Chỉ tăng workers hoặc queue không giải quyết chuỗi lỗi**; cần cost-aware admission, isolation cho PDP/DB, bounded execution và fail-secure authorization.

## 40. Ma trận kiểm thử bảo mật và vận hành

| Kịch bản | Kết quả cần chứng minh |
| --- | --- |
| Lưu lượng đến trong khả năng phục vụ | Goodput/latency trong mục tiêu, không reject không cần |
| Burst ngắn vượt capacity | Queue hấp thụ trong giới hạn rồi drain |
| Overload kéo dài | Queue/counter/connection không tăng vô hạn |
| Queue đầy | Reject/defer minh bạch, không false 202 |
| Client retry sau 429 | Có deadline/backoff/jitter và max attempts |
| Gateway + SDK cùng retry | Không tạo amplification vượt budget |
| 202 response mất sau DB commit | Client tìm lại cùng operation, không tạo job trùng |
| Worker chết trước effect | Job được recover theo state, không mất không rõ lý do |
| Worker chết sau external effect | Không nhân side effect khi redelivery |
| Job hết queue deadline | Không chạy muộn một operation đã hết hiệu lực |
| Một tenant flood export | Tenant khác vẫn đạt capacity/fairness đã cam kết |
| User khai `priority=CRITICAL` | Không nhận privileged scheduling nếu thiếu quyền |
| User khai `estimatedCost=0` | Server không tin chi phí do client tự khai |
| Body/upload quá lớn | Giới hạn tài nguyên trước khi parse/giữ vào RAM |
| Client đọc stream rất chậm | Stream memory và idle time được giới hạn |
| gRPC client stream không dừng | In-flight/message limits và cancellation đúng |
| Broker consumer prefetch quá mức | Test phát hiện queue cục bộ và timeout visibility |
| Worker stale lease | Không ghi trạng thái hoặc effect trái ownership |
| DB pool bị chậm | Requests được shed/defer, không làm hỏng authz |
| PDP timeout | Không cấp permission hoặc thực thi mutation |
| Token revoke trong lúc chờ | Job tuân theo recheck/scoped-grant policy |
| Queue chứa message giả hoặc job của tenant khác | Worker từ chối, không đọc dữ liệu ngoài scope |
| API cache quá tải | Không trả cached privileged response sai tenant |
| Control plane cùng lúc bị tải cao | Operator được xác thực vẫn có khả năng khôi phục theo policy |
| Provider không đáp ứng | Breaker/bulkhead bảo vệ các dependency còn lại |
| Retry-After vượt deadline | Client dừng/defer, không giữ socket vô hạn |
| Một replica restart | Capacity giảm có kiểm soát, không mất durable accepted jobs |
| Full recovery sau overload | Backlog drain, không gây thundering herd lần hai |
| Audit sink đầy | Hành vi theo security contract, không âm thầm bỏ bằng chứng bắt buộc |
| Logging khi overload | Không ghi token, PII hoặc dữ liệu tenant khác |

### Tránh test chỉ nhìn HTTP status

Một API có thể trả `429` nhưng đã tạo job trước đó; một response `202` có thể đã mất job vì queue chỉ nằm trong memory; một `503` có thể xuất hiện sau khi provider đã chuyển tiền. Kiểm chứng **database, durable queue, worker state, object storage, provider sandbox, metrics và audit** cùng với HTTP response.

## 41. Gherkin — kiểm thử backpressure theo hợp đồng

```gherkin
Scenario: Queue có giới hạn khi producer gửi quá nhanh
  Given service có bounded queue và concurrency budget
  And consumer xử lý chậm hơn producer trong một khoảng kéo dài
  When nhiều requests hợp lệ đến đồng thời
  Then số waiting jobs không vượt giới hạn đã cấu hình
  And requests vượt admission nhận phản hồi quá tải rõ ràng
  And service không cạn bộ nhớ vì queue tăng vô hạn

Scenario: Không hứa accepted khi job chưa bền vững
  Given durable job store không thể commit job mới
  When caller tạo export operation
  Then API không trả 202 như thể job đã được nhận
  And không có response chứa jobId giả
  And lỗi không tiết lộ dữ liệu nhạy cảm

Scenario: Mất phản hồi sau commit không tạo job trùng
  Given API đã commit export job J1 với idempotency key K1
  And HTTP response 202 bị mất
  When caller retry cùng ý định với K1
  Then API liên kết request với J1
  And không tạo J2 hay side effect trùng
  And chỉ trả trạng thái J1 nếu caller được phép xem

Scenario: Tenant ồn ào không chiếm hết capacity
  Given tenant A có nhiều export jobs dài
  And tenant B có request đọc metadata hợp lệ
  When tenant A sử dụng hết quota của mình
  Then requests vượt quota của A bị defer hoặc từ chối
  And tenant B vẫn có nguồn lực theo fairness contract
  And không có chuyển dữ liệu giữa hai tenant

Scenario: Priority không thể được tự khai để vượt quota
  Given user U không có quyền gửi critical administrative job
  When U gửi request với priority CRITICAL và estimatedCost 0
  Then hệ thống tính class và cost theo policy có thẩm quyền
  And U không chiếm privileged worker capacity
  And không có operation trái quyền được tạo

Scenario: Policy timeout không được fail-open
  Given PDP không thể trả quyết định quyền trong deadline
  When một request cần payment.refund đến giữa overload
  Then hệ thống không gọi payment provider
  And không chuyển sang system admin credential
  And response phản ánh lỗi an toàn theo contract

Scenario: Retry có giới hạn và không tạo retry storm
  Given provider đang trả 503 và Retry-After hợp lệ
  And client và service đều có retry policy được điều phối
  When một operation gặp nhiều lỗi tạm thời
  Then số attempts không vượt budget và deadline
  And các attempts có backoff/jitter phù hợp
  And side effect không bị nhân đôi ngoài contract

Scenario: Worker expired không thực thi dữ liệu sai quyền
  Given job J đã được nhận bền vững
  And grant của J đã hết hiệu lực theo security policy
  When J đến lượt worker sau khi chờ lâu
  Then worker không dùng credential rộng để bypass
  And không xuất dữ liệu hoặc gửi notification ngoài quyền

Scenario: Stream tuân thủ backpressure của consumer
  Given một client đọc dữ liệu rất chậm
  When server stream một tệp lớn
  Then buffer/in-flight bytes bị giới hạn theo cấu hình
  And server áp idle/total deadline phù hợp
  And không thay private download thành public URL khi quá tải

Scenario: Backlog phục hồi không làm bão hòa provider
  Given một queue đã tích tụ backlog do provider outage
  And provider vừa phục hồi với capacity hạn chế
  When consumers bắt đầu chạy lại
  Then hệ thống giới hạn concurrency và retry rate
  And backlog drain có kiểm soát
  And không gây side effects trùng do replay
```

## 42. ADR mẫu: backpressure cho reporting service nhiều tenant

```text
Title:
  Bounded admission and tenant-aware backpressure for report exports.

Context:
  Reporting API nhận số lượng lớn export jobs.
  Các tenant chia sẻ DB, worker pool và object storage.
  Một số request dài làm đầy queue và kéo chậm login/payment.
  Client/gateway/worker có retry chưa điều phối.

Security and availability invariants:
  - Không có queue hoặc in-flight growth vô hạn.
  - Không trả 202 trước khi durable acceptance.
  - Không mất job đã cam kết ngoài documented failure contract.
  - Không truy cập dữ liệu ngoài tenant khi quá tải.
  - Không fail-open authz do dependency chậm.
  - Không retry/export/payment side effects trùng ngoài hợp đồng.
  - Một tenant không làm cạn tất cả critical capacity.
  - Control-plane actions vẫn có đường phục hồi được bảo vệ.

Decision:
  - Authenticate/authorize and validate purpose early.
  - Estimate job cost server-side; cap request bytes/ranges.
  - Use per-tenant/global budgets and bounded waiting capacity.
  - Commit scoped job + outbox atomically before 202.
  - Use idempotency key with principal/tenant/action fingerprint.
  - Worker claims atomically, validates scope/expiry/grant.
  - Enforce per-dependency concurrency and DB pool limits.
  - Shed low-priority work when high watermark reached.
  - Return 429/503 and Retry-After under explicit contract.
  - Coordinate retries with deadline, jitter and budget.
  - Reserve isolated capacity for security-critical control plane.
  - Observe queue age, goodput, rejects, retries and fairness.
  - Load-test crash-after-commit, noisy tenant and recovery.

Alternatives:
  A. Keep accepting to unbounded in-memory queue.
  B. Autoscale API replicas without changing admission.
  C. Bounded, durable, tenant-aware admission and scheduling.

Chosen:
  C. A loses jobs/OOM. B increases pressure on shared DB.
  C defines truthful acceptance and protects critical paths.

Tradeoffs:
  More rejected/deferred requests during overload.
  Added quotas, durable state, scheduler fairness and operations.
  Need cost estimation, reconciliation and API contract changes.

Residual risks:
  Work estimates may be inaccurate; third-party capacity varies.
  Reserve limits can be wasted when classes are idle.
  External side effects still need provider idempotency/reconcile.

Acceptance tests:
  Queue bounded under sustained overload.
  No false 202; no accepted job silently lost on restart.
  No cross-tenant leakage or privileged bypass during failure.
  Retry amplification below configured budget.
  Critical class retains capacity during bulk export flood.
  Service recovers without unbounded retry wave.
```

ADR thực tế cần xác định **SLO, giới hạn số liệu đo được, owner của từng queue/dependency, cách quản lý override, TTL và quyền vận hành**. Không coi các con số trong bài là tham số production mặc định.

## 43. Lộ trình triển khai backpressure từng bước

### Bước 1 — Xác định tài nguyên và workload

Liệt kê endpoint, job types, streams, queue, database, provider và các lớp retry. Phân loại interactive, batch, critical-control và privileged operations.

### Bước 2 — Đo bottleneck thật

Thu thập throughput, queue depth/age, p95/p99 latency, CPU/RAM, DB pool wait và provider quota. Không tăng queue nếu phần chính chậm vì lock hoặc provider không thể scale.

### Bước 3 — Ghi SLO và security invariants

Một accepted job có nghĩa gì? Khi đầy queue có được bỏ việc không? Authz timeout xử lý thế nào? Một tenant được dùng bao nhiêu capacity? Những điều này phải được định nghĩa trước cấu hình.

### Bước 4 — Giới hạn đầu vào và cost

Đặt body size, max IDs, page size, max query range, expensive operator limit, deadline và cost estimate server-side.

### Bước 5 — Đặt admission point

Xác định nơi có thể chặn trước side effect đắt tiền. Với async job, chỉ trả `202` khi đã commit durable state và idempotent reservation.

### Bước 6 — Bounded concurrency và queue

Đặt global/per-dependency/per-tenant limits. Phân biệt waiting, executing và broker in-flight. Có cơ chế release/recovery khi crash và lease expire.

### Bước 7 — Chọn overload contract

Sử dụng `429`, `503`, `Retry-After`, trạng thái chờ/operation ID theo ngữ nghĩa. Không lộ dữ liệu người khác qua thông báo từ chối.

### Bước 8 — Điều phối retry/cancellation

Chọn owner retry, max attempts, jitter, deadline, budget, idempotency và phương án đối soát side effect chưa rõ.

### Bước 9 — Cô lập workload

Tách bulk/critical, tenant quotas, fair queue, DB/provider bulkhead. Không cho user tự nâng priority hoặc access privileged controls.

### Bước 10 — Instrument và fault-inject

Ghi accepted/rejected/completed/expired và queue age; test burst, sustained overload, policy timeout, crash sau commit, retry storm, stale worker và recovery.

### Bước 11 — Rollout tăng dần

Bắt đầu shadow capacity measurements hoặc giới hạn mềm **không hứa sai**; bật enforcement cho một phần traffic, đo false rejection và điều chỉnh. Khi chuyển queue, giữ trạng thái job/operation để không làm mất việc đã chấp nhận.

### Bước 12 — Viết runbook vận hành

Có cách giảm producer rate, pause bulk queues, mở rộng capacity được phê duyệt, xử lý DLQ/retry, xác định trạng thái job UNKNOWN và khôi phục control plane. Không dùng `disableAuthz` hoặc `unlimitedRetries` làm lệnh “chữa cháy”.

## 44. Runbook ngắn khi hệ thống đang quá tải

**Quan sát:** API latency tăng, queue age vượt SLO, DB pool wait cao, 503 tăng, trong khi jobs chờ không giảm.

**Phân loại:** Do burst, sustained load, một tenant ồn ào, dependency chậm, retry storm hay outage downstream? Xem goodput và resource saturation.

**Giảm tải có kiểm soát:** Kích hoạt admission limit/bulkhead, tạm pause batch low priority, đảm bảo producer nhận tín hiệu rõ. Tránh tạo một làn sóng retry mới qua nhiều lớp.

**Bảo vệ control plane:** Giữ quyền xác thực, thu hồi token, audit quan trọng và khả năng điều hành hệ thống theo security policy. Không cấp credential rộng hơn để tăng throughput.

**Xác minh integrity:** Kiểm tra các operation đã nhận, đang chạy, UNKNOWN, đã hoàn thành và event bị redeliver. Không ack/discard job bừa để làm queue đẹp trên dashboard.

**Phục hồi:** Tăng tốc xử lý theo capacity thật của dependency; drain backlog có rate limit; monitor effect count và expired jobs. Sau incident, điều chỉnh cost model, queue limits và test.

**Hậu kiểm:** Phân tích nguyên nhân và đường amplification. Nếu user được thông báo đã accepted nhưng job mất, đó là sự cố về **integrity của admission contract**, không chỉ về latency.

## 45. Những ngộ nhận thường gặp

**“Cứ tăng queue là giải quyết được quá tải.”** Queue chỉ hấp thụ burst có giới hạn; nếu tải đến cao hơn năng lực xử lý trong thời gian dài, backlog vẫn tăng.

**“Backpressure là trả 429 cho mọi request.”** Đó là một tín hiệu có thể dùng. Backpressure còn gồm pull/credit, bounded waiting, per-dependency concurrency và điều tiết producer.

**“Đã có rate limiting nên không cần backpressure.”** Rate limit theo requests/giây không phản ánh chi phí job hoặc dependency slowdown.

**“Semaphore in-memory áp cho toàn cluster.”** Chỉ bảo vệ phạm vi process dùng chung semaphore. Nhiều replicas cần quota/coordination phù hợp.

**“Có 16 workers thì chỉ có 16 jobs chờ.”** Worker slots và waiting queue khác nhau; backlog có thể không giới hạn.

**“HTTP/2/TCP flow control đủ cho mọi job.”** Transport window không bảo đảm business operation admission và tenant fairness.

**“Trả 202 trước rồi tính sau cho nhanh.”** Nếu chưa lưu operation bền vững, server có thể hứa nhận job nhưng làm mất khi crash.

**“429 chắc chắn nghĩa là không có side effect trước đó.”** Chỉ đúng nếu server contract bảo đảm từ chối trước side effect. Timeout/gateway failure có thể xảy ra sau commit.

**“Retry càng nhiều thì availability càng tốt.”** Retry storm có thể làm cạn dependency và kéo dài outage.

**“Exponential backoff không cần jitter.”** Nhiều clients đồng bộ vẫn có thể tạo thundering herd; jitter giảm tương quan thời điểm retry.

**“Idempotency loại bỏ được tất cả tải retry.”** Nó chống nhân business effect theo contract, nhưng mỗi attempt vẫn chiếm network/CPU/DB.

**“Có autoscaling là capacity vô hạn.”** Database locks, provider quota, queue partitions và connection limits có thể là điểm nghẽn chung.

**“Worker đang chạy phải bị kill ngay khi HTTP client hủy.”** External effect có thể đã commit; cancel phải theo state machine, không tuyên bố rollback giả.

**“Đặt tenant quota theo header là đủ.”** Tenant cần được xác minh từ identity/membership; header tự khai không phải authority.

**“Một tenant trả phí cao có thể chiếm hết control-plane slots.”** Resource critical và privilege separation cần giới hạn riêng.

**“Khi authz service lỗi thì tạm allow để tăng availability.”** Đó là fail-open và có thể biến outage thành xâm phạm bảo mật.

**“Nếu API trả 403, chắc chắn không tạo side effect.”** Side effect có thể xảy ra trước check nếu thứ tự pipeline sai; test phải quan sát DB/queue/provider.

**“Metric queue depth = 0 nghĩa là hệ thống khỏe.”** Job có thể đang chờ trong DB pool, client socket, semaphore hoặc hidden buffers.

**“CPU thấp thì không quá tải.”** Dependency/lock/I/O saturation và queue age có thể cao dù CPU thấp.

**“Mọi queue đều có thể drop oldest.”** Không được bỏ payment/audit hoặc job đã accepted nếu contract không cho phép.

**“Cache dữ liệu private công khai là graceful degradation hợp lệ.”** Degrade không được làm lộ data hoặc bỏ object authorization.

**“Càng nhiều retries khi service phục hồi càng drain nhanh.”** Recovery storm có thể làm dependency vừa phục hồi sập trở lại.

## 46. Bài tập tình huống

### Tình huống A — Hàng đợi không giới hạn

API nhận 100 job/giây, worker hoàn tất 80 job/giây. Đội dev muốn tăng queue từ 1.000 lên 100.000 mà không thay admission.

*Yêu cầu:* tính tốc độ backlog tăng và thời gian đầy gần đúng; xác định khi tăng queue có ích và khi làm tăng thời gian chờ vô nghĩa; đề xuất saturation signals.

### Tình huống B — Client retry storm

Gateway, BFF, service và SDK mỗi lớp retry ba lần khi provider trả 503.

*Yêu cầu:* giải thích amplification, deadline và jitter; chọn lớp sở hữu retry và đo attempts/business operation.

### Tình huống C — Noisy tenant

Tenant A gửi 20.000 yêu cầu export, tenant B cần đọc danh sách hóa đơn. FIFO queue dùng chung khiến B chờ 30 phút.

*Yêu cầu:* thiết kế per-tenant quotas, weighted fairness, class queues và kiểm tra không starvation.

### Tình huống D — Job trả 202 nhưng chưa bền vững

API trả `202 Accepted`, sau đó mới đẩy job vào in-memory queue. Process crash.

*Yêu cầu:* thiết kế durable admission transaction, idempotency key, outbox và test mất response sau commit.

### Tình huống E — PDP timeout khi DB pool đầy

Bulk analytics chiếm hết DB connections. Policy engine không thể xác minh quyền hoàn tiền, đội dev đề xuất `catch { return true }`.

*Yêu cầu:* nêu rủi ro fail-open, thiết kế capacity isolation, protected admission và điều kiện từ chối an toàn.

### Tình huống F — Body 2 GB bị đọc trước rate limit

Client upload file lớn và làm đầy RAM, dù rate limit ở controller cuối cùng trả 429.

*Yêu cầu:* đặt edge/header/body/stream limits, early admission và cleanup/cancel; đánh giá trường hợp client gửi dữ liệu rất chậm.

### Tình huống G — Số request nhỏ nhưng fan-out lớn

Một request yêu cầu xử lý 10.000 IDs bằng `Promise.all`, mỗi ID gọi database và một API ngoài.

*Yêu cầu:* cost estimation, giới hạn batch, fan-out concurrency, deadline và kiểm object authorization.

### Tình huống H — Worker lease expired

Worker A claim và bị pause; B claim lại, A tiếp tục gọi payment provider khi tỉnh.

*Yêu cầu:* phối hợp lease/fencing ở DB, idempotency phía provider và trạng thái UNKNOWN. Vì sao lock local không đủ?

### Tình huống I — Authenticated attacker chọn priority

Request cho phép field `priority=ADMIN` và `estimatedCost=1`. Server tin hai field để cấp quota.

*Yêu cầu:* xác định trust boundary, chính sách tính cost/priority tại server, test abuse và audit.

### Tình huống J — Kafka consumer pause chậm

Consumer poll batch rất lớn nhưng worker pool chỉ xử lý 20 items; message và dữ liệu nhạy cảm tích trong memory.

*Yêu cầu:* điều chỉnh poll/batch/pause, bounded buffers, commit/ack policy và kiểm tra latency/retention.

### Tình huống K — Cache failover storm

Cache cluster lỗi, hàng nghìn requests cùng cache miss và tràn tới database, gây deadlock/timeout.

*Yêu cầu:* single-flight/coalescing khi có thể, rate/admission, DB bulkhead, cache fallback có scope và tránh thundering herd.

### Tình huống L — Quá tải khi phục hồi

Broker chứa 2 triệu messages sau outage; consumer được tăng từ 10 lên 500 để drain nhưng provider chỉ chấp nhận 100 request/giây.

*Yêu cầu:* recovery rate, work budget, priority queue, TTL, provider quota và idempotency/reconciliation.

### Tình huống M — Audit có yêu cầu bền vững

Một tác vụ cấp quyền phải có audit record. Audit sink đầy, service vẫn cấp role nhưng bỏ audit để “giữ availability”.

*Yêu cầu:* thiết kế audit outbox/durable store, phân biệt tác vụ bắt buộc có audit và tác vụ có thể degrade; kiểm no-unaudited-privilege-change.

### Tình huống N — Dashboard latency

Độ trễ API p50 thấp nhưng p99 và queue age tăng mạnh. CPU chỉ 30%, DB pool wait cao.

*Yêu cầu:* xác định bottleneck, phân biệt queue ẩn với CPU, chọn capacity limit và mục tiêu đo goodput.

## 47. Checklist review Backpressure trước triển khai

1. Mỗi producer/consumer có định nghĩa **năng lực xử lý thực**, queue và in-flight work không?
2. Có biết điều gì xảy ra khi \(\lambda>\mu\) kéo dài không?
3. Queue, memory buffer, stream và worker task count đều có **giới hạn** không?
4. Có giới hạn cả **số item lẫn bytes/work units** khi job không đồng đều không?
5. Có max waiting time/deadline và xử lý job expired không?
6. Concurrency limit có áp vào đúng dependency/pool, không chỉ API request không?
7. Có giới hạn fan-out, batch size, query cost và result size không?
8. Các limit có xem xét số replicas và tổng capacity downstream không?
9. Admission có xảy ra trước tác vụ đắt tiền và side effect khi thích hợp không?
10. Authentication và authorization có được giữ nguyên dưới overload không?
11. Header tenant, priority, cost hoặc deadline do client gửi có được xác minh/chặn không?
12. Per-tenant quotas/budget có ngăn noisy neighbor không?
13. Fair queuing hoặc isolation có bảo vệ traffic critical không?
14. Control-plane và security-critical dependencies có reserved/isolation policy không?
15. Queue đầy có phản hồi rõ `429`/`503` hoặc signal tương đương không?
16. Có phân biệt `429` quota với `503` overload theo contract không?
17. Có ngăn trả `202` trước khi operation/job được accepted bền vững không?
18. Job đã accepted có state, owner, TTL, idempotency và recovery strategy không?
19. Client retry cùng operation có tránh tạo duplicate job/effect không?
20. Có strategy cho timeout **sau commit hoặc external side effect** không?
21. Có chọn rõ owner retry giữa client/Gateway/service/SDK/worker không?
22. Retry có max attempts, overall deadline, backoff, jitter và budget không?
23. `Retry-After` được xử lý cùng deadline thay vì chờ vô hạn không?
24. Circuit breaker có giảm tải nhưng không tự tạo ALLOW/fake success không?
25. Bulkhead có tách dependency nặng khỏi authn/authz/critical operations không?
26. Node/Java stream producer có tôn trọng flow control, không tích buffer vô hạn không?
27. HTTP/2/gRPC transport flow control có được bổ sung application admission không?
28. Broker consumer prefetch/batch/in-flight và ack/visibility timeout có phù hợp thời gian xử lý không?
29. Có ngăn ack job đã accepted trước khi có trạng thái bền vững đúng contract không?
30. Stale worker/expired lease có bị chặn ghi dữ liệu trái ownership không?
31. Job queue dài ngày có recheck/grant expiry và bảo vệ tenant không?
32. Degraded mode có tránh public cache, admin fallback, bỏ policy hoặc leak secret không?
33. Có test slow client, large payload, costly query và request body limits không?
34. SLO có tính cả rejected/expired/timeout chứ không chỉ completed requests không?
35. Có metric goodput, queue depth/age, p95/p99 latency và pool wait không?
36. Có theo dõi retries per operation, duplicate suppression và reconciliation lag không?
37. Có quan sát fairness/per-tenant usage mà không gắn raw PII vào metrics không?
38. Đã thử sustained overload, recovery, dependency slowdown và replica crash chưa?
39. Negative tests có xác minh **không side effect trái quyền và không mất job đã hứa** không?
40. Có runbook để giảm producer rate, pause low-priority jobs và phục hồi an toàn không?
41. ADR có ghi owner, capacity model, overload semantics, quota, security invariants và rủi ro còn lại không?

## 48. Ghi nhớ

- **Backpressure** là cơ chế truyền giới hạn của consumer ngược về producer để tốc độ nhận và lượng công việc đang chờ phù hợp năng lực thực.
- Nếu **tốc độ đến lớn hơn tốc độ xử lý kéo dài**, queue sẽ tăng; queue lớn chỉ trì hoãn thời điểm quá tải và thường tăng latency.
- **Bounded queue, concurrency limits, admission, fairness, bulkhead, load shedding và retry budget** cần được phối hợp, không thay thế nhau.
- **HTTP `429`/`503` là tín hiệu**, còn `202` là lời xác nhận đã nhận operation theo contract; không hứa accepted khi chưa có trạng thái bền vững.
- **Timeout/retry có thể tạo hiệu ứng nghiệp vụ trùng**. Dùng stable operation ID, idempotency và đối soát khi kết quả không rõ.
- **Flow control ở TCP/HTTP/2/stream/broker không tự bảo đảm** kiểm soát business jobs hoặc công bằng giữa tenant.
- **Per-tenant/class/resource budgets** giúp một tác vụ nặng không chiếm hết năng lực cần cho người khác hoặc đường bảo mật.
- **Fail securely khi quá tải:** không bỏ xác thực, không tự ALLOW, không dùng admin fallback và không trả dữ liệu private từ cache sai scope.
- **Đo goodput và queue age**, không chỉ số requests nhận hoặc CPU. Kiểm thử sustained overload và quá trình recovery bằng cách quan sát side effect thực tế.

Khi review một kiến trúc, hãy hỏi: **“Nếu producer tăng gấp mười lần trong khi database hoặc provider chỉ còn một nửa năng lực, ở đâu hệ thống sẽ nói ‘không’, công việc đã chấp nhận được bảo toàn thế nào, ai được ưu tiên hợp lệ, và những kiểm soát bảo mật có còn được thực thi không?”** Thiết kế tốt phải có câu trả lời bằng **giới hạn cụ thể, tín hiệu cho upstream, state machine, quota theo phạm vi và kiểm thử failure**, không chỉ là tăng kích thước queue hoặc số worker.
