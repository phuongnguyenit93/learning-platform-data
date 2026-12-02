# Policy, operator policy và optional arguments của client

Trong hệ thống nhắn tin bất đồng bộ với **RabbitMQ**, người phát triển thường đặt TTL, giới hạn chiều dài queue, dead-letter exchange hoặc loại queue bằng những tham số đi kèm lời gọi `queueDeclare(...)`. Một thời gian sau, đội vận hành muốn thay TTL hàng loạt, đặt giới hạn không cho queue phình quá lớn hoặc đổi dead-letter routing mà **không triển khai lại hàng chục dịch vụ Java/Spring Boot**. Đây là lý do RabbitMQ cung cấp **policy** và **operator policy** bên cạnh **optional arguments (`x-arguments`) do client khai báo**.

Ba nguồn cấu hình này có thể cùng tác động đến một queue, nhưng **không phải ba lớp ghi đè đơn giản từ trái sang phải**. RabbitMQ chọn policy theo tên resource và priority, áp quy tắc ưu tiên giữa client arguments và policy, rồi kết hợp giới hạn của operator policy theo từng tham số và loại queue. Nếu không nắm đúng quy tắc, ứng dụng dễ gặp `PRECONDITION_FAILED`, TTL không thay đổi như mong đợi, message bị dead-letter sớm hoặc queue bị giới hạn mà developer không biết.

Bài thuộc chương **Cấu hình và chính sách** trong module RabbitMQ. Ta sẽ dùng lệnh `rabbitmqctl`, Management API và Java/Spring AMQP để kiểm chứng thứ tự ưu tiên, cách cập nhật chính sách lúc runtime, giới hạn theo loại queue và cách vận hành an toàn khi có publisher confirms, consumer ACK, retry, DLQ, quorum queue và streams.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **optional arguments của client**, **user policy (policy)** và **operator policy** về mục đích, phạm vi, thời điểm áp dụng.
2. Giải thích `name`, `pattern`, `definition`, `priority`, `apply-to` và `vhost` của một RabbitMQ policy.
3. Nêu đúng thứ tự ưu tiên: **client arguments so với user policy**, ngoại lệ theo tính năng, và **guardrail của operator policy**.
4. Dùng `set_policy`, `set_operator_policy`, `list_policies`, `list_operator_policies` và `list_queues` để thiết lập, thay đổi và đối chiếu hiệu lực.
5. Phân biệt policy key `message-ttl`/`dead-letter-exchange` với client key `x-message-ttl`/`x-dead-letter-exchange`.
6. Nhận biết thông số có thể cập nhật động như TTL, DLX, queue length và thông số bất biến khi tạo queue như `x-queue-type`, `x-max-priority`.
7. Thiết kế ứng dụng Java/Spring AMQP để hạn chế x-arguments hard-coded; xử lý xung đột khai báo mà không xóa nhầm message.
8. Kiểm thử tác động và rollback policy mà không biến `publisher confirm ACK` hoặc message biến mất khỏi queue thành bằng chứng nghiệp vụ đã xử lý.

## 2. Ba tầng cấu hình không có cùng trách nhiệm

```mermaid
flowchart TB
    APP["Java / Spring AMQP Client"] -->|"queue.declare + x-arguments"| Q["Queue: orders.created"]
    DEV["Ứng dụng / Platform team"] -->|"User policy: pattern + priority"| Q
    OPS["RabbitMQ operators"] -->|"Operator policy: resource guardrails"| Q
    Q --> E["Hiệu lực theo từng key và loại queue"]
    E --> TTL["TTL, max-length, DLX ..."]
    E --> LIMIT["Operator cap cho tài nguyên"]
    Q --> CON["Consumer ACK / retry / DLQ"]
```

| Cơ chế | Ai thường quản lý? | Cách xác định đối tượng | Điểm mạnh | Giới hạn |
|---|---|---|---|---|
| **Client-provided optional arguments** | Ứng dụng/nhóm viết publisher-consumer | Gắn trực tiếp vào lời gọi `queue.declare`/`exchange.declare` | Cấu hình cụ thể từng resource, có các tham số chỉ được khai báo lúc tạo | Đổi thường đòi sửa code; khai báo lại khác biệt có thể gây `406 PRECONDITION_FAILED` |
| **User policy** (`set_policy`) | Đội ứng dụng hoặc platform được phân quyền | Regex tên resource, vhost, `apply-to`, priority | Áp hàng loạt và thay đổi lúc runtime cho khóa được hỗ trợ | Một resource tối đa chỉ có **một user policy đang thắng** |
| **Operator policy** (`set_operator_policy`) | Đội vận hành broker | Regex, vhost, `apply-to`, priority của **operator-policy namespace** | Đặt trần an toàn, giảm rủi ro lạm dụng tài nguyên | Chỉ hỗ trợ một tập tham số giới hạn; không phải mọi key hay queue type đều được hỗ trợ |

Ba cơ chế **không** thay thế các thuộc tính bắt buộc của queue như `durable`, `exclusive` và `auto-delete`. Chúng cũng không tạo dữ liệu đã bị mất hoặc biến queue classic đang chạy thành quorum queue.

**Policy thuộc phạm vi virtual host.** Policy của vhost `orders-dev` không tự áp cho queue cùng tên ở `orders-prod`; việc xuất/nhập definitions phải bảo toàn đúng vhost và quyền truy cập của user.

## 3. Optional arguments: những tham số client gửi khi declare

AMQP 0-9-1 dùng một bảng `arguments` trong `queue.declare` hoặc `exchange.declare`. RabbitMQ đặt tên nhiều tùy chọn mở rộng bằng tiền tố `x-`.

Ví dụ Java Client:

```java
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import java.util.Map;

ConnectionFactory factory = new ConnectionFactory();
factory.setHost("localhost");

try (Connection connection = factory.newConnection();
     Channel channel = connection.createChannel()) {

    channel.queueDeclare(
            "demo.policy.client",
            true,   // durable
            false,  // exclusive
            false,  // autoDelete
            Map.of(
                    "x-message-ttl", 45_000,
                    "x-queue-type", "classic"
            )
    );
}
```

Ý nghĩa:

- `x-message-ttl=45000`: per-queue message TTL là 45 giây (millisecond), không phải thời gian sống của chính queue.
- `x-queue-type=classic`: chọn loại queue tại thời điểm khai báo. Với RabbitMQ có **default queue type**, queue không chỉ rõ type sẽ dùng mặc định của vhost/broker.
- `durable=true` là **cờ bắt buộc khi declare**, không phải một `x-argument`.
- Những x-arguments được gửi lại khi app khởi động và khai báo tài nguyên cùng tên; nếu chúng không tương đương với resource đã tồn tại, broker có thể đóng channel bằng lỗi `406 PRECONDITION_FAILED`.

### Client argument và policy key khác tên

| Khả năng | Client argument | User policy definition | Ghi chú |
|---|---|---|---|
| Message TTL trong queue | `x-message-ttl` | `message-ttl` | Giá trị số **milliseconds** |
| Hết hạn **queue khi không sử dụng** | `x-expires` | `expires` | Không giống message TTL |
| Giới hạn số message | `x-max-length` | `max-length` | Kiểm tra overflow behavior |
| Giới hạn dung lượng body | `x-max-length-bytes` | `max-length-bytes` | Byte của message bodies; không gồm toàn bộ overhead |
| Dead-letter exchange | `x-dead-letter-exchange` | `dead-letter-exchange` | Exchange đích phải tồn tại hoặc được provision |
| Dead-letter routing key | `x-dead-letter-routing-key` | `dead-letter-routing-key` | Có thể dùng routing key ban đầu nếu không chỉ định |
| Hành vi khi đầy | `x-overflow` | `overflow` | Tùy queue type và version; xác minh tài liệu trước khi áp |
| Loại queue | `x-queue-type` | **Không hỗ trợ bằng policy** | Bất biến sau khi tạo |
| Số mức ưu tiên classic | `x-max-priority` | **Không hỗ trợ bằng policy** | Bất biến sau khi tạo |

**Không dùng key có tiền tố `x-` trong JSON user policy** nếu tài liệu tính năng yêu cầu dạng không có tiền tố. Ví dụ lệnh `set_policy` nhận `{"message-ttl":60000}`, không phải `{"x-message-ttl":60000}`.

### Per-message TTL là lớp khác

Producer còn có thể gắn `expiration` vào **MessageProperties** của **từng message**. Đây không phải queue policy. Khi per-message TTL và per-queue TTL cùng tồn tại, message có thể hết hạn theo điều kiện giới hạn phù hợp; hãy kiểm tra semantics và thời điểm message thực sự được loại khỏi queue, đặc biệt khi queue có nhiều message và consumer chậm.

## 4. User policy: luật động theo tên resource

Một policy gồm các thuộc tính chính:

```json
{
  "name": "orders-runtime",
  "pattern": "^orders[.]",
  "apply-to": "queues",
  "priority": 10,
  "definition": {
    "message-ttl": 120000,
    "max-length": 1000
  }
}
```

- **`name`**: định danh policy trong một vhost.
- **`pattern`**: regex áp lên tên queue/exchange, ví dụ `^orders[.]` chỉ khớp tên bắt đầu bằng `orders.`.
- **`apply-to`**: loại resource; giá trị phổ biến gồm `queues`, `classic_queues`, `quorum_queues`, `streams`, `exchanges`, `all`. Nhiều tính năng **không** hỗ trợ tất cả kiểu resource.
- **`priority`**: độ ưu tiên khi nhiều **user policies** cùng khớp tên resource.
- **`definition`**: JSON map của những thông số RabbitMQ hỗ trợ cập nhật bằng policy.

Policy không chỉ được áp khi tạo queue. Nếu bạn cập nhật hoặc xóa policy, broker sẽ áp dụng lại phần tương ứng cho các resource khớp, thường rất nhanh nhưng có thể chậm hơn khi cluster có hàng nghìn resource hoặc tải lớn.

### Priority: không phải cộng dồn mọi policy khớp

Giả sử queue `orders.created` khớp:

| Policy | Pattern | Priority | Definition |
|---|---|---:|---|
| `all-orders` | `^orders[.]` | 5 | `{"message-ttl":120000}` |
| `orders-created` | `^orders[.]created$` | 15 | `{"max-length":500}` |

**Chỉ user policy `orders-created` (priority 15) được chọn**. TTL trong policy priority 5 **không tự ghép thêm**. Nếu muốn vừa `message-ttl` vừa `max-length`, hãy đặt **cả hai key trong policy thắng**, hoặc thiết kế pattern/priority phù hợp.

Khi hai user policies cùng khớp và có **priority bằng nhau**, policy thắng có thể **không xác định**. Không dựa vào thứ tự tạo policy hay tên chữ cái để chọn; quy định mức priority rõ ràng, tránh trùng.

**Tương tự, operator policies có cơ chế chọn theo priority của riêng chúng.** Một resource có thể đồng thời có **một user policy đang thắng** và **một operator policy đang thắng**; hai bộ definition sau đó mới được kết hợp theo semantics của từng key.

## 5. Operator policy: guardrail, không phải một user policy khác

User policy giúp ứng dụng điều chỉnh vận hành. **Operator policy** giúp người quản trị broker hạn chế các cấu hình có thể gây tiêu thụ tài nguyên quá mức: message TTL, queue max length, byte limit, hạn chế backlog và một số tham số khác được RabbitMQ hỗ trợ.

Ví dụ:

- Đội ứng dụng muốn `max-length=1000`.
- Đội vận hành đặt operator policy `max-length=500`.
- Queue chỉ được sử dụng giới hạn **500** theo nguyên tắc chọn giới hạn chặt hơn.

Nếu ứng dụng yêu cầu `max-length=200`, operator policy cho phép giá trị 200 vì nó chặt hơn 500; guardrail không ép ứng dụng phải dùng đúng bằng trần.

**Operator policy không thể tùy tiện ghi đè mọi tính năng.** Tài liệu RabbitMQ 4.4 giới hạn operator policy vào một tập key; ví dụ:

| Tham số operator policy | Classic queue | Quorum queue | Stream |
|---|---|---|---|
| `message-ttl` | Có | Có | Không |
| `max-length` | Có | Có | Không |
| `max-length-bytes` | Có | Có | Có |
| `expires` | Có | Có | Không |
| `delivery-limit` | Không | Có | Không |
| `max-in-memory-bytes` / `max-in-memory-length` | Không | Có | Không |
| `overflow` | Có | Có | Không |
| `target-group-size` | Không | Có | Không |

Tính năng và cách kết hợp các key có thể thay đổi theo **phiên bản RabbitMQ và queue type**. Bảng này phản ánh tài liệu RabbitMQ 4.4, không khẳng định được áp dụng y nguyên cho mọi bản 3.x, 4.x hoặc các loại stream.

**Không dùng operator policy để đổi loại queue từ classic sang quorum**, đặt `x-max-priority`, tự gán dead-letter exchange hay sửa một binding sai. Với DLX thông thường, dùng **user policy**, definitions/provisioning hoặc khai báo topology.

### Vì sao gọi là "guardrail" thay vì "override tuyệt đối"?

Với nhiều key số, chẳng hạn TTL và max-length, effective value là giá trị **nhỏ hơn/chặt hơn** giữa giá trị được yêu cầu và giới hạn operator. Nhưng có **ngoại lệ theo tính năng**: `overflow` thường dùng giá trị của operator policy, `target-group-size` của quorum queue có semantics chọn giá trị lớn hơn, còn stream có quy tắc ưu tiên riêng.

Do đó không phát biểu "operator policy luôn override bằng đúng giá trị mình đặt" cho tất cả key. Hãy đọc bảng **Conflict Resolution with Regular Policies** của đúng phiên bản và kiểm tra effective settings trên broker.

## 6. Thứ tự ưu tiên của client arguments, user policy và operator policy

Một cách tư duy chính xác hơn là **ba bước**:

1. **Chọn user policy** (nếu có) theo `pattern`, `apply-to`, `vhost` và **priority cao nhất**. Chọn operator policy độc lập theo cùng nguyên lý.
2. **Tính giá trị cơ sở** từ client argument và user policy theo quy tắc của **từng key**. Nói chung client-provided `x-arguments` được ưu tiên so với user policy, **nhưng có ngoại lệ**.
3. **Áp operator policy** theo quy tắc tương ứng của key/queue type. Với các giới hạn số điển hình, giá trị được giới hạn bởi policy vận hành, thường dùng **min**.

```mermaid
flowchart TD
    C["Queue declaration với x-arguments"] --> M["Giá trị cơ sở theo key"]
    U["Một user policy thắng theo priority"] --> M
    O["Một operator policy thắng theo priority"] --> G["Guardrail theo key/type"]
    M --> G
    G --> E["Effective queue behavior"]
    E --> V["Quan sát policy, operator_policy và queue arguments"]
```

### Bảng tính ví dụ cho message TTL

Giả định **classic queue** và key `message-ttl` trong RabbitMQ 4.x:

| User policy TTL | Client `x-message-ttl` | Operator TTL cap | Effective TTL | Giải thích |
|---:|---:|---:|---:|---|
| 120.000 ms | Không có | Không có | 120.000 ms | User policy điều khiển |
| 120.000 ms | 45.000 ms | Không có | 45.000 ms | Client TTL được ưu tiên theo quy tắc thông thường |
| 120.000 ms | Không có | 60.000 ms | 60.000 ms | Operator áp cap chặt hơn |
| 120.000 ms | 45.000 ms | 60.000 ms | 45.000 ms | Client còn chặt hơn cap nên không bị nới ra |
| 120.000 ms | 90.000 ms | 60.000 ms | 60.000 ms | Operator không cho TTL vượt 60 giây |
| Không có | 90.000 ms | 60.000 ms | 60.000 ms | Operator cũng giới hạn client argument |

**Đừng tính TTL chỉ bằng "user policy priority 10, operator priority 20 nên operator thắng".** Priority chỉ dùng để chọn policy **trong cùng loại**. Giá trị cuối được quyết định **sau khi** chính sách đã chọn, theo semantics của key.

### Ngoại lệ: queue length, quorum overflow và streams

Trong tài liệu `Queue Length Limit`, RabbitMQ mô tả việc cùng xác định `max-length` bằng x-argument và policy sẽ áp **giá trị nhỏ hơn**. Vì thế không nên suy diễn quy tắc "client luôn thắng user policy" cho mọi tham số số. Tương tự, tài liệu Policies của RabbitMQ 4.4 liệt kê các ngoại lệ với stream settings và quorum queue `overflow`, nơi policy có precedence đặc biệt.

**Nguyên tắc kiểm thử:** nếu một key tác động độ bền, retention hoặc overflow, hãy xác minh effective value theo **đúng version + queue type**, không chỉ dựa vào một bảng precedence chung.

## 7. Policy ảnh hưởng gì và không ảnh hưởng gì?

| Tính năng | Dùng user policy? | Có thể chỉnh lúc runtime? | Lưu ý |
|---|---|---|---|
| Message TTL của queue | Có | Có, nhưng cần xét message đã tồn tại | Giảm TTL có thể làm message cũ hết hạn/dead-letter |
| Queue length/length bytes | Có | Có | Overflow có thể drop/dead-letter hoặc reject publish tùy cấu hình |
| Dead-letter exchange/routing | Có | Có | DLX và binding phải được tạo/quản trị riêng |
| Alternate exchange cho exchange | Có | Có theo hỗ trợ exchange | Thay đổi đường đi của unroutable messages |
| Queue expiration khi không sử dụng | Có | Có đối với loại queue hỗ trợ | `expires` không giống `message-ttl` |
| Queue type classic/quorum/stream | **Không** | **Không** | Chọn lúc declare hoặc dùng default queue type |
| Số mức priority classic | **Không** | **Không** | Chọn lúc declare, không sửa bằng policy |
| Durable, exclusive, auto-delete | **Không phải policy keys** | Không đổi bằng policy | Thuộc tính khai báo của resource |
| Queue binding, user permissions | Không | Quản lý bằng lệnh/API khác | Policy không tự tạo binding hay cấp quyền |
| Listener prefetch, ACK mode | Không | Do consumer/client config | Broker policy không cấu hình `@RabbitListener` |

**Policy không tự tạo queue/exchange.** Nếu pattern `^orders[.]` đang được khai báo nhưng queue chưa được provision, policy chỉ chờ resource phù hợp xuất hiện; nó không tạo resource mới.

**Policy cũng không phải một subscription.** Exchange routing vẫn do exchange type, routing key và binding quyết định; TTL, max-length, DLX và overflow chỉ kiểm soát queue behavior sau khi message được route.

## 8. Thực hành local: khởi động RabbitMQ và khai báo hai queue

Bài lab dùng broker **riêng**, tránh sửa các policy của hệ thống đang chạy. Nếu cổng 5672/15672 bị chiếm, đổi port mapping hoặc dùng môi trường thử nghiệm đã có.

```bash
docker run -d --name rabbitmq-policy-lab \
  -p 5672:5672 -p 15672:15672 \
  -e RABBITMQ_DEFAULT_USER=policy_demo \
  -e RABBITMQ_DEFAULT_PASS=policy_demo_local_only \
  rabbitmq:4-management

# Quan sát phiên bản và trạng thái broker trong container.
docker exec rabbitmq-policy-lab rabbitmqctl version
docker exec rabbitmq-policy-lab rabbitmq-diagnostics status
```

Management UI: `http://localhost:15672`, đăng nhập `policy_demo / policy_demo_local_only`. Đây là **mật khẩu minh họa cố định cho container thử nghiệm riêng**, không phải secret an toàn; nếu chia sẻ môi trường hoặc mở port cho bên ngoài, hãy thay bằng secret ngẫu nhiên và giới hạn truy cập mạng. Dùng tài khoản riêng cũng tránh hạn chế loopback mặc định của `guest` khi truy cập RabbitMQ qua Docker port forwarding.

Ta sẽ tạo hai **classic queues**:

- `demo.policy.orders`: **không** đặt message TTL bằng client; cho user policy và operator policy quyết định.
- `demo.policy.client`: cố ý đặt `x-message-ttl=45000` để kiểm tra tương tác x-argument với policy.

Để minh họa được việc declare từ Java, tạo class `PolicyQueuesDemo.java` trong một project Maven có `com.rabbitmq:amqp-client` phù hợp:

```java
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import java.util.Map;

public class PolicyQueuesDemo {
    public static void main(String[] args) throws Exception {
        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost");
        factory.setPort(5672);
        factory.setUsername("policy_demo"); // Chỉ cho lab cục bộ.
        factory.setPassword("policy_demo_local_only");
        factory.setVirtualHost("/");

        try (Connection connection = factory.newConnection();
             Channel channel = connection.createChannel()) {

            channel.queueDeclare(
                    "demo.policy.orders",
                    true, false, false,
                    Map.of("x-queue-type", "classic"));

            channel.queueDeclare(
                    "demo.policy.client",
                    true, false, false,
                    Map.of(
                            "x-queue-type", "classic",
                            "x-message-ttl", 45_000));

            System.out.println("Created two queues for the policy lab");
        }
    }
}
```

**Thứ tự lab:** tạo queue ở bước này, rồi áp policy ở bước tiếp theo để quan sát broker cập nhật resource đã tồn tại. Nếu bạn chạy lại class nhiều lần, các khai báo có cùng attributes như trước sẽ thành công; đừng tùy ý thay arguments khi queue đã tồn tại.

## 9. Tạo user policy: TTL 120 giây và tối đa 100 message

Chạy lệnh từ shell của máy có Docker (các quote JSON theo cú pháp shell POSIX; với PowerShell hãy điều chỉnh cách quote JSON phù hợp):

```bash
docker exec rabbitmq-policy-lab rabbitmqctl set_policy \
  -p / \
  --priority 10 \
  --apply-to queues \
  demo-user-policy \
  '^demo[.]policy[.]' \
  '{"message-ttl":120000,"max-length":100}'

docker exec rabbitmq-policy-lab rabbitmqctl list_policies -p /
```

Giải thích:

- `-p /` chọn vhost mặc định `/`. Nếu service dùng vhost khác, phải tạo policy trong **đúng vhost**.
- `^demo[.]policy[.]` match cả hai queue trong lab, không match `orders.created` ngoài phạm vi demo.
- `--priority 10` là ưu tiên trong các **user policies** cùng match.
- `--apply-to queues` giới hạn policy cho queue/stream; các khóa trong definition ở đây phù hợp với **classic queues của lab**.
- `message-ttl=120000` là 120 giây; `max-length=100` giới hạn số lượng message theo semantics của loại queue.

**Kỳ vọng ban đầu:** `demo.policy.orders` lấy TTL từ user policy, trong khi `demo.policy.client` đã hard-code `x-message-ttl=45000`; giá trị TTL sau khi tính precedence của queue thứ hai vẫn là 45 giây, không phải 120 giây.

### Kiểm tra policy đang match

```bash
docker exec rabbitmq-policy-lab rabbitmqctl list_queues -p / \
  name type durable arguments policy operator_policy effective_policy_definition
```

Ở bước này:

- `policy` nên là `demo-user-policy` đối với hai queue match.
- `operator_policy` chưa có tên vì chưa tạo operator policy.
- `arguments` thể hiện **arguments do client khai báo** (ví dụ `x-message-ttl` ở queue client), không được dùng riêng cột này để kết luận effective value.
- `effective_policy_definition` thể hiện policy definitions sau khi kết hợp user/operator policy; vẫn cần xét thêm client arguments và quy tắc của key khi suy ra hành vi thực tế.

Trong Management UI, vào đúng vhost, xem trang chi tiết queue và các mục **Arguments**, **Policy**, **Operator policy**, **Effective policy definition**. Tùy phiên bản giao diện, vị trí/nhãn hiển thị có thể khác nhau.

## 10. Tạo operator policy: giới hạn TTL còn 60 giây và max-length 50

Đội vận hành muốn ngăn mọi queue trong nhóm này giữ message quá 60 giây hoặc backlog vượt 50 message. Thêm operator policy:

```bash
docker exec rabbitmq-policy-lab rabbitmqctl set_operator_policy \
  -p / \
  --priority 20 \
  --apply-to queues \
  demo-operator-guardrail \
  '^demo[.]policy[.]' \
  '{"message-ttl":60000,"max-length":50}'

docker exec rabbitmq-policy-lab rabbitmqctl list_operator_policies -p /
docker exec rabbitmq-policy-lab rabbitmqctl list_queues -p / \
  name arguments policy operator_policy effective_policy_definition
```

Khi operator cap được áp dụng, dự kiến:

| Queue | Client TTL | User policy TTL | Operator cap | Effective TTL |
|---|---:|---:|---:|---:|
| `demo.policy.orders` | Không có | 120.000 ms | 60.000 ms | **60.000 ms** |
| `demo.policy.client` | 45.000 ms | 120.000 ms | 60.000 ms | **45.000 ms** |

Với `max-length`, nếu không có client max-length khác, hiệu lực được giới hạn **50 message** trong lab. Nếu đặt giới hạn nhỏ hơn, ứng dụng có thể làm queue giữ ít hơn trần operator.

**Lưu ý:** không phân biệt user policy và operator policy chỉ bằng con số priority: `priority 20` của operator không trực tiếp so với `priority 10` của user. Chúng thuộc **hai nhóm lựa chọn khác nhau**, sau đó mới kết hợp.

### Điều gì xảy ra nếu operator policy bị gỡ?

```bash
docker exec rabbitmq-policy-lab rabbitmqctl clear_operator_policy \
  -p / demo-operator-guardrail

docker exec rabbitmq-policy-lab rabbitmqctl list_queues -p / \
  name arguments policy operator_policy effective_policy_definition
```

Với `demo.policy.orders`, TTL hiệu lực có thể trở lại 120 giây theo user policy; với `demo.policy.client`, x-argument 45 giây vẫn không thay đổi. **Gỡ cap không khôi phục message đã hết hạn hoặc bị loại vì overflow.**

Sau khi quan sát rollback, có thể áp operator policy lại bằng lệnh ở đầu mục 10 để tiếp tục các bước bên dưới. Ở production, mọi thao tác này cần change review, cảnh báo và kế hoạch rollback rõ ràng.

## 11. Thử priority của nhiều user policies

Tạo một policy cụ thể hơn với priority cao hơn:

```bash
docker exec rabbitmq-policy-lab rabbitmqctl set_policy \
  -p / \
  --priority 30 \
  --apply-to queues \
  demo-client-special \
  '^demo[.]policy[.]client$' \
  '{"max-length":20}'

docker exec rabbitmq-policy-lab rabbitmqctl list_policies -p /
docker exec rabbitmq-policy-lab rabbitmqctl list_queues -p / \
  name policy operator_policy effective_policy_definition
```

Đối với `demo.policy.client`, **user policy đang thắng** giờ là `demo-client-special`, nên definition của nó **chỉ** chứa `max-length=20`. Nó **không tự kế thừa** `message-ttl=120000` từ user policy `demo-user-policy` có priority thấp hơn. TTL 45 giây của client queue vẫn tồn tại do x-argument, nhưng nếu queue không có x-argument đó thì TTL từ policy cũ sẽ không còn.

Đối với `demo.policy.orders`, user policy vẫn là `demo-user-policy` vì regex của policy mới không match nó.

Muốn cả `max-length=20` và `message-ttl=120000` trong policy mới, cần khai báo cả hai:

```bash
docker exec rabbitmq-policy-lab rabbitmqctl set_policy \
  -p / \
  --priority 30 \
  --apply-to queues \
  demo-client-special \
  '^demo[.]policy[.]client$' \
  '{"message-ttl":120000,"max-length":20}'
```

Khi có operator cap max-length 50, giá trị 20 chặt hơn nên được chấp nhận. Nếu operator cap TTL 60 giây còn hiệu lực, client TTL 45 giây vẫn chặt hơn. Tránh dùng nhiều user policies cùng priority 30 để match cùng queue, vì kết quả chọn policy có thể không xác định.

## 12. Spring AMQP: nên để policy quản lý những gì?

Với Spring Boot/Spring AMQP, `RabbitAdmin` có thể tự khai báo các bean `Queue`, `Exchange`, `Binding` khi connection mở. Nếu muốn đội vận hành điều khiển TTL, max-length hoặc DLX **bằng policy**, bean `Queue` **không nên hard-code cùng key `x-*`**.

### Queue khuyến nghị để policy điều khiển

```java
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
public class OrdersQueueTopology {

    @Bean
    Queue policyManagedOrdersQueue() {
        // Không gắn x-message-ttl, x-max-length hoặc x-dead-letter-exchange.
        // Những thông số có thể thay đổi bằng policy trên broker.
        return QueueBuilder.durable("demo.policy.orders").build();
    }
}
```

### Queue có optional argument do client sở hữu

```java
@Bean
Queue clientOwnedQueue() {
    return QueueBuilder.durable("demo.policy.client")
            .ttl(45_000) // x-message-ttl: gắn cứng vào declaration.
            .build();
}
```

Nếu queue đã tồn tại với `x-queue-type=classic` hoặc các x-arguments khác, **khai báo lại bằng bean thiếu các arguments đó có thể bị coi là không tương đương**. Không nên dán bean ví dụ vào application đang khai báo chính queue từ Java Client ở mục 8 mà không kiểm tra chính xác declaration contract.

**Quan trọng:** tránh hai bên cùng là "owner" của một queue với cấu hình không tương thích. Tốt hơn là một nhóm provisioning quản lý thuộc tính **bất biến** của queue, còn các tham số vận hành được phép thay đổi dùng user policy; ứng dụng runtime chỉ publish/consume nếu được cấp quyền tối thiểu.

### Khi dùng Spring Boot

Ví dụ `application.yml` với kết nối RabbitMQ:

```yaml
spring:
  rabbitmq:
    host: ${RABBITMQ_HOST:localhost}
    port: ${RABBITMQ_PORT:5672}
    username: ${RABBITMQ_USERNAME:policy_demo}
    password: ${RABBITMQ_PASSWORD:policy_demo_local_only}
    virtual-host: ${RABBITMQ_VHOST:/}
```

Các properties này **chỉ cấu hình kết nối**. `spring.rabbitmq.*` không có nghĩa ứng dụng được quyền thay operator policy. Quản lý policy/ACL là trách nhiệm vận hành/provisioning và sử dụng RabbitMQ CLI, HTTP API hoặc Management UI tương ứng.

Với hệ thống nhắn tin thực tế, production cần account riêng, TLS, secrets và phân quyền vhost. Tránh log connection URI chứa mật khẩu; không dùng mật khẩu demo hoặc giá trị mặc định trong code/cấu hình production.

## 13. HTTP Management API và triển khai policy theo IaC

Ngoài CLI, RabbitMQ Management HTTP API hỗ trợ tạo/cập nhật policy. Các endpoint:

```text
PUT    /api/policies/{vhost}/{policy-name}
DELETE /api/policies/{vhost}/{policy-name}

PUT    /api/operator-policies/{vhost}/{operator-policy-name}
DELETE /api/operator-policies/{vhost}/{operator-policy-name}
```

Vhost cần **URL-encode** đúng cách, ví dụ vhost `/` là `%2F`, nên endpoint là `/api/policies/%2F/demo-user-policy`.

Body JSON mẫu cho **user policy**:

```json
{
  "pattern": "^demo[.]policy[.]",
  "definition": {
    "message-ttl": 120000,
    "max-length": 100
  },
  "priority": 10,
  "apply-to": "queues"
}
```

Body JSON mẫu cho **operator policy**:

```json
{
  "pattern": "^demo[.]policy[.]",
  "definition": {
    "message-ttl": 60000,
    "max-length": 50
  },
  "priority": 20,
  "apply-to": "queues"
}
```

Management API cần tài khoản có quyền phù hợp; account runtime thông thường **không nên** có quyền đặt operator policy. Với production, dùng GitOps/IaC, lưu policy definitions vào version control (không chứa secrets), review diff, áp từng vhost có kiểm soát và kiểm tra **effective policy** sau rollout.

Một số môi trường tắt thay đổi operator policy qua Management UI/API bằng cấu hình:

```ini
management.restrictions.operator_policy_changes.disabled = true
```

Đây là chính sách **bảo vệ thay đổi qua UI/API**; không đồng nghĩa tất cả hành vi RabbitMQ CLI hoặc mọi vai trò quản trị đều bị chặn. Cần đối chiếu permission model và cách vận hành trong tổ chức.

## 14. Dead-letter exchange: policy khác operator policy

Một ví dụ thực tế: muốn message bị consumer reject/NACK với `requeue=false` hoặc hết TTL từ `orders.work` chuyển vào `orders.dlx` để xử lý lỗi.

Trước hết, **provision DLX và binding đích** bằng account có quyền:

```text
orders.work (queue)
   |
   | reject(requeue=false), expired, hoặc dead-letter condition
   v
orders.dlx (direct exchange)
   |
   | routing key "orders.failed"
   v
orders.dlq (queue)
```

Đặt user policy (không phải operator policy) cho đúng queue:

```bash
docker exec rabbitmq-policy-lab rabbitmqctl set_policy \
  -p / \
  --priority 10 \
  --apply-to queues \
  orders-dlx \
  '^orders[.]work$' \
  '{"dead-letter-exchange":"orders.dlx",
    "dead-letter-routing-key":"orders.failed"}'
```

Lưu ý:

- Policy **không tự tạo** exchange `orders.dlx`, queue `orders.dlq` hay binding giữa chúng. Phải provision riêng; policy chỉ chỉ ra tên DLX/key.
- Queue đã khai báo `x-dead-letter-exchange` bởi client thường không bị user policy ghi đè key đó. Nếu muốn policy điều khiển, nên bỏ hard-coded argument **qua migration đúng**, không tự thay code rồi redeclare bừa queue có dữ liệu.
- RabbitMQ kiểm tra quyền liên quan đến DLX khi khai báo queue/thiết lập tương ứng; account provisioning cần quyền phù hợp. Runtime consumer không nên có toàn quyền chỉ để ACK.
- Với quorum queues, dead-letter **at-least-once** cần cấu hình riêng; không suy luận mọi đường DLX mặc định đều exactly-once hoặc đảm bảo bền vững giống nhau.
- Publisher confirms xác nhận message được broker chấp nhận ban đầu; **không chứng minh** message chưa hết TTL hay đã vào DLQ sau này. Hãy kiểm tra từng queue và kết quả consumer.

### Vì sao không nên đặt operator policy cho DLX?

Operator policy chỉ hỗ trợ những key RabbitMQ cho phép đặt guardrail (ví dụ TTL, max-length, overflow). **Dead-letter-exchange không phải một key operator policy phổ quát** trong RabbitMQ 4.4. Dùng user policy/provisioning cho tuyến DLX và operator guardrail cho tài nguyên.

## 15. Queue type, stream và chính sách không thể làm phép màu

Một số giá trị phải chọn ngay khi tạo queue:

```java
channel.queueDeclare(
        "orders.quorum",
        true, false, false,
        Map.of("x-queue-type", "quorum"));
```

Không thể biến `orders.classic` thành quorum bằng cách:

```bash
# KHÔNG HỢP LỆ cho mục tiêu đổi loại queue:
rabbitmqctl set_policy queue-type-upgrade \
  '^orders[.]classic$' '{"queue-type":"quorum"}'
```

Tương tự, `x-max-priority` của classic queue là một quyết định lúc khai báo; không sửa số mức ưu tiên của queue đã tồn tại bằng user/operator policy. Đổi loại queue cần một **migration có tên queue mới, bindings, cutover, drain/backfill và idempotency**.

### Streams có ngoại lệ về precedence

RabbitMQ Streams/super streams có cấu hình retention và segment khác classic/quorum queue; một số stream settings cho phép policy precedence **khác quy tắc client x-args thông thường**. Không lấy TTL, max-length theo **số message** của classic queue áp vào stream mà chưa kiểm tra stream protocol/docs. Operator policy `max-length-bytes` có hỗ trợ streams ở RabbitMQ 4.4; nhiều key khác trong bảng operator **không** hỗ trợ streams.

Khi dùng RabbitMQ Java Stream Client, hãy dùng API/configuration tương ứng; các ví dụ `Channel.queueDeclare` và `Spring AMQP RabbitTemplate` của bài này là cho **AMQP 0-9-1**.

## 16. Xung đột khai báo với PRECONDITION_FAILED

Một queue đã tồn tại với:

```text
name = demo.policy.client
durable = true
x-message-ttl = 45000
```

Sau đó service mới cùng vhost khai báo:

```java
channel.queueDeclare(
        "demo.policy.client",
        true, false, false,
        Map.of("x-message-ttl", 90_000));
```

Broker có thể trả:

```text
406 PRECONDITION_FAILED - inequivalent arg 'x-message-ttl'
for queue 'demo.policy.client' in vhost '/':
received 90000 but current is 45000
```

Đây là lỗi **khai báo tài nguyên không tương đương**, làm đóng **channel** gây lỗi. Thêm user policy `message-ttl=60000` **không tự sửa** sự không tương đương giữa hai client declarations. Tương tự, operator policy không cho bạn đổi `x-queue-type` của queue đã tạo.

### Cách xử lý đúng

1. Đọc `reply-code=406`, `reply-text`, tên queue và vhost trong nested exception/log.
2. Đọc `arguments`, `policy`, `operator_policy` và `effective_policy_definition` trên broker.
3. Xác định **nguồn cấu hình có thẩm quyền**: client declaration cũ, user policy, operator policy hay provisioning definitions.
4. Nếu broker state đúng, sửa code/bean khai báo cho khớp với thuộc tính đã có.
5. Với thông số có thể điều chỉnh bằng policy, lập **kế hoạch chuyển ownership** từ x-argument sang policy; kiểm thử cách migration và tác động lên message đang chờ. Không chỉ xóa argument trong code rồi giả định redeclare luôn hợp lệ.
6. Với tham số bất biến, tạo queue mới theo kế hoạch migration và giữ queue cũ cho tới khi dữ liệu đã được xử lý/đối soát.
7. Chỉ triển khai sau khi kiểm tra queue depth, consumer count, durability, DLX, phiên bản/loại queue và kế hoạch rollback.

**Không xóa queue production để "chữa lỗi 406".** Xóa sẽ làm mất message đang có và có thể làm consumer/producer khác chịu tác động; đây là vấn đề thiết kế contract, không phải vấn đề thiếu retry.

## 17. Policy cập nhật runtime có thể gây mất hoặc chuyển hướng message

Policy động là ưu điểm, nhưng thay đổi lúc runtime không phải không có rủi ro.

| Thay đổi | Ảnh hưởng có thể xảy ra | Hành động trước rollout |
|---|---|---|
| Giảm `message-ttl` | Message cũ hết hạn nhanh hơn; có thể dead-letter hoặc bị loại bỏ | Kiểm tra backlog, DLX, retention/SLA |
| Giảm `max-length` | Overflow có thể drop, dead-letter hoặc từ chối publish theo cấu hình `overflow` | Kiểm thử overflow trên queue type đang dùng |
| Đổi `dead-letter-exchange` | Message reject/expired sau đó đi đường khác | Provision DLX/bindings trước, test end-to-end |
| Thêm `expires` | Queue không có consumer và không được sử dụng có thể tự bị xóa | Kiểm tra loại queue, lifecycle và thời gian không sử dụng |
| Đổi `overflow` | Thay cách broker xử lý backlog đầy | Kiểm tra publisher confirms, NACK/returns, metrics |
| Thay `pattern`/`priority` | Tài nguyên được áp policy khác với dự kiến | Preview danh sách queue/exchange match |
| Bật operator cap rộng toàn vhost | Nhiều ứng dụng bị giới hạn đồng loạt | Rollout hẹp theo prefix, đo, rồi mở rộng |

**Hệ quả về publisher confirms:** nếu queue đạt giới hạn và overflow policy chọn cơ chế `reject-publish`, publisher có thể nhận NACK theo semantics của queue; nếu chọn drop-head, message cũ có thể bị loại mặc dù publisher từng nhận confirm ACK. Test phải quan sát **đúng loại queue và overflow mode**, không suy luận publisher confirm là lời hứa message sẽ ở trong queue mãi.

**Hệ quả về DLQ:** áp TTL ngắn có thể đẩy message sang DLX sớm, tạo đột biến DLQ và áp lực lên disk/replication. Operator cap cần cân nhắc SLA, retry delay và xử lý slow consumers; cap quá thấp có thể phá yêu cầu nghiệp vụ dù giúp broker tiết kiệm dung lượng.

## 18. Kiểm chứng bằng một kịch bản có thể lặp lại

Để kiểm tra policy mà không phụ thuộc nhiều vào timing của TTL:

### Test A — Policy match đúng resource

1. Chạy `PolicyQueuesDemo` để tạo hai queue.
2. Áp user policy ở mục 9, sau đó kiểm tra `policy` bằng `list_queues`.
3. Thêm operator policy ở mục 10, kiểm tra `operator_policy`.
4. So sánh `arguments` và `effective_policy_definition`; giải thích vì sao hai queue có thể có TTL hiệu lực khác nhau.

### Test B — Priority của user policy

1. Đặt `demo-client-special` ưu tiên 30 cho `demo.policy.client`.
2. Xem `policy` đổi từ `demo-user-policy` sang `demo-client-special`.
3. Xác nhận policy thắng **không tự ghép các key** từ policy priority thấp.
4. Cập nhật policy thắng để chứa cả TTL lẫn max-length, kiểm tra lại.

### Test C — Giảm max-length

1. Trên queue demo **không có consumer**, đặt max-length 10 và publish 20 message có ID khác nhau.
2. Quan sát queue depth, message bị drop/dead-letter hay publisher bị reject theo **overflow mode thực tế**.
3. Nếu test cần không mất bản gốc, dùng queue thử nghiệm có DLX/binding hợp lệ hoặc `reject-publish` theo nhu cầu, và bật publisher confirms.
4. Lập báo cáo không chỉ số message còn lại mà cả confirm outcomes, DLQ depth và event IDs bị ảnh hưởng.

### Test D — Xung đột client declaration

1. Trên queue `demo.policy.client` đang có `x-message-ttl=45000`, thử declare lại cùng tên với `x-message-ttl=90000` trên **channel test riêng**.
2. Quan sát `PRECONDITION_FAILED` và channel bị đóng.
3. Sửa declaration cho khớp, mở channel mới rồi khai báo lại thành công.
4. Kết luận: policy động không phải công cụ để bỏ qua **equivalence check** của client declarations.

### Test E — Rollback policy

1. Lưu JSON/policy definition trước khi thay đổi.
2. Cập nhật policy bằng `set_policy` hoặc Management API.
3. Kiểm tra effective settings/queue metrics ở resource match.
4. Khôi phục definition cũ hoặc `clear_policy` với đúng vhost/name, rồi đọc lại broker state.
5. Nhấn mạnh: rollback cấu hình **không khôi phục** message đã hết TTL, bị drop hoặc dead-letter.

## 19. Quy trình vận hành policy trong production

Một thay đổi policy phải được xem như thay đổi hạ tầng có tác động đến dữ liệu:

1. **Inventory** tất cả vhost, queue type, pattern và resource sẽ bị match; kiểm tra policy đang thắng và operator cap đang tồn tại.
2. **Version-control** policy definitions và lý do nghiệp vụ; chuẩn hóa naming/priority để tránh hai policy cùng priority khớp một resource.
3. **Preview** các thay đổi về TTL, queue-length, overflow, DLX, stream retention; đánh giá backlog thực tế và SLO.
4. **Thử trên môi trường test/staging** với queue type và phiên bản RabbitMQ tương tự production, có dữ liệu thử nghiệm và publisher confirms.
5. **Rollout theo scope nhỏ** (regex prefix/vhost cụ thể) trước khi áp rộng toàn vhost; tránh `.*` không có lý do.
6. **Theo dõi** queue depth, expired/dead-letter/drop rates, blocked connections, publisher NACK, confirm latency, message age, consumer lag.
7. **Rollback có điều kiện**, đồng thời xử lý dữ liệu bị tác động; không hứa rollback sẽ hồi sinh message đã bị loại.
8. **Thông báo ownership**: ai được sửa user policy, ai được sửa operator guardrails, ai có quyền khai báo topology.

Không cho service account runtime dùng wildcard permissions `.*` chỉ để thay policy hoặc queue type. Tách tài khoản **provisioning**, **operator** và **publisher/consumer runtime** theo vhost và regex resource.

### Quan sát bằng CLI

```bash
docker exec rabbitmq-policy-lab rabbitmqctl list_policies -p /
docker exec rabbitmq-policy-lab rabbitmqctl list_operator_policies -p /

docker exec rabbitmq-policy-lab rabbitmqctl list_queues -p / \
  name type arguments policy operator_policy \
  effective_policy_definition messages_ready messages_unacknowledged consumers
```

Kết hợp Management HTTP API/Prometheus metrics để theo dõi theo thời gian. `list_queues` là ảnh chụp trạng thái hiện tại; chính sách vừa cập nhật có thể cần một khoảng ngắn để các resource apply hoàn tất, đặc biệt khi tải lớn.

### Dọn lab mà không ảnh hưởng môi trường khác

```bash
# Chỉ với broker thử nghiệm rabbitmq-policy-lab.
docker exec rabbitmq-policy-lab rabbitmqctl clear_policy -p / demo-client-special
docker exec rabbitmq-policy-lab rabbitmqctl clear_policy -p / demo-user-policy
docker exec rabbitmq-policy-lab rabbitmqctl clear_operator_policy \
  -p / demo-operator-guardrail

# Chỉ khi chắc chắn container là broker demo tách biệt:
docker stop rabbitmq-policy-lab
docker rm rabbitmq-policy-lab
```

Không sao chép lệnh xóa queue hoặc container sang production. Nếu lab sử dụng broker chung, chỉ dọn những resource được phép và đã xác nhận không có ứng dụng khác sử dụng.

## 20. Các lỗi và hiểu nhầm thường gặp

| Hiện tượng | Nguyên nhân khả dĩ | Cách xử lý |
|---|---|---|
| Sửa policy TTL nhưng queue không đổi theo kỳ vọng | Queue có `x-message-ttl` do client khai báo | Kiểm tra `arguments`, precedence theo key và operator cap |
| Đặt hai policies, chỉ một phần definition có hiệu lực | Chỉ **một user policy thắng** theo priority | Gom các key cần thiết vào policy thắng |
| Hai policy cùng match nhưng kết quả không ổn định | Cùng priority | Quy định priority khác nhau, pattern không chồng mơ hồ |
| Đặt operator cap 60 giây nhưng queue chỉ giữ 30 giây | Client/user setting đã chặt hơn | Đây có thể là hành vi đúng; operator không nới cấu hình |
| Muốn dùng operator policy để thiết lập DLX | DLX không thuộc tập key operator được hỗ trợ | Dùng user policy và provision DLX/binding |
| Thêm `x-message-ttl` vào code khi queue đã có | Active redeclare không tương đương | Sửa contract hoặc migration, không xóa queue đang có dữ liệu |
| Muốn đổi `x-queue-type` bằng policy | Loại queue bất biến | Tạo queue mới và migration |
| Đặt policy ở vhost `/` nhưng queue thuộc vhost khác | Scope không đúng | Kiểm tra `-p`/URI và quyền vhost |
| Đặt `apply-to streams` với key classic queue | Không hỗ trợ đúng resource type | Dùng key và loại policy phù hợp stream |
| TTL giảm làm DLQ đột ngột đầy | Nhiều message cũ hết hạn sớm | Rollout cẩn trọng, kiểm tra DLX capacity |
| Giảm max-length rồi thiếu message | Overflow đã drop/dead-letter | Xem overflow mode, queue type và publisher metrics |
| Publisher confirm ACK nhưng consumer không nhận | TTL/overflow/DLX hoặc routing/consumer issue | Xem queue depth, policy và DLQ; confirm không phải ACK nghiệp vụ |
| `effective_policy_definition` không giống `arguments` | Một cột thể hiện policy definitions, cột kia thể hiện client args | Tính precedence theo key và đối chiếu hành vi |
| Đã `clear_policy` nhưng message không trở lại | Retention hoặc overflow đã tác động trước đó | Cần recovery/replay từ nguồn dữ liệu khác nếu có |
| Spring Boot app nhận `ACCESS_REFUSED` khi khai báo | User thiếu `configure/write/read` đối với topology | Tách provisioning/runtime, cấp quyền đúng scope |
| Regex `^orders.*` match nhiều queue không mong đợi | Pattern quá rộng | Dùng anchor, escape dấu chấm (`[.]`) và preview scope |

## 21. Câu hỏi tự kiểm tra

1. RabbitMQ policy khác optional arguments khai báo bởi Java client ở những điểm nào?
2. Tại sao một resource không nhận tất cả user policies cùng match theo cách cộng dồn key?
3. Khi user policy A priority 10 đặt TTL 120 giây, policy B priority 20 chỉ đặt max-length, queue khớp cả hai thì có TTL 120 giây không?
4. Một operator policy đặt `message-ttl=60000`, queue client đặt `x-message-ttl=30000`. TTL hiệu lực thường là bao nhiêu?
5. Tại sao priority 20 của operator policy không thể dùng để so trực tiếp với priority 10 của user policy?
6. Ý nghĩa của `pattern`, `apply-to` và `vhost` là gì? Vì sao `^orders[.]` an toàn hơn `orders.*`?
7. Vì sao `x-queue-type` và `x-max-priority` không được đổi bằng policy?
8. Sự khác biệt giữa `message-ttl` và `expires`?
9. Tại sao không nên hard-code `x-dead-letter-exchange` ở tất cả các service khi platform muốn quản lý DLX bằng policy?
10. Khi đổi policy `max-length` từ 1000 xuống 100, publisher đã từng nhận confirm ACK có đảm bảo message cũ còn trong queue không?
11. Vì sao `effective_policy_definition` không thể thay thế hoàn toàn việc đọc `arguments`?
12. Khi queue đã có `x-message-ttl=45000`, service mới khai báo lại `x-message-ttl=90000` thì chuyện gì có thể xảy ra?
13. User policy và operator policy có áp dụng trên toàn bộ cluster bất kể vhost không?
14. Với stream, vì sao không nên áp bảng TTL/max-length của classic queue một cách máy móc?
15. Cần những bằng chứng nào trước khi cho rằng thay đổi policy đã an toàn?

**Gợi ý đáp án:** (1) client gắn tại declare, policy theo regex/vhost và thay đổi runtime cho key hỗ trợ; (2) chỉ một user policy thắng; (3) không tự kế thừa TTL của A; (4) 30 giây vì đã chặt hơn cap; (5) mỗi loại policy chọn độc lập; (6) regex, resource type, phạm vi vhost và pattern cụ thể; (7) thuộc tính bất biến lúc tạo; (8) message hết hạn so với queue không sử dụng hết hạn; (9) client argument có precedence và migration khó; (10) không, retention/overflow tác động độc lập; (11) còn client x-arguments và semantics key; (12) `406 PRECONDITION_FAILED`, channel đóng; (13) không, scope theo vhost; (14) stream có loại cấu hình/precedence riêng; (15) match scope, effective behavior, queue depth, DLQ/confirm metrics, rollback plan và dữ liệu thử nghiệm.

## 22. Ghi nhớ

- **Optional arguments** thuộc declaration do client tạo; **user policy** là cấu hình động theo regex/vhost; **operator policy** là giới hạn vận hành trên một tập key được hỗ trợ.
- RabbitMQ chọn **một user policy thắng** và **một operator policy thắng** theo priority trong từng nhóm. Không cộng dồn nhiều user policies và không so priority giữa hai namespace.
- Client x-arguments thường có precedence với user policy, **nhưng có ngoại lệ theo key/queue type**. Operator cap áp logic riêng; với TTL/max-length số, thường là **giá trị chặt hơn**.
- Dùng policy cho **TTL, max-length, DLX, alternate exchange** nếu tính năng hỗ trợ. Không dùng policy để đổi queue type, priority levels hoặc thuộc tính khai báo bất biến.
- Cần xem **`arguments`, `policy`, `operator_policy` và `effective_policy_definition`** cùng nhau; chỉ nhìn một trường là chưa đủ.
- Chính sách mới có thể tác động lên **message đang chờ** và publisher/consumer. Kết hợp publisher confirms, consumer ACK, DLQ, idempotency, monitoring và kế hoạch rollback thực tế.

## Tài liệu tham khảo

- [RabbitMQ — Policies](https://www.rabbitmq.com/docs/policies): user/operator policy, priority, `apply-to`, precedence, supported keys và hiệu lực runtime.
- [RabbitMQ — Queues](https://www.rabbitmq.com/docs/queues): queue declaration, optional arguments, policy vs client arguments và thuộc tính bất biến.
- [RabbitMQ — Queue Length Limit](https://www.rabbitmq.com/docs/maxlength): max-length/max-length-bytes, precedence và overflow behavior.
- [RabbitMQ — Time-To-Live and Expiration](https://www.rabbitmq.com/docs/ttl): message TTL, queue expiration, operator caps và policy.
- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx): DLX, user policies và lý do tránh hard-code x-dead-letter-exchange.
- [RabbitMQ — Exchanges](https://www.rabbitmq.com/docs/exchanges): exchange arguments, alternate exchange và policy.
- [RabbitMQ — rabbitmqctl Command Reference](https://www.rabbitmq.com/docs/man/rabbitmqctl.8): `set_policy`, `set_operator_policy`, `list_queues` và các trường policy/effective definition.
- [RabbitMQ — Streams](https://www.rabbitmq.com/docs/streams): loại queue stream, retention và quy tắc cấu hình phù hợp.
- [Spring AMQP — Configuring the Broker](https://docs.spring.io/spring-amqp/reference/amqp/broker-configuration.html): `QueueBuilder`, `Declarables`, `RabbitAdmin` và khai báo topology từ Spring.
- [Spring Boot — AMQP](https://docs.spring.io/spring-boot/reference/messaging/amqp.html): tích hợp RabbitMQ AMQP 0-9-1 và connection configuration.
