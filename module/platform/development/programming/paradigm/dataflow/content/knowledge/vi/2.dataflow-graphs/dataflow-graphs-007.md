# Nhánh tách, nhánh hợp và nút có nhiều đầu vào trong đồ thị dataflow

> **Trọng tâm:** Trong đồ thị dataflow, **nhánh tách (fan-out)** đưa kết quả của một nút tới nhiều nhánh xử lý, còn **nhánh hợp (fan-in)** đưa kết quả từ nhiều nhánh về một nơi. Khi một nút có **nhiều đầu vào**, điều quan trọng nhất là xác định **nó cần đầu vào nào, ghép chúng theo quy tắc nào và khi nào được phép chạy**.

Bài học nằm trong phần **Đồ thị dữ liệu** của mô hình lập trình dataflow. Nó xây dựng nền tảng để thiết kế pipeline, ghép luồng, lập lịch tác vụ, backpressure và xử lý phân tán, đồng thời liên hệ với cách hiện thực bằng `CompletableFuture` và Reactive Streams.

## 1. Vấn đề thực tế: một yêu cầu, nhiều phép xử lý

Giả sử dịch vụ thương mại điện tử cần tính báo giá và quyết định có chấp nhận đơn hàng hay không. Sau bước xác thực đơn, hệ thống phải:

1. Tính tiền hàng sau chiết khấu.
2. Tính phí giao hàng.
3. Kiểm tra điều kiện chấp nhận đơn.
4. Chỉ tạo kết quả cuối khi có **đủ ba** kết quả.

Ba bước ở giữa đều sử dụng đơn hàng đã xác thực và có thể thực hiện độc lập. Bước cuối phải đợi đầu ra của cả ba.

~~~mermaid
flowchart TD
    A["Đơn hàng"] --> B["Xác thực"]
    B --> C["Tính chiết khấu"]
    B --> D["Tính phí giao hàng"]
    B --> E["Kiểm tra điều kiện"]
    C --> F["Kết hợp kết quả"]
    D --> F
    E --> F
    F --> G["Báo giá / từ chối"]
~~~

Đồ thị trên có hai chỗ cần đọc kỹ:

- Nút **Xác thực** có **một đầu ra dùng cho ba nút**. Đó là **fan-out**.
- Nút **Kết hợp kết quả** cần **ba đầu vào**. Đó là **fan-in** với một nút nhiều đầu vào.

Các nhánh C, D, E có **cơ hội** chạy đồng thời, nhưng đồ thị không tự bảo đảm chúng thực sự chạy song song: còn phụ thuộc executor, scheduler, I/O và tài nguyên.

### Mục tiêu học tập

Sau bài học, bạn có thể:

- Vẽ được đồ thị có fan-out, fan-in và các cổng đầu vào rõ ràng.
- Phân biệt **broadcast**, **partition**, **merge**, **zip**, **combine latest** và **join theo khóa**.
- Xác định điều kiện kích hoạt của nút nhiều đầu vào, kể cả khi dữ liệu đến không cùng lúc.
- Hiện thực một nhánh tách và nút hợp bằng Java `CompletableFuture`.
- Nhận diện lỗi ghép sai bản ghi, thiếu đầu vào, tăng bộ đệm, xử lý lỗi và sai thứ tự khi chạy phân tán.

## 2. Các khái niệm cần phân biệt

| Khái niệm | Câu hỏi nó trả lời | Ví dụ |
| --- | --- | --- |
| **Fan-out (nhánh tách)** | Một đầu ra được cấp cho các nhánh nào? | Đơn hàng hợp lệ đi tới ba phép tính |
| **Fan-in (nhánh hợp)** | Dữ liệu từ những nhánh nào đi vào một nút? | Tiền hàng, phí giao hàng, kết quả kiểm tra đi vào nút tổng hợp |
| **Nút nhiều đầu vào** | Cần những đầu vào nào để có kết quả hợp lệ? | Chỉ báo giá khi có cả số tiền và phí |
| **Merge** | Gộp các dòng phần tử vào một dòng như thế nào? | Sự kiện từ hai nguồn được phát chung tới một bộ xử lý |
| **Join / tương quan (correlation)** | Phần tử ở hai dòng nào thuộc cùng một đối tượng? | Ghép thanh toán và giao hàng cùng `orderId` |
| **Barrier / all-of** | Khi nào toàn bộ các nhánh cần thiết đã xong? | Chạy bước cuối khi ba tác vụ đều hoàn thành |

Trong đồ thị có hướng, **cạnh** biểu diễn đường đi của dữ liệu hoặc sự phụ thuộc; **nút** biểu diễn phép xử lý. Hai nút cùng nhận đầu vào từ một nguồn **không có nghĩa** chúng phụ thuộc lẫn nhau.

Cần phân biệt **hình dạng đồ thị** với **quy tắc xử lý**. Chỉ nhìn hai mũi tên cùng đi vào một nút chưa đủ để biết đó là phép cộng, phép ghép cặp theo thứ tự, chọn kết quả mới nhất hay tương quan theo khóa. Quy tắc phải được mô tả rõ.

## 3. Nhánh tách (fan-out): một kết quả, nhiều nơi sử dụng

### 3.1. Broadcast: mỗi nhánh nhận cùng một phần tử

Với **broadcast**, một phần tử đầu vào được đưa tới tất cả nhánh cần nó:

~~~mermaid
flowchart LR
    A["Dữ liệu X"] --> B["Broadcast"]
    B --> C["Nhánh 1 nhận X"]
    B --> D["Nhánh 2 nhận X"]
    B --> E["Nhánh 3 nhận X"]
~~~

Nếu nguồn phát ba phần tử `X1, X2, X3`, trong mô hình broadcast lý tưởng:

| Phần tử nguồn | Nhánh 1 | Nhánh 2 | Nhánh 3 |
| --- | --- | --- | --- |
| `X1` | `X1` | `X1` | `X1` |
| `X2` | `X2` | `X2` | `X2` |
| `X3` | `X3` | `X3` | `X3` |

**Ứng dụng:** một sự kiện giao dịch đồng thời được gửi tới bộ phát hiện gian lận, tính thống kê và ghi nhật ký nghiệp vụ.

**Cẩn thận với dữ liệu có thể thay đổi:** hai nhánh cùng nhận **một tham chiếu đối tượng** không đồng nghĩa mỗi nhánh nhận một bản sao độc lập. Nếu một nhánh sửa đối tượng dùng chung, nhánh còn lại có thể đọc trạng thái ngoài ý muốn. Cách an toàn thường là truyền dữ liệu bất biến, tạo bản sao khi cần hoặc xác định rõ quyền sở hữu dữ liệu.

### 3.2. Partition: mỗi phần tử chỉ đi đến một nhánh được chọn

**Partition** (phân tuyến/phân vùng) cũng tách luồng, nhưng **không phát mỗi phần tử cho mọi nhánh**. Thay vào đó, mỗi phần tử được phân tới nhánh phù hợp theo quy tắc.

~~~mermaid
flowchart LR
    A["Đơn hàng"] --> B{"Khu vực?"}
    B -->|"Bắc"| C["Worker Bắc"]
    B -->|"Trung"| D["Worker Trung"]
    B -->|"Nam"| E["Worker Nam"]
~~~

Ví dụ, `order.region == "Nam"` thì đơn hàng đi tới nhánh Nam. Trong mô hình partition độc quyền, mỗi đơn hàng chỉ được cấp tới một nhánh tại bước phân tuyến này.

Đối với xử lý phân tán, có thể dùng `hash(orderId) % N` để chọn worker. Khi cùng một khóa luôn đi về cùng partition trong một cấu hình nhất định, các bản ghi của khóa đó dễ được xử lý có thứ tự hơn; tuy nhiên **không nên mặc định** hệ thống tự bảo đảm thứ tự toàn cục hoặc giữ nguyên ánh xạ khi số partition thay đổi.

### 3.3. Broadcast khác partition ở chỗ nào?

| Thuộc tính | Broadcast | Partition |
| --- | --- | --- |
| Một phần tử đi tới | Nhiều hoặc tất cả nhánh nhận | Một nhánh được chọn theo quy tắc |
| Mục đích | Dùng chung một dữ liệu cho nhiều kiểu xử lý | Chia tải hoặc phân tuyến theo đặc tính dữ liệu |
| Ví dụ | Đồng thời kiểm tra rủi ro và tính phí | Gửi đơn hàng theo khu vực |
| Vấn đề cần kiểm soát | Chi phí sao chép/phát, nhánh chậm, dữ liệu dùng chung | Lệch tải, khóa nóng, thứ tự theo partition |

**Lưu ý:** Nối hai subscriber vào hai **luồng lạnh** (*cold stream*) có thể khiến nguồn được thực thi **hai lần**, tùy thư viện và cách khai báo. Vì vậy, muốn broadcast cùng **một lần đọc nguồn**, cần chọn đúng cơ chế chia sẻ/phát lại và hiểu vòng đời đăng ký; chỉ vẽ hai mũi tên chưa đủ để xác nhận nguồn được chia sẻ.

## 4. Nhánh hợp (fan-in): nhiều đường đến một nút

Fan-in là hình dạng **nhiều cạnh đầu vào tới một nút**. Có ít nhất hai nhóm ngữ nghĩa thường gặp:

1. **Hợp các kết quả của các tác vụ hữu hạn:** một nút chờ các kết quả cần thiết rồi tính một kết quả mới, ví dụ lấy cả tiền hàng và phí giao hàng để cộng.
2. **Hợp các luồng nhiều phần tử:** nút nhận dữ liệu liên tục từ nhiều nguồn theo một quy tắc cụ thể, ví dụ `merge`, `zip`, `combineLatest` hoặc `join` theo khóa.

Hai nhóm không nên bị đánh đồng. Một nút hợp kết quả của ba phép tính độc lập thường cần **đủ ba giá trị** một lần; một nút `merge` của hai stream thường có thể **phát ngay** mỗi phần tử nhận được.

### 4.1. Merge: trộn phần tử từ nhiều luồng

~~~mermaid
flowchart LR
    A["Nguồn A"] --> M["Merge"]
    B["Nguồn B"] --> M
    M --> O["Dòng sự kiện chung"]
~~~

Với luồng A có `A1, A2` và luồng B có `B1, B2`, một đầu ra **có thể** là:

~~~text
A1 → B1 → B2 → A2
~~~

Merge giữ phần tử của cả hai luồng nhưng **không ghép A1 với B1 thành một cặp**. Khi hai nguồn chạy đồng thời, thứ tự xen kẽ thường phụ thuộc thời điểm sự kiện đến và cách thực thi. Một số thư viện có quy tắc bảo toàn thứ tự **trong từng nguồn**, nhưng không được tự suy ra điều này cho mọi implementation hay tình huống song song.

**Dùng khi:** nhiều nguồn phát cùng loại sự kiện và một bộ xử lý phía sau có thể tiếp nhận từng sự kiện độc lập.

### 4.2. Zip: ghép theo vị trí phần tử

**Zip** chờ phần tử thứ `i` từ **mỗi** nguồn để tạo cặp thứ `i`:

~~~text
A:    A1 ---- A2 ---- A3
B:       B1 ---- B2
Zip: (A1,B1) (A2,B2)
~~~

Nếu một nguồn chỉ có hai phần tử thì zip hai nguồn thông thường chỉ tạo được **hai cặp**. Tùy thư viện, các phần tử dư của nguồn còn lại không có cặp tương ứng và có thể bị bỏ lại hoặc hủy khi nguồn ngắn hơn kết thúc.

**Dùng khi:** các phần tử của hai luồng đã có **cùng quy tắc đồng bộ theo vị trí**. Zip **không phù hợp** nếu dữ liệu có thể bị thiếu hoặc đến khác thứ tự giữa các nguồn mà bạn đang kỳ vọng ghép theo `orderId`.

### 4.3. Combine latest: ghép các giá trị mới nhất

**Combine latest** phát kết quả khi **mỗi nguồn đã cung cấp ít nhất một phần tử**, sau đó thường tạo kết quả mới mỗi khi một nguồn cập nhật, sử dụng giá trị mới nhất của các nguồn còn lại.

Giả sử các sự kiện xảy ra theo thứ tự:

| Thời điểm | Nguồn A | Nguồn B | Giá trị kết hợp được phát |
| --- | --- | --- | --- |
| `t1` | `A1` | Chưa có | Chưa phát |
| `t2` | `A2` | Chưa có | Chưa phát |
| `t3` | — | `B1` | `(A2, B1)` |
| `t4` | — | `B2` | `(A2, B2)` |
| `t5` | `A3` | — | `(A3, B2)` |

Không có cặp `(A1, B1)` vì khi B1 xuất hiện, giá trị mới nhất của A đã là A2.

**Dùng khi:** biểu diễn trạng thái hiện tại, như giá trị slider kết hợp cấu hình hiển thị hoặc dữ liệu cảm biến mới nhất. Nếu yêu cầu tính toán phải ghép **đúng từng bản ghi theo mã**, cần chọn join theo khóa hoặc một cơ chế tương quan khác.

### 4.4. Join theo khóa: ghép đúng bản ghi thuộc cùng đối tượng

Giả sử hệ thống nhận hai dòng:

~~~text
Thanh toán: (orderId=17, PAID)   (orderId=18, PAID)
Giao hàng:  (orderId=18, READY)  (orderId=17, READY)
~~~

Zip theo vị trí sẽ tạo cặp **sai đơn hàng**. Join đúng phải dùng điều kiện:

~~~text
payment.orderId == shipment.orderId
~~~

Kết quả cần là:

~~~text
(orderId=17, PAID, READY)
(orderId=18, PAID, READY)
~~~

Trong stream liên tục, join thường phải giữ **trạng thái đang chờ** để đối chiếu khi phần tử tương ứng xuất hiện. Nếu sự kiện có thể trễ hoặc không xuất hiện, cần giới hạn thời gian chờ (window/TTL), xác định cách xử lý sự kiện muộn, bản ghi trùng và thời điểm giải phóng bộ nhớ.

### 4.5. All-of / barrier: chờ đủ nhánh rồi mới đi tiếp

~~~mermaid
flowchart LR
    A["Tác vụ A"] --> J["Barrier: A và B và C"]
    B["Tác vụ B"] --> J
    C["Tác vụ C"] --> J
    J --> O["Bước tiếp theo"]
~~~

**Barrier** thường xuất hiện trong đồ thị công việc hữu hạn. Nút phía sau chỉ được kích hoạt khi tất cả các phụ thuộc bắt buộc đã đạt trạng thái sẵn sàng theo hợp đồng.

Ví dụ Java `CompletableFuture.allOf(a, b, c)` tạo một future hoàn tất khi toàn bộ futures nguồn đã hoàn tất; nếu có future thất bại, future kết hợp có thể hoàn tất với lỗi. Nó **không** tự lấy các kết quả có kiểu tương ứng; các giá trị cần được lấy riêng sau khi barrier thành công.

### 4.6. Race / first result không giống join đủ đầu vào

Có tình huống chỉ cần kết quả đầu tiên trong hai nguồn dự phòng:

~~~text
API vùng A ─┐
            ├→ Chọn kết quả hoàn tất đầu tiên
API vùng B ─┘
~~~

Đây là chính sách **first-completed**, khác với barrier chờ đủ mọi nhánh. Trong Java, `CompletableFuture.anyOf(a, b)` hoàn tất theo future **hoàn tất đầu tiên**, có thể là thành công **hoặc lỗi**; nó không mặc nhiên chọn “kết quả thành công đầu tiên”, cũng không tự hủy future còn lại. Cần thiết kế chính sách ưu tiên, xử lý lỗi và hủy tác vụ riêng nếu muốn điều đó.

## 5. Nút nhiều đầu vào được kích hoạt khi nào?

Một nút có nhiều cổng đầu vào, ví dụ `price`, `shippingFee` và `approved`:

~~~mermaid
flowchart LR
    P["price: 450000"] --> N["Tổng hợp báo giá"]
    S["shippingFee: 20000"] --> N
    A["approved: true"] --> N
    N --> Q["Quote(total=470000)"]
~~~

Với nút tạo báo giá, hợp đồng có thể là:

~~~text
Inputs:
  price: Integer
  shippingFee: Integer
  approved: Boolean

Ready when:
  price, shippingFee và approved đều đã có,
  đồng thời thuộc cùng một đơn hàng

Output:
  approved = true  → Quote(price + shippingFee)
  approved = false → Rejected(reason)
~~~

Những câu hỏi phải trả lời **trước khi viết code**:

1. **Cổng nào bắt buộc?** Có cần đầy đủ cả ba cổng hay một cổng chỉ có dữ liệu tùy chọn?
2. **Thế nào là cùng một bộ đầu vào?** Ghép theo vị trí, cùng `orderId`, cùng thời điểm hay lấy giá trị mới nhất?
3. **Khi nào được kích hoạt?** Khi có đủ một bộ, khi bất kỳ giá trị nào cập nhật, hay khi một lô/window kết thúc?
4. **Sau khi kích hoạt thì sao?** Tiêu thụ một lần, giữ giá trị mới nhất, hay cho phép tái sử dụng và tính lại?
5. **Nếu thiếu hoặc lỗi thì sao?** Chờ tiếp, timeout, bỏ bản ghi, trả kết quả một phần hay thất bại toàn bộ?
6. **Nếu đầu vào đến nhanh?** Có buffer hữu hạn, cơ chế demand, chính sách loại bỏ hay giới hạn concurrency nào?

Với một tác vụ hữu hạn, “đủ đầu vào” thường là **các future đã hoàn thành thành công**. Với một stream, đó có thể là **đủ một cặp theo khóa**, **đủ phần tử theo vị trí** hoặc **đủ giá trị khởi tạo từ mỗi nguồn**. Nhiều nhánh đến cùng một nút không tự xác định được quy tắc này.

## 6. Ví dụ Java 17: fan-out và fan-in bằng CompletableFuture

Mục tiêu: sau xác thực, chạy ba phép tính độc lập; nút kết hợp chỉ tạo báo giá nếu đã có hai giá trị tiền và kết quả kiểm tra chấp nhận đơn. Ví dụ dùng `int` cho số tiền mẫu; trong hệ thống tiền tệ thật cần chọn biểu diễn tiền và quy tắc làm tròn phù hợp.

~~~java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

public class FanOutFanInDemo {
    record Order(String id, int subtotal, String region) {}
    record Charges(int discountedPrice, int shippingFee) {}
    record Quote(String orderId, int discountedPrice,
                 int shippingFee, int total) {}

    public static void main(String[] args) {
        ExecutorService executor = Executors.newFixedThreadPool(3);

        try {
            Order input = new Order("ORD-17", 500_000, "HCM");

            // Nguồn chung: chỉ phát Order sau khi xác thực.
            CompletableFuture<Order> validated =
                CompletableFuture.supplyAsync(
                    () -> validate(input), executor);

            // Fan-out: cả ba nút độc lập nhận kết quả của validated.
            CompletableFuture<Integer> discounted =
                validated.thenApplyAsync(
                    FanOutFanInDemo::discount, executor);

            CompletableFuture<Integer> shipping =
                validated.thenApplyAsync(
                    FanOutFanInDemo::shippingFee, executor);

            CompletableFuture<Boolean> approved =
                validated.thenApplyAsync(
                    FanOutFanInDemo::checkEligibility, executor);

            // Fan-in lần 1: chờ hai đầu vào kiểu Integer.
            CompletableFuture<Charges> charges =
                discounted.thenCombine(
                    shipping, Charges::new);

            // Fan-in lần 2: chờ Charges và Boolean.
            CompletableFuture<Quote> result =
                charges.thenCombine(approved, (cost, isApproved) -> {
                    if (!isApproved) {
                        throw new IllegalStateException("Order rejected");
                    }
                    return new Quote(
                        input.id(),
                        cost.discountedPrice(),
                        cost.shippingFee(),
                        cost.discountedPrice() + cost.shippingFee()
                    );
                });

            System.out.println(result.join());
            // Quote[orderId=ORD-17, discountedPrice=450000,
            //       shippingFee=20000, total=470000]
        } finally {
            executor.shutdown();
        }
    }

    static Order validate(Order order) {
        if (order.subtotal() < 0 || order.id().isBlank()) {
            throw new IllegalArgumentException("Invalid order");
        }
        return order;
    }

    static int discount(Order order) {
        return order.subtotal() - order.subtotal() / 10;
    }

    static int shippingFee(Order order) {
        return "HCM".equals(order.region()) ? 20_000 : 40_000;
    }

    static boolean checkEligibility(Order order) {
        return order.subtotal() <= 5_000_000;
    }
}
~~~

Đọc đồ thị phụ thuộc của đoạn mã:

~~~mermaid
flowchart TD
    V["validated"] --> D["discounted"]
    V --> S["shipping"]
    V --> A["approved"]
    D --> C["charges"]
    S --> C
    C --> R["result"]
    A --> R
~~~

- `validated` có một kết quả kiểu `Order` được **fan-out** sang ba phép xử lý.
- `discounted` và `shipping` tạo thành nút hợp hai đầu vào bằng `thenCombine`, trả về `Charges`.
- `result` là nút hợp tiếp theo: chỉ có `Quote` khi đã có `Charges` và `approved == true`.
- `join()` chỉ chặn tại nơi lấy kết quả cuối; nó không biến các nhánh độc lập thành tính toán tuần tự.
- Trong ví dụ, mọi bước dùng chung **cùng một đơn hàng** vì đều phụ thuộc vào đúng một `validated`. Với stream nhiều đơn, phải giữ đúng khóa `orderId` khi ghép.

**Giới hạn cần nhớ:** `thenApplyAsync` đưa công việc vào executor; điều đó không bảo đảm ba hàm bắt đầu cùng lúc. `thenCombine` là phép hợp **một kết quả từ mỗi future**, không phải `merge` của hai luồng nhiều phần tử. Nếu một future thất bại, future phụ thuộc có thể hoàn tất với lỗi; `join()` có thể ném `CompletionException`. Cần xử lý lỗi, timeout và tác vụ còn chạy theo yêu cầu của ứng dụng.

### Nếu có bốn hoặc nhiều đầu vào?

Có thể tổ chức nhiều nút `thenCombine`, nhóm dữ liệu trong các `record`, hoặc dùng `CompletableFuture.allOf` để chờ toàn bộ các future rồi lấy giá trị từng nhánh. Nên chọn cấu trúc làm rõ **cổng đầu vào và loại dữ liệu**, tránh chuỗi lồng nhau quá khó đọc.

Ví dụ dạng ý tưởng:

~~~java
CompletableFuture<Void> ready =
    CompletableFuture.allOf(futureA, futureB, futureC);

CompletableFuture<Result> result = ready.thenApply(ignored ->
    combine(futureA.join(), futureB.join(), futureC.join()));
~~~

Ở đây `combine` đại diện cho hàm nghiệp vụ do ứng dụng định nghĩa, còn `futureA`, `futureB`, `futureC` là các future đã tạo trước đó. `allOf` đóng vai trò barrier; chỉ sau khi barrier thành công mới đọc ba kết quả.

## 7. Khi chuyển từ future sang Reactive Streams

`CompletableFuture` thường biểu diễn **một giá trị sẽ có trong tương lai**. Reactive Streams biểu diễn một nguồn phát **nhiều giá trị theo thời gian** kèm giao thức yêu cầu dữ liệu (*demand*).

Một vài phép hợp luồng thường xuất hiện trong thư viện reactive như Project Reactor:

~~~java
// Minh họa API Project Reactor (cần dependency reactor-core).
Flux<String> first = Flux.just("A1", "A2");
Flux<String> second = Flux.just("B1", "B2");

// Merge: phát từng phần tử của cả hai nguồn vào luồng chung.
Flux<String> merged = Flux.merge(first, second);

// Zip: ghép phần tử thứ i của first với thứ i của second.
Flux<String> paired = Flux.zip(
    first, second, (a, b) -> a + "/" + b);
~~~

Ví dụ giả định đã import `reactor.core.publisher.Flux`. `paired` tạo `A1/B1`, `A2/B2`; thứ tự xen kẽ từ `merged` phụ thuộc việc các nguồn phát và cách scheduler thực thi. Đoạn mã thể hiện **phép toán**; muốn thấy phát dữ liệu thực tế còn phải subscribe/tiêu thụ kết quả theo vòng đời của thư viện.

Đối với nhiều nguồn cần ghép trạng thái mới nhất, dùng toán tử tương ứng với **combine latest**; đối với sự kiện có `orderId`, cần **correlation/join theo khóa**, thường kèm window hoặc trạng thái lưu tạm. Không nên dùng `zip` chỉ vì có hai nguồn.

### Backpressure khi một nút nhận nhiều nguồn

Giả sử hai nguồn cùng cấp cho một nút merge:

~~~text
Nguồn A: 8.000 sự kiện/giây ─┐
                            ├→ Merge → Consumer: 2.000 sự kiện/giây
Nguồn B: 4.000 sự kiện/giây ─┘
~~~

Nếu tốc độ đầu vào duy trì 12.000 sự kiện/giây và phía sau xử lý 2.000 sự kiện/giây, lượng dữ liệu chờ có xu hướng tăng **10.000 sự kiện/giây** nếu không có cơ chế kiểm soát tải. Đây là phép tính minh họa giả định tốc độ ổn định và không loại bỏ phần tử.

Một thiết kế an toàn cần xét:

- **Demand:** downstream yêu cầu được bao nhiêu phần tử? Trong Reactive Streams, `Subscription.request(n)` biểu thị số lượng phần tử được phép nhận thêm; nó **không phải** giới hạn số phần tử/giây.
- **Buffer:** mỗi nhánh được giữ tối đa bao nhiêu phần tử đang chờ? Bộ đệm vô hạn có thể làm cạn bộ nhớ.
- **Nhánh chậm:** tại nút zip/join, một nguồn nhanh có thể tích lũy nhiều giá trị nếu nguồn còn lại chậm hoặc ngừng phát.
- **Fairness:** nếu nguồn A quá nhiều sự kiện, có cần ưu tiên/giới hạn để nguồn B không bị đói tài nguyên?
- **Nguồn không thể làm chậm:** khi upstream là nguồn push độc lập, phải có lựa chọn khác như giới hạn bộ đệm, lưu hàng đợi bền vững, bỏ bớt hoặc báo quá tải.

**Backpressure là một phần của hợp đồng vận hành**, không phải tính năng tự sinh chỉ vì có mũi tên nhiều đầu vào. Khả năng kiểm soát tải cụ thể phụ thuộc publisher, toán tử và cách tích hợp nguồn ngoài.

## 8. Những rủi ro khi ghép nhánh

### 8.1. Thiếu đầu vào và treo ở điểm hợp

Nếu đơn hàng có phí giao hàng nhưng phép tính chiết khấu không hoàn tất, nút tổng hợp bắt buộc có thể **chờ mãi**. Vì vậy, cần xác định thời hạn và kết quả thay thế: timeout, trả lỗi, dùng giá trị mặc định được nghiệp vụ cho phép hoặc hủy yêu cầu.

Một giá trị tùy chọn cần được mô hình hóa rõ, ví dụ `Optional<Discount>` hoặc trạng thái “không áp dụng chiết khấu”, thay vì để nút đợi một phần tử sẽ không bao giờ đến.

### 8.2. Ghép sai đối tượng

Hai luồng có tốc độ khác nhau không bảo đảm phần tử thứ `i` cùng thuộc một đơn hàng. Ghép theo vị trí khi dữ liệu mang khóa `orderId` có thể dẫn đến báo giá hoặc trạng thái **sai đối tượng**. Hãy định nghĩa rõ khóa và xử lý bản ghi thiếu, trùng, tới muộn.

### 8.3. Lỗi, hủy và tác dụng phụ

Một nhánh thất bại có thể khiến điểm hợp thất bại, nhưng các nhánh khác **không nhất thiết tự dừng**. Nếu các nhánh đã ghi cơ sở dữ liệu hoặc gửi thông báo, chỉ hủy future không thể hoàn tác side effect. Khi cần retry, hãy thiết kế tác vụ có tính **idempotent** hoặc cơ chế chống xử lý trùng.

### 8.4. Thứ tự hoàn thành không bằng thứ tự đầu vào

Fan-out có thể tạo các nhánh hoàn thành theo thứ tự khác nhau giữa các lần chạy. Nếu nghiệp vụ yêu cầu thứ tự, cần biểu diễn thêm ràng buộc, dùng partition theo khóa hoặc sắp xếp lại dựa trên sequence number. Đừng suy ra thứ tự hoàn thành chỉ từ vị trí các nút trên hình.

### 8.5. Lệch tải và nút nghẽn

Giả sử ba nhánh có thời gian 40 ms, 80 ms, 300 ms và chạy song song sau bước xác thực. Nút hợp bắt buộc phải đợi **nhánh 300 ms**; với chi phí điều phối nhỏ, thời gian chờ các nhánh gần **300 ms**, không phải 40 + 80 + 300 = 420 ms. Tuy nhiên, khi tài nguyên bị tranh chấp hoặc có queue, thời gian thực tế còn bao gồm chờ lịch chạy, network và chi phí kết hợp. Thời gian toàn đồ thị bị chi phối bởi **đường phụ thuộc dài nhất** (*critical path*), giới hạn tài nguyên và tình trạng nghẽn.

## 9. Quy trình thiết kế đồ thị nhiều nhánh

1. **Liệt kê dữ liệu đầu ra cuối cùng.** Ví dụ: `Quote(orderId, discountedPrice, shippingFee, total)`.
2. **Đi ngược về các phụ thuộc.** Cần dữ liệu nào để tạo `Quote`? Nhánh nào thực sự độc lập?
3. **Xác định kiểu nhánh tách.** Broadcast một giá trị cho nhiều phép tính hay partition bản ghi để chia tải?
4. **Chỉ rõ điều kiện hợp.** Chờ tất cả future, merge từng sự kiện, zip theo vị trí, latest state hay join theo khóa?
5. **Định nghĩa hợp đồng của từng cổng.** Kiểu dữ liệu, khóa, bắt buộc/tùy chọn, phạm vi thời gian và độ tin cậy.
6. **Thiết kế đường lỗi và quá tải.** Timeout, hủy, retry, giới hạn đồng thời, buffer, backpressure, xử lý đến muộn.
7. **Kiểm tra bằng các kịch bản lệch thứ tự.** Cho nhánh B hoàn tất trước A; thiếu C; sự kiện cùng khóa đến trùng; một nguồn ngừng phát.

Một bản vẽ tốt nên ghi được ít nhất **tên nút**, **dữ liệu trên cạnh**, **khóa tương quan** khi có và **quy tắc kích hoạt điểm hợp**. Nhờ vậy, người đọc hiểu được cả hình dạng và hành vi của đồ thị.

## 10. Bài thực hành: đồng bộ thanh toán và kho hàng

**Yêu cầu:** Hệ thống nhận hai dòng sự kiện độc lập:

- Thanh toán: `PaymentConfirmed(orderId, paidAt)`.
- Kho hàng: `StockReserved(orderId, reservedAt)`.

Chỉ khi **cả hai** sự kiện ứng với **cùng một** `orderId` đã xuất hiện, hệ thống mới phát `OrderReady(orderId)`. Một trong hai dòng có thể đến chậm; sự kiện đôi khi đến trùng.

Hãy trả lời:

1. Đây là fan-out, fan-in hay cả hai?
2. Có thể dùng zip theo vị trí để ghép không?
3. Cần giữ trạng thái gì cho mỗi `orderId`?
4. Phải làm gì với đơn chỉ có thanh toán mà không có giữ hàng?
5. Làm sao tránh phát `OrderReady` hai lần khi một sự kiện bị gửi lặp?

<details>
<summary>Gợi ý lời giải</summary>

Đây là **fan-in** giữa hai luồng với một nút **join theo `orderId`**. Không dùng zip theo vị trí vì hai luồng có thể có thứ tự khác nhau hoặc thiếu phần tử.

~~~mermaid
flowchart TD
    P["PaymentConfirmed(orderId)"] --> J["Join theo orderId"]
    S["StockReserved(orderId)"] --> J
    J --> G{"Đủ cả hai trạng thái?"}
    G -->|"Có, chưa phát"| R["OrderReady(orderId)"]
    G -->|"Chưa"| W["Lưu trạng thái, chờ tiếp"]
~~~

Đối với mỗi `orderId`, trạng thái có thể gồm `paymentConfirmed`, `stockReserved`, thời điểm cập nhật và cờ `readyEmitted`. Khi cả hai điều kiện đúng và chưa phát, hệ thống phát kết quả rồi đánh dấu đã phát (hoặc dùng cơ chế lưu trữ/idempotency bền vững phù hợp).

Cần đặt **TTL/timeout** cho trạng thái chờ; sự kiện tới sau thời hạn phải có chính sách rõ. Trong hệ thống phân tán có thể xử lý lại sau lỗi, cờ chỉ giữ trong bộ nhớ **không đủ** để bảo đảm không phát trùng sau khi khởi động lại. Có thể dùng khóa duy nhất, outbox hoặc deduplication bền vững tùy yêu cầu.

</details>

### Câu hỏi tự kiểm tra

1. **Fan-out và partition có giống nhau không?** Không. Broadcast phân phát cùng phần tử cho nhiều nhánh; partition phân tuyến mỗi phần tử sang nhánh được chọn.
2. **Merge hai stream có chờ đủ một phần tử từ cả hai không?** Thông thường không; nó có thể phát từng phần tử riêng khi đến.
3. **Zip có tự ghép đúng theo `orderId` không?** Không; zip ghép theo vị trí, không dựa trên khóa nghiệp vụ.
4. **Combine latest phát khi nào?** Sau khi mỗi nguồn có ít nhất một giá trị, rồi cập nhật khi nguồn thay đổi theo ngữ nghĩa toán tử.
5. **Khi nào dùng `thenCombine`?** Khi cần kết hợp kết quả của hai `CompletableFuture` sau khi cả hai sẵn sàng.
6. **Vì sao nút fan-in dễ nghẽn?** Nó có thể phải chờ nhánh chậm, giữ dữ liệu chưa ghép và nhận tổng tải từ nhiều nguồn.

## 11. Thuật ngữ cần nhớ

| Thuật ngữ | Ý nghĩa ngắn |
| --- | --- |
| **Fan-out** | Một nút cấp đầu ra cho nhiều nhánh |
| **Broadcast** | Cùng phần tử được phát tới nhiều nhánh |
| **Partition** | Phân tuyến mỗi phần tử theo quy tắc |
| **Fan-in** | Nhiều nhánh cùng cấp dữ liệu cho một nút |
| **Merge** | Gộp các phần tử từ nhiều stream mà không bắt buộc tạo cặp |
| **Zip** | Ghép theo vị trí phần tử giữa các stream |
| **Combine latest** | Kết hợp các giá trị hiện thời mới nhất |
| **Keyed join** | Ghép phần tử có cùng khóa nghiệp vụ |
| **Barrier / all-of** | Chờ toàn bộ phụ thuộc bắt buộc hoàn tất |
| **Correlation key** | Khóa nhận diện các phần tử thuộc cùng đối tượng |
| **Backpressure** | Cơ chế phối hợp lượng dữ liệu được phép nhận theo nhu cầu tiêu thụ |
| **Critical path** | Đường phụ thuộc quyết định giới hạn thời gian hoàn tất |

## 12. Tổng kết

**Fan-out** trả lời “một kết quả đi tới đâu?”, còn **fan-in** trả lời “nhiều kết quả gặp nhau ở đâu?”. Với **nút nhiều đầu vào**, thiết kế đúng chỉ hoàn chỉnh khi đã xác định rõ **dữ liệu nào thuộc cùng một bộ**, **khi nào nút được kích hoạt** và **cách xử lý trường hợp thiếu, lỗi, trễ hoặc quá tải**.

Trong đồ thị tác vụ hữu hạn, `CompletableFuture.thenCombine` và `allOf` là những công cụ trực quan để ghép phụ thuộc. Trong dòng dữ liệu liên tục, phải phân biệt `merge`, `zip`, `combineLatest` và `join` theo khóa, đồng thời chú ý tới bộ đệm và backpressure. Đây là nền tảng để thiết kế pipeline dataflow có thể lập lịch, mở rộng và xử lý phân tán một cách có kiểm soát.
