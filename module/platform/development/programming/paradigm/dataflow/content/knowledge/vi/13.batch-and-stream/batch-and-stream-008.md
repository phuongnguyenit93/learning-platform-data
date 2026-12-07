# Kết thúc đầu vào, dữ liệu nhàn rỗi và tín hiệu hoàn thành

## 1. Vì sao phải phân biệt kết thúc với dữ liệu nhàn rỗi?

Trong **DATAFLOW_PROGRAMMING**, dữ liệu có thể được xử lý theo lô (*batch*) hoặc đến liên tục theo luồng (*stream*). Một nút downstream cần biết khi nào còn có thể nhận thêm dữ liệu, khi nào nguồn đã kết thúc thật sự và khi nào chỉ đang tạm thời không có bản ghi mới. Nếu nhầm lẫn các trạng thái này, pipeline có thể phát kết quả quá sớm, giữ tài nguyên mãi mãi hoặc loại bỏ dữ liệu đến muộn.

Ví dụ một job đọc file CSV có thể xác định kết thúc khi đã đọc hết file. Ngược lại, một consumer nhận sự kiện từ thiết bị IoT có thể không nhận dữ liệu trong 30 giây vì thiết bị đang im lặng, mất kết nối hoặc chỉ gửi khi có thay đổi. Khoảng thời gian không có bản ghi không đủ để kết luận luồng đã kết thúc.

Ba khái niệm cần tách biệt:

- **End-of-input / end-of-stream:** nguồn đã tuyên bố không còn dữ liệu nào thuộc phạm vi luồng này sẽ được phát.
- **Idle:** nguồn vẫn tồn tại nhưng chưa phát dữ liệu trong một khoảng thời gian.
- **Completion:** một tác vụ hoặc pipeline đã hoàn tất theo hợp đồng, bao gồm xử lý dữ liệu, lỗi, commit và các bước kết thúc cần thiết.

```mermaid
stateDiagram-v2
    [*] --> Active
    Active --> Idle: Không có dữ liệu trong một khoảng thời gian
    Idle --> Active: Dữ liệu mới đến
    Active --> Completed: End-of-input hợp lệ
    Idle --> Completed: Nguồn phát tín hiệu kết thúc
    Active --> Failed: Lỗi không thể tiếp tục
    Idle --> Failed: Lỗi nguồn / timeout theo chính sách
    Active --> Cancelled: Yêu cầu hủy
    Idle --> Cancelled: Yêu cầu hủy
    Completed --> [*]
    Failed --> [*]
    Cancelled --> [*]
```

Bài học thuộc chương **Lô và luồng** trong module **DATAFLOW_PROGRAMMING**. Nội dung tập trung vào EOF, tín hiệu hoàn tất, khoảng nhàn rỗi, timeout, watermark và cách xác định hoàn thành khi một đồ thị có nhiều nguồn đầu vào.

Sau bài học, bạn có thể:

- Phân biệt một nguồn batch đã hết dữ liệu với một stream tạm thời không phát bản ghi.
- Chọn tín hiệu kết thúc phù hợp cho file, queue, publisher và tác vụ bất đồng bộ.
- Phân biệt completion, error và cancellation.
- Xác định điều kiện hoàn tất của pipeline có nhiều input, join hoặc cửa sổ thời gian.
- Thiết kế xử lý idle, heartbeat, timeout, watermark và late event.
- Chỉ xác nhận job hoàn tất sau khi dữ liệu và kết quả đầu ra đã được xử lý theo hợp đồng.

## 2. End-of-input trong xử lý batch

Với batch hữu hạn, phạm vi dữ liệu thường được xác định trước: một file, một tập partition, một truy vấn snapshot hoặc một danh sách đối tượng. Khi nguồn xác nhận đã đọc hết phạm vi đó, nó phát tín hiệu kết thúc đầu vào.

Ví dụ với Java `InputStream`:

```java
int value;
while ((value = input.read()) != -1) {
    process(value);
}
// read() trả -1: đã tới EOF của stream này.
```

Giá trị `-1` ở đây là tín hiệu EOF của API `InputStream`, không phải một byte dữ liệu. Với `Reader`, `read()` cũng dùng `-1` để biểu thị hết ký tự. Một batch rỗng vẫn có thể kết thúc bình thường: lần đọc đầu tiên đã trả EOF, nhưng job vẫn hoàn thành với số bản ghi bằng 0.

### 2.1. Ranh giới batch không nhất thiết là ranh giới file

Một batch có thể gồm nhiều file hoặc nhiều partition. Kết thúc một file chỉ có nghĩa là nguồn file đó đã hết; job tổng thể chỉ hoàn tất khi tất cả nguồn thuộc batch đã kết thúc và các bước downstream hoàn tất.

| Đơn vị | Tín hiệu kết thúc | Điều kiện hoàn tất cấp cao hơn |
|---|---|---|
| Một file | EOF hoặc đọc đủ kích thước/manifest đã xác nhận | Các file còn lại cũng đã kết thúc |
| Một partition snapshot | Đã đọc tới offset/record boundary được chốt | Tất cả partition trong snapshot đều hoàn tất |
| Một trang API hữu hạn | API báo không còn trang tiếp theo hoặc cursor kết thúc | Mọi trang đã được xử lý và lưu kết quả |
| Một batch import | Đã đọc hết manifest đầu vào | Validation, transform, ghi đích và commit đều thành công |

Nếu đọc nhiều file, không được dùng EOF của file đầu tiên để kết thúc toàn pipeline. Nếu batch được định nghĩa bởi manifest, cần biết manifest đã đầy đủ và ổn định trước khi coi danh sách file là toàn bộ đầu vào.

### 2.2. EOF không đồng nghĩa job đã hoàn tất

EOF chỉ xác nhận **nguồn không còn byte/token đầu vào**. Pipeline có thể vẫn còn:

- bản ghi đang nằm trong buffer;
- tác vụ bất đồng bộ chưa hoàn tất;
- batch đang chờ gom đủ hoặc flush;
- kết quả đang chờ ghi xuống database/object storage;
- transaction hoặc checkpoint chưa commit;
- bước đóng tài nguyên và xác nhận trạng thái job.

Vì vậy, nên phân biệt `sourceCompleted` với `pipelineCompleted`. Chỉ đánh dấu job thành công khi mọi công đoạn bắt buộc đã hoàn tất và kết quả đã được xác nhận theo mức bảo đảm của hệ thống.

## 3. Idle: nguồn tạm thời không có dữ liệu

Một stream có thể tồn tại trong thời gian dài mà không phát token. Trạng thái này gọi là **idle**. Nó thường xuất hiện trong các nguồn sự kiện theo thay đổi, cảm biến, webhook, message broker hoặc kết nối mạng.

Ví dụ:

```text
10:00:00  Event A đến
10:00:01  Event B đến
10:00:02  Không có event
10:00:30  Vẫn không có event
10:00:31  Event C đến
```

Trong khoảng từ `10:00:02` tới `10:00:30`, nguồn có thể đang idle. Khi `Event C` xuất hiện, luồng tiếp tục. Nếu consumer tự kết luận stream kết thúc sau 10 giây không có dữ liệu, nó sẽ bỏ lỡ `Event C`.

### 3.1. Idle khác với EOF

| Quan sát | Có thể kết luận gì? | Không thể kết luận gì? |
|---|---|---|
| Queue hiện rỗng | Hiện chưa có token đang chờ | Producer đã kết thúc |
| `poll()` trả `null` | Không có phần tử sẵn sàng tại thời điểm poll | Stream đã hoàn tất |
| Socket chưa nhận byte trong 30 giây | Kết nối đang không có dữ liệu trong khoảng đó | Peer đã đóng kết nối |
| Heartbeat vẫn đến | Thành phần gửi heartbeat còn hoạt động theo giao thức | Mọi partition/nhánh đều có dữ liệu tiến triển |
| API trả EOF hoặc completion theo hợp đồng | Nguồn hữu hạn đã kết thúc | Downstream đã commit kết quả |

Một số API dùng `null`, số 0 hoặc trạng thái `empty` để biểu diễn không có dữ liệu hiện tại. Ý nghĩa phải được đọc theo đúng API. Không nên tự coi `null` là EOF nếu hợp đồng không quy định như vậy.

### 3.2. Idle có thể là trạng thái hợp lệ

Một nguồn cảm biến nhiệt độ chỉ phát khi nhiệt độ thay đổi. Nếu nhiệt độ ổn định trong 20 phút, không có event mới là hành vi đúng. Một nguồn khác có thể được kỳ vọng phát heartbeat mỗi 5 giây; im lặng quá 30 giây có thể cho thấy lỗi kết nối. Cùng một khoảng im lặng nhưng ý nghĩa khác nhau tùy hợp đồng nguồn.

Do đó, cần khai báo:

- stream có thể idle vô thời hạn hay không;
- heartbeat có bắt buộc không và chu kỳ dự kiến là bao lâu;
- thời gian im lặng tối đa được coi là bình thường;
- khi nào phát cảnh báo, đánh dấu unhealthy hoặc reconnect;
- timeout có kết thúc pipeline hay chỉ kích hoạt một hành động phục hồi.

## 4. Tín hiệu kết thúc và trạng thái terminal

Trong một pipeline, thường có nhiều loại tín hiệu điều khiển. Chúng không thể thay thế cho nhau.

| Tín hiệu | Ý nghĩa | Có thể tiếp tục phát dữ liệu? |
|---|---|---|
| **Data / onNext** | Một token mới được phát | Có |
| **Idle / heartbeat** | Nguồn còn tồn tại nhưng tạm thời không có dữ liệu nghiệp vụ | Có |
| **End-of-input / EOF** | Nguồn hữu hạn đã hết dữ liệu | Không còn dữ liệu mới từ nguồn đó |
| **Complete / onComplete** | Publisher hoặc tác vụ kết thúc bình thường | Không |
| **Error / onError** | Kết thúc do lỗi theo hợp đồng | Không trên cùng subscription |
| **Cancel** | Consumer yêu cầu dừng nhận hoặc dừng công việc | Không nên tiếp tục gửi cho consumer đã hủy |
| **Watermark** | Tiến độ event time đã đạt tới một mốc | Có; vẫn có thể còn event với timestamp mới hơn |

Một số hệ thống biểu diễn EOF và completion bằng cùng một tín hiệu terminal ở ranh giới API. Về mặt kiến trúc, vẫn nên phân biệt **nguồn đã kết thúc** và **pipeline đã xử lý xong** vì downstream có thể còn việc phải làm.

### 4.1. Completion bình thường

Completion bình thường nghĩa là không còn dữ liệu nào sẽ được phát trong phạm vi subscription/tác vụ và mọi bước bắt buộc đã kết thúc theo hợp đồng. Trong Reactive Streams, publisher gửi `onComplete()` để báo kết thúc bình thường sau các `onNext` trước đó.

### 4.2. Error là một kết thúc khác

`onError(Throwable)` báo subscription kết thúc do lỗi. Đây không phải completion thành công. Consumer có thể ghi nhận lỗi, hủy tài nguyên, retry ở một tầng khác hoặc đánh dấu job thất bại. Không được gửi thêm `onNext` sau `onError` trên cùng subscription.

### 4.3. Cancellation do phía nhận yêu cầu

`Subscription.cancel()` là yêu cầu của subscriber dừng nhận dữ liệu. Nó không chứng minh nguồn đã tự nhiên hết dữ liệu, cũng không đồng nghĩa job đã hoàn tất thành công. Hệ thống phải giải phóng tài nguyên và xác định những công việc đã nhận nhưng chưa xử lý xong sẽ bị hủy, hoàn tất hay được lưu để tiếp tục.

## 5. Reactive Streams: `onComplete`, `onError` và `cancel`

Trong Java `Flow` (từ Java 9), một `Flow.Publisher<T>` gửi dữ liệu tới `Flow.Subscriber<T>`. Giao thức có các callback:

- `onSubscribe(subscription)` để thiết lập subscription;
- `onNext(item)` cho từng phần tử;
- `onError(throwable)` cho kết thúc lỗi;
- `onComplete()` cho kết thúc bình thường.

Ví dụ subscriber nhận một luồng hữu hạn:

```java
import java.util.concurrent.Flow;

public class CompletionSubscriber implements Flow.Subscriber<String> {
    private Flow.Subscription subscription;

    @Override
    public void onSubscribe(Flow.Subscription subscription) {
        this.subscription = subscription;
        subscription.request(1);
    }

    @Override
    public void onNext(String item) {
        System.out.println("Received: " + item);
        subscription.request(1);
    }

    @Override
    public void onError(Throwable error) {
        System.err.println("Stream failed: " + error.getMessage());
    }

    @Override
    public void onComplete() {
        System.out.println("Stream completed normally");
    }
}
```

Subscriber yêu cầu từng phần tử một, xử lý xong rồi mới yêu cầu tiếp. Khi publisher hữu hạn đã phát hết phần tử, nó gọi `onComplete()`. Nếu nguồn không phát phần tử nào nhưng hoàn tất bình thường, subscriber vẫn nhận `onComplete()` mà không có `onNext` nào.

### 5.1. Thứ tự terminal signal

Terminal signal kết thúc subscription. Publisher không được gửi `onNext` sau `onComplete` hoặc `onError`; cũng không gửi cả hai terminal signal cho cùng một subscription. Trong triển khai thực tế, cần bảo đảm terminal signal được tuần tự hóa với các callback dữ liệu và không làm mất các phần tử đã được phát hợp lệ trước đó.

### 5.2. Cancel không phải completion

Subscriber có thể gọi `subscription.cancel()` khi không còn quan tâm. Publisher nên dừng công việc có thể dừng và giải phóng tài nguyên. Nhưng cancellation có thể xảy ra khi dữ liệu còn đang ở upstream hoặc worker; cần xác định liệu task đã nhận có được hoàn tất hay bị hủy. Không nên gọi callback nghiệp vụ `onComplete` để giả lập một kết thúc thành công sau khi consumer chủ động cancel, trừ khi một API tầng cao định nghĩa rõ hành vi đó.

## 6. `CompletableFuture`: hoàn tất một kết quả bất đồng bộ

`CompletableFuture<T>` biểu diễn một kết quả sẽ có trong tương lai. Nó hoàn tất theo một trong các trạng thái:

- bình thường với một giá trị `T`;
- bình thường với `null` nếu API cho phép;
- lỗi với một exception;
- bị hủy theo trạng thái cancellation.

Một future hoàn tất một lần, không phải stream nhiều phần tử. Nếu cần biểu diễn “không có kết quả” nhưng vẫn thành công, nên dùng `Optional<T>` hoặc một kiểu kết quả tường minh thay vì dựa vào `null` không rõ nghĩa.

```java
import java.util.Optional;
import java.util.concurrent.CompletableFuture;

public class FutureCompletionDemo {
    static CompletableFuture<Optional<String>> findAsync(String id) {
        return CompletableFuture.supplyAsync(() -> {
            if ("known".equals(id)) {
                return Optional.of("record-1");
            }
            return Optional.empty();
        });
    }

    public static void main(String[] args) {
        findAsync("missing")
                .thenAccept(result -> {
                    if (result.isPresent()) {
                        System.out.println(result.get());
                    } else {
                        System.out.println("No matching record");
                    }
                })
                .join();
    }
}
```

Trong ví dụ, `Optional.empty()` là kết quả nghiệp vụ hợp lệ; future vẫn hoàn tất bình thường. Nếu phép tìm kiếm ném exception, future hoàn tất lỗi. Nếu caller hủy future, đó là cancellation chứ không phải “không tìm thấy”.

### 6.1. `allOf` và hoàn tất nhiều nhánh

Khi một yêu cầu tạo nhiều future độc lập, có thể dùng `CompletableFuture.allOf(...)` để chờ tất cả hoàn tất. `allOf` hoàn tất bình thường khi tất cả future đầu vào hoàn tất bình thường; nếu một future lỗi, future tổng hợp sẽ hoàn tất lỗi. `allOf` không tự thu thập giá trị kết quả; caller đọc từng future sau khi `allOf` hoàn tất.

```java
CompletableFuture<ResultA> a = callA();
CompletableFuture<ResultB> b = callB();

CompletableFuture<Combined> combined = CompletableFuture
        .allOf(a, b)
        .thenApply(ignored -> new Combined(a.join(), b.join()));
```

Đoạn mã giả định `callA()` và `callB()` trả future đã được tạo. Nếu một nhánh có thể không bao giờ hoàn tất, future tổng hợp cũng có thể chờ vô hạn; cần timeout hoặc cancellation policy ở tầng điều phối nếu nghiệp vụ yêu cầu.

## 7. Idle timeout và timeout xử lý

Timeout là một điều kiện thời gian, không tự động là tín hiệu end-of-stream. Có nhiều loại timeout:

| Loại timeout | Bắt đầu tính từ | Ý nghĩa |
|---|---|---|
| **Idle timeout** | Lần cuối nhận dữ liệu/heartbeat | Nguồn im lặng quá lâu |
| **Read timeout** | Bắt đầu một thao tác đọc | Một lần đọc không có tiến triển trong thời gian cho phép |
| **Operation timeout** | Bắt đầu một tác vụ | Tác vụ chưa hoàn tất trong deadline |
| **Session timeout** | Lần cuối có hoạt động của một phiên | Phiên được coi là hết hạn theo nghiệp vụ |
| **Graceful shutdown timeout** | Bắt đầu dừng hệ thống | Hết thời gian cho phép để drain công việc |

Ví dụ một nguồn stream được kỳ vọng phát heartbeat mỗi 5 giây. Nếu không có heartbeat trong 20 giây, consumer có thể đánh dấu nguồn `SUSPECT` và bắt đầu reconnect. Nó không nên tự kết luận batch đã hoàn tất trừ khi giao thức quy định im lặng 20 giây chính là tín hiệu đóng.

### 7.1. State machine cho idle

```mermaid
stateDiagram-v2
    [*] --> Active
    Active --> Idle: Quá idle threshold
    Idle --> Active: Data / heartbeat đến
    Idle --> Suspect: Vượt warning threshold
    Suspect --> Active: Nguồn phục hồi
    Suspect --> Reconnecting: Vượt failure threshold
    Reconnecting --> Active: Kết nối lại thành công
    Reconnecting --> Failed: Hết retry/deadline
    Active --> Completed: End signal hợp lệ
    Idle --> Completed: End signal hợp lệ
```

Các ngưỡng nên có hysteresis hoặc nhiều mức để tránh liên tục chuyển trạng thái khi độ trễ dao động quanh một mốc. Khi reconnect, cần xác định offset/sequence number để tránh mất hoặc phát trùng dữ liệu.

### 7.2. Chọn idle threshold

Không nên chọn timeout chỉ theo một con số tiện lợi. Hãy dựa trên:

- chu kỳ heartbeat và độ lệch cho phép;
- phân bố độ trễ mạng;
- thời gian pause của producer hoặc scheduler;
- retry và reconnect budget;
- SLA phát hiện sự cố;
- chi phí false positive và false negative.

Threshold quá ngắn tạo cảnh báo giả và reconnect không cần thiết. Threshold quá dài làm chậm phát hiện nguồn chết. Nếu nguồn có thể idle hợp lệ vô thời hạn, chỉ heartbeat hoặc tín hiệu quản lý nguồn mới giúp phân biệt idle với mất kết nối.

## 8. Heartbeat, watermark và tín hiệu tiến độ

Heartbeat và watermark đều có thể xuất hiện khi không có bản ghi nghiệp vụ, nhưng chúng mang ý nghĩa khác nhau.

| Tín hiệu | Trả lời câu hỏi | Không có nghĩa là |
|---|---|---|
| **Heartbeat** | Nguồn/kết nối còn hoạt động theo giao thức? | Đã hết dữ liệu |
| **Watermark** | Hệ thống ước lượng event time đã tiến tới đâu? | Không còn event nào có timestamp cũ hơn tuyệt đối |
| **End-of-input** | Nguồn hữu hạn đã phát hết dữ liệu? | Mọi kết quả downstream đã commit |
| **Checkpoint** | Trạng thái và tiến độ đã được lưu tại một điểm? | Job đã kết thúc |

### 8.1. Watermark không phải EOF

Trong xử lý event time, watermark `W` thường cho biết hệ thống tin rằng các sự kiện có timestamp nhỏ hơn hoặc bằng một mốc đã gần như được quan sát đầy đủ theo giả định lateness. Một sự kiện đến sau watermark vẫn có thể xuất hiện; nó được xử lý theo chính sách late-event.

Watermark giúp đóng cửa sổ và phát kết quả tạm/cuối theo hợp đồng. Nhưng luồng có thể tiếp tục phát các sự kiện thuộc thời gian tương lai. Vì vậy, watermark không tự kết thúc subscription.

### 8.2. Idle partition và watermark toàn cục

Nếu một nguồn có nhiều partition, một partition không phát dữ liệu có thể giữ watermark tổng hợp đứng yên, ngay cả khi các partition khác tiếp tục tiến. Engine có thể đánh dấu partition là idle để loại nó khỏi phép tính watermark trong một thời gian. Khi partition hoạt động lại với event cũ, dữ liệu có thể bị xem là late.

Đánh dấu idle là quyết định về **tiến độ event time**, không phải xóa partition hay xác nhận partition đã hoàn tất. Cần quy định cách khôi phục watermark khi partition hoạt động lại và cách xử lý sự kiện trễ.

## 9. Hoàn tất operator có nhiều đầu vào

Một operator có thể nhận dữ liệu từ nhiều nguồn. Hoàn tất một input không nhất thiết làm operator hoặc toàn pipeline hoàn tất.

| Operator | Khi một input hoàn tất | Khi nào operator có thể hoàn tất? |
|---|---|---|
| **Union/merge** | Input đó sẽ không phát thêm; các input khác vẫn tiếp tục | Khi mọi input đều hoàn tất và buffer đã được drain |
| **Zip** | Không còn phần tử để ghép ở phía đó; phần tử dư phía kia có thể không ghép được | Khi không thể tạo thêm cặp theo semantics của zip và phần dư được xử lý theo hợp đồng |
| **Inner join hữu hạn** | Không thể có thêm cặp từ phía đã kết thúc | Khi cả hai phía hoàn tất và mọi cặp có thể tạo đã được phát |
| **Left outer join hữu hạn** | Có thể chốt các bản ghi trái đang chờ nếu phía phải đã kết thúc | Khi hai phía kết thúc và unmatched đã được phát |
| **Windowed stream join** | Có thể kết luận một số key/window không còn đối tác từ phía đó | Khi watermark/allowed lateness hoặc end signal cho phép chốt state |
| **All-input barrier** | Một input đã tới barrier | Khi mọi input bắt buộc đã tới cùng barrier/epoch |

Ví dụ `Union(A,B)` không thể gọi `onComplete` downstream khi A hoàn tất nhưng B vẫn đang hoạt động. Với `Zip(A,B)`, nếu A đã hoàn tất và không còn phần tử A để ghép, zip thường không thể phát thêm cặp; nó có thể kết thúc và hủy B theo semantics của implementation. Với join, phải xác định phần dữ liệu đang chờ có thể được ghép thêm hay phải phát unmatched.

### 9.1. Join không được kết luận unmatched chỉ vì hiện chưa có đối tác

Với hai stream vô hạn, một order chưa có payment ở thời điểm hiện tại vẫn có thể nhận payment sau đó. Chỉ khi có một tín hiệu đủ mạnh — end-of-input của phía payment, watermark qua cửa sổ, timeout nghiệp vụ đã được định nghĩa hoặc giới hạn lateness — operator mới có thể chốt unmatched theo hợp đồng.

Nếu một input kết thúc, các bản ghi chưa ghép ở phía còn lại có thể được phát như unmatched ngay khi không còn khả năng nhận đối tác từ input đã kết thúc, tùy loại join. Không cần đợi input còn lại kết thúc nếu semantics và khóa cho phép kết luận độc lập.

## 10. Drain, flush và commit trước khi báo hoàn tất

Khi nguồn phát end-of-input, downstream có thể vẫn còn dữ liệu đang chờ. Một quy trình graceful completion thường gồm:

1. Ngừng nhận dữ liệu mới từ nguồn đã kết thúc.
2. Chờ hoặc drain các token đã được nhận trong queue và buffer.
3. Hoàn tất batch cuối cùng, kể cả batch chưa đủ kích thước chuẩn nếu hợp đồng yêu cầu flush phần dư.
4. Chờ các tác vụ async đang in-flight hoàn tất hoặc được hủy theo deadline.
5. Ghi kết quả và flush buffer của sink.
6. Commit transaction, offset hoặc checkpoint theo cơ chế của hệ thống.
7. Đóng tài nguyên và phát completion thành công.

```mermaid
flowchart TD
    E["End-of-input"] --> S["Stop source intake"]
    S --> D["Drain queues / in-flight tasks"]
    D --> B["Flush final batch / windows"]
    B --> W["Write and flush sink"]
    W --> C["Commit offset / transaction"]
    C --> R["Close resources"]
    R --> OK["Pipeline completed"]
    D -->|"Lỗi"| F["Failed / recovery policy"]
    W -->|"Lỗi"| F
    C -->|"Lỗi"| F
```

Nếu sink ghi dữ liệu thành công nhưng commit offset thất bại, khi chạy lại có thể phát lại dữ liệu. Nếu commit trước khi sink bền vững, có thể mất dữ liệu. Thứ tự và tính nguyên tử phụ thuộc cơ chế transaction/checkpoint cụ thể; không thể chỉ dựa vào `onComplete` để tuyên bố exactly-once.

### 10.1. Batch cuối chưa đủ kích thước

Giả sử operator gom 100 record mỗi batch nhưng nguồn kết thúc khi còn 37 record. Hợp đồng cần chọn một trong các cách:

- flush batch cuối với 37 record;
- bỏ phần dư nếu đây là dữ liệu không đủ điều kiện theo nghiệp vụ;
- lưu phần dư để nối tiếp batch sau nếu job có cơ chế tiếp tục;
- báo lỗi nếu batch phải đủ 100 record mới hợp lệ.

Không nên để batch cuối bị giữ mãi vì operator chỉ phát khi đủ 100 record mà không có nhánh xử lý completion.

## 11. Java: phân biệt hết file, idle và kết thúc luồng

Ví dụ sau minh họa ba tình huống API khác nhau:

```java
import java.io.BufferedReader;
import java.io.StringReader;
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.BlockingQueue;
import java.util.concurrent.TimeUnit;

public class EndAndIdleDemo {
    private static final String END = "__END__";

    static void readFiniteBatch() throws Exception {
        try (BufferedReader reader = new BufferedReader(
                new StringReader("alpha\nbeta\n"))) {
            String line;
            while ((line = reader.readLine()) != null) {
                System.out.println("Batch data: " + line);
            }
            System.out.println("Batch input reached EOF");
        }
    }

    static void pollPossiblyIdleQueue(BlockingQueue<String> queue)
            throws InterruptedException {
        String item = queue.poll(2, TimeUnit.SECONDS);
        if (item == null) {
            System.out.println("No item during this interval: still possibly idle");
        } else if (END.equals(item)) {
            System.out.println("Explicit end marker received");
        } else {
            System.out.println("Stream data: " + item);
        }
    }

    public static void main(String[] args) throws Exception {
        readFiniteBatch();

        BlockingQueue<String> queue = new ArrayBlockingQueue<>(8);
        pollPossiblyIdleQueue(queue); // null timeout is not EOF.

        queue.put("event-1");
        pollPossiblyIdleQueue(queue);

        queue.put(END); // Demo protocol: explicit terminal marker.
        pollPossiblyIdleQueue(queue);
    }
}
```

Lưu thành `EndAndIdleDemo.java`, biên dịch và chạy bằng JDK 17 trở lên:

```bash
javac EndAndIdleDemo.java
java EndAndIdleDemo
```

Trong ví dụ:

- `BufferedReader.readLine()` trả `null` khi file/string reader đã tới EOF.
- `BlockingQueue.poll(timeout)` trả `null` khi hết thời gian chờ mà không có phần tử; điều đó chỉ chứng minh queue không có phần tử trong khoảng poll.
- `END` là marker kết thúc do ứng dụng tự định nghĩa; nó không phải quy tắc chung của `BlockingQueue`.

Trong ứng dụng thật, sentinel phải không thể nhầm với dữ liệu hợp lệ hoặc nên dùng một kiểu message có biến thể `Data` và `End`. Nếu có nhiều producer, cần xác định ai được quyền phát marker cuối và làm sao biết tất cả producer đã kết thúc trước khi gửi marker đó.

## 12. Thiết kế tín hiệu hoàn tất cho nhiều producer

Giả sử ba worker đọc ba partition và cùng ghi vào một queue downstream. Nếu một worker phát `END` khi nó hoàn tất, consumer không được dừng ngay vì hai worker còn lại vẫn có thể phát dữ liệu.

Một cách phổ biến là **đếm số producer còn hoạt động**:

```text
remainingProducers = 3

onProducerCompleted():
    remaining = decrement(remainingProducers)
    if remaining == 0:
        enqueue(EndOfAllInputs)
```

Counter phải được cập nhật an toàn khi nhiều producer kết thúc đồng thời. Nếu producer lỗi, chính sách có thể là đánh dấu toàn job failed, tiếp tục với partition còn lại hoặc phát tín hiệu kết thúc kèm danh sách lỗi. Không được coi producer lỗi là producer hoàn tất thành công.

Nếu producer có thể được tạo động, counter cố định không đủ. Runtime cần theo dõi số producer đã đăng ký, số producer đã hoàn tất và thời điểm không còn khả năng tạo producer mới. Chỉ khi **việc tạo nhánh mới đã đóng** và mọi nhánh đã đăng ký đều kết thúc thì có thể phát `EndOfAllInputs`.

## 13. Lỗi thường gặp và cách phòng tránh

| Lỗi thiết kế | Hậu quả | Cách phòng tránh |
|---|---|---|
| Coi queue rỗng là EOF | Kết thúc sớm, mất dữ liệu đến sau | Dùng terminal signal hoặc end offset rõ ràng |
| Coi idle timeout là completion | Ngắt stream hợp lệ nhưng ít dữ liệu | Tách idle detection khỏi end-of-input |
| Gửi `onComplete` trước khi drain buffer | Mất phần tử đã nhận | Drain queue và in-flight trước terminal signal |
| Một input hoàn tất làm dừng mọi input | Mất dữ liệu từ các nhánh còn lại | Định nghĩa completion theo semantics từng operator |
| Batch cuối chưa đủ kích thước bị giữ lại | Job không hoàn tất | Flush hoặc xử lý phần dư khi nhận end signal |
| Không phân biệt error với complete | Job lỗi bị báo thành công | Duy trì terminal state riêng và lan truyền lỗi |
| Cancel bị hiểu là nguồn tự kết thúc | Báo cáo sai trạng thái và có thể commit sai | Ghi nhận cancellation riêng, xác định công việc còn lại |
| Watermark bị coi là EOF | Bỏ qua event tương lai hoặc late event | Phân biệt tiến độ event time với kết thúc nguồn |
| Producer đầu tiên phát sentinel cuối | Consumer dừng khi producer khác còn chạy | Chỉ phát end-of-all-inputs khi mọi producer đã kết thúc |
| Commit trước khi sink bền vững | Có thể mất dữ liệu khi restart | Thiết kế transaction/checkpoint theo bảo đảm hệ thống |

## 14. Kiểm thử completion và idle

Một bộ kiểm thử nên bao gồm:

1. **Batch rỗng:** nguồn EOF ngay lập tức nhưng job vẫn hoàn tất bình thường.
2. **Batch có dữ liệu:** mọi record trước EOF được xử lý đúng một lần theo hợp đồng.
3. **Stream idle rồi hoạt động lại:** khoảng im lặng không phát completion; event sau idle vẫn được nhận.
4. **Heartbeat mất:** nguồn chuyển `SUSPECT`/reconnect theo timeout, không tự động giả EOF.
5. **End marker:** consumer chỉ hoàn tất sau khi nhận marker hợp lệ và drain dữ liệu trước đó.
6. **Một trong nhiều input hoàn tất:** operator tiếp tục xử lý input còn lại theo semantics.
7. **Tất cả input hoàn tất:** buffer được drain, batch cuối được flush và completion được phát.
8. **Input lỗi:** downstream nhận error hoặc job failed, không nhận completion thành công giả.
9. **Cancellation:** tài nguyên và task in-flight được xử lý theo chính sách; trạng thái không bị báo nhầm thành natural completion.
10. **Late event sau watermark:** hành vi đúng theo allowed lateness và side output.
11. **Sink/commit lỗi:** job không báo thành công trước khi kết quả được lưu bền vững.
12. **Nhiều producer kết thúc đồng thời:** chỉ một tín hiệu end-of-all-inputs được phát sau producer cuối cùng.

Các metric hữu ích:

| Metric | Ý nghĩa |
|---|---|
| `last_event_age` | Thời gian từ bản ghi cuối cùng |
| `last_heartbeat_age` | Thời gian từ heartbeat cuối |
| `source_state` | Active, idle, suspect, completed, failed hoặc cancelled |
| `input_completed_count` | Số input đã kết thúc trong operator nhiều nguồn |
| `inflight_task_count` | Số tác vụ còn chạy sau end-of-input |
| `buffer_depth_at_completion` | Dữ liệu còn tồn khi bắt đầu drain/kết thúc |
| `late_event_count` | Số sự kiện đến sau watermark/window boundary |
| `sink_flush_duration` | Thời gian flush đầu ra |
| `commit_status` | Trạng thái commit/checkpoint/offset |

## 15. Bài tập tự thực hành

**Bài 1 — EOF hay idle?** Một consumer gọi `queue.poll(5, SECONDS)` và nhận `null`. Nó có thể kết luận stream đã kết thúc không? Hãy đề xuất một giao thức báo end-of-input.

**Bài 2 — Batch nhiều file.** Một job đọc 4 file. File thứ nhất đã EOF, ba file còn lại vẫn đang được đọc. Khi nào job được xem là đã hết input? Khi nào job được xem là hoàn tất?

**Bài 3 — Nhiều input.** Operator `Union(A,B)` nhận `onComplete` từ A trong khi B vẫn phát dữ liệu. Operator có được gửi `onComplete` downstream ngay không? Giải thích.

**Bài 4 — Join.** Một stream `orders` đã phát `OrderCreated(O-1)` nhưng stream `payments` chưa phát payment tương ứng. Vì sao không thể phát unmatched ngay khi queue payment đang rỗng? Hãy nêu hai tín hiệu có thể giúp chốt kết quả.

**Bài 5 — Watermark.** Watermark hiện tại là 10:30. Một event mới có event time 10:20 đến lúc 10:40. Stream đã hoàn tất chưa? Event được xử lý thế nào?

**Bài 6 — Drain và commit.** Nguồn đã EOF nhưng còn 12 task async đang chạy và sink chưa flush. Hệ thống có thể báo job completed không? Hãy nêu thứ tự bước cần làm.

**Bài 7 — Nhiều producer.** Ba producer cùng ghi vào một queue. Vì sao producer đầu tiên kết thúc không được phát sentinel cuối cho consumer? Đề xuất cơ chế đếm.

### Gợi ý đáp án

- **Bài 1:** Không. `null` chỉ cho biết không có phần tử trong 5 giây. Có thể dùng một terminal marker có kiểu riêng hoặc API publisher phát `onComplete` khi nguồn thực sự kết thúc.
- **Bài 2:** Toàn bộ input chỉ hết khi cả bốn file/partition thuộc batch đã tới ranh giới kết thúc. Job hoàn tất sau khi downstream xử lý hết dữ liệu, flush sink và commit thành công.
- **Bài 3:** Không. Union phải tiếp tục nhận và phát dữ liệu từ B; chỉ hoàn tất khi cả A và B đã hoàn tất và dữ liệu buffer được drain.
- **Bài 4:** Queue rỗng chỉ phản ánh hiện tại chưa có payment. Có thể chốt unmatched khi input payment hoàn tất hoặc watermark/timeout cửa sổ nghiệp vụ đã qua theo hợp đồng.
- **Bài 5:** Không. Watermark là tiến độ event time, không phải EOF. Event 10:20 là late event; xử lý theo allowed lateness, cập nhật/retract kết quả hoặc side output/drop theo chính sách.
- **Bài 6:** Chưa. Chờ 12 task hoàn tất hoặc hủy theo deadline, flush batch cuối, ghi/flush sink, commit transaction/offset/checkpoint rồi mới báo completed.
- **Bài 7:** Hai producer còn lại vẫn có thể phát dữ liệu sau sentinel, khiến consumer dừng sớm. Dùng counter nguyên tử `remainingProducers`; chỉ producer cuối cùng mới phát end-of-all-inputs, đồng thời xử lý riêng lỗi producer.

## 16. Tổng kết

**End-of-input** xác nhận nguồn hữu hạn đã phát hết dữ liệu; **idle** chỉ cho biết tạm thời không có dữ liệu; **completion** xác nhận một tác vụ hoặc pipeline đã kết thúc theo hợp đồng. `onComplete`, `onError` và `cancel` là các trạng thái terminal khác nhau. Heartbeat giúp đánh giá sức khỏe nguồn, watermark mô tả tiến độ event time, còn EOF mô tả ranh giới dữ liệu đầu vào.

Trong **DATAFLOW_PROGRAMMING**, cần xác định completion theo đúng phạm vi: một file, một partition, một input hay toàn bộ graph. Với operator nhiều đầu vào, một nguồn kết thúc không nhất thiết làm operator kết thúc. Sau end-of-input, pipeline còn phải drain queue, flush batch cuối, chờ tác vụ in-flight, ghi sink và commit tiến độ trước khi báo thành công. Tách rõ các tín hiệu này giúp batch không bị mất phần dư và stream không bị ngắt chỉ vì tạm thời im lặng.
