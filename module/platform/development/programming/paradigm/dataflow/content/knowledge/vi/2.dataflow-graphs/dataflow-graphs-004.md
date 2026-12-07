# Cạnh biểu diễn quan hệ phụ thuộc và kênh truyền

Trong lập trình dataflow, **nút** (node) biểu diễn một tác vụ hoặc phép biến đổi; **cạnh** (edge) nối các nút và cho biết điều gì phải đi từ tác vụ này sang tác vụ khác. Hai cách đọc cạnh đặc biệt quan trọng:

- **Quan hệ phụ thuộc:** Nút đích phải đợi kết quả hoặc tín hiệu từ nút nguồn trước khi được phép thực thi.
- **Kênh truyền:** Nút nguồn phát dữ liệu và nút đích nhận dữ liệu thông qua một cơ chế giao tiếp, có thể kèm bộ đệm, quy tắc thứ tự, giới hạn dung lượng và cơ chế điều tiết tốc độ.

Hai cách đọc có liên quan nhưng **không đồng nhất**. Trong một đồ thị `CompletableFuture`, cạnh có thể chỉ là quan hệ giữa hai kết quả trong tương lai; không nhất thiết tồn tại một hàng đợi hay kênh mạng riêng. Trong pipeline Reactive Streams, cạnh thường tương ứng với việc truyền **nhiều phần tử theo thời gian**, kèm cơ chế yêu cầu số phần tử có thể nhận.

Bài học này thuộc chương **Đồ thị dữ liệu** của module `DATAFLOW_PROGRAMMING`. Việc hiểu chính xác cạnh là nền tảng để thiết kế pipeline, ghép luồng, lập lịch theo phụ thuộc, backpressure và truyền dữ liệu giữa các tác vụ hoặc máy phân tán.

## 1. Cạnh có hướng mang ý nghĩa gì?

Xét đồ thị xử lý đơn hàng sau:

```mermaid
flowchart LR
    I["Yêu cầu đặt hàng"] --> A["A. Đọc thông tin khách hàng"]
    I --> B["B. Kiểm tra tồn kho"]
    A -->|Thông tin khách hàng| C["C. Ra quyết định"]
    B -->|Số lượng tồn| C
    C -->|Quyết định| D["D. Trả kết quả"]
```

Ký hiệu `A → C` có thể được đọc là “C cần dữ liệu do A tạo ra”. Tương tự, `B → C` nghĩa là “C cần kết quả của B”. Vì không có cạnh `A → B` hay `B → A`, hai tác vụ này **có thể** chạy độc lập. Tuy nhiên, C cần đủ các đầu vào để quyết định nên phải đợi cả hai.

Về hình thức, đồ thị `G = (V, E)` có tập nút `V` và tập cạnh có hướng `E`. Với một cạnh `e = (u, v)`, `u` là nút nguồn và `v` là nút đích. Một cạnh có thể được mô tả thêm bằng nhãn dữ liệu và các thuộc tính của kênh truyền.

Ví dụ:

```text
(A, C, kiểu = CustomerInfo)
(B, C, kiểu = StockInfo)
(C, D, kiểu = Decision)
```

Ở đây, tên kiểu dữ liệu giúp phát hiện sớm việc nối sai đầu ra và đầu vào. Nhưng sơ đồ chưa nói dữ liệu được sao chép hay chia sẻ, có bao nhiêu bản ghi được truyền, kênh có lưu đệm hay không, và tác vụ đích được kích hoạt lúc nào. Muốn vận hành đúng, ta phải bổ sung **ngữ nghĩa của cạnh**.

### Cạnh phụ thuộc và cạnh truyền dữ liệu

| Khía cạnh | Cạnh phụ thuộc tác vụ | Cạnh của luồng dữ liệu |
|---|---|---|
| Đơn vị chính | Một điều kiện hoặc kết quả hoàn tất | Một hay nhiều phần tử được phát theo thời gian |
| Điều kiện tiếp tục | Tác vụ nguồn đạt trạng thái cần thiết | Tác vụ đích nhận phần tử theo quy tắc xử lý |
| Thời gian tồn tại | Thường gắn với một lần chạy DAG | Có thể kéo dài suốt vòng đời pipeline |
| Lưu dữ liệu | Có thể chỉ giữ kết quả trong future | Có thể cần queue, buffer hoặc giao thức phát–nhận |
| Điều tiết tốc độ | Thường bằng giới hạn concurrency/task | Thường thêm backpressure hoặc cơ chế kiểm soát hàng đợi |
| Ví dụ Java | `CompletableFuture.thenCombine` | `Flow.Publisher` → `Flow.Subscriber` |

**Lưu ý:** Đây là hai mô hình để giải thích. Một hệ thống cụ thể có thể kết hợp phụ thuộc, truyền dữ liệu và tín hiệu điều khiển trên cùng một cạnh hoặc qua nhiều lớp hạ tầng.

## 2. Cạnh đặt ra ràng buộc, không áp đặt một lịch chạy cụ thể

Nếu có `A → C` và `B → C`, ta không suy ra “A phải chạy trước B”. Ta chỉ biết rằng C không thể tạo kết quả hợp lệ khi còn thiếu kết quả bắt buộc từ A hoặc B.

Với **đồ thị phụ thuộc hữu hạn không có chu trình (DAG)**, một lịch chạy hợp lệ phải tôn trọng các cạnh: nút nguồn hoàn tất điều kiện cần thiết trước khi nút đích bắt đầu phần việc phụ thuộc. A và B có thể chạy tuần tự hay đồng thời theo tài nguyên và scheduler.

Ví dụ, nếu A mất 100 ms, B mất 250 ms, C mất 50 ms:

- Chạy tuần tự `A → B → C`: khoảng 400 ms.
- Chạy A và B đồng thời, sau đó C: khoảng `max(100, 250) + 50 = 300 ms`.

Các con số chỉ là **ước lượng lý tưởng** khi có đủ tài nguyên và bỏ qua chi phí lập lịch, truyền dữ liệu. Lợi ích đến từ việc **không thêm ràng buộc thứ tự không cần thiết**, không phải vì đồ thị tự làm tác vụ chạy nhanh hơn.

Quan hệ phụ thuộc cũng có thể liên quan đến **side effect**, chứ không chỉ dữ liệu. Chẳng hạn, bước gửi email xác nhận không được chạy trước khi giao dịch thanh toán được cam kết thành công. Nếu hai bước không trực tiếp trao đổi một biến dữ liệu, ta vẫn phải thể hiện ràng buộc nghiệp vụ bằng cạnh hoặc một cơ chế phối hợp rõ ràng.

## 3. Tín hiệu, token và điều kiện kích hoạt nút

Trong nhiều mô hình dataflow, kết quả đi qua cạnh được gọi là **token**: một phần tử dữ liệu hoặc một tín hiệu cho biết điều kiện đã xảy ra. Từ “token” ở đây không nhất thiết là một đối tượng vật lý hay gói tin mạng.

Một nút có hai đầu vào bắt buộc thường có điều kiện kích hoạt kiểu **AND-join**: chỉ chạy khi nhận đủ dữ liệu được ghép tương ứng từ cả hai đầu vào. Một nút có nhiều đầu ra là **fan-out**, còn nhiều cạnh hội tụ vào một nút là **fan-in**.

```mermaid
flowchart LR
    S["Nguồn S"] --> V["Kiểm tra V"]
    V --> A["Nhánh A"]
    V --> B["Nhánh B"]
    A --> J["Ghép J"]
    B --> J
    J --> O["Kết quả O"]
```

- `V → A` và `V → B` là hai cạnh fan-out. Cần xác định A, B đều nhận cùng giá trị, bản sao, hay các phần tử được chia theo nhánh.
- `A → J` và `B → J` là fan-in. J phải có quy tắc xác định **kết quả nào của A ghép với kết quả nào của B**.
- Với tác vụ một lần, có thể chỉ cần một kết quả từ mỗi nhánh. Với luồng vô hạn, cần làm rõ ghép theo vị trí, khóa định danh, timestamp hoặc cửa sổ thời gian.

Không nên suy luận mọi nút có hai cạnh đi vào đều phải chờ **cả hai**. Một số toán tử như merge có thể phát đầu ra khi **bất kỳ** đầu vào nào có phần tử; một số toán tử như zip cần một phần tử từ **mỗi** đầu vào. Ngữ nghĩa kích hoạt thuộc về **toán tử**, không thể quyết định chỉ từ hình dạng đồ thị.

## 4. Khi cạnh là kênh truyền: cần định nghĩa thêm điều gì?

Xem một pipeline sự kiện liên tục:

```mermaid
flowchart LR
    P["Producer<br/>Nguồn sự kiện"] -->|"Event"| Q["Buffer / Channel"]
    Q -->|"Event"| C["Consumer<br/>Xử lý và ghi"]
```

Cạnh truyền dữ liệu có thể được hiện thực bằng lời gọi hàm, bộ đệm trong bộ nhớ, queue giữa các thread, broker thông điệp hoặc kết nối mạng. Sơ đồ logic có thể giống nhau, nhưng các đặc tính vận hành khác biệt đáng kể.

| Thuộc tính cần xác định | Câu hỏi thiết kế |
|---|---|
| **Payload / schema** | Truyền `Event`, `Order` hay kết quả tổng hợp? Có version schema không? |
| **Multiplicity** | Mỗi cạnh truyền một giá trị, nhiều giá trị hay dòng vô hạn? |
| **Buffer capacity** | Tối đa bao nhiêu phần tử đang chờ? Không lưu đệm, có giới hạn hay không giới hạn? |
| **Ordering** | Có giữ thứ tự giữa các phần tử không? Giữ theo từng producer, partition hay toàn cục? |
| **Delivery / fan-out** | Một phần tử đi tới một consumer hay tất cả subscribers? |
| **Flow control** | Consumer báo nhu cầu thế nào? Producer chặn, chờ, bỏ phần tử hay từ chối tải khi đầy? |
| **Completion / error** | Kết thúc luồng và lỗi được phát hiện, truyền đi hay khôi phục ra sao? |
| **Failure / retry** | Khi consumer hoặc kết nối chết, dữ liệu có được giữ và phát lại không? Có thể trùng lặp không? |

Không phải công nghệ nào cũng hỗ trợ mọi thuộc tính. Ví dụ, một `BlockingQueue` trong bộ nhớ và một message broker bền vững đều “chuyển phần tử từ A đến B”, nhưng khác nhau về khả năng chịu lỗi, lưu trữ và xác nhận đã xử lý.

### Buffer là nơi tốc độ các nhánh gặp nhau

Giả sử producer tạo 100 phần tử/giây, còn consumer xử lý ổn định 80 phần tử/giây. Nếu mọi phần tử đều phải giữ, backlog tăng trung bình khoảng:

```text
100 - 80 = 20 phần tử/giây
```

Một buffer còn trống với **dung lượng 40 phần tử** có thể đầy sau khoảng hai giây trong mô hình lý tưởng, nếu producer và consumer giữ tốc độ trên liên tục. Công thức tổng quát trước khi chạm giới hạn là:

```text
tốc độ tăng backlog ≈ max(0, tốc độ đến - tốc độ phục vụ)
```

Khi buffer đầy, hệ thống cần chính sách rõ ràng: buộc producer đợi, giảm tốc, từ chối đầu vào, bỏ dữ liệu theo quy tắc, hoặc tăng năng lực consumer. Nếu chỉ tăng buffer để trì hoãn tình trạng đầy, độ trễ và mức sử dụng bộ nhớ vẫn có thể tăng khi tốc độ đến vượt tốc độ xử lý lâu dài.

Đó là lý do **backpressure** gắn trực tiếp với thiết kế cạnh trong pipeline streaming.

## 5. Ví dụ Java: cạnh phụ thuộc bằng `CompletableFuture`

Ví dụ sau biểu diễn hai nhánh độc lập cùng cung cấp dữ liệu cho một nút quyết định. Đây là đồ thị tác vụ có kết quả một lần, không phải pipeline sự kiện liên tục.

```java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

public class DependencyEdgesDemo {
    record Customer(String id, boolean active) {}
    record Stock(String sku, int available) {}

    static Customer loadCustomer(String id) {
        return new Customer(id, true);
    }

    static Stock loadStock(String sku) {
        return new Stock(sku, 5);
    }

    static String decide(Customer customer, Stock stock) {
        if (!customer.active()) {
            return "Từ chối: khách hàng không hoạt động";
        }
        return stock.available() > 0
                ? "Chấp nhận đơn hàng"
                : "Từ chối: hết hàng";
    }

    public static void main(String[] args) {
        ExecutorService pool = Executors.newFixedThreadPool(2);
        try {
            CompletableFuture<Customer> customer =
                    CompletableFuture.supplyAsync(
                            () -> loadCustomer("KH-01"), pool);

            CompletableFuture<Stock> stock =
                    CompletableFuture.supplyAsync(
                            () -> loadStock("SP-01"), pool);

            // Cần cả hai kết quả: Customer -> Decide, Stock -> Decide.
            CompletableFuture<String> decision =
                    customer.thenCombine(stock, DependencyEdgesDemo::decide);

            System.out.println(decision.join());
        } finally {
            pool.shutdown();
        }
    }
}
```

Lưu tệp `DependencyEdgesDemo.java`, biên dịch bằng `javac DependencyEdgesDemo.java` và chạy `java DependencyEdgesDemo` (Java 17 trở lên). Kết quả mẫu: `Chấp nhận đơn hàng`.

Các cạnh ở đây có ý nghĩa cụ thể:

- `customer → decision`: `decision` cần kết quả kiểu `Customer`.
- `stock → decision`: `decision` cần kết quả kiểu `Stock`.
- `thenCombine` là phép join chỉ kích hoạt hàm `decide` khi cả hai future hoàn tất thành công.
- `join()` ở cuối chương trình chờ kết quả của đồ thị; `join()` không được đặt giữa hai thao tác `supplyAsync`, vì như vậy sẽ làm mất cơ hội để hai nhánh chạy độc lập.

`CompletableFuture` quản lý trạng thái hoàn tất, kết quả và lỗi của tác vụ. Nó **không tự cung cấp** hàng đợi có dung lượng hữu hạn, yêu cầu từng phần tử từ consumer hay backpressure cho dòng dữ liệu vô hạn. Nếu một nhánh thất bại, future kết hợp có thể hoàn tất với lỗi; ứng dụng thật cần cơ chế phục hồi hoặc báo lỗi, timeout và quản lý tài nguyên phù hợp. `thenCombine` mặc định có thể chạy phần kết hợp trên thread hoàn tất một trong các future, nên không nên đặt tác vụ blocking lâu trong callback nếu chưa chọn executor thích hợp.

## 6. Ví dụ Java: cạnh truyền nhiều phần tử bằng Reactive Streams

Với dữ liệu phát liên tục, **Reactive Streams** dùng mô hình Publisher → Subscriber. Trong Java, `java.util.concurrent.Flow` cung cấp các interface:

- `Flow.Publisher<T>`: nguồn phát phần tử kiểu `T`.
- `Flow.Subscriber<T>`: nơi nhận phần tử, lỗi và tín hiệu hoàn tất.
- `Flow.Subscription`: quan hệ đăng ký; subscriber gọi `request(n)` để cho biết có thể nhận thêm bao nhiêu phần tử, hoặc `cancel()` để hủy.

Ví dụ sau cho thấy **subscriber tự điều chỉnh nhu cầu**. Nó yêu cầu một phần tử, xử lý xong rồi yêu cầu phần tử kế tiếp:

```java
import java.util.concurrent.Flow;

public class OneAtATimeSubscriber
        implements Flow.Subscriber<String> {

    private Flow.Subscription subscription;

    @Override
    public void onSubscribe(Flow.Subscription subscription) {
        this.subscription = subscription;
        subscription.request(1); // Ban đầu chỉ nhận tối đa một phần tử.
    }

    @Override
    public void onNext(String event) {
        // Ví dụ minh họa: xử lý đồng bộ ngay trong callback.
        System.out.println("Đã xử lý: " + event);
        subscription.request(1); // Xong phần tử hiện tại mới xin thêm.
    }

    @Override
    public void onError(Throwable error) {
        System.err.println("Luồng lỗi: " + error.getMessage());
    }

    @Override
    public void onComplete() {
        System.out.println("Nguồn đã kết thúc");
    }
}
```

Đây là một lớp subscriber để gắn vào một `Flow.Publisher<String>`; bản thân lớp này không tự tạo nguồn sự kiện. Nếu publisher tuân thủ hợp đồng Reactive Streams, nó không được phát quá lượng nhu cầu còn lại mà subscriber đã yêu cầu. Cách làm trên giới hạn lượng phần tử **được cho phép giao tới subscriber tại một thời điểm**, trong khi publisher có thể vẫn sử dụng buffer nội bộ theo cách triển khai.

Với xử lý **bất đồng bộ** trong `onNext`, chỉ nên gọi `request(1)` sau khi công việc tương ứng thực sự xong hoặc sau khi đã đặt nó vào một bộ đệm có kiểm soát. Gọi `request(1)` ngay sau khi đẩy việc vào hàng đợi không giới hạn chỉ chuyển điểm quá tải sang hàng đợi đó.

```mermaid
sequenceDiagram
    participant P as Publisher
    participant S as Subscriber
    S->>P: subscribe
    P->>S: onSubscribe(subscription)
    S->>P: request(1)
    P->>S: onNext(event #1)
    Note over S: Xử lý event #1
    S->>P: request(1)
    P->>S: onNext(event #2)
    Note over S: Xử lý event #2
    P-->>S: onComplete (khi nguồn kết thúc)
```

**Phân biệt:** `request(n)` điều phối nhu cầu phát đến subscriber; nó không tự bảo đảm dữ liệu được ghi bền vững, xử lý đúng một lần hay tự khôi phục sau lỗi mạng. Những đặc tính đó cần cơ chế bổ sung.

## 7. Fan-out và fan-in: một cạnh thêm vào có thể thay đổi ngữ nghĩa

### 7.1. Fan-out không đồng nghĩa với phát bản sao cho tất cả

```mermaid
flowchart LR
    S["Nguồn dữ liệu"] --> A["Phân tích A"]
    S --> B["Lưu trữ B"]
```

Nếu một bản ghi phải được **cả A và B** xử lý, ta cần broadcast hoặc cơ chế phát riêng tới từng nhánh. Nếu chỉ một trong hai xử lý để cân bằng tải, ta cần phân phối công việc giữa consumers. Hai cách có cùng hình vẽ hai cạnh đi ra, nhưng kết quả khác nhau.

Nếu cùng chuyển tham chiếu tới một đối tượng có thể thay đổi giữa nhiều luồng, các nhánh có thể can thiệp lẫn nhau. Thực tế thường nên dùng giá trị bất biến, bản sao có kiểm soát hoặc quy tắc sở hữu rõ ràng.

### 7.2. Fan-in cần quy tắc ghép cụ thể

Giả sử một hệ thống nhận hai luồng:

```text
events:  (order=42, action="created"), (order=43, action="created")
prices:  (order=43, total=500),      (order=42, total=300)
```

Ghép “phần tử đầu tiên với phần tử đầu tiên” sẽ làm sai quan hệ đơn hàng. Quy tắc đúng có thể là **join theo `orderId`**, cần trạng thái chờ khi hai luồng đến không đồng thời, và có chính sách timeout hoặc hết hạn khi một phía không bao giờ đến.

Với dữ liệu có timestamp, ta còn phải xác định dùng thời gian sự kiện hay thời gian hệ thống nhận được, độ trễ tối đa chấp nhận và cách xử lý phần tử đến muộn. Bởi vậy, một mũi tên nối tới nút `Join` chưa đủ để bảo đảm đầu ra có ý nghĩa đúng.

## 8. Đồ thị phân tán: cạnh logic không nhất thiết là kết nối vật lý

Trong một chương trình đơn tiến trình, giá trị có thể được chuyển qua callback hoặc tham chiếu trong bộ nhớ. Khi các nút chạy trên nhiều máy, một cạnh logic có thể đi qua serializer, bộ đệm, hệ thống thông điệp và mạng:

```mermaid
flowchart LR
    A["Tác vụ A<br/>Máy 1"] --> S["Serialize"]
    S --> Q["Network / Broker"]
    Q --> D["Deserialize"]
    D --> B["Tác vụ B<br/>Máy 2"]
```

Khi đó, cạnh cần thêm hợp đồng vận hành:

1. **Định dạng:** tương thích schema giữa các phiên bản producer và consumer.
2. **Phân vùng:** các phần tử có cùng khóa có cần đến cùng một worker để giữ trạng thái hay không?
3. **Thứ tự:** thứ tự có được bảo đảm theo từng partition, từng producer hay trên toàn bộ luồng?
4. **Lỗi và truyền lại:** mất kết nối có dẫn tới retry, trùng lặp, mất dữ liệu hoặc xử lý lặp lại không?
5. **Độ trễ và kích thước:** payload lớn, batch hoặc nén sẽ ảnh hưởng thế nào tới throughput và latency?
6. **Giới hạn tài nguyên:** điều gì xảy ra khi consumer chậm, broker đầy hoặc worker chết?

Cần phân biệt “đã gửi”, “đã nhận”, “đã ghi bền vững” và “đã xử lý nghiệp vụ xong”; đó là các mốc khác nhau. Những bảo đảm như at-most-once, at-least-once hoặc exactly-once phụ thuộc vào giao thức, checkpoint, giao dịch và/hoặc tính idempotent của tác vụ, **không được suy ra chỉ từ cạnh trên đồ thị**.

## 9. Chu trình phản hồi cần trạng thái hoặc điều kiện khởi tạo

DAG đơn giản hóa việc lập lịch vì không có chu trình. Nhưng các bài toán streaming hoặc điều khiển có thể có phản hồi:

```mermaid
flowchart LR
    A["Tính toán A"] --> B["Cập nhật B"]
    B -->|"Giá trị của vòng sau"| A
```

Nếu A phải chờ B và B lại phải chờ A **cùng một vòng**, cả hai có thể chờ vô hạn. Muốn vòng phản hồi hoạt động, mô hình cần phân biệt các lần lặp và chỉ rõ điều kiện khởi tạo: giá trị ban đầu, state/delay, hoặc quy tắc cho nút bắt đầu trước. Cạnh phản hồi vì thế thường mang ý nghĩa “kết quả vòng `k` là đầu vào vòng `k+1`”, không phải hai phụ thuộc cứng trong cùng một lần chạy.

Ví dụ, bộ điều khiển định kỳ tính đầu ra mới từ **trạng thái vòng trước**, sau đó cập nhật trạng thái. Đây là dataflow có state; không thể áp dụng máy móc quy tắc lập lịch DAG không chu trình lên vòng lặp.

## 10. Các lỗi thiết kế thường gặp

| Vấn đề | Hậu quả | Cách kiểm tra |
|---|---|---|
| Thêm cạnh giữa hai tác vụ vốn độc lập | Tạo phụ thuộc giả, tăng đường găng | Hỏi: “Nút đích thực sự cần kết quả hay side effect nào của nút nguồn?” |
| Thiếu cạnh cho thứ tự nghiệp vụ | Chạy sai thứ tự, trạng thái không nhất quán | Liệt kê rõ các ràng buộc side effect và giao dịch |
| Giả định mọi cạnh có queue | Thiết kế sai bộ nhớ, backpressure hoặc retry | Phân biệt cạnh phụ thuộc logic với kênh truyền vật lý |
| Dùng buffer không giới hạn | Bộ nhớ và độ trễ tăng khi consumer chậm | Đặt giới hạn inflight/buffer và chính sách khi đầy |
| Join luồng không có khóa hoặc cửa sổ | Ghép sai sự kiện, chờ vô hạn | Định nghĩa cách ghép và điều kiện dọn state |
| Cho rằng fan-out mặc nhiên broadcast | Thiếu dữ liệu ở một số nhánh | Xác định mỗi sự kiện được phát đến ai |
| Giả định toàn cục có thứ tự / exactly-once | Sai kết quả khi có retry hoặc nhiều partition | Viết rõ hợp đồng ordering, delivery, retry, idempotency |
| Không biểu diễn trạng thái trong vòng phản hồi | Deadlock hoặc vòng lặp không có điểm bắt đầu | Có token/giá trị ban đầu và phân biệt các lần lặp |

## 11. Bài tập tự kiểm tra

Một hệ thống xử lý bản ghi cảm biến có pipeline:

```text
Nguồn S
  ├──> A: phát hiện bất thường
  └──> B: ghi dữ liệu thô
A ──> C: gửi cảnh báo
```

Nguồn phát 1.000 bản ghi/giây. Nhánh A xử lý được 1.000 bản ghi/giây, còn B xử lý tối đa 700 bản ghi/giây. C phải có kết quả của A mới tạo được cảnh báo.

**Câu hỏi:**

1. Có cần thêm cạnh `B → C` không nếu cảnh báo không yêu cầu chờ ghi dữ liệu thô?
2. Nếu A và B đều phải nhận **mọi** bản ghi thì fan-out cần ngữ nghĩa gì?
3. Nếu B có queue 600 phần tử ban đầu rỗng, backlog tăng với tốc độ nào và lý tưởng bao lâu thì queue đầy?
4. Dùng `CompletableFuture` cho từng phần tử tự động giải quyết việc B chậm hơn nguồn không?
5. Nếu B bị lỗi, hệ thống có thể tự khẳng định đã ghi mỗi bản ghi đúng một lần không?

**Gợi ý đáp án:**

1. Không. Chỉ thêm cạnh khi có phụ thuộc dữ liệu hoặc điều kiện nghiệp vụ thực sự.
2. Broadcast hoặc phân phối bản sao hợp lệ cho **cả hai nhánh**, kèm chính sách khi một nhánh chậm.
3. Backlog tăng khoảng `1.000 - 700 = 300` bản ghi/giây; queue 600 phần tử đầy sau khoảng **2 giây** trong mô hình tốc độ không đổi.
4. Không. Cần giới hạn số tác vụ, bộ đệm và cơ chế điều tiết producer theo consumer.
5. Không. Phải xác định lưu trữ, xác nhận, retry, idempotency/giao dịch và bảo đảm delivery của hệ thống.

### Ghi nhớ

**Cạnh phụ thuộc** trả lời: “đầu ra hoặc tín hiệu nào phải sẵn sàng để tác vụ tiếp tục?”. **Cạnh truyền dữ liệu** trả lời thêm: “phần tử được gửi, giữ, sắp thứ tự, tiêu thụ và điều tiết tốc độ như thế nào?”. Khi đọc hoặc thiết kế đồ thị dataflow, hãy xác định cả **ngữ nghĩa logic** của cạnh lẫn **hợp đồng vận hành** của kênh. Đó là cơ sở để lập lịch đúng, phối hợp các luồng an toàn và mở rộng pipeline mà không đánh đổi tính đúng đắn.
