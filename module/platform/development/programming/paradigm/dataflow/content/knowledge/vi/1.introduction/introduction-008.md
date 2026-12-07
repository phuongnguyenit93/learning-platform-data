# Phân biệt dataflow với lưu đồ điều khiển và sơ đồ kiến trúc

Trong thiết kế phần mềm, ba hình vẽ có thể cùng sử dụng các khối chữ nhật và mũi tên nhưng trả lời **ba câu hỏi khác nhau**:

- **Lưu đồ điều khiển (control-flow chart):** chương trình đi qua bước nào tiếp theo, và điều kiện nào quyết định nhánh thực thi?
- **Đồ thị dataflow (dataflow graph):** mỗi tác vụ cần dữ liệu nào để chạy, dữ liệu được biến đổi ra sao và kết quả từ các nhánh được kết hợp thế nào?
- **Sơ đồ kiến trúc (architecture diagram):** hệ thống gồm những thành phần nào, chúng giao tiếp và lưu trữ dữ liệu ở đâu?

Đây là ba góc nhìn có thể cùng mô tả **một hệ thống**, không phải ba cách đặt tên cho cùng một hình. Trong mô hình lập trình dataflow, tác vụ được kích hoạt khi đầu vào và các phụ thuộc cần thiết đã sẵn sàng. Hiểu sự khác biệt này giúp thiết kế pipeline, tận dụng thực thi song song, nhận diện điểm đồng bộ và phân tích backpressure chính xác hơn.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Nhận biết một sơ đồ đang mô tả **luồng điều khiển**, **phụ thuộc dữ liệu** hay **cấu trúc hệ thống**.
2. Đọc ý nghĩa của nút và cạnh trong từng loại sơ đồ, kể cả khi chúng có hình thức giống nhau.
3. Vẽ ba sơ đồ từ cùng một bài toán và giải thích điểm nào có thể thực thi đồng thời, điểm nào cần đồng bộ.
4. Chọn góc nhìn thích hợp khi phân tích pipeline, `CompletableFuture`, Reactive Streams, lỗi xử lý hoặc giới hạn thông lượng.

## 2. Ba góc nhìn và ý nghĩa của mũi tên

| Tiêu chí | Lưu đồ điều khiển | Đồ thị dataflow | Sơ đồ kiến trúc |
| --- | --- | --- | --- |
| Câu hỏi chính | **Tiếp theo chạy lệnh nào?** | **Đầu ra nào phụ thuộc đầu vào nào?** | **Thành phần nào trao đổi với thành phần nào?** |
| Nút thường biểu diễn | Lệnh, thao tác, quyết định, vòng lặp | Nguồn dữ liệu, phép biến đổi, tác vụ, phép ghép kết quả | Ứng dụng, dịch vụ, hàng đợi, cơ sở dữ liệu, hạ tầng |
| Cạnh thường biểu diễn | Chuyển quyền điều khiển sang bước tiếp theo | Dữ liệu/sự kiện hoặc quan hệ phụ thuộc cho phép tác vụ tiếp theo hoạt động | Kết nối, giao thức, hướng gọi hoặc hướng truyền thông điệp |
| Nhánh | Quyết định `if/else`, `switch`, đường đi khác nhau | Fan-out dữ liệu, lọc/chia luồng hoặc các tác vụ tiêu thụ chung đầu vào | Một thành phần kết nối nhiều thành phần khác |
| Điểm hợp | Các nhánh điều khiển trở về cùng luồng xử lý | Fan-in: một tác vụ cần nhiều kết quả hoặc nhiều luồng đầu vào | Nhiều kết nối cùng tới một thành phần |
| Trọng tâm thời gian | Thứ tự và điều kiện chuyển bước | Thời điểm dữ liệu/phụ thuộc sẵn sàng; thứ tự hoàn tất có thể khác nhau | Ranh giới, triển khai, giao tiếp; thường không mô tả thời điểm thực thi |
| Dùng khi | Diễn giải thuật toán, nghiệp vụ có nhánh, tìm lỗi đường đi | Thiết kế pipeline, xử lý bất đồng bộ/song song, tính phụ thuộc, backpressure | Thiết kế dịch vụ, mạng, lưu trữ, tích hợp và triển khai |

**Cùng một mũi tên `A → B` có thể mang ba nghĩa khác nhau:**

- Trong lưu đồ điều khiển: sau khi thực thi `A`, chương trình có thể chuyển đến `B`.
- Trong dataflow: `B` tiêu thụ đầu ra của `A` hoặc phải đợi một phụ thuộc từ `A` hoàn thành.
- Trong sơ đồ kiến trúc: thành phần `A` giao tiếp với `B` qua một ranh giới đã thiết kế, chẳng hạn HTTP hoặc sự kiện trên broker.

Một mũi tên nối hai dịch vụ **không đủ** để khẳng định chúng thực thi tuần tự. Tương tự, hai nút có mũi tên trong đồ thị dataflow **không nhất thiết** nằm ở hai máy hay hai dịch vụ khác nhau.

## 3. Một bài toán, ba sơ đồ

Giả sử hệ thống nhận đơn đặt hàng. Trước khi xác nhận, hệ thống cần biết đơn hợp lệ, còn hàng và đạt kiểm tra rủi ro. Kết quả xác nhận được lưu và một sự kiện phục vụ kiểm toán được phát ra.

### 3.1. Lưu đồ điều khiển: các nhánh quyết định theo thứ tự

Đây là **một cách cài đặt tuần tự** của quy trình nghiệp vụ:

```mermaid
flowchart TD
    A([Bắt đầu]) --> B[Nhận đơn hàng]
    B --> C{Đơn hợp lệ?}
    C -- Không --> X[Từ chối đơn]
    C -- Có --> D[Kiểm tra tồn kho]
    D --> E{Còn hàng?}
    E -- Không --> X
    E -- Có --> F[Kiểm tra rủi ro]
    F --> G{Đạt kiểm tra?}
    G -- Không --> X
    G -- Có --> H[Xác nhận đơn]
    H --> I[Lưu và ghi nhận kết quả]
    X --> Z([Kết thúc])
    I --> Z
```

Đọc sơ đồ theo **đường đi của quyền điều khiển**: nhánh `Không` chuyển tới xử lý từ chối; nhánh `Có` dẫn tới bước tiếp theo. Cách vẽ này diễn đạt rõ thứ tự kiểm tra và chính sách từ chối sớm, nhưng không cho biết liệu kiểm tra tồn kho và kiểm tra rủi ro *bắt buộc* phụ thuộc nhau hay chỉ đang được lập trình chạy lần lượt.

### 3.2. Đồ thị dataflow: phụ thuộc thực sự giữa các tác vụ

Nếu kiểm tra tồn kho và đánh giá rủi ro chỉ cùng cần **đơn hợp lệ**, hai phép kiểm tra có thể là hai nhánh độc lập. Hình dưới tập trung vào **đường xử lý đơn hợp lệ**; đơn không hợp lệ được bước `Kiểm tra đầu vào` trả về kết quả từ chối riêng.

```mermaid
flowchart LR
    A[/Đơn hàng/] --> B[Kiểm tra đầu vào]
    B -- Đơn hợp lệ --> C[Tra cứu tồn kho]
    B -- Đơn hợp lệ --> D[Đánh giá rủi ro]
    B -- Dữ liệu đơn --> E[Ghép kết quả]
    C -- Tình trạng hàng --> E
    D -- Kết quả rủi ro --> E
    E --> F[Quyết định xác nhận]
    F -- Kết quả --> G[(Lưu đơn)]
    F -- Sự kiện --> H[/Luồng kiểm toán/]
```

Ý nghĩa của các quan hệ:

1. `Kiểm tra đầu vào` tạo dữ liệu hợp lệ cho hai nhánh **fan-out**: `Tra cứu tồn kho` và `Đánh giá rủi ro`.
2. Hai nhánh không có cạnh phụ thuộc trực tiếp giữa chúng, nên *có thể* được lập lịch đồng thời nếu môi trường chạy cho phép. Dataflow không tự bảo đảm chúng chạy trên hai luồng hoặc hai máy.
3. `Ghép kết quả` là điểm **fan-in**: phải có đủ dữ liệu cần thiết trước khi ra quyết định. Trong xử lý theo từng đơn, cần ghép các kết quả **cùng mã đơn**, tránh lấy tồn kho của đơn này ghép với đánh giá rủi ro của đơn khác.
4. Kết quả quyết định được phân nhánh đến lưu trữ và luồng kiểm toán. Nếu hệ thống yêu cầu giao dịch lưu thành công *trước khi* phát sự kiện, cần biểu diễn **phụ thuộc bổ sung** (ví dụ qua transactional outbox); hình hiện tại chưa thể hiện bảo đảm đó.

Một điểm cần đọc thật chính xác: hai cạnh đi vào `Ghép kết quả` diễn tả **điều kiện dữ liệu**, không nói tác vụ `Tra cứu tồn kho` phải hoàn tất trước `Đánh giá rủi ro`. Với đơn không hợp lệ, tác vụ kiểm tra có thể kết thúc sớm, không phát dữ liệu tới hai nhánh này.

### 3.3. Sơ đồ kiến trúc: thành phần và ranh giới giao tiếp

Một phương án triển khai quy trình trên bằng nhiều dịch vụ có thể được phác họa như sau:

```mermaid
flowchart LR
    U[Web hoặc Mobile] -->|HTTPS| API[API Gateway]
    API -->|HTTP| O[Order Service]
    O -->|API| I[Inventory Service]
    O -->|API| R[Risk Service]
    O -->|Ghi dữ liệu| DB[(Order Database)]
    O -->|Publish| MQ[(Event Broker)]
    MQ -->|Consume| AU[Audit Consumer]
```

Hình này cho biết thành phần nào chịu trách nhiệm và giao tiếp qua đâu. Nó **không khẳng định** Order Service gọi Inventory rồi mới gọi Risk hay gọi hai dịch vụ đồng thời. Muốn trả lời câu hỏi đó, cần xem dataflow, sequence diagram hoặc mã thực thi. Ngược lại, đồ thị dataflow ở mục 3.2 vẫn có thể được chạy **bên trong một ứng dụng duy nhất**; không có yêu cầu phải tách thành microservices.

> **Quy tắc đọc sơ đồ:** Hãy hỏi trước: “Một hình chữ nhật ở đây đại diện cho *lệnh*, *tác vụ biến đổi dữ liệu* hay *thành phần triển khai*?” Sau đó mới diễn giải mũi tên.

## 4. Vì sao dataflow thay đổi cách suy nghĩ về thực thi?

### 4.1. Thứ tự câu lệnh và thứ tự phụ thuộc không đồng nhất

Với lối viết mệnh lệnh tuần tự:

```java
Inventory inventory = checkInventory(order);
Risk risk = assessRisk(order);
Decision decision = decide(order, inventory, risk);
```

`assessRisk` bắt đầu sau `checkInventory` theo thứ tự các dòng lệnh, dù kết quả rủi ro không sử dụng dữ liệu tồn kho. Sơ đồ dataflow sẽ nêu rõ hai tác vụ chỉ phụ thuộc `order`, còn `decide` phụ thuộc cả hai kết quả. Điều này tạo **cơ hội thực thi bất đồng bộ hoặc song song**.

Ví dụ Java 17 dùng `CompletableFuture` (tự chứa, có thể biên dịch và chạy):

```java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

public class OrderDataflow {
    record Order(String id, int quantity) {}
    record Inventory(boolean available) {}
    record Risk(boolean approved) {}
    record Decision(boolean accepted) {}

    // Hai hàm được mô phỏng; hệ thống thật có thể gọi API hoặc database.
    static Inventory checkInventory(Order order) {
        return new Inventory(order.quantity() <= 10);
    }

    static Risk assessRisk(Order order) {
        return new Risk(!order.id().isBlank());
    }

    public static void main(String[] args) {
        Order order = new Order("ORD-42", 3);
        ExecutorService executor = Executors.newFixedThreadPool(2);
        try {
            CompletableFuture<Inventory> inventory =
                CompletableFuture.supplyAsync(() -> checkInventory(order), executor);
            CompletableFuture<Risk> risk =
                CompletableFuture.supplyAsync(() -> assessRisk(order), executor);

            CompletableFuture<Decision> decision = inventory.thenCombine(
                risk,
                (stock, score) -> new Decision(stock.available() && score.approved())
            );

            System.out.println(decision.join()); // Decision[accepted=true]
        } finally {
            executor.shutdown();
        }
    }
}
```

Ở đây, `supplyAsync` tạo hai tác vụ có thể chạy độc lập trên executor; `thenCombine` chỉ tạo `Decision` khi **cả hai future hoàn thành thành công**. Tác vụ nào kết thúc trước không làm thay đổi quan hệ phụ thuộc. Nếu một future lỗi, future kết hợp cũng hoàn thành bất thường; ứng dụng thực tế phải có chính sách timeout, xử lý lỗi, huỷ tác vụ và/hoặc fallback phù hợp.

Không nên đồng nhất dataflow với đa luồng: một bộ lập lịch có thể chạy các nút trên một luồng, nhiều luồng hoặc nhiều máy. **Đồ thị nói điều gì cần có trước; runtime quyết định khi nào và ở đâu thực thi.**

### 4.2. Dataflow không loại bỏ điều kiện hoặc vòng lặp

Lưu đồ điều khiển thường biểu diễn `if`, `while` và `for` bằng các khối rẽ nhánh/quay lại. Trong dataflow, điều kiện có thể nằm **bên trong một operator** hoặc quyết định **đầu ra nào được phát**:

```text
Đơn hàng -> validate -> filter(đơn hợp lệ) -> enrich -> persist
                     \-> luồng đơn bị từ chối
```

Vòng lặp trong xử lý stream có thể xuất hiện dưới dạng một nguồn phát liên tiếp các sự kiện; các hệ dataflow hỗ trợ feedback còn có thể có cạnh quay lại. Vì vậy **không phải mọi đồ thị dataflow đều là DAG** (đồ thị có hướng không chu trình). Nhiều pipeline xử lý theo batch hoặc một lần bằng future được thiết kế dưới dạng DAG để dễ xác định phụ thuộc, còn mô hình stream có trạng thái/feedback cần diễn giải thêm quy tắc tiến triển.

### 4.3. Một sự kiện đơn lẻ khác với một luồng vô hạn

`CompletableFuture<T>` thường mô tả một kết quả bất đồng bộ cuối cùng; `Flow.Publisher<T>` trong Reactive Streams mô tả **nhiều phần tử được phát theo thời gian**. Cả hai đều có thể dùng để diễn đạt các quan hệ dataflow, nhưng những mối quan tâm khác nhau:

| Nội dung | Future cho một kết quả | Stream sự kiện liên tục |
| --- | --- | --- |
| Đầu vào | Một tác vụ hoặc bộ kết quả | Chuỗi sự kiện/record |
| Ghép hai nhánh | `thenCombine`, `allOf`... chờ future | `merge`, `zip`, `join`... có quy tắc ghép phần tử, thời gian hoặc khóa |
| Thứ tự | Quan hệ phụ thuộc hoàn tất | Thứ tự sự kiện, các luồng đến lệch thời gian |
| Điều tiết tải | Future **không cung cấp backpressure dạng demand** tự động | Reactive Streams sử dụng cơ chế `request(n)` để biểu đạt nhu cầu phần tử |
| Nỗi lo vận hành | Timeout, lỗi, executor, tài nguyên | Buffer, tốc độ producer/consumer, backpressure, trạng thái, dữ liệu đến muộn |

Ví dụ, producer phát 10.000 sự kiện/giây nhưng consumer chỉ xử lý 1.000 sự kiện/giây: đường nối trong sơ đồ kiến trúc không nói rõ điều gì sẽ xảy ra, còn dataflow streaming buộc ta hỏi phần tử bị **đệm, chặn, làm chậm, gộp hay loại bỏ** theo chính sách nào. Backpressure giúp downstream báo khả năng tiếp nhận upstream; hiệu quả thực tế còn phụ thuộc operator, thư viện và các ranh giới hệ thống. Không có cơ chế điều tiết phù hợp, hàng đợi có thể phình to gây tăng độ trễ hoặc cạn bộ nhớ.

## 5. Chỗ dễ nhầm khi phân tích sơ đồ

| Nhận định dễ nhầm | Cách hiểu chính xác |
| --- | --- |
| “Có mũi tên thì là dataflow.” | Lưu đồ điều khiển và sơ đồ kiến trúc cũng dùng mũi tên. Cần đọc **nghĩa của cạnh**. |
| “Hai nhánh song song trên hình chắc chắn chạy song song.” | Chúng chỉ **có thể độc lập về dữ liệu**; runtime, tài nguyên và cấu hình mới quyết định thực thi thực tế. |
| “Hai dịch vụ gọi nhau nghĩa là đầu ra dịch vụ này luôn là điều kiện cho dịch vụ kia.” | Kết nối kiến trúc chỉ mô tả kênh giao tiếp. Quan hệ phụ thuộc phải xác nhận bằng dữ liệu, giao thức và logic thực thi. |
| “Fan-in chỉ là nối hai đường kẻ.” | Điểm hợp dataflow phải nêu rõ **chờ những đầu vào nào**, ghép theo khóa/thời gian nào và xử lý dữ liệu thiếu ra sao. |
| “Đồ thị dataflow phải là DAG.” | DAG phổ biến nhưng một số dataflow streaming/iterative có trạng thái và feedback. |
| “Dùng `CompletableFuture` là đã giải quyết backpressure.” | Future hỗ trợ phối hợp bất đồng bộ theo kết quả, nhưng không tự cung cấp cơ chế demand cho luồng dữ liệu liên tục. |
| “Sơ đồ kiến trúc đủ để tìm mọi điểm nghẽn.” | Nó giúp xác định dịch vụ/kênh liên quan; cần bổ sung đồ thị tác vụ, thông lượng, queue, độ trễ và tài nguyên để kết luận. |

Về mặt ký pháp, cả ba ví dụ ở mục 3 đều dùng Mermaid `flowchart`, nhưng **cú pháp vẽ không xác định loại mô hình**. Loại mô hình được xác định bởi ý nghĩa đã gán cho nút, cạnh, điều kiện và thời gian. Trong tài liệu nhóm, hãy ghi chú ý nghĩa này để tránh người đọc diễn giải sai.

## 6. Chọn sơ đồ theo câu hỏi cần giải quyết

Hãy bắt đầu từ câu hỏi kỹ thuật bạn đang trả lời:

| Câu hỏi | Sơ đồ ưu tiên | Cần bổ sung nếu muốn kết luận sâu hơn |
| --- | --- | --- |
| Tại sao đơn bị từ chối ở nhánh này? | Lưu đồ điều khiển | Quy tắc nghiệp vụ, điều kiện và dữ liệu kiểm thử |
| Tác vụ nào phải chờ tác vụ nào? | Đồ thị dataflow | Đầu vào/đầu ra cụ thể, điểm fan-in, điều kiện phát dữ liệu |
| Hai phép kiểm tra có thể xử lý độc lập không? | Đồ thị dataflow | Tài nguyên và giới hạn executor để kết luận có thực sự chạy song song |
| Dịch vụ nào sở hữu database và publish sự kiện? | Sơ đồ kiến trúc | Hợp đồng API, quyền truy cập, ranh giới giao dịch |
| Vì sao pipeline chậm dần khi tải tăng? | Đồ thị dataflow kết hợp sơ đồ kiến trúc | Metrics tốc độ phát/tiêu thụ, độ dài queue, backpressure, CPU/I/O |
| Một request thực tế đi qua những dịch vụ nào theo thời gian? | Sơ đồ tuần tự (sequence diagram) | Trace phân tán và các kết quả gọi dịch vụ |

Để tránh lẫn lộn, trước khi vẽ hãy hoàn thành ba câu: **“Nút của tôi biểu diễn…”, “Mũi tên của tôi có nghĩa…”, “Tôi muốn người đọc suy ra…”**. Nếu bạn muốn thể hiện cả kết nối hệ thống lẫn phụ thuộc dataflow, dùng **hai hình có chú giải rõ** và liên hệ chúng bằng tên tác vụ/dịch vụ, thay vì nhồi hai ngữ nghĩa không được phân biệt lên một mũi tên.

## 7. Bài tập áp dụng

**Tình huống.** Một dịch vụ tiếp nhận ảnh và tạo ảnh thu nhỏ. Trước khi lưu kết quả, nó cần (a) kiểm tra định dạng tệp, (b) giải mã ảnh, rồi (c) chạy đồng thời phép tạo thumbnail và tính hash nội dung. Metadata cuối cùng chứa hash, đường dẫn thumbnail và mã tệp. Worker ghi metadata vào database; một tiến trình khác gửi thông báo qua message broker.

Hãy tự thực hiện ba việc:

1. Vẽ **lưu đồ điều khiển** cho trường hợp tệp hợp lệ/không hợp lệ; đánh dấu vị trí cần xử lý lỗi giải mã.
2. Vẽ **đồ thị dataflow** với hai nhánh `thumbnail` và `hash` sau khi giải mã; đánh dấu điểm **fan-in** cần đủ dữ liệu để tạo metadata. Nêu lý do hai nhánh có thể hoàn tất theo thứ tự bất kỳ.
3. Vẽ **sơ đồ kiến trúc** với API, image worker, object storage, database, message broker và notification consumer. Ghi rõ đường nào là gọi API, lưu dữ liệu hoặc publish/consume sự kiện.

**Gợi ý tự kiểm tra:** lưu đồ phải thể hiện nhánh lỗi; dataflow phải có cạnh `decode → thumbnail`, `decode → hash` và cả hai kết quả cùng đi vào bước tạo metadata; kiến trúc phải thể hiện ranh giới thành phần. Nếu thông báo **chỉ được phép gửi sau khi metadata lưu thành công**, hãy thêm phụ thuộc hoặc cơ chế phát sự kiện đáng tin cậy cho yêu cầu đó.

## 8. Ghi nhớ

Khi đọc một sơ đồ, hãy xác định **đối tượng ở nút và ý nghĩa của mũi tên** trước khi suy ra thứ tự hoặc mức độ song song:

- **Control flow** giải thích *điều khiển đi đâu và vì sao rẽ nhánh*.
- **Dataflow** giải thích *dữ liệu đi đâu, tác vụ cần gì để chạy và kết quả hợp lại thế nào*.
- **Architecture** giải thích *thành phần nào tồn tại, ranh giới ở đâu và chúng kết nối ra sao*.

Kết hợp đúng ba góc nhìn giúp nối thiết kế nghiệp vụ với thiết kế pipeline và hệ thống triển khai, đặc biệt khi cần giải thích scheduling, fan-out/fan-in, lập trình bất đồng bộ và backpressure.
