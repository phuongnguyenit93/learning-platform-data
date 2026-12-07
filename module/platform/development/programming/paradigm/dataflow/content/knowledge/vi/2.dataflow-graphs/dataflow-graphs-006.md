# Đồ thị không chu trình (DAG) và đồ thị có phản hồi

## Mục tiêu học tập

Sau bài này, người học có thể:

- Giải thích DAG (*Directed Acyclic Graph*) và đồ thị có phản hồi trong mô hình **dataflow programming**, từ cấu trúc đến ngữ nghĩa thực thi.
- Vẽ đồ thị phụ thuộc cho một pipeline, xác định các nút sẵn sàng, thứ tự topo và những công việc có thể chạy đồng thời.
- Phát hiện chu trình, phân biệt chu trình gây chờ lẫn nhau với **vòng phản hồi có trạng thái và độ trễ được thiết kế chủ ý**.
- Thiết kế vòng phản hồi với giá trị khởi tạo, quy tắc cập nhật, điều kiện dừng, giới hạn tài nguyên và xử lý lỗi.
- Liên hệ DAG và feedback với lập lịch, `CompletableFuture`, Reactive Streams, backpressure và xử lý phân tán.

Trong lập trình **dataflow**, công việc được mô tả bằng một đồ thị: **nút** thực hiện phép biến đổi, **cạnh** thể hiện dữ liệu hoặc phụ thuộc giữa các nút. Từ biểu thức tính toán, pipeline ETL đến hệ thống xử lý sự kiện, cấu trúc đồ thị trả lời câu hỏi: *Công việc nào cần kết quả từ công việc nào?* Hai họ cấu trúc cơ bản là **đồ thị không chu trình (DAG)** và **đồ thị có phản hồi (feedback/cyclic graph)**. Chúng khác nhau chủ yếu ở cách xác định thời điểm một nút có đủ dữ liệu, cách lập lịch và cách bảo đảm quá trình luôn có tiến triển.

## 1. Từ quan hệ phụ thuộc đến đồ thị có hướng

Một đồ thị có hướng ký hiệu \(G = (V, E)\), trong đó \(V\) là tập nút và \(E\) là tập cạnh có hướng. Với cạnh \(u \rightarrow v\), dữ liệu hoặc kết quả của `u` được dùng bởi `v` (hoặc `v` cần `u` hoàn tất), tùy ngữ nghĩa của hệ thống.

| Thành phần | Trong đồ thị tính toán hữu hạn | Trong đồ thị xử lý luồng |
| --- | --- | --- |
| Nút | Phép tính/tác vụ có đầu vào và kết quả | Operator xử lý nhiều thông điệp theo thời gian |
| Cạnh | Quan hệ phụ thuộc, kết quả hoặc `Future` | Kênh truyền phần tử, đôi khi có hàng đợi/bộ đệm |
| Điều kiện chạy | Những phụ thuộc bắt buộc đã hoàn tất | Có đủ phần tử/tín hiệu phù hợp theo quy tắc của operator |
| Trạng thái | Thường nằm trong kết quả của tác vụ | Có thể kéo dài qua nhiều phần tử, khóa hoặc cửa sổ |
| Điểm kết thúc | Khi mọi kết quả cần thiết đã hoàn thành | Có thể kết thúc hoặc hoạt động liên tục |

**Không nên nhầm cạnh với một thread hay một lời gọi hàm cụ thể.** Cùng một đồ thị logic có thể chạy tuần tự trên một thread, song song trên nhiều thread hoặc phân tán trên nhiều máy. Đồ thị thể hiện những gì *được phép* chạy, còn bộ lập lịch và tài nguyên quyết định những gì *thực sự* chạy đồng thời.

## 2. DAG: phụ thuộc có hướng, không quay lại

**DAG** là đồ thị có hướng không chứa bất kỳ chu trình có hướng nào: không tồn tại một đường đi theo chiều cạnh xuất phát từ nút `A` rồi quay trở lại chính `A`.

Ví dụ, hệ thống tính giá đơn hàng cần làm ba việc: đọc đơn, tính tiền hàng và tính phí giao hàng, sau đó tổng hợp giá cuối cùng.

```mermaid
flowchart LR
    ORDER["Đơn hàng"] --> VALID["Kiểm tra dữ liệu"]
    VALID --> SUBTOTAL["Tính tiền hàng"]
    VALID --> SHIPPING["Tính phí giao hàng"]
    SUBTOTAL --> FINAL["Tổng giá"]
    SHIPPING --> FINAL
    FINAL --> RESULT["Kết quả"]
```

Đồ thị trên có những tính chất quan trọng:

1. `Kiểm tra dữ liệu` phải hoàn tất trước khi hai nhánh bắt đầu.
2. `Tính tiền hàng` và `Tính phí giao hàng` độc lập với nhau sau bước kiểm tra, nên có thể thực thi đồng thời.
3. `Tổng giá` cần kết quả từ **cả hai nhánh**; đây là điểm **fan-in/join**.
4. Không nút nào cần kết quả của chính nó thông qua một đường đi ngược. Vì vậy, phụ thuộc có thể được giải quyết theo một thứ tự hữu hạn.

### 2.1. Thứ tự topo (*topological order*)

Một **thứ tự topo** là thứ tự liệt kê các nút sao cho với mọi cạnh \(u \rightarrow v\), `u` xuất hiện trước `v`. DAG luôn có ít nhất một thứ tự topo; có thể có nhiều thứ tự hợp lệ.

Với ví dụ trên, hai thứ tự đều đúng:

```text
Đơn hàng → Kiểm tra → Tiền hàng → Phí giao hàng → Tổng giá → Kết quả
Đơn hàng → Kiểm tra → Phí giao hàng → Tiền hàng → Tổng giá → Kết quả
```

Thứ tự topo là một cách **lập lịch tuần tự hợp lệ**, không phải yêu cầu rằng hệ thống buộc phải chạy tuần tự. Khi có hai nút độc lập đã sẵn sàng và đủ tài nguyên, chúng có thể chạy song song.

Một thuật toán phổ biến để tìm thứ tự topo là **Kahn**:

1. Tính `in-degree` (số cạnh đi vào) của từng nút.
2. Đưa các nút có `in-degree = 0` vào hàng đợi sẵn sàng.
3. Lấy một nút ra, đưa vào kết quả, rồi giảm `in-degree` của các nút nhận cạnh từ nó.
4. Bất kỳ nút nào vừa có `in-degree = 0` đều có thể được đưa vào hàng đợi.
5. Nếu xử lý đủ mọi nút, đồ thị là DAG. Nếu vẫn còn nút nhưng hàng đợi trống, đồ thị có chu trình.

Với biểu diễn danh sách kề, thuật toán này có độ phức tạp \(O(|V| + |E|)\) về thời gian.

### 2.2. Nút sẵn sàng và đường găng

Trong một DAG tác vụ, nút trở thành **ready** khi các phụ thuộc yêu cầu đã hoàn tất thành công (hoặc kết quả lỗi đã được xử lý theo chính sách). Tập nút ready thay đổi khi tác vụ hoàn thành. Bộ lập lịch lựa chọn nút ready để chạy dựa trên CPU, giới hạn đồng thời, độ ưu tiên và khả năng truy cập tài nguyên.

Giả sử sau bước `Kiểm tra dữ liệu`, nhánh tiền hàng mất 8 ms, nhánh phí giao hàng mất 5 ms và bước tổng hợp mất 2 ms. Bỏ qua chi phí điều phối:

| Cách thực thi hai nhánh | Thời gian phần đồ thị sau kiểm tra |
| --- | ---: |
| Tuần tự | `8 + 5 + 2 = 15 ms` |
| Đồng thời | `max(8, 5) + 2 = 10 ms` |

Đường phụ thuộc kéo dài nhất theo thời gian thực thi gọi là **đường găng** (*critical path*). Với DAG gồm các nút có thời lượng \(d(v)\), thời điểm hoàn thành lý tưởng sớm nhất của nút `v` khi không giới hạn tài nguyên có thể tính:

\[
T(v) = d(v) + \max_{u \in pred(v)} T(u)
\]

Nếu `v` không có tiền nhiệm, lấy \(T(v) = d(v)\). Công thức cho thấy giảm thời gian của một nút nằm ngoài đường găng chưa chắc cải thiện độ trễ kết quả cuối. Trong thực tế còn có chi phí tạo tác vụ, truyền dữ liệu, tranh chấp tài nguyên và chờ hàng đợi.

### 2.3. DAG không nhất thiết là một cây

Nếu kết quả chuẩn hóa của một đơn hàng được gửi đồng thời tới nhánh chấm điểm rủi ro và nhánh phân tích tồn kho, đó là **fan-out**. Hai nhánh có thể hợp nhất ở một nút quyết định. Một kết quả được dùng bởi nhiều nút khiến đồ thị không còn là cây thuần túy nhưng vẫn là DAG.

```mermaid
flowchart LR
    SOURCE["Đơn hàng"] --> NORMALIZE["Chuẩn hóa"]
    NORMALIZE --> INVENTORY["Kiểm tra tồn kho"]
    NORMALIZE --> RISK["Chấm điểm rủi ro"]
    INVENTORY --> JOIN["Ghép theo orderId"]
    RISK --> JOIN
    JOIN --> DECIDE["Quyết định"]
```

Trong pipeline xử lý nhiều đơn, mỗi cạnh có thể truyền một chuỗi thông điệp. Nút `Ghép` phải ghép hai kết quả theo cùng `orderId`, không ghép tùy tiện theo thời điểm đến. Sự có mặt của fan-out, fan-in hoặc trạng thái tại nút **không tự tạo chu trình**.

## 3. Chu trình: khi một kết quả quay lại làm đầu vào

Đồ thị sau có chu trình `A → B → C → A`:

```mermaid
flowchart LR
    A[A] --> B[B]
    B --> C[C]
    C --> A
```

Không có thứ tự topo nào thỏa mãn đồng thời ba cạnh trên: muốn chạy `A` phải có `C`; muốn có `C` phải có `B`; muốn có `B` phải có `A`. Trong mô hình **tác vụ chạy một lần, mọi đầu vào đều bắt buộc và ban đầu chưa có kết quả**, tất cả đều chờ nhau: đồ thị không thể bắt đầu.

Tuy nhiên, **đồ thị có chu trình không đồng nghĩa với sai hoặc luôn bị deadlock**. Nếu một cạnh phản hồi có độ trễ, trạng thái ban đầu, thông điệp khởi tạo, hoặc quy tắc cho phép chạy khi có một phần đầu vào, chu trình có thể mô tả một thuật toán lặp hợp lệ.

### Phân biệt chu trình phụ thuộc và phản hồi qua thời gian

Xét phép cập nhật trạng thái:

\[
x_{k+1} = f(x_k, u_k)
\]

Trong đó:

- \(x_k\) là trạng thái ở bước `k`;
- \(u_k\) là đầu vào mới ở bước `k`;
- \(f\) là hàm xử lý;
- \(x_{k+1}\) là trạng thái **cho bước tiếp theo**.

Ở thời điểm tính \(x_{k+1}\), giá trị \(x_k\) đã có từ trước. Cạnh từ đầu ra quay lại trạng thái được hiểu là **phản hồi có độ trễ một bước**, không phải yêu cầu lấy đầu ra tương lai để tính chính đầu ra ấy.

```mermaid
flowchart LR
    INIT["Khởi tạo x0 (một lần)"] --> STATE["Trạng thái x_k"]
    INPUT["Đầu vào u_k"] --> UPDATE["Cập nhật f(x_k, u_k)"]
    STATE --> UPDATE
    UPDATE --> OUTPUT["Đầu ra bước k"]
    UPDATE --> DELAY["Lưu x_(k+1) cho bước sau"]
    DELAY -.->|"Bước k + 1"| STATE
```

Nút **lưu trạng thái/delay** tạo ranh giới giữa hai bước xử lý. Trạng thái được khởi tạo một lần từ `x0` rồi lần lượt cập nhật; mũi tên phản hồi không có nghĩa là cộng đồng thời hai giá trị vào trạng thái mỗi khi chạy. Đây là cách diễn giải quan trọng để tránh hiểu sai vòng phản hồi thành đệ quy tức thời.

## 4. Ví dụ chi tiết: tính gần đúng căn bậc hai theo phản hồi

Ta muốn tìm \(\sqrt{10}\) bằng lặp Newton với số dương khởi tạo \(x_0 = 1\):

\[
x_{k+1} = \frac{1}{2}\left(x_k + \frac{10}{x_k}\right)
\]

Mỗi vòng dùng kết quả của vòng trước. Những vòng tính này **không thể thực hiện cùng lúc** nếu chưa biết \(x_k\). Với dữ liệu minh họa:

| Bước | Giá trị gần đúng | Vai trò |
| --- | ---: | --- |
| `k = 0` | `1.000000` | Trạng thái khởi tạo |
| `k = 1` | `5.500000` | Cập nhật từ `x0` |
| `k = 2` | `3.659091` | Cập nhật từ `x1` |
| `k = 3` | `3.196005` | Cập nhật từ `x2` |
| `k = 4` | `3.162456` | Tiến gần nghiệm |

Ta có thể **trải vòng lặp** (*unroll*) thành một DAG hữu hạn nếu biết trước số vòng:

```mermaid
flowchart LR
    X0["x0 = 1"] --> F0["f"]
    F0 --> X1["x1"]
    X1 --> F1["f"]
    F1 --> X2["x2"]
    X2 --> F2["f"]
    F2 --> X3["x3"]
```

Đồ thị phản hồi là một cách biểu diễn **gọn** cho việc lặp đi lặp lại mẫu `x → f → x mới`. Nếu triển khai thành các bước riêng, phụ thuộc **trong một vòng** có thể là DAG, còn sự chuyển tiếp **giữa các vòng** mang ý nghĩa phản hồi.

Vòng lặp thực tế cần ít nhất ba thành phần:

1. **Khởi tạo:** cung cấp `x0` để có thể chạy vòng đầu.
2. **Cập nhật:** định nghĩa hàm `f` và cách dùng kết quả mới cho vòng tiếp theo.
3. **Kết thúc/giới hạn:** dừng khi sai khác giữa hai vòng nhỏ hơn `epsilon`, khi đạt số vòng tối đa hoặc khi nhận lỗi không thể xử lý.

Nếu thiếu điều kiện dừng, thuật toán hội tụ vẫn có thể chạy mãi; nếu hàm cập nhật không hội tụ, điều kiện sai số không bao giờ đạt. Với hệ thống điều khiển hoạt động liên tục, vòng phản hồi có thể không có điểm kết thúc bình thường, nhưng vẫn cần cơ chế dừng an toàn, giám sát và giới hạn tài nguyên.

## 5. Java: hiện thực DAG và phản hồi có trạng thái

### 5.1. DAG với `CompletableFuture`

Ví dụ Java 17 sau tạo hai nhánh độc lập rồi kết hợp kết quả. Mỗi `CompletableFuture` đại diện cho một kết quả bất đồng bộ; `thenCombine` thể hiện cạnh phụ thuộc tại nút tổng hợp.

```java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

public class DagExample {
    public static void main(String[] args) {
        ExecutorService pool = Executors.newFixedThreadPool(2);
        try {
            CompletableFuture<Integer> subtotal =
                CompletableFuture.supplyAsync(() -> 120, pool);

            CompletableFuture<Integer> shipping =
                CompletableFuture.supplyAsync(() -> 15, pool);

            CompletableFuture<Integer> total = subtotal.thenCombine(
                shipping, Integer::sum
            );

            System.out.println("Tong gia: " + total.join()); // 135
        } finally {
            pool.shutdown();
        }
    }
}
```

`subtotal` và `shipping` có thể hoàn thành theo thứ tự bất kỳ. Nút `total` chỉ nhận đủ hai giá trị khi cả hai future hoàn tất thành công. Nếu một nhánh thất bại, future kết hợp cũng không cho ra tổng thông thường; chương trình thực tế phải có chính sách phục hồi hoặc báo lỗi rõ ràng.

`CompletableFuture` phù hợp với DAG tác vụ hữu hạn. Nó **không tự hỗ trợ vòng lặp phản hồi** và không cung cấp cơ chế kiểm soát tốc độ theo `request(n)` cho chuỗi sự kiện vô hạn. Không nên cố tạo chu trình kiểu `futureA` chờ `futureB` trong khi `futureB` lại chờ `futureA` mà thiếu nguồn hoàn thành độc lập: cả hai có thể chờ mãi.

### 5.2. Vòng phản hồi với cập nhật trạng thái tường minh

Với thuật toán Newton, cách triển khai dễ kiểm tra nhất là biểu diễn ranh giới vòng lặp bằng một biến trạng thái rõ ràng. Ví dụ Java 17:

```java
public class FeedbackExample {
    public static void main(String[] args) {
        final double target = 10.0;
        final double epsilon = 1e-8;
        final int maxIterations = 100;

        double x = 1.0; // token/trang thai khoi tao
        boolean converged = false;

        for (int step = 0; step < maxIterations; step++) {
            double next = 0.5 * (x + target / x);
            if (!Double.isFinite(next)) {
                throw new IllegalStateException("Gia tri khong hop le");
            }

            if (Math.abs(next - x) < epsilon) {
                x = next;
                converged = true;
                break;
            }

            x = next; // phan hoi sang buoc ke tiep
        }

        if (!converged) {
            throw new IllegalStateException("Khong hoi tu dung han");
        }
        System.out.printf("Can bac hai gan dung: %.8f%n", x);
    }
}
```

Chạy từng ví dụ sau khi lưu đúng tên file tương ứng:

```bash
javac DagExample.java
java DagExample
javac FeedbackExample.java
java FeedbackExample
```

Trong ví dụ phản hồi, `x` là **trạng thái của bước hiện tại**, `next` là đầu ra của phép biến đổi. Gán `x = next` là ranh giới phản hồi cho vòng sau. `epsilon` cho tiêu chí hội tụ, còn `maxIterations` chặn vòng lặp nếu có lỗi logic hoặc thuật toán không hội tụ.

Trong dataflow phân tán, trạng thái tương tự có thể được lưu tại operator theo khóa, tại checkpoint hoặc trong một dịch vụ trạng thái. Tính đúng đắn đòi hỏi xác định ai sở hữu trạng thái, cách cập nhật và khôi phục sau sự cố.

## 6. So sánh DAG và đồ thị có phản hồi

| Tiêu chí | DAG | Đồ thị có phản hồi |
| --- | --- | --- |
| Cấu trúc | Không có đường đi theo hướng cạnh quay lại nút ban đầu | Có ít nhất một chu trình có hướng |
| Thứ tự topo toàn đồ thị | Có | Không có nếu xét đủ mọi cạnh trong chu trình |
| Nguồn để bắt đầu | Nút đầu vào hoặc nút không còn phụ thuộc | Thường cần **seed**, trạng thái khởi tạo, delay hoặc quy tắc kích hoạt đặc biệt trong vòng |
| Kiểu xử lý thường gặp | ETL hữu hạn, build system, tác vụ workflow, DAG của `CompletableFuture` | Tối ưu lặp, xử lý phản hồi, điều khiển, thuật toán hội tụ, xử lý sự kiện có trạng thái |
| Lập lịch | Theo phụ thuộc, có thể dựa vào thứ tự topo | Theo bước/vòng, token, sự kiện hoặc trạng thái; cần quy tắc cho chu trình |
| Kết thúc | Khi những tác vụ/đầu ra cần thiết hoàn tất | Khi đạt điều kiện dừng, hoặc chạy liên tục có kiểm soát |
| Rủi ro nổi bật | Nhánh chậm, lỗi phụ thuộc, mất cân bằng tài nguyên | Deadlock, lặp vô hạn, state sai, buffer đầy, không hội tụ |

**Một pipeline chạy vô hạn vẫn có thể có đồ thị topology là DAG.** Ví dụ `Source → Map → Filter → Sink` nhận dữ liệu liên tục nhưng không có cạnh nào quay lại. Ngược lại, một thuật toán chỉ chạy 10 vòng vẫn có thể được mô tả bằng đồ thị phản hồi, hoặc unroll thành DAG gồm 10 bước. Do đó, *đồ thị có chu trình hay không* và *chương trình chạy bao lâu* là hai câu hỏi khác nhau.

## 7. Lập lịch khi đồ thị có chu trình

### 7.1. Tìm chu trình và thành phần liên thông mạnh

Thuật toán thứ tự topo giúp nhận diện rằng đồ thị **có** chu trình, nhưng không chỉ ra ngay toàn bộ vị trí chu trình. Muốn phân tích sâu, có thể dùng thuật toán phát hiện **strongly connected components (SCC)** như Tarjan hoặc Kosaraju.

Một SCC là nhóm nút mà mọi cặp nút có thể đi tới nhau theo hướng cạnh. SCC gồm nhiều nút luôn chứa chu trình; SCC một nút chỉ chứa chu trình khi có **self-loop**. Nếu **co mỗi SCC thành một nút**, ta được đồ thị ngưng tụ (*condensation graph*) luôn là DAG, hữu ích để sắp xếp các nhóm xử lý ở mức cao.

```mermaid
flowchart LR
    INGEST["Nhận dữ liệu"] --> A[A]
    A --> B[B]
    B --> C[C]
    C --> A
    C --> EXPORT["Xuất kết quả"]
```

Ở đây `A`, `B`, `C` thuộc cùng một SCC. Không thể lập lịch một lần qua `A-B-C` theo thứ tự topo nội bộ; cần hiểu chúng là một vùng xử lý lặp hoặc xác định vì sao phụ thuộc lại tạo vòng chờ.

### 7.2. Những chiến lược điều phối phản hồi

Có nhiều mô hình thực thi tùy tính chất bài toán:

- **Theo vòng/epoch:** xử lý các nút trong vòng `k`, chốt kết quả rồi mới cấp làm đầu vào của vòng `k+1`. Cách này dễ lý luận về tính nhất quán của từng vòng.
- **Theo token/sự kiện:** operator được kích hoạt khi nhận đủ token cần thiết. Một cạnh có token khởi tạo hoặc delay có thể cung cấp dữ liệu cho bước đầu. Phải xác định ngữ nghĩa ghép token.
- **Theo trạng thái và trigger:** một sự kiện ngoài hoặc lịch định kỳ kích hoạt phép cập nhật; nút lưu trạng thái cũ và phát trạng thái mới cho lần sau.
- **Theo điều kiện hội tụ:** lặp đến khi sai khác, tiêu chuẩn lỗi hoặc điều kiện nghiệp vụ đạt ngưỡng; kèm giới hạn số vòng/thời gian.

Trong **Synchronous Dataflow (SDF)**, các operator có thể tiêu thụ và sinh một số token cố định mỗi lần kích hoạt. Việc phân tích tốc độ token, trạng thái khởi tạo và dung lượng bộ đệm giúp tìm lịch thực thi lặp với bộ nhớ hữu hạn. Nhưng không phải mọi framework dataflow đều dùng ngữ nghĩa SDF: một số cho phép lượng phát thay đổi, nhánh điều kiện, bất đồng bộ và dữ liệu đến không đồng đều.

### 7.3. Vì sao phản hồi cần một ranh giới thời gian?

Hai phương trình có thể mang ý nghĩa rất khác:

\[
y = f(y) \qquad \text{và} \qquad y_{k+1} = f(y_k)
\]

Phương trình thứ nhất là **điều kiện điểm cố định** cần được giải hoặc định nghĩa ngữ nghĩa bổ sung; không tự nói cách bắt đầu tính. Phương trình thứ hai là **quy tắc lặp**, có thể thực thi từ giá trị \(y_0\) và xác định được giá trị ở mỗi bước.

Với vòng phản hồi thực tế, cần trả lời: token đầu tiên đến từ đâu, khi nào kết quả được xem là thuộc vòng tiếp theo, và ai quyết định vòng nào có hiệu lực? Nếu các câu trả lời không rõ, một hệ thống có thể chạy mãi nhưng không tiến tới kết quả mong muốn.

## 8. Backpressure, bộ đệm và nguy cơ bế tắc

Xét mạng sau: `A` tạo phần tử cho `B`, `B` xử lý rồi phản hồi để `A` cập nhật trạng thái. Nếu `A` phát quá nhanh, cạnh sang `B` có thể tích lũy dữ liệu. Trong vòng kín, dữ liệu phản hồi cũng có thể ùn lại.

```mermaid
flowchart LR
    A["A: tạo/cập nhật"] -->|"Kênh có giới hạn"| Q1["Buffer A-B"]
    Q1 --> B["B: xử lý"]
    B -->|"Trả trạng thái"| Q2["Buffer B-A"]
    Q2 --> A
```

Nếu một nút vừa **chờ dữ liệu đầu vào** vừa **không thể phát đầu ra vì bộ đệm đầy**, nhiều nút có thể chờ lẫn nhau. Ngay cả khi vòng đã được khởi tạo đúng, một lịch thực thi hoặc chính sách khóa/đẩy dữ liệu không hợp lý vẫn có thể gây **deadlock**. Ngược lại, vòng có thể tiếp tục kích hoạt mà không tạo tiến triển hữu ích: **livelock**.

Biện pháp thiết kế thường gồm:

1. **Giới hạn tốc độ và số phần tử đang xử lý:** backpressure hoặc `request(n)` khi dùng Reactive Streams; giới hạn độ song song và dung lượng queue.
2. **Thiết kế bộ đệm và thứ tự đọc/ghi:** tránh giữ tài nguyên trong lúc chờ một cạnh khác; phân tích khả năng đầy hàng đợi trên toàn vòng.
3. **Cung cấp trạng thái ban đầu đúng ngữ nghĩa:** token khởi tạo hoặc delay giúp vòng bắt đầu, nhưng **không bảo đảm** vòng không bao giờ deadlock.
4. **Có cơ chế thoát hoặc phát hiện lỗi:** timeout, giới hạn vòng, kiểm tra độ tiến triển, retry có backoff và dead-letter queue khi thích hợp.
5. **Đo lường:** queue depth, số token đang bay, latency mỗi vòng, tỷ lệ thất bại, số vòng đến hội tụ và độ tuổi của trạng thái.

Trong **Reactive Streams**, subscriber báo khả năng nhận qua `Subscription.request(n)`. Giao thức đó điều tiết **các phần tử được yêu cầu** giữa publisher và subscriber tuân thủ hợp đồng; nó không tự biến một vòng phụ thuộc thành vòng phản hồi có trạng thái và cũng không tự giải quyết deadlock trong mọi topology. Khi dùng `java.util.concurrent.Flow` hoặc thư viện reactive để thiết kế feedback, cần đặc biệt cẩn thận với subscribe vòng tròn, gọi đệ quy đồng bộ và vòng phát sự kiện không có giới hạn.

## 9. Phản hồi trong mạng phân tán và ứng dụng thực tế

### 9.1. Ví dụ: cập nhật mô hình chấm điểm liên tục

Một hệ thống có thể nhận sự kiện, tính thống kê và dùng kết quả hiện tại để cập nhật tham số cho những sự kiện sau:

```mermaid
flowchart LR
    EVENTS["Sự kiện mới"] --> FEATURES["Trích xuất đặc trưng"]
    PARAMS["Trạng thái mô hình phiên bản k"] --> SCORE["Chấm điểm"]
    FEATURES --> SCORE
    SCORE --> OBSERVE["Thu thập phản hồi"]
    OBSERVE --> TRAIN["Cập nhật tham số"]
    TRAIN --> DELAY["Lưu phiên bản k+1"]
    DELAY -.->|"Kích hoạt ở vòng sau"| PARAMS
    SCORE --> OUTPUT["Kết quả chấm điểm"]
```

Ở đây, mô hình phiên bản `k` phải được xác định rõ cho mỗi sự kiện. Khi phiên bản `k+1` đã sẵn sàng, hệ thống quyết định từ sự kiện nào dùng phiên bản mới. Nếu thiếu ranh giới phiên bản, hai phép xử lý cùng một sự kiện có thể đọc hai bộ tham số khác nhau và khó tái hiện kết quả.

### 9.2. Các vấn đề chỉ xuất hiện khi triển khai thật

- **Khởi tạo và checkpoint:** một operator phản hồi cần khôi phục trạng thái ban đầu hoặc trạng thái đã xác nhận sau khi khởi động lại.
- **Phân vùng khóa:** dữ liệu cùng `orderId` hoặc khóa nghiệp vụ thường cần đến cùng nơi lưu trạng thái, hoặc phải có cách đồng bộ nhất quán.
- **Phát lại và trùng lặp:** khi retry hoặc replay, cùng một sự kiện có thể cập nhật trạng thái hai lần. Cần idempotency key, số thứ tự, deduplication hoặc cơ chế giao dịch theo yêu cầu.
- **Thông điệp trễ và sai phiên bản:** đánh dấu `epoch`/`iteration`/`version` giúp tránh lấy kết quả từ vòng cũ làm đầu vào vòng mới.
- **Tính nhất quán giữa trạng thái và sink:** checkpoint trạng thái không mặc nhiên làm cho tác dụng phụ ở dịch vụ bên ngoài được thực hiện đúng một lần.
- **Điều kiện dừng phân tán:** một máy không còn tác vụ không có nghĩa cả hệ thống đã dừng; có thể vẫn còn thông điệp đang truyền hoặc nhiệm vụ đang chờ. Cần một giao thức/xác nhận hoàn tất phù hợp.

Một phản hồi trong workflow nghiệp vụ đôi khi là **retry**, ví dụ dịch vụ lỗi thì thử lại. Retry cũng là một dạng quay lại bước trước nhưng cần chính sách riêng: giới hạn số lần, exponential backoff, jitter, xử lý lỗi không thể phục hồi và bảo vệ hệ thống đích. Đừng dùng một cạnh hồi tiếp vô hạn thay cho chính sách retry có chủ đích.

## 10. Hướng dẫn chọn cấu trúc và kiểm tra tính đúng đắn

Trước khi đưa một đồ thị dataflow vào vận hành, có thể đi theo trình tự sau:

| Câu hỏi | Nếu câu trả lời là... | Hướng thiết kế |
| --- | --- | --- |
| Mọi tác vụ chỉ cần chạy một lần? | Có | Bắt đầu với DAG phụ thuộc rõ ràng |
| Một kết quả cần được dùng cho bước xử lý sau? | Có | Dùng cạnh phản hồi có trạng thái/delay hoặc lặp hữu hạn |
| Có thể biết số vòng trước khi chạy? | Có | Có thể unroll thành DAG hoặc dùng vòng lặp rõ ràng |
| Chưa biết số vòng, chỉ biết điều kiện hội tụ? | Có | Bổ sung seed, điều kiện dừng, timeout và `maxIterations` |
| Operator có thể chạy từ dữ liệu đến không đồng bộ? | Có | Định nghĩa rule ghép phần tử, queue, demand và thứ tự |
| Có dữ liệu phân tán, trễ hoặc chạy lại? | Có | Dùng khóa, phiên bản, checkpoint và chính sách trùng lặp |

**Một checklist tối thiểu cho phản hồi:** (1) có dữ liệu khởi tạo; (2) xác định trạng thái nào thuộc vòng nào; (3) mỗi nút có điều kiện kích hoạt rõ; (4) có giới hạn tài nguyên và cơ chế backpressure; (5) có điều kiện dừng hoặc chính sách vận hành liên tục; (6) xử lý lỗi, replay và khôi phục; (7) có metric để chứng minh hệ thống đang tiến triển.

## 11. Bài tập áp dụng

### Bài 1: nhận diện DAG

Cho các cạnh: `A → C`, `B → C`, `C → D`, `B → E`.

1. Đồ thị có phải DAG không? Hãy nêu một thứ tự topo hợp lệ.
2. Những nút nào có thể bắt đầu trước khi bất kỳ tác vụ nào hoàn thành?
3. Nếu thêm cạnh `D → A`, điều gì xảy ra với khả năng sắp xếp topo?

### Bài 2: thiết kế phản hồi

Hệ thống cập nhật giá trị trung bình trượt theo công thức giả định:

\[
s_{k+1} = 0.8s_k + 0.2m_k
\]

Với \(s_0=50\), hai mẫu liên tiếp \(m_0=70\), \(m_1=30\):

1. Tính \(s_1\) và \(s_2\).
2. Chỉ ra phần nào của công thức là phản hồi, phần nào là dữ liệu mới.
3. Nếu không biết `s0`, nút cập nhật có thể cho kết quả `s1` một cách xác định không?
4. Nếu các mẫu đến sai thứ tự, có cần đánh số thứ tự/thời gian cho việc cập nhật không?

### Bài 3: phân tích vận hành

Một nhánh trong vòng phản hồi nhận trung bình 500 sự kiện/giây nhưng chỉ xử lý 350 sự kiện/giây. Nếu nguồn không bị điều tiết, không có mất dữ liệu và tốc độ giữ nguyên trong 20 giây, tồn đọng tăng thêm khoảng bao nhiêu thông điệp? Nêu ít nhất hai cách xử lý thay vì để buffer tăng vô hạn.

### Đáp án gợi ý

- **Bài 1:** Là DAG; ví dụ `A, B, C, D, E` là thứ tự topo hợp lệ. `A` và `B` sẵn sàng ban đầu. Thêm `D → A` tạo vòng `A → C → D → A`, nên không còn thứ tự topo cho toàn đồ thị.
- **Bài 2:** \(s_1=0.8(50)+0.2(70)=54\); \(s_2=0.8(54)+0.2(30)=49.2\). Biến `s` là trạng thái phản hồi, `m` là đầu vào mới. Thiếu `s0` thì chưa xác định được `s1`; thứ tự mẫu là quan trọng vì công thức cập nhật phụ thuộc quá khứ.
- **Bài 3:** Tăng khoảng \((500-350)\times20=3.000\) thông điệp. Có thể hạn chế nguồn bằng backpressure, tăng năng lực xử lý, hoặc dùng một chính sách đệm lưu bền/giảm tải rõ ràng.

## Tổng kết

**DAG** thể hiện quan hệ phụ thuộc không có vòng quay lại, nên có thể lập lịch theo thứ tự topo và khai thác tính song song giữa các nhánh độc lập. **Đồ thị có phản hồi** mô tả việc đầu ra của một bước trở thành trạng thái hoặc đầu vào cho bước sau; để hoạt động đúng, nó cần ngữ nghĩa thời gian, trạng thái khởi tạo, quy tắc kích hoạt và chính sách dừng/tiến triển. Khi đi từ ví dụ nhỏ sang dataflow phân tán, những yêu cầu về buffer, backpressure, checkpoint, phiên bản, xử lý lỗi và đảm bảo trạng thái quyết định liệu vòng phản hồi có thực sự ổn định hay không.
