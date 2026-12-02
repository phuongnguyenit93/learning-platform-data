# Timeout RPC, phản hồi đến muộn và yêu cầu bị xử lý trùng

## Mục tiêu học tập

RabbitMQ hỗ trợ giao tiếp bất đồng bộ qua exchange, queue và binding, nhưng một số hệ thống còn dùng mẫu **RPC (Remote Procedure Call) qua message broker**: client gửi yêu cầu đến queue, chờ một message phản hồi và trình bày kết quả như một lời gọi hàm từ xa. Mẫu này hữu ích khi cần yêu cầu–phản hồi qua hạ tầng RabbitMQ, song không biến RabbitMQ thành HTTP hay tạo bảo đảm **exactly-once**.

Trong chương **RPC và mẫu tích hợp**, bài học giải quyết ba vấn đề liên quan chặt chẽ:

1. **Timeout RPC:** client không nhận phản hồi trước deadline, nhưng không biết chắc server có xử lý yêu cầu hay chưa.
2. **Phản hồi đến muộn:** server gửi reply sau khi client đã ngừng chờ; phản hồi có thể bị bỏ hoặc chuyển vào luồng xử lý lỗi, tùy loại reply destination.
3. **Yêu cầu bị xử lý trùng:** client gửi lại sau timeout hoặc RabbitMQ redeliver request, dẫn đến nguy cơ thực hiện một hành động nghiệp vụ nhiều lần.

Sau bài này, bạn có thể cấu hình `RabbitTemplate.replyTimeout`, phân biệt `replyTo`/`correlationId`/`requestId`, sử dụng Direct Reply-To, xử lý tình huống reply muộn và xây dựng server RPC **idempotent** bằng Spring AMQP.

> Ví dụ sử dụng **RabbitMQ AMQP 0-9-1** với Spring Boot, `RabbitTemplate` và `@RabbitListener`. Trên Spring Boot 3.x và 4.0–4.1, starter phù hợp là `spring-boot-starter-amqp`; từ Spring Boot 4.2, sử dụng `spring-boot-starter-rabbitmq` để tiếp tục dùng RabbitMQ AMQP 0-9-1.

## 1. RPC qua RabbitMQ thực sự diễn ra như thế nào?

Giả sử Checkout Service muốn yêu cầu Inventory Service giữ hàng. Checkout gửi một request `ReserveInventory`, chờ `Reserved` hoặc `Rejected` rồi tiếp tục quy trình đặt hàng.

```mermaid
sequenceDiagram
    autonumber
    participant C as Checkout RPC Client
    participant X as RabbitMQ Exchange
    participant Q as inventory.reserve.rpc.q
    participant S as Inventory RPC Server
    participant R as Reply destination
    C->>X: Request: requestId, replyTo, correlationId
    X->>Q: Route theo inventory.reserve
    Q->>S: Deliver request
    S->>S: Kiểm tra requestId và giữ hàng
    S->>R: Reply kèm correlationId
    R-->>C: Kết quả nếu client còn chờ
```

| Thành phần | Vai trò | Ví dụ |
| --- | --- | --- |
| Request exchange | Nhận request và chọn queue đích theo routing key | `inventory.rpc`, kiểu `direct` |
| Request queue | Nơi server nhận yêu cầu, có thể có nhiều replica server cùng consume | `inventory.reserve.rpc.q` |
| Request routing key | Định tuyến đến handler RPC | `inventory.reserve` |
| `replyTo` | Địa chỉ để server gửi phản hồi, thường do client đặt | `amq.rabbitmq.reply-to` hoặc tên queue phản hồi |
| `correlationId` | Ghép một reply với **đúng lời gọi đang chờ** | ID do Spring RPC template quản lý |
| `requestId` (business ID) | Nhận diện **cùng một yêu cầu nghiệp vụ** qua các lần gửi lại | `reserve:order-1001:item-42` |

Đừng đồng nhất hai loại ID:

- **Correlation ID** phục vụ vận chuyển và ghép phản hồi **theo lần gọi**. Một lời gọi RPC mới có thể được cấp correlation ID mới dù đang retry cùng nghiệp vụ.
- **Business request ID / idempotency key** phải **giữ nguyên** khi retry cùng thao tác logic. Server dùng nó để tránh giữ hàng, trừ tiền hoặc tạo chứng từ lặp.

Spring `RabbitTemplate` có thể tự tạo và quản lý correlation ID cho mỗi lần `sendAndReceive`/`convertSendAndReceive`. Ứng dụng không nên cố ghi đè cơ chế correlation mặc định khi chưa có lý do và kiểm thử rõ ràng.

## 2. Timeout RPC chỉ là hết thời gian chờ của client

Spring AMQP hỗ trợ RPC đồng bộ:

```java
Object reply = rabbitTemplate.convertSendAndReceive(
        "inventory.rpc",
        "inventory.reserve",
        "reserve:order-1001:item-42");

if (reply == null) {
    // Không có reply trước replyTimeout.
    // KHÔNG được suy ra Inventory chưa giữ hàng.
}
```

Theo Spring AMQP, `sendAndReceive`/`convertSendAndReceive` mặc định chờ **5 giây** rồi trả về `null` nếu không có reply. Có thể điều chỉnh `RabbitTemplate.setReplyTimeout(...)` theo mili giây. Đây là timeout ở **requester**, không phải lệnh hủy request hoặc rollback tác vụ của server.

### Vì sao timeout không có nghĩa là server chưa xử lý?

```mermaid
sequenceDiagram
    autonumber
    participant C as Checkout Client
    participant Q as RabbitMQ Queue
    participant S as Inventory Server
    participant DB as Inventory DB
    C->>Q: Request ID=R1001, correlation=C1
    Q->>S: Deliver request
    S->>DB: COMMIT giữ hàng R1001
    Note over C: Hết replyTimeout
    C->>C: Trả về UNKNOWN / timeout
    S-->>C: Reply đến muộn hoặc mất trên đường về
    Note over C,DB: DB có thể đã commit dù client thấy timeout
```

Những nguyên nhân có thể dẫn tới timeout:

- Request chờ trong queue quá lâu do backlog hoặc server có ít consumer.
- Server đã nhận nhưng xử lý chậm hơn deadline.
- Server xử lý và commit thành công, nhưng lỗi khi publish reply.
- Reply được publish nhưng requester disconnect hoặc reply destination không còn hoạt động.
- Reply không mang correlation ID đúng nên không ghép được với lời gọi đang chờ.
- Kết nối RabbitMQ có sự cố, hoặc thông điệp không route đúng đến request queue.

**Không có phản hồi** là một kết quả chưa chắc chắn. API nghiệp vụ nên trả trạng thái **UNKNOWN/PENDING** thay vì tự động báo “thao tác thất bại và chưa xảy ra”, nhất là với thanh toán, xuất kho, trừ số dư hoặc giữ hàng.

### Phân biệt các loại deadline

| Cơ chế | Điều gì hết hạn? | Có hủy công việc server? |
| --- | --- | --- |
| `RabbitTemplate.replyTimeout` | Thời gian client chờ reply của lời gọi RPC đồng bộ | **Không** |
| Timeout HTTP/gRPC của API gọi vào Checkout | Thời gian frontend hoặc API gateway chờ Checkout | **Không tự hủy** RPC/server |
| TTL của message trong RabbitMQ | Request còn nằm chờ ở queue và hết hạn theo cơ chế TTL | Có thể hết hạn **trước khi được giao**; không thu hồi công việc đã bắt đầu |
| Deadline ứng dụng gửi kèm request | Cam kết thời gian có ý nghĩa nghiệp vụ | Server chỉ tuân theo nếu **được lập trình kiểm tra** |
| Connection/heartbeat timeout | Khả năng kết nối đến broker | Không chứng minh transaction nghiệp vụ đã rollback |

Nếu client chờ 2 giây còn server xử lý 5 giây, một hệ thống hoàn toàn khỏe mạnh vẫn có thể tạo rất nhiều timeout. Phải đo **queue wait time + thời gian xử lý + thời gian truyền reply** trước khi chọn timeout; không chỉ tăng con số để che giấu backlog.

## 3. Phản hồi đến muộn: correlation bảo vệ lời gọi mới

Giả sử client gọi lần đầu với `correlationId=C1`, timeout, rồi retry với `correlationId=C2` nhưng cùng `requestId=R1001`. Reply cho C1 đến sau khi C2 đã bắt đầu.

```mermaid
sequenceDiagram
    autonumber
    participant C as RPC Client
    participant Q as Request Queue
    participant S as RPC Server
    C->>Q: Request R1001 / correlation C1
    Q->>S: Giao request đầu
    Note over C: Deadline C1 hết hạn
    C->>Q: Retry R1001 / correlation C2
    S-->>C: Reply C1 đến muộn
    Note over C: Không ghép C1 vào lời gọi C2
    Q->>S: Giao lại cùng business request
    S->>S: Idempotency: trả kết quả đã lưu
    S-->>C: Reply C2
```

Spring AMQP `RabbitTemplate` quản lý các lời gọi đang chờ theo correlation và không để reply muộn của một request được gán nhầm cho request khác. **Tuy nhiên correlation không ngăn server xử lý nghiệp vụ lần thứ hai**; đó là trách nhiệm của business request ID và idempotency.

### Direct Reply-To: nhanh nhưng không lưu bền phản hồi

Khi broker hỗ trợ và không cấu hình reply queue riêng, `RabbitTemplate` thường tự dùng **RabbitMQ Direct Reply-To**. `amq.rabbitmq.reply-to` không phải queue thật để lưu message:

- Không cần tạo/xóa reply queue cho mỗi RPC; giảm chi phí metadata.
- Reply được giao theo cơ chế **volatile, at-most-once**; không buffer và không lưu bền.
- Nếu requester không còn kết nối hoặc không nhận được reply, broker có thể **bỏ reply**.
- Direct Reply-To không xuất hiện như queue thông thường trong RabbitMQ Management UI.
- Với Direct Reply-To, server không thể dùng `mandatory` như bảo đảm reply đã tới requester: broker có thể xem pseudo-address là routed ngay cả khi client đã rời đi.

Do đó, nếu reply bị mất, RPC caller phải có cách **tra cứu trạng thái theo request ID** hoặc **retry an toàn**. Không nên dùng Direct Reply-To khi yêu cầu phản hồi nhất thiết phải được lưu và phát lại qua nhiều giờ; cân nhắc queue phản hồi thật và thiết kế lưu kết quả bền vững.

### Fixed reply queue: late replies có thể được điều tra

Khi dùng một **reply queue tên cố định**, Spring AMQP `RabbitTemplate` cần được nối với một listener container nhận reply. Khi phản hồi đến sau timeout, Spring có thể reject reply chưa còn tương quan, thay vì trả nhầm cho request mới. Nếu reply queue có dead-letter exchange phù hợp, những reply bị reject **có thể** được chuyển sang queue điều tra.

Ví dụ kiến trúc:

```text
Inventory RPC Server
    |
    | replyTo = checkout.reply.instance-a.q
    v
checkout.reply.instance-a.q   (fixed reply queue)
    |
    | Spring RabbitTemplate không còn pending correlationId
    v
Reject late reply (không requeue)
    |
    | Nếu DLX được cấu hình và route đúng
    v
checkout.late-replies.dlq
```

**Không chia sẻ một fixed reply queue giữa nhiều instance hoặc nhiều `RabbitTemplate` độc lập**: broker phân phối message theo competing consumer, có thể giao reply cho sai instance đang không giữ correlation tương ứng. Dùng một queue reply riêng cho mỗi requester instance hoặc thiết kế bộ điều phối reply chung có định tuyến, lưu trữ và ownership rõ ràng.

**Một reply queue durable không tự bảo đảm reply đến đúng client.** Cần xem message persistence, ACK, retention, DLX, routing và quy trình đối soát; nếu client timeout rồi xóa trạng thái chờ thì một reply đến sau vẫn không nên tự động được coi là kết quả của một yêu cầu mới.

## 4. Điều gì tạo ra yêu cầu bị xử lý trùng?

Có ít nhất bốn tình huống:

1. **Client timeout rồi gửi lại.** Lần đầu có thể đã commit; lần sau mang correlation ID mới nhưng request ID nghiệp vụ giống nhau.
2. **Consumer chưa ACK rồi mất kết nối.** RabbitMQ redeliver request; server có thể thấy cùng message thêm lần nữa, đôi khi có delivery tag khác.
3. **Server đã commit rồi crash trước khi reply hoặc ACK.** Sau khởi động lại, request có thể được xử lý lại.
4. **Nhiều client/worker gửi cùng command.** Hai lời gọi cạnh tranh với cùng business ID, do retry chạy song song hoặc người dùng bấm lại.

| Tình huống | Request ID nghiệp vụ | Correlation ID | Nguy cơ |
| --- | --- | --- | --- |
| Lần RPC đầu | `reserve:O1001:S42` | `C1` | Giữ hàng lần đầu |
| Retry do timeout | **Cùng `reserve:O1001:S42`** | `C2` | Giữ hàng lần hai nếu server không idempotent |
| Broker redelivery | Cùng ID trong payload/header | Có thể giữ correlation của delivery gốc | Ghi DB lại sau crash |
| Hai người dùng thao tác **khác nhau** | Nên có hai business ID khác nhau | Hai correlation khác nhau | Không nên dedup nhầm hai nghiệp vụ hợp lệ |

**Delivery tag không phải khóa idempotency.** Nó chỉ định danh một delivery trên channel consumer. `messageId` và `correlationId` cũng không khiến RabbitMQ classic queue tự loại message trùng. Cần cơ chế ở **server nghiệp vụ**.

### Idempotency cần đạt điều gì?

Với request ID `R1001`:

- Nếu chưa từng xử lý: thực hiện side effect **một lần** và lưu kết quả tương ứng.
- Nếu đang xử lý: không chạy đồng thời cùng side effect thêm lần nữa; có thể chờ, trả `PENDING` hoặc áp dụng conflict policy rõ ràng.
- Nếu đã thành công: trả lại **kết quả đã lưu** cho caller mới, với **correlation ID của lần RPC hiện tại**.
- Nếu thất bại nghiệp vụ có kết quả xác định (ví dụ hết hàng): quyết định rõ có lưu kết quả thất bại để retry không tự biến thành nghiệp vụ khác.
- Nếu gặp lỗi tạm thời trước commit: phải có chiến lược để retry có thể hoàn tất mà không giữ mãi trạng thái PENDING.

Đối với hai request ID khác nhau nhưng payload trùng nhau, ứng dụng không nên tự coi là cùng thao tác trừ khi contract quy định rõ business key nào định danh một sự kiện.

## 5. Ví dụ Spring Boot request/reply hoàn chỉnh

Ta xây dựng hai ứng dụng logic: Checkout RPC Client và Inventory RPC Server. Cả hai sử dụng Spring AMQP **AMQP 0-9-1** với cùng một request exchange/queue; reply được Spring AMQP quản lý.

### 5.1. Dependency

Nếu dự án thuộc Spring Boot 3.x hoặc 4.0–4.1:

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-amqp</artifactId>
</dependency>
```

Nếu sử dụng Spring Boot 4.2+ mà vẫn cần `RabbitTemplate` AMQP 0-9-1:

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-rabbitmq</artifactId>
</dependency>
```

Để Spring Boot parent/BOM quản lý phiên bản tương thích của Spring AMQP và RabbitMQ Java Client, không tự trộn phiên bản từ các hướng dẫn thuộc nhánh khác nhau.

### 5.2. Request topology

```java
package com.example.rpc;

import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
public class RpcTopology {
    public static final String EXCHANGE = "inventory.rpc";
    public static final String REQUEST_QUEUE = "inventory.reserve.rpc.q";
    public static final String ROUTING_KEY = "inventory.reserve";

    @Bean
    DirectExchange rpcExchange() {
        return new DirectExchange(EXCHANGE, true, false);
    }

    @Bean
    Queue reserveRequestQueue() {
        return QueueBuilder.durable(REQUEST_QUEUE).build();
    }

    @Bean
    Binding rpcBinding(
            Queue reserveRequestQueue, DirectExchange rpcExchange) {
        return BindingBuilder.bind(reserveRequestQueue)
                .to(rpcExchange).with(ROUTING_KEY);
    }
}
```

Ví dụ đưa topology vào một module riêng cho môi trường lab. Trong hệ thống microservices thật, **chủ sở hữu của request exchange/queue** cần được xác định; không bắt buộc mỗi client RPC đều có quyền tạo queue server. Những bean này được `RabbitAdmin` khai báo khi cấu hình và quyền phù hợp; queue/exchange tồn tại với tham số khác có thể gây `PRECONDITION_FAILED`.

### 5.3. Cấu hình RabbitTemplate cho requester

```java
package com.example.rpc;

import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
public class RpcClientConfiguration {
    @Bean("rpcRabbitTemplate")
    RabbitTemplate rpcRabbitTemplate(ConnectionFactory connectionFactory) {
        RabbitTemplate template = new RabbitTemplate(connectionFactory);
        template.setReplyTimeout(3_000L); // 3 giây cho bài thực hành
        template.setReplyErrorHandler(error -> {
            // Quan sát phản hồi bất thường/đến muộn trên Direct Reply-To.
            // Không retry hoặc block luồng listener từ callback này.
            System.err.println("Unmatched/late RPC reply: " + error);
        });
        return template;
    }
}
```

`setReplyErrorHandler` hỗ trợ nhận lỗi từ cơ chế Direct Reply-To listener container (bao gồm reply đến muộn hoặc thiếu correlation). Không có nghĩa callback luôn chạy cho **mọi** reply mất trên network: Direct Reply-To không lưu bền reply, nên một reply bị broker bỏ có thể không bao giờ tới ứng dụng.

Lựa chọn `3_000 ms` chỉ để dễ kiểm thử timeout; production cần chọn thời hạn theo queue wait time, thời gian xử lý thực tế và SLA của caller.

### 5.4. Client gọi RPC và phân biệt timeout

```java
package com.example.rpc;

import org.springframework.amqp.AmqpException;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.stereotype.Service;

@Service
public class InventoryRpcClient {
    private final RabbitTemplate rpcTemplate;

    public InventoryRpcClient(
            @Qualifier("rpcRabbitTemplate") RabbitTemplate rpcTemplate) {
        this.rpcTemplate = rpcTemplate;
    }

    public RpcCallResult reserveOnce(String requestId, String sku) {
        // requestId do Checkout tạo và giữ nguyên qua retry.
        // Demo dạng text; production nên dùng JSON/schema rõ ràng.
        String command = requestId + "|" + sku;

        try {
            Object reply = rpcTemplate.convertSendAndReceive(
                    RpcTopology.EXCHANGE,
                    RpcTopology.ROUTING_KEY,
                    command);

            if (reply == null) {
                return new RpcCallResult(
                        "UNKNOWN_TIMEOUT",
                        requestId,
                        "Chưa có phản hồi; không biết server đã commit chưa");
            }

            return new RpcCallResult(
                    "REPLIED",
                    requestId,
                    reply.toString());
        }
        catch (AmqpException transportError) {
            return new RpcCallResult(
                    "UNKNOWN_TRANSPORT",
                    requestId,
                    "Lỗi gửi/nhận RPC: " + transportError.getMessage());
        }
    }

    public record RpcCallResult(
            String status, String requestId, String detail) {
    }
}
```

Ở đây `UNKNOWN_TIMEOUT` **không phải** `REJECTED` hoặc `NOT_RESERVED`. Tầng API nên truyền đạt rõ trạng thái chưa xác định (ví dụ `PENDING`, mã tác vụ để tra cứu, hoặc HTTP `202 Accepted` trong một thiết kế phù hợp). Không nên trả “không giữ hàng” nếu có thể server đã giữ hàng.

Ví dụ trên phân loại mọi `AmqpException` thành chưa xác định theo hướng bảo thủ. Trong ứng dụng thật, hãy phân biệt lỗi cấu hình/không định tuyến, lỗi quyền, lỗi kết nối và lỗi reply conversion để quyết định có retry hay cần sửa cấu hình. Nếu không phân loại, một routing key sai có thể gây timeout và retry nóng vô ích.

### 5.5. Inventory RPC Server

`@RabbitListener` có thể trả về giá trị; Spring AMQP xử lý `replyTo` và correlation để gửi reply cho requester theo mẫu request/reply:

```java
package com.example.rpc;

import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class InventoryRpcHandler {
    private final InventoryReservationService reservationService;

    public InventoryRpcHandler(
            InventoryReservationService reservationService) {
        this.reservationService = reservationService;
    }

    @RabbitListener(queues = RpcTopology.REQUEST_QUEUE)
    public String reserve(String command) {
        String[] parts = command.split("\\|", 2);
        if (parts.length != 2
                || parts[0].isBlank()
                || parts[1].isBlank()) {
            throw new IllegalArgumentException("Invalid RPC command");
        }

        String requestId = parts[0];
        String sku = parts[1];

        // Phương thức này phải idempotent theo requestId.
        // Nếu requestId đã thành công, trả cùng kết quả đã lưu.
        return reservationService.reserveOnce(requestId, sku);
    }
}
```

Contract service nghiệp vụ:

```java
package com.example.rpc;

public interface InventoryReservationService {
    // Nếu requestId chưa xử lý: giữ hàng và lưu kết quả.
    // Nếu requestId đã hoàn tất: trả kết quả lưu sẵn.
    // Nếu request đang xử lý: áp dụng chính sách chờ/PENDING.
    String reserveOnce(String requestId, String sku);
}
```

Để chạy được project, bạn cần một bean hiện thực `InventoryReservationService` và backend dữ liệu phù hợp. Đoạn code cố ý không giả định database cụ thể: **idempotency phải được hiện thực thật sự**, không chỉ ghi comment. Các ví dụ dùng chuỗi có ký tự `|` để minh họa; production nên dùng serializer JSON/protobuf, schema validation, giới hạn kích thước và kiểm tra dữ liệu đầu vào.

Nếu listener ném exception thay vì trả String, không mặc định requester sẽ nhận được “reply chứa exception”. Spring AMQP có cơ chế cấu hình trả exception, nhưng gửi exception Java tuần tự hóa qua mạng thường không phù hợp làm public contract; nên định nghĩa reply lỗi có schema rõ và kiểm soát consumer error handler/DLQ.

## 6. Cài đặt idempotency thực sự ở Inventory Service

Mẫu khuyến nghị với database giao dịch là **inbox/request ledger + business state** trong **cùng một transaction**.

### Lược đồ tham khảo

```sql
CREATE TABLE rpc_request_results (
    request_id VARCHAR(150) PRIMARY KEY,
    request_fingerprint VARCHAR(255) NOT NULL,
    result_status VARCHAR(32) NOT NULL,
    response_body TEXT NOT NULL,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE reservations (
    reservation_id VARCHAR(150) PRIMARY KEY,
    request_id VARCHAR(150) NOT NULL UNIQUE,
    sku VARCHAR(100) NOT NULL,
    state VARCHAR(32) NOT NULL
);
```

Khi xử lý một `requestId`:

1. Kiểm tra **request ID kèm fingerprint của payload**. Nếu cùng ID nhưng payload khác, phải báo **CONFLICT** chứ không trả kết quả cũ cho nghiệp vụ khác.
2. Claim request bằng **unique constraint** hoặc khóa giao dịch phù hợp; không chỉ đọc `SELECT` rồi ghi `INSERT` mà thiếu bảo vệ đồng thời.
3. Thực hiện giữ hàng và lưu `response_body` trong **cùng database transaction**. Sau commit, một retry sẽ đọc được kết quả bền vững.
4. Nếu request đã hoàn tất, trả **cùng business result**; reply gửi cho từng RPC attempt sẽ có correlation của attempt hiện tại.
5. Nếu transaction rollback, không đánh dấu request đã hoàn tất. Nếu đang có request `PENDING`, đặt cơ chế lease/timeout và reconciliation, tránh giữ một trạng thái treo vĩnh viễn.

```text
Pseudo-code (logic, không phải Java biên dịch):

handle(requestId, fingerprint, command):
  BEGIN TRANSACTION
    existing = lock_or_insert_request_id(requestId)
    if existing.completed:
        assert existing.fingerprint == fingerprint
        COMMIT
        return existing.saved_response

    result = reserve_inventory_once(command)
    save_result_for_request(requestId, fingerprint, result)
  COMMIT
  return result
```

**Atomicity giữa business side effect và ledger rất quan trọng.** Nếu đặt “đã xử lý” ở transaction A nhưng giữ hàng ở transaction B, crash giữa hai transaction có thể gây mất hành động nghiệp vụ. Nếu side effect là API bên ngoài (thanh toán, email), dùng thêm **idempotency key của hệ thống đích**, outbox, saga hoặc reconciliation vì một database transaction không thể rollback mọi thao tác bên ngoài.

### Vì sao lưu cả reply?

Khi lần đầu giữ hàng thành công nhưng reply bị mất, caller gửi lại với cùng `requestId`. Nếu server chỉ phát hiện ID trùng rồi “bỏ qua không trả lời”, RPC retry lại tiếp tục timeout. Server nên **trả kết quả đã lưu** mà không tái thực hiện side effect.

```text
Attempt C1: reserve(R1001) -> DB commit -> reply bị mất
Attempt C2: reserve(R1001) -> phát hiện đã DONE
            -> trả kết quả đã lưu cho correlation C2
```

Đây là **idempotent business effect + repeatable response**; không đồng nghĩa RabbitMQ gửi đúng một message hoặc request handler chỉ được invoke một lần.

## 7. Chiến lược retry, backoff và truy vấn trạng thái

Một thiết kế RPC an toàn phân loại kết quả:

| Tình huống | Điều đã biết | Hướng xử lý |
| --- | --- | --- |
| Nhận `RESERVED` với request ID đúng | Server trả kết quả xác định | Tiếp tục workflow, lưu kết quả |
| Nhận `REJECTED_OUT_OF_STOCK` | Nghiệp vụ từ chối có kết quả rõ | Không retry nóng chỉ vì muốn khác kết quả |
| `replyTimeout`, kết quả `null` | **Không biết** server đã commit hay chưa | Ghi `UNKNOWN/PENDING`, tra cứu trạng thái hoặc retry cùng ID nếu server idempotent |
| Broker không có queue request | Routing không thành công | Sửa topology/binding, không lặp vô hạn cùng key sai |
| Kết nối mất giữa chừng | Request có thể đã được broker nhận | Retry có kiểm soát, giữ business ID |
| Reply lỗi parse hoặc thiếu correlation | Không có kết quả RPC hợp lệ | Quarantine/metric; kiểm tra contract và correlation |
| Server ném transient exception | Xử lý có thể chưa hoàn tất; request có thể requeue | Dùng retry/DLX/DLQ và ledger, tránh bão redelivery |

### Quy trình đề xuất cho thao tác có side effect

```mermaid
flowchart TD
    A["Tạo requestId nghiệp vụ ổn định"] --> B["Gửi RPC attempt"]
    B --> C{"Có reply xác định<br/>trước deadline?"}
    C -->|"Có"| D["Lưu kết quả và tiếp tục"]
    C -->|"Không"| E["UNKNOWN / PENDING"]
    E --> F{"Có API/query status<br/>theo requestId?"}
    F -->|"Có"| G["Tra cứu kết quả đã commit"]
    F -->|"Không"| H["Retry có backoff<br/>cùng requestId"]
    G -->|"Chưa xong"| H
    G -->|"Đã có kết quả"| D
    H --> B
```

Với thao tác *không idempotent* như “cộng thêm 1” hoặc “trừ tiền một lần” mà chưa có idempotency key, **không tự động retry chỉ vì timeout**. Cần bổ sung contract, kiểm tra trạng thái hoặc chuyển sang workflow bất đồng bộ có lưu task ID.

**Backoff có giới hạn:** nếu retry được phép, giới hạn số attempt, tổng deadline, số request đang chờ và có jitter. Đặt cơ chế circuit breaker/bulkhead để không làm broker/server tắc nghẽn hơn khi backlog đang tăng.

**Theo dõi kết quả muộn:** nếu hệ thống quan trọng, ghi trạng thái theo `requestId` vào một store bền vững thay vì chỉ chờ một synchronous future trong bộ nhớ. Những phản hồi trễ đến một queue riêng có thể được đưa vào quy trình đối soát (có dedup và validate) nhưng **không tự động hoàn tất bất kỳ lời gọi đang chờ nào khác**.

## 8. Spring AMQP: late replies, reply queue và error handler

### Direct Reply-To mặc định

`RabbitTemplate` hỗ trợ Direct Reply-To khi broker cho phép. Trong cơ chế này:

1. Template thiết lập receiver cho pseudo-address `amq.rabbitmq.reply-to`.
2. Template gắn `replyTo` và correlation phù hợp lên request.
3. Server trả reply tới reply address có trong request.
4. Template ghép reply với lời gọi đang chờ.
5. Khi quá hạn, pending request được dọn; reply muộn **không được đưa nhầm** cho lần gọi sau.

Một cách ghi nhận reply bất thường:

```java
template.setReplyErrorHandler(error -> {
    System.err.println("RPC reply cannot be matched: " + error);
    // Theo dõi metric, không tạo loop publish/retry trong callback.
});
```

Theo tài liệu Spring AMQP, với `DirectReplyToMessageListenerContainer`, `replyErrorHandler` có thể được gọi cho reply đến muộn hoặc reply thiếu correlation. Lỗi nhận trong handler thường là `ListenerExecutionFailedException` và có thông tin message thất bại để chẩn đoán. **Không kết luận mọi reply bị broker bỏ sẽ xuất hiện trong callback**.

### Fixed reply queue cần listener container riêng

Nếu bắt buộc dùng reply queue thật, có thể cấu hình như ví dụ **một instance**:

```java
package com.example.rpc;

import org.springframework.amqp.core.AcknowledgeMode;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.amqp.rabbit.listener.SimpleMessageListenerContainer;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
public class FixedReplyQueueConfiguration {
    // Mỗi instance độc lập phải có tên reply queue riêng.
    private static final String REPLY_QUEUE =
            "checkout.rpc.reply.instance-a.q";

    @Bean("fixedReplyRabbitTemplate")
    RabbitTemplate fixedReplyRabbitTemplate(
            ConnectionFactory connectionFactory) {
        RabbitTemplate template = new RabbitTemplate(connectionFactory);
        template.setReplyAddress(REPLY_QUEUE);
        template.setReplyTimeout(3_000L);
        return template;
    }

    @Bean
    SimpleMessageListenerContainer fixedReplyListenerContainer(
            ConnectionFactory connectionFactory,
            @Qualifier("fixedReplyRabbitTemplate")
            RabbitTemplate fixedReplyRabbitTemplate) {
        SimpleMessageListenerContainer container =
                new SimpleMessageListenerContainer(connectionFactory);
        container.setQueueNames(REPLY_QUEUE);
        container.setMessageListener(fixedReplyRabbitTemplate);
        container.setAcknowledgeMode(AcknowledgeMode.AUTO);
        return container;
    }
}
```

**Ví dụ giả định reply queue đã được provision** với quyền phù hợp. Đây là **một cấu hình thay thế** cho Direct Reply-To ở mục 5, không phải yêu cầu ứng dụng phải chạy cả hai template. `@Qualifier` bảo đảm listener nhận đúng bean trong trường hợp có nhiều `RabbitTemplate`. Để chạy nhiều instance, phải cấp mỗi instance một reply queue riêng và cấu hình đúng `replyAddress`/listener; không dùng chuỗi `instance-a` giống nhau cho mọi replica. Fixed reply queue còn cần cấu hình quản lý queue/DLX, TTL, retention và quyền triển khai rõ ràng.

Spring AMQP có thể **reject late reply** không còn correlation, và nếu reply queue có DLX, message có thể được đưa tới DLQ để phân tích. Một số lỗi có thể xảy ra trước khi listener callback của ứng dụng chạy, do đó cần kiểm thử end-to-end và theo dõi metrics phía broker.

## 9. Phân biệt RPC timeout với publisher confirm, return và consumer ACK

| Cơ chế | Ai xác nhận? | Trả lời câu hỏi nào? | Không bảo đảm điều gì? |
| --- | --- | --- | --- |
| Publisher confirm | Broker → producer | Broker đã xử lý publish request theo chế độ confirm chưa? | Server đã chạy nghiệp vụ hoặc reply đã đến requester |
| Publisher return + mandatory | Broker → producer | Request có được route vào một queue phù hợp không? | Consumer đã xử lý thành công |
| Consumer ACK | RPC server → broker | Server/container đã xác nhận request delivery? | Client đã nhận reply và biết kết quả |
| Reply matching qua correlation | RPC requester | Reply này thuộc lần RPC nào? | Không ngăn side effect bị thực hiện hai lần |
| Reply timeout | RPC requester | Caller đã chờ quá deadline chưa? | Không cho biết server chắc chắn chưa làm |
| Business request ID + ledger | RPC server/database | Cùng yêu cầu logic đã được xử lý chưa? | Không tự bảo đảm reply delivery và nguồn event không mất |

Nếu muốn phát hiện **request không định tuyến được** thay vì đợi timeout, Spring AMQP hỗ trợ `mandatory=true` cùng publisher returns. Với `RabbitTemplate` dùng synchronous RPC, cấu hình đúng returns và không đăng ký `ReturnsCallback` riêng lên cùng template theo lưu ý tài liệu có thể khiến request unroutable ném `AmqpMessageReturnedException` thay vì chỉ chờ `null`.

Nhưng **publisher confirm ACK không thay thế RPC reply**, và **server consumer ACK không bảo đảm requester đã nhận reply**. Đây là ba lớp trạng thái cần theo dõi riêng.

## 10. Kiểm thử kịch bản timeout, late reply và duplicate

Sử dụng RabbitMQ **lab** và hai ứng dụng Spring Boot logic ở mục 5. Tạo một bean `InventoryReservationService` ghi số lần side effect hoặc dùng database test có unique constraint theo `requestId`.

### Bài 1 — RPC bình thường

Thiết lập `replyTimeout=3 giây`, server xử lý `reserveOnce` trong thời gian ngắn. Gửi `requestId=R1001`; ghi nhận reply, thời gian chờ và trạng thái DB.

### Bài 2 — Server chậm hơn deadline

Trong lab, mô phỏng server xử lý lâu hơn 3 giây (ví dụ ngủ 4 giây trong handler thử nghiệm), sau đó trả kết quả. Client nhận `null`/`UNKNOWN_TIMEOUT` nhưng DB có thể đã commit. Xác minh log có reply muộn hoặc thấy reply bị bỏ; không giả định Direct Reply-To luôn lưu reply để quan sát được.

### Bài 3 — Retry cùng request ID

Sau khi lần đầu timeout, gọi lại `reserveOnce("R1001", "SKU-42")` với **cùng request ID**. Thực hiện cả hai biến thể: server chưa có idempotency và server có ledger + unique constraint. Chỉ biến thể sau được phép bảo đảm side effect không bị áp dụng lặp.

### Bài 4 — Hai request cạnh tranh

Hai caller gửi cùng `requestId` gần như đồng thời. Kiểm chứng unique constraint hoặc locking ngăn việc giữ hàng hai lần. Sau đó thử **cùng ID nhưng SKU khác** và xác nhận server trả CONFLICT theo hợp đồng.

### Bài 5 — Crash sau DB commit, trước reply

Làm server commit trước khi phát reply, rồi cố tình ngắt process lab. Khi request được redeliver/retry, server đọc ledger và trả kết quả đã lưu. Không phát hành một reservation thứ hai.

### Bài 6 — Direct Reply-To so với fixed reply queue

Chạy Direct Reply-To và đo reply muộn; sau đó thử fixed reply queue có DLX dành riêng cho lab. Kiểm tra khả năng nhận diện late reply, DLQ và lưu ý reply queue phải tách theo từng client instance.

### Bài 7 — Sai routing key hoặc queue không tồn tại

Publish request vào một routing key chưa được bind. So sánh kết quả khi `mandatory=false` với trường hợp bật returns đúng cách. Giải thích vì sao timeout không đủ để chẩn đoán lỗi routing.

### Bài 8 — Tải cao và backlog

Gửi nhiều request đồng thời, tăng thời gian xử lý server để tạo queue wait. Đo `RPC latency`, số request timeout, queue depth, số consumer, unacked và tỷ lệ retry; xác định khi nào nên chuyển sang asynchronous job + result polling thay vì tiếp tục tăng timeout.

### Bảng ghi kết quả

| Kịch bản | Caller nhận gì? | Server có thể đã commit? | Điều cần bảo vệ |
| --- | --- | --- | --- |
| Phản hồi đúng hạn | Reply xác định | Có, theo nghiệp vụ | Validate schema và correlation |
| Reply đến sau timeout | `null` hoặc UNKNOWN | **Có thể** | Không suy ra “chưa xử lý”; idempotency |
| Retry cùng ID | Reply mới theo correlation mới | Có thể đã commit từ lần đầu | Trả kết quả đã lưu, không lặp side effect |
| Request redelivery | Caller có thể không biết redelivery | Có thể đã commit | Ledger + unique constraint |
| Request không route được | Timeout hoặc returned exception nếu cấu hình returns | Thường server chưa nhận qua queue đó | Quan sát routing/returns |
| Reply mất do requester disconnect | Timeout/transport failure | Có thể đã commit | Query status, safe retry |

## 11. Khi nào không nên chọn RPC qua RabbitMQ?

RPC qua broker là một **mẫu đồng bộ đặt trên hạ tầng messaging**. Nó có thể thích hợp khi hệ thống đã cần broker và có lý do rõ về contract/routing, nhưng vẫn chịu các hệ quả của synchronous dependency:

- Checkout không thể tiếp tục trước khi Inventory phản hồi hoặc timeout.
- Queue backlog và server outage kéo dài thời gian chờ của các request đang mở.
- Reply đến muộn và retry làm tăng độ phức tạp trạng thái.
- Broker thêm thành phần vận hành, không tự mang lại deadline propagation hoặc distributed cancellation.
- Nếu gọi RPC theo chuỗi nhiều dịch vụ, tổng timeout và khả năng cascading failure tăng lên.

Với tác vụ kéo dài hoặc có side effect quan trọng, một thiết kế thường dễ phục hồi hơn:

```text
POST /reservations
  -> persist command với requestId ổn định
  -> trả 202 Accepted + operationId
  -> worker xử lý bất đồng bộ
  -> GET /operations/{operationId} để tra cứu trạng thái
  -> callback/event khi hoàn tất nếu cần
```

Đây là workflow bất đồng bộ với nguồn trạng thái bền vững: deadline phía người gọi không còn bị nhầm với thời điểm hoàn tất nghiệp vụ. Tuy nhiên vẫn cần retry, idempotency, dead-letter, giới hạn tải và vận hành broker đúng cách.

## 12. Checklist triển khai production

- [ ] Chọn RPC qua RabbitMQ vì có yêu cầu cụ thể; đánh giá REST/gRPC hoặc asynchronous job trước.
- [ ] Dùng `RabbitTemplate.replyTimeout` theo SLA và thống kê queue wait/processing time.
- [ ] Không diễn giải timeout thành “server chắc chắn chưa xử lý”.
- [ ] Phân biệt correlation ID **per attempt** và business request ID **per operation**.
- [ ] Giữ business ID ổn định trong mọi retry; kiểm tra payload fingerprint nếu trùng ID.
- [ ] Server có idempotency ledger, unique constraint và lưu kết quả bền vững.
- [ ] Không dùng delivery tag hoặc correlation ID làm business idempotency key.
- [ ] Thiết kế trạng thái `UNKNOWN/PENDING`, tra cứu kết quả và reconciliation cho thao tác có side effect.
- [ ] Đo late replies, timeouts, duplicate attempts, server processing latency, queue backlog và redelivery.
- [ ] Nếu dùng Direct Reply-To, chấp nhận semantics at-most-once của reply; không tưởng reply được buffer bền vững.
- [ ] Nếu dùng fixed reply queue, cấu hình listener container, tên queue riêng theo requester instance, DLX/retention theo nhu cầu.
- [ ] Xử lý routing failure bằng mandatory returns khi phù hợp; không thay thế bằng tăng reply timeout.
- [ ] Giới hạn retry, dùng backoff/jitter, bulkhead và cảnh báo khi quá SLA.
- [ ] Thử crash sau DB commit, reply loss, redelivery và retry đồng thời trên broker lab.

## Câu hỏi tự kiểm tra

1. `RabbitTemplate.convertSendAndReceive(...)` thường trả về gì khi quá `replyTimeout`?
2. Vì sao client timeout không chứng minh Inventory Service chưa giữ hàng?
3. Sự khác nhau giữa `replyTo`, `correlationId` và `business requestId` là gì?
4. Reply C1 đến sau timeout có nên được gán cho lời gọi C2 không? Spring AMQP xử lý correlation như thế nào?
5. Direct Reply-To có phải một queue durable để lưu reply chờ client reconnect không?
6. Tại sao server cần lưu kết quả của request đã xử lý, thay vì chỉ ghi “đã thấy ID” rồi bỏ qua retry?
7. Khi hai request cùng business ID được gửi đồng thời, vì sao `SELECT` rồi `INSERT` không đủ để chống duplicate?
8. RabbitMQ consumer acknowledgement có bảo đảm requester đã nhận response không?
9. Lỗi routing request có thể bị nhầm với timeout trong điều kiện nào? Cách phát hiện sớm là gì?
10. Khi nào workflow có `operationId` và tra cứu trạng thái phù hợp hơn RPC đồng bộ?

## Tài liệu tham khảo

- [Spring AMQP — Request/Reply Messaging: Reply Timeout, Direct Reply-To, Correlation, Late Replies](https://docs.spring.io/spring-amqp/reference/amqp/request-reply.html)
- [RabbitMQ — Direct Reply-To: at-most-once, volatility and trade-offs](https://www.rabbitmq.com/docs/direct-reply-to)
- [RabbitMQ — Remote Procedure Call tutorial with Java](https://www.rabbitmq.com/tutorials/tutorial-six-java)
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms)
- [RabbitMQ — Reliability Guide](https://www.rabbitmq.com/docs/reliability)
- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx)
- [Spring Boot — AMQP 0-9-1 Integration](https://docs.spring.io/spring-boot/reference/messaging/amqp.html)
