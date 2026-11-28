# Giao dịch channel và giới hạn khi kết hợp giao dịch cơ sở dữ liệu

## Mục tiêu học tập

Trong hệ thống nhắn tin bất đồng bộ với RabbitMQ, một thao tác nghiệp vụ có thể vừa **ghi cơ sở dữ liệu** vừa **publish sự kiện**, hoặc vừa **consume một message** vừa **cập nhật database**. Nếu một bước thành công nhưng bước còn lại thất bại, hệ thống có thể mất sự kiện, xử lý lặp hoặc có trạng thái không nhất quán.

Bài thuộc chương **Độ tin cậy trong Spring**, trình bày cơ chế giao dịch của **AMQP 0-9-1 channel** và cách Spring AMQP đồng bộ nó với Spring transaction manager. Sau bài, bạn có thể:

1. Giải thích `tx.select`, `tx.commit`, `tx.rollback` và phạm vi giao dịch trên channel RabbitMQ.
2. Dùng `RabbitTemplate.setChannelTransacted(true)` để publish trong AMQP transaction.
3. Phân biệt **RabbitTransactionManager** với transaction manager cho cơ sở dữ liệu.
4. Hiểu **Best Efforts One Phase Commit (BE1PC)** khi kết hợp Spring `@Transactional` với RabbitMQ.
5. Nhận diện khoảng hở **DB đã commit nhưng RabbitMQ commit thất bại**, cũng như khả năng redelivery ở consumer.
6. Lựa chọn **transactional outbox + publisher confirms + idempotent consumer** khi cần độ tin cậy giữa hai hệ thống độc lập.

> **Phạm vi:** Spring AMQP qua RabbitMQ **AMQP 0-9-1**. Với Spring Boot 3.x và 4.0–4.1, dùng `spring-boot-starter-amqp`; từ Spring Boot 4.2, dùng `spring-boot-starter-rabbitmq` cho cùng giao thức. Giao dịch channel trong bài không phải cơ chế giao dịch của RabbitMQ Streams hay AMQP 1.0.

## 1. Bài toán: một giao dịch nghiệp vụ đi qua hai hệ thống

Giả sử Order Service thực hiện:

1. Ghi đơn hàng `DH-1001` vào database.
2. Publish sự kiện `OrderCreated:DH-1001` đến exchange `orders.events`.
3. Billing Service nhận message và tạo hóa đơn.

Mong muốn nghiệp vụ là **đơn hàng đã được lưu thì sự kiện tương ứng phải có khả năng được phát hành**, đồng thời không tạo hai hóa đơn nếu message bị giao lại.

```mermaid
flowchart LR
    A["HTTP createOrder"] --> B["Order Service"]
    B --> C[("Order DB")]
    B --> D["RabbitTemplate"]
    D --> E[("RabbitMQ queue")]
    E --> F["Billing listener"]
    F --> G[("Billing DB")]
```

**Database transaction** chỉ điều khiển transaction của database. **RabbitMQ channel transaction** chỉ điều khiển các thao tác AMQP thuộc channel đó. Hai hệ thống có log, kết nối, thời điểm commit và cơ chế phục hồi độc lập. Việc cả hai đều dùng từ “transaction” không làm chúng tự động trở thành một transaction nguyên tử.

| Trường hợp | Kết quả có thể xảy ra | Nguy cơ |
| --- | --- | --- |
| Ghi DB thành công, RabbitMQ chưa nhận publish | Order tồn tại nhưng không có event | Billing không biết có đơn mới |
| Publish thành công, DB rollback | Event có thể được tiêu thụ trong khi Order chưa tồn tại | Xử lý dữ liệu chưa hợp lệ |
| DB commit trước, AMQP commit sau rồi thất bại | Order tồn tại, event có thể không xuất hiện | Mất sự kiện hoặc trạng thái gửi chưa xác định |
| Billing commit DB xong nhưng ACK mất | Event được giao lại | Tạo hóa đơn trùng nếu thiếu idempotency |

Hai cơ chế thường được cân nhắc là **AMQP transaction đồng bộ với DB transaction** và **transactional outbox**. Cần hiểu chính xác giới hạn của mỗi cách trước khi chọn.

## 2. AMQP transaction hoạt động ở cấp channel

Giao thức AMQP 0-9-1 có ba phương thức:

- `tx.select`: đưa **channel hiện tại** vào transactional mode.
- `tx.commit`: yêu cầu broker commit các thao tác phát hành/xác nhận trong transaction của channel.
- `tx.rollback`: hủy những thao tác chưa commit theo ngữ nghĩa AMQP trên channel.

Sau commit hoặc rollback, channel vẫn là transactional channel và tiếp tục transaction kế tiếp; không cần gọi lại `tx.select` cho mỗi message. Transaction **không bao phủ** việc tạo/xóa exchange, queue, binding hoặc thao tác database bên ngoài.

```mermaid
sequenceDiagram
    autonumber
    participant P as Java publisher
    participant C as AMQP channel
    participant R as RabbitMQ
    P->>C: tx.select
    C->>R: tx.select
    R-->>C: tx.select-ok
    P->>C: basic.publish(event A)
    P->>C: basic.publish(event B)
    P->>C: tx.commit
    C->>R: tx.commit
    R-->>C: tx.commit-ok
    Note over P,R: Broker đã chấp nhận trách nhiệm theo ngữ nghĩa AMQP tx
```

Nếu gọi `tx.rollback` trước commit, các lần publish chưa commit bị hủy. Đối với consumer, transaction áp dụng cho **ACK/reject**, không biến bước **nhận message** thành thao tác có thể hoàn tác như một câu lệnh SQL.

### Ví dụ RabbitMQ Java Client thuần

```java
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import java.nio.charset.StandardCharsets;

public final class ChannelTransactionDemo {
    public static void main(String[] args) throws Exception {
        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost");

        try (Connection connection = factory.newConnection();
             Channel channel = connection.createChannel()) {

            // Giả định exchange đã được khai báo trước trên broker.
            channel.txSelect();

            try {
                byte[] body = "OrderCreated:DH-1001"
                        .getBytes(StandardCharsets.UTF_8);

                channel.basicPublish(
                        "orders.events",
                        "orders.created",
                        null,
                        body);

                // Đưa các thao tác chưa commit vào transaction của channel.
                channel.txCommit();
                System.out.println("AMQP tx committed");
            }
            catch (Exception publishFailure) {
                // Rollback có thể thất bại nếu channel đã mất kết nối.
                try {
                    channel.txRollback();
                }
                catch (Exception rollbackFailure) {
                    publishFailure.addSuppressed(rollbackFailure);
                }
                throw publishFailure;
            }
        }
    }
}
```

Code minh họa ranh giới transaction; production phải bổ sung publisher message properties (persistent), cấu hình exchange/queue/binding, cơ chế phát hiện unroutable, retry, giới hạn latency và nguồn sự kiện bền vững. Nếu `txCommit()` ném lỗi do mất kết nối, **không mặc định** broker chưa commit: kết quả có thể chưa rõ. Lệnh rollback sau một commit có kết quả không chắc chắn **không đảm bảo thu hồi** mọi tác động đã xảy ra.

### Giới hạn của giao dịch RabbitMQ

1. **Phạm vi channel:** transaction không có nghĩa vụ gom thao tác từ nhiều AMQP channel hoặc nhiều connection.
2. **Không phải ACID như database:** tài liệu RabbitMQ mô tả transactions gần với khả năng gom nhóm thao tác hơn là ACID tổng quát.
3. **Không bảo đảm nguyên tử trên nhiều queue:** một publish đến nhiều queue có thể chỉ xuất hiện ở một số queue nếu broker sự cố đúng lúc commit. RabbitMQ cũng lưu ý không có bảo đảm atomicity tuyệt đối ngay cả khi chỉ liên quan một queue dưới một số failure mode.
4. **Không bao phủ topology:** create/delete queue, exchange, binding không thuộc AMQP transaction.
5. **Không bảo đảm message không bị giao lại:** ACK có thể không được lưu bền trong một số failure mode và consumer vẫn có thể nhận lại message.
6. **Không hỗ trợ XA với database:** `tx.commit` của broker không tham gia hai-phase commit cùng PostgreSQL/MySQL chỉ nhờ Spring annotation.

Xem [RabbitMQ Broker Semantics](https://www.rabbitmq.com/docs/semantics) để phân biệt các đảm bảo của broker với yêu cầu nguyên tử của nghiệp vụ.

## 3. AMQP transaction và publisher confirms không chạy cùng một channel

**Transactional mode** (`tx.select`) và **publisher confirm mode** (`confirm.select`) của RabbitMQ **loại trừ lẫn nhau trên cùng channel**. Không thiết kế một channel vừa gọi `txSelect()` vừa gọi `confirmSelect()`: broker sẽ từ chối thay đổi mode và có thể đóng channel.

| Khả năng | AMQP transaction | Publisher confirms |
| --- | --- | --- |
| Kích hoạt ở channel | `tx.select` | `confirm.select` |
| Cơ chế nhận kết quả | `tx.commit-ok` hoặc lỗi commit | `basic.ack` / `basic.nack` theo publish |
| Rollback các publish chưa commit | Có | Không |
| Hiệu năng | Overhead lớn, đặc biệt nếu commit từng message | Phù hợp publisher throughput cao hơn khi xử lý confirm bất đồng bộ |
| Có thể bật đồng thời trên **cùng channel** | **Không** | **Không** |
| Tạo nguyên tử với DB qua JDBC/JPA | **Không** | **Không** |

Ứng dụng **có thể có các channel khác nhau** phục vụ những luồng riêng: một luồng transactional và một luồng publisher confirm. Tuy nhiên phải tách cấu hình và không cố kích hoạt cả hai mode trên cùng channel. Spring AMQP thường khuyến nghị publisher confirms cho luồng gửi độc lập có throughput cao; bật channel transactions chỉ khi thật sự cần semantics của transaction.

**Publisher confirms cũng không tự xác nhận message đã được route tới queue mong đợi**. Khi cần phát hiện unroutable, kết hợp mandatory + publisher returns. Khi cần giao dịch với database, cả hai lựa chọn đều cần xem xét khoảng hở giữa hai hệ thống.

## 4. Spring AMQP: bật channelTransacted cho RabbitTemplate

`RabbitTemplate` cung cấp `setChannelTransacted(true)`. Khi thuộc tính này bật:

- Nếu **không có** Spring transaction đang hoạt động trên thread: template dùng transactional channel, và commit/rollback các thao tác theo phạm vi lời gọi.
- Nếu **đã có** Spring transaction bên ngoài và channel được đồng bộ với nó: Spring AMQP trì hoãn commit/rollback Rabbit transaction đến giai đoạn hoàn tất transaction bên ngoài.
- Nếu `channelTransacted=false`: các thao tác qua template **không tự tham gia AMQP transaction**, dù trong một phương thức có `@Transactional` cho database.

### Khai báo RabbitTemplate transactional

```java
package com.example.orders;

import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
public class RabbitTxConfiguration {

    @Bean("transactionalRabbitTemplate")
    RabbitTemplate transactionalRabbitTemplate(
            ConnectionFactory connectionFactory) {

        RabbitTemplate template = new RabbitTemplate(connectionFactory);
        template.setChannelTransacted(true);
        return template;
    }
}
```

Không phải bật transaction cho **mọi** `RabbitTemplate` trong toàn hệ thống. Nên đặt bean có tên riêng cho workflow cần transaction và giữ cấu hình gửi theo confirms riêng cho publisher worker khi dùng outbox.

### Publish một message với giao dịch RabbitMQ, không có DB

```java
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.stereotype.Service;

@Service
public class RabbitOnlyPublisher {
    private final RabbitTemplate txRabbitTemplate;

    public RabbitOnlyPublisher(
            @Qualifier("transactionalRabbitTemplate")
            RabbitTemplate txRabbitTemplate) {
        this.txRabbitTemplate = txRabbitTemplate;
    }

    public void publish(String event) {
        txRabbitTemplate.convertAndSend(
                "orders.events", "orders.created", event);
    }
}
```

Với `channelTransacted=true` và không có external transaction, Spring quản lý **transaction cục bộ của RabbitMQ** cho lời gọi trên. Nhưng `publish(...)` không có database transaction để “gắn kèm”. Đừng xem đây là bảo đảm giữa các hệ thống khác nhau.

## 5. Kết hợp @Transactional của database với RabbitTemplate

Giả sử Order Service ghi bảng `orders` và publish trong **cùng một phương thức Spring**. Ví dụ minh họa dùng JDBC và một `DataSourceTransactionManager` cho database:

```sql
CREATE TABLE orders (
    id VARCHAR(100) PRIMARY KEY,
    status VARCHAR(32) NOT NULL
);
```

### DataSourceTransactionManager — phạm vi DB

```java
package com.example.orders;

import javax.sql.DataSource;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.jdbc.datasource.DataSourceTransactionManager;

@Configuration(proxyBeanMethods = false)
public class DatabaseTxConfiguration {
    @Bean("dbTransactionManager")
    DataSourceTransactionManager dbTransactionManager(
            DataSource dataSource) {
        return new DataSourceTransactionManager(dataSource);
    }
}
```

Ứng dụng dùng JDBC cần dependency `spring-boot-starter-jdbc` và JDBC driver tương ứng database đang chạy. Nếu dùng JPA, có thể sử dụng transaction manager do JPA cung cấp; ví dụ dùng JDBC để tập trung vào transaction synchronization.

### Service giao dịch DB và thao tác publish

```java
package com.example.orders;

import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class OrderService {
    private final JdbcTemplate jdbcTemplate;
    private final RabbitTemplate txRabbitTemplate;

    public OrderService(
            JdbcTemplate jdbcTemplate,
            @Qualifier("transactionalRabbitTemplate")
            RabbitTemplate txRabbitTemplate) {
        this.jdbcTemplate = jdbcTemplate;
        this.txRabbitTemplate = txRabbitTemplate;
    }

    @Transactional(transactionManager = "dbTransactionManager")
    public void createOrder(String orderId) {
        jdbcTemplate.update(
                "INSERT INTO orders(id, status) VALUES (?, ?)",
                orderId,
                "CREATED");

        txRabbitTemplate.convertAndSend(
                "orders.events",
                "orders.created",
                "OrderCreated:" + orderId);

        // Nếu ném RuntimeException trước DB commit:
        //   DB rollback; AMQP transaction cũng được rollback.
        // Không có bảo đảm XA nếu Rabbit commit thất bại sau DB commit.
    }
}
```

Điều kiện để ví dụ hoạt động đúng như diễn giải:

- `createOrder` được gọi **qua Spring proxy**, ví dụ từ controller hoặc bean khác, chứ không tự gọi từ phương thức cùng class (self-invocation bỏ qua `@Transactional` trong cấu hình proxy mặc định).
- Cả JDBC và RabbitTemplate chạy trong **cùng thread và transaction context**; không tùy tiện gọi `@Async` hoặc tạo thread mới giữa chừng.
- `RabbitTemplate` thực sự đặt `channelTransacted=true`.
- Chọn rõ `transactionManager = "dbTransactionManager"`; Spring có thể có nhiều `PlatformTransactionManager` và tên không rõ có thể dùng sai manager.
- Exchange, queue, binding và quyền đã được provision phù hợp; việc tạo topology là bước vận hành độc lập với transaction.

### Thứ tự commit theo Best Efforts One Phase Commit

Trong ví dụ trên, Spring sử dụng transaction DB làm transaction bên ngoài và đồng bộ AMQP transaction với vòng đời của nó:

```mermaid
sequenceDiagram
    autonumber
    participant S as OrderService
    participant DB as Database
    participant R as RabbitMQ
    S->>DB: BEGIN
    S->>DB: INSERT orders(DH-1001)
    S->>R: basic.publish (trong AMQP transaction)
    alt Lỗi nghiệp vụ / DB rollback
        DB-->>S: ROLLBACK
        S->>R: tx.rollback
    else DB commit thành công
        DB-->>S: COMMIT OK
        S->>R: tx.commit (giai đoạn đồng bộ sau DB)
        R-->>S: tx.commit-ok hoặc lỗi/không chắc chắn
    end
```

**BE1PC (Best Efforts One Phase Commit)** nghĩa là cố điều phối hai resource manager mà **không có XA coordinator và giao thức 2PC**. Nó xử lý tốt hướng “business code lỗi trước DB commit thì không publish”, nhưng còn một khe hở quan trọng sau DB commit.

### Khe hở: DB commit thành công nhưng AMQP commit thất bại

1. Database commit thành công, bản ghi `orders` đã bền vững.
2. Connection RabbitMQ hỏng đúng lúc Spring bắt đầu `tx.commit` hoặc chưa nhận được `tx.commit-ok`.
3. RabbitMQ transaction có thể chưa commit hoặc đã commit mà phản hồi bị thất lạc.
4. Database **không thể tự rollback** vì commit đã xong.
5. Ứng dụng phải đối soát và phục hồi thông qua nguồn event bền vững, nếu muốn đảm bảo cuối cùng phát hành đầy đủ.

Theo tài liệu Spring AMQP, lỗi AMQP commit trong giai đoạn transaction synchronization có thể chỉ được ghi log bởi `spring-tx` và **không tự ném exception về mã gọi ban đầu**. Vì vậy một `@Transactional` method trả về bình thường **không phải bằng chứng chắc chắn rằng cả DB và RabbitMQ đều commit**.

**Không dùng `@Transactional("dbTransactionManager")` như thể nó tạo nguyên tử XA giữa RabbitMQ và database.** Nếu yêu cầu bắt buộc là “mọi Order đã commit sẽ có một event có thể phát lại”, lựa chọn thông thường là **transactional outbox**.

## 6. Phát hiện lỗi AMQP ở after-completion

Spring AMQP có cơ chế tùy chọn ghi nhận lỗi đồng bộ transaction:

```java
import org.springframework.amqp.rabbit.connection.ConnectionFactoryUtils;

// Bật lúc khởi tạo ứng dụng, có hiệu lực toàn cục.
ConnectionFactoryUtils.enableAfterCompletionFailureCapture(true);

// orderService phải là Spring-managed proxy; phương thức trả về sau
// khi Spring hoàn tất database transaction trên cùng thread.
orderService.createOrder("DH-1002");

// Gọi trên CHÍNH thread đã commit transaction.
// Có thể ném AfterCompletionFailedException nếu Rabbit tx commit lỗi.
ConnectionFactoryUtils.checkAfterCompletion();
```

Đây là đoạn minh họa tại điểm gọi, không phải class Java độc lập. Cần quản lý tính chất **thread-local** của lỗi và không chuyển `checkAfterCompletion()` sang một thread async khác. Cơ chế capture là cài đặt **toàn cục**, áp dụng cho các thread, nên phải thiết kế rõ ai bật và ai chịu trách nhiệm kiểm tra sau transaction.

**Giới hạn của kiểm tra:** phát hiện lỗi AMQP ở giai đoạn sau DB commit giúp alert/đối soát; nó **không thể hoàn tác DB transaction đã commit**. Nếu Rabbit đã commit nhưng phản hồi bị mất, trạng thái publish vẫn có thể chưa chắc chắn. Không coi exception được capture là lý do xóa/ghi đè dữ liệu; dùng event ID và outbox/inbox để xử lý lại an toàn.

## 7. RabbitTransactionManager là transaction manager của RabbitMQ

Spring AMQP cung cấp `org.springframework.amqp.rabbit.transaction.RabbitTransactionManager`:

```java
package com.example.orders;

import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.amqp.rabbit.transaction.RabbitTransactionManager;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
public class RabbitOnlyTxManagerConfiguration {
    @Bean("rabbitTransactionManager")
    RabbitTransactionManager rabbitTransactionManager(
            ConnectionFactory rabbitConnectionFactory) {
        return new RabbitTransactionManager(rabbitConnectionFactory);
    }
}
```

Nó triển khai `PlatformTransactionManager` để quản lý **AMQP channel transaction** từ Spring. Khi `RabbitTemplate` lấy channel qua Spring infrastructure, nó có thể phát hiện channel đang được bind với transaction hiện tại.

Nhưng đây là **Rabbit transaction manager**, không phải **DataSourceTransactionManager** hoặc `JpaTransactionManager`:

| Manager | Resource thực sự quản lý | Có thể dùng để commit/rollback |
| --- | --- | --- |
| `DataSourceTransactionManager` | JDBC `Connection` của DB | SQL trong transaction database |
| `JpaTransactionManager` | EntityManager/JPA transaction | Hoạt động JPA trong transaction |
| `RabbitTransactionManager` | RabbitMQ `ConnectionFactory` và channel | AMQP publishes/acknowledgements transactional |

**`RabbitTransactionManager` không hỗ trợ XA transaction với database**. Đừng gắn `@Transactional("rabbitTransactionManager")` lên hàm gọi JDBC rồi mong SQL rollback theo AMQP transaction. Muốn DB transaction phải dùng transaction manager phù hợp với DB.

Khi dự án có nhiều transaction manager, hãy chỉ định tên rõ ràng trong `@Transactional` và factory listener. Đừng thêm một `RabbitTransactionManager` như bean duy nhất rồi giả định toàn bộ annotation giao dịch đã bao phủ cả hai hệ thống.

## 8. Consumer: đồng bộ DB transaction với việc ACK message

Chiều ngược lại cũng quan trọng: Billing Service **consume OrderCreated**, ghi database và sau đó phải xác nhận message. Nếu listener ACK trước khi DB commit, crash có thể làm message mất khỏi queue nhưng hóa đơn chưa được tạo.

Trong Spring AMQP, một cách triển khai là cấu hình listener container có **external DB transaction manager** và `channelTransacted=true`. Container quản lý delivery acknowledgement theo giao dịch RabbitMQ, đồng thời mở DB transaction cho listener.

### Cấu hình listener container factory

```java
package com.example.billing;

import org.springframework.amqp.core.AcknowledgeMode;
import org.springframework.amqp.rabbit.config.SimpleRabbitListenerContainerFactory;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.transaction.PlatformTransactionManager;

@Configuration(proxyBeanMethods = false)
public class BillingTxListenerConfiguration {
    @Bean("billingTxListenerFactory")
    SimpleRabbitListenerContainerFactory billingTxListenerFactory(
            ConnectionFactory rabbitConnectionFactory,
            @Qualifier("dbTransactionManager")
            PlatformTransactionManager dbTransactionManager) {

        SimpleRabbitListenerContainerFactory factory =
                new SimpleRabbitListenerContainerFactory();
        factory.setConnectionFactory(rabbitConnectionFactory);
        factory.setTransactionManager(dbTransactionManager);
        factory.setChannelTransacted(true);
        factory.setAcknowledgeMode(AcknowledgeMode.AUTO);
        factory.setPrefetchCount(10);
        factory.setDefaultRequeueRejected(false);
        return factory;
    }
}
```

Trong ví dụ, `AcknowledgeMode.AUTO` là **chế độ Spring container quản lý ACK/NACK**; nó **không phải** broker auto-ack (`NONE`). Container sử dụng channel transactional, và việc xác nhận delivery tham gia vào vòng đời transaction RabbitMQ.

Đặt `defaultRequeueRejected(false)` để tránh vòng lặp retry vô hạn khi listener ném lỗi. Khi đó, nếu cấu hình DLX/DLQ phù hợp, message lỗi có thể được dead-letter. Trong production thường cần retry có giới hạn/backoff cho lỗi tạm thời trước khi chuyển DLQ; không cố tình bỏ mọi transient failure ngay ở lần đầu.

### Listener: xử lý DB rồi để container xác nhận

```java
package com.example.billing;

import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Component;

@Component
public class BillingOrderListener {
    private final JdbcTemplate jdbcTemplate;

    public BillingOrderListener(JdbcTemplate jdbcTemplate) {
        this.jdbcTemplate = jdbcTemplate;
    }

    @RabbitListener(
            queues = "billing.order-created.q",
            containerFactory = "billingTxListenerFactory")
    public void handle(String payload) {
        if (!payload.startsWith("OrderCreated:")) {
            throw new IllegalArgumentException("Unsupported event");
        }

        String orderId = payload.substring("OrderCreated:".length());
        jdbcTemplate.update(
                "INSERT INTO billing_events(order_id) VALUES (?)",
                orderId);

        // Không gọi basicAck/basicNack ở đây: container AUTO quản lý.
        // Nếu ném exception: DB rollback, AMQP tx rollback;
        // container quyết định reject/requeue theo cấu hình.
    }
}
```

Ví dụ dùng bảng `billing_events(order_id VARCHAR(100))` đã tạo trước. Với production, cần **unique key/idempotency** theo event ID hoặc business key thích hợp; nếu record bị nhận lại sau crash mà lệnh INSERT gây duplicate exception, cần xử lý duplicate như một kết quả đã hoàn tất chứ không để message liên tục vào DLQ.

**Không nuốt exception:** nếu listener bắt `Exception` rồi chỉ log và return, container có thể xem xử lý thành công và commit/ack. Nếu muốn rollback, hãy ném lỗi ra ngoài hoặc đánh dấu transaction rollback-only theo đúng transaction manager.

**Không tự gọi `Channel.basicAck` trong listener sử dụng container `AUTO`.** Nếu cần manual ack, phải thiết kế khác và kiểm soát đúng delivery tag/channel; trộn hai cơ chế dễ dẫn đến double ack.

### DB rollback chưa đồng nghĩa message sẽ được đưa vào queue lại ngay

RabbitMQ AMQP transaction áp dụng cho ACK, không “rollback việc consume” như database rollback một câu SELECT. Sau khi rollback transaction có delivery chưa hoàn tất, Spring container còn phải **reject hoặc requeue** tùy `defaultRequeueRejected`, loại exception và cấu hình retry.

| Trường hợp | DB | RabbitMQ / consumer |
| --- | --- | --- |
| Listener thành công và cả hai commit | Commit | Delivery được ACK/commit; queue giải phóng message |
| Listener ném lỗi trước commit | Rollback | AMQP transaction rollback; container áp dụng reject/requeue policy |
| DB commit thất bại | Rollback/không chắc tùy DB failure | Spring cố rollback AMQP transaction; message cần được xử lý theo policy |
| DB commit xong, Rabbit commit/ACK không chắc | Đã commit | Message có thể redeliver; cần idempotent consumer |
| Consumer process chết | Có thể đã commit hoặc chưa | Broker có thể giao lại unacked delivery khi phát hiện channel/connection đóng |

Để tránh duplicate side effect, dùng **inbox table** chứa `eventId` có unique constraint và cập nhật nghiệp vụ trong **cùng DB transaction**. Delivery tag chỉ dùng ack/nack lần giao hiện tại và không phải khóa idempotency. Cờ `redelivered` cũng không đủ chứng minh DB đã commit.

## 9. Rủi ro của mô hình Best Efforts 1PC

### Khe hở publish sau DB commit

```mermaid
sequenceDiagram
    autonumber
    participant App as Order Service
    participant DB as Database
    participant MQ as RabbitMQ
    App->>DB: BEGIN + INSERT order
    App->>MQ: basic.publish (tx)
    DB-->>App: COMMIT thành công
    App->>MQ: tx.commit
    MQ--xApp: lỗi mạng/commit không rõ
    Note over App,DB: Order đã commit; không thể rollback DB
    Note over App,MQ: Sự kiện có thể đã hoặc chưa được lưu
```

Ngay cả khi `@Transactional` không ném exception, không thể khẳng định một giao dịch xuyên DB + RabbitMQ thành công nguyên tử. Đây là hạn chế bản chất của đồng bộ transaction mà không có XA.

### Khe hở consume sau DB commit

```mermaid
sequenceDiagram
    autonumber
    participant R as RabbitMQ
    participant L as Billing listener
    participant DB as Billing DB
    R->>L: Deliver OrderCreated(eventId=42)
    L->>DB: INSERT invoice + inbox eventId=42
    DB-->>L: COMMIT thành công
    L--xR: ACK/tx.commit thất lạc
    R->>L: Redelivery eventId=42
    L->>DB: Nhận diện inbox: đã xử lý
    L->>R: ACK delivery mới
```

DB transaction xử lý nghiệp vụ có thể đã thành công **trước khi** RabbitMQ coi delivery được ack xong. Consumer phải chấp nhận khả năng chạy lại cùng event và bảo vệ side effects.

### Những điều transaction không cung cấp

| Mong muốn | AMQP transaction + DB synchronization có bảo đảm? | Bổ sung khi cần |
| --- | --- | --- |
| Rollback publish khi nghiệp vụ lỗi **trước DB commit** | Thường có, khi cấu hình đúng `channelTransacted=true` | Test failure path, quản lý exception |
| DB commit và Rabbit commit luôn nguyên tử | **Không** | Transactional outbox / reconciliation |
| Một publish đến nhiều queue hoặc nhiều resource đều có tác động nguyên tử | **Không bảo đảm tổng quát** | Thiết kế idempotent và theo dõi từng đích |
| Consumer không bao giờ nhận duplicate | **Không** | Inbox, unique constraint, idempotent logic |
| Transaction tự động retry sau lỗi mạng | **Không** | Source replay/outbox, backoff, observability |
| Message chắc chắn được route đến queue nghiệp vụ | **Không chỉ nhờ transaction** | Routing contract, mandatory returns, topology test |
| Mọi lỗi AMQP commit đều ném exception cho người gọi | **Không** với after-completion thông thường | Failure capture + giám sát và outbox |

## 10. Transactional outbox: lựa chọn thực tế cho DB → RabbitMQ

**Transactional outbox** giải quyết khoảng hở publish bằng cách đưa **thay đổi nghiệp vụ và ý định phát event** vào **cùng transaction của database**. Publisher riêng đọc những record chưa hoàn tất và gửi đến RabbitMQ.

```mermaid
flowchart LR
    A["Order API"] -->|"Một DB transaction"| DB[("orders + outbox_events")]
    DB --> W["Outbox publisher worker"]
    W -->|"RabbitTemplate<br/>publisher confirms + returns"| MQ[("RabbitMQ queue")]
    MQ --> C["Billing consumer"]
    C --> I[("billing inbox + invoices")]
```

### Schema minh họa

```sql
CREATE TABLE orders (
    id VARCHAR(100) PRIMARY KEY,
    status VARCHAR(32) NOT NULL
);

CREATE TABLE outbox_events (
    event_id VARCHAR(100) PRIMARY KEY,
    exchange_name VARCHAR(255) NOT NULL,
    routing_key VARCHAR(255) NOT NULL,
    payload TEXT NOT NULL,
    state VARCHAR(32) NOT NULL,
    attempt_count INT NOT NULL DEFAULT 0,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);
```

### Ghi business state và outbox cùng lúc

```java
package com.example.orders;

import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class OutboxOrderService {
    private final JdbcTemplate jdbcTemplate;

    public OutboxOrderService(JdbcTemplate jdbcTemplate) {
        this.jdbcTemplate = jdbcTemplate;
    }

    @Transactional(transactionManager = "dbTransactionManager")
    public void createOrder(String orderId, String eventId) {
        jdbcTemplate.update(
                "INSERT INTO orders(id, status) VALUES (?, ?)",
                orderId, "CREATED");

        jdbcTemplate.update(
                "INSERT INTO outbox_events "
                + "(event_id, exchange_name, routing_key, payload, state) "
                + "VALUES (?, ?, ?, ?, ?)",
                eventId,
                "orders.events",
                "orders.created",
                "OrderCreated:" + orderId,
                "READY");
    }
}
```

Trong một DB transaction, hoặc **cả Order và outbox record cùng commit**, hoặc chúng cùng rollback. Không cần RabbitMQ sẵn sàng tại thời điểm API nhận yêu cầu nếu hệ thống có backlog capacity và publisher worker phát lại được.

### Quy tắc của outbox publisher

1. Lấy bản ghi `READY`/`UNKNOWN` bằng cơ chế claim an toàn khi nhiều worker (ví dụ row lock/lease có timeout), giữ **eventId** ổn định.
2. Publish vào RabbitMQ theo `exchange_name` và `routing_key`, dùng `messageId=eventId` và **correlated publisher confirms**.
3. Khi nhận **ACK và không có publisher return** theo routing contract đã kiểm chứng, đánh dấu `SENT`.
4. Khi có **NACK**, failure return hoặc timeout, giữ event trong outbox, ghi lỗi và lên lịch retry/backoff hoặc chuyển trạng thái cần can thiệp.
5. Nếu process chết sau broker ACK nhưng trước khi DB đánh dấu `SENT`, worker có thể phát lại bản tin: **consumer dùng inbox/idempotency để không xử lý lặp**.

Outbox **không bảo đảm một message vật lý duy nhất được gửi**. Nó tạo khả năng giao cuối cùng kiểu at-least-once trong điều kiện retry và nguồn dữ liệu bền vững; consumer xử lý trùng ở tầng nghiệp vụ.

### Khi nào dùng transaction channel, khi nào dùng outbox?

| Trường hợp | Cân nhắc |
| --- | --- |
| Cần nhóm một số thao tác AMQP trên một channel, có yêu cầu rollback ở broker | `channelTransacted=true`; đánh giá throughput và giới hạn atomicity |
| Đã có một DB transaction và muốn rollback thao tác AMQP khi nghiệp vụ lỗi trước commit | Best Efforts One Phase Commit có thể đủ cho workload chấp nhận rủi ro hậu commit |
| Bắt buộc phát lại được mọi sự kiện của business record đã commit | **Transactional outbox** thường phù hợp hơn |
| Publisher gửi lượng lớn message | Outbox + **asynchronous publisher confirms** thường phù hợp hơn commit AMQP từng message |
| Consumer cập nhật DB khi nhận message | Listener transaction hoặc manual ack sau commit **kết hợp inbox/idempotency** |
| Gọi API thanh toán/email bên ngoài | Idempotency key, outbox/inbox và đối soát; không có transaction chung nhờ RabbitMQ |

## 11. Kịch bản kiểm thử thực hành

Chuẩn bị: RabbitMQ broker **lab**, Spring Boot project với starter AMQP 0-9-1 đúng phiên bản, JDBC và database lab; provision exchange `orders.events`, binding `orders.created` đến queue `billing.order-created.q`. Các bài lab nên dùng tài nguyên/tài khoản riêng để không ảnh hưởng workflow production.

**Bài 1 — AMQP rollback.** Dùng Java Client `txSelect()`, publish `OrderCreated:DH-001`, gọi `txRollback()` thay vì `txCommit()`. Xác nhận message chưa được append do transaction chưa commit (đảm bảo không có consumer khác khiến kết quả bị nhầm).

**Bài 2 — AMQP commit.** Lặp lại nhưng gọi `txCommit()`, sau đó đọc queue. Giải thích tại sao `tx.commit-ok` thuộc RabbitMQ transaction, không chứng minh JDBC transaction nào đã commit.

**Bài 3 — Spring DB rollback.** Dùng `OrderService.createOrder(...)` rồi cố ý ném `RuntimeException` sau `convertAndSend` nhưng trước khi phương thức trả về. Kiểm tra dòng Order bị rollback và message chưa được commit lên broker trong điều kiện AMQP transaction hoạt động đúng.

**Bài 4 — DB commit thành công, Rabbit commit không rõ.** Trong môi trường thử nghiệm, ngắt kết nối đúng giai đoạn commit để mô phỏng. Không cố dựa vào một thời điểm network fault để khẳng định broker đã hoặc chưa lưu message; đối chiếu trạng thái DB, queue và application logs. Đề xuất cách khôi phục với outbox.

**Bài 5 — Listener DB lỗi.** Dùng container có `channelTransacted=true` và `dbTransactionManager`, làm thao tác JDBC ném lỗi. Kiểm tra DB rollback, trạng thái queue/DLQ và tác dụng của `defaultRequeueRejected=false`.

**Bài 6 — Consumer duplicate sau commit.** Mô phỏng hóa đơn đã được commit nhưng ACK mất, quan sát redelivery. Thêm inbox có unique key theo event ID; chứng minh side effect không chạy lại.

**Bài 7 — Outbox và broker downtime.** Tắt RabbitMQ lab trong lúc gọi `OutboxOrderService.createOrder(...)`; xác minh Order và outbox record vẫn commit trong database. Khởi động broker và publisher worker, kiểm tra sự kiện được gửi khi kết nối hồi phục.

**Bài 8 — Confirms vs tx.** Thử `channel.txSelect()` rồi `channel.confirmSelect()` **trên channel lab riêng**. Ghi nhận broker từ chối việc trộn hai mode, sau đó tạo hai channel riêng cho hai luồng tương ứng. Không chạy thử lỗi giao thức trên channel production.

### Bảng kết quả mong đợi

| Thử nghiệm | Database | RabbitMQ | Bài học |
| --- | --- | --- | --- |
| Publish tx rồi rollback | Không liên quan | Publish chưa commit bị hủy | AMQP transaction xử lý broker operations |
| Business exception trước DB commit | Rollback | AMQP transaction cũng rollback khi đồng bộ đúng | BE1PC bảo vệ tốt failure trước commit |
| DB commit rồi AMQP commit lỗi | **Đã commit** | Có thể chưa commit hoặc không biết chắc | Không phải XA/2PC |
| Billing commit nhưng ACK mất | **Đã commit** | Redelivery có thể xảy ra | Cần idempotent consumer |
| Broker đang down nhưng có outbox | Order + outbox cùng commit | Publish diễn ra sau khi broker phục hồi | Khả năng phát lại độc lập |

## 12. Những lỗi thường gặp

| Hiện tượng | Nguyên nhân | Cách xử lý |
| --- | --- | --- |
| Có `@Transactional` nhưng event vẫn được publish dù DB rollback | `RabbitTemplate.channelTransacted=false` hoặc mã gửi không tham gia transaction đang chạy | Kiểm tra template và thread transaction context |
| Spring báo ambiguous transaction manager | Có nhiều `PlatformTransactionManager`, không chỉ rõ | Đặt tên và khai báo `@Transactional(transactionManager="...")` |
| Transaction annotation không hiệu lực | Self-invocation, method không qua Spring proxy, gọi từ thread khác | Gọi qua bean do Spring quản lý, giữ execution context phù hợp |
| `RabbitTransactionManager` không rollback SQL | Manager chỉ quản lý RabbitMQ channel | Sử dụng DB transaction manager cho SQL |
| API trả thành công nhưng message không có trên broker | AMQP commit ở after-completion thất bại | Theo dõi failure capture, outbox và đối soát |
| Channel bị đóng khi bật publisher confirms cùng tx | `tx.select` và `confirm.select` không tương thích trên cùng channel | Tách channel/workflow, chọn một cơ chế |
| Listener fail nhưng message lặp vô hạn | `defaultRequeueRejected=true` mặc định, thiếu retry policy | Retry giới hạn/backoff, DLX/DLQ và phân loại lỗi |
| Billing tạo duplicate invoice | DB commit rồi ACK mất, nhận lại event | Inbox/unique constraint, idempotent handler |
| Message không route đến queue mong đợi | Sai binding/routing key, missing queue | Kiểm tra topology, mandatory returns; tx không sửa routing |
| Transaction AMQP quá chậm | Commit từng message hoặc tạo channel mới liên tục | Đo latency, dùng publisher confirms khi phù hợp, batch có kiểm soát |

## 13. Checklist thiết kế độ tin cậy

- [ ] Chọn đúng giao thức AMQP 0-9-1 và starter theo phiên bản Spring Boot.
- [ ] Phân biệt commit của RabbitMQ channel với commit của database.
- [ ] Nếu dùng transactional RabbitTemplate, xác nhận `channelTransacted=true` và phạm vi Spring transaction bên ngoài.
- [ ] Chọn đúng DB `PlatformTransactionManager`; không xem `RabbitTransactionManager` là XA manager.
- [ ] Không trộn `tx.select` với publisher confirm trên cùng channel.
- [ ] Phân tích riêng lỗi **trước DB commit** và **sau DB commit nhưng trước/sau Rabbit commit**.
- [ ] Xử lý lỗi after-completion bằng quan sát và đối soát; hiểu failure capture không rollback DB đã commit.
- [ ] Với listener transactional, cấu hình transaction manager, ACK mode và policy reject/requeue rõ ràng.
- [ ] Có DLX/DLQ hoặc giới hạn retry cho poison message, tránh requeue loop.
- [ ] Có event ID ổn định, inbox/unique constraint để loại side effect trùng.
- [ ] Dùng transactional outbox nếu cần chắc chắn phát lại được sự kiện khi broker tạm ngừng.
- [ ] Kiểm thử database rollback, RabbitMQ downtime, redelivery, timeout và rollback/commit ở broker lab.

## Câu hỏi tự kiểm tra

1. `tx.select`, `tx.commit` và `tx.rollback` có tác dụng trong phạm vi nào?
2. Những thao tác nào của RabbitMQ **không** nằm trong AMQP transaction?
3. Vì sao một channel không thể vừa bật transactional mode vừa bật publisher confirm mode?
4. Khi `RabbitTemplate.channelTransacted=false`, `@Transactional` của database có tự rollback một publish đã gửi không?
5. Best Efforts One Phase Commit khác XA/2PC về bảo đảm gì?
6. Sau khi DB đã commit, nếu Rabbit `tx.commit` thất bại thì ứng dụng có thể rollback đơn hàng không?
7. `RabbitTransactionManager` có quản lý được JDBC/JPA transaction không?
8. Vì sao listener dùng external DB transaction manager và `channelTransacted=true` vẫn cần idempotency?
9. AMQP transaction rollback có tự hoàn tác thao tác **nhận message** như SQL rollback SELECT không?
10. Transactional outbox giúp bảo vệ điều gì, và tại sao nó vẫn có thể tạo message trùng vật lý?
11. Khi nào dùng `ConnectionFactoryUtils.checkAfterCompletion()`, và nó có thể làm gì sau DB commit?
12. Nếu cần thông lượng cao và dễ khôi phục, vì sao outbox với asynchronous confirms có thể phù hợp hơn commit từng AMQP transaction?

## Tài liệu tham khảo

- [Spring AMQP — Transactions: channelTransacted, external TransactionManager, BE1PC](https://docs.spring.io/spring-amqp/reference/amqp/transactions.html)
- [RabbitMQ — Broker Semantics: AMQP transactions và các giới hạn atomicity](https://www.rabbitmq.com/docs/semantics)
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms)
- [Spring AMQP — AmqpTemplate và correlated publisher confirms](https://docs.spring.io/spring-amqp/reference/amqp/template.html)
- [Spring AMQP — Message Listener Container Configuration](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-consumer.html)
- [Spring Boot — RabbitMQ AMQP 0-9-1 Integration](https://docs.spring.io/spring-boot/reference/messaging/amqp.html)
- [Spring Boot 4.2 Release Notes — AMQP 0.9 Support Moved](https://github.com/spring-projects/spring-boot/wiki/Spring-Boot-4.2-Release-Notes)
