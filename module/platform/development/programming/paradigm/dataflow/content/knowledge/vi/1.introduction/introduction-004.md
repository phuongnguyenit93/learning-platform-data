# Từ biểu thức đơn giản đến mạng xử lý dữ liệu

## Mục tiêu học tập

Sau bài này, người học có thể:

- Chuyển một biểu thức số học thành **đồ thị phụ thuộc dữ liệu** và xác định những phép tính có thể thực thi độc lập.
- Phân biệt **nút xử lý**, **cạnh truyền dữ liệu**, **đầu vào/đầu ra**, **fan-out**, **fan-in** và **join**.
- Mở rộng đồ thị từ một biểu thức đơn lẻ thành pipeline và mạng xử lý gồm nhiều nhánh, nhiều nguồn, nhiều đích.
- Giải thích điều kiện để một nút chạy, vai trò của bộ lập lịch, hàng đợi, đồng bộ dữ liệu và **backpressure**.
- Đọc và viết ví dụ dataflow cơ bản bằng Java `CompletableFuture`, đồng thời nhận biết khi nào cần mô hình Reactive Streams.
- Nhận diện các rủi ro khi đồ thị có trạng thái, lỗi, dữ liệu đến lệch nhịp hoặc tác dụng phụ.

Trong mô hình **dataflow programming** (lập trình theo luồng dữ liệu), thứ tự thực thi được quyết định chủ yếu bởi **dữ liệu nào đã sẵn sàng và nút nào phụ thuộc vào dữ liệu đó**. Ta mô tả các phép biến đổi và quan hệ phụ thuộc thành một đồ thị; hệ thống thực thi các nút khi có đủ đầu vào phù hợp. Cách nhìn này áp dụng từ một biểu thức đơn giản đến pipeline ETL, xử lý sự kiện, hệ thống phân tán và các luồng phản ứng (*reactive streams*).

## 1. Bắt đầu từ một biểu thức

Xét biểu thức:

\[
z = (a+b)\times(c-d)
\]

Với `a = 2`, `b = 3`, `c = 10`, `d = 4`, kết quả là `z = 30`.

Một chương trình tuần tự có thể viết:

```java
int a = 2, b = 3, c = 10, d = 4;
int left = a + b;       // 5
int right = c - d;      // 6
int z = left * right;   // 30
```

Tuy nhiên, phép cộng `(a+b)` và phép trừ `(c-d)` **không phụ thuộc nhau**. Chỉ phép nhân cần đợi cả hai kết quả. Đó là cấu trúc mà đồ thị dataflow làm lộ rõ:

```mermaid
flowchart LR
    A["a = 2"] --> SUM["Cộng (+)"]
    B["b = 3"] --> SUM
    C["c = 10"] --> SUB["Trừ (−)"]
    D["d = 4"] --> SUB
    SUM --> MUL["Nhân (×)"]
    SUB --> MUL
    MUL --> Z["z = 30"]
```

Đọc đồ thị từ trái sang phải:

1. Khi `a` và `b` có mặt, nút `Cộng` có thể tính `left`.
2. Khi `c` và `d` có mặt, nút `Trừ` có thể tính `right` mà không cần đợi nút `Cộng`.
3. Nút `Nhân` chỉ được kích hoạt sau khi **cả** `left` và `right` sẵn sàng.
4. Kết quả `z` có thể đưa đến một nút xử lý khác, ghi ra hệ thống lưu trữ hoặc trả về cho người gọi.

Điểm cốt lõi: **thứ tự giữa `Cộng` và `Trừ` không phải là điều kiện đúng đắn của chương trình**. Thứ tự giữa từng phép tính ấy và `Nhân` mới là điều kiện bắt buộc. Bộ lập lịch có thể chạy hai nhánh đồng thời nếu có tài nguyên, nhưng không có cam kết rằng chạy song song luôn nhanh hơn: chi phí lập lịch và truyền dữ liệu đôi khi lớn hơn phép tính.

### Đồ thị mô tả điều gì?

Có thể biểu diễn đồ thị bằng \(G=(V,E)\):

| Thành phần | Ý nghĩa | Trong ví dụ |
| --- | --- | --- |
| **Nút (node/operator)** | Một phép biến đổi dữ liệu, có thể có một hay nhiều đầu vào/đầu ra | `Cộng`, `Trừ`, `Nhân` |
| **Cạnh (edge)** | Quan hệ phụ thuộc và đường đi của dữ liệu giữa các nút | `Cộng → Nhân` |
| **Nguồn (source)** | Tạo dữ liệu đầu vào cho đồ thị | `a`, `b`, `c`, `d` |
| **Đích (sink)** | Tiêu thụ kết quả cuối hoặc tạo tác dụng phụ | Xuất `z` |
| **Token/phần tử dữ liệu** | Một giá trị hoặc thông điệp được truyền qua cạnh | `5` từ `Cộng`, `6` từ `Trừ` |
| **Điều kiện sẵn sàng** | Quy tắc xác định khi nào nút có đủ đầu vào để chạy | `Nhân` cần `left` **và** `right` |

Ở mức biểu thức, đồ thị là một **DAG** (*directed acyclic graph* – đồ thị có hướng không chu trình). Ta có thể tìm một thứ tự topo hợp lệ, ví dụ `Cộng → Trừ → Nhân` hoặc `Trừ → Cộng → Nhân`. Cả hai bảo toàn phụ thuộc; hệ thống có thể xen kẽ hoặc chạy đồng thời những nút không phụ thuộc nhau.

**Lưu ý:** Cạnh đồ thị có thể biểu diễn giá trị cụ thể, kết quả bất đồng bộ (*future/promise*), luồng phần tử hoặc một quan hệ phụ thuộc cần hoàn tất. Cách truyền dữ liệu cụ thể tùy framework; không nên mặc định rằng mọi cạnh đều là một hàng đợi riêng.

## 2. Từ cây biểu thức đến đồ thị có chia sẻ kết quả

Biểu thức đơn lẻ thường tạo thành cây, nhưng kết quả trung gian có thể được **tái sử dụng**:

\[
p = a+b,\qquad q = p\times c,\qquad r=p-d
\]

```mermaid
flowchart LR
    A[a] --> SUM["p = a + b"]
    B[b] --> SUM
    SUM --> MUL["q = p × c"]
    SUM --> SUB["r = p − d"]
    C[c] --> MUL
    D[d] --> SUB
```

Nút `p` có **fan-out**: một đầu ra cấp dữ liệu cho nhiều nhánh. Hai nhánh sau `p` có thể chạy độc lập. Nếu `p` là một phép xử lý tốn kém, chia sẻ kết quả giúp tránh lặp lại việc tính toán, miễn là cách lưu/chia sẻ dữ liệu bảo đảm tính đúng đắn và vòng đời phù hợp.

Ở chiều ngược lại, khi nhiều nhánh cùng đi vào một nút, ta có **fan-in**. Ví dụ, nút `Nhân` kết hợp hai giá trị (`left`, `right`). Với dòng dữ liệu có nhiều phần tử, việc kết hợp này còn cần **quy tắc ghép cặp**: theo ID, theo vị trí, theo cửa sổ thời gian hay theo khóa nghiệp vụ. Chỉ nối hai cạnh vào một nút không bảo đảm hai thông điệp thuộc cùng đối tượng.

| Mẫu tổ chức | Ví dụ | Câu hỏi thiết kế quan trọng |
| --- | --- | --- |
| **Map/transform** | Chuẩn hóa từng bản ghi | Nút có thể xử lý từng phần tử độc lập không? |
| **Filter** | Loại bản ghi không hợp lệ | Bản ghi bị loại sẽ được ghi log, trả lỗi hay bỏ qua? |
| **Fan-out / broadcast** | Gửi sự kiện đến hai bộ phân tích | Các nhánh cần cùng tham chiếu hay bản sao dữ liệu? |
| **Fan-in / join** | Kết hợp tồn kho và điểm rủi ro cho cùng đơn hàng | Ghép theo khóa nào; đợi tối đa bao lâu? |
| **Merge** | Hợp nhất sự kiện từ nhiều nguồn | Thứ tự giữa các nguồn có cần bảo toàn không? |
| **Aggregate/reduce** | Tính tổng doanh thu theo phút | Trạng thái tích lũy ở đâu; khi nào kết thúc một nhóm? |
| **Sink** | Ghi cơ sở dữ liệu, gửi kết quả | Làm thế nào tránh ghi hoặc gửi trùng khi chạy lại? |

## 3. Nâng biểu thức thành pipeline xử lý

Một pipeline biến đầu ra của bước trước thành đầu vào của bước sau:

```mermaid
flowchart LR
    SOURCE["Nhận dữ liệu"] --> PARSE["Parse"]
    PARSE --> VALIDATE["Validate"]
    VALIDATE --> NORMALIZE["Normalize"]
    NORMALIZE --> AGG["Aggregate"]
    AGG --> SINK["Xuất kết quả"]
```

Ví dụ với log truy cập: đọc sự kiện HTTP, giải mã JSON, loại bản ghi sai, chuẩn hóa URL, đếm số truy cập theo route, rồi ghi thống kê. Mỗi bước là một phép biến đổi có hợp đồng đầu vào/đầu ra. Ta có thể thêm nhánh xử lý lỗi sau `Validate`, hoặc chia nhỏ bước `Normalize` thành các nút độc lập.

Pipeline này có hai cách vận hành phổ biến:

- **Batch:** xử lý một tập dữ liệu hữu hạn; một bước có thể đợi toàn bộ batch trước khi thực hiện (ví dụ `groupBy` toàn bộ dữ liệu).
- **Streaming:** các phần tử liên tục đến; bước sau có thể bắt đầu khi nhận được phần tử thích hợp, ngay cả khi nguồn chưa kết thúc. Các nút có thể đồng thời xử lý những phần tử khác nhau đang ở các giai đoạn khác nhau.

Không phải mọi nút trong pipeline đều xử lý từng phần tử ngay lập tức. Nút tổng hợp theo cửa sổ, sắp xếp toàn cục hoặc join có thể cần lưu trạng thái và đợi thêm dữ liệu. **Streaming không đồng nghĩa với không có bộ đệm**, và pipeline không tự bảo đảm xử lý đồng thời nếu toàn bộ bước bị chạy trong một luồng.

## 4. Từ pipeline đến mạng nhiều nhánh: ví dụ đơn hàng

Hãy xây dựng một mạng xử lý đơn hàng. Mỗi đơn hàng có `orderId`, thông tin sản phẩm, số lượng, người mua và thời gian phát sinh. Hệ thống cần vừa kiểm tra tồn kho vừa tính điểm rủi ro, sau đó mới ra quyết định.

```mermaid
flowchart LR
    SRC["Sự kiện đơn hàng"] --> PARSE["Giải mã"]
    PARSE --> VALID["Kiểm tra hợp lệ"]
    VALID -->|Hợp lệ| DEDUP["Loại trùng orderId"]
    VALID -->|Không hợp lệ| BAD["Luồng lỗi / DLQ"]
    DEDUP --> STOCK["Kiểm tra tồn kho"]
    DEDUP --> RISK["Tính điểm rủi ro"]
    STOCK --> JOIN["Join theo orderId"]
    RISK --> JOIN
    JOIN --> DECIDE["Quyết định"]
    DECIDE --> STORE["Lưu kết quả"]
    DECIDE --> EVENT["Phát sự kiện kết quả"]
```

Đây là một **mạng dataflow** vì có nhiều nhánh, nhiều điểm hợp nhất và nhiều kết quả đầu ra:

1. `Giải mã` và `Kiểm tra hợp lệ` biến dữ liệu thô thành thông điệp có cấu trúc; bản ghi lỗi đi theo cạnh riêng thay vì làm hỏng toàn bộ luồng.
2. `Loại trùng` nhận diện những `orderId` đã xử lý theo một chính sách và thời hạn lưu cụ thể. Đây thường là nút **có trạng thái**.
3. `Kiểm tra tồn kho` và `Tính điểm rủi ro` chỉ phụ thuộc vào đơn hàng đã hợp lệ, nên có thể được chạy đồng thời.
4. `Join theo orderId` chỉ đưa hai kết quả của **cùng đơn** vào nút `Quyết định`. Khi thiếu một nhánh, hệ thống cần chính sách timeout, retry hoặc đánh dấu chưa đủ thông tin.
5. `Lưu kết quả` và `Phát sự kiện kết quả` là các **tác dụng phụ**. Cần quy tắc chống thực thi trùng, nhất quán và xử lý lỗi riêng.

Ví dụ, kết quả kiểm tra tồn kho cho đơn `O-102` đến trước, trong khi điểm rủi ro của `O-101` đến sau. Nếu chỉ ghép theo thứ tự đến, mạng có thể ra quyết định sai. Nút `Join` phải ghép **đúng khóa `orderId`**, kèm phiên bản hoặc quy tắc thời gian khi dữ liệu có thể cập nhật.

### Một sự kiện đi qua mạng như thế nào?

Giả sử `O-101` hợp lệ. Sau `Dedup`, luồng tách thành hai tác vụ:

| Nhánh | Đầu vào | Đầu ra |
| --- | --- | --- |
| Tồn kho | `O-101` | `{orderId: "O-101", inStock: true}` |
| Rủi ro | `O-101` | `{orderId: "O-101", riskScore: 0.12}` |
| Join | Hai kết quả cùng `orderId` | `{orderId: "O-101", inStock: true, riskScore: 0.12}` |
| Quyết định | Kết quả đã join, ngưỡng nghiệp vụ giả định `< 0.50` | `APPROVED` |

Mỗi nút chỉ cần hiểu hợp đồng đầu vào và đầu ra của mình. Khi dữ liệu mới đến, mạng có thể xử lý đơn `O-102` ở bước giải mã trong lúc `O-101` đang được kiểm tra rủi ro. Đó là tính **pipeline concurrency**: nhiều phần tử cùng xuất hiện ở các giai đoạn khác nhau.

## 5. Khi nào một nút được chạy?

Trong đồ thị tính toán hữu hạn, một nút được xem là *ready* khi mọi phụ thuộc bắt buộc đã hoàn tất. Bộ lập lịch có thể:

1. Tìm các nút không còn phụ thuộc chưa giải quyết.
2. Đưa chúng vào hàng đợi thực thi nếu có tài nguyên.
3. Khi một nút hoàn thành, truyền kết quả đến các nút phía sau.
4. Đánh dấu nút kế tiếp đủ điều kiện nếu mọi đầu vào đã sẵn sàng.

Với biểu thức ở mục 1, `Cộng` và `Trừ` là hai nút ready ban đầu; `Nhân` chỉ ready sau khi cả hai nút hoàn tất. Trong hệ thống streaming, quy tắc tổng quát tương tự nhưng áp dụng cho **từng phần tử, nhóm phần tử hoặc cửa sổ dữ liệu**. Nút join có thể ready cho `O-101` nhưng chưa ready cho `O-102`.

**Điều kiện sẵn sàng không đồng nghĩa thực thi ngay.** Một nút ready vẫn có thể phải đợi CPU, thread, kết nối mạng, tài nguyên I/O hoặc giới hạn đồng thời. Thêm nhiều nút không tự động tăng thông lượng nếu chúng cùng tranh chấp một tài nguyên.

### Đường găng và mức độ song song

Giả sử `Cộng` mất 4 ms, `Trừ` mất 7 ms và `Nhân` mất 2 ms, bỏ qua chi phí điều phối:

| Cách thực hiện | Tổng thời gian lý tưởng |
| --- | --- |
| Tuần tự: `Cộng → Trừ → Nhân` | `4 + 7 + 2 = 13 ms` |
| Hai nhánh song song, rồi `Nhân` | `max(4, 7) + 2 = 9 ms` |

Đường dài nhất theo thời gian xử lý (ở đây là `Trừ → Nhân`) là **critical path/đường găng**. Bổ sung tài nguyên cho nút không nằm trên đường găng có thể không rút ngắn độ trễ của kết quả cuối. Với mạng xử lý liên tục, ta còn phải quan tâm đến **throughput** (số phần tử xử lý mỗi giây), hàng đợi và độ trễ theo từng phân vị, không chỉ tổng thời gian của một phần tử.

## 6. Mã Java: biểu thức trở thành đồ thị `CompletableFuture`

`CompletableFuture` cho phép khai báo quan hệ phụ thuộc mà không cần tự viết câu lệnh `wait` giữa các tác vụ. Ví dụ Java 17 sau tương đương với đồ thị `(a+b) * (c-d)`:

```java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

public class ExpressionDataflow {
    public static void main(String[] args) {
        ExecutorService executor = Executors.newFixedThreadPool(2);

        try {
            CompletableFuture<Integer> left = CompletableFuture.supplyAsync(
                () -> 2 + 3, executor
            );

            CompletableFuture<Integer> right = CompletableFuture.supplyAsync(
                () -> 10 - 4, executor
            );

            CompletableFuture<Integer> result = left.thenCombine(
                right, (sum, difference) -> sum * difference
            );

            System.out.println("z = " + result.join()); // z = 30
        } finally {
            executor.shutdown();
        }
    }
}
```

Chạy ví dụ bằng JDK 17 trở lên:

```bash
javac ExpressionDataflow.java
java ExpressionDataflow
```

Phân tích các cạnh của đồ thị:

- `supplyAsync(..., executor)` tạo hai tác vụ nguồn có thể thực thi độc lập trên executor.
- `left.thenCombine(right, ...)` tạo nút kết hợp **chỉ chạy khi cả hai future hoàn tất thành công**.
- `result.join()` là điểm chờ ở rìa ngoài, nơi chương trình lấy kết quả cuối; mã khai báo các quan hệ phụ thuộc trước khi chờ.
- `executor.shutdown()` ngừng tiếp nhận tác vụ mới sau khi xử lý xong; nó không thay cho cơ chế hủy, timeout hay khôi phục khi một tác vụ bị treo.

Ở ví dụ nhỏ này, phép cộng và trừ quá nhanh để song song mang lại lợi ích thực tế; mục tiêu của mã là biểu diễn phụ thuộc. Ngoài ra, `thenCombine` có thể thực thi hàm kết hợp trên luồng hoàn thành một trong hai future, còn các biến thể `thenCombineAsync` có thể đặt công việc lên executor. **`CompletableFuture` mô hình hóa kết quả bất đồng bộ và các nhánh phụ thuộc; tự nó không cung cấp backpressure cho một luồng phần tử không giới hạn.**

Một số toán tử thường gặp khi xây đồ thị bất đồng bộ:

| API | Quan hệ trong đồ thị | Tình huống |
| --- | --- | --- |
| `thenApply(fn)` | Một đầu vào → một biến đổi đồng bộ | Chuyển đổi kết quả sau khi future hoàn thành |
| `thenCompose(fn)` | Kết quả bước trước → future của bước sau | Bước 2 phải gọi tác vụ bất đồng bộ dựa trên kết quả bước 1 |
| `thenCombine(other, fn)` | Hai nhánh → một nút join | Kết hợp tồn kho và điểm rủi ro |
| `allOf(futures...)` | Nhiều nhánh → tín hiệu đã hoàn tất | Đợi cả nhóm tác vụ; vẫn cần lấy kết quả từ từng future |
| `exceptionally(fn)` / `handle(fn)` | Nhánh xử lý lỗi hoặc kết quả | Chuyển lỗi thành giá trị dự phòng hoặc kết quả miền nghiệp vụ |
| `orTimeout(...)` | Giới hạn thời gian chờ kết quả | Tránh đợi vô hạn ở một nhánh |

Trong đồ thị lớn, nên quyết định rõ tác vụ nào chạy trên executor CPU và tác vụ nào liên quan I/O chờ lâu. Không nên tạo một future cho mỗi thông điệp của nguồn vô hạn mà không giới hạn số tác vụ đang chờ.

## 7. Mạng xử lý liên tục: tốc độ và backpressure

Trong streaming, nguồn có thể phát nhanh hơn nút tiêu thụ. Ví dụ nguồn tạo **1.000 thông điệp/giây**, nhưng nút `Aggregate` chỉ xử lý **600 thông điệp/giây**. Nếu không chặn hoặc giảm tốc, hàng đợi tăng trung bình **400 thông điệp/giây**. Sau 60 giây, lượng tồn có thể tăng khoảng **24.000 thông điệp** (giả sử tốc độ ổn định, không mất thông điệp và không có nút khác can thiệp).

Khi bộ đệm tăng không giới hạn, thời gian chờ, sử dụng bộ nhớ và nguy cơ quá tải đều tăng. **Backpressure** là cơ chế để phía tiêu thụ truyền tín hiệu về khả năng tiếp nhận, giúp giới hạn số phần tử đang được phát hoặc đang chờ.

```mermaid
flowchart LR
    PRODUCER["Producer"] -->|"Dữ liệu"| BUFFER["Hàng đợi có giới hạn"]
    BUFFER -->|"Dữ liệu"| CONSUMER["Consumer"]
    CONSUMER -.->|"Yêu cầu thêm N phần tử"| PRODUCER
```

Các biện pháp thường dùng là giới hạn hàng đợi, giới hạn tác vụ đồng thời, điều tiết nguồn, tăng năng lực của nút chậm, hoặc sử dụng một chính sách tràn đã xác định. **Không thể vừa bảo đảm không mất dữ liệu, bộ nhớ hữu hạn và tốc độ phát vô hạn khi tốc độ xử lý thấp hơn tốc độ nhận trong thời gian dài**; hệ thống phải chặn, lưu bền vững, giảm tải hoặc thay đổi một trong các điều kiện đó.

Với **Reactive Streams**, giao thức `Publisher`–`Subscriber`–`Subscription` cho phép subscriber yêu cầu một lượng phần tử qua `request(n)`. Điều này giúp kiểm soát *demand* trên luồng, nếu các thành phần thực hiện đúng hợp đồng. Reactive Streams và `CompletableFuture` phục vụ hai nhu cầu có liên quan nhưng khác nhau:

| Thuộc tính | `CompletableFuture<T>` | Reactive Streams / `Flow.Publisher<T>` |
| --- | --- | --- |
| Sản phẩm chính | Một kết quả cuối hoặc một lỗi | Chuỗi 0 đến nhiều phần tử, có thể kết thúc hoặc không |
| Kết hợp phụ thuộc | `thenApply`, `thenCompose`, `thenCombine` | Biến đổi, lọc, gộp, ghép luồng tùy thư viện |
| Điều tiết luồng liên tục | Không có demand/backpressure tích hợp | `request(n)` và hợp đồng demand |
| Phù hợp | Tác vụ bất đồng bộ hữu hạn, DAG | Pipeline sự kiện liên tục, luồng nhiều phần tử |

Java `java.util.concurrent.Flow` định nghĩa các giao diện theo tinh thần Reactive Streams; nó không tự cung cấp toàn bộ tập toán tử cao cấp như `merge`, `window`, `join`. Những toán tử này thường cần thư viện hoặc hiện thực bổ sung. Một `Publisher` cũng không tự giải quyết chuyện phát lại, lưu bền, phân vùng hay đảm bảo xử lý đúng một lần.

## 8. Khi đồ thị cần trạng thái, thời gian và vòng lặp

Biểu thức số học có đủ đầu vào và không cần nhớ các lần chạy trước. Mạng thực tế phức tạp hơn:

**Trạng thái.** `Dedup` phải nhớ `orderId` đã thấy; `Aggregate` cần tổng tích lũy; join có thể giữ kết quả của một nhánh trong lúc chờ nhánh kia. Khi chạy phân tán, trạng thái phải gắn với khóa, có quy tắc hết hạn và cơ chế khôi phục phù hợp. Nếu thiếu những quy tắc đó, bộ nhớ có thể tăng mãi.

**Thời gian.** Sự kiện có thể đến trễ hoặc đảo thứ tự. Cần phân biệt *event time* (thời điểm sự kiện thực sự xảy ra) với *processing time* (thời điểm hệ thống xử lý). Để tính số đơn theo phút theo event time, một hệ thống streaming thường dùng **window** và **watermark** (ước lượng tiến độ thời gian sự kiện), cùng chính sách dành cho sự kiện đến trễ. Đồng hồ xử lý không thể thay thế hoàn toàn thời gian sự kiện khi độ trễ mạng thay đổi.

**Chu trình.** DAG phù hợp với phụ thuộc hữu hạn, nhưng một số bài toán lặp (ví dụ thuật toán tối ưu lặp, xử lý phản hồi, cập nhật trạng thái đến khi hội tụ) cần cạnh hồi tiếp. Khi có chu trình, không thể chỉ chạy topo như DAG; phải định nghĩa **trạng thái ban đầu hoặc token khởi tạo**, điều kiện tiến triển và giới hạn/điều kiện dừng để tránh bế tắc hoặc lặp vô hạn. Đồ thị có chu trình không sai, nhưng có ngữ nghĩa thực thi khác với DAG của biểu thức đầu bài.

**Lỗi và tác dụng phụ.** Nếu `Kiểm tra tồn kho` thất bại, join cần quy tắc timeout/retry hoặc truyền lỗi rõ ràng; không nên treo vĩnh viễn. Nếu việc gửi sự kiện bị retry sau khi đã gửi thành công nhưng mất phản hồi, bên nhận có thể thấy bản sao. Các nhánh ghi dữ liệu hoặc gửi thông báo cần khóa chống trùng, thao tác idempotent hay thiết kế giao dịch/phối hợp thích hợp. Một đồ thị phụ thuộc đúng **không tự bảo đảm tính nhất quán xuyên nhiều dịch vụ**.

Các bảo đảm *at-most-once*, *at-least-once* hoặc *exactly-once* phụ thuộc vào nguồn dữ liệu, lưu trạng thái, checkpoint, cơ chế phát lại và hệ thống đích. Không nên suy ra chúng chỉ từ việc sử dụng DAG, future hoặc publisher.

## 9. Thiết kế một mạng dataflow từ đầu

Khi mở rộng một phép biến đổi thành mạng xử lý trong thực tế, có thể lần lượt trả lời những câu hỏi sau:

1. **Dữ liệu vào/ra là gì?** Xác định schema, kiểu, ID, thời gian và điều kiện hợp lệ của từng sự kiện.
2. **Phép xử lý nào thực sự phụ thuộc nhau?** Tách các bước độc lập thành nhánh, nhưng giữ một cạnh nếu bước sau cần kết quả của bước trước.
3. **Nơi nào cần ghép hoặc gom dữ liệu?** Chỉ rõ khóa join, cửa sổ, timeout, thứ tự và điều kiện đủ dữ liệu; xác định điểm phải giữ trạng thái.
4. **Nút nào có tác dụng phụ?** Ghi nhận cách retry, chống trùng, bù trừ hoặc đảm bảo tính nhất quán với hệ thống đích.
5. **Năng lực từng nút và giới hạn tài nguyên là bao nhiêu?** Chỉ rõ giới hạn đồng thời, kích thước hàng đợi, backpressure và cách xử lý khi quá tải.
6. **Khi nào xem như xong hoặc thất bại?** Mô tả đầu ra thành công, nhánh lỗi, dữ liệu đến trễ, hủy bỏ và chiến lược khôi phục.
7. **Quan sát được đồ thị thế nào?** Gắn correlation ID, ghi metrics về throughput/latency/queue depth, log lỗi có ngữ cảnh và truy vết từ source đến sink.

Một bảng hợp đồng tối thiểu cho ví dụ đơn hàng:

| Nút | Đầu vào | Đầu ra / trường hợp lỗi | Trạng thái cần giữ |
| --- | --- | --- | --- |
| `Validate` | `RawOrder` | `ValidOrder` hoặc `InvalidOrder` | Không bắt buộc |
| `Dedup` | `ValidOrder` | Đơn chưa từng xử lý hoặc nhánh trùng | Tập khóa có TTL / lưu bền tùy yêu cầu |
| `CheckStock` | `ValidOrder` | `StockResult(orderId, ...)` hoặc lỗi dịch vụ | Có thể không cần tại nút |
| `ScoreRisk` | `ValidOrder` | `RiskResult(orderId, ...)` hoặc timeout | Có thể không cần tại nút |
| `Join` | Hai kết quả cùng `orderId` | `EnrichedOrder` hoặc trạng thái thiếu dữ liệu | Bộ đệm ghép cặp có TTL |
| `Decide` | `EnrichedOrder` | `Decision` | Không bắt buộc nếu quy tắc thuần hàm |
| `Persist` | `Decision` | Xác nhận ghi / lỗi | Idempotency key hoặc cơ chế giao dịch phù hợp |

### Những nhầm lẫn thường gặp

- **Vẽ đồ thị rồi cho rằng hệ thống tự động song song:** khả năng song song còn phụ thuộc executor, giới hạn concurrency, scheduling và tài nguyên thực tế.
- **Coi join như ghép hai bản ghi đến gần nhau nhất:** phải xác định khóa tương quan và quy tắc thiếu/trễ dữ liệu.
- **Cho mọi nhánh một hàng đợi không giới hạn:** khi một sink chậm, tồn đọng tích lũy làm tăng độ trễ và dùng hết bộ nhớ.
- **Dùng chung state có thể sửa từ nhiều nút mà không đồng bộ:** kết quả trở nên phụ thuộc thứ tự chạy và khó tái hiện lỗi.
- **Retry tác vụ có tác dụng phụ mà không chống trùng:** có thể gửi thông báo hoặc ghi đơn hàng nhiều lần.
- **Nhầm async với streaming:** một future cho một kết quả khác với một publisher phát nhiều phần tử có kiểm soát demand.

## 10. Bài thực hành tự kiểm tra

Cho ba đơn hàng đi qua mạng ở mục 4. Quy tắc minh họa: chỉ duyệt khi `inStock = true` **và** `riskScore < 0.50`.

| `orderId` | `inStock` | `riskScore` |
| --- | --- | --- |
| `O-201` | `true` | `0.22` |
| `O-202` | `false` | `0.11` |
| `O-203` | `true` | `0.78` |

Hãy thử tự trả lời:

1. Trong ba đơn trên, đơn nào được duyệt theo quy tắc giả định?
2. Nếu kết quả tồn kho của `O-202` đến trước điểm rủi ro của `O-201`, join phải giữ dữ liệu thế nào?
3. Nếu nguồn có 500 sự kiện/giây và sink xử lý 350 sự kiện/giây trong 20 giây, hàng đợi sẽ tăng khoảng bao nhiêu sự kiện khi không có backpressure?
4. Nếu bước chấm điểm rủi ro chậm, tăng thêm thread cho bước `Validate` có chắc cải thiện độ trễ quyết định không? Vì sao?

### Đáp án tham khảo

1. Chỉ `O-201` được duyệt; `O-202` hết hàng, còn `O-203` vượt ngưỡng rủi ro.
2. Ghép theo `orderId`, lưu tạm từng kết quả của nhánh cho đến khi nhận được đối tác cùng khóa, hoặc xử lý timeout/hết hạn theo chính sách.
3. Tăng xấp xỉ `(500 − 350) × 20 = 3.000` sự kiện, giả sử tốc độ ổn định và không có biện pháp điều tiết hoặc mất dữ liệu.
4. Không chắc. Nếu đường găng nằm ở nhánh chấm điểm rủi ro, tối ưu nút `Validate` không giải quyết được nút thắt ấy.

## Kết luận

Từ biểu thức `(a+b)×(c-d)`, ta đã có đầy đủ ý tưởng nền tảng của dataflow: **nút tạo hoặc biến đổi dữ liệu, cạnh thể hiện phụ thuộc và nút kết hợp chỉ chạy khi đầu vào phù hợp đã sẵn sàng**. Khi thay giá trị số bằng bản ghi hoặc sự kiện, ta có pipeline; khi thêm phân nhánh, join, trạng thái và nhiều sink, ta có một mạng xử lý dữ liệu. Ở quy mô thực tế, lập lịch, backpressure, lỗi, thời gian sự kiện và tính nhất quán quyết định mạng đó có vận hành đúng và ổn định hay không. Đây là nền tảng để tiếp tục học các mô hình lập lịch dataflow, xử lý phân tán, `CompletableFuture` và Reactive Streams.
