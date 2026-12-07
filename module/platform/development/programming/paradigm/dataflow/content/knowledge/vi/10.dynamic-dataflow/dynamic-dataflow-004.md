# Kích hoạt lặp lại và gắn nhãn cho các lần tính toán

## 1. Vì sao một nút cần được kích hoạt nhiều lần?

Trong **Dataflow Programming**, một nút xử lý được kích hoạt khi dữ liệu đầu vào mà nó cần đã sẵn sàng. Với đồ thị nhỏ và dữ liệu hữu hạn, ta có thể nhìn mỗi nút như một phép tính chạy một lần. Nhưng trong hệ thống thực tế, cùng một logic thường phải xử lý **nhiều yêu cầu, nhiều bản ghi hoặc nhiều vòng lặp** trong suốt vòng đời của chương trình.

Ví dụ, một nút `CalculatePrice` có thể được gọi cho hàng nghìn đơn hàng. Các lần tính toán có thể diễn ra đồng thời, hoàn tất theo thứ tự khác nhau và có những nhánh xử lý riêng. Nếu chỉ nhận diện kết quả bằng tên nút `CalculatePrice`, hệ thống không biết kết quả nào thuộc về đơn hàng hoặc lần kích hoạt nào.

**Kích hoạt lặp lại (repeated activation/firing)** là việc một actor hoặc nút xử lý được kích hoạt nhiều lần khi có các bộ dữ liệu đầu vào mới thỏa điều kiện chạy. **Gắn nhãn (tagging)** là việc mang theo metadata nhận diện ngữ cảnh của một lần kích hoạt, chẳng hạn mã workflow, mã yêu cầu, số lần lặp hoặc nhánh xử lý. Nhờ đó, kết quả của các nhánh có thể được ghép đúng với nhau dù chúng chạy song song.

```mermaid
flowchart LR
    input["Các yêu cầu mới"] --> actor["Actor: CalculatePrice"]
    actor --> a["Activation A<br/>tag = (run-1, A)"]
    actor --> b["Activation B<br/>tag = (run-1, B)"]
    actor --> c["Activation C<br/>tag = (run-1, C)"]
    a --> out["Các kết quả có tag"]
    b --> out
    c --> out
```

Điểm quan trọng là **một định nghĩa actor có thể được tái sử dụng cho nhiều activation**, nhưng mỗi activation phải có dữ liệu và trạng thái thuộc đúng ngữ cảnh của nó. Việc một activation hoàn tất không được làm mất hoặc ghi đè dữ liệu của activation khác.

Trong module **DATAFLOW_PROGRAMMING**, cách nhìn này bổ sung cho mô hình đồ thị và pipeline: quan hệ phụ thuộc vẫn quyết định khi nào một phép tính có thể chạy, còn tag giúp phân biệt **bộ dữ liệu nào đang đi qua cùng một đồ thị**.

## 2. Phân biệt nút, activation và lần lặp

Ba khái niệm sau không nên dùng thay thế cho nhau:

| Khái niệm | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Actor/node** | Định nghĩa logic xử lý và các cổng vào/ra. | `CalculatePrice` nhận một đơn hàng và trả giá. |
| **Activation/firing instance** | Một lần thực thi cụ thể của actor với một bộ input/context. | Tính giá cho đơn `O-101` trong workflow run `R-7`. |
| **Iteration** | Một bước trong chuỗi lặp của cùng một phép tính hoặc workflow. | Lần cập nhật thứ 4 của thuật toán tối ưu. |

Một actor có thể có nhiều activation đang chờ hoặc đang chạy. Một activation có thể tạo ra nhiều activation con. Một workflow có thể lặp nhiều iteration, và trong mỗi iteration có nhiều actor khác nhau.

Ví dụ:

```text
Workflow run R-7
  Activation A: ValidateOrder, tag=(R-7, A)
  Activation B: CalculatePrice, tag=(R-7, B)
  Activation C: CheckStock, tag=(R-7, C)
  Activation D: Recalculate, tag=(R-7, iteration=2)
```

**Tag không phải là tên actor.** Actor mô tả việc cần làm; tag mô tả ngữ cảnh của lần làm cụ thể. Nhiều activation có thể dùng cùng một actor nhưng phải có tag khác nhau nếu chúng thuộc các yêu cầu hoặc vòng lặp khác nhau.

### 2.1. Firing rule trong đồ thị nhiều activation

Trong một mô hình dataflow có gắn tag, một actor thường chỉ được kích hoạt khi có đủ token đầu vào **thuộc cùng một ngữ cảnh tương thích**. Ví dụ, actor Join cần một token giá và một token tồn kho cho cùng đơn hàng:

```mermaid
flowchart LR
    p["Price(tag=R1/A)"] --> j["Join"]
    s["Stock(tag=R1/A)"] --> j
    j --> d["Decision(tag=R1/A)"]
    p2["Price(tag=R1/B)"] --> j2["Join"]
    s2["Stock(tag=R1/B)"] --> j2
    j2 --> d2["Decision(tag=R1/B)"]
```

Join của activation A không được lấy giá của A rồi ghép với tồn kho của B. Vì thế, ngoài điều kiện “đã có đủ số token”, hệ thống còn phải kiểm tra **tag có khớp theo quy tắc ghép hay không**.

Quy tắc cụ thể phụ thuộc mô hình và runtime. Một số hệ thống dùng tag chính xác; một số dùng tag phân cấp, cửa sổ hoặc quy tắc matching riêng. Khi thiết kế, phải nêu rõ điều kiện tương thích thay vì giả định mọi tag đều là một chuỗi đơn giản.

## 3. Tag là gì và nên chứa thông tin nào?

**Tag** là metadata gắn với token hoặc activation để xác định ngữ cảnh thực thi. Tag không nhất thiết là một trường duy nhất; nó có thể là một cấu trúc gồm nhiều thành phần.

Một tag cho xử lý đơn hàng có thể gồm:

```text
tag = {
  workflowRunId: "run-2026-001",
  activationId:  "act-00042",
  businessKey:   "order-901",
  iteration:     2,
  branch:        "pricing"
}
```

Ý nghĩa từng trường:

- **workflowRunId:** nhận diện một lần chạy workflow tổng thể.
- **activationId:** nhận diện một lần kích hoạt cụ thể, tránh nhầm hai lần chạy cùng actor.
- **businessKey:** định danh đối tượng nghiệp vụ như đơn hàng, tài khoản hoặc thiết bị.
- **iteration:** số vòng lặp hoặc phiên bản bước tính trong cùng workflow.
- **branch:** nhãn nhánh nếu một workflow tạo nhiều nhánh có vòng đời độc lập.

Không phải ứng dụng nào cũng cần đủ các trường. Tag tốt là tag chứa **đúng thông tin cần cho matching, tracing và lifecycle**, tránh đưa dữ liệu lớn hoặc bí mật vào metadata.

### 3.1. Phân biệt tag, business key và partition key

Ba loại khóa có thể có giá trị giống nhau trong trường hợp đơn giản, nhưng mục đích khác nhau:

| Loại | Trả lời câu hỏi | Ví dụ |
| --- | --- | --- |
| **Business key** | Dữ liệu thuộc thực thể nghiệp vụ nào? | `customerId=C-10`. |
| **Activation tag** | Dữ liệu thuộc lần chạy/iteration nào? | `(runId=R-1, activation=42, iteration=3)`. |
| **Partition key** | Dữ liệu được định tuyến đến partition/worker nào? | `hash(customerId) mod P`. |

Hai lần cập nhật cùng khách hàng có thể có cùng `customerId` nhưng khác `activationId`. Chúng có thể được định tuyến đến cùng partition để quản lý state theo khách hàng, nhưng **không được ghép kết quả của hai activation thành một lần tính** trừ khi nghiệp vụ yêu cầu.

Ngược lại, cùng một activation có thể đi qua nhiều partition nếu graph phân tán và có bước exchange. Vì vậy, tag không nên bị đồng nhất với vị trí thực thi.

### 3.2. Tag nên ổn định trong phạm vi nào?

Tag phải được tạo tại điểm bắt đầu một activation và được truyền theo các cạnh có liên quan. Khi một nhánh tạo kết quả cho activation đó, nó phải giữ hoặc dẫn xuất tag theo hợp đồng. Khi bắt đầu một activation con hay iteration mới, runtime hoặc actor điều phối tạo tag mới có quan hệ với tag cha.

Ví dụ:

```text
Parent tag: (run=R-7, activation=A)

Children:
  (run=R-7, activation=A/price)
  (run=R-7, activation=A/stock)

Iteration:
  (run=R-7, activation=A, iteration=1)
  (run=R-7, activation=A, iteration=2)
```

Một tag phải đủ ổn định để các nhánh có thể đối chiếu, nhưng không được tái sử dụng cho hai lần tính độc lập còn có thể cùng tồn tại. Nếu tái sử dụng tag quá sớm, kết quả đến muộn của lần trước có thể bị ghép nhầm với lần mới.

## 4. Kích hoạt lặp lại và tính tái nhập (reentrancy)

Một actor được gọi là **reentrant** khi cùng định nghĩa xử lý có thể được sử dụng đồng thời bởi nhiều activation mà không làm các lần chạy ảnh hưởng lẫn nhau. Điều này thường đạt được khi:

- Dữ liệu đầu vào được truyền qua tham số hoặc token thay vì biến toàn cục dùng chung.
- Biến tạm và state riêng của activation được tạo theo lần gọi.
- Nếu có state dùng chung, quyền sở hữu và đồng bộ được thiết kế rõ.
- Kết quả được phát kèm tag tương ứng.

Ví dụ, phép tính thuần `calculateTotal(order)` có thể được gọi đồng thời cho nhiều đơn hàng nếu nó không sửa input hoặc state dùng chung. Ngược lại, một actor sử dụng một trường `currentOrder` mutable cho mọi activation sẽ không an toàn nếu hai lần chạy xen kẽ.

```java
// Mẫu nguy hiểm: state dùng chung cho mọi activation.
final class UnsafeCalculator {
    private String currentOrderId;

    int calculate(String orderId, int quantity, int unitPrice) {
        currentOrderId = orderId;
        int total = quantity * unitPrice;
        // Một activation khác có thể ghi đè currentOrderId ở đây.
        System.out.println("order=" + currentOrderId);
        return total;
    }
}
```

Sửa theo hướng không chia sẻ biến tạm:

```java
record PriceResult(String orderId, int total) {}

final class SafeCalculator {
    PriceResult calculate(String orderId, int quantity, int unitPrice) {
        return new PriceResult(orderId, quantity * unitPrice);
    }
}
```

Trong ví dụ thứ hai, dữ liệu của mỗi lần gọi nằm trong biến cục bộ và kết quả được trả về như một value object. Nếu cần tag, có thể đưa tag vào input/output record thay vì lưu “activation hiện tại” trong field của actor.

**Reentrancy không đồng nghĩa thread-safety tự động.** Một actor có thể được thiết kế không chia sẻ biến tạm nhưng vẫn gọi database client hoặc cache không thread-safe. Phải xét toàn bộ dependency và side effect của nó.

## 5. Gắn tag qua fan-out, fan-in và join

Khi một token được chia thành nhiều nhánh, mỗi nhánh phải giữ được ngữ cảnh của activation gốc. Khi hợp nhất, operator đối chiếu tag để bảo đảm các kết quả cùng một lần chạy.

Ví dụ, một activation đơn hàng có tag `T` tách thành nhánh giá và tồn kho:

```mermaid
flowchart LR
    order["Order(tag=T)"] --> split["Fan-out"]
    split --> price["Price task"]
    split --> stock["Stock task"]
    price --> pr["PriceResult(tag=T)"]
    stock --> sr["StockResult(tag=T)"]
    pr --> join["Join by tag"]
    sr --> join
    join --> decision["Decision(tag=T)"]
```

Quy tắc:

1. Khi fan-out, tag của activation được sao chép hoặc dẫn xuất theo quy tắc đã định nghĩa.
2. Mỗi nhánh chỉ phát kết quả thuộc tag của input mà nó xử lý.
3. Join chỉ ghép các kết quả có tag tương thích.
4. Khi một activation đã hoàn tất hoặc bị hủy, các token chờ mang tag đó phải được giải phóng hoặc xử lý theo chính sách lỗi.
5. Một kết quả đến muộn sau khi activation đã đóng phải được nhận diện là stale/late, không tự ghép vào activation mới.

### 5.1. Exact match và hierarchical match

**Exact match** yêu cầu toàn bộ tag bằng nhau. Cách này dễ kiểm tra khi các nhánh của cùng một activation giữ nguyên tag.

**Hierarchical match** cho phép một tag cha liên hệ với nhiều tag con. Ví dụ, activation cha `R/A` sinh hai child `R/A/price` và `R/A/stock`. Join có thể đợi tập con được khai báo hoàn tất thay vì yêu cầu hai tag con giống hệt nhau.

Không nên tự ý bỏ một phần tag khi so sánh. Nếu bỏ `iteration`, kết quả iteration 1 có thể ghép với iteration 2; nếu bỏ `tenantId`, dữ liệu của hai tenant có thể bị trộn. Quy tắc matching phải chỉ rõ trường nào dùng để ghép và trường nào chỉ phục vụ tracing.

### 5.2. Fan-out động có số nhánh thay đổi

Trong dynamic dataflow, một activation có thể tạo số nhánh phụ thuộc dữ liệu, chẳng hạn một đơn hàng có 1, 3 hoặc 20 dòng sản phẩm. Khi đó, join không thể chỉ chờ một số nhánh cố định nếu số nhánh chưa biết trước.

Một hợp đồng thường cần:

- Tag cha nhận diện activation.
- ID riêng cho mỗi child.
- Thông tin số lượng child dự kiến hoặc một tín hiệu **fan-out complete**.
- Chính sách lỗi/timeout cho child bị thiếu.
- Điều kiện hoàn tất join khi toàn bộ child đã kết thúc.

Nếu không có tín hiệu cho biết fan-out đã tạo đủ child, join có thể chờ mãi vì không biết liệu còn một nhánh chưa được tạo hay không.

## 6. Tag trong vòng lặp và tính toán lặp

Một số bài toán cần lặp cho tới khi đạt điều kiện dừng: tối ưu hóa, lan truyền trạng thái, phân tích đồ thị, tính hội tụ hoặc thử lại theo chính sách. Tag giúp phân biệt dữ liệu của từng vòng.

Giả sử thuật toán cập nhật giá trị `x` theo:

\[
x_{n+1}=f(x_n).
\]

Mỗi iteration có tag riêng:

```text
(run=R1, iteration=0) -> x0
(run=R1, iteration=1) -> x1
(run=R1, iteration=2) -> x2
...
```

Khi tính `x_{n+1}`, đầu vào phải thuộc iteration `n`; đầu ra phải được gắn iteration `n+1`. Nếu một phép tính chậm từ iteration 2 hoàn tất sau khi workflow đã đi tới iteration 5, nó không được ghi đè kết quả hiện tại.

```mermaid
flowchart LR
    x0["x0<br/>tag n=0"] --> f1["f"]
    f1 --> x1["x1<br/>tag n=1"]
    x1 --> f2["f"]
    f2 --> x2["x2<br/>tag n=2"]
    x2 --> check{"Converged?"}
    check -->|"No"| f3["f / next iteration"]
    f3 --> xn["x(n+1)"]
    xn --> check
    check -->|"Yes"| done["Final result"]
```

Tag iteration không thay thế điều kiện hội tụ. Nó chỉ cho biết kết quả thuộc vòng nào. Thuật toán vẫn cần:

- Giá trị ban đầu và quy tắc tạo iteration đầu tiên.
- Điều kiện tiếp tục hoặc dừng.
- Giới hạn số iteration để phòng lặp vô hạn.
- Chính sách khi một iteration lỗi hoặc timeout.
- Quy tắc xử lý kết quả đến trễ từ iteration cũ.

### 6.1. Vòng lặp tuần tự và vòng lặp song song

Nếu `x_{n+1}` phụ thuộc `x_n`, các iteration của **cùng một chuỗi** phải tôn trọng quan hệ phụ thuộc. Không thể chạy iteration 5 trước khi có dữ liệu cần thiết từ iteration 4.

Tuy nhiên, có thể chạy song song nhiều chuỗi độc lập:

```text
Run A: A0 -> A1 -> A2 -> A3
Run B: B0 -> B1 -> B2 -> B3
Run C: C0 -> C1 -> C2 -> C3
```

Mỗi run có tag riêng, mỗi iteration có số thứ tự riêng. Nếu các lần chạy dùng chung actor reentrant và input/state tách biệt, scheduler có thể xen kẽ hoặc chạy đồng thời các chuỗi.

### 6.2. Nested iteration và tag phân cấp

Một workflow có thể có vòng lặp ngoài theo lần thử và vòng lặp trong theo bước tối ưu:

```text
tag = (runId, retryAttempt, iteration)

(R1, retry=0, iteration=0)
(R1, retry=0, iteration=1)
(R1, retry=1, iteration=0)
(R1, retry=1, iteration=1)
```

Khi retry toàn bộ workflow, cần phân biệt **retry attempt** với **iteration thuật toán**. Nếu chỉ tăng iteration, kết quả đến muộn của attempt cũ có thể bị hiểu là kết quả hợp lệ của attempt mới.

## 7. Ví dụ Java 17: tag các lần tính và ghép kết quả đúng activation

Ví dụ dưới đây tạo hai activation cho cùng một loại actor. Mỗi activation có tag riêng, hai nhánh giá và tồn kho chạy bất đồng bộ, rồi ghép kết quả bằng tag.

```mermaid
flowchart TB
    A["Order A<br/>tag=(run-1, activation-1)"] --> P1["Price"]
    A --> S1["Stock"]
    B["Order B<br/>tag=(run-1, activation-2)"] --> P2["Price"]
    B --> S2["Stock"]
    P1 --> J1["Join by tag A"]
    S1 --> J1
    P2 --> J2["Join by tag B"]
    S2 --> J2
```

Mã **Java 17+**, có thể lưu thành `TaggedActivationDemo.java`:

```java
import java.util.List;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionStage;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;

public class TaggedActivationDemo {
    record Tag(String runId, String activationId, int iteration) {}
    record Tagged<T>(Tag tag, T value) {}
    record Order(String orderId, String sku, int quantity) {}
    record Price(long cents) {}
    record Stock(boolean available) {}
    record Decision(String orderId, long totalCents, String status) {}

    static <T> CompletableFuture<Tagged<T>> submit(
            Tag tag, java.util.function.Supplier<T> action,
            ExecutorService executor) {
        return CompletableFuture.supplyAsync(
                () -> new Tagged<>(tag, action.get()), executor);
    }

    static CompletionStage<Tagged<Decision>> process(
            Tagged<Order> input, ExecutorService executor) {
        Tag tag = input.tag();
        Order order = input.value();

        CompletableFuture<Tagged<Price>> price = submit(
                tag,
                () -> new Price(order.quantity() * priceFor(order.sku())),
                executor);

        CompletableFuture<Tagged<Stock>> stock = submit(
                tag,
                () -> new Stock(stockAvailable(order.sku())),
                executor);

        return price.thenCombine(stock, (p, s) -> {
            // Phòng vệ hợp đồng: chỉ ghép kết quả cùng activation/iteration.
            if (!p.tag().equals(s.tag())) {
                throw new IllegalStateException("Mismatched activation tags");
            }
            String status = s.value().available() ? "READY" : "OUT_OF_STOCK";
            Decision decision = new Decision(
                    order.orderId(), p.value().cents(), status);
            return new Tagged<>(tag, decision);
        });
    }

    static long priceFor(String sku) {
        return switch (sku) {
            case "SKU-A" -> 500L;
            case "SKU-B" -> 800L;
            default -> throw new IllegalArgumentException("Unknown SKU");
        };
    }

    static boolean stockAvailable(String sku) {
        return !sku.equals("SKU-B");
    }

    public static void main(String[] args) throws Exception {
        ExecutorService pool = Executors.newFixedThreadPool(4);
        try {
            List<Tagged<Order>> activations = List.of(
                    new Tagged<>(
                            new Tag("run-1", "activation-1", 0),
                            new Order("O-101", "SKU-A", 2)),
                    new Tagged<>(
                            new Tag("run-1", "activation-2", 0),
                            new Order("O-102", "SKU-B", 1)));

            List<CompletableFuture<Tagged<Decision>>> futures =
                    activations.stream()
                            .map(a -> process(a, pool).toCompletableFuture())
                            .toList();

            CompletableFuture.allOf(
                    futures.toArray(CompletableFuture[]::new)).join();

            futures.stream()
                    .map(CompletableFuture::join)
                    .sorted((a, b) -> a.tag().activationId()
                            .compareTo(b.tag().activationId()))
                    .forEach(System.out::println);
        } finally {
            pool.shutdown();
            pool.awaitTermination(2, TimeUnit.SECONDS);
        }
    }
}
```

Kết quả dự kiến:

```text
Tagged[tag=Tag[runId=run-1, activationId=activation-1, iteration=0], value=Decision[orderId=O-101, totalCents=1000, status=READY]]
Tagged[tag=Tag[runId=run-1, activationId=activation-2, iteration=0], value=Decision[orderId=O-102, totalCents=800, status=OUT_OF_STOCK]]
```

**Điều ví dụ thể hiện:**

1. `process` là cùng một định nghĩa logic được gọi cho nhiều activation.
2. Mỗi lần gọi mang một `Tag` khác nhau; nhánh giá và tồn kho giữ nguyên tag khi trả kết quả.
3. `thenCombine` ghép hai kết quả trong cùng activation; kiểm tra tag phát hiện sai sót nếu sau này code vô tình ghép chéo.
4. Hai activation có thể hoàn tất theo thứ tự khác với thứ tự tạo; kết quả vẫn được nhận diện đúng bằng tag.
5. Giá trị input/output là record, không dùng field `currentActivation` mutable dùng chung.

**Giới hạn:** đây là ví dụ orchestration bất đồng bộ hữu hạn bằng `CompletableFuture`, không phải một dynamic dataflow runtime tổng quát. Nó chưa có fan-out số nhánh động, keyed state, backpressure cho luồng vô hạn, checkpoint hay hủy lan truyền đầy đủ. `allOf` chỉ đợi các future hoàn tất; nó không tạo ra một giao thức tag matching tự động cho toàn bộ hệ thống.

## 8. Tag trong Reactive Streams và luồng liên tục

Trong một stream liên tục, mỗi phần tử có thể mang tag trong payload hoặc metadata:

```java
record StreamTag(
        String sourceId,
        String activationId,
        long sequence,
        int iteration) {}

record TaggedEvent<T>(StreamTag tag, T payload) {}
```

Ví dụ, mỗi thiết bị gửi chuỗi phép đo có sequence riêng; mỗi yêu cầu phân tích tạo activation mới; mỗi lần lặp của thuật toán có iteration riêng. Subscriber có thể dùng tag để:

- Nhận biết sự kiện nào thuộc cùng yêu cầu.
- Loại bỏ hoặc cách ly kết quả đến trễ.
- Ghép các nhánh song song.
- Truy vết latency từ đầu vào tới đầu ra.
- Phát hiện duplicate theo event/activation ID.

```mermaid
flowchart LR
    source["Publisher<TaggedEvent>"] --> route["Route / key by"]
    route --> branch1["Transform A"]
    route --> branch2["Transform B"]
    branch1 --> join["Join by activation tag"]
    branch2 --> join
    join --> sink["Subscriber"]
    sink -. "request(n)" .-> source
```

Tag và backpressure giải quyết hai vấn đề khác nhau. Tag giúp nhận diện **phần tử thuộc ngữ cảnh nào**; `request(n)` giúp điều tiết **có thể phát thêm bao nhiêu phần tử**. Một stream có tag đúng vẫn có thể làm đầy bộ nhớ nếu downstream chậm.

### 8.1. Tag không thay thế sequence number và event time

- **Sequence number** cho biết thứ tự tương đối của sự kiện trong một nguồn hoặc một partition.
- **Event time** cho biết thời điểm nghiệp vụ sự kiện xảy ra.
- **Activation tag** cho biết sự kiện thuộc lần tính/workflow nào.

Một tag có thể chứa cả sequence và event time, nhưng phải giữ ý nghĩa riêng. Không dùng timestamp làm ID duy nhất nếu nhiều sự kiện có thể cùng thời điểm hoặc đồng hồ giữa các máy không đồng bộ.

### 8.2. Nhiều producer và nguồn gốc tag

Nếu nhiều producer tạo activation, một bộ đếm cục bộ như `1,2,3` có thể trùng giữa các máy. Tag toàn cục cần namespace, source ID, UUID hoặc ID do coordinator cấp. Nếu ID được dùng để deduplicate sau restart, nó phải ổn định qua lần replay theo hợp đồng.

## 9. Quản lý vòng đời activation và tag

Tag chỉ hữu ích khi hệ thống biết **khi nào nó được tạo, truyền, kết thúc và thu hồi**.

### 9.1. Bắt đầu activation

Điểm vào graph tạo activation ID duy nhất trong phạm vi đã chọn. Nếu một request được retry, cần quyết định đó là cùng activation được tiếp tục hay một retry attempt mới. Trường hợp thứ hai nên có tag phân biệt attempt để kết quả cũ không được nhận nhầm.

### 9.2. Propagation qua cạnh

Các operator map/filter thường giữ tag của phần tử đầu vào. Operator tạo child, batch, window hoặc join có thể dẫn xuất tag mới. Hợp đồng phải xác định tag đầu ra là:

- Giữ nguyên tag đầu vào.
- Tạo tag con có liên kết với parent.
- Gộp nhiều tag đầu vào thành tag kết quả.
- Tạo tag mới cho một workflow run tiếp theo.

Không nên để mỗi actor tự tạo ID tùy ý mà không có quy tắc correlation chung.

### 9.3. Hoàn tất, timeout và cancellation

Khi activation hoàn tất, runtime cần giải phóng:

- Các token đã chờ ghép theo tag.
- Buffer và state tạm của activation.
- Timer/timeout và callback chưa còn cần thiết.
- Subscription hoặc future con theo chính sách cancellation.

Khi timeout hoặc bị hủy, tag có thể được ghi vào trạng thái terminal để kết quả đến muộn bị loại hoặc đưa vào dead-letter path. Nếu chỉ xóa state mà không lưu dấu terminal đủ lâu, một kết quả muộn có thể tạo lại activation đã kết thúc.

### 9.4. Retention và cardinality

Trong hệ thống nhiều triệu activation, giữ map `tag → state` vô thời hạn sẽ gây rò rỉ bộ nhớ. Cần:

- TTL cho activation chờ.
- Giới hạn số activation đồng thời.
- Dọn state khi join hoàn tất.
- Giới hạn số child trên mỗi activation.
- Giới hạn số iteration và thời gian chạy.
- Metric cho activation active, completed, timed out, cancelled và late result.

Retention phải dài đủ để xử lý độ trễ và replay theo yêu cầu, nhưng không kéo dài vô hạn. Với workflow cần audit, có thể lưu lịch sử trạng thái vào storage bền vững rồi giải phóng state nóng trong RAM.

## 10. Xử lý lỗi, retry và kết quả đến muộn

Một activation có thể có nhiều nhánh. Nếu nhánh giá hoàn tất nhưng nhánh tồn kho lỗi, cần định nghĩa activation thất bại hay được phép tạo kết quả một phần. Tag giúp biết lỗi thuộc activation nào, nhưng **không tự quyết định chính sách lỗi**.

| Tình huống | Hành vi cần quy định |
| --- | --- |
| Một nhánh lỗi trước khi phát kết quả | Fail-fast, retry nhánh đó hay fallback? |
| Một nhánh lỗi sau khi phát một phần | Kết quả đã phát có được giữ? Có replay không? |
| Retry một nhánh | Dùng cùng activation tag hay thêm attempt ID? |
| Toàn workflow được chạy lại | Kết quả từ run cũ có được chấp nhận không? |
| Kết quả đến sau timeout | Bỏ, lưu audit hay đưa vào xử lý bù? |
| Hai kết quả cùng tag đến lặp | Deduplicate theo event/result ID hay xử lý idempotent? |

### 10.1. Phân biệt activation ID và attempt ID

Giả sử request `R-100` cần thử lại bước gọi dịch vụ tồn kho:

```text
workflowRun = R-100
activation = stock-check
attempt = 1  -> timeout
attempt = 2  -> success
```

Nếu hai attempt dùng chung tag và không có quy tắc phân biệt, kết quả thành công muộn của attempt 1 có thể cạnh tranh với attempt 2. Một cấu trúc an toàn hơn:

```text
Tag = (runId, activationId, attemptId, iteration)
```

Chính sách chấp nhận kết quả có thể là **chỉ attempt hiện hành được phép commit**. Một attempt cũ vẫn có thể hoàn tất vật lý, nhưng không được thay thế kết quả đã chấp nhận.

### 10.2. Tag không tự bảo đảm exactly-once

Tag có thể giúp nhận diện bản ghi lặp, nhưng exactly-once end-to-end cần phối hợp:

- ID ổn định của event/activation.
- Checkpoint hoặc offset của nguồn.
- State được khôi phục nhất quán.
- Sink có transaction hoặc idempotency phù hợp.
- Quy tắc commit/ack và replay.

Nếu actor gửi email hoặc gọi API thanh toán rồi timeout trước khi nhận phản hồi, retry có thể tạo side effect trùng dù tag không đổi. Cần idempotency key hoặc giao thức giao dịch phù hợp với dịch vụ đích.

## 11. Tag và dynamic graph expansion

Trong dynamic dataflow, graph không nhất thiết có toàn bộ nút được cố định trước khi chạy. Một activation có thể tạo thêm task theo dữ liệu: mỗi dòng đơn hàng tạo một phép kiểm tra, mỗi file tạo một nhánh xử lý hoặc mỗi node trong đồ thị sinh ra các node kế tiếp.

Ví dụ một activation phân tích tài liệu tạo một child cho mỗi trang:

```mermaid
flowchart TB
    doc["Document tag=R1/D1"] --> split["Split pages"]
    split --> p1["Page 1<br/>tag=R1/D1/P1"]
    split --> p2["Page 2<br/>tag=R1/D1/P2"]
    split --> p3["Page 3<br/>tag=R1/D1/P3"]
    p1 --> collect["Collect page results"]
    p2 --> collect
    p3 --> collect
    collect --> result["Document result<br/>tag=R1/D1"]
```

Điểm khó là **điều kiện hoàn tất tập child**. Collector phải biết đã tạo xong bao nhiêu child hoặc nhận một tín hiệu kết thúc fan-out. Chỉ đếm số kết quả hiện có là chưa đủ: nếu mới nhận hai kết quả, collector không biết child thứ ba đang chậm hay không tồn tại.

Một hợp đồng có thể sử dụng:

```text
FanOutStarted(parentTag)
ChildCreated(parentTag, childTag)
ChildCompleted(parentTag, childTag, result)
FanOutClosed(parentTag)
```

Sau `FanOutClosed`, collector biết không có child mới được tạo thêm; khi mọi child đã hoàn tất hoặc được xử lý theo chính sách lỗi, nó có thể đóng activation cha.

Với dữ liệu có thể tạo số child rất lớn, cần giới hạn concurrency và backpressure; không tạo hàng triệu future hoặc task cùng lúc chỉ vì graph có khả năng mở rộng động.

## 12. Các kiểu tag thường gặp và lựa chọn

| Kiểu tag | Cấu trúc | Trường hợp sử dụng | Hạn chế |
| --- | --- | --- | --- |
| **Correlation ID** | Một ID cho một yêu cầu/workflow. | Tracing xuyên service và gom log. | Một workflow có nhiều activation con cần thêm ID con. |
| **Activation ID** | ID duy nhất của một lần chạy actor. | Phân biệt các lần gọi đồng thời. | Chưa biểu diễn iteration hoặc quan hệ cha/con. |
| **Iteration tag** | `(runId, iteration)`. | Thuật toán lặp và feedback. | Retry attempt cần trường riêng. |
| **Hierarchical tag** | Đường dẫn `(parent, child, ...)`. | Dynamic graph expansion, fan-out/fan-in lồng nhau. | Có thể dài; cần giới hạn độ sâu và canonicalization. |
| **Composite tag** | Tuple các ID/sequence/partition. | Ghép dữ liệu từ nhiều chiều ngữ cảnh. | Quy tắc matching phải được định nghĩa chính xác. |
| **Event tag** | `(sourceId, sequence)` hoặc event ID. | Deduplication, ordering và replay. | Không thay thế workflow activation ID. |

Không có một định dạng tag duy nhất phù hợp cho mọi runtime. Hãy chọn theo phạm vi duy nhất, yêu cầu lưu bền vững, kích thước metadata và cách các thành phần cần matching.

## 13. Quan sát và gỡ lỗi các lần kích hoạt

Khi một actor được kích hoạt hàng nghìn lần, log chỉ ghi `CalculatePrice started` không đủ để tìm lỗi. Mỗi log, metric và trace nên gắn các trường nhận diện phù hợp:

```text
workflow.run_id
activation.id
activation.parent_id
activation.iteration
activation.attempt
business.key
branch.name
```

Ví dụ một trace:

```text
run=R-100 activation=A-7 iteration=0
  -> PriceLookup started
  -> StockLookup started
  -> PriceLookup completed
  -> StockLookup timeout
  -> activation marked FAILED
  -> StockLookup retry attempt=2
  -> activation completed
```

Các metric hữu ích:

- Số activation đang chạy và số activation chờ đủ input.
- Thời gian từ khi activation được tạo đến khi đủ điều kiện fire.
- Execution time theo actor, tag type hoặc branch.
- Số activation timeout/cancel/retry.
- Số kết quả đến muộn hoặc không tìm được activation tương ứng.
- Số child trung bình/tối đa trên một activation.
- Dung lượng buffer và số token đang chờ theo tag.

Không nên đưa tag có dữ liệu nhạy cảm trực tiếp vào log/metric label nếu nó tạo cardinality rất lớn hoặc làm lộ thông tin. Có thể dùng ID đã chuẩn hóa, sampling hoặc trace attribute có kiểm soát.

## 14. Những lỗi thiết kế thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Dùng tên actor làm ID của activation | Kết quả nhiều lần chạy bị trộn. | Tạo activation ID riêng cho mỗi lần chạy. |
| Dùng business key làm tag duy nhất | Hai lần cập nhật cùng đơn có thể ghép nhầm. | Kết hợp business key với run/activation/iteration ID. |
| Không truyền tag qua một nhánh | Join không tìm được kết quả hoặc phải đoán nguồn gốc. | Định nghĩa propagation ở từng operator. |
| Bỏ iteration khỏi quy tắc matching | Kết quả vòng cũ ghép với vòng mới. | Match theo composite tag có iteration. |
| Retry không tăng attempt hoặc không có chính sách winner | Kết quả đến muộn ghi đè kết quả hiện hành. | Phân biệt attempt và kiểm tra attempt được chấp nhận. |
| Actor dùng field mutable cho activation hiện tại | Các lần chạy đồng thời ghi đè state. | Dùng local state, immutable message hoặc owner riêng. |
| Fan-out động không phát tín hiệu đóng | Collector chờ vô hạn vì không biết child đã tạo đủ chưa. | Dùng child count hoặc fan-out-closed signal. |
| Giữ tag/state vô thời hạn | Memory leak và cardinality tăng. | TTL, terminal state, cleanup và giới hạn in-flight. |
| Xem tag là bảo đảm exactly-once | Side effect có thể vẫn bị lặp khi retry. | Idempotency, transaction và checkpoint. |
| Tạo quá nhiều activation cùng lúc | Queue và executor bị quá tải. | Admission control, bounded queue và backpressure. |

## 15. Quy trình thiết kế activation và tag

### Bước 1 — Xác định đơn vị tính toán

Quyết định activation đại diện cho một request, một bản ghi, một batch, một cửa sổ hay một iteration. Không dùng cùng một tên cho các phạm vi khác nhau.

### Bước 2 — Chọn định danh duy nhất

Xác định phạm vi duy nhất của run ID và activation ID. Nếu có nhiều producer, bảo đảm ID không va chạm giữa các máy hoặc tenant. Nếu cần replay, quy định ID nào phải ổn định.

### Bước 3 — Định nghĩa tag schema

Liệt kê các trường cần cho matching, tracing, retry, iteration và parent/child. Chỉ giữ metadata cần thiết, định nghĩa serialization và version khi tag đi qua ranh giới tiến trình.

### Bước 4 — Quy định propagation và matching

Với từng operator, nói rõ tag được giữ nguyên, dẫn xuất, gộp hay tạo mới. Đối với join, chỉ rõ exact match hay hierarchical match, trường nào bắt buộc trùng và trường nào không tham gia matching.

### Bước 5 — Xác định firing và completion rule

Nêu điều kiện đủ input cho activation, cách xử lý nhánh tùy chọn, fan-out động, tín hiệu đóng, timeout và lỗi. Xác định khi nào activation được xem là terminal.

### Bước 6 — Cô lập state

Ưu tiên immutable input/output và state cục bộ theo activation. Nếu có keyed shared state, chỉ định owner, thứ tự cập nhật và đồng bộ. Kiểm tra actor có reentrant hay không.

### Bước 7 — Giới hạn tài nguyên

Đặt giới hạn activation đồng thời, child count, iteration, buffer, thời gian sống và retry. Truyền backpressure hoặc admission control tới nguồn khi có thể.

### Bước 8 — Kiểm thử và quan sát

Kiểm tra kết quả hoàn tất đảo thứ tự, tag trùng, child thiếu, timeout, retry, late result, cancellation và restart. Đưa tag phù hợp vào trace để truy vết một activation xuyên toàn graph.

## 16. Bài thực hành: phân tích đơn hàng có nhiều dòng sản phẩm

**Bối cảnh:** một workflow nhận đơn hàng, tách thành nhiều dòng sản phẩm để kiểm tra giá và tồn kho song song. Số dòng sản phẩm thay đổi theo đơn. Mỗi dòng có thể được thử lại khi dịch vụ tồn kho timeout. Cuối cùng, workflow tổng hợp kết quả để quyết định có thể xác nhận đơn hay không.

**Yêu cầu:**

1. Thiết kế tag cho workflow run, activation xử lý đơn, từng dòng sản phẩm và attempt gọi tồn kho.
2. Vẽ đồ thị fan-out động theo số dòng hàng, hai nhánh giá/tồn kho cho từng dòng và collector kết quả.
3. Định nghĩa cách collector biết đã tạo đủ child và khi nào có thể hoàn tất.
4. Nếu attempt 1 timeout nhưng trả kết quả muộn sau khi attempt 2 thành công, kết quả nào được chấp nhận?
5. Nếu một dòng sản phẩm lỗi vĩnh viễn, workflow có thất bại toàn bộ hay trả kết quả một phần? Nêu lý do.
6. Đặt giới hạn số dòng xử lý đồng thời, timeout, retry và thời gian giữ state theo tag.

**Gợi ý thiết kế:**

```mermaid
flowchart TB
    order["Order<br/>tag=(runId, orderActivation)"] --> split["Dynamic fan-out"]
    split --> l1["Line child 1"]
    split --> l2["Line child 2"]
    split --> ln["Line child N"]
    l1 --> price1["Price + Stock"]
    l2 --> price2["Price + Stock"]
    ln --> pricen["Price + Stock"]
    price1 --> collect["Collector theo parent tag"]
    price2 --> collect
    pricen --> collect
    close["Fan-out closed"] --> collect
    collect --> result["Order decision"]
```

Một schema tag có thể là `(runId, orderActivationId, lineId, branch, attempt)`. Mỗi line child giữ quan hệ với parent activation; các nhánh giá và tồn kho của cùng line dùng chung phần định danh line/activation để join. Collector nhận tín hiệu fan-out đóng và chờ các child hoàn tất hoặc được đánh dấu lỗi theo chính sách.

Đối với retry tồn kho, attempt 2 có thể được chọn làm attempt hiện hành. Kết quả attempt 1 đến muộn phải bị loại hoặc lưu audit, không được commit đè. Nếu nghiệp vụ yêu cầu mọi dòng đều phải có hàng, một dòng lỗi có thể làm cả đơn chuyển sang trạng thái cần kiểm tra; nếu cho phép giao một phần, kết quả phải biểu diễn rõ dòng nào thành công/thất bại.

Một cấu hình vận hành cần có bounded concurrency, giới hạn child, timeout theo nhánh, retry có backoff, idempotency key và TTL state. Khi activation cha terminal, mọi state chờ của child phải được giải phóng.

## 17. Ghi nhớ

**Kích hoạt lặp lại** cho phép cùng một actor xử lý nhiều bộ dữ liệu theo thời gian hoặc đồng thời. **Tag** phân biệt ngữ cảnh của từng lần tính toán, giúp truyền correlation qua fan-out/fan-in, vòng lặp, retry và dynamic graph expansion. Một tag có thể gồm run ID, activation ID, business key, iteration, attempt và quan hệ cha/con tùy nhu cầu.

Để graph chạy đúng, cần quy định **khi nào tạo activation, tag được truyền và matching ra sao, state thuộc về ai, điều kiện hoàn tất là gì và late result được xử lý thế nào**. Tag không tự cung cấp thread safety, backpressure, exactly-once hay giới hạn tài nguyên; những thuộc tính đó vẫn cần hợp đồng và cơ chế riêng trong runtime.
