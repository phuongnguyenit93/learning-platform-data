# Tiêu thụ dữ liệu đầu vào và phát dữ liệu đầu ra trong Dataflow

Trong lập trình **dataflow**, dữ liệu đi qua các cạnh của đồ thị, còn các nút thực hiện công việc khi điều kiện về dữ liệu và tài nguyên được thỏa mãn. Nhưng “nút có dữ liệu thì chạy” mới chỉ là mô tả trực giác: hệ thống thực tế phải biết **mỗi lần chạy lấy bao nhiêu phần tử ở đầu vào, tạo bao nhiêu phần tử ở đầu ra, và các phần tử được chuyển giao tại thời điểm nào**.

Bài này thuộc chương **Ngữ nghĩa thực thi** của module **DATAFLOW_PROGRAMMING**. Nó làm rõ cách triển khai một pipeline từ đồ thị phụ thuộc, lập lịch, ghép luồng, điều tiết tải (backpressure) đến xử lý phân tán; các ví dụ Java sử dụng `CompletableFuture` và `java.util.concurrent.Flow` (Reactive Streams).

Sau bài học, bạn có thể:

- Phân biệt dữ liệu **có sẵn**, dữ liệu **đã được tiêu thụ**, và dữ liệu **đã được phát**.
- Xác định điều kiện một node được kích hoạt (`firing rule`) và đếm số token vào/ra trên mỗi lần chạy.
- Phân tích các trường hợp đọc một lần, đọc theo luồng, fan-in, fan-out, buffering và backpressure.
- Mô tả hành vi hoàn thành, lỗi, hủy và retry mà không đánh đồng mọi dataflow runtime.
- Áp dụng những ý tưởng đó vào Java `CompletableFuture` và Reactive Streams.

## 1. Đơn vị thực thi: nút, cổng, token và lần kích hoạt

Một đồ thị dataflow có **node/actor** (nút xử lý), **input port** (cổng nhận), **output port** (cổng phát) và **edge/channel** (kênh nối). Dữ liệu đi trên kênh thường được gọi là **token**, **record**, **message** hoặc **event**, tùy mô hình.

| Thuật ngữ | Ý nghĩa trong ngữ nghĩa thực thi |
| --- | --- |
| Token | Một đơn vị dữ liệu có thể được nhận, xử lý và phát đi; chẳng hạn một đơn hàng |
| Cổng vào | Điểm nhận token theo kiểu dữ liệu và quy tắc kích hoạt đã định |
| Cổng ra | Điểm công bố một hay nhiều token đầu ra, hoặc tín hiệu hoàn tất/lỗi |
| Channel/buffer | Nơi chuyển hoặc lưu các token chưa được nút đích xử lý |
| Firing | Một lần thực thi logic của một node khi điều kiện kích hoạt được đáp ứng |
| Consumption | Việc node sử dụng hoặc nhận quyền xử lý token đầu vào cho một firing |
| Production/emission | Việc node tạo và công bố token cho đầu ra/downstream |
| Scheduler | Thành phần chọn node nào được chạy, khi nào và ở tài nguyên nào |

**Lưu ý quan trọng:** trong mô hình token truyền qua hàng đợi, “tiêu thụ” thường nghĩa là lấy token khỏi hàng đợi. Với một `CompletableFuture<T>`, giá trị đã hoàn thành có thể được **nhiều** dependent stage cùng quan sát; truy cập giá trị đó không “xóa” kết quả của future. Hãy hiểu consumption theo **hợp đồng của từng mô hình**, thay vì mặc định mọi API đều loại bỏ dữ liệu vật lý sau một lần đọc.

### Ví dụ đồ thị xử lý đơn hàng

```mermaid
flowchart LR
    S["Source: RawOrder"] -->|"1 RawOrder"| V["Validate"]
    V -->|"1 Order"| P["Calculate price"]
    V -->|"1 Order"| R["Check risk"]
    P -->|"1 Price"| J["Join"]
    R -->|"1 Risk"| J
    J -->|"1 Decision"| O["Persist"]
```

Với mỗi đơn hàng, `Validate` tạo một kết quả hợp lệ để hai nhánh `Calculate price` và `Check risk` sử dụng. `Join` cần giá và kết quả rủi ro của **cùng** `orderId` trước khi phát quyết định; nếu chỉ ghép hai token bất kỳ đến trước, nó có thể tạo kết quả sai.

## 2. Chu trình tiêu thụ và phát ở một node

Trong cách mô hình hóa cổ điển theo token, một firing có thể hiểu qua năm bước:

1. **Kiểm tra điều kiện:** số token ở các cổng cần thiết đã đủ chưa? Các guard/điều kiện nghiệp vụ có đúng không?
2. **Chọn và nhận token:** gắn tập token đầu vào với lần thực thi; theo runtime có thể lấy khỏi buffer ngay hoặc giữ chỗ trước khi chạy.
3. **Thực thi:** áp dụng hàm chuyển đổi, kiểm tra dữ liệu, cập nhật trạng thái nội bộ nếu có.
4. **Tạo token đầu ra:** xác định số lượng, nội dung, khóa và cổng phát tương ứng.
5. **Công bố kết quả:** đưa token vào kênh đích, hoặc đợi tài nguyên/demand nếu đầu ra chưa thể nhận.

Với một node có trạng thái, có thể ký hiệu:

```text
(inputs, state) ──fire──> (outputs, newState)
```

Đây là **ngữ nghĩa logic**. Runtime có thể gom thao tác, thực thi bất đồng bộ hoặc chia nhiều bước; việc tiêu thụ và phát có giao dịch nguyên tử hay không phải do framework và thiết kế hệ thống quyết định. Không thể suy ra từ sơ đồ rằng khi node lỗi, tất cả đầu vào đều tự động quay về hàng đợi.

### Trạng thái token theo thời gian

Xét node `Normalize` nhận một token `RawOrder` và phát một token `Order`:

```mermaid
sequenceDiagram
    participant QI as Input buffer
    participant N as Normalize
    participant QO as Output buffer
    QI->>QI: rawOrder(A42) sẵn sàng
    N->>QI: Nhận một token
    QI-->>N: rawOrder(A42)
    Note over N: Kiểm tra và chuẩn hóa
    N->>QO: Phát order(A42)
    Note over QO: Token chờ node kế tiếp
```

Nếu `Normalize` mất 50 ms thì token ở output chỉ có sau khi xử lý xong, trừ khi node được thiết kế phát từng phần. Nếu xử lý lỗi, node phải có quy tắc riêng: báo lỗi, gửi vào cổng lỗi, retry hoặc trả kết quả thay thế.

### “Có dữ liệu” chưa đồng nghĩa “được kích hoạt”

Một node vẫn có thể chưa chạy dù đã có token vì:

- Node cần **đủ token trên nhiều cổng** hoặc một bộ token có cùng khóa tương quan.
- Node có một **guard** chưa thỏa mãn, ví dụ đơn hàng chưa hợp lệ.
- Bộ lập lịch chưa cấp CPU/thread, đang giới hạn concurrency hoặc ưu tiên node khác.
- Cổng ra/buffer downstream đã đầy, cần đợi chỗ trống hoặc demand.
- Node đang chờ I/O, bị hủy, đã lỗi hoặc đã kết thúc vòng đời.

Nên tách ba câu hỏi: **có đủ dữ liệu để chạy không, có được phép chạy không, và thực sự đã chạy chưa**.

## 3. Quy tắc lấy token ở đầu vào

Không phải node nào có hai cổng vào cũng chờ cả hai cổng. Quy tắc kích hoạt phải được thiết kế rõ.

| Quy tắc | Khi nào node chạy? | Trường hợp sử dụng |
| --- | --- | --- |
| `all-of` / AND | Mọi cổng bắt buộc đều có token phù hợp | Ghép giá và kết quả đánh giá rủi ro |
| `any-of` / OR | Có token trên một cổng được chọn | Nhận sự kiện từ nhiều nguồn |
| `guarded` | Có token phù hợp **và** điều kiện guard đúng | Chỉ cho đơn hợp lệ đi tiếp |
| `batch(k)` | Có ít nhất `k` token theo quy tắc nhóm | Gộp 3 mẫu để tính trung bình |
| `keyed join` | Có các token cùng khóa tương quan | Ghép `price(A42)` với `risk(A42)` |
| `window` | Một cửa sổ đã đủ điều kiện đóng/phát kết quả | Tổng hợp dữ liệu theo thời gian |
| `source trigger` | Timer, yêu cầu người dùng hoặc callback bên ngoài kích hoạt | Nút đọc cảm biến định kỳ |

Trong một số mô hình, nhiều cổng cùng có token được chọn theo thứ tự hoặc độ ưu tiên. Mô hình khác cho phép xử lý cùng lúc nhiều firing. Nếu thứ tự có ý nghĩa nghiệp vụ, phải ghi nó vào hợp đồng thay vì trông chờ lịch thread tình cờ.

### Ví dụ AND, OR và ghép theo khóa

```text
price(A42) ────────┐
                   ├── Join(orderId=A42) ──> decision(A42)
risk(B51) ─────────┘
```

Có một token ở **mỗi cổng**, nhưng `Join` **chưa được kích hoạt cho A42 hoặc B51** vì khóa không tương ứng. Khi `risk(A42)` tới, hệ thống mới có đủ cặp cho A42. Các bản ghi chưa ghép phải được giữ có giới hạn, kèm timeout hoặc chính sách xử lý bản ghi đến trễ.

Nếu thay `Join` bằng `Merge`, mỗi token đến có thể trở thành một token đầu ra độc lập; đó là ngữ nghĩa **OR**, không phải ghép hai giá trị. Với `zip`, hai luồng thường được lấy theo cặp thứ tự; với `combineLatest`, kết quả mới dùng giá trị gần nhất của mỗi luồng sau khi mọi luồng đều có giá trị đầu tiên. `zip`, `combineLatest` và keyed join không tương đương nhau.

## 4. Tốc độ tiêu thụ và tốc độ phát: mô hình SDF

Trong **Synchronous Dataflow (SDF)**, mỗi firing của một actor có số lượng token tiêu thụ/phát **cố định** theo mỗi cổng. Giả sử:

- Nút `A` không có cổng vào; mỗi firing phát **1 token**.
- Nút `B` cần **3 token** từ `A`; mỗi firing tạo **1 token**.
- Nút `C` nhận và xử lý **1 token** từ `B` mỗi firing.

```mermaid
flowchart LR
    A["A: phát 1 / firing"] -->|"buffer AB"| B["B: nhận 3, phát 1 / firing"]
    B -->|"buffer BC"| C["C: nhận 1 / firing"]
```

Ban đầu hai buffer rỗng. Một lịch chạy hợp lệ:

| Bước | Node chạy | Buffer `A→B` sau bước | Buffer `B→C` sau bước | Ý nghĩa |
| --- | --- | ---: | ---: | --- |
| 0 | Chưa chạy | 0 | 0 | Không node B/C nào đủ đầu vào |
| 1 | A | 1 | 0 | B mới nhận được 1/3 token |
| 2 | A | 2 | 0 | B vẫn chưa sẵn sàng |
| 3 | A | 3 | 0 | B đã đủ 3 token |
| 4 | B | 0 | 1 | B tiêu thụ 3, phát 1 |
| 5 | C | 0 | 0 | C tiêu thụ kết quả |

Lịch lặp lại `A, A, A, B, C` có số firing là `(3, 1, 1)`. Nó làm số token ở các cạnh quay lại trạng thái ban đầu nếu không tính những nguồn/đích bên ngoài. Số firing như vậy gọi là **repetition vector** cho phần đồ thị SDF đơn giản này.

### Phương trình cân bằng token

Với cạnh từ A sang B, nếu A phát `p` token mỗi firing, B tiêu thụ `c` token mỗi firing, thì để số token không tăng/giảm vô hạn qua một chu kỳ, các số lần chạy `r_A` và `r_B` cần thỏa:

\[
r_A \times p = r_B \times c
\]

Ví dụ ở trên: `3 × 1 = 1 × 3`. Với một cạnh có `q` token đang chờ, sau các thao tác đã hoàn tất:

\[
q_{\mathrm{sau}} = q_{\mathrm{trước}} + \mathrm{phát} - \mathrm{tiêu\ thụ}
\]

Bắt buộc `q ≥ 0`; nếu buffer hữu hạn có sức chứa `K` thì cần `q ≤ K`. Khi node phát ra nhiều token hơn sức chứa còn lại, runtime phải chờ, từ chối, áp dụng chính sách overflow hoặc dùng cơ chế dự trữ chỗ theo hợp đồng.

**Hệ quả:** buffer `A→B` cần giữ được **ít nhất 3 token** nếu B chỉ bắt đầu khi đã có đủ ba token và A phải phát đủ ba token để B chạy. Với sức chứa 2 và không có đường trao đổi khác, A có thể bị chặn ở token thứ ba, còn B lại chờ token thứ ba: toàn pipeline không tiến triển. Đây là ví dụ tắc nghẽn do cấu hình buffer và lịch thực thi không tương thích.

### SDF khác với số lượng token biến thiên

Một node lọc thường nhận 1 event nhưng có thể phát **0 hoặc 1** event tùy điều kiện. Một node `flatMap` có thể nhận 1 event và phát **0, 1 hoặc nhiều** event. Các node như vậy có **tốc độ phát động**, nên không tuân thủ mô hình SDF đơn giản với số token cố định trên mọi firing.

SDF giúp phân tích lịch và bộ nhớ ở đồ thị tĩnh; pipeline streaming thực tế có thể dùng mô hình dataflow động, process network hoặc engine có cơ chế kích hoạt khác. Đừng áp đặt phương trình SDF như cam kết của mọi thư viện Reactive Streams.

## 5. Phát dữ liệu đầu ra: một lần, không lần nào hoặc nhiều lần

Một firing có thể có nhiều dạng kết quả tùy hợp đồng.

| Kiểu phát | Ví dụ | Lưu ý |
| --- | --- | --- |
| `map`: 1 vào → 1 ra | Chuẩn hóa đơn hàng | Có thể thất bại nên cần hợp đồng lỗi |
| `filter`: 1 vào → 0 hoặc 1 ra | Chỉ giữ đơn hợp lệ | Thiếu output có thể là hành vi bình thường |
| `flatMap`: 1 vào → nhiều ra | Tách đơn hàng thành nhiều item | Phải xác định thứ tự và điều kiện hoàn tất |
| `aggregate`: nhiều vào → 1 ra | Gộp 3 mẫu để tính trung bình | Cần trạng thái chờ đủ nhóm |
| `split`: 1 vào → nhiều cổng ra | Một đơn đi tính giá, kiểm tra rủi ro | Dữ liệu có thể broadcast hoặc phân tuyến |
| `sink`: 1 vào → 0 output dữ liệu | Ghi database/log | Side effect, ack và retry phải rõ ràng |
| `source`: 0 input dữ liệu → token | Timer, callback HTTP, cảm biến | Có trigger và chính sách tốc độ riêng |

Đồ thị có hai mũi tên đi ra từ một output không đảm bảo cả hai nhánh cùng nhận toàn bộ token. Cần chọn rõ **broadcast** (mỗi nhánh nhận cùng dữ liệu logic), **partition** (phân theo khóa), hoặc **load balancing** (phân công token cho một worker). Với broadcast sang nhiều node, dùng dữ liệu **bất biến** để tránh hai nhánh thay đổi chung một đối tượng.

### Tiêu thụ trước hay phát trước?

Trong tính toán thuần, có thể hình dung `f(x) = y`: nhận input, tính rồi phát output. Trong hệ thống bất đồng bộ, node có thể:

- Lấy token, phát một phần kết quả, sau đó mới hoàn thành các phần còn lại.
- Giữ token trong trạng thái nội bộ để xử lý theo cửa sổ.
- Phát tín hiệu lỗi sau khi đã tạo **một số** output trước đó.
- Xử lý input bất đồng bộ, để nhiều firing đang diễn ra cùng lúc.

Vì thế, để tránh hiểu lầm, hợp đồng nên cho biết **khi nào một input được coi là xử lý xong**, **có được phát kết quả từng phần không**, và **lỗi sau khi đã phát một phần output** được biểu diễn thế nào.

## 6. Buffer, áp lực ngược và điều khiển tốc độ

Giả sử nguồn dữ liệu phát 200 bản ghi/giây, node xử lý chỉ tiêu thụ 150 bản ghi/giây. Nếu tốc độ giữ nguyên, backlog tăng trung bình:

\[
(200 - 150)\times 60 = 3{,}000\ \text{bản ghi/phút}
\]

Bỏ qua độ biến động, hệ thống sẽ tích tụ dữ liệu nếu không có chiến lược điều tiết hoặc tăng năng lực xử lý. Trong dataflow, một node có thể **sẵn sàng về input nhưng không đủ khả năng phát output** vì downstream quá chậm.

```mermaid
flowchart LR
    S["Nguồn nhanh"] --> Q["Queue có giới hạn"]
    Q --> W["Node xử lý chậm"]
    W --> O["Đầu ra"]
    Q -.->|"buffer gần đầy / tín hiệu điều tiết"| S
```

Các chiến lược thông dụng:

1. **Backpressure theo demand/credit:** consumer yêu cầu bao nhiêu thì producer phát không vượt số đó theo giao thức.
2. **Bounded buffering:** giữ một lượng có giới hạn để hấp thụ burst ngắn; khi đầy cần chính sách xử lý.
3. **Giới hạn concurrency:** chỉ cho một số firing hoặc yêu cầu I/O tồn tại đồng thời.
4. **Drop/coalesce/latest:** bỏ, gộp hoặc giữ sự kiện mới nhất; chỉ phù hợp nếu nghiệp vụ cho phép mất dữ liệu.
5. **Hàng đợi bền vững/broker:** tách tốc độ nguồn và đích, đổi lại cần quản lý lưu trữ, retry và xác nhận.

**Không đồng nhất backpressure với một bộ đệm vô hạn.** Bộ đệm làm chậm thời điểm gặp vấn đề; nếu đầu vào lâu dài nhanh hơn đầu ra, bộ đệm hữu hạn cuối cùng vẫn đầy.

### Tính công bằng và thứ tự

Một scheduler có thể ưu tiên node vừa đủ dữ liệu, node quan trọng, hoặc node có output đang đợi lâu. Quyết định đó tác động **latency** và mức công bằng. Không nên giả định rằng các node sẵn sàng sẽ được chạy theo đúng thứ tự trên sơ đồ, hoặc sự kiện đến trước sẽ hoàn tất trước khi có xử lý song song.

Nếu tính thứ tự quan trọng, hãy quy định phạm vi bảo đảm: theo **một subscription**, **một khóa (partition)**, hay **toàn hệ thống**. Thứ tự trên hai nhánh song song thường không đồng bộ tự nhiên.

## 7. Một kết quả trong Java: `CompletableFuture`

Với workflow mà mỗi công đoạn tạo ra **một kết quả cuối cùng**, `CompletableFuture<T>` là cách biểu diễn gọn phụ thuộc dữ liệu:

- `thenApply(f)`: khi có `T` thành công thì tính `R`.
- `thenCompose(f)`: từ `T` khởi tạo công việc bất đồng bộ trả `CompletableFuture<R>`, rồi nối thành `CompletableFuture<R>`.
- `thenCombine(other, f)`: chờ hai future thành công, sau đó ghép kết quả.
- `allOf(...)`: tạo barrier chờ tất cả future hoàn thành, nhưng bản thân nó trả `CompletableFuture<Void>`.
- `exceptionally(...)`, `handle(...)`: xử lý nhánh thất bại hoặc kết quả tổng quát.

Một future hoàn thành tối đa một lần (bình thường, lỗi hoặc hủy). **Đăng ký nhiều stage phụ thuộc vào cùng future không tiêu thụ mất giá trị gốc**; mỗi stage có thể nhận cùng kết quả logic.

### Ví dụ Java 17: input và output của một pipeline

```java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;

public class FutureExecution {
    record Order(String id, int quantity) {}
    record Price(String orderId, long amountInCents) {}
    record Risk(String orderId, boolean needsReview) {}
    record Decision(String orderId, long amountInCents,
                    boolean needsReview) {}

    public static void main(String[] args) {
        ExecutorService executor = Executors.newFixedThreadPool(3);
        try {
            // Source phát một Order khi công việc nguồn hoàn thành.
            CompletableFuture<Order> source = CompletableFuture.supplyAsync(
                () -> new Order("A42", 3), executor
            );

            // Validate tiêu thụ logic một Order, phát Order hợp lệ.
            CompletableFuture<Order> validated = source.thenApply(order -> {
                if (order.quantity() <= 0) {
                    throw new IllegalArgumentException("Quantity must be > 0");
                }
                return order;
            });

            // Hai node cùng đọc output của validated (fan-out).
            CompletableFuture<Price> price = validated.thenApplyAsync(
                order -> new Price(order.id(), order.quantity() * 1500L),
                executor
            );
            CompletableFuture<Risk> risk = validated.thenApplyAsync(
                order -> new Risk(order.id(), order.quantity() > 10),
                executor
            );

            // Join chỉ chạy khi cả hai future thành công.
            CompletableFuture<Decision> decision = price.thenCombine(
                risk,
                (p, r) -> {
                    if (!p.orderId().equals(r.orderId())) {
                        throw new IllegalStateException("Mismatched orderId");
                    }
                    return new Decision(p.orderId(),
                        p.amountInCents(), r.needsReview());
                }
            );

            System.out.println(
                decision.orTimeout(5, TimeUnit.SECONDS).join()
            );
        } finally {
            executor.shutdown();
        }
    }
}
```

Kết quả ví dụ:

```text
Decision[orderId=A42, amountInCents=4500, needsReview=false]
```

**Diễn giải theo cổng:** `source` có output `Order`; `validated` nhận `Order` và tạo `Order` đã kiểm tra; hai nhánh phát `Price` và `Risk`; `decision` có hai input logic và chỉ phát một `Decision` sau khi đủ cả hai. Trường `orderId` được kiểm tra để thể hiện quy tắc tương quan khi ghép.

**Ngữ nghĩa quan trọng:**

- Nếu `validated` kết thúc lỗi, các stage phụ thuộc tính giá/rủi ro không thực hiện hàm xử lý thành công; lỗi có thể lan đến future cuối.
- `orTimeout` làm future liên quan hoàn thành lỗi khi quá hạn, nhưng **không tự bảo đảm dừng thread hay I/O nền**.
- `thenApplyAsync` gửi công việc vào executor; `thenApply` có thể được chạy bởi thread hoàn thành future trước đó. Phụ thuộc đồ thị không đồng nghĩa lịch CPU cố định.
- `CompletableFuture` tự nó không cung cấp demand/backpressure cho chuỗi hàng triệu đơn đồng thời. Muốn giới hạn mức tải, cần giới hạn task in-flight, hàng đợi và tài nguyên executor.

## 8. Luồng sự kiện trong Java: Reactive Streams và `Flow`

Đối với pipeline tiêu thụ và phát **liên tục**, Java chuẩn hóa giao thức Reactive Streams qua:

| API | Vai trò |
| --- | --- |
| `Flow.Publisher<T>` | Đầu phát luồng phần tử `T` |
| `Flow.Subscriber<T>` | Đầu tiêu thụ phần tử `T` |
| `Flow.Subscription` | Kết nối có `request(n)` và `cancel()` |
| `Flow.Processor<T,R>` | Node vừa tiêu thụ `T`, vừa phát `R` |

Một subscriber nhận `onSubscribe(subscription)` trước, rồi gọi `request(n)` để công bố **demand**. Publisher chỉ được gửi `onNext` phù hợp với demand còn lại; `request(n)` là yêu cầu cho **thêm n** phần tử, không phải lệnh bắt đầu lại từ token đầu tiên. Gọi `request` với `n ≤ 0` vi phạm giao thức và gây tín hiệu lỗi. `onError` hoặc `onComplete` là tín hiệu kết thúc subscription; sau đó không còn `onNext` hợp lệ.

```mermaid
sequenceDiagram
    participant P as Publisher
    participant S as Subscriber
    P->>S: onSubscribe(subscription)
    S->>P: request(2)
    P->>S: onNext(x1)
    P->>S: onNext(x2)
    Note over P: Đợi demand mới trước khi phát tiếp
    S->>P: request(1)
    P->>S: onNext(x3)
    P->>S: onComplete()
```

### Ví dụ Java 17: node thực sự nhận và phát bằng `Flow.Processor`

Ví dụ này có một cổng vào kiểu `Integer`, biến đổi mỗi số thành gấp đôi và phát qua cổng ra kiểu `Integer`. Node xử lý yêu cầu thêm một phần tử sau khi đã chuyển phần tử hiện tại tới publisher downstream. Đầu nhận cuối cũng yêu cầu từng phần tử.

```java
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.Flow;
import java.util.concurrent.SubmissionPublisher;
import java.util.concurrent.TimeUnit;

public class FlowExecution {
    static class DoubleStage extends SubmissionPublisher<Integer>
            implements Flow.Processor<Integer, Integer> {
        private Flow.Subscription upstream;

        @Override
        public void onSubscribe(Flow.Subscription subscription) {
            upstream = subscription;
            upstream.request(1);
        }

        @Override
        public void onNext(Integer value) {
            try {
                submit(Math.multiplyExact(value, 2));
                upstream.request(1);
            } catch (Throwable failure) {
                upstream.cancel();
                closeExceptionally(failure);
            }
        }

        @Override
        public void onError(Throwable failure) {
            closeExceptionally(failure);
        }

        @Override
        public void onComplete() {
            close();
        }
    }

    public static void main(String[] args) throws InterruptedException {
        CountDownLatch finished = new CountDownLatch(1);

        try (SubmissionPublisher<Integer> source =
                    new SubmissionPublisher<>();
             DoubleStage stage = new DoubleStage()) {

            stage.subscribe(new Flow.Subscriber<Integer>() {
                private Flow.Subscription subscription;

                @Override
                public void onSubscribe(Flow.Subscription s) {
                    subscription = s;
                    s.request(1);
                }

                @Override
                public void onNext(Integer value) {
                    System.out.println("Output: " + value);
                    subscription.request(1);
                }

                @Override
                public void onError(Throwable failure) {
                    failure.printStackTrace();
                    finished.countDown();
                }

                @Override
                public void onComplete() {
                    finished.countDown();
                }
            });

            source.subscribe(stage);
            source.submit(1);
            source.submit(2);
            source.submit(3);
            source.close();

            if (!finished.await(5, TimeUnit.SECONDS)) {
                throw new IllegalStateException("Stream did not finish");
            }
        }
    }
}
```

Kết quả kỳ vọng:

```text
Output: 2
Output: 4
Output: 6
```

`DoubleStage` nhận ba token `1, 2, 3` và lần lượt công bố `2, 4, 6`. Với một subscription, các lệnh gọi tới subscriber được tuần tự hóa theo giao thức; việc có nhiều luồng hoặc nhiều subscriber vẫn đòi hỏi xem xét thứ tự và trạng thái chia sẻ.

**Giới hạn của ví dụ:** `SubmissionPublisher` dùng bộ đệm hữu hạn và `submit` có thể chờ khi bộ đệm đầy; nó không phải engine xử lý phân tán có checkpoint, và chiến lược yêu cầu `request(1)` chủ yếu để thấy rõ cơ chế demand. Production code nên xử lý shutdown, hủy, timeout, lỗi downstream, giới hạn concurrency và quan sát buffer phù hợp. Java `Flow` là bộ giao diện nền; các toán tử `zip`, `window`, `flatMap` hay keyed join thường cần thư viện/engine khác với ngữ nghĩa cụ thể.

## 9. Khi nào một token được coi là đã xử lý xong?

Với xử lý trong RAM, node có thể xem token là “xong” khi hàm xử lý trả về. Với pipeline phân tán hoặc có side effect, cần phân biệt ít nhất ba trạng thái:

1. **Received:** node/worker đã nhận token, nhưng chưa chắc xử lý thành công.
2. **Processed:** nghiệp vụ xử lý token thành công, có thể đã tạo output.
3. **Acknowledged/committed:** hệ thống đã ghi nhận tiến trình hoặc xác nhận để nguồn không phải phát lại theo chính sách.

```text
message nhận
  → xử lý logic
  → ghi output / thực thi side effect
  → commit tiến trình hoặc ack
```

Thứ tự thực tế có thể thay đổi theo engine. Nếu ack **trước** khi xử lý bền vững rồi worker chết, bản ghi có thể bị mất. Nếu xử lý thành công nhưng worker chết **trước ack**, bản ghi có thể bị phát lại. Do đó, “đã nhận đầu vào” không tự động đồng nghĩa “output đã tồn tại chính xác một lần”.

### Bảo đảm xử lý và phát lại

- **At-most-once:** cố tránh xử lý trùng, nhưng có thể mất thông điệp khi lỗi.
- **At-least-once:** ưu tiên không mất dữ liệu đã được chấp nhận theo hợp đồng, nhưng có thể xử lý lại; side effect cần idempotency.
- **Exactly-once:** chỉ có ý nghĩa trong phạm vi bảo đảm được công bố, thường cần phối hợp checkpoint, trạng thái, nguồn và sink/transaction; không phải kết quả mặc định của một queue.

Ví dụ xử lý đơn hàng, hãy dùng `orderId` hoặc `idempotencyKey` để khi cùng sự kiện được phát lại, tác vụ ghi quyết định không vô tình tạo hai đơn hoặc trừ tiền hai lần.

### Lỗi, kết thúc và hủy

Một node có thể phát các luồng điều khiển khác với dữ liệu nghiệp vụ:

| Tình huống | Điều cần mô tả |
| --- | --- |
| Dữ liệu không hợp lệ | Bỏ có giải trình, phát vào error port, hay làm lỗi toàn pipeline? |
| Lỗi tạm thời của I/O | Retry bao lần, backoff thế nào, xử lý token đã nhận ra sao? |
| Timeout khi chờ input | Fail, dùng mặc định hay gửi bản ghi vào nhánh late/timeout? |
| Source hoàn tất | Khi nào node ghép dọn các token còn chờ? |
| Consumer hủy | Giải phóng subscription, buffer, trạng thái và tác vụ nền ra sao? |
| Output đã phát một phần rồi lỗi | Có bù trừ, deduplicate hoặc cho phép kết quả từng phần không? |

Riêng Reactive Streams, `onError` và `onComplete` là tín hiệu terminal của subscription. Riêng `CompletableFuture`, giá trị hoàn thành lỗi có thể được quan sát bằng `handle`, `exceptionally` hoặc gây `CompletionException` khi gọi `join()`. Hai cơ chế này không nên bị xem là một API lỗi chung.

## 10. Thứ tự, song song và trạng thái nội bộ

### Xử lý tuần tự và xử lý đồng thời

Hai firing của cùng một actor có thể là:

- **Tuần tự:** firing sau bắt đầu khi firing trước đã xử lý xong, tiện khi actor giữ state biến đổi.
- **Đồng thời:** nhiều firing đang in-flight, tăng throughput nhưng cần quản lý race condition, thứ tự hoàn thành và giới hạn tài nguyên.
- **Theo partition/key:** các sự kiện cùng `orderId` xử lý tuần tự, những `orderId` khác nhau có thể song song.

Chẳng hạn hai sự kiện `Deposit(100)` và `Withdraw(80)` có thể cùng đọc balance=0 nếu state chung không được đồng bộ; kết quả có thể sai. Một node stateful cần chính sách nhất quán state (single-threaded actor, partition theo key, khóa, transaction hoặc cơ chế khác).

### Event time và processing time

Một event có thể được tạo ở thời điểm `t_event` nhưng chỉ tới node ở thời điểm `t_process`. Khi một node nhận các sự kiện theo cửa sổ, phải biết cửa sổ dựa trên **thời gian sự kiện** hay **thời gian xử lý**. Nếu event đến muộn, có thể chờ watermark, cập nhật kết quả trước đó, hoặc gửi luồng late-event. Quy tắc phát output khi cửa sổ đóng là một phần ngữ nghĩa thực thi.

### Chu trình và token khởi tạo

```mermaid
flowchart LR
    X["Update state"] -->|"state mới"| Y["Evaluate"]
    Y -->|"feedback"| X
```

Nếu cả `Update state` và `Evaluate` đều đợi token từ node còn lại, mà không có **token khởi tạo**, bộ lập lịch có thể không chọn được node nào. Với vòng phản hồi, cần xác định state/seed token ban đầu, delay, điều kiện dừng và cách giới hạn số lần lặp. Một số framework chỉ cho đồ thị có hướng không chu trình (DAG), số khác cho phép feedback có ràng buộc.

## 11. Kiểm tra một pipeline bằng kịch bản tiêu thụ/phát

Xét hệ thống:

```text
OrderSource --Order--> Validate --Order--> Price  --Price--┐
                                \--> Risk   --Risk---┤ Join --> Sink
                                                         (theo orderId)
```

Trước khi triển khai, hãy ghi hợp đồng của từng chặng:

| Node | Input/firing | Output/firing thành công | Điều kiện lỗi/kết thúc |
| --- | --- | --- | --- |
| `OrderSource` | Trigger từ nguồn | 1 `Order` | Source đóng hoặc mất kết nối |
| `Validate` | 1 `Order` | 1 `ValidatedOrder` hoặc cổng lỗi | Kiểm tra nghiệp vụ thất bại |
| `Price` | 1 `ValidatedOrder` | 1 `Price` | Giá không tính được |
| `Risk` | 1 `ValidatedOrder` | 1 `Risk` | I/O timeout hoặc service lỗi |
| `Join` | `Price` + `Risk` cùng `orderId` | 1 `Decision` | Quá hạn hoặc thiếu một nhánh |
| `Sink` | 1 `Decision` | Không phát dữ liệu, có ack/trạng thái | Ghi DB thất bại |

Một bộ kịch bản thử nghiệm có giá trị:

1. **Bình thường:** đơn A42 đi qua cả hai nhánh, tạo một decision đúng khóa.
2. **Đến ngược thứ tự:** kết quả Risk tới trước Price; Join vẫn ghép đúng.
3. **Đến đồng thời nhiều khóa:** Price(A42), Risk(B51), Price(B51), Risk(A42); tuyệt đối không ghép sai cặp.
4. **Thiếu kết quả:** Risk(A42) không đến; timer/timeout dọn trạng thái chờ và phát thông tin lỗi.
5. **Quá tải:** nguồn nhanh hơn `Price`; kiểm chứng buffer có giới hạn, demand hoặc giới hạn in-flight.
6. **Retry trùng:** Sink nhận lại `Decision(A42)`; ghi idempotent.
7. **Tác vụ bị hủy:** giải phóng tài nguyên, không sinh output mới trái với hợp đồng.
8. **Kết thúc luồng:** xác định số bản ghi chưa ghép, không treo chờ vô hạn.

### Những chỉ số nên quan sát

Theo dõi **tokens received/consumed/emitted** trên từng cổng; **queue depth**, **in-flight firings**, tốc độ input/output, thời gian chờ dữ liệu, processing latency, số lỗi/timeout/retry, các token bị drop và số bản ghi đang chờ join. Truyền `traceId`/`orderId` giúp đối chiếu một input với nhiều output hoặc giải thích tại sao một output không xuất hiện.

## 12. Những nhầm lẫn thường gặp

| Nhầm lẫn | Vì sao sai | Cách hiểu đúng |
| --- | --- | --- |
| Có một token đầu vào thì node chắc chắn chạy | Có thể cần thêm cổng, guard hoặc tài nguyên | Viết rõ firing rule |
| Tiêu thụ nghĩa là xóa dữ liệu ở mọi framework | Future có thể được nhiều stage quan sát | Consumption là ngữ nghĩa của từng runtime |
| Một input luôn tạo đúng một output | Filter, flatMap, batch, sink có cardinality khác | Quy định số token vào/ra mỗi firing |
| Fan-out đồng nghĩa chia đều token | Broadcast và partition có kết quả khác nhau | Quy định cách phân phối |
| Có queue là đã giải quyết quá tải | Queue hữu hạn sẽ đầy nếu tốc độ vào cao hơn ra | Backpressure và giới hạn in-flight |
| Output đã phát nghĩa là xử lý bền vững | Có thể xảy ra crash trước commit hoặc ack | Xác định ranh giới durability/ack |
| Lập lịch song song luôn giữ thứ tự | Tác vụ có thể hoàn tất đảo thứ tự | Chọn ordering guarantee theo key |
| `CompletableFuture` đã có backpressure | Future biểu diễn kết quả, không tự điều khiển nguồn liên tục | Bổ sung giới hạn concurrency |
| `Flow.request(1)` là đã xử lý xong nghiệp vụ | Demand chỉ nói subscriber sẵn sàng nhận thêm | Phân biệt demand, xử lý và commit |

## 13. Tự luyện tập

**Bài 1 — Đếm token.** Node A phát 2 token mỗi firing; node B nhận 4 token và phát 1 token; node C nhận 1 token. Từ trạng thái buffer rỗng, cần bao nhiêu firing A để B chạy lần đầu, và một chu kỳ tối thiểu gồm bao nhiêu firing mỗi node?

*Gợi ý đáp án:* A cần chạy **2 lần** để có 4 token; B chạy **1 lần**, C chạy **1 lần**. Một chu kỳ cân bằng có vector `(2, 1, 1)`.

**Bài 2 — Chọn quy tắc nhận.** Một node cập nhật dashboard khi **bất kỳ** luồng nhiệt độ hoặc độ ẩm có giá trị mới, dùng giá trị gần nhất của cả hai luồng. Chọn keyed join, `zip`, `merge` hay `combineLatest`?

*Gợi ý đáp án:* `combineLatest`, sau khi cả hai luồng đã cung cấp ít nhất một giá trị. Keyed join dùng khi cần bản ghi cùng khóa, `zip` ghép theo cặp tuần tự, `merge` chỉ trộn các sự kiện.

**Bài 3 — Độ tăng backlog.** Nguồn tạo 320 token/giây, node đích chỉ xử lý 250 token/giây. Sau 30 giây backlog tăng bao nhiêu nếu không drop, không throttle và tốc độ không đổi?

*Gợi ý đáp án:* `(320 - 250) × 30 = 2.100` token. Cần điều tiết nguồn, tăng công suất, hoặc có bộ đệm hữu hạn và quy tắc khi đầy.

**Bài 4 — CompletableFuture.** Hàm `fetchDetails(Order)` trả `CompletableFuture<Details>`. Nếu `orderFuture` có kiểu `CompletableFuture<Order>`, dùng `thenApply` hay `thenCompose` để được `CompletableFuture<Details>`?

```java
CompletableFuture<Details> details =
    orderFuture.thenCompose(this::fetchDetails);
```

*Giải thích:* `thenCompose` làm phẳng một tác vụ bất đồng bộ. Dùng `thenApply` ở đây sẽ tạo `CompletableFuture<CompletableFuture<Details>>`.

**Bài 5 — Dữ liệu trùng.** Worker lưu thành công `Decision(A42)` vào DB, nhưng crash trước khi gửi ack. Message broker phát lại A42. Hãy nêu một cách ngăn ghi trùng.

*Gợi ý đáp án:* Dùng khóa idempotency ổn định, chẳng hạn `orderId=A42` với unique constraint hoặc upsert/transaction phù hợp; khi nhận lại sự kiện có thể xác định kết quả đã được ghi.

## Ghi nhớ

**Ngữ nghĩa thực thi của dataflow nằm ở điều kiện kích hoạt, cách tiêu thụ token và cách phát token đầu ra.** Với SDF, tốc độ vào/ra cố định cho phép tính lịch và dung lượng buffer; với dataflow động và Reactive Streams, cần thêm quy tắc cardinality, ghép sự kiện, demand và backpressure. `CompletableFuture` mô hình hóa tốt quan hệ phụ thuộc của kết quả một lần, còn `Flow` thể hiện giao thức tiêu thụ/phát liên tục. Để một pipeline chạy đúng khi song song hoặc phân tán, luôn xác định rõ khóa tương quan, thứ tự, trạng thái, lỗi, xác nhận xử lý và chính sách quá tải.
