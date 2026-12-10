# Chia sẻ domain concept có chọn lọc và tránh shared kernel phình to

Trong hệ thống có nhiều bounded context, một số khái niệm có thể giống nhau, nhưng không phải mọi khái niệm trùng tên đều có cùng ý nghĩa nghiệp vụ. Sales có thể hiểu “Customer” là người đặt hàng; Billing hiểu “Account” là chủ thể chịu trách nhiệm thanh toán. Nếu ép hai context dùng chung một entity chỉ vì chúng cùng có tên hoặc cùng vài field, thay đổi ở một miền sẽ lan sang miền còn lại.

**Shared kernel chỉ nên chứa một phần nhỏ các khái niệm domain thực sự có cùng semantics và được các context cùng sở hữu.** Clean Architecture giúp giữ shared kernel độc lập với framework và các context; mỗi context phụ thuộc vào kernel theo chiều vào trong, còn kernel không phụ thuộc ngược lại. Với khái niệm chỉ cần trao đổi qua biên, dùng integration contract và anti-corruption layer thay vì chia sẻ domain model.

Bài thuộc chương **Mở rộng và tiến hóa** của module Clean Architecture. Nội dung hướng dẫn chọn khái niệm nên chia sẻ, giữ model riêng khi ngữ nghĩa khác nhau, tổ chức module, kiểm soát thay đổi và viết test để shared kernel không trở thành một module common chứa mọi thứ.

## 1. Vì sao không nên chia sẻ mọi domain concept?

Hai context có thể dùng cùng một từ nhưng mô hình hóa những quy tắc khác nhau. Ngược lại, hai khái niệm khác tên vẫn có thể chia sẻ một value object nhỏ nếu chúng có cùng định nghĩa và invariant.

| Khái niệm | Sales context | Billing context | Cách xử lý phù hợp |
| --- | --- | --- | --- |
| Customer | Người mua, địa chỉ giao hàng, lịch sử đặt hàng | Có thể không dùng Customer; cần tài khoản chịu trách nhiệm trả tiền | Giữ model riêng |
| Order | Đơn hàng với dòng hàng, giá tại thời điểm đặt và trạng thái fulfillment | Có thể chỉ cần tham chiếu đơn nguồn để lập hóa đơn | Không chia sẻ aggregate Order |
| Money | Số tiền và loại tiền, phép cộng cùng currency | Số tiền và loại tiền, phép cộng cùng currency | Có thể chia sẻ value object nếu semantics thực sự giống nhau |
| PaymentStatus | Trạng thái thu tiền của Sales checkout | Trạng thái đối soát/settlement của Billing | Giữ enum riêng |
| OrderPlaced | Sự kiện Sales thông báo đơn đã đặt | Input để Billing lập chứng từ | Chia sẻ integration contract có version, không chia sẻ aggregate |

Tên giống nhau không chứng minh rằng khái niệm giống nhau. Trước khi chia sẻ, cần hỏi: hai context có cùng định nghĩa, cùng invariant, cùng đơn vị, cùng quy tắc làm tròn, cùng vòng đời và cùng cách diễn giải lỗi không?

Nếu câu trả lời khác nhau, hãy giữ model riêng và chuyển đổi tại boundary.

## 2. Shared kernel là gì và nên chứa gì?

Shared kernel là một phần nhỏ của domain model được hai hoặc nhiều bounded context đồng ý cùng sử dụng và cùng chịu trách nhiệm thay đổi. Nó khác với thư viện tiện ích chung:

- Thành phần được chia sẻ có ý nghĩa nghiệp vụ rõ ràng.
- Các context đồng thuận về semantics và invariant.
- Thay đổi phải được phối hợp vì có thể ảnh hưởng tất cả consumer.
- Kernel không chứa logic đặc thù của một context.
- Kernel không phụ thuộc ngược vào context, database hoặc framework.

Một shared kernel hợp lý có thể chứa value object `Money` nếu các context dùng cùng semantics về amount và currency. Nó không nên chứa toàn bộ `Customer`, `Order`, `Invoice`, repository, use case, ORM entity hoặc các enum trạng thái riêng của từng miền.

### 2.1. Ví dụ value object Money dùng chung

Giả sử Sales và Billing đều cần biểu diễn một khoản tiền và cộng hai khoản cùng currency. Quy tắc làm tròn hóa đơn hoặc tính thuế vẫn thuộc từng context; shared kernel chỉ cung cấp biểu diễn và phép toán cơ bản:

```java
package com.example.sharedkernel.money;

import java.math.BigDecimal;
import java.util.Currency;
import java.util.Objects;

public record Money(BigDecimal amount, Currency currency) {
    public Money {
        Objects.requireNonNull(amount, "amount");
        Objects.requireNonNull(currency, "currency");
    }

    public Money add(Money other) {
        Objects.requireNonNull(other, "other");
        if (!currency.equals(other.currency)) {
            throw new IllegalArgumentException("CURRENCY_MISMATCH");
        }
        return new Money(amount.add(other.amount), currency);
    }
}
```

`Money` không tự áp dụng quy tắc làm tròn cho mọi context. Một số miền làm tròn theo dòng hàng, miền khác làm tròn sau khi cộng thuế hoặc theo quy định hóa đơn. Nếu đưa một chính sách làm tròn cụ thể vào kernel, các context còn lại có thể bị ép theo semantics không phù hợp.

Value object cũng không nên mang annotation JPA, Spring hoặc JSON framework. Adapter persistence và adapter giao tiếp chịu trách nhiệm chuyển đổi nó sang kiểu lưu trữ hoặc wire format.

### 2.2. Khi nào không nên đưa Money vào shared kernel?

Nếu Sales lưu giá theo đơn vị nhỏ nhất (ví dụ cent), Billing tính thuế theo precision cao rồi làm tròn theo hóa đơn, hai context có thể cần các type khác nhau. Khi đó có thể giữ `SalesPrice` và `BillingAmount` riêng, dù cả hai đều chứa `BigDecimal` và currency.

Đừng chia sẻ chỉ để tránh vài dòng mapping. Chi phí của một model chung là mọi context phải phối hợp khi semantics thay đổi.

## 3. Giữ model riêng khi ý nghĩa nghiệp vụ khác nhau

Giả sử Sales có `CustomerId`, còn Billing có `BillingAccountId`. Không nên tạo một entity `Customer` chung với hàng loạt field nullable để phục vụ cả hai.

Sales có thể cần:

Đây là hai public type trong cùng package; trong dự án Java, đặt chúng ở hai file riêng là `CustomerId.java` và `Customer.java`.

```java
package com.example.sales.domain.customer;

public record CustomerId(String value) {}

public record Customer(
        CustomerId id,
        String displayName,
        String shippingAddress) {}
```

Billing có thể cần:

Đặt hai public type trong hai file riêng là `BillingAccountId.java` và `BillingAccount.java`.

```java
package com.example.billing.domain.account;

public record BillingAccountId(String value) {}

public record BillingAccount(
        BillingAccountId id,
        String legalName,
        String taxNumber,
        String invoiceAddress) {}
```

Hai model có thể cùng tham chiếu một tổ chức ngoài đời, nhưng vòng đời và quy tắc khác nhau. Sales có thể cho phép đổi địa chỉ giao hàng theo từng đơn; Billing cần lưu địa chỉ pháp lý tại thời điểm phát hành hóa đơn. Nếu chia sẻ một `Customer` mutable, thay địa chỉ giao hàng có thể vô tình làm thay đổi dữ liệu hóa đơn.

**Giữ hai model riêng không có nghĩa là dữ liệu bị trùng sai.** Mỗi context sở hữu một biểu diễn phù hợp với policy của nó. Khi cần trao đổi, dùng ID/reference hoặc contract tại boundary.

## 4. Dùng integration contract và anti-corruption layer

Shared kernel dùng cho khái niệm domain có semantics chung. Integration contract dùng để trao đổi thông tin giữa context hoặc hệ thống. Hai thứ này có mục đích khác nhau.

Ví dụ Sales phát sự kiện `OrderPlacedV1`. Billing nhận contract đó rồi chuyển thành model riêng của Billing:

```java
package com.example.contracts.salesbilling;

import java.math.BigDecimal;

public record OrderPlacedV1(
        String eventId,
        String orderId,
        String buyerReference,
        BigDecimal totalAmount,
        String currencyCode) {}
```

Đây là contract tích hợp có version, không phải entity `Order` của Sales. Không để Billing import aggregate hoặc repository nội bộ của Sales.

Billing định nghĩa model của mình:

```java
package com.example.billing.domain.invoice;

import com.example.billing.domain.account.BillingAccountId;
import com.example.sharedkernel.money.Money;

public record InvoiceDraft(
        String sourceOrderReference,
        BillingAccountId accountId,
        Money total) {}
```

Anti-corruption layer nằm ở adapter của Billing, chịu trách nhiệm dịch contract bên ngoài sang model nội bộ:

```java
package com.example.billing.adapters.sales;

import com.example.contracts.salesbilling.OrderPlacedV1;
import com.example.billing.domain.account.BillingAccountId;
import com.example.billing.domain.invoice.InvoiceDraft;
import com.example.sharedkernel.money.Money;

import java.util.Currency;

public final class OrderPlacedMapper {
    public InvoiceDraft toInvoiceDraft(OrderPlacedV1 event) {
        return new InvoiceDraft(
                event.orderId(),
                new BillingAccountId(event.buyerReference()),
                new Money(
                        event.totalAmount(),
                        Currency.getInstance(event.currencyCode())));
    }
}
```

Trong ví dụ này, Billing chỉ hiểu `InvoiceDraft` và `BillingAccountId` của mình. Nếu Sales đổi cách lưu `Customer`, Billing không phải sửa theo; chỉ mapper/contract cần thay đổi nếu thông tin trao đổi thay đổi.

Nếu contract là message công khai, cần versioning và quy tắc tương thích consumer. Thêm field optional thường dễ tương thích hơn đổi tên field hoặc thay semantics của field hiện có. Với thay đổi breaking, phát version mới và duy trì consumer cũ trong thời gian chuyển đổi.

## 5. Hướng phụ thuộc và cách tổ chức module

Một shared kernel nên nằm ở vị trí trung lập. Các context phụ thuộc vào kernel; kernel không phụ thuộc vào Sales hoặc Billing. Contract tích hợp cũng là boundary độc lập, được quản lý theo ownership của producer/consumer.

```mermaid
flowchart TD
    SALES["Sales domain / application"]
    BILLING["Billing domain / application"]
    KERNEL["Shared kernel<br/>Money"]
    CONTRACT["Sales-Billing contract<br/>OrderPlacedV1"]
    SA["Sales adapter / publisher"]
    BA["Billing adapter / ACL"]
    SALES --> KERNEL
    BILLING --> KERNEL
    SALES --> SA
    SA --> CONTRACT
    BA --> CONTRACT
    BA --> BILLING
```

Một cấu trúc module có thể là:

```text
modules/
  shared-kernel/
    money/
      Money.java
  contracts-sales-billing/
    events/
      OrderPlacedV1.java
  sales/
    domain/
      customer/
      order/
    application/
    adapters/
  billing/
    domain/
      account/
      invoice/
    application/
    adapters/
      sales/
```

Không đặt mọi thứ dùng chung vào `common`, `core` hoặc `shared`. Tên module nên phản ánh trách nhiệm cụ thể, ví dụ `shared-kernel-money` nếu chỉ chia sẻ một nhóm khái niệm nhỏ, hoặc `contracts-sales-billing` cho schema tích hợp.

Với Gradle, context có thể phụ thuộc vào shared kernel:

```kotlin
dependencies {
    implementation(project(":shared-kernel"))
}
```

Nếu kiểu `Money` xuất hiện trong public API của một Java library và consumer cần thấy dependency đó trên compile classpath, dùng `api(project(":shared-kernel"))` với plugin `java-library`. Nếu kernel chỉ được dùng nội bộ, `implementation` thường phù hợp hơn.

## 6. Tiêu chí quyết định có chia sẻ hay không

Trước khi đưa một type vào shared kernel, đánh giá:

| Tiêu chí | Nên chia sẻ khi | Nên giữ riêng khi |
| --- | --- | --- |
| Ý nghĩa | Hai context định nghĩa giống nhau | Cùng tên nhưng khác trách nhiệm |
| Invariant | Cùng quy tắc hợp lệ | Validation/state transition khác nhau |
| Đơn vị và precision | Cùng currency, precision và semantics | Quy tắc làm tròn/tính toán khác nhau |
| Vòng đời | Cùng cách tạo, thay đổi và kết thúc | Lifecycle thuộc policy riêng |
| Tốc độ thay đổi | Ổn định và thay đổi hiếm | Một context thay đổi thường xuyên |
| Ownership | Có người/nhóm cùng chịu trách nhiệm | Không ai chịu trách nhiệm cho model chung |
| Lợi ích | Loại bỏ bất nhất thực sự | Chỉ giảm vài dòng code trùng lặp |

Một quy tắc thực dụng: chia sẻ value object nhỏ, bất biến, có semantics ổn định trước khi cân nhắc chia sẻ entity hoặc aggregate. Entity thường có identity, lifecycle và invariant gắn với context cụ thể nên rủi ro coupling cao hơn.

Không cần tạo shared kernel ngay từ ngày đầu. Bắt đầu bằng hai model riêng; chỉ trích xuất khái niệm khi đã có bằng chứng chúng thực sự đồng nghĩa và cần cùng một thay đổi.

## 7. Kiểm soát shared kernel không phình to

Shared kernel dễ trở thành “thùng đồ chung” khi mỗi nhóm thêm type chỉ vì thấy hữu ích ở nơi khác. Để giữ nó nhỏ:

1. **Yêu cầu lý do nghiệp vụ:** người đề xuất mô tả semantics và invariant chung, không chỉ nêu hai class có field giống nhau.
2. **Xác định owner:** có người chịu trách nhiệm review, version và phát hành kernel.
3. **Review consumer:** xác định context nào dùng type và tác động khi type thay đổi.
4. **Giữ dependency một chiều:** kernel không import context, ORM, web framework hoặc integration client.
5. **Không thêm tiện ích tùy tiện:** date formatter, HTTP client, repository generic và helper không phải domain concept chỉ vì nhiều module dùng.
6. **Có quy tắc deprecation:** type không còn dùng phải được gỡ theo lộ trình, không để API cũ tồn tại vô thời hạn.
7. **Theo dõi thay đổi:** nếu kernel thay đổi liên tục vì một context, xem xét tách type đó trở lại context sở hữu.

Khi shared kernel thay đổi, chạy test của chính kernel và test liên quan ở tất cả consumer. Với module độc lập phát hành, cần versioning và compatibility policy. Với monorepo cùng build, vẫn cần review impact và chạy các suite của context bị ảnh hưởng.

## 8. Kiểm thử shared kernel và ranh giới context

Test phải chứng minh semantics chung ổn định, mapper dịch đúng, và các context không phụ thuộc vào nội bộ của nhau.

### 8.1. Unit test cho value object chung

```java
package com.example.sharedkernel.money;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import java.math.BigDecimal;
import java.util.Currency;
import org.junit.jupiter.api.Test;

class MoneyTest {
    @Test
    void addsAmountsWithSameCurrency() {
        var usd = Currency.getInstance("USD");
        var total = new Money(new BigDecimal("10.25"), usd)
                .add(new Money(new BigDecimal("5.25"), usd));

        assertEquals(new BigDecimal("15.50"), total.amount());
        assertEquals(usd, total.currency());
    }

    @Test
    void rejectsAdditionAcrossCurrencies() {
        var usd = new Money(
                new BigDecimal("10.00"), Currency.getInstance("USD"));
        var eur = new Money(
                new BigDecimal("5.00"), Currency.getInstance("EUR"));

        assertThrows(IllegalArgumentException.class, () -> usd.add(eur));
    }
}
```

Đây là test cho semantics mà mọi context đã đồng ý dùng chung. Nếu một context muốn cộng khác currency bằng tỷ giá hoặc áp dụng rounding riêng, đó là policy của context hoặc một capability được định nghĩa rõ, không tự ý thêm vào `Money`.

### 8.2. Test anti-corruption mapper

```java
package com.example.billing.adapters.sales;

import static org.junit.jupiter.api.Assertions.assertEquals;

import com.example.contracts.salesbilling.OrderPlacedV1;
import java.math.BigDecimal;
import org.junit.jupiter.api.Test;

class OrderPlacedMapperTest {
    @Test
    void mapsSalesContractIntoBillingOwnedModel() {
        var event = new OrderPlacedV1(
                "event-1",
                "order-42",
                "buyer-7",
                new BigDecimal("125.50"),
                "USD");

        var draft = new OrderPlacedMapper().toInvoiceDraft(event);

        assertEquals("order-42", draft.sourceOrderReference());
        assertEquals("buyer-7", draft.accountId().value());
        assertEquals(new BigDecimal("125.50"), draft.total().amount());
        assertEquals("USD", draft.total().currency().getCurrencyCode());
    }
}
```

Test này kiểm tra mapping từ contract sang model Billing. Nếu contract đổi field hoặc semantics, test sẽ làm lộ thay đổi cần xử lý ở adapter, thay vì để dependency rò vào domain.

### 8.3. Architecture test ngăn shared kernel phụ thuộc context

```java
package com.example.architecture;

import com.tngtech.archunit.core.importer.ImportOption;
import com.tngtech.archunit.junit.AnalyzeClasses;
import com.tngtech.archunit.junit.ArchTest;
import com.tngtech.archunit.lang.ArchRule;

import static com.tngtech.archunit.lang.syntax.ArchRuleDefinition.noClasses;

@AnalyzeClasses(
        packages = "com.example",
        importOptions = ImportOption.DoNotIncludeTests.class)
class SharedKernelArchitectureTest {

    @ArchTest
    static final ArchRule shared_kernel_must_not_depend_on_contexts =
            noClasses()
                    .that().resideInAPackage("com.example.sharedkernel..")
                    .should().dependOnClassesThat().resideInAnyPackage(
                            "com.example.sales..",
                            "com.example.billing..",
                            "org.springframework..",
                            "jakarta.persistence..");
}
```

Có thể bổ sung rule cấm Sales import package nội bộ của Billing và ngược lại. Nếu hai context cần trao đổi, chỉ cho phép dependency tới integration contract hoặc gọi qua port/API được công bố.

```java
@ArchTest
static final ArchRule sales_must_not_depend_on_billing_domain =
        noClasses()
                .that().resideInAPackage("com.example.sales..")
                .should().dependOnClassesThat()
                .resideInAPackage("com.example.billing.domain..");

@ArchTest
static final ArchRule billing_must_not_depend_on_sales_domain =
        noClasses()
                .that().resideInAPackage("com.example.billing..")
                .should().dependOnClassesThat()
                .resideInAPackage("com.example.sales.domain..");
```

Đặt các rule trong cùng test class và điều chỉnh package pattern theo cấu trúc thật. Nếu Billing adapter đọc `OrderPlacedV1`, dependency đó đi tới `contracts.salesbilling`, không đi tới `sales.domain`.

### 8.4. Contract test cho message

Ngoài mapper unit test, có thể kiểm tra serialization của `OrderPlacedV1` và compatibility với payload đã phát hành. Lưu một số payload fixture đại diện, deserialize bằng consumer hiện tại và xác minh field bắt buộc, default và version. Không chỉ kiểm tra hai class Java cùng compile; consumer thực tế có thể dùng JSON/Avro/Protobuf schema khác.

## 9. Khi shared kernel đã trở nên quá lớn

Một số dấu hiệu cảnh báo:

- Kernel chứa nhiều entity hoặc aggregate có lifecycle khác nhau.
- Thay đổi cho một context thường xuyên buộc context khác nâng version.
- Các enum có nhiều trạng thái chỉ một context hiểu.
- Kernel phụ thuộc Spring, ORM, HTTP client hoặc database driver.
- Nhiều package `common`, `util`, `misc` xuất hiện mà không có ownership domain.
- Các context phải dùng field nullable hoặc optionals để phù hợp model của context khác.
- Test kernel cần dựng nhiều module hoặc hạ tầng để chạy.

Cách thu gọn:

1. Phân loại từng type theo context sở hữu semantics.
2. Di chuyển type đặc thù về context tương ứng.
3. Thay dependency trực tiếp bằng integration contract hoặc anti-corruption mapper.
4. Giữ lại chỉ các value object thật sự chung.
5. Chạy consumer tests và architecture tests trước khi phát hành thay đổi.
6. Xóa type cũ sau khi không còn consumer và đã có lộ trình tương thích.

Đừng tách một type khỏi kernel nếu các context thực sự dùng cùng invariant và thay đổi phối hợp là có chủ đích. Mục tiêu là kernel nhỏ và ổn định, không phải kernel rỗng bằng mọi giá.

## 10. Quy trình thêm một domain concept vào shared kernel

1. Mô tả khái niệm bằng ngôn ngữ nghiệp vụ và nêu context đang dùng nó.
2. So sánh definition, invariant, precision, lifecycle và error semantics.
3. Xác định type là domain concept hay chỉ là integration DTO/technical utility.
4. Viết unit test cho semantics chung trước khi xuất bản.
5. Xác định owner, consumer và quy tắc version/deprecation.
6. Đặt type trong package trung lập, không phụ thuộc context/framework.
7. Thêm architecture rule và chạy test ở mọi consumer.
8. Nếu một context có nhu cầu khác, giữ model riêng và viết mapper/ACL.
9. Theo dõi thay đổi sau phát hành; tách lại nếu shared semantics không còn đúng.

## 11. Bài tập thực hành

**Bài tập A — Chọn Money:** Sales và Billing đều có `Money`. Liệt kê currency, precision, rounding và phép toán mà mỗi context sử dụng. Quyết định phần nào thực sự có semantics chung; viết test cho shared behavior.

**Bài tập B — Tách Customer:** Sales dùng địa chỉ giao hàng, Billing dùng tên pháp lý và mã số thuế. Thiết kế hai model riêng và giải thích vì sao không nên tạo một Customer chung với nhiều field nullable.

**Bài tập C — Anti-corruption layer:** Viết mapper từ `OrderPlacedV1` sang `InvoiceDraft`. Test trường hợp currency không hợp lệ, buyer reference rỗng và payload version cũ.

**Bài tập D — Architecture rule:** Viết ArchUnit rule cấm `sharedkernel` phụ thuộc `sales`, `billing` và Spring/JPA. Tạo dependency vi phạm trong branch thử nghiệm để xác minh rule bắt được.

**Bài tập E — Shared kernel governance:** Đề xuất quy trình review khi thêm một value object, bao gồm owner, consumer, test, version và deprecation.

**Bài tập F — Thu gọn kernel:** Cho một shared module chứa `Money`, `Customer`, `OrderStatus`, `JpaBaseRepository`, `DateUtils` và `Invoice`. Phân loại type nào giữ lại, type nào chuyển về context hoặc integration boundary, kèm lý do.

### Câu hỏi tự kiểm tra

1. Shared kernel khác thư viện tiện ích chung như thế nào?
2. Vì sao cùng tên Customer không có nghĩa là cùng domain concept?
3. Những điều kiện nào cần đạt trước khi chia sẻ value object?
4. Vì sao aggregate và entity thường nên thuộc bounded context?
5. Shared kernel có được phụ thuộc vào Sales hoặc Billing không?
6. Integration contract khác shared domain model ở điểm nào?
7. Anti-corruption layer bảo vệ Billing khỏi thay đổi của Sales ra sao?
8. Khi nào nên giữ hai Money model riêng?
9. Ai nên sở hữu và review thay đổi shared kernel?
10. Vì sao common dễ trở thành nơi chứa mọi thứ?
11. Test nào bảo vệ semantics của shared value object?
12. ArchUnit có thể ngăn dependency sai chiều như thế nào?
13. Contract test cần kiểm tra gì ngoài việc hai class cùng compile?
14. Dấu hiệu nào cho thấy kernel đang phình to?
15. Khi nào nên tách một type ra khỏi shared kernel?

## 12. Kết luận

**Chia sẻ domain concept có chọn lọc và tránh shared kernel phình to** đòi hỏi phân biệt semantics chung với các model chỉ giống tên hoặc cấu trúc. Chỉ đưa vào kernel những khái niệm nhỏ, ổn định, có invariant được các context đồng thuận và có ownership rõ. Entity, aggregate, trạng thái và policy riêng nên ở lại bounded context sở hữu chúng.

Khi cần trao đổi giữa context, dùng integration contract có version và anti-corruption layer để chuyển đổi sang model nội bộ. Giữ dependency từ context vào kernel, không để kernel phụ thuộc ngược; bảo vệ ranh giới bằng unit, mapper, contract và architecture tests. Một shared kernel nhỏ, ổn định giúp giảm bất nhất mà không làm các context mất khả năng tiến hóa độc lập.
