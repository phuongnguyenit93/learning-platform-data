# SchedulerX và xử lý tác vụ phân tán theo lịch

## 1. Bài toán: cron chạy ba lần khi ứng dụng có ba replica

Một nền tảng thương mại điện tử triển khai **Spring Boot/Spring Cloud Alibaba** trên **Alibaba Cloud Container Service for Kubernetes (ACK)**. Dữ liệu đơn hàng nằm trong **ApsaraDB RDS MySQL**, ảnh và báo cáo trong **Object Storage Service (OSS)**; một số sự kiện gửi tới **EventBridge/Function Compute**, các dịch vụ được đăng ký/tìm bằng **Nacos** và theo dõi qua hệ thống giám sát. Mỗi đêm phải:

- Tính doanh thu của **ngày nghiệp vụ trước**, đối soát với dữ liệu gốc.
- Quét đơn hàng quá hạn và chuyển trạng thái hoặc tạo sự kiện.
- Gửi thông báo nhắc thanh toán với giới hạn tốc độ để không gây quá tải.
- Chia 2 triệu khách hàng thành những phần việc chạy song song.
- Ghi lịch sử chạy, retry khi một Pod chết, cảnh báo khi bỏ lỡ giờ báo cáo.

Nếu đặt một phương thức `@Scheduled(cron = "0 0 2 * * ?")` trong mỗi Pod, khi ACK chạy **ba replicas**, Spring sẽ khởi tạo **ba scheduler cục bộ**; cùng một job nghiệp vụ có thể được thực thi ba lần. Nếu Pod đang chạy bị thu hồi, một đoạn xử lý dài có thể dừng giữa chừng, không có bảng điều khiển trung tâm để biết phần nào đã được hoàn tất. Nếu thêm cron vào từng máy ECS, vấn đề càng tăng khi auto scaling.

**SchedulerX 2.0** là dịch vụ điều phối tác vụ phân tán thuộc **Microservices Engine (MSE)** của Alibaba Cloud. SchedulerX sử dụng kiến trúc **server–agent**: server quản lý lịch, điều phối và trạng thái; **agent** chạy trong tiến trình ứng dụng hoặc worker thực thi logic. Dựa vào **execution mode**, một job có thể chọn **một worker**, **tất cả workers**, hoặc **nhiều phần việc được phân chia**. Tuy nhiên, SchedulerX **không bảo đảm mỗi tác động nghiệp vụ xảy ra đúng một lần** khi có retry/failover. Tính idempotent vẫn là trách nhiệm của ứng dụng.

Trong module **CLOUD_PROVIDERS_ALIBABA** và chương **Microservices với Spring Cloud Alibaba**, bài học nối kiến thức Spring Boot, Nacos, ECS/ACK, RDS, OSS, RAM, VPC, giám sát, bảo mật và FinOps để vận hành **tác vụ phân tán theo lịch** một cách an toàn.

### Mục tiêu học tập

1. Giải thích vị trí **SchedulerX 2.0** trong MSE và phân biệt với Spring `@Scheduled`, Kubernetes CronJob, Quartz và DataWorks.
2. Nhận diện các thành phần **Region, namespace, application/groupId, appKey, worker/agent, job definition, job instance, subtask, execution mode**.
3. Tạo application group, kết nối Spring Boot 2.x/3.x bằng `schedulerx2-spring-boot-starter`, khai báo secret và kiểm worker đã đăng ký.
4. Chạy `JavaProcessor` với `JobContext`, `ProcessResult`, lịch cron/timezone và mô hình thực thi phù hợp.
5. Di chuyển từ Spring `@Scheduled`, tránh vô tình kích hoạt cả **local timer và SchedulerX** hay dùng Broadcast cho nghiệp vụ chỉ nên chạy một lần toàn cụm.
6. Lựa chọn **Standalone, Broadcast, Sharded Execution, Map/MapReduce, Visual MapReduce** đúng loại workload và giới hạn phiên bản.
7. Thiết kế **retry, timeout, failover, concurrency, idempotency, checkpoint và backfill** có thể kiểm chứng.
8. Dùng **workflow DAG** để nối tác vụ qua nhiều microservice, phân biệt workflow với transaction đa hệ thống.
9. Vận hành trên **ACK/ECS**, quản lý service identity, VPC/endpoint, logs/SLS, traces và alert.
10. Xây lab, runbook, ma trận kiểm thử, dự toán phí **task hosting/scheduling CUs** và checklist production.

**Giới hạn:** bài dùng tài liệu **SchedulerX 2.0/SchedulerX Serverless** và MSE cập nhật tới **tháng 11/2026**; các tính năng, edition, client version, Region và UI có thể thay đổi. Giá trị địa chỉ, credential, job IDs, lịch, SLA và dữ liệu trong ví dụ là giả định. Không chạy job phá hủy trên tài khoản production; không gửi thông báo/charge thanh toán thật trong lab. `SPECIAL_NOTE` của bài không có nội dung bổ sung.

## 2. SchedulerX giải quyết vấn đề gì và không giải quyết điều gì?

| Cơ chế | Ai quyết định lúc chạy? | Phạm vi thực thi | Phù hợp | Cần lưu ý |
| --- | --- | --- | --- | --- |
| Spring `@Scheduled` mặc định | Mỗi Spring application context | **Mỗi replica/pod** riêng | Job nhẹ nội bộ, local maintenance | Triển khai N replicas có N lần chạy |
| OS `cron` | Host machine | Một host | Công việc quản trị máy | Pod/ECS chết hoặc thay host; audit phân tán |
| **SchedulerX 2.0** | Dịch vụ SchedulerX server | Worker group, execution mode | Tác vụ doanh nghiệp có retry, phân mảnh, history, DAG | Phải thiết kế idempotency và capacity |
| Kubernetes `CronJob` | Kubernetes control plane | Tạo Job/Pods theo schedule | Chạy container batch độc lập | Kubernetes không thay business-level exactly-once |
| Quartz clustered | Database-backed scheduler trong hạ tầng ứng dụng | Các scheduler nodes cùng cluster | Muốn tự vận hành hệ scheduling | Tự quản database, vận hành HA |
| DataWorks | DataWorks scheduler | ETL/warehouse nodes và data engines | DAG phân tích dữ liệu, Data Integration | Không mặc định là nơi chạy Java business logic trong ACK |
| EventBridge/MNS/Kafka | Sự kiện hoặc message arrival | Consumer/subscriber | Bất đồng bộ theo sự kiện | Không phải cron với business-calendar semantics |

### 2.1. SchedulerX quản lý *lịch* và *phân phối*, không phải transaction

Ví dụ job `expire-unpaid-orders` được kích hoạt lúc 02:00, worker chuyển 1.000 đơn từ `PENDING` sang `EXPIRED`. Worker chết sau khi commit 600 đơn nhưng **trước khi trả kết quả** cho SchedulerX; hệ thống có thể retry toàn bộ job hoặc một subtask. Nếu nghiệp vụ chỉ viết “cứ gọi API chuyển trạng thái và phát thông báo”, 600 người đầu có thể nhận **hai thông báo**. Phải dùng **conditional update, idempotency key, transactional outbox** và checkpoint đã được kiểm chứng.

### 2.2. Tách mốc “đã dispatch” khỏi “business outcome thành công”

| Trạng thái | Ý nghĩa | Không có nghĩa |
| --- | --- | --- |
| `Scheduled` | Job đến lịch hoặc có trigger | Worker thực sự bắt đầu ngay |
| `Running` | Một job instance/subtask đang chạy | Mọi bản ghi đã được cập nhật |
| `Success` | Processor báo thành công | Dữ liệu đúng nếu code không validate |
| `Failed` | Code/worker trả lỗi hoặc không hoàn tất | Không có side effects trước khi lỗi |
| `Retrying` | Engine đang thử lại | Nghiệp vụ chưa từng được thực hiện |
| `Timed out` | Quá thời gian theo rule | Backend database đã rollback tự động |

Để chứng minh báo cáo doanh thu đã sẵn sàng, cần **row count, tổng tiền, partition/date đúng, chất lượng dữ liệu và thời điểm publish**, không chỉ `ProcessResult(true)`.

## 3. Kiến trúc server–agent trên Alibaba Cloud

~~~mermaid
flowchart TB
  CON["MSE SchedulerX Console: application, jobs, alerts"] --> SRV["SchedulerX server: scheduling / orchestration"]
  SRV --> AG1["ACK Pod A: schedulerx2 agent + Spring Boot"]
  SRV --> AG2["ACK Pod B: schedulerx2 agent + Spring Boot"]
  SRV --> AG3["ECS Worker C: schedulerx2 agent + Spring Boot"]
  AG1 --> RDS["RDS MySQL: business data / idempotency"]
  AG2 --> RDS
  AG3 --> RDS
  AG1 --> OSS["OSS reports / checkpoints"]
  AG2 --> FC["Function Compute / EventBridge"]
  SRV -. "task logs & alerts" .-> SLS["SLS / monitoring"]
  AG1 -. "observability" .-> APM["ARMS / traces"]
~~~

Các mũi tên mô tả kết nối logic, **không thể hiện rằng SchedulerX tự cấp VPC/SG/RDS permissions**. SchedulerX server giữ quyết định điều phối; agent là Java client/worker trong tiến trình hoặc workload được hỗ trợ, không phải một ứng dụng cần mở Internet inbound cho bất cứ nguồn nào.

### 3.1. Các thành phần

| Thành phần | Chức năng |
| --- | --- |
| **Region** | Nơi truy cập SchedulerX endpoints/ứng dụng; client và service phải chọn Region đúng |
| **Namespace** | Ranh giới cô lập resource và môi trường trong Region |
| **Application** | Tập workers nhận job, có **Application ID (`groupId`)** |
| **AppKey** | Thông tin kết nối application; là secret, không commit |
| **Worker/Agent** | SDK/agent đăng ký và nhận việc khi Spring Boot/Java process chạy |
| **Job definition** | Kiểu job, processor path, execution mode, schedule, retry/timeout, owner |
| **Job instance** | Một lần kích hoạt job, có instance ID, start/end/result |
| **Subtask** | Phần việc con trong MapReduce/sharded job |
| **Workflow** | DAG các jobs có quan hệ phụ thuộc, có thể nối nhiều applications |
| **SLS/ARMS** | Logs, traces, monitoring khi edition/tích hợp hỗ trợ |

Một **application group có ba workers** không có nghĩa luôn chạy ba job instances. Nếu job ở mode **Standalone**, SchedulerX chọn một worker cho mỗi lượt. Nếu ở **Broadcast**, mỗi lượt chạy trên cả ba. Với **sharding**, engine phân phối shards/subtasks giữa workers; mỗi worker có thể nhận nhiều shards.

### 3.2. Topology khuyến nghị

~~~text
Region: cn-hangzhou / ap-southeast-1 (ví dụ: chọn Region có hỗ trợ)
  Namespace: retail-dev
    Application ID / groupId: retail-orders-worker-dev
      ACK Pod retail-orders-0
      ACK Pod retail-orders-1
  Namespace: retail-prod
    Application ID / groupId: retail-orders-worker-prod
      ACK Pod retail-orders-a
      ACK Pod retail-orders-b
      ACK Pod retail-orders-c
~~~

Tách `dev` và `prod` bằng **namespace/application group/identity** theo yêu cầu; không cho một worker sandbox kết nối tới production `groupId` chỉ vì dùng chung appKey. **Một job definition chưa có worker connected không chạy**, dù lịch cron đúng.

## 4. Mô hình thực thi: Standalone, Broadcast, Sharding, MapReduce

| Mode | Cách thực hiện | Ví dụ đúng | Rủi ro nếu chọn sai |
| --- | --- | --- | --- |
| **Standalone** | Một worker được chọn cho mỗi job instance | Tổng kết doanh thu cho một ngày | Vẫn có retry/failover → không exactly-once |
| **Broadcast** | Cùng job được gửi cho **mọi worker** | Làm mới local cache/config của mỗi Pod | Gửi email/charge nhiều lần nếu nhầm |
| **Sharded execution** | Chia thành shards có ID và tham số | Quét orders theo `hash(orderId) % shardCount` | Mất/trùng shard nếu logic sai |
| **Map / MapReduce** | Root chia subtasks cho workers, có thể reduce | Xuất báo cáo 10.000 cửa hàng | Đưa quá nhiều kết quả vào master/OOM |
| **Visual MapReduce** | MapReduce có khả năng xem chi tiết subtasks | Batch cần truy vết từng partition/customer bucket | Giới hạn subtasks và edition |

Theo tài liệu **Java jobs** cập nhật 27/08/2026, **Standalone/Broadcast** dùng `JavaProcessor`; **Map/MapReduce/Sharded** sử dụng `MapJobProcessor` theo mô hình phát triển phân tán, với khác biệt SDK/tùy thực thi. Visual MapReduce có giới hạn theo edition (tài liệu billing mô tả Basic tối đa 300, Professional tối đa 1.000 subtasks; các điều kiện lịch sử và tìm kiếm khác nhau). **Đừng đưa một class `JavaProcessor` đơn giản sang mode MapReduce rồi tự suy SchedulerX sẽ chia bảng.**

### 4.1. Standalone không phải distributed lock vĩnh viễn

~~~mermaid
sequenceDiagram
  participant S as SchedulerX server
  participant A as Worker A
  participant B as Worker B
  participant DB as RDS
  S->>A: Run jobInstance=1001
  A->>DB: Commit 600 rows
  Note over A: Pod terminated before ack
  S->>B: Retry/failover same logical work
  B->>DB: Reprocess with idempotency keys
  DB-->>B: Already processed rows are skipped
  B-->>S: ProcessResult(success)
~~~

**At-least-once effects are possible**: khi server nhận được kết quả muộn hoặc mất heartbeat, một phần công việc đã commit vẫn có thể được thực hiện lại ở worker khác. Cần có **business key bất biến** để chống ghi trùng.

### 4.2. Broadcast có chủ đích

Với 3 Pods, job `refresh-local-product-cache` phải chạy **mỗi Pod**; Broadcast phù hợp. Nhưng job `generate-invoice-for-all-orders` chỉ nên phát sinh mỗi hóa đơn một lần; chạy Broadcast sẽ nhân chi phí và hành vi. Đặc biệt, docs **Spring jobs integration** nêu **auto-synced Spring `@Scheduled` jobs mặc định là Broadcast** để giữ ngữ nghĩa local cron trên nhiều máy; người vận hành phải chuyển sang **Standalone** nếu nghiệp vụ cần một executor trên toàn group.

### 4.3. MapReduce không thay data warehouse

SchedulerX MapReduce chia Java tasks cho workers, không phải Apache Hadoop MapReduce/Spark với toàn bộ semantics như shuffle/sort/data locality. Với tính toán hàng tỷ rows/joins lớn trên OSS, cân nhắc **MaxCompute/EMR/DataWorks**. Dùng SchedulerX MapReduce khi muốn phân phối **business processing** trong ứng dụng Java/ACK/ECS với subtasks tương đối độc lập.

## 5. Ngữ nghĩa “lần chạy”: job definition, instance và subtask

~~~text
JobDefinition:
  name=expire-pending-orders
  jobId=4242
  schedule=0 0 2 * * ?
  executionMode=Standalone

Ngày 2026-11-29 02:00:
  jobInstanceId=100001
  taskId=0  (root task trong models có root)
  attempt=0, sau lỗi attempt=1...

Ngày 2026-11-30 02:00:
  jobInstanceId=100002  (lần chạy khác)
~~~

Số IDs trên là **giả định**, không lấy từ console. Job ID đại diện **định nghĩa**, Job Instance ID đại diện **một lần kích hoạt**, Task ID đại diện **phần việc** (khi dùng distributed model). Nếu retry cùng logical task, bạn cần business idempotency theo **ngày/đối tượng/chức năng**, không dựa duy nhất vào instance ID: backfill có thể tạo instance ID khác cho cùng business date.

### 5.1. Ví dụ khóa nghiệp vụ

~~~text
logical operation = "expire-order:" + orderId + ":v1"
report generation = "daily-sales:" + businessDate + ":v2"
notification = "reminder:" + invoiceId + ":" + reminderStage
~~~

Đặt unique constraints phù hợp ở RDS. `jobInstanceId` dùng để tracing/audit, không phải đại diện duy nhất cho kết quả nghiệp vụ.

## 6. Điều kiện trước khi kết nối Spring Boot với SchedulerX

1. Có tài khoản Alibaba Cloud/RAM role được phép sử dụng SchedulerX/MSE tại **Region** phù hợp.
2. Có **Spring Boot 2.x hoặc 3.x** và Java version phù hợp SDK; với Spring Cloud Alibaba/Nacos/Sentinel, kiểm **version compatibility matrix** của BOM/Spring Boot (không tự kết hợp mọi versions).
3. Có **namespace** riêng cho dev/prod khi cần phân tách.
4. Có **SchedulerX application** và `Application ID`/`groupId`, `appKey` theo **Access Configuration**.
5. Worker ACK/ECS có đường đi tới **SchedulerX endpoint đúng Region**, và tới RDS/OSS/FC cần cho job.
6. Có resource quotas, worker CPU/memory/disk và billing budget.
7. Có owner, lịch làm việc, retry/failover policy, dữ liệu giả và quyền sandbox.

**Không dùng root AccessKey** trong Spring properties hoặc repository. `appKey` cũng là secret cần bảo vệ, luân chuyển và phân biệt giữa các môi trường.

### 6.1. Tạo application trên MSE SchedulerX Console

Theo **Connect a Spring Boot application to SchedulerX** cập nhật 24/09/2026:

1. Mở MSE/SchedulerX Console; chọn **Region** và **namespace**.
2. Vào **Application Management → Create Application**.
3. Đặt **Application Name**, **Application ID (= groupId)** duy nhất trong namespace.
4. Chọn **Regular App** cho Java/Spring tasks; **k8s App** khi cần loại Kubernetes jobs và tính năng tương ứng.
5. Chọn edition theo tính năng cần sử dụng; Professional và Basic có **giới hạn/phí khác nhau**.
6. Cấu hình **worker busy thresholds**, max jobs, notification contacts và SLS nếu edition hỗ trợ.
7. Từ **Access Configuration**, lấy endpoint/namespace/groupId/appKey cho đúng môi trường.

Không nhầm `Application Name` (hiển thị) với `Application ID/groupId` dùng để kết nối agent.

## 7. Phụ thuộc Maven và khởi tạo Spring Boot

Docs 09/2026 dùng dependency `com.aliyun.schedulerx:schedulerx2-spring-boot-starter` (Spring Boot 2.x/3.x). Ví dụ:

~~~xml
<properties>
    <!-- Chọn phiên bản agent đã kiểm thử, không hard-code 'latest'. -->
    <schedulerx2.version>REPLACE_WITH_VERIFIED_SDK_VERSION</schedulerx2.version>
</properties>

<dependency>
    <groupId>com.aliyun.schedulerx</groupId>
    <artifactId>schedulerx2-spring-boot-starter</artifactId>
    <version>${schedulerx2.version}</version>
    <!-- Với ứng dụng dùng Logback, loại Log4j để tránh xung đột logging. -->
    <exclusions>
        <exclusion>
            <groupId>org.apache.logging.log4j</groupId>
            <artifactId>log4j-api</artifactId>
        </exclusion>
        <exclusion>
            <groupId>org.apache.logging.log4j</groupId>
            <artifactId>log4j-core</artifactId>
        </exclusion>
        <exclusion>
            <groupId>log4j</groupId>
            <artifactId>log4j</artifactId>
        </exclusion>
    </exclusions>
</dependency>
~~~

**Đây là dependency snippet, không phải `pom.xml` hoàn chỉnh.** Docs 24/09/2026 minh họa `1.11.5` nhưng yêu cầu **chọn phiên bản agent mới nhất tương thích** theo release notes; không dùng version placeholder để build thật. Check Spring Boot dependency management, Logback/Log4j conflicts, CVEs và agent support. Đừng thêm cùng lúc `schedulerx2-worker` và starter nếu không có lý do rõ.

### 7.1. application.yml dùng biến môi trường

~~~yaml
spring:
  schedulerx2:
    enabled: true
    endpoint: ${SCHEDULERX_ENDPOINT}
    namespace: ${SCHEDULERX_NAMESPACE}
    groupId: ${SCHEDULERX_GROUP_ID}
    appKey: ${SCHEDULERX_APP_KEY}
~~~

Các biến được injection bằng secret/config mechanism của ACK/ECS/CI được phê duyệt. **Không commit actual `appKey`**, Alibaba AccessKey hay tokens. `namespace` là **namespace ID của SchedulerX**, không nhất thiết bằng Kubernetes namespace string.

### 7.2. Tách cấu hình job khỏi thông tin kết nối

`endpoint/groupId/appKey` là **agent connection properties**. Cron, execution mode, retry/timeout, alerts và processor class path thường là **job definition trên SchedulerX Console/API**. Thay YAML trong ứng dụng không tự tạo hoặc phát hành job definition nếu chưa bật cơ chế sync/automation được hỗ trợ.

### 7.3. Một số tham số cần cân nhắc

| Parameter | Ý nghĩa | Mặc định/theo docs |
| --- | --- | --- |
| `spring.schedulerx2.enabled` | Bật/tắt starter | `true` |
| `spring.schedulerx2.blockAppStart` | Có chặn Spring Boot startup khi agent init lỗi | `true` |
| `spring.schedulerx2.label` | Tag worker phục vụ routing/canary | Không đặt |
| `spring.schedulerx2.host` | Địa chỉ khi có nhiều NIC/VPN | Tự phát hiện |
| `spring.schedulerx2.port` | Port agent lắng nghe | Random available port |
| `spring.schedulerx2.enableCgroupMetrics` | Cgroup metrics cho Kubernetes | `false`, cần cân nhắc bật |
| `spring.schedulerx2.shareContainerPool` | Shared thread pool cho jobs | `false` |
| `spring.schedulerx2.sharePoolSize` | Size khi chia pool | `64` theo docs |

Thay `blockAppStart=false` có thể giúp API Spring Boot khởi động dù SchedulerX unreachable nhưng **scheduled business jobs sẽ không chạy**. Đây là lựa chọn availability-vs-scheduled-workload reliability cần owner duyệt, không mặc định fix lỗi bằng cách tắt validation.

## 8. JavaProcessor: tác vụ đơn giản được điều phối tập trung

Với Java job ở mode **Standalone/Broadcast**, tạo một `@Component` mở rộng `JavaProcessor` và trả `ProcessResult`.

~~~java
package com.example.retail.jobs;

import com.alibaba.schedulerx.worker.domain.JobContext;
import com.alibaba.schedulerx.worker.processor.JavaProcessor;
import com.alibaba.schedulerx.worker.processor.ProcessResult;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.stereotype.Component;

@Component
public final class DailySalesCheckJob extends JavaProcessor {
    private static final Logger log =
            LoggerFactory.getLogger(DailySalesCheckJob.class);

    @Override
    public ProcessResult process(JobContext context) throws Exception {
        long jobId = context.getJobId();
        long instanceId = context.getJobInstanceId();
        String parameter = context.getJobParameters();

        // KHÔNG tính doanh thu thật ở đây; chỉ kiểm wiring và logging.
        log.info("SchedulerX jobId={} instanceId={} paramPresent={}",
                jobId, instanceId, parameter != null);

        return new ProcessResult(true);
    }
}
~~~

**Lưu ý:** class này chỉ là **smoke test an toàn**; thành công không có nghĩa đã xử lý đơn hàng. Trên Console tạo **Java job**, processor path `com.example.retail.jobs.DailySalesCheckJob` (fully qualified name), chọn execution mode Standalone và lịch. Khi sửa class code, phải redeploy ứng dụng nếu không dùng cơ chế upload JAR/hot reload được hỗ trợ.

### 8.1. Báo lỗi đúng cách

~~~java
@Override
public ProcessResult process(JobContext context) throws Exception {
    try {
        validateInput(context.getJobParameters());
        performBusinessWork();
        return new ProcessResult(true);
    } catch (TransientDownstreamException e) {
        // Mẫu khái niệm: ở code thật kiểm side effects và retry policy.
        return new ProcessResult(false, "TRANSIENT_DOWNSTREAM");
    }
}
~~~

`validateInput`, `performBusinessWork` và `TransientDownstreamException` là **hàm/lớp giả định chưa khai báo** trong snippet. Theo tài liệu Java jobs, `new ProcessResult(true)` thành công, `new ProcessResult(false, message)` hoặc **ném exception** báo lỗi; `result` string trả về có giới hạn **1.000 bytes**. Không trả success trong `finally` để che lỗi, không đặt payload PII lớn trong result.

### 8.2. Kill/cancellation

`JavaProcessor` có thể override `kill(JobContext)` và các hooks `preProcess`, `postProcess` tùy SDK. Một worker đang thực hiện nhiều DB writes phải **kiểm cancellation giữa các batches**, lưu checkpoint và dừng sạch. Stop/kill trong Console **không tự rollback database transaction đã commit**.

## 9. JobContext: dựa vào metadata của instance, không dựa vào đồng hồ hệ thống

Theo docs **JobContext parameters** cập nhật 07/08/2026:

| Field/API | Ý nghĩa | Cách dùng |
| --- | --- | --- |
| `getJobId()` | Job definition ID | Log/debug |
| `getJobInstanceId()` | Instance ID | Audit/tracing |
| `getTaskId()` | Task ID (distributed mode) | Phân biệt subtask |
| `getTaskName()` | Tên subtask | Metrics và chunk name |
| `getJobParameters()` | Static params từ Console (giới hạn 10.000 bytes) | Config job không chứa secrets |
| `getInstanceParameters()` | Dynamic params từ API trigger | Backfill/case cụ thể đã validate |
| `getScheduleTime()` | Thời gian job được lập lịch | Derive business window với timezone |
| `getDataTime()` | Data/execution timestamp theo semantics agent | Phải kiểm offset và actual instance |
| `getAttempt()/getMaxAttempt()` | Job retry state | Logs, retry decisions |
| `getTaskAttempt()/getTaskMaxAttempt()` | Subtask retry state | Retry subtask |
| `getShardingId()/getShardingNum()` | Sharding information khi mode hỗ trợ | Chọn partition |
| `getShardingParameter()` | Shard param ở Shard run | Xác định shard được phân |
| Workflow fields | `workflowId`, `wfInstanceId`, `upstreamData` | Truy vết DAG |

Một job chạy lịch lúc **02:00 ngày 29/11/2026** nhưng worker bắt đầu 02:37 do chờ capacity: nếu tính báo cáo **ngày 28/11**, không lấy `LocalDate.now()` lúc processor khởi chạy. Chọn timezone/business-date policy và derive từ `scheduleTime` hoặc **business parameters** được SchedulerX truyền, có test trước/sau nửa đêm và khi backfill.

### 9.1. JobContext không phải chỗ chứa credentials

`jobParameters` có thể xuất hiện trong log/console và theo docs giới hạn kích thước; không đặt RDS passwords, `appKey`, OSS signed URL, JWT hay raw PII. Dùng managed secrets và tham chiếu ID để lấy dữ liệu từ service thích hợp.

## 10. Tạo Java job trong Console và xác minh

Các bước tối thiểu:

1. Deploy Spring Boot có `schedulerx2-spring-boot-starter`, `groupId/appKey/endpoint/namespace` đúng Region.
2. Vào **SchedulerX Console → Application Management**, chọn application; **Instances/Workers > 0** và trạng thái connected/healthy.
3. Vào **Task Management → Create Task**.
4. `Job Type = Java`, `Class Full Path = com.example.retail.jobs.DailySalesCheckJob`.
5. `Execution Mode = Standalone` để chọn một worker; `Priority` và job parameters tùy lab.
6. `Time Type = cron`, `Cron = 0 0 2 * * ?`, **timezone rõ**; chọn lịch phù hợp với sandbox.
7. Chọn retries/timeout/concurrency/alert policy **an toàn cho smoke test**.
8. Lưu definition, chạy **Run Once** một lần ở sandbox, xem **Job Instances/History**, verify log chứa jobId/instanceId.
9. Kiểm Spring process không có local timer trùng; nếu có thì sửa lịch và takeover policy.
10. Chỉ bật auto scheduling production sau owner approval, budget và kiểm side effects.

**Không có worker connected** là blocker để job được dispatch; không thử sửa Cron hoặc tăng retry để che lỗi namespace/endpoint/appKey.

## 11. Chuyển Spring @Scheduled sang SchedulerX

### 11.1. Thêm dependency chưa phải takeover

Theo tài liệu SchedulerX *Integrate Spring jobs* cập nhật 21/09/2026, việc thêm starter **không tự chuyển các Spring jobs sang SchedulerX**. Theo mặc định chúng vẫn được Spring container lên lịch cục bộ. Muốn SchedulerX quản lý, giữ `@EnableScheduling` và annotation `@Scheduled`, sau đó thêm:

~~~properties
spring.schedulerx2.endpoint=${SCHEDULERX_ENDPOINT}
spring.schedulerx2.namespace=${SCHEDULERX_NAMESPACE}
spring.schedulerx2.groupId=${SCHEDULERX_GROUP_ID}
spring.schedulerx2.appKey=${SCHEDULERX_APP_KEY}

# Enable SchedulerX takeover for Spring @Scheduled methods.
spring.schedulerx2.task.scheduling.scheduler=schedulerx

# Optional, only with reviewed IAM and auto-sync behavior:
# spring.schedulerx2.task.scheduling.sync=true
# spring.schedulerx2.regionId=REPLACE_WITH_REGION
~~~

Không hard-code Alibaba Cloud AccessKey/SecretKey; nếu chọn auto-sync, kiểm khả năng dùng RAM role/STS và quyền quản trị job theo client version. Các biến `${SCHEDULERX_...}` ở đây là placeholders của environment injection.

~~~java
@SpringBootApplication
@EnableScheduling
public class RetailWorkerApplication {
    public static void main(String[] args) {
        SpringApplication.run(RetailWorkerApplication.class, args);
    }
}

@Service
class DailyInvoiceSchedule {
    @Scheduled(cron = "0 0 2 * * ?")
    public void execute() {
        // Lab: chỉ log, không ghi production.
    }
}
~~~

*Snippet ghép hai classes để minh họa; bản build thật cần imports và tách files/public classes thích hợp.*

### 11.2. Khai báo job SpringSchedule trên Console

| Thuộc tính | Ví dụ |
| --- | --- |
| Job Type | `SpringSchedule` |
| Spring Schedule Configuration | `com.example.retail.jobs.DailyInvoiceSchedule.execute` |
| Execution Mode | **Standalone** cho nghiệp vụ một executor toàn group |
| Time Type | `cron` |
| Cron | `0 0 2 * * ?` |
| Time Zone | Timezone business được duyệt |
| Job Parameters | Config không chứa secrets |

Khi takeover thành công, **lịch trong SchedulerX Console ghi đè lịch đặt trong annotation**; phải giữ annotation trong code. **Auto-synced Spring jobs mặc định là Broadcast** để giữ behavior cục bộ trên mỗi máy. Nếu công việc như gửi hóa đơn cần chạy một lần cho toàn cụm, phải **đổi Standalone** và kiểm thực tế.

### 11.3. Tránh hai scheduler cùng chạy

Tài liệu FAQ cảnh báo một `SchedulingConfigurer` custom gọi `ScheduledTaskRegistrar.setScheduler(...)` có thể ghi đè scheduler mà SchedulerX cài đặt, dẫn đến Spring local timer vẫn chạy. Kiểm cả Quartz/Kubernetes CronJob/legacy system cron và đừng để hai cơ chế kích hoạt cùng một nghiệp vụ vô ý.

### 11.4. Migration runbook

1. Inventory mọi `@Scheduled` methods, cron, owner, dữ liệu bị thay đổi.
2. Phân loại **local/Broadcast** hoặc **cluster-singleton/Standalone**.
3. Xác minh agent + SpringSchedule class/method trên staging.
4. Bật takeover có kiểm soát, kiểm không còn local execution ngoài SchedulerX.
5. Scale 1 → 3 replicas: Standalone một logical run, Broadcast mỗi replica một run.
6. Kiểm pod failure/retry và business idempotency.
7. Đối chiếu actual schedule trong Console; document rollback policy.

## 12. Cron, fixed_rate, second_delay, one_time, API và none

| Time Type | Ngữ nghĩa | Ví dụ | Điều cần nhớ |
| --- | --- | --- | --- |
| **cron** | Biểu thức lịch | `0 0 2 * * ?` mỗi 02:00 | Timezone, calendars, day boundary |
| **fixed_rate** | Chu kỳ cố định | Mỗi 200 giây | Tài liệu job creation ghi tối thiểu **60 giây** |
| **second_delay** | Khoảng trễ tính giây giữa các lần chạy theo cơ chế | 5 giây | Giá trị **1–60 giây** |
| **one_time** | Một lần vào thời điểm chọn | Cleanup từng case | History/cleanup khác recurring jobs |
| **api** | Trigger từ API | Backfill có phê duyệt | IAM và rate limiting |
| **none** | Không auto schedule riêng | Job chỉ được workflow gọi | Không có nghĩa job không thể chạy |

Các trang tài liệu có cách viết `onetime` hoặc `one_time`; kiểm UI/API version đang sử dụng. SchedulerX cron thường dùng cú pháp có **trường giây kiểu Quartz**, không phải Linux cron năm trường.

### 12.1. Cron examples

~~~text
second minute hour day-of-month month day-of-week [year]

0 0 2 * * ?          → 02:00 mỗi ngày
0 15 10 ? * MON-FRI   → 10:15 từ thứ Hai tới thứ Sáu
0 0 23 L * ?         → 23:00 ngày cuối tháng
0 0/30 9-17 * * ?    → mỗi 30 phút trong giờ 09..17
0 0/5 * * * ?        → mỗi 5 phút
~~~

Dùng chức năng **Validate Cron** để xem những lượt chạy tiếp theo, đặc biệt với ngày cuối tháng/tháng nhuận. Một số docs Server Release Notes có bổ sung hỗ trợ cron ở cấp giây nhưng SchedulerX FAQ vẫn khuyến nghị **second_delay** cho job sub-minute. Xác minh Region, server và agent version trước khi khẳng định cron chạy được mỗi giây; với event-driven workloads dùng EventBridge/MNS/Kafka thay vì tạo hàng triệu schedules.

### 12.2. One-time không tự tạo nhật ký kiểm toán lâu dài

Theo Job FAQ cập nhật 21/09/2026, job **one_time** có thể tự hủy definition sau khi chạy và **không lưu execution history như recurring job**. Đối với công việc có nghĩa vụ audit, lưu business ledger/SLS log riêng theo retention policy và edition phù hợp.

## 13. Timezone, business date và lịch chồng lấn

Lịch “02:00 hằng ngày” thiếu thông tin nếu chưa chọn **timezone, business window, calendar và missed-run policy**.

~~~text
Schedule: 2026-11-29 02:00:00 Asia/Ho_Chi_Minh
Business window: 2026-11-28 00:00:00 .. 2026-11-29 00:00:00 local
Output: ds=20261128
Actual start: 2026-11-29 02:37:42 (bị chờ worker)
Correct result: vẫn ds=20261128, không phải ds=20261129
~~~

Không lấy `LocalDate.now()` lúc processor thật chạy để xác định partition; dùng scheduling context hoặc **businessDate** explicit có validation, timezone rõ ràng và test backfill.

### 13.1. Offset và business calendar

SchedulerX hỗ trợ **Time Offset** cho data timestamp, cũng có lựa chọn calendar (ví dụ **Workday/Financial Day**). Với báo cáo giao dịch, “ngày hôm qua” có thể phải hiểu là **ngày giao dịch làm việc gần nhất**, không phải trừ 24 giờ. So giá trị thực tế trong `JobContext` với lịch nghiệp vụ; dùng `Instant` để lưu mốc UTC và business zone để diễn giải.

### 13.2. Concurrency=1 có thể bỏ kỳ chạy mới

Theo Job FAQ, nếu một job đang chạy chưa hoàn tất lúc lượt mới đến, **instance concurrency=1** có thể khiến SchedulerX **discard lượt mới**, không tự đẩy mọi lượt vào queue. Concurrency=2 có thể chạy song song tới hai instances.

| Runtime | Interval | Concurrency=1 | Điều cần thiết kế |
| --- | --- | --- | --- |
| 5 phút | 60 phút | Thường không overlap | Monitor delayed start |
| 75 phút | 60 phút | Có thể bỏ lượt mới | Missed-window alert/backfill |
| 75 phút | 60 phút | Nếu concurrency=2 có overlap | Per-business-date isolation |

**Concurrency không phải hàng đợi business replay.** Ghi expected windows trong ledger và có reconciliation để tìm các ngày/giờ chưa có kết quả.

### 13.3. DST và ngày cuối tháng

`Asia/Ho_Chi_Minh` không dùng DST hiện đại, nhưng jobs vận hành cho thị trường có DST có thể gặp 02:30 bị bỏ qua hoặc xuất hiện hai lần. Kiểm timezone behavior của SchedulerX, business IDs theo UTC + zone và tránh coi local timestamp ambiguous là khóa duy nhất.

## 14. Sharded execution: chia dữ liệu bằng khóa ổn định

Giả sử quét **1.200.000 đơn hàng** mỗi đêm. Broadcast 3 workers sẽ quét **cùng bảng ba lần**; sharding cho phép chia công việc thành những nhóm độc lập.

~~~mermaid
flowchart LR
  S["SchedulerX: shard run"] --> SH0["Shard 0: hash(orderId) mod 4 = 0"]
  S --> SH1["Shard 1: hash(orderId) mod 4 = 1"]
  S --> SH2["Shard 2: hash(orderId) mod 4 = 2"]
  S --> SH3["Shard 3: hash(orderId) mod 4 = 3"]
  SH0 --> WA["Worker A"]
  SH1 --> WB["Worker B"]
  SH2 --> WB
  SH3 --> WC["Worker C"]
  WA --> DB["RDS"]
  WB --> DB
  WC --> DB
~~~

### 14.1. Chia theo stable hash

~~~text
for each candidate order:
  shardNo = floorMod(stableHash(orderId), totalShards)
  process only if shardNo == assignedShardingId
~~~

Trong SQL, cần **một cột shard_no đã index**, range table hoặc mapping được tính đồng nhất. Java `String.hashCode()` và MySQL `CRC32()` không cho cùng kết quả; chỉ chạy `WHERE HASH(id) % N` không có index thường dẫn tới quét toàn bảng. **Keyset pagination** theo `order_id > lastProcessedId ORDER BY order_id` an toàn hơn `LIMIT/OFFSET` trên bảng đang thay đổi.

### 14.2. Khi shard count thay đổi

Từ 4 sang 8 shards sẽ remap dữ liệu. Nếu run cũ chưa hoàn tất, run mới có thể xử lý trùng hoặc bỏ sót khi dùng checkpoint không tương thích. Giữ `partitionVersion/shardCount` cố định cho từng **logical run**, dùng conditional writes, và nếu cần elastic splitting hãy đánh giá MapReduce/queue-based processing.

### 14.3. Dữ liệu shard trong JobContext

~~~java
Long shardId = context.getShardingId();
int total = context.getShardingNum();
String shardParam = context.getShardingParameter();
if (shardId == null || total <= 0) {
    throw new IllegalStateException("No sharding context");
}
// Đoạn code đặt trong processor, không phải class độc lập.
~~~

Các getters này có trong **JobContext parameters**; chỉ dùng khi mode hỗ trợ. Docs **Java jobs** khuyên `JavaProcessor` cho Standalone/Broadcast, `MapJobProcessor` cho distributed modes; processor model có thể thay đổi theo SDK/version.

## 15. Map/MapReduce: chia task chunks cho workers

SchedulerX **Map model** cho root task tạo những subtasks ngắn và phân phối cho workers. **MapReduce** bổ sung bước reduce để tổng kết khi mọi subtasks đạt trạng thái cần thiết.

~~~mermaid
flowchart TD
  ROOT["Root discovers 100 ID ranges"] --> SPLIT["Map 100 small PageTasks"]
  SPLIT --> A["Worker A: chunks 0..34"]
  SPLIT --> B["Worker B: chunks 35..69"]
  SPLIT --> C["Worker C: chunks 70..99"]
  A --> STORE["Durable checkpoints"]
  B --> STORE
  C --> STORE
  STORE --> RED["Optional Reduce: verify completeness"]
~~~

### 15.1. Limits quan trọng

Theo docs **SchedulerX MapReduce** cập nhật 26/08/2026:

- Mỗi **task payload** tối đa **64 KB**.
- `ProcessResult.result` tối đa **1.000 bytes**.
- Khi reduce, results có thể được giữ trong **master memory**; số subtasks/size lớn gây OOM.
- Failover có thể khiến subtask **chạy nhiều lần**.
- Có các chính sách phân phối push/pull, concurrency/worker, retry/failover, tùy client version.

Task nên chứa **opaque batch ID, partition/date, ID range hoặc object key**, không chứa 10.000 database rows hay PII. Durable outputs nên ghi RDS/OSS, sau đó reduce đọc **aggregates/checkpoints**, không gom toàn bộ payload qua SchedulerX.

### 15.2. Pseudocode

~~~text
root process(jobContext):
  ranges = queryDeterministicRanges(businessDate, 5000)
  map(ranges.map(r -> {businessDate, beginId, endId}), "expire-orders")
  return success

subtask process(jobContext):
  range = validate(jobContext.task)
  resumeCheckpoint(range, businessDate)
  for order in range:
     conditionalExpireOrderAndWriteOutbox(order)
  markCheckpointFinished(range, businessDate)
  return success

optional reduce:
  readDurableCheckpointsAndVerifyCompleteness()
~~~

**Pseudocode**, không phải SDK signature. Khi code thật, dùng `MapJobProcessor.map(...)`, `process(JobContext)` và optional reduce tương ứng SDK; không đưa mọi logic vào root khiến workers còn lại idle.

### 15.3. Khi nào không nên MapReduce

Không tạo 1 triệu subtasks bé và chạy vô hạn concurrency trên một RDS MySQL. Tính toán **chunk size, per-worker parallelism, DB connection pool, downstream API quotas**. Với xử lý analytics lớn/SQL joins, cân nhắc **DataWorks/MaxCompute/EMR**.

## 16. Visual MapReduce và giới hạn theo edition

**Visual MapReduce** giúp xem subtasks/stack/log theo business key khi edition hỗ trợ. Tài liệu **Billing overview** cập nhật 26/08/2026 nêu **Basic** tối đa 300 subtasks, **Professional** tối đa 1.000 subtasks với search và traces nâng cao.

| Workload | Hướng chọn |
| --- | --- |
| 50 OSS files, cần biết file nào lỗi | Visual MapReduce nếu edition cho phép |
| 100 chunks, kiểm từng `storeId` | Visual MapReduce |
| 500.000 subtasks | MapReduce regular (kiểm giới hạn) hoặc gom chunks |
| Kết quả của mỗi subtask là 1 MB JSON | Không gửi qua `ProcessResult.result` |
| Cần tìm lỗi theo business keyword | Professional Visual MapReduce nếu được hỗ trợ |

**Đừng tạo một subtask cho từng record** khi batch processing có thể gom theo range. Chi phí điều phối, memory và logs tăng nhanh hơn lợi ích phân mảnh.

## 17. Retries, failover, timeout và trạng thái chưa xác định

SchedulerX có **job-level retry** và **subtask-level retry** cho distributed modes cùng failover strategies theo edition/agent version. Trang **Advanced parameters for job management** mô tả:

- Số lần retry instance thất bại và khoảng cách retry.
- Giới hạn instance concurrency để kiểm soát các lượt chạy chồng nhau.
- Số retry cho **subtasks** và failover sang worker khác.
- Per-worker concurrent subtasks và scheduling/distribution policies.
- Record retention/history cleanup tùy edition.

### 17.1. Vì sao không bảo đảm exactly-once?

~~~mermaid
sequenceDiagram
  participant S as SchedulerX
  participant A as Worker A
  participant DB as RDS MySQL
  participant B as Worker B
  S->>A: Execute chunk-12
  A->>DB: COMMIT order-123 expired
  Note over A: Pod dies before result ack
  S->>B: Retry/failover chunk-12
  B->>DB: Conditional update order-123
  DB-->>B: 0 affected rows (already expired)
  B-->>S: Report subtask completed
~~~

Scheduler không thể luôn phân biệt chắc chắn lần đầu **chưa ghi** với **đã ghi nhưng mất ACK**. Vì vậy **effects có thể được lặp lại**. Nên coi retries/failover là **at-least-once** ở mức kết quả nghiệp vụ cho tới khi có **idempotency/concurrency controls** rõ ràng; không quảng bá exactly-once transactions.

### 17.2. Retry decision matrix

| Lỗi | Retry? | Điều kiện |
| --- | --- | --- |
| RDS network timeout | Có thể | Bounded, transaction idempotent, backoff |
| HTTP 503 downstream | Có thể | Jitter, retry budget, capacity |
| Unique-key conflict trên idempotency ledger | Đọc kết quả cũ, không lặp effect | Key đúng request |
| Data schema invalid | Không tự retry vô hạn | Fix source/code, cảnh báo |
| Auth `AccessDenied`/wrong appKey | Không | Sửa permissions/secrets |
| Order đã thanh toán | Không như transient failure | Business no-op hoặc record conflict |
| Worker crash giữa chunk | Có | Checkpoint + safe reprocessing |
| Legal hold/retention block | Không | Review/approval, không bypass |

### 17.3. Retry budget

Nếu SchedulerX retry job 3 lần, ứng dụng HTTP client lại tự retry 5 lần, message consumer retry thêm 10 lần thì tổng tác động tới downstream có thể tăng **theo tích các tầng retry**. Dùng **deadline toàn tác vụ**, max attempts, exponential backoff/jitter khi app tự retry, circuit breaker và downstream concurrency cap. Thực hiện load test error path chứ không chỉ happy path.

### 17.4. Timeout khác rollback và cancellation

Job bị server đánh dấu timeout không có nghĩa một truy vấn RDS hoặc HTTP call đã rollback. Pod đang chờ network I/O có thể vẫn có side effects sau lúc monitor báo failure. Thiết kế DB/read/connect timeouts, check cancellation giữa batches, graceful shutdown và **conditional writes/fencing token** nếu worker cũ và worker retry có thể chạy đồng thời.

## 18. Idempotency với RDS và transactional outbox

Job **expire-unpaid-orders** nên dùng conditional update và ghi event vào **transactional outbox** trong cùng một transaction:

~~~sql
-- MySQL sandbox schema; không chạy trên dữ liệu production.
CREATE TABLE orders_demo (
    order_id VARCHAR(64) PRIMARY KEY,
    status VARCHAR(20) NOT NULL,
    expires_at DATETIME(6) NOT NULL
);

CREATE TABLE outbox_demo (
    event_id VARCHAR(128) PRIMARY KEY,
    aggregate_id VARCHAR(64) NOT NULL,
    event_type VARCHAR(64) NOT NULL,
    payload_json JSON NOT NULL,
    created_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
    published_at DATETIME(6) NULL
);
~~~

Trong service/DAO của ứng dụng, dùng **bind parameters** và transaction:

~~~sql
START TRANSACTION;

UPDATE orders_demo
SET status = 'EXPIRED'
WHERE order_id = :orderId
  AND status = 'PENDING'
  AND expires_at <= :businessCutoff;

-- PSEUDOCODE: chỉ chạy INSERT khi UPDATE affected rows = 1.
INSERT INTO outbox_demo (
    event_id, aggregate_id, event_type, payload_json
) VALUES (
    :eventId, :orderId, 'OrderExpired', :safeJsonPayload
);

COMMIT;
~~~

Đây là **pseudocode SQL có named parameters** và conditional branch ở application, không phải script MySQL CLI copy/paste. `:eventId` có thể là `"order-expired:" + orderId + ":" + transitionVersion`. Nếu hai workers cùng thử, chỉ một chuyển `PENDING → EXPIRED`; worker còn lại thấy **affected rows=0** và không thêm event. Publisher của outbox sẽ gửi message sang EventBridge/MNS; consumers vẫn dedup bằng `eventId` vì publisher có thể gửi lại khi mất ACK.

### 18.1. Vì sao không phát event trước COMMIT?

~~~text
Job update DB
  → Send EventBridge OrderExpired (success)
  → DB COMMIT fails
  → Consumer sees expired event but DB order is still PENDING
~~~

Transactional outbox giúp tránh dual-write race giữa DB và message bus, nhưng không tạo distributed exactly-once; **publisher/consumer đều phải idempotent**.

### 18.2. Ledger cho báo cáo ngày

~~~sql
CREATE TABLE job_report_ledger (
    job_name VARCHAR(100) NOT NULL,
    business_date DATE NOT NULL,
    input_version VARCHAR(64) NOT NULL,
    status VARCHAR(20) NOT NULL,
    updated_at DATETIME(6) NOT NULL,
    PRIMARY KEY (job_name, business_date, input_version)
);
~~~

Một logical report cho business date có thể cần **reprocess** khi nguồn late-arriving thay đổi; vì vậy phiên input/version cần được ghi. Dùng state machine **NEW → RUNNING → VERIFIED → PUBLISHED** với conditional transition. Không dùng `jobInstanceId` làm unique key của báo cáo vì rerun/backfill có thể tạo instance ID mới cho **cùng business date**.

### 18.3. Checkpoint theo chunk

| Field | Ý nghĩa |
| --- | --- |
| `jobName` | Nghiệp vụ xác định |
| `businessDate` | Cửa sổ dữ liệu |
| `partitionVersion` | Quy tắc sharding/batch |
| `chunkId` | Stable range/batch ID |
| `lastProcessedKey` | Cursor có index và thứ tự ổn định |
| `status` | NEW/RUNNING/COMPLETED/FAILED |
| `attemptCount` | Lượt thử, không tự coi = business writes |
| `completedAt` | Timestamp UTC |

Checkpoint phải được ghi **cùng transaction hoặc theo cơ chế nhất quán** với tác động nghiệp vụ. Nếu đánh dấu chunk complete trước khi dữ liệu commit, retry sẽ bỏ sót; nếu ghi dữ liệu xong nhưng checkpoint chưa kịp lưu, retry phải idempotent.

## 19. Workflow DAG liên ứng dụng

SchedulerX Workflows theo docs 21/09/2026 có thể nối jobs thuộc **cùng hoặc khác application groups**, theo thứ tự logic; workflow có dependencies và **Publish** để tự động chạy.

~~~mermaid
flowchart TD
  S["00:30 prepare_orders_snapshot"] --> A["01:00 aggregate_sales"]
  S --> B["01:00 validate_refunds"]
  A --> C["01:30 reconcile_ledger"]
  B --> C
  C --> D["02:00 export_report_oss"]
  D --> E["02:15 notify_dashboard"]
~~~

Node `C` cần `A` **và** `B` success. Đây là **DAG**; không tạo vòng `C → A`. SchedulerX **không rollback** A/B khi D fail; mỗi node phải idempotent và có compensating/recovery steps khi cần.

### 19.1. Tạo workflow trên Console

1. Chọn **Region và namespace** đúng.
2. **Workflow Management → Create Workflow**, nhập name, description, application.
3. Theo docs hiện hành, **workflow được schedule bằng cron**, không dùng mọi time type của standalone jobs.
4. **Create Job** hoặc **Import Jobs** từ application khác, kéo edges theo producer/consumer.
5. Với jobs chỉ chạy trong DAG, chọn **Time Type = none** nếu không muốn độc lập phát schedule riêng.
6. Dùng **Run Once** thử trong sandbox, kiểm dependencies và output thật.
7. **Publish** workflow để bắt đầu auto schedule.
8. Theo dõi **Instance History/Instance Diagram**, owner và notification.

### 19.2. Các trạng thái và thao tác

Tài liệu workflow dùng **Waiting** (xám), **In Pool** (vàng), **Running** (xanh), **Successful** (xanh lá), **Failed** (đỏ), **Skipped** (xám đậm). Có các thao tác:

- **Rerun failed workflow instance:** chạy lại failed nodes và downstream theo semantics docs; không mặc định rerun mọi upstream đã success.
- **Rerun node only:** chỉ node chọn.
- **Rerun node and downstream:** chọn cả downstream; cần thận trọng data effects.
- **Pause:** dừng việc bắt đầu nodes tiếp theo sau khi running nodes kết thúc.
- **Resume/Stop:** khôi phục/kết thúc instance theo quyền.

`Successful` chỉ là kết quả processor, **không chứng minh bản báo cáo đã đúng dữ liệu và sẵn sàng phục vụ** nếu không có quality gate.

### 19.3. Không đặt cùng một job ở hai lịch độc lập

Nếu `aggregate_sales` vừa có own cron 02:00, vừa là workflow node được kích hoạt từ upstream, có thể có **hai logical runs**. Để tránh trùng, chọn một nguồn trigger, dùng `none` cho workflow-only jobs hoặc bảo vệ bằng idempotency+businessDate. Khi phân quyền cross-application, kiểm đúng namespace/groupId và ownership.

## 20. SchedulerX workflow và DataWorks workflow

| Tiêu chí | SchedulerX workflow | DataWorks workflow |
| --- | --- | --- |
| Trọng tâm | Java/Spring/HTTP/script business jobs | Data Integration, MaxCompute/Hologres/EMR ETL |
| Workers | Ứng dụng/agent ACK/ECS và integrations | DataWorks resource group/engines |
| DAG | Cross-application jobs | Data pipeline lineage và upstream |
| Scheduling | Cron của workflow theo docs hiện hành | Cycles theo DataWorks scheduling |
| Backfill | Job params, replay/trigger do ứng dụng thiết kế | DataWorks có mechanisms cho historical partitions |
| Transaction | Không multi-service ACID | Không multi-engine ACID |
| Dùng cho | Đơn hàng quá hạn, thông báo, business reconciliation | Dữ liệu phân tích lớn/T+1 SQL |

Có thể dùng cả hai: SchedulerX điều phối business workflows trên Spring Cloud Alibaba/ACK, DataWorks làm warehouse ETL. **Không** cài cùng một công việc trên cả hai lịch nếu không thiết kế duplicate prevention/ownership rõ.

## 21. Chạy SchedulerX agent trên ACK và ECS

**ACK** giúp scale Spring Boot Pods; SchedulerX worker agent nằm trong ứng dụng và đăng ký `groupId/namespace`, nên số workers kết nối thay đổi theo rollout/HPA. Điều phối phải chịu được Pod churn mà không yêu cầu giữ vĩnh viễn một Pod nhất định.

### 21.1. Deployment của worker service

~~~mermaid
flowchart TD
  ACK["ACK Deployment: replicas 3"] --> P1["Pod 1: Spring Boot + agent"]
  ACK --> P2["Pod 2: Spring Boot + agent"]
  ACK --> P3["Pod 3: Spring Boot + agent"]
  P1 --> MSE["SchedulerX application group"]
  P2 --> MSE
  P3 --> MSE
  P1 --> DB["RDS business database"]
  P2 --> DB
  P3 --> DB
  HPA["HPA: scale 3 to 6 workers"] -. "capacity changes" .-> ACK
~~~

### 21.2. Checklist ACK deployment

1. Có container image đã kiểm thử với **Spring Boot + SchedulerX starter**, phù hợp Java/agent compatibility.
2. Worker Pods được gắn **Kubernetes namespace, service account, network policy** phù hợp; SchedulerX namespace là một thông số **khác**.
3. Injection `SCHEDULERX_APP_KEY` qua ACK Secrets / KMS Secrets Manager integration phù hợp, không để secret vào ConfigMap hoặc image.
4. Network egress từ Pod/VPC tới **SchedulerX endpoint đúng Region** và backend RDS/OSS/API.
5. Spring readiness/liveness probes và `terminationGracePeriodSeconds` đủ để thực hiện shutdown/cancel an toàn theo workload; không giả định mọi batch sẽ xong trong grace period.
6. Đặt CPU/memory requests/limits dựa trên executor threads và MapReduce master memory; thử load trước.
7. Rollout với `maxUnavailable` phù hợp, tránh toàn bộ workers offline và chậm lịch.
8. Check SchedulerX **Application Management → Workers/Instances** sau deploy; số worker connected gần tương ứng số Pods dự kiến.
9. Khi HPA thay replicas, đo **task distribution** và RDS load; thêm worker không tự tăng DB capacity.
10. Có application owner và mechanism disable/stop jobs trước maintenance.

### 21.3. Graceful shutdown và fencing

~~~text
ACK sends SIGTERM
  → Spring Boot begins graceful shutdown
  → agent/processor should honor cancellation or stop accepting tasks
  → finish current short transaction, persist durable checkpoint
  → terminate within Pod grace window if possible
  → scheduler may retry incomplete work on another worker
~~~

Không dựa vào SIGTERM để **đảm bảo** một job không bao giờ bị chạy hai lần. Node chết đột ngột, OOMKilled, network partition hoặc K8s force kill vẫn có thể xảy ra. Với job xử lý hàng giờ, tách thành chunks ngắn hơn và có checkpoint/fencing.

### 21.4. ECS worker vs ACK worker

| Đặc điểm | ECS | ACK |
| --- | --- | --- |
| Lifecycle | Host/VM rolling maintenance | Pod rescheduling, rollout, HPA |
| Identity | Instance role/secure secret injection | Pod service account/role mechanism + Secrets |
| Resource metric | VM CPU/memory/load | Container cgroup + node load |
| Restart | Service process/systemd | Pod restart/eviction |
| Tăng worker | ECS ASG/manual | Kubernetes replicas/HPA |
| Rủi ro | Agent cấu hình lệch trên host | Pod churn/fencing/concurrency |

Với ACK, tài liệu client có option `spring.schedulerx2.enableCgroupMetrics` (default false) để dùng metrics cgroup; cấu hình và test theo runtime/agent release. Không mặc định host CPU phản ánh đúng container quota.

## 22. Mạng, endpoint và kết nối an toàn

SchedulerX server và agent trao đổi qua **endpoint theo Region**; worker cũng cần truy cập downstream. Các lỗi thường khác nhau:

| Kết nối | Kiểm tra | Triệu chứng |
| --- | --- | --- |
| Worker → SchedulerX | Region endpoint, DNS, VPC/Internet capability, firewall/proxy | `no worker available` |
| Worker → RDS | VPC/VSwitch, SG/whitelist, credentials, DB port | SQL connection timeout |
| Worker → OSS | OSS endpoint/Region, RAM permissions, path/prefix | `AccessDenied`/timeout |
| Worker → FC/EventBridge | API endpoint/identity policy, quotas | Invocation failures |
| Worker → SLS/ARMS | Permissions/endpoint, agent sampling | Không có logs/traces |

Docs **Connect a Spring Boot application** nói agent phải kết nối **cùng Region** với SchedulerX; với môi trường ngoài Alibaba Cloud có cơ chế **Internet region/endpoint** được hỗ trợ và cần quyền truy cập Internet. Không tự mở public RDS hoặc inbound server agent port ra `0.0.0.0/0` chỉ để “test network”.

### 22.1. Security group và NetworkPolicy

- Chỉ cho worker egress tới endpoints/ports cần thiết.
- RDS whitelist không mở toàn Internet; dùng private endpoint khi hỗ trợ.
- NetworkPolicy cho ACK không vô tình chặn service discovery/heartbeats.
- Nếu môi trường multi-VPC, đánh giá **CEN/PrivateLink/peering/VPN** và DNS routing, không giả định cùng tài khoản tự thông.
- Nếu lỗi **DNS `DomainNotFoundException`**, kiểm resolver/endpoint/Region trước khi tăng retry.

### 22.2. Worker address khi nhiều network interfaces

SDK option `spring.schedulerx2.host` cho phép chỉ định địa chỉ khi máy có nhiều NIC hoặc VPN; `port` có default random available port theo docs. Nếu service thấy worker registered nhưng dispatch timeout, kiểm agent advertise address/port, node/pod reachability và runtime firewall; không chọn IP public tùy tiện.

## 23. IAM, appKey, secrets và phân quyền vận hành

**RAM** kiểm quyền quản lý tài nguyên SchedulerX/MSE; **appKey** cho agent kết nối application group; **database/OSS credentials** là quyền truy cập dữ liệu. Ba lớp này **khác nhau**:

| Lớp | Thông tin nhạy cảm | Quyền tối thiểu |
| --- | --- | --- |
| RAM cloud control plane | STS token/role access | Tạo/sửa job hoặc xem instance theo owner |
| SchedulerX application identity | `groupId` + `appKey` | Đăng ký worker đúng application/namespace |
| RDS MySQL | DB account/STS mechanism nếu có | Đọc/ghi đúng bảng/rows nghiệp vụ |
| OSS | RAM role, bucket/prefix policy | Chỉ ghi báo cáo prefix được duyệt |
| EventBridge/FC | Invoke/publish permissions | Chỉ event bus/function được duyệt |
| SLS/ARMS | Log access | Chỉ reader/owner được phân quyền |

### 23.1. Không đặt bí mật trong Job Parameters

`JobContext.getJobParameters()`/instance params có thể hiển thị trong Console/logs và bị nhiều nhân sự vận hành đọc. Không đưa `appKey`, `DB_PASSWORD`, Alibaba Cloud AccessKey, email danh sách khách hàng, webhook có token hoặc PII vào đó. Dùng **secret references** với runtime IAM/KMS integration phù hợp.

### 23.2. Separation of duties

Một mô hình mẫu:

- **Developer:** sửa `JavaProcessor` và chạy dev jobs.
- **Release manager:** deploy image đã test sang ACK/ECS.
- **Scheduler operator:** xem instances, lịch, alerts và được **Run Once/Rerun** trong phạm vi approved.
- **Security/data owner:** duyệt jobs có data-sensitive effects, credential rotation và retention.
- **FinOps:** xem mức task hosting/scheduling CUs mà không cần quyền xóa jobs.

Hành động **Run Once** trên một job gửi thông báo hoặc ghi RDS cũng là **production mutation**. Không coi đây là nút vô hại; yêu cầu quyền và approval như một API write operation.

### 23.3. Workflow params và injection

Một job `executeSql` nhận arbitrary SQL string từ `instanceParameters` rồi chạy trên RDS có thể trở thành endpoint phá hoại dữ liệu. Chỉ nhận **typed parameters** (businessDate, opaque range ID) qua validation/allowlist, không xây raw SQL từ untrusted strings. Dùng prepared statements, per-tenant authorization và audit.

## 24. Observability: logs, traces, stack và alerts

SchedulerX có **Application Management, Task Management, Execution Records/History**, monitoring và alerts. Professional edition cung cấp khả năng history/log tracing sâu hơn; theo docs billing 2026, Basic có giới hạn **30 recent records** mỗi task, Professional cho thấy **300 recent records và archived records khoảng 60 ngày** khi tính năng được bật.

| Điều cần đo | Ví dụ | Mục tiêu |
| --- | --- | --- |
| Scheduled vs actual start | Dispatch lag | Phát hiện worker busy/clock |
| Execution latency p95/p99 | 90% batch dưới 5 phút | Capacity baseline |
| Success/failure/retry rate | Attempts per logical run | Alert/harden retry |
| Missed/skipped runs | Concurrency=1 discard | Backfill missing business windows |
| Active/connected workers | Expected replicas vs online | Không có worker |
| Worker saturation | CPU/memory/disk/load, thread pools | Tránh OOM/throttling |
| Subtask progress | Completed/failed chunks | Detect stragglers |
| SLA completion | Báo cáo trước 08:00 | Business impact |
| DB/OSS effects | Modified rows, unique conflicts, bytes | Data correctness |
| Billing CUs | Hosting vs scheduling | Forecast cost |

### 24.1. Alerts và contact groups

Tài liệu MSE/SchedulerX cho phép cấu hình thông báo **task failure, timeout, no worker available**, success nếu muốn, qua **DingTalk, email**, Professional có thêm **SMS, phone, WeCom, Lark** tùy Region/edition. Dùng contact group có primary/secondary owner, không gửi lỗi production tới mailbox không ai đọc. **Success notification cho mọi job 5 giây** gây alert fatigue và cost.

### 24.2. SLS và distributed tracing

Với edition/tích hợp hỗ trợ, bật **Simple Log Service** cho task logs, dùng **Managed Service for OpenTelemetry/ARMS** để liên kết job → Spring service → RDS/OSS/FC. Ghi structured fields:

~~~json
{
  "jobName": "expire-orders",
  "jobId": 4242,
  "instanceId": 100001,
  "businessDate": "2026-11-28",
  "chunkId": "range-004",
  "attempt": 1,
  "durationMs": 5218,
  "rowsUpdated": 500,
  "result": "SUCCESS"
}
~~~

JSON là **mẫu log giả**, không phải response của SDK. Dùng trace correlation nhưng không đặt số điện thoại, token, AppKey, SQL chứa PII hay signed OSS URLs vào logs. Log retention và phí SLS/ARMS theo policy/edition.

### 24.3. Job Success nhưng dữ liệu sai

Nếu job `generate_daily_sales` trả `new ProcessResult(true)` sau khi xuất file OSS, chưa chắc file có **đúng ngày, đủ rows, không trùng và tổng tiền khớp RDS**. Kết hợp quality checks trong job hoặc workflow node riêng. Khi quality fail phải trả failure/alert và **không publish** báo cáo sai.

## 25. Troubleshooting: từ “No worker available” đến failed subtasks

| Triệu chứng | Nguyên nhân hay gặp | Kiểm tra |
| --- | --- | --- |
| `no worker available` | Không có worker connected, sai groupId/namespace/Region | Application Management/instance list |
| `DomainNotFoundException` | DNS/endpoint sai hoặc bị firewall | Region endpoint, DNS, proxy |
| `can not find namespaceId` | Namespace ID sai | Access Configuration |
| `ClassNotFoundException` | Processor FQCN sai hoặc JAR chưa deploy | Classpath/Image version |
| Spring bean not found | Thiếu `@Component`, AOP proxy, devtools, classloader | Spring context/agent version |
| Local Spring timer vẫn chạy | `SchedulingConfigurer` custom override scheduler hoặc takeover chưa bật | Scheduler registration |
| Job không chạy đúng cron | Timezone, calendar, disabled, no worker, busy | Validate Cron, instance history |
| Worker "busy" | CPU/memory/disk/load threshold | Worker metrics, pod limits |
| `used space beyond 90%` | Worker filesystem full | ECS/Pod disk resources |
| `submit jobInstanceId to worker timeout` | Worker disconnect, deployment churn | Connectivity/agent logs, version |
| `don't update progress more than 60s` | Worker chết hoặc heartbeat không còn | Pod restarts/CPU starvation/network |
| Dữ liệu trùng | Retry/failover hoặc Broadcast sai mode | Business ledger, conditional writes |
| Missing records sau schedule | Concurrency=1 discard hoặc shard mapping | Expected windows/chunk manifest |
| MapReduce OOM | Master cache quá nhiều results/subtasks | Reduce payload/concurrency |
| Job timeout nhưng DB còn ghi | Cancellation không kiểm và timeout I/O dài | Trace/transaction/locks |
| Logs không có | SLS integration/edition/index/log config | Logstore/permissions |
| Chi phí tăng | Nhiều workers + non-standalone jobs, second_delay | Hosting/scheduling CU breakdown |

### 25.1. Chẩn đoán theo thứ tự

1. Chốt **Region/namespace/groupId/job ID/instance ID**, business date, UTC timestamp và owner.
2. Kiểm app có **connected workers > 0**, đúng image/agent version.
3. Kiểm **cron/timezone/calendar**, time type, enabled status, workflow Publish và instance concurrency.
4. Mở **execution history**, quan sát state/attempt/retry/subtasks, phân biệt schedule skipped với failed.
5. Mở **processor logs/stack traces/SLS** nếu edition hỗ trợ; xác định error code và exact range/partition.
6. Kiểm **network/permissions** riêng cho SchedulerX endpoint vs RDS/OSS/FC.
7. Xem **business ledger/outbox/checkpoint**: phần nào đã commit, phần nào còn thiếu?
8. Quyết định retry **phạm vi nhỏ nhất**, không chạy lại cả triệu records nếu một shard lỗi.
9. Test rerun/backfill idempotent, verify output counts, quality, event dedup.
10. Báo cáo root cause, data impact, recovery, prevention và chi phí.

### 25.2. Đừng chữa lỗi bằng mở quyền hoặc tăng retries vô hạn

`AccessDenied` không phải lỗi transient; cấp quyền **đúng RDS table/OSS prefix**, không mở `AdministratorAccess`. Khi worker busy, **giảm batch size/concurrency** có thể an toàn hơn thêm workers vì RDS/OSS limits. Tắt alerts sẽ che downtime chứ không cải thiện hệ thống.

## 26. Hiệu năng và capacity: worker count không bằng database capacity

**SchedulerX điều phối song song** nhưng backend vẫn có CPU, memory, network, IOPS và connection constraints. Nếu 8 Pods mỗi Pod có 10 concurrent subtasks, về lý thuyết cùng lúc có **80 subtasks** gọi RDS, chưa tính web traffic và service dependencies.

\[
\text{Peak RDS calls}\ \approx
\text{workers}\times\text{subtasks per worker}\times
\text{DB calls in-flight per subtask}.
\]

| Workload | Bottleneck | Chiến lược |
| --- | --- | --- |
| RDS UPDATE nhiều row nhỏ | Lock contention, connection pool | Batch hợp lý, conditional updates, concurrency cap |
| Scan 2 triệu orders | Full table scan/offset pagination | Index, keyset range, partition pruning |
| Generate OSS reports | Memory heap, object size, request rate | Stream, multipart uploads, bounded memory |
| Call FC/API đối tác | Rate limits, cold start, external 503 | Token bucket, bounded retry, request IDs |
| MapReduce 100.000 subtasks | Master heap/dispatch overhead | Gộp chunks, pull mode nếu hỗ trợ |
| Broadcast cache refresh | Mọi worker tải cùng data về | Jitter, cache version, total egress budget |
| 1-second scheduling | High-frequency dispatch/worker load | Second-delay mode, data-flow architecture |

### 26.1. Phân phối đồng đều không đủ

Một shard chứa 90% đơn hàng, ba shards còn lại chỉ 10% thì mọi worker đều có việc nhưng **critical path** vẫn nằm ở shard lớn. Dùng **data skew metrics**, chia theo range sizes/dynamic MapReduce và chọn least-load strategy theo SDK hỗ trợ; không chỉ tăng replicas.

### 26.2. Backpressure

Nếu RDS báo `Too many connections` hoặc p95 tăng, **giảm per-worker concurrency**, giới hạn batch size, trì hoãn noncritical jobs, đánh giá read replicas/indexes. SchedulerX làm nhanh **dispatch** không đồng nghĩa giúp RDS làm nhanh transaction. Monitor `lock wait` và số open connections.

### 26.3. Worker busy thresholds

MSE SchedulerX application config có thresholds cho **CPU load, memory usage, disk usage** và `Trigger Busy Machine`/global count/auto scale options. Nếu worker bị coi là busy, SchedulerX có thể giảm dispatch/ghi lỗi availability; **không tắt busy protections** chỉ để chạy job đúng giờ mà không hiểu memory/headroom.

## 27. FinOps: Task Hosting CUs và Task Scheduling CUs

Theo **SchedulerX Billing overview** cập nhật 26/08/2026, dịch vụ có hai editions:

| Edition | Billable | Các điểm khác |
| --- | --- | --- |
| **Basic** | **Task hosting CU** | Cơ bản, giới hạn history/visualization/alert |
| **Professional** | **Task hosting CU + task scheduling CU** | Nhiều khả năng logs/traces/workflow instance graph và alerts nâng cao |

Tài liệu có ghi daily free quotas (ví dụ **5 hosting CUs và 30 scheduling CUs/ngày** tại thời điểm tài liệu), nhưng **giá/tier/Region và điều kiện** phải kiểm Billing Console thực tế; không hardcode giá tiền trên từng CU.

### 27.1. Hosting CU

Theo công thức tài liệu, cho **một application**:

\[
\text{Hosting CUs}=
\text{Enabled Standalone Jobs}+
\text{Enabled Non-standalone Jobs}\times\text{Connected Workers}.
\]

Ví dụ có **3 workers**, **5 Standalone jobs**, **3 Sharded jobs** và **2 second-delay non-standalone jobs**:

\[
5+(3+2)\times3=20\ \text{Hosting CUs/ngày (ước lượng)}.
\]

Tài liệu nêu cách tính dựa trên **số tasks enabled đồng thời cao nhất trong ngày**, không chỉ tổng số job definitions từng được tạo. Tắt job không còn dùng và cân nhắc riêng ứng dụng worker/test groups có thể giảm hosting CUs.

### 27.2. Scheduling CU

Theo bảng ví dụ docs:

- 5 Standalone jobs chạy **mỗi ngày một lần** → \(5\times1=5\) CUs/day.
- 3 Sharded jobs chạy **mỗi giờ**, mỗi lần schedule 3 workers → \(3\times24\times3=216\) CUs/day.
- 2 `second_delay` jobs chạy **mỗi 10 giây** → mỗi job được tính **1 scheduling CU/phút**, nên \(2\times1{,}440=2{,}880\) CUs/day.
- Tổng **ước lượng** \(5+216+2{,}880=3{,}101\) Scheduling CUs/day.

**Giả định ở phép tính:** chính sách tính của edition/Region đúng như docs 2026, các jobs enabled đủ 24 giờ và số workers được scheduler phân bố như ví dụ. `second_delay` có billing khác khi so `cron/fixed_rate`; không nội suy rằng 10 giây nghĩa 6 CUs/phút theo mô hình second-delay.

### 27.3. Tối ưu ngân sách

- Nếu chỉ có 3 jobs daily, có thể Basic đủ; xem requirements logs/traces/alert và OpenAPI trước khi chọn.
- Một ứng dụng có 20 workers và 100 non-standalone jobs có thể có **hosting CU lớn**, dù ít job thực chạy.
- Chọn Standalone cho tác vụ singleton không chỉ đúng nghĩa nghiệp vụ mà còn ảnh hưởng phí.
- Chuyển job second-delay liên tục sang event-driven message consumer nếu bản chất là chờ sự kiện.
- Chỉ giữ active workers cần thiết; bớt long-idle/stale connected workers và orphan application groups.
- Giảm retries vô ích, tránh quá nhiều subtasks/map payload, tính cả ECS/ACK/RDS/OSS/SLS.

**FinOps không được đánh đổi độ chính xác và khả năng phục hồi:** giảm concurrency quá thấp làm trễ SLA; tắt alert/log làm khó điều tra sự cố; xóa history trái nghĩa vụ audit.

## 28. Release management, compatibility và ownership

Khi code job được đóng trong Spring Boot image, sửa một `JavaProcessor` thường đòi **build/deploy ứng dụng**, khác việc đổi lịch trên Console. SchedulerX cũng có mô hình **upload JAR + hot reload processor** theo tài liệu, nhưng cần đánh giá rủi ro classloader, dependency isolation và supply-chain security trước khi dùng production.

### 28.1. Release pipeline

~~~mermaid
flowchart LR
  PR["PR: JavaProcessor + schema + job manifest"] --> TEST["Unit/integration/security tests"]
  TEST --> IMAGE["Build signed image"]
  IMAGE --> STAGE["Deploy ACK staging"]
  STAGE --> CONNECT["Verify workers registered"]
  CONNECT --> RUN["Run Once with sandbox parameters"]
  RUN --> REVIEW["Owner change approval"]
  REVIEW --> PROD["Deploy prod + job config release"]
  PROD --> OBS["Monitor SLO, data correctness, rollback"]
~~~

### 28.2. Config change risk

| Change | Có thể gây gì? | Check |
| --- | --- | --- |
| Đổi class processor path | ClassNotFound | Image version + job definition |
| Đổi Cron/timezone | Mất/nhân đôi một kỳ | Preview next triggers |
| Standalone → Broadcast | Chạy N lần thay một lần | Side effects + workload plan |
| Tăng shard count | Partition mapping đổi | Checkpoint/version migration |
| Tăng task concurrency | RDS/OSS quá tải | Load test |
| Bật retry/failover | Duplicate side effects | Idempotency test |
| Tắt job | Không có báo cáo/nhắc thanh toán | Owner/deadline review |
| Đổi appKey/groupId | Worker offline | Rotation + dual-connect plan nếu hỗ trợ |
| Đổi Logback/agent SDK | Logging conflict/bean resolution | Staging startup test |

### 28.3. API Trigger từ chương trình ngoài

Nếu job được kích hoạt bằng API (thay vì Cron), phải kiểm SDK/OpenAPI auth/quotas và lưu `triggerRequestId`, dynamic parameters, owner, ticket. Mọi API trigger cho `expire-orders` là **hành động có side effects**, không cho public endpoint không auth gọi trực tiếp chỉ vì “job đã có retry”.

### 28.4. Tách job code version và schedule version

Job definition có `cron=02:00`, processor code version `1.3.4`; deploy code mới nhưng Console schedule vẫn giữ. Ngược lại đổi cron có hiệu lực mà không đổi image. Trong audit phải lưu **hai nguồn thay đổi**, liên kết code hash, job ID, groupId, config revision, owner và rollout time.

## 29. Case study: báo cáo doanh thu và đơn hàng quá hạn

**Bối cảnh giả định:** một cửa hàng có 2 triệu đơn hàng trong RDS, Spring Boot service trên ACK 6 Pods, OSS lưu báo cáo, Nacos quản lý service discovery, EventBridge phát sự kiện nghiệp vụ. Doanh nghiệp cần:

- Đơn `PENDING` quá hạn được đổi thành `EXPIRED` mỗi 10 phút.
- Báo cáo doanh thu T+1 sẵn trước **08:00**.
- Không gửi cùng thông báo hai lần khi worker chết.
- Khi 3 Pods được scale lên 6 Pods, không được quét lại toàn bảng.

### 29.1. Phân chia các jobs

| Job | Mode | Lịch | Output |
| --- | --- | --- | --- |
| `expire-pending-orders` | Sharded (4/8 chunks theo test) | Mỗi 10 phút | RDS conditional updates + outbox |
| `publish-expired-events` | Standalone hoặc sharded theo stable outbox ranges | Liên tục theo nhịp phù hợp | EventBridge/MNS |
| `aggregate-sales-daily` | MapReduce/Standalone theo size | 02:00 T+1 | Daily aggregates |
| `validate-sales` | Standalone | Workflow-only | Data quality signal |
| `export-sales-to-oss` | Standalone | Workflow-only | OSS report object/manifest |
| `notify-dashboard` | Standalone | Workflow-only | Internal notification |
| `refresh-local-config` | Broadcast | Khi cần cấu hình mới | Local caches trên mọi Pod |

### 29.2. DAG báo cáo

~~~mermaid
flowchart TD
  SNAP["Prepare snapshot and cutoff"] --> AGG["Aggregate sales T-1"]
  SNAP --> REF["Reconcile refunds T-1"]
  AGG --> VAL["Validate totals/duplicates"]
  REF --> VAL
  VAL --> EXP["Export versioned OSS report"]
  EXP --> PUB["Publish current report pointer"]
  PUB --> NOTIFY["Notify dashboard before 08:00"]
~~~

### 29.3. Định nghĩa đúng đắn của “xong”

Một ngày `2026-11-28` chỉ được báo cáo hoàn tất khi:

1. Sources đã đạt watermark/cutoff được duyệt.
2. Data window **T-1** không lệch timezone.
3. Không có duplicate order IDs/negative amounts sai nghiệp vụ.
4. Tổng doanh thu khớp báo cáo đối soát theo tolerance.
5. OSS report được ghi vào **versioned object key/staging prefix**, checksum/manifest xác nhận.
6. Publish pointer chỉ đổi sau **quality pass**; khi fail có thể tiếp tục phục vụ bản trước nhưng gắn nhãn stale.
7. Logs ghi `jobInstanceId`, `businessDate`, report version, owner và elapsed time.
8. Recovery không gửi nhiều email/events hoặc chạy lại invoice logic ngoài scope.

### 29.4. Khi worker chết lúc 60% dữ liệu

Workflow đánh dấu lỗi hoặc retry; `expire-pending-orders` có checkpoint theo chunk, conditional writes ngăn expired order xử lý lại; outbox event IDs unique ngăn phát sinh event mới từ transition đã commit. Các chunks còn thiếu được tiếp tục sau failover, rồi **reconcile counts**. Không xóa RDS transaction log hay clear job history để ép chuyển trạng thái xanh.

### 29.5. Khi tổng báo cáo đúng nhưng publish thất bại

Không chạy lại toàn bộ `aggregate-sales-daily` vô điều kiện. Nếu stages đã xuất `report/20261128/version-17.csv` và quality pass, chỉ retry **publish pointer/notify** theo idempotency key. SchedulerX workflow **Rerun node only** hoặc node + downstream theo scope phù hợp; đọc trạng thái bên ngoài để tránh gửi notification hai lần.

## 30. Lab 1: chọn execution mode mà không cần tài khoản cloud

**Mục tiêu:** nhận diện chính xác công việc phải chạy một lần toàn cụm và công việc phải chạy trên từng worker.

### 30.1. Đề bài

Giả sử ứng dụng có ba replicas:

| Job | Business intent | Mode khuyến nghị | Số worker chạy trong một trigger |
| --- | --- | --- | --- |
| Dọn local in-memory cache | Mỗi replica phải làm mới | **Broadcast** | 3 |
| Tổng kết doanh thu của ngày D | Một báo cáo logic | **Standalone** hoặc phân phối có kiểm soát | 1 logical instance |
| Đánh dấu 2 triệu orders quá hạn | Chia theo partition | **Sharded** | Tùy shards/workers |
| Xử lý 60 files OSS độc lập | Dispatch nhiều chunks | **Map/MapReduce** | Nhiều subtasks |
| Một script thao tác DB migration | Có risk cao, phải approval | **Standalone** với ledger và change window | Một logical instance (vẫn retryable) |

### 30.2. Các câu hỏi

1. Nếu dùng Broadcast cho `generate-invoice`, có mấy invoice attempts trên ba workers?
2. Nếu dùng Standalone nhưng worker chết sau commit, kết quả có thể lặp không?
3. Nếu tăng số workers từ 3 lên 6, **mode nào** tự tăng số lần thực thi mỗi trigger?
4. Nếu quét 10 triệu rows nhưng RAM worker giới hạn, nên chia theo chunks hay một long-running task?
5. Với `@Scheduled` auto-sync mặc định Broadcast, thao tác cấu hình nào là bắt buộc trước khi xử lý thanh toán?

**Đáp án trọng tâm:** Standalone là **một executor được chọn**, không phải chứng nhận exactly-once; Broadcast chủ đích chạy trên **tất cả workers**, còn distributed processing phải có **data partitioning** chứ không đơn giản lặp nguyên job N lần.

## 31. Lab 2: kết nối Spring Boot Worker vào SchedulerX

**Điều kiện:** tài khoản **sandbox** đã được chủ tài khoản cấp quyền, Region được hỗ trợ, có budget, ứng dụng Spring Boot 2.x/3.x dùng Java và mạng tới endpoint. Có thể học theo bảng cấu hình mà **không thực hiện cloud provisioning** nếu chưa có quyền.

### 31.1. Chuẩn bị

1. Tạo/được cấp một SchedulerX **namespace** dành riêng lab.
2. Trong **Application Management**, tạo application `retail-lab-worker`, ghi lại **groupId/application ID**.
3. Lấy `endpoint`, `namespace ID`, `groupId` và `appKey` ở **Access Configuration**.
4. Thêm `schedulerx2-spring-boot-starter` đã chọn version tương thích theo **Agent Release Notes**; nếu dùng Logback, áp exclusions như mục 7.
5. Tiêm credentials qua environment vars, **không ghi secret vào ticket/git/screenshot**.
6. Tạo `DailySalesCheckJob extends JavaProcessor` như mục 8, trả `new ProcessResult(true)`.
7. Deploy ứng dụng vào ACK/ECS sandbox; kiểm startup logs không có `namespaceId`/endpoint/auth error.

### 31.2. Đăng ký và chạy job

1. Kiểm SchedulerX **Application Management → Workers/Instances** có ít nhất một worker healthy.
2. Tạo **Java Task** `daily-sales-check-lab`; processor FQCN đúng package.
3. Chọn **Standalone**, `Time Type=cron`, cron một thời điểm phù hợp sandbox, timezone rõ.
4. Chỉ cấu hình **Run Once** và alert ở môi trường được duyệt, không chạy job production.
5. Kiểm history có **Job ID, Job Instance ID, attempt và Result**.
6. Scale từ 1 lên 2 Pods nếu budget cho phép, xác minh một logical Standalone run.

### 31.3. Bằng chứng cần lưu

| Bằng chứng | Điều chứng minh |
| --- | --- |
| App/namespace/groupId (đã mask) | Kết nối đúng resource |
| Connected worker count | Agent hoạt động |
| Processor FQCN | Job type Java tìm đúng class |
| Run Once instance ID | Có một lần thực thi |
| Job log có `instanceId` | Context và logging đúng |
| Không có actual secrets trong logs | Secret hygiene |
| Billing/cleanup plan | Không giữ sandbox tài nguyên vô hạn |

**Không cần tạo RDS/OSS resources thật** cho smoke test này.

## 32. Lab 3: chuyển `@Scheduled` và chứng minh không chạy trùng

**Mục tiêu:** kiểm sự khác nhau giữa Spring local scheduling, SchedulerX takeover và auto-sync Broadcast.

### 32.1. Tạo processor quan sát

~~~java
@Service
public class LocalHeartbeatTask {
    private static final org.slf4j.Logger LOG =
            org.slf4j.LoggerFactory.getLogger(LocalHeartbeatTask.class);

    @Scheduled(cron = "0 0/5 * * * ?")
    public void execute() {
        LOG.info("Heartbeat from one Spring application instance");
    }
}
~~~

*Snippet là class độc lập đặt trong source file phù hợp và có imports thực tế. Nó chỉ log, không sửa dữ liệu.*

### 32.2. Mô phỏng ba trường hợp

| Cấu hình | Số Pods | Dự kiến |
| --- | ---: | --- |
| Starter có mặt, **chưa bật takeover** | 3 | Spring local timer thực thi trên **cả ba** |
| Bật takeover, SchedulerX job **Broadcast** | 3 | SchedulerX dispatch tới **cả ba** |
| Bật takeover, SchedulerX job **Standalone** | 3 | Một worker chạy mỗi logical trigger |

### 32.3. Các bước

1. Test local `@Scheduled` trên ba replicas trong staging, xác nhận số logs.
2. Bật `spring.schedulerx2.task.scheduling.scheduler=schedulerx`; tạo `SpringSchedule` job theo đúng class/method.
3. Kiểm không có custom `SchedulingConfigurer` override; nếu có, review trước khi thay.
4. Chọn **Broadcast** và chạy kiểm; cần thấy cả ba workers thực thi.
5. Chuyển sang **Standalone**, chạy kiểm lại và xác minh chỉ một worker xử lý mỗi trigger.
6. Mô phỏng worker được chọn bị ngừng (chỉ trên sandbox) để quan sát retry/failover policy.
7. Thay test job bằng business processor có idempotency sau khi team đã approval.

### 32.4. Tiêu chí đạt

Người học giải thích được vì sao **Broadcast auto-sync là mặc định theo docs**, tại sao Standalone không bảo đảm exactly-once effects và tại sao **không được giữ cả local cron và SchedulerX-managed job** nếu logic không được thiết kế duplicate-safe.

## 33. Lab 4: thiết kế job hết hạn đơn hàng idempotent

**Mục tiêu:** khi SchedulerX retry sau crash, đơn hàng không chuyển trạng thái hai lần và không phát hai events.

### 33.1. Dữ liệu sandbox

~~~sql
INSERT INTO orders_demo (order_id, status, expires_at) VALUES
  ('order-a', 'PENDING', '2026-11-29 01:00:00'),
  ('order-b', 'PAID',    '2026-11-29 01:00:00'),
  ('order-c', 'PENDING', '2026-11-30 01:00:00');
~~~

Chạy ví dụ trên **chỉ sau khi tạo schema sandbox ở mục 18**. Chọn `businessCutoff=2026-11-29 02:00:00` và mỗi order một unique transition key.

### 33.2. Dự kiến sau lần đầu

| Order | Trước | Sau | Event mới |
| --- | --- | --- | --- |
| `order-a` | PENDING, đã quá hạn | EXPIRED | `OrderExpired(order-a)` |
| `order-b` | PAID | PAID | Không |
| `order-c` | PENDING, chưa quá hạn | PENDING | Không |

### 33.3. Mô phỏng retry

1. Worker A xử lý `order-a`, **commit** RDS + outbox.
2. Giả lập worker A mất ACK/trước khi trả `ProcessResult`.
3. Worker B retry chunk chứa `order-a` và `order-b`.
4. Conditional UPDATE của `order-a` trả **affected rows = 0**, không thêm outbox record mới.
5. Outbox publisher có thể thử gửi event lại; consumer dùng **eventId** để dedup.
6. Kiểm DB history/outbox count, không chỉ SchedulerX instance status.

### 33.4. Bài tập lỗi

Nếu chuyển `UPDATE orders_demo ... WHERE status='PENDING'` thành unconditional `UPDATE`, bạn có thể phát duplicate outbox events thế nào? Nếu dùng `DELETE + INSERT` thay update, cần transaction isolation gì? Nếu yêu cầu thông báo email exactly once ở cấp recipient, nên dùng **idempotency ledger cho notification** theo `invoiceId/reminderStage`, không dựa vào mỗi SchedulerX job instance ID.

## 34. Lab 5: sharding, checkpoint và MapReduce

**Mục tiêu:** lập lược đồ chia 10.000 customer IDs thành chunks không trùng và kiểm khả năng retry.

### 34.1. Shard assignment

Giả định có 4 shards, cột `customer_shard` được tính từ stable partition function và index:

| Shard ID | Khoảng logic | Worker dự kiến | Chunk IDs |
| --- | --- | --- | --- |
| 0 | stableHash(customerId) mod 4 = 0 | A | s0-c00... |
| 1 | stableHash(customerId) mod 4 = 1 | B | s1-c00... |
| 2 | stableHash(customerId) mod 4 = 2 | A | s2-c00... |
| 3 | stableHash(customerId) mod 4 = 3 | C | s3-c00... |

**Đây là phân chia logic**, không đảm bảo SchedulerX luôn chọn worker như bảng; worker reassignment/failover có thể diễn ra. Không lưu “worker A sở hữu vĩnh viễn shard 0” trong database.

### 34.2. Bài thực hành

1. Sinh 100 customer IDs giả và áp stable hashing function một cách nhất quán.
2. Tạo `Set` các IDs theo shard, kiểm **union = 100** và **intersection = 0**.
3. Thay shardCount 4 thành 8, so số IDs chuyển shard; giải thích lý do checkpoint/partitionVersion cần cập nhật.
4. Với Map model, chia 10.000 IDs thành **20 PageTasks x 500**, payload chỉ có begin/end IDs.
5. Tạo checkpoint `chunkId/businessDate/status`, cho worker xử lý lại một chunk đã complete; phải **không nhân đôi effects**.
6. Mô phỏng một worker chết, test failure subtask được retry trên worker khác.
7. Đo peak RDS connections khi per-worker concurrency=1/2/5, giải thích kết quả.
8. Nếu dùng reduce, chỉ trả **count/checksum nhỏ**, không trả danh sách 10.000 customer IDs.

### 34.3. Acceptance criteria

| Assertion | Expected |
| --- | --- |
| Shards không overlap | 100 IDs thuộc duy nhất một shard |
| Không mất dữ liệu | Union của shards = full IDs |
| Retry một chunk | Business ledger không tăng duplicate rows |
| Checkpoint đúng | Không mark completed khi transaction chưa commit |
| Worker count đổi | Đúng dữ liệu, có thể khác tốc độ |
| Rate/cost | Không vượt limits RDS/OSS/SchedulerX |

## 35. Lab 6: workflow DAG và diễn tập sự cố

**Mục tiêu:** mô phỏng pipeline báo cáo doanh thu theo DAG trên giấy trước, sau đó thử trên sandbox nếu được phép.

### 35.1. Thiết kế

~~~text
prepare_orders (A)
  ├─ aggregate_sales (B) ─┐
  └─ validate_refunds (C) ┤
                         └─ reconcile_totals (D)
                             └─ export_to_oss (E)
                                 └─ notify_dashboard (F)
~~~

**A, B, C, D, E, F** là jobs thuộc một hoặc nhiều application groups; edges xác định dependencies, không thay quyền truy cập dữ liệu.

### 35.2. Run once và publish

1. Tạo workflow trong **Workflow Management**, chọn cron và timezone sandbox.
2. **Import/Create jobs** A–F, bảo đảm không có directed cycle.
3. Nếu B–F chỉ nên chạy theo workflow, cấu hình **Time Type=none** trên job definitions phù hợp.
4. Dùng **Run Once**, kiểm B/C chạy sau A và D đợi cả B/C success.
5. Xem Instance Diagram; test D failed trong môi trường giả, xác minh E/F chưa chạy.
6. Dùng **Rerun node only** cho D hoặc **Rerun node and downstream** theo đúng ảnh hưởng; xác minh idempotency của export/notification.
7. Chỉ **Publish** cron auto chạy sau khi data owner/SRE duyệt.

### 35.3. SLA và critical path

Giả định durations:

| Node | Duration |
| --- | ---: |
| A | 20 phút |
| B | 35 phút |
| C | 50 phút |
| D | 20 phút |
| E | 15 phút |
| F | 5 phút |

Sau A, B và C có thể chạy **song song**. Tổng critical path:

\[
20+\max(35,50)+20+15+5=110\ \text{phút}.
\]

Nếu workflow bắt đầu lúc **02:00** và không có queue/network delay, completion sớm nhất **03:50**. Để báo cáo đạt SLA **08:00**, có 4 giờ 10 phút headroom lý thuyết; phải tính thêm waiting, retry, source freshness và quality check.

### 35.4. Diễn tập các sự cố

| Sự cố | Kỳ vọng |
| --- | --- |
| A failed | B/C/D/E/F chờ/không publish dữ liệu sai |
| B success, C failed | D không chạy, có alert |
| D failed sau DB commit một phần | Rerun có idempotent key |
| E upload OSS xong nhưng mất ACK | Retry kiểm manifest/checksum, không sinh report trùng vô hạn |
| F gửi notification rồi timeout | Notification ledger ngăn duplicate |
| Worker của E bị OOMKilled | Có checkpoint/retry trên worker khác |
| E chạy hơn kỳ cron tiếp theo | Concurrency policy/missed-run detection |
| Workflow mới chưa Publish | Run Once có thể test nhưng auto schedule chưa chạy |

### 35.5. Báo cáo vận hành lab

Ghi `workflowId`, `wfInstanceId`, các `jobInstanceId`, businessDate, result per node, output manifest và ảnh/chứng cứ của instance DAG. Không chép `appKey`, token hoặc dữ liệu thật vào báo cáo lab.

## 36. Ma trận kiểm thử SchedulerX và microservices

| ID | Kịch bản | Kết quả mong đợi |
| --- | --- | --- |
| SX01 | Mới thêm starter nhưng chưa cấu hình takeover | Local Spring `@Scheduled` vẫn chạy |
| SX02 | Bật `task.scheduling.scheduler=schedulerx` | Managed scheduling hoạt động, không double-run |
| SX03 | Thiếu `@EnableScheduling` ở SpringSchedule integration | Được phát hiện theo prerequisites |
| SX04 | Auto-sync 3 Spring Pods | Mặc định Broadcast theo tài liệu |
| SX05 | Chuyển job từ Broadcast sang Standalone | Một logical execution trên worker được chọn |
| SX06 | `SchedulingConfigurer` custom override scheduler | Phát hiện local schedule không mong muốn |
| SX07 | `groupId` sai | Không kết nối đúng application |
| SX08 | Namespace ID sai | Registration error, không cố chạy |
| SX09 | Endpoint sai Region | Worker không connected |
| SX10 | AppKey sai hoặc bị rotate | Auth failure và alert |
| SX11 | JavaProcessor FQCN không có trên classpath | ClassNotFoundException |
| SX12 | Processor có `@Component` nhưng bean/proxy lỗi | Kiểm Spring bean registration/AOP |
| SX13 | JavaProcessor trả `ProcessResult(true)` | Job instance Success |
| SX14 | Trả `ProcessResult(false, reason)` | Job Failed và retry theo policy |
| SX15 | Exception trong processor | Không bị swallow thành Success |
| SX16 | Job `cron=0 0 2 * * ?` | Chạy theo timezone, đúng kỳ |
| SX17 | BusinessDate T-1, job bị delay sang 03:00 | Không đổi partition sang actual date |
| SX18 | Job yêu cầu 5 giây | Chọn second_delay/version phù hợp |
| SX19 | One-time job xong | Không dựa vào auto history vô hạn |
| SX20 | Concurrency=1, job 75 phút chạy mỗi giờ | Missed/skipped run có cảnh báo và reconcile |
| SX21 | Standalone worker chết sau DB commit | Retry an toàn, không ghi trùng |
| SX22 | Broadcast 3 workers cho cache refresh | Mỗi worker thực thi một lượt |
| SX23 | Broadcast dùng cho tạo invoice | Test phát hiện duplicate business effect |
| SX24 | Sharding 4 shards, 100 records | Union đầy đủ, intersection rỗng |
| SX25 | Đổi shardCount từ 4 lên 8 giữa run | Có partitionVersion/checkpoint migration |
| SX26 | Java/MySQL dùng hai hash khác nhau | Test phát hiện shard mismatch |
| SX27 | SQL OFFSET scan bảng mutable | Bị test dữ liệu động bắt lỗi duplicate/missing |
| SX28 | MapReduce task payload hơn 64 KB | Tách thành chunks/batch reference |
| SX29 | ProcessResult result hơn 1.000 bytes | Chỉ trả metadata/checksum, lưu data ngoài |
| SX30 | Visual MapReduce vượt edition subtask limit | Chia scope hoặc chọn mode/edition khác |
| SX31 | Failover MapReduce subtask đã commit | Business ledger không tăng duplicate |
| SX32 | RDS unique transition key conflict | Reuse prior result, không phát event mới |
| SX33 | Worker report success nhưng source empty | Data quality gate phát hiện |
| SX34 | MapReduce master memory pressure | Giảm result payload/parallelism |
| SX35 | Workflow có cycle | Ngăn deploy/publish trước khi sửa |
| SX36 | Job workflow-only vẫn có cron riêng | Phát hiện duplicate triggers, đổi time type |
| SX37 | A success, B failed, C phụ thuộc cả A/B | C không chạy trước khi prerequisites success |
| SX38 | Workflow chưa Publish | Run Once test được, auto schedule chưa bật |
| SX39 | Rerun node and downstream sau lỗi | Không nhân đôi invoice/report/notification |
| SX40 | Worker Pod OOMKilled | Có incident evidence, retry đúng chunk |
| SX41 | RAM user thiếu quyền xem logs | Least privilege fix, không mở admin toàn account |
| SX42 | SLS log chứa appKey/JWT | Không đạt security review |
| SX43 | Worker busy do CPU/memory/disk | Có alert, giảm load/throttle, không mở vô hạn |
| SX44 | 3 workers, 5 standalone, 5 non-standalone enabled | Hosting CU tính 20 theo ví dụ |
| SX45 | Professional có second_delay 2 jobs trong ngày | Scheduling CUs có tính chất mỗi phút |
| SX46 | App 3 → 6 workers khi sharded job enabled | Kiểm hosting CU, RDS load và data correctness |
| SX47 | ApplicationGroup trỏ nhầm prod credentials từ dev | Bị chặn bởi namespace/IAM/secret policy |
| SX48 | Run Once trên job production gây write | Phải có approval, không coi read-only |
| SX49 | Task failure mà DB đã ghi một phần | Phải so checkpoint/ledger trước retry |
| SX50 | User yêu cầu backfill lịch sử | Explicit businessDate, replay policy, diff report |

**Bằng chứng nghiệm thu:** `jobId`, `jobInstanceId`, `taskId/chunkId`, businessDate, namespace/groupId/Region, worker count, execution mode, scheduleTime, actual start/end, attempts, state, affected business rows, outbox events, data quality output, logs/traces và estimated hosting/scheduling CUs.

## 37. Runbook vận hành và phục hồi sự cố

### 37.1. Job không chạy khi tới lịch

1. Kiểm **timezone, calendar, time type, Cron Validate và effective date**.
2. Kiểm Task Management có job enabled, application group/namespace đúng.
3. Kiểm **connected workers > 0**, trạng thái busy, agent SDK version.
4. Kiểm **instance concurrency=1** có bỏ lượt vì job trước chưa xong.
5. Mở history: không có instance, queued, running hay failed? Đây là những nguyên nhân khác nhau.
6. Kiểm nếu job nằm trong workflow thì workflow đã **Publish** và upstream đã Success chưa.
7. Nếu là `@Scheduled`, xem takeover flag, `@EnableScheduling`, custom schedulers và auto-sync mode.
8. Xác định business window nào thiếu, **backfill đúng scope** thay vì sửa Cron để chạy lại mọi kỳ.

### 37.2. Job thất bại và đã thay đổi RDS

1. Thu `jobId`, `jobInstanceId`, businessDate, chunkId và attempt.
2. Xem RDS transaction log/ledger/outbox: các rows nào đã commit?
3. Dựa vào **business key**, phân biệt completed vs incomplete chunks; không suy từ scheduler result.
4. Nếu lỗi transient, sửa network/health, cho **bounded retry** đúng chunk.
5. Nếu code/schema sai, phải deploy bản sửa, test replay idempotency.
6. Nếu event/message đã phát, kiểm dedup ledger của downstream.
7. Run independent reconciliation, rồi mới đánh dấu logical run `VERIFIED`.

### 37.3. Worker biến mất trong ACK rollout

1. Kiểm Pod `Pending/CrashLoopBackOff/OOMKilled/Terminating`, events và image version.
2. Kiểm SchedulerX worker registered state, namespace/groupId, DNS/endpoint.
3. Xem CPU/memory/cgroup metrics, node disruption, termination grace và log agent.
4. Nếu worker fail giữa subtask, xác định đã failover chưa và có worker cũ tiếp tục side effects không.
5. Giảm concurrency nếu RDS/OSS đang quá tải; chỉ scale workers khi downstream còn headroom.
6. Kích hoạt retry/catch-up theo approval và bảo đảm business idempotency.

### 37.4. MapReduce stuck hoặc memory tăng

- Kiểm root có tạo quá nhiều subtasks cùng lúc không.
- Kiểm task payload <=64 KB, results <=1.000 bytes.
- Kiểm push/pull distribution, per-worker concurrency, master heap và reduce cache.
- Xác định data skew, ID ranges chênh lệch, worker hot spot.
- Dùng durable checkpoints và batch smaller; không chỉ thêm RAM để che lỗi thiết kế.

### 37.5. Workflow deadline trễ

1. Dựng Instance DAG của đúng workflow instance.
2. Phân tích **critical path**, waiting time vs actual processing.
3. Xác định source/DB bottleneck, không tự tăng SchedulerX retries.
4. Ưu tiên job trên critical path, tạm hoãn noncritical jobs theo runbook.
5. Nếu cần rerun, chọn **Rerun node only** hoặc **node and downstream** theo semantics và data effects.
6. Đối soát quality/publish, thông báo người dùng dashboard nếu data stale.
7. Ghi SLA miss, nguyên nhân, bill impact và automation cải thiện.

## 38. Checklist production

### 38.1. Chức năng và lịch

- [ ] Đã xác định SchedulerX phù hợp hơn local Spring cron, Quartz, K8s CronJob hay DataWorks.
- [ ] Job có owner, business objective, expected side effects và data classification.
- [ ] Time Type, cron, timezone, calendar, businessDate offset và effective date được duyệt.
- [ ] Lịch thực tế đã Validate Cron và test ngày cuối tháng/DST phù hợp.
- [ ] Các `@Scheduled` jobs đã có takeover/auto-sync plan; không chạy cả local và managed job.
- [ ] Auto-sync Broadcast đã được rà từng job, singleton business job dùng Standalone.
- [ ] Job chỉ chạy bằng workflow không có lịch độc lập gây double triggers.
- [ ] Missed-run/concurrency=1 discard được monitoring và có catch-up policy.

### 38.2. Worker/điều phối

- [ ] Region, namespace, groupId, appKey và SDK version của agents đúng.
- [ ] `JavaProcessor`/`MapJobProcessor` models tương ứng execution modes.
- [ ] Connected worker count và ACK/ECS health được theo dõi.
- [ ] VPC/SG/endpoint DNS/ports đáp ứng scheduler và downstream traffic.
- [ ] CPU/memory/disk thresholds, Pod resource limits và graceful shutdown phù hợp.
- [ ] Retry/timeout/failover/per-worker concurrency có budget, không vượt DB limits.
- [ ] Shard key/hash, shard count, chunk size và partitionVersion được cố định trong logical run.
- [ ] MapReduce task payload/results giới hạn và không chứa PII.

### 38.3. Dữ liệu và bảo mật

- [ ] RDS conditional writes/unique constraints và checkpoint được kiểm bằng fault injection.
- [ ] Side effects qua EventBridge/MNS/FC có event IDs và consumer dedup.
- [ ] Backfill/retry cùng businessDate không tạo duplicate invoice/notification.
- [ ] Secrets inject từ secret manager/KMS, không lưu trong app properties, Job Parameters hoặc logs.
- [ ] RAM least privilege tách developer, scheduler operator, release manager, data owner.
- [ ] RDS/OSS accesses dùng private endpoints và scoped policies.
- [ ] Không có API trigger không auth cho destructive jobs.

### 38.4. Quan sát, SLA và FinOps

- [ ] Task/Workflow history, SLS/traces và job-level metrics theo edition đã được bật nếu cần.
- [ ] Alerts khi failure, timeout, no worker, missed run, critical SLA, unusual retry counts.
- [ ] Business correctness gates và output manifest trước khi publish.
- [ ] Có runbook cho ACK worker OOM, RDS timeout, class not found, bean issue, MapReduce stuck.
- [ ] Dự toán task hosting/scheduling CUs, ACK/ECS compute, RDS/OSS/FC/SLS traffic và alerts.
- [ ] Có release rollback plan và biết khi nào phải replay data riêng.
- [ ] Chỉ chạy destructive job/test trên sandbox/production khi có authorization rõ.

## 39. Những ngộ nhận thường gặp

| Nhận định sai | Hậu quả | Nguyên tắc đúng |
| --- | --- | --- |
| “Mỗi Pod có @Scheduled, nhưng cùng cron chỉ chạy một lần” | Duplicates khi scale | Spring timer cục bộ mỗi instance |
| “Thêm SchedulerX starter là tự tiếp quản tất cả Spring jobs” | Local scheduler vẫn chạy | Bật `task.scheduling.scheduler=schedulerx` |
| “Auto-sync Spring job mặc định chỉ chạy một worker” | Broadcast trên mọi replica | Review mode, chuyển Standalone khi thích hợp |
| “Standalone bảo đảm exactly-once DB transaction” | Duplicate side effects khi retry | Idempotency/conditional writes |
| “Broadcast làm batch nhanh hơn vì tự chia dữ liệu” | N workers quét cùng rows | Sharding/MapReduce mới chia partition |
| “Sharding 4 shards phải có đúng 4 workers” | Thiết kế cố định sai | Một worker có thể nhận nhiều shards |
| “Shard id=0 luôn chạy ở Pod A” | Retry/failover sai ownership | Shard task có thể chuyển worker |
| “Java hashCode giống MySQL CRC32” | Bỏ sót/trùng records | Một stable partition algorithm |
| “Thêm workers sẽ tự giảm RDS query latency” | DB bị bão hòa | Giới hạn connections/concurrency |
| “Offset pagination trên bảng đang thay đổi không gây trùng” | Missed/duplicated rows | Keyset/range/consistent snapshot |
| “Mỗi row phải là một MapReduce subtask” | Dispatch overhead/master OOM | Chia theo chunks |
| “MapReduce result có thể chứa toàn bộ JSON report” | Vượt payload limit | RDS/OSS giữ data, result là metadata |
| “Failover bảo đảm subtask chỉ thực hiện một lần” | Duplicate billing/notification | Retry at-least-once, outbox/dedup |
| “ProcessResult(true) chứng minh report đúng” | Dữ liệu sai nhưng job xanh | Quality/reconciliation |
| “Cron kiểu Linux 5 trường là đúng với mọi SchedulerX job” | Lịch sai/không hợp lệ | Validate cron theo service |
| “Job chạy trễ thì businessDate phải lấy LocalDate.now” | Ghi sai kỳ | Dựa vào instance schedule/business input |
| “Concurrency=1 tự xếp hàng mọi missed schedules” | Mất một số lượt chạy | Detect discard/backfill |
| “Một time type second_delay 10 giây là 6 scheduling CUs mỗi phút” | Dự toán sai | Theo model docs, 1 CU/phút/job |
| “Mỗi job chỉ tính phí khi chạy” | Hosting CU bị bỏ sót | Enabled jobs + connected worker count |
| “Chọn Basic luôn đủ cho SLS/tracing” | Thiếu observability | Kiểm edition capabilities |
| “Workflow tạo xong là tự chạy” | Không có periodic instances | Publish sau Run Once |
| “Workflow tự rollback mọi RDS updates khi một node fail” | Inconsistent data | Business saga/outbox/recovery |
| “Dùng cùng cron cho workflow và job riêng không sao” | Duplicate triggers | Chọn một trigger owner |
| “Stop/kill tự đảo mọi side effects” | DB đã commit | Checkpoint và compensating actions |
| “AppKey không phải secret vì không là RAM AccessKey” | Worker identity bị lạm dụng | Secret manager + rotation |
| “Worker no available do Cron, cứ sửa giờ là chạy” | Không giải quyết registration | Kiểm Region, namespace, endpoint, appKey |
| “Spring bean not found thì cần cấp AdministratorAccess” | Mở quyền vô ích | `@Component`, classpath, AOP, SDK |
| “SLS log giữ mãi và không tốn chi phí” | PII exposure/cost | Retention, redaction, edition/billing |
| “Run Once production là read-only” | Gửi email, cập nhật RDS thật | Approval và sandbox first |
| “CI/CD deploy Java mới tự đổi schedule Console” | Runtime config drift | Version cả code và job definition |

## 40. Câu hỏi tự kiểm tra

**1. SchedulerX nằm trong dịch vụ Alibaba Cloud nào?** Đây là dịch vụ distributed job scheduling của **MSE (Microservices Engine)** với server–agent model.

**2. Khác biệt quan trọng nhất giữa `@Scheduled` thuần và SchedulerX?** `@Scheduled` local chạy theo từng Spring context; SchedulerX quyết định lịch/distribution và có monitoring/retry modes.

**3. Có ba Spring Pods đều gắn `@Scheduled`, mỗi kỳ cron chạy mấy lần mặc định?** Ba lần, nếu không dùng distributed coordination hoặc logic riêng.

**4. Thêm `schedulerx2-spring-boot-starter` đã chuyển Spring jobs cho SchedulerX chưa?** Chưa; cần `spring.schedulerx2.task.scheduling.scheduler=schedulerx`.

**5. Có được bỏ `@EnableScheduling` khi takeover không?** Không theo docs Spring jobs; vẫn giữ.

**6. Auto-sync Spring jobs mặc định mode nào?** **Broadcast**; có thể đổi sang Standalone khi nghiệp vụ cần một worker.

**7. Standalone có đúng một physical execution suốt đời job không?** Không; retry/failover có thể lặp side effects.

**8. Broadcast phù hợp tác vụ nào?** Làm mới local in-memory cache/config trên tất cả workers.

**9. Sharding khác Broadcast ra sao?** Sharding phân phần dữ liệu cho workers; Broadcast gửi toàn bộ logic cho mọi workers.

**10. Có thể có 10 shards mà chỉ 3 workers không?** Có; workers nhận nhiều shards.

**11. Vì sao hash partition cần ổn định?** Để mỗi record chỉ thuộc một shard và checkpoint/backfill nhất quán.

**12. Vì sao không dùng LIMIT/OFFSET trên bảng thay đổi liên tục?** Insert/delete thay thứ tự vị trí làm records bị lặp hoặc bỏ sót.

**13. `JavaProcessor` trả success thế nào?** `new ProcessResult(true)` theo SDK docs.

**14. ProcessResult false hoặc exception có ý nghĩa gì?** Job failure và policy retry/alert có thể áp dụng.

**15. `jobId` và `jobInstanceId` khác nhau?** Một cái định nghĩa job, một cái là lần kích hoạt cụ thể.

**16. `getJobParameters()` có nên chứa DB passwords?** Không, vì có thể xuất hiện trong logs/Console.

**17. Max task payload của MapReduce là bao nhiêu theo docs 08/2026?** **64 KB**.

**18. Max `ProcessResult.result` là bao nhiêu?** **1.000 bytes**.

**19. Vì sao reduce master có thể OOM?** Kết quả subtasks được cache ở master khi reduce.

**20. Visual MapReduce có giới hạn khác nhau theo edition không?** Có, ví dụ Basic 300 và Professional 1.000 subtasks theo docs thời điểm 2026.

**21. Cron của SchedulerX dùng mấy trường cơ bản?** Seconds, minutes, hours, day-of-month, month, day-of-week, optional year.

**22. Lịch 02:00 T+1 có thể lấy `LocalDate.now()` lúc worker chạy để tính ngày báo cáo không?** Không, vì có thể chậm hoặc backfill.

**23. Khi instance concurrency=1 và job chưa xong, lượt mới có luôn được queue không?** Không; docs nêu có thể discard lượt mới.

**24. Time type nào phù hợp 5 giây?** `second_delay` theo docs; cân nhắc hệ event-driven nếu workload liên tục.

**25. Một one-time job có giữ history lâu dài như recurring job không?** Không được mặc định; theo FAQ job có thể tự hủy.

**26. Retry sau DB commit nhưng mất ACK gây gì?** Có thể lặp side effects, cần idempotency.

**27. Conditional update bảo vệ chuyển trạng thái đơn thế nào?** Chỉ UPDATE khi status còn PENDING, affected rows=1 cho transition duy nhất.

**28. Transactional outbox giải quyết điều gì?** Tránh mất nhất quán giữa DB transaction và tạo intent gửi event; publisher/consumer vẫn cần dedup.

**29. Dùng `jobInstanceId` làm khóa idempotency báo cáo T+1 đã đủ chưa?** Chưa; nhiều instances có thể chạy cùng business date, cần business key/partition version.

**30. SchedulerX workflow có thể gọi jobs thuộc nhiều application groups không?** Có theo docs, phải kiểm quyền/namespace và dependency.

**31. Để workflow chạy tự động sau khi tạo DAG phải làm gì?** Publish, sau khi Run Once và test.

**32. Job chỉ chạy trong workflow nên dùng time type nào?** `none` để tránh lịch riêng gây double trigger.

**33. Workflow node A thành công, node B lỗi thì data A được rollback?** Không; cần business recovery/saga/outbox.

**34. Rerun node only khác rerun node+downstream thế nào?** Một cái chỉ chạy node chọn, cái kia chạy thêm descendants.

**35. Vì sao worker no available cần kiểm groupId/namespace/endpoint trước?** Agent không connected thì Cron/retry không giải quyết dispatch.

**36. `blockAppStart` mặc định theo docs là gì?** `true`, có thể chặn startup khi SchedulerX init lỗi.

**37. SchedulerX worker dùng trong ACK có tự được phép truy cập RDS/OSS không?** Không; cần network/IAM/DB permissions riêng.

**38. Hosting CU tính thế nào?** Enabled Standalone + Enabled non-standalone × connected workers cho một application theo docs.

**39. Basic Edition có bill scheduling CU không?** Theo docs 08/2026 Basic chỉ task hosting CU; Professional có cả hosting và scheduling CU.

**40. Trong ví dụ 3 workers, 5 Standalone + 5 non-Standalone, hosting CUs bao nhiêu?** \(5 + 5\times3 = 20\).

**41. Vì sao second_delay mỗi 10 giây có billing khác cron?** Docs Professional quy ước mỗi second-delay job tính một scheduling CU/phút.

**42. Logs SchedulerX có nên in raw appKey hoặc AccessKey không?** Không; áp redaction và secret management.

**43. ProcessResult Success đã bảo đảm dữ liệu trên OSS đúng chưa?** Chưa; phải kiểm manifest, checksum và data quality.

**44. Khi Pod bị OOMKilled giữa job, thao tác an toàn nhất là gì?** Xác định commits/checkpoints, có bounded retry trên chunk và đối soát dữ liệu.

**45. Tại sao CI/CD phải version cả job code và Console schedule?** Vì thay code không tự đổi lịch và thay lịch không tự deploy image; cần audit drift.

## 41. Tài liệu Alibaba Cloud chính thức

Những tài liệu bên dưới được đối chiếu với nguồn **SchedulerX 2.0/MSE Alibaba Cloud** công bố hoặc cập nhật trong **năm 2026**. Các điều kiện **Region, Basic/Professional Edition, worker/agent version, endpoints, SDK APIs và billing** có thể khác tại thời điểm triển khai; luôn kiểm Console và release notes đang áp dụng. Link này phục vụ tra cứu, **không thay quyền phê duyệt production changes**.

1. [SchedulerX – Connect a Spring Boot application](https://www.alibabacloud.com/help/en/schedulerx/schedulerx-serverless/getting-started/connect-a-spring-boot-application-to-schedulerx) – MSE/SchedulerX server–agent, Application ID/groupId, namespace, appKey, starter, worker settings; cập nhật 24/09/2026.
2. [SchedulerX – Integrate Spring jobs](https://www.alibabacloud.com/help/en/schedulerx/schedulerx-serverless/user-guide/spring-jobs) – `@Scheduled` takeover, starter, `@EnableScheduling`, auto-sync mặc định Broadcast, SpringSchedule; cập nhật 21/09/2026.
3. [SchedulerX – FAQ about Spring jobs](https://www.alibabacloud.com/help/en/schedulerx/schedulerx-serverless/support/faq-about-spring-jobs) – custom `SchedulingConfigurer`, JobContext, Spring task results và local timer conflicts.
4. [MSE – Spring scheduled jobs](https://www.alibabacloud.com/help/en/mse/user-guide/spring-tasks) – hướng dẫn tích hợp Spring Cloud application vào SchedulerX; cập nhật 20/06/2026.
5. [MSE – Connect a Spring application to SchedulerX](https://www.alibabacloud.com/help/en/mse/developer-reference/connect-a-spring-application-to-schedulerx11-1) – agent setup cho Java/Spring.
6. [MSE – Connect a Spring Boot application to SchedulerX](https://www.alibabacloud.com/help/en/mse/getting-started/spring-boot-application-access-to-schedulerx) – starter, properties, appKey, endpoint.
7. [SchedulerX – Java jobs](https://www.alibabacloud.com/help/en/schedulerx/schedulerx-serverless/user-guide/java-jobs) – Standalone, Broadcast, MapReduce/Shard modes, JavaProcessor, ProcessResult, kill; cập nhật 27/08/2026.
8. [SchedulerX – Connect a Java application](https://www.alibabacloud.com/help/en/schedulerx/schedulerx-serverless/getting-started/connect-a-java-application-to-schedulerx) – Java worker SDK, group and credentials.
9. [SchedulerX – JobContext parameters](https://www.alibabacloud.com/help/en/schedulerx/schedulerx-serverless/user-guide/jobcontext-parameters) – IDs, time, attempt, shard context, workflow context; cập nhật 07/08/2026.
10. [SchedulerX – Job management](https://www.alibabacloud.com/help/en/schedulerx/schedulerx-serverless/user-guide/job-management) – tạo task, execution modes, scripts, retries, scheduling và job parameters.
11. [SchedulerX – Cron](https://www.alibabacloud.com/help/en/schedulerx/schedulerx-serverless/user-guide/cron) – Quartz-like syntax, generator, Validate Cron, timezone; cập nhật 26/08/2026.
12. [SchedulerX – Second-delay scheduling](https://www.alibabacloud.com/help/en/schedulerx/schedulerx-serverless/user-guide/second-delay) – delay 1–60 seconds, execution statistics.
13. [SchedulerX – Advanced parameters for job management](https://www.alibabacloud.com/help/en/schedulerx/schedulerx-serverless/user-guide/advanced-parameters-for-job-management) – job/subtask retries, concurrency, failover, scheduling strategies; cập nhật 11/03/2026.
14. [SchedulerX – Job FAQ](https://www.alibabacloud.com/help/en/schedulerx/schedulerx-serverless/support/faq-about-job-management) – `no worker`, job concurrency drop, one-time history, bean/class errors; cập nhật 21/09/2026.
15. [SchedulerX – MapReduce model](https://www.alibabacloud.com/help/en/schedulerx/schedulerx-serverless/user-guide/mapreduce-model) – MapJobProcessor, task/result size, failover idempotency, master memory; cập nhật 26/08/2026.
16. [SchedulerX – Java distributed computing](https://www.alibabacloud.com/help/en/schedulerx/schedulerx-serverless/product-overview/functions-and-features) – Standalone, Broadcast, Map, MapReduce, Sharding và retry.
17. [SchedulerX – Workflows](https://www.alibabacloud.com/help/en/schedulerx/schedulerx-serverless/user-guide/workflow-management) – cross-application DAG, Publish, Run Once, rerun node/downstream, instance graph; cập nhật 21/09/2026.
18. [SchedulerX – Execution records](https://www.alibabacloud.com/help/en/schedulerx/schedulerx-serverless/user-guide/execution-records) – lịch sử Professional và SLS integration.
19. [SchedulerX – Features](https://www.alibabacloud.com/help/en/schedulerx/schedulerx-serverless/product-overview/function) – K8s/XXL-JOB/HTTP/Spring/MapReduce/DataWorks integration.
20. [SchedulerX – Benefits and observability](https://www.alibabacloud.com/help/en/schedulerx/schedulerx-serverless/product-overview/benefits) – alerts, SLS, managed tracing, auditability.
21. [SchedulerX – Billing overview](https://www.alibabacloud.com/help/en/schedulerx/schedulerx-serverless/product-overview/billing-overview-of-schedulerx) – Basic/Professional, hosting/scheduling CUs, second-delay billing, free quotas; cập nhật 26/08/2026.
22. [SchedulerX – Server release notes](https://www.alibabacloud.com/help/en/schedulerx/schedulerx-serverless/product-overview/schedulerx-server-release-notes) – tính năng cron/second-level và thay đổi theo release.
23. [SchedulerX – HTTP jobs](https://www.alibabacloud.com/help/en/schedulerx/schedulerx-serverless/user-guide/http-jobs) – HTTP trigger modes khi không nhúng Java processor.
24. [MSE – Connect to SchedulerX over the Internet](https://www.alibabacloud.com/help/en/mse/getting-started/connect-to-schedulerx-over-the-internet-from-an-on-premises-environment) – worker ngoài cloud và Internet Region.
25. [MSE – FAQ about Spring jobs](https://www.alibabacloud.com/help/en/mse/support/spring-task-issues) – troubleshooting local timers, SchedulerX context và Spring scheduling.

### Tổng kết

SchedulerX bổ sung **quản lý lịch tập trung, lựa chọn worker, xử lý phân tán theo shards/MapReduce, workflow DAG, retries, history, alerts và khả năng quan sát** cho hệ Spring Cloud Alibaba trên ACK/ECS. Chọn **Standalone** cho một logical job, **Broadcast** khi mọi Pod cần chạy, và **Sharding/MapReduce** khi các phần dữ liệu thực sự tách được.

Với mọi tác vụ có side effects, quy tắc quan trọng nhất là **retry/failover có thể lặp lại công việc**: bắt buộc dùng **business idempotency key, conditional database writes, transactional outbox, checkpoint và reconciliation**. Vận hành production chỉ được coi hoàn tất khi **đúng business date, đúng dữ liệu, đủ logs/alerts, có runbook phục hồi và chi phí trong ngân sách** – không chỉ khi Console hiển thị một job màu xanh.
