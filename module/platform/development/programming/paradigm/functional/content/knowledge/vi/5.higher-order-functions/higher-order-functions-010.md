# Tránh che giấu phụ thuộc hoặc làm tuổi thọ dữ liệu kéo dài trong closure

Một *higher-order function* có thể nhận hoặc trả về hàm. Khi một hàm được tạo bên trong phạm vi có các biến xung quanh và tiếp tục dùng những giá trị đó, ta thường gọi nó là **closure**: phần hành vi của hàm gắn với **môi trường mà nó cần để chạy**.

Trong Java 8, lambda và method reference giúp viết closure thuận tiện:

```java
static Predicate<Integer> greaterThan(int threshold) {
    return number -> number > threshold;
}

Predicate<Integer> aboveTen = greaterThan(10);
boolean accepted = aboveTen.test(12); // true
```

`threshold` là tham số của `greaterThan`, nhưng lambda được trả về vẫn có thể dùng giá trị `10` sau khi phương thức tạo lambda đã kết thúc. Khả năng đó hỗ trợ cấu hình bộ lọc, currying, callback và hàm bậc cao. Tuy nhiên, **closure cũng có thể giữ những đối tượng quá lớn hoặc phụ thuộc ẩn quá lâu**, nhất là khi nó được lưu trong event bus, cache, scheduler, `CompletableFuture`, singleton hoặc listener của giao diện.

Một ví dụ dễ bị bỏ qua:

```java
static Consumer<Event> handlerFor(RequestContext request) {
    return event -> {
        if (event.requestId.equals(request.requestId)) {
            System.out.println(request.rawPayload.length);
        }
    };
}
```

`RequestContext` và `Event` là kiểu minh họa. Nếu callback được đăng ký vào một event bus sống suốt ứng dụng, nó có thể giữ **toàn bộ `request`**, kể cả payload lớn, sau khi HTTP request đã kết thúc. Đồng thời, callback đọc dữ liệu của request làm cho những phụ thuộc và độ nhạy cảm dữ liệu **không hiện rõ trong chữ ký `Consumer<Event>`**.

Một thiết kế tốt hơn nếu chỉ cần ID:

```java
static Predicate<Event> forRequestId(String requestId) {
    return event -> requestId.equals(event.requestId);
}
```

Caller trích `requestId` dạng `String` bất biến trong phạm vi ngắn rồi tạo predicate. Những thông tin lớn/nhạy cảm không phải là dependency của predicate này.

Bài học thuộc chương **Hàm bậc cao** trong module **FUNCTIONAL_PROGRAMMING**. Nó nối các khái niệm **hàm thuần, dữ liệu bất biến, closure, hợp thành, lazy evaluation, tác dụng phụ và đánh đổi trong thiết kế Java**. Trọng tâm không phải cấm closure, mà là **chủ động làm rõ cái gì được capture, cái gì sống bao lâu, ai quản lý việc giải phóng callback, và kết quả có phụ thuộc trạng thái thay đổi hay không**.

**Phạm vi:** các ví dụ dùng Java 8+ trừ khi có chú thích. Java lambda không phải hàm thuần một cách tự động; `final` hoặc *effectively final* không biến object được tham chiếu thành bất biến. Những ví dụ về garbage collection (GC) chỉ nói tới **khả năng giữ tham chiếu**, không dự đoán chính xác khi nào GC sẽ thu hồi bộ nhớ. Một chương trình Java 8 hoàn chỉnh ở cuối bài minh họa cách đăng ký/hủy listener và kiểm tra thời hạn một cách xác định, **không dựa vào `System.gc()`**.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Định nghĩa closure và mô tả môi trường capture theo góc nhìn Java lambda.
2. Phân biệt **giá trị biến cục bộ effectively-final** và **trạng thái mutable của object được tham chiếu**.
3. Nhận diện capture ngầm `this`, receiver của bound method reference, collection và request-scoped object.
4. Chỉ ra các **phụ thuộc ẩn** vào clock, global state, locale, repository, environment hoặc callback có side effect.
5. Giải thích khi nào một closure được **đối tượng sống lâu** giữ lại và kéo dài khả năng tồn tại của dữ liệu đã capture.
6. Phân biệt **memory retention**, **memory leak theo hành vi hệ thống**, allocation và rác có thể thu hồi.
7. Thiết kế hàm nhận phụ thuộc tường minh, pure core và imperative shell khi phù hợp.
8. Dùng dữ liệu snapshot bất biến để tránh quan sát trạng thái mutable ngoài ý muốn.
9. Thiết kế API đăng ký callback trả về **subscription/token có thể đóng** để quản lý vòng đời.
10. Nhận diện các vấn đề với `Stream` lười, `Files.lines`, `CompletableFuture`, executor và việc giữ object qua async boundary.
11. Hiểu race, stale state, safe publication và việc callback có thể được thực thi nhiều lần.
12. Kiểm tra closure bằng unit test, tracing vòng đời và công cụ quan sát heap mà không suy đoán GC.
13. Đánh giá trade-off giữa giữ dependency trong closure và truyền dependency vào mỗi lần gọi.
14. Áp dụng checklist để chọn cách capture an toàn trong một hệ thống Java thực tế.

## 1. Closure gồm hành vi và môi trường cần thiết

Khái niệm ở mức hàm:

\[
closure = function\ body + captured\ environment
\]

Đây là **mô hình suy luận**, không buộc mọi JVM phải tạo đúng một object heap hay một field cho mỗi giá trị capture. Trình biên dịch và runtime được phép tối ưu cách thực hiện.

Ví dụ:

```java
static IntUnaryOperator add(int offset) {
    return x -> x + offset;
}

IntUnaryOperator plusFive = add(5);
int answer = plusFive.applyAsInt(7); // 12
```

Hàm được trả về dùng `offset` đã chọn lúc gọi `add(5)`. Lời gọi `plusFive.applyAsInt(7)` không cần đọc lại một biến local đã hết phạm vi từ source; giá trị capture cần thiết vẫn sẵn cho hàm.

### Closure giải quyết bài toán gì?

- **Partial application:** cố định một phần tham số, trả về hàm nhận phần còn lại.
- **Function factory:** tạo bộ lọc/định dạng theo cấu hình.
- **Callback:** gắn hành vi vào sự kiện đến sau.
- **Composition:** ghép các phép biến đổi theo một ngữ cảnh tường minh.
- **Deferred execution:** mô tả công việc rồi thực thi khi cần.

Nhưng deferred execution đặt ra câu hỏi: **môi trường được giữ lại đến khi nào, và có thay đổi giữa hai lần chạy hay không?**

## 2. Biến local được capture: `final` và *effectively final*

Java 8 chỉ cho lambda tham chiếu những **biến local/tham số được capture** khi chúng là `final` hoặc *effectively final*.

Hợp lệ:

```java
int minimum = 10; // Không gán lại sau khi khởi tạo.

Predicate<Integer> isBig =
    n -> n >= minimum;
```

Không hợp lệ:

```java
int minimum = 10;

Predicate<Integer> isBig = n -> n >= minimum;

minimum = 20; // Không biên dịch: minimum không effectively final.
```

`effectively final` nghĩa là biến **có thể không khai báo `final`** nhưng trong code không bị gán lại theo các quy tắc của ngôn ngữ.

### Vì sao giới hạn này hữu ích?

Nó tránh tình huống lambda giữ một biến local trên stack rồi code bên ngoài **gán lại biến ấy** sau khi lambda tồn tại lâu hơn phạm vi tạo ra nó. Nhưng ràng buộc này chỉ áp dụng cho **gán lại biến local**, không kiểm tra **bất biến sâu của object được tham chiếu**.

**Đừng suy ra “mọi dữ liệu trong lambda đều bất biến” từ việc compiler chấp nhận lambda.**

## 3. Capture một reference không phải sao chép nội dung object

Đây là đoạn **biên dịch được**:

```java
List<String> names = new ArrayList<>();
names.add("An");

Supplier<Integer> size = () -> names.size();

names.add("Bình");

System.out.println(size.get()); // 2
```

`names` không bị **gán lại reference**, nên effectively final. Nhưng `ArrayList` là mutable. Lambda giữ khả năng truy cập cùng object đó và `size.get()` quan sát trạng thái mới.

Phân biệt:

| Khái niệm | Điều không đổi | Điều vẫn có thể đổi |
| --- | --- | --- |
| `final List<String> names` | Biến `names` không thể gán reference khác | Nội dung List |
| `() -> names.size()` | Reference captured từ local có thể ổn định | Kết quả `size()` |
| `List.copyOf(...)` | API Java 10+ tạo list không sửa được theo hợp đồng | Phần tử mutable bên trong có thể đổi |
| Defensive copy + wrapper Java 8 | Cấu trúc List tách khỏi nguồn | Các object mutable nếu chia sẻ |
| Immutable value object | Trạng thái quan sát của value object | Phụ thuộc vào thiết kế sâu/ownership |

**Một lambda có type `Supplier<Integer>` không hứa rằng `get()` luôn trả cùng số.** Chữ ký chỉ mô tả kết quả, không mô tả purity, freshness hoặc ownership của dữ liệu.

## 4. Capture giá trị snapshot so với capture reference sống

Muốn lấy **kích thước ở thời điểm tạo closure**:

```java
List<String> names = new ArrayList<>();
names.add("An");

final int sizeAtCreation = names.size();

Supplier<Integer> stableSize = () -> sizeAtCreation;

names.add("Bình");

System.out.println(stableSize.get()); // 1
```

Muốn kích thước **cập nhật theo nguồn**:

```java
Supplier<Integer> liveSize = names::size;

// Sau khi thêm Bình, liveSize.get() = 2.
```

Hai thiết kế khác nhau:

```text
Snapshot:
  value = read(source) tại lúc tạo
  closure -> value

Live:
  closure -> source -> read(source) lúc gọi
```

**Không cách nào luôn đúng hơn.** Dùng snapshot nếu quy tắc cần cùng dữ liệu cho nhiều lần chạy; dùng live access nếu chính sách yêu cầu đọc giá trị hiện tại và quản lý đồng bộ/vòng đời tương ứng.

### Cẩn thận với snapshot nông

```java
List<Order> snapshot = Collections.unmodifiableList(
    new ArrayList<>(orders)
);
```

Cấu trúc List không bị sửa qua wrapper, nhưng nếu `Order` mutable, các phần tử có thể thay đổi. Muốn đảm bảo pure function trên snapshot, **các thành phần lồng cũng phải ổn định theo hợp đồng**.

## 5. Closure có thể che giấu dependency thế nào?

Xét:

```java
static Predicate<Order> readyToShip() {
    return order ->
        order.deadline().isAfter(Instant.now())
        && GlobalSettings.shippingEnabled();
}
```

`Order`, `GlobalSettings` là các kiểu giả định. Chữ ký chỉ cho thấy `Predicate<Order>`, nhưng kết quả phụ thuộc:

- Thời điểm `Instant.now()` được đọc.
- Trạng thái global mutable `GlobalSettings`.
- Trạng thái `Order` nếu mutable.
- Có thể cả side effect hoặc lỗi từ những phương thức được gọi.

Hai lời gọi với cùng `order` có thể cho kết quả khác; predicate **không thuần** chỉ vì nằm trong lambda.

Một thiết kế rõ dependency hơn:

```java
static boolean readyToShip(
    Order order,
    Instant now,
    ShippingPolicy policy
) {
    return policy.enabled()
        && order.deadline().isAfter(now);
}
```

`ShippingPolicy` ở đây được giả định là **value object bất biến**. Shell lấy clock/config theo thời điểm đã định:

```java
Instant now = clock.instant();
ShippingPolicy policy = policySnapshot;

boolean ready = readyToShip(order, now, policy);
```

**Khi dependency có tên trong signature**, test và code review dễ xác định điều kiện tái hiện kết quả hơn.

## 6. Capture không đồng nghĩa phụ thuộc ẩn trong mọi trường hợp

Một function factory:

```java
static Predicate<Integer> atLeast(int minimum) {
    return value -> value >= minimum;
}
```

có dependency `minimum` rõ tại **thời điểm tạo hàm**. Khi caller viết:

```java
Predicate<Integer> adultAge = atLeast(18);
```

ý nghĩa của predicate có thể hoàn toàn rõ ràng và thuần. Không cần đưa `minimum` vào mỗi lời gọi để thỏa một giáo điều “cấm capture”.

So sánh ba thiết kế:

| Cách làm | Dependency được cung cấp | Khi nào phù hợp |
| --- | --- | --- |
| `atLeast(18).test(age)` | Lúc tạo closure | Cấu hình cố định theo vòng đời closure |
| `atLeast(age, minimum)` | Mỗi lời gọi | Quy tắc tùy input/lần tính |
| `this.settings.minimumAge()` | Qua trạng thái receiver | Cần chính sách live, phải nói rõ |
| `GlobalSettings.minimumAge()` | Ẩn trong global | Khó test/kiểm soát, nên hạn chế |

**Điểm cần tránh là dependency quan trọng không được người đọc nhận ra hoặc không có chủ sở hữu vòng đời**, chứ không phải bản thân cú pháp lambda.

## 7. Capture `this`: một tham chiếu có thể kéo theo cả object graph

Trong instance method:

```java
final class Controller {
    private final LargeCache cache;
    private final EventBus bus;

    Controller(LargeCache cache, EventBus bus) {
        this.cache = Objects.requireNonNull(cache);
        this.bus = Objects.requireNonNull(bus);
    }

    void register() {
        bus.subscribe(event -> handle(event));
    }

    void handle(Event event) {
        // xử lý...
    }
}
```

Đây là ví dụ minh họa với các kiểu giả định. Lambda gọi `handle(event)` trên instance hiện tại, tức là có **dependency vào `this`**, dù phần code không viết `this` trực tiếp.

Nếu `bus` sống lâu và giữ listener, quan hệ tham chiếu có thể là:

```text
EventBus -> listener -> Controller (this) -> LargeCache
```

Một `Controller` đã kết thúc request hoặc view đã đóng vẫn **có khả năng reachable** thông qua listener. Dữ liệu của cache có thể bị giữ lâu theo.

### `this` trong lambda khác anonymous class

Trong Java lambda:

```java
Runnable task = () -> System.out.println(this);
```

`this` chỉ instance của lớp bao ngoài. Trong một anonymous inner class, `this` chỉ **instance anonymous class** (có thể dùng `OuterClass.this` để truy cập outer). Khác biệt này quan trọng khi kiểm tra code nào được capture.

### Refactor tránh giữ receiver không cần thiết

Nếu callback chỉ cần một ID:

```java
String controllerId = this.controllerId;

bus.subscribe(event -> controllerId.equals(event.controllerId()));
```

Callback không cần gọi field/method của `this` nữa, vì thế thiết kế này **không yêu cầu capture receiver** như ví dụ đầu. Nhưng vẫn cần **hủy đăng ký listener** nếu event bus là nơi giữ callback; capture ít dữ liệu không thay thế quản lý vòng đời.

## 8. Bound method reference cũng có thể giữ receiver

Một method reference:

```java
Consumer<Event> callback = controller::handle;
```

là **bound receiver reference**: callback gắn với `controller`. Nếu registry giữ callback, registry có thể giữ receiver và những gì receiver tham chiếu.

Phân biệt:

```java
controller::handle
```

với một unbound instance method reference kiểu:

```java
BiConsumer<Controller, Event> callback = Controller::handle;
```

Trong ví dụ, `handle(Event)` là instance method; với unbound reference, **receiver `Controller` được truyền tại lúc gọi**:

```java
callback.accept(controller, event);
```

Không có receiver cụ thể được đóng cố định vào callback ở lúc tạo, tuy người gọi vẫn phải quản lý thời hạn của `controller`.

| Biểu thức | Điều gắn tại lúc tạo | Điều cung cấp khi gọi |
| --- | --- | --- |
| `controller::handle` | `controller` | `Event` |
| `Controller::handle` | Không cố định controller cụ thể | `Controller`, `Event` |
| `event -> controller.handle(event)` | Reference tới `controller` | `Event` |
| `event -> staticHandle(id, event)` | `id` và dữ liệu cần thiết | `Event` |

Đừng cho rằng đổi từ lambda sang method reference sẽ tự giải quyết retention. **Hình dạng phụ thuộc mới là điều cần kiểm tra.**

## 9. Đường đi giữ object: nhìn từ GC root

Một mô hình đơn giản:

```mermaid
flowchart LR
    R["GC root / singleton"] --> B["EventBus hoặc Scheduler"]
    B --> L["Closure / Callback"]
    L --> C["RequestContext"]
    C --> P["Payload lớn"]
    C --> T["Các object phụ thuộc khác"]
```

Khi một object **vẫn reachable từ GC root**, GC không thể thu hồi nó như rác không thể truy cập. Nếu callback được lưu sống lâu, nó có thể làm đường tham chiếu tới request/payload **tồn tại lâu hơn phạm vi nghiệp vụ**.

Những nơi thường giữ callback:

- Listener registry hoặc event bus.
- `ScheduledExecutorService` và các task chưa hủy.
- `CompletableFuture` hoặc chuỗi continuation còn reachable.
- Cache lưu function, supplier hoặc computed result.
- UI component/event handler.
- Retry queue, timer, async dispatcher.
- Một singleton giữ `Predicate`, `Function` hoặc `Consumer` có trạng thái capture.

**Không phải mọi capture là memory leak.** Một closure sống lâu để phục vụ cấu hình lâu dài có thể là đúng. Vấn đề là **dữ liệu được giữ lâu hơn vòng đời dự kiến**, không có giới hạn/điểm giải phóng hoặc tăng không kiểm soát.

## 10. Phân biệt retention, allocation và memory leak

**Allocation** là quá trình tạo object. **Retention** là việc object tiếp tục reachable và được giữ trong bộ nhớ. **Memory leak ở góc nhìn ứng dụng quản lý bộ nhớ** thường là retention ngoài ý muốn khiến bộ nhớ không còn phục vụ công việc cần thiết nhưng vẫn không thể thu hồi theo quan hệ tham chiếu.

Ba tình huống:

```text
A. Tạo 1.000 lambda ngắn hạn, không lưu:
   Có allocation, nhưng nhiều object sớm không reachable.

B. Một listener hợp lệ sống cùng ứng dụng:
   Có retention dài hạn, chưa chắc là leak.

C. Mỗi HTTP request thêm một listener vào singleton,
   không hủy và listener capture request payload:
   Retention tăng theo request, có nguy cơ leak rõ.
```

Đừng suy ra leak chỉ vì heap chứa lambda object. Phải biết **ai giữ callback, vì sao, tăng theo tải hay không, và bao giờ callback được giải phóng**.

### Cách hỏi trong code review

1. Ai tạo callback?
2. Ai lưu callback?
3. Ai được quyền ngừng nhận sự kiện?
4. Có subscription/token hủy đăng ký không?
5. Callback đang capture gì, trực tiếp hoặc qua receiver?
6. Đối tượng được capture có chứa object graph lớn/nhạy cảm không?
7. Nếu task bị hủy, mọi nơi giữ callback có giải phóng đúng không?

## 11. Tuổi thọ closure không nhất thiết bằng phạm vi biến local

Một method:

```java
static Supplier<Integer> makeSupplier(List<String> values) {
    return () -> values.size();
}
```

kết thúc rồi nhưng `Supplier` vẫn có thể được caller giữ:

```java
Supplier<Integer> supplier = makeSupplier(largeList);
```

Đừng suy rằng `values` đã “hết scope” nên đối tượng List tự được thu hồi. **Scope từ source và reachability của object trong runtime là hai khái niệm khác nhau**.

Tuy nhiên không nên đoán rằng JVM luôn cấp phát một closure object trên heap hoặc giữ chính xác một field cho mỗi biến. Compiler/JIT có quyền tối ưu, còn ta cần suy luận theo **khả năng callback truy cập những dữ liệu đó**.

### Một biểu thức tối giản giúp nhìn rõ trách nhiệm

```java
int count = largeList.size();
Supplier<Integer> supplier = () -> count;
```

Nếu chỉ cần **kích thước tại thời điểm tạo**, callback không cần truy cập List lớn. Đây là một thay đổi ngữ nghĩa có chủ đích từ *live count* sang *snapshot count*; chỉ thực hiện khi phù hợp hợp đồng.

## 12. Retained object graph có thể lớn hơn một biến capture

Giả sử request giữ:

```text
RequestContext
    -> UserProfile
    -> avatar bytes
    -> attachments
    -> previousOrders
    -> logger
    -> session
```

Dù lambda chỉ viết:

```java
event -> request.userProfile().id().equals(event.userId())
```

nó có thể cần giữ `request` để truy cập chain đó. Giải pháp không phải “copy mọi thứ” mà là **chọn dữ liệu tối thiểu cần ở lúc callback chạy**:

```java
String userId = request.userProfile().id();

Predicate<Event> isForUser =
    event -> userId.equals(event.userId());
```

Nếu `String` ID có chính sách bảo mật riêng, vẫn cần xem nơi nào được phép giữ và log ID. Dùng ID nhỏ hơn payload không tự bảo đảm tuân thủ quyền riêng tư, nhưng làm dependency và retention dễ kiểm soát.

**Cần đo retained size thực tế khi nghi vấn:** đường tham chiếu từ root, các object bị giữ qua listener và biến động theo thời gian quan trọng hơn kích thước riêng lẻ của lambda.

## 13. Listener registry: sống lâu hơn request có nghĩa gì?

Một event bus có thể là singleton hoặc service ứng dụng. Đăng ký callback:

```java
eventBus.subscribe(event -> {
    if (event.id().equals(request.id())) {
        process(event, request);
    }
});
```

trong mỗi HTTP request có thể tạo **một listener mới**, nhưng không thấy đường hủy đăng ký. Nếu event bus giữ mỗi callback, danh sách listener có thể tăng theo số request, và mỗi callback có thể giữ `request`.

Hình dung:

```text
Request 1 -> tạo listener A -> EventBus giữ A
Request 2 -> tạo listener B -> EventBus giữ B
Request 3 -> tạo listener C -> EventBus giữ C

Kết thúc request:
  HTTP stack không còn giữ request.
  EventBus vẫn có thể giữ listener,
  listener tiếp tục giữ context của request tương ứng.
```

Đây là một dấu hiệu **retention tích lũy**. Cần kiểm tra chức năng thật: có phải listener cần tồn tại sau request? Có giới hạn số listener? Event bus có tự gỡ sau một lần dùng không? Nếu không, đây là một thiết kế có nguy cơ memory leak.

### Quy tắc ownership

Nếu code **đăng ký** callback, nó cần có một cách **xác định ai sẽ hủy** callback.

Một API rõ trách nhiệm:

```java
Subscription subscription =
    eventBus.subscribe(listener);

try {
    doWork();
} finally {
    subscription.close();
}
```

`Subscription` là abstraction minh họa. Cách thực hiện phải phù hợp cả với exception và trường hợp async còn chạy. Trong chương trình hoàn chỉnh ở mục 26, `Subscription` implement `AutoCloseable` để dùng `try-with-resources`.

## 14. Subscription/token: làm vòng đời thành một phần của API

Thay API chỉ trả `void`:

```java
void subscribe(Consumer<Event> callback);
```

có thể dùng:

```java
Subscription subscribe(Consumer<Event> callback);
```

`Subscription` có thể bảo đảm thao tác `close()` **idempotent**:

```text
subscribe:
  Đăng ký callback vào registry.

close lần đầu:
  Gỡ callback từ registry.

close lần sau:
  Không làm gì thêm.
```

Ví dụ:

```java
try (Subscription s = bus.subscribe(listener)) {
    bus.publish(event);
}
// Sự kiện về sau không còn được giao tới listener này.
```

Điều cuối đúng khi bus có hợp đồng hủy đăng ký **sau khi `close` hoàn tất** và không có dispatch đang chạy giữ callback từ trước. Với hệ thống đa luồng, **hủy đăng ký không nhất thiết hủy một callback đã bắt đầu chạy**; cần định nghĩa thread-safety và cancellation riêng.

### Subscription được lưu đâu?

Không nên tạo subscription rồi **bỏ mất reference**:

```java
bus.subscribe(listener); // Nếu chỉ lưu trong bus, ai close?
```

Nếu API trả token, module/component sở hữu listener phải giữ token đến hết vòng đời của chính nó. Trong hệ thống DI, lifecycle của token nên khớp lifecycle request, view, session hoặc service tùy mục đích.

Một listener sống cùng ứng dụng có thể là thiết kế đúng; vẫn phải làm rõ **nó không capture dữ liệu request chỉ nên sống ngắn**.

## 15. Closure factory: đóng gói dependency có chủ đích

Giả sử quy tắc giá cần một tỷ lệ giảm được chốt theo phiên bản chính sách:

```java
static LongUnaryOperator discountWithRate(
    int rateBasisPoints
) {
    if (rateBasisPoints < 0 || rateBasisPoints > 10_000) {
        throw new IllegalArgumentException("Invalid rate");
    }

    return subtotalCents ->
        subtotalCents -
            (subtotalCents * rateBasisPoints) / 10_000;
}
```

Đoạn này minh họa capture `int`. Tuy nhiên **`subtotalCents * rateBasisPoints` có thể tràn `long`**, nên chưa phải logic tiền tệ production hoàn chỉnh; cần arithmetic policy và kiểm tra miền riêng.

Điểm thiết kế là: tỷ lệ `rateBasisPoints` được cung cấp **tại lúc tạo hàm**, không lén đọc một global mutable rate mỗi lần gọi.

```java
LongUnaryOperator promo10 =
    discountWithRate(1_000);
```

Hàm `promo10` là một **snapshot chính sách 10%**. Nếu business muốn rate thay đổi theo ngày, caller phải xác định lúc nào cần tạo function mới, hoặc truyền rate vào mỗi lần tính.

### Chữ ký của hàm trả về không nói hết dependency

`LongUnaryOperator` chỉ nhận một `long` ở lúc gọi. Muốn người đọc biết rate được cố định, tên factory, documentation và kiểu `DiscountPolicy` rõ ràng có thể giúp hơn là lưu một function vô danh.

Một API tốt làm rõ:

```text
createDiscountPolicy(rate, version) -> DiscountPolicy
quote(order, discountPolicy) -> Quote
```

Không cần biến mọi tham số thành global chỉ vì closure cho phép capture.

## 16. Truyền dependency tường minh: pure core, imperative shell

Một luồng điển hình:

```mermaid
flowchart TD
    A["HTTP / Job / UI"] --> B["Shell: đọc clock, DB, config"]
    B --> C["Snapshot input, policy, now"]
    C --> D["Pure core: tính quyết định"]
    D --> E["Decision / Result / Events"]
    E --> F["Shell: ghi DB, log, gửi response"]
```

Ví dụ hàm quyết định:

```java
static boolean shouldExpire(
    Instant deadline,
    Instant now,
    boolean expirationEnabled
) {
    return expirationEnabled
        && !now.isBefore(deadline);
}
```

Caller:

```java
Instant now = clock.instant();
boolean enabled = configSnapshot.expirationEnabled();

boolean expire =
    shouldExpire(deadline, now, enabled);
```

`clock` và `configSnapshot` là dependency của shell; core chỉ nhận giá trị.

Tách này giúp:

- **Tái hiện:** cùng deadline/now/enabled cho cùng quyết định.
- **Kiểm thử:** không cần thay đồng hồ hoặc singleton global.
- **Review:** thấy chính sách thời điểm đọc nằm ở đâu.
- **Quản lý vòng đời:** core không cần giữ `Clock`, repository hoặc request-scoped object lâu hơn cần thiết.

### Không phải mọi dependency có thể biến thành snapshot đơn giản

Nếu quyết định cần **trạng thái mới nhất** từ database, transaction có khóa hoặc quyền truy cập được đánh giá tại thời điểm commit, chụp một snapshot sớm có thể thay semantics. Tách core vẫn hữu ích, nhưng shell phải chịu trách nhiệm freshness, isolation và concurrency.

**Mục tiêu là tường minh hóa dependency và thời điểm quan sát**, không phải thay tất cả dữ liệu sống bằng dữ liệu cũ.

## 17. Khi nào dependency injection tốt hơn capture trực tiếp?

Một class service:

```java
final class QuoteService {
    private final PriceRepository repository;
    private final Clock clock;

    QuoteService(
        PriceRepository repository,
        Clock clock
    ) {
        this.repository =
            Objects.requireNonNull(repository);
        this.clock = Objects.requireNonNull(clock);
    }

    Quote quote(OrderRequest request) {
        // Shell điều phối đọc dữ liệu và thời gian.
        // Core nhận snapshot để tính Quote.
        throw new UnsupportedOperationException(
            "Illustrative boundary"
        );
    }
}
```

Đây là ví dụ về **constructor injection**; các kiểu miền được giả định. DI không tự làm hàm thuần: class vẫn giữ repository/clock và I/O có thể xảy ra. Nhưng DI làm **dependency của service hiện rõ ở constructor**, có lifetime theo scope của service.

So sánh:

```java
Function<OrderRequest, Quote> f =
    request -> globalRepository.calculate(request);
```

Chữ ký không nói rõ repository nào và các phụ thuộc ở đâu; test phải thao tác global hoặc cấu hình môi trường. Cách cấu hình bằng constructor hoặc truyền dependency vào factory thường dễ kiểm tra hơn.

### Không biến một request-scoped object thành singleton dependency

Nếu singleton service giữ `RequestContext` trực tiếp, nó có thể giữ dữ liệu người dùng lâu hơn dự kiến. Dùng interface/provider có scope được DI framework quản lý, hoặc truyền các giá trị cần thiết vào từng lời gọi, **không giả định capture một request vào singleton là an toàn**.

Một nguyên tắc: **lifetime dependency phải tương thích với lifetime của nơi giữ nó**.

## 18. Capture `this` trong UI/event handler

Ví dụ một view:

```java
final class Screen {
    private final byte[] imageBuffer;
    private final EventSource source;

    Screen(byte[] imageBuffer, EventSource source) {
        this.imageBuffer = Objects.requireNonNull(imageBuffer);
        this.source = Objects.requireNonNull(source);
    }

    void onOpen() {
        source.addListener(event -> repaint(event));
    }
}
```

Nếu `source` là global và không gỡ listener, callback có thể giữ `Screen`, kéo theo `imageBuffer`, sau khi màn hình đã đóng. Đây là một mẫu phổ biến của **lifecycle leak**.

Các phương án:

1. `onOpen` tạo subscription, `onClose` hủy subscription.
2. Chỉ capture dữ liệu nhỏ nếu callback không thực sự cần view.
3. Thực hiện kiểm tra event/operation ở một service có lifecycle phù hợp.
4. Dùng weak listener **chỉ khi framework có hợp đồng rõ** và không ảnh hưởng hành vi cần thiết.
5. Nếu view thực sự cần cập nhật khi đã mở, bảo đảm callback không còn chạy hoặc không còn cập nhật view sau đóng, theo API tương ứng.

### WeakReference không phải công cụ thần kỳ

Một callback chỉ giữ `WeakReference<Screen>` có thể tránh giữ mạnh Screen. Nhưng nếu hệ thống **cần bảo đảm callback luôn xử lý sự kiện**, đối tượng được tham chiếu yếu có thể biến mất ngoài dự kiến; đồng thời chính callback vẫn có thể bị giữ trong registry nếu không gỡ.

Một giải pháp lifetime rõ (`Subscription.close`) thường dễ review hơn **dựa hoàn toàn vào thời điểm GC**.

## 19. Một ngữ cảnh request quá lớn dễ bị giữ qua future

Trong ứng dụng async:

```java
CompletableFuture<Report> future =
    CompletableFuture.supplyAsync(() ->
        buildReport(requestContext)
    );
```

Đây là pseudocode với `Report`, `buildReport`, `requestContext` chưa định nghĩa. Lambda cần truy cập `requestContext`, và task/continuation có thể được giữ trong queue hoặc future cho đến khi công việc được thực thi, hoàn tất hoặc được giải phóng theo cơ chế thư viện.

Nếu request chứa `byte[]` lớn hoặc liên kết đến phiên làm việc, callback có thể **kéo dài reachability** của cả object graph. Tương tự, chuỗi:

```java
future.thenApply(report ->
    enrich(report, requestContext)
);
```

có thể gắn một continuation với request context sau khi HTTP call đã kết thúc.

Hướng tốt hơn khi nghiệp vụ chỉ cần ID và snapshot:

```java
String requestId = requestContext.id();
ImmutableReportInput input =
    copyAllowedInput(requestContext);

CompletableFuture<Report> future =
    CompletableFuture.supplyAsync(() ->
        buildReport(input, requestId)
    );
```

`ImmutableReportInput` và `copyAllowedInput` là kiểu/hàm giả định; người thiết kế cần **chọn dữ liệu được phép mang qua async boundary**, không sao chép dữ liệu nhạy cảm vô tội vạ.

### Cancellation không đồng nghĩa giải phóng ngay

`future.cancel(true)` không nên bị hiểu là **bảo đảm task đang chạy lập tức dừng và mọi reference được thả ngay**. Trong `CompletableFuture`, cancellation là một hình thức hoàn tất đặc biệt; tác vụ nền đã bắt đầu không có bảo đảm bị interrupt chỉ vì `mayInterruptIfRunning=true`. Cần quản lý executor, timeout, cancellation token hoặc cooperative stopping theo API cụ thể.

## 20. Closure và resource ownership

Một lỗi nguy hiểm không chỉ là giữ dữ liệu lâu, mà còn **giữ khả năng truy cập một tài nguyên đã đóng**.

Ví dụ:

```java
Supplier<String> reader;

try (BufferedReader br =
         Files.newBufferedReader(path)) {
    reader = () -> br.readLine(); // Không biên dịch:
                                  // readLine() ném IOException.
}

String line = reader.get();
```

Đoạn trên không biên dịch vì `Supplier.get()` không khai báo `throws IOException`; dù có bắt và bọc checked exception, ý định trả supplier ra ngoài khối `try-with-resources` vẫn sai về vòng đời: **reader đã đóng** trước lúc gọi.

Phiên bản có bắt lỗi nhưng vẫn sai lifetime:

```java
Supplier<String> reader;

try (BufferedReader br =
         Files.newBufferedReader(path)) {
    reader = () -> {
        try {
            return br.readLine();
        } catch (IOException ex) {
            throw new UncheckedIOException(ex);
        }
    };
}

// Dùng reader sau đây có thể thất bại vì br đã đóng.
```

Giải pháp: **tiêu thụ tài nguyên trong scope sở hữu nó**, hoặc chuyển ra một snapshot được phép giữ:

```java
List<String> lines;
try (BufferedReader br =
         Files.newBufferedReader(path)) {
    lines = br.lines().collect(Collectors.toList());
}

List<String> snapshot = Collections.unmodifiableList(
    new ArrayList<>(lines)
);
```

`BufferedReader.lines()` là Stream lười; terminal `collect` chạy **bên trong** scope, còn `snapshot` là dữ liệu đã materialize. Khi output lớn, materialize toàn bộ có thể không phù hợp; cần thiết kế streaming API có ownership/close rõ.

## 21. `Files.lines` và Stream lười: ranh giới thời gian đánh giá

Trong Java:

```java
Stream<String> stream =
    Files.lines(path, StandardCharsets.UTF_8);
```

Stream này gắn với nguồn cần đóng. Một pipeline:

```java
Stream<Integer> numbers = stream
    .map(String::trim)
    .map(Integer::parseInt);
```

chưa thực sự đọc/parse hết dữ liệu cho đến khi terminal operation chạy. Nếu trả Stream ra ngoài, caller phải biết **ai chịu trách nhiệm đóng**.

Mẫu an toàn khi muốn tính ngay:

```java
List<Integer> numbers;
try (Stream<String> lines =
         Files.lines(path, StandardCharsets.UTF_8)) {
    numbers = lines
        .map(String::trim)
        .map(Integer::parseInt)
        .collect(Collectors.toList());
}
```

Với input sai, `Integer.parseInt` có thể ném lỗi **khi terminal chạy**, không phải khi dựng lambda. `try-with-resources` vẫn giúp đóng file kể cả khi lỗi.

### Closure trong pipeline có thể giữ thứ khác ngoài file

Ví dụ:

```java
BigLookupTable table = ...;

Stream<Result> results = source.stream()
    .map(item -> transform(item, table));
```

Pipeline được giữ lâu có thể giữ `table` qua mapper đã capture, kể cả khi chưa chạy. `Result`, `BigLookupTable` và `transform` là kiểu giả định.

Điều này nhắc rằng **lazy evaluation thay đổi thời điểm và độ dài vòng đời của dependency**: hãy xem pipeline được lưu ở đâu, khi nào terminal chạy và ai sở hữu resource/memory.

## 22. Scheduler và callback lặp lại: lifetime có thể vô hạn

Một task hẹn giờ:

```java
ScheduledFuture<?> task =
    scheduler.scheduleAtFixedRate(
        () -> refreshDashboard(dashboard),
        0,
        5,
        TimeUnit.SECONDS
    );
```

`refreshDashboard` và `dashboard` là thành phần minh họa. Lambda cần tham chiếu tới `dashboard`, và scheduler có thể giữ tác vụ theo lịch lặp lại. Nếu màn hình đóng mà task không được dừng, dashboard và các object bên trong có thể tiếp tục reachable.

Cách quản lý:

```java
task.cancel(false);
```

khi màn hình ngừng hoạt động. `cancel(false)` cố hủy các lần chạy chưa bắt đầu, **không dừng ngay một lần chạy đang diễn ra**. Nếu cần shutdown scheduler do chính component tạo ra, phải xác định ownership; nếu scheduler là hạ tầng dùng chung, component thường chỉ hủy task của mình, **không tự shutdown executor chung**.

### `ScheduledThreadPoolExecutor` và việc giữ task đã cancel

Một số executor có cơ chế giữ task bị hủy trong queue tới lúc được lấy ra hoặc dọn, tùy chính sách. Trong JDK có `ScheduledThreadPoolExecutor.setRemoveOnCancelPolicy(true)` để yêu cầu **loại task bị hủy khỏi queue khi cancel**, giúp giảm khả năng retention của task bị hủy còn chờ lâu.

Không nên khái quát rằng một lời gọi `cancel` luôn giải phóng callback ngay: còn có reference trong application, executor queue, tác vụ đang chạy và những cơ chế nội bộ khác.

### Retry và tác vụ tự đăng ký lại

Nếu callback gặp lỗi rồi tự schedule lại chính nó, phải có:

- Giới hạn số lần retry.
- Backoff/timeout.
- Cancellation path.
- Giới hạn hàng đợi.
- Idempotency nếu có I/O.
- Tránh capture toàn bộ request từ một retry sống nhiều giờ.

**Một closure có logic đúng nhưng vòng đời không giới hạn vẫn có thể gây sự cố vận hành.**

## 23. Concurrency: captured reference có thể trỏ tới object đang đổi

Ví dụ:

```java
List<Integer> shared = new ArrayList<>();

Runnable task = () -> {
    for (Integer n : shared) {
        process(n);
    }
};
```

`process` là hàm giả định. Nếu thread khác sửa `shared` trong lúc task đọc, hành vi có thể sai, thiếu phần tử hoặc gặp `ConcurrentModificationException` tùy cấu trúc và lịch thực thi. Exception này **không được bảo đảm** trong mọi race; không phải cơ chế thread-safety.

Một local captured reference effectively final **không tạo ra happens-before cho mọi mutation tiếp theo**.

### Snapshot tách trạng thái

```java
List<Integer> snapshot =
    Collections.unmodifiableList(
        new ArrayList<>(shared)
    );

Runnable task = () -> {
    for (Integer n : snapshot) {
        process(n);
    }
};
```

Đoạn này tạo snapshot cấu trúc; với `Integer` bất biến, dữ liệu phù hợp hơn để truyền cho tác vụ. Nhưng **thời điểm tạo copy** cần được đồng bộ nếu source đang bị sửa đồng thời; copy một `ArrayList` đang mutate không tự an toàn.

### `AtomicInteger` khác pure function

```java
AtomicInteger counter = new AtomicInteger();

Runnable task = () -> counter.incrementAndGet();
```

Cách này xử lý **một số thao tác nguyên tử** trên counter, nhưng closure vẫn **có side effect**, và kết quả phụ thuộc số lần thực thi/thứ tự scheduling.

Một accumulator an toàn ở cấp nguyên tử cũng không bảo đảm nghiệp vụ phức tạp đúng: ví dụ cập nhật `balance` và `version` riêng rẽ cần hợp đồng nhất quán cho cả cặp.

## 24. Phân biệt captured snapshot và live field trên receiver

Trong instance:

```java
final class SettingsHolder {
    private volatile int threshold = 10;

    IntPredicate snapshotPredicate() {
        final int snapshot = threshold;
        return value -> value >= snapshot;
    }

    IntPredicate livePredicate() {
        return value -> value >= this.threshold;
    }

    void setThreshold(int value) {
        threshold = value;
    }
}
```

Hai predicate có semantics khác nhau:

```text
snapshotPredicate():
  Đọc threshold một lần khi tạo lambda.
  Những lời gọi sau dùng cùng số captured.

livePredicate():
  Giữ this và đọc threshold lúc mỗi lần gọi.
  Nếu threshold thay đổi, kết quả có thể đổi.
```

`volatile` trong ví dụ bảo đảm các ràng buộc visibility theo Java Memory Model với field `threshold`, nhưng **không làm livePredicate thuần** và không giải quyết mọi invariant liên field.

### Rủi ro stale policy

Giữ snapshot lâu có thể dùng **chính sách cũ** sau khi cấu hình được cập nhật. Điều đó có thể là đúng nếu một batch cần cùng policy version xuyên suốt, hoặc sai nếu hệ thống cam kết cập nhật quy tắc ngay.

Cách thiết kế: đặt tên rõ **`snapshotPolicy`**, **`livePolicy`** hoặc truyền policy version tường minh. Đồng thời giới hạn cache/callback lifetime theo điều kiện mới.

## 25. Logging, bảo mật và dữ liệu nhạy cảm trong closure

Một listener giữ toàn bộ `RequestContext` có thể làm dữ liệu khách hàng tồn tại lâu hơn nhu cầu xử lý. Ngay cả khi không có vấn đề heap, callback có thể **vô ý log nội dung nhạy cảm**:

```java
bus.subscribe(event ->
    logger.debug("request={}", requestContext)
);
```

Đây là ví dụ anti-pattern với các kiểu giả định. `toString()` của context có thể chứa token, email, địa chỉ, payload hoặc các trường riêng tư.

Một cách rõ hơn:

```java
final String correlationId =
    requestContext.correlationId();

bus.subscribe(event ->
    logger.debug(
        "eventType={}, correlationId={}",
        event.type(),
        correlationId
    )
);
```

Nhưng **correlation ID cũng cần chính sách lưu trữ/truy cập**, không tự nhiên là dữ liệu vô hại. Cần hỏi liệu callback có phải sống lâu đến khi sự kiện ấy xảy ra, và hủy listener sau khi hoàn tất hay không.

### Callback audit không nên phụ thuộc ngầm vào Stream lazy

```java
long count = events.stream()
    .map(e -> {
        audit.record(e); // Side effect
        return e;
    })
    .count();
```

Với một số pipeline/nguồn, Stream có thể tối ưu `count()` mà **không thực thi mapper** khi kích thước đã biết. Do đó không thể dùng mapper/`peek` làm nơi phát sinh audit bắt buộc.

Nếu audit phải xảy ra đúng một lần, dùng một **shell điều phối tường minh** với thứ tự và error handling đã xác định. Lambda không tự tạo cam kết exactly-once.

## 26. Chương trình Java 8 tự chứa: quản lý closure và listener đúng vòng đời

Chương trình dưới đây kết hợp ba bài học:

1. **Capture tối thiểu**: handler dùng một request ID dạng `String`, không giữ cả request payload.
2. **Đăng ký có ownership**: `subscribe` trả `Subscription` có thể `close`; `try-with-resources` hủy đăng ký ngay cả khi thân khối có lỗi.
3. **Phân biệt snapshot và live closure**: một predicate chụp threshold khi tạo, một predicate đọc threshold qua `this` ở mỗi lần chạy.

Không dùng `System.gc()`, `WeakReference` hoặc đo thời điểm thu hồi heap để khẳng định leak. Test **đếm listener và đếm sự kiện xử lý**: đây là những hành vi có thể kiểm chứng xác định.

Lưu nguyên chương trình thành `ClosureLifetimeDemo.java`, dùng JDK 8+:

```text
javac ClosureLifetimeDemo.java
java ClosureLifetimeDemo
```

```java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;
import java.util.Objects;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.function.Consumer;
import java.util.function.IntPredicate;
import java.util.function.Predicate;
import java.util.function.Supplier;

public final class ClosureLifetimeDemo {

    // Input là value object, không có setter.
    static final class Event {
        final String requestId;
        final int amountCents;

        Event(String requestId, int amountCents) {
            this.requestId = Objects.requireNonNull(
                requestId, "requestId"
            );
            this.amountCents = amountCents;
        }
    }

    // Mô phỏng request chứa payload lớn.
    // Byte array là mutable; không truyền cả request
    // vào callback có vòng đời dài.
    static final class RequestContext {
        final String requestId;
        final byte[] rawPayload;

        RequestContext(String requestId, byte[] payload) {
            this.requestId = Objects.requireNonNull(
                requestId, "requestId"
            );
            this.rawPayload = Objects.requireNonNull(
                payload, "payload"
            );
        }
    }

    // Demo single-threaded; không dùng làm bus đa luồng.
    static final class EventBus {
        private final List<Consumer<Event>> listeners =
            new ArrayList<>();

        Subscription subscribe(Consumer<Event> listener) {
            Objects.requireNonNull(listener, "listener");
            listeners.add(listener);
            return new Subscription(this, listener);
        }

        void unsubscribe(Consumer<Event> listener) {
            // So reference identity để xóa đúng callback
            // đã đăng ký, không nhầm hai callback khác.
            for (int i = 0; i < listeners.size(); i++) {
                if (listeners.get(i) == listener) {
                    listeners.remove(i);
                    return;
                }
            }
        }

        void publish(Event event) {
            Objects.requireNonNull(event, "event");
            // Copy danh sách subscription để callback
            // có thể close trong khi dispatch tuần tự.
            List<Consumer<Event>> current =
                new ArrayList<>(listeners);

            for (Consumer<Event> listener : current) {
                listener.accept(event);
            }
        }

        int subscriberCount() {
            return listeners.size();
        }
    }

    // Token hủy đăng ký; close nhiều lần không lỗi.
    static final class Subscription implements AutoCloseable {
        private EventBus owner;
        private Consumer<Event> listener;
        private boolean closed;

        Subscription(
            EventBus owner,
            Consumer<Event> listener
        ) {
            this.owner = Objects.requireNonNull(owner);
            this.listener = Objects.requireNonNull(listener);
        }

        @Override
        public void close() {
            if (closed) {
                return;
            }
            closed = true;

            EventBus oldOwner = owner;
            Consumer<Event> oldListener = listener;

            // Thả reference để token đóng không tiếp tục
            // giữ bus và callback lâu hơn cần thiết.
            owner = null;
            listener = null;

            oldOwner.unsubscribe(oldListener);
        }
    }

    static Predicate<Event> forRequest(
        String expectedRequestId
    ) {
        String id = Objects.requireNonNull(
            expectedRequestId,
            "expectedRequestId"
        );
        return event -> id.equals(event.requestId);
    }

    static Predicate<Event> amountAtLeast(int minimum) {
        return event -> event.amountCents >= minimum;
    }

    // Hàm thuần, nhận mọi giá trị quyết định.
    static boolean shouldProcess(
        Event event,
        String requestId,
        int minimumAmountCents
    ) {
        return requestId.equals(event.requestId)
            && event.amountCents >= minimumAmountCents;
    }

    static final class ThresholdSettings {
        // Volatile để minh họa visibility của một field.
        private volatile int minimum;

        ThresholdSettings(int minimum) {
            this.minimum = minimum;
        }

        // Capture số đã đọc lúc tạo predicate.
        IntPredicate snapshotPredicate() {
            final int atCreation = minimum;
            return value -> value >= atCreation;
        }

        // Capture this; đọc field ở lúc gọi predicate.
        IntPredicate livePredicate() {
            return value -> value >= this.minimum;
        }

        void changeMinimum(int newMinimum) {
            minimum = newMinimum;
        }
    }

    static void check(boolean condition, String message) {
        if (!condition) {
            throw new AssertionError(message);
        }
    }

    public static void main(String[] args) {
        EventBus bus = new EventBus();

        // Mô phỏng payload của request: không muốn
        // một listener lâu dài giữ toàn bộ request.
        RequestContext request = new RequestContext(
            "REQ-42",
            new byte[64 * 1024]
        );

        // Trích dữ liệu tối thiểu.
        final String requestId = request.requestId;
        final int minimumAmount = 100;

        // Hai factory thuần tạo predicate có
        // dependency rõ tại thời điểm cấu hình.
        Predicate<Event> forThisRequest =
            forRequest(requestId)
                .and(amountAtLeast(minimumAmount));

        AtomicInteger processed = new AtomicInteger();

        // Listener ngắn hạn, có token để hủy.
        try (Subscription subscription =
                 bus.subscribe(event -> {
                     if (forThisRequest.test(event)) {
                         // Side effect chỉ dành cho demo/test.
                         processed.incrementAndGet();
                     }
                 })) {

            check(bus.subscriberCount() == 1,
                "Expected one registered listener");

            bus.publish(new Event("REQ-42", 150));
            bus.publish(new Event("OTHER", 150));
            bus.publish(new Event("REQ-42", 50));

            check(processed.get() == 1,
                "Only one event should match");

            check(shouldProcess(
                new Event("REQ-42", 150),
                requestId,
                minimumAmount
            ), "Explicit pure decision disagreed");
        }

        // Sau khi try-with-resources kết thúc,
        // bus không còn giữ callback.
        check(bus.subscriberCount() == 0,
            "Subscription was not released");

        bus.publish(new Event("REQ-42", 200));
        check(processed.get() == 1,
            "Closed listener must not receive new events");

        // Capture reference sống vs capture snapshot.
        List<String> names =
            new ArrayList<>(Arrays.asList("An"));

        Supplier<Integer> liveSize = names::size;
        final int snapshotSize = names.size();
        Supplier<Integer> stableSize = () -> snapshotSize;

        names.add("Bình");

        check(liveSize.get() == 2,
            "Live supplier must see mutation");
        check(stableSize.get() == 1,
            "Snapshot supplier must remain stable");

        ThresholdSettings settings =
            new ThresholdSettings(10);

        IntPredicate snapshotThreshold =
            settings.snapshotPredicate();
        IntPredicate liveThreshold =
            settings.livePredicate();

        settings.changeMinimum(20);

        check(snapshotThreshold.test(15),
            "Snapshot should use old minimum 10");
        check(!liveThreshold.test(15),
            "Live should use new minimum 20");

        // request còn là local variable trong main,
        // nhưng listener không capture request object.
        check(request.rawPayload.length == 64 * 1024,
            "Unexpected request payload size");

        System.out.println("Listener count: "
            + bus.subscriberCount());
        System.out.println("Processed: "
            + processed.get());
        System.out.println("Live size: "
            + liveSize.get());
        System.out.println("Snapshot size: "
            + stableSize.get());
        System.out.println(
            "Closure lifetime checks passed"
        );
    }
}
```

Kết quả dự kiến:

```text
Listener count: 0
Processed: 1
Live size: 2
Snapshot size: 1
Closure lifetime checks passed
```

### Những gì chương trình thực sự chứng minh

- Khi `Subscription.close()` hoàn tất, registry **không còn** chứa listener trong bus single-threaded này.
- Sự kiện phát hành sau khi close không làm tăng `processed`.
- Hai predicate `snapshotThreshold` và `liveThreshold` cố ý quan sát policy khác nhau sau cập nhật.
- Một supplier giữ `List` mutable có thể thấy dữ liệu mới; supplier giữ số đã chụp không thay đổi.
- Predicate xử lý sự kiện nhận dependency ID và ngưỡng tối thiểu **qua factory rõ ràng**.

### Những gì chương trình không chứng minh

- Không chứng minh toàn bộ object graph đã được GC thu hồi tại thời điểm nào.
- Không kiểm tra latency, heap size hay bộ gom rác cụ thể.
- Không chứng minh bus thread-safe; nó được mô tả rõ **single-threaded**.
- Không tự bảo đảm callback in-flight trên một event bus đa luồng dừng ngay khi close.
- Không chứng minh bảo mật cho mọi `requestId` hoặc mọi dữ liệu capture.
- Không hứa rằng compiler tạo đúng một closure object cho từng lambda.

**Tư duy đúng:** test cơ chế lifetime theo **quyền sở hữu và hành vi quan sát được**, sau đó dùng heap profiler khi cần xác minh retention thật trong ứng dụng.

## 27. Phân tích code của bài lab: closure nào giữ object nào?

Xem những biểu thức chính:

| Biểu thức | Dữ liệu cần dùng | Tuổi thọ được quyết định bởi |
| --- | --- | --- |
| `forRequest(requestId)` | `String requestId` | Nơi giữ predicate được trả |
| `amountAtLeast(minimumAmount)` | `int minimumAmount` | Nơi giữ predicate |
| `forRequest(...).and(...)` | Hai predicate thành phần | Nơi giữ predicate tổng hợp |
| `event -> processed.incrementAndGet()` | `AtomicInteger processed` | Nơi giữ event listener |
| `names::size` | Receiver `names` | Nơi giữ supplier |
| `() -> snapshotSize` | Giá trị `int` | Nơi giữ supplier |
| `settings.snapshotPredicate()` | Số minimum lúc tạo | Nơi giữ predicate |
| `settings.livePredicate()` | Receiver `settings` (`this`) | Nơi giữ predicate |

Trong chương trình, listener được bus giữ **chỉ trong khối `try`**, còn supplier/predicate demo được tạo để test ngay trong `main`. Với hệ thống thật, nếu đưa supplier hoặc predicate vào một singleton, cần đánh giá lại vòng đời và retention của chúng.

### Tại sao trong ví dụ vẫn có `AtomicInteger`?

Vì nó là **bộ đếm phục vụ test**, không phải một phần của pure predicate. Callback `Consumer<Event>` có side effect có chủ đích để chứng minh listener có chạy hay không. Phần quyết định nhận/sai event (`forRequest`, `amountAtLeast`, `shouldProcess`) vẫn là phép tính giá trị trên input ổn định.

Không nên gọi **toàn bộ handler** là thuần chỉ vì nó dùng predicate thuần bên trong.

### `Subscription` đóng có thả hết reference không?

Trong demo, `close()` xóa callback khỏi bus và đặt reference trong token về `null`. Nhưng các biến khác (`forThisRequest`, `processed`, v.v.) vẫn có thể sống trong `main`; JVM/GC quyết định reachability thực. Điều bảo đảm từ code là **edge tham chiếu do bus/token sở hữu đã được loại bỏ theo hợp đồng**, không phải một lời hứa GC ngay lập tức.

## 28. Lỗi thiết kế phổ biến: callback được lưu nhưng không có API hủy

Một event bus có API:

```java
void onChange(Consumer<State> listener);
```

nhưng không có `removeListener`, `unsubscribe`, token hoặc scope ownership. Nếu `onChange` chỉ thêm vào một registry sống lâu, caller không thể quản lý vòng đời callback của mình.

Hướng cải tiến API:

```text
Subscription onChange(Consumer<State> listener)
```

hoặc:

```text
void addListener(ListenerId id, Consumer<State> listener)
void removeListener(ListenerId id)
```

Trong API có hủy, cần xem:

- Close có idempotent không?
- Đang dispatch mà close thì sao?
- Callback có thể đăng ký trùng nhiều lần không?
- `close` có cần block tới lúc callback đang chạy xong không?
- Khi lỗi, callback bị hủy hay tiếp tục nhận sự kiện?
- Có leak token hoặc scheduler task ở lớp chủ sở hữu không?

Các quyết định ấy thuộc **hợp đồng concurrency và lifecycle**, không thể giải quyết chỉ bằng cách thay callback từ anonymous class sang lambda.

## 29. Chẩn đoán retention: đo đường tham chiếu thay vì đoán

Khi nghi ngờ closure giữ dữ liệu, hãy thu thập **bằng chứng về object graph**.

Một quy trình điều tra:

1. **Xác định triệu chứng:** heap tăng theo số request, số listener tăng, GC hoạt động nhiều hoặc retained memory không giảm sau khi tác vụ kết thúc.
2. **Dựng kịch bản tái hiện có kiểm soát:** tạo rồi đóng nhiều request/view, không lưu thêm reference ngoài ý muốn trong test harness.
3. **Đo registry size:** số subscriber/task/future đang chờ có tương ứng số tác vụ thực sự còn active?
4. **Chụp thông tin heap** bằng công cụ phù hợp, có quyền truy cập và quy định bảo mật.
5. **Xem đường từ GC root:** root → event bus/executor/cache → callback → object lớn.
6. **Xem retained size/dominator tree:** object nào đang chi phối khả năng thu hồi của object graph?
7. **Tìm lifetime mismatch:** callback sống dài hơn request nào, component nào quên close?
8. **Sửa ownership/capture tối thiểu**, sau đó lặp lại phép đo trong cùng điều kiện tải.
9. **Theo dõi regression** trên môi trường phù hợp thay vì chỉ dựa vào một heap snapshot.

Những công cụ JVM phổ biến có thể hỗ trợ gồm Java Flight Recorder (JFR), heap dumps, Eclipse Memory Analyzer (MAT) hoặc profiler có khả năng xem **reference paths** và **retained size**. Các công cụ và phiên bản JDK có tính năng khác nhau; bài này không yêu cầu chạy tool cụ thể.

### Đừng nhầm shallow size với retained size

Một lambda object có thể có *shallow size* rất nhỏ, nhưng giữ một `RequestContext` dẫn tới `byte[]` lớn hoặc cache. **Retained size** liên quan phần bộ nhớ có thể không được thu hồi khi đường giữ ấy còn tồn tại, không phải chỉ kích thước của lambda.

Ngược lại, nếu `RequestContext` cũng được giữ bởi một phần ứng dụng khác hợp lệ, bỏ reference từ callback chưa chắc làm object được thu hồi: **còn đường giữ khác**. Phải xem reference graph đầy đủ.

### Heap dump có thể chứa dữ liệu riêng tư

Dumps chứa có thể chứa token, payload, dữ liệu cá nhân và các bí mật trong memory. Chỉ thu thập, lưu trữ, chia sẻ và xóa theo chính sách bảo mật phù hợp. Không tải dump production lên dịch vụ công khai chỉ để hỏi nguyên nhân leak.

## 30. Test closure: kiểm chứng dependency và lifecycle riêng

Các nhóm test nên tách:

| Nhóm test | Điều cần khẳng định | Cách tiếp cận |
| --- | --- | --- |
| Capture snapshot | Cùng snapshot cho cùng kết quả | Đổi source sau khi tạo closure |
| Live state | Kết quả đổi theo giá trị hiện tại | Test có cập nhật có chủ đích |
| Hidden dependency | Clock/config/repository không bị đọc ngoài boundary | Dependency injection, test spy |
| Short-circuit | Callback không chạy ở nhánh không cần | Counter chỉ dùng trong test |
| Subscription | `close` gỡ listener và có thể gọi lại | Event bus recorder |
| Failed task | Cleanup vẫn xảy ra khi có exception | `try-with-resources`/`finally` |
| Async boundary | Context cần thiết được truyền đúng | Controlled executor, fake source |
| Concurrency | Không có data race theo hợp đồng | Test đa luồng và phân tích JMM |
| Resource lifecycle | Không dùng resource sau đóng | Test close/ownership |
| Retention | Không còn strong reference từ owner sau close | Kiểm tra registry/reference graph |
| Performance | Số object và retained heap trong giới hạn | Profiler trên tải đại diện |

### Vì sao `WeakReference` và `System.gc()` không phải test nền

Một test kiểu:

```java
WeakReference<Object> weak = new WeakReference<>(value);
value = null;
System.gc();

assert weak.get() == null;
```

không phải phép kiểm chứng lifecycle đáng tin cậy:

- `System.gc()` chỉ là yêu cầu/hint theo môi trường JVM, không bảo đảm thu hồi ngay.
- JIT, reachability, debugger và thời điểm GC có thể ảnh hưởng kết quả.
- Có thể có một reference hợp lệ khác vẫn giữ object.
- Một kết quả `weak.get() != null` không tự xác định lỗi do closure.

**Test chính nên xác minh contract như registry count, task cancellation, close idempotency và không nhận event sau thời điểm được bảo đảm.** Heap profiler giúp phân tích retained graph khi thực tế phát sinh vấn đề.

### Khi dùng counter trong test

Một `AtomicInteger` capture vào callback để đếm số lần chạy là **thiết bị quan sát của test**. Trong core nghiệp vụ, callback đọc clock/DB hoặc mutate global state có thể phá tính thuần và khả năng tái hiện. Không dùng việc một test có side effect để kết luận mọi callback ngoài production cũng nên chứa side effect.

## 31. Quy trình refactor callback để giảm dependency ẩn

Một code review nên viết ra **đường dependency hiện tại**:

```text
Registry (application scope)
  -> callback (đăng ký ở HTTP handler)
  -> RequestContext (request scope)
  -> UserProfile, payload, session, connection
```

Sau đó thực hiện từng bước:

1. **Ghi hợp đồng sự kiện:** handler cần những field nào, trong bao lâu, có chạy sau request không?
2. **Phân tích capture:** trực tiếp dùng `request`, `this`, bound method reference hay static/global state?
3. **Tách quyết định thuần:** `shouldProcess(event, requestId, policy)` thành hàm độc lập nếu phù hợp.
4. **Chọn snapshot tối thiểu:** ID, rule version, timestamp hoặc immutable DTO với data minimization.
5. **Làm dependency hiện rõ:** qua tham số factory, constructor hoặc từng lời gọi.
6. **Quản lý lifetime:** `Subscription`/`AutoCloseable` hoặc registration ID, đặt close tại owner tương ứng.
7. **Tách hiệu ứng:** logging/persist/send ở shell có policy lỗi rõ; không giấu trong predicate.
8. **Kiểm tra async:** callback có thể chạy sau khi request/resource đã đóng không?
9. **Kiểm tra concurrency:** copy snapshot có đúng lúc, thread-safe publication và cancellation được định nghĩa?
10. **Test tương đương quan sát:** cùng trường hợp thành công/lỗi, thứ tự sự kiện, số lần callback và thông tin kết quả.
11. **Đo lại retained memory** trên kịch bản tải đại diện.
12. **Đưa chính sách vào API contract** để người dùng mới không tái tạo leak.

```mermaid
flowchart TD
    A["Callback sống lâu hoặc khó test"] --> B["Liệt kê object/field được dùng"]
    B --> C{"Có giữ this/request/collection lớn?"}
    C -->|Có| D["Trích dữ liệu tối thiểu hoặc immutable snapshot"]
    C -->|Không| E["Xác định phụ thuộc còn ẩn"]
    D --> E
    E --> F["Tách pure predicate / transformer"]
    F --> G{"Callback được registry giữ?"}
    G -->|Có| H["Subscription / lifecycle owner"]
    G -->|Không| I["Kiểm tra async/resource scope"]
    H --> I
    I --> J["Test behavior + retention + concurrency"]
```

### Bảo toàn hành vi là điều kiện

Đổi callback từ đọc **live settings** sang giá trị **snapshot** có thể sửa vấn đề retention nhưng cũng đổi chính sách cấu hình. Nếu business muốn thay đổi ngưỡng thời gian thực, cần giữ thiết kế đọc live có ownership đúng hoặc truyền policy hiện hành tại từng event.

**Không gọi mọi thay đổi capture là refactor bảo toàn hành vi.** Ghi rõ điều gì được giữ nguyên, điều gì được cố ý thay đổi và test cả hai.

## 32. Bảng quyết định: nên capture gì và truyền gì?

| Tình huống | Cách ưu tiên cân nhắc | Rủi ro phải kiểm tra |
| --- | --- | --- |
| Một ngưỡng `int` cố định | Capture scalar khi tạo factory | Chính sách có đổi theo thời gian không? |
| Một ID của request | Capture ID tối thiểu nếu được phép | Privacy, thời hạn callback |
| Toàn bộ HTTP request | Thường không capture vào listener lâu | Retention và dữ liệu nhạy cảm |
| Clock để tính hạn | Đưa `Instant now` vào core | Snapshot vs live time |
| Configuration object mutable | Immutable snapshot hoặc explicit provider | Stale config, race |
| Repository/service | Constructor injection/shell | I/O, lifecycle, transaction |
| Receiver `this` của view | Subscription theo vòng đời view | Giữ view và UI graph |
| `client::send` | Bound receiver với ownership rõ | Giữ client/connection |
| Large collection trong supplier | Capture kết quả cần thiết hoặc snapshot có giới hạn | Memory, freshness |
| Reader/file Stream | Dùng và đóng trong scope | Lazy evaluation sau close |
| Async callback | Truyền immutable input cần thiết | Queue retention, cancellation |
| Scheduled task | Giữ `ScheduledFuture`, cancel khi hết scope | Lặp vô hạn, queue policy |
| `AtomicInteger` trong callback | Chỉ dùng khi side effect thực sự cần | Thread safety ≠ pure |
| Cache của function | Giới hạn entry/lifetime và invalidate | Giữ captured object graph |
| Listener cần chạy đúng một lần | One-shot subscription/close rõ | Duplicate execution, concurrency |

### Ba câu hỏi ưu tiên

**(1) Dependency có thuộc chữ ký hoặc cấu hình factory không?** Nếu không, người đọc có đang phải đoán ngưỡng, clock, repository hoặc global state?

**(2) Callback có được giữ lâu hơn dữ liệu nó sử dụng không?** Nếu có, hãy giảm dữ liệu capture hoặc điều chỉnh lifecycle owner.

**(3) Khi không cần callback nữa, ai thực sự làm cho registry/task không giữ nó?** Một phương thức rỗng `dispose()` không gỡ listener thì chưa giải quyết vấn đề.

Một API rõ `Subscription` và một `Predicate<Event>` thuần thường dễ suy luận hơn một closure âm thầm giữ `RequestContext` lớn trong một singleton.

## 33. Các ngộ nhận và anti-pattern thường gặp

| Ngộ nhận hoặc anti-pattern | Vì sao sai/rủi ro | Cách xử lý |
| --- | --- | --- |
| “Lambda nào cũng thuần.” | Lambda có thể ghi DB, đọc clock, mutate state. | Kiểm tra dependency và side effect. |
| “Effectively final làm List bất biến.” | Chỉ cấm gán lại local reference. | Immutable snapshot/deep ownership. |
| “`this` không ghi ra thì không capture.” | Gọi instance method/field có thể giữ receiver. | Tìm dependency qua `this`, trích field cần dùng. |
| “Method reference không giữ object.” | `client::send` giữ receiver. | Xem bound vs unbound reference. |
| “Hết method tạo lambda thì object được GC.” | Callback có thể escape và giữ reference. | Xem nơi lưu callback. |
| “Lambda nhỏ thì không giữ nhiều bộ nhớ.” | Object graph phía sau reference có thể lớn. | Xem retained size/paths to roots. |
| “Mọi retention đều là leak.” | Cache/listener hợp lệ có thể sống dài có chủ đích. | So lifetime thực với kỳ vọng. |
| “Đổi sang `WeakReference` là giải pháp đủ.” | Callback vẫn ở registry, object có thể biến mất lúc không muốn. | Thiết kế subscription/ownership trước. |
| “`System.gc()` chứng minh listener được thả.” | GC không bảo đảm thu hồi ngay. | Test registry count và heap references. |
| “`close()` hủy mọi callback đang chạy.” | Dispatch có thể đang in-flight. | Nêu hợp đồng đa luồng/cancel rõ. |
| “`CompletableFuture.cancel(true)` chắc chắn interrupt task.” | Không có bảo đảm như vậy cho tác vụ nền CompletableFuture. | Cooperative cancellation/executor policy. |
| “`final` bảo đảm thread-safe.” | Mutable object được share vẫn có data race. | Snapshot, sync và JMM review. |
| “`AtomicInteger` làm callback thuần.” | Increment vẫn đổi shared state. | Giữ effect rõ ở shell/test. |
| “Callback CAS chạy đúng một lần.” | Có thể retry dưới contention. | Pure/idempotent update function. |
| “`Supplier.get()` được cache.” | Supplier thường chạy mỗi lần gọi. | Snapshot hoặc memoization có contract rõ. |
| “`Stream` xử lý ngay khi dựng.” | Intermediate stages thường lazy. | Xác định terminal và resource scope. |
| “`peek` luôn chạy cho audit.” | Short-circuit/optimization có thể bỏ đánh giá. | Audit ở boundary. |
| “Giữ `BufferedReader` trong closure là an toàn.” | Reader có thể đã đóng khi callback chạy. | Dùng tài nguyên trong scope hoặc chuyển snapshot. |
| “Đưa tất cả vào immutable snapshot luôn giữ semantics.” | Có thể chuyển live policy thành policy cũ. | Định nghĩa freshness/version. |
| “DI tự động làm hàm thuần.” | Repository được inject vẫn có I/O. | Tách quyết định thuần khỏi thao tác I/O. |
| “Một log payload lớn giúp debug tốt.” | Có thể rò rỉ dữ liệu nhạy cảm. | Log mã/correlation ID được phép. |
| “Giảm reference capture thì không cần unsubscribe.” | Registry vẫn có thể giữ callback lâu vô hạn. | Thêm lifecycle owner. |
| “Callback chạy thread nào cũng như nhau.” | Thread-local/security/transaction context có thể khác. | Truyền context phù hợp, kiểm tra async. |
| “Test chạy một lần đủ chứng minh không leak.” | Retention tích lũy cần quan sát theo nhiều chu kỳ. | Test lặp lifecycle và profiler. |
| “Closure factory luôn nên giữ service singleton.” | Có thể che phụ thuộc hoặc tạo graph lớn. | Chọn phạm vi cấu hình rõ. |

**Nguyên tắc chung:** closure là công cụ đóng gói ngữ cảnh, không phải cơ chế tự động quản lý lifetime, purity, thread safety hoặc bảo mật.

## 34. Bài tập thực hành có lời giải

### Bài 1. Có biên dịch được không?

```java
int threshold = 10;
Predicate<Integer> p = n -> n > threshold;
threshold = 20;
```

**Lời giải:** Không. `threshold` không *effectively final* vì được gán lại sau khi được capture. Nếu muốn live threshold, phải dùng một trạng thái có ownership và đồng bộ rõ; nếu muốn snapshot, bỏ phép gán lại và tạo factory mới cho cấu hình mới.

### Bài 2. `final List` có đổi nội dung không?

```java
final List<String> data = new ArrayList<>();
Supplier<Integer> size = data::size;
data.add("A");
```

`size.get()` trả gì?

**Lời giải:** `1`. `final` cấm gán reference khác vào biến `data`, không cấm sửa `ArrayList`.

### Bài 3. Snapshot và live khác nhau thế nào?

```java
List<String> data = new ArrayList<>();
int snapshotSize = data.size();

Supplier<Integer> first = () -> snapshotSize;
Supplier<Integer> second = data::size;

data.add("A");
```

**Lời giải:** `first.get()` trả `0`, `second.get()` trả `1`. Chọn theo hợp đồng cần snapshot hay live.

### Bài 4. Lambda trả về giữ được biến local không?

```java
static IntUnaryOperator times(int factor) {
    return n -> n * factor;
}
```

Caller giữ lambda sau khi `times` kết thúc.

**Lời giải:** Có. Lambda cần giá trị `factor` từ môi trường tạo ra. Đây là closure hợp lệ vì tham số không bị gán lại, và không có object lớn bị capture trong ví dụ này.

### Bài 5. Khi nào closure thuần?

```java
static Predicate<Integer> above(int x) {
    return n -> n > x;
}
```

**Lời giải:** Với giá trị số nguyên ổn định, predicate không có side effect và kết quả chỉ phụ thuộc `n` và `x`. Nó có thể được xem là hàm thuần trong mô hình này. Điều đó không tự áp cho mọi lambda khác.

### Bài 6. Vì sao `() -> Instant.now()` không thuần?

**Lời giải:** Cùng lời gọi không tham số tại các thời điểm khác nhau có thể trả khác; có dependency ẩn vào đồng hồ. Đưa `Instant now` vào phép quyết định thuần, đọc clock tại boundary khi phù hợp.

### Bài 7. Capture `this` qua method instance

```java
Runnable r = () -> refresh();
```

được viết trong instance method. Callback có thể giữ gì?

**Lời giải:** Có thể giữ receiver `this` để gọi `refresh()`, kể cả không viết `this.refresh()`. Nếu receiver giữ cache/UI graph, lifetime của chúng có thể bị kéo dài.

### Bài 8. So sánh bound và unbound reference

```java
Consumer<Event> bound = client::send;
BiConsumer<Client, Event> unbound = Client::send;
```

**Lời giải:** `bound` đóng receiver `client` tại lúc tạo; `unbound` cần receiver `Client` tại lúc gọi. `Client`, `Event` và `send` là thành phần minh họa có kiểu phù hợp. Unbound không tự giải quyết thời hạn của client caller truyền vào.

### Bài 9. Registry giữ callback như thế nào?

Một singleton bus lưu mỗi callback vào `ArrayList` và không bao giờ xóa. Mỗi request đăng ký callback capture request.

**Lời giải:** Registry có thể tạo đường strong reference tới request/payload lâu dài, và số listener tăng theo request. Cần API unsubscribe, ownership theo scope và giảm capture dữ liệu thừa.

### Bài 10. Khi `close` thực sự có tác dụng

Một subscription được đóng, số listener từ `1` về `0`; sau đó publish mới không kích hoạt callback.

**Lời giải:** Hai quan sát này xác nhận contract **hủy đăng ký** trong bus tuần tự. Chúng không chứng minh GC đã thu hồi object ngay và không đủ cho guarantee về callback in-flight trong bus đa luồng.

### Bài 11. Vì sao closure có thể giữ payload dù chỉ dùng ID?

```java
event -> event.id().equals(request.id())
```

**Lời giải:** Callback cần `request` để đọc ID. Nếu request giữ payload, request graph có thể được giữ. Tách `String id = request.id()` rồi capture `id` khi chính sách cho phép.

### Bài 12. `WeakReference` có thay unsubscribe được không?

**Lời giải:** Không mặc định. Registry vẫn giữ callback; weak referent có thể bị thu hồi trước khi callback cần chạy, và token/listener có thể vẫn chiếm chỗ. Ưu tiên lifecycle contract rõ.

### Bài 13. Vì sao `System.gc()` không thể là oracle?

**Lời giải:** Không bảo đảm GC chạy/thu hồi theo thời điểm test kỳ vọng. Test số listener, task state và ownership; dùng heap profiler để xác minh đường giữ reference.

### Bài 14. `Supplier` có mặc định memoized không?

```java
Supplier<Integer> s = () -> expensivePure();
s.get();
s.get();
```

**Lời giải:** Không. Lambda có thể gọi `expensivePure` hai lần. Nếu muốn cache, thiết kế snapshot/memoization và policy vòng đời/exception/concurrency rõ. `expensivePure` là hàm giả định.

### Bài 15. Callback đọc trường `volatile`

```java
volatile int threshold;
IntPredicate p = x -> x >= threshold;
```

**Lời giải:** `p` đọc live field mỗi khi chạy, nên có thể đổi kết quả khi field đổi. `volatile` giúp visibility, nhưng không làm predicate thuần.

### Bài 16. Vì sao copy `ArrayList` chưa đủ khi phần tử mutable?

**Lời giải:** Copy List chỉ tách cấu trúc. Nếu phần tử là `MutableOrder`, cả hai list vẫn có thể tham chiếu cùng object và quan sát mutation. Cần deep immutability hoặc ownership phù hợp.

### Bài 17. Scheduler lặp lại có thể giữ view?

```java
scheduler.scheduleAtFixedRate(
    () -> view.repaint(), 0, 1, TimeUnit.SECONDS
);
```

**Lời giải:** Task có thể giữ `view` qua callback trong khi scheduler còn giữ task. Giữ `ScheduledFuture` và cancel theo vòng đời view; shutdown scheduler chỉ khi view sở hữu riêng executor ấy.

### Bài 18. Vì sao `cancel(false)` chưa chắc dừng callback đang chạy?

**Lời giải:** Nó không yêu cầu interrupt một lần chạy đã bắt đầu. Cần hợp đồng cancellation/in-flight, cùng chính sách không gửi side effect lặp lại.

### Bài 19. Tác vụ CompletableFuture bị cancel có chắc interrupt không?

**Lời giải:** Không. `CompletableFuture.cancel(true)` không bảo đảm ngắt worker đang chạy. Quản lý executor, cooperative cancellation và lifecycle của input/continuation riêng.

### Bài 20. `Files.lines` được giữ trong closure sau `try`

**Lời giải:** Nếu terminal chạy sau khi resource đã đóng, đọc có thể thất bại. Tiêu thụ pipeline bên trong `try-with-resources` hoặc thiết kế streaming API truyền ownership rõ. Không trả một stream gắn file từ scope đã đóng.

### Bài 21. Vì sao `peek` không dùng cho audit bắt buộc?

**Lời giải:** Stream lazy, có short-circuit và tối ưu như `count` trên nguồn biết kích thước có thể không chạy mapper/peek. Những side effect cần đảm bảo phải ở tầng điều phối rõ.

### Bài 22. Một callback có `AtomicInteger` là pure không?

**Lời giải:** Không. `incrementAndGet()` thay đổi trạng thái, dù là atomic. `AtomicInteger` chỉ phù hợp làm side effect được kiểm soát hoặc counter quan sát trong test.

### Bài 23. Hai biến được tính ở hai thời điểm

```java
final Instant atCreation = clock.instant();
Supplier<Instant> saved = () -> atCreation;
Supplier<Instant> live = clock::instant;
```

**Lời giải:** `saved.get()` luôn trả cùng `Instant` đã chụp; `live.get()` đọc clock mỗi lần và còn giữ receiver `clock` trong method reference. Hai thiết kế khác về freshness và dependency.

### Bài 24. Callback chạy sau khi HTTP request đã kết thúc

Nó cần token đăng nhập, locale và request body.

**Lời giải:** Xem những dữ liệu nào thực sự cần, được phép chuyển qua async boundary và phải giữ bao lâu. Tránh giữ cả request/session; truyền immutable DTO được phép cùng context tối thiểu, thiết kế authorization/expiry cho nghiệp vụ cụ thể.

### Bài 25. Vì sao DI không bảo đảm pure function?

Một service inject `PriceRepository` rồi lambda gọi `repository.currentPrice`.

**Lời giải:** I/O vẫn xảy ra và giá có thể đổi. DI chỉ làm dependency hiện rõ ở constructor; pure core nên nhận snapshot giá đã đọc khi hợp đồng cho phép.

### Bài 26. Phân biệt allocation và retained memory

Một chương trình tạo nhiều lambda ngắn hạn nhưng không lưu chúng; chương trình khác giữ một callback trong singleton và callback giữ bộ dữ liệu lớn.

**Lời giải:** Trường hợp đầu có thể allocation cao nhưng không nhất thiết retained memory cao. Trường hợp sau có thể retention lớn từ một reference duy nhất. Cần đo từng hiện tượng.

### Bài 27. `close` có bảo đảm gỡ callback đang dispatch không?

**Lời giải:** Trong event bus đa luồng, callback đã được lấy vào một snapshot dispatch có thể tiếp tục chạy. Cần contract synchronization/cancellation rõ, không chỉ đếm registry.

### Bài 28. Vì sao unbounded cache của closure có thể là leak?

Một Map singleton chứa `requestId -> Predicate` cho mọi request, không có expiry/eviction.

**Lời giải:** Map giữ mọi predicate; key, value và captured object graph tiếp tục reachable. Giới hạn cache theo lifecycle, TTL/eviction và tránh giữ request payload không cần thiết.

### Bài 29. Phân tích đường tới GC root

```text
GC root -> singleton -> listener -> Controller -> cache
```

Điểm nào cần sửa?

**Lời giải:** Tìm lý do singleton còn giữ listener; gỡ subscription khi Controller kết thúc scope và giảm capture nếu có thể. Không chỉ sửa cache hoặc yêu cầu GC.

### Bài 30. Từ live policy sang snapshot có bảo toàn hành vi không?

Code cũ đọc `settings.minimum()` tại từng event. Code mới capture `int minimum` khi đăng ký.

**Lời giải:** Không mặc định. Nếu settings có thể đổi và contract yêu cầu hiệu lực ngay, refactor đã đổi behavior. Nếu một session cần policy version cố định, snapshot có thể là quyết định đúng. Phải nêu policy và test.

### Bài 31. Log request context khi xử lý event

Một callback dùng `logger.info("{}", requestContext)` khi request giữ dữ liệu cá nhân.

**Lời giải:** Có thể lưu thông tin nhạy cảm trong log và giữ context lâu. Chỉ log dữ liệu đã được phép và cần thiết; đừng quên hủy callback theo scope.

### Bài 32. Thiết kế một listener đúng vòng đời

Yêu cầu: nhận event của một request trong khối xử lý, ngừng sau khối; không giữ payload.

**Lời giải mẫu:**

```java
final String id = request.requestId();

try (Subscription subscription =
         bus.subscribe(event -> {
             if (id.equals(event.requestId)) {
                 handleMatchingEvent(event);
             }
         })) {
    performWork();
}
```

Ở đây `Subscription`, `Event`, `bus`, `request` và hai method là kiểu/biến minh họa; dùng API tương ứng của chương trình bài lab nếu muốn chạy. `handleMatchingEvent` là side effect ở shell có trách nhiệm quản lý. `try-with-resources` gỡ callback khi thoát khối; nếu callback phải chạy **sau khi khối kết thúc**, phải dùng một scope owner dài hơn được xác định rõ.

## 35. Ma trận kiểm thử chấp nhận

Dùng chương trình `ClosureLifetimeDemo` ở mục 26 làm đường cơ sở. Các test dưới đây tách **hành vi có thể kiểm chứng** khỏi **suy đoán về GC**.

| ID | Kịch bản | Kỳ vọng |
| --- | --- | --- |
| T01 | Tạo bus | `subscriberCount() == 0` |
| T02 | Đăng ký listener | `subscriberCount() == 1` |
| T03 | Event đúng ID, amount ≥ 100 | Counter tăng một |
| T04 | Event khác ID | Counter không tăng |
| T05 | Event đúng ID nhưng amount thấp | Counter không tăng |
| T06 | Thoát `try-with-resources` | Bus không còn listener |
| T07 | Publish event sau khi close | Counter không tăng |
| T08 | Gọi `close()` lần thứ hai | Không có hiệu ứng gỡ trùng hoặc lỗi |
| T09 | Supplier giữ List mutable | Thấy kích thước mới |
| T10 | Supplier capture `snapshotSize` | Giữ số lúc tạo |
| T11 | Đổi minimum từ 10 sang 20 | Snapshot predicate vẫn dùng 10 |
| T12 | Đổi minimum từ 10 sang 20 | Live predicate đọc 20 |
| T13 | Handler dùng ID thay request object | Không cần capture payload |
| T14 | Exception ở thân `try` | Token vẫn được close |
| T15 | Nhiều vòng register/close | Số listener không tăng vô hạn |
| T16 | Async callback sau request | Không đọc resource đã đóng |
| T17 | Copy mutable source khi có concurrency | Có đồng bộ lúc tạo snapshot |
| T18 | Stream gắn file | Terminal chạy trong scope hợp lệ |
| T19 | Scheduled task không còn cần | Được cancel theo lifecycle |
| T20 | Heap retention tăng theo số callback | Có bằng chứng từ reference graph |

T01–T12 được minh họa trực tiếp trong chương trình hoặc có thể bổ sung assertion nhỏ. T14–T20 là **test mở rộng** cho hệ thống thực; không được tuyên bố chương trình demo đã kiểm thử đa luồng, file I/O hoặc GC.

### Kiểm thử cleanup khi có exception

Trong phạm vi class demo:

```java
EventBus extraBus = new EventBus();

try {
    try (Subscription token =
             extraBus.subscribe(event -> { })) {
        check(extraBus.subscriberCount() == 1,
            "Expected active listener");
        throw new IllegalStateException("Simulated failure");
    }
} catch (IllegalStateException expected) {
    // Exception do test cố ý ném.
}

check(extraBus.subscriberCount() == 0,
    "Listener remains after failure");
```

Bài kiểm tra này dựa vào hợp đồng `AutoCloseable`/`try-with-resources`. Nó xác minh rằng cleanup được gọi khi thân khối ném exception, không chứng minh object đã GC.

### Kiểm thử close idempotent

```java
EventBus extraBus = new EventBus();
Subscription subscription =
    extraBus.subscribe(event -> { });

subscription.close();
subscription.close();

check(extraBus.subscriberCount() == 0,
    "Repeated close retained callback");
```

Trong bus đa luồng, idempotency và close/dispatch race còn cần một implementation đồng bộ hoặc lock-free đúng hợp đồng; mẫu demo chỉ single-threaded.

## 36. Checklist đánh giá closure trước khi triển khai

1. **Closure được tạo trong scope nào**: request, job, session, view hay application?
2. **Ai giữ callback** và giữ tới thời điểm nào?
3. **Ai chịu trách nhiệm hủy** callback/subscription?
4. Có token hoặc API **unsubscribe/cancel** rõ ràng không?
5. `close` có idempotent và hoạt động khi gặp exception không?
6. Nếu callback đang chạy, **close** có cam kết gì với in-flight dispatch?
7. Closure capture scalar nào, và các giá trị đó cần snapshot hay live?
8. Có capture ngầm **`this`** qua field hoặc instance method không?
9. Có **bound method reference** giữ receiver không?
10. Có giữ request, UI view, session hoặc controller lớn không?
11. Có giữ `byte[]`, collection, cache hoặc object graph lớn không?
12. Có thể trích **ID hoặc immutable DTO tối thiểu** thay vì giữ context không?
13. `final`/effectively-final có bị hiểu nhầm là deep immutable không?
14. Có dependency ngầm vào clock, global mutable config, locale hoặc environment không?
15. Dependency có thể xuất hiện qua function factory, tham số hoặc constructor không?
16. Có tách được **pure core** khỏi I/O và logging không?
17. Một snapshot policy có trở nên stale theo yêu cầu nghiệp vụ không?
18. Callback có truy cập resource **sau khi close** không?
19. Stream lười có được terminal trong scope hợp lệ không?
20. Future/continuation có giữ request quá hạn không?
21. Task scheduler có cancellation, timeout, backoff và giới hạn queue không?
22. Nếu cancel future, có giả định sai rằng worker đã bị interrupt không?
23. Có data race do capture mutable collection không?
24. Có thread-local/security context bị mất qua async boundary không?
25. Có CAS update callback chứa I/O dễ chạy lại không?
26. `AtomicInteger` có bị nhầm với một hàm thuần không?
27. Có dựa vào callback trong `peek`/`map` cho audit đúng một lần không?
28. Có lưu/log payload hoặc thông tin riêng tư không cần thiết không?
29. Có dùng test **registry count và event delivery** thay vì timing GC không?
30. Khi nghi retention, có xem GC-root paths/retained size không?
31. Có phân biệt **allocation**, **retention hợp lệ** và **leak** không?
32. Có đo bộ nhớ sau nhiều vòng tạo–đóng khi nghi leak tích lũy không?
33. Có bảo toàn kết quả, lỗi, số lần gọi và thứ tự I/O khi đổi capture không?
34. Có nêu rõ ownership của executor, connection, listener và cache không?
35. Có đánh giá cost của defensive copy/snapshot lớn không?
36. Có kế hoạch rollback/quan sát production khi thay lifecycle callback không?

### Ba câu hỏi buộc phải trả lời khi review

```text
Dependency:
    Hàm cần những dữ liệu nào để chạy đúng?

Lifetime:
    Ai giữ callback, khi nào nó không còn cần?

Observability:
    Việc đổi snapshot/capture/unsubscribe có làm
    thay output, side effect, lỗi hoặc freshness?
```

Nếu không thể trả lời, việc viết lambda ngắn hơn **không phải bằng chứng thiết kế đã tốt hơn**.

## 37. Tổng kết: closure tốt cần dependency và vòng đời rõ

Closure là một cơ chế mạnh của hàm bậc cao. Ta có thể tạo `Predicate` cấu hình theo threshold, xây một `Function` nhận một phần tham số cố định, hoặc đăng ký callback chạy khi sự kiện xảy ra. **Không cần tránh closure tuyệt đối**; vấn đề xuất hiện khi dependency khó nhìn thấy, dữ liệu mutable được dùng không có hợp đồng hoặc callback sống lâu hơn những object nó cần.

Bốn nguyên tắc quan trọng:

**Một — nêu rõ dependency.** Nếu phép tính cần thời gian, config, dữ liệu DB hoặc thông tin request, hãy truyền qua **đối số, factory, constructor hoặc snapshot** với thời điểm lấy xác định. Những giá trị nhỏ, bất biến và ổn định có thể được capture an toàn khi hợp đồng cho phép.

**Hai — quản lý ownership.** Event bus, scheduler, future hay cache có thể giữ closure dài hạn. Cần biết **ai đăng ký, ai hủy, khi nào đóng và xử lý callback đang chạy ra sao**. `Subscription`/`AutoCloseable` là cách biểu diễn lifecycle rõ, nhưng không thay thế quy tắc concurrency.

**Ba — kiểm soát object graph.** Capture một reference tới `this`, request hoặc client có thể giữ toàn bộ cache, buffer, session hay UI tree. Capture đúng dữ liệu tối thiểu hoặc một immutable snapshot cần thiết; đừng nhầm *effectively final* với bất biến sâu hoặc thread-safety.

**Bốn — kiểm tra hành vi và memory theo hai trục.** Giảm retention bằng snapshot có thể đổi freshness; giữ live data có thể tạo race. Hãy so kết quả/hiệu ứng theo contract và xem **heap reference paths, retained size, listener count** nếu nghi memory leak. Không dùng thời điểm GC làm phép thử đúng–sai.

**Kết luận:** trước khi tạo một closure, hãy xác định **nó dùng gì, được giữ ở đâu, sống bao lâu và gây những tác dụng phụ nào khi chạy**. Khi những câu hỏi ấy có câu trả lời tường minh, các hàm bậc cao trở thành công cụ thiết kế dễ kiểm chứng: quyết định thuần ở bên trong, ownership của callback và I/O rõ ở ranh giới, dữ liệu bất biến được chia sẻ có trách nhiệm.
