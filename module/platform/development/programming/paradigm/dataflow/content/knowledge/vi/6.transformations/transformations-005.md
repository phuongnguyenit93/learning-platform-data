# Tách dữ liệu thành nhiều nhánh theo điều kiện trong Dataflow

Trong lập trình **dataflow**, một node có thể nhận dữ liệu từ upstream rồi quyết định chuyển dữ liệu sang các nhánh downstream khác nhau. Thay vì cho mọi bản ghi đi qua cùng một chuỗi xử lý, **tách dữ liệu theo điều kiện** (*conditional routing*, *branching* hoặc *demultiplexing*) cho phép mỗi loại dữ liệu đi theo logic phù hợp: đơn hàng bình thường đi thanh toán tự động, đơn giá trị cao đi kiểm duyệt, còn dữ liệu sai đi luồng lỗi.

Bài thuộc chương **Phép biến đổi** của module **DATAFLOW_PROGRAMMING**. Chúng ta sẽ thiết kế phép tách dựa trên đồ thị, quy tắc kích hoạt và hợp đồng dữ liệu, sau đó áp dụng cho pipeline bất đồng bộ với `CompletableFuture` và xử lý luồng với Reactive Streams (`java.util.concurrent.Flow`). Các ví dụ chú trọng kết quả đúng, đường đi rõ ràng, khả năng lập lịch, backpressure và xử lý phân tán.

## 1. Tách theo điều kiện là gì?

**Conditional routing** là phép biến đổi nhận một giá trị hoặc sự kiện đầu vào, tính một hoặc nhiều điều kiện, rồi quyết định **cổng ra hoặc nhánh xử lý** nhận dữ liệu.

Xét sự kiện đơn hàng `OrderCreated` có `orderId`, `amountMinor`, `suspicious`:

```mermaid
flowchart LR
    I["OrderCreated"] --> V["Validate"]
    V --> D{"Chọn tuyến xử lý"}
    D -->|"Hợp lệ, cần kiểm duyệt"| R["Manual Review"]
    D -->|"Hợp lệ, ưu tiên nhanh"| F["Fast Lane"]
    D -->|"Hợp lệ, thông thường"| S["Standard"]
    V -->|"Dữ liệu sai"| E["Reject / Error"]
    R --> O["Kết quả xử lý"]
    F --> O
    S --> O
```

Một sự kiện đi tới node chọn tuyến. Kết quả của điều kiện quyết định nhánh tiếp theo được kích hoạt. Điểm quan trọng:

- **Routing** chọn tuyến dựa trên dữ liệu hoặc trạng thái hiện hành.
- **Branch** là đường đi downstream có hợp đồng và công việc riêng.
- **Predicate/guard** là biểu thức logic quyết định sự kiện thuộc nhánh nào.
- **Default/fallback branch** xử lý trường hợp không khớp quy tắc nào hoặc tình huống được xác định trước.
- **Error branch** nhận dữ liệu không hợp lệ hoặc kết quả lỗi theo chính sách.
- **Merge/join sau branching** là phép biến đổi riêng, có quy tắc ghép cụ thể; nhiều nhánh nối lại bằng mũi tên không có nghĩa chúng tự động chờ nhau.

Cần nhớ rằng có những runtime coi mỗi cạnh là kênh token; runtime khác biểu diễn nhánh bằng task hoặc future. Ý nghĩa logic của phép tách vẫn là **quyết định dữ liệu nào đi tới bước nào**.

### 1.1. Khác với tách một giá trị thành nhiều giá trị

Hai phép biến đổi dễ bị nhầm:

- **Tách tuyến (routing):** một event được đưa đến nhánh `A`, `B` hoặc `C` theo điều kiện.
- **Tách cấu trúc (split/flatMap):** một event được biến đổi thành **nhiều event** (ví dụ tách đơn thành từng dòng hàng), có thể cùng đi trên một kênh.

Một đơn gồm ba mặt hàng có thể được `flatMap` thành ba `OrderItem`, rồi mỗi item được định tuyến đến một nhánh kho vận theo `warehouseId`. Đây là **hai thao tác khác nhau**.

## 2. Phân biệt filter, route, broadcast và partition

Hình dạng đồ thị có thể giống nhau, nhưng ngữ nghĩa phát dữ liệu rất khác.

| Phép biến đổi | Một input có thể tạo ra | Ví dụ |
| --- | --- | --- |
| **Filter** | 0 hoặc 1 output trên một luồng | Bỏ sự kiện không thuộc miền quan tâm |
| **Exclusive route** | Tối đa một nhánh nhận một input | Đơn đi `review` **hoặc** `fast` **hoặc** `standard` |
| **Multicast / broadcast** | Nhiều nhánh cùng nhận một input | Đơn được gửi cho Pricing và Risk |
| **Conditional multicast** | Một tập con nhánh nhận input | Sự kiện lỗi nghiêm trọng gửi Audit **và** Alert |
| **Partition / key routing** | Chọn một partition dựa trên khóa | Cùng `customerId` đi cùng partition |
| **FlatMap** | 0, 1 hoặc nhiều bản ghi đầu ra | Một đơn tách thành các mặt hàng |
| **Merge** | Nhiều input thành một luồng sự kiện | Gộp kết quả `fast` và `standard` |

### 2.1. Exclusive route: mỗi input đúng một nhánh

```mermaid
flowchart LR
    I["Input x"] --> R{"Route(x)"}
    R -->|"A"| A["Branch A"]
    R -->|"B"| B["Branch B"]
    R -->|"C"| C["Branch C"]
```

Nếu hợp đồng yêu cầu **exactly one branch**, hệ thống cần bảo đảm:

1. Có một tuyến được chọn cho mọi input hợp lệ (**exhaustive**).
2. Không phát cùng input sang hai tuyến trong cùng một lần quyết định (**exclusive**).
3. Nếu không nhánh nghiệp vụ nào áp dụng, có tuyến mặc định hoặc lỗi được định nghĩa.

Trong exclusive routing, với `N` event đầu vào đã được xử lý một lần, không drop, không retry trùng, ta kỳ vọng:

\[
N = N_A + N_B + N_C + N_{\mathrm{fallback}}
\]

Đây là **bất biến đếm logic** cho một lần quyết định. Trong hệ phân tán có replay hoặc delivery at-least-once, bộ đếm vật lý có thể lớn hơn `N`; muốn đối chiếu chính xác phải đếm theo khóa sự kiện duy nhất hoặc theo từng lần xử lý.

### 2.2. Conditional multicast: một input có thể đến nhiều nhánh

```text
if (highValue(order)) -> emit(review)
if (needsAudit(order)) -> emit(audit)
```

Nếu đơn vừa có giá trị cao vừa phải audit, nó có thể phát sang **cả hai nhánh**. Điều này đúng với multicast, nhưng vi phạm hợp đồng **exactly one branch**. Số output có thể lớn hơn số input và phải định nghĩa rõ khả năng nhân bản, thứ tự và cách đồng bộ các nhánh.

**Không đánh đồng** “hai điều kiện đều đúng” với “phải chọn một điều kiện thắng”. Quy tắc *first match*, *all matches* hay *best score* cần được công bố rõ trong hợp đồng.

### 2.3. Partition theo khóa khác route nghiệp vụ

`hash(customerId) mod P` có thể dùng để chọn partition khi có `P` worker. Mục tiêu thường là phân phối tải và gom sự kiện cùng khóa, không phải quyết định nghiệp vụ. Trong khi đó, `amountMinor ≥ threshold` chuyển đơn sang `manual-review` vì logic nghiệp vụ.

Trong một hệ thống, ta có thể route theo nghiệp vụ trước, rồi partition theo `orderId` **bên trong** mỗi nhánh để tăng thông lượng.

## 3. Thiết kế predicate và thứ tự ưu tiên

Một **predicate** là hàm nhận một input và trả kết quả boolean hoặc một quyết định phân loại. Ví dụ:

```text
invalid(order)      = id rỗng OR amountMinor < 0
review(order)       = suspicious OR amountMinor >= 1_000_000
fast(order)         = channel == "mobile" AND amountMinor < 100_000
standard(order)     = các đơn hợp lệ còn lại
```

Ở đây `amountMinor` là số nguyên biểu diễn **đơn vị tiền nhỏ nhất** theo hợp đồng. Các ngưỡng chỉ để minh họa, không phải chính sách thanh toán thực tế.

### 3.1. Quy tắc có ưu tiên: first-match

```text
if invalid(order):
    REJECT
else if review(order):
    MANUAL_REVIEW
else if fast(order):
    FAST_LANE
else:
    STANDARD
```

**Thứ tự có ý nghĩa.** Một đơn từ `mobile` có `amountMinor=2_000_000` và `suspicious=false` có thể thỏa điều kiện `fast` về channel nhưng phải đi `MANUAL_REVIEW` vì điều kiện review được kiểm tra trước. Để ví dụ nhất quán, predicate `fast` ở trên còn đòi số tiền nhỏ hơn 100.000.

Khi hai predicate có thể cùng đúng, hãy xác định một trong các cách:

- **Ưu tiên có thứ tự:** kiểm tra từ trên xuống và chọn nhánh đầu tiên khớp.
- **Không cho phép chồng lấn:** xem việc hai predicate cùng đúng là lỗi cấu hình.
- **Phát nhiều nhánh:** cố ý multicast sang mọi nhánh khớp.
- **Dựa trên bảng quyết định:** xác định tổ hợp điều kiện và kết quả trong bảng được kiểm thử.

### 3.2. Bảng quyết định cho ví dụ

| Đơn hợp lệ? | Cần review? | Thỏa fast? | Route |
| --- | --- | --- | --- |
| Không | Bất kỳ | Bất kỳ | `REJECT` |
| Có | Có | Bất kỳ | `MANUAL_REVIEW` |
| Có | Không | Có | `FAST_LANE` |
| Có | Không | Không | `STANDARD` |

Đây là một bảng **đầy đủ và không chồng lấn** theo thứ tự ưu tiên. Nó hữu ích hơn một danh sách `if` rời rạc vì có thể rà soát rằng mỗi tổ hợp đều có một kết quả.

### 3.3. Nhánh mặc định: dùng lúc nào?

Default là tuyến khi **không quy tắc nào khác khớp**, chẳng hạn `STANDARD`. Nhưng default không nên âm thầm biến dữ liệu sai thành hợp lệ.

Ví dụ event có `amountMinor=-500` là lỗi dữ liệu; nếu bỏ qua bước validate, nó có thể rơi vào `STANDARD`. Vì vậy:

1. Kiểm tra schema và bất biến nghiệp vụ trước khi route.
2. Chỉ route event **đã hợp lệ** theo các điều kiện nghiệp vụ.
3. Đưa event không hợp lệ vào `REJECT/QUARANTINE`, có thông tin lý do.
4. Nếu bảng route không có fallback, coi “không có quy tắc khớp” là **lỗi cấu hình/rule mismatch**, không tự đoán tuyến.

Có thể có **unknown business route** hợp lệ, chẳng hạn khách hàng chưa phân nhóm. Khi đó cần ghi tên và mục đích default rõ ràng để không che lấp nhầm lẫn giữa unknown và invalid.

## 4. Hợp đồng của node định tuyến

Node `RouteOrder` nên mô tả rõ input, output và điều kiện chuyển dữ liệu.

```yaml
# DSL minh họa: không phải cú pháp chung của mọi dataflow framework
node: RouteOrder
input:
  name: order
  schema: ValidatedOrderV1
  cardinality: stream
policy:
  mode: exclusive
  ruleVersion: "2026-12-01"
  evaluation: first-match
  onUnmatched: STANDARD
  onInvalid: REJECT
outputs:
  review:
    schema: RoutedOrderV1
    predicate: suspicious_or_large_amount
  fast:
    schema: RoutedOrderV1
    predicate: eligible_fast
  standard:
    schema: RoutedOrderV1
    predicate: otherwise
  rejected:
    schema: RejectedOrderV1
delivery:
  ordering: per-order-key
  maxInFlight: 100
```

Tài liệu YAML trên chỉ minh họa **những quyết định cần ghi**. `ruleVersion`, `evaluation`, `ordering` và `maxInFlight` không phải field chung của mọi engine. Hãy ánh xạ chúng sang API/framework đang dùng và kiểm thử đúng hành vi.

Các mục nên được thống nhất:

| Thành phần | Quyết định cần có |
| --- | --- |
| Schema đầu vào | Event có các field và đơn vị gì? Trường nào bắt buộc? |
| Schema đầu ra | Mỗi nhánh có payload giống nhau hay kiểu riêng? |
| Độ bao phủ | Mọi input hợp lệ có phải đi đúng một nhánh? |
| Độ chồng lấn | Nếu nhiều điều kiện cùng đúng thì chọn thế nào? |
| Độ ưu tiên | Điều kiện nào đánh giá trước? |
| Tính thuần | Predicate có side effect hoặc đọc state ngoài không? |
| Thứ tự | Có cần giữ thứ tự theo `orderId` / `customerId`? |
| Chậm và quá tải | Buffer nào giới hạn? Nhánh chậm ảnh hưởng nhánh khác ra sao? |
| Lỗi | Predicate lỗi, event sai schema, nhánh đích lỗi đi đâu? |
| Quan sát | Ghi nhánh được chọn, phiên bản luật, trace/correlation ID? |

### 4.1. Thiết kế output khác nhau theo nhánh

Có hai cách thường dùng:

**Giữ nguyên payload + route metadata:**

```json
{
  "eventId": "evt-1001",
  "orderId": "A42",
  "route": "MANUAL_REVIEW",
  "routeRuleVersion": "2026-12-01",
  "amountMinor": 2500000,
  "currency": "VND"
}
```

Cách này đơn giản khi các consumer chia sẻ cùng schema. Mỗi consumer chỉ cần xử lý thông điệp đúng route.

**Dùng kiểu chuyên biệt trên từng output:**

- `ReviewRequest` chứa lý do và dữ liệu để nhân viên kiểm duyệt.
- `FastOrder` chứa thông tin cần cho nhánh nhanh.
- `RejectedOrder` chứa `eventId`, mã lỗi và lý do.

Cách thứ hai thể hiện mạnh hơn hợp đồng của mỗi nhánh, nhưng cần mapper rõ ràng và kiểm tra schema đầu ra riêng cho từng output.

## 5. Quy tắc phát và fan-out: tránh nhầm một nhánh với nhiều nhánh

Xét hàm giả:

```java
if (order.suspicious()) emit(review, order);
if (order.amountMinor() >= 1_000_000) emit(audit, order);
```

Đây là **conditional multicast**: đơn có cả hai thuộc tính sẽ đi cả `review` và `audit`. Nếu muốn exclusive routing, dùng chuỗi `if/else if/else` hoặc trả về một `Route` trước rồi dispatch.

Một cách an toàn là tách **quyết định** khỏi **tác dụng phụ**:

```text
classify(order) -> Route enum (hàm thuần)
dispatch(route, order) -> chuyển tới đúng một cổng (tác dụng phát)
```

Lợi ích của cách tách này:

- Có thể kiểm thử hàm `classify` bằng bảng dữ liệu thuần.
- Có thể log/trace quyết định trước khi phát.
- Khi dispatch lỗi, giữ được thông tin **đã chọn nhánh nào** để retry.
- Dễ quản lý version của quy tắc độc lập với cơ chế gửi sự kiện.

Nếu predicate cần gọi API bên ngoài, phân loại không còn là hàm thuần và có thể bất đồng bộ. Khi đó phải xác định chính sách timeout, retry và trạng thái lỗi **trước khi quyết định route**.

## 6. Đồ thị thực thi và lập lịch sau khi rẽ nhánh

Routing làm thay đổi tập các node có thể được kích hoạt. Trong **exclusive routing**, với một event `A42`, chỉ node thuộc nhánh được chọn nhận event đó. Các nhánh còn lại không có input nên **không được kích hoạt cho A42**.

```mermaid
flowchart TD
    A["Input A42"] --> R{"Route"}
    R -->|"REVIEW"| B["Review(A42)"]
    R -.->|"FAST: không được chọn"| C["Fast(A42)"]
    R -.->|"STANDARD: không được chọn"| D["Standard(A42)"]
    B --> O["Output(A42)"]
```

Đường nét đứt chỉ minh họa nhánh **không được chọn**. Nó không biểu diễn thông điệp thật trên edge.

### 6.1. Khi nhánh được chọn chạy bất đồng bộ

`Route` có thể đưa dữ liệu tới một task `CompletableFuture` hoặc một actor/subscriber. Khi nhánh xử lý lâu:

- Event đầu vào **đã được phân loại**, nhưng kết quả downstream vẫn đang chờ.
- Nhánh khác có thể tiếp tục xử lý event khác, nếu runtime và tài nguyên cho phép.
- Hệ thống phải có giới hạn số lượng event đang chờ kết quả, hoặc có cơ chế backpressure.
- Thứ tự **hoàn tất** có thể khác thứ tự **nhận**, đặc biệt khi hai nhánh có độ trễ khác nhau.

### 6.2. Nhánh có thể kết hợp lại như thế nào?

Có hai tình huống:

**Merge những kết quả độc lập**: mỗi event chỉ được gửi tới một nhánh. Sau khi nhánh đó tạo kết quả, các luồng kết quả có thể đi vào một node `Merge`:

```mermaid
flowchart LR
    I["Input stream"] --> R{"Route"}
    R --> F["Fast"]
    R --> S["Standard"]
    R --> M["Review"]
    F --> O["Merge outputs"]
    S --> O
    M --> O
```

`Merge` không cần đợi một kết quả của **mọi** nhánh cho từng event, vì trong exclusive routing chỉ có một nhánh nhận event đó. Nếu dùng `zip` hay `allOf` chờ cả ba nhánh cho mỗi event, pipeline có thể kẹt vĩnh viễn.

**Join những nhánh đồng thời nhận cùng event**: trong multicast, nếu cùng event được gửi cho `Price` và `Risk`, node `Join` có thể cần chờ hai kết quả cùng `orderId`. Đây là trường hợp khác, với hợp đồng AND và khóa tương quan.

## 7. Ví dụ Java 17: rẽ nhánh bất đồng bộ bằng CompletableFuture

Đoạn mã sau phân loại một danh sách đơn hàng. `validate` kiểm tra dữ liệu trước, `classify` chọn **đúng một route**, và `thenCompose` nối sang công việc bất đồng bộ của nhánh tương ứng.

Ví dụ dùng một `ExecutorService` cho mục đích học tập. Trong hệ thống thực, nhánh review có thể gọi API ngoài, nhánh nhanh có thể ghi DB, mỗi nhánh có executor/giới hạn tài nguyên riêng.

```java
import java.util.List;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;

public class ConditionalTaskRouting {
    record Order(
        String id, long amountMinor, String channel, boolean suspicious
    ) {}

    enum Route {
        MANUAL_REVIEW, FAST_LANE, STANDARD
    }

    record Result(String orderId, Route route, String action) {}

    static Order validate(Order order) {
        if (order.id() == null || order.id().isBlank()) {
            throw new IllegalArgumentException("Missing orderId");
        }
        if (order.amountMinor() < 0) {
            throw new IllegalArgumentException("Negative amount");
        }
        if (!"web".equals(order.channel())
                && !"mobile".equals(order.channel())) {
            throw new IllegalArgumentException("Invalid channel");
        }
        return order;
    }

    static Route classify(Order order) {
        if (order.suspicious() || order.amountMinor() >= 1_000_000) {
            return Route.MANUAL_REVIEW;
        }
        if ("mobile".equals(order.channel())
                && order.amountMinor() < 100_000) {
            return Route.FAST_LANE;
        }
        return Route.STANDARD;
    }

    static CompletableFuture<Result> dispatch(
            Order order, ExecutorService executor) {
        Route route = classify(order);
        return switch (route) {
            case MANUAL_REVIEW -> CompletableFuture.supplyAsync(
                () -> new Result(order.id(), route, "Request manual check"),
                executor
            );
            case FAST_LANE -> CompletableFuture.supplyAsync(
                () -> new Result(order.id(), route, "Process quickly"),
                executor
            );
            case STANDARD -> CompletableFuture.supplyAsync(
                () -> new Result(order.id(), route, "Process normally"),
                executor
            );
        };
    }

    static CompletableFuture<Result> process(
            Order order, ExecutorService executor) {
        return CompletableFuture
            .supplyAsync(() -> validate(order), executor)
            .thenCompose(valid -> dispatch(valid, executor));
    }

    public static void main(String[] args) {
        ExecutorService executor = Executors.newFixedThreadPool(4);
        try {
            List<Order> orders = List.of(
                new Order("A42", 2_000_000, "mobile", false),
                new Order("B51", 50_000, "mobile", false),
                new Order("C63", 200_000, "web", false),
                new Order("D77", 20_000, "web", true)
            );

            List<CompletableFuture<Result>> futures =
                orders.stream()
                    .map(order -> process(order, executor))
                    .toList();

            CompletableFuture
                .allOf(futures.toArray(new CompletableFuture<?>[0]))
                .orTimeout(5, TimeUnit.SECONDS)
                .join();

            // In theo thứ tự input; thứ tự thực thi có thể khác.
            for (CompletableFuture<Result> future : futures) {
                System.out.println(future.join());
            }
        } finally {
            executor.shutdown();
        }
    }
}
```

Kết quả dự kiến:

```text
Result[orderId=A42, route=MANUAL_REVIEW, action=Request manual check]
Result[orderId=B51, route=FAST_LANE, action=Process quickly]
Result[orderId=C63, route=STANDARD, action=Process normally]
Result[orderId=D77, route=MANUAL_REVIEW, action=Request manual check]
```

**Đọc đồ thị từ mã:**

1. `validate` là node tiền nhiệm của phép route. Nếu đầu vào sai, future sẽ hoàn tất lỗi và không gọi `dispatch`.
2. `classify` trả về đúng một `Route`. Cú pháp `switch` bao phủ đầy đủ ba giá trị enum.
3. `dispatch` tạo **một** future cho nhánh được chọn; các nhánh còn lại không có task xử lý cho đơn đó.
4. `thenCompose` phù hợp khi bước tiếp theo đã trả `CompletableFuture<Result>`. Dùng `thenApply` ở đây sẽ tạo future lồng nhau.
5. `allOf` là barrier đợi **các đơn trong danh sách**, không phải đợi mọi nhánh cho **một** đơn.
6. Các kết quả được in theo thứ tự input do duyệt danh sách `futures`; đó không phải cam kết thứ tự hoàn tất.

**Giới hạn thực tế:** ví dụ không định tuyến lỗi sang `REJECT` mà biểu diễn dữ liệu sai bằng future hoàn tất lỗi. Với pipeline nhận dữ liệu từ nhiều nguồn, có thể xây `ValidationResult` hoặc error channel để xử lý tiếp những đơn hợp lệ. `orTimeout` giới hạn thời gian chờ barrier, nhưng không bảo đảm hủy tác vụ I/O đang chạy. `CompletableFuture` không tự cung cấp backpressure; đừng tạo vô hạn task nếu nguồn phát sự kiện liên tục.

## 8. Ví dụ Java 17: tách token sang nhiều output với Reactive Streams

Với luồng sự kiện dài hạn, ta có thể dựng một node `Flow.Subscriber<Order>` nhận từ publisher đầu vào, rồi gửi mỗi token đến một trong ba `SubmissionPublisher<Order>` đầu ra.

Ví dụ thực hiện **exclusive routing**: mỗi input được chuyển tới `review`, `fast` hoặc `standard`. Để quan sát, mỗi output có một subscriber riêng. Mỗi subscriber yêu cầu từng phần tử; router chỉ yêu cầu thêm một token upstream sau khi đã gửi token hiện tại tới publisher đích.

```java
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.Flow;
import java.util.concurrent.SubmissionPublisher;
import java.util.concurrent.TimeUnit;

public class ConditionalStreamRouting {
    record Order(
        String id, long amountMinor, String channel, boolean suspicious
    ) {}

    static final class Router implements Flow.Subscriber<Order>,
            AutoCloseable {
        final SubmissionPublisher<Order> review =
            new SubmissionPublisher<>();
        final SubmissionPublisher<Order> fast =
            new SubmissionPublisher<>();
        final SubmissionPublisher<Order> standard =
            new SubmissionPublisher<>();

        private Flow.Subscription upstream;

        @Override
        public void onSubscribe(Flow.Subscription subscription) {
            upstream = subscription;
            subscription.request(1);
        }

        @Override
        public void onNext(Order order) {
            try {
                if (order.id() == null || order.id().isBlank()
                        || order.amountMinor() < 0
                        || (!"web".equals(order.channel())
                            && !"mobile".equals(order.channel()))) {
                    throw new IllegalArgumentException("Invalid order");
                }
                if (order.suspicious() || order.amountMinor() >= 1_000_000) {
                    review.submit(order);
                } else if ("mobile".equals(order.channel())
                        && order.amountMinor() < 100_000) {
                    fast.submit(order);
                } else {
                    standard.submit(order);
                }
                upstream.request(1);
            } catch (RuntimeException failure) {
                upstream.cancel();
                onError(failure);
            }
        }

        @Override
        public void onError(Throwable failure) {
            review.closeExceptionally(failure);
            fast.closeExceptionally(failure);
            standard.closeExceptionally(failure);
        }

        @Override
        public void onComplete() {
            close();
        }

        @Override
        public void close() {
            review.close();
            fast.close();
            standard.close();
        }
    }

    static Flow.Subscriber<Order> printTo(
            String route, CountDownLatch finished) {
        return new Flow.Subscriber<>() {
            private Flow.Subscription subscription;

            @Override
            public void onSubscribe(Flow.Subscription s) {
                subscription = s;
                s.request(1);
            }

            @Override
            public void onNext(Order order) {
                System.out.println(route + ": " + order.id());
                subscription.request(1);
            }

            @Override
            public void onError(Throwable failure) {
                failure.printStackTrace();
                finished.countDown();
            }

            @Override
            public void onComplete() {
                finished.countDown();
            }
        };
    }

    public static void main(String[] args) throws InterruptedException {
        CountDownLatch finished = new CountDownLatch(3);

        try (SubmissionPublisher<Order> source =
                    new SubmissionPublisher<>();
             Router router = new Router()) {

            router.review.subscribe(printTo("REVIEW", finished));
            router.fast.subscribe(printTo("FAST", finished));
            router.standard.subscribe(printTo("STANDARD", finished));
            source.subscribe(router);

            source.submit(new Order("A42", 2_000_000, "mobile", false));
            source.submit(new Order("B51", 50_000, "mobile", false));
            source.submit(new Order("C63", 200_000, "web", false));
            source.submit(new Order("D77", 20_000, "web", true));
            source.close();

            if (!finished.await(5, TimeUnit.SECONDS)) {
                throw new IllegalStateException("Stream did not complete");
            }
        }
    }
}
```

Kết quả chứa bốn dòng mang đúng nhánh:

```text
REVIEW: A42
FAST: B51
STANDARD: C63
REVIEW: D77
```

**Thứ tự in giữa các nhánh không được bảo đảm** vì các subscriber khác nhau có thể chạy bất đồng bộ. Trong một subscription, giao thức `Flow` yêu cầu các tín hiệu được tuần tự hóa, nhưng không cung cấp thứ tự toàn cục trên nhiều publisher.

### 8.1. Những gì ví dụ đảm bảo và chưa đảm bảo

- Router chọn **một trong ba output** với mỗi order hợp lệ.
- `request(1)` thể hiện cơ chế demand phía input; `submit` có thể **chặn** khi buffer của publisher đầu ra đầy.
- Ví dụ không có nhánh cách ly event sai. Một đơn có số tiền âm làm router đóng các output với tín hiệu lỗi. Với pipeline cần tiếp tục xử lý sau một bản ghi sai, hãy dùng output lỗi riêng.
- `SubmissionPublisher` có bộ đệm hữu hạn và chi phí lập lịch; code minh họa logic tuyến trong một tiến trình, **không phải** hệ thống có giao dịch/ack bền vững.
- `submit` chỉ cho biết token được nhận vào cơ chế phát của publisher, **không** chứng minh consumer đã ghi DB thành công. Khi cần bảo đảm nghiệp vụ, phải thiết kế ack/commit tường minh.
- Trong hệ thống thực, cân nhắc giải phóng tài nguyên khi hủy subscription, đóng router khi upstream kết thúc và xử lý số lượng subscriber thay đổi.

### 8.2. Nhánh lỗi là sự kiện dữ liệu hay terminal error?

Có hai khái niệm cần tách:

- **Lỗi của một record**: thiếu field, điều kiện không hợp lệ, schema sai. Nó có thể trở thành một thông điệp `RejectedOrder` trên error channel để luồng tiếp tục.
- **Lỗi của luồng/subscription**: nguồn không thể tiếp tục hoặc thành phần bị hỏng. Với Reactive Streams, `onError` là tín hiệu terminal.

Nếu muốn nhận 10.000 event mà chỉ cách ly 3 event sai, đừng gọi `onError` mỗi khi gặp dữ liệu hỏng. Hãy route sự kiện sai thành dữ liệu lỗi có `eventId`, lý do từ chối và dấu vết phục vụ điều tra.

## 9. Backpressure khi các nhánh có tốc độ khác nhau

Tách điều kiện tạo ra nhiều đường xử lý với tải khác nhau. Ví dụ trong một giây:

- Nguồn phát 1.000 đơn.
- 100 đơn vào nhánh `review`, 300 đơn vào `fast`, 600 đơn vào `standard`.
- Nhánh `review` chỉ xử lý được 40 đơn/giây.

Nếu tốc độ ổn định và không có cơ chế điều tiết, backlog nhánh review tăng khoảng:

\[
(100 - 40)\times60 = 3{,}600\text{ đơn/phút}
\]

Việc các nhánh khác còn công suất không tự giúp nhánh review tiêu thụ hết 3.600 đơn đang đợi.

```mermaid
flowchart LR
    I["Nguồn chung"] --> R{"Router"}
    R -->|"10% input"| Q1["Queue review: tăng backlog"]
    R -->|"30% input"| Q2["Queue fast"]
    R -->|"60% input"| Q3["Queue standard"]
    Q1 --> A["Consumer review: chậm"]
    Q2 --> B["Consumer fast"]
    Q3 --> C["Consumer standard"]
    Q1 -.->|"Tín hiệu đầy/thiếu demand"| R
```

### 9.1. Backpressure có lan sang các nhánh khác không?

**Tùy thiết kế:**

- Nếu router dùng **một luồng đầu vào, một thread xử lý và `submit` chặn khi queue review đầy**, token dành cho `fast` đến sau cũng có thể bị chậm, dù queue fast còn chỗ. Đây là hiện tượng head-of-line blocking.
- Nếu router sử dụng các queue độc lập và các worker tách biệt, nhiều nhánh có thể tiến độc lập hơn; nhưng router vẫn phải quy định hành vi khi một queue đích đã đầy.
- Nếu khi queue review đầy router **drop** một số token, cần chính sách nghiệp vụ cho phép và metric ghi nhận.
- Nếu nguồn chịu backpressure theo kênh chung, việc nhánh review đầy có thể làm nguồn giảm tốc độ cho toàn pipeline.

### 9.2. Các lựa chọn vận hành

| Chính sách | Lợi ích | Đánh đổi |
| --- | --- | --- |
| Chặn upstream khi nhánh đích đầy | Không âm thầm mất dữ liệu | Có thể làm chậm mọi nhánh qua router chung |
| Buffer hữu hạn theo từng nhánh | Cô lập burst ngắn | Phải xử lý khi đầy, cần theo dõi memory |
| Broker/queue bền vững cho nhánh chậm | Tách producer khỏi consumer | Thêm vận hành, retry, lưu trữ và ack |
| Giới hạn số task đang chạy mỗi nhánh | Bảo vệ downstream | Tăng thời gian chờ khi tải cao |
| Drop/coalesce có chủ đích | Giảm backlog | Chỉ hợp lệ khi nghiệp vụ chấp nhận mất event |
| Scale consumer nhánh nóng | Tăng công suất xử lý | Có giới hạn bởi CPU/I/O, thứ tự và partition |

Với đơn hàng, thanh toán hoặc sự kiện kiểm toán bắt buộc, đừng tự ý áp dụng `drop` chỉ để cải thiện thông lượng. Với dữ liệu dashboard có thể chấp nhận bỏ các cập nhật trung gian, lựa chọn đó có thể phù hợp nếu hợp đồng công bố rõ.

### 9.3. Giữ thứ tự sau branching

Giả sử đơn A42 đi `review` (chậm), B51 đi `fast` (nhanh). Nếu sau đó `merge` kết quả theo thời điểm hoàn tất, B51 có thể xuất hiện trước A42 dù đầu vào A42 đến trước.

Các mức bảo đảm cần phân biệt:

- Thứ tự **trong một subscription hoặc một partition**.
- Thứ tự của **các event có cùng khóa**, nếu được tổ chức qua một tuyến nhất quán.
- Thứ tự **toàn cục sau khi merge**: thường không giữ tự nhiên khi các nhánh chạy song song.

Nếu downstream bắt buộc giữ thứ tự toàn cục, hệ thống cần sequence number và cơ chế resequencing, đổi lại buffer, độ trễ và nguy cơ kẹt khi một kết quả đến muộn.

## 10. Predicate có trạng thái hoặc gọi dịch vụ bên ngoài

Các điều kiện đơn giản như `amountMinor >= threshold` có thể tính nhanh và không có side effect. Nhưng đôi khi cần:

- Đọc trạng thái khách hàng trong database.
- Gọi dịch vụ phát hiện gian lận.
- Kiểm tra hạn mức giao dịch theo ngày.
- Đọc cấu hình phân tuyến theo vùng hoặc khung giờ.
- Phân nhánh theo kết quả cửa sổ thời gian hay theo trạng thái tích lũy.

Khi đó quyết định route có thể là một **task bất đồng bộ** hoặc một **stateful operator**. Thêm các yêu cầu:

1. **Deadline/timeout:** chờ dịch vụ phân loại bao lâu?
2. **Fallback khi phụ thuộc lỗi:** chuyển `REVIEW`, báo lỗi hay retry? Không được mặc định `APPROVE` khi thiếu kết quả rủi ro.
3. **Version rule:** event xử lý lại dùng phiên bản luật cũ hay luật hiện hành?
4. **Tính nhất quán:** hai event cùng `customerId` có nhìn thấy trạng thái theo thứ tự cần thiết không?
5. **Giới hạn in-flight:** nếu mỗi event tạo HTTP request, bao nhiêu request đồng thời là an toàn?

Ví dụ phân loại theo hạn mức:

```text
Order(A42) -> FetchCustomerLimit(A42)
           -> EvaluateRule(Order, Limit)
           -> Route(FAST / REVIEW / REJECT)
```

Không được dùng `thenApply` cho một hàm trả `CompletableFuture<Route>` nếu muốn tránh future lồng nhau; dùng `thenCompose` để nối bước bất đồng bộ.

## 11. Tính đúng đắn khi retry và xử lý phân tán

Trong hệ phân tán, một event có thể được nhận lại sau khi worker crash hoặc sau khi ack bị mất. Kể cả router chọn đúng nhánh, hệ thống vẫn có thể phát trùng nếu thiếu cơ chế kiểm soát.

Ví dụ:

```text
Receive evt-1001
  -> route = MANUAL_REVIEW
  -> gửi sang queue review thành công
  -> worker crash trước khi xác nhận input
  -> broker gửi lại evt-1001
  -> router có thể gửi lần hai sang queue review
```

Các biện pháp thường dùng:

- **Idempotency key:** dùng `eventId` ổn định để nhận diện event trùng.
- **Thông tin quyết định:** lưu `route`, `ruleVersion` và thời điểm quyết định nếu cần replay nhất quán.
- **Transactional outbox:** phối hợp lưu trạng thái và bản ghi chuẩn bị phát khi có transaction phù hợp.
- **Ack đúng ranh giới:** chỉ xác nhận input khi cam kết xử lý/đưa vào output bền vững đáp ứng mục tiêu.
- **Dead-letter/quarantine:** cách ly event không xử lý được, tránh retry vô hạn một lỗi cố định.
- **Giám sát replay:** theo dõi số lần xử lý, số lần phát lại và số output bị loại trùng.

### 11.1. Thay đổi luật giữa hai lần phát lại

Giả sử lúc 10:00, quy tắc gửi `amountMinor >= 1_000_000` đi `REVIEW`. Lúc 10:05, ngưỡng đổi thành `500_000`; event có giá trị `800_000` được phát lại.

Nếu router đánh giá lại theo luật hiện hành, cùng `eventId` có thể chuyển **từ `STANDARD` sang `REVIEW`**. Điều đó có thể phù hợp hoặc không, tùy nghiệp vụ. Khi cần quyết định ổn định, hãy dùng quy tắc phiên bản hóa và/hoặc lưu quyết định đã chọn; khi cần đánh giá lại, phải chấp nhận và quản lý hành vi chuyển nhánh.

### 11.2. Exactly-once không phải mặc định

Đồ thị vẽ một mũi tên từ router tới review không bảo đảm “gửi chính xác một lần” khi chạy qua mạng. Bảo đảm exactly-once chỉ nên khẳng định trong phạm vi đã được chứng minh bằng protocol, state, checkpoint, transaction và sink tương ứng. Trong nhiều tình huống, **at-least-once + xử lý idempotent** là một lựa chọn phù hợp và dễ kiểm chứng hơn.

## 12. Quan sát và kiểm tra bất biến của phép tách

Để biết router có hoạt động đúng hay không, hãy theo dõi:

- Tổng input đi vào, tổng input hợp lệ, tổng input bị từ chối.
- Số event theo mỗi `route`, `ruleVersion`, loại event; hạn chế dùng `orderId` làm label metric vì cardinality cao.
- Số lần predicate lỗi hoặc timeout, số event không khớp quy tắc.
- Queue depth và thời gian chờ của từng nhánh.
- Tốc độ input/output, số event đang in-flight, độ trễ theo từng nhánh.
- Số event bị drop, retry, deduplicate và vào dead-letter.
- Thời gian từ lúc nhận input đến lúc output được commit theo từng nhánh, nếu cần SLO.

### 12.1. Bất biến đo lường

Với **exclusive routing**, trong một cửa sổ sự kiện đã đóng và không có event đang xử lý dở, kỳ vọng:

```text
total_valid_inputs
    == routed_review
     + routed_fast
     + routed_standard
```

Nếu có đường từ chối:

```text
total_unique_inputs
    == unique_valid_routed
     + unique_rejected
```

Tuy nhiên, cần xác định bộ đếm đặt **trước hay sau** ack, retry, buffer, drop, và loại trừ event đang in-flight. Trong một hệ thống thực sự bất đồng bộ, so sánh bộ đếm tại cùng một thời điểm có thể lệch tạm thời do các event còn chờ xử lý.

### 12.2. Trace quyết định

Ghi một event log cấu trúc:

```json
{
  "eventId": "evt-1001",
  "orderId": "A42",
  "route": "MANUAL_REVIEW",
  "ruleVersion": "2026-12-01",
  "reasonCode": "AMOUNT_GE_THRESHOLD",
  "attempt": 1
}
```

Một mã lý do ngắn giúp điều tra câu hỏi “Vì sao đơn này vào review?” mà không phải log toàn bộ payload nhạy cảm.

## 13. Kiểm thử phép tách theo điều kiện

### 13.1. Kiểm thử bảng luật

Dùng các trường hợp sát ngưỡng và điều kiện chồng lấn:

| ID | `amountMinor` | `channel` | `suspicious` | Kết quả kỳ vọng |
| --- | ---: | --- | --- | --- |
| A | 0 | mobile | false | `FAST_LANE` |
| B | 99.999 | mobile | false | `FAST_LANE` |
| C | 100.000 | mobile | false | `STANDARD` |
| D | 999.999 | web | false | `STANDARD` |
| E | 1.000.000 | web | false | `MANUAL_REVIEW` |
| F | 1.500.000 | mobile | true | `MANUAL_REVIEW` |
| G | 20.000 | web | true | `MANUAL_REVIEW` |
| H | -1 | web | false | `REJECT` / validation error |
| I | 50.000 | unknown | false | `REJECT` / validation error |

Giá trị 0 ở A là hợp lệ theo quy tắc minh họa `amountMinor >= 0`; ứng dụng thực có thể có quy định riêng cho đơn hàng giá 0.

### 13.2. Kiểm thử tính độc quyền và đầy đủ

Với mỗi event hợp lệ:

1. Gọi `classify`.
2. Xác nhận kết quả thuộc tập route đã định.
3. Gọi dispatch và xác nhận **chỉ một** output được phát.
4. Nếu dùng multicast, xác nhận chính xác tập output khớp quy tắc, kể cả trường hợp không output nào khớp.
5. Đảm bảo input bị từ chối không rơi vào `STANDARD`.

Có thể dùng property-based testing trên miền dữ liệu để phát hiện trường hợp thiếu hoặc chồng lấn không mong muốn.

### 13.3. Kiểm thử trong pipeline đang chạy

| Kịch bản | Điều cần kiểm chứng |
| --- | --- |
| Nhánh review chậm, fast rảnh | Backpressure có gây head-of-line blocking không? Có chính sách đã chấp nhận không? |
| Nhiều nhánh hoàn tất đảo thứ tự | Merge có bảo đảm thứ tự đúng phạm vi yêu cầu không? |
| Nhánh đã nhận event rồi crash | Có phát lại và xử lý idempotent không? |
| Thay đổi rule khi còn event trong queue | Event cũ dùng rule version nào? |
| Mất kết nối dịch vụ phân loại | Timeout/retry/fallback có hành vi an toàn không? |
| Input thiếu trường bắt buộc | Đi error channel, không âm thầm default |
| Luồng có một event hỏng | Có dừng toàn stream hay chỉ cách ly một event? |
| Source kết thúc | Router có đóng hoặc giải phóng các output đúng lúc không? |

## 14. Sai lầm thường gặp

| Sai lầm | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Dùng hai `if` khi cần exclusive route | Một event đi hai nhánh khi cả hai điều kiện đúng | Dùng `if/else if/else`, enum route hoặc bảng quyết định |
| Không có fallback | Event hợp lệ không đi đâu, khó truy vết | Thiết kế `STANDARD` hoặc `UNMATCHED` rõ |
| Dùng fallback để che event sai | Dữ liệu lỗi đi vào xử lý nghiệp vụ | Validate trước rồi route |
| Bỏ qua ranh giới ngưỡng | Sai ở `threshold-1` hoặc `threshold` | Viết test sát ngưỡng |
| Coi route là kết quả của join | Chờ nhánh không được kích hoạt | Merge output độc lập theo loại routing |
| Route theo khóa nhưng dùng hash thay đổi tùy ý | Phá phân vùng và thứ tự cùng khóa | Cố định chiến lược partitioning hoặc có kế hoạch migration |
| Không giới hạn queue cho nhánh chậm | Tăng RAM và latency | Bounded buffer, backpressure, giới hạn in-flight |
| Cho rằng `request(1)` đồng nghĩa commit | Có thể mất/trùng event khi crash | Thiết kế ack và xử lý bền vững riêng |
| Rule gọi API mà không timeout | Event kẹt tại router | Deadline, retry có giới hạn, fallback |
| Thay rule nhưng không lưu version | Replay có thể đổi nhánh | Version hóa rule và lưu quyết định theo yêu cầu |
| Dùng dữ liệu mutable trong multicast | Nhánh này thay đổi dữ liệu nhánh khác | Payload bất biến/snapshot |
| Đếm output thô bằng input khi có retry | Báo thiếu/thừa sai | Đối chiếu theo khóa duy nhất hoặc attempt |

## 15. Bài tập tự luyện

**Bài 1 — Exclusive hay multicast?**

Một sự kiện cần gửi email cho khách nếu `notifyCustomer=true` và ghi log audit nếu `requiresAudit=true`. Khi cả hai điều kiện cùng đúng, có nên dùng exclusive route không?

*Gợi ý:* Không nếu yêu cầu cả hai hành động. Đây là conditional multicast; cần quy định rõ mỗi nhánh nhận input độc lập và xử lý lỗi riêng.

**Bài 2 — Thứ tự điều kiện**

Luật đặt `FAST` khi `channel=mobile`, sau đó `REVIEW` khi `amountMinor >= 1_000_000`. Đơn mobile giá trị 2.000.000 đi nhánh nào với `if/else if`? Làm gì nếu muốn đơn lớn luôn qua review?

*Gợi ý:* Nó đi `FAST` vì điều kiện đầu đúng. Đưa `REVIEW` lên trước, hoặc dùng bảng quyết định và định nghĩa ưu tiên rõ.

**Bài 3 — Bài toán merge**

Một event hợp lệ chỉ đi một trong ba nhánh `A`, `B`, `C`. Sau mỗi nhánh xử lý, muốn lấy mọi kết quả vào một dòng chung. Dùng `merge` hay `zip`?

*Gợi ý:* Dùng `merge` hoặc phép hợp luồng tương đương. `zip` chờ phần tử ở mọi nguồn để ghép cặp và có thể treo vì các nhánh không được chọn không tạo kết quả tương ứng.

**Bài 4 — Tính backlog**

10% trong 1.500 event/giây vào nhánh review; consumer review xử lý 90 event/giây. Nếu tốc độ không đổi, backlog tăng bao nhiêu sau 30 giây khi không điều tiết?

*Gợi ý:* Nguồn tới review `150 event/s`. Backlog tăng `(150-90)×30 = 1.800` event.

**Bài 5 — CompletableFuture**

Giả sử hàm `classifyAsync(Order)` trả `CompletableFuture<Route>`, hàm `processByRoute(Route)` trả `CompletableFuture<Result>`. Hãy viết cách nối không tạo future lồng nhau.

```java
CompletableFuture<Result> result =
    classifyAsync(order).thenCompose(this::processByRoute);
```

*Giải thích:* `thenCompose` nối quan hệ phụ thuộc từ kết quả phân loại sang tác vụ bất đồng bộ của nhánh được chọn.

**Bài 6 — Hệ phân tán và phát lại**

Một event được gửi thành công sang `REVIEW`, nhưng router crash trước khi ack đầu vào. Khi event được phát lại, chuyện gì có thể xảy ra và làm thế nào bảo vệ downstream?

*Gợi ý:* Event có thể được gửi hai lần; dùng `eventId`/idempotency key, deduplication phù hợp, lưu route/ruleVersion nếu cần giữ quyết định, và cơ chế xác nhận/transaction theo khả năng hệ thống.

**Bài 7 — Thiết kế mô hình thực tế**

Một hệ thống xử lý cảm biến có ba loại event: `NORMAL`, `WARNING` và `CRITICAL`. Mọi event cần lưu trữ, WARNING và CRITICAL cần vào dashboard, riêng CRITICAL phải gửi cảnh báo. Hãy thiết kế các output và cho biết nên dùng exclusive route hay multicast.

*Gợi ý:* Có thể dùng **multicast có điều kiện**: mọi event vào `storage`; WARNING/CRITICAL vào `dashboard`; CRITICAL vào `alert`. Hoặc exclusive route trước theo mức độ rồi broadcast bên trong từng nhánh. Cần quy định backpressure riêng nếu alert chậm.

## Kết luận

**Tách dữ liệu theo điều kiện** là phép biến đổi dùng predicate hoặc bảng luật để quyết định mỗi event đi đâu trong đồ thị dataflow. Muốn thực thi đúng, cần phân biệt **exclusive routing, conditional multicast, filter và partition**, xác định điều kiện có ưu tiên hay không, xây nhánh mặc định hoặc lỗi an toàn, và quy định rõ cách hợp các nhánh về sau.

Với `CompletableFuture`, một bước phân loại có thể chọn một công việc bất đồng bộ tiếp theo; với Reactive Streams, một actor nhận token và chuyển token đến publisher đầu ra theo hợp đồng. Khi nguồn liên tục hoặc hệ thống phân tán, điều kiện route chỉ là một phần của bài toán: **giới hạn buffer, backpressure, thứ tự, xác nhận xử lý, retry, phiên bản hóa luật và quan sát kết quả** mới giúp pipeline vận hành ổn định.
