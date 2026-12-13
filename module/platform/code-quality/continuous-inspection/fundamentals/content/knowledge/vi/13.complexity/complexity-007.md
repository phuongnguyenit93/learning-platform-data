# Refactor điều kiện, tách trách nhiệm và làm rõ tên gọi

Độ phức tạp của mã thường tăng khi một hàm chứa nhiều điều kiện lồng nhau, nhiều trách nhiệm và các tên gọi không diễn đạt được ý nghĩa nghiệp vụ. Người đọc phải lần theo nhiều nhánh để hiểu một quyết định đơn giản; người viết cũng khó biết cần sửa ở đâu khi quy tắc thay đổi.

Refactor là quá trình cải thiện cấu trúc bên trong của mã mà vẫn giữ nguyên hành vi quan sát được. Với mã có nhiều nhánh điều kiện, ba hướng thường đem lại hiệu quả là **làm phẳng luồng điều khiển**, **tách các trách nhiệm khác nhau** và **đặt tên theo ý nghĩa nghiệp vụ**. Mục tiêu là giúp người đọc hiểu vì sao hệ thống đưa ra một quyết định, đồng thời giúp kiểm thử và thay đổi quy tắc an toàn hơn.

Trong Continuous Inspection, complexity và code smell là tín hiệu để tìm nơi cần review. Chúng không tự xác định cách refactor đúng. Nhóm cần xem logic thực tế, kiểm thử hiện có và yêu cầu nghiệp vụ trước khi thay đổi cấu trúc.

## 1. Nhận diện dấu hiệu cần refactor

Một hàm có thể cần xem xét khi xuất hiện một hoặc nhiều dấu hiệu:

- Nhiều tầng `if/else` khiến người đọc phải giữ nhiều điều kiện trong đầu.
- Một biểu thức Boolean dài kết hợp nhiều điều kiện bằng `&&`, `||` và phủ định.
- Cùng một điều kiện nghiệp vụ được viết lặp lại ở nhiều nơi.
- Tên biến hoặc hàm như `flag`, `check1`, `processData` không cho biết ý nghĩa.
- Một hàm vừa kiểm tra dữ liệu, tính toán nghiệp vụ, ghi log, lưu dữ liệu và gửi thông báo.
- Nhiều nhánh cùng thực hiện các bước gần giống nhau nhưng khác một vài chi tiết.
- Một thay đổi nhỏ buộc người đọc phải hiểu toàn bộ hàm dài hoặc nhiều trạng thái liên quan.

Không phải cứ nhiều dòng hoặc nhiều nhánh là phải refactor. Một thuật toán có nhiều trường hợp nghiệp vụ rõ ràng có thể cần cấu trúc điều khiển tương ứng. Chỉ nên thay đổi khi cấu trúc hiện tại làm tăng chi phí hiểu, kiểm thử hoặc bảo trì.

## 2. Làm phẳng điều kiện lồng nhau bằng guard clauses

Guard clause là điều kiện kiểm tra sớm một trường hợp không thể tiếp tục xử lý, rồi trả về hoặc thoát khỏi hàm ngay. Cách này giảm số tầng lồng nhau và làm rõ các điều kiện loại trừ.

Ví dụ, một hàm chỉ áp dụng giảm giá khi khách hàng và đơn hàng hợp lệ:

### Trước khi refactor

```java
public DiscountResult calculate(Customer customer, Order order) {
    if (customer != null) {
        if (order != null) {
            if (customer.isActive()) {
                if (order.total().compareTo(MINIMUM) >= 0) {
                    if (!order.containsExcludedItems()) {
                        return DiscountResult.applied(
                            order.total().multiply(DISCOUNT_RATE)
                        );
                    }
                }
            }
        }
    }

    return DiscountResult.notApplied();
}
```

Hàm có nhiều tầng lồng nhau. Để hiểu khi nào giảm giá được áp dụng, người đọc phải theo dõi toàn bộ đường đi qua các điều kiện.

### Sau khi refactor

```java
public DiscountResult calculate(Customer customer, Order order) {
    if (customer == null || order == null) {
        return DiscountResult.notApplied();
    }

    if (!customer.isActive()) {
        return DiscountResult.notApplied();
    }

    if (order.total().compareTo(MINIMUM) < 0) {
        return DiscountResult.notApplied();
    }

    if (order.containsExcludedItems()) {
        return DiscountResult.notApplied();
    }

    return DiscountResult.applied(
        order.total().multiply(DISCOUNT_RATE)
    );
}
```

Luồng chính trở nên thẳng hơn: loại các trường hợp không đủ điều kiện, sau đó thực hiện kết quả thành công. Các điều kiện vẫn được kiểm tra theo thứ tự tương ứng với phiên bản ban đầu.

Guard clause đặc biệt hữu ích khi:

- Dữ liệu đầu vào không hợp lệ.
- Người dùng không có quyền thực hiện thao tác.
- Trạng thái hiện tại không cho phép tiếp tục.
- Một điều kiện nghiệp vụ bắt buộc chưa được đáp ứng.
- Có lỗi hoặc trường hợp ngoại lệ cần thoát sớm.

### Những điều cần giữ nguyên

Khi chuyển điều kiện lồng nhau thành guard clause, phải giữ nguyên:

- Giá trị trả về trong từng trường hợp.
- Exception được ném ra và thời điểm ném nếu đó là hành vi đã cam kết.
- Thứ tự kiểm tra khi biểu thức có thể gây side effect hoặc truy cập dữ liệu.
- Quy tắc short-circuit: không gọi phần biểu thức phía sau khi phần trước đã quyết định kết quả.
- Các thao tác log, cập nhật trạng thái hoặc gọi dịch vụ phụ thuộc.

Không được chuyển điều kiện thành dạng gọn hơn nếu điều đó khiến một lời gọi có thể gây lỗi hoặc side effect được thực thi trong trường hợp trước đây nó không chạy.

## 3. Đặt tên cho điều kiện theo ý nghĩa nghiệp vụ

Một biểu thức Boolean dài thường khó hiểu vì tên thuộc tính kỹ thuật không thể hiện quyết định nghiệp vụ. Có thể tách biểu thức thành hàm hoặc biến Boolean có tên mô tả mục đích.

### Trước khi refactor

```java
if (customer != null
        && customer.isActive()
        && customer.getLevel() >= 2
        && order != null
        && order.total().compareTo(MINIMUM) >= 0
        && !order.containsExcludedItems()) {
    applyDiscount(order);
}
```

Người đọc phải tự diễn giải từng phần để hiểu đây là điều kiện áp dụng ưu đãi cho khách hàng đủ tiêu chuẩn.

### Sau khi refactor

```java
if (isEligibleForDiscount(customer, order)) {
    applyDiscount(order);
}

private boolean isEligibleForDiscount(Customer customer, Order order) {
    return customer != null
        && order != null
        && customer.isActive()
        && customer.getLevel() >= MINIMUM_MEMBER_LEVEL
        && order.total().compareTo(MINIMUM_ORDER_TOTAL) >= 0
        && !order.containsExcludedItems();
}
```

Tên `isEligibleForDiscount` thể hiện câu hỏi nghiệp vụ. Các hằng số `MINIMUM_MEMBER_LEVEL` và `MINIMUM_ORDER_TOTAL` giúp người đọc hiểu ngưỡng đang được so sánh.

Một số quy tắc đặt tên hữu ích:

| Dạng tên | Ý nghĩa thường gặp | Ví dụ |
|---|---|---|
| `is...` | Trạng thái đúng/sai | `isActive`, `isEligibleForDiscount` |
| `has...` | Có một thuộc tính hoặc điều kiện | `hasPermission`, `hasExpiredSubscription` |
| `can...` | Có khả năng hoặc được phép thực hiện | `canSubmitOrder`, `canAccessReport` |
| `should...` | Quyết định chính sách hoặc hành động | `shouldRetryPayment` |
| `needs...` | Nhu cầu xử lý tiếp theo | `needsManualReview` |

Tên nên diễn đạt kết quả mà hàm trả lời. Tránh tên mơ hồ như `checkStatus`, `validateData` hoặc `conditionA` nếu chúng không cho biết điều gì đang được kiểm tra.

### Dùng biến Boolean có tên khi biểu thức cần được đọc nhiều lần

```java
boolean hasValidCustomer = customer != null && customer.isActive();
boolean hasValidOrder = order != null;
boolean meetsMinimumOrder = hasValidOrder
    && order.total().compareTo(MINIMUM_ORDER_TOTAL) >= 0;
boolean containsAllowedItems = hasValidOrder && !order.containsExcludedItems();

if (hasValidCustomer && hasValidOrder && meetsMinimumOrder && containsAllowedItems) {
    applyDiscount(order);
}
```

Cách này giúp chia biểu thức theo khái niệm. Tuy nhiên, biến Boolean chỉ nên được tạo khi tên làm rõ ý nghĩa hoặc tránh lặp logic. Nếu mỗi biến chỉ đổi tên một phép so sánh đơn giản mà không thêm thông tin, chúng có thể làm mã dài hơn mà không dễ hiểu hơn.

## 4. Tách trách nhiệm trong một hàm

Một hàm khó bảo trì thường thực hiện nhiều công việc khác nhau. Ví dụ, một hàm xử lý đơn hàng vừa:

1. Kiểm tra dữ liệu đầu vào.
2. Xác minh quyền của khách hàng.
3. Tính giá và chiết khấu.
4. Lưu đơn hàng.
5. Gửi email xác nhận.
6. Ghi log và cập nhật chỉ số.

Khi tất cả nằm trong một hàm, thay đổi quy tắc tính giá có thể ảnh hưởng tới phần lưu dữ liệu hoặc thông báo. Kiểm thử cũng khó xác định lỗi đến từ bước nào.

Có thể tách theo trách nhiệm:

```java
public OrderResult submitOrder(OrderRequest request) {
    ValidatedOrder validatedOrder = validateRequest(request);
    PricingResult pricing = pricingService.calculate(validatedOrder);
    Order savedOrder = orderRepository.save(
        createOrder(validatedOrder, pricing)
    );
    notificationService.sendConfirmation(savedOrder);

    return OrderResult.success(savedOrder, pricing);
}
```

Trong ví dụ này, hàm điều phối thể hiện thứ tự nghiệp vụ. Chi tiết kiểm tra đầu vào thuộc `validateRequest`, tính giá thuộc `pricingService`, lưu dữ liệu thuộc repository và gửi thông báo thuộc notification service.

Tách trách nhiệm có ích khi mỗi phần có lý do thay đổi riêng hoặc cần được kiểm thử độc lập. Không nên tách mọi dòng thành một hàm nhỏ chỉ để giảm số dòng. Một hàm phụ nên có mục đích dễ diễn đạt bằng tên và tạo ra ranh giới có ý nghĩa.

### Dấu hiệu một hàm đang gánh quá nhiều trách nhiệm

- Có nhiều nhóm biến chỉ phục vụ các bước không liên quan.
- Một phần hàm có thể thay đổi vì chính sách nghiệp vụ, phần khác thay đổi vì hạ tầng.
- Hàm cần quá nhiều dependency để thực hiện một thao tác.
- Test phải thiết lập nhiều đối tượng không liên quan tới hành vi đang kiểm tra.
- Tên hàm phải dùng các từ chung như `process`, `handle` hoặc `doEverything` để bao quát nhiều công việc.

## 5. Chọn cách tách điều kiện phù hợp

Không có một kỹ thuật refactor áp dụng tốt cho mọi biểu thức. Hãy chọn cách làm dựa trên hình dạng và ý nghĩa của logic.

| Tình huống | Kỹ thuật | Lợi ích |
|---|---|---|
| Nhiều điều kiện loại trừ lồng nhau | Guard clauses | Làm phẳng luồng chính |
| Biểu thức Boolean dài | Extract predicate method | Đặt tên cho quyết định nghiệp vụ |
| Một hàm xử lý nhiều bước khác nhau | Extract method / service | Tách trách nhiệm và điểm kiểm thử |
| Nhiều nhánh chọn hành vi theo loại | Polymorphism hoặc strategy | Gom hành vi theo biến thể khi có nhiều quy tắc ổn định |
| Nhiều nhánh ánh xạ giá trị cố định | Map hoặc lookup table | Tách dữ liệu cấu hình khỏi luồng điều khiển |
| Điều kiện lặp lại | Hàm kiểm tra dùng chung | Tránh các bản sao lệch nhau theo thời gian |
| Phủ định và so sánh khó đọc | Đổi tên predicate hoặc viết lại biểu thức rõ ràng | Làm rõ điều kiện đạt và điều kiện loại trừ |

### Dùng switch hoặc bảng ánh xạ cho lựa chọn rõ ràng

Nếu nhiều nhánh chỉ ánh xạ một loại sang một giá trị, bảng ánh xạ có thể rõ hơn một chuỗi `if/else`.

```java
Map<CustomerTier, BigDecimal> discountRates = Map.of(
    CustomerTier.STANDARD, new BigDecimal("0.02"),
    CustomerTier.GOLD, new BigDecimal("0.05"),
    CustomerTier.PLATINUM, new BigDecimal("0.10")
);

BigDecimal rate = discountRates.getOrDefault(
    customer.tier(),
    BigDecimal.ZERO
);
```

Cách này phù hợp khi quy tắc là ánh xạ dữ liệu đơn giản. Nếu mỗi loại cần nhiều hành vi, kiểm tra quyền hoặc tương tác riêng, strategy hoặc polymorphism có thể phù hợp hơn. Không nên đưa logic phức tạp vào bảng cấu hình chỉ để xóa một câu lệnh `switch`.

### Khi nào không nên trừu tượng hóa?

Không nên tạo abstraction khi:

- Hai đoạn giống nhau về cú pháp nhưng đại diện cho chính sách nghiệp vụ khác nhau.
- Hàm mới chỉ chuyển tiếp tham số mà không làm rõ ý nghĩa.
- Một interface hoặc hierarchy làm người đọc phải đi qua nhiều lớp để hiểu một quyết định đơn giản.
- Việc tách hàm làm mất ngữ cảnh quan trọng hoặc tạo phụ thuộc không cần thiết.
- Chỉ số complexity giảm ở một hàm nhưng tổng cấu trúc trở nên khó theo dõi hơn.

Mục tiêu là giảm chi phí hiểu và thay đổi, không phải tối thiểu hóa số dòng hoặc số nhánh bằng mọi giá.

## 6. Đọc complexity trước và sau refactor

Hai loại complexity thường gặp:

- **Cyclomatic complexity:** ước lượng số đường đi độc lập dựa trên cấu trúc điều khiển, đặc biệt là các điểm rẽ nhánh.
- **Cognitive complexity:** ước lượng mức độ khó theo dõi của luồng điều khiển, thường chú ý tới nesting và cấu trúc làm người đọc phải giữ nhiều ngữ cảnh.

Công cụ có thể dùng thuật toán, ngưỡng và cách tính khác nhau. Một hàm có nhiều nhánh nhưng phẳng có thể có cyclomatic complexity tương tự một hàm lồng sâu, trong khi cognitive complexity có thể phản ánh khác biệt về khả năng đọc.

### Refactor có thể thay đổi metric như thế nào?

Ví dụ, chuyển nhiều tầng điều kiện thành guard clauses có thể làm giảm nesting và cognitive complexity. Nếu số quyết định logic không đổi, cyclomatic complexity của logic tổng thể có thể không giảm tương ứng.

Tách một hàm lớn thành nhiều hàm nhỏ có thể làm complexity của từng hàm thấp hơn, nhưng không nhất thiết làm tổng số nhánh của hệ thống giảm. Vì vậy, khi xem báo cáo sau refactor, cần kiểm tra:

- Complexity của hàm cũ và các hàm mới.
- Số lượng nhánh logic thực tế.
- Khả năng hiểu luồng chính.
- Khả năng kiểm thử từng quyết định.
- Mức độ phụ thuộc giữa các phần sau khi tách.

Không nên chỉ tối ưu một con số. Nếu một hàm có complexity cao vì nó biểu diễn một quy tắc nghiệp vụ thực sự phức tạp, giải pháp có thể là tách các khái niệm, làm rõ tên hoặc bổ sung tài liệu và test, thay vì chia nhỏ một cách máy móc.

## 7. Bảo toàn hành vi khi refactor

Refactor chỉ an toàn khi giữ nguyên hành vi quan sát được. Với điều kiện và luồng điều khiển, một thay đổi nhỏ có thể làm khác kết quả ở ranh giới hoặc thay đổi thứ tự gọi dependency.

Trước khi sửa, hãy xác định:

- Đầu vào hợp lệ và không hợp lệ.
- Giá trị tại ranh giới như 0, giá trị tối thiểu, tối đa và giá trị ngay dưới/ngay trên ngưỡng.
- Giá trị null hoặc trạng thái thiếu nếu API cho phép.
- Hành vi khi nhiều điều kiện cùng đúng hoặc cùng sai.
- Exception, side effect và thứ tự xử lý.
- Quy tắc ưu tiên khi nhiều nhánh cùng có thể áp dụng.

### Dùng bảng quyết định để liệt kê trường hợp

Với quy tắc giảm giá:

| Khách hàng hoạt động | Đơn hàng đạt ngưỡng | Có mặt hàng bị loại trừ | Kết quả |
|---|---|---|---|
| Có | Có | Không | Áp dụng giảm giá |
| Không | Có | Không | Không áp dụng |
| Có | Không | Không | Không áp dụng |
| Có | Có | Có | Không áp dụng |
| Không | Không | Có | Không áp dụng |

Bảng này giúp reviewer kiểm tra rằng mỗi điều kiện quan trọng đều có trường hợp kiểm thử. Với nhiều điều kiện hơn, nhóm có thể dùng decision table, pairwise testing hoặc kỹ thuật kiểm thử theo rủi ro thay vì cố gắng liệt kê mọi tổ hợp nếu số lượng quá lớn.

### Các rủi ro khi đổi thứ tự điều kiện

Ví dụ:

```java
if (customer != null && customer.isActive()) {
    // ...
}
```

Thứ tự này an toàn với short-circuit vì `customer.isActive()` chỉ được gọi khi customer khác null.

Nếu đổi thành:

```java
if (customer.isActive() && customer != null) {
    // ...
}
```

mã có thể ném NullPointerException khi customer là null. Hai biểu thức nhìn gần giống nhưng không tương đương.

Tương tự, nếu một predicate gọi dịch vụ, ghi log hoặc cập nhật trạng thái, thay đổi thứ tự có thể thay đổi side effect. Tránh gọi hàm có side effect bên trong biểu thức Boolean nếu có thể; tách lời gọi ra thành bước rõ ràng.

## 8. Quy trình refactor theo từng bước nhỏ

Một quy trình an toàn và dễ review:

1. **Chọn một điểm phức tạp cụ thể.** Dựa trên cảnh báo complexity, code smell hoặc phản hồi từ code review.
2. **Đọc và mô tả hành vi hiện tại.** Viết ra điều kiện, thứ tự ưu tiên, giá trị trả về và side effect.
3. **Bổ sung hoặc xác nhận test đặc trưng.** Test cần bao phủ các nhánh và trường hợp biên quan trọng.
4. **Thực hiện một thay đổi cấu trúc nhỏ.** Ví dụ chuyển một tầng lồng nhau thành guard clause hoặc trích xuất một predicate.
5. **Chạy test liên quan.** Xác nhận hành vi không đổi.
6. **Đọc lại mã sau refactor.** Kiểm tra tên gọi, trách nhiệm và luồng chính có dễ hiểu hơn không.
7. **Chạy phân tích lại.** Xem complexity, code smell và các metric liên quan trên cùng phạm vi.
8. **Review trade-off.** Đánh giá xem complexity chỉ được chuyển sang hàm khác hay cấu trúc tổng thể thực sự rõ hơn.
9. **Ghi nhận lý do khi giữ lại phần phức tạp.** Nếu logic cần thiết vì yêu cầu nghiệp vụ, tài liệu và test nên giúp người sau hiểu nó.

Nên giữ mỗi thay đổi đủ nhỏ để reviewer có thể so sánh trước và sau. Tránh vừa thay đổi logic nghiệp vụ vừa tái cấu trúc diện rộng trong cùng một bước nếu không cần thiết.

## 9. Ví dụ: tách trách nhiệm trong quyết định thanh toán

Giả sử một hàm thanh toán thực hiện kiểm tra đơn hàng, xác minh phương thức thanh toán, tính phí và gọi cổng thanh toán.

### Trước khi refactor

```java
public PaymentResult pay(Order order, PaymentMethod method) {
    if (order != null) {
        if (!order.isCancelled()) {
            if (method != null) {
                if (method.isEnabled()) {
                    if (order.total().compareTo(BigDecimal.ZERO) > 0) {
                        BigDecimal fee = calculateFee(order, method);
                        return gateway.charge(order.total().add(fee), method);
                    }
                }
            }
        }
    }

    return PaymentResult.rejected();
}
```

Hàm đang trộn kiểm tra trạng thái đơn, phương thức thanh toán, điều kiện số tiền và tương tác với cổng thanh toán. Các tầng lồng nhau che khuất hành động chính.

### Sau khi refactor

```java
public PaymentResult pay(Order order, PaymentMethod method) {
    if (!isPayable(order, method)) {
        return PaymentResult.rejected();
    }

    BigDecimal fee = feePolicy.calculate(order, method);
    BigDecimal amountToCharge = order.total().add(fee);

    return paymentGateway.charge(amountToCharge, method);
}

private boolean isPayable(Order order, PaymentMethod method) {
    return order != null
        && !order.isCancelled()
        && method != null
        && method.isEnabled()
        && order.total().compareTo(BigDecimal.ZERO) > 0;
}
```

Hàm điều phối thể hiện ba bước chính: xác minh có thể thanh toán, tính phí và thực hiện giao dịch. Predicate `isPayable` gom các điều kiện thành một câu hỏi nghiệp vụ. Phần tính phí và gọi gateway được giao cho các thành phần có trách nhiệm riêng.

Khi áp dụng thực tế, cần kiểm tra hợp đồng của `paymentGateway.charge`, cách xử lý lỗi mạng, tính idempotent và thời điểm ghi nhận giao dịch. Ví dụ chỉ minh họa cách tổ chức mã; không nên bỏ các kiểm tra hoặc xử lý lỗi đang tồn tại khi refactor hệ thống thanh toán.

## 10. Tích hợp refactor với Continuous Inspection

Continuous Inspection cung cấp tín hiệu để tìm nơi nên xem xét, còn test và review xác minh việc thay đổi có an toàn và hữu ích hay không.

Một luồng thường dùng:

- Commit hoặc pull request kích hoạt build, test và phân tích tĩnh.
- Công cụ báo complexity cao, nesting sâu hoặc code smell liên quan.
- Tác giả xác định nguyên nhân: biểu thức khó hiểu, nhiều trách nhiệm hay quy tắc nghiệp vụ thực sự phức tạp.
- Tác giả refactor từng bước và bổ sung test khi cần.
- CI chạy lại test, coverage và phân tích trên commit mới.
- Reviewer đánh giá hành vi, tên gọi, ranh giới trách nhiệm và độ dễ hiểu.
- Quality Gate kiểm tra các điều kiện đã thống nhất trên mã mới.

Không nên đặt Quality Gate chỉ dựa trên một ngưỡng complexity mà không có cách xem xét ngoại lệ. Một hàm phức tạp có thể là dấu hiệu cần review, nhưng quyết định sửa nên dựa trên rủi ro và lợi ích thực tế. Khi gate chặn thay đổi, thông báo nên nêu rõ hàm, metric, ngưỡng và phạm vi.

## 11. Những lỗi refactor thường gặp

| Lỗi | Hệ quả | Cách tránh |
|---|---|---|
| Chỉ đổi `if` lồng nhau thành một biểu thức Boolean rất dài | Nesting giảm nhưng biểu thức khó hiểu hơn | Tách predicate có tên hoặc chia điều kiện theo ý nghĩa nghiệp vụ |
| Tạo quá nhiều hàm nhỏ | Người đọc phải nhảy qua nhiều nơi để hiểu luồng đơn giản | Chỉ tách khi hàm mới có mục đích và tên rõ |
| Đổi thứ tự điều kiện | Thay đổi short-circuit, exception hoặc side effect | Giữ thứ tự an toàn và kiểm thử trường hợp null/biên |
| Đổi tên nhưng không làm rõ ý nghĩa | Tên mới vẫn chung chung hoặc gây hiểu nhầm | Dùng thuật ngữ nghiệp vụ và diễn đạt kết quả Boolean |
| Gom các nhánh khác nghiệp vụ vào một abstraction | Tăng coupling và làm thay đổi một chính sách ảnh hưởng chính sách khác | Chỉ dùng chung khi lý do thay đổi và quy tắc thực sự giống nhau |
| Chỉ nhìn metric sau refactor | Complexity có thể được chuyển sang hàm khác | Review toàn bộ cấu trúc và độ dễ hiểu |
| Refactor đồng thời thay đổi hành vi | Khó xác định lỗi do cấu trúc hay nghiệp vụ | Tách refactor và thay đổi chức năng thành các bước riêng |
| Bỏ qua test trường hợp biên | Có thể thay đổi hành vi ở giá trị ranh giới | Dùng bảng quyết định và test boundary trước khi sửa |

## 12. Checklist review refactor

- [ ] Đã xác định chính xác điều kiện hoặc hàm đang gây khó hiểu.
- [ ] Hành vi hiện tại và các trường hợp biên đã được ghi nhận.
- [ ] Guard clauses làm rõ trường hợp loại trừ và không thay đổi kết quả.
- [ ] Predicate và biến Boolean có tên diễn đạt ý nghĩa nghiệp vụ.
- [ ] Các trách nhiệm được tách theo lý do thay đổi hoặc mục đích kiểm thử.
- [ ] Không tạo abstraction chỉ để giảm số dòng hoặc số nhánh.
- [ ] Thứ tự điều kiện, short-circuit, exception và side effect được giữ đúng.
- [ ] Test có assertion cho cả nhánh thành công, từ chối và trường hợp biên.
- [ ] CI chạy lại test và phân tích trên đúng commit.
- [ ] Complexity được xem cùng khả năng đọc, cấu trúc tổng thể và trách nhiệm.
- [ ] Reviewer hiểu vì sao mã sau refactor dễ bảo trì hơn.

## Kết luận

Refactor điều kiện, tách trách nhiệm và làm rõ tên gọi giúp giảm chi phí hiểu và thay đổi mã. Guard clauses làm phẳng luồng điều khiển; predicate có tên biến biểu thức Boolean thành khái niệm nghiệp vụ; tách hàm hoặc service giúp mỗi phần có một trách nhiệm rõ ràng.

Một refactor tốt phải bảo toàn hành vi, giữ đúng thứ tự kiểm tra và side effect, đồng thời làm cấu trúc dễ đọc và dễ kiểm thử hơn. Complexity từ Continuous Inspection là tín hiệu để tìm vấn đề; bằng chứng từ test, review và phân tích lại mới xác nhận thay đổi có thực sự cải thiện khả năng bảo trì hay không.

