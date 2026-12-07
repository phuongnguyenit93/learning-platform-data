# Phân biệt chưa có dữ liệu, hết dữ liệu và lỗi

Trong lập trình **dataflow**, một nút xử lý có thể đang đợi đầu vào mà chưa nhận được phần tử nào. Nhưng sự im lặng của nguồn chưa cho biết liệu dữ liệu **sẽ đến sau**, nguồn đã **kết thúc bình thường**, hay nguồn đã **thất bại**. Ba trường hợp này quyết định việc nút tiếp tục chờ, xuất kết quả cuối, đóng pipeline hay báo lỗi.

Bài này thuộc chương **Ngữ nghĩa thực thi** của module **DATAFLOW_PROGRAMMING**. Hiểu chính xác các trạng thái đầu vào là nền tảng để thiết kế pipeline, ghép luồng, lập lịch tác vụ, kiểm soát backpressure, phục hồi trong hệ phân tán và hiện thực bằng **CompletableFuture** hoặc **Reactive Streams**.

## 1. Ba trường hợp nhìn giống nhau nhưng mang ý nghĩa khác nhau

Giả sử một dịch vụ đọc giao dịch từ luồng sự kiện. Trong 10 giây qua không có giao dịch mới. Có ít nhất ba khả năng:

1. **Chưa có dữ liệu (*not yet available / pending*):** nguồn vẫn hoạt động, có thể gửi giao dịch trong tương lai. Nút nhận thường phải đợi, tiếp tục xử lý yêu cầu khác hoặc áp dụng chính sách hủy/timeout nếu được cấu hình.
2. **Hết dữ liệu (*normal completion / end-of-stream*):** nguồn tuyên bố sẽ không có phần tử tiếp theo trong luồng này. Nút có thể xả bộ đệm, tính kết quả cuối và kết thúc bình thường.
3. **Lỗi (*failure / error termination*):** nguồn không thể tiếp tục theo hợp đồng thông thường; một nguyên nhân lỗi được thông báo. Nút thực hiện chính sách lỗi: lan truyền, thử lại, phục hồi bằng nguồn thay thế hoặc hủy các công việc liên quan.

| Điều quan sát được | Chưa có dữ liệu | Hết dữ liệu | Lỗi |
| --- | --- | --- | --- |
| Ý nghĩa | Chưa có phần tử mới **tại thời điểm quan sát** | Nguồn đã kết thúc bình thường | Nguồn thất bại |
| Có thể xuất hiện phần tử tiếp theo trên cùng subscription? | Có, nếu nguồn còn hoạt động và có demand phù hợp | Không | Không |
| Cần một tín hiệu rõ ràng? | Sự vắng mặt của sự kiện không phải tín hiệu kết thúc | Có, ví dụ `onComplete` | Có, ví dụ `onError(cause)` |
| Hành động điển hình | Chờ, cấp demand hoặc giám sát timeout | Hoàn tất phép tổng hợp, giải phóng tài nguyên | Ghi nhận nguyên nhân, xử lý lỗi |
| Có thể coi là danh sách rỗng? | Không | Chỉ khi nguồn **kết thúc mà chưa phát phần tử nào** | Không |

**Quy tắc cốt lõi:** “Chưa nhận được phần tử” là một quan sát tại thời điểm hiện tại; “đã hoàn tất” và “đã lỗi” là kết luận dựa trên tín hiệu hoặc trạng thái vòng đời. Không thể suy ra hai kết luận sau chỉ từ việc nguồn im lặng.

## 2. Tín hiệu dữ liệu và tín hiệu kết thúc

Đối với luồng có khả năng phát nhiều phần tử, có thể hình dung ba loại thông điệp chính:

- **`DATA(x)`**: nhận phần tử có giá trị `x`.
- **`COMPLETE`**: nguồn kết thúc bình thường; không còn phần tử mới.
- **`ERROR(e)`**: nguồn kết thúc bất thường với nguyên nhân `e`.

Khi chưa nhận thêm tín hiệu nào, nút đang **đợi**. Trạng thái đợi không nhất thiết là một thông điệp được nguồn gửi.

```text
Tình huống A — Có khoảng trống, rồi tiếp tục có dữ liệu
time ───────────────────────────────────────────────>
      DATA(3)       [chưa có tín hiệu]        DATA(8)   COMPLETE
                     ≠ COMPLETE, ≠ ERROR

Tình huống B — Nguồn rỗng và kết thúc bình thường
time ───────────────────────>
                             COMPLETE
      (không phát DATA nào)

Tình huống C — Nguồn thất bại
time ─────────────────────────>
      DATA(3)      ERROR("mất kết nối")
      (không còn DATA/COMPLETE sau ERROR trên cùng luồng)
```

Trong ngữ nghĩa Reactive Streams, một nguồn đã gửi tín hiệu kết thúc (*terminal signal*) sẽ không được gửi thêm `onNext`, `onComplete` hoặc `onError` trên cùng subscription. Nguồn kết thúc bằng **một trong hai** tín hiệu terminal: `onComplete` **hoặc** `onError`.

### Máy trạng thái đơn giản

```mermaid
stateDiagram-v2
    [*] --> Active: bắt đầu luồng
    Active --> Active: onNext(value)
    Active --> Active: chưa có tín hiệu mới
    Active --> Completed: onComplete()
    Active --> Failed: onError(error)
    Completed --> [*]
    Failed --> [*]
```

`Active` nghĩa là luồng **chưa nhận tín hiệu kết thúc**. Nó có thể đang phát phần tử, tạm thời không có dữ liệu hoặc bị chặn do downstream chưa sẵn sàng. Hai trạng thái `Completed` và `Failed` là **terminal**.

Đừng dùng `null` để thay cho tín hiệu kết thúc trong giao thức Reactive Streams: `onNext(null)` không hợp lệ. Với API hỗ trợ giá trị nullable, một giá trị `null` cũng không tự động có nghĩa nguồn đã hết dữ liệu; cách mã hóa tín hiệu phải được hợp đồng API quy định rõ.

## 3. Vắng dữ liệu không có nghĩa hết dữ liệu

Trong pipeline streaming, khoảng trống giữa hai sự kiện có thể kéo dài từ mili giây đến nhiều giờ. Ví dụ, cảm biến cửa chỉ phát sự kiện khi cửa mở hoặc đóng. Không có sự kiện trong một giờ có thể là trạng thái hoạt động bình thường.

```mermaid
flowchart LR
    A["Nguồn cảm biến"] --> B["Lọc sự kiện mở cửa"]
    B --> C["Ghi cảnh báo"]
```

Nếu nút B chưa nhận sự kiện, nó chưa có gì để xử lý. Nhưng nó cũng chưa có cơ sở để đóng luồng. Trong pipeline hữu hạn, việc “đã đọc đến cuối tệp” mới là điều kiện kết thúc; trong pipeline sự kiện dài hạn, nguồn có thể tồn tại liên tục và **không có thời điểm kết thúc bình thường dự kiến**.

Cần phân biệt thêm:

- **Luồng chưa phát phần tử nào:** có thể vẫn đang chờ hoặc sẽ kết thúc rỗng.
- **Luồng đã phát một số phần tử rồi im lặng:** có thể có phần tử tiếp hoặc đang chịu backpressure.
- **Luồng đã phát `onComplete`:** đã kết thúc, dù trước đó có hay không có phần tử.
- **Luồng đã phát `onError`:** đã thất bại, dù trước đó có thể đã phát một số phần tử hợp lệ.

### Timeout không chứng minh nguồn đã kết thúc

Giả sử downstream chờ giao dịch trong 30 giây nhưng không nhận được. Ứng dụng có thể quyết định timeout. Tuy nhiên, **timeout là chính sách của bên quan sát**, không phải bằng chứng rằng upstream đã phát `COMPLETE`. Nguồn có thể gửi phần tử ở giây thứ 31.

Tùy API và cấu hình, timeout có thể được biểu diễn thành lỗi, giá trị dự phòng, hủy subscription hoặc kết quả riêng. Không tự động biến nó thành tín hiệu “hết dữ liệu” nếu hợp đồng nghiệp vụ không cho phép.

## 4. “Luồng rỗng”, “giá trị rỗng” và “chưa hoàn tất” khác nhau

Đây là nguồn gây lỗi phổ biến khi chuyển giữa xử lý danh sách, lập trình bất đồng bộ và streaming.

| Trường hợp | Ý nghĩa chính xác |
| --- | --- |
| Danh sách `[]` đã được trả về | Phép tính hoàn tất thành công với danh sách có 0 phần tử |
| Luồng phát `onComplete` mà không phát `onNext` | Luồng kết thúc thành công nhưng **không có phần tử** |
| Luồng không phát gì và cũng chưa `onComplete` | Chưa biết có phần tử hay không; **chưa được kết luận rỗng** |
| Future hoàn tất với `null` | Future hoàn tất bình thường; kết quả cụ thể là `null` theo API |
| Future chưa hoàn tất | Chưa có kết quả cuối cùng, dù kết quả sau này có thể là `null` |
| Future hoàn tất ngoại lệ | Một kết quả thất bại, không phải giá trị rỗng |

Ví dụ, một phương thức tìm dữ liệu trả về `CompletableFuture<List<Order>>`. Nếu future hoàn tất với `List.of()`, ta biết truy vấn đã chạy xong và không tìm thấy đơn hàng. Nếu future vẫn pending, ta chưa biết truy vấn sẽ trả về gì. Nếu future hoàn tất với lỗi kết nối, ta **không được** diễn giải thành “không có đơn hàng”.

Với bài toán tìm kiếm, nên phân biệt rõ **“không tìm thấy”** là kết quả nghiệp vụ hợp lệ, còn **“không truy xuất được dữ liệu”** là lỗi vận hành.

## 5. Hệ quả khi ghép nhiều luồng

Toán tử ghép luồng phải biết **vì sao** đầu vào không còn phát phần tử; nếu không, nó có thể chờ mãi, kết thúc sớm hoặc tạo kết quả thiếu.

### Ghép theo vị trí bằng `zip`

Giả sử luồng A phát `A1, A2`, còn luồng B phát `B1`. Một toán tử `zip` ghép các phần tử cùng vị trí.

```text
A: A1 ── A2 ── COMPLETE
B: ── B1 ───── COMPLETE
       │
zip: (A1,B1) ── COMPLETE
```

Không thể tạo cặp thứ hai vì B đã kết thúc và không còn phần tử chưa ghép. Nếu B chỉ **chưa có `B2`**, `zip` vẫn có thể phải chờ; nếu B đã **hoàn tất và hết phần tử đệm**, không còn cơ hội ghép thêm. Thời điểm cụ thể `zip` báo hoàn tất có thể phụ thuộc framework và buffer, nhưng về ngữ nghĩa không thể tạo thêm cặp khi một nhánh đã cạn dữ liệu.

Nếu B phát `ERROR(e)`, pipeline thường báo lỗi thay vì giả vờ rằng B đã hoàn tất bình thường. Một số framework cho phép cấu hình trì hoãn lỗi hoặc phục hồi; cần đọc đúng hợp đồng toán tử.

### Hợp luồng bằng `merge`

Với `merge`, phần tử đến từ **bất kỳ nhánh nào** đều có thể được chuyển tiếp. Nếu A đã kết thúc bình thường nhưng B còn hoạt động, luồng kết quả thường vẫn tiếp tục phát phần tử của B. Nó chỉ kết thúc bình thường khi **mọi nguồn cần thiết đã hoàn tất** và dữ liệu đang đệm đã được xử lý.

```text
A: A1 ── COMPLETE
B: ── B1 ── B2 ── COMPLETE
merge: A1, B1, B2 ── COMPLETE
```

Thứ tự cụ thể giữa các phần tử từ hai nguồn có thể thay đổi theo lập lịch; không nên dựa vào thứ tự trên hình như một bảo đảm tổng quát. Với lỗi, nhiều toán tử `merge` dùng chiến lược **fail-fast** theo mặc định, còn các phiên bản delay-error trì hoãn tín hiệu lỗi để xử lý tiếp những phần tử được phép.

### Các toán tử khác

| Toán tử | Khi đầu vào tạm thời chưa có dữ liệu | Khi đầu vào kết thúc bình thường | Khi đầu vào báo lỗi |
| --- | --- | --- | --- |
| `map` / `filter` | Không có phần tử mới để biến đổi | Chuyển tiếp hoàn tất sau khi xử lý phần tử còn lại | Thường chuyển tiếp lỗi |
| `zip(A,B)` | Chờ đủ phần tử để ghép | Không thể ghép tiếp khi một nguồn đã hết phần tử cần thiết | Thường kết thúc bằng lỗi |
| `merge(A,B)` | Có thể tiếp tục nhận từ nguồn còn lại | Chỉ hoàn tất khi mọi nguồn đã xong | Theo chính sách fail-fast/delay-error |
| `reduce` trên luồng hữu hạn | Tiếp tục tích lũy trạng thái | Phát kết quả cuối nếu hợp đồng toán tử cho phép | Không thể mặc nhiên coi tổng hợp dở dang là thành công |
| `join` theo khóa | Giữ trạng thái chờ bản ghi khớp, theo chính sách | Có thể giải phóng trạng thái hoặc đóng nhánh đã hết | Kích hoạt xử lý lỗi và cleanup |
| Cửa sổ thời gian | Chờ sự kiện hoặc trigger phù hợp | Có thể flush cửa sổ còn lại theo hợp đồng | Có thể hủy hoặc chuyển sang quy tắc phục hồi |

**Lưu ý:** Với cửa sổ theo *event time*, watermark hoặc trigger có thể khiến cửa sổ phát kết quả **trước khi toàn bộ nguồn hoàn tất**. Watermark cho biết tiến độ ước lượng của thời gian sự kiện, **không đồng nghĩa với `onComplete` của luồng**.

## 6. Tín hiệu Reactive Streams: `onNext`, `onComplete`, `onError`

Trong Reactive Streams, luồng được quản lý qua giao diện Publisher–Subscriber. Java cung cấp giao diện tương ứng trong `java.util.concurrent.Flow`.

```mermaid
sequenceDiagram
    participant P as Publisher
    participant S as Subscriber
    P->>S: onSubscribe(subscription)
    S->>P: request(2)
    Note over P,S: Có thể chưa có phần tử: vẫn là luồng đang hoạt động
    P->>S: onNext(10)
    P->>S: onNext(20)
    alt Hoàn tất bình thường
        P->>S: onComplete()
    else Kết thúc vì lỗi
        P->>S: onError(cause)
    end
    Note over P,S: Không có onNext nào sau tín hiệu terminal
```

Phân biệt các nhóm tín hiệu:

- **`onSubscribe(subscription)`**: cung cấp quyền điều khiển subscription; downstream gọi `request(n)` để cấp demand hoặc `cancel()` để hủy.
- **`onNext(value)`**: một phần tử đã được phát; có thể xuất hiện nhiều lần, nhưng không được vượt demand được cấp.
- **`onComplete()`**: kết thúc bình thường, không mang giá trị.
- **`onError(error)`**: kết thúc vì lỗi, mang nguyên nhân.

Khi subscriber chưa gọi `request(n)` hoặc đã dùng hết demand, **không có `onNext`** không chứng minh upstream đang thiếu dữ liệu. Có thể upstream đã có phần tử nhưng chưa được phép đẩy tiếp. Tín hiệu terminal không phải là phần tử dữ liệu và không đòi hỏi subscriber phải cấp thêm demand mới được nhận.

### Ví dụ Java 17: một luồng kết thúc và một luồng thất bại

Ví dụ sử dụng `SubmissionPublisher`, lớp cài đặt `Flow.Publisher` có sẵn trong JDK. Phần `onNext` chạy bất đồng bộ; `CountDownLatch` chỉ giúp chương trình demo chờ tín hiệu terminal để in đầy đủ.

```java
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.Flow;
import java.util.concurrent.SubmissionPublisher;
import java.util.concurrent.TimeUnit;

public class StreamEndVsError {
    static class Printer implements Flow.Subscriber<Integer> {
        private final CountDownLatch terminal = new CountDownLatch(1);

        @Override
        public void onSubscribe(Flow.Subscription subscription) {
            subscription.request(Long.MAX_VALUE); // Demo: yêu cầu không giới hạn.
        }

        @Override
        public void onNext(Integer item) {
            System.out.println("DATA: " + item);
        }

        @Override
        public void onError(Throwable error) {
            System.out.println("ERROR: " + error.getMessage());
            terminal.countDown();
        }

        @Override
        public void onComplete() {
            System.out.println("COMPLETE");
            terminal.countDown();
        }

        void awaitTerminal() throws InterruptedException {
            if (!terminal.await(5, TimeUnit.SECONDS)) {
                throw new IllegalStateException("Không thấy tín hiệu terminal");
            }
        }
    }

    public static void main(String[] args) throws InterruptedException {
        SubmissionPublisher<Integer> normal = new SubmissionPublisher<>();
        Printer normalSubscriber = new Printer();
        normal.subscribe(normalSubscriber);

        // Ngay sau subscribe, chưa có DATA cũng chưa có COMPLETE/ERROR.
        System.out.println("Chưa có dữ liệu: luồng vẫn chưa kết thúc");
        normal.submit(42);
        normal.close(); // Gửi onComplete sau khi xử lý dữ liệu đã nộp.
        normalSubscriber.awaitTerminal();

        SubmissionPublisher<Integer> failed = new SubmissionPublisher<>();
        Printer errorSubscriber = new Printer();
        failed.subscribe(errorSubscriber);
        failed.closeExceptionally(
            new IllegalStateException("Không đọc được nguồn dữ liệu")
        );
        errorSubscriber.awaitTerminal(); // Nhận onError thay vì onComplete.
    }
}
```

Một kết quả hợp lệ:

```text
Chưa có dữ liệu: luồng vẫn chưa kết thúc
DATA: 42
COMPLETE
ERROR: Không đọc được nguồn dữ liệu
```

Lời gọi `close()` làm nguồn kết thúc bình thường; `closeExceptionally(cause)` làm nguồn báo lỗi. Để mô phỏng luồng **rỗng nhưng hoàn tất bình thường**, hãy tạo publisher mới, đăng ký subscriber rồi gọi `close()` mà không gọi `submit(...)`: subscriber vẫn nhận `onComplete` dù không từng nhận `onNext`.

Trong ứng dụng thực, `request(Long.MAX_VALUE)` chỉ phù hợp với ví dụ nhỏ hoặc subscriber có khả năng tiêu thụ không giới hạn theo thiết kế. Với hệ thống có nguy cơ quá tải, hãy dùng demand theo từng đợt và quản lý sức chứa của bộ đệm.

## 7. Ngữ nghĩa tương tự trong `CompletableFuture`

`CompletableFuture<T>` mô tả **một kết quả cuối cùng**, không phải luồng nhiều phần tử. Dù khác mô hình streaming, nó cũng phân biệt được:

1. **Chưa hoàn tất:** chưa có kết quả cuối, `isDone() == false`.
2. **Hoàn tất thành công:** có kết quả (kể cả `null` nếu API cho phép).
3. **Hoàn tất ngoại lệ:** có nguyên nhân lỗi; `join()` hoặc `get()` sẽ báo ngoại lệ.
4. **Bị hủy:** là trạng thái kết thúc riêng về mặt vòng đời, thường được xem là hoàn tất ngoại lệ trong API.

```java
import java.util.concurrent.CompletableFuture;

public class FutureStates {
    static void show(String name, CompletableFuture<?> future) {
        String state;
        if (!future.isDone()) {
            state = "PENDING";
        } else if (future.isCancelled()) {
            state = "CANCELLED";
        } else if (future.isCompletedExceptionally()) {
            state = "FAILED";
        } else {
            state = "COMPLETED";
        }
        System.out.println(name + ": " + state);
    }

    public static void main(String[] args) {
        CompletableFuture<String> pending = new CompletableFuture<>();
        CompletableFuture<String> emptyValue =
            CompletableFuture.completedFuture(null);
        CompletableFuture<String> failed = new CompletableFuture<>();
        failed.completeExceptionally(
            new IllegalStateException("Dịch vụ không phản hồi")
        );

        show("pending", pending);       // PENDING
        show("emptyValue", emptyValue); // COMPLETED
        show("failed", failed);         // FAILED
    }
}
```

Điểm dễ nhầm: `CompletableFuture.completedFuture(null)` **đã có kết quả cuối**, trong khi `new CompletableFuture<>()` chưa hoàn tất. Không nên gọi `getNow(null)` rồi kết luận future chưa xong nếu kết quả bằng `null`, bởi `getNow` có thể trả `null` cả khi chưa hoàn tất lẫn khi hoàn tất thành công với `null`. Cần kiểm tra trạng thái riêng.

Tương tự, `isDone()` trả `true` cả khi thành công, thất bại hoặc bị hủy. Muốn biết **thành công hay lỗi**, phải xét thêm `isCompletedExceptionally()` và `isCancelled()` hoặc xử lý kết quả bằng `handle`, `whenComplete`, `exceptionally`.

**Giới hạn phép tương tự:** `CompletableFuture` không có `onComplete` của luồng nhiều sự kiện. Hoàn tất thành công với `null` không phải tín hiệu “stream rỗng” trừ khi ứng dụng đã định nghĩa ý nghĩa đó. Stream rỗng được mô hình hóa rõ hơn bằng luồng **không phát phần tử** rồi phát tín hiệu hoàn tất.

### Timeout và hủy không phải EOF

- `orTimeout(...)` có thể hoàn tất future theo hướng ngoại lệ do quá hạn.
- `completeOnTimeout(defaultValue, ...)` có thể hoàn tất bình thường bằng giá trị dự phòng.
- `cancel(...)` thay đổi trạng thái vòng đời thành đã hủy, không phải thành công với danh sách rỗng.

Các cơ chế này định nghĩa cách **người gọi ngừng chờ hoặc nhận kết quả thay thế**. Chúng không chứng minh nguồn dữ liệu bên ngoài đã hết phần tử; công việc bên ngoài có thể còn tiếp tục nếu không có cơ chế hủy tương ứng.

## 8. Phản ứng đúng của nút xử lý trong đồ thị dataflow

Giả sử đồ thị có hai nhánh độc lập A và B đi vào nút tổng hợp C:

```mermaid
flowchart LR
    A["Đọc đơn hàng A"] --> C["Ghép và tính C"]
    B["Đọc thanh toán B"] --> C
    C --> D["Lưu kết quả D"]
```

C cần kết quả thành công từ **cả A và B cho cùng khóa đơn hàng**. Khi quan sát nhánh B:

| Tình trạng của B | Quyết định hợp lý đối với C |
| --- | --- |
| Chưa có thanh toán cho khóa đang đợi, nhưng B còn mở | Chờ theo chính sách timeout/TTL; chưa tự kết luận thất bại |
| B báo hoàn tất, không có thanh toán khớp | Xử lý dữ liệu thiếu theo hợp đồng: bỏ qua, phát kết quả thiếu hoặc báo lỗi nghiệp vụ |
| B báo lỗi kết nối | Thực hiện chính sách lỗi, chẳng hạn retry hoặc báo thất bại |
| B có thanh toán khớp và các điều kiện khác thỏa mãn | C đủ điều kiện tính toán |

Trong **DAG tác vụ hữu hạn**, tác vụ tiền nhiệm kết thúc thành công và trả về danh sách rỗng vẫn được xem là **hoàn tất**; nút kế tiếp phải xử lý giá trị rỗng theo nghiệp vụ. Trong **luồng vô hạn**, việc chưa nhận phần tử từ nhánh B không phải tín hiệu rằng B đã hoàn tất.

### Không có kết quả sau `filter` chưa nói gì về nguồn

Nếu nguồn phát ba phần tử nhưng `filter` loại cả ba, downstream không thấy `onNext` nào. Tuy nhiên, nguồn có thể vẫn đang hoạt động. Chỉ khi nhận terminal signal, downstream mới biết luồng đã kết thúc hay thất bại. Tránh suy ra trạng thái upstream từ **số phần tử mà downstream quan sát được**.

## 9. Phục hồi lỗi, lan truyền terminal và giải phóng tài nguyên

Để thiết kế đường lỗi rõ ràng, nên tách **lỗi kỹ thuật** và **trạng thái nghiệp vụ**:

- **Không tìm thấy đơn hàng:** nếu truy vấn đã hoàn thành hợp lệ, có thể biểu diễn bằng `Optional.empty()`, danh sách rỗng hoặc mã trạng thái nghiệp vụ.
- **Không thể truy vấn do mất kết nối:** nên biểu diễn thành lỗi hoặc kết quả có trường nguyên nhân; không âm thầm biến thành “không tìm thấy”.
- **Đã đọc hết tập dữ liệu:** phát kết thúc bình thường theo hợp đồng luồng.
- **Chưa nhận được dữ liệu trong ngưỡng thời gian:** áp dụng timeout có chủ đích; quyết định báo lỗi, giá trị dự phòng hay tiếp tục chờ.

Khi một luồng báo `onError`, subscription đó đã kết thúc. Toán tử phục hồi như *switch sang nguồn dự phòng* thường tạo hoặc dùng nguồn kế tiếp để phát dữ liệu mới; nó **không khôi phục lại subscription đã gửi `onError`**.

Trong hệ phân tán, một lần retry có thể tạo kết quả trùng lặp nếu tác vụ trước đã thực hiện side effect nhưng tín hiệu thành công bị mất. Khi thiết kế phục hồi cần chú ý định danh yêu cầu, idempotency, checkpoint, chính sách ack và cách tiếp tục dữ liệu còn dở. Không dùng retry vô hạn để che khuất lỗi xác thực hoặc lỗi nghiệp vụ không thể tự khắc phục.

Khi nhận tín hiệu terminal, nút có trạng thái phải cleanup phù hợp: đóng kết nối và nguồn đã mở, giải phóng buffer, ngừng tác vụ không còn cần, đồng thời lưu kết quả/lỗi phục vụ giám sát. Phân biệt việc **đóng tài nguyên** với **phát `onComplete`**: cleanup có thể xảy ra cả ở nhánh lỗi hoặc nhánh hủy.

## 10. Những nhầm lẫn dễ dẫn tới bug

| Nhầm lẫn | Lỗi hệ thống có thể xảy ra | Cách tránh |
| --- | --- | --- |
| Im lặng nghĩa là EOF | Kết thúc pipeline trước khi phần tử đến trễ | Chỉ kết thúc trên terminal signal/hợp đồng rõ ràng |
| Timeout nghĩa là dữ liệu rỗng | Báo không có giao dịch trong khi nguồn chỉ phản hồi chậm | Tách timeout khỏi kết quả hợp lệ |
| Không có phần tử sau `filter` nghĩa là nguồn hoàn tất | Đóng sớm hoặc không theo dõi lỗi upstream | Theo dõi `onComplete` và `onError` riêng |
| `null` nghĩa là chưa có kết quả future | Diễn giải sai future đã hoàn tất | Kiểm tra `isDone` và trạng thái hoàn tất |
| `isDone()` nghĩa là thành công | Bỏ qua lỗi hoặc cancellation | Kiểm tra trạng thái ngoại lệ và xử lý failure |
| Mọi upstream đã im lặng nên `merge` có thể kết thúc | Bỏ sót phần tử đến muộn | Đợi terminal signal theo quy tắc toán tử |
| Dùng `onNext(null)` để báo EOF | Vi phạm hợp đồng Reactive Streams | Dùng `onComplete()` |
| Không phân biệt error và completion trong monitoring | Che khuất sự cố, giảm độ tin cậy dữ liệu | Đếm riêng completion, error, timeout, cancellation |

## 11. Tự kiểm tra

**Câu 1.** Một nguồn chưa phát phần tử trong 5 phút, nhưng không có `onComplete` hoặc `onError`. Có được kết luận luồng rỗng và đã kết thúc không?

*Đáp án:* Không. Nguồn có thể vẫn hoạt động, đang đợi sự kiện, bị hạn chế demand hoặc tạm thời không có dữ liệu. Chỉ kết luận theo tín hiệu/hợp đồng và chính sách timeout nếu có.

**Câu 2.** Một stream phát `onComplete()` ngay sau khi subscribe mà chưa có `onNext`. Đây là lỗi hay nguồn đang đợi?

*Đáp án:* Đây là **luồng rỗng hoàn tất bình thường**. Không phải lỗi và không còn chờ thêm dữ liệu trên subscription đó.

**Câu 3.** Một future đã `isDone() == true`, nhưng `join()` ném `CompletionException`. Nó đang pending, hoàn tất thành công hay thất bại?

*Đáp án:* Future đã hoàn tất **ngoại lệ**. `isDone()` chỉ khẳng định đã kết thúc trạng thái chờ, không khẳng định thành công.

**Câu 4.** Trong `zip(A, B)`, A đã có ba phần tử, B mới có hai phần tử và chưa kết thúc. Khi nào cặp thứ ba có thể xuất hiện? Nếu B kết thúc bình thường sau hai phần tử thì sao?

*Đáp án:* Khi B có phần tử thứ ba, cặp mới có thể hình thành. Nếu B kết thúc và không còn phần tử chưa ghép, cặp thứ ba không thể xuất hiện; `zip` kết thúc theo hợp đồng toán tử.

**Câu 5.** Downstream hết demand nên không nhận `onNext`. Điều này nói lên điều gì về upstream?

*Đáp án:* Chỉ từ việc không nhận phần tử, ta không biết upstream có dữ liệu sẵn hay chưa. Phải xét cơ chế backpressure và tín hiệu terminal; không suy luận upstream đã hết dữ liệu.

## Ghi nhớ

**Chưa có dữ liệu** là trạng thái đang đợi hoặc quan sát chưa thấy phần tử mới. **Hết dữ liệu** là nguồn kết thúc bình thường, và **lỗi** là nguồn kết thúc bất thường với nguyên nhân. Ba trường hợp phải được biểu diễn, truyền và xử lý khác nhau. Trong Reactive Streams, `onNext` mang dữ liệu còn `onComplete`/`onError` mang hai cách kết thúc; trong `CompletableFuture`, cần phân biệt future chưa hoàn tất, hoàn tất thành công, hoàn tất ngoại lệ và bị hủy.

Khi xây dựng pipeline dataflow, luôn xác định tín hiệu nào chứng minh **đã kết thúc**, trường hợp nào chỉ là **tạm thời chưa có dữ liệu**, và chính sách nào xử lý **lỗi, timeout, cancellation**. Phân biệt đúng những ngữ nghĩa này giúp các nút ghép luồng, scheduler và cơ chế backpressure phối hợp chính xác, tránh mất dữ liệu và tránh treo hệ thống.
