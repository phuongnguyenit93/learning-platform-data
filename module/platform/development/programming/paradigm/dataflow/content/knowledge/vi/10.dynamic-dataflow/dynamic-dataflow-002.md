# Nhánh điều kiện, chọn đường đi và hợp nhánh

Trong lập trình **dataflow**, một token đi qua đồ thị xử lý và có thể gặp một điểm quyết định: dữ liệu sẽ đi tiếp qua nhánh nào? Ví dụ, giao dịch có thể được chuyển sang kiểm tra bổ sung nếu vượt hạn mức; đơn hàng có thể đi theo quy trình giao nhanh hoặc giao thường; sự kiện có thể được định tuyến đến worker phụ trách đúng khách hàng. Sau khi nhánh xử lý xong, kết quả có thể quay về một điểm chung để tiếp tục pipeline.

Đó là nhóm kỹ thuật **nhánh điều kiện (conditional branching)**, **chọn đường đi (routing)** và **hợp nhánh (branch merge)**. Trong module **DATAFLOW_PROGRAMMING**, chúng liên hệ với đồ thị động, điều kiện kích hoạt, phụ thuộc dữ liệu, lập lịch, backpressure, xử lý phân tán và cách hiện thực bằng Java hoặc các thư viện Reactive Streams.

## 1. Nhánh điều kiện trong đồ thị dataflow là gì?

Một nút điều kiện đọc dữ liệu hoặc metadata của token, đánh giá một predicate rồi quyết định đường đi tiếp theo. Ví dụ, dịch vụ xử lý đơn hàng có thể phân loại đơn dựa trên tổng giá trị:

```mermaid
flowchart TD
    A["Nhận đơn hàng"] --> B["Kiểm tra dữ liệu"]
    B --> C{"Tổng tiền >= ngưỡng?"}
    C -->|"Có"| D["Kiểm tra bổ sung"]
    C -->|"Không"| E["Quy trình thông thường"]
    D --> F["Hợp nhánh"]
    E --> F
    F --> G["Ghi trạng thái đơn"]
```

Với một token đơn hàng, chỉ một trong hai nhánh được chọn. Khi nhánh đó hoàn tất, kết quả đi tới bước chung **Hợp nhánh**. Đây là cấu trúc if/else quen thuộc nhưng được biểu diễn thành các nút và cạnh của đồ thị xử lý.

Một nhánh điều kiện có ba phần:

1. **Điều kiện (predicate):** biểu thức xác định nhánh phù hợp.
2. **Bộ định tuyến (router/selector):** ánh xạ kết quả điều kiện sang một cổng hoặc luồng đầu ra.
3. **Các nhánh xử lý:** mỗi nhánh thực hiện phép biến đổi riêng rồi có thể phát kết quả về một điểm chung.

### Đồ thị có nhánh không nhất thiết là topology thay đổi

Cần phân biệt:

- **Topology có sẵn, đường chạy thay đổi:** cả hai nhánh đã được khai báo trong đồ thị, nhưng mỗi token chỉ đi qua nhánh được chọn. Đây là trường hợp phổ biến trong if/else, switch, filter hoặc router.
- **Tạo tác vụ theo dữ liệu:** số lượng nhánh hoặc tác vụ con chỉ được biết sau khi đọc token. Ví dụ, tạo một tác vụ cho mỗi mặt hàng trong đơn hàng.
- **Thay đổi topology đang chạy:** thêm/bớt toán tử hoặc nối lại cạnh của pipeline đang hoạt động. Đây là thay đổi mạnh hơn, cần quản lý phiên bản topology, trạng thái và các phần tử đang được xử lý.

Vì vậy, một luồng có nhánh điều kiện có thể **động về đường đi của token**, dù cấu trúc các toán tử đã biết trước.

## 2. Phân biệt branch, route, filter và fan-out

Các thao tác này có vẻ giống nhau nhưng có ngữ nghĩa khác nhau:

| Thao tác | Điều xảy ra với một token | Ví dụ |
| --- | --- | --- |
| **Branch / if-else** | Chọn một trong các nhánh loại trừ nhau | Đơn hàng giao nhanh hoặc giao thường |
| **Multi-way route / switch** | Chọn một cổng trong nhiều cổng theo khóa hoặc loại dữ liệu | Định tuyến sự kiện theo eventType |
| **Filter** | Giữ token thỏa điều kiện; token không thỏa bị loại khỏi luồng đầu ra đó | Chỉ giữ giao dịch hợp lệ |
| **Fan-out / fork** | Một token tạo nhiều công việc hoặc bản sao để xử lý ở nhiều nhánh | Gửi dữ liệu đồng thời đến kiểm tra rủi ro và kiểm tra hạn mức |
| **Broadcast** | Phát cùng một thông tin đến nhiều subscriber/nhánh theo hợp đồng | Phát cấu hình mới đến nhiều worker |
| **Merge** | Đưa các đầu ra từ nhiều nhánh về một luồng chung | Hợp kết quả của nhánh giao nhanh và giao thường |
| **Join** | Kết hợp các kết quả phụ thuộc nhau, thường cần đủ các đầu vào tương ứng | Chỉ xác nhận đơn khi có cả kết quả kho và thanh toán |

### Branch khác fan-out

Với **branch loại trừ nhau**, một token chọn đúng một đường đi:

```mermaid
flowchart TD
    A["Token X"] --> B{"Chọn nhánh"}
    B --> C["Nhánh 1"]
    B --> D["Nhánh 2"]
    C --> E["Một kết quả cho X"]
    D --> E
```

Với **fan-out**, cùng một token có thể tạo nhiều công việc độc lập:

```mermaid
flowchart TD
    A["Token X"] --> B["Kiểm tra rủi ro"]
    A --> C["Kiểm tra tồn kho"]
    A --> D["Tính thuế"]
    B --> E["Join kết quả"]
    C --> E
    D --> E
```

Nếu ba nhánh fan-out đều bắt buộc, bước join phải biết khi nào cả ba kết quả đã sẵn sàng. Nếu chỉ là branch loại trừ nhau, bước hợp nhánh không được chờ một nhánh không được chọn. Đây là khác biệt quan trọng để tránh pipeline treo.

### Filter khác route

Filter thường loại phần tử không thỏa điều kiện khỏi đầu ra của operator. Nó không tự tạo một nhánh xử lý riêng cho phần tử bị loại. Nếu cần cả hai trường hợp, dùng router hai cổng hoặc phân loại thành hai luồng:

```text
validEvents   = events where isValid(event)
invalidEvents = events where not isValid(event)
```

Như vậy, dữ liệu không hợp lệ vẫn có thể được đưa tới dead-letter stream, nơi ghi nguyên nhân và hỗ trợ điều tra, thay vì biến mất khỏi hệ thống.

## 3. Xây dựng điều kiện chọn nhánh ổn định

Điều kiện chọn nhánh nên được xem là một phần của **hợp đồng dữ liệu và nghiệp vụ**. Cần xác định rõ:

- Trường nào được dùng làm đầu vào của predicate?
- Trường đó bắt buộc, nullable hay có thể bị thiếu?
- Ngưỡng được so sánh theo đơn vị nào và biên bằng được xếp vào nhánh nào?
- Điều kiện dựa trên snapshot tại thời điểm nào?
- Nếu dữ liệu không hợp lệ hoặc không đọc được cấu hình thì đi đâu?

Ví dụ, điều kiện:

```text
express = order.totalVnd >= 1_000_000
```

phải định nghĩa rõ totalVnd là số nguyên theo đồng Việt Nam, ngưỡng có bao gồm đúng 1.000.000 hay không, và cách xử lý khi trường tổng tiền thiếu hoặc null.

### Predicate nên thuần và có kết quả rõ ràng

Một predicate thuần (*pure function*) chỉ dựa trên đầu vào được truyền vào và không tạo side effect. Điều này giúp cùng một token với cùng phiên bản quy tắc cho cùng quyết định, thuận lợi cho retry, kiểm thử và replay.

Tránh để predicate tự gọi dịch vụ bên ngoài, đọc đồng hồ hệ thống hoặc thay đổi trạng thái dùng chung mà không lưu lại kết quả. Nếu quyết định phụ thuộc dữ liệu bên ngoài như hạn mức tín dụng hoặc phiên bản chính sách, hãy coi dữ liệu đó là **đầu vào có phiên bản** của quyết định, hoặc ghi nhận quyết định đã chọn để có thể giải thích sau này.

Ví dụ, nếu một đơn hàng được định tuyến theo chính sách shipping-policy-v3, sự kiện nên lưu policyVersion hoặc decision metadata. Khi retry sau vài phút, hệ thống không nên vô tình chọn nhánh khác chỉ vì cấu hình hiện tại đã chuyển sang v4.

### Nhiều điều kiện: thứ tự ưu tiên phải rõ

Với nhiều nhánh, một router có thể dùng thứ tự ưu tiên:

```text
if order.isCancelled:
    route CANCELLED
else if order.isFraudSuspected:
    route FRAUD_REVIEW
else if order.totalVnd >= expressThreshold:
    route EXPRESS
else:
    route STANDARD
```

Nếu một đơn đồng thời bị hủy và bị nghi ngờ gian lận, nhánh nào được chọn phụ thuộc thứ tự điều kiện. Hãy thiết kế các điều kiện loại trừ nhau nếu có thể, hoặc ghi rõ ưu tiên khi chúng chồng lấp.

Với switch theo loại sự kiện, cần có nhánh mặc định cho loại chưa biết:

```text
switch event.type:
    PAYMENT_RECEIVED -> paymentFlow
    ORDER_CREATED    -> orderFlow
    ORDER_CANCELLED  -> cancellationFlow
    otherwise        -> unknownEventFlow
```

Nhánh mặc định giúp hệ thống xử lý an toàn khi producer gửi loại sự kiện mới hoặc dữ liệu sai schema. Không nên âm thầm bỏ qua loại không nhận diện nếu nghiệp vụ yêu cầu kiểm toán hoặc phản hồi lỗi.

## 4. Hợp nhánh: merge không giống join

Sau khi chọn một nhánh, kết quả thường cần trở lại pipeline chung. Nhưng từ “hợp nhánh” có thể mô tả hai cơ chế khác nhau:

**Merge (hợp luồng):** chuyển tiếp các phần tử từ nhiều nhánh vào cùng một luồng. Một nhánh phát được thì kết quả có thể đi tiếp; không nhất thiết phải đợi mọi nhánh khác.

**Join (đồng bộ/kết hợp):** chờ và kết hợp các kết quả có quan hệ với nhau, chẳng hạn cùng orderId. Nó cần biết chính xác tập đầu vào bắt buộc và điều kiện hoàn tất.

| Tiêu chí | Merge | Join |
| --- | --- | --- |
| Mục tiêu | Hợp nhiều nguồn đầu ra | Tạo kết quả từ nhiều đầu vào liên quan |
| Có cần đủ mọi nhánh? | Không nhất thiết | Thường có, theo hợp đồng join |
| Thời điểm phát | Khi một nhánh có phần tử và downstream có thể nhận | Khi đủ các phần tử/điều kiện tương ứng |
| Quan hệ giữa token | Có thể độc lập | Thường ghép theo khóa, vị trí hoặc cửa sổ |
| Ví dụ | Hợp log từ nhiều worker | Ghép đơn hàng với thanh toán cùng mã |

### Hợp nhánh của if/else

Trong branch loại trừ nhau, chỉ nhánh đã chọn tạo kết quả cho token hiện tại. Một điểm merge có thể nhận đầu ra từ cả hai nhánh về mặt topology, nhưng mỗi lần xử lý chỉ có một nhánh phát:

```mermaid
flowchart LR
    A["Order"] --> B{"Route"}
    B -->|"EXPRESS"| C["Tính phí nhanh"]
    B -->|"STANDARD"| D["Tính phí thường"]
    C --> E["Common result"]
    D --> E
    E --> F["Lưu đơn"]
```

Nếu merge được thiết kế như barrier đợi cả C và D, nó sẽ chờ mãi vì một nhánh không được chọn không phát token. Với loại đồ thị này, cần operator hợp nhất các **kết quả thay thế** (union/merge) hoặc một kiểu kết quả chung; không dùng join yêu cầu đủ hai đầu vào.

### Join của fan-out

Ngược lại, nếu một token được tách thành hai công việc bắt buộc:

```mermaid
flowchart LR
    A["Order X"] --> B["Check inventory"]
    A --> C["Authorize payment"]
    B --> D["Join by orderId"]
    C --> D
    D --> E["Confirm order"]
```

Confirm order chỉ được chạy khi có kết quả tồn kho và thanh toán tương ứng cùng orderId. Nếu một nhánh lỗi, bị hủy hoặc không bao giờ phát kết quả, join cần chính sách timeout, retry, bù trừ hoặc báo lỗi. Không nên coi việc không có token là kết quả thành công rỗng.

## 5. Hợp đồng đầu ra chung cho các nhánh

Các nhánh có thể thực hiện công việc khác nhau nhưng khi hợp nhất nên phát một **kiểu kết quả chung**. Ví dụ:

```java
enum ShippingMode {
    EXPRESS, STANDARD
}

record ShippingResult(
    String orderId,
    ShippingMode mode,
    long feeVnd,
    String decisionId
) {}
```

Nhánh giao nhanh và nhánh giao thường đều trả ShippingResult. Nút phía sau không cần biết cách tính phí nội bộ của từng nhánh; nó chỉ cần hợp đồng đầu ra.

Khi mỗi nhánh có payload khác nhau, có thể dùng tagged union/sealed type:

```java
sealed interface ReviewResult
    permits Approved, NeedsManualReview, Rejected {}

record Approved(String orderId) implements ReviewResult {}
record NeedsManualReview(String orderId, String reason)
    implements ReviewResult {}
record Rejected(String orderId, String reason)
    implements ReviewResult {}
```

Nhờ có tag/kiểu cụ thể, downstream biết kết quả đến từ trường hợp nào và xử lý theo loại kết quả. Nếu dùng một map tùy ý, consumer có thể thiếu trường hoặc diễn giải sai loại payload.

Một hợp đồng hợp nhánh nên có:

- **Correlation key:** ví dụ orderId, để không ghép kết quả của hai yêu cầu khác nhau;
- **Branch ID hoặc decision:** nhánh nào đã được chọn;
- **Schema chung:** trường bắt buộc, nullable và kiểu dữ liệu;
- **Decision metadata:** rule/policy version, lý do chọn nhánh nếu cần kiểm toán;
- **Terminal semantics:** nhánh được chọn kết thúc bình thường, thất bại hay bị hủy;
- **Idempotency key:** tránh áp dụng side effect nhiều lần khi retry.

## 6. Ví dụ Java 17: chọn một nhánh với CompletableFuture

CompletableFuture cho phép mô tả một quyết định bất đồng bộ rồi tạo đúng một chuỗi công việc theo nhánh. thenCompose phù hợp khi kết quả của bước trước quyết định future nào cần thực thi tiếp.

Ví dụ dịch vụ chọn phương thức giao hàng theo tổng giá trị đơn:

```java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

public class ConditionalRouteDemo {
    record Order(String id, long totalVnd) {}

    enum ShippingMode {
        EXPRESS, STANDARD
    }

    record ShippingResult(
        String orderId,
        ShippingMode mode,
        long feeVnd
    ) {}

    static ShippingMode chooseMode(Order order) {
        return order.totalVnd() >= 1_000_000
            ? ShippingMode.EXPRESS
            : ShippingMode.STANDARD;
    }

    static CompletableFuture<ShippingResult> quoteExpress(
        Order order, ExecutorService executor
    ) {
        return CompletableFuture.supplyAsync(
            () -> new ShippingResult(order.id(), ShippingMode.EXPRESS, 0),
            executor
        );
    }

    static CompletableFuture<ShippingResult> quoteStandard(
        Order order, ExecutorService executor
    ) {
        return CompletableFuture.supplyAsync(
            () -> new ShippingResult(order.id(), ShippingMode.STANDARD, 30_000),
            executor
        );
    }

    static CompletableFuture<String> process(
        Order order, ExecutorService executor
    ) {
        return CompletableFuture
            .supplyAsync(() -> chooseMode(order), executor)
            .thenCompose(mode -> {
                // Chỉ future của nhánh được chọn được tạo và thực thi.
                if (mode == ShippingMode.EXPRESS) {
                    return quoteExpress(order, executor);
                }
                return quoteStandard(order, executor);
            })
            // Hai nhánh hội tụ tại cùng một continuation.
            .thenApply(result ->
                "Order " + result.orderId()
                    + " uses " + result.mode()
                    + ", fee = " + result.feeVnd() + " VND"
            );
    }

    public static void main(String[] args) {
        ExecutorService executor = Executors.newFixedThreadPool(2);
        try {
            Order expressOrder = new Order("O-100", 1_500_000);
            Order standardOrder = new Order("O-101", 250_000);

            System.out.println(process(expressOrder, executor).join());
            System.out.println(process(standardOrder, executor).join());
        } finally {
            executor.shutdown();
        }
    }
}
```

Kết quả:

```text
Order O-100 uses EXPRESS, fee = 0 VND
Order O-101 uses STANDARD, fee = 30000 VND
```

Trong ví dụ:

1. chooseMode tạo quyết định từ dữ liệu đơn hàng.
2. thenCompose chọn future của nhánh EXPRESS hoặc STANDARD.
3. Chỉ nhánh được chọn chạy; nhánh còn lại không phải một công việc đang chờ.
4. thenApply là bước chung sau hợp nhánh, nhận cùng kiểu ShippingResult.

thenCompose làm phẳng CompletableFuture<CompletableFuture<T>> thành CompletableFuture<T>, giúp biểu diễn một phụ thuộc mà nhánh kế tiếp chỉ biết sau khi có kết quả điều kiện.

**Lưu ý:** ví dụ minh họa cấu trúc phụ thuộc, không phải hệ thống giao hàng thực. Trong production, cần xử lý phí, timeout, retry, lỗi dịch vụ và decision metadata. join ở main chỉ chờ kết quả để in demo; không nên chặn thread xử lý trong một pipeline bất đồng bộ đang phục vụ nhiều yêu cầu.

### Nếu cần chạy nhiều nhánh rồi mới hợp kết quả

Đó là fan-out và join, không phải if/else. Ví dụ:

```java
CompletableFuture<InventoryResult> inventory =
    checkInventory(order, executor);

CompletableFuture<PaymentResult> payment =
    authorizePayment(order, executor);

CompletableFuture<Confirmation> confirmation =
    inventory.thenCombine(payment, (stock, paid) -> {
        if (!stock.available() || !paid.authorized()) {
            throw new IllegalStateException("Order cannot be confirmed");
        }
        return new Confirmation(order.id(), "CONFIRMED");
    });
```

Ở đây cả hai nhánh đều được khởi chạy; thenCombine chờ cả hai future hoàn tất thành công. Nếu một nhánh thất bại, future kết hợp cũng hoàn tất ngoại lệ trừ khi ta bổ sung chính sách phục hồi.

## 7. Branching trong pipeline Reactive Streams

Reactive Streams định nghĩa giao thức Publisher–Subscriber, request(n), onNext, onComplete và onError; bản thân giao diện chuẩn không cung cấp một bộ operator filter, partition, merge đầy đủ như các thư viện xử lý luồng. Những operator này thường đến từ framework xây dựng trên Reactive Streams.

Một pipeline có thể biểu diễn ý tưởng định tuyến như sau:

```text
orders
  -> validate
  -> route by totalVnd
       ├─ totalVnd >= threshold -> expressFlow
       └─ otherwise             -> standardFlow
  -> merge selected branch outputs
  -> persist
```

Khi dùng một thư viện cụ thể, hãy chọn operator có ngữ nghĩa đúng:

- **filter(predicate):** chỉ giữ phần tử thỏa điều kiện; không tự phát nhánh cho phần tử bị loại.
- **partition hoặc hai filter đối nghịch:** tách phần tử thành hai luồng theo predicate.
- **flatMap/concatMap:** ánh xạ mỗi phần tử sang một publisher con; flatMap thường cho phép interleaving, còn concatMap giữ thứ tự xử lý tuần tự theo hợp đồng thư viện.
- **merge:** hợp các luồng đầu ra có thể phát xen kẽ.
- **switchIfEmpty hoặc operator tương đương:** chọn nguồn dự phòng khi luồng chính hoàn tất mà không phát phần tử; cần phân biệt empty completion với lỗi.

Tên và chi tiết operator thay đổi giữa các thư viện. Cần kiểm tra cách operator xử lý cancellation, lỗi, prefetch, concurrency và thứ tự.

### Backpressure khi định tuyến

Một router không làm mất đi yêu cầu backpressure. Nếu nhánh EXPRESS xử lý chậm, buffer của nhánh đó có thể tăng dù nhánh STANDARD vẫn còn năng lực. Tùy framework, demand có thể được truyền ngược qua nhánh, buffer có giới hạn, hoặc hệ thống phải chọn chính sách overflow.

Nếu hai nhánh có tải rất khác nhau, hãy quan sát riêng:

- Số token được route vào mỗi nhánh;
- Queue depth và thời gian chờ của từng nhánh;
- Tốc độ xử lý và lỗi theo từng loại route;
- Số yêu cầu bị timeout hoặc bị hủy;
- Số kết quả chờ tại điểm merge.

Không nên dùng một buffer vô hạn để che việc một nhánh luôn chậm hơn tốc độ dữ liệu đi vào.

## 8. Những trạng thái cần xử lý khi nhánh kết thúc

Một nhánh có thể không phát kết quả vì nhiều lý do. Hợp nhánh phải hiểu đúng trạng thái:

| Trạng thái nhánh | Ý nghĩa | Cách xử lý thường gặp |
| --- | --- | --- |
| **Không được chọn** | Predicate đã route token sang nhánh khác | Không chờ nhánh này; merge kết quả thay thế từ nhánh được chọn |
| **Được chọn nhưng chưa có kết quả** | Nhánh đang xử lý hoặc đang chờ I/O | Chờ theo timeout/cancellation policy |
| **Hoàn tất rỗng** | Nhánh được chọn nhưng không phát phần tử nào | Xử lý empty theo hợp đồng: kết quả không tìm thấy, fallback hoặc lỗi nghiệp vụ |
| **Hoàn tất có kết quả** | Nhánh phát kết quả hợp lệ | Đưa kết quả vào điểm hợp nhánh |
| **Thất bại** | Nhánh kết thúc bằng lỗi | Retry, fallback, dead-letter hoặc lan truyền lỗi |
| **Bị hủy** | Công việc không còn được yêu cầu hoặc bị hủy bởi downstream | Giải phóng tài nguyên và ghi nhận trạng thái hủy |

Đặc biệt, **không được chọn** khác với **được chọn nhưng hoàn tất rỗng**. Trường hợp đầu là quyết định routing; trường hợp sau là kết quả của một nhánh đã chạy. Nếu cả hai cùng bị biểu diễn bằng một luồng không phát phần tử, downstream có thể không phân biệt được lý do.

Có thể dùng một kết quả tường minh:

```java
sealed interface BranchOutcome<T>
    permits SelectedValue, SelectedEmpty, NotSelected {}

record SelectedValue<T>(T value) implements BranchOutcome<T> {}
record SelectedEmpty<T>(String reason) implements BranchOutcome<T> {}
record NotSelected<T>(String selectedBranch) implements BranchOutcome<T> {}
```

Đây là kiểu minh họa. Một ứng dụng có thể dùng Optional, Either, Result, sealed interface hoặc metadata riêng, nhưng cần giữ đủ thông tin để phân biệt trạng thái mà nghiệp vụ quan tâm.

### Lỗi và fallback

Nếu nhánh giao nhanh gọi dịch vụ bên ngoài và bị lỗi, có thể:

- Thử lại với giới hạn số lần và backoff;
- Chuyển sang dịch vụ dự phòng nếu chính sách cho phép;
- Đưa yêu cầu vào dead-letter queue để xử lý sau;
- Báo lỗi cho caller và kết thúc yêu cầu.

Không nên tự động chuyển từ EXPRESS sang STANDARD khi EXPRESS lỗi nếu điều đó làm vi phạm cam kết thời gian hoặc chi phí. Fallback là **quyết định nghiệp vụ**, cần được ghi nhận và có thể kiểm toán.

## 9. Nhánh điều kiện trong hệ phân tán

Khi các nhánh chạy trên nhiều worker hoặc dịch vụ, quyết định routing và hợp nhánh cần thêm metadata:

1. **Correlation ID:** gắn cùng một requestId/orderId vào mọi kết quả liên quan.
2. **Branch ID:** cho biết kết quả thuộc nhánh nào, tránh trộn đầu ra từ các lần xử lý khác nhau.
3. **Decision version:** lưu phiên bản rule/config đã dùng để quyết định.
4. **Idempotency key:** bảo vệ side effect khi nhánh được retry.
5. **Deadline/timeout:** tránh giữ trạng thái join vô hạn khi một nhánh không trả kết quả.
6. **State persistence:** lưu nhánh đã chọn, trạng thái đã hoàn tất và kết quả đã nhận nếu cần phục hồi sau sự cố.

### Ghép kết quả theo khóa

Nếu nhiều yêu cầu chạy đồng thời, một join không được chỉ đếm “đã nhận hai kết quả”. Nó phải xác nhận hai kết quả thuộc **cùng một yêu cầu**:

```text
joinState["O-100"] = {
    inventory: received,
    payment: pending
}

joinState["O-101"] = {
    inventory: received,
    payment: received
}
```

O-101 có thể đủ điều kiện xác nhận; O-100 vẫn phải chờ thanh toán. Không được ghép kết quả tồn kho của O-100 với thanh toán của O-101.

### Fan-out và hoàn tất tập nhánh

Với nhánh động, số nhánh có thể được xác định từ dữ liệu runtime. Một bước tổng hợp cần biết:

- Khi nào upstream **đã tạo xong tập nhánh**;
- Có bao nhiêu nhánh bắt buộc;
- Nhánh nào tùy chọn hoặc được bỏ qua;
- Điều kiện nào cho phép phát kết quả tổng hợp;
- Cách xử lý nhánh lỗi, duplicate hoặc đến muộn.

Chỉ đếm số nhánh đã hoàn tất là chưa đủ nếu upstream vẫn có thể tạo thêm nhánh mới. Cần một tín hiệu hoặc trạng thái đóng tập công việc (*fan-out closed*) trước khi kết luận join đã nhận đủ kết quả.

## 10. Kiểm thử nhánh và hợp nhánh

Một bài test chỉ kiểm tra nhánh phổ biến sẽ bỏ sót nhiều lỗi. Nên bao phủ:

| Ca kiểm thử | Điều cần xác minh |
| --- | --- |
| Predicate đúng | Token đi đúng nhánh |
| Predicate sai | Token đi vào nhánh thay thế |
| Giá trị đúng bằng ngưỡng | Quy tắc >= hay > được thực hiện đúng |
| Trường thiếu/null | Validation hoặc default theo schema, không route ngẫu nhiên |
| Loại sự kiện chưa biết | Đi vào nhánh mặc định hoặc dead-letter |
| Nhánh được chọn hoàn tất rỗng | Merge/fallback xử lý đúng empty completion |
| Nhánh không được chọn | Không có join chờ nhánh đó |
| Nhánh được chọn thất bại | Retry/fallback/error theo chính sách |
| Hai yêu cầu chạy xen kẽ | Correlation key không ghép chéo |
| Retry cùng một token | Side effect không bị lặp ngoài ý muốn |
| Nhánh chậm và buffer đầy | Backpressure/timeout hoạt động đúng |
| Tập fan-out đóng muộn | Join không phát kết quả quá sớm |

Với predicate thuần, hãy kiểm thử bảng giá trị biên và property-based test nếu điều kiện có nhiều tổ hợp. Với pipeline bất đồng bộ, dùng scheduler/clock giả lập nếu framework hỗ trợ để kiểm tra timeout, thứ tự hoàn tất và cancellation mà không phụ thuộc thời gian thực của máy.

## 11. Lỗi thiết kế thường gặp

| Lỗi | Hệ quả | Cách khắc phục |
| --- | --- | --- |
| Dùng join cho hai nhánh if/else loại trừ nhau | Nút hợp nhánh chờ mãi nhánh không được chọn | Dùng merge/union cho kết quả thay thế |
| Dùng merge khi cần đủ kết quả của nhiều nhánh | Kết quả được phát khi mới có một phần | Dùng join/barrier theo khóa |
| Chỉ dùng filter nhưng mong xử lý cả phần tử bị loại | Dữ liệu không hợp lệ biến mất | Route thành hai luồng hoặc dùng dead-letter |
| Predicate phụ thuộc cấu hình thay đổi nhưng không lưu version | Retry có thể chọn nhánh khác | Gắn decision/version vào metadata |
| Ghép kết quả chỉ bằng thứ tự đến | Kết quả của hai yêu cầu bị trộn | Ghép theo correlation key |
| Nhánh lỗi bị coi như nhánh rỗng | Mất nguyên nhân thất bại, tạo kết quả sai | Phân biệt empty, error và not-selected |
| Không giới hạn concurrency/buffer theo nhánh | Nhánh chậm làm tăng bộ nhớ | Giới hạn tải và áp dụng backpressure |
| Fallback tự động không theo nghiệp vụ | Thay đổi chi phí hoặc cam kết dịch vụ | Định nghĩa và ghi nhận chính sách fallback |
| Fan-out chưa đóng nhưng join đã phát kết quả | Bỏ sót nhánh được tạo muộn | Có tín hiệu đóng tập nhánh trước khi hoàn tất |

## 12. Bài tập tự kiểm tra

**Câu 1.** Một đơn hàng chỉ chọn EXPRESS hoặc STANDARD. Bước hợp nhánh có nên chờ cả hai nhánh phát kết quả không?

*Đáp án:* Không. Đây là hai nhánh loại trừ nhau. Chỉ nhánh được chọn tạo kết quả; dùng merge/union để đưa kết quả về luồng chung.

**Câu 2.** Một đơn hàng tạo hai công việc bắt buộc: kiểm tra kho và xác thực thanh toán. Nên dùng merge hay join trước khi xác nhận?

*Đáp án:* Join, vì cần cả hai kết quả có cùng khóa đơn hàng. Merge chỉ hợp luồng và không tự đợi đủ hai kết quả.

**Câu 3.** Một nhánh được chọn, chạy thành công nhưng không phát phần tử. Trạng thái này có giống nhánh không được chọn không?

*Đáp án:* Không. Nhánh được chọn đã thực thi và hoàn tất rỗng; nhánh không được chọn không chạy. Hợp đồng nên biểu diễn hai trường hợp riêng nếu downstream cần phân biệt.

**Câu 4.** Một router dùng totalVnd >= 1_000_000. Đơn hàng có tổng tiền đúng 1.000.000 sẽ đi đâu?

*Đáp án:* Nhánh EXPRESS, vì điều kiện dùng >=. Đây là ca biên cần có trong kiểm thử.

**Câu 5.** Hai kết quả InventoryReady và PaymentApproved cùng đến một join. Có thể ghép theo thứ tự đến không?

*Đáp án:* Không an toàn nếu có nhiều đơn đồng thời. Cần ghép theo orderId hoặc correlation key tương ứng.

**Câu 6.** Một nhánh EXPRESS lỗi và hệ thống chuyển sang STANDARD. Điều gì cần được lưu?

*Đáp án:* Decision/fallback metadata, nguyên nhân lỗi, phiên bản policy, correlation ID và trạng thái retry để có thể kiểm toán và tránh side effect lặp.

## Ghi nhớ

**Nhánh điều kiện** chọn đường đi cho token theo predicate; **routing** đưa token tới cổng phù hợp; **fan-out** tạo nhiều công việc; **merge** hợp các đầu ra thay thế hoặc độc lập; **join** chờ và kết hợp các kết quả có quan hệ. Phân biệt đúng các cơ chế này giúp tránh chờ nhánh không được chọn hoặc phát kết quả khi chưa đủ dữ liệu.

Trong một pipeline dataflow đáng tin cậy, hãy làm rõ predicate và phiên bản chính sách, hợp đồng đầu ra chung, correlation key, trạng thái empty/error/cancelled, giới hạn buffer và điều kiện hoàn tất tập nhánh. Khi các quyết định đó được mô tả tường minh, đồ thị động có thể định tuyến linh hoạt mà vẫn giữ được tính đúng đắn, khả năng quan sát và khả năng phục hồi.
