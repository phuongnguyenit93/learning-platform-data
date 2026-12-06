# Devirtualization và tối ưu lời gọi dựa trên kiểu đã quan sát

Trong Java, một lời gọi instance method qua class hoặc interface thường được dispatch động: implementation thực tế được chọn dựa trên class của object nhận lời gọi tại runtime. Cơ chế này giúp chương trình linh hoạt với polymorphism, nhưng nếu JVM phải tra cứu implementation ở mọi lần gọi thì có thể tạo thêm chi phí trên hot path và hạn chế các tối ưu hóa phía sau.

JIT compiler có thể dùng thông tin kiểu receiver đã quan sát để **devirtualize** lời gọi: xác định implementation có khả năng được gọi, biến lời gọi động thành lời gọi trực tiếp hoặc một đường gọi có kiểm tra điều kiện. Khi target đã rõ, compiler có thể inline thân method và tiếp tục tối ưu hóa biểu thức bên trong.

Đây là một tối ưu hóa dựa trên bằng chứng runtime và các giả định có kiểm soát. JVM vẫn phải bảo toàn ngữ nghĩa dispatch động của Java. Nếu kiểu receiver mới xuất hiện hoặc giả định về class hierarchy không còn đúng, runtime có thể đi theo nhánh dự phòng, vô hiệu hóa mã đã biên dịch hoặc deoptimize để quay lại một trạng thái thực thi an toàn.

Trong module JVM runtime, hiểu devirtualization giúp giải thích mối liên hệ giữa polymorphism, profiling, JIT, inlining và deoptimization. Nó cũng giúp tránh một kết luận sai phổ biến: dùng interface hoặc nhiều implementation không tự động làm chương trình chậm; điều quan trọng là hình dạng của từng call site và những kiểu receiver thực tế đi qua đó.

## 1. Dispatch động trong Java

Xét interface và hai implementation:

~~~java
interface PricingPolicy {
    int price(int basePrice);
}

final class StandardPolicy implements PricingPolicy {
    @Override
    public int price(int basePrice) {
        return basePrice;
    }
}

final class DiscountPolicy implements PricingPolicy {
    @Override
    public int price(int basePrice) {
        return basePrice * 90 / 100;
    }
}

final class Checkout {
    static int calculate(PricingPolicy policy, int basePrice) {
        return policy.price(basePrice);
    }
}
~~~

Trong method calculate, biến policy có kiểu khai báo PricingPolicy. Khi chạy, object thực tế có thể là StandardPolicy hoặc DiscountPolicy. JVM phải gọi đúng implementation tương ứng với receiver.

Ví dụ:

~~~java
PricingPolicy policy = new StandardPolicy();
int first = Checkout.calculate(policy, 100);

policy = new DiscountPolicy();
int second = Checkout.calculate(policy, 100);
~~~

Cùng một method call trong calculate có thể nhận receiver thuộc các class khác nhau. Đây là polymorphism và dynamic dispatch.

Ở mức bytecode, lời gọi qua interface thường được biểu diễn bằng instruction invokeinterface. Lời gọi instance method qua class thường dùng invokevirtual. Hai instruction tham chiếu tới method thông qua constant pool; JVM và JIT xử lý việc xác định implementation phù hợp theo quy tắc của runtime.

### 1.1. Dispatch không có nghĩa mọi lời gọi đều phải tra cứu tốn kém

JVM có thể dùng các cấu trúc runtime như vtable, itable hoặc inline cache để hỗ trợ dispatch. Tên gọi và cách triển khai cụ thể phụ thuộc JVM.

Sau khi một call site được thực thi nhiều lần, runtime có thể nhận thấy receiver thường có cùng một class. Nếu chỉ có một implementation khả thi hoặc một kiểu receiver chiếm ưu thế, JIT có thể tạo đường gọi nhanh hơn.

Vì vậy, cần phân biệt:

- **Ngữ nghĩa Java:** implementation phải được chọn đúng theo receiver thực tế.
- **Cơ chế dispatch runtime:** cách JVM tìm target method.
- **Devirtualization:** tối ưu hóa giúp compiler biết target cụ thể trong một trường hợp hoặc một nhánh.
- **Inlining:** thay lời gọi method bằng phần thân method trong mã đã biên dịch.

Devirtualization và inlining có liên quan nhưng không phải cùng một thao tác.

## 2. Devirtualization là gì?

Devirtualization là quá trình compiler xác định target của một lời gọi vốn có ngữ nghĩa dispatch động, từ đó thay nó bằng lời gọi trực tiếp hoặc một cấu trúc có guard để giảm chi phí dispatch.

Giả sử một call site chỉ nhận StandardPolicy trong workload đã quan sát. JIT có thể tạo logic tương đương về mặt ý tưởng:

~~~java
if (policy.getClass() == StandardPolicy.class) {
    // Gọi trực tiếp implementation đã biết.
    return standardPolicyPrice(policy, basePrice);
} else {
    // Đường dự phòng vẫn giữ đúng ngữ nghĩa dispatch động.
    return policy.price(basePrice);
}
~~~

Đây là pseudocode giải thích ý tưởng, không phải mã nguồn mà HotSpot sinh ra. Mã máy thực tế có thể dùng kiểm tra class pointer, nhánh có điều kiện, uncommon trap hoặc một cơ chế khác.

Nếu guard thành công thường xuyên, hot path tránh được một phần công việc dispatch. Nếu compiler inline luôn phần thân StandardPolicy.price, nó còn có thể loại bỏ cả lời gọi method và tối ưu tiếp phép tính.

### 2.1. Devirtualization không phá vỡ polymorphism

JVM không được phép giả định receiver luôn là StandardPolicy nếu chương trình có thể truyền DiscountPolicy hợp lệ vào cùng call site.

Một tối ưu hóa đúng phải có một trong các cơ sở:

- Target được xác định chắc chắn từ ngữ nghĩa và cấu trúc class, ví dụ method không thể bị override.
- Class hierarchy hiện tại cho phép xác định target duy nhất, kèm dependency để runtime biết khi giả định thay đổi.
- Profile cho thấy một hoặc một số kiểu receiver phổ biến, và mã đã biên dịch có guard hoặc đường fallback bảo toàn hành vi khi receiver khác xuất hiện.

Do đó, devirtualization có thể là tối ưu hóa tĩnh dựa trên cấu trúc class hoặc tối ưu hóa suy đoán dựa trên profile runtime.

### 2.2. Devirtualization có thể xảy ra mà không inline

Compiler có thể xác định target cụ thể nhưng vẫn giữ lời gọi trực tiếp. Điều này xảy ra khi thân method quá lớn, không phù hợp với budget inlining, có cấu trúc phức tạp hoặc không đem lại lợi ích khi inline.

Ngược lại, khi target đã được xác định, inlining thường trở nên dễ dàng hơn vì compiler có thể nhìn thấy thân method và tối ưu xuyên qua ranh giới lời gọi.

## 3. Những trường hợp lời gọi có thể được xác định trực tiếp

Một số lời gọi không cần suy đoán receiver để xác định implementation.

| Trường hợp | Cơ sở xác định target |
|---|---|
| static method | Target gắn với class/interface được gọi; không có receiver instance |
| private method | Không thể bị override để tạo dynamic dispatch thông thường |
| final method | Subclass không thể override method đó |
| final class | Không có subclass để thay đổi implementation kế thừa |
| constructor | Được gọi theo quy tắc khởi tạo, thường qua invokespecial |
| lời gọi super | Chọn implementation theo quy tắc invokespecial |
| receiver có exact type được compiler chứng minh | Target có thể được xác định từ kiểu receiver cụ thể |

Ví dụ:

~~~java
final class TaxCalculator {
    static int defaultRate() {
        return 10;
    }

    private int internalRate() {
        return 10;
    }

    final int rate() {
        return internalRate();
    }
}
~~~

Các lời gọi static, private hoặc final không cần profile receiver để biết target theo cùng cách một lời gọi virtual thông thường cần. Tuy vậy, compiler vẫn có thể thực hiện các bước tối ưu hóa khác dựa trên profile và ngữ cảnh.

Không nên thêm final vào mọi class hoặc method chỉ để mong JIT nhanh hơn. Cần cân nhắc thiết kế mở rộng, API contract, khả năng test và lợi ích thực tế đã đo được.

## 4. Kiểu receiver tại một call site

JIT không chỉ quan tâm một method có bao nhiêu implementation trong toàn ứng dụng. Nó quan tâm những class receiver nào thực sự xuất hiện tại từng vị trí gọi.

Trong ví dụ Checkout.calculate, call site là dòng:

~~~java
policy.price(basePrice);
~~~

Nếu các lần gọi calculate đều truyền StandardPolicy, call site này có profile đơn hình. Nếu chỉ nhận StandardPolicy và DiscountPolicy, nó có hai kiểu receiver thường gặp. Nếu nhiều implementation khác nhau đi qua cùng call site, profile trở nên đa hình hơn.

Các thuật ngữ thường dùng:

| Dạng call site | Ý nghĩa |
|---|---|
| Monomorphic | Một kiểu receiver được quan sát hoặc chiếm ưu thế rõ rệt |
| Bimorphic | Hai kiểu receiver thường gặp |
| Polymorphic | Nhiều kiểu receiver khác nhau |
| Megamorphic | Số kiểu receiver/target đa dạng tới mức chiến lược tối ưu hữu hạn không còn phù hợp hoặc ít có lợi |

Các thuật ngữ này mô tả hình dạng profile và cách tối ưu thường gặp. Không có một ngưỡng số class cố định áp dụng cho mọi JVM, compiler và phiên bản. HotSpot có giới hạn profile và chính sách riêng.

### 4.1. Monomorphic call site

Ví dụ workload chỉ sử dụng StandardPolicy:

~~~java
static long runStandard(int iterations) {
    PricingPolicy policy = new StandardPolicy();
    long total = 0;

    for (int i = 0; i < iterations; i++) {
        total += Checkout.calculate(policy, i);
    }

    return total;
}
~~~

Nếu call site bên trong calculate chỉ thấy StandardPolicy trong giai đoạn profiling, JIT có thể dự đoán target này. Một guard kiểm tra receiver có đúng class đã quan sát không; nếu đúng, compiler có thể dùng đường gọi trực tiếp hoặc inline phần thân method.

Nếu call site không bao giờ nhận class khác trong thực tế, guard thường xuyên thành công. Tuy nhiên, việc biến policy thành một biến cụ thể trong một benchmark đơn giản cũng có thể cho compiler nhiều thông tin tĩnh hơn production. Khi benchmark, cần thiết kế để đo đúng câu hỏi muốn trả lời.

### 4.2. Bimorphic call site

Giả sử cùng một call site nhận hai implementation:

~~~java
static long runTwoPolicies(int iterations) {
    PricingPolicy standard = new StandardPolicy();
    PricingPolicy discount = new DiscountPolicy();
    long total = 0;

    for (int i = 0; i < iterations; i++) {
        PricingPolicy policy = (i & 1) == 0 ? standard : discount;
        total += Checkout.calculate(policy, i);
    }

    return total;
}
~~~

JIT có thể tạo hai nhánh guard, mỗi nhánh gọi trực tiếp hoặc inline một target tương ứng. Nếu hai kiểu receiver chiếm phần lớn lượt gọi, cách này vẫn có thể hiệu quả.

Tối ưu bimorphic phụ thuộc compiler và profile. Không phải mọi JVM đều tạo đúng hai guard hoặc luôn inline cả hai implementation.

### 4.3. Polymorphic và megamorphic call site

Một call site có thể nhận nhiều implementation:

~~~java
static int apply(PricingPolicy policy, int value) {
    return policy.price(value);
}
~~~

Nếu nhiều plugin hoặc module truyền các class khác nhau vào apply, profile có thể trở nên đa hình hoặc megamorphic. Khi đó, một hoặc hai guard không còn bao phủ phần lớn receiver.

Compiler có thể:

- Giữ một lời gọi dispatch tổng quát.
- Tối ưu một số receiver phổ biến và để phần còn lại đi theo fallback.
- Không inline call site vì chi phí code expansion không đáng.
- Dựa vào cấu trúc class hierarchy nếu nhiều receiver kế thừa cùng một implementation.

Điểm cuối rất quan trọng: nhiều receiver class không nhất thiết đồng nghĩa nhiều target method. Nếu nhiều subclass không override method và đều kế thừa cùng implementation, compiler có thể vẫn xác định được một target hữu ích.

## 5. Type profile và inline cache

HotSpot có thể thu thập thông tin kiểu receiver tại bytecode call site trong quá trình thực thi. Thông tin profiling này giúp compiler đánh giá kiểu nào thường xuất hiện và chọn tối ưu hóa phù hợp.

Hai khái niệm thường được nhắc cùng nhau là **type profile** và **inline cache**. Chúng liên quan nhưng không đồng nghĩa.

### 5.1. Type profile

Type profile là dữ liệu runtime về các kiểu receiver đã được quan sát tại một vị trí bytecode. Nó có thể bao gồm một số kiểu nổi bật và số liệu tần suất hoặc trạng thái liên quan.

JIT có thể dùng profile để:

- Xác định call site có tính monomorphic hoặc polymorphic.
- Chọn target method có khả năng được gọi thường xuyên.
- Quyết định có nên devirtualize hoặc inline hay không.
- Nhận biết giả định tối ưu hóa đã trở nên không phù hợp khi hành vi thay đổi.

Profile phản ánh những gì đã xảy ra trong giai đoạn quan sát. Nó không phải lời cam kết rằng tương lai chỉ có những kiểu đó.

### 5.2. Inline cache

Inline cache là một kỹ thuật runtime nhằm ghi nhớ thông tin dispatch tại call site, ví dụ receiver class và target method đã được liên kết. Ở mức khái niệm, trạng thái call site có thể tiến triển khi runtime quan sát receiver:

- Chưa có target được cache.
- Một target được quan sát và cache.
- Nhiều target được quan sát.
- Call site trở nên đa dạng và cần đường dispatch tổng quát hơn.

Cách HotSpot triển khai inline cache, trạng thái cache và mối quan hệ với compiled code là chi tiết nội bộ. Không nên đồng nhất mọi trạng thái inline cache với mọi loại type profile trong compiler.

### 5.3. Profile có phạm vi theo call site

Hai dòng code gọi cùng một method có thể có profile khác nhau:

~~~java
static int first(PricingPolicy policy, int value) {
    return policy.price(value);
}

static int second(PricingPolicy policy, int value) {
    return policy.price(value);
}
~~~

Nếu first chỉ nhận StandardPolicy còn second nhận nhiều implementation, JIT có thể tối ưu hai vị trí khác nhau. Không nên nhìn tổng số class implement PricingPolicy trong ứng dụng rồi kết luận mọi lời gọi đều megamorphic.

## 6. Devirtualization dựa trên Class Hierarchy Analysis

Ngoài profile runtime, compiler có thể dùng **Class Hierarchy Analysis (CHA)**. CHA xem xét class hierarchy hiện có để xác định một lời gọi virtual có thể có bao nhiêu implementation phù hợp.

Ví dụ:

~~~java
class BaseFormatter {
    String format(String input) {
        return "[" + input + "]";
    }
}
~~~

Nếu tại thời điểm biên dịch chỉ có BaseFormatter và không có subclass override format, compiler có thể suy ra target method duy nhất trong hierarchy hiện đang được biết.

Nếu một subclass mới được nạp sau đó và override format, giả định cũ có thể không còn đúng. HotSpot có thể ghi nhận dependency của compiled code vào class hierarchy. Khi class loading làm dependency mất hiệu lực, mã đã biên dịch liên quan có thể bị đánh dấu không còn phù hợp và runtime quay lại đường thực thi an toàn hoặc biên dịch lại.

### 6.1. CHA không phải bằng chứng rằng class sẽ không bao giờ thay đổi

Trong ứng dụng có dynamic class loading, plugin, application server hoặc instrumentation, class hierarchy có thể thay đổi trong vòng đời tiến trình.

Một tối ưu hóa dựa trên CHA cần có cơ chế quản lý dependency. Compiler không thể chỉ giả định “hiện chưa thấy subclass” rồi sử dụng direct call mãi mãi mà không xử lý class mới.

Việc class mới được nạp không nhất thiết làm mọi compiled method bị vô hiệu hóa. Chỉ các dependency bị ảnh hưởng mới cần được xử lý. Nếu class mới không thay đổi target của một call site, compiled code có thể vẫn hợp lệ.

### 6.2. Phân biệt CHA và profile-based devirtualization

| Đặc điểm | CHA | Type-profile speculation |
|---|---|---|
| Dựa trên | Class hierarchy hiện tại | Receiver type đã quan sát ở call site |
| Giả định | Tập target hiện tại đủ để xác định implementation | Một hoặc vài kiểu receiver thường xuất hiện |
| Cơ chế bảo vệ | Dependency vào hierarchy; invalidation khi giả định bị phá | Guard, fallback hoặc uncommon trap/deoptimization |
| Trường hợp hữu ích | Target duy nhất trong hierarchy đã biết | Call site thực tế thiên mạnh về một số receiver |
| Thay đổi runtime | Class loading có thể làm mất hiệu lực dependency | Receiver type mới có thể làm guard thất bại và cập nhật profile |

Compiler có thể kết hợp cả hai loại thông tin. Chi tiết thứ tự và cách chọn chiến lược phụ thuộc compiler.

## 7. Từ devirtualization tới inlining

Khi target method đã rõ, JIT có thể cân nhắc inline thân method vào caller.

Ví dụ:

~~~java
interface Multiplier {
    int apply(int value);
}

final class DoubleMultiplier implements Multiplier {
    @Override
    public int apply(int value) {
        return value * 2;
    }
}

static int transform(Multiplier multiplier, int value) {
    return multiplier.apply(value) + 1;
}
~~~

Nếu call site trong transform thường nhận DoubleMultiplier, compiler có thể tạo đường guarded và inline phép nhân:

~~~java
// Mô tả ý tưởng sau devirtualization và inlining.
if (multiplier.getClass() == DoubleMultiplier.class) {
    return value * 2 + 1;
}
return multiplier.apply(value) + 1;
~~~

Sau khi inline, compiler có thể nhìn thấy toàn bộ biểu thức và thực hiện các tối ưu hóa khác:

- Constant propagation nếu một giá trị đã biết.
- Constant folding cho biểu thức có thể tính trước.
- Dead-code elimination cho nhánh không thể xảy ra trong đường đã chọn.
- Range-check elimination khi có đủ bằng chứng.
- Escape analysis và scalar replacement nếu object không escape.
- Loại bỏ một số phép chuyển kiểu hoặc kiểm tra lặp lại.

Không phải mọi tối ưu hóa đều xảy ra trong mọi trường hợp. Inlining làm tăng kích thước mã và có thể khiến instruction cache hoặc compile time chịu thêm áp lực. Compiler có budget và heuristic để quyết định method nào đáng inline.

### 7.1. Vì sao method nhỏ thường dễ inline?

Method ngắn thường có chi phí code expansion thấp. Nếu call site nóng và target ổn định, inline có thể loại bỏ chi phí call/return và mở cơ hội tối ưu hóa xuyên method.

Method lớn, có nhiều nhánh, exception path hoặc call graph sâu có thể không được inline dù target đã xác định. Compiler cũng có thể inline một số nhánh receiver nhưng giữ fallback cho các kiểu khác.

### 7.2. Devirtualization không đảm bảo hiệu năng tốt hơn

Một direct call có thể giảm chi phí dispatch, nhưng tổng hiệu năng còn phụ thuộc:

- Method target có thực sự nóng không.
- Thân method có được inline không.
- Guard có thường xuyên thành công không.
- Call site có bị megamorphic không.
- Mã inline có làm tăng code size hoặc register pressure không.
- Workload bị giới hạn bởi CPU, memory, lock hay I/O.

Vì vậy, devirtualization là một cơ hội tối ưu hóa, không phải mục tiêu cần ép buộc ở mọi call site.

## 8. Guard, fallback và uncommon trap

Profile-based devirtualization dựa trên một giả định. Ví dụ compiler quan sát thấy StandardPolicy là receiver duy nhất tại call site. Để giữ đúng semantics, compiled code phải xử lý trường hợp receiver khác xuất hiện.

Có thể dùng guard:

~~~text
if receiverClass == StandardPolicy:
    chạy đường đã tối ưu
else:
    gọi dispatch tổng quát hoặc chuyển sang runtime xử lý
~~~

Một số tình huống có thể dùng uncommon trap: khi guard thất bại ở một nhánh được dự đoán rất hiếm, compiled code chuyển về cơ chế deoptimization để JVM tái dựng trạng thái thực thi và tiếp tục bằng interpreter hoặc một phiên bản code phù hợp hơn.

Không phải mọi guard failure đều bắt buộc deoptimize toàn method. Compiler có thể sinh fallback call hoặc một nhánh riêng cho target khác. Cách xử lý cụ thể tùy loại tối ưu hóa và implementation.

### 8.1. Ví dụ profile thay đổi

Giả sử lúc warmup, call site chỉ nhận StandardPolicy. Sau vài phút, một feature flag bật DiscountPolicy:

~~~java
PricingPolicy policy = featureEnabled
        ? new DiscountPolicy()
        : new StandardPolicy();

int result = Checkout.calculate(policy, amount);
~~~

Nếu compiled code chỉ tối ưu mạnh cho StandardPolicy, lần đầu nhận DiscountPolicy có thể làm guard thất bại. JVM vẫn phải gọi đúng DiscountPolicy.price.

Sau đó runtime có thể:

1. Ghi nhận receiver mới vào profile.
2. Deoptimize đường code dựa trên giả định cũ nếu cần.
3. Tiếp tục thực thi trong interpreter hoặc một đường fallback.
4. Biên dịch lại với profile đa hình hơn hoặc chiến lược tổng quát hơn.

Một lần deoptimization do kiểu mới xuất hiện có thể là hành vi bình thường. Điều cần quan tâm là deoptimization có lặp lại liên tục và gây chi phí đáng kể hay không.

### 8.2. Deoptimization bảo toàn trạng thái chương trình

Khi deoptimize, JVM phải tái dựng trạng thái logic cần thiết để tiếp tục thực thi đúng: method frame, local variable, operand stack và vị trí bytecode tương ứng. Nếu method đã inline, runtime có thể tái dựng các frame logic của những method được inline.

Đây là một lý do compiler lưu metadata phục vụ deoptimization trong quá trình tạo mã máy. Mã đã tối ưu có thể không giữ từng local variable ở một vị trí stack đơn giản; một số giá trị có thể nằm trong register hoặc đã được constant-fold. Runtime cần metadata để khôi phục trạng thái hợp lệ.

Deoptimization không có nghĩa dữ liệu nghiệp vụ bị mất hoặc chương trình phải khởi động lại. Nó là cơ chế chuyển từ mã tối ưu dựa trên giả định sang trạng thái thực thi tổng quát hơn.

## 9. Những yếu tố làm profile thay đổi

Một call site có thể chuyển từ monomorphic sang polymorphic theo thời gian. Các nguyên nhân thường gặp:

- Một feature flag bật implementation mới.
- Traffic thay đổi theo tenant, region hoặc loại request.
- Plugin được nạp động.
- Một lớp proxy hoặc decorator xuất hiện trong production.
- Framework thay đổi object implementation giữa startup và steady state.
- Class loader khác nhau định nghĩa các class có cùng binary name.

### 9.1. Class identity bao gồm defining class loader

Trong Java, hai class có cùng tên đầy đủ nhưng được định nghĩa bởi hai class loader khác nhau là hai kiểu runtime khác nhau.

Ví dụ, hai plugin có thể cùng định nghĩa:

~~~text
com.example.PluginPolicy
~~~

nhưng mỗi plugin loader nạp một định nghĩa riêng. Receiver profile có thể nhìn thấy các class runtime khác nhau dù tên class hiển thị giống nhau.

Khi điều tra profile trong ứng dụng plugin hoặc application server, cần xem class loader identity chứ không chỉ binary class name. Class loader leak và dynamic reload cũng có thể làm thay đổi tập receiver quan sát được.

### 9.2. Proxy và decorator

Framework dependency injection, ORM, AOP hoặc RPC có thể tạo proxy class thay cho implementation trực tiếp. Một call site tưởng như chỉ gọi một service implementation có thể nhận proxy, subclass proxy hoặc nhiều dạng wrapper.

Điều này không có nghĩa proxy luôn gây megamorphic dispatch. Nếu cùng một proxy class được dùng ổn định, call site vẫn có thể monomorphic. Cần quan sát receiver thực tế tại đúng call site.

## 10. Kiểm tra bytecode và mã nguồn

Trước khi xem JIT log, hãy xác định bytecode có lời gọi virtual/interface ở đâu.

Biên dịch class:

~~~shell
javac -g -d out src/com/example/Checkout.java
~~~

Đọc bytecode:

~~~shell
javap -classpath out -c -p -v com.example.Checkout
~~~

Tìm các instruction:

| Instruction | Ý nghĩa khái quát |
|---|---|
| invokevirtual | Lời gọi instance method theo dispatch class |
| invokeinterface | Lời gọi method qua interface |
| invokespecial | Constructor, private method hoặc lời gọi superclass đặc biệt |
| invokestatic | Lời gọi static method |

Nếu bytecode chứa invokeinterface hoặc invokevirtual, điều đó cho biết source-level call có ngữ nghĩa dispatch tương ứng. Nó không cho biết JIT cuối cùng sẽ dùng direct call, guard hay inline trong mã máy.

Bytecode class file và mã máy JIT là hai lớp khác nhau. javap giúp hiểu điểm gọi ban đầu; để quan sát quyết định tối ưu hóa cần dùng compilation log, JFR hoặc công cụ phân tích mã máy phù hợp.

## 11. Quan sát quyết định devirtualization và inlining trong HotSpot

HotSpot cung cấp một số công cụ chẩn đoán có thể giúp hiểu compiler đã làm gì. Các tùy chọn này có thể tạo output lớn và một số là diagnostic/internal option; nên dùng có giới hạn trong môi trường thử nghiệm hoặc cửa sổ điều tra.

### 11.1. PrintCompilation

~~~shell
java -XX:+PrintCompilation -jar service.jar
~~~

Output cho biết method được biên dịch, compile id, tier và một số trạng thái compilation. Nó giúp xác định method đã được biên dịch hay chưa, có chuyển tier hoặc biên dịch lại không.

PrintCompilation thường không giải thích đầy đủ vì sao một call site được devirtualize hoặc inline. Cần kết hợp với thông tin inlining.

### 11.2. PrintInlining

~~~shell
java -XX:+UnlockDiagnosticVMOptions -XX:+PrintInlining -jar service.jar
~~~

PrintInlining có thể hiển thị các quyết định inline, ví dụ target method được inline, bị từ chối do quá lớn hoặc không đủ điều kiện. Tùy phiên bản, output có thể kèm thông tin kiểu receiver hoặc lý do compiler chọn/không chọn một đường inline.

Không nên phụ thuộc vào chuỗi output cố định giữa các phiên bản JDK. Hãy đọc cùng JDK vendor/version đang chạy production.

### 11.3. LogCompilation và JITWatch

HotSpot có thể ghi log biên dịch chi tiết hơn:

~~~shell
java -XX:+UnlockDiagnosticVMOptions -XX:+LogCompilation -XX:LogFile=jit.xml -jar service.jar
~~~

File log có thể chứa thông tin compilation, inlining, dependency, uncommon trap và deoptimization tùy runtime. JITWatch là một công cụ có thể phân tích HotSpot compilation log để giúp xem call tree, inline decisions và mối liên hệ với source.

Log có thể lớn và việc bật logging có overhead. Hãy dùng trên workload tái hiện được, giới hạn thời gian và bảo vệ file log vì nó có thể chứa tên class, method hoặc thông tin triển khai nội bộ.

### 11.4. JFR và deoptimization

Java Flight Recorder có thể ghi các sự kiện compilation và deoptimization tùy JDK cùng recording settings. Có thể bắt đầu recording:

~~~shell
jcmd <pid> JFR.start name=jit-profile settings=profile duration=120s filename=jit-profile.jfr
~~~

Sau khi hoàn tất:

~~~shell
jfr summary jit-profile.jfr
jfr metadata jit-profile.jfr
~~~

Kiểm tra event có trong recording, chẳng hạn jdk.Compilation, jdk.CompilerPhase, jdk.CompilerInlining hoặc jdk.Deoptimization nếu JDK cung cấp và cấu hình đã bật. Không phải mọi profile mặc định đều ghi đầy đủ mọi chi tiết compiler.

JFR hữu ích để đặt sự kiện compilation/deoptimization vào dòng thời gian cùng CPU load, execution samples, GC và các sự kiện runtime khác. Tuy nhiên, một event deoptimization riêng lẻ chưa chứng minh nó gây ra latency đáng kể.

## 12. Diễn giải deoptimization trong log

Một số log HotSpot có thể cho thấy compiled method bị đánh dấu không còn phù hợp hoặc một uncommon trap xảy ra. Từ đó cần phân biệt các tình huống:

- **Recompile bình thường:** method được biên dịch ở tier cao hơn hoặc với profile mới.
- **Guard failure:** receiver hoặc điều kiện runtime không còn khớp giả định tối ưu.
- **CHA dependency invalidation:** class hierarchy thay đổi làm một giả định target duy nhất không còn đúng.
- **Uncommon trap:** đường hiếm xảy ra, runtime chuyển khỏi compiled code để xử lý an toàn.
- **Code cache pressure:** vấn đề lưu trữ mã máy có thể ảnh hưởng compilation, nhưng không phải bản thân devirtualization.

Các log message và trạng thái cụ thể phụ thuộc HotSpot version. Không nên suy ra mọi dòng “made not entrant” đều do receiver type thay đổi; có nhiều nguyên nhân khiến một compiled method không còn được dùng cho lời gọi mới.

### 12.1. Deoptimization thường xuyên có thể gây tốn CPU

Nếu profile dao động mạnh, JVM có thể biên dịch theo một giả định, rồi deoptimize khi workload đổi, sau đó biên dịch lại theo profile mới. Chu trình này tạo thêm chi phí compiler và có thể ảnh hưởng latency.

Ví dụ:

1. Warmup chỉ dùng implementation A.
2. JIT inline A dựa trên profile monomorphic.
3. Traffic chuyển sang implementation B.
4. Guard thất bại hoặc dependency bị vô hiệu hóa.
5. Runtime deoptimize và ghi nhận B.
6. Compiler tạo phiên bản phù hợp hơn.
7. Traffic lại quay về A hoặc thêm implementation C.

Nếu thay đổi kiểu receiver liên tục, compiled code khó ổn định. Hãy xác định nguyên nhân ở workload hoặc lifecycle object trước khi điều chỉnh cờ compiler.

## 13. Tối ưu thiết kế call site

Nếu một call site thật sự trở thành bottleneck do receiver đa dạng, có một số lựa chọn thiết kế. Không phải lựa chọn nào cũng phù hợp; cần dựa trên semantics và profiling.

### 13.1. Giữ call site chuyên biệt khi nghiệp vụ cho phép

Nếu hai luồng nghiệp vụ có tập implementation khác nhau rõ ràng, có thể tách method để mỗi call site có profile ổn định hơn:

~~~java
static int calculateStandard(StandardPolicy policy, int value) {
    return policy.price(value);
}

static int calculateDiscount(DiscountPolicy policy, int value) {
    return policy.price(value);
}
~~~

Tuy nhiên, cách này làm API cụ thể hơn và có thể giảm tính mở rộng. Chỉ nên làm khi hai luồng thực sự khác nhau về hợp đồng nghiệp vụ và profiling cho thấy call site chung là vấn đề.

### 13.2. Giữ abstraction nếu nó thể hiện đúng mô hình miền

Interface và polymorphism thường là lựa chọn thiết kế tốt. HotSpot có khả năng tối ưu nhiều call site monomorphic hoặc bimorphic. Không nên thay interface bằng switch trên class name hoặc instanceof chỉ vì nghĩ virtual call luôn chậm.

Một switch thủ công có thể làm code khó mở rộng, tạo nhánh lớn và không chắc nhanh hơn dispatch mà JIT đã tối ưu.

### 13.3. Tránh tạo nhiều wrapper class không cần thiết trên hot path

Proxy, decorator hoặc adapter có thể hữu ích về kiến trúc. Nhưng nếu một call site nhận nhiều lớp wrapper khác nhau liên tục, profile có thể phức tạp hơn. Hãy kiểm tra xem có thể tái sử dụng một implementation ổn định hoặc đặt ranh giới wrapper ở ngoài hot loop hay không.

Không loại bỏ proxy chỉ để tối ưu giả định. Proxy có thể mang theo transaction, security, tracing hoặc semantics cần thiết. Nếu overhead đáng kể, hãy đo chi phí từng lớp và chọn cách thay đổi có kiểm soát.

### 13.4. Dùng final khi đó là hợp đồng thiết kế

Final class hoặc method có thể giúp compiler chứng minh target không bị override. Nhưng final nên phản ánh chủ đích thiết kế: không cho phép mở rộng hoặc override. Không nên thêm final hàng loạt chỉ để ép devirtualization; profile-based và CHA đã cung cấp các cơ chế tối ưu khi phù hợp.

## 14. Benchmark devirtualization đúng cách

Một benchmark không cẩn thận có thể đo nhầm constant folding, dead-code elimination hoặc khác biệt dữ liệu thay vì chi phí dispatch.

Các nguyên tắc:

1. Dùng JMH thay cho vòng lặp đo thời gian tự viết.
2. Có warmup đủ dài để JIT thu thập profile và biên dịch.
3. Dùng nhiều fork để tránh phụ thuộc trạng thái compiler của một JVM duy nhất.
4. Đảm bảo kết quả được trả về hoặc tiêu thụ để tránh dead-code elimination.
5. Tạo monomorphic, bimorphic và polymorphic call site ở cùng cấu trúc workload.
6. Không để compiler biết trước toàn bộ receiver theo cách làm mất câu hỏi muốn đo.
7. Ghi JDK, CPU, collector, flags và phân phối receiver.
8. Đo cả throughput, latency và allocation nếu thân method có cấp phát.

Ví dụ khung JMH:

~~~java
@State(Scope.Thread)
public class DispatchBenchmark {
    PricingPolicy standard = new StandardPolicy();
    PricingPolicy discount = new DiscountPolicy();

    @Param({"MONO", "BI"})
    String mode;

    int sequence;

    @Benchmark
    public int callPolicy() {
        PricingPolicy receiver;

        if ("MONO".equals(mode)) {
            receiver = standard;
        } else {
            receiver = ((sequence++ & 1) == 0) ? standard : discount;
        }

        return Checkout.calculate(receiver, sequence);
    }
}
~~~

Đây là khung minh họa. Benchmark thực tế nên kiểm tra rằng call site trong calculate nhận đúng phân phối receiver mong muốn; cần tránh biến thể source làm JIT suy ra receiver cụ thể tĩnh ở một trường hợp nhưng không phải trường hợp kia. Có thể tạo workload riêng cho từng profile và xác minh compilation log trước khi diễn giải số đo.

Một phép đo chỉ có ý nghĩa khi so sánh cùng chức năng, cùng dữ liệu và cùng môi trường. Nếu method thân rất rẻ, chi phí dispatch có thể dễ thấy hơn; nếu method thực hiện I/O hoặc tính toán nặng, chi phí virtual call thường chỉ là phần rất nhỏ.

## 15. Các yếu tố làm kết quả tối ưu khác nhau giữa môi trường

Một call site có thể monomorphic trong staging nhưng polymorphic trong production vì:

- Production có nhiều tenant hoặc plugin hơn.
- Proxy hoặc subclass được bật theo cấu hình production.
- Warmup traffic chưa đại diện cho steady-state traffic.
- Class loader khác nhau nạp các implementation riêng.
- Feature flag thay đổi receiver sau khi JIT đã tối ưu.
- Load balancing làm mỗi instance nhận phân phối request khác nhau.

Ngoài ra, các JVM vendor hoặc phiên bản JDK có thể dùng compiler, profile policy và heuristic khác nhau. Không nên dựa vào một benchmark trên laptop để kết luận devirtualization sẽ giống hệt trong container production.

Khi so sánh hai môi trường, hãy ghi lại:

- JDK vendor và version.
- Compiler mode và tiered compilation flags.
- CPU quota/cpuset và số CPU JVM nhận diện.
- Số class loader và class implementation đã nạp.
- Phân phối receiver tại call site.
- Compilation log, inlining decisions và deoptimization events.
- Warmup duration và steady-state workload.

## 16. Quy trình chẩn đoán một call site đa hình

Khi một method nóng bị nghi ngờ dispatch động làm giảm hiệu năng, hãy thực hiện:

1. **Tìm đúng call site:** xác định source method, class file và instruction invokevirtual/invokeinterface bằng javap.
2. **Xác nhận workload:** ghi lại những class receiver thực tế đi qua call site, bao gồm proxy và class loader.
3. **Đo baseline:** dùng JMH hoặc load test đại diện để ghi throughput, p95/p99 latency và CPU.
4. **Quan sát JIT:** dùng PrintCompilation và PrintInlining để xác định method có được biên dịch và inline không.
5. **Đọc compilation log:** nếu cần, dùng LogCompilation/JITWatch để tìm type profile, inline decision, dependency hoặc trap liên quan.
6. **Ghi JFR:** đối chiếu compilation, deoptimization, CPU và execution samples trong cùng thời gian.
7. **Phân biệt nguyên nhân:** xác định vấn đề là call site đa hình, method body lớn, CPU contention, allocation, lock hay dependency chậm.
8. **Thử thay đổi nhỏ:** thay workload distribution hoặc thiết kế call site trong benchmark riêng, không sửa toàn bộ abstraction theo suy đoán.
9. **Đo lại:** dùng cùng JDK, CPU quota, dữ liệu và thời gian warmup; so sánh steady-state cùng startup.
10. **Kiểm tra tính đúng:** bảo đảm mọi receiver hợp lệ vẫn được dispatch đúng và các side effect không thay đổi.

Nếu một call site có nhiều receiver nhưng các receiver kế thừa cùng implementation, hãy xác nhận target method thực tế trước khi kết luận là megamorphic bottleneck. Số class receiver và số implementation target là hai thông tin khác nhau.

## 17. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu chính xác |
|---|---|
| Mọi interface call đều chậm | JIT có thể devirtualize và inline call site có profile ổn định |
| Devirtualization có nghĩa bỏ qua polymorphism | JVM phải giữ đúng semantics bằng target chắc chắn, guard hoặc fallback |
| Một ứng dụng có nhiều implementation thì mọi call site đều megamorphic | Profile được thu theo từng call site |
| Nhiều receiver class luôn có nhiều target method | Các subclass có thể kế thừa cùng một implementation |
| Devirtualization và inlining là một | Devirtualization xác định target; inlining thay call bằng thân method |
| JIT chỉ tối ưu khi class hoặc method khai báo final | Profile, exact type và CHA cũng có thể giúp xác định target |
| Type profile bảo đảm receiver tương lai không đổi | Profile chỉ ghi nhận những gì đã quan sát |
| Mỗi guard failure đều làm deoptimize toàn method | Compiler có thể dùng fallback call hoặc nhánh riêng; deopt tùy chiến lược |
| Deoptimization luôn là lỗi | Đây là cơ chế bình thường để bảo toàn semantics khi giả định tối ưu không còn đúng |
| Thấy made not entrant là do kiểu receiver mới | Compiled method có thể mất hiệu lực vì nhiều nguyên nhân |
| Thêm final hoặc thay interface bằng instanceof luôn nhanh hơn | Cần đo workload và cân nhắc semantics, code size, profile |
| javap cho biết JIT đã devirtualize hay chưa | javap chỉ đọc bytecode; cần compilation log, JFR hoặc công cụ runtime |

## 18. Ghi nhớ

- Devirtualization xác định target của lời gọi virtual/interface để giảm chi phí dispatch hoặc mở cơ hội inlining.
- HotSpot có thể dựa trên exact type, final/private semantics, Class Hierarchy Analysis và type profile runtime.
- Monomorphic, bimorphic, polymorphic và megamorphic mô tả kiểu receiver tại một call site; không có ngưỡng cố định áp dụng cho mọi JVM.
- Type profile ghi nhận receiver đã quan sát; inline cache là cơ chế dispatch runtime liên quan nhưng không đồng nhất với profile.
- Devirtualization có thể dùng guard, fallback hoặc dependency; JVM phải giữ đúng hành vi khi receiver mới xuất hiện.
- CHA có thể bị ảnh hưởng khi class hierarchy thay đổi do dynamic class loading.
- Khi target đã rõ, JIT có thể inline và tiếp tục constant propagation, escape analysis hoặc các tối ưu hóa khác.
- Deoptimization giúp tái dựng trạng thái thực thi khi giả định tối ưu không còn đúng; nó không tự động là lỗi.
- Proxy, plugin, tenant và class loader có thể làm receiver profile khác nhau giữa staging và production.
- Dùng javap, PrintCompilation, PrintInlining, LogCompilation/JITWatch, JFR và JMH để nối bytecode, profile, quyết định compiler và hiệu năng thực tế.

Khi một lời gọi interface hoặc virtual xuất hiện trên hot path, hãy kiểm tra receiver thực tế tại chính call site đó. Nếu profile ổn định, JIT có thể devirtualize và inline; nếu profile thay đổi, guard, fallback và deoptimization giúp runtime tiếp tục bảo toàn ngữ nghĩa. Chỉ thay đổi thiết kế sau khi compilation log và benchmark cho thấy dispatch thực sự là phần chi phí đáng kể.

