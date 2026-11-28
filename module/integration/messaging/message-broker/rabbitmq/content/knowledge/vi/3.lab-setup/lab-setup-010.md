# Dọn tài nguyên thực hành: phân biệt purge, delete và xóa volume

**Chương:** Môi trường thực hành  
**Module:** RabbitMQ — nền tảng nhắn tin bất đồng bộ, exchange, queue, binding, routing và thực hành gửi/nhận với Java hoặc Spring AMQP.

Sau một buổi thử publisher confirm, consumer acknowledgement, retry, dead-letter hay quorum queue, RabbitMQ có thể còn hàng nghìn thông điệp, queue thử nghiệm, binding cũ hoặc dữ liệu được lưu trong Docker volume. Nếu nhầm giữa **purge queue**, **delete queue** và **xóa volume**, người học có thể xóa thiếu, tưởng đã reset nhưng dữ liệu vẫn còn, hoặc xóa quá phạm vi bài thực hành.

Bài này hướng dẫn dọn dẹp theo mức tác động, sử dụng một môi trường RabbitMQ độc lập. Trọng tâm là **biết thao tác nào xóa thông điệp, thao tác nào xóa tài nguyên logic và thao tác nào xóa dữ liệu lưu trữ của cả broker lab**, đồng thời tự kiểm chứng kết quả.

> **Phạm vi:** chỉ thử các lệnh xóa trên môi trường lab do bạn sở hữu, với tên queue và Docker Compose project đã được kiểm tra. Các lệnh xóa không có nút hoàn tác chung. Không thực hiện ví dụ xóa volume trên broker đang chia sẻ hoặc đang phục vụ nghiệp vụ thật.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt **message**, **queue**, **exchange**, **binding**, **virtual host (vhost)** và **Docker volume**.
2. Nêu chính xác tác động của `purge`, `delete queue`, `delete exchange`, `docker compose down` và `docker compose down -v`.
3. Hiểu vì sao **purge không xóa thông điệp đang unacknowledged**, và vì sao một queue có thể đầy trở lại ngay sau khi purge.
4. Dùng Management UI, `rabbitmqctl`, HTTP API và Java client AMQP 0.9.1 để dọn một queue thử nghiệm.
5. Kiểm tra topology và dữ liệu tồn tại sau mỗi thao tác, không kết luận chỉ từ một thông báo “success”.
6. Chọn mức dọn dẹp đúng cho các bài retry/DLQ, quorum queue, kiểm thử tải, bảo mật và cluster.

## 2. Một hệ RabbitMQ có những lớp tài nguyên nào?

Trong RabbitMQ, publisher gửi thông điệp đến **exchange**, exchange định tuyến theo **binding** đến **queue**, và consumer nhận từ queue.

```mermaid
flowchart LR
    P["Publisher Java / Spring AMQP"] -->|"routing key"| E{"Exchange<br/>lab.cleanup.events"}
    E -->|"binding lab.alpha"| A[("Queue A<br/>lab.cleanup.alpha")]
    E -->|"binding lab.beta"| B[("Queue B<br/>lab.cleanup.beta")]
    A --> CA["Consumer A"]
    B --> CB["Consumer B"]
    S[("Broker state trên volume<br/>metadata + dữ liệu được lưu bền")] -.-> E
    S -.-> A
    S -.-> B
```

Mỗi đối tượng có phạm vi riêng:

| Đối tượng | Ý nghĩa | Có thể còn lại sau khi dọn? |
|---|---|---|
| **Message** | Dữ liệu nghiệp vụ đang chờ hoặc đã giao cho consumer | Có thể xóa bằng purge nếu còn ở trạng thái Ready |
| **Queue** | Đối tượng nhận, lưu và phân phối message cho consumer | Vẫn tồn tại sau purge |
| **Exchange** | Đối tượng định tuyến thông điệp | Vẫn tồn tại sau purge hoặc delete queue |
| **Binding** | Liên kết từ exchange đến queue/exchange khác | Vẫn tồn tại sau purge; binding liên quan đến queue bị xóa cũng biến mất khi delete queue |
| **Virtual host** | Không gian tên và ranh giới quyền của topology | Không bị xóa bởi purge/delete queue |
| **User, permission, policy** | Cấu hình truy cập và hoạt động broker | Không bị xóa bởi purge/delete queue |
| **Docker container** | Tiến trình/đóng gói đang chạy broker | Có thể bị thay thế trong khi dữ liệu named volume được giữ |
| **Docker volume** | Nơi lưu dữ liệu ngoài writable layer của container | Có thể giữ queue/message và metadata broker qua lần tạo lại container |

Cần phân biệt **durable** và **persistent**:

- Queue `durable` được khai báo để tồn tại qua restart broker; chỉ riêng thuộc tính `durable` chưa bảo đảm tất cả message trong queue được giữ.
- Message `persistent` có thể được lưu bền khi dùng queue và cơ chế xác nhận phù hợp, nhưng publisher confirm, kiểu queue, lưu trữ và failure mode vẫn quan trọng.
- **Purge** là yêu cầu xóa có chủ ý. Một queue durable với message persistent vẫn mất các message Ready đã bị purge.

Với broker chạy bằng Docker, nơi lưu dữ liệu RabbitMQ thường là `/var/lib/rabbitmq` bên trong container. Nếu thư mục này được gắn với **named volume**, việc thay container không đồng nghĩa với xóa dữ liệu đó.

## 3. So sánh nhanh các mức dọn dẹp

| Thao tác | Message Ready | Message Unacked | Queue | Exchange và binding liên quan | Cấu hình, vhost, dữ liệu broker khác |
|---|---|---|---|---|---|
| **Purge queue A** | Xóa các Ready đang có trong A | **Không xóa** delivery đang chờ ack | **Giữ A** | Giữ nguyên | Giữ nguyên |
| **Delete queue A** | Xóa dữ liệu của A | Delivery thuộc A không còn được queue duy trì; tác động đã xảy ra ở consumer không hoàn tác | **Xóa A** | Binding trỏ tới A bị gỡ; exchange còn | Các queue và tài nguyên khác giữ nguyên |
| **Delete exchange E** | Thông điệp đã nằm ở các queue đích vẫn còn | Không tự thay đổi trạng thái ack của queue | Giữ queue | **Xóa E** và các binding liên quan | Các tài nguyên khác giữ nguyên |
| **`docker compose stop`** | Không chủ động xóa | Không phải lệnh xóa message | Giữ nếu container/storage còn | Giữ | Container được dừng, có thể khởi động lại |
| **`docker compose down`** | Thường giữ nếu nằm trong **named volume** còn tồn tại | Trạng thái giao hàng bị ngắt; dữ liệu còn phụ thuộc độ bền | Metadata/data trên volume còn | Metadata trên volume còn | Xóa container/network do Compose quản lý, mặc định **giữ named volumes** |
| **`docker compose down -v`** | Xóa cùng dữ liệu broker trong volume bị gỡ | Không cứu được tác động nghiệp vụ đã làm bên ngoài broker | Xóa metadata queue của broker nằm trên volume bị gỡ | Xóa topology/metadata nằm trên volume bị gỡ | **Xóa cả named volumes khai báo trong Compose project và anonymous volumes gắn container**, ngoại trừ external volumes |

Đây là bảng tác động đối với lab một broker lưu toàn bộ dữ liệu RabbitMQ trên volume riêng. Nếu container không gắn volume bền, dữ liệu trong writable layer có thể mất ngay khi xóa container. Nếu dùng **bind mount** hoặc **external volume**, `down -v` không tự xóa dữ liệu host/external tương ứng.

Quy tắc lựa chọn:

- Muốn **giữ topology, làm rỗng backlog thử nghiệm** → purge.
- Muốn **bỏ queue thử nghiệm và binding của nó** → delete queue.
- Muốn **bỏ exchange không còn dùng** → delete exchange sau khi xem các binding phụ thuộc.
- Muốn **dừng, rồi chạy lại môi trường với dữ liệu cũ** → `stop` hoặc `down` khi có named volume.
- Muốn **khởi tạo broker lab từ đầu**, bao gồm metadata và thông điệp trên volume của project → `down -v` sau khi xác minh đúng Compose project và volume.

## 4. Purge: xóa các message còn ở trạng thái Ready

Một queue có các trạng thái quan sát quan trọng:

- **Ready:** thông điệp đang ở queue, có thể được giao cho consumer.
- **Unacked:** thông điệp đã được giao nhưng broker chưa nhận xác nhận xử lý từ consumer; thường xuất hiện khi consumer dùng manual acknowledgement.
- **Total:** trong các chỉ số thông dụng, tổng số Ready và Unacked, nhưng cần xem từng chỉ số để hiểu bản chất.

Ví dụ tại thời điểm kiểm tra queue `lab.cleanup.alpha` có 5 Ready và 2 Unacked:

```text
Trước purge:
Ready   = 5
Unacked = 2
Total   = 7

Purge queue lab.cleanup.alpha

Ngay sau purge (nếu không có publish/requeue mới):
Ready   = 0
Unacked = 2
Total   = 2
```

### 4.1. Tại sao Unacked không biến mất?

Theo AMQP 0.9.1 và HTTP API của RabbitMQ, purge áp dụng cho message **Ready**, không áp dụng cho delivery đã giao mà chưa ack. Sau purge:

1. Nếu consumer xử lý thành công rồi ack, delivery Unacked được xác nhận và gỡ bỏ như bình thường.
2. Nếu consumer mất kết nối trước ack, broker **có thể đưa delivery đó trở lại queue** để giao lại. Queue trông như “có message mới” dù bạn vừa purge.
3. Nếu publisher vẫn chạy, message mới tiếp tục được đưa vào queue ngay sau purge.

```mermaid
sequenceDiagram
    participant P as Publisher
    participant Q as Queue
    participant C as Consumer
    participant O as Người thực hành

    P->>Q: Publish 5 message
    Q->>C: Giao 2 message
    Note over Q,C: Ready = 3, Unacked = 2
    O->>Q: Purge
    Note over Q: Ready = 0
    Note over C: 2 delivery vẫn chờ ack
    C--xQ: Mất kết nối trước ack
    Note over Q: Có thể requeue 2 delivery
    P->>Q: Publish message mới
    Note over Q: Ready có thể tăng trở lại
```

**Hệ quả thực tế:** nếu muốn kết quả dọn dẹp ổn định, nên dừng publisher và consumer của **riêng lab này**, kiểm tra cả `messages_ready` lẫn `messages_unacknowledged`, xử lý các delivery còn treo, rồi mới purge. Chỉ pause publisher mà để consumer đang giữ message chưa ack cũng chưa đủ.

### 4.2. Purge có đưa thông điệp vào DLQ không?

**Không mặc định.** Purge là hành động xóa chủ động, không phải một nguyên nhân dead-letter thông thường như reject/nack với `requeue=false`, hết TTL của message, vượt giới hạn queue hay vượt delivery limit của quorum queue.

Vì thế, **không dùng purge để mô phỏng retry hoặc dead-letter**. Nếu muốn quan sát cơ chế dead-letter, hãy tạo một message thử trong queue đã cấu hình DLX, sau đó cho consumer reject với `requeue=false` hoặc thực hiện tình huống TTL/delivery-limit tương ứng. Việc xóa hẳn queue cũng không có nghĩa message của queue được tự chuyển vào DLQ.

### 4.3. Khi nào nên purge?

Purge phù hợp khi một bài lab tải đã tạo backlog giả và bạn muốn dùng lại queue, binding, consumer config cho lần chạy tiếp theo. Purge cũng hữu ích khi thử lại bài routing nhưng muốn loại bỏ message từ lần thử trước.

Không nên purge queue chứa sự kiện cần audit, đơn hàng đang chờ xử lý, yêu cầu thanh toán, outbox/retry chưa xử lý, hoặc DLQ cần điều tra. Purge không có rollback như `DELETE FROM ...` bên trong một database transaction của ứng dụng.

## 5. Delete queue: xóa đối tượng và toàn bộ dữ liệu thuộc queue

**Delete queue** xóa chính queue và dữ liệu mà queue quản lý. Những binding có queue đó là đích cũng bị gỡ. Exchange và những queue khác không bị xóa bởi hành động này.

Ví dụ có exchange `lab.cleanup.events` đang định tuyến tới hai queue:

```text
lab.cleanup.events
  ├─[lab.alpha]─> lab.cleanup.alpha
  └─[lab.beta]──> lab.cleanup.beta
```

Nếu **delete `lab.cleanup.alpha`**:

```text
lab.cleanup.events
  └─[lab.beta]──> lab.cleanup.beta
```

Exchange `lab.cleanup.events` vẫn tồn tại và các message đã có ở `lab.cleanup.beta` vẫn nguyên. Sau đó, publisher gửi routing key `lab.alpha` có thể không được route đến queue nào nếu không có binding khác phù hợp.

Có hai tình huống dễ gây hiểu nhầm:

- **Ứng dụng tự khai báo lại queue:** Spring AMQP có thể tự declare queue từ bean/`RabbitAdmin` khi kết nối; Java client cũng có thể `queueDeclare` khi start. Bạn vừa delete queue nhưng ít lâu sau đã thấy queue xuất hiện trở lại. Đó là ứng dụng tạo mới; không phải delete thất bại.
- **Consumer đang làm tác vụ:** xóa queue không hoàn tác email đã gửi, dữ liệu đã commit hoặc yêu cầu HTTP đã chạy trong ứng dụng. Trước khi xóa queue đang sử dụng, phải phối hợp tắt/thoát consumer và publisher của chính bài lab.

RabbitMQ hỗ trợ xóa queue có điều kiện như `if-unused` (không có consumer) và `if-empty`. Cần đọc chính xác định nghĩa của phiên bản công cụ; chẳng hạn `rabbitmqctl delete_queue --if-empty` dùng điều kiện không còn message **Ready**, vì vậy **đừng hiểu tùy chọn này là xác nhận toàn bộ delivery Unacked bằng 0**. Kiểm tra thêm `messages_unacknowledged` và `consumers` trước thao tác.

### 5.1. Delete exchange khác delete queue

Delete exchange loại bỏ điểm định tuyến cùng các binding liên quan nhưng **không tự xóa** các queue đã từng nhận thông điệp, và **không xóa** những message đang nằm trong các queue đó.

Khi một bài lab không cần topology nữa, có thể dọn:

1. Dừng client đang khai báo lại topology.
2. Xác minh queue và exchange chỉ thuộc lab.
3. Xóa các queue thử nghiệm cần bỏ.
4. Xóa exchange tự tạo không còn ai sử dụng.
5. Xác minh những queue/exchange của bài khác vẫn tồn tại.

Không xóa các exchange mặc định `amq.*` hoặc exchange không tên `""`. Những exchange hệ thống không phục vụ như một “thư mục rác” để xóa cho sạch màn hình.

## 6. Xóa Docker container và xóa dữ liệu trên volume khác nhau thế nào?

Ví dụ Docker Compose khai báo một volume riêng cho RabbitMQ:

```yaml
name: rabbitmq-cleanup-lab

services:
  rabbitmq:
    image: rabbitmq:4.4.1-management
    container_name: rabbitmq-cleanup-lab
    hostname: rabbitmq-cleanup-lab
    ports:
      - "127.0.0.1:5672:5672"
      - "127.0.0.1:15672:15672"
    environment:
      RABBITMQ_DEFAULT_USER: labuser
      RABBITMQ_DEFAULT_PASS: labpass
    volumes:
      - rabbitmq_data:/var/lib/rabbitmq

volumes:
  rabbitmq_data:
```

Đặt file trên thành `compose.yml` trong **một thư mục lab riêng**. Compose project được đặt tên tường minh là `rabbitmq-cleanup-lab`; Docker thường tạo named volume là `rabbitmq-cleanup-lab_rabbitmq_data`. Kiểm tra tên thực tế bằng `docker volume ls` trước khi có bất kỳ lệnh xóa nào.

### 6.1. Bốn lệnh có kết quả khác nhau

| Lệnh | Container | Network Compose | Named volume `rabbitmq_data` | Thông điệp/metadata đã lưu bền trên volume |
|---|---|---|---|---|
| `docker compose stop` | Dừng nhưng giữ container | Giữ | Giữ | Giữ nếu lưu thành công |
| `docker compose start` | Khởi động container đã dừng | Sử dụng network có sẵn | Giữ | Đọc lại state cũ |
| `docker compose down` | Xóa container | Xóa network do project quản lý | **Giữ** | Thường có lại khi `up` |
| `docker compose down -v` | Xóa container | Xóa network do project quản lý | **Xóa volume do project quản lý** | **Mất dữ liệu lưu trên volume bị xóa** |

`docker compose up -d` sau `down -v` tạo volume mới và broker khởi tạo trạng thái mới. Những queue, exchange tự tạo, vhost, user, permission, policies và persistent messages nằm trong dữ liệu broker cũ sẽ không trở lại trừ khi có ứng dụng tự tạo lại hoặc có cơ chế import/restore.

**Ba ngoại lệ cần nhớ:**

- **Bind mount** như `./data:/var/lib/rabbitmq`: `down -v` không xóa thư mục `./data` trên host.
- **External volume** khai báo `external: true`: Compose không xóa volume do nó không sở hữu.
- **Không có volume**: xóa container có thể khiến dữ liệu trong writable layer mất; đừng dùng cách này nếu muốn lưu qua lần thay container.

Lệnh `docker volume prune` có phạm vi **toàn Docker host**, có thể ảnh hưởng đến project khác. Bài này **không sử dụng** lệnh đó. Tương tự, không dùng `docker system prune --volumes` như phương tiện “dọn một RabbitMQ lab”.

### 6.2. Vì sao đổi user/password trong Compose nhưng broker vẫn dùng tài khoản cũ?

Các biến `RABBITMQ_DEFAULT_USER` và `RABBITMQ_DEFAULT_PASS` được sử dụng khi trạng thái broker được khởi tạo lần đầu theo cơ chế image. Nếu named volume đã chứa dữ liệu và user, thay biến môi trường rồi `up -d` không nhất thiết thay đổi user hiện có.

Lựa chọn phù hợp là dùng RabbitMQ CLI/UI để chỉnh tài khoản trên broker đang chạy; với lab dùng một lần, có thể reset volume khi đã xác nhận không cần giữ dữ liệu cũ. Không reset volume để “sửa password” ở môi trường thật khi chưa có kế hoạch giữ/khôi phục dữ liệu.

## 7. Chuẩn bị bài lab hai queue để quan sát phạm vi xóa

**Yêu cầu:** Docker Engine/Desktop và Docker Compose plugin; cổng 5672, 15672 của máy lab chưa bị chiếm; môi trường được phép xóa sạch. Nếu một bài thực hành khác đang chạy trên các cổng đó, đổi **host port** hoặc chọn máy khác.

Thao tác tại thư mục chứa `compose.yml` của lab ở Mục 6:

```shell
docker compose config
docker compose up -d
docker compose ps
docker exec rabbitmq-cleanup-lab rabbitmq-diagnostics -q ping
```

Truy cập `http://127.0.0.1:15672`, đăng nhập `labuser` / `labpass`. Đây chỉ là thông tin minh họa cho máy học; không dùng mật khẩu này ở mạng chia sẻ hoặc production.

### 7.1. Khai báo topology

Qua **Management UI**:

1. Vào **Exchanges**, tạo exchange tên `lab.cleanup.events`, loại `direct`, `Durable=true`, `Auto-delete=false`.
2. Vào **Queues and Streams**, tạo queue `lab.cleanup.alpha` với `Durable=true` và queue `lab.cleanup.beta` cũng với `Durable=true`. Với lab này dùng loại **classic**, không tạo consumer ở giai đoạn chuẩn bị.
3. Trở lại exchange `lab.cleanup.events`, phần bindings thêm:
   - Destination queue `lab.cleanup.alpha`, routing key `lab.alpha`.
   - Destination queue `lab.cleanup.beta`, routing key `lab.beta`.
4. Mở trang từng queue và ghi lại `Ready=0`, `Unacked=0`, `Consumers=0`.

Ta có:

```mermaid
flowchart TB
  E["Direct exchange: lab.cleanup.events"]
  E -->|"lab.alpha"| A["Queue: lab.cleanup.alpha"]
  E -->|"lab.beta"| B["Queue: lab.cleanup.beta"]
```

### 7.2. Publish dữ liệu mẫu

Tại trang exchange `lab.cleanup.events`, dùng mục **Publish message**:

- Gửi ba lần với routing key `lab.alpha`; payload lần lượt `alpha-1`, `alpha-2`, `alpha-3`.
- Gửi hai lần với routing key `lab.beta`; payload `beta-1`, `beta-2`.
- Không chạy consumer trong bài kiểm tra ban đầu.

Kiểm tra bằng UI hoặc CLI:

```shell
docker exec rabbitmq-cleanup-lab rabbitmqctl list_queues -p / name messages_ready messages_unacknowledged consumers
```

Chờ một lát để số liệu cập nhật. Nếu môi trường độc lập và không có consumer, kết quả kỳ vọng:

| Queue | Ready | Unacked | Consumers |
|---|---:|---:|---:|
| `lab.cleanup.alpha` | 3 | 0 | 0 |
| `lab.cleanup.beta` | 2 | 0 | 0 |

Nếu các con số không khớp, kiểm tra lại exchange, binding, routing key, vhost, có consumer đang kết nối hay không và publisher có thật sự route được message không. **Không thực hiện bước xóa** khi chưa hiểu trạng thái ban đầu.

## 8. Thí nghiệm 1 — Purge chỉ một queue

Đang có ba message ở `lab.cleanup.alpha` và hai message ở `lab.cleanup.beta`.

Trong Management UI, mở **Queues and Streams → lab.cleanup.alpha**, tìm thao tác **Purge Messages** và xác nhận. Tên/vị trí nút có thể khác tùy phiên bản giao diện.

Tương đương bằng CLI (chỉ chọn **một cách** để thực hiện một lần purge):

```shell
docker exec rabbitmq-cleanup-lab rabbitmqctl purge_queue -p / lab.cleanup.alpha
```

Đọc lại:

```shell
docker exec rabbitmq-cleanup-lab rabbitmqctl list_queues -p / name messages_ready messages_unacknowledged consumers
```

**Kết quả mong đợi:**

| Tài nguyên | Trước purge | Sau purge |
|---|---|---|
| `lab.cleanup.alpha` | Tồn tại, Ready=3 | **Vẫn tồn tại**, Ready=0 |
| `lab.cleanup.beta` | Tồn tại, Ready=2 | **Vẫn tồn tại**, Ready=2 |
| `lab.cleanup.events` | Tồn tại | **Vẫn tồn tại** |
| Hai binding | Tồn tại | **Vẫn tồn tại** |
| Docker named volume | Tồn tại | **Vẫn tồn tại** |

Gửi thêm một message `alpha-4` vào `lab.cleanup.events` với routing key `lab.alpha`. Nếu binding không bị thay đổi, `lab.cleanup.alpha` lại có một message Ready. Đây là bằng chứng trực tiếp cho thấy **purge làm rỗng message hiện có, nhưng không ngừng định tuyến message mới vào queue**.

> **Lưu ý đọc kết quả:** nếu có consumer đang giữ message Unacked hoặc publisher đang gửi liên tục, số Ready có thể khác 0 ngay cả sau purge. Đó là một hành vi cần phân tích, không nhất thiết là lỗi lệnh purge.

## 9. Thí nghiệm 2 — Delete queue nhưng giữ exchange và queue khác

Ở cuối thí nghiệm 1, `lab.cleanup.alpha` đã được tạo và có thể lại nhận `alpha-4`. Xác minh không có consumer đang sử dụng queue. Sau đó, mở queue trong Management UI và chọn **Delete**.

Hoặc dùng CLI:

```shell
docker exec rabbitmq-cleanup-lab rabbitmqctl delete_queue -p / lab.cleanup.alpha
```

Kiểm tra:

```shell
docker exec rabbitmq-cleanup-lab rabbitmqctl list_queues -p / name messages_ready messages_unacknowledged consumers
docker exec rabbitmq-cleanup-lab rabbitmqctl list_exchanges -p / name type
```

**Kết quả mong đợi:**

| Tài nguyên | Sau delete queue A |
|---|---|
| `lab.cleanup.alpha` | **Không còn trong danh sách queue** |
| Message `alpha-4` từng nằm trong A | Không còn |
| Binding `lab.alpha` → A | Không còn |
| `lab.cleanup.beta` và `beta-1`, `beta-2` | Vẫn còn |
| `lab.cleanup.events` | Vẫn còn |
| User `labuser`, vhost `/`, Docker volume | Vẫn còn |

Nếu bạn tiếp tục publish routing key `lab.alpha` trong khi không có binding đích, RabbitMQ có thể không đưa message vào queue nào. Với publisher AMQP 0.9.1, có thể cấu hình `mandatory` và xử lý returned message để phát hiện trường hợp không được định tuyến; **publisher confirm một mình không chứng minh đã route thành công**.

### 9.1. Biến thể: xóa có điều kiện

Khi queue vẫn đang tồn tại, RabbitMQ cung cấp tùy chọn:

```shell
docker exec rabbitmq-cleanup-lab rabbitmqctl delete_queue -p / lab.cleanup.beta --if-empty --if-unused
```

Lệnh trên chỉ thích hợp **sau khi đã kiểm tra** queue có thể xóa; trong thí nghiệm, `lab.cleanup.beta` còn hai message Ready nên điều kiện `--if-empty` sẽ không đạt. Đó là **kết quả mong đợi**, không phải một lỗi cần sửa bằng cách bỏ điều kiện tùy tiện.

Để tiếp tục quan sát, bạn có thể kiểm tra các chỉ số, rồi chủ động purge `lab.cleanup.beta` nếu đúng mục tiêu dọn toàn bộ message thử nghiệm, sau đó thực hiện delete có điều kiện:

```shell
docker exec rabbitmq-cleanup-lab rabbitmqctl purge_queue -p / lab.cleanup.beta
docker exec rabbitmq-cleanup-lab rabbitmqctl delete_queue -p / lab.cleanup.beta --if-empty --if-unused
```

Cần nhớ: `if-empty` của CLI được mô tả theo việc không có message **Ready**, không thay cho kiểm tra Unacked. Luôn xác nhận cả consumers và Unacked trước khi xóa.

### 9.2. Khi nào xóa exchange?

Sau khi các queue thử đã được xóa, exchange tùy chỉnh `lab.cleanup.events` vẫn còn. Nếu không còn binding hoặc publisher nào phụ thuộc, có thể xóa bằng **Management UI → Exchanges → lab.cleanup.events → Delete**.

Với HTTP API, cũng có endpoint delete exchange; bài này ưu tiên thao tác UI để người học kiểm tra trực tiếp các binding. Không xóa exchange đang dùng chung giữa nhiều bài hoặc nhiều ứng dụng.

## 10. Thí nghiệm 3 — Down rồi up: named volume vẫn giữ trạng thái

Để quan sát rõ hiệu ứng, **tạo lại** ít nhất một queue và một message trong Management UI, chẳng hạn queue durable `lab.cleanup.persist` và payload `keep-me` qua default exchange với routing key `lab.cleanup.persist`.

Ghi lại trạng thái queue và kiểm tra volume đang được gắn:

```shell
docker inspect rabbitmq-cleanup-lab --format "{{json .Mounts}}"
docker volume ls
```

Kỳ vọng volume tên gần với `rabbitmq-cleanup-lab_rabbitmq_data` được mount vào `/var/lib/rabbitmq`. Nếu thấy bind mount hoặc volume khác, cần điều chỉnh cách hiểu thí nghiệm theo cấu hình thực tế.

Dừng và gỡ container/network Compose:

```shell
docker compose down
docker volume ls
```

Quan sát: volume **vẫn còn**. Tạo lại container:

```shell
docker compose up -d
docker exec rabbitmq-cleanup-lab rabbitmq-diagnostics -q ping
docker exec rabbitmq-cleanup-lab rabbitmqctl list_queues -p / name messages_ready messages_unacknowledged
```

**Kết quả mong đợi:** queue durable `lab.cleanup.persist` và message persistent đã lưu bền trong volume vẫn còn, với điều kiện message đã được broker nhận và ghi bền trước khi dừng. Nếu dùng UI để publish, cần bảo đảm delivery mode persistent và có cơ chế xác nhận phù hợp khi muốn kiểm chứng độ bền một cách nghiêm túc; chỉ nhìn thấy message trong UI trước khi dừng chưa thay thế bài kiểm tra publisher confirm.

Bài này nhằm minh họa rằng **xóa container không đồng nghĩa với xóa named volume**. Cũng lưu ý broker có thể tự tái tạo topology khi ứng dụng Java/Spring khởi động và khai báo tài nguyên, nên luôn kiểm tra có client nào đang chạy cùng lúc không.

## 11. Thí nghiệm 4 — Down -v: đặt lại trạng thái của broker lab

Đây là bước có phạm vi lớn nhất. Chỉ làm khi chắc chắn **toàn bộ RabbitMQ trong Compose project này là dữ liệu thử nghiệm có thể bỏ**.

Trước khi thao tác, xác minh:

1. Bạn đang ở **đúng thư mục** chứa `compose.yml` với `name: rabbitmq-cleanup-lab`.
2. `docker compose config` hiển thị đúng service `rabbitmq` và named volume `rabbitmq_data`.
3. `docker inspect rabbitmq-cleanup-lab --format "{{json .Mounts}}"` chỉ ra nơi broker đang lưu dữ liệu.
4. `docker volume ls` cho thấy volume thuộc đúng project.
5. Không có bài học khác, container khác hoặc người khác đang dùng chung broker/volume đó.
6. Bạn không cần giữ queue, DLQ, event thử nghiệm, user, policies hoặc lịch sử dữ liệu cũ.

Sau đó, trong thư mục Compose của **lab riêng**, chạy:

```shell
docker compose down -v
docker volume ls
```

Quan sát: volume được Compose quản lý cho `rabbitmq_data` không còn. Khởi tạo lại:

```shell
docker compose up -d
docker exec rabbitmq-cleanup-lab rabbitmq-diagnostics -q ping
docker exec rabbitmq-cleanup-lab rabbitmqctl list_queues -p / name messages_ready messages_unacknowledged
docker exec rabbitmq-cleanup-lab rabbitmqctl list_exchanges -p / name type
```

**Kết quả mong đợi:** các queue/exchange `lab.cleanup.*` tự tạo trước đó không còn. RabbitMQ vẫn có **những exchange hệ thống hoặc được tạo mặc định**; “broker sạch” không có nghĩa danh sách exchange hoàn toàn rỗng. User mặc định cho lab có thể được khởi tạo theo environment của Compose mới.

Điểm mấu chốt:

- `down -v` xóa **toàn bộ volumes thuộc phạm vi Compose project theo quy tắc của Compose**, không có lựa chọn “chỉ xóa một queue”.
- Nếu có nhiều service trong cùng Compose và mỗi service có volume riêng, `down -v` cũng có thể xóa dữ liệu của **các service khác** trong project. Tách RabbitMQ lab ra project độc lập là cách giảm phạm vi.
- Lệnh không xóa external volumes hoặc thư mục host được bind mount.
- Sau khi gỡ volume không có nút “undo”; chỉ có thể khôi phục từ nguồn dữ liệu/bản sao lưu đã tồn tại trước đó và có quy trình restore phù hợp.

## 12. Thao tác tương đương bằng HTTP API và Java

Ngoài Management UI/CLI, RabbitMQ cung cấp HTTP API quản trị để điều khiển queue.

### 12.1. HTTP API: phân biệt hai đường dẫn DELETE

Trong môi trường lab này, vhost mặc định `/` phải được mã hóa URL thành `%2F`.

**Đọc trạng thái queue trước khi xóa**:

```shell
curl -u labuser:labpass \
  "http://127.0.0.1:15672/api/queues/%2F/lab.cleanup.alpha"
```

**Purge một queue**, giữ queue và topology:

```shell
curl -u labuser:labpass -X DELETE \
  "http://127.0.0.1:15672/api/queues/%2F/lab.cleanup.alpha/contents"
```

**Delete chính queue**:

```shell
curl -u labuser:labpass -X DELETE \
  "http://127.0.0.1:15672/api/queues/%2F/lab.cleanup.alpha"
```

**Delete queue có điều kiện** (chỉ khi không có message Ready và không có consumer, theo điều kiện được API hỗ trợ):

```shell
curl -u labuser:labpass -X DELETE \
  "http://127.0.0.1:15672/api/queues/%2F/lab.cleanup.alpha?if-empty=true&if-unused=true"
```

Các lệnh `curl` trên dùng cú pháp tiếp dòng của shell kiểu Bash (Linux, macOS, Git Bash, WSL). Trên Windows PowerShell, dùng `curl.exe` và viết lệnh trên **một dòng**; trong PowerShell 5.x, `curl` có thể là alias của `Invoke-WebRequest` nên không nên giả định các option `-u`/`-X` hoạt động như GNU curl.

HTTP API cần Management plugin bật và quyền phù hợp. Không gọi các endpoint DELETE trên môi trường đang chạy thật chỉ để “thử có hoạt động không”. Dùng GET để xác minh tên queue và vhost trước, sau đó kiểm tra lại GET/list queues sau thao tác.

**Nhận diện đường dẫn:**

| HTTP method và endpoint | Ý nghĩa |
|---|---|
| `GET /api/queues/%2F/lab.cleanup.alpha` | Đọc trạng thái một queue |
| `DELETE /api/queues/%2F/lab.cleanup.alpha/contents` | **Purge message Ready** trong queue |
| `DELETE /api/queues/%2F/lab.cleanup.alpha` | **Delete queue** |
| `DELETE /api/exchanges/%2F/lab.cleanup.events` | **Delete exchange** |
| `DELETE /api/queues/%2F/lab.cleanup.alpha?if-empty=true&if-unused=true` | Xóa queue có điều kiện |

Đây là lý do không thể hiểu một lệnh “DELETE” trong HTTP API chỉ từ HTTP method. Phải đọc **endpoint/resource path** và tham số.

### 12.2. Java client AMQP 0.9.1

Với dependency `com.rabbitmq:amqp-client` và một `Channel` đã kết nối đúng vhost, các thao tác tương ứng là:

```java
import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.Channel;

public class LabCleanupOperations {
    public static void purgeLabQueue(Channel channel) throws Exception {
        AMQP.Queue.PurgeOk result =
                channel.queuePurge("lab.cleanup.alpha");

        System.out.println(
                "Messages purged: " + result.getMessageCount());
    }

    public static void deleteLabQueue(Channel channel) throws Exception {
        AMQP.Queue.DeleteOk result =
                channel.queueDelete("lab.cleanup.alpha");

        System.out.println(
                "Messages affected by delete: " + result.getMessageCount());
    }
}
```

Đây là **hai thao tác thay thế nhau** để học sự khác nhau, không chạy cả hai liên tiếp nếu muốn quan sát kết quả purge giữ lại queue. Java client yêu cầu kết nối và quyền đủ để xóa. Việc delete queue qua Java API cũng không xóa Docker volume hoặc broker.

Trong Spring AMQP, `RabbitAdmin` có phương thức `purgeQueue(...)` và `deleteQueue(...)`; tên thao tác giống nhau nhưng cần quan sát tham số, chế độ chờ phản hồi và policy triển khai của dự án. Không đặt các lệnh cleanup vào `@PostConstruct` hoặc hook khởi động ứng dụng production: một lần restart có thể trở thành hành động xóa dữ liệu ngoài ý muốn.

## 13. Các tình huống dễ làm kết quả quan sát sai

### 13.1. Purge xong vẫn thấy Ready tăng

Nguyên nhân thường là publisher vẫn gửi, consumer trả delivery Unacked về queue, hoặc ứng dụng có retry republish. Cần dừng nguồn phát trong phạm vi lab, chờ trạng thái ổn định và kiểm tra cả `Ready`, `Unacked`, `Consumers`.

### 13.2. Delete xong queue xuất hiện lại

Kiểm tra application startup có gọi `queueDeclare` hay Spring `RabbitAdmin` có tự khai báo không. Nếu có, queue mới được tạo ra bởi ứng dụng. Muốn thử delete “trống thật”, dừng ứng dụng đang khai báo queue trước.

### 13.3. Sau `docker compose down` message vẫn còn

Đó là điều **đúng mong đợi** khi broker dùng named volume chứa metadata và message bền. `down` chủ yếu gỡ container/network; nó không mặc định gỡ named volumes.

### 13.4. Sau `docker compose down -v` message vẫn còn

Kiểm tra xem bạn có đang dùng **đúng project Compose** không, broker có gắn **external volume/bind mount** không, hoặc sau khi khởi động ứng dụng đã tự publish/declare lại. Đừng xóa thêm một volume không rõ tên; hãy inspect mount và project thực tế.

### 13.5. Xóa queue nhưng số message ở queue khác không giảm

Một message có thể được định tuyến tới nhiều queue nhờ binding. Mỗi queue quản lý bản giao của mình; xóa queue A không buộc queue B phải mất bản message đã được định tuyến đến B.

### 13.6. Muốn “dọn DLQ” bằng purge

Purge DLQ nghĩa là **bỏ các message thất bại đang chờ điều tra**. Trước khi xóa, nên xác nhận đã xử lý nguyên nhân lỗi, có danh sách message cần replay và không còn bằng chứng cần giữ. Với một DLQ chỉ chứa dữ liệu thử nghiệm, purge có thể phù hợp; với DLQ nghiệp vụ, cần quy trình triage và kiểm toán.

### 13.7. Muốn giải phóng disk ngay bằng purge

Dung lượng đĩa broker không nhất thiết giảm tức thì bằng đúng số byte message vừa purge. Cơ chế lưu trữ, segment log, compaction, checkpoint, snapshot và kiểu queue quyết định thời điểm thu hồi. Đặc biệt với **quorum queue**, unacked delivery và log segment có thể trì hoãn việc thu hồi đĩa. Cần theo dõi tài nguyên theo thời gian, không dùng `down -v` để “giải phóng disk” trên một cluster đang có dữ liệu cần giữ.

## 14. Dọn lab có retry, dead-letter, quorum queue và cluster

Chọn thứ tự dọn theo quan hệ phụ thuộc và bằng chứng cần giữ.

| Kiểu bài lab | Cần chú ý trước khi dọn | Hướng phù hợp |
|---|---|---|
| **Exchange / binding / routing** | Có queue khác dùng chung exchange không? | Xóa queue và exchange chỉ thuộc bài sau khi xác minh không còn phụ thuộc |
| **Publisher confirm** | Có publish chưa được xác nhận/không được route? | Đợi hoặc ghi nhận kết quả confirm/return; chỉ dọn message kiểm thử sau khi xác nhận |
| **Consumer ack** | Có delivery Unacked do consumer treo không? | Ngắt đúng consumer thử nghiệm, kiểm tra redelivery trước purge |
| **Retry / DLQ** | DLQ còn dữ liệu để điều tra/replay? | Giữ lại bằng chứng cần thiết; chỉ purge khi dữ liệu được phép bỏ |
| **Quorum queue** | Có replica/leader, log segment, message chưa ack? | Purge/delete theo hỗ trợ của queue; không dựa vào thay đổi disk tức thì để kết luận |
| **Giới hạn tải / flow control** | Producer có đang liên tục bơm tải? | Dừng phát, theo dõi drain, sau đó mới purge hoặc delete |
| **TLS, user, permissions** | Mất config sẽ ảnh hưởng bài khác? | Chỉnh/xóa user hoặc policy thuộc lab; không reset cả volume dùng chung |
| **Cluster nhiều node** | Dữ liệu được lưu trên nhiều node/volume? | Dùng quy trình quản trị cluster và backup/restore; không tự xem xóa một volume như xóa toàn cluster |

**Đặc biệt với quorum queue:** purge và delete là các thao tác được hỗ trợ, nhưng dọn sạch message logic không đồng nghĩa với việc toàn bộ segment file lập tức biến mất. Trên cluster, xóa local volume của **một node** không phải phương pháp xóa queue phân tán; còn có nguy cơ làm node/cluster không thể hoạt động như mong đợi. Thực hành `down -v` chỉ nên dùng cho **single-node lab cô lập** mà nội dung volume có thể bỏ.

## 15. Quy trình dọn dẹp an toàn cho mỗi buổi học

Trước khi thực hiện một thao tác xóa, đi qua sáu câu hỏi sau:

1. **Đích là gì?** Ghi chính xác `vhost`, queue/exchange, Compose project và container/volume.
2. **Mức xóa mong muốn?** Chỉ Ready, cả queue, chỉ exchange, hay toàn broker lab?
3. **Ai đang kết nối?** Publisher/consumer có thể tái tạo message/queue ngay sau khi xóa không?
4. **Có dữ liệu cần giữ?** DLQ, retry, outbox, message phục vụ chấm bài, log cần phân tích?
5. **Có tài nguyên dùng chung?** Một exchange, vhost, Compose project hoặc volume có thể phục vụ bài khác?
6. **Đã có tiêu chí kiểm chứng?** Biết trạng thái mong đợi trước/sau thao tác, bao gồm `Ready`, `Unacked`, danh sách queue/exchange và volume?

Quy trình dọn của một lab đơn giản:

```mermaid
flowchart TD
    A["Xác nhận tài nguyên lab<br/>và dừng producer/consumer liên quan"] --> B{"Mục tiêu dọn?"}
    B -->|"Chỉ xóa message Ready"| C["Purge queue"]
    B -->|"Bỏ queue và binding"| D["Delete queue"]
    B -->|"Bỏ exchange riêng"| E["Delete exchange<br/>sau khi kiểm tra phụ thuộc"]
    B -->|"Reset broker lab"| F{"Có đúng Compose<br/>project/volume riêng?"}
    F -->|"Có"| G["docker compose down -v"]
    F -->|"Không rõ"| H["Dừng lại, inspect mount và project"]
    C --> I["Đọc lại Ready / Unacked"]
    D --> J["Kiểm tra queue và binding"]
    E --> K["Kiểm tra exchange và queue còn lại"]
    G --> L["docker compose up -d;<br/>kiểm tra trạng thái mới"]
```

### Các lệnh chỉ-đọc nên dùng trước/sau

```shell
# Kiểm tra các queue trong vhost mặc định:
docker exec rabbitmq-cleanup-lab rabbitmqctl list_queues -p / name messages_ready messages_unacknowledged consumers

# Kiểm tra exchange:
docker exec rabbitmq-cleanup-lab rabbitmqctl list_exchanges -p / name type

# Kiểm tra binding:
docker exec rabbitmq-cleanup-lab rabbitmqctl list_bindings -p /

# Kiểm tra volume gắn vào container:
docker inspect rabbitmq-cleanup-lab --format "{{json .Mounts}}"

# Xác nhận các volume tồn tại trên Docker host:
docker volume ls
```

Số liệu Management UI có thể cập nhật theo chu kỳ. Đọc lại nhiều lần nếu cần và phân biệt việc **thao tác đã hoàn tất** với việc **producer/consumer đang tạo trạng thái mới**.

## 16. Bài tập củng cố

### Bài 1 — Dự đoán trạng thái

Cho queue `q.orders` có 10 message Ready, 3 Unacked và 1 consumer đang chạy.

1. Nếu purge ngay, những message nào bị xóa? Consumer có bị hủy không?
2. Nếu consumer mất kết nối sau purge, Ready có thể lại tăng vì sao?
3. Nếu delete queue thay vì purge, binding trỏ vào queue và exchange nguồn thay đổi thế nào?
4. Nếu hệ thống dùng `down` với named volume, liệu queue durable có được lưu không?
5. Nếu dùng `down -v` nhưng volume được khai báo `external: true`, phần dữ liệu ở volume đó có tự bị xóa không?

**Gợi ý tự kiểm tra:** purge tác động tới Ready; Unacked cần được xử lý theo vòng đời ack/redelivery. Delete queue làm mất đối tượng queue và binding liên quan, không tự xóa exchange. Named volume có thể giữ dữ liệu qua `down`; external volume không bị `down -v` xóa.

### Bài 2 — Chọn đúng mức dọn

| Yêu cầu | Thao tác thích hợp |
|---|---|
| Xóa 50.000 message thử tải nhưng giữ queue và topology để test lại | **Purge** queue thử nghiệm, sau khi kiểm soát luồng publish/consume |
| Bỏ queue `lab.temp.email` và tất cả message của nó | **Delete queue** sau khi xác minh không dùng chung |
| Bỏ exchange `lab.tmp.events` khi các queue khác vẫn chứa message | **Delete exchange** nếu không có publisher/binding nào còn phụ thuộc; các queue vẫn còn |
| Tắt lab trong ngày, ngày mai chạy lại dùng dữ liệu cũ | **Stop** hoặc **Down** với named volume được giữ |
| Khởi tạo lại broker một node trong Compose project riêng từ đầu | **Down -v** sau khi xác minh chính xác volume và xác nhận dữ liệu có thể mất |
| Xem lại message thất bại trong DLQ | **Không purge trước khi điều tra/replay** |

### Bài 3 — Viết báo cáo kiểm chứng

Sau khi làm xong bốn thí nghiệm, ghi lại:

```text
Compose project: rabbitmq-cleanup-lab
Broker container: rabbitmq-cleanup-lab
Vhost: /

Trước purge:
  alpha Ready=3, Unacked=0
  beta  Ready=2, Unacked=0

Sau purge alpha:
  alpha còn tồn tại? ...
  alpha Ready/Unacked: ...
  beta còn 2 message? ...

Sau delete alpha:
  alpha còn tồn tại? ...
  binding lab.alpha còn? ...
  exchange lab.cleanup.events còn? ...
  beta còn? ...

Sau compose down / up:
  named volume có còn? ...
  queue durable/persistent message còn? ...

Sau compose down -v / up:
  volume cũ có còn? ...
  queue/exchange tự tạo trước đó còn? ...
  có ứng dụng nào tự declare lại? ...
```

Một báo cáo tốt không chỉ ghi “đã chạy lệnh” mà đối chiếu **trạng thái trước và sau** với mục tiêu dọn dẹp.

## 17. Ghi nhớ và tài liệu tham khảo

- **Purge queue:** xóa các message **Ready** trong queue, giữ queue, exchange và binding; không xóa Unacked đang chờ ack.
- **Delete queue:** xóa queue, message thuộc queue và binding liên quan; không tự xóa exchange, queue khác hay Docker volume.
- **Delete exchange:** xóa điểm định tuyến và binding của exchange; message đã nằm trong các queue khác vẫn ở đó.
- **Compose down:** dừng và gỡ container/network của project; **mặc định giữ named volume**. Dữ liệu được khôi phục hay không còn phụ thuộc cách lưu và độ bền message.
- **Compose down -v:** xóa các volume thuộc phạm vi Compose project theo quy tắc của Compose; có thể mất toàn bộ trạng thái RabbitMQ của lab trên volume đó. Không có rollback chung.
- **Một thao tác dọn chỉ thành công về mặt nghiệp vụ khi kết quả được kiểm tra lại**: Ready, Unacked, queue, binding, exchange và volume phải đúng với mục tiêu.

Tài liệu chính thức để xem thêm:

1. [RabbitMQ — Queues](https://www.rabbitmq.com/docs/queues): vòng đời, thuộc tính và các loại queue.
2. [RabbitMQ — HTTP API Reference](https://www.rabbitmq.com/docs/http-api-reference): phân biệt `DELETE /api/queues/{vhost}/{name}/contents` và `DELETE /api/queues/{vhost}/{name}`.
3. [RabbitMQ — rabbitmqctl Manual](https://www.rabbitmq.com/docs/man/rabbitmqctl.8): lệnh `purge_queue`, `delete_queue`, `list_queues`.
4. [RabbitMQ — Management Plugin](https://www.rabbitmq.com/docs/management): giao diện để quản trị topology và message.
5. [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx): những trường hợp thật sự gây dead-letter.
6. [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues): purge/delete quorum queue và lưu trữ dựa trên log.
7. [Docker — docker compose down](https://docs.docker.com/reference/cli/docker/compose/down/): chính sách xóa container, network và volume.
8. [Docker — Compose Quickstart](https://docs.docker.com/compose/gettingstarted/): ví dụ named volume tồn tại qua `down` và bị xóa khi `down -v`.

Các thao tác dọn dẹp thuộc **vòng đời tài nguyên**, không phải cơ chế xử lý lỗi nghiệp vụ. Học đúng phạm vi của từng lệnh giúp các bài RabbitMQ tiếp theo về routing, publisher confirm, acknowledgement, retry, dead-letter, quorum queue, bảo mật và vận hành cụm có kết quả thử nghiệm đáng tin cậy.
