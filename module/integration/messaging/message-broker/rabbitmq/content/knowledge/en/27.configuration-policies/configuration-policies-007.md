# Thuộc tính bất biến và vì sao không thể sửa mọi cấu hình tại chỗ

> **Chương:** Cấu hình và chính sách  
> **Phạm vi:** RabbitMQ AMQP 0-9-1, Java/Spring AMQP, RabbitMQ policies và kế hoạch thay đổi topology an toàn.

## 1. Tình huống thực tế: đổi cấu hình nhưng ứng dụng không khởi động

Một hệ thống xử lý đơn hàng đã dùng queue `orders.jobs` trong nhiều tháng. Phiên bản ứng dụng cũ khai báo:

```java
Queue orders = QueueBuilder.durable("orders.jobs")
        .withArgument("x-queue-type", "classic")
        .build();
```

Đội vận hành muốn tăng độ bền bằng quorum queue và sửa code thành:

```java
Queue orders = QueueBuilder.durable("orders.jobs")
        .withArgument("x-queue-type", "quorum")
        .build();
```

Ứng dụng khởi động, `RabbitAdmin` lại gửi `queue.declare` với **cùng tên** `orders.jobs`. RabbitMQ nhận thấy queue cũ đã tồn tại và có kiểu `classic`. Thay vì chuyển đổi nội bộ thành quorum, broker có thể trả lỗi **`406 PRECONDITION_FAILED`** do định nghĩa không tương đương, rồi đóng channel thực hiện khai báo.

Điều này không phải “Spring AMQP chưa đồng bộ cấu hình”. Đây là một nguyên tắc của RabbitMQ: **khai báo tài nguyên có cùng tên không đồng nghĩa với cập nhật tài nguyên đang tồn tại**.

Một phần cấu hình có thể đổi bằng **policy** ngay khi broker đang chạy, nhưng một số thuộc tính đã quyết định cấu trúc, vòng đời và hành vi của queue/exchange từ lúc khởi tạo nên **không thể sửa tại chỗ**.

### Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích `queue.declare` và `exchange.declare` là thao tác “tạo hoặc xác minh tính tương đương”, không phải lệnh `ALTER`.
2. Phân biệt các thuộc tính bất biến, các tham số có thể đổi bằng policy và các cấu hình nằm ở phía consumer.
3. Phân tích lỗi `PRECONDITION_FAILED`, `RESOURCE_LOCKED` và lỗi quyền khi Spring AMQP khai báo topology.
4. Hiểu thứ tự ưu tiên giữa `x-arguments` do ứng dụng cung cấp, user policy và operator policy.
5. Lựa chọn đúng giữa **cập nhật policy**, **thay đổi binding** và **tạo queue mới rồi migration**.
6. Viết Java/Spring AMQP và lệnh CLI minh họa trên broker/vhost thử nghiệm.
7. Lập phương án migration tránh mất message, duplicate, ngắt xử lý lâu hoặc xóa nhầm tài nguyên production.

## 2. Khái niệm: khai báo không phải cập nhật

Trong AMQP 0-9-1, `queue.declare` cung cấp tên, `durable`, `exclusive`, `autoDelete` và tập `arguments`. RabbitMQ xử lý theo hai trường hợp:

- **Chưa có queue cùng tên trong vhost:** tạo queue mới theo các thuộc tính hợp lệ.
- **Đã tồn tại:** kiểm tra tính tương đương của thuộc tính cần đối chiếu. Nếu tương đương, trả `Declare-Ok` và giữ queue cũ. Nếu có thuộc tính không tương đương, trả lỗi ở **mức channel**, thường `406 PRECONDITION_FAILED`; queue hiện tại không tự biến thành cấu hình mới.

Tương tự, `exchange.declare` không thể đổi một exchange có kiểu `direct` thành `topic` chỉ bằng khai báo lại cùng tên.

```mermaid
flowchart TD
    A["Client gọi queue.declare"] --> B{"Trong vhost đã có tên này?"}
    B -->|"Chưa"| C{"Thuộc tính hợp lệ?"}
    C -->|"Có"| D["Tạo queue mới"]
    C -->|"Không"| E["Lỗi khai báo"]
    B -->|"Đã có"| F{"Thuộc tính cần đối chiếu tương đương?"}
    F -->|"Có"| G["Declare-Ok; queue giữ nguyên"]
    F -->|"Không"| H["406 PRECONDITION_FAILED; đóng channel"]
    D --> I["Ứng dụng tiếp tục"]
    G --> I
```

**“Idempotent declaration”** nghĩa là có thể khai báo nhiều lần với **cùng định nghĩa tương đương** mà không nhân đôi tài nguyên. Nó **không** mang nghĩa có thể gửi định nghĩa mới để broker tự biến đổi queue cũ.

**Ngoại lệ cần biết:** Kiểm tra tương đương của `x-queue-type` có thể được nới lỏng bằng cấu hình RabbitMQ trong một số trường hợp, hoặc queue type được lấy từ **default queue type (DQT)** của vhost. Đây chỉ là điều chỉnh **cách kiểm tra khi khai báo lại**, **không phải thao tác chuyển classic sang quorum**. Phải kiểm tra kiểu thực tế của queue, không suy ra kiểu chỉ từ việc declare đã thành công.

## 3. Thuộc tính nào cố định, thuộc tính nào có thể điều chỉnh?

Không nên chia đơn giản thành “mọi `x-argument` bất biến” và “mọi policy đều sửa được”. Thực tế mỗi tham số có đặc tính riêng.

| Thuộc tính / cấu hình | Ví dụ | Đổi trực tiếp trên queue đang tồn tại? | Cách thay đổi phù hợp |
| --- | --- | --- | --- |
| Tên queue trong vhost | `orders.jobs` | **Không** theo nghĩa đổi tên queue | Tạo queue khác và chuyển luồng |
| `durable` | `true` / `false` | **Không** | Queue mới, chuyển dữ liệu nếu cần |
| `exclusive` | `true` / `false` | **Không** | Queue mới; cân nhắc server-named queue |
| `autoDelete` | `true` / `false` | **Không** | Queue mới |
| Queue type | `x-queue-type=classic/quorum` | **Không** | Queue mới đúng type, migration |
| Classic max priorities | `x-max-priority=5` | **Không** | Queue mới với giới hạn khác |
| Message TTL cho queue | `x-message-ttl` / policy `message-ttl` | **Có qua policy** khi tính năng hỗ trợ | Ưu tiên user policy nếu không bị x-argument cứng ghi đè |
| Queue length limit | `x-max-length` / policy `max-length` | **Có qua policy** | Đặt policy có kiểm soát tác động đến message |
| Max length bytes | `x-max-length-bytes` / policy `max-length-bytes` | **Có qua policy** | Đặt policy |
| Queue expiration | `x-expires` / policy `expires` | **Có qua policy** ở các loại queue hỗ trợ | Đặt policy, xác minh điều kiện unused |
| Dead-letter exchange | `x-dead-letter-exchange` / policy `dead-letter-exchange` | **Có qua policy** | Đặt policy và xác minh đường đến DLX |
| Dead-letter routing key | `x-dead-letter-routing-key` / policy `dead-letter-routing-key` | **Có qua policy** | Đặt policy |
| Quorum delivery limit | `delivery-limit` qua policy | Có, tùy phiên bản/tính năng | Đặt policy rồi kiểm tra effective value |
| Exchange type | `direct`, `topic`, `fanout` | **Không** | Exchange mới và đổi publisher/binding |
| Exchange `durable` / `autoDelete` | `true` / `false` | **Không** khi khai báo lại | Exchange mới |
| Routing binding | `orders.created -> orders.q` | **Có** bằng bind/unbind | Quản lý binding, không đổi thuộc tính queue |
| Prefetch / concurrency | `prefetch=20`, `concurrency=4` | Không phải thuộc tính queue cố định | Cấu hình listener/container, có thể phải restart listener |
| Publisher confirm / consumer ack | `publisher-confirm-type`, `acknowledge-mode` | Không phải thuộc tính queue | Cấu hình client/container, tùy cách áp dụng |

**Lưu ý phiên bản:** Những tham số hỗ trợ policy và mức độ áp dụng khác nhau giữa classic, quorum và stream cũng như giữa các phiên bản RabbitMQ. Trước khi sửa, cần tra tài liệu đúng phiên bản và loại queue đang chạy. “Có thể đổi bằng policy” không có nghĩa hiệu lực tức thì cho mọi message đã tồn tại hoặc không có rủi ro.

## 4. Vì sao có thuộc tính bất biến?

### 4.1. Queue type thay đổi mô hình lưu trữ và replication

Classic queue và quorum queue không chỉ khác một nhãn metadata:

- **Classic queue** có mô hình lưu trữ/điều phối phù hợp với classic queue.
- **Quorum queue** dùng cơ chế nhân bản và đồng thuận với nhóm thành viên/leader, có các giới hạn và lựa chọn xử lý khác.
- Quorum queue yêu cầu `durable=true`, không hỗ trợ exclusive queue như classic queue.

Muốn đổi `x-queue-type` cần chuẩn bị kiểu queue mới, chiến lược chuyển message, consumer và publisher. Broker không thể bảo đảm giữ nguyên mọi thuộc tính, thứ tự và trạng thái ACK chỉ bằng `queue.declare` lần nữa.

### 4.2. Durable/exclusive/auto-delete quyết định vòng đời tài nguyên

- `durable` liên quan việc định nghĩa queue tồn tại qua broker restart.
- `exclusive` gắn queue với connection sở hữu; connection đóng có thể xóa queue.
- `autoDelete` có quy tắc xóa sau khi từng có consumer và consumer cuối rời đi.

Chúng là hợp đồng vòng đời ngay từ khi tạo. Thay đổi cờ `exclusive=false` thành `true` giữa lúc các connection khác đang sử dụng queue sẽ làm phát sinh câu hỏi không thể giải quyết bằng cách “cập nhật một boolean”.

### 4.3. Max priorities quyết định cấu trúc vận hành

Classic priority queue tạo cơ chế xử lý thứ tự ưu tiên với các mức đã khai báo. `x-max-priority` không phải giới hạn độ dài queue có thể chỉnh động: nó quyết định số mức ưu tiên hỗ trợ ở thời điểm tạo queue. Thay đổi từ 5 lên 10 yêu cầu queue mới.

**Không nhầm** `x-max-priority` với thuộc tính `priority` của một message. Message priority chỉ có ý nghĩa tương ứng khi queue hỗ trợ priority.

### 4.4. Exchange type quyết định thuật toán routing

Direct so khớp chính xác binding key, topic xử lý wildcard `*`/`#`, fanout bỏ qua routing key. Đổi kiểu exchange tại chỗ có thể làm thay đổi ý nghĩa của **mọi binding/publish đang có**. Cách thông thường là tạo exchange mới, điều chỉnh binding và hướng publisher tới exchange mới có chủ đích.

## 5. Lỗi PRECONDITION_FAILED: đọc đúng thông báo

Giả sử queue đã tồn tại với `durable=true`:

```text
queue = lab.config.orders.v1
durable = true
exclusive = false
auto_delete = false
arguments = {}
```

Một client khác khai báo lại:

```text
queue = lab.config.orders.v1
durable = false
exclusive = false
auto_delete = false
arguments = {}
```

Broker có thể phản hồi dạng:

```text
PRECONDITION_FAILED - inequivalent arg 'durable'
for queue 'lab.config.orders.v1' in vhost '/':
received 'false' but current is 'true'
```

Thông điệp cụ thể phụ thuộc phiên bản và thuộc tính xung đột, nhưng dấu hiệu chính là **channel bị đóng với reply code 406**.

Điều này dẫn đến ba hệ quả:

1. Queue cũ **không được tự sửa**. Nội dung message trong queue cũ không bị broker xóa chỉ vì declaration mismatch.
2. **Channel thực hiện khai báo bị đóng**. Các thao tác tiếp theo trên channel đó không còn hợp lệ; Spring thường lấy channel mới từ connection factory khi thực hiện việc khác.
3. Nếu nhiều ứng dụng cùng khai báo một queue với định nghĩa khác nhau, lỗi có thể lặp lại vào **mỗi lần reconnect/khởi động**. Thêm retry không tự chữa được sự không tương thích này.

Không nhầm `PRECONDITION_FAILED` với `RESOURCE_LOCKED` (ví dụ truy cập một exclusive queue từ connection khác) hoặc `ACCESS_REFUSED` (thiếu quyền). Phân loại đúng lỗi trước khi thay đổi cấu hình.

## 6. Ví dụ Spring AMQP: thay file Java không thay queue đang chạy

### 6.1. Định nghĩa queue ban đầu

Với ứng dụng Spring Boot có starter RabbitMQ AMQP 0-9-1 phù hợp phiên bản, có thể khai báo queue thành Spring bean:

```java
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
public class OrdersQueueConfig {
    public static final String QUEUE_NAME = "orders.jobs";

    @Bean
    Queue ordersQueue() {
        return QueueBuilder.durable(QUEUE_NAME)
                .withArgument("x-queue-type", "classic")
                .build();
    }
}
```

`RabbitAdmin` có thể tự khai báo các bean `Queue`, `Exchange` và `Binding` khi tạo connection nếu auto-declaration bật. Một bean `Queue` không đồng nghĩa queue chỉ tồn tại trong JVM: đối tượng thực nằm trên RabbitMQ broker thuộc **vhost** của connection.

### 6.2. Thay classic bằng quorum sẽ không migration

Nếu sửa duy nhất dòng:

```java
.withArgument("x-queue-type", "quorum")
```

rồi deploy cùng tên `orders.jobs`, queue cũ vẫn là classic. RabbitMQ không đổi type theo định nghĩa bean mới; khi thuộc tính không tương đương, quá trình khai báo có thể thất bại với 406.

Tương tự, đổi:

```java
QueueBuilder.nonDurable("orders.jobs").build();
```

không biến queue durable đang tồn tại thành non-durable. Đừng xem `RabbitAdmin.declareQueue` như lệnh update queue.

**Ngoại lệ về relaxed checks:** Một số cấu hình broker nới lỏng so sánh queue type khi re-declare để hỗ trợ quá trình chuyển phiên bản. Kể cả khi khai báo được chấp nhận, phải kiểm tra metadata thực tế vì queue cũ **không được chuyển kiểu**.

### 6.3. Chủ động tái hiện lỗi trên queue test

Trên **broker/vhost kiểm thử riêng**, chạy một đoạn code gọi `AmqpAdmin`. Đừng dùng tên của queue production:

```java
import org.springframework.amqp.core.AmqpAdmin;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.amqp.AmqpException;

public class DeclarationMismatchDemo {
    public void run(AmqpAdmin admin) {
        String name = "lab.config.immutable.sample";

        // Tạo queue mới trong vhost test, ban đầu durable.
        admin.declareQueue(QueueBuilder.durable(name).build());

        try {
            // Cùng tên, khác thuộc tính bắt buộc.
            admin.declareQueue(QueueBuilder.nonDurable(name).build());
            throw new AssertionError("Expected mismatched declaration to fail");
        } catch (AmqpException expected) {
            System.out.println(
                    "Broker rejected inequivalent declaration: "
                    + expected.getMessage());
        }

        // Chỉ xóa nếu sở hữu queue trên broker test; không tự áp dụng
        // logic cleanup này cho queue chia sẻ.
        admin.deleteQueue(name);
    }
}
```

Trong mã thật, cần sử dụng `try/finally` để bảo đảm cleanup dù assertion hoặc khai báo thất bại, tránh xử lý lỗi cleanup che đi lỗi gốc. Đoạn này minh họa cơ chế, không phải unit test hoàn chỉnh và **không được chạy trên vhost có dữ liệu thật**.

Một lần `queue.declare` sai có thể đóng channel; `RabbitAdmin`/connection factory sẽ chịu trách nhiệm mở channel mới cho lời gọi tiếp theo. Đừng tiếp tục dùng đối tượng `com.rabbitmq.client.Channel` đã bị broker đóng.

## 7. Exchange cũng có thuộc tính không thể đổi tại chỗ

Ví dụ exchange tồn tại:

```java
@Bean
DirectExchange ordersExchange() {
    return new DirectExchange("orders.events", true, false);
}
```

Muốn có topic wildcard, không thể chỉ thay bean thành:

```java
@Bean
TopicExchange ordersExchange() {
    return new TopicExchange("orders.events", true, false);
}
```

mà mong broker chuyển `direct` sang `topic`. Nếu cùng tên exchange đang tồn tại với kiểu cũ, declaration có thể bị từ chối do khác kiểu.

**Nhưng binding là tài nguyên khác:** Có thể tạo hoặc gỡ binding để điều chỉnh queue nhận message trong phạm vi exchange hiện có. Thay đổi binding có thể làm message mới route khác đi mà không cần xóa queue, nhưng:

- Không thay đổi loại exchange.
- Không tự di chuyển message đã nằm trong queue.
- Có thể tạo giai đoạn duplicate hoặc không nhận được message nếu triển khai sai thứ tự.
- Cần tính đến nhiều publisher/consumer đang hoạt động.

## 8. Policy giải quyết vấn đề nào?

**RabbitMQ policy** là cấu hình theo vhost, áp dụng cho queue/exchange phù hợp pattern và nhóm đối tượng. Nó phù hợp với **những tham số được broker cho phép thay đổi động**, ví dụ TTL, giới hạn độ dài queue hoặc dead-letter exchange.

```mermaid
flowchart TD
    A["Cần thay đổi cấu hình?"] --> B{"Là thuộc tính khai báo bất biến?"}
    B -->|"Có: type, durable, exclusive..."| C["Tạo tài nguyên mới + migration"]
    B -->|"Không"| D{"Có hỗ trợ policy runtime?"}
    D -->|"Có"| E["Đánh giá x-arguments / operator policy"]
    E --> F["Cập nhật policy đúng vhost + quan sát"]
    D -->|"Không"| G["Đổi cấu hình client / tạo resource mới / theo hướng dẫn từng tính năng"]
    F --> H["Xác minh effective configuration và message flow"]
    C --> H
```

Ưu điểm của policy:

- Không cần thay code Java của mọi service để đổi TTL/giới hạn khi tham số hỗ trợ policy.
- Có thể áp dụng đồng bộ theo **pattern và vhost**, phù hợp quản trị vận hành.
- Có thể cập nhật policy và hiệu lực được áp lại khi broker đang chạy, dù có thể mất một khoảng thời gian trên cluster nhiều queue.
- Tránh phải delete/redeclare queue chỉ để thay giá trị hỗ trợ thay đổi động.

Điểm rất quan trọng: **policy không phải công cụ thay thế cho bất biến**. Không thể biến classic queue thành quorum queue bằng policy `queue-type`, không thể thay `x-max-priority` bằng policy và không thể sửa `durable` nhờ policy.

## 9. Thực hành thay TTL và max-length qua policy

Giả sử bạn có queue `lab.config.orders.v1` trong **broker test**, không hardcode TTL/length khi khai báo:

```java
Queue q = QueueBuilder.durable("lab.config.orders.v1").build();
rabbitAdmin.declareQueue(q);
```

Áp dụng policy bằng RabbitMQ CLI trên **broker/vhost test**; ví dụ bên dưới dùng vhost mặc định `/` của broker test:

```bash
rabbitmqctl set_policy lab-config "^lab\.config\." \
  '{"message-ttl":60000,"max-length":1000}' \
  --apply-to queues --priority 10
```

Policy trên đặt TTL 60.000 ms và giới hạn 1.000 message cho các queue tên bắt đầu bằng `lab.config.` khi queue type hỗ trợ. Chính sách được cập nhật bằng cách gọi lại `set_policy` cùng tên với định nghĩa mới:

```bash
rabbitmqctl set_policy lab-config "^lab\.config\." \
  '{"message-ttl":120000,"max-length":2000}' \
  --apply-to queues --priority 10
```

Không cần delete/redeclare queue để đổi **tham số hiệu lực từ policy**, miễn không bị `x-arguments` do client cung cấp hoặc operator policy khác chi phối.

Đọc trạng thái:

```bash
rabbitmqctl list_policies

rabbitmqctl list_queues name durable auto_delete arguments policy operator_policy \
  --formatter=pretty_table
```

Lệnh `list_queues` ở trên giúp thấy các argument được khai báo và tên policy/operator policy đang gắn với queue. Để xác nhận **giá trị hiệu lực**, cần kiểm tra thêm thông tin policy và, khi thích hợp, giao diện Management API/UI hoặc số liệu/quan sát hành vi của queue. Đừng chỉ nhìn map arguments của queue rồi kết luận policy không được áp.

### 9.1. Những rủi ro khi đổi TTL và max-length

- Giảm TTL có thể làm các message đang chờ trở nên quá hạn; chúng có thể bị loại bỏ hoặc dead-letter tùy cấu hình.
- Hạ `max-length`/`max-length-bytes` có thể khiến broker loại bớt message hoặc từ chối publish tùy `overflow`, queue type và khả năng tính năng.
- Đổi DLX hoặc routing key có thể làm thông điệp bị reject/expire từ nay đi tới **đích khác**.
- Điều chỉnh policy trên tên pattern quá rộng có thể tác động hàng trăm queue không liên quan.
- Policy update là thay đổi cấu hình **runtime**, không phải giao dịch nguyên tử bảo đảm mọi node/queue áp dụng cùng một microsecond.

**Không dùng pattern `.*` trên vhost chung** chỉ để thử tác dụng của policy. Trong bài học, chỉ dùng prefix `lab.config.` được cấp cho bài test.

## 10. Policy, client x-arguments và operator policy: thứ tự ưu tiên

Một queue có thể chịu ảnh hưởng bởi ba nguồn cấu hình:

1. **Client `x-arguments`** trong lời gọi `queue.declare` (ví dụ `x-message-ttl`).
2. **User policy** do operator/ứng dụng quản trị đặt theo regex và priority.
3. **Operator policy** dùng làm rào chắn về giới hạn tài nguyên.

Với queue AMQP 0-9-1 thông thường, quy tắc chính là:

| Tình huống | Kết quả |
| --- | --- |
| Chỉ có user policy đặt `message-ttl=60000` | Queue dùng TTL 60.000 ms từ policy |
| Client đã khai báo `x-message-ttl=120000` và user policy đặt `message-ttl=60000` | **Client x-argument thường thắng**, policy không tự ghi đè 120.000 |
| Có operator policy đặt trần TTL 30.000 ms | Giá trị hiệu lực bị **giới hạn** theo cơ chế operator policy, thường là giá trị nhỏ hơn |
| Hai user policy cùng khớp queue với priority khác nhau | Chọn **một** policy có priority cao nhất, không tự gộp cả hai |
| Hai user policy khớp cùng priority | Kết quả chọn có thể không xác định; cần sửa priority để tránh xung đột |

**Không có quy tắc “mọi operator policy luôn đè mọi key bằng một giá trị”.** Operator policies chỉ hỗ trợ tập tham số nhất định và có cách hợp nhất phụ thuộc loại tham số/queue type. Với nhiều giới hạn số, giá trị hiệu lực là **giá trị chặt hơn** (thường là nhỏ hơn). Tài liệu RabbitMQ còn có những ngoại lệ, chẳng hạn tham số stream và `overflow` của quorum queue; cần tra hành vi đúng queue type/phiên bản.

Ví dụ cấu hình làm policy thường không có tác dụng như kỳ vọng:

```java
// Hardcode TTL vào queue declaration.
Queue queue = QueueBuilder.durable("lab.config.hardcoded")
        .ttl(120_000)
        .build();
```

Sau đó thêm policy `message-ttl=30000` không đồng nghĩa TTL client đã khai báo trở thành 30.000 ms. Trừ khi operator policy hay ngoại lệ đặc thù có hiệu lực, `x-message-ttl` từ client vẫn thắng user policy.

**Hướng xử lý:** Với thông số có thể thay đổi và đang bị hardcode, lập kế hoạch chuyển về cơ chế policy. Không đơn giản xóa dòng `.ttl(...)` rồi redeploy cùng queue và giả định mọi broker sẽ chấp nhận re-declaration mới: queue đã tồn tại có thể vẫn mang argument cũ và đối chiếu thuộc tính thất bại. Cần kiểm tra tình trạng queue, tham số, phiên bản, chọn migration/đổi tên queue nếu cần và áp dụng thay đổi qua kênh quản trị phù hợp.

## 11. Operator policy và giới hạn an toàn

Operator policy cho phép nhóm vận hành đặt guardrails để ngăn ứng dụng tiêu thụ tài nguyên quá mức. Ví dụ trên broker/vhost test, đặt giới hạn số message/TTL phù hợp:

```bash
rabbitmqctl set_operator_policy lab-guard "^lab\.config\." \
  '{"max-length":500,"message-ttl":30000}' \
  --apply-to queues --priority 20
```

Nếu client/user policy mong TTL 60.000 ms và max-length 1.000, operator policy có thể ràng buộc chúng xuống ngưỡng 30.000 ms/500 message theo quy tắc giới hạn số. Đây là ví dụ nguyên tắc, không phải khuyến nghị áp các giá trị đó lên production.

Phải hiểu:

- Operator policy **không thay đổi queue type** và không thêm khả năng sửa `durable`.
- Operator policy khác user policy về phạm vi áp dụng, tập key hỗ trợ và quy tắc hợp nhất.
- Chính sách quản trị áp dụng sai pattern có thể gây mất dữ liệu do TTL/overflow. Cần review như một thay đổi vận hành có ảnh hưởng dữ liệu.
- Khi policy được cập nhật, quan sát metric queue, dead-letter, publisher confirms, returns và báo động để xác nhận hệ quả thực tế.

## 12. Default Queue Type không chuyển đổi queue cũ

RabbitMQ hỗ trợ **default queue type (DQT)** theo vhost hoặc cấu hình broker. Khi client tạo một queue mới mà không gửi `x-queue-type`, broker chọn type mặc định thích hợp.

Ví dụ tình huống:

```text
Ngày 1: Vhost default type = classic
  queue orders.jobs được tạo -> classic

Ngày 15: Vhost default type đổi thành quorum
  queue orders.jobs đang tồn tại -> VẪN classic
  queue orders.reports mới tạo -> có thể là quorum
```

DQT **chỉ áp dụng khi tạo queue mới**, không chuyển đổi queue hiện tại. Khi nâng cấp ứng dụng và thay đổi DQT:

- Kiểm tra lại các client đang khai báo queue mà **không** cung cấp type tường minh.
- Kiểm tra actual queue type trên broker.
- Không dựa vào thành công của `queue.declare` để khẳng định queue đang chạy là quorum.
- Có kế hoạch tương thích nếu queue type mới đòi `durable=true` hoặc có tính năng khác classic queue.

Với ứng dụng Spring AMQP, nên thống nhất một nguồn quyết định queue type cho từng topology: ứng dụng khai báo tường minh hoặc quy định DQT theo vhost có quản trị, tránh việc các service vô tình tạo ra type khác nhau giữa môi trường.

## 13. Thay đổi bằng migration: tạo tài nguyên mới và chuyển luồng

Đối với các thuộc tính bất biến, câu trả lời đúng thường là **tạo queue hoặc exchange mới**, không phải xóa queue cũ rồi tuyên bố đã sửa thành công. Một kế hoạch migration cần xử lý **message đang chờ, unacked, đang retry, thứ tự, duplicate, acknowledgement và rollback**.

### 13.1. Kịch bản classic → quorum

Ví dụ:

- Cũ: `orders.jobs.v1` (classic).
- Mới: `orders.jobs.v2` (quorum).
- Exchange ổn định: `orders.events`.
- Routing key cho producer: `orders.created`.

```mermaid
flowchart LR
    P["Publisher"] --> X{{"orders.events"}}
    X -->|"định tuyến cũ"| Q1[("orders.jobs.v1 - classic")]
    X -.->|"cutover / định tuyến mới"| Q2[("orders.jobs.v2 - quorum")]
    Q1 --> C1["Consumer v1 (drain)"]
    Q2 --> C2["Consumer v2"]
    C1 --> DB[("DB + processed_event(eventId)")]
    C2 --> DB
```

**Các bước triển khai có kiểm soát:**

1. **Kiểm kê:** lấy định nghĩa queue cũ, queue depth, unacked, DLQ/TTL, policy, retry flow, consumer count, publisher binding và schema message.
2. **Chọn tên mới:** tạo `orders.jobs.v2` với `x-queue-type=quorum`, `durable=true`, replication/availability phù hợp cluster. Quorum queue cần cấu hình và số node thích hợp.
3. **Chuẩn bị consumer v2:** chạy thử trên queue mới; kiểm chứng schema, manual/auto ACK, retry, DLX, idempotency và quan sát metric. Chưa chuyển traffic khi chưa sẵn sàng.
4. **Chọn cutover:** dùng routing/binding hoặc producer config có version để **ngừng đưa message mới vào v1** và bắt đầu đưa vào v2. Cần thiết kế thời điểm chuyển, vì nếu hai queue cùng bind vào cùng routing key trong giai đoạn overlap, **mỗi queue sẽ nhận một bản** của message mới.
5. **Drain v1:** tiếp tục chạy consumer v1 để xử lý nốt message ready/unacked, hoặc dùng công cụ chuyển message như Shovel theo quy trình đã thử. Không xóa v1 khi còn message cần bảo toàn.
6. **Bảo vệ duplicate:** dùng `eventId` ổn định, unique constraint/inbox và xử lý idempotent để không thực hiện tác dụng phụ lần hai nếu có overlap/requeue/republish.
7. **Đo lường:** xác minh producer confirms, queue mới nhận traffic, backlog v1 giảm về 0, consumer ACK, DLQ, độ trễ và các chỉ số business.
8. **Hoàn tất:** chỉ xóa v1 và các binding/policy cũ khi đã đủ bằng chứng không còn dữ liệu cần giữ; lưu lại phương án rollback/backup trong cửa sổ chuyển đổi.

**Không tự động dual-bind mọi luồng rồi coi đó là chuyển message:** Fanout từ exchange tới hai queue sẽ tạo **hai bản sao mới** cho mỗi publish trong giai đoạn overlap. Chúng không phải quá trình “di chuyển” những message đã có ở v1. Chỉ dùng dual-write/dual-bind khi business chấp nhận duplicate và đã có idempotency.

### 13.2. Migration exchange direct → topic

Ví dụ muốn đổi exchange `orders.events` từ direct thành topic:

1. Tạo `orders.events.v2` là `TopicExchange`.
2. Tạo binding đúng với key/pattern mới; kiểm tra wildcard `*`/`#`.
3. Chuyển publisher có kiểm soát tới exchange v2, theo dõi unroutable returns và confirms.
4. Chuyển/giữ consumer theo queue hiện tại hoặc queue mới tùy topology; một queue có thể bind vào cả hai exchange, nhưng phải hiểu duplicate khi publisher phát vào cả hai.
5. Chỉ ngừng sử dụng exchange cũ khi không còn producer nào trỏ tới và đã kiểm tra downstream.

Binding thay đổi được tại runtime, nhưng vẫn cần rollout phối hợp để tránh khoảng trống route.

### 13.3. Có thể “xóa rồi tạo lại cùng tên” không?

Về kỹ thuật, broker cho phép delete queue và declare một queue mới **cùng tên** với thuộc tính mới. Tuy nhiên, thao tác delete xóa message của queue và gây gián đoạn consumer; các binding phải được thiết lập lại. Nếu queue còn message, cách này có thể gây **mất dữ liệu trực tiếp**.

Vì vậy, xóa/tạo lại chỉ là lựa chọn khi queue **hoàn toàn thử nghiệm**, hoặc đã được drain/backup/chuyển dữ liệu và có cửa sổ thay đổi được phê duyệt. Không dùng cho một queue production đang hoạt động mà không có kế hoạch migration.

## 14. Spring RabbitAdmin và lỗi cấu hình giữa nhiều service

Spring AMQP có thể tự khai báo topology bằng `RabbitAdmin`. Điều đó rất hữu ích khi toàn hệ thống thống nhất định nghĩa, nhưng làm lộ **configuration drift** nếu nhiều service cùng khai báo tên queue khác nhau.

Ví dụ:

```text
Service A:
  orders.jobs: durable=true, x-queue-type=classic

Service B (deploy mới):
  orders.jobs: durable=true, x-queue-type=quorum

Broker:
  đã có orders.jobs=classic

Service B:
  RabbitAdmin re-declare -> 406 PRECONDITION_FAILED
```

Mỗi lần reconnect, `RabbitAdmin` có thể chạy lại khai báo từ các bean `Queue`, `Exchange` và `Binding`, nên lỗi có thể xuất hiện **lặp lại sau outage**. Đây không phải hệ thống tự đồng bộ thành công, mà là biểu hiện định nghĩa bất nhất.

### 14.1. Có nên bật ignoreDeclarationExceptions?

Spring cung cấp `RabbitAdmin.setIgnoreDeclarationExceptions(true)` để ghi log lỗi khai báo và tiếp tục xử lý những declarable khác:

```java
import org.springframework.amqp.rabbit.core.RabbitAdmin;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;

RabbitAdmin admin = new RabbitAdmin(connectionFactory);
admin.setIgnoreDeclarationExceptions(true);
```

**Cảnh báo:** Bật cờ này **không sửa** queue đang tồn tại, không biến classic thành quorum, không bảo đảm mọi topology đã đúng. Nó chỉ thay đổi cách chương trình phản ứng khi gặp lỗi khai báo. Trong môi trường cần bảo đảm topology chính xác, bỏ qua lỗi có thể che configuration drift khiến ứng dụng chạy trên queue sai kỳ vọng.

Cần dùng một nguồn định nghĩa topology nhất quán, hạn chế nhiều service cùng tự thay thuộc tính queue đã tồn tại và kiểm tra drift trước rollout. Có thể sử dụng `DeclarationExceptionEvent` để ghi metric/cảnh báo khi Spring phát hiện lỗi khai báo.

### 14.2. Phân biệt lỗi khai báo với lỗi consumer

`missingQueuesFatal=false` ở listener container chỉ điều chỉnh hành vi khi queue cần consume không tồn tại; nó **không** giải quyết `PRECONDITION_FAILED` do queue đã có nhưng cấu hình khác.

Tương tự, tăng connection recovery interval, listener retry, giảm prefetch hoặc bật publisher confirm không thay đổi các thuộc tính bất biến. Phải sửa định nghĩa hoặc migration tài nguyên.

## 15. Quy trình thay đổi cấu hình trong production

Một checklist giúp tránh lỗi khi deploy code và policy:

| Giai đoạn | Câu hỏi cần trả lời |
| --- | --- |
| **Phân loại** | Thuộc tính này bất biến hay hỗ trợ policy runtime? |
| **Kiểm kê** | Tên, vhost, queue type, durable/exclusive/autoDelete, arguments, policies, bindings hiện tại là gì? |
| **Quyền sở hữu** | Ai khai báo queue? App, IaC, Helm, operator, hay team broker? |
| **So khớp** | Code của tất cả service có khai báo cùng định nghĩa không? |
| **Tác động dữ liệu** | Đổi TTL/length/DLX có khiến message expire, dead-letter hoặc drop không? |
| **Khả năng cập nhật** | Có x-argument cứng hoặc operator policy khiến user policy không thắng? |
| **Kế hoạch** | Update policy, đổi binding hay tạo v2 + migration? |
| **Thử nghiệm** | Reproduce trên broker/vhost riêng với topology và dữ liệu giả lập |
| **Triển khai** | Thực hiện theo giai đoạn, giám sát confirm/return, ready/unacked, DLQ và error |
| **Rollback** | Có thể đảo policy hay còn cần khôi phục message/queue? |
| **Đóng thay đổi** | Kiểm tra dữ liệu v1 đã drain, downstream bình thường, không xóa nhầm tài nguyên |

**Rollback policy không có nghĩa lấy lại message đã bị TTL xóa hoặc overflow drop.** Cần backup/khả năng phát lại từ source nếu nghiệp vụ đòi bảo đảm không mất sự kiện.

Các thành phần Spring AMQP như `RabbitTemplate`, consumer acknowledgements, retry, dead-letter và publisher confirm hỗ trợ độ tin cậy ở các lớp khác nhau, nhưng **không** thay thế thủ tục migration cho cấu hình bất biến.

## 16. Chẩn đoán sự cố thực tế

| Triệu chứng | Nguyên nhân khả dĩ | Hành động |
| --- | --- | --- |
| `406 PRECONDITION_FAILED` khi declare queue | `durable`, `autoDelete`, arguments hoặc queue type khác queue hiện có | So sánh định nghĩa broker với code/IaC; không xóa queue ngay |
| `406` khi declare exchange | Type/durable/autoDelete/arguments khác | Dùng exchange v2 và rollout binding/publisher |
| `RESOURCE_LOCKED` | Queue `exclusive` thuộc connection khác | Dùng queue server-named/unique, xem vòng đời connection |
| `ACCESS_REFUSED` | Không có quyền configure/read/write tương ứng | Kiểm tra user/vhost/permissions |
| User policy TTL không hiệu lực | `x-message-ttl` đã hardcode hoặc operator policy khác | Kiểm tra source/precedence và effective value |
| Policy không áp vào queue | Sai vhost, pattern, `apply-to`, priority | `list_policies`, queue name/type |
| Đổi DQT nhưng queue vẫn classic | DQT chỉ áp dụng khi queue **mới được tạo** | Tạo v2/migration nếu muốn quorum |
| App khởi động được nhưng xử lý sai | `ignoreDeclarationExceptions` che cấu hình drift | Alert declaration errors, xác minh topology |
| Reconnect liên tục sau deploy | `RabbitAdmin` re-declare xung đột | Kiểm tra 406; sửa cấu hình/migration |
| DLQ nhận nhiều message sau đổi policy | TTL/reject/DLX/routing key mới đã có hiệu lực | Kiểm tra traffic, x-death, binding và kế hoạch rollback |
| Backlog bất thường sau cutover | Publisher hoặc consumer còn trỏ v1, hoặc thiếu binding v2 | Kiểm tra mọi replica và queue depth |
| Dữ liệu bị xử lý hai lần | Dual-bind/dual-publish hoặc redelivery khi chuyển queue | Idempotency theo eventId và đo duplicate |

**Không nhầm lỗi 406 với broker hỏng.** Broker cố ý từ chối khai báo làm thay đổi hợp đồng của tài nguyên đã tồn tại. Việc tăng retry mà không sửa định nghĩa có thể biến lỗi cấu hình cố định thành vòng lặp khôi phục dài hạn.

## 17. Thực hành trên broker/vhost cô lập

Chỉ thực hiện trên RabbitMQ test; không dùng queue có dữ liệu người dùng hoặc môi trường dùng chung.

### Bài A — chứng minh queue.declare không phải ALTER

1. Tạo `lab.config.immutable.sample` là durable queue bằng Spring `AmqpAdmin`.
2. Khai báo lại cùng tên với `durable=true`, xác minh thành công và không có queue thứ hai.
3. Khai báo lại `durable=false`, quan sát lỗi `PRECONDITION_FAILED`.
4. Kiểm tra queue hiện tại vẫn giữ durable=true và không bị đổi thuộc tính.
5. Dọn đúng queue thuộc test sau khi hoàn thành.

**Tiêu chí:** Phân biệt khai báo tương đương và khai báo xung đột.

### Bài B — policy runtime nhưng không sửa queue type

1. Tạo queue mới `lab.config.orders.v1` là classic, không hardcode TTL.
2. Đặt policy `message-ttl=60000` cho prefix `lab.config.`.
3. Đổi policy thành 120.000 ms, quan sát hiệu lực trên queue hiện có.
4. Thử thêm `queue-type=quorum` vào policy trong môi trường test và kiểm tra broker không hỗ trợ cách thay type này.
5. Kiểm tra queue vẫn classic.

**Tiêu chí:** TTL có thể cập nhật bằng policy; queue type không đổi.

### Bài C — phát hiện precedence với hardcoded x-argument

1. Tạo `lab.config.hardcoded` với `x-message-ttl=120000`.
2. Đặt user policy có `message-ttl=30000`.
3. Kiểm tra giá trị hiệu lực, giải thích vì sao x-argument của client thường thắng.
4. Nếu môi trường test cho phép operator policy, đặt trần TTL chặt hơn và quan sát tác động.
5. Gỡ các policy test sau thí nghiệm.

**Tiêu chí:** Giải thích được user policy và operator policy không giống nhau.

### Bài D — classic → quorum qua tên queue mới

1. Tạo queue classic `lab.config.tasks.v1` và quorum `lab.config.tasks.v2`.
2. Publish ba sự kiện có `eventId` ổn định vào tuyến thử nghiệm.
3. Xây dựng kế hoạch cutover/binding; mô phỏng v1 drain và v2 nhận traffic mới.
4. Chủ động thử dual-bind trên broker test, quan sát hai queue cùng nhận bản sao mới.
5. Dùng idempotency để tránh tác dụng phụ lặp.
6. Chỉ dọn v1/v2 sau khi xác minh queue trống và không còn thông điệp cần giữ.

**Tiêu chí:** Không coi dual-bind là chức năng “di chuyển” message đã nằm trong v1.

### Bài E — đổi exchange type

1. Tạo direct exchange `lab.config.events.v1`, bind queue theo key chính xác.
2. Tạo topic exchange `lab.config.events.v2` với binding `orders.*`.
3. Gửi key `orders.created` và `orders.eu.created`; xác minh logic routing khác nhau.
4. Mô tả thứ tự rollout để publisher không gửi tới exchange v2 trước khi binding sẵn sàng.

**Tiêu chí:** Biết tạo exchange mới, không redeclare cùng tên với type khác.

### Bài F — kiểm thử startup Spring AMQP khi topology drift

1. Trên broker test, tạo queue theo định nghĩa v1.
2. Cấu hình app bean `Queue` theo định nghĩa v2 **khác thuộc tính**.
3. Quan sát `RabbitAdmin`/`DeclarationExceptionEvent` hoặc log channel 406.
4. So sánh hành vi khi `ignoreDeclarationExceptions` bật/tắt.
5. Ghi lại cách sửa đúng và rủi ro của việc nuốt lỗi.

**Tiêu chí:** Không coi “application đã start” là bằng chứng topology đúng.

## 18. Tự kiểm tra

1. Khi `queue.declare` gửi cùng tên và cùng thuộc tính, RabbitMQ làm gì?
2. Khi `durable` không khớp, lỗi nào thường xảy ra và nó tác động lên queue hay channel?
3. Vì sao thay `.withArgument("x-queue-type", "classic")` thành `"quorum"` trong Spring bean không tự chuyển queue đang tồn tại?
4. `x-max-priority` và `x-max-length` khác nhau thế nào về khả năng thay đổi?
5. `autoDelete`, `exclusive` và `durable` ảnh hưởng vòng đời queue thế nào?
6. Vì sao không thể chuyển `direct` thành `topic` bằng cách khai báo exchange lại cùng tên?
7. Cập nhật binding khác với cập nhật thuộc tính queue ở điểm nào?
8. Khi nào TTL/queue length/DLX nên đặt bằng policy thay vì hardcoded x-arguments?
9. Nếu client đặt `x-message-ttl=120000` và user policy đặt `message-ttl=60000`, giá trị nào thường thắng?
10. Operator policy có nhất thiết ghi đè mọi tham số bằng một giá trị lớn hơn không?
11. Khi hai user policy cùng khớp một queue, RabbitMQ áp cả hai hay chọn một? Dựa trên gì?
12. DQT của vhost đổi thành quorum có làm queue classic cũ đổi type không?
13. Vì sao `RabbitAdmin.setIgnoreDeclarationExceptions(true)` không thể được coi là giải pháp sửa configuration drift?
14. Tại sao không nên xóa queue cũ ngay khi cần đổi từ classic sang quorum?
15. Dual-bind queue v1 và v2 có chuyển hết message cũ sang v2 không? Tác động gì tới message mới?
16. Rollback TTL policy có thể phục hồi message đã expire không?
17. Cần đo gì để xác nhận cutover giữa v1/v2 thành công?
18. Nếu lỗi chỉ xuất hiện sau reconnect, bạn sẽ kiểm tra những nguồn khai báo queue nào?

## Tài liệu tham khảo

- [RabbitMQ — Queues: Properties, Declaration and Property Equivalence](https://www.rabbitmq.com/docs/queues)
- [RabbitMQ — Policies and Operator Policies](https://www.rabbitmq.com/docs/policies)
- [RabbitMQ — Virtual Hosts and Default Queue Type](https://www.rabbitmq.com/docs/vhosts)
- [RabbitMQ — Classic Queues](https://www.rabbitmq.com/docs/classic-queues)
- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues)
- [RabbitMQ — Priority Queues](https://www.rabbitmq.com/docs/priority)
- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx)
- [RabbitMQ — Exchanges](https://www.rabbitmq.com/docs/exchanges)
- [RabbitMQ — rabbitmqctl CLI Manual](https://www.rabbitmq.com/docs/man/rabbitmqctl.8)
- [Spring AMQP — Configuring the Broker and RabbitAdmin](https://docs.spring.io/spring-amqp/reference/amqp/broker-configuration.html)
- [RabbitMQ — Migration from Mirrored Classic Queues to Quorum Queues](https://www.rabbitmq.com/blog/2023/03/02/quorum-queues-migration)
