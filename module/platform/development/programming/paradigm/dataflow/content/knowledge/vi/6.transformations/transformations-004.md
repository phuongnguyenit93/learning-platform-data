# Chọn trường, đổi tên và chuyển đổi kiểu dữ liệu

## 1. Tại sao ba phép biến đổi nhỏ lại quan trọng?

Trong **DATAFLOW_PROGRAMMING**, dữ liệu đi qua các nút xử lý theo các cạnh của đồ thị có hướng. Mỗi nút được kích hoạt khi đầu vào cần thiết đã sẵn sàng, thực hiện một phép biến đổi rồi phát kết quả cho nút kế tiếp. Để xây dựng pipeline, ghép luồng hay chuyển dữ liệu qua nhiều dịch vụ, các nút phải thống nhất **hình dạng, tên trường, kiểu và ý nghĩa** của dữ liệu truyền qua cổng.

Một nguồn đơn hàng có thể phát bản ghi sau:

```json
{
  "order_id": "O-17",
  "total_usd": "125.50",
  "currency": "USD",
  "customer_email": "buyer@example.com",
  "debug_note": "request from mobile"
}
```

Nút downstream chỉ cần:

```json
{
  "orderId": "O-17",
  "amountCents": 12550,
  "currency": "USD"
}
```

Để nối hai hợp đồng này, pipeline thực hiện ba việc:

1. **Chọn trường (*select* / *projection*):** giữ `order_id`, `total_usd`, `currency`; bỏ những trường không cần.
2. **Đổi tên (*rename*):** dùng tên chuẩn `orderId` và tên tạm `amountUsdText` để phản ánh ý nghĩa số tiền đang ở dạng chuỗi USD.
3. **Chuyển đổi kiểu (*type conversion* / *cast*):** kiểm tra `amountUsdText`, phân tích số thập phân rồi đổi sang `amountCents` kiểu số nguyên 64 bit, bảo đảm chính xác theo đơn vị cent.

Ba thao tác này thường là nền tảng của một nút *normalize*, *adapter* hoặc chuỗi các nút `select → rename → cast`. Chúng giúp dữ liệu từ nhiều nguồn tuân thủ cùng hợp đồng cổng, hạn chế sai kiểu và giảm dữ liệu thừa trong pipeline.

Sau bài này, bạn có thể phân biệt ba phép biến đổi, quyết định thứ tự phù hợp, viết phép chuyển đổi an toàn, đưa chúng vào pipeline Java bất đồng bộ hoặc luồng sự kiện và nhận diện những lỗi schema thường gặp.

## 2. Hình dung pipeline trên đồ thị có hướng

```mermaid
flowchart LR
    A["Nguồn RawOrder"] --> B["Select\nGiữ 3 trường"]
    B --> C["Rename\nChuẩn hóa tên"]
    C --> D["Convert + Validate\nUSD text → cents long"]
    D --> E["Cổng nhận CleanOrder"]
    D -.->|"Lỗi chuyển đổi"| F["Nhánh lỗi / DLQ"]
```

Các mũi tên thể hiện quan hệ phụ thuộc dữ liệu: nút `rename` cần kết quả từ `select`, còn nút `convert` chỉ có thể xử lý khi bản ghi đã có các trường nó đọc. Với một bản ghi, các bước trong chuỗi cần tuân thủ thứ tự tương ứng; với nhiều bản ghi, các lượt xử lý độc lập có thể được **pipelining** hoặc song song hóa theo chính sách runtime.

Ở mức hàm, các phép biến đổi có thể biểu diễn như:

\[
S: RawOrder\rightarrow SelectedOrder,
\]

\[
R: SelectedOrder\rightarrow RenamedOrder,
\]

\[
C: RenamedOrder\rightarrow CleanOrder\;\text{hoặc lỗi}.
\]

Chuỗi xử lý thành công là \(C\circ R\circ S\). **Chuyển đổi có khả năng lỗi** không phải hàm toàn phần từ mọi chuỗi bất kỳ sang số tiền hợp lệ: hợp đồng phải xác định đường đi khi dữ liệu sai, chẳng hạn báo lỗi, trả kiểu kết quả, hoặc đưa bản ghi vào nhánh xử lý lỗi.

| Nút | Trường đầu vào | Trường đầu ra | Có thể thất bại? |
|---|---|---|---|
| `select` | Toàn bộ `RawOrder` | `order_id`, `total_usd`, `currency` | Có, nếu trường bắt buộc thiếu theo hợp đồng |
| `rename` | Ba trường đã chọn | `orderId`, `amountUsdText`, `currency` | Có, nếu xung đột tên hoặc mapping không hợp lệ |
| `convert` | Tên trường chuẩn, số tiền còn là chuỗi | `orderId`, `amountCents: long`, `currency` | Có, nếu parse lỗi, sai đơn vị, sai phạm vi hoặc không đạt độ chính xác |

Một triển khai có thể **gộp ba nút thành một hàm** để giảm số lần cấp phát và giảm overhead. Dù gộp hay tách, quy tắc về đầu vào, đầu ra và lỗi vẫn phải được ghi rõ để những nút khác có thể ghép nối an toàn.

## 3. Chọn trường: *projection* giữ đúng dữ liệu cần dùng

Phép **select/projection** nhận một bản ghi có tập trường \(F\) rồi giữ một tập con \(K\subseteq F\). Có thể ký hiệu:

\[
\pi_{K}(r) = \{(k,r[k])\mid k\in K\}.
\]

Với ví dụ đơn hàng:

```text
Input fields:  order_id, total_usd, currency, customer_email, debug_note
Selected:      order_id, total_usd, currency
Dropped:       customer_email, debug_note
```

Phép select **không tự đổi tên hay chuyển kiểu**. Nếu `total_usd` là chuỗi `"125.50"`, nó vẫn là chuỗi sau select. Đây là điểm giúp phân biệt select với các phép biến đổi còn lại.

### 3.1. Những lựa chọn cần được xác định

- **Danh sách cho phép (*allowlist*):** chỉ đưa qua các trường khai báo; an toàn hơn khi schema nguồn thường thêm trường mới.
- **Danh sách loại bỏ (*denylist*):** bỏ một số trường cố định; các trường mới từ producer có thể vô tình đi tiếp mà consumer không dự kiến.
- **Trường bắt buộc và tùy chọn:** thiếu `order_id` cần báo lỗi, còn thiếu `debug_note` không quan trọng nếu đã bị bỏ.
- **Trường lồng nhau:** phải quy định cú pháp như `customer.id`, xử lý khi `customer` không tồn tại và quyết định xuất cấu trúc lồng hay làm phẳng.
- **Bản sao hay tham chiếu:** nếu object đầu vào mutable, chỉ chọn trường bằng cách truyền cùng tham chiếu có thể khiến hai nhánh cùng sửa dữ liệu; DTO bất biến giúp kiểm soát hơn.

Ví dụ, khi giữ thông tin định danh để join hai nhánh tính thuế và giao hàng, nếu select sớm mà xóa `orderId`, hai kết quả đến không đồng bộ sẽ khó ghép đúng lượt xử lý. Vì vậy cần phân biệt **trường phục vụ nghiệp vụ cuối cùng** với **trường phục vụ tương quan, định tuyến hoặc quan sát trong pipeline**.

### 3.2. Lợi ích và giới hạn

Select có thể giảm kích thước bản ghi khi ghi ra mạng, queue hoặc bộ nhớ; đồng thời tránh lan truyền dữ liệu cá nhân không cần thiết. Tuy nhiên, hiệu năng chỉ cải thiện đáng kể nếu trường dư được loại bỏ **trước nơi có chi phí liên quan**. Nếu hệ thống đã tải và giải mã cả bản ghi lớn, select sau đó không xóa được chi phí tải trước đó. Cần xem các engine có hỗ trợ **projection pushdown** về nguồn hay không.

Không nên chọn trường theo kiểu “giữ tất cả rồi lọc sau” nếu mục tiêu là hạn chế dữ liệu nhạy cảm: dữ liệu đã truyền tới công đoạn trung gian có thể vẫn xuất hiện trong bộ đệm hoặc log. Thiết kế cổng đầu ra theo trường cần thiết giúp giới hạn phạm vi dữ liệu ngay từ đầu.

## 4. Đổi tên trường: chuẩn hóa giao diện giữa các nút

Phép **rename** thay đổi *tên định danh* trường nhưng giữ nguyên **giá trị và kiểu** của nó. Ta có ánh xạ tên, chẳng hạn:

```text
order_id  -> orderId
total_usd -> amountUsdText
currency  -> currency (giữ nguyên)
```

Sau rename, `amountUsdText` vẫn là chuỗi `"125.50"`; việc đặt tên `amountCents` ngay ở đây sẽ gây hiểu nhầm vì phép chuyển đổi sang cent **chưa xảy ra**.

| Tình huống | Cần xử lý |
|---|---|
| Chuẩn `snake_case` sang `camelCase` | Ánh xạ nhất quán, không tự suy đoán tên đặc biệt |
| Hai trường cùng muốn thành `id` | Phát hiện xung đột và từ chối hoặc yêu cầu quy tắc ghi đè tường minh |
| Trường nguồn không tồn tại | Phân biệt bắt buộc/tùy chọn và báo lỗi hoặc dùng giá trị mặc định đã thống nhất |
| Đổi `price` thành `amountCents` | Không đủ nếu `price` thực sự tính theo USD; cần chuyển đơn vị |
| Đổi tên trường dùng trong join | Cập nhật hợp đồng cổng và ánh xạ khóa tương quan, không làm mất danh tính bản ghi |

Một số engine thực hiện rename bằng cách xây dựng bản ghi mới, một số dùng alias hoặc metadata schema. Vì vậy đổi tên trong lớp trình bày không nhất thiết thay đổi payload trên mạng; phải xác định **tên trường trên wire schema** là gì và liệu consumer đã được cập nhật hay chưa.

### 4.1. Tính duy nhất của tên đầu ra

Giả sử input có cả `customer_id` lẫn `customerId`. Nếu đổi `customer_id → customerId` mà giữ trường cũ, output có thể chứa **hai giá trị cạnh tranh cho cùng một tên**. Tùy engine, nó sẽ từ chối, giữ một trường, hoặc ghi đè âm thầm. Hợp đồng an toàn nên yêu cầu tên đầu ra duy nhất và xác định rõ chính sách xung đột.

Đối với phép rename có thể đảo ngược, ánh xạ **một–một** cho tập trường cần giữ là lựa chọn dễ kiểm tra. Trong trường hợp cố ý gộp hai trường khác nghĩa, đó là **phép biến đổi hoặc ưu tiên dữ liệu**, không còn chỉ là rename đơn thuần.

## 5. Chuyển đổi kiểu: kiểm tra dữ liệu và bảo toàn ý nghĩa

Phép **type conversion** thay đổi dạng biểu diễn của giá trị, ví dụ `String → long`, `String → LocalDate`, `Integer → BigDecimal`. Khác với rename, chuyển kiểu có thể đổi nội dung biểu diễn và có thể **không xác định được** với một số giá trị đầu vào.

| Từ kiểu | Sang kiểu | Ví dụ | Rủi ro cần kiểm tra |
|---|---|---|---|
| `String` | `long` | `"12550" → 12550` | Chuỗi sai, khoảng trắng, tràn phạm vi |
| `String` | `BigDecimal` | `"125.50" → 125.50` | Dấu phân cách, cú pháp, độ chính xác |
| `BigDecimal` | `long` cent | `125.50 USD → 12550` | Làm tròn, đơn vị, tràn số |
| `long` | `int` | `500 → 500` | Giá trị ngoài phạm vi `int` |
| `String` | `boolean` | `"true" → true` | Giá trị khác `true/false`, phân biệt hoa/thường |
| `String` | `LocalDate` | `"2026-12-06"` | Sai định dạng, ngày không hợp lệ |
| `String` | `Instant` | ISO-8601 có múi giờ | Thiếu offset/múi giờ, nhầm giờ địa phương |
| `String` | `enum` | `"PAID" → PAID` | Mã không được hỗ trợ, phiên bản enum |

### 5.1. Chuyển đổi an toàn, chuyển đổi có điều kiện, chuyển đổi mất thông tin

**Chuyển đổi bảo toàn giá trị** có thể đúng với mọi giá trị trong một miền cụ thể: ví dụ `int → long` trên Java giữ nguyên giá trị số nguyên. Nhưng `long → int` chỉ giữ nguyên khi đầu vào nằm trong phạm vi `int`; nếu ép kiểu trực tiếp, Java có thể cắt các bit cao và cho kết quả không mong muốn. Có thể dùng `Math.toIntExact(value)` để thất bại rõ ràng khi vượt phạm vi.

Chuyển `BigDecimal` sang số nguyên có thể yêu cầu **làm tròn**. Nếu hợp đồng yêu cầu chính xác từng cent, không nên dùng `double` cho phép đổi tiền bằng phép nhân rồi ép kiểu. Với dữ liệu `"125.50"` USD:

```java
BigDecimal usd = new BigDecimal("125.50");
long cents = usd.movePointRight(2).longValueExact(); // 12550
```

`longValueExact()` ném `ArithmeticException` nếu kết quả không phải số nguyên chính xác hoặc vượt phạm vi `long`. Ví dụ `"12.345"` USD không có số cent nguyên nên sẽ thất bại với quy tắc trên. Nếu nghiệp vụ cho phép làm tròn, hãy khai báo **số chữ số thập phân và `RoundingMode`** trước khi đổi; các hệ thống khác nhau có thể dùng quy tắc làm tròn khác nhau.

### 5.2. Phải xác định chính sách với input sai

Không nên coi mọi chuỗi thành số hoặc mọi ngày thành timestamp chỉ bằng một phép cast mơ hồ. Hợp đồng chuyển kiểu cần trả lời:

1. Input **không có**, `null`, rỗng hoặc toàn dấu cách được xử lý ra sao?
2. Input sai cú pháp, ví dụ `"12abc"`, có bị từ chối hay dùng giá trị mặc định?
3. Có cho phép dấu âm, ký pháp mũ, phân cách ngàn, dấu phẩy thập phân không?
4. Miền giá trị nào hợp lệ, và thao tác có làm tràn phạm vi không?
5. Chuyển đổi có **mất độ chính xác** hay không? Nếu có, chính sách làm tròn là gì?
6. Khi lỗi, pipeline sẽ **báo lỗi**, gửi nhánh lỗi, retry, bỏ token hay dừng toàn luồng?

Ví dụ, `Boolean.parseBoolean("yes")` của Java trả `false`, không ném lỗi. Nếu dữ liệu nguồn cho phép chính xác `"true"` và `"false"`, nên kiểm tra tập giá trị cho phép trước rồi mới dùng phép chuyển kiểu, tránh biến dữ liệu sai thành giá trị hợp lệ giả.

### 5.3. Phân biệt kiểu và ngữ nghĩa

Trường `amountCents` có kiểu `long` là điều kiện cần, nhưng vẫn cần biết **đơn vị tiền**, mã `currency`, dấu âm có được phép hay không và liệu số tiền đã bao gồm thuế/phí hay chưa. Tương tự, hai timestamp đều là `long` nhưng có thể đại diện cho **milliseconds** hoặc **seconds** tính từ Unix epoch. Đổi tên mà không chuyển đổi đơn vị chỉ khiến sai lệch khó nhận ra hơn.

## 6. Thứ tự select, rename và convert có thay đổi kết quả không?

Không có một thứ tự bắt buộc cho mọi pipeline. Điều quan trọng là **mỗi bước phải đọc đúng tên trường, đúng kiểu và giữ đủ dữ liệu cho bước sau**.

Ví dụ minh họa dùng thứ tự `select → rename → convert`, vì dễ theo dõi thay đổi hợp đồng:

```text
RawOrder:
  order_id:String, total_usd:String, currency:String,
  customer_email:String, debug_note:String
      |
      v select(order_id, total_usd, currency)
SelectedOrder:
  order_id:String, total_usd:String, currency:String
      |
      v rename(order_id->orderId, total_usd->amountUsdText)
RenamedOrder:
  orderId:String, amountUsdText:String, currency:String
      |
      v convert/validate(amountUsdText -> amountCents:long)
CleanOrder:
  orderId:String, amountCents:long, currency:String
```

Nếu muốn **convert trước rename**, phép convert phải đọc trường `total_usd` còn ở tên cũ và ghi ra trường được quy định. Nếu muốn **select sau convert**, phải bảo đảm không truyền quá nhiều dữ liệu nhạy cảm tới công đoạn convert. Một engine có thể tự tối ưu lại thứ tự các phép biến đổi **chỉ khi chứng minh được chúng độc lập và bảo toàn ngữ nghĩa**.

Ví dụ, không thể luôn đẩy select qua một bước tính `total = price + tax` nếu select đã loại bỏ `tax`. Cũng không thể đổi chỗ chuyển kiểu với filter khi filter dùng cách so sánh theo chuỗi, vì `"10" < "2"` có thể đúng theo thứ tự từ điển dù `10 < 2` sai theo thứ tự số học.

## 7. Hiện thực Java 17: ba nút có kiểu rõ ràng

Ví dụ sau xây dựng đúng ba tầng: `select`, `rename`, `convert`. Các `record` thể hiện hợp đồng cổng; `CompletableFuture` nối chúng thành một pipeline có kết quả bất đồng bộ. Giá trị `total_usd` đầu vào là chuỗi thể hiện số **USD**, còn kết quả đầu ra là `amountCents: long`.

```java
import java.math.BigDecimal;
import java.util.Objects;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

public class TransformationsDemo {
    record RawOrder(String order_id, String total_usd,
                    String currency, String customer_email, String debug_note) {}

    record SelectedOrder(String order_id, String total_usd, String currency) {}
    record RenamedOrder(String orderId, String amountUsdText, String currency) {}
    record CleanOrder(String orderId, long amountCents, String currency) {}

    static SelectedOrder select(RawOrder input) {
        Objects.requireNonNull(input, "input");
        return new SelectedOrder(
                input.order_id(), input.total_usd(), input.currency());
    }

    static RenamedOrder rename(SelectedOrder input) {
        Objects.requireNonNull(input, "input");
        return new RenamedOrder(
                input.order_id(), input.total_usd(), input.currency());
    }

    static CleanOrder convert(RenamedOrder input) {
        Objects.requireNonNull(input, "input");
        String orderId = Objects.requireNonNull(input.orderId(), "orderId").strip();
        if (orderId.isEmpty()) {
            throw new IllegalArgumentException("orderId cannot be empty");
        }
        if (!"USD".equals(input.currency())) {
            throw new IllegalArgumentException("Only USD is supported");
        }
        String text = Objects.requireNonNull(
                input.amountUsdText(), "amountUsdText").strip();
        // BigDecimal phân tích chính xác số thập phân, không đi qua double.
        BigDecimal usd = new BigDecimal(text);
        if (usd.signum() < 0) {
            throw new IllegalArgumentException("Negative amount is not supported");
        }
        // Không làm tròn âm thầm: chỉ chấp nhận số cent nguyên trong phạm vi long.
        long cents = usd.movePointRight(2).longValueExact();
        return new CleanOrder(orderId, cents, input.currency());
    }

    public static void main(String[] args) {
        ExecutorService executor = Executors.newFixedThreadPool(2);
        try {
            CompletableFuture<CleanOrder> future =
                    CompletableFuture.supplyAsync(() -> new RawOrder(
                            "O-17", "125.50", "USD",
                            "buyer@example.com", "request from mobile"), executor)
                    .thenApply(TransformationsDemo::select)
                    .thenApply(TransformationsDemo::rename)
                    .thenApply(TransformationsDemo::convert);

            System.out.println(future.join());
            // CleanOrder[orderId=O-17, amountCents=12550, currency=USD]
        } finally {
            executor.shutdown();
        }
    }
}
```

Lưu thành `TransformationsDemo.java`, biên dịch/chạy bằng JDK 17 trở lên:

```bash
javac TransformationsDemo.java
java TransformationsDemo
```

Đây là ví dụ minh họa việc **nối nút theo hợp đồng**: mỗi phương thức nhận đúng kiểu mà nút trước tạo ra. Nếu cố gọi `convert(SelectedOrder)`, Java từ chối ngay khi biên dịch do chữ ký không tương thích. `RawOrder` được tạo trong `supplyAsync` để mô phỏng dữ liệu từ nguồn bất đồng bộ; trong ứng dụng thực tế, nó có thể đến từ API, message queue hoặc cơ sở dữ liệu.

`thenApply` chỉ bảo đảm callback được kích hoạt sau khi future tiền nhiệm hoàn tất **bình thường**. Nó không bảo đảm các callback chạy trên một thread riêng. Nếu chuyển kiểu thất bại, future kết quả hoàn tất lỗi và `join()` có thể ném `CompletionException`. Pipeline hiện chưa khai báo retry hay nhánh lỗi, để tập trung vào ba phép biến đổi; hệ thống thực cần thống nhất điều kiện phục hồi, bỏ bản ghi hay lưu vào dead-letter queue.

### 7.1. Đổi thứ tự được hay không?

Trong ví dụ, `select` chỉ chọn trường còn `rename` chỉ đổi tên. Có thể gộp chúng để tạo `RenamedOrder` trực tiếp từ `RawOrder`. Tuy nhiên, không thể gọi `convert` trên bản ghi chưa đổi tên vì chữ ký là `convert(RenamedOrder)`; và không được bỏ kiểm tra âm, tiền tệ, phạm vi chỉ để chuyển kiểu nhanh hơn.

Vì DTO Java là bất biến theo `record` và các thành phần là `String`/`long`, không có việc sửa chung dữ liệu giữa các nhánh trong ví dụ này. Nếu thành phần là đối tượng mutable, một `record` chỉ **bất biến nông**; pipeline cần quyết định có sao chép dữ liệu hay không.

## 8. Một phép toán trên nhiều bản ghi: Java Stream và SQL

Với tập bản ghi đang có sẵn trong bộ nhớ, cùng phép biến đổi có thể áp dụng qua `Stream.map`:

```java
List<TransformationsDemo.CleanOrder> cleaned = rawOrders.stream()
        .map(TransformationsDemo::select)
        .map(TransformationsDemo::rename)
        .map(TransformationsDemo::convert)
        .toList();
```

Đoạn này giả định `rawOrders` là `List<TransformationsDemo.RawOrder>` đã khai báo, và chạy trong ngữ cảnh được phép truy cập các kiểu/phương thức ở ví dụ trước. `Stream.map` biến đổi **mỗi phần tử thành đúng một phần tử**; nó không tự điều tiết mạng hoặc bảo đảm xử lý bất đồng bộ. Nếu `convert` ném lỗi, phép thu thập qua `toList()` có thể thất bại cả lần thực thi. Muốn tiếp tục xử lý bản ghi khác, cần loại kết quả biểu diễn `Success/Failure`, tách nhánh hoặc cơ chế xử lý lỗi riêng.

Trong hệ cơ sở dữ liệu quan hệ, select và rename tương tự **projection và alias** của SQL:

```sql
SELECT
    order_id AS orderId,
    CAST(total_usd AS DECIMAL(18, 2)) AS amountUsd,
    currency
FROM raw_orders;
```

Đây là ví dụ ý tưởng: tên cột, kiểu `DECIMAL`, cách `CAST` xử lý giá trị sai và phép làm tròn **phụ thuộc hệ quản trị cơ sở dữ liệu**. Kết quả `amountUsd` vẫn là đơn vị USD dạng thập phân; muốn nhận **cent nguyên** phải chuyển đơn vị và kiểm tra độ chính xác/phạm vi theo hợp đồng. Không được mặc nhiên xem `CAST` thành công là đã đáp ứng mọi quy tắc nghiệp vụ.

## 9. Khi chạy trên luồng liên tục và Reactive Streams

Trong pipeline phát sự kiện liên tục, ba phép biến đổi có thể là một chuỗi các nút `map` (biến đổi từng phần tử) và giữ nguyên thứ tự logic:

```mermaid
flowchart LR
    P["Publisher<RawOrder>"] --> S["Select"]
    S --> R["Rename"]
    R --> C["Convert + Validate"]
    C --> D["Subscriber<CleanOrder>"]
    C -.-> E["Lỗi / nhánh riêng"]
```

Trong Java `java.util.concurrent.Flow`, giao diện `Flow.Processor<T,R>` có thể vừa là `Subscriber<T>` vừa là `Publisher<R>`. Một processor nhận `RawOrder`, xuất `CleanOrder` và truyền **demand** từ consumer cuối về producer đầu là một cách hiện thực pipeline theo sơ đồ này. Tuy nhiên, chỉ khai báo `Flow.Processor<RawOrder,CleanOrder>` **không tự có logic select/rename/convert hoặc backpressure**; triển khai phải thực hiện đúng callback, quản lý bộ đệm và điều tiết `Subscription.request(n)`.

Các đặc điểm cần phân biệt:

| Thuộc tính | Select / rename / convert một-đến-một | Thao tác khác |
|---|---|---|
| Số phần tử đầu ra | Thông thường 1 với mỗi input thành công | `filter` có thể 0, `flatMap` có thể nhiều |
| Hình dạng bản ghi | Thay đổi schema/tên/kiểu | `join` ghép nhiều đầu vào |
| Nút được kích hoạt | Khi một phần tử hợp lệ tới và có khả năng xử lý | `join` còn chờ các nhánh tương quan |
| Backpressure | Cần được truyền qua pipeline và giới hạn in-flight | Không phát sinh tự động chỉ vì có `map` |
| Lỗi parse/chuyển kiểu | Chính sách lỗi quyết định phát lỗi hay đưa bản ghi sang nhánh riêng | Một exception không được mặc nhiên biến thành phần tử hợp lệ |

**Không nhầm `null` với việc không phát token.** Trong Reactive Streams, `onNext(null)` không hợp lệ. Nếu một bản ghi chuyển kiểu lỗi và hệ thống muốn **bỏ qua** nó, bộ biến đổi cần một ngữ nghĩa tương tự `filter` hoặc kết quả `Optional/Result` rồi quyết định không phát token; không được dùng `null` làm tín hiệu bỏ qua. Nếu cần thống kê lỗi, nên phát một sự kiện lỗi riêng và xác định liệu lỗi có kết thúc toàn stream hay không.

### 9.1. Backpressure không thay thế validation

Downstream yêu cầu `request(n)` để kiểm soát số phần tử được nhận. Demand không kiểm tra được `orderId` hoặc đơn vị số tiền. Ngược lại, dù mọi bản ghi đều hợp lệ, upstream phát nhanh hơn hạ nguồn vẫn có thể làm hàng đợi đầy. Pipeline cần **cả hợp đồng dữ liệu lẫn hợp đồng tốc độ**, đặc biệt khi chuyển đổi kiểu có chi phí tính toán hoặc phải gọi dịch vụ ngoài.

## 10. Schema evolution, hợp đồng cổng và triển khai phân tán

Khi producer và consumer do các nhóm khác nhau phát triển, phép select/rename/cast thường đóng vai trò **lớp tương thích** giữa hai phiên bản dữ liệu. Ví dụ producer mới đổi `order_id` thành `orderId` hoặc thay `total_usd` từ chuỗi sang số JSON. Nếu vẫn giữ mapping cũ, pipeline có thể báo thiếu trường, parse không đúng hoặc phát giá trị sai.

| Thay đổi ở producer | Hệ quả | Việc cần làm |
|---|---|---|
| Thêm trường tùy chọn | Consumer không dùng có thể bỏ qua | Select theo allowlist và xác minh decoder chịu được trường mới |
| Đổi tên `order_id → orderId` | Rename cũ có thể không tìm được cổng nguồn | Tạo mapping theo phiên bản hoặc adapter chuyển tiếp |
| Đổi `total_usd` từ chuỗi sang số | Parser `String` không còn khớp | Chọn schema phiên bản, đọc đúng loại JSON, tránh parse bằng `toString()` không kiểm soát |
| Đổi USD thành cent nhưng giữ tên trường | Có thể nhân 100 sai lần nữa | Thay hợp đồng, tên trường và chính sách chuyển đổi theo phiên bản |
| Bỏ trường dùng làm `correlationKey` | Nút join không ghép đúng token | Giữ trường định danh hoặc cung cấp khóa thay thế có hợp đồng rõ |

Trong hệ phân tán, nên thực hiện kiểm tra tại **ranh giới giải mã** và tại nút chuyển đổi. Một schema registry, kiểm thử producer–consumer hoặc trình kiểm tra graph có thể phát hiện một phần lỗi tương thích, nhưng thay đổi **ngữ nghĩa** như đơn vị tiền thường cần contract test nghiệp vụ.

Khi log sự kiện lỗi, giữ các thông tin có ích như `eventId`, `schemaVersion`, tên trường và mã lỗi parse, đồng thời hạn chế log payload gốc nếu chứa thông tin riêng tư. Nếu hệ thống có cơ chế retry sau khi lỗi tạm thời, cần phân biệt **lỗi dữ liệu xác định** (ví dụ `"abc"` không thể parse) với lỗi hạ tầng có thể phục hồi; retry không giới hạn cho lỗi schema thường chỉ tạo lặp vô ích.

## 11. Kiểm thử ba phép biến đổi

Với hợp đồng ví dụ ở phần Java, có thể thiết kế các ca kiểm thử sau:

| Input rút gọn | Kết quả mong đợi | Giải thích |
|---|---|---|
| `order_id=O-17, total_usd="125.50", currency=USD` | `orderId=O-17, amountCents=12550` | Trường, tên và đơn vị đều được chuẩn hóa |
| `total_usd="0"` | `amountCents=0` | Giá trị không âm và là số cent nguyên |
| `total_usd="12.345"` | Lỗi chuyển đổi | Không biểu diễn chính xác bằng một số cent nguyên |
| `total_usd="not-a-number"` | Lỗi parse | Sai cú pháp số |
| `total_usd="-2.00"` | Lỗi miền giá trị | Hợp đồng ví dụ không cho phép số âm |
| `total_usd` quá lớn | Lỗi vượt phạm vi | `longValueExact()` bảo vệ tránh cắt số |
| `order_id="  "` | Lỗi kiểm tra khóa | Không được phát bản ghi thiếu định danh |
| `currency=EUR` | Lỗi hợp đồng | Chỉ hỗ trợ USD, không được hiểu nhầm EUR thành USD |
| Có `customer_email` hoặc `debug_note` | Không có trong `CleanOrder` | Select loại bỏ dữ liệu ngoài hợp đồng |

Ngoài ca đúng/sai giá trị, kiểm tra **thuộc tính bất biến**:

- Select không thay đổi giá trị các trường được giữ và không làm lộ trường đã bỏ.
- Rename duy trì dữ liệu và tạo tên đầu ra duy nhất.
- Convert cho kết quả cent đúng với mọi số thập phân hợp lệ theo hợp đồng, hoặc báo lỗi có kiểm soát.
- `orderId` được giữ xuyên các bước để downstream có thể trace và ghép dữ liệu cùng phiên.
- Trong streaming, số token đầu ra và hành vi lỗi khớp với hợp đồng được khai báo; việc xử lý một bản ghi lỗi không làm rò bộ đệm hoặc phá demand.

Lưu ý rằng `new BigDecimal("125.500")` vẫn có giá trị chính xác đến cent; `movePointRight(2).longValueExact()` **chấp nhận** giá trị đó vì chữ số dư chỉ là các số 0. Nếu hợp đồng yêu cầu *không quá hai chữ số thập phân về mặt cú pháp*, cần thêm kiểm tra cấu trúc chuỗi trước khi parse. Đây là sự khác biệt giữa **ràng buộc giá trị** và **ràng buộc biểu diễn**.

## 12. Sai lầm thường gặp

| Sai lầm | Hậu quả | Cách sửa |
|---|---|---|
| Đặt tên `amountCents` trước khi đổi từ USD | Consumer hiểu nhầm đơn vị | Đổi tên trung gian rõ nghĩa; đổi đơn vị bằng nút có kiểm tra |
| Select bỏ luôn `orderId` | Không thể join hai nhánh cùng đơn | Giữ khóa tương quan đến điểm cuối cần dùng |
| Dùng `double` rồi ép `long` cho số tiền | Sai số hoặc cắt phần lẻ âm thầm | Dùng `BigDecimal` và `longValueExact` hoặc làm tròn có chủ ý |
| `Boolean.parseBoolean` cho mọi chuỗi | Dữ liệu sai có thể thành `false` | Kiểm tra tập ký tự hợp lệ trước khi chuyển |
| Rename hai trường thành một tên | Ghi đè hoặc mất dữ liệu | Phát hiện tên trùng, tách rõ thao tác hợp nhất |
| Chỉ so kiểu `String`/`long` | Bỏ sót đơn vị, schema và miền giá trị | Định nghĩa hợp đồng nghiệp vụ trên cổng |
| Bỏ bản ghi lỗi bằng `null` trong Flow | Vi phạm `onNext` và khó xử lý | Dùng `Result` hoặc nhánh lỗi/lọc có ngữ nghĩa rõ |
| Cast lỗi rồi retry vô hạn | Tồn đọng queue, lặp lỗi dữ liệu | Phân loại lỗi xác định và lỗi tạm thời |

## 13. Bài tập thực hành

**Bài 1 — Vẽ pipeline.** Nguồn có trường `user_id`, `age_text`, `created_at`, `debug_ip`. Đích cần `userId:String`, `age:int`, `createdAt:Instant`. Hãy liệt kê từng phép `select`, `rename`, `convert`, chỉ ra dữ liệu phải giữ lại và tình huống lỗi cần kiểm tra.

**Bài 2 — Nhận diện đổi kiểu mất thông tin.** Vì sao `long → int` và `BigDecimal → double` không nên được coi là chuyển đổi luôn an toàn? Chọn API hoặc kiểm tra phù hợp để từ chối giá trị không thể chuyển chính xác.

**Bài 3 — Thứ tự biến đổi.** Một pipeline nhận `price` là chuỗi, `tax` là chuỗi, `currency` là chuỗi. Nút sau cần `totalCents = (price+tax)` theo cùng đơn vị tiền. Điều gì xảy ra nếu select bỏ `tax` trước khi tính tổng? Cần đổi kiểu trước hay sau phép cộng?

**Bài 4 — Luồng liên tục.** Một processor chuyển `RawOrder` thành `CleanOrder` nhưng thỉnh thoảng gặp `total_usd="abc"`. Hãy chọn và mô tả một chính sách: dừng luồng bằng lỗi, gửi bản ghi sang nhánh lỗi, hoặc bỏ bản ghi không hợp lệ. Chính sách đó ảnh hưởng thế nào đến số phần tử đầu ra và backpressure?

**Bài 5 — Kiểm tra thay đổi schema.** Producer đổi `total_usd:String` thành `amountCents:long` nhưng vẫn phát dữ liệu qua cùng topic. Hãy đề xuất kế hoạch tương thích để các consumer phiên bản cũ không nhân hoặc chia sai đơn vị trong giai đoạn triển khai.

### Gợi ý đáp án

- **Bài 1:** Chọn `user_id`, `age_text`, `created_at`; đổi `user_id → userId`, `age_text → ageText`, `created_at → createdAt`; parse `ageText` thành `int`, `createdAt` thành `Instant` với định dạng/múi giờ tường minh. Kiểm tra thiếu trường, tuổi ngoài phạm vi, ngày sai định dạng, thiếu offset và bỏ `debug_ip`.
- **Bài 2:** `long` có thể vượt phạm vi `int`; dùng `Math.toIntExact`. `BigDecimal → double` có thể mất độ chính xác; giữ `BigDecimal` nếu cần giá trị thập phân chính xác, hoặc kiểm tra sai số và chấp nhận theo hợp đồng khi buộc phải chuyển.
- **Bài 3:** Select bỏ `tax` sẽ khiến không thể tính tổng đúng. Nên giữ cả `price` và `tax`, parse thành biểu diễn số chính xác và cộng theo đơn vị đã xác minh; tránh cộng chuỗi như `"10" + "2" → "102"`.
- **Bài 4:** Nếu phát `onError`, luồng kết thúc theo hợp đồng và downstream phải nhận trạng thái lỗi; nếu chuyển bản ghi sang nhánh lỗi hoặc lọc bỏ, luồng chính phát ít phần tử hơn, cần điều tiết demand và bộ đệm giữa các nhánh phù hợp.
- **Bài 5:** Định nghĩa schema/version và đơn vị mới một cách rõ ràng; tạm duy trì trường cũ hoặc đặt adapter theo phiên bản, kiểm thử cả producer mới với consumer cũ và ngược lại. Chỉ loại bỏ `total_usd` sau khi toàn bộ consumer đã chuyển đổi.

## 14. Tổng kết

**Select** quyết định trường nào được giữ lại, **rename** chuẩn hóa tên mà không thay đổi giá trị, còn **type conversion** thay đổi dạng biểu diễn và có thể cần validation, kiểm soát mất mát hoặc báo lỗi. Ghép nối các nút dataflow chỉ an toàn khi kiểu dữ liệu, schema, đơn vị, khóa tương quan và quy tắc kích hoạt thống nhất trên từng cổng.

Trong **DATAFLOW_PROGRAMMING**, ba phép biến đổi này thường xuất hiện ở ranh giới nguồn, tại các adapter và trước bước ghép luồng. Khi triển khai bằng `CompletableFuture` hoặc Reactive Streams, hãy giữ hợp đồng từng nút rõ ràng, bảo toàn danh tính bản ghi, xử lý lỗi chuyển đổi có chủ đích và kiểm soát backpressure trong pipeline liên tục. Những điều đó giúp dữ liệu đi qua đồ thị một cách đúng nghĩa, tái sử dụng được và thuận lợi khi mở rộng sang xử lý phân tán.
