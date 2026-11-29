# Quản lý lịch chạy, công việc phụ thuộc và lần chạy chồng lấn

Một pipeline **DATA_PROCESSING** có thể được cấu hình chạy lúc 02:00 hằng ngày để đọc dữ liệu bán hàng, chuẩn hóa khách hàng, join với danh mục sản phẩm, tính doanh thu và xuất báo cáo. Nhưng việc **đồng hồ điểm 02:00** không bảo đảm các tệp đã đến đủ, các tác vụ trước đã hoàn thành hoặc một lần chạy hôm qua đã kết thúc.

Giả sử batch ngày 28-11 mất ba giờ thay vì một giờ như thường lệ. Đến giờ kích hoạt kế tiếp, hệ thống có thể tạo thêm một lần chạy, hai worker cùng ghi bảng đích, báo cáo bị nhân đôi hoặc một job đọc dữ liệu nguồn đang được tải dở. Bài toán không chỉ là cú pháp cron mà là **điều phối có trạng thái**: chạy *khi nào*, *sau điều kiện gì*, *được phép chạy đồng thời với cái gì* và *làm thế nào chứng minh kết quả đã được xuất bản đúng*.

Bài này thuộc chương **Quan sát và vận hành**. Trọng tâm là thiết kế lịch chạy, công việc phụ thuộc và chính sách chống chồng lấn cho pipeline batch, đồng thời chỉ ra các trường hợp liên quan đến streaming, xử lý phân tán, Java Collections/Stream API, kiểm soát trạng thái, cửa sổ thời gian, lỗi và kiểm chứng kết quả.

## 1. Tách lịch chạy, điều kiện sẵn sàng và lần thực thi

Ba câu hỏi sau cần được trả lời độc lập:

1. **Schedule – khi nào nên xem xét khởi chạy?** Ví dụ 02:00 mỗi ngày theo múi giờ nghiệp vụ, hoặc 15 phút một lần.
2. **Readiness/dependencies – đã đủ điều kiện chạy chưa?** Tệp nguồn đã nhận đủ và xác nhận checksum chưa? Job ingest của **cùng ngày dữ liệu** đã hoàn thành chưa? Bảng dimension tương ứng có đúng phiên bản không?
3. **Execution/concurrency – có thể bắt đầu một lần thực thi mới không?** Một job cùng khóa nghiệp vụ đã RUNNING hoặc COMPLETED chưa? Có worker khác đang sở hữu lượt chạy không? Chính sách retry/backfill là gì?

Một cron trigger có thể phát sinh đúng giờ mà **không được phép chạy** vì thiếu điều kiện đầu vào; ngược lại, dữ liệu sẵn sàng có thể đến trễ và cần khởi động một lượt chạy bổ sung ngoài lịch thông thường.

### Các mốc thời gian không nên đồng nhất

| Mốc | Ý nghĩa | Dùng để đo |
| --- | --- | --- |
| `scheduledAt` | Thời điểm kỳ vọng theo lịch. | Schedule lag và missed trigger. |
| `triggeredAt` | Thời điểm scheduler phát tín hiệu. | Độ lệch lịch và sự cố scheduler. |
| `readyAt` | Thời điểm các phụ thuộc và hợp đồng đầu vào đạt yêu cầu. | Data readiness/freshness lag. |
| `startedAt` | Thời điểm worker thật sự nhận quyền xử lý. | Queue wait và thời gian chờ tài nguyên. |
| `finishedAt` | Thời điểm mã xử lý kết thúc với trạng thái cụ thể. | Runtime và thất bại. |
| `publishedAt` | Thời điểm phiên bản đầu ra đã được kiểm tra và công bố. | Thời gian dữ liệu sẵn sàng cho downstream. |

**Job chạy xong không đồng nghĩa dữ liệu đã publish.** Một bước tổng hợp có thể tạo bảng staging thành công nhưng bước đối soát chưa đạt. Dashboard cần phân biệt cả trạng thái job lẫn trạng thái dataset.

## 2. Scheduler khác với orchestration

**Scheduler** quyết định thời điểm kích hoạt. **Orchestrator** điều phối các bước, phụ thuộc, retry, trạng thái, lịch sử và hành động khi một bước lỗi.

| Công cụ / cách làm | Chức năng chính | Điều cần tự bổ sung hoặc kiểm tra |
| --- | --- | --- |
| `ScheduledExecutorService` của Java | Gọi tác vụ sau một khoảng chờ hoặc định kỳ trong một JVM. | Bền vững lịch, lưu lịch sử, trigger khi tiến trình chết, phụ thuộc, lock nhiều node. |
| Spring `@Scheduled` | Khai báo lịch fixed-delay, fixed-rate hoặc cron trong ứng dụng Spring. | Trạng thái nghiệp vụ, phân quyền nhiều replica, không chạy chồng giữa các phiên bản triển khai. |
| cron hệ điều hành / Kubernetes CronJob | Kích hoạt theo lịch ở tầng hệ điều hành/cluster. | Phụ thuộc theo dữ liệu, semantics restart, kiểm soát ghi đích và chứng nhận kết quả. |
| Spring Batch | Mô hình Job/Step, trạng thái lần chạy, checkpoint, retry/skip theo cấu hình. | Lịch kích hoạt và quản lý phụ thuộc liên hệ tới nguồn ngoài nếu không có orchestration. |
| Workflow orchestrator (ví dụ Airflow/Dagster/Argo) | Định nghĩa DAG, dependency, scheduling, retry và quan sát workflow. | Tính đúng dữ liệu, tính idempotent, chất lượng nguồn và transaction đầu ra. |
| Streaming engine / consumer liên tục | Xử lý sự kiện theo dòng, checkpoint, state và watermark. | Lịch backfill, tác vụ downstream theo cửa sổ, phiên bản snapshot và publication gate. |

Không cần sử dụng đồng thời mọi công cụ. Chọn theo mức độ phức tạp: một tác vụ nội bộ nhỏ có thể dùng `@Scheduled` với lưu trạng thái phù hợp; pipeline nhiều nguồn và nhiều job phụ thuộc thường cần bộ điều phối và metadata bền vững.

## 3. Cron, múi giờ, daylight saving và lịch nghiệp vụ

Một cron expression mô tả **thời điểm dự kiến kích hoạt**, không phải thời điểm dữ liệu chắc chắn đã có. Cú pháp có thể khác giữa công cụ:

- Unix cron thường có **5 trường**: phút, giờ, ngày trong tháng, tháng, thứ.
- Spring `@Scheduled(cron = ...)` dùng **6 trường**: giây, phút, giờ, ngày trong tháng, tháng, thứ.
- Một số nền tảng khác có trường năm hoặc quy tắc đặc biệt; không sao chép cron mà chưa kiểm tra cú pháp của scheduler đích.

Ví dụ Spring:

```java
@Scheduled(cron = "0 15 2 * * *", zone = "Asia/Ho_Chi_Minh")
public void requestDailyAggregation() {
    coordinator.requestRunForPreviousBusinessDay();
}
```

Đây là đoạn trích trong một Spring bean đã bật scheduling. Nó yêu cầu kích hoạt khoảng **02:15 mỗi ngày theo múi giờ Asia/Ho_Chi_Minh**; phương thức `coordinator` phải tự xử lý dependency, claim và overlap. Lịch không bảo đảm chạy chính xác đến từng mili giây hoặc bảo đảm chỉ một replica thực thi trên toàn cluster.

### Chọn đúng múi giờ

`LocalDate` là **ngày nghiệp vụ**, còn `Instant` là mốc thời gian tuyệt đối. Để chọn ngày cần xử lý, phải dùng múi giờ nghiệp vụ:

```java
ZoneId businessZone = ZoneId.of("Asia/Ho_Chi_Minh");
Clock clock = Clock.system(businessZone);

LocalDate businessDate = LocalDate.now(clock).minusDays(1);
```

Nếu dùng `LocalDate.now()` không có `Clock` hoặc `ZoneId`, kết quả phụ thuộc múi giờ mặc định của JVM/container. Nếu chạy ở UTC và xử lý dữ liệu theo ngày Việt Nam, việc lấy ngày lùi một có thể không đúng ở thời điểm giao ngày.

**Daylight Saving Time (DST):** với múi giờ có đổi giờ, một số giờ địa phương không tồn tại hoặc lặp hai lần trong năm. Không mặc định “cron 02:30 mỗi ngày” luôn có đúng một lần kích hoạt. Phải xác định chính sách cho giờ bị bỏ qua và giờ bị lặp, rồi kiểm tra theo scheduler/version thực dùng. Múi giờ `Asia/Ho_Chi_Minh` hiện không có thay đổi DST thường niên, nhưng pipeline có thể vẫn xử lý dữ liệu từ các múi giờ khác.

### Lịch bị bỏ lỡ và catch-up

Nếu scheduler ngừng từ 02:00 hôm qua tới 10:00 hôm nay, phải lựa chọn:

- **Skip missed trigger:** không khởi chạy bù; phù hợp một số phép kiểm tra tức thời.
- **Catch up từng kỳ:** chạy bù các ngày/cửa sổ chưa hoàn thành.
- **Coalesce:** gộp nhiều trigger bỏ lỡ thành một lượt tính trạng thái mới nhất, nếu nghiệp vụ cho phép.
- **Backfill có kiểm soát:** tạo yêu cầu chạy bù theo khoảng ngày, giới hạn số job đồng thời và ưu tiên.

Không suy ra chính sách catch-up từ tên cron; cần cấu hình scheduler/orchestrator và metadata riêng. Một lịch chạy bù có thể đụng dữ liệu đang được xử lý bởi lịch bình thường, nên quy tắc chồng lấn vẫn áp dụng.

## 4. Công việc phụ thuộc là DAG có phiên bản dữ liệu

Giả sử báo cáo doanh thu ngày D cần ba nguồn:

1. `ingestOrders(D)`: tải đủ giao dịch ngày D và xác nhận manifest.
2. `loadProductCatalog(version)`: chuẩn bị danh mục sản phẩm có hiệu lực trong ngày D.
3. `validateOrders(D)`: kiểm tra schema, số lượng, duplicate và các quality gate.
4. `joinAndAggregate(D)`: join, lọc và tổng hợp.
5. `reconcile(D)`: đối soát kết quả với đầu vào.
6. `publish(D)`: công bố snapshot kết quả đã chứng nhận.

```mermaid
flowchart LR
    A[Ingest orders D] --> C[Validate orders D]
    B[Product catalog version] --> D[Join + aggregate D]
    C --> D
    D --> E[Reconcile D]
    E --> F{Quality gate đạt?}
    F -->|Có| G[Publish snapshot D]
    F -->|Không| H[Giữ staging + điều tra]
```

Đồ thị trên là **DAG – Directed Acyclic Graph**: các bước không tạo vòng phụ thuộc; thứ tự chạy được xác định bởi việc phụ thuộc đã hoàn thành và các điều kiện dữ liệu.

### Đúng Job nhưng sai ngày vẫn là sai dependency

Sai lầm phổ biến:

```text
Nếu "ingestOrders" có trạng thái COMPLETED bất kỳ → cho aggregate chạy.
```

Cách này có thể ghép dữ liệu ngày D với bảng ngày D−1. Điều kiện đúng phải gắn **khóa phân vùng/ngày nghiệp vụ và input version**:

```text
ingestOrders(businessDate=D, sourceVersion=V) == COMPLETED
AND datasetReady(orders, D, V) == TRUE
AND catalogVersionApplicableTo(D) == READY
AND qualityGate(orders, D, V) == PASS_OR_APPROVED_WARN
```

`COMPLETED` của bước kỹ thuật chưa đủ nếu dữ liệu chưa được xác nhận đầy đủ hoặc chưa vượt quality gate. Ở nhiều hệ thống, cần quan sát **dataset dependency** thay vì chỉ **job dependency**.

### Khi nào được coi là dữ liệu sẵn sàng?

Có thể xác định bằng một hoặc nhiều tín hiệu:

- Manifest/sentinel file được nguồn ghi **sau khi** upload xong, kèm danh sách tệp và checksum.
- Bảng staging có trạng thái `READY` cho ngày D cùng version đã đối soát.
- CDC/Kafka đã xử lý đến offset hoặc watermark phù hợp cho mốc cần publish.
- Kiểm tra nguồn dữ liệu đã ổn định trong một khoảng thời gian, nếu contract cho phép.
- Quy tắc schema, phân phối khóa, null, duplicate và completeness đạt ngưỡng chấp nhận.

Không nên dựa duy nhất vào điều kiện “tệp đã xuất hiện” khi nhà cung cấp còn đang ghi dở. Tương tự, sự kiện có timestamp D có thể đến sau nửa đêm hôm sau; phải có chính sách lateness và snapshot cutoff nếu cần kết quả cuối.

## 5. Mô hình Job, lần chạy và lịch sử thử lại

Để điều phối chính xác, phân biệt **định nghĩa công việc**, **đơn vị công việc logic** và **lần thử thực thi**.

| Thành phần | Ví dụ | Ý nghĩa |
| --- | --- | --- |
| Job definition | `aggregateSales` | Loại công việc/pipeline. |
| Business key | `2026-11-28, source-A, version-17` | Dữ liệu và phiên bản mà công việc xử lý. |
| Logical run / job instance | `aggregateSales|2026-11-28|v17` | Một đơn vị đầu ra không nên được publish hai lần ngoài chính sách. |
| Execution attempt | attempt 1, 2, 3 | Các lần chạy/khôi phục để hoàn thành cùng logical run. |
| Worker/lease owner | `worker-5` | Ai đang nhận trách nhiệm thực thi ở thời điểm hiện tại. |
| Publication version | `sales_daily@2026-11-28/v17` | Snapshot đầu ra cụ thể đã được chấp nhận. |

Một trạng thái tổng quát có thể gồm:

```mermaid
stateDiagram-v2
    [*] --> PENDING
    PENDING --> WAITING_DEPENDENCIES
    WAITING_DEPENDENCIES --> READY
    READY --> RUNNING
    RUNNING --> COMPLETED
    RUNNING --> FAILED
    RUNNING --> CANCELLED
    FAILED --> READY: Retry có kiểm soát
    COMPLETED --> [*]
    CANCELLED --> [*]
```

Đây là mô hình minh họa, không phải tên trạng thái chuẩn chung của mọi framework. Cần ghi riêng trạng thái **publication**, vì `COMPLETED` của mã xử lý có thể chưa bao gồm đối soát và ghi đích thành công.

Một schema logic có thể được chia thành:

```text
job_instance:
  job_name, business_date, input_version, status,
  created_at, last_started_at, last_finished_at, published_version

job_attempt:
  instance_id, attempt_no, owner_id, started_at, heartbeat_at,
  finished_at, exit_code, error_class, error_message_redacted

job_dependency:
  downstream_instance_id, upstream_instance_id,
  required_dataset_version, readiness_status

job_publication:
  dataset_name, business_date, output_version,
  quality_status, published_at, lineage_ref
```

**Bất biến quan trọng:** khóa logic `(job_name, business_date, input_version)` có ràng buộc duy nhất ở nơi lưu trạng thái bền vững. Lượt retry **không** tự tạo một dữ liệu nguồn hoặc phiên bản kết quả mới, trừ khi nghiệp vụ chủ động đổi input version. Mỗi attempt nên được giữ lại để truy vết, không ghi đè lịch sử lỗi bằng trạng thái cuối.

## 6. Các chính sách xử lý chạy chồng lấn

“Overlap” xảy ra khi một lượt kích hoạt mới đến lúc lượt trước vẫn đang chạy hoặc một worker khác đã nhận cùng đơn vị công việc.

| Chính sách | Hành vi | Khi phù hợp | Rủi ro / lưu ý |
| --- | --- | --- | --- |
| **FORBID / SKIP** | Không bắt đầu lượt mới khi đã có lượt xung đột. | Job ghi đích không idempotent hoặc không thể chạy song song cùng partition. | Nếu bỏ trigger vĩnh viễn sẽ mất kỳ dữ liệu; cần ghi nhận và catch-up. |
| **QUEUE** | Ghi yêu cầu mới vào hàng đợi bền vững để chạy sau. | Cần xử lý đủ mọi kỳ/ngày, nhưng chỉ cho một lượt đồng thời. | Queue có thể tăng không giới hạn; cần giới hạn backlog và ưu tiên. |
| **ALLOW** | Cho chạy song song. | Các kỳ dữ liệu độc lập, output partition tách biệt, đủ tài nguyên. | Nếu cùng bảng/khóa hoặc update chung state sẽ tạo race. |
| **REPLACE / CANCEL** | Yêu cầu dừng lượt cũ rồi chạy lượt mới. | Tác vụ làm mới snapshot có thể hủy và thay thế an toàn. | Yêu cầu hủy không đồng nghĩa worker đã dừng; cần fence, cleanup và publish an toàn. |
| **COALESCE** | Gộp nhiều yêu cầu cùng phạm vi thành một lượt cập nhật. | Tính lại trạng thái mới nhất, không cần lưu từng kỳ riêng. | Không phù hợp khi mọi kỳ phải được kiểm toán hoặc có dữ liệu tách biệt. |

**Chạy cùng loại job** không nhất thiết là chồng lấn nguy hiểm. Hai lượt xử lý ngày 27 và 28 có thể chạy đồng thời nếu đọc/ghi partition riêng và không tranh chấp trạng thái chung. Ngược lại, hai lượt cùng ngày D nhưng có version nguồn khác nhau có thể xung đột ở `publish(D)` nếu cả hai cố cập nhật con trỏ “latest”.

Nên định nghĩa một **concurrency key** riêng:

```text
concurrencyKey = jobName + businessDate + outputDataset

Ví dụ:
aggregateSales|2026-11-28|sales_daily
```

Khóa này có thể rộng hơn hoặc hẹp hơn logical run key. Chính sách phải bảo đảm **cùng một output partition không bị ghi bởi hai owner trái phép**, kể cả khi request xuất phát từ retry, nút khác, nút mới triển khai hoặc backfill.

### Chọn chính sách theo điểm ghi dữ liệu

- Đọc nhiều nguồn độc lập có thể ALLOW song song.
- Ghi cùng một bảng staging có version khác nhau có thể ALLOW nếu key/namespace tách biệt.
- Ghi đè bảng đích chung hoặc chuyển con trỏ “current” nên có **publication gate** tuần tự.
- Với streaming, hai consumer group độc lập có thể cùng đọc nhưng nếu cùng ghi một sink không idempotent sẽ có nguy cơ trùng kết quả.
- Với job nặng, cần giới hạn **max active runs toàn hệ thống**, không chỉ cấm overlap cùng khóa.

## 7. Java 17: ví dụ điều phối cục bộ với chống overlap và dependency

Ví dụ tự chứa sau minh họa một coordinator nhận yêu cầu tính doanh thu ngày hôm trước. Job `aggregate` chỉ được bắt đầu khi `ingest` của **đúng ngày** đã `COMPLETED`. Một `AtomicBoolean` ngăn hai lời gọi `tick()` trong cùng JVM cùng vào vùng xử lý; một bảng trạng thái trong bộ nhớ ngăn claim trùng logical run.

Ví dụ được thiết kế để học **quy tắc điều phối**, **không phải bộ khóa phân tán cho production**.

```java
import java.time.Clock;
import java.time.Instant;
import java.time.LocalDate;
import java.time.ZoneId;
import java.util.Map;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.atomic.AtomicBoolean;
import java.util.function.Consumer;

public final class LocalJobCoordinatorDemo {
    enum Status { RUNNING, COMPLETED, FAILED }
    record JobKey(String name, LocalDate businessDate) {}

    static final class RunRegistry {
        private final Map<JobKey, Status> states =
                new ConcurrentHashMap<>();

        boolean isCompleted(JobKey key) {
            return states.get(key) == Status.COMPLETED;
        }

        boolean claim(JobKey key) {
            AtomicBoolean claimed = new AtomicBoolean(false);
            states.compute(key, (unused, old) -> {
                if (old == null || old == Status.FAILED) {
                    claimed.set(true);
                    return Status.RUNNING;
                }
                return old;
            });
            return claimed.get();
        }

        void complete(JobKey key) {
            states.compute(key, (unused, old) -> {
                if (old != Status.RUNNING) {
                    throw new IllegalStateException("Not running: " + key);
                }
                return Status.COMPLETED;
            });
        }

        void fail(JobKey key) {
            states.computeIfPresent(key, (unused, old) ->
                    old == Status.RUNNING ? Status.FAILED : old);
        }
    }

    static final class Coordinator {
        private final Clock clock;
        private final RunRegistry runs;
        private final Consumer<LocalDate> aggregate;
        private final AtomicBoolean localBusy = new AtomicBoolean(false);

        Coordinator(
                Clock clock, RunRegistry runs,
                Consumer<LocalDate> aggregate) {
            this.clock = clock;
            this.runs = runs;
            this.aggregate = aggregate;
        }

        void tick() {
            LocalDate date = LocalDate.now(clock).minusDays(1);
            if (!localBusy.compareAndSet(false, true)) {
                System.out.println("SKIP: local run still active");
                return;
            }

            try {
                JobKey upstream = new JobKey("ingest", date);
                if (!runs.isCompleted(upstream)) {
                    System.out.println("WAIT: ingest not complete for " + date);
                    return;
                }

                JobKey current = new JobKey("aggregate", date);
                if (!runs.claim(current)) {
                    System.out.println("SKIP: already running/completed " + date);
                    return;
                }

                try {
                    aggregate.accept(date);
                    runs.complete(current);
                    System.out.println("COMPLETED " + current);
                } catch (RuntimeException error) {
                    runs.fail(current);
                    throw error;
                }
            } finally {
                localBusy.set(false);
            }
        }
    }

    public static void main(String[] args) {
        Clock clock = Clock.fixed(
                Instant.parse("2026-11-29T02:00:00Z"),
                ZoneId.of("Asia/Ho_Chi_Minh"));

        RunRegistry runs = new RunRegistry();
        Coordinator coordinator = new Coordinator(
                clock, runs, date ->
                    System.out.println("Aggregating for " + date));

        coordinator.tick(); // WAIT: ingest chưa xong.
        LocalDate date = LocalDate.now(clock).minusDays(1);
        JobKey ingest = new JobKey("ingest", date);
        runs.claim(ingest);
        runs.complete(ingest);

        coordinator.tick(); // Chạy aggregate đúng một lần.
        coordinator.tick(); // SKIP: đã COMPLETED.
    }
}
```

### Vì sao ví dụ chưa đủ cho production?

- `ConcurrentHashMap` và `AtomicBoolean` chỉ có tác dụng **bên trong một JVM**. Khi scale thành hai replica, mỗi tiến trình có registry riêng và cùng có thể chạy.
- Nếu JVM chết giữa công việc, registry trong RAM mất hết trạng thái; không có lịch sử, lease hay khả năng khôi phục.
- `claim` cho retry khi trạng thái là FAILED, nhưng không có attempt ID, retry limit, backoff hoặc chính sách kết quả đã ghi một phần.
- Khi downstream cần **sẵn sàng dữ liệu**, trạng thái ingest COMPLETED chưa đủ; production phải kiểm tra manifest/quality gate/output version.
- Ví dụ xử lý một **ngày hôm trước tại thời điểm tick**, không tự điền mọi ngày bị bỏ lỡ. Backfill phải tạo và claim từng business date cụ thể.
- `aggregate.accept` được giả định đồng bộ. Nếu nó chỉ gửi tác vụ bất đồng bộ rồi trả về, không được đánh dấu COMPLETED trước khi có xác nhận kết quả cuối.
- Nếu lỗi là `Error` hoặc tiến trình bị kill, ví dụ không bảo đảm chuyển trạng thái FAILED; production cần recovery/heartbeat thay vì dựa vào `catch`.

Dù có giới hạn, ví dụ minh họa rõ ba phép kiểm tra khác nhau: **dependency → overlap/claim → chạy và cập nhật trạng thái**.

## 8. Đưa coordinator vào lịch mà không trộn lẫn trách nhiệm

Trong ứng dụng Spring, lịch kích hoạt có thể gọi vào coordinator:

```java
import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.stereotype.Component;

@Component
public class DailyTrigger {
    private final DailyJobService jobs;

    public DailyTrigger(DailyJobService jobs) {
        this.jobs = jobs;
    }

    @Scheduled(cron = "0 15 2 * * *", zone = "Asia/Ho_Chi_Minh")
    public void trigger() {
        jobs.requestForBusinessDate(
                java.time.LocalDate.now(
                    java.time.ZoneId.of("Asia/Ho_Chi_Minh"))
                .minusDays(1));
    }
}
```

Đoạn trích giả định có `DailyJobService` thuộc ứng dụng và cấu hình scheduling đã bật. `DailyJobService` phải kiểm tra sẵn sàng dữ liệu, claim bền vững, overlap, retry và trạng thái cuối. Sử dụng `Clock`/`ZoneId` được inject sẽ giúp kiểm thử ngày nghiệp vụ xác định hơn việc gọi `LocalDate.now(...)` trực tiếp trong production code.

**Không mặc định `@Scheduled` tạo distributed lock:** mỗi replica ứng dụng có thể thực hiện trigger riêng. Nếu cần chỉ một instance phát trigger, có thể dùng scheduler bên ngoài hoặc cơ chế leader election phù hợp, nhưng **dù chỉ có một trigger**, worker xử lý vẫn nên có idempotency/claim để chống retry, gửi lặp và lỗi failover.

### Fixed delay khác fixed rate

- **Fixed delay:** chờ một khoảng sau khi lượt gọi trước kết thúc rồi mới bắt đầu lượt tiếp theo trong phạm vi tác vụ được lập lịch.
- **Fixed rate:** cố duy trì khoảng thời gian giữa các lần kích hoạt theo lịch; thực thi có thể trễ khi tác vụ trước quá lâu hoặc executor không đủ luồng.
- **Cron:** kích hoạt theo thời gian lịch, chịu tác động của zone, DST, cấu hình cron và khả năng scheduler sẵn sàng.

Một số scheduler có hành vi không chạy chồng **các lần thực thi của cùng một tác vụ định kỳ** trong nội bộ executor, nhưng **không** suy ra toàn hệ thống an toàn khi có trigger thủ công, nhiều job definition hoặc nhiều ứng dụng chạy trên các node khác nhau.

## 9. Chống chạy trùng trên nhiều worker: claim bền vững, lease và fencing

Khi có nhiều replica hoặc cluster, cần một **nơi phân xử trạng thái dùng chung** như cơ sở dữ liệu với transaction/ràng buộc duy nhất, hoặc một cơ chế điều phối phân tán được thiết kế cho mục đích này.

### Quy trình claim theo khóa logic

```mermaid
flowchart TD
    T[Trigger mới / Retry / Backfill] --> K[Tính logicalRunKey + concurrencyKey]
    K --> R{Dependencies đã sẵn sàng?}
    R -->|Chưa| W[WAIT; ghi lý do và kiểm tra lại]
    R -->|Có| C{Atomic claim trong store chung}
    C -->|Thất bại| S[SKIP hoặc QUEUE theo policy]
    C -->|Thành công| L[Nhận owner + lease + fencing token]
    L --> P[Xử lý staging / checkpoint]
    P --> Q[Quality gate + đối soát]
    Q -->|Đạt| U[Commit/publish có kiểm tra ownership]
    Q -->|Không| F[FAILED/HOLD + bằng chứng]
    U --> D[COMPLETED + lịch sử attempt]
```

Các bước quan trọng:

1. Tạo **unique key** cho logical run và phạm vi output. Thiết lập ràng buộc duy nhất ở store bền vững.
2. Claim bằng thao tác **atomic** (transaction/conditional update) để chỉ một owner thắng cho khóa xung đột.
3. Ghi `attemptId`, `ownerId`, thời gian bắt đầu, `leaseUntil` và một **fencing token tăng đơn điệu** nếu kiến trúc có thể có worker bị treo rồi chạy lại.
4. Worker gia hạn lease/heartbeat trong lúc thực thi. Nếu mất quyền, worker cần dừng an toàn; không được mặc định nó nhận được tín hiệu dừng ngay.
5. Khi ghi kết quả, phải kiểm tra owner/fencing token **tại điểm ghi có hiệu lực**, hoặc dùng một cơ chế publish/commit giao dịch ngăn owner cũ tác động.
6. Sau khi xác nhận đích đã commit và quality gate đạt, cập nhật trạng thái kết thúc tương ứng.
7. Nếu worker chết hoặc lease hết hạn, recovery tạo **attempt mới**, không xóa lịch sử attempt cũ.

### Vì sao lease một mình chưa đủ?

Giả sử worker A giữ lock 60 giây. A bị stop-the-world GC trong 90 giây. Lease hết hạn, worker B nhận quyền xử lý. A tỉnh dậy và tiếp tục ghi dữ liệu. Nếu chỉ dựa vào “lock hết hạn nên B chạy”, **cả A lẫn B đều có thể cùng ghi**.

**Fencing token** giải quyết bằng cách gắn số thế hệ tăng dần với quyền sở hữu. Sink hoặc publication gate phải **từ chối thao tác từ token cũ**. Nếu sink không hỗ trợ kiểm tra token, cần xây dựng một điểm commit/publish có tính nguyên tử và giới hạn quyền ghi để ngăn owner cũ công bố. Chỉ tạo một số token rồi ghi vào log không tự bảo vệ dữ liệu.

### Trạng thái và dữ liệu phải nhất quán

Không nên ghi `COMPLETED` vào metadata trước khi dữ liệu đích thực sự được publish. Nếu metadata và dữ liệu ở hai hệ thống khác nhau, không mặc định có transaction nguyên tử xuyên hệ thống. Những phương án thường dùng:

- Ghi output vào **staging có version**, kiểm tra chất lượng, rồi đổi con trỏ publication bằng thao tác nguyên tử có điều kiện.
- Ghi với khóa idempotency, kiểm tra kết quả đã tồn tại trước khi retry.
- Dùng transaction/outbox hoặc protocol commit do sink hỗ trợ khi áp dụng được.
- Giữ trạng thái `COMMIT_UNKNOWN` hoặc tương đương khi không thể khẳng định kết quả sau mất kết nối, rồi đối soát trước khi retry.

Ví dụ, timeout khi gọi ghi database có thể xảy ra **sau** khi DB đã commit. Retry ngay không kiểm tra có thể tạo duplicate dù scheduler và lock hoạt động đúng.

## 10. Retry, backoff, timeout và dead-letter phải theo loại lỗi

Không phải lỗi nào cũng nên retry:

| Lỗi | Ví dụ | Chính sách gợi ý |
| --- | --- | --- |
| **Lỗi tạm thời** | Network timeout, broker unavailable, DB throttle. | Retry có giới hạn, exponential backoff có jitter, theo dõi SLA. |
| **Thiếu phụ thuộc** | Tệp chưa hoàn chỉnh, upstream chưa publish. | WAIT và kiểm tra lại theo sự kiện hoặc lịch; không xem là lỗi xử lý dữ liệu. |
| **Lỗi dữ liệu cố định** | Sai schema, khóa bắt buộc rỗng, duplicate vi phạm contract. | FAIL/HOLD hoặc quarantine; không retry vô hạn cùng dữ liệu. |
| **Xung đột ownership** | Logical run đã RUNNING ở worker khác. | SKIP/QUEUE theo overlap policy; không tự tạo instance mới để “né lock”. |
| **Timeout không rõ commit** | Sink có thể đã xử lý dù caller không nhận phản hồi. | Đối soát/idempotency trước khi retry. |
| **Mất quyền do fencing** | Worker cũ phát hiện token hết hiệu lực. | Dừng tác dụng phụ, ghi nhận lỗi owner; không cố ghi tiếp. |

Một chính sách retry nên chỉ rõ `maxAttempts`, điều kiện retryable, delay/backoff, jitter, timeout cho từng attempt và giới hạn deadline cho **toàn logical run**. Ví dụ minh họa:

```text
maxAttempts = 4
initialBackoff = 30s
maxBackoff = 5m
overallDeadline = 45m
retryable = network_timeout, connection_reset, rate_limited
nonRetryable = invalid_schema, duplicate_business_key
```

Các giá trị là ví dụ, không phải mặc định của framework. Nếu nhiều worker retry đồng loạt sau cùng một sự cố, jitter giúp giảm tải dồn lên DB/API.

**Timeout không đồng nghĩa tác vụ đã dừng.** `Future.get(timeout)` ngừng chờ nhưng worker có thể tiếp tục. Khi thay owner, phải kiểm soát tác dụng phụ bằng idempotency/fencing và có cơ chế hủy hợp tác hoặc đóng tài nguyên phù hợp.

## 11. Backfill và chạy bù: độc lập với trigger thường kỳ

Backfill có thể được yêu cầu vì job bị lỗi, nguồn đến muộn hoặc thay đổi logic nghiệp vụ. Đừng tạo backfill bằng cách sửa đồng hồ hệ thống hoặc chạy lại “ngày hôm qua” nhiều lần.

### Mỗi lượt chạy bù phải có phạm vi dữ liệu cụ thể

```text
backfillRequest:
  jobName: aggregateSales
  businessDates: 2026-11-20 .. 2026-11-28
  inputVersionPolicy: use_approved_snapshot
  outputMode: staged_version_then_publish
  maxConcurrent: 2
  requestedBy: operations
  reason: upstream_correction
```

Quy trình:

1. Lấy danh sách business date/version cần bù, không phụ thuộc thời điểm scheduler hiện tại.
2. Kiểm tra dependency cho **từng ngày**; ngày chưa sẵn sàng vào WAIT thay vì đánh dấu COMPLETED.
3. Đối chiếu logical run đã có: **không** chạy lại instance đã publish nếu chính sách không cho phép.
4. Giới hạn số backfill hoạt động, ưu tiên lịch định kỳ đang cần SLA nếu hợp đồng yêu cầu.
5. Ghi vào phiên bản staging riêng, đối soát rồi publish theo policy để không ghi đè dữ liệu mới hơn một cách vô ý.
6. Lưu nguyên nhân, người yêu cầu và liên kết lineage tới input snapshot.

Nếu dữ liệu nguồn được sửa sau khi một ngày đã COMPLETED, không nên âm thầm ghi đè metadata của lần cũ. Hãy xác định một **input version mới** và quan hệ thay thế đầu ra, đồng thời kiểm soát publication pointer.

### Backfill có thể tranh chấp với lịch hiện tại

Ví dụ backfill của ngày D và daily trigger cho cùng ngày D đến gần nhau. Nếu concurrency key bao gồm `job + businessDate + outputDataset`, cả hai phải tranh cùng quyền sở hữu/publish. Nếu lịch bù tạo một key tùy ý mới để tránh claim, cơ chế chống chạy trùng không còn ý nghĩa.

## 12. Batch, streaming và cửa sổ thời gian cần cách điều phối khác nhau

| Bối cảnh | Lịch/phụ thuộc | Overlap cần kiểm soát |
| --- | --- | --- |
| **Batch ETL** | Theo cron hoặc sự kiện input ready; DAG theo business date. | Hai lượt cùng partition hoặc cùng bảng output. |
| **Báo cáo sau streaming** | Chờ watermark/cutoff và quality gate của cửa sổ. | Nhiều lượt tổng hợp/publish cùng cửa sổ. |
| **Streaming liên tục** | Consumer/job thường chạy dài hạn, không cần cron mỗi vài phút để “xử lý lại tất cả”. | Hai consumer cùng xử lý và ghi trùng, failover, replay sau restart. |
| **Job phân tán** | Worker nhận task từ orchestrator/queue. | Lease, fencing, atomic claim và idempotency tại sink. |
| **CDC + snapshot/backfill** | Snapshot và luồng thay đổi phải có mốc chuyển tiếp nhất quán. | Hai đường dữ liệu cùng tạo record tương ứng, dễ duplicate hoặc bỏ sót. |

Một vấn đề phổ biến là muốn báo cáo ngày D kết thúc đúng 00:00, trong khi dữ liệu có **event time** thuộc D nhưng đến muộn. Thay vì giả định cron nửa đêm đồng nghĩa đầu vào đã đầy đủ, cần định nghĩa:

- Cutoff nghiệp vụ và độ trễ được phép chấp nhận.
- Watermark/offset/manifest làm tín hiệu “đủ dữ liệu để publish”.
- Khả năng cập nhật bản đã publish khi có sự kiện muộn (correction/revision).
- Concurrency key cho cùng cửa sổ hoặc phiên bản báo cáo.
- Phạm vi state cần giữ để replay, deduplication và khôi phục.

Với Flink/Spark streaming, checkpoint giúp khôi phục trạng thái theo semantics của engine nhưng **không thay thế** khóa publication hoặc giao thức idempotent ở đích. Hai job khác nhau đọc cùng một sự kiện và cùng ghi vào một DB vẫn cần thiết kế chống trùng.

## 13. Quan sát và vận hành: log, metrics, tracing và cảnh báo

Cần quan sát cả **scheduler**, **dependency** và **execution**, thay vì chỉ log dòng “job started” và “job finished”.

### Bộ chỉ số tối thiểu

| Metric / tín hiệu | Ý nghĩa | Gợi ý hành động |
| --- | --- | --- |
| `scheduler_trigger_total` | Số trigger đã phát, theo loại lịch/manual/backfill. | Phát hiện scheduler dừng hoặc kích hoạt bất thường. |
| `scheduled_to_start_seconds` | Độ trễ từ lịch tới lúc worker thực sự chạy. | Kiểm tra queue, resource và dependency. |
| `dependency_wait_seconds` | Thời gian chờ input/upstream sẵn sàng. | Xác định nguồn bị chậm hoặc quality gate bị chặn. |
| `active_runs` | Số logical run đang thực thi. | Kiểm soát tài nguyên và overlap. |
| `queued_runs` / `oldest_pending_age` | Độ dài và tuổi hàng đợi. | Nhận biết backlog, thiếu năng lực hoặc job bị kẹt. |
| `overlap_rejected_total` | Số trigger không nhận claim do xung đột. | Phân biệt hoạt động bình thường với lịch bị bỏ lỡ. |
| `run_duration_seconds` | Thời gian xử lý mỗi attempt. | Theo dõi p50/p95/p99 và regression. |
| `retry_total` / `failed_runs` | Retry và lỗi theo loại. | Cảnh báo lỗi nguồn/đích, tránh retry storm. |
| `heartbeat_age_seconds` | Độ tuổi heartbeat owner. | Phát hiện worker có khả năng mất kết nối. |
| `input_freshness_seconds` | Độ trễ nguồn so với mốc dữ liệu kỳ vọng. | Cảnh báo upstream và SLA dữ liệu. |
| `published_lag_seconds` | Độ trễ đến khi snapshot hợp lệ được công bố. | Đo mục tiêu nghiệp vụ thực sự. |
| `reconciliation_mismatch_total` | Số lần đầu ra không khớp hợp đồng. | Chặn publish và điều tra dữ liệu. |

Các tên chỉ số là ví dụ để thiết kế, không phải tiêu chuẩn bắt buộc. Khi gắn label vào metric, **không dùng runId/batchId/customerId tùy ý** nếu gây cardinality rất cao. Dùng nhóm label ổn định (`job_name`, `status`, `error_class`, `source_system`) và đưa ID chi tiết vào log/tracing có kiểm soát.

### Log theo cấu trúc và correlation

```json
{
  "event": "job_claim_decision",
  "jobName": "aggregateSales",
  "businessDate": "2026-11-28",
  "inputVersion": "v17",
  "attempt": 2,
  "owner": "worker-5",
  "decision": "SKIPPED_OVERLAP",
  "dependency": "ingestOrders",
  "dependencyStatus": "COMPLETED",
  "timestamp": "2026-11-29T02:15:00Z"
}
```

Đây là ví dụ log, không phải schema chuẩn. Trong một triển khai thực, nếu claim thất bại, trường `owner` có thể là worker đang sở hữu hoặc worker mới gửi yêu cầu; phải đặt tên rõ để tránh hiểu nhầm. Không log thông tin nhạy cảm của khách hàng, khóa truy cập hoặc toàn bộ payload đầu vào.

Trace có thể liên kết `trigger → dependency check → claim → processing step → quality gate → publish`. Với batch dài, không nhất thiết giữ một span mở hàng giờ nếu gây gánh nặng quan sát; có thể dùng trace/link hoặc event theo từng giai đoạn và một `runId` bền vững.

### Cảnh báo phải dẫn tới hành động cụ thể

- Không có snapshot mới sau deadline → kiểm tra dependency wait, queue và owner.
- Overlap rejection liên tục → kiểm tra run lâu, claim/lease và scheduler nhiều replica.
- Attempt RUNNING không có heartbeat → kiểm tra worker trước khi recovery; **không giả định quyền ghi cũ đã mất**.
- Reconcile thất bại → giữ staging, chặn publication, không xem pipeline thành công chỉ vì task cuối không ném exception.
- Queue backfill tăng → giới hạn đồng thời và điều chỉnh lịch ưu tiên.

Thông báo cảnh báo cần có run key, data date, input/output version, lần thử, owner, thời điểm và đường truy cập bằng chứng. Nếu thiếu các thông tin này, người vận hành có thể bấm “rerun” nhầm một job đang tiếp tục ghi dữ liệu.

## 14. Kiểm thử lịch chạy, dependency và overlap

Không thể chỉ viết một test với `Thread.sleep` và hy vọng đúng giờ. Nên tiêm `Clock` khi tính ngày nghiệp vụ và tạo fake repository/worker để chủ động điều khiển các trạng thái.

| Ca kiểm thử | Thiết lập | Điều phải khẳng định |
| --- | --- | --- |
| Chưa đủ dependency | Ingest D chưa COMPLETED hoặc dataset chưa READY. | Aggregate D không được claim/chạy; lý do WAIT được ghi. |
| Đủ dependency | Ingest D completed, quality pass, input version đúng. | Chỉ một attempt hợp lệ được nhận quyền. |
| Hai trigger đồng thời | Hai worker cùng claim logical run D. | Đúng một owner nhận quyền tại store chung. |
| Hai ngày độc lập | D và D+1 cùng ready, output partition tách biệt. | ALLOW khi chính sách cho phép, không khóa thừa. |
| Trigger khi RUNNING | Cùng concurrency key đã có owner. | SKIP/QUEUE/REPLACE đúng policy, không ghi đè dữ liệu. |
| Job FAILED rồi retry | Attempt trước lỗi sau khi đã ghi một phần. | Attempt mới dùng idempotency/checkpoint, không nhân đôi đầu ra. |
| Worker mất lease | A bị treo, B claim token mới; A tỉnh lại. | Sink/publication từ A bị từ chối bởi fence, nếu dùng fencing. |
| Scheduler offline | Một số ngày bị bỏ lỡ. | Catch-up/backfill theo chính sách, không chỉ chạy ngày gần nhất. |
| DST hoặc đổi zone | Lịch 02:30 ở vùng đổi giờ. | Quy tắc missed/duplicate fire được xác nhận cho scheduler cụ thể. |
| Input đến muộn | Snapshot D chưa đủ lúc trigger, sau đó READY. | Không publish sớm; có thể chạy khi input đã sẵn sàng. |
| Quality gate thất bại | Join/aggregate xong nhưng đối soát lệch. | Không publish; giữ staging, báo trạng thái và bằng chứng. |
| Mất kết nối lúc commit | Sink có thể đã commit khi caller timeout. | Đối soát trước retry, không ghi trùng. |

### Ví dụ JUnit 5: kiểm tra dependency trước claim

Với lớp `LocalJobCoordinatorDemo` ở mục 7 và cấu hình clock cố định, ta có thể xác nhận không xử lý trước khi upstream hoàn thành:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;

import java.time.Clock;
import java.time.Instant;
import java.time.LocalDate;
import java.time.ZoneId;
import java.util.concurrent.atomic.AtomicInteger;
import org.junit.jupiter.api.Test;

class LocalJobCoordinatorDemoTest {
    @Test
    void waitsForUpstreamThenProcessesOnlyOnce() {
        Clock clock = Clock.fixed(
                Instant.parse("2026-11-29T02:00:00Z"),
                ZoneId.of("Asia/Ho_Chi_Minh"));

        var registry = new LocalJobCoordinatorDemo.RunRegistry();
        AtomicInteger calls = new AtomicInteger();
        var coordinator = new LocalJobCoordinatorDemo.Coordinator(
                clock, registry, date -> calls.incrementAndGet());

        LocalDate date = LocalDate.now(clock).minusDays(1);
        var ingest = new LocalJobCoordinatorDemo.JobKey("ingest", date);
        var aggregate = new LocalJobCoordinatorDemo.JobKey("aggregate", date);

        coordinator.tick(); // WAIT
        assertEquals(0, calls.get());
        assertFalse(registry.isCompleted(aggregate));

        registry.claim(ingest);
        registry.complete(ingest);
        coordinator.tick(); // COMPLETED
        coordinator.tick(); // SKIP

        assertEquals(1, calls.get());
        assertEquals(true, registry.isCompleted(aggregate));
    }
}
```

Test này chứng minh logic **trong một JVM**, không phải tính đúng của claim phân tán. Kiểm thử concurrency thật cần một store chung có transaction, hai owner cạnh tranh claim và một điểm publish kiểm tra fencing/idempotency.

Khi kiểm thử cron theo DST hay scheduler engine cụ thể, cần dùng API/tài liệu phiên bản đó để tính các mốc kích hoạt kỳ vọng. Không dùng logic tự tính cộng `Duration.ofHours(24)` làm đại diện cho “ngày tiếp theo” ở mọi múi giờ.

## 15. Tình huống vận hành và cách phân tích

**Tình huống A.** Cron đã kích hoạt `aggregateSales(D)` đúng 02:00 nhưng file đầu vào của ngày D chỉ được upload xong lúc 02:20. Có nên coi 02:00 là một lần FAILED và retry liên tục?

**Phân tích:** Đây có thể là trạng thái `WAITING_DEPENDENCIES`, không phải lỗi xử lý dữ liệu. Theo dõi thời gian chờ, dùng manifest/quality gate để xác nhận sẵn sàng và khởi chạy khi có tín hiệu phù hợp. Cảnh báo nếu vượt SLA.

**Tình huống B.** Hai pod Spring Boot cùng chạy `@Scheduled` và cả hai bắt đầu ghi bảng `sales_daily` của cùng ngày. Thêm `synchronized` vào phương thức có đủ không?

**Phân tích:** Không. `synchronized` chỉ khóa trong một JVM. Cần atomic claim/lock dùng chung, concurrency key rõ ràng và cơ chế commit/idempotency hoặc fencing ở điểm ghi.

**Tình huống C.** Worker A bị mất kết nối, lease hết hạn và B nhận lại job. A khôi phục và ghi phần dữ liệu còn dở. Chính sách lease đã giải quyết hết vấn đề?

**Phân tích:** Chưa. Lease giúp chuyển quyền sở hữu, nhưng owner cũ vẫn có thể tiếp tục. Cần token thế hệ được kiểm tra tại sink/publication gate hoặc một cơ chế bảo vệ tương đương.

**Tình huống D.** Job ngày 27 FAILED, lịch ngày 28 vẫn chạy và publish kết quả ngày 28. Có đúng không?

**Phân tích:** Tùy dependency. Nếu ngày 28 độc lập và dữ liệu đầy đủ, có thể cho chạy. Nếu báo cáo ngày 28 phụ thuộc tổng lũy kế hoặc checkpoint ngày 27, phải chặn/chờ hoặc xây kế hoạch tái tính đúng. Không mặc định mọi ngày phụ thuộc nối tiếp hay luôn độc lập.

**Tình huống E.** Sau backfill ngày D, job tạo một phiên bản snapshot mới nhưng có một job đã publish phiên bản cũ cho cùng D. Làm thế nào không mất lineage?

**Phân tích:** Giữ mỗi input/output version, attempt và quan hệ supersede, cập nhật publication pointer có điều kiện. Không xóa lịch sử cũ hoặc ghi đè dữ liệu không có version.

**Tình huống F.** Dashboard báo “job COMPLETED”, nhưng số tiền sau join không khớp số liệu nguồn. Có nên cho downstream đọc?

**Phân tích:** Không nếu hợp đồng yêu cầu đối soát chính xác. Trạng thái execution và trạng thái quality/publication phải tách nhau; giữ staging và chặn công bố theo quality gate.

## 16. Checklist thiết kế điều phối có thể vận hành

- Đã xác định schedule, time zone, DST/misfire policy và data cutoff theo ngày nghiệp vụ chưa?
- Scheduler có tách khỏi kiểm tra dependency và quyền nhận job không?
- Mọi dependency có gắn **đúng business date, source version và trạng thái dữ liệu READY** không?
- Đã định nghĩa logical run key, execution attempt và concurrency key khác nhau khi cần chưa?
- Có chính sách SKIP/QUEUE/ALLOW/REPLACE/COALESCE cho từng loại xung đột không?
- Khi bị SKIP, kỳ dữ liệu đó có được catch-up hoặc ghi nhận missed-run để xử lý sau không?
- Nếu chạy nhiều replica, atomic claim có store chung, ràng buộc duy nhất, lease/heartbeat và fencing phù hợp không?
- Worker cũ bị treo có thể ghi vào sink sau khi mất quyền không? Điểm publish bảo vệ thế nào?
- Retry/backoff có giới hạn, phân biệt thiếu dependency với lỗi tạm thời và lỗi dữ liệu cố định không?
- Backfill có khóa phiên bản, giới hạn đồng thời, quyền phê duyệt và cơ chế publish an toàn không?
- Khi job hoàn thành, đã đối soát quality, số bản ghi, tiền và trạng thái commit trước khi đánh dấu published chưa?
- Dashboard có đủ schedule lag, dependency wait, backlog, active runs, overlap, heartbeat, attempt history và published lag không?
- Đã kiểm thử crash, retry, timeout không rõ commit, hai worker claim đồng thời, DST, sự kiện đến muộn và phục hồi chưa?

**Ghi nhớ:** Một pipeline đáng tin cậy không chỉ “chạy theo cron”. **Lịch** cho biết thời điểm xem xét bắt đầu; **phụ thuộc và chất lượng dữ liệu** quyết định đã đủ điều kiện hay chưa; **claim, concurrency key và chính sách overlap** quyết định có được phép chạy đồng thời không; **idempotency, fencing, checkpoint và publication gate** bảo vệ kết quả khi retry, backfill hoặc worker gặp sự cố. Với DATA_PROCESSING, hãy theo dõi đến khi **dữ liệu đúng đã được công bố**, không chỉ đến khi một hàm Java trả về.

