# Tách dữ liệu đơn hàng khỏi lớp chứa hành vi xử lý

## Mục tiêu và sản phẩm của bài thực hành

Đây là bài thực hành thuộc chương **Bài thực hành** của module **DATA_ORIENTED_PROGRAMMING**. Ta chuyển một mô hình đơn hàng vừa giữ trạng thái vừa thực thi nghiệp vụ thành các lớp dữ liệu có hợp đồng rõ, hàm xử lý thuần và lớp điều phối side effect. Mục tiêu không phải cấm lập trình hướng đối tượng: mục tiêu là **tách biểu diễn dữ liệu khỏi những phép biến đổi**, hạn chế trạng thái thay đổi khó kiểm soát và tạo tiền đề cho đo hiệu năng, batch processing, bố trí bộ nhớ và khả năng thử AoS/SoA khi khối lượng dữ liệu đủ lớn.

Sau bài này, người học có thể:

- Phân tích một lớp **Order** cũ đang trộn dữ liệu, tính giá, lưu kho và gọi dịch vụ thanh toán.
- Chốt bất biến dữ liệu và hợp đồng tính tiền **trước khi tái cấu trúc**.
- Thiết kế **OrderData**, **OrderLine**, **PricingPolicy** và **PriceBreakdown** với Java 17 record, các bước kiểm tra đầu vào và khả năng quan sát kết quả.
- Viết một **hàm tính giá thuần (pure pricing function)**: cùng đơn hàng + cùng chính sách thì trả cùng kết quả, không gọi DB/HTTP, không thay đổi đơn hàng.
- Tránh nhầm **null, đơn hàng rỗng, 0, số tiền, đơn vị tiền, số lượng và phép làm tròn**; sử dụng phép toán nguyên có kiểm tra tràn.
- Đặt side effect ở **CheckoutService/application boundary** có cách xử lý lỗi, retry và idempotency rõ.
- Đưa dữ liệu từ mô hình cũ vào mô hình mới bằng **adapter**, đối chiếu kết quả trước/sau và di chuyển dần mà không làm hỏng khách hàng hiện tại.
- Thiết kế một biến thể xử lý theo **batch/SoA** và xác định khi nào phép chuyển layout đáng chi phí.
- Tự kiểm tra correctness, tính bất biến, các giá trị biên, concurrency và khả năng đo trước/sau.

**Đầu ra cần nộp** khi tự làm bài: hợp đồng dữ liệu, sơ đồ tách trách nhiệm, mã Java 17 chạy được, các kiểm tra đầu vào và kết quả, bảng đối chiếu với mô hình cũ, kế hoạch triển khai nhỏ có thể rollback và một nhận xét có bằng chứng về hiệu năng.

## 1. Tình huống: lớp Order làm quá nhiều việc

Giả sử một dịch vụ bán hàng phục vụ hai luồng:

1. Người dùng thêm mặt hàng, xem trước tổng tiền, xác nhận thanh toán.
2. Nhân viên tạo báo cáo tổng đơn hàng trong ngày từ hàng triệu dòng giao dịch.

Phiên bản đầu của dự án có một lớp **Order** vừa là container dữ liệu, vừa giữ quy tắc tính giá, vừa gọi các hệ thống khác.

### 1.1. Mã giả lập của lớp cũ

~~~java
// Đoạn minh họa thiết kế cũ, không phải file hoàn chỉnh để biên dịch.
public class LegacyOrder {
    private String orderId;
    private String customerId;
    private List<MutableLine> lines = new ArrayList<>();
    private double total;

    private OrderRepository repository;
    private PaymentGateway gateway;

    public void addLine(String sku, double unitPrice, int quantity) {
        lines.add(new MutableLine(sku, unitPrice, quantity));
        total = 0.0; // Vô hiệu cache bằng trạng thái mutable.
    }

    public double calculateTotal() {
        // Có thể đọc cấu hình giảm giá hiện tại hoặc thay đổi state.
        // Có thể dùng số thực cho tiền mà chưa có rounding contract.
        // Có thể gọi repository lấy dữ liệu thiếu.
        return total;
    }

    public void checkout() {
        double amount = calculateTotal();
        repository.save(this);
        gateway.charge(customerId, amount);
    }
}
~~~

Đoạn này cố tình rút gọn để bộc lộ vấn đề, **không phải baseline chính xác về nghiệp vụ** và không dùng để so trực tiếp thời gian với code mới.

Các trách nhiệm đang bị trộn:

| Nhóm | Trách nhiệm | Hệ quả khi đặt chung |
|---|---|---|
| Dữ liệu | Order ID, customer ID, các dòng hàng | Đối tượng mutable có nhiều đường sửa |
| Validation | Giá, số lượng, SKU | Có thể chỉ kiểm tra ở một vài lối vào |
| Pricing | Subtotal, giảm giá, thuế, phí vận chuyển | Khó gọi độc lập, có thể đọc global config |
| Persistence | Lưu order hoặc trạng thái | Unit test phải giả lập database |
| Payment | Gọi gateway ngoài tiến trình | Lỗi/retry và transaction bị trộn với phép tính |
| Cache | Trường total ghi lại và vô hiệu | Dễ trở thành dữ liệu lỗi thời |
| Reporting | Quét nhiều đơn hàng và tổng hợp | Có nguy cơ nạp cả object graph không cần thiết |

### 1.2. Tại sao đây là vấn đề với Data-Oriented Programming?

Trong **DATA_ORIENTED_PROGRAMMING**, ta muốn chỉ rõ phép xử lý cần cột/trường nào, giảm state ẩn và cho phép biểu diễn khác nhau theo nhu cầu.

Nếu mỗi phép cộng tổng giá phải:

- Tạo một **LegacyOrder** đầy đủ.
- Nạp repository/gateway vào đối tượng.
- Đọc hoặc sửa **total** như một cache.
- Gọi các hàm có thể có side effect.

thì việc dùng dữ liệu làm input cho batch, mô phỏng, benchmark hoặc một worker thuần trở nên khó khăn. Một vòng lặp xử lý **10 triệu dòng hàng** không cần có quyền gọi thanh toán.

### 1.3. Không đánh đồng cấu trúc OO với hiệu năng kém

Một lớp chứa dữ liệu và method không mặc nhiên sai hoặc chậm. Với đơn hàng nhỏ, một mô hình giàu hành vi có thể rất dễ hiểu. Lý do tái cấu trúc ở bài này là **đường xử lý cần tính toán lại nhiều lần, phải kiểm tra độc lập và có side effect dễ gây lỗi**.

Mọi kết luận “nhanh hơn” vẫn phải được đo trong điều kiện tương đương. Bản thân việc tách record và function không bảo đảm CPU, RAM hay throughput tốt hơn.

## 2. Phạm vi bài thực hành và giả định

Ta cố định một hợp đồng tính tiền tương đối nhỏ để có thể kiểm tra đầu-cuối. Đây là **bài toán giả định phục vụ học tập**, không phải quy định thuế, phí hoặc khuyến mại áp dụng cho một thị trường thực.

### 2.1. Dữ liệu một đơn hàng

~~~text
OrderData
  orderId: String
  customerId: String
  currency: "USD"
  lines: nonempty immutable List<OrderLine>

OrderLine
  sku: String
  unitPriceCents: long
  quantity: int
~~~

Trong bài học, chỉ hỗ trợ **USD với hai chữ số thập phân** và sử dụng **cent** làm đơn vị nguyên. Ví dụ **12.000 cents = 120 USD**. Không suy rằng mọi đồng tiền trên thế giới có hai chữ số lẻ; khi mở rộng sang VND/JPY hoặc đồng tiền khác, phải xác định đơn vị nhỏ nhất và chính sách rounding theo tiền tệ cụ thể.

**SKU** là một định danh mặt hàng theo hệ thống giả định. Hai dòng có cùng SKU có thể xuất hiện vì nghiệp vụ bài học không yêu cầu gộp dòng; nếu dự án thật quy định SKU duy nhất cho một đơn, cần thêm ràng buộc và kiểm thử.

### 2.2. Quy tắc pricing cố định

| Quy tắc | Hợp đồng |
|---|---|
| Giá đơn vị | Số nguyên dương tính bằng cents |
| Số lượng | Số nguyên lớn hơn 0 |
| Subtotal | Tổng unitPriceCents × quantity của mọi dòng |
| Giảm giá | Nếu subtotal ≥ 10.000 cents, giảm 10% subtotal |
| Rounding giảm giá | Làm tròn half-up đến cent gần nhất |
| Net | Subtotal − discount |
| Thuế minh họa | 8% của net, làm tròn half-up đến cent |
| Shipping | 1.500 cents nếu net < 15.000; miễn phí nếu net ≥ 15.000 |
| Total | Net + tax + shipping |
| Đơn hàng rỗng | Không hợp lệ trong bài học |
| Overflow | Từ chối qua các phép toán checked, không wrap số |

**Lưu ý:** 8% thuế và 1.500 cents phí vận chuyển là thông số ví dụ. Luật thuế thực có thể tính theo từng dòng, theo vị trí khách hàng, mã sản phẩm, phí vận chuyển và nhiều chế độ rounding. Không dùng code minh họa để lập hóa đơn thật khi chưa thay hợp đồng và kiểm chứng quy định địa phương.

### 2.3. Ví dụ có kết quả mong đợi

Đơn hàng A:

~~~text
SKU BOOK: unitPriceCents = 12000, quantity = 1
SKU PEN:  unitPriceCents =  3000, quantity = 2

Subtotal           = 12000 + 3000*2 = 18000
Discount (10%)     = 1800
Net                = 16200
Tax (8%)           = 1296
Shipping           = 0 (net >= 15000)
Total              = 17496 cents = 174.96 USD
~~~

Đơn hàng B:

~~~text
SKU ERASER: unitPriceCents = 1000, quantity = 2

Subtotal           = 2000
Discount           = 0 (chưa đạt ngưỡng 10000)
Net                = 2000
Tax (8%)           = 160
Shipping           = 1500
Total              = 3660 cents = 36.60 USD
~~~

Hai ví dụ này là **golden cases** để kiểm chứng refactor: nếu phiên bản mới cho kết quả khác mà không có thay đổi yêu cầu nghiệp vụ, chưa được coi là thành công.

## 3. Phác họa kiến trúc trước và sau

### 3.1. Trước khi tách

~~~text
             +-------------------+
UI/API ----> |  Mutable Order    |
             |-------------------|
             | id, customerId    |
             | mutable lines     |
             | cached total      |
             | addLine()         |
             | calculateTotal()  |
             | checkout()        |
             +----+----------+---+
                  |          |
                  v          v
               Database   Payment API
~~~

Một object có quá nhiều quyền, rất khó dùng trong một kernel không side effect. Nhiều nơi có thể sửa cùng một danh sách line hoặc cached total.

### 3.2. Sau khi tách

~~~text
            API / Application
                    |
           validate request
                    |
                    v
               OrderData
       immutable value + invariants
                    |
                    | input
                    v
         +----------------------+
         | OrderPricing.quote() |
         | Pure calculation     |
         +-----------+----------+
                     |
                     v
              PriceBreakdown
                immutable
                     |
          +----------+-----------+
          |                      |
          v                      v
     API preview             CheckoutService
                                  |
                          +-------+--------+
                          |                |
                          v                v
                       Order DB       Payment gateway
~~~

**OrderData không gọi DB, không ghi thanh toán, không sở hữu một cache tổng tiền.** OrderPricing không đọc clock, HTTP hoặc global config; mọi policy được đưa qua tham số.

### 3.3. Các hợp đồng tách biệt

| Thành phần | Input | Output | Có side effect? |
|---|---|---|---|
| Request adapter | JSON/DB row cũ | OrderData | Không trong converter thuần |
| OrderData constructor | Các giá trị đã nhận | Object dữ liệu hợp lệ | Không |
| OrderPricing.quote | OrderData + PricingPolicy | PriceBreakdown | Không |
| CheckoutService | Lệnh xác nhận và các ports | Receipt/result | Có, phải điều phối |
| Repository adapter | OrderId/snapshot | Storage state | Có I/O |
| Payment gateway adapter | Amount, idempotency key | Payment result | Có I/O |
| Batch builder | N OrderData | Bounded SoA/chunk | Thay đổi buffer do mình sở hữu |
| Analytics kernel | SoA read-only | Aggregate | Không nếu thiết kế thuần |

Một thiết kế tốt không cần số lượng class lớn. Điểm quan trọng là **trách nhiệm, bất biến và quyền thay đổi trạng thái**.

## 4. Phân tích ranh giới dữ liệu trước khi code

### 4.1. Giá và số lượng là dữ liệu, không phải phương thức thanh toán

Dòng hàng:

~~~text
OrderLine(sku="BOOK", unitPriceCents=12000, quantity=1)
~~~

không cần biết khách hàng có đủ tiền hay không, payment provider dùng SDK nào, hoặc giao dịch DB đã commit chưa. Những yếu tố ấy không thay đổi **giá trị dữ liệu của dòng hàng**.

### 4.2. Không ghi tổng tiền vào hai nguồn sự thật

Nếu mutable Order có cả:

~~~text
lines = [...]
total = 17496
~~~

thì thay lines mà quên tính lại total tạo ra hai sự thật mâu thuẫn. Bài học dùng **PriceBreakdown như một kết quả suy ra**.

Trong hệ thống thương mại thật, tổng tiền tại thời điểm checkout có thể phải được **đóng băng trong invoice/receipt có phiên bản policy** để phục vụ đối soát. Điều này khác với một cache mutable trong entity: một snapshot giao dịch đã được xác nhận có nguồn gốc, currency, version và lifecycle rõ.

### 4.3. Policy phải là một input rõ ràng

Hàm:

~~~text
quote(order) -> đọc DiscountSettings.global
~~~

không phải thuần theo OrderData vì cùng đơn hàng có thể ra kết quả khác khi cấu hình toàn cục thay đổi.

Hàm rõ hơn:

~~~text
quote(order, pricingPolicy) -> priceBreakdown
~~~

Nếu cần xét ngày hiệu lực hoặc loại khách hàng, thêm **policy revision/time context** vào input hoặc chọn policy trước khi gọi. Không tự gọi thời gian hiện tại trong hot kernel rồi coi kết quả sẽ tái lập.

### 4.4. Chỉ đưa dữ liệu thật sự cần vào kernel

Core pricing hiện chỉ cần:

~~~text
unitPriceCents
quantity
policy
~~~

Nó không cần:

~~~text
displayName, thumbnailUrl, productDescription,
paymentToken, customerEmail, shippingAddress
~~~

Khi đọc batch lớn, có thể chọn một **projection** chỉ gồm cột cần thiết. Đây là một điểm giao giữa thiết kế hợp đồng và tối ưu locality, nhưng không nhất thiết phải chuyển mọi đơn hàng trong API sang SoA.

## 5. Quy tắc xử lý số tiền và overflow

### 5.1. Vì sao không dùng double cho tiền?

Số thực nhị phân có thể không biểu diễn chính xác nhiều phân số thập phân. Ví dụ 0,1 và 0,2 không có biểu diễn nhị phân hữu hạn. Nếu làm tròn không được định nghĩa rõ, tổng/thuế dễ phát sinh sai lệch khi so hệ thống.

Bài này dùng **long cents** cho USD để phép cộng, nhân số lượng và kiểm tra bằng nhau có nghĩa rõ hơn. Các phép tính với phần trăm vẫn cần **rounding policy**.

### 5.2. Half-up trên tiền không âm

Với amountCents không âm và percent nguyên từ 0 đến 100:

\[
\operatorname{roundHalfUpPercent}(a,p)
=\left\lfloor\frac{a\times p + 50}{100}\right\rfloor.
\]

Ví dụ 10% của 10.005 cents = 1.000,5 cents, được làm tròn thành 1.001 cents.

Phép nhân và cộng cần được kiểm tra tràn trước khi chia:

~~~java
static long percentHalfUp(long cents, int percent) {
    if (cents < 0 || percent < 0 || percent > 100) {
        throw new IllegalArgumentException("Miền giá trị không hợp lệ");
    }
    long product = Math.multiplyExact(cents, (long) percent);
    return Math.addExact(product, 50L) / 100L;
}
~~~

Đây là quy tắc dành cho **số tiền không âm và phần trăm nguyên** trong bài thực hành. Với tiền có thể âm, nhiều mức thuế, tiền tệ khác, hoặc phép tính có intermediate vượt long, cần một quy tắc và kiểu số phù hợp hơn, ví dụ BigDecimal hoặc số nguyên scale lớn hơn với kiểm tra overflow.

### 5.3. Nhân và cộng có kiểm tra tràn

~~~java
long lineTotal = Math.multiplyExact(unitPriceCents, (long) quantity);
subtotal = Math.addExact(subtotal, lineTotal);
~~~

Nếu kết quả vượt miền **long**, Math.multiplyExact/Math.addExact ném **ArithmeticException**. Điều này tốt hơn để số âm bất ngờ do wrap-around.

Trong hệ thống thực, có thể bắt overflow ở adapter/application boundary và trả mã lỗi nghiệp vụ hoặc data-quality phù hợp. Không tự đổi số âm do overflow thành 0.

### 5.4. Đơn vị tiền trong API

Tránh API trả một trường **total** không có currency/scale. Ví dụ:

~~~json
{
  "currency": "USD",
  "totalCents": 17496
}
~~~

giải thích rõ hơn giá trị **17496** nghĩa là gì. Khi có nhiều currency, mô hình nên có trường currency hoặc kiểu Money đủ ràng buộc để không cộng nhầm USD với VND.

## 6. Thiết kế dữ liệu bất biến bằng Java 17 record

Java 17 có **record**, giúp khai báo cấu trúc giá trị và sinh constructor/accessors/equals/hashCode/toString. Nhưng record **không tự deep-immutable**: nếu chứa List mutable và giữ tham chiếu trực tiếp, trạng thái bên trong vẫn có thể thay đổi.

### 6.1. Bất biến của OrderLine

- SKU không được null, blank.
- unitPriceCents phải dương.
- quantity phải dương.

### 6.2. Bất biến của OrderData

- orderId, customerId không null/blank.
- Currency là **USD** trong phạm vi ví dụ.
- lines không null và không rỗng.
- lines được **defensive copy**, không giữ mutable List của caller.
- Không có phần tử null.

### 6.3. Bất biến của PricingPolicy

- Ngưỡng subtotal để giảm giá không âm.
- Discount/tax percent từ 0 tới 100.
- Shipping fee và ngưỡng miễn phí không âm.
- Policy là giá trị bất biến, không tự đọc cài đặt bên ngoài.

### 6.4. Tại sao record không thay cho domain validation?

Nếu chỉ viết:

~~~java
record OrderLine(String sku, long unitPriceCents, int quantity) {}
~~~

thì Java vẫn cho phép:

~~~text
OrderLine(null, -100, 0)
~~~

Để hợp đồng dữ liệu rõ ràng, cần validation trong constructor hoặc factory. Khi có nhiều đường nạp JSON/DB/CSV, tất cả nên đi qua cùng hợp đồng, thay vì chỉ kiểm tra ở controller.

## 7. Bài thực hành chính: chương trình Java 17 hoàn chỉnh

Hãy lưu toàn bộ ví dụ sau vào file **OrderSeparationLab.java** trong một thư mục thực hành riêng do người học quản lý. Mã sử dụng các API tiêu chuẩn có trong Java 17 và không yêu cầu ORM, Spring, Maven hay một backend thật.

### 7.1. Toàn bộ mã nguồn

~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;

public final class OrderSeparationLab {
    private OrderSeparationLab() {}

    public record OrderLine(
        String sku,
        long unitPriceCents,
        int quantity
    ) {
        public OrderLine {
            Objects.requireNonNull(sku, "sku");
            if (sku.isBlank()) {
                throw new IllegalArgumentException("sku không được rỗng");
            }
            if (unitPriceCents <= 0) {
                throw new IllegalArgumentException(
                    "unitPriceCents phải dương"
                );
            }
            if (quantity <= 0) {
                throw new IllegalArgumentException(
                    "quantity phải dương"
                );
            }
        }
    }

    public record OrderData(
        String orderId,
        String customerId,
        String currency,
        List<OrderLine> lines
    ) {
        public OrderData {
            requireNonBlank(orderId, "orderId");
            requireNonBlank(customerId, "customerId");
            if (!"USD".equals(currency)) {
                throw new IllegalArgumentException(
                    "Ví dụ này chỉ hỗ trợ currency USD"
                );
            }
            Objects.requireNonNull(lines, "lines");
            lines = List.copyOf(lines); // Copy và từ chối phần tử null.
            if (lines.isEmpty()) {
                throw new IllegalArgumentException(
                    "Đơn hàng phải có ít nhất một dòng"
                );
            }
        }
    }

    public record PricingPolicy(
        String currency,
        long discountThresholdCents,
        int discountPercent,
        int taxPercent,
        long shippingFeeCents,
        long freeShippingAtCents
    ) {
        public PricingPolicy {
            if (!"USD".equals(currency)) {
                throw new IllegalArgumentException(
                    "Ví dụ này chỉ hỗ trợ currency USD"
                );
            }
            if (discountThresholdCents < 0) {
                throw new IllegalArgumentException(
                    "discountThresholdCents phải không âm"
                );
            }
            if (discountPercent < 0 || discountPercent > 100) {
                throw new IllegalArgumentException(
                    "discountPercent ngoài [0, 100]"
                );
            }
            if (taxPercent < 0 || taxPercent > 100) {
                throw new IllegalArgumentException(
                    "taxPercent ngoài [0, 100]"
                );
            }
            if (shippingFeeCents < 0 || freeShippingAtCents < 0) {
                throw new IllegalArgumentException(
                    "Phí/ngưỡng vận chuyển không được âm"
                );
            }
        }
    }

    public record PriceBreakdown(
        long subtotalCents,
        long discountCents,
        long netCents,
        long taxCents,
        long shippingCents,
        long totalCents
    ) {
        public PriceBreakdown {
            if (subtotalCents < 0 || discountCents < 0 ||
                netCents < 0 || taxCents < 0 ||
                shippingCents < 0 || totalCents < 0) {
                throw new IllegalArgumentException(
                    "Các thành phần giá không được âm"
                );
            }
            if (discountCents > subtotalCents ||
                Math.subtractExact(subtotalCents, discountCents)
                    != netCents) {
                throw new IllegalArgumentException(
                    "Subtotal/discount/net không khớp"
                );
            }
            long expectedTotal = Math.addExact(
                Math.addExact(netCents, taxCents),
                shippingCents
            );
            if (expectedTotal != totalCents) {
                throw new IllegalArgumentException(
                    "Net/tax/shipping/total không khớp"
                );
            }
        }
    }

    private static void requireNonBlank(String s, String field) {
        if (s == null || s.isBlank()) {
            throw new IllegalArgumentException(field + " rỗng");
        }
    }

    public static final class OrderPricing {
        private OrderPricing() {}

        private static long percentageHalfUp(
            long nonnegativeCents,
            int percentage
        ) {
            if (nonnegativeCents < 0 ||
                percentage < 0 || percentage > 100) {
                throw new IllegalArgumentException(
                    "Tham số phần trăm không hợp lệ"
                );
            }
            long scaled = Math.multiplyExact(
                nonnegativeCents, (long) percentage
            );
            return Math.addExact(scaled, 50L) / 100L;
        }

        // PURE: cùng order và policy -> cùng breakdown hoặc cùng lỗi.
        public static PriceBreakdown quote(
            OrderData order,
            PricingPolicy policy
        ) {
            Objects.requireNonNull(order, "order");
            Objects.requireNonNull(policy, "policy");
            if (!order.currency().equals(policy.currency())) {
                throw new IllegalArgumentException(
                    "Currency giữa order và policy không khớp"
                );
            }

            long subtotal = 0L;
            for (OrderLine line : order.lines()) {
                long lineTotal = Math.multiplyExact(
                    line.unitPriceCents(), (long) line.quantity()
                );
                subtotal = Math.addExact(subtotal, lineTotal);
            }

            long discount = subtotal >= policy.discountThresholdCents()
                ? percentageHalfUp(subtotal, policy.discountPercent())
                : 0L;

            long net = Math.subtractExact(subtotal, discount);
            long tax = percentageHalfUp(net, policy.taxPercent());
            long shipping = net >= policy.freeShippingAtCents()
                ? 0L
                : policy.shippingFeeCents();
            long total = Math.addExact(
                Math.addExact(net, tax),
                shipping
            );

            return new PriceBreakdown(
                subtotal, discount, net, tax, shipping, total
            );
        }
    }

    private static void require(
        boolean condition,
        String message
    ) {
        if (!condition) {
            throw new AssertionError(message);
        }
    }

    private static void expectInvalid(Runnable action) {
        try {
            action.run();
        } catch (IllegalArgumentException expected) {
            return;
        }
        throw new AssertionError("Đáng lẽ phải từ chối input sai");
    }

    private static void expectOverflow(Runnable action) {
        try {
            action.run();
        } catch (ArithmeticException expected) {
            return;
        }
        throw new AssertionError("Đáng lẽ phải phát hiện overflow");
    }

    public static void main(String[] args) {
        PricingPolicy policy = new PricingPolicy(
            "USD",
            10_000L, // Giảm 10% khi subtotal >= 100 USD.
            10,
            8,       // Thuế minh họa: 8% của net.
            1_500L,  // Shipping: 15 USD.
            15_000L  // Miễn phí shipping nếu net >= 150 USD.
        );

        OrderData orderA = new OrderData(
            "O-001", "C-001", "USD",
            List.of(
                new OrderLine("BOOK", 12_000L, 1),
                new OrderLine("PEN", 3_000L, 2)
            )
        );
        PriceBreakdown a = OrderPricing.quote(orderA, policy);

        require(a.subtotalCents() == 18_000L, "Subtotal A sai");
        require(a.discountCents() == 1_800L, "Discount A sai");
        require(a.netCents() == 16_200L, "Net A sai");
        require(a.taxCents() == 1_296L, "Tax A sai");
        require(a.shippingCents() == 0L, "Shipping A sai");
        require(a.totalCents() == 17_496L, "Total A sai");

        OrderData orderB = new OrderData(
            "O-002", "C-002", "USD",
            List.of(new OrderLine("ERASER", 1_000L, 2))
        );
        PriceBreakdown b = OrderPricing.quote(orderB, policy);
        require(b.subtotalCents() == 2_000L, "Subtotal B sai");
        require(b.discountCents() == 0L, "Discount B sai");
        require(b.taxCents() == 160L, "Tax B sai");
        require(b.shippingCents() == 1_500L, "Shipping B sai");
        require(b.totalCents() == 3_660L, "Total B sai");

        // Round-half-up khi 10% của 10005 cents bằng 1000,5 cents.
        OrderData roundingCase = new OrderData(
            "O-003", "C-003", "USD",
            List.of(new OrderLine("BOOKLET", 10_005L, 1))
        );
        PriceBreakdown c = OrderPricing.quote(roundingCase, policy);
        require(c.discountCents() == 1_001L, "Rounding sai");
        require(c.netCents() == 9_004L, "Net rounding sai");
        require(c.taxCents() == 720L, "Tax rounding sai");
        require(c.shippingCents() == 1_500L, "Shipping sai");
        require(c.totalCents() == 11_224L, "Total rounding sai");

        // Pure operation: không mutate order hay policy.
        require(
            OrderPricing.quote(orderA, policy).equals(a),
            "Cùng input phải cho cùng kết quả"
        );

        // Defensive copy: không giữ List mutable của caller.
        ArrayList<OrderLine> callerLines = new ArrayList<>();
        callerLines.add(new OrderLine("EXTRA", 500L, 1));
        OrderData detached = new OrderData(
            "O-004", "C-004", "USD", callerLines
        );
        callerLines.clear();
        require(detached.lines().size() == 1, "Alias ngoài đã sửa order");
        try {
            detached.lines().clear();
            throw new AssertionError("Danh sách phải không sửa được");
        } catch (UnsupportedOperationException expected) {
            // Bảo vệ qua List.copyOf.
        }

        expectInvalid(() -> new OrderLine("", 100L, 1));
        expectInvalid(() -> new OrderLine("SKU", -1L, 1));
        expectInvalid(() -> new OrderLine("SKU", 100L, 0));
        expectInvalid(() -> new OrderData(
            "O-005", "C-005", "USD", List.of()
        ));
        expectInvalid(() -> new PricingPolicy(
            "USD", 10_000L, 101, 8, 1_500L, 15_000L
        ));

        OrderData veryLarge = new OrderData(
            "O-006", "C-006", "USD",
            List.of(new OrderLine("BIG", Long.MAX_VALUE, 2))
        );
        expectOverflow(() -> OrderPricing.quote(veryLarge, policy));

        System.out.println("Order A = " + a);
        System.out.println("Order B = " + b);
        System.out.println("Rounding case = " + c);
        System.out.println("All order separation checks passed");
    }
}
~~~

### 7.2. Cách chạy

Trong thư mục có tệp:

~~~text
javac OrderSeparationLab.java
java OrderSeparationLab
~~~

Khi JDK 17 hoạt động đúng, chương trình phải in breakdown của ba trường hợp và dòng cuối:

~~~text
All order separation checks passed
~~~

Đây là hướng dẫn người học tự chạy trên môi trường Java 17; **việc biên soạn bài này không bao gồm thực thi hay chứng nhận build**. Để đưa vào dự án thật, cần test compilation và test suite tương ứng.

### 7.3. Điều gì đã được tách?

**OrderLine/OrderData:** giữ dữ liệu, kiểm tra bất biến; không biết giá cuối cùng và không gọi external service.

**PricingPolicy:** dữ liệu cấu hình nghiệp vụ được truyền vào, không phải singleton global mutable.

**OrderPricing.quote:** phép biến đổi deterministic trên dữ liệu đầu vào hợp lệ; không đụng database, payment hoặc console.

**PriceBreakdown:** kết quả suy ra, tự kiểm tra các quan hệ subtotal/discount/net/tax/shipping/total.

**main:** harness minh họa các phép kiểm tra; không phải nơi đặt logic pricing của service production.

### 7.4. Vì sao PriceBreakdown vẫn có validation?

Một caller có thể tự tạo **PriceBreakdown** mà không qua **OrderPricing**. Nếu PriceBreakdown là giá trị public, constructor validation giữ tối thiểu các quan hệ số học:

\[
net=subtotal-discount
\]

\[
total=net+tax+shipping.
\]

Nó **chưa** chứng minh thuế và discount phù hợp policy; việc đó thuộc tính toán pricing hoặc các kiểm tra có đủ input. Với hóa đơn thật, nên kèm currency và policy/tax revision vào snapshot đã được xác nhận.

### 7.5. Tại sao OrderData vẫn không deep-copy mọi thứ?

**OrderLine** là record chứa String, long và int. String không sửa được qua API thông thường và các primitive không alias mutable object, nên List.copyOf giúp tập các dòng đủ an toàn cho hợp đồng mẫu.

Nếu một dòng hàng chứa **List<MutableOption>**, chỉ List.copyOf ở mức ngoài **không deep-copy các option**. Khi mở rộng data model, phải xác định ownership của từng tầng.

### 7.6. Không dùng tính thuần làm lý do bỏ kiểm tra

Hàm thuần vẫn có thể tính sai nếu số lượng âm, currency không khớp hoặc overflow. Tách side effects không thay cho validation; sự thuần khiết giúp **kiểm thử điều kiện đầu vào và đầu ra** dễ hơn.

## 8. Thử nghiệm trực tiếp: thay đổi đầu vào và dự đoán đầu ra

Trước khi sửa code, hãy tự tính kết quả mong đợi:

| Tình huống | Subtotal | Discount | Net | Tax | Shipping | Total |
|---|---:|---:|---:|---:|---:|---:|
| Một dòng 1.000 × 2 | 2.000 | 0 | 2.000 | 160 | 1.500 | 3.660 |
| Một dòng 10.000 × 1 | 10.000 | 1.000 | 9.000 | 720 | 1.500 | 11.220 |
| Một dòng 15.000 × 1 | 15.000 | 1.500 | 13.500 | 1.080 | 1.500 | 16.080 |
| Hai dòng 12.000 + 3.000 × 2 | 18.000 | 1.800 | 16.200 | 1.296 | 0 | 17.496 |
| Một dòng 10.005 × 1 | 10.005 | 1.001 | 9.004 | 720 | 1.500 | 11.224 |
| Một dòng 20.000 × 1 | 20.000 | 2.000 | 18.000 | 1.440 | 0 | 19.440 |

Tất cả số trong bảng là **cents theo chính sách ví dụ**, không phải đô la.

### 8.1. Ranh giới giảm giá

Với subtotal **9.999**, không được giảm giá; với subtotal **10.000**, được giảm 10%. Một điều kiện so sánh sai **>** thay vì **>=** sẽ làm hỏng đúng ranh giới này.

### 8.2. Ranh giới miễn phí vận chuyển

Quy tắc dựa trên **net sau giảm giá**, không dựa trên subtotal. Với subtotal 15.000 và discount 1.500, net 13.500 nên **vẫn trả shipping**. Đây là một case quan trọng để phát hiện thứ tự phép tính bị đổi.

### 8.3. Rounding trước hay sau aggregate

Chính sách bài này làm tròn **sau khi tính tổng subtotal của đơn**. Nếu làm tròn discount/thuế cho từng dòng trước rồi cộng, kết quả có thể khác vài cents. Hai cách đều có thể xuất hiện trong hệ thống thật nhưng phải được chọn theo hợp đồng, không tự hoán đổi khi refactor.

### 8.4. Giá 0 và hàng tặng

Trong bài này **unitPriceCents > 0**, nên sản phẩm miễn phí không hợp lệ. Nếu hệ thống có quà tặng giá 0, hãy sửa rõ hợp đồng và các test, không lách bằng đặt giá 1 cent rồi tạo discount tùy tiện.

### 8.5. Quy tắc số lượng tối đa

Ví dụ chỉ chặn quantity <=0, chưa chặn một số lượng phi lý như 2.147.483.647. Production có thể cần **maximum line quantity/order amount** theo nghiệp vụ, chống lạm dụng và giới hạn memory/CPU. Checked arithmetic chỉ chặn overflow, không tự chứng minh order hợp lý về thương mại.

## 9. Tách lớp xử lý khỏi nơi dữ liệu được lưu

Trong dự án thực, dữ liệu có thể đến từ:

- Một request HTTP JSON.
- Một row SQL và các dòng chi tiết từ bảng OrderLines.
- Một event được gửi từ hệ thống khác.
- Một file CSV/Parquet phục vụ phân tích.
- Một lớp LegacyOrder do phiên bản cũ cung cấp.

Những nguồn này không nên buộc **OrderPricing** phải import REST framework, Hibernate/JPA entity hoặc JSON serializer.

### 9.1. Đường đi khuyến nghị

~~~text
External source
      |
      v
Source adapter:
  parse, validate schema/version,
  map unit and null
      |
      v
OrderData (canonical)
      |
      v
OrderPricing.quote()
      |
      v
PriceBreakdown
      |
      v
Output adapter:
  HTTP response / stored invoice / report
~~~

**Adapter** phụ trách chuyển đổi representations. **Pricing** phụ trách nghiệp vụ có thể xác định từ input. **Application service** phụ trách I/O, quyền truy cập, giao dịch và side effects.

### 9.2. Entity ORM không phải DTO tùy ý

Trong JPA/Hibernate, một entity có thể có lifecycle, lazy loading, dirty checking và quan hệ được quản lý. Nếu core nhận trực tiếp một entity:

~~~text
quote(ManagedOrderEntity entity)
~~~

thì việc đọc **entity.getLines()** có thể kích hoạt truy vấn ngoài ý muốn, hoặc collection thay đổi trong transaction.

Một adapter có thể chiếu entity thành dữ liệu có kiểu, có vòng đời riêng:

~~~text
OrderEntity + LineEntity
       |
       v
OrderData(List<OrderLine>)
       |
       v
OrderPricing.quote
~~~

Không nên nạp toàn bộ object graph chỉ để tính một tổng. Với tập lớn, thử query projection chỉ lấy orderId, sku, quantity và giá đã được chốt.

### 9.3. Giá lịch sử không phải giá catalog hôm nay

Nếu LegacyOrder chỉ giữ SKU và số lượng nhưng không giữ unitPrice tại thời điểm chốt đơn, adapter không thể tùy tiện lấy **giá catalog hiện tại** rồi tự nhận kết quả tương đương.

Đây là vấn đề thiếu thông tin:

~~~text
Legacy: SKU A, quantity 2
Current catalog: 40 USD
Historical order price: 35 USD (không được lưu)
~~~

Một chuyển đổi đúng cần nguồn giá có thời điểm/version, hoặc phải đánh dấu dữ liệu không thể khôi phục chính xác. Không bịa giá lịch sử để migration đi qua.

## 10. Viết adapter cho dữ liệu đơn hàng cũ

Ví dụ hệ cũ lưu giá dưới dạng **chuỗi thập phân USD**, còn core mới nhận **cent nguyên**.

~~~text
LegacyLineRow:
  sku = "BOOK"
  priceUsd = "120.00"
  quantity = 1

OrderLine:
  sku = "BOOK"
  unitPriceCents = 12000
  quantity = 1
~~~

### 10.1. Một adapter Java 17 minh họa

Đoạn sau có thể lưu vào **LegacyOrderAdapter.java** và dùng cùng file **OrderSeparationLab.java** của phần 7 trong cùng thư mục. Chạy được khi đã biên dịch cả hai file. Ví dụ này chỉ ánh xạ một schema giả định, không đọc database thật.

~~~java
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;

public final class LegacyOrderAdapter {
    private LegacyOrderAdapter() {}

    public record LegacyLineRow(
        String sku,
        String priceUsd,
        int quantity
    ) {}

    public record LegacyOrderRow(
        String orderNumber,
        String customerRef,
        List<LegacyLineRow> rows
    ) {}

    private static long parseUsdCents(String raw) {
        Objects.requireNonNull(raw, "priceUsd");
        // Chỉ chấp nhận số có nhiều nhất 2 chữ số thập phân
        // mà không cần rounding.
        BigDecimal decimal = new BigDecimal(raw);
        BigDecimal cents = decimal
            .setScale(2, RoundingMode.UNNECESSARY)
            .movePointRight(2);
        return cents.longValueExact();
    }

    public static OrderSeparationLab.OrderData decode(
        LegacyOrderRow source
    ) {
        Objects.requireNonNull(source, "source");
        Objects.requireNonNull(source.rows(), "rows");

        ArrayList<OrderSeparationLab.OrderLine> lines =
            new ArrayList<>(source.rows().size());

        for (LegacyLineRow row : source.rows()) {
            Objects.requireNonNull(row, "legacy row");
            long priceCents = parseUsdCents(row.priceUsd());
            lines.add(new OrderSeparationLab.OrderLine(
                row.sku(), priceCents, row.quantity()
            ));
        }

        return new OrderSeparationLab.OrderData(
            source.orderNumber(),
            source.customerRef(),
            "USD",
            lines
        );
    }

    public static void main(String[] args) {
        LegacyOrderRow legacy = new LegacyOrderRow(
            "O-001", "C-001",
            List.of(
                new LegacyLineRow("BOOK", "120.00", 1),
                new LegacyLineRow("PEN", "30.00", 2)
            )
        );

        OrderSeparationLab.OrderData order = decode(legacy);
        OrderSeparationLab.PricingPolicy policy =
            new OrderSeparationLab.PricingPolicy(
                "USD", 10_000L, 10, 8, 1_500L, 15_000L
            );

        long result = OrderSeparationLab.OrderPricing
            .quote(order, policy)
            .totalCents();

        if (result != 17_496L) {
            throw new AssertionError("Legacy conversion sai");
        }
        System.out.println("Legacy conversion verified");
    }
}
~~~

Trong một thư mục thực hành chứa hai tệp:

~~~text
javac OrderSeparationLab.java LegacyOrderAdapter.java
java LegacyOrderAdapter
~~~

Kết quả logic mong đợi:

~~~text
Legacy conversion verified
~~~

### 10.2. Chính sách parsing cần được xác nhận

BigDecimal tránh những sai số nhị phân khi chuyển chuỗi thập phân thành cent. Nhưng adapter trên **cho phép một số biểu diễn mà nguồn thực có thể không cho phép**, ví dụ dấu cộng hoặc số dạng exponent; điều này phụ thuộc hành vi BigDecimal parser.

Nếu schema cũ chỉ cho phép dạng **digits.decimals** nghiêm ngặt, cần kiểm tra cú pháp trước khi gọi BigDecimal. Ngoài ra:

- Giới hạn chiều dài chuỗi input.
- Kiểm tra số thập phân theo quy tắc nguồn.
- Phân biệt missing/null với giá trị 0.
- Không tự trim hoặc đổi dấu phân cách nếu chưa có hợp đồng.
- Dùng trường currency từ nguồn nếu schema thật có nhiều tiền tệ.

Một converter phải phản ánh **hợp đồng dữ liệu thật**, không chỉ chạy được trên một fixture đẹp.

### 10.3. Adapter là nơi chịu lỗi dữ liệu cũ

Khi giá cũ là:

~~~text
"120.00"  -> 12000 cents
"120.001" -> không thể biểu diễn chính xác bằng cents, reject
"abc"     -> không phải số, reject
null      -> thiếu giá, reject theo bài học
"-2.00"  -> số âm, bị OrderLine từ chối
~~~

Không gọi:

~~~java
double parsed = Double.parseDouble(raw);
long cents = (long) (parsed * 100);
~~~

rồi coi đó là conversion lossless. Việc cắt số, overflow và precision cần chính sách rõ.

### 10.4. Parser và logic nghiệp vụ không nên chồng lấn

Nếu adapter vừa parse tiền vừa quyết định giảm giá:

~~~text
decodeLegacy() -> tự giảm 10% -> tạo OrderData đã bị sửa giá
~~~

thì OrderPricing sau đó có thể giảm giá **lần thứ hai**. Hãy để adapter giữ giá trị lịch sử theo định nghĩa nguồn, còn pricing policy quyết định rule. Nếu legacy đã ghi discount của giao dịch quá khứ, nên có **historical price snapshot** riêng, không tính lại như order preview mới.

### 10.5. Tương thích với kết quả của hệ cũ

Giả sử hệ cũ làm tròn theo **double** và mức tiền khác hợp đồng mới:

- Đầu tiên phải mô tả chính xác **hành vi cũ**, kể cả lỗi đã biết.
- Phân loại những khác biệt là **bug fix có chủ đích** hay **regression**.
- Không âm thầm thay dữ liệu hóa đơn lịch sử đã chốt bằng số mới.
- Khi cần chuyển giữa các phiên bản API, dùng adapter/policy revision tương ứng.

**Tương đương nghiệp vụ** cần được định nghĩa, không phải luôn đồng nhất từng byte.

## 11. Lớp ứng dụng xử lý checkout, không phải OrderData

Với thiết kế mới, **OrderData** không có phương thức gọi payment gateway. Nhưng người dùng vẫn cần checkout. Side effects phải có chủ sở hữu:

~~~text
CheckoutCommand
    |
    v
Application / CheckoutService
    |
    +--> authorize customer
    +--> load immutable order snapshot and revision
    +--> select pinned pricing policy
    +--> OrderPricing.quote()  [pure]
    +--> create persisted payment intent
    +--> charge gateway with idempotency key
    +--> reconcile gateway result
    +--> persist confirmed/failed state
    +--> publish events via outbox if needed
~~~

### 11.1. Không gọi payment ngay trong quote

API **/orders/O-001/preview** có thể bị gọi hàng chục lần khi người dùng thay đổi giỏ hàng. Mỗi lần preview chỉ được **tính và trả giá**, không có quyền thực hiện thanh toán.

Ngược lại, **/checkout** là một command có side effects và cần cơ chế idempotency, authorization, trạng thái hóa đơn và xử lý retry.

### 11.2. Một interface mô tả ranh giới

~~~java
// Các interface phác họa thiết kế, không phải file chạy độc lập.
interface OrderStore {
    VersionedOrder load(String orderId);
    void savePaymentIntent(
        String orderId, long expectedRevision,
        String paymentIntentId, long quotedCents
    );
    void markPaid(String paymentIntentId, String providerReceiptId);
}

interface PaymentPort {
    PaymentResult charge(
        String paymentIntentId,
        String customerId,
        long amountCents,
        String currency
    );
}
~~~

**VersionedOrder** và **PaymentResult** là những kiểu miền cần định nghĩa riêng trong dự án thật. Chúng được để ở dạng sơ đồ interface để nhấn mạnh ranh giới, không phải cam kết một hệ thống giao dịch có thể được triển khai an toàn chỉ với vài phương thức trên.

### 11.3. Vì sao cần trạng thái thanh toán?

Một mô hình tối thiểu:

~~~text
DRAFT
   |
   v
PENDING_PAYMENT
   |           |
   v           v
 PAID        FAILED
~~~

Với timeout hoặc callback đến muộn, trạng thái có thể ở **UNKNOWN/RECONCILING** thay vì tự xem là FAILED. Gateway có thể đã trừ tiền dù client chưa nhận response.

Không gọi lại charge với một **idempotency key mới** chỉ vì network timeout; cần tra cứu/retry theo hợp đồng của provider để tránh thu tiền hai lần.

### 11.4. Không giả định transaction DB bao trùm gateway

~~~text
Database commit -> HTTP payment -> Database commit
~~~

là nhiều tác vụ không nằm trong một local transaction đơn giản. Một DB transaction không tự rollback được thanh toán đã thành công ở provider ngoài.

Vì vậy checkout phải có:

- Một **stable paymentIntentId/idempotency key**.
- Version/revision của order và price quote.
- State machine và phương án reconcile.
- Phân biệt retry request với lệnh thanh toán mới.
- Phương án compensation/refund khi nghiệp vụ yêu cầu.
- Audit trail của các chuyển trạng thái.

Mục tiêu tách dữ liệu khỏi xử lý **không phải giấu side effect**, mà là đặt nó ở vị trí có thể kiểm soát.

### 11.5. Đừng tái định giá một hóa đơn đã thanh toán bằng policy hiện tại

Policy có thể đổi từ discount 10% sang 5% vào tháng sau. Một receipt đã chốt phải giữ **số tiền và policy revision tại thời điểm giao dịch**, không gọi lại OrderPricing với cấu hình mới rồi sửa lịch sử.

Một thiết kế hợp lý phân biệt:

~~~text
OrderData / draft snapshot
PricingPolicy / revision
PriceBreakdown / price quote
ConfirmedInvoice / immutable payment snapshot
~~~

Các dữ liệu này có vòng đời và mục đích khác nhau; không tạo một field **total** mutable chung cho tất cả.

### 11.6. Authorization vẫn cần ở application boundary

OrderData là một giá trị thuần, nhưng điều đó không cho phép bất kỳ người dùng nào đọc đơn hàng của khách khác. CheckoutService phải kiểm tra **caller, tenant, order ownership** và các điều kiện giao dịch trước khi đọc/ghi.

Một kernel giá thuần không nên gánh logic phân quyền theo session, nhưng adapter/application không được bỏ qua phần đó.

## 12. Tách dữ liệu khỏi hành vi không có nghĩa bỏ hết method trên record

Trong bài thực hành, record chủ yếu chứa dữ liệu và constructor validation. Tuy nhiên:

- Một method **display()** đơn giản hoặc accessor suy ra từ field có thể hợp lý nếu không làm mờ boundaries.
- Một **value object Money** có method cộng/trừ checked cũng có thể dễ hiểu.
- Pure domain behavior có thể được viết dưới dạng method trên immutable object nếu hợp đồng vẫn rõ.

Điều cốt lõi là:

~~~text
Data representation có thể được hiểu và kiểm tra độc lập
Processing nhận dữ liệu đầu vào/đầu ra rõ
Side effects có boundary và state transition tường minh
~~~

Không cần biến tất cả chương trình thành hàng nghìn hàm static. **Data-Oriented Programming là lựa chọn thiết kế theo phép xử lý**, không phải bảng cấm syntax của OO.

## 13. Tính bất biến, ownership và đa luồng

### 13.1. OrderData là value snapshot

Với Java record + immutable elements + List.copyOf:

~~~text
OrderData snapshot R
  lines[0] = immutable OrderLine
  lines[1] = immutable OrderLine
~~~

Nhiều reader có thể đọc **cùng snapshot** mà không phải đồng bộ để bảo vệ việc sửa List (vì không có đường sửa hợp lệ từ data model này).

Điều này không bảo đảm những đối tượng bên ngoài như database, payment result hoặc session đều thread-safe. Nó chỉ giới hạn phạm vi đối tượng dữ liệu được chia sẻ.

### 13.2. Muốn thay đổi giỏ hàng thì tạo giá trị mới

~~~java
// Đoạn minh họa nằm trong ngữ cảnh có OrderData old và OrderLine extra.
ArrayList<OrderSeparationLab.OrderLine> changed =
    new ArrayList<>(old.lines());
changed.add(extra);
OrderSeparationLab.OrderData updated =
    new OrderSeparationLab.OrderData(
        old.orderId(), old.customerId(), old.currency(), changed
    );
~~~

Đây là **copy-on-update** ở mức danh sách cho một bản snapshot nhỏ, không phải cách bắt buộc để cập nhật hàng triệu dòng với hiệu năng tối ưu.

### 13.3. Tránh mất cập nhật

Hai request cùng đọc order revision 10 rồi tạo revision 11 khác nhau:

~~~text
Request A: thêm BOOK
Request B: thêm PEN
~~~

Nếu cả hai cùng ghi đè phiên bản cũ mà không kiểm tra revision, một thay đổi có thể bị mất.

Giải pháp có thể là **optimistic concurrency** với expected revision/CAS, lock/transaction hoặc command reducer có thứ tự. Tính bất biến trong RAM không tự giải quyết lost update ở database.

### 13.4. Bất biến và chi phí copy

Một đơn hàng có vài dòng rất thích hợp để tạo snapshot nhỏ. Một batch hàng triệu dòng không nên bị copy toàn bộ chỉ vì một record thay đổi; có thể chọn:

- Bounded chunks.
- Persistent collections phù hợp.
- Copy-on-write theo partition.
- Mutable buffers có owner duy nhất trong pha xây, rồi publish read-only snapshot.

Quyết định phụ thuộc tần suất cập nhật, số reader, memory budget và khả năng bảo trì.

### 13.5. Read-only view không tự là snapshot

Nếu một worker lấy view không cho gọi **set** nhưng mảng backing vẫn đang được producer cập nhật, dữ liệu có thể thay đổi trong lúc worker đọc.

**Quyền sở hữu/lifetime** quan trọng hơn tên API **unmodifiable**. Với worker bất đồng bộ, không trả buffer vào pool trước khi consumer hoàn thành.

## 14. Bộ kiểm thử sau khi tách dữ liệu

Một refactor thành công phải giữ được kết quả đã cam kết. Việc code biên dịch không đủ để chứng minh điều đó. Hãy chia test thành bốn tầng.

### 14.1. Kiểm tra bất biến constructor

| Đối tượng | Đầu vào | Kết quả kỳ vọng |
|---|---|---|
| OrderLine | SKU null/blank | Reject |
| OrderLine | unitPriceCents = 0 | Reject theo bài học |
| OrderLine | unitPriceCents âm | Reject |
| OrderLine | quantity = 0/âm | Reject |
| OrderData | orderId hoặc customerId blank | Reject |
| OrderData | currency khác USD | Reject theo phạm vi ví dụ |
| OrderData | lines null | Reject |
| OrderData | lines rỗng | Reject |
| OrderData | List chứa null | Reject |
| OrderData | Caller sửa List sau khi tạo | Object không đổi |
| PricingPolicy | discount/tax ngoài [0,100] | Reject |
| PricingPolicy | shipping/threshold âm | Reject |
| PriceBreakdown | net != subtotal − discount | Reject |
| PriceBreakdown | total != net + tax + shipping | Reject |

**Lưu ý:** Test loại lỗi cần căn cứ vào hợp đồng. Trong ví dụ có chỗ ném **IllegalArgumentException**, có chỗ ném **NullPointerException** từ Objects.requireNonNull hoặc List.copyOf. Production có thể ánh xạ thành error code công khai ổn định ở boundary API.

### 14.2. Kiểm tra golden pricing

Tạo fixtures cho:

- Subtotal dưới ngưỡng 10.000.
- Subtotal đúng 10.000.
- Subtotal ngay trên 10.000.
- Net ngay dưới 15.000.
- Net đúng 15.000.
- Discount tạo kết quả nửa cent.
- Tax tạo kết quả nửa cent.
- Giá lớn nhưng không overflow.
- Giá/số lượng gây overflow.
- Một dòng và nhiều dòng.

Với từng fixture, ghi rõ:

~~~text
orderId
lines
policy revision
expected subtotal
expected discount
expected net
expected tax
expected shipping
expected total
~~~

Không thay expected totals chỉ vì một phiên bản code mới in số khác; trước tiên phải phân tích có thay đổi hợp đồng hay không.

### 14.3. Kiểm tra tính thuần và không mutation

Nếu cùng **OrderData** và cùng **PricingPolicy**:

\[
quote(order,policy)=quote(order,policy)
\]

theo nghĩa giá trị. Gọi lặp lại không được thay thứ tự dòng, số lượng hay giá trong input.

Nhưng **kết quả bằng nhau trên vài lần gọi không phải chứng minh hình thức về pure function**. Có thể kiểm tra thêm:

- Không import repository/gateway/clock vào OrderPricing.
- Không sử dụng singleton mutable hoặc static counter.
- Không ghi global cache thay đổi kết quả.
- Không có log/metrics side effects trong hot kernel nếu hợp đồng xác định là thuần.

### 14.4. Kiểm tra adapter

| Input legacy | Kết quả |
|---|---|
| "120.00" | 12.000 cents |
| "30.00" | 3.000 cents |
| "0.00" | Bị OrderLine từ chối theo bài học |
| "-1.50" | Bị từ chối |
| "12.345" | Không biểu diễn đúng cents, bị từ chối |
| "abc" | Không parse được, bị từ chối |
| null | Bị từ chối theo hợp đồng |
| "999999999999999999999" | Có thể vượt long cents, bị từ chối |

Đây là trường hợp riêng của **schema legacy giả định**. Nếu nguồn thật dùng comma làm dấu thập phân hoặc có currency code, phải bổ sung policy rõ.

### 14.5. Kiểm tra hành vi application

Phải kiểm tra rằng:

- Preview không gọi PaymentPort.
- Checkout với idempotency key đã xử lý không thu tiền lần hai.
- Request cho order của người khác bị từ chối ở boundary.
- Price quote gắn đúng order revision/policy revision.
- Timeout gateway không bị xem như chắc chắn FAILED.
- Retry sau crash có thể reconcile thay vì tạo payment intent mới.
- Một order đã PAID không được âm thầm tính lại theo discount hiện tại.

Những test này thuộc **application/integration**; không nên đưa tất cả vào test của OrderPricing.

## 15. Property-based testing và kiểm tra quan hệ số học

Golden cases hữu ích nhưng vẫn có thể bỏ sót miền đầu vào lớn. Với bộ sinh đơn hàng hợp lệ, kiểm tra các tính chất:

### 15.1. Không âm và quan hệ tổng

Với mỗi order hợp lệ và policy hợp lệ:

\[
subtotal\ge0,\quad discount\ge0,\quad
0\le discount\le subtotal.
\]

\[
net=subtotal-discount.
\]

\[
total=net+tax+shipping.
\]

Trường hợp phép tính vượt long phải bị từ chối theo hợp đồng, không được coi là một output hợp lệ.

### 15.2. Thứ tự dòng không ảnh hưởng kết quả trong bài này

Nếu không có discount theo thứ tự hay coupon áp dụng trên từng dòng, đổi thứ tự các **OrderLine** sẽ không đổi số tiền tổng.

~~~text
quote([BOOK, PEN], policy)
        ==
quote([PEN, BOOK], policy)
~~~

Đây là một **metamorphic property** có thể test với nhiều hoán vị. Nó không đúng cho mọi hệ thống thương mại; ví dụ chương trình giảm giá theo mặt hàng đầu tiên có thể phụ thuộc thứ tự, khi đó phải khai báo rõ.

### 15.3. Tách một dòng thành hai dòng

Nếu số lượng của một SKU bằng 5, có thể tạo hai dòng cùng giá, quantity 2 và 3. Với hợp đồng hiện tại discount/tax ở mức subtotal đơn, tổng tiền không đổi.

~~~text
[SKU, 200 cents, qty 5]
               ≡
[SKU, 200 cents, qty 2],
[SKU, 200 cents, qty 3]
~~~

Tính chất này **không áp dụng** nếu có khuyến mại theo dòng, phí đóng gói theo dòng, giới hạn số lượng SKU hoặc rounding trên từng dòng trong mô hình sau này.

### 15.4. Tăng số lượng có làm total không giảm?

Không tự coi đây là invariant của mọi chương trình giảm giá. Một ngưỡng miễn phí vận chuyển hoặc chương trình khuyến mại có thể khiến tổng tiền **giảm cục bộ** sau khi thêm một món giá rẻ.

Ví dụ ngay chính policy của bài:

~~~text
Trước: net = 14.999, shipping = 1.500.
Sau:   net = 15.000, shipping = 0.
~~~

Thêm 1 cent net có thể làm total giảm khoảng 1.499 cents dù order hợp lệ. Đây là lý do không nên viết property “thêm hàng luôn tăng total” nếu pricing policy có ngưỡng.

### 15.5. Bảo toàn số tiền khi serialize

Một JSON codec có thể đổi:

~~~text
totalCents = 17496
~~~

thành số floating rồi làm tròn tùy platform khác. API nên có định dạng rõ cho integer minor units và currency; nếu hệ thống dùng JavaScript, cần chú ý giới hạn số nguyên chính xác của Number khi amount vượt miền an toàn.

Với giá trị lớn, có thể dùng chuỗi số nguyên hoặc định dạng decimal theo hợp đồng. Không tự nói JavaScript Number chứa chính xác mọi long.

## 16. Từ một đơn hàng đến nhiều đơn hàng: xử lý theo batch

Một request **xem một giỏ hàng** có thể dùng List<OrderLine> rất tốt. Nhưng một job tổng hợp hàng triệu đơn có nhu cầu khác.

### 16.1. Đường đọc theo object

~~~text
for each OrderData:
    for each OrderLine:
        accumulate price * quantity
~~~

Nếu ORM tạo OrderEntity và LineEntity cho mọi row, working set có thể lớn hơn nhu cầu khi job chỉ cần subtotal. Một SQL projection hoặc JDBC batch có thể tránh nạp field không dùng.

### 16.2. Columnar representation đơn giản

Khi các dòng hàng đã được chuẩn hóa, một batch có thể lưu:

~~~text
orderIds[]         [O1, O2, O3]
offsets[]          [0, 2, 3, 6]
unitPriceCents[]   [a, b, c, d, e, f]
quantities[]       [1, 2, 1, 3, 1, 4]
~~~

Mảng offsets có **độ dài số đơn + 1**:

~~~text
O1 = lines indices [0, 2)
O2 = lines indices [2, 3)
O3 = lines indices [3, 6)
~~~

Mỗi order chỉ có một đoạn liên tục trong các mảng dòng. Dữ liệu được truy cập theo column có thể giảm indirection so với hàng triệu object references nếu workload phù hợp.

### 16.3. Những bất biến quan trọng

- offsets[0] = 0.
- offsets[i] <= offsets[i+1].
- offsets[last] = lineCount.
- Các mảng line column có cùng lineCount.
- orderIds có cùng số phần tử với số đoạn offsets − 1.
- Mọi phần tử ở chỉ số j của **unitPriceCents[]** và **quantities[]** thuộc **cùng một dòng hàng**.
- Batches không có dữ liệu đang bị worker khác ghi cùng lúc nếu kernel chỉ đọc.
- Currency/policy được giữ theo order hoặc được đảm bảo đồng nhất cho batch.

Nếu sort một mảng giá nhưng không sort mảng số lượng theo cùng permutation, số tiền từng dòng trở nên sai.

### 16.4. Chi phí chuyển layout không được biến mất khỏi báo cáo

~~~text
Object source -> convert to SoA -> compute subtotal
~~~

So với:

~~~text
Object source -> compute subtotal directly
~~~

**T_compute(SoA)** có thể thấp hơn, nhưng tổng **T_convert + T_compute(SoA)** có thể cao hơn khi chỉ xử lý một lần. Nếu cùng batch được quét nhiều lần cho analytics, chi phí convert có thể được khấu hao.

Không kết luận SoA nhanh hơn từ một microbenchmark chỉ đo kernel sau khi mảng đã được tạo.

### 16.5. Không coi mọi dữ liệu đơn hàng là primitive

Order ID, SKU, mô tả mặt hàng và các thuộc tính đa chiều vẫn có thể cần object/string hoặc dictionary encoding. SoA không có nghĩa mọi thứ đều thành **int[]**.

Lựa chọn layout phụ thuộc:

- Các cột được đọc cùng nhau.
- Kích thước và phân phối dữ liệu.
- Cách join theo Order ID/SKU.
- Tần suất insert/delete/update.
- Nhu cầu snapshot và mutation.
- Kết quả profiler và benchmark trên workload thật.

## 17. Ví dụ Java 17: đóng gói dòng hàng thành mảng cột

Đoạn sau mô tả một **read-only projection** để tính subtotal hàng loạt. Nó không thay thế OrderData hay PriceBreakdown và không có khả năng encode đầy đủ về OrderData vì **không lưu SKU, customerId**. Tính mất thông tin này phải được công bố thay vì gọi là conversion hai chiều.

### 17.1. Mã ví dụ

Đặt class này trong **OrderTotalsBatch.java** ở cùng thư mục với ví dụ phần 7.

~~~java
import java.util.List;
import java.util.Objects;

public final class OrderTotalsBatch {
    private final String[] orderIds;
    private final int[] offsets;
    private final long[] unitPrices;
    private final int[] quantities;

    private OrderTotalsBatch(
        String[] orderIds,
        int[] offsets,
        long[] unitPrices,
        int[] quantities
    ) {
        this.orderIds = orderIds;
        this.offsets = offsets;
        this.unitPrices = unitPrices;
        this.quantities = quantities;
    }

    public static OrderTotalsBatch from(
        List<OrderSeparationLab.OrderData> orders
    ) {
        Objects.requireNonNull(orders, "orders");
        String[] ids = new String[orders.size()];
        int[] offsets = new int[
            Math.addExact(orders.size(), 1)
        ];

        int totalLines = 0;
        for (int i = 0; i < orders.size(); i++) {
            OrderSeparationLab.OrderData order =
                Objects.requireNonNull(orders.get(i), "order");
            ids[i] = order.orderId();
            offsets[i] = totalLines;
            totalLines = Math.addExact(
                totalLines, order.lines().size()
            );
        }
        offsets[orders.size()] = totalLines;

        long[] prices = new long[totalLines];
        int[] qty = new int[totalLines];
        int cursor = 0;
        for (OrderSeparationLab.OrderData order : orders) {
            for (OrderSeparationLab.OrderLine line : order.lines()) {
                prices[cursor] = line.unitPriceCents();
                qty[cursor] = line.quantity();
                cursor++;
            }
        }
        return new OrderTotalsBatch(ids, offsets, prices, qty);
    }

    public long[] subtotals() {
        long[] output = new long[orderIds.length];
        for (int i = 0; i < orderIds.length; i++) {
            long subtotal = 0L;
            for (int j = offsets[i]; j < offsets[i + 1]; j++) {
                long lineTotal = Math.multiplyExact(
                    unitPrices[j], (long) quantities[j]
                );
                subtotal = Math.addExact(subtotal, lineTotal);
            }
            output[i] = subtotal;
        }
        return output;
    }

    public String orderId(int index) {
        return orderIds[index];
    }

    public int orderCount() {
        return orderIds.length;
    }

    public static void main(String[] args) {
        OrderSeparationLab.OrderData first =
            new OrderSeparationLab.OrderData(
                "O-001", "C-001", "USD",
                List.of(
                    new OrderSeparationLab.OrderLine(
                        "BOOK", 12_000L, 1
                    ),
                    new OrderSeparationLab.OrderLine(
                        "PEN", 3_000L, 2
                    )
                )
            );
        OrderSeparationLab.OrderData second =
            new OrderSeparationLab.OrderData(
                "O-002", "C-002", "USD",
                List.of(
                    new OrderSeparationLab.OrderLine(
                        "ERASER", 1_000L, 2
                    )
                )
            );

        OrderTotalsBatch batch = from(List.of(first, second));
        long[] amounts = batch.subtotals();
        if (batch.orderCount() != 2 ||
            !"O-001".equals(batch.orderId(0)) ||
            !"O-002".equals(batch.orderId(1)) ||
            amounts[0] != 18_000L ||
            amounts[1] != 2_000L) {
            throw new AssertionError("Row alignment hoặc subtotal sai");
        }
        System.out.println("Batch subtotals verified");
    }
}
~~~

Chạy cùng code phần 7:

~~~text
javac OrderSeparationLab.java OrderTotalsBatch.java
java OrderTotalsBatch
~~~

Kết quả logic mong đợi:

~~~text
Batch subtotals verified
~~~

### 17.2. Vì sao tách phép tính subtotal khỏi full quote?

Ví dụ batch chủ ý chỉ tính **subtotal**, chưa tính discount/tax/shipping. Nó minh họa:

- Phép chiếu dữ liệu tối thiểu.
- Cách giữ thứ tự và row mapping bằng offsets.
- Cách xử lý nhiều order mà không tạo đối tượng Line mới trong hot loop.
- Việc không bắt buộc mọi phép chuyển đều giữ đủ dữ liệu để encode ngược.

Để tính full quote, cần mang theo hoặc xác định **policy và currency** tương ứng mỗi order, rồi dùng cùng công thức/hợp đồng với OrderPricing. Không tạo một phiên bản công thức thuế khác chỉ vì muốn vector hóa.

### 17.3. Bounded batch thay vì gom toàn bộ N

Đoạn ví dụ tạo mảng cho toàn List input vì cần tập nhỏ để dễ hiểu. Trong job lớn, nên chọn:

~~~text
Reader -> chunk B orders -> build columnar batch
       -> compute -> sink -> release/lease complete
       -> next chunk
~~~

Giới hạn theo cả **số order, số line và bytes**, không chỉ B order: một order có thể có hàng trăm nghìn line trong dữ liệu lỗi hay trường hợp đặc biệt.

### 17.4. Những điều ví dụ chưa xử lý

- Không đảm bảo RAM cho danh sách nhiều triệu orders.
- Không có streaming JDBC/file adapter.
- Không xử lý nhiều currencies và historical quotes.
- Không có lifecycle buffer pool hoặc multi-thread synchronization.
- Không xử lý dynamic updates/delete.
- Không chứng minh layout nhanh hơn object code.

Đây là điểm mở rộng cho bài thực hành; code mô tả một **đơn vị xử lý rõ và có thể kiểm tra**, không phải một pipeline production hoàn chỉnh.

### 17.5. Cần kiểm tra ràng buộc số nguyên và array capacity

Đoạn mã dùng **Math.addExact** khi tăng offsets và totalLines để phát hiện overflow số nguyên, nhưng memory allocation vẫn có thể lỗi nếu máy không đủ heap. Trong triển khai thật, đặt giới hạn dữ liệu trước khi tạo mảng lớn, không trông chờ OutOfMemoryError như một cơ chế validation nghiệp vụ.

Ngoài ra, danh sách OrderData ở đầu vào vẫn có object overhead. Để có pipeline bounded thực sự, nạp từ nguồn vào từng chunk với upper bound trên cả số line và bytes.

## 18. ECS, SIMD và sự liên quan có giới hạn

### 18.1. ECS tương tự việc chọn dữ liệu cần xử lý

Trong ECS, một system chỉ truy cập các components mà nó cần. Trong bài đơn hàng, pricing kernel chỉ cần **unitPriceCents** và **quantity**, không cần payment token, địa chỉ hay ảnh sản phẩm.

Một hình dung:

~~~text
Order processing:
  lineItem.price[] + lineItem.quantity[]
              |
              v
       subtotal kernel

ECS movement:
  position[] + velocity[]
              |
              v
       movement kernel
~~~

Điểm chung là **truy cập dữ liệu theo phép xử lý**. Nhưng hệ thống đơn hàng không cần bắt buộc được thiết kế thành ECS; ECS phù hợp đặc biệt với những tập entity/component động và systems lặp nhiều.

### 18.2. SIMD không tự áp dụng cho mọi pricing rule

Một vòng nhân **unitPrices[j] * quantities[j]** theo column có thể là ứng viên cho một số kỹ thuật vector hóa, nhưng:

- Số nguyên long và checked arithmetic phải giữ semantics overflow.
- Các order có offsets không đồng đều.
- Discount/shipping có branch theo threshold.
- CPU/JVM/JDK có hỗ trợ các phép vector thích hợp hay không.
- Memory bandwidth có thể là giới hạn thật.

Không đổi **Math.multiplyExact** thành phép nhân wrap-around chỉ vì vector instruction nhanh hơn nếu hợp đồng yêu cầu phát hiện overflow.

### 18.3. Nếu tính đúng quan trọng hơn vectorization

Trong tiền tệ, phần trăm, rounding và overflow có thể khiến vectorized kernel phức tạp. Một vòng for rõ, đúng, được đo và đủ nhanh thường đáng giữ hơn một đường SIMD khó audit.

Thử SIMD khi profile chứng minh hot numeric kernel đáng tối ưu và các kết quả có thể được xác minh trên toàn miền input thực.

## 19. Đối chiếu hành vi trước và sau refactor

Một nhóm không nên thay thế LegacyOrder bằng OrderData chỉ vì code mới “trông sạch hơn”. Cần so sánh **hợp đồng quan sát được**:

| Khía cạnh | LegacyOrder | Thiết kế mới | Điều kiện chấp nhận |
|---|---|---|---|
| Giá và số lượng | Mutable fields | Immutable OrderLine | Không mất/đổi dữ liệu |
| Tính subtotal | Method trên entity | Pure OrderPricing | Cùng kết quả theo hợp đồng chốt |
| Giảm giá | Có thể đọc config global | PricingPolicy input | Cùng policy revision |
| Thuế | Có thể dùng double | Half-up cents | Khác biệt phải được phê duyệt nếu có |
| Vận chuyển | Method lồng trong checkout | Quote theo net | Kiểm tra ngưỡng |
| Ghi Order | Entity tự gọi repository | Application/Store adapter | Transaction/revision đúng |
| Thu tiền | Entity tự gọi gateway | PaymentPort/CheckoutService | Không charge trùng |
| Preview | Có thể có side effect | Pure quote | Không thực thi thanh toán |
| Dữ liệu lịch sử | Entity/DB schema V1 | Legacy adapter | Khôi phục đúng semantics |
| Báo cáo nhiều đơn | Object graph đầy đủ | Projection/SoA tùy workload | Cùng kết quả và phạm vi tenant |

### 19.1. Freeze yêu cầu trước khi so

Một ứng dụng cũ có thể có hành vi sai. Ví dụ:

~~~text
Legacy dùng double
Legacy áp dụng shipping trước discount
Legacy tax tính trên subtotal thay vì net
~~~

Nếu hợp đồng mới cố ý sửa bug, không nên ép mọi kết quả bằng nhau rồi tái tạo lỗi cũ. Hãy phân loại:

- **Equivalent behavior:** bắt buộc không đổi.
- **Approved behavior change:** có yêu cầu nghiệp vụ, test và rollout.
- **Unintended mismatch:** phải tìm nguyên nhân.

Không tự kết luận “sai lệch vài cents không đáng kể” trong hệ thống tiền tệ. Vài cents trên hàng triệu giao dịch có thể là vấn đề tài chính, pháp lý hoặc đối soát.

### 19.2. Shadow quote không được làm thay đổi checkout

Trong giai đoạn migration có thể:

~~~text
Checkout preview request
     |
     +--> Legacy pricing -> primary response
     |
     +--> New pure quote -> comparison only
                             |
                             v
                         metrics/log
~~~

So với cùng input và policy revision. Nếu legacy method có side effect, **không gọi nó một lần nữa chỉ để shadow**, vì có thể tính phí, ghi DB hoặc làm thay đổi state. Thay vào đó dùng một read-only snapshot đã được chuẩn hóa và một phép tính legacy độc lập an toàn, hoặc chạy so sánh trên dữ liệu test.

### 19.3. Reconciliation theo từng thành phần

Đừng chỉ so **totalCents**:

~~~text
subtotal
discount
net
tax
shipping
total
currency
policy revision
order revision
~~~

Hai công thức sai ở hai nơi có thể vô tình cho tổng bằng nhau. So từng field giúp xác định nguyên nhân và giữ khả năng audit.

### 19.4. Một bảng ghi sai lệch

| Order | Field | Legacy | New | Phân loại |
|---|---|---:|---:|---|
| O-001 | total | 17.496 | 17.496 | Khớp |
| O-002 | shipping | 1.500 | 1.500 | Khớp |
| O-003 | discount | 1.000 | 1.001 | Cần xét rounding legacy |
| O-004 | quantity | 2 | 3 | Input/revision không đồng nhất |

Các giá trị trong bảng là **tình huống giả định**, không phải log từ hệ thống thực.

### 19.5. Giải thích mismatch theo revision

Nếu quote cũ đọc order lúc revision 6 và quote mới đọc lúc revision 7, tổng khác nhau có thể vì người dùng đã thêm hàng giữa hai lần đọc.

Muốn so converter/pricing, phải dùng **cùng snapshot**, hoặc ghi rõ version skew. Không thay đổi công thức vì dữ liệu đầu vào đã khác.

## 20. Chẩn đoán hiệu năng đúng phạm vi

Tách dữ liệu và hành vi có thể giúp benchmark dễ hơn, nhưng phép đo phải trả lời câu hỏi thực.

### 20.1. Ba mức đo

| Phép đo | Ranh giới | Câu hỏi |
|---|---|---|
| Kernel-only | OrderData sẵn trong RAM → PriceBreakdown | Quote thuần tốn bao nhiêu? |
| Conversion + kernel | Legacy rows → OrderData → quote | Chi phí adapter có bù được lợi ích? |
| End-to-end | DB/API input → validate → quote → output | Latency/throughput người dùng thay đổi ra sao? |

Không dùng thời gian kernel-only để suy giảm latency của checkout bao gồm network payment.

### 20.2. JMH cho pure pricing

Khi cần microbenchmark Java, dùng **JMH** với:

- **@Setup(Level.Trial)** xây cùng input đại diện.
- **@Benchmark** gọi OrderPricing.quote và tiêu thụ kết quả.
- **@Warmup** đủ để giảm ảnh hưởng JVM/JIT startup.
- **@Measurement** gồm nhiều lượt có thời lượng rõ.
- **@Fork** chạy nhiều JVM độc lập khi cần kết luận đáng tin cậy.
- **@Param** cho số lines/order và phân phối giá.

Kết quả **ns/op** của một lần quote cả đơn không tự là ns/line. Nếu muốn chuẩn hóa, cần biết số dòng của mỗi invocation và giữ nguyên nghĩa workload.

### 20.3. DCE và dữ liệu quá đơn giản

~~~java
// Không nên đo bằng một vòng lặp trống:
long start = System.nanoTime();
OrderPricing.quote(order, policy);
long elapsed = System.nanoTime() - start;
~~~

Một lần đo bị ảnh hưởng bởi JIT, scheduler và startup; nếu kết quả không được dùng, compiler có thể tối ưu theo cách không phản ánh yêu cầu thực. Sử dụng harness phù hợp và đảm bảo kết quả được quan sát.

### 20.4. Nhìn allocation và GC

Một OrderData được tạo trong setup không được tính vào allocated bytes/op của một benchmark chỉ gọi quote. Nếu mục tiêu là so chi phí **tạo mutable order vs tạo records** hoặc **JDBC decode vs SoA build**, phải đo bước tạo đó riêng.

Quan sát:

~~~text
CPU time
Wall time
Allocated bytes/op
GC count and pauses
Live heap after GC
Peak RSS / native memory
Rows/s, lines/s
~~~

Giảm allocation không nhất thiết cải thiện p95 latency khi bottleneck là DB hoặc payment provider.

### 20.5. Ước lượng lợi ích bằng Amdahl

Giả sử pure pricing chiếm 10% wall time của một pipeline tuần tự. Nếu tối ưu kernel nhanh gấp 2 lần:

\[
S=\frac{1}{(1-0{,}10)+0{,}10/2}
 = \frac{1}{0{,}95}\approx1{,}053.
\]

Theo mô hình đơn giản, toàn hệ thống chỉ cải thiện khoảng **5,3%**, không phải 100%. Nếu load/checkout đang chờ network, lợi ích có thể nhỏ hơn.

**Tỉ lệ CPU samples trong profiler không tự bằng tỉ lệ wall time trong công thức này.** Phải chọn đúng mẫu số.

### 20.6. Đo SoA có công bằng không?

So sánh:

~~~text
JMH A: List<OrderLine> đã có sẵn -> subtotal
JMH B: SoA đã có sẵn -> subtotal
~~~

cho biết một phần khác biệt hot kernel.

Đo:

~~~text
System A: load source -> List<OrderLine> -> subtotal
System B: load source -> convert SoA -> subtotal
~~~

mới trả lời được chi phí cả đường đi, khi đầu vào/đầu ra tương đương.

### 20.7. Không giả định SoA luôn nhanh hơn

Với vài dòng mỗi order, List<OrderLine> có thể đủ nhanh và dễ bảo trì. SoA tăng code offsets/index/lease và có thể gây lỗi alignment. Hãy thay đổi layout khi dữ liệu đo trên workload đại diện cho thấy lợi ích đủ lớn.

### 20.8. Mẫu báo cáo benchmark

~~~text
Hypothesis:
  Xử lý subtotal theo SoA chunk nhanh hơn object path
  khi chunk có >= N dòng.

Environment:
  CPU, OS, JDK/JVM version, flags, GC, heap size

Workload:
  order count, lines/order distribution, currency, policy,
  total bytes, cold/warm state

Method:
  baseline / variants
  warmup / iterations / JVM forks / threads

Results:
  ns/op (định nghĩa operation)
  rows/s, total wall time
  B/op, GC, peak memory
  checksum/total correctness

Decision:
  giữ hay bỏ tối ưu và tại sao
~~~

Không điền số đo giả định như thể đã thực thi JMH trên máy thực.

## 21. Lộ trình refactor từng bước để giảm rủi ro

### Bước 1 — Chốt input/output và bộ test baseline

Lưu các đơn hàng đại diện, expected breakdown, trường hợp invalid, lịch sử discount/tax và quy tắc thanh toán. Nếu phát hiện hành vi cũ khác hợp đồng mong muốn, cần ghi quyết định nghiệp vụ trước.

### Bước 2 — Tạo OrderLine, OrderData và các bất biến

Không xóa LegacyOrder ngay. Adapter tạo snapshot mới, được kiểm tra độc lập.

### Bước 3 — Tách pricing thành một phép tính thuần

Chuyển công thức ra **OrderPricing.quote(order, policy)**. Không gọi repository/gateway bên trong.

### Bước 4 — Viết test cho pure pricing

Kiểm tra golden cases, boundary, rounding, overflow, defensive copy và purity. Tách mọi side effect ra khỏi test này.

### Bước 5 — Viết legacy adapter

Chuyển đúng kiểu, đơn vị, ID, currency. Lưu những case không thể chuyển chính xác để repair/quarantine; không âm thầm sửa.

### Bước 6 — Shadow compare trên dữ liệu không tạo side effect

So old/new pricing trên cùng snapshot và policy revision. Phân loại mismatch do rounding, schema, dữ liệu cũ, source version hay code lỗi.

### Bước 7 — Chuyển read/preview path

Chuyển một cohort nhỏ sang pure quote mới. Theo dõi latency, correctness, error rate và fallback; có đường quay lại khi còn dữ liệu tương thích.

### Bước 8 — Tách checkout orchestration

Giữ một nguồn sự thật về order/payment state. Dùng idempotency key, transaction boundaries, reconcile và cơ chế xử lý gateway failure.

### Bước 9 — Chuyển writer hoặc persisted snapshot

Chỉ khi các consumer đang được hỗ trợ tương thích. Nếu song song V1/V2, định nghĩa dual-write/outbox và điều kiện không mất precision.

### Bước 10 — Tối ưu các job đọc số lượng lớn nếu cần

Thử projection, bounded batch/SoA và benchmark đầu-cuối. Không chuyển mọi API sang layout thấp cấp nếu workload không cần.

### Bước 11 — Reconcile dữ liệu đã chuyển

Đối soát IDs, số dòng, tiền, currency, policy version, revision, null/missing và các bản ghi đã được thanh toán. Nếu có backfill, checkpoint chỉ tiến sau commit durable; retry phải idempotent.

### Bước 12 — Gỡ bỏ mã legacy khi đủ bằng chứng

Chỉ gỡ LegacyOrder hoặc đường tính tiền cũ khi không còn client/job/backup/consumer cần nó theo hợp đồng. Đừng xóa một decoder lịch sử đang phục vụ audit/restore.

## 22. Các lỗi thiết kế thường gặp sau refactor

### 22.1. Chuyển toàn bộ hành vi sang một class Utils khổng lồ

~~~text
OrderUtils.calculate()
OrderUtils.pay()
OrderUtils.save()
OrderUtils.sendEmail()
~~~

Chỉ chuyển từ “God Object” thành “God Utility” không làm ranh giới rõ hơn. Cần tách pure calculation, data validation, repository và external I/O theo trách nhiệm.

### 22.2. Trả cùng một mutable List cho nhiều consumer

Nếu new OrderData chỉ giữ tham chiếu tới List cũ, worker có thể thấy dữ liệu đang thay đổi. Cần defensive copy hoặc ownership protocol; chú ý shallow vs deep copy.

### 22.3. Làm tròn khác phiên bản cũ mà không thông báo

Refactor tiền tệ có thể sửa một lỗi cũ, nhưng phải có quyết định nghiệp vụ và migration policy. Không được tự sửa hóa đơn đã chốt.

### 22.4. Dùng đơn vị tiền không rõ

Một field **amount=1250** không nói đó là cents, dollars, VND hay milli-units. Dùng tên có đơn vị và currency; nhiều tiền tệ cần Money abstraction hoặc schema phù hợp.

### 22.5. Ẩn tác dụng phụ trong hàm tính giá

~~~text
quote(order) -> log -> call promotions API -> modify cart
~~~

Khi đó quote không còn pure và có thể trả khác nhau trong cùng input. Hãy chọn/snapshot policy trước hoặc nói rõ dependency và side effect.

### 22.6. Tái định giá đơn đã thanh toán

Nếu policy thay đổi, một historical invoice không nên đổi theo. Giữ immutable receipt/confirmed pricing snapshot.

### 22.7. Tăng tốc bằng cách bỏ validation

Một kernel ít nhánh hơn nhưng cho phép số lượng âm hay overflow không cùng hợp đồng với baseline. Nếu tối ưu parse/validation, vẫn phải kiểm chứng đúng các input xấu.

### 22.8. Dùng float để giải quyết tràn long

Float/double có thể chứa phạm vi giá trị lớn hơn nhưng mất precision nguyên. Không sửa overflow bằng cách im lặng đổi tiền sang double; chọn giới hạn nghiệp vụ hoặc kiểu số đủ khả năng biểu diễn.

### 22.9. Gộp dữ liệu nhiều currency

Tổng 100 USD + 100 VND không thể là 200 của một đơn vị. Nếu có conversion FX, cần rate, thời điểm, rounding policy, nguồn tỷ giá và snapshot rõ.

### 22.10. Shadow checkout phát side effect hai lần

Chạy payment của cả hai phiên bản để “so” có thể thu tiền hai lần. Chỉ shadow pure computation/read-only; payment cần môi trường test hoặc idempotency contract được thiết kế riêng.

### 22.11. Nhiều workers cùng sửa một mảng

Một SoA batch được gửi sang worker rồi builder tiếp tục ghi có thể gây data race. Cần chuyển ownership hoặc tạo snapshot trước khi publish.

### 22.12. Chỉ benchmark vòng lặp nhanh nhất

Một SoA kernel nhanh có thể không đáng nếu mỗi request mất nhiều thời gian convert. Đo kernel, conversion và toàn pipeline cùng output đúng.

### 22.13. Lỗi input được âm thầm bỏ qua

Trong backfill, **continue** khi gặp một dòng hàng lỗi có thể làm order thiếu hàng và tổng tiền thấp hơn. Cần quarantine/reject/partial success đã được phê duyệt và báo tỷ lệ lỗi.

### 22.14. PriceBreakdown tự kiểm tra là đủ

PriceBreakdown có thể nhất quán số học nhưng sai chính sách giảm giá, VAT hoặc shipping. Cần test cả công thức policy, version và domain rules, không chỉ arithmetic invariants.

### 22.15. Mọi hàm trong OrderPricing phải static bằng mọi giá

Tính thuần được xác định bởi input, output và side effect. Có thể tổ chức pure functions trong interface/class với dependency bất biến được truyền rõ. Static không tự chứng minh pure, object method không tự chứng minh impure.

## 23. Checklist đánh giá trước khi nộp lab

1. Có chụp bản đồ trách nhiệm của Order cũ chưa?
2. Đã xác định những hành vi nào phải giữ nguyên chưa?
3. OrderLine kiểm tra SKU, giá và số lượng chưa?
4. OrderData có currency và defensive copy chưa?
5. Các line elements có thực sự immutable không?
6. Policy được truyền qua tham số và có revision khi cần chưa?
7. Hàm quote không gọi DB/network/clock chưa?
8. Thứ tự subtotal → discount → net → tax/shipping → total đúng chưa?
9. Sử dụng cents nguyên, không trộn USD và cents chưa?
10. Rounding half-up được kiểm tra ở ranh giới nửa cent chưa?
11. Math.addExact/multiplyExact xử lý overflow chưa?
12. Đã test đúng 10.000 và 15.000 cents theo hợp đồng chưa?
13. Đã test những dữ liệu bị từ chối chưa?
14. Đã giữ zero khác missing theo hợp đồng thực chưa?
15. Legacy adapter dùng nguồn giá lịch sử hay giá catalog hôm nay?
16. Converter có thể biểu diễn sai currency hoặc mất precision không?
17. PriceBreakdown có thể so với expected fields độc lập không?
18. Preview có tuyệt đối không gọi payment không?
19. Checkout có stable idempotency key và order revision không?
20. Có phân biệt timeout gateway với charge thất bại chắc chắn không?
21. Có lưu bản chốt giá/hóa đơn với policy version không?
22. Đã kiểm tra authorization/tenant ở application boundary chưa?
23. Shadow comparison có đọc cùng snapshot/revision không?
24. Migration có thể rollback thực sự với dữ liệu đã ghi không?
25. Batch offsets và column alignment được kiểm tra chưa?
26. Bounded processing có giới hạn cả row count và bytes không?
27. Có ownership protocol trước khi tái sử dụng buffer không?
28. Benchmark có giữ cùng dữ liệu và output không?
29. Có tách conversion cost khỏi hot kernel nhưng vẫn đo end-to-end không?
30. Có báo kết quả với units, environment và độ biến thiên không?
31. Có phản ánh rằng ví dụ đơn giản hóa thuế, shipping và tiền tệ không?
32. Có ghi tradeoff maintainability, không chỉ tốc độ đo được không?

## 24. Bài tập vận dụng có hướng dẫn

### Bài 1. Xác định những trách nhiệm cần tách

Một lớp Order chứa:

~~~text
customerId
List<LineItem>
calculateSubtotal()
applyCoupon()
saveToDatabase()
payWithCard()
sendConfirmationEmail()
~~~

**Yêu cầu:** Phân loại thành data, pure processing và application side effects.

**Gợi ý:** customerId và lines thuộc dữ liệu; subtotal/coupon có thể là pure function nếu policy được truyền rõ; save/payment/email thuộc application/ports. Không gọi coupon là pure nếu nó phải gọi external promotion service.

### Bài 2. Vì sao cachedTotal nguy hiểm?

Order cũ lưu lines và cachedTotal, nhưng addLine có một nhánh quên invalidate cachedTotal.

**Yêu cầu:** Chỉ ra bất biến bị phá và giải pháp.

**Gợi ý:** Total không còn bằng kết quả tính từ lines + policy. Có thể tính lại bằng pure quote hoặc quản lý một price snapshot/version được xác nhận, thay vì cache mutable không được bảo vệ.

### Bài 3. Chọn ranh giới module

Controller nhận JSON, Repository trả JPA entity, PaymentGateway dùng SDK riêng.

**Yêu cầu:** Pure pricing nên nhận kiểu của lớp nào?

**Đáp án:** Dữ liệu miền có hợp đồng rõ như OrderData + PricingPolicy, không phải HttpServletRequest, managed entity hay SDK payment object.

### Bài 4. Tính subtotal

Đơn có:

~~~text
SKU A: 1250 cents × 3
SKU B: 2999 cents × 2
~~~

**Yêu cầu:** Tính subtotal.

**Đáp án:** 1.250 × 3 + 2.999 × 2 = 3.750 + 5.998 = **9.748 cents**.

### Bài 5. Ngưỡng giảm giá

Subtotal của order là 9.999 cents; policy yêu cầu subtotal ≥ 10.000 mới giảm 10%.

**Yêu cầu:** Discount bao nhiêu?

**Đáp án:** **0 cents**. Điều kiện là >=, không tự chuyển ngưỡng thành >.

### Bài 6. Đúng ranh giới giảm giá

Subtotal = 10.000 cents.

**Yêu cầu:** Discount, net, tax 8%, shipping và total theo bài?

**Đáp án:** Discount 1.000; net 9.000; tax 720; shipping 1.500; total **11.220 cents**.

### Bài 7. Ranh giới miễn phí vận chuyển

Subtotal = 15.000 cents. Giảm giá 10% nên net = 13.500 cents.

**Yêu cầu:** Shipping?

**Đáp án:** **1.500 cents**, vì kiểm tra ngưỡng trên net, không phải subtotal.

### Bài 8. Tính đơn hàng A

~~~text
BOOK: 12000 × 1
PEN:  3000 × 2
~~~

**Yêu cầu:** Tính breakdown.

**Đáp án:** Subtotal 18.000; discount 1.800; net 16.200; tax 1.296; shipping 0; total **17.496 cents**.

### Bài 9. Rounding half-up

Subtotal = 10.005 cents và discount = 10%.

**Yêu cầu:** Discount được làm tròn bao nhiêu cent?

**Đáp án:** 1.001 cents, vì 10% của 10.005 là 1.000,5 cents, half-up thành 1.001.

### Bài 10. Overflow nhân

Một OrderLine có giá **Long.MAX_VALUE** cents, quantity = 2.

**Yêu cầu:** Vì sao không dùng phép nhân long thông thường?

**Gợi ý:** Kết quả vượt miền long, có nguy cơ wrap-around. **Math.multiplyExact** báo lỗi rõ thay vì cho kết quả sai.

### Bài 11. Đơn hàng rỗng

Business mới muốn cho phép người dùng giữ giỏ hàng rỗng trước khi thêm sản phẩm.

**Yêu cầu:** Có nên gỡ mọi validation trong OrderData?

**Gợi ý:** Không. Có thể tách **CartDraft** cho trạng thái rỗng và **PricedOrder** cho đơn đã có dòng, hoặc thay hợp đồng OrderData có chủ đích với test mới. Phải phân biệt đơn dùng để xem giỏ và đơn có thể checkout.

### Bài 12. SKU giống nhau

Hai dòng cùng SKU nhưng đơn giá khác vì mua ở hai thời điểm/đợt giá.

**Yêu cầu:** Có thể gộp hai dòng theo SKU mà không đổi tổng không?

**Gợi ý:** Không nếu đơn giá khác hoặc có discount/tax theo dòng. Phải giữ unit price và các thuộc tính quyết định tính tiền; không chỉ lấy SKU làm khóa gom.

### Bài 13. Defensive copy

Caller đưa ArrayList mutable vào OrderData rồi gọi clear() trên ArrayList đó.

**Yêu cầu:** OrderData mới có được đổi theo?

**Đáp án:** Không theo hợp đồng của bài. Constructor dùng **List.copyOf**, elements cũng immutable, nên snapshot không phụ thuộc List của caller.

### Bài 14. Shallow và deep immutable

Một dòng được sửa thành record:

~~~java
record OrderLineWithOptions(
    String sku,
    List<MutableOption> options
) {}
~~~

**Yêu cầu:** Record có tự bảo đảm options bất biến sâu không?

**Đáp án:** Không. Cần xác định ownership/copy của List và từng MutableOption; record chỉ làm các trường tham chiếu final.

### Bài 15. Pure function và policy

Quote đọc một singleton **currentTaxRate** toàn cục, và tax thay đổi sau khi gọi lần đầu.

**Yêu cầu:** Có thể bảo đảm cùng OrderData luôn cho cùng kết quả không?

**Đáp án:** Không. Đưa tax/policy revision vào input để phép tính xác định và tái lập.

### Bài 16. Thứ tự tính thuế

Nhóm muốn đổi tax 8% từ **net sau giảm giá** sang **subtotal trước giảm giá** để code đơn giản hơn.

**Yêu cầu:** Đây là refactor hay thay đổi nghiệp vụ?

**Đáp án:** Là thay đổi nghiệp vụ/tax base. Cần phê duyệt, test và có thể ảnh hưởng số tiền; không được làm trong refactor tương đương hành vi.

### Bài 17. Legacy decimal parser

Input cũ:

~~~text
"19.95"
"19.999"
~~~

**Yêu cầu:** Giá nào có thể chuyển chính xác sang cents?

**Đáp án:** "19.95" → 1.995 cents. "19.999" không thể biểu diễn chính xác bằng cents, bị reject theo adapter không làm tròn.

### Bài 18. Giá catalog hiện tại

Một đơn từ ba năm trước chỉ lưu SKU, quantity. Giá catalog hiện nay khác giá lúc mua.

**Yêu cầu:** Converter có thể dùng catalog hiện tại làm unitPrice lịch sử không?

**Đáp án:** Không nếu mục tiêu là tái tạo số tiền lịch sử. Cần nguồn giá gốc/version, hoặc đánh dấu bản ghi thiếu dữ liệu để đối soát.

### Bài 19. Dữ liệu nhiều tiền tệ

Đơn A: 100 USD; đơn B: 100 JPY.

**Yêu cầu:** Có thể cộng thành total = 200 không?

**Đáp án:** Không theo một đơn vị tiền chung. Cần money/currency contract và, nếu đổi tiền, một tỷ giá/time/version có rounding rõ.

### Bài 20. Giá trị bị mất khi JSON round-trip

Một API dùng long cents nhưng một client dùng floating-point Number cho mọi giá trị.

**Yêu cầu:** Rủi ro với long vượt miền chính xác của Number?

**Gợi ý:** Số nguyên có thể bị làm tròn trong client. Dùng hợp đồng wire an toàn như số trong miền được hỗ trợ hoặc decimal/integer string cho trường hợp lớn.

### Bài 21. Preview và payment

Người dùng mở màn hình giỏ hàng và refresh preview ba lần.

**Yêu cầu:** Gateway có được charge ba lần không?

**Đáp án:** Không. Preview chỉ pure quote/read; payment là command riêng với idempotency.

### Bài 22. Timeout không rõ kết quả

Gateway không trả response nhưng có thể đã thu tiền.

**Yêu cầu:** Có nên lập payment intent khác và charge lại ngay?

**Gợi ý:** Không. Cần lưu stable key, kiểm tra trạng thái provider/reconcile và retry theo hợp đồng idempotency, tránh double-charge.

### Bài 23. Thay đổi policy sau checkout

Hôm qua tax policy 8%, hôm nay 10%. Một đơn đã thanh toán hôm qua được hiển thị lại.

**Yêu cầu:** Nên re-quote bằng 10% hay đọc confirmed invoice snapshot?

**Đáp án:** Đọc snapshot giao dịch đã xác nhận cùng policy/tax revision, không tái định giá lịch sử bằng policy mới.

### Bài 24. Hai request update đồng thời

Hai client cùng đọc revision 4, một thêm BOOK, một thêm PEN.

**Yêu cầu:** Làm sao tránh mất một thay đổi?

**Gợi ý:** Expected revision/optimistic concurrency hoặc transaction/command processing có thứ tự. Immutable OrderData không tự xử lý lost updates ở DB.

### Bài 25. Row alignment trong SoA

Cho:

~~~text
prices[]     [200, 800]
quantities[] [2,  3]
~~~

Worker sort prices[] thành [800, 200] nhưng không thay quantities[].

**Yêu cầu:** Tại sao sai?

**Đáp án:** Giá và số lượng không còn thuộc cùng một dòng. Nếu cần sort, dùng permutation áp nhất quán hoặc sort các row logic.

### Bài 26. Giải thích offsets

~~~text
offsets[] = [0, 2, 5, 5, 8]
~~~

**Yêu cầu:** Có bao nhiêu nhóm và mỗi nhóm có mấy line?

**Đáp án:** Bốn nhóm, kích thước tương ứng **2, 3, 0, 3**. Với hợp đồng OrderData hiện tại, nhóm rỗng sẽ không hợp lệ; một representation analytics có thể cho phép nhưng phải nêu rõ lý do và bất biến.

### Bài 27. Tại sao batch nhỏ không phải luôn kém?

Một job chỉ có 40 OrderLine, nhưng nhóm muốn tạo SoA, pool, SIMD và scheduler phức tạp.

**Yêu cầu:** Có bắt buộc không?

**Gợi ý:** Không. Nếu object path đủ nhanh, dễ hiểu và đáp ứng SLA, giữ nó. Tối ưu theo workload và bằng chứng.

### Bài 28. Ranh giới benchmark

JMH so subtotal trên List đã chuẩn bị với subtotal trên SoA đã chuẩn bị, SoA nhanh hơn.

**Yêu cầu:** Có chứng minh đường đọc từ JDBC rồi tạo SoA nhanh hơn end-to-end chưa?

**Đáp án:** Chưa. Phải đo chuyển layout, đọc dữ liệu, allocation và sink nếu những bước đó xảy ra thật.

### Bài 29. Benchmark unit

JMH báo 800 ns/op cho method xử lý **100 dòng** trong một lần gọi.

**Yêu cầu:** 800 ns là trên mỗi dòng hay cả batch?

**Đáp án:** Theo operation của method, đó là ước lượng trên một lần gọi xử lý 100 dòng. Chỉ số quy đổi là 8 ns/line trong phép chia đơn giản, không phải measurement riêng cho một lần đọc.

### Bài 30. Thiết kế shadow comparison

Nhóm muốn giữ legacy pricing trong hai tuần và chạy quote mới để đối chiếu.

**Yêu cầu:** Những điều kiện nào để so sánh hợp lệ?

**Gợi ý:** Cùng immutable order snapshot, currency, policy revision, cùng tiêu chí rounding; so từng field, phân loại các thay đổi có chủ đích; shadow không phát payment side effect.

### Bài 31. Migration dữ liệu sai

Backfill gặp dòng legacy có giá "abc", nhưng code silently skip dòng ấy.

**Yêu cầu:** Rủi ro gì?

**Đáp án:** Order mới thiếu line, subtotal/tax/total sai nhưng job có thể báo thành công. Cần reject/quarantine với ID, error code, retry policy và reconciliation.

### Bài 32. Thiết kế lại một tình huống thực

Một doanh nghiệp có đơn hàng với discount theo khách hàng, thuế theo SKU, shipping theo địa chỉ, nhiều currency và refund.

**Yêu cầu:** Không cần code đầy đủ. Hãy vẽ các ranh giới:

~~~text
Request/Storage adapters
      |
      v
Order snapshot + policy context + version
      |
      v
Pure calculation and eligibility
      |
      v
Priced snapshot
      |
      v
Application:
  authorization, inventory reservation,
  payment, persistence, reconciliation
~~~

**Gợi ý:** Phân biệt dữ liệu bắt buộc để tính thuế/giảm giá với các side effects; định nghĩa error handling, idempotency, tiền tệ, snapshot và kiểm thử hợp đồng.

## 25. Bài thực hành tổng hợp: chuyển hệ thống đơn hàng đang hoạt động

### 25.1. Đề bài

Một nền tảng bán hàng có:

~~~text
LegacyOrder
  orderId
  customerId
  mutable line items
  cachedTotal
  calculateTotal()
  save()
  charge()

Daily job:
  đọc 2.000.000 đơn
  tổng hợp doanh thu theo ngày

Runtime:
  Java 17
  database SQL
  payment gateway ngoài tiến trình
  client API cũ vẫn cần được hỗ trợ
~~~

Các số lượng là **giả định của bài lab**, không phải thông tin về một sản phẩm thật.

**Nhiệm vụ:** chia lớp cũ thành data model có validation, pure calculation, adapters và orchestration; triển khai thử một đường đọc mới; chứng minh rằng dữ liệu, kết quả, tiền tệ và giao dịch vẫn đúng, rồi đánh giá xem có nên tạo SoA cho daily job không.

### 25.2. Pha A — Điều tra mô hình cũ

Lập bảng:

| Thành phần cũ | Data | Pure operation | Side effect | Rủi ro |
|---|---|---|---|---|
| orderId | Có | Không | Không | ID scope/tenant |
| lines | Có | Không | Không | Mutable aliasing |
| cachedTotal | Derived | Không | Có state thay đổi | Stale cache |
| calculateTotal | Không | Có thể | Nếu đọc I/O/global config | Nondeterminism |
| save | Không | Không | Có | Transaction |
| charge | Không | Không | Có | Duplicate payment |

Mở rộng bảng bằng các field và method thật của hệ thống giả định. Xác định các client nào vẫn dùng LegacyOrder và các trường hợp không thể chuyển đổi chính xác.

### 25.3. Pha B — Chốt hợp đồng và fixture

Chọn currency, units, rounding, discount, tax, shipping, line validation, null behavior và policy version. Dùng hợp đồng phần 2 hoặc viết một policy mới có giải thích rõ.

Chuẩn bị tối thiểu:

- 10 đơn hợp lệ với các kích thước khác nhau.
- 5 đơn tại ranh giới discount và shipping.
- 5 input không hợp lệ (quantity 0, giá âm, null, malformed decimal, overflow).
- 2 tình huống thanh toán retry.
- 1 tình huống order sửa đồng thời.
- 1 tình huống dữ liệu lịch sử thiếu giá tại thời điểm mua.

### 25.4. Pha C — Triển khai pure core

Viết các types:

~~~text
OrderLine
OrderData
PricingPolicy
PriceBreakdown
OrderPricing.quote()
~~~

Điều kiện:

1. Không import JDBC/ORM/web SDK/payment SDK vào pure pricing.
2. Có validation và checked money arithmetic.
3. Có defensive copy/ownership rule.
4. Có test tính đúng với tất cả fixture.
5. Có mô tả rõ những điều chưa được phạm vi bài hỗ trợ.

### 25.5. Pha D — Tạo legacy adapter và đối soát

Ví dụ legacy giữ unitPrice là chuỗi USD. Viết decoder có policy rõ. Trả lỗi khi không thể chuyển đúng, không âm thầm thay nguồn.

Đối chiếu:

~~~text
Legacy order snapshot
    |
    +-- old pricing (read-only/test environment)
    |
    +-- adapter -> OrderData -> new pricing
                                |
                                v
                           compare breakdown
~~~

So sánh cùng order/policy revision, phân loại mismatch và lưu quyết định business khi phải thay quy tắc.

### 25.6. Pha E — Tách checkout và kiểm tra side effects

Viết sơ đồ hoặc skeleton CheckoutService:

- Kiểm tra caller có quyền mua order.
- Load order revision đã xác nhận.
- Chọn policy revision.
- Tính quote thuần.
- Lưu payment intent với idempotency key.
- Gọi payment provider có retry contract.
- Reconcile khi network timeout.
- Ghi receipt đã chốt và publish event qua outbox nếu cần.

Thiết kế test **gọi cùng checkout command hai lần** và đảm bảo không có hai charge nghiệp vụ cho cùng intent. Nếu gateway không hỗ trợ idempotency, phải mô tả rủi ro, cơ chế reconcile và chính sách vận hành thay vì hứa chắc exactly-once.

### 25.7. Pha F — Thử nghiệm batch analytics

Trước tiên chạy một baseline logic:

~~~text
List<OrderData> -> for each order -> subtotal
~~~

Sau đó xây:

~~~text
source chunks -> OrderTotalsBatch
              -> columnar subtotal
              -> aggregate output
~~~

Kiểm tra:

- Không mất/trùng orderId.
- Offsets đúng ngay cả khi chunk có số dòng không đều.
- Đúng subtotal của tất cả order.
- Currency/tenant scoping đúng.
- Overflow có báo lỗi theo hợp đồng.
- Có giới hạn dữ liệu trong RAM.
- Không tái sử dụng buffer trước khi worker hoàn thành.

### 25.8. Pha G — Đo và quyết định

Chạy benchmark trong môi trường thực hành của bạn, ghi:

| Tiêu chí | Legacy baseline | Pure object path | SoA path |
|---|---|---|---|
| Data correctness | Giá trị tự kiểm | Giá trị tự kiểm | Giá trị tự kiểm |
| Tổng đơn và dòng | ... | ... | ... |
| Kernel time | ... | ... | ... |
| Conversion time | ... | ... | ... |
| End-to-end wall time | ... | ... | ... |
| Allocation/GC | ... | ... | ... |
| Peak memory | ... | ... | ... |
| Code complexity/maintenance | Nhận xét | Nhận xét | Nhận xét |

Không điền các số benchmark bịa đặt. Nếu SoA nhanh hơn kernel nhưng chậm hơn end-to-end vì conversion, kết luận phải nêu đúng điều đó.

### 25.9. Pha H — Lộ trình triển khai

Nêu một rollout tối thiểu:

~~~text
Old reader + writer
    |
    v
Add adapter + pure quote
    |
    v
Shadow pricing comparison
    |
    v
Canary preview path
    |
    v
Checkout orchestration cutover
    |
    v
Reconcile historical/confirmed invoices
    |
    v
Retire legacy calculation when safe
~~~

Với mỗi bước, ghi điều kiện dừng, số liệu cần xem, người sở hữu và cách rollback. Nếu đã thay đổi dữ liệu chỉ V2 đọc được, rollback binary V1 có thể không còn khả thi.

### 25.10. Sản phẩm phải nộp

1. Một trang mô tả thiết kế trước/sau và hợp đồng tiền tệ.
2. File Java 17 có **OrderData, OrderLine, PricingPolicy, PriceBreakdown, OrderPricing**.
3. Test cases cho mọi ranh giới pricing, invalid input, overflow, immutability.
4. Một legacy adapter và bảng đối chiếu kết quả cũ/mới.
5. Sơ đồ CheckoutService với transaction/retry/idempotency.
6. Một ví dụ batch/SoA hoặc thiết kế batch với row-alignment assertions.
7. Báo cáo thử nghiệm có method, số liệu thực, limitations và quyết định có điều kiện.
8. Một runbook rollout/rollback với điều kiện gỡ đường legacy.

### 25.11. Rubric tự đánh giá

| Tiêu chí | Trọng số | Điều kiện đạt |
|---|---:|---|
| **Tính đúng nghiệp vụ** | 30% | Golden cases, rounding, currency, overflow chính xác |
| **Tách trách nhiệm** | 20% | Dữ liệu/logic thuần/side effects có ranh giới rõ |
| **Kiểm thử** | 15% | Constructor, properties, adapter và payment boundaries |
| **Độ an toàn migration** | 15% | Có shadow compare, reconciliation, rollback/idempotency |
| **DOP/batch** | 10% | Layout/ownership/working set được giải thích đúng |
| **Đo hiệu năng** | 10% | Cùng workload, đầy đủ phạm vi/đơn vị, không suy đoán |
| **Tổng** | **100%** | Chỉ công nhận tối ưu khi output vẫn đúng |

Rubric phục vụ tự học. Một kết quả benchmark tốt không bù được việc thu tiền hai lần hoặc tính sai thuế.

## 26. Hướng mở rộng sau bài lab

Khi hoàn tất phiên bản cơ bản, có thể chọn **một** hướng để luyện sâu thay vì mở rộng tất cả cùng lúc.

### 26.1. Nhiều đồng tiền

Thay currency USD cố định bằng một kiểu **Money** có currency + minor units/scale. Không được giả định mọi currency có hai decimal places; thử VND hoặc JPY với hợp đồng đúng.

### 26.2. Pricing theo từng dòng

Thêm tax class theo SKU, coupon có phạm vi áp dụng, rounding theo dòng. Kiểm tra rằng cách tính mới không vô ý thay đổi kết quả của các đơn cũ.

### 26.3. Refund và partial payment

Xây một immutable transaction/receipt snapshot cùng một state machine cho refund. Không dùng giá catalog mới để tính số tiền hoàn của đơn lịch sử.

### 26.4. Event-driven pipeline

Thêm domain events, outbox, idempotent projection và revision ordering. Kiểm tra consumer nhận duplicate/out-of-order không ghi đè trạng thái mới.

### 26.5. Chuyển theo chunk

Triển khai reader bounded từ file/JDBC, nạp giá/số lượng vào SoA, tính subtotal và stream output, kèm checkpoint sau durable sink commit.

### 26.6. Profiling và SIMD

Tìm hot numeric kernel bằng CPU/allocation profile, đo JMH theo nhiều kích thước. Chỉ thử SIMD khi có căn cứ và có cách giữ overflow/rounding semantics chính xác.

### 26.7. Schema evolution

Đổi legacy price String sang minor units integer, thêm policyRevision/currency, giữ decoder tương thích rồi decommission sau khi backfill/consumer inventory hoàn tất.

### 26.8. Tách nhiều aggregate từ cùng dữ liệu

Từ cùng các OrderLine, tính số dòng, subtotal, số lượng tổng, top SKU theo số lượng. Xem có thể giảm số lượt quét mà vẫn giữ kết quả đúng và có cần gom dữ liệu theo SKU không.

## Tổng kết

**Tách dữ liệu đơn hàng khỏi lớp chứa hành vi xử lý** là bài thực hành về **ranh giới trách nhiệm và hợp đồng dữ liệu**. Thay vì để một Mutable Order vừa chứa các dòng hàng, vừa tính giá, vừa lưu database và thu tiền, ta tách **OrderData/OrderLine** thành dữ liệu có bất biến, **PricingPolicy** thành đầu vào tường minh, **OrderPricing.quote** thành phép biến đổi thuần và **PriceBreakdown** thành kết quả có thể kiểm tra. Việc gọi DB, payment, email, authorization và retry thuộc application boundary, nơi side effects được kiểm soát.

Một refactor đúng phải giữ **ID, currency, giá, số lượng, thứ tự áp dụng chính sách, rounding, overflow, snapshot và kết quả giao dịch**. Java 17 record giúp tạo value objects, nhưng vẫn cần validation và defensive copy; List.copyOf không tự tạo deep immutability cho mọi object. Giá trị tiền dạng cents nguyên phù hợp với phạm vi USD giả định của bài, không tự thay thế một thư viện Money/tax policy được kiểm chứng cho mọi hệ thống.

Trong **DATA_ORIENTED_PROGRAMMING**, tách core giúp cùng dữ liệu phục vụ một API preview, một CheckoutService và một pipeline analytics mà không kéo theo toàn bộ object graph hay quyền thực thi side effects. Với workload lớn, có thể chuyển dữ liệu chuẩn hóa sang **bounded batches, SoA hoặc các kernel số học** để cải thiện locality; nhưng phải giữ row alignment, ownership và tính đúng, đồng thời đo cả conversion và end-to-end. **Ưu tiên kết quả có thể giải thích và kiểm chứng; chỉ giữ tối ưu bố trí bộ nhớ hoặc vector hóa khi dữ liệu đo đại diện chứng minh lợi ích thực sự.**
