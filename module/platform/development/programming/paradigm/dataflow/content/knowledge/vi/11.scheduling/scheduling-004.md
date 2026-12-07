# Chạy song song các nhánh độc lập

Trong lập trình **dataflow**, một đồ thị mô tả các tác vụ và quan hệ phụ thuộc dữ liệu giữa chúng. Khi một nút có nhiều nhánh đầu ra, một số nhánh có thể xử lý cùng lúc nếu chúng **không cần kết quả của nhau** và không tranh chấp trạng thái hoặc tài nguyên theo cách làm thay đổi kết quả. Khả năng này được gọi là **song song ở các nhánh độc lập** (*parallel execution of independent branches*).

Ví dụ, khi tạo báo giá đơn hàng, hệ thống có thể kiểm tra tồn kho và tính giá bán từ cùng một yêu cầu. Hai phép tính không phụ thuộc nhau nên có thể bắt đầu cùng lúc; bước tạo báo giá cuối cùng chỉ cần chờ cả hai kết quả. Đây là mẫu **fork/join** thường gặp trong đồ thị dataflow.

Tuy nhiên, hai nhánh độc lập về dữ liệu chưa chắc luôn chạy đồng thời: scheduler còn cần worker rảnh, tài nguyên phù hợp và chính sách giới hạn concurrency. Ngược lại, nếu hai nhánh dùng chung trạng thái có thể thay đổi, phụ thuộc thứ tự hoặc cùng chiếm một tài nguyên độc quyền, chúng cần đồng bộ hoặc được lập lịch phù hợp.

Bài này thuộc chương **Lập lịch** của module `DATAFLOW_PROGRAMMING`. Chúng ta sẽ phân tích dependency graph, điều kiện sẵn sàng, fork/join, critical path, executor/thread pool, tranh chấp tài nguyên, thứ tự kết quả, lỗi và hủy; sau đó hiện thực một đồ thị nhỏ bằng Java `CompletableFuture`.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Nhận diện các nhánh thực sự độc lập trong một đồ thị phụ thuộc dữ liệu.
2. Phân biệt **concurrency** (có nhiều công việc đang tiến triển xen kẽ) với **parallelism** (nhiều công việc thực sự chạy cùng thời điểm).
3. Giải thích cách scheduler xác định nút sẵn sàng và vì sao nút join phải đợi đủ dependency.
4. Ước lượng thời gian hoàn thành bằng critical path và nhận diện nhánh chậm nhất.
5. Chọn executor và giới hạn concurrency phù hợp với loại công việc.
6. Xử lý ordering, shared state, lỗi và cancellation khi các nhánh chạy đồng thời.
7. Dùng `CompletableFuture` để biểu diễn fork/join và hiểu giới hạn khi mở rộng sang luồng nhiều phần tử.

## 1. Dependency graph và nhánh độc lập

Một đồ thị tác vụ thường được mô hình hóa bằng DAG (*directed acyclic graph*) khi không có vòng phụ thuộc trong phạm vi công việc đang xét. Mỗi nút là một tác vụ; cạnh `A → B` nghĩa là `B` cần dữ liệu hoặc kết quả do `A` tạo ra.

```mermaid
flowchart LR
    I["Yêu cầu báo giá"] --> V["Kiểm tra đầu vào"]
    V --> S["Kiểm tra tồn kho"]
    V --> P["Tính giá và chiết khấu"]
    S --> J["Ghép kết quả"]
    P --> J
    J --> O["Tạo báo giá"]
```

Sau khi `Kiểm tra đầu vào` hoàn tất, `Kiểm tra tồn kho` và `Tính giá và chiết khấu` đều có đủ dữ liệu để bắt đầu. Hai nhánh không cần kết quả của nhau, vì vậy **có thể chạy song song**. Nút `Ghép kết quả` phụ thuộc cả hai nhánh nên chỉ sẵn sàng khi cả hai đã hoàn thành bình thường và cung cấp dữ liệu theo hợp đồng.

### Điều kiện để hai nhánh được xem là độc lập

Hai nhánh `A` và `B` có thể chạy đồng thời an toàn khi thỏa các điều kiện phù hợp sau:

- **Không có dependency dữ liệu chéo:** `A` không cần output của `B` và ngược lại.
- **Input chung được đọc an toàn:** nếu cả hai cùng đọc một đối tượng, dữ liệu đó bất biến hoặc có cơ chế đồng bộ phù hợp.
- **Không có xung đột ghi:** hai nhánh không cùng cập nhật một trạng thái mutable theo cách phụ thuộc thứ tự.
- **Tài nguyên được quản lý:** nếu cùng dùng connection pool, GPU, file hoặc giới hạn API, mức concurrency không vượt khả năng phục vụ.
- **Tác dụng phụ có ngữ nghĩa rõ:** việc chạy đồng thời không làm thay đổi kết quả nghiệp vụ hoặc tạo side effect trùng ngoài dự kiến.

Chỉ nhìn thấy hai mũi tên đi ra từ một nút chưa đủ kết luận chúng độc lập. Ví dụ, hai nhánh cùng ghi vào một biến `total` mà không đồng bộ có thể mất cập nhật; hai nhánh cùng gọi một API giới hạn một request tại một thời điểm có thể cần semaphore hoặc hàng đợi.

### Dependency khác với thứ tự thời gian

Nếu `A` và `B` độc lập, đồ thị không yêu cầu `A` phải chạy trước `B`. Scheduler có thể chạy `B` trước, `A` trước hoặc xen kẽ chúng. Điều cần giữ là các ràng buộc thật sự có trong đồ thị: `J` không được chạy trước khi nhận đủ kết quả từ `A` và `B`.

Thứ tự hoàn tất cũng có thể khác thứ tự bắt đầu. Nhánh tồn kho có thể mất 40 ms, nhánh giá mất 15 ms; nhánh giá hoàn thành trước dù bắt đầu cùng lúc. Nếu kết quả cuối cùng cần cả hai, `Join` phải ghép theo đúng yêu cầu, không dựa vào nhánh nào về trước.

## 2. Fork/join và điều kiện sẵn sàng

**Fork** là điểm tách một luồng công việc thành nhiều nhánh độc lập. **Join** là điểm phối hợp kết quả từ nhiều nhánh để tiếp tục xử lý. Đây là hai cấu trúc logic, không bắt buộc tương ứng với thao tác tạo thread hay một loại queue cụ thể.

```mermaid
flowchart TD
    A["Input đã xác thực"] --> F["Fork"]
    F --> B["Nhánh B: lấy tồn kho"]
    F --> C["Nhánh C: tính giá"]
    B --> J{"Cả B và C đã xong?"}
    C --> J
    J -->|"Có"| D["Join: tạo báo giá"]
    J -->|"Chưa"| W["Chờ dependency còn lại"]
```

Trong mô hình scheduler theo dependency, một nút thường được xem là **ready** khi:

1. Tất cả dependency bắt buộc đã cung cấp dữ liệu hoặc tín hiệu hoàn tất cần thiết.
2. Điều kiện nghiệp vụ của nút đã thỏa.

Hai điều kiện trên nói về **khả năng thực thi theo dữ liệu**. Sau khi ready, nút còn phải chờ scheduler cấp worker và tài nguyên phù hợp; vì vậy một nút ready vẫn có thể nằm trong hàng đợi khi worker bận hoặc giới hạn concurrency đã đạt.

### Join chờ điều gì?

Với hai nhánh `inventory` và `pricing`, join cần cả hai kết quả tương ứng cùng một yêu cầu báo giá. Nếu xử lý nhiều yêu cầu đồng thời, không được ghép kết quả đầu tiên của nhánh này với kết quả đầu tiên của nhánh kia một cách tùy tiện. Mỗi cặp cần có khóa tương quan như `requestId` hoặc nằm trong cùng một cấu trúc future/composite đã giữ quan hệ dependency.

Nếu một nhánh thất bại, join phải tuân theo chính sách lỗi: fail toàn bộ báo giá, dùng kết quả dự phòng nếu hợp đồng cho phép, hoặc trả trạng thái một phần. **Không nên coi “nhánh chưa có kết quả” là “nhánh trả về giá trị mặc định”** nếu điều đó làm thay đổi ý nghĩa nghiệp vụ.

## 3. Concurrency và parallelism

Hai thuật ngữ này liên quan nhưng không đồng nghĩa:

| Khái niệm | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Concurrency** | Nhiều công việc có thể đang tiến triển trong cùng khoảng thời gian; runtime xen kẽ chúng | Một thread xử lý luân phiên hai tác vụ I/O đang chờ. |
| **Parallelism** | Nhiều công việc thực sự thực thi cùng thời điểm trên các core/processor khác nhau | Hai thread chạy phép tính CPU độc lập trên hai core. |

Một graph có hai nhánh độc lập thể hiện **cơ hội concurrency**. Để có parallelism thực sự, cần tài nguyên thực thi đồng thời và scheduler phân phối các nhánh đến tài nguyên đó. Nếu executor chỉ có một worker, hai nhánh có thể được thực thi lần lượt dù không có dependency giữa chúng.

### Độ rộng của DAG và giới hạn song song

Ở một thời điểm, số nút ready tạo ra một mức song song tiềm năng. Nếu có 8 nhánh độc lập nhưng chỉ có 4 worker, tối đa 4 nhánh có thể chạy đồng thời trên executor đó. Khi một nhánh xong, worker có thể nhận nhánh đang chờ tiếp theo.

Mức song song còn bị giới hạn bởi:

- Số core và loại executor.
- Dependency giữa các firing.
- Số connection hoặc quota của dịch vụ ngoài.
- Dung lượng bộ nhớ và số tác vụ đang giữ payload.
- Khả năng xử lý đồng thời an toàn của actor hoặc thư viện được gọi.

Tăng số thread vượt xa số core có thể hữu ích với I/O-bound workload vì nhiều thread có thể chờ I/O; nhưng với CPU-bound workload, quá nhiều thread có thể tăng context switching và tranh chấp cache mà không tăng throughput.

## 4. Critical path và thời gian hoàn thành

Khi có nhiều nhánh, thời gian hoàn thành toàn graph thường bị chi phối bởi **đường phụ thuộc dài nhất** (*critical path*). Với fork/join đơn giản gồm một bước chuẩn bị, hai nhánh độc lập và một bước ghép:

\[
T_{parallel} \approx T_{prepare} + \max(T_A,T_B) + T_{join}
\]

Nếu chạy tuần tự hai nhánh:

\[
T_{sequential} \approx T_{prepare} + T_A + T_B + T_{join}
\]

Giả sử xác thực đầu vào mất 10 ms, kiểm tra tồn kho mất 40 ms, tính giá mất 15 ms và tạo báo giá mất 5 ms:

| Cách chạy | Ước lượng thời gian |
| --- | ---: |
| Tuần tự: validate → inventory → pricing → join | `10 + 40 + 15 + 5 = 70 ms` |
| Song song: validate → (inventory ‖ pricing) → join | `10 + max(40, 15) + 5 = 55 ms` |

Mức cải thiện trong ví dụ là khoảng `70 / 55 ≈ 1,27` lần. Dù hai nhánh độc lập, nhánh tồn kho dài hơn vẫn quyết định thời điểm join hoàn tất. Tối ưu nhánh vốn đã nhanh có thể không cải thiện nhiều; giảm thời gian nhánh nằm trên critical path thường đem lại tác động lớn hơn.

### Critical path của DAG tổng quát

Với DAG có nhiều tầng, thời gian sớm nhất một nút có thể bắt đầu phụ thuộc thời điểm hoàn tất muộn nhất của các dependency:

\[
start(v)=\max_{u\in pred(v)} finish(u)
\]

\[
finish(v)=start(v)+duration(v)
\]

Các công thức trên giả định thời lượng nút đã biết, không xét tranh chấp tài nguyên và không có thời gian truyền dữ liệu riêng. Đường có tổng duration lớn nhất từ nguồn đến đích là critical path. Nếu thêm thời gian truyền qua edge, cần cộng cả communication cost vào mô hình.

### Vì sao thời gian thực tế dài hơn công thức lý tưởng?

- **Queueing delay:** nút ready nhưng phải đợi worker.
- **Resource contention:** hai nhánh cùng cần connection pool, disk hoặc CPU.
- **Communication:** dữ liệu phải serialize, copy hoặc truyền qua mạng.
- **Synchronization:** join, lock và barrier tạo thêm thời gian chờ.
- **Straggler:** một nhánh có độ trễ biến động lớn làm join phải đợi.

Vì thế critical path là công cụ suy luận và ước lượng, không phải SLA được bảo đảm nếu chưa đo các chi phí runtime.

## 5. Scheduler chọn nhánh ready như thế nào?

Một scheduler theo dependency thường duy trì tập nút đã sẵn sàng. Khi một nút hoàn thành, scheduler cập nhật dependency của các nút downstream; nút nào đã đủ dependency thì được đưa vào hàng đợi ready.

```mermaid
flowchart TD
    A["Một nút hoàn tất"] --> B["Cập nhật trạng thái dependency"]
    B --> C{"Nút downstream đã đủ dependency?"}
    C -->|"Chưa"| D["Tiếp tục chờ"]
    C -->|"Đủ"| E["Đưa vào ready queue"]
    E --> F{"Có worker và tài nguyên?"}
    F -->|"Chưa"| G["Xếp hàng / chờ tài nguyên"]
    F -->|"Có"| H["Gán worker và thực thi"]
    H --> A
```

Đối với graph tĩnh, scheduler có thể tính trước một phần thứ tự topo và phân công tài nguyên. Với graph tạo động trong lúc chạy, scheduler cập nhật tập ready theo dữ liệu mới. Các chính sách thường gặp gồm:

- **FIFO ready queue:** chạy nút ready theo thứ tự được đưa vào hàng đợi.
- **Priority scheduling:** ưu tiên nút có deadline, độ quan trọng hoặc critical path cao.
- **Work stealing:** worker rảnh lấy công việc từ hàng đợi của worker khác để cân bằng tải.
- **Resource-aware scheduling:** chỉ chọn nút khi loại worker hoặc tài nguyên yêu cầu sẵn sàng.

Một chính sách ưu tiên có thể giảm thời gian hoàn thành của graph quan trọng nhưng làm các graph khác bị đói tài nguyên nếu không có fairness. Work stealing giúp cân bằng lượng việc nhưng không tự giải quyết bottleneck ở dịch vụ ngoài hoặc shared state.

### Lập lịch tĩnh và động

| Cách lập lịch | Đặc điểm | Phù hợp khi |
| --- | --- | --- |
| **Static scheduling** | Xác định thứ tự/processor assignment trước khi chạy | DAG và thời gian/rate tương đối ổn định; môi trường nhúng hoặc xử lý tín hiệu. |
| **Dynamic scheduling** | Chọn nút ready theo trạng thái runtime | Độ trễ nhánh biến động, dữ liệu đến động hoặc tải thay đổi. |
| **Hybrid** | Lập lịch trước phần cấu trúc ổn định, điều chỉnh tại runtime | Có graph quen thuộc nhưng tài nguyên/tải vẫn biến động. |

Dù dùng cách nào, scheduler phải tôn trọng dependency. Một priority cao không cho phép chạy `Join` trước khi có đủ đầu vào.

## 6. Chọn executor và quản lý tài nguyên

Trong Java, `Executor` tách việc **nộp tác vụ** khỏi việc **thực thi tác vụ**. `ExecutorService` còn quản lý vòng đời và có thể giới hạn số worker. Chọn executor phù hợp giúp các nhánh độc lập thực sự có cơ hội chạy đồng thời mà không tạo quá nhiều thread.

| Loại công việc | Cách chọn thường gặp | Lưu ý |
| --- | --- | --- |
| CPU-bound: tính toán, nén, mã hóa | Pool có kích thước gần số core khả dụng | Thêm nhiều thread thường không tăng throughput nếu CPU đã bão hòa. |
| I/O-bound: gọi HTTP, đọc DB, file | Pool riêng có giới hạn hoặc mô hình async non-blocking | Đặt timeout, giới hạn concurrency và connection pool. |
| Công việc hỗn hợp CPU + I/O | Tách executor theo loại tài nguyên hoặc dùng API async tương ứng | Tránh để tác vụ blocking chiếm hết pool dành cho bước CPU. |
| Tác vụ ưu tiên cao/thấp khác nhau | Pool hoặc scheduler có chính sách ưu tiên rõ | Tránh starvation và kiểm soát fairness. |

`Executors.newFixedThreadPool(n)` giới hạn số thread nhưng mặc định dùng hàng đợi chờ không giới hạn. Nếu producer nộp việc nhanh hơn tốc độ xử lý, queue có thể tăng lớn. Với tải có thể tăng đột biến, cân nhắc `ThreadPoolExecutor` với bounded queue và `RejectedExecutionHandler` phù hợp, hoặc giới hạn số tác vụ đang bay (*in-flight tasks*) trước khi submit.

### Không để nhánh blocking chiếm hết worker

Một lỗi thường gặp là submit một tác vụ lên pool, rồi bên trong tác vụ đó gọi `join()` một future khác cũng cần cùng pool. Nếu mọi worker đều đang chờ các future con chưa được chạy, hệ thống có thể bị thread starvation hoặc deadlock do pool cạn worker.

Thay vì block worker để đợi dependency, hãy nối stage bằng `thenApply`, `thenCompose`, `thenCombine` hoặc API bất đồng bộ phù hợp. Nếu bắt buộc phải gọi API blocking, dùng executor dành riêng cho blocking I/O và đặt giới hạn tài nguyên.

### Tránh chia sẻ mutable state giữa các nhánh

Hai nhánh độc lập nên nhận input bất biến và trả kết quả riêng. Ví dụ, không nên để cả `inventory` và `pricing` cùng sửa một `HashMap` dùng chung nếu không có đồng bộ. Mẫu an toàn hơn là:

```text
input immutable
   ├── branch A -> InventoryResult
   └── branch B -> PriceResult
                    |
                  join
                    |
             Quote (new value)
```

Join tạo một kết quả mới từ hai giá trị đã hoàn tất. Cách này giảm race condition, đơn giản hóa kiểm thử và giúp retry từng nhánh dễ kiểm soát hơn.

## 7. Hiện thực fork/join bằng `CompletableFuture`

`CompletableFuture` phù hợp để mô tả một phép tính bất đồng bộ trả về một kết quả. Ta có thể nộp hai nhánh độc lập bằng `supplyAsync`, sau đó ghép bằng `thenCombineAsync`.

```mermaid
flowchart LR
    I["OrderRequest"] --> A["supplyAsync: inventory"]
    I --> B["supplyAsync: pricing"]
    A --> J["thenCombineAsync"]
    B --> J
    J --> O["Quote"]
```

Ví dụ Java 17 hoàn chỉnh:

```java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

public class IndependentBranchesDemo {
    record OrderRequest(String sku, int quantity) {}
    record InventoryResult(boolean available, int availableQuantity) {}
    record PriceResult(long unitPriceVnd, long discountVnd) {}
    record Quote(String sku, int quantity, long totalVnd) {}

    static InventoryResult checkInventory(OrderRequest request) {
        // Ví dụ tính toán cục bộ; thực tế có thể gọi dịch vụ tồn kho.
        return new InventoryResult(true, 12);
    }

    static PriceResult calculatePrice(OrderRequest request) {
        // Ví dụ tính giá độc lập với kết quả tồn kho.
        return new PriceResult(120_000L, 10_000L);
    }

    static Quote createQuote(OrderRequest request,
                             InventoryResult inventory,
                             PriceResult price) {
        if (!inventory.available() || inventory.availableQuantity() < request.quantity()) {
            throw new IllegalStateException("Insufficient inventory");
        }
        long gross = Math.multiplyExact((long) request.quantity(), price.unitPriceVnd());
        long total = Math.subtractExact(gross, price.discountVnd());
        if (total < 0) throw new IllegalStateException("Invalid discount");
        return new Quote(request.sku(), request.quantity(), total);
    }

    public static void main(String[] args) {
        ExecutorService pool = Executors.newFixedThreadPool(2);
        try {
            OrderRequest request = new OrderRequest("SKU-42", 2);

            // Hai tác vụ được nộp độc lập lên pool có hai worker.
            CompletableFuture<InventoryResult> inventory =
                    CompletableFuture.supplyAsync(
                            () -> checkInventory(request), pool);
            CompletableFuture<PriceResult> pricing =
                    CompletableFuture.supplyAsync(
                            () -> calculatePrice(request), pool);

            // Join chỉ chạy khi cả hai future hoàn tất bình thường.
            CompletableFuture<Quote> quote = inventory.thenCombineAsync(
                    pricing,
                    (stock, price) -> createQuote(request, stock, price),
                    pool);

            System.out.println(quote.join());
            // Quote[sku=SKU-42, quantity=2, totalVnd=230000]
        } finally {
            pool.shutdown();
        }
    }
}
```

Trong ví dụ, `request` là record bất biến nên hai nhánh có thể đọc chung. `supplyAsync` nộp mỗi phép tính vào executor; với hai worker và không có tranh chấp khác, hai nhánh có thể chạy cùng thời điểm. `thenCombineAsync` nhận kết quả của cả hai và tạo báo giá. `join()` ở thread `main` chờ kết quả cuối, không giữ một worker trong pool để chờ nhánh còn lại.

### Các API ghép thường dùng

| API | Vai trò | Khi nào dùng |
| --- | --- | --- |
| `thenApply(fn)` | Biến đổi kết quả của một future | Một dependency đầu vào, phép biến đổi đồng bộ ngắn. |
| `thenApplyAsync(fn, executor)` | Biến đổi kết quả trên executor chỉ định | Muốn tách stage khỏi thread hoàn tất dependency. |
| `thenCompose(fn)` | Nối một future được tạo từ kết quả trước, tránh `Future<Future<T>>` | Stage sau tự tạo tác vụ bất đồng bộ khác. |
| `thenCombine(other, fn)` | Ghép hai kết quả độc lập | Fork/join hai nhánh. |
| `thenCombineAsync(other, fn, executor)` | Ghép hai nhánh trên executor chỉ định | Muốn kiểm soát nơi chạy bước join. |
| `allOf(f1, f2, ...)` | Tạo future hoàn tất khi tất cả future đầu vào hoàn tất | Nhiều nhánh; cần lấy từng kết quả sau khi barrier hoàn tất. |

`CompletableFuture.allOf(...)` trả `CompletableFuture<Void>`, không tự gom kết quả thành danh sách. Sau khi `allOf(...).join()` hoàn tất, có thể gọi `join()` từng future để lấy giá trị; nếu một future hoàn tất lỗi, future tổng hợp cũng hoàn tất lỗi. Với hai nhánh có kiểu kết quả khác nhau, `thenCombine` thường diễn đạt hợp đồng join rõ hơn.

## 8. Thứ tự kết quả khi các nhánh hoàn tất khác nhau

Chạy song song có thể làm thứ tự hoàn tất khác thứ tự bắt đầu. Điều này không phải lỗi nếu hợp đồng cho phép kết quả về theo nhánh nào xong trước. Nhưng nếu consumer cần giữ thứ tự đầu vào, hệ thống phải lưu lại kết quả đến sớm và chờ các kết quả trước đó.

Ví dụ ba yêu cầu được submit theo thứ tự `R1`, `R2`, `R3`, nhưng thời gian hoàn tất là `R2`, `R3`, `R1`:

```text
Submit:       R1 -------- R2 -------- R3
Complete:                  R2   R3          R1
Output order:  R1, R2, R3   (nếu phải giữ thứ tự)
Completion:    R2, R3, R1   (nếu phát ngay khi hoàn tất)
```

Nếu giữ thứ tự, `R2` và `R3` phải được buffer trong khi đợi `R1`. Đây là **head-of-line blocking**: một tác vụ chậm có thể làm các kết quả nhanh hơn phía sau bị giữ lại. Nếu cho phép output ngoài thứ tự, mỗi kết quả cần mang `requestId` hoặc sequence number để consumer ghép đúng.

Với hai nhánh của cùng một yêu cầu, vấn đề tương quan thường được giải quyết bằng cách giữ hai future trong cùng một cấu trúc `thenCombine`. Với nhiều yêu cầu độc lập, cần xác định riêng chính sách output ordering: theo thứ tự đầu vào, theo thời điểm hoàn tất hay theo khóa nghiệp vụ.

## 9. Lỗi, timeout, retry và cancellation

Một nhánh có thể thất bại trong khi nhánh kia đã hoàn tất hoặc vẫn đang chạy. Join phải có chính sách cụ thể thay vì mặc định chờ vô hạn hoặc tự thay dữ liệu thiếu bằng giá trị mặc định.

| Tình huống | Hành vi cần hiểu | Chính sách có thể chọn |
| --- | --- | --- |
| Cả hai nhánh thành công | Join có đủ dữ liệu để tạo kết quả | Tiếp tục bước downstream. |
| Một nhánh hoàn tất lỗi | Future kết hợp có thể hoàn tất lỗi; nhánh còn lại có thể vẫn đang chạy | Fail toàn yêu cầu, dùng fallback được định nghĩa hoặc trả kết quả một phần. |
| Một nhánh quá chậm | Join chưa thể hoàn tất | Timeout, deadline hoặc trả trạng thái pending theo hợp đồng. |
| Retry một nhánh | Tác vụ có thể được thực hiện nhiều lần | Dùng idempotency key nếu có side effect. |
| Consumer hủy kết quả | Không còn nhu cầu nhận kết quả | Truyền cancellation khi API hỗ trợ; giải phóng tài nguyên đang giữ. |

### Cancellation không tự dừng mọi tác vụ

`CompletableFuture.cancel(...)` thay đổi trạng thái future theo API, nhưng không bảo đảm thread đang thực hiện phép tính lập tức dừng. Hủy future kết hợp cũng không tự động hủy mọi future con hoặc rollback side effect đã xảy ra. Nếu cần dừng công việc thật sự, tác vụ phải hợp tác với cancellation/interruption, kiểm tra trạng thái dừng và đóng tài nguyên phù hợp.

### Retry và tính idempotent

Nếu nhánh tồn kho chỉ đọc dữ liệu, retry thường ít rủi ro hơn nhánh trừ tồn kho hoặc ghi thanh toán. Với side effect, cùng một request có thể được gửi lại sau timeout dù lần đầu đã thành công ở hệ thống ngoài. Dùng `requestId`/idempotency key, transaction hoặc cơ chế deduplication để tránh cập nhật hai lần.

### Fallback phải là một phần của hợp đồng

Ví dụ, nếu dịch vụ giá khuyến mại tạm thời không sẵn sàng, hệ thống có thể dùng giá niêm yết **chỉ khi nghiệp vụ cho phép**. Không nên biến mọi lỗi thành `0`, `true` hoặc một kết quả mặc định để làm join hoàn tất; điều đó che giấu lỗi và có thể tạo quyết định sai.

## 10. Mở rộng sang Reactive Streams

`CompletableFuture<T>` biểu diễn một kết quả bất đồng bộ. Nếu cần xử lý một luồng nhiều phần tử, `Publisher<T>` và `Subscriber<T>` của Reactive Streams/Java `Flow` phù hợp hơn về mặt abstraction. Các thư viện như Reactor hoặc RxJava cung cấp toán tử để biến đổi, ghép và chạy song song các phần tử; API cụ thể và semantics ordering phụ thuộc thư viện.

Khi chạy song song trên stream, cần xác định:

- **Concurrency limit:** tối đa bao nhiêu phần tử/nhánh được xử lý cùng lúc.
- **Prefetch/buffer:** mỗi stage có thể yêu cầu trước và giữ bao nhiêu phần tử.
- **Ordering:** merge kết quả theo thứ tự input hay theo thứ tự hoàn tất.
- **Backpressure:** `request(n)` được truyền ngược và giới hạn lượng dữ liệu giao tới đâu.
- **Error policy:** một lỗi làm hủy toàn stream, được retry, hay được chuyển thành dữ liệu lỗi riêng.

`request(n)` biểu thị nhu cầu nhận tối đa `n` phần tử theo giao thức; nó không tự bảo đảm mọi operator bên trong chỉ có đúng `n` tác vụ đang chạy. Một operator parallel có thể prefetch hoặc tạo nhiều tác vụ nội bộ, nên cần cấu hình giới hạn concurrency và buffer của thư viện đang dùng.

### Giữ thứ tự hay ưu tiên throughput?

| Chiến lược | Hành vi | Đánh đổi |
| --- | --- | --- |
| **Ordered merge** | Phát kết quả theo thứ tự input | Có thể phải buffer kết quả nhanh phía sau một phần tử chậm. |
| **Unordered merge** | Phát ngay khi từng nhánh hoàn tất | Throughput/latency có thể tốt hơn; consumer phải ghép theo key hoặc chấp nhận thứ tự khác. |
| **Bounded parallelism** | Giới hạn số tác vụ đang chạy | Bảo vệ tài nguyên; một số nhánh phải chờ tới lượt. |
| **Unbounded fan-out** | Tạo tác vụ cho mọi phần tử ngay lập tức | Có thể tăng queue, memory và áp lực lên dịch vụ downstream. |

Không có một cấu hình tối ưu cho mọi workload. Với API bên ngoài có quota, concurrency nhỏ và timeout rõ thường quan trọng hơn việc chạy nhiều nhánh nhất có thể.

## 11. Những lỗi thiết kế thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Chạy song song hai nhánh có dependency ẩn | Đọc dữ liệu chưa sẵn sàng hoặc race condition | Vẽ đầy đủ dependency và shared state trước khi fork. |
| Dùng chung mutable object giữa các nhánh | Lost update, dữ liệu không nhất quán | Dùng input bất biến, output riêng và join tạo giá trị mới. |
| Tạo quá nhiều thread | Context switching, memory và scheduler overhead | Dùng executor có giới hạn phù hợp workload. |
| Dùng một pool cho mọi tác vụ blocking | Pool cạn worker, các stage khác không được chạy | Tách pool hoặc dùng API non-blocking. |
| Gọi `join()` bên trong worker để chờ future cùng pool | Thread starvation hoặc deadlock | Nối dependency bằng combinator bất đồng bộ. |
| Giả định nhánh hoàn tất theo thứ tự submit | Ghép nhầm kết quả hoặc sai thứ tự output | Dùng future composite, request key hoặc sequence number. |
| Retry side effect mà không idempotency | Ghi/trừ tiền/tồn kho nhiều lần | Dùng idempotency key và chính sách retry có giới hạn. |
| Không giới hạn số tác vụ đang bay | Queue và bộ nhớ tăng khi producer nhanh hơn consumer | Giới hạn concurrency, queue, demand và admission. |

## 12. Quy trình thiết kế và kiểm thử fork/join

Khi đưa song song vào một pipeline, có thể thực hiện theo trình tự:

1. **Vẽ dependency graph:** xác định dữ liệu đầu vào, nhánh, join và các side effect.
2. **Chứng minh tính độc lập:** kiểm tra dependency chéo, shared state, resource lock và thứ tự nghiệp vụ.
3. **Ước lượng critical path:** đo hoặc ước lượng duration từng nhánh; xác định nhánh chậm nhất.
4. **Chọn executor:** phân loại CPU-bound/I/O-bound, số worker, queue capacity và timeout.
5. **Định nghĩa join:** quy tắc ghép, ordering, fallback, lỗi và cancellation.
6. **Đặt giới hạn tải:** concurrency, số tác vụ in-flight, buffer, connection pool và quota dịch vụ ngoài.
7. **Đo khi chạy:** queue wait, task duration, branch skew, join wait, failure rate và memory.

### Các ca kiểm thử nên có

- Hai nhánh hoàn tất gần như cùng lúc.
- Một nhánh nhanh, một nhánh chậm; join chỉ hoàn tất sau nhánh chậm.
- Một nhánh lỗi; xác minh kết quả tổng hợp và hành vi của nhánh còn lại.
- Cả hai nhánh cùng đọc input; xác minh input không bị thay đổi ngoài ý muốn.
- Nhiều request chạy đồng thời; xác minh kết quả được ghép đúng `requestId`.
- Pool hết worker hoặc queue đầy; xác minh admission/rejection policy.
- Consumer hủy request; xác minh tác vụ và tài nguyên có phản ứng theo chính sách.
- Retry một nhánh có side effect; xác minh idempotency.

### Metrics hữu ích

| Metric | Ý nghĩa |
| --- | --- |
| `branch_task_duration_seconds{branch}` | Thời gian chạy từng nhánh. |
| `branch_queue_wait_seconds{branch}` | Thời gian task ready nhưng chưa được cấp worker. |
| `join_wait_seconds` | Thời gian join chờ dependency cuối cùng. |
| `in_flight_tasks{executor}` | Số tác vụ đang chạy hoặc đang chờ theo định nghĩa metric. |
| `executor_queue_depth{executor}` | Số tác vụ chờ trong executor queue. |
| `branch_failures_total{branch,reason}` | Lỗi theo nhánh và nhóm nguyên nhân. |

Giữ label ở tập giá trị hữu hạn như tên executor, tên nhánh và mã lỗi chuẩn hóa. Không dùng `requestId` làm label metrics vì cardinality sẽ tăng theo từng request.

## 13. Bài tập tự kiểm tra

**Câu 1.** Một graph có hai nhánh không phụ thuộc nhau, nhưng executor chỉ có một worker. Có thể nói hai nhánh chạy song song thực sự không?

**Đáp án:** **Không.** Chúng độc lập và có thể được lập lịch mà không vi phạm dependency, nhưng một worker chỉ thực thi một tác vụ tại một thời điểm. Đây là cơ hội concurrency, chưa phải parallelism thực sự.

**Câu 2.** Nhánh A mất 40 ms, nhánh B mất 15 ms; bước chuẩn bị mất 10 ms và join mất 5 ms. Thời gian lý tưởng khi chạy song song là bao nhiêu?

**Đáp án:** `10 + max(40, 15) + 5 = 55 ms`, giả định có đủ worker và không có tranh chấp/queueing đáng kể.

**Câu 3.** Vì sao join không nên ghép kết quả “đầu tiên” của hai queue khi có nhiều request chạy đồng thời?

**Đáp án:** Hai nhánh có thể hoàn tất theo thứ tự khác nhau. Phải ghép theo cùng `requestId` hoặc giữ dependency trong cùng cấu trúc future; ghép theo vị trí đến có thể trộn kết quả của hai request.

**Câu 4.** Một nhánh `CompletableFuture` bị lỗi. `thenCombine` có tạo báo giá từ kết quả thành công của nhánh còn lại không?

**Đáp án:** Không theo hành vi mặc định. Future kết hợp hoàn tất lỗi nếu một dependency lỗi; muốn fallback hoặc kết quả một phần phải định nghĩa rõ bằng các bước xử lý lỗi phù hợp.

**Câu 5.** Vì sao không nên gọi `join()` trong mọi worker của một fixed thread pool để đợi các future con cũng chạy trên pool đó?

**Đáp án:** Nếu mọi worker đều bị chặn chờ future con chưa có worker để chạy, pool có thể bị starvation/deadlock. Nên nối dependency bằng các combinator bất đồng bộ hoặc tách executor cho tác vụ blocking.

**Câu 6.** Consumer gọi `request(2)` trong Reactive Streams. Có thể kết luận toàn pipeline chỉ có tối đa hai tác vụ đang chạy không?

**Đáp án:** **Không.** `request(2)` giới hạn demand giao item theo giao thức, nhưng operator có thể prefetch hoặc có buffer/tác vụ nội bộ. Cần kiểm tra cấu hình concurrency và buffering của từng operator.

## Ghi nhớ

- **Nhánh độc lập** không phụ thuộc kết quả của nhau và không có xung đột trạng thái/tài nguyên làm thay đổi tính đúng đắn.
- **Fork** tạo cơ hội chạy nhiều nhánh; **join** chờ đủ dependency theo hợp đồng dữ liệu.
- **Concurrency khác parallelism:** graph có thể có nhiều công việc sẵn sàng nhưng số worker/core quyết định mức thực thi đồng thời.
- **Critical path** và nhánh chậm nhất thường chi phối thời gian hoàn thành của fork/join.
- **Executor và giới hạn concurrency** bảo vệ CPU, connection pool, queue và bộ nhớ; không nên tạo tác vụ vô hạn khi downstream chưa theo kịp.
- **Ordering, lỗi, timeout, retry và cancellation** phải được định nghĩa rõ, đặc biệt khi nhánh có side effect.
- `CompletableFuture` biểu diễn dependency giữa các kết quả bất đồng bộ; Reactive Streams phù hợp với luồng nhiều phần tử có demand và backpressure, nhưng mỗi thư viện có semantics riêng.

Khi thiết kế song song, hãy bắt đầu bằng việc chứng minh **nhánh nào thực sự độc lập**, sau đó mới chọn scheduler và số worker. Một graph đúng về dependency, có giới hạn tài nguyên và quy tắc join rõ ràng sẽ dễ kiểm thử, đo hiệu năng và vận hành hơn.
