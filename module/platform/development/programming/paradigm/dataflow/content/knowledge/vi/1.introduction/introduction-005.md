# Khi nào dữ liệu sẵn sàng kích hoạt một phép tính?

Trong lập trình **dataflow**, một phép tính được kích hoạt khi những dữ liệu mà nó phụ thuộc đã đến và thỏa mãn quy tắc nhận dữ liệu của phép tính đó. Ta không cần ra lệnh thủ công rằng “chạy bước B ngay sau bước A” nếu quan hệ phụ thuộc đã được mô tả rõ trong đồ thị. Tuy nhiên, **có dữ liệu đến**, **đủ điều kiện thực thi** và **thực sự được bộ lập lịch cho chạy** là ba thời điểm có thể khác nhau.

Bài này thuộc phần *Nhập môn* của **DATAFLOW_PROGRAMMING**. Các khái niệm về luồng dữ liệu, đồ thị phụ thuộc và thời điểm kích hoạt sẽ là nền tảng để thiết kế pipeline, ghép luồng, lập lịch, backpressure, xử lý phân tán và triển khai bằng `CompletableFuture` hoặc Reactive Streams.

## 1. Từ thứ tự câu lệnh sang sự sẵn sàng của dữ liệu

Giả sử cần lập hóa đơn cho một đơn hàng. Hệ thống phải có **chi tiết đơn hàng** và **thông tin khách hàng** để tính mức giảm giá. Hai thao tác tải dữ liệu có thể tiến hành song song; phép tính hóa đơn chỉ được bắt đầu khi có đủ hai kết quả tương ứng.

```mermaid
flowchart LR
    S[Nhận yêu cầu tạo hóa đơn] --> A[Tải đơn hàng]
    S --> B[Tải khách hàng]
    A --> C[Tính hóa đơn]
    B --> C
    C --> D[Tạo thông báo]
```

Các ô biểu thị **nút xử lý** (operator/task); các mũi tên biểu thị **quan hệ phụ thuộc dữ liệu**. Trong ví dụ này, nút `Tính hóa đơn` có hai đầu vào bắt buộc. Nếu đơn hàng đã tải xong nhưng khách hàng chưa tải xong, nút vẫn phải chờ. Ngược lại, khi cả hai đã sẵn sàng, nó trở thành một công việc *có thể chạy*.

Cách nhìn theo dataflow giúp ta diễn tả **điều kiện** thực thi thay vì cố định một trình tự duy nhất. Trong nhiều hệ thống, “đồ thị” có thể là DAG (đồ thị có hướng không chu trình); ở các hệ thống có vòng lặp, vòng phản hồi còn cần thêm trạng thái hoặc token ban đầu để tránh chờ vô hạn.

## 2. Ba mốc thời điểm cần phân biệt

1. **Dữ liệu xuất hiện (arrival):** một nguồn phát sự kiện, trả về kết quả hoặc gửi một phần tử tới đầu vào của nút.
2. **Nút đủ điều kiện (readiness/firing condition):** quy tắc của nút đã được thỏa mãn; chẳng hạn hai đầu vào bắt buộc đều có giá trị của cùng một yêu cầu.
3. **Nút bắt đầu chạy (scheduling/execution):** runtime cấp luồng xử lý, tài nguyên và quyền phát kết quả cho nút. Thời điểm này có thể muộn hơn readiness nếu bộ lập lịch đang bận, hàng đợi đầy hoặc downstream chưa có nhu cầu nhận dữ liệu.

Có thể mô tả điều kiện của một nút ghép hai đầu vào theo khóa `k` như sau:

\[
\operatorname{ready}(v,k)=\operatorname{available}(A,k)\land\operatorname{available}(B,k)
\]

Biểu thức này **chỉ áp dụng cho loại phép tính yêu cầu cả A và B**. Nó không phải quy tắc chung cho mọi toán tử dataflow. Nút `merge`, chẳng hạn, có thể xử lý ngay khi *một trong hai* đầu vào có phần tử; nút xử lý cửa sổ thời gian lại có thể cần chờ một tín hiệu đóng cửa sổ.

Ngoài ra, “đã sẵn sàng” thường nói về **điều kiện dữ liệu**. Một bản ghi sai định dạng vẫn có thể đã tới đủ đầu vào nhưng bị kiểm tra nghiệp vụ từ chối khi chạy. Thiết kế tốt phải nêu rõ cả *quy tắc kích hoạt*, *quy tắc xác thực* và *quy tắc xử lý lỗi*.

## 3. Những quy tắc kích hoạt phổ biến

Không phải nút nào cũng đợi tất cả các luồng kết thúc. Quy tắc chính xác tùy kiểu xử lý:

| Kiểu nút | Khi nào nút có thể xử lý? | Ví dụ |
| --- | --- | --- |
| `map` / biến đổi một đầu vào | Khi có một phần tử đầu vào và có khả năng tiếp nhận | Đổi đơn vị tiền tệ cho mỗi giao dịch |
| `merge` / hợp luồng | Khi bất kỳ luồng đầu vào nào phát phần tử | Hợp log từ hai dịch vụ |
| `zip` | Khi mỗi đầu vào có **một phần tử chưa ghép** để tạo thành cặp | Ghép phần tử thứ `i` của A với phần tử thứ `i` của B |
| `combineLatest` | Sau khi **mỗi đầu vào đã phát ít nhất một giá trị**, sau đó mỗi cập nhật mới có thể kích hoạt | Tính giao diện từ giá và tỉ giá gần nhất |
| `join` theo khóa | Khi có các bản ghi **khớp cùng khóa** theo điều kiện join và chính sách thời gian | Ghép đơn hàng với khách hàng theo `customerId` |
| `allOf` / barrier | Khi **mọi tác vụ được yêu cầu** hoàn tất thành công để tạo kết quả tổng hợp | Chờ đủ ba bước kiểm tra độc lập |
| Cửa sổ streaming | Khi điều kiện xuất kết quả của cửa sổ được thỏa mãn: số lượng, thời gian xử lý, watermark hoặc trigger của hệ thống | Tổng hợp số giao dịch theo cửa sổ 1 phút |

**Lưu ý về `zip`:** một cặp phần tử chỉ có ý nghĩa nếu thứ tự của hai luồng thật sự tương ứng. Với dữ liệu đến không đồng bộ theo `orderId`, ghép theo khóa thường đúng hơn ghép theo vị trí. Với `combineLatest`, giá trị đầu vào có thể là giá trị **gần nhất** chứ không nhất thiết được sinh cùng thời điểm; nên xác định rõ yêu cầu về độ mới.

### Ví dụ: vì sao “cả hai luồng đều đã có dữ liệu” chưa đủ?

Giả sử hai luồng trả về dữ liệu như sau:

| Thời điểm | Luồng đơn hàng | Luồng thông tin thanh toán | Có thể hoàn tất đơn `O-10`? |
| --- | --- | --- | --- |
| 10:00:00 | Nhận `O-10` | Chưa có dữ liệu | Chưa |
| 10:00:01 | — | Nhận thanh toán của `O-11` | Chưa: sai khóa |
| 10:00:03 | — | Nhận thanh toán của `O-10` | Có: đủ cặp đúng khóa |

Ở 10:00:01, **mỗi luồng đều có dữ liệu**, nhưng chưa có cặp phù hợp để thực hiện phép tính cho `O-10`. Runtime hoặc ứng dụng phải lưu trạng thái chờ theo khóa, quản lý thời gian tồn tại của dữ liệu và xử lý trường hợp bản ghi tương ứng không bao giờ đến.

## 4. Dataflow theo lô và dataflow liên tục có điều kiện khác nhau

### Xử lý theo lô hoặc DAG tác vụ hữu hạn

Mỗi nút thường biểu diễn một tác vụ tạo ra một kết quả. Nút downstream chờ các tác vụ tiền nhiệm cần thiết kết thúc. Khi nút A và B đã cung cấp kết quả, C có thể thực thi. Đây là mô hình dễ thấy trong build system, tính toán song song, workflow và `CompletableFuture`.

```text
Tải dữ liệu A ───┐
                ├──> Tổng hợp C ──> Xuất kết quả D
Tải dữ liệu B ───┘

Tại t1: A hoàn tất, B chưa hoàn tất  -> C chưa sẵn sàng
Tại t2: A và B hoàn tất              -> C sẵn sàng
Tại t3: executor nhận công việc C    -> C thực sự chạy
```

**Hoàn tất** ở đây cần được hiểu theo trạng thái: thành công, thất bại hoặc bị hủy. Nếu đầu vào bắt buộc thất bại, hệ thống thường chuyển lỗi xuống nút phụ thuộc hoặc chạy nhánh dự phòng; không nên chờ một giá trị thành công sẽ không bao giờ tồn tại.

### Xử lý streaming

Một nút có thể thực thi **nhiều lần**, mỗi lần cho một phần tử, một cặp phần tử hoặc một cửa sổ. Luồng thường không có thời điểm “kết thúc toàn bộ” vì sự kiện tiếp tục đến. Do đó, việc chờ **cả luồng kết thúc** trước khi chạy `map` hoặc `merge` sẽ làm mất ý nghĩa streaming.

Với streaming có trạng thái, cần xác định rõ:

- **Đơn vị kích hoạt:** một sự kiện, cặp sự kiện cùng khóa hay một cửa sổ đã đủ điều kiện?
- **Khóa tương quan:** dữ liệu nào thuộc cùng đơn hàng, người dùng hoặc phiên làm việc?
- **Chính sách thời gian:** dùng thời gian sự kiện (*event time*) hay thời gian hệ thống xử lý (*processing time*)?
- **Phát kết quả:** phát ngay, phát mỗi lần cập nhật, đợi watermark hoặc đợi trigger cụ thể?

Ví dụ, khi tính số lượt truy cập theo cửa sổ event time 12:00–12:01, một hệ thống có thể chờ **watermark** vượt qua mốc kết thúc cửa sổ rồi mới phát kết quả chính. Watermark là ước lượng tiến độ thời gian sự kiện; cách xử lý sự kiện đến muộn, cập nhật kết quả và đóng cửa sổ phụ thuộc chính sách của từng framework.

## 5. Hiện thực bằng `CompletableFuture` trong Java

`CompletableFuture` mô hình hóa kết quả sẽ xuất hiện trong tương lai. Các hàm tổ hợp cho phép mô tả quan hệ phụ thuộc mà không phải tự viết vòng lặp kiểm tra “đã xong chưa”. Ví dụ Java 17 dưới đây chạy hai bước tải độc lập rồi tính hóa đơn khi **cả hai** hoàn tất thành công.

```java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

public class DataReadyDemo {
    record Order(String id, String customerId, long amountVnd) {}
    record Customer(String id, boolean vip) {}
    record Invoice(String orderId, long amountVnd) {}

    public static void main(String[] args) {
        ExecutorService executor = Executors.newFixedThreadPool(3);
        try {
            // Hai nhánh không phụ thuộc nhau: có thể chạy đồng thời.
            CompletableFuture<Order> orderReady =
                CompletableFuture.supplyAsync(
                    () -> new Order("O-42", "C-7", 200_000), executor);

            CompletableFuture<Customer> customerReady =
                CompletableFuture.supplyAsync(
                    () -> new Customer("C-7", true), executor);

            // Chỉ được kích hoạt khi cả hai future hoàn tất thành công.
            CompletableFuture<Invoice> invoiceReady =
                orderReady.thenCombineAsync(customerReady, (order, customer) -> {
                    if (!order.customerId().equals(customer.id())) {
                        throw new IllegalArgumentException("Sai mã khách hàng");
                    }
                    long total = customer.vip()
                        ? order.amountVnd() * 90 / 100
                        : order.amountVnd();
                    return new Invoice(order.id(), total);
                }, executor);

            // Bước này chỉ phụ thuộc vào kết quả của invoiceReady.
            CompletableFuture<String> messageReady =
                invoiceReady.thenApply(invoice ->
                    "Hóa đơn " + invoice.orderId() + ": "
                    + invoice.amountVnd() + " VND");

            // join() ở điểm cuối chỉ để chương trình ví dụ chờ và in kết quả.
            System.out.println(messageReady.join());
        } finally {
            executor.shutdown();
        }
    }
}
```

Kết quả:

```text
Hóa đơn O-42: 180000 VND
```

Thời điểm hai nhánh chạy xong có thể khác nhau, nhưng `thenCombineAsync` đảm bảo hàm tổ hợp chỉ được đưa vào thực thi sau khi cả hai kết quả cần thiết sẵn sàng. Không có vòng `while` chờ thủ công và cũng không gọi `join()` bên trong các tác vụ đang đợi nhau. Khi một future thất bại, future kết hợp hoàn tất ở trạng thái lỗi; có thể dùng `exceptionally`, `handle` hoặc `whenComplete` để thực hiện chính sách lỗi phù hợp.

Ba thao tác thường gặp nên phân biệt:

| API | Quan hệ phụ thuộc | Khi nào bước tiếp theo đủ điều kiện? |
| --- | --- | --- |
| `thenApply(f)` | Một kết quả → biến đổi thành kết quả khác | Future trước hoàn tất thành công |
| `thenCombine(other, f)` | Hai kết quả độc lập → một kết quả | Cả hai future hoàn tất thành công |
| `thenCompose(f)` | Kết quả thứ nhất quyết định future thứ hai | Future thứ nhất có kết quả để tạo tác vụ phụ thuộc, rồi chờ tác vụ đó hoàn tất |

Chẳng hạn, nếu **phải đọc đơn hàng mới biết `customerId`** để tải khách hàng, đó là quan hệ phụ thuộc tuần tự thích hợp cho `thenCompose`, chứ không thể tùy ý khởi chạy truy vấn khách hàng trước. Việc dùng phiên bản `Async` với một `Executor` còn cho phép kiểm soát nơi công việc được lập lịch; nó không thay đổi điều kiện dữ liệu cần thiết.

## 6. Streaming: sẵn sàng còn phụ thuộc khả năng nhận của downstream

Trong Reactive Streams, tín hiệu dữ liệu từ upstream và **demand** từ downstream cùng ảnh hưởng đến việc dòng dữ liệu được chuyển tiếp. Subscriber gửi `request(n)` để thông báo số phần tử tối đa mình sẵn sàng nhận thêm. Upstream phải tôn trọng lượng demand được yêu cầu; đây là cơ chế nền tảng của **backpressure**.

```mermaid
flowchart LR
    P[Publisher: tạo sự kiện] -->|onNext khi có demand| O[Operator: biến đổi]
    O -->|onNext khi có demand| S[Subscriber: ghi kết quả]
    S -.->|request n| O
    O -.->|request m| P
```

Một phần tử có thể **đã được tạo ra** ở nguồn nhưng chưa được chuyển sang bước kế tiếp vì downstream chưa yêu cầu thêm hoặc một hàng đợi đệm đang đầy. Vì vậy cần tách điều kiện “đã đủ dữ liệu cho phép tính” khỏi điều kiện “hệ thống hiện có thể tiếp nhận hoặc chạy phép tính”. Tùy framework và toán tử, dữ liệu có thể được đệm, upstream bị làm chậm, hoặc áp dụng chiến lược loại bỏ/báo lỗi khi quá tải. Không mặc định rằng mọi framework đều lưu được vô hạn sự kiện.

Trong hệ thống thực, câu hỏi đúng không chỉ là **“dữ liệu đã tới chưa?”**, mà còn là **“đã tới đúng dữ liệu, đủ theo quy tắc của nút, và downstream có khả năng tiếp nhận kết quả chưa?”**

## 7. Những tình huống khiến phép tính chờ sai hoặc chạy sai

| Tình huống | Rủi ro | Cách thiết kế |
| --- | --- | --- |
| Một nhánh không bao giờ trả kết quả | Nút ghép đợi mãi, giữ dữ liệu trong bộ nhớ | Đặt timeout, TTL và nhánh xử lý dữ liệu thiếu |
| Có kết quả nhưng khác khóa | Ghép nhầm khách hàng, đơn hàng hoặc phiên | Dùng khóa tương quan và kiểm tra khóa trước khi tính |
| Bản ghi trùng hoặc tới sai thứ tự | Tính lặp hoặc ghi đè kết quả cũ | Quy định cách xử lý duplicate, thứ tự, phiên bản và idempotency |
| Sự kiện đến muộn | Kết quả cửa sổ sai hoặc thay đổi sau khi đã xuất | Dùng watermark, chính sách lateness và cập nhật kết quả nếu cần |
| Một phép tính ném lỗi | Chuỗi phụ thuộc ngừng hoặc lỗi lan xuống | Xác định retry, fallback, dead-letter hoặc trạng thái thất bại |
| Hàng đợi tăng không giới hạn | Tăng độ trễ, hết bộ nhớ | Kiểm soát demand, buffer và giới hạn tài nguyên |
| Chu trình phụ thuộc không có dữ liệu ban đầu | Các nút cùng đợi lẫn nhau | Cấp token/trạng thái khởi tạo hoặc thiết kế lại chu trình |

Đừng dùng thao tác **polling liên tục** để xem dữ liệu đã sẵn sàng chưa nếu runtime đã có cơ chế completion/callback/subscription. Cách tổ hợp future hoặc đăng ký nhận sự kiện thường thể hiện rõ quan hệ phụ thuộc hơn và tránh lãng phí CPU. Với hệ phân tán, còn cần cân nhắc giao nhận lặp, lưu trạng thái, checkpoint và việc phục hồi sau lỗi; thời điểm “sẵn sàng” của dữ liệu phải nhất quán với chính sách phục hồi đó.

## 8. Cách tự kiểm tra quy tắc kích hoạt trong một pipeline

Trước khi cài một nút xử lý, hãy trả lời theo thứ tự:

1. **Đầu vào bắt buộc là gì?** Một phần tử, tất cả các nhánh, hay một tập dữ liệu trong khoảng thời gian xác định?
2. **Chúng liên hệ với nhau bằng gì?** Vị trí trong luồng, khóa định danh, thứ tự phiên bản hay event time?
3. **Sự kiện nào đánh dấu đủ dữ liệu?** Có giá trị mới, future hoàn tất, đủ cặp theo khóa hay watermark đi qua ranh giới?
4. **Nếu dữ liệu không đến, đến trễ hoặc lỗi thì sao?** Chờ tới bao giờ, báo lỗi, bỏ qua hay phát kết quả tạm thời?
5. **Khi đủ dữ liệu, có thể chạy ngay không?** Executor còn tài nguyên không, downstream còn demand không, buffer có giới hạn gì?
6. **Kết quả được phát bao nhiêu lần?** Một lần cho toàn tác vụ, một lần cho từng phần tử hay nhiều lần cập nhật trong một cửa sổ?

Khi quan sát hệ thống, có thể đo độ trễ từ lúc phần dữ liệu cuối cùng cần thiết xuất hiện đến lúc nút bắt đầu chạy, thời gian xử lý, kích thước hàng đợi, số bản ghi đang chờ ghép và số sự kiện bị timeout. Các chỉ số này giúp phân biệt **chờ dữ liệu** với **chờ tài nguyên**, hai nguyên nhân có cách xử lý khác nhau.

### Tự luyện tập

**Câu 1.** A và B là hai future độc lập. A hoàn tất lúc 09:00:01, B hoàn tất lúc 09:00:04. Phép tính C dùng `A.thenCombine(B, ...)` có thể bắt đầu trước 09:00:04 không?

*Đáp án:* Không. C chỉ đủ dữ liệu sau khi cả A và B hoàn tất thành công. Dù đã đủ dữ liệu lúc 09:00:04, thời điểm C thực sự chạy còn phụ thuộc bộ lập lịch.

**Câu 2.** Hai luồng sự kiện chứa đơn hàng và thanh toán. Đơn `O-1` đến trước, thanh toán `O-2` đến sau. Có thể kích hoạt bước xác nhận `O-1` không?

*Đáp án:* Không, nếu xác nhận cần thanh toán khớp `orderId`. Cần lưu đơn `O-1` tới khi nhận được thanh toán của chính `O-1`, hoặc áp dụng chính sách timeout/dữ liệu thiếu.

**Câu 3.** Một publisher có dữ liệu nhưng subscriber chưa gửi `request(n)` với `n > 0`. Publisher có được gửi `onNext` vượt quá demand đã cấp không?

*Đáp án:* Không theo hợp đồng Reactive Streams. Nguồn phải chờ demand phù hợp hoặc áp dụng cơ chế kiểm soát nguồn/đệm theo thiết kế; không được đẩy phần tử vượt quá số lượng đã được yêu cầu.

## Ghi nhớ

**Dữ liệu kích hoạt phép tính khi thỏa mãn quy tắc phụ thuộc của chính phép tính đó.** Với DAG theo lô, đó thường là sự hoàn tất của các tác vụ tiền nhiệm. Với streaming, đó có thể là một phần tử mới, một cặp cùng khóa, một tập hợp giá trị gần nhất hoặc một trigger của cửa sổ. Và ngay cả khi **đã đủ dữ liệu**, tốc độ thực thi vẫn chịu ảnh hưởng của scheduler, tài nguyên và backpressure. Phân biệt đúng những lớp điều kiện này giúp thiết kế pipeline vừa đúng ngữ nghĩa vừa vận hành ổn định.
