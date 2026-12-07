# Đồ thị tĩnh và đồ thị thay đổi khi chạy

Trong lập trình **dataflow**, mỗi nút của đồ thị biểu diễn một phép tính, toán tử hoặc tác vụ; mỗi cạnh biểu diễn luồng dữ liệu hoặc quan hệ phụ thuộc cần thỏa mãn trước khi một bước có thể chạy. Một câu hỏi quan trọng khi thiết kế hệ thống là: **cấu trúc đồ thị có được xác định trước, hay có thể thay đổi dựa trên dữ liệu phát sinh trong khi chương trình chạy?**

Hai lựa chọn này ảnh hưởng trực tiếp đến cách xây dựng pipeline, khả năng lập lịch song song, backpressure, giám sát, kiểm thử và phục hồi lỗi. Bài học thuộc chương **Đồ thị dữ liệu** của module **DATAFLOW_PROGRAMMING**, nơi ta tìm hiểu cách biểu diễn quan hệ phụ thuộc bằng đồ thị và hiện thực bằng các công cụ như `CompletableFuture` và Reactive Streams.

## 1. Trước hết, phân biệt cấu trúc đồ thị và hoạt động của đồ thị

Gọi đồ thị xử lý là `G = (V, E)`:

- `V` là tập **đỉnh/nút**: phép đọc dữ liệu, xử lý, biến đổi, ghép, ghi kết quả.
- `E` là tập **cạnh**: quan hệ cung cấp dữ liệu hoặc phụ thuộc giữa các nút.
- **Đồ thị tĩnh (static graph):** tập nút và cạnh của bản thiết kế được quyết định trước khi phần công việc tương ứng được thực thi.
- **Đồ thị động (dynamic graph):** tập nút, cạnh hoặc các trường hợp tác vụ cụ thể được tạo ra hay thay đổi trong lúc thực thi, theo dữ liệu và trạng thái runtime.

Trong hệ thống thực, cần phân biệt ba kiểu thay đổi:

| Hiện tượng | Cấu trúc xử lý thay đổi? | Ví dụ |
| --- | --- | --- |
| **Dữ liệu đi qua đồ thị thay đổi** | Không nhất thiết | Cùng một pipeline nhận 10 hoặc 10.000 bản ghi |
| **Số tác vụ/phụ thuộc được tạo trong một lần chạy thay đổi** | Có ở cấp **đồ thị tác vụ của lần chạy** | Đơn hàng có 3 mặt hàng sinh 3 tác vụ kiểm tra; đơn khác có 50 mặt hàng sinh 50 tác vụ |
| **Hệ thống sửa topology đang hoạt động** | Có ở cấp **đồ thị xử lý** | Khi chạy, bổ sung toán tử lọc và nối lại cạnh giữa các nút |

Đặc biệt, một **pipeline streaming có topology cố định** vẫn có thể liên tục nhận dữ liệu mới, mở nhiều cửa sổ, tạo trạng thái mới theo khóa và xử lý các nhánh điều kiện. Những thay đổi về *dữ liệu*, *trạng thái* hay *số lần kích hoạt* **không tự động đồng nghĩa** với việc topology của pipeline được chỉnh sửa.

## 2. Đồ thị tĩnh: biết trước các bước và quan hệ phụ thuộc

Giả sử một dịch vụ thanh toán luôn thực hiện bốn bước: tải đơn hàng, tải cấu hình chiết khấu, tính tổng tiền và ghi hóa đơn. Hai bước tải có thể chạy song song, nhưng bước tính tổng tiền phải có kết quả của cả hai.

```mermaid
flowchart LR
    A[Tải đơn hàng] --> C[Tính tổng tiền]
    B[Tải cấu hình chiết khấu] --> C
    C --> D[Ghi hóa đơn]
```

Ở đây, các cạnh `A → C`, `B → C` và `C → D` được xác định trước. Dữ liệu của A và B thay đổi giữa các đơn hàng, nhưng C vẫn phụ thuộc vào hai nguồn đó. Khi A xong còn B chưa xong, C chưa đủ dữ liệu. Khi cả hai kết quả cần thiết sẵn sàng, C có thể được scheduler đưa vào hàng đợi thực thi.

Đặc điểm của đồ thị tĩnh:

1. **Dễ quan sát trước khi chạy:** biết nút nào tồn tại, nhánh nào có thể chạy song song và đường phụ thuộc nào là đường găng.
2. **Dễ kiểm tra:** có thể phát hiện chu trình không mong muốn, nút không được nối, xung đột tài nguyên và các cạnh sai ngay từ bước xây dựng.
3. **Dễ tối ưu:** runtime có thể lên kế hoạch trước về phân vùng, nhóm toán tử, vị trí chạy, reuse và phân bổ tài nguyên.
4. **Ít linh hoạt với số bước biến thiên:** nếu một yêu cầu cần số tác vụ không thể biết trước, đồ thị cố định có thể phải bọc chúng trong một toán tử lặp hoặc một thành phần tự quản lý fan-out.

### Đồ thị tĩnh vẫn có điều kiện và vòng lặp

Không nên đồng nhất “tĩnh” với “chạy mọi nút trong mọi yêu cầu”. Một đồ thị có thể chứa sẵn nút rẽ nhánh `switch`, bộ lọc `filter` hoặc toán tử lặp. Dữ liệu quyết định nhánh nào phát sinh kết quả, còn **tập các toán tử có thể xuất hiện** vẫn được xác định trước.

```mermaid
flowchart TD
    A[Nhận giao dịch] --> B{Có vượt hạn mức?}
    B -->|Có| C[Chuyển kiểm tra bổ sung]
    B -->|Không| D[Đi thẳng tới thanh toán]
    C --> E[Hoàn tất]
    D --> E
```

Sơ đồ có cả hai nhánh dù mỗi giao dịch chỉ đi theo một nhánh. Nếu vòng lặp được mô tả bằng cạnh phản hồi trong đồ thị, topology vẫn có thể cố định; runtime cần cơ chế token/trạng thái ban đầu và quy tắc thoát phù hợp để không bị chờ vòng hoặc lặp vô hạn.

## 3. Đồ thị động: tạo số nút và quan hệ phụ thuộc theo dữ liệu

Giả sử một yêu cầu xử lý đơn hàng chỉ biết **danh sách mặt hàng** sau khi đã đọc dữ liệu từ hệ thống lưu trữ. Với mỗi mặt hàng, ta phải tạo một tác vụ kiểm tra tồn kho. Nếu đơn hàng cần xác minh bổ sung, hệ thống tạo thêm một tác vụ kiểm tra rủi ro. Tổng hợp kết quả chỉ chạy sau khi **mọi tác vụ được tạo** hoàn tất thành công.

```mermaid
flowchart TD
    A[Tải đơn hàng] --> B[Đọc danh sách mặt hàng và cờ kiểm tra]
    B --> C1[Kiểm tra mặt hàng 1]
    B --> C2[Kiểm tra mặt hàng 2]
    B --> C3[Kiểm tra mặt hàng 3]
    B --> R[Kiểm tra rủi ro nếu cần]
    C1 --> D[Tổng hợp kết quả]
    C2 --> D
    C3 --> D
    R --> D
```

Sơ đồ trên minh họa **một lần chạy** có ba mặt hàng và bật kiểm tra rủi ro. Lần chạy khác có thể không có nút R và có 1, 20 hoặc 100 nút kiểm tra mặt hàng. Những nút mới chỉ được biết sau khi `Tải đơn hàng` trả về dữ liệu.

Ta có thể mô tả số tác vụ kiểm tra của yêu cầu `r`:

\[
N(r) = |\operatorname{items}(r)| + \mathbf{1}_{\operatorname{needsRiskCheck}(r)}
\]

Trong đó `|items(r)|` là số mặt hàng, và hàm chỉ báo bằng 1 khi phải kiểm tra rủi ro. **Đồ thị tác vụ cụ thể** phụ thuộc dữ liệu của `r`.

Quá trình điển hình:

1. Runtime khởi chạy nút đọc hoặc khám phá dữ liệu.
2. Kết quả của nút này quyết định những tác vụ tiếp theo cần được tạo.
3. Runtime đăng ký các tác vụ mới và quan hệ phụ thuộc của chúng.
4. Những tác vụ độc lập có thể chạy đồng thời nếu đủ tài nguyên.
5. Nút tập hợp chỉ trở nên sẵn sàng khi **tập tác vụ thực tế của lần chạy** đạt điều kiện hoàn tất.

Đây là mô hình thường gặp ở trình thu thập dữ liệu theo liên kết, xử lý cây thư mục, thực thi truy vấn có nhánh phụ thuộc dữ liệu, hệ workflow sinh tác vụ hoặc xử lý một danh sách mục có độ dài thay đổi.

### Hai nghĩa của “động” cần giữ riêng

**Động theo từng lần chạy:** bản thiết kế tổng thể cho phép sinh tác vụ, nhưng mỗi yêu cầu sau khi mở rộng sẽ tạo ra một DAG tác vụ riêng. Trường hợp này thường được gọi là *dynamic task graph*, *dynamic fan-out/fan-in* hoặc *data-dependent DAG*.

**Chỉnh sửa topology của pipeline khi hệ thống đang hoạt động:** người vận hành hoặc chính runtime thêm/bớt toán tử và nối lại các cạnh của đồ thị đang xử lý. Việc này có thể đòi hỏi tạm dừng, chuyển trạng thái, thay đổi routing và bảo đảm các phần tử đang bay không bị thất lạc. **Không phải** runtime nào hỗ trợ dynamic task graph cũng hỗ trợ sửa một streaming topology đang chạy.

## 4. So sánh đồ thị tĩnh và động

| Tiêu chí | Đồ thị tĩnh | Đồ thị động |
| --- | --- | --- |
| Thời điểm xác định các nút/cạnh | Trước khi chạy phần công việc | Một phần được tạo hoặc thay đổi trong lúc chạy |
| Khả năng dự đoán cấu trúc | Cao; biết trước các bước xử lý | Phụ thuộc dữ liệu, điều kiện và quy tắc sinh tác vụ |
| Lập lịch | Có thể lập kế hoạch và tối ưu trước | Scheduler phải tiếp nhận các tác vụ mới khi xuất hiện |
| Song song | Theo các nhánh độc lập đã biết | Có thể mở rộng số nhánh song song theo dữ liệu |
| Bộ nhớ và tài nguyên | Thường dễ ước lượng hơn | Cần hạn mức cho fan-out, queue và trạng thái chờ |
| Giám sát và debug | Dễ liên kết với sơ đồ topology cố định | Cần theo dõi cả **template** và các **instance** sinh trong runtime |
| Thay đổi quy trình | Thường triển khai lại sơ đồ hoặc dùng các nhánh đã dự liệu | Có thể điều chỉnh tác vụ theo dữ liệu, có thêm độ phức tạp |
| Ví dụ phù hợp | ETL cố định, pipeline Reactive Streams có các toán tử định sẵn | Duyệt cây, phân rã tác vụ theo số lượng mục, workflow có bước phát sinh |

Không có kiểu nào luôn tốt hơn. Cần chọn theo thứ thực sự thay đổi: **số bản ghi**, **số lần chạy**, **số tác vụ trong một yêu cầu**, hay **chính cấu trúc pipeline**.

## 5. Hiện thực bằng `CompletableFuture` trong Java

`CompletableFuture` giúp mô tả phép tính được kích hoạt khi kết quả phụ thuộc sẵn sàng. Trong một ứng dụng Java, ta có thể kết hợp các bước cố định bằng `thenCombine` và tạo thêm các tác vụ phụ thuộc dữ liệu bằng `thenCompose`, `supplyAsync` và `allOf`.

Ví dụ Java 17 sau đây chứa cả hai phần:

- **Phần cố định:** `orderReady` và `customerReady` cùng cung cấp dữ liệu cho bước xác thực khách hàng.
- **Phần động:** sau khi biết danh sách `items`, tạo một tác vụ cho mỗi mặt hàng, đồng thời tạo thêm tác vụ rủi ro nếu `riskCheckRequired = true`.

```java
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

public class StaticAndDynamicGraphDemo {
    record Order(
        String id,
        String customerId,
        List<String> items,
        boolean riskCheckRequired
    ) {}

    record Customer(String id, String name) {}

    static String checkItem(String item) {
        // Thay bằng lời gọi tồn kho/dịch vụ xác thực trong ứng dụng thực.
        return "item:" + item + "=ok";
    }

    public static void main(String[] args) {
        ExecutorService executor = Executors.newFixedThreadPool(4);
        try {
            // Hai tác vụ đầu vào của phần đồ thị tĩnh.
            CompletableFuture<Order> orderReady =
                CompletableFuture.supplyAsync(
                    () -> new Order(
                        "O-42", "C-7",
                        List.of("SKU-A", "SKU-B", "SKU-C"),
                        true
                    ),
                    executor
                );

            CompletableFuture<Customer> customerReady =
                CompletableFuture.supplyAsync(
                    () -> new Customer("C-7", "Mai"),
                    executor
                );

            // Cấu trúc phụ thuộc của bước này được xác định trước.
            CompletableFuture<String> verifiedCustomer =
                orderReady.thenCombine(customerReady, (order, customer) -> {
                    if (!order.customerId().equals(customer.id())) {
                        throw new IllegalArgumentException(
                            "Khách hàng không khớp với đơn hàng"
                        );
                    }
                    return "Đơn " + order.id()
                        + " thuộc khách hàng " + customer.name();
                });

            // Chỉ sau khi biết nội dung order mới xác định số tác vụ.
            CompletableFuture<List<String>> checksReady =
                orderReady.thenCompose(order -> {
                    List<CompletableFuture<String>> checks = new ArrayList<>();

                    for (String item : order.items()) {
                        checks.add(CompletableFuture.supplyAsync(
                            () -> checkItem(item), executor
                        ));
                    }

                    if (order.riskCheckRequired()) {
                        checks.add(CompletableFuture.supplyAsync(
                            () -> "risk=ok", executor
                        ));
                    }

                    // allOf với mảng rỗng cũng hoàn tất ngay.
                    CompletableFuture<Void> allChecks =
                        CompletableFuture.allOf(
                            checks.toArray(new CompletableFuture<?>[0])
                        );

                    // join an toàn tại đây vì allChecks đã thành công.
                    return allChecks.thenApply(ignored ->
                        checks.stream()
                            .map(CompletableFuture::join)
                            .toList()
                    );
                });

            CompletableFuture<String> result =
                verifiedCustomer.thenCombine(checksReady,
                    (customerText, checks) ->
                        customerText + "; kiểm tra: "
                        + String.join(", ", checks)
                );

            System.out.println(result.join());
        } finally {
            executor.shutdown();
        }
    }
}
```

Kết quả với dữ liệu mẫu (thứ tự hiển thị theo thứ tự danh sách tác vụ):

```text
Đơn O-42 thuộc khách hàng Mai; kiểm tra: item:SKU-A=ok, item:SKU-B=ok, item:SKU-C=ok, risk=ok
```

**Đọc đồ thị theo thời điểm:** Khi vừa bắt đầu, chương trình đã biết `orderReady`, `customerReady` và các bước kết hợp cố định. Đến khi `orderReady` thành công, hàm truyền vào `thenCompose` mới được gọi và tạo số `CompletableFuture` kiểm tra tương ứng với dữ liệu. `allOf` tạo một điểm đồng bộ theo **tập tác vụ đã được sinh**; sau khi tất cả thành công, `thenApply` lấy kết quả rồi `thenCombine` ghép với phần xác thực khách hàng.

Nếu đổi danh sách mặt hàng thành hai mục và tắt kiểm tra rủi ro, phần động chỉ tạo **hai** future kiểm tra. Ta không phải khai báo trước một nút riêng cho mỗi vị trí trong danh sách.

**Chú ý:** `CompletableFuture` có thể mô tả đồ thị các giai đoạn/phụ thuộc được tạo lúc chạy, nhưng bản thân nó không phải một hệ quản trị streaming topology phân tán. Các quyết định phân phối tác vụ, lưu trạng thái lâu dài, retry hoặc checkpoint phải được xử lý riêng nếu ứng dụng cần.

### Vì sao không đặt `join()` ngay trong vòng tạo tác vụ?

Đoạn sau làm các việc gần như tuần tự:

```java
for (String item : order.items()) {
    String result = CompletableFuture
        .supplyAsync(() -> checkItem(item), executor)
        .join(); // Chờ từng phần tử trước khi tạo phần tử tiếp theo.
}
```

Hãy tạo mọi future cần thiết trước, rồi dùng `allOf` để ghép điểm chờ. Cách này biểu diễn đúng mục tiêu **fan-out** (tách tác vụ) và **fan-in** (tổng hợp kết quả), đồng thời cho phép runtime khai thác tính song song. Trong code production, cũng cần đặt giới hạn số tác vụ đồng thời để số lượng công việc tăng theo dữ liệu không làm cạn thread, hàng đợi hoặc kết nối.

## 6. Liên hệ với Reactive Streams, pipeline và backpressure

Reactive Streams thường mô tả một **chuỗi toán tử có topology đã biết**:

```mermaid
flowchart LR
    A[Publisher] --> B[map]
    B --> C[filter]
    C --> D[Subscriber]
```

Các sự kiện đến và đi liên tục; các toán tử này có thể xử lý hàng triệu phần tử mà không cần tạo lại topology cho từng phần tử. **Backpressure** giúp downstream thông báo khả năng nhận dữ liệu thông qua demand, từ đó kiểm soát tốc độ chuyển phần tử trong hệ thống tuân thủ giao thức.

Một pipeline cũng có thể triển khai **fan-out theo dữ liệu** ở bên trong một toán tử: mỗi phần tử tạo ra một xử lý bất đồng bộ, rồi các kết quả được hợp lại thành luồng chung. Số công việc đang chạy có thể biến đổi mạnh, trong khi topology của các toán tử cấp cao vẫn cố định. Vì vậy, nên mô tả rõ đang nói về *đồ thị toán tử* hay *đồ thị tác vụ cụ thể*.

Điểm khác nữa là **backpressure không tự động đảm bảo an toàn khi sinh hàng loạt tác vụ nội bộ**. Nếu một bản ghi đơn hàng có 1 triệu mục và code tạo ngay 1 triệu future, subscriber yêu cầu ít phần tử kết quả không đồng nghĩa 1 triệu việc kiểm tra đã được khống chế. Cần đồng thời giới hạn độ song song của các lời gọi con, kích thước buffer và dung lượng hàng đợi.

## 7. Khi đồ thị thay đổi, scheduler và trạng thái phải theo kịp

Trong đồ thị tĩnh, bộ lập lịch thường biết tập đỉnh từ đầu nên có thể tính toán thứ tự phụ thuộc, nhóm các công việc và lên kế hoạch tài nguyên. Trong đồ thị động, scheduler còn phải tiếp nhận tác vụ mới và duy trì thông tin nút nào đã đủ dữ liệu.

Ví dụ, khi nút A khám phá ra 4 tác vụ B1–B4 và một nút tổng hợp C:

```mermaid
flowchart TD
    A[Khám phá dữ liệu A] --> B1[Tác vụ B1]
    A --> B2[Tác vụ B2]
    A --> B3[Tác vụ B3]
    A --> B4[Tác vụ B4]
    B1 --> C[Tổng hợp C]
    B2 --> C
    B3 --> C
    B4 --> C
```

Nút C phải biết **tập phụ thuộc đã đóng** trước khi kết luận “tất cả đều xong”. Nếu hệ thống cho phép A bổ sung thêm B5 sau khi C đã phát kết quả, phải có quy tắc rõ ràng để xử lý: đợi thông báo hoàn tất sinh tác vụ, phát bản cập nhật mới, hoặc chuyển sang một nhóm xử lý tiếp theo. **Đếm số tác vụ hoàn tất** là chưa đủ nếu vẫn còn khả năng tạo tác vụ mới.

Với hệ phân tán, việc sinh tác vụ có thể diễn ra trên nhiều máy và bị ảnh hưởng bởi retry hoặc mất kết nối. Thiết kế cần chỉ rõ:

- **Định danh ổn định:** mỗi tác vụ có `requestId`, `taskId` hoặc khóa phù hợp để theo dõi và chống xử lý trùng.
- **Tính bền vững của trạng thái:** ghi nhận tác vụ đã tạo, đang chạy, thành công, thất bại; quyết định phục hồi sau crash.
- **Chính sách hoàn tất:** khi nào không còn tác vụ con có thể phát sinh; nhánh thất bại ảnh hưởng thế nào đến nút tổng hợp.
- **Giới hạn tài nguyên:** số nhánh song song tối đa, dung lượng queue, timeout và quota theo yêu cầu.
- **Quan sát được:** số tác vụ được sinh theo yêu cầu, độ sâu fan-out, độ trễ chờ phụ thuộc và các cạnh lỗi.

### Đồ thị có chu trình thì sao?

Nhiều đồ thị tác vụ sử dụng DAG để tránh vòng phụ thuộc. Tuy nhiên, một hệ thống dataflow có trạng thái có thể có vòng phản hồi cố ý, chẳng hạn lặp tính toán đến khi hội tụ. Cả mô hình tĩnh lẫn động đều phải bảo đảm có điều kiện bắt đầu và điều kiện dừng. Một chu trình mà mỗi nút đều đợi đầu ra của nút khác, không có token khởi tạo hoặc quy tắc giải phóng nào, có thể dẫn đến **deadlock**.

## 8. Chọn mô hình cho một bài toán thực tế

Chọn **đồ thị tĩnh** khi các bước xử lý và quan hệ phụ thuộc biết trước, chẳng hạn pipeline ETL luôn gồm đọc → chuẩn hóa → lọc → ghi. Dữ liệu lớn hay thay đổi theo ngày không phải lý do tự thân để chuyển sang topology động.

Chọn **đồ thị tác vụ động** khi số tác vụ hoặc quan hệ phụ thuộc chỉ được biết từ kết quả runtime, chẳng hạn duyệt cây thư mục chưa biết độ sâu hoặc tạo bước kiểm tra cho mỗi phần tử của một tập vừa tải. Cần có một cơ chế rõ ràng để kết thúc giai đoạn sinh tác vụ.

Xem xét **chỉnh sửa topology đang chạy** chỉ khi yêu cầu đòi hỏi thực sự thêm/bớt toán tử và chuyển các luồng dữ liệu giữa chúng. Khi đó, việc nâng cấp phiên bản đồ thị, chuyển trạng thái và bảo đảm tính nhất quán quan trọng không kém việc thêm nút mới.

Một số câu hỏi hỗ trợ thiết kế:

1. Điều gì thay đổi: **giá trị dữ liệu**, **số lượng tác vụ**, hay **cấu trúc toán tử**?
2. Khi nào biết đầy đủ các đầu vào của một nút tổng hợp?
3. Việc sinh tác vụ có thể tăng không giới hạn không; giới hạn song song đặt ở đâu?
4. Nếu một nhánh lỗi, cần hủy, thử lại, bỏ qua hay chờ các nhánh còn lại?
5. Có cần lưu các đỉnh và cạnh được tạo để phục hồi sau sự cố không?
6. Với streaming, nhu cầu downstream và backpressure được chuyển tới các tác vụ con bằng cách nào?

## 9. Những lỗi thiết kế thường gặp

| Lỗi | Hệ quả | Hướng khắc phục |
| --- | --- | --- |
| Coi “nhiều dữ liệu hơn” là “topology động” | Chọn hệ thống phức tạp hơn mức cần thiết | Tách rõ topology toán tử và số phần tử xử lý |
| Tạo vô hạn task theo danh sách đầu vào | Tràn queue, cạn CPU, bộ nhớ hoặc kết nối | Dùng concurrency limit, batching và cơ chế điều tiết |
| Cho nút tổng hợp chạy khi tác vụ hiện tại xong, dù còn tác vụ đang được tạo | Thiếu kết quả hoặc xuất kết quả quá sớm | Có tín hiệu **đã kết thúc sinh tác vụ** và barrier đúng nghĩa |
| Dùng `zip` để ghép dữ liệu vốn liên hệ bằng khóa | Ghép sai bản ghi khi dữ liệu đến lệch thứ tự | Join theo khóa, quy định thời gian chờ và xử lý phần tử thiếu |
| Không lưu dấu vết các tác vụ sinh tại runtime | Khó debug, retry gây xử lý lặp | Ghi task ID, quan hệ cha–con và trạng thái thực thi |
| Cho phép thêm cạnh tạo chu trình chờ vô hạn | Deadlock hoặc không thể hoàn thành workflow | Kiểm tra chu trình; với vòng phản hồi có chủ đích, xác định token khởi đầu và điều kiện dừng |

## 10. Tự luyện tập

**Bài 1.** Một ứng dụng có `Publisher → map → filter → Subscriber`. Hôm nay chạy 100 sự kiện, ngày mai chạy 2 triệu sự kiện. Đồ thị có phải động không?

*Gợi ý đáp án:* Nếu các toán tử/cạnh vẫn như cũ, **topology tĩnh**. Số phần tử và số lần một toán tử được kích hoạt đã thay đổi, không phải cấu trúc pipeline.

**Bài 2.** Một đơn hàng có số mặt hàng chỉ biết sau khi truy vấn cơ sở dữ liệu. Hệ thống cần kiểm tra từng mặt hàng và gửi email khi mọi kiểm tra thành công. Mô hình nào thích hợp?

*Gợi ý đáp án:* Dùng đồ thị tác vụ động: tải đơn hàng → tạo `N` tác vụ kiểm tra (theo `N` mặt hàng) → `allOf`/barrier → gửi email. Cần xử lý lỗi, timeout và giới hạn `N` tác vụ chạy đồng thời.

**Bài 3.** A có thể sinh thêm B1, B2, ... trong lúc chạy. Nút C đã nhận được hai kết quả và bắt đầu tổng hợp. Điều gì có thể sai?

*Gợi ý đáp án:* Nếu A chưa thông báo đã hoàn tất sinh tác vụ, C có thể bỏ sót B3 được tạo muộn. Cần biết **khi nào tập nhánh đã cố định**, rồi mới xác định tất cả nhánh đã hoàn tất.

**Bài 4.** Một streaming pipeline đang chạy phải bổ sung toán tử mã hóa giữa `map` và `sink`. Đây là thay đổi loại nào?

*Gợi ý đáp án:* Đây là **thay đổi topology của pipeline đang chạy**, cần xem cơ chế nâng cấp/reconfiguration và chuyển trạng thái của framework. Nó khác với việc tạo thêm các future con để xử lý một phần tử.

## Kết luận

**Đồ thị tĩnh** biết trước các nút/cạnh xử lý; dữ liệu và số lần kích hoạt có thể liên tục thay đổi mà topology vẫn giữ nguyên. **Đồ thị tác vụ động** bổ sung các nút và quan hệ phụ thuộc theo dữ liệu phát hiện được trong lúc chạy. **Topology thay đổi khi hệ thống đang hoạt động** là yêu cầu mạnh hơn, cần quản lý lại routing và trạng thái.

Khi xây dựng hệ thống dataflow, hãy xác định chính xác cấp độ nào cần linh hoạt, sau đó thiết kế quy tắc kích hoạt, điểm kết thúc fan-out, lịch thực thi, backpressure và cơ chế phục hồi tương ứng. Cách phân biệt này giúp ta chọn công cụ và mức phức tạp phù hợp với bài toán.
