# Hoàn thành đồ thị hữu hạn và vận hành luồng không kết thúc

Trong **dataflow programming**, một tác vụ được kích hoạt khi dữ liệu đầu vào hoặc điều kiện phụ thuộc của nó đã sẵn sàng. Các nút được nối thành đồ thị, cho phép pipeline xử lý song song, ghép kết quả và chuyển dữ liệu đến các bước tiếp theo. Tuy nhiên, có một câu hỏi quan trọng về **ngữ nghĩa thực thi**: *khi nào hệ thống được coi là đã hoàn thành?*

Đối với một **đồ thị xử lý tập dữ liệu hữu hạn**, ta thường mong đợi một thời điểm toàn bộ công việc kết thúc. Đối với **luồng dữ liệu không có điểm cuối biết trước**, chương trình có thể tiếp tục chờ và xử lý sự kiện trong nhiều ngày, nhiều tháng; trạng thái "đang chạy" hoàn toàn bình thường. Một pipeline đang rảnh vì chưa có sự kiện mới **không đồng nghĩa** pipeline đã kết thúc.

Bài này phân biệt rõ điều kiện hoàn thành, tín hiệu kết thúc nguồn, trạng thái nút, lỗi, hủy, backpressure, window/watermark và checkpoint. Ta minh họa cách biểu diễn một phép tính hữu hạn bằng Java `CompletableFuture` và vòng đời một luồng dài hạn bằng giao diện `Flow` của Java (thuộc họ giao thức Reactive Streams).

## 1. Phân biệt ba khái niệm thường bị nhầm

**Đồ thị hữu hạn** có số nút/cạnh hữu hạn; **dữ liệu hữu hạn** có số phần tử đầu vào hữu hạn; **thực thi hữu hạn** là một lần chạy có điều kiện kết thúc xác định. Ba tính chất này không đồng nhất.

| Câu hỏi | Ví dụ | Hệ quả |
| --- | --- | --- |
| Đồ thị có bao nhiêu nút? | `Source → Parse → Filter → Sink`: bốn nút | Topology có thể hữu hạn |
| Nguồn gửi bao nhiêu phần tử? | File 10.000 dòng; hoặc Kafka topic nhận bản ghi liên tục | Nguồn có thể bounded hoặc unbounded |
| Khi nào lần chạy kết thúc? | Sau khi đọc xong file và ghi mọi kết quả; hoặc khi nhận lệnh dừng | Điều kiện kết thúc thuộc ngữ nghĩa thực thi |

Một topology chỉ có bốn nút vẫn có thể chạy vô hạn nếu nguồn liên tục xuất bản sự kiện. Ngược lại, một pipeline streaming có thể nhận **nguồn hữu hạn** và kết thúc khi nhận đủ tín hiệu kết thúc hợp lệ. **Không nên suy ra tính hữu hạn của lần chạy chỉ từ việc đồ thị là DAG (đồ thị có hướng không chu trình).**

Trong các ví dụ dưới đây, "batch hữu hạn" nghĩa là *đầu vào hữu hạn và có thể xác định thời điểm hoàn tất*; "stream liên tục" nghĩa là *đầu vào có thể tiếp tục xuất hiện mà chưa biết thời điểm kết thúc*. Hai kiểu này có thể dùng những toán tử tương tự nhau nhưng cần quy tắc vòng đời khác nhau.

## 2. Khi nào một lần chạy dataflow hữu hạn thật sự hoàn thành?

Giả sử quy trình xuất báo cáo doanh thu gồm:

```mermaid
flowchart LR
    A["Đọc tệp đơn hàng"] --> C["Chuẩn hóa"]
    B["Đọc tệp hoàn tiền"] --> D["Đối soát"]
    C --> D
    D --> E["Tính tổng"]
    E --> F["Ghi báo cáo"]
```

Hai nguồn A, B có dữ liệu hữu hạn. Một nút có thể hoàn tất công việc của riêng nó trước các nút phía sau, nhưng báo cáo chỉ hoàn thành khi **mọi phụ thuộc cần thiết đã được xử lý** và bước ghi báo cáo đã được xác nhận theo hợp đồng của đích.

Với một mô hình DAG một lần chạy, có thể coi lần chạy **thành công** khi đồng thời thỏa các điều kiện:

1. Các nguồn đầu vào bắt buộc đã đọc hết dữ liệu hoặc phát tín hiệu kết thúc tương đương.
2. Những tác vụ bắt buộc trên đường từ nguồn đến đầu ra đã hoàn thành **thành công**, hoặc được bỏ qua một cách hợp lệ theo quy tắc nhánh.
3. Không còn dữ liệu hoặc tác vụ liên quan đang chờ xử lý, đang chạy hay cần được phát đến toán tử phía sau.
4. Các đầu ra bắt buộc đã được hệ thống nhận/ghi theo mức xác nhận được quy định; ví dụ thao tác ghi đã trả về thành công. Nếu cần giao dịch bền vững, hợp đồng phải yêu cầu xác nhận tương ứng.
5. Cơ chế điều phối xác nhận trạng thái terminal thành công của toàn bộ lần chạy.

**Chú ý:** việc một nút nguồn đọc xong **không đủ** để kết luận đồ thị hoàn tất. Dữ liệu có thể còn trong hàng đợi, tác vụ đang tính, bộ đệm mạng chưa chuyển hết hoặc sink chưa hoàn tất việc ghi.

```mermaid
flowchart TD
    I["Nguồn còn dữ liệu?"] -->|Có| P["Tiếp tục phát và xử lý"]
    I -->|Không / End-of-input| W["Chờ xử lý phần dữ liệu còn lại"]
    W --> R{"Mọi task và output bắt buộc đã xong?"}
    R -->|Chưa| W
    R -->|Rồi| F{"Có lỗi chưa xử lý?"}
    F -->|Có| X["FAILED / kết thúc bất thường"]
    F -->|Không| D["SUCCEEDED / hoàn thành"]
```

Đây là mô hình khái quát. Framework thực tế có thể dùng kết thúc theo stage, barrier, sink commit, quản lý trạng thái và ngữ nghĩa lỗi riêng.

### Hoàn tất một nút khác với hoàn tất cả đồ thị

Ở thời điểm \(t_1\), A đã đọc hết tệp nhưng B vẫn đang đọc. Ở \(t_2\), A và B đã xong nhưng D còn đang đối soát. Ở \(t_3\), E đã trả kết quả nhưng F vẫn đang ghi. Chỉ đến khi F trả xác nhận thành công và không còn công việc bắt buộc thì toàn bộ lần chạy mới được xem là hoàn thành theo hợp đồng này.

Với nút có nhiều đầu vào, điều kiện hoàn tất phải được quy định rõ. Một phép **join** có thể còn giữ trạng thái chờ bản ghi đối ứng hoặc cần đợi tín hiệu *end-of-input* của một/mọi nhánh để biết sẽ không có kết quả bổ sung. Một phép **aggregate** toàn bộ dữ liệu thường không thể phát tổng cuối cùng cho đến khi biết tập đầu vào đã kết thúc.

### Trạng thái thực thi hữu hạn

| Trạng thái | Ý nghĩa |
| --- | --- |
| `CREATED` | Lần chạy đã được định nghĩa nhưng chưa khởi chạy |
| `RUNNING` | Đang nhận dữ liệu, lập lịch hoặc xử lý |
| `DRAINING` | Đã ngừng nhận dữ liệu mới và đang xử lý phần còn tồn đọng, nếu hệ thống hỗ trợ |
| `SUCCEEDED` | Toàn bộ kết quả bắt buộc đã hoàn tất thành công |
| `FAILED` | Không thể đạt kết quả thành công theo chính sách lỗi |
| `CANCELLED` | Dừng theo yêu cầu hoặc chính sách hủy |

Tên trạng thái không phải chuẩn thống nhất của mọi framework. Đặc biệt, `DRAINING` là một giai đoạn hữu ích về vận hành, không phải trạng thái bắt buộc trong mọi runtime.

## 3. Tín hiệu kết thúc và việc làm rỗng pipeline

Trong mô hình **push**, nguồn có thể phát dữ liệu rồi thông báo **end-of-stream/end-of-input**. Trong mô hình **pull**, toán tử có thể tiếp tục yêu cầu phần tử đến khi nguồn trả trạng thái "không còn phần tử". Với Reactive Streams, `onComplete()` là tín hiệu terminal do `Publisher` gửi khi nguồn hoàn tất bình thường.

Tín hiệu **hết dữ liệu** phải được phân biệt với **chưa có dữ liệu ở hiện tại**. Chẳng hạn, API trả về danh sách rỗng trong một lần polling không nhất thiết cho biết sẽ không bao giờ có bản ghi mới; một tệp đã đọc đến EOF có thể là kết thúc của một lần đọc snapshot, nhưng tệp được append liên tục lại có hợp đồng khác.

Một lần chạy batch thường thực hiện hai pha logic:

```text
1. ACCEPT + PROCESS:
   Nguồn phát dữ liệu -> hàng đợi -> toán tử -> sink

2. END INPUT + DRAIN:
   Nguồn báo hết dữ liệu
   -> xử lý hết các phần tử đang ở hàng đợi/đang chạy
   -> hoàn tất aggregate/join còn trạng thái
   -> ghi/commit output
   -> kết thúc thành công
```

Không nên nhầm **hàng đợi rỗng tại một thời điểm** với **đã hoàn thành**: có thể còn producer đang chạy, timer đang chờ, callback chưa trả kết quả hoặc một worker chưa gửi dữ liệu. Trong đồ thị phân tán, xác định lúc kết thúc còn phải tính thông điệp đang truyền và trạng thái của các worker; "mọi worker hiện đều rảnh" riêng lẻ không đủ chứng minh toàn hệ thống đã kết thúc.

Nếu đồ thị có **chu trình phản hồi**, runtime cần quy tắc khởi tạo và tiêu chí dừng rõ ràng, ví dụ lặp cho đến khi sai số nhỏ hơn ngưỡng hoặc đạt số vòng tối đa. Điều kiện này không thể suy ra từ việc không còn nút "ready" một cách đơn giản; một vòng có thể bị deadlock do thiếu token khởi đầu.

## 4. Ví dụ Java: hoàn thành DAG hữu hạn bằng `CompletableFuture`

Ví dụ sau khai báo hai nhánh kết quả độc lập sau phép tính tổng cuối, rồi chỉ đánh dấu hoàn tất khi **cả hai nhánh sink** đã thành công. Mã chạy trên Java 17+.

```java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

public class FiniteGraphCompletionDemo {
    record Order(String id, long subtotal) {}

    static Order fetchOrder() {
        return new Order("ORD-17", 100_000);
    }

    static long calculateTotal(Order order) {
        if (order.subtotal() < 0) {
            throw new IllegalArgumentException("Gia tri am");
        }
        return order.subtotal() * 110 / 100;
    }

    public static void main(String[] args) {
        ExecutorService ioPool = Executors.newFixedThreadPool(2);
        ExecutorService cpuPool = Executors.newFixedThreadPool(2);
        try {
            CompletableFuture<Order> source = CompletableFuture.supplyAsync(
                    FiniteGraphCompletionDemo::fetchOrder, ioPool);

            CompletableFuture<Long> total = source.thenApplyAsync(
                    FiniteGraphCompletionDemo::calculateTotal, cpuPool);

            CompletableFuture<Void> report = total.thenAcceptAsync(
                    value -> System.out.println("report=" + value), ioPool);

            CompletableFuture<Void> audit = total.thenAcceptAsync(
                    value -> System.out.println("audit=" + value), ioPool);

            // Chỉ hoàn tất sau khi cả hai nhánh cuối thành công.
            CompletableFuture<Void> done = CompletableFuture.allOf(
                    report, audit);
            done.join();
            System.out.println("DAG SUCCEEDED");
        } finally {
            ioPool.shutdown();
            cpuPool.shutdown();
        }
    }
}
```

Lưu mã thành `FiniteGraphCompletionDemo.java`; chạy `javac FiniteGraphCompletionDemo.java` và `java FiniteGraphCompletionDemo`. Một kết quả hợp lệ:

```text
report=110000
audit=110000
DAG SUCCEEDED
```

Thứ tự của hai dòng `report` và `audit` có thể đảo vì hai nhánh độc lập chạy song song. Nhưng `DAG SUCCEEDED` chỉ in sau khi `allOf(...).join()` hoàn tất bình thường. Nếu một nhánh kết thúc bất thường, `done` cũng hoàn tất bất thường và `join()` ném `CompletionException`; khi đó chương trình không in thông báo thành công.

Phân biệt các mức bảo đảm:

- `thenApplyAsync` chỉ đưa phép tính tiếp theo vào lịch khi future trước đã có kết quả thành công; nó không tự kiểm tra nghiệp vụ ngoài hàm được truyền vào.
- `allOf` biểu diễn **điểm đồng bộ** của các future; không chứa sẵn kết quả tổng hợp và không biến hai thao tác sink thành một giao dịch.
- Lệnh `println` minh họa sink rất đơn giản. Với cơ sở dữ liệu hoặc hệ thống thanh toán, cần tiêu chí xác nhận ghi thực tế, xử lý retry và idempotency nếu nghiệp vụ yêu cầu.
- `join()` là một lệnh chặn luồng gọi. Tránh gọi `join()` để đợi các công việc cũng đang xếp hàng trong chính một thread pool quá nhỏ, vì có thể gây nghẽn hoặc deadlock.

**Đơn vị hoàn tất** của ví dụ là một lần tính toán hữu hạn với một số future xác định. Nó không phải cách mặc định để tổ chức một nguồn sự kiện bất tận.

## 5. Luồng không kết thúc: đồ thị vẫn sống khi không có dữ liệu mới

Xét hệ thống giám sát:

```mermaid
flowchart LR
    S["Sensor events<br/>liên tục"] --> P["Parse"]
    P --> V["Validate"]
    V --> W["Cửa sổ 1 phút"]
    W --> A["Tính trung bình"]
    A --> O["Dashboard / Alert"]
```

Nguồn có thể phát nhiều sự kiện mỗi giây, sau đó tạm ngừng vài phút rồi phát lại. Runtime phải duy trì việc subscribe, trạng thái cửa sổ, khả năng nhận thêm dữ liệu và các giới hạn tài nguyên trong thời gian dài.

**Không có kết quả mới** có thể mang ít nhất ba nghĩa khác nhau:

1. Nguồn hiện chưa có sự kiện; pipeline vẫn hợp lệ và tiếp tục chờ.
2. Có sự kiện nhưng một toán tử đang đợi đủ dữ liệu, thời gian hoặc điều kiện cửa sổ để phát kết quả.
3. Hệ thống bị nghẽn, mất kết nối hoặc lỗi. Cần metrics và chính sách lỗi để phân biệt.

Vì vậy không được tự chuyển trạng thái sang `SUCCEEDED` chỉ vì quãng thời gian không thấy bản ghi. Đối với nguồn về nguyên tắc **unbounded**, việc ngừng tự nhiên chỉ xảy ra nếu nguồn đóng, hợp đồng hoàn tất được đáp ứng hoặc có điều kiện dừng từ ngoài.

### Các trạng thái thường gặp

| Trạng thái | Diễn giải cho streaming |
| --- | --- |
| `STARTING` | Tạo subscription, kết nối nguồn, nạp hoặc khôi phục trạng thái |
| `RUNNING` | Đang nhận và xử lý dữ liệu, kể cả lúc tạm thời không có sự kiện |
| `BACKPRESSURED` | Downstream chưa tiêu thụ kịp; upstream cần giảm tốc hoặc chờ |
| `PAUSED` | Tạm dừng nhận/đẩy dữ liệu theo cơ chế hỗ trợ của runtime |
| `DRAINING/STOPPING` | Dừng nhận đầu vào mới, xử lý phần đang chờ rồi giải phóng tài nguyên |
| `CANCELLED` | Subscription/lần chạy bị hủy |
| `FAILED` | Gặp lỗi không được xử lý hoặc không thể khôi phục |
| `COMPLETED` | Chỉ hợp lý nếu nguồn thực sự có kết thúc bình thường theo hợp đồng |

Các tên này chỉ mang tính khái niệm: `Flow` của Java không định nghĩa tất cả những trạng thái ở cấp runtime.

## 6. Vòng đời Reactive Streams: `onNext`, `onComplete`, `onError`, `cancel`

Giao diện `java.util.concurrent.Flow` tuân theo mô hình Publisher–Subscriber:

- `Publisher` cung cấp các phần tử dữ liệu.
- `Subscriber` nhận một `Subscription` qua `onSubscribe`.
- Subscriber gọi `request(n)` để thể hiện nhu cầu nhận tối đa `n` phần tử tiếp theo, cộng dồn với nhu cầu còn lại.
- `onNext(item)` biểu diễn một phần tử dữ liệu, **không** phải thông báo kết thúc.
- `onComplete()` là thông báo **kết thúc bình thường** của nguồn, còn `onError(Throwable)` là **kết thúc do lỗi**.
- `Subscription.cancel()` cho biết subscriber không còn muốn nhận dữ liệu; hủy không đồng nghĩa publisher đã gửi `onComplete()`.

```mermaid
stateDiagram-v2
    [*] --> Subscribed: onSubscribe
    Subscribed --> Receiving: request(n)
    Receiving --> Receiving: onNext / request thêm
    Receiving --> Completed: onComplete
    Receiving --> Failed: onError
    Subscribed --> Cancelled: cancel
    Receiving --> Cancelled: cancel
    Completed --> [*]
    Failed --> [*]
    Cancelled --> [*]
```

Với một subscription hợp lệ, `onError` và `onComplete` là **terminal signals**; sau một trong hai tín hiệu đó sẽ không còn `onNext` hợp lệ cho subscription ấy. Một nguồn không có kết thúc tự nhiên có thể không bao giờ gọi `onComplete`, trừ khi nguồn được đóng hoặc chuyển sang chế độ có điểm cuối.

**Chi tiết quan trọng:** `cancel()` không đảm bảo tức thời hủy hết công việc, I/O hay bản ghi đã nằm trong luồng truyền. Tùy thư viện và cạnh tranh thời gian, phần tử đang được xử lý có thể còn tồn tại. Runtime cần chính sách đóng tài nguyên và xử lý dữ liệu đang thực thi.

## 7. Ví dụ Java: chạy một luồng dài hạn rồi chủ động hủy

Ví dụ sau tạo nguồn phát sự kiện liên tiếp qua `SubmissionPublisher`. Subscriber chỉ yêu cầu **một sự kiện mỗi lần**, và sau khi xử lý năm sự kiện sẽ gọi `cancel()`. Vòng phát có ngưỡng thời gian an toàn để ví dụ luôn có lối thoát khi chạy thử.

```java
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.Flow;
import java.util.concurrent.SubmissionPublisher;
import java.util.concurrent.TimeUnit;

public class StreamLifecycleDemo {
    public static void main(String[] args) throws InterruptedException {
        CountDownLatch cancelled = new CountDownLatch(1);

        try (SubmissionPublisher<Long> source = new SubmissionPublisher<>()) {
            source.subscribe(new Flow.Subscriber<Long>() {
                private Flow.Subscription subscription;
                private int received;

                @Override
                public void onSubscribe(Flow.Subscription s) {
                    subscription = s;
                    subscription.request(1);
                }

                @Override
                public void onNext(Long item) {
                    System.out.println("event=" + item);
                    received++;
                    if (received == 5) {
                        subscription.cancel(); // Dừng theo phía consumer.
                        cancelled.countDown();
                    } else {
                        subscription.request(1);
                    }
                }

                @Override
                public void onError(Throwable error) {
                    error.printStackTrace();
                    cancelled.countDown();
                }

                @Override
                public void onComplete() {
                    System.out.println("source completed");
                    cancelled.countDown();
                }
            });

            long deadline = System.nanoTime()
                    + TimeUnit.SECONDS.toNanos(5);
            long sequence = 0;

            while (cancelled.getCount() > 0
                    && System.nanoTime() < deadline) {
                source.submit(++sequence);
                Thread.sleep(30);
            }

            if (cancelled.getCount() > 0) {
                throw new IllegalStateException("Timeout khi cho huy");
            }
        }
    }
}
```

Lưu thành `StreamLifecycleDemo.java`, chạy bằng JDK 17+. Trong điều kiện bình thường, chương trình in `event=1` đến `event=5`. Không nên kỳ vọng dòng `source completed` ở đường đi này: subscriber đã chủ động **hủy subscription**, chứ không đợi nguồn thông báo hết dữ liệu.

Trong hệ thống thực, nguồn có thể chạy vô thời hạn cho đến khi nhận tín hiệu từ người vận hành hoặc khi ứng dụng shutdown. Giới hạn năm phần tử và timeout ở ví dụ chỉ để minh họa một quá trình dừng hữu hạn, tránh chạy ví dụ mãi. `SubmissionPublisher` là công cụ minh họa giao thức cơ bản, **không tự tạo một engine streaming phân tán**, xử lý checkpoint hay cung cấp bảo đảm exactly-once.

Nếu muốn minh họa **hoàn tất bình thường** thay vì hủy, có thể thiết kế publisher phát một số phần tử hữu hạn rồi `close()` trong khi subscriber vẫn đang đăng ký và không gọi `cancel()`. Khi các phần tử đã phát được chuyển hết theo hợp đồng, subscriber có thể nhận `onComplete()`.

## 8. Cửa sổ và watermark: hoàn thành cục bộ trong luồng vô hạn

Một luồng không kết thúc vẫn có thể tạo ra **những kết quả hữu hạn**. Ví dụ từ sự kiện nhiệt độ, ta tính trung bình mỗi phút:

```text
... event(10:00:01), event(10:00:12), event(10:00:54),
    event(10:01:05), event(10:01:28), ...

Window A: [10:00, 10:01)
Window B: [10:01, 10:02)
Window C: [10:02, 10:03)
...
```

**Kết thúc cửa sổ** không đồng nghĩa **kết thúc toàn bộ luồng**. Runtime có thể phát kết quả cho Window A rồi tiếp tục xử lý Window B, C,... trong khi cùng một đồ thị vẫn ở trạng thái `RUNNING`.

### Phân biệt ba khái niệm thời gian

| Khái niệm | Ý nghĩa |
| --- | --- |
| **Event time** | Thời điểm sự kiện xảy ra theo timestamp của bản ghi |
| **Processing time** | Thời điểm runtime thực tế xử lý sự kiện |
| **Watermark** | Tín hiệu về mức tiến triển của event time; được dùng để quyết định cửa sổ nào có thể được kích hoạt/đóng theo chính sách |

Giả sử dữ liệu đến không đúng thứ tự: bản ghi có event time `10:00:58` có thể đến **sau** bản ghi `10:01:10`. Nếu đóng cửa sổ theo đồng hồ máy ngay khi thấy sự kiện `10:01:10`, kết quả của phút trước có thể thiếu dữ liệu.

Trong các hệ streaming hỗ trợ event time, watermark có thể được dùng để ước lượng rằng dữ liệu có event time trước một mốc đã được nhìn thấy đủ để kích hoạt xử lý. Nhưng watermark **không phải bằng chứng tuyệt đối** rằng không bao giờ có sự kiện đến muộn; hệ thống cần định nghĩa cách xử lý *late events*: bỏ qua, cập nhật kết quả, phát bản sửa hoặc chuyển đến luồng riêng.

Ví dụ một hệ thống có cửa sổ `[10:00,10:01)` và chính sách kích hoạt khi watermark vượt mốc cuối cửa sổ. Khi mốc này đạt, hệ thống có thể phát kết quả cửa sổ; luồng vẫn tiếp tục hoạt động. Nếu cho phép dữ liệu đến muộn trong một khoảng thời gian, việc **kích hoạt kết quả lần đầu**, **chấp nhận bản ghi bổ sung** và **xóa trạng thái cửa sổ** có thể là ba mốc khác nhau.

Đối với nguồn hữu hạn, một số engine có thể đẩy watermark cuối/giới hạn sự kiện để kết thúc các cửa sổ còn mở khi nguồn kết thúc; chi tiết tùy framework.

## 9. Backpressure: giữ luồng dài hạn ở trạng thái có thể vận hành

Giả sử `Source` sinh **1.000 sự kiện/giây**, trong khi `Sink` chỉ ghi được **700 sự kiện/giây**. Nếu không kiểm soát, số sự kiện chờ trung bình tăng **300 sự kiện/giây**. Sau 60 giây backlog có thể tăng khoảng **18.000 sự kiện** (bỏ qua biến động và các giới hạn).

Một batch hữu hạn có thể tạm chịu hàng đợi tăng đến hết đầu vào nếu đủ tài nguyên. Nhưng với luồng không kết thúc, backlog tăng mãi sẽ dẫn tới hết bộ nhớ, timeout, độ trễ tăng và cuối cùng pipeline không còn hoạt động ổn định.

Các chính sách thường dùng:

| Giải pháp | Cách xử lý | Lưu ý |
| --- | --- | --- |
| `request(n)` / demand | Subscriber cấp tín hiệu nhu cầu ngược về nguồn | Cần publisher tuân thủ demand; không đồng nghĩa tự tăng số worker |
| Buffer có giới hạn | Giới hạn số bản ghi đang chờ | Khi đầy phải chờ, từ chối, loại bỏ hoặc chuyển nơi lưu theo hợp đồng |
| Giới hạn concurrency | Hạn chế task/I/O in-flight | Bảo vệ memory, connection và hệ thống ngoài |
| Throttle / pause nguồn | Giảm hoặc tạm ngừng tốc độ gửi | Không phải nguồn bên ngoài nào cũng hỗ trợ |
| Chia partition / tăng worker | Nâng thông lượng bước song song | Phụ thuộc tính độc lập của dữ liệu và phân bố khóa |
| Lưu hàng đợi bền vững | Chịu tải đột biến và hỗ trợ phát lại | Thêm chi phí I/O, độ trễ và chính sách giữ dữ liệu |

**Demand khác với completion.** Một subscriber có thể tạm thời không gọi `request(n)` vì đang bận; điều này không có nghĩa nó đã `cancel()` hoặc nhận `onComplete()`. Cũng vậy, trong những hệ thống chỉ hỗ trợ push, việc buffer trống không phải tín hiệu kết thúc.

Với `CompletableFuture`, nếu tạo một future cho mỗi sự kiện mà không có giới hạn số future chưa hoàn tất, bộ nhớ và hàng đợi executor vẫn có thể tăng không kiểm soát. Futures biểu diễn phụ thuộc bất đồng bộ rất tốt cho các phần việc hữu hạn; streaming cần thêm hợp đồng lưu lượng, giới hạn tài nguyên và vòng đời subscription.

## 10. Checkpoint, recovery và dừng an toàn

Đối với một batch hữu hạn, thất bại có thể dẫn tới chạy lại một job hoặc một phần task; quy tắc tái thực thi tùy engine. Với streaming liên tục, việc mất trạng thái khi restart có thể khiến số đếm, cửa sổ hoặc tiến độ đọc nguồn bị sai.

Một runtime có trạng thái thường duy trì:

- **Source position/offset:** đã đọc đến đâu.
- **Operator state:** số đếm, tập khóa, cửa sổ, trạng thái join.
- **Timer và watermark state:** những điểm thời gian cần kích hoạt xử lý.
- **Sink state/transaction:** dữ liệu đã ghi hoặc đang chờ commit.

**Checkpoint** là ảnh chụp trạng thái nhất quán tại một mốc được hệ thống định nghĩa, nhằm hỗ trợ phục hồi. Checkpoint thành công **không phải** tín hiệu toàn bộ pipeline đã hoàn tất. Luồng có thể chạy tiếp ngay sau khi tạo checkpoint.

Ví dụ dòng sự kiện:

```text
event 101 -> event 102 -> [checkpoint K] -> event 103 -> ...
                         ^ trạng thái dùng để phục hồi

Restart:
  khôi phục trạng thái K
  tiếp tục nhận/phát lại dữ liệu từ vị trí nhất quán với K
```

Một số hệ thống hỗ trợ **stop with savepoint**, **drain**, hoặc chờ các thao tác ghi cuối hoàn tất để dừng có kiểm soát. Tên gọi và bảo đảm chính xác phụ thuộc engine.

### Lỗi, retry và tính đúng đắn của kết quả

Không được coi một job `SUCCEEDED` nếu sink báo lỗi chưa được xử lý. Nếu hệ thống retry sau crash, một thao tác ghi có thể đã thành công nhưng chưa kịp được xác nhận; chạy lại có nguy cơ ghi trùng. Các bảo đảm *at-most-once*, *at-least-once* và *exactly-once* phải được thiết kế xuyên suốt nguồn, trạng thái, checkpoint và sink.

Ví dụ, nếu một bước dataflow gửi hóa đơn hoặc thanh toán, hãy dùng **idempotency key**, cơ chế transaction hoặc đối soát trước khi retry khi phù hợp. Việc `onComplete()` được gọi hay future hoàn tất thành công không tự động bảo đảm mọi tác dụng phụ ngoài hệ thống đều được ghi đúng một lần.

## 11. Hoàn thành, lỗi và hủy: ba kết cục không tương đương

| Kết cục | Batch hữu hạn | Streaming liên tục |
| --- | --- | --- |
| **Hoàn tất bình thường** | Tất cả đầu ra bắt buộc đã thành công; không còn việc cần xử lý | Nguồn kết thúc theo hợp đồng và các phần tử còn lại được xử lý xong |
| **Lỗi** | Một tác vụ/sink thất bại, job không thể hoàn thành theo chính sách | Subscription/job báo lỗi hoặc không thể khôi phục; có thể restart theo chính sách |
| **Hủy** | Người dùng hoặc hệ thống yêu cầu bỏ phần việc còn lại | Subscriber dừng nhận hoặc runtime shutdown; cần đóng tài nguyên |
| **Dừng có kiểm soát** | Có thể dừng sau khi hoàn thành phần đã nhận, tùy hợp đồng | Ngừng lấy dữ liệu mới, xử lý phần đang chờ, snapshot/commit nếu được hỗ trợ |

Trong một hệ phân tán, hủy và dừng có kiểm soát có thể mất thời gian vì task đang làm, dữ liệu đang truyền và thao tác sink đang chờ xác nhận. Gọi `cancel` không đồng nghĩa mọi thread hoặc yêu cầu I/O dừng ngay lập tức. Cần phân biệt **yêu cầu dừng đã gửi** với **toàn bộ worker đã dừng và giải phóng tài nguyên**.

### Một sơ đồ vòng đời tổng quát

```mermaid
stateDiagram-v2
    [*] --> Starting
    Starting --> Running
    Running --> Running: có dữ liệu / tạm rảnh / chờ demand
    Running --> Draining: end-of-input hoặc yêu cầu dừng có kiểm soát
    Draining --> Succeeded: xử lý và ghi thành công
    Running --> Failed: lỗi không phục hồi
    Draining --> Failed: lỗi không phục hồi
    Running --> Cancelled: hủy
    Draining --> Cancelled: hủy
    Succeeded --> [*]
    Failed --> [*]
    Cancelled --> [*]
```

Với luồng không có điểm cuối tự nhiên, nhánh `Running → Draining → Succeeded` chỉ xảy ra nếu có một điều kiện kết thúc hợp lệ hoặc chính sách dừng cho phép tuyên bố hoàn tất. Nhiều hệ streaming sẽ gọi kết cục dừng theo yêu cầu là `CANCELLED` hoặc `STOPPED`, thay vì `SUCCEEDED`.

## 12. Theo dõi sự sống của pipeline khi vận hành

Hệ thống cần các metric khác nhau cho batch hữu hạn và streaming:

| Quan sát | Batch hữu hạn | Streaming dài hạn |
| --- | --- | --- |
| Tiến độ nguồn | Số bản ghi/tệp đã đọc trên tổng số dự kiến | Offset, tốc độ đầu vào, thời gian từ bản ghi mới nhất |
| Tiến độ xử lý | Task còn chờ, đang chạy, đã hoàn tất | Tốc độ vào/ra, số task đang xử lý, độ trễ |
| Backlog | Số phần tử còn chờ trước khi hoàn tất | Queue depth, consumer lag, buffer occupancy |
| Điểm đồng bộ | Stage, join và sink cuối đã hoàn tất chưa? | Window trigger, watermark, barrier, checkpoint |
| Kết thúc / sự cố | `SUCCEEDED`, `FAILED`, `CANCELLED` | `RUNNING`, `BACKPRESSURED`, `RESTARTING`, `STOPPED` |
| Tính đúng đắn | Kiểm tra tổng số kết quả và kết quả ghi | Kiểm tra duplicate/missing, late events, trạng thái khi restart |

Một nguồn không gửi dữ liệu mới trong vài phút có thể là bình thường ở một ứng dụng thưa sự kiện; ở ứng dụng giao dịch nhiều sự kiện/giây, điều tương tự có thể là sự cố. Đừng chỉ dựa vào "không có dữ liệu" để phán đoán kết thúc. Hãy đối chiếu tình trạng nguồn, subscription, heartbeat, watermark, queue, error và tài nguyên.

Khi hệ thống báo `RUNNING` nhưng không ra kết quả, nên phân tích theo thứ tự: **nguồn có dữ liệu không → dữ liệu đã tới toán tử chưa → toán tử đang đợi điều kiện gì → downstream có đang backpressured không → sink có lỗi hoặc bị chặn không**.

## 13. Bài tập tình huống

### Tình huống A — Batch báo cáo

Pipeline: `ReadLogs → Parse → GroupByService → Count → WriteReport`. Nguồn đã đọc hết 20 GB log; mọi worker đọc đều báo xong. Nhưng `WriteReport` đang retry do lỗi cơ sở dữ liệu.

**Hỏi:** Đã có thể đánh dấu `SUCCEEDED` chưa?

**Đáp án gợi ý:** Chưa. Nguồn kết thúc chỉ chứng tỏ không có đầu vào mới; sink bắt buộc vẫn chưa xác nhận ghi thành công. Tùy chính sách, job phải tiếp tục retry có giới hạn hoặc chuyển sang `FAILED`.

### Tình huống B — Streaming rảnh 10 phút

Pipeline: `MQ → Validate → Alert` không phát cảnh báo trong 10 phút, nhưng kết nối MQ vẫn còn, subscription đang hoạt động và không có lỗi.

**Hỏi:** Có thể tự đóng pipeline không?

**Đáp án gợi ý:** Không có đủ căn cứ. Việc không phát kết quả có thể do nguồn không có sự kiện hoặc không có sự kiện thỏa điều kiện cảnh báo. Cần kiểm tra trạng thái nguồn và hợp đồng vận hành; bản thân trạng thái rảnh không phải tín hiệu hoàn tất.

### Tình huống C — Cửa sổ đã xuất kết quả

Pipeline tính tổng số yêu cầu mỗi phút. Hệ thống đã phát kết quả cho `[10:00,10:01)`, nhưng vẫn nhận sự kiện có timestamp `10:01:20`.

**Hỏi:** Job đã hoàn thành chưa?

**Đáp án gợi ý:** Chưa. Đây chỉ là kết quả của **một cửa sổ**; luồng và các cửa sổ kế tiếp vẫn tiếp tục. Cần có chính sách late events nếu sự kiện có timestamp cũ đến sau watermark.

### Tình huống D — Consumer dừng giữa luồng

Subscriber gọi `cancel()` sau 1.000 phần tử; bên producer vẫn còn phần tử trong buffer.

**Hỏi:** `cancel` có đồng nghĩa producer gửi `onComplete` và mọi tác vụ đã kết thúc?

**Đáp án gợi ý:** Không. Hủy biểu thị consumer không còn nhu cầu; các tác vụ và bản ghi đang in-flight cần được xử lý theo cơ chế thư viện và chính sách dừng của hệ thống. Phải theo dõi việc giải phóng tài nguyên riêng.

## 14. Ghi nhớ khi thiết kế dataflow

1. **Xác định đơn vị kết thúc:** hoàn thành một task, một stage, một window, một batch hay toàn bộ lần chạy?
2. **Xác định nguồn hữu hạn hay vô hạn:** có EOF/end-of-input thật sự hay chỉ là khoảng thời gian nguồn tạm rảnh?
3. **Định nghĩa output contract:** kết quả nào phải có và cần mức xác nhận ghi nào để coi là thành công?
4. **Phân biệt kết cục:** hoàn tất, lỗi, hủy và dừng có kiểm soát có ngữ nghĩa khác nhau.
5. **Thiết kế điều tiết lưu lượng:** giới hạn hàng đợi và in-flight tasks để luồng có thể chạy lâu dài.
6. **Định nghĩa window/event time:** tín hiệu watermark và kết thúc cửa sổ không đồng nghĩa kết thúc toàn bộ streaming job.
7. **Chuẩn bị khôi phục:** checkpoint hỗ trợ phục hồi; checkpoint không phải thông báo hoàn thành.
8. **Quan sát runtime:** theo dõi trạng thái, backlog, độ trễ, lỗi, watermark và tiến độ sink thay vì chỉ xem CPU hoặc log thông báo.

**Kết luận:** với dataflow hữu hạn, việc hoàn thành cần dựa trên **toàn bộ phụ thuộc và đầu ra bắt buộc**, không chỉ lúc nguồn ngừng gửi. Với dataflow không kết thúc, hệ thống duy trì **vòng đời xử lý và kiểm soát lưu lượng** cho đến khi có sự kiện dừng hợp lệ; từng phần tử, cửa sổ hoặc checkpoint có thể hoàn tất trong khi toàn bộ luồng vẫn tiếp tục. Hiểu đúng khác biệt này giúp xây dựng pipeline có thể xác định kết quả, chống nghẽn và phục hồi an toàn.
