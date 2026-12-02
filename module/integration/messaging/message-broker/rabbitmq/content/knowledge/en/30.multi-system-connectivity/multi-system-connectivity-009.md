# Kiểm soát vòng lặp, băng thông và tồn đọng qua nhiều cụm

## 1. Khi thông điệp đi qua nhiều RabbitMQ clusters

Một doanh nghiệp có ba miền hệ thống: **A** xử lý đơn hàng, **B** phục vụ thanh toán và tồn kho, **C** tổng hợp dữ liệu. Mỗi miền sử dụng RabbitMQ cluster riêng, còn các sự kiện được chuyển qua WAN bằng RabbitMQ Shovel, Federation hoặc một dịch vụ Java/Spring AMQP đóng vai trò bridge.

Ban đầu, hệ thống chỉ chuyển `OrderCreated` từ A sang B. Sau đó một đội bổ sung luồng B → C để phân tích; một đội khác tạo C → A để đồng bộ dữ liệu. Nếu các exchange và routing rules quá rộng, cùng một sự kiện có thể được chuyển:

```text
RabbitMQ A --forward--> RabbitMQ B
     ^                       |
     |                       v
     +----- RabbitMQ C <-----+

Event E-101: A -> B -> C -> A -> B -> ...
```

Trong lúc đó, đường WAN có thể nhận được ít dữ liệu hơn tốc độ publisher tạo sự kiện. Những queue outbound tích lũy message chờ chuyển; khi WAN hồi phục, bridge cố gửi bù quá nhanh, gây nghẽn đích, retry storm hoặc disk/memory alarm. Vậy cần **ba lớp bảo vệ phối hợp**: chống vòng lặp, điều tiết tốc độ và quản lý backlog có giới hạn.

Bài thuộc chương **Kết nối nhiều hệ thống** của module `INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ`. Module hướng đến messaging bất đồng bộ, exchange, queue, binding, routing và Java/Spring AMQP, kết hợp publisher confirms, consumer acknowledgement, retry, dead-letter, quorum queues, giới hạn tải, bảo mật và vận hành cụm.

Sau bài, bạn có thể:

1. Nhận diện vòng lặp do routing/Federation/Shovel, vòng lặp do ứng dụng phát lại, và vòng lặp retry/DLX.
2. Thiết kế **đồ thị tuyến chuyển một chiều**, danh sách đích được phép và cơ chế `eventId`/`originCluster`/`visitedClusters`/`hopCount`.
3. Hiểu giới hạn của cơ chế chống lặp chỉ dựa trên header hoặc hop-count, cũng như sự khác biệt với idempotency.
4. Tính tốc độ backlog tăng, dung lượng phải dự phòng, thời gian xả tồn đọng và điểm mà bridge không thể bắt kịp.
5. Áp dụng bounded prefetch, concurrency, rate limit, backpressure, durable buffering, retry có giới hạn và terminal DLQ.
6. Xây dựng monitoring, cảnh báo, kiểm thử và runbook cho đường truyền A → B → C.

## 2. Đúng mô hình: nhiều cluster độc lập, nhiều ranh giới giao nhận

Một RabbitMQ cluster trải dài qua các khu vực có thể chịu tác động lớn từ RTT, network partition và yêu cầu đa số voting members của quorum queue. Tích hợp nhiều hệ thống thường nên được mô hình hóa thành **các cluster độc lập** với cơ chế chuyển sự kiện tường minh qua ranh giới, thay vì tự động `join_cluster` qua WAN.

```mermaid
flowchart LR
    subgraph A["Cluster A — orders"]
      OA[Order Service] --> EXA{{orders.events.x}}
      EXA --> QA[(orders.export.q)]
    end
    QA --> BA[Bridge A → B]
    BA -->|WAN / TLS| EXB
    subgraph B["Cluster B — fulfillment"]
      EXB{{fulfillment.inbound.x}} --> QB[(fulfillment.inbound.q)]
      QB --> FB[Fulfillment Service]
      FB --> EB{{fulfillment.events.x}}
      EB --> QC[(fulfillment.export.q)]
    end
    QC --> BC[Bridge B → C]
    BC -->|WAN / TLS| EXC
    subgraph C["Cluster C — analytics"]
      EXC{{analytics.inbound.x}} --> QD[(analytics.inbound.q)]
      QD --> AC[Analytics Consumer]
    end
```

Trong mô hình này:

- Mỗi vùng tự sở hữu broker, queues, bindings, vhosts và quyền truy cập.
- **A → B** chuyển các sự kiện đã được chọn, không đưa toàn bộ message ở A sang B.
- B xử lý và **phát một sự kiện nghiệp vụ mới** khi thích hợp, chẳng hạn `InventoryReserved`, thay vì mù quáng phát lại `OrderCreated` vừa nhận.
- **B → C** chỉ chuyển loại sự kiện mà C có trách nhiệm xử lý. Không mặc định có đường C → A.
- Mỗi bridge cần contract về xác nhận message, lỗi mạng, message ID, backlog và chính sách khi đích bị quá tải.

Đồ thị các tuyến hợp lệ nên được quản lý như **kiến trúc dữ liệu**, không chỉ là những rule được tạo độc lập bởi các nhóm. Đồ thị có hướng không có chu trình (*directed acyclic graph — DAG*) thường dễ chứng minh không có message tự quay về nguồn; khi cần tuyến hai chiều, phải có contract và bộ lọc event type riêng.

## 3. Các loại vòng lặp cần phân biệt

| Loại vòng lặp | Kịch bản | Dấu hiệu | Cách kiểm soát |
| --- | --- | --- | --- |
| **Cross-cluster routing loop** | A forward sang B, B forward về A. | Cùng `eventId` xuất hiện lặp tại nhiều export queues. | Đồ thị tuyến được phê duyệt, `visitedClusters` và hop limit. |
| **Federated exchange loop** | Các upstream/downstream bindings làm event đi qua nhiều liên kết rồi quay về. | Link traffic tăng nhưng business event hữu ích không tăng. | Giới hạn hops theo tính năng phiên bản, chọn đúng topology/link policy, kiểm thử thực tế. |
| **Shovel chain loop** | Hai Shovels đọc queue đầu ra của nhau, khiến message liên tục quay lại. | Hàng đợi source/destination đều tăng hoặc message quay vòng. | Một chiều theo loại event, queue export và inbound tách biệt, route filtering. |
| **Application re-emission** | Consumer nhận `OrderCreated`, lại publish `OrderCreated` với logic “sync” không phân biệt mới/cũ. | Consumer side effect lặp, sự kiện tăng theo từng chặng. | Phân biệt original event với event mới, giữ event ID khi forward, idempotent handler. |
| **Retry / DLX cycle** | Main queue → retry → main queue vô hạn hoặc DLQ lại route về main. | `x-death`/retries tăng, backlog không giảm. | Retry budget, terminal DLQ, quarantine và redrive thủ công có kiểm soát. |
| **Fan-out amplification** | Một event được sao chép tới nhiều đường, mỗi đường lại phát nhiều bản. | Số message tăng theo cấp số nhân dù không có vòng tròn thật. | Allowlist destinations, fan-out budget, giới hạn hop và quan sát tuyến. |

Không phải mọi message “trở về A” đều sai. Ví dụ B cần gửi **`InventoryReserved`** trở lại Order Service ở A để hoàn tất một saga. Đó là **một event khác có ý nghĩa nghiệp vụ mới**, không phải chuyển tiếp lại `OrderCreated` không giới hạn. Thiết kế phải phân biệt **forwarding of the same logical event** với **new causally related business event**.

### 3.1. Lưu ý riêng với RabbitMQ Federation

Exchange Federation có các cơ chế theo dõi đường chuyển và tùy chọn giới hạn hops như `max-hops` trong những phiên bản hỗ trợ. Tuy nhiên **không nên coi một giá trị max-hops mặc định là hàng rào an toàn cho mọi mô hình**:

- Chỉ có tác dụng đối với đường đi do cơ chế Federation quản lý theo semantics của phiên bản.
- Một ứng dụng hoặc Shovel có thể **republish** message theo cách không giữ metadata nội bộ mà Federation dùng.
- Hạn chế hops không giải quyết các bản duplicate khác nhau về message ID do ứng dụng tạo.
- Một topology nhiều links có thể vẫn tạo nhiều bản message trong phạm vi hop limit cho phép.

Do đó cần kết hợp topology allowlist, kiểm thử link cụ thể, metric về hop/traffic, và **idempotency phía consumer**, thay vì chỉ bật plugin rồi cho rằng không thể có vòng lặp.

### 3.2. Lưu ý riêng với Shovel

Shovel đọc message từ nguồn và publish đến đích. Nếu một Shovel tại B chọn queue chứa message do Shovel từ A vừa đưa vào, và publish ngược về nơi mà Shovel A lại đọc, một vòng lặp mới được hình thành. Shovel **không tự hiểu business origin của mọi sự kiện**. Vì vậy tên queue/exchange, routing key và tập destinations cần được thiết kế nhất quán.

Tránh một rule kiểu “mọi message vào exchange `events.#` đều forward đến cluster kế tiếp” nếu cả các event do bridge nhập vào cũng đi qua exchange đó. Nên tách **inbound** và **outbound**, áp dụng routing key có mục đích và không đưa bản sao inbound quay lại export queue một cách tự động.

## 4. Thiết kế một routing contract chống lặp

Một contract tốt phải trả lời:

1. Ai được phép tạo event? `eventType` và `schemaVersion` là gì?
2. Event này được phép đi qua những cluster và vhost nào?
3. Mỗi chặng là **forward cùng event** hay **phát event mới**?
4. Có giới hạn `maxHops` và số đích/fan-out không?
5. Nếu phát hiện lặp hoặc event vi phạm tuyến, đặt vào terminal quarantine nào và ai xử lý?
6. Bridge có giữ được `eventId` xuyên retry, hoặc đang tạo lại ID và làm hỏng deduplication?

### 4.1. Bảng tuyến được cấp phép

| `eventType` | Nguồn được phép | Tuyến được phép | Fan-out tối đa | Ghi chú |
| --- | --- | --- | --- | --- |
| `OrderCreated` | A | A → B | 1 | B nhận để xử lý; không forward nguyên event ngược lại A. |
| `InventoryReserved` | B | B → A, B → C | 2 | Đây là event mới, có `causationId` trỏ tới `OrderCreated`. |
| `PaymentCaptured` | B | B → A, B → C | 2 | Hai đích có consumer contract riêng. |
| `AnalyticsSnapshot` | C | Không đi ra khỏi C | 0 | Dữ liệu nội vùng analytics, tránh tự đồng bộ vòng tròn. |

**Fan-out tối đa** trong bảng là chính sách kiến trúc minh họa, không phải tham số RabbitMQ tự được cưỡng chế. Nếu có hai đích A và C cho `InventoryReserved`, một dịch vụ orchestration hoặc hai pipelines tách biệt phải có cách theo dõi delivery tới **từng đích**; ACK vì một đích thành công không có nghĩa cả hai thành công.

### 4.2. Envelope mang metadata kiểm soát tuyến

Ví dụ:

```json
{
  "eventId": "evt-order-001",
  "eventType": "OrderCreated",
  "schemaVersion": 1,
  "aggregateId": "order-1001",
  "originCluster": "A",
  "visitedClusters": ["A", "B"],
  "hopCount": 1,
  "maxHops": 2,
  "causationId": null,
  "traceId": "trace-61a4",
  "payload": {
    "orderId": "order-1001"
  }
}
```

Các trường có ý nghĩa:

- `eventId` định danh **một sự kiện logic**. Giữ nguyên khi retry/forward, không tạo mới cho cùng sự kiện.
- `originCluster` là nơi xuất phát, không phải nơi message vừa được tiêu thụ.
- `visitedClusters` chứa hành trình event đã được chấp nhận; trước khi forward tới đích phải kiểm tra đích **chưa xuất hiện**.
- `hopCount` là số lần chuyển tiếp đã qua; không vượt quá `maxHops` do chính sách của hệ thống quy định.
- `causationId` liên kết một **event mới** với event dẫn tới nó, không dùng để “đổi tên” same-event forwarding.
- `traceId` giúp quan sát, không được coi là khóa chống trùng tuyệt đối.

Những trường này là **application-level metadata**, không phải cấu hình RabbitMQ tự sinh cho mọi Shovel/Federation. Nếu plugin, converter hoặc bridge không bảo toàn chúng, guard sẽ không hoạt động. Cần kiểm chứng quá trình chuyển đổi body/headers ở từng hop. Nếu metadata có thể bị sửa bởi nguồn không tin cậy, phải xác thực nguồn, không cấp quyền publish rộng, áp dụng schema validation và không dùng header tự khai làm cơ sở duy nhất để cho phép routing nhạy cảm.

## 5. Java 17: một route guard không phụ thuộc broker

Một bridge Java/Spring AMQP nên kiểm tra tuyến **trước khi publish sang cluster tiếp theo**. Ví dụ sau mô tả logic thuần Java, có thể unit test mà không cần RabbitMQ. Nó phân biệt **tuyến được phép** với **hành trình đã đi qua** và **hop budget**.

Tạo `src/main/java/example/bridge/RouteGuard.java`:

```java
package example.bridge;

import java.util.ArrayList;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Set;

public final class RouteGuard {
    private RouteGuard() {}

    // Chính sách server-side, không nhận danh sách đích từ message.
    private static final Map<String, Map<String, Set<String>>> ROUTES = Map.of(
        "OrderCreated", Map.of("A", Set.of("B")),
        "InventoryReserved", Map.of("B", Set.of("A", "C")),
        "PaymentCaptured", Map.of("B", Set.of("A", "C"))
    );

    // Giới hạn cứng của deployment, không tin tưởng maxHops do caller gửi.
    private static final int HARD_MAX_HOPS = 2;

    public record Envelope(
            String eventId,
            String eventType,
            String originCluster,
            List<String> visitedClusters,
            int maxHops) {

        public Envelope {
            if (eventId == null || eventId.isBlank()
                    || eventType == null || eventType.isBlank()
                    || originCluster == null || originCluster.isBlank()) {
                throw new IllegalArgumentException("missing event metadata");
            }
            Objects.requireNonNull(visitedClusters, "visitedClusters");
            visitedClusters = List.copyOf(visitedClusters);
            if (visitedClusters.isEmpty()
                    || !visitedClusters.get(0).equals(originCluster)
                    || new HashSet<>(visitedClusters).size()
                            != visitedClusters.size()) {
                throw new IllegalArgumentException("invalid event path");
            }
            if (maxHops < 1 || maxHops > HARD_MAX_HOPS) {
                throw new IllegalArgumentException("invalid hop budget");
            }
            if (visitedClusters.size() - 1 > maxHops) {
                throw new IllegalArgumentException("hop budget exceeded");
            }
        }
    }

    public static Envelope forward(
            Envelope event, String currentCluster, String destination) {
        Objects.requireNonNull(event, "event");
        Objects.requireNonNull(currentCluster, "currentCluster");
        Objects.requireNonNull(destination, "destination");

        List<String> path = event.visitedClusters();
        if (!path.get(path.size() - 1).equals(currentCluster)) {
            throw new IllegalArgumentException("wrong current cluster");
        }

        Set<String> allowed = ROUTES.getOrDefault(
                event.eventType(), Map.of()
        ).getOrDefault(currentCluster, Set.of());
        if (!allowed.contains(destination)) {
            throw new IllegalArgumentException("destination not allowed");
        }

        if (path.contains(destination)) {
            throw new IllegalArgumentException("routing cycle detected");
        }

        if (path.size() - 1 >= event.maxHops()) {
            throw new IllegalArgumentException("hop limit reached");
        }

        List<String> nextPath = new ArrayList<>(path);
        nextPath.add(destination);
        return new Envelope(
                event.eventId(), event.eventType(),
                event.originCluster(), nextPath, event.maxHops()
        );
    }
}
```

Ví dụ dùng:

```java
import example.bridge.RouteGuard;
import java.util.List;

RouteGuard.Envelope order = new RouteGuard.Envelope(
        "evt-101", "OrderCreated", "A", List.of("A"), 2);

RouteGuard.Envelope inB = RouteGuard.forward(order, "A", "B");
// inB.visitedClusters() == ["A", "B"]; eventId vẫn là "evt-101".

// Nếu muốn B tiếp tục forward OrderCreated về A,
// chính sách ROUTES không cho phép và phép thử bị từ chối.
// RouteGuard.forward(inB, "B", "A"); // IllegalArgumentException
```

**Giới hạn của ví dụ:** Đây là một route guard cho application bridge, **không tự động bảo vệ Shovel hoặc Federation**. Để áp dụng với Shovel/Federation thuần, cần thiết kế topology/policies có hướng, giới hạn hops và kiểm thử metadata thực tế của plugin; không thể cắm class Java này vào broker rồi coi mọi link được bảo vệ.

Trong production cần bổ sung:

- Validation schema/độ lớn message, trường path tối đa, danh sách cluster IDs hợp lệ và provenance/authentication của event.
- Metrics cho từng lý do từ chối: `route_not_allowed`, `cycle_detected`, `hop_limit`, `invalid_metadata`.
- Terminal quarantine/DLQ với thông tin truy vết, **không** tự requeue vô hạn một event vi phạm tuyến.
- Một allowlist cho **event types và destination vhost/exchange**, không chỉ cluster name.
- Nếu một event được fan-out sang hai đích, tạo **hai bản envelope riêng cho từng đường**, cùng logical `eventId` nhưng path riêng.
- Cập nhật routing policy theo quy trình kiểm thử và phê duyệt, không lấy `destination` do message tự yêu cầu làm quyền được cấp.

### 5.1. Unit test guard

Tạo `src/test/java/example/bridge/RouteGuardTest.java` với JUnit Jupiter:

```java
package example.bridge;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import java.util.List;
import org.junit.jupiter.api.Test;

class RouteGuardTest {
    @Test
    void forwardsAllowedRouteWithoutChangingEventId() {
        var event = new RouteGuard.Envelope(
                "evt-101", "OrderCreated", "A", List.of("A"), 2);

        var forwarded = RouteGuard.forward(event, "A", "B");
        assertEquals("evt-101", forwarded.eventId());
        assertEquals(List.of("A", "B"), forwarded.visitedClusters());
    }

    @Test
    void rejectsUnapprovedReturnRoute() {
        var event = new RouteGuard.Envelope(
                "evt-101", "OrderCreated",
                "A", List.of("A", "B"), 2);
        assertThrows(IllegalArgumentException.class,
                () -> RouteGuard.forward(event, "B", "A"));
    }

    @Test
    void rejectsMalformedPathWithRepeatedCluster() {
        assertThrows(IllegalArgumentException.class,
                () -> new RouteGuard.Envelope(
                        "evt-101", "OrderCreated", "A",
                        List.of("A", "B", "A"), 2));
    }
}
```

Unit test này chỉ xác minh logic routing, không xác minh AMQP, publish confirm hoặc đúng broker exchange/binding. Cần integration test riêng để chứng minh message đi qua **đúng cluster, vhost và queue** và metadata được giữ sau serialization.

## 6. Idempotency không giống loop prevention

Hai lớp bảo vệ giải quyết hai vấn đề khác nhau:

| Lớp | Câu hỏi | Công cụ |
| --- | --- | --- |
| **Loop prevention** | Event có đang bị chuyển về nơi đã đi qua hoặc ra ngoài tuyến cho phép? | Routing DAG, allowlist, visited path, max hops, no-export inbound queue. |
| **Deduplication/idempotency** | Nếu cùng event đến consumer nhiều lần, nghiệp vụ có được thực thi một lần về mặt side effect? | `eventId` + unique constraint/processed-event store/transaction. |

Ví dụ A → B thành công nhưng bridge crash trước khi ACK message nguồn. Sau restart, bridge có thể gửi lại event đến B dù **không có routing loop**. Consumer B vẫn phải idempotent. Ngược lại, consumer B có thể loại duplicate side effect trong DB nhưng một cấu hình bridge sai vẫn làm hàng nghìn message trùng chạy vòng và tiêu hao băng thông/bộ nhớ.

**Mẫu transaction tại consumer B:**

```text
BEGIN DATABASE TRANSACTION
  INSERT processed_event(consumer, event_id) VALUES ('inventory', 'evt-101')
    với unique constraint (consumer, event_id)
  Nếu insert mới thành công:
      áp dụng cập nhật tồn kho hoặc trạng thái đơn
  Nếu khóa đã tồn tại:
      bỏ qua side effect đã thực hiện
COMMIT
ACK message
```

Đây là pseudocode. Cơ sở dữ liệu và business side effect phải có transaction boundary phù hợp. **ACK sau commit** giảm nguy cơ mất kết quả; **unique constraint** xử lý redelivery sau ACK bị mất. Không chỉ giữ các event IDs trong RAM nếu cần đảm bảo chống trùng sau restart.

### Khi nào `eventId` phải đổi?

- **Forward cùng event:** giữ nguyên `eventId`, chỉ thêm metadata hop/path.
- **Retry cùng delivery:** giữ nguyên `eventId` và logical request ID.
- **Phát một event nghiệp vụ mới:** tạo `eventId` mới, dùng `causationId` trỏ tới event gây ra nó.
- **Redrive từ DLQ:** giữ logical ID nếu đang xử lý lại **cùng event**; ghi `redriveAttempt`/audit riêng thay vì biến nó thành event mới một cách âm thầm.

Phân biệt này ngăn cả false duplicate lẫn việc ứng dụng “lách” được deduplication bằng cách sinh ID mới cho cùng một message chỉ vì nó đi qua WAN.

## 7. Băng thông và tồn đọng: phải tính bằng tốc độ ròng

**Backlog** là số message đã có tại nguồn/bridge nhưng chưa được giao và xác nhận theo điều kiện hoàn tất. Để dự báo, dùng các đại lượng:

- `λ` (*lambda*): tốc độ xuất hiện message mới cần forward, đơn vị event/giây.
- `μ` (*mu*): tốc độ forwarding **thành công** sang đích, đơn vị event/giây.
- `Q(t)`: backlog sau thời gian `t`.
- `S`: kích thước payload trung bình; phải cộng thêm overhead để dự báo dung lượng đĩa.
- `D`: thời gian outage hoặc suy giảm đường truyền.

Trong một mô hình gần đúng theo trung bình:

```text
Khi μ < λ:  Q(t + Δt) ≈ Q(t) + (λ - μ) × Δt
Khi μ = 0:  Q(t + D)  ≈ Q(t) + λ × D
Khi μ > λ:  tốc độ giảm backlog ≈ μ - λ
Thời gian xả backlog ≈ Q / (μ - λ)  (khi μ > λ)
```

Các công thức giả định tốc độ tương đối ổn định trong khoảng tính, không có message bị TTL/drop, không có fan-out và đích xử lý đủ nhanh. Trong sản xuất, phải theo dõi burst, retries, message size distribution, replication, disk I/O và sự biến động của `μ`.

### 7.1. Ví dụ WAN gián đoạn ba giờ

Giả sử:

- Event nguồn: `750 event/giây`.
- WAN không forward được trong `3 giờ`.
- Payload trung bình: `1,5 KB` theo đơn vị KB thập phân.
- Sau khi phục hồi, bridge xử lý tối đa `1.200 event/giây` **thành công**.
- Nguồn vẫn tạo `750 event/giây` trong lúc xả backlog.

```text
Backlog do outage = 750 × 3 × 3.600
                   = 8.100.000 event

Dung lượng payload thô = 8.100.000 × 1,5 KB
                        = 12.150.000 KB ≈ 12,15 GB

Tốc độ xả ròng = 1.200 - 750 = 450 event/giây
Thời gian xả backlog ≈ 8.100.000 / 450
                      = 18.000 giây = 5 giờ
```

Tức là **WAN chỉ đứt 3 giờ nhưng dữ liệu có thể trễ thêm 5 giờ** cho đến khi backlog cũ được xả hết, dù bridge đã kết nối lại. Một dashboard chỉ báo “bridge connected” không phản ánh sự chậm trễ đó.

Nếu bridge chỉ forward được `700 event/giây` trong khi nguồn vẫn tạo `750`, backlog tăng **50 event/giây** ngay cả sau khi WAN phục hồi. Tăng timeout sẽ không giải quyết được toán học của tình trạng **μ < λ**.

### 7.2. Cần cộng overhead và replication

`12,15 GB` chỉ là tổng **payload thô**. Dung lượng broker cần còn gồm:

1. Message metadata và định dạng lưu trữ của RabbitMQ.
2. Overhead log/segment/index, phụ thuộc queue type và phiên bản.
3. Số replicas thực sự của quorum queue hoặc stream.
4. Temporary in-flight messages, staging files và hệ thống file.
5. Dung lượng dự phòng để tránh disk alarm và hỗ trợ recovery/rebalance.
6. Dữ liệu DLQ/quarantine, duplicate và backlog của **mỗi nhánh fan-out**.

Không lấy `payload GB × 3` như một công thức cố định cho mọi quorum queue; replication, compression/overhead và cách RabbitMQ lưu dữ liệu có khác biệt theo cấu hình. Hãy thử tải bằng message size distribution thật và đo disk usage trong lab.

### 7.3. Fan-out và vòng lặp làm khối lượng tăng ra sao?

Nếu một event được nhân ra `f` đích mỗi hop, trường hợp không hạn chế có thể tăng số bản sao theo cấp số nhân:

```text
Số bản theo từng tầng (giả định): 1, f, f², f³, ...
Tổng qua H hops: 1 + f + f² + ... + f^H
```

Ví dụ fan-out = 3 và cho đi 4 hops thì tổng bản theo mô hình tối đa là `1 + 3 + 9 + 27 + 81 = 121` cho **một** event nguồn. Đây là một mô hình minh họa, không phải số bản RabbitMQ tự sinh; các tuyến thực có thể chặn/lọc nhưng cũng có thể nhân thêm do retry.

Đặt **hop limit nhưng không kiểm soát fan-out** vẫn có thể tạo nhiều message. Đặt fan-out limit nhưng để cùng event quay về nguồn vẫn có thể tạo loop theo thời gian. Cả hai phải được kiểm soát cùng nhau.

## 8. Điều tiết tốc độ, prefetch và số message đang xử lý

Một bridge có thể gây nghẽn cả hai bên nếu nó cố fetch hàng chục nghìn message, tạo nhiều publishes chưa được xác nhận rồi retry ồ ạt. Các nút điều khiển thường là:

| Thành phần | Điều khiển | Vai trò |
| --- | --- | --- |
| Consumer ở nguồn | `basic.qos`/Spring listener prefetch. | Giới hạn số delivery unacked đang in-flight theo phạm vi được broker/client hỗ trợ. |
| Bridge worker | Số luồng/connections/channels, bounded queue. | Giới hạn concurrency và lượng RAM dùng trong bridge. |
| Publisher sang đích | Max in-flight confirms, channel lifecycle. | Tránh gửi nhanh hơn khả năng đích xác nhận và broker lưu trữ. |
| Rate limiter | Token bucket hoặc throttling theo số event/giây và byte/giây. | Giới hạn tổng áp lực lên đường WAN và broker đích. |
| Retry controller | Backoff, jitter, circuit breaker và retry budget. | Không tạo retry storm khi đích đang lỗi. |
| Broker source/destination | Flow control, memory/disk alarms, queue limits. | Bảo vệ tài nguyên broker; **không** thay thiết kế capacity. |
| Consumer đích | Prefetch, concurrency, DB connection pool. | Bảo đảm tốc độ xử lý `μ` là **thực tế**, không chỉ publish tới broker. |

### 8.1. Bounded in-flight budget

Ví dụ đặt mục tiêu cho bridge A → B:

```text
bridge_worker_count = 4
prefetch_per_worker = 50
max_unacked_source_deliveries ≈ 4 × 50 = 200

max_outstanding_destination_confirms = 200
destination_publish_rate_limit = 1.000 event/s
destination_bytes_rate_limit = 5 MB/s
retry_backoff = 1s -> 2s -> 4s -> ... có jitter và trần
```

Đây là **mức minh họa để thử nghiệm**, không phải default RabbitMQ. Trong ứng dụng thật, phải kiểm tra phạm vi áp dụng của prefetch theo consumer/channel, việc sử dụng nhiều channels và giới hạn tổng toàn bộ replicas.

Một rule thực hành: **unacked delivery từ nguồn phải được tính là công việc đang chờ bàn giao**. Nếu worker đã lấy delivery nhưng chưa xác nhận được đích, nó chiếm một phần in-flight budget. Lấy tiếp không giới hạn chỉ chuyển backlog từ queue sang RAM/connection state của bridge, khiến failover phức tạp hơn.

### 8.2. Rate limit theo message và theo byte

Chỉ giới hạn `1.000 message/giây` có thể không đủ khi message size thay đổi từ vài trăm byte tới nhiều megabyte. Vì vậy nên có **cả hai giới hạn**:

```text
if tokens_messages < 1 or tokens_bytes < serialized_size:
    delay new delivery/publish until tokens replenished
else:
    consume 1 message token + serialized_size byte tokens
    publish using bounded in-flight confirmation budget
```

Thuật toán token bucket trên là pseudocode. Nếu bridge có nhiều replicas, limiter chỉ nằm trong một JVM có thể **không giới hạn tổng** traffic. Phải dùng rate budgets chia theo replicas, coordination phù hợp hoặc các policy hạ tầng đảm bảo tổng rate trong giới hạn đã thỏa thuận.

Không dùng `Thread.sleep` cố định trong tất cả consumer threads để điều tiết WAN; nó làm các thread bị khóa không cần thiết và khó phản ứng khi độ trễ thay đổi. Nên dùng rate limiter/backpressure có thể đo được và deadline hữu hạn.

### 8.3. Cạnh tranh công bằng giữa nhiều luồng

Nếu cùng bridge chuyển event từ các tenant/priority classes, một tenant có backlog rất lớn có thể chiếm hết bandwidth. Cân nhắc:

- Queue/tuyến riêng cho lớp ưu tiên có SLO khác nhau.
- Weighted fair sharing hoặc rate budget trên mỗi tenant/routing key.
- Bảo đảm event quan trọng (ví dụ hủy đơn) không phải chờ sau backlog analytics không quan trọng.
- Không chỉ thay queue priority mà quên tác động của nhiều consumers, retries và tính công bằng khi broker phát delivery.

Giới hạn băng thông phải phản ánh **năng lực DB/consumer đích**, vì broker B có thể nhận event rất nhanh trong khi Inventory Service cập nhật dữ liệu rất chậm. Nếu chỉ đo tốc độ publish vào exchange B, backlog đã chuyển nơi chứ chưa được giải quyết.

## 9. Queue limits, TTL và độ bền của backlog

Khi WAN đứt, message có thể phải nằm trong outbound queue hàng giờ. Điều đó đòi hỏi một chiến lược lưu trữ rõ ràng, không chỉ bật queue `durable` rồi quên nó.

### 9.1. Chọn queue và độ bền theo rủi ro

| Trường hợp | Hướng thiết kế | Điều cần kiểm chứng |
| --- | --- | --- |
| Event nghiệp vụ không được mất trong giả định hạ tầng cho phép | Durable topology, persistent publish, confirms, buffer có replication phù hợp. | Confirm/ACK đúng ranh giới, quyền truy cập, replica availability, storage. |
| Event analytics có thể hết hạn | TTL/retention policy và quy trình bỏ dữ liệu có kiểm soát. | Data loss được chủ nghiệp vụ chấp thuận, không vô tình dùng trên event quan trọng. |
| Outbound queue tăng quá dung lượng | Bounded backlog + cảnh báo + policy rejection/backpressure. | Publisher nguồn nhận lỗi đúng và có nơi giữ event (outbox/degraded mode). |
| Message poison/schema mismatch | Terminal DLQ/quarantine có chính sách lưu/xem xét rõ. | Không lập vòng retry/requeue vô hạn. |
| Đường chuyển qua Shovel | Chọn ack-mode/confirm theo tài liệu phiên bản và yêu cầu durability. | Destination nhận và được confirm trước ACK nguồn theo mode tương ứng. |
| Bridge ứng dụng | Durable outbox/queue và consumer manual ACK sau delivery condition. | Crash windows, duplicate và không ACK sớm. |

Quorum queue giúp chống lỗi node theo cơ chế majority nhưng không thay thế capacity planning. Khi backlog kéo dài trên nhiều replicas, **storage replication có thể nhân chi phí đĩa và I/O**. Hãy tính node disk free, tốc độ ghi/đọc, leader/follower health và tác động disk alarms.

### 9.2. Ví dụ giới hạn queue bằng broker policy

Một policy minh họa cho vhost thử nghiệm `orders`:

```bash
# Thực hiện trên broker test; phải tính capacity và chọn version phù hợp.
rabbitmqctl set_policy -p orders --apply-to queues --priority 10 \
  bridge-outbound '^orders\.export\.q$' \
  '{"max-length":1000000,"overflow":"reject-publish"}'
```

Ý nghĩa dự kiến: khi queue đạt ngưỡng số message, broker **cố từ chối publish vượt giới hạn** theo chế độ `reject-publish` phù hợp với queue type/version. Nếu producer dùng publisher confirms, phải kiểm tra kết quả NACK/error thực tế và xử lý nó; không được ACK business transaction upstream chỉ vì `convertAndSend` không ném exception ngay. Trường hợp nhiều publishes đồng thời, các giới hạn có thể có độ lệch nhỏ so với ngưỡng lý thuyết; không dùng `max-length` như kiểm toán chính xác tuyệt đối số message.

**Cảnh báo:** Với ví dụ 8,1 triệu event ở mục 7, ngưỡng **1 triệu** này quá thấp để chứa hết outage 3 giờ. Lúc đó phải:

1. **Tăng capacity hợp lý** nếu cơ sở hạ tầng và SLA cho phép; hoặc
2. **Giảm/tạm dừng upstream ingest** và dùng durable outbox/lưu trữ khác; hoặc
3. Chấp nhận bỏ dữ liệu **chỉ khi chủ nghiệp vụ đã cho phép và có thông báo/truy vết**.

Không được chọn `drop-head` một cách vô thức khi cần giữ mọi event: các message cũ có thể bị loại khỏi backlog. Không dùng TTL quá ngắn khiến sự kiện hết hạn **trước khi bridge kịp xả tồn**.

Nếu policy xung đột với `x-arguments` do client khai báo, cần kiểm tra **quy tắc ưu tiên user policy/operator policy và queue type** của phiên bản RabbitMQ. Không cố redeclare queue đang tồn tại với arguments khác rồi nghĩ RabbitMQ sẽ cập nhật âm thầm; có thể gặp `PRECONDITION_FAILED`.

### 9.3. TTL phải tính cả thời gian outage lẫn catch-up

Giả sử WAN đứt 3 giờ và xả backlog mất 5 giờ. Event được enqueue ngay khi outage bắt đầu có thể phải ở nguồn **tới 8 giờ** mới được xử lý, chưa tính downtime đích, retry, bảo trì hoặc hàng đợi tiếp theo.

Một TTL 4 giờ đặt trên queue outbound sẽ khiến một số event hết hạn trước khi đến đích. Nếu không có dead-letter/retention thích hợp, chúng có thể bị mất theo semantics expiration. Với event quan trọng, cách thiết kế phải là **dự toán tuổi tối đa cho phép, capacity và phương án lưu giữ**, không phải chỉ tăng TTL lên một con số lớn tùy tiện.

Một số message có deadline nghiệp vụ thực sự: event “cập nhật giá hiển thị” cũ có thể không còn giá trị và được phép bỏ; nhưng event “đã ghi nhận thanh toán” cần xử lý hoặc đối soát, không thể áp cùng policy TTL.

### 9.4. DLQ cũng là một queue có giới hạn

DLQ chứa sự kiện lỗi có thể tiếp tục tăng trong khi network/schema vẫn hỏng. Nó cần:

- Dung lượng, replication và quyền truy cập phù hợp.
- TTL/retention đúng tính nhạy cảm và nhu cầu đối soát.
- Alert khi xuất hiện event lỗi mới hoặc oldest age vượt ngưỡng.
- Quy trình redrive theo batch, giảm tốc độ, giữ logical `eventId`.
- Kiểm soát không để DLQ tự động đẩy ngược vào main queue vô hạn.

Dead-lettering không mặc nhiên bền vững trong **mọi** cấu hình queue/phiên bản khi đích DLX/DLQ không sẵn sàng; cần kiểm tra semantics và các tùy chọn dead-letter reliability được hỗ trợ với queue type đang dùng.

## 10. Retry cần phân loại lỗi và có điểm dừng

Một bridge gặp lỗi có thể do **transient WAN outage**, broker B quá tải, permission sai, routing key sai hoặc payload không parse được. Chỉ retry tất cả lỗi theo một công thức sẽ tạo vòng lặp tốn tài nguyên và không giúp phục hồi.

| Nhóm lỗi | Ví dụ | Xử lý được đề xuất |
| --- | --- | --- |
| **Transient network** | TCP timeout, DNS tạm lỗi, TLS connection ngắt ngoài ý muốn. | Reconnect/backoff có jitter, tạm dừng forward, giữ durable source backlog. |
| **Destination overload** | Resource alarms, confirm chậm, destination consumer lag tăng. | Giảm publish rate/concurrency, circuit breaker, đợi hệ thống phục hồi. |
| **Permission/configuration** | Sai user/vhost, thiếu `write`, exchange đích chưa provision. | Cảnh báo cấu hình, dừng tuyến lỗi; không retry nóng vô hạn. |
| **Unroutable** | Exchange tồn tại nhưng không có queue binding thích hợp. | Kiểm tra mandatory returns/alternate exchange, không đánh dấu đã giao thành công nếu contract yêu cầu queue đích. |
| **Poison/schema** | Payload sai version, invalid event metadata, loop detected. | Terminal quarantine/DLQ, ghi lý do; không requeue vô hạn. |
| **Unknown outcome** | Broker B có thể đã nhận, nhưng confirm thất lạc. | Retry **cùng logical event ID**, đích idempotent. |

### 10.1. Backoff có jitter và budget

```text
attempt 1: thử gửi khi worker còn healthy
attempt 2: chờ khoảng 1 giây + jitter
attempt 3: chờ khoảng 2 giây + jitter
attempt 4: chờ khoảng 4 giây + jitter
...
max backoff: ví dụ 60 giây, giới hạn theo error policy

Nếu đích lỗi kéo dài:
  mở circuit/giảm concurrency
  dừng đọc thêm source queue hoặc chuyển qua cơ chế delay bền vững
  giữ message ở nguồn/bridge durable store đúng chính sách
  alert operator với nguyên nhân, backlog và deadline
```

Thời gian/attempt chỉ là gợi ý để thử nghiệm, không phải mặc định của RabbitMQ. Phải có **retry budget** theo business deadline và giới hạn tài nguyên, cùng logic phân biệt lỗi cấu hình không thể tự phục hồi với lỗi mạng có khả năng hồi phục.

### 10.2. Tránh requeue nóng

Một consumer dùng `basicNack(deliveryTag, false, true)` ngay mỗi khi đích offline có thể khiến cùng message được giao lại liên tục. Khi nhiều workers cùng retry nóng, CPU và mạng nội bộ bị tiêu hao nhưng **không thêm message nào được giao thành công**.

Các giải pháp hợp lý tùy kiến trúc:

- Tạm dừng/cắt giảm consumer khi circuit open, để message vẫn **ready** trên source queue.
- Sử dụng delayed retry với policy và dead-letter topology được thiết kế đúng, có attempt count/giới hạn rõ.
- Nếu đã lấy message nhưng giữ unacked quá lâu, đánh giá timeouts, connection lifecycle, prefetch và khả năng broker redeliver khi connection mất.
- Với lỗi poison, **reject không requeue** sang terminal DLQ/quarantine thay vì cho nó quay lại main queue.

Không nhầm **số lần xử lý Spring Retry trong một delivery** với broker redelivery hoặc số lần dead-letter trong `x-death`. Cần theo dõi attempt budget xuyên các tầng.

### 10.3. Shovel acknowledgement mode và cửa sổ lỗi

Ở các phiên bản RabbitMQ hỗ trợ các chế độ Shovel ACK, lựa chọn như `on-confirm` có thể được dùng để Shovel đợi đích xác nhận publish trước khi ACK nguồn. Phải đối chiếu **cấu hình/plugin version thực tế**, vì chế độ khác có semantics an toàn khác nhau.

Ngay cả với xác nhận đích trước ACK nguồn:

```mermaid
sequenceDiagram
    participant Q as Source queue A
    participant S as Shovel/Bridge
    participant B as Destination broker B
    Q->>S: E-101 delivery
    S->>B: Publish E-101
    B-->>S: Confirm accepted
    Note over S: Crash trước khi ACK source
    S-xQ: ACK không tới
    Q->>S: Redelivery E-101
    S->>B: Publish lại E-101
    Note over B: Consumer phải deduplicate
```

Hai broker **không có một AMQP transaction nguyên tử chung**. Vì thế mô hình thực tế thường là at-least-once cùng idempotency, không phải exactly-once end-to-end.

## 11. Bridge nhiều đích: không ACK theo một đích rồi quên đích khác

Giả sử `PaymentCaptured` phải đến **A** để hoàn tất đơn hàng và **C** để báo cáo. Hai đích là hai yêu cầu delivery khác nhau.

Một anti-pattern:

```text
1. Đọc PaymentCaptured từ queue export của B.
2. Publish tới A; nhận confirm thành công.
3. ACK message nguồn ở B.
4. Publish tới C; gặp WAN timeout và process crash.

Hệ quả: message đã bị ACK ở B dù chưa đến C.
```

Nếu business contract yêu cầu **cả A và C đều phải nhận**, ACK ở bước 3 là quá sớm. Có thể dùng một trong các thiết kế:

| Phương án | Cách làm | Ưu điểm và giới hạn |
| --- | --- | --- |
| **Mỗi đích một export queue** | Routing tạo bản riêng cho bridge B→A và B→C; mỗi queue có ACK độc lập. | Dễ quan sát backlog từng đích; cần bảo đảm routing/bindings và storage capacity. |
| **Per-destination outbox ledger** | Trong một giao dịch cục bộ, ghi `(eventId, destination, status)` cho từng đích; workers xử lý độc lập. | Dễ retry/khôi phục; thêm DB/outbox vận hành và idempotency. |
| **Đợi cả hai destinations** | Worker giữ message cho đến khi cả hai publishes đạt điều kiện giao nhận rồi mới ACK nguồn. | Đơn giản về mặt logic nhưng một đích lỗi có thể giữ toàn bộ message/in-flight; có thể phát lại đích đã thành công. |

Nếu chọn outbox ledger, điều kiện để ACK queue đầu vào có thể là **mọi nghĩa vụ delivery đã được ghi bền vững trong local DB**, thay vì đợi WAN đến hai nơi ngay trong listener. Từ đó mỗi worker giao A/B/C theo rate budget riêng. Tuy nhiên phải có transaction boundary phù hợp giữa việc nhận message và ghi ledger, và idempotency khi redelivery do ACK bị mất.

### Minh họa ledger per-destination

```text
bridge_delivery_ledger
----------------------------------------------------
event_id  | destination | status    | attempt_count
----------------------------------------------------
evt-701   | A           | DELIVERED | 1
evt-701   | C           | PENDING   | 4
evt-702   | A           | PENDING   | 0
evt-702   | C           | PENDING   | 0

Unique key = (event_id, destination)
```

**Không tính `evt-701` đã hoàn tất cả tuyến vì bản ghi A là `DELIVERED`.** Monitoring phải cho thấy C còn pending. Nếu C gửi được nhưng confirm bị mất, retry giữ cùng `eventId` và destination, đích deduplicate.

## 12. Chống loop không được tạo lỗ hổng bảo mật

Metadata như `originCluster`, `visitedClusters`, `hopCount` và `routeVersion` rất hữu ích cho kiểm tra tuyến, nhưng nó do một thành phần gửi/forward tạo ra. Nếu một publisher không tin cậy được tự ghi `visitedClusters=[]` hoặc `originCluster="A"`, một guard chỉ tin header có thể bị qua mặt.

Thiết kế nên dùng nhiều lớp:

1. **Authentication và authorization:** bridge nguồn chỉ đọc queue được cấp, bridge đích chỉ ghi exchange được cấp, không dùng user quản trị chung.
2. **Đồ thị tuyến cấu hình phía server:** allowlist được quản lý trong deployment/code và có version/audit, không lấy tập destinations từ payload.
3. **Kiểm tra provenance:** phân biệt danh tính kết nối đã xác thực với thông tin origin do payload tự khai. Nếu cross-organization, cân nhắc chữ ký message và quy trình verify phù hợp.
4. **Schema validation:** giới hạn kích thước envelope, độ dài visited list, route names hợp lệ và các header quan trọng; reject/quarantine event sai.
5. **Transport security:** TLS giữa bridge và broker, hostname verification, bảo vệ secret ở cả hai cluster.
6. **Vhost và topology ownership:** cluster A và B độc lập có thể có tên exchange giống nhau nhưng vẫn phải kiểm tra đúng vhost, binding và permissions.
7. **Bảo vệ dữ liệu:** chỉ forward trường dữ liệu thực sự cần thiết; tránh chuyển PII/secret sang vùng không được phép.

Không chia sẻ Erlang cookie giữa các cluster độc lập chỉ để forward events. Shovel/application bridge hoạt động như **AMQP client** theo auth/permissions của từng broker; Erlang cookie dùng cho node distribution/CLI theo mục đích khác.

### Một sự kiện có thể được forward hay không?

```mermaid
flowchart TD
    M[Nhận message tại bridge] --> V{Schema / identity hợp lệ?}
    V -->|Không| Q[Quarantine: invalid metadata]
    V -->|Có| R{eventType + current → target được allowlist?}
    R -->|Không| Q2[Quarantine: route not allowed]
    R -->|Có| H{target đã trong visitedClusters?}
    H -->|Có| Q3[Quarantine: loop detected]
    H -->|Không| L{hopCount đã đạt maxHops?}
    L -->|Có| Q4[Quarantine: hop budget]
    L -->|Không| P[Append path và publish tới đích]
    P --> C{Confirm + routing contract đạt?}
    C -->|Chưa / lỗi transient| RET[Bounded retry/backoff hoặc pause]
    C -->|Có| ACK[ACK nguồn theo delivery contract]
```

Trong sơ đồ, **quarantine** cần là một bước bền vững được xác nhận theo chính sách trước khi ACK hoặc reject delivery gốc; nếu publish quarantine thất bại rồi ACK nguồn thì vẫn có thể làm mất event. Đừng thiết kế quarantine bằng một in-memory list dễ mất khi process crash.

## 13. Monitoring: phát hiện loop, nghẽn và tồn đọng trước khi báo động hệ thống

Từ một góc nhìn duy nhất có thể bỏ sót vấn đề. Cần ba nhóm metrics:

### 13.1. Dòng vào, dòng ra và tỷ lệ nhân bản

| Metric | Ý nghĩa | Dấu hiệu đáng ngờ |
| --- | --- | --- |
| `bridge_ingress_events_total` | Số deliveries bridge nhận được (có thể gồm redelivery). | Đột ngột tăng mà event mới từ producer không tăng. |
| `bridge_egress_publishes_total` | Tổng lượt publish sang destinations. | Tỷ lệ publishes cao hơn fan-out dự kiến. |
| `bridge_unique_event_ids_total` | Số logical events mới theo cửa sổ quan sát/dedup store. | Số deliveries tăng nhưng unique IDs gần như không đổi. |
| `bridge_rejected_routes_total{reason}` | Sự kiện bị chặn do loop/hop/allowlist/schema. | Spike sau rollout routing/definitions. |
| `bridge_forward_attempts_total` | Số attempts gửi cùng event/đích. | Retry storm khi WAN/đích lỗi. |
| `bridge_destination_confirms_total{result}` | Accepted/NACK/unknown outcomes. | Confirm latency tăng, NACK/timeout tăng. |
| `bridge_fanout_destinations_total` | Số destinations theo event type hoặc route. | Xuất hiện nhánh đích mới không được phê duyệt. |

Đây là **tên metrics ví dụ do ứng dụng bridge tự phát hành**, không phải metric mặc định RabbitMQ. Khi triển khai Prometheus, tránh dùng raw `eventId` làm label: mỗi ID mới làm tăng cardinality không giới hạn. ID cá thể nên nằm trong structured log/trace và ledger có quyền truy cập phù hợp; metrics chỉ gắn labels có tập giá trị hữu hạn như `route`, `eventType`, `reason` và `destination`.

**Traffic amplification factor** có thể ước lượng bằng tổng successful publishes chia cho số unique source events trong cùng cửa sổ, sau khi trừ các lần phát lại/đích dự kiến. Không dùng một ngưỡng cố định cho mọi tuyến: `PaymentCaptured` có hai đích hợp lệ, trong khi `OrderCreated` chỉ có một.

### 13.2. Backlog và độ tươi dữ liệu

| Chỉ số | Tác dụng | Ghi chú |
| --- | --- | --- |
| Source `messages_ready` | Message còn chờ được giao cho bridge. | Không tính `unacked`; không đồng nghĩa backlog đầy đủ. |
| Source `messages_unacknowledged` | Deliveries đã gửi nhưng chưa ACK. | Có thể tăng do prefetch quá lớn hoặc confirm chậm. |
| Destination queue depth | Đích đã nhận nhưng consumer chưa xử lý. | Backlog có thể chỉ chuyển từ A sang B. |
| **Oldest pending event age** | Độ trễ cao nhất của event chưa hoàn thành theo contract. | Phản ánh dữ liệu chậm tốt hơn queue depth đơn độc. |
| End-to-end processing latency | Từ event creation đến commit nghiệp vụ ở đích. | Cần stable clock, trace, percentile/SLI. |
| WAN bytes/sec và RTT | Mức dùng băng thông và độ trễ đường truyền. | Cần đo p95/p99 và packet loss, không chỉ throughput trung bình. |
| Publisher confirm p95/p99 | Độ trễ đích chấp nhận publish. | Có thể ảnh hưởng từ disk/quorum/storage ở cluster B. |
| Destination consumer throughput | Năng lực tiêu thụ thực tế. | Nếu nhỏ hơn ingress, backlog ở đích tiếp tục tăng. |
| Memory/disk alarms | Broker có bị giới hạn tài nguyên? | Có thể chặn publisher, tăng hiệu ứng dây chuyền. |

Ví dụ cảnh báo mang tính minh họa:

```text
ALERT: bridge_route_rejections{reason="cycle_detected"} > 0
ALERT: source_oldest_event_age_seconds > business_SLA
ALERT: backlog_growth_rate > 0 for sustained_window
ALERT: destination_confirm_timeout_rate > threshold
ALERT: broker_disk_free_margin < configured_safety_margin
ALERT: bridge_destination_unavailable for > allowed_outage
```

Mỗi ngưỡng phải được đội vận hành đặt theo **business SLA, retry budget và khả năng lưu trữ**. Cảnh báo loop nên có đủ thông tin route version và event type để điều tra, nhưng không đính kèm credential hoặc payload nhạy cảm.

### 13.3. Cần đánh giá theo từng tuyến và từng đích

Một bridge có thể forward A → B thành công nhưng B → C bị tắc. Khi đó dashboard tổng “90% success” có thể che giấu rằng mọi event cần C đều trễ. Nên theo dõi `(route, destination, eventType)` và bảng ledger pending per destination. Đừng chỉ tổng hợp toàn bộ cluster thành một chỉ số `messages_ready` vì mỗi queue có SLA và semantics khác nhau.

## 14. Runbook khi phát hiện loop hoặc backlog mất kiểm soát

### 14.1. Tình huống A — Event đang chạy vòng giữa các cluster

Ví dụ `eventId = evt-101` liên tục xuất hiện ở A/B/C, `bridge_ingress_events_total` tăng nhanh nhưng unique events không tăng.

**Các bước ưu tiên:**

1. **Định danh đúng tuyến:** thu thập `eventId`, `eventType`, ingress/egress exchange, routing key, bridge worker, cluster/vhost và route configuration version. Đừng chỉ xem queue cuối cùng đang tăng.
2. **Khoanh vùng và tạm dừng tuyến sai** trên bridge/Shovel/Federation link cụ thể bằng cơ chế phiên bản hỗ trợ; tránh ngắt toàn bộ RabbitMQ cluster nếu các tuyến khác vẫn hoạt động.
3. **Ngừng nhân bản sự kiện mới:** bỏ route vòng hoặc tắt một link theo kế hoạch, không dùng `purge_queue` trên production để che symptom.
4. **Bảo toàn bản ghi để điều tra:** lưu metadata không nhạy cảm, logs và số lượng message đang tồn; không làm lộ payload/credentials.
5. **Xác định nguyên nhân:** exchange binding có vòng, retry DLX quay lại queue nguồn, Shovel hai chiều, Federation policy rộng hoặc application re-emits same logical event.
6. **Sửa contract:** cập nhật allowlist, tách inbound/export, giới hạn hops/fan-out, và kiểm tra giữ nguyên event ID/path.
7. **Xác minh trên môi trường test:** chạy một event có ID riêng, chứng minh không quay lại origin và hệ thống phân biệt event trả về có `causationId` khác.
8. **Khôi phục có giới hạn:** enable lại tuyến dưới rate limit nhỏ, quan sát rejected routes, duplicate rate, queue depth và end-to-end result.
9. **Đối soát:** kiểm tra downstream idempotency/side effects; quyết định quarantine, redrive hay loại bỏ các bản sao trùng bằng quy trình được phê duyệt.

**Không dùng nút purge queue như thao tác xử lý loop mặc định.** Purge có thể xóa cả event hợp lệ chưa được xử lý và không giúp sửa topology gốc. Nếu thật sự phải xóa message bị nhiễm vòng lặp, cần scope chặt theo nguồn/tuyến, backup/evidence, approval và chiến lược replay.

### 14.2. Tình huống B — WAN ngắt, backlog tăng nhưng không có loop

1. Xác nhận **source cluster vẫn khỏe**: queue leader/quorum, memory/disk alarms, confirms, app publish status.
2. Phân loại lỗi phía đích: mạng/TLS/DNS, auth/vhost, destination unavailable hoặc overload.
3. Cho bridge vào **pause/backoff**; tránh retry nóng và lấy thêm delivery không cần thiết.
4. Tính `λ`, `μ` hiện tại, `Q` và **thời gian tới ngưỡng disk/retention**.
5. Cảnh báo business owner khi oldest event age tiến gần SLA; kích hoạt degraded mode hoặc giảm input rate nếu cần.
6. Khi mạng phục hồi, tăng bridge rate từ từ; đo confirm p95/p99, consumer B throughput và tải DB.
7. So sánh tốc độ forwarding thành công với tốc độ tạo event mới; đảm bảo `μ > λ` nếu muốn xả backlog.
8. Kiểm tra idempotency và DLQ trong giai đoạn retry; tiếp tục đối soát cho tới khi backlog/freshness đạt yêu cầu.

Chỉ thông báo “WAN đã kết nối lại” không đủ để đóng incident nếu event tồn đọng vẫn vượt tuổi cho phép.

### 14.3. Tình huống C — Đích B có thể nhận publish nhưng consumer B xử lý chậm

Đây là **nghẽn downstream**, không nhất thiết là lỗi bridge. Dấu hiệu: destination confirms tốt, bridge throughput cao nhưng queue B tăng. Cần:

- Kiểm tra consumer concurrency, prefetch, DB connection pool, xử lý transaction, API dependencies và poison messages.
- Điều tiết bridge/producer nếu backlog đích sắp vượt budget.
- Xác định có thể mở rộng consumer B an toàn hay không; side effect không idempotent hoặc ordering requirements có thể hạn chế concurrency.
- Tránh chỉ tăng Shovel workers: làm vậy có thể chuyển thêm dữ liệu sang queue B mà không giải quyết năng lực xử lý.

### 14.4. Mẫu bảng quyết định khi xử lý sự cố

| Dấu hiệu chính | Ưu tiên | Không làm |
| --- | --- | --- |
| Số deliveries tăng cấp số nhân, same event ID quay lại origin | Chặn tuyến gây loop, giữ evidence, sửa allowlist. | Purge toàn bộ queues hoặc tăng resources để “chịu tải loop”. |
| Backlog nguồn tăng, WAN down | Pause/backoff, bảo vệ durable buffer, tính thời gian tới ngưỡng disk. | Requeue nóng vô hạn hoặc ACK nguồn trước khi đích xác nhận. |
| Backlog nguồn giảm, backlog đích tăng | Điều tiết ingress B, kiểm tra consumer DB/CPU. | Tăng bridge rate để nhìn source queue rỗng. |
| TTL đang hết hạn trước khi catch-up | Kích hoạt retention/archival/degraded-mode plan. | Âm thầm bỏ event nghiệp vụ bắt buộc. |
| Destination confirm timeout | Giữ outcome “unknown”, retry cùng event ID, dedup tại đích. | Sinh ID mới và tuyên bố message trước chắc chắn thất bại. |
| Quarantine tăng vì invalid route metadata | Kiểm tra contract/schema/tampering và deployment mới. | Tự bỏ guard rồi forward toàn bộ để “thông luồng”. |

## 15. Ma trận kiểm thử trong lab với ba RabbitMQ clusters

Tạo **ba broker/cluster riêng**, vhost riêng và dữ liệu giả; không chạy các thí nghiệm cố tình mở vòng, chặn WAN hoặc làm đầy queue trên môi trường production/dùng chung. Trước mỗi ca, khôi phục queues và policies đúng trạng thái mong đợi; mọi event có `eventId` riêng để tránh nhầm test trước.

| Case | Kích hoạt | Điều kiện kiểm chứng |
| --- | --- | --- |
| **T1 — Tuyến hợp lệ A→B** | Publish `OrderCreated` từ A, bridge A→B hoạt động. | Một logical event ID đến B; path `[A,B]`; không đi C hay quay A. |
| **T2 — Cố tạo loop B→A** | Thêm rule test cho same event B→A, chạy route guard. | Event bị từ chối/quarantine có lý do `route_not_allowed` hoặc `cycle_detected`; không forward tiếp. |
| **T3 — Loop Federation** | Trong cluster test, tạo links có thể tạo vòng theo plugin version. | Hop/loop controls hoạt động như tài liệu phiên bản; xác nhận event không vô hạn và không nhân bất ngờ. |
| **T4 — Shovel hai chiều** | Cố nối hai export queues tạo vòng trên test. | Phát hiện luồng lặp qua metrics/ID; tắt link sai, không mất message hợp lệ. |
| **T5 — Hop limit** | Đưa event với path đã đạt budget. | Bridge không tạo hop mới; ghi rejection reason và giữ evidence. |
| **T6 — Fan-out hợp lệ** | `PaymentCaptured` từ B tới A và C. | Mỗi đích có delivery state riêng, không ACK nghĩa vụ C chỉ vì A đã thành công. |
| **T7 — Metadata bị sửa** | Payload có `originCluster` giả, path lặp hoặc field thiếu. | Schema/provenance guard từ chối, không route theo header giả. |
| **T8 — Duplicate vì mất confirm** | Đích nhận publish, connection đứt trước bridge nhận confirm. | Có thể retry, nhưng side effect B chỉ thực hiện một lần theo `eventId`. |
| **T9 — WAN outage** | Chặn bridge→B trong môi trường test một khoảng hữu hạn. | Source giữ backlog đúng chính sách, worker không retry nóng, metric lag tăng có cảnh báo. |
| **T10 — WAN recovery** | Mở đường trở lại và đặt `μ > λ`. | Backlog giảm đúng hướng, oldest event age trở về ngưỡng yêu cầu. |
| **T11 — Không đủ throughput** | Đặt giới hạn bridge `μ < λ`. | Backlog tăng theo tốc độ ròng, capacity alert được kích hoạt. |
| **T12 — Destination slow** | Consumer B chậm hơn tốc độ bridge publish. | Queue B tăng; hệ thống nhận diện downstream bottleneck, điều tiết bridge. |
| **T13 — Queue hard limit** | Trên queue test, áp policy `max-length` thấp và `reject-publish`. | Publisher nhận lỗi/confirm phù hợp; message không bị chấp nhận thành công một cách giả tạo. |
| **T14 — Poison message** | Gửi payload không có schema hoặc vượt hop budget. | Terminal quarantine có event ID và lý do, không vòng DLX/requeue. |
| **T15 — Secret/permission error** | Thu hồi quyền write của test bridge tới B. | Dừng route, alert auth error, không ACK nguồn như đã giao thành công. |
| **T16 — Multi-node/worker restart** | Restart bridge khi có deliveries unacked. | Retry bounded, event ID giữ nguyên, idempotency tại đích đúng. |

### Những gì cần đo và báo cáo

Mỗi ca ghi:

1. `eventId`, loại event, route và version cấu hình thử nghiệm.
2. Input rate, successful forward rate, bytes/sec và số retries.
3. Queue ready/unacked, oldest event age, destination lag, publisher confirm outcome.
4. Route guard decisions và lý do rejection/quarantine.
5. Kết quả nghiệp vụ ở destination, kể cả duplicate side effects nếu có.
6. Thời gian phục hồi/backlog drain và cảnh báo đã kích hoạt.

**Không dùng `Thread.sleep(5000)` làm assertion chính**. Một test có thể dùng Awaitility hoặc callback/latch/future với deadline để đợi đúng event xuất hiện tại đích hoặc backlog đạt điều kiện mong đợi. Mọi giả lập outage/loop cần timeout và cleanup bảo đảm không để worker/connection treo sau test.

## 16. Bài tập tính toán và thiết kế

### Bài A — Vẽ tuyến, tìm chu trình

Cho các links: A→B, B→C, C→A, B→A và A→C. Hãy:

1. Vẽ đồ thị có hướng, tìm tất cả chu trình có khả năng phát lại cùng `eventId`.
2. Chọn route allowlist cho `OrderCreated`, `InventoryReserved` và `AnalyticsSnapshot`.
3. Quy định `maxHops` và `fanOutBudget` riêng từng event type; đề xuất điều kiện quarantine.
4. Giải thích vì sao một event `InventoryReserved` mới từ B về A không phải bản sao của `OrderCreated` từ A tới B.

### Bài B — Dự báo backlog ba giờ

Với `λ = 750 event/s`, WAN outage `3 giờ` và payload `1,5 KB`:

1. Tính số event tồn đọng và payload thô.
2. Tính thời gian xả nếu `μ = 900`, `1.200`, `1.500 event/s`, trong khi `λ` không đổi.
3. Giải thích điều gì xảy ra nếu `μ = 700`.
4. Xây capacity plan có replication overhead, dự phòng disk, DLQ, retry và cảnh báo oldest age.
5. Đề xuất chính sách khi một queue export chỉ còn đủ dung lượng cho 20 phút traffic.

### Bài C — Kiểm chứng failure windows

Trong lab, cấu hình bridge gửi từ A sang B với xác nhận đích trước ACK nguồn. Cố tình dừng bridge **sau khi đích chấp nhận** nhưng **trước khi ACK nguồn**. Chứng minh event có thể giao lại, sau đó áp dụng unique constraint/idempotency tại B và kiểm tra chỉ có một business side effect.

### Bài D — Thiết kế fan-out có trách nhiệm

`PaymentCaptured` cần đến A và C. So sánh:

- Hai export queues độc lập.
- Một bridge phải đợi cả hai publisher confirms trước khi ACK source.
- Một outbox ledger ghi trạng thái theo `(eventId, destination)`.

Chọn giải pháp cho yêu cầu: **C có thể offline 12 giờ, A vẫn phải nhận event trong 30 giây**. Giải thích vì sao một đích chậm không nên giữ các đích khác nếu business contract cho phép xử lý độc lập.

## 17. Checklist trước khi triển khai nhiều cluster

### Chống vòng lặp và message amplification

- [ ] Mỗi event type có **nguồn hợp lệ**, destinations được cấp và người sở hữu contract.
- [ ] Routing graph được rà soát để không có đường chuyển same-event tạo chu trình ngoài ý muốn.
- [ ] Inbound exchanges/queues và outbound export queues được tách rõ theo vai trò.
- [ ] Bridge giữ logical `eventId` khi forward/retry; event nghiệp vụ mới dùng `causationId` thay vì mượn lại ID cũ.
- [ ] Có giới hạn hops/fan-out được cưỡng chế đúng nơi có thể kiểm soát, không chỉ dựa vào giả định plugin.
- [ ] `visitedClusters`, `originCluster` và schema được xác minh bảo toàn qua serialization và mỗi chặng.
- [ ] Metadata không tin cậy không thể tự cấp quyền vượt route allowlist/server-side policy.
- [ ] Event vi phạm tuyến có quarantine bền vững, không requeue nóng hoặc DLX tạo vòng.
- [ ] Idempotency phía đích có cơ chế bền vững, không chỉ cache trong RAM.

### Băng thông, backlog và giới hạn tải

- [ ] Đã đo `λ`, `μ`, payload size distribution và số lượng destinations thực tế.
- [ ] Có dự toán backlog trong thời gian WAN outage/tái khởi động đích theo business SLO.
- [ ] Dung lượng tính tới replication, message metadata, disk free margins và DLQ.
- [ ] Phải có `μ > λ` khi muốn xả backlog; tốc độ giảm được đo sau khi mạng phục hồi.
- [ ] Prefetch, worker concurrency, outstanding confirms và queue/buffer nội bộ đều **có giới hạn**.
- [ ] Có rate limit **theo messages và bytes**, giới hạn tổng khi nhiều bridge replicas cùng chạy.
- [ ] Đã đánh giá fairness giữa loại sự kiện và tenant quan trọng.
- [ ] TTL, max-length, overflow policy tương thích với yêu cầu không mất dữ liệu; publisher xử lý các tình huống reject/NACK.
- [ ] Có degraded mode và quyền quyết định giảm/tạm dừng upstream ingest khi storage đạt ngưỡng.
- [ ] Có chiến lược tránh retry storm và capacity plan cho thời gian catch-up sau outage.

### Delivery, xác nhận và bảo mật

- [ ] Đã định nghĩa điều kiện **ACK nguồn** sau bàn giao đích; không ACK theo một đích khi còn nghĩa vụ delivery khác chưa được ghi bền vững.
- [ ] Publisher confirms, mandatory returns và routing checks được dùng theo contract; không đồng nhất confirm ACK với consumer completion.
- [ ] Retry giữ nguyên logical `eventId`, phân biệt lỗi transient, config, poison và outcome unknown.
- [ ] Có terminal DLQ/quarantine, redrive theo batch và quyền truy cập giám sát phù hợp.
- [ ] Từng cluster có vhost, users, permissions và topology ownership riêng, giới hạn read/write theo tuyến.
- [ ] Kết nối WAN dùng TLS/hostname verification theo chính sách; secret không nằm trong URI/log/Git.
- [ ] Không nhầm Erlang cookie hoặc cluster membership với AMQP bridge authentication.
- [ ] Có audit trail cho thay đổi Shovel/Federation definitions, routing policies và code bridge.

### Giám sát và ứng phó

- [ ] Theo dõi per-route input, successful output, retries, unique IDs và rejections.
- [ ] Theo dõi source ready/unacked, destination backlog, oldest event age và end-to-end freshness.
- [ ] Metrics không dùng mỗi `eventId` làm label Prometheus gây tăng cardinality.
- [ ] Có cảnh báo cho vòng lặp, growth rate, disk alarm, timeout, downstream lag và queue age.
- [ ] Runbook có bước cô lập **tuyến sai**, không purge tất cả message như phản xạ đầu tiên.
- [ ] Đã mô phỏng WAN outage, recover, loss-of-confirm, duplicate, poison, policy limit và restart trong môi trường test.
- [ ] Đã thử rollback routing thay đổi mà không làm gián đoạn các tuyến hợp lệ khác.

## 18. Câu hỏi tự đánh giá

1. Vì sao một event có thể quay từ A → B → C → A dù mỗi nhóm chỉ thiết lập một link có vẻ hợp lệ?
2. Đồ thị tuyến có hướng không chu trình giúp giải quyết vấn đề gì? Trong trường hợp business event đi hai chiều, phải phân biệt gì?
3. `eventId`, `originCluster`, `visitedClusters` và `hopCount` có những trách nhiệm khác nhau ra sao?
4. Vì sao giới hạn `maxHops` không tự giải quyết tất cả fan-out amplification?
5. Có thể chỉ dựa vào header `visitedClusters` do publisher không tin cậy gửi để quyết định quyền route không?
6. Cơ chế `max-hops` của Federation có chắc chắn ngăn được mọi vòng lặp khi ứng dụng/Shovel tự republish message không?
7. Một bridge Shovel A→B và Shovel B→A có thể tạo vòng lặp trong hoàn cảnh topology nào?
8. Tại sao một consumer idempotent vẫn không thay thế được việc loại bỏ cross-cluster routing loop?
9. Khi nào cần giữ nguyên `eventId`, khi nào cần sinh event ID mới và thêm `causationId`?
10. Nếu nguồn tạo 750 event/s nhưng bridge chuyển thành công 700 event/s, backlog thay đổi thế nào trong một giờ?
11. Với backlog 8,1 triệu message và tốc độ xả ròng 450 event/s, cần bao lâu để đuổi kịp?
12. Tại sao 12,15 GB payload thô không phải là dung lượng disk cần cấp cho quorum queue outbound?
13. `max-length` với `overflow=reject-publish` sẽ ảnh hưởng thế nào đến publisher? Vì sao phải dùng confirm/error handling?
14. TTL chỉ 4 giờ có phù hợp khi outage + catch-up dự kiến tới 8 giờ không?
15. Tại sao không nên giữ hàng nghìn delivery unacked trong bridge khi WAN đang offline?
16. Prefetch, concurrent workers, max in-flight confirms và rate limit cùng giúp kiểm soát điều gì?
17. Giới hạn theo event/s có đủ khi message size có độ lệch lớn không?
18. Vì sao một đường bridge đã kết nối lại vẫn chưa bảo đảm hệ thống B có dữ liệu cập nhật?
19. Khi broker B đã nhận event nhưng confirm bị mất, tại sao retry có thể tạo duplicate ngay cả khi không có loop?
20. Nếu event gửi tới hai đích A/C, vì sao ACK nguồn sau khi A thành công có thể làm mất nghĩa vụ delivery tới C?
21. Nêu ba dấu hiệu giúp phân biệt loop, WAN outage và consumer đích bị nghẽn.
22. Tại sao `messages_ready = 0` ở source không chứng minh event đã được xử lý thành công ở đích?
23. Có nên đặt `eventId` làm label cho mọi Prometheus metric không? Vì sao?
24. Khi phát hiện loop, tại sao không nên ngay lập tức purge toàn bộ queue?
25. Những bằng chứng nào cần có trước khi kết luận tuyến A → B → C đã phục hồi hoàn toàn?

**Tiêu chí hoàn thành:** người học thiết kế được kết nối RabbitMQ giữa nhiều cluster **không tạo vòng lặp phát lại**, có routing allowlist, hop/fan-out budget và idempotency; biết lượng hóa `λ`, `μ`, backlog, disk/retention và thời gian xả tồn; cấu hình được prefetch, rate limit, retry/backpressure và terminal DLQ theo yêu cầu nghiệp vụ; đồng thời giám sát và thử nghiệm được các cửa sổ mất xác nhận, WAN outage, queue overflow, duplicate và sự cố downstream. Thành công phải được chứng minh bằng **message đến đúng đích, tác động nghiệp vụ đúng và tuổi dữ liệu trong SLA**, không chỉ dựa trên trạng thái bridge “connected”.
