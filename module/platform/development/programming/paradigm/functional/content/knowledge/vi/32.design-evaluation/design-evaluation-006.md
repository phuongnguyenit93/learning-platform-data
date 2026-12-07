# Khi nào chọn hàm bậc cao, đối tượng chiến lược hoặc vòng lặp?

Khi đánh giá một thiết kế phần mềm, chúng ta thường đứng trước ba cách diễn đạt cùng một nhu cầu: truyền **hàm bậc cao** (*higher-order function, HOF*), tạo **đối tượng chiến lược** (*Strategy object*) hoặc viết một **vòng lặp** (*loop*) rõ ràng. Ví dụ, một ứng dụng phải duyệt các dòng đơn hàng, lựa chọn dòng được áp dụng chính sách rồi tính tổng. Ta có thể truyền một predicate vào hàm xử lý; tạo một class đại diện cho chính sách; hoặc dùng vòng for cùng điều kiện if.

Không có lựa chọn nào tự động “hiện đại”, “thuần túy” hay “nhanh nhất”. Mỗi cách giải quyết một câu hỏi hơi khác:

- **Hàm bậc cao:** *Hành vi nào cần thay đổi và được truyền vào phép xử lý?*
- **Strategy object:** *Chính sách nào có danh tính, cấu hình, nhiều thao tác hoặc vòng đời cần được mô hình hóa?*
- **Vòng lặp:** *Dữ liệu được duyệt, tích lũy, dừng sớm hoặc cập nhật cục bộ bằng cách nào?*

Quan trọng hơn, **ba lựa chọn không loại trừ nhau**. Một hàm bậc cao có thể chứa vòng lặp; một Strategy object có thể triển khai bằng một hàm thuần túy; một vòng lặp có thể gọi một strategy hoặc callback. Tư duy lập trình hàm giúp đánh giá **hợp đồng giá trị, mức độ hợp thành, tính thuần túy và tác dụng phụ** mà không biến tên mẫu thiết kế thành mục tiêu tự thân.

Bài thuộc chương **Đánh giá thiết kế** của module **FUNCTIONAL_PROGRAMMING**, liên hệ các khái niệm pure function, immutable data, higher-order function, composition, folds, lazy evaluation và trách nhiệm quản lý hiệu ứng với những quyết định kỹ thuật thường gặp. Ví dụ chính dùng **Java 8+** để có thể chạy bằng JDK phổ biến; các đoạn **TypeScript** minh họa cách nhìn tương tự với function-as-value và object interface. Bài tập hướng tới khả năng **lý giải lựa chọn** chứ không chỉ viết được ba phiên bản cú pháp.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **truyền hành vi** (HOF/Strategy) với **cách duyệt dữ liệu** (loop/Stream).
2. Giải thích vì sao một Strategy có thể được biểu diễn bằng object hoặc lambda nhưng hai kiểu biểu diễn có những đánh đổi khác nhau.
3. Chọn HOF khi hành vi nhỏ, ổn định, hợp thành tốt và ít nhu cầu quản lý vòng đời.
4. Chọn Strategy object khi một chính sách có **tên miền, nhiều phép toán liên quan, cấu hình hoặc giao thức sử dụng**.
5. Chọn vòng lặp khi xử lý tuyến tính đơn giản, cần điều khiển thứ tự, dừng sớm, kiểm tra lỗi từng bước hoặc tối ưu điểm nóng đã đo.
6. Thiết kế cùng một tính toán theo ba cách và bảo đảm chúng **tương đương về ngữ nghĩa**.
7. Phân biệt **hàm thuần túy**, callback có side effect, strategy stateful và biến tích lũy cục bộ.
8. Đánh giá độ dễ đọc, mở rộng, khả năng test, hiệu năng, allocation, debug, thread safety và xử lý lỗi.
9. Nhận diện các anti-pattern như overengineering, boolean parameters, service locator, hidden state và parallel stream với side effects.
10. Đưa ra một quyết định có thể bảo vệ bằng **bối cảnh, tiêu chí, dữ liệu đo và giới hạn đã chấp nhận**.

## 1. Ba công cụ nằm trên những trục thiết kế khác nhau

### 1.1. Hàm bậc cao: hành vi là một đối số

Một **higher-order function** là hàm nhận một hàm khác hoặc trả về một hàm. Ví dụ:

~~~typescript
function select<T>(
  values: ReadonlyArray<T>,
  accepted: (value: T) => boolean
): T[] {
  return values.filter(accepted);
}

const positive = select([3, -2, 7, 0], n => n > 0);
console.log(positive); // [3, 7]
~~~

Hàm select biết **cách lựa chọn** trên một tập phần tử; caller quyết định **thế nào là được chọn**. Đó là *parameterize behavior*: đưa một điểm thay đổi thành tham số.

Java có thể thể hiện tương tự bằng **Predicate<T>**, **Function<T,R>**, **Consumer<T>**, **Supplier<T>**, **UnaryOperator<T>**, **Comparator<T>** và các functional interface primitive như **LongPredicate**.

### 1.2. Strategy object: một chính sách được đóng gói

~~~java
interface EligibilityPolicy {
    boolean accepts(long amountMinor);
    String policyCode();
}

final class MinimumAmountPolicy
        implements EligibilityPolicy {
    private final long minimumMinor;

    MinimumAmountPolicy(long minimumMinor) {
        if (minimumMinor < 0) {
            throw new IllegalArgumentException("Minimum âm");
        }
        this.minimumMinor = minimumMinor;
    }

    @Override
    public boolean accepts(long amountMinor) {
        return amountMinor >= minimumMinor;
    }

    @Override
    public String policyCode() {
        return "MINIMUM_AMOUNT";
    }
}
~~~

Một **Strategy** đại diện cho một thuật toán/chính sách có thể thay thế. Trong ví dụ, object giữ **minimumMinor** đã được kiểm tra và cung cấp tên chính sách. Khi ứng dụng cần nhiều hành vi liên quan, Strategy interface có thể mở rộng hợp đồng với sự cân nhắc về tính tương thích.

**Lưu ý:** một object có phương thức chiến lược không mặc định có shared mutable state. Nếu chỉ chứa dữ liệu final bất biến và hành vi thuần túy, nó có thể sử dụng an toàn hơn dưới đồng thời. Strategy cũng không nhất thiết phải có nhiều phương thức: một interface một phương thức có thể là functional interface và được cài bằng lambda.

### 1.3. Vòng lặp: thể hiện quá trình duyệt dữ liệu

~~~java
static long sumPositive(long[] amounts) {
    long sum = 0L;
    for (long amount : amounts) {
        if (amount > 0) {
            sum = Math.addExact(sum, amount);
        }
    }
    return sum;
}
~~~

Vòng for điều khiển trình tự: **đọc phần tử → kiểm tra → cộng → lặp**. Đây là một cách cài đặt phép **fold** với bộ tích lũy cục bộ. Nó có thể rất rõ và tiết kiệm overhead. Vì không ghi state ngoài và chỉ đọc mảng đầu vào không bị sửa đồng thời, hàm có thể **thuần túy về mặt quan sát** dù biến sum được cập nhật trong thân vòng lặp.

### 1.4. So sánh theo bản chất

| Trục | Hàm bậc cao | Strategy object | Vòng lặp |
| --- | --- | --- | --- |
| Câu hỏi chính | Truyền hành vi nào? | Đại diện/chọn chính sách nào? | Duyệt/tích lũy ra sao? |
| Đơn vị trừu tượng | Callback/hàm | Object với interface và cấu hình | Cấu trúc điều khiển |
| Điểm mở rộng | Thay function value | Thay implementation/instance | Thay nội dung loop hoặc gọi callback |
| Phối hợp được với hai cách kia? | Có | Có | Có |
| Mặc định thuần túy? | Không | Không | Không |
| Mặc định dùng nhiều thread? | Không | Không | Không |
| Bắt buộc tạo list trung gian? | Không | Không | Không |
| Có thể dừng sớm? | Có, tùy hàm nhận callback | Có, tùy thuật toán gọi | Có, break/return |
| Có thể giữ trạng thái? | Có, closure có thể capture mutable state | Có, field có thể mutable | Có, biến tích lũy cục bộ hoặc state ngoài |

**Kết luận đầu tiên:** không nên hỏi “Strategy hay vòng for?” như thể đây là hai loại cùng cấp. Cần tách hai quyết định: **hành vi được chọn như thế nào** và **cách xử lý dữ liệu được tổ chức ra sao**.

## 2. Lập bảng yêu cầu trước khi chọn hình thức cài đặt

Hãy xét một bài toán minh họa: dịch vụ tính tổng các dòng hàng **đang hoạt động** và có thành tiền mỗi dòng **không nhỏ hơn ngưỡng tối thiểu**.

Giả định nghiệp vụ:

1. Một Line chứa **SKU, số lượng, đơn giá theo minor unit, cờ active**.
2. Số lượng là số nguyên dương, đơn giá và ngưỡng là số không âm.
3. Thành tiền dòng = **quantity × unitPriceMinor**, phát hiện overflow.
4. Chỉ cộng thành tiền nếu **active** và thành tiền **>= minimumMinor**.
5. Kết quả là **long tổng**, từ tập rỗng trả 0.
6. Nếu tổng tràn long, báo lỗi thay vì âm thầm wraparound.
7. Không ghi log, sửa dữ liệu nguồn hay thực hiện I/O trong phép tính.

Giả định **tập Line là snapshot ổn định** trong lúc tính. Nếu nguồn bị một thread khác sửa đồng thời, không thể tùy tiện kết luận ba cách đều xác định.

### 2.1. Vì sao phải chốt ngữ nghĩa?

Nếu một phiên bản tính dòng đầu tiên đủ ngưỡng còn phiên bản khác cộng **tất cả** dòng đủ ngưỡng, phép so sánh không có giá trị. Tương tự, nếu Strategy tự tải giá từ database trong khi vòng lặp chỉ xử lý dữ liệu trong RAM, ta đang so **I/O với phép tính thuần túy**, không phải so mô hình lập trình.

### 2.2. Dữ liệu mẫu và kết quả chuẩn

| SKU | Quantity | Unit price | Active | Thành tiền | Được cộng với ngưỡng 500? |
| --- | ---: | ---: | --- | ---: | --- |
| BOOK | 3 | 100 | Có | 300 | Không |
| BAG | 1 | 700 | Có | 700 | Có |
| PEN | 5 | 200 | Không | 1.000 | Không |
| CUP | 4 | 250 | Có | 1.000 | Có |

Kết quả mong đợi là **1.700 minor units**. Cả ba cách phải trả đúng giá trị đó với **cùng dữ liệu và điều kiện**.

### 2.3. Các chiều đánh giá ngoài kết quả

Từ đầu, cần ghi thêm:

- Quy tắc chọn lọc có **một tham số** hay là cả bộ chính sách?
- Caller có cần biết **policy code, phiên bản, nguồn cấu hình** không?
- Nhu cầu thay chính sách có xảy ra **thường xuyên, tại runtime hay chỉ lúc build**?
- Trình tự xử lý có phải dừng sớm, fail-fast hay cần tích lũy nhiều lỗi?
- Dữ liệu lớn đến mức nào, có cần ghi kết quả ra nơi khác không?
- Có concurrency, caching hoặc request scope không?
- Điều quan trọng hơn là **đọc hiểu**, **thay thế chính sách**, **hiệu năng** hay **khả năng tái hiện**?

Không thể ra quyết định tốt nếu chưa xác định điều gì **thật sự thay đổi** trong hệ thống.

## 3. Khi chọn hàm bậc cao

### 3.1. HOF tốt cho điểm biến thiên nhỏ

Ví dụ một hàm lọc tổng quát:

~~~java
import java.util.List;
import java.util.function.Predicate;
import java.util.stream.Collectors;

static <T> List<T> choose(
        List<T> values, Predicate<? super T> accepted) {
    return values.stream()
        .filter(accepted)
        .collect(Collectors.toList());
}
~~~

Caller có thể truyền **line -> line.active()**, hoặc điều kiện theo ngưỡng, hoặc một predicate khác. Nếu **thuật toán duyệt giống nhau** và chỉ thay một điều kiện, một callback thường dễ hiểu hơn việc tạo năm class chiến lược mỗi class có vài dòng code.

### 3.2. HOF làm việc tốt với hợp thành

~~~java
Predicate<String> hasText =
    text -> text != null && !text.trim().isEmpty();
Predicate<String> isImportant =
    text -> text.startsWith("VIP-");

Predicate<String> eligible =
    hasText.and(isImportant);
~~~

Ở đây hasText được đánh giá trước; với Java Predicate.and, nếu hasText false, isImportant không được gọi. Thứ tự đó bảo vệ việc truy cập String khi null. **Không hoán đổi các predicate tùy ý** khi có phụ thuộc về tính hợp lệ hoặc side effects.

### 3.3. HOF rất phù hợp cho map/filter/fold và adapter nhỏ

Những ví dụ thường gặp:

- Chuyển đổi danh sách DTO bằng Function<T,R>.
- Lọc dữ liệu bằng Predicate<T>.
- So sánh để sort bằng Comparator<T>.
- Tính tổng trên số nguyên thủy bằng ToLongFunction<T>/LongPredicate.
- Cung cấp bước chuẩn hóa dưới dạng UnaryOperator<T>.
- Đăng ký callback thực thi khi một sự kiện xảy ra, **nhưng cần nhận thức rõ callback có thể có side effect**.

HOF không đòi sử dụng Stream. Một hàm nhận callback có thể viết vòng lặp rất tường minh và gọi callback ở đúng bước cần thiết.

### 3.4. Đặc tính tốt và rủi ro

| Ưu điểm | Rủi ro hoặc giới hạn |
| --- | --- |
| Ít ceremony khi hành vi chỉ một phép toán | Lambda phức tạp trở thành một khối logic khó đặt tên |
| Dễ truyền và hợp thành các hàm | Callback có thể capture state mutable không nhìn thấy |
| Unit test bằng function value đơn giản | Không có sẵn danh tính/metadata phục vụ audit |
| Tách thuật toán chung khỏi một quy tắc cụ thể | API nhiều callback có thể khó hiểu và dễ đảo vị trí |
| Có thể tận dụng primitive functional interface | Boxing/callback overhead phụ thuộc dữ liệu và JVM |
| Hỗ trợ đóng gói phép biến đổi thuần túy | Một hàm nhận callback không tự bảo đảm callback pure |

### 3.5. Đặt tên hành vi hơn là xây chuỗi lambda khó đọc

~~~java
// Rõ khi có tên giải thích ý định:
LongPredicate qualifiesForPromotion =
    amount -> amount >= minimumMinor;

long total = amounts.stream()
    .mapToLong(Long::longValue)
    .filter(qualifiesForPromotion)
    .sum();
~~~

Đoạn code giả định **amounts: List<Long>** và **minimumMinor** đã được khai báo. Nếu dùng dữ liệu có thể tràn long khi cộng, phép sum mặc định không phát hiện overflow; ví dụ bài toán phía sau dùng **Math.addExact** nhất quán để đáp ứng yêu cầu nghiệp vụ.

Một lambda dài hàng chục dòng, sửa nhiều biến ở ngoài, catch nhiều loại exception và gọi HTTP **không tự trở nên tốt** chỉ nhờ cú pháp hàm. Khi hành vi có nhiều trách nhiệm, hãy trích xuất hàm có tên, kiểu dữ liệu quyết định, hoặc một Strategy object rõ hợp đồng.

## 4. Khi chọn đối tượng chiến lược

**Strategy pattern** tổ chức một họ thuật toán/chính sách có thể thay thế thông qua một hợp đồng chung. Trong OO, một Strategy object thường có **interface, implementation và các dữ liệu cấu hình** cần cho hành vi đó.

### 4.1. Khi một hành vi có tên miền và quy tắc nội tại

~~~java
interface ShippingPolicy {
    String policyId();
    boolean supports(String destination);
    long quoteMinor(long weightGrams);
}
~~~

Ví dụ này là một **hợp đồng giả định**, không phải mã triển khai hoàn chỉnh. Một ShippingPolicy có nhiều trách nhiệm liên quan: nhận diện policy, cho biết miền địa chỉ hỗ trợ và tính giá theo trọng lượng. Đó không chỉ là một predicate nặc danh.

Khi cần lưu **policyId** cho báo cáo, audit hoặc cấu hình phiên bản, Strategy object có thể mô tả các khái niệm đó rõ hơn một lambda đơn lẻ.

### 4.2. Chiến lược có thể bất biến

~~~java
interface DiscountRule {
    String id();
    long discountMinor(long subtotalMinor);
}

final class PercentageDiscount implements DiscountRule {
    private final String id;
    private final int percent;

    PercentageDiscount(String id, int percent) {
        if (id == null || id.trim().isEmpty() ||
            percent < 0 || percent > 100) {
            throw new IllegalArgumentException(
                "Invalid discount rule"
            );
        }
        this.id = id;
        this.percent = percent;
    }

    public String id() {
        return id;
    }

    public long discountMinor(long subtotalMinor) {
        if (subtotalMinor < 0) {
            throw new IllegalArgumentException("Subtotal âm");
        }
        long product = Math.multiplyExact(subtotalMinor, percent);
        return product / 100L; // Làm tròn xuống với tiền không âm.
    }
}
~~~

Đối tượng PercentageDiscount có hai field private final. Với cùng amount và policy, phép tính có thể **xác định và không gây side effect**. OO Strategy và tư duy hàm **không mâu thuẫn**.

Với tiền tệ thật, cần quy định rõ cách làm tròn, đơn vị tiền, overflow và xử lý số âm. Không được mặc định mọi chính sách giảm giá đều chỉ là phép nhân phần trăm.

### 4.3. Những tình huống Strategy object thường hợp lý

- Có **nhiều thao tác liên quan phải cùng một policy**: validate, compute, explain hoặc metadata.
- Cần **cấu hình bất biến và kiểm tra invariant một lần** ở constructor.
- Chính sách có **tên, ID, phiên bản** để cấu hình, lưu trữ, thống kê và audit.
- Có nhiều implementation với thuật toán riêng, có thể được chọn ở **composition root/DI container**.
- Có nhu cầu **thay implementation trong test** bằng fake, nhưng cần hiểu rằng fake không tự làm production code pure.
- Có quy định rõ về **thread safety, lifecycle, resource ownership**.
- Ngôn ngữ hoặc hệ sinh thái hiện tại phù hợp với **interface-based API** mà đội phát triển đã thống nhất.

### 4.4. Khi Strategy trở thành overengineering

Nếu toàn bộ yêu cầu chỉ là truyền một hàm tính thuế đơn giản vào một thao tác duy nhất, thiết kế này có thể quá nặng:

~~~text
TaxStrategy
  -> AbstractTaxStrategy
     -> BaseTaxStrategy
        -> NormalTaxStrategy
           -> TaxStrategyFactory
              -> TaxStrategyRegistry
~~~

Vài lớp trừu tượng có thể làm việc đọc một phép nhân khó hơn. **Không nên đánh giá chất lượng theo số interface hoặc design pattern được sử dụng.** Hãy đòi một lý do cụ thể: nhiều policy thực tế, metadata, lifecycle hay biến thể nghiệp vụ đủ lớn để bù chi phí của cấu trúc.

### 4.5. Cẩn trọng với chiến lược có mutable state

~~~java
final class CountingPolicy {
    private int calls = 0;

    boolean accepts(long amount) {
        calls++;
        return amount > 0;
    }

    int calls() { return calls; }
}
~~~

Hàm accepts không còn là pure function theo trạng thái object; dưới nhiều thread, calls++ còn tạo **data race** nếu instance được chia sẻ. Nếu cần metrics, thường tốt hơn đưa logging/metrics về **effectful shell**. Nếu thật sự cần state nội tại, phải công bố ownership, lifecycle và đồng bộ.

### 4.6. Strategy object và policy snapshot

Một Strategy có thể giữ **policyVersion, minimumMinor, currency** như dữ liệu bất biến. Nhưng nếu mỗi lời gọi accepts lại đọc **remote feature flag** hoặc database thì hành vi thay đổi theo môi trường:

~~~java
// Dạng có hiệu ứng, chỉ là phác thảo:
// boolean accepts(Order order) {
//     return externalPolicyService.isEligible(order);
// }
~~~

Constructor injection làm phụ thuộc rõ hơn, nhưng **không bảo đảm pure**. Khi muốn quyết định có thể tái hiện, shell có thể đọc chính sách một lần, tạo **immutable PolicySnapshot**, rồi truyền nó vào pure core hoặc dùng Strategy chỉ chứa snapshot.

## 5. Khi chọn vòng lặp

### 5.1. Vòng lặp không đồng nghĩa với thiết kế tồi

Một phép cộng có điều kiện đơn giản có thể được diễn đạt rõ nhất bằng vòng for:

~~~java
static long sumEligible(long[] amounts, long threshold) {
    if (threshold < 0) {
        throw new IllegalArgumentException("Threshold âm");
    }
    long total = 0L;
    for (long amount : amounts) {
        if (amount >= threshold && amount >= 0) {
            total = Math.addExact(total, amount);
        }
    }
    return total;
}
~~~

Biến total là **mutable local state** nhưng không rò ra bên ngoài. Nếu amounts không bị thay đổi trong lúc đọc, hàm không gọi I/O, cùng đầu vào cho kết quả hoặc lỗi tương đương. Tính thuần túy được đánh giá ở **hành vi quan sát được**, không bằng cách đếm từ khóa for.

### 5.2. Những trường hợp vòng lặp đem lại độ rõ ràng

- **Trình tự các bước có ý nghĩa** và cần xem từng bước đang làm gì.
- Có **return/break** khi tìm phần tử đầu tiên đáp ứng điều kiện.
- Cần nhiều **accumulator** với bất biến hoặc điều kiện lỗi rõ.
- Có **state machine nhỏ** cần cập nhật biến cục bộ sau mỗi phần tử.
- Cần kiểm tra lỗi theo vị trí và trả **Result đầu tiên thất bại**.
- Có dữ liệu primitive/mảng và profiling cho thấy **hot loop** cần tối ưu.
- Team dễ đọc một vòng lặp ngắn hơn một chuỗi thao tác Stream/lambda nhiều tầng.

### 5.3. Early return và short-circuit

~~~java
static int firstNegativeIndex(int[] values) {
    for (int i = 0; i < values.length; i++) {
        if (values[i] < 0) {
            return i;
        }
    }
    return -1;
}
~~~

Vòng lặp có thể dừng sau vài phần tử. Với Stream, cũng có những terminal operations như **findFirst, anyMatch, allMatch**, nên **short-circuit không phải đặc quyền của for**. Tuy nhiên, nếu cần đồng thời chỉ số và một chuỗi quyết định tuần tự, vòng lặp có thể dễ diễn đạt hơn.

### 5.4. Nhiều accumulator trong một lần duyệt

~~~java
static final class Stats {
    final int count;
    final long sum;

    Stats(int count, long sum) {
        this.count = count;
        this.sum = sum;
    }
}

static Stats positiveStats(int[] values) {
    int count = 0;
    long sum = 0L;
    for (int n : values) {
        if (n > 0) {
            count = Math.addExact(count, 1);
            sum = Math.addExact(sum, (long) n);
        }
    }
    return new Stats(count, sum);
}
~~~

Đoạn này có một lần duyệt và trả object kết quả mới. Có thể cài bằng một **custom collector** hoặc fold phù hợp, nhưng nếu collector phức tạp hơn nhiều so với 10 dòng for và không cần parallel, **vòng lặp là lựa chọn thiết kế có cơ sở**.

### 5.5. Khi vòng lặp trở thành vấn đề

~~~java
// Nguy cơ chia sẻ trạng thái giữa các request:
// static long sharedTotal;
// for (Line line : lines) {
//     sharedTotal += line.amountMinor();
// }
~~~

Một vòng for sửa **static/global state** có side effects, race và khó kiểm thử. Tương tự, gọi network trong mỗi vòng có thể tạo lỗi N+1 requests. Vấn đề không phải cú pháp vòng lặp mà là **ranh giới tác dụng phụ và cấu trúc thuật toán**.

### 5.6. Vòng lặp sai cách truy cập có thể làm đổi độ phức tạp

~~~java
// Với LinkedList, get(i) thường O(n):
// for (int i = 0; i < linkedList.size(); i++) {
//     process(linkedList.get(i));
// }
~~~

Nếu nguồn là LinkedList, gọi get(i) trong mỗi vòng có thể thành **O(n²)**, trong khi for-each/Iterator hoặc stream() thường duyệt tuyến tính. Đừng từ một benchmark sai kiểu truy cập mà kết luận Stream luôn nhanh hơn for.

## 6. Ba cách có thể phối hợp thay vì cạnh tranh

### 6.1. Hàm bậc cao chứa vòng lặp

~~~java
import java.util.List;
import java.util.function.Predicate;

static <T> long countMatching(
        List<T> values, Predicate<? super T> accepted) {
    long count = 0L;
    for (T value : values) {
        if (accepted.test(value)) {
            count = Math.addExact(count, 1L);
        }
    }
    return count;
}
~~~

**HOF** là do countMatching nhận Predicate. **Vòng lặp** là cách nó thực thi duyệt. Hai mô hình có thể cùng tồn tại trong một hàm.

### 6.2. Strategy interface một phương thức có thể là lambda

~~~java
@FunctionalInterface
interface RateRule {
    long apply(long amountMinor);
}

RateRule tenPercent =
    amount -> Math.multiplyExact(amount, 10L) / 100L;
~~~

Đây đồng thời là **Strategy theo ý nghĩa truyền thuật toán** và **functional interface được thể hiện bằng lambda**. Khi cần id/version/multiple related methods, một object với các field và phương thức tường minh có thể hữu ích hơn.

### 6.3. Vòng lặp gọi Strategy

~~~java
static long sumDiscounts(
        List<Long> amounts, RateRule rule) {
    long total = 0L;
    for (long amount : amounts) {
        total = Math.addExact(
            total, rule.apply(amount)
        );
    }
    return total;
}
~~~

Đoạn này giả định amounts không chứa null và có giá trị hợp lệ với rule đã chọn. Vòng lặp giữ việc duyệt, Strategy/HOF cung cấp phép tính cho từng phần tử.

### 6.4. Một thiết kế không cần chọn “một trong ba”

~~~mermaid
flowchart LR
    A["Caller chọn quy tắc"] --> B["Predicate / Strategy"]
    B --> C["Thuật toán duyệt"]
    C --> D["for / Stream / Iterator"]
    D --> E["Result"]
~~~

Quyết định tối ưu thường là: **giữ phép biến đổi nghiệp vụ trong pure function, biểu diễn điểm biến thiên vừa đủ và chọn cách duyệt đơn giản nhất đáp ứng yêu cầu**. Nếu có nhiều bước, có thể kết hợp các mô hình mà không làm mờ ranh giới.

## 7. Chương trình Java 8 hoàn chỉnh: ba cách, cùng một hợp đồng

Để có cơ sở so sánh, hãy xây dựng ba cách tính **tổng thành tiền của những dòng active có thành tiền đạt ngưỡng**. Cả ba đều nhận dữ liệu giống nhau, dùng số nguyên long và bảo vệ overflow. Phần code này là **ví dụ chạy độc lập**, không cần thư viện ngoài JDK 8.

Đặt mã nguồn trong file **ThreeDesignsDemo.java** của một project thực hành riêng nếu muốn chạy. Trong bài học này, worker chỉ ghi Markdown; không tạo thêm file mã nguồn hoặc thực thi chương trình.

### 7.1. Mô hình dữ liệu bất biến và hợp đồng chính sách

~~~java
import java.util.Arrays;
import java.util.Collections;
import java.util.List;
import java.util.Objects;
import java.util.function.LongPredicate;

public final class ThreeDesignsDemo {
    private ThreeDesignsDemo() {}

    static final class Line {
        private final String sku;
        private final int quantity;
        private final long unitPriceMinor;
        private final boolean active;

        Line(String sku, int quantity,
             long unitPriceMinor, boolean active) {
            if (sku == null || sku.trim().isEmpty()) {
                throw new IllegalArgumentException("SKU rỗng");
            }
            if (quantity <= 0 || unitPriceMinor < 0L) {
                throw new IllegalArgumentException(
                    "Quantity/price không hợp lệ"
                );
            }
            this.sku = sku;
            this.quantity = quantity;
            this.unitPriceMinor = unitPriceMinor;
            this.active = active;
        }

        boolean isActive() {
            return active;
        }

        long amountMinor() {
            return Math.multiplyExact(
                (long) quantity, unitPriceMinor
            );
        }
    }

    interface AmountPolicy {
        boolean accepts(long amountMinor);
        String id();
    }

    static final class MinimumAmountPolicy
            implements AmountPolicy {
        private final long minimumMinor;

        MinimumAmountPolicy(long minimumMinor) {
            requireMinimum(minimumMinor);
            this.minimumMinor = minimumMinor;
        }

        @Override
        public boolean accepts(long amountMinor) {
            return amountMinor >= minimumMinor;
        }

        @Override
        public String id() {
            return "MINIMUM_AMOUNT";
        }
    }

    static void requireMinimum(long minimumMinor) {
        if (minimumMinor < 0L) {
            throw new IllegalArgumentException(
                "Minimum không được âm"
            );
        }
    }

    // Cách 1: quy tắc cụ thể và cách duyệt đặt trong loop.
    static long byLoop(
            List<Line> lines, long minimumMinor) {
        Objects.requireNonNull(lines, "lines");
        requireMinimum(minimumMinor);
        long total = 0L;
        for (Line line : lines) {
            if (line.isActive()) {
                long amount = line.amountMinor();
                if (amount >= minimumMinor) {
                    total = Math.addExact(total, amount);
                }
            }
        }
        return total;
    }

    // Cách 2: hành vi lựa chọn được truyền bằng LongPredicate.
    static long byHigherOrder(
            List<Line> lines, LongPredicate accepts) {
        Objects.requireNonNull(lines, "lines");
        Objects.requireNonNull(accepts, "accepts");
        return lines.stream()
            .filter(Line::isActive)
            .mapToLong(Line::amountMinor)
            .filter(accepts)
            .reduce(0L, Math::addExact);
    }

    // Cách 3: hành vi lựa chọn được đóng gói trong Strategy.
    static long byStrategy(
            List<Line> lines, AmountPolicy policy) {
        Objects.requireNonNull(lines, "lines");
        Objects.requireNonNull(policy, "policy");
        long total = 0L;
        for (Line line : lines) {
            if (line.isActive()) {
                long amount = line.amountMinor();
                if (policy.accepts(amount)) {
                    total = Math.addExact(total, amount);
                }
            }
        }
        return total;
    }

    static void checkEqual(
            List<Line> lines, long minimumMinor,
            long expected) {
        requireMinimum(minimumMinor);
        LongPredicate accepted =
            amount -> amount >= minimumMinor;
        AmountPolicy strategy =
            new MinimumAmountPolicy(minimumMinor);

        long a = byLoop(lines, minimumMinor);
        long b = byHigherOrder(lines, accepted);
        long c = byStrategy(lines, strategy);

        if (a != expected ||
            b != expected ||
            c != expected) {
            throw new AssertionError(
                "Kết quả không tương đương: " +
                    a + ", " + b + ", " + c
            );
        }
    }

    public static void main(String[] args) {
        List<Line> lines =
            Collections.unmodifiableList(Arrays.asList(
                new Line("BOOK", 3, 100L, true),
                new Line("BAG", 1, 700L, true),
                new Line("PEN", 5, 200L, false),
                new Line("CUP", 4, 250L, true)
            ));

        checkEqual(lines, 500L, 1700L);
        checkEqual(lines, 0L, 2000L);
        checkEqual(lines, 1001L, 0L);
        checkEqual(Collections.<Line>emptyList(), 500L, 0L);

        // Cùng dữ liệu và cùng ngưỡng cho một kết quả.
        AmountPolicy policy = new MinimumAmountPolicy(500L);
        if (!"MINIMUM_AMOUNT".equals(policy.id())) {
            throw new AssertionError("Sai policy ID");
        }

        System.out.println("PASS: 3 implementations agree");
        System.out.println(byLoop(lines, 500L)); // 1700
    }
}
~~~

### 7.2. Điều gì là tương đương?

Với dữ liệu **đã được xây dựng hợp lệ**, policy ngưỡng không âm và callback đúng quy tắc, cả ba phiên bản:

- Chỉ xem các dòng **active**.
- Tính thành tiền của từng dòng active bằng Math.multiplyExact.
- Chỉ cộng các amount đạt ngưỡng **>= minimumMinor**.
- Trả 0 với danh sách rỗng hoặc không có dòng đạt ngưỡng.
- Dùng Math.addExact để phát hiện overflow tổng.
- Không sửa Line hoặc List.

**Điều không tương đương** là API và chi phí trừu tượng: byLoop nhận một ngưỡng, byHigherOrder nhận một LongPredicate, byStrategy nhận AmountPolicy có id. Hai API sau **mở rộng được hành vi**, trong khi byLoop diễn đạt trực tiếp một quy tắc cụ thể.

### 7.3. Vì sao dùng LongPredicate?

LongPredicate làm việc với **long nguyên thủy**; dùng Predicate<Long> có thể tạo đường xử lý boxing/unboxing và khó đánh giá overhead hơn. Nếu dữ liệu thật là object và callback phải nhận cả Order/Line, Predicate<Line> có thể phù hợp hơn.

### 7.4. Vì sao HOF dùng Stream còn Strategy dùng for?

Mục đích code là minh họa **cách diễn đạt có cùng kết quả nghiệp vụ**, không phải một **benchmark công bằng về riêng overhead callback hay riêng overhead Stream**. byHigherOrder gồm cả chi phí Stream traversal, còn byStrategy dùng for và interface call.

Muốn chỉ so **cách truyền hành vi**, hãy giữ cùng một vòng lặp ở hai phiên bản và thay đúng vị trí kiểm tra:

~~~java
// HOF:   if (accepted.test(amount)) { ... }
// Object: if (policy.accepts(amount)) { ... }
~~~

Muốn chỉ so **Stream với for**, hãy giữ cùng quy tắc và cấu trúc dữ liệu, loại bỏ khác biệt về số lần tính amount, boxing, sort hay collect. Không được lấy một phép đo hỗn hợp rồi quy toàn bộ chênh lệch cho Strategy hoặc HOF.

### 7.5. Bảo đảm tính thuần túy còn phụ thuộc callback

Trong byHigherOrder, một LongPredicate có thể đọc clock hoặc sửa một counter. Tương tự, AmountPolicy có thể là implementation stateful hoặc gọi mạng. **Truyền interface/hàm không chứng minh toàn bộ lời gọi là pure**.

Các ví dụ đang dùng callback/strategy chỉ so sánh **long và ngưỡng bất biến** nên phép tính toàn chuỗi có thể thuần túy về mặt quan sát với đầu vào không bị sửa đồng thời. Vì vậy, việc lựa chọn giữa ba cách là **lựa chọn biểu diễn hành vi và duyệt**, không phải tiêu chí đơn giản để gắn nhãn pure/impure.

## 8. TypeScript: so cùng vấn đề bằng ba kiểu diễn đạt

TypeScript có function value như một thành phần ngôn ngữ; Strategy vẫn có thể là object dùng interface. Readonly giúp người viết thể hiện ý định không sửa dữ liệu, nhưng chỉ được kiểm tra chủ yếu ở compile time.

### 8.1. Mô hình dữ liệu với number an toàn

~~~typescript
type Line = Readonly<{
  sku: string;
  quantity: number;
  unitPriceMinor: number;
  active: boolean;
}>;

function amountMinor(line: Line): number {
  const result = line.quantity * line.unitPriceMinor;
  if (!Number.isSafeInteger(result) || result < 0) {
    throw new Error("Amount nằm ngoài miền số an toàn");
  }
  return result;
}

function addExact(a: number, b: number): number {
  const result = a + b;
  if (!Number.isSafeInteger(result)) {
    throw new Error("Overflow theo miền safe integer");
  }
  return result;
}

function requireInput(
  lines: ReadonlyArray<Line>,
  minimumMinor: number
): void {
  if (!Number.isSafeInteger(minimumMinor) ||
      minimumMinor < 0) {
    throw new Error("Minimum không hợp lệ");
  }
  for (const line of lines) {
    if (!line.sku.trim() ||
        !Number.isSafeInteger(line.quantity) ||
        line.quantity <= 0 ||
        !Number.isSafeInteger(line.unitPriceMinor) ||
        line.unitPriceMinor < 0) {
      throw new Error("Line không hợp lệ");
    }
  }
}
~~~

Đây là phép tính trong miền **safe integer** của JavaScript. Nó không thay thế một thư viện Money có định nghĩa currency, rounding và số học chính xác cho các nghiệp vụ tài chính lớn hơn miền number.

### 8.2. Cách viết vòng lặp

~~~typescript
function totalByLoop(
  lines: ReadonlyArray<Line>,
  minimumMinor: number
): number {
  requireInput(lines, minimumMinor);
  let total = 0;
  for (const line of lines) {
    if (line.active) {
      const amount = amountMinor(line);
      if (amount >= minimumMinor) {
        total = addExact(total, amount);
      }
    }
  }
  return total;
}
~~~

### 8.3. Cách viết hàm bậc cao

~~~typescript
type AmountPredicate = (amountMinor: number) => boolean;

function totalByHigherOrder(
  lines: ReadonlyArray<Line>,
  accepted: AmountPredicate
): number {
  // Hàm nhận callback và dùng reduce để tích lũy.
  return lines
    .filter(line => line.active)
    .map(amountMinor)
    .filter(accepted)
    .reduce(addExact, 0);
}

const threshold = 500;
const predicate: AmountPredicate =
  amount => amount >= threshold;
~~~

Trong JavaScript, **Array.filter/map tạo mảng trung gian**. Khác với Java Stream lazy pipeline có thể fuse các bước stateless, chuỗi Array.filter/map trong ví dụ thực sự có thể cần nhiều lần duyệt và cấp phát mảng. Không được chuyển kết luận hiệu năng giữa **Java Stream** và **JavaScript Array methods** mà không xét ngữ nghĩa runtime.

### 8.4. Cách viết đối tượng chiến lược

~~~typescript
interface AmountStrategy {
  readonly id: string;
  accepts(amountMinor: number): boolean;
}

class MinimumAmountStrategy implements AmountStrategy {
  readonly id = "MINIMUM_AMOUNT";

  constructor(readonly minimumMinor: number) {
    if (!Number.isSafeInteger(minimumMinor) ||
        minimumMinor < 0) {
      throw new Error("Minimum không hợp lệ");
    }
  }

  accepts(amountMinor: number): boolean {
    return amountMinor >= this.minimumMinor;
  }
}

function totalByStrategy(
  lines: ReadonlyArray<Line>,
  strategy: AmountStrategy
): number {
  let total = 0;
  for (const line of lines) {
    if (line.active) {
      const amount = amountMinor(line);
      if (strategy.accepts(amount)) {
        total = addExact(total, amount);
      }
    }
  }
  return total;
}
~~~

### 8.5. Một phép kiểm tra kết quả

~~~typescript
const lines: ReadonlyArray<Line> = [
  { sku: "BOOK", quantity: 3, unitPriceMinor: 100, active: true },
  { sku: "BAG", quantity: 1, unitPriceMinor: 700, active: true },
  { sku: "PEN", quantity: 5, unitPriceMinor: 200, active: false },
  { sku: "CUP", quantity: 4, unitPriceMinor: 250, active: true }
];

requireInput(lines, 500);
const a = totalByLoop(lines, 500);
const b = totalByHigherOrder(lines, predicate);
const c = totalByStrategy(
  lines, new MinimumAmountStrategy(500)
);
if (a !== 1700 || b !== a || c !== a) {
  throw new Error("Kết quả ba cách không giống nhau");
}
console.log("PASS:", a, b, c);
~~~

### 8.6. Chú ý ranh giới dùng thực tế

Hàm **totalByHigherOrder** và **totalByStrategy** giả định dữ liệu Line đã được validation bởi boundary; code ví dụ gọi requireInput trước khi đối chiếu. Nếu ứng dụng nhận JSON từ ngoài, phải validate ở API/decoder trước khi đưa vào core. Readonly của TypeScript **không xác thực** dữ liệu runtime, và callback hoặc strategy vẫn có thể gây side effects nếu được cài đặt theo cách đó.

## 9. Ma trận quyết định theo tình huống thực tế

Thay vì chọn theo sở thích cú pháp, hãy xem **vấn đề chính** của đoạn code. Các gợi ý dưới đây không phải luật tuyệt đối; khi nhiều tiêu chí xung đột, chọn cách đơn giản nhất vẫn thỏa các ràng buộc quan trọng.

| Tình huống | Lựa chọn thường phù hợp | Lý do chính | Điều cần thận trọng |
| --- | --- | --- | --- |
| Lọc một danh sách bằng điều kiện tùy chọn | HOF nhận Predicate | Một điểm biến thiên nhỏ, dễ hợp thành | Callback không được phá state ngoài |
| Thay phép chuẩn hóa chuỗi ở một pipeline | HOF nhận Function | Hành vi đơn lẻ, gọn | Null/locale/exception |
| Tính phí vận chuyển với nhiều thuật toán và metadata | Strategy object | Policy có tên, cấu hình và nhiều thao tác | Tránh tạo class hierarchy quá sâu |
| Chọn một policy bằng config/DI ở khởi động | Strategy object hoặc HOF registry | Quy tắc thay đổi ở composition root | Không đọc config trong core mỗi lần |
| Cộng một mảng primitive nhỏ | Vòng lặp hoặc primitive Stream | Thuật toán đơn giản | Không dựa vào microbenchmark thiếu chuẩn |
| Dừng khi tìm phần tử đầu tiên lỗi | For/Iterator hoặc findFirst | Short-circuit và báo vị trí rõ | Cần giữ encounter order nếu có |
| Kiểm tra nhiều invariant theo từng bước tuần tự | Vòng lặp + Result | Fail-fast và trạng thái cục bộ dễ thấy | Đừng sửa dữ liệu đầu vào |
| Chuyển đổi các object bằng một quy tắc nhỏ | map/Function hoặc loop | Cả hai đều rõ, tùy hệ sinh thái | Allocation của object đầu ra |
| Thay công thức tính giá cho nhiều thị trường | Strategy có immutable policy data | Dễ ghi policy ID/version và test variant | Tính mới của config, cache keys |
| Mỗi request tạo policy từ tham số | HOF closure hoặc Strategy instance | Phụ thuộc phải tường minh | Instance/closure không chứa state chia sẻ |
| Cần nhiều phép toán nhất quán của cùng một provider | Strategy object | Giao thức thao tác cùng loại | Resource lifecycle, thread safety |
| Tính cùng lúc count/sum/max trong một pass | Loop hoặc collector có accumulator | Điều khiển rõ vùng tích lũy | Invariant và overflow |
| Mapping nhiều bước stateless trong Java | Stream pipeline + HOF | Lazy/fusion, diễn đạt ý định | Stateful ops và short-circuit |
| Duyệt tập hàng triệu phần tử cực nhẹ | Loop/primitive Stream, đo cả hai | Locality và overhead có thể quan trọng | JIT, GC, hardware |
| Đọc dữ liệu từ database/network | Shell/adapter trước; chọn core sau | I/O chi phối và cần retry/timeout | Tránh nhầm style với performance |
| Một trường hợp duy nhất, không có biến thể | Hàm cụ thể hoặc loop | YAGNI, không tạo interface thừa | Để refactor được khi nhu cầu thật xuất hiện |

### 9.1. Dùng ba câu hỏi để phân loại

1. **Có một hành vi thay đổi không?** Nếu không, viết hàm cụ thể hoặc loop. Nếu có, cân nhắc HOF/Strategy.
2. **Hành vi ấy có danh tính, nhiều phép toán, lifecycle hay cấu hình không?** Nếu có, Strategy object có thể diễn đạt miền tốt hơn. Nếu chỉ một biến thể nhỏ, HOF thường đủ.
3. **Cách duyệt dữ liệu có phức tạp/nhạy hiệu năng không?** Nếu có, tổ chức traversal độc lập bằng loop/iterator/Stream phù hợp. Đừng nhầm lựa chọn traversal với lựa chọn biểu diễn chính sách.

### 9.2. Hai thứ “thay đổi” không đồng nghĩa

**Chính sách thay đổi** nghĩa là từ điều kiện amount >= 500 có thể chuyển sang điều kiện theo phân nhóm khách hàng. Đây là vấn đề về **behavior abstraction**.

**Nguồn dữ liệu thay đổi** nghĩa là từ List chuyển sang cursor/stream của database. Đây là vấn đề **data access và traversal**; không nhất thiết phải tạo một Strategy mới cho chính sách.

Thiết kế tốt làm rõ điểm nào đang thay đổi để chỉ trừu tượng hóa **đúng trục đó**, thay vì xây một framework tổng quát chứa mọi khả năng dự đoán.

## 10. Độ mở rộng, khả năng đọc và chi phí trừu tượng

### 10.1. Chi phí đọc hiểu cũng là một loại chi phí

Giả sử team chỉ có hai chính sách tính ngưỡng và mỗi chính sách là một biểu thức boolean. Một callback có tên có thể đủ:

~~~java
LongPredicate eligibleForStandard =
    amount -> amount >= 500L;
LongPredicate eligibleForPremium =
    amount -> amount >= 1000L;
~~~

Nếu phải mở bảy class, đi qua Factory/Registry rồi quay lại xem một phương thức một dòng, độ phức tạp có thể không đáng.

Ngược lại, nếu policy có **điều kiện áp dụng, công thức, giải thích và policyVersion**, một object giúp lưu toàn bộ khái niệm cạnh nhau, giảm nguy cơ truyền nhầm bốn callback độc lập.

### 10.2. API có nhiều callback có thể trở nên khó dùng

~~~java
// Ví dụ anti-pattern mô tả API quá nhiều trách nhiệm:
// process(
//   orders,
//   eligibilityPredicate,
//   pricingFunction,
//   taxFunction,
//   discountFunction,
//   formattingFunction,
//   auditConsumer,
//   failureConsumer
// );
~~~

Nếu những callback luôn phải tương thích với cùng một policy, có thể đóng gói thành **typed policy object** hoặc **Context bất biến chỉ chứa dữ liệu quyết định**. Nhưng đừng dùng một ApplicationContext chung chứa cả database, logger, HTTP client, clock, secrets; đó là một service locator ẩn.

### 10.3. Strategy interface cũng có chi phí thay đổi hợp đồng

Nếu thêm một abstract method mới vào một interface có 25 implementations, mọi implementation có thể cần cập nhật. Đó là một loại chi phí bảo trì.

Một cách giảm rủi ro là **interface segregation**: chia hợp đồng theo nhu cầu sử dụng thay vì tạo Strategy khổng lồ. Có thể dùng interface nhiều method khi chúng thực sự là **một giao thức thống nhất**, nhưng cần chủ đích về backward compatibility.

### 10.4. Nhu cầu có tên miền không tự buộc dùng class

Trong TypeScript, một **data object + các pure functions** có thể biểu diễn policy:

~~~typescript
type TaxPolicy = Readonly<{
  id: string;
  basisPoints: number;
}>;

function taxMinor(
  subtotalMinor: number,
  policy: TaxPolicy
): number {
  return Math.floor(
    subtotalMinor * policy.basisPoints / 10000
  );
}
~~~

Đoạn này là minh họa ngữ nghĩa, chưa kiểm tra miền số/overflow. Nó cho thấy cần **policy ID và cấu hình** không bắt buộc phải dùng class OO. Có thể tách **policy-as-data** khỏi **calculation-as-function** để tăng khả năng serialize, cache và audit. Chọn Strategy object khi đóng gói hành vi và các phép toán có lợi hơn mô hình data + functions.

### 10.5. Tên tốt thường có giá trị hơn trừu tượng lớn

So sánh:

~~~text
processWithCustomHandler(...)

vs.

sumActiveLinesAboveMinimum(...)
~~~

Tên thứ hai cho người đọc hiểu **ngữ nghĩa nghiệp vụ** ngay cả khi cài bằng vòng lặp. Không cần tạo một abstraction nếu nó chỉ che một phép tính ngắn mà ít có khả năng đổi.

## 11. Độ đúng, lỗi và tính thuần túy là tiêu chí độc lập

### 11.1. Hàm bậc cao không tự thuần túy

~~~java
java.util.concurrent.atomic.AtomicInteger count =
    new java.util.concurrent.atomic.AtomicInteger();

LongPredicate accepted = amount -> {
    count.incrementAndGet();
    return amount >= 500L;
};
~~~

Callback này có **side effect đếm**. AtomicInteger giải quyết tính nguyên tử của thao tác tăng, không làm callback pure. Nếu một terminal operation có thể tối ưu bỏ qua một số callback, hoặc stream được chạy song song, việc xem số lần callback được gọi như một hợp đồng nghiệp vụ là nguy hiểm.

### 11.2. Strategy object không tự stateful

Một object có final fields và các phương thức chỉ tính theo input có thể thuần túy về mặt quan sát, nếu field chứa dữ liệu bất biến. Ngược lại, một strategy đọc database trong method sẽ có I/O dù constructor được inject sạch sẽ.

**Đối tượng** không phải từ đồng nghĩa với **side effects**; **hàm** không phải từ đồng nghĩa với **purity**.

### 11.3. Vòng lặp không tự impure

~~~java
static long countAbove(long[] values, long bound) {
    long count = 0L;
    for (long v : values) {
        if (v > bound) {
            count++;
        }
    }
    return count;
}
~~~

Mutation của count là **cục bộ** và không quan sát được từ bên ngoài trừ kết quả. Trong các ngôn ngữ thực tế, FP cũng có thể dùng cấu trúc mutable **bên trong phạm vi sở hữu** để tối ưu, miễn không phá hợp đồng bất biến bên ngoài.

### 11.4. Các chiến lược xử lý lỗi có thể khác nhau về hành vi

Một phép kiểm tra nghiệp vụ có thể:

- **Fail fast:** dừng ở lỗi đầu tiên; vòng lặp với return hoặc kết hợp Result qua flatMap phù hợp.
- **Accumulate errors:** kiểm tra tất cả và gom lỗi; một phép Validation hoặc vòng lặp gom lỗi phù hợp.
- **Throw exception:** thích hợp cho lỗi lập trình hoặc invariant bị phá, nhưng không phải luôn tốt cho trường hợp người dùng nhập sai.
- **Return Result/Either:** lỗi dự kiến là dữ liệu, dễ hợp thành mà không cần exception.

Chọn HOF hay Strategy không quyết định cách xử lý lỗi. Hợp đồng của phép xử lý mới quyết định. Nếu cần **tích lũy mọi lỗi**, không được chuyển sang fail-fast mà coi hai implementation là tương đương.

### 11.5. Tác dụng phụ nên nằm ở ranh giới phù hợp

~~~text
Imperative shell:
  nạp dữ liệu từ repository
  đọc cấu hình / policy snapshot
  lấy thời gian / actor đã xác thực
       |
       v
Pure core:
  HOF / Strategy thuần / loop cục bộ
       |
       v
  Decision / Result
       |
       v
Shell:
  ghi DB, gửi event, xử lý retry, audit
~~~

Điều này không cấm dùng vòng lặp để điều phối I/O. Nó chỉ đề xuất phân biệt **phần quyết định có thể tái hiện** với **phần thực thi hiệu ứng** để test và kiểm soát lỗi tốt hơn.

### 11.6. Chọn một cách biểu diễn không bù cho thuật toán sai

Một nested Stream làm lookup toàn bộ customers cho mỗi Order có thể có độ phức tạp O(n × m). Đổi sang hai vòng for lồng nhau **không đổi độ phức tạp**. Tạo index Map theo Customer ID có thể đổi xuống O(n + m) expected time khi hash hoạt động tốt.

Trước khi tranh luận cú pháp, cần xem **độ phức tạp, dữ liệu và nhu cầu nghiệp vụ**.

## 12. Hiệu năng: đo trên thuật toán tương đương, không đo tên gọi

### 12.1. Những nguồn overhead thực sự

| Yếu tố | Có thể ảnh hưởng tới |
| --- | --- |
| Khởi tạo Stream/pipeline | Constant overhead khi dữ liệu rất nhỏ |
| Callback/function dispatch | Inlining/JIT, branch, polymorphism |
| Boxing và unboxing | Allocation, object layout, GC |
| Captured mutable state | Contention, khó song song và test |
| Virtual dispatch qua interface | Tối ưu call site, đa hình |
| Materialization danh sách | Bộ nhớ kết quả và số lần duyệt |
| sorted/distinct/groupingBy | Stateful operations, hash/sort/merge |
| Data locality | Cache behavior của int[] vs List<Object> |
| Parallel tasks | Split/merge, scheduling, memory bandwidth |
| Database/network calls | Latency, timeout, external bottleneck |

**Không có một thứ tự tốc độ cố định** kiểu “for nhanh hơn Strategy nhanh hơn HOF”. JVM có JIT, inlining, escape analysis và các tối ưu thay đổi theo phiên bản, kích thước dữ liệu, hình dạng mã và phần cứng.

### 12.2. Benchmark phải giữ thuật toán giống nhau

Để so riêng **callback HOF với Strategy**, dùng hai vòng lặp cùng cấu trúc, cùng dữ liệu, chỉ thay một lời gọi:

~~~java
// A:
// if (predicate.test(amount)) sum = Math.addExact(sum, amount);
//
// B:
// if (strategy.accepts(amount)) sum = Math.addExact(sum, amount);
~~~

Để so riêng **cách duyệt**, dùng cùng điều kiện/kiểu số trên:

~~~java
// For:
// for (...) { if (eligible) sum = Math.addExact(sum, amount); }
//
// Java primitive Stream:
// values.stream().mapToLong(...)
//     .filter(eligible).reduce(0L, Math::addExact);
~~~

Nếu một phiên bản có sorted, collect hay DTO construction mà phiên bản kia không có, phép đo chỉ phản ánh hai thuật toán khác nhau.

### 12.3. Chọn dữ liệu đại diện

Thí nghiệm nên xét:

- **N:** 10, 100, 10.000, 1.000.000 phần tử và mức production.
- **Selectivity:** 1%, 50%, 99% phần tử được chọn.
- **Phân bố:** ngẫu nhiên, có nhóm, toàn giống nhau, skewed, nhiều duplicate.
- **Kiểu nguồn:** int[], long[], ArrayList<Line>, LinkedList hoặc dữ liệu lấy từng batch.
- **Chi phí callback:** chỉ một so sánh, tính toán CPU nặng, hay gọi I/O.
- **Số policy implementations tại một call site:** một loại ổn định hay đa hình nhiều loại.
- **Đồng thời:** một tác vụ đơn lẻ và nhiều request cùng sử dụng CPU/heap.

Ngưỡng vài chục phần tử có thể phản ứng khác hàng triệu phần tử. **Kết luận từ một số cố định không tự mở rộng sang mọi trường hợp**.

### 12.4. JMH thay vì một lần System.nanoTime

Để so micro-cost trên JVM, **JMH** giúp tổ chức warm-up, measurement, forks, state và tiêu thụ kết quả. Một phép đo thủ công duy nhất bằng System.nanoTime có thể bị JIT cold-start, GC, class loading, CPU scheduling hoặc dead-code elimination làm sai lệch.

Một mẫu nhỏ thể hiện cách đo đúng tinh thần (cần **dependency JMH riêng**, không biên dịch chỉ với JDK):

~~~java
import org.openjdk.jmh.annotations.Benchmark;
import org.openjdk.jmh.annotations.BenchmarkMode;
import org.openjdk.jmh.annotations.Fork;
import org.openjdk.jmh.annotations.Measurement;
import org.openjdk.jmh.annotations.Mode;
import org.openjdk.jmh.annotations.OutputTimeUnit;
import org.openjdk.jmh.annotations.State;
import org.openjdk.jmh.annotations.Scope;
import org.openjdk.jmh.annotations.Warmup;
import java.util.concurrent.TimeUnit;

@State(Scope.Thread)
@BenchmarkMode(Mode.AverageTime)
@OutputTimeUnit(TimeUnit.MICROSECONDS)
@Warmup(iterations = 3)
@Measurement(iterations = 5)
@Fork(2)
public class DesignChoiceBenchmark {
    // Dữ liệu thực cần được dựng trong @Setup,
    // không dựng mới trong mỗi @Benchmark.
    private final long[] values = {100, 700, 1000, 300};

    @Benchmark
    public long directLoop() {
        long total = 0L;
        for (long value : values) {
            if (value >= 500L) {
                total = Math.addExact(total, value);
            }
        }
        return total;
    }
}
~~~

Mẫu trên **chỉ minh họa cú pháp tổ chức benchmark**, chưa phải benchmark so sánh đủ ba cách; mảng bốn phần tử cũng không đại diện workload lớn. Một thí nghiệm thật cần thêm các phương thức HOF/Strategy tương đương, @Param cho kích thước/tỷ lệ chọn lọc, @Setup dữ liệu và thống kê allocation/GC khi cần.

### 12.5. Đo hiệu năng không đồng nghĩa chọn mã khó đọc

Nếu chênh lệch thấp hơn nhiễu đo hoặc chỉ tiết kiệm một phần rất nhỏ trong request bị database chi phối, phương án rõ ràng hơn có thể đáng chọn. Nếu profiler cho thấy một hot loop thật sự chiếm phần lớn CPU và tối ưu được SLA/chi phí, dùng vòng lặp với biến cục bộ và test tốt là một quyết định hợp lý.

### 12.6. Java Stream và JavaScript Array methods không giống nhau

Trong Java, nhiều intermediate operations của Stream **lazy** và có thể được xử lý theo pipeline cho từng phần tử, không nhất thiết tạo List sau mỗi map/filter. Trong JavaScript, **Array.prototype.map/filter thường tạo Array mới ở từng bước**. Do đó, benchmark cần bám đúng runtime, API và dữ liệu thay vì so sánh theo tên method giống nhau.

## 13. Kiểm thử được và dễ quan sát là một phần của thiết kế

### 13.1. Kiểm thử chức năng trước khi đo tốc độ

Với ví dụ ở mục 7, các trường hợp phải đúng:

| Input | Ngưỡng | Kết quả đúng | Mục đích |
| --- | ---: | ---: | --- |
| Danh sách rỗng | 500 | 0 | Identity của phép cộng |
| BOOK=300, BAG=700, PEN inactive=1000, CUP=1000 | 500 | 1700 | Điều kiện active và threshold |
| Dữ liệu trên | 0 | 2000 | Chọn mọi dòng active |
| Dữ liệu trên | 1001 | 0 | Không có dòng đạt ngưỡng |
| Một dòng active có amount = 500 | 500 | 500 | Biên bao gồm dấu bằng |
| Một dòng inactive có amount = 9999 | 500 | 0 | Không lọt dòng inactive |
| Quantity âm | 500 | Lỗi validation | Bảo vệ invariant |
| Quantity × price vượt long | 500 | Lỗi overflow | Không âm thầm wrap |
| Tổng nhiều dòng vượt long | 500 | Lỗi overflow | Hợp đồng số học |

Trước khi tối ưu hoặc thay API, **ba cách phải trả kết quả tương đương** ở tất cả các tình huống trên, hoặc có một lý do rõ khi hợp đồng API khác nhau.

### 13.2. Test strategy theo hợp đồng, không chỉ theo class

Một Strategy có thể có nhiều implementations. Thay vì chỉ test mỗi class với một ví dụ ngẫu nhiên, tạo **contract tests**:

- Với policy ngưỡng N, accepts(x) false khi x nhỏ hơn N.
- accepts(N) true.
- accepts(x) true khi x lớn hơn N và trong miền số hợp lệ.
- Với cùng cấu hình bất biến, nhiều lời gọi trả cùng kết quả.
- Một policyId đúng/ổn định theo nhu cầu audit.
- Với các chiến lược có nhiều method, các phép validate/quote/explain **nhất quán với nhau**.

Nếu thêm policy mới mà không chạy lại contract tests, số class có thể tăng nhưng chất lượng thiết kế không tăng tương ứng.

### 13.3. HOF cần test các callback bất thường

Hàm nhận callback có thể nhận:

- Predicate luôn true hoặc luôn false.
- Predicate ném exception.
- Predicate có side effect.
- Predicate rất chậm.
- Predicate xử lý null không an toàn nếu nguồn cho phép null.

API phải nêu **caller hay callee chịu trách nhiệm** đảm bảo callback an toàn và hợp lệ. Nếu callback có thể ném lỗi nghiệp vụ dự kiến, cân nhắc một interface trả **Result** thay vì tự catch Throwable và giấu lỗi.

### 13.4. Kiểm thử không làm rò tác dụng phụ

Một vòng lặp tổng hợp trong core có thể được test bằng dữ liệu trong bộ nhớ. Nếu callback hoặc Strategy thật dùng HTTP, test pure core sẽ bị phụ thuộc mạng. Nên đưa **gateway ở shell**, truyền **snapshot dữ liệu/giá trị đã xác nhận** vào phần tính toán.

Đừng đồng nhất việc có thể mock một interface với việc toàn bộ service đã trở nên pure. Unit test với fake cho phép kiểm soát hiệu ứng giả lập, còn integration test vẫn phải xác minh adapter thật.

### 13.5. Property-based tests cho các hàm tổng hợp

Với số tiền không âm và không overflow, có thể kiểm tra:

1. Kết quả của tập rỗng là 0.
2. Ngưỡng tăng thì tổng **không tăng**, nếu dữ liệu, policy và phép tính ổn định.
3. Đổi thứ tự các dòng không đổi tổng đối với phép cộng số nguyên không overflow.
4. Thêm một dòng inactive không đổi tổng.
5. Thêm một dòng active đủ ngưỡng làm tổng tăng đúng bằng thành tiền của dòng đó, nếu không overflow.
6. Cả ba implementation cho cùng một kết quả.

Các thuộc tính trên đều có **điều kiện**: giả định amount không âm, arithmetic hợp lệ và callback/Strategy thuần túy. Không áp dụng mù quáng cho phép tích lũy số thực có rounding phụ thuộc thứ tự hoặc callback có state.

### 13.6. Kiểm thử thay đổi cấu hình

Nếu policy được nạp từ file/remote service, nên có hai lớp kiểm thử:

- **Core:** hai immutable PolicySnapshot khác nhau dẫn tới quyết định dự kiến.
- **Shell:** config loader tạo đúng snapshot, xử lý dữ liệu thiếu/sai, chọn đúng version và không lẫn chính sách giữa hai request.

Một tên Strategy mới không thay được yêu cầu kiểm soát **policy version, thời điểm hiệu lực và cache invalidation**.

## 14. Các tình huống thực tế: tiêu chí thường quan trọng hơn mẫu

### 14.1. Sắp xếp theo tiêu chí lựa chọn của caller

~~~java
List<String> names = Arrays.asList(
    "An", "Binh", "Ha"
);

names.sort(
    java.util.Comparator.comparingInt(String::length)
);
~~~

Comparator là một **Strategy về thứ tự** theo nghĩa chung và đồng thời là một **functional interface** được tạo bằng HOF. Nếu chỉ thay cách so sánh, truyền Comparator rõ ràng thường tốt hơn xây một hệ thống SortingStrategy có factory và registry phức tạp.

Nếu cần locale-specific collation, hãy truyền Locale hoặc Collator có chính sách lifecycle rõ; không dựa vào **default locale** ẩn. Không chia sẻ một Collator mutable không an toàn giữa các thread khi chưa xử lý thread safety.

### 14.2. Giao thức nhiều thao tác: chiến lược nén dữ liệu

Giả sử cần hỗ trợ nhiều định dạng có các thao tác **encode, decode, contentType và version**:

~~~java
interface Codec<T> {
    String contentType();
    byte[] encode(T value);
    T decode(byte[] bytes);
}
~~~

Một object Codec nhiều method có thể tự nhiên hơn bốn callback được truyền rời. Các method cùng tuân theo **một hợp đồng**: decode(encode(value)) phải khôi phục dữ liệu tương đương trong miền đã định. Metadata contentType và version giúp storage/API chọn đúng codec.

Đây là lựa chọn tốt cho **Strategy object**, nhưng encode/decode có thể ném lỗi, phụ thuộc charset/library version và cấp phát byte[], nên không được gọi mặc định là hoàn toàn không có hiệu ứng.

### 14.3. Kiểm tra dữ liệu và gom nhiều lỗi

Giả sử danh sách các dòng import có thể sai nhiều chỗ. Nếu muốn **báo tất cả lỗi**, một vòng lặp rõ ràng có thể thích hợp:

~~~java
static List<String> checkNonNegative(long[] values) {
    List<String> errors = new java.util.ArrayList<>();
    for (int i = 0; i < values.length; i++) {
        if (values[i] < 0L) {
            errors.add("value[" + i + "] âm");
        }
    }
    return errors;
}
~~~

Hàm có local mutable List nhưng không sửa input hoặc trạng thái ngoài. Nó trả dữ liệu lỗi rõ, dễ test. Có thể dùng Stream IntStream.range/filter/map/collect hoặc mô hình Validation Applicative để tích lũy lỗi; chọn cách **dễ hiểu và đúng hợp đồng**.

Nếu yêu cầu chỉ cần **lỗi đầu tiên**, có thể return sớm:

~~~java
static String firstNegativeError(long[] values) {
    for (int i = 0; i < values.length; i++) {
        if (values[i] < 0L) {
            return "value[" + i + "] âm";
        }
    }
    return null; // Không có lỗi, theo quy ước API này.
}
~~~

Hai hàm có **ngữ nghĩa khác nhau**; không thể so tốc độ và khẳng định một là lựa chọn tốt hơn trong mọi tình huống.

### 14.4. Phần lõi tính giá với nhiều chính sách

Nếu các chính sách giảm giá thay đổi theo chương trình marketing:

- **Một phép biến đổi:** truyền Function<Quote,Quote> có tên nếu quy tắc rất nhỏ.
- **Một policy có nhiều quy tắc:** Strategy object hoặc policy-as-data + pure functions.
- **Một quy trình áp nhiều policy theo thứ tự:** dùng List<Policy> với một vòng lặp hoặc fold; quy định thứ tự và kết quả khi policy bị từ chối.
- **Nguồn giảm giá từ remote service:** nạp snapshot ở shell trước khi vào core.

Không nên giấu gọi database trong mỗi callback nếu đang cần một quy trình báo giá xác định và có thể tái hiện.

### 14.5. Parser và state machine

Một parser xử lý ký tự tuần tự với trạng thái quote/escape có thể dễ diễn đạt bằng **for + switch + accumulator cục bộ**, rồi trả AST bất biến. Một parser combinator dùng **hàm bậc cao** cũng có thể phù hợp khi cần hợp thành nhiều ngữ pháp.

Chọn dựa trên **độ phức tạp grammar, khả năng mở rộng, thông báo lỗi và hiệu năng**, không dựa vào việc “parser combinator là FP nên luôn tốt hơn”.

### 14.6. Thuật toán cần tài nguyên có vòng đời

Một chiến lược xử lý ảnh có thể sở hữu **buffer pool, model đã nạp hoặc native handle**. Khi đó Strategy object với **open/close/lifecycle contract** có thể tự nhiên. Nhưng nó rõ ràng thuộc vùng **effectful**, không phải pure core.

Một callback đơn lẻ truyền vào mà không có contract đóng tài nguyên có thể làm việc quản lý resource khó hơn. Ngược lại, nếu chỉ biến đổi pixel trên buffer được cung cấp và không sở hữu tài nguyên, HOF hoặc loop thuần cục bộ có thể đủ.

### 14.7. HTTP retry không phải chỉ là một predicate

Một retry policy cần **maxAttempts, delay/backoff, timeout, loại lỗi được retry và idempotency**. Một object có config được validate và method quyết định retry có thể hợp lý:

~~~java
interface RetryPolicy {
    boolean shouldRetry(int attempt, String errorCode);
    long delayMillis(int attempt);
}
~~~

Nhưng **sleep, schedule task, gọi HTTP và thực hiện retry** vẫn là tác dụng phụ nằm trong orchestrator. Chính sách có thể được tính như một hàm dữ liệu thuần túy, còn việc thực thi là effectful. Không dùng retry cho payment charge nếu không có idempotency/reconciliation.

### 14.8. Xử lý một lần nhiều dữ liệu và hiệu năng băng thông

Với hàng chục triệu số trong long[], phép cộng rất nhẹ có thể bị giới hạn băng thông bộ nhớ. Vòng for hoặc primitive LongStream đều đáng benchmark; tạo một object Strategy cho mỗi phần tử là một thiết kế khác với **tạo một Strategy bất biến và tái sử dụng**.

Nên phân biệt **chi phí mỗi operation** với **chi phí mỗi phần tử**. Nếu tạo policy object **một lần mỗi request**, chi phí có thể nhỏ so với duyệt triệu phần tử. Nếu tạo object trong vòng lặp mỗi phần tử, chi phí mới có khả năng lớn hơn đáng kể.

### 14.9. Mỗi request có chính sách khác nhau

Một hệ thống đa tenant có thể chọn policy theo tenant:

~~~text
Shell:
  tenant = authenticatedContext.tenantId
  policySnapshot = config.loadValidatedPolicy(tenant)

Core:
  result = evaluate(order, policySnapshot)
~~~

**Truyền policy snapshot** vào core giúp cùng một request có quyết định nhất quán, trong khi HOF/Strategy object thể hiện cách tính. Không để client tự chỉ định tenantId/role rồi tin thẳng vào logic quyền hạn; boundary phải xác thực nguồn danh tính.

### 14.10. UI có nhiều thao tác người dùng

Một danh sách event handler ở UI có thể dùng **callbacks/HOF** cho onClick/onChange. Một **state machine** hoặc reducer dữ liệu có thể phù hợp hơn nếu nhiều bước có quy tắc chuyển trạng thái, thay vì một object Strategy mới cho mỗi nút.

Vòng lặp vẫn có vai trò khi render danh sách hoặc cập nhật một batch, nhưng không phải mọi biến thể hành vi UI đều cần class riêng.

## 15. Cách refactor từ một vòng lặp đang phình to

Hãy bắt đầu từ một đoạn code có nhiều nhánh:

~~~java
// Pseudo-code biểu diễn vấn đề:
// for (OrderLine line : lines) {
//     if (market.equals("VN")) { ... }
//     else if (market.equals("US")) { ... }
//     else if (market.equals("JP")) { ... }
//     // Mỗi nhánh tính discount và thuế khác nhau.
// }
~~~

Không nên tự động thay đoạn này bằng Strategy class hierarchy trước khi biết **điều gì thật sự thay đổi**.

### Bước 1 — Đóng băng hợp đồng nghiệp vụ

Xác định đầu vào (Line, Market, RateSnapshot, Currency), đầu ra (PriceBreakdown), rounding và overflow. Viết test cho các thị trường và trường hợp biên. Cần có baseline đúng trước khi tách trừu tượng.

### Bước 2 — Trích xuất phép tính thuần túy có tên

~~~java
// Phác thảo:
// PriceBreakdown quoteLine(
//   OrderLine line, PricingPolicy policy
// );
~~~

Nếu mỗi nhánh chỉ khác tham số thuế và discount, một **policy data object** có thể đủ; chưa cần nhiều class Strategy.

### Bước 3 — Xác định điểm biến thiên thật

Nếu tất cả các thị trường đều làm cùng công thức với rate khác nhau, hãy truyền **rate hoặc immutable policy**.

Nếu mỗi thị trường có thuật toán riêng với nhiều phép toán liên quan, Strategy object có thể làm rõ từng implementation. Nếu chỉ khác một predicate nhỏ, HOF có thể gọn hơn.

### Bước 4 — Giữ traversal độc lập

~~~java
// Phác thảo:
// for (OrderLine line : lines) {
//     PriceBreakdown detail = policy.quote(line);
//     accumulator.add(detail);
// }
~~~

Vòng for vẫn còn và **không có vấn đề gì** nếu nó là cách xử lý rõ nhất. Refactor ở bước này nhằm tách **quy tắc biến thiên** khỏi **thuật toán duyệt**, không bắt buộc thay cả hai cùng lúc.

### Bước 5 — Quyết định ranh giới I/O

Config loader, exchange rate API, user identity và database ở shell. Core chỉ nhận Line/PolicySnapshot đã validate. Nếu một Strategy method tự query HTTP, hãy cân nhắc chuyển việc nạp dữ liệu ra ngoài.

### Bước 6 — Đo điểm nóng nếu có lý do

Benchmark cùng input và output bằng JMH/production load test. Nếu thấy HOF/Strategy dispatch thật sự là bottleneck, tối ưu đúng chỗ; nếu thời gian chủ yếu ở database, đừng đánh đổi readability chỉ để giảm vài CPU instructions.

### Bước 7 — Ghi lại vì sao chọn

Một ADR (*Architecture Decision Record*) ngắn có thể gồm:

| Trường | Câu hỏi |
| --- | --- |
| Context | Những biến thể policy nào tồn tại hôm nay? |
| Decision | Chọn HOF, Strategy object, loop hay kết hợp nào? |
| Alternatives | Những lựa chọn nào đã xét? |
| Rationale | Vì sao lựa chọn thỏa các ràng buộc tốt hơn? |
| Consequences | Đổi lại những chi phí test, interface, hiệu năng nào? |
| Evidence | Test, benchmark, production metrics hoặc yêu cầu domain nào hỗ trợ? |

Ghi nhận **lý do** quan trọng hơn ghi “team thích functional style” hoặc “Strategy là design pattern chuẩn”.

## 16. Những nhầm lẫn và anti-pattern cần tránh

### 16.1. “Functional programming thì không được viết for”

Sai. Một hàm có thể dùng biến tích lũy cục bộ và vòng lặp nhưng không gây side effect quan sát được. Tính thuần túy liên quan **đầu vào, đầu ra và hành vi**, không liên quan đến việc code có dùng từ khóa for hay không.

### 16.2. “Dùng lambda thì phép tính chắc chắn pure”

Sai. Lambda có thể cập nhật AtomicInteger, đọc đồng hồ, gọi HTTP hoặc truy cập singleton mutable. Cần xem **tác dụng phụ của callback và các hàm nó gọi**, không chỉ cú pháp mũi tên.

### 16.3. “Có class Strategy là đã áp dụng Open/Closed đúng cách”

Không nhất thiết. Một hierarchy với hàng chục class nhưng mọi class chỉ có một dòng logic có thể tốn chi phí đọc và sửa hơn một Predicate có tên. OCP không có nghĩa phải tạo interface cho mọi phép tính dự đoán có thể đổi.

### 16.4. “Vòng lặp nhanh nhất trong mọi tình huống”

Không có bằng chứng chung. Cùng thuật toán với một nguồn khác, Java Stream có thể được JIT inline, còn vòng lặp viết sai trên LinkedList hoặc duyệt dữ liệu nhiều lần có thể chậm hơn. Cần benchmark đúng input, JDK và workload.

### 16.5. “HOF và Strategy không thể dùng chung”

Sai. Một functional interface có thể được implement bằng lambda; một Strategy object có thể giữ một function value; một vòng lặp có thể gọi cả hai. Đừng biến các khái niệm **trực giao** thành phe phái.

### 16.6. Bọc một biểu thức nhỏ trong factory/registry lớn

~~~text
Caller
 -> StrategyFactory
 -> StrategyRegistry
 -> StrategyProvider
 -> ConcretePredicate
 -> amount >= threshold
~~~

Nếu không có runtime selection, metadata hoặc lifecycle, hệ thống có thể đang **trừu tượng hóa sớm**. Bắt đầu từ hàm cụ thể và refactor khi xuất hiện biến thể thực.

### 16.7. Truyền tám callback có thứ tự khó hiểu

~~~text
process(items, filter1, filter2, map1, map2,
        onError, onSuccess, audit, metrics)
~~~

Mỗi callback có thể đúng riêng nhưng tổng thể API khó sử dụng, khó xác định effect và dễ đảo thứ tự. Cân nhắc **named policy object**, các bước pipeline có tên, hoặc tách orchestration và pure calculation.

### 16.8. Đặt database client trong Strategy dùng ở pure core

Một Strategy có method quote() gọi remote API vẫn có I/O. Nếu cần tính toán giá xác định, shell nên nạp rate/policy snapshot rồi truyền giá trị. Không dùng constructor injection như **bằng chứng purity**.

### 16.9. Captured mutable state phá ổn định

~~~java
java.util.concurrent.atomic.AtomicLong limit =
    new java.util.concurrent.atomic.AtomicLong(500L);
LongPredicate accepted =
    amount -> amount >= limit.get();
~~~

Hai lời gọi cùng amount và cùng predicate object có thể cho kết quả khác khi limit được cập nhật. Nếu cần tính một batch nhất quán, đọc limit **một lần** rồi capture giá trị long bất biến. AtomicLong tránh data race ở phép đọc/ghi đơn lẻ, không làm toàn bộ pipeline có **một snapshot nhất quán**.

### 16.10. Dùng parallelStream với biến tích lũy chia sẻ

~~~java
long[] total = {0L};
// Sai nếu parallel do race:
// amounts.parallelStream().forEach(x -> total[0] += x);
~~~

Hãy dùng reduction với phép gộp đúng hoặc phân chia accumulator cục bộ và kết hợp hợp lệ. Nếu thực thi side effects cần thứ tự, không tự thêm parallel() vì muốn “tối ưu”.

### 16.11. Trộn fail-fast với accumulate-all-errors

Một loop trả lỗi đầu tiên có thể nhanh hơn phép gom tất cả lỗi đơn giản vì nó **làm ít việc hơn**. Hai cách có hợp đồng khác; việc đổi lựa chọn cần được product/domain xác nhận trước khi đo.

### 16.12. Truyền một object context “có tất cả”

Một hàm nhận ApplicationContext với database, HTTP, clock, secrets, logger có **một tham số trên chữ ký** nhưng phụ thuộc thực tế rất rộng. Nên truyền **dữ liệu cụ thể** hoặc một capability có hợp đồng rõ khi thật sự cần I/O.

### 16.13. Làm mọi class Strategy stateful để lưu metric

Trộn policy decision với metrics làm khó reuse, cache, chạy song song và unit test. Nếu cần quan sát, bọc decorator có trách nhiệm effect rõ hoặc ghi metric ở orchestration. Một policy giữ config immutable thường dễ suy luận hơn.

### 16.14. Chi phí đo bị nhiễm bởi tạo dữ liệu/ghi log

Tạo một triệu Line mới trong benchmark của HOF nhưng không tạo trong benchmark của loop làm phép đo **không công bằng**. Ghi System.out trong inner loop cũng che mất overhead traversal. Hãy dựng dữ liệu ở setup và tiêu thụ kết quả theo công cụ đo phù hợp.

### 16.15. Bỏ qua overflow và đơn vị tiền

Một phiên bản sum bằng int, một phiên bản dùng long; một phiên bản làm tròn giữa chừng, phiên bản kia làm tròn cuối; một phiên bản tính theo USD, phiên bản kia theo minor units. **Không thể so tốc độ khi kết quả khác nghĩa**.

### 16.16. Mặc định mọi callback được gọi đúng một lần

Một thư viện có thể lazy, short-circuit, retry, chạy concurrent hoặc tối ưu một số bước. Nếu callback chứa hành động phải xảy ra đúng một lần, dùng nó làm side effect trong map/filter có thể sai. **Tách hiệu ứng khỏi phép biến đổi**, và kiểm tra hợp đồng thực thi của framework.

### 16.17. Không xem xét null và dữ liệu từ bên ngoài

Java Predicate/Strategy không tự validate null; TypeScript interface cũng không biến JSON thành dữ liệu hợp lệ. Dùng **decoder/validation tại boundary** để bảo vệ pure core. Khi dữ liệu cho phép null, phải công bố chính sách xử lý rõ ràng.

### 16.18. Tối ưu cho một yêu cầu mà phá throughput toàn hệ thống

Một parallel stream có thể rút latency khi chạy riêng nhưng chiếm hết CPU common pool dưới tải đồng thời. Chọn mô hình xử lý cần xem **latency p95/p99, throughput, allocation, CPU và tình trạng resource contention**, không chỉ thời gian một phép tính đứng một mình.

## 17. Bài tập thực hành: lựa chọn thiết kế có lý do

Mỗi bài nên trả lời **(a) đặc tả đầu vào/đầu ra, (b) lựa chọn hoặc kết hợp, (c) rủi ro, (d) cách kiểm thử**. Có nhiều đáp án hợp lý; phần lời giải tiếp theo đưa ra một lập luận tham khảo, không phải chỉ có một cú pháp đúng.

### Bài 1 — Phân loại công cụ

Một hàm nhận Predicate<Line>, bên trong dùng vòng for để lọc dữ liệu. Đó là HOF, Strategy hay loop? Có phải một lựa chọn duy nhất không?

### Bài 2 — Chọn cho một bộ lọc nhỏ

Một API cần lọc Customer theo điều kiện **points >= minimum**. Có hai biến thể điều kiện, mỗi biến thể chỉ một biểu thức boolean. Bạn chọn Predicate<Customer>, Strategy class riêng hay if trong một hàm cụ thể? Điều gì khiến lựa chọn của bạn thay đổi?

### Bài 3 — Chính sách vận chuyển

Hệ thống có ba hãng vận chuyển. Mỗi hãng có **quote, validateAddress, supportsCountry, carrierId** và phiên bản cấu hình riêng. Chọn HOF nhiều callback, Strategy object hay một switch-case lớn? Giải thích.

### Bài 4 — Bộ tích lũy nhiều giá trị

Cho int[] hàng nghìn phần tử, cần tính **count, sum và maximum** của số dương trong một lượt duyệt. Hãy chọn for, Stream hoặc custom collector và giải thích chi phí/bất biến.

### Bài 5 — Giải thích tính thuần túy

Hàm dùng for để cộng vào biến long sum cục bộ, không sửa input/biến ngoài và không I/O. Nó có thể là pure function không? Điều kiện nào về input mutable cần có?

### Bài 6 — Lambda có side effect

Một Predicate tăng AtomicInteger mỗi lần được gọi rồi trả kết quả amount >= 500. Nó có pure không? AtomicInteger giải quyết được vấn đề gì và không giải quyết vấn đề gì?

### Bài 7 — Interface một phương thức

Một interface có đúng một abstract method calculate(long) và được đánh dấu @FunctionalInterface. Nó có thể được implement bằng lambda không? Điều đó khiến nó là HOF hay Strategy?

### Bài 8 — Thứ tự predicate

Cho Predicate<String> hasText kiểm tra null/blank và startsWithVIP kiểm tra startsWith. Vì sao hasText.and(startsWithVIP) an toàn hơn startsWithVIP.and(hasText) đối với null?

### Bài 9 — So sánh công bằng

Một benchmark so for trên int[] với Stream<Integer> trên một List<Integer> được tạo trong mỗi lần đo. Có thể kết luận chênh lệch là do HOF overhead không? Hãy thiết kế so sánh đúng hơn.

### Bài 10 — Chính sách runtime

Tỷ lệ thuế của mỗi tenant được tải từ remote configuration service và có thể thay đổi. Nếu mỗi dòng hàng đọc lại config, điều gì xảy ra? Bạn sẽ dùng policy snapshot, lambda closure hay Strategy object như thế nào để một request nhất quán?

### Bài 11 — Lỗi đầu tiên hay toàn bộ lỗi

Một hệ thống nhập CSV cần trả **mọi lỗi** ở những dòng sai để người dùng sửa một lần. Vòng for fail-fast có đáp ứng không? HOF/Validation hoặc loop tích lũy có lợi gì?

### Bài 12 — Xây Strategy quá sớm

Trong ứng dụng chỉ có một phép nhân tỷ lệ cố định và không có biến thể thực tế, lập trình viên tạo 12 class và một Factory để chọn strategy. Bạn sẽ review thế nào?

### Bài 13 — Strategy giữ bộ đếm

Một singleton Strategy có trường int calls và tăng calls++ trong accepts. Những rủi ro nào xuất hiện với nhiều request song song? Cách tách trách nhiệm đo metrics?

### Bài 14 — Retry policy

Một hệ thống cần chọn quy tắc backoff, số lần retry và phân loại lỗi. Bạn sẽ biểu diễn bằng một Supplier<Long> hay Strategy object? Ai thực sự chờ, gọi lại HTTP và quyết định dừng?

### Bài 15 — Lựa chọn traversal cho LinkedList

Một vòng for duyệt LinkedList theo chỉ số và gọi get(i). Việc đổi sang Stream có thể nhanh hơn vì nguyên nhân gì? Một vòng for-each có giải quyết được điểm yếu này không?

### Bài 16 — Hàm bậc cao và closure

Một closure nắm giữ AtomicLong threshold; ngưỡng thay đổi trong khi stream đang duyệt. Có thể coi toàn phép xử lý là một snapshot không? Hãy thiết kế lại để dữ liệu đầu vào nhất quán.

### Bài 17 — Tính tổng theo nhiều chính sách

Một đơn cần áp **discount, tax và shipping**; thứ tự áp dụng ảnh hưởng tiền cuối cùng. Nếu dùng ba Function<Money,Money> rồi gọi compose/andThen, cần xác định những gì? Khi nào một Strategy object hoặc policy-as-data hợp lý hơn?

### Bài 18 — Phát hiện O(n²)

Với mỗi Order, code dùng customers.stream().filter(...) để tìm Customer. Đổi sang nested for có tối ưu độ phức tạp không? Tối ưu thuật toán nào đáng ưu tiên?

### Bài 19 — Phân tách effect

Một Strategy quote(Order) gọi exchange-rate HTTP API, lấy Clock.systemUTC và ghi audit, sau đó tính tiền. Hãy đề xuất cách tách functional core và imperative shell.

### Bài 20 — Chọn với workload nhỏ

Một request có 20 OrderLine, mỗi dòng xử lý cộng số, còn 95% latency ở database/network. Có nên chuyển mọi Stream thành for vì cho rằng for nhanh hơn không? Cần số liệu nào để quyết định?

### Bài 21 — Bài toán parser có trạng thái

Viết parser đọc từng ký tự với trạng thái **insideQuote, escaped, index, errors**. Bạn ưu tiên vòng lặp hay một chuỗi HOF? Những điều kiện nào khiến parser combinator đáng thử?

### Bài 22 — Mở rộng policy ở runtime

Một hệ thống cần bật/tắt ba chương trình khuyến mại theo market, tenant và thời điểm hiệu lực. Hãy đề xuất mô hình data/policy/version và nơi lấy dữ liệu cấu hình. Có bắt buộc dùng 3 lớp Strategy không?

### Bài 23 — Các thuộc tính của hàm tổng

Với Line có amount không âm và phép cộng không overflow, viết ít nhất bốn thuộc tính của phép tính tổng theo ngưỡng để chạy property-based test cho ba implementation.

### Bài 24 — Đưa ra quyết định thiết kế

Giả sử có một module tính phí lớn: 10 hãng vận chuyển, nhiều phép toán, đa tenant, policy có version, đầu vào từ database; yêu cầu latency p99 nghiêm ngặt. Hãy viết một quyết định ngắn gồm **lựa chọn chính, ranh giới I/O, dữ liệu bất biến, cách duyệt, kiểm thử và benchmark**, thay vì chỉ trả lời “dùng Strategy”.

## 18. Gợi ý đáp án và cách lập luận

**Bài 1.** Hàm đó **đồng thời là HOF và dùng loop**: HOF là vì nhận Predicate làm đối số; loop là chi tiết triển khai duyệt. Nếu Predicate là object tuân theo một interface chiến lược, còn có thể nói nó thực thi một Strategy theo nghĩa rộng. Không nên bắt buộc gán chỉ một nhãn.

**Bài 2.** Predicate<Customer> có tên thường gọn, dễ hợp thành:

~~~java
java.util.function.Predicate<Customer> qualifies =
    customer -> customer.getPoints() >= minimum;
~~~

Đây là phác thảo với Customer/minimum từ ứng dụng. Nếu chỉ có một nơi dùng và chưa cần mở rộng, một hàm cụ thể với điều kiện trực tiếp cũng đủ. Nếu điều kiện phát triển thành một chính sách có id/version, nhiều phép tính và cần audit, **Strategy object hoặc policy-as-data** trở nên hợp lý hơn.

**Bài 3.** Strategy object thường phù hợp vì mỗi hãng có **nhiều thao tác phải nhất quán**, metadata carrierId và config version. Có thể thiết kế ShippingPolicy với supportsCountry, validateAddress, quote và id. Tuy nhiên, việc chọn implementation không nên làm lộ secrets/gateway vào pure core; adapter ngoài có thể quản lý network/lifecycle.

**Bài 4.** Một vòng for với các accumulator count/sum/max cục bộ rất rõ; trả một Stats bất biến. Cần quy ước khi không có giá trị dương (ví dụ OptionalInt max). Một collector cũng hợp lý nếu muốn hợp thành/parallel, nhưng phải viết supplier/accumulator/combiner hợp đồng đúng, quản lý overflow và test. **Không mặc định nhiều accumulator buộc phải dùng Strategy.**

**Bài 5.** Có thể coi hàm là pure về mặt quan sát nếu đầu vào không đổi trong lúc xử lý và không có hiệu ứng ngoài. Biến sum cục bộ không tự làm nó impure. Nếu mảng đầu vào bị thread khác sửa đồng thời hoặc hàm gọi I/O, cần quản lý ownership/snapshot hoặc thay ranh giới.

**Bài 6.** Callback không pure vì tăng counter; AtomicInteger giúp increment nguyên tử khi nhiều thread nhưng không loại bỏ side effect. Nó không bảo đảm số lần callback có ý nghĩa nghiệp vụ trong pipeline có lazy/short-circuit hoặc retry; không tự bảo đảm kết quả của callback là deterministic nếu điều kiện cũng đọc state ngoài.

**Bài 7.** Có. Functional interface có thể được thể hiện bằng lambda:

~~~java
@FunctionalInterface
interface Calculator {
    long calculate(long amount);
}

Calculator doubleAmount =
    x -> Math.multiplyExact(x, 2L);
~~~

Nó có thể được nhìn như **behavior abstraction** của Strategy pattern ở mức một phương thức. Hàm nhận Calculator là HOF theo nghĩa nhận một hàm/callable. Việc interface tên Calculator có biến mọi nơi gọi trở thành HOF hay không phụ thuộc vào cách API nhận/trả function values, không phải chỉ annotation.

**Bài 8.** Predicate.and ở Java có short-circuit và đánh giá **hasText trước**. Nếu text null, hasText false nên startsWithVIP không chạy. Đổi thứ tự khiến startsWithVIP gọi startsWith trên null và có thể ném NullPointerException. Khi hợp thành predicate, thứ tự **có thể quan trọng**.

**Bài 9.** Không. Khác biệt bao gồm **cấu trúc int[] vs List<Integer>**, boxing, allocation lúc dựng List và traversal. Để so overhead của Java Stream, dùng **cùng nguồn int[]** với for và Arrays.stream(int[]), giữ một thuật toán. Để so Predicate vs Strategy, giữ cùng vòng lặp và chỉ đổi callback method, đo bằng JMH sau warm-up.

**Bài 10.** Nếu đọc config mỗi dòng, giá của cùng request có thể dùng **nhiều phiên bản thuế khác nhau**. Shell xác thực tenant, nạp policy snapshot có version/effective time và truyền vào pure core. Một lambda capture rate kiểu primitive đã chốt hoặc Strategy object chứa immutable rate đều có thể dùng; quyết định phụ thuộc nhu cầu policy ID, nhiều thao tác và cách quản lý config.

**Bài 11.** Vòng for fail-fast **không đáp ứng** yêu cầu báo mọi lỗi. Có thể dùng một vòng for với List<ValidationError> cục bộ để gom lỗi, hoặc một mô hình Validation/Applicative tích lũy lỗi khi kết hợp các kiểm tra độc lập. Không được chuyển lỗi thành exception rồi dừng ngay nếu hợp đồng cần toàn bộ lỗi.

**Bài 12.** Đề nghị đơn giản hóa thành hàm tính cụ thể; nếu chỉ khác một tỷ lệ, truyền rate hoặc immutable policy data. Ghi lại những biến thể có thật trước khi tạo Strategy hierarchy. Không có yêu cầu runtime selection/metadata/lifecycle thì 12 class và factory nhiều khả năng làm tăng chi phí mà không có lợi ích rõ.

**Bài 13.** calls++ không nguyên tử nếu nhiều thread cùng dùng một singleton: có thể mất lượt tăng, data race, test phụ thuộc thứ tự, metric sai. Thay bằng metric adapter/decorator hoặc ghi ở shell có hợp đồng thread safety; phần quyết định chính sách không cần biết bộ đếm. Dùng AtomicInteger vẫn giữ side effect và có thể gây contention.

**Bài 14.** Strategy object chứa **maxAttempts/backoff/error policy** và nhiều method liên quan thường rõ hơn một Supplier<Long> chỉ trả delay. Shell/orchestrator mới chịu trách nhiệm **sleep/scheduling, gọi HTTP, timeout, cancellation, idempotency và quyết định đã retry đủ hay chưa**. Strategy có thể thuần túy khi chỉ tính shouldRetry/delay từ input.

**Bài 15.** LinkedList.get(i) thường O(n) theo mỗi lần truy cập, nên vòng lặp theo chỉ số có thể thành O(n²). Stream hoặc **for-each/Iterator** duyệt tuần tự tránh vấn đề đó. Nguyên nhân chính là **data access algorithm**, không phải “Stream vốn nhanh hơn for”.

**Bài 16.** Không. Closure đọc AtomicLong tiến triển, nên mỗi phần tử có thể được đánh giá theo một ngưỡng khác. Trước khi duyệt, đọc **long thresholdSnapshot = threshold.get()**, rồi capture biến primitive bất biến trong Predicate. Khi cần nhất quán theo request, snapshot phải được lấy đúng ranh giới và lưu policy version nếu có yêu cầu audit.

**Bài 17.** Phải chỉ rõ **đơn vị tiền, thứ tự áp dụng, rounding, overflow, currency, điều kiện áp dụng và các lỗi**. compose/andThen thể hiện thứ tự nhưng không tự biết luật nghiệp vụ. Nếu ba bước là một **chính sách có nhiều thao tác/metadata**, Strategy object hoặc policy-as-data + pure functions có thể giúp kiểm soát toàn bộ chính sách. Không hoán đổi tax/discount tùy ý.

**Bài 18.** Nested Stream và nested loop cùng có thể O(n × m) khi dò mọi Customer cho từng Order. Tạo Map<CustomerId,Customer> một lần rồi lookup theo ID có expected O(n+m) với hash phù hợp; đổi lại bộ nhớ cho Map và trách nhiệm xử lý duplicate key. Đây là tối ưu **thuật toán/cấu trúc dữ liệu**, thường đáng ưu tiên hơn thay cú pháp.

**Bài 19.** Shell tải ExchangeRateSnapshot qua HTTP với timeout/retry, lấy một Instant ở Clock, chọn policy đã validate và lưu audit có kiểm soát. Pure core nhận Order, RateSnapshot, thời điểm và PricingPolicy, trả Quote hoặc Result. Nếu cần Strategy, implementation nên dùng snapshot bất biến; không thực hiện network trực tiếp trong phép quyết định nếu yêu cầu tính toán có thể tái hiện.

**Bài 20.** Không cần thay toàn bộ Stream bằng for khi chưa có hotspot. Nếu database/network chiếm 95% request, tối ưu vài phần trăm CPU ở 5% còn lại có thể chỉ giảm một phần nhỏ latency. Đo profiler/end-to-end, kiểm tra allocation/GC và microbenchmark nếu traversal thật sự đáng kể. Ưu tiên code rõ, đúng và dễ test khi khác biệt không có ý nghĩa.

**Bài 21.** Một vòng lặp với **trạng thái cục bộ được quản lý rõ** có thể dễ debug khi parser có escape, quote, vị trí lỗi và nhiều điều kiện thứ tự. Parser combinators/HOF trở nên đáng thử nếu ngữ pháp lớn, cần hợp thành rule, backtracking có kiểm soát, thông báo lỗi tốt hoặc muốn tái sử dụng thành phần. Cần đo độ phức tạp/hiệu năng và test grammar thực.

**Bài 22.** Shell đọc policy snapshot cho market/tenant đã xác thực và thời điểm có hiệu lực, gắn id/version, sau đó truyền immutable PolicyData hoặc Strategy bất biến vào core. **Không bắt buộc ba class** nếu các chương trình chỉ khác dữ liệu; có thể dùng một tập rule data và một pure evaluation function. Khi từng chương trình có thuật toán/giao thức riêng, Strategy object có thể hợp lý.

**Bài 23.** Với dữ liệu hợp lệ không âm và không overflow:

1. Tổng của danh sách rỗng là 0.
2. Thêm một dòng inactive không đổi tổng.
3. Tăng ngưỡng không làm tổng tăng.
4. Đổi thứ tự Line không đổi tổng.
5. Thêm một dòng active có amount đạt ngưỡng làm tổng tăng đúng amount.
6. Ba cách cài đặt phải cho kết quả tương đương với cùng policy.

Đây là các thuộc tính có điều kiện; callback/strategy phải thuần túy và nguồn phải ổn định. Không khẳng định tính giao hoán khi phép tính chứa rounding/state/side effects.

**Bài 24.** Một quyết định có thể lập luận như sau:

> Dùng **ShippingPolicy interface** cho từng hãng vì có nhiều phép toán và cần carrierId, policyVersion, cấu hình bất biến; không đưa network client trực tiếp vào pure pricing rule. Shell tải order/tenant/policy snapshot từ database hoặc gateway, kiểm tra quyền và xác thực dữ liệu. Core nhận immutable Order và policy, dùng một vòng for rõ ràng để tổng hợp các dòng và gọi các pure method của policy; không cần ép mọi bước thành Stream. Test contract cho mọi carrier, unit test giá trị và rounding, integration test gateway/DB/timeout; dùng JMH cho hot path và load test p99 khi concurrency đại diện. Chỉ tối ưu hoặc chuyển traversal sau khi profiling chỉ ra nút thắt.

Điều quan trọng là đề xuất **nêu đầy đủ những ranh giới và bằng chứng cần xác minh**. Một đáp án “Strategy luôn tốt nhất vì mở rộng được” mà không xét dữ liệu, I/O, version và p99 chưa giải được bài toán thiết kế.

## 19. Tổng kết: lựa chọn theo biến thiên và ràng buộc

### 19.1. Quy trình quyết định trong một dự án

~~~mermaid
flowchart TD
    A["Một phép xử lý / quy tắc cần thiết kế"] --> B{"Có hành vi thay đổi?"}
    B -->|"Không hoặc rất ít"| C["Hàm cụ thể / loop rõ"]
    B -->|"Có"| D{"Chỉ một phép toán nhỏ?"}
    D -->|"Có"| E["HOF: Predicate / Function / Comparator"]
    D -->|"Không"| F["Strategy object hoặc Policy-as-data"]
    C --> G{"Cách duyệt phức tạp hoặc hotspot?"}
    E --> G
    F --> G
    G -->|"Có"| H["Chọn for / Iterator / Stream theo semantics"]
    G -->|"Chưa"| I["Ưu tiên dễ hiểu, test được"]
    H --> J["Test đúng + JMH / load test nếu cần"]
    I --> J
    J --> K["Ghi nhận tradeoffs và review"]
~~~

### 19.2. Checklist khi review code

| Câu hỏi | Điều muốn xác minh |
| --- | --- |
| Có nhiều policy/algorithm thật không? | Tránh tạo abstraction không có biến thể |
| Sự biến thiên nằm ở đâu? | Hành vi hay cách duyệt dữ liệu |
| Một callback đủ diễn đạt nghiệp vụ không? | Nếu đủ, HOF có thể đơn giản |
| Policy có ID/version/multiple methods không? | Khi đó Strategy hoặc policy-as-data có thể đáng dùng |
| Vòng lặp có làm nhiều trách nhiệm không? | Trích xuất pure rules và giữ traversal rõ |
| Có side effects ẩn trong callback/Strategy không? | Đưa I/O tới boundary |
| Input có immutable snapshot và validation không? | Giúp deterministic và thread safety |
| Cần fail-fast hay accumulate errors? | Chọn semantics trước cú pháp |
| Có stateful operations hoặc early exit không? | Không tùy tiện đổi algorithm |
| Có chia sẻ mutable state dưới đồng thời không? | Kiểm tra race, ownership và lifecycle |
| Test có so kết quả của các lựa chọn không? | Bảo đảm equivalence |
| Đã đo hiệu năng thật chưa? | Không khẳng định về tốc độ khi không có bằng chứng |
| Chi phí trừu tượng có xứng đáng không? | Độ dễ đọc, sửa, debug và onboarding |

### 19.3. Nhớ ba câu hỏi ngắn

- **HOF:** “Tôi chỉ cần truyền một hành vi có thể thay đổi?”
- **Strategy object:** “Tôi cần mô hình hóa một chính sách có danh tính, cấu hình hoặc nhiều thao tác liên quan?”
- **Vòng lặp:** “Tôi cần biểu diễn quá trình duyệt và trạng thái tích lũy cục bộ như thế nào để đúng, rõ và đủ nhanh?”

Ba câu hỏi đó có thể cùng nhận đáp án **có** trong một hệ thống. Ví dụ một vòng for gọi một Strategy được cài bằng functional interface; hoặc một HOF dùng vòng lặp bên trong.

### 19.4. Kết luận

**Hàm bậc cao, đối tượng chiến lược và vòng lặp không phải ba mức trưởng thành của thiết kế phần mềm.** HOF có lợi khi hành vi nhỏ và dễ hợp thành; Strategy object có lợi khi chính sách mang ý nghĩa miền, có cấu hình, danh tính và nhiều phép toán; vòng lặp có lợi khi quá trình duyệt, dừng sớm hoặc tích lũy tuần tự cần được trình bày trực tiếp. Chúng có thể kết hợp mà không phá tinh thần lập trình hàm.

Một thiết kế tốt vẫn phải giữ **quy tắc nghiệp vụ đúng, dữ liệu đủ rõ, tác dụng phụ có ranh giới, lỗi có hợp đồng, kiểm thử dễ tái hiện và hiệu năng dựa trên đo lường**. Hãy chọn trừu tượng vừa đủ để làm rõ **điều thật sự biến thiên**, rồi chọn cách triển khai đơn giản nhất bảo vệ được các invariant đó.
