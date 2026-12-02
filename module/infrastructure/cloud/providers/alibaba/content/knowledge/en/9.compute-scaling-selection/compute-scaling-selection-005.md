# Scale-in an toàn và giải phóng công việc đang xử lý trên Alibaba Cloud

> **Chương:** Co giãn và lựa chọn compute  
> **Mô-đun:** `CLOUD_PROVIDERS_ALIBABA`  
> **Bối cảnh:** Xây dựng và vận hành hệ thống Java/Spring Boot trên Alibaba Cloud với ECS, Auto Scaling, ALB, VPC, RDS, OSS và các nền tảng container/serverless. Bài học tập trung vào **giảm số instance mà không làm hỏng request, mất công việc nền hoặc gây lỗi dữ liệu**, đồng thời giữ chi phí compute phù hợp với nhu cầu thực.

## 1. Vì sao scale-in khó hơn việc tắt máy?

Trong giai đoạn lưu lượng tăng, hệ thống thường **scale-out**: thêm instance để chia tải. Khi lưu lượng giảm, **scale-in**: giảm số instance để tránh trả tiền cho tài nguyên nhàn rỗi.

Một thao tác tắt ECS giữa lúc có request hoặc job đang chạy có thể khiến:

- Client nhận `502`, `503`, `connection reset` hoặc timeout.
- Một giao dịch tạo đơn hàng đã ghi xuống RDS nhưng phản hồi HTTP chưa tới khách hàng, khiến lần retry tiếp theo tạo trùng.
- Worker đã tải object từ OSS, xử lý được 90% nhưng bị tắt; file trung gian không được dọn và kết quả chưa hoàn thành.
- Consumer xác nhận (*acknowledge*) message quá sớm, khiến message bị coi đã xử lý dù nghiệp vụ chưa commit.
- Một WebSocket/SSE stream bị ngắt đột ngột, client không biết cách nối lại.
- Auto Scaling liên tục thêm/bớt instance do metric dao động, làm gián đoạn dịch vụ và tạo chi phí không cần thiết.

Vì vậy, **scale-in an toàn** không đơn thuần là “đợi vài giây trước khi terminate”. Nó là một giao thức phối hợp giữa **hệ thống điều phối compute, load balancer, ứng dụng, hàng đợi, database và hệ thống quan sát**.

**Kết quả học tập:** Sau bài này, người học có thể giải thích vòng đời scale-in của ECS Auto Scaling, thiết kế *connection draining*, dùng graceful shutdown của Spring Boot, dừng nhận job mới, bảo toàn job đang chạy, đặt thời gian chờ có giới hạn, xử lý retry/idempotency và kiểm thử scale-in có chủ đích.

**Giới hạn:** Tên API, trạng thái lifecycle, thời lượng chờ, tính năng connection draining, cơ chế gắn backend và policy terminate phụ thuộc phiên bản/dịch vụ Alibaba Cloud cụ thể. Nội dung trình bày **mô hình kiến trúc và các điểm phải kiểm chứng**; khi cấu hình production cần đối chiếu tài liệu chính thức của Auto Scaling (ESS), ALB/SLB, ECS và nền tảng runtime được chọn.

## 2. Phân loại công việc trước khi quyết định drain

Một instance Spring Boot có thể vừa xử lý HTTP vừa chạy tác vụ nền. Mỗi loại cần cách giải phóng khác nhau.

| Loại công việc | Ví dụ | Rủi ro khi instance biến mất | Cách hoàn tất phù hợp |
| --- | --- | --- | --- |
| HTTP request ngắn | `GET /products`, `POST /orders` | Mất response, client retry và gây trùng side effect | Ngừng nhận request mới; chờ in-flight; idempotency cho lệnh ghi |
| HTTP request dài | Xuất báo cáo, upload lớn | Bị cắt khi timeout drain | Tách thành job bất đồng bộ hoặc có resume/checkpoint |
| Background job | Tạo PDF hóa đơn, resize ảnh OSS | Mất tiến độ, ghi kết quả dở dang | Dừng nhận job; hoàn tất trong giới hạn hoặc trả lại queue |
| Message consumer | RocketMQ/Kafka-compatible/queue phù hợp | Ack sai, mất/nhân đôi xử lý | Pause consumer; ack sau commit; xử lý duplicate |
| Scheduler | Tổng hợp cuối ngày | Nhiều instance cùng chạy hoặc job bị cắt | Lease/leader election hoặc scheduler phân tán |
| WebSocket/SSE | Live notification, dashboard | Kết nối dài bị ngắt | Thông báo reconnect, cursor/resume và giới hạn timeout |
| Transaction với RDS | Trừ tồn kho, tạo invoice | Transaction rollback hoặc commit chưa biết kết quả | Transaction ngắn, khóa/idempotency, retry có kiểm soát |
| File/multipart upload OSS | Tải file lớn lên bucket | Multipart parts còn dở, object không hoàn chỉnh | Resume/abort theo vòng đời; idempotent object key |

Phân loại theo *thời gian xử lý, khả năng retry, tính idempotent và dữ liệu lưu bền vững*. Những tác vụ không có cơ chế khôi phục sau crash không thể được bảo đảm chỉ bằng một lifecycle hook.

### 2.1. Ba mục tiêu kỹ thuật

1. **Không cấp việc mới cho instance sắp rời nhóm:** loại instance khỏi routing/assignment.
2. **Cho việc đang xử lý cơ hội kết thúc:** áp dụng thời gian drain hợp lý, không chờ vô hạn.
3. **Nếu không hoàn thành, có thể làm lại an toàn:** dùng queue bền vững, checkpoint, lease, idempotency và transaction phù hợp.

Mục tiêu thứ ba là thiết yếu vì shutdown có thể không được báo trước: OOM, kernel panic, mất điện phần cứng, lỗi vùng hoặc thu hồi tài nguyên theo điều kiện nền tảng vẫn có thể xảy ra.

## 3. Những thành phần Alibaba Cloud tham gia scale-in

Hãy xem sơ đồ logic cho một backend `order-service`:

```mermaid
flowchart TB
    Client["Client / mobile"] --> ALB["ALB: target health + drain"]
    subgraph ASG["Auto Scaling group / nhóm compute"]
        A["ECS A\nSpring Boot"]
        B["ECS B\nSpring Boot"]
        C["ECS C\nSpring Boot\nsắp scale-in"]
    end
    ALB --> A
    ALB --> B
    ALB --> C
    C -->|Đang xử lý| RDS[("RDS")]
    C -->|Đang xử lý| OSS["OSS"]
    C -->|Consumer| MQ["Message queue"]
    ESS["Auto Scaling decision"] --> HOOK["Lifecycle hook / orchestration"]
    HOOK -->|Ngừng cấp việc| ALB
    HOOK -->|Drain + checkpoint| C
    HOOK -->|Cho phép tiếp tục xóa| ESS
```

**Các lớp trách nhiệm:**

- **Auto Scaling:** quyết định thay đổi capacity và instance nào thuộc nhóm có thể bị scale-in, theo policy và tình trạng nhóm.
- **Lifecycle hook/điều phối vòng đời:** nếu tính năng hỗ trợ và được cấu hình đúng, tạo khoảng chờ để thực hiện tác vụ dọn dẹp trước khi instance bị xóa.
- **ALB/Server Load Balancer:** quản lý backend targets, health check và cơ chế ngừng nhận kết nối mới/connection draining theo sản phẩm.
- **Spring Boot:** dừng nhận request mới, hoàn tất request được quản lý và đóng resource khi nhận tín hiệu dừng.
- **Queue/worker:** ngừng nhận job, ghi trạng thái checkpoint/lease và xử lý ack đúng thời điểm.
- **RDS/OSS:** lưu trạng thái bền vững để instance khác tiếp tục hoặc client retry.
- **CloudMonitor, SLS, ActionTrail:** nguồn metric/log/audit hỗ trợ quan sát và điều tra, tùy khả năng từng sản phẩm.

**Không có một cơ chế đơn lẻ** bảo đảm toàn bộ các lớp hoàn tất công việc. Ví dụ, ALB có thể ngừng điều hướng request HTTP mới tới target nhưng không tự làm cho một consumer RocketMQ ngừng nhận message.

## 4. Scale-out, scale-in và thứ tự an toàn

Scale-out tương đối đơn giản: tạo instance → bootstrap → ứng dụng sẵn sàng → đưa vào pool nhận traffic.

Scale-in nên đi theo thứ tự ngược với các bước bổ sung:

```mermaid
flowchart TD
    Decide["Xác định giảm capacity"] --> Select["Chọn instance rời nhóm"]
    Select --> Wait["Lifecycle wait / điều phối nếu có"]
    Wait --> NoNew["Dừng nhận HTTP/job mới"]
    NoNew --> Dereg["Deregister/drain ở ALB và assignment"]
    Dereg --> Finish{"In-flight hoàn tất\ntrong thời gian cho phép?"}
    Finish -->|Có| Commit["Commit kết quả + ack phù hợp"]
    Finish -->|Không| Recover["Checkpoint / trả lại queue / retry an toàn"]
    Commit --> Close["Đóng resource, shutdown Spring Boot"]
    Recover --> Close
    Close --> Complete["Kết thúc hook / cho phép terminate"]
    Complete --> Terminate["ECS rời nhóm"]
```

Đây là **thứ tự logic mong muốn**, không mặc định hành vi tự động của một phiên bản Auto Scaling. Có sản phẩm/kiểu attachment thực hiện deregistration hoặc lifecycle callback theo thứ tự riêng. Hãy đo và kiểm chứng trên môi trường thực tế, tránh giả định ALB tự chặn request mới ngay khi lifecycle hook bắt đầu.

### 4.1. Không đồng nhất “chọn để scale-in” với “đã hết traffic”

Một instance bị chọn scale-in vẫn có thể có:

- Request HTTP đang chạy trong thread pool.
- Connection HTTP keep-alive hoặc HTTP/2 stream còn hoạt động.
- Worker consumer đã nhận message nhưng chưa ack.
- Scheduled task đang thực thi.
- Transaction database đang mở.
- WebSocket hoặc SSE session dài hàng giờ.

Phải đo **in-flight work** của từng instance; metric CPU thấp hoặc tổng QPS giảm không chứng minh mọi phiên kết thúc.

### 4.2. Scale-in policy khác chính sách ngừng nhận việc

Một nhóm có thể chọn instance để loại theo tuổi máy, vùng sẵn sàng, cấu hình hoặc các chính sách được dịch vụ hỗ trợ. Nhưng chính sách đó chỉ giải quyết **máy nào nên rời nhóm**, không trả lời **máy có thể rời vào lúc nào**.

Nếu một instance đang xử lý job 30 phút, trong khi lifecycle timeout chỉ 2 phút, phải chuyển job sang mô hình checkpoint/lease hoặc giới hạn worker chạy trên nhóm có thể scale-in. Không mở rộng thời gian chờ vô hạn để né yêu cầu thiết kế độ bền.

## 5. Lifecycle hook trong ECS Auto Scaling

Khi được hỗ trợ và cấu hình, **lifecycle hook** có thể đưa instance vào trạng thái chờ trong quá trình scale-in để một bộ điều phối thực hiện các bước như thông báo, kiểm tra task đang chạy và hoàn tất công việc trước khi instance bị terminate.

Một quy trình tham khảo:

1. Auto Scaling phát hiện phải giảm instance theo capacity policy.
2. Hệ thống chọn ECS cần loại khỏi nhóm.
3. Lifecycle hook scale-in tạo trạng thái **waiting** và phát sự kiện/thông báo theo kênh đã cấu hình.
4. Một bộ xử lý đáng tin cậy nhận event, xác định **instance ID, scaling group ID, lifecycle token và deadline** theo dữ liệu event thực tế.
5. Bộ xử lý đánh dấu instance không nhận việc mới, phối hợp ALB/consumer, quan sát số task in-flight.
6. Khi hoàn tất hoặc đạt giới hạn, xử lý checkpoint/requeue và gọi thao tác kết thúc lifecycle phù hợp.
7. Auto Scaling hoàn tất việc loại instance theo cơ chế sản phẩm.

```mermaid
sequenceDiagram
    participant ESS as Auto Scaling
    participant Hook as Lifecycle hook
    participant Ctrl as Drain controller
    participant ALB as ALB
    participant App as ECS Spring Boot
    participant MQ as Queue
    ESS->>Hook: Scale-in instance selected
    Hook->>Ctrl: Notification + lifecycle context
    Ctrl->>ALB: Stop new routing / deregister target
    Ctrl->>App: Begin draining
    App->>MQ: Pause intake; finish/return unfinished work
    Ctrl->>App: Query in-flight/readiness
    App-->>Ctrl: Drained / timeout and checkpoint status
    Ctrl->>ESS: Complete lifecycle action
    ESS->>App: Shutdown / terminate instance
```

Tên API Alibaba Cloud có thể gồm thao tác kiểu **CompleteLifecycleAction** và cơ chế gia hạn chờ/heartbeat nếu hook hỗ trợ. Cần xác minh tên action, tham số token/instance, quyền RAM và giới hạn thời gian từ tài liệu chính thức hiện hành. Không tự giả định rằng mọi lifecycle hook cho phép gia hạn vô hạn hoặc có thể hủy scale-in chỉ bằng cách không gọi complete.

### 5.1. Nếu notification bị mất hoặc bộ điều phối không chạy?

Phải thiết kế cho tình huống xấu:

- Không nhận được sự kiện hoặc nhận **trùng** sự kiện.
- Controller crash sau khi deregister target nhưng trước khi complete hook.
- Controller gửi lệnh drain nhiều lần.
- Instance đã biến mất khi callback đến.
- Lifecycle deadline hết trước khi job hoàn tất.
- Quyền RAM không đủ để thao tác trên ALB/Auto Scaling.

**Bộ điều phối nên idempotent.** Gắn mỗi lần drain với instance/lifecycle token, lưu trạng thái có thời hạn, có retry backoff và cảnh báo; hoàn thành hook theo một chính sách thất bại được phê duyệt. Không để việc xử lý notification lặp lại xóa hoặc ngừng các instance không liên quan.

### 5.2. Instance protection và chọn đúng nhóm

Nếu Auto Scaling hỗ trợ **instance scale-in protection** cho loại instance/nhóm, có thể dùng trong những trường hợp đặc biệt khi máy đang thực hiện công việc chưa thể dừng. Tuy vậy, việc bảo vệ quá nhiều instance có thể khiến nhóm không giảm capacity được hoặc làm mất cân bằng vùng/tăng chi phí.

Không dùng protection như cách chính để lưu trạng thái nghiệp vụ. **Job state phải ở kho bền vững**, không phụ thuộc vào một ECS sống mãi. Bảo vệ instance chỉ là công cụ bổ trợ và phải có quy trình gỡ bảo vệ.

## 6. Draining tại ALB: ngừng traffic mới trước khi tắt ứng dụng

Đối với API HTTP/HTTPS, điểm kiểm soát quan trọng nằm ở **load balancer**. Với ALB, cần xem đúng các tính năng backend target deregistration, connection draining, listener/server group và health check được sản phẩm hỗ trợ.

Quy trình hợp lý:

1. Đặt instance vào trạng thái không sẵn sàng nhận request mới hoặc loại khỏi danh sách backend target theo cơ chế ALB.
2. Chờ thay đổi routing có hiệu lực; không suy rằng lệnh API thành công nghĩa mọi POP/proxy đã ngừng gửi ngay.
3. Cho request đã đến instance hoàn tất trong giới hạn cho phép.
4. Chỉ sau đó phát lệnh dừng process Spring Boot, hoặc phối hợp thời điểm SIGTERM phù hợp với cách ALB xử lý.
5. Xác nhận request error rate không tăng và service còn đủ instance khỏe mạnh.

**Cần phân biệt ba khái niệm:**

| Khái niệm | Ý nghĩa | Điều không bảo đảm |
| --- | --- | --- |
| Health check failing/readiness false | ALB hoặc bộ điều phối có cơ sở không chọn target cho request mới | Không đồng nghĩa mọi request đang xử lý đã xong |
| Target deregistration | Đưa target ra khỏi server group theo cơ chế sản phẩm | Không bảo đảm ngừng mọi kết nối ngay lập tức |
| Connection draining | Cho phép một số kết nối/request cũ kết thúc trong thời gian chờ | Không xử lý message queue, DB transaction hay scheduler ngoài HTTP |

Đừng trông chờ duy nhất vào health check. Health checks thường có **chu kỳ và ngưỡng liên tiếp**, nên chuyển readiness sang false có thể cần một khoảng thời gian mới khiến bộ cân bằng tải ngừng chọn target. Với các sản phẩm ALB/SLB, cơ chế graceful connection release có thể khác nhau; cần thử trên chính cấu hình.

### 6.1. Ví dụ đường đi của một POST tạo đơn

Khách gửi `POST /api/orders` đến ALB, ALB chuyển tới ECS C. ECS C ghi RDS rồi trả HTTP. Ngay lúc đó Auto Scaling muốn loại C.

- Nếu C bị kill trước DB commit, transaction có thể rollback; client retry.
- Nếu commit thành công nhưng socket bị cắt trước response, client **không biết** đơn đã được tạo; retry có thể tạo trùng.
- Nếu ALB ngừng gửi request mới và cho request cũ hoàn tất, xác suất lỗi giảm nhưng không loại trừ crash giữa chừng.

Do đó, ngoài draining cần **idempotency key** hoặc cơ chế nhận diện lệnh trùng và ràng buộc duy nhất ở database cho các thao tác có side effect.

### 6.2. WebSocket, SSE và HTTP streaming

WebSocket/SSE có thể kéo dài vượt quá timeout lifecycle; không thể đợi “mọi kết nối kết thúc tự nhiên”. Cần thiết kế:

- Gửi tín hiệu ứng dụng sắp chuyển hoặc close frame phù hợp.
- Client reconnect qua ALB và giữ được session/authentication.
- Nếu luồng sự kiện cần không mất dữ liệu, dùng cursor/last-event-ID hoặc offset lưu bền vững.
- Có giới hạn tối đa cho connection draining và kế hoạch client backoff.
- Không kỳ vọng session in-memory trên ECS cũ vẫn tồn tại sau scale-in.

Với HTTP/2 multiplexing và long polling, cần kiểm thử behavior cụ thể; “ngừng kết nối mới” chưa chắc làm cho một kết nối hiện hữu không tiếp tục mở stream mới theo đúng kỳ vọng.

## 7. Spring Boot graceful shutdown: cho request đang xử lý hoàn tất

Spring Boot hỗ trợ graceful shutdown trên những embedded web server được hỗ trợ theo phiên bản sử dụng. Cấu hình điển hình:

```properties
# Spring Boot (kiểm tra theo version của dự án)
server.shutdown=graceful
spring.lifecycle.timeout-per-shutdown-phase=45s

# Dùng Actuator nếu triển khai health/readiness probes
management.endpoint.health.probes.enabled=true
management.endpoints.web.exposure.include=health,info
```

Khi process nhận tín hiệu dừng phù hợp (ví dụ SIGTERM và Spring application context được đóng bình thường), graceful shutdown cố gắng ngừng nhận request mới và cho những request đang xử lý hoàn thành trong giới hạn. **Không nên coi graceful shutdown là tính năng tắt bất kỳ job nền nào theo cách an toàn**; worker, scheduler, database và client connections cần được quản lý riêng.

Các lưu ý vận hành:

- `timeout-per-shutdown-phase` là giới hạn cho **mỗi pha lifecycle** tương ứng, không nhất thiết là tổng thời gian dừng toàn process.
- Kubernetes, systemd, ECS Auto Scaling và ALB có timeout **riêng**; giới hạn bên ngoài có thể kill process trước khi Spring hoàn tất.
- SIGKILL, OOM hoặc hard power-off **không** thực hiện graceful shutdown.
- Endpoint readiness phải thực sự được cấu hình trong ALB/health check nếu muốn dùng làm tín hiệu routing.
- Giới hạn server thread pool/connection và timeout request phải tương thích với drain window.

### 7.1. Đặt readiness false sớm hơn khi dừng process

Với Spring Boot Actuator, có thể dùng trạng thái **ApplicationAvailability** để phản ánh hệ thống tạm không nhận traffic. Ví dụ bộ điều phối gọi một *internal drain action* được bảo vệ; ứng dụng chuyển readiness sang `REFUSING_TRAFFIC` trước khi dừng process:

```java
import org.springframework.boot.availability.AvailabilityChangeEvent;
import org.springframework.boot.availability.ReadinessState;
import org.springframework.context.ApplicationContext;
import org.springframework.stereotype.Service;

@Service
public class DrainCoordinator {
    private final ApplicationContext context;

    public DrainCoordinator(ApplicationContext context) {
        this.context = context;
    }

    public void beginDrain() {
        AvailabilityChangeEvent.publish(
                context, ReadinessState.REFUSING_TRAFFIC);
        // Thông báo các worker ngừng nhận job mới tại đây.
    }
}
```

Đây là ví dụ **phần lõi của một thao tác drain**, chưa bao gồm API quản trị hay auth. Nếu có endpoint gọi `beginDrain()`, endpoint đó phải nằm trên mạng riêng, được xác thực và ủy quyền nghiêm ngặt; tuyệt đối không mở công khai để bất kỳ client nào cũng có thể làm backend ngừng nhận traffic.

Điểm quan trọng: trạng thái readiness giúp ALB/health check phát hiện khi **nó thực sự gọi endpoint readiness và hiểu kết quả**. Nó không bắt buộc loại target khỏi ALB ngay lập tức. Bộ điều phối cần chờ propagation/health window hoặc deregistration theo thiết kế, sau đó mới dừng process.

### 7.2. Systemd trên ECS

Với `order-service` chạy qua systemd, có thể cấu hình:

```ini
[Unit]
Description=Spring Boot Order Service
Wants=network-online.target
After=network-online.target

[Service]
Type=simple
User=orderapp
WorkingDirectory=/opt/order-service
ExecStart=/usr/bin/java -jar /opt/order-service/order-service.jar
Restart=on-failure
RestartSec=5
TimeoutStopSec=100
KillSignal=SIGTERM

[Install]
WantedBy=multi-user.target
```

`TimeoutStopSec=100` trong ví dụ cho systemd một khoảng chờ; phải điều chỉnh sau khi đo thời gian dừng thực tế và deadline của Auto Scaling hook. Nếu systemd bắt buộc kill sau timeout, Java không có cơ hội tiếp tục drain. Khi thực hiện scale-in, nếu stop thủ công bằng `systemctl stop`, cần đảm bảo không có trình quản lý khác tự khởi động lại service hoặc tiếp tục thêm target vào ALB.

Không thay `SIGTERM` bằng `SIGKILL` để nhanh hơn; nếu thời gian dừng quá dài, điều tra job không kết thúc và giới hạn resource thay vì vô hiệu graceful shutdown.

### 7.3. Phân biệt readiness và liveness

- **Readiness:** instance có nên nhận **traffic mới** hay không?
- **Liveness:** process còn có thể hoạt động hoặc cần được restart?

Trong drain, readiness nên chuyển false, còn liveness không nhất thiết phải false ngay: nếu liveness bị đánh dấu lỗi, một bộ điều phối có thể restart process và vô tình cắt công việc đang hoàn tất. Cách ALB hay runtime nhận các tín hiệu này phải được cấu hình cụ thể; ALB health check và Kubernetes readiness/liveness là các khái niệm liên quan nhưng không hoàn toàn đồng nhất về cơ chế.

## 8. Theo dõi công việc in-flight trong Java

Để biết khi nào có thể đóng instance, cần đo những request/job còn đang chạy. Với worker tự quản, có thể dùng một **admission gate**:

```java
import java.util.concurrent.atomic.AtomicBoolean;
import java.util.concurrent.atomic.AtomicInteger;

public final class WorkGate {
    private final AtomicBoolean accepting = new AtomicBoolean(true);
    private final AtomicInteger inFlight = new AtomicInteger();

    public boolean tryBegin() {
        if (!accepting.get()) {
            return false;
        }

        inFlight.incrementAndGet();

        // Kiểm tra lại để xử lý race với tín hiệu bắt đầu drain.
        if (!accepting.get()) {
            inFlight.decrementAndGet();
            return false;
        }

        return true;
    }

    public void finish() {
        inFlight.decrementAndGet();
    }

    public void beginDrain() {
        accepting.set(false);
    }

    public int inFlight() {
        return inFlight.get();
    }

    public boolean isDrained() {
        return !accepting.get() && inFlight.get() == 0;
    }
}
```

**Giải thích điểm race:** nếu drain xảy ra sau lần kiểm tra đầu tiên nhưng trước khi tăng counter, lần kiểm tra thứ hai ngăn một job mới lọt qua sau khi drain được kích hoạt. Nếu job đã được chấp nhận và counter đã tăng trước khi drain, drain controller phải chờ job đó hoàn tất.

Mọi code gọi `tryBegin()` thành công phải gọi `finish()` trong khối `finally` để không rò rỉ counter. Cần có kiểm thử race condition và tránh decrement khi job chưa được nhận.

**Giới hạn:** đây là mô hình cho *worker đồng bộ do ứng dụng tự quản*, không tự đo toàn bộ HTTP request, WebSocket, reactive stream hoặc công việc nằm trong thư viện khác. Với WebFlux/SSE, phải đếm theo vòng đời subscription/stream; với request HTTP servlet bất đồng bộ, `finally` của filter có thể chạy trước khi request hoàn tất. Dùng metric/observer theo đúng lifecycle của framework thay vì áp một counter đơn giản cho mọi loại traffic.

### 8.1. Một bộ xử lý message mẫu

```java
public void handle(Message message) {
    if (!workGate.tryBegin()) {
        // Consumer nên dừng cấp việc hoặc dùng cơ chế retry/requeue
        // của message broker; không ack message chưa xử lý.
        return;
    }

    try {
        businessService.processIdempotently(message);
        acknowledger.ack(message);
    } finally {
        workGate.finish();
    }
}
```

Đoạn trên là **pseudocode gần Java**: `Message`, `businessService` và `acknowledger` là abstraction của hệ thống cụ thể. Trong triển khai thật, nếu consumer đã nhận message nhưng `tryBegin()` trả false, phải dùng cơ chế **negative ack/requeue/retry hoặc không claim message** mà broker hỗ trợ; chỉ `return` không chắc sẽ làm message xuất hiện lại. Nếu broker auto-ack khi callback return, cần tắt auto-ack hoặc dùng API consumer đúng.

Thứ tự thành công mong muốn: **xử lý nghiệp vụ bền vững → commit → ack**, không phải ack trước rồi hy vọng code xử lý sau. Nếu ack lỗi sau commit, message có thể được chuyển lại: vì vậy `processIdempotently` cần xử lý trùng.

## 9. Dừng consumer và job nền đúng cách

### 9.1. Queue consumer với RocketMQ hoặc broker tương đương

Trong hệ thống dùng Alibaba Cloud Message Queue for Apache RocketMQ (hoặc broker khác theo kiến trúc), một worker có thể nhận thông điệp để xử lý hóa đơn/ảnh. Khi scale-in:

1. Đánh dấu worker **draining**.
2. Dừng hoặc pause việc nhận **message mới** bằng API/framework consumer phù hợp.
3. Giữ lại những message đã nhận nhưng chưa hoàn thành.
4. Cho job hoàn tất nếu đủ thời gian và commit bền vững.
5. Chỉ ack theo ngữ nghĩa của broker **sau khi hoàn thành thành công**.
6. Job không thể hoàn tất phải được retry/requeue theo cơ chế broker, có thể cần hết hạn visibility/lease hoặc consumer rebalance.
7. Dừng client, thread pools và connections sau khi chắc chắn không tạo thêm việc.

Cách ack, offset commit, message invisibility, retry delay, max delivery, consumer group rebalance, FIFO/order và transaction semantics **khác nhau theo loại broker, phiên bản SDK và chế độ consumer**. Không sao chép một lệnh “nack” tổng quát vào mọi MQ client. Trước khi triển khai cần đọc đúng tài liệu RocketMQ/SDK hoặc Kafka-compatible stack đang dùng.

### 9.2. At-least-once và idempotency

Với message processing, **at-least-once delivery** là ngữ nghĩa thường gặp: một message có thể đến lại sau timeout, instance chết hoặc ack không thành công.

Ví dụ tạo invoice:

- `messageId` hoặc `invoiceCommandId` có giá trị ổn định qua các lần retry.
- Bảng RDS có unique constraint trên `invoice_command_id`.
- Trong transaction, xử lý chỉ khi command chưa hoàn tất; lưu trạng thái/kết quả liên quan.
- Nếu message được phát lại, worker đọc trạng thái cũ và tránh tạo object/đơn hàng trùng.
- Ack sau khi transaction và side effects đã được xử lý theo chiến lược nhất quán.

Không kết luận đã có **exactly-once end-to-end** chỉ vì broker hỗ trợ một số tính năng transaction. Hệ thống có RDS, OSS và API ngoài cần thiết kế duplicate handling tại ranh giới side effect.

### 9.3. Job dài và checkpoint

Giả sử một job xử lý 30.000 ảnh mất 40 phút, trong khi drain window chỉ vài phút. Không đợi toàn bộ job hoàn thành trên ECS sắp terminate. Thay vào đó:

- Chia thành batch nhỏ, mỗi batch có job ID cố định.
- Lưu checkpoint/offset trong RDS hoặc kho bền vững.
- Dùng lease có hạn và cơ chế nhận quyền sở hữu job để instance khác tiếp tục.
- Ghi kết quả từng batch theo thao tác có thể retry an toàn.
- Khi drain: dừng nhận batch mới, hoàn tất batch hiện tại hoặc checkpoint, rồi giải phóng lease/để lease hết hạn theo thiết kế.
- Khi instance mới tiếp quản: đọc checkpoint, kiểm tra version và tiếp tục.

**Không dùng file local trên disk hệ điều hành ECS làm nguồn duy nhất của checkpoint**. Nếu instance bị xóa, disk có thể mất hoặc không còn được tái sử dụng bởi worker khác.

## 10. Lease, fencing và tránh hai worker cùng ghi

Một job bền vững có thể lưu:

| Trường | Ý nghĩa |
| --- | --- |
| `job_id` | Khóa định danh công việc |
| `state` | `PENDING`, `RUNNING`, `DONE`, `FAILED`, ... |
| `owner_id` | Instance/worker đang giữ job |
| `lease_until` | Thời điểm hết quyền xử lý tạm |
| `attempt` | Số lần thử |
| `checkpoint` | Vị trí hoàn tất gần nhất |
| `lease_token` hoặc version | Mã thế hệ ownership để tránh ghi kết quả stale |

Quy trình nhận job phải **atomic**. Ví dụ SQL minh họa, cần điều chỉnh theo schema và engine RDS MySQL thực tế:

```sql
-- Các giá trị :... là bind parameters của ứng dụng.
UPDATE jobs
SET owner_id = :worker_id,
    lease_token = :new_token,
    lease_until = :deadline,
    state = 'RUNNING',
    attempt = attempt + 1
WHERE job_id = :job_id
  AND (
    state = 'PENDING'
    OR (state = 'RUNNING' AND lease_until < :now)
  );
```

Ứng dụng kiểm tra số row update: nếu bằng 0, worker không sở hữu job và không được chạy tác vụ. Khi hoàn tất, phải kiểm tra lại token:

```sql
UPDATE jobs
SET state = 'DONE',
    checkpoint = :final_checkpoint
WHERE job_id = :job_id
  AND owner_id = :worker_id
  AND lease_token = :lease_token
  AND state = 'RUNNING';
```

Nếu kết quả update bằng 0, worker đã mất ownership hoặc job đổi state; **không được tự cho rằng commit hợp lệ**. Với side effect ở hệ thống khác (OSS hoặc API thanh toán), vẫn cần idempotency/fencing ở nơi thực hiện effect. Mã SQL là khung khái niệm; sử dụng transaction, isolation level và clock nhất quán phù hợp để tránh race trong production.

### 10.1. Lease hết hạn không đồng nghĩa worker cũ đã dừng

Khi ECS bị network partition hoặc GC pause lâu, lease có thể hết hạn và worker mới nhận job. Worker cũ có thể **tỉnh lại và tiếp tục ghi**, khiến hai worker cùng làm việc.

Giải pháp gồm fencing token tăng theo mỗi lần nhận job, kiểm tra token tại thời điểm ghi kết quả, timeout và ngừng làm việc khi không thể gia hạn lease. Với service bên ngoài không hiểu fencing token, cần thiết kế unique key/conditional write/transactional outbox để giảm duplicate side effects.

## 11. Đảm bảo ranh giới giao dịch giữa RDS, OSS và queue

Scale-in làm nổi bật các khoảng trống giữa những hệ thống không có chung transaction.

### 11.1. Tình huống commit RDS nhưng chưa ack MQ

```mermaid
sequenceDiagram
    participant MQ as Message broker
    participant A as Worker ECS A
    participant DB as RDS
    participant B as Worker ECS B
    MQ->>A: Delivery message M
    A->>DB: Begin transaction + update
    DB-->>A: Commit OK
    Note over A: Scale-in / crash trước ack
    MQ->>B: Redeliver M
    B->>DB: Thử thực hiện cùng business key
    DB-->>B: Phát hiện đã xử lý (idempotency)
    B->>MQ: Ack M
```

Không thể bảo đảm “commit và ack luôn cùng một atomic transaction” chỉ bằng Java `try/finally` khi RDS và MQ tách biệt. Thay vào đó, chấp nhận redelivery và **xử lý trùng an toàn**.

### 11.2. Tình huống upload OSS rồi chưa ghi kết quả RDS

Giả sử worker đã upload `invoices/123.pdf` lên OSS, nhưng bị terminate trước khi lưu trạng thái thành công vào RDS. Lần xử lý lại cần:

- Object key dựa trên business ID/version ổn định, tránh tạo hàng loạt file trùng mỗi retry.
- Kiểm tra object tồn tại/metadata/checksum và tính toàn vẹn.
- Có logic overwrite có điều kiện hoặc object versioning theo yêu cầu hệ thống.
- Lưu trạng thái kết quả bằng transaction; dọn object không còn được tham chiếu theo quy trình.
- Với multipart upload dở dang, có cleanup/lifecycle rule phù hợp để không tích lũy chi phí lưu trữ các part chưa hoàn tất.

Đừng coi việc OSS trả thành công là dấu hiệu job toàn hệ thống đã hoàn tất nếu RDS chưa ghi nhận.

### 11.3. Transactional outbox

Khi cần phát sự kiện sau khi thay đổi trạng thái đơn hàng, pattern **transactional outbox** giúp ghi bản ghi nghiệp vụ và outbox event trong **cùng transaction RDS**. Một publisher độc lập gửi event từ outbox tới MQ và đánh dấu đã publish theo cơ chế retry.

Cách này giảm tình trạng “đã commit order nhưng app chết trước khi publish event”. Publisher vẫn có thể gửi trùng; consumer phải idempotent. Khi scale-in publisher, phải dừng lấy batch mới và hoàn tất hoặc trả lại batch chưa xong theo lease.

## 12. Thiết kế thời gian chờ: mọi timeout phải ăn khớp

Một cơ chế drain có nhiều deadline:

- **T_hook:** thời gian còn lại trước khi lifecycle hook bị timeout/Auto Scaling tiếp tục.
- **T_routing:** thời gian ALB ngừng chọn instance và propagation theo sản phẩm.
- **T_request:** thời gian chờ request in-flight kết thúc.
- **T_worker:** thời gian dừng nhận message, checkpoint hoặc hoàn tất job.
- **T_shutdown:** thời gian Spring Boot, systemd, JVM và tài nguyên đóng lại.
- **T_margin:** phần dự phòng cho metric, API call chậm, GC pause, retry.

Một điều kiện thiết kế bảo thủ:

```text
T_routing + max(T_request, T_worker) + T_shutdown + T_margin
    < T_hook_available
```

Công thức giả định HTTP và worker có thể drain **song song** sau khi đã ngừng nhận việc. Nếu thực hiện tuần tự, phải cộng các khoảng tương ứng thay vì lấy `max`. Nếu hook có giới hạn không đủ, **đừng cố tăng timeout vô hạn**: thay đổi kiến trúc job thành checkpointable hoặc tách worker ra nhóm compute chuyên biệt.

### 12.1. Ví dụ ngân sách thời gian

Giả sử môi trường lab **đã kiểm chứng** cho phép một cửa sổ chờ 180 giây. Nhóm dự định:

| Pha | Ngân sách minh họa |
| --- | ---: |
| Phát hiện event, chuyển readiness và deregister | 20 giây |
| Chờ request và job ngắn | 90 giây |
| Đóng ứng dụng/systemd | 40 giây |
| Dự phòng API/metric/jitter | 30 giây |
| **Tổng** | **180 giây** |

Đây là **con số minh họa để thiết kế**, không phải giá trị mặc định hay giới hạn được cam kết của Alibaba Cloud. Nếu hook thực tế chỉ có 120 giây và không thể gia hạn tương ứng, kế hoạch 180 giây **không hợp lệ**. Thời gian nên đo ở p95/p99 và cộng dự phòng, không dựa vào thời gian trung bình của máy phát triển.

### 12.2. Không chờ vô hạn

Tình huống job treo do một API bên ngoài không trả lời:

- Nếu drain chờ `inFlight == 0` mãi, Auto Scaling có thể kẹt hoặc timeout.
- Nếu force kill ngay, việc dở dang có thể mất hoặc được redeliver và xử lý trùng.
- Giải pháp là đặt **deadline**, timeout cho network/DB, cancellation/cooperative stop, checkpoint và retry có kiểm soát.

### 12.3. Đồng hồ và deadline

Dùng deadline từ hệ thống điều phối/nguồn tin cậy, tính thời gian còn lại. Với timeout nội bộ, dùng clock phù hợp và tránh dựa hoàn toàn vào thời gian wall clock có thể thay đổi do đồng bộ NTP. Nếu lease lưu trên database, dùng một nguồn thời gian nhất quán theo thiết kế thay vì so sánh giờ của nhiều máy lệch nhau.

## 13. Quy trình drain coordinator có thể review

Dưới đây là **pseudocode kiến trúc**, không phải API cụ thể của Alibaba Cloud:

```text
onScaleInEvent(event):
    validate event origin, instance_id, scaling_group_id, lifecycle_token
    if already completed(event.token):
        return

    persist state = DRAIN_REQUESTED, deadline

    stopNewRouting(instance_id)       # ALB/server group nếu chưa tự xử lý
    markAppNotReady(instance_id)      # internal authenticated drain signal
    pauseConsumers(instance_id)       # không lấy task mới

    wait until routing stopped or safe timeout
    while time_left > shutdown_reserve:
        if http_inflight == 0 and jobs_inflight == 0:
            break
        renewLifecycleWaitIfSupported()
        poll metrics/state with bounded retry

    checkpointOrReleaseUnfinishedJobs()
    stopAppGracefully(instance_id)
    verify drain result and log any incomplete jobs

    completeLifecycleAction(event.token)  # dùng API/role đúng sản phẩm
    persist state = COMPLETED
```

**Cảnh báo quan trọng:** pseudocode ở trên phải điều chỉnh theo thứ tự lifecycle thực tế. Chẳng hạn một nhóm Auto Scaling có thể tự quản lý backend ALB; bộ điều phối không được vừa tự deregister vừa thực hiện thao tác không tương thích với dịch vụ. Trạng thái `COMPLETED` cục bộ không đồng nghĩa ECS bị xóa thành công; tiếp tục theo dõi lifecycle event/instance state.

### 13.1. Bảo vệ endpoint điều phối

Nếu có API `POST /internal/drain`:

- Chỉ cho phép từ mạng quản trị và principal được xác thực/ủy quyền.
- Gắn instance ID hoặc token phiên làm khóa idempotency; không cho client tự drain instance tùy ý.
- Không truyền private key/AccessKey qua query string hoặc log.
- Dùng IAM/RAM role tối thiểu cho thao tác Auto Scaling/ALB; phân quyền đọc metric riêng nếu phù hợp.
- Có audit log về ai ra lệnh, thời điểm, trạng thái và nguyên nhân drain.
- Có timeout, request tracing và cảnh báo nếu endpoint không phản hồi.

Nếu ứng dụng chỉ tin một HTTP header như `X-Internal-Request: true` mà không kiểm tra nguồn/identity, endpoint có thể bị giả mạo.

## 14. Scale-in ứng dụng HTTP khác scale-in worker

### 14.1. Nhóm API stateless

Thiết kế thuận lợi cho scale-in:

- Nhiều ECS/SAE instances sau ALB.
- Session/token state nằm ở nơi dùng chung hoặc stateless token có chiến lược thu hồi.
- Request ngắn, backend hỗ trợ graceful stop.
- Database connection pool đóng khi dừng.
- Request mutation có idempotency key.
- ALB health/readiness và connection draining được kiểm chứng.

Tránh lưu session hoặc file upload dở trên disk local của một instance mà client không thể tiếp tục trên instance khác.

### 14.2. Nhóm worker queue

Thiết kế thuận lợi:

- Queue broker giữ message bền vững.
- Consumer ngừng nhận job mới khi draining.
- Job được chia nhỏ, checkpoint trong RDS/OSS.
- Ack/offset commit sau nghiệp vụ bền vững.
- Message redelivery được xử lý idempotent.
- Lease/visibility timeout được kiểm soát, không giữ job vô hạn.
- Scale policy dựa vào backlog, tuổi message và thời gian xử lý, không chỉ CPU.

Không nhất thiết dùng một Auto Scaling group cho cả API và worker. Nếu API cần scale theo request rate còn worker cần scale theo queue depth, hai nhóm sẽ có tín hiệu capacity và thời gian drain khác nhau.

### 14.3. Nhóm xử lý task dài

Nếu một job luôn kéo dài hơn lifecycle window:

- Thiết kế job **checkpointable** hoặc tách batch.
- Chuyển sang kiến trúc worker có task lease và storage bền vững.
- Xem xét nền tảng compute/batch có cơ chế phân phối task, lifecycle và retry phù hợp; không tự khẳng định tính năng ngoài tài liệu.
- Có thể dùng instance protection có kiểm soát cho job đặc biệt, nhưng không coi đây là nền tảng lưu trữ trạng thái.

## 15. Compute khác nhau, điều kiện scale-in khác nhau

Mô-đun Alibaba Cloud có nhiều lựa chọn compute. Nguyên tắc **ngừng cấp việc mới, hoàn tất hoặc chuyển lại việc cũ, rồi giải phóng tài nguyên** áp dụng rộng rãi, nhưng tín hiệu và thời gian khác nhau.

| Nền tảng | Thành phần điều phối | Cần kiểm tra khi scale-in |
| --- | --- | --- |
| **ECS + Auto Scaling (ESS)** | Scaling group, lifecycle hook/instance management | Hook scale-in, ALB backend, systemd/SIGTERM, thời hạn |
| **SAE (Serverless App Engine)** | Nền tảng quản lý instance ứng dụng | Cơ chế rolling update, stop grace, traffic routing và readiness được hỗ trợ |
| **ACK (Kubernetes)** | Deployment/HPA/Cluster Autoscaler hoặc bộ điều phối liên quan | Pod readiness, `terminationGracePeriodSeconds`, `preStop`, PodDisruptionBudget và node drain |
| **Function Compute (FC)** | Nền tảng invocation/serverless | Request duration, timeout, retry và event delivery; không giả định có hook giống ECS |
| **Container/worker chuyên biệt** | Queue/controller của ứng dụng | Retry, checkpoint, lease và trạng thái bền vững |
| **ECS Spot/Preemptible** khi được sử dụng | Cơ chế thu hồi tài nguyên theo chính sách | Thông báo/notice nếu hỗ trợ, deadline ngắn, chịu được thu hồi đột ngột |

### 15.1. Ví dụ ACK với Kubernetes

Một Pod chạy Spring Boot có thể sử dụng readiness probe và grace period:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: order-service
spec:
  replicas: 3
  selector:
    matchLabels:
      app: order-service
  template:
    metadata:
      labels:
        app: order-service
    spec:
      terminationGracePeriodSeconds: 90
      containers:
        - name: app
          image: registry.example.com/order-service:1.0.0
          ports:
            - containerPort: 8080
          readinessProbe:
            httpGet:
              path: /actuator/health/readiness
              port: 8080
            periodSeconds: 5
          lifecycle:
            preStop:
              exec:
                command: ["/bin/sh", "-c", "sleep 10"]
```

Manifest chỉ minh họa. `preStop: sleep 10` có thể tạo một khoảng đệm cho cập nhật routing nhưng **không thay cho stop intake/checkpoint**, và thời gian preStop được tính vào grace period của Pod. Chỉ dùng khi đã đo endpoint propagation và có mục đích rõ; nếu job dài, cần worker-level drain. Kubernetes node scale-in còn phụ thuộc PDB, eviction và hành vi của Cluster Autoscaler; không coi YAML này tự bảo đảm mọi Pod được di chuyển không mất request.

### 15.2. Function Compute và serverless

Với Function Compute, instance lifecycle và timeout invocation do nền tảng quản lý theo mô hình dịch vụ. Tập trung thiết kế handler **idempotent**, việc ghi RDS/OSS bền vững và xử lý retry/event delivery. Không mang nguyên mã gọi `CompleteLifecycleAction` của ECS sang FC. Nếu công việc vượt giới hạn invocation, chia task hoặc dùng hàng đợi/workflow theo khả năng được dịch vụ hỗ trợ.

## 16. Scale-in policy, cooldown và chống dao động capacity

Scale-in an toàn không chỉ phụ thuộc shutdown; phải **quyết định giảm capacity đúng lúc**.

Các yếu tố:

- **Minimum capacity:** giữ đủ số instance phục vụ lưu lượng và yêu cầu HA.
- **Scale-in threshold/window:** chỉ giảm khi metric thật sự thấp trong khoảng đủ dài.
- **Cooldown/stabilization:** tránh liên tục scale-out/scale-in do QPS/CPU dao động.
- **Backlog và độ tuổi job:** nhóm worker có thể CPU thấp trong khi queue chứa task lâu; không nên scale-in chỉ nhìn CPU.
- **Scheduled workload:** tránh xóa worker trước giờ batch job được lên lịch.
- **Số instance bị giảm mỗi lần:** giảm dần để quan sát error rate và latency, không đột ngột giảm nhiều target.
- **Zone distribution:** tránh scale-in làm mất redundancy hoặc tập trung vào một Zone.
- **Instance protection và warm-up:** cấu hình bảo vệ/hạn chế theo tính năng và tác động chi phí.

### 16.1. Tình huống lựa chọn metric

Giả sử ba instance API mỗi instance dùng CPU 10%, nhưng **worker** trên cùng máy vẫn có 200 job và mỗi job mất hai phút. Nếu scaling policy chỉ nhìn CPU, hệ thống có thể scale-in sai thời điểm. Cần tách metric theo service hoặc điều phối workload theo **queue backlog + age of oldest message + in-flight jobs**.

Với tác vụ định kỳ, dùng desired capacity/schedule theo nhu cầu đã biết, nhưng vẫn phải drain đúng cách khi giảm. Không đặt min capacity bằng 0 nếu toàn bộ luồng nghiệp vụ bắt buộc có consumer luôn chạy mà không có cơ chế kích hoạt lại phù hợp.

## 17. Metric, log và cảnh báo cần quan sát

Một giải pháp drain cần bằng chứng ở ba cấp.

### 17.1. Cấp hạ tầng và routing

- Số ECS instances theo trạng thái của scaling group.
- Số backend targets khỏe mạnh trong ALB/server group.
- Số request/rate lỗi `502`, `503`, `504` và connection reset.
- Độ trễ p95/p99 khi scale-in.
- Thời lượng lifecycle hook; số hook timeout/thất bại.
- Sự kiện detach/deregister/terminate và thời điểm xảy ra.
- CPU/RAM/network của các instance còn lại sau khi giảm.

### 17.2. Cấp ứng dụng Java

- `http_server_requests_active` hoặc metric tương đương của HTTP stack đang dùng.
- `jobs_inflight`, `consumer_paused`, `drain_state` và `drain_duration_seconds`.
- HikariCP active/idle/pending connections và thời gian đóng pool.
- JVM heap, GC pause, thread pool active, graceful shutdown duration.
- Số request lỗi hoặc transaction thất bại gần thời điểm SIGTERM.
- Số lần không hoàn thành việc do drain deadline.

Tên metric phụ thuộc Spring Boot/Micrometer, Actuator, broker SDK và cách instrument. Không giả định metric bất kỳ tồn tại mặc định mà chưa bật instrumentation và được ghi nhận.

### 17.3. Cấp độ tin cậy nghiệp vụ

- Số order tạo trùng hoặc idempotency conflict.
- Queue redelivery/retry/dead-letter count.
- Tuổi message lâu nhất và backlog.
- Jobs bị lease expire hoặc được reassigned.
- Object OSS dang dở/multipart uploads chưa hoàn tất.
- Số invoice thiếu liên kết RDS/OSS.
- SLO latency, availability và tỷ lệ thực hiện nghiệp vụ thành công.

**Lưu ý:** queue redelivery tăng nhẹ trong một lần scale-in có thể là hiện tượng dự kiến nếu có job phải trả lại, nhưng **mất dữ liệu hoặc duplicate side effect** là dấu hiệu cần điều tra.

### 17.4. Nguồn quan sát trong Alibaba Cloud

Có thể kết hợp **CloudMonitor**, **Simple Log Service (SLS)**, log của ALB/Auto Scaling và **ActionTrail** theo khả năng dịch vụ để ghi nhận metric, request trace và thao tác quản trị. Mỗi event drain nên có `instance_id`, `scaling_group_id`, `trace_id` hoặc `lifecycle_token` đã được xử lý an toàn, `deadline`, số in-flight trước/sau và kết quả checkpoint/ack.

Không log bearer token, credential, nội dung order nhạy cảm hoặc toàn bộ payload message chỉ để debug shutdown.

## 18. Lab thực hành: scale-in một ECS chạy Spring Boot

**Mục tiêu:** có thể chứng minh **request đã bắt đầu được hoàn tất**, **request mới không bị chuyển sang instance đang drain**, và **job không hoàn tất sẽ được retry an toàn**. Sử dụng VPC, ECS, ALB và Auto Scaling trên một môi trường lab được phê duyệt; đặt ngân sách/cảnh báo chi phí vì các tài nguyên có thể phát sinh phí.

### 18.1. Môi trường

- Một scaling group có ít nhất hai instance chạy Spring Boot theo cấu hình khả dụng của lab.
- ALB/server group có health check trỏ vào readiness/health endpoint.
- Endpoint `GET /demo/slow?seconds=20` trả kết quả sau khoảng 20 giây, không có side effect.
- Endpoint `POST /demo/orders` có idempotency key và ghi một record vào RDS lab (hoặc database thử nghiệm bền vững).
- Worker xử lý message giả, có thể báo `jobs_inflight` và cố ý chạy trong 60 giây.
- Lifecycle hook hoặc trình điều phối drain được cấu hình đúng sản phẩm/Region.
- Log/metric phân biệt instance ID của từng response.

**Không thực hiện scale-in có chủ đích trên hệ thống production**, không sử dụng dữ liệu/credential khách hàng thật. Nếu môi trường không hỗ trợ lifecycle hook hay ALB drain theo cấu hình, ghi nhận giới hạn và kiểm tra một phương án thay thế thay vì giả lập đã có tính năng.

### 18.2. Các bước thử HTTP drain

1. Bật graceful shutdown trong Spring Boot và readiness endpoint.
2. Ghi lại số target ALB healthy, current instances và các timeout liên quan.
3. Gọi nhiều request `GET /demo/slow`, cố định log theo instance nhận request.
4. Kích hoạt giảm một instance theo cách được quản trị viên cho phép, hoặc mô phỏng event của lifecycle controller trong lab.
5. Khi instance được chọn, quan sát nó chuyển readiness/drain và việc ALB ngừng cấp request mới.
6. Đo số request in-flight hoàn thành và số request lỗi/reset.
7. Kiểm tra instance còn lại tiếp tục trả lời bình thường.
8. Đối chiếu thời điểm deregister, SIGTERM, cloud-init/systemd log (nếu liên quan) và ECS termination.
9. Tăng tải lại và xác minh scale-out phục hồi mà không mất readiness/ALB health.
10. Ghi lại timeline để điều chỉnh drain window/timeout.

Một request “hoàn tất” phải được **client nhận response thành công**, không chỉ thấy log trên server rằng database đã commit.

### 18.3. Thử job dài

1. Gửi một message có `job_id` cố định và thời gian xử lý dự kiến dài hơn drain window.
2. Bắt đầu scale-in instance đang xử lý.
3. Xác nhận consumer ngừng nhận message mới.
4. Ghi checkpoint/lease nếu không đủ thời gian hoàn tất; không ack message chưa xong.
5. Cho instance còn lại xử lý lại từ checkpoint/lease.
6. Kiểm tra kết quả cuối **chỉ có một tác động nghiệp vụ** theo idempotency key.
7. Xem retry/dead-letter, trạng thái queue và lịch sử RDS/OSS.

### 18.4. Ma trận nghiệm thu

| Kiểm thử | Kỳ vọng |
| --- | --- |
| HTTP GET chậm đã vào instance trước drain | Hoàn tất nếu nằm trong window/khả năng dịch vụ |
| HTTP request mới sau khi routing đã ngừng | Không được giao tới instance draining |
| POST commit rồi mất response | Client retry không tạo duplicate order |
| Worker đang xử lý message | Dừng nhận mới, hoàn tất hoặc checkpoint/requeue |
| Message được redeliver | Idempotent, không tạo trùng tác động |
| Scheduler trên instance bị loại | Không tạo job trùng và có cơ chế nhận lại job |
| Đến deadline lifecycle | Có chính sách fallback rõ, không treo vô hạn |
| Controller nhận notification trùng | Xử lý idempotent |
| Controller mất kết nối | Không làm mất job nhờ lease/queue bền vững |
| SIGTERM bình thường | Spring Boot thực hiện graceful shutdown trong thời gian |
| SIGKILL/crash/OOM | Công việc recover được dù không có graceful stop |
| ALB còn đủ target | Availability vẫn đạt SLO với capacity sau scale-in |
| Quan sát và chi phí | Có timeline, metric, error count, thời gian và resource cleanup |

### 18.5. Thử lỗi có kiểm soát

Chỉ làm trong lab:

- Rút ngắn drain window dưới thời gian request để quan sát client timeout/reset.
- Cho queue consumer auto-ack trước xử lý, phân tích vì sao job bị mất khi crash.
- Tắt idempotency trong môi trường dữ liệu giả và mô phỏng POST retry để thấy duplicate.
- Cho controller nhận cùng lifecycle event hai lần và xác minh không drain nhầm instance.
- Simulate network partition hoặc kill worker, kiểm tra lease expiry và worker mới nhận job.
- Tạm không gửi complete hook trong lab, theo dõi timeout/default action thực tế và ghi quy tắc sản phẩm.

Mỗi thử nghiệm phải có rollback và cleanup. Không thực hiện thao tác phá dữ liệu thật để chứng minh khả năng phục hồi.

## 19. Playbook production trước khi bật scale-in

**Trước khi kích hoạt chính sách giảm capacity:**

- [ ] Ứng dụng đã phân loại các loại request/job dài/ngắn và quy tắc retry.
- [ ] ALB có health check, target deregistration và drain behavior được kiểm chứng.
- [ ] Spring Boot đã bật graceful shutdown phù hợp và có readiness tách khỏi liveness.
- [ ] HTTP mutation có idempotency key hoặc biện pháp tránh duplicate tương đương.
- [ ] Worker có cơ chế pause intake và metric in-flight chính xác.
- [ ] Message ack/offset commit xảy ra sau xử lý bền vững; auto-ack đã được xem xét.
- [ ] Long jobs có checkpoint/lease/fencing hoặc cơ chế recover được thử nghiệm.
- [ ] Transaction RDS và side effect OSS/API ngoài có chiến lược retry nhất quán.
- [ ] Hook deadline, ALB drain, Spring timeout và systemd/container grace phù hợp nhau.
- [ ] Controller dùng quyền RAM tối thiểu, event/authentication và idempotency.
- [ ] Có min capacity, cooldown/stabilization và giới hạn số instance loại mỗi lần.
- [ ] Đã thử normal scale-in **và** hard failure (SIGKILL/crash) trên staging.
- [ ] Có dashboard/cảnh báo cho 5xx, queue backlog, drain timeout, duplicate effect, costs.
- [ ] Có runbook và người trực xử lý nếu scale-in thất bại hoặc gây tăng error rate.

**Khi thực hiện một scale-in quan trọng:** theo dõi kết quả từng instance; nếu error rate/latency/queue age tăng vượt ngưỡng, tạm ngừng scale-in, khôi phục capacity theo quy trình và tìm nguyên nhân. Tránh tăng/giảm liên tục theo phản xạ khi hệ thống đang drain.

## 20. Câu hỏi kiểm tra và bài tập thiết kế

1. Tại sao instance có CPU thấp vẫn có thể **không an toàn** để scale-in?
2. Scale-in policy, lifecycle hook, ALB deregistration và graceful shutdown giải quyết những nhiệm vụ khác nhau như thế nào?
3. Vì sao readiness false không có nghĩa mọi request HTTP in-flight đã hoàn tất?
4. Có nên dùng health/liveness failure làm tín hiệu drain? Tác động của auto-restart là gì?
5. Vì sao `server.shutdown=graceful` không bảo đảm một RocketMQ consumer đã ack đúng?
6. Nếu message commit thành công ở RDS nhưng worker chết trước ack, điều gì có thể xảy ra?
7. Idempotency key và unique constraint ngăn duplicate effect ở đâu? Điều gì vẫn cần xử lý tại OSS?
8. Khi lease hết hạn, worker cũ có thể ghi kết quả nữa không? Fencing token giải quyết vấn đề gì?
9. Tại sao job 40 phút không nên dựa vào lifecycle hook chờ 2 phút?
10. Cách thiết kế `terminationGracePeriodSeconds`, `preStop`, graceful shutdown và load balancer routing trong ACK phải tránh xung đột gì?
11. Nếu người dùng dùng WebSocket kéo dài vài giờ, nên làm gì thay vì chờ tất cả socket đóng tự nhiên?
12. Những metric nào chứng minh scale-in vừa tiết kiệm compute vừa không ảnh hưởng SLO và dữ liệu?
13. Tại sao tách API scaling group và worker scaling group thường giúp chọn metric/drain window chính xác hơn?
14. Sự khác nhau giữa normal scale-in và mất instance đột ngột là gì, và điều kiện nào chứng minh hệ thống thực sự chịu lỗi?
15. Vì sao giảm capacity bằng desired count mà không kiểm tra remaining ALB targets theo Zone có thể tạo rủi ro HA?

**Bài tập tổng hợp:** thiết kế hệ thống `order-service` trên Alibaba Cloud có hai nhóm ECS Auto Scaling: nhóm API sau ALB, nhóm worker nhận sự kiện tạo PDF từ RocketMQ; trạng thái lưu RDS, file lưu OSS. Nêu scaling signal và minimum capacity cho mỗi nhóm, trình tự drain, timeout budget, idempotency scheme, checkpoint/lease, log/metric và kế hoạch rollback. Đối với mỗi nhóm, mô tả cả normal scale-in lẫn trường hợp instance chết không báo trước.

**Tiêu chí đạt:** Người học chứng minh được rằng hệ thống **ngừng cấp việc mới**, **giải quyết hoặc khôi phục việc đang chạy**, **không tạo tác động nghiệp vụ trùng**, và **giữ SLO** sau khi giảm compute; đồng thời có bằng chứng về deadline, chi phí và đường rollback.

## 21. Tài liệu nên đối chiếu khi triển khai thực tế

Tìm theo đúng sản phẩm, Region, runtime và phiên bản đang sử dụng:

- **Alibaba Cloud Auto Scaling (ESS):** scaling groups, scale-in rules/policies, lifecycle hooks, waiting/complete actions, timeouts và instance protection.
- **Alibaba Cloud ALB / Server Load Balancer:** server groups, health checks, target deregistration, connection draining và các giới hạn phiên.
- **Alibaba Cloud ECS / systemd:** signal delivery, instance termination, RAM roles và chuẩn bị image/user data.
- **Alibaba Cloud Message Queue for Apache RocketMQ:** SDK consumer, ack/retry, consumer rebalance, invisibility/timeout và message ordering theo loại dịch vụ.
- **Alibaba Cloud RDS / OSS:** transaction, unique constraints, object versioning, multipart upload và lifecycle cleanup.
- **Alibaba Cloud SAE / ACK / Function Compute:** thời gian dừng, readiness, preStop, termination grace, invocation timeout và retry của runtime tương ứng.
- **Spring Boot / Spring Framework / Micrometer:** graceful shutdown, lifecycle phases, ApplicationAvailability, Actuator probes và metrics.
- **CloudMonitor / SLS / ActionTrail:** quan sát sự kiện scale-in, request errors, backlog, chi phí và thay đổi quản trị.

**Nguyên tắc cốt lõi:** Scale-in an toàn không có nghĩa “ECS tắt từ từ”. Nó có nghĩa **hệ thống còn lại tiếp tục phục vụ đúng, công việc chưa hoàn tất không biến mất và mỗi tác động nghiệp vụ chỉ được ghi nhận hợp lệ**, ngay cả khi quá trình tắt không diễn ra theo kế hoạch.
