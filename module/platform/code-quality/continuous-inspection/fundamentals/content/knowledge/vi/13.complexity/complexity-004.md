# Độ sâu lồng nhau, số nhánh và trách nhiệm của phương thức

Độ phức tạp của mã ảnh hưởng đến khả năng hiểu, kiểm thử và sửa đổi phần mềm. Một phương thức có nhiều điều kiện, nhiều nhánh và nhiều tầng lồng nhau thường buộc người đọc phải theo dõi nhiều trạng thái cùng lúc. Khi các trách nhiệm nghiệp vụ khác nhau bị gom vào một phương thức, việc xác định nơi cần sửa và dự đoán tác động cũng trở nên khó khăn.

Trong đánh giá chất lượng mã liên tục, complexity là một tín hiệu giúp nhóm tìm khu vực cần review. Chỉ số này nên được xem cùng coverage, duplication, cảnh báo phân tích tĩnh và ngữ cảnh nghiệp vụ. Mục tiêu không phải làm mọi phương thức ngắn nhất hoặc đưa mọi con số về một ngưỡng máy móc; mục tiêu là tổ chức logic sao cho người phát triển có thể hiểu được luồng xử lý, xác minh các trường hợp quan trọng và thay đổi một trách nhiệm mà ít gây ảnh hưởng ngoài dự kiến.

## 1. Hiểu ba nguồn tạo ra độ phức tạp

Khi xem xét một phương thức, hãy quan sát ba khía cạnh có liên hệ với nhau:

- **Độ sâu lồng nhau:** số tầng điều kiện, vòng lặp hoặc khối điều khiển mà người đọc phải đi qua để hiểu một câu lệnh.
- **Số nhánh:** số quyết định hoặc đường xử lý khác nhau mà chương trình có thể đi theo.
- **Trách nhiệm của phương thức:** số mục đích hoặc quy tắc khác nhau mà phương thức đang đảm nhiệm.

Ba khía cạnh không đo cùng một thứ. Một phương thức có thể có nhiều nhánh nhưng không lồng sâu; một phương thức khác có ít nhánh nhưng nhiều tầng lồng nhau. Một phương thức cũng có thể có số nhánh không quá lớn nhưng vẫn khó bảo trì vì vừa kiểm tra quyền, tính phí, ghi dữ liệu và gửi thông báo.

| Khía cạnh | Dấu hiệu thường gặp | Khó khăn tạo ra |
|---|---|---|
| Độ sâu lồng nhau | `if` trong `if`, vòng lặp trong điều kiện, nhiều khối `else` | Phải nhớ các điều kiện bao ngoài để hiểu một dòng |
| Số nhánh | Nhiều `if`, `else if`, `switch`, vòng lặp hoặc toán tử điều kiện | Có nhiều đường đi cần xem xét và kiểm thử |
| Trách nhiệm phương thức | Một phương thức xử lý nhiều bước nghiệp vụ hoặc nhiều loại tác động | Sửa một phần có thể ảnh hưởng các phần khác; khó đặt tên và kiểm thử rõ ràng |

Độ phức tạp thường tích lũy khi cả ba cùng xuất hiện: phương thức vừa có nhiều quyết định, vừa lồng sâu, vừa xử lý nhiều mục đích. Khi đó, việc review và dự đoán hành vi trở nên khó hơn đáng kể.

## 2. Độ sâu lồng nhau: khi luồng xử lý bị che khuất

Lồng nhau là cách biểu diễn một hành động chỉ được thực hiện khi các điều kiện bao ngoài thỏa mãn. Cấu trúc này hữu ích khi thể hiện quan hệ phụ thuộc rõ ràng, nhưng nhiều tầng lồng nhau khiến người đọc phải giữ một chuỗi điều kiện trong đầu.

Ví dụ:

```java
public Receipt checkout(Order order, Customer customer) {
    if (order != null) {
        if (customer != null) {
            if (customer.isActive()) {
                if (order.hasItems()) {
                    if (paymentService.isAvailable(customer)) {
                        return paymentService.pay(order, customer);
                    }
                }
            }
        }
    }
    throw new CheckoutException("Checkout is not available");
}
```

Muốn hiểu lệnh `pay`, người đọc phải lần lượt nhớ rằng đơn hàng tồn tại, khách hàng tồn tại và đang hoạt động, đơn có sản phẩm, dịch vụ thanh toán sẵn sàng. Khi số tầng tăng, khó nhìn nhanh được điều kiện nào bảo vệ một hành động và nhánh nào xử lý trường hợp thất bại.

### Guard clause để làm rõ điều kiện dừng

Nếu các điều kiện đầu phương thức chỉ dùng để từ chối trường hợp không hợp lệ, có thể dùng guard clause (điều kiện chặn sớm). Cách viết này xử lý các trường hợp không thể tiếp tục trước, sau đó để luồng chính ở mức thụt lề thấp:

```java
public Receipt checkout(Order order, Customer customer) {
    if (order == null) {
        throw new CheckoutException("Order is required");
    }
    if (customer == null || !customer.isActive()) {
        throw new CheckoutException("Active customer is required");
    }
    if (!order.hasItems()) {
        throw new CheckoutException("Order has no items");
    }
    if (!paymentService.isAvailable(customer)) {
        throw new CheckoutException("Payment is unavailable");
    }

    return paymentService.pay(order, customer);
}
```

Luồng thành công hiện rõ ở cuối phương thức và mỗi điều kiện thất bại có vị trí riêng. Số quyết định logic không nhất thiết giảm; điều được cải thiện là cách tổ chức và độ dễ theo dõi.

Guard clause phù hợp khi điều kiện kiểm tra thể hiện trường hợp không thể tiếp tục. Không nên chuyển mọi `if` thành return sớm nếu điều đó làm mất quan hệ giữa các bước, tạo nhiều điểm thoát khó theo dõi hoặc che khuất quy tắc nghiệp vụ quan trọng.

### Độ sâu lồng nhau không phải lúc nào cũng xấu

Một cấu trúc lồng nhau nông và thể hiện quan hệ rõ có thể dễ hiểu hơn một chuỗi điều kiện tách rời. Ví dụ, duyệt từng dòng đơn hàng và chỉ xử lý dòng hợp lệ có thể là luồng tự nhiên:

```java
for (OrderLine line : order.lines()) {
    if (line.isEligible()) {
        applyDiscount(line);
    }
}
```

Điều cần chú ý là số tầng, độ dài khối bên trong, số trạng thái cần theo dõi và liệu có thể diễn đạt luồng chính rõ ràng hơn hay không. Không có một giới hạn số tầng duy nhất phù hợp với mọi ngôn ngữ và dự án.

## 3. Số nhánh: nhiều đường đi cần hiểu và kiểm thử

Nhánh xuất hiện khi chương trình có thể chọn giữa các đường xử lý. Những cấu trúc thường tạo nhánh gồm:

- `if`, `else if`, `else`.
- `switch` hoặc biểu thức lựa chọn tương đương.
- Vòng lặp như `for`, `while`, vì điều kiện lặp tạo ra đường tiếp tục hoặc kết thúc.
- Toán tử điều kiện `?:`.
- Các toán tử logic `&&` và `||` có thể tạo các quyết định con, tùy cách đo của công cụ.
- Xử lý ngoại lệ và các cấu trúc điều khiển khác theo ngôn ngữ.

Ví dụ:

```java
public ShippingOption chooseShipping(Order order, Customer customer) {
    if (order.isInternational()) {
        if (order.value().isAbove(customsThreshold)) {
            return ShippingOption.CUSTOMS_REVIEW;
        }
        return ShippingOption.INTERNATIONAL;
    }

    if (customer.isPremium() && order.value().isAbove(freeShippingThreshold)) {
        return ShippingOption.FREE;
    }

    if (order.isExpressRequested()) {
        return ShippingOption.EXPRESS;
    }

    return ShippingOption.STANDARD;
}
```

Phương thức này có nhiều kết quả tùy theo loại đơn, giá trị, hạng khách hàng và yêu cầu giao nhanh. Reviewer cần kiểm tra các tổ hợp quan trọng, chẳng hạn đơn quốc tế có giá trị trên ngưỡng hải quan, khách hàng premium có đơn đủ điều kiện miễn phí, hoặc đơn yêu cầu giao nhanh nhưng không đủ điều kiện ưu đãi.

Khi số nhánh tăng, số đường đi tiềm năng cũng tăng. Không phải lúc nào cũng cần kiểm thử mọi tổ hợp có thể có; nhóm cần xác định các quyết định độc lập, trường hợp biên và các kết hợp có ý nghĩa nghiệp vụ. Nếu các điều kiện phụ thuộc lẫn nhau, cần hiểu quan hệ đó để tránh tạo test cho trạng thái không thể xảy ra.

## 4. Cyclomatic complexity: đo độ phức tạp luồng điều khiển

Cyclomatic complexity (độ phức tạp chu trình) là thước đo dựa trên cấu trúc luồng điều khiển. Nó ước lượng số đường đi độc lập trong một đồ thị điều khiển của chương trình. Một công thức tổng quát là:

\[
M = E - N + 2P
\]

Trong đó:

- \(E\) là số cạnh trong đồ thị luồng điều khiển.
- \(N\) là số nút trong đồ thị.
- \(P\) là số thành phần liên thông của đồ thị; với một phương thức thông thường có một điểm vào, \(P=1\).

Với một phương thức đơn giản, một cách ước lượng thường dùng là số điểm quyết định cộng một. Tuy nhiên, cách đếm cụ thể phụ thuộc vào cấu trúc ngôn ngữ và công cụ. Các biểu thức logic ghép, `switch`, vòng lặp, toán tử điều kiện và cách xử lý ngoại lệ có thể được tính khác nhau giữa analyzer.

Ví dụ:

```java
public String classify(int score) {
    if (score >= 90) {
        return "A";
    }
    if (score >= 75) {
        return "B";
    }
    return "C";
}
```

Phương thức có hai điểm quyết định `if`, nên theo cách ước lượng đơn giản, cyclomatic complexity là 3. Có ba đường đi độc lập: đạt mức A; không đạt A nhưng đạt B; không đạt cả A và B.

Cyclomatic complexity hữu ích khi xem xét số đường đi cần kiểm thử. Nó không đo trực tiếp độ khó hiểu của tên biến, chất lượng phân chia trách nhiệm, độ dài phương thức hoặc độ phức tạp nghiệp vụ. Một phương thức có chỉ số thấp vẫn có thể khó hiểu nếu chứa nhiều biểu thức khó đọc hoặc gọi các hàm có tác dụng phụ không rõ ràng.

## 5. Cognitive complexity: độ khó khi đọc và hiểu

Cognitive complexity (độ phức tạp nhận thức) được thiết kế để phản ánh mức nỗ lực cần thiết khi người đọc theo dõi luồng điều khiển. Các công cụ như SonarAnalyzer có thể sử dụng quy tắc tính điểm riêng, trong đó cấu trúc điều khiển làm tăng điểm và lồng nhau thường làm tăng thêm mức phạt.

Ví dụ, hai đoạn sau có thể có số nhánh tương tự nhưng mức dễ hiểu khác nhau:

```java
if (order != null) {
    if (order.customer() != null) {
        if (order.customer().isActive()) {
            process(order);
        }
    }
}
```

```java
if (order == null) return;
if (order.customer() == null) return;
if (!order.customer().isActive()) return;

process(order);
```

Đoạn thứ hai giảm độ lồng nhau và làm luồng xử lý chính dễ nhìn hơn. Cyclomatic complexity có thể vẫn phản ánh các quyết định tương ứng, nhưng cognitive complexity của đoạn thứ hai thường thấp hơn theo các quy tắc tính có xét lồng nhau.

Không nên coi cognitive complexity là phép đo khách quan tuyệt đối về mức dễ hiểu. Điểm số phụ thuộc vào thuật toán của công cụ và không hiểu đầy đủ ngữ cảnh nghiệp vụ, tên gọi hoặc kiến thức của người đọc. Hãy dùng nó như một tín hiệu để tìm đoạn cần review, sau đó xác minh bằng cách đọc mã.

### So sánh hai chỉ số

| Chỉ số | Tập trung đo | Có ích khi | Giới hạn |
|---|---|---|---|
| Cyclomatic complexity | Số đường đi độc lập trong luồng điều khiển | Ước lượng các đường đi và thiết kế kiểm thử | Không phản ánh đầy đủ mức khó đọc hoặc trách nhiệm nghiệp vụ |
| Cognitive complexity | Mức gián đoạn luồng đọc và độ khó theo dõi cấu trúc | Tìm logic lồng sâu hoặc luồng điều khiển khó theo dõi | Cách tính phụ thuộc công cụ; không thay thế đánh giá của con người |

Nếu dự án theo dõi cả hai, nên lưu tên công cụ và phiên bản analyzer để các lần đo có thể so sánh. Không so sánh trực tiếp hai con số nếu chúng được tạo bởi các định nghĩa hoặc công cụ khác nhau.

## 6. Trách nhiệm của phương thức: một nơi, một mục đích rõ ràng

Một phương thức dễ bảo trì thường có mục đích có thể diễn đạt bằng một câu ngắn và tên gọi phản ánh đúng mục đích đó. Khi phương thức vừa kiểm tra điều kiện, vừa tính toán, vừa lưu dữ liệu, vừa gửi thông báo, người đọc khó xác định đâu là quy tắc chính và đâu là chi tiết triển khai.

Ví dụ phương thức xử lý đơn hàng:

```java
public void completeOrder(Order order) {
    validateCustomer(order);
    Money discount = calculateDiscount(order);
    Money shipping = calculateShipping(order);
    Money total = order.subtotal().minus(discount).plus(shipping);
    paymentGateway.charge(order.paymentMethod(), total);
    order.markPaid();
    orderRepository.save(order);
    emailService.sendReceipt(order);
}
```

Các lời gọi đã được đặt tên, nhưng phương thức vẫn điều phối nhiều bước nghiệp vụ và nhiều tác động bên ngoài. Điều đó có thể chấp nhận nếu `completeOrder` thực sự là một ca sử dụng điều phối. Tuy nhiên, nếu nó còn chứa hàng loạt điều kiện tính ưu đãi, xử lý tồn kho, phân quyền và gửi thông báo theo từng loại khách hàng, phương thức sẽ trở nên khó theo dõi và khó kiểm thử.

### Nhận diện phương thức có quá nhiều trách nhiệm

- Tên phương thức phải dùng nhiều từ nối như `and`, `then`, `also` để mô tả tất cả việc nó làm.
- Một phần phương thức thay đổi thường xuyên vì lý do khác với phần còn lại.
- Có thể viết nhiều nhóm test độc lập cho các phần không liên quan.
- Phương thức nhận nhiều tham số hoặc cờ boolean để chọn nhiều chế độ xử lý.
- Một số biến chỉ được dùng trong một đoạn lớn, còn phần khác không cần biết đến chúng.
- Việc sửa một quy tắc buộc người đọc phải xem lại nhiều nhánh không liên quan.

Đây là dấu hiệu cần điều tra, không phải quy tắc bắt buộc phải tách. Một phương thức điều phối có thể gọi nhiều dịch vụ mà vẫn có trách nhiệm thống nhất nếu nó biểu diễn một ca sử dụng rõ ràng. Điều quan trọng là ranh giới của nó có ý nghĩa và các chi tiết bên trong không làm mờ mục đích chính.

## 7. Kỹ thuật giảm độ phức tạp mà vẫn giữ đúng hành vi

Khi phương thức khó hiểu, hãy xác định nguồn gây khó trước khi sửa. Một số kỹ thuật thường hữu ích:

### 7.1. Dùng guard clause cho trường hợp không hợp lệ

Đưa các điều kiện từ chối hoặc kết thúc sớm lên đầu phương thức để luồng thành công ít lồng nhau hơn. Mỗi guard nên diễn đạt một lý do rõ ràng và không làm thay đổi thứ tự kiểm tra có ý nghĩa.

### 7.2. Tách phương thức theo ý nghĩa nghiệp vụ

Trích xuất một nhóm câu lệnh thành phương thức mới khi nhóm đó có tên thể hiện một bước hoặc quy tắc độc lập. Ví dụ, `calculateEligibleDiscount(order)` dễ hiểu hơn một đoạn điều kiện dài được nhúng trong `completeOrder`.

```java
public Money calculateDiscount(Order order) {
    if (!order.customer().isActive()) {
        return Money.zero(order.currency());
    }
    if (!order.customer().isPremium()) {
        return Money.zero(order.currency());
    }
    return discountPolicy.forOrder(order);
}
```

Tên phương thức nên nói rõ ý nghĩa, còn chi tiết về ngưỡng hoặc điều kiện có thể được quản lý trong policy tương ứng nếu chúng là quy tắc có thể thay đổi độc lập.

### 7.3. Thay chuỗi điều kiện bằng cấu trúc thể hiện quy tắc

Nếu nhiều nhánh chọn hành vi theo loại hoặc trạng thái, có thể dùng `switch`, bảng ánh xạ, strategy hoặc polymorphism khi phù hợp với thiết kế. Chọn cấu trúc làm rõ quy tắc và giúp thêm trường hợp mới có vị trí rõ ràng. Không nên tạo hierarchy lớp chỉ để giảm số `if` nếu nó làm hệ thống khó hiểu hơn.

### 7.4. Đặt biểu thức phức tạp vào tên có ý nghĩa

Thay vì lặp một biểu thức điều kiện dài, có thể tạo phương thức hoặc biến boolean có tên diễn đạt quy tắc:

```java
boolean eligibleForFreeShipping = order.isDomestic()
    && customer.isPremium()
    && order.subtotal().isAtLeast(freeShippingThreshold);

if (eligibleForFreeShipping) {
    return ShippingOption.FREE;
}
```

Tên `eligibleForFreeShipping` giúp người đọc hiểu mục đích trước khi xem chi tiết điều kiện. Nếu biểu thức có nhiều quy tắc độc lập, có thể tách thành các phương thức nhỏ hơn với tên cụ thể.

### 7.5. Giảm trạng thái ẩn và tác dụng phụ

Phương thức thay đổi nhiều biến dùng chung hoặc phụ thuộc vào trạng thái bên ngoài khó được hiểu chỉ từ tham số. Ưu tiên truyền dữ liệu cần thiết, trả kết quả rõ ràng và giới hạn nơi thay đổi trạng thái. Nếu tác dụng phụ là phần cần thiết của nghiệp vụ, hãy đặt nó ở ranh giới dễ nhận biết và kiểm thử.

### 7.6. Giữ tính kết dính khi tách phương thức

Không tách chỉ vì phương thức vượt một số dòng hoặc một điểm complexity. Một phương thức mới nên gom các câu lệnh cùng phục vụ một mục đích và có thể được đặt tên rõ. Tách quá nhỏ có thể tạo ra nhiều lần nhảy giữa các phương thức, làm người đọc khó theo dõi toàn bộ luồng.

## 8. Ví dụ refactor: xử lý điều kiện tính phí

Giả sử một phương thức tính phí giao hàng đang kiểm tra loại đơn, hạng khách hàng, khu vực và yêu cầu giao nhanh. Khi tất cả điều kiện nằm trong một chuỗi lồng nhau, khó nhìn ra thứ tự ưu tiên giữa các chính sách:

```java
public ShippingOption choose(Order order, Customer customer) {
    if (order != null) {
        if (customer != null) {
            if (order.isInternational()) {
                if (order.value().isAbove(customsThreshold)) {
                    return ShippingOption.CUSTOMS_REVIEW;
                } else {
                    return ShippingOption.INTERNATIONAL;
                }
            } else {
                if (customer.isPremium()) {
                    if (order.value().isAtLeast(freeShippingThreshold)) {
                        return ShippingOption.FREE;
                    }
                }
                if (order.isExpressRequested()) {
                    return ShippingOption.EXPRESS;
                }
                return ShippingOption.STANDARD;
            }
        }
    }
    throw new IllegalArgumentException("Order and customer are required");
}
```

Có thể làm rõ luồng bằng guard clause và tách chính sách quốc tế:

```java
public ShippingOption choose(Order order, Customer customer) {
    if (order == null || customer == null) {
        throw new IllegalArgumentException("Order and customer are required");
    }

    if (order.isInternational()) {
        return chooseInternational(order);
    }

    if (isEligibleForFreeShipping(order, customer)) {
        return ShippingOption.FREE;
    }

    if (order.isExpressRequested()) {
        return ShippingOption.EXPRESS;
    }

    return ShippingOption.STANDARD;
}

private ShippingOption chooseInternational(Order order) {
    return order.value().isAbove(customsThreshold)
        ? ShippingOption.CUSTOMS_REVIEW
        : ShippingOption.INTERNATIONAL;
}

private boolean isEligibleForFreeShipping(Order order, Customer customer) {
    return customer.isPremium()
        && order.value().isAtLeast(freeShippingThreshold);
}
```

Đoạn sau thể hiện thứ tự ưu tiên rõ hơn: đơn quốc tế được xử lý trước; với đơn nội địa, ưu đãi miễn phí được xét trước giao nhanh; còn lại là giao tiêu chuẩn. Phương thức chính có trách nhiệm điều phối lựa chọn, còn điều kiện quốc tế và điều kiện miễn phí có tên riêng.

Đây là ví dụ minh họa; các kiểu dữ liệu và chính sách cần được định nghĩa theo ứng dụng. Khi refactor thực tế, phải xác minh thứ tự ưu tiên và các trường hợp ngoại lệ có giữ nguyên hay không. Không nên thay đổi hành vi chỉ để làm mã ngắn hơn.

## 9. Độ phức tạp và thiết kế kiểm thử

Cyclomatic complexity có liên hệ với số đường đi độc lập và thường được dùng như một gợi ý về số trường hợp kiểm thử cấu trúc cần xem xét. Tuy nhiên, một bộ test tốt phải xác minh hành vi và quy tắc nghiệp vụ, không chỉ chạy qua các nhánh.

Khi thiết kế test cho phương thức có nhiều nhánh, hãy:

1. Liệt kê các quyết định và điều kiện quan trọng.
2. Xác định kết quả mong đợi ở mỗi nhánh chính.
3. Kiểm tra giá trị biên của ngưỡng, thời gian, số lượng và trạng thái.
4. Xem xét các kết hợp điều kiện có ý nghĩa và các trường hợp loại trừ nhau.
5. Kiểm tra đường lỗi, ngoại lệ và hành vi khi phụ thuộc bên ngoài không sẵn sàng.
6. Đảm bảo test phát hiện được kết quả sai, không chỉ thực thi dòng mã.

### Coverage không đồng nghĩa với chất lượng test

Line coverage cho biết dòng mã nào được thực thi. Branch coverage cho biết các nhánh điều kiện nào được đi qua theo định nghĩa của công cụ. Một test có thể chạy qua một nhánh nhưng không xác minh kết quả trả về hoặc tác dụng phụ. Vì vậy, coverage cao không chứng minh mọi hành vi đã được kiểm tra đúng.

Ví dụ, với điều kiện:

```java
if (customer.isPremium() && order.total().isAtLeast(threshold)) {
    return ShippingOption.FREE;
}
```

Nên có test cho khách hàng premium với đơn đạt ngưỡng, khách hàng premium với đơn dưới ngưỡng, khách hàng thường với đơn đạt ngưỡng và trường hợp biên đúng bằng ngưỡng. Nếu ngôn ngữ hoặc công cụ hỗ trợ đo điều kiện con, cần hiểu branch/condition coverage mà báo cáo thể hiện.

Khi refactor để giảm độ phức tạp, hãy giữ test hồi quy trước và sau thay đổi. Nếu có thể, bổ sung test trước khi thay cấu trúc để xác nhận hành vi hiện tại; sau refactor, chạy lại cùng bộ test và xem xét các nhánh mới phát sinh do cách tách.

## 10. Dùng complexity trong commit, PR và CI

Đánh giá liên tục giúp nhóm nhận ra độ phức tạp tăng ngay trong thay đổi đang được review. Một quy trình thực tế có thể gồm:

- **Commit:** chạy formatter, linter hoặc kiểm tra nhanh để phát hiện cấu trúc đáng ngờ khi người viết còn nhớ ý định.
- **Pull request:** xem phương thức mới hoặc bị sửa có tăng nhánh, tăng lồng nhau hoặc nhận thêm trách nhiệm không; yêu cầu giải thích khi điểm số vượt ngưỡng nhóm thống nhất.
- **CI:** chạy analyzer nhất quán, gắn kết quả với commit SHA và lưu cảnh báo cùng phiên bản rule/profile.
- **Quality gate:** đặt điều kiện cho complexity trên mã mới hoặc ngăn các phương thức mới vượt ngưỡng đã chọn.
- **Theo dõi:** xem xu hướng theo module và khu vực nghiệp vụ, kết hợp lịch sử thay đổi và cảnh báo thực tế.

Không nên dùng một ngưỡng complexity chung cho mọi phương thức mà không xét vai trò. Một bộ chuyển đổi cú pháp hoặc parser có thể cần nhiều nhánh rõ ràng; một phương thức nghiệp vụ đơn giản nhưng có quá nhiều nhánh lại có thể cần thiết kế lại. Ngưỡng nên là điểm bắt đầu cho review, không phải tiêu chuẩn duy nhất để quyết định chất lượng.

### Đọc chỉ số trong ngữ cảnh

| Dấu hiệu | Có thể cho thấy | Cần kiểm tra thêm |
|---|---|---|
| Cyclomatic complexity cao | Nhiều đường đi độc lập cần xem xét | Nhánh nào có ý nghĩa nghiệp vụ, test đã bao phủ chưa |
| Cognitive complexity cao | Luồng đọc có nhiều điểm rẽ hoặc lồng sâu | Có thể dùng guard clause hoặc tách bước không |
| Phương thức dài và nhiều biến cục bộ | Có thể đang gom nhiều bước hoặc trạng thái | Các nhóm câu lệnh có trách nhiệm riêng không |
| Nhiều tham số hoặc cờ boolean | Phương thức có thể hỗ trợ nhiều chế độ khác nhau | Có thể biểu diễn bằng kiểu hoặc hành vi có tên rõ hơn không |
| Complexity thấp nhưng vẫn khó hiểu | Tên gọi, tác dụng phụ hoặc quy tắc nghiệp vụ có thể không rõ | Đọc hợp đồng, dependency và ngữ cảnh sử dụng |

Khi complexity tăng trong PR, hãy ưu tiên xem phần mã mới hoặc phần phương thức vừa thay đổi. Nếu một phương thức cũ vốn phức tạp nhưng không thuộc phạm vi PR, có thể ghi nhận thành công việc riêng; nếu thay đổi mới phụ thuộc trực tiếp vào logic đó, nên xem xét xử lý phần liên quan để tránh làm rủi ro tăng thêm.

## 11. Checklist review độ phức tạp

- [ ] Có thể diễn đạt mục đích chính của phương thức bằng một câu rõ ràng.
- [ ] Độ sâu lồng nhau đủ nông để theo dõi điều kiện bao ngoài.
- [ ] Các nhánh thể hiện quy tắc có ý nghĩa và không lặp điều kiện không cần thiết.
- [ ] Thứ tự ưu tiên giữa các nhánh được thể hiện rõ.
- [ ] Phương thức không gom nhiều trách nhiệm có lý do thay đổi độc lập.
- [ ] Tên phương thức và biến diễn đạt ý định thay vì chỉ mô tả thao tác chung chung.
- [ ] Tác dụng phụ và trạng thái được thay đổi ở vị trí dễ nhận biết.
- [ ] Test xác minh các nhánh quan trọng, trường hợp biên và đường lỗi.
- [ ] Coverage được đọc cùng assertion và hành vi mong đợi.
- [ ] Complexity được đánh giá theo định nghĩa công cụ, phạm vi mã mới và ngữ cảnh nghiệp vụ.
- [ ] Refactor giữ nguyên hành vi và không tạo abstraction quá mức.

Độ sâu lồng nhau, số nhánh và trách nhiệm của phương thức là ba góc nhìn bổ sung để hiểu độ phức tạp. Kết hợp chúng với cyclomatic complexity, cognitive complexity và kiểm thử có ý nghĩa giúp nhóm nhận diện khu vực khó bảo trì, tổ chức lại luồng xử lý và kiểm soát rủi ro thay đổi trong commit, PR và CI.
