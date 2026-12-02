# Tạo tài khoản thực hành và giới hạn truy cập của tài khoản guest

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Giải thích vì sao RabbitMQ có tài khoản `guest` mặc định nhưng chỉ cho phép kết nối từ loopback của node RabbitMQ.
- Tạo người dùng và virtual host riêng để học exchange, queue, binding và routing.
- Phân biệt xác thực với phân quyền, quyền `configure`/`write`/`read` với tag truy cập giao diện quản trị.
- Kết nối ứng dụng Java hoặc Spring AMQP bằng tài khoản lab thay vì dùng chung tài khoản quản trị.
- Kiểm tra lỗi thường gặp khi đăng nhập, truy cập vhost và thao tác lên tài nguyên chưa được cấp quyền.

## 1. Vì sao nên dùng tài khoản lab riêng?

RabbitMQ là một **message broker**: ứng dụng gửi (*publisher*) công bố thông điệp, broker định tuyến qua exchange/binding đến queue và ứng dụng nhận (*consumer*) xử lý thông điệp. Trong hệ thống tích hợp bất đồng bộ, broker thường phục vụ nhiều ứng dụng. Mỗi ứng dụng nên có danh tính và phạm vi quyền rõ ràng để tránh thao tác nhầm lên tài nguyên của dịch vụ khác.

Hai khái niệm cần phân biệt:

1. **Authentication — xác thực:** broker nhận diện ai đang kết nối, ví dụ thông qua username và password.
2. **Authorization — phân quyền:** broker quyết định người dùng đã xác thực có được kết nối vào virtual host, khai báo queue, publish vào exchange hoặc consume từ queue hay không.

Một client có thể xác thực đúng nhưng vẫn nhận `ACCESS_REFUSED` vì thiếu quyền trên một queue/exchange. Ngược lại, biết tên queue không có nghĩa được phép đọc thông điệp trong đó.

Trong bài này ta sẽ tạo một **virtual host** `rabbitmq_lab` và một **user** `lab_student`, sau đó cấp quyền chỉ cho các tài nguyên có tên bắt đầu bằng `lab.`. Cách thiết lập này đủ để thực hành các ví dụ Java Client/Spring AMQP, đồng thời minh họa nguyên tắc **ít quyền nhất** (*least privilege*).

## 2. Tài khoản mặc định `guest`

Các cài đặt RabbitMQ phổ biến thường có một user mặc định tên `guest`, mật khẩu `guest`; user này thường có tag `administrator` và quyền rộng trên vhost mặc định `/`. Vì thông tin đăng nhập được biết rộng rãi, RabbitMQ **mặc định chỉ cho phép `guest` kết nối từ địa chỉ loopback của chính node RabbitMQ**.

### 2.1. Hiểu đúng từ “localhost”

| Nơi chạy client | `guest` có được kết nối theo mặc định? | Giải thích |
|---|---|---|
| Cùng node RabbitMQ, kết nối đến loopback `127.0.0.1` | Thường có | Broker thấy nguồn kết nối là loopback |
| Máy khác trong cùng LAN | Không | Nguồn không phải loopback của broker |
| Container hoặc máy ảo khác | Không, nếu broker thấy nguồn không phải loopback | Mỗi môi trường có không gian mạng riêng |
| Trình duyệt trên máy host qua cổng Docker publish | Không nên giả định có | NAT/proxy có thể làm địa chỉ nguồn broker nhìn thấy khác loopback |
| Node khác trong cụm RabbitMQ | Không, nếu địa chỉ nguồn không phải loopback của node nhận | Tư cách thành viên cluster không miễn giới hạn tài khoản |

Giới hạn này thuộc chính sách `loopback_users` của broker, không phải tính năng riêng của Java Client hay Spring AMQP. Nó áp dụng cho tình huống client kết nối đến node RabbitMQ qua những đường đi mạng khác nhau.

Ví dụ, RabbitMQ chạy trong Docker trên laptop. Dù người dùng mở `http://localhost:15672` ở máy host, request có thể đi qua Docker NAT, nên broker có thể xem đó là kết nối không thuộc loopback của container. Khi đó đăng nhập `guest` có thể bị từ chối dù giao diện web đã tải xong.

**Không nên nới chính sách để cho `guest` đăng nhập từ xa chỉ nhằm khắc phục lỗi lab.** Đặc biệt không được mở cổng RabbitMQ cho mạng ngoài khi vẫn giữ mật khẩu mặc định. Hướng phù hợp là **tạo tài khoản mới với mật khẩu riêng và cấp quyền cần thiết**.

## 3. Chuẩn bị RabbitMQ để thực hành

Bài học giả định bạn có một RabbitMQ node hoạt động và quyền chạy `rabbitmqctl` trên node đó. Có thể dùng RabbitMQ cài trực tiếp, container hoặc môi trường lab đã chuẩn bị ở bài trước.

Nếu chưa có broker và muốn dùng Docker trên máy cá nhân, ví dụ sau khởi tạo RabbitMQ với Management UI và **chỉ công bố hai cổng trên loopback của host**:

```powershell
docker run -d --name rabbitmq-lab --hostname rabbitmq-lab -p 127.0.0.1:5672:5672 -p 127.0.0.1:15672:15672 rabbitmq:4-management
```

| Cổng | Vai trò |
|---|---|
| `5672/TCP` | AMQP 0-9-1 listener, thường dùng cho RabbitMQ Java Client/Spring AMQP |
| `15672/TCP` | Giao diện quản trị HTTP khi plugin `rabbitmq_management` được bật |

Ví dụ dùng image có hậu tố `management` để có Management UI. Nếu máy đã có RabbitMQ hoặc container `rabbitmq-lab`, **không tạo thêm container trùng tên/cổng**; dùng môi trường hiện có.

Kiểm tra broker:

```powershell
docker ps
docker exec rabbitmq-lab rabbitmq-diagnostics ping
```

Các lệnh phía dưới dùng `docker exec rabbitmq-lab` vì ví dụ đặt tên container như vậy. Nếu RabbitMQ cài trực tiếp, chạy phần lệnh `rabbitmqctl` ngay trên host/node. Nếu container có tên khác, thay đúng tên container của bạn.

### Mô hình xác thực và phân quyền

```mermaid
flowchart TD
    A[Java / Spring AMQP client] -->|Tên user + mật khẩu| B[(RabbitMQ)]
    B --> C{Xác thực hợp lệ?}
    C -->|Không| D[Từ chối đăng nhập]
    C -->|Có| E{Có quyền vào vhost?}
    E -->|Không| F[Từ chối truy cập vhost]
    E -->|Có| G{Có quyền trên exchange / queue?}
    G -->|Có| H[Cho phép publish / consume / declare]
    G -->|Không| I[ACCESS_REFUSED]
```

**Virtual host (vhost)** là không gian logic dành cho exchange, queue, binding và quyền truy cập. Vhost không phải một máy ảo hay cluster độc lập; các vhost vẫn sử dụng chung tài nguyên của broker/cluster.

## 4. Tạo virtual host và tài khoản thực hành

Ta sử dụng các giá trị minh họa:

| Đối tượng | Giá trị | Mục đích |
|---|---|---|
| Vhost | `rabbitmq_lab` | Cô lập tài nguyên lab |
| User | `lab_student` | Danh tính học viên hoặc ứng dụng demo |
| Exchange | `lab.events` | Nơi publisher gửi thông điệp |
| Queue | `lab.hello` | Nơi consumer nhận thông điệp |
| Phạm vi tên được thao tác | `^lab[.].*` | Chỉ cho phép tài nguyên mang tiền tố `lab.` |

### Bước 1 — Tạo vhost

```powershell
docker exec rabbitmq-lab rabbitmqctl add_vhost rabbitmq_lab
docker exec rabbitmq-lab rabbitmqctl list_vhosts
```

Vhost `rabbitmq_lab` tách tài nguyên thực hành khỏi vhost mặc định `/`. Tạo vhost không tự động cấp quyền cho mọi user.

### Bước 2 — Tạo user với mật khẩu riêng

```powershell
docker exec rabbitmq-lab rabbitmqctl add_user lab_student "THAY_BANG_MAT_KHAU_MANH"
docker exec rabbitmq-lab rabbitmqctl list_users
```

**Hãy thay** `THAY_BANG_MAT_KHAU_MANH` bằng mật khẩu thực hành mạnh do bạn đặt, không dùng lại `guest`/`guest`. Cú pháp trên minh họa cách truyền mật khẩu qua CLI; mật khẩu trong đối số lệnh có thể xuất hiện trong lịch sử terminal hoặc danh sách tiến trình. Với môi trường dùng chung/sản xuất, dùng cách cấp bí mật an toàn phù hợp phiên bản RabbitMQ, không lưu mật khẩu thật vào mã nguồn, bài lab chia sẻ hoặc repository.

Sau khi thêm user, `list_users` cho biết user và tag, **không hiển thị mật khẩu**. User vừa tạo chưa nhất thiết được truy cập vào bất kỳ vhost nào.

### Bước 3 — Cấp quyền trên đúng vhost

```powershell
docker exec rabbitmq-lab rabbitmqctl set_permissions -p rabbitmq_lab lab_student "^lab[.].*" "^lab[.].*" "^lab[.].*"
docker exec rabbitmq-lab rabbitmqctl list_user_permissions lab_student
docker exec rabbitmq-lab rabbitmqctl list_permissions -p rabbitmq_lab
```

Thứ tự tham số của `set_permissions` là:

```text
rabbitmqctl set_permissions -p <vhost> <user> <configure-regex> <write-regex> <read-regex>
```

| Quyền | Mục đích thường gặp | Ví dụ trong lab |
|---|---|---|
| `configure` | Khai báo/xóa/chỉnh các tài nguyên mà thao tác đòi quyền cấu hình | Khai báo queue `lab.hello` hoặc exchange `lab.events` |
| `write` | Publish tới exchange và một số thao tác binding | Gửi message đến `lab.events` |
| `read` | Đọc/consume từ queue và một số thao tác binding | Consumer đọc `lab.hello` |

Quyền được kiểm tra **theo thao tác trên từng tài nguyên**; một thao tác như tạo binding có thể cần kết hợp quyền trên cả exchange và queue. Người dùng chỉ được cấp quyền cho vhost `rabbitmq_lab`, không tự động có quyền trong vhost `/`.

Regex `^lab[.].*` khớp tên bắt đầu bằng `lab.` như `lab.events` hay `lab.hello`. Nó **không khớp** `orders.events` hoặc `private.queue`. Dấu `[.]` chỉ một dấu chấm thật; nếu dùng dấu `.` đơn lẻ trong regex thì nó có thể khớp bất kỳ ký tự nào.

Một lab hoàn toàn cô lập đôi khi dùng ba regex `.*` để cấp mọi quyền trong vhost. Tuy nhiên, giới hạn theo tên như bài này giúp học cách tránh cấp quá rộng. Với hệ thống thật, có thể tách user chỉ gửi vào exchange định trước và user chỉ đọc queue định trước, thay vì cấp quyền khai báo tài nguyên cho cả hai.

### Bước 4 — Cho phép truy cập Management UI

```powershell
docker exec rabbitmq-lab rabbitmqctl set_user_tags lab_student management
docker exec rabbitmq-lab rabbitmqctl list_users
```

Tag `management` cho phép user sử dụng những chức năng Management UI mà tag này hỗ trợ. **Tag không thay thế quyền `configure`/`write`/`read`**. User không cần `administrator` chỉ để gửi/nhận thông điệp; không nên cấp tag quản trị cao cho ứng dụng nghiệp vụ.

Nếu đang dùng một bản cài đặt không bật plugin Management, gán tag cũng không khiến giao diện web tự xuất hiện. Phải bảo đảm `rabbitmq_management` được bật và cổng web được truy cập theo chính sách mạng.

## 5. Kiểm tra tài khoản bằng Management UI

Với cấu hình Docker mẫu, mở địa chỉ:

`http://localhost:15672`

Đăng nhập bằng username `lab_student` và **mật khẩu bạn đã tạo**, không dùng `guest`. Chọn vhost `rabbitmq_lab` để thao tác; tạo một exchange kiểu `direct` tên `lab.events` và một queue tên `lab.hello`, sau đó tạo binding từ exchange đến queue với routing key `lab.hello`.

**Kết quả mong đợi:** user đăng nhập được vào giao diện, thấy những tài nguyên được phép của `rabbitmq_lab` và tạo được topology có tên thuộc phạm vi `lab.`. User không tự nhiên có quyền vào vhost `/`; khi cố tạo queue `private.queue` trong `rabbitmq_lab`, quyền `configure` không khớp nên broker từ chối.

Một số lỗi phân quyền khi làm việc qua AMQP sẽ khiến **channel bị đóng**; nếu đang thử nghiệm qua Java, hãy mở channel mới trước lần thử tiếp theo.

Nếu trang quản trị không mở được, hãy kiểm tra container, port mapping, plugin Management, tường lửa và listener trước khi kết luận sai mật khẩu. Nếu truy cập được trang nhưng đăng nhập thất bại, xem username/password và log broker. Nếu đăng nhập thành công mà thao tác không được, kiểm tra **vhost** và **regex của quyền**.

## 6. Kết nối bằng RabbitMQ Java Client

Để kiểm tra tài khoản thực hành, có thể dùng thư viện `com.rabbitmq:amqp-client` trong một dự án Java. Chương trình dưới đây sử dụng AMQP 0-9-1 để tạo exchange/queue, binding, publish một thông điệp và đọc lại thông điệp đó.

Đầu tiên, đặt biến môi trường `RABBITMQ_PASSWORD` bằng mật khẩu của `lab_student` trong môi trường chạy ứng dụng. Không hardcode mật khẩu trong source code.

```java
import com.rabbitmq.client.BuiltinExchangeType;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import com.rabbitmq.client.GetResponse;
import com.rabbitmq.client.MessageProperties;

import java.nio.charset.StandardCharsets;

public class RabbitMqLabConnection {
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

        try (Connection connection = factory.newConnection();
             Channel channel = connection.createChannel()) {

            channel.exchangeDeclare("lab.events", BuiltinExchangeType.DIRECT, true);
            channel.queueDeclare("lab.hello", true, false, false, null);
            channel.queueBind("lab.hello", "lab.events", "lab.hello");

            channel.confirmSelect();
            channel.basicPublish(
                    "lab.events",
                    "lab.hello",
                    MessageProperties.PERSISTENT_TEXT_PLAIN,
                    "Xin chao RabbitMQ".getBytes(StandardCharsets.UTF_8)
            );
            channel.waitForConfirmsOrDie(5_000);
            System.out.println("Broker da xac nhan publish");

            GetResponse response = channel.basicGet("lab.hello", false);
            if (response != null) {
                String body = new String(response.getBody(), StandardCharsets.UTF_8);
                System.out.println("Da nhan: " + body);
                channel.basicAck(response.getEnvelope().getDeliveryTag(), false);
            }
        }
    }
}
```

**Giải thích các bước quan trọng:**

- `factory.setVirtualHost("rabbitmq_lab")` đảm bảo client dùng đúng không gian tài nguyên đã phân quyền. Kết nối vào vhost mặc định `/` bằng user này có thể bị từ chối do chưa được cấp quyền.
- `exchangeDeclare`, `queueDeclare` và `queueBind` cần các quyền tương ứng trên những tài nguyên `lab.*`.
- `basicPublish` gửi thông điệp vào exchange theo routing key `lab.hello`. Binding chuyển thông điệp đến queue.
- `confirmSelect` + `waitForConfirmsOrDie` là một ví dụ **publisher confirm**: broker xác nhận việc publish ở phạm vi tương ứng, **không chứng minh một consumer đã thực thi nghiệp vụ**.
- `basicGet("lab.hello", false)` đọc một thông điệp bằng chế độ xác nhận thủ công; `basicAck` xác nhận sau khi chương trình xử lý xong phần minh họa. Trong ứng dụng thực tế, chỉ ack sau khi kết quả nghiệp vụ đã được lưu an toàn và cần tính đến xử lý trùng khi thông điệp được phát lại.

Chương trình chỉ minh họa kết nối/quyền trong lab, chưa triển khai retry, dead-letter, giới hạn tải, xử lý lỗi nghiệp vụ hay cấu hình chịu lỗi của quorum queue. Các phần này thuộc những bài thực hành chuyên sâu tiếp theo.

### Cấu hình tương ứng cho Spring AMQP

Trong ứng dụng Spring Boot có dependency `spring-boot-starter-amqp`, cấu hình `application.yml` có thể viết như sau:

```yaml
spring:
  rabbitmq:
    host: localhost
    port: 5672
    username: lab_student
    password: ${RABBITMQ_PASSWORD}
    virtual-host: rabbitmq_lab
```

`RabbitTemplate`, `@RabbitListener` và những bean khai báo queue/exchange của Spring AMQP sẽ sử dụng thông tin kết nối này. Nếu Spring Boot chạy **trong container khác**, `localhost` là chính container ứng dụng, không phải container RabbitMQ: hãy thay bằng tên dịch vụ RabbitMQ trên Docker network chung hoặc hostname có thể định tuyến đến broker.

## 7. Thực hành kiểm tra quyền được cấp và bị từ chối

Sau khi xác minh user hoạt động, hãy thực hiện từng thử nghiệm bằng `lab_student`:

| Thử nghiệm | Kết quả dự kiến | Bài học |
|---|---|---|
| Đăng nhập UI với đúng username/password | Thành công nếu Management bật và tag hợp lệ | Xác thực và quyền truy cập giao diện |
| Kết nối AMQP vào `rabbitmq_lab` | Thành công | User có quyền ở vhost phù hợp |
| Khai báo exchange `lab.events` | Thành công | `configure` regex khớp |
| Khai báo queue `lab.hello` | Thành công | `configure` regex khớp |
| Publish vào `lab.events` | Thành công nếu exchange tồn tại | `write` regex khớp |
| Đọc queue `lab.hello` | Thành công nếu queue tồn tại và có thông điệp | `read` regex khớp |
| Khai báo queue `orders.private` | Bị từ chối | `configure` regex không khớp |
| Kết nối tới vhost `/` khi chưa cấp quyền | Bị từ chối | Quyền thuộc từng vhost |
| Dùng `guest` từ máy khác node RabbitMQ | Bị từ chối theo mặc định | Hạn chế loopback của user mặc định |

**Phân biệt nhóm lỗi:**

- *Không thể mở kết nối TCP:* sai hostname/cổng, broker chưa chạy, firewall, network, listener hoặc TLS.
- *Đăng nhập bị từ chối:* sai thông tin xác thực, user chưa được tạo hoặc chính sách `guest`/loopback đang chặn.
- *Đúng mật khẩu nhưng vhost không hợp lệ hoặc không có quyền:* kiểm tra `set_permissions -p ...`.
- *Kết nối được nhưng `ACCESS_REFUSED` khi declare/publish/consume:* kiểm tra tên tài nguyên thực tế, regex `configure`/`write`/`read` và thao tác yêu cầu quyền nào.

### Lệnh CLI để quan sát trạng thái

```powershell
docker exec rabbitmq-lab rabbitmqctl list_users
docker exec rabbitmq-lab rabbitmqctl list_vhosts
docker exec rabbitmq-lab rabbitmqctl list_user_permissions lab_student
docker exec rabbitmq-lab rabbitmqctl list_permissions -p rabbitmq_lab
docker exec rabbitmq-lab rabbitmqctl list_queues -p rabbitmq_lab name messages consumers
```

`list_queues` cho biết những queue có trên vhost và số thông điệp/consumer tương ứng. Nếu không tìm thấy `lab.hello`, kiểm tra chương trình có khai báo đúng queue, đúng vhost và đã chạy thành công chưa.

## 8. Nguyên tắc bảo mật khi vượt khỏi môi trường lab

Các thao tác trong bài chỉ là bước đầu để học phân quyền; khi đưa RabbitMQ vào hệ thống tích hợp thật, cần:

1. **Không dùng `guest` cho ứng dụng từ xa.** Mỗi dịch vụ hoặc nhóm nhiệm vụ nên có user/credentials riêng để có thể thu hồi quyền mà không làm hỏng ứng dụng khác.
2. **Không cấp `administrator` theo thói quen.** Một publisher chỉ gửi vào exchange đã tồn tại có thể không cần `configure` hoặc tag quản trị. Consumer chỉ đọc queue thường không cần quyền tạo mọi tài nguyên.
3. **Thiết kế vhost theo ranh giới môi trường/ứng dụng.** Vhost cô lập logic và quyền truy cập nhưng không cấp CPU/đĩa riêng hay bảo vệ khỏi mọi ảnh hưởng tải trên cùng cluster.
4. **Lưu mật khẩu an toàn.** Dùng mật khẩu mạnh và secret manager hoặc cơ chế cấp secret phù hợp. Tránh commit mật khẩu, token, connection URI chứa secret vào Git và tránh in ra log.
5. **Giới hạn truy cập mạng.** Chỉ mở listener AMQP và Management đến những nơi thực sự cần; ràng buộc IP, firewall và load balancer phù hợp.
6. **Cấu hình TLS khi cần.** Authentication bằng mật khẩu không đồng nghĩa thông tin được mã hóa trên đường truyền. Trên mạng không đáng tin cậy, cần TLS và kiểm tra chứng chỉ.
7. **Giám sát truy cập và vận hành.** Quan sát lỗi đăng nhập, số connection/channel, quyền bất thường, backlog queue, consumer acknowledgement, publisher confirm và độ trễ xử lý.
8. **Thử nghiệm trong cụm.** Xác minh các node dùng cùng cấu hình xác thực/phân quyền thích hợp, cách client khôi phục kết nối và hành vi khi node không sẵn sàng.

### Dọn tài nguyên khi không còn dùng

Chỉ khi đã xác minh không có ứng dụng hoặc bài học nào còn cần `rabbitmq_lab`, có thể xóa **tài khoản và vhost lab của riêng bạn**:

```powershell
docker exec rabbitmq-lab rabbitmqctl delete_user lab_student
docker exec rabbitmq-lab rabbitmqctl delete_vhost rabbitmq_lab
```

**Cảnh báo:** xóa vhost sẽ xóa exchange, queue, binding và thông điệp thuộc vhost đó. Không chạy lệnh dọn nếu chuẩn bị học các bài gửi/nhận, publisher confirm, consumer acknowledgement hoặc retry trong cùng môi trường.

## 9. Câu hỏi tự kiểm tra

**Câu 1.** RabbitMQ chạy trong Docker trên máy cá nhân, tại sao có lúc đăng nhập `guest` qua `localhost:15672` không thành công?

**Gợi ý:** Broker có thể nhìn thấy nguồn kết nối qua mạng Docker/NAT, không phải loopback của node RabbitMQ.

**Câu 2.** Vì sao cấp tag `management` chưa đủ để user khai báo queue?

**Gợi ý:** Tag quản lý khả năng truy cập giao diện; quyền `configure` trong vhost được kiểm tra riêng.

**Câu 3.** Regex `^lab[.].*` có cho phép tạo queue `orders.invoice` không?

**Đáp án:** Không. Queue đó không bắt đầu bằng tiền tố `lab.`.

**Câu 4.** Ứng dụng Spring Boot dùng đúng tài khoản nhưng báo thiếu quyền khi publish vào `orders.events`. Nên kiểm tra gì?

**Gợi ý:** Kiểm tra vhost, exchange có tồn tại không và regex `write` có khớp tên `orders.events` không. Theo cấu hình bài này, tên đó nằm ngoài phạm vi quyền.

**Câu 5.** Khi publish thành công và broker trả publisher confirm, có thể coi consumer đã cập nhật cơ sở dữ liệu chưa?

**Đáp án:** Chưa. Confirm liên quan đến giai đoạn broker xử lý publish, còn việc xử lý nghiệp vụ và xác nhận nhận thông điệp là các bước khác.

## 10. Tổng kết

RabbitMQ kiểm tra **danh tính người kết nối**, sau đó kiểm tra **vhost** và **quyền thao tác** trước khi cho phép khai báo, publish hoặc consume. Quyền `configure`, `write`, `read` được áp dụng bằng regex theo vhost; tag như `management` điều khiển chức năng giao diện và không tự cấp quyền tài nguyên.

User mặc định `guest` có giới hạn loopback để tránh bị lạm dụng từ xa. Với phòng lab, cách làm phù hợp là tạo **user riêng, mật khẩu riêng, virtual host riêng và quyền đủ dùng**, rồi kết nối bằng RabbitMQ Java Client hoặc Spring AMQP. Đây là nền tảng cho các bài tiếp theo về exchange, routing, publisher confirm, consumer acknowledgements, retry/dead-letter, quorum queue và vận hành RabbitMQ.
