# Lập trình theo luồng dữ liệu (dataflow programming) là gì?

> **Ý tưởng cốt lõi:** Trong lập trình theo luồng dữ liệu, một phép tính được thực hiện khi **dữ liệu đầu vào mà nó phụ thuộc đã sẵn sàng**. Chương trình được mô tả như mạng lưới các bước xử lý và các luồng dữ liệu nối giữa chúng, thay vì chỉ như một chuỗi lệnh chạy từ trên xuống dưới.

## 1. Tại sao cần tư duy theo luồng dữ liệu?

Xét một dịch vụ báo giá đơn hàng. Sau khi xác thực đơn hàng, hệ thống cần:

- Tính giá sau chiết khấu.
- Tra cứu phí giao hàng dựa trên địa chỉ và khối lượng.
- Kết hợp hai kết quả để trả về tổng tiền.

Phí giao hàng không cần chờ phép tính chiết khấu, và ngược lại. Tuy nhiên, bước tính tổng **phải** chờ cả hai. Nếu chỉ nghĩ theo thứ tự các dòng lệnh, ta dễ viết hai thao tác độc lập nối tiếp nhau và làm tăng thời gian chờ. Nếu nghĩ theo **quan hệ phụ thuộc**, ta thấy ngay phần nào có thể chạy đồng thời và phần nào phải đồng bộ.

Đó là vấn đề mà **dataflow programming** giúp diễn đạt: mô hình hóa công việc dựa trên dữ liệu cần có, cách dữ liệu được biến đổi và điều kiện để kết quả có thể đi tiếp.

Sau bài này, người học có thể:

1. Giải thích dataflow programming bằng khái niệm **nút**, **cạnh**, **dữ liệu** và **phụ thuộc**.
2. Đọc và phác thảo một đồ thị dataflow đơn giản có nhánh song song và điểm hợp nhất.
3. Phân biệt dataflow với lối tổ chức lệnh tuần tự, đồng thời hiểu mối liên hệ với lập trình bất đồng bộ và Reactive Streams.
4. Nhận diện lợi ích, giới hạn và những lỗi thường gặp khi áp dụng dataflow.

## 2. Dataflow programming là gì?

**Lập trình theo luồng dữ liệu (dataflow programming)** là một mô hình lập trình trong đó chương trình được biểu diễn bằng **đồ thị của các thao tác tính toán và sự phụ thuộc dữ liệu giữa chúng**. Một thao tác có thể bắt đầu hoặc tạo đầu ra mới khi các đầu vào cần thiết đã có. Kết quả của thao tác này trở thành đầu vào cho thao tác khác.

Một đồ thị dataflow thường có các thành phần:

| Thành phần | Ý nghĩa | Ví dụ trong hệ thống báo giá |
| --- | --- | --- |
| **Nút (node/operator)** | Bước biến đổi, tính toán hoặc xử lý dữ liệu | Xác thực đơn hàng, tính chiết khấu |
| **Cạnh (edge/connection)** | Đường truyền giá trị hoặc biểu diễn sự phụ thuộc | Đơn hàng hợp lệ → tính phí giao hàng |
| **Đầu vào (input)** | Giá trị mà nút cần để làm việc | Địa chỉ nhận hàng, tổng tiền hàng |
| **Đầu ra (output)** | Giá trị nút tạo ra cho bước sau | Phí vận chuyển, giá sau giảm |
| **Điểm phân nhánh (fan-out)** | Một kết quả được nhiều nút tiếp nhận | Đơn hàng hợp lệ dùng cho hai phép tính |
| **Điểm hợp nhất (fan-in/join)** | Bước cần kết quả từ nhiều nhánh | Tổng tiền = giá sau giảm + phí giao hàng |

**Đồ thị có hướng (directed graph)** là cách biểu diễn tự nhiên: mũi tên chỉ chiều dữ liệu hoặc phụ thuộc đi từ nút cung cấp đến nút tiêu thụ. Với một tác vụ hữu hạn không có vòng lặp, các nút thường tạo thành **DAG** (*Directed Acyclic Graph* — đồ thị có hướng không chu trình).

~~~mermaid
flowchart TD
    A["Đơn hàng đầu vào"] --> B["Xác thực đơn hàng"]
    B --> C["Tính giá sau chiết khấu"]
    B --> D["Tính phí giao hàng"]
    C --> E["Tổng hợp báo giá"]
    D --> E
    E --> F["Trả kết quả"]
~~~

Trong sơ đồ:

- **B** phải hoàn thành trước **C** và **D** vì cả hai cần đơn hàng hợp lệ.
- **C** và **D** không phụ thuộc lẫn nhau, nên *có thể* thực hiện đồng thời nếu runtime và tài nguyên cho phép.
- **E** chỉ có thể tạo báo giá khi **cả C lẫn D** đã có kết quả.
- **F** dùng kết quả của **E**; không cần biết trước C hay D sẽ hoàn thành trước.

Một đặc điểm quan trọng là **quan hệ phụ thuộc không đồng nghĩa với thứ tự thời gian cố định**. Đồ thị chỉ nói bước nào cần dữ liệu của bước nào. Bộ lập lịch quyết định lúc nào và ở đâu thực hiện các nút sẵn sàng.

## 3. Cơ chế thực thi: dữ liệu sẵn sàng thì nút được kích hoạt

Có thể hiểu tiến trình xử lý bằng bốn bước:

1. **Nhận dữ liệu:** Các nút nguồn nhận đầu vào từ người dùng, tệp, hàng đợi, sự kiện hoặc một phép tính trước đó.
2. **Kiểm tra phụ thuộc:** Runtime xác định nút nào đã có đủ đầu vào theo quy tắc của đồ thị.
3. **Kích hoạt tính toán:** Nút sẵn sàng được đưa vào lịch chạy. Nó có thể chạy trên cùng luồng, luồng khác hoặc máy khác tùy cách triển khai.
4. **Phát đầu ra:** Kết quả được chuyển tới các nút phía sau; các nút vừa được cấp đủ dữ liệu có thể tiếp tục chạy.

Trong một số mô hình dataflow cổ điển, dữ liệu di chuyển qua cạnh được hình dung dưới dạng **token**. Khi một nút nhận đủ token cần thiết, nó có thể *fire* (kích hoạt), tiêu thụ token đầu vào và tạo token đầu ra. Đây là mô hình tư duy hữu ích; **không phải** mọi thư viện dataflow đều cài đặt token hoặc thực thi đúng cơ chế này.

Ví dụ với đơn hàng có giá gốc 500.000 đồng, giảm 10% và phí giao hàng 20.000 đồng:

| Nút | Dữ liệu cần có | Kết quả minh họa |
| --- | --- | --- |
| Xác thực | Đơn hàng đầu vào | Đơn hàng hợp lệ |
| Chiết khấu | Đơn hàng hợp lệ | 450.000 đồng |
| Giao hàng | Đơn hàng hợp lệ | 20.000 đồng |
| Tổng hợp | 450.000 và 20.000 đồng | **470.000 đồng** |

Hệ thống không cần chờ nhánh chiết khấu xong mới **bắt đầu** tính giao hàng. Điều kiện cần bảo toàn là phép cộng cuối cùng chỉ chạy khi đủ hai số. Nếu phí giao hàng phụ thuộc vào giá sau giảm (ví dụ miễn phí khi giá đã giảm đạt ngưỡng), ta phải **thêm cạnh** từ nút chiết khấu sang nút giao hàng; lúc đó hai nhánh không còn độc lập.

### Đồ thị diễn tả điều gì và không tự bảo đảm điều gì?

Đồ thị diễn tả **phụ thuộc dữ liệu**. Nó không tự bảo đảm:

- Các nút độc lập chắc chắn chạy song song; điều này phụ thuộc scheduler, executor, tài nguyên và cách triển khai.
- Mọi hàm đều thuần khiết; một nút vẫn có thể gọi API, đọc cơ sở dữ liệu hoặc thay đổi trạng thái.
- Hệ thống tự có retry, timeout, backpressure hay khả năng chạy phân tán.
- Kết quả của các nút có side effect sẽ có thứ tự cố định nếu không thể hiện ràng buộc đó trong đồ thị.

Các khả năng trên phải được thiết kế và cấu hình theo framework sử dụng.

## 4. So sánh với các cách tổ chức chương trình khác

Lối viết mệnh lệnh truyền thống thường nhấn mạnh **lệnh nào chạy trước, lệnh nào chạy sau**:

~~~java
Order order = validate(input);
int discountedPrice = calculateDiscountedPrice(order);
int shippingFee = calculateShippingFee(order);
int total = discountedPrice + shippingFee;
~~~

Đoạn mã trên chạy tuần tự theo thứ tự biểu thức được đánh giá, dù hai phép tính giữa không phụ thuộc nhau. Tư duy dataflow mô tả mối quan hệ:

~~~text
                   +--> calculateDiscountedPrice --+
validate(input) ---|                              +--> sum
                   +--> calculateShippingFee ------+
~~~

| Khía cạnh | Cách tổ chức theo điều khiển/tuần tự | Cách tổ chức theo dataflow |
| --- | --- | --- |
| Trọng tâm | Thứ tự câu lệnh và nhánh điều khiển | Giá trị, biến đổi và sự phụ thuộc dữ liệu |
| Tiếp tục xử lý khi | Luồng điều khiển đi đến câu lệnh | Các đầu vào cần thiết đã sẵn sàng |
| Song song | Thường phải biểu diễn bằng thread/task riêng | Các nút độc lập thể hiện cơ hội song song ngay trên đồ thị |
| Khả năng quan sát | Theo call stack, thứ tự lời gọi | Theo node, edge, thời gian chờ, queue và dòng dữ liệu |
| Điểm khó | Điều khiển nhiều nhánh bất đồng bộ thủ công | Quản lý lifecycle, backpressure, lỗi và trạng thái giữa các nút |

Hai cách tư duy **có thể cùng tồn tại**: thân mỗi nút dataflow vẫn có thể là mã mệnh lệnh bình thường. Nhiều thư viện biểu diễn các phụ thuộc bằng API gọi hàm thay vì bằng sơ đồ trực quan.

Dataflow cũng liên quan nhưng không đồng nhất với những khái niệm sau:

- **Event-driven programming:** Nhấn mạnh phản ứng với sự kiện xảy ra; một sự kiện có thể là đầu vào cho đồ thị dataflow, nhưng không phải mọi hệ thống xử lý sự kiện đều có đồ thị phụ thuộc rõ ràng.
- **Reactive programming:** Nhấn mạnh phản ứng trước thay đổi và luồng giá trị theo thời gian. Nhiều pipeline reactive mang cấu trúc dataflow, nhưng một phép tính dataflow chỉ chạy **một lần** cũng hợp lệ.
- **Lập trình hàm (functional programming):** Các hàm thuần giúp nút dễ kiểm thử và chạy song song; dataflow không bắt buộc tất cả các nút là hàm thuần.
- **Bất đồng bộ (asynchronous programming):** Cung cấp cách làm việc không phải chờ tại mỗi bước; dataflow bổ sung bản đồ **bước nào phụ thuộc vào kết quả nào**.
- **ETL/DAG orchestration:** Pipeline xử lý dữ liệu và workflow thường dùng DAG phụ thuộc. Không phải mọi hệ điều phối DAG đều là môi trường thực thi dataflow ở mức từng phần tử.

## 5. Ba cách tổ chức luồng dữ liệu phổ biến

### 5.1. Chuỗi biến đổi (pipeline)

Dữ liệu đi tuần tự qua các bước, mỗi bước biến đổi đầu ra của bước trước:

~~~text
Nhận bản ghi → Chuẩn hóa → Kiểm tra hợp lệ → Ánh xạ → Ghi dữ liệu
~~~

Pipeline dễ thiết kế và theo dõi; các giai đoạn vẫn có thể chạy đồng thời trên **những bản ghi khác nhau** nếu kiến trúc cho phép.

### 5.2. Phân nhánh rồi hợp nhất (fan-out/fan-in)

Một đầu vào dẫn tới nhiều phép tính độc lập, sau đó kết quả được kết hợp:

~~~text
                     ┌→ Dự đoán rủi ro ──┐
Giao dịch → Chuẩn hóa ┤                   ├→ Quyết định
                     └→ Kiểm tra hạn mức ┘
~~~

Mẫu này hữu ích khi tổng thời gian có thể gần với nhánh chậm nhất cộng chi phí hợp nhất, thay vì tổng thời gian tất cả các nhánh. Tuy nhiên, điều đó còn tùy vào số luồng, giới hạn I/O, tranh chấp tài nguyên và overhead phối hợp.

### 5.3. Dòng dữ liệu liên tục (streaming dataflow)

Khác với đồ thị xử lý một đầu vào rồi kết thúc, các nút streaming có thể xử lý **nhiều phần tử liên tiếp**:

~~~text
Sự kiện liên tục → Lọc → Phân nhóm → Tổng hợp theo cửa sổ → Cảnh báo
~~~

Ở đây cần quan tâm thêm tốc độ đến của dữ liệu, bộ đệm, thứ tự sự kiện, xử lý đến muộn, cửa sổ thời gian và cách truyền nhu cầu tiêu thụ ngược về phía nguồn (**backpressure**).

Một đồ thị streaming có thể cần **trạng thái** (ví dụ tổng số yêu cầu trong 1 phút); nó không đơn giản là nhiều phép gọi hàm thuần độc lập.

## 6. Ví dụ Java: dựng đồ thị phụ thuộc với CompletableFuture

`CompletableFuture` trong Java cho phép diễn đạt kết quả sẽ xuất hiện trong tương lai và gắn các thao tác cần chạy khi kết quả đó hoàn thành. Đây là cách triển khai **một đồ thị phụ thuộc bất đồng bộ quy mô nhỏ**, rất phù hợp để làm quen với tư duy dataflow.

Ví dụ dưới dùng Java 17+ và một thread pool có giới hạn; các giá trị chỉ nhằm minh họa, chưa có quy tắc làm tròn tiền tệ của ứng dụng thực tế:

~~~java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

public class DataflowDemo {
    record Order(String id, int subtotal, String destination) {}
    record Quote(int discountedPrice, int shippingFee, int total) {}

    public static void main(String[] args) {
        ExecutorService pool = Executors.newFixedThreadPool(4);

        try {
            Order order = new Order("A-100", 500_000, "HCM");

            // Nút nguồn: chỉ phát đơn hàng sau khi xác thực thành công.
            CompletableFuture<Order> validated =
                CompletableFuture.supplyAsync(
                    () -> validate(order), pool);

            // Hai nút cùng phụ thuộc validated, không phụ thuộc lẫn nhau.
            CompletableFuture<Integer> discounted =
                validated.thenApplyAsync(
                    DataflowDemo::calculateDiscountedPrice, pool);

            CompletableFuture<Integer> shipping =
                validated.thenApplyAsync(
                    DataflowDemo::calculateShippingFee, pool);

            // Nút hợp nhất chỉ tạo Quote khi cả hai nhánh hoàn thành.
            CompletableFuture<Quote> quote =
                discounted.thenCombine(shipping, (price, fee) ->
                    new Quote(price, fee, price + fee));

            // Chờ một lần ở ranh giới chương trình để lấy kết quả.
            System.out.println(quote.join());
            // Quote[discountedPrice=450000, shippingFee=20000, total=470000]
        } finally {
            pool.shutdown();
        }
    }

    static Order validate(Order order) {
        if (order.subtotal() < 0) {
            throw new IllegalArgumentException("Subtotal must be non-negative");
        }
        return order;
    }

    static int calculateDiscountedPrice(Order order) {
        return order.subtotal() - order.subtotal() / 10;
    }

    static int calculateShippingFee(Order order) {
        return "HCM".equals(order.destination()) ? 20_000 : 40_000;
    }
}
~~~

Đọc ví dụ như một đồ thị:

1. `supplyAsync` tạo nút xác thực. Các bước tiếp theo chỉ có thể nhận kết quả khi bước này thành công.
2. Hai lời gọi `thenApplyAsync` tạo **hai nhánh phụ thuộc vào cùng một kết quả** và gửi công việc sang executor được chỉ định.
3. `thenCombine` diễn tả **điểm hợp nhất**: khi cả hai tương lai thành công, hàm kết hợp nhận hai giá trị và tạo `Quote`.
4. `join` chặn luồng gọi tại cuối ví dụ để đọc kết quả; bản thân đồ thị trước đó không buộc các bước phải chờ tuần tự.

Nếu việc xác thực hoặc một trong hai nhánh thất bại, `quote` thông thường cũng hoàn thành với lỗi; `join()` có thể ném `CompletionException`. Trong ứng dụng thật, cần chính sách lỗi rõ ràng như trả thông báo, giới hạn thời gian, dùng dữ liệu dự phòng hoặc hủy các tác vụ không còn hữu ích.

**Lưu ý:** `CompletableFuture` không tự cung cấp cơ chế **backpressure cho một dòng nhiều phần tử**, cũng không tự bảo đảm hai nhánh chạy đúng cùng lúc. Nếu một nhánh thực hiện I/O chặn lâu, executor hữu hạn có thể bị chiếm hết luồng; cần chọn mô hình thực thi và giới hạn tài nguyên phù hợp.

## 7. Từ một kết quả sang Reactive Streams

Dataflow không chỉ là nối các phép tính trả về một giá trị. Với luồng sự kiện kéo dài, mỗi nút có thể nhận và phát nhiều phần tử theo thời gian. Ví dụ:

~~~text
Nguồn đơn hàng → Lọc đơn hợp lệ → Tính số tiền → Gộp theo phút → Dashboard
~~~

Một thách thức mới xuất hiện: **nguồn phát 10.000 sự kiện/giây nhưng bước ghi chỉ xử lý được 500 sự kiện/giây**. Nếu nguồn cứ đẩy không giới hạn, bộ đệm có thể tăng mãi và làm cạn bộ nhớ.

**Backpressure** là cơ chế để phía tiêu thụ báo hiệu khả năng hoặc nhu cầu nhận dữ liệu, nhờ đó nguồn hoặc các bước trung gian điều chỉnh lượng dữ liệu đang được truyền. Trong đặc tả **Reactive Streams**, phía nhận thể hiện nhu cầu bằng `Subscription.request(n)`; yêu cầu này cấp quyền nhận tối đa `n` phần tử tiếp theo theo cơ chế demand. Nó **không đồng nghĩa** với giới hạn chính xác `n` phần tử/giây.

Các vai trò chính:

| Vai trò | Trách nhiệm |
| --- | --- |
| `Publisher<T>` | Phát dữ liệu tới subscriber theo giao thức |
| `Subscriber<T>` | Nhận các tín hiệu đăng ký, dữ liệu, lỗi và hoàn tất |
| `Subscription` | Quản lý nhu cầu `request(n)` và hủy `cancel()` |
| `Processor<T, R>` | Vừa là subscriber đầu vào, vừa là publisher đầu ra |

Ví dụ giả mã thể hiện phía tiêu thụ chủ động yêu cầu từng phần tử:

~~~text
onSubscribe(subscription):
    save(subscription)
    subscription.request(1)

onNext(item):
    process(item)
    subscription.request(1)   // xin thêm sau khi xử lý xong

onError(error):
    record(error)

onComplete():
    finish()
~~~

Trong Java, `java.util.concurrent.Flow` cung cấp các interface tương ứng. Các thư viện như Project Reactor triển khai các toán tử pipeline và quản lý demand thuận tiện hơn; khả năng backpressure thực tế vẫn phụ thuộc nguồn, toán tử, bộ đệm và cách kết nối với hệ thống ngoài.

Khi nhận dữ liệu không thể làm chậm nguồn (ví dụ thiết bị phát hoặc thông điệp đẩy từ bên ngoài), hệ thống còn phải quyết định **buffer bao nhiêu, giới hạn tải, loại bỏ, lấy mẫu, ghi ra hàng đợi, hoặc báo lỗi**. Backpressure không tự giải quyết được mọi tình huống quá tải.

## 8. Lập lịch, song song và phân tán

Đồ thị cung cấp thông tin để scheduler xác định những nút sẵn sàng chạy. Có ba mức thường gặp:

- **Một tiến trình:** Các bước có thể dùng chung một hoặc nhiều thread, executor hay event loop.
- **Nhiều worker trong cùng hệ thống:** Có thể chia nút hoặc chia dữ liệu thành các tác vụ độc lập và gom kết quả.
- **Nhiều máy:** Hệ thống cần truyền dữ liệu qua mạng, phân vùng công việc, quản lý trạng thái và khôi phục khi worker gặp lỗi.

Ví dụ, 100.000 bản ghi có thể được xử lý bởi nhiều bản sao của nút chuẩn hóa, sau đó các kết quả được gom theo khóa khách hàng. Nhưng nút tính tổng theo khóa phải bảo toàn đúng quy tắc đồng bộ/nhất quán. Việc tăng số worker không luôn cải thiện tốc độ: overhead truyền dữ liệu, phân phối tải, nghẽn tại điểm hợp nhất và giới hạn I/O có thể trở thành nút thắt.

Với **DAG hữu hạn**, một nút thường đợi các phụ thuộc hoàn tất rồi thực thi. Với **streaming**, nhiều nút hoạt động liên tục và phối hợp dựa trên từng phần tử, từng lô hoặc cửa sổ dữ liệu. Không nên đánh đồng hai chế độ lập lịch này.

### Có thể có vòng lặp trong dataflow không?

Có. Không phải mọi đồ thị dataflow đều là DAG. Các hệ thống có vòng phản hồi (feedback) dùng cho tính toán lặp, xử lý tín hiệu hoặc cập nhật trạng thái. Tuy nhiên, chu trình phụ thuộc mà **không có giá trị khởi tạo, độ trễ hoặc quy tắc tiến triển** có thể khiến tất cả nút cùng chờ nhau và hệ thống không tiến lên được.

~~~text
Trạng thái trước đó --+
                     |
                     v
Đầu vào mới ------> Cập nhật trạng thái ----> Kết quả hiện tại
                     |
                     +----> Trạng thái cho lần sau
~~~

Trong mô hình này, trạng thái ban đầu và ranh giới giữa hai lần cập nhật phải được xác định rõ.

## 9. Lợi ích khi áp dụng đúng chỗ

**Thể hiện phụ thuộc rõ ràng.** Sơ đồ giúp nhìn thấy dữ liệu nào sinh ra dữ liệu nào, bước nào đang chờ và chỗ nào hợp nhất kết quả.

**Tận dụng công việc độc lập.** Những nút không phụ thuộc trực tiếp có cơ hội được lập lịch đồng thời, giảm thời gian hoàn thành khi đủ tài nguyên.

**Dễ ghép và thay thế từng bước.** Nếu đầu vào/đầu ra của nút rõ ràng, có thể thay thuật toán tính phí hoặc thêm bước kiểm tra mới mà vẫn hiểu tác động lên phần còn lại của đồ thị.

**Hợp với pipeline và hệ thống dữ liệu.** ETL, xử lý sự kiện, phân tích tín hiệu, luồng AI/ML và workflow có quan hệ phụ thuộc tự nhiên.

**Hỗ trợ giám sát theo từng chặng.** Có thể đo thời gian xử lý, thời gian chờ đầu vào, số phần tử tồn đọng, lỗi và tỉ lệ xử lý tại từng nút.

Các lợi ích này cần được đánh đổi với chi phí xây dựng scheduler, phối hợp nhiều bước, truy vết lỗi và vận hành.

## 10. Thách thức và sai lầm thường gặp

| Tình huống | Rủi ro | Cách tiếp cận |
| --- | --- | --- |
| Mở quá nhiều tác vụ cùng lúc | Cạn thread, connection hoặc bộ nhớ | Giới hạn concurrency, queue và nguồn tài nguyên |
| Không kiểm soát chênh lệch tốc độ trong stream | Tồn đọng dữ liệu, độ trễ tăng, quá tải | Backpressure, buffer hữu hạn, chính sách quá tải |
| Thiếu cạnh phụ thuộc thật sự | Đọc dữ liệu chưa sẵn sàng hoặc kết quả sai | Vẽ và kiểm tra quan hệ phụ thuộc trước khi triển khai |
| Nút có side effect chạy lặp khi retry | Gửi email/ghi tiền hai lần | Idempotency key, deduplication, giao dịch phù hợp |
| Một nhánh lỗi hoặc không bao giờ hoàn thành | Điểm hợp nhất chờ mãi hoặc thất bại | Timeout, propagation, fallback, cancellation |
| Dùng trạng thái chia sẻ giữa các nút | Race condition, kết quả phụ thuộc thứ tự chạy | Ưu tiên dữ liệu bất biến; đồng bộ khi thực sự cần |
| Vòng phản hồi thiếu giá trị khởi tạo | Deadlock hoặc không có tiến triển | Xác định trạng thái ban đầu và ranh giới iteration |
| Ghép quá nhiều nút nhỏ | Phức tạp, overhead và khó debug | Chọn mức độ phân chia phù hợp với chi phí mỗi bước |

Một điểm cần nhớ: **dataflow không tự khiến hệ thống an toàn trước lỗi hoặc nhất quán**. Nếu đồ thị phân tán xử lý thông điệp ít nhất một lần, một nút có thể chạy lại; muốn tránh tác dụng phụ lặp phải có thiết kế bổ sung. Tương tự, khi nhiều nhánh cùng thay đổi tài nguyên chung, thứ tự thực tế có thể khác nhau giữa các lần chạy.

## 11. Khi nào nên dùng?

Dataflow đặc biệt phù hợp khi bài toán có **nhiều phép biến đổi dữ liệu**, **nhánh phụ thuộc rõ ràng** hoặc **dòng dữ liệu liên tục**:

- **Phân tích dữ liệu:** Đọc → làm sạch → biến đổi → tổng hợp → xuất báo cáo.
- **Xử lý đơn hàng:** Xác thực → tính giá và giao hàng song song → tổng hợp báo giá.
- **Hệ thống quan sát:** Nhận metric/log → lọc → tính toán theo cửa sổ → phát cảnh báo.
- **Xử lý đa phương tiện:** Giải mã → trích đặc trưng → xử lý → mã hóa kết quả.
- **Hệ thống phân tán:** Phân chia các tác vụ độc lập cho worker và ghép kết quả.

Với một hàm ngắn có vài bước tuần tự và không có nhu cầu mở rộng, cách viết trực tiếp thường dễ đọc hơn. Hãy dùng đồ thị khi **giá trị của việc biểu diễn phụ thuộc và phối hợp thực thi** đủ lớn so với độ phức tạp tăng thêm.

## 12. Bài thực hành tư duy: biến yêu cầu thành đồ thị

**Đề bài:** Một dịch vụ nhận hồ sơ đăng ký, xác thực định dạng, sau đó **đồng thời** kiểm tra tài khoản đã tồn tại và kiểm tra điều kiện tuổi. Chỉ khi cả hai kiểm tra đều thành công thì tạo tài khoản và gửi kết quả.

Hãy xác định nút, cạnh, điều kiện hợp nhất và phần nào có thể chạy song song.

<details>
<summary>Gợi ý lời giải</summary>

~~~mermaid
flowchart TD
    A["Nhận hồ sơ"] --> B["Xác thực định dạng"]
    B --> C["Kiểm tra trùng tài khoản"]
    B --> D["Kiểm tra điều kiện tuổi"]
    C --> E["Tổng hợp kết quả kiểm tra"]
    D --> E
    E --> F{"Cả hai đều đạt?"}
    F -->|Có| G["Tạo tài khoản"]
    F -->|Không| H["Trả lý do từ chối"]
    G --> I["Trả kết quả tạo tài khoản"]
~~~

Hai nút kiểm tra có thể chạy đồng thời sau khi định dạng hợp lệ. Điểm hợp nhất cần **cả hai kết quả**, nhưng bản thân quyết định tạo tài khoản còn phải xét kết quả đạt/không đạt; “đã hoàn tất” khác với “thành công về nghiệp vụ”. Nếu việc tạo tài khoản ghi cơ sở dữ liệu, cần bảo đảm ràng buộc duy nhất ở tầng lưu trữ để xử lý cả yêu cầu trùng lặp chạy đồng thời.

</details>

### Tự kiểm tra nhanh

1. **Hai nút có cùng đầu vào có luôn chạy song song không?** Không. Chúng có thể độc lập về dữ liệu, nhưng còn phụ thuộc tài nguyên và cách lập lịch.
2. **Một nút hợp nhất được chạy khi nào?** Khi đủ đầu vào theo hợp đồng của nó; với ví dụ báo giá là khi hai phép tính đều hoàn thành thành công.
3. **Vì sao pipeline streaming cần backpressure?** Để hạn chế dữ liệu tồn đọng khi tốc độ phát vượt quá khả năng tiêu thụ, cùng các biện pháp giới hạn tải khác.
4. **Mọi đồ thị dataflow đều là DAG?** Không. Dataflow có thể chứa vòng phản hồi, nhưng cần cơ chế trạng thái/khởi tạo/tiến triển rõ ràng.

## 13. Thuật ngữ cần nhớ

| Thuật ngữ | Nhớ nhanh |
| --- | --- |
| **Dataflow** | Luồng giá trị đi qua các phép biến đổi theo quan hệ phụ thuộc |
| **Node / operator** | Một phép tính hoặc bước xử lý |
| **Edge** | Kết nối truyền dữ liệu hoặc thể hiện phụ thuộc |
| **DAG** | Đồ thị có hướng không chu trình; phổ biến cho tác vụ hữu hạn |
| **Fan-out / fan-in** | Phân nhánh công việc / hợp nhất kết quả |
| **Scheduler** | Thành phần chọn lúc và nơi chạy các nút đã sẵn sàng |
| **Backpressure** | Cơ chế phối hợp nhu cầu tiêu thụ để tránh nguồn phát quá nhanh |
| **Stateful operator** | Nút duy trì trạng thái qua nhiều đầu vào |

## 14. Kết luận

Lập trình theo luồng dữ liệu tổ chức chương trình quanh câu hỏi **“bước này cần những dữ liệu nào để có thể chạy?”**. Đồ thị nút và cạnh giúp thể hiện rõ phép biến đổi, sự phụ thuộc, nhánh độc lập và điểm hợp nhất. Trên nền tảng đó, ta có thể xây dựng pipeline xử lý một lần bằng `CompletableFuture` hoặc dòng dữ liệu liên tục bằng các API theo hướng Reactive Streams.

Khi chuyển sang hệ thống thực tế, cần giải quyết thêm bài toán lập lịch, giới hạn tài nguyên, backpressure, xử lý lỗi, trạng thái và tính nhất quán. **Hiểu đúng đồ thị phụ thuộc là bước đầu** để thiết kế những hệ thống dataflow có thể vận hành và mở rộng.
