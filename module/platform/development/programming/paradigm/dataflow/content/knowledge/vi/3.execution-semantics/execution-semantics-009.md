# Thứ tự trong một kênh và thứ tự giữa nhiều kênh

> **Ý chính:** Trong dataflow, một kênh có thể bảo toàn thứ tự các phần tử theo hợp đồng của nó, nhưng **nhiều kênh độc lập không tự tạo thành một thứ tự toàn cục**. Đồ thị phụ thuộc chỉ xác định những quan hệ **phải xảy ra trước**; các công việc không có quan hệ phụ thuộc có thể được thực thi hoặc quan sát theo nhiều thứ tự hợp lệ.

Bài học thuộc chương **Ngữ nghĩa thực thi** của mô hình **DATAFLOW_PROGRAMMING**. Hiểu đúng thứ tự là điều kiện để thiết kế pipeline, ghép luồng, lập lịch tác vụ, backpressure và xử lý phân tán bằng các công cụ như `CompletableFuture` hoặc Reactive Streams mà không vô tình làm sai dữ liệu.

## 1. Tình huống mở đầu: hai nguồn cùng đến một điểm hợp

Giả sử hệ thống nhận hai kênh sự kiện của một đơn hàng:

- Kênh **A – thanh toán**: `A1 = PaymentInitiated`, sau đó `A2 = PaymentConfirmed`.
- Kênh **B – kho**: `B1 = StockChecked`, sau đó `B2 = StockReserved`.

Bên trong mỗi kênh, ta mong các sự kiện của một đơn hàng giữ thứ tự vốn có. Nhưng thanh toán và kho có thể chạy đồng thời:

~~~mermaid
flowchart LR
    A1["A1: Bắt đầu thanh toán"] --> A2["A2: Xác nhận thanh toán"]
    B1["B1: Kiểm tra tồn kho"] --> B2["B2: Giữ hàng"]
    A2 --> J["Join: đơn đủ điều kiện?"]
    B2 --> J
    J --> O["OrderReady"]
~~~

Nếu A và B không có cạnh phụ thuộc chéo trước điểm hợp, runtime có thể quan sát:

~~~text
Lần 1: A1 → A2 → B1 → B2
Lần 2: B1 → A1 → B2 → A2
Lần 3: A1 → B1 → A2 → B2
~~~

Ba trình tự trên đều có thể phù hợp với ràng buộc **A1 trước A2** và **B1 trước B2**. Không thể suy ra rằng A2 luôn trước B2 hoặc ngược lại chỉ từ vị trí các nhánh trên hình.

### Kết quả cần đạt

Sau bài học, bạn có thể:

1. Phân biệt **thứ tự phát**, **thứ tự nhận**, **thứ tự bắt đầu xử lý**, **thứ tự hoàn thành** và **thứ tự quan sát đầu ra**.
2. Nêu được khi nào một kênh có thể bảo toàn FIFO và vì sao xử lý bất đồng bộ có thể đổi thứ tự kết quả.
3. Đọc đồ thị dataflow như một tập quan hệ **thứ tự bộ phận (partial order)**.
4. Chọn `merge`, `concat`, `zip`, `join` hoặc barrier phù hợp với yêu cầu về thứ tự.
5. Thiết kế cách giữ thứ tự có ý nghĩa nghiệp vụ trong hệ thống streaming hoặc phân tán.

## 2. Kênh (channel) có nghĩa gì trong dataflow?

**Kênh** là kết nối logic đưa dữ liệu từ một đầu ra của nút nguồn đến đầu vào của nút tiêu thụ. Tùy mô hình, kênh có thể được hiện thực bằng queue, stream, mailbox, network connection hoặc phần tử dữ liệu được truyền trực tiếp.

Ví dụ pipeline:

~~~mermaid
flowchart LR
    S["Đọc đơn hàng"] -->|"Kênh C1: Order"| V["Kiểm tra"]
    V -->|"Kênh C2: ValidOrder"| P["Tính giá"]
    P -->|"Kênh C3: Quote"| O["Xuất kết quả"]
~~~

Mỗi cạnh có thể truyền một phần tử, một luồng nhiều phần tử hoặc một tín hiệu hoàn tất. **Không có quy tắc chung buộc mọi hệ thống dataflow đều bảo đảm FIFO.** Cần đọc hợp đồng của kênh, toán tử và môi trường thực thi.

Một phần tử đi qua hệ thống thường trải qua những thời điểm khác nhau:

| Thuật ngữ | Câu hỏi | Có tự trùng với thời điểm khác không? |
| --- | --- | --- |
| **Phát (emit/publish)** | Nguồn đưa phần tử vào kênh lúc nào? | Không |
| **Nhận (receive/deliver)** | Phần tử được chuyển đến consumer lúc nào? | Không |
| **Bắt đầu xử lý** | Tác vụ xử lý phần tử được lập lịch chạy lúc nào? | Không |
| **Hoàn thành xử lý** | Tác vụ tạo xong kết quả lúc nào? | Không |
| **Quan sát đầu ra** | Downstream thấy kết quả lúc nào? | Không |

Điều này giải thích một lỗi suy luận phổ biến: **“A được nhận trước B nên A chắc chắn hoàn thành trước B.”** Kết luận đó chỉ đúng nếu pipeline có thêm ràng buộc xử lý và công bố đầu ra theo đúng thứ tự.

## 3. Thứ tự trong một kênh: FIFO và các điều kiện

### 3.1. FIFO là cam kết về thứ tự nào?

**FIFO** (*First In, First Out*) nghĩa là phần tử được nhận vào trước sẽ được đưa ra trước **theo điểm quan sát và hợp đồng cụ thể**.

Nếu cùng một producer lần lượt ghi `x1`, `x2`, `x3` vào một kênh FIFO, consumer đọc tuần tự từ kênh đó sẽ quan sát:

~~~text
Producer: x1 → x2 → x3
                 │
                 ▼
FIFO channel: [x1, x2, x3]
                 │
                 ▼
Consumer: x1 → x2 → x3
~~~

Tuy nhiên, cần nói rõ “đầu vào” là thời điểm **kênh chấp nhận** phần tử, không nhất thiết là thời điểm một producer bắt đầu gọi API gửi. Với nhiều producer gửi đồng thời, kênh phải chọn hoặc ghi nhận thứ tự chấp nhận nào đó; không nhất thiết tồn tại một thứ tự “tự nhiên” duy nhất từ góc nhìn các producer.

**Các điều kiện thường phải kiểm tra:**

- **Kênh có quy định FIFO không?** Một queue FIFO khác với luồng network độc lập hoặc hệ thống cho phép nhận lại/retry.
- **Thứ tự áp dụng ở phạm vi nào?** Một subscription, một partition, một khóa nghiệp vụ hay toàn bộ topic?
- **Có bao nhiêu producer?** Ghi đồng thời có thể tạo thứ tự được chấp nhận khác với thứ tự khởi tạo lời gọi.
- **Có bao nhiêu consumer?** Nhiều worker có thể nhận theo FIFO nhưng xử lý hoàn tất không theo FIFO.
- **Có toán tử bất đồng bộ hoặc retry không?** Những thao tác này có thể thay đổi thứ tự đầu ra.

**Cần nhớ:** FIFO của kênh là thuộc tính của **việc cấp phát/đưa dữ liệu**, không tự động là thuộc tính của thời gian hoàn thành toàn bộ pipeline.

### 3.2. Nhận đúng thứ tự nhưng hoàn thành khác thứ tự

Một consumer nhận `x1` trước `x2` rồi gửi cả hai vào hai tác vụ song song:

| Phần tử | Thời điểm nhận | Thời gian xử lý | Thời điểm hoàn tất |
| --- | ---: | ---: | ---: |
| `x1` | 0 ms | 100 ms | 100 ms |
| `x2` | 10 ms | 10 ms | 20 ms |

Nếu downstream nhận kết quả **ngay khi tác vụ xong**, nó sẽ thấy `x2` trước `x1` mặc dù kênh đầu vào FIFO.

~~~mermaid
flowchart TD
    I["FIFO input: x1 → x2"] --> F["Fan-out sang hai tác vụ"]
    F --> A["x1: 100 ms"]
    F --> B["x2: 10 ms"]
    A --> O["Kết quả theo thời điểm hoàn tất"]
    B --> O
~~~

Muốn giữ thứ tự đầu ra, ta có thể xử lý tuần tự, dùng toán tử giữ thứ tự, hoặc gắn `sequenceNumber` rồi sắp xếp lại trước khi phát. Phương án cuối cần **buffer** để giữ các kết quả đến sớm trong khi chờ phần tử có số thứ tự nhỏ hơn.

### 3.3. Thứ tự tín hiệu trong Reactive Streams

Trong giao thức Reactive Streams, tín hiệu tới **một `Subscriber` theo một `Subscription`** được phát theo cách **tuần tự (serialized)**, kể cả khi có nhiều thread liên quan. Tín hiệu `onNext` của cùng subscription không được gọi chồng lấn một cách tùy tiện.

Điều này **không** có nghĩa:

- Các subscription khác nhau có chung thứ tự toàn cục.
- Dữ liệu đầu ra của các phép biến đổi bất đồng bộ luôn giữ thứ tự đầu vào.
- Mọi callback đều chạy trên một thread cố định.
- Nguồn ngoài hoặc toàn bộ pipeline mặc nhiên bảo đảm đúng thứ tự nghiệp vụ.

Ví dụ, một toán tử kiểu `flatMap` có thể cho phép xử lý nhiều phần tử đồng thời và phát kết quả theo lúc chúng hoàn thành; trong khi toán tử kiểu `concatMap` thường xử lý và phát kết quả theo thứ tự các phần tử nguồn, đánh đổi bằng việc chờ nhánh trước.

## 4. Thứ tự giữa nhiều kênh: chỉ có quan hệ được biểu diễn

Giả sử kênh A phát `A1, A2` theo thứ tự đó và kênh B phát `B1, B2`:

~~~text
Kênh A: A1 ─────────► A2
Kênh B: B1 ─────────► B2
~~~

Nếu không có ràng buộc giữa hai kênh, chỉ biết:

- `A1 ≺ A2`
- `B1 ≺ B2`

Dấu `≺` ở đây có nghĩa **phải xảy ra trước trong quan hệ mà hệ thống cam kết**. Ta **chưa biết** A1 trước hay sau B1, cũng chưa biết A2 trước hay sau B2.

Với bốn phần tử và hai chuỗi dài hai, có **6 cách xen kẽ** bảo toàn thứ tự của mỗi chuỗi:

~~~text
1. A1 A2 B1 B2
2. A1 B1 A2 B2
3. A1 B1 B2 A2
4. B1 B2 A1 A2
5. B1 A1 B2 A2
6. B1 A1 A2 B2
~~~

Một executor hay hệ thống phân tán có thể hiện thực các trình tự khác nhau giữa các lần chạy. **Cùng dữ liệu đầu vào không bảo đảm cùng thứ tự xen kẽ**, nếu không có thêm cơ chế phối hợp.

### 4.1. Thứ tự bộ phận (partial order)

Đồ thị dataflow mô tả **ràng buộc phụ thuộc**, chứ không nhất thiết chỉ định một danh sách tuần tự duy nhất.

Nếu nút C đòi hỏi cả kết quả A và B, ta có:

~~~mermaid
flowchart TD
    S["Dữ liệu đầu vào"] --> A["Nhánh A"]
    S --> B["Nhánh B"]
    A --> C["Nút C"]
    B --> C
~~~

Các quan hệ cần giữ:

- `S ≺ A` và `S ≺ B`: không có dữ liệu nguồn thì hai nhánh chưa thể xử lý dữ liệu đó.
- `A ≺ C` và `B ≺ C`: C chỉ có đủ cả hai kết quả sau khi A, B cung cấp đầu ra cần thiết.
- Không có quan hệ `A ≺ B` hoặc `B ≺ A` trừ khi mô hình thêm cạnh hoặc quy tắc khác.

Với đồ thị hữu hạn không chu trình (DAG), **thứ tự topo** là một cách liệt kê các nút sao cho mọi ràng buộc đều được tôn trọng. Một DAG có thể có **nhiều thứ tự topo hợp lệ**, tương ứng các cách lập lịch khác nhau. Nó không phải lịch chạy cụ thể hay cam kết chạy song song.

### 4.2. Quan hệ nhân quả (*happens-before*)

Trong hệ thống đồng thời, quan hệ **happens-before** dùng để mô tả khi nào sự kiện này phải đứng trước sự kiện kia về mặt nhân quả/đồng bộ hóa.

Nếu A tạo dữ liệu mà B cần, thì A phải **cung cấp dữ liệu đó** trước khi B tiêu thụ. Nếu hai sự kiện không có đường phụ thuộc hoặc cơ chế đồng bộ hóa liên quan, ta không nên tự đặt thứ tự giữa chúng chỉ dựa vào đồng hồ hoặc thứ tự log nhìn thấy.

Đặc biệt, **đồ thị dataflow**, **thứ tự gửi/nhận tin** và **happens-before theo mô hình bộ nhớ của một ngôn ngữ** là các khái niệm liên quan nhưng không hoàn toàn đồng nhất. Khi lập trình Java chia sẻ trạng thái giữa nhiều thread, vẫn phải dùng các quy tắc đồng bộ hóa phù hợp; một mũi tên trên sơ đồ không tự thay thế cam kết an toàn bộ nhớ.

## 5. Điểm hợp nhiều kênh sẽ quyết định thứ tự như thế nào?

Chỉ nhìn hai cạnh hướng vào cùng một nút là **chưa đủ** để biết thứ tự kết quả. Cần xác định toán tử hợp luồng.

| Toán tử / cách phối hợp | Điều kiện phát | Thứ tự đầu ra cần hiểu |
| --- | --- | --- |
| **Merge** | Có phần tử từ một nguồn | Các nguồn xen kẽ theo thời điểm sẵn sàng/lịch chạy; không có thứ tự chung mặc định |
| **Concat** | Xử lý nguồn trước rồi đến nguồn sau | Toàn bộ phần tử nguồn A trước phần tử nguồn B, theo hợp đồng từng nguồn |
| **Zip** | Mỗi nguồn có phần tử thứ `i` | Ghép `(Ai, Bi)` theo **vị trí**, thường đợi phía chậm hơn |
| **Combine latest** | Mỗi nguồn có ít nhất một giá trị, sau đó một nguồn đổi | Kết quả kết hợp **các giá trị mới nhất**; không ghép theo khóa |
| **Join theo khóa** | Có các bản ghi thỏa điều kiện khóa và cửa sổ | Ghép theo khóa như `orderId`; thứ tự phát phụ thuộc điều kiện và trạng thái |
| **All-of / barrier** | Mọi tác vụ bắt buộc đã hoàn tất | Mở bước kế tiếp sau khi đủ phụ thuộc, không buộc thứ tự hoàn tất của các nhánh |
| **First completed / race** | Một nguồn/tác vụ hoàn tất | Thường chọn cái hoàn tất trước, có thể là lỗi; không phải chờ đủ |

### 5.1. Merge không bảo đảm thứ tự toàn cục

~~~mermaid
flowchart LR
    A["A1 → A2"] --> M["MERGE"]
    B["B1 → B2"] --> M
    M --> O["Luồng kết quả chung"]
~~~

Nếu hai nguồn đã bảo toàn thứ tự nội bộ và toán tử merge cũng bảo toàn thứ tự mỗi nhánh, đầu ra có thể là một trong sáu cách xen kẽ ở phần 4. Tuy nhiên, **phạm vi bảo đảm thứ tự phải được kiểm chứng theo thư viện/toán tử**. Một nhánh nguồn đã bị đổi thứ tự bởi xử lý bất đồng bộ phía trước có thể đưa đến merge các kết quả bị đảo sẵn.

Không nên gắn ngữ nghĩa “sự kiện mới nhất” hay “đúng thứ tự nghiệp vụ” cho thứ tự phát sau merge.

### 5.2. Concat tạo quan hệ giữa các nguồn

Nếu cần **xử lý hết A rồi mới bắt đầu B**, có thể chọn một hình thức nối tuần tự:

~~~text
A:      A1 A2 |
B:             B1 B2 |
Concat: A1 A2 B1 B2 |
~~~

Cách này tạo thứ tự rõ nhưng làm mất cơ hội xử lý A và B đồng thời. Nếu A là stream vô hạn và không kết thúc, B có thể **không bao giờ được đến lượt**. Vì thế concat chỉ phù hợp khi điều kiện nối tuần tự và vòng đời nguồn đã được xác định.

### 5.3. Zip giữ thứ tự theo vị trí, không theo mã nghiệp vụ

Giả sử:

~~~text
Thanh toán:    (order=11, PAID)  (order=12, PAID)
Kho:           (order=12, READY) (order=11, READY)
~~~

Zip theo vị trí sẽ ghép hai dòng thành:

~~~text
((11, PAID), (12, READY))   ← SAI đơn
((12, PAID), (11, READY))   ← SAI đơn
~~~

Nếu muốn biết một đơn đã thanh toán **và** sẵn hàng, cần **join theo `orderId`**, không phải zip. Khi join, thời điểm hoàn tất của mỗi đơn có thể khác nhau: đơn 12 có thể sẵn sàng trước đơn 11 dù sự kiện thanh toán đơn 11 được nhận trước.

### 5.4. Barrier ràng buộc điều kiện chạy, không ràng buộc tốc độ nhánh

~~~mermaid
flowchart LR
    A["Tác vụ A"] --> J["Barrier"]
    B["Tác vụ B"] --> J
    C["Tác vụ C"] --> J
    J --> D["Tác vụ D"]
~~~

D được kích hoạt khi các phụ thuộc bắt buộc của D đã sẵn sàng. A, B, C có thể hoàn thành theo bất kỳ thứ tự nào phù hợp với phụ thuộc riêng của chúng. D không cần biết A hoàn thành trước B hay ngược lại nếu phép kết hợp không đòi hỏi thứ tự đó.

## 6. Ví dụ Java 17: thứ tự phụ thuộc với CompletableFuture

`CompletableFuture` mô hình hóa **kết quả của một tác vụ**. Một chuỗi `thenApplyAsync` có quan hệ phụ thuộc rõ; các chuỗi độc lập có thể xen kẽ thời điểm chạy.

~~~java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

public class ChannelOrderingDemo {
    public static void main(String[] args) {
        ExecutorService pool = Executors.newFixedThreadPool(4);

        try {
            // Kênh logic A: A2 phải đợi kết quả A1.
            CompletableFuture<Integer> channelA =
                CompletableFuture.supplyAsync(
                    () -> stage("A1", 10), pool)
                .thenApplyAsync(
                    x -> stage("A2", x + 1), pool);

            // Kênh logic B: B2 phải đợi kết quả B1.
            CompletableFuture<Integer> channelB =
                CompletableFuture.supplyAsync(
                    () -> stage("B1", 20), pool)
                .thenApplyAsync(
                    x -> stage("B2", x + 2), pool);

            // Điểm hợp: chờ kết quả của cả hai chuỗi.
            CompletableFuture<Integer> total =
                channelA.thenCombine(channelB, Integer::sum);

            System.out.println("Tong = " + total.join());
            // Luôn là 33 khi cả hai chuỗi thành công:
            // A1=10 → A2=11; B1=20 → B2=22; 11+22=33.
        } finally {
            pool.shutdown();
        }
    }

    static int stage(String label, int value) {
        System.out.println(label + " chạy trên "
            + Thread.currentThread().getName());
        return value;
    }
}
~~~

**Các điều bảo đảm trong ví dụ:**

- `A1` hoàn tất thành công rồi **A2** mới có thể dùng giá trị từ A1.
- `B1` hoàn tất thành công rồi **B2** mới có thể dùng giá trị từ B1.
- `total` chỉ tạo kết quả khi **cả `channelA` và `channelB`** có giá trị.
- Không có quan hệ bắt buộc giữa **A1 với B1**, **A2 với B1**, hoặc **A2 với B2**. Thứ tự các dòng log có thể thay đổi giữa những lần chạy.

`thenCombine` sử dụng giá trị của **đúng hai future được truyền vào**, nên cho kết quả số học ổn định dù hai nhánh hoàn tất theo thứ tự khác nhau. Đây là một ví dụ về cách **không cần ép thứ tự không cần thiết** khi phép tính có thể dựa trên sự phụ thuộc dữ liệu.

### 6.1. Khi nghiệp vụ thật sự yêu cầu B chạy sau A

Nếu B phụ thuộc vào kết quả A, phải thêm cạnh phụ thuộc:

~~~java
CompletableFuture<Integer> a =
    CompletableFuture.supplyAsync(() -> stage("A", 10), pool);

CompletableFuture<Integer> b =
    a.thenApplyAsync(valueFromA ->
        stage("B", valueFromA * 2), pool);
~~~

Ở đây `B` luôn đợi `A` thành công trước khi được kích hoạt. Sự phụ thuộc này mang ý nghĩa nghiệp vụ; đánh đổi là B không còn được thực hiện song song với A.

### 6.2. CompletableFuture không mặc định giữ thứ tự giữa nhiều callback

Hai callback đăng ký trên **cùng một** future và độc lập với nhau không nên được giả định sẽ chạy theo **thứ tự đăng ký**:

~~~java
CompletableFuture<Integer> source =
    CompletableFuture.supplyAsync(() -> 7, pool);

CompletableFuture<Integer> left =
    source.thenApplyAsync(x -> x + 1, pool);

CompletableFuture<Integer> right =
    source.thenApplyAsync(x -> x * 2, pool);
~~~

`left` và `right` đều phụ thuộc `source`, nhưng không phụ thuộc nhau. Muốn chạy có thứ tự, phải xây dựng chuỗi phụ thuộc rõ ràng.

Nếu một nhánh ném exception, các future phụ thuộc có thể hoàn tất ngoại lệ; `join()` có thể ném `CompletionException`. Timeout, retry, cancellation và xử lý tác vụ còn đang chạy cần được thiết kế riêng, không suy từ thứ tự đồ thị.

## 7. Ví dụ Reactive Streams: merge, concat và xử lý bảo toàn thứ tự

Project Reactor là một thư viện triển khai kiểu lập trình reactive với `Flux` (nhiều phần tử) và `Mono` (0 hoặc 1 phần tử). Ví dụ sau cần dependency `reactor-core` và import tương ứng:

~~~java
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;
import java.time.Duration;

Flux<String> a = Flux.just("A1", "A2");
Flux<String> b = Flux.just("B1", "B2");

// Merge: cho phép xen kẽ phần tử của các nguồn.
Flux<String> merged = Flux.merge(a, b);

// Concat: phát hết a rồi mới phát b.
Flux<String> sequential = Flux.concat(a, b);

// Zip: tạo cặp theo vị trí của hai nguồn.
Flux<String> paired =
    Flux.zip(a, b, (x, y) -> x + "/" + y);

// Các tác vụ bất đồng bộ có thể hoàn tất lệch thứ tự.
Flux<Integer> parallelResults =
    Flux.just(1, 2, 3)
        .flatMap(i ->
            Mono.delay(Duration.ofMillis((4 - i) * 40L))
                .map(tick -> i));

// Giữ thứ tự nguồn bằng cách xử lý từng inner publisher.
Flux<Integer> orderedResults =
    Flux.just(1, 2, 3)
        .concatMap(i ->
            Mono.delay(Duration.ofMillis((4 - i) * 40L))
                .map(tick -> i));
~~~

**Cách đọc đúng:**

- `sequential` phát `A1, A2, B1, B2` nếu hai nguồn phát nội bộ theo thứ tự đó và đều hoàn thành bình thường.
- `paired` ghép `A1/B1` rồi `A2/B2`; toán tử không biết `orderId`.
- `merged` kết hợp dữ liệu hai luồng, không gán thứ tự nghiệp vụ chung cho chúng. Với hai `Flux.just` đồng bộ, output thực nghiệm có thể rất ổn định; không nên xem điều đó là cam kết tổng quát cho nguồn bất đồng bộ.
- `flatMap` cho phép nhiều tác vụ bên trong hoạt động đồng thời, nên có thể phát phần tử sau trước phần tử trước tùy thời gian hoàn tất.
- `concatMap` đợi xử lý từng publisher bên trong theo thứ tự đầu vào, từ đó bảo toàn thứ tự đầu ra của ví dụ. Điều này giảm mức đồng thời và có thể tăng thời gian chờ.

Đây là **mẫu khai báo pipeline**; các `Flux` chỉ thực sự chạy khi có subscription/consumer phù hợp. Thời gian `Mono.delay` trong ví dụ tạo khả năng hoàn tất lệch nhau để minh họa, không tạo bảo đảm tuyệt đối về lịch chạy của mọi môi trường.

Một lựa chọn trung gian trong Reactor là `flatMapSequential`: có thể đăng ký/xử lý các nguồn bên trong một cách đồng thời nhưng **phát kết quả theo thứ tự** của các nguồn bên ngoài. Việc giữ thứ tự này cần bộ đệm đối với kết quả của nhánh hoàn thành sớm.

## 8. Thứ tự dữ liệu trong hệ thống phân tán

### 8.1. Thứ tự trong một partition không đồng nghĩa thứ tự toàn hệ thống

Một hàng đợi/log phân vùng có thể cung cấp thứ tự theo **offset của từng partition**:

~~~text
Partition P0: event-1 → event-3 → event-6
Partition P1: event-2 → event-4 → event-5
~~~

Ta có quan hệ thứ tự trong P0 và trong P1, nhưng không được suy ra `event-3` trước hay sau `event-4` trong một thứ tự toàn cục nếu hệ thống không có cơ chế phối hợp.

Để các thay đổi của **cùng một đơn hàng** đi tới cùng một luồng xử lý có thứ tự, một thiết kế thường dùng là partition theo `orderId`. Tuy nhiên, cần xác minh bảo đảm của producer, broker, consumer, cách retry, tái cân bằng và đường xử lý bất đồng bộ. Partition theo khóa **không tự bảo đảm** thứ tự end-to-end nếu downstream còn tách tác vụ ra nhiều nhánh song song rồi phát khi hoàn tất.

### 8.2. Event time khác processing time

Giả sử hai sự kiện ghi nhận tại nguồn:

| Sự kiện | `eventTime` (thời gian xảy ra) | Thời gian đến processor |
| --- | --- | --- |
| `E1` | 10:00:01 | 10:00:05 |
| `E2` | 10:00:02 | 10:00:03 |

Processor **nhận E2 trước E1** nhưng `eventTime(E1) < eventTime(E2)`. Nếu tính dữ liệu theo thời gian sự kiện, cần cơ chế window, watermark hoặc trạng thái giữ tạm phù hợp, thay vì chỉ lấy thứ tự nhận.

**Watermark** thường biểu thị mức tiến triển thời gian sự kiện mà hệ thống cho rằng dữ liệu cũ hơn đã phần lớn đến. Nó hỗ trợ quyết định khi nào hoàn tất cửa sổ nhưng **không phải lời hứa tuyệt đối rằng không có dữ liệu đến muộn**, trừ khi hệ thống có hợp đồng mạnh hơn. Mức chấp nhận trễ và xử lý dữ liệu quá muộn phải do ứng dụng xác định.

### 8.3. Đánh số thứ tự và phát hiện thiếu phần tử

Khi cần bảo toàn thứ tự nghiệp vụ, có thể gắn `sequenceNumber` tăng dần **theo khóa**:

~~~text
orderId=42, seq=10  →  nhận
orderId=42, seq=12  →  giữ tạm, đang thiếu seq=11
orderId=42, seq=11  →  nhận, phát seq=11 rồi seq=12
~~~

Cần xác định:

- **Ai cấp số thứ tự?** Một cơ chế phải ngăn hai producer cùng cấp số trùng cho một khóa.
- **Phạm vi của số thứ tự?** Theo đơn hàng, partition hay toàn nguồn?
- **Khoảng trống phải chờ bao lâu?** Nếu seq=11 không bao giờ đến, giữ seq=12 vô hạn sẽ làm nghẽn.
- **Bộ đệm có giới hạn nào?** Cần timeout, chính sách xử lý thiếu phần tử và backpressure.
- **Retry có phát trùng?** Dùng deduplication hoặc xử lý idempotent.

Đánh số thứ tự là công cụ thiết kế; nó không tự giải quyết các vấn đề trên nếu thiếu trạng thái và chính sách vận hành.

## 9. Thứ tự, backpressure và hiệu năng ảnh hưởng lẫn nhau

Yêu cầu “mọi kết quả phải theo thứ tự” có thể làm giảm thông lượng nếu một phần tử xử lý chậm hơn các phần tử sau (**head-of-line blocking**).

Ví dụ, một pipeline có đầu vào theo `1, 2, 3`:

~~~text
Task 1: ──────────────────────── done
Task 2: ───── done
Task 3: ─────── done
~~~

Nếu phát ngay theo hoàn tất, downstream có thể nhận `2, 3, 1`. Nếu bắt buộc phát theo thứ tự `1, 2, 3`, hệ thống cần giữ 2 và 3 cho đến khi 1 xong. Kết quả **đúng thứ tự** nhưng có thêm độ trễ và bộ đệm.

Với nhiều kênh đầu vào hợp về một điểm, cần quyết định chính sách:

| Mục tiêu | Lựa chọn có thể dùng | Đánh đổi |
| --- | --- | --- |
| Ưu tiên throughput, không cần thứ tự toàn cục | Merge và xử lý đồng thời | Thứ tự các nguồn xen kẽ khó dự đoán |
| Bảo toàn thứ tự một kênh | ConcatMap/queue tuần tự, hoặc resequencing | Chờ phần tử chậm; tăng latency |
| Bảo toàn thứ tự theo khóa | Partition theo khóa, một hàng đợi mỗi khóa | Khóa nóng gây lệch tải |
| Chỉ cần đủ dữ liệu để tính | Join theo khóa/barrier | Cần lưu trạng thái chờ; timeout khi thiếu |
| Nhiều nguồn có tốc độ khác nhau | Demand/backpressure, buffer hữu hạn | Phải chọn giới hạn tải và ứng xử khi quá tải |

Trong Reactive Streams, `Subscription.request(n)` thể hiện **số phần tử được phép gửi thêm** theo nhu cầu tiêu thụ, **không phải** bảo đảm thứ tự giữa nhiều subscription hay giới hạn `n` phần tử/giây. Một nguồn push bên ngoài không thể bị làm chậm chỉ bằng demand có thể cần buffer, hàng đợi bền vững hoặc chính sách quá tải.

## 10. Các sai lầm thường gặp và cách kiểm tra

| Sai lầm | Hậu quả | Cách thiết kế/kiểm tra |
| --- | --- | --- |
| “Kênh FIFO nên output chắc chắn FIFO” | Task song song hoàn thành đảo thứ tự | Phân biệt delivery order với completion/output order |
| “Hai mũi tên vào một nút nên có thứ tự chung” | Kết quả phụ thuộc lịch chạy | Viết rõ hợp đồng merge/join/barrier |
| Zip hai stream theo `orderId` | Ghép sai đơn khi phần tử thiếu/đảo vị trí | Join theo khóa, xét window và TTL |
| Dựa vào thứ tự callback của các nhánh sibling | Race condition, log không ổn định | Thêm phụ thuộc thật sự hoặc gom kết quả đúng kiểu |
| Dùng “sự kiện đến sau là mới nhất” | Ghi đè trạng thái mới bằng sự kiện cũ | Version, sequence, event-time hoặc state machine |
| Ép thứ tự toàn cục cho mọi phần tử | Nút nghẽn, chờ head-of-line | Chỉ bảo toàn thứ tự theo khóa nếu nghiệp vụ cho phép |
| Buffer vô hạn để sắp xếp lại | Tăng bộ nhớ khi có phần tử thất lạc | Giới hạn buffer, timeout, kiểm soát tải |
| Chỉ dùng timestamp máy khác nhau để suy quan hệ nhân quả | Kết luận sai vì đồng hồ lệch | Dùng dependency/sequence/cơ chế đồng bộ phù hợp |
| Tin rằng retry giữ đúng thứ tự mọi nơi | Phần tử lặp, bản ghi đến muộn | Dùng hợp đồng transport cụ thể, dedup và idempotency |

### Bộ câu hỏi khi thiết kế

Trước khi chọn toán tử hoặc scheduler, nên ghi lại:

1. Thứ tự cần bảo toàn là **thứ tự phát, nhận, xử lý xong hay cập nhật trạng thái**?
2. Cam kết thứ tự áp dụng cho **một kênh, một khóa, một partition hay toàn hệ thống**?
3. Có **quan hệ phụ thuộc nghiệp vụ** nào phải tạo cạnh giữa các nhánh?
4. Điểm hợp dùng **merge, concat, zip, latest, keyed join hay barrier**?
5. Có thể thiếu, đến trễ, lặp hoặc đến khác thứ tự không?
6. Nếu một phần tử chậm, dữ liệu sau có được vượt trước không?
7. Nếu phải đợi, giới hạn buffer, timeout và quy tắc xử lý quá tải là gì?

## 11. Bài thực hành: liệt kê các lịch chạy hợp lệ

Xét hai kênh:

~~~text
A1 → A2
B1 → B2
~~~

Hệ thống có thêm một ràng buộc nhân quả: **A1 phải xảy ra trước B2**.

**Yêu cầu:**

1. Hãy vẽ đồ thị phụ thuộc.
2. Liệt kê các thứ tự toàn phần hợp lệ cho bốn tác vụ.
3. Giải thích vì sao có thể có nhiều kết quả log khác nhau dù toàn bộ ràng buộc đều đúng.
4. Nếu cần bảo đảm `A2` trước `B1`, bạn sẽ thay đổi gì?

<details>
<summary>Lời giải tham khảo</summary>

~~~mermaid
flowchart TD
    A1["A1"] --> A2["A2"]
    B1["B1"] --> B2["B2"]
    A1 --> B2
~~~

Các ràng buộc là `A1 ≺ A2`, `B1 ≺ B2` và `A1 ≺ B2`. Có **5** thứ tự hợp lệ:

~~~text
1. A1 A2 B1 B2
2. A1 B1 A2 B2
3. A1 B1 B2 A2
4. B1 A1 A2 B2
5. B1 A1 B2 A2
~~~

Trình tự `B1 B2 A1 A2` bị loại vì `B2` xuất hiện trước `A1`.

Các lần chạy có thể khác nhau vì scheduler chỉ cần chọn một nút **đang sẵn sàng theo phụ thuộc**. Để chắc chắn `A2` trước `B1`, thêm cạnh `A2 → B1` hoặc một cơ chế đồng bộ tương đương theo đúng nhu cầu nghiệp vụ. Khi đó đồ thị áp đặt một chuỗi chặt hơn và giảm khả năng chạy song song.

</details>

### Tự kiểm tra nhanh

1. **FIFO trong một kênh có bảo đảm thứ tự hoàn thành của tác vụ xử lý không?** Không, nếu xử lý có thể chạy đồng thời hoặc công bố kết quả không theo thứ tự.
2. **Giữa hai kênh A và B không có phụ thuộc, A1 và B1 ai chạy trước?** Không xác định chỉ từ đồ thị.
3. **Toán tử nào dùng khi cần phát hết A mới tới B?** Một hình thức concat/nối tuần tự thích hợp, với điều kiện A có thể hoàn thành.
4. **Vì sao zip không thay được join theo `orderId`?** Zip ghép theo vị trí; join ghép theo khóa tương quan.
5. **`thenCombine` có bắt hai future hoàn thành theo thứ tự đã khai báo không?** Không. Nó kết hợp kết quả khi cả hai future sẵn sàng.
6. **Vì sao watermark không giải quyết tuyệt đối sự kiện đến muộn?** Nó là ước lượng/biểu thị tiến triển thời gian sự kiện theo hợp đồng engine; hệ thống vẫn cần chính sách dữ liệu muộn.

## 12. Thuật ngữ cần nhớ

| Thuật ngữ | Ý nghĩa |
| --- | --- |
| **Channel / edge** | Đường truyền dữ liệu hoặc phụ thuộc từ nút này sang nút khác |
| **FIFO** | Giữ thứ tự phần tử đã được nhận vào theo phạm vi hợp đồng |
| **Emission order** | Thứ tự một nguồn phát các phần tử |
| **Delivery order** | Thứ tự consumer nhận các phần tử |
| **Completion order** | Thứ tự tác vụ hoàn thành |
| **Partial order** | Tập ràng buộc “phải trước”, không buộc thứ tự mọi cặp |
| **Topological order** | Một cách liệt kê nút của DAG tôn trọng tất cả các cạnh |
| **Happens-before** | Quan hệ nhân quả/đồng bộ hóa giữa các sự kiện |
| **Merge** | Kết hợp các phần tử từ nhiều luồng theo lúc sẵn sàng |
| **Concat** | Nối tuần tự các nguồn |
| **Keyed join** | Ghép dữ liệu theo khóa tương quan |
| **Resequencing** | Sắp xếp lại đầu ra dựa trên số thứ tự |
| **Head-of-line blocking** | Phần tử chậm làm các phần tử sau phải chờ |
| **Event time** | Thời điểm sự kiện xảy ra theo dữ liệu nguồn |
| **Processing time** | Thời điểm processor xử lý/quan sát dữ liệu |
| **Watermark** | Thông tin về tiến triển thời gian sự kiện phục vụ xử lý window |

## 13. Kết luận

Một kênh chỉ bảo toàn thứ tự khi **hợp đồng của kênh và các bước xử lý** bảo đảm điều đó; nhận theo FIFO vẫn có thể tạo ra kết quả hoàn thành sai thứ tự nếu tác vụ chạy đồng thời. Với nhiều kênh, dataflow thường chỉ xác định **thứ tự bộ phận** qua các quan hệ phụ thuộc. Không nên mặc định có một thứ tự toàn cục.

Thiết kế đúng cần xác định **phạm vi thứ tự có ý nghĩa nghiệp vụ**, chọn toán tử hợp luồng thích hợp, gắn khóa hoặc số thứ tự khi cần và giới hạn trạng thái chờ. Khi hiểu rõ những ràng buộc này, ta có thể tận dụng song song, backpressure và xử lý phân tán mà vẫn bảo toàn ý nghĩa của dữ liệu.
