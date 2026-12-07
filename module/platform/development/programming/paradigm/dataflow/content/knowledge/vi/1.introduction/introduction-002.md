# Vì sao mô tả quan hệ phụ thuộc thay vì thứ tự câu lệnh?

Khi viết chương trình, ta thường nghĩ theo thứ tự: *làm bước A, rồi B, rồi C*. Cách nhìn này phù hợp với một chuỗi công việc thật sự tuần tự. Nhưng trong nhiều hệ thống, một số bước **không cần chờ nhau**: chúng chỉ phải chờ dữ liệu đầu vào mà chúng sử dụng. Nếu mô tả tất cả thành một danh sách câu lệnh nối tiếp, ta dễ vô tình biến các ràng buộc không tồn tại thành thời gian chờ.

**Dataflow programming (lập trình theo luồng dữ liệu)** chuyển câu hỏi trọng tâm từ “câu lệnh nào chạy tiếp theo?” sang “tác vụ nào đã có đủ dữ liệu để chạy?”. Quan hệ phụ thuộc được biểu diễn bằng các nút xử lý và các cạnh truyền dữ liệu trong đồ thị. Khi một nút đã nhận đủ đầu vào, bộ lập lịch có thể thực thi nút đó mà không cần đợi những nút độc lập khác.

Bài học thuộc phần **Nhập môn** của module `DATAFLOW_PROGRAMMING`: nền tảng để học thiết kế pipeline, ghép luồng, lập lịch, backpressure, xử lý phân tán và hiện thực bằng `CompletableFuture` hoặc Reactive Streams.

## 1. Một bài toán, hai cách mô tả

Giả sử hệ thống xử lý một đơn hàng cần:

1. **A – Tra cứu khách hàng** từ dịch vụ khách hàng.
2. **B – Kiểm tra tồn kho** từ dịch vụ kho.
3. **C – Quyết định xử lý đơn** dựa trên kết quả của cả A và B.
4. **D – Trả kết quả** sau khi C hoàn tất.

Nếu viết theo trình tự thuần túy, ta có thể hình dung:

```text
A: tra cứu khách hàng
B: kiểm tra tồn kho
C: quyết định xử lý đơn từ kết quả A và B
D: trả kết quả
```

Danh sách này khiến B chờ A, dù B không sử dụng kết quả của A. Điều kiện nghiệp vụ thực sự chỉ là **C phải chờ A và B; D phải chờ C**.

```mermaid
flowchart TD
    I["Yêu cầu xử lý đơn hàng"] --> A["A. Tra cứu khách hàng"]
    I --> B["B. Kiểm tra tồn kho"]
    A --> C["C. Quyết định xử lý đơn"]
    B --> C
    C --> D["D. Trả kết quả"]
```

Trong đồ thị trên, **không có cạnh A → B hoặc B → A**. Vì vậy, hệ thống *có quyền* chạy A và B đồng thời, hoặc theo thứ tự bất kỳ nếu tài nguyên giới hạn. C chỉ được chạy khi các đầu vào cần thiết đã sẵn sàng. Đó là khác biệt cơ bản giữa mô tả một **thứ tự toàn phần** và mô tả một **thứ tự bộ phận**.

Thử giả định A mất 120 ms, B mất 200 ms và C mất 30 ms; bỏ qua thời gian của D:

| Phương án | Đường thực thi | Thời gian lý tưởng |
|---|---|---:|
| Tuần tự | A → B → C | 120 + 200 + 30 = **350 ms** |
| Theo phụ thuộc | A và B có thể chạy song song → C | max(120, 200) + 30 = **230 ms** |

Mức cải thiện 120 ms chỉ là ví dụ trong điều kiện có tài nguyên để thực thi đồng thời và không tính chi phí lập lịch, giao tiếp hay tranh chấp tài nguyên. **Đồ thị phụ thuộc cho phép concurrency; nó không tự bảo đảm chương trình sẽ chạy song song hoặc nhanh hơn.**

## 2. Đồ thị trả lời chính xác câu hỏi “phải chờ điều gì?”

Một mô hình dataflow có thể được mô tả bằng đồ thị `G = (V, E)`:

- `V` là tập các **nút**: phép biến đổi, truy vấn, tác vụ hoặc giai đoạn xử lý.
- `E` là tập các **cạnh có hướng** biểu thị dữ liệu hoặc kết quả được chuyển từ nút này sang nút khác.
- Một nút chỉ có thể chạy khi các đầu vào **bắt buộc cho lần thực thi đó** đã sẵn sàng, tùy quy tắc kích hoạt của hệ thống.

Với ví dụ đơn hàng, ta có `A → C`, `B → C`, `C → D`. Bởi vậy, hai lịch chạy `A, B, C, D` và `B, A, C, D` đều hợp lệ. Việc thêm cạnh `A → B` sẽ tạo ra một ràng buộc không cần thiết, làm giảm cơ hội thực thi đồng thời.

Có ba khái niệm cần phân biệt:

| Khái niệm | Câu hỏi cần trả lời | Ví dụ |
|---|---|---|
| **Phụ thuộc dữ liệu** | Tác vụ cần kết quả nào làm đầu vào? | C cần kết quả từ A và B |
| **Thứ tự nghiệp vụ** | Có hiệu ứng nào bắt buộc xảy ra trước hiệu ứng khác? | Chỉ gửi xác nhận sau khi thanh toán thành công |
| **Lịch thực thi** | Hệ thống thực sự dùng luồng, máy và thời điểm nào? | A và B cùng chạy trên hai luồng; C chạy sau |

Dataflow giúp làm rõ phụ thuộc dữ liệu, nhưng thứ tự nghiệp vụ vẫn phải được mô hình hóa bằng cạnh hoặc một cơ chế phối hợp phù hợp. Bộ lập lịch chỉ được tự do lựa chọn **trong phạm vi các ràng buộc đã khai báo**.

## 3. Vì sao cách mô tả phụ thuộc hữu ích?

### 3.1. Bộc lộ công việc độc lập và đường găng

Khi các phụ thuộc hiện rõ, ta xác định được phần nào có thể chạy đồng thời và phần nào nằm trên **đường găng** (critical path). Trong ví dụ trên, nếu B là nhánh lâu nhất thì giảm thời gian của B tác động trực tiếp đến độ trễ chung; tăng tốc A từ 120 xuống 50 ms có thể không làm kết quả xuất hiện sớm hơn vì C vẫn phải đợi B.

Điều này hỗ trợ đo đạc, phân bổ tài nguyên, tối ưu hóa và quyết định công việc nào nên được cache hoặc chạy gần nguồn dữ liệu.

### 3.2. Tách logic nghiệp vụ khỏi cơ chế lập lịch

Lập trình viên mô tả “C phụ thuộc A và B”. Runtime có thể chọn chạy A/B trên các luồng khác nhau, trên cùng luồng hoặc ở các máy khác nhau, miễn là tôn trọng phụ thuộc và ngữ nghĩa chương trình. Nhờ vậy, cùng một logic có thể dùng nhiều chiến lược thực thi khi tải hoặc hạ tầng thay đổi.

Điều này **không có nghĩa** chương trình imperative không thể chạy đồng thời. Imperative vẫn có `thread`, `async/await`, tác vụ và hàng đợi. Điểm khác là dataflow xem **mối quan hệ giữa kết quả** như cấu trúc chính để tổ hợp chương trình.

### 3.3. Tái sử dụng và ghép các bước xử lý

Mỗi nút có thể nhận dữ liệu rõ ràng và trả kết quả rõ ràng. Các pipeline như “nhận sự kiện → chuẩn hóa → kiểm tra → làm giàu → ghi dữ liệu” dễ được tổ hợp, thay thế hoặc kiểm thử từng bước hơn nếu đầu vào/đầu ra được định nghĩa minh bạch.

Với xử lý phân tán, đồ thị còn cho phép suy nghĩ về nơi đặt từng tác vụ, cách chuyển dữ liệu giữa các máy và mức độ song song của từng nhánh. Tuy nhiên, tốc độ mạng, việc chuyển dữ liệu và xử lý lỗi có thể lớn hơn lợi ích của chạy đồng thời.

### 3.4. Dễ nhận diện điểm cần phối hợp và chịu tải

Một nút nhiều đầu vào là điểm **join**: phải biết khi nào đủ dữ liệu để tiếp tục. Một nút phát dữ liệu cho nhiều nhánh là điểm **fan-out**: phải xem từng nhánh có chịu được tốc độ đầu vào hay không. Khi vẽ đồ thị, những vị trí này hiển lộ rõ, giúp thiết kế buffer, giới hạn số tác vụ đang chạy và backpressure từ sớm.

## 4. Từ mô tả phụ thuộc đến Java `CompletableFuture`

`CompletableFuture` cho phép biểu diễn một kết quả sẽ có trong tương lai và nối tiếp các phép biến đổi phụ thuộc vào kết quả đó. Ví dụ Java sau có thể chạy độc lập (Java 17 trở lên):

```java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

public class DataflowDemo {
    static String loadCustomer(String orderId) {
        pause(120); // Giả lập truy vấn dịch vụ
        return "Khách của " + orderId;
    }

    static int checkStock(String sku) {
        pause(200); // Giả lập truy vấn dịch vụ
        return 3;
    }

    static String decide(String customer, int quantity) {
        pause(30);
        return quantity > 0
                ? "Chấp nhận đơn hàng của " + customer
                : "Từ chối: hết hàng";
    }

    static void pause(long milliseconds) {
        try {
            Thread.sleep(milliseconds);
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
            throw new IllegalStateException("Tác vụ bị ngắt", e);
        }
    }

    public static void main(String[] args) {
        ExecutorService executor = Executors.newFixedThreadPool(2);
        try {
            CompletableFuture<String> customer =
                    CompletableFuture.supplyAsync(
                            () -> loadCustomer("DH-42"), executor);

            CompletableFuture<Integer> stock =
                    CompletableFuture.supplyAsync(
                            () -> checkStock("SP-01"), executor);

            // Chỉ quyết định khi cả customer và stock đã hoàn thành.
            CompletableFuture<String> decision =
                    customer.thenCombine(stock, DataflowDemo::decide);

            // Chờ kết quả tại ranh giới cuối cùng của ví dụ.
            System.out.println(decision.join());
        } finally {
            executor.shutdown();
        }
    }
}
```

Lưu tệp thành `DataflowDemo.java`, chạy `javac DataflowDemo.java` rồi `java DataflowDemo`. Hai tác vụ `loadCustomer` và `checkStock` được gửi lên executor hai luồng; `thenCombine` biểu diễn điểm join: hàm `decide` chỉ nhận hai giá trị sau khi cả hai future hoàn tất thành công. `join()` chỉ xuất hiện ở ranh giới của chương trình mẫu để in kết quả, không nằm giữa các nhánh độc lập.

So sánh với cách viết tuần tự:

```java
String customer = loadCustomer("DH-42"); // Chờ xong A
int stock = checkStock("SP-01");          // Sau đó mới làm B
String decision = decide(customer, stock);
```

Hai đoạn chương trình cùng mô tả nghiệp vụ, nhưng phiên bản `CompletableFuture` cho phép A và B cùng được thực thi. API quan trọng cần phân biệt:

- `thenApply`: biến đổi **đồng bộ** giá trị đã có từ một future.
- `thenCompose`: nối một thao tác **trả về future khác**, tránh lồng `CompletableFuture<CompletableFuture<T>>`.
- `thenCombine`: kết hợp **hai future độc lập** khi cả hai có kết quả thành công.
- `allOf`: tạo mốc hoàn tất cho nhiều future; cần lấy giá trị cụ thể từ các future thành phần nếu muốn dùng kết quả.
- `exceptionally`, `handle`, `whenComplete`: những cách khác nhau để phục hồi, biến đổi hoặc quan sát lỗi.

Đây là mô hình **dataflow ở mức tác vụ/kết quả một lần**. Trong ứng dụng thật, không nên tạo số lượng tác vụ không giới hạn, không chặn luồng bằng `join()` ở giữa pipeline và không cho I/O blocking chạy tràn lan trên executor dùng cho công việc CPU. Lỗi của future đầu vào có thể khiến bước kết hợp hoàn tất với lỗi; phần xử lý failure phải được thiết kế chủ động.

## 5. Khi dữ liệu là một luồng liên tục

Ở ví dụ đơn hàng, mỗi future tạo ra **một kết quả**. Nhưng hệ thống nhận hàng nghìn sự kiện mỗi giây cần xử lý **chuỗi kết quả theo thời gian**:

```mermaid
flowchart LR
    S["Nguồn sự kiện"] --> P["Parse"]
    P --> V["Validate"]
    V --> E["Enrich"]
    E --> K["Ghi dữ liệu"]
```

Mỗi phần tử dữ liệu đi qua các bước tùy điều kiện; các phần tử khác nhau có thể được xử lý gối đầu. Lúc này xuất hiện hai vấn đề mà việc vẽ cạnh phụ thuộc chưa tự giải quyết:

**Ghép luồng và đồng bộ:** Với hai nguồn sự kiện, “đủ dữ liệu” có thể mang nghĩa khác nhau: ghép theo khóa, theo timestamp, theo cửa sổ thời gian hoặc chỉ lấy phần tử mới nhất. Quy tắc join và chính sách xử lý sự kiện đến muộn phải được xác định rõ.

**Backpressure:** Nếu nguồn sinh 10.000 sự kiện/giây nhưng bước ghi chỉ xử lý được 2.000 sự kiện/giây, hàng đợi sẽ tăng nếu không điều tiết. Hệ thống phải giới hạn dữ liệu đang chờ, điều chỉnh tốc độ phát, hoặc dùng một chính sách như buffer có giới hạn, bỏ bớt hoặc từ chối tải tùy yêu cầu nghiệp vụ. **Dataflow không tự động tạo backpressure.**

Reactive Streams giải quyết việc phối hợp tốc độ qua giao thức giữa `Publisher` và `Subscriber`: bên nhận yêu cầu một lượng phần tử thông qua `request(n)`, bên phát tuân thủ lượng yêu cầu đó. Java `java.util.concurrent.Flow` cung cấp các interface theo mô hình này. `CompletableFuture` hữu ích để phối hợp các kết quả một lần, còn Reactive Streams phù hợp khi cần xử lý liên tục nhiều phần tử và quản lý nhu cầu tiêu thụ.

## 6. Các giới hạn dễ bị hiểu sai

| Nhận định dễ nhầm | Cách hiểu đúng |
|---|---|
| “Có đồ thị là mọi bước sẽ chạy song song.” | Chỉ những bước độc lập mới *có thể* chạy đồng thời; executor, tài nguyên và chính sách lập lịch quyết định thực tế. |
| “Chỉ cần biểu diễn phụ thuộc là không thể xảy ra race condition.” | Trạng thái chia sẻ, side effect và truy cập tài nguyên chung vẫn cần đồng bộ hoặc thiết kế bất biến. |
| “Dataflow lúc nào cũng nhanh hơn tuần tự.” | Chi phí điều phối, truyền dữ liệu, tạo task và join có thể lớn hơn lợi ích, nhất là với bước xử lý rất nhỏ. |
| “Đồ thị xử lý luôn là DAG.” | Pipeline hữu hạn thường được mô tả bằng DAG; các hệ thống streaming có thể có vòng phản hồi, trạng thái hoặc lặp và cần ngữ nghĩa riêng. |
| “Mỗi sự kiện luôn được xử lý đúng một lần.” | Bảo đảm xử lý/ghi dữ liệu phụ thuộc cơ chế checkpoint, retry, idempotency, giao dịch và nền tảng thực thi. |
| “Có `CompletableFuture` là đã có backpressure.” | Future quản lý kết quả của tác vụ; nó không cung cấp giao thức demand cho luồng nhiều phần tử. |

Một phản ví dụ đặc biệt quan trọng: “trừ tiền → ghi nhận thanh toán → gửi biên nhận”. Dù ba bước đều có thể nhận dữ liệu đầu vào, chúng còn bị ràng buộc bởi **hiệu ứng nghiệp vụ**. Không được suy luận rằng có thể hoán đổi thứ tự chỉ vì một bước không đọc trực tiếp biến kết quả của bước kia. Cần thể hiện các ràng buộc này một cách tường minh và xử lý trường hợp một bước thất bại sau khi bước trước đã thành công.

## 7. Khi nào nên mô hình hóa bằng phụ thuộc?

Nên ưu tiên cách nhìn dataflow khi công việc có các nhánh độc lập, nhiều bước kết hợp kết quả, pipeline dữ liệu, tác vụ bất đồng bộ hoặc cần thay đổi chiến lược lập lịch. Nó đặc biệt có ích để nhận diện phần việc có thể chạy đồng thời và các điểm cần đồng bộ.

Một chuỗi xử lý rất ngắn, hoàn toàn tuyến tính, với thứ tự side effect cố định có thể rõ ràng hơn dưới dạng các câu lệnh tuần tự. Hai cách tổ chức có thể cùng tồn tại: **mỗi nút dataflow** vẫn có thể chứa mã imperative, trong khi **đồ thị tổng thể** mô tả phụ thuộc giữa các nút.

Khi thiết kế một luồng mới, hãy tự hỏi:

1. Tác vụ này **thật sự cần đầu ra của bước nào**? Đâu là thứ tự do nghiệp vụ bắt buộc?
2. Nếu hai bước độc lập, có thể chạy chúng đồng thời mà vẫn giữ cùng ngữ nghĩa hay không?
3. Khi một nhánh chậm, lỗi hoặc bị hủy, những nhánh còn lại và tác vụ join nên làm gì?
4. Có bao nhiêu tác vụ/phần tử có thể đang chờ cùng lúc? Cần giới hạn nào để tránh quá tải?
5. Nên đo độ trễ của từng nút, hàng đợi, số tác vụ đang chạy và đường găng như thế nào?

### Tự kiểm tra

**Tình huống:** Pipeline có ba bước: `X` đọc file cấu hình, `Y` lấy dữ liệu từ API, `Z` chuẩn hóa dữ liệu API theo cấu hình. Không có side effect hoặc điều kiện ngầm nào khác.

- `Z` cần chờ bước nào?
- `X` và `Y` có cần cạnh phụ thuộc giữa chúng không?
- Nếu API mất 800 ms còn đọc cấu hình mất 10 ms, tối ưu riêng bước đọc cấu hình xuống 1 ms có giúp giảm đáng kể độ trễ cuối cùng không?

**Đáp án:** `Z` phải chờ cả `X` và `Y`; không cần cạnh giữa `X` và `Y`; tối ưu `X` thường không giảm đáng kể thời gian hoàn tất vì `Y` quyết định đường găng, giả sử chúng chạy đồng thời và chi phí khác không đổi.

**Điểm cần nhớ:** Thứ tự câu lệnh cho biết *ta đã chọn chạy thế nào*; đồ thị phụ thuộc cho biết *ta bắt buộc phải chờ điều gì*. Mô tả chính xác các quan hệ bắt buộc giữ nguyên tính đúng đắn, đồng thời mở ra lựa chọn lập lịch, phối hợp luồng và mở rộng hệ thống.
