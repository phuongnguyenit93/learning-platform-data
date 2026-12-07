# Truyền dữ liệu chủ động (push) và lấy dữ liệu theo nhu cầu (pull)

Trong dataflow programming, các nút của đồ thị trao đổi dữ liệu qua những cạnh có hướng. Nhưng biết **dữ liệu đi từ nút A sang nút B** vẫn chưa đủ để hiểu cách hệ thống thực thi: ai quyết định thời điểm chuyển dữ liệu, tốc độ phát phụ thuộc vào ai, và điều gì xảy ra khi B chậm hơn A?

Hai cách tổ chức phổ biến là:

- **Push (đẩy chủ động):** phía nguồn chủ động phát dữ liệu hoặc thông báo đến phía nhận khi có kết quả. Phía nhận phản ứng với dữ liệu được gửi đến.
- **Pull (lấy theo nhu cầu):** phía nhận chủ động yêu cầu hoặc lấy phần dữ liệu kế tiếp khi nó sẵn sàng xử lý.

Trong thực tế còn có **push được điều tiết bằng nhu cầu**: phía nhận đăng ký và thông báo có thể nhận bao nhiêu phần tử; phía nguồn chủ động phát các phần tử trong giới hạn đó. Reactive Streams sử dụng mô hình này. Vì thế không nên đồng nhất một API có `onNext()` với “push không kiểm soát”, hoặc đồng nhất `request(n)` với việc đồng bộ gọi `next()`.

Bài học thuộc chương **Ngữ nghĩa thực thi** của module `DATAFLOW_PROGRAMMING`. Hiểu push và pull giúp thiết kế pipeline, ghép luồng, lập lịch, backpressure, truyền dữ liệu phân tán, cũng như lựa chọn giữa `CompletableFuture` và Reactive Streams.

## 1. Cùng một cạnh, hai cách điều khiển luồng dữ liệu

Giả sử tác vụ `P` đọc các sự kiện cảm biến và `C` ghi từng sự kiện vào kho dữ liệu:

```mermaid
flowchart LR
    P["P: Nguồn sự kiện"] -->|"Event"| C["C: Xử lý và ghi"]
```

Đồ thị cho biết **hướng phụ thuộc/truyền dữ liệu**. Nó không nói `P` sẽ gọi callback của `C`, hay `C` sẽ gọi `poll()` để lấy sự kiện từ `P`.

Để mô tả ngữ nghĩa thực thi, cần trả lời ba câu hỏi:

1. **Ai khởi phát việc chuyển phần tử?** Producer phát trước, hay consumer yêu cầu trước?
2. **Nếu consumer chưa sẵn sàng thì sao?** Chặn nguồn, chờ trong buffer, giảm tốc, bỏ dữ liệu hay báo lỗi?
3. **Khi nào có quyền phát tiếp?** Ngay khi producer tạo dữ liệu, sau một lời gọi pull mới, hay sau khi có thêm `demand`?

Những lựa chọn này ảnh hưởng trực tiếp đến **độ trễ**, **thông lượng**, **số phần tử đang chờ (in-flight)** và **bộ nhớ**.

## 2. Push: nguồn chủ động phát dữ liệu

Trong mô hình push, producer không phải đợi consumer gọi lấy từng phần tử theo giao thức pull. Khi có dữ liệu, producer có thể chủ động gửi tới callback, subscriber, queue hoặc một đầu nhận khác.

```mermaid
sequenceDiagram
    participant P as Producer
    participant C as Consumer
    Note over P: Tạo phần tử A
    P->>C: onNext(A) / gửi A
    Note over P: Tạo phần tử B
    P->>C: onNext(B) / gửi B
    Note over C: Xử lý các phần tử nhận được
```

Hình này minh họa **push thuần theo phía nguồn**, chưa thể hiện cơ chế điều tiết tải. Tùy công nghệ, lời gửi có thể là cuộc gọi đồng bộ trong cùng stack, một sự kiện bất đồng bộ hoặc thao tác ghi vào hàng đợi.

### Ưu điểm

- **Phản hồi nhanh với sự kiện:** producer có thể thông báo ngay khi dữ liệu xuất hiện, không cần đợi chu kỳ kiểm tra tiếp theo.
- **Tự nhiên với nguồn phát sự kiện:** UI event, thay đổi trạng thái, thông báo mạng và nhiều pipeline streaming thường được mô tả bằng callback hoặc subscription.
- **Dễ ghép các giai đoạn phát hiện → biến đổi → phát tiếp:** mỗi toán tử nhận một phần tử rồi tạo đầu ra cho toán tử kế tiếp.

### Giới hạn

Push **không tự bảo đảm** consumer xử lý kịp dữ liệu. Nếu producer phát nhanh hơn, hệ thống phải có cơ chế đệm, chặn, giảm tốc hoặc xử lý quá tải. Một callback được gọi nhanh không có nghĩa công việc bên trong callback đã hoàn tất, nhất là khi nó chỉ đẩy thêm nhiệm vụ vào executor.

Push cũng không đồng nghĩa với **đa luồng**: việc gọi đồng bộ `listener.onEvent(event)` vẫn là push về mặt hướng điều khiển, dù producer và consumer chạy trên cùng một thread.

### Ví dụ đơn giản: nguồn đẩy vào callback

```java
import java.util.List;
import java.util.function.Consumer;

public class PushCallbackDemo {
    static void emitEvents(Consumer<String> receiver) {
        for (String event : List.of("A", "B", "C")) {
            receiver.accept(event); // Nguồn chủ động gửi.
        }
    }

    public static void main(String[] args) {
        emitEvents(event -> System.out.println("Nhận: " + event));
    }
}
```

`emitEvents` quyết định khi nào gọi `receiver.accept(...)`. Ví dụ này là **push đồng bộ**: nếu callback chậm, lời gọi `accept()` cũng chậm và producer chờ ngay trong cùng thread. Nếu thay callback bằng một hàng đợi không giới hạn và producer không chờ, rủi ro dồn dữ liệu mới xuất hiện rõ rệt.

## 3. Pull: phía nhận yêu cầu dữ liệu khi sẵn sàng

Trong mô hình pull, consumer quyết định khi nào gọi `next()`, `read()`, `poll()` hoặc API tương tự để nhận dữ liệu.

```mermaid
sequenceDiagram
    participant C as Consumer
    participant P as Producer / nguồn dữ liệu
    C->>P: next() / poll()
    P-->>C: phần tử A
    Note over C: Xử lý A xong
    C->>P: next() / poll()
    P-->>C: phần tử B
    Note over C: Xử lý B xong
```

Ở đây consumer chỉ kéo phần tử kế tiếp khi nó có khả năng tiếp tục. Với iterator đồng bộ, lời gọi `next()` có thể trả về ngay một giá trị đã có; với nguồn từ xa, `poll()` có thể phải chờ, trả về rỗng hoặc trả về một batch tùy API.

### Ưu điểm

- **Consumer kiểm soát nhịp lấy dữ liệu:** có thể tạm dừng yêu cầu khi đang bận.
- **Hạn chế lượng công việc đồng thời ở tầng lấy dữ liệu:** khi mỗi lần chỉ lấy một phần tử và xử lý xong mới gọi tiếp, lượng dữ liệu phía consumer đang xử lý dễ theo dõi.
- **Dễ batch và chia lịch:** worker có thể `poll(100)` rồi xử lý hoặc commit theo lô.

### Giới hạn

- Nếu nguồn có sự kiện mới nhưng consumer chưa gọi lấy, dữ liệu có thể phải **chờ** hoặc được lưu ở phía nguồn.
- Polling liên tục khi không có dữ liệu gây lãng phí; polling quá thưa tăng độ trễ.
- Với nguồn ở xa, mỗi lượt pull có thể phát sinh round trip; lấy theo batch hoặc cho phép nhiều yêu cầu đang chờ có thể cải thiện thông lượng.

**Pull cũng không tự giải quyết áp lực toàn hệ thống.** Nếu producer tạo dữ liệu liên tục ở phía upstream, dữ liệu chưa được pull vẫn phải được giữ, chặn hoặc loại bỏ ở đâu đó. Kênh có dung lượng hữu hạn và hợp đồng xử lý quá tải vẫn cần được thiết kế.

### Ví dụ đơn giản: consumer kéo từ `Iterator`

```java
import java.util.Iterator;
import java.util.List;

public class PullIteratorDemo {
    public static void main(String[] args) {
        Iterator<String> source =
                List.of("A", "B", "C").iterator();

        while (source.hasNext()) {
            String event = source.next(); // Consumer chủ động lấy.
            System.out.println("Xử lý: " + event);
        }
    }
}
```

`Iterator` là ví dụ gần gũi về **pull đồng bộ** trong một tiến trình. Nó không đại diện đầy đủ cho pull phân tán: nếu đọc từ mạng, ta còn phải định nghĩa timeout, batch, retry, offset và cách lưu dữ liệu khi chưa có yêu cầu.

## 4. Đặt push và pull cạnh nhau

| Tiêu chí | Push chủ động | Pull theo nhu cầu |
|---|---|---|
| Bên khởi phát chuyển dữ liệu | Producer | Consumer |
| API điển hình | `onEvent(event)`, `onNext(item)` trong mô hình phát chủ động | `next()`, `read()`, `poll()` |
| Độ trễ khi vừa có dữ liệu | Có thể thấp nếu kênh sẵn sàng | Phụ thuộc thời điểm yêu cầu và chính sách chờ |
| Điều tiết tốc độ | Cần thêm tín hiệu, chặn, buffer hoặc chính sách quá tải | Consumer kiểm soát việc yêu cầu; upstream vẫn cần bảo vệ |
| Số phần tử đang chờ | Phụ thuộc buffer và cách producer phát | Phụ thuộc số lượt pull, batch và lưu trữ ở nguồn |
| Ứng dụng thường gặp | Callback, event notification, source-driven event streaming | Iterator, file reader, cursor, batch polling |
| Rủi ro thường gặp | Producer lấn át consumer | Polling tốn chi phí, yêu cầu thưa tăng độ trễ |

**Không có kiểu nào mặc định nhanh hơn.** Trong cùng một ứng dụng, có thể dùng push ở giai đoạn nhận tín hiệu, pull ở giai đoạn đọc batch và một cơ chế yêu cầu nhu cầu ở giai đoạn stream qua mạng.

## 5. Reactive Streams: push dữ liệu theo nhu cầu đã được cấp

Reactive Streams kết hợp ưu điểm của hai hướng: **consumer cấp quyền nhận** thông qua demand; sau đó **publisher chủ động phát** phần tử bằng các tín hiệu bất đồng bộ. Java cung cấp các interface trong `java.util.concurrent.Flow`.

Các thành phần chính:

- `Flow.Publisher<T>`: nguồn dữ liệu, cho phép subscriber đăng ký.
- `Flow.Subscriber<T>`: nhận `onSubscribe`, `onNext`, `onError` và `onComplete`.
- `Flow.Subscription`: đại diện quan hệ đăng ký, cung cấp `request(n)` và `cancel()`.
- `Flow.Processor<T,R>`: vừa là subscriber đầu vào vừa là publisher đầu ra, dùng cho một giai đoạn chuyển đổi trong pipeline.

```mermaid
sequenceDiagram
    participant S as Subscriber
    participant P as Publisher
    S->>P: subscribe(subscriber)
    P->>S: onSubscribe(subscription)
    S->>P: request(2)
    P->>S: onNext(A)
    P->>S: onNext(B)
    Note over P: Chưa có demand mới
    S->>P: request(1)
    P->>S: onNext(C)
    P->>S: onComplete() nếu đã kết thúc
```

Trong ví dụ, subscriber cấp tổng cộng **ba quyền nhận phần tử**: hai từ `request(2)` và một từ `request(1)`. Publisher tuân thủ giao thức không được gọi `onNext` vượt quá demand đã cấp. Nếu còn phần tử ở nguồn nhưng demand bằng 0, publisher phải chờ thêm quyền, hoặc xử lý dữ liệu phía nguồn theo chính sách riêng.

Đây là điểm rất dễ hiểu sai:

- `request(1)` **không tương đương** lời gọi đồng bộ `next()` trả ngay phần tử.
- `request(n)` cấp **quyền phát tối đa n phần tử**, không yêu cầu publisher phải có sẵn hoặc phát đủ n phần tử ngay lập tức.
- Subscriber không chọn trực tiếp thời điểm gọi từng `onNext`; publisher phát bất đồng bộ trong giới hạn demand.
- `request(n)` là cơ chế **backpressure theo giao thức** giữa publisher và subscriber. Nó không bảo đảm nguồn vật lý bên ngoài tự dừng, và cũng không bảo đảm không có buffer nội bộ.

Nếu subscriber xử lý một phần tử, chỉ gọi `request(1)` khi đã sẵn sàng phần tử kế tiếp, mức độ tiêu thụ thường được giới hạn rõ. Nếu subscriber yêu cầu một batch lớn trước, có thể tăng thông lượng nhưng cũng tăng lượng dữ liệu được phép chuyển tới.

### Backpressure có phải chỉ là pull?

Không. **Pull đồng bộ** thường được điều khiển bởi lời gọi lấy dữ liệu từ consumer. **Backpressure** là khả năng truyền thông tin về sức chứa của downstream ngược về upstream để upstream điều chỉnh tốc độ hoặc lượng dữ liệu đang chuyển. `request(n)` là một cách thể hiện backpressure bằng **demand**, trong khi queue có dung lượng hữu hạn và thao tác `put()` chặn producer là một cách khác. Hai cơ chế có thể cùng tồn tại.

Ví dụ, với một pipeline:

```mermaid
flowchart LR
    A["Nguồn A"] --> B["Parse B"]
    B --> C["Validate C"]
    C --> D["Ghi D"]
    D -.->|"Tín hiệu demand ngược chiều"| C
    C -.->|"Điều tiết upstream"| B
    B -.->|"Điều tiết upstream"| A
```

Dữ liệu đi **từ trái sang phải**, còn tín hiệu về khả năng tiếp nhận lan truyền **từ downstream về upstream**. Nếu `D` chậm, backpressure chỉ bảo vệ toàn tuyến khi các giai đoạn `C`, `B` và `A` thực sự tôn trọng tín hiệu này. Một toán tử tự tạo hàng đợi không giới hạn ở giữa có thể phá vỡ giới hạn bộ nhớ mong muốn.

## 6. Ví dụ Java: `Flow` điều tiết việc phát bằng `request(1)`

Ví dụ độc lập sau dùng `SubmissionPublisher` để phát các số nguyên và một subscriber nhận từng số một. Subscriber xử lý xong phần tử hiện tại mới yêu cầu thêm phần tử kế tiếp.

```java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Flow;
import java.util.concurrent.SubmissionPublisher;
import java.util.concurrent.TimeUnit;

public class DemandControlledFlowDemo {
    public static void main(String[] args) {
        ExecutorService executor = Executors.newFixedThreadPool(2);
        CompletableFuture<Void> finished = new CompletableFuture<>();

        try {
            try (SubmissionPublisher<Integer> publisher =
                         new SubmissionPublisher<>(executor, 4)) {

                publisher.subscribe(new Flow.Subscriber<Integer>() {
                    private Flow.Subscription subscription;

                    @Override
                    public void onSubscribe(Flow.Subscription s) {
                        subscription = s;
                        s.request(1); // Ban đầu chỉ cấp một quyền nhận.
                    }

                    @Override
                    public void onNext(Integer value) {
                        try {
                            // Giả lập một consumer xử lý chậm.
                            Thread.sleep(80);
                            System.out.println("Đã xử lý: " + value);
                            subscription.request(1); // Xong mới cấp tiếp.
                        } catch (InterruptedException ex) {
                            Thread.currentThread().interrupt();
                            subscription.cancel();
                            finished.completeExceptionally(ex);
                        }
                    }

                    @Override
                    public void onError(Throwable error) {
                        finished.completeExceptionally(error);
                    }

                    @Override
                    public void onComplete() {
                        finished.complete(null);
                    }
                });

                for (int i = 1; i <= 10; i++) {
                    publisher.submit(i); // Producer chủ động nộp dữ liệu.
                }
                publisher.close(); // Ngừng nộp, cho phép luồng hoàn tất.
                finished.orTimeout(5, TimeUnit.SECONDS).join();
            }
        } finally {
            executor.shutdown();
        }
    }
}
```

Lưu mã thành `DemandControlledFlowDemo.java` rồi chạy `javac DemandControlledFlowDemo.java` và `java DemandControlledFlowDemo` (Java 17 trở lên). Khi chạy thành công, chương trình in lần lượt `Đã xử lý: 1` đến `Đã xử lý: 10`.

**Cách đọc ngữ nghĩa:**

1. `publisher.submit(i)` nghĩa là nguồn **chủ động nộp** phần tử; đây là phần push.
2. `subscription.request(1)` nghĩa là subscriber **cấp nhu cầu** tối đa một phần tử mới; đây là phần điều tiết theo downstream.
3. `onNext(value)` được gọi khi publisher có phần tử và đủ demand. Subscriber xử lý xong mới cấp tiếp nhu cầu.
4. `SubmissionPublisher` có **buffer nội bộ** (ở đây khai báo dung lượng tối đa 4 cho subscriber, dung lượng thực tế có thể được điều chỉnh theo triển khai). `submit()` có thể chặn khi buffer đầy. Do đó `request(1)` không đồng nghĩa producer chỉ có thể tạo một phần tử trong toàn hệ thống.
5. `finished` giúp ví dụ đợi tín hiệu `onComplete` hoặc nhận lỗi trước khi kết thúc.

`SubmissionPublisher` dùng ở đây để minh họa API `Flow`, **không phải** một message broker bền vững. Ví dụ không cung cấp checkpoint, retry bền vững, exactly-once hay lưu lại dữ liệu sau khi ứng dụng chết. Trong hệ thống thật còn cần chính sách timeout, hủy, lỗi và quản lý tài nguyên cho các tác vụ I/O.

## 7. Backpressure: điều gì xảy ra khi nguồn nhanh hơn phía nhận?

Giả sử nguồn tạo trung bình `λ = 600` bản ghi/giây, còn bước ghi chỉ xử lý ổn định `μ = 400` bản ghi/giây. Nếu producer tiếp tục phát không giới hạn và không làm rơi dữ liệu:

```text
Tốc độ tăng backlog ≈ λ - μ = 600 - 400 = 200 bản ghi/giây.
```

Với buffer hữu hạn 1.000 bản ghi và ban đầu rỗng, trong mô hình tốc độ không đổi:

```text
Thời gian đầy buffer ≈ 1.000 / 200 = 5 giây.
```

| Chính sách khi consumer chậm | Hệ quả |
|---|---|
| Buffer không giới hạn | Trì hoãn quá tải nhưng có nguy cơ dùng hết bộ nhớ và tăng latency |
| Buffer hữu hạn + producer chờ | Bảo vệ bộ nhớ; có thể lan áp lực ngược lên nguồn |
| Pull khi consumer sẵn sàng | Consumer kiểm soát lượng lấy; nguồn phải giữ, chặn hoặc bỏ phần dữ liệu chưa lấy |
| `request(n)` trong Reactive Streams | Giới hạn lượng `onNext` phát theo nhu cầu; upstream cần tuân thủ quy tắc |
| Drop / sample / latest-only | Có thể phù hợp dữ liệu thời gian thực chấp nhận mất mẫu; không phù hợp sự kiện phải lưu đầy đủ |
| Thêm worker / partition | Tăng năng lực tiêu thụ nếu công việc có thể song song và bottleneck được giải quyết |

Con số 5 giây chỉ là phép tính minh họa. Trong thực tế tốc độ biến động, buffer có thể đã chứa dữ liệu, producer có thể bị chặn và các giai đoạn khác cũng có hàng đợi. Cần theo dõi **tốc độ đến, tốc độ xử lý, độ sâu queue, thời gian chờ, số phần tử in-flight và độ trễ đầu cuối**, thay vì chỉ xem thông lượng trung bình.

Tăng buffer giúp chịu tải đột biến trong khoảng thời gian ngắn; nó không giải quyết chênh lệch tốc độ kéo dài. Nếu yêu cầu giữ mọi sự kiện, kiến trúc phải có khả năng lưu trữ đáng tin cậy và cơ chế giảm tốc hoặc tăng năng lực xử lý.

## 8. Lập lịch, ghép luồng và phân tán: push/pull tạo ra khác biệt gì?

### 8.1. Lập lịch và sử dụng CPU

Ở **push**, nguồn có thể kích hoạt xử lý ngay khi dữ liệu sẵn sàng. Nếu downstream là công việc nặng, phải giới hạn số callback/task được phép xử lý đồng thời, tránh tạo một task cho mỗi phần tử mà không có giới hạn.

Ở **pull**, worker có thể chọn thời điểm lấy batch mới sau khi hoàn thành batch cũ. Nhờ vậy dễ đặt mức concurrency trên số vòng poll hoặc batch, nhưng phải quản lý việc polling rỗng và timeout để tránh tiêu tốn CPU.

Trong cả hai mô hình, lựa chọn executor và thread chỉ quyết định nơi chạy việc; nó **không thay thế** việc định nghĩa kích thước buffer và giới hạn concurrency.

### 8.2. Fan-in: ghép nhiều nguồn

Giả sử cần ghép dữ liệu **đơn hàng** với dữ liệu **thanh toán**. Hai luồng không đồng bộ có thể đưa phần tử đến ở thời điểm khác nhau:

```mermaid
flowchart LR
    O["Luồng đơn hàng"] --> J["Join theo orderId"]
    P["Luồng thanh toán"] --> J
    J --> R["Đơn hàng đã ghép"]
```

Với push, toán tử join nhận sự kiện từ từng phía và phải lưu trạng thái chờ bên còn thiếu. Với pull, toán tử có thể yêu cầu dữ liệu từ từng nguồn, nhưng vẫn cần quyết định **lấy từ nguồn nào trước** và cách ghép phần tử. Nếu cứ chờ một nhánh chậm, nhánh còn lại có thể bị dồn đọng.

Quy tắc join theo khóa, cửa sổ thời gian, timeout và xử lý dữ liệu đến muộn phải được xác định riêng. Chỉ chọn push hay pull không giải quyết được việc ghép đúng các phần tử.

### 8.3. Hệ thống phân tán

Trong kiến trúc phân tán, push có thể là producer gửi message vào broker/consumer; pull có thể là consumer gọi poll broker để nhận batch. Cả hai đều phải trả lời:

- **Acknowledgement/offset:** đã nhận dữ liệu khác với đã xử lý thành công ở nghiệp vụ.
- **Retry và idempotency:** xử lý lặp lại có tạo tác dụng phụ trùng không?
- **Ordering:** thứ tự được bảo đảm trong một partition hay trên toàn bộ hệ thống?
- **Backlog và lưu trữ:** khi consumer tạm ngừng, phía nào chịu trách nhiệm giữ dữ liệu?
- **Timeout và reconnect:** khi mạng lỗi, producer/consumer biết phần tử đã được giao đến đâu?

Một broker hỗ trợ consumer poll vẫn có thể nhận dữ liệu do upstream push vào. **Push và pull mô tả một ranh giới giao tiếp cụ thể**, nên toàn bộ hệ thống thường có nhiều ranh giới với các cơ chế khác nhau.

## 9. Phân biệt `CompletableFuture` với luồng phần tử

`CompletableFuture<T>` đại diện cho **một kết quả sẽ hoàn tất** trong tương lai. Khi kết quả sẵn sàng, các bước phụ thuộc có thể được kích hoạt:

```java
CompletableFuture<String> result =
        CompletableFuture.supplyAsync(() -> "dữ liệu")
                .thenApply(value -> value.toUpperCase());

System.out.println(result.join());
```

Đoạn này có tính **dataflow theo phụ thuộc kết quả**: `thenApply` chỉ biến đổi khi future trước hoàn tất thành công. Nhưng nó không phải giao thức cho một luồng vô hạn gồm nhiều phần tử, không có cơ chế `request(n)` và không tự điều tiết số tác vụ `supplyAsync` được tạo.

Ngược lại, `Flow.Publisher<T>` mô tả chuỗi phần tử và tín hiệu kết thúc/lỗi; subscriber có thể yêu cầu từng phần tử hoặc theo batch. Nếu xử lý phần tử bất đồng bộ ở downstream, cần điều phối demand theo **số công việc thực sự còn khả năng nhận**, không chỉ gọi `request(1)` ngay sau khi ném công việc vào queue không giới hạn.

Một hệ thống có thể dùng cả hai: `CompletableFuture` cho một tác vụ I/O riêng lẻ và Reactive Streams cho luồng các yêu cầu hoặc sự kiện đi qua nhiều giai đoạn.

## 10. Chọn mô hình phù hợp

Khi thiết kế một cạnh trong đồ thị dataflow, nên xác định **ngữ nghĩa cần bảo đảm** trước khi chọn API.

| Tình huống | Hướng tiếp cận thường phù hợp | Điểm cần kiểm tra |
|---|---|---|
| UI có sự kiện click hoặc thay đổi trạng thái | Push callback/event | Không xử lý nặng làm nghẽn UI thread |
| Đọc dữ liệu từ collection hoặc file theo vòng lặp | Pull iterator/reader | Bộ nhớ và thời gian xử lý từng phần tử |
| Worker đọc batch từ một broker theo tốc độ của mình | Pull/poll theo lô | Poll interval, offset, retry, backlog |
| Pipeline sự kiện liên tục cần điều tiết downstream | Push có demand/backpressure | `request(n)`, buffer, hủy, lỗi, executor |
| Một phép tính chỉ chạy sau khi hai kết quả sẵn sàng | `CompletableFuture` hoặc DAG task | Phụ thuộc, lỗi, timeout, concurrency |
| Luồng telemetry có thể bỏ mẫu cũ khi quá tải | Push hoặc pull kèm chính sách latest/drop | Có thực sự được phép mất dữ liệu không? |

Một số nguyên tắc thiết kế có thể áp dụng ở cả ba cách (push, pull, push có demand):

1. **Ràng buộc số phần tử đang chờ:** định nghĩa capacity và số tác vụ in-flight tối đa.
2. **Xác định ngữ nghĩa mất dữ liệu:** đầy buffer thì chặn, retry, bỏ mẫu hay thất bại?
3. **Kiểm soát ranh giới đồng bộ/bất đồng bộ:** callback có thể chặn producer, còn executor có thể che giấu queue đang tăng.
4. **Phân biệt kết thúc luồng với lỗi:** không coi việc không có phần tử mới là đã hoàn tất.
5. **Đo từ đầu đến cuối:** throughput cao nhưng queue tồn đọng lớn vẫn có thể dẫn tới latency không chấp nhận được.

## 11. Bài tập vận dụng

Một ứng dụng nhận sự kiện cảm biến với tốc độ trung bình **900 phần tử/giây** và lưu vào cơ sở dữ liệu có khả năng ghi **600 phần tử/giây**. Một số phút hệ thống tăng tải; dữ liệu **không được phép mất**.

Hãy trả lời:

1. Nếu dùng push thuần, producer ghi vào queue không giới hạn, tốc độ backlog sẽ tăng bao nhiêu trong giai đoạn tải như trên?
2. Nếu queue hữu hạn có 1.200 chỗ, ban đầu rỗng và tốc độ không đổi, theo mô hình lý tưởng bao lâu queue sẽ đầy?
3. Nếu consumer dùng `Flow.Subscription.request(1)`, publisher có được gọi hai `onNext` liên tiếp khi chưa có demand mới không?
4. Liệu `request(1)` có bảo đảm nguồn cảm biến vật lý ngừng phát khi cơ sở dữ liệu chậm không?
5. Trong hệ thống yêu cầu không mất dữ liệu, khi downstream chậm kéo dài nên xác định những cơ chế nào?

**Đáp án gợi ý:**

1. Backlog tăng khoảng `900 - 600 = 300 phần tử/giây`.
2. Khoảng `1.200 / 300 = 4 giây`, chưa tính biến động, buffer ở các tầng khác và chi phí điều phối.
3. Không. Publisher tuân thủ giao thức chỉ được phát theo lượng demand đã cấp; muốn nhận thêm cần có quyền yêu cầu mới.
4. Không. Nguồn vật lý có thể tiếp tục sinh dữ liệu; cần cơ chế lan truyền điều tiết, lưu trữ hoặc xử lý quá tải tại ranh giới nguồn.
5. Cần xác định buffer hữu hạn và lưu trữ bền vững, khả năng chặn/giảm tốc nguồn, retry, acknowledgement, giới hạn concurrency, idempotency và kế hoạch tăng năng lực consumer.

### Ghi nhớ

**Push** trả lời “khi dữ liệu sẵn sàng, nguồn sẽ chủ động phát như thế nào?”. **Pull** trả lời “khi phía nhận sẵn sàng, nó sẽ lấy phần tiếp theo như thế nào?”. **Reactive Streams** cho phép publisher phát dữ liệu trong phạm vi **demand** mà subscriber đã cấp. Khi thiết kế luồng dataflow, cần mô tả rõ **ai điều khiển nhịp truyền**, **dữ liệu chờ ở đâu**, **giới hạn bao nhiêu**, và **cách xử lý khi hai phía chạy khác tốc độ**.
