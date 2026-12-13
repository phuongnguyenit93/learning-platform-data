# Kiểm soát hàng đợi đầu vào và tốc độ xử lý các lô

## Mục tiêu và tình huống

Trong **Data Oriented Programming**, một luồng xử lý dữ liệu không chỉ gồm “đọc một mảng rồi chạy một vòng lặp”. Dữ liệu thực tế liên tục đến từ HTTP, thiết bị đo, hàng đợi sự kiện hoặc cơ sở dữ liệu. Nếu tốc độ tiếp nhận lớn hơn năng lực xử lý, các bản ghi đang chờ sẽ tích tụ. Nếu gom dữ liệu thành lô quá lớn, một lần xử lý có thể tiết kiệm chi phí gọi hạ tầng nhưng làm tăng thời gian chờ của từng bản ghi. Nếu chạy quá nhiều lô đồng thời, hệ thống có thể tự gây nghẽn cho cơ sở dữ liệu hoặc dịch vụ đích.

Chủ đề **“Kiểm soát hàng đợi đầu vào và tốc độ xử lý các lô”** nằm ở giao điểm giữa **hợp đồng dữ liệu, quyền sở hữu, trạng thái hữu hạn, backpressure và hiệu năng**. Ta sẽ xây một mô hình rõ ràng cho từng giai đoạn, thay vì giả định tăng `batchSize` hoặc số worker luôn làm hệ thống nhanh hơn.

Sau bài học, bạn có thể:

1. Phân biệt **tốc độ đến**, **tốc độ xử lý thành công**, **độ sâu hàng đợi**, **số bản ghi đang xử lý** và **độ trễ end-to-end**.
2. Ước lượng backlog khi lưu lượng đến lớn hơn khả năng phục vụ, tính giới hạn hàng đợi và lý do phải có **backpressure**.
3. Chọn điều kiện đóng lô bằng **số bản ghi, dung lượng byte và thời gian chờ tối đa**, phù hợp với yêu cầu latency.
4. Thiết kế pipeline gồm **hàng đợi có giới hạn → lấy lô → ghi/xử lý có kiểm soát → xác nhận hoặc thử lại**.
5. Giải thích vì sao **ACK, retry, idempotency, dead-letter queue** và thứ tự theo khóa là vấn đề tính đúng, không chỉ vấn đề vận hành.
6. Dùng ví dụ TypeScript để mô phỏng hàng đợi và quyền xử lý các lô mà không trộn các phép tính thuần với cơ chế I/O.
7. Lập phép đo về throughput, độ trễ, backlog, bộ nhớ và lỗi; liên hệ với AoS/SoA, ECS, cache locality, batch và SIMD khi phù hợp.

> Ví dụ dùng bản ghi đo lường đơn giản, không phải hệ thống message broker production. Những con số về tốc độ, kích thước lô, băng thông và thời gian trong bài là **giả định để giải thích**, không phải benchmark đo trên máy cụ thể.

## 1. Đừng đồng nhất hàng đợi với một mảng không giới hạn

Một **hàng đợi đầu vào (ingress queue)** giữ những bản ghi đã được chấp nhận nhưng chưa được xử lý xong. Nó có thể nằm trong RAM, ổ đĩa, một broker riêng hoặc một cơ sở dữ liệu. Một hàng đợi “vô hạn” thường chỉ là hàng đợi **chưa có giới hạn được khai báo**: cuối cùng nó vẫn cạn bộ nhớ, dung lượng lưu trữ hoặc khả năng vận hành.

Những trạng thái cần tách:

| Trạng thái | Ý nghĩa | Có thể bị mất khi tiến trình chết? |
| --- | --- | --- |
| **Đang đến** | Request/event chưa được hệ thống nhận trách nhiệm | Phụ thuộc phía gửi và giao thức |
| **Đã nhận/chờ** | Hàng đợi đã chấp nhận bản ghi, chưa giao cho worker | Có thể mất nếu chỉ nằm trong RAM |
| **Đang xử lý (in-flight)** | Bản ghi đã được worker lấy nhưng chưa xác nhận hoàn tất | Cần lease/timeout/khôi phục nếu worker chết |
| **Đã commit/ACK** | Kết quả được ghi thành công theo hợp đồng và nguồn giao tin nhận xác nhận | Độ bền tùy hệ thống ghi |
| **Đang retry** | Thao tác tạm lỗi, chờ thực hiện lại | Cần giới hạn lần thử và chính sách hoãn |
| **Đã cách ly (DLQ/quarantine)** | Dữ liệu chưa xử lý thành công sau chính sách thử lại | Cần truy vết, phân loại và khả năng xử lý lại |

**ACK** là thao tác xác nhận với hệ thống giao tin; một lệnh `queue.shift()` trên mảng trong RAM **không tự là ACK bền vững**. Trong hệ thống thực, một message có thể được giao lại nếu worker chết sau khi ghi kết quả nhưng trước khi ACK. Vì vậy, sink cần bảo vệ tính đúng khi cùng message được xử lý nhiều lần.

### Sơ đồ trách nhiệm

~~~mermaid
flowchart LR
    P["Producer / HTTP / thiết bị"] --> V["Kiểm tra hợp đồng"]
    V --> Q["Bounded queue / broker"]
    Q --> L["Lấy và gom thành lô"]
    L --> W["Workers: giới hạn đồng thời"]
    W --> S["Sink: ghi có điều kiện / idempotent"]
    S --> A["ACK sau commit"]
    W --> R["Retry có trì hoãn"]
    R --> Q
    W --> D["DLQ / cách ly lỗi cố định"]
    Q --> B["Backpressure đến producer"]
~~~

Sơ đồ thể hiện các **đường logic**; việc một lô có lỗi từng phần có thể cần xác nhận theo từng bản ghi thay vì cả lô. Một hệ thống broker thật có thêm lease/visibility timeout, partition và quy định cụ thể về commit offset.

## 2. Tốc độ đến, tốc độ phục vụ và backlog

Gọi:

- `λ` (*lambda*): số bản ghi đến trung bình mỗi giây, đơn vị **bản ghi/giây**.
- `μ` (*mu*): tốc độ **hoàn tất thành công** mà pipeline có thể duy trì trong điều kiện hiện tại, cũng tính bằng bản ghi/giây.
- `Q(t)`: số bản ghi chờ tại thời điểm `t`.
- `I(t)`: số bản ghi đang xử lý nhưng chưa được ACK.
- `C`: giới hạn bản ghi hệ thống nhận trách nhiệm đồng thời, theo hợp đồng có thể tính trên `Q + I`.

Trong một khoảng `Δt` khi hệ thống chưa bị giới hạn dung lượng, có thể lập mô hình sơ bộ:

\[
Q(t + \Delta t) \approx
\max(0,\ Q(t) + (\lambda-\mu)\Delta t).
\]

Đây là **mô hình trung bình**, không mô tả từng thời điểm, từng thông điệp hoặc sự biến thiên của thời gian xử lý. Nó giả định cùng đơn vị và tốc độ trung bình tương đối ổn định trong khoảng xét.

Các trường hợp:

- Nếu `λ < μ` trong dài hạn và các điều kiện phục vụ ổn định, hệ thống **có khả năng** xả backlog; điều đó chưa đảm bảo độ trễ nhỏ, vì lưu lượng đến có thể thành từng đợt và thời gian phục vụ biến động.
- Nếu `λ ≈ μ`, rất ít năng lực dự phòng; một đợt tăng lưu lượng hoặc một lần sink chậm có thể làm hàng đợi tăng mạnh.
- Nếu `λ > μ` kéo dài, backlog tăng. Không có bộ đệm hữu hạn nào hấp thụ tải vượt năng lực phục vụ **mãi mãi**.
- Nếu `μ` suy giảm khi queue lớn (GC, tranh chấp kết nối, timeout), quá tải còn có thể tạo vòng xoáy giảm throughput.

### Ví dụ: tăng đột biến rồi quay về bình thường

Giả sử một pipeline xử lý thành công **600 bản ghi/giây**.

- Trong 30 giây, lưu lượng đến là **900 bản ghi/giây**.
- Nếu bắt đầu với backlog bằng 0, lượng chờ tăng xấp xỉ:

\[
(900-600)\times30 = 9{,}000\ \text{bản ghi}.
\]

- Sau đó lưu lượng quay về **400 bản ghi/giây**.
- Khi worker vẫn xử lý được 600 bản ghi/giây, backlog cũ giảm ròng khoảng `600 - 400 = 200` bản ghi/giây.
- Thời gian lý tưởng để rút hết 9.000 bản ghi chờ:

\[
9{,}000 / 200 = 45\ \text{giây}.
\]

Con số **45 giây** là thời gian **xả hết backlog trong điều kiện lý tưởng**, không phải độ trễ của mỗi message. Một bản ghi cụ thể chờ bao lâu còn phụ thuộc vị trí trong queue, số worker, kích thước lô, retry và chính sách ưu tiên.

Nếu giới hạn chờ là 12.000 bản ghi, đợt tăng tải này về mặt số lượng có thể được hấp thụ (dư 3.000 chỗ, bỏ qua in-flight và bộ đệm khác). Nhưng **nếu đợt tăng kéo dài hơn hoặc sink chậm đi**, queue vẫn có thể đầy.

## 3. Little's Law: liên hệ số bản ghi chờ và độ trễ

Trong một hệ thống **ổn định, quan sát đủ lâu**, định luật Little cho biết:

\[
L = \lambda W.
\]

Trong đó:

- `L`: số đơn vị trung bình trong **phạm vi hệ thống được xét**.
- `λ`: thông lượng trung bình đi qua phạm vi đó.
- `W`: thời gian trung bình một đơn vị lưu trong phạm vi ấy.

Nếu chỉ xét **hàng đợi chờ**, dùng `L_q` và `W_q`. Nếu xét toàn pipeline từ lúc nhận đến lúc hoàn tất, phải tính cả các bản ghi in-flight và thời gian phục vụ. Không dùng `L_q` để suy ra end-to-end latency nếu thiếu giai đoạn xử lý.

Ví dụ một hệ thống ổn định hoàn tất trung bình **500 bản ghi/giây**, và một bản ghi chờ trung bình **2 giây** trước khi được lấy xử lý. Khi đó độ sâu queue trung bình tương ứng:

\[
L_q = 500 \times 2 = 1{,}000\ \text{bản ghi}.
\]

Đây là quan hệ **giá trị trung bình**, không khẳng định mọi bản ghi đều chờ 2 giây, cũng không dự đoán được `p99` khi tải tăng đột biến. Với hệ thống quá tải và backlog vẫn tăng, các giả định trạng thái ổn định không còn phù hợp để suy diễn đơn giản.

**Bài học:** queue depth hữu ích nhưng phải đọc cùng **thời gian chờ của bản ghi cũ nhất** và các phân vị latency. Queue có 1.000 bản ghi có thể rất lành mạnh với xử lý 100.000 bản ghi/giây, nhưng là dấu hiệu nghiêm trọng với tốc độ chỉ 10 bản ghi/giây.

## 4. Backpressure: kiểm soát việc nhận trách nhiệm

**Backpressure** là tín hiệu hoặc cơ chế để nguồn gửi **giảm, tạm dừng hoặc bị từ chối** khi phía xử lý không còn đủ năng lực. Nó có thể xuất hiện từ nhiều lớp:

- HTTP API từ chối hoặc giới hạn request; phản hồi `429 Too Many Requests` hoặc `503 Service Unavailable` theo nguyên nhân và hợp đồng, có thể kèm `Retry-After`.
- Consumer của broker tạm dừng lấy thêm message, giảm prefetch hoặc giới hạn số message in-flight.
- Một pipeline streaming có cơ chế yêu cầu theo nhu cầu (*demand*) hoặc cửa sổ tín dụng.
- Một bộ đọc file/stream dừng đọc thêm trong lúc các buffer nội bộ đang bận.
- Producer bên trong chương trình chỉ tiếp tục khi vùng đệm còn chỗ.

Không phải mọi hệ thống có thể báo ngược đến nguồn. Một cảm biến gửi dữ liệu theo tốc độ cố định có thể không chờ; lúc đó phải có chính sách **lưu bền, lấy mẫu, giảm độ phân giải, cách ly hoặc từ chối có ghi nhận**, tùy mức độ quan trọng của dữ liệu.

### Các cách xử lý khi hàng đợi đầy

| Chính sách | Cách hoạt động | Khi nào phù hợp/cần cảnh giác |
| --- | --- | --- |
| **Chờ có giới hạn** | Producer đợi đến khi có dung lượng, có timeout/cancel | Áp dụng khi giao thức hỗ trợ backpressure và không giữ tài nguyên vô hạn |
| **Từ chối minh bạch** | Trả lỗi có thể thử lại | Dữ liệu có thể được giữ ở producer; cần retry có giới hạn |
| **Spill sang lưu trữ bền** | Chuyển vùng chờ sang disk/broker | Phải quản lý dung lượng và giới hạn I/O |
| **Drop newest** | Bỏ bản ghi mới | Chỉ khi hợp đồng chấp nhận mất mẫu và có metric |
| **Drop oldest** | Bỏ bản ghi cũ để ưu tiên dữ liệu mới | Phù hợp với một số luồng hiển thị real-time, **không** phù hợp mọi audit/transaction |
| **Coalesce/aggregate** | Gộp cập nhật cùng khóa hoặc tính số liệu tổng | Chỉ khi phép gộp giữ đúng ngữ nghĩa, thời điểm và thứ tự |
| **Cách ly nguồn gây tải quá mức** | Giới hạn theo tenant/producer | Giảm nguy cơ một nguồn làm đói các nguồn khác |

**Không có một cách overflow tốt cho mọi dữ liệu.** Sự kiện thanh toán hoặc giao dịch cần độ bền, xử lý lặp và báo lỗi rõ; mẫu đo nhiệt độ chỉ dùng cho biểu đồ nhanh có thể cho phép bỏ một số mẫu theo chính sách đã công bố. Đánh đồng hai loại này sẽ tạo lỗi nghiệp vụ rất khó phát hiện.

### Giới hạn theo byte, không chỉ số bản ghi

Một queue chứa 10.000 bản ghi nhỏ rất khác queue có 10.000 payload hàng megabyte. Nên cân nhắc cả:

- `maxPendingItems`: số message đang chờ.
- `maxInFlightItems` hoặc số lô đang xử lý.
- `maxBufferedBytes`: byte mà hệ thống giữ trong hàng đợi và buffer.
- Kích thước tối đa **một** message.
- Overhead của object, metadata, string, GC, serialization và bản sao trung gian.

Ví dụ 12.000 payload, trung bình mỗi payload **2 KiB**, đã có khoảng:

\[
12{,}000 \times 2\ \text{KiB}
=24{,}000\ \text{KiB}
\approx 23.44\ \text{MiB}
\]

**chỉ cho payload**. Bộ nhớ thực thường lớn hơn. Không dùng kích thước trung bình để bỏ qua giới hạn tối đa cho message đặc biệt lớn.

## 5. Chọn điều kiện đóng lô: số lượng, kích thước và thời gian

Một **batch** là một nhóm bản ghi được xử lý như một đơn vị công việc trong một lần gọi xuống worker hoặc sink. Gom lô thường có lợi nếu mỗi lần gọi có chi phí cố định: mở transaction, gọi RPC, gửi request, cấp phát setup hoặc lấy khóa.

Nhưng không nên chỉ có điều kiện “đủ `B` bản ghi mới xử lý”: khi tải thấp, bản ghi đầu lô có thể chờ mãi.

Ba điều kiện hữu ích:

1. **`maxItems`:** đạt tối đa số bản ghi được phép trong một lô.
2. **`maxBytes`:** đạt ngưỡng byte mà sink cho phép, không để payload lớn làm vỡ giới hạn.
3. **`maxWaitMs`:** bản ghi đầu lô đã chờ đủ lâu thì flush lô hiện có, kể cả chưa đầy.

Một lô được lấy khi **đủ điều kiện theo số lượng hoặc hết thời gian chờ**; khi có giới hạn byte, không được vượt byte limit. Nếu một message riêng lẻ lớn hơn giới hạn cho phép thì phải từ chối/cách ly riêng; không âm thầm chia payload nếu không có hợp đồng chia.

### Thời gian xử lý theo kích thước lô

Một mô hình gần đúng:

\[
t(B) \approx t_{\text{fixed}} + B\cdot t_{\text{item}},
\qquad
\mu_{\text{worker}}(B) \approx \frac{B}{t(B)}.
\]

Ví dụ giả định cho một worker:

- Chi phí cố định cho một lần ghi: `20 ms`.
- Chi phí tăng thêm mỗi bản ghi: `0.15 ms`.

Khi `B = 20`, thời gian một lô là `20 + 20×0.15 = 23 ms`, tức thông lượng lý tưởng khoảng `20/0.023 ≈ 870 bản ghi/giây`.

Khi `B = 200`, thời gian một lô là `20 + 200×0.15 = 50 ms`, tức khoảng `200/0.05 = 4.000 bản ghi/giây`.

Đây chỉ là **mô hình nếu chi phí tuyến tính và worker luôn bận**. Trên hệ thống thật, sink có thể có giới hạn transaction, kích thước request, khóa, memory pressure hoặc mức bão hòa I/O. Lô lớn có thể tăng throughput nhưng làm tăng latency của message đầu tiên, kích thước retry và hậu quả khi cả lô thất bại.

### Vì sao `maxWaitMs` quan trọng?

Nếu `maxItems = 200`, tốc độ đến chỉ `20 bản ghi/giây` và không có điều kiện flush theo thời gian, lô đầu có thể mất gần **10 giây** mới đủ, ngay cả khi xử lý thực tế chỉ cần vài chục mili-giây. Với `maxWaitMs = 100 ms`, message đến đầu lô có thể được lấy khi chưa đủ 200 bản ghi.

**`maxWaitMs` không phải cam kết end-to-end latency tối đa.** Message còn có thể chờ vì quá nhiều lô đã sẵn sàng nhưng worker bận, rate limiter cạn quota, sink chậm hoặc retry. Timer cũng cần được scheduler gọi đúng lúc; một điều kiện nằm trong code mà không có timer thực thì không tự flush lúc tải thấp.

## 6. Một mô hình TypeScript: bounded queue với quyền lấy lô tường minh

Ví dụ dưới đây minh họa **hàng đợi trong RAM**, có dung lượng tối đa tính trên bản ghi **đang chờ + đang xử lý**, đóng lô theo số lượng hoặc thời gian, và giữ quyền sở hữu mỗi lô cho tới khi `ack` hoặc `requeue`. Chưa có lưu bền, distributed lease hay retry delay: đây là mô hình để hiểu bất biến, **không phải broker production**.

Đầu vào là một bản ghi quan sát:

~~~ts
type EventRecord = Readonly<{
  messageId: string;
  tenantId: string;
  value: number;
}>;

type Queued<T> = Readonly<{
  value: T;
  queuedAtMs: number;
}>;

type BatchLease<T> = Readonly<{
  leaseId: number;
  items: readonly T[];
}>;

class MemoryBatchInbox<T> {
  private readonly waiting: Queued<T>[] = [];
  private readonly inFlight = new Map<number, readonly Queued<T>[]>();
  private nextLeaseId = 1;

  constructor(
    private readonly capacityItems: number,
    private readonly batchSize: number,
    private readonly maxWaitMs: number,
    private readonly maxInFlightBatches: number
  ) {
    if (
      !Number.isSafeInteger(capacityItems) || capacityItems <= 0 ||
      !Number.isSafeInteger(batchSize) || batchSize <= 0 ||
      batchSize > capacityItems ||
      !Number.isFinite(maxWaitMs) || maxWaitMs < 0 ||
      !Number.isSafeInteger(maxInFlightBatches) ||
      maxInFlightBatches <= 0
    ) {
      throw new Error("Cấu hình queue không hợp lệ");
    }
  }

  // Dung lượng tính cả items đã giao cho worker nhưng chưa ACK.
  get outstandingItems(): number {
    let count = this.waiting.length;
    for (const batch of this.inFlight.values()) {
      count += batch.length;
    }
    return count;
  }

  offer(item: T, nowMs: number): boolean {
    if (!Number.isFinite(nowMs) || nowMs < 0) {
      throw new Error("Thời điểm không hợp lệ");
    }
    if (this.outstandingItems >= this.capacityItems) {
      return false; // Backpressure; không nhận trách nhiệm.
    }

    this.waiting.push({ value: item, queuedAtMs: nowMs });
    return true;
  }

  takeReady(nowMs: number): BatchLease<T> | undefined {
    if (!Number.isFinite(nowMs) || nowMs < 0) {
      throw new Error("Thời điểm không hợp lệ");
    }
    if (
      this.inFlight.size >= this.maxInFlightBatches ||
      this.waiting.length === 0
    ) {
      return undefined;
    }

    const oldest = this.waiting[0]!;
    const elapsed = Math.max(0, nowMs - oldest.queuedAtMs);
    if (
      this.waiting.length < this.batchSize &&
      elapsed < this.maxWaitMs
    ) {
      return undefined; // Lô chưa đầy, chưa tới hạn.
    }

    const batch = this.waiting.splice(0, this.batchSize);
    const leaseId = this.nextLeaseId++;
    this.inFlight.set(leaseId, batch);

    return { leaseId, items: batch.map((x) => x.value) };
  }

  ack(leaseId: number): void {
    if (!this.inFlight.delete(leaseId)) {
      throw new Error("Lease không còn hiệu lực");
    }
  }

  requeue(leaseId: number): void {
    const batch = this.inFlight.get(leaseId);
    if (!batch) throw new Error("Lease không còn hiệu lực");

    this.inFlight.delete(leaseId);
    // Bảo toàn thứ tự trong riêng lô. Không hứa giữ
    // thứ tự toàn cục khi có nhiều lô đang xử lý.
    this.waiting.unshift(...batch);
  }
}
~~~

Tính chất của mô hình:

- `offer` trả `false` khi hệ thống đã nhận trách nhiệm cho đủ `capacityItems`, kể cả các bản ghi **in-flight**. Bên gọi phải xử lý từ chối theo hợp đồng, không bỏ dữ liệu mà vẫn trả “accepted”.
- `takeReady` chỉ cấp lô mới nếu có slot xử lý rảnh; thông số `maxInFlightBatches` giới hạn **số lô đang được cấp quyền**, không tạo worker thật.
- `ack` xóa quyền đang xử lý và trả lại capacity **chỉ sau khi công việc đã thành công**.
- `requeue` đưa bản ghi trở lại hàng chờ mà không mất capacity đã dự trữ; nhưng **không có backoff** và có thể retry nóng nếu caller chạy liên tục. Production phải thêm delayed retry, giới hạn thử lại và DLQ.
- Queue dùng `Array.splice`/`unshift` cho dễ đọc; các thao tác đó có thể cần dịch phần tử `O(n)`. Với lưu lượng lớn, nên dùng deque/ring buffer hoặc broker thích hợp và đo chi phí.
- `nowMs` được truyền vào để dễ kiểm thử. Trong ứng dụng thật, thời gian chờ nên dựa vào đồng hồ **đơn điệu** (*monotonic clock*) cùng một tiến trình; không dùng timestamp của thiết bị gửi để quyết định tuổi trong hàng đợi.
- Class có trạng thái **mutable nhưng được đóng trong một owner**. Hàm xử lý dữ liệu của worker có thể vẫn tách biệt và thuần; không phải mọi biến mutable đều cần loại bỏ.

### Chạy minh họa với mốc thời gian tường minh

~~~ts
const inbox = new MemoryBatchInbox<EventRecord>(4, 3, 100, 1);

const a: EventRecord = {
  messageId: "E-1", tenantId: "T-A", value: 10,
};
const b: EventRecord = {
  messageId: "E-2", tenantId: "T-A", value: 20,
};
const c: EventRecord = {
  messageId: "E-3", tenantId: "T-B", value: 30,
};
const d: EventRecord = {
  messageId: "E-4", tenantId: "T-B", value: 40,
};
const e: EventRecord = {
  messageId: "E-5", tenantId: "T-A", value: 50,
};

console.log(inbox.offer(a, 0));   // true
console.log(inbox.offer(b, 10));  // true
console.log(inbox.takeReady(15)); // undefined: mới 2/3, chưa quá 100 ms
console.log(inbox.offer(c, 20));  // true
console.log(inbox.offer(d, 30));  // true
console.log(inbox.offer(e, 40));  // false: đã nhận 4/4

const first = inbox.takeReady(40)!;
console.log(first.items.map((x) => x.messageId));
// ["E-1", "E-2", "E-3"]

console.log(inbox.outstandingItems); // 4: gồm 3 in-flight và 1 chờ
console.log(inbox.takeReady(41));    // undefined: chỉ cho 1 lô in-flight
inbox.ack(first.leaseId);            // chỉ demo sau khi coi đã xử lý xong

console.log(inbox.takeReady(129));   // undefined: E-4 mới chờ 99 ms
const second = inbox.takeReady(130)!;
console.log(second.items.map((x) => x.messageId)); // ["E-4"]
inbox.ack(second.leaseId);
console.log(inbox.outstandingItems); // 0
~~~

Đây là **simulation đồng bộ** theo các mốc `nowMs`, không dùng timer thật. Nếu không có producer mới sau `t=30`, một worker/scheduler thực phải đánh thức ở hạn flush; chỉ kiểm tra hàng đợi khi có message mới sẽ khiến lô nhỏ bị giữ lại vô hạn.

## 7. Worker xử lý lô: nhận quyền, commit, rồi mới ACK

Một worker có thể nhận `BatchLease<T>` rồi đưa các item vào hàm xử lý riêng. Phân biệt rõ:

1. **Xử lý dữ liệu**: chuẩn hóa, kiểm tra, tính toán trên một lô, có thể dùng hàm thuần.
2. **Tác dụng phụ**: ghi DB, gọi API, gửi dữ liệu sang sink.
3. **Xác nhận**: chỉ ACK khi sink đã trả thành công theo hợp đồng cần thiết.

Một interface minh họa:

~~~ts
interface BatchSink<T> {
  // Hợp đồng: thành công khi toàn bộ lô đã được commit bền vững,
  // hoặc có cơ chế idempotent chính xác cho từng item.
  writeIdempotent(items: readonly T[]): Promise<void>;
}

async function handleLease<T>(
  inbox: MemoryBatchInbox<T>,
  lease: BatchLease<T>,
  sink: BatchSink<T>
): Promise<"committed" | "retry"> {
  try {
    await sink.writeIdempotent(lease.items);
    inbox.ack(lease.leaseId);
    return "committed";
  } catch {
    inbox.requeue(lease.leaseId);
    return "retry";
  }
}
~~~

**Điều kiện rất quan trọng:** `writeIdempotent` phải thật sự có hợp đồng chống ghi lặp và xử lý lỗi từng phần. Việc chỉ **đặt tên method** không làm sink tự idempotent. Ví dụ một giao dịch ghi toàn bộ lô có thể thành công/thất bại nguyên tử; nếu sink cho kết quả **một phần** thì phải quản lý kết quả theo từng item để không ACK nhầm hoặc ghi trùng khi retry cả lô.

Sau khi `handleLease` trả `"retry"`, **không được gọi liên tục ngay lập tức** để retry trong vòng lặp nóng. Phải trì hoãn có backoff, giới hạn lần thử và cách ly lỗi cố định. `requeue` ở mô hình trong RAM không hẹn giờ; lớp orchestration cần lập lịch lần thử tiếp theo.

Và nhớ rằng: tiến trình có thể chết **sau khi sink commit nhưng trước khi `ack`**. Một queue trong RAM sẽ mất cả message và trạng thái lease khi tiến trình chết. Muốn đảm bảo giao tin đáng tin cậy khi restart, cần broker/lưu trữ bền với cơ chế lease/ACK/visibility timeout thích hợp, **không** dùng mô hình memory queue ở trên cho nghiệp vụ cần bảo toàn.

### Tách xử lý thuần khỏi hạ tầng

~~~ts
type ValidatedEvent = Readonly<{
  messageId: string;
  tenantId: string;
  value: number;
}>;

function validateBatch(
  events: readonly EventRecord[]
): readonly ValidatedEvent[] {
  const ids = new Set<string>();

  return events.map((event) => {
    if (
      !event.messageId ||
      !event.tenantId ||
      !Number.isFinite(event.value)
    ) {
      throw new Error("Dữ liệu đầu vào không hợp lệ");
    }
    if (ids.has(event.messageId)) {
      throw new Error("ID trùng trong lô: " + event.messageId);
    }
    ids.add(event.messageId);

    return {
      messageId: event.messageId,
      tenantId: event.tenantId,
      value: event.value,
    };
  });
}
~~~

`validateBatch` không biết DB, broker hoặc timer. Nó chỉ nhận dữ liệu và trả dữ liệu đã kiểm tra. Kiểm tra trùng **trong lô** không thay cho idempotency khi cùng message được giao lại trong **lô khác**. Khi nhận JSON thật, phải kiểm tra cả hình dạng `unknown` ở ranh giới trước khi dùng kiểu `EventRecord`.

## 8. Giới hạn tốc độ xử lý bằng rate limiter và số worker

Có hai công tắc thường bị nhầm:

- **Concurrency limit:** tối đa có bao nhiêu lô hoặc request đang xử lý **đồng thời**.
- **Rate limit:** cho phép bắt đầu/xử lý tối đa bao nhiêu item hoặc byte trong **một khoảng thời gian**, có thể cho phép burst trong giới hạn.

Ví dụ `maxInFlightBatches = 4` không nói mỗi giây có bao nhiêu message được gửi: nếu mỗi lô ghi trong 20 ms, thông lượng tiềm năng khác với khi sink mất 2 giây. Ngược lại, giới hạn 500 item/giây không tự ngăn một lô mất nhiều phút chiếm một kết nối.

### Mô hình tổng năng lực

Nếu một lô `B` item mất trung bình `t(B)` giây và có `c` worker hữu ích, mức tối đa **lý tưởng** chỉ xét worker là:

\[
\mu_{\text{ideal}} \approx \frac{cB}{t(B)}.
\]

Nhưng thông lượng hiệu dụng bị giới hạn bởi nhiều điểm:

\[
\mu_{\text{effective}} \leq
\min(
\mu_{\text{workers}},
\mu_{\text{sink}},
\mu_{\text{CPU}},
\mu_{\text{network}},
\mu_{\text{rate limit}}
).
\]

Thực tế các nút thắt có thể tác động lẫn nhau; công thức `min` chỉ là giới hạn khái quát, **không** dự đoán chính xác mọi hệ thống.

Tăng worker đôi khi **giảm** throughput do:

- Pool kết nối DB hoặc API đích đã bão hòa.
- Ghi nhiều lô tranh chấp khóa/transaction.
- CPU dành nhiều thời gian context switch, GC hoặc serialization.
- Bộ nhớ in-flight tăng; dữ liệu không còn phù hợp cache.
- Sink trả `429` và retry khiến lưu lượng thực tăng thêm.

Với tác vụ I/O-bound, nhiều request bất đồng bộ có thể giúp tận dụng thời gian chờ. Với tác vụ CPU-bound trong một JavaScript event loop, gọi nhiều `Promise` **không tạo thêm lõi CPU**; muốn song song thực tế cần Worker, process hoặc nền tảng thực thi hỗ trợ cùng thiết kế chuyển/chia sẻ buffer.

### Token bucket cho giới hạn tốc độ khởi phát

Một **token bucket** có tốc độ nạp `ratePerSec` và dung lượng `burst`. Mỗi item tiêu thụ một token; nếu thiếu token, worker chưa được gửi lô mới. Ví dụ này giới hạn **số item được bắt đầu**, không đo số item hoàn tất thành công.

~~~ts
class TokenBucket {
  private tokens: number;
  private lastMs: number;

  constructor(
    private readonly ratePerSec: number,
    private readonly burst: number,
    startMs: number
  ) {
    if (
      !Number.isFinite(ratePerSec) || ratePerSec <= 0 ||
      !Number.isFinite(burst) || burst <= 0 ||
      !Number.isFinite(startMs)
    ) {
      throw new Error("Cấu hình rate limit không hợp lệ");
    }
    this.tokens = burst;
    this.lastMs = startMs;
  }

  trySpend(amount: number, nowMs: number): boolean {
    if (!Number.isFinite(amount) || amount <= 0 ||
        !Number.isFinite(nowMs) || nowMs < this.lastMs) {
      throw new Error("Tham số token bucket không hợp lệ");
    }

    const elapsedSec = (nowMs - this.lastMs) / 1000;
    this.tokens = Math.min(
      this.burst,
      this.tokens + elapsedSec * this.ratePerSec
    );
    this.lastMs = nowMs;

    if (amount > this.tokens) return false;
    this.tokens -= amount;
    return true;
  }
}

const quota = new TokenBucket(600, 600, 0);
console.log(quota.trySpend(200, 0)); // true
console.log(quota.trySpend(200, 0)); // true
console.log(quota.trySpend(200, 0)); // true
console.log(quota.trySpend(200, 0)); // false
console.log(quota.trySpend(200, 1000)); // true: nạp lại sau 1 giây
~~~

Nếu `amount > burst`, lô sẽ **không bao giờ** đủ token để chạy. Bởi vậy phải đặt `batchSize ≤ burst`, chia lô phù hợp hoặc chọn mô hình giới hạn khác. Token bucket phải được dùng **trước lúc bắt đầu gửi tới sink**, không phải sau khi đã gửi. Trong một hệ phân tán, mỗi worker có token bucket riêng có thể khiến tổng tốc độ **cao hơn** giới hạn chung; khi cần quota toàn cục, phải có cơ chế phối hợp hoặc phân bổ quota.

## 9. ACK, retry, idempotency và DLQ: giữ dữ liệu đúng khi có lỗi

Trong môi trường thực tế, một lần xử lý có thể gặp timeout dù sink **đã commit thành công**. Worker không thể luôn phân biệt “request chưa tới” với “request đã xử lý nhưng phản hồi bị mất”. Do đó, hệ thống thường cần chấp nhận khả năng **giao ít nhất một lần (at-least-once)** và bảo vệ sink khỏi tác dụng của message lặp.

### Idempotency theo định danh message

Ví dụ hai lần giao cùng `messageId = "E-42"`. Một cơ sở dữ liệu có thể dùng ràng buộc unique theo phạm vi nghiệp vụ, hoặc bảng đánh dấu message đã xử lý:

~~~text
BEGIN TRANSACTION

  Kiểm tra / chèn khóa (tenantId, messageId) với unique constraint.
  Nếu đã có khóa cùng payload hợp lệ:
      Không áp dụng hiệu ứng nghiệp vụ lần hai.
  Nếu khóa bị tái dùng với payload khác:
      Từ chối và báo xung đột dữ liệu.
  Nếu đây là message mới:
      Kiểm tra và ghi dữ liệu nghiệp vụ.

COMMIT

Sau commit mới ACK với broker.
~~~

Đây là **giả mã giao dịch**, không phải cú pháp SQL thực thi trực tiếp. Việc chèn khóa và ghi kết quả phải có ranh giới transaction phù hợp, nếu không có thể đánh dấu “đã xử lý” nhưng hiệu ứng nghiệp vụ chưa được commit. Nếu sink là API bên ngoài, cần dùng idempotency key và hợp đồng thực tế của dịch vụ ấy; không thể tự giả định nó hỗ trợ exactly-once.

### Retry phải phân loại lỗi

| Nhóm lỗi | Cách xử lý thường hợp lý |
| --- | --- |
| Timeout hoặc lỗi mạng tạm thời | Retry có **exponential backoff + jitter**, giới hạn số lần |
| Sink trả `429`/quota | Tôn trọng `Retry-After` và giảm tốc độ khởi phát |
| DB quá tải hoặc deadlock | Retry theo chính sách có giới hạn, theo dõi tần suất |
| Payload sai schema/thiếu trường bắt buộc | Không retry vô hạn; cách ly để sửa dữ liệu |
| Không có quyền hoặc key bị từ chối vĩnh viễn | Xác minh quyền/cấu hình; không tạo retry storm |
| Lô có một item lỗi và nhiều item tốt | Tách kết quả theo item hoặc xử lý transaction theo chính sách được công bố |

Với retry lần `n`, một khoảng chờ minh họa:

\[
d_n = \min(d_{\text{cap}},\ d_0 \times 2^n)
\]

sau đó thêm **jitter** phù hợp để nhiều worker không thức dậy đồng loạt. Công thức chỉ mô tả phần backoff cơ bản; đừng quên giới hạn tuổi message, số lần thử và hậu quả của retry sau khi sink đã áp dụng một phần.

**DLQ** là nơi cách ly message không thể xử lý sau quy tắc đã chọn; nó không phải “thùng rác tự động bỏ quên”. Cần giữ định danh, nguồn, mã lỗi, số lần thử và thông tin đủ để xử lý lại **mà không ghi trùng**. Với dữ liệu nhạy cảm, cần kiểm soát quyền truy cập và thời gian lưu.

### Ordering và partition

Một queue FIFO không đồng nghĩa **mọi hiệu ứng cuối cùng được commit theo đúng thứ tự đã nhận** khi có nhiều worker, retry hoặc lô kết thúc khác thời điểm. Nếu đơn hàng cần xử lý `Created → Paid → Refunded` theo thứ tự, có thể:

- Partition theo `orderId` để các sự kiện cùng đơn đi qua một chuỗi xử lý có trật tự.
- Dùng version/sequence ở sink, từ chối hoặc chờ sự kiện đến sớm.
- Dùng thao tác ghi có điều kiện để không để trạng thái cũ ghi đè trạng thái mới.

Các partition độc lập có thể xử lý song song; **thứ tự toàn cục** thường không cần thiết và tốn chi phí. Phải nêu chính xác thứ tự nào là yêu cầu nghiệp vụ.

## 10. Fairness và nhiều nguồn: đừng để một tenant chiếm queue

Một queue dùng chung có thể bị một nguồn gửi lưu lượng rất lớn chiếm hết bộ nhớ hoặc slot xử lý. Ngay cả khi tổng throughput cao, một khách hàng khác vẫn có thể gặp `p99 latency` lớn bất thường.

Các chiến lược:

- **Quota theo tenant:** giới hạn tốc độ và/hoặc số bản ghi chờ của mỗi nguồn.
- **Nhiều queue/partition:** tách nguồn có đặc tính công việc khác nhau.
- **Round-robin có trọng số:** luân phiên phục vụ các queue với tỷ lệ được công bố.
- **Giới hạn in-flight theo nhóm:** tránh một nguồn chiếm toàn bộ kết nối DB.
- **Ưu tiên có kiểm soát:** cho tác vụ khẩn cấp ưu tiên nhưng có cơ chế tránh starvation của tác vụ thường.

Nếu dùng **strict priority** với lưu lượng ưu tiên cao luôn đầy, queue ưu tiên thấp có thể **không bao giờ được phục vụ**. Cần mô tả chính sách độ trễ tối đa/aging hoặc quota tối thiểu cho nhóm thấp khi nghiệp vụ yêu cầu.

Khi chia theo tenant, không được phá thứ tự theo `orderId` nếu các sự kiện cùng đơn có quan hệ phụ thuộc. **Khóa phân vùng và khóa idempotency** là một phần của hợp đồng, không phải tùy chọn tối ưu vô hại.

## 11. Liên hệ với bố trí bộ nhớ, AoS/SoA và xử lý theo lô

Bài toán kiểm soát hàng đợi có hai tầng hiệu năng **khác nhau nhưng liên quan**:

1. **Điều phối:** bao nhiêu dữ liệu được nhận, chờ, giao cho worker, ACK và retry.
2. **Xử lý trong một lô:** những trường nào được đọc/ghi và được bố trí ra sao để CPU xử lý hiệu quả.

Một batch nhận từ HTTP/broker thường là các object hoặc buffer tuần tự hóa. Khi worker cần tính một chỉ số số học trên hàng nghìn bản ghi, có thể **chuẩn hóa rồi chiếu có chủ đích** sang các cột số:

~~~ts
type NumericColumns = Readonly<{
  values: Float64Array;
}>;

function toNumericColumns(
  events: readonly ValidatedEvent[]
): NumericColumns {
  const values = new Float64Array(events.length);

  for (let i = 0; i < events.length; i++) {
    values[i] = events[i]!.value;
  }

  return { values };
}

function sumValues(columns: NumericColumns): number {
  let sum = 0;

  for (let i = 0; i < columns.values.length; i++) {
    sum += columns.values[i]!;
    if (!Number.isFinite(sum)) {
      throw new Error("Tổng không còn hữu hạn");
    }
  }

  return sum;
}

const input: readonly EventRecord[] = [
  { messageId: "E-1", tenantId: "T-A", value: 10 },
  { messageId: "E-2", tenantId: "T-B", value: 20 },
  { messageId: "E-3", tenantId: "T-A", value: 30 },
];

const values = toNumericColumns(validateBatch(input));
console.log(sumValues(values)); // 60
~~~

Ở đây, `EventRecord[]` là **AoS theo logic** (các trường đi cùng mỗi bản ghi), còn `Float64Array` là cột **SoA** cho một trường phục vụ phép quét. Không cần phải chiếu mọi message: nếu chỉ cộng ba giá trị **một lần**, chi phí tạo buffer có thể lớn hơn lợi ích của truy cập tuần tự.

Khi xử lý nhiều lần trên cùng batch hoặc dùng nhiều phép toán số, dạng cột liên tiếp có thể cải thiện tính cục bộ và thuận lợi cho một số phép **SIMD**. Nhưng dùng `TypedArray` **không đảm bảo** JavaScript engine phát lệnh SIMD; lợi ích phải được đo cả chi phí chuyển đổi, cấp phát và lifetime của buffer.

### ECS và scheduling ở phạm vi batch

Trong **ECS**, một system có thể chỉ xử lý các component phù hợp; ví dụ `MovementSystem` cập nhật `Position` từ `Velocity` trên một chunk. Các batch/chunk được lập lịch có **tập đọc/ghi** và quyền sở hữu rõ ràng. Với queue đầu vào đưa lệnh cập nhật component, cần xác định:

- Message nào được nhập vào tick hiện tại?
- Khi nào dữ liệu mới được công bố cho các system khác?
- Các batch có thể ghi vào cùng entity hoặc cùng component không?
- Có cần giữ thứ tự theo entity hoặc phiên bản?
- Mức xử lý song song có vượt giới hạn CPU và băng thông bộ nhớ không?

Không nên cho hai worker tùy ý sửa cùng vùng `TypedArray` mà chỉ dựa vào việc “chúng nhận hai lô khác nhau”. **Lô khác nhau không đảm bảo vùng ghi không chồng lấn**. Hợp đồng quyền sở hữu/chunk mới là điều kiện cần để song song hóa an toàn.

## 12. Những metric cần nhìn cùng nhau

Chỉ theo dõi số message “đã đọc từ queue” có thể gây hiểu nhầm: worker có thể lấy rất nhanh rồi giữ hàng nghìn message in-flight, trong khi sink ghi chậm. Nên phân biệt nhận trách nhiệm, đang xử lý và hoàn tất **thành công**.

| Metric | Câu hỏi cần trả lời |
| --- | --- |
| **Ingress rate** (items/s) | Nguồn gửi vào bao nhiêu? Có burst không? |
| **Success throughput** (items/s) | Sink thực sự commit được bao nhiêu? |
| **Queue depth và in-flight** | Dữ liệu đang chờ và đang được xử lý là bao nhiêu? |
| **Oldest queued age** | Bản ghi chờ lâu nhất đã chờ bao lâu? |
| **Queue wait / end-to-end latency** `p50/p95/p99` | Người gửi nhìn thấy độ trễ thế nào? |
| **Batch fill ratio** | Các lô có gần đầy không hay toàn flush vì timeout? |
| **Batch duration** và phân vị | Mỗi lô mất bao lâu ở các kích thước khác nhau? |
| **Worker utilization / in-flight cap** | Worker có bận, đang chờ sink hay chờ queue? |
| **Retry rate và retry backlog** | Có sự cố gây xử lý lặp và làm tăng tải không? |
| **DLQ count và tuổi** | Bao nhiêu message cần can thiệp? |
| **Rejection/429/pause rate** | Backpressure có đang được kích hoạt? |
| **Memory/GC/CPU/DB connection saturation** | Nút thắt nằm ở đâu? |
| **Thời gian xả backlog** | Sau burst hệ thống trở về trạng thái bình thường nhanh thế nào? |

Một phép đo `batch fill ratio` theo số item có thể định nghĩa:

\[
\text{fill ratio} = \frac{\text{items trong lô}}{\text{maxItems}}.
\]

Nếu giới hạn byte thường xuyên được chạm trước giới hạn item, cũng cần đo **fill ratio theo byte**. “Lô chỉ đầy 30%” không có nghĩa batching vô ích nếu sink có giới hạn kích thước request hoặc áp lực độ trễ buộc flush sớm.

### Đặt SLO theo trải nghiệm

Ví dụ minh họa một pipeline có thể quy định:

- `p95` end-to-end latency không quá 2 giây trong tải thường.
- Bản ghi cũ nhất trong queue không quá 5 giây nếu không xảy ra sự cố được công bố.
- Không ACK message khi chưa hoàn tất theo hợp đồng sink.
- Bản ghi không hợp lệ phải được cách ly và có thể truy vết, không im lặng biến mất.
- Từ chối nhận thêm khi vượt budget bộ nhớ/in-flight đã xác định.

Không dùng các ngưỡng trên như mặc định cho mọi ứng dụng. Với telemetry hiển thị real-time, yêu cầu có thể khác với thanh toán, audit hoặc ETL ban đêm. Các SLO phải gắn với **ý nghĩa nghiệp vụ** và nguồn lực thật.

## 13. Quy trình chọn batchSize, maxWait và concurrency

Một quy trình thử nghiệm có thể bắt đầu từ baseline đơn giản, sau đó thay **một tham số tại một thời điểm**:

1. **Xác minh dữ liệu và hợp đồng:** payload tối đa, kiểu, ID, ordering key, quy tắc duplicate, chính sách mất dữ liệu.
2. **Đo nguồn:** tốc độ bình thường, lưu lượng burst, độ lớn payload và phân bố theo tenant.
3. **Đo sink đơn lẻ:** latency theo kích thước lô, giới hạn request, transaction và phản hồi quota.
4. **Chọn queue budget:** memory/disk budget và số message in-flight; không dùng queue vô hạn để che nghẽn dài hạn.
5. **Chọn `maxItems` và `maxBytes`:** không vượt giới hạn sink; bảo đảm batch có thể dùng được với quota/rate limiter.
6. **Chọn `maxWaitMs`:** theo budget latency, có cơ chế timer thực tế; ghi nhận lô flush vì đầy hay hết hạn.
7. **Chọn concurrency:** tăng từ một worker, đo throughput thành công, p95/p99 và lỗi sink; dừng tăng khi chỉ làm tăng contention.
8. **Thiết kế backpressure:** 429/503, pause/prefetch, chờ có timeout hoặc lưu bền phù hợp.
9. **Thiết kế retry:** backoff + jitter, số lần tối đa, hạn tuổi, DLQ và cách phát lại an toàn.
10. **Đo toàn pipeline:** từ lúc nhận trách nhiệm tới commit/ACK, bao gồm serialization, validation, projection và GC.
11. **Thử burst và suy giảm sink:** không chỉ benchmark tải đều; kiểm tra xả backlog và hiệu ứng retry storm.
12. **Rà soát lại khi workload đổi:** một cấu hình tốt cho tải 100 item/s chưa chắc phù hợp với tải 10.000 item/s hoặc payload lớn hơn.

### Ma trận thử nghiệm gợi ý

| Thử nghiệm | Điều muốn biết |
| --- | --- |
| `B = 20, 100, 200` với `maxWait = 100 ms` | Đánh đổi latency/throughput |
| `maxWait = 20, 100, 500 ms` ở tải thấp | Các lô nhỏ bị giữ bao lâu? |
| `concurrency = 1, 2, 4, 8` | Tốc độ hoàn tất có tăng hay sink bão hòa? |
| Burst `900/s` trong 30 giây khi năng lực `600/s` | Queue có đủ budget và xả backlog không? |
| Sink timeout 10% request | Có retry storm hoặc ACK sai không? |
| Giao một message hai lần | Idempotency có ngăn hiệu ứng lặp không? |
| Một item sai trong lô 200 item | Có xác nhận nhầm hoặc giữ lô lỗi vô hạn không? |
| Producer lớn và producer nhỏ đồng thời | Có starvation hoặc tranh chấp quota không? |
| Dừng worker giữa commit và ACK | Có khôi phục và xử lý lặp an toàn không? |
| Restart ngay khi queue có dữ liệu | Dữ liệu đã nhận có được bảo toàn theo hợp đồng không? |

## 14. Kiểm thử hợp đồng bằng trường hợp cụ thể

Bộ test cần kiểm tra **đúng dữ liệu**, không chỉ số lượng item đã đi qua một vòng lặp.

| Tình huống | Kết quả mong đợi |
| --- | --- |
| Queue capacity 4, offer 5 message liên tiếp | Message thứ 5 bị từ chối rõ ràng |
| 3 message chờ với batchSize 3 | Có thể cấp một lô ngay |
| 1 message chờ 99 ms, maxWait 100 ms | Chưa tới hạn |
| 1 message chờ đủ 100 ms | Lô nhỏ được cấp khi worker rảnh |
| Đã đạt maxInFlightBatches | Không cấp thêm lô dù queue còn message |
| ACK một lô thành công | Giảm outstanding và giải phóng capacity |
| Requeue một lô lỗi | Items trở lại hàng chờ, không mất trách nhiệm |
| Sink commit rồi worker chết trước ACK | Giao lại không gây hiệu ứng nghiệp vụ lặp |
| Sink trả kết quả thành công một phần | Chỉ ACK đúng những item đã được commit, hoặc rollback toàn lô |
| Quá giới hạn byte với một payload | Từ chối/cách ly theo hợp đồng |
| Lỗi schema không thể phục hồi | Không retry vô hạn, đưa đến DLQ |
| Hai event cùng orderId có thứ tự | Trạng thái cuối không bị đảo do worker song song |
| Rate limiter hết token | Không bắt đầu gửi quá quota, nhưng không mất message |
| Hủy hoặc shutdown service | Message còn chờ và in-flight được xử lý theo chính sách drain/requeue/durability |

### Shutdown và drain

Một quy trình shutdown có kiểm soát thường gồm:

1. Ngừng nhận message mới hoặc báo backpressure.
2. Ngừng cấp thêm lô sau thời hạn phù hợp.
3. Cho lô đang chạy hoàn tất trong **grace period**.
4. ACK những message đã commit thành công.
5. Trả lại quyền giao/để broker redeliver những message chưa hoàn tất; nếu dùng queue RAM thì phải hiểu rằng không có bảo đảm khôi phục khi process bị kill.
6. Ghi metric, tình trạng backlog và kết thúc kết nối hạ tầng.

Không gọi “drain thành công” chỉ vì queue chờ đã rỗng: cần xét cả **in-flight**, retry delay và sink đã commit hay chưa.

## 15. Bài tập vận dụng

**Bài 1 – Tính backlog.** Một pipeline xử lý `μ = 800 item/s`, trong 40 giây có `λ = 1.050 item/s`. Tính backlog tăng thêm theo mô hình đơn giản. Sau burst, `λ = 550 item/s`, ước tính thời gian xả nếu `μ` giữ nguyên. *Đáp án đối chiếu:* `(1.050 - 800) × 40 = 10.000` bản ghi; tốc độ xả ròng 250/s nên cần khoảng 40 giây lý tưởng.

**Bài 2 – Dung lượng bộ đệm.** Queue giới hạn 15.000 message, trung bình payload 4 KiB. Tính dung lượng payload gần đúng và nêu ít nhất bốn khoản overhead không có trong số đó. Nếu có một message 20 MiB nhưng không có `maxBytes`, điều gì có thể xảy ra?

**Bài 3 – Flush theo thời gian.** Cho `batchSize = 100`, `maxWaitMs = 200`. Một message đến ở `t=0`, chỉ thêm 20 message trước `t=200`. Lô nào được xử lý? Điều gì sẽ sai nếu worker chỉ gọi `takeReady` mỗi khi có message mới?

**Bài 4 – Kiểm tra mô hình TypeScript.** Với `MemoryBatchInbox(4, 3, 100, 1)`, mô tả queue depth và outstanding sau bốn lần `offer`, một lần `takeReady` và `ack`. Thử gọi `requeue` với lease chưa ACK và so sánh với `ack`. Vì sao độ sâu chờ và outstanding khác nhau?

**Bài 5 – Batch và concurrency.** Với `t(B) = 20 ms + 0.15 ms × B`, tính thông lượng lý tưởng cho `B=20` và `B=200`. Nếu tăng từ một lên bốn worker nhưng sink chỉ chấp nhận 2.000 item/s, giải thích vì sao không thể nhân throughput hiệu dụng lên bốn lần.

**Bài 6 – Retry đúng.** Một lô 100 message được sink ghi 60 message rồi timeout. Thiết kế hai giải pháp: transaction toàn lô, hoặc commit theo item với khóa idempotency. Mô tả ACK, retry delay và DLQ; giải thích vì sao “retry cả lô mà không dedupe” sẽ sai.

**Bài 7 – Fairness.** Hai tenant `A` và `B` dùng chung queue; A gửi 2.000/s, B gửi 20/s và sink có khả năng 1.000/s. Hãy đề xuất quota, phân vùng và lịch round-robin để B không bị đói; quy tắc nào cần giữ nếu mỗi tenant có nhiều `orderId` cần thứ tự?

**Bài 8 – SoA theo lô.** Với 100.000 bản ghi đã được kiểm tra, tính tổng `value` theo hai cách: quét object trực tiếp và chuyển sang `Float64Array` trước. Đo cả thời gian tạo cột, thời gian quét một lần và 100 lần. Khi nào phép chiếu cột không đáng?

**Bài 9 – SLO và dấu hiệu quá tải.** Thiết kế dashboard gồm ingress rate, success throughput, queue depth, oldest age, in-flight, retry, DLQ và p95/p99 latency. Một tình huống có queue depth đứng yên nhưng oldest age tăng, bạn cần điều tra những giả thuyết nào?

**Bài 10 – Shutdown khi đang ghi.** Producer tạm dừng, worker đã lấy một lô 200 message; sink commit thành công nhưng phản hồi chưa về thì tiến trình dừng. Mô tả hành vi mong đợi của broker, sink idempotent và cơ chế ACK khi hệ thống khởi động lại.

## Ghi nhớ

**Kiểm soát hàng đợi và tốc độ xử lý lô là kiểm soát lượng công việc hệ thống đã nhận trách nhiệm, thời gian nó chờ và cách nó được xác nhận hoàn tất.** Hãy tách rõ `arrival rate`, `success throughput`, backlog, in-flight, queue wait và end-to-end latency. Đặt **giới hạn hữu hạn** cho cả số item và byte, dùng backpressure khi đầy, đóng lô theo số lượng/dung lượng/thời gian, đồng thời hạn chế worker và tốc độ gửi tới sink theo năng lực thực.

Đừng đánh đổi tính đúng lấy tốc độ: **ACK sau commit, retry có trì hoãn, idempotency, DLQ và thứ tự theo khóa** phải được thiết kế phù hợp với loại dữ liệu. Bên trong mỗi lô, Data Oriented Programming khuyến khích hàm xử lý tách khỏi I/O, biểu diễn dữ liệu theo mẫu truy cập, và chỉ dùng SoA, ECS, batch hoặc SIMD khi đo được lợi ích. **Tối ưu đúng là tối ưu toàn pipeline**, gồm thời gian chờ, chi phí bộ nhớ, tác dụng phụ và khả năng phục hồi — không phải chỉ làm cho một vòng lặp chạy nhanh.
