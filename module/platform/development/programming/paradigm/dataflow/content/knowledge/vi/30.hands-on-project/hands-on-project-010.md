# Xây kết quả tổng hợp được cập nhật khi dữ liệu thay đổi

## 1. Mục tiêu dự án

Trong dự án này, bạn xây dựng một pipeline dataflow nhận các thay đổi của đơn hàng và cập nhật bảng tổng hợp doanh thu theo khách hàng. Mỗi thay đổi chỉ cập nhật phần chênh lệch cần thiết. Pipeline không quét lại toàn bộ lịch sử đơn hàng sau mỗi event.

Ví dụ, khách hàng A đang có hai đơn hàng trị giá 100.000 và 50.000 đơn vị tiền nhỏ nhất. Tổng hiện tại là 150.000. Khi đơn thứ nhất được sửa thành 120.000, pipeline chỉ cộng thêm 20.000 vào aggregate. Khi đơn đó bị hủy, pipeline trừ 120.000 và giảm số đơn đang hoạt động đi một.

Đây là một bài thực hành về **incremental computation**: duy trì một kết quả vật hóa từ các thay đổi đầu vào bằng cách cập nhật state theo delta. Dự án kết hợp các nội dung của module DATAFLOW_PROGRAMMING: đồ thị phụ thuộc, stateful operator, xử lý bất đồng bộ bằng CompletableFuture, lập lịch, backpressure, tính đúng đắn khi event trùng/thứ tự đến khác nhau và kiểm thử phục hồi.

Sau khi hoàn thành, bạn có thể:

- Thiết kế dataflow graph từ event nguồn tới materialized view.
- Xác định contract của event cập nhật và version theo từng entity.
- Tính delta từ trạng thái cũ sang trạng thái mới.
- Duy trì aggregate theo customer mà không quét lại toàn bộ order.
- Bỏ qua duplicate và stale event, phát hiện cùng version nhưng payload xung đột.
- Xử lý cập nhật số tiền, đổi khách hàng, hủy và kích hoạt lại đơn hàng.
- Giữ tính nhất quán khi có nhiều event chạy bất đồng bộ.
- Giới hạn task chờ và xử lý executor rejection.
- Kiểm chứng kết quả incremental bằng một reference implementation tính lại từ đầu.

## 2. Bài toán và contract nghiệp vụ

Một hệ thống bán hàng nhận các snapshot thay đổi của đơn hàng từ nhiều producer. Mỗi snapshot mô tả trạng thái đầy đủ mới nhất của một order tại một version.

Pipeline phải duy trì materialized view theo khách hàng với hai trường:

- Tổng giá trị các đơn hàng đang hoạt động.
- Số đơn hàng đang hoạt động.

Để tránh sai số tiền tệ, amount được biểu diễn bằng số nguyên của đơn vị tiền nhỏ nhất. Trong ví dụ, một amount unit tương ứng một đơn vị nhỏ nhất của cùng một currency. Không dùng floating-point cho phép tính tiền.

### 2.1. Event contract

Một event có cấu trúc:

| Field | Kiểu | Ý nghĩa |
|---|---|---|
| orderId | String | Định danh ổn định của đơn hàng |
| version | long | Version tăng đơn điệu theo từng order |
| customerId | String | Khách hàng sở hữu order trong snapshot này |
| status | ACTIVE / CANCELLED | Trạng thái hiện tại của order |
| amountMinorUnits | long | Giá trị hiện tại theo đơn vị tiền nhỏ nhất |

Quy tắc:

1. Mỗi event là **full snapshot**, không phải delta.
2. Version của cùng một order phải tăng đơn điệu.
3. ACTIVE yêu cầu amount không âm.
4. CANCELLED dùng amount bằng 0; contribution của order bằng 0.
5. Customer ID luôn được cung cấp, kể cả snapshot hủy.
6. Event có version nhỏ hơn version đã lưu là stale và bị bỏ qua.
7. Event có cùng version và cùng payload là duplicate.
8. Event có cùng version nhưng payload khác là conflict và phải được đưa vào error path.
9. Có thể nhận version nhảy cóc vì mỗi event là snapshot đầy đủ. Nếu nguồn phát delta, phải xử lý gap bằng buffer/replay và không được bỏ qua version.

Contract full snapshot rất quan trọng. Nếu version 8 tới trước version 7, version 8 đã chứa trạng thái mới nhất đầy đủ nên version 7 có thể bị bỏ qua. Với event chỉ chứa thay đổi như “cộng thêm 500”, bỏ qua version 7 có thể làm sai tổng.

### 2.2. Quy tắc aggregate

Với khách hàng c:

\[
Total(c) = \sum_{\text{order thuộc c và ACTIVE}} amount(order)
\]

\[
Count(c) = \#\{\text{order thuộc c và ACTIVE}\}
\]

Invariant cần giữ:

- Total không âm.
- Count không âm.
- Order CANCELLED không đóng góp vào Total hoặc Count.
- Mỗi order chỉ đóng góp một lần theo snapshot version mới nhất.
- Nếu order chuyển từ khách hàng A sang B, A bị trừ contribution cũ và B được cộng contribution mới.

## 3. Phạm vi và đầu ra cần nộp

Bạn sẽ xây một phiên bản in-memory chạy trên Java 17, sau đó mô tả cách chuyển nó thành pipeline phân tán.

### Deliverables

| Đầu ra | Nội dung |
|---|---|
| Event model | Immutable OrderSnapshot và validation |
| Incremental operator | Lưu latest order state và cập nhật customer aggregate bằng delta |
| Materialized view | API đọc aggregate hiện tại theo customer |
| Async adapter | Submit event bằng CompletableFuture và bounded executor |
| Correctness tests | Create, update, move, cancel, duplicate, stale, conflict và overflow |
| Differential test | So sánh incremental result với reference recomputation |
| Failure notes | Giải thích replay, executor rejection và atomic commit |
| Performance report | So sánh chi phí cập nhật delta với recompute toàn bộ |

### Cấu trúc project gợi ý

~~~text
incremental-order-aggregate/
  src/
    main/
      java/
        example/dataflow/
          OrderSnapshot.java
          CustomerAggregate.java
          IncrementalOrderAggregator.java
          OrderStatus.java
    test/
      java/
        example/dataflow/
          IncrementalOrderAggregatorTransitionTest.java
          IncrementalOrderAggregatorDifferentialTest.java
  pom.xml
  README.md
~~~

Bạn có thể dùng Gradle thay Maven nếu dự án hiện tại đã chuẩn hóa theo Gradle. Code mẫu trong bài dùng Java 17 và JUnit Jupiter.

## 4. Thiết kế dataflow graph

Graph logic của dự án:

~~~mermaid
flowchart LR
    S["Order change source"] --> V["Validate snapshot"]
    V --> K["Key by orderId"]
    K --> G["Version gate + latest order state"]
    G --> D["Derive contribution delta"]
    D --> C["Key by customerId"]
    C --> A["Incremental customer aggregate"]
    A --> M["Materialized view sink"]
    G -. "duplicate / stale / conflict" .-> E["Audit or error stream"]
~~~

### Trách nhiệm của từng stage

| Stage | Trách nhiệm | State |
|---|---|---|
| Source | Đọc order snapshot từ log/broker/file | Source offset hoặc cursor |
| Validate | Kiểm tra field, version, amount và status | Không cần state |
| Version gate | So sánh với snapshot đã lưu của order | Latest snapshot theo orderId |
| Delta derivation | Tính contribution cũ và mới | Dùng state của version gate |
| Aggregate | Cộng delta theo customerId | Total và count theo customer |
| Materialized view | Lưu kết quả để query | Bản ghi aggregate theo customer |
| Error/audit | Ghi stale, duplicate, conflict và invalid event | Retention theo policy |

Version gate cần key theo orderId vì các version của một order phải được so sánh với nhau. Aggregate cần key theo customerId vì các order khác nhau cùng cập nhật một customer total. Trong pipeline phân tán, đây là hai key space khác nhau; stage delta phải phát contribution change sang aggregate operator đã repartition theo customerId.

### 4.1. Delta của một order

Định nghĩa contribution:

\[
Contribution(order) =
\begin{cases}
(customerId, amount, 1) & \text{nếu ACTIVE}\\
\varnothing & \text{nếu CANCELLED}
\end{cases}
\]

Với snapshot cũ O và snapshot mới N:

\[
\Delta = -Contribution(O) + Contribution(N)
\]

Các trường hợp:

| Thay đổi | Delta |
|---|---|
| Tạo order ACTIVE | Cộng amount và 1 vào customer |
| Tăng amount cùng customer | Cộng phần chênh lệch, count không đổi |
| Giảm amount cùng customer | Trừ phần chênh lệch, count không đổi |
| Chuyển customer A sang B | Trừ contribution cũ ở A, cộng contribution mới ở B |
| ACTIVE sang CANCELLED | Trừ amount cũ và giảm count ở customer cũ |
| CANCELLED sang ACTIVE | Cộng amount mới và tăng count ở customer mới |
| Duplicate/stale | Không phát delta |

Ví dụ order chuyển từ A, 10.000 sang B, 12.000:

~~~text
customer A: amountDelta = -10.000, countDelta = -1
customer B: amountDelta = +12.000, countDelta = +1
~~~

Nếu cùng customer A và amount tăng từ 10.000 lên 12.000:

~~~text
customer A: amountDelta = +2.000, countDelta = 0
~~~

Đây là lợi ích chính của incremental computation: chỉ cập nhật phần bị ảnh hưởng thay vì quét tất cả order để tính lại.

## 5. Chuẩn bị môi trường

Yêu cầu:

- JDK 17.
- Maven 3.8+ hoặc Gradle tương đương.
- JUnit Jupiter 5 cho unit test.
- IDE hoặc editor có hỗ trợ Java.

Với Maven, có thể dùng cấu hình tối thiểu sau:

~~~xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>
    <groupId>example</groupId>
    <artifactId>incremental-order-aggregate</artifactId>
    <version>1.0-SNAPSHOT</version>
    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
    </properties>
    <dependencies>
        <dependency>
            <groupId>org.junit.jupiter</groupId>
            <artifactId>junit-jupiter</artifactId>
            <version>5.11.4</version>
            <scope>test</scope>
        </dependency>
    </dependencies>
    <build>
        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-compiler-plugin</artifactId>
                <version>3.13.0</version>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-surefire-plugin</artifactId>
                <version>3.5.2</version>
            </plugin>
        </plugins>
    </build>
</project>
~~~

Lưu nội dung trên thành pom.xml ở thư mục gốc project, sau đó chạy:

~~~bash
mvn test
~~~

Không cần database hoặc message broker cho phần in-memory đầu tiên. Khi chuyển sang hệ thống hiện có, giữ phiên bản dependency theo policy của repository.

## 6. Bước 1 — Tạo immutable event model

Tạo enum trạng thái:

~~~java
package example.dataflow;

public enum OrderStatus {
    ACTIVE,
    CANCELLED
}
~~~

Tạo record snapshot:

~~~java
package example.dataflow;

import java.util.Objects;

public record OrderSnapshot(
        String orderId,
        long version,
        String customerId,
        OrderStatus status,
        long amountMinorUnits) {

    public OrderSnapshot {
        Objects.requireNonNull(orderId, "orderId");
        Objects.requireNonNull(customerId, "customerId");
        Objects.requireNonNull(status, "status");

        if (orderId.isBlank()) {
            throw new IllegalArgumentException("orderId is blank");
        }
        if (customerId.isBlank()) {
            throw new IllegalArgumentException("customerId is blank");
        }
        if (version <= 0) {
            throw new IllegalArgumentException("version must be positive");
        }
        if (amountMinorUnits < 0) {
            throw new IllegalArgumentException("amount must not be negative");
        }
        if (status == OrderStatus.CANCELLED && amountMinorUnits != 0) {
            throw new IllegalArgumentException(
                "cancelled snapshot must have zero amount"
            );
        }
    }
}
~~~

Record bất biến giúp event có equality theo field. Equality này được dùng để phân biệt duplicate chính xác với conflict cùng version nhưng payload khác.

Tạo aggregate value:

~~~java
package example.dataflow;

public record CustomerAggregate(
        long totalAmountMinorUnits,
        long activeOrderCount) {

    public CustomerAggregate {
        if (totalAmountMinorUnits < 0 || activeOrderCount < 0) {
            throw new IllegalArgumentException("aggregate cannot be negative");
        }
    }

    public static CustomerAggregate empty() {
        return new CustomerAggregate(0, 0);
    }
}
~~~

## 7. Bước 2 — Cài đặt incremental operator

Operator giữ hai map:

- latestByOrder: snapshot mới nhất của mỗi order, gồm cả snapshot CANCELLED để giữ version/tombstone.
- totalsByCustomer: materialized aggregate hiện tại theo customer.

Mỗi lần apply, operator chỉ tạo candidate cho tối đa hai customer bị ảnh hưởng, áp dụng phần trừ contribution cũ và cộng contribution mới, sau đó commit các thay đổi dưới cùng một synchronized boundary. Nếu phép tính thất bại, state đang công bố không bị cập nhật một nửa. Candidate nhỏ này giúp chi phí cập nhật không phải sao chép toàn bộ customer map.

~~~java
package example.dataflow;

import java.util.HashMap;
import java.util.Map;
import java.util.Objects;
import java.util.Optional;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.Executor;

public final class IncrementalOrderAggregator {
    public enum ApplyResult {
        APPLIED,
        DUPLICATE,
        STALE
    }

    private final Map<String, OrderSnapshot> latestByOrder =
        new HashMap<>();
    private final Map<String, CustomerAggregate> totalsByCustomer =
        new HashMap<>();

    public synchronized ApplyResult apply(OrderSnapshot incoming) {
        Objects.requireNonNull(incoming, "incoming");

        OrderSnapshot previous = latestByOrder.get(incoming.orderId());
        if (previous != null) {
            if (incoming.version() < previous.version()) {
                return ApplyResult.STALE;
            }
            if (incoming.version() == previous.version()) {
                if (incoming.equals(previous)) {
                    return ApplyResult.DUPLICATE;
                }
                throw new IllegalStateException(
                    "Conflicting payload for order version "
                        + incoming.orderId() + ":" + incoming.version()
                );
            }
        }

        // Chỉ giữ candidate của các customer bị ảnh hưởng (tối đa hai key).
        Map<String, CustomerAggregate> candidate =
            new HashMap<>(2);

        if (previous != null && previous.status() == OrderStatus.ACTIVE) {
            adjust(
                candidate,
                totalsByCustomer,
                previous.customerId(),
                -previous.amountMinorUnits(),
                -1
            );
        }

        if (incoming.status() == OrderStatus.ACTIVE) {
            adjust(
                candidate,
                totalsByCustomer,
                incoming.customerId(),
                incoming.amountMinorUnits(),
                1
            );
        }

        // Commit trong cùng critical section; mọi reader cũng dùng synchronized.
        latestByOrder.put(incoming.orderId(), incoming);
        for (Map.Entry<String, CustomerAggregate> entry : candidate.entrySet()) {
            CustomerAggregate next = entry.getValue();
            if (next.activeOrderCount() == 0) {
                totalsByCustomer.remove(entry.getKey());
            } else {
                totalsByCustomer.put(entry.getKey(), next);
            }
        }
        return ApplyResult.APPLIED;
    }

    private static void adjust(
            Map<String, CustomerAggregate> candidate,
            Map<String, CustomerAggregate> currentTotals,
            String customerId,
            long amountDelta,
            long countDelta) {

        CustomerAggregate current = candidate.containsKey(customerId)
            ? candidate.get(customerId)
            : currentTotals.getOrDefault(
                customerId,
                CustomerAggregate.empty()
            );

        long nextAmount = Math.addExact(
            current.totalAmountMinorUnits(),
            amountDelta
        );
        long nextCount = Math.addExact(
            current.activeOrderCount(),
            countDelta
        );

        if (nextAmount < 0 || nextCount < 0) {
            throw new IllegalStateException(
                "Contribution would make aggregate negative"
            );
        }
        if (nextCount == 0 && nextAmount != 0) {
            throw new IllegalStateException(
                "Zero active orders must have zero total"
            );
        }

        candidate.put(
            customerId,
            new CustomerAggregate(nextAmount, nextCount)
        );
    }

    public synchronized CustomerAggregate totalForCustomer(String customerId) {
        Objects.requireNonNull(customerId, "customerId");
        return totalsByCustomer.getOrDefault(
            customerId,
            CustomerAggregate.empty()
        );
    }

    public synchronized Map<String, CustomerAggregate> snapshot() {
        return Map.copyOf(totalsByCustomer);
    }

    public synchronized Optional<OrderSnapshot> latestForOrder(String orderId) {
        return Optional.ofNullable(latestByOrder.get(orderId));
    }

    public CompletableFuture<ApplyResult> submit(
            OrderSnapshot event,
            Executor executor) {
        Objects.requireNonNull(event, "event");
        Objects.requireNonNull(executor, "executor");
        return CompletableFuture.supplyAsync(() -> apply(event), executor);
    }
}
~~~

### Vì sao operator dùng candidate map?

Giả sử customer A có tổng gần giới hạn long. Một update làm phép cộng bị overflow. Nếu code đã sửa map công khai trước khi phát hiện lỗi, aggregate có thể ở trạng thái dở dang. Candidate map chỉ chứa customer cũ và mới; mọi phép tính được kiểm tra trước khi commit. Vì thế, update vẫn có chi phí trung bình O(1) theo số order/customer, với tối đa hai aggregate key được tính lại.

### Vì sao giữ snapshot CANCELLED?

Snapshot CANCELLED là tombstone chứa version mới nhất. Nếu xóa nó ngay, một event ACTIVE cũ bị replay có thể được xem như order mới và làm đơn hàng sống lại. Production có thể compact tombstone, nhưng retention phải dài ít nhất bằng replay/recovery horizon và phải phối hợp với source offset/checkpoint.

## 8. Bước 3 — Kiểm tra bằng dữ liệu mẫu

Dùng một luồng event theo thứ tự sau:

| # | Order | Version | Customer | Status | Amount |
|---:|---|---:|---|---|---:|
| 1 | o-1 | 1 | A | ACTIVE | 10.000 |
| 2 | o-2 | 1 | A | ACTIVE | 5.000 |
| 3 | o-1 | 2 | A | ACTIVE | 12.000 |
| 4 | o-2 | 2 | B | ACTIVE | 5.000 |
| 5 | o-1 | 3 | A | CANCELLED | 0 |
| 6 | o-3 | 1 | A | ACTIVE | 7.000 |
| 7 | o-1 | 2 | A | ACTIVE | 12.000 |
| 8 | o-3 | 1 | A | ACTIVE | 7.000 |

Kết quả từng bước:

| Sau event | Aggregate A | Aggregate B | Kết quả event |
|---:|---:|---:|---|
| 1 | 10.000 / 1 | 0 / 0 | APPLIED |
| 2 | 15.000 / 2 | 0 / 0 | APPLIED |
| 3 | 17.000 / 2 | 0 / 0 | APPLIED |
| 4 | 12.000 / 1 | 5.000 / 1 | APPLIED |
| 5 | 0 / 0 | 5.000 / 1 | APPLIED |
| 6 | 7.000 / 1 | 5.000 / 1 | APPLIED |
| 7 | 7.000 / 1 | 5.000 / 1 | STALE |
| 8 | 7.000 / 1 | 5.000 / 1 | DUPLICATE |

Trong bảng, aggregate hiển thị theo dạng total / active order count. Event 7 là version cũ của o-1; event 8 lặp chính xác snapshot đã nhận. Cả hai không phát delta.

### Delta ở bước chuyển customer

Event 4 chuyển o-2 từ A sang B:

~~~text
A: -5.000 amount, -1 order
B: +5.000 amount, +1 order
~~~

### Delta ở bước hủy order

Event 5 hủy o-1:

~~~text
A: -12.000 amount, -1 order
~~~

Không phát contribution cho snapshot CANCELLED.

## 9. Bước 4 — Kiểm thử các transition nghiệp vụ

Tạo test cho các trường hợp:

1. Tạo order ACTIVE.
2. Cập nhật amount nhưng giữ customer.
3. Giảm amount.
4. Chuyển order sang customer khác.
5. Hủy order.
6. Kích hoạt lại order bằng version mới.
7. Nhận lại event giống hệt.
8. Nhận version cũ sau version mới.
9. Nhận cùng version nhưng payload khác.
10. Amount âm, version bằng 0, ID rỗng hoặc CANCELLED có amount khác 0.
11. Phép cộng overflow.
12. Update lỗi không được làm hỏng aggregate trước đó.

### Ví dụ JUnit cho transition

~~~java
package example.dataflow;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import org.junit.jupiter.api.Test;

class IncrementalOrderAggregatorTransitionTest {
    @Test
    void updatesAmountAndMovesCustomer() {
        IncrementalOrderAggregator aggregator =
            new IncrementalOrderAggregator();

        assertEquals(
            IncrementalOrderAggregator.ApplyResult.APPLIED,
            aggregator.apply(new OrderSnapshot(
                "o-1", 1, "A", OrderStatus.ACTIVE, 10_000
            ))
        );
        aggregator.apply(new OrderSnapshot(
            "o-1", 2, "A", OrderStatus.ACTIVE, 12_000
        ));

        assertEquals(
            new CustomerAggregate(12_000, 1),
            aggregator.totalForCustomer("A")
        );

        aggregator.apply(new OrderSnapshot(
            "o-1", 3, "B", OrderStatus.ACTIVE, 12_000
        ));

        assertEquals(
            CustomerAggregate.empty(),
            aggregator.totalForCustomer("A")
        );
        assertEquals(
            new CustomerAggregate(12_000, 1),
            aggregator.totalForCustomer("B")
        );
    }

    @Test
    void cancellationLeavesVersionTombstone() {
        IncrementalOrderAggregator aggregator =
            new IncrementalOrderAggregator();

        aggregator.apply(new OrderSnapshot(
            "o-2", 1, "A", OrderStatus.ACTIVE, 8_000
        ));
        aggregator.apply(new OrderSnapshot(
            "o-2", 2, "A", OrderStatus.CANCELLED, 0
        ));

        assertEquals(
            CustomerAggregate.empty(),
            aggregator.totalForCustomer("A")
        );
        assertEquals(
            IncrementalOrderAggregator.ApplyResult.STALE,
            aggregator.apply(new OrderSnapshot(
                "o-2", 1, "A", OrderStatus.ACTIVE, 8_000
            ))
        );
    }

    @Test
    void reactivatingCancelledOrderAddsNewContribution() {
        IncrementalOrderAggregator aggregator =
            new IncrementalOrderAggregator();
        aggregator.apply(new OrderSnapshot(
            "o-reactivate", 1, "A", OrderStatus.ACTIVE, 6_000
        ));
        aggregator.apply(new OrderSnapshot(
            "o-reactivate", 2, "A", OrderStatus.CANCELLED, 0
        ));
        aggregator.apply(new OrderSnapshot(
            "o-reactivate", 3, "B", OrderStatus.ACTIVE, 9_000
        ));

        assertEquals(
            CustomerAggregate.empty(),
            aggregator.totalForCustomer("A")
        );
        assertEquals(
            new CustomerAggregate(9_000, 1),
            aggregator.totalForCustomer("B")
        );
    }

    @Test
    void duplicateAndStaleEventsDoNotChangeAggregate() {
        IncrementalOrderAggregator aggregator =
            new IncrementalOrderAggregator();
        OrderSnapshot v2 = new OrderSnapshot(
            "o-3", 2, "A", OrderStatus.ACTIVE, 9_000
        );

        aggregator.apply(v2);
        assertEquals(
            IncrementalOrderAggregator.ApplyResult.DUPLICATE,
            aggregator.apply(v2)
        );
        assertEquals(
            IncrementalOrderAggregator.ApplyResult.STALE,
            aggregator.apply(new OrderSnapshot(
                "o-3", 1, "A", OrderStatus.ACTIVE, 7_000
            ))
        );
        assertEquals(
            new CustomerAggregate(9_000, 1),
            aggregator.totalForCustomer("A")
        );
    }

    @Test
    void sameVersionWithDifferentPayloadIsConflict() {
        IncrementalOrderAggregator aggregator =
            new IncrementalOrderAggregator();
        aggregator.apply(new OrderSnapshot(
            "o-4", 1, "A", OrderStatus.ACTIVE, 4_000
        ));

        assertThrows(IllegalStateException.class, () ->
            aggregator.apply(new OrderSnapshot(
                "o-4", 1, "A", OrderStatus.ACTIVE, 5_000
            ))
        );
        assertEquals(
            new CustomerAggregate(4_000, 1),
            aggregator.totalForCustomer("A")
        );
    }

    @Test
    void overflowDoesNotPartiallyCommit() {
        IncrementalOrderAggregator aggregator =
            new IncrementalOrderAggregator();
        aggregator.apply(new OrderSnapshot(
            "o-5", 1, "A", OrderStatus.ACTIVE, Long.MAX_VALUE
        ));

        assertThrows(ArithmeticException.class, () ->
            aggregator.apply(new OrderSnapshot(
                "o-6", 1, "A", OrderStatus.ACTIVE, 1
            ))
        );

        assertEquals(
            new CustomerAggregate(Long.MAX_VALUE, 1),
            aggregator.totalForCustomer("A")
        );
        assertEquals(
            java.util.Optional.empty(),
            aggregator.latestForOrder("o-6")
        );
    }

    @Test
    void invalidSnapshotIsRejectedBeforeItCanChangeState() {
        IncrementalOrderAggregator aggregator =
            new IncrementalOrderAggregator();
        aggregator.apply(new OrderSnapshot(
            "valid", 1, "A", OrderStatus.ACTIVE, 500
        ));

        assertThrows(IllegalArgumentException.class, () ->
            new OrderSnapshot(
                "invalid", 0, "A", OrderStatus.ACTIVE, 100
            )
        );
        assertEquals(
            new CustomerAggregate(500, 1),
            aggregator.totalForCustomer("A")
        );
    }
}
~~~

## 10. Bước 5 — Differential test với reference recomputation

Unit test từng transition chưa đủ để phát hiện lỗi tương tác giữa nhiều order. Hãy xây một reference model đơn giản:

1. Lưu snapshot mới nhất theo orderId.
2. Sau mỗi event, cập nhật reference nếu version mới hơn.
3. Quét toàn bộ snapshot ACTIVE để tính lại tổng theo customer.
4. So sánh reference với incremental aggregate sau từng event.

Reference chậm hơn nhưng dễ hiểu; nó là oracle độc lập để kiểm chứng implementation incremental.

~~~java
package example.dataflow;

import static org.junit.jupiter.api.Assertions.assertEquals;

import java.util.ArrayList;
import java.util.Collections;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.Random;
import org.junit.jupiter.api.Test;

class IncrementalOrderAggregatorDifferentialTest {
    @Test
    void incrementalStateMatchesFullRecomputation() {
        Random random = new Random(42);
        List<OrderSnapshot> events = new ArrayList<>();

        for (int order = 0; order < 20; order++) {
            for (int version = 1; version <= 8; version++) {
                boolean cancelled = random.nextInt(5) == 0;
                long amount = cancelled ? 0 : random.nextInt(1_000_000);
                String customer = "customer-" + random.nextInt(5);
                events.add(new OrderSnapshot(
                    "order-" + order,
                    version,
                    customer,
                    cancelled ? OrderStatus.CANCELLED : OrderStatus.ACTIVE,
                    amount
                ));
            }
        }
        Collections.shuffle(events, random);

        IncrementalOrderAggregator incremental =
            new IncrementalOrderAggregator();
        Map<String, OrderSnapshot> referenceLatest = new HashMap<>();

        for (OrderSnapshot event : events) {
            OrderSnapshot previous = referenceLatest.get(event.orderId());
            if (previous == null || event.version() > previous.version()) {
                referenceLatest.put(event.orderId(), event);
            }

            Map<String, CustomerAggregate> expected =
                recompute(referenceLatest);
            incremental.apply(event);

            assertEquals(expected, incremental.snapshot());
        }
    }

    private static Map<String, CustomerAggregate> recompute(
            Map<String, OrderSnapshot> latest) {
        Map<String, CustomerAggregate> result = new HashMap<>();

        for (OrderSnapshot order : latest.values()) {
            if (order.status() != OrderStatus.ACTIVE) {
                continue;
            }

            CustomerAggregate current = result.getOrDefault(
                order.customerId(),
                CustomerAggregate.empty()
            );
            result.put(
                order.customerId(),
                new CustomerAggregate(
                    Math.addExact(
                        current.totalAmountMinorUnits(),
                        order.amountMinorUnits()
                    ),
                    Math.addExact(current.activeOrderCount(), 1)
                )
            );
        }
        return Map.copyOf(result);
    }
}
~~~

Test tạo 160 snapshot trên 20 order, trộn thứ tự nhận và so sánh aggregate sau từng event. Vì mỗi event là full snapshot với version tăng theo order, implementation có thể bỏ qua version cũ đến sau.

## 11. Bước 6 — Thêm bất đồng bộ và giới hạn backlog

Có thể submit event qua CompletableFuture:

~~~java
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.RejectedExecutionException;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;

ThreadPoolExecutor executor = new ThreadPoolExecutor(
    4,
    4,
    0L,
    TimeUnit.MILLISECONDS,
    new ArrayBlockingQueue<>(256),
    new ThreadPoolExecutor.AbortPolicy()
);

try {
    CompletableFuture<IncrementalOrderAggregator.ApplyResult> future =
        aggregator.submit(event, executor);
    future.thenAccept(result -> recordApplyResult(result));
} catch (RejectedExecutionException rejected) {
    // Pause source hoặc để broker redeliver theo delivery contract.
    recordAdmissionRejected(event.orderId());
}
~~~

Đây là đoạn tích hợp trong application method; biến aggregator/event và hai callback recordApplyResult/recordAdmissionRejected được cung cấp bởi application. Đoạn trên giả định event đã được kiểm tra và source có thể pause hoặc retry khi executor từ chối. Không được catch rejection rồi bỏ record. Ở lifecycle của application, shutdown executor khi pipeline dừng và chờ worker hoàn tất theo deadline.

### Vì sao cần bounded executor?

Một executor có queue không giới hạn có thể nhận hàng triệu future đang chờ, giữ payload và làm tăng memory. Bounded queue giới hạn số task đã nhận. Khi queue đầy:

- Pause source hoặc giảm demand nếu connector hỗ trợ.
- Nếu source là durable broker, không ACK message trước khi xử lý thành công.
- Retry admission có backoff và giới hạn.
- Theo dõi rejection count và queue age.

### Thứ tự hoàn tất khác thứ tự nhận

CompletableFuture có thể hoàn tất không theo thứ tự source. Version gate bảo vệ trường hợp snapshot version mới hoàn tất trước snapshot cũ. Cơ chế này chỉ đúng vì event là full snapshot.

Nếu event là delta, ví dụ “cộng 500”, version 12 không thể thay thế version 11. Khi đó cần:

- Partition theo orderId để giữ thứ tự.
- Hoặc buffer event theo version và chỉ apply version kế tiếp.
- Hoặc replay gap từ durable source trước khi commit.

### Không dùng synchronized toàn cục làm kiến trúc scale cuối cùng

Ví dụ in-memory dùng synchronized để thể hiện một critical section dễ kiểm chứng. Nó tuần tự hóa mọi order và chỉ phù hợp cho demo hoặc tải nhỏ. Khi scale:

1. Partition version gate theo orderId.
2. Phát delta tới stage aggregate.
3. Partition aggregate theo customerId.
4. Dùng transactional outbox hoặc transaction để commit state order và các delta liên quan.
5. Consumer aggregate deduplicate delta theo operation identity.

Khi một order chuyển customer, hai delta âm/dương phải được phát như một operation nguyên tử hoặc có protocol phục hồi để không để materialized view ở trạng thái dở dang.

## 12. Bước 7 — Đưa materialized view ra sink bền vững

Bản in-memory chỉ lưu state trong process. Để dùng production, cần chọn persistence contract:

### Option A: Transactional state + view

Trong một database transaction:

1. Kiểm tra version hiện tại của order.
2. Tính delta.
3. Cập nhật latest order snapshot.
4. Cập nhật customer aggregate.
5. Commit tất cả cùng nhau.

Đây là cách đơn giản nếu state và materialized view nằm cùng transactional database.

### Option B: Transactional outbox

Nếu version gate và aggregate nằm ở hai service/stage:

- Lưu latest order snapshot và outbox delta trong cùng transaction.
- Publisher gửi outbox message tới broker.
- Aggregate consumer xử lý idempotent theo operation identity.
- Đánh dấu outbox đã publish sau khi broker xác nhận.
- Consumer commit aggregate và processed marker cùng transaction.

### Idempotency key cho delta

Một delta có thể dùng identity gồm:

~~~text
orderId + version + customerId + contributionSide
~~~

Với update chuyển customer, contributionSide phân biệt delta âm và delta dương. Hoặc dùng operationId duy nhất và lưu trạng thái xử lý của cả hai contribution trong một transaction.

Outbox bảo đảm hai delta được ghi bền vững cùng transaction ở producer, nhưng nếu publisher gửi chúng thành hai message riêng thì consumer vẫn có thể nhìn thấy trạng thái trung gian. Nếu yêu cầu materialized view chỉ công bố cả cặp thay đổi cùng lúc, hãy gửi một message chứa danh sách delta của operation và apply chúng trong một transaction, hoặc buffer theo operationId cho tới khi đủ hai phía rồi commit. Nếu chấp nhận eventual consistency, phải nêu rõ khoảng thời gian view có thể tạm thời lệch.

### Delivery semantics

At-least-once delivery có thể phát lại delta. Aggregate sink phải deduplicate hoặc dùng transaction để không cộng cùng delta hai lần. Chỉ kiểm tra order version ở stage đầu chưa đủ nếu broker có thể redeliver delta sau khi stage đầu đã commit.

## 13. Bước 8 — Kiểm thử failure và recovery

Tạo các kịch bản:

| Failure point | Điều cần xác minh |
|---|---|
| Event tới hai lần | Aggregate chỉ thay đổi một lần |
| Version cũ tới sau version mới | Stale bị bỏ qua |
| Cùng version nhưng payload khác | Conflict được phát hiện |
| Executor queue đầy | Source pause/retry; event không mất |
| Process dừng trước commit | Event được replay |
| Process dừng sau commit nhưng trước ACK | Replay không tạo duplicate effect |
| Order chuyển customer | Hai contribution không bị thiếu hoặc lặp |
| Order bị hủy rồi event cũ replay | Tombstone ngăn order sống lại |
| Amount vượt giới hạn long | Update fail atomically |
| Restore checkpoint | Latest order state và aggregate khớp nhau |

### Recovery invariant

Sau restart, aggregate phải bằng kết quả reference recomputation từ latest order snapshots đã commit. Source position và state snapshot phải nhất quán. Nếu dùng outbox, mọi delta chưa publish phải còn trong outbox; mọi delta đã commit ở aggregate sink phải có processed marker.

## 14. Bước 9 — Đo hiệu năng

So sánh hai cách:

**Reference recomputation**

- Sau mỗi event, quét tất cả order hiện tại.
- Chi phí tăng theo số order.
- Dễ hiểu và dùng làm correctness oracle.

**Incremental update**

- Tra cứu một order cũ.
- Tính contribution cũ/mới.
- Cập nhật tối đa hai customer aggregate.
- Chi phí cập nhật không phụ thuộc tổng số order, nhưng phụ thuộc state lookup và contention.

### Độ phức tạp kỳ vọng

Giả sử HashMap lookup/update trung bình O(1):

| Cách làm | Chi phí mỗi event | Chi phí cho N event |
|---|---:|---:|
| Recompute toàn bộ | O(number of orders) | Có thể tiến tới O(N²) khi số order tăng cùng event |
| Incremental update | O(1) trung bình | O(N) trung bình |

Đây là phân tích cho in-memory hash state; serialization, partitioning, database I/O, contention và checkpoint có thể chi phối production.

### Benchmark workload

Tạo dữ liệu với:

- 10 nghìn, 100 nghìn và 1 triệu order.
- 100, 1.000 và 10.000 customer.
- Phân phối key đều và hot-key skew.
- Tỷ lệ create/update/cancel/move khác nhau.
- Duplicate và stale event có tỷ lệ cố định.

Đo:

- Events/second.
- p50/p95/p99 apply latency.
- CPU và allocation rate.
- Heap/state bytes.
- Queue depth và executor rejection.
- Thời gian checkpoint/restore nếu có.

Chỉ so sánh hiệu năng sau khi differential test đạt.

## 15. Metrics và vận hành

Các metric tối thiểu:

| Metric | Mục đích |
|---|---|
| order_events_received_total | Input volume |
| order_events_applied_total | Snapshot mới được áp dụng |
| order_events_duplicate_total | Duplicate bị bỏ |
| order_events_stale_total | Version cũ bị bỏ |
| order_events_conflict_total | Cùng version nhưng payload khác |
| aggregate_updates_total | Số lần materialized view đổi |
| aggregate_apply_duration | Latency cập nhật |
| order_state_count | Số order snapshot đang giữ |
| customer_aggregate_count | Số customer aggregate |
| executor_queue_depth | Backlog đang chờ |
| executor_rejected_total | Admission bị từ chối |
| outbox_pending_count | Delta chờ publish |
| sink_dedup_hit_total | Delta replay đã được nhận diện |

Không dùng orderId/customerId làm metric label có cardinality cao. Dùng ID trong log có kiểm soát hoặc trace để truy tìm một event cụ thể.

### Alert gợi ý

- Executor queue tăng liên tục hoặc rejection vượt ngưỡng.
- Conflict event xuất hiện.
- Stale rate tăng đột biến.
- Outbox pending age vượt SLA.
- Aggregate apply latency tăng.
- State size tăng ngoài dự kiến.
- Differential audit sample phát hiện aggregate lệch reference.

## 16. Tiêu chí nghiệm thu

Project được xem là đạt khi:

- [ ] Event contract và full-snapshot semantics được mô tả rõ.
- [ ] Tạo order ACTIVE làm tăng đúng total và count.
- [ ] Update amount chỉ thay đổi phần delta.
- [ ] Chuyển customer trừ ở customer cũ và cộng ở customer mới.
- [ ] Cancel trừ contribution và giữ version tombstone.
- [ ] Re-activate bằng version mới hoạt động đúng.
- [ ] Duplicate không làm thay đổi aggregate.
- [ ] Stale event không ghi đè snapshot mới.
- [ ] Same-version conflicting payload bị phát hiện.
- [ ] Invalid event không làm state thay đổi.
- [ ] Overflow không commit một phần.
- [ ] Differential test khớp reference sau từng event.
- [ ] Async executor có queue hữu hạn và rejection được xử lý.
- [ ] Recovery design không mất hoặc cộng lặp delta.
- [ ] Benchmark cho thấy chi phí incremental không tăng theo toàn bộ số order.
- [ ] Metrics đủ để theo dõi input, state, backlog và sink.

## 17. Mở rộng nâng cao

Sau khi hoàn thành phiên bản cơ bản, chọn một hoặc nhiều hướng:

1. **Reactive Streams:** Thay async submit bằng Publisher/Subscriber và truyền demand từ aggregate sink về source.
2. **Partitioned state:** Chia order state theo orderId và customer aggregate theo customerId.
3. **Windowed aggregate:** Duy trì doanh thu theo customer và ngày event-time; xử lý late event và correction.
4. **Temporal correction:** Nhận update từ reference data và phát delta bù cho các order bị ảnh hưởng.
5. **Durable state:** Lưu latest snapshot, aggregate và checkpoint trong database/state backend.
6. **Outbox:** Phát hai contribution delta của customer move theo transaction.
7. **Reconciliation:** Chạy batch recomputation định kỳ và so sánh với materialized view; chỉ sửa sai qua một repair workflow có audit.
8. **Multi-currency:** Đưa currency vào aggregate key hoặc chuyển đổi theo exchange-rate version được cố định.

## 18. Câu hỏi tự đánh giá

1. Vì sao event phải là full snapshot nếu muốn bỏ qua version cũ đến sau?
2. Khi amount thay đổi nhưng customer không đổi, delta count có thay đổi không?
3. Khi order chuyển customer, vì sao phải phát hai contribution delta?
4. Vì sao giữ tombstone của order đã hủy?
5. Vì sao cùng version nhưng payload khác phải là conflict?
6. Tại sao synchronized in-memory implementation không tự trở thành distributed exactly-once pipeline?
7. Nếu executor reject một task, source cần làm gì để không mất event?
8. Vì sao reference recomputation hữu ích dù chậm?
9. Làm thế nào để đảm bảo outbox và aggregate sink không áp dụng delta hai lần?
10. Nếu dùng event-time daily aggregate, watermark và late-data correction tác động tới state ra sao?

## 19. Tổng kết

Project đã xây một materialized view từ các snapshot thay đổi của order bằng incremental computation. Version gate bảo vệ state trước duplicate và event cũ; delta operator chỉ điều chỉnh contribution của order bị thay đổi; aggregate operator duy trì total/count theo customer. Differential testing dùng cách tính lại toàn bộ làm reference để chứng minh incremental result vẫn đúng.

Phiên bản in-memory minh họa semantics và atomic update trong một process. Khi triển khai phân tán, cần partition theo đúng key, lưu state bền vững, giới hạn backlog, xử lý replay và commit các delta liên quan bằng transaction hoặc outbox. Những điều kiện này giúp kết quả tổng hợp được cập nhật liên tục mà vẫn có thể kiểm chứng, phục hồi và vận hành lâu dài.
