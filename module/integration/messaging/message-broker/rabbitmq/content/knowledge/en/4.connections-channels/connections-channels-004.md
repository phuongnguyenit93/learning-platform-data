# Heartbeat và phát hiện kết nối không còn hoạt động

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Giải thích tại sao kết nối TCP/AMQP có thể đã mất khả năng trao đổi dữ liệu nhưng ứng dụng hoặc RabbitMQ chưa biết ngay.
- Mô tả **AMQP 0-9-1 heartbeat**, chu kỳ trao đổi, cách thương lượng giá trị và cơ chế phát hiện kết nối không còn hoạt động.
- Phân biệt **heartbeat**, **TCP keepalive**, **connection timeout**, **publisher confirm** và **consumer acknowledgement**.
- Cấu hình heartbeat và phục hồi kết nối cho **RabbitMQ Java Client** và **Spring Boot/Spring AMQP**.
- Nhận diện false positive do độ trễ mạng, JVM pause hoặc quá tải; thực hành quan sát connection và chọn ngưỡng phù hợp.

## 1. Bài toán: kết nối “vẫn mở” nhưng đã không còn dùng được

Giả sử dịch vụ xử lý đơn hàng (*Order Service*) giữ một kết nối TCP đến RabbitMQ để publish sự kiện `order.created`. Kết nối được thiết lập thành công lúc 09:00, nhưng đến 09:05 xảy ra sự cố mạng giữa ứng dụng và broker: router mất đường đi hoặc một firewall làm rơi gói tin mà không gửi tín hiệu đóng socket.

Trong tình huống này:

1. Ứng dụng có thể vẫn giữ đối tượng `Connection` và cho rằng nó đang dùng được.
2. RabbitMQ có thể vẫn lưu trạng thái kết nối trong một khoảng thời gian.
3. Gói tin gửi sau đó có thể bị chặn, treo hoặc chỉ phát sinh lỗi sau khi hệ điều hành hết thời gian retry TCP.
4. Publisher không nên giả định sự kiện đã tới broker chỉ vì trước đây kết nối từng hoạt động.

Đây là dạng **kết nối không còn hoạt động mà chưa được phát hiện** (*stale/half-open connection*). Trong hệ thống nhắn tin bất đồng bộ, phát hiện sớm tình huống này rất quan trọng: consumer không thể nhận công việc, publisher có thể bị mắc kẹt và tài nguyên connection/channel có thể bị chiếm dụng.

**AMQP heartbeat** là cơ chế gửi tín hiệu định kỳ ở tầng giao thức để hai đầu có cơ sở nhận ra đối tác không còn trao đổi được dữ liệu.

> Heartbeat chỉ giúp kiểm tra tính sống của **đường truyền AMQP** ở một mức nhất định. Nó không chứng minh người dùng đã nhận thông báo, consumer đã xử lý nghiệp vụ hay database đã commit.

## 2. Heartbeat nằm ở đâu trong kiến trúc RabbitMQ?

Mô hình AMQP 0-9-1 thường có nhiều **channel** chạy bên trong một **connection**. Connection sử dụng kết nối TCP tới RabbitMQ; các channel là kênh logic giúp ứng dụng thực hiện publish/consume mà không phải mở một socket TCP cho mỗi thao tác.

```mermaid
flowchart LR
    subgraph APP["Ứng dụng Java / Spring AMQP"]
        CH1["Channel 1: publish"]
        CH2["Channel 2: consume"]
        CON["AMQP Connection"]
        CH1 --> CON
        CH2 --> CON
    end
    CON <-->|"TCP + AMQP frames + heartbeat"| RMQ[("RabbitMQ node")]
```

**Heartbeat gắn với connection, không phải từng channel riêng.** Vì thế:

- Khi không có hoạt động trên các channel, client và broker vẫn có thể trao đổi heartbeat trên connection.
- Nếu connection bị đóng do heartbeat timeout, những channel gắn với nó cũng không còn sử dụng được.
- Một channel bị đóng do lỗi như khai báo queue sai tham số **không có nghĩa** TCP connection đã chết.
- Một consumer xử lý tác vụ chậm **không nhất thiết** gây heartbeat timeout nếu luồng I/O/heartbeat của client vẫn được phục vụ bình thường.

Heartbeat thuộc cơ chế của **AMQP 0-9-1** đang xét trong bài. Với AMQP 1.0 hoặc RabbitMQ Stream Protocol, cách kiểm tra kết nối, tham số và API client có thể khác; không nên áp dụng nguyên xi lệnh cấu hình của AMQP 0-9-1 cho mọi giao thức.

## 3. Heartbeat AMQP 0-9-1 hoạt động như thế nào?

### 3.1. Thương lượng heartbeat khi thiết lập connection

Khi bắt tay AMQP 0-9-1, broker đề xuất một **heartbeat timeout** (đơn vị **giây**) và client gửi giá trị nó yêu cầu. Hai phía đi đến **một ngưỡng timeout đã thương lượng** dùng cho connection.

Với cơ chế thương lượng thông dụng của RabbitMQ:

- Nếu **cả hai giá trị đều lớn hơn 0**, chọn **giá trị nhỏ hơn**.
- Nếu **một phía là 0**, chọn **giá trị lớn hơn**.
- Chỉ khi **cả hai phía là 0**, heartbeat mới bị tắt.

Do đó, việc đặt `0` ở riêng phía client **không chắc đã tắt heartbeat** khi broker vẫn đề xuất một số dương.

| Broker đề xuất | Client yêu cầu | Timeout thương lượng | Giải thích |
|---:|---:|---:|---|
| 60 s | 20 s | 20 s | Hai bên dương, lấy số nhỏ hơn |
| 60 s | 90 s | 60 s | Hai bên dương, lấy số nhỏ hơn |
| 60 s | 0 s | 60 s | Một bên bằng 0, lấy số lớn hơn |
| 0 s | 20 s | 20 s | Một bên bằng 0, lấy số lớn hơn |
| 0 s | 0 s | 0 s | Heartbeat bị vô hiệu hóa |

Trong nhiều cấu hình RabbitMQ, broker mặc định đề xuất **60 giây**. Giá trị mặc định thực tế vẫn có thể khác khi quản trị viên cấu hình broker hoặc client dùng chính sách riêng, nên cần **xác minh giá trị đã thương lượng** trên connection.

### 3.2. Nhịp gửi và cách phát hiện timeout

Nếu timeout được thương lượng là `T` giây, hai phía thường gửi **heartbeat frame** khoảng mỗi `T / 2` giây khi không có lưu lượng AMQP khác. **Bất kỳ frame AMQP hợp lệ nào nhận được** cũng thể hiện kết nối đang có hoạt động; không cần đòi riêng một heartbeat frame nếu bên kia liên tục publish/consume/ack.

Khi một bên không nhận được frame nào đủ lâu để vượt quá ngưỡng, nó xem kết nối là không còn hoạt động và tiến hành đóng connection. Cách giải thích thực hành thường dùng là **hai nhịp heartbeat liên tiếp bị bỏ lỡ** có thể dẫn đến timeout.

```mermaid
sequenceDiagram
    participant C as Java Client
    participant B as RabbitMQ
    Note over C,B: Timeout T = 20 giây, nhịp heartbeat xấp xỉ 10 giây
    C->>B: AMQP heartbeat
    B->>C: AMQP heartbeat
    Note over C,B: Sự cố mạng: không còn frame nào đến được
    C--xB: Heartbeat / frame bị mất
    B--xC: Heartbeat / frame bị mất
    Note over C,B: Sau khoảng T không nhận frame, mỗi bên có thể phát hiện timeout
    Note over C,B: Đóng connection; client thực hiện phục hồi nếu được cấu hình
```

Đây là mô hình lý tưởng hóa để hiểu cơ chế. Thời điểm phát hiện thực tế **không chính xác tuyệt đối bằng `T`**: nó còn phụ thuộc bộ lập lịch, tải CPU, JVM/OS, lưu lượng trên connection và cách client/broker triển khai.

Ví dụ, với `T = 20 s` và connection không có lưu lượng nghiệp vụ, thường có heartbeat khoảng mỗi 10 giây. Nếu cả hai nhịp không đến nơi, một phía sẽ có cơ sở xem kết nối đã chết sau khoảng thời gian timeout.

### 3.3. Heartbeat không phải lời hứa “đã xử lý xong”

| Cơ chế | Câu hỏi được trả lời | Không chứng minh được |
|---|---|---|
| **AMQP heartbeat** | Đường truyền AMQP còn nhận được frame từ đối tác gần đây không? | Message đã được route, consumer đã xử lý |
| **Publisher confirm** | Broker đã xác nhận publish tại ranh giới của nó chưa? | Consumer đã hoàn thành giao dịch nghiệp vụ |
| **Consumer ack** | Consumer đã xác nhận delivery theo chính sách xử lý chưa? | Mọi tác dụng phụ ở hệ thống khác đã hoàn tất một cách không thể lặp |
| **TCP keepalive** | Socket TCP có dấu hiệu không còn sống ở tầng hệ điều hành không? | Logic AMQP hoặc nghiệp vụ đã hoàn thành |
| **Connection timeout** | Việc mở kết nối mới có vượt thời gian chờ đã định không? | Connection sau khi mở sẽ sống mãi |

Các cơ chế trên bổ sung cho nhau. Một hệ thống có thể có heartbeat hoạt động bình thường nhưng consumer bị lỗi logic nghiệp vụ, hoặc kết nối còn sống nhưng queue tích lũy backlog vì xử lý chậm.

## 4. Chọn thời gian heartbeat thế nào?

Một timeout ngắn giúp phát hiện mất kết nối sớm hơn, nhưng cũng dễ **đánh dấu nhầm** connection là chết (*false positive*) khi mạng trễ, CPU quá tải hoặc JVM bị tạm dừng lâu. Timeout dài giảm khả năng báo nhầm nhưng khiến hệ thống giữ connection hỏng lâu hơn.

| Timeout thương lượng | Đặc điểm | Khi nào cân nhắc |
|---|---|---|
| Rất ngắn, ví dụ 1–4 s | Dễ báo nhầm khi có jitter, GC pause hoặc mạng chập chờn | Thường không phù hợp làm mặc định |
| Khoảng 5–20 s | Phát hiện khá nhanh; cần hạ tầng và tải ổn định | Có thể phù hợp nhiều ứng dụng có yêu cầu phát hiện nhanh |
| Khoảng 20–60 s | Khoan dung hơn với những đợt trễ ngắn | Hợp lý nếu mạng/tải khó dự đoán hoặc không cần phát hiện tức thì |
| 0 s khi cả hai phía cùng đồng ý | Không còn AMQP heartbeat | Chỉ nên dùng khi đã có cơ chế thay thế, hiểu rõ đánh đổi |

**Điểm khởi đầu cho lab:** đặt client yêu cầu khoảng **20 giây**, quan sát timeout thương lượng và hành vi ứng dụng. Giá trị vận hành thực tế cần được kiểm tra dưới tải và độ trễ mạng của môi trường triển khai; không có một con số tối ưu chung.

Nếu broker hoặc application thường có những khoảng dừng dài hơn timeout, cân nhắc cải thiện sức khỏe hệ thống, tăng timeout và xử lý nguyên nhân gây dừng trước khi giảm ngưỡng một cách cực đoan.

## 5. Thực hành: cấu hình heartbeat bằng RabbitMQ Java Client

Ví dụ sau dùng **RabbitMQ Java Client** (thư viện `com.rabbitmq:amqp-client`) và một môi trường lab có RabbitMQ chạy ở `localhost:5672`, vhost `rabbitmq_lab`, user `lab_student`. Bạn cần cung cấp mật khẩu bằng biến môi trường `RABBITMQ_PASSWORD`.

### 5.1. Mở connection với heartbeat và tự động khôi phục

```java
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import com.rabbitmq.client.Recoverable;
import com.rabbitmq.client.RecoveryListener;

public class HeartbeatLab {
    public static void main(String[] args) throws Exception {
        String password = System.getenv("RABBITMQ_PASSWORD");
        if (password == null || password.isBlank()) {
            throw new IllegalStateException("Chua dat RABBITMQ_PASSWORD");
        }

        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost");
        factory.setPort(5672);
        factory.setVirtualHost("rabbitmq_lab");
        factory.setUsername("lab_student");
        factory.setPassword(password);

        // Thời gian chờ khi THIẾT LẬP TCP connection (milliseconds).
        factory.setConnectionTimeout(10_000);
        // Thời gian heartbeat mà client YÊU CẦU (seconds).
        factory.setRequestedHeartbeat(20);
        // Java Client tự kết nối lại khi có lỗi kết nối đủ điều kiện.
        factory.setAutomaticRecoveryEnabled(true);
        factory.setNetworkRecoveryInterval(5_000);

        try (Connection connection = factory.newConnection("heartbeat-lab")) {
            connection.addShutdownListener(cause ->
                    System.out.println("Connection shutdown: " + cause));

            if (connection instanceof Recoverable recoverable) {
                recoverable.addRecoveryListener(new RecoveryListener() {
                    @Override
                    public void handleRecoveryStarted(Recoverable r) {
                        System.out.println("Bat dau khoi phuc ket noi");
                    }

                    @Override
                    public void handleRecovery(Recoverable r) {
                        System.out.println("Da khoi phuc ket noi");
                    }
                });
            }

            System.out.println("Connection da mo; giu idle 120 giay");
            // Không gửi message: heartbeat vẫn có thể được trao đổi.
            Thread.sleep(120_000);
        }
    }
}
```

**Đọc cấu hình đúng đơn vị:**

- `setRequestedHeartbeat(20)` dùng **giây**; giá trị 20 là yêu cầu của client, còn giá trị dùng thực tế phụ thuộc thương lượng với broker.
- `setConnectionTimeout(10_000)` dùng **mili giây** cho bước thiết lập connection; không thay thế heartbeat trên connection đang tồn tại.
- `setNetworkRecoveryInterval(5_000)` dùng **mili giây** để định khoảng thử kết nối lại khi automatic recovery hoạt động.
- `setAutomaticRecoveryEnabled(true)` bật khôi phục kết nối của **RabbitMQ Java Client**. Kết nối lại không có nghĩa ứng dụng đã khôi phục tất cả trạng thái nghiệp vụ hoặc mọi thao tác đang gửi dở.

Đoạn mã dùng cú pháp `instanceof` với pattern variable, phù hợp với JDK hiện đại (ví dụ JDK 17+). Đối với Java cũ hơn, có thể thay bằng ép kiểu sau khi `instanceof` thông thường.

**Điều cần đặc biệt lưu ý:** automatic recovery không làm thao tác publish đang bị ngắt trở thành thành công. Nếu connection mất giữa lúc publisher gửi message và chờ confirm, trạng thái message có thể **không xác định**. Ứng dụng cần retry có kiểm soát, dùng message ID/idempotency hoặc transactional outbox khi cần đồng bộ với transaction dữ liệu; không tự giả định “đã recover thì message cũ chắc chắn được gửi”.

### 5.2. Quan sát connection trên broker

Nếu dùng container RabbitMQ đặt tên `rabbitmq-lab` trong môi trường lab, mở một terminal khác khi chương trình Java đang ở trạng thái chờ:

```powershell
docker exec rabbitmq-lab rabbitmqctl list_connections name state timeout channels
```

Các cột thường hữu ích:

- `name`: định danh connection tại broker.
- `state`: trạng thái connection.
- `timeout`: ngưỡng heartbeat đã thương lượng (giây), nếu cột được phiên bản broker hỗ trợ.
- `channels`: số channel dùng trên connection đó.

Bạn cũng có thể mở **RabbitMQ Management UI** (thường là `http://localhost:15672` nếu đã cấu hình và bật plugin), vào mục Connections để xem connection. Nếu không thấy connection, cần kiểm tra chương trình có đang chạy, có kết nối đúng node/vhost, và kết nối đã bị đóng do lỗi hay kết thúc thời gian chờ chưa.

> `rabbitmqctl list_connections` quan sát trạng thái mà **broker hiện biết**. Nó không tự chứng minh đường truyền từ client đến broker vẫn hoạt động từng mili giây hoặc ứng dụng xử lý nghiệp vụ thành công.

### 5.3. Thử nghiệm mất kết nối có kiểm soát

Trong **môi trường lab cô lập**, có thể làm hai thí nghiệm:

1. **Đóng broker rõ ràng:** khi chương trình `HeartbeatLab` đang chạy, dừng container lab rồi khởi động lại. Client sẽ nhận tín hiệu lỗi socket/đóng connection hoặc phát hiện mất liên lạc và thử phục hồi theo cấu hình.
2. **Mất kết nối âm thầm:** sử dụng công cụ mô phỏng mạng riêng của lab để làm rơi gói giữa client và broker **không gửi FIN/RST**. Quan sát khoảng thời gian không nhận frame cho đến khi một phía phát hiện heartbeat timeout.

Ví dụ cho thí nghiệm thứ nhất, **chỉ trên container RabbitMQ lab do bạn kiểm soát**:

```powershell
docker stop rabbitmq-lab
docker start rabbitmq-lab
```

Lệnh trên **không phải phép đo riêng của heartbeat**: dừng broker có thể làm socket đóng/đứt rõ ràng và client báo lỗi trước khi tới heartbeat timeout. Thí nghiệm thứ hai mới giúp mô phỏng chính xác một kết nối “mất âm thầm”; cần môi trường mạng thử nghiệm để tránh ảnh hưởng ứng dụng khác.

Trước khi chạy lệnh dừng, xác nhận broker lab không phục vụ người dùng hoặc dịch vụ quan trọng. Không dùng broker sản xuất để thử nghiệm gây gián đoạn.

## 6. Cấu hình heartbeat cho Spring Boot và Spring AMQP

Với ứng dụng Spring Boot dùng `spring-boot-starter-amqp`, có thể yêu cầu heartbeat trong `application.yml`:

```yaml
spring:
  rabbitmq:
    host: localhost
    port: 5672
    virtual-host: rabbitmq_lab
    username: lab_student
    password: ${RABBITMQ_PASSWORD}
    requested-heartbeat: 20s
    connection-timeout: 10s
```

`requested-heartbeat` là thời gian client đề xuất (ví dụ `20s`); broker và client vẫn phải thương lượng ngưỡng sử dụng thực tế. `connection-timeout` là giới hạn thời gian mở connection, khác hoàn toàn với thời gian kiểm tra heartbeat.

Trong Spring AMQP, `CachingConnectionFactory` và các thành phần listener/container có cơ chế quản lý kết nối và tạo lại consumer riêng. Khi Spring AMQP quản lý vòng đời connection, hãy **để Spring xử lý phục hồi theo cơ chế của nó**; tránh tùy ý bật thêm recovery của Java Client trên cùng connection nếu dẫn đến hai tầng quản lý cùng tranh quyền phục hồi.

### 6.1. Điều gì xảy ra với `@RabbitListener`?

Giả sử một ứng dụng dùng:

```java
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
class OrderEventListener {
    @RabbitListener(queues = "lab.hello")
    public void consume(String body) {
        // Thực hiện nghiệp vụ; đừng giả định chỉ nhận một lần.
        System.out.println("Nhan: " + body);
    }
}
```

Nếu kết nối mất và listener container tái tạo consumer, những delivery chưa được xác nhận trước khi mất connection **có thể được phân phối lại**. Vì vậy, một listener cần xử lý trường hợp message đến trùng và ghi nhận thay đổi nghiệp vụ một cách idempotent. Cấu hình retry, manual acknowledgement, dead-letter và prefetch là các vấn đề riêng, nhưng cần được cân nhắc cùng khả năng đứt kết nối.

Ví dụ trên chỉ minh họa nơi consumer chạy; ứng dụng thực tế còn cần khai báo queue `lab.hello`, xử lý lỗi, cấu hình xác nhận và kiểm thử tính nhất quán.

### 6.2. Heartbeat không thay thế health check

Một connection có thể còn nhận heartbeat nhưng ứng dụng không xử lý thông điệp vì:

- Thread pool consumer bị kẹt.
- Database hoặc dịch vụ phụ thuộc chậm.
- Queue có quá nhiều message chờ.
- Lỗi logic khiến consumer cứ retry.

Vì thế, health check của ứng dụng nên bổ sung tín hiệu như **trạng thái listener**, số message ready/unacked, tốc độ consume/ack và thời gian xử lý, tùy mục tiêu vận hành. Chỉ kiểm tra “connection còn mở” là chưa đủ để tuyên bố luồng xử lý nghiệp vụ khỏe mạnh.

## 7. Heartbeat và TCP keepalive: khác nhau thế nào?

**TCP keepalive** là cơ chế ở tầng hệ điều hành, gửi probe trên socket TCP khi không có lưu lượng trong một khoảng thời gian. Nó có thể hỗ trợ phát hiện kết nối mất, nhưng thường có ngưỡng mặc định khá dài và khác nhau giữa hệ điều hành.

**AMQP heartbeat** chạy ở tầng giao thức AMQP, có ngưỡng được client/broker thương lượng theo giây và được hiểu bởi chính các thành phần messaging.

| Tiêu chí | AMQP heartbeat | TCP keepalive |
|---|---|---|
| Tầng hoạt động | Giao thức ứng dụng AMQP | Giao vận TCP/OS |
| Ai cấu hình | RabbitMQ và AMQP client | Hệ điều hành, socket option và môi trường |
| Cách phát hiện | Không nhận AMQP frame trong ngưỡng | TCP không nhận phản hồi từ các probe theo cấu hình |
| Thời gian thường dùng | Có thể cỡ vài chục giây | Tùy OS; mặc định có thể dài |
| Quan sát | Log RabbitMQ/client và negotiated timeout | Công cụ hệ điều hành, network diagnostics |
| Vai trò | Phát hiện kết nối AMQP mất liên lạc | Bổ trợ ở tầng TCP; không thay cho kiểm tra logic AMQP |

Trong hệ thống thực tế, có thể sử dụng **cả heartbeat và TCP keepalive**. Cũng cần xem xét thời gian rỗi mà firewall, proxy hoặc load balancer cho phép: một thiết bị mạng có thể xóa kết nối im lặng nếu lưu lượng không xuất hiện đủ lâu.

**Connection timeout** lại là một cấu hình khác: nó giới hạn thời gian chờ khi thiết lập kết nối mới, không phải chu kỳ giám sát connection đang chạy.

## 8. Vì sao xảy ra heartbeat timeout dù mạng vẫn có vẻ ổn?

Một kết nối bị đóng do heartbeat timeout không nhất thiết có nghĩa dây mạng đã đứt. Một số nguyên nhân thường gặp:

| Hiện tượng | Khả năng nguyên nhân | Hướng kiểm tra |
|---|---|---|
| Heartbeat timeout xuất hiện khi CPU tải cao | Client hoặc broker không được lập lịch chạy kịp | CPU, thread scheduling, mức tải hệ thống |
| Chỉ xảy ra khi ứng dụng có đợt dừng dài | JVM stop-the-world GC pause hoặc process bị treo | GC logs, JVM metrics, thời gian pause |
| Chỉ xảy ra giữa các mạng/vùng khác nhau | Packet loss, latency spike, firewall/NAT/proxy | Network metrics, TCP retransmission, thiết bị trung gian |
| Kết nối rớt sau khoảng thời gian rỗi cố định | Idle timeout của load balancer/firewall | Cấu hình timeout và đường đi mạng |
| Broker đóng connection khi client không phản hồi | Client không gửi/nhận frame đủ lâu | RabbitMQ logs, runtime client, negotiated timeout |
| Ứng dụng gửi được nhưng consumer chậm | Backlog, prefetch, xử lý nghiệp vụ chậm | Queue ready/unacked, consume/ack rate, latency |
| Sau reconnect gửi trùng | Publish in-flight chưa rõ đã tới broker hay chưa, hoặc consumer redelivery | Publisher confirms, message ID, idempotency |

**Không vội tắt heartbeat khi xuất hiện false positive.** Thay vào đó, đo khoảng dừng thực tế của ứng dụng/broker, kiểm tra lỗi mạng, đánh giá lại ngưỡng T và kiểm tra chính sách phục hồi.

### Một tình huống dễ nhầm: consumer xử lý lâu

Consumer nhận một message cần gọi dịch vụ ngoài trong 90 giây; trong khi heartbeat là 20 giây. Nếu client vẫn duy trì I/O và heartbeat, **không nhất thiết** connection sẽ chết chỉ vì handler chạy lâu. Nhưng nếu toàn bộ process hoặc I/O loop bị block 90 giây, heartbeat có thể không được gửi/đọc đúng hạn và connection bị đóng.

Vì thế, khi thiết kế consumer, cần tránh chặn thread I/O của thư viện, hạn chế thời gian dừng JVM và kiểm tra cấu hình executor/thread pool. Ngoài heartbeat, phải đánh giá **consumer acknowledgement timeout** (nếu broker cấu hình) như một cơ chế riêng, tránh nhầm nó với heartbeat timeout.

## 9. Heartbeat, phục hồi kết nối và độ tin cậy của message

Phát hiện mất connection chỉ là **bước đầu** của một luồng phục hồi:

```mermaid
flowchart TD
    A["Connection hoạt động"] --> B{"Có frame AMQP đến trong thời gian T?"}
    B -->|Có| A
    B -->|Không| C["Heartbeat timeout hoặc lỗi transport"]
    C --> D["Connection/Channel không còn dùng được"]
    D --> E["Client reconnect với backoff"]
    E --> F["Phục hồi consumer/topology phù hợp"]
    F --> G["Kiểm tra và xử lý lại tác vụ chưa chắc hoàn tất"]
    G --> A
```

Trong quá trình reconnect:

1. **Publisher:** một lần publish có thể đã được broker nhận nhưng publisher chưa nhận confirm. Nếu gửi lại, có thể xuất hiện message trùng; dùng `messageId`/`eventId` và idempotency. Nếu event phải gắn chặt với transaction database, cân nhắc **transactional outbox**.
2. **Consumer:** delivery đã xử lý nhưng chưa ack trước khi mất connection có thể được giao lại. Chỉ ack sau khi nghiệp vụ hoàn tất theo chính sách và thiết kế chống tác dụng phụ trùng.
3. **Topology:** một số client/framework có khả năng khôi phục khai báo exchange, queue, binding hoặc consumer; mức độ phục hồi phụ thuộc client, cấu hình và loại tài nguyên. Không giả định mọi queue tạm thời hoặc trạng thái phiên làm việc sẽ tồn tại qua sự cố.
4. **Quorum queue và durability:** liên quan đến cách queue lưu/sao chép message trước sự cố; chúng **không thay thế** heartbeat. Heartbeat cũng không chứng minh message được lưu bền vững.
5. **Backpressure và giới hạn tải:** khi reconnect hàng loạt, nhiều producer/consumer có thể tạo tải đột biến. Nên dùng lịch retry có khoảng nghỉ/backoff phù hợp và giới hạn số kết nối, channel, consumer đồng thời.

Trong hệ thống phân tán, phát hiện kết nối mất không thể ngay lập tức phân biệt chính xác “peer đã chết” với “mạng tạm thời không truyền được”. Vì vậy cần xem heartbeat timeout như tín hiệu **mất liên lạc đủ lâu**, không phải phép kiểm tra tuyệt đối trạng thái của tiến trình ở đầu kia.

## 10. Hướng dẫn xử lý sự cố theo triệu chứng

### Trường hợp A — Java Client báo connection closed do missed heartbeats

Kiểm tra tuần tự:

1. Xác định **timeout đã thương lượng** trong Connection details hoặc `rabbitmqctl list_connections` khi kết nối còn mở.
2. Đối chiếu thời gian lỗi của client và broker; kiểm tra cả hai phía, vì bên phát hiện timeout đầu tiên có thể là client hoặc broker.
3. Kiểm tra CPU, GC pause, thread starvation và số connection/channel trên cả hai phía.
4. Kiểm tra packet loss, network jitter, NAT, proxy/firewall idle timeout.
5. Nếu ngưỡng quá sát với những đợt trễ bình thường, tăng timeout hợp lý và đo lại; giữ cơ chế recovery đã kiểm chứng.

### Trường hợp B — Java Client vẫn thấy connection object nhưng publish treo hoặc lỗi

Kiểm tra thêm socket, network path và tín hiệu publish confirm. Khi có sự cố, **đừng suy luận tình trạng gửi message từ giá trị `isOpen()` duy nhất**. Một connection object chưa được cập nhật trạng thái có thể không phản ánh ngay việc mạng đã chết; ngược lại, broker có thể đã nhận message trước khi client thấy lỗi.

### Trường hợp C — Sau kết nối lại, xử lý message bị trùng hoặc thiếu

Heartbeat thường chỉ là **tác nhân giúp phát hiện mất liên lạc**. Cần điều tra publisher confirm, trạng thái publish đang dở, consumer acknowledgement, retry, dead-letter và tính idempotent của consumer. Khi nghi ngờ message thất lạc, xem đồng thời log publisher, broker và trạng thái nghiệp vụ thay vì chỉ kiểm tra heartbeat.

### Trường hợp D — Cần phát hiện nhanh nhưng sợ false positive

Hãy thử các giá trị theo từng môi trường, ví dụ `20s` rồi `15s` khi số liệu thực tế cho thấy đủ ổn định. Theo dõi tỷ lệ reconnect, lỗi publish, GC pause, RTT/packet loss và tải broker trong khoảng thời gian có ý nghĩa. Đánh đổi giữa độ trễ phát hiện và tỷ lệ báo nhầm nên dựa trên quan sát, không chỉ đặt T ngắn nhất có thể.

## 11. Câu hỏi tự kiểm tra

**Câu 1.** Broker đề xuất 60 giây, Java Client yêu cầu 20 giây. Timeout cuối cùng là bao nhiêu?

**Đáp án:** 20 giây, vì cả hai dương nên lấy giá trị nhỏ hơn.

**Câu 2.** Client đặt heartbeat bằng `0`, broker đề xuất `60`. Heartbeat có bị tắt không?

**Đáp án:** Không theo quy tắc thương lượng thông dụng của RabbitMQ; giá trị cuối cùng là 60 giây. Muốn tắt, cả hai phía phải đồng ý 0 — và đây không phải cấu hình khuyến nghị cho hệ thống bình thường.

**Câu 3.** Timeout 20 giây có nghĩa broker gửi heartbeat đúng 20 giây một lần?

**Đáp án:** Không. Nhịp gửi heartbeat thường khoảng `T/2`, tức 10 giây khi không có AMQP traffic khác; frame AMQP thông thường cũng được tính là hoạt động.

**Câu 4.** Consumer xử lý một yêu cầu trong 60 giây có nhất thiết bị mất connection khi heartbeat là 20 giây?

**Đáp án:** Không nhất thiết. Nếu luồng I/O/heartbeat của client vẫn chạy, connection có thể tiếp tục khỏe. Nếu JVM hoặc I/O bị chặn lâu, heartbeat timeout có thể xảy ra.

**Câu 5.** Vì sao publisher có thể cần gửi lại message sau khi reconnect mà vẫn phải chống gửi trùng?

**Đáp án:** Connection có thể mất sau khi broker đã nhận message nhưng trước khi publisher nhận confirm. Nếu gửi lại trong trạng thái chưa rõ kết quả, message có thể được publish hai lần.

**Câu 6.** AMQP heartbeat có thay thế TCP keepalive, publisher confirm và consumer ack được không?

**Đáp án:** Không. Các cơ chế hoạt động ở những tầng và mục tiêu khác nhau; heartbeat theo dõi liên lạc AMQP, còn confirm/ack gắn với vòng đời delivery.

## 12. Tổng kết

**Heartbeat của AMQP 0-9-1** giúp RabbitMQ và client phát hiện connection bị mất liên lạc, đặc biệt khi TCP socket chưa báo lỗi rõ ràng. Hai phía thương lượng **heartbeat timeout T** khi kết nối; khi rảnh, chúng thường gửi heartbeat khoảng **T/2** giây một lần, và xem connection không còn sống nếu không nhận được AMQP frame đủ lâu.

Hãy cấu hình heartbeat phù hợp với mạng và tải thực tế, quan sát timeout đã thương lượng, bổ sung TCP keepalive khi có ích và **thiết kế phục hồi kết nối** cho Java Client/Spring AMQP. Quan trọng hơn, heartbeat **không bảo đảm message đã được xử lý**: các hệ thống RabbitMQ đáng tin cậy vẫn cần publisher confirms, consumer acknowledgements, retry/dead-letter, chống trùng, giới hạn tải, bảo mật và giám sát vận hành.
