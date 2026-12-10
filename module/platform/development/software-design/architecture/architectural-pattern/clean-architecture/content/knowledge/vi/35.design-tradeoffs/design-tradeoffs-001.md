# Cân bằng tốc độ triển khai ban đầu với chi phí thay đổi về sau

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Nhận diện khi nào triển khai trực tiếp giúp giao hàng nhanh và khi nào nó tạo coupling đắt đỏ.
- Ước lượng chi phí thay đổi dựa trên độ biến động, phạm vi ảnh hưởng và hậu quả khi sửa sai.
- Chọn boundary, port và adapter tại những điểm có khả năng thay đổi thực sự.
- Tránh cả hai cực: kiến trúc quá đơn giản khiến thay đổi lan rộng và kiến trúc quá trừu tượng làm chậm mọi thay đổi.
- Tái cấu trúc từng bước và dùng test để giữ hành vi khi cấu trúc được cải thiện.

Clean Architecture không yêu cầu mọi chức năng phải có nhiều lớp hoặc interface riêng. Mục tiêu là bảo vệ chính sách nghiệp vụ khỏi những chi tiết có khả năng thay đổi, như framework, database, nhà cung cấp và giao thức. Thiết kế tốt cân bằng chi phí giao hàng hôm nay với chi phí sửa đổi, kiểm thử và vận hành trong vòng đời hệ thống.

## 1. Nhìn tổng chi phí thay vì chỉ nhìn thời gian viết lần đầu

Một giải pháp có ít dòng code có thể nhanh lúc đầu nhưng đắt khi yêu cầu thay đổi. Ngược lại, tạo nhiều port, adapter và abstraction cho một quy tắc ổn định có thể khiến tính năng đơn giản mất nhiều thời gian hơn mà không giảm rủi ro đáng kể.

Có thể suy nghĩ về tổng chi phí vòng đời như sau:

\[
C_{\text{total}} =
C_{\text{initial}} +
C_{\text{change}} +
C_{\text{test}} +
C_{\text{operation}}
\]

Đây là mô hình tư duy, không phải công thức dự báo chính xác. Khi đánh giá một quyết định, hãy hỏi:

- **Tần suất thay đổi:** quy tắc hoặc công nghệ này có thường đổi không?
- **Phạm vi ảnh hưởng:** một thay đổi sẽ chạm bao nhiêu module, adapter, test và nhóm triển khai?
- **Chi phí sửa sai:** lỗi có gây mất tiền, sai dữ liệu, vi phạm hợp đồng hoặc gián đoạn dịch vụ không?
- **Khả năng đảo ngược:** có thể thay đổi sau này bằng một bước nhỏ hay phải migrate dữ liệu, phối hợp nhiều service?
- **Độ bất định:** nhóm đã hiểu rõ yêu cầu và công nghệ chưa, hay đang thử nghiệm?

Một thay đổi ít xảy ra nhưng có hậu quả lớn vẫn có thể đáng được bảo vệ bằng boundary và test. Ngược lại, một thay đổi thường xuyên nhưng phạm vi nhỏ, dễ đảo ngược có thể không cần abstraction phức tạp.

## 2. Chọn nơi đầu tư boundary theo độ biến động

Boundary hữu ích nhất khi nó ngăn một loại thay đổi lan vào chính sách bên trong. Một số điểm thường biến động hơn phần còn lại:

| Thành phần | Khả năng thay đổi thường gặp | Đầu tư phù hợp |
|---|---|---|
| Quy tắc tính phí, hoàn tiền, quyền truy cập | Thay theo chính sách và sản phẩm | Domain model/policy rõ ràng, unit test |
| Payment, shipping, identity provider | Thay theo nhà cung cấp và hợp đồng bên ngoài | Output port, adapter mapping, contract test |
| HTTP framework hoặc database | Có thể đổi theo nền tảng/vận hành | Giữ dependency ở adapter; không cần tạo abstraction cho mọi API |
| Màn hình nội bộ ít thay đổi | Thường đổi cùng sản phẩm | Giữ presentation đơn giản, tránh thêm layer không có trách nhiệm riêng |
| Quy trình thử nghiệm chưa ổn định | Yêu cầu còn thay đổi nhanh | Thiết kế có thể bỏ hoặc thay, ghi rõ giả định và giới hạn phạm vi |

Không cần tạo một interface cho mỗi class. Một boundary đáng có khi nó thể hiện một khả năng mà application cần, che giấu một công nghệ có thể thay, hoặc cho phép kiểm thử một quyết định nghiệp vụ độc lập.

Ví dụ, ShippingQuotePort có ý nghĩa vì use case cần lấy báo giá vận chuyển. Một interface StringFormatter chỉ bọc một hàm format không có lý do thay đổi riêng thường không tạo ra giá trị tương xứng.

## 3. Ví dụ: triển khai nhanh khi chỉ có một nhà cung cấp

Giả sử phiên bản đầu của checkout chỉ dùng một nhà cung cấp vận chuyển. Cách viết trực tiếp có thể trông như sau:

~~~java
public final class CheckoutService {
    private final VendorShippingClient shippingClient;

    public CheckoutService(VendorShippingClient shippingClient) {
        this.shippingClient = shippingClient;
    }

    public CheckoutResult checkout(CheckoutCommand command) {
        VendorQuote quote = shippingClient.quote(
            command.postalCode(),
            command.totalWeight()
        );

        if (quote.amount().compareTo(command.maxShippingFee()) > 0) {
            throw new ShippingFeeTooHigh();
        }

        return new CheckoutResult(
            quote.amount(),
            quote.currency(),
            quote.estimatedDays()
        );
    }
}
~~~

Cách này có chi phí ban đầu thấp, phù hợp với một prototype ngắn hạn hoặc một luồng nội bộ có phạm vi hẹp. Nhưng CheckoutService đang biết:

- Kiểu response riêng của nhà cung cấp.
- Tên field và đơn vị mà SDK sử dụng.
- Cách gọi API bên ngoài.
- Chính sách giới hạn phí vận chuyển.

Khi nhà cung cấp đổi SDK hoặc thêm nhà cung cấp thứ hai, thay đổi sẽ chạm vào use case. Test use case cũng phải dựng object của vendor hoặc mock SDK. Nếu nhiều use case làm tương tự, mỗi nơi có thể ánh xạ response và xử lý lỗi theo một cách khác nhau.

## 4. Tách phần dễ biến động mà vẫn giữ thiết kế nhỏ

Khi tích hợp vận chuyển trở thành dependency quan trọng, hãy đặt port theo ngôn ngữ của application. Chỉ những kiểu nội bộ cần thiết đi qua boundary:

~~~java
package com.acme.shop.checkout.application.port.out;

public interface ShippingQuotePort {
    ShippingQuote quote(ShippingRequest request);
}
~~~

~~~java
package com.acme.shop.checkout.application.port.out;

import java.math.BigDecimal;

public record ShippingRequest(String postalCode, BigDecimal weightKg) {}
~~~

~~~java
package com.acme.shop.checkout.application.port.out;

import java.math.BigDecimal;
import java.util.Currency;

public record ShippingQuote(
    BigDecimal amount,
    Currency currency,
    int estimatedDays
) {}
~~~

Use case phụ thuộc vào port và giữ chính sách checkout trong application/domain:

~~~java
package com.acme.shop.checkout.application.service;

import com.acme.shop.checkout.application.CheckoutCommand;
import com.acme.shop.checkout.application.CheckoutResult;
import com.acme.shop.checkout.application.ShippingFeeTooHigh;
import com.acme.shop.checkout.application.port.out.ShippingQuote;
import com.acme.shop.checkout.application.port.out.ShippingQuotePort;
import com.acme.shop.checkout.application.port.out.ShippingRequest;

public final class CheckoutService {
    private final ShippingQuotePort shipping;

    public CheckoutService(ShippingQuotePort shipping) {
        this.shipping = shipping;
    }

    public CheckoutResult checkout(CheckoutCommand command) {
        ShippingQuote quote = shipping.quote(
            new ShippingRequest(
                command.postalCode(),
                command.totalWeight()
            )
        );

        // Ví dụ giả định quote và giới hạn phí dùng cùng currency.
        if (quote.amount().compareTo(command.maxShippingFee()) > 0) {
            throw new ShippingFeeTooHigh();
        }

        return new CheckoutResult(
            quote.amount(),
            quote.currency(),
            quote.estimatedDays()
        );
    }
}
~~~

Trong ví dụ, command.maxShippingFee() là số tiền cùng currency với báo giá. Nếu checkout hỗ trợ nhiều currency, hãy dùng kiểu Money chứa cả amount và currency, rồi kiểm tra cùng loại tiền hoặc chuyển đổi qua một policy/port tỷ giá trước khi so sánh.

Adapter ngoài chuyển đổi schema của vendor:

~~~java
package com.acme.shop.checkout.adapter.out.shipping;

import com.acme.shop.checkout.application.port.out.ShippingQuote;
import com.acme.shop.checkout.application.port.out.ShippingQuotePort;
import com.acme.shop.checkout.application.port.out.ShippingRequest;
import com.vendor.shipping.VendorQuote;
import com.vendor.shipping.VendorShippingClient;
import java.util.Currency;

final class VendorShippingAdapter implements ShippingQuotePort {
    private final VendorShippingClient client;

    VendorShippingAdapter(VendorShippingClient client) {
        this.client = client;
    }

    @Override
    public ShippingQuote quote(ShippingRequest request) {
        VendorQuote response = client.getQuote(
            request.postalCode(),
            request.weightKg()
        );

        return new ShippingQuote(
            response.totalFee(),
            Currency.getInstance(response.currencyCode()),
            response.etaInDays()
        );
    }
}
~~~

Khi có nhà cung cấp thứ hai, tạo adapter mới triển khai cùng port. Khi provider đổi tên field hoặc SDK, chỉ adapter tương ứng cần thay đổi nếu ý nghĩa nghiệp vụ không đổi. Nếu provider mới dùng cách tính phí khác về bản chất, hãy xem lại chính sách và contract; đừng che giấu một khác biệt nghiệp vụ bằng mapper đơn thuần.

Đây là một boundary có chủ đích. Nó có chi phí: interface, model nội bộ, mapper, wiring và test. Khoản đầu tư hợp lý khi khả năng đổi provider hoặc kiểm soát hợp đồng quan trọng hơn chi phí thêm indirection.

## 5. Không trừu tượng hóa quá sớm

Abstraction cũng có chi phí:

- Phải duy trì thêm interface, implementation, mapper và cấu hình.
- Người mới cần lần theo nhiều lớp để hiểu một hành vi đơn giản.
- Một abstraction quá tổng quát có thể che mất khác biệt giữa các provider.
- Mỗi lần thay đổi có thể phải cập nhật nhiều file dù chỉ có một implementation.
- Mock quá nhiều khiến test xác minh cấu trúc gọi hàm thay vì hành vi quan trọng.

Nếu chỉ có một provider, yêu cầu ổn định và việc thay thế rất dễ, có thể bắt đầu bằng một adapter cụ thể đặt ở package ngoài. Chưa cần thiết kế hệ plugin hoặc nhiều tầng factory. Tuy nhiên, đừng để DTO vendor lọt vào domain/application; package boundary và mapping tối thiểu đã có thể giảm coupling.

Khi cần test use case độc lập, một interface nhỏ tại output port thường đủ. Không cần tạo thêm ShippingQuoteServiceFactory, ShippingQuoteManager, ShippingQuoteProviderRegistry nếu chưa có nhu cầu chọn provider hoặc quản lý vòng đời riêng.

## 6. Dùng test để đo giá trị của boundary

Một boundary tốt giúp kiểm thử use case bằng dữ liệu nội bộ, không cần khởi động vendor SDK hoặc gọi mạng. Test nên tập trung vào chính sách và kết quả:

~~~java
package com.acme.shop.checkout.application.service;

import com.acme.shop.checkout.application.CheckoutFixtures;
import com.acme.shop.checkout.application.ShippingFeeTooHigh;
import com.acme.shop.checkout.application.port.out.ShippingQuote;
import com.acme.shop.checkout.application.port.out.ShippingQuotePort;
import org.junit.jupiter.api.Test;
import java.math.BigDecimal;
import java.util.Currency;
import static org.junit.jupiter.api.Assertions.assertThrows;

@Test
void rejectsCheckoutWhenShippingFeeExceedsLimit() {
    ShippingQuotePort shipping = request ->
        new ShippingQuote(
            new BigDecimal("90000"),
            Currency.getInstance("VND"),
            3
        );

    var service = new CheckoutService(shipping);
    var command = CheckoutFixtures.commandWithMaxShippingFee(
        new BigDecimal("70000")
    );

    assertThrows(
        ShippingFeeTooHigh.class,
        () -> service.checkout(command)
    );
}
~~~

Test adapter kiểm tra mapping riêng biệt, ví dụ response vendor được đổi đúng thành đơn vị và currency nội bộ. Nếu provider công bố OpenAPI hoặc sandbox, bổ sung contract/integration test để xác minh adapter phù hợp hợp đồng thật.

Một bộ test cân bằng thường gồm:

| Test | Điều cần bảo vệ | Có cần framework thật? |
|---|---|---|
| Domain policy test | Quy tắc phí, giới hạn, trạng thái | Không |
| Use case test | Điều phối port và kết quả nghiệp vụ | Không |
| Adapter test | Mapping request/response và lỗi provider | Mock HTTP hoặc sandbox |
| Persistence integration test | Transaction, constraint và mapping dữ liệu | Có database test |
| End-to-end smoke test | Wiring và một số luồng quan trọng | Có, nhưng số lượng hạn chế |

Nếu test use case phải mock quá nhiều chi tiết SDK, đó là dấu hiệu boundary chưa đúng hoặc use case đang ôm quá nhiều trách nhiệm. Nếu test chỉ kiểm tra rằng repository.save() được gọi mà không xác minh kết quả nghiệp vụ, hãy bổ sung assertion có ý nghĩa hơn.

## 7. Đánh giá trade-off bằng một quyết định cụ thể

Trước khi thêm abstraction, ghi ngắn gọn quyết định và giả định:

| Câu hỏi | Ví dụ đánh giá tích hợp shipping |
|---|---|
| Điều gì có thể thay đổi? | Provider, schema response, chính sách phí |
| Tần suất dự kiến? | Provider có thể thay; chính sách phí đổi theo quý |
| Phạm vi nếu không có boundary? | Checkout, admin quote và order review cùng phụ thuộc SDK |
| Hậu quả khi sai? | Báo phí sai, checkout thất bại hoặc charge sai |
| Chi phí boundary? | Một port, model nội bộ, adapter mapping và contract test |
| Quyết định | Tách provider qua một port; giữ một adapter cụ thể ban đầu |
| Khi nào xem xét lại? | Thêm provider, thêm channel checkout hoặc thay hợp đồng phí |

Không cần dự báo chính xác số lần thay đổi. Mục đích là làm rõ lý do đầu tư và điều kiện khiến quyết định cần xem xét lại. Một decision record ngắn giúp nhóm hiểu tại sao có abstraction và tránh giữ nó chỉ vì kiến trúc đã thiết kế như vậy.

## 8. Lộ trình tăng dần thay vì xây toàn bộ kiến trúc trước

Có thể tiến hóa một hệ thống theo từng bước:

1. **Bắt đầu với luồng nhỏ nhất:** triển khai use case và adapter cần thiết để xác nhận giá trị sản phẩm.
2. **Giữ công nghệ ở rìa:** không để entity/use case import kiểu framework hoặc DTO provider.
3. **Tách port khi có lý do:** dependency khó thay, cần test độc lập, có nhiều implementation hoặc có hợp đồng ngoài.
4. **Bổ sung test tại boundary:** unit test cho policy/use case, contract test cho adapter.
5. **Theo dõi điểm đau thực tế:** thay đổi thường xuyên, regression, thời gian build/test, phối hợp deploy và lỗi production.
6. **Tái cấu trúc phần có bằng chứng:** trích port, gom module hoặc thêm adapter khi chi phí hiện tại đã rõ.
7. **Xem lại quyết định định kỳ:** bỏ abstraction không còn giá trị hoặc đầu tư thêm khi rủi ro tăng.

Có thể dùng modular monolith để giữ ranh giới module rõ ràng mà chưa phải trả chi phí vận hành distributed system. Chỉ tách microservice khi nhu cầu triển khai, ownership, scale hoặc cách ly lỗi đủ mạnh để bù chi phí mạng, dữ liệu phân tán và vận hành.

## 9. Dấu hiệu thiết kế đang nghiêng về một phía

| Dấu hiệu | Có thể đang gặp vấn đề | Hành động |
|---|---|---|
| Đổi SDK phải sửa nhiều use case | Coupling với vendor lan vào trong | Tạo hoặc sửa output port và adapter |
| Một quy tắc nghiệp vụ lặp ở controller và job | Policy chưa có chủ sở hữu rõ | Đưa quy tắc vào domain/application |
| Tính năng đơn giản cần sửa hàng chục file | Abstraction quá mịn hoặc phân lớp máy móc | Gộp phần không có trách nhiệm độc lập |
| Test cần database/network cho mọi thay đổi | Boundary khó thay thế | Tạo fake/adapter test theo nhu cầu |
| Interface chỉ có một implementation ổn định và không có lý do thay | Abstraction có thể chưa đem lại giá trị | Cân nhắc giữ implementation cụ thể ở adapter |
| Thay đổi schema ngoài gây regression nhiều nơi | Anti-corruption mapping chưa tập trung | Chuẩn hóa DTO/mapping trong adapter |
| Tách service làm tăng lỗi vận hành và phối hợp | Distributed boundary chưa có lợi ích đủ lớn | Cân nhắc modular monolith |

Không nên dùng số lượng interface hoặc số layer làm thước đo chất lượng. Hãy đo khả năng thay đổi: một yêu cầu mới cần sửa bao nhiêu phần không liên quan, test có chạy độc lập được không, và thay đổi có thể triển khai an toàn đến đâu.

## 10. Checklist review

- [ ] Quyết định kiến trúc nêu rõ vấn đề thay đổi cần bảo vệ.
- [ ] Boundary đặt tại điểm biến động hoặc có hậu quả thay đổi lớn.
- [ ] Domain/application không phụ thuộc framework, SDK hoặc DTO bên ngoài.
- [ ] Port mô tả khả năng nghiệp vụ, không sao chép API vendor.
- [ ] Không tạo abstraction chỉ để bọc một lời gọi đơn giản không có lý do thay đổi.
- [ ] Test use case độc lập với network/database khi phù hợp.
- [ ] Adapter có test mapping và contract cho dependency bên ngoài.
- [ ] Chi phí thêm layer được so sánh với chi phí thay đổi dự kiến.
- [ ] Có tiêu chí cụ thể để xem xét lại quyết định.
- [ ] Ưu tiên modular monolith trước khi tách service nếu chưa có nhu cầu vận hành rõ.

## 11. Bài tập vận dụng

Một ứng dụng bán hàng ban đầu chỉ dùng một nhà cung cấp vận chuyển. Checkout gọi SDK trực tiếp để lấy báo giá. Nay doanh nghiệp dự kiến thêm provider thứ hai, thay đổi quy tắc giới hạn phí theo khu vực và cần chạy unit test không gọi mạng. Nhóm có thời hạn giao hàng ngắn và không muốn xây một framework plugin tổng quát.

Hãy đề xuất thiết kế cân bằng theo Clean Architecture.

Trong bài làm:

1. Xác định phần nào có thể giữ đơn giản và phần nào cần boundary.
2. Thiết kế ShippingQuotePort cùng model nội bộ tối thiểu.
3. Chỉ ra trách nhiệm của từng provider adapter và vị trí đặt quy tắc giới hạn phí.
4. Viết unit test cho use case khi phí vượt giới hạn và nêu contract test cho adapter.
5. So sánh chi phí thêm port/mapper/test với rủi ro giữ SDK trong use case.
6. Đề xuất các dấu hiệu khiến nhóm cần xem xét lại kiến trúc, chẳng hạn provider thứ ba hoặc nhiều use case cùng cần báo giá.

Một thiết kế tốt phải giao được tính năng sớm, giữ chính sách nghiệp vụ độc lập với nhà cung cấp và chỉ trả chi phí abstraction tại những boundary có lý do thay đổi rõ ràng.
