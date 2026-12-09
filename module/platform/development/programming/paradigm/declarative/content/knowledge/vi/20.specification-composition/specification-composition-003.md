# Đặc tả con, mô-đun và tái sử dụng tham số hóa

Một đặc tả (specification) mô tả điều gì phải đúng để một đối tượng, dữ liệu, yêu cầu hoặc trạng thái được xem là hợp lệ. Khi hệ thống lớn dần, một đặc tả đơn lẻ có thể chứa quá nhiều quy tắc: điều kiện của khách hàng, tồn kho, thanh toán, khu vực giao hàng, giới hạn vận hành và chính sách bảo mật. Nếu lặp lại các quy tắc ở nhiều nơi, chúng dễ lệch nhau và khó kiểm thử.

Hợp thành đặc tả (specification composition) giải quyết vấn đề đó bằng cách chia quy tắc thành các đặc tả nhỏ, đặt tên cho từng phần, rồi kết hợp chúng theo quan hệ logic hoặc hợp đồng. Một đặc tả lớn có thể tái sử dụng đặc tả con, nhận tham số để thay đổi ngưỡng hoặc phạm vi, và được tổ chức thành các mô-đun có giao diện rõ ràng.

Ví dụ, điều kiện cho phép đặt hàng có thể được tạo từ các đặc tả độc lập:

~~~text
Được phép đặt hàng
    = Tài khoản đang hoạt động
    AND Sản phẩm còn hàng
    AND Khu vực được phục vụ
    AND Hạn mức thanh toán hợp lệ
~~~

Mỗi điều kiện có thể được kiểm thử và tái sử dụng riêng. Đặc tả tổng thể mô tả kết quả cần thỏa mãn; engine hoặc chương trình sử dụng đặc tả sẽ quyết định cách đánh giá các điều kiện.

## 1. Đặc tả con là gì?

Đặc tả con (sub-specification) là một phần nhỏ, có tên và có ý nghĩa độc lập trong một đặc tả lớn. Nó có thể biểu diễn:

- Một predicate kiểm tra đối tượng có thỏa điều kiện không.
- Một constraint giới hạn giá trị hợp lệ.
- Một invariant phải luôn đúng.
- Một precondition cần đúng trước thao tác.
- Một postcondition phải đúng sau thao tác.
- Một quy tắc lựa chọn hoặc phân loại.
- Một chính sách áp dụng trong một phạm vi nhất định.

Ví dụ, với một đơn hàng, ta có thể định nghĩa:

~~~text
CustomerIsActive(order)
StockIsAvailable(order)
ShippingRegionIsSupported(order)
PaymentLimitIsSatisfied(order)
~~~

Mỗi đặc tả con tập trung vào một khái niệm. Đặc tả tổng hợp không cần biết chi tiết cách kiểm tra tài khoản hoặc tồn kho; nó chỉ cần biết kết quả của các đặc tả con.

### 1.1. Đặc tả khác với thủ tục thực thi

Đặc tả nói về điều kiện cần đúng. Thủ tục nói về các bước phải chạy.

Ví dụ khai báo:

~~~text
EligibleOrder =
    ActiveCustomer
    AND AvailableStock
    AND SupportedRegion
~~~

Ví dụ thủ tục:

~~~text
1. Đọc trạng thái khách hàng.
2. Truy vấn tồn kho.
3. Kiểm tra mã vùng.
4. Nếu cả ba bước đạt thì cho phép đặt hàng.
~~~

Hai cách biểu diễn có thể cùng phục vụ một nghiệp vụ, nhưng chúng nhấn mạnh hai điều khác nhau. Đặc tả nêu điều kiện hợp lệ; engine hoặc chương trình quyết định cách và thứ tự đánh giá.

### 1.2. Đặc tả con nên có ranh giới rõ

Một đặc tả con tốt thường có:

- Tên phản ánh đúng quy tắc.
- Đầu vào hoặc kiểu đối tượng rõ ràng.
- Phạm vi áp dụng cụ thể.
- Ý nghĩa ổn định và có thể giải thích.
- Tham số có đơn vị và miền giá trị hợp lệ.
- Cách kiểm thử độc lập.

Ví dụ MinimumOrderAmount(500000) dễ hiểu hơn một điều kiện ẩn như Check7. Nếu ngưỡng là tiền, cần xác định đơn vị, loại tiền và cách làm tròn.

## 2. Các phép hợp thành logic

Đặc tả logic có thể được kết hợp bằng những phép toán quen thuộc. Các phép này xác định quan hệ giữa các điều kiện, không nhất thiết xác định thứ tự thực thi.

### 2.1. AND: tất cả điều kiện phải đúng

Phép hội (conjunction) kết hợp nhiều điều kiện bằng AND:

\[
S = A \land B \land C
\]

S chỉ đúng khi tất cả đặc tả con đều đúng.

Ví dụ:

~~~text
CanCheckout(order) =
    CustomerIsActive(order)
    AND StockIsAvailable(order)
    AND AddressIsValid(order)
~~~

AND phù hợp khi mọi ràng buộc đều bắt buộc. Nếu thiếu một điều kiện, đặc tả tổng hợp không đạt.

### 2.2. OR: ít nhất một điều kiện phải đúng

Phép tuyển (disjunction) kết hợp các lựa chọn:

\[
S = A \lor B
\]

S đúng khi ít nhất một trong hai đặc tả con đúng.

Ví dụ:

~~~text
CanUsePromotion(order) =
    IsMember(order.customer)
    OR HasCampaignCode(order)
~~~

OR không có nghĩa chọn đúng một nhánh. Nếu nghiệp vụ yêu cầu chính xác một điều kiện đúng, cần biểu diễn XOR hoặc ràng buộc loại trừ riêng.

### 2.3. NOT: phủ định một điều kiện

Phép phủ định đảo giá trị đúng/sai:

\[
S = \neg A
\]

Ví dụ:

~~~text
CanShip(order) =
    NOT IsBlockedDestination(order)
~~~

Phủ định cần được dùng cẩn thận. Nếu dữ liệu có trạng thái chưa biết, null hoặc thiếu thông tin, không thể luôn coi nó là false rồi áp dụng NOT theo logic hai giá trị. SQL chẳng hạn dùng logic ba giá trị với UNKNOWN.

### 2.4. Implication: điều kiện kéo theo hệ quả

Quan hệ kéo theo được viết:

\[
A \Rightarrow B
\]

Nghĩa là khi A đúng thì B phải đúng. Trong logic cổ điển, implication tương đương:

\[
\neg A \lor B
\]

Ví dụ:

~~~text
IsInternationalOrder(order)
    IMPLIES HasCustomsInformation(order)
~~~

Nếu đơn hàng quốc tế thì phải có thông tin hải quan. Đặc tả này không yêu cầu mọi đơn hàng đều có thông tin hải quan.

### 2.5. XOR: chính xác một lựa chọn

Khi hai lựa chọn loại trừ lẫn nhau:

\[
S = (A \lor B) \land \neg(A \land B)
\]

Ví dụ một yêu cầu phải chọn đúng một phương thức nhận hàng: giao tận nơi hoặc nhận tại điểm. Nếu cả hai cùng được chọn hoặc không chọn phương thức nào, yêu cầu không hợp lệ.

### 2.6. Kết hợp nhiều phép toán

Khi một biểu thức có cả AND và OR, cần xác định rõ nhóm điều kiện bằng dấu ngoặc:

~~~text
CanApplyDiscount(order) =
    IsMember(order.customer)
    AND (
        HasCampaignCode(order)
        OR OrderAmountAtLeast(order, 1000000)
    )
~~~

Biểu thức có nghĩa khách hàng phải là thành viên và đồng thời thỏa ít nhất một trong hai điều kiện khuyến mãi. Không nên dựa vào thứ tự ưu tiên toán tử nếu dấu ngoặc giúp ý nghĩa rõ hơn.

## 3. Kết hợp đặc tả không đồng nghĩa với chạy tuần tự

AND, OR và NOT mô tả quan hệ logic. Chúng không tự nói rằng điều kiện A phải chạy trước B. Engine có thể đánh giá theo thứ tự khác, rút gọn biểu thức hoặc tối ưu dựa trên chi phí, miễn là vẫn giữ ngữ nghĩa đã định.

Ví dụ:

~~~text
Eligible =
    CustomerIsActive
    AND StockIsAvailable
    AND RegionIsSupported
~~~

Một engine có thể kiểm tra CustomerIsActive trước vì truy vấn nhanh. Engine khác có thể đánh giá StockIsAvailable trước vì có cache. Nếu các phép kiểm tra thuần và không có tác dụng phụ, thay đổi thứ tự thường không làm thay đổi kết quả.

Nếu một predicate gửi email, trừ tiền hoặc cập nhật database, việc đánh giá lại hay đổi thứ tự có thể gây hậu quả. Những tác dụng phụ như vậy không nên được ẩn bên trong điều kiện logic có thể được engine tối ưu hoặc gọi nhiều lần.

### 3.1. Short-circuit và đánh giá đầy đủ

Trong nhiều ngôn ngữ, AND và OR có thể dùng short-circuit:

- Với A && B, nếu A sai thì B không cần đánh giá.
- Với A || B, nếu A đúng thì B không cần đánh giá.

Điều này hữu ích khi B tốn kém hoặc chỉ hợp lệ sau khi A đúng. Tuy nhiên, short-circuit là đặc tính của cơ chế đánh giá cụ thể; không phải mọi solver hay query engine đều cam kết thứ tự tương tự.

Nếu cần biết tất cả lý do khiến một đặc tả thất bại, hệ thống có thể đánh giá từng điều kiện độc lập và thu thập toàn bộ lỗi thay vì dừng ở điều kiện đầu tiên.

## 4. Hợp thành theo hợp đồng: precondition và postcondition

Ngoài predicate logic, đặc tả có thể mô tả hợp đồng của thao tác:

- Precondition: điều kiện phải đúng trước khi thao tác bắt đầu.
- Postcondition: điều kiện phải đúng sau khi thao tác hoàn tất thành công.
- Invariant: điều kiện phải được duy trì trong suốt vòng đời hoặc tại các trạng thái được quy định.

Ví dụ:

~~~text
Operation: Transfer(source, target, amount)

Preconditions:
    amount > 0
    source.balance >= amount
    source != target

Postconditions:
    source.balance = old(source.balance) - amount
    target.balance = old(target.balance) + amount
    totalBalance = old(totalBalance)
~~~

Đặc tả nói điều gì phải đúng trước và sau chuyển tiền. Nó không mô tả chi tiết câu lệnh SQL, cách lấy khóa hay cách ghi log.

### 4.1. Hợp thành tuần tự

Hai hợp đồng có thể được ghép theo thứ tự nếu trạng thái sau bước trước đáp ứng điều kiện đầu vào của bước sau.

~~~text
Operation A:
    Pre:  P
    Post: Q

Operation B:
    Pre:  R
    Post: S

Compose A then B:
    Q must imply R in the state passed to B
    Final postcondition: S
~~~

Điều kiện quan trọng là hậu điều kiện Q của A phải đủ để bảo đảm tiền điều kiện R của B. Nếu không, chuỗi thao tác có thể không hợp lệ.

### 4.2. AND khác với composition tuần tự

Hai cách sau không giống nhau:

~~~text
Specification composition:
    A AND B

Sequential contract composition:
    Execute A, then B
    with post(A) satisfying pre(B)
~~~

AND kết hợp các mệnh đề cùng mô tả một trạng thái hoặc đối tượng. Composition tuần tự kết nối các hợp đồng qua trạng thái chuyển tiếp. Nhầm hai khái niệm có thể khiến người đọc hiểu một tập điều kiện như một quy trình thực thi.

## 5. Refinement: đặc tả cụ thể hóa đặc tả tổng quát

Refinement là quá trình làm đặc tả cụ thể hơn bằng cách bổ sung ràng buộc hoặc chi tiết mà vẫn giữ đúng cam kết của đặc tả gốc.

Ví dụ:

~~~text
Base specification:
    OrderAmount > 0

Refined specification:
    OrderAmount >= 100000
    AND OrderAmount <= 50000000
~~~

Đặc tả refined giới hạn miền giá trị hẹp hơn. Mọi giá trị thỏa đặc tả refined đều thỏa điều kiện OrderAmount > 0.

### 5.1. Refinement của hợp đồng

Với hợp đồng thao tác, quy tắc refinement thường được diễn giải như sau:

- Precondition của phiên bản refined không được mạnh hơn đến mức từ chối trường hợp mà hợp đồng gốc đã chấp nhận.
- Postcondition của phiên bản refined phải bảo đảm ít nhất những gì hợp đồng gốc cam kết.

Nói cách khác, thao tác thay thế phải chấp nhận ít nhất các đầu vào được phép trước đây và đưa ra kết quả đáp ứng cam kết cũ. Đây là một cách nhìn quan trọng khi thay implementation hoặc mở rộng module.

### 5.2. Refinement và override

Một lớp con hoặc module thay thế cần giữ hợp đồng mà consumer dựa vào. Nếu đặc tả gốc cho phép mọi số tiền dương nhưng implementation mới chỉ nhận số tiền trên 100.000, consumer cũ có thể bị lỗi dù code vẫn biên dịch.

Thay đổi đặc tả vì vậy cần được đánh giá về tương thích, không chỉ đánh giá cấu trúc hoặc cú pháp.

## 6. Mô-đun đặc tả

Mô-đun đặc tả (specification module) nhóm các đặc tả có liên quan thành một đơn vị có tên, trách nhiệm và giao diện rõ ràng.

Ví dụ mô-đun đặt hàng:

~~~text
OrderSpecifications
    ├── CustomerSpecifications
    ├── InventorySpecifications
    ├── ShippingSpecifications
    └── PaymentSpecifications
~~~

Mỗi mô-đun sở hữu các quy tắc thuộc lĩnh vực của nó. Mô-đun tổng hợp có thể nhập các đặc tả công khai để tạo điều kiện đặt hàng.

### 6.1. Giao diện của mô-đun

Một mô-đun nên xác định:

- Tên và mục đích.
- Các kiểu đầu vào và đầu ra.
- Đặc tả nào được công khai để tái sử dụng.
- Tham số cấu hình và giá trị mặc định.
- Các giả định về dữ liệu hoặc môi trường.
- Lỗi hoặc lý do không thỏa điều kiện.
- Phiên bản và chính sách tương thích.

Ví dụ:

~~~text
InventorySpecifications

Public:
    IsAvailable(productId, quantity)
    IsReservable(productId, quantity)

Internal:
    HasWarehouseRecord(productId)
    IsQuantityWithinPhysicalLimit(productId, quantity)
~~~

Consumer chỉ cần dùng hai đặc tả công khai. Các chi tiết nội bộ có thể thay đổi mà không làm mọi mô-đun phụ thuộc phải sửa theo.

### 6.2. Cohesion và coupling

Mô-đun có cohesion cao tập trung vào một nhóm quy tắc cùng trách nhiệm. Coupling thấp có nghĩa nó ít phụ thuộc vào chi tiết nội bộ của mô-đun khác.

Ví dụ, ShippingSpecifications có thể nhận địa chỉ, trọng lượng và phương thức giao hàng. Nó không nên tự truy cập trực tiếp bảng thanh toán nội bộ của PaymentSpecifications.

Giao diện rõ giúp thay đổi một miền ít lan sang miền khác. Nếu hai mô-đun phải biết nhiều chi tiết nội bộ của nhau, ranh giới mô-đun có thể đang đặt sai.

### 6.3. Namespace và tên đặc tả

Khi có nhiều mô-đun, tên chung như IsValid hoặc Allowed dễ gây nhầm. Namespace giúp chỉ rõ nguồn và phạm vi:

~~~text
Customer.IsActive
Inventory.IsAvailable
Shipping.IsRegionSupported
Payment.IsWithinCreditLimit
~~~

Tên đặc tả nên phản ánh quy tắc nghiệp vụ, tránh phụ thuộc vào cách triển khai như CheckDatabaseFlag.

## 7. Tái sử dụng đặc tả bằng tham số

Tham số hóa (parameterization) cho phép một đặc tả tổng quát được sử dụng trong nhiều tình huống bằng cách truyền giá trị khác nhau.

Ví dụ thay vì tạo nhiều đặc tả:

~~~text
OrderAtLeast100000
OrderAtLeast500000
OrderAtLeast1000000
~~~

Ta tạo một đặc tả có tham số:

~~~text
OrderAmountAtLeast(order, minimumAmount)
~~~

Các lời gọi:

~~~text
OrderAmountAtLeast(order, 100000)
OrderAmountAtLeast(order, 500000)
OrderAmountAtLeast(order, 1000000)
~~~

Đặc tả chỉ được định nghĩa một lần. Tham số quyết định ngưỡng cụ thể tại nơi sử dụng.

### 7.1. Tham số cần có hợp đồng

Một tham số nên có:

- Tên và kiểu dữ liệu.
- Ý nghĩa nghiệp vụ.
- Đơn vị đo.
- Miền giá trị hợp lệ.
- Giá trị mặc định nếu có.
- Quy tắc xử lý khi thiếu hoặc không hợp lệ.

Ví dụ minimumAmount cần chỉ rõ là VND hay đơn vị tiền khác. Một ngưỡng 30 có thể là 30 ngày, 30 kg hoặc 30 phần trăm; không nên để đơn vị chỉ tồn tại trong suy đoán.

### 7.2. Phân biệt tham số nghiệp vụ và tham số kỹ thuật

Tham số nghiệp vụ ảnh hưởng trực tiếp đến ý nghĩa quy tắc:

- Hạn mức tín dụng.
- Số lượng tối thiểu.
- Khu vực được phục vụ.
- Thời hạn hiệu lực.

Tham số kỹ thuật ảnh hưởng cách thực thi:

- Kích thước batch.
- Số thread.
- Kích thước cache.
- Thời gian timeout.

Không nên trộn hai nhóm trong cùng một giao diện nếu chúng có vòng đời và người sở hữu khác nhau. Chính sách nghiệp vụ thường cần versioning, phê duyệt và giải thích; tham số kỹ thuật thường được vận hành theo môi trường.

### 7.3. Đặc tả tham số hóa lồng nhau

Một đặc tả có thể nhận một đặc tả khác làm tham số:

~~~text
CanApprove(order, customerPolicy) =
    OrderIsValid(order)
    AND customerPolicy(order.customer)
~~~

Khi đó cùng một quy tắc tổng thể có thể dùng chính sách khách hàng khác nhau cho từng phân khúc. Đây là một dạng higher-order composition: đầu vào của đặc tả không chỉ là dữ liệu mà còn có thể là một quy tắc.

## 8. Ví dụ Java: Specification Pattern

Trong Java, một interface đơn giản có thể biểu diễn một đặc tả kiểm tra đối tượng:

~~~java
@FunctionalInterface
public interface Specification<T> {
    boolean isSatisfiedBy(T candidate);

    default Specification<T> and(Specification<T> other) {
        return candidate ->
            this.isSatisfiedBy(candidate)
                && other.isSatisfiedBy(candidate);
    }

    default Specification<T> or(Specification<T> other) {
        return candidate ->
            this.isSatisfiedBy(candidate)
                || other.isSatisfiedBy(candidate);
    }

    default Specification<T> not() {
        return candidate -> !this.isSatisfiedBy(candidate);
    }
}
~~~

Mỗi Specification<T> là một predicate có tên và có thể kết hợp với predicate khác.

### 8.1. Định nghĩa đặc tả con

Giả sử hệ thống có Order:

~~~java
record Order(
    String customerId,
    boolean customerActive,
    int quantity,
    long amount
) {}
~~~

Ví dụ dùng record, có từ Java 16. Trong mô hình này, amount được giả định lưu bằng đơn vị tiền nhỏ nhất của VND; hệ thống thực tế cần thống nhất đơn vị và cách làm tròn.

Ta có thể định nghĩa:

~~~java
Specification<Order> activeCustomer =
    Order::customerActive;

Specification<Order> positiveQuantity =
    order -> order.quantity() > 0;

Specification<Order> positiveAmount =
    order -> order.amount() > 0;
~~~

Mỗi đặc tả tập trung vào một điều kiện. Chúng không cần biết các đặc tả khác đang được dùng ở đâu.

### 8.2. Hợp thành đặc tả tổng hợp

~~~java
Specification<Order> canCheckout =
    activeCustomer
        .and(positiveQuantity)
        .and(positiveAmount);

boolean accepted = canCheckout.isSatisfiedBy(order);
~~~

canCheckout mô tả điều kiện tổng hợp. Nó không tạo ra thứ tự nghiệp vụ như giữ hàng, thu tiền hay gửi email. Các bước có tác dụng phụ cần được thực thi bởi workflow riêng sau khi điều kiện phù hợp được xác nhận.

### 8.3. Tái sử dụng bằng tham số

Đặt method tạo đặc tả trong một lớp tiện ích:

~~~java
static Specification<Order> amountAtLeast(long minimum) {
    if (minimum < 0) {
        throw new IllegalArgumentException("minimum must be non-negative");
    }

    return order -> order.amount() >= minimum;
}
~~~

Hàm amountAtLeast tạo đặc tả theo ngưỡng truyền vào. Kiểm tra tham số ở nơi tạo đặc tả giúp loại bỏ cấu hình sai trước khi đánh giá đối tượng. Có thể sử dụng nó khi hợp thành:

~~~java
Specification<Order> premiumOrder =
    positiveQuantity.and(OrderSpecifications.amountAtLeast(1_000_000));
~~~

Ví dụ giả định lớp tiện ích tên OrderSpecifications và amount được lưu theo đơn vị đã thống nhất trong mô hình Order.

### 8.4. Đặc tả có lý do thất bại

Một boolean đơn giản chỉ cho biết đạt hay không đạt. Trong hệ thống nghiệp vụ, ta thường cần biết lý do:

~~~java
import java.util.List;

record Violation(String code, String message) {}

@FunctionalInterface
interface Rule<T> {
    List<Violation> evaluate(T candidate);
}
~~~

Một Rule có thể trả về danh sách vi phạm. Đoạn mã là các khai báo minh họa; trong dự án, đặt chúng trong file và package phù hợp. Khi kết hợp bằng AND, hệ thống có thể đánh giá tất cả rule và gộp các vi phạm để trả phản hồi đầy đủ.

Điều này khác với short-circuit boolean: short-circuit ưu tiên dừng sớm, còn validation tổng hợp thường cần thu thập mọi lỗi có thể báo cùng lúc.

### 8.5. Giữ đặc tả thuần

Các method isSatisfiedBy nên tránh cập nhật database, gửi message hoặc gọi API tạo tác dụng phụ. Nếu đánh giá một đặc tả có thể thay đổi trạng thái, việc gọi lặp, cache hoặc đổi thứ tự đánh giá sẽ trở nên khó dự đoán.

Có thể đọc dữ liệu cần thiết trước, tạo một đối tượng snapshot bất biến, rồi đánh giá các đặc tả thuần trên snapshot đó. Các hành động thay đổi trạng thái được thực hiện ở bước workflow có hợp đồng riêng.

## 9. Kết hợp đặc tả trong SQL

SQL cho phép kết hợp điều kiện trong WHERE bằng AND, OR và NOT:

~~~sql
SELECT order_id, customer_id, amount
FROM orders
WHERE status = 'READY'
  AND amount >= 500000
  AND (
      customer_type = 'MEMBER'
      OR promotion_code IS NOT NULL
  );
~~~

Truy vấn kết hợp các predicate để mô tả tập hàng cần lấy. Database optimizer có thể chọn thứ tự truy cập index, join và đánh giá điều kiện phù hợp; người viết truy vấn không mô tả từng bước vật lý.

### 9.1. Tái sử dụng bằng view

Một view có thể đóng gói một truy vấn được dùng nhiều lần:

~~~sql
CREATE VIEW active_customers AS
SELECT customer_id, name, region
FROM customers
WHERE status = 'ACTIVE';
~~~

Truy vấn khác có thể sử dụng view:

~~~sql
SELECT customer_id, name
FROM active_customers
WHERE region = 'NORTH';
~~~

View tạo tên và ranh giới tái sử dụng cho một phần truy vấn. Tùy database, view có thể được mở rộng vào truy vấn bên ngoài khi tối ưu. Không nên mặc định mọi view đều được materialize thành dữ liệu lưu sẵn.

### 9.2. Tái sử dụng bằng CTE

Common Table Expression (CTE) đặt tên cho một phần truy vấn:

~~~sql
WITH eligible_orders AS (
    SELECT order_id, customer_id, amount
    FROM orders
    WHERE status = 'READY'
      AND amount > 0
)
SELECT customer_id, COUNT(*) AS order_count
FROM eligible_orders
GROUP BY customer_id;
~~~

CTE giúp truy vấn dễ đọc và phân rã logic thành các phần có tên. Cách optimizer xử lý hoặc materialize CTE phụ thuộc hệ quản trị và phiên bản; cú pháp CTE không tự bảo đảm nó được tính đúng một lần.

### 9.3. Cẩn thận với NULL và logic ba giá trị

Trong SQL, so sánh với NULL thường tạo kết quả UNKNOWN thay vì TRUE hoặc FALSE. WHERE chỉ giữ các hàng mà biểu thức là TRUE.

Ví dụ:

~~~sql
WHERE NOT (discount_code = 'VIP')
~~~

Điều kiện này không tự động chọn hàng có discount_code là NULL, vì phép so sánh bên trong cho UNKNOWN và NOT UNKNOWN vẫn là UNKNOWN.

Nếu muốn bao gồm cả NULL, phải mô tả rõ:

~~~sql
WHERE discount_code <> 'VIP'
   OR discount_code IS NULL
~~~

Khi chuyển đặc tả logic từ ngôn ngữ hai giá trị sang SQL, cần xác định cách xử lý dữ liệu thiếu.

## 10. Mô-đun và tái sử dụng trong DSL, cấu hình

DSL (Domain-Specific Language) có thể cung cấp cú pháp để tạo và kết hợp đặc tả theo ngôn ngữ của một miền.

Ví dụ DSL giả định:

~~~text
specification CheckoutPolicy(order) {
    require Customer.Active(order.customer)
    require Inventory.Available(order.items)
    require Shipping.RegionSupported(order.address.region)
    require Payment.WithinLimit(order.customer, order.total)
}
~~~

Các từ require biểu thị điều kiện bắt buộc. DSL có thể ánh xạ chúng thành một biểu thức AND hoặc thành một cấu trúc đặc tả mà engine đánh giá.

### 10.1. Import và composition

Một DSL có thể cho phép nhập các mô-đun:

~~~text
import Customer.Policy
import Inventory.Policy
import Shipping.Policy

specification Checkout(order) =
    Customer.Policy.Active(order.customer)
    AND Inventory.Policy.Available(order.items)
    AND Shipping.Policy.Deliverable(order.address)
~~~

Import giúp tái sử dụng quy tắc đã được đặt tên và quản lý ở một nơi. Namespace tránh xung đột tên khi nhiều mô-đun cùng có đặc tả IsValid.

### 10.2. Tham số trong cấu hình

Một cấu hình có thể tham số hóa theo môi trường hoặc phân khúc:

~~~yaml
checkoutPolicy:
  minimumAmount: 100000
  maximumItems: 20
  allowedRegions:
    - NORTH
    - CENTRAL
~~~

Đặc tả có thể tham chiếu các tham số này:

~~~text
OrderAmount >= checkoutPolicy.minimumAmount
AND ItemCount <= checkoutPolicy.maximumItems
AND Region IN checkoutPolicy.allowedRegions
~~~

Cấu hình chỉ cung cấp giá trị. Schema và validation cần kiểm tra kiểu, miền giá trị, đơn vị và quan hệ giữa các trường trước khi engine sử dụng.

## 11. Phân biệt tái sử dụng, kế thừa và sao chép

Có nhiều cách chia sẻ quy tắc, nhưng chúng có chi phí bảo trì khác nhau.

| Cách làm | Đặc điểm | Rủi ro hoặc giới hạn |
|---|---|---|
| Tái sử dụng qua composition | Đặc tả tổng hợp tham chiếu đặc tả con | Cần quản lý phụ thuộc và ngữ nghĩa kết hợp |
| Tham số hóa | Một đặc tả dùng được với nhiều ngưỡng hoặc phạm vi | Tham số có thể tạo cấu hình không hợp lệ |
| Kế thừa | Đặc tả mới mở rộng hoặc thay thế đặc tả cũ | Có thể tạo coupling và quy tắc override khó hiểu |
| Sao chép | Mỗi nơi có một bản quy tắc riêng | Dễ lệch logic khi cập nhật |

Composition thường làm quan hệ rõ hơn: đặc tả lớn nói rõ nó cần những đặc tả con nào. Kế thừa có thể phù hợp khi có quan hệ phân loại thực sự, nhưng không nên dùng chỉ để tránh viết một hàm kết hợp.

## 12. Xung đột giữa các đặc tả

Khi kết hợp nhiều quy tắc, có thể xảy ra:

- Hai đặc tả đưa ra điều kiện mâu thuẫn.
- Một đặc tả yêu cầu giá trị lớn hơn ngưỡng mà đặc tả khác cho phép.
- Hai mô-đun đưa ra chính sách khác nhau cho cùng đối tượng.
- Một tham số không hợp lệ khiến miền nghiệm rỗng.
- Một quy tắc tổng quát và một quy tắc ngoại lệ có phạm vi chồng lấn.

Ví dụ:

~~~text
Rule A: amount >= 100
Rule B: amount <= 50
Combined: amount >= 100 AND amount <= 50
~~~

Không có giá trị amount nào thỏa mãn đặc tả tổng hợp. Đây là đặc tả không thỏa được (unsatisfiable specification).

### 12.1. Phát hiện mâu thuẫn

Tùy loại đặc tả, có thể phát hiện mâu thuẫn bằng:

- Kiểm tra miền giá trị và khoảng giao nhau.
- Static analysis.
- Constraint solver.
- Kiểm tra schema và cấu hình.
- Unit test và property-based test.
- Phân tích tập quy tắc tối thiểu gây mâu thuẫn (unsatisfiable core), nếu solver hỗ trợ.

Thông báo lỗi nên chỉ rõ những quy tắc hoặc tham số liên quan. Chỉ báo không hợp lệ thường chưa đủ để người vận hành tìm nguyên nhân.

### 12.2. Precedence và override

Một số hệ thống cho phép quy tắc cụ thể ghi đè quy tắc tổng quát. Ví dụ chính sách mặc định cho mọi khu vực và chính sách riêng cho một quốc gia.

Nếu có override, cần xác định:

- Quy tắc nào có phạm vi rộng hơn.
- Quy tắc nào được ưu tiên khi cùng khớp.
- Có cho phép nhiều quy tắc cùng áp dụng không.
- Kết quả khi hai quy tắc cùng mức ưu tiên nhưng mâu thuẫn.
- Ai được phép thay đổi thứ tự ưu tiên.

Không nên để thứ tự file hoặc thứ tự import vô tình trở thành chính sách nghiệp vụ nếu điều đó không được công bố trong hợp đồng.

### 12.3. Fail closed với chính sách bảo mật

Với quyền truy cập hoặc điều kiện an toàn, dữ liệu thiếu hay đặc tả xung đột nên dẫn đến trạng thái từ chối hoặc cần xác minh, thay vì tự động cho phép.

Ví dụ, nếu không xác định được người dùng có quyền truy cập tài nguyên, hệ thống không nên coi kết quả UNKNOWN là TRUE. Chính sách fail closed cần được thể hiện rõ trong đặc tả và kiểm thử.

## 13. Phiên bản và tương thích của mô-đun đặc tả

Khi nhiều module tái sử dụng một đặc tả, thay đổi của đặc tả đó có thể ảnh hưởng nhiều consumer.

Một mô-đun đặc tả nên có chính sách phiên bản:

- Thêm một đặc tả công khai mới thường có thể là thay đổi tương thích nếu không làm đổi kết quả cũ.
- Thay đổi tham số mặc định có thể làm đổi hành vi dù chữ ký không đổi.
- Siết điều kiện có thể khiến đối tượng trước đây hợp lệ trở thành không hợp lệ.
- Nới điều kiện có thể cho phép dữ liệu trước đây bị từ chối.
- Đổi cách xử lý NULL hoặc giá trị thiếu có thể thay đổi tập kết quả.
- Xóa hoặc đổi tên đặc tả công khai có thể phá vỡ consumer.

Nên kiểm tra các đặc tả được công bố như một API. Release notes cần mô tả thay đổi ngữ nghĩa, tham số và tác động dự kiến.

### 13.1. Tham số mặc định cần được quản lý

Giả sử một đặc tả dùng maximumItems = 10. Nếu phiên bản sau đổi thành 20, consumer không đổi mã nguồn nhưng kết quả đánh giá thay đổi.

Để tránh bất ngờ:

- Đặt giá trị mặc định tại một nơi có chủ sở hữu.
- Ghi nhận giá trị cấu hình thực tế khi chạy.
- Kiểm tra schema khi khởi động hoặc nạp cấu hình.
- Có thể version hóa chính sách theo tenant hoặc thời điểm.
- Kiểm thử khi nâng phiên bản mô-đun.

## 14. Kiểm thử đặc tả con và đặc tả tổng hợp

Kiểm thử cần bao phủ cả từng quy tắc riêng và kết quả sau khi kết hợp.

### 14.1. Unit test cho đặc tả con

Với OrderAmountAtLeast(500000), kiểm tra:

- 499.999 không đạt.
- 500.000 đạt.
- Giá trị âm hoặc null được xử lý theo hợp đồng.
- Tham số ngưỡng không hợp lệ bị từ chối.

Các trường hợp sát biên thường phát hiện lỗi tốt hơn chỉ kiểm tra một giá trị ở giữa miền.

### 14.2. Test phép hợp thành

Với A AND B:

| A | B | A AND B |
|---|---|---|
| false | false | false |
| false | true | false |
| true | false | false |
| true | true | true |

Với A OR B:

| A | B | A OR B |
|---|---|---|
| false | false | false |
| false | true | true |
| true | false | true |
| true | true | true |

Bảng chân trị giúp kiểm tra logic cơ bản. Với nhiều điều kiện, có thể dùng property-based testing để sinh dữ liệu và xác minh các tính chất.

### 14.3. Test refinement

Nếu Refined được cho là refinement của Base, kiểm tra:

~~~text
For every input x:
    Refined(x) = true
    IMPLIES Base(x) = true
~~~

Đối với hợp đồng thao tác, cần kiểm tra quan hệ precondition và postcondition theo quy tắc thay thế phù hợp.

### 14.4. Test mô-đun tích hợp

Ngoài unit test, cần kiểm tra:

- Các mô-đun nhập đúng phiên bản.
- Tham số được truyền đúng và có đơn vị.
- Namespace không xung đột.
- Override có kết quả như hợp đồng.
- Không có đặc tả tổng hợp nào vô nghiệm ngoài dự kiến.
- Thay đổi mô-đun không làm consumer hiện tại đổi kết quả ngoài dự kiến.

## 15. Tối ưu hóa khi đánh giá đặc tả tổng hợp

Khi đặc tả gồm nhiều predicate, engine có thể tối ưu cách đánh giá.

Các chiến lược có thể gồm:

- Short-circuit khi đã biết kết quả AND hoặc OR.
- Đánh giá điều kiện rẻ trước điều kiện đắt.
- Dùng index hoặc cache cho predicate phù hợp.
- Chia sẻ kết quả của biểu thức con nếu ngữ nghĩa cho phép.
- Biến đổi biểu thức logic tương đương.
- Lập kế hoạch thực thi cho constraint solver.

Ví dụ:

~~~text
CanCheckout =
    CustomerIsActive
    AND ExpensiveFraudAnalysis
~~~

Nếu CustomerIsActive là false, engine có thể không cần chạy phân tích gian lận tốn kém. Nhưng nếu cần trả về tất cả lý do từ chối, hệ thống phải đánh giá cả hai và thu thập kết quả.

### 15.1. Điều kiện để tối ưu an toàn

Việc đổi thứ tự hoặc tính lại predicate an toàn hơn khi đặc tả:

- Thuần (pure), không thay đổi trạng thái bên ngoài.
- Có kết quả xác định với cùng đầu vào.
- Không phụ thuộc thứ tự gọi.
- Không đọc dữ liệu thay đổi giữa các lần đánh giá, hoặc dùng snapshot nhất quán.
- Không chứa thao tác có tác dụng phụ.

Nếu predicate đọc dữ liệu thay đổi theo thời gian, hai lần đánh giá cùng một đặc tả có thể cho kết quả khác nhau. Cần xác định snapshot hoặc thời điểm dữ liệu được lấy.

## 16. Quy trình xây dựng đặc tả có thể tái sử dụng

Một quy trình thực tế:

1. Xác định quyết định hoặc trạng thái cần mô tả.
2. Liệt kê các quy tắc độc lập cấu thành quyết định.
3. Đặt tên đặc tả con theo ý nghĩa nghiệp vụ.
4. Xác định kiểu đầu vào, đầu ra và miền dữ liệu.
5. Chọn phép kết hợp: AND, OR, NOT, implication hoặc quan hệ hợp đồng.
6. Tách điều kiện logic khỏi thao tác có tác dụng phụ.
7. Nhóm các đặc tả liên quan thành mô-đun.
8. Công bố giao diện, namespace và tham số.
9. Kiểm tra mâu thuẫn, giá trị mặc định và quy tắc override.
10. Viết unit test cho đặc tả con và test cho đặc tả tổng hợp.
11. Kiểm tra tương thích khi thay đổi mô-đun hoặc tham số.
12. Quan sát kết quả và lý do không thỏa trong môi trường vận hành.

## 17. Những lỗi thường gặp

**Một đặc tả chứa quá nhiều trách nhiệm.** Quy tắc khó hiểu, khó tái sử dụng và khó xác định chủ sở hữu.

**Sao chép cùng một điều kiện vào nhiều mô-đun.** Khi nghiệp vụ thay đổi, các bản sao có thể cho kết quả khác nhau.

**Dùng OR thay cho XOR.** Hệ thống vô tình cho phép nhiều lựa chọn cùng đúng dù nghiệp vụ yêu cầu chính xác một.

**Nhầm AND với thứ tự thực thi.** Logic kết hợp không đảm bảo engine chạy các điều kiện theo thứ tự viết.

**Đặt tác dụng phụ trong predicate.** Engine có thể gọi lặp hoặc đổi thứ tự đánh giá, dẫn đến gửi message hay cập nhật dữ liệu nhiều lần.

**Tham số không có đơn vị hoặc miền hợp lệ.** Cấu hình sai có thể âm thầm làm thay đổi quyết định.

**Override không có precedence rõ ràng.** Kết quả phụ thuộc thứ tự import hoặc cấu hình ngoài ý muốn.

**Không phát hiện đặc tả vô nghiệm.** Không có đối tượng nào có thể thỏa điều kiện tổng hợp.

**Thay đổi default mà không kiểm tra tương thích.** Consumer không đổi mã nguồn nhưng hành vi đã thay đổi.

**Không phân biệt lỗi đầu tiên và toàn bộ vi phạm.** Người dùng không nhận đủ lý do cần sửa.

## 18. Nhìn theo lập trình khai báo

Hợp thành đặc tả cho phép mô tả một quyết định phức tạp bằng cách kết hợp các quy tắc nhỏ, có tên và có thể tái sử dụng. Đặc tả con xác định điều kiện; mô-đun tổ chức các điều kiện theo trách nhiệm; tham số hóa cho phép dùng cùng quy tắc với các ngưỡng hoặc phạm vi khác nhau.

Engine có thể diễn giải biểu thức logic, tối ưu thứ tự đánh giá, chọn chiến lược kiểm tra hoặc giải constraint. Người thiết kế cần giữ ngữ nghĩa rõ ràng: AND và OR là quan hệ logic, refinement là quan hệ đặc tả cụ thể hóa đặc tả tổng quát, còn composition tuần tự cần bảo đảm hậu điều kiện của bước trước đáp ứng tiền điều kiện của bước sau.

Khi các đặc tả được đặt tên, phân mô-đun và kiểm thử đúng cách, hệ thống dễ thay đổi chính sách mà không phải sao chép điều kiện ở nhiều nơi. Muốn duy trì độ tin cậy, cần kiểm soát tham số, phiên bản, mâu thuẫn, tác dụng phụ và cách engine đánh giá.

## 19. Kết luận

Đặc tả con giúp chia một quy tắc lớn thành các điều kiện nhỏ có ý nghĩa độc lập. Composition kết hợp chúng bằng AND, OR, NOT hoặc implication; hợp đồng có thể được nối tuần tự khi postcondition của bước trước đáp ứng precondition của bước sau. Refinement làm đặc tả cụ thể hơn nhưng vẫn giữ cam kết của đặc tả gốc.

Mô-đun đặc tả tạo ranh giới trách nhiệm và giao diện tái sử dụng. Tham số hóa cho phép một quy tắc dùng với nhiều ngưỡng, phạm vi hoặc chính sách. Trong Java, Specification Pattern có thể biểu diễn predicate kết hợp; trong SQL, WHERE, view và CTE giúp tổ chức điều kiện truy vấn; DSL và cấu hình có thể nhập mô-đun và truyền tham số. Để các đặc tả có thể duy trì lâu dài, cần kiểm tra mâu thuẫn, quy tắc override, tính tương thích và tác dụng phụ của quá trình đánh giá.
