# Triển khai container với volume bền vững và định danh node ổn định trong RabbitMQ

Một container RabbitMQ có thể được xóa và tạo lại chỉ trong vài giây, nhưng dữ liệu của broker **không được phép biến mất** theo vòng đời container nếu hệ thống dùng queue bền vững. Điểm dễ bỏ qua là RabbitMQ lưu dữ liệu **theo định danh Erlang node**: cùng một Docker volume nhưng container mới nhận hostname khác có thể khởi động như **một node mới**, nhìn thấy queue và message “biến mất” dù dữ liệu cũ vẫn nằm trong volume ở một thư mục khác.

Vì vậy, triển khai RabbitMQ không thể chỉ là `docker run rabbitmq`. Cần thiết kế đồng thời **storage bền vững**, **node identity và DNS ổn định**, **Erlang cookie**, **network và cluster membership**, **quorum queue placement**, **lifecycle khi restart/upgrade** và **quy trình backup/khôi phục**. Bài học thuộc chương **Triển khai** của module RabbitMQ, với ví dụ Docker, Docker Compose, Kubernetes RabbitMQ Cluster Operator, Java Client và kiểm thử xác nhận message sau khi container được tạo lại.

**Phạm vi:** Ví dụ sử dụng RabbitMQ **4.4.1** (bản có sẵn tháng 11/2026) và Docker Official Image `rabbitmq:4.4.1-management`. Khi dùng production, pin image digest được phê duyệt, kiểm tra tương thích Erlang/OTP và lập kế hoạch nâng cấp theo release notes. Các mẫu Docker Compose bên dưới dành cho **lab cô lập**; trên Kubernetes, ưu tiên **RabbitMQ Cluster Operator** thay vì tự quản lý một StatefulSet thiếu peer discovery, secrets và logic rolling upgrade.

## 1. Mục tiêu học tập

Sau bài học này, bạn có thể:

- Giải thích sự khác nhau giữa **container ID**, **hostname**, **RabbitMQ node name**, **cluster membership**, **service DNS** và **volume/PVC**.
- Xác định nơi RabbitMQ lưu definitions, message stores, quorum queue logs và Erlang cookie; lý giải vì sao cần mount đúng `/var/lib/rabbitmq`.
- Dùng Docker Compose tạo broker một node có **hostname cố định** và **named volume bền vững**.
- Kiểm chứng queue và message persistent còn sau `docker compose down` rồi `up -d` mà **không xóa volume**.
- Phân biệt mất data thật với trường hợp **node name đổi nên RabbitMQ dùng data directory mới**.
- Hiểu cách xây cụm ba node trong lab: **mỗi node một volume**, tên Erlang riêng, cùng cookie và DNS nội mạng giải quyết được.
- Phân biệt **restart container**, **recreate container**, **replace node**, **restore snapshot** và **migrate cluster**.
- Đọc cấu hình RabbitmqCluster CRD với persistence, replicas và tài nguyên; hiểu vai trò StatefulSet, PVC, headless Service và ổn định danh tính Pod.
- Xây health/readiness checks, graceful shutdown, backup/restore và kịch bản rolling upgrade an toàn cho quorum queues.
- Thiết kế checklist bảo mật, storage/AZ placement, giám sát, capacity và diễn tập sự cố.

## 2. Mô hình tư duy: ba thứ cần ổn định

```mermaid
flowchart TB
    CLIENT["Java / Spring AMQP client"] -->|AMQP/TLS| SERVICE["Stable client endpoint<br/>DNS/LB/Service"]
    SERVICE --> POD["Container / Pod<br/>có thể bị thay thế"]
    POD --> NODE["RabbitMQ Erlang node<br/>rabbit@rmq1 — định danh logic"]
    NODE --> DISK[("Persistent volume/PVC<br/>/var/lib/rabbitmq")]
    DISK --> DATA["Node data directory<br/>mnesia/rabbit@rmq1"]
    NODE --> PEERS["Cluster peers<br/>rabbit@rmq2, rabbit@rmq3"]
```

Một ứng dụng Spring Boot chỉ cần một **client endpoint** ổn định để kết nối, ví dụ `amqps://rabbitmq.internal:5671`. Bên trong RabbitMQ, các node lại nhận diện nhau qua **Erlang node names** như `rabbit@rmq1`; mỗi node đọc/ghi **data directory riêng** trong volume của chính nó. Ba tên này có thể liên quan nhưng **không đồng nghĩa**.

| Thành phần | Ví dụ | Có thể đổi khi recreate? | Điều cần giữ |
| --- | --- | --- | --- |
| Docker container ID | `8e2a…` | **Có** | Không dùng làm định danh RabbitMQ |
| Docker container name | `rabbitmq-lab` | Có thể, theo công cụ quản lý | Hữu ích vận hành; không quyết định data path nếu node name đã cố định |
| Hostname container | `rmq1` | **Không nên đổi** khi dùng dữ liệu cũ | Phải khớp/resolve được trong mạng node |
| RabbitMQ node name | `rabbit@rmq1` | **Không đổi tùy ý** khi reuse data | Định danh Erlang, cluster và tên thư mục dữ liệu |
| Persistent volume | `rmq1_data` | Giữ khi recreate cùng node | Dữ liệu definitions, messages, metadata, cookie |
| Client-facing DNS/LB | `rabbitmq.internal` | Có thể trỏ sang node khác | Ứng dụng vẫn kết nối qua endpoint sẵn sàng |
| Erlang cookie | Secret cụm, không in giá trị | Phải được quản lý nhất quán giữa peers | Cho phép các Erlang nodes xác thực lẫn nhau |

**Nguyên tắc:** Khi **tái tạo cùng một node**, giữ node name và gắn đúng volume cũ. Khi **thêm một node mới**, dùng node name riêng và volume riêng. Khi **thay một node lỗi vĩnh viễn**, phải theo runbook membership/replication/backup, không đơn giản đặt container mới lên volume của node khác.

## 3. RabbitMQ lưu những gì trong `/var/lib/rabbitmq`?

Official Docker image sử dụng `/var/lib/rabbitmq` làm home/data root mặc định. Data directory của một node thường là:

```text
/var/lib/rabbitmq/
├── .erlang.cookie             # secret của Erlang distribution/CLI
└── mnesia/
    ├── rabbit@rmq1/           # DB + message stores cho rabbit@rmq1
    │   ├── ...definitions...
    │   ├── ...classic queue message stores...
    │   ├── ...quorum queue Raft logs...
    │   └── ...stream data...
    └── rabbit@rmq1-plugins-expand/  # dữ liệu tạm unpack plugin, tùy phiên bản
```

**Đây là sơ đồ khái niệm**, không phải bản chụp chính xác mọi thư mục con ở tất cả phiên bản. Cách tổ chức message store/metadata thay đổi theo queue type và RabbitMQ release. Kiểm đường dẫn thực bằng:

```bash
# Chạy bên trong container đã hoạt động:
rabbitmq-diagnostics status

# Kiểm tra tên Erlang node:
rabbitmq-diagnostics -q erlang_version
rabbitmqctl status
```

Trong output `rabbitmq-diagnostics status` tìm mục **Node data directory**; trong startup log, tìm `node` và `database dir`. Đừng tự đoán data path khi đã đặt `RABBITMQ_MNESIA_DIR` hoặc `RABBITMQ_MNESIA_BASE` khác mặc định.

### 3.1. Tại sao hostname thay đổi tạo cảm giác “mất dữ liệu”?

Giả sử lần đầu container có:

```text
hostname = rmq1
RABBITMQ_NODENAME = rabbit@rmq1
node data dir = /var/lib/rabbitmq/mnesia/rabbit@rmq1
```

Nếu container mới chạy trên **cùng volume** nhưng tên node đổi thành `rabbit@rmq-random-8d92`, đường dẫn mặc định sẽ đổi thành:

```text
/var/lib/rabbitmq/mnesia/rabbit@rmq-random-8d92
```

Broker có thể khởi tạo một schema/queue state **mới** dưới đường dẫn đó. Dữ liệu `rabbit@rmq1` cũ vẫn nằm ở path khác nhưng không tự được nhận làm dữ liệu của node mới. **Không sửa bằng cách đổi tên thư mục Mnesia hoặc copy chắp vá các file Raft** — node identity liên quan cluster metadata, quorum queue membership và message stores.

Tài liệu RabbitMQ chính thức nêu rõ **không hỗ trợ rename một node có quorum queues hoặc streams khi restore data backup**; thông thường muốn restore disk data phải dùng **chính xác cùng node name**. Tham khảo: <https://www.rabbitmq.com/docs/backup> và <https://www.rabbitmq.com/docs/configure>.

### 3.2. Volume bền vững không thay thế độ bền message

| Điều kiện | Có thể giúp giữ message sau restart? | Giới hạn |
| --- | --- | --- |
| Named volume / PVC | **Có**, giữ data bytes qua container recreation | Không bảo đảm queue/message đã được đánh dấu durable |
| Durable classic queue + persistent message + publisher confirm | **Có** theo semantics của queue và broker | Một node/volume mất vĩnh viễn vẫn gây mất dữ liệu |
| Quorum queue ba member trên ba node/volume | **Có** khi còn đa số member phù hợp | Mất đa số hoặc storage chung có thể ngưng queue |
| Consumer manual acknowledgement | Giữ khả năng redelivery khi consumer chưa ack | Không tránh duplicate/side effect bị thực thi hai lần |
| Backup được kiểm chứng | Hỗ trợ phục hồi khỏi thảm họa | Backup definition **không chứa** message payload |
| Snapshot disk đang chạy | **Không nên coi là bản backup nhất quán** | Có thể sao chép trạng thái message không nhất quán |

**Đừng nhầm “container persistent” với “end-to-end exactly-once”.** Khi producer không nhận confirm, message vẫn có thể đã được broker lưu; retry có thể tạo duplicate. Khi consumer nhận message nhưng chưa ack mà container restart, message có thể được giao lại. Ứng dụng phải dùng publisher confirms, acknowledgement, retry/DLQ và idempotency theo `eventId`.

## 4. Docker Compose: một RabbitMQ node có volume bền vững

Ví dụ sau là một file **`compose.yaml` mẫu**, chỉ minh họa để người học tạo trong **thư mục lab riêng**. Worker không tạo hay sửa file nào ngoài cặp Markdown/YAML được giao.

```yaml
name: rabbitmq-persistence-lab

services:
  rabbitmq:
    image: rabbitmq:4.4.1-management
    hostname: rmq-single
    container_name: rmq-single
    environment:
      RABBITMQ_NODENAME: rabbit@rmq-single
      RABBITMQ_DEFAULT_USER: lab_admin
      # Biến môi trường lab phải có giá trị trước khi chạy.
      RABBITMQ_DEFAULT_PASS: "${RABBITMQ_LAB_PASSWORD:?set a lab password}"
    ports:
      - "127.0.0.1:5672:5672"
      - "127.0.0.1:15672:15672"
    volumes:
      - rabbitmq_data:/var/lib/rabbitmq
    healthcheck:
      test: ["CMD", "rabbitmq-diagnostics", "-q", "ping"]
      interval: 30s
      timeout: 10s
      retries: 5
      start_period: 40s
    stop_grace_period: 120s
    restart: unless-stopped

volumes:
  rabbitmq_data:
```

**Lưu ý cú pháp:** Chuỗi `${RABBITMQ_LAB_PASSWORD:?set a lab password}` là **interpolation của Docker Compose**. Compose yêu cầu biến môi trường đã được đặt, nếu thiếu sẽ dừng trước khi tạo container. Không đổi thành một mật khẩu cứng trong file.

### 4.1. Giải thích cấu hình quan trọng

| Thiết lập | Vì sao cần |
| --- | --- |
| `rabbitmq:4.4.1-management` | Pin bản cụ thể đã kiểm tra, không dùng `latest` để benchmark/upgrade tự động |
| `hostname: rmq-single` | Hostname bên trong container ổn định qua recreation |
| `RABBITMQ_NODENAME: rabbit@rmq-single` | Tên node rõ ràng, dùng làm định danh và đường dẫn Mnesia |
| `rabbitmq_data:/var/lib/rabbitmq` | Giữ message stores, definitions, cookie khi container bị thay |
| Bind `127.0.0.1` cho AMQP/UI | Giới hạn quyền truy cập từ máy lab; không mở UI ra mọi interface |
| Healthcheck `ping` | Kiểm process Erlang/RabbitMQ đáp ứng lệnh cơ bản |
| `stop_grace_period` | Cho broker có thời gian tắt có trật tự, giảm rủi ro bị SIGKILL |
| `restart: unless-stopped` | Tự khởi động lại sau lỗi/tái khởi động host nếu chính sách cho phép |

**Không đặt password production trong compose file.** Dùng mật khẩu lab truyền từ một terminal được kiểm soát hoặc secret manager. Docker environment variables vẫn có thể bị đọc qua `docker inspect`/quyền quản trị host, nên production phải có cơ chế bảo vệ secrets, quản trị quyền Docker socket và rotation.

### 4.2. Chạy lab

```bash
# Bash/Zsh: đặt một secret giả dành riêng cho lab trong shell session.
export RABBITMQ_LAB_PASSWORD='REPLACE_WITH_RANDOM_LAB_SECRET'

docker compose config
docker compose up -d
docker compose ps
docker compose logs rabbitmq

# Broker bắt đầu hoạt động:
docker compose exec rabbitmq rabbitmq-diagnostics -q ping
docker compose exec rabbitmq rabbitmqctl cluster_status
```

Trên Windows PowerShell, biến môi trường tương đương là `$env:RABBITMQ_LAB_PASSWORD = "..."` trước khi gọi `docker compose`; cú pháp `export` phía trên chỉ dành cho Bash/Zsh.

**Chú ý:** `docker compose config` có thể **in ra mật khẩu đã nội suy**. Chỉ chạy trong terminal an toàn, không copy output đó vào log CI công khai. Với môi trường thật, chọn Docker secrets hoặc external secrets, không để credentials xuất hiện trong console/log/backup.

### 4.3. Truy cập Management UI

Từ máy host chạy Compose, truy cập `http://127.0.0.1:15672`, đăng nhập account `lab_admin`. AMQP 0-9-1 lắng nghe `127.0.0.1:5672`. Endpoint này chỉ dành cho **local lab**, không phản ánh cấu hình `amqps`/mTLS production.

**Không dùng `guest/guest` qua host khác**: RabbitMQ mặc định giới hạn remote login cho user `guest`. Tạo service-specific users trong production với quyền vhost/exchange/queue tối thiểu thay vì cấp tài khoản administrator cho producer hoặc consumer.

## 5. Restart, recreate và xóa volume: điều gì thực sự xảy ra?

**Container là tiến trình và lớp filesystem có thể thay**, còn **named volume** có vòng đời độc lập. Đây là khác biệt quan trọng nhất khi người vận hành dùng Docker Compose.

| Thao tác | Container được giữ? | Named volume còn? | Node có dùng lại data khi tên node không đổi? |
| --- | --- | --- | --- |
| `docker compose restart rabbitmq` | Cùng container được restart | Có | Thường có |
| `docker compose stop rabbitmq` rồi `start` | Cùng container | Có | Có |
| `docker compose up -d --force-recreate rabbitmq` | Container được thay | Có | **Có**, nếu node name, volume và version tương thích |
| `docker compose down` rồi `up -d` | Container bị xóa và tạo mới | **Có**, mặc định | **Có**, nếu tái gắn đúng volume |
| `docker compose down -v` | Container bị xóa | **Không**; xóa volumes thuộc Compose project | **Không**: mất dữ liệu trong các volume đã xóa |
| `docker rm -f ...` với dữ liệu chỉ trong writable layer | Container bị xóa | Không có volume để bảo vệ | Dữ liệu trong layer có thể mất |
| Đổi `hostname` hoặc `RABBITMQ_NODENAME`, giữ volume cũ | Có thể là container mới | Có | **Không bảo đảm**: đổi node identity |
| Dùng một volume khác cùng tên container | Có thể là container mới | Dữ liệu cũ vẫn ở volume trước | Container trông như node mới |

**Lưu ý project naming:** Compose thường đặt tên volume dựa trên project và volume key, ví dụ `rabbitmq-persistence-lab_rabbitmq_data`. Đổi `name:`/project name hoặc chạy Compose trong một project khác có thể tạo **một volume mới** dù trong YAML vẫn viết `rabbitmq_data`. Nếu dùng volume ngoài (external) phải chủ động quản lý tên và vòng đời của nó.

### 5.1. Kiểm tra chính xác volume đang gắn

```bash
# Trong thư mục lab có compose.yaml:
docker compose ps
docker compose config --volumes
docker volume ls

# Inspect mounts của container, không in secrets/environment:
docker inspect rmq-single --format '{{json .Mounts}}'
docker compose exec rabbitmq rabbitmq-diagnostics status
```

Trên môi trường thật, đối chiếu `Mounts[].Destination` có đúng `/var/lib/rabbitmq` và `Mounts[].Name/Source` có khớp volume mong muốn. Nếu dùng **bind mount host directory**, cần kiểm tra chỗ lưu trên host, owner/permissions, mount propagation và thiết bị disk thật; thư mục mount rỗng có thể che dữ liệu từng tồn tại trong image layer.

### 5.2. Quy trình recreate không làm mất message

1. Xác nhận queue name, volume name, node name và RabbitMQ version **trước** khi thay container.
2. Dùng Java publisher hoặc Management UI gửi một message **persistent** vào queue durable và đợi publisher confirm.
3. Tắt publisher/consumer lab để message còn nằm tại queue; ghi lại message ID và queue depth.
4. Chạy `docker compose down` **không kèm `-v`**; kiểm tra named volume vẫn tồn tại.
5. Chạy `docker compose up -d` với **y nguyên** `hostname`, `RABBITMQ_NODENAME`, volume mapping và image version.
6. Đợi broker sẵn sàng; xem `rabbitmq-diagnostics status`, queue, message count.
7. Dùng Java consumer/Management UI đọc message cũ, so `messageId` và body; ack sau khi đã xác nhận.

```bash
# Mô tả các lệnh dùng trong LAB, KHÔNG chạy với vhost production:
docker compose down            # không có -v
docker volume ls               # volume của project vẫn còn
docker compose up -d           # recreate container
docker compose exec rabbitmq rabbitmq-diagnostics -q ping
docker compose exec rabbitmq rabbitmqctl list_queues \
  name type durable messages_ready
```

**Không dùng** `docker compose down -v`, `docker volume rm`, `docker system prune --volumes` hoặc xóa PVC để “thử cho sạch” nếu dữ liệu cần giữ. Dọn lab chỉ sau khi đã xác minh mọi message có thể xóa; đừng copy các lệnh hủy dữ liệu lên cluster chia sẻ.

## 6. Java Client: gửi message đã confirm rồi kiểm tra sau recreate

Ví dụ dùng `com.rabbitmq:amqp-client` (phiên bản tương thích RabbitMQ 4.4/JDK của ứng dụng), Java 17+, kết nối broker **lab trên localhost**. Code dùng account `lab_admin` được bootstrap trong Compose, nhưng trong service thật phải có account producer/consumer **riêng**, quyền tối thiểu.

### 6.1. Gửi vào durable queue

**`WritePersistentMessage.java`**

```java
package example.rabbitmq.deployment;

import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import java.nio.charset.StandardCharsets;

public final class WritePersistentMessage {
    static ConnectionFactory labFactory() {
        String secret = System.getenv("RABBITMQ_LAB_PASSWORD");
        if (secret == null || secret.isBlank()) {
            throw new IllegalArgumentException(
                    "Set RABBITMQ_LAB_PASSWORD for lab");
        }
        ConnectionFactory f = new ConnectionFactory();
        f.setHost("127.0.0.1");
        f.setPort(5672);
        f.setUsername("lab_admin");
        f.setPassword(secret);
        return f;
    }

    public static void main(String[] args) throws Exception {
        try (Connection c = labFactory().newConnection("durability-writer");
             Channel ch = c.createChannel()) {

            ch.queueDeclare("lab.persist.events", true, false, false, null);
            ch.confirmSelect();

            String eventId = "durability-lab-001";
            byte[] bytes = "{\"eventId\":\"durability-lab-001\"}"
                    .getBytes(StandardCharsets.UTF_8);

            AMQP.BasicProperties props =
                    new AMQP.BasicProperties.Builder()
                            .deliveryMode(2) // persistent
                            .contentType("application/json")
                            .messageId(eventId)
                            .build();

            // Default exchange sẽ route theo tên queue tồn tại.
            ch.basicPublish("", "lab.persist.events", props, bytes);
            ch.waitForConfirmsOrDie(5_000);
            System.out.println("CONFIRMED " + eventId);
        }
    }
}
```

Vì queue durable đã được khai báo và message persistent được xác nhận bởi broker, bài lab có cơ sở kiểm tra durability qua **shutdown sạch và recreate container trên cùng volume**. **Không được ngoại suy thành HA**: nếu host/disk chứa volume hỏng vĩnh viễn, single-node queue có thể mất dữ liệu.

### 6.2. Đọc sau khi recreate

**`ReadAfterRecreate.java`** dùng lại phương thức `labFactory()` của class phía trên; nếu viết thành file riêng, đặt class vào cùng package và để phương thức có visibility phù hợp:

```java
package example.rabbitmq.deployment;

import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.GetResponse;
import java.nio.charset.StandardCharsets;

public final class ReadAfterRecreate {
    public static void main(String[] args) throws Exception {
        try (Connection c = WritePersistentMessage
                    .labFactory().newConnection("durability-reader");
             Channel ch = c.createChannel()) {

            GetResponse delivery = ch.basicGet("lab.persist.events", false);
            if (delivery == null) {
                throw new IllegalStateException(
                        "Queue is empty: check volume, node name, routing");
            }

            String id = delivery.getProps().getMessageId();
            String json = new String(
                    delivery.getBody(), StandardCharsets.UTF_8);
            if (!"durability-lab-001".equals(id)
                    || !json.contains("durability-lab-001")) {
                ch.basicNack(
                        delivery.getEnvelope().getDeliveryTag(), false, true);
                throw new IllegalStateException(
                        "Unexpected message: " + id);
            }
            ch.basicAck(delivery.getEnvelope().getDeliveryTag(), false);
            System.out.println("RETRIEVED " + id);
        }
    }
}
```

**Chạy consumer một lần** sau khi recreate: consumer sẽ ACK và **lấy message khỏi queue**. Nếu chạy lại lần thứ hai và queue trống, đó là hành vi bình thường, không phải mất dữ liệu. Khi làm bài test lặp lại, publish một event ID mới trước mỗi lần.

### 6.3. Phân biệt bốn thứ khi kiểm tính bền vững

| Thuộc tính | Cấu hình ở đâu? | Tác dụng |
| --- | --- | --- |
| Container volume | Docker Compose mount | Lưu data qua container recreation |
| Durable queue | `queueDeclare(..., true, ...)` | Queue definition tồn tại sau restart |
| Persistent message | `deliveryMode(2)` | Gợi ý persistence theo queue semantics |
| Publisher confirm | `confirmSelect()` + `waitForConfirmsOrDie()` | Publisher biết broker đã nhận trách nhiệm |

Nếu tắt publisher confirm, message có thể chỉ mới được đưa vào network/client buffer khi ứng dụng kết thúc. Nếu dùng consumer auto-ack, message có thể bị xóa khỏi queue khi giao mà chưa được xử lý nghiệp vụ. Muốn thí nghiệm có ý nghĩa, **giữ nguyên toàn bộ bốn điều kiện**.

## 7. Quyền truy cập volume, secrets và Erlang cookie

### 7.1. Filesystem permissions

RabbitMQ container process phải có quyền đọc/ghi/tạo file trong `/var/lib/rabbitmq`. Với Docker named volume do image chính thức quản lý, cách cấu hình mặc định thường dễ hơn bind mount thư mục host. Với bind mount, UID/GID trên host, Linux user namespaces/rootless Docker, SELinux/AppArmor, NFS permissions và storage driver có thể làm broker không khởi động được.

**Không tự động `chmod -R 777` để chữa lỗi**: điều đó cho mọi user đọc/ghi data directory, bao gồm cookie bí mật và message payload. Thay vào đó, xác định UID/GID của user thực sự chạy broker, cấu hình quyền mount đúng và chỉ cấp quyền cần thiết. Với NFS/network filesystem, phải kiểm mức hỗ trợ locking/latency và khuyến nghị RabbitMQ; không chọn shared RWX volume để nhiều node ghi cùng data directory.

### 7.2. Cookie dùng làm gì?

**Erlang cookie** là shared secret để RabbitMQ nodes và CLI tools xác thực khi dùng Erlang distribution. Trong cluster, **mọi node cần cùng cookie** nhưng **mỗi node có data directory riêng**.

```text
Cluster A:
  rabbit@rmq1 -> /var/lib/rabbitmq (volume rmq1_data) -> cookie K
  rabbit@rmq2 -> /var/lib/rabbitmq (volume rmq2_data) -> cookie K
  rabbit@rmq3 -> /var/lib/rabbitmq (volume rmq3_data) -> cookie K

Không được:
  rabbit@rmq1 and rabbit@rmq2 -> cùng volume/data directory
```

Official Docker image có thể lấy `RABBITMQ_ERLANG_COOKIE` để tạo cookie file khi bootstrap. Bảo vệ cookie giống một secret **đăng nhập nội bộ cluster**, không in giá trị ra log, Git, commit hoặc gửi trong ticket. Cookie file trên Unix nên có quyền chỉ owner đọc/ghi (thường `0600`).

**Cookie không thay thế AMQP user/password hoặc mTLS.** Nó xác thực node/CLI trong Erlang distribution, không phải account cho Java Client publish/consume. Ngược lại, AMQP user có quyền admin **không thể** dùng làm cookie để một node join cluster.

### 7.3. Biến môi trường và bootstrap credentials

`RABBITMQ_DEFAULT_USER`/`RABBITMQ_DEFAULT_PASS` dùng khi **node khởi tạo database mới**. Đừng coi việc sửa password trong Compose rồi restart container có volume cũ là phương pháp **rotate user password trên node đang có dữ liệu**. Với database đã tồn tại, dùng RabbitMQ user management/API/secret rotation theo quy trình; xác minh quyền vhost và producer/consumer sau đổi.

Production nên tách:

- **Erlang cookie**: secret giữa cluster nodes/CLI.
- **AMQP application credentials**: tài khoản riêng cho mỗi service, quyền `configure/write/read` tối thiểu.
- **Management credentials**: dành cho operator, không nhúng vào source code.
- **TLS/mTLS certificates**: bảo vệ AMQP/inter-node/Management tùy listener và trust policy.
- **Backup encryption keys**: quản lý ngoài volume production, có thể khôi phục được.

`RABBITMQ_DEFAULT_PASS` và `RABBITMQ_ERLANG_COOKIE` xuất hiện dưới dạng environment variables trong ví dụ lab nhằm dễ học, **không phải mẫu production chuẩn**. Với container orchestration, dùng Secret/External Secrets, RBAC, quy trình xoay secret và kiểm tra nơi secret có thể lộ qua spec, inspect, logs, snapshots.

## 8. Docker Compose: cụm ba node, **ba volumes độc lập**

Một volume bền vững giúp **một node** giữ dữ liệu sau khi container được thay thế. Để chịu mất **một node** khi dùng quorum queues, cần cluster nhiều node với **member replication**; không thể chỉ mount cùng một volume cho ba container.

Ví dụ lab tạo ba container với hostname và Erlang node names cố định, mỗi node mount **volume riêng**. Các container sử dụng mạng Docker Compose chung, nhìn thấy hostname qua service DNS. **Chỉ sau khi chạy lệnh join** ở phần tiếp theo chúng mới là **một RabbitMQ cluster**; khởi động ba containers giống nhau **không tự tạo cluster**.

```yaml
name: rabbitmq-three-node-lab

services:
  rmq1:
    image: rabbitmq:4.4.1-management
    hostname: rmq1
    environment:
      RABBITMQ_NODENAME: rabbit@rmq1
      RABBITMQ_ERLANG_COOKIE: "${RABBITMQ_LAB_COOKIE:?set lab cluster cookie}"
      RABBITMQ_DEFAULT_USER: lab_admin
      RABBITMQ_DEFAULT_PASS: "${RABBITMQ_LAB_PASSWORD:?set lab password}"
    volumes:
      - rmq1_data:/var/lib/rabbitmq
    ports:
      - "127.0.0.1:5672:5672"
      - "127.0.0.1:15672:15672"
    stop_grace_period: 120s

  rmq2:
    image: rabbitmq:4.4.1-management
    hostname: rmq2
    environment:
      RABBITMQ_NODENAME: rabbit@rmq2
      RABBITMQ_ERLANG_COOKIE: "${RABBITMQ_LAB_COOKIE:?set lab cluster cookie}"
      RABBITMQ_DEFAULT_USER: lab_admin
      RABBITMQ_DEFAULT_PASS: "${RABBITMQ_LAB_PASSWORD:?set lab password}"
    volumes:
      - rmq2_data:/var/lib/rabbitmq
    stop_grace_period: 120s

  rmq3:
    image: rabbitmq:4.4.1-management
    hostname: rmq3
    environment:
      RABBITMQ_NODENAME: rabbit@rmq3
      RABBITMQ_ERLANG_COOKIE: "${RABBITMQ_LAB_COOKIE:?set lab cluster cookie}"
      RABBITMQ_DEFAULT_USER: lab_admin
      RABBITMQ_DEFAULT_PASS: "${RABBITMQ_LAB_PASSWORD:?set lab password}"
    volumes:
      - rmq3_data:/var/lib/rabbitmq
    stop_grace_period: 120s

volumes:
  rmq1_data:
  rmq2_data:
  rmq3_data:
```

**Lưu ý giới hạn môi trường:** Ba container trên **một Docker host** có ba data directories tách biệt nhưng vẫn **chung host, nguồn điện, Docker daemon và storage backend**. Nếu host hỏng, cả ba node có thể cùng mất; bố trí này chỉ dành cho **cluster formation và failover process lab**, không chứng minh chống mất một rack/AZ. Production cần nhiều hosts/AZ thật.

### 8.1. Bootstrap với cookie và mật khẩu lab

```bash
# Tạo hai giá trị ngẫu nhiên độc lập bằng secret manager hoặc
# bộ sinh ngẫu nhiên được phê duyệt; không dùng ví dụ cố định.
export RABBITMQ_LAB_COOKIE='INSERT_RANDOM_ALPHANUMERIC_LAB_COOKIE'
export RABBITMQ_LAB_PASSWORD='INSERT_RANDOM_LAB_PASSWORD'

docker compose up -d
docker compose ps

# Kiểm từng node khởi động:
docker compose exec rmq1 rabbitmq-diagnostics -q ping
docker compose exec rmq2 rabbitmq-diagnostics -q ping
docker compose exec rmq3 rabbitmq-diagnostics -q ping
```

Thay chuỗi placeholder bằng secret lab thực trước khi chạy. Sau khi đã bootstrap node và cookie file tồn tại trong volume, **không thay RABBITMQ_LAB_COOKIE tùy tiện** khi recreate; phải duy trì cùng secret. Việc đồng thời sửa cookie, xóa volume và reset node có thể khiến cluster không còn kết nối tới dữ liệu cũ.

**Bảo mật terminal:** Các lệnh `export` được đưa ra để minh họa cơ chế. Không gõ giá trị production vào shell history, không xuất `docker compose config` lên log công khai và không in cookie để debug. Production dùng Secret/kho khóa an toàn và cơ chế cấp phát được kiểm soát.

### 8.2. Join hai node **mới, chưa có dữ liệu nghiệp vụ**

RabbitMQ 4.4 hỗ trợ `rabbitmqctl join_cluster` khi node vẫn đang chạy; bắt đầu từ RabbitMQ 4.1 không còn bắt buộc `stop_app` + `reset` thủ công trước khi join. **Join sẽ chuẩn bị/reset node đang join và không giữ data riêng của nó**, vì vậy **chỉ chạy với rmq2/rmq3 còn mới/rỗng**, không dùng để khôi phục bừa một node cũ có messages.

```bash
# Chỉ trên cluster LAB mới tạo, chưa publish dữ liệu vào rmq2/rmq3:
docker compose exec rmq2 rabbitmqctl join_cluster rabbit@rmq1
docker compose exec rmq3 rabbitmqctl join_cluster rabbit@rmq1

# Kiểm tra cả ba node thuộc CÙNG một cluster:
docker compose exec rmq1 rabbitmqctl cluster_status
docker compose exec rmq2 rabbitmqctl cluster_status
docker compose exec rmq3 rabbitmqctl cluster_status
```

Nếu `join_cluster` lỗi, **không** chạy `reset`/`force_reset` ngẫu nhiên: kiểm DNS hostname, Erlang cookie, port 4369/25672 nội mạng, firewall, feature compatibility và broker logs. Tài liệu chính thức dành cho trường hợp production khuyến nghị **automated peer discovery**, không tự chạy manual join trong mọi rollout. <https://www.rabbitmq.com/docs/clustering>

### 8.3. Kiểm tra không dùng một volume cho cả ba node

```bash
docker compose exec rmq1 rabbitmq-diagnostics status
docker compose exec rmq2 rabbitmq-diagnostics status
docker compose exec rmq3 rabbitmq-diagnostics status

# Đối chiếu ba mounts; Source/Name phải KHÁC nhau:
docker inspect rabbitmq-three-node-lab-rmq1-1 --format '{{json .Mounts}}'
docker inspect rabbitmq-three-node-lab-rmq2-1 --format '{{json .Mounts}}'
docker inspect rabbitmq-three-node-lab-rmq3-1 --format '{{json .Mounts}}'
```

Tên container `...-rmq1-1` chỉ là **tên Compose thường sinh**, có thể khác nếu project/Compose version đổi. Kiểm `docker compose ps -q rmq1` hoặc `docker compose ps` để lấy đúng container ID thay vì giả định tên. Mục tiêu là ba mounted volumes khác nhau và ba Erlang nodenames khác nhau.

### 8.4. Thử quorum queue trong cluster lab

Tại đây nên dùng Java Client khai báo queue:

```java
import java.util.Map;

channel.queueDeclare(
    "lab.cluster.orders",
    true, false, false,
    Map.of(
        "x-queue-type", "quorum",
        "x-quorum-initial-group-size", 3));
```

Kiểm thành viên bằng:

```bash
docker compose exec rmq1 rabbitmq-queues \
  quorum_status --vhost / lab.cluster.orders
```

Với ba member trên ba nodes khác nhau, quorum queue có thể tiếp tục hoạt động khi **mất một node** (còn đa số 2/3), nhưng chỉ nếu network và data còn lại khỏe, ứng dụng có reconnect và publisher confirms. Một classic queue một bản sao **không** tự được nhân bản qua cluster chỉ vì có ba nodes.

**Đừng chọn volume chung để “truy cập message ở cả ba node”.** Quorum queue dùng Raft replication qua **network và disk riêng trên từng node**, không phải shared filesystem. Mọi node cần quyền truy cập DNS của nhau nhưng **không chia sẻ data directory**.

## 9. Erlang node name, DNS và cookie khi cluster chạy container

Trong RabbitMQ, tên node thường có dạng:

```text
RABBITMQ_NODENAME = rabbit@rmq1
         prefix       hostname
```

Tên node phải **duy nhất** trong cluster và phần hostname phải resolve đúng từ những nodes khác. Một tên như `rabbit@rmq1` không phải địa chỉ client tự động có thể dùng từ laptop: đó là tên Erlang node trong **mạng nội bộ cluster**.

### 9.1. Shortnames và longnames

| Cấu hình | Ví dụ | Lưu ý |
| --- | --- | --- |
| Shortnames (mặc định) | `rabbit@rmq1` | Hostname ngắn, phù hợp Docker Compose lab |
| Longnames | `rabbit@rmq1.messaging.svc.cluster.local` | Cần `RABBITMQ_USE_LONGNAME=true` và DNS FQDN nhất quán |
| Không nhất quán | Node dùng FQDN, CLI chạy shortname | Có thể gây lỗi `nodedown`/CLI không kết nối |

Không đổi shortname sang longname **trực tiếp trên volume cũ** như thể chỉ đổi cách hiển thị. Đó là **thay đổi node identity**, liên quan khôi phục data và cluster membership. RabbitMQ tài liệu không xem đổi short↔longname là thao tác restart đơn giản.

### 9.2. Các cổng cần lưu ý

| Port (mặc định) | Mục đích | Có cần public Internet? |
| ---: | --- | --- |
| `5672` | Client AMQP 0-9-1 không TLS | Không; lab có thể bind localhost |
| `5671` | Client AMQP TLS nếu cấu hình | Không; hạn chế network cho ứng dụng |
| `15672` | Management UI/API (HTTP nếu bật) | **Không**; chỉ quản trị được phép |
| `4369` | Erlang Port Mapper Daemon (EPMD) | Không; chỉ giữa các nodes/CLI |
| `25672` | Erlang distribution/inter-node traffic mặc định | Không; chỉ nodes trong cluster |
| `15692` | Prometheus exporter khi bật plugin | Không; chỉ monitoring |

Nếu dùng Docker Compose bridge network, các container cùng project thường thấy nhau qua service names và có thể liên lạc inter-node qua cổng nội mạng mà không cần publish tất cả ports ra host. Nếu chạy nhiều hosts, phải mở đúng đường nội bộ và cấu hình TLS/erlang distribution, firewall và DNS theo network thực tế.

### 9.3. Chẩn đoán name resolution và cookie

```bash
# Trên rmq1, kiểm nội bộ với hostname rmq2:
docker compose exec rmq1 rabbitmq-diagnostics \
  resolve_hostname rmq2

# Kiểm thông tin cookie FILE nhưng KHÔNG in cookie value:
docker compose exec rmq1 rabbitmq-diagnostics \
  erlang_cookie_sources

# Xem các node và network partitions:
docker compose exec rmq1 rabbitmqctl cluster_status
```

Nếu cookie khác nhau, CLI hoặc cluster join có thể thất bại dù TCP port đang mở. Nếu hostname không resolve đúng, các node không giao tiếp được mặc dù có cùng cookie. **Phân biệt ba tầng lỗi: DNS/TCP, Erlang authentication cookie, và RabbitMQ cluster membership**.

### 9.4. Peer discovery: node mới khác node quay lại

**New blank node** có data directory chưa khởi tạo có thể dùng một peer discovery backend (config-file, DNS, Kubernetes plugin, Consul, …) để tìm cluster và join. **Existing cluster member** đã có database/cluster membership trong volume thường dùng thông tin peer đã ghi để rejoin; nó không mặc định chạy lại quy trình peer discovery như một node hoàn toàn mới.

Đây là lý do không nên coi việc xóa PVC để “khởi động sạch và discover lại” là cách sửa lỗi cluster: xóa PVC biến node cũ thành node trống, có thể mất quorum member data và tạo **mâu thuẫn giữa cluster membership cũ với node mới**. Trước khi xử lý mất node cần biết đó là **temporary outage** hay **permanent replacement**.

Tài liệu RabbitMQ peer discovery 4.1+ còn quy định trên Kubernetes, Pod có ordinal thấp nhất thường được chọn làm seed trong **lần hình thành cluster mới**, nhưng việc này không có nghĩa Pod-0 là một “master” duy nhất vĩnh viễn. Khi cluster đã hình thành, mọi node là peer; quorum queues có leader **riêng cho từng queue**. <https://www.rabbitmq.com/docs/cluster-formation>

## 10. Kubernetes: vì sao nên dùng RabbitMQ Cluster Operator?

Tự tạo một `Deployment replicas: 3` cho RabbitMQ **không đủ**. Deployment Pod names không đảm bảo định danh ổn định như StatefulSet; nhiều replica có thể vô tình dùng sai PVC hoặc không join thành một cluster. RabbitMQ cần **node name, data volume, Erlang cookie, hostname resolution, peer discovery và thứ tự maintenance** được quản lý đồng bộ.

RabbitMQ **Cluster Operator** là hướng triển khai được RabbitMQ khuyến nghị trên Kubernetes. Nó tạo và quản lý các tài nguyên tương ứng (StatefulSet, Services, Secrets/ConfigMaps và PVC) theo `RabbitmqCluster` custom resource, đồng thời hỗ trợ cấu hình cluster formation và vòng đời Pod.

### 10.1. Ví dụ RabbitmqCluster CRD với persistence

Giả sử namespace `messaging` đã được tạo, RabbitMQ Cluster Operator tương thích đã được cài, và cluster Kubernetes có StorageClass `fast-zonal` thực sự tồn tại. File minh họa `rabbitmqcluster.yaml`:

```yaml
apiVersion: rabbitmq.com/v1beta1
kind: RabbitmqCluster
metadata:
  name: orders-rmq
  namespace: messaging
spec:
  replicas: 3
  image: rabbitmq:4.4.1-management
  persistence:
    storageClassName: fast-zonal
    storage: 100Gi
  resources:
    requests:
      cpu: "1000m"
      memory: 2Gi
    limits:
      cpu: "2000m"
      memory: 4Gi
```

**Đây là ví dụ cú pháp** chứ không phải cấu hình tài nguyên được khuyến nghị cho mọi production. Chọn image theo compatibility matrix của **Operator version** và pin digest đã thẩm định. `fast-zonal` chỉ là **tên StorageClass giả**; thay bằng tên hiện có và kiểm zone/volume binding. `100Gi`, `2Gi`, `4Gi` là giá trị minh họa, phải tính từ rate/payload/backlog/quorum replication/alarms và workload thật.

Theo tài liệu Operator, `spec.persistence.storageClassName` không bắt buộc nếu Kubernetes đã có default StorageClass; khi **không có default** thì phải đặt rõ nếu muốn PVC được cấp phát. `spec.persistence.storage` mặc định là `10Gi`, **không đủ căn cứ cho production** nếu chưa tính nhu cầu. Giá trị `storage: 0` được hỗ trợ cho **môi trường test không cần persistence**; tuyệt đối không áp dụng lên broker đang giữ dữ liệu cần bảo toàn.

### 10.2. Triển khai và quan sát đối tượng

```bash
# Chỉ chạy trong cluster Kubernetes LAB đã cài Cluster Operator.
kubectl apply -f rabbitmqcluster.yaml

kubectl get rabbitmqclusters -n messaging
kubectl describe rabbitmqcluster orders-rmq -n messaging
kubectl get pods -n messaging -o wide
kubectl get statefulsets -n messaging
kubectl get pvc -n messaging
kubectl get pv
kubectl get services -n messaging
```

**Bộ câu hỏi sau deploy:**

1. Có đủ **ba RabbitMQ Pods** và mỗi Pod sẵn sàng không?
2. Có đủ **ba PVC riêng** với trạng thái `Bound` không? StorageClass và zone có đúng không?
3. StatefulSet/Operator có tạo tên Pod ổn định và peer discovery đúng không?
4. `rabbitmqctl cluster_status` bên trong Pod có thấy ba RabbitMQ **node names khác nhau** thuộc cùng cluster không?
5. Một quorum queue 3-member có **member thực ở ba nodes** không?
6. NetworkPolicies cho AMQP, Erlang distribution, DNS và monitoring có đúng không?
7. Cluster có PodDisruptionBudget/rolling orchestration để **không tự nguyện đuổi quá nhiều Pods cùng lúc** không?

Nếu Pods ở trạng thái `Pending`, trước tiên kiểm `kubectl describe pod` và PVC events, scheduler reasons, StorageClass, CPU/memory requests và zone topology. Không xóa PVC để “ép Pod lên lại” khi chưa biết dữ liệu nằm ở đâu.

### 10.3. Operator quản lý một số cấu hình không nên tự override

Cluster Operator thường quyết định container entrypoint, nodename, cookie, peer discovery, Service DNS và nhiều giới hạn lifecycle. **Đừng chồng thêm `RABBITMQ_NODENAME` hoặc mount `/var/lib/rabbitmq` tùy ý** vào Pod template của Operator nếu không có hướng dẫn rõ cho phiên bản đang dùng. Cấu hình bổ sung nên thông qua **các trường CRD được hỗ trợ** thay vì sửa trực tiếp StatefulSet rồi bị reconcile ghi đè.

Khi nâng cấp image/version, có thể phát sinh thay đổi format disk metadata, feature flags và dependency Erlang/OTP. Dùng quy trình upgrade Operator và RabbitMQ chính thức, không sửa `spec.image` sang một version tùy ý giữa khi cluster còn degraded.

## 11. StatefulSet, headless Service và PVC tạo danh tính ổn định như thế nào?

Ngay cả khi để Cluster Operator quản trị, kỹ sư vẫn cần hiểu các khái niệm Kubernetes vì chúng giải thích phần lớn sự cố recovery.

```mermaid
flowchart TB
    subgraph K8S["Kubernetes namespace: messaging"]
      HS["Headless Service<br/>DNS cho từng Pod"]
      STS["StatefulSet / Operator<br/>desired replicas = 3"]
      P0["Pod ordinal 0<br/>node rabbit@...-0"]
      P1["Pod ordinal 1<br/>node rabbit@...-1"]
      P2["Pod ordinal 2<br/>node rabbit@...-2"]
      V0[("PVC data-0<br/>PV riêng")]
      V1[("PVC data-1<br/>PV riêng")]
      V2[("PVC data-2<br/>PV riêng")]
    end
    STS --> P0 & P1 & P2
    HS -. "stable Pod DNS" .-> P0 & P1 & P2
    P0 --> V0
    P1 --> V1
    P2 --> V2
```

### 11.1. Pod name ổn định không có nghĩa Pod UID/IP không đổi

StatefulSet có các Pod ordinals ổn định (ví dụ `rmq-0`, `rmq-1`, `rmq-2`). Khi `rmq-1` bị thay, **Pod UID và IP thường đổi**, nhưng name/ordinal và Pod DNS theo headless Service có thể được tái sử dụng. Điều này cho phép RabbitMQ node quay lại với cùng nodename và đúng PVC.

Ví dụ FQDN **giả định**:

```text
rmq-1.rmq-headless.messaging.svc.cluster.local
```

Nếu dùng FQDN làm Erlang nodename, cấu hình `RABBITMQ_USE_LONGNAME=true` phải nhất quán cả broker lẫn CLI tools. **Tên headless Service thực tế do Operator/manifest sinh**; kiểm `kubectl get svc`, không copy FQDN ví dụ rồi cho là tồn tại.

### 11.2. PVC khác PV và container filesystem

| Đối tượng | Vai trò | Khi Pod bị thay |
| --- | --- | --- |
| Pod/container writable layer | Dữ liệu tạm trong container | Có thể biến mất |
| `volumeMounts` tới PVC | Đường container truy cập data | Được mount lại nếu PVC còn |
| PVC | Yêu cầu lưu trữ gắn với Pod/node identity | Thường tồn tại độc lập Pod |
| PV | Volume thực tế được provision | Tùy StorageClass/reclaim/retention policy |
| StorageClass | Cách cấp phát và topology/zone constraints | Ảnh hưởng Pod scheduling và khả năng mount |
| VolumeSnapshot/backup | Bản sao phục hồi có kiểm soát | Chỉ có ích nếu nhất quán, khôi phục được |

**Không giả định “delete StatefulSet vẫn giữ PVC” trong mọi cấu hình**: Kubernetes có `persistentVolumeClaimRetentionPolicy`, StorageClass reclamation và Operator lifecycle có thể quyết định giữ hoặc xóa khi scale/delete. Trước thao tác destructive, đọc effective policy và sao lưu theo quy trình.

### 11.3. Một volume cho mỗi RabbitMQ node — không dùng RWX shared data

RabbitMQ node cần **data directory riêng**. Nhiều Pod dùng chung một ReadWriteMany directory để “chia sẻ queue” là thiết kế sai, có thể hỏng data/cluster state và tạo single point of failure. Quorum queues chia sẻ dữ liệu qua **giao thức Raft giữa member replicas**, không qua việc cùng ghi lên một thư mục.

Với zonal block volumes, một Pod có thể không mount lại cùng PVC trên AZ khác ngay khi AZ đang gặp sự cố. Vì vậy, tính khả dụng khi mất một AZ phải dựa trên **replicas đã có tại AZ còn lại**, không dựa trên hy vọng Kubernetes chuyển PV từ AZ bị mất sang AZ khác.

### 11.4. Scheduling theo node/rack/AZ

Nếu yêu cầu chống mất một host hoặc AZ:

- Dùng scheduling/anti-affinity để tránh các RabbitMQ Pods cùng một physical host.
- Dùng topology spread theo `topology.kubernetes.io/zone` để trải Pods qua các AZ thật, nếu hạ tầng có đủ.
- Xác minh StorageClass gắn PVC vào AZ tương thích với Pod scheduler; cân nhắc `WaitForFirstConsumer` nếu phù hợp cloud provisioner.
- Kiểm quorum queue **member placement** thực tế; Pods trải đúng AZ nhưng một quorum queue vẫn có thể đặt nhiều members trong cùng AZ nếu thuật toán/chính sách không nhận biết zone.
- Với RabbitMQ 4.4, có thể dùng **node tags** và `quorum_queue.member_placement_tag`/policy `member-placement-tag` cho AZ-aware quorum member placement, nhưng phải kiểm CRD/Operator hỗ trợ cấu hình và node tags đúng zone thật.

Không tự coi cụm ba Pod trên ba container ở một Docker host là cluster chống AZ outage. Tài liệu phải phân biệt **logical topology** và **physical failure domains**.

## 12. Khi cluster Pod/node restart: thứ gì phục hồi từ đâu?

```mermaid
flowchart TD
    RESTART["RabbitMQ container/Pod restart"] --> DISK{"PVC/volume cũ còn<br/>và mount đúng?"}
    DISK -->|"Không"| NEW["Blank node / mất node-local state"]
    DISK -->|"Có"| NAME{"Node name<br/>đúng tên cũ?"}
    NAME -->|"Không"| WRONG["Định danh không khớp<br/>có thể tạo DB mới / rejoin lỗi"]
    NAME -->|"Có"| COOKIE{"Cookie, image version,<br/>permissions đúng?"}
    COOKIE -->|"Không"| ERROR["Startup / CLI / cluster join fail"]
    COOKIE -->|"Có"| PEER{"Có thể liên hệ cluster peers?"}
    PEER -->|"Có"| RECOVER["Rejoin cluster cũ<br/>replay/catch-up replication"]
    PEER -->|"Không"| WAIT["Chờ/retry peer connectivity<br/>không reset/xóa PVC vội"]
```

### 12.1. Data còn nhưng Pod không Running?

Một PV còn dữ liệu **không bảo đảm broker khởi động**: có thể thiếu volume permissions, disk bị corrupt, image incompatible, node name khác, cookie không đúng, DNS/port bị chặn hoặc cluster peer đang down. Trạng thái Kubernetes `Running` cũng **không chứng minh quorum queue đã có quorum**.

Các bước kiểm tra:

```bash
kubectl get pods,pvc -n messaging -o wide
kubectl describe pod POD_NAME -n messaging
kubectl logs POD_NAME -n messaging
kubectl get events -n messaging --sort-by=.metadata.creationTimestamp
```

Khi Pod chạy đủ để dùng RabbitMQ CLI:

```bash
kubectl exec -n messaging POD_NAME -- rabbitmq-diagnostics status
kubectl exec -n messaging POD_NAME -- rabbitmqctl cluster_status
```

Thay `POD_NAME` bằng tên thực. Không chạy `kubectl delete pvc` hoặc `rabbitmqctl reset` để chữa một lỗi permission/hostname trước khi đánh giá **message/cluster data còn có thể khôi phục**.

### 12.2. Quorum queues và failure budget

| Quorum queue members | Majority cần | Có thể mất tối đa |
| ---: | ---: | ---: |
| 1 | 1 | 0 |
| 2 | 2 | 0 |
| 3 | 2 | 1 |
| 5 | 3 | 2 |

Một cluster có ba RabbitMQ Pods **không có nghĩa mỗi queue có ba member**. Quorum queue group size là thông số **của từng queue** và cần kiểm tra bằng `rabbitmq-queues quorum_status`. Khi một member mất, broker có thể tiếp tục nếu hai member còn lại khỏe; khi hai member mất, queue ba member **không còn đa số**.

Quorum queue có thể còn committed messages trên các thành viên khác và replay/catch-up khi member cũ quay lại. Tuy nhiên, **thêm một container trống** không tự tạo thành viên mới và không tự thay thế một member đã mất ở cấp queue. Cần quan sát membership và dùng cơ chế quản trị member/reconciliation theo phiên bản RabbitMQ và runbook.

### 12.3. Classic queues và single-node durability

RabbitMQ 4.x classic queues không có cơ chế classic mirrored queues cũ. Một classic queue trên node A có thể được lưu trong volume A, nhưng **không tự có bản sao trên B/C**. Một cluster ba nodes và ba PVC vẫn có thể mất **classic queue messages** nếu node A/volume A hỏng vĩnh viễn.

Tùy yêu cầu:

- Queue bền vững nhưng chấp nhận **single-node failure data risk**: classic queue có thể phù hợp.
- Queue cần **node-failure tolerance**: cân nhắc quorum queue với member placement độc lập và publisher confirms.
- Log lớn/stream replay: cân nhắc RabbitMQ Streams với replication/retention phù hợp, không mặc định dùng classic/quorum thay stream.

Với mọi loại queue, volume persistence **không tự tạo backup** hoặc đảm bảo retention vô hạn. Quorum replication cũng không bảo vệ khỏi xóa queue nhầm, quyền admin bị lạm dụng hoặc lỗi ứng dụng publish sai routing key.

## 13. Startup, readiness, liveness và graceful shutdown

Một container có process đang chạy chưa chắc RabbitMQ đã sẵn sàng nhận message. Khởi động từ volume có backlog/queue metadata lớn có thể cần thời gian; cluster đang chờ peer hoặc quorum election cũng có thể làm AMQP client chưa dùng được.

### 13.1. Phân biệt những health checks

| Cấp kiểm tra | Lệnh hoặc phép thử | Nó xác nhận gì? | Điều không chứng minh |
| --- | --- | --- | --- |
| Process/Erlang VM | `rabbitmq-diagnostics -q ping` | Erlang runtime/CLI trả lời | Queue đã có quorum, AMQP usable |
| RabbitMQ application | `rabbitmq-diagnostics -q check_running` | RabbitMQ app đang chạy, không bị stop/paused | Không có resource alarm |
| Local alarms | `rabbitmq-diagnostics -q check_local_alarms` | Node không có memory/disk alarm local | Mọi cluster peers/queues đều khỏe |
| Node TCP listener | `rabbitmq-diagnostics listeners` | Port listener được mở | Credentials và routing hoạt động |
| Cluster view | `rabbitmqctl cluster_status` | Nodes/running peers và partitions theo node nhìn thấy | Mọi queue riêng lẻ đều có majority |
| Quorum queue | `rabbitmq-queues quorum_status --vhost ... ...` | Leader/members của queue cụ thể | Ứng dụng đã xử lý message |
| End-to-end synthetic publish | Java publisher confirm + consumer check | Đường nghiệp vụ đang nhận/chạy theo test | Không bảo đảm mọi event thật đã thành công |

### 13.2. Liveness nên **nhẹ** để tránh restart loop

Trong Kubernetes, liveness có nhiệm vụ khởi động lại container khi không thể phục hồi. Nếu liveness dùng điều kiện quá nghiêm, một node đang memory/disk alarm hoặc đang chờ cluster peer có thể bị restart liên tục, **làm vấn đề quorum tệ hơn**.

Hướng thiết kế:

- **Startup probe:** cho broker đủ thời gian boot từ PVC, khôi phục schema và chờ peer khi cần.
- **Liveness:** kiểm VM/process còn phản hồi, có timeout/threshold đủ rộng; đừng vì một queue thiếu quorum tạm thời mà giết process ngay.
- **Readiness:** kiểm RabbitMQ app đã chạy và điều kiện node sẵn sàng phục vụ; có thể thêm local alarm/AMQP port connectivity tùy traffic policy.
- **Cluster/queue availability:** dùng monitoring và alerts độc lập, không ép mọi cảnh báo của cluster thành liveness failure của **từng node**.

RabbitMQ khuyến nghị health checks tăng dần mức chuyên sâu; những kiểm tra phức tạp có thể tạo false positives dưới tải cao. Không dùng lệnh legacy `rabbitmq-diagnostics node_health_check` như health check chính: tài liệu coi nó là API lỗi thời và có thể là no-op.

### 13.3. Graceful shutdown

Khi container nhận SIGTERM, broker cần thời gian đóng connections/channels, hoàn thành các thao tác có thể, cập nhật cluster state và dừng Erlang runtime. Nếu `terminationGracePeriodSeconds` hoặc Compose `stop_grace_period` quá ngắn, runtime có thể bị SIGKILL trước khi tắt sạch.

**Ví dụ Kubernetes:** `terminationGracePeriodSeconds: 120` chỉ là một giá trị lab; với data size/replication và I/O lớn cần điều chỉnh có quan sát. Không đồng nghĩa tất cả queues đều được drain hết trong 120 giây.

Khi làm maintenance một RabbitMQ node đã vào cluster, nên kiểm:

```bash
# Trên node định dừng: lệnh trả non-zero nếu node đang
# quorum-critical cho queue/stream hoặc thành phần cần majority.
rabbitmq-diagnostics check_if_node_is_quorum_critical

# Nếu dùng công cụ upgrade và runbook chính thức:
rabbitmq-upgrade await_online_quorum_plus_one
```

Lệnh `check_if_node_is_quorum_critical` chỉ là kiểm trước maintenance, không thay giám sát runtime: sau lúc kiểm có thể phát sinh lỗi khác. Operator Kubernetes thường đã tích hợp `await_online_quorum_plus_one` vào preStop hook; **không tự thay thế hook mà không hiểu cơ chế sẵn có**.

### 13.4. Client Java/Spring AMQP phải biết reconnect

Ngay cả khi quorum queue còn 2/3, ứng dụng đang kết nối trực tiếp node bị dừng có thể thấy TCP connection closed và channel bị hủy. Java Client hỗ trợ automatic connection/topology recovery; Spring AMQP có CachingConnectionFactory/listener container tự quản lý connection/recovery theo cấu hình.

Nhưng **publisher confirms đang pending** tại thời điểm đứt kết nối có thể trở thành **UNKNOWN**. Không được kết luận message chắc chắn mất rồi xóa event ID; retry với idempotent consumer/outbox. Consumer chưa ACK có thể được redeliver khi channel đóng, nên handler phải chống xử lý trùng.

## 14. Rolling upgrade mà không phá volume và quorum

Trong Docker/Kubernetes, nâng phiên bản thường là **thay image container**, nhưng RabbitMQ còn thay đổi disk schema, feature flags và interoperability giữa các node. Một lần pull/replace image đồng loạt trên cluster production **không phải** quy trình rolling upgrade an toàn.

### 14.1. Checklist trước khi nâng cấp

1. Xác nhận **upgrade path được hỗ trợ** từ RabbitMQ version nguồn đến đích; xem release notes, feature flags và Erlang/OTP compatibility. Ví dụ RabbitMQ 4.1.x không thể giả định rolling trực tiếp sang 4.4.x; tài liệu hiện hành yêu cầu đi qua đường upgrade được hỗ trợ.
2. Kiểm image digest, storage format, plugins và config keys không bị loại bỏ.
3. Xuất definitions và chuẩn bị **backup/recovery plan** phù hợp loại queue; diễn tập restore.
4. Kiểm mọi nodes đang khỏe, không có disk/memory alarms, partitions hoặc quorum queue thiếu member/quorum.
5. Đảm bảo **client reconnect/publisher confirm retry** đã được thử trong staging.
6. Xác định thời gian maintenance, on-call, rollback giới hạn và SLO/RTO/RPO.
7. Thực hiện precheck `check_if_node_is_quorum_critical` cho node sắp dừng.

### 14.2. Quy trình rolling tổng quát

```mermaid
flowchart TD
    BASE["All cluster members healthy"] --> SAFE{"Node N không quorum-critical?"}
    SAFE -->|"Không"| STOP["Dừng rollout, phục hồi member/cluster"]
    SAFE -->|"Có"| DRAIN["Quorum-safe drain / stop N"]
    DRAIN --> RECREATE["Recreate N với image được duyệt<br/>giữ nodename + PVC/volume N"]
    RECREATE --> READY{"N chạy lại, rejoin,<br/>members catch up?"}
    READY -->|"Không"| HOLD["Không tiến sang node tiếp theo<br/>điều tra/khôi phục"]
    READY -->|"Có"| CHECK["Verify confirms, alarms,<br/>queue health, app traffic"]
    CHECK --> NEXT{"Còn node nào cần upgrade?"}
    NEXT -->|"Có"| SAFE
    NEXT -->|"Không"| DONE["Post-upgrade checks & leader balancing"]
```

**Không dừng hai node quorum ba members cùng lúc** nếu yêu cầu vẫn phục vụ trong upgrade. Thay đổi một node, đợi member đồng bộ và xác nhận SLO rồi mới thay node kế tiếp. Nếu có cluster topology gồm nhiều queues với membership khác nhau, precheck phải được thực hiện theo **những queues thực tế trên node**.

### 14.3. Quorum queue leader và tải sau rollout

Việc dừng node có thể làm leader chuyển sang member khác; node còn lại chịu nhiều confirm/disk/network load hơn. Khi node quay lại, replication catch-up có thể tiếp tục dùng disk/network. Sau khi các member khỏe, có thể cân bằng lại leaders bằng công cụ được phiên bản hỗ trợ, nhưng **leader rebalance không thay đổi member placement giữa AZ**.

Giám sát:

- Published/confirmed rate, p95/p99 publisher confirm latency.
- Consumer deliveries/ack, redelivery rate và DLQ.
- Quorum queue leader/member state, replication catch-up.
- Disk free, filesystem latency, memory/CPU, inter-node network.
- Connection recovery errors và in-flight publisher confirms UNKNOWN.

### 14.4. Không coi rollback image là luôn an toàn

RabbitMQ có thể cập nhật on-disk metadata và feature flags sau upgrade. **Downgrade bằng cách đổi image về bản cũ** có thể không được hỗ trợ, ngay cả khi volume còn nguyên. Khi upgrade fail, làm theo rollback/recovery path được RabbitMQ hỗ trợ hoặc restore backup tương thích; đừng tự ép mount data format mới vào RabbitMQ phiên bản cũ.

**Điểm dừng:** Nếu một node không trở lại cluster, quorum-critical precheck fail, disk alarm hoặc publisher confirm failure tăng bất thường, **dừng rolling rollout**. Không tiếp tục vì Kubernetes báo 2/3 Pods Running mà không kiểm queue majority và business flow.

## 15. Backup, restore và disaster recovery: persistence chưa phải backup

Một named volume có thể sống qua container recreation nhưng vẫn mất khi host disk bị xóa, data corruption, cloud volume bị delete, tài khoản admin xóa queue hoặc một thao tác `down -v` nhầm. Do đó cần tách:

1. **Replicated high availability** cho lỗi node tạm thời: quorum queues/streams trên nhiều nodes.
2. **Backup/restore** cho lỗi mất dữ liệu/nhầm thao tác hoặc cần phục hồi điểm trong quá khứ.
3. **Disaster recovery** cho lỗi AZ/region và dependency chung, với RPO/RTO đã chốt.

### 15.1. Backup definitions khác backup messages

**Definitions** bao gồm vhosts, users, permissions, exchanges, queues, bindings, policies và nhiều runtime parameters. Export definitions **không bao gồm queue message payloads**.

Ví dụ trên broker lab:

```bash
# Tạo JSON definitions trong container chạy RabbitMQ.
docker compose exec rabbitmq \
  rabbitmqctl export_definitions /tmp/lab-definitions.json

# Copy ra thư mục quản lý backup trên host LAB.
docker compose cp rabbitmq:/tmp/lab-definitions.json ./lab-definitions.json
```

Đây là ví dụ khi service trong Compose một node tên `rabbitmq`; trong Compose ba node cần dùng tên service `rmq1`/`rmq2`/`rmq3` phù hợp. File definitions có thể chứa **password hashes và cấu hình nhạy cảm**, cần encryption/access controls/retention; không upload bừa vào Git hoặc artifact store công khai.

Để import definitions vào **môi trường phục hồi đã được chuẩn bị**, RabbitMQ hỗ trợ `rabbitmqctl import_definitions /path/to/file.json` hoặc Management HTTP API. Không import vào production live cluster khi chưa có kế hoạch xử lý resource conflicts/permissions; import definitions không tạo lại message payloads.

### 15.2. Backup message store cần trạng thái nhất quán

Để backup **node data directory** (bao gồm messages), tài liệu RabbitMQ khuyến nghị **dừng node** trước khi copy thủ công; sao chép live directory khi queue đang ghi có thể tạo snapshot không nhất quán. Với replicated queues, cần một **cluster-consistent backup plan** thay vì chỉ snapshot từng node tùy thời điểm rồi gộp lại.

**Không có lệnh copy Docker volume khi broker đang chạy nào mặc nhiên tạo backup nhất quán.** Những tình huống như crash-consistent snapshots, coordinated quiescence, storage-level snapshots hoặc disaster recovery tool cần đánh giá riêng theo queue type và phương thức restore được hỗ trợ.

### 15.3. Khi restore lại node từ backup

Những điều kiện cần đồng thời đúng:

| Điều kiện | Vì sao cần |
| --- | --- |
| Node name khớp node backup gốc | Metadata và data dir của node được định danh theo tên |
| RabbitMQ/Erlang version tương thích | Không phải on-disk format nào cũng đọc được bằng version cũ |
| Backup definitions + messages nhất quán | Message store thiếu definitions có thể không load đúng |
| Erlang cookie có thể truy cập, đúng cluster context | CLI/peer authentication khi khởi động |
| Storage permissions đúng | Broker có quyền đọc/ghi Mnesia/message store |
| Cluster membership/quorum recovery có kế hoạch | Không tự join thành cluster mới trái với metadata cũ |
| Hostname/DNS điều hướng đúng | Node peers tìm được nhau |

Khi khôi phục từ data backup, RabbitMQ khuyến nghị dùng **chính xác node name cũ**. Với quorum queues và streams, **node renaming không được hỗ trợ** trong quy trình restore. Đây là khác biệt lớn so với service stateless nơi tên Pod/container tùy ý có thể đổi.

### 15.4. Kiểm chứng restore bằng dữ liệu, không chỉ Pod Running

Diễn tập restore vào môi trường test tách biệt:

1. Xác nhận Pod/container khởi động với node name dự kiến và mounted backup volume.
2. Kiểm definitions: exchanges, queues, bindings, users/vhosts/permissions.
3. Kiểm queue messages có những **eventId đã lưu** trong phạm vi RPO.
4. Publish mới bằng confirms, consume bằng manual ack và quan sát redelivery.
5. Kiểm quorum queue leaders/member health nếu restore một cluster.
6. Đo thời gian restore và ứng dụng trở lại phục vụ — đó mới là RTO quan sát được.

**Không dùng dữ liệu nhạy cảm thật** trong lớp học; dùng event fixtures không có PII. Không coi backup “có file” là backup đủ tốt nếu chưa từng thực hiện restore drill.

## 16. Monitoring dành riêng cho container và persistent storage

Để phát hiện sớm node đổi identity, mount nhầm PVC, disk đầy hoặc thiếu quorum, dashboard cần kết hợp RabbitMQ, Kubernetes/Docker và storage metrics.

| Nhóm metric | Điều cần theo dõi | Tín hiệu bất thường |
| --- | --- | --- |
| Node identity | Node name và cluster membership thay đổi ngoài kế hoạch | Node cũ không xuất hiện, một `rabbit@random-host` mới xuất hiện |
| Container/Pod | Restart count, OOMKilled, exit code, Pending/CrashLoopBackOff | Restart liên tục hoặc node không sẵn sàng |
| Volume/PVC | Claim/PV binding, mount errors, inode/bytes available, disk latency | PVC `Pending`/`Lost`, disk alarm, permission denied |
| RabbitMQ data | Queue names/types, messages ready/unacked, queue depth | Queue cũ trống/missing sau recreate, backlog tăng |
| Cluster | Running nodes, partitions, quorum/stream members | Một queue không còn đa số dù Pods Running |
| Broker resources | Memory/disk alarms, CPU, network, file descriptors | Publisher bị block, confirm latency tăng |
| Publish | Publisher confirms, return/NACK, timeout/UNKNOWN, p99 | Message chưa rõ kết quả hoặc route sai |
| Consume | Ack/redelivery/DLQ/handler errors | Consumer mất connection, xử lý trùng |
| Secrets | Cookie/cert expiry, access failures | CLI báo cookie mismatch, AMQP TLS fail |
| Upgrade | Version skew, feature flags, rolling progress | Node không join, leader churn, pending catch-up |

### 16.1. Lệnh quan sát nhanh

```bash
# Trong RabbitMQ node:
rabbitmqctl cluster_status
rabbitmq-diagnostics status
rabbitmq-diagnostics alarms
rabbitmqctl list_queues -p / name type messages_ready messages_unacknowledged

# Container host (Docker lab):
docker compose ps
docker compose logs --tail=100 rabbitmq
docker volume ls

# Kubernetes:
kubectl get pods,pvc -n messaging -o wide
kubectl get events -n messaging --sort-by=.metadata.creationTimestamp
```

Không đặt raw Erlang cookie, passwords, full environment hoặc message bodies vào dashboard/log công khai. Với Prometheus, giới hạn dynamic labels (container ID, Pod UID, eventId) để tránh time-series cardinality tăng vô hạn; tên node, cluster và queue được quản lý có thể là labels khi số lượng được kiểm soát.

## 17. Chẩn đoán sự cố: volume còn nhưng RabbitMQ không thấy dữ liệu

Khi một container được recreate và Management UI hiện **0 queues**, điều đầu tiên **không phải** là “RabbitMQ làm mất dữ liệu”. Có thể đang dùng **volume khác**, **node name khác**, **vhost khác**, hoặc node chưa join lại cluster. Hãy phân loại từ bằng chứng trước khi làm thay đổi có tính phá hủy.

### 17.1. Bảng triệu chứng và hướng điều tra

| Triệu chứng | Khả năng cao | Cách xác minh không phá dữ liệu |
| --- | --- | --- |
| UI trắng trống sau recreate | Compose project/volume mới | `docker inspect ... Mounts`, `docker volume ls`, `docker compose config --volumes` |
| Volume còn nhiều bytes nhưng queue list trống | `RABBITMQ_NODENAME` đổi | Kiểm startup log `node` và `database dir`, so directory names trong backup/inventory |
| Container liên tục restart, `Permission denied` | UID/GID/SELinux mount không hợp lệ | Đọc logs, kiểm owner/mode/labels và mount source |
| CLI báo `nodedown` | Tên node/DNS/cookie không khớp | `rabbitmq-diagnostics erlang_cookie_sources`, `resolve_hostname`, port distribution |
| Node A chạy nhưng cluster thấy thiếu B | Network partition hoặc B chưa rejoin | `cluster_status`, Erlang distribution logs, DNS/4369/25672 |
| Pod mới bị `Pending` | PVC chưa Bound, AZ affinity hoặc thiếu CPU/memory | `kubectl describe pod`, PVC events, StorageClass |
| Pod `Running` nhưng quorum queue unavailable | Thiếu majority, leader/member lỗi | `rabbitmq-queues quorum_status`, cluster logs |
| Volume gắn đúng nhưng broker lỗi khi upgrade | Disk format/feature flags/unsupported version | Kiểm upgrade path và target image Erlang compatibility |
| Queue tồn tại nhưng message không còn | Consumer đã ACK, TTL/DLX/overflow, wrong routing | Consumer logs/ack, policy, message counts, event IDs |
| Java Client báo `NOT_FOUND` | Sai vhost/exchange/queue hoặc broker mới | So URI, topology definitions, node name/cluster |
| Message gửi thành công nhưng sau restart không thấy | Non-durable queue/transient publish hoặc thiếu confirm | Xem queue durable, `deliveryMode`, publisher confirms |
| Hai node dùng chung volume, startup lỗi khó hiểu | Shared data directory bị ghi đồng thời | Mounts phải khác nhau, backup/chẩn đoán corruption |
| Chỉ một RabbitMQ Pod luôn được reschedule | Storage zonal không move sang AZ khác | Node/pod/PVC zone affinity, quorum placement |
| Đổi `RABBITMQ_DEFAULT_PASS` mà login vẫn dùng password cũ | DB cũ đã có user | Quản lý user trên broker, không reset database |
| `docker compose down -v` đã chạy nhầm | Named volume bị xóa | Dừng thay đổi, kiểm backup/provider snapshots, không ghi thêm dữ liệu |

### 17.2. Quy trình xử lý “dữ liệu biến mất” không phá hủy

1. **Đóng băng thao tác destructive:** Không chạy `reset`, `force_reset`, `forget_cluster_node`, `docker volume rm`, `docker compose down -v` hoặc `kubectl delete pvc`.
2. **Đối chiếu identity:** Node name trước/sau, `hostname`, `RABBITMQ_NODENAME`, `RABBITMQ_USE_LONGNAME`, image version.
3. **Đối chiếu mount:** Volume/PVC Name, Source, Destination, StorageClass/PV, size, read/write permissions.
4. **Đọc broker startup logs:** Có tạo database mới hay đang cố mở database cũ? Có schema/mnesia/cookie errors?
5. **Đọc cluster membership:** Nếu queue thuộc cluster, nodes và peers đang ở cùng cluster hay thành hai clusters khác nhau?
6. **Kiểm vhost và topology:** `/` khác `orders` hoặc `perf_lab`; UI có đang lọc sai vhost?
7. **Kiểm message lifecycle:** Có consumer đã ACK, TTL expired, DLX, max-length overflow hoặc policy xóa message không?
8. **Tạo bản sao bảo toàn** nếu cần điều tra sâu. Backup phải theo quy trình phù hợp consistency; không thay đổi metadata khi chưa biết nguyên nhân.
9. **Khôi phục có phê duyệt:** Chọn restore/rejoin/reroute đúng trường hợp, kiểm event IDs sau khi phục hồi.

### 17.3. Không thao tác trực tiếp vào thư mục Mnesia

Nếu thấy:

```text
/var/lib/rabbitmq/mnesia/rabbit@old-host
/var/lib/rabbitmq/mnesia/rabbit@new-host
```

**Đừng rename `rabbit@old-host` thành `rabbit@new-host`** để “đổi hostname”. RabbitMQ có nhiều quan hệ nội bộ giữa node IDs, replica/member log metadata và filenames; cấu trúc không chỉ là một folder key-value. Dùng **cùng node name cũ khi restore** hoặc thiết kế node replacement qua cluster/quorum membership theo tài liệu.

### 17.4. Dấu hiệu data dir đúng nhưng queue khác

Một broker có thể boot với đúng data dir nhưng người dùng đổi **vhost**, account permissions hoặc queue type/declare arguments. Ví dụ code Java đổi `queueDeclare("orders", durable=true, arguments=null)` thành quorum queue trong khi queue classic còn tồn tại sẽ có thể bị `PRECONDITION_FAILED`, **không phải mất volume**. Nếu cần chuyển classic sang quorum, cần migration topology và message strategy riêng; không thể đổi queue type in-place bằng cách sửa declaration.

### 17.5. Những lệnh tuyệt đối không chạy tự động khi chưa phân tích

| Lệnh/hành động | Rủi ro |
| --- | --- |
| `docker compose down -v` / `docker volume rm` | Xóa data volume |
| `kubectl delete pvc` | Có thể làm mất PV tùy reclaim policy |
| `rabbitmqctl reset` / `force_reset` | Xóa node state/definitions/membership |
| `rabbitmqctl forget_cluster_node` | Loại node khỏi cluster metadata, ảnh hưởng quorum/membership |
| `rabbitmqctl join_cluster` trên node cũ có dữ liệu | Join có thể reset node, không giữ dữ liệu local |
| Tự sửa file Mnesia/metadata/erlang cookie | Cluster có thể mất khả năng rejoin |
| Copy live data dir bằng lệnh filesystem thông thường | Backup không nhất quán |
| Downgrade image đột ngột với volume đã upgrade | Có thể không đọc được on-disk format |
| Clone một volume cũ thành nhiều RabbitMQ nodes | Node names/cluster identity trùng, metadata lệch |

**Nguyên tắc vận hành:** Trước mọi thao tác có thể mất message, xác định **quorum fault budget, backup availability, đúng node identity và data copy plan**. Nếu không có thông tin, dừng thao tác và điều tra, không thử reset nhiều lần.

## 18. Hai runbook mẫu: recreate node và thay node hỏng vĩnh viễn

### 18.1. Runbook A — recreate container **cùng node**, data volume còn khỏe

Áp dụng khi đổi image patch tương thích hoặc container/process hỏng nhưng data directory còn nguyên.

1. Ghi lại `rabbitmqctl status`, `cluster_status`, danh sách queue/quorum members và mounts trước thay.
2. Xác nhận đúng **node name cũ**, cookie, service DNS, volume/PVC của node sẽ được tái sử dụng.
3. Nếu node thuộc cluster, kiểm node **không quorum-critical** và giữ các peers khỏe.
4. Gracefully stop node theo orchestrator, không xóa volume.
5. Recreate với image/config được phê duyệt, **giữ volume mapping và node name**.
6. Theo dõi startup log, readiness, cluster rejoin, quorum catch-up; không tiếp tục rolling rollout khi chưa phục hồi.
7. Verify publish persistent + confirm, consumer manual ack, message IDs và latency/error rates.
8. Ghi lại thời điểm recreate, version/digest mới và kết quả.

Trong lab một node có thể minh họa bằng `docker compose down`/`up -d` không `-v`; với cluster production, sử dụng rolling operations do orchestrator/Operator quản lý, không down toàn cụm cùng lúc.

### 18.2. Runbook B — node/PV mất vĩnh viễn

Áp dụng khi volume không thể phục hồi và node được xác nhận không quay lại, **không dùng** nếu chỉ đang mất kết nối tạm thời.

1. Xác định dữ liệu hiện có trên peers; với quorum queues, kiểm majority còn hoạt động và member placement.
2. Phân loại queue bị ảnh hưởng: classic single-replica có thể mất dữ liệu, quorum có thể giữ committed log nếu còn đa số.
3. Chọn phương án **restore data từ backup**, hoặc **remove/re-add/reconcile membership** cho node mới theo tài liệu phiên bản. Không mặc định một cách phù hợp với mọi queue.
4. Nếu cần xóa node cũ khỏi membership, phải qua runbook có đánh giá quorum-safe và operator approval. Không dùng `forget_cluster_node` một cách vô điều kiện.
5. Cấp node name/volume mới theo quy trình; nếu restore **toàn bộ node data backup**, giữ node name gốc theo yêu cầu restore. Nếu tạo **node mới sạch**, hiểu khác biệt membership identity.
6. Kiểm queue replica count/placement, replication catch-up, message safety, publishing và consuming.
7. Rà soát mất dữ liệu trong RPO window, đối soát publisher-confirmed event IDs và DLQ.
8. Cập nhật inventory PVC/node DNS/cookie/backup và bài kiểm tra phục hồi định kỳ.

**Khác biệt cốt lõi:** Runbook A là **giữ nguyên danh tính và dữ liệu một node**; runbook B có thể là **tạo danh tính mới và tái cấu hình membership**, hoặc restore cùng danh tính từ backup. Không được trộn hai mô hình khi chưa biết node/volume thực tế đang ở trạng thái nào.

## 19. Bài thực hành có hướng dẫn

**Môi trường:** Docker/Compose lab cục bộ hoặc Kubernetes cluster test đã cài RabbitMQ Cluster Operator, Java 17+ và RabbitMQ Java Client, quyền xem logs/volumes/PVC. Mọi message dùng **payload giả**, không thực hiện trên production. Người học chỉ thao tác khi biết **cách dừng**, **cách khôi phục** và **volume nào có thể xóa sau lab**.

### Lab A — persistence khi tạo lại container một node

1. Tạo Compose lab ở phần 4 với hostname `rmq-single`, nodename `rabbit@rmq-single` và volume `rabbitmq_data`.
2. Chạy `WritePersistentMessage`, xác nhận log `CONFIRMED durability-lab-001`.
3. Kiểm UI/CLI queue `lab.persist.events` có một ready message; ghi mounts, node name.
4. Chạy `docker compose down` **không `-v`**, sau đó `docker compose up -d`.
5. Kiểm node name/data directory và volume mount **không đổi**.
6. Chạy `ReadAfterRecreate` và xác nhận `RETRIEVED durability-lab-001`.
7. Ghi rõ lý do message vẫn còn và điều gì có thể xảy ra nếu không có volume.

**Đạt khi:** Container ID đổi nhưng node name và volume data không đổi; durable message đã confirm được đọc sau recreate.

### Lab B — chứng minh node identity liên quan data directory

Chỉ dùng **bản sao lab đã được backup**, không thao tác dữ liệu gốc chưa có bản backup:

1. Ghi lại `database dir` dưới `rabbit@rmq-single` và số message đã publish.
2. Tắt broker và tạo một lab **mới, tách biệt** với hostname/nodename khác; dùng volume trống hoặc volume clone có thể xóa.
3. Quan sát node mới dùng directory theo nodename mới; không tự có message cũ.
4. Nếu thử cùng cloned volume để quan sát hành vi, thực hiện trong môi trường cô lập, **không** đổi tên thư mục Mnesia để “sửa dữ liệu”.
5. Khôi phục lab gốc với nodename/volume gốc, kiểm dữ liệu vẫn đúng.

**Đạt khi:** Phân biệt được “RabbitMQ đang đọc node data directory khác” với “volume vật lý bị xóa”, và biết vì sao node renaming không phải bước restore đơn giản.

### Lab C — cluster ba nodes, ba volumes

1. Dùng Compose ba node ở phần 8. Mỗi node có `RABBITMQ_NODENAME`/`hostname` riêng và một named volume khác nhau.
2. Dùng cùng một Erlang cookie **lab**; join các node **mới, rỗng** vào `rabbit@rmq1`.
3. Kiểm `cluster_status` ở cả ba node nhìn thấy cùng ba Erlang nodenames.
4. Tạo queue `lab.cluster.orders` kiểu quorum, 3 members. Dùng `quorum_status` kiểm leader/followers.
5. Gửi message persistent với publisher confirms, ghi các IDs đã confirm.
6. Dừng **một follower** bằng Docker Compose lab; thử publisher reconnect qua một node còn sống và xác nhận queue còn đa số.
7. Khôi phục follower; đợi đồng bộ trước khi thử dừng leader.

**Đạt khi:** Không có hai nodes dùng chung volume; khi chỉ một member bị mất, queue còn majority và sau restart member quay lại với đúng dữ liệu/identity. Lưu ý cùng Docker host không phải ba physical failure domains.

### Lab D — Pod bị thay, PVC vẫn gắn lại đúng ordinal

1. Triển khai `RabbitmqCluster` ba replicas trong Kubernetes lab có StorageClass phù hợp.
2. Ghi danh sách Pods, Pod UIDs, PVC/PV names và zone placement.
3. Khai báo quorum queue 3 members và gửi một số persistent events có confirm.
4. Thực hiện **một** Pod restart được Operator cho phép, không xóa PVC.
5. Kiểm Pod ordinal/name ổn định, UID có thể khác; PVC cũ được mount lại, RabbitMQ rejoin cluster.
6. Kiểm quorum_status, event IDs, consumer acknowledgements và disk metrics.
7. So sánh với trạng thái **PVC Pending** do StorageClass/zone constraints để hiểu giới hạn scheduling (không cần cố tình làm hỏng PV).

**Đạt khi:** Phân biệt rõ Pod lifetime và volume lifetime; có bằng chứng node identity/PVC còn nguyên qua Pod recreation.

### Lab E — chẩn đoán cookie/DNS sai mà **không reset node**

1. Chọn một cluster test hoàn toàn cô lập và đã có backup dữ liệu giả.
2. Ghi nhận các node CLI/peer connectivity đang bình thường.
3. Trong **một môi trường thử riêng**, mô phỏng lỗi cookie hoặc hostname resolution và quan sát lỗi connection từ node cần join.
4. Dùng `erlang_cookie_sources`, `resolve_hostname`, logs và `cluster_status` phân biệt lỗi.
5. Khôi phục secret/DNS đúng, kiểm node rejoin; **không dùng `reset`/`force_reset`** như bước thử ngẫu nhiên.

**Đạt khi:** Mô tả đúng vì sao TCP có thể mở nhưng Erlang auth thất bại, và không in cookie value trong báo cáo.

### Lab F — backup definitions vs message data

1. Trên Compose lab một node, khai báo một exchange/queue/binding và publish persistent messages.
2. Export definitions thành JSON; kiểm có queue names, vhosts, permissions nhưng **không có message payloads**.
3. Trong môi trường restore lab tách biệt, import definitions và chứng minh topology có thể được tái tạo nhưng **message cũ không tự quay lại**.
4. Xây kế hoạch backup **data volume khi node đã dừng** và giữ nguyên node name nếu cần phục hồi message store; không copy live directory rồi gọi là backup.
5. Làm restore drill có ghi số event IDs đọc được và thời gian từ lúc bắt đầu đến lúc broker phục vụ lại.

**Đạt khi:** Hiểu backup JSON definitions khác backup dữ liệu và không tuyên bố RPO=0 từ một file definitions.

### Lab G — rolling upgrade rehearsal

1. Chọn hai phiên bản RabbitMQ có **upgrade path được tài liệu hỗ trợ** và image digest pin sẵn trên lab.
2. Kiểm cluster 3 nodes, quorum member health, absence of alarms và publisher confirms.
3. Trước khi dừng mỗi node, chạy `check_if_node_is_quorum_critical`; không dừng nếu fail.
4. Thực hiện rolling upgrade **một node/lần**, giữ node name/PVC và đợi rejoin/catch-up.
5. Kiểm publisher confirms/UNKNOWN, consumer redelivery và queue health trong từng giai đoạn.
6. Ghi lại giới hạn rollback: không downgrade đơn giản nếu disk format/feature flags không tương thích.

**Đạt khi:** Có biên bản từng checkpoint và khả năng dừng rollout nếu node chưa phục hồi, không chỉ dựa Pod/container `Running`.

### 19.1. Bảng kết quả mẫu

| Kịch bản | Container/Pod đổi? | Node name giữ? | Volume/PVC giữ? | Data/queue còn? | Kết luận |
| --- | :---: | :---: | :---: | --- | --- |
| Stop/start | Không tạo mới | Có | Có | Kiểm event IDs | Dữ liệu ổn định |
| Recreate cùng identity | Có | Có | Có | Kiểm event IDs | Persistence đúng |
| Recreate với volume trống | Có | Có thể có | Không | Không dự kiến dữ liệu cũ | Volume là điều kiện cần |
| Đổi node name trên volume clone | Có | Không | Có | Có thể trông như blank node | Identity không khớp |
| Một quorum follower down | Pod/container mất tạm | Peers giữ tên | Các volume khác còn | Có nếu còn 2/3 | HA từ replication |
| Hai quorum members down | Mất hai process | Không đổi | Phụ thuộc volume | Queue thiếu quorum | Không được force recover |

**Ghi chú:** Các ô “Có/Không” là **kỳ vọng cần chứng minh**, không phải kết quả đã thực thi. Học viên điền measurements thực tế, node names, volume names, timestamp, publish confirms, số message và logs.

## 20. Checklist triển khai production

| Hạng mục | Tiêu chí đạt |
| --- | --- |
| Image | RabbitMQ version/digest đã pin, xác minh tương thích Erlang/OTP/Operator |
| Node identity | `RABBITMQ_NODENAME` ổn định, hostname/DNS resolve được, short/longnames thống nhất |
| Data root | `/var/lib/rabbitmq` được mount đúng, kiểm effective Mnesia path |
| Volumes | Mỗi node **một volume/PVC riêng**, không dùng chung data directory |
| Storage class | PV có performance, capacity và zone placement phù hợp workload |
| Volume retention | Biết chính xác Compose/StatefulSet/Operator/PV reclaim behavior khi restart/delete |
| Permissions | Container runtime user có read/write, không chmod world-writable |
| Cookie | Secret bền vững và giống nhau giữa peers, không in/commit |
| AMQP credentials | Service users least privilege, bootstrap password không dùng làm rotation |
| Networking | Client DNS/LB ổn định, inter-node DNS/ports được phép, TLS bảo vệ phù hợp |
| Cluster formation | Peer discovery được Operator/quy trình hỗ trợ, không manual join node có dữ liệu |
| Queue durability | Durable queue, persistent publish, publisher confirms, consumer ack và idempotency |
| Quorum | Membership/group size/placement đủ fault budget, chịu mất node/AZ theo yêu cầu |
| Health | Startup/liveness/readiness được phân biệt, không tạo restart loop |
| Shutdown | Grace period và quorum-critical prechecks trước khi dừng một node |
| Upgrade | Supported upgrade path, rolling một node, chờ replication catch-up, stop conditions |
| Backup | Definitions + message data strategy phù hợp, restore giữ node name, đã diễn tập |
| Monitoring | Nodes/Pods, PVC/disk, queue/quorum, publisher confirms, application metrics |
| Capacity | Disk/network/CPU/RAM headroom cho backlog, quorum replication, node failure |
| Change management | Có owner, rollback/recovery runbook, audit trail, không xóa PVC/volume tự động |

**Kết luận vận hành:** Một triển khai container đạt chuẩn không chỉ chứng minh `docker compose up -d` chạy thành công mà còn phải chứng minh **dữ liệu vẫn còn khi container được tạo lại**, cluster vẫn có **quorum khi node hỏng**, message được **confirm/ack đúng**, và đội vận hành có thể **restore dữ liệu bằng node identity chính xác**.

## 21. Câu hỏi tự kiểm tra

1. RabbitMQ container ID, Docker hostname, Erlang node name và tên Service DNS khác nhau ở đâu?
2. Vì sao RabbitMQ thường lưu data dưới đường dẫn có hậu tố `rabbit@hostname`?
3. Nếu recreate container và giữ volume nhưng đổi `RABBITMQ_NODENAME`, vì sao queue có thể trông như bị mất?
4. Với RabbitMQ 4.x quorum queues/streams, có được rename node tùy ý rồi restore data backup không?
5. Tại sao nên mount toàn bộ `/var/lib/rabbitmq` thay vì chỉ một thư mục tùy đoán?
6. Dữ liệu nào khác message store có thể nằm trong `/var/lib/rabbitmq`?
7. Docker named volume khác container writable layer ở điểm nào?
8. `docker compose down` và `docker compose down -v` khác nhau thế nào về dữ liệu?
9. Vì sao đổi Docker Compose project name có thể làm container gắn **volume khác** dù YAML còn `rabbitmq_data`?
10. Những thông số nào phải giữ nguyên khi recreate **cùng một RabbitMQ node**?
11. Durable queue và persistent message có đủ để chứng minh publisher đã được broker chấp nhận không?
12. Publisher confirms và consumer manual ack bảo vệ những thời điểm nào?
13. Một classic queue trong cluster ba nodes có tự động được nhân bản trên ba volumes không?
14. Một quorum queue ba members cần bao nhiêu member còn hoạt động để tiếp tục?
15. Ba Docker containers trên cùng host có thực sự chịu được lỗi cả AZ không?
16. Vì sao không thể cho hai RabbitMQ nodes cùng dùng một RWX filesystem data directory?
17. Erlang cookie dùng xác thực cái gì? Nó khác AMQP username/password và TLS client certificate thế nào?
18. Nếu cookie giữa hai nodes khác nhau nhưng TCP vẫn mở, cluster join có thể thất bại không?
19. `RABBITMQ_DEFAULT_PASS` có tự đổi mật khẩu user cũ khi volume đã có database không?
20. RabbitMQ 4.4 `join_cluster` có cần chạy `stop_app`/`reset` thủ công không? Tại sao không dùng lệnh này bừa trên node có dữ liệu?
21. Hostname của Erlang node cần điều kiện DNS gì để peers liên lạc được?
22. Khi dùng FQDN cho node names, vì sao cần thống nhất `RABBITMQ_USE_LONGNAME` ở broker và CLI?
23. Peer discovery khác gì với existing node **rejoin** cluster sau restart?
24. StatefulSet giúp điều gì cho Pod ordinal/DNS, và điều gì vẫn có thể thay đổi khi Pod bị recreate?
25. PVC, PV, StorageClass và container filesystem có vòng đời khác nhau thế nào?
26. Vì sao zonal PV có thể không chuyển sang AZ còn lại khi một AZ đang outage?
27. Tại sao không nên ép RabbitMQ Operator sử dụng nodename/PVC tùy ý bằng cách sửa trực tiếp StatefulSet?
28. Healthcheck `ping` chứng minh gì? Nó có chứng minh quorum queue đã có leader không?
29. Vì sao dùng memory/disk alarm làm **liveness** quá nghiêm có thể làm sự cố cluster trầm trọng hơn?
30. `check_if_node_is_quorum_critical` cần được chạy khi nào?
31. Tại sao rolling upgrade RabbitMQ không đơn giản là thay image đồng loạt?
32. Nếu upgrade đã thay format on-disk, có thể rollback bằng cách kéo image cũ và mount volume mới cập nhật không?
33. Export `rabbitmqctl export_definitions` có lưu các message payload trong queue không?
34. Vì sao manual backup data directory khi RabbitMQ vẫn ghi message có thể không nhất quán?
35. Vì sao restore quorum queue/stream từ disk backup cần giữ đúng **node name**?
36. Khi UI trống sau recreate, năm loại bằng chứng nào nên kiểm **trước khi chạy reset**?
37. Khác biệt giữa **recreate node trên volume cũ** và **replace node mất volume vĩnh viễn** là gì?
38. Vì sao chỉ thấy RabbitMQ Pods `Running` chưa đủ để tuyên bố service sẵn sàng và dữ liệu an toàn?
39. Một message đã confirm có thể vẫn xuất hiện hai lần ở consumer sau reconnect không? Vì sao?
40. Một bản backup đạt yêu cầu production cần có bằng chứng **restore drill** như thế nào?

## Tài liệu tham khảo

- [RabbitMQ — Clustering Guide](https://www.rabbitmq.com/docs/clustering): Erlang node names, DNS, Erlang cookie, cluster formation/join, data và node lifecycle.
- [RabbitMQ — Cluster Formation and Peer Discovery](https://www.rabbitmq.com/docs/cluster-formation): seed discovery, Kubernetes plugin, blank node vs existing member rejoin.
- [RabbitMQ — Configuration](https://www.rabbitmq.com/docs/configure): `RABBITMQ_NODENAME`, `RABBITMQ_USE_LONGNAME`, `RABBITMQ_MNESIA_DIR` và config locations.
- [RabbitMQ — File and Directory Locations](https://www.rabbitmq.com/docs/relocate): Mnesia/message store, config/feature flags, filesystem permissions.
- [RabbitMQ — Backup and Restore](https://www.rabbitmq.com/docs/backup): definitions vs messages, stopped-node data backup và yêu cầu đúng node name.
- [RabbitMQ — Schema Definition Export and Import](https://www.rabbitmq.com/docs/definitions): `export_definitions`, `import_definitions` và dữ liệu nhạy cảm trong definitions.
- [RabbitMQ — Upgrading RabbitMQ](https://www.rabbitmq.com/docs/upgrade): supported upgrade paths, quorum-critical checks, rolling upgrade và maintenance.
- [RabbitMQ — Monitoring](https://www.rabbitmq.com/docs/monitoring): liveness, readiness, alarms, health checks và những giới hạn của single-node check.
- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues): Raft replication, queue membership, majority và data safety.
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): publisher confirm và consumer ack semantics.
- [RabbitMQ — Production Deployment Guidelines](https://www.rabbitmq.com/docs/production-checklist): node sizing, persistent storage, permissions, failure domains.
- [RabbitMQ — Using the Cluster Kubernetes Operator](https://www.rabbitmq.com/kubernetes/operator/using-operator): `RabbitmqCluster`, `persistence.storageClassName`, `persistence.storage`, replicas và resources.
- [RabbitMQ — Troubleshooting the Cluster Operator](https://www.rabbitmq.com/kubernetes/operator/troubleshooting-operator): PVC/StorageClass/Pod scheduling và trạng thái resources.
- [Docker Official Image — RabbitMQ](https://hub.docker.com/_/rabbitmq): image tags, cách chạy container, management variant.
- [Docker Library — RabbitMQ README](https://github.com/docker-library/docs/blob/master/rabbitmq/README.md): node names gắn với hostname và đường dẫn dữ liệu trong Docker.
- [Docker Docs — Volumes](https://docs.docker.com/engine/storage/volumes/): named volumes, lifecycle, persistence và bind mounts.
- [Docker Compose — Volumes](https://docs.docker.com/reference/compose-file/volumes/): Compose volume declarations và persistence.
- [Kubernetes — StatefulSet](https://kubernetes.io/docs/concepts/workloads/controllers/statefulset/): stable Pod identity, ordinal, persistent storage.
- [Kubernetes — Persistent Volumes](https://kubernetes.io/docs/concepts/storage/persistent-volumes/): PVC/PV, reclaim policy, StorageClass và binding.
- [Kubernetes — Pod Topology Spread Constraints](https://kubernetes.io/docs/concepts/scheduling-eviction/topology-spread-constraints/): phân bố Pods qua host/AZ.

**Ghi nhớ:** Trong RabbitMQ container, **node name là một phần của định danh dữ liệu**. Muốn recreate mà không “mất queue”, giữ **cùng Erlang nodename, đúng volume/PVC, cookie và các điều kiện tương thích**. Muốn có HA, dùng **mỗi node một volume và quorum replication đúng failure domain**; không share data directory. Muốn chống lỗi vận hành/thảm họa, cần **backup nhất quán, restore với identity phù hợp, health checks hợp lý, rolling upgrades an toàn và diễn tập recovery** — named volume một mình chưa đủ.
