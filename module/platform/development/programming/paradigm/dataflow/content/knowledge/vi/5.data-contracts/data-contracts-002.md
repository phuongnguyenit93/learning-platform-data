# Kiểu dữ liệu trên cổng và khả năng ghép nối các nút

## 1. Vì sao đồ thị dataflow cần hợp đồng dữ liệu?

Trong **DATAFLOW_PROGRAMMING**, các nút thực hiện phép biến đổi khi dữ liệu mà chúng phụ thuộc đã sẵn sàng. Một cạnh có hướng nối đầu ra của nút trước với đầu vào của nút sau. Tuy nhiên, **có một cạnh không đồng nghĩa hai nút có thể trao đổi dữ liệu đúng cách**: chúng còn phải thống nhất kiểu giá trị, ý nghĩa từng trường, quy tắc kích hoạt, cách biểu diễn lỗi và những điều kiện khi dữ liệu truyền qua.

Giả sử một nút `parseOrder` xuất tổng tiền dạng chuỗi `"12500"`, nhưng nút `charge` nhận số tiền kiểu `long` với đơn vị **cent USD**. Nối trực tiếp hai nút có thể gây lỗi kiểu ở thời điểm biên dịch hoặc lỗi chuyển đổi lúc chạy. Ngay cả khi cả hai đều truyền `long`, `12500` có thể được bên gửi hiểu là cent và bên nhận hiểu là **đô la**; chương trình vẫn chạy nhưng tính tiền sai gấp 100 lần. Đó là lý do **hợp đồng dữ liệu (*data contract*)** phải bao gồm cả kiểu kỹ thuật lẫn ý nghĩa dữ liệu.

Đây là nội dung trọng tâm của chương **Dữ liệu và hợp đồng**: học cách định nghĩa các cổng vào/ra, kiểm tra khả năng ghép nối (*composability*), bổ sung bộ chuyển đổi (*adapter*), và bảo toàn hợp đồng khi triển khai pipeline, ghép luồng, lập lịch, backpressure hoặc xử lý phân tán với `CompletableFuture` và Reactive Streams.

Kết thúc bài học, bạn cần có khả năng:

- Mô tả hợp đồng đầu vào/đầu ra của một nút, gồm kiểu, cấu trúc, đơn vị và quy tắc dữ liệu hợp lệ.
- Quyết định khi nào có thể nối trực tiếp hai cổng và khi nào phải thêm nút chuyển đổi.
- Phân biệt tương thích **kiểu dữ liệu**, tương thích **ngữ nghĩa** và tương thích **giao thức thực thi**.
- Kiểm tra hợp đồng trong một đồ thị Java bất đồng bộ hoặc pipeline Reactive Streams.
- Thiết kế cách phát hiện lỗi khi đổi schema hoặc ghép các nút do các nhóm khác nhau quản lý.

## 2. Nút, cổng, cạnh và chữ ký kiểu

Một nút là đơn vị xử lý. Mỗi nút có thể có nhiều **cổng vào (input ports)** và **cổng ra (output ports)**. Cạnh chỉ rõ dữ liệu từ **cổng ra** nào được chuyển tới **cổng vào** nào; biết hai đỉnh có kết nối vẫn chưa đủ nếu chúng có nhiều cổng mang các kiểu khác nhau.

```mermaid
flowchart LR
    R["Đọc đơn hàng\nout: RawOrder"] -->|"RawOrder"| V["Kiểm tra và chuẩn hóa\nin: RawOrder\nout: ValidatedOrder"]
    V -->|"ValidatedOrder"| C["Tính tiền\nin: ValidatedOrder\nout: ChargeRequest"]
    C -->|"ChargeRequest"| S["Gửi yêu cầu\nin: ChargeRequest"]
```

Có thể ký hiệu chữ ký kiểu của nút đơn giản là:

\[
f: T_{in} \rightarrow T_{out}.
\]

Với nút có nhiều đầu vào:

\[
g: (T_1,T_2,\ldots,T_n) \rightarrow R.
\]

Một cạnh `f.out → g.in1` phải thỏa mãn các điều kiện của cổng `g.in1`, bắt đầu bằng tính tương thích giữa **kiểu mà `f` xuất** và **kiểu mà `g` chấp nhận**. Nếu cổng mang luồng nhiều phần tử, chữ ký của nút còn cần mô tả các phần tử được tiêu thụ theo quy tắc nào.

| Thành phần | Điều cần định nghĩa | Ví dụ |
|---|---|---|
| Cổng đầu vào | Tên, kiểu, số lượng đầu vào bắt buộc | `charge.order: ValidatedOrder` |
| Cổng đầu ra | Tên, kiểu kết quả, có thể có nhiều loại đầu ra | `validate.ok: ValidatedOrder` |
| Cạnh | Cổng nguồn, cổng đích, quy tắc chuyển giao | `validate.ok → charge.order` |
| Chữ ký nút | Ánh xạ từ kiểu đầu vào sang kiểu đầu ra | `parse: RawOrder → ValidatedOrder` |
| Ngữ nghĩa kích hoạt | Khi nào nút được phép dùng dữ liệu | Đủ hai nhánh theo `orderId` |
| Ngữ nghĩa hoàn tất/lỗi | Thành công, thất bại, hủy hoặc hết dữ liệu | `Receipt` hoặc `ValidationError` |

**Không phải mọi nút đều có một đầu vào và một đầu ra.** Nút tách nhánh (*fork*) có thể phát cùng giá trị tới nhiều cổng; nút ghép (*join*) có thể cần một token từ mỗi cổng; nút lọc (*filter*) có thể không xuất token cho một đầu vào cụ thể. Hợp đồng cổng phải mô tả cả các trường hợp này.

## 3. Hợp đồng kiểu: những lớp cần kiểm tra

Kiểu dữ liệu không chỉ là tên `String`, `long` hay `Order`. Trong thực tế có nhiều lớp kiểm tra với mức bảo đảm khác nhau:

| Lớp hợp đồng | Câu hỏi cần trả lời | Ví dụ lỗi |
|---|---|---|
| **Kiểu ở ngôn ngữ** | Giá trị có đúng kiểu được API chấp nhận? | Truyền `String` vào cổng `long` |
| **Cấu trúc/schema** | Có đủ trường, tên và kiểu trường đúng? | Thiếu `orderId`, `amountCents` là chuỗi |
| **Miền giá trị** | Giá trị có thỏa ràng buộc không? | Số tiền âm, ID rỗng, mã tiền tệ lạ |
| **Đơn vị và ý nghĩa** | Hai bên hiểu giống nhau không? | Cent USD bị hiểu thành USD |
| **Null/không có giá trị** | Thiếu giá trị được biểu diễn và xử lý ra sao? | `null` được truyền vào API yêu cầu non-null |
| **Phiên bản schema** | Hai đầu có đọc được phiên bản của nhau? | Producer bỏ trường consumer bắt buộc |
| **Tính thời gian/tương quan** | Bản ghi thuộc đúng khóa, cửa sổ hoặc phiên xử lý? | Thuế đơn A ghép với phí đơn B |
| **Hợp đồng thực thi** | Một giá trị hay luồng? Có backpressure, lỗi, hoàn tất không? | Nút đợi một lần nhưng nguồn phát vô hạn |

Ví dụ, một hợp đồng nghiệp vụ có thể ghi rõ:

```yaml
port: charge.request
type: ChargeRequest
fields:
  orderId: "non-empty string"
  amountMinor: "signed 64-bit integer, >= 0"
  currency: "ISO currency code; USD in this example"
semantics:
  amountMinor: "USD cents"
  correlationKey: orderId
  cardinality: "one request per logical order attempt"
  nullable: false
```

Đây là **bản minh họa hợp đồng**, không phải một schema chuẩn có thể đưa trực tiếp vào trình kiểm tra mà không định nghĩa thêm. Các ràng buộc như *non-empty* và đơn vị tiền phải được chuyển thành kiểm tra thực tế, hoặc một định dạng schema hỗ trợ tương ứng. Dùng `long` giúp tránh nhiều sai số làm tròn so với `double` cho số tiền nguyên theo đơn vị nhỏ nhất, nhưng vẫn cần chính sách tràn số và quy tắc làm tròn khi tính toán.

### 3.1. `null`, optional, lỗi và không có token là bốn trạng thái khác nhau

Giả sử nút tìm địa chỉ giao hàng. Cần phân biệt:

- **Giá trị hợp lệ:** có `Address` cụ thể.
- **Không tìm thấy hợp lệ:** có kết quả `NotFound` hoặc `Optional.empty()` theo hợp đồng.
- **Phép tính lỗi:** tra cứu thất bại do timeout hoặc dịch vụ không truy cập được.
- **Không phát token:** nhánh bị lọc hoặc chưa tới thời điểm phát dữ liệu.

Nếu gộp tất cả thành `null`, nút sau khó biết có nên chờ tiếp, dùng giá trị mặc định, báo lỗi hay bỏ qua. Với `CompletableFuture<T>`, một future có thể hoàn tất bình thường với giá trị `null` nếu hợp đồng cho phép, hoặc hoàn tất lỗi; hai trường hợp khác nhau. Với `Flow`/Reactive Streams, tín hiệu `onNext(null)` **không hợp lệ**, nên phải dùng kiểu kết quả hoặc sự kiện tường minh để biểu diễn trường hợp không có giá trị.

## 4. Quy tắc nối trực tiếp hai cổng

Giả sử cổng ra có kiểu \(T_{out}\), cổng vào yêu cầu \(T_{in}\). Trong một ngôn ngữ có **quan hệ kiểu con** (*subtyping*), điều kiện thường dùng để nối trực tiếp là:

\[
T_{out}\; <: \;T_{in}
\]

Nghĩa là mọi giá trị do cổng ra tạo ra có thể được cổng vào tiếp nhận an toàn theo quy tắc gán kiểu của ngôn ngữ. Ký hiệu \(<:\) thể hiện quan hệ kiểu con; một số hệ thống kiểu có quy tắc chuyển đổi khác nên kiểm tra thực tế phải theo đúng API và cách biểu diễn dữ liệu.

Ví dụ trong Java:

```java
Number number = Integer.valueOf(42);  // Hợp lệ: Integer là Number
// Integer exact = number;            // Không hợp lệ khi chưa kiểm tra/ép kiểu
```

Một producer `Integer` có thể cung cấp giá trị cho consumer chấp nhận `Number`. Chiều ngược lại **không bảo đảm an toàn**: producer `Number` có thể xuất `Double`, trong khi consumer `Integer` không xử lý được.

| Cổng ra | Cổng vào | Nối trực tiếp? | Lý do |
|---|---|---|---|
| `Integer` | `Number` | Thường có | `Integer` là kiểu con của `Number` |
| `Number` | `Integer` | Không bảo đảm | Không phải mọi `Number` đều là `Integer` |
| `ValidatedOrder` | `ValidatedOrder` | Có về mặt kiểu | Vẫn phải kiểm tra quy tắc dữ liệu và phiên bản |
| `RawOrder` | `ValidatedOrder` | Không | Cần parse, kiểm tra và chuẩn hóa |
| `Long` tính theo cent | `Long` tính theo USD | Có về kiểu Java, **sai ngữ nghĩa** | Phải đổi đơn vị đúng quy tắc |
| `Publisher<Order>` | `Subscriber<Order>` | Có thể nối qua `subscribe` | Cần triển khai tuân thủ giao thức `Flow` |
| `Publisher<Order>` | `Subscriber<Receipt>` | Không | Kiểu phần tử khác nhau; cần `Processor<Order,Receipt>` |

Không nên mặc định cho phép các chuyển đổi có thể mất dữ liệu: `long → int`, `BigDecimal → double`, timestamp có múi giờ → chuỗi không có múi giờ, hoặc bỏ trường bắt buộc trong DTO. Nếu hợp đồng có phép chuyển đổi, hãy làm nó **hiển thị thành nút adapter** có kiểm tra và xử lý lỗi rõ ràng.

### 4.1. Type-check ở mức biên dịch và runtime

Với Java generic và chữ ký tường minh, nhiều lỗi nối cổng có thể bị phát hiện ngay lúc biên dịch. Ví dụ, `Function<RawOrder, ValidatedOrder>` không thể tự động nhận vào `Receipt` khi kiểu không khớp. Tuy nhiên, nếu đồ thị được tải từ YAML/JSON, ánh xạ bằng reflection, hoặc dữ liệu truyền qua mạng, **bộ biên dịch không thấy hết cấu trúc cuối cùng**. Khi đó graph builder hoặc runtime phải kiểm tra schema và hợp đồng trước khi nối/cấp token.

Ngay cả khi type-check tĩnh thành công, các quy tắc như `amountCents >= 0`, `currency == "USD"` hoặc `orderId` không rỗng vẫn cần một bước **validation** nếu không được bảo đảm bởi kiểu dữ liệu được xây dựng đúng.

## 5. Nối nút bằng adapter để giữ ranh giới rõ ràng

Một adapter là một nút biến đổi kiểu hoặc ngữ nghĩa để hai cổng trở nên tương thích. Ví dụ pipeline nhận dữ liệu thô từ API:

```mermaid
flowchart LR
    R["RawOrder\namount = chuỗi"] --> A["Parse + validate\nRawOrder → ValidatedOrder"]
    A -->|"ValidatedOrder, USD cents"| B["BuildCharge\nValidatedOrder → ChargeRequest"]
    B -->|"ChargeRequest"| C["Charge service"]
    A -->|"lỗi kiểm tra"| E["ValidationError sink"]
```

Adapter phù hợp khi:

1. **Chuyển kiểu kỹ thuật** như `String → long`, `JSON → Order` hoặc `Instant → ISO-8601 string` theo quy tắc rõ ràng.
2. **Chuẩn hóa ý nghĩa** như đơn vị tiền, múi giờ, thang đo, hệ tọa độ hoặc chuẩn hóa mã trạng thái.
3. **Điều chỉnh schema** giữa hai phiên bản có thể tương thích qua ánh xạ.
4. **Bọc kết quả** thành kiểu kết quả tổng (`Success`/`Failure`) hoặc tách cổng `ok/error`.

Việc chuyển đổi có thể thất bại: chuỗi `"12x00"` không phải số nguyên hợp lệ; số quá lớn có thể vượt giới hạn `long`; dữ liệu có thể thiếu trường bắt buộc. Adapter cần trả lỗi có cấu trúc hoặc phát sự kiện sang cổng lỗi, thay vì tạo giá trị giả cho bước tính tiếp theo.

**Giữ adapter nhỏ, có hợp đồng riêng và kiểm tra được** giúp kết nối lại các nút khi nguồn thay đổi. Không nên rải cùng một thao tác parse/chuyển đơn vị trong nhiều consumer vì các bản triển khai sẽ dần lệch nhau.

## 6. Ghép nút nhiều đầu vào: kiểu đúng vẫn phải đúng lượt dữ liệu

Trong dataflow, việc hợp nhất không chỉ cần hai kiểu tương thích mà còn cần **đúng khóa tương quan**. Giả sử tính tổng số tiền cần thuế và phí giao hàng:

```mermaid
flowchart LR
    O["Order"] --> T["Tax\nout: TaxResult"]
    O --> S["Shipping\nout: ShippingResult"]
    T -->|"TaxResult(orderId)"| J["Join / Total\nin: TaxResult + ShippingResult"]
    S -->|"ShippingResult(orderId)"| J
    J --> R["Invoice"]
```

Có thể định nghĩa chữ ký:

\[
total: (TaxResult, ShippingResult) \rightarrow Invoice.
\]

Nhưng nếu `TaxResult(orderId=A)` đến trước `ShippingResult(orderId=B)`, việc hai biến mang đúng hai kiểu **không đủ** để tính hóa đơn. Nút `total` còn cần hợp đồng **join theo `orderId`**, và có thể cần kiểm tra cùng phiên tính, cùng đơn vị tiền, cùng phiên bản dữ liệu hoặc cùng cửa sổ thời gian.

| Mô hình ghép | Kiểu đầu vào | Khi nào có thể phát kết quả? |
|---|---|---|
| **AND-join** | Một giá trị ở mỗi cổng bắt buộc | Đủ bộ dữ liệu đúng khóa/lượt |
| **Merge** | Thường có kiểu phần tử chung hoặc kiểu tổng | Một nhánh phát token hợp lệ |
| **Zip** | Hai luồng `A`, `B` | Có phần tử tiếp theo của cả hai nguồn |
| **Combine latest** | Hai luồng `A`, `B` | Sau khi mỗi nguồn có giá trị đầu tiên, phát khi một giá trị thay đổi |
| **Filter** | `T` vào, `T` ra | Có thể phát 0 hoặc 1 phần tử với mỗi đầu vào |

Một `merge` giữa `PaymentAccepted` và `PaymentRejected` có thể dùng **kiểu tổng** như `PaymentEvent` với hai biến thể. Không nên ép hai trạng thái vào một DTO có quá nhiều trường nullable khiến downstream không biết tổ hợp trường nào hợp lệ.

### 6.1. Kiểu tổng và lựa chọn nhánh trong Java

Java 17 hỗ trợ `sealed interface` và `record`, cho phép biểu diễn một tập trạng thái hữu hạn rõ ràng:

```java
sealed interface PaymentEvent permits PaymentAccepted, PaymentRejected {}

record PaymentAccepted(String orderId, String receiptId)
        implements PaymentEvent {}

record PaymentRejected(String orderId, String reason)
        implements PaymentEvent {}
```

Consumer của cổng `PaymentEvent` có thể xử lý từng biến thể mà không cần giả định mọi sự kiện đều có `receiptId`. Lúc thiết kế hợp đồng vẫn phải quy định khi nào phát loại sự kiện nào và trạng thái mới cần bổ sung về sau sẽ ảnh hưởng đến consumer ra sao.

## 7. Ví dụ Java 17: pipeline có kiểu kiểm tra được

Ví dụ sau xây dựng một pipeline cho **một đơn hàng**, gồm `RawOrder → ValidatedOrder → Receipt`. `RawOrder.amountCents` là chuỗi thập phân biểu diễn **số cent USD** để minh họa bước chuyển kiểu; việc phát biên nhận trong `issueAsync` chỉ được giả lập, không thực hiện thanh toán thực tế.

```java
import java.util.Objects;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.function.Function;

public class PortContractDemo {
    record RawOrder(String orderId, String amountCents, String currency) {}
    record ValidatedOrder(String orderId, long amountCents, String currency) {}
    record Receipt(String orderId, long amountCents, String currency) {}

    static ValidatedOrder validate(RawOrder raw) {
        Objects.requireNonNull(raw, "raw order");
        if (raw.orderId() == null || raw.orderId().isBlank()) {
            throw new IllegalArgumentException("orderId is required");
        }
        if (!"USD".equals(raw.currency())) {
            throw new IllegalArgumentException("Only USD is supported");
        }
        if (raw.amountCents() == null ||
                !raw.amountCents().matches("[0-9]+")) {
            throw new IllegalArgumentException("Invalid amountCents");
        }

        // parseLong từ chối số vượt phạm vi signed 64-bit.
        long cents = Long.parseLong(raw.amountCents());
        return new ValidatedOrder(raw.orderId(), cents, raw.currency());
    }

    static CompletableFuture<Receipt> issueAsync(
            ValidatedOrder order, ExecutorService executor) {
        return CompletableFuture.supplyAsync(
                () -> new Receipt(
                        order.orderId(), order.amountCents(), order.currency()),
                executor);
    }

    public static void main(String[] args) {
        ExecutorService executor = Executors.newFixedThreadPool(2);
        try {
            Function<RawOrder, ValidatedOrder> validator =
                    PortContractDemo::validate;

            CompletableFuture<Receipt> result =
                    CompletableFuture.completedFuture(
                            new RawOrder("O-17", "12500", "USD"))
                    .thenApply(validator)
                    .thenCompose(order -> issueAsync(order, executor));

            System.out.println(result.join());
            // Receipt[orderId=O-17, amountCents=12500, currency=USD]
        } finally {
            executor.shutdown();
        }
    }
}
```

Lưu thành `PortContractDemo.java`, biên dịch/chạy bằng JDK 17 trở lên:

```bash
javac PortContractDemo.java
java PortContractDemo
```

Trong ví dụ này:

- `validate` nhận đúng `RawOrder`, kiểm tra ràng buộc, sau đó tạo `ValidatedOrder`; **trường hợp lỗi** sẽ ném ngoại lệ và future kết quả sẽ hoàn tất lỗi.
- `thenApply(validator)` biểu diễn nút biến đổi đồng bộ chạy khi giá trị trước đã có; Java kiểm tra sự tương thích kiểu ở thời điểm biên dịch.
- `thenCompose(order -> issueAsync(...))` biểu diễn nút trả về một `CompletableFuture<Receipt>` phụ thuộc đầu ra đã được kiểm tra và nối phẳng future bất đồng bộ.
- Kết quả cuối có kiểu `CompletableFuture<Receipt>`, nên một nút tiếp theo yêu cầu `Receipt` có thể nối bằng `thenApply`; nếu nút tiếp theo yêu cầu `TaxResult`, Java sẽ phát hiện sai kiểu khi phép nối được viết với chữ ký chặt chẽ.

Ví dụ cố tình không thêm cấu trúc xử lý lỗi phức tạp để dễ nhìn thấy đường dữ liệu. Khi dữ liệu sai, `join()` có thể ném `CompletionException` chứa nguyên nhân. Trong ứng dụng thực tế, nên định nghĩa cổng lỗi hoặc mô hình kết quả tường minh để quyết định bản ghi được sửa, bỏ, chuyển tới hàng đợi lỗi hay báo lại hệ thống gọi.

### 7.1. Vì sao generics không thay thế được hợp đồng nghiệp vụ?

`ValidatedOrder` giúp biểu diễn các ràng buộc được xác nhận khi khởi tạo. Tuy nhiên, `long` **không tự biết** đó là cent, `String` **không tự biết** mã tiền tệ, và object Java có thể bị tạo từ một constructor khác nếu cho phép. Nếu mọi nút đều dùng kiểu chung `Map<String,Object>` hoặc `Object`, việc nối các cổng trở nên linh hoạt nhưng có thể mất kiểm tra kiểu khi biên dịch. Thiết kế tốt thường ưu tiên kiểu dữ liệu rõ ràng, constructor/factory xác thực và adapter ở ranh giới không tin cậy.

## 8. Kiểu của một giá trị khác kiểu của một luồng

Đồ thị dataflow có thể xử lý **một kết quả cho mỗi lượt** hoặc **nhiều phần tử liên tiếp**. Hai giao thức có yêu cầu khác nhau:

| Hình thức | Kiểu thường gặp | Hợp đồng bổ sung |
|---|---|---|
| Giá trị đồng bộ | `T` | Đầu vào có sẵn, trả `R` hoặc lỗi |
| Kết quả bất đồng bộ một lần | `CompletableFuture<T>` / `CompletionStage<T>` | Hoàn tất bình thường, hoàn tất lỗi, hủy hoặc timeout |
| Luồng nhiều phần tử | `Flow.Publisher<T>` | `onNext`, `onError`, `onComplete`, `request(n)`, `cancel()` |
| Bộ biến đổi luồng | `Flow.Processor<T,R>` | Vừa nhận `T`, vừa phát `R`, xử lý demand theo triển khai |

Với `java.util.concurrent.Flow`, một producer kiểu `Flow.Publisher<RawOrder>` có thể gửi phần tử cho `Flow.Subscriber<? super RawOrder>`. Muốn nối đến consumer nhận `ValidatedOrder`, cần một processor có khả năng **đọc `RawOrder` và xuất `ValidatedOrder`**:

```java
// Sơ đồ nối kiểu: cần có các đối tượng đã được triển khai đúng Flow.
Flow.Publisher<RawOrder> source = /* ... */;
Flow.Processor<RawOrder, ValidatedOrder> validator = /* ... */;
Flow.Subscriber<ValidatedOrder> sink = /* ... */;

source.subscribe(validator);
validator.subscribe(sink);
```

Đoạn trên là **pseudocode có kiểu**, không phải chương trình Java độc lập có thể biên dịch do dấu `/* ... */` chỉ nơi cung cấp implementation. `Flow.Processor<T,R>` mở rộng cả `Flow.Subscriber<T>` lẫn `Flow.Publisher<R>`; tự khai báo kiểu `Processor` **không tự triển khai** các callback và truyền demand. Một processor thực tế phải tuân thủ hợp đồng `Flow`: truyền số yêu cầu từ downstream ngược upstream theo chính sách phù hợp, quản lý bộ đệm, phát tín hiệu hoàn tất và lỗi đúng quy tắc.

**Type-safe chưa đồng nghĩa stream-safe**: một cạnh `Publisher<Order> → Subscriber<Order>` có kiểu đúng nhưng nếu publisher bỏ qua `request(n)`, phát `null` hoặc phát sau `onComplete`, nó vẫn vi phạm giao thức. Nếu nguồn nhanh hơn nơi nhận, phải có backpressure hoặc giới hạn bộ đệm/công việc đang thực hiện. Nếu một nguồn kết thúc hoặc thất bại, downstream phải biết khi nào sẽ không còn token để chờ.

## 9. Tương thích schema khi các nút chạy trên nhiều tiến trình

Trong hệ thống phân tán, dữ liệu thường được tuần tự hóa qua JSON, Protobuf, Avro hoặc một định dạng khác. Hai tiến trình có thể cùng định nghĩa `Order` ở mã nguồn nhưng lại chạy **hai phiên bản schema khác nhau**. Khi đó, tính đúng của cạnh phụ thuộc vào hợp đồng trên dây (*wire contract*) và quy tắc giải mã thực tế, chứ không chỉ tên lớp Java.

Giả sử producer và consumer trao đổi:

```json
{
  "orderId": "O-17",
  "amountCents": 12500,
  "currency": "USD"
}
```

| Thay đổi schema phía producer | Rủi ro đối với consumer cũ | Cách triển khai cẩn trọng |
|---|---|---|
| Thêm trường tùy chọn | Consumer cũ có thể không hiểu trường mới | Kiểm tra khả năng bỏ qua trường chưa biết của định dạng/decoder |
| Đổi tên `amountCents` | Consumer cũ có thể mất trường bắt buộc | Giữ tên cũ hoặc cung cấp adapter/alias nếu định dạng hỗ trợ |
| Đổi kiểu số sang chuỗi | Parser cũ có thể không đọc được | Đổi phiên bản có kế hoạch, kiểm tra hợp đồng trước khi triển khai |
| Bỏ trường `currency` | Consumer có thể không biết đơn vị | Duy trì trường hoặc đặt default đã thống nhất từ trước |
| Thay ý nghĩa `amountCents` thành USD | **Sai nghiệp vụ dù kiểu/schema vẫn khớp** | Tránh đổi ngữ nghĩa âm thầm; dùng tên/kiểu/phiên bản hợp đồng mới |

Thuật ngữ **tương thích ngược** và **tương thích xuôi** cần nêu rõ chiều: *producer mới → consumer cũ* và *producer cũ → consumer mới* là **hai phép kiểm tra khác nhau**. Không có quy tắc chung rằng “thêm trường luôn an toàn” cho mọi định dạng, mọi cấu hình decoder và mọi ràng buộc dữ liệu.

Một quy trình thay đổi hợp đồng đáng tin cậy gồm: khai báo phiên bản schema, xác định thành phần nào sẽ cập nhật trước, kiểm tra tính tương thích với phiên bản thực sự đang chạy, triển khai chuyển tiếp khi cần và chỉ loại bỏ đường cũ sau khi consumer tương ứng đã chuyển đổi. Mọi giả định về giá trị mặc định, đơn vị, enum mới và hành vi khi thiếu trường đều cần có trong hợp đồng.

## 10. Kiểm tra kết nối ở từng giai đoạn

Để phát hiện lỗi sớm, có thể kiểm tra khả năng ghép nối theo nhiều lớp:

| Thời điểm | Kiểm tra gì? | Ví dụ |
|---|---|---|
| **Thiết kế đồ thị** | Đủ cổng bắt buộc, hướng cạnh đúng, kiểu/schema tương thích | Không nối `RawOrder` vào `charge.request: ChargeRequest` |
| **Biên dịch** | Chữ ký generic, constructor/factory và loại kết quả | `Function<RawOrder,ValidatedOrder>` khớp ở hai đầu |
| **Khởi động runtime** | Schema của producer/consumer, phiên bản, cấu hình serializer | Bản `OrderV2` giải mã được ở consumer hiện hành |
| **Nhận dữ liệu** | Kiểu/định dạng thực tế, trường bắt buộc, miền giá trị, đơn vị | Số tiền hợp lệ và mã tiền đã được hỗ trợ |
| **Khi ghép token** | Cùng khóa/phiên/lượt, đủ dữ liệu bắt buộc | `TaxResult(O-17)` chỉ ghép với `ShippingResult(O-17)` |
| **Khi vận hành stream** | Demand, buffer, lỗi, kết thúc, hủy và thứ tự | Không phát vượt nhu cầu đã yêu cầu |

Các kiểm tra trên giải quyết những lớp lỗi khác nhau. Một graph builder chỉ kiểm tra type equality có thể bỏ sót `String` rỗng, giá trị null, đơn vị sai hoặc phiên bản mới không tương thích.

### 10.1. Kiểm thử hợp đồng producer–consumer

Nên xây dựng bộ trường hợp tối thiểu quanh **ranh giới cổng**, không chỉ test riêng hàm xử lý:

1. **Trường hợp đúng:** dữ liệu producer hợp lệ được consumer tiếp nhận, kết quả đúng loại và đúng ý nghĩa.
2. **Sai kiểu/schema:** thiếu trường, kiểu trường sai, tên trường thay đổi; lỗi được phát hiện ở ranh giới.
3. **Sai ngữ nghĩa:** số tiền âm, đơn vị không hỗ trợ, ngày giờ sai múi giờ hoặc dữ liệu sai khóa.
4. **Giá trị vắng mặt:** phân biệt `null`, kết quả hợp lệ không tìm thấy, nhánh không phát token và future hoàn tất lỗi.
5. **Nâng cấp phiên bản:** producer mới với consumer cũ, producer cũ với consumer mới và thay đổi enum.
6. **Luồng và tải:** sự kiện đến lệch thứ tự, token bị gửi lại, upstream nhanh hơn downstream, nút bị hủy giữa chừng.

Với dữ liệu phân tán, lưu các mẫu payload đại diện và kiểm tra quá trình serialize/deserialize ở **cả hai phía**, vì chính serializer và chính sách schema quyết định nhiều lỗi tương thích. Sử dụng các định danh thông điệp an toàn để truy vết thay vì đưa toàn bộ dữ liệu nhạy cảm vào log.

## 11. Bài tập thực hành

**Bài 1 — Đánh giá tính tương thích.** Một cổng `report.amount` xuất `long` tính theo **cent**, còn cổng `invoice.amount` nhận `long` tính theo **USD**. Hai cổng có tương thích về kiểu Java không? Có nên nối trực tiếp không? Hãy đề xuất một hợp đồng mới làm rõ đơn vị và bước chuyển đổi.

**Bài 2 — Tìm adapter bắt buộc.** Thiết kế pipeline `String JSON → OrderDTO → ValidatedOrder → ChargeRequest`. Cho biết ranh giới nào cần parse, ranh giới nào cần kiểm tra miền giá trị, và điều gì xảy ra nếu payload thiếu `currency`.

**Bài 3 — Ghép luồng theo khóa.** Nhánh A xuất `TaxResult(orderId)`, nhánh B xuất `ShippingResult(orderId)`. Token đến lần lượt `tax(A)`, `shipping(B)`, `tax(B)`, `shipping(A)`. Nút `invoice` phải giữ dữ liệu và kích hoạt thế nào?

**Bài 4 — Kiểu generic trong Java.** Xét producer `Integer` và consumer `Number`, sau đó đảo producer thành `Number` và consumer thành `Integer`. Hãy giải thích chiều tương thích và tình huống cần adapter/kiểm tra runtime.

**Bài 5 — Tương thích phiên bản.** Producer `OrderV2` bỏ `amountCents` và thêm `amount` dạng chuỗi. Consumer `OrderV1` yêu cầu `amountCents: long`. Hãy chỉ ra lỗi, kế hoạch chuyển đổi và các trường hợp cần test trước khi triển khai.

### Gợi ý đáp án

- **Bài 1:** Có tương thích về kiểu `long`, nhưng không tương thích về đơn vị. Nên dùng kiểu/field có tên rõ như `amountCents` và `amountUsd`, hoặc kiểu `Money` chứa `currency` và giá trị theo đơn vị nhỏ nhất; nếu cần đổi thì phải có adapter với quy tắc làm tròn và phạm vi hợp lệ.
- **Bài 2:** Parse JSON thành DTO; validate dữ liệu đầu vào để tạo `ValidatedOrder`; ánh xạ sang `ChargeRequest` với đơn vị và trường đúng hợp đồng. Thiếu `currency` phải là lỗi hoặc được xử lý theo một default đã thống nhất, không tự đoán.
- **Bài 3:** Giữ token theo `orderId`; khi có `tax(B)` thì ghép với `shipping(B)`, khi có `shipping(A)` thì ghép với `tax(A)`. Chỉ tiêu thụ bộ token tương ứng một lần cho mỗi lượt xử lý hợp lệ.
- **Bài 4:** `Integer` truyền đến `Number` là an toàn; `Number` sang `Integer` không được bảo đảm. Nếu consumer cần đúng `Integer`, phải kiểm tra giá trị runtime/đổi kiểu bằng adapter có chính sách từ chối hoặc làm tròn.
- **Bài 5:** Producer mới không còn cung cấp trường consumer cũ yêu cầu nên có nguy cơ lỗi giải mã/validation. Cần duy trì trường cũ giai đoạn chuyển tiếp hoặc adapter V2→V1, kiểm tra cả chiều rollout và dữ liệu cũ/mới, sau đó mới loại bỏ phụ thuộc vào V1.

## 12. Tổng kết

**Khả năng ghép nối hai nút trong dataflow được quyết định bởi hợp đồng của các cổng**: kiểu đầu ra phải phù hợp với kiểu đầu vào; cấu trúc, miền giá trị, đơn vị và ý nghĩa phải nhất quán; các quy tắc về khóa tương quan, kích hoạt, lỗi và luồng dữ liệu cũng cần tương thích. Kiểm tra kiểu ở thời điểm biên dịch giúp bắt nhiều lỗi, nhưng không thay thế validation và kiểm tra schema ở ranh giới runtime.

Khi xây dựng pipeline trong **DATAFLOW_PROGRAMMING**, hãy định nghĩa cổng và hợp đồng trước, nối trực tiếp những cặp tương thích, thêm adapter khi cần chuyển đổi, rồi kiểm tra các điều kiện thực thi như `join`, `merge`, `CompletableFuture` và demand của Reactive Streams. Cách làm này giúp đồ thị có thể tái sử dụng từng nút, mở rộng sang xử lý phân tán và phát hiện sai lệch dữ liệu trước khi lỗi lan đến các công đoạn cuối.
