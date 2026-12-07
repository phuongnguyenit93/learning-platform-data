# Nút tính toán, cạnh truyền dữ liệu và đơn vị dữ liệu

Trong **lập trình dataflow**, chương trình được mô tả bằng một đồ thị: dữ liệu đi qua các phép biến đổi, và quan hệ phụ thuộc giữa các phép biến đổi quyết định khi nào công việc có thể tiếp tục. Ba khái niệm tạo nên đồ thị đó là **nút tính toán (computation node)**, **cạnh truyền dữ liệu (data edge)** và **đơn vị dữ liệu (data item/token)**. Hiểu rõ ba khái niệm này giúp đọc và thiết kế pipeline, ghép các nhánh xử lý, xác định khả năng chạy song song và nhận ra sớm các vấn đề như tắc nghẽn hay ghép nhầm dữ liệu.

Ví dụ, khi xử lý một đơn hàng, ta có thể kiểm tra dữ liệu đầu vào, tính tiền hàng và phí vận chuyển trên hai nhánh, sau đó ghép kết quả để tính tổng. Ta quan tâm **phép tính nào phụ thuộc kết quả của phép tính nào**, thay vì chỉ liệt kê một chuỗi câu lệnh được chạy theo thứ tự cố định.

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Nhận diện nút, cạnh và đơn vị dữ liệu trong một đồ thị dataflow; giải thích vai trò khác nhau của từng thành phần.
- Diễn giải điều kiện một nút được thực thi, đặc biệt khi nút có nhiều đầu vào.
- Phân biệt đồ thị phụ thuộc tĩnh với các giá trị dữ liệu xuất hiện trong lúc chương trình chạy.
- Nhận biết các tình huống phân nhánh, ghép nhánh, truyền tuần tự, lưu đệm và áp lực ngược (backpressure).
- Ánh xạ một đồ thị đơn giản sang `CompletableFuture` trong Java mà không nhầm một future với một luồng dữ liệu nhiều phần tử.

## 1. Bức tranh tổng thể: đồ thị và dữ liệu đang chảy

Ta thường ký hiệu đồ thị dataflow là \(G = (V, E)\), trong đó:

- \(V\) là tập hợp **nút**: nguồn dữ liệu, phép biến đổi, nút ghép, nơi lưu kết quả…
- \(E\) là tập hợp **cạnh có hướng**: quan hệ cho biết kết quả hoặc tín hiệu sẵn sàng của nút nào được sử dụng bởi nút nào.
- Các **đơn vị dữ liệu** là những giá trị thực tế được tạo ra và tiêu thụ khi đồ thị vận hành. Chúng **không phải** là phần tử thứ ba của công thức \(G = (V, E)\): một cạnh có thể mang nhiều đơn vị dữ liệu theo thời gian.

```mermaid
flowchart LR
    A["Nguồn đơn hàng"] -->|"Đơn hàng #42"| B["Kiểm tra dữ liệu"]
    B -->|"Đơn hợp lệ #42"| C["Tính tạm tính"]
    B -->|"Đơn hợp lệ #42"| D["Tính phí giao hàng"]
    C -->|"Tạm tính #42"| E["Ghép kết quả và tính tổng"]
    D -->|"Phí giao #42"| E
    E -->|"Kết quả #42"| F["Lưu / xuất kết quả"]
```

Trong sơ đồ này, các ô chữ nhật là **nút**, mũi tên là **cạnh**, còn các nhãn như `Đơn hàng #42` minh họa **đơn vị dữ liệu** đi qua cạnh. Các nhãn chỉ là ví dụ cho một lượt xử lý: cạnh từ `Nguồn đơn hàng` đến `Kiểm tra dữ liệu` vẫn là một cạnh đó khi đơn hàng `#43`, `#44`… đi qua.

| Thành phần | Trả lời câu hỏi | Ví dụ | Điểm cần tránh nhầm |
| --- | --- | --- | --- |
| **Nút tính toán** | *Xử lý gì?* | `Tính tạm tính` | Một nút không nhất thiết tương ứng một thread hay một máy chủ. |
| **Cạnh truyền dữ liệu** | *Kết quả phụ thuộc và đi đến đâu?* | `Kiểm tra → Tính tạm tính` | Cạnh logic không nhất thiết là socket hay hàng đợi vật lý. |
| **Đơn vị dữ liệu** | *Giá trị cụ thể nào đang được xử lý?* | `{orderId: 42, subtotal: 240000}` | Một đơn vị dữ liệu không đồng nghĩa một byte, một bản ghi cơ sở dữ liệu hay một lần chạy thread. |

## 2. Nút tính toán: nơi dữ liệu được biến đổi

Một **nút tính toán** là đơn vị công việc có đầu vào, quy tắc xử lý và đầu ra. Với nút đơn giản có một đầu vào, ta có thể hình dung:

\[
y = f(x)
\]

Với nút có nhiều đầu vào:

\[
z = g(x, y)
\]

Ký hiệu trên mô tả trường hợp tính toán thông thường. Trong hệ thống streaming, một nút cũng có thể nhận nhiều phần tử theo thời gian, phát ra **0, 1 hoặc nhiều** phần tử cho mỗi phần tử đầu vào, hoặc lưu trạng thái giữa các lần xử lý.

### Các loại nút thường gặp

| Loại nút | Vai trò | Ví dụ |
| --- | --- | --- |
| **Nguồn (source)** | Tạo hoặc nhận dữ liệu vào đồ thị | Đọc log, nhận sự kiện từ hàng đợi, tải tệp CSV |
| **Biến đổi (transform/map)** | Áp dụng phép tính lên đầu vào | Chuẩn hóa tên, tính `quantity × unitPrice` |
| **Lọc (filter)** | Giữ hoặc loại một số phần tử | Chỉ cho qua các đơn hàng hợp lệ |
| **Phân nhánh (split/route)** | Chuyển dữ liệu sang một hay nhiều đường xử lý | Chuyển sự kiện theo loại; gửi cùng đơn hàng tới hai phép tính |
| **Ghép (join/combine)** | Phối hợp kết quả từ nhiều đầu vào | Ghép tạm tính và phí giao theo `orderId` |
| **Gom/giữ trạng thái (aggregate/stateful)** | Tích lũy thông tin qua nhiều phần tử | Đếm số đơn hàng mỗi phút |
| **Đích (sink)** | Đưa kết quả ra ngoài đồ thị | Lưu bảng, gửi thông báo, ghi báo cáo |

Nút có thể **không trạng thái** (kết quả chỉ phụ thuộc dữ liệu đầu vào hiện tại), hoặc **có trạng thái** (phụ thuộc cả các phần tử đã xử lý trước đó). Ví dụ, `subtotal = quantity × unitPrice` thường không trạng thái, còn tổng doanh thu trong 5 phút gần nhất cần lưu trạng thái hoặc một cơ chế cửa sổ.

### Khi nào nút được chạy?

Một đặc trưng quan trọng của dataflow là **tính sẵn sàng của đầu vào** tạo ra cơ hội thực thi. Trong một mô hình đơn giản:

1. Nút `Tính tạm tính` có đầu vào là đơn hàng hợp lệ; khi nhận được đơn, nó có thể bắt đầu tính.
2. Nút `Tính phí giao hàng` cũng nhận đơn đó; nếu hai phép tính không phụ thuộc nhau, chúng **có thể** chạy đồng thời.
3. Nút `Ghép kết quả` cần cả tạm tính và phí giao **của cùng đơn hàng** mới tính được tổng.

Điều này không có nghĩa mọi framework đều chạy ngay khi một giá trị xuất hiện. Hệ thống có thể còn bị ràng buộc bởi lịch thực thi, tài nguyên, sức chứa bộ đệm hoặc quy tắc ghép dữ liệu. **Đủ phụ thuộc là điều kiện về dữ liệu; có CPU/thread để chạy là điều kiện về vận hành.**

## 3. Cạnh truyền dữ liệu: quan hệ phụ thuộc và đường đi

Một **cạnh có hướng** `A → B` biểu diễn rằng `B` cần kết quả, dữ liệu hoặc tín hiệu hoàn thành từ `A`. Ở mức thiết kế, cạnh trả lời hai câu hỏi: **đầu ra nào của `A` nối với đầu vào nào của `B`**, và **đầu vào đó phải tuân theo hợp đồng gì**.

Cạnh có thể có các đặc tính tùy mô hình:

- **Kiểu dữ liệu:** ví dụ `Order`, `ValidatedOrder`, `Money`, `OrderTotal`.
- **Thứ tự:** dữ liệu trên cùng một kênh có thể được bảo toàn thứ tự, hoặc không, tùy hệ thống.
- **Khả năng lưu đệm:** cạnh có thể tương ứng một bộ đệm/hàng đợi hữu hạn, không giới hạn hoặc không có hàng đợi tường minh.
- **Cách truyền:** đẩy dữ liệu (`push`), yêu cầu dữ liệu (`pull`), truyền một giá trị tương lai (`future`) hoặc vận chuyển qua mạng.
- **Quy tắc lỗi/hoàn tất:** dữ liệu, lỗi và kết thúc luồng có thể được biểu diễn riêng; hành vi cụ thể do API quyết định.

**Cạnh logic không mặc định là một luồng mạng hoặc một hàng đợi.** Chẳng hạn, `CompletableFuture` biểu diễn phụ thuộc giữa các stage, còn Reactive Streams mô hình hóa luồng các phần tử với cơ chế bên nhận yêu cầu số lượng phần tử. Cùng một hình mũi tên trong sơ đồ kiến trúc có thể được hiện thực bằng những cơ chế rất khác nhau.

### Một cạnh, nhiều phần tử

Giả sử cạnh `Nguồn → Kiểm tra` nhận các phần tử theo thứ tự:

```text
Thời điểm     t0                 t1                 t2
Cạnh A → B    Order(#42)        Order(#43)        Order(#44)
```

Đồ thị có **một cạnh `A → B`**, không phải ba cạnh. `#42`, `#43`, `#44` là ba đơn vị dữ liệu xuất hiện vào những thời điểm khác nhau. Nhờ phân biệt này, ta có thể vẽ một pipeline một lần rồi dùng nó xử lý hàng triệu sự kiện.

### Cạnh và backpressure

Nếu nguồn đẩy 200 đơn hàng/giây nhưng nút kế tiếp chỉ xử lý ổn định 150 đơn hàng/giây, backlog có thể tăng khoảng 50 đơn/giây khi không có giới hạn hoặc cơ chế điều tiết. Sau 60 giây, số phần tử tồn đọng có thể tăng khoảng **3.000 đơn**, nếu tốc độ duy trì như giả định. Hệ thống cần một chính sách rõ ràng: giảm tốc phía phát (backpressure), giới hạn số lượng chờ, mở rộng năng lực, hoặc có chiến lược từ chối/lưu lại dữ liệu phù hợp.

Một mũi tên trong sơ đồ chưa đủ để khẳng định hệ thống đã có backpressure. Đó là thuộc tính của **giao thức và cách triển khai cạnh**.

## 4. Đơn vị dữ liệu: giá trị thực tế đi qua đồ thị

**Đơn vị dữ liệu** là phần tử mà các nút gửi, nhận hoặc xử lý. Tùy hệ thống, tài liệu có thể gọi nó là *value*, *item*, *record*, *message*, *event* hoặc *token*. Những từ này có quan hệ gần nhau nhưng không phải lúc nào cũng đồng nghĩa:

| Cách gọi | Cách hiểu thường gặp | Lưu ý |
| --- | --- | --- |
| **Value / item** | Một giá trị hoặc một phần tử của luồng | Có thể là số, chuỗi, object, cấu trúc phức tạp |
| **Token** | Đơn vị được truyền/tiêu thụ theo ngữ nghĩa dataflow | Trong một số mô hình, số token sẵn có quyết định nút có thể *fire* hay chưa |
| **Record** | Bản ghi có các trường | Không bắt buộc là một hàng trong database |
| **Message / event** | Thông điệp hoặc sự kiện gắn với một quá trình truyền/nhận | Thường có metadata, nhưng hợp đồng cụ thể tùy hệ thống |
| **Batch** | Một nhóm phần tử được xử lý như một đơn vị | Một batch có thể chứa nhiều record; không nên tự động xem chúng là một token riêng lẻ ở mọi mô hình |

Ví dụ, đơn vị dữ liệu tại các cạnh của pipeline đơn hàng có thể khác kiểu:

```text
Order          = {orderId: "ORD-42", quantity: 2, unitPrice: 120000, shippingFee: 15000}
SubtotalResult = {orderId: "ORD-42", subtotal: 240000}
ShippingResult = {orderId: "ORD-42", shippingFee: 15000}
OrderTotal     = {orderId: "ORD-42", total: 255000}
```

Ở đây `orderId` là **khóa tương quan** để ghép đúng hai nhánh. Nếu một nhánh xử lý đơn `ORD-42` chậm hơn `ORD-43`, ghép “kết quả đến đầu tiên từ mỗi nhánh” có thể tạo ra một tổng tiền sai. Nút ghép phải có quy tắc ghép phù hợp: theo khóa, theo vị trí, theo cửa sổ thời gian hoặc theo ngữ nghĩa được định nghĩa rõ.

Với hệ thống thực, đơn vị dữ liệu còn có thể mang `eventId` để khử trùng lặp, `timestamp` để xử lý theo thời gian sự kiện, phiên bản schema, hoặc thông tin truy vết. Những trường này hữu ích khi chạy phân tán nhưng không phải lúc nào cũng bắt buộc trong ví dụ nhập môn.

### Token không phải lời hứa về “một lần tính toán”

Trong mô hình dataflow cổ điển, nút có thể *fire* khi nhận đủ token cần thiết ở các cổng đầu vào, rồi tiêu thụ token và phát token mới. Nhưng việc nhận token **không tự đảm bảo** rằng tác dụng phụ bên ngoài chỉ diễn ra đúng một lần. Nếu có retry sau lỗi, một bản ghi có thể được xử lý lại; cần thiết kế tính idempotent và bảo đảm giao nhận theo yêu cầu ứng dụng.

## 5. Phân nhánh, ghép nhánh và quy tắc tiêu thụ

### Phân nhánh (fan-out)

Ở sơ đồ đơn hàng, từ `Kiểm tra dữ liệu` có hai cạnh đi ra. Hai phép tính cần cùng một đơn hàng nhưng chỉ sử dụng các trường khác nhau.

```mermaid
flowchart TD
    A["ValidatedOrder #42"] --> B["Tính tạm tính"]
    A --> C["Tính phí giao"]
    B --> D["Tạm tính #42"]
    C --> E["Phí giao #42"]
```

Đừng giả định mọi fan-out đều tự động nhân bản phần tử cho tất cả bên nhận. Có ít nhất hai nhu cầu khác nhau:

- **Broadcast:** cả `B` và `C` đều cần nhận `Order #42`.
- **Phân phối công việc:** `B` *hoặc* `C` xử lý `Order #42` để chia tải.

Nếu hai nhánh cần cùng dữ liệu để tính hai kết quả bổ sung nhau, cơ chế broadcast hoặc hai dependency độc lập mới phản ánh đúng ý định. Nếu chúng là hai worker cùng làm một việc, phân phối công việc có thể phù hợp hơn. Hành vi này phụ thuộc API và cách nối kênh.

### Ghép nhánh (fan-in/join)

Nút ghép phải biết *đầu vào nào đi cùng đầu vào nào*. Trong ví dụ:

\[
\mathrm{total}(id) = \mathrm{subtotal}(id) + \mathrm{shippingFee}(id)
\]

Điều kiện tính đúng là cả `subtotal(id)` và `shippingFee(id)` đã có mặt cho **cùng** `id`.

```mermaid
flowchart LR
    S1["Subtotal(ORD-42) = 240000"] --> J["Join theo orderId"]
    S2["Shipping(ORD-42) = 15000"] --> J
    J --> R["Total(ORD-42) = 255000"]
```

Khi chuyển từ một đơn hàng sang luồng liên tục, ta còn phải quyết định cách xử lý dữ liệu đến muộn, thiếu một nhánh, trùng lặp hoặc hết thời gian chờ. Đó là trách nhiệm của hợp đồng join và chính sách vận hành, không được suy ra chỉ từ hình vẽ.

## 6. Chu trình đi qua đồ thị: một ví dụ từng bước

Xét đơn `ORD-42` với số lượng `2`, giá mỗi sản phẩm `120.000` đồng, phí giao `15.000` đồng. Giả sử đầu vào đã được xác thực và số tiền được lưu bằng số nguyên biểu thị **đồng**, tránh sai số làm tròn của kiểu số thực nhị phân.

| Bước | Nút | Dữ liệu đến | Dữ liệu phát ra |
| --- | --- | --- | --- |
| 1 | Nguồn | Yêu cầu đơn hàng | `Order(ORD-42, 2, 120000, 15000)` |
| 2 | Kiểm tra | `Order` | `ValidatedOrder(ORD-42, …)` nếu hợp lệ |
| 3a | Tính tạm tính | `ValidatedOrder` | `Subtotal(ORD-42, 240000)` |
| 3b | Tính phí giao | `ValidatedOrder` | `Shipping(ORD-42, 15000)` |
| 4 | Ghép và cộng | Hai kết quả có cùng `orderId` | `OrderTotal(ORD-42, 255000)` |
| 5 | Đích | `OrderTotal` | Ghi hoặc hiển thị tổng tiền |

Các bước `3a` và `3b` độc lập về dữ liệu nên **có khả năng song song**. Tuy nhiên, `4` phải đợi cả hai kết quả. Nếu bước `3b` mất 100 ms và `3a` mất 10 ms, phần ghép không thể hoàn tất trước khi `3b` xong. Thời gian thực tế còn phụ thuộc chi phí lập lịch, tranh chấp tài nguyên và cách hiện thực.

Đáng chú ý, nếu có 10.000 đơn hàng, sơ đồ **không cần vẽ 10.000 lần**. Thường chỉ có một cấu trúc logic, còn mỗi đơn hàng là một tập dữ liệu đi qua cấu trúc ấy. Một số hệ thống có thể tạo graph hoặc task động tại thời gian chạy; chi tiết này không làm thay đổi cách phân biệt ba thành phần cốt lõi.

## 7. Hiện thực một đồ thị nhỏ bằng `CompletableFuture` trong Java

`CompletableFuture` thích hợp để minh họa dataflow của **một phép tính bất đồng bộ cho ra một kết quả**. Ví dụ sau dùng Java 17+, tạo hai nhánh độc lập từ cùng đơn hàng rồi ghép khi cả hai có kết quả.

```java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

public class OrderDataflowDemo {
    record Order(String id, int quantity, long unitPrice, long shippingFee) {}
    record Amount(String orderId, long value) {}
    record Invoice(String orderId, long subtotal, long shippingFee, long total) {}

    public static void main(String[] args) {
        ExecutorService executor = Executors.newFixedThreadPool(4);
        try {
            // Nguồn: một đơn vị dữ liệu là một Order.
            CompletableFuture<Order> order = CompletableFuture.completedFuture(
                    new Order("ORD-42", 2, 120_000L, 15_000L));

            // Hai nút có chung đầu vào, không phụ thuộc nhau.
            CompletableFuture<Amount> subtotal = order.thenApplyAsync(
                    o -> new Amount(o.id(), Math.multiplyExact((long) o.quantity(), o.unitPrice())),
                    executor);

            CompletableFuture<Amount> shipping = order.thenApplyAsync(
                    o -> new Amount(o.id(), o.shippingFee()),
                    executor);

            // Nút join chỉ chạy khi cả hai future hoàn thành bình thường.
            CompletableFuture<Invoice> invoice = subtotal.thenCombine(shipping, (s, f) -> {
                if (!s.orderId().equals(f.orderId())) {
                    throw new IllegalStateException("Ghép nhầm đơn hàng");
                }
                return new Invoice(
                        s.orderId(), s.value(), f.value(), Math.addExact(s.value(), f.value()));
            });

            System.out.println(invoice.join());
            // Invoice[orderId=ORD-42, subtotal=240000, shippingFee=15000, total=255000]
        } finally {
            executor.shutdown();
        }
    }
}
```

Trong đoạn code:

- `thenApplyAsync` tạo **nút biến đổi** và nối dependency từ future chứa `Order` đến future kết quả; executor cho phép hai nhánh được lên lịch trên các thread khác nhau.
- `thenCombine` tạo **nút ghép** cần cả hai kết quả. Nếu một future hoàn thành lỗi, `invoice` cũng không tạo ra kết quả bình thường; `join()` sẽ ném ngoại lệ tương ứng dưới dạng `CompletionException` trong trường hợp hoàn thành lỗi.
- `Order`, `Amount`, `Invoice` là các **kiểu đơn vị dữ liệu** được mang qua những dependency; mỗi instance là một giá trị cụ thể.
- Một `CompletableFuture<T>` hoàn thành **một lần** với một giá trị `T` hoặc ngoại lệ. Nó không tự biểu diễn một dòng vô hạn `T` và không tự cung cấp backpressure theo từng phần tử.

Nếu cần xử lý **một luồng nhiều đơn hàng**, với bên nhận chủ động yêu cầu số phần tử có thể xử lý, có thể nghiên cứu `java.util.concurrent.Flow` hoặc thư viện tuân theo Reactive Streams. Trong mô hình đó, `Publisher` phát nhiều `onNext(item)`, `Subscriber` yêu cầu qua `Subscription.request(n)`, còn tín hiệu `onError`/`onComplete` đánh dấu lỗi/kết thúc. Đối với đồ thị xử lý batch hoặc các mạng tiến trình, cách định nghĩa cạnh và token có thể khác.

## 8. Hợp đồng dữ liệu quyết định đồ thị có đúng hay không

Khi triển khai thực tế, một đường nối trên sơ đồ nên gắn với hợp đồng có thể kiểm tra. Có thể dùng các câu hỏi sau trong thiết kế hoặc review:

| Câu hỏi | Vì sao cần trả lời? | Ví dụ |
| --- | --- | --- |
| Nút nhận/phát **kiểu gì**? | Tránh ghép nhầm kiểu hoặc đơn vị đo | `unitPrice` là số tiền tính bằng đồng, không phải số thực theo đô la |
| Phần tử có **khóa tương quan** không? | Ghép đúng dữ liệu từ nhiều nhánh | `orderId` dùng cho cả subtotal và shipping |
| Cạnh **broadcast hay phân phối**? | Xác định mỗi bên nhận được những phần tử nào | Hai phép tính của cùng đơn hàng cần broadcast |
| **Thứ tự** có cần bảo toàn không? | Tránh suy luận sai khi xử lý song song | Kết quả `#43` có thể về trước `#42` |
| Nút **có trạng thái** không? | Quyết định cách xử lý đồng thời và lưu trạng thái | Đếm sự kiện theo cửa sổ cần lưu dữ liệu |
| Nếu đầu vào **lỗi/thiếu/trùng** thì sao? | Tránh treo join, sai số hoặc ghi lặp | Đặt timeout, báo lỗi, khử trùng lặp theo yêu cầu |
| Tốc độ đầu ra **thấp hơn đầu vào** thì sao? | Ngăn đệm tăng không kiểm soát | `request(n)`, hạn chế concurrency hoặc giới hạn queue |

Hai lỗi tư duy rất phổ biến cần tránh:

1. **“Có mũi tên nghĩa là đã có truyền dữ liệu an toàn.”** Mũi tên chỉ mô tả quan hệ logic; chuyện giữ thứ tự, retry, backpressure, giao nhận và đóng luồng phải được hiện thực riêng.
2. **“Có hai nhánh nghĩa là chắc chắn chạy song song.”** Độc lập dữ liệu tạo ra *khả năng* song song, nhưng hệ thống có thể chọn chạy tuần tự vì chỉ có một executor thread, vì giới hạn tài nguyên hoặc do scheduler.

## 9. Tự kiểm tra

**Câu 1.** Trong đồ thị `A → B → C`, 1.000 sự kiện đi lần lượt từ `A` qua `B` đến `C`. Có bao nhiêu cạnh logic, và có bao nhiêu đơn vị dữ liệu đầu vào nếu mỗi sự kiện được biểu diễn bởi một item?

**Đáp án:** Có **2 cạnh** (`A → B`, `B → C`) và **1.000 item đầu vào**. Số item đầu ra ở `B`/`C` còn tùy phép biến đổi, lọc hay nhân bản.

**Câu 2.** `subtotal(ORD-42)` về trước `shipping(ORD-41)`. Nút join có nên cộng hai giá trị này vì chúng đến gần nhau về thời gian không?

**Đáp án:** **Không**. Phải ghép theo quy tắc đã định, trong ví dụ là cùng `orderId`. Thời điểm đến không xác nhận rằng hai phần tử thuộc cùng đơn hàng.

**Câu 3.** Vì sao một sơ đồ có hai nhánh độc lập chưa đủ chứng minh hai nhánh sẽ chạy trên hai thread?

**Đáp án:** Đồ thị biểu diễn **phụ thuộc dữ liệu**, không quy định số thread hoặc chính sách scheduler. Khả năng song song chỉ trở thành thực thi song song khi có cơ chế và tài nguyên phù hợp.

**Câu 4.** Nếu producer liên tục phát 500 item/giây còn consumer xử lý 400 item/giây, vấn đề nào cần kiểm tra đầu tiên?

**Đáp án:** Kiểm tra chính sách **backpressure hoặc giới hạn bộ đệm**, vì backlog có thể tăng 100 item/giây nếu không được điều tiết. Đồng thời cân nhắc năng lực xử lý, giới hạn concurrency và chính sách khi quá tải.

## Ghi nhớ

- **Nút** mô tả công việc; **cạnh** mô tả mối phụ thuộc/đường đi; **đơn vị dữ liệu** là giá trị cụ thể xuất hiện khi chạy.
- Đồ thị thường ổn định trong khi nhiều item đi qua theo thời gian; **số cạnh không tăng theo số item**.
- Một nút ghép phải chờ **đúng** tập đầu vào cần thiết, đặc biệt khi có nhiều sự kiện chạy xen kẽ.
- Dataflow tạo điều kiện triển khai concurrency, pipeline và phân tán, nhưng độ song song, giữ thứ tự, xử lý lỗi và backpressure là các quyết định hiện thực cần thiết kế tường minh.

Từ ba thành phần này, bạn có thể tiếp tục tìm hiểu đồ thị dataflow, ngữ nghĩa thực thi, lập lịch, kênh dữ liệu và các API như `CompletableFuture` hay Reactive Streams mà không đánh đồng **hình dạng đồ thị** với **cách hệ thống thực sự chạy**.
