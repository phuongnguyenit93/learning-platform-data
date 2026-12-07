# Chuyển tuyến theo khóa, loại dữ liệu hoặc điều kiện nghiệp vụ

Trong **dynamic dataflow (luồng dữ liệu động)**, cùng một pipeline có thể đưa các bản ghi khác nhau tới những nhánh xử lý khác nhau. Quyết định chuyển tuyến có thể dựa trên **khóa**, **loại dữ liệu** hoặc **điều kiện nghiệp vụ** được đánh giá trên từng bản ghi.

Ví dụ, một luồng sự kiện đơn hàng có thể chuyển sự kiện thanh toán tới bộ xử lý thanh toán, sự kiện giao hàng tới bộ xử lý vận chuyển, còn giao dịch có rủi ro cao tới nhánh kiểm duyệt. Router đọc metadata hoặc nội dung sự kiện, xác định đích phù hợp và chuyển dữ liệu tới nhánh tương ứng.

Bài thuộc chương **Luồng động** của module DATAFLOW_PROGRAMMING. Ta sẽ tìm hiểu cách thiết kế router trong đồ thị dataflow, phân biệt chọn một nhánh với phát dữ liệu tới nhiều nhánh, định tuyến theo khóa để giữ locality, và xử lý các vấn đề về thứ tự, tải, backpressure, lỗi cùng cấu hình thay đổi theo thời gian.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích vì sao một dataflow cần chuyển tuyến động và xác định thông tin nào quyết định đích xử lý.
2. Thiết kế routing theo khóa, loại sự kiện và điều kiện nghiệp vụ.
3. Phân biệt **exclusive routing** (chọn một nhánh), **filtering** (giữ/bỏ bản ghi), **fan-out** (gửi tới nhiều nhánh) và thay đổi topology lúc runtime.
4. Đánh giá tác động của partition key tới locality, thứ tự theo khóa, tải lệch và khả năng mở rộng.
5. Viết router bằng Java 17 và kết hợp xử lý bất đồng bộ bằng Reactor.
6. Thiết kế chính sách cho bản ghi không khớp tuyến, lỗi handler, retry, cấu hình rule và dữ liệu trùng.
7. Kiểm thử routing để chứng minh mỗi bản ghi được gửi đúng nhánh và không bị bỏ sót hoặc xử lý trùng ngoài ý muốn.

## 2. Chuyển tuyến động trong đồ thị dataflow

### 2.1. Router nhận một bản ghi và chọn đích

Một router thường thực hiện ba bước:

1. Đọc một record hoặc event.
2. Đánh giá khóa, loại, metadata hoặc điều kiện nghiệp vụ.
3. Phát record tới output channel/branch tương ứng.

~~~mermaid
flowchart LR
    S["Source: Event stream"] --> R["Router"]
    R -->|"Payment"| P["Payment handler"]
    R -->|"Shipping"| H["Shipping handler"]
    R -->|"Support"| C["Support handler"]
    R -->|"No match / invalid"| D["Reject or DLQ"]
~~~

Đây là một phép biến đổi có lựa chọn nhánh. Dữ liệu đầu vào vẫn là event, nhưng **đích downstream phụ thuộc giá trị của event**.

| Event | Thông tin xét | Nhánh được chọn |
| --- | --- | --- |
| PaymentRequested | type = PAYMENT | Payment handler |
| ShipmentCreated | type = SHIPPING | Shipping handler |
| CustomerQuestion | type = SUPPORT | Support handler |
| Event thiếu loại | Không xác định được đích | Reject/DLQ |

Router có thể nằm giữa hai phần của pipeline. Các handler phía sau tiếp tục biến đổi dữ liệu theo logic riêng; router không nhất thiết phải thực hiện nghiệp vụ cuối cùng.

### 2.2. Dynamic routing không đồng nghĩa topology luôn thay đổi

Cần phân biệt hai khái niệm:

- **Dynamic routing:** đồ thị xử lý đã có các nhánh hoặc đích được đăng ký; router chọn nhánh cho từng record khi dữ liệu đi qua.
- **Dynamic topology/reconfiguration:** runtime tạo, xóa hoặc nối lại operator/channel trong khi hệ thống đang chạy.

Phần lớn bài toán định tuyến sự kiện chỉ cần dynamic routing. Chẳng hạn router chọn một trong bốn queue đã cấu hình; nó không cần tạo queue mới cho mỗi event.

Việc thay đổi topology là bài toán lớn hơn: runtime phải quản lý vòng đời operator, trạng thái, checkpoint, kết nối, tài nguyên và cách chuyển giao dữ liệu trong lúc tái cấu hình. Không nên gọi mọi phép điều kiện trong pipeline là dynamic topology.

### 2.3. Chọn một nhánh hay gửi tới nhiều nhánh?

| Kiểu routing | Quy tắc | Số nhánh nhận một record |
| --- | --- | ---: |
| **Exclusive routing** | Chọn đúng một đích theo quy tắc | 1 |
| **Conditional drop/filter** | Không khớp thì bỏ hoặc kết thúc ở nhánh loại bỏ | 0 hoặc 1 |
| **Fan-out/broadcast** | Phát tới tất cả đích được chọn | 1 hoặc nhiều |
| **Multicast theo rule** | Gửi tới mọi rule cùng khớp | 0, 1 hoặc nhiều |

Ví dụ, một event thanh toán có thể chỉ đi vào một trong hai nhánh AUTO_APPROVE hoặc MANUAL_REVIEW. Nhưng cùng event đó cũng có thể cần được gửi thêm tới audit stream. Khi đó, hệ thống thực hiện fan-out có chủ đích: một bản cho handler nghiệp vụ, một bản cho audit.

Cần ghi rõ router đang áp dụng **first-match**, **all-matching-rules** hay **broadcast**. Nếu không, hai rule cùng khớp có thể khiến event bị xử lý hai lần ngoài ý muốn.

## 3. Định tuyến theo khóa (key-based routing)

### 3.1. Dùng khóa để đưa dữ liệu liên quan về cùng partition

Một khóa thường đại diện cho thực thể mà pipeline cần xử lý cùng nhau, chẳng hạn:

- accountId cho sự kiện tài khoản.
- orderId cho vòng đời đơn hàng.
- customerId cho lịch sử tương tác của khách hàng.
- deviceId cho dữ liệu cảm biến của một thiết bị.

Router hoặc partitioner ánh xạ khóa tới một partition:

\[
partition = h(key) \bmod N
\]

Trong đó h là hàm băm và N là số partition. Mọi event có cùng khóa thường được đưa tới cùng partition trong một cấu hình phân vùng ổn định.

~~~mermaid
flowchart LR
    S["Event stream"] --> K["Extract key"]
    K --> H["Hash / partitioner"]
    H --> P0["Partition 0"]
    H --> P1["Partition 1"]
    H --> P2["Partition 2"]
~~~

Mục tiêu là **data locality**: các event liên quan được xử lý cùng nơi, giảm trao đổi trạng thái giữa worker và hỗ trợ cập nhật trạng thái theo key.

### 3.2. Ví dụ phân vùng theo accountId

| Event | accountId | Partition giả định |
| --- | --- | --- |
| E-01 | ACC-10 | P1 |
| E-02 | ACC-20 | P0 |
| E-03 | ACC-10 | P1 |
| E-04 | ACC-30 | P2 |
| E-05 | ACC-20 | P0 |

Các event ACC-10 được định tuyến về P1; ACC-20 về P0. Nếu handler cập nhật trạng thái số dư theo tài khoản, việc cùng khóa đi về cùng partition giúp giảm nguy cơ nhiều worker cùng cập nhật một state key.

**Giới hạn:** cùng partition không tự bảo đảm mọi side effect là exactly-once. Cần xem thứ tự message, cơ chế retry, checkpoint, transaction và sink. Ngoài ra, cùng key có thể được xử lý tuần tự trong partition nhưng nhiều key khác nhau vẫn có thể chạy đồng thời.

### 3.3. Hash partition và thay đổi số partition

Với công thức hash(key) % N, khi N thay đổi, nhiều khóa có thể được ánh xạ sang partition mới. Nếu trạng thái cục bộ đang nằm ở partition cũ, runtime cần cơ chế rescale/migration phù hợp.

Các hệ thống cần phân bố ổn định hơn có thể dùng consistent hashing, virtual nodes hoặc chiến lược gán partition do broker/runtime quản lý. Mỗi cách có trade-off riêng; không có một công thức hash phù hợp cho mọi workload.

Ví dụ Java cho partitioner đơn giản:

~~~java
static int partitionFor(String key, int partitionCount) {
    if (key == null || partitionCount <= 0) {
        throw new IllegalArgumentException("Invalid key or partition count");
    }
    return Math.floorMod(key.hashCode(), partitionCount);
}
~~~

Cách này minh họa phép chia đều theo hash trong một cấu hình cố định. Khi đổi partitionCount, mapping có thể thay đổi đáng kể; nếu cần giữ state qua rescale, phải có migration hoặc partitioning strategy hỗ trợ.

### 3.4. Hot key và tải lệch

Nếu một khóa nhận phần lớn sự kiện, partition tương ứng có thể trở thành nút thắt dù các partition khác nhàn rỗi.

| Key | Tỷ lệ sự kiện | Hệ quả có thể xảy ra |
| --- | ---: | --- |
| DEVICE-A | 70% | Một partition nóng |
| DEVICE-B | 10% | Tải thấp |
| DEVICE-C | 10% | Tải thấp |
| DEVICE-D | 10% | Tải thấp |

Các cách xử lý có thể gồm:

- Chọn khóa phân vùng chi tiết hơn nếu state/ordering nghiệp vụ cho phép.
- Chia một key nóng thành các shard phụ và tổng hợp lại sau đó.
- Xử lý cục bộ theo batch để giảm overhead.
- Đặt giới hạn tải hoặc quota cho key nóng.
- Theo dõi throughput, queue depth và latency theo partition.

Không nên thêm salt ngẫu nhiên vào key nếu thuật toán cần giữ toàn bộ event của một thực thể ở cùng nơi. Cách đó phân tán tải nhưng cũng phá vỡ locality và thứ tự theo key; cần thiết kế bước hợp nhất trạng thái sau đó.

## 4. Định tuyến theo loại dữ liệu (type-based routing)

### 4.1. Dùng loại event để chọn handler

Khi một stream chứa nhiều loại record, router có thể dựa trên trường type hoặc kiểu dữ liệu thực tế:

~~~mermaid
flowchart TD
    S["Event"] --> R{"Event type?"}
    R -->|"PAYMENT"| P["Payment handler"]
    R -->|"SHIPMENT"| H["Shipping handler"]
    R -->|"SUPPORT"| C["Support handler"]
    R -->|"OTHER"| D["Unsupported event"]
~~~

Ví dụ, một ứng dụng có các kiểu:

- PaymentRequested
- ShipmentCreated
- CustomerMessage

Mỗi kiểu mang trường dữ liệu và quy tắc xử lý riêng. Handler nên nhận kiểu phù hợp để hạn chế ép kiểu và tránh đọc nhầm trường.

### 4.2. Dùng discriminated union hoặc tagged event

Trong Java 17, có thể mô hình hóa các loại event bằng sealed interface và record:

~~~java
public class DomainEvents {
    public sealed interface DomainEvent
        permits PaymentRequested, ShipmentCreated, CustomerMessage {
        String eventId();
    }

    public record PaymentRequested(
        String eventId,
        String accountId,
        long amount
    ) implements DomainEvent {}

    public record ShipmentCreated(
        String eventId,
        String orderId,
        String destination
    ) implements DomainEvent {}

    public record CustomerMessage(
        String eventId,
        String customerId,
        String message
    ) implements DomainEvent {}

    public static String routeName(DomainEvent event) {
        if (event instanceof PaymentRequested) {
            return "PAYMENT";
        }
        if (event instanceof ShipmentCreated) {
            return "SHIPPING";
        }
        if (event instanceof CustomerMessage) {
            return "SUPPORT";
        }
        throw new IllegalArgumentException("Unsupported event type");
    }
}
~~~

Phương thức routeName ở cuối lớp minh họa dispatch bằng pattern matching cơ bản cho instanceof. Java 17 hỗ trợ sealed types và dạng pattern matching này; pattern matching switch hoàn chỉnh là tính năng ở phiên bản Java sau, không nên đưa vào mã Java 17 không bật preview.

### 4.3. Type routing và schema evolution

Trong hệ thống phân tán, event có thể đến từ nhiều phiên bản producer. Router cần xử lý:

- Event có type chưa được consumer hỗ trợ.
- Trường mới được thêm hoặc trường cũ bị đổi.
- Event version cũ cần chuyển đổi trước khi dispatch.
- Payload thiếu trường bắt buộc hoặc không parse được.

Nên có schema/version rõ ràng, nhánh UNKNOWN hoặc DLQ, và chính sách tương thích. Không nên coi một type lạ là event hợp lệ của handler mặc định nếu điều đó có thể gây sai nghiệp vụ.

## 5. Định tuyến theo điều kiện nghiệp vụ

### 5.1. Điều kiện có thể dựa trên nhiều thuộc tính

Một router nghiệp vụ có thể xét đồng thời:

- Số tiền giao dịch.
- Quốc gia/khu vực.
- Trạng thái tài khoản.
- Loại khách hàng.
- Điểm rủi ro.
- Thời điểm, hạn mức hoặc phiên bản chính sách.

Ví dụ với sự kiện thanh toán:

~~~mermaid
flowchart TD
    E["Payment event"] --> V{"Payload valid?"}
    V -->|"No"| X["Reject / DLQ"]
    V -->|"Yes"| F{"Fraud risk high?"}
    F -->|"Yes"| M["Manual review"]
    F -->|"No"| A{"Amount above limit?"}
    A -->|"Yes"| M
    A -->|"No"| P["Automatic processing"]
~~~

Sơ đồ sử dụng thứ tự ưu tiên: dữ liệu không hợp lệ bị từ chối trước; nếu hợp lệ, kiểm tra rủi ro; cuối cùng mới xét hạn mức. Nếu thay đổi thứ tự rule, một event có thể đi sang nhánh khác.

### 5.2. Quy tắc ưu tiên và điều kiện chồng lấn

Giả sử hai rule cùng khớp:

- amount >= 1000 → MANUAL_REVIEW
- region = RESTRICTED → COMPLIANCE_REVIEW

Nếu một event vừa có số tiền lớn vừa thuộc vùng hạn chế, router cần biết:

1. Chọn rule ưu tiên cao nhất?
2. Gửi tới cả hai nhánh?
3. Chuyển tới một nhánh tổng hợp?
4. Báo conflict nếu hai rule loại trừ nhau?

Một bảng rule nên có priority, điều kiện, đích, phiên bản và hành vi khi nhiều rule cùng khớp. Nếu dùng first-match, sắp xếp rule theo ưu tiên và kiểm thử trường hợp chồng lấn.

| Ưu tiên | Điều kiện | Đích |
| ---: | --- | --- |
| 1 | Payload không hợp lệ | REJECTED |
| 2 | Rủi ro cao | MANUAL_REVIEW |
| 3 | Khu vực cần kiểm tra | COMPLIANCE_REVIEW |
| 4 | Còn lại | AUTO_PROCESS |

### 5.3. Rule thay đổi theo thời gian

Nếu chính sách nghiệp vụ được cập nhật trong lúc stream đang chạy, cùng một event có thể được định tuyến khác nhau ở hai lần xử lý. Điều này đặc biệt quan trọng khi replay sau sự cố hoặc kiểm toán.

Các cách quản lý thường dùng:

- Gắn ruleVersion hoặc policyVersion vào quyết định routing.
- Lưu phiên bản rule cùng event/decision record.
- Dùng cấu hình bất biến cho mỗi batch hoặc epoch.
- Định nghĩa rõ replay dùng rule hiện hành hay rule tại thời điểm event phát sinh.
- Kiểm tra và rollout rule theo phiên bản, có khả năng rollback.

Không nên để các worker tự đọc cấu hình thay đổi liên tục mà không có cơ chế đồng bộ phiên bản; cùng một event có thể đi tới những nhánh khác nhau chỉ vì worker cập nhật rule ở thời điểm khác nhau.

## 6. Java 17: router theo khóa, loại và điều kiện

Ví dụ sau xây dựng router cho event đơn hàng. Mỗi event được đưa tới đúng một route theo thứ tự ưu tiên: kiểm tra hợp lệ, kiểm duyệt rủi ro, loại event và cuối cùng là fallback.

~~~java
import java.util.List;
import java.util.Map;
import java.util.function.Consumer;

public class DynamicRouter {
    enum EventType {
        PAYMENT, SHIPPING, SUPPORT, UNKNOWN
    }

    enum Route {
        REJECTED, MANUAL_REVIEW, PAYMENT, SHIPPING, SUPPORT, DEFAULT
    }

    record Event(
        String eventId,
        String tenantId,
        String aggregateKey,
        EventType type,
        long amount,
        boolean highRisk
    ) {}

    static Route chooseRoute(Event event) {
        if (event == null) {
            throw new IllegalArgumentException("Event is required");
        }
        if (event.eventId() == null || event.type() == null || event.amount() < 0) {
            return Route.REJECTED;
        }
        if (event.highRisk() || event.amount() >= 100_000) {
            return Route.MANUAL_REVIEW;
        }

        return switch (event.type()) {
            case PAYMENT -> Route.PAYMENT;
            case SHIPPING -> Route.SHIPPING;
            case SUPPORT -> Route.SUPPORT;
            case UNKNOWN -> Route.DEFAULT;
        };
    }

    static void dispatch(
            Event event,
            Map<Route, Consumer<Event>> handlers) {
        Route route = chooseRoute(event);
        Consumer<Event> handler = handlers.get(route);

        if (handler == null) {
            throw new IllegalStateException("No handler for " + route);
        }
        handler.accept(event);
    }

    public static void main(String[] args) {
        Map<Route, Consumer<Event>> handlers = Map.of(
            Route.REJECTED, e -> System.out.println("Reject: " + e.eventId()),
            Route.MANUAL_REVIEW, e -> System.out.println("Review: " + e.eventId()),
            Route.PAYMENT, e -> System.out.println("Payment: " + e.eventId()),
            Route.SHIPPING, e -> System.out.println("Shipping: " + e.eventId()),
            Route.SUPPORT, e -> System.out.println("Support: " + e.eventId()),
            Route.DEFAULT, e -> System.out.println("Default: " + e.eventId())
        );

        List<Event> events = List.of(
            new Event("E-01", "T-1", "ACC-1", EventType.PAYMENT, 500, false),
            new Event("E-02", "T-1", "ACC-2", EventType.PAYMENT, 150_000, false),
            new Event("E-03", "T-2", "ORD-9", EventType.SHIPPING, 0, false),
            new Event("E-04", "T-2", "CUS-5", EventType.SUPPORT, 0, false)
        );

        events.forEach(event -> dispatch(event, handlers));
    }
}
~~~

Kết quả định tuyến:

~~~text
Payment: E-01
Review: E-02
Shipping: E-03
Support: E-04
~~~

### 6.1. Đọc ví dụ theo ngữ nghĩa dataflow

- chooseRoute là hàm quyết định tuyến; thứ tự điều kiện xác định ưu tiên.
- dispatch chuyển event tới handler tương ứng.
- handlers là bảng ánh xạ route tới consumer đã đăng ký.
- Hàm partitionFor ở mục 3 minh họa cách định tuyến theo khóa; đó là quyết định phân vùng riêng, có thể chạy trước hoặc sau phân loại nghiệp vụ tùy kiến trúc.

Ví dụ xử lý đồng bộ và chạy trên một thread gọi forEach. Nó chưa mô tả broker, partition, retry, trạng thái bền vững hay backpressure. Trong hệ thống thật, handler có thể là task bất đồng bộ, publisher hoặc queue riêng.

## 7. Định tuyến bất đồng bộ với Reactor

Khi mỗi nhánh trả về kết quả bất đồng bộ, router có thể chọn publisher/handler theo từng event. Ví dụ sau dùng Project Reactor; Flux và Mono cần dependency Reactor, không thuộc Java SE.

~~~java
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;

public class DynamicRoutingExample {
    enum EventType { PAYMENT, SHIPPING, SUPPORT }

    record Event(String id, EventType type) {}
    record Receipt(String eventId, String status) {}

    static Mono<Receipt> processPayment(Event event) {
        return Mono.just(new Receipt(event.id(), "PAYMENT_DONE"));
    }

    static Mono<Receipt> processShipping(Event event) {
        return Mono.just(new Receipt(event.id(), "SHIPPING_DONE"));
    }

    static Mono<Receipt> processSupport(Event event) {
        return Mono.just(new Receipt(event.id(), "SUPPORT_ACCEPTED"));
    }

    static Mono<Receipt> route(Event event) {
        return switch (event.type()) {
            case PAYMENT -> processPayment(event);
            case SHIPPING -> processShipping(event);
            case SUPPORT -> processSupport(event);
        };
    }

    public static void main(String[] args) {
        Flux<Event> source = Flux.just(
            new Event("E-1", EventType.PAYMENT),
            new Event("E-2", EventType.SHIPPING),
            new Event("E-3", EventType.SUPPORT)
        );

        Flux<Receipt> results = source.flatMap(DynamicRoutingExample::route);
        results.subscribe(System.out::println);
    }
}
~~~

Ở đây, flatMap nối publisher con trả về từ route(event) vào luồng kết quả. Nhiều nhánh có thể xử lý đồng thời; kết quả có thể phát theo thứ tự hoàn tất thay vì thứ tự đầu vào.

Nếu cần giữ thứ tự phát kết quả theo nguồn, có thể cân nhắc concatMap (xử lý tuần tự) hoặc flatMapSequential (đăng ký inner publisher đồng thời nhưng giữ thứ tự phát kết quả theo nguồn), tùy yêu cầu và thư viện. Các lựa chọn có ảnh hưởng tới throughput và bộ nhớ.

### 7.1. Giới hạn concurrency và lỗi từng nhánh

flatMap có overload cho phép giới hạn concurrency và prefetch. Trong hệ thống tải lớn, cần tránh tạo quá nhiều request đồng thời tới một dịch vụ downstream.

Ngoài ra, lỗi của một inner publisher có thể làm luồng kết quả thất bại theo chính sách mặc định. Nếu muốn cô lập lỗi từng event, có thể xử lý lỗi bên trong từng publisher và chuyển thành Receipt lỗi hoặc side output. Phải quyết định rõ lỗi nào được retry, lỗi nào đưa vào DLQ và lỗi nào làm dừng pipeline.

## 8. Định tuyến, thứ tự và trạng thái theo khóa

### 8.1. Thứ tự toàn cục và thứ tự theo key

Định tuyến theo key thường nhằm giữ các event cùng thực thể trên cùng partition. Điều này hỗ trợ thứ tự theo key nếu broker/runtime đảm bảo thứ tự trong partition và producer gửi theo đúng quy tắc.

Nó **không tự tạo thứ tự toàn cục** giữa mọi key. Event ACC-1 và ACC-2 có thể xử lý song song; event của cùng key cũng có thể bị reorder nếu ứng dụng phát bất đồng bộ nhiều request mà không giữ thứ tự.

### 8.2. Stateful processing

Nếu handler duy trì trạng thái theo accountId, router cần đưa mọi event của tài khoản tới nơi quản lý đúng state key. Khi rescale hoặc thay đổi số partition, runtime phải chuyển giao state hoặc truy xuất state store phù hợp.

Một số nguyên tắc:

- Xác định rõ key là định danh nghiệp vụ nào.
- Giữ cùng quy tắc canonicalization của key (ví dụ chữ hoa/thường, khoảng trắng).
- Xác định partitioner ổn định giữa producer và consumer.
- Có chính sách khi key bị thiếu hoặc sai định dạng.
- Không dùng dữ liệu nhạy cảm trực tiếp làm tên partition/log label nếu không cần thiết.

### 8.3. Thay đổi partition và migration

Khi số worker hoặc partition thay đổi, cùng key có thể được gán tới worker mới. Nếu state chỉ nằm trong RAM worker cũ, event mới có thể tới nơi không có trạng thái cần thiết.

Cần có một trong các cơ chế:

- State store dùng chung hoặc có khả năng truy xuất theo key.
- Checkpoint và restore khi rescale.
- Handoff có kiểm soát để chuyển state.
- Drain partition cũ trước khi chuyển tuyến.
- Version/epoch để phân biệt dữ liệu trước và sau tái cấu hình.

## 9. Backpressure và tải lệch giữa các nhánh

### 9.1. Một nhánh chậm có thể tích tụ dữ liệu

Sau router, các nhánh có thể có tốc độ xử lý khác nhau:

~~~mermaid
flowchart LR
    S["Source"] --> R["Router"]
    R -->|"fast"| F["Fast handler"]
    R -->|"slow"| L["Slow handler"]
    R -->|"medium"| M["Medium handler"]
~~~

Nếu nhánh slow nhận dữ liệu nhanh hơn khả năng xử lý, queue của nhánh đó có thể tăng liên tục. Tùy kiến trúc, backpressure có thể:

- Lan ngược về router/source, làm chậm cả pipeline.
- Chỉ giới hạn nhánh chậm và buffer dữ liệu.
- Chuyển dữ liệu sang storage bền vững.
- Từ chối hoặc drop dữ liệu theo chính sách được chấp thuận.

Không có lựa chọn nào miễn phí. Nếu một nhánh bắt buộc phải nhận đủ dữ liệu, drop không phải giải pháp đúng; cần giới hạn concurrency, mở rộng handler hoặc dùng buffer bền vững.

### 9.2. Fan-out làm tăng chi phí

Nếu một event được gửi tới nhiều nhánh, hệ thống cần quyết định:

- Mỗi nhánh có nhận bản sao độc lập không?
- Nếu một nhánh lỗi, các nhánh khác có tiếp tục không?
- Có cần đợi tất cả nhánh hoàn tất trước khi xác nhận event không?
- Retry một nhánh có làm phát lại các nhánh đã thành công không?
- Có cần correlation ID để tổng hợp kết quả?

Nếu mỗi nhánh có side effect riêng, cần idempotency theo (eventId, destination) hoặc khóa nghiệp vụ tương đương để tránh thực hiện lặp khi retry.

## 10. Xử lý bản ghi không khớp tuyến và lỗi routing

Một router thực tế cần định nghĩa hành vi cho mọi trường hợp:

| Trường hợp | Chính sách gợi ý |
| --- | --- |
| Key bị thiếu | Reject hoặc route tới nhánh kiểm tra dữ liệu |
| Event type không hỗ trợ | Unknown route/DLQ, ghi nhận schema version |
| Không rule nào khớp | Default route hoặc reject theo nghiệp vụ |
| Nhiều rule cùng khớp | First-match có ưu tiên hoặc fan-out có chủ đích |
| Handler không tồn tại | Fail fast lúc khởi động hoặc route tới lỗi cấu hình |
| Handler timeout | Retry có giới hạn, fallback hoặc DLQ |
| Payload trùng | Dedup/idempotency theo event ID và đích |
| Rule config không hợp lệ | Từ chối rollout, giữ phiên bản đang hoạt động |

Đặc biệt, **default route không nên là nơi âm thầm xử lý mọi dữ liệu lạ** nếu handler mặc định có tác động nghiệp vụ. Nên phân biệt UNKNOWN, REJECTED và DEFAULT_BUSINESS_ROUTE.

## 11. Kiểm thử và quan sát router

### 11.1. Kiểm thử bảng quyết định

Một bộ test tốt nên bao phủ cả nhánh thường và ranh giới điều kiện:

| Input | Điều kiện | Route mong đợi |
| --- | --- | --- |
| Payment, amount 500, risk thấp | Dưới ngưỡng | PAYMENT |
| Payment, amount đúng ngưỡng | Chạm ngưỡng manual | MANUAL_REVIEW |
| Shipping, amount 0 | Loại shipping | SHIPPING |
| Payment, risk cao | Rule rủi ro ưu tiên | MANUAL_REVIEW |
| Event thiếu ID | Không hợp lệ | REJECTED |
| Type chưa hỗ trợ | Không có handler | UNKNOWN/DEFAULT |
| Hai rule cùng khớp | Rule ưu tiên xác định | Route có priority cao |

Kiểm thử cả **giá trị biên** (<, <=, >, >=), key rỗng, type null, tenant lạ và cấu hình rule thay đổi. Nếu router có first-match, test phải chứng minh thứ tự rule thực sự được áp dụng.

### 11.2. Các chỉ số nên theo dõi

- Số event nhận vào và số event được định tuyến theo từng nhánh.
- Số event không khớp rule, bị reject hoặc đưa vào DLQ.
- Queue depth, throughput và latency theo branch/partition.
- Tỷ lệ lỗi, retry, timeout và duplicate.
- Số key nóng hoặc partition có tải lệch.
- Phiên bản routing rule đang áp dụng.

Không nên dùng từng eventId, accountId hay customerId làm label metric có cardinality cao. Đưa ID chi tiết vào log/trace có kiểm soát; metric nên dùng nhãn hữu hạn như route, event type, result và partition.

## 12. Bài tập thực hành

Một pipeline nhận các sự kiện sau:

| Event ID | Type | Account | Amount | Risk |
| --- | --- | --- | ---: | --- |
| E-01 | PAYMENT | A-10 | 500 | LOW |
| E-02 | PAYMENT | A-20 | 150000 | LOW |
| E-03 | SHIPPING | A-10 | 0 | LOW |
| E-04 | PAYMENT | A-30 | 300 | HIGH |
| E-05 | UNKNOWN | A-40 | 100 | LOW |

Chính sách:

1. Event thiếu ID hoặc amount âm → REJECTED.
2. Risk HIGH hoặc amount từ 100000 trở lên → MANUAL_REVIEW.
3. Type PAYMENT → PAYMENT.
4. Type SHIPPING → SHIPPING.
5. Type còn lại → UNKNOWN.

Thực hiện:

1. Xác định route của từng event và giải thích thứ tự ưu tiên.
2. Vẽ đồ thị router với các nhánh REJECTED, MANUAL_REVIEW, PAYMENT, SHIPPING, UNKNOWN.
3. Nếu partition theo accountId, các event nào đi cùng partition về mặt khóa logic?
4. Nếu handler PAYMENT chậm hơn các nhánh khác, nêu ba cách xử lý queue/backpressure.
5. Nếu E-01 được giao lại hai lần, làm sao tránh thực hiện tác động thanh toán trùng?
6. Nếu rule mới đổi ngưỡng manual review từ 100000 thành 50000, cần lưu thông tin nào để replay có thể tái tạo quyết định cũ?
7. Giả sử một event khớp đồng thời rule rủi ro và rule khu vực hạn chế. Chọn first-match hay fan-out? Nêu hệ quả.

### Gợi ý đối chiếu

- E-01 → PAYMENT.
- E-02 → MANUAL_REVIEW vì amount đạt ngưỡng.
- E-03 → SHIPPING.
- E-04 → MANUAL_REVIEW vì risk HIGH.
- E-05 → UNKNOWN.
- Với account partition, E-01 và E-03 cùng key A-10; các event còn lại có key riêng. Partition vật lý cụ thể phụ thuộc partitioner và số partition.
- Có thể giới hạn concurrency/prefetch, mở rộng worker hoặc dùng buffer bền vững; lựa chọn phụ thuộc yêu cầu không mất dữ liệu và độ trễ.
- Dùng event ID và idempotency key ở sink; nếu nhiều nhánh, phạm vi khóa có thể gồm cả destination.
- Gắn ruleVersion/policyVersion vào quyết định hoặc event để replay theo đúng chính sách lịch sử.
- First-match chỉ chọn một nhánh theo priority; fan-out gửi tới nhiều nhánh và cần xử lý độc lập lỗi, retry, dedup.

## 13. Ghi nhớ

- **Dynamic routing** chọn đích dựa trên dữ liệu từng record; nó không nhất thiết thay đổi topology của runtime.
- **Key-based routing** đưa dữ liệu liên quan về cùng partition để hỗ trợ locality và state theo key, nhưng cần xem hot key, rescale và ordering.
- **Type-based routing** dùng loại event/schema để chọn handler; cần xử lý type lạ và version tương thích.
- **Business-rule routing** cần thứ tự ưu tiên, chính sách khi nhiều rule cùng khớp và phiên bản cấu hình rõ ràng.
- **Exclusive routing** chọn một nhánh; **fan-out** gửi tới nhiều nhánh và làm tăng yêu cầu phối hợp, retry và idempotency.
- Backpressure, queue, lỗi handler, DLQ, duplicate và tải lệch đều cần được thiết kế cùng router.
- Muốn replay có thể tái tạo quyết định, hãy lưu đủ key, metadata và phiên bản rule đã áp dụng.

Khi thiết kế router, hãy xác định rõ **đầu vào nào quyết định tuyến, một record được phép tới bao nhiêu đích, rule nào có ưu tiên, và điều gì xảy ra khi không có tuyến phù hợp**. Những quyết định đó tạo nên ngữ nghĩa của luồng động và giúp pipeline vận hành nhất quán khi tải hoặc chính sách thay đổi.
