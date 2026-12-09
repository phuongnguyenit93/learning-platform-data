# Kết hợp điều kiện bằng and, or và not theo ngữ nghĩa của miền

Trong lập trình khai báo, một đặc tả thường bắt đầu bằng các điều kiện nhỏ: đơn hàng đã thanh toán, khách hàng đang hoạt động, sản phẩm còn hàng hoặc địa chỉ nằm trong vùng giao. Để biểu đạt một quy tắc nghiệp vụ hoàn chỉnh, ta kết hợp các điều kiện đó bằng AND, OR và NOT.

Phép kết hợp có vẻ đơn giản, nhưng ý nghĩa của nó phụ thuộc vào miền dữ liệu và hệ thực thi. SQL có logic ba giá trị vì một phép so sánh với NULL có thể cho kết quả UNKNOWN. Java primitive boolean chỉ có TRUE hoặc FALSE, trong khi Boolean có thể null. Một rule engine hoặc DSL còn có thể định nghĩa riêng cách xử lý giá trị thiếu, phủ định và thứ tự đánh giá.

Do đó, không nên dịch máy móc một biểu thức giữa SQL, Java, constraint engine và DSL. Trước hết phải xác định điều kiện nghiệp vụ có nghĩa gì, sau đó mới chọn cách biểu diễn phù hợp với semantics của engine.

## 1. Bắt đầu từ điều kiện nghiệp vụ nguyên tử

Một điều kiện nguyên tử là một mệnh đề nhỏ có ý nghĩa rõ ràng trong miền. Ví dụ với đơn hàng:

- Đơn hàng đã thanh toán.
- Đơn hàng chưa bị hủy.
- Khách hàng đang hoạt động.
- Địa chỉ giao hàng nằm trong vùng phục vụ.
- Tổng tiền đạt ngưỡng miễn phí vận chuyển.

Ta có thể đặt tên cho các điều kiện:

~~~text
paid
notCancelled
customerActive
insideDeliveryZone
meetsFreeShippingThreshold
~~~

Sau đó mô tả quy tắc:

~~~text
eligibleForFreeShipping =
    paid
    AND notCancelled
    AND customerActive
    AND insideDeliveryZone
    AND meetsFreeShippingThreshold
~~~

Tên điều kiện giúp người đọc hiểu ý nghĩa miền mà không cần đọc lại chi tiết kỹ thuật của từng field. Nếu biểu thức chỉ dùng các tên như flag1, flag2 hoặc conditionA, việc kiểm tra tính đúng đắn và thảo luận với chuyên gia nghiệp vụ sẽ khó hơn.

### Predicate nên mô tả một câu hỏi có thể trả lời

Một predicate tốt thường:

- Có tên thể hiện một thuộc tính hoặc câu hỏi nghiệp vụ.
- Có đầu vào và phạm vi rõ.
- Có semantics rõ với null, dữ liệu thiếu hoặc trạng thái chưa xác định.
- Không tự thay đổi dữ liệu khi được đánh giá.
- Có thể kiểm thử độc lập.

Ví dụ, isEligibleForDiscount(order) dễ hiểu hơn một biểu thức dài lặp lại ở nhiều endpoint. Tuy nhiên, tên hàm không thay thế đặc tả: cần biết hàm dùng giá trị nào, thời điểm nào và cách xử lý dữ liệu thiếu ra sao.

## 2. Ngữ nghĩa cơ bản của AND, OR và NOT

Trong logic Boolean hai giá trị, mỗi điều kiện nhận TRUE hoặc FALSE.

### AND

AND chỉ TRUE khi tất cả điều kiện đều TRUE.

| A | B | A AND B |
|---|---|---|
| TRUE | TRUE | TRUE |
| TRUE | FALSE | FALSE |
| FALSE | TRUE | FALSE |
| FALSE | FALSE | FALSE |

Ví dụ:

~~~text
canShip =
    orderPaid
    AND inventoryReserved
    AND addressValidated
~~~

Đơn hàng chỉ đủ điều kiện giao khi cả ba điều kiện đều đúng.

### OR

OR theo logic thông thường là inclusive OR: TRUE nếu ít nhất một điều kiện TRUE.

| A | B | A OR B |
|---|---|---|
| TRUE | TRUE | TRUE |
| TRUE | FALSE | TRUE |
| FALSE | TRUE | TRUE |
| FALSE | FALSE | FALSE |

Ví dụ:

~~~text
canContactCustomer =
    hasVerifiedEmail
    OR hasVerifiedPhone
~~~

Khách hàng có thể được liên hệ nếu có ít nhất một kênh đã xác minh. Nếu cả email và điện thoại đều hợp lệ thì biểu thức vẫn TRUE.

Nếu nghiệp vụ yêu cầu đúng một trong hai, inclusive OR chưa đủ. Khi đó phải dùng XOR hoặc biểu thức tương đương.

### NOT

NOT đảo giá trị Boolean:

| A | NOT A |
|---|---|
| TRUE | FALSE |
| FALSE | TRUE |

Ví dụ:

~~~text
orderCanBeEdited =
    NOT orderFinalized
~~~

Phủ định chỉ rõ ràng khi điều kiện gốc có ý nghĩa rõ. Phủ định một tên mơ hồ như notInvalid hoặc notBlocked dễ tạo double negative và khiến người đọc phải suy nghĩ ngược.

## 3. Phân biệt OR và XOR

OR thông thường chấp nhận một hoặc nhiều điều kiện đúng. XOR chỉ TRUE khi đúng một điều kiện đúng.

| A | B | A OR B | A XOR B |
|---|---|---|---|
| TRUE | TRUE | TRUE | FALSE |
| TRUE | FALSE | TRUE | TRUE |
| FALSE | TRUE | TRUE | TRUE |
| FALSE | FALSE | FALSE | FALSE |

Ví dụ:

- OR: khách hàng có thể xác thực bằng email hoặc số điện thoại, và có thể có cả hai.
- XOR: một yêu cầu chỉ được chọn đúng một phương thức nhận hàng: giao tận nơi hoặc nhận tại cửa hàng.

Biểu thức XOR của hai điều kiện Boolean có thể viết:

~~~text
(A OR B) AND NOT (A AND B)
~~~

Trong Java:

~~~java
boolean exactlyOne = a ^ b;
~~~

Toán tử ^ trên boolean là XOR. Tuy nhiên, trong biểu thức nghiệp vụ, nên đặt tên hoặc chú thích rõ “exactly one” để không nhầm với OR thông thường.

Với nhiều hơn hai lựa chọn, cần xác định “đúng một”, “ít nhất một” hay “không quá một”. Đây là ba hợp đồng khác nhau.

## 4. Dùng ngoặc để thể hiện cấu trúc nghiệp vụ

AND thường có độ ưu tiên cao hơn OR trong nhiều ngôn ngữ biểu thức phổ biến, nhưng người đọc không nên phải nhớ precedence để hiểu quy tắc quan trọng.

Ví dụ:

~~~text
eligible =
    paid
    AND (digitalDelivery OR storePickup)
    AND customerActive
~~~

Ý nghĩa là đơn hàng phải được thanh toán, khách hàng đang hoạt động và có ít nhất một trong hai phương thức nhận hàng phù hợp.

Nếu bỏ ngoặc:

~~~text
paid AND digitalDelivery OR storePickup AND customerActive
~~~

Với precedence AND cao hơn OR, biểu thức thường được hiểu thành:

~~~text
(paid AND digitalDelivery)
OR
(storePickup AND customerActive)
~~~

Đó có thể là một quy tắc khác hoàn toàn: đơn hàng storePickup có thể được chấp nhận dù chưa thanh toán. Ngoặc không chỉ làm code đẹp; nó xác định cấu trúc logic.

### Viết biểu thức theo nhóm nghiệp vụ

Thay vì một dòng dài:

~~~text
eligible =
    paid AND notCancelled AND customerActive
    AND (digitalDelivery OR storePickup)
    AND (priorityCustomer OR meetsThreshold)
~~~

có thể đặt tên nhóm:

~~~text
orderIsValid =
    paid AND notCancelled

deliveryMethodSupported =
    digitalDelivery OR storePickup

commercialEligibility =
    priorityCustomer OR meetsThreshold

eligible =
    orderIsValid
    AND customerActive
    AND deliveryMethodSupported
    AND commercialEligibility
~~~

Cách nhóm này giúp review và kiểm thử từng phần. Tuy nhiên, chỉ nên tách khi nhóm có ý nghĩa miền; không cần tạo biến trung gian cho mọi toán tử.

## 5. Luật De Morgan giúp biến đổi điều kiện phủ định

Hai luật De Morgan:

\[
\neg(A \land B) \equiv (\neg A \lor \neg B)
\]

\[
\neg(A \lor B) \equiv (\neg A \land \neg B)
\]

Nói bằng lời:

- Không phải cả A và B đều đúng tương đương ít nhất một trong hai điều kiện sai.
- Không phải A hoặc B đúng tương đương cả A lẫn B đều sai.

Ví dụ:

~~~text
NOT (paymentValid AND addressValid)
~~~

tương đương:

~~~text
NOT paymentValid OR NOT addressValid
~~~

Một đơn hàng không thỏa toàn bộ điều kiện hợp lệ nếu thanh toán sai hoặc địa chỉ sai.

Và:

~~~text
NOT (emailVerified OR phoneVerified)
~~~

tương đương:

~~~text
NOT emailVerified AND NOT phoneVerified
~~~

Khách hàng chưa xác minh được kênh nào khi cả email lẫn điện thoại đều chưa xác minh.

### Dùng De Morgan để tránh phủ định cả biểu thức dài

Khi biểu thức có nhiều lớp ngoặc, có thể chuyển NOT vào các điều kiện con để làm rõ lý do thất bại. Các luật De Morgan vẫn đúng với logic ba giá trị của SQL, nhưng kết quả biến đổi vẫn có thể là UNKNOWN; WHERE tiếp tục loại những hàng không cho kết quả TRUE. Vì vậy, khi biến đổi biểu thức cần giữ nguyên cách xử lý NULL và kiểm tra các trường hợp UNKNOWN.

## 6. Phủ định theo miền: không đúng khác với chưa biết

Trong nghiệp vụ, một điều kiện có thể có ba trạng thái:

- Đúng.
- Sai.
- Chưa biết hoặc chưa đủ dữ liệu để kết luận.

Ví dụ, ngày xác minh danh tính chưa được nhập. Điều đó không chứng minh khách hàng đã xác minh thất bại; nó có thể chỉ có nghĩa chưa thực hiện kiểm tra.

Hãy phân biệt:

| Trạng thái | Ý nghĩa |
|---|---|
| Verified | Có bằng chứng xác minh thành công |
| Rejected | Đã kiểm tra và bị từ chối |
| Pending/Unknown | Chưa có kết luận |

Nếu gộp Pending và Rejected thành FALSE, quy tắc phủ định có thể chấp nhận sai một trường hợp. Ví dụ:

~~~text
NOT identityRejected
~~~

Không đồng nghĩa với:

~~~text
identityVerified
~~~

Khi chưa có kết quả, NOT identityRejected có thể đúng theo logic hai giá trị nếu “rejected” đang false, nhưng identityVerified vẫn chưa đúng. Tên predicate phải thể hiện đúng điều kiện cần thiết.

### Mô hình trạng thái rõ ràng

Thay vì một boolean nullable:

~~~java
Boolean identityVerified;
~~~

có thể dùng enum:

~~~java
enum VerificationStatus {
    PENDING,
    VERIFIED,
    REJECTED
}
~~~

Khi đó quy tắc được viết rõ:

~~~java
boolean canActivate =
    status == VerificationStatus.VERIFIED;
~~~

Trạng thái PENDING và REJECTED đều không cho phép kích hoạt, nhưng hệ thống có thể hiển thị và xử lý chúng khác nhau.

## 7. SQL dùng logic ba giá trị khi có NULL

Trong SQL, biểu thức Boolean có thể cho ba kết quả:

- TRUE
- FALSE
- UNKNOWN

UNKNOWN thường xuất hiện khi so sánh với NULL:

~~~sql
NULL = 5
NULL <> 5
NULL = NULL
~~~

Các phép so sánh trên đều cho UNKNOWN, không phải TRUE hay FALSE. NULL biểu thị giá trị thiếu hoặc chưa biết theo ngữ nghĩa SQL; nó không phải một giá trị thông thường có thể so sánh bằng dấu bằng.

### Một phần bảng chân trị SQL

| A | B | A AND B | A OR B |
|---|---|---|---|
| TRUE | UNKNOWN | UNKNOWN | TRUE |
| FALSE | UNKNOWN | FALSE | UNKNOWN |
| UNKNOWN | UNKNOWN | UNKNOWN | UNKNOWN |

Với NOT:

| A | NOT A |
|---|---|
| TRUE | FALSE |
| FALSE | TRUE |
| UNKNOWN | UNKNOWN |

Một điểm quan trọng: NOT UNKNOWN vẫn là UNKNOWN. Phủ định không biến dữ liệu chưa biết thành bằng chứng rằng điều kiện ngược lại đúng.

### WHERE chỉ giữ hàng có kết quả TRUE

Ví dụ:

~~~sql
SELECT id
FROM orders
WHERE status <> 'CANCELLED';
~~~

Nếu status là NULL, biểu thức status <> 'CANCELLED' cho UNKNOWN. WHERE không giữ hàng đó vì chỉ các hàng có điều kiện TRUE mới được chọn.

Nếu nghiệp vụ muốn bao gồm cả trạng thái chưa được gán, cần viết rõ:

~~~sql
WHERE status IS NULL
   OR status <> 'CANCELLED'
~~~

Nếu nghiệp vụ yêu cầu status phải được xác định và khác CANCELLED:

~~~sql
WHERE status IS NOT NULL
  AND status <> 'CANCELLED'
~~~

Hai biểu thức thể hiện hai hợp đồng khác nhau. Chọn theo nghĩa nghiệp vụ, không chỉ theo cách viết ngắn.

### Dùng IS NULL thay cho so sánh bằng NULL

Không viết:

~~~sql
WHERE status = NULL
~~~

Hãy viết:

~~~sql
WHERE status IS NULL
~~~

Và:

~~~sql
WHERE status IS NOT NULL
~~~

### NOT IN có thể gây bất ngờ khi tập con chứa NULL

Ví dụ:

~~~sql
SELECT customer_id
FROM customers
WHERE customer_id NOT IN (
    SELECT blocked_customer_id
    FROM blocked_customers
);
~~~

Nếu tập blocked_customer_id chứa NULL, kết quả NOT IN đối với các giá trị không khớp có thể trở thành UNKNOWN. Điều này có thể khiến truy vấn không trả về các khách hàng mà người viết nghĩ là “không nằm trong danh sách”.

Một cách biểu đạt thường dễ kiểm soát hơn:

~~~sql
SELECT c.customer_id
FROM customers c
WHERE c.customer_id IS NOT NULL
  AND NOT EXISTS (
      SELECT 1
      FROM blocked_customers b
      WHERE b.blocked_customer_id = c.customer_id
  );
~~~

Điều kiện IS NOT NULL ở đây thể hiện rõ rằng customer_id thiếu không được coi là một khách hàng hợp lệ chưa bị chặn. Nếu miền cho phép ID thiếu, cần thiết kế semantics riêng.

### CHECK constraint và NULL

Trong SQL, CHECK constraint thường coi biểu thức UNKNOWN là không vi phạm; nó từ chối khi biểu thức FALSE. Vì vậy:

~~~sql
CHECK (quantity > 0)
~~~

không nhất thiết cấm quantity là NULL. Nếu quantity bắt buộc phải có giá trị, cần kết hợp:

~~~sql
quantity INTEGER NOT NULL CHECK (quantity > 0)
~~~

Đây là ví dụ cho thấy AND/NOT và nullability cần được hiểu theo semantics của database, không theo trực giác Boolean hai giá trị.

## 8. Java Boolean và Predicate có semantics khác SQL

Java primitive boolean chỉ có true hoặc false. Nhưng kiểu wrapper Boolean có thể null:

~~~java
Boolean verified = null;
if (verified) {
    // ...
}
~~~

Đoạn code trên có thể ném NullPointerException do unboxing null thành boolean.

Không nên tự động biến null thành false hoặc true mà chưa xác định ý nghĩa miền. Nếu ba trạng thái có ý nghĩa, hãy dùng enum hoặc một kiểu kết quả biểu diễn rõ Unknown.

### Predicate composition

Java cung cấp Predicate để ghép các điều kiện:

~~~java
Predicate<Order> paid =
    order -> order.paymentStatus() == PaymentStatus.PAID;

Predicate<Order> notCancelled =
    order -> order.status() != null
        && order.status() != OrderStatus.CANCELLED;

Predicate<Order> customerActive =
    order -> order.customer() != null
        && order.customer().active();

Predicate<Order> eligible =
    paid.and(notCancelled).and(customerActive);
~~~

Predicate.and kết hợp hai điều kiện theo AND; Predicate.or theo OR; negate phủ định kết quả. Các phép ghép này dùng short-circuit: nếu vế trái của AND là false thì vế phải không được gọi; nếu vế trái của OR là true thì vế phải không được gọi.

### Đặt guard trước khi truy cập dữ liệu có thể null

~~~java
Predicate<Order> hasActiveCustomer =
    order -> order.customer() != null
        && order.customer().active();
~~~

Do AND short-circuit, customer().active() chỉ được gọi khi customer khác null. Nhưng nếu dùng Predicate composition, cần giữ đúng thứ tự:

~~~java
Predicate<Order> hasCustomer =
    order -> order.customer() != null;

Predicate<Order> customerActive =
    order -> order.customer().active();

Predicate<Order> safePredicate =
    hasCustomer.and(customerActive);
~~~

Nếu đảo thứ tự, customerActive có thể dereference null trước khi guard chạy.

### Predicate nên thuần

Không nên viết predicate có side effect:

~~~java
Predicate<Order> eligible = order -> {
    auditService.recordEvaluation(order.id());
    return order.total().signum() > 0;
};
~~~

Predicate có thể được gọi nhiều lần, ghép vào pipeline lazy hoặc short-circuit. Nếu audit là yêu cầu bắt buộc, hãy đặt nó trong một bước xử lý tường minh thay vì ẩn trong điều kiện.

## 9. Thứ tự đánh giá và short-circuit

AND và OR thường có short-circuit trong Java và nhiều ngôn ngữ biểu thức:

- A AND B: nếu A FALSE, không cần đánh giá B.
- A OR B: nếu A TRUE, không cần đánh giá B.

Điều này có thể tiết kiệm chi phí hoặc tránh truy cập giá trị không tồn tại. Ví dụ:

~~~java
boolean allowed =
    user != null
    && user.isActive()
    && permissionService.hasPermission(user, "ORDER_READ");
~~~

Nếu user null, các điều kiện sau không chạy.

Tuy nhiên, không nên dựa vào thứ tự đánh giá để bảo đảm side effect. Ví dụ:

~~~java
isAuthorized(user) && recordAudit(user)
~~~

Nếu isAuthorized trả false, recordAudit không chạy. Nếu đổi thứ tự, audit lại chạy cả khi bị từ chối. Đây là hành vi nghiệp vụ khác nhau được ẩn trong một biểu thức Boolean.

Hãy tách:

~~~java
boolean authorized = isAuthorized(user);
recordAuthorizationAttempt(user, authorized);

if (!authorized) {
    throw new AccessDeniedException();
}
~~~

Điều kiện nên trả lời câu hỏi; command side effect nên nằm trong câu lệnh riêng có thứ tự và semantics lỗi rõ.

### Không phải mọi rule engine đều cam kết thứ tự như Java

Java && và || có semantics short-circuit được định nghĩa. Một DSL, SQL optimizer hoặc constraint engine có thể tối ưu và sắp xếp lại phép tính nếu ngữ nghĩa cho phép. Vì vậy, không dùng thứ tự viết điều kiện để điều phối side effect hoặc để giả định một hàm đắt tiền luôn được gọi sau.

Nếu thứ tự đánh giá là một yêu cầu nghiệp vụ, hãy dùng cấu trúc workflow/sequence có hợp đồng thứ tự rõ ràng, không dựa vào AND/OR.

## 10. Kết hợp điều kiện trong validation và constraint

Một constraint đơn lẻ thường kiểm tra một thuộc tính:

~~~java
@NotBlank
private String customerName;

@Positive
private BigDecimal amount;
~~~

Một quy tắc lớn có thể yêu cầu nhiều điều kiện cùng đúng:

~~~text
validPayment =
    amountPositive
    AND currencySupported
    AND paymentMethodEnabled
~~~

Trong Jakarta Bean Validation, constraint composition mặc định kết hợp các composing constraint theo AND. Ví dụ một annotation tổng hợp có thể gắn @NotNull, @Pattern và @Size để biểu đạt mã tham chiếu hợp lệ.

OR composition không phải tính năng portable giống nhau ở mọi provider. Một số provider cung cấp extension để ghép OR/ALL_FALSE; nếu cần tính portable, có thể viết custom ConstraintValidator thể hiện điều kiện rõ ràng.

### Cross-field rule

Một class-level validator có thể biểu đạt:

~~~text
validDateRange =
    startDatePresent
    AND endDatePresent
    AND startDate <= endDate
~~~

Nhưng cần xác định cách xử lý null. Nếu validator trả true khi một ngày null để giao cho @NotNull kiểm tra riêng, đó là một hợp đồng có chủ ý. Nếu validator tự coi null là invalid, cần tránh lặp lỗi không cần thiết.

### Nhóm constraint không thay thế phép logic

Validation groups chọn tập constraint nào được chạy. Group sequence quyết định thứ tự giữa các nhóm và có thể dừng các nhóm sau khi nhóm trước có lỗi. Chúng không tự biến AND thành OR.

Hãy phân biệt:

- Composition: nhiều điều kiện tạo thành một constraint.
- Group: chọn một tập constraint.
- Group sequence: thứ tự các tập constraint.
- Cascade: đi sâu vào object graph.

## 11. Lượng từ trên tập hợp: all, any và none

Khi quy tắc áp dụng cho một danh sách, cần xác định nó nói về tất cả phần tử, ít nhất một phần tử hay không có phần tử nào.

- ALL: mọi phần tử đều thỏa predicate.
- ANY: ít nhất một phần tử thỏa predicate.
- NONE: không có phần tử nào thỏa predicate.

Ví dụ:

~~~text
allItemsAvailable =
    ALL item IN order.items: item.available

hasGiftEligibleItem =
    ANY item IN order.items: item.giftEligible

noRestrictedItem =
    NONE item IN order.items: item.restricted
~~~

Trong Java Stream:

~~~java
boolean allAvailable =
    items.stream().allMatch(Item::available);

boolean anyGiftEligible =
    items.stream().anyMatch(Item::giftEligible);

boolean noRestrictedItem =
    items.stream().noneMatch(Item::restricted);
~~~

### Tập rỗng có ngữ nghĩa riêng

Theo logic lượng từ:

- ALL trên tập rỗng là TRUE.
- ANY trên tập rỗng là FALSE.
- NONE trên tập rỗng là TRUE.

Java Stream dùng cùng quy tắc cho allMatch, anyMatch và noneMatch. Điều này thường gây bất ngờ:

~~~java
List<Item> items = List.of();

items.stream().allMatch(Item::available); // true
items.stream().anyMatch(Item::available); // false
items.stream().noneMatch(Item::restricted); // true
~~~

Nếu nghiệp vụ yêu cầu phải có ít nhất một item và tất cả item đều sẵn sàng, cần viết cả hai điều kiện:

~~~java
boolean valid =
    !items.isEmpty()
    && items.stream().allMatch(Item::available);
~~~

Đừng giả định ALL tự kiểm tra collection không rỗng.

### Lượng từ và phủ định

Các luật tương đương:

\[
\neg(\forall x \in S,\ P(x))
\equiv
\exists x \in S,\ \neg P(x)
\]

\[
\neg(\exists x \in S,\ P(x))
\equiv
\forall x \in S,\ \neg P(x)
\]

Nói cách khác:

- Không phải tất cả item đều sẵn sàng tương đương tồn tại ít nhất một item không sẵn sàng.
- Không có item bị hạn chế tương đương mọi item đều không bị hạn chế.

Các phép biến đổi này hữu ích khi chuyển từ một rule mô tả toàn bộ tập hợp sang cách tìm phần tử vi phạm.

## 12. Đưa semantics miền vào tên predicate

Một biểu thức có thể đúng về toán học nhưng sai về nghiệp vụ nếu predicate được định nghĩa sai.

Ví dụ:

~~~text
eligibleForRefund =
    NOT refundBlocked
~~~

Điều này chỉ an toàn nếu refundBlocked có semantics hai trạng thái và mọi trường hợp chưa biết được xử lý đúng. Nếu trạng thái refund có thể là PENDING, APPROVED, REJECTED, thì một enum rõ hơn:

~~~java
enum RefundStatus {
    PENDING,
    APPROVED,
    REJECTED
}

boolean eligibleForRefund =
    refundStatus == RefundStatus.APPROVED;
~~~

Một ví dụ khác:

~~~text
NOT customerInactive
~~~

không nhất thiết đồng nghĩa với customerActive nếu còn trạng thái pending hoặc suspended.

Hãy định nghĩa predicate theo điều kiện cần có, không chỉ phủ định một điều kiện đối lập.

### Dùng trạng thái miền thay vì nhiều boolean rời rạc

Thiết kế:

~~~java
boolean paid;
boolean cancelled;
boolean refunded;
~~~

có thể cho phép tổ hợp không hợp lệ như paid=false, cancelled=true, refunded=true. Một enum hoặc state machine có thể diễn đạt các trạng thái được phép và transition hợp lệ rõ hơn.

Boolean phù hợp cho thuộc tính thực sự độc lập. Nếu các giá trị đại diện cho các trạng thái loại trừ nhau hoặc có thứ tự chuyển tiếp, hãy mô hình hóa thành kiểu miền thích hợp.

## 13. Cùng một quy tắc qua SQL, Java và DSL

Giả sử quy tắc “đơn hàng đủ điều kiện giao miễn phí” là:

- Đã thanh toán.
- Không bị hủy.
- Khách hàng đang hoạt động.
- Tổng tiền đạt ngưỡng hoặc khách hàng là thành viên ưu tiên.
- Phương thức giao hàng là giao tận nơi hoặc nhận tại cửa hàng.

### Biểu diễn trong SQL

~~~sql
SELECT o.id
FROM orders o
JOIN customers c ON c.id = o.customer_id
WHERE o.payment_status = 'PAID'
  AND o.order_status <> 'CANCELLED'
  AND c.active = TRUE
  AND (
      o.total >= :free_shipping_threshold
      OR c.priority_member = TRUE
  )
  AND o.delivery_method IN ('HOME', 'STORE_PICKUP');
~~~

Phải quyết định cách xử lý NULL ở order_status, active, total và priority_member. Nếu các field bắt buộc, schema nên dùng NOT NULL. Nếu cho phép thiếu, query phải thể hiện semantics rõ.

Ví dụ, order_status NULL sẽ không qua điều kiện <> 'CANCELLED' vì kết quả UNKNOWN. Điều đó có thể đúng nếu trạng thái chưa xác định không đủ điều kiện giao.

### Biểu diễn trong Java

~~~java
Predicate<Order> paid =
    order -> order.paymentStatus() == PaymentStatus.PAID;

Predicate<Order> notCancelled =
    order -> order.status() != null
        && order.status() != OrderStatus.CANCELLED;

Predicate<Order> amountOrPriority =
    order -> (order.total() != null
            && order.total().compareTo(threshold) >= 0)
        || (order.customer() != null
            && order.customer().priorityMember());

Predicate<Order> supportedDelivery =
    order -> order.deliveryMethod() == DeliveryMethod.HOME
        || order.deliveryMethod() == DeliveryMethod.STORE_PICKUP;

Predicate<Order> eligible =
    paid.and(notCancelled)
        .and(order -> order.customer() != null
            && order.customer().active())
        .and(amountOrPriority)
        .and(supportedDelivery);
~~~

Trong ví dụ Java, null được loại khỏi điều kiện đủ tiêu chuẩn bằng guard tường minh. Nếu bỏ guard và viết status != OrderStatus.CANCELLED, Java sẽ cho true khi status null; SQL với status <> 'CANCELLED' lại cho UNKNOWN và loại hàng khỏi WHERE. Đây là khác biệt cần xử lý có chủ ý khi chuyển policy giữa hai engine.

### Biểu diễn trong DSL

~~~yaml
rule: free-shipping-eligibility
all:
  - equals:
      path: paymentStatus
      value: PAID
  - not:
      equals:
        path: orderStatus
        value: CANCELLED
  - equals:
      path: customer.active
      value: true
  - any:
      - greaterThanOrEqual:
          path: total
          value: $freeShippingThreshold
      - equals:
          path: customer.priorityMember
          value: true
  - in:
      path: deliveryMethod
      values: [HOME, STORE_PICKUP]
~~~

Đây là DSL minh họa, không phải schema chuẩn của một sản phẩm cụ thể. Engine cần định nghĩa:

- Path không tồn tại được xem là UNKNOWN, FALSE hay lỗi?
- not trên giá trị thiếu có trả UNKNOWN không?
- all và any có xử lý phần tử rỗng như logic lượng từ không?
- So sánh enum có phân biệt chữ hoa/chữ thường không?
- Biến threshold được bind và validate ở thời điểm nào?
- Có cho phép function có side effect trong biểu thức không?

Không có các quy tắc này, cùng một DSL có thể bị các engine khác nhau diễn giải khác nhau.

## 14. Bảng quyết định giúp kiểm tra tổ hợp điều kiện

Với các rule quan trọng, bảng quyết định có thể dễ review hơn một biểu thức dài.

Ví dụ chính sách miễn phí vận chuyển:

| Paid | Customer active | Threshold met | Priority member | Free shipping |
|---|---|---|---|---|
| FALSE | bất kỳ | bất kỳ | bất kỳ | FALSE |
| TRUE | FALSE | bất kỳ | bất kỳ | FALSE |
| TRUE | TRUE | TRUE | FALSE | TRUE |
| TRUE | TRUE | FALSE | TRUE | TRUE |
| TRUE | TRUE | FALSE | FALSE | FALSE |

Bảng trên chưa xét phương thức giao hàng và trạng thái hủy; có thể thêm các điều kiện đó thành cột hoặc tách thành nhóm bắt buộc. Việc tách nhóm giúp số tổ hợp không tăng quá nhanh.

### Bảng quyết định và truth table có vai trò khác nhau

- Truth table kiểm tra semantics của toán tử logic.
- Decision table mô tả kết quả nghiệp vụ theo các điều kiện đầu vào.

Truth table có thể chứng minh A AND B đúng khi cả hai đúng. Decision table cho biết “đơn hàng được miễn phí vận chuyển khi nào?” trong ngữ cảnh nghiệp vụ.

## 15. Kiểm thử phép hợp thành điều kiện

Không nên chỉ test vài trường hợp thành công. Một biểu thức có nhiều AND/OR/NOT cần test từng nhánh và các trường hợp biên.

### Kiểm thử từng điều kiện nguyên tử

Ví dụ:

- paid trả false khi chưa thanh toán.
- customerActive trả false khi khách hàng bị vô hiệu hóa.
- meetsThreshold trả true tại đúng ngưỡng.
- supportedDelivery trả false với phương thức không được hỗ trợ.

Khi predicate nhỏ đúng, việc tìm lỗi trong biểu thức hợp thành dễ hơn.

### Kiểm thử bảng chân trị

Với biểu thức:

~~~text
(A AND B) OR (C AND NOT D)
~~~

có thể sinh tất cả 16 tổ hợp của bốn biến Boolean và so sánh kết quả implementation với truth table kỳ vọng. Với số biến lớn, dùng property-based testing hoặc kiểm tra theo decision table thay vì viết thủ công mọi tổ hợp.

### Kiểm thử NULL/UNKNOWN

Đối với SQL:

- Field NULL trong điều kiện bằng/khác.
- NOT trên một phép so sánh UNKNOWN.
- IN/NOT IN khi tập con có NULL.
- CHECK constraint với field NULL.
- LEFT JOIN tạo NULL ở phía không khớp.

Đối với Java:

- Boolean wrapper null.
- Object tham chiếu null.
- Optional.empty().
- Collection rỗng.
- Enum ở trạng thái PENDING/UNKNOWN.

### Kiểm thử lượng từ

- ALL trên tập rỗng.
- ANY trên tập rỗng.
- NONE trên tập rỗng.
- Một phần tử không đạt trong tập lớn.
- Phần tử null nếu container cho phép.

### Kiểm thử tương đương giữa các engine

Nếu cùng policy được thực thi trong SQL và Java, tạo bộ input chung và so sánh kết quả. Những trường hợp có NULL hoặc dữ liệu thiếu thường phát hiện được khác biệt semantics sớm nhất.

Không nên chỉ test dữ liệu bình thường vì khi mọi field đều có giá trị, SQL ba giá trị và Java hai giá trị thường cho cùng kết quả.

## 16. Những lỗi thiết kế thường gặp

### Quên ngoặc quanh OR

Một OR không được nhóm đúng có thể làm điều kiện bắt buộc bị bỏ qua ở một nhánh. Hãy dùng ngoặc theo cấu trúc nghiệp vụ.

### Dùng NOT thay cho trạng thái miền rõ ràng

NOT rejected không nhất thiết là verified. NOT inactive không nhất thiết là active nếu còn trạng thái pending hoặc suspended.

### Coi NULL là FALSE ở mọi nơi

SQL dùng UNKNOWN; Java Boolean có thể null và gây lỗi unboxing; DSL có thể có semantics riêng. Phải quyết định cách xử lý missing/unknown.

### Dùng NOT IN với tập có NULL

UNKNOWN có thể làm truy vấn loại bỏ nhiều hàng ngoài dự kiến. Kiểm tra nullability hoặc dùng NOT EXISTS với điều kiện rõ ràng.

### Nhầm OR với XOR

OR chấp nhận nhiều điều kiện cùng đúng. Nếu yêu cầu đúng một lựa chọn, hãy biểu đạt XOR hoặc ràng buộc tương đương.

### Đặt side effect trong predicate

Short-circuit, lazy evaluation và tối ưu của engine có thể khiến side effect không chạy, chạy ít lần hoặc chạy theo thứ tự khác dự kiến. Predicate nên thuần.

### Quên semantics của tập rỗng

allMatch trên tập rỗng là true; anyMatch là false. Nếu nghiệp vụ yêu cầu ít nhất một phần tử, thêm điều kiện collection không rỗng.

### Dịch biểu thức giữa các engine mà không kiểm thử

SQL, Java và DSL có thể khác nhau về null, type coercion, string comparison, date/time và precedence. Dùng bộ test chung để xác nhận.

## 17. Quy trình xây dựng một đặc tả hợp thành

Khi viết một quy tắc nghiệp vụ bằng AND, OR và NOT, có thể làm theo trình tự:

1. Viết yêu cầu bằng ngôn ngữ miền, tránh bắt đầu từ cú pháp.
2. Tách yêu cầu thành các điều kiện nguyên tử có tên rõ.
3. Xác định điều kiện bắt buộc, điều kiện thay thế và điều kiện loại trừ.
4. Quyết định OR là inclusive hay cần XOR/exactly-one.
5. Xác định cách xử lý missing, null, unknown và trạng thái pending.
6. Nhóm biểu thức bằng ngoặc theo cấu trúc nghiệp vụ.
7. Chọn semantics phù hợp của SQL, Java, constraint engine hoặc DSL.
8. Giữ predicate thuần và đặt side effect ở bước thực thi riêng.
9. Kiểm tra collection quantifier và trường hợp tập rỗng.
10. Tạo decision table/truth table cho các nhánh quan trọng.
11. Kiểm thử các trường hợp biên và so sánh giữa các engine nếu có.
12. Ghi lại phiên bản DSL/provider và quy tắc precedence/null semantics.

### Checklist review

- Tên từng predicate có diễn đạt đúng khái niệm miền không?
- AND có thật sự yêu cầu tất cả điều kiện đúng không?
- OR có phải inclusive OR hay nghiệp vụ muốn đúng một?
- NOT có phủ định đúng điều kiện và đúng trạng thái không?
- Ngoặc có thể hiện đúng nhóm bắt buộc và nhóm thay thế không?
- NULL/UNKNOWN được xử lý có chủ ý không?
- Có phân biệt rejected với pending/unknown không?
- Tập rỗng có tạo kết quả đúng nghiệp vụ không?
- Predicate có side effect hoặc phụ thuộc thứ tự gọi không?
- Engine có semantics khác với ngôn ngữ nơi biểu thức được viết không?
- Có test cho từng nhánh và trường hợp biên không?

## Kết luận

AND, OR và NOT là các phép cơ bản để hợp thành đặc tả, nhưng ý nghĩa cuối cùng phải theo miền nghiệp vụ và semantics của engine. AND yêu cầu mọi điều kiện đúng; OR thông thường chấp nhận ít nhất một điều kiện; XOR yêu cầu đúng một; NOT chỉ phủ định kết luận mà điều kiện gốc thực sự biểu đạt. SQL có TRUE, FALSE và UNKNOWN khi gặp NULL, trong khi Java primitive boolean có hai giá trị và Boolean có thể null. Collection quantifier còn có quy tắc riêng cho tập rỗng. Hãy đặt tên predicate theo miền, dùng ngoặc để thể hiện cấu trúc, mô hình hóa trạng thái chưa biết rõ ràng, giữ điều kiện thuần và kiểm thử truth table/decision table trên các engine thực tế. Khi đó, một đặc tả ghép từ nhiều điều kiện vẫn dễ đọc, có thể kiểm chứng và giữ nguyên ý nghĩa khi được thực thi ở nhiều lớp khác nhau.
