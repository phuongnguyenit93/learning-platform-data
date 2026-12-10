# Đánh giá một yêu cầu thay đổi cụ thể để xác định số thành phần bị tác động

Review kiến trúc trước một thay đổi cần trả lời được ba câu hỏi: yêu cầu tác động tới quy tắc nghiệp vụ nào, các thành phần nào tham gia vào luồng đó và phạm vi kiểm thử nào đủ để phát hiện hồi quy. Đếm số file hoặc class được sửa không phản ánh đầy đủ ảnh hưởng. Một thay đổi có thể chỉ sửa một policy nhưng làm thay đổi dữ liệu lưu, số tiền gửi sang cổng thanh toán, response API và event mà hệ thống khác đang tiêu thụ.

Trong Clean Architecture, hãy lần theo luồng từ inbound adapter qua input port và use case, vào domain, rồi qua output port tới adapter. Dependency Rule cho biết hướng phụ thuộc; luồng thực thi cho biết những thành phần nào chịu ảnh hưởng khi hành vi thay đổi.

## 1. Chuyển yêu cầu thành điều kiện có thể kiểm chứng

Không bắt đầu bằng câu hỏi “sửa class nào?”. Trước hết, viết lại yêu cầu thành hành vi và tiêu chí chấp nhận. Ví dụ:

> Miễn phí vận chuyển cho đơn hàng có giá trị hàng hóa từ 1.000.000 VND trở lên, ngoại trừ các khu vực thuộc danh sách vùng xa. Phí vận chuyển được tính vào tổng tiền thanh toán và lưu cùng đơn hàng.

Các tiêu chí cần làm rõ:

- Ngưỡng 1.000.000 VND được tính trên subtotal trước phí vận chuyển và giảm giá hay sau giảm giá?
- Điều kiện là `>= 1.000.000` hay `> 1.000.000`?
- Vùng xa được xác định bằng mã khu vực nào và danh sách do ai quản lý?
- Đơn đã tạo trước thời điểm phát hành có giữ nguyên phí đã chốt không?
- Phí được hiển thị trong response, hóa đơn và event nào?
- Nếu yêu cầu thanh toán thất bại, phí có được tính lại khi retry không?

Các câu hỏi này ngăn việc review sai phạm vi. Nếu chưa xác định cách tính subtotal hoặc nguồn dữ liệu khu vực, đó là điểm chưa rõ của yêu cầu, không nên tự suy đoán trong implementation.

## 2. Lần theo luồng thực thi và đồ thị phụ thuộc

Vẽ đường đi của một request cụ thể. Ví dụ checkout có thể đi qua các thành phần sau:

```mermaid
flowchart LR
    A[HTTP Controller] --> B[Checkout Input Port]
    B --> C[Checkout Use Case]
    C --> D[ShippingFeePolicy]
    C --> E[Order Aggregate]
    C --> F[Payment Port]
    C --> G[Order Repository Port]
    F --> H[Payment Adapter]
    G --> I[Persistence Adapter]
    C --> J[Output Presenter / Outbox]
```

Hai góc nhìn cần được kết hợp:

- **Dependency graph:** class hoặc module nào tham chiếu tới hợp đồng của thành phần nào? Nó giúp phát hiện dependency ngược, module dùng chung và fan-out.
- **Runtime flow:** request thực sự gọi qua những thành phần nào, tạo side effect nào và phát dữ liệu tới consumer nào? Nó giúp tìm adapter, event handler và hệ thống ngoài có thể không xuất hiện trong dependency graph tĩnh.

Chỉ đọc class được sửa thường bỏ sót consumer của event, mapper persistence, serializer, job nền hoặc dashboard đang dựa vào metric cũ. Hãy đọc caller của use case, implementation của các port và nơi tiêu thụ output liên quan.

## 3. Phân loại thành phần theo mức độ tác động

Không gộp mọi ảnh hưởng thành một con số duy nhất. Dùng các nhóm sau:

| Nhóm | Ý nghĩa | Ví dụ trong thay đổi phí vận chuyển |
| --- | --- | --- |
| Trực tiếp | Nơi chứa quy tắc hoặc logic cần đổi | `ShippingFeePolicy` |
| Điều phối | Nơi gọi policy và kết hợp kết quả vào use case | `CheckoutUseCase`, `Order` |
| Dữ liệu | Nơi lưu, đọc và ánh xạ giá trị đã chốt | Repository adapter, database mapping |
| Tích hợp | Nơi gửi hoặc nhận giá trị qua boundary | Payment adapter, outbox/event consumer |
| Giao diện | Nơi trình bày kết quả cho actor | Response DTO, presenter, hóa đơn |
| Vận hành | Nơi theo dõi hoặc cấu hình hành vi | Feature flag, cấu hình vùng, metric, alert |

Một thành phần có thể chỉ cần kiểm thử hồi quy mà không cần sửa code. Ghi riêng hai cột **có thay đổi mã** và **cần xác minh hành vi** để tránh đánh giá thấp phạm vi.

## 4. Ví dụ lập impact matrix

Giả sử hệ thống hiện tại đã có `shippingFee`, `grandTotal`, payment port, order repository và trường phí trong response. Yêu cầu mới chỉ thay đổi cách xác định phí. Với giả định này, review có thể lập bảng:

| Thành phần | Tác động | Sửa mã? | Bằng chứng cần có |
| --- | --- | --- | --- |
| `ShippingFeePolicy` | Quy tắc miễn phí theo ngưỡng và vùng ngoại lệ | Có | Unit test ở dưới ngưỡng, đúng ngưỡng và vùng ngoại lệ |
| `CheckoutUseCase` | Dùng phí mới khi tính tổng thanh toán | Có nếu đang tính phí inline | Test xác nhận payment port nhận đúng tổng tiền |
| `Order` aggregate | Lưu snapshot phí đã áp dụng | Có nếu chưa lưu snapshot | Test xác nhận phí không đổi sau khi policy được cập nhật |
| Persistence adapter | Đọc/ghi phí đã chốt | Có nếu thiếu mapping hoặc cột | Integration test round-trip sau flush/clear |
| Payment adapter | Nhận tổng tiền đã gồm phí | Thường không đổi interface | Contract test xác nhận amount và currency gửi đi |
| Presenter/API response | Hiển thị phí và tổng tiền | Không nếu response đã có field | API test xác nhận giá trị và định dạng |
| Outbox/event consumer | Dữ liệu phí trong event và báo cáo downstream | Có nếu event thiếu field; nếu không thì test tương thích | Event contract test và kiểm tra consumer |

Trong ví dụ này có **7 thành phần cần review**. Có thể chỉ có 2–4 thành phần phải sửa mã tùy trạng thái hiện tại; các thành phần còn lại vẫn cần kiểm thử vì giá trị quan sát được đã thay đổi. Con số cuối cùng phải dựa trên codebase và các caller thực tế, không lấy bảng ví dụ làm số mặc định.

## 5. Dùng test để chứng minh phạm vi tác động

Test domain tập trung vào quy tắc mới. Ví dụ đơn giản hóa policy bằng `BigDecimal` và mã vùng:

```java
import java.math.BigDecimal;
import java.util.Set;

final class ShippingFeePolicy {
    private final BigDecimal freeShippingThreshold;
    private final BigDecimal standardFee;
    private final Set<String> remoteZones;

    ShippingFeePolicy(BigDecimal freeShippingThreshold,
                      BigDecimal standardFee, Set<String> remoteZones) {
        this.freeShippingThreshold = freeShippingThreshold;
        this.standardFee = standardFee;
        this.remoteZones = Set.copyOf(remoteZones);
    }

    BigDecimal feeFor(BigDecimal merchandiseSubtotal, String zoneCode) {
        if (merchandiseSubtotal.compareTo(freeShippingThreshold) >= 0
                && !remoteZones.contains(zoneCode)) {
            return BigDecimal.ZERO;
        }
        return standardFee;
    }
}
```

Các test biên xác nhận điều kiện chính xác và ngoại lệ:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import java.math.BigDecimal;
import java.util.Set;
import org.junit.jupiter.api.Test;

class ShippingFeePolicyTest {
    private final ShippingFeePolicy policy = new ShippingFeePolicy(
        new BigDecimal("1000000"), new BigDecimal("30000"), Set.of("REMOTE-01")
    );

    @Test
    void charges_standard_fee_below_threshold() {
        assertEquals(new BigDecimal("30000"),
            policy.feeFor(new BigDecimal("999999"), "CITY-01"));
    }

    @Test
    void waives_fee_at_threshold_for_regular_zone() {
        assertEquals(new BigDecimal("0"),
            policy.feeFor(new BigDecimal("1000000"), "CITY-01"));
    }

    @Test
    void keeps_fee_for_remote_zone_even_above_threshold() {
        assertEquals(new BigDecimal("30000"),
            policy.feeFor(new BigDecimal("1500000"), "REMOTE-01"));
    }
}
```

Use case test kiểm tra policy ảnh hưởng đúng tới payment port và repository:

```java
@Test
void payment_receives_total_after_shipping_fee_is_applied() {
    var policy = new ShippingFeePolicy(
        new BigDecimal("1000000"), new BigDecimal("30000"), Set.of("REMOTE-01")
    );
    var payments = new FakePaymentPort();
    var orders = new FakeOrderRepository();
    var useCase = new CheckoutUseCase(policy, payments, orders);

    useCase.checkout(orderWithSubtotal("900000"), "CITY-01");

    assertEquals(new BigDecimal("930000"), payments.lastAmount());
    assertEquals(new BigDecimal("30000"), orders.savedOrder().shippingFee());
}
```

`FakePaymentPort`, `FakeOrderRepository`, `CheckoutUseCase` và fixture `orderWithSubtotal` đại diện cho các port/use case của ví dụ; chúng cần khớp với API thực tế của dự án. Test này chứng minh việc điều phối. Integration test riêng phải xác nhận persistence mapping, transaction và adapter thanh toán thật gửi đúng amount. Không dùng fake để kết luận database hoặc provider đã hoạt động đúng.

## 6. Đánh giá ảnh hưởng tới hợp đồng và dữ liệu

Với mỗi boundary, hãy kiểm tra:

- **Input contract:** có field mới, validation mới hoặc thay đổi ý nghĩa field hiện tại không?
- **Output contract:** response, event, report hoặc invoice có thay đổi giá trị hay schema không?
- **Persistence:** giá trị mới có cần migration, backfill hoặc snapshot theo thời điểm không?
- **Compatibility:** consumer cũ có đọc được event/response mới không? Có cần versioning hoặc default value không?
- **Idempotency:** retry có dùng lại giá trị đã chốt hay tính lại theo policy mới?
- **Security:** thay đổi có mở thêm dữ liệu, quyền truy cập hoặc cấu hình nhạy cảm không?

Đặc biệt, phí đã chốt của một đơn không nên tự thay đổi khi cấu hình policy thay đổi trong tương lai. Lưu snapshot phí và các dữ kiện cần giải thích quyết định (ví dụ mã vùng, phiên bản policy hoặc lý do miễn phí) nếu nghiệp vụ cần kiểm toán. Không nhất thiết lưu toàn bộ cấu hình; chỉ lưu dữ liệu cần để giải thích kết quả sau này.

## 7. Ước lượng rủi ro, không chỉ đếm thành phần

Hai thay đổi cùng tác động tới bảy thành phần có thể có mức rủi ro rất khác nhau. Đánh giá thêm:

- **Fan-out:** một thay đổi có bao nhiêu consumer hoặc module phụ thuộc?
- **Criticality:** thành phần liên quan tới tiền, quyền truy cập, dữ liệu không thể khôi phục hay quy trình cốt lõi ở mức nào?
- **Consistency:** có transaction xuyên adapter, event bất đồng bộ hoặc retry không?
- **Uncertainty:** có dependency động, tài liệu thiếu hoặc consumer ngoài nhóm không?
- **Reversibility:** có thể rollback code/config dễ dàng không, hay đã phát sinh side effect không thể đảo ngược?

Có thể dùng thang thấp/vừa/cao cho từng chiều để thống nhất review. Nếu fan-out, criticality hoặc uncertainty cao, mở rộng contract test, integration test và kế hoạch rollout. Không nên dùng một điểm số tổng hợp để thay thế thảo luận về rủi ro cụ thể.

## 8. Ghi lại kết quả review

Một bản ghi ngắn trong pull request hoặc ADR nên có:

1. Yêu cầu và tiêu chí chấp nhận đã thống nhất.
2. Sơ đồ luồng trước/sau và danh sách thành phần trực tiếp, gián tiếp.
3. Thành phần sẽ sửa mã và thành phần chỉ cần xác minh.
4. Thay đổi contract, schema, event, cấu hình hoặc quyền truy cập.
5. Test cần chạy ở domain, use case, adapter, contract và end-to-end.
6. Rủi ro còn lại, rollout, quan sát và cách phục hồi.

Ví dụ kết luận review: “Thay đổi tác động tới 7 thành phần trong checkout; dự kiến sửa policy, use case và snapshot order. Payment adapter, presenter, persistence mapping và event consumer cần regression/contract tests. Không đổi schema API; phí đã chốt tiếp tục giữ nguyên. Rủi ro chính là cấu hình vùng xa và retry checkout.” Kết luận này giúp reviewer biết phạm vi và bằng chứng cần kiểm tra.

## 9. Checklist trước khi duyệt thay đổi

- Yêu cầu đã được chuyển thành tiêu chí chấp nhận rõ ràng, gồm cả giá trị biên và ngoại lệ.
- Đã lần theo caller, use case, domain, output port, adapter, event consumer và dữ liệu.
- Impact matrix phân biệt thành phần sửa mã với thành phần cần kiểm thử.
- Số thành phần được đếm theo module/runtime boundary, không theo số file.
- Contract, persistence, retry, idempotency và tương thích ngược đã được xem xét.
- Có unit test cho quy tắc, use case test cho điều phối và integration/contract test cho adapter.
- Rủi ro fan-out, criticality, uncertainty và khả năng rollback được ghi nhận.

Review kiến trúc tốt tạo ra một bản đồ tác động có bằng chứng. Khi kết hợp dependency graph với runtime flow, impact matrix và test theo từng boundary, nhóm có thể ước lượng phạm vi thay đổi thực tế, phát hiện consumer bị bỏ sót và chọn mức kiểm thử phù hợp trước khi triển khai.
