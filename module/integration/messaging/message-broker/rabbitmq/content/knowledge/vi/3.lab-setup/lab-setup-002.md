# Khởi chạy RabbitMQ bằng Docker và Docker Compose

## 1. Mục tiêu và kết quả thực hành

RabbitMQ là message broker giúp các thành phần ứng dụng trao đổi thông điệp qua **exchange**, **queue** và **binding**. Trước khi lập trình publisher/consumer bằng Java hoặc Spring AMQP, cần một broker đang chạy ổn định và có thể quan sát được.

Trong bài thuộc chương **Môi trường thực hành**, chúng ta sẽ dựng một RabbitMQ cục bộ bằng **Docker**, kiểm tra giao diện quản trị, tự gửi và nhận một message, sau đó chuyển sang **Docker Compose** để có cấu hình có thể lưu lại và khởi chạy nhiều lần. Đây là nền tảng cho các bài về routing, publisher confirm, consumer acknowledgement, retry, dead-letter, quorum queue, giới hạn tải, bảo mật và vận hành cụm.

Sau khi hoàn thành, bạn có thể:

1. Phân biệt cổng kết nối AMQP với cổng giao diện quản trị RabbitMQ.
2. Khởi chạy và dừng RabbitMQ bằng một lệnh `docker run`.
3. Khởi chạy RabbitMQ bằng `docker compose up -d` với named volume và healthcheck.
4. Tạo queue và gửi/nhận message bằng Management UI.
5. Xác minh broker bằng Docker CLI và `rabbitmq-diagnostics`.
6. Kết nối ứng dụng Java/Spring AMQP từ máy host hoặc từ một container cùng mạng Compose.
7. Phân tích các lỗi phổ biến về cổng, xác thực, volume, thời điểm broker sẵn sàng.

> **Phạm vi:** Đây là môi trường học tập **một node**, dùng HTTP/AMQP không mã hóa và tài khoản mẫu trong máy cá nhân. Hướng dẫn này chưa dựng cluster, TLS hoặc triển khai production.

## 2. Chuẩn bị môi trường

### 2.1. Công cụ cần có

- **Docker Engine** đang hoạt động, ví dụ thông qua Docker Desktop trên Windows/macOS hoặc Docker Engine trên Linux.
- **Docker Compose V2** tích hợp vào CLI, được gọi bằng `docker compose` (có dấu cách).
- Terminal như PowerShell, Windows Terminal, Terminal trên macOS hoặc shell trên Linux.
- Trình duyệt để truy cập Management UI.

Mở terminal và kiểm tra:

~~~bash
docker --version
docker version
docker compose version
docker info
~~~

Kỳ vọng:

- `docker --version` hiển thị phiên bản CLI.
- `docker version` kết nối được đến Docker daemon và có thông tin **Client** lẫn **Server**.
- `docker compose version` hiển thị Compose V2.
- `docker info` không báo lỗi kết nối daemon.

Nếu `docker --version` chạy được nhưng `docker version` báo không kết nối được daemon, hãy khởi động Docker Desktop hoặc Docker Engine trước. Bạn không cần cài RabbitMQ và Erlang trực tiếp trên máy host.

### 2.2. Image và các cổng

Bài này dùng image cộng đồng chính thức trên Docker Hub: **`rabbitmq:4-management`**. Tag `4-management` lấy phiên bản thuộc nhánh RabbitMQ 4.x và tích hợp sẵn **Management Plugin**. Tag này có thể thay đổi theo bản phát hành mới; để tái lập chính xác một môi trường lâu dài, hãy pin tag phiên bản cụ thể hoặc image digest sau khi kiểm tra khả năng tương thích.

| Cổng trong container | Giao thức, mục đích | Ai sử dụng? |
| --- | --- | --- |
| `5672` | AMQP không có TLS | Publisher/consumer, ví dụ Spring AMQP |
| `15672` | HTTP Management UI và HTTP API | Người học mở trình duyệt, công cụ quản trị |
| `5671` | AMQP qua TLS khi cấu hình | Client AMQP bảo mật |
| `15671` | HTTPS cho Management khi cấu hình | Trình duyệt/API qua TLS |
| `4369`, `25672` | Giao tiếp Erlang/cluster | Các node RabbitMQ trong kịch bản cụm |

Trong bài này chỉ publish hai cổng **5672 và 15672** ra máy host. **Không dùng `http://localhost:5672` để mở Management UI:** đây là cổng AMQP, không phải HTTP. Các cổng TLS/cluster chưa được cấu hình hay công bố ra host.

### 2.3. Cách kết nối theo vị trí ứng dụng

| Nơi chạy chương trình | Host AMQP | Port AMQP |
| --- | --- | --- |
| Java/Spring Boot trên máy host | `localhost` | `5672` |
| Java/Spring Boot trong cùng mạng Docker Compose | `rabbitmq` (tên service Compose) | `5672` |
| Trình duyệt trên máy host | `http://localhost:15672` | `15672` (HTTP) |

Một container khác thường không dùng được `localhost:5672` để kết nối RabbitMQ, bởi `localhost` khi đó trỏ về **chính container ứng dụng**. Tên `rabbitmq` chỉ được Docker phân giải như service name khi hai container nằm trong mạng Compose phù hợp.

## 3. Cách 1 — khởi chạy nhanh bằng Docker

### 3.1. Tạo container và named volume

Dùng **một dòng lệnh** dưới đây; cách viết này chạy được trong PowerShell, Bash và hầu hết terminal có Docker CLI:

~~~bash
docker run -d --name rabbitmq-lab --hostname rabbitmq-lab -p 127.0.0.1:5672:5672 -p 127.0.0.1:15672:15672 -e RABBITMQ_DEFAULT_USER=labuser -e RABBITMQ_DEFAULT_PASS=labpass-change-me -v rabbitmq-run-data:/var/lib/rabbitmq rabbitmq:4-management
~~~

Ý nghĩa các tham số:

| Tham số | Tác dụng |
| --- | --- |
| `-d` | Chạy container nền (detached) |
| `--name rabbitmq-lab` | Đặt tên container để dễ quản lý |
| `--hostname rabbitmq-lab` | Giữ hostname ổn định, hữu ích cho định danh node và dữ liệu RabbitMQ |
| `-p 127.0.0.1:5672:5672` | Chỉ cho máy host truy cập AMQP qua loopback |
| `-p 127.0.0.1:15672:15672` | Chỉ cho máy host truy cập giao diện quản trị qua loopback |
| `RABBITMQ_DEFAULT_USER` | Tạo tài khoản mặc định cho **database mới** |
| `RABBITMQ_DEFAULT_PASS` | Đặt mật khẩu mẫu cho tài khoản vừa tạo |
| `-v rabbitmq-run-data:/var/lib/rabbitmq` | Dùng Docker named volume để giữ trạng thái RabbitMQ |
| `rabbitmq:4-management` | Image RabbitMQ 4.x có Management Plugin |

**Tài khoản lab:** `labuser` / `labpass-change-me` chỉ để học trên máy cá nhân. Tránh dùng mật khẩu này ở môi trường có người khác truy cập; không commit thông tin xác thực thật vào mã nguồn.

Việc dùng `127.0.0.1` ở phía host có ý nghĩa bảo vệ môi trường lab: cổng không mặc nhiên được mở trên mọi interface mạng. Với Docker Desktop và mạng đặc thù, vẫn cần kiểm tra firewall và chính sách hệ thống tương ứng.

### 3.2. Xem container và log khởi động

~~~bash
docker ps
docker logs --tail 80 rabbitmq-lab
docker exec rabbitmq-lab rabbitmq-diagnostics -q ping
docker exec rabbitmq-lab rabbitmq-diagnostics -q status
~~~

Bạn cần thấy container **Up**, log không còn lỗi nghiêm trọng và lệnh `ping` kết thúc với mã thành công. `rabbitmq-diagnostics ping` xác minh CLI có thể giao tiếp với node; nó không thay thế mọi phép kiểm tra mức sẵn sàng và sức khỏe broker cho production.

Nếu CLI trả lỗi vì RabbitMQ còn đang khởi tạo, xem lại log rồi chạy lệnh kiểm tra sau khi node bắt đầu hoạt động. Lần đầu Docker còn cần tải image nên thời gian khởi động có thể lâu hơn các lần sau.

Lưu ý `docker ps` chỉ liệt kê container đang chạy; khi RabbitMQ thoát ngay sau khởi động, dùng `docker ps -a` để thấy trạng thái và tra cứu log:

~~~bash
docker ps -a
docker logs rabbitmq-lab
~~~

### 3.3. Mở giao diện quản trị

Truy cập:

**http://localhost:15672**

Đăng nhập bằng:

- Username: `labuser`
- Password: `labpass-change-me`

Sau khi đăng nhập, các phần thường dùng gồm:

| Khu vực | Chức năng |
| --- | --- |
| **Overview** | Tổng quan node, kết nối, kênh, tốc độ message |
| **Connections** | Kết nối AMQP của các ứng dụng |
| **Channels** | Kênh trong các connection |
| **Exchanges** | Exchange và thông tin routing |
| **Queues and Streams** | Tạo/quan sát queue, số message ready/unacked, consumer |
| **Admin** | Users, virtual hosts, permissions (nếu có đủ quyền) |

Giao diện có thể thay đổi chút ít theo bản RabbitMQ. Với image `-management`, plugin quản trị đã được bật sẵn; không cần chạy thêm lệnh bật plugin cho trường hợp mặc định.

## 4. Smoke test — tạo queue, publish và consume một message

Phép thử này kiểm tra **đường đi thực tế của message** thay vì chỉ kiểm tra container đang chạy.

### 4.1. Tạo queue

1. Vào **Queues and Streams**.
2. Chọn mục tạo queue mới (thường là **Add a new queue**).
3. Đặt tên: `lab.hello`.
4. Chọn loại **Classic** để thử nghiệm cơ bản nếu UI yêu cầu chọn loại; chọn **Durable** = true.
5. Giữ **Auto-delete** = false và các tùy chọn khác mặc định.
6. Xác nhận tạo queue.

RabbitMQ có cả classic queue và quorum queue. Bài khởi động sử dụng classic queue để tập trung vào cơ chế gửi/nhận; các bài sau sẽ thực hành độ bền và cơ chế replication của quorum queue.

### 4.2. Publish qua default exchange

1. Mở tab **Exchanges** và chọn **(AMQP default)** (exchange mặc định, tên thực là chuỗi rỗng).
2. Trong vùng **Publish message**, nhập **Routing key** = `lab.hello`.
3. Payload: `Xin chao RabbitMQ tu Docker`.
4. Nếu giao diện cho chọn delivery mode, chọn **persistent** (giá trị 2).
5. Chọn **Publish message**.

Mỗi queue tự động có một binding từ default exchange theo **chính tên queue**. Vì vậy routing key `lab.hello` chuyển message đến queue cùng tên mà không cần tạo binding thủ công.

Trở lại **Queues and Streams** rồi chọn `lab.hello`. Khi chưa có consumer nào lấy message, bạn thường thấy **Ready = 1**.

### 4.3. Consume thử qua Management UI

1. Mở chi tiết queue `lab.hello`.
2. Tìm vùng **Get messages**.
3. Chọn hành vi acknowledgement phù hợp, chẳng hạn **Ack message** hoặc chế độ tương đương *ack/requeue false*.
4. Đặt số message cần lấy là **1** và chọn **Get Message(s)**.
5. Kiểm tra payload trả về là `Xin chao RabbitMQ tu Docker`.

Nếu chọn nhận message và **ack**, message được loại khỏi queue; tổng số message có thể trở về **0**. Nếu chọn **requeue**, message có thể quay lại queue và sẵn sàng được nhận tiếp. Management UI chỉ phù hợp để thử nghiệm/quan sát; trong ứng dụng thực tế, client AMQP sẽ consume và điều khiển consumer acknowledgement.

### 4.4. Kiểm tra queue bằng CLI

~~~bash
docker exec rabbitmq-lab rabbitmqctl list_queues name messages messages_ready messages_unacknowledged consumers
~~~

Diễn giải:

- `messages_ready`: message đang chờ được giao.
- `messages_unacknowledged`: đã giao đến consumer nhưng chưa được ack.
- `messages`: tổng số message ready và unacknowledged theo trạng thái queue.
- `consumers`: số consumer đăng ký trên queue.

Phép thử trên **không** đồng nghĩa đã thực hành publisher confirm. Confirm là giao thức xác nhận ở kênh publisher; thao tác publish qua giao diện quản trị chỉ nhằm chứng minh broker nhận, route và cung cấp message đến consumer.

## 5. Quản lý vòng đời container chạy bằng `docker run`

Sau khi thử nghiệm, dừng và xóa container để tránh **xung đột cổng** với cấu hình Compose sẽ dùng ở phần sau:

~~~bash
docker stop rabbitmq-lab
docker rm rabbitmq-lab
~~~

Hai lệnh này xóa container nhưng **không xóa named volume** `rabbitmq-run-data`. Nếu sau này tạo lại container với đúng tên volume và hostname phù hợp, trạng thái đã lưu có thể được sử dụng lại. Không dùng lại volume đang có cho những thử nghiệm yêu cầu khởi tạo sạch trừ khi bạn chủ động quản lý vòng đời dữ liệu.

Kiểm tra volume còn tồn tại:

~~~bash
docker volume ls
docker volume inspect rabbitmq-run-data
~~~

Chỉ khi **chắc chắn muốn xóa toàn bộ dữ liệu lab của cách chạy này**, bạn mới thực hiện:

~~~bash
docker volume rm rabbitmq-run-data
~~~

Xóa volume có thể làm mất queue definitions, user, message còn lưu và dữ liệu khác trong broker. Trong bài này, việc xóa volume là **tùy chọn**, không phải bước bắt buộc.

## 6. Cách 2 — khởi chạy bằng Docker Compose

`docker run` phù hợp để thử nhanh một container. Với Compose, cấu hình gồm image, ports, credentials, volume và healthcheck được mô tả trong một file và có thể đưa vào quy trình lab lặp lại.

### 6.1. Tạo thư mục lab và file `compose.yaml`

Tạo một thư mục riêng trên máy của bạn, ví dụ `rabbitmq-lab`, rồi tạo file `compose.yaml` với nội dung:

~~~yaml
services:
  rabbitmq:
    image: rabbitmq:4-management
    hostname: rabbitmq-compose-lab
    ports:
      - "127.0.0.1:5672:5672"
      - "127.0.0.1:15672:15672"
    environment:
      RABBITMQ_DEFAULT_USER: labuser
      RABBITMQ_DEFAULT_PASS: labpass-change-me
    volumes:
      - rabbitmq-compose-data:/var/lib/rabbitmq
    healthcheck:
      test: ["CMD", "rabbitmq-diagnostics", "-q", "ping"]
      interval: 10s
      timeout: 5s
      retries: 12
      start_period: 20s
    restart: unless-stopped

volumes:
  rabbitmq-compose-data:
~~~

**Giải thích cấu hình:**

| Thành phần | Ý nghĩa |
| --- | --- |
| `services.rabbitmq` | Tên service, đồng thời là DNS name cho container cùng mạng Compose |
| `image` | Dùng RabbitMQ có Management Plugin |
| `hostname` | Giữ định danh hostname node RabbitMQ ổn định khi container được tạo lại |
| `ports` | Publish AMQP và Management UI ra loopback của host |
| `environment` | Khởi tạo user/password mặc định khi broker có dữ liệu mới |
| `volumes` | Duy trì dữ liệu broker sau khi container bị dừng và tạo lại |
| `healthcheck` | Cho Docker biết node đã phản hồi phép kiểm tra cơ bản |
| `restart: unless-stopped` | Tự khởi động lại sau một số tình huống thoát/khởi động Docker, trừ khi đã chủ động dừng |
| `volumes.rabbitmq-compose-data` | Khai báo named volume do Compose quản lý |

Compose V2 **không yêu cầu** trường `version:` ở đầu file. Định dạng cổng `127.0.0.1:5672:5672` có dạng `HOST_IP:HOST_PORT:CONTAINER_PORT`.

> **Lưu ý về mật khẩu:** Việc để password ngay trong `compose.yaml` chỉ nhằm giúp người học chạy lab dễ dàng. Khi làm dự án thật, dùng biến môi trường được quản lý an toàn hoặc secret store; tránh đưa bí mật vào Git, log hay tài liệu công khai.

### 6.2. Kiểm tra cấu hình và khởi chạy

Mở terminal **tại thư mục có `compose.yaml`**, sau đó chạy:

~~~bash
docker compose config
docker compose up -d
docker compose ps
~~~

- `docker compose config` kiểm tra và hiển thị cấu hình Compose sau khi xử lý.
- `docker compose up -d` tạo network, volume và khởi chạy service.
- `docker compose ps` hiển thị container, trạng thái và health.

**Cảnh báo nhỏ:** `docker compose config` có thể in giá trị biến môi trường, bao gồm password, ra terminal hoặc log. Trong ví dụ local đây là tài khoản thử nghiệm; với thông tin thật cần chú ý nơi lưu đầu ra.

Lần đầu chạy có thể thấy trạng thái `health: starting`. Khi RabbitMQ phản hồi `rabbitmq-diagnostics -q ping`, healthcheck chuyển sang `healthy`. Healthcheck này là tín hiệu **sức khỏe cơ bản của node**; các bài production cần kiểm tra cả alarms, dung lượng lưu trữ, connection và khả năng nhận message.

### 6.3. Đọc log và kiểm tra từ trong container

~~~bash
docker compose logs --tail=100 rabbitmq
docker compose exec rabbitmq rabbitmq-diagnostics -q ping
docker compose exec rabbitmq rabbitmq-diagnostics -q status
docker compose exec rabbitmq rabbitmqctl list_queues name messages consumers
~~~

Để theo dõi log liên tục:

~~~bash
docker compose logs -f rabbitmq
~~~

Dừng xem log bằng **Ctrl+C** chỉ thoát thao tác theo dõi; không dừng service RabbitMQ.

Giao diện quản trị vẫn ở **http://localhost:15672**, với username `labuser` và password `labpass-change-me`. Hãy lặp lại phép thử tạo queue `lab.hello`, publish rồi get message ở phần 4 để xác nhận cấu hình Compose hoạt động đúng.

### 6.4. Phân biệt container, service, image và volume

~~~mermaid
flowchart LR
    A["Java / Spring AMQP<br/>trên host"] -->|"localhost:5672"| P["Port mapping AMQP"]
    B["Trình duyệt trên host"] -->|"localhost:15672"| U["Port mapping UI"]
    P --> S["Service rabbitmq<br/>Container RabbitMQ 4.x"]
    U --> S
    C["Ứng dụng trong cùng mạng Compose"] -->|"rabbitmq:5672"| S
    S <--> V[("Named volume<br/>rabbitmq-compose-data")]
~~~

- **Image**: mẫu hệ thống file và runtime RabbitMQ.
- **Container**: một tiến trình RabbitMQ chạy từ image.
- **Service Compose**: cấu hình để Docker tạo/quản lý container.
- **Named volume**: lưu trữ dữ liệu bên ngoài vòng đời của container.

Compose thường tự tạo tên tài nguyên có **tiền tố project**. Vì vậy volume thực tế có thể có tên như `rabbitmq-lab_rabbitmq-compose-data` thay vì chỉ `rabbitmq-compose-data`. Kiểm tra bằng `docker volume ls` hoặc `docker compose config`; không đoán tên khi định xóa volume.

## 7. Kiểm tra khả năng giữ dữ liệu sau khi tạo lại container

Mục tiêu của phần này là chứng minh **named volume** có tác dụng, đồng thời hiểu điều kiện để dữ liệu của queue/message được lưu.

### 7.1. Chuẩn bị dữ liệu kiểm chứng

Trong RabbitMQ chạy bằng Compose:

1. Tạo queue `lab.persist` với **Durable = true**.
2. Publish message `Message can luu lai` vào default exchange với routing key `lab.persist`.
3. Chọn **persistent delivery mode** cho message, nếu UI có trường này.
4. Không consume message; kiểm tra queue đang có một message ở trạng thái **Ready**.

Cần **cả queue durable và message persistent** để thử độ bền của message qua restart theo cơ chế RabbitMQ; named volume đảm bảo vùng dữ liệu không bị xóa cùng container. Đây là bài kiểm chứng thực hành, chưa thay thế bảo đảm bền vững đầy đủ cho từng kiểu queue và tình huống crash.

### 7.2. Dừng rồi chạy lại

~~~bash
docker compose down
docker compose up -d
docker compose ps
~~~

`docker compose down` dừng và xóa container/network do Compose tạo, nhưng **mặc định giữ named volume**. `up -d` tạo container mới, gắn lại volume cũ.

Trở lại Management UI:

- Queue `lab.persist` vẫn tồn tại.
- Message chưa được consume thường vẫn còn ở trạng thái **Ready**.
- Các tài khoản/vhost/queue definitions đã lưu cũng có thể được giữ lại trong volume.

Quan sát từ terminal:

~~~bash
docker compose exec rabbitmq rabbitmqctl list_queues name durable messages
~~~

Nếu dữ liệu không còn, kiểm tra có vô tình dùng `down -v`, đổi tên project/volume/hostname, thay đổi cấu hình lưu trữ hoặc publish message không bền vững hay không.

### 7.3. Dừng, khởi động lại và xóa dữ liệu

| Lệnh | Kết quả | Giữ named volume? |
| --- | --- | --- |
| `docker compose stop` | Dừng service, giữ container | Có |
| `docker compose start` | Chạy lại container đã dừng | Có |
| `docker compose restart` | Khởi động lại service | Có |
| `docker compose down` | Xóa container/network của project | **Có**, mặc định |
| `docker compose down -v` | Xóa container/network và named volume của project | **Không** — mất dữ liệu lab |
| `docker compose up -d --force-recreate` | Tạo lại container từ cấu hình hiện hành | Có, nếu volume mapping giữ nguyên |

Không chạy `docker compose down -v` khi bạn cần giữ message, queue, user hoặc dữ liệu cấu hình. Không nên xem named volume là backup: khi xóa nhầm, hỏng ổ đĩa hoặc cấu hình broker sai, vẫn có thể mất dữ liệu.

## 8. Kết nối thử từ Java/Spring AMQP

Sau khi RabbitMQ hoạt động, ứng dụng Java có thể giao tiếp qua **AMQP 0-9-1** ở cổng `5672`. Ví dụ sau giả định bạn đã có dự án Spring Boot dùng dependency `spring-boot-starter-amqp`.

### 8.1. Dependency Maven

Trong `pom.xml` của dự án Spring Boot hiện có, thêm dependency nếu chưa khai báo:

~~~xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-amqp</artifactId>
</dependency>
~~~

Spring Boot quản lý phiên bản dependency khi dự án dùng parent hoặc BOM tương thích; không cần tự chọn số phiên bản chỉ riêng dependency này trong ví dụ.

### 8.2. Cấu hình kết nối khi chạy ứng dụng trên host

Trong `application.yml`:

~~~yaml
spring:
  rabbitmq:
    host: localhost
    port: 5672
    username: labuser
    password: labpass-change-me
    virtual-host: /
~~~

Nếu ứng dụng chạy dưới dạng **một service khác trong cùng Docker Compose network**, sửa `host` thành `rabbitmq`. Không dùng `localhost` trong container ứng dụng để trỏ đến broker ở container khác.

### 8.3. Khai báo queue, publisher và consumer đơn giản

~~~java
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.amqp.rabbit.annotation.EnableRabbit;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.boot.ApplicationRunner;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.stereotype.Component;

@Configuration
@EnableRabbit
class RabbitLabConfiguration {

    @Bean
    Queue labSpringQueue() {
        return QueueBuilder.durable("lab.spring").build();
    }

    @Bean
    ApplicationRunner sendLabMessage(RabbitTemplate template) {
        return args -> template.convertAndSend(
            "", "lab.spring", "Xin chao tu Spring AMQP"
        );
    }
}

@Component
class RabbitLabConsumer {

    @RabbitListener(queues = "lab.spring")
    public void receive(String text) {
        System.out.println("Da nhan message: " + text);
    }
}
~~~

Giải thích:

1. `QueueBuilder.durable("lab.spring")` khai báo queue durable khi ứng dụng khởi động.
2. `RabbitTemplate.convertAndSend("", "lab.spring", ...)` publish vào **default exchange** (tên chuỗi rỗng) và định tuyến theo tên queue.
3. `@RabbitListener(queues = "lab.spring")` đăng ký consumer đọc queue.
4. Khi handler chạy thành công và listener container dùng acknowledgement mode `AUTO` của Spring, framework xử lý consumer acknowledgement theo cấu hình container.

Khi khởi chạy ứng dụng, bạn kỳ vọng thấy log `Da nhan message: Xin chao tu Spring AMQP`. Nếu không thấy ngay, kiểm tra kết nối, listener và queue trong Management UI. Vì consumer lấy message rất nhanh, số message trong queue có thể trở lại **0** trước khi bạn kịp nhìn trên trang quản trị.

**Đây là ví dụ gửi/nhận tối thiểu**, chưa bao gồm publisher confirms, retry, dead-letter, idempotency hoặc phân quyền riêng cho service. Phần xử lý lỗi và cấu hình production cần được bổ sung ở các bài chuyên sâu.

## 9. Xử lý sự cố thường gặp

### 9.1. Truy cập `localhost:15672` không được

Kiểm tra theo thứ tự:

~~~bash
docker compose ps
docker compose logs --tail=100 rabbitmq
docker compose exec rabbitmq rabbitmq-diagnostics -q ping
~~~

Nguyên nhân và cách nhận diện:

- Container chưa chạy hoặc restart liên tục: xem log.
- Broker vẫn trong quá trình khởi động: health có thể đang `starting`.
- Port mapping chưa đúng: kiểm tra `ports` và `docker compose ps`.
- Một container/service khác đã chiếm cổng 15672: Compose có thể báo `port is already allocated` hoặc `bind: address already in use`.
- Đang thử truy cập cổng `5672` bằng trình duyệt: đổi sang **15672**.

Nếu hệ thống đang có RabbitMQ khác chiếm 5672 hoặc 15672, có thể thay đổi **cổng phía host**, ví dụ `127.0.0.1:5673:5672` và `127.0.0.1:15673:15672`. Khi đó app chạy trên host phải dùng AMQP port **5673** và UI sẽ ở **http://localhost:15673**; port **trong container** vẫn là 5672/15672.

### 9.2. Đăng nhập sai dù đã sửa mật khẩu trong Compose

`RABBITMQ_DEFAULT_USER` và `RABBITMQ_DEFAULT_PASS` được dùng để **khởi tạo** trạng thái broker. Nếu volume đã có dữ liệu, đổi hai biến này **không đồng nghĩa** với đổi password của user đang tồn tại.

Để xem user:

~~~bash
docker compose exec rabbitmq rabbitmqctl list_users
~~~

Với lab hiện có dữ liệu, thay đổi mật khẩu theo cơ chế quản trị user của RabbitMQ (UI/Admin hoặc CLI với quyền phù hợp). Chỉ khi bạn **chủ động muốn reset lab và chấp nhận mất dữ liệu**, `docker compose down -v` mới đưa dữ liệu về trạng thái mới trên lần tạo tiếp theo.

### 9.3. Java báo `Connection refused`

Phân biệt ba trường hợp:

| Biểu hiện | Cần kiểm tra |
| --- | --- |
| Ứng dụng trên host kết nối tới `localhost:5672` thất bại | Container, port mapping, firewall, log RabbitMQ |
| Ứng dụng trong container kết nối tới `localhost:5672` thất bại | Sửa host thành `rabbitmq` khi cùng mạng Compose |
| Đúng host/port nhưng báo `ACCESS_REFUSED` / authentication failure | User/password, vhost, permissions |

`rabbitmq` là DNS name nội bộ của Compose; ứng dụng chạy trực tiếp trên host thường kết nối qua `localhost` với host port đã publish.

### 9.4. Message không đến queue

Kiểm tra:

1. Publisher có dùng đúng **exchange** không?
2. Routing key có khớp **binding** không? Với default exchange, routing key thường chính là tên queue.
3. Queue có tồn tại trong **đúng virtual host** không?
4. Message đã được một consumer khác lấy nhanh hay chưa?
5. Có nhầm giữa **Ready** và **Unacked** không?

Khi sau này dùng direct/topic exchange, cần tự tạo binding phù hợp. Message publish vào exchange nhưng không có tuyến đến queue có thể không vào queue nào; việc publish thành công ở cấp API không chứng minh đã có consumer xử lý. Phần publisher confirms và mandatory returns giúp nghiên cứu sâu hơn về tình huống này.

### 9.5. Container báo lỗi tài nguyên hoặc không khởi động

- Kiểm tra dung lượng ổ đĩa khả dụng cho Docker volume.
- Kiểm tra memory của Docker Desktop/host.
- Xem log với `docker compose logs rabbitmq`.
- Xem trạng thái node, listener và alarms bằng `rabbitmq-diagnostics` khi broker còn hoạt động.
- Nếu dùng lại dữ liệu volume từ một phiên bản RabbitMQ cũ, tìm hiểu **quy tắc nâng cấp phiên bản** trước khi đổi image tag.

Không nên giải quyết sự cố bằng cách xóa volume trước khi xác định dữ liệu có cần giữ hay không.

## 10. Những lưu ý vận hành và bảo mật sau khi lab chạy thành công

Mặc dù chỉ mới khởi chạy broker, các khía cạnh sau sẽ ảnh hưởng trực tiếp đến các bài học RabbitMQ nâng cao:

### 10.1. Độ bền dữ liệu

- Named volume giúp dữ liệu tồn tại sau khi container được tạo lại.
- Queue durable và persistent message liên quan đến khả năng giữ message qua restart, nhưng **không tự bảo đảm đúng một lần xử lý nghiệp vụ**.
- Publisher confirms cho publisher biết broker xác nhận publish theo cơ chế tương ứng.
- Consumer acknowledgement xác nhận xử lý lượt giao message ở phía consumer; cần kiểm soát redelivery và idempotency.

### 10.2. Retry, dead-letter và tránh xử lý lặp

Từ lab nền, có thể mở rộng bằng cách tạo exchange/queue, thêm dead-letter exchange (DLX), cấu hình retry có delay và thử nack/requeue. Tránh requeue vô hạn khi lỗi không thể tự phục hồi vì có thể tạo vòng lặp tiêu thụ CPU và bão message.

### 10.3. Quorum queue và cluster

Một node RabbitMQ chạy trong Docker **không phải cluster có tính sẵn sàng cao**. Quorum queue được thiết kế để lưu trữ có nhân bản theo mô hình đồng thuận khi có đủ các node; việc tạo quorum queue trên một node không tự tạo khả năng chịu lỗi node. Các bài về cluster cần xem xét định danh node, cookie, network, số node và quorum thực tế.

### 10.4. Giới hạn tải

Theo dõi `messages_ready`, `messages_unacknowledged`, consumer count và tốc độ publish/deliver/ack. Khi kết nối client thực, dùng **prefetch** và concurrency phù hợp để tránh dồn công việc quá mức lên consumer, cơ sở dữ liệu hoặc API downstream.

### 10.5. Bảo mật

- Ví dụ chỉ mở cổng trên `127.0.0.1`; **không mở 15672 ra Internet**.
- Tài khoản `labuser` chỉ mang ý nghĩa thực hành. Trong môi trường thật, dùng user riêng, vhost riêng và quyền tối thiểu.
- Bật TLS cho kết nối cần bảo mật; HTTP và AMQP không TLS trong bài không phù hợp để truyền secret qua mạng không tin cậy.
- Không đặt mật khẩu thật trực tiếp trong file Compose được commit.
- Theo dõi disk/memory alarms và có kế hoạch backup/recovery; volume không thay thế backup.

## 11. Checklist hoàn thành bài

Tự kiểm tra các tiêu chí sau:

- [ ] `docker version` kết nối được Docker daemon.
- [ ] `docker compose version` hiển thị Compose V2.
- [ ] `docker run` khởi chạy RabbitMQ và `rabbitmq-diagnostics -q ping` thành công.
- [ ] Mở được **http://localhost:15672** và đăng nhập bằng tài khoản lab.
- [ ] Tạo queue `lab.hello`, publish message qua default exchange và get message thành công.
- [ ] Dừng/xóa container của `docker run` để giải phóng cổng.
- [ ] `docker compose up -d` khởi chạy service và healthcheck đạt trạng thái khỏe.
- [ ] Tạo queue durable `lab.persist`, publish persistent message, sau đó `down`/`up -d` mà vẫn thấy dữ liệu.
- [ ] Giải thích được khác biệt `localhost:5672` với `rabbitmq:5672` khi kết nối từ host và container.
- [ ] Có thể chạy ví dụ Spring AMQP và quan sát consumer nhận message.

### Câu hỏi tự kiểm tra

1. Tại sao `docker ps` báo container đang chạy chưa đủ chứng minh publisher/consumer có thể trao đổi message?
2. Tại sao Management UI dùng cổng 15672 nhưng Spring AMQP thường dùng cổng 5672?
3. Vì sao có hai service cùng network Compose thì chúng nên dùng hostname `rabbitmq`?
4. Điều gì xảy ra với dữ liệu khi chạy `docker compose down`, và khác gì với `docker compose down -v`?
5. Vì sao sửa `RABBITMQ_DEFAULT_PASS` không nhất thiết đổi mật khẩu của tài khoản đã được tạo trong volume?
6. Queue durable và message persistent có thay thế publisher confirms và consumer acknowledgements không?
7. Nếu publish một message nhưng `messages_ready` luôn là 0, bạn sẽ kiểm tra điều gì trước khi kết luận message bị mất?

## 12. Tóm lược

Bạn đã có hai cách dựng broker RabbitMQ 4.x trên máy cục bộ: `docker run` phù hợp để thử nhanh; `docker compose` giúp lưu cấu hình khởi chạy, cổng, user, volume và healthcheck. Việc **đăng nhập Management UI, tạo queue, publish rồi consume message** mới xác minh luồng AMQP căn bản; nhìn container ở trạng thái chạy là chưa đủ.

Với nền tảng này, bạn có thể tiếp tục viết Java/Spring AMQP publisher và consumer, xây dựng exchange–queue–binding, rồi thực hành publisher confirm, consumer acknowledgement, retry, dead-letter, quorum queue, giới hạn tải, bảo mật và triển khai nhiều node.

### Tài liệu tham khảo chính thức

- [RabbitMQ — Installing RabbitMQ (Docker)](https://www.rabbitmq.com/docs/download)
- [Docker Hub — RabbitMQ Official Image](https://hub.docker.com/_/rabbitmq)
- [RabbitMQ — Management Plugin](https://www.rabbitmq.com/docs/management)
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms)
- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues)
- [Docker Docs — Docker Compose CLI](https://docs.docker.com/compose/reference/)
