# Các bài toán phù hợp và giới hạn của mô hình Dataflow

## 1. Nhìn đúng bản chất trước khi chọn mô hình

Trong **Dataflow Programming**, chương trình được mô tả bằng các **nút xử lý** và các **cạnh truyền dữ liệu hoặc biểu diễn quan hệ phụ thuộc**. Một nút chỉ có thể chạy khi đầu vào mà nó cần đã sẵn sàng. Vì vậy, quyết định nút nào có thể chạy đồng thời xuất phát từ dữ liệu và quan hệ phụ thuộc, thay vì chỉ từ thứ tự câu lệnh.

Ví dụ, khi tạo báo giá, hệ thống có thể lấy **giá gốc** và **phí giao hàng** đồng thời; việc tính **giảm giá** cần biết giá gốc; sau đó mới tổng hợp thành báo giá cuối. Đồ thị phụ thuộc có thể biểu diễn như sau:

```mermaid
flowchart LR
    A["Lấy giá gốc"] --> C["Tính giảm giá"]
    A --> D["Tổng hợp báo giá"]
    C --> D
    B["Lấy phí giao hàng"] --> D
    D --> E["Báo giá hoàn chỉnh"]
```

Ở đây, A và B có thể chạy song song, C đợi A, D đợi A, B và C. **Biểu diễn bằng đồ thị không tự động làm chương trình nhanh hơn**: lợi ích chỉ xuất hiện nếu có công việc đủ độc lập, cách lập lịch phù hợp và chi phí trao đổi dữ liệu không lấn át phần thời gian tiết kiệm.

Để tránh nhầm lẫn khi đánh giá:

- **Dataflow** nói về *điều kiện dữ liệu để phép tính được thực thi*. Một đồ thị hữu hạn không có chu trình thường được gọi là **DAG** (Directed Acyclic Graph).
- **Pipeline** là một dạng tổ chức dòng xử lý, các giai đoạn nối tiếp có thể làm việc chồng lấp trên những phần dữ liệu khác nhau. Pipeline có thể là một đồ thị dataflow, nhưng dataflow cũng có thể phân nhánh và hợp nhất nhiều nhánh.
- **Reactive Streams** tập trung vào luồng dữ liệu bất đồng bộ và cơ chế **backpressure** giữa bên phát và bên nhận; có thể dùng để hiện thực các pipeline dataflow chạy liên tục.
- **CompletableFuture** trong Java giúp biểu diễn quan hệ phụ thuộc giữa các tác vụ bất đồng bộ, đặc biệt hữu ích cho các đồ thị tác vụ hữu hạn. Bản thân API này không cung cấp hệ thống xử lý luồng vô hạn, lưu trạng thái phân tán hoặc điều phối toàn cụm.

Chọn Dataflow khi **quan hệ phụ thuộc giữa các kết quả** là cấu trúc quan trọng nhất cần quản lý. Chọn công cụ cụ thể theo việc dữ liệu là hữu hạn hay liên tục, thực thi trên một tiến trình hay nhiều máy, và yêu cầu về trạng thái, lỗi, độ trễ.

## 2. Những nhóm bài toán phù hợp

### 2.1. Xử lý dữ liệu theo lô: ETL, phân tích và báo cáo

Một luồng ETL thường gồm: đọc nhiều nguồn, làm sạch, chuẩn hóa, phân vùng, join, tổng hợp và ghi kết quả. Các phần dữ liệu độc lập có thể xử lý song song, còn công đoạn join/tổng hợp được kích hoạt khi những nhánh đầu vào liên quan đã có kết quả.

Ví dụ với báo cáo doanh thu ngày:

```text
Đơn hàng ─> Làm sạch ──┐
                      ├─> Join theo mã đơn ─> Tính doanh thu ─> Kho báo cáo
Thanh toán -> Chuẩn hóa┘
```

Dataflow phù hợp vì:

- **Phụ thuộc rõ ràng**: join cần kết quả của hai nhánh; tính doanh thu cần dữ liệu sau join.
- **Có thể chia dữ liệu** theo ngày, khách hàng, mã đơn hoặc partition để tăng thông lượng.
- **Dễ tái chạy có chọn lọc** trong hệ thống hỗ trợ lưu kết quả trung gian và theo dõi phiên bản đầu vào: một nhánh lỗi không nhất thiết phải tính lại mọi nhánh.
- **Dễ quan sát**: thời gian xử lý, số bản ghi, tỷ lệ lỗi và độ trễ có thể gắn với từng giai đoạn.

Giới hạn thực tế: phép join lớn có thể đòi hỏi **shuffle** dữ liệu qua mạng; một khóa xuất hiện quá nhiều (**data skew**) khiến một partition trở thành điểm nghẽn. Đồ thị đúng về mặt logic vẫn có thể chạy chậm vì phân vùng không đều hoặc dữ liệu trung gian quá lớn.

### 2.2. Tác vụ bất đồng bộ có thể phân nhánh và hợp nhất

Trong dịch vụ web, để hiển thị trang tổng quan người dùng, ta có thể cần hồ sơ, số dư và thông báo từ ba API độc lập. Nếu thực hiện tuần tự, thời gian chờ xấp xỉ tổng thời gian của ba lệnh gọi; nếu chúng độc lập và chạy đồng thời, thời gian chờ thường gần với nhánh chậm nhất, cộng thêm chi phí điều phối và tổng hợp.

Ví dụ minh họa: ba nguồn lần lượt mất 80 ms, 120 ms và 150 ms; giả sử không có tranh chấp tài nguyên, truy vấn tuần tự mất khoảng **350 ms**, còn fan-out/fan-in mất tối thiểu khoảng **150 ms**. Đây là ước lượng lý tưởng, không phải cam kết độ trễ trong hệ thống thật.

```mermaid
flowchart TB
    R["Yêu cầu trang tổng quan"] --> P["Đọc hồ sơ"]
    R --> B["Đọc số dư"]
    R --> N["Đọc thông báo"]
    P --> J["Hợp nhất kết quả"]
    B --> J
    N --> J
    J --> O["Trả phản hồi"]
```

Mẫu này phù hợp với **CompletableFuture** hoặc các abstraction tương tự: `thenCombine` chờ hai kết quả, `thenCompose` biểu diễn bước phụ thuộc tạo thêm một tác vụ bất đồng bộ, và `allOf` đợi nhiều nhánh. Cần thêm timeout, giới hạn số yêu cầu đồng thời, xử lý lỗi từng nhánh và cơ chế hủy khi phía gọi không cần kết quả nữa.

### 2.3. Dòng sự kiện liên tục: log, metrics, telemetry và IoT

Một hệ thống thu thập dữ liệu thời gian thực có thể thực hiện:

```text
Nguồn sự kiện -> Parse -> Validate -> Lọc -> Phân vùng theo thiết bị
                                              |
                                      Cửa sổ 1 phút
                                              |
                                       Tính chỉ số
                                              |
                                    Cảnh báo / Dashboard
```

Dataflow phù hợp khi mỗi sự kiện đi qua một chuỗi phép biến đổi rõ ràng, có thể xử lý theo partition, và hệ thống cần tiếp tục nhận dữ liệu trong thời gian dài. Mô hình Reactive Streams hoặc một stream processor phân tán bổ sung các cơ chế mà đồ thị đơn thuần chưa có: nhu cầu nhận dữ liệu (**demand**), quản lý hàng đợi, checkpoint và phục hồi, xử lý sự kiện đến trễ.

Đặc biệt, hãy phân biệt **thời gian sự kiện** (*event time*, lúc sự kiện xảy ra) với **thời gian xử lý** (*processing time*, lúc ứng dụng nhận/xử lý). Khi mạng chậm hoặc thiết bị gửi bù dữ liệu, cửa sổ 1 phút tính theo event time có thể nhận sự kiện đến trễ; cần quy tắc **watermark**, thời gian chờ và chính sách cập nhật hoặc loại bỏ kết quả muộn.

### 2.4. Tính toán đồ thị và công việc có phụ thuộc nhiều tầng

Những công việc như xử lý ảnh nhiều bước, đồ thị huấn luyện/suy luận machine learning, build/test theo dependency graph, hay workflow phân tích lớn thường phù hợp khi:

- Mỗi nút có đầu vào và đầu ra xác định.
- Nhiều nhánh độc lập có thể được lập lịch đồng thời.
- Kết quả trung gian có thể được tái sử dụng hoặc cache khi đầu vào không đổi.
- Cần truy vết nhánh nào tạo ra kết quả và nhánh nào thất bại.

Ví dụ, build nhiều thư viện độc lập có thể chạy song song, nhưng bước liên kết ứng dụng phải đợi các thư viện mà nó sử dụng. Tuy nhiên, một **workflow engine**, một **build system** và một **streaming engine** có hành vi khác nhau về retry, cache, state và delivery guarantee; không nên xem chúng là những sản phẩm có thể thay thế trực tiếp chỉ vì đều sử dụng DAG.

### 2.5. Phép tính dẫn xuất trong giao diện hoặc mô hình phản ứng

Giá trị *tổng đơn hàng* phụ thuộc vào giá từng sản phẩm, số lượng, mã giảm giá và phí vận chuyển. Khi đầu vào đổi, các nút liên quan có thể được tính lại dựa trên dependency graph. Trường hợp này phù hợp với tư duy dataflow do dữ liệu dẫn dắt việc cập nhật, nhưng phải tránh tính toán lặp vô ích, vòng phụ thuộc và các thay đổi trạng thái gây hiệu ứng dây chuyền ngoài ý muốn.

## 3. Các giới hạn cần nhận diện từ đầu

### 3.1. Phụ thuộc tuần tự cao: khó tạo song song thực sự

Nếu mỗi bước bắt buộc cần kết quả ngay trước đó, đồ thị chỉ là một chuỗi:

```text
A -> B -> C -> D
```

Khi đó, điều phối theo graph không làm giảm tổng thời gian của một lần xử lý; phần lớn chi phí tính toán vẫn nằm trên **critical path** (đường phụ thuộc dài nhất). Ta chỉ có thể cải thiện bằng tối ưu từng bước, chia nhỏ dữ liệu để xử lý nhiều *lượt* chồng lấp, hoặc thay đổi thuật toán nhằm loại bỏ một số phụ thuộc.

Ví dụ: thuật toán cập nhật trạng thái tiếp theo `s[n+1] = f(s[n])` phải chạy các bước của **cùng một chuỗi trạng thái** theo thứ tự. Dùng Dataflow để bọc từng vòng lặp có thể tăng overhead mà không tạo được ích lợi tương ứng.

### 3.2. Trạng thái dùng chung và cập nhật có tính giao dịch

Mô hình dễ kiểm soát nhất khi mỗi nút là phép biến đổi ít tác dụng phụ: cùng một đầu vào tạo ra cùng một đầu ra. Nhưng nghiệp vụ thực tế thường có những thao tác như trừ tồn kho, chuyển tiền hoặc ghi nhiều bảng phải nhất quán.

Nếu hai nhánh cùng sửa một biến/tài nguyên dùng chung, có thể xảy ra **race condition**, mất cập nhật, xung đột khóa hoặc kết quả phụ thuộc vào lịch thực thi. Đồ thị chỉ thể hiện phụ thuộc dữ liệu được khai báo; nó **không tự suy ra** những ràng buộc ẩn trong database hoặc dịch vụ bên ngoài.

Cách xử lý tùy bài toán:

- Thiết kế dữ liệu bất biến, truyền kết quả giữa các nút; hạn chế mutable shared state.
- Phân vùng trạng thái theo khóa và chỉ định một chủ sở hữu xử lý tại một thời điểm cho mỗi khóa khi yêu cầu thứ tự.
- Dùng giao dịch, optimistic locking, idempotency key hoặc cơ chế điều phối phù hợp cho side effect.
- Tách rõ phần tính toán giá trị (có thể chạy song song) và phần **commit** thay đổi nghiệp vụ (cần bảo đảm nhất quán).

**Ví dụ:** việc tính các lựa chọn ưu đãi có thể chia thành nhiều nhánh, nhưng bước *ghi nhận giao dịch thanh toán* không được coi là phép map đơn giản có thể retry vô hạn mà không kiểm tra trùng lặp.

### 3.3. Backpressure: nguồn nhanh hơn đích nhận

Với streaming, nếu tốc độ tạo dữ liệu lớn hơn tốc độ xử lý bền vững, hàng đợi sẽ tăng dần và cuối cùng làm tăng độ trễ hoặc dùng cạn bộ nhớ.

Gọi `λ` là tốc độ nhận sự kiện (event/s), `μ` là tốc độ xử lý (event/s). Khi `λ > μ` liên tục và không có cơ chế kiểm soát, kích thước hàng đợi tăng xấp xỉ:

```text
Số sự kiện tồn đọng tăng sau t giây ≈ (λ − μ) × t
```

Ví dụ, nguồn phát 1.200 sự kiện/giây, nơi nhận chỉ xử lý 900 sự kiện/giây: sau **60 giây**, hàng đợi tăng khoảng **18.000 sự kiện**, chưa kể lượng có sẵn ban đầu. Nếu mỗi sự kiện và metadata chiếm trung bình 2 KiB, phần tăng đã vào khoảng **35 MiB**; thực tế có thể lớn hơn vì overhead của đối tượng, buffer và runtime.

Các biện pháp cần cân nhắc là **backpressure dựa trên demand**, bounded queue, giới hạn concurrency, tạm dừng nguồn, lưu bền vững ở broker, chia partition, autoscaling hoặc chủ động **drop/sample** khi nghiệp vụ cho phép. Không phải nguồn nào cũng có thể làm chậm: thiết bị vật lý hoặc hệ thống khác vẫn có thể phát dữ liệu, nên cần chính sách khi hàng đợi đầy.

### 3.4. Chi phí lập lịch, truyền dữ liệu và phân tán

Nhiều nút không đồng nghĩa luôn nhanh hơn. Với các phép tính cực nhỏ, chi phí tạo task, chuyển ngữ cảnh, serialize dữ liệu, truyền mạng, đồng bộ barrier và ghi checkpoint có thể lớn hơn chính phép tính.

Ví dụ, phân tán hàng triệu phép cộng đơn lẻ sang các worker từ xa thường kém hiệu quả hơn cộng trong bộ nhớ một tiến trình. Giải pháp thông thường là **gộp các phép biến đổi nhỏ**, tăng kích thước batch hợp lý và đặt những phép tính liên quan gần dữ liệu.

Trong hệ thống phân tán, phải xét thêm vị trí dữ liệu, số lần shuffle, network bandwidth, tài nguyên worker, skew giữa các partition và hiện tượng **straggler** (một nhánh chậm kéo dài thời gian của cả phép join).

### 3.5. Vòng lặp, phản hồi và điều kiện dừng

DAG biểu diễn rất tốt các công việc hữu hạn có thứ tự phụ thuộc một chiều. Tuy nhiên các thuật toán lặp đến hội tụ, điều khiển có phản hồi hoặc mạng tác vụ có chu trình cần ngữ nghĩa bổ sung:

- **Trạng thái ban đầu / token ban đầu** để vòng phản hồi có dữ liệu mà bắt đầu.
- **Điều kiện dừng** hoặc giới hạn số vòng để tránh chạy mãi.
- **Độ trễ/ranh giới vòng lặp** để phân biệt đầu ra vòng hiện tại và đầu vào vòng tiếp theo.
- **Cơ chế phát hiện deadlock/livelock** khi nhiều nút cùng chờ nhau.

Một engine chỉ hỗ trợ DAG thuần có thể không xử lý được chu trình trực tiếp. Khi logic chủ đạo là vòng lặp có trạng thái mạnh, một thuật toán tuần tự, actor model hoặc cơ chế iterative processing chuyên dụng đôi khi dễ hiểu và hiệu quả hơn.

### 3.6. Lỗi, retry và tính đúng đắn của side effect

Một nút thất bại có thể làm các nút phụ thuộc không có dữ liệu để chạy. Việc retry một task sau timeout chưa chắc an toàn: tác vụ cũ có thể **đã ghi thành công**, nhưng phản hồi bị mất, nên chạy lại dễ tạo bản ghi hoặc giao dịch trùng lặp.

Cần xác định cụ thể:

| Câu hỏi | Vì sao ảnh hưởng thiết kế? |
| --- | --- |
| Nút có thể chạy lại với cùng input không? | Retry an toàn hơn với phép tính thuần hoặc ghi idempotent. |
| Dữ liệu có cần giữ đúng thứ tự theo khóa? | Tăng parallelism có thể làm đảo thứ tự nếu thiếu ràng buộc. |
| Bảo đảm *at-most-once*, *at-least-once* hay *exactly-once* ở đâu? | Delivery guarantee của pipeline không tự bảo đảm side effect cuối cùng chỉ diễn ra một lần. |
| Có checkpoint/state restore không? | Phục hồi sau lỗi cần tái tạo cả dữ liệu và trạng thái đã được xác nhận. |
| Có thời hạn xử lý và fallback không? | Một nhánh bị treo có thể giữ toàn bộ join; cần timeout và chính sách kết quả thiếu. |

**Exactly-once end-to-end** thường đòi hỏi phối hợp checkpoint, nguồn, state và sink; với hệ thống ngoài như API thanh toán, thường vẫn cần cơ chế idempotency/transaction phù hợp. Đừng suy từ việc engine tuyên bố exactly-once rằng mọi side effect của ứng dụng cũng tự động exactly-once.

### 3.7. Đồ thị quá động hoặc quá khó quan sát

Nếu số nút, loại nhánh và quan hệ phụ thuộc thay đổi theo dữ liệu ở mỗi lần chạy, một DAG tĩnh có thể khó biểu diễn hoặc trở nên khổng lồ. Cần runtime hỗ trợ **dynamic fan-out**, giới hạn mức mở rộng, lifecycle của task và thu hồi tài nguyên.

Đồ thị nhiều nhánh cũng làm việc debug phức tạp: lỗi xuất hiện ở nút cuối có thể bắt nguồn từ một giá trị sai tại nút đầu, trong khi thứ tự thực thi khác nhau qua mỗi lần chạy. Log có correlation ID, trace theo cạnh, metric từng stage và lineage dữ liệu giúp truy ra nguyên nhân.

## 4. Ví dụ Java: biểu diễn phụ thuộc bằng CompletableFuture

Ví dụ dưới đây có thể chạy với **Java 11+**. Giả lập hai phép lấy dữ liệu độc lập: giá gốc và phí giao hàng. Giảm giá phụ thuộc giá gốc; báo giá cuối cùng phải đợi cả phí giao hàng lẫn giảm giá.

```java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;

public class QuoteDataflow {
    private static final ExecutorService POOL =
            Executors.newFixedThreadPool(4);

    static CompletableFuture<Integer> fetchBasePrice() {
        return CompletableFuture.supplyAsync(() -> 100, POOL);
    }

    static CompletableFuture<Integer> fetchShippingFee() {
        return CompletableFuture.supplyAsync(() -> 15, POOL);
    }

    static CompletableFuture<Integer> fetchDiscount(int price) {
        return CompletableFuture.supplyAsync(
                () -> price >= 100 ? 10 : 0, POOL);
    }

    static CompletableFuture<Integer> createQuote() {
        CompletableFuture<Integer> basePrice = fetchBasePrice();
        CompletableFuture<Integer> shippingFee = fetchShippingFee();

        return basePrice.thenCompose(price ->
                fetchDiscount(price).thenCombine(
                        shippingFee,
                        (discount, fee) -> price - discount + fee))
                .orTimeout(2, TimeUnit.SECONDS);
    }

    public static void main(String[] args) {
        try {
            System.out.println(createQuote().join()); // 105
        } finally {
            POOL.shutdown();
        }
    }
}
```

Phân tích quan hệ phụ thuộc:

1. `fetchBasePrice()` và `fetchShippingFee()` được khởi động độc lập.
2. `thenCompose` chỉ bắt đầu `fetchDiscount(price)` sau khi có giá gốc và làm phẳng kết quả bất đồng bộ, tránh tạo `CompletableFuture<CompletableFuture<Integer>>`.
3. `thenCombine` đợi cả kết quả giảm giá và phí giao hàng, sau đó tính tổng.
4. `join()` chỉ được đặt ở ranh giới chương trình console để in kết quả. Trong request handler bất đồng bộ, nên trả future/stage cho caller thay vì block từng nhánh.

Lưu ý vận hành: `orTimeout` hoàn tất future theo trạng thái lỗi khi hết hạn nhưng **không bảo đảm hủy công việc đang chạy**. Cần quy định timeout thực sự cho các lệnh I/O, executor có giới hạn, chính sách fallback và xử lý exception. Callback tính toán nặng nên được bố trí trên executor thích hợp thay vì chiếm luồng hoàn tất I/O. Bản demo sử dụng dữ liệu giả lập, chưa thay thế cho một dịch vụ production.

## 5. Ví dụ Reactive Streams: vì sao demand quan trọng?

Trong Java, giao diện `java.util.concurrent.Flow` biểu diễn các vai trò Publisher, Subscriber và Subscription. Một Subscriber có thể phát tín hiệu `request(n)` để yêu cầu tối đa `n` phần tử tiếp theo theo hợp đồng luồng. Ví dụ tối giản dưới đây nhận từng phần tử, xử lý xong mới yêu cầu phần tử kế tiếp:

```java
import java.util.concurrent.Flow;

public class OneByOneSubscriber
        implements Flow.Subscriber<String> {
    private Flow.Subscription subscription;

    @Override
    public void onSubscribe(Flow.Subscription s) {
        subscription = s;
        subscription.request(1);
    }

    @Override
    public void onNext(String item) {
        System.out.println("Processed: " + item);
        subscription.request(1);
    }

    @Override
    public void onError(Throwable error) {
        error.printStackTrace();
    }

    @Override
    public void onComplete() {
        System.out.println("Done");
    }
}
```

`request(1)` giúp Subscriber kiểm soát **lượng chưa được giao** từ Publisher tuân thủ protocol; ví dụ này chỉ minh họa demand trong xử lý đồng bộ. Trong hệ thống thực, nếu ghi dữ liệu bất đồng bộ thì chỉ nên yêu cầu thêm sau khi công việc tương ứng hoàn tất hoặc khi còn đủ capacity. Backpressure không xóa bỏ mọi bộ đệm: nguồn, operator hoặc broker vẫn có thể giữ dữ liệu và phải có giới hạn cụ thể. Với lỗi ghi dữ liệu, cần chọn quy tắc cancel/retry/dead-letter theo nghiệp vụ.

**Phân biệt:** Dataflow xác định các phụ thuộc xử lý; Reactive Streams quy định cách phát và nhận một luồng bất đồng bộ dưới sức ép tốc độ. Hai ý tưởng bổ trợ nhau nhưng không đồng nhất.

## 6. Bảng quyết định: khi nào nên và không nên ưu tiên Dataflow?

| Tín hiệu từ bài toán | Mức phù hợp | Lý do / điều kiện |
| --- | --- | --- |
| Nhiều nhánh độc lập, cần hợp nhất khi hoàn thành | **Cao** | Graph thể hiện tốt fan-out/fan-in, dễ tận dụng đồng thời. |
| ETL hoặc batch phân vùng được | **Cao** | Hỗ trợ quản lý phụ thuộc, pipeline và lập lịch theo partition. |
| Dòng sự kiện liên tục, tốc độ thay đổi | **Cao nếu có cơ chế luồng** | Cần backpressure, giới hạn buffer, checkpoint và chính sách sự kiện muộn. |
| Build/test có dependency graph rõ | **Cao** | Có thể thực thi song song các nút không phụ thuộc và cache kết quả. |
| Một chuỗi phép tính luôn phụ thuộc kết quả trước | **Thấp về tăng tốc** | Critical path gần như tuần tự; overhead graph có thể không đáng. |
| Giao dịch nhiều bước trên trạng thái dùng chung | **Cần kết hợp cơ chế khác** | Dataflow không tự cung cấp atomicity hay isolation. |
| Vòng lặp tới hội tụ hoặc feedback phức tạp | **Có điều kiện** | Cần định nghĩa trạng thái, vòng lặp, token ban đầu và điều kiện dừng. |
| Tác vụ cực nhỏ, mạng chậm, số nút rất lớn | **Có thể thấp** | Chi phí scheduling/serialization/shuffle có thể lớn hơn thời gian tính toán. |
| Cần thứ tự nghiêm ngặt cho mọi sự kiện | **Có điều kiện** | Song song hóa phải tôn trọng ordering; có thể phải giảm concurrency. |

Không có một ngưỡng số lượng nút hoặc sự kiện phổ quát để quyết định. Cần đo latency, throughput, CPU, bộ nhớ, độ lớn dữ liệu trung gian và chi phí vận hành trong môi trường mục tiêu.

## 7. Quy trình đánh giá một thiết kế dataflow

### Bước 1 — Vẽ quan hệ phụ thuộc thực sự

Viết rõ **đầu vào, đầu ra** của mỗi giai đoạn và cạnh nào bắt buộc phải đợi kết quả. Tách các cạnh dữ liệu khỏi ràng buộc nghiệp vụ như thứ tự ghi, khóa bản ghi, giao dịch hoặc giới hạn API. Nếu hầu như mọi nút tạo thành một chuỗi duy nhất, lợi ích song song cho một lượt xử lý sẽ nhỏ.

### Bước 2 — Xác định dạng tải và khả năng phân vùng

Phân biệt batch hữu hạn với stream liên tục; quan sát tốc độ đến trung bình, đỉnh tải, kích thước phần tử và sự chênh lệch phân phối theo khóa. Xác định phép biến đổi nào độc lập theo phần tử, phép nào phải join, group, sort hoặc giữ state theo cửa sổ.

### Bước 3 — Lập ngân sách cho tài nguyên và độ trễ

Đo thời gian từng stage, chi phí đọc/ghi, queue depth, số task chạy đồng thời và critical path. Tính khả năng tồn đọng nếu nguồn phát nhanh hơn đích xử lý. Với đồ thị phân tán, bổ sung lượng dữ liệu truyền mạng và chi phí shuffle.

### Bước 4 — Định nghĩa ngữ nghĩa lỗi và trạng thái

Xác định node nào được retry, node nào có side effect, khóa idempotency, yêu cầu thứ tự, timeout, hủy, checkpoint và cách phục hồi. Khi một nhánh lỗi, phải quy định rõ: dừng cả workflow, trả kết quả một phần, sử dụng giá trị dự phòng hay đưa bản ghi vào dead-letter queue.

### Bước 5 — Chọn hình thức triển khai tối thiểu đáp ứng yêu cầu

- **Bài toán hữu hạn trong một service Java:** bắt đầu bằng CompletableFuture/Executor khi các quan hệ phụ thuộc đơn giản, thời gian chờ I/O chiếm tỷ trọng lớn.
- **Luồng liên tục trong một ứng dụng:** cân nhắc thư viện hỗ trợ Reactive Streams và quản lý subscription/backpressure.
- **Dữ liệu lớn hoặc cần xử lý nhiều máy:** dùng công cụ batch/stream phân tán có quản lý partition, state, fault tolerance và checkpoint.
- **Nghiệp vụ nhiều bước kéo dài, có phê duyệt/đền bù:** cân nhắc workflow orchestration và cơ chế transaction/saga phù hợp.

### Bước 6 — Chạy thử và kiểm chứng bằng số liệu

So sánh bản tuần tự, bản song song và bản tăng tải dần. Theo dõi **p50/p95/p99 latency**, throughput, kích thước backlog, thời gian chờ trên critical path, tỷ lệ retry, dữ liệu trùng lặp và lượng tài nguyên sử dụng. Một thiết kế chỉ được xem là tốt hơn khi cải thiện các chỉ số quan trọng mà vẫn đáp ứng yêu cầu tính đúng đắn.

## 8. Ba tình huống luyện lựa chọn kiến trúc

**Tình huống A — Trang sản phẩm:** mỗi request phải lấy giá, tồn kho và thông tin vận chuyển từ ba dịch vụ độc lập, rồi tổng hợp phản hồi. **Gợi ý:** dùng fan-out/fan-in qua CompletableFuture hoặc async composition; đặt timeout từng nhánh, giới hạn kết nối và chính sách trả dữ liệu thiếu. Đo p95 latency trước và sau thay đổi.

**Tình huống B — 50.000 sự kiện cảm biến/giây:** lọc, phân nhóm theo thiết bị, tính trung bình cửa sổ và ghi kết quả. Có những lúc consumer tạm thời chỉ xử lý được 40.000 sự kiện/giây. **Gợi ý:** dataflow streaming với partition theo thiết bị, bounded buffer hoặc broker lưu bền vững, backpressure, checkpoint và xử lý sự kiện muộn. Nếu thiếu cơ chế chống tồn đọng, sau 30 giây đỉnh tải backlog tăng khoảng **300.000 sự kiện**.

**Tình huống C — Chuyển tiền giữa hai tài khoản:** cần trừ tiền, cộng tiền và ghi lịch sử như một kết quả nghiệp vụ nhất quán. **Gợi ý:** tính toán phí/kiểm tra hạn mức có thể phân nhánh nếu độc lập; phần cập nhật số dư và ghi giao dịch phải dựa trên transaction hoặc giao thức điều phối phù hợp. Không sử dụng retry mù quáng cho các side effect tiền tệ.

Tự kiểm tra thiết kế của mình bằng bốn câu hỏi: **Những đầu vào nào thật sự độc lập? Nếu một nút chậm hoặc lỗi, nhánh nào bị ảnh hưởng? Nguồn nhanh hơn đích thì dữ liệu nằm ở đâu? Nếu task bị chạy lại, kết quả nghiệp vụ có còn đúng không?**

## 9. Ghi nhớ

Dataflow phát huy thế mạnh khi có **phụ thuộc dữ liệu rõ ràng**, công việc **phân nhánh hoặc phân vùng được**, và nhiều nút có thể tiến hành đồng thời. Những nơi khó nhất không nằm ở việc vẽ DAG, mà ở **critical path, trạng thái dùng chung, side effect, backpressure, chi phí phân tán và khôi phục sau lỗi**. Đối với dự án thực tế, hãy xem graph là cách diễn đạt sự phụ thuộc; các bảo đảm về hiệu năng và tính đúng đắn vẫn phải được thiết kế, đo lường và kiểm chứng riêng.
