# Biểu diễn phép tính bằng đồ thị có hướng

## 1. Vì sao biểu diễn phép tính thành đồ thị?

Trong **dataflow programming**, chương trình được mô tả như một tập các phép biến đổi dữ liệu và các quan hệ phụ thuộc giữa chúng. Thay vì lấy thứ tự câu lệnh làm điểm xuất phát, ta hỏi: **phép tính nào cần kết quả của phép tính nào?** Đồ thị có hướng là cách trả lời trực quan và có thể thực thi cho câu hỏi này.

Ví dụ, cần tính biểu thức:

\[
z = (x+y)\times(x-y)
\]

Ta có thể viết tuần tự `a = x + y; b = x - y; z = a * b`. Nhưng `a` và `b` không phụ thuộc nhau: cả hai chỉ cần `x` và `y`. Đồ thị thể hiện điều đó, từ đó bộ thực thi có thể chạy hai phép tính độc lập song song rồi ghép kết quả.

Trong phạm vi **DATAFLOW_PROGRAMMING**, mô hình đồ thị này là nền tảng để thiết kế pipeline, lập lịch theo quan hệ phụ thuộc, phối hợp tác vụ bất đồng bộ, xử lý luồng có backpressure và phân phối công việc sang nhiều tiến trình hoặc máy. Bài này tập trung vào **cách biểu diễn chính xác một phép tính bằng đồ thị có hướng** và cách đọc ý nghĩa thực thi của đồ thị đó.

Sau bài học, bạn có thể:

- Xác định đỉnh, cạnh, chiều phụ thuộc, cổng vào/ra và kết quả trung gian của một phép tính.
- Chuyển biểu thức hoặc chuỗi xử lý thành **đồ thị không chu trình có hướng (DAG)**, nhận ra nhánh độc lập và điểm đồng bộ.
- Giải thích khi nào một đỉnh được phép chạy và vì sao thứ tự thực thi có thể thay đổi mà kết quả vẫn đúng.
- Nhận biết những trường hợp phải bổ sung trạng thái, hàng đợi, điều kiện chọn nhánh hoặc cơ chế kiểm soát dòng dữ liệu.

## 2. Mô hình cơ bản: đỉnh, cạnh và hướng truyền dữ liệu

Một đồ thị có hướng được ký hiệu là \(G=(V,E)\), trong đó:

- \(V\) là tập **đỉnh (vertices/nodes)**: thường biểu diễn một phép toán, một tác vụ hoặc một nguồn/đích dữ liệu.
- \(E\subseteq V\times V\) là tập **cạnh có hướng (directed edges)**: cạnh \(u\to v\) cho biết dữ liệu hoặc tín hiệu phụ thuộc được tạo tại \(u\) và được \(v\) sử dụng.

Với đồ thị tính toán, mỗi đỉnh xử lý \(v\) có thể gắn một hàm \(f_v\). Nếu các đầu vào của \(v\) là \(d_1, d_2,\ldots,d_k\), đầu ra được tính bởi \(f_v(d_1,d_2,\ldots,d_k)\). Đỉnh chỉ sẵn sàng khi **các đầu vào bắt buộc của lần thực thi đó** đã có và các điều kiện kích hoạt được đáp ứng.

| Thành phần | Ý nghĩa | Ví dụ |
|---|---|---|
| Đỉnh nguồn | Cung cấp dữ liệu ban đầu | `x`, `y`, sự kiện đến từ API |
| Đỉnh xử lý | Thực hiện biến đổi dữ liệu | `add`, `subtract`, `multiply` |
| Cạnh có hướng | Mang giá trị/quan hệ phụ thuộc từ nơi sinh đến nơi dùng | `add → multiply` |
| Cổng vào (*input port*) | Vị trí nhận đối số của đỉnh | `multiply.left`, `multiply.right` |
| Cổng ra (*output port*) | Vị trí xuất kết quả, có thể có nhiều cổng | `parse.value`, `parse.error` |
| Đỉnh đích | Công bố hoặc lưu kết quả | `result`, file đầu ra, sink |

**Chiều mũi tên là chiều phụ thuộc dữ liệu**, không phải thứ tự ngẫu nhiên của các câu lệnh trong mã nguồn. Nếu `A → B`, `B` không thể dùng kết quả từ `A` trước khi `A` tạo ra kết quả đó. Nếu không tồn tại đường đi phụ thuộc nào giữa `A` và `B`, đồ thị không bắt buộc một thứ tự thực thi duy nhất giữa hai đỉnh.

Trong biểu diễn chi tiết, nên gắn cạnh với **cổng nguồn và cổng đích**, ví dụ `(sum.out → product.left)` và `(difference.out → product.right)`, để không nhầm vị trí đối số của phép toán không giao hoán như trừ hoặc chia. Một cạnh có thể mang giá trị có kiểu, một bản ghi, một `Future` sẽ hoàn tất, hoặc các phần tử liên tiếp trong một luồng; cách tiêu thụ dữ liệu phụ thuộc mô hình chạy cụ thể.

## 3. Dựng đồ thị cho một biểu thức cụ thể

Xét lại \(z=(x+y)\times(x-y)\) với \(x=8\), \(y=3\).

```mermaid
flowchart LR
    X["x = 8"] --> S["Cộng (+)"]
    Y["y = 3"] --> S
    X --> D["Trừ (-)"]
    Y --> D
    S --> M["Nhân (×)"]
    D --> M
    M --> Z["z = 55"]
```

Đồ thị này có hai nhánh độc lập: nhánh cộng tạo `11`, nhánh trừ tạo `5`. Đỉnh nhân chờ **đủ cả hai** đầu vào rồi tạo `55`. Đỉnh nguồn `x` và `y` có *fan-out*: cùng giá trị có thể được gửi tới nhiều đỉnh nhận mà không cần tính lại giá trị nguồn.

| Đỉnh | Đầu vào bắt buộc | Phép tính/đầu ra | Phụ thuộc trực tiếp |
|---|---|---|---|
| `x`, `y` | Không có (đã cung cấp) | `8`, `3` | Không có |
| `sum` | `x`, `y` | `8 + 3 = 11` | `x`, `y` |
| `diff` | `x`, `y` | `8 - 3 = 5` | `x`, `y` |
| `product` | `sum`, `diff` | `11 × 5 = 55` | `sum`, `diff` |
| `result` | `product` | Công bố `55` | `product` |

Quá trình chuyển một biểu thức sang đồ thị có thể thực hiện theo các bước:

1. Xác định các **đầu vào gốc** và kết quả cần tạo ra.
2. Tách biểu thức thành các **phép toán nguyên tử**: mỗi phép toán là một đỉnh xử lý.
3. Với mỗi đối số của phép toán, nối cạnh từ **đỉnh tạo ra đối số** tới đúng cổng vào.
4. Dùng lại một đỉnh khi nhiều phép toán cùng tiêu thụ **một kết quả trung gian**; tránh nhân bản tác vụ có tác dụng phụ chỉ để chia nhánh.
5. Đánh dấu các đầu ra cuối và kiểm tra có đỉnh nào tham chiếu dữ liệu chưa được tạo hay không.

Điều cần nhớ: đồ thị cho biết **điều kiện được phép thực thi**, còn thuật toán lập lịch quyết định **thời điểm và tài nguyên thực sự dùng**. Hai phép tính không phụ thuộc nhau *có thể* chạy song song, nhưng không nhất thiết được chạy song song nếu chỉ có một luồng thực thi hoặc chi phí điều phối lớn hơn lợi ích.

## 4. Các cấu trúc phụ thuộc thường gặp

### 4.1. Pipeline (chuỗi tuyến tính)

```mermaid
flowchart LR
    A["Đọc dữ liệu"] --> B["Chuẩn hóa"] --> C["Kiểm tra"] --> D["Ghi kết quả"]
```

Mỗi bước dùng đầu ra bước trước. Với **một bản ghi**, các bước có quan hệ trước–sau. Với **nhiều bản ghi**, các công đoạn có thể xử lý đồng thời các bản ghi khác nhau khi pipeline hỗ trợ streaming và có bộ đệm phù hợp.

### 4.2. Fork (tách nhánh) và join (hợp nhánh)

```mermaid
flowchart LR
    A["Đơn hàng"] --> B["Tính phí vận chuyển"]
    A --> C["Tính thuế"]
    B --> D["Tổng tiền"]
    C --> D
```

Đỉnh `Đơn hàng` chia dữ liệu đến hai nhánh (*fork*). Đỉnh `Tổng tiền` cần kết quả từ **cả hai** nhánh (*join*). Khi triển khai, phải xác định các nhánh ghép theo **cùng một đơn hàng**, chẳng hạn khóa `orderId`; nếu ghép sai khóa, phép tính có thể hoàn tất nhưng kết quả không đúng.

### 4.3. Đầu vào tùy chọn, điều kiện và hợp nhất lựa chọn

Không phải mọi đỉnh có nhiều cạnh đi vào đều chờ tất cả các cạnh. Ví dụ đỉnh *merge* có thể lấy phần tử đến từ **một trong nhiều nguồn**, còn đỉnh *join* đòi hỏi đủ một bộ đầu vào tương ứng. Với `if/else`, chỉ nhánh được chọn cần sinh kết quả; không được áp dụng máy móc quy tắc “đợi mọi nhánh”.

Vì vậy, để biểu diễn đúng một hệ thống thực tế, ngoài cạnh có hướng cần mô tả **chính sách kích hoạt** (*firing rule*) của từng đỉnh: đợi tất cả, đợi một nguồn, chờ điều kiện, gom theo cửa sổ thời gian hay ghép theo khóa.

### 4.4. Cạnh dữ liệu và phụ thuộc điều khiển

Hai phép toán có thể không trao đổi giá trị nhưng vẫn phải theo một thứ tự, ví dụ `ghi file A` phải hoàn tất trước `xóa file A`. Khi đó có thể dùng **cạnh phụ thuộc điều khiển** riêng biệt. Nếu gộp tất cả cạnh thành “dữ liệu đầu vào”, cần chú giải rõ loại cạnh; nếu không, người đọc dễ hiểu sai giá trị nào thực sự đi qua cạnh.

## 5. DAG và thứ tự tô pô

**DAG (Directed Acyclic Graph)** là đồ thị có hướng **không chứa chu trình**. Với phép tính hữu hạn không có phản hồi, DAG rất thuận tiện vì luôn tồn tại ít nhất một **thứ tự tô pô** (*topological order*): mọi đỉnh xuất hiện **sau tất cả đỉnh mà nó phụ thuộc**.

Với ví dụ ở mục 3, hai thứ tự đều hợp lệ:

```text
x, y, sum, diff, product, result
x, y, diff, sum, product, result
```

`sum` và `diff` đổi vị trí mà không vi phạm quan hệ phụ thuộc. Trái lại, `product` không thể xuất hiện trước `sum` hoặc `diff` trong thứ tự tô pô hợp lệ.

Một cách tìm thứ tự tô pô là **thuật toán Kahn**:

```text
indegree[v] = số cạnh đi vào v
ready = tất cả đỉnh có indegree bằng 0
order = []

while ready không rỗng:
    v = lấy một đỉnh từ ready
    thêm v vào order
    for mỗi cạnh v → w:
        indegree[w] -= 1
        if indegree[w] == 0:
            thêm w vào ready

if số đỉnh trong order < số đỉnh trong V:
    báo lỗi: đồ thị còn chu trình
else:
    trả về order
```

Thuật toán chạy trong thời gian \(O(|V|+|E|)\) nếu dùng danh sách kề và hàng đợi. Nó xác nhận **thứ tự phụ thuộc tĩnh**; trong runtime dữ liệu bất đồng bộ, đỉnh còn phải kiểm tra giá trị tương ứng đã thực sự sẵn sàng, tác vụ trước có thất bại hay không và điều kiện kích hoạt có thỏa mãn hay không.

Một biểu diễn bằng **danh sách kề** cho ví dụ tính toán là:

```text
x       -> [sum, diff]
y       -> [sum, diff]
sum     -> [product]
diff    -> [product]
product -> [result]
result  -> []
```

Trong bộ thực thi thực tế, danh sách kề thường đi kèm metadata của cổng, kiểu dữ liệu, danh tính tác vụ, chính sách lỗi và tài nguyên. Đối với các cạnh song song giữa cùng hai đỉnh nhưng nối hai cổng khác nhau, cần giữ riêng từng cạnh và không dùng tập đỉnh kề để làm mất thông tin cổng.

## 6. Lập lịch dựa trên dữ liệu sẵn sàng

Thay vì cố định “đỉnh thứ hai chạy sau đỉnh thứ nhất”, bộ lập lịch có thể duy trì tập đỉnh **ready**. Với DAG thực thi một lần, ý tưởng là:

```text
Khi nguồn đầu vào sẵn sàng, lưu giá trị ở cổng tương ứng.
Mỗi khi một đỉnh tạo kết quả:
    chuyển kết quả tới các cổng đích của cạnh đi ra.
    với mỗi đỉnh nhận:
        nếu mọi cổng bắt buộc đã có dữ liệu và chưa được chạy:
            đưa đỉnh đó vào hàng đợi ready.
Worker lấy một đỉnh ready, chạy phép toán và phát đầu ra.
```

**Bất biến cần bảo toàn** là không có đỉnh nào tiêu thụ dữ liệu chưa được sản xuất cho lần tính hiện tại. Đồ thị mô tả *khả năng song song*; số worker, chính sách ưu tiên, áp lực bộ nhớ và giới hạn tài nguyên quyết định mức song song thực tế.

Ví dụ, giả sử khi `x` và `y` đã sẵn sàng:

| Tác vụ | Thời gian xử lý giả định |
|---|---:|
| `sum` | 2 ms |
| `diff` | 3 ms |
| `product` | 4 ms |

Nếu chạy tuần tự ba phép toán: \(2+3+4=9\) ms. Nếu `sum` và `diff` chạy đồng thời trên hai worker, độ dài **đường găng** (*critical path*) là \(\max(2,3)+4=7\) ms, chưa tính chi phí khởi tạo, giao tiếp và lập lịch. Con số này là một ví dụ minh họa; với phép cộng/trừ rất nhỏ, tạo task và đồng bộ thường **tốn hơn** bản thân phép toán.

Về tổng quát, với mỗi đỉnh \(v\) có thời gian xử lý \(t(v)\), thời điểm hoàn tất sớm nhất của DAG trong điều kiện đủ tài nguyên là:

\[
T(v)=t(v)+\max_{u\in pred(v)} T(u)
\]

với giá trị lớn nhất bằng \(0\) nếu \(v\) không có tiền nhiệm. Thời gian sớm nhất để hoàn tất toàn bộ đồ thị là \(\max_{v\in outputs}T(v)\). Đây là **cận dưới** khi có đủ tài nguyên và bỏ qua overhead; nó không bảo đảm runtime thực tế đạt đúng thời gian đó.

## 7. Hiện thực DAG bằng `CompletableFuture` trong Java

`CompletableFuture` cho phép mô tả các phép tính bất đồng bộ như các đỉnh và kết hợp chúng qua các phụ thuộc. Ví dụ dưới đây tương ứng trực tiếp với đồ thị \((x+y)\times(x-y)\), dùng Java 17 trở lên và chỉ cần thư viện chuẩn:

```java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

public class DataflowGraphDemo {
    public static int calculate(int x, int y) {
        ExecutorService executor = Executors.newFixedThreadPool(2);
        try {
            // Hai đỉnh độc lập: cùng đọc x, y, không chờ nhau.
            CompletableFuture<Integer> sum =
                    CompletableFuture.supplyAsync(() -> x + y, executor);

            CompletableFuture<Integer> diff =
                    CompletableFuture.supplyAsync(() -> x - y, executor);

            // Đỉnh join: chỉ chạy khi cả sum và diff hoàn tất thành công.
            CompletableFuture<Integer> product =
                    sum.thenCombine(diff, (a, b) -> a * b);

            // Chờ ở ranh giới chương trình, không chặn worker khi ghép nhánh.
            return product.join();
        } finally {
            executor.shutdown();
        }
    }

    public static void main(String[] args) {
        System.out.println(calculate(8, 3)); // 55
    }
}
```

Lưu thành `DataflowGraphDemo.java`, rồi biên dịch/chạy bằng:

```bash
javac DataflowGraphDemo.java
java DataflowGraphDemo
```

Ý nghĩa của từng thành phần:

| Thành phần Java | Đỉnh hoặc cạnh trong đồ thị |
|---|---|
| `supplyAsync` | Tạo tác vụ nguồn/biến đổi chạy bất đồng bộ trên executor |
| `CompletableFuture<Integer>` | Tay nắm giữ kết quả sẽ sẵn sàng trong tương lai |
| `sum.thenCombine(diff, fn)` | Đỉnh hợp hai nhánh, cần cả hai kết quả |
| `join()` | Chờ và nhận kết quả cuối tại ranh giới đồng bộ |
| `ExecutorService` | Tài nguyên thực thi, không phải bản thân đồ thị phụ thuộc |

Lưu ý: khi không truyền executor cho `thenCombine`, hàm kết hợp có thể chạy trên luồng hoàn tất một trong hai future hoặc luồng gọi phương thức tùy tình huống; **đừng giả định** nó luôn được chạy trên một worker riêng. Nếu cần đưa công việc kết hợp tốn CPU lên executor cụ thể, dùng `thenCombineAsync(other, fn, executor)`.

Các toán tử `CompletableFuture` phản ánh các kiểu phụ thuộc khác nhau:

- `thenApply`: biến đổi **một** kết quả (`A → B`).
- `thenCompose`: tạo tác vụ bất đồng bộ tiếp theo dựa trên kết quả trước rồi nối chuỗi future (`A → async B`), tránh `CompletableFuture<CompletableFuture<T>>`.
- `thenCombine`: hợp kết quả từ **hai nhánh độc lập** (`A, B → C`).
- `allOf`: chờ nhiều future cùng kết thúc; cần lấy kết quả từ từng future tương ứng nếu muốn sử dụng giá trị của chúng.
- `exceptionally`, `handle`, `whenComplete`: định nghĩa đường xử lý lỗi hoặc hành vi khi hoàn tất; các toán tử này có ngữ nghĩa khác nhau về việc thay thế kết quả và lan truyền lỗi.

Nếu một đỉnh thất bại, future phụ thuộc thông thường hoàn tất lỗi và phép kết hợp bình thường không chạy. `join()` có thể ném `CompletionException` chứa nguyên nhân. Trong bài toán thực tế cần quyết định lỗi nào khiến toàn bộ DAG thất bại, lỗi nào được chuyển thành giá trị thay thế, cùng với timeout, hủy tác vụ và cơ chế đóng tài nguyên. Các cạnh trong đồ thị phải thể hiện cả hợp đồng dữ liệu và **ngữ nghĩa lỗi**, chứ không chỉ vẽ đường nối.

## 8. Từ đồ thị một lần sang luồng dữ liệu liên tục

Đồ thị ở các mục trước giải quyết **một bộ đầu vào**. Khi nguồn phát liên tiếp các sự kiện, cùng cấu trúc đồ thị có thể được dùng để xử lý nhiều **token/bản ghi**:

```mermaid
flowchart LR
    S["Nguồn sự kiện"] --> P["Parse"]
    P --> F["Filter"]
    F --> G["Group / Aggregate"]
    G --> O["Sink"]
```

Khi đó, một cạnh có thể là **kênh truyền** mang nhiều phần tử theo thời gian thay vì chỉ mang một giá trị duy nhất. Bài toán không dừng ở “đầu vào đã đến chưa”, mà còn bao gồm:

- **Ghép đúng bản ghi:** hai nhánh phải thống nhất khóa/cửa sổ/sự kiện nào được ghép; không tùy tiện ghép phần tử thứ *n* của nhánh A với phần tử thứ *n* của nhánh B nếu chúng có thể lọc, trễ hoặc mất dữ liệu khác nhau.
- **Thứ tự:** song song hóa có thể làm kết quả hoàn tất lệch thứ tự đầu vào; nếu cần bảo toàn thứ tự, phải định nghĩa cơ chế sắp xếp hoặc xử lý tuần tự theo khóa.
- **Backpressure:** nếu đỉnh hạ nguồn chậm, hàng đợi cạnh có thể phình to. Cần dùng hàng đợi có giới hạn, giới hạn số tác vụ đang chạy, tín hiệu nhu cầu (*demand*) hoặc chính sách xử lý tràn phù hợp.
- **Lỗi và retry:** thực thi lại một đỉnh có tác dụng phụ có thể tạo bản ghi trùng nếu không có idempotency hoặc cơ chế đảm bảo xử lý phù hợp.

Ví dụ, **Reactive Streams** dùng mô hình `Publisher → Subscriber`: bên nhận yêu cầu số lượng phần tử qua `request(n)` để điều tiết tốc độ phát. Trong Java, `java.util.concurrent.Flow` cung cấp các giao diện `Publisher`, `Subscriber`, `Subscription`, `Processor`. Chúng giúp triển khai các cạnh dạng luồng có cơ chế demand; bản thân một sơ đồ DAG không tự động tạo ra backpressure.

Do đó cần phân biệt **đồ thị logic** (ai phụ thuộc ai) với **kế hoạch thực thi vật lý** (có bao nhiêu worker, bộ đệm ở đâu, truyền dữ liệu theo giao thức nào, chạy trên máy nào). Hai bản triển khai có thể cùng đồ thị logic nhưng thông lượng, độ trễ và tài nguyên khác nhau.

## 9. Đồ thị có chu trình: phản hồi và trạng thái

Không phải đồ thị dataflow nào cũng là DAG. Các hệ thống cập nhật trạng thái, điều khiển phản hồi hoặc xử lý luồng thường cần mô tả một cạnh quay lại một đỉnh cũ. Ví dụ tổng cộng dồn:

\[
s_{t+1}=s_t+x_t,\qquad s_0=0
\]

```mermaid
flowchart LR
    X["x tại bước t"] --> A["Cộng"]
    D["Trạng thái s(t), ban đầu 0"] --> A
    A --> OUT["s(t+1)"]
    A -->|"lưu cho bước tiếp theo"| D
```

Nếu hiểu mọi cạnh ở trên đều là phụ thuộc **ngay trong cùng một bước tính**, chu trình `D → A → D` sẽ khiến hai đỉnh chờ lẫn nhau. Để chạy được, `D` phải là một **phần tử lưu trạng thái/độ trễ**: tại bước `t`, nó xuất `s_t` đã có từ bước trước (hoặc giá trị khởi tạo `0`), sau đó nhận `s_{t+1}` để dùng ở bước `t+1`. Như vậy phụ thuộc trong **mỗi bước thời gian** vẫn có thể được mở thành DAG.

Các vòng phản hồi phải được định nghĩa rõ **giá trị khởi tạo, thời điểm tiêu thụ/cập nhật trạng thái, điều kiện dừng và chiến lược tiến triển**. Một chu trình thiếu token khởi tạo hoặc không có nguồn phát dữ liệu có thể dẫn tới deadlock; chu trình phát vô hạn mà không có giới hạn tải có thể gây cạn tài nguyên. Thuật toán tô pô chỉ áp dụng trực tiếp cho DAG; gặp chu trình không mặc nhiên có nghĩa là chương trình sai, nhưng phải có mô hình trạng thái/độ trễ hoặc ngữ nghĩa lặp rõ ràng.

## 10. Thiết kế một đồ thị có thể chạy và dễ kiểm tra

Khi biến một phép tính hoặc pipeline thành đồ thị dùng trong hệ thống, nên kiểm tra các câu hỏi sau:

| Câu hỏi | Lỗi thường gặp nếu bỏ qua | Cách xử lý |
|---|---|---|
| Mỗi đỉnh nhận đúng dữ liệu và đúng cổng chưa? | Đảo đầu vào phép trừ/chia, sai kiểu dữ liệu | Định nghĩa cổng có tên và kiểu; kiểm tra cạnh khi dựng đồ thị |
| Mỗi đỉnh chạy khi nào? | `join` chờ nhầm nhánh, `merge` vô tình chờ mọi nhánh | Khai báo quy tắc kích hoạt và điều kiện hoàn tất |
| Có phụ thuộc vòng không? | Treo vì chờ lẫn nhau | Phát hiện chu trình; thêm trạng thái/độ trễ nếu phản hồi là chủ ý |
| Có nhánh độc lập thực sự không? | Race condition khi cùng sửa biến dùng chung | Ưu tiên dữ liệu bất biến, tránh tác dụng phụ hoặc đồng bộ rõ ràng |
| Có đỉnh nào lặp thao tác tốn kém không? | Tính lại cùng kết quả, gửi trùng yêu cầu mạng | Tái sử dụng kết quả trung gian khi hợp lệ; cân nhắc cache |
| Lưu lượng đầu vào lớn hơn đầu ra xử lý được thì sao? | Hàng đợi phình to, tăng độ trễ, hết bộ nhớ | Giới hạn in-flight/buffer, áp dụng backpressure |
| Đỉnh thất bại, bị hủy hoặc timeout thì sao? | Toàn đồ thị chờ vô hạn hoặc ghi trùng | Quy định chính sách lỗi, timeout, retry và idempotency |
| Đồ thị phân tán truyền dữ liệu như thế nào? | Chi phí mạng, mất thứ tự, dữ liệu lạc phiên | Gắn ID tương quan, mã hóa dữ liệu và xác định ranh giới node/máy |

Một cách thực dụng để kiểm chứng tính đúng là **truy vết một bộ dữ liệu nhỏ**: ghi giá trị trên từng cạnh, đối chiếu kết quả của mỗi đỉnh với phép tính gốc, rồi thử đổi thứ tự thực thi của các đỉnh độc lập. Sau đó thử các trường hợp **đầu vào lỗi, thiếu dữ liệu, dữ liệu đến lệch nhịp và số lượng bản ghi lớn**. Đối với các phép toán thuần, đổi thứ tự giữa các đỉnh độc lập không làm thay đổi kết quả; với tác dụng phụ hoặc trạng thái dùng chung, cần thêm ràng buộc tương ứng vào mô hình.

## 11. Bài tập tự thực hành

**Bài 1 — Tự vẽ DAG.** Với \(r=(a\times b)+(a\times c)\), hãy vẽ các đỉnh, cạnh, chỉ ra hai phép nhân có thể chạy song song và tìm một thứ tự tô pô hợp lệ. Hỏi thêm: nếu muốn giảm số phép nhân, có thể biến đổi thành \(a\times(b+c)\) không? Việc biến đổi có còn cho kết quả tương đương khi dùng số thực dấu phẩy động hoặc các phép tính có tác dụng phụ không?

**Bài 2 — Tìm đường găng.** Một DAG có `A → C`, `B → C`, `C → D`, thời gian các đỉnh lần lượt là `A=4 ms`, `B=7 ms`, `C=2 ms`, `D=3 ms`. Giả sử `A` và `B` cùng sẵn sàng, có đủ worker và bỏ qua chi phí điều phối. Hãy tính thời gian tuần tự và thời gian hoàn tất sớm nhất.

**Bài 3 — Phân biệt join và merge.** Một pipeline thu thập thanh toán từ hai cổng khác nhau. Tình huống nào cần đợi **hai xác nhận cho cùng một giao dịch** (*join*), tình huống nào nên xử lý **bất kỳ thanh toán nào đến trước** (*merge*)? Cần khóa tương quan gì để tránh ghép sai giao dịch?

**Gợi ý đáp án:**

- Bài 1: hai đỉnh `multiply(a,b)` và `multiply(a,c)` cùng phụ thuộc `a` và một đầu vào còn lại, sau đó đỉnh `add` chờ cả hai. Thứ tự: `a,b,c, multiply1, multiply2, add` (có thể đổi chỗ hai phép nhân). Biến đổi đại số hợp lệ trên số thực toán học, nhưng với số dấu phẩy động có thể khác do làm tròn/tràn; khi có tác dụng phụ thì không thể mặc nhiên biến đổi.
- Bài 2: tuần tự \(4+7+2+3=16\) ms. Đường găng đi qua `B → C → D`, nên hoàn tất sớm nhất \(7+2+3=12\) ms.
- Bài 3: hai xác nhận bắt buộc cho cùng giao dịch thì join theo `transactionId`; các sự kiện thanh toán độc lập từ hai nguồn thì merge, mỗi sự kiện vẫn mang ID để xử lý chống trùng và đối soát.

## 12. Kết luận

Một phép tính được biểu diễn bằng đồ thị có hướng khi **đỉnh thể hiện thao tác**, **cạnh thể hiện dữ liệu/phụ thuộc**, và **quy tắc kích hoạt cho biết khi nào thao tác đủ điều kiện chạy**. Với DAG, thứ tự tô pô và đường găng giúp giải thích tính đúng và khả năng song song. Khi chuyển sang hệ thống thực tế, cần mô tả thêm cổng, kiểu dữ liệu, chính sách lỗi, tương quan bản ghi, hàng đợi và trạng thái phản hồi. Chính những thông tin đó giúp chuyển sơ đồ trực quan thành một pipeline dataflow có thể thực thi và vận hành đáng tin cậy.
